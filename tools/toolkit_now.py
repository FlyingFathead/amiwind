#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""What runs now, for the Toolkit header: its NOW RUNNING panel and the activity dots on its page buttons.

tools/toolkit_serve.py answers GET /api/now with one small document made here (format aw-toolkit-now-1,
docs/AMIWIND_TOOLKIT.md "The header"), from what the server already reads, each part only when the server has its source:

  builds    the build runs the Monitor lists whose live numbers say running or starting (tools/monitor_read.py runs),
            each with its build-progress.json: the version and kind from the run's name, stages done of total, the
            running stage with its position and its units done of total, percent, started at, elapsed, time left; and
            the build estimate's time left where there is one (--build-eta-history, tools/build_eta.py). A run counts
            as running only while its progress file was written within quiet_bound() (QUIET_MAX_S, below) or, where
            the server sees containers (--machine-jobs), while one of the run's own containers (aw-STEP-RUN) runs; a
            run of an older release line than the server's version (working_line) is never shown as building; a run
            with no measure at all is not running. The runs left out are named under "builds_left_out" with why
            (TOOLKIT-NOW-RUNNING-STALE-RUNS-77: runs that died in their start-up stayed "starting" for weeks)
  gates     the gates that run: their containers as the machine view sees them (--machine-jobs: one `docker ps` of the
            running containers, the gate's named amiwind-gate-PART-N) and the gate steps the step-time ledger has open
            (--step-times), each with its number, its phase and its elapsed time
  steps     the other steps the step-time ledger has open (a pregate, a mirror update), with their elapsed time
  live      the Live Feed's sessions: how many write to the live folder now, how many have stalled (tools/live_feed.py)
  playtest  whether a playtest runs (tools/playtest_folder.py status): its play, build, step and start
  notes     the maintainer's notes not yet answered (tools/tracker_notes.py): added per request by the server, only for
            a browser that may read the notes
  extra     lines of a file of your own (--now-extra FILE): one JSON object per line, {"kind", "text"} with the optional
            "detail", "link" (a Toolkit page, e.g. "monitor.html"), "page" (the page button whose dot it lights:
            monitor, live, playtest, tracker, ...), "since" and "until" (epoch seconds; a line past its until is not
            shown). The file is read again when it changes; a file not written for EXTRA_STALE_S says how long ago.

A source the server does not have, or one that fails, gives an empty part (a failing one also its reason under
"errors"), never a failed answer. The document is made at most once per TTL seconds for every page that asks, and
only while a page asks: nothing runs when no page is open. Python standard library only."""
import json
import os
import re
import subprocess
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

FORMAT = 'aw-toolkit-now-1'
TTL = 4.0                    # the document is made at most this often (seconds), for every page that asks
BUILDS_MAX = 4               # the running builds whose progress is read
GATES_MAX = 8
STEPS_MAX = 6
LIVE_SHOWN = 6               # the writing sessions named
ACTIVE = ('running', 'starting')
DONE = ('passed', 'reused', 'skipped')
# How long a run's progress may go unwritten and the run still count as running (TOOLKIT-NOW-RUNNING-STALE-RUNS-77).
# A live build rewrites its build-progress.json on a timer, also while a stage prints nothing: every 5 s in its start-up
# (tools/build_stall.py StartupWatch) and every `interval` seconds after (tools/build_progress.py, 10 s by default; the
# file says its own). So the longest silent stretch of a live build's file is a few of its intervals, and the builder's
# own rule calls a running build "stopped writing" past 3 intervals + 30 s (build_progress.stale_seconds); how long its
# stages take does not bear on it. The panel's bound is wider, the builder's own stall line (tools/build_stall.py
# STALL_S, 20 minutes: no progress for that long is a stalled build), so a slow read, a busy machine or a paused
# container never takes a live build off the panel; a file whose own interval is longer gets 3 of them + 30 s instead.
# tests/test_toolkit_now.py checks that QUIET_MAX_S stays equal to build_stall.STALL_S.
QUIET_MAX_S = 20 * 60.0
QUIET_INTERVALS = 3
QUIET_SLACK_S = 30.0
LEFT_OUT_MAX = 8             # the runs left out that the document names (builds_left_out)
# a build run's name (docs/BUILD_NAMES: YYYY_MM_DD_vX.Y.Z[-suffix]_<purpose>[-tryN]_<gitshort>)
RUN_NAME = re.compile(r'^\d{4}_\d{2}_\d{2}_(v\d+\.\d+\.\d+(?:-[A-Za-z0-9]+)?)_(.+)_([0-9a-f]{6,40})$')
TRY = re.compile(r'-try(\d+)$')
VERSION_LINE = re.compile(r'^v?(\d+)\.(\d+)\.(\d+)(?![0-9])')    # the release line of a version: v0.0.76-dev3 -> 0.0.76
# the gate's containers (the gate's own names: amiwind-gate-pre-N, -engine-N, -suite-N, -smoke-N, -stage-N-NAME)
GATE_CONTAINER = re.compile(r'^amiwind-gate-(?:stage-(\d{1,7})-([A-Za-z0-9_.-]{1,60})|([a-z]{2,20})-(\d{1,7}))$')
GATE_NUMBER = re.compile(r'(?:^|[^A-Za-z0-9])gate[-_ ]?(\d{1,7})(?![0-9])')     # a gate step's name: gate-18240
DOCKER_TIMEOUT = 10
CREATED = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ([+-]\d{4})')
# the step-time ledger (docs/STEP_TIMES.md): its new lines are read on from where the last read stopped
LEDGER_FIRST = 32 * 1024 * 1024      # the most of the ledger read at the first ask (its newest part)
LEDGER_STEP_MAX = 8 * 1024 * 1024    # the most read in one later ask
OPEN_MIN_S = 900.0           # an open step is shown at least this long ...
OPEN_FACTOR = 4.0            # ... or this many times its kind's 90th percentile, whichever is longer ...
OPEN_MAX_S = 12 * 3600.0     # ... and never longer than this (a step whose end line never came: its process was ended)
KIND_KEEP = 40               # finished durations kept per kind for its percentile
STEP_KIND = re.compile(r'^[a-z0-9][a-z0-9._-]{0,99}$')
GATE_KINDS = ('gate', 'aw.gate')
NOT_STEPS = ('gate', 'aw.gate', 'aw.build', 'build')     # kinds (and their "KIND." children) with a part of their own
# the operator's own lines (--now-extra)
EXTRA_MAX_LINES = 40
EXTRA_MAX_BYTES = 256 * 1024
EXTRA_STALE_S = 600.0
EXTRA_KIND = re.compile(r'^[a-z][a-z0-9._-]{0,31}$')
EXTRA_LINK = re.compile(r'^[a-z][a-z0-9-]{0,40}\.html(?:[?#][A-Za-z0-9._~%=&+:/#-]{0,300})?$')
PAGES = ('game', 'world', 'local', 'inspector', 'monitor', 'meshes', 'seam', 'gallery', 'faces', 'live', 'playtest',
         'tracker')
TEXT_MAX = 300
CONTROL = re.compile(r'[\x00-\x1f\x7f]+')


def clean_text(value, limit=TEXT_MAX):
    """VALUE as one plain line of at most LIMIT characters, or '' when it is not text."""
    if not isinstance(value, str):
        return ''
    text = CONTROL.sub(' ', value).strip()
    return text[:limit - 1] + '…' if len(text) > limit else text


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def epoch_of(iso):
    """The epoch seconds of an ISO stamp with its zone (build-progress.json started_at), or None."""
    if not isinstance(iso, str) or not iso:
        return None
    try:
        moment = datetime.fromisoformat(iso.replace('Z', '+00:00'))
    except ValueError:
        return None
    return moment.timestamp() if moment.tzinfo else None


def run_label(name):
    """{'version', 'kind', 'try'} of a build run's name (2026_12_24_v0.0.76-dev3_full-v0.0.76-dev3-try2_abc1234: v0.0.76-dev3,
    full, 2), or {} for a name of another form."""
    m = RUN_NAME.match(name or '')
    if not m:
        return {}
    version, purpose = m.group(1), m.group(2)
    tried = TRY.search(purpose)
    kind = purpose.replace('-' + version, '')
    kind = TRY.sub('', kind) or purpose
    return {'version': version, 'kind': kind, 'try': int(tried.group(1)) if tried else None}


def version_line(text):
    """The release line (major, minor, patch) of a version or of a run's version ('v0.0.76-dev3', '0.0.76'), or None."""
    m = VERSION_LINE.match(text.strip()) if isinstance(text, str) else None
    return tuple(int(g) for g in m.groups()) if m else None


