#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A build's time estimate from what its plan rebuilds, checked against what happened (docs/BUILD_ETA.md).

Before any stage runs, the builder prints its plan: which stages are reused, which are reused only if the stages before
them write the same files again, and which are rebuilt; for a rebuilt stage how many units it bakes (the rest come
from the unit caches) and how many workers it may use. This module turns that plan into an estimate:

- a rebuilt stage is timed from its own history, keyed by the number of units it bakes: the processor work it did
  with every unit from the cache, plus the measured work per unit baked, run at the speed the stage has reached;
- a reused stage at its reuse time; a reuse at risk spans from the reuse time (low end) to a rebuild with every unit
  from the cache;
- the stages are placed on the plan's lanes: a stage starts when the stages it waits for have passed (the dependencies
  the builder recorded), and the stages running at the same time share the build's workers. Never the plain sum;
- the low and high ends come from the spread of each stage's own history.

While the build runs, the estimate is recomputed from the log: the stages that have passed count with their real
times, a running stage's remaining part comes from its progress lines (units or frames done of planned) as well as
from its history, and the stages still to come from the model. When the build has ended, `score` compares the first
estimate and the running one at 25, 50 and 75 % of the real stage time with the real wall.

History: `history` reads the run folders (build-state.json: the stage times, processor time, cores, workers and
dependencies; RESOURCE-PLAN.json: the units each stage baked; build-progress.json: when the stages began) and the
performance database (tools/perf_db.py, docs/PERF_DATABASE.md: stage times and, from RESOURCE-PLAN.json, units)
into one history file. Standard library only.

  build_eta.py history --runs WORKSPACE/build [--db PERF_DB] [--before RUN] --out HISTORY.json
  build_eta.py estimate --log RUN.console.log --history HISTORY.json [--now EPOCH] [--json]
  build_eta.py score --log RUN.console.log --history HISTORY.json [--json]
