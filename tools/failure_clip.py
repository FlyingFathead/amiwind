#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""THE FAILURE CLIPS OF A TEST SESSION (RUN-FAILURE-CLIP-AUTO-77; docs/FAILURE_CLIPS.md).

When an automated test session fails, this tool makes two short clips of it, one of the first stall of the step that
failed and one of the final failure, and a notice that says what failed and where. A run without a whole-run video gets
a rolling buffer of the screen so that the clips can still be made. Python standard library only; ffmpeg and ffprobe do
the video work.

  failure_clip.py watch --run DIR [--ring (--display :N | --testsrc SPEC)] [--fps 10] [--crf 30]
      Runs inside the session's container next to the probe (tools/engine_smoke.py probe_text(clips=True)). It follows
      the game console (DIR/awctl/console.log) and writes what it sees into DIR/failclip/moments.json, with the time
      of each event: the first stall of each step, the failing step and the end of the script. It also notes when each
      whole-run video in DIR/shots started. With --ring it records the screen into a rolling buffer of short segments
      (DIR/failclip/ring/, the last WRAP x SEGMENT seconds, 60 by default). The window around the first stall of each
      step (30 s before to 5 s after) is copied apart into one of two fixed slots (DIR/failclip/keep-a, keep-b). The
      ring is closed 5 s after the failure, or at once when the game is gone. The probe's finish writes
      DIR/failclip/stop (time, FAIL or PASS, alive or gone).
  failure_clip.py cut --run DIR [--result TEXT] [--run-id ID] [--macros DIR]
      Run after a failed session. It writes failure-first-stall.mp4 and failure-final.mp4 (from 30 s before to 5 s
      after each moment, H.264, checked with ffprobe; when the two windows overlap, one clip covers both and the notice
      says so), failure-notice.json and failure-notice.txt (the same as a short plain text, for a message) into DIR.
  failure_clip.py text NOTICE.json
      Prints the notice's text again.
  failure_clip.py options ENTRY [--again-saves DIR] [--how TEXT]
      Prints the retry options of a run of a macro library entry (tests/macros): the entry again from its own start,
      and every entry that starts from a save this entry makes. The harness writes them into DIR/retry-options.json
      before the session; the notice lists those whose save is there after the run.

The times: the watcher's own clock (seconds since 1970) for what it saw. For a run made without the watcher, a console
line's time comes from the step records around it (awctl/exec-trace.txt, the engine's realtime), turned into seconds
since 1970 by the clock samples (logs/clock.log). The start of a whole-run video comes from the watcher or from the
probe's "rec NAME" line in logs/steps.log, which is good to a second. Every clip says which source and how good its
times are. Nothing is removed: the ring overwrites its own fixed set of files, and the keep slots theirs.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = 1
FOLDER = 'failclip'                       # DIR/failclip: everything the watcher writes
MOMENTS, KEEP, STOP, START = 'moments.json', 'keep.json', 'stop', 'start.json'
RING, LIST = 'ring', 'list.csv'
SLOTS = ('keep-a', 'keep-b')
CLIP_FIRST, CLIP_FINAL = 'failure-first-stall.mp4', 'failure-final.mp4'
NOTICE, NOTICE_TEXT = 'failure-notice.json', 'failure-notice.txt'
RETRY = 'retry-options.json'              # written into the run folder by the harness before the session
FORMATS = {MOMENTS: 'aw-failure-moments', KEEP: 'aw-failure-keep', NOTICE: 'aw-failure-notice', RETRY: 'aw-retry-options'}
BEFORE_S, AFTER_S = 30.0, 5.0             # a clip: from 30 s before its moment to 5 s after it
SEGMENT_S, WRAP = 5, 12                   # the ring: 12 segments of 5 s, at most 60 s of the screen
FPS, CRF, THREADS = 10, 30, 2             # as the harness's whole-run video (--rec-fps 10, crf 30); 2 encoder threads
SIZE = '1024x768'                         # the session's screen (Xvfb :N, tools/engine_smoke.py)
POLL_S = 0.25
CLOSE_WAIT_S = 8.0
FIRST_KEPT = 20                           # the most first stalls moments.json lists (the newest)
CUT_CRF = 26
INSPECT_URL = 'http://localhost:8090/amiwind-toolkit/map.html?run=%s'
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$')

# ------------------------------------------------------------------------------------------------ the console's lines
BATCH_STEP_RE = re.compile(r'^batch (?P<batch>\S+) step (?P<k>\d+)/(?P<n>\d+) (?P<state>[a-z-]+)'
                           r'(?: in (?P<took>[0-9.]+) s)?:\s?(?P<text>.*?)(?: at (?P<loc>\S+:\d+))?\s*$')
BATCH_DONE_RE = re.compile(r'^batch (?P<batch>\S+) done: (?P<state>[a-z-]+)\b')
SCRIPT_DONE_RE = re.compile(r'^dbgscript (?P<file>\S+) done: (?P<state>[a-z-]+)\b')
TRY_RE = re.compile(r'^try (?P<n>\d+)/(?P<of>\d+): ')
TRIES_RE = re.compile(r'\btries (?P<of>\d+): not true after (?P<n>\d+) tries\b')
FAILED = ('failed', 'timed-out', 'hang')
REACHED_RE = re.compile(r'^goto: done: reached\b')
# what counts as a stall of a step: the walk getting no nearer, a route with no way, a goto that ended without reaching
# its point, and a step tried again (the engine's goto lines, engine/aga/src/aw_interact.c; the executor's until lines)
STALLS = (('stall', re.compile(r'^goto: no nearer\b')),
          ('no way', re.compile(r'^goto: path: .*?: no way\b')),
          ('not reached', re.compile(r'^goto: done: (?:failed: )?not reached\b')),
          ('goto failed', re.compile(r'^goto: done: failed\b')),
          ('retry', re.compile(r'\bfalse after try \d+ of \d+, again\b')))
GOTO_END_RE = re.compile(r'^goto: done: failed: (?P<kind>[a-z][a-z ]*?):')
INWAY_RE = re.compile(r'\bin the way: (?P<what>[^;]+?)(?: \(stall \d+ of \d+\))?(?:;|$)')
LADDER_RE = re.compile(r'^ladder (?P<kind>\S+) : (?P<text>.*?)\s*$')
LEG_RE = re.compile(r'\bleg (?P<n>\d+) of (?P<of>\d+)\b')
# the engine's place lines (engine/aga/src/aw_fight.c and its likes): an exterior's cell X,Y (REGION), an interior's
# cell "NAME"; local and global in whole units; the facing as the HUD writes it (compass, degrees, P:tilt)
PLACE_RE = re.compile(r'\bmap (?P<map>\S+), (?P<type>Exterior|Interior|Interior or Exterior not known), cell '
                      r'(?:(?P<cell>-?\d+,-?\d+) \((?P<region>[^)]*)\)|"(?P<icell>[^"]*)")'
                      r', local (?P<local>-?\d+ -?\d+ -?\d+), (?:global (?P<global>-?\d+ -?\d+ -?\d+)|global not known here)'
                      r', facing (?P<compass>[A-Za-z]*) ?(?P<facing>\d+) P:(?P<tilt>-?\d+)')
