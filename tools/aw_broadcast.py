# SPDX-License-Identifier: GPL-3.0-only
"""aw announce / inbox / reply / publish / sync-version: the master builder's broadcast (phase 3).
Standard library only.

The master builder tells every worker about the builder: the address list is the set of active worktree leases
(each lease holder is one worker; `aw gate` and `aw request` take or renew the lease of the worktree they run on).

    announce     a CALL FOR FIXES (kind builder-bug or builder-update): one aw-message-1 message into the inbox of
                 every lease holder, recorded in the broadcast register; with --hold every `aw request --kind build`
                 is refused until the call closes (gates are still allowed)
    inbox        a worker's unread messages (run at every checkpoint)
    reply        a worker's answer: --none, --proposal TEXT, --commit REPO:SHA, or --defer "why; when"; one line
                 is also appended to the configured merge queue file
    publish      after a passed gate of COMMIT (the gate result file checked by its SHA-256, every id in it naming
                 exactly COMMIT, its version the commit's), from the checkout that holds it (on a branch whose tip is
                 COMMIT, its VERSION file the commit's; every git command through the admin folder its own pointers
                 name): stages the working-version record and the head note entry, moves the integration ref, puts
                 the record, its copies in the build volume and the head note in service, each read back, and only
                 then closes the calls the commit fixes, lifts their hold and posts a new-builder message to every
                 lease holder. Every field of the record is derived at that moment (version and head from the
                 commit, line and worktree from the checkout's own git pointers) and checked against one schema
                 (config/schemas/aw-working-version-1.json) before anything is written; a refusal writes nothing.
                 A failure after the ref moved is named, logged and announced to nobody; --resume finishes it once.
                 --dry-run makes every check and shows what would be written
    sync-version writes the working-version record into the build volume copies again, only when it is the
                 published one (schema, the last publication, the head note; SHA-256 checked)

After a publish, `aw gate` and `aw request` on a base without the published head are refused unless the worker
replied to the new-builder message with --defer and a reason; a hold-level builder fix also refuses builds then.
Every location comes from the config file (docs/AW.md, section "Broadcast"); this file holds no paths.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import time

import aw

CALL_KINDS = ('builder-bug', 'builder-update')
NEW_BUILDER = 'new-builder'
ANSWERS = ('none', 'proposal', 'commit', 'defer')
BUG_ID = re.compile(r'^[A-Z0-9][A-Z0-9-]*[A-Z0-9]$')
STALE = re.compile(r'^STALE BUILDER: \S+ does not contain the published integration head ([0-9a-f]{4,40})\b')
DIRTY_NOTE = re.compile(r'uncommitted/untracked paths \(allowed')
DEFAULT_REPLY_MIN = 30
REGISTER = 'aw-broadcast.json'
# Both run in a throwaway container with the build volume mounted at "$1"; a copy's folder must be, symlinks
# followed, inside the mount, and the copy no folder. The check mounts the volume read-only and writes nothing; the
# write checks again and writes beside the copy, then renames it into place.
POOL_CHECK_SCRIPT = ('m=$(cd -P "$1" 2>/dev/null && pwd -P) || { echo "NO-MOUNT $1"; exit 3; }; shift; bad=0; '
                     'for f in "$@"; do d=${f%/*}; [ -n "$d" ] || d=/; '
                     'r=$(cd -P "$d" 2>/dev/null && pwd -P) || { echo "NO-FOLDER $f"; bad=1; continue; }; '
                     'case "$r/" in "$m"/*) ;; *) echo "OUTSIDE $f: its folder is $r"; bad=1; continue;; esac; '
                     'if [ -d "$r/${f##*/}" ]; then echo "A-FOLDER $f"; bad=1; continue; fi; echo "OK $f"; done; '
                     'exit $bad')
POOL_SCRIPT = ('set -e; m=$(cd -P "$1" && pwd -P); f="$2"; d=${f%/*}; [ -n "$d" ] || d=/; r=$(cd -P "$d" && pwd -P); '
               'case "$r/" in "$m"/*) ;; *) echo "OUTSIDE $f: its folder is $r" >&2; exit 3;; esac; n=${f##*/}; '
               'if [ -d "$r/$n" ]; then echo "A-FOLDER $f" >&2; exit 3; fi; t="$r/$n.aw-tmp.$$"; cat > "$t"; '
               'mv -f "$t" "$r/$n"; sha256sum "$r/$n"')
REPLY_HOW = ('aw reply {id} --none | --proposal "TEXT" | --commit REPO:SHA | --defer "why; when" '
             '(set AW_REQUESTER=<your job> or give --job)')
RECORD_SCHEMA = 'aw-working-version-1'
BRANCH_HEAD = 'ref: refs/heads/'
PUBLICATION = 'aw-publication.json'
PUBLICATION_SCHEMA = 'aw-publication-1'
PUBLICATION_STATES = ('staged', 'abandoned', 'ref-unknown', 'ref-moved', 'failed', 'finalizing', 'published')
UNFINISHED = ('ref-unknown', 'ref-moved', 'failed', 'finalizing')
STAGED = '.aw-staged'
COMMITTED = 'aw-published.json'          # the last FINISHED publication, kept apart from the attempts
COMMITTED_SCHEMA = 'aw-published-1'
PUBLICATION_LOCK = 'aw-publication.lock'


class PublicationLock(aw.Lock):
    """One publish, resume or sync-version at a time, from its first check to its last write: a lock file of its
    own (aw-publication.lock), apart from the register lock (aw-state.lock) that the register writes inside it take.
    A second one waits broadcast.publication_lock_wait_s (default 30) and is then refused, writing nothing."""

    def __init__(self, config, requester):
        super().__init__(config, requester, timeout=float(settings(config).get('publication_lock_wait_s', 30)))
        self.path = aw.state_dir(config) / PUBLICATION_LOCK
        self.stale = float(settings(config).get('publication_lock_stale_s', 7200))

    def __enter__(self):
        try:
            return super().__enter__()
        except aw.AwError as exc:
            raise aw.AwError(f'another publish, resume or sync-version holds the publication lock ({exc}); nothing '
                             'was written') from None


# --------------------------------------------------------------------------
# Small helpers

def settings(config):
    value = config.get('broadcast')
    return dict(value) if isinstance(value, dict) else {}


def minute_stamp():
    now = aw.stamp()
    return now[:16] + now[19:]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def same_commit(one, two):
    one, two = (one or '').lower(), (two or '').lower()
    return bool(one and two and (one.startswith(two) or two.startswith(one)))


def one_line(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def parse_ids(text):
    ids = [part.strip() for part in re.split(r'[,\s]+', text or '') if part.strip()]
    bad = [part for part in ids if not BUG_ID.match(part)]
    if bad:
        raise aw.AwError(f'not a bug ID (AREA-WHAT-NN, capitals, digits and dashes): {", ".join(bad)}')
    return ids


def safe_job(job):
    return re.sub(r'[^A-Za-z0-9._-]+', '-', job).strip('-.') or 'job'


def working_record(config):
    path = config.get('working_version_file')
    if path and Path(path).is_file():
        return json.loads(Path(path).read_text(encoding='utf-8'))
    return {}


def current_version(config):
    record = working_record(config)
    if record.get('working_version'):
        return 'v' + str(record['working_version']).lstrip('v')
    return aw.repo_version(aw.ROOT)


def current_head(config, repo=None):
    import aw_service
    published = aw_service.published_integration(config)
    if published:
        return published['head']
    ref = config.get('integration_ref')
    return aw.git_short(repo or aw.ROOT, ref) if ref else None


# --------------------------------------------------------------------------
# Register (state_dir/aw-broadcast.json): every message once, with its recipients, their reads and replies

def register_path(config):
    return aw.state_dir(config) / REGISTER


def empty_register():
    return {'schema': 'aw-broadcast-1', 'updated': aw.stamp(), 'next_seq': 1, 'messages': []}


def load_register(config):
    path = register_path(config)
    if not path.is_file():
        return empty_register()
    register = json.loads(path.read_text(encoding='utf-8'))
    for key, value in empty_register().items():
        register.setdefault(key, value)
    return register


def save_register(config, register):
    register['updated'] = aw.stamp()
    aw.write_json(register_path(config), register)


def holders(config, exclude=()):
    """{job: worktree} of every active worktree lease (the address list), without the jobs in EXCLUDE."""
    with aw.Lock(config, 'aw-broadcast'):
        state = aw.load_state(config)
        if bool(aw.refresh(state)) | bool(aw.expire_finished(config, state)):   # finished jobs leave the address list
            aw.save_state(config, state)
    found = {}
    for lease in aw.active(state, 'worktree'):
        if lease['requester'] not in exclude:
            found.setdefault(lease['requester'], lease['key'])
    return found


def join(config, repo, requester):
    """Takes or renews REQUESTER's lease of the worktree REPO, so the broadcast reaches it (on when the config has a
    "broadcast" section, unless broadcast.auto_join is false). None, or a note."""
    if not requester or requester == 'anonymous' or not settings(config).get('auto_join', 'broadcast' in config):
        return None
    try:
        lease = aw.lease_worktree(config, str(repo), requester, purpose='job')
        ttl = int(config.get('lease_ttl_s', {}).get('worktree', aw.DEFAULT_TTL['worktree']))
        if lease['expires_epoch'] - time.time() < ttl / 2:
            aw.renew(config, lease['id'], requester)
    except aw.AwError as exc:
        return f'broadcast address: {exc}'
    return None


def deliver(config, message, recipients):
    """One inbox file per recipient: <state_dir>/inbox/<job>/<message id>.json."""
    paths = []
    for job in sorted(recipients):
        folder = aw.state_dir(config) / 'inbox' / safe_job(job)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{message["id"]}.json'
        aw.write_json(path, aw.checked(dict(message, to=job), 'aw-message-1'))
        paths.append(str(path))
    return paths


def add_message(config, sender, build, recipients):
    """BUILD(register, message id) -> (message, extra entry fields); recorded under the lock and delivered."""
    with aw.Lock(config, sender):
        register = load_register(config)
        msg_id = f'msg-{register["next_seq"]}'
        register['next_seq'] += 1
        message, extra = build(register, msg_id)
        message = aw.checked(message, 'aw-message-1')
        entry = {'message': message, 'status': 'open' if message['kind'] in CALL_KINDS else 'posted',
                 'closed': None, 'closed_by': None, 'fixed_ids': [],
                 'recipients': {job: {'worktree': path, 'delivered': aw.stamp(), 'read': None, 'reply': None,
                                      'replies': []} for job, path in sorted(recipients.items())}}
        entry.update(extra)
        register['messages'].append(entry)
        save_register(config, register)
    entry['inbox_files'] = deliver(config, message, recipients)
    return entry


def open_calls(register):
    return [entry for entry in register['messages']
            if entry['message']['kind'] in CALL_KINDS and entry['status'] == 'open']


def open_holds(register):
    return [entry for entry in open_calls(register) if entry['message']['hold']]


def latest_new_builder(register):
    for entry in reversed(register['messages']):
        if entry['message']['kind'] == NEW_BUILDER:
            return entry
    return None


# --------------------------------------------------------------------------
# announce

def announce(config, kind, ids, summary, hold, sender, reply_within=None):
    if kind not in CALL_KINDS:
        raise aw.AwError(f'kind {kind!r}: one of {", ".join(CALL_KINDS)}')
    ids = parse_ids(ids) if isinstance(ids, str) else list(ids)
    summary = one_line(summary)
    if not summary:
        raise aw.AwError('a call needs --summary TEXT')
    minutes = reply_within if reply_within is not None else settings(config).get('reply_within_min', DEFAULT_REPLY_MIN)
    reply_by = aw.stamp_epoch(time.time() + float(minutes) * 60)
    recipients = holders(config, exclude={sender})
    version, head = current_version(config), current_head(config)

    def build(register, msg_id):
        text = (f'CALL FOR FIXES ({kind}) from {sender}: {", ".join(ids) or "(no bug ID)"}: {summary}. '
                f'Post your own fix commit or fix proposal, or say you have none, by {reply_by}.')
        if hold:
            text += (' BUILD HOLD: until this call closes, every build request (aw request --kind build) is '
                     'refused; gates are still allowed.')
        message = {'schema': 'aw-message-1', 'id': msg_id, 'kind': kind, 'time': aw.stamp(), 'version': version,
                   'integration_head': head, 'ids': ids, 'summary': summary, 'hold': bool(hold),
                   'reply_by': reply_by, 'from': sender, 'text': text, 'reply_how': REPLY_HOW.format(id=msg_id)}
        return message, {}

    entry = add_message(config, sender, build, recipients)
    aw.log_trial(config, 'announce', message=entry['message'], to=sorted(recipients), requester=sender,
                 version=version, commit=head)
    return entry


# --------------------------------------------------------------------------
# inbox

def inbox(config, job, show_all=False):
    """(messages for JOB - unread ones unless SHOW_ALL - marked read now, open holds)."""
    found = []
    with aw.Lock(config, job):
        register = load_register(config)
        changed = False
        for entry in register['messages']:
            record = entry['recipients'].get(job)
            if record is None or not (show_all or record['read'] is None):
                continue
            if entry.get('status') == 'pending' and not record.get('delivered'):
                continue   # a new-builder message counts for a recipient once its inbox file is written and read back
            found.append({'message': dict(entry['message'], to=job), 'status': entry['status'],
                          'read': record['read'], 'reply': record['reply']})
            if record['read'] is None:
                record['read'] = aw.stamp()
                changed = True
        if changed:
            save_register(config, register)
    holds = [entry['message'] for entry in open_holds(register)]
    if found:
        aw.log_trial(config, 'inbox', requester=job, read=[item['message']['id'] for item in found])
    return found, holds


# --------------------------------------------------------------------------
# reply

def merge_queue_line(config, job, entry, answer, text, commit_ref):
    path = settings(config).get('merge_queue_file')
    if not path:
        return None
    if not Path(path).is_absolute() and config.get('_path'):
        path = Path(config['_path']).parent / path
    message = entry['message']
    about = ', '.join(message['ids']) or (message.get('commit') or '')
    words = {'none': 'no fix or proposal from this job (none)', 'proposal': f'PROPOSAL: {text}',
             'commit': (f'MERGED AT {commit_ref}' if message['kind'] == NEW_BUILDER else f'FIX COMMIT {commit_ref}')
             + (f': {text}' if text else ''),
             'defer': f'DEFERRED (why; when): {text}'}[answer]
    line = (f'| {minute_stamp()} [{current_version(config)}] | AW REPLY ({job}) | {message["id"]} {message["kind"]}'
            f' {about}: {one_line(words).replace("|", "/")} |\n')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lead = ''
    try:
        with open(path, 'rb') as handle:
            handle.seek(0, os.SEEK_END)
            if handle.tell():
                handle.seek(-1, os.SEEK_END)
                lead = '' if handle.read(1) == b'\n' else '\n'
    except OSError:
        pass
    with open(path, 'a', encoding='utf-8', newline='\n') as handle:
        handle.write(lead + line)
    return str(path)


def split_commit(text):
    repo, _, sha = (text or '').rpartition(':')
    if not repo or not re.fullmatch(r'[0-9a-fA-F]{4,40}', sha):
        raise aw.AwError(f'--commit {text!r}: give REPO:SHA (the worktree path, a colon, the commit hash)')
    return repo, sha.lower()


def reply(config, msg_id, job, answer, text='', commit=None):
    if answer not in ANSWERS:
        raise aw.AwError(f'answer {answer!r}: one of {", ".join(ANSWERS)}')
    text = one_line(text)
    if answer in ('proposal', 'defer') and not text:
        raise aw.AwError(f'--{answer} needs a text')
    register = load_register(config)
    entry = next((item for item in register['messages'] if item['message']['id'] == msg_id), None)
    if entry is None:
        raise aw.AwError(f'no message {msg_id}')
    commit_ref = None
    if answer == 'commit':
        repo, sha = split_commit(commit)
        full = aw.git(repo, 'rev-parse', '--verify', '--quiet', sha + '^{commit}')
        if not full:
            raise aw.AwError(f'commit {sha} does not resolve in {repo}')
        new_head = entry['message'].get('commit')
        if entry['message']['kind'] == NEW_BUILDER and aw.is_ancestor(repo, new_head, full) is not True:
            raise aw.AwError(f'{full[:7]} does not contain the new builder {entry["message"]["commit"]}: merge it '
                             'first, or answer --defer "why; when"')
        commit_ref = f'{repo}:{full[:12]}'
    answer_doc = {'time': aw.stamp(), 'answer': answer, 'text': text, 'commit': commit_ref, 'requester': job,
                  'version': current_version(config)}
    with aw.Lock(config, job):
        register = load_register(config)
        entry = next(item for item in register['messages'] if item['message']['id'] == msg_id)
        record = entry['recipients'].get(job)
        if record is None:
            record = entry['recipients'][job] = {'worktree': None, 'delivered': None, 'read': aw.stamp(),
                                                 'reply': None, 'replies': [], 'late': True}
        if entry['status'] == 'closed':
            answer_doc['note'] = f'answered after the call closed ({entry["closed"]})'
        record['reply'] = answer_doc
        record.setdefault('replies', []).append(answer_doc)
        if record['read'] is None:
            record['read'] = aw.stamp()
        save_register(config, register)
    queue = merge_queue_line(config, job, entry, answer, text, commit_ref)
    aw.log_trial(config, 'reply', message=msg_id, kind=entry['message']['kind'], requester=job, reply=answer_doc,
                 merge_queue=queue)
    return entry, answer_doc, queue


# --------------------------------------------------------------------------
# Enforcement used by aw gate and aw request

def deferral(config, requester, head):
    """(entry, reply) when REQUESTER answered the newest new-builder message for HEAD with --defer."""
    entry = latest_new_builder(load_register(config))
    if entry is None or not same_commit(entry['message'].get('commit'), head):
        return None
    record = entry['recipients'].get(requester) or {}
    answer = record.get('reply')
    return (entry, answer) if answer and answer['answer'] == 'defer' else None


def relax_stale(config, requester, refusals, build=False):
    """(refusals, notes): a STALE BUILDER refusal is lifted when REQUESTER deferred that head with a reason (a
    hold-level builder fix never lifts it for a build); otherwise the refusal says how to reply."""
    kept, notes = [], []
    try:
        register = load_register(config)
    except (OSError, ValueError) as exc:
        return list(refusals), [f'broadcast register unreadable: {exc}']
    latest = latest_new_builder(register)
    for text in refusals:
        match = STALE.match(text)
        if not match:
            kept.append(text)
            continue
        found = deferral(config, requester, match.group(1))
        if found is None:
            if latest is not None and same_commit(latest['message'].get('commit'), match.group(1)):
                text += (f'; or, if you cannot merge it yet, reply with why and when: aw reply '
                         f'{latest["message"]["id"]} --defer "why; when"')
            kept.append(text)
            continue
        entry, answer = found
        if build and entry['message'].get('hold_level'):
            kept.append(text + f' (your deferral of {entry["message"]["id"]} does not cover builds: '
                               f'{entry["message"]["commit"]} is a hold-level builder fix; merge it before any build)')
            continue
        notes.append(f'new builder {entry["message"]["commit"]} deferred by {requester} ({entry["message"]["id"]}, '
                     f'{answer["time"]}): "{answer["text"]}"; running on the older base')
    return kept, notes


def hold_refusals(config):
    """The refusal texts of every open call with a build hold."""
    texts = []
    for entry in open_holds(load_register(config)):
        message = entry['message']
        texts.append(f'BUILD HOLD: call {message["id"]} ({message["kind"]}: {", ".join(message["ids"]) or "-"}: '
                     f'{message["summary"]}) is open since {message["time"]}; builds wait until the fixed builder '
                     f'is published (gates are still allowed); answer the call: {REPLY_HOW.format(id=message["id"])}')
    return texts


# --------------------------------------------------------------------------
# publish

def trial_rows(config, event):
    rows = []
    try:
        with open(aw.trial_log_path(config), encoding='utf-8') as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get('event') == event:
                    rows.append(row)
    except OSError:
        pass
    return rows


def bare_version(text):
    """TEXT without at most one leading v: 'v0.0.78-dev1' and '0.0.78-dev1' are the same version, 'vv0.0.78-dev1'
    keeps one v and so is no version."""
    text = str(text or '').strip()
    return text[1:] if text.startswith('v') else text


def judge_gate(document, full, version, resolve):
    """Why DOCUMENT is not a clean passed gate of the commit FULL that publishes VERSION (None = it is).
    Every commit id the result names (its commit, and its head when it has one) must name exactly one object of the
    checkout's repository (RESOLVE: an id -> the full name of every object it abbreviates) and that object must be
    FULL: a unique short receipt (a gate's 7-digit commit) is fine, a prefix that also names another object, or
    another commit, is refused. Its version must be the commit's VERSION (each with at most one leading v removed)."""
    errors = aw.validate(document, aw.schema('aw-result-1'))
    if errors:
        return 'not an aw-result-1 document: ' + '; '.join(errors[:3])
    if document['kind'] != 'gate':
        return f'kind {document["kind"]}, not a gate'
    if document['status'] != 'passed' or document['failed_steps']:
        return f'status {document["status"]}, failed steps {document["failed_steps"]}'
    for field in ('commit', 'head'):
        ident = document.get(field)
        if field == 'head' and ident is None:
            continue
        ident = str(ident or '').lower()
        names = resolve(ident) if re.fullmatch(r'[0-9a-f]{4,40}', ident) else []
        if len(names) != 1:
            return (f'the gated {field} {ident or "-"} ' + ('names no object' if not names else
                                                           f'is ambiguous ({len(names)} objects start with it)')
                    + f' in the checkout\'s repository: it does not prove a gate of {full[:12]}')
        if names[0].lower() != full.lower():
            return f'the gated {field} {ident} is {names[0][:12]}, not {full[:12]}'
    if bare_version(document['version']) != bare_version(version):
        return f'the gate ran on VERSION {document["version"]}, the commit {full[:7]} publishes {version}'
    numbers = document['numbers']
    if not numbers.get('tests_run') or numbers.get('failures') or numbers.get('errors'):
        return f'suite numbers {numbers}'
    if numbers.get('engine_warnings'):
        return f'{numbers["engine_warnings"]} engine warnings'
    if any(DIRTY_NOTE.search(note) for note in document.get('notes') or []):
        return 'gated with uncommitted files (--allow-dirty): not a clean gate of the commit'
    return None


def gate_evidence(config, full, version, resolve, path=None, sha=None):
    """The passed gate result of the commit FULL (publishing VERSION; RESOLVE as in judge_gate), its file checked
    against the SHA-256 recorded when it was written."""
    if path:
        if not sha:
            raise aw.AwError('--gate-result FILE needs --gate-sha256 HEX')
        candidates = [(path, sha)]
    else:
        candidates = []
        for row in trial_rows(config, 'result'):
            result = row.get('result') or {}
            if result.get('kind', 'gate') == 'gate' and result.get('status') == 'passed' \
                    and same_commit(result.get('commit'), full):
                candidates.append((row.get('path'), row.get('sha256')))
        if not candidates:
            raise aw.AwError(f'no passed gate of {full[:7]} in the trial log: gate it with aw gate first')
    problems = []
    for where, recorded in reversed(candidates):
        if not where:
            continue
        if not recorded:
            problems.append(f'{where}: no SHA-256 was recorded with this result (gated before aw recorded result '
                            'hashes): gate again, or give --gate-result FILE --gate-sha256 HEX')
            continue
        try:
            actual = sha256_file(where)
            document = json.loads(Path(where).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            problems.append(f'{where}: {exc}')
            continue
        if actual != recorded.lower():
            problems.append(f'{where}: SHA-256 {actual} is not the recorded {recorded}: the result file changed')
            continue
        why = judge_gate(document, full, version, resolve)
        if why:
            problems.append(f'{where}: {why}')
            continue
        return {'result': str(where), 'sha256': actual, 'number': document.get('gate'),
                'tests_run': document['numbers'].get('tests_run')}
    raise aw.AwError(f'no usable passed gate of {full[:7]}: ' + '; '.join(problems or ['no result file named']))


def run_with_input(command, data):
    try:
        result = subprocess.run(command, input=data, capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    return result.returncode, (result.stdout + result.stderr).decode('utf-8', errors='replace')


# --------------------------------------------------------------------------
# The build volume copies of the working-version record (broadcast.pool_working_version_files)

def path_problem(path, mount):
    """Why PATH is not a canonical absolute POSIX file path strictly below the folder MOUNT (None = it is)."""
    if not path.startswith('/'):
        return 'not an absolute path'
    if any(char in path for char in '\\\0\n\r'):
        return 'a backslash or a control character in it'
    if path.endswith('/'):
        return 'a folder, not a file'
    if any(part in ('', '.', '..') for part in path.split('/')[1:]) or posixpath.normpath(path) != path:
        return 'not canonical (an empty, "." or ".." part)'
    if not path.startswith(mount.rstrip('/') + '/'):
        return f'not below the build volume mount {mount}'
    return None


def pool_targets(config):
    """The build volume copies of the working-version record, checked before anything is written (every refusal
    here leaves everything as it was): there is a working_version_file to copy from, build.image and build.volume
    are set, the mount is a canonical absolute folder, and every copy is a canonical absolute POSIX file path
    strictly below it ('/vol/../x', '/vol/.', '/vol/a/./b' and folders are refused), each file named once after
    normalisation. Whether a copy's folder is really inside the volume (a symlinked folder) is asked of the volume
    itself (volume_check)."""
    raw = settings(config).get('pool_working_version_files') or []
    if not raw:
        return []
    if not isinstance(raw, list):
        raise aw.AwError('broadcast.pool_working_version_files: a list of file paths in the build volume')
    build = config.get('build') or {}
    mount = str(build.get('mount', '/vol'))
    problems = []
    if not config.get('working_version_file'):
        problems.append(f'{len(raw)} copies are configured but the config has no working_version_file to copy from')
    if not build.get('image') or not build.get('volume'):
        problems.append('the copies need build.image and build.volume in the config')
    folder = mount.rstrip('/') or '/'
    if folder == '/' or not folder.startswith('/') or posixpath.normpath(folder) != folder:
        problems.append(f'build.mount {mount!r} is not a canonical absolute folder below /')
    targets, seen = [], {}
    for item in raw:
        if not isinstance(item, str):
            problems.append(f'{item!r}: not a path')
            continue
        why = path_problem(item, folder)
        if why:
            problems.append(f'{item}: {why}')
        key = posixpath.normpath(item) if item.startswith('/') else item
        if key in seen:
            problems.append(f'{item}: the same file as {seen[key]}')
        else:
            seen[key] = item
        targets.append(item)
    if problems:
        raise aw.AwError('broadcast.pool_working_version_files refused (nothing was written): ' + '; '.join(problems))
    return targets


def pool_command(config, name, script, *args, read_only=False):
    build = config.get('build') or {}
    mount = (str(build.get('mount', '/vol')).rstrip('/') or '/')
    return [build.get('docker', 'docker'), 'run', '--pull', 'never', '--rm', '-i', '--network', 'none',
            '--name', f'{build.get("container_prefix", "aw")}-{name}-{os.getpid()}', '--user',
            build.get('user', '1000:1000'), '-v', f'{build["volume"]}:{mount}' + (':ro' if read_only else ''),
            build['image'], 'sh', '-c', script, 'sh', mount, *args]


def volume_check(config, targets, runner=None):
    """Asks the build volume (one container, the volume mounted read-only, no network) whether every copy in
    TARGETS can be written inside it: its folder exists and is, symlinks followed, inside the mount, and the copy is
    not a folder. Raises aw.AwError naming each copy that cannot, before anything is written; the check lines."""
    if not targets:
        return []
    command = pool_command(config, 'publish-check', POOL_CHECK_SCRIPT, *targets, read_only=True)
    try:
        code, output = (runner or run_with_input)(command, b'')
    except Exception as exc:  # noqa: BLE001 - a check that could not run is a refusal, named
        code, output = None, f'interrupted: {type(exc).__name__}: {exc}'
    lines = [line.strip() for line in (output or '').splitlines() if line.strip()]
    passed = {line[3:] for line in lines if line.startswith('OK ')}
    missing = [target for target in targets if target not in passed]
    if code != 0 or missing:
        said = [line for line in lines if not line.startswith('OK ')] or [f'exit {code}: {(output or "").strip()[-200:]}']
        raise aw.AwError('the build volume copies cannot be written safely (asked of the volume, read-only; nothing '
                         'was written): ' + '; '.join(said[:8]))
    return lines


def write_pool_files(config, data, runner=None, targets=None):
    """Writes DATA to every working-version copy in the build volume (one container per file; the container checks
    again that the copy's folder is inside the mount) and reads back each copy's SHA-256. A copy that fails, reads
    back other bytes or is cut off (its container or the channel to it went away) is reported with ok False and its
    reason; the other copies are still written."""
    targets = pool_targets(config) if targets is None else list(targets)
    expected = sha256_bytes(data)
    results = []
    for index, target in enumerate(targets):
        command = pool_command(config, f'publish-version-{index}', POOL_SCRIPT, target)
        try:
            code, output = (runner or run_with_input)(command, data)
        except Exception as exc:  # noqa: BLE001 - an interrupted copy is reported by name, never left half-told
            code, output = None, f'interrupted: {type(exc).__name__}: {exc}'
        match = re.search(r'\b([0-9a-f]{64})\b', output or '')
        got = match.group(1) if match else None
        ok = code == 0 and got == expected
        detail = (output or '').strip()[-300:]
        if code == 0 and not ok:
            detail = f'read back SHA-256 {got or "none"}, written {expected}' + (f'; {detail}' if detail else '')
        results.append({'file': target, 'ok': ok, 'sha256': got, 'exit': code, 'detail': detail})
    return results


# --------------------------------------------------------------------------
# The working-version record (config working_version_file, and its copies in the build volume). One schema,
# config/schemas/aw-working-version-1.json, checked before every write and on the bytes read back after it. A
# publish derives every field afresh: version and head from the published commit, line and worktree from the
# checkout that holds it (its own git pointers), the time from the clock; nothing is carried over from the
# record it replaces.

def record_problems(record):
    """Why RECORD is not a working-version record ([] = it is): the aw-working-version-1 schema (the fields, their
    forms, no other field), and every text on one line with no padding around it."""
    if not isinstance(record, dict):
        return ['$: the record is not a JSON object']
    problems = aw.validate(record, aw.schema(RECORD_SCHEMA))
    for key, value in record.items():
        if isinstance(value, str) and (value != value.strip() or '\n' in value or '\r' in value):
            problems.append(f'$.{key}: a line break or padding around the text')
    return problems


def checked_record(record, what):
    problems = record_problems(record)
    if problems:
        raise aw.AwError(f'the working-version record {what} does not validate against {RECORD_SCHEMA}: '
                         + '; '.join(problems[:5]))
    return record


def record_bytes(record):
    return (json.dumps(record, ensure_ascii=False) + '\n').encode('utf-8')


def write_record(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + f'.tmp-{os.getpid()}')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def read_back(path, data):
    """The record file PATH read back after writing DATA: {'file', 'sha256', 'ok', 'detail'}; ok = the same SHA-256
    as DATA and a valid record."""
    try:
        back = Path(path).read_bytes()
    except OSError as exc:
        return {'file': str(path), 'sha256': None, 'ok': False, 'detail': f'cannot read it back: {exc}'}
    digest = sha256_bytes(back)
    if digest != sha256_bytes(data):
        return {'file': str(path), 'sha256': digest, 'ok': False,
                'detail': f'read back SHA-256 {digest}, written {sha256_bytes(data)}'}
    try:
        problems = record_problems(json.loads(back.decode('utf-8')))
    except (UnicodeDecodeError, ValueError) as exc:
        problems = [f'not JSON: {exc}']
    return {'file': str(path), 'sha256': digest, 'ok': not problems, 'detail': '; '.join(problems[:5])}


def path_aliases(config):
    """broadcast.path_aliases, [[WRITTEN, LOCAL], ...]: for a checkout seen under another mount point than the one
    its git pointers were written with (a container that mounts the same folders elsewhere). A pointer path that
    starts with WRITTEN is read at LOCAL, and the record names the checkout in the WRITTEN form, as its pointers do."""
    pairs = []
    for item in settings(config).get('path_aliases') or []:
        if not (isinstance(item, (list, tuple)) and len(item) == 2
                and all(isinstance(part, str) and part.strip('/\\') for part in item)):
            raise aw.AwError(f'broadcast.path_aliases: {item!r} is not a [written, local] pair of folders')
        pairs.append(tuple(part.replace('\\', '/').rstrip('/') for part in item))
    return pairs


def aliased(path, pairs, to_written=False):
    """PATH (forward slashes) with its first matching alias prefix swapped: written -> local, or back."""
    text = str(path).replace('\\', '/')
    for written, local in pairs:
        old, new = (local, written) if to_written else (written, local)
        if text.lower() == old.lower() or text.lower().startswith(old.lower() + '/'):
            return new + text[len(old):]
    return text


def read_pointer(path, what):
    try:
        return Path(path).read_text(encoding='utf-8').strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise aw.AwError(f'cannot read {what} {path}: {exc}; nothing was written') from None


def pointed(text, pairs, base):
    """A path read from a git pointer file as a local path: the aliases applied, a relative one read from BASE."""
    path = Path(aliased(text, pairs))
    return path if path.is_absolute() else Path(base) / path


def same_place(one, two):
    return os.path.normcase(str(Path(one).resolve())) == os.path.normcase(str(Path(two).resolve()))


def checkout_pointers(config, repo):
    """{'admin', 'named'}: the git admin folder of the checkout REPO, read from both of its pointers before any git
    command runs: its .git names the admin folder (a linked checkout's "gitdir: ADMIN" file; the main checkout's own
    .git folder), and that folder's gitdir file must point back at this checkout's .git. The admin folder is never
    guessed from the checkout's folder name (two checkouts with the same folder name in different parents have
    different admin folders); broadcast.path_aliases maps pointers written under another mount point. Every git
    command of a publish then names this one folder (--git-dir), so a GIT_DIR in the environment changes nothing."""
    pairs = path_aliases(config)
    repo = Path(repo)
    dotgit = repo / '.git'
    if dotgit.is_dir():
        return {'admin': dotgit.as_posix(), 'named': dotgit.as_posix()}
    if not dotgit.is_file():
        raise aw.AwError(f'{repo.as_posix()} is not a git checkout (no .git): the record names the checkout a commit is '
                         'published from; nothing was written')
    text = read_pointer(dotgit, 'the git pointer')
    if not text.startswith('gitdir:'):
        raise aw.AwError(f'{dotgit} is not a git pointer (no "gitdir:" line): cannot tell which checkout this is; '
                         'nothing was written')
    named = text[len('gitdir:'):].strip()
    admin = pointed(named, pairs, repo)
    if not admin.is_dir():
        raise aw.AwError(f'{dotgit} names the git admin folder {named}, which is not there ({admin.as_posix()}): a '
                         'checkout seen under another mount point needs broadcast.path_aliases; nothing was written')
    back = read_pointer(admin / 'gitdir', "the admin folder's pointer back")
    if not same_place(pointed(back, pairs, admin), dotgit):
        raise aw.AwError(f'the checkout {repo.as_posix()} names the git admin folder {named}, but that folder points '
                         f'back at {back}, not at this checkout: another checkout owns it; nothing was written')
    return {'admin': admin.as_posix(), 'named': named}


def git_at(admin, repo, *args):
    """A git command in the checkout REPO through its own admin folder ADMIN (checkout_pointers)."""
    return aw.git(repo, f'--git-dir={admin}', *args)


def ancestor_at(admin, repo, commit, rev):
    """True when COMMIT is REV or one of its ancestors, False when not (or when either does not resolve), both read
    through the admin folder ADMIN."""
    one = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'{commit}^{{commit}}')
    two = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'{rev}^{{commit}}')
    if not one or not two:
        return False
    return (git_at(admin, repo, 'merge-base', one, two) or '').lower() == one.lower()


def object_names(admin, repo, ident):
    """The full name of every object of the checkout's repository whose name starts with IDENT (4 to 40 hex)."""
    ident = str(ident or '').lower()
    if not re.fullmatch(r'[0-9a-f]{4,40}', ident):
        return []
    return (git_at(admin, repo, 'rev-parse', f'--disambiguate={ident}') or '').split()


def resolve_commit(admin, repo, commit):
    """The full name of the commit COMMIT names in the checkout's repository: a hex id must name exactly one object,
    and that object a commit; any other name (a branch, HEAD) is resolved by git."""
    text = str(commit or '').strip()
    if re.fullmatch(r'[0-9a-fA-F]{4,40}', text):
        names = object_names(admin, repo, text)
        if len(names) != 1:
            raise aw.AwError(f'commit {text} ' + ('does not resolve' if not names else
                                                  f'is ambiguous ({len(names)} objects start with it)')
                             + f' in {repo}: give more digits; nothing was written')
        text = names[0]
    full = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'{text}^{{commit}}')
    if not full:
        raise aw.AwError(f'commit {commit} does not resolve to a commit in {repo}')
    return full.lower()