"""
import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import time

SCHEMA = 'build-eta-1'
HISTORY_SCHEMA = 'build-eta-history-1'
BUDGET = 24              # workers of a build when its log names none
KEEP = 12                # newest samples per stage and kind whose median is a stage's estimate
SPREAD = 24              # newest samples per stage and kind whose fastest and slowest are its low and high ends
KEEP_FILE = 24           # newest samples per stage and kind that a history file keeps (unit samples are all kept)
REUSE_DEFAULT = 2.0      # seconds: a reused stage without history
NO_HISTORY = 120.0       # seconds: a rebuilt stage without history and without a planned wall
ONE_SAMPLE = (0.75, 1.5)  # the spread of an estimate from one sample
CHECKPOINTS = (0.25, 0.5, 0.75)
BLEND_FULL = 0.25        # from this share of a stage's units done, its own progress decides its remaining time
UNIT_FLOOR, UNIT_SHARE = 20, 0.02  # a build measures a stage's work per unit when it baked this many units (or share)

DUR = re.compile(r'^~?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?$')
STAGE = r'[a-z0-9][a-z0-9_-]*'
RE_RUN = re.compile(r'^Run name: (\S+)')
RE_PREFLIGHT = re.compile(r'reuse preflight: (\d+) of (\d+) stages reusable, (\d+) rebuilt')
RE_PLAN_HEAD = re.compile(r'^Stage plan \(')
RE_PLAN_ROW = re.compile(r'^   (%s): (?:reused from (\S+)(?: \((if .*)\))?|rebuild: ?(.*))$' % STAGE)
RE_IF = re.compile(r'^if (.*) writes? the same files again$')
RE_CACHE = re.compile(r'([A-Za-z0-9_.-]+): (\d+) of (\d+) units from the cache')
RE_RES_HEAD = re.compile(r'^Resource plan: (\d+) of (\d+) stages run;.*?(?:--jobs (\d+))?$')
RE_RES_ROW = re.compile(r'^  (?:OK|WILL THROTTLE|WILL NOT FIT)\s+(%s)\s+(\d+) of (\d+) workers;.*?wall about (\S+)' % STAGE)
RE_RES_UNITS = re.compile(r'^\s+units: (\d+) reused, (\d+) to bake \(of (\d+) stored')
RE_RES_SUM = re.compile(r'^Resource plan: .*expected wall about (\S+) \(stages added up\)')
RE_START = re.compile(r'^Build \[(\d+)/(\d+)\]: (%s), (\d+) worker\(s\)' % STAGE)
RE_DONE = re.compile(r'^Completed (%s): (\d+(?:\.\d+)?)s' % STAGE)
RE_BEAT = re.compile(r'^\[\+[0-9hms.]+\] \[heartbeat\] (%s): .*?still working, ([0-9hms.]+)' % STAGE)
RE_ETA = re.compile(r'^\[eta\] (\d+(?:\.\d+)?) %, ETA (\S+)')
RE_SEG = re.compile(r"^(%s): .*?(\d+)/(\d+) (\w+) done(?:.*?\(log counter '([^']*)'\))?" % STAGE)
RE_PARALLEL = re.compile(r'^Parallel build: (\d+) total workers')
RE_COMPILE = re.compile(r'^Compilation started: (\S+)')
RE_STARTED = re.compile(r'^Started: (\S+)')
RE_FINISHED = re.compile(r'^Finished: (\S+)')
RE_ELAPSED = re.compile(r'^Elapsed: (\d+) hrs (\d+) mins (\d+) secs')
RE_RESULT = re.compile(r'^Compilation (finished without errors|failed)')


def seconds(text):
    """'1h18m', '5m45s', '34.8s', '~58m58s' -> seconds; None for anything else."""
    m = DUR.match(str(text or '').strip())
    if not m or not any(m.groups()):
        return None
    h, mi, s = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)


def fmt(secs):
    """Seconds as '9h40m', '12m05s' or '42s'."""
    if secs is None:
        return '?'
    secs = max(0, int(round(secs)))
    if secs >= 3600:
        return '%dh%02dm' % (secs // 3600, secs % 3600 // 60)
    if secs >= 60:
        return '%dm%02ds' % (secs // 60, secs % 60)
    return '%ds' % secs


def iso_epoch(text):
    if not isinstance(text, str) or not text:
        return None
    try:
        value = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.timezone.utc)
    return value.timestamp()


def num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) \
        else None


def intv(value):
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else None


def median(values):
    v = sorted(values)
    n = len(v)
    return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0)


# --------------------------------------------------------------------------
# The console log


class Log:
    """A build console log read line by line (feed); a growing log is read on from where it stopped.

    The stage clock: the builder prints when a stage starts (Build [i/N]), how long it took (Completed X: Ns), and
    heartbeat lines with how long a running stage has worked so far; the clock is the latest of those, so every
    start, end and progress line gets its time in seconds since the first stage began."""

    def __init__(self):
        self.run = None
        self.compile_started = None
        self.started = self.finished = self.elapsed = None
        self.result = None
        self.preflight = None
        self.plan = {}                   # stage -> {state, source, to_bake, stored, workers, max_workers, wall}
        self.order = []
        self.budget = None
        self.plan_sum = None             # the resource plan's 'expected wall (stages added up)'
        self.starts = {}                 # stage -> (clock, workers)
        self.ends = {}                   # stage -> (clock, seconds)
        self.progress = []               # (clock, stage, done, total, unit)
        self.builder_eta = []            # (clock, percent, seconds)
        self.clock = 0.0
        self.lines = 0
        self.offset = 0                  # bytes read (read_from)
        self._block = None
        self._res_stage = None
        self._partial = b''

    def read_from(self, path, most=None):
        """Read PATH on from self.offset (at most MOST bytes); a torn last line waits for the next read."""
        with open(path, 'rb') as f:
            f.seek(self.offset)
            raw = f.read() if most is None else f.read(most)
        self.offset += len(raw)
        raw = self._partial + raw
        lines = raw.split(b'\n')
        self._partial = lines.pop()
        for line in lines:
            self.feed(line.decode('utf-8', 'replace').rstrip('\r'))
        return self

    def feed(self, line):
        self.lines += 1
        if self._block == 'plan':
            m = RE_PLAN_ROW.match(line)
            if m:
                return self._plan_row(m)
            if not line.startswith('   '):
                self._block = None
        if self._block == 'resource':
            m = RE_RES_ROW.match(line)
            if m:
                name = m.group(1)
                row = self._stage(name)
                row['workers'], row['max_workers'] = int(m.group(2)), int(m.group(3))
                row['wall'] = seconds(m.group(4))
                self._res_stage = name
                return None
            m = RE_RES_UNITS.match(line)
            if m and self._res_stage:
                row = self._stage(self._res_stage)
                row['to_bake'], row['stored'] = int(m.group(2)), int(m.group(3))
                return None
            if not line.startswith('  '):
                self._block = None
        if line.startswith('Build ['):
            m = RE_START.match(line)
            if m:
                self.starts.setdefault(m.group(3), (self.clock, int(m.group(4))))
            return None
        if line.startswith('Completed '):
            m = RE_DONE.match(line)
            if m and m.group(1) in self.starts and m.group(1) not in self.ends:
                took = float(m.group(2))
                end = self.starts[m.group(1)][0] + took
                self.clock = max(self.clock, end)
                self.ends[m.group(1)] = (end, took)
            return None
        if line.startswith('[+'):
            # a heartbeat: the stage has been working this long (its [+T] counts from another start)
            m = RE_BEAT.match(line)
            if m and m.group(1) in self.starts and m.group(1) not in self.ends:
                t = seconds(m.group(2))
                if t is not None:
                    self.clock = max(self.clock, self.starts[m.group(1)][0] + t)
            return None
        if line.startswith('[eta] '):
            return self._eta(line)
        if self._block is None:
            self._other(line)
        return None

    def _stage(self, name):
        if name not in self.plan:
            self.plan[name] = {'state': None, 'source': None, 'to_bake': None, 'stored': None, 'workers': None,
                               'max_workers': None, 'wall': None, 'if': None, 'changed': False}
            self.order.append(name)
        return self.plan[name]

    def _plan_row(self, m):
        name, source, cond, rebuild = m.groups()
        row = self._stage(name)
        if source:
            row['state'], row['source'] = ('at-risk' if cond else 'reused'), source
            if cond:
                names = RE_IF.match(cond)
                row['if'] = [s.strip() for s in names.group(1).split(',')] if names else []
        else:
            row['state'] = 'rebuild'
            row['changed'] = (rebuild or '').startswith('changed:')
            caches = RE_CACHE.findall(rebuild or '')
            if caches and row['to_bake'] is None:
                row['to_bake'] = sum(int(total) - int(hit) for _, hit, total in caches)
                row['stored'] = sum(int(total) for _, _, total in caches)
        return None

    def _eta(self, line):
        parts = line.split(' | ')
        m = RE_ETA.match(parts[0])
        if m:
            self.builder_eta.append((self.clock, float(m.group(1)), seconds(m.group(2))))
        for part in parts[1:]:
            seg = RE_SEG.match(part.strip())
            if seg:
                self.progress.append((self.clock, seg.group(1), int(seg.group(2)), int(seg.group(3)),
                                      seg.group(5) or seg.group(4)))
        return None

    def _other(self, line):
        if line.startswith('Run name: '):
            m = RE_RUN.match(line)
            if m and not self.run:
                self.run = m.group(1)
        elif RE_PLAN_HEAD.match(line):
            self._block = 'plan'
        elif line.startswith('Resource plan: '):
            m = RE_RES_SUM.match(line)
            if m:
                self.plan_sum = seconds(m.group(1))
            m = RE_RES_HEAD.match(line)
            if m:
                self._block = 'resource'
                if m.group(3):
                    self.budget = int(m.group(3))
        elif 'reuse preflight: ' in line and self.preflight is None:
            m = RE_PREFLIGHT.search(line)
            if m:
                self.preflight = tuple(int(x) for x in m.groups())
        elif line.startswith('Parallel build: '):
            m = RE_PARALLEL.match(line)
            if m and self.budget is None:
                self.budget = int(m.group(1))
        elif line.startswith('Compilation '):
            m = RE_COMPILE.match(line)
            if m:
                self.compile_started = iso_epoch(m.group(1))
            m = RE_RESULT.match(line)
            if m:
                self.result = 'passed' if m.group(1).startswith('finished') else 'failed'
        elif line.startswith('Started: '):
            self.started = iso_epoch(RE_STARTED.match(line).group(1))
        elif line.startswith('Finished: '):
            self.finished = iso_epoch(RE_FINISHED.match(line).group(1))
        elif line.startswith('Elapsed: '):
            m = RE_ELAPSED.match(line)
            if m:
                h, mi, s = (int(x) for x in m.groups())
                self.elapsed = float(h * 3600 + mi * 60 + s)

    # what the log says at a moment of the stage clock

    def has_plan(self):
        return any(row['state'] for row in self.plan.values())

    def ended(self):
        return self.elapsed is not None

    def span(self):
        """The real stage time: the last stage end."""
        return max((end for end, _ in self.ends.values()), default=0.0)

    def at(self, clock):
        """(done {stage: end}, running {stage: start}, progress {stage: [(clock, done, total)]}) at CLOCK. A stage's
        progress is that of the counter it reported last (a stage that counts its frames twice, in two phases,
        starts its second count again from zero)."""
        done = {s: end for s, (end, _) in self.ends.items() if end <= clock + 1e-6}
        running = {s: start for s, (start, _) in self.starts.items() if start <= clock + 1e-6 and s not in done}
        progress, counter = {}, {}
        for t, s, d, n, what in self.progress:
            if t <= clock + 1e-6 and s in running and n > 0:
                if counter.get(s) != (what, n):
                    counter[s] = (what, n)
                    progress[s] = []
                progress[s].append((t, d, n))
        return done, running, progress


def read_log(path):
    return Log().read_from(path)


# --------------------------------------------------------------------------
# History


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            value = json.load(f)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def run_record(folder):
    """One run folder as (build, samples, dependencies), or None without a readable build-state.json."""
    folder = Path(folder)
    state = read_json(folder / 'build-state.json')
    if not state or not isinstance(state.get('steps'), list):
        return None
    plan = read_json(folder / 'RESOURCE-PLAN.json') or {}
    progress = read_json(folder / 'build-progress.json') or {}
    units = {}
    for row in plan.get('stages') or []:
        if isinstance(row, dict) and isinstance(row.get('stage'), str) and isinstance(row.get('units'), dict):
            units[row['stage']] = row['units']
    at = iso_epoch(state.get('build_started_at'))
    began = iso_epoch(progress.get('started_at'))
    samples, deps = [], {}
    for step in state['steps']:
        name = step.get('name') if isinstance(step, dict) else None
        if not isinstance(name, str):
            continue
        deps[name] = [d for d in step.get('dependencies') or [] if isinstance(d, str)]
        wall = num(step.get('elapsed_seconds'))
        if step.get('status') != 'passed' or wall is None:
            continue
        prof = step.get('profile') if isinstance(step.get('profile'), dict) else {}
        cores = step.get('cores') if isinstance(step.get('cores'), dict) else {}
        u = units.get(name) or {}
        samples.append({'run': folder.name, 'at': at, 'stage': name, 'kind': 'reused' if step.get('reused') else 'ran',
                        'refused': bool(step.get('reuse_refused')), 'wall': round(wall, 3),
                        'cpu': num(prof.get('cpu_seconds')),
                        'cores': num(cores.get('cores_mean')) or num(prof.get('cores_avg')),
                        'workers': num(cores.get('allowed_mean')) or num(prof.get('jobs_mean')) or num(step.get('jobs')),
                        'to_bake': intv(u.get('to_bake')), 'stored': intv(u.get('held')),
                        'start': num(step.get('started_seconds')), 'source': 'run'})
    build = {'run': folder.name, 'at': at, 'result': state.get('status'), 'span': num(state.get('elapsed_seconds')),
             'pre': (began - at) if began is not None and at is not None and began >= at else None, 'total': None,
             'stages': len(deps), 'source': 'run'}
    return build, samples, deps


def db_records(path):
    """(builds, samples) from the performance database: the stage view (wall, processor time, cores, workers,
    reuse) and the units each stage baked (metrics scope 'stage-units', read from RESOURCE-PLAN.json)."""
    db = sqlite3.connect('file:%s?mode=ro&immutable=1' % Path(path).as_posix(), uri=True)
    try:
        builds = {}
        for run, started, finished, wall, result in db.execute(
                'SELECT run, started_utc, finished_utc, wall_s, result FROM run_view'):
            at, end = iso_epoch(started), iso_epoch(finished)
            builds[run] = {'run': run, 'at': at, 'result': result, 'span': num(wall), 'pre': None,
                           'total': (end - at) if at is not None and end is not None and end >= at else None,
                           'stages': None, 'source': 'db'}
        units = {}
        try:
            for run, name, value in db.execute("SELECT run, name, value FROM metrics WHERE scope = 'stage-units'"):
                stage, _, key = str(name).rpartition('.')
                units.setdefault((run, stage), {})[key] = value
        except sqlite3.OperationalError:
            pass
        samples = []
        for run, stage, status, reused, wall, cpu, cores, jobs, jobs_mean, started in db.execute(
                'SELECT run, stage, status, reused, wall_s, cpu_s, cores, jobs, jobs_mean, started_s FROM stage_view'):
            if status != 'passed' or num(wall) is None:
                continue
            u = units.get((run, stage), {})
            samples.append({'run': run, 'at': (builds.get(run) or {}).get('at'), 'stage': stage,
                            'kind': 'reused' if reused else 'ran', 'refused': False, 'wall': round(wall, 3),
                            'cpu': num(cpu), 'cores': num(cores), 'workers': num(jobs_mean) or num(jobs),
                            'to_bake': int(u['to_bake']) if num(u.get('to_bake')) is not None else None,
                            'stored': int(u['stored']) if num(u.get('stored')) is not None else None,
                            'start': num(started), 'source': 'db'})
        return list(builds.values()), samples
    finally:
        db.close()


def build_history(run_roots=(), db=None, before=None, keep=KEEP_FILE):
    """The history file's document from run folders (preferred: they carry the dependencies) and the database.
    before: leave out runs that began at or after that run (or epoch), for checking an estimate against a build
    the history must not know."""
    builds, samples, deps_by_run = {}, {}, {}
    for root in run_roots:
        for folder in sorted(Path(root).iterdir()) if Path(root).is_dir() else []:
            rec = run_record(folder) if folder.is_dir() else None
            if rec is None:
                continue
            b, s, d = rec
            builds[b['run']] = b
            for row in s:
                samples[(row['run'], row['stage'])] = row
            deps_by_run[b['run']] = (b['at'] or 0, d)
    if db:
        dbuilds, dsamples = db_records(db)
        for b in dbuilds:
            mine = builds.get(b['run'])
            if mine is None:
                builds[b['run']] = b
            elif mine.get('total') is None:
                mine['total'] = b['total']
        for row in dsamples:
            key = (row['run'], row['stage'])
            mine = samples.get(key)
            if mine is None:
                samples[key] = row
            elif mine.get('to_bake') is None and row.get('to_bake') is not None:
                mine['to_bake'], mine['stored'] = row['to_bake'], row['stored']
    cut = None
    if before is not None:
        cut = num(before) if num(before) is not None else (builds.get(str(before)) or {}).get('at')
        if cut is None:
            raise ValueError('--before: no build %s in the history' % before)
    if cut is not None:
        builds = {k: b for k, b in builds.items() if b.get('at') is not None and b['at'] < cut}
        samples = {k: s for k, s in samples.items() if k[0] in builds}
        deps_by_run = {k: v for k, v in deps_by_run.items() if k in builds}
    count = {}
    for run, _ in samples:
        count[run] = count.get(run, 0) + 1
    for b in builds.values():
        if not b.get('stages'):
            b['stages'] = count.get(b['run'], 0)
    # the dependencies: the newest finished run that recorded the most stages
    deps = {}
    if deps_by_run:
        _, deps = max(deps_by_run.values(), key=lambda v: (len(v[1]), v[0]))
    kept = []
    by = {}
    for row in samples.values():
        by.setdefault((row['stage'], row['kind']), []).append(row)
    for rows in by.values():
        rows.sort(key=lambda r: -(r.get('at') or 0))
        kept += [r for i, r in enumerate(rows) if i < keep or r.get('to_bake')]
    kept.sort(key=lambda r: (r['stage'], -(r.get('at') or 0)))
    return {'schema': HISTORY_SCHEMA, 'made': round(time.time(), 3),
            'before': cut, 'builds': sorted(builds.values(), key=lambda b: b.get('at') or 0),
            'samples': kept, 'deps': deps}


def load_history(path):
    doc = read_json(path)
    if not doc or doc.get('schema') != HISTORY_SCHEMA:
        raise ValueError('%s: not a %s file' % (path, HISTORY_SCHEMA))
    return doc


def history_before(doc, cut):
    """DOC without the builds that began at or after CUT (epoch), and without their stage samples: an estimate of a
    build never learns from that build itself or from a later one."""
    if cut is None:
        return doc
    builds = [b for b in doc.get('builds') or [] if b.get('at') is not None and b['at'] < cut - 1]
    keep = {b['run'] for b in builds}
    out = dict(doc)
    out['builds'] = builds
    out['samples'] = [s for s in doc.get('samples') or [] if s.get('run') in keep]
    return out


# --------------------------------------------------------------------------
# The model


def quantile(values, q):
    """The nearest-rank quantile Q of VALUES."""
    v = sorted(values)
    return v[min(len(v) - 1, max(0, int(math.ceil(q * len(v))) - 1))] if v else None


def _spread(lo, mid, hi, n):
    if n <= 1:
        return mid * ONE_SAMPLE[0], mid, mid * ONE_SAMPLE[1]
    return min(lo, mid), mid, max(hi, mid)


def _three(values):
    """(low, mid, high) of a stage's samples, newest first: the median of the newest KEEP and the fastest and the
    slowest of the newest SPREAD (a spread that holds what the stage has done lately, not only its typical run)."""
    return min(values[:SPREAD]), median(values[:KEEP]), max(values[:SPREAD])


class Model:
    """Each stage's estimate (low, mid, high) as (fixed seconds, processor work in seconds, cap in cores), from the
    history: fixed is a reused stage's wall (it holds one worker), work runs at the workers the stage gets, up to the
    cores it has reached in its history (cap)."""

    def __init__(self, history, budget=None):
        self.history = history
        self.budget = budget or BUDGET
        self.deps = {k: tuple(v) for k, v in (history.get('deps') or {}).items()}
        self.by = {}
        for row in sorted(history.get('samples') or [], key=lambda r: -(r.get('at') or 0)):
            self.by.setdefault(row['stage'], []).append(row)
        # the time a build spends before its first stage and after its last: from the passed builds of the whole
        # game (those that ran or reused nearly every stage)
        builds = history.get('builds') or []
        most = max((b.get('stages') or 0 for b in builds), default=0)
        tails = [b['total'] - b['span'] for b in builds
                 if num(b.get('total')) is not None and num(b.get('span')) is not None and b['total'] >= b['span']
                 and b.get('result') == 'passed' and (b.get('stages') or 0) >= 0.8 * most][::-1]
        self.overheads = _three(tails) if tails else (0.0, 0.0, 0.0)
        self.overhead = self.overheads[1]
        self.overhead_n = len(tails[:SPREAD])

    def reuse(self, stage):
        walls = [r['wall'] for r in self.by.get(stage, []) if r['kind'] == 'reused'][:SPREAD]
        if not walls:
            return [(REUSE_DEFAULT, 0.0, 1.0)] * 3, 'reused (no history: %s)' % fmt(REUSE_DEFAULT)
        lo, mid, hi = _spread(*_three(walls), len(walls))
        return [(lo, 0.0, 1.0), (mid, 0.0, 1.0), (hi, 0.0, 1.0)], 'reused (%d builds, median %s)' % (len(walls), fmt(mid))

    def rebuild(self, stage, n, plan_wall=None):
        """A rebuilt stage that bakes N units (None: the plan names no units for it). Every estimate is work (in
        processor seconds) at a speed (the cores the stage reached): alone on the build it takes work / speed; beside
        other stages it gets its share of the workers (simulate). The stage's own walls hold what it costs beside the
        stages it usually runs with; the units baked add their measured processor time per unit."""
        ran = [r for r in self.by.get(stage, []) if r['kind'] == 'ran' and num(r.get('cpu')) and r['wall'] > 0]
        # the builds that baked enough units for the work per unit to show (one or two units measure the stage's
        # own spread, not the units)
        big = [r for r in ran if (r.get('to_bake') or 0) >= max(UNIT_FLOOR, UNIT_SHARE * (r.get('stored') or 0))]
        small = [r for r in ran if r not in big][:SPREAD]
        if not ran:
            wall = plan_wall if plan_wall else NO_HISTORY
            why = "the plan's wall" if plan_wall else 'no history'
            return [(0.0, wall * 0.5, 1.0), (0.0, wall, 1.0), (0.0, wall * 3, 1.0)], 'rebuilt (%s: %s)' % (why, fmt(wall))
        pool = small or big[:SPREAD]
        recent = pool[:KEEP]
        speed = max(min(sum(r['cpu'] for r in recent) / sum(r['wall'] for r in recent), float(self.budget)), 1.0)
        lo, mid, hi = _spread(*_three([r['wall'] for r in pool]), len(pool))
        base = (lo * speed, mid * speed, hi * speed)
        if n and big:
            # the processor time per unit baked: the time above the stage's own (its builds that baked next to
            # nothing), over the units baked, summed over the builds that baked units
            own = median([r['cpu'] for r in small[:KEEP]]) if small else 0.0
            extra = [max(r['cpu'] - own, 0.0) for r in big]
            each = [x / r['to_bake'] for x, r in zip(extra, big)]
            c_mid = sum(extra) / sum(r['to_bake'] for r in big)
            c_lo, _, c_hi = _three(each)
            c = _spread(min(c_lo, c_mid), c_mid, max(c_hi, c_mid), len(each))
            uspeed = max(min(sum(r['cpu'] for r in big) / sum(r['wall'] for r in big), float(self.budget)), 1.0)
            out = []
            for i in range(3):
                own_work = base[i] if small else 0.0
                alone = own_work / speed + n * c[i] / uspeed      # the stage's own part at its own speed, the units
                work = own_work + n * c[i]                        # at the speed of the builds that baked units
                out.append((0.0, work, max(work / alone, 1.0) if alone > 0 else speed))
            basis = ('rebuilt (%d units to bake x %.1f processor s each, from %d builds that baked units, at %.1f '
                     'cores)' % (n, c[1], len(big), uspeed))
            return out, basis
        if n:
            work = [base[0], base[1], max(base[2], base[1] * 3)]
            basis = ('rebuilt (%d units to bake, but no build of it baked units yet: its %d last builds)'
                     % (n, len(recent)))
            return [(0.0, w, speed) for w in work], basis
        what = 'every unit from the cache' if n == 0 else 'no units in the plan'
        basis = 'rebuilt, %s (the median of its %d last builds: %s)' % (what, len(recent), fmt(mid))
        return [(0.0, w, speed) for w in base], basis

    def stage(self, stage, row, plan=None):
        """[(fixed, work, cap)] * 3 and the basis for one stage of the plan. A reuse at risk (reused only if the
        stages it names write the same files again) is expected to run again when one of those stages is rebuilt
        because its sources or its inputs changed, else to be reused; its low end is the reuse, its high end the
        rebuild."""
        state = row.get('state')
        if state == 'reused':
            return self.reuse(stage)
        if state == 'at-risk':
            low, lbasis = self.reuse(stage)
            high, hbasis = self.rebuild(stage, 0, row.get('wall'))
            changed = [s for s in row.get('if') or () if (plan or {}).get(s, {}).get('changed')]
            if changed:
                return [low[0], high[1], high[2]], 'expected to run again (%s changed): %s; at best %s' % (
                    ', '.join(changed[:3]), hbasis, lbasis)
            return [low[0], low[1], high[2]], 'expected to be reused: %s; at worst %s' % (lbasis, hbasis)
        return self.rebuild(stage, row.get('to_bake'), row.get('wall'))


def waterfill(total, caps):
    """The cores of TOTAL that stages using at most CAPS each get when they run at the same time: each its cap
    while they fit, and when they ask for more than there is, each the same share of its cap (the machine's
    threads shared out among all the stages' workers)."""
    asked = sum(caps)
    scale = min(1.0, float(total) / asked) if asked > 0 else 1.0
    return [c * scale for c in caps]


def simulate(order, params, deps, budget, t0=0.0, done=None, active=None):
    """The stages on the plan's lanes. params: {stage: (fixed, work, cap)}; done: {stage: end}; active: {stage: [start,
    fixed left, work left]}. A stage starts when every stage it waits for (and that the plan has) has passed; the
    running stages share BUDGET workers (a reused stage holds one). Returns {'span', 'start', 'end', 'after'}."""
    finished = dict(done or {})
    start, end, after = {}, dict(finished), {}
    run = {}
    for s, (st, f, w) in (active or {}).items():
        run[s] = [f, w, params[s][2]]
        start[s] = st
    pending = [s for s in order if s not in finished and s not in run]
    planned = set(order)
    t = t0
    for _ in range(4 * len(order) + 8):
        for s in list(pending):
            need = [d for d in deps.get(s, ()) if d in planned]
            if all(d in finished for d in need):
                pending.remove(s)
                f, w, cap = params[s]
                run[s] = [f, w, cap]
                start[s] = t
                after[s] = max(need, key=lambda d: finished[d]) if need else None
        if not run:
            if not pending:
                break
            s = pending.pop(0)                     # waits for a stage the plan never runs: started anyway
            f, w, cap = params[s]
            run[s], start[s], after[s] = [f, w, cap], t, None
        names = list(run)
        caps = [1.0 if run[s][0] > 0 else max(run[s][2], 1e-6) for s in names]
        alloc = waterfill(max(budget, 1), caps)
        dt = math.inf
        for s, a in zip(names, alloc):
            f, w, cap = run[s]
            if f > 0:
                dt = min(dt, f)
            elif w > 0:
                dt = min(dt, w / max(min(a, cap), 1e-9))
            else:
                dt = 0.0
        dt = 0.0 if dt is math.inf else dt
        t += dt
        for s, a in zip(names, alloc):
            f, w, cap = run[s]
            if f > 0:
                f = max(f - dt, 0.0)
                if f <= 1e-9 and w > 0:
                    f = 0.0
            elif w > 0:
                w = max(w - dt * min(a, cap), 0.0)
            if f <= 1e-6 and w <= 1e-6:
                del run[s]
                finished[s] = end[s] = t
            else:
                run[s] = [f, w, cap]
    return {'span': max(end.values(), default=t0), 'start': start, 'end': end, 'after': after}


def critical(sim, done_after=None):
    """The chain of stages that decided the end: from the last stage to end, back through what each waited for."""
    if not sim['end']:
        return []
    s = max(sim['end'], key=lambda k: sim['end'][k])
    chain, seen = [], set()
    after = dict(done_after or {})
    after.update(sim['after'])
    while s and s not in seen:
        chain.append(s)
        seen.add(s)
        s = after.get(s)
    return chain[::-1]


# --------------------------------------------------------------------------
# Estimates


def estimate_id(run, kind, clock, mids):
    raw = json.dumps(['build-eta', SCHEMA, run, kind, round(clock), [round(x) for x in mids]])
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:8]


