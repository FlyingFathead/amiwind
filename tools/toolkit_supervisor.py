#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit server's start-up helpers and its checkout follower (tools/toolkit_serve.py uses them; standard library
only). Each one is an option of toolkit_serve.py, off unless asked for:

  --follow RECORD --follow-checkout   run the server from the checkout of this repository (`git worktree list`) that has
               the record's "head" checked out, and start it again there when the head moves (the record is read every
               --follow-every seconds, 30). Of several checkouts at the head: the one the record's "worktree" names, else
               the first whose folder name ends in a --follow-prefer SUFFIX, else the first listed; a checkout whose path
               contains a --follow-skip TEXT (throwaway copies) is never served. Without a checkout at the head the
               follower's own checkout serves until one appears. An option the followed checkout's server does not know
               is left out, with a note, so an older line can still be served.
  --require-contains REF  a checkout is served only when its HEAD holds REF (for example origin/main) as a commit, or
               REF's tree in its last 5000 commits (a release made again from a line commit's tree counts).
  --reuse-running    exit at once when a Toolkit server of the same checkout with the same options already answers on
               the port (/amiwind-toolkit/server.json names its process, checkout and a key of its options).
  --replace-running  stop the Toolkit server that answers on the port first; with --instances DIR also every other
               server registered in DIR, so only one runs. Only a process that answers as a Toolkit server is stopped.
  --instances DIR    each server registers itself in DIR (toolkit-PORT.json) and marks the file stopped when it ends.
  leftover containers: a server that reads builds or exports meshes in containers names them after its port; at start,
               once the port is its own, a container of those names left by an earlier server is removed.
  --progress-stale-hours H  with --progress and --results: a warning at start when the tracker data is more than H hours
               (6) older than the newest build result, i.e. a delivered build was not ingested.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

SERVER_FORMAT = 'aw-toolkit-server-1'
SERVER_PATH = '/amiwind-toolkit/server.json'
SUPERVISOR_ENV = 'AMIWIND_TOOLKIT_SUPERVISOR'   # the follower's process id, given to the server it runs
HISTORY_TREES = 5000                            # commits of a checkout's history searched for the required tree
FOLLOW_EVERY = 30.0
REGISTRY = re.compile(r'^toolkit-(\d{1,5})\.json$')
# the follower's own options: never passed on to the server it runs
FOLLOWER_ONLY = ('--follow-checkout', '--follow-every', '--follow-skip', '--follow-prefer', '--require-contains',
                 '--reuse-running', '--replace-running', '--open')
# how a server starts, not what it serves: left out of the key that --reuse-running compares
START_ONLY = ('--reuse-running', '--replace-running', '--open', '--instances', '--require-contains',
              '--follow-checkout', '--follow-every', '--follow-skip', '--follow-prefer')


def path_key(path):
    """A path for comparing: forward slashes, no trailing slash; case-folded for a drive path (D:/...) or on Windows."""
    text = str(path or '').replace('\\', '/').rstrip('/')
    return text.lower() if os.name == 'nt' or re.match(r'^[A-Za-z]:/', text) else text


def git(root, *args, run=None):
    """(exit code, stdout or the error) of one read-only git command in ROOT."""
    run = run or subprocess.run
    try:
        done = run(['git', '-C', str(root)] + list(args), capture_output=True, text=True, encoding='utf-8',
                   errors='replace')
    except OSError as exc:
        return 127, str(exc)
    return done.returncode, ((done.stdout if done.returncode == 0 else done.stderr) or '').strip()


# ---- the checkout to serve ---------------------------------------------------------------------------------------

def parse_worktrees(porcelain):
    """[(path, HEAD sha or ''), ...] from `git worktree list --porcelain`."""
    out, path, head = [], None, ''
    for line in porcelain.splitlines() + ['']:
        if line.startswith('worktree '):
            path, head = line[len('worktree '):].strip(), ''
        elif line.startswith('HEAD '):
            head = line[len('HEAD '):].strip()
        elif not line.strip() and path:
            out.append((path, head))
            path, head = None, ''
    return out


def skipped(path, skip):
    key = path_key(path).lower() + '/'
    return any(s and s.replace('\\', '/').lower() in key for s in skip)