def checkout_fields(config, repo, full, version, pointers=None):
    """{'line', 'worktree', 'admin'} for the working-version record, derived afresh from the checkout REPO that a
    publish of the commit FULL (VERSION 'vX.Y.Z[-devN]') comes from, and the checks that make it that checkout.
    Raises aw.AwError, naming the problems, before anything is written, unless:
    - its two git pointers agree (checkout_pointers);
    - it is on a branch (HEAD "ref: refs/heads/BRANCH" in that admin folder) whose tip is exactly FULL: an older
      commit of a branch that moved on, or any other commit, is refused;
    - its VERSION file says the version FULL publishes (each with at most one leading v removed)."""
    pairs = path_aliases(config)
    repo = Path(repo)
    pointers = pointers or checkout_pointers(config, repo)
    admin = pointers['admin']
    problems = []
    head = read_pointer(Path(admin) / 'HEAD', 'the checkout HEAD')
    branch = head[len(BRANCH_HEAD):].strip() if head.startswith(BRANCH_HEAD) else ''
    if not branch:
        problems.append(f'the checkout {repo.as_posix()} is not on a branch (HEAD {head[:40]}): the record names the '
                        'line the published commit is the tip of')
    else:
        tip = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'refs/heads/{branch}^{{commit}}')
        if not tip:
            problems.append(f'the branch {branch} of the checkout {repo.as_posix()} does not resolve')
        elif tip.lower() != full.lower():
            older = ancestor_at(admin, repo, full, tip)
            problems.append(f'the checkout {repo.as_posix()} is on {branch} at {tip[:12]}, not at the gated commit '
                            f'{full[:12]}' + (' (an older commit of a branch that moved on)' if older else '')
                            + ': publish the tip that passed its gate, from the checkout that holds it')
    try:
        on_disk = (repo / 'VERSION').read_text(encoding='utf-8').strip()
    except (OSError, UnicodeDecodeError) as exc:
        on_disk = f'unreadable ({exc})'
    if bare_version(on_disk) != bare_version(version):
        problems.append(f'the checkout {repo.as_posix()} holds VERSION {on_disk}, the gated commit {full[:7]} '
                        f'publishes {bare_version(version)}: that is not the checkout of this commit')
    if problems:
        raise aw.AwError('; '.join(problems) + '; nothing was written')
    return {'line': branch, 'worktree': aliased(repo.as_posix(), pairs, to_written=True), 'admin': admin}


