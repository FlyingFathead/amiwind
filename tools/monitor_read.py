#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only access to build run folders for the AmiWind Toolkit Monitor (tools/toolkit_serve.py --builds).

The Monitor shows a running or finished build (tools/build.py run folder): its build-progress.json, a summary of
build-state.json, the stage logs (byte ranges, so a page can follow a log as it grows) and the timeline of
build-profile.json. This module is the one reader: toolkit_serve.py uses it in its own process for a local folder,
or talks to it through a command (for example a read-only container that can see a build volume) with --serve.

Read-only by construction: it opens files for reading only, never runs anything, and every request names a run
and a file that must match a strict name pattern and resolve inside the configured root (no path separators, no
"..", no symlinks). Answers are capped in size.

  monitor_read.py --root builds=DIR --serve      answer JSON requests, one per line on stdin, one per line on stdout
  monitor_read.py --root builds=DIR runs         list the runs (one JSON document)

A request is a JSON object {"op": "runs"} | {"op": "files", "run": R} | {"op": "progress", "run": R} |
{"op": "state", "run": R} | {"op": "timeline", "run": R} | {"op": "failure", "run": R} | {"op": "log", "run": R,
"name": N, "offset": O, "max": M}; the answer is {"ok": true, ...} or {"ok": false, "error": "..."}.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,199}$')
LOG_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,120}\.log$')
# a stage's read/write trace (profile/reads/NN-stage.txt): '>path' written, '<path' read, '@file\tfunction' code entered
TRACE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,120}\.txt$')
STAGE_NAME = re.compile(r'^[0-9]{1,3}-[A-Za-z0-9][A-Za-z0-9_+-]{0,100}$')   # NN-stage, as logs/ and profile/ name them
MAX_TRACE = 128 * 1024 * 1024    # a trace larger than this is not parsed for sections
MAX_ANCHORS = 6000               # written files whose times anchor a trace (sampled evenly beyond this)
MAX_SECTIONS = 160
# Trace entries that are not work: loading a module, starting a pool worker, the profiler's own helpers. They never
# name a section (a frame-map step imports the actor check; that import is not the actor check running).
MAX_FILES = 400000             # files of a run folder scanned for their modification times
NOT_WORK = {'<module>', '_pool_worker_init', 'section', '_clock_ticks', '_profile_hook'}
MAX_READ = 256 * 1024          # bytes per log read
MAX_JSON = 8 * 1024 * 1024     # a JSON file larger than this is refused
MAX_RUNS = 60
STARTUP = '.startup'            # build.py's start-up progress (tools/build_stall.py), beside the run folders
STALL_FRESH_S = 3600            # runs list carries the stall block of progress files written this recently
TIMELINE_POINTS = 600
# the profile timeline's I/O series (tools/build_profile.py IO_SERIES), bytes per second, and a stage row's I/O fields
IO_KEYS = ('disk_read_bps', 'disk_write_bps', 'file_read_bps', 'file_write_bps', 'storage_read_bps', 'storage_write_bps')
STAGE_IO_FIELDS = ('read_bytes', 'write_bytes', 'rchar', 'wchar', 'io_source', 'io_peak', 'io_shared_with')


class Refused(ValueError):
    pass


# The live numbers of a run in the runs list (docs/BUILD_STATUS.md heartbeat.json): what it does now, its cores now
# against the cores it was given, the seconds since its last progress line, its time and when they were written
LIVE_FIELDS = ('status', 'phase', 'elapsed_seconds', 'cores_now', 'cores_planned', 'seconds_since_progress',
               'written_epoch')


def live_of(progress):
    """The live numbers of a build-progress.json (a run without a status folder: an earlier builder's)."""
    running = [row.get('name') for row in progress.get('stages') or () if isinstance(row, dict)
               and row.get('status') == 'running']
    return {'status': progress.get('status'), 'phase': progress.get('phase') or (', '.join(map(str, running)) or None),
            'elapsed_seconds': progress.get('elapsed_seconds'), 'cores_now': progress.get('cores_now'),
            'cores_planned': progress.get('budget'), 'seconds_since_progress': progress.get('seconds_since_progress'),
            'written_epoch': progress.get('updated_epoch'), 'stall': progress.get('stall')}


def check_name(value, pattern=NAME, what='name'):
    if not isinstance(value, str) or not pattern.match(value) or value in ('.', '..') or '..' in value:
        raise Refused('invalid %s' % what)
    return value