def line_text(line):
    return 'v%d.%d.%d' % tuple(line) if line else None


# ---- builds ----
def quiet_bound(progress):
    """The longest a run's progress file may go unwritten while the run still counts as running: QUIET_MAX_S, or
    QUIET_INTERVALS of the file's own write interval and QUIET_SLACK_S when that is longer."""
    interval = number(progress.get('interval')) if isinstance(progress, dict) else None
    return max(QUIET_MAX_S, QUIET_INTERVALS * interval + QUIET_SLACK_S) if interval and interval > 0 else QUIET_MAX_S


def last_written(run, progress):
    """When the run's progress was last written (epoch seconds), the newest of: its build-progress.json's updated_epoch,
    the runs list's written_epoch (its heartbeat) and the runs list's modification time of its progress file; None when
    nothing measured it."""
    p = progress if isinstance(progress, dict) else {}
    live = run.get('live') if isinstance(run.get('live'), dict) else {}
    times = [float(v) for v in (p.get('updated_epoch'), live.get('written_epoch'), run.get('mtime'))
             if number(v) is not None and v > 0]
    return max(times) if times else None


def own_containers(names, run):
    """The running containers of build run RUN among the container NAMES: the master builder names a build's
    containers PREFIX-STEP-RUN (tools/aw_service.py: aw-check-RUN, aw-build-RUN, aw-summary-RUN, ...)."""
    tail = '-' + run
    return [n for n in names if isinstance(n, str) and n.endswith(tail)]