# --------------------------------------------------------------------------
# The publication record (state_dir/aw-publication.json): the last publish, staged before the integration ref
# moves (the exact record bytes, the head note entry, the copies) and its state after it. A publish that failed
# after the ref moved is finished by `aw publish --resume`, once, from this record; nothing else is published
# meanwhile, and sync-version refuses to spread a record that is not the published one.

def publication_path(config):
    return aw.state_dir(config) / PUBLICATION


def publication(config):
    """The last publication record, or None. Other tools may read it (the exact record bytes and their SHA-256, the
    copies, the status) instead of writing the working-version record themselves."""
    path = publication_path(config)
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise aw.AwError(f'the publication record {path} is unreadable: {exc}; nothing was written') from None
    missing = [key for key in ('full', 'head', 'version', 'status', 'admin', 'repo') if not document.get(key)] \
        if isinstance(document, dict) else ['all']
    if missing or document.get('schema') != PUBLICATION_SCHEMA or document.get('status') not in PUBLICATION_STATES:
        raise aw.AwError(f'the publication record {path} is not an {PUBLICATION_SCHEMA} record '
                         f'(missing: {", ".join(missing) or "-"}); nothing was written')
    return document


def save_publication(config, document, claim=False):
    """Writes the attempt DOCUMENT. A record of another attempt is never overwritten, except by a new attempt
    (CLAIM) when that one is finished; so the state of an attempt that moved the ref is never lost."""
    path = publication_path(config)
    on_disk = publication(config)
    if on_disk and on_disk.get('attempt') != document.get('attempt') and (not claim or unfinished(on_disk)):
        raise aw.AwError(f'the publication record {path} belongs to another attempt ({on_disk.get("attempt") or "-"}: '
                         f'{on_disk["head"]}, {on_disk["status"]}); it was left as it is')
    document['changed'] = aw.stamp()
    aw.write_json(path, document)