class Reader:
    """Reads one root folder of build runs (root/<run>/...)."""

    def __init__(self, root):
        self.root = Path(root).resolve()

    def _inside(self, *parts):
        p = self.root.joinpath(*parts)
        for q in [p] + list(p.parents):
            if q == self.root:
                break
            if q.is_symlink():
                raise Refused('symbolic links are not followed')
        real = p.resolve()
        if real != self.root and self.root not in real.parents:
            raise Refused('outside the root')
        return real

    def _run(self, run):
        d = self._inside(check_name(run, what='run'))
        if not d.is_dir():
            raise Refused('no such run')
        return d

    def _json(self, path):
        if not path.is_file():
            return None
        if path.stat().st_size > MAX_JSON:
            raise Refused('%s is too large' % path.name)
        with open(path, 'rb') as f:
            return json.loads(f.read().decode('utf-8'))

    def runs(self):
        out = []
        try:
            entries = list(os.scandir(self.root))
        except FileNotFoundError:
            return {'runs': []}
        for e in entries:
            if not e.is_dir(follow_symlinks=False) or not NAME.match(e.name):
                continue
            d = Path(e.path)
            marker = next((d / n for n in ('build-progress.json', 'build-state.json') if (d / n).is_file()), None)
            if marker is None:
                continue
            out.append({'run': e.name, 'mtime': marker.stat().st_mtime, 'progress': (d / 'build-progress.json').is_file()})
        # a build still in its start-up (tools/build_stall.py StartupWatch): build/.startup/<name>/build-progress.json
        names = {r['run'] for r in out}
        start = self.root / STARTUP
        if start.is_dir() and not start.is_symlink():
            for e in os.scandir(start):
                p = Path(e.path) / 'build-progress.json'
                if e.is_dir(follow_symlinks=False) and NAME.match(e.name) and e.name not in names and p.is_file():
                    out.append({'run': e.name, 'mtime': p.stat().st_mtime, 'progress': True, 'starting': True})
        out.sort(key=lambda r: -r['mtime'])
        out = out[:MAX_RUNS]
        # the builder's stall block and live numbers of the runs written in the last STALL_FRESH_S (the monitor's stall
        # banner; a stall catcher reads them all from this one list: BUILDER-STALL-METRICS-66)
        now = time.time()
        for r in out:
            if r['progress'] and now - r['mtime'] <= STALL_FRESH_S:
                beat = None
                try:
                    # the status folder first (docs/BUILD_STATUS.md: the same files any catcher reads)
                    for parts in ((r['run'], 'status', 'heartbeat.json'), (STARTUP, r['run'], 'status', 'heartbeat.json')):
                        if (self.root.joinpath(*parts)).is_file():
                            beat = self._json(self._inside(*parts)) or {}
                            break
                    if (beat is None or not beat.get('stall')) and self._progress_file(r['run']):
                        progress = self._json(self._progress_file(r['run'])) or {}
                        beat = dict(beat or {}, **{key: value for key, value in live_of(progress).items()
                                                   if (beat or {}).get(key) is None})
                except (Refused, ValueError, OSError):
                    beat = None
                if beat:
                    if beat.get('stall'):
                        r['stall'] = beat['stall']
                    live = {key: beat.get(key) for key in LIVE_FIELDS if beat.get(key) is not None}
                    if live:
                        r['live'] = live
        return {'runs': out}

    def _progress_file(self, run):
        """RUN's build-progress.json, else its start-up file (build/.startup/RUN/), else None."""
        check_name(run, what='run')
        d = self.root / run
        if d.is_dir() and (d / 'build-progress.json').is_file():
            return self._inside(run, 'build-progress.json')
        p = self.root / STARTUP / run / 'build-progress.json'
        if p.is_file():
            return self._inside(STARTUP, run, 'build-progress.json')
        return None

    def files(self, run):
        d = self._run(run) / 'logs'
        out = []
        if d.is_dir() and not d.is_symlink():
            for e in sorted(os.scandir(d), key=lambda e: e.name):
                if e.is_file(follow_symlinks=False) and LOG_NAME.match(e.name):
                    st = e.stat()
                    out.append({'name': e.name, 'size': st.st_size, 'mtime': st.st_mtime})
        traces = []
        t = self._run(run) / 'profile' / 'reads'
        if t.is_dir() and not t.is_symlink() and not t.parent.is_symlink():
            for e in sorted(os.scandir(t), key=lambda e: e.name):
                if e.is_file(follow_symlinks=False) and TRACE_NAME.match(e.name):
                    st = e.stat()
                    traces.append({'name': e.name, 'size': st.st_size, 'mtime': st.st_mtime})
        return {'run': run, 'logs': out, 'traces': traces}

    def progress(self, run):
        path = self._progress_file(run)
        if path is None:
            self._run(run)                      # 'no such run' as before
        return {'run': run, 'progress': self._json(path) if path else None}

    def state(self, run):
        """A summary of build-state.json (the full file holds every input hash): status and the steps."""
        s = self._json(self._run(run) / 'build-state.json')
        if s is None:
            return {'run': run, 'state': None}
        steps = []
        for st in s.get('steps') or []:
            if isinstance(st, dict):
                steps.append({k: st.get(k) for k in ('name', 'status', 'jobs', 'started_seconds', 'elapsed_seconds',
                                                     'returncode')})
                if st.get('log'):
                    steps[-1]['log'] = Path(str(st['log'])).name
        keep = ('schema', 'runtime_version', 'status', 'builder', 'chim_version', 'world_format', 'build_started_at',
                'worker_budget', 'jobs_requested')
        return {'run': run, 'state': dict({k: s.get(k) for k in keep}, steps=steps)}

    def timeline(self, run):
        """The Build Timeline data of a finished run (build-profile.json): stage spans and cores over time."""
        p = self._json(self._run(run) / 'build-profile.json')
        if p is None:
            return {'run': run, 'timeline': None}
        stages = [{k: s.get(k) for k in ('name', 'status', 'start', 'end', 'wall', 'jobs', 'cores_avg')}
                  for s in p.get('stages') or [] if isinstance(s, dict)]
        # a stage's own I/O totals (its wrapper's task I/O accounting) and its tree's highest rates, for the page's
        # stage detail (TOOLKIT-DISK-IO-MONITOR-76); only the keys the stage has
        for row, s in zip(stages, [s for s in p.get('stages') or [] if isinstance(s, dict)]):
            for key in STAGE_IO_FIELDS:
                if s.get(key) is not None:
                    row[key] = s[key]
        t = p.get('timeline') or {}
        times, cores = t.get('t') or [], t.get('cgroup_cores') or t.get('cores') or []
        step = max(1, len(times) // TIMELINE_POINTS)
        series = [[times[i], cores[i]] for i in range(0, min(len(times), len(cores)), step)]
        # the memory curve beside the cores (TOOLKIT-MONITOR-NO-MEMORY-55): GiB in use per sample, its ceiling and peak
        used = t.get('memory_bytes') or []
        gib = float(1 << 30)
        memory = [[times[i], round(used[i] / gib, 2)] for i in range(0, min(len(times), len(used)), step)
                  if isinstance(used[i], (int, float))]
        known = [(v, times[i]) for i, v in enumerate(used[:len(times)]) if isinstance(v, (int, float))]
        peak = max(known) if known else None
        limit = t.get('memory_limit_bytes')
        return {'run': run, 'timeline': {'status': p.get('status'), 'wall_seconds': p.get('wall_seconds'),
                                         'budget': p.get('budget'), 'host_cpus': p.get('host_cpus'),
                                         'stages': stages, 'cores': series, 'memory': memory,
                                         'memory_limit_gib': round(limit / gib, 2) if limit else None,
                                         'memory_peak': [peak[1], round(peak[0] / gib, 2)] if peak else None,
                                         'io': io_timeline(t, step)}}

    def failure(self, run):
        """The failure details of a failed run (BUILD-FAILURE-NO-DETAILS-66): its failure.json and FAILURE.md as the
        builder wrote them (tools/build_failure.py), or, for a failed run without them (an earlier builder), the
        same details derived from its build-state.json and the failed stage's log, read only and kept for the run's
        state file as it is. 'failure' is None for a run that did not fail."""
        d = self._run(run)
        record = self._json(self._inside(run, 'failure.json'))
        page = self._inside(run, 'FAILURE.md')
        text = None
        if page.is_file():
            if page.stat().st_size > MAX_JSON:
                raise Refused('FAILURE.md is too large')
            text = page.read_bytes().decode('utf-8', 'replace')
        if isinstance(record, dict) and text is not None:
            return {'run': run, 'failure': record, 'text': text, 'source': 'build'}
        module = failure_module()
        if module is None:
            return {'run': run, 'failure': record if isinstance(record, dict) else None, 'text': text,
                    'source': 'build' if text is not None else None}
        state = self._inside(run, 'build-state.json')
        stat = state.stat() if state.is_file() else None
        if stat is None:
            return {'run': run, 'failure': None, 'text': None, 'source': None}
        if stat.st_size > MAX_JSON:
            raise Refused('build-state.json is too large')
        key = (run, stat.st_size, stat.st_mtime_ns)
        cache = self.__dict__.setdefault('_failures', {})
        if key not in cache:
            if len(cache) > 20:
                cache.clear()
            cache[key] = module.derive(d, path=lambda *parts: self._inside(run, *parts))
        record, text = cache[key]
        return {'run': run, 'failure': record, 'text': text, 'source': 'derived' if record else None}

    def log(self, run, name, offset=-1, max_bytes=MAX_READ, trace=False):
        """Bytes [offset, offset + max) of logs/NAME (or, with TRACE, of the stage's read/write trace
        profile/reads/NAME); offset < 0 reads the last max bytes. The text is decoded as UTF-8 with replacement;
        'next' is the offset to ask for next time."""
        if trace:
            f = self._inside(check_name(run, what='run'), 'profile', 'reads', check_name(name, TRACE_NAME, 'trace name'))
        else:
            f = self._inside(check_name(run, what='run'), 'logs', check_name(name, LOG_NAME, 'log name'))
        if not f.is_file():
            raise Refused('no such log')
        max_bytes = max(1, min(int(max_bytes), MAX_READ))
        size = f.stat().st_size
        offset = int(offset)
        start = max(0, size - max_bytes) if offset < 0 else min(offset, size)
        with open(f, 'rb') as fh:
            fh.seek(start)
            data = fh.read(max_bytes)
        return {'run': run, 'name': name, 'size': size, 'offset': start, 'next': start + len(data),
                'text': data.decode('utf-8', 'replace')}

    def _stage_window(self, d, name, profile):
        """(start, end) of stage NAME in seconds from the build's start: build-profile.json, else build-state.json."""
        for st in (profile or {}).get('stages') or []:
            if isinstance(st, dict) and st.get('name') == name and isinstance(st.get('start'), (int, float)):
                return float(st['start']), float(st.get('end') or st['start'])
        state = self._json(d / 'build-state.json') or {}
        for st in state.get('steps') or []:
            if isinstance(st, dict) and st.get('name') == name and isinstance(st.get('started_seconds'), (int, float)):
                start = float(st['started_seconds'])
                return start, start + float(st['elapsed_seconds']) if isinstance(st.get('elapsed_seconds'), (int, float)) else None
        return None, None

    def _build_epoch(self, d, profile):
        """The build's start as a Unix time (build-progress.json, else build-profile.json, else build-state.json)."""
        from datetime import datetime
        progress = self._json(d / 'build-progress.json') or {}
        state = None
        for text in (progress.get('started_at'), (profile or {}).get('started_at')):
            if isinstance(text, str):
                try:
                    return datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp()
                except ValueError:
                    pass
        state = self._json(d / 'build-state.json') or {}
        text = state.get('build_started_at')
        try:
            return datetime.fromisoformat(str(text).replace('Z', '+00:00')).timestamp()
        except ValueError:
            return None

    def sections(self, run, stage):
        """The sections of one stage (NN-stage) on the build's time axis: from the profiler's section timer
        (build-profile.json, source "profile"), or else derived from the stage's read/write trace (source "trace"):
        consecutive code entries of one tool make a section, timed by the modification times of the files the
        stage wrote between them (each written file is a time anchor; entries between two anchors are spread
        evenly). Cores per section come from the profile's per-stage core samples when the run has them."""
        check_name(stage, STAGE_NAME, 'stage')
        d = self._run(run)
        name = stage.split('-', 1)[1]
        profile = self._json(d / 'build-profile.json') if (d / 'build-profile.json').is_file() else None
        start, end = self._stage_window(d, name, profile)
        cores = None
        tl = (profile or {}).get('timeline') or {}
        if isinstance(tl.get('stages'), dict) and isinstance(tl['stages'].get(name), list):
            cores = [(float(t), float(c)) for t, c in tl['stages'][name] if isinstance(t, (int, float)) and isinstance(c, (int, float))]

        self._cores_now = cores

        def mean_cores(a, b):
            if not cores or b is None or b <= a:
                return None
            vals = [c for t, c in cores if a <= t <= b]
            return round(sum(vals) / len(vals), 2) if vals else None
        for st in (profile or {}).get('stages') or []:
            if isinstance(st, dict) and st.get('name') == name and st.get('sections'):
                rows = [x for x in st['sections'] if isinstance(x, dict) and isinstance(x.get('start'), (int, float))]
                out = []
                for x in sorted(rows, key=lambda x: (x['start'], x.get('min_depth') or 0))[:MAX_SECTIONS]:
                    a = float(x['start'])
                    b = a + float(x.get('wall') or 0)
                    out.append({'name': str(x.get('name'))[:80], 'start': round(a, 3), 'end': round(b, 3),
                                'cores': x.get('cores_avg') if x.get('cores_avg') is not None else mean_cores(a, b),
                                'calls': x.get('calls'), 'items': x.get('items'), 'depth': x.get('min_depth') or 0})
                out = mark_low_runs(out)
                # the profiler times only the sections a tool declares; the trace shows what ran in between
                derived = self._trace_sections(d, stage, start, end, mean_cores)
                return {'run': run, 'stage': stage, 'source': 'profile', 'start': start, 'end': end, 'sections': out,
                        'trace': derived.get('sections', []), 'note': derived.get('note')}
        return dict(self._trace_sections(d, stage, start, end, mean_cores), run=run, stage=stage)

    def _file_times(self, d, epoch):
        """Every regular file of a run folder with its modification time in seconds from the build start, sorted:
        what a stage wrote, seen from the files themselves (some writers are not traced, e.g. child processes)."""
        cache = self.__dict__.setdefault('_times_cache', {})
        stamp = (d / 'build-progress.json').stat().st_mtime if (d / 'build-progress.json').is_file() else 0
        key = (str(d), int(stamp // 60))
        if key in cache:
            return cache[key]
        out = []
        for base, dirs, files in os.walk(d):
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(base, x))]
            for name in files:
                f = os.path.join(base, name)
                try:
                    st = os.lstat(f)
                except OSError:
                    continue
                if not os.path.islink(f):
                    out.append((st.st_mtime - epoch, os.path.relpath(f, d).replace(os.sep, '/')))
            if len(out) > MAX_FILES:
                break
        out.sort()
        if len(cache) > 4:
            cache.clear()
        cache[key] = out
        return out

    def _trace_sections(self, d, stage, start, end, mean_cores):
        empty = {'source': 'trace', 'start': start, 'end': end, 'sections': []}
        f = self._inside(d.name, 'profile', 'reads', stage + '.txt')
        if not f.is_file() or start is None:
            return dict(empty, note='no trace or no stage start')
        st = f.stat()
        key = (str(f), st.st_size, st.st_mtime, start, end)
        cache = self.__dict__.setdefault('_section_cache', {})
        if key in cache:
            return cache[key]
        if st.st_size > MAX_TRACE:
            return dict(empty, note='trace too large to parse')
        epoch = self._build_epoch(d, None)
        if epoch is None:
            return dict(empty, note='no build start time')
        entries, writes = [], []
        with open(f, 'rb') as fh:
            for i, raw in enumerate(fh):
                line = raw.decode('utf-8', 'replace').rstrip('\n')
                if line.startswith('@'):
                    tool, _, func = line[1:].partition('\t')
                    entries.append((i, tool, func))
                elif line.startswith('>'):
                    writes.append((i, line[1:]))
        lines = i + 1 if entries or writes else 0
        all_writes = writes
        if len(writes) > MAX_ANCHORS:
            step = len(writes) / MAX_ANCHORS
            writes = [writes[int(k * step)] for k in range(MAX_ANCHORS)]
        stop = end if end is not None else (st.st_mtime - epoch)
        anchors = [(0, start)]
        wrote = []
        for i, path in writes:
            q = Path(path)
            target = q if q.is_absolute() else d / q
            try:
                if target.is_symlink():
                    continue
                real = target.resolve()
                if real != self.root and self.root not in real.parents:
                    continue
                t = target.stat().st_mtime - epoch
            except OSError:
                continue
            if start - 5 <= t <= stop + 5 and t >= anchors[-1][1]:
                anchors.append((i, t))
                wrote.append((t, path))
        anchors.append((max(lines, anchors[-1][0] + 1), stop))
        import bisect
        idx = [a[0] for a in anchors]

        def when(i):
            k = max(0, min(len(anchors) - 2, bisect.bisect_right(idx, i) - 1))
            (i0, t0), (i1, t1) = anchors[k], anchors[k + 1]
            return t0 if i1 <= i0 else t0 + (t1 - t0) * (min(max(i, i0), i1) - i0) / (i1 - i0)
        groups = []
        for i, tool, func in entries:
            if func in NOT_WORK:
                continue
            key = tool.rsplit('/', 1)[-1] + ' · ' + func
            if groups and groups[-1]['tool'] == tool:
                g = groups[-1]
                g['funcs'][key] = g['funcs'].get(key, 0) + 1
                g['n'] += 1
            else:
                groups.append({'tool': tool, 'first': i, 'funcs': {key: 1}, 'n': 1})
        rows = []
        for k, g in enumerate(groups):
            a = when(g['first'])
            b = when(groups[k + 1]['first']) if k + 1 < len(groups) else stop
            rows.append({'tool': g['tool'], 'funcs': g['funcs'], 'n': g['n'], 'start': a, 'end': max(a, b),
                         'i0': g['first'], 'i1': groups[k + 1]['first'] if k + 1 < len(groups) else lines})
        # merge short pieces into their neighbour so the stage reads at a glance
        floor = max(5.0, (stop - start) / 1500.0)
        merged = []
        for r in rows:
            if merged and (r['end'] - r['start'] < floor or merged[-1]['tool'] == r['tool']):
                m = merged[-1]
                m['end'] = r['end']
                m['i1'] = r['i1']
                m['n'] += r['n']
                for fn, c in r['funcs'].items():
                    m['funcs'][fn] = m['funcs'].get(fn, 0) + c
                if m['tool'] != r['tool']:
                    m.setdefault('also', set()).add(r['tool'])
            else:
                merged.append(dict(r, funcs=dict(r['funcs'])))
        while len(merged) > MAX_SECTIONS:
            k = min(range(len(merged) - 1), key=lambda j: merged[j]['end'] - merged[j]['start'] + merged[j + 1]['end'] - merged[j + 1]['start'])
            a, b = merged[k], merged.pop(k + 1)
            a['end'] = b['end']
            a['i1'] = b['i1']
            a['n'] += b['n']
            a.setdefault('also', set()).add(b['tool'])
        import bisect as _b
        widx = [i for i, _ in all_writes]
        times = self._file_times(d, epoch)
        tidx = [t for t, _ in times]
        out = []
        for m in merged:
            # name a section first by what it WROTE (file name pattern and count), then by the code it entered most
            lo, hi = _b.bisect_left(widx, m['i0']), _b.bisect_left(widx, m['i1'])
            made = [Path(p).name for _, p in all_writes[lo:hi]]
            patterns = {}
            for name in made:
                pat = re.sub(r'[0-9]+', '*', name)
                patterns[pat] = patterns.get(pat, 0) + 1
            top = sorted(patterns.items(), key=lambda kv: -kv[1])[:2]
            by_time = {}
            if not top:
                # nothing written by traced code: the files whose modification times fall in the section
                for _, rel in times[_b.bisect_left(tidx, m['start']):_b.bisect_right(tidx, m['end'])]:
                    if rel.startswith(('profile/', 'logs/')) or rel in ('build-progress.json', 'build-state.json', 'build-profile.json'):
                        continue
                    pat = re.sub(r'[0-9]+', '*', rel.rsplit('/', 1)[-1])
                    by_time[pat] = by_time.get(pat, 0) + 1
                top = sorted(by_time.items(), key=lambda kv: -kv[1])[:2]
            ranked = sorted(m['funcs'].items(), key=lambda kv: -kv[1])
            code = ranked[0][0] if ranked else ''
            label = ' + '.join('%s x%d' % kv for kv in top) + (' (file times)' if by_time else '') if top else code
            if top and code:
                label += ' · ' + code
            out.append({'name': label[:90] or m['tool'].rsplit('/', 1)[-1], 'start': round(m['start'], 1),
                        'end': round(m['end'], 1), 'cores': mean_cores(m['start'], m['end']), 'entries': m['n'],
                        'code': [k for k, _ in ranked[:6]], 'files_written': len(made), 'last_written': made[-3:],
                        'writes': ['%s x%d' % kv for kv in sorted(patterns.items(), key=lambda kv: -kv[1])[:5]]})
        out = split_by_cores(out, self.__dict__.get('_cores_now'))
        result = {'source': 'trace', 'start': start, 'end': end, 'sections': out,
                  'note': 'derived from trace (approximate): %d code entries, named by the files written, timed by %d of them'
                          % (len(entries), len(anchors) - 2)}
        if len(cache) > 50:
            cache.clear()
        cache[key] = result
        return result

    def answer(self, request):
        """One request (a dict) to one answer (a dict); never raises."""
        try:
            if not isinstance(request, dict):
                raise Refused('a request is a JSON object')
            op = request.get('op')
            if op == 'runs':
                out = self.runs()
            elif op in ('files', 'progress', 'state', 'timeline', 'failure'):
                out = getattr(self, op)(request.get('run'))
            elif op == 'sections':
                out = self.sections(request.get('run'), request.get('stage'))
            elif op in ('log', 'trace'):
                out = self.log(request.get('run'), request.get('name'), request.get('offset', -1),
                               request.get('max', MAX_READ), trace=op == 'trace')
            else:
                raise Refused('unknown request')
            return dict(out, ok=True)
        except (Refused, ValueError, TypeError, OSError) as e:
            return {'ok': False, 'error': str(e) if isinstance(e, Refused) else type(e).__name__}


def io_buckets(times, values, step):
    """[[t, bytes/s], ...] of one I/O rate series (bytes per second per sample, aligned with TIMES) in buckets of STEP
    samples: each value is the bucket's time-weighted mean (a sample's rate covers the time since the sample before),
    so the bytes under the curve are kept when a run has more samples than the page draws (a picked sample would drop
    a short burst or make it last a whole bucket); t is the bucket's last sample. None where no sample of the bucket
    has a value (the first sample, a counter not read)."""
    out, n = [], min(len(times), len(values))
    for first in range(0, n, step):
        last = min(n, first + step)
        weighted = covered = 0.0
        for i in range(first, last):
            value = values[i]
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                continue
            gap = times[i] - times[i - 1] if i > 0 else (times[1] - times[0] if n > 1 else 1.0)
            gap = max(float(gap), 1e-6)
            weighted += value * gap
            covered += gap
        out.append([times[last - 1], round(weighted / covered) if covered else None])
    return out


def io_timeline(t, step):
    """The I/O strips of a finished run's timeline (TOOLKIT-DISK-IO-MONITOR-76): {key: [[t, bytes/s], ...]} for each of
    IO_KEYS the profile has, with 'disk_source' (cgroup: block devices of the container; processes: the build's own
    processes, no container counters) and 'io_source'. None for a profile written before the sampler read I/O."""
    times = t.get('t') or []
    found = {key: t[key] for key in IO_KEYS if isinstance(t.get(key), list)}
    if not times or not found:
        return None
    out = {key: io_buckets(times, values, step) for key, values in found.items()}
    out.update(disk_source=t.get('disk_source'), io_source=t.get('io_source'))
    return out


def failure_module():
    """tools/build_failure.py, the code the builder writes the failure details with: imported as usual, or loaded by
    its path beside this file (the reader container runs this file isolated, -I, with that one file beside it); None
    without it (the reader then serves only the failure files a build wrote)."""
    try:
        import build_failure
        return build_failure
    except ImportError:
        pass
    path = Path(__file__).resolve().with_name('build_failure.py')
    if not path.is_file():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location('build_failure', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules['build_failure'] = module
    return module


LOW_CORES, LOW_SECONDS = 4.0, 60.0


def split_by_cores(sections, cores, low=LOW_CORES, least=LOW_SECONDS):
    """Split derived sections where the stage's core use changes regime: a stretch of at least LEAST seconds under LOW
    cores becomes its own section ("low-core stretch"), so the timeline shows where a stage left the machine idle even
    when its trace is too sparse to time the code that ran. CORES: [(t, cores)] per-stage samples, or None."""
    if not cores:
        return sections
    out = []
    for sec in sections:
        pts = [(t, c) for t, c in cores if sec['start'] <= t <= sec['end']]
        runs, cur = [], None
        for t, c in pts:
            kind = c < low
            if cur and cur[0] == kind:
                cur[2] = t
                cur[3].append(c)
            else:
                cur = [kind, t, t, [c]]
                runs.append(cur)
        lows = [r for r in runs if r[0] and r[2] - r[1] >= least]
        if not lows:
            out.append(sec)
            continue
        at = sec['start']
        for kind, a, b, cs in lows:
            if a - at > 1:
                out.append(dict(sec, start=round(at, 1), end=round(a, 1), cores=None))
            out.append(dict(sec, name=(sec['name'] + ' (low-core stretch)')[:80], start=round(a, 1), end=round(b, 1),
                            cores=round(sum(cs) / len(cs), 2)))
            at = b
        if sec['end'] - at > 1:
            out.append(dict(sec, start=round(at, 1), end=sec['end'], cores=None))
    # pieces without their own mean get one from the samples
    for sec in out:
        if sec.get('cores') is None:
            vals = [c for t, c in cores if sec['start'] <= t <= sec['end']]
            sec['cores'] = round(sum(vals) / len(vals), 2) if vals else None
    return mark_low_runs(out, low, least)


def mark_low_runs(sections, low=LOW_CORES, least=LOW_SECONDS):
    """Mark 'low_run' on every section of a run of consecutive sections each under LOW cores that together last at
    least LEAST seconds: several short single-core steps in a row are one idle stretch of the machine."""
    k = 0
    while k < len(sections):
        j = k
        while j < len(sections) and sections[j].get('cores') is not None and sections[j]['cores'] < low:
            j += 1
        if j > k and sections[j - 1]['end'] - sections[k]['start'] >= least:
            for sec in sections[k:j]:
                sec['low_run'] = round(sections[j - 1]['end'] - sections[k]['start'], 1)
        k = max(j, k + 1)
    return sections


CONSOLE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,200}\.console\.log$')


def tail_file(root, name, offset=-1, max_bytes=MAX_READ, pattern=CONSOLE_NAME):
    """A byte range of ROOT/NAME (a flat folder of logs, such as the master builder's console logs), with the same
    rules as Reader.log: a strict name, inside the root, no symlinks, capped."""
    root = Path(root).resolve()
    check_name(name, pattern, 'log name')
    f = root / name
    if f.is_symlink() or f.resolve().parent != root or not f.is_file():
        raise Refused('no such log')
    max_bytes = max(1, min(int(max_bytes), MAX_READ))
    size = f.stat().st_size
    offset = int(offset)
    start = max(0, size - max_bytes) if offset < 0 else min(offset, size)
    with open(f, 'rb') as fh:
        fh.seek(start)
        data = fh.read(max_bytes)
    return {'name': name, 'size': size, 'offset': start, 'next': start + len(data), 'text': data.decode('utf-8', 'replace')}


# The progress gallery (amiwind-toolkit/gallery.html; tools/toolkit_serve.py --gallery INDEX --gallery-media DIR): stills
# and clips of the game with what they show, read from a gallery index of your own (docs/GALLERY.md; the format's schema is
# config/schemas/amiwind-gallery-1.json; tools/gallery_index.py writes it). Read only, as the rest of this module: media are
# named by a path relative to the media folder, every part a plain name, resolved inside it, no symbolic links followed;
# the index and the text links are capped in size.
GALLERY_FORMAT = 'amiwind-gallery'
GALLERY_SCHEMA = 1
MEDIA_KINDS = {'.png': 'still', '.jpg': 'still', '.jpeg': 'still', '.webp': 'still', '.gif': 'still',
               '.mp4': 'clip', '.webm': 'clip', '.mkv': 'clip', '.avi': 'clip'}
MEDIA_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
               '.gif': 'image/gif', '.mp4': 'video/mp4', '.webm': 'video/webm', '.mkv': 'video/x-matroska',
               '.avi': 'video/x-msvideo'}