EXEC_RE = re.compile(r'^awx1 (?P<batch>\S+) (?P<k>\d+)/(?P<n>\d+) (?P<state>\S+) t=(?P<t>[0-9.]+) f=\d+ took=(?P<took>[0-9.]+) ')
STEPS_REC_RE = re.compile(r'^(?P<hms>\d\d:\d\d:\d\d) rec (?P<name>\S+)\s*$')
STEPS_TIME_RE = re.compile(r'^(?P<hms>\d\d:\d\d:\d\d) (?P<text>.*)$')
HEADER_RE = re.compile(r'^#%\s*(?P<key>[a-z][a-z-]*):\s*(?P<value>.*?)\s*$')
GOTO_POINT_RE = re.compile(r'^(?:try \d+/\d+: )?dbg goto point (?P<x>-?\d+(?:\.\d+)?) (?P<y>-?\d+(?:\.\d+)?) '
                           r'(?P<z>-?\d+(?:\.\d+)?)\b')
POINT_RE = re.compile(r'^\s*(?:call\s+(?P<callee>\S+)|dbg goto point)\s+(?P<x>-?\d+(?:\.\d+)?)\s+(?P<y>-?\d+(?:\.\d+)?)'
                      r'\s+(?P<z>-?\d+(?:\.\d+)?)\b')


def one_line(value, limit=300):
    return ' '.join(str(value or '').split())[:limit]


def write_json(path, doc):
    """DOC whole into PATH: a temporary file beside it, renamed over it."""
    path = Path(path)
    part = path.with_name('.%s.part' % path.name)
    part.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    os.replace(part, path)


def read_json(path):
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def stall_kind(text):
    for kind, rx in STALLS:
        if rx.search(text):
            return kind
    return None


def place_of(text):
    """The place a console line names (map, type, cell or interior, region, local, global, facing, tilt), or None."""
    m = PLACE_RE.search(text)
    if not m:
        return None
    ints = lambda s: [int(v) for v in s.split()] if s else None   # noqa: E731
    return {'map': m.group('map'), 'type': m.group('type'), 'cell': m.group('cell') or m.group('icell'),
            'region': m.group('region'), 'local': ints(m.group('local')), 'global': ints(m.group('global')),
            'compass': m.group('compass') or None, 'facing': int(m.group('facing')), 'tilt': int(m.group('tilt'))}


class Reader:
    """The game console read line by line: the same reading while the run goes on (the watcher) and after it (the cut).

    A step's lines: a batch step line names the macro line it ran ("at FILE:LINE"); a new macro line, or a goto that
    reached its point, starts a new stretch, and the first stall in a stretch is that stretch's first stall. After the
    run, the failing step's stretch begins after the last batch step line of another macro line (or the last goto that
    reached its point) before the failing step's line; the two readings agree on every case the tests hold."""

    def __init__(self):
        self.n = 0
        self.stretch = 0
        self.loc = None
        self.firsts = {}            # stretch -> its first stall {line, kind, text, stretch, loc}
        self.stalls = []            # every stall line: (line, kind, text)
        self.locs = []              # batch step lines with a location: (line, loc)
        self.steps = []             # every batch step line: (line, batch, k, state)
        self.reached = []           # lines of goto done: reached
        self.failed_steps = []      # failing batch step lines: {line, batch, k, n, state, text, loc}
        self.ends = []              # failing batch and dbgscript end lines: {line, kind, state, text}
        self.legs = []              # (line, n, of, text)
        self.places = []            # (line, place)
        self.goto_ends = []         # (line, kind)
        self.inways = []            # (line, what)
        self.goto_points = []       # batch steps that went to a point: (line, [x, y, z])

    def feed(self, raw):
        """One whole console line; the events it makes: 'first-stall', 'step-failed', 'ended-failed'."""
        self.n += 1
        n, line = self.n, raw.rstrip('\r\n')
        events = []
        m = BATCH_STEP_RE.match(line)
        if m:
            self.steps.append((n, m.group('batch'), int(m.group('k')), m.group('state')))
            loc = m.group('loc')
            if loc:
                self.locs.append((n, loc))
                if loc != self.loc:
                    self.loc = loc
                    self.stretch += 1
            gp = GOTO_POINT_RE.search(m.group('text')) if m.group('state') not in ('not-run', 'skipped') else None
            if gp:
                self.goto_points.append((n, [int(float(gp.group(a))) for a in 'xyz']))
            if m.group('state') in FAILED:
                self.failed_steps.append({'line': n, 'batch': m.group('batch'), 'k': int(m.group('k')),
                                          'n': int(m.group('n')), 'state': m.group('state'),
                                          'text': one_line(m.group('text'), 400), 'loc': loc})
                events.append('step-failed')
        else:
            d = BATCH_DONE_RE.match(line) or SCRIPT_DONE_RE.match(line)
            if d and d.group('state') in FAILED:
                self.ends.append({'line': n, 'kind': 'dbgscript' if line.startswith('dbgscript ') else 'batch',
                                  'state': d.group('state'), 'text': one_line(line, 400)})
                events.append('ended-failed')
        if REACHED_RE.match(line):
            self.reached.append(n)
            self.stretch += 1
        kind = stall_kind(m.group('text') if m else line)
        if kind:
            self.stalls.append((n, kind, one_line(line, 400)))
            if self.stretch not in self.firsts:
                self.firsts[self.stretch] = {'line': n, 'kind': kind, 'text': one_line(line, 400),
                                             'stretch': self.stretch, 'loc': self.loc}
                events.append('first-stall')
        g = GOTO_END_RE.match(line)
        if g:
            self.goto_ends.append((n, g.group('kind')))
        w = INWAY_RE.search(line) if line.startswith('goto: ') else None
        if w:
            self.inways.append((n, one_line(w.group('what'), 200)))
        lad = LADDER_RE.match(line)
        if lad:
            lm = LEG_RE.search(lad.group('text'))
            if lm:
                self.legs.append((n, int(lm.group('n')), int(lm.group('of')), one_line(lad.group('text'), 300)))
        p = place_of(line)
        if p:
            self.places.append((n, p))
        return events

    def failure(self):
        """What failed, read after the run: {'step': the failing step line or None, 'end': the failing end line or None,
        'final_line': the line of the final failure or None, 'first': the failing step's first stall or None,
        'boundary': the line its stretch begins after}."""
        end = self.ends[0] if self.ends else None
        limit = end['line'] if end else self.n + 1
        steps = [s for s in self.failed_steps if s['line'] <= limit]
        step = steps[-1] if steps else (self.failed_steps[-1] if self.failed_steps else None)
        final_line = step['line'] if step else (end['line'] if end else None)
        top = final_line if final_line else self.n + 1
        if step and step['loc']:
            other = [n for n, loc in self.locs if n < top and loc != step['loc']]
        else:
            other = [n for n, _loc in self.locs if n < top]
        boundary = max([0] + other + [n for n in self.reached if n < top])
        first = next(({'line': n, 'kind': k, 'text': t} for n, k, t in self.stalls if boundary < n < top), None)
        return {'step': step, 'end': end, 'final_line': final_line, 'first': first, 'boundary': boundary}

    def last_before(self, rows, line):
        found = [r for r in rows if r[0] < line] if line else list(rows)
        return found[-1] if found else None


def split_lines(text):
    """TEXT's lines by its line feeds only (as grep and the probe count them; str.splitlines would also break at the
    Latin-1 control characters a console can hold, and the line numbers would differ)."""
    rows = text.split('\n')
    if rows and rows[-1] == '':
        rows.pop()
    return [r[:-1] if r.endswith('\r') else r for r in rows]