def pick_checkout(record, worktrees, skip=(), prefer=()):
    """(path, why) of the checkout to serve the RECORD's head from, among WORKTREES [(path, HEAD)], or (None, why)."""
    record = record if isinstance(record, dict) else {}
    head = str(record.get('head') or '').strip().lower()
    if not re.fullmatch(r'[0-9a-f]{7,40}', head):
        return None, 'the record names no head (%r)' % record.get('head')
    at_head = [p for p, h in worktrees if h and h.lower().startswith(head)]
    hits = [p for p in at_head if not skipped(p, skip)]
    if not hits:
        return None, 'no checkout has the head %s%s' % (
            head, ' (only skipped ones: %d)' % len(at_head) if at_head else '')
    named = path_key(record.get('worktree') or '')
    for p in hits:
        if named and path_key(p) == named:
            return p, "the record's own checkout, at the head %s" % head
    for suffix in prefer:
        line = [p for p in hits if suffix and path_key(p).lower().rsplit('/', 1)[-1].endswith(suffix.lower())]
        if line:
            return line[0], 'at the head %s, the folder ending in %r (%d checkout(s) there)' % (head, suffix, len(hits))
    return hits[0], 'at the head %s (the first of %d checkout(s) there)' % (head, len(hits))


def list_checkouts(root, run=None):
    """([(path, HEAD)], None) of ROOT's repository, or ([], why)."""
    code, out = git(root, 'worktree', 'list', '--porcelain', run=run)
    if code:
        return [], 'git worktree list failed: %s' % (out[:200] or code)
    return parse_worktrees(out), None


def read_record(path):
    """(the record as a dict, None) or (None, why)."""
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, 'cannot read %s: %s' % (path, exc)
    return (doc, None) if isinstance(doc, dict) else (None, '%s is not a JSON object' % path)


def tree_rule(contains, wanted_tree, history_trees):
    """None (current) or why a checkout is stale: it holds the wanted commit, or a commit of its history has its tree."""
    if contains or (wanted_tree and wanted_tree in history_trees):
        return None
    return 'holds it neither as a commit nor as a tree in its last %d commits' % HISTORY_TREES


def stale_reason(root, ref, run=None):
    """Why the checkout ROOT may not serve under --require-contains REF, or None."""
    code, head = git(root, 'rev-parse', 'HEAD', run=run)
    if code:
        return 'not a git checkout'
    code, wanted = git(root, 'rev-parse', '-q', '--verify', ref + '^{commit}', run=run)
    if code or not wanted:
        return 'no %s to compare with' % ref
    if git(root, 'merge-base', '--is-ancestor', wanted, head, run=run)[0] == 0:
        return None
    tree = git(root, 'rev-parse', wanted + '^{tree}', run=run)[1]
    trees = set(git(root, 'log', '--format=%T', '-n', str(HISTORY_TREES), head, run=run)[1].split())
    why = tree_rule(False, tree, trees)
    return ('HEAD %s does not contain %s (%s): it %s' % (head[:8], ref, wanted[:8], why)) if why else None


def follow_step(served, record, pick):
    """What the follower does with the RECORD read now, SERVED being the checkout its server runs from and PICK(record)
    -> (path, why): ('keep', why) or ('move', path, why). Judged by the checkout, not the head alone, so a checkout made
    after the record moved is still moved to."""
    if record is None:
        return ('keep', 'the record cannot be read')
    path, why = pick(record)
    if not path:
        return ('keep', 'the head %s: %s' % (str(record.get('head') or '?').strip(), why))
    if path_key(path) == path_key(served):
        return ('keep', 'the head is in the served checkout')
    return ('move', path, why)


# ---- the options a server is started with ----------------------------------------------------------------------

def takes_value(parser):
    """{'--option': True when it takes a value} of an argparse PARSER."""
    return {s: action.nargs != 0 for action in parser._actions for s in action.option_strings if s.startswith('--')}


def full_name(token, options):
    """The option TOKEN names (argparse accepts a unique prefix), or TOKEN itself."""
    if token in options or not token.startswith('--'):
        return token
    hits = [o for o in options if o.startswith(token)]
    return hits[0] if len(hits) == 1 else token


def option_groups(argv, options):
    """[[--option, value], [--flag], [bare]] of ARGV, every option under its full name (OPTIONS: takes_value)."""
    groups, tokens, i = [], list(argv), 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition('=')
        if token.startswith('--') and eq:
            groups.append([full_name(name, options), value])
            i += 1
        elif token.startswith('--') and options.get(full_name(token, options)) and i + 1 < len(tokens):
            groups.append([full_name(token, options), tokens[i + 1]])
            i += 2
        else:
            groups.append([full_name(token, options)])
            i += 1
    return groups


def declares(text, option):
    return ("'%s'" % option) in text or ('"%s"' % option) in text


def server_args(groups, serve_text, drop=FOLLOWER_ONLY):
    """(arguments, left out) for a toolkit_serve.py whose source is SERVE_TEXT: the follower's own options dropped, and
    every option that server does not declare left out (named in the second list)."""
    kept, left = [], []
    for group in groups:
        name = group[0]
        if name in drop:
            continue
        if name.startswith('--') and not declares(serve_text, name):
            left.append(name)
            continue
        kept += group
    return kept, left