# a link to a receipt or a log beside the media (a session report, its steps log) is shown as text in the browser
TEXT_SUFFIXES = ('.json', '.txt', '.log', '.md', '.csv', '.sh', '.cfg', '.fs-uae')
# one part of a media path: letters (any script), digits, spaces and . _ + = , @ ( ) [ ] ' ~ & - ; never '.' or '..'
GALLERY_PART = re.compile(r"^\w[\w .+=,@()\[\]'~&-]{0,200}$")
THUMB_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.jpg$')
POSTER_NAME = re.compile(r'^p-[0-9a-f]{20}\.jpg$')
POSTER_RELIST_S = 10.0              # the thumbnail folder is listed again at most this often (sooner when its time changed)
GALLERY_SKIP = ('home',)           # an emulator session's own home folder (its caches and settings), never its media
MAX_GALLERY_INDEX = 256 * 1024 * 1024
MAX_GALLERY_ROWS = 200000
MAX_TEXT_LINK = 16 * 1024 * 1024
MAX_UNINDEXED = 400
UNINDEXED_DAYS = 3.0
GALLERY_TEXT = 4000                 # characters kept of one text field
WHERE_KEYS = ('map', 'map_file', 'scene', 'space', 'master', 'cell', 'region', 'global', 'local', 'facing', 'tilt',
              'clicked', 'screen', 'none', 'from')