def read_lines(path):
    try:
        return split_lines(Path(path).read_bytes().decode('latin-1'))
    except OSError:
        return []


def console_path(run):
    for p in (Path(run) / 'awctl' / 'console.log', Path(run) / 'logs' / 'console.log'):
        if p.is_file():
            return p
    return None


# -------------------------------------------------------------------------------------------------------- the clock
class Clock:
    """A console line's time in seconds since 1970, for a run made without the watcher: the step records of the
    executor (awctl/exec-trace.txt, the engine's realtime) paired in order with the console's batch step lines, and
    the probe's clock samples (logs/clock.log: seconds since 1970, then the realtime)."""

    def __init__(self, run, reader):
        self.samples = []
        for row in read_lines(Path(run) / 'logs' / 'clock.log'):
            parts = row.split()
            try:
                self.samples.append((float(parts[1]), float(parts[0])))
            except (IndexError, ValueError):
                continue
        self.samples.sort()
        records = []
        for row in read_lines(Path(run) / 'awctl' / 'exec-trace.txt'):
            m = EXEC_RE.match(row)
            if m:
                records.append(((m.group('batch'), int(m.group('k')), m.group('state')), float(m.group('t')),
                                float(m.group('took'))))
        self.pairs = []             # (console line, realtime, took)
        j = 0
        for line, batch, k, state in reader.steps:
            key = (batch, k, state)
            for look in range(j, min(len(records), j + 64)):
                if records[look][0] == key:
                    self.pairs.append((line, records[look][1], records[look][2]))
                    j = look + 1
                    break

    def epoch(self, realtime):
        s = self.samples
        if not s:
            return None
        if len(s) == 1:
            return s[0][1] + (realtime - s[0][0])
        if realtime <= s[0][0]:
            (r0, e0), (r1, e1) = s[0], s[1]
        elif realtime >= s[-1][0]:
            (r0, e0), (r1, e1) = s[-2], s[-1]
        else:
            i = next(i for i in range(1, len(s)) if s[i][0] >= realtime)
            (r0, e0), (r1, e1) = s[i - 1], s[i]
        if r1 == r0:
            return e0 + (realtime - r0)
        return e0 + (realtime - r0) * (e1 - e0) / (r1 - r0)

    def line(self, n):
        """(seconds since 1970, give or take seconds) of console line N, or None."""
        if not self.pairs or not self.samples:
            return None
        exact = next((p for p in self.pairs if p[0] == n), None)
        if exact:
            return self.epoch(exact[1]), 0.1
        before = [p for p in self.pairs if p[0] < n]
        after = [p for p in self.pairs if p[0] > n]
        if not before and not after:
            return None
        if not after:
            return self.epoch(before[-1][1]), 1.0
        b = after[0]
        lo = before[-1][1] if before else b[1] - b[2]
        lo = max(lo, b[1] - b[2])
        if not before:
            return self.epoch(lo), max(0.1, (b[1] - lo) / 2)
        a = before[-1]
        frac = (n - a[0]) / float(b[0] - a[0])
        t = lo + (b[1] - lo) * frac
        return self.epoch(t), max(0.1, (b[1] - lo) / 2)