OVERRUN = (0.02, 0.1, 0.5)   # a stage past its estimate: what is left, as a share of the time it has run
RECENT_S = 1800.0            # the newest part of a running stage whose progress lines give its speed now


def _restart(log, model, params, clock):
    """(done, active, progress) at CLOCK: the stages passed by then with their real ends, the running ones with what
    is left of them: from their progress lines (units or frames done of planned) as their share of the stage grows,
    else from their history; a stage that has run past its estimate gets a share of the time it has run."""
    done, running, progress = log.at(clock)
    params_mid = params[1]
    order = log.order
    # the allocation the running stages have at CLOCK (the same sharing as the lanes)
    names = [s for s in order if s in running]
    caps = [1.0 if params_mid[s][0] > 0 else max(params_mid[s][2], 1e-6) for s in names]
    alloc = dict(zip(names, waterfill(model.budget, caps)))
    actives = []
    for variant in range(3):
        act = {}
        for s in names:
            f, w, cap = params[variant][s]
            gone = clock - running[s]
            rate = max(min(alloc[s], cap), 1e-6)
            if f > 0 and w == 0:
                # a reuse: its wall, and past it a rebuild with every unit from the cache (a refused reuse)
                if gone < f:
                    act[s] = (running[s], f - gone, 0.0)
                    continue
                f, w, cap = (0.0,) + model.rebuild(s, 0, log.plan.get(s, {}).get('wall'))[0][variant][1:]
                rate = max(min(alloc[s], cap), 1e-6)
                gone = max(gone - params[variant][s][0], 0.0)
            model_left = w - gone * rate
            if model_left <= 0.02 * w:
                model_left = max(OVERRUN[variant] * gone * rate, 0.02 * w)
            pts = progress.get(s)
            if pts:
                t1, d1, n1 = pts[-1]
                p = d1 / n1 if n1 else 0.0
                if 0 < p < 1:
                    # its recent speed: the progress lines of the newest third of its time, at most the newest
                    # RECENT_S (a change of the machine's share mid-run shows within that), else its whole time
                    since = max(running[s] + (t1 - running[s]) * 2 / 3, t1 - RECENT_S)
                    early = [x for x in pts if x[0] <= since]
                    t0, d0 = (early[-1][0], early[-1][1]) if early and early[-1][1] < d1 and early[-1][0] < t1 else \
                        (running[s], 0)
                    speed = (d1 - d0) / max(t1 - t0, 1e-6)
                    obs_left = (n1 - d1) / speed * rate if speed > 0 else model_left
                    weight = min(1.0, p / BLEND_FULL)
                    model_left = (1 - weight) * w * (1 - p) + weight * obs_left
            act[s] = (running[s], 0.0, model_left)
        actives.append(act)
    return done, actives, progress