WHEN_KEYS = ('stamp', 'epoch', 'added', 'version', 'version_from', 'build', 'commit', 'commit_from', 'media_epoch')


# a media path may start with @NAME/, naming one of the extra media folders (--gallery-media NAME=DIR) instead of the main one
ROOT_PART = re.compile(r'^@[A-Za-z0-9_-]{1,40}$')


def gallery_parts(value, what='media path'):
    """The parts of a path relative to a media folder ('/' separated plain names, the first may be @NAME); Refused
    otherwise."""
    if not isinstance(value, str) or not value or len(value) > 1000 or value.startswith('/') or '\\' in value:
        raise Refused('invalid %s' % what)
    parts = value.split('/')
    if ROOT_PART.match(parts[0]):
        if len(parts) < 2:
            raise Refused('invalid %s' % what)
        rest = parts[1:]
    else:
        rest = parts
    if any(p in ('.', '..') or not GALLERY_PART.match(p) for p in rest):
        raise Refused('invalid %s' % what)
    return parts


POSTERS_FAILED = 'posters-failed.json'     # in the thumbs folder: {poster name: {"media", "kind"}} no poster could be made of


def poster_name(rel, size, mtime):
    """The cached preview picture of a still or a clip (a small JPEG in the index's thumbs folder): its name comes from the
    media path, the file's size and its whole-second time, so a changed file gets a new one and the browser may keep a
    picture for good (the name is in the address). tools/gallery_index.py posters makes them under the same names."""
    key = '%s\n%d\n%d' % (rel, int(size), int(mtime))
    return 'p-%s.jpg' % hashlib.sha1(key.encode('utf-8')).hexdigest()[:20]