def server_key(root, argv, options):
    """What --reuse-running compares: the checkout and the options that decide what is served."""
    groups = [g for g in option_groups(argv, options) if g[0] not in START_ONLY]
    text = json.dumps({'root': path_key(Path(root).resolve()), 'args': groups}, sort_keys=True)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:20]


def server_info(root, port, key, started=None, environ=None):
    """The /amiwind-toolkit/server.json answer of this server."""
    environ = os.environ if environ is None else environ
    parent = environ.get(SUPERVISOR_ENV, '')
    return {'format': SERVER_FORMAT, 'pid': os.getpid(), 'port': port, 'root': str(Path(root).resolve()),
            'key': key, 'started': int(started if started is not None else time.time()),
            'supervisor': int(parent) if parent.isdigit() else None}


# ---- one server per port ----------------------------------------------------------------------------------------

def host_url(host, port, path):
    return 'http://%s:%d%s' % ('[%s]' % host if ':' in host else host, port, path)


def ask_server(host, port, timeout=2.0):
    """The server.json of the Toolkit server answering on HOST:PORT, or None (nothing there, or not a Toolkit server
    that names its process)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(host_url(host, port, SERVER_PATH), timeout=timeout) as answer:
            doc = json.loads(answer.read(65536).decode('utf-8'))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    ok = isinstance(doc, dict) and doc.get('format') == SERVER_FORMAT and isinstance(doc.get('pid'), int)
    return doc if ok and doc['pid'] > 0 else None


def port_busy(host, port, timeout=1.0):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def registered(instances):
    """[(path, entry)] of the servers registered in the folder INSTANCES (unreadable files skipped)."""
    out = []
    folder = Path(instances) if instances else None
    if not folder or not folder.is_dir():
        return out
    for path in sorted(folder.iterdir()):
        if not REGISTRY.match(path.name):
            continue
        try:
            entry = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(entry, dict) and isinstance(entry.get('pid'), int) and isinstance(entry.get('port'), int):
            out.append((path, entry))
    return out


def terminate(pid):
    os.kill(pid, signal.SIGTERM)


def replace_running(host, port, instances=None, log=print, ask=ask_server, kill=terminate, busy=port_busy,
                    sleep=time.sleep, wait=20):
    """Stop the Toolkit server answering on PORT and, with INSTANCES, every other live server registered there; wait
    until PORT is free. Only a process that answers as a Toolkit server with its own process id is stopped. Returns
    the stopped process ids."""
    own = os.getpid()
    targets = []
    here = ask(host, port)
    if here and here['pid'] != own:
        targets.append((port, here))
    for _, entry in registered(instances):
        if entry['port'] == port or entry.get('stopped'):
            continue
        there = ask(str(entry.get('bind') or '127.0.0.1'), entry['port'])
        if there and there['pid'] == entry['pid'] and there['pid'] != own:
            targets.append((entry['port'], there))
    stopped = []
    for where, info in targets:
        try:
            kill(info['pid'])
        except OSError as exc:
            log('could not stop the Toolkit server on port %d (process %d): %s' % (where, info['pid'], exc))
            continue
        stopped.append(info['pid'])
        log('stopped the Toolkit server on port %d (process %d, serving %s)' % (where, info['pid'], info.get('root')))
    if here:
        for _ in range(wait):
            if not busy(host, port):
                break
            sleep(1)
    return stopped


def register(instances, info):
    """Write INFO to INSTANCES/toolkit-PORT.json (written whole, then put in place); returns its path."""
    folder = Path(instances)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ('toolkit-%d.json' % info['port'])
    part = path.with_name(path.name + '.part')
    part.write_text(json.dumps(info, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    os.replace(part, path)
    return path


def mark_stopped(path, info):
    """At the end: the registration says stopped, when it still names this server."""
    try:
        entry = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    if not isinstance(entry, dict) or entry.get('pid') != info.get('pid'):
        return False
    register(Path(path).parent, dict(entry, stopped=int(time.time())))
    return True


def container_names(docker, run=subprocess.run):
    try:
        done = run([docker, 'ps', '-a', '--format', '{{.Names}}'], capture_output=True, text=True)
    except OSError:
        return None
    return set(done.stdout.split()) if done.returncode == 0 else None


def remove_leftovers(docker, names, log=print, run=subprocess.run, sleep=time.sleep, wait=5):
    """Remove the containers NAMES (this server's own, named after its port) that an earlier server left behind; one
    that goes away by itself within WAIT seconds is left alone. Returns the removed names."""
    removed = []
    for name in names:
        present = False
        for _ in range(max(1, wait)):
            found = container_names(docker, run)
            present = bool(found) and name in found
            if not present:
                break
            sleep(1)
        if present:
            run([docker, 'rm', '-f', name], capture_output=True, text=True)
            log('removed the leftover container %s (an earlier server on this port left it)' % name)
            removed.append(name)
    return removed


def progress_stale(progress_file, results_dir, hours):
    """A warning when the tracker data is more than HOURS older than the newest build result, else None."""
    if not hours or hours <= 0 or not progress_file or not results_dir:
        return None
    try:
        made = Path(progress_file).stat().st_mtime
        results = [(p.stat().st_mtime, p) for p in Path(results_dir).glob('*.json') if p.is_file()]
    except OSError:
        return None
    if not results:
        return None
    newest_time, newest = max(results)
    if made >= newest_time - hours * 3600:
        return None
    return ('the tracker data (%s) is more than %g h older than the newest build result (%s): that build was not '
            'ingested (tools/cell_progress.py ingest, docs/AMIWIND_TOOLKIT.md "Making the data")'
            % (progress_file, hours, newest.name))


# ---- the follower ----------------------------------------------------------------------------------------------

def stop_child(process, wait=20):
    process.terminate()
    try:
        process.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=wait)


class Follower:
    """toolkit_serve.py --follow RECORD --follow-checkout: runs the server from the checkout at the record's head and
    starts it again there when the head moves. ROOT is the follower's own checkout (its repository's checkouts are the
    candidates); ARGV the options it was started with (passed on without the follower's own)."""

    def __init__(self, root, record, argv, options, every=FOLLOW_EVERY, skip=(), prefer=(), require=None,
                 python=None, log=None, run=None, popen=subprocess.Popen, environ=None):
        self.root, self.record = Path(root), Path(record)
        self.groups = option_groups(argv, options)
        self.every, self.skip, self.prefer, self.require = max(1.0, float(every)), list(skip), list(prefer), require
        self.python = python or sys.executable
        self.log = log or (lambda text: print(text, flush=True))
        self.run, self.popen = run, popen
        self.environ = dict(os.environ if environ is None else environ)
        self.said = set()
        self.process = None                 # the server running now

    def stop(self):
        """End the server this follower runs (when it stops itself)."""
        if self.process is not None and self.process.poll() is None:
            stop_child(self.process)

    def note(self, text):
        if text not in self.said:
            self.said.add(text)
            self.log('[toolkit] follow-checkout: ' + text)

    def pick(self, record):
        worktrees, problem = list_checkouts(self.root, run=self.run)
        if problem:
            return None, problem
        return pick_checkout(record, worktrees, self.skip, self.prefer)

    def unusable(self, path):
        if not (Path(path) / 'tools' / 'toolkit_serve.py').is_file():
            return 'it has no tools/toolkit_serve.py'
        return stale_reason(path, self.require, run=self.run) if self.require else None

    def first(self):
        """(checkout, why) to start from, or (None, why) when nothing may serve."""
        record, problem = read_record(self.record)
        path, why = self.pick(record) if record is not None else (None, problem)
        if path:
            bad = self.unusable(path)
            if not bad:
                return str(path), why
            why = '%s is at the head, but %s' % (path, bad)
        bad = self.unusable(self.root)
        if bad:
            return None, 'this checkout %s may not serve either: %s (%s)' % (self.root, bad, why)
        return str(self.root), '%s; this checkout serves until one has it' % why

    def command(self, checkout):
        script = Path(checkout) / 'tools' / 'toolkit_serve.py'
        text = script.read_text(encoding='utf-8', errors='replace')
        args, left = server_args(self.groups, text)
        return [self.python, '-X', 'utf8', str(script)] + args, left

    def step(self, served):
        record, _ = read_record(self.record)
        return follow_step(served, record, self.pick)

    def serve(self):
        checkout, why = self.first()
        if not checkout:
            self.log('[toolkit] refused: %s' % why)
            return 1
        self.log('[toolkit] follow-checkout: serving %s (%s); the record %s is read every %g s'
                 % (checkout, why, self.record, self.every))
        while True:
            command, left = self.command(checkout)
            for name in left:
                self.note('%s has no %s: started without it' % (checkout, name))
            process = self.process = self.popen(command, env=dict(self.environ, **{SUPERVISOR_ENV: str(os.getpid())}))
            moved = None
            while moved is None:
                try:
                    return process.wait(timeout=self.every)   # the server ended by itself: so does the follower
                except subprocess.TimeoutExpired:
                    pass
                try:
                    step = self.step(checkout)
                    if step[0] == 'keep':
                        if 'served checkout' not in step[1]:
                            self.note('%s; still serving %s' % (step[1], checkout))
                        continue
                    bad = self.unusable(step[1])
                except Exception as exc:  # noqa: BLE001 - a failed look never stops the server
                    self.note('the look failed: %s' % exc)
                    continue
                if bad:
                    self.note('the head is in %s, but %s: still serving %s' % (step[1], bad, checkout))
                    continue
                moved = (step[1], step[2])
            self.log('[toolkit] follow-checkout: the head is in %s (%s): starting the server again there' % moved)
            stop_child(process)
            checkout = moved[0]