def ref_value(admin, repo, ref):
    """The commit the branch REF is at, '' when there is no such branch, None when git gave no answer (a failure or
    a timeout: unknown, never taken for 'not moved')."""
    out = git_at(admin, repo, 'for-each-ref', '--format=%(refname) %(objectname)', f'refs/heads/{ref}')
    if out is None:
        return None
    for line in out.splitlines():
        name, _, value = line.strip().partition(' ')
        if name == f'refs/heads/{ref}':
            return value.lower()
    return ''


def ref_at(pub):
    """The commit the publication's integration ref is at ('' none, None unknown)."""
    return ref_value(pub['admin'], pub['repo'], pub['ref']) if pub.get('ref') else ''


def unfinished(pub):
    """True when the publication PUB moved (or may have moved) the integration ref and was not finished."""
    if not pub:
        return False
    if pub['status'] in UNFINISHED:
        return True
    return pub['status'] == 'staged' and bool(pub.get('ref')) and ref_at(pub) in (None, pub['full'])


def committed_path(config):
    return aw.state_dir(config) / COMMITTED


def committed(config):
    """The last FINISHED publication (its commit, version, line, worktree and record SHA-256), or None. It is kept
    apart from the attempts, so an attempt that is abandoned or fails never takes away the last good identity."""
    path = committed_path(config)
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise aw.AwError(f'the record of the last finished publication {path} is unreadable: {exc}') from None
    if not isinstance(document, dict) or document.get('schema') != COMMITTED_SCHEMA \
            or not all(document.get(key) for key in ('full', 'head', 'version')):
        raise aw.AwError(f'{path} is not an {COMMITTED_SCHEMA} record')
    return document


def save_committed(config, pub):
    aw.write_json(committed_path(config), {
        'schema': COMMITTED_SCHEMA, 'full': pub['full'], 'head': pub['head'], 'version': pub['version'],
        'line': pub['line'], 'worktree': pub['worktree'], 'record_file': pub['record_file'],
        'record_sha256': pub['record_sha256'], 'targets': pub['targets'], 'message': pub.get('message'),
        'attempt': pub.get('attempt'), 'finished': aw.stamp()})


def pins(config):
    """What a publication's writes go to, as the config says now: a resume refuses when any of it changed."""
    build = config.get('build') or {}
    return {'integration_ref': config.get('integration_ref') or None,
            'working_version_file': str(config['working_version_file']) if config.get('working_version_file') else None,
            'integration_head_file': (str(config['integration_head_file']) if config.get('integration_head_file')
                                      else None),
            'build.volume': build.get('volume'), 'build.mount': str(build.get('mount', '/vol')),
            'pool_working_version_files': list(settings(config).get('pool_working_version_files') or [])}


def put_in_service(final, staged, data):
    """FINAL holds DATA afterwards: already, by renaming the staged copy into place, or written anew."""
    final, staged = Path(final), Path(staged)
    if final.is_file() and sha256_file(final) == sha256_bytes(data):
        return 'already'
    if staged.is_file() and sha256_file(staged) == sha256_bytes(data):
        os.replace(staged, final)
        return 'staged'
    write_record(final, data)
    return 'written'


def head_note_of(path):
    import aw_service
    return aw_service.published_integration({'integration_head_file': str(path)})


def stage(config, pub, data):
    """Writes the publication's local files beside their places (the record and the head note as they will be) and
    the publication record, each read back and checked, before the integration ref moves. Raises aw.AwError when
    one cannot be staged: then nothing was put in service and the ref did not move."""
    try:
        if pub['record_file']:
            write_record(pub['staged_record'], data)
            back = read_back(pub['staged_record'], data)
            if not back['ok']:
                raise aw.AwError(f'the staged record {pub["staged_record"]} did not read back as written '
                                 f'({back["detail"]})')
        if pub['head_file']:
            head = Path(pub['head_file'])
            base = head.read_bytes() if head.is_file() else b''
            note = pub['head_entry'].encode('utf-8') + base
            write_record(pub['staged_head'], note)
            staged = head_note_of(pub['staged_head'])
            if sha256_file(pub['staged_head']) != sha256_bytes(note) or not staged \
                    or not same_commit(staged['head'], pub['full']):
                raise aw.AwError(f'the staged head note {pub["staged_head"]} did not read back as written')
            pub.update(head_base_sha256=sha256_bytes(base), head_sha256=sha256_bytes(note))
        save_publication(config, pub, claim=True)
        if publication(config).get('record_sha256') != pub['record_sha256']:
            raise aw.AwError(f'the publication record {publication_path(config)} did not read back as written')
    except (OSError, ValueError) as exc:
        raise aw.AwError(f'could not stage the publication of {pub["head"]} ({type(exc).__name__}: {exc}): nothing '
                         'was put in service and the integration ref did not move') from None
    except aw.AwError as exc:
        raise aw.AwError(f'could not stage the publication of {pub["head"]}: {exc}; nothing was put in service and '
                         'the integration ref did not move') from None


def put_head_note(pub):
    """The PUBLISHED entry of the publication on top of the head note (the staged note when the file is still the
    one it was staged on; otherwise the entry on top of the file as it is now)."""
    head = Path(pub['head_file'])
    now = head_note_of(head)
    if now and same_commit(now['head'], pub['full']):
        return 'already'
    base = head.read_bytes() if head.is_file() else b''
    if sha256_bytes(base) == pub.get('head_base_sha256'):
        return put_in_service(head, pub['staged_head'], pub['head_entry'].encode('utf-8') + base)
    write_record(head, pub['head_entry'].encode('utf-8') + base)
    return 'written'


def base_document(pub, status, **fields):
    document = {'head': pub['head'], 'full': pub['full'], 'version': pub['version'], 'gate': pub['gate'],
                'ref': pub.get('ref'), 'previous_ref': (pub.get('ref_old') or '')[:7] or None, 'message': None,
                'to': [], 'record': None, 'record_text': pub.get('record_text'), 'pool': [], 'notes': [],
                'failures': [], 'status': status, 'closed': [], 'holds_left': [], 'proposals': [],
                'hold_level': bool(pub.get('hold_level')), 'publication': None}
    document.update(fields)
    return document


def publication_entry(register, pub):
    """The new-builder entry of the publication PUB (its commit and gate) in REGISTER, or None."""
    for entry in reversed(register['messages']):
        message = entry['message']
        if message['kind'] == NEW_BUILDER and message.get('commit') == pub['head'] \
                and (message.get('gate') or {}).get('sha256') == pub['gate']['sha256']:
            return entry
    return None


def announcement(pub, register, msg_id, recipients):
    """The new-builder entry of PUB as it is recorded before any delivery: status pending, no recipient delivered,
    the calls it will close named in the message but not yet closed (so no hold is lifted before every recipient has
    the message)."""
    short, sender, evidence = pub['head'], pub['sender'], pub['gate']
    fix_ids, close_ids, ref, version = set(pub['fix_ids']), set(pub['close_ids']), pub.get('ref'), pub['version']
    contains = pub['contains']
    closing, proposals = [], []
    for entry in open_calls(register):
        ids = set(entry['message']['ids'])
        if entry['message']['id'] in close_ids or (ids and ids <= fix_ids):
            closing.append(entry)
            for job, record in sorted(entry['recipients'].items()):
                answer = record.get('reply') or {}
                if answer.get('answer') in ('proposal', 'commit'):
                    said = ' '.join(part for part in (answer.get('commit'), answer.get('text')) if part)
                    proposals.append(f'{job}: {said}')
    closing_ids = [entry['message']['id'] for entry in closing]
    still = [entry['message']['id'] for entry in open_holds(register) if entry['message']['id'] not in closing_ids]
    level = bool(pub.get('hold_level') or any(entry['message']['kind'] == 'builder-bug' or entry['message']['hold']
                                              for entry in closing))
    merge = f'git merge {ref}' if ref else f'git merge {short}'
    text = (f'NEW BUILDER {short} ({version}), published {aw.stamp()} by {sender} after aw gate '
            f'{evidence["number"]} ({evidence["tests_run"]} tests, 0 failures). Contains: {contains}.')
    if closing:
        text += ' Closes: ' + ', '.join(f'{entry["message"]["id"]} ({", ".join(entry["message"]["ids"])})'
                                        for entry in closing) + '.'
    text += (' Proposals received: ' + '; '.join(proposals) + '.' if proposals
             else ' No fix proposals came in: well, here is the new version.')
    text += (f' Merge it at your next checkpoint (never mid-build or mid-test): {merge}, then gate.'
             f' If you cannot yet, reply with why and when: aw reply {msg_id} --defer "why; when";'
             f' until you merged or replied, aw gate and aw request refuse a base without {short}.')
    if level:
        text += ' HOLD-LEVEL builder fix: no build on a base without it, deferral or not.'
    if still:
        text += f' BUILD HOLD still in force for: {", ".join(still)}.'
    message = aw.checked({
        'schema': 'aw-message-1', 'id': msg_id, 'kind': NEW_BUILDER, 'time': aw.stamp(), 'version': version,
        'integration_head': short, 'ids': sorted(fix_ids), 'summary': f'new builder {short}: {contains}',
        'hold': bool(still), 'reply_by': None, 'from': sender, 'text': text, 'reply_how': REPLY_HOW.format(id=msg_id),
        'commit': short, 'contains': contains, 'closes': closing_ids, 'hold_level': level,
        'gate': {key: evidence[key] for key in ('result', 'sha256', 'number', 'tests_run')}}, 'aw-message-1')
    return {'message': message, 'status': 'pending', 'closed': None, 'closed_by': None, 'fixed_ids': [],
            'proposals': proposals, 'publication': pub.get('attempt'),
            'recipients': {job: {'worktree': path, 'delivered': None, 'read': None, 'reply': None, 'replies': []}
                           for job, path in sorted(recipients.items())}}