def media_roots(values):
    """(the main media folder or None, {name: folder}) from DIR and NAME=DIR values (--gallery-media, --media-root): the
    one value without a name is the main folder; a name is letters, digits, _ and -."""
    main, named = None, {}
    for value in values or []:
        value = str(value)
        name, sep, path = value.partition('=')
        if sep and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', name):
            if name in named:
                raise Refused('the media folder name %s is given twice' % name)
            named[name] = path
        elif main is None:
            main = value
        else:
            raise Refused('one main media folder; name the others NAME=DIR')
    return main, named


def _text(value, cap=GALLERY_TEXT):
    return value[:cap] if isinstance(value, str) else None


def _ids(value):
    if isinstance(value, str):
        value = [value]
    return [v[:80] for v in value if isinstance(v, str) and v.strip()][:40] if isinstance(value, list) else []


SLIM_KEYS = ('n', 'id', 'kind', 'media', 'run', 'macro', 'result', 'indexed_by', 'first_indexed_by', 'was_unindexed',
             'incomplete', 'local_path', 'thumb', 'poster', 'poster_failed', 'error', 'description_composed')
SLIM_TEXT = 400                     # characters of the description (and the who) in the page's list; the row's details have all


def slim_row(row):
    """What the Gallery table shows and filters by, of one full row: the id, time, kind, version, commit, a short
    description, the who, the item and bug ids, how it was indexed, its poster; the place, the links, the what and the
    rest come with the row's details (/gallery/entry/<id>.json). A gallery of tens of thousands of entries is then a
    list of a few megabytes, not tens."""
    out = {k: row[k] for k in SLIM_KEYS if row.get(k) not in (None, '', [], False)}
    for key in ('description', 'who'):
        text = row.get(key)
        if isinstance(text, str) and text:
            out[key] = text if len(text) <= SLIM_TEXT else text[:SLIM_TEXT - 3].rstrip() + '...'
            if len(text) > SLIM_TEXT:
                out[key + '_cut'] = True
    when = row.get('when') or {}
    out['when'] = {k: when[k] for k in ('epoch', 'version', 'version_from', 'commit') if k in when}
    why = row.get('why') or {}
    ids = {k: why[k] for k in ('todo', 'register') if why.get(k)}
    if ids:
        out['why'] = ids
    by = (row.get('provenance') or {}).get('by')
    if by:
        out['provenance'] = {'by': by}
    filled = row.get('auto_filled') or {}
    if filled:
        sources = filled.get('sources') or {}
        kinds = sorted({str(v).split(':')[0].strip() for v in sources.values() if str(v).split(':')[0].strip()})
        out['auto_filled'] = {'at': filled.get('at'), 'kinds': kinds,
                              'sources': {'who': sources['who']} if sources.get('who') else {}}
    return out