def estimate(log, history, clock=None, now=None):
    """The estimate document for LOG at stage clock CLOCK (None: before any stage, the first estimate). The history
    counts only the builds that began before this one."""
    history = history_before(history, log.compile_started or log.started)
    model = Model(history, log.budget)
    order = [s for s in log.order if log.plan[s].get('state')]
    params = [{}, {}, {}]
    basis = {}
    for s in order:
        three, basis[s] = model.stage(s, log.plan[s], log.plan)
        for v in range(3):
            params[v][s] = three[v]
    first = clock is None
    clock = 0.0 if first else clock
    if first:
        done, actives, progress = {}, [{}, {}, {}], {}
    else:
        done, actives, progress = _restart(log, model, params, clock)
    sims = [simulate(order, params[v], model.deps, model.budget, t0=clock, done=done, active=actives[v])
            for v in range(3)]
    spans = [max(sim['span'], clock) for sim in sims]
    totals = [span + over for span, over in zip(spans, model.overheads)]
    kind = 'first' if first else ('final' if log.ended() else 'running')
    counts = {'stages': len(order), 'reused': sum(log.plan[s]['state'] == 'reused' for s in order),
              'at_risk': sum(log.plan[s]['state'] == 'at-risk' for s in order),
              'rebuilt': sum(log.plan[s]['state'] == 'rebuild' for s in order),
              'to_bake': sum(log.plan[s].get('to_bake') or 0 for s in order if log.plan[s]['state'] == 'rebuild')}
    rows = []
    mid = sims[1]
    for s in order:
        status = 'passed' if s in done else ('running' if s in actives[1] else 'pending')
        took = []
        for sim in sims:
            begin = sim['start'].get(s, log.starts.get(s, (None,))[0])
            took.append(round(sim['end'][s] - begin, 1) if begin is not None and s in sim['end'] else None)
        row = {'stage': s, 'state': log.plan[s]['state'], 'to_bake': log.plan[s].get('to_bake'),
               'status': status, 'start_s': round(mid['start'].get(s, log.starts.get(s, (0.0,))[0]), 1),
               'end_s': round(mid['end'].get(s, 0.0), 1), 'low_s': took[0], 'mid_s': took[1], 'high_s': took[2],
               'basis': basis[s]}
        if s in log.ends:
            row['took_s'] = log.ends[s][1]
        if progress.get(s):
            row['progress'] = list(progress[s][-1][1:])
        rows.append(row)
    elapsed = None
    if now is not None and log.compile_started is not None and not log.ended():
        elapsed = max(now - log.compile_started, 0.0)
    doc = {'schema': SCHEMA, 'run': log.run, 'kind': kind, 'clock_s': round(clock, 1),
           'id': estimate_id(log.run, kind, clock, totals),
           'total': {'low_s': round(totals[0], 1), 'mid_s': round(totals[1], 1), 'high_s': round(totals[2], 1)},
           'stages_span': {'low_s': round(spans[0], 1), 'mid_s': round(spans[1], 1), 'high_s': round(spans[2], 1)},
           'overhead_s': round(model.overhead, 1),
           'overhead': dict(zip(('low_s', 'mid_s', 'high_s'), (round(x, 1) for x in model.overheads))),
           'budget': model.budget, 'plan': counts,
           'preflight': list(log.preflight) if log.preflight else None,
           'critical': critical(mid), 'stages': rows,
           'builder': {'plan_sum_s': log.plan_sum,
                       'eta_s': log.builder_eta[-1][2] if log.builder_eta and not first else None},
           'history': {'builds': len(history.get('builds') or []), 'samples': len(history.get('samples') or []),
                       'overhead_builds': model.overhead_n, 'before': history.get('before')}}
    if elapsed is not None:
        doc['elapsed_s'] = round(elapsed, 1)
        doc['left'] = {k: round(max(v - elapsed, 0.0), 1) for k, v in zip(('low_s', 'mid_s', 'high_s'), totals)}
    return doc