def entry_by_id(register, msg_id):
    for entry in register['messages']:
        if entry['message']['id'] == msg_id:
            return entry
    raise aw.AwError(f'the register lost the message {msg_id}')


def finalize(config, pub):
    """The announcement of PUB, once: (entry, outcome, failures).
    a. ONE new-builder entry under one message id, recorded pending with its recipients (found again on a resume,
       never recorded twice);
    b. each recipient not yet delivered gets its inbox file, read back before its delivery is recorded; a failure
       is named and the other recipients still get theirs; a resume retries only the missing ones;
    c. only when every recipient has it are the calls closed and their holds lifted, and the entry posted.
    FAILURES lists every delivery that did not happen (then nothing of c. was done)."""
    sender = pub['sender']
    entry = publication_entry(load_register(config), pub)
    recipients = holders(config, exclude={sender}) if entry is None else None
    with aw.Lock(config, sender):
        register = load_register(config)
        entry = publication_entry(register, pub)
        if entry is None:
            msg_id = f'msg-{register["next_seq"]}'
            register['next_seq'] += 1
            entry = announcement(pub, register, msg_id, recipients)
            register['messages'].append(entry)
            save_register(config, register)
    msg_id, message = entry['message']['id'], entry['message']
    if pub.get('message') != msg_id:
        pub['message'] = msg_id
        save_publication(config, pub)
    failures = []
    for job in sorted(entry['recipients']):
        if entry['recipients'][job].get('delivered'):
            continue
        try:
            folder = aw.state_dir(config) / 'inbox' / safe_job(job)
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f'{msg_id}.json'
            document = aw.checked(dict(message, to=job), 'aw-message-1')
            aw.write_json(path, document)
            if json.loads(path.read_text(encoding='utf-8')) != document:
                raise OSError(f'{path} did not read back as written')
            with aw.Lock(config, sender):
                register = load_register(config)
                entry = entry_by_id(register, msg_id)
                entry['recipients'][job]['delivered'] = aw.stamp()
                save_register(config, register)
        except Exception as exc:  # noqa: BLE001 - every missed delivery is named; the others still go out
            failures.append(f'INCOMPLETE ANNOUNCEMENT: {msg_id} was not delivered to {job} ({type(exc).__name__}: '
                            f'{exc}); no call was closed and no hold lifted')
    if failures:
        return entry, None, failures
    with aw.Lock(config, sender):
        register = load_register(config)
        entry = entry_by_id(register, msg_id)
        if entry['status'] == 'pending':
            closes, fix_ids = set(entry['message'].get('closes') or []), set(pub['fix_ids'])
            for call in open_calls(register):
                ids = set(call['message']['ids'])
                call['fixed_ids'] = sorted(set(call.get('fixed_ids') or []) | (ids & fix_ids))
                if call['message']['id'] in closes:
                    call.update(status='closed', closed=aw.stamp(), closed_by=msg_id)
            entry['status'] = 'posted'
            save_register(config, register)
        holds_left = [item['message']['id'] for item in open_holds(register)]
    return entry, {'closed': list(entry['message'].get('closes') or []), 'holds_left': holds_left,
                   'proposals': list(entry.get('proposals') or []),
                   'hold_level': bool(entry['message'].get('hold_level'))}, []


def head_note_problems(pub):
    """Why the head note does not hold, as its newest PUBLISHED entry, the entry PUB wrote (empty = it does). Read
    with the parser every other reader of the note uses (aw_service.published_entry), so this and the service see
    the same entry: an actual entry, the same line as staged, and its commit, VERSION and gate those of PUB."""
    import aw_service
    staged = aw_service.published_entry(pub.get('head_entry') or '')
    try:
        newest = aw_service.published_entry(Path(pub['head_file']).read_text(encoding='utf-8'), pub['head_file'])
    except (OSError, UnicodeDecodeError) as exc:
        return [f'the note cannot be read ({type(exc).__name__}: {exc})']
    if newest is None:
        return ['the note holds no PUBLISHED entry']
    if staged is None:
        return ['the publication holds no staged PUBLISHED entry to compare it with']
    wrong = []
    if newest['line'] != staged['line']:
        wrong.append(f'it is {newest["line"]!r}; it wrote {staged["line"]!r}')
    if newest['head'] != pub['head'] or not same_commit(newest['head'], pub['full']):
        wrong.append(f'it names the commit {newest["head"]}, not {pub["head"]}')
    version = re.search(r'\(VERSION ([^;)\s]+)', newest['line'])
    if not version or bare_version(version.group(1)) != bare_version(pub['version']):
        wrong.append(f'it names VERSION {version.group(1) if version else "none"}, not {pub["version"]}')
    gate = re.search(r'\(aw gate (\d+) PASSED\)', newest['line'])
    if not gate or int(gate.group(1)) != int(pub['gate']['number']):
        wrong.append(f'it names aw gate {gate.group(1) if gate else "none"}, not {pub["gate"]["number"]}')
    return wrong


def late_reply(job, record):
    """Whether RECORD is what reply() writes for JOB answering a message it was never sent: marked late, with no
    worktree and no delivery, read, and a reply history whose last answer is the current one and names JOB."""
    if not isinstance(record, dict) or record.get('late') is not True:
        return False
    replies = record.get('replies')
    answer = record.get('reply')
    return (record.get('worktree') is None and record.get('delivered') is None and bool(record.get('read'))
            and isinstance(replies, list) and bool(replies) and isinstance(answer, dict)
            and replies[-1] == answer and answer.get('requester') == job)


def announcement_problems(config, pub, register):
    """Why REGISTER and the inbox files do not hold the announcement of PUB exactly as it was saved with the attempt
    when it went out (empty = they do; ['missing'] = its id is not in the register). The saved announcement is the
    reference: the message itself, its status, attempt, proposals and every recipient's worktree and delivery stamp
    (what a holder did since, read and reply, may change and is not compared; a job that was never sent it and
    answered later, late_reply, is kept in the register and left out of the roster); exactly one entry under its id and
    one new-builder entry of this commit and gate; each inbox file whole, as finalize wrote it; the calls it closes
    the ones the attempt recorded, each closed by it and no longer held. Reads only."""
    msg_id = pub['announced']
    saved = pub.get('announced_entry') or {}
    told = pub.get('announced_outcome') or {}
    messages = register['messages']
    found = [entry for entry in messages if entry['message']['id'] == msg_id]
    if not found:
        return ['missing']
    if not saved.get('message'):
        return ['the attempt holds no copy of the announcement to check it against']
    problems = []
    if len(found) != 1:
        problems.append(f'the register holds {len(found)} messages under the id {msg_id}')
    same = [entry for entry in messages if entry['message']['kind'] == NEW_BUILDER
            and entry['message'].get('commit') == pub['head']
            and (entry['message'].get('gate') or {}).get('sha256') == pub['gate']['sha256']]
    if len(same) != 1:
        problems.append(f'the register holds {len(same)} new-builder messages of this commit and gate')
    entry, message = found[0], saved['message']
    if entry['message'] != message:
        keys = sorted(key for key in set(entry['message']) | set(message)
                      if entry['message'].get(key) != message.get(key))
        problems.append(f'its message differs from the one announced ({", ".join(keys)})')
    if entry.get('status') != 'posted':
        problems.append(f'its status is {entry.get("status")}, not posted')
    if entry.get('publication') != pub.get('attempt') or saved.get('publication') != pub.get('attempt'):
        problems.append('it belongs to another attempt')
    if list(entry.get('proposals') or []) != list(saved.get('proposals') or []):
        problems.append('its proposals are not the ones announced')
    now, kept = entry.get('recipients') or {}, saved.get('recipients') or {}
    # a job that was never sent the message may answer it later (reply records it as late); that is no delivery,
    # so it is left out of the roster compared here, and only then: everyone delivered to is compared exactly
    roster = sorted(job for job in now if job in kept or not late_reply(job, now[job]))
    if roster != sorted(kept) or sorted(kept) != sorted(told.get('to') or []):
        problems.append(f'its recipients {", ".join(roster) or "-"} are not the ones it was delivered to '
                        f'({", ".join(sorted(kept)) or "-"})')
    for job in sorted(kept):
        here = now.get(job) or {}
        if not kept[job].get('delivered') or (here.get('worktree'), here.get('delivered')) != \
                (kept[job].get('worktree'), kept[job].get('delivered')):
            problems.append(f'the delivery to {job} is not the one recorded')
        path = aw.state_dir(config) / 'inbox' / safe_job(job) / f'{msg_id}.json'
        try:
            held = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            held = f'{type(exc).__name__}'
        if held != dict(message, to=job):
            problems.append(f'the inbox file {path} is not the message as it was delivered to {job}')
    closes = list(entry['message'].get('closes') or [])
    if closes != list(told.get('closed') or []) or list(message.get('closes') or []) != closes:
        problems.append(f'it closes {", ".join(closes) or "-"}, the attempt recorded '
                        f'{", ".join(told.get("closed") or []) or "-"}')
    held = {item['message']['id'] for item in open_holds(register)}
    for call_id in told.get('closed') or []:
        calls = [item for item in messages if item['message']['id'] == call_id]
        if len(calls) != 1 or calls[0].get('status') != 'closed' or calls[0].get('closed_by') != msg_id \
                or not calls[0].get('closed') or call_id in held:
            problems.append(f'the call {call_id} is not closed by it')
    return problems


def recover_announced(config, pub):
    """The resume of a publication that was announced in full (every recipient had the message, its calls were
    closed) but whose record of the finished publication (aw-published.json) was not written. READ ONLY apart from
    that record and the attempt's own: nothing is written again and nothing is posted again. It checks that the
    record still reads back as announced, that the newest PUBLISHED entry of the head note, read as the service
    reads it, is exactly the one this publication staged (head_note_problems), and that the register and the inbox
    files hold the announcement exactly as it was saved with the attempt (announcement_problems). Missing,
    unreadable or inconsistent evidence is a failure that keeps the delivery outcome as it was announced; it is
    never recreated."""
    msg_id = pub['announced']
    told = dict(pub.get('announced_outcome') or {})
    to = list(told.get('to') or [])
    data = pub['record_text'].encode('utf-8') if pub.get('record_text') is not None else None
    failures, written = [], None
    if pub['record_file']:
        written = dict(read_back(pub['record_file'], data), line=pub['line'], worktree=pub['worktree'])
        if not written['ok']:
            failures.append(f'the working-version record {pub["record_file"]} no longer reads back as it was '
                            f'announced ({written["detail"]})')
    if pub['head_file']:
        wrong = head_note_problems(pub)
        if wrong:
            failures.append(f'the newest PUBLISHED entry of {pub["head_file"]} is not the one this publication wrote '
                            f'({"; ".join(wrong)})')
    register = None
    try:
        register = load_register(config)
        problems = announcement_problems(config, pub, register)
    except Exception as exc:  # noqa: BLE001 - an unreadable register is missing evidence, never a crash
        register, problems = None, [f'the register {register_path(config)} cannot be read ({type(exc).__name__}: '
                                    f'{exc})']
    if problems and problems[0] == 'missing':
        failures.append(f'the announced message {msg_id} is not in the register; it is not posted again')
    elif problems:
        failures.append(f'the announced message {msg_id} does not match what was announced: ' + '; '.join(problems)
                        + '; nothing is posted again')
    if 'holds_left' in told:
        holds = list(told['holds_left'])
    else:
        holds = [item['message']['id'] for item in open_holds(register)] if register is not None else []
    outcome = {'closed': list(told.get('closed') or []), 'proposals': list(told.get('proposals') or []),
               'hold_level': bool(told.get('hold_level'))}
    if not failures:
        try:
            save_committed(config, pub)
        except Exception as exc:  # noqa: BLE001
            failures.append(f'the record of the finished publication {committed_path(config)} could not be written '
                            f'({type(exc).__name__}: {exc})')
    if failures:
        pub.update(status='failed', failures=failures)
        try:
            save_publication(config, pub)
        except Exception:  # noqa: BLE001 - the moved ref and the announced id stay; the next resume reads them again
            pass
        document = base_document(
            pub, 'failed', message=msg_id, to=to, record=written, failures=failures, holds_left=holds, delivered=to,
            pending_message=None,
            notes=failures + [f'NOT FINISHED: the new-builder message {msg_id} was delivered to {", ".join(to) or "nobody"}'
                              f', the calls {", ".join(outcome["closed"]) or "-"} were closed and the holds left are '
                              f'{", ".join(holds) or "none"}; what is on disk does not match it, so the record of the '
                              'finished publication was not written and nothing was written or posted again; put it '
                              'back, then aw publish --resume'],
            publication=str(publication_path(config)), resume='aw publish --resume', **outcome)
        aw.log_trial(config, 'publish', requester=pub['sender'], version=pub['version'], commit=pub['head'],
                     publish=document, incomplete=failures)
        return document
    pub.update(status='published', message=msg_id, finished=aw.stamp(), failures=[])
    notes = [f'the announcement {msg_id} was complete; only the record of the finished publication was written now']
    try:
        save_publication(config, pub)
    except Exception as exc:  # noqa: BLE001
        notes.append(f'the publication record {publication_path(config)} could not be marked published '
                     f'({type(exc).__name__}: {exc}); the record of the finished publication is written')
    document = base_document(pub, 'passed', message=msg_id, to=to, record=written, holds_left=holds, notes=notes,
                             publication=str(publication_path(config)), **outcome)
    aw.log_trial(config, 'publish', requester=pub['sender'], version=pub['version'], commit=pub['head'],
                 publish=document)
    return document