class MediaScan:
    """Every still and clip under a folder: [(relative path, bytes, modification time)]. A folder is listed again only
    when its own modification time changed since the last call (a file added or removed changes its folder's time), so
    a second scan of a large tree costs one stat per folder. A file written in place (a clip still being recorded grows,
    a picture saved again) leaves its folder's time as it was, so a file changed in the last FRESH_S seconds is looked at
    again on every scan: its size and time (and so its poster name) follow it until it has been still for that long.
    Hidden folders and emulator home folders are skipped."""

    FRESH_S = 3600.0

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.folders = {}

    def _restat(self, path, media, now):
        out = []
        for name, size, mtime in media:
            if mtime >= now - self.FRESH_S:
                try:
                    s = os.stat(path / name)
                except OSError:
                    continue
                size, mtime = s.st_size, s.st_mtime
            out.append((name, size, mtime))
        return out

    def files(self, now=None):
        now = time.time() if now is None else now
        out, seen, stack = [], set(), ['']
        while stack:
            rel = stack.pop()
            path = self.root.joinpath(*rel.split('/')) if rel else self.root
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if os.path.islink(path):
                continue
            known = self.folders.get(rel)
            if known is None or known[0] != st.st_mtime_ns:
                subs, media = [], []
                try:
                    entries = list(os.scandir(path))
                except OSError:
                    continue
                for e in entries:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not e.name.startswith('.') and e.name not in GALLERY_SKIP:
                                subs.append(e.name)
                        elif e.is_file(follow_symlinks=False) and os.path.splitext(e.name)[1].lower() in MEDIA_KINDS:
                            s = e.stat(follow_symlinks=False)
                            media.append((e.name, s.st_size, s.st_mtime))
                    except OSError:
                        continue
                known = (st.st_mtime_ns, subs, media)
                self.folders[rel] = known
            elif any(m >= now - self.FRESH_S for _n, _s, m in known[2]):
                known = (known[0], known[1], self._restat(path, known[2], now))
                self.folders[rel] = known
            seen.add(rel)
            prefix = rel + '/' if rel else ''
            out.extend((prefix + name, size, mtime) for name, size, mtime in known[2])
            stack.extend(prefix + sub for sub in known[1])
        for gone in set(self.folders) - seen:
            del self.folders[gone]
        return out