def real_total(log):
    if log.elapsed is not None:
        return log.elapsed
    if log.started is not None and log.finished is not None:
        return log.finished - log.started
    return None


def score(log, history):
    """The check of a finished build: its first estimate and the running one at 25, 50 and 75 % of its real stage
    time against its real wall."""
    actual = real_total(log)
    if actual is None:
        raise ValueError('the build has not ended (no Elapsed line in its log)')
    span = log.span()

    def judged(doc):
        t = doc['total']
        err = t['mid_s'] - actual
        return {'id': doc['id'], 'low_s': t['low_s'], 'mid_s': t['mid_s'], 'high_s': t['high_s'],
                'error_s': round(err, 1), 'error_pct': round(100.0 * err / actual, 1) if actual else None,
                'inside': t['low_s'] <= actual <= t['high_s']}
    first = estimate(log, history)
    out = {'schema': SCHEMA, 'run': log.run, 'id': first['id'], 'result': log.result, 'actual_s': actual,
           'stages_span_s': round(span, 1), 'first': judged(first), 'at': {}, 'plan': first['plan'],
           'builder': {'plan_sum_s': log.plan_sum}}
    for share in CHECKPOINTS:
        doc = estimate(log, history, clock=share * span)
        out['at'][str(int(share * 100))] = judged(doc)
    return out