def build_item(run, progress, estimate, now):
    """One running build for the panel, from its runs-list row RUN, its build-progress.json PROGRESS (or None) and its build
    estimate row ESTIMATE (or None); None when the progress says it is no longer running."""
    p = progress if isinstance(progress, dict) else {}
    status = p.get('status') or ((run.get('live') or {}).get('status')) or ('starting' if run.get('starting') else None)
    if p and status not in ACTIVE:
        return None
    name = run.get('run')
    item = dict({'run': name, 'status': status or 'running', 'link': 'monitor.html?run=' + name}, **run_label(name))
    stages = [s for s in p.get('stages') or () if isinstance(s, dict)]
    if stages:
        item['stages_total'] = len(stages)
        item['stages_done'] = sum(1 for s in stages if s.get('status') in DONE)
        running = [(i + 1, s) for i, s in enumerate(stages) if s.get('status') == 'running']
        item['running_stages'] = [clean_text(s.get('name'), 80) for _, s in running][:6]
        if running:
            n, s = running[0]
            stage = {'name': clean_text(s.get('name'), 80), 'n': n}
            units = s.get('counter') if isinstance(s.get('counter'), dict) else s.get('phase')
            if isinstance(units, dict) and number(units.get('total')):
                stage['units'] = {'done': number(units.get('done')) or 0, 'total': number(units['total']),
                                  'unit': clean_text(units.get('unit'), 30) or 'units'}
            item['stage'] = stage
    elif number((p.get('counts') or {}).get('total')):
        c = p['counts']
        item['stages_total'], item['stages_done'] = c['total'], number(c.get('passed')) or 0
    if number(p.get('percent')) is not None:
        item['percent'] = round(p['percent'], 1)
    updated = number(p.get('updated_epoch'))
    started = epoch_of(p.get('started_at'))
    if started is not None:
        item['started_at'], item['started'] = p['started_at'], round(started, 1)
        item['elapsed_s'] = round(max(0.0, now - started), 1)
    elif number(p.get('elapsed_seconds')) is not None:
        item['elapsed_s'] = round(p['elapsed_seconds'] + (max(0.0, now - updated) if updated else 0.0), 1)
    if number(p.get('eta_seconds')) is not None:
        item['left_s'] = round(max(0.0, p['eta_seconds'] - (max(0.0, now - updated) if updated else 0.0)), 1)
        if isinstance(p.get('eta_at'), str):
            item['eta_at'] = p['eta_at']
    if updated:
        item['quiet_s'] = round(max(0.0, now - updated), 1)
    if isinstance(estimate, dict) and isinstance(estimate.get('left'), dict):
        left = estimate['left']
        item['estimate_left'] = {k: number(left.get(k)) for k in ('low_s', 'mid_s', 'high_s')}
        if 'elapsed_s' not in item and number(estimate.get('elapsed_s')) is not None:
            item['elapsed_s'] = estimate['elapsed_s']
    return item