class Gallery:
    """The progress gallery's reader: an index file (aw-gallery-index-1) and the media folder its entries name."""

    def __init__(self, index, media_root=None, roots=None):
        self.index = Path(index).resolve()
        self.folder = self.index.parent
        self.media = Path(media_root).resolve() if media_root else None
        self.roots = {name: Path(path).resolve() for name, path in (roots or {}).items()}   # the extra folders, by name
        self._cache = (None, None)
        self._load_lock = threading.Lock()
        # (the thumbs folder's time, when listed, the poster names, the names no poster could be made of)
        self._posters = (None, 0.0, frozenset(), frozenset())
        self._thumbs = frozenset()                      # every thumbnail name in the folder (posters and older thumbnails)

    def posters(self, now=None):
        """The poster names in the thumbs folder (tools/gallery_index.py posters writes them), listed again when the
        folder's time changed or POSTER_RELIST_S passed."""
        now = time.time() if now is None else now
        folder = self.folder / 'thumbs'
        try:
            mtime = folder.stat().st_mtime_ns
        except OSError:
            return frozenset()
        seen, at, names, failed = self._posters
        # at most once every POSTER_RELIST_S: while the poster maker writes a file a second, the page's list (whose cache
        # key carries the posters' stamp) is made again at most that often
        if seen is not None and (seen == mtime or now - at < POSTER_RELIST_S) and now >= at:
            return names
        try:
            every = frozenset(e.name for e in os.scandir(folder) if THUMB_NAME.match(e.name))
        except OSError:
            every = frozenset()
        self._thumbs = every
        names = frozenset(n for n in every if POSTER_NAME.match(n))
        try:
            data = json.loads((folder / POSTERS_FAILED).read_text(encoding='utf-8'))
            failed = frozenset(k for k in data if POSTER_NAME.match(k)) if isinstance(data, dict) else frozenset()
        except (OSError, ValueError):
            failed = frozenset()
        self._posters = (mtime, now, names, failed - names)
        return names

    def failed_posters(self):
        """The poster names the maker could not make (the file cannot be read: an unfinished recording, a broken picture)."""
        self.posters()
        return self._posters[3]

    def poster_stamp(self):
        """What a page compares to see new posters: how many there are and the folder's time."""
        names = self.posters()
        return '%d-%x' % (len(names), self._posters[0] or 0)

    def stamp(self):
        """The index file's version (size and write time), or None without one: what a page compares to reload."""
        try:
            st = self.index.stat()
        except OSError:
            return None
        return '%x-%x' % (st.st_size, st.st_mtime_ns)

    def _inside(self, root, parts):
        p = root.joinpath(*parts)
        for q in [p] + list(p.parents):
            if q == root:
                break
            if q.is_symlink():
                raise Refused('symbolic links are not followed')
        real = p.resolve()
        if root not in real.parents:
            raise Refused('outside the media folder')
        return real

    def media_file(self, rel, text=False):
        """The file a media (or, with TEXT, a text link) path names, inside the media folder; Refused otherwise."""
        parts = gallery_parts(rel)
        root = self.media
        if ROOT_PART.match(parts[0]):
            root = self.roots.get(parts[0][1:])
            if root is None:
                raise Refused('no media folder named %s' % parts[0][1:])
            parts = parts[1:]
        if root is None:
            raise Refused('no media folder')
        suffix = os.path.splitext(parts[-1])[1].lower()
        if not (suffix in MEDIA_KINDS or (text and suffix in TEXT_SUFFIXES)):
            raise Refused('not a still, a clip or a text file')
        f = self._inside(root, parts)
        if not f.is_file():
            raise Refused('no such file')
        return f

    def local_path(self, rel):
        """The file REL names as the machine the server runs on names it: the media folder the server was given joined
        with the path, in that system's own form (on Windows a drive letter and backslashes), without reading the disk.
        The Gallery's Copy path puts it on the clipboard for an upload dialog. None for a path outside every folder."""
        try:
            parts = gallery_parts(rel)
        except Refused:
            return None
        root = self.media
        if ROOT_PART.match(parts[0]):
            root, parts = self.roots.get(parts[0][1:]), parts[1:]
        return str(root.joinpath(*parts)) if root is not None and parts else None

    def thumb_file(self, name):
        check_name(name, THUMB_NAME, 'thumbnail name')
        f = self._inside(self.folder, ['thumbs', name])
        if not f.is_file():
            raise Refused('no such thumbnail')
        return f

    def _media_ok(self, rel):
        """(None, the file's [size, whole-second time]) for a servable media path, (the problem, None) otherwise."""
        try:
            st = self.media_file(rel).stat()
            return None, [st.st_size, int(st.st_mtime)]
        except Refused as e:
            return str(e), None
        except OSError:
            return 'unreadable', None

    def row(self, entry, n, check=True):
        """One entry as the page shows it, with 'error' naming what is wrong (an error row) when it breaks the schema.
        With CHECK false nothing is read from the disk (the page's list: tens of thousands of entries, where a stat per
        file through a container's folder mount took minutes): the media file, its thumbnail and the links are checked by
        answer() against the media scan and the thumbnail folder's listing, and in full by entry_row() when one row is
        opened; the row's own problems are kept in '_problems' for answer()."""
        if not isinstance(entry, dict):
            return {'n': n, 'error': 'an entry is a JSON object'}
        problems = []
        row = {'n': n}
        for key in ('id', 'kind', 'what', 'who', 'going_on', 'description', 'media', 'run', 'macro', 'result'):
            row[key] = _text(entry.get(key), 1000 if key == 'media' else GALLERY_TEXT)
        session = entry.get('session') if isinstance(entry.get('session'), dict) else {}
        row['session'] = {k: _text(session.get(k), 400) for k in ('id', 'folder') if isinstance(session.get(k), str)}
        public = entry.get('public') if isinstance(entry.get('public'), dict) else {}
        row['public'] = {'caption': _text(public.get('caption'), 1000), 'publish': public.get('publish') is True} \
            if public else None
        prov = entry.get('provenance') if isinstance(entry.get('provenance'), dict) else {}
        row['provenance'] = {k: _text(prov.get(k), 200) for k in ('by', 'confidence', 'group') if isinstance(prov.get(k), str)}
        if isinstance(prov.get('flags'), list):
            row['provenance']['flags'] = [_text(f, 80) for f in prov['flags'] if isinstance(f, str)][:20]
        # how it was indexed (an auto-filler's entry, or a written one; a written one over an auto-filled one keeps that
        # history) and how each auto-filled field was found: the row's note and its who line (TOOLKIT-PROGRESS-GALLERY-73)
        for key in ('indexed_by', 'first_indexed_by'):
            if entry.get(key) in ('auto-filler', 'written'):
                row[key] = entry[key]
        if entry.get('was_unindexed') is True:
            row['was_unindexed'] = True
        filled = entry.get('auto_filled') if isinstance(entry.get('auto_filled'), dict) else {}
        if filled:
            srcs = filled.get('sources') if isinstance(filled.get('sources'), dict) else {}
            row['auto_filled'] = dict({k: _text(filled.get(k), 200) for k in ('tagger', 'at') if isinstance(filled.get(k), str)},
                                      sources={_text(k, 40): _text(v, 300) for k, v in list(srcs.items())[:30] if isinstance(v, str)})
        incomplete = [x for x in entry.get('incomplete') or [] if isinstance(x, str)][:10] \
            if isinstance(entry.get('incomplete'), list) else []
        row['incomplete'] = incomplete
        when = entry.get('when') if isinstance(entry.get('when'), dict) else {}
        row['when'] = {k: when.get(k) for k in WHEN_KEYS if isinstance(when.get(k), (str, int, float))}
        if not isinstance(row['when'].get('epoch'), (int, float)):
            problems.append('no time (when.epoch)')
        where = entry.get('where') if isinstance(entry.get('where'), dict) else {}
        row['where'] = {k: (where[k] if isinstance(where[k], (int, float)) else
                            [v for v in where[k] if isinstance(v, (int, float))][:3] if isinstance(where[k], list) else
                            _text(where[k], 400)) for k in WHERE_KEYS if k in where}
        if not any(row['where'].get(k) not in (None, '', []) for k in ('map', 'cell', 'scene', 'none')):
            problems.append('no place (where: map, cell or none)')
        why = entry.get('why') if isinstance(entry.get('why'), dict) else {}
        row['why'] = {'todo': _ids(why.get('todo')), 'register': _ids(why.get('register')), 'note': _text(why.get('note'), 400)}
        if not row['what'] and 'what' not in incomplete:
            problems.append('no what')
        if not (row['description'] or '').strip():
            problems.append('no description')
        row['description_composed'] = entry.get('description_composed') is True
        if not (row['why']['todo'] or row['why']['register']) and 'why' not in incomplete:
            problems.append('no why (a TODO item or a register ID)')
        if row['kind'] not in ('still', 'clip'):
            problems.append('kind is still or clip')
        if not row['media']:
            problems.append('no media')
        elif not check:
            try:
                gallery_parts(row['media'])
                row['local_path'] = self.local_path(row['media'])
            except Refused as e:
                problems.append('media %s: %s' % (row['media'], e))
            if MEDIA_KINDS.get(os.path.splitext(row['media'])[1].lower()) != row['kind']:
                problems.append('media %s is not a %s' % (row['media'], row['kind']))
        else:
            bad, row['file'] = self._media_ok(row['media'])
            if not bad:
                row['local_path'] = self.local_path(row['media'])
            if bad:
                problems.append('media %s: %s' % (row['media'], bad))
            elif MEDIA_KINDS.get(os.path.splitext(row['media'])[1].lower()) != row['kind']:
                problems.append('media %s is not a %s' % (row['media'], row['kind']))
        thumb = entry.get('thumb')
        row['thumb'] = None
        if isinstance(thumb, str) and thumb.startswith('thumbs/'):
            if not check:
                if THUMB_NAME.match(thumb[len('thumbs/'):]):
                    row['thumb'] = thumb[len('thumbs/'):]           # answer() keeps it only when the folder has it
            else:
                try:
                    self.thumb_file(thumb[len('thumbs/'):])
                    row['thumb'] = thumb[len('thumbs/'):]
                except Refused:
                    pass
        if not check:
            row['links'] = None                                    # read with the row's details (entry_row)
            row['_problems'] = problems
            if isinstance(entry.get('bytes'), int):
                row['_bytes'] = entry['bytes']                     # the file's size when it was entered (with when.media_epoch)
            return row
        links = []
        for link in (entry.get('links') if isinstance(entry.get('links'), list) else [])[:20]:
            if not isinstance(link, dict):
                continue
            item = {'label': _text(link.get('label'), 120) or 'link'}
            if isinstance(link.get('path'), str):
                try:
                    self.media_file(link['path'], text=True)
                    item['path'] = link['path']
                except Refused as e:
                    item['ref'] = link['path'][:400]
                    item['problem'] = str(e)
            elif isinstance(link.get('ref'), str):
                item['ref'] = link['ref'][:400]
            else:
                continue
            links.append(item)
        row['links'] = links
        if problems:
            row['error'] = '; '.join(problems)
        return row

    def load(self):
        """{'format', 'entries': [row], 'known': {media paths}, 'raw': {id: entry}}: the index read again when it
        changed. The rows are made without reading the disk (row(check=False)): their media, thumbnails and errors are
        settled by answer(). One reader at a time: a second request waits for the first's work instead of doing it again."""
        with self._load_lock:
            stamp = self.stamp()
            if stamp is not None and self._cache[0] == stamp:
                return self._cache[1]
            if stamp is None:
                doc = {'format': None, 'entries': [], 'known': set(), 'raw': {}, 'problem': 'no index file yet'}
            else:
                doc = {'format': GALLERY_FORMAT, 'entries': [], 'known': set(), 'raw': {}, 'problem': None}
                try:
                    if self.index.stat().st_size > MAX_GALLERY_INDEX:
                        raise Refused('the index is too large')
                    data = json.loads(self.index.read_bytes().decode('utf-8'))
                    if not isinstance(data, dict) or data.get('format') != GALLERY_FORMAT or \
                            data.get('schema') != GALLERY_SCHEMA or not isinstance(data.get('entries'), list):
                        raise Refused('the index is not an %s file of schema %d' % (GALLERY_FORMAT, GALLERY_SCHEMA))
                    for n, entry in enumerate(data['entries'][:MAX_GALLERY_ROWS]):
                        row = self.row(entry, n, check=False)
                        doc['entries'].append(row)
                        if row.get('media'):
                            doc['known'].add(row['media'])
                        if isinstance(row.get('id'), str):
                            doc['raw'][row['id']] = entry
                except (Refused, ValueError, OSError) as e:
                    doc['problem'] = str(e) if isinstance(e, Refused) else 'the index cannot be read (%s)' % type(e).__name__
            self._cache = (stamp, doc)
            return doc

    def entry(self, entry_id):
        """One entry as the index holds it (every field, the provenance's sources included): the page's row details."""
        if not isinstance(entry_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,80}', entry_id):
            raise Refused('invalid entry id')
        found = self.load()['raw'].get(entry_id)
        if found is None:
            raise Refused('no such entry')
        return found

    def entry_row(self, entry_id):
        """One entry as a full row, everything checked on the disk (its media, thumbnail and links) and its poster: what
        the page reads when a row's details or the viewer are opened."""
        raw = self.entry(entry_id)
        row = self.row(raw, next((r['n'] for r in self.load()['entries'] if r.get('id') == entry_id), 0))
        got = row.get('file')
        poster = poster_name(row['media'], got[0], got[1]) if got and row.get('media') else None
        row['poster'] = poster if poster in self.posters() else None
        if poster and poster in self.failed_posters():
            row['poster_failed'] = True
        return row

    def unindexed(self, files, known, days=UNINDEXED_DAYS, now=None, limit=MAX_UNINDEXED):
        """The stills and clips of FILES (MediaScan.files()) that no entry names, modified in the last DAYS days, newest
        first (at most LIMIT); 'older' counts those without an entry from before that."""
        since = (time.time() if now is None else now) - days * 86400
        rows, older = [], 0
        for rel, size, mtime in files:
            if rel in known:
                continue
            try:
                gallery_parts(rel)
            except Refused:
                continue
            if mtime < since:
                older += 1
                continue
            rows.append({'media': rel, 'kind': MEDIA_KINDS[os.path.splitext(rel)[1].lower()], 'bytes': size,
                         'mtime': mtime})
        rows.sort(key=lambda r: -r['mtime'])
        names, failed = self.posters(), self.failed_posters()
        for r in rows[:limit]:
            r['local_path'] = self.local_path(r['media'])
            poster = poster_name(r['media'], r['bytes'], r['mtime'])
            r['poster'] = poster if poster in names else None
            if poster in failed:
                r['poster_failed'] = True
        return {'files': rows[:limit], 'total': len(rows), 'older': older, 'days': days}

    def answer(self, files=None, days=UNINDEXED_DAYS, sizes=None, slim=False):
        """The page's document: the entries newest first, the error rows among them, and the unindexed files. Each row
        names its cached preview picture ('poster', in the thumbs folder) when it has been made, else None: the page then
        shows a placeholder and never a live video (TOOLKIT-PROGRESS-GALLERY-73).
        Each entry's media file is looked up in SIZES ({media path: (bytes, time)}, the server's background media scan of
        every folder) without touching the disk; SIZES 'unknown' (the scan has not finished) leaves the files unchecked;
        SIZES None reads each file's size on the disk (a small index; the tests). With SLIM, each entry carries only what
        the table shows and filters by (slim_row): the full row is read when one is opened (entry_row)."""
        doc = self.load()
        names, failed = self.posters(), self.failed_posters()
        thumbs = self._thumbs

        def newest_first(row):
            epoch = (row.get('when') or {}).get('epoch')
            return -float(epoch) if isinstance(epoch, (int, float)) else 0.0
        rows = []
        missing = bad = errors = 0
        for row in sorted(doc['entries'], key=newest_first):
            r = dict(row)
            problems = list(r.pop('_problems', None) or [])
            recorded = r.pop('_bytes', None)
            media, got, why = r.get('media'), None, None
            if media and 'error' not in row and not any(p.startswith('media %s:' % media) for p in problems):
                if sizes is None:
                    why, got = self._media_ok(media)
                elif isinstance(sizes, dict):
                    have = sizes.get(media)
                    got, why = ([have[0], int(have[1])], None) if have else (None, 'no such file')
                else:
                    # the scan has not finished: the size and time the entry recorded name its poster (unchecked)
                    seen = (r.get('when') or {}).get('media_epoch')
                    if isinstance(recorded, int) and isinstance(seen, (int, float)):
                        got = [recorded, int(seen)]
                if why:
                    problems.append('media %s: %s' % (media, why))
            if 'error' not in row:
                r['file'] = got
                if r.get('thumb') and r['thumb'] not in thumbs:
                    r['thumb'] = None
                if problems:
                    r['error'] = '; '.join(problems)
            errors += 1 if r.get('error') else 0
            poster = poster_name(media, got[0], got[1]) if got and media else None
            r['poster'] = poster if poster in names else None
            if poster in failed:
                r['poster_failed'] = True       # the file cannot be read: the page says so instead of "not made yet"
                bad += 1
            elif poster and not r['poster']:
                missing += 1
            rows.append(slim_row(r) if slim else r)
        out = {'format': doc['format'], 'stamp': self.stamp(), 'entries': rows, 'errors': errors,
               'problem': doc['problem'], 'media': self.media is not None, 'roots': sorted(self.roots),
               'posters': {'made': len(names), 'missing': missing, 'failed': bad}, 'slim': bool(slim),
               'checked': 'scan' if isinstance(sizes, dict) else 'disk' if sizes is None else 'not yet'}
        if files is not None:
            out['unindexed'] = self.unindexed(files, doc['known'], days)
            loose = out['unindexed']['files']
            out['posters']['missing'] += sum(1 for r in loose if not r['poster'] and not r.get('poster_failed'))
            out['posters']['failed'] += sum(1 for r in loose if r.get('poster_failed'))
        return out