# --------------------------------------------------------------------------
# Text


def lines(doc):
    t = doc['total']
    plan = doc['plan']
    out = ['Build estimate %s (%s) for %s: about %s (%s to %s): %d of %d stages rebuilt (%d units to bake), %d reused, '
           '%d reused only if the stages before them write the same files again; on %d workers'
           % (doc['id'], doc['kind'], doc['run'], fmt(t['mid_s']), fmt(t['low_s']), fmt(t['high_s']), plan['rebuilt'],
              plan['stages'], plan['to_bake'], plan['reused'], plan['at_risk'], doc['budget'])]
    if doc.get('left'):
        out.append('  %s in, about %s left (%s to %s)' % (fmt(doc['elapsed_s']), fmt(doc['left']['mid_s']),
                                                         fmt(doc['left']['low_s']), fmt(doc['left']['high_s'])))
    if doc['kind'] != 'first':
        out.append('  the stage clock at %s' % fmt(doc['clock_s']))
    out.append('  the lanes that decide it: %s' % ' -> '.join(doc['critical']))
    if doc['builder'].get('plan_sum_s'):
        out.append("  the builder's plan, stages added up: %s (not a wall: stages run side by side)"
                   % fmt(doc['builder']['plan_sum_s']))
    return out


def score_lines(doc):
    f = doc['first']
    out = ['Build estimate %s for %s: real %s; first estimate %s (%s to %s), off by %+.1f %%%s'
           % (doc['id'], doc['run'], fmt(doc['actual_s']), fmt(f['mid_s']), fmt(f['low_s']), fmt(f['high_s']),
              f['error_pct'], '' if f['inside'] else ', outside its spread')]
    for k in sorted(doc['at'], key=int):
        a = doc['at'][k]
        out.append('  at %s %% of the stage time: %s (%s to %s), off by %+.1f %%%s'
                   % (k, fmt(a['mid_s']), fmt(a['low_s']), fmt(a['high_s']), a['error_pct'],
                      '' if a['inside'] else ', outside its spread'))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    h = sub.add_parser('history', help='write the history file from run folders and the performance database')
    h.add_argument('--runs', action='append', default=[], type=Path, help='a folder of run folders (repeatable)')
    h.add_argument('--db', type=Path, help='the performance database (tools/perf_db.py)')
    h.add_argument('--before', help='only builds that began before this run (or epoch)')
    h.add_argument('--out', type=Path, required=True)
    for name in ('estimate', 'score'):
        e = sub.add_parser(name)
        e.add_argument('--log', type=Path, required=True, help='the build console log')
        e.add_argument('--history', type=Path, required=True)
        e.add_argument('--json', action='store_true')
        if name == 'estimate':
            e.add_argument('--first', action='store_true', help='the first estimate (the plan alone)')
            e.add_argument('--clock', type=float, help='the stage clock to estimate at (default: the end of the log)')
            e.add_argument('--now', type=float, help='the time now (epoch), for the time left')
    a = p.parse_args(argv)
    if a.cmd == 'history':
        if not a.runs and not a.db:
            p.error('history needs --runs or --db')
        doc = build_history(a.runs, a.db, a.before)
        a.out.write_text(json.dumps(doc, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        print('history: %d builds, %d stage samples (%d with units baked), dependencies of %d stages -> %s' % (
            len(doc['builds']), len(doc['samples']), sum(1 for s in doc['samples'] if s.get('to_bake')),
            len(doc['deps']), a.out))
        return 0
    log = read_log(a.log)
    if not log.has_plan():
        print('%s: no stage plan in the log' % a.log, file=sys.stderr)
        return 2
    history = load_history(a.history)
    if a.cmd == 'score':
        try:
            doc = score(log, history)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 2
        print(json.dumps(doc, indent=1, sort_keys=True) if a.json else '\n'.join(score_lines(doc)))
        return 0
    clock = None if a.first else (a.clock if a.clock is not None else log.clock)
    doc = estimate(log, history, clock=clock, now=a.now)
    print(json.dumps(doc, indent=1, sort_keys=True) if a.json else '\n'.join(lines(doc)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