def builds_part(source, estimates, now, containers=None, line=None, left_out=None):
    """The running builds: the runs list of SOURCE (the Monitor's build source: ask(request)), the newest BUILDS_MAX that
    run, each with its progress; and the running builds of the build estimates ESTIMATES (doc()) that the runs list does
    not hold (a server with console logs and no build source).

    CONTAINERS: the names of the running containers, or None when the server does not see them; LINE: the server's
    release line (version_line), or None. A run of the runs list is looked at when its live numbers say running or
    starting, when it is starting, or when a container of its own runs; it is shown when its progress was written within
    its quiet_bound or a container of its own runs (a run without any time of a write: when the build estimate says it
    runs), and never when its release line is older than LINE. LEFT_OUT (a list) gets the runs left out (at most
    LEFT_OUT_MAX), each {run, version, kind, why, quiet_s}: why 'silent' (unwritten past its bound, no container of its
    own), 'unmeasured' (no time of any write, no container, no estimate) or 'old line'."""
    rows = {}
    if estimates is not None:
        est = estimates.doc()
        if est.get('ok'):
            rows = {r.get('run'): r for r in est.get('builds') or () if isinstance(r, dict) and r.get('state') == 'running'}
    left = left_out if left_out is not None else []

    def leave(name, why, quiet=None):
        if len(left) >= LEFT_OUT_MAX:
            return
        entry = {'run': name, 'why': why}
        label = run_label(name)
        for key in ('version', 'kind'):
            if label.get(key):
                entry[key] = label[key]
        if quiet is not None:
            entry['quiet_s'] = round(max(0.0, quiet), 1)
        left.append(entry)

    def older(name):
        own = version_line(run_label(name).get('version'))
        return line is not None and own is not None and own < tuple(line)

    out, known = [], set()
    if source is not None:
        runs = source.ask({'op': 'runs'})
        if not runs.get('ok'):
            raise RuntimeError(clean_text(runs.get('error')) or 'the build source did not answer')
        listed = [r for r in runs.get('runs') or () if isinstance(r, dict) and isinstance(r.get('run'), str)]
        known = {r['run'] for r in listed}          # the estimates never bring back a run the runs list holds
        for r in listed:
            if len(out) >= BUILDS_MAX:
                break
            name, live = r['run'], r.get('live') if isinstance(r.get('live'), dict) else {}
            mine = own_containers(containers, name) if containers is not None else []
            if live.get('status') not in ACTIVE and not r.get('starting') and not mine:
                continue
            if older(name):
                written = last_written(r, None)
                leave(name, 'old line', now - written if written is not None else None)
                continue
            answer = source.ask({'op': 'progress', 'run': name}) if r.get('progress') else {}
            progress = answer.get('progress') if answer.get('ok') else None
            item = build_item(r, progress, rows.get(name), now)
            if not item:
                continue                            # its progress says it ended
            written = last_written(r, progress)
            quiet = now - written if written is not None else None
            if not mine:
                if quiet is None and name not in rows:
                    leave(name, 'unmeasured')
                    continue
                if quiet is not None and quiet > quiet_bound(progress):
                    leave(name, 'silent', quiet)
                    continue
            if quiet is not None and 'quiet_s' not in item:
                item['quiet_s'] = round(max(0.0, quiet), 1)
            if mine:
                item['containers'] = len(mine)
            out.append(item)
    for name, row in rows.items():
        if name in known or not isinstance(name, str) or len(out) >= BUILDS_MAX:
            continue
        if older(name):
            leave(name, 'old line')
            continue
        item = build_item({'run': name, 'live': {'status': 'running'}}, None, row, now)
        if item:
            out.append(item)
    return out