def complete(config, pub, runner=None):
    """After the integration ref moved: the record, then every build volume copy, then the head note, each read
    back; only when all of them are verified are the calls closed, their holds lifted and the new-builder message
    posted (once). Any failure on the way is caught and named: the publication is saved as failed, a failed trial
    is logged, nothing is announced and the calls and holds stay as they were; `aw publish --resume` finishes it."""
    if pub.get('announced'):
        return recover_announced(config, pub)
    data = pub['record_text'].encode('utf-8') if pub.get('record_text') is not None else None
    failures, pool, written = [], [], None
    notes = [] if pub.get('ref') else ['no integration_ref in the config: no git ref moved']
    pub.setdefault('attempts', []).append(aw.stamp())
    # a. the record
    if pub['record_file']:
        try:
            put_in_service(pub['record_file'], pub['staged_record'], data)
            written = dict(read_back(pub['record_file'], data), line=pub['line'], worktree=pub['worktree'])
            if not written['ok']:
                failures.append(f'PARTIAL UPDATE: the working-version record {pub["record_file"]} did not read back as '
                                f'written ({written["detail"]})')
        except Exception as exc:  # noqa: BLE001 - after the ref moved every failure is named, never escapes
            written = {'file': pub['record_file'], 'sha256': None, 'ok': False, 'line': pub['line'],
                       'worktree': pub['worktree'], 'detail': f'{type(exc).__name__}: {exc}'}
            failures.append(f'PARTIAL UPDATE: the working-version record {pub["record_file"]} was not written '
                            f'({type(exc).__name__}: {exc})')
    else:
        notes.append('no working_version_file in the config: no working-version record written')
    # b. the build volume copies, only of a record that reads back as written
    if pub['targets'] and failures:
        failures[-1] += '; its build volume copies were not written'
    elif pub['targets']:
        try:
            pool = write_pool_files(config, data, runner, pub['targets'])
        except Exception as exc:  # noqa: BLE001
            pool = [{'file': '-', 'ok': False, 'sha256': None, 'exit': None, 'detail': f'{type(exc).__name__}: {exc}'}]
        bad = [item for item in pool if not item['ok']]
        if bad:
            failures.append(f'PARTIAL UPDATE: build volume working-version copies NOT updated ({len(pool) - len(bad)} of '
                            f'{len(pool)} written, SHA-256 {sha256_bytes(data)[:16]}...): ' + '; '.join(
                                f'{item["file"]}: {item["detail"] or item["exit"]}' for item in bad))
    # c. the integration head note: its PUBLISHED entry only after the record and every copy are verified
    if not failures and pub['head_file']:
        try:
            put_head_note(pub)
            now = head_note_of(pub['head_file'])
            if not now or not same_commit(now['head'], pub['full']):
                failures.append(f'PARTIAL UPDATE: the integration head note {pub["head_file"]} does not name '
                                f'{pub["head"]} after it was written')
        except Exception as exc:  # noqa: BLE001
            failures.append(f'PARTIAL UPDATE: the integration head note {pub["head_file"]} was not written '
                            f'({type(exc).__name__}: {exc})')
    elif not pub['head_file']:
        notes.append('no integration_head_file in the config: no head note written')
    if not failures:
        try:
            pub['status'] = 'finalizing'
            save_publication(config, pub)
        except Exception as exc:  # noqa: BLE001
            failures.append(f'the publication record {publication_path(config)} could not be saved before the '
                            f'announcement ({type(exc).__name__}: {exc})')
    entry = outcome = None
    if not failures:
        try:
            entry, outcome, missed = finalize(config, pub)
            failures.extend(missed)
        except Exception as exc:  # noqa: BLE001 - an announcement that broke off is named and resumable
            failures.append(f'INCOMPLETE ANNOUNCEMENT: {type(exc).__name__}: {exc}; no call was closed and no hold '
                            'lifted')
    if not failures:
        pub['announced'] = entry['message']['id']
        pub['announced_outcome'] = {'to': sorted(entry['recipients']), 'closed': outcome['closed'],
                                    'holds_left': outcome['holds_left'], 'proposals': outcome['proposals'],
                                    'hold_level': outcome['hold_level']}
        # the announcement as it went out, the reference of a resume (what a holder does later is not kept here)
        pub['announced_entry'] = json.loads(json.dumps({
            'message': entry['message'], 'publication': entry.get('publication'),
            'proposals': list(entry.get('proposals') or []),
            'recipients': {job: {'worktree': record.get('worktree'), 'delivered': record.get('delivered')}
                           for job, record in sorted(entry['recipients'].items())}}))
        try:
            save_publication(config, pub)
        except Exception:  # noqa: BLE001 - the journal below is what counts; a resume finds the posted message
            pass
        try:
            save_committed(config, pub)
        except Exception as exc:  # noqa: BLE001
            failures.append(f'the record of the finished publication {committed_path(config)} could not be written '
                            f'({type(exc).__name__}: {exc})')
    if failures:
        pub.update(status='failed', failures=failures)
        try:
            save_publication(config, pub)
        except Exception as exc:  # noqa: BLE001
            failures.append(f'the publication record {publication_path(config)} could not be saved '
                            f'({type(exc).__name__}: {exc}); aw publish --resume finds the moved ref instead')
        held = [item['message']['id'] for item in open_holds(load_register(config))]
        pending = entry['message']['id'] if entry else None
        if outcome is not None:
            # the announcement is complete (every recipient has it, the calls are closed); only the journal failed:
            # say what was actually done
            to = sorted(entry['recipients'])
            document = base_document(
                pub, 'failed', message=pending, to=to, record=written, pool=pool, failures=failures, holds_left=held,
                closed=outcome['closed'], proposals=outcome['proposals'], hold_level=outcome['hold_level'],
                pending_message=None, delivered=to,
                notes=notes + failures + [f'NOT FINISHED: the new-builder message {pending} was delivered to '
                                          f'{", ".join(to) or "nobody"}, the calls {", ".join(outcome["closed"]) or "-"} '
                                          f'were closed and the holds left are {", ".join(held) or "none"}; only the '
                                          'record of the finished publication was not written; aw publish --resume '
                                          'writes it and changes nothing else'],
                publication=str(publication_path(config)), resume='aw publish --resume')
            aw.log_trial(config, 'publish', requester=pub['sender'], version=pub['version'], commit=pub['head'],
                         publish=document, incomplete=failures)
            return document
        document = base_document(
            pub, 'failed', record=written, pool=pool, failures=failures, holds_left=held, pending_message=pending,
            delivered=sorted(job for job, record in (entry or {}).get('recipients', {}).items() if record.get('delivered')),
            notes=notes + failures + [f'NOT FINISHED: the integration ref is at {pub["head"]}, but the new-builder '
                                      'message was not posted to every lease holder and no call was closed or hold '
                                      'lifted; finish it with: aw publish --resume'],
            publication=str(publication_path(config)), resume='aw publish --resume')
        aw.log_trial(config, 'publish', requester=pub['sender'], version=pub['version'], commit=pub['head'],
                     publish=document, incomplete=failures)
        return document
    pub.update(status='published', message=entry['message']['id'], finished=aw.stamp(), failures=[])
    try:
        save_publication(config, pub)
    except Exception as exc:  # noqa: BLE001 - the announcement went out; a resume reuses it, never posts again
        notes.append(f'the publication record {publication_path(config)} could not be marked published '
                     f'({type(exc).__name__}: {exc}): a resume finds the posted message and posts nothing more')
    document = base_document(pub, 'passed', message=entry['message']['id'], to=sorted(entry['recipients']),
                             record=written, pool=pool, notes=notes, publication=str(publication_path(config)),
                             **outcome)
    aw.log_trial(config, 'publish', requester=pub['sender'], version=pub['version'], commit=pub['head'],
                 publish=document)
    return document


def identity_problems(config, record, data):
    """Why the working-version RECORD (its bytes DATA) is not the published one ([] = it is): an unfinished
    publication; the bytes the last publication wrote; the head and version of the newest PUBLISHED entry."""
    pub = publication(config)
    if unfinished(pub):
        return [f'the publication of {pub["head"]} is not finished ({pub["status"]}): run aw publish --resume, which '
                'writes the record and its copies itself']
    problems = []
    import aw_service
    published = aw_service.published_integration(config)
    if not published:
        problems.append('there is no PUBLISHED entry in the integration head note to check it against')
        return problems
    head, known = str(record.get('head') or '').lower(), published['head'].lower()
    if len(head) < 7 or not (known.startswith(head) or head.startswith(known)):
        problems.append(f'its head {head or "-"} is not the published integration head {known}')
    match = re.search(r'\(VERSION ([^;)\s]+)', published.get('note') or '')
    if match and bare_version(match.group(1)) != str(record.get('working_version')):
        problems.append(f'its version {record.get("working_version")} is not the published {match.group(1)}')
    done = committed(config)
    if done:
        if not same_commit(done['full'], known):
            problems.append(f'the last finished publication is {done["head"]}, not the published integration head '
                            f'{known}')
        if sha256_bytes(data) != done.get('record_sha256'):
            problems.append(f'its SHA-256 {sha256_bytes(data)[:16]}... is not the '
                            f'{str(done.get("record_sha256"))[:16]}... the publication of {done["head"]} wrote')
    else:
        problems.extend(adoption_problems(config, record))
    return problems


def adoption_problems(config, record):
    """With no finished publication recorded: why the RECORD's own checkout does not confirm it ([] = it does): the
    checkout it names, read from its own pointers, is on the branch it names, at the commit it names (one object, a
    commit), the configured integration ref is at that commit, and the VERSION of that COMMIT (read from git, as a
    publish reads it), the checkout's VERSION file and the record's version agree. Missing or unreadable commit data
    is a refusal. All of it is decided before the build volume is touched."""
    where = str(record.get('worktree') or '')
    head = str(record.get('head') or '').lower()
    wanted = str(record.get('working_version') or '')
    lead = (f'no finished publication is recorded (a publish records one), and the record\'s own checkout {where or "-"} '
            'does not confirm it: ')
    try:
        repo = Path(aliased(where, path_aliases(config)))
        pointers = checkout_pointers(config, repo)
        admin = pointers['admin']
        names = object_names(admin, repo, head)
        if len(names) != 1:
            return [lead + f'its head {head or "-"} names {len(names)} objects there']
        full = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'{names[0]}^{{commit}}')
        if not full or full.lower() != names[0].lower():
            return [lead + f'its head {head} is not a commit there (or git could not read it)']
        committed_version = git_at(admin, repo, 'show', f'{names[0]}:VERSION')
        if not committed_version:
            return [lead + f'the VERSION of the commit {head} cannot be read (missing, or git gave no answer)']
        if bare_version(committed_version) != bare_version(wanted):
            return [lead + f'the commit {head} holds VERSION {committed_version.strip()}, the record says {wanted}']
        ref = config.get('integration_ref')
        if ref:
            at = ref_value(admin, repo, ref)
            if at is None:
                return [lead + f'the integration ref {ref} cannot be read']
            if at != names[0].lower():
                return [lead + f'the integration ref {ref} is at {at[:7] or "no commit"}, not at the record\'s {head}']
        fields = checkout_fields(config, repo, names[0], 'v' + bare_version(committed_version), pointers)
    except aw.AwError as exc:
        return [lead + str(exc)]
    if fields['line'] != record.get('line') or fields['worktree'] != where:
        return [lead + f'it is {fields["line"]} at {fields["worktree"]}, the record says {record.get("line")} at {where}']
    return []