def day_epoch(hms, ref):
    """HH:MM:SS (UTC, the probe's log) as seconds since 1970 on the day nearest REF."""
    h, m, s = (int(v) for v in hms.split(':'))
    day = int(ref // 86400) * 86400
    e = day + h * 3600 + m * 60 + s
    if e - ref > 43200:
        e -= 86400
    elif ref - e > 43200:
        e += 86400
    return float(e)


# -------------------------------------------------------------------------------------------------------- the videos
def probe(path, ffprobe='ffprobe', ffmpeg='ffmpeg'):
    """{codec, width, height, seconds, frames} of the video PATH (ffprobe; without it, ffmpeg's own reading), or {}."""
    try:
        r = subprocess.run([ffprobe, '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                            'stream=codec_name,width,height,nb_read_packets:format=duration', '-of', 'json', str(path)],
                           capture_output=True, text=True, timeout=120)
        doc = json.loads(r.stdout or '{}')
        st = (doc.get('streams') or [{}])[0]
        sec = float((doc.get('format') or {}).get('duration') or 0) or None
        return {'codec': st.get('codec_name'), 'width': st.get('width'), 'height': st.get('height'),
                'seconds': round(sec, 3) if sec else None,
                'frames': int(st['nb_read_packets']) if str(st.get('nb_read_packets', '')).isdigit() else None}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        r = subprocess.run([ffmpeg, '-hide_banner', '-i', str(path)], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return {}
    d = re.search(r'Duration: (\d+):(\d+):([0-9.]+)', r.stderr)
    v = re.search(r'Video: (\w+).*?, (\d+)x(\d+)', r.stderr)
    sec = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else None
    return {'codec': v.group(1) if v else None, 'width': int(v.group(2)) if v else None,
            'height': int(v.group(3)) if v else None, 'seconds': round(sec, 3) if sec else None, 'frames': None}


def ring_segments(ring, running=False):
    """The ring's segments as they are now, oldest first: [(start, end, path)] in seconds from the ring's first frame.
    The list (ffmpeg's segment list, one row a closed segment) names the newest content of each file; while the ring
    runs, the file being written now (the one after the newest row) holds none of its old rows any more."""
    rows = []
    for row in read_lines(Path(ring) / LIST):
        parts = row.split(',')
        try:
            rows.append((parts[0], float(parts[1]), float(parts[2])))
        except (IndexError, ValueError):
            continue
    newest = {}
    for name, s, e in rows:
        newest[name] = (s, e)
    if running and rows:
        names = sorted({r[0] for r in rows})
        m = re.match(r'^r(\d+)\.ts$', rows[-1][0])
        if m:
            nxt = 'r%02d.ts' % (int(m.group(1)) + 1)
            if nxt not in names:
                nxt = 'r00.ts'
            if nxt != rows[-1][0]:
                newest.pop(nxt, None)
    out = [(s, e, Path(ring) / name) for name, (s, e) in newest.items() if (Path(ring) / name).is_file()]
    return sorted(out)


def sources(run, moments, ffprobe='ffprobe', ffmpeg='ffmpeg'):
    """Every recording of the run the clips can be cut from: the kept windows of the first stalls, the ring, the
    whole-run videos; each {kind, name, start, end (seconds since 1970), give (how good the times are, s), path or
    segments}."""
    run = Path(run)
    out = []
    keep = read_json(run / FOLDER / KEEP) or {}
    for slot, k in sorted((keep.get('slots') or {}).items()):
        segs = [(s['start'], s['end'], run / FOLDER / s['file']) for s in k.get('segments') or []
                if (run / FOLDER / s.get('file', '')).is_file()]
        if segs:
            out.append({'kind': 'keep', 'name': slot, 'start': segs[0][0], 'end': segs[-1][1], 'give': 0.3,
                        'segments': segs, 'stall_line': k.get('stall_line')})
    ring = (moments or {}).get('ring') or {}
    t0 = ring.get('t0')
    if t0 is not None and (run / FOLDER / RING / LIST).is_file():
        segs = [(t0 + s, t0 + e, p) for s, e, p in ring_segments(run / FOLDER / RING, running=not ring.get('closed'))]
        if segs:
            out.append({'kind': 'ring', 'name': RING, 'start': segs[0][0], 'end': segs[-1][1], 'give': 0.3,
                        'segments': segs})
    videos = (moments or {}).get('videos') or {}
    steps = read_lines(run / 'logs' / 'steps.log')
    clock_rows = read_lines(run / 'logs' / 'clock.log')
    ref = None
    for row in clock_rows:
        try:
            ref = float(row.split()[0])
            break
        except (IndexError, ValueError):
            continue
    if ref is None:
        ref = (moments or {}).get('started')
    if ref is None and (run / 'logs' / 'steps.log').is_file():
        ref = (run / 'logs' / 'steps.log').stat().st_mtime
    recs = {}
    for row in steps:
        m = STEPS_REC_RE.match(row)
        if m and ref is not None:
            recs[m.group('name')] = day_epoch(m.group('hms'), ref) + 0.5
    shots = run / 'shots'
    for f in sorted(shots.glob('*.mp4')) if shots.is_dir() else []:
        if f.name.startswith('failure-') or f.stat().st_size == 0:
            continue
        name = f.stem
        if name in videos:
            start, give = float(videos[name]), 0.3
        elif name in recs:
            start, give = recs[name], 1.0
        else:
            continue
        info = probe(f, ffprobe, ffmpeg)
        if not info.get('seconds'):
            continue
        out.append({'kind': 'video', 'name': 'shots/%s' % f.name, 'start': start, 'end': start + info['seconds'],
                    'give': give, 'path': f})
    return out


SOURCE_WORDS = {'keep': 'the window kept apart at the first stall', 'ring': 'the rolling buffer',
                'video': 'the whole-run video'}
PREFER = {'keep': 0, 'ring': 1, 'video': 2}


def choose(window, found):
    """The recording that covers most of WINDOW (start, end), the more exact first on a tie; None when none does."""
    best, key = None, None
    for src in found:
        cover = min(window[1], src['end']) - max(window[0], src['start'])
        if cover <= 0:
            continue
        k = (round(cover, 1), -src['give'], -PREFER[src['kind']])
        if key is None or k > key:
            best, key = src, k
    return best


def cut(src, start, end, dst, ffmpeg='ffmpeg', work=None):
    """The part START..END (seconds since 1970) of SRC into DST: H.264, the size it was, fast start. Raises
    RuntimeError with ffmpeg's last line when it fails."""
    dst = Path(dst)
    part = dst.with_name('.%s.part.mp4' % dst.stem)
    enc = ['-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(CUT_CRF), '-pix_fmt', 'yuv420p', '-threads', '4',
           '-movflags', '+faststart']
    if src['kind'] == 'video':
        cmd = [ffmpeg, '-loglevel', 'error', '-nostdin', '-y', '-ss', '%.3f' % max(0.0, start - src['start']),
               '-i', str(src['path']), '-t', '%.3f' % (end - start)] + enc + [str(part)]
    else:
        segs = [s for s in src['segments'] if s[1] > start and s[0] < end]
        listing = Path(work or dst.parent) / ('.concat-%s.txt' % dst.stem)
        listing.write_text(''.join("file '%s'\n" % Path(p).resolve().as_posix() for _s, _e, p in segs),
                           encoding='utf-8', newline='\n')
        cmd = [ffmpeg, '-loglevel', 'error', '-nostdin', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing),
               '-ss', '%.3f' % max(0.0, start - segs[0][0]), '-t', '%.3f' % (end - start)] + enc + [str(part)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not part.is_file() or part.stat().st_size == 0:
        raise RuntimeError('ffmpeg ended with %d: %s' % (r.returncode, (r.stderr.strip().splitlines() or ['no output'])[-1]))
    os.replace(part, dst)


# -------------------------------------------------------------------------------------------------------- the macro
def macro_file(run, loc, macros=None):
    """The macro file a location FILE:LINE names, from the run's own copy (awctl/awdbg) or MACROS; (path, line)."""
    if not loc or ':' not in loc:
        return None, None
    name, line = loc.rsplit(':', 1)
    for base in ([Path(run) / 'awctl' / 'awdbg'] + ([Path(macros)] if macros else [])):
        p = base / name
        if p.is_file():
            return p, int(line)
    return None, int(line)


def headers(lines):
    out = {}
    for row in lines:
        m = HEADER_RE.match(row)
        if m and m.group('key') not in out:
            out[m.group('key')] = m.group('value')
        if row.strip() == '#% end':
            break
    return out


def listed(value):
    return [v.strip() for v in re.split(r'[,\s]+', value or '') if v.strip() and v.strip().lower() != 'none']


def waypoint(lines, line):
    """The point the macro LINE goes to (call MACRO X Y Z or dbg goto point X Y Z): {n, of, target, previous} with n
    of the points of the same kind after the leg's echo line that LINE is under; None when LINE is not one."""
    if not line or line > len(lines):
        return None
    m = POINT_RE.match(lines[line - 1])
    if not m:
        return None
    callee = m.group('callee')
    start = line - 1
    while start > 0 and not lines[start - 1].lstrip().startswith('echo '):
        start -= 1
    stop = line
    while stop < len(lines) and not lines[stop].lstrip().startswith('echo '):
        stop += 1
    points = []
    for i in range(start, stop):
        p = POINT_RE.match(lines[i])
        if p and p.group('callee') == callee:
            points.append((i + 1, [float(p.group(a)) for a in 'xyz']))
    at = next((k for k, (ln, _xyz) in enumerate(points) if ln == line), None)
    if at is None:
        return None
    clean = lambda v: [int(c) if c == int(c) else c for c in v]   # noqa: E731
    return {'n': at + 1, 'of': len(points), 'target': clean(points[at][1]),
            'previous': clean(points[at - 1][1]) if at else None, 'line': line}


# -------------------------------------------------------------------------------------------------------- the notice
def retry_options(run):
    """The saved parts a retry can start from (the harness's retry-options.json): [{id, label, play, save, how}]."""
    doc = read_json(Path(run) / RETRY) or {}
    out = []
    for o in doc.get('options') or []:
        if not isinstance(o, dict) or not ID_RE.match(str(o.get('id') or '')):
            continue
        out.append({'id': o['id'], 'label': one_line(o.get('label'), 200) or o['id'],
                    'play': one_line(o.get('play'), 200), 'save': one_line(o.get('save'), 120) or None,
                    'how': one_line(o.get('how'), 300) or None})
    return out[:12]


def plan_retries(entry, again_saves=None, root=None, how=None, library=None):
    """The aw-retry-options document of a run of the library entry ENTRY (tools/macro_library.py): the entry again from
    its own start (from AGAIN_SAVES, the saves folder it was started from, when it starts from a save), then every entry
    that starts from a save a run of ENTRY leaves (start: save NAME from ENTRY, or save file NAME from ENTRY), whose saves
    are this run's own ("this-run": the run folder's saves, kept with --saves-out). HOW is the line that says where the
    retry is started (default: the Toolkit run page's button). The harness copies it into the run folder."""
    import macro_library as ml
    lib = ml.CatalogueLibrary(root, library)
    e = lib.get(entry)
    if not e:
        raise ValueError('no library entry %s' % entry)
    how = how or 'the Toolkit run page\'s button'

    def title(x):
        h = x.get('header') or {}
        return one_line(h.get('title') or h.get('what') or x['name'], 120)

    def pid(name):
        return re.sub(r'[^A-Za-z0-9._-]', '.', name)[:81].lstrip('.-_') or 'part'

    st = (e.get('header') or {}).get('start') or {}
    st = st if isinstance(st, dict) else {}
    again = {'id': pid(e['name']), 'label': 'the start of %s' % title(e), 'play': e['name'], 'how': how}
    if st.get('kind') == 'save':
        again.update(label='the save %s (the start of %s)' % (st.get('save'), title(e)), save=st.get('save'),
                     saves=str(again_saves) if again_saves else None, file=st.get('save') if st.get('file') else None)
    options = [again]
    for key in sorted(lib.entries):
        x = lib.entries[key]
        s = (x.get('header') or {}).get('start')
        if x is e or not isinstance(s, dict) or s.get('kind') != 'save' or str(s.get('from') or '').lower() != \
                e['name'].lower() or (x.get('header') or {}).get('args'):
            continue
        options.append({'id': pid(x['name']), 'label': 'the save %s (%s)' % (s.get('save'), title(x)),
                        'play': x['name'], 'save': s.get('save'), 'saves': 'this-run',
                        'file': s.get('save') if s.get('file') else None, 'how': how})
    for o in options:
        for k in [k for k, v in o.items() if v is None]:
            del o[k]
    return {'format': FORMATS[RETRY], 'schema': SCHEMA, 'entry': e['name'], 'options': options[:12]}


def map_still_status(tools=None):
    """(file or None, why): the still of the map with the route (tools/game_map.py, the map drawing). It is drawn by
    the session harness after the run, from the run's trail.json, which then sets it in the notice; here only why
    there is none yet."""
    tools = Path(tools) if tools else Path(__file__).resolve().parent
    if not (tools / 'game_map.py').is_file():
        return None, 'no map still: the map drawing (tools/game_map.py) is not in this build'
    return None, 'no map still yet: the session harness draws it after the run (tools/game_map.py still)'


def run_id_of(run, given=None):
    if given and ID_RE.match(given):
        return given
    trail = read_json(Path(run) / 'trail.json') or {}
    if ID_RE.match(str(trail.get('run') or '')):
        return trail['run']
    name = re.sub(r'[^A-Za-z0-9._-]', '-', Path(run).resolve().name)[:81].lstrip('.-_') or 'run'
    return name


def build_notice(run, reader, fail, times, clips, result=None, run_id=None, macros=None, tools=None):
    """failure-notice.json's content (format aw-failure-notice): what failed, where, the clips, the links, the retries."""
    step = fail['step']
    loc = step['loc'] if step else None
    mpath, mline = macro_file(run, loc, macros)
    mlines = read_lines(mpath) if mpath else []
    head = headers(mlines)
    register, todo = listed(head.get('register')), listed(head.get('todo'))
    final_line = fail['final_line']
    leg = reader.last_before(reader.legs, final_line)
    point = waypoint(mlines, mline) if mlines else None
    place_row = reader.last_before(reader.places, final_line + 1 if final_line else None)
    place = dict(place_row[1], **{'from': 'console line %d' % place_row[0]}) if place_row else None
    tries = None
    if step:
        t = TRY_RE.match(step['text'] or '')
        tt = TRIES_RE.search(step['text'] or '')
        if tt:
            tries = {'n': int(tt.group('n')), 'of': int(tt.group('of'))}
        elif t:
            tries = {'n': int(t.group('n')), 'of': int(t.group('of'))}
    kind = reader.last_before(reader.goto_ends, final_line + 1 if final_line else None)
    first = fail['first']
    inway = None
    if first:
        inway = next((w for n, w in reader.inways if n == first['line']), None) or \
            next((w for n, w in reader.inways if n > first['line'] and (not final_line or n <= final_line)), None)
    if kind or inway:
        what = 'movement stalled' + (' (in the way: %s)' % inway if inway else '') + \
            ('; the walk ended: %s' % kind[1] if kind else '')
    elif step:
        what = 'step %d of %d %s: %s' % (step['k'], step['n'], step['state'], step['text'])
    elif fail['end']:
        what = fail['end']['text']
    else:
        what = one_line(result or 'the session failed', 300)
    target = point['target'] if point else None
    previous = point['previous'] if point else None
    if target is None and final_line:   # the failing line is no point (a waitfor): the point its stretch went to
        went = [xyz for n, xyz in reader.goto_points if fail['boundary'] <= n < final_line + 1]
        target = went[-1] if went else None
    rise = round(target[2] - previous[2], 1) if target and previous else None
    last_g = place['global'] if place and place.get('global') else None
    height = round(target[2] - last_g[2], 1) if target and last_g else None
    rid = run_id_of(run, run_id)
    still, still_why = map_still_status(tools)
    retry = retry_options(run)
    macro_name = mpath.relative_to(Path(run) / 'awctl' / 'awdbg').as_posix() if mpath and \
        Path(run) / 'awctl' / 'awdbg' in mpath.parents else (loc.rsplit(':', 1)[0] if loc else None)
    if macro_name and macro_name.endswith('.awdbg'):
        macro_name = macro_name[:-len('.awdbg')]
    console = 'awctl/console.log' if (Path(run) / 'awctl' / 'console.log').is_file() else 'logs/console.log'
    return {
        'format': FORMATS[NOTICE], 'schema': SCHEMA, 'made': round(time.time(), 3), 'run': rid,
        'item': {'id': (register or todo or [macro_name or 'unknown'])[0], 'register': register, 'todo': todo},
        'macro': {'name': macro_name, 'title': one_line(head.get('title'), 200) or None, 'line': mline,
                  'location': loc},
        'leg': {'n': leg[1], 'of': leg[2], 'text': leg[3]} if leg else None,
        'point': {'n': point['n'], 'of': point['of']} if point else None,
        'step': {'batch': step['batch'], 'k': step['k'], 'n': step['n'], 'state': step['state'],
                 'text': step['text'], 'console_line': step['line']} if step else None,
        'what': one_line(what, 400),
        'result': one_line(result, 400) or None,
        'target': {'global': target} if target else None,
        'previous': {'global': previous} if previous else None,
        'rise': rise,
        'last': place,
        'height_to_target': height,
        'tries': tries,
        'moments': times,
        'clips': clips,
        'map_still': still, 'map_still_why': still_why,
        'console_log': console,
        'inspect': INSPECT_URL % rid,
        'retry': retry,
        'retry_why': None if retry else 'no saved part of this run\'s chain to start again from',
        'text': NOTICE_TEXT,
    }


def fmt(v):
    if v is None:
        return '?'
    return ('%d' % v) if float(v) == int(v) else ('%.1f' % v)


def notice_text(n):
    """The plain text of the notice, for a message, line for line in the form docs/FAILURE_CLIPS.md shows."""
    item = (n.get('item') or {}).get('id') or 'unknown'
    lines = ['FAILED  %s' % item]
    title = (n.get('macro') or {}).get('title') or (n.get('macro') or {}).get('name') or 'the session'
    where = [title]
    if n.get('leg'):
        where.append('leg %d of %d' % (n['leg']['n'], n['leg']['of']))
    if n.get('point'):
        where.append('waypoint %d of %d' % (n['point']['n'], n['point']['of']))
    elif n.get('step'):
        where.append('step %d of %d (macro line %s)' % (n['step']['k'], n['step']['n'], (n.get('macro') or {}).get('line')))
    lines.append('%s: %s' % (', '.join(where), n.get('what') or 'failed'))
    parts = []
    if n.get('target'):
        parts.append('Target %s' % ' '.join(fmt(v) for v in n['target']['global']))
    if n.get('previous'):
        parts.append('previous Z %s' % fmt(n['previous']['global'][2]))
    if n.get('rise') is not None:
        parts.append('rise %s%s' % ('+' if n['rise'] >= 0 else '', fmt(n['rise'])))
    line = ', '.join(parts)
    if n.get('tries'):
        line = (line + '; ' if line else '') + 'tries %d of %d' % (n['tries']['n'], n['tries']['of'])
    if line:
        lines.append(line)
    p = n.get('last')
    if p:
        cell = ('cell %s' % p['cell']) if p['type'] == 'Exterior' else ('cell "%s"' % p['cell'])
        lines.append('Map %s, %s, %s, local %s, facing %d' % (p['map'], p['type'], cell,
                                                           ' '.join(str(v) for v in p['local']), p['facing']) +
                     (', tilt %d' % p['tilt'] if p.get('tilt') else ''))
    else:
        lines.append('Place: no position line in the console before the failure')
    marks = []
    for c in n.get('clips') or []:
        marks.append('[clip: %s]' % ' and '.join({'first_stall': 'first stall', 'final': 'final failure'}[k]
                                                 for k in c['covers']))
    if not n.get('clips'):
        marks.append('[no clip: %s]' % (n.get('clips_why') or 'no recording covers the failure'))
    marks.append('[map still: intended blue, walked yellow, failed red]' if n.get('map_still')
                 else '[%s]' % (n.get('map_still_why') or 'no map still'))
    lines.append(' '.join(marks))
    lines.append('Inspect route: %s' % n.get('inspect'))
    lines.append('Console log: the run folder\'s %s' % (n.get('console_log') or 'awctl/console.log'))
    retry = n.get('retry') or []
    if retry:
        for o in retry[:3]:
            lines.append('Retry from %s: %s' % (o['label'], o.get('how') or 'the Toolkit run page\'s button'))
    else:
        lines.append('Retry: %s' % (n.get('retry_why') or 'no saved part'))
    return '\n'.join(lines) + '\n'


# ------------------------------------------------------------------------------------------------------------ cut
def moment_times(run, reader, fail, moments, clock):
    """{'first_stall': {...}, 'final': {...}} with each moment's time (seconds since 1970), how good it is and where it
    came from; a moment with no time is left out."""
    out = {}
    m = moments or {}
    first = fail['first']
    if first:
        seen = next((f for f in m.get('first_stalls') or [] if f.get('line') == first['line']), None)
        if seen:
            out['first_stall'] = {'t': seen['t'], 'give': POLL_S, 'from': 'the watcher', 'console_line': first['line'],
                                  'kind': first['kind'], 'text': first['text']}
        else:
            t = clock.line(first['line'])
            if t and t[0]:
                out['first_stall'] = {'t': t[0], 'give': round(t[1], 1), 'from': 'the step records around it',
                                      'console_line': first['line'], 'kind': first['kind'], 'text': first['text']}
    fl = fail['final_line']
    final = m.get('final') or {}
    if fl and final.get('line') == fl and final.get('t'):
        out['final'] = {'t': final['t'], 'give': POLL_S, 'from': 'the watcher', 'console_line': fl}
    elif fl:
        t = clock.line(fl)
        if t and t[0]:
            out['final'] = {'t': t[0], 'give': round(t[1], 1), 'from': 'the step records', 'console_line': fl}
    if 'final' not in out:
        stop = m.get('stop') or {}
        if final.get('t'):
            out['final'] = {'t': final['t'], 'give': POLL_S, 'from': final.get('from') or 'the watcher'}
        elif stop.get('t'):
            out['final'] = {'t': stop['t'], 'give': POLL_S, 'from': 'the probe\'s stop'}
        else:
            ref = None
            for row in read_lines(Path(run) / 'logs' / 'clock.log'):
                try:
                    ref = float(row.split()[0])
                    break
                except (IndexError, ValueError):
                    continue
            for row in read_lines(Path(run) / 'logs' / 'steps.log'):
                s = STEPS_TIME_RE.match(row)
                if s and ref is not None and re.search(r'\bFAIL\b', s.group('text')):
                    out['final'] = {'t': day_epoch(s.group('hms'), ref) + 0.5, 'give': 1.0,
                                    'from': 'the probe\'s log (logs/steps.log)'}
                    break
    if fl and 'final' in out:
        out['final'].setdefault('text', (fail['step'] or fail['end'] or {}).get('text'))
    return out


def make_clips(run, times, found, before=BEFORE_S, after=AFTER_S, ffmpeg='ffmpeg', ffprobe='ffprobe'):
    """The clips into RUN: ([clip records], why when there is none)."""
    run = Path(run)
    wins = []
    for key in ('first_stall', 'final'):
        if key in times:
            t = times[key]['t']
            wins.append([t - before, t + after, [key]])
    if not wins:
        return [], 'neither moment has a time'
    if len(wins) == 2 and wins[0][1] >= wins[1][0]:
        wins = [[min(wins[0][0], wins[1][0]), max(wins[0][1], wins[1][1]), ['first_stall', 'final']]]
    clips, why = [], []
    for start, end, covers in wins:
        src = choose((start, end), found)
        name = CLIP_FINAL if 'final' in covers else CLIP_FIRST
        if src is None:
            why.append('no recording covers the %s' % ' and '.join(c.replace('_', ' ') for c in covers))
            continue
        a, b = max(start, src['start']), min(end, src['end'])
        try:
            cut(src, a, b, run / name, ffmpeg=ffmpeg, work=run / FOLDER if (run / FOLDER).is_dir() else run)
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            why.append('%s not made: %s' % (name, one_line(e, 200)))
            continue
        info = probe(run / name, ffprobe, ffmpeg)
        short = []
        if a > start + 0.05:
            short.append('the recording starts %.1f s after the window\'s start' % (a - start))
        if b < end - 0.05:
            short.append('the recording ends %.1f s before the window\'s end' % (end - b))
        clip = {'file': name, 'covers': covers, 'from': round(a, 3), 'to': round(b, 3), 'seconds': round(b - a, 3),
                'at': {k: round(times[k]['t'] - a, 3) for k in covers},
                'source': '%s%s' % (SOURCE_WORDS[src['kind']], (' (%s)' % src['name']) if src['kind'] == 'video' else ''),
                'times_good_to_s': round(max(src['give'], max(times[k]['give'] for k in covers)), 1),
                'probe': info, 'short': '; '.join(short) or None}
        if len(covers) == 2:
            clip['note'] = 'the first stall was %.1f s before the failure: one clip covers both' % (
                times['final']['t'] - times['first_stall']['t'])
        clips.append(clip)
    return clips, '; '.join(why) or None


def run_cut(run, result=None, run_id=None, macros=None, before=BEFORE_S, after=AFTER_S, ffmpeg='ffmpeg',
            ffprobe='ffprobe', tools=None):
    """The clips, the notice and its text for the failed run RUN; the notice."""
    run = Path(run)
    reader = Reader()
    cp = console_path(run)
    for line in read_lines(cp) if cp else []:
        reader.feed(line)
    fail = reader.failure()
    moments = read_json(run / FOLDER / MOMENTS)
    clock = Clock(run, reader)
    times = moment_times(run, reader, fail, moments, clock)
    found = sources(run, moments, ffprobe, ffmpeg)
    clips, why = make_clips(run, times, found, before, after, ffmpeg, ffprobe)
    notice = build_notice(run, reader, fail, times, clips, result, run_id, macros, tools)
    notice['clips_why'] = why
    if not cp:
        notice['console_why'] = 'the run has no console log'
    write_json(run / NOTICE, notice)
    (run / NOTICE_TEXT).write_text(notice_text(notice), encoding='utf-8', newline='\n')
    return notice


def summary(notice):
    clips = ', '.join('%s %.1f s (%s, from %s)' % (c['file'], c['seconds'], ' and '.join(c['covers']), c['source'])
                      for c in notice.get('clips') or []) or 'no clip (%s)' % (notice.get('clips_why') or '?')
    return 'FAILURE CLIPS %s: %s; notice %s and %s' % (notice['item']['id'], clips, NOTICE, NOTICE_TEXT)


# ---------------------------------------------------------------------------------------------------------- watch
class Watcher:
    """The watcher (see the module's head). CLOCK and SLEEP are the tests' to replace."""

    def __init__(self, run, ring=False, display=None, testsrc=None, fps=FPS, crf=CRF, segment_s=SEGMENT_S, wrap=WRAP,
                 before=BEFORE_S, after=AFTER_S, ffmpeg='ffmpeg', poll=POLL_S, size=SIZE, clock=time.time,
                 sleep=time.sleep):
        self.run = Path(run)
        self.dir = self.run / FOLDER
        self.ring_dir = self.dir / RING
        self.ring_on = bool(ring)
        self.display, self.testsrc = display, testsrc
        self.fps, self.crf, self.segment_s, self.wrap = fps, crf, segment_s, wrap
        self.before, self.after = before, after
        self.ffmpeg, self.poll, self.size = ffmpeg, poll, size
        self.clock, self.sleep = clock, sleep
        self.reader = Reader()
        self.at, self.rest = 0, b''
        self.proc = None
        self.close_at = None
        self.pending = []
        self.stopped = None
        self.keep = {'format': FORMATS[KEEP], 'schema': SCHEMA, 'slots': {}, 'newest': None}
        self.moments = {'format': FORMATS[MOMENTS], 'schema': SCHEMA, 'clock': 'seconds since 1970',
                        'started': round(clock(), 3), 'ring': None, 'first_stalls': [], 'final': None, 'stop': None,
                        'videos': {}}
        self.dir.mkdir(parents=True, exist_ok=True)

    # ---- the ring
    def ring_command(self):
        if self.testsrc:
            src = ['-re', '-f', 'lavfi', '-i', self.testsrc]
        else:
            src = ['-f', 'x11grab', '-draw_mouse', '0', '-framerate', str(self.fps), '-video_size', self.size,
                   '-i', self.display or ':0']
        return [self.ffmpeg, '-loglevel', 'error', '-nostdin', '-y'] + src + [
            '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(self.crf), '-g', str(self.fps),
            '-pix_fmt', 'yuv420p', '-threads', str(THREADS), '-f', 'segment', '-segment_time', str(self.segment_s),
            '-segment_wrap', str(self.wrap), '-segment_format', 'mpegts', '-reset_timestamps', '1',
            '-segment_list', str(self.ring_dir / LIST), '-segment_list_type', 'csv', '-segment_list_size', '0',
            str(self.ring_dir / 'r%02d.ts')]

    def start_ring(self):
        self.ring_dir.mkdir(parents=True, exist_ok=True)
        cmd = self.ring_command()
        asked = self.clock()
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=open(self.dir / 'ring-ffmpeg.txt', 'w', encoding='utf-8',
                                                     newline='\n'))
        except OSError as e:
            self.moments['ring'] = {'off': 'the ring could not start: %s' % e}
            self.write_moments()
            return
        first = None
        end = asked + 10.0
        while self.clock() < end and self.proc.poll() is None:
            if (self.ring_dir / 'r00.ts').exists():
                first = self.clock()
                break
            self.sleep(0.05)
        t0 = first if first is not None else asked
        self.moments['ring'] = {'t0': round(t0, 3), 'asked': round(asked, 3), 'segment_s': self.segment_s,
                                'wrap': self.wrap, 'fps': self.fps, 'crf': self.crf, 'size': self.size,
                                'source': 'a test pattern' if self.testsrc else 'the screen %s' % (self.display or ':0'),
                                't0_from': 'the first segment file' if first is not None else 'the start asked',
                                'closed': None}
        write_json(self.dir / START, dict(self.moments['ring'], command=cmd))
        self.write_moments()

    def close_ring(self, why):
        if not self.proc or self.moments['ring'].get('closed'):
            return
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            end = self.clock() + CLOSE_WAIT_S
            while self.proc.poll() is None and self.clock() < end:
                self.sleep(0.1)
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=10)
                why += '; ffmpeg did not end in %d s and was ended hard' % CLOSE_WAIT_S
        self.moments['ring']['closed'] = round(self.clock(), 3)
        self.moments['ring']['closed_why'] = why
        self.write_moments()

    # ---- the keep
    def segments_now(self):
        ring = self.moments.get('ring') or {}
        if 't0' not in ring:
            return []
        t0 = ring['t0']
        running = not ring.get('closed')
        return [(t0 + s, t0 + e, p) for s, e, p in ring_segments(self.ring_dir, running=running)]

    def keep_pending(self, final=False):
        if not self.pending:
            return
        segs = self.segments_now()
        newest = segs[-1][1] if segs else None
        left = []
        for ev in self.pending:
            due = ev['t'] + self.after
            if not final and (newest is None or newest < due):
                left.append(ev)
                continue
            want = [s for s in segs if s[1] > ev['t'] - self.before and s[0] < due]
            if not want:
                continue
            slot = SLOTS[1] if self.keep.get('newest') == SLOTS[0] else SLOTS[0]
            folder = self.dir / slot
            folder.mkdir(exist_ok=True)
            rows = []
            for i, (s, e, p) in enumerate(want):
                name = 'k%02d.ts' % i
                with open(p, 'rb') as src, open(folder / name, 'wb') as dst:
                    dst.write(src.read())
                rows.append({'file': '%s/%s' % (slot, name), 'start': round(s, 3), 'end': round(e, 3)})
            self.keep['slots'][slot] = {'stall_line': ev['line'], 'stall_t': ev['t'], 'made': round(self.clock(), 3),
                                        'segments': rows}
            self.keep['newest'] = slot
            write_json(self.dir / KEEP, self.keep)
        self.pending = left

    # ---- the console
    def read_console(self):
        path = self.run / 'awctl' / 'console.log'
        try:
            with open(path, 'rb') as f:
                size = os.fstat(f.fileno()).st_size
                if size < self.at:
                    self.at, self.rest = 0, b''
                f.seek(self.at)
                got = f.read(1 << 20)
        except OSError:
            return
        self.at += len(got)
        data = self.rest + got
        cut_at = data.rfind(b'\n') + 1
        self.rest = data[cut_at:]
        now = round(self.clock(), 3)
        changed = False
        for raw in split_lines(data[:cut_at].decode('latin-1')):
            for ev in self.reader.feed(raw):
                changed = True
                if ev == 'first-stall':
                    f = self.reader.firsts[self.reader.stretch]
                    row = {'line': f['line'], 't': now, 'kind': f['kind'], 'loc': f['loc'], 'text': f['text']}
                    self.moments['first_stalls'] = (self.moments['first_stalls'] + [row])[-FIRST_KEPT:]
                    if self.ring_on:
                        self.pending.append(row)
                elif ev == 'step-failed':
                    s = self.reader.failed_steps[-1]
                    self.moments['failed_step'] = {'line': s['line'], 't': now, 'text': s['text'], 'loc': s['loc']}
                elif ev == 'ended-failed':
                    e = self.reader.ends[-1]
                    if self.moments['final'] is None:
                        s = self.moments.get('failed_step')
                        self.moments['final'] = dict(s, **{'from': 'the failing step line'}) if s else \
                            {'line': e['line'], 't': now, 'text': e['text'], 'from': 'the failing end line'}
                        self.close_at = self.moments['final']['t'] + self.after
        if changed:
            self.write_moments()

    def look_videos(self):
        shots = self.run / 'shots'
        try:
            names = [p.stem for p in shots.glob('*.mp4') if not p.name.startswith('failure-')]
        except OSError:
            return
        new = [n for n in names if n not in self.moments['videos']]
        if new:
            for n in new:
                self.moments['videos'][n] = round(self.clock() - self.poll / 2, 3)
            self.write_moments()

    def check_stop(self):
        if self.stopped is not None:
            return
        path = self.dir / STOP
        try:
            parts = path.read_text(encoding='utf-8').split()
        except OSError:
            return
        now = self.clock()
        try:
            t = float(parts[0])
        except (IndexError, ValueError):
            t = now
        word = parts[1] if len(parts) > 1 else 'FAIL'
        alive = (parts[2] if len(parts) > 2 else 'alive') == 'alive'
        self.stopped = {'t': round(t, 3), 'result': word, 'game': 'alive' if alive else 'gone'}
        self.moments['stop'] = self.stopped
        if word == 'FAIL' and self.moments['final'] is None:
            self.moments['final'] = {'t': round(t, 3), 'from': 'the probe\'s stop', 'text': 'the session stopped: FAIL'}
        if word == 'FAIL' and alive:
            due = (self.moments['final']['t'] + self.after) if self.moments['final'] else now
            self.close_at = min(self.close_at, due) if self.close_at else due
        else:
            self.close_at = now
        self.write_moments()

    def write_moments(self):
        write_json(self.dir / MOMENTS, self.moments)

    def loop(self, limit_s=None):
        if self.ring_on:
            self.start_ring()
        else:
            self.moments['ring'] = {'off': 'no rolling buffer asked (the run has its whole-run video or none)'}
        self.write_moments()
        ends = self.clock() + limit_s if limit_s else None
        while True:
            self.read_console()
            self.look_videos()
            self.check_stop()
            if self.ring_on and self.proc is not None:
                self.keep_pending()
                if self.close_at is not None and self.clock() >= self.close_at:
                    self.close_ring('%s s after the failure' % fmt(self.after) if self.moments['final'] and
                                    (not self.stopped or self.stopped['result'] == 'FAIL') else 'the run passed or ended')
                    self.keep_pending(final=True)
                if self.proc.poll() is not None and not self.moments['ring'].get('closed'):
                    self.moments['ring']['closed'] = round(self.clock(), 3)
                    self.moments['ring']['closed_why'] = 'ffmpeg ended by itself (exit %s)' % self.proc.returncode
                    self.keep_pending(final=True)
                    self.write_moments()
            ring_done = not (self.ring_on and self.proc is not None) or self.moments['ring'].get('closed')
            if self.stopped is not None and ring_done and not self.pending:
                break
            if ends and self.clock() > ends:
                self.close_ring('the watcher\'s time ran out')
                break
            self.sleep(self.poll)
        self.write_moments()
        return 0


# ----------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description='The failure clips of a test session (docs/FAILURE_CLIPS.md)')
    sub = ap.add_subparsers(dest='command', required=True)
    w = sub.add_parser('watch', help='follow a running session (inside its container)')
    w.add_argument('--run', required=True, type=Path, help='the session\'s folder (the probe\'s R)')
    w.add_argument('--ring', action='store_true', help='record the screen into the rolling buffer')
    w.add_argument('--display', help='the X display to record (:N)')
    w.add_argument('--testsrc', help='an ffmpeg lavfi test pattern in place of the screen (a dry run)')
    w.add_argument('--fps', type=int, default=FPS)
    w.add_argument('--crf', type=int, default=CRF)
    w.add_argument('--segment', type=int, default=SEGMENT_S, help='seconds of one segment of the ring (5)')
    w.add_argument('--wrap', type=int, default=WRAP, help='segments in the ring (12)')
    w.add_argument('--before', type=float, default=BEFORE_S)
    w.add_argument('--after', type=float, default=AFTER_S)
    w.add_argument('--limit', type=float, default=0, help='end after this many seconds (tests); 0 = at the stop')
    c = sub.add_parser('cut', help='the clips and the notice of a failed run')
    c.add_argument('--run', required=True, type=Path)
    c.add_argument('--result', default='', help='the run\'s result line')
    c.add_argument('--run-id', default='', help='the run\'s id for the Toolkit links (default: trail.json or the folder)')
    c.add_argument('--macros', type=Path, help='a folder of the macros (default: the run\'s awctl/awdbg copy)')
    c.add_argument('--before', type=float, default=BEFORE_S)
    c.add_argument('--after', type=float, default=AFTER_S)
    t = sub.add_parser('text', help='the text of a notice again')
    t.add_argument('notice', type=Path)
    o = sub.add_parser('options', help='the retry options of a run of a library entry (JSON, for the harness)')
    o.add_argument('entry', help='the macro library entry the run plays')
    o.add_argument('--again-saves', default='', help='the saves folder the run was started from (an entry that starts '
                   'from a save)')
    o.add_argument('--root', type=Path, help='the tree (default: this one)')
    o.add_argument('--library', type=Path, help='another folder of entries in place of the tree\'s tests/macros')
    o.add_argument('--how', default='', help='where a retry is started (default: the Toolkit run page\'s button)')
    a = ap.parse_args(argv)
    if a.command == 'options':
        try:
            doc = plan_retries(a.entry, a.again_saves or None, a.root, a.how or None, a.library)
        except (ValueError, ImportError, OSError) as e:
            print(json.dumps({'error': one_line(e, 300)}))
            return 2
        print(json.dumps(doc, ensure_ascii=False))
        return 0
    if a.command == 'watch':
        if a.ring and not (a.display or a.testsrc):
            ap.error('--ring needs --display or --testsrc')
        if a.segment < 1 or a.wrap < 3 or a.wrap * a.segment < a.before + a.after + 2 * a.segment:
            ap.error('the ring (--wrap x --segment s) must hold the window (--before + --after) and two segments more')
        return Watcher(a.run, ring=a.ring, display=a.display, testsrc=a.testsrc, fps=a.fps, crf=a.crf,
                       segment_s=a.segment, wrap=a.wrap, before=a.before, after=a.after).loop(a.limit or None)
    if a.command == 'cut':
        notice = run_cut(a.run, a.result, a.run_id or None, a.macros, a.before, a.after)
        print(summary(notice))
        return 0
    doc = read_json(a.notice)
    if not doc or doc.get('format') != FORMATS[NOTICE]:
        print('not a failure notice: %s' % a.notice)
        return 2
    sys.stdout.write(notice_text(doc))
    return 0


if __name__ == '__main__':
    sys.exit(main())