# ---- gates and the step-time ledger ----
def running_containers(docker, run=subprocess.run, timeout=DOCKER_TIMEOUT):
    """[(name, created epoch or None)] of the running containers: one `docker ps` that only lists. The gates' part reads
    the gate containers from it (gates_of) and the builds' part the containers of each build run (own_containers)."""
    out = run([docker, 'ps', '--format', '{{.Names}}|{{.CreatedAt}}'],
              capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    if out.returncode != 0:
        raise RuntimeError('docker ps failed (exit %s)' % out.returncode)
    found = []
    for line in (out.stdout or '').splitlines():
        name, _, created = line.strip().partition('|')
        if not name:
            continue
        at = None
        c = CREATED.match(created.strip())
        if c:
            try:
                at = datetime.strptime(c.group(1) + ' ' + c.group(2), '%Y-%m-%d %H:%M:%S %z').timestamp()
            except ValueError:
                at = None
        found.append((name, at))
    return found


def gates_of(containers):
    """[(gate number, part, created epoch or None)] of the gate containers among CONTAINERS [(name, created)]."""
    found = []
    for name, at in containers:
        m = GATE_CONTAINER.match(name)
        if not m:
            continue
        number_, part = (m.group(1), 'stage ' + m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        found.append((int(number_), part, at))
    return found


def gate_containers(docker, run=subprocess.run, timeout=DOCKER_TIMEOUT):
    """[(gate number, part, created epoch or None)] of the running gate containers: one `docker ps` that only lists."""
    return gates_of(running_containers(docker, run, timeout))


def p90(values):
    v = sorted(values)
    return v[max(0, -(-9 * len(v) // 10) - 1)] if v else None


class OpenSteps:
    """The steps of a step-time ledger (JSON lines: a "start" and an "end" line per step sharing an "id", or one "step"
    line with both ends) that are open now. The first ask reads the newest LEDGER_FIRST bytes; each later ask reads only
    what was added since (at most LEDGER_STEP_MAX); a ledger that got shorter is read again from its start. The finished
    steps' durations per kind (the last KIND_KEEP) give each open step its limit: a step open longer than
    max(OPEN_MIN_S, OPEN_FACTOR x its kind's 90th percentile), or than OPEN_MAX_S, is taken as ended without its end line
    (its process was stopped) and is not shown."""

    def __init__(self, path):
        self.path = Path(path)
        self.offset, self.tail, self.open, self.kinds = None, b'', {}, {}
        self.lock = threading.Lock()

    def _line(self, raw):
        if b'"ev"' not in raw:
            return
        try:
            r = json.loads(raw.decode('utf-8'))
        except ValueError:
            return
        if not isinstance(r, dict) or not isinstance(r.get('id'), str):
            return
        ev = r.get('ev')
        if ev == 'start':
            if STEP_KIND.match(str(r.get('kind'))) and number(r.get('start')) is not None:
                self.open[r['id']] = {'id': r['id'], 'kind': r['kind'], 'name': clean_text(r.get('name'), 200),
                                      'parent': r.get('parent') if isinstance(r.get('parent'), str) else None,
                                      'start': r['start'], 'variant': clean_text(r.get('variant'), 40) or None}
        elif ev == 'end':
            s = self.open.pop(r['id'], None)
            if s is not None and number(r.get('dur_s')) is not None:
                self.kinds.setdefault(s['kind'], deque(maxlen=KIND_KEEP)).append(r['dur_s'])
        elif ev == 'step' and STEP_KIND.match(str(r.get('kind'))) and number(r.get('dur_s')) is not None:
            self.kinds.setdefault(r['kind'], deque(maxlen=KIND_KEEP)).append(r['dur_s'])

    def read(self):
        """Read what the ledger gained since the last read."""
        with self.lock:
            try:
                size = self.path.stat().st_size
            except OSError:
                self.offset, self.tail, self.open = None, b'', {}
                return False
            if self.offset is None or size < self.offset:
                self.open, self.kinds, self.tail = {}, {}, b''
                self.offset = max(0, size - LEDGER_FIRST)
                cut = self.offset > 0
            else:
                cut = size - self.offset > LEDGER_STEP_MAX
                if cut:
                    self.offset, self.tail = size - LEDGER_STEP_MAX, b''
            if size == self.offset:
                return True
            with open(self.path, 'rb') as f:
                f.seek(self.offset)
                raw = f.read(size - self.offset)
            self.offset += len(raw)
            data = self.tail + raw
            if cut:
                data = data.split(b'\n', 1)[-1]          # the first line was cut in the middle
            lines = data.split(b'\n')
            self.tail = lines.pop()                       # a line still being written: read again next time
            for raw_line in lines:
                self._line(raw_line)
            return True

    def limit(self, kind):
        durations = self.kinds.get(kind)
        mark = p90(durations) if durations and len(durations) >= 3 else None
        return min(OPEN_MAX_S, max(OPEN_MIN_S, OPEN_FACTOR * mark)) if mark is not None else OPEN_MAX_S

    def now_open(self, now):
        """The open steps within their limits, oldest first, each with elapsed_s and p90_s (its kind's, or None)."""
        if not self.read():
            return []
        with self.lock:
            out = []
            for s in list(self.open.values()):
                elapsed = now - s['start']
                if elapsed > OPEN_MAX_S:
                    self.open.pop(s['id'], None)          # long gone: forget it
                    continue
                if elapsed < 0 or elapsed > self.limit(s['kind']):
                    continue
                durations = self.kinds.get(s['kind'])
                out.append(dict(s, elapsed_s=round(elapsed, 1), p90_s=p90(durations) if durations else None))
            return sorted(out, key=lambda s: s['start'])


def family(kind, names):
    return any(kind == n or kind.startswith(n + '.') for n in names)


def gates_part(containers, steps, now):
    """The running gates, newest number first: CONTAINERS [(number, part, created)] and the open ledger STEPS. A gate's
    phase is the part of its newest running container, else its newest open child step's kind (gate.suite: suite);
    its elapsed time is its open gate step's, else since its oldest running container started."""
    gates = {}
    by_id = {s['id']: s for s in steps}
    for s in steps:
        if s['kind'] not in GATE_KINDS:
            continue
        m = GATE_NUMBER.search(s['name'])
        if not m:
            continue
        g = gates.setdefault(int(m.group(1)), {'gate': int(m.group(1)), 'parts': {}, 'phase': None})
        g['started'] = s['start']
        g['step'] = s['id']
    for s in sorted(steps, key=lambda s: s['start']):
        parent = by_id.get(s['parent']) if s['parent'] else None
        if parent is None or parent['kind'] not in GATE_KINDS or not s['kind'].startswith(('gate.', 'aw.gate.')):
            continue
        m = GATE_NUMBER.search(parent['name'])
        if m and int(m.group(1)) in gates:
            g = gates[int(m.group(1))]
            g['phase'] = s['kind'].split('.', 1)[1]
            g['phase_started'] = s['start']
    for n, part, created in containers:
        g = gates.setdefault(n, {'gate': n, 'parts': {}, 'phase': None})
        g['parts'][part] = min(created, g['parts'].get(part) or created) if created else g['parts'].get(part)
    out = []
    for n in sorted(gates, reverse=True)[:GATES_MAX]:
        g = gates[n]
        item = {'gate': n, 'link': 'monitor.html', 'parts': sorted(g['parts'])}
        timed = [(at, part) for part, at in g['parts'].items() if at]
        if timed:
            at, part = max(timed)
            item['phase'], item['phase_started'] = part, round(at, 1)
            item['phase_elapsed_s'] = round(max(0.0, now - at), 1)
        elif g['parts']:
            item['phase'] = sorted(g['parts'])[-1]
        if g.get('phase') and 'phase' not in item:
            item['phase'] = g['phase']
            if g.get('phase_started'):
                item['phase_started'] = round(g['phase_started'], 1)
                item['phase_elapsed_s'] = round(max(0.0, now - g['phase_started']), 1)
        start = g.get('started') or (min(at for at, _ in timed) if timed else None)
        if start:
            item['started'] = round(start, 1)
            item['elapsed_s'] = round(max(0.0, now - start), 1)
            item['since'] = 'step' if g.get('started') else 'containers'
        out.append(item)
    return out


def steps_part(steps):
    """The open top-level ledger steps that have no part of their own (not a gate's or a build's), oldest first."""
    out = []
    for s in steps:
        if s['parent'] or family(s['kind'], NOT_STEPS):
            continue
        out.append({'kind': s['kind'], 'name': s['name'], 'variant': s['variant'], 'started': round(s['start'], 1),
                    'elapsed_s': s['elapsed_s'], 'p90_s': s['p90_s'], 'link': 'monitor.html'})
    return out[:STEPS_MAX]


# ---- the Live Feed and the playtest ----
def step_of(value):
    if not isinstance(value, dict):
        return None
    out = {'n': number(value.get('n')), 'of': number(value.get('of')), 'text': clean_text(value.get('text'), 160)}
    return out if out['n'] is not None or out['text'] else None


def live_part(listing):
    """The Live Feed listing (tools/live_feed.py list_sessions) as the panel's part: the sessions writing now (shown
    running: their status moved within their stall time) and the count of the stalled ones."""
    if not isinstance(listing, dict) or not listing.get('ok'):
        raise RuntimeError(clean_text((listing or {}).get('error')) or 'the live folder cannot be read')
    rows = [r for r in listing.get('sessions') or () if isinstance(r, dict)]
    writing = [r for r in rows if r.get('shown') == 'running']
    stalled = sum(1 for r in rows if r.get('shown') == 'stalled')
    return {'there': True, 'writing': len(writing), 'stalled': stalled, 'link': 'live.html',
            'sessions': [{'id': clean_text(r.get('id'), 80), 'macro': clean_text(r.get('macro'), 120),
                          'title': clean_text(r.get('title'), 160), 'step': step_of(r.get('step')),
                          'age_s': number(r.get('age_s')), 'started': number(r.get('started'))}
                         for r in writing[:LIVE_SHOWN]]}


def playtest_part(status, now):
    """The Playtest page's status (tools/playtest_folder.py status) as the panel's part: whether one runs, and that run."""
    if not isinstance(status, dict) or not status.get('ok'):
        raise RuntimeError('the playtest folder cannot be read')
    row = status.get('run') if isinstance(status.get('run'), dict) else None
    out = {'there': True, 'running': bool(status.get('busy')) and row is not None, 'run': None, 'link': 'playtest.html',
           'starter': bool((status.get('starter') or {}).get('there'))}
    if out['running']:
        started = number(row.get('started'))
        out['run'] = {'id': clean_text(row.get('id'), 80), 'state': clean_text(row.get('state'), 20),
                      'play': clean_text(row.get('play'), 160), 'build': clean_text(row.get('build'), 160),
                      'machine': clean_text(row.get('machine'), 80), 'step': step_of(row.get('step')),
                      'script': step_of(row.get('script')), 'lane': clean_text(row.get('lane'), 20) or None,
                      'started': started, 'elapsed_s': round(max(0.0, now - started), 1) if started else None}
    return out


# ---- the operator's own lines ----
def extra_line(doc, now):
    """One line of the --now-extra file, checked, or None when it is not one (or past its until)."""
    if not isinstance(doc, dict):
        return None
    kind, text = doc.get('kind'), clean_text(doc.get('text'))
    if not isinstance(kind, str) or not EXTRA_KIND.match(kind) or not text:
        return None
    until = number(doc.get('until'))
    if until is not None and until < now:
        return None
    out = {'kind': kind, 'text': text}
    detail = clean_text(doc.get('detail'))
    if detail:
        out['detail'] = detail
    link = doc.get('link')
    if isinstance(link, str) and EXTRA_LINK.match(link) and '//' not in link:
        out['link'] = link
    if doc.get('page') in PAGES:
        out['page'] = doc['page']
    since = number(doc.get('since'))
    if since is not None and since <= now:
        out['since'] = round(since, 1)
        out['elapsed_s'] = round(now - since, 1)
    return out


class ExtraLines:
    """The --now-extra file: read again only when its size or write time changed."""

    def __init__(self, path):
        self.path = Path(path)
        self.seen, self.docs, self.problems = None, [], 0

    def lines(self, now):
        """(the lines shown now, the lines left out as not of the format, seconds since the file was written or None)."""
        try:
            st = self.path.stat()
        except OSError:
            self.seen, self.docs, self.problems = None, [], 0
            return [], 0, None
        key = (st.st_mtime_ns, st.st_size)
        if key != self.seen:
            self.seen, self.docs, self.problems = key, [], 0
            if st.st_size > EXTRA_MAX_BYTES:
                self.problems = 1
            else:
                with open(self.path, 'rb') as f:
                    raw = f.read(EXTRA_MAX_BYTES)
                for line in raw.decode('utf-8', 'replace').splitlines():
                    if not line.strip():
                        continue
                    try:
                        self.docs.append(json.loads(line))
                    except ValueError:
                        self.problems += 1
        shown = []
        bad = self.problems
        for doc in self.docs:
            line = extra_line(doc, now)
            if line is None:
                if not (isinstance(doc, dict) and number(doc.get('until')) is not None and doc['until'] < now):
                    bad += 1
                continue
            if len(shown) < EXTRA_MAX_LINES:
                shown.append(line)
        return shown, bad, round(max(0.0, now - st.st_mtime), 1)


# ---- the maintainer's notes ----
def notes_awaiting(store):
    """How many of the maintainer's notes await an answer (tools/tracker_notes.py NoteStore): the notes on entries
    and the new issues filed from the page."""
    on_entries = sum(s.get('awaiting') or 0 for s in store.index().values())
    return on_entries + (store.filed_summary().get('awaiting') or 0)


class NowBoard:
    """The /api/now document, made at most once per TTL seconds. BUILDS: the Monitor's build source (ask), ESTIMATES: the
    build estimates (doc), DOCKER: the docker executable the machine view may use, STEPS: the step-time ledger's path,
    LIVE: a function giving the Live Feed listing or None (no live folder now), PLAYTEST: a function giving the Playtest
    status or None, EXTRA: the --now-extra file's path, VERSION: a function giving the server's AmiWind version (the
    followed record's working_version or the VERSION file), whose release line no build run of an older line is shown
    against. Each may be None: that part is then empty (without VERSION, no run is left out for its line)."""

    def __init__(self, builds=None, estimates=None, docker=None, steps=None, live=None, playtest=None, extra=None,
                 ttl=TTL, clock=time.time, run=subprocess.run, version=None):
        self.builds, self.estimates, self.docker, self.live, self.playtest = builds, estimates, docker, live, playtest
        self.version = version
        self.ledger = OpenSteps(steps) if steps else None
        self.extra = ExtraLines(extra) if extra else None
        self.ttl, self.clock, self.run = ttl, clock, run
        self.lock = threading.Lock()
        self.kept = (None, None)
        self.notes_kept = (None, 0)

    def sources(self):
        return {'builds': self.builds is not None or self.estimates is not None,
                'gates': self.docker is not None or self.ledger is not None, 'steps': self.ledger is not None,
                'live': self.live is not None, 'playtest': self.playtest is not None, 'extra': self.extra is not None}

    def make(self, now):
        doc = {'ok': True, 'format': FORMAT, 'now': round(now, 3), 'ttl': self.ttl, 'sources': self.sources(),
               'builds': [], 'gates': [], 'steps': [], 'live': {'there': False, 'writing': 0, 'stalled': 0, 'sessions': []},
               'playtest': {'there': False, 'running': False, 'run': None}, 'extra': [], 'errors': {}}

        def part(name, fill):
            try:
                fill()
            except Exception as e:  # noqa: BLE001 - one source failing never fails the answer
                doc['errors'][name] = clean_text(str(e), 200) or type(e).__name__

        # the running containers, listed once for the gates and the builds; None when the server sees none or the
        # listing failed (its reason under errors.gates): the builds then go by their progress alone
        listed = []
        if self.docker is not None:
            listed = None

            def containers():
                nonlocal listed
                listed = running_containers(self.docker, self.run)
            part('gates', containers)
        line = None
        if self.version is not None:
            try:
                line = version_line(self.version())
            except Exception:  # noqa: BLE001 - no version read: no run is left out for its line
                line = None
        doc['working_line'] = line_text(line)
        doc['builds_left_out'] = []
        if self.builds is not None or self.estimates is not None:
            names = [n for n, _ in listed] if listed is not None and self.docker is not None else None
            part('builds', lambda: doc.__setitem__('builds', builds_part(self.builds, self.estimates, now, names, line,
                                                                         doc['builds_left_out'])))
        steps = []
        if self.ledger is not None:
            def ledger():
                steps.extend(self.ledger.now_open(now))
            part('steps', ledger)
            doc['steps'] = steps_part(steps)
        if (self.docker is not None and listed is not None) or (self.docker is None and steps):
            def gates():
                doc['gates'] = gates_part(gates_of(listed or []), steps, now)
            part('gates', gates)
        if self.live is not None:
            def live():
                listing = self.live()
                if listing is not None:
                    doc['live'] = live_part(listing)
            part('live', live)
        if self.playtest is not None:
            def playtest():
                status = self.playtest()
                if status is not None:
                    doc['playtest'] = playtest_part(status, now)
            part('playtest', playtest)
        if self.extra is not None:
            def extra():
                lines, bad, age = self.extra.lines(now)
                doc['extra'] = lines
                doc['extra_file'] = {'there': age is not None, 'age_s': age, 'left_out': bad,
                                     'stale': age is not None and age > EXTRA_STALE_S}
            part('extra', extra)
        doc['made_s'] = round(max(0.0, self.clock() - now), 3)
        return doc

    def doc(self):
        """The document: the one made less than TTL seconds ago, else a new one (pages asking at once wait for it)."""
        with self.lock:
            now = self.clock()
            at, kept = self.kept
            if kept is not None and now - at < self.ttl:
                return kept
            kept = self.make(now)
            self.kept = (now, kept)
            return kept

    def notes(self, store):
        """notes_awaiting(STORE), counted again only when its files changed."""
        key = store.files_key()
        with self.lock:
            if self.notes_kept[0] == key:
                return self.notes_kept[1]
        count = notes_awaiting(store)
        with self.lock:
            self.notes_kept = (key, count)
        return count


if __name__ == '__main__':
    import sys
    print(__doc__)
    sys.exit(0)