def sync_version(config, runner=None):
    """Writes the working-version record into the build volume copies again, only when it is the published one:
    schema, identity (identity_problems) and the volume check first; under the publication lock."""
    with PublicationLock(config, 'sync-version'):
        return synced(config, runner)


def synced(config, runner=None):
    path = config.get('working_version_file')
    if not path or not Path(path).is_file():
        raise aw.AwError('no working_version_file in the config (or it is missing)')
    data = Path(path).read_bytes()
    try:
        record = json.loads(data.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as exc:
        raise aw.AwError(f'{path} is not a JSON record: {exc}') from None
    checked_record(record, f'in {path}')
    problems = identity_problems(config, record, data)
    if problems:
        raise aw.AwError(f'the working-version record {path} is not the published one: ' + '; '.join(problems)
                         + '; nothing was copied')
    targets = pool_targets(config)
    volume_check(config, targets, runner)
    results = write_pool_files(config, data, runner, targets)
    aw.log_trial(config, 'sync-version', sha256=sha256_bytes(data), pool=results)
    return sha256_bytes(data), results


def check_publisher(config, sender):
    allowed = settings(config).get('publishers')
    if allowed and sender not in allowed:
        raise aw.AwError(f'{sender} may not publish (broadcast.publishers: {", ".join(allowed)})')


def publish(config, commit, contains, sender, repo=None, fixes='', closes='', gate_result=None, gate_sha=None,
            hold_level=False, runner=None, dry_run=False):
    """Publishes the gated COMMIT from the checkout REPO (see the module help). Every check runs first and writes
    nothing; then the publication is staged (and read back), then the integration ref moves, then complete() puts it
    in service. DRY_RUN makes every check (the build volume is asked read-only) and returns the record and head note
    entry it would write and the copies it would make (status 'dry-run'), writing nothing. A real publish holds the
    publication lock from its first check to its last write."""
    args = (config, commit, contains, sender, repo, fixes, closes, gate_result, gate_sha, hold_level, runner, dry_run)
    if dry_run:
        return publish_locked(*args)
    with PublicationLock(config, sender):
        return publish_locked(*args)


def publish_locked(config, commit, contains, sender, repo, fixes, closes, gate_result, gate_sha, hold_level, runner,
                   dry_run):
    repo = Path(repo or aw.ROOT).resolve()
    check_publisher(config, sender)
    contains = one_line(contains)
    if not contains:
        raise aw.AwError('publish needs --contains "what the new head brings"')
    # 0. the checkout's own git admin folder, from both of its pointers, before the first git command; every git
    #    command below names it
    pointers = checkout_pointers(config, repo)
    admin = pointers['admin']
    pending = publication(config)
    if unfinished(pending):
        raise aw.AwError(f'the publication of {pending["head"]} ({pending["status"]}) moved the integration ref but is '
                         'not finished: run aw publish --resume (it checks the ref and the record again and finishes '
                         'it once every copy is verified) before publishing anything else; nothing was written')
    full = resolve_commit(admin, repo, commit)
    short = full[:7]
    version_text = git_at(admin, repo, 'show', f'{full}:VERSION')
    if not version_text:
        raise aw.AwError(f'{short} has no VERSION file')
    version = 'v' + bare_version(version_text)
    checkout = checkout_fields(config, repo, full, version, pointers)
    evidence = gate_evidence(config, full, version, lambda ident: object_names(admin, repo, ident), gate_result,
                             gate_sha)
    import aw_service
    published = aw_service.published_integration(config)
    ref = config.get('integration_ref')
    ref_old = git_at(admin, repo, 'rev-parse', '--verify', '--quiet', f'refs/heads/{ref}') if ref else None
    if published and same_commit(published['head'], full):
        raise aw.AwError(f'{short} is already the published integration head')
    for old, what in ((published and published['head'], 'published integration head'), (ref_old, ref)):
        if old and ancestor_at(admin, repo, old, full) is not True:
            raise aw.AwError(f'{short} does not contain the {what} {old[:7]}: a publish only moves forward')
    fix_ids = set(parse_ids(fixes)) if fixes else set()
    close_ids = {part for part in re.split(r'[,\s]+', closes or '') if part}
    register = load_register(config)
    for entry in open_calls(register):
        fix_ids |= {bug for bug in entry['message']['ids'] if re.search(rf'(?<![A-Z0-9-]){re.escape(bug)}(?![A-Z0-9-])',
                                                                         contains)}
    known = {entry['message']['id'] for entry in register['messages']}
    unknown = close_ids - known
    if unknown:
        raise aw.AwError(f'--closes names unknown messages: {", ".join(sorted(unknown))}')
    # 1. everything the publish writes is derived and checked here, before anything is written; a refusal writes
    #    nothing (no staged file, ref, head note, record, build volume copy, message or trial line)
    when = minute_stamp()
    record_path = config.get('working_version_file')
    targets = pool_targets(config)
    data = None
    if record_path:
        record = {'working_version': bare_version(version), 'line': checkout['line'], 'worktree': checkout['worktree'],
                  'line_worktree_note': (f'derived by aw publish at {when} from the checkout that holds {short}: its '
                                         'git pointers, its branch and its VERSION file; never typed or carried over'),
                  'head': short, 'updated': when,
                  'note': f'aw publish {short} (aw gate {evidence["number"]}): {contains[:200]}'.rstrip()}
        data = record_bytes(checked_record(record, 'to be written'))
    head_file = config.get('integration_head_file')
    head_entry = (f'PUBLISHED (aw gate {evidence["number"]} PASSED): {short}  branch {ref or "-"} '
                  f'(VERSION {bare_version(version)}; suite {evidence["tests_run"]} tests 0 failures; {when}; '
                  f'aw publish by {sender})\nCONTAINS: {contains}\n\n') if head_file else None
    checked = volume_check(config, targets, runner)
    pub = {'schema': PUBLICATION_SCHEMA, 'status': 'staged', 'started': aw.stamp(), 'full': full, 'head': short,
           'version': version, 'sender': sender, 'contains': contains, 'fix_ids': sorted(fix_ids),
           'close_ids': sorted(close_ids), 'hold_level': bool(hold_level), 'gate': evidence, 'repo': repo.as_posix(),
           'admin': admin, 'line': checkout['line'], 'worktree': checkout['worktree'], 'ref': ref, 'ref_old': ref_old,
           'when': when, 'record_file': str(record_path) if record_path else None,
           'record_text': data.decode('utf-8') if data else None,
           'record_sha256': sha256_bytes(data) if data else None,
           'staged_record': f'{record_path}{STAGED}' if record_path else None,
           'head_file': str(head_file) if head_file else None, 'head_entry': head_entry,
           'staged_head': f'{head_file}{STAGED}' if head_file else None, 'targets': targets, 'failures': [],
           'attempts': [], 'attempt': f'{sender} pid {os.getpid()} at {aw.stamp()} {time.time_ns()}',
           'pins': pins(config)}
    if dry_run:
        held = [entry['message']['id'] for entry in open_holds(register)]
        return base_document(
            pub, 'dry-run', holds_left=held, head_entry=head_entry, volume_check=checked,
            record=({'file': str(record_path), 'sha256': sha256_bytes(data), 'ok': True, 'detail': 'dry run: not written',
                     'line': checkout['line'], 'worktree': checkout['worktree']} if record_path else None),
            pool=[{'file': target, 'ok': None, 'sha256': None, 'exit': None, 'detail': 'dry run: not written'}
                  for target in targets],
            notes=['DRY RUN: every check before the write passed; nothing was written'])
    # 2. stage the local files and the publication record, each read back, before the ref moves
    stage(config, pub, data)
    # 3. the integration ref (compare-and-swap): from here on every failure is caught, named and resumable
    if ref:
        moved = git_at(admin, repo, 'update-ref', '-m', f'aw publish {short} by {sender}', f'refs/heads/{ref}', full,
                       ref_old or '0' * 40)
        if moved is None:   # a refusal, a failure or a timeout: read the ref again before deciding
            now = ref_value(admin, repo, ref)
            if now != full:
                pub['status'] = 'ref-unknown' if now is None else 'abandoned'
                try:
                    save_publication(config, pub)
                except (OSError, aw.AwError):
                    pass   # staged with the ref unread or elsewhere: unfinished() reads the ref itself
                if now is None:
                    raise aw.AwError(f'could not tell whether {ref} moved to {short}: update-ref gave no answer and '
                                     'the ref could not be read back; the publication is held as ref-unknown, nothing '
                                     'else is published meanwhile, and aw publish --resume decides once the ref reads')
                raise aw.AwError(f'could not move {ref} to {short}: it is at {now[:7] or "no commit"} (changed '
                                 'meanwhile?); nothing was put in service')
    pub['status'] = 'ref-moved'
    try:
        save_publication(config, pub)
    except (OSError, aw.AwError):
        pass   # the moved ref itself marks the staged publication unfinished (unfinished())
    # 4. the record, the copies, the head note, then the announcement (complete)
    return complete(config, pub, runner)


def resume(config, sender, runner=None, commit=None):
    """Finishes the last publication when it moved the integration ref and failed (or stopped) on the way: the same
    checkout pointers, the ref still at its commit and its staged record (schema and identity) are checked again,
    then complete() writes what is missing and announces it once. A finished publication is left exactly as it is
    (status 'already-published'): a second resume changes nothing. Under the publication lock; the config the writes
    go to (pins), the checkout (its branch, tip, VERSION, line and worktree, derived again) and the ref are checked
    against the staged identity before anything is written."""
    with PublicationLock(config, sender):
        return resumed(config, sender, runner, commit)


def resumed(config, sender, runner=None, commit=None):
    pub = publication(config)
    if not pub:
        raise aw.AwError(f'no publication to resume ({publication_path(config)} is not there); nothing was written')
    if commit and not (len(commit) >= 7 and pub['full'].startswith(commit.lower())):
        raise aw.AwError(f'the last publication is {pub["head"]}, not {commit}; nothing was written')
    if pub['status'] == 'published':
        return base_document(pub, 'already-published', message=pub.get('message'),
                             publication=str(publication_path(config)),
                             notes=[f'the publication of {pub["head"]} was finished at {pub.get("finished")}: nothing '
                                    'to resume, nothing was changed'])
    # who resumes and where the writes go are checked before any state transition (the abandon below included)
    check_publisher(config, sender)
    drift = [f'{key} was {pub.get("pins", {}).get(key)!r} when it was staged, is {value!r} now'
             for key, value in pins(config).items() if (pub.get('pins') or {}).get(key) != value]
    if drift:
        raise aw.AwError('the config changed since the publication was staged: ' + '; '.join(drift)
                         + '; nothing was written (put it back, then resume)')
    if pub['status'] in ('ref-unknown', 'staged') and pub.get('ref'):
        now = ref_at(pub)
        if now is None:
            raise aw.AwError(f'the integration ref {pub["ref"]} still cannot be read: whether the publication of '
                             f'{pub["head"]} moved it is unknown; nothing was written')
        if now != pub['full']:
            pub['status'] = 'abandoned'
            save_publication(config, pub)
    if not unfinished(pub):
        raise aw.AwError(f'the last publication of {pub["head"]} ({pub["status"]}) never moved the integration ref: '
                         'publish it again; nothing else was written')
    pointers = checkout_pointers(config, pub['repo'])
    if not same_place(pointers['admin'], pub['admin']):
        raise aw.AwError(f'the checkout {pub["repo"]} now names the admin folder {pointers["admin"]}, not '
                         f'{pub["admin"]}; nothing was written')
    try:
        live = checkout_fields(config, pub['repo'], pub['full'], pub['version'], pointers)
    except aw.AwError as exc:
        raise aw.AwError(f'the checkout no longer holds the staged publication: {exc}') from None
    if (live['line'], live['worktree']) != (pub['line'], pub['worktree']):
        raise aw.AwError(f'the checkout is now {live["line"]} at {live["worktree"]}, the publication was staged from '
                         f'{pub["line"]} at {pub["worktree"]}; nothing was written')
    if pub.get('ref') and ref_at(pub) != pub['full']:
        raise aw.AwError(f'the integration ref {pub["ref"]} is at {(ref_at(pub) or "-")[:7] or "-"}, not at {pub["head"]}: '
                         'this publication can no longer be resumed; nothing was written')
    if pub.get('record_file'):
        data = (pub.get('record_text') or '').encode('utf-8')
        record = json.loads(data.decode('utf-8')) if data else None
        problems = record_problems(record)
        if sha256_bytes(data) != pub.get('record_sha256'):
            problems.append('the staged record bytes are not the ones checked when it was staged')
        if isinstance(record, dict) and (record.get('head') != pub['head']
                                         or record.get('working_version') != bare_version(pub['version'])
                                         or record.get('line') != pub['line']
                                         or record.get('worktree') != pub['worktree']):
            problems.append('the staged record does not name this publication')
        if problems:
            raise aw.AwError('the staged record cannot be resumed: ' + '; '.join(problems[:5]) + '; nothing was written')
    if pool_targets(config) != list(pub['targets']):
        raise aw.AwError('broadcast.pool_working_version_files changed since the publication was staged; nothing '
                         'was written')
    volume_check(config, pub['targets'], runner)
    if pub['status'] in ('staged', 'ref-unknown'):
        pub['status'] = 'ref-moved'
    return complete(config, pub, runner)


# --------------------------------------------------------------------------
# Status

def summary(config):
    register = load_register(config)
    calls = []
    for entry in open_calls(register):
        message = entry['message']
        answered = {job: record['reply']['answer'] for job, record in entry['recipients'].items() if record['reply']}
        calls.append({'id': message['id'], 'kind': message['kind'], 'ids': message['ids'], 'hold': message['hold'],
                      'time': message['time'], 'from': message['from'], 'reply_by': message['reply_by'],
                      'answered': answered,
                      'unanswered': sorted(job for job, record in entry['recipients'].items() if not record['reply'])})
    latest = latest_new_builder(register)
    newest = None
    if latest:
        message = latest['message']
        state = {}
        for job, record in sorted(latest['recipients'].items()):
            answer = record.get('reply') or {}
            merged = aw.is_ancestor(record['worktree'], message['commit'], 'HEAD') if record.get('worktree') else None
            if merged:
                state[job] = 'merged'
            elif answer.get('answer') == 'defer':
                state[job] = f'deferred: {answer["text"]}'
            elif answer.get('answer') == 'commit':
                state[job] = f'merged at {answer["commit"]}'
            else:
                state[job] = 'waiting' + (' (read)' if record.get('read') else ' (unread)')
        newest = {'id': message['id'], 'commit': message['commit'], 'time': message['time'],
                  'hold_level': message.get('hold_level', False), 'holders': state}
    return {'open_calls': calls, 'holds': [call['id'] for call in calls if call['hold']], 'new_builder': newest}


def print_summary(info):
    print(f'  broadcast: {len(info["open_calls"])} open call(s)'
          + (f', BUILD HOLD by {", ".join(info["holds"])}' if info['holds'] else ', no build hold'))
    for call in info['open_calls']:
        print(f'    {call["id"]} {call["kind"]} {", ".join(call["ids"])} from {call["from"]} at {call["time"]}'
              f'{" HOLD" if call["hold"] else ""}; reply by {call["reply_by"]}')
        for job, answer in sorted(call['answered'].items()):
            print(f'      answered: {job} ({answer})')
        print('      not answered: ' + (', '.join(call['unanswered']) or 'nobody'))
    newest = info['new_builder']
    if newest:
        print(f'    last new builder: {newest["id"]} {newest["commit"]} at {newest["time"]}'
              + (' (hold-level)' if newest['hold_level'] else ''))
        for job, state in newest['holders'].items():
            print(f'      {job}: {state}')


# --------------------------------------------------------------------------
# Command line

def print_message(item):
    message = item['message']
    print('-' * 72)
    print(f'{message["id"]}  {message["kind"]}  {message["time"]}  from {message["from"]}'
          + ('  BUILD HOLD' if message['hold'] else '') + (f'  [{item["status"]}]' if item.get('status') else ''))
    print(f'  version {message["version"]}, integration head {message["integration_head"]}'
          + (f', ids {", ".join(message["ids"])}' if message['ids'] else ''))
    print('  ' + message.get('text', message['summary']))
    if item.get('reply'):
        print(f'  your reply: {item["reply"]["answer"]} {item["reply"]["text"]} at {item["reply"]["time"]}')
    else:
        print('  reply: ' + message.get('reply_how', ''))


def add_parsers(sub):
    announce_p = sub.add_parser('announce', help='call for fixes: a message to every lease holder')
    announce_p.add_argument('--kind', required=True, choices=CALL_KINDS)
    announce_p.add_argument('--ids', required=True, help='bug IDs, comma separated')
    announce_p.add_argument('--summary', required=True)
    announce_p.add_argument('--hold', action='store_true', help='refuse every build request until the call closes')
    announce_p.add_argument('--reply-within', type=float, metavar='MINUTES')
    announce_p.add_argument('--requester')
    inbox_p = sub.add_parser('inbox', help="a worker's unread broadcast messages")
    inbox_p.add_argument('--job', help='default: AW_REQUESTER')
    inbox_p.add_argument('--all', action='store_true', help='also the messages already read')
    inbox_p.add_argument('--json', action='store_true')
    inbox_p.add_argument('--requester')
    reply_p = sub.add_parser('reply', help='answer a broadcast message')
    reply_p.add_argument('message', help='the message id (msg-N)')
    answer = reply_p.add_mutually_exclusive_group(required=True)
    answer.add_argument('--none', action='store_true', help='no fix or proposal from this job')
    answer.add_argument('--proposal', metavar='TEXT')
    answer.add_argument('--commit', metavar='REPO:SHA', help='a fix commit (or, to a new builder: merged at)')
    answer.add_argument('--defer', metavar='WHY_WHEN', help='cannot merge the new builder yet: why and when')
    reply_p.add_argument('--text', default='', help='a comment with --commit')
    reply_p.add_argument('--job', help='default: AW_REQUESTER')
    reply_p.add_argument('--requester')
    publish_p = sub.add_parser('publish', help='publish a gated commit as the new builder head and tell every worker')
    publish_p.add_argument('--commit', help='the gated commit (with --resume: optional, must be the publication\'s)')
    publish_p.add_argument('--contains', help='what the new head brings (one line)')
    publish_p.add_argument('--repo', help='a checkout of the repository (default: this one)')
    publish_p.add_argument('--fixes', default='', help='bug IDs the commit fixes (also read from --contains)')
    publish_p.add_argument('--closes', default='', help='message ids of calls to close regardless of their IDs')
    publish_p.add_argument('--gate-result', help='a gate result file (with --gate-sha256) instead of the trial log')
    publish_p.add_argument('--gate-sha256')
    publish_p.add_argument('--hold-level', action='store_true', help='a hold-level builder fix: no deferral for builds')
    publish_p.add_argument('--dry-run', action='store_true',
                           help='every check and the record it would write; nothing is written')
    publish_p.add_argument('--resume', action='store_true',
                           help='finish the last publication that moved the integration ref and failed on the way')
    publish_p.add_argument('--json', action='store_true')
    publish_p.add_argument('--requester')
    sync_p = sub.add_parser('sync-version', help='copy the working-version record into the build volume again')
    sync_p.add_argument('--requester')


def main(args, config):
    try:
        who = aw.requester_of(args)
        if args.command == 'announce':
            entry = announce(config, args.kind, args.ids, args.summary, args.hold, who, args.reply_within)
            message = entry['message']
            print(f'aw announce: {message["id"]} {message["kind"]} {", ".join(message["ids"])}'
                  + (' with BUILD HOLD' if message['hold'] else '') + f', reply by {message["reply_by"]}')
            print('  sent to: ' + (', '.join(sorted(entry['recipients'])) or
                                   'nobody (no worktree lease is active; the call is recorded)'))
            return 0
        if args.command == 'inbox':
            job = args.job or who
            found, holds = inbox(config, job, args.all)
            if args.json:
                print(json.dumps({'job': job, 'messages': found, 'holds': holds}, indent=2, sort_keys=True))
                return 0
            print(f'aw inbox {job}: {len(found)} {"message(s)" if args.all else "unread message(s)"}')
            for item in found:
                print_message(item)
            for message in holds:
                print(f'BUILD HOLD in force: {message["id"]} ({", ".join(message["ids"])}): builds are refused, '
                      'gates are allowed')
            return 0
        if args.command == 'reply':
            job = args.job or who
            answer = next(name for name in ANSWERS if getattr(args, name) not in (None, False))
            text = {'proposal': args.proposal, 'defer': args.defer}.get(answer) or args.text
            entry, answer_doc, queue = reply(config, args.message, job, answer, text, args.commit)
            print(f'aw reply: {job} -> {args.message} ({entry["message"]["kind"]}): {answer}'
                  + (f' {answer_doc["commit"]}' if answer_doc['commit'] else '') + (f': {text}' if text else ''))
            if queue:
                print(f'  merge queue line appended: {queue}')
            return 0
        if args.command == 'publish':
            if args.resume:
                if args.dry_run or args.contains:
                    raise aw.AwError('--resume finishes the staged publication as it was checked: no --dry-run, '
                                     'no --contains')
                document = resume(config, who, commit=args.commit)
                wanted = ('passed', 'already-published')
            else:
                if not args.commit or not args.contains:
                    raise aw.AwError('publish needs --commit SHA and --contains TEXT (or --resume)')
                document = publish(config, args.commit, args.contains, who, args.repo, args.fixes, args.closes,
                                   args.gate_result, args.gate_sha256, args.hold_level, dry_run=args.dry_run)
                wanted = ('dry-run',) if args.dry_run else ('passed',)
            if args.json:
                print(json.dumps(document, indent=2, sort_keys=True))
            elif document['status'] == 'dry-run':
                print(f'aw publish: DRY RUN of {document["head"]} ({document["version"]}) after gate '
                      f'{document["gate"]["number"]}: every check passed, nothing was written')
                print(f'  {document["ref"] or "no ref"}: {document["previous_ref"]} -> {document["head"]} (not moved)')
                if document['record']:
                    print(f'  working-version record {document["record"]["file"]} would be (SHA-256 '
                          f'{document["record"]["sha256"]}):')
                    print('    ' + document['record_text'].strip())
                if document.get('head_entry'):
                    print('  integration head note entry it would add on top:')
                    for line in document['head_entry'].strip().splitlines():
                        print('    ' + line)
                for item in document['pool']:
                    print(f'  build volume copy {item["file"]}: would be written (the volume says it can be)')
                print(f'  new-builder message: would go to every lease holder; holds left: '
                      f'{", ".join(document["holds_left"]) or "none"}')
            elif document['status'] == 'already-published':
                print(f'aw publish --resume: {document["head"]} ({document["version"]}) is already published '
                      f'({document["message"]}): nothing was changed')
            else:
                print(f'aw publish: {document["head"]} ({document["version"]}) after gate {document["gate"]["number"]}'
                      f' (result SHA-256 {document["gate"]["sha256"][:16]}...): {document["status"].upper()}')
                print(f'  {document["ref"] or "no ref"}: {document["previous_ref"]} -> {document["head"]}')
                print(f'  closed calls: {", ".join(document["closed"]) or "none"}; holds left: '
                      f'{", ".join(document["holds_left"]) or "none"}; proposals: {len(document["proposals"])}')
                print(f'  new-builder message {document["message"] or "NOT POSTED"} to: '
                      f'{", ".join(document["to"]) or "nobody"}')
                record = document['record']
                if record:
                    print(f'  working-version record {record["file"]}: line {record["line"]}, worktree '
                          f'{record["worktree"]}: {"ok" if record["ok"] else "NOT VERIFIED"} (SHA-256 '
                          f'{(record["sha256"] or "-")[:16]}...)')
                for item in document['pool']:
                    print(f'  build volume copy {item["file"]}: {"ok" if item["ok"] else "NOT UPDATED"}')
                for note in document['notes']:
                    print('  NOTE: ' + note)
            for failure in document['failures']:
                print(f'aw publish: FAILED: {failure}', file=sys.stderr)
            if document['status'] == 'failed' and document.get('message'):
                print(f'aw publish: NOT FINISHED: the new-builder message {document["message"]} went out and the calls '
                      f'{", ".join(document["closed"]) or "-"} were closed, but the record of the finished publication '
                      'was not written; once the cause is fixed run: aw publish --resume', file=sys.stderr)
            elif document['status'] == 'failed':
                print('aw publish: NOT FINISHED: no new-builder message was posted, no call closed and no hold '
                      'lifted; once the cause is fixed run: aw publish --resume', file=sys.stderr)
            return 0 if document['status'] in wanted else 1
        if args.command == 'sync-version':
            digest, results = sync_version(config)
            print(f'aw sync-version: record SHA-256 {digest}')
            for item in results:
                print(f'  {item["file"]}: {"ok" if item["ok"] else "FAILED " + str(item["detail"])}')
            if not results:
                print('  no broadcast.pool_working_version_files in the config')
            return 0 if all(item['ok'] for item in results) else 1
    except aw.AwError as exc:
        print(f'aw {args.command}: REFUSED: {exc}', file=sys.stderr)
        return aw.EXIT['refused']
    raise aw.AwError(f'unknown command {args.command}')