def serve(reader, stdin=sys.stdin, stdout=sys.stdout):
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            request = None
        stdout.write(json.dumps(reader.answer(request), separators=(',', ':')) + '\n')
        stdout.flush()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', help='builds=DIR: the folder holding the build runs')
    p.add_argument('--serve', action='store_true', help='answer JSON requests on stdin, one per line')
    p.add_argument('--gallery', metavar='INDEX', help='with the op gallery: a progress gallery index (aw-gallery-index-1)')
    p.add_argument('--gallery-media', metavar='[NAME=]DIR', action='append',
                   help='with the op gallery: the folder its stills and clips are in (NAME=DIR for an extra folder)')
    p.add_argument('op', nargs='?', choices=('runs', 'gallery'))
    a = p.parse_args(argv)
    if a.op == 'gallery':
        if not a.gallery:
            p.error('gallery needs --gallery INDEX')
        main_dir, named = media_roots(a.gallery_media)
        g = Gallery(a.gallery, main_dir, named)
        files = MediaScan(main_dir).files() if main_dir else None
        print(json.dumps(g.answer(files), indent=1))
        return 0
    if not a.root:
        p.error('--root builds=DIR')
    name, _, root = a.root.partition('=')
    if name != 'builds' or not root:
        p.error('--root builds=DIR')
    reader = Reader(root)
    if a.serve:
        serve(reader)
    else:
        print(json.dumps(reader.answer({'op': a.op or 'runs'}), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
