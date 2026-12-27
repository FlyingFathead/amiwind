#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The walked evidence of the saved routes, span by span (GOTO-VALIDATED-ROUTE-RECOVERY-77): what the player actually
walked between two points a walk credited, read from the runs' own logs, BEFORE any whole-route verdict. The walk
records (walks.txt) stay the authority on a whole route: a route is verified only when a walk passed it whole. This
reader keeps what a failed or partial walk still shows: the good stretch before the failure, each stretch with its own
footsteps, direction and conditions, so a later network can reuse a stretch that was walked, and only that stretch.

    python3 tools/route_spans.py SAVED RUN_OR_FOLDER [...] [--out FILE.json] [--samples]

SAVED is the inbox's saved/ folder (index.txt and the .awpoint files); each RUN_OR_FOLDER is a run's folder (its
logs/console.log, or awctl/console.log) or a folder holding runs. What a run gives:

  - its walks: each `goto: route "T": N points from waypoints/STEM.awpoint: points A to B of its N ... file BYTES
    bytes, fnv1a HASH` line to its `goto: done:` line, matched to the route of SAVED whose file is STEM.awpoint, and to
    the bytes that file holds now by its byte count and FNV-1a (another revision is kept apart: its spans never count
    for the file as it is now);
  - its footsteps: the trail's rows (`wmap: ` lines, the rows of logs/writemap/NAME.csv: a point every 64 engine units
    moved or every 2 s, each with its global X Y Z outdoors) and the place each goto line ends with (`at map M,
    Exterior, ..., global X Y Z`), in the order the log holds them;
  - its credits: each `goto: waypoint: point K of N reached` line, at the place it was said.

A SPAN is the footsteps from the credit of one point to the credit of the next in the walk's own order (point K to
K+1 forward, K to K-1 walked backwards): the actual way walked, never the drawn line between the two points. Its
direction is its own: a forward span never stands for the reverse. It is CONTINUOUS when nothing broke the footsteps
between its two credits, else UNCERTAIN, with each break named:
  - load: a map load with no `goto: map border: A to B by the engine's handoff, the player's place kept` line (a world
    seam whose handoff kept the place is continuous), or a handoff that moved him more than SEAM_KEPT;
  - jump: two footsteps more than JUMP_UNITS apart on the level (a teleport, a placement, a lost stretch);
  - gap: more than GAP_SECONDS between two trail rows and more than a trail step moved over it (rows missing; a long
    frame or a load where he stood still hides nothing);
  - transition: from outdoors to a room or between rooms (a door, a travel: explicit, never a walk);
  - trail: the trail switched off or on inside the walk;
  - intervention: a session step between the walk's start and its done line that is no part of walking (the setup
    before the walk, its dbg tp to the first point, never counts).
Its GRADE: validated (continuous, unassisted: the run declared no help), assisted (continuous, with the help the
session declared before the walk: god mode, the fight helper), or uncertain. A failure at point N leaves the spans up
to the credit of N-1; the footsteps after the last credit are the FAILED APPROACH to N, kept with the failure's words
and never a span. A failed FIND after the last point leaves every span. A run read twice (the same session report:
job, tag and start stamp, or the same folder) adds nothing: it is counted as a duplicate.

WHAT THE FOOTSTEPS ARE: the samples above, at most 256 original units apart while the player moves (TRAIL_STEP 64
engine units, aw_route.c), with the goto lines' places between them. What he walked between two samples is not
recorded: a span is the polyline through its samples, and its largest step between samples (max_step) says how coarse
it is. A finer track needs a replay with a finer trail (engine work, not done here).

The output (--out, format aw-route-spans-1): every run (its key, start stamp, build, engine, help), every walk (route,
file, bytes, FNV-1a, revision, range, outcome, credits, eligible_through, its spans and its failed approach) and the
summary. Each span keeps where the player stood at its end credit (stood: his origin, global units) apart from the
drawn point (drawn: the file's height is only a hint), the surface the credit names (GROUND, WADING) and the travel
mode of its walk lines (running, walking). Without --out the report is printed alone. Exit 0 read; 2 no run.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import awpoint  # noqa: E402
import waypoint_index  # noqa: E402

FORMAT = 'aw-route-spans-1'
CONSOLE_LOGS = ('logs/console.log', 'awctl/console.log')
TRAIL_UNITS = 256.0        # the trail's point every 64 engine units moved (aw_route.c TRAIL_STEP), in original units
JUMP_UNITS = 2 * TRAIL_UNITS   # two footsteps farther apart on the level than this: a jump (no walk between them)
GAP_SECONDS = 6.0          # three times the trail's 2 s point (aw_route.c TRAIL_EVERY): samples missing
SEAM_KEPT = 128            # a handoff that kept the place within this (the line's own figure): a continuous seam
HELP = (('dbg god on', 'god mode'), ('dbg fightallhostiles on', 'the fight helper'))   # declared before a walk
TRAIL_FIELDS = ('kind', 't', 'game_time', 'map', 'type', 'cell', 'gx', 'gy', 'gz', 'lx', 'ly', 'lz', 'facing', 'tilt',
                'detail')

START = re.compile(r'^goto: route "(?P<title>[^"]*)": (?P<count>\d+) points from waypoints/(?P<stem>[A-Za-z0-9_-]+)'
                   r'\.awpoint: points (?P<a>\d+) to (?P<b>\d+) of its (?P<n>\d+)')
FILE = re.compile(r'\bfile (?P<bytes>\d+) bytes, fnv1a (?P<fnv>[0-9a-f]{8})\b')
CREDIT = re.compile(r'^goto: waypoint: point (?P<k>\d+) of (?P<n>\d+) reached\b')
DONE = re.compile(r'^goto: done: (?P<outcome>reached|failed)\b')
DONE_POINT = re.compile(r'\(waypoint (?P<k>\d+) of (?P<n>\d+)\)')
FAILED_AT = re.compile(r'\bfrom (?P<k>\d+) or resume walks on from there\b')
FIND_FOUND = re.compile(r'^goto: find: found: ')
FIND_FAILED = re.compile(r'^goto: find: (?:FAILED|REFUSED): ')
BORDER = re.compile(r"^goto: map border: (?P<a>\S+) to (?P<b>\S+) by the engine's handoff, the player's place kept "
                    r"\((?P<d>\d+) from where he stood\)")
LOAD = re.compile(r'^Loading AmiWind [^:]*: (?P<map>[^\s.]+)\.\.\.')
PLACE = re.compile(r'\bmap (?P<map>[^\s,]+), (?P<where>Exterior|Interior)\b(?P<rest>[^;]*)')
GLOBAL = re.compile(r'\bglobal (-?\d+) (-?\d+) (-?\d+)')
LOCAL = re.compile(r'\blocal (-?\d+) (-?\d+) (-?\d+)')
DRAWN = re.compile(r'\breached: point (-?\d+) (-?\d+) (-?\d+)\b')
SURFACE = re.compile(r'\bit, (?P<s>[A-Z]{3,})\b')
MODE = re.compile(r'^goto: walk \((?P<mode>[a-z]+)\)')
GOTO_STEP = re.compile(r'^cmd\s+dbg\s+goto\s+waypoint\s+(?P<stem>\S+?)(?:\.awpoint)?(?:\s|$)', re.I)
DONE_WAIT = 'goto: done'


def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


# ---- a run ----

def console_of(run):
    """The console log of the run folder RUN (CONSOLE_LOGS, the first there), or None."""
    for name in CONSOLE_LOGS:
        p = Path(run) / name
        if p.is_file():
            return p
    return None


def find_runs(paths):
    """The run folders of PATHS: each one that holds a console log, or the folders under it that do."""
    out = []
    for p in paths:
        p = Path(p)
        if console_of(p):
            out.append(p)
            continue
        if not p.is_dir():
            continue
        found = set()
        for name in CONSOLE_LOGS:
            for log in sorted(p.rglob(Path(name).name)):
                run = log.parent.parent
                if log.parent.name == Path(name).parent.name and run not in found and console_of(run) == log:
                    found.add(run)
        out.extend(sorted(found))
    return out


def run_info(run):
    """{key, name, build, engine, help, steps}: the session report's identity (job, tag and start stamp; the folder
    when there is no report), the build its image came from and the engine's SHA-256, the help the session declared
    before its walks (HELP), and its script's steps [(line, text)]."""
    run = Path(run)
    try:
        rep = json.loads((run / 'SESSION-REPORT.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        rep = {}
    ident = [rep.get('job'), rep.get('tag'), rep.get('stamp_start')]
    key = hashlib.sha256(('|'.join(str(v) for v in ident) if all(ident) else str(run.resolve())).encode()).hexdigest()
    image = str(rep.get('image') or '')
    parts = image.replace('\\', '/').split('/')
    build = parts[parts.index('build') + 1] if 'build' in parts and parts.index('build') + 1 < len(parts) else ''
    try:
        script = (run / 'script.txt').read_text(encoding='latin-1').split('\n')
    except OSError:
        script = []
    steps, skip = [], 0
    for i, raw in enumerate(script):
        line = raw.strip()
        if skip:
            skip -= 1
            continue
        m = re.match(r'^awpoint\s+\S+\s+(\d+)\s*$', line)
        if m:
            skip = int(m.group(1))
            continue
        if line and not line.startswith('#'):
            steps.append((i + 1, line))
    help_ = []
    for _, line in steps:
        if GOTO_STEP.match(line):
            break
        for words, name in HELP:
            if line.lower().startswith('cmd ' + words) and name not in help_:
                help_.append(name)
    return {'key': key[:16], 'name': '%s/%s' % (run.parent.name, run.name), 'started': rep.get('stamp_start'),
            'build': build, 'engine': str(rep.get('engine_sha256') or '')[:16], 'help': help_, 'steps': steps}


def interventions(steps, stem):
    """The session steps between the walk of STEM's goto step and the step that waits for its done line that are no
    part of the walk (anything but waiting, marking and the trail's own switch): [text]."""
    out, inside = [], False
    for _, line in steps:
        if not inside:
            m = GOTO_STEP.match(line)
            inside = bool(m) and m.group('stem').lower() == stem.lower()
            continue
        if line.startswith(('saw ', 'waitfor ')) and DONE_WAIT in line:
            break
        word = line.split(None, 1)[0].lower()
        if word in ('wait', 'mark', 'until', 'saw', 'waitfor', 'shot', 'rec'):
            continue
        out.append(line[:80])
    return out


def place_of(text):
    """(map, 'Exterior'|'Interior', (x, y, z)) of the last place TEXT names (global units outdoors, the room's local
    units in a room), or None."""
    got = None
    for m in PLACE.finditer(text):
        rest = m.group('rest')
        g = GLOBAL.search(rest) if m.group('where') == 'Exterior' else LOCAL.search(rest)
        if g:
            got = (m.group('map'), m.group('where'), tuple(int(v) for v in g.groups()))
    return got


def trail_row(text):
    """A trail row (the CSV's fields, TRAIL_FIELDS) as a dict, or None."""
    try:
        row = next(csv.reader([text]))
    except (csv.Error, StopIteration):
        return None
    if len(row) < len(TRAIL_FIELDS) - 1:
        return None
    return dict(zip(TRAIL_FIELDS, row + [''] * (len(TRAIL_FIELDS) - len(row))))


def row_sample(row, n):
    """The footstep of a trail ROW (line N), or None (no place)."""
    where = row.get('type') or ''
    try:
        if where == 'Exterior':
            pos = (int(row['gx']), int(row['gy']), int(row['gz']))
        elif where == 'Interior':
            pos = (int(row['lx']), int(row['ly']), int(row['lz']))
        else:
            return None
        t = float(row['t'])
    except (KeyError, ValueError):
        return None
    return {'n': n, 'kind': row.get('kind') or '', 't': t, 'map': row.get('map') or '', 'where': where, 'pos': pos}


def read_console(lines):
    """The events of a console log's LINES in order: [(n, kind, data)], KIND one of start, credit, done, find, border,
    load, sample, trail-on, trail-off."""
    out = []
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip('\r\n')
        if line.startswith('wmap: '):
            row = trail_row(line[6:])
            if row is None:
                continue
            if row['kind'] == 'on':
                out.append((n, 'trail-on', None))
            elif row['kind'] == 'off':
                out.append((n, 'trail-off', None))
            s = row_sample(row, n)
            if s:
                out.append((n, 'sample', s))
            continue
        m = LOAD.match(line)
        if m:
            out.append((n, 'load', m.group('map')))
            continue
        if not line.startswith('goto: '):
            continue
        m = START.match(line)
        if m:
            f = FILE.search(line)
            out.append((n, 'start', {'title': m.group('title'), 'stem': m.group('stem'), 'a': int(m.group('a')),
                                     'b': int(m.group('b')), 'n': int(m.group('n')),
                                     'bytes': int(f.group('bytes')) if f else None,
                                     'fnv1a': f.group('fnv') if f else None}))
            continue
        place = place_of(line)
        sample = {'n': n, 'kind': 'goto', 't': None, 'map': place[0], 'where': place[1], 'pos': place[2]} \
            if place else None
        m = BORDER.match(line)
        if m:
            out.append((n, 'border', {'from': m.group('a'), 'to': m.group('b'), 'kept': int(m.group('d'))}))
        m = MODE.match(line)
        if m:
            out.append((n, 'mode', m.group('mode')))
        m = CREDIT.match(line)
        if m:
            drawn, surface = DRAWN.search(line), SURFACE.search(line)
            out.append((n, 'credit', {'k': int(m.group('k')), 'n': int(m.group('n')), 'sample': sample,
                                      'drawn': [int(v) for v in drawn.groups()] if drawn else None,
                                      'surface': surface.group('s') if surface else None}))
        elif DONE.match(line):
            k = DONE_POINT.search(line) or FAILED_AT.search(line)
            drawn, surface = DRAWN.search(line), SURFACE.search(line)
            out.append((n, 'done', {'outcome': DONE.match(line).group('outcome'), 'point': int(k.group('k')) if k
                                    else None, 'text': line[len('goto: done: '):][:300], 'sample': sample,
                                    'drawn': [int(v) for v in drawn.groups()] if drawn else None,
                                    'surface': surface.group('s') if surface else None}))
        elif FIND_FOUND.match(line) or FIND_FAILED.match(line):
            out.append((n, 'find', {'found': bool(FIND_FOUND.match(line)), 'text': line[len('goto: find: '):][:200]}))
        if sample and not CREDIT.match(line) and not DONE.match(line):
            out.append((n, 'sample', sample))
    return out


def breaks(a, b, between):
    """[reason] of what broke the footsteps from sample A to sample B (BETWEEN: the events between them)."""
    out = []
    loads = [d for _, k, d in between if k == 'load']             # a load no handoff line confirmed (seams())
    borders = [d for _, k, d in between if k == 'border']
    if any(k == 'trail-off' or k == 'trail-on' for _, k, _ in between):
        out.append('trail')
    if a['where'] != b['where'] or (a['where'] == 'Interior' and a['map'] != b['map']):
        out.append('transition')
        return out
    kept = [d for d in borders if d['kept'] <= SEAM_KEPT] + [d for _, k, d in between if k == 'seam-load']
    if loads or any(d['kept'] > SEAM_KEPT for d in borders) or (a['map'] != b['map'] and not kept):
        out.append('load')
    if level(a['pos'], b['pos']) > JUMP_UNITS:
        out.append('jump')
    return out


def seams(events):
    """EVENTS with each load that the engine's handoff line confirmed (the next border line before another load, the
    place kept within SEAM_KEPT) marked 'seam-load': a world seam crossed, not a break."""
    out = list(events)
    for i, (n, kind, data) in enumerate(out):
        if kind != 'load':
            continue
        for m, kind2, data2 in out[i + 1:]:
            if kind2 == 'load':
                break
            if kind2 == 'border':
                if data2['kept'] <= SEAM_KEPT:
                    out[i] = (n, 'seam-load', data)
                break
    return out


def walks_of(events):
    """[(start event data, [events of the walk up to its done line, the done included])] of a console's EVENTS."""
    out, cur = [], None
    for ev in events:
        n, kind, data = ev
        if kind == 'start':
            if cur:
                out.append(cur)
            cur = (dict(data, line=n), [])
            continue
        if cur is None:
            continue
        cur[1].append(ev)
        if kind == 'done':
            out.append(cur)
            cur = None
    if cur:
        out.append(cur)
    return out


def path_of(samples):
    return [list(s['pos']) for s in samples]


def span_length(samples):
    return sum(level(a['pos'], b['pos']) for a, b in zip(samples, samples[1:]))


def walk_record(start, events, info, routes):
    """One walk: its route, revision, credits, spans and failed approach."""
    stem = start['stem']
    route = routes.get(stem)
    revision = 'unknown route'
    if route:
        revision = 'current' if (route['bytes'], route['fnv1a']) == (start['bytes'], start['fnv1a']) else 'other'
    forward = start['b'] >= start['a']
    helped = list(info['help'])
    stepped = interventions(info['steps'], stem)
    seq = []          # the footsteps in order, each credit a footstep marked with its point
    credits, done, find = [], None, None
    pending = []      # events since the last footstep
    for n, kind, data in seams(events):
        if kind in ('sample', 'credit', 'done'):
            s = data if kind == 'sample' else data.get('sample')
            k = None
            if kind == 'credit':
                k = data['k']
            if kind == 'done':
                done = data
                if data['outcome'] == 'reached' and data['point'] and (not credits or credits[-1] != data['point']):
                    k = data['point']           # the last point: credited by the done line, not a line of its own
            if k is not None:
                credits.append(k)
            if s:
                seq.append((dict(s, credit=k, drawn=data.get('drawn') if k is not None else None,
                                 surface=data.get('surface') if k is not None else None), pending))
                pending = []
            elif k is not None:
                seq.append((None, pending + [(n, 'credit-unplaced', k)]))
                pending = []
        elif kind == 'find':
            find = data
        else:
            pending.append((n, kind, data))
    spans, last, run_of = [], None, []
    reasons, last_row, modes = [], None, []
    for s, between in seq:
        modes += [d for _, k, d in between if k == 'mode' and d not in modes]
        if s is None:
            reasons.append('credit without a place')
            continue
        if run_of:
            reasons += breaks(run_of[-1], s, between)
        if s['t'] is not None:
            # the trail's own rows come at least every 2 s; a longer pause (a long frame, a load) hides no walking
            # unless he moved more than a trail step since the place said last (a row or a goto line)
            if last_row is not None and s['t'] - last_row['t'] > GAP_SECONDS and run_of and \
                    level(run_of[-1]['pos'], s['pos']) > TRAIL_UNITS:
                reasons.append('gap')
            last_row = s
        run_of.append(s)
        if s['credit'] is None:
            continue
        if last is not None:
            why = sorted(set(reasons + (['intervention'] if stepped else [])))
            pts = run_of
            grade = 'uncertain' if why else ('assisted' if helped else 'validated')
            step = max((level(a['pos'], b['pos']) for a, b in zip(pts, pts[1:])), default=0.0)
            spans.append({'from': last, 'to': s['credit'], 'direction': 'forward' if s['credit'] > last else
                          'reverse', 'grade': grade, 'breaks': why, 'map': pts[0]['map'], 'where': pts[0]['where'],
                          'lines': [pts[0]['n'], pts[-1]['n']], 'samples': len(pts),
                          'length': round(span_length(pts), 1), 'max_step': round(step, 1), 'path': path_of(pts),
                          'help': helped, 'mode': modes, 'stood': list(s['pos']), 'drawn': s.get('drawn'),
                          'surface': s.get('surface')})
        last, run_of, reasons, modes = s['credit'], [s], [], []
    failed = None
    if done and done['outcome'] == 'failed':
        approach = run_of
        failed = {'point': done['point'], 'text': done['text'], 'from': last,
                  'lines': [approach[0]['n'], approach[-1]['n']] if approach else None,
                  'samples': len(approach), 'length': round(span_length(approach), 1) if approach else 0.0,
                  'end': list(approach[-1]['pos']) if approach else None,
                  'end_map': approach[-1]['map'] if approach else None, 'path': path_of(approach)}
    through = None
    order = range(start['a'], start['b'] + 1) if forward else range(start['a'], start['b'] - 1, -1)
    got = set(credits)
    for k in order:
        if k not in got:
            break
        through = k
    return {'route': route['id'] if route else None, 'file': stem + awpoint.EXT, 'title': start['title'],
            'bytes': start['bytes'], 'fnv1a': start['fnv1a'], 'revision': revision, 'range': [start['a'], start['b']],
            'of': start['n'], 'direction': 'forward' if forward else 'reverse', 'line': start['line'],
            'outcome': done['outcome'] if done else 'unfinished', 'failed_point': done['point'] if done and
            done['outcome'] == 'failed' else None, 'find': None if find is None else ('found' if find['found'] else
                                                                                       'failed'),
            'credits': credits, 'eligible_through': through, 'interventions': stepped, 'help': helped,
            'spans': spans, 'failed_approach': failed}


def saved_routes(saved):
    """{stem: {id, file, bytes, fnv1a, points}} of every line of SAVED's index whose file is there."""
    out = {}
    for r in waypoint_index.read(saved):
        p = Path(saved) / r['file']
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        try:
            pts = [list(x) for x in awpoint.read(raw).points]
        except awpoint.AwpointError:
            pts = None
        out[r['file'][:-len(awpoint.EXT)]] = {'id': r['id'], 'file': r['file'], 'bytes': len(raw),
                                              'fnv1a': '%08x' % awpoint.fnv1a(raw), 'points': pts}
    return out


def read_runs(saved, paths):
    """(runs, walks, notes): every run of PATHS read once (a second read of the same run is a duplicate)."""
    routes = saved_routes(saved)
    runs, walks, notes, seen = [], [], [], {}
    for run in find_runs(paths):
        info = run_info(run)
        if info['key'] in seen:
            notes.append('%s: the same run as %s (its session report): a duplicate, nothing added' % (
                info['name'], seen[info['key']]))
            runs.append(dict({k: v for k, v in info.items() if k != 'steps'}, duplicate_of=seen[info['key']]))
            continue
        seen[info['key']] = info['name']
        log = console_of(run)
        lines = log.read_text(encoding='latin-1').split('\n')
        got = walks_of(read_console(lines))
        if not got:
            notes.append('%s: no waypoint walk in its console log' % info['name'])
        runs.append(dict({k: v for k, v in info.items() if k != 'steps'}, duplicate_of=None, walks=len(got)))
        for start, events in got:
            w = walk_record(start, events, info, routes)
            w['run'] = info['name']
            w['run_key'] = info['key']
            w['started'] = info['started']
            w['build'] = info['build']
            w['engine'] = info['engine']
            walks.append(w)
    return runs, walks, notes


def summary(walks):
    """Per route: {id: {walks, credited (the most points one walk credited in order), spans by grade and direction,
    failed approaches}}."""
    out = {}
    for w in walks:
        rid = w['route'] or w['file']
        s = out.setdefault(rid, {'walks': 0, 'current': 0, 'passed': 0, 'failed': 0, 'eligible_through': [],
                                 'validated': 0, 'assisted': 0, 'uncertain': 0, 'reverse': 0, 'failed_at': []})
        s['walks'] += 1
        s['current'] += w['revision'] == 'current'
        s['passed' if w['outcome'] == 'reached' else 'failed'] += 1
        s['eligible_through'].append(w['eligible_through'])
        if w['failed_point']:
            s['failed_at'].append(w['failed_point'])
        for sp in w['spans']:
            s[sp['grade']] += 1
            s['reverse'] += sp['direction'] == 'reverse'
    return out


def to_json(saved, runs, walks, notes, samples=True):
    if not samples:
        walks = [dict(w, spans=[{k: v for k, v in sp.items() if k != 'path'} for sp in w['spans']],
                      failed_approach=None if not w['failed_approach'] else
                      {k: v for k, v in w['failed_approach'].items() if k != 'path'}) for w in walks]
    return {'format': FORMAT, 'saved': str(saved), 'trail_units': TRAIL_UNITS, 'jump_units': JUMP_UNITS,
            'gap_seconds': GAP_SECONDS, 'runs': runs, 'walks': walks, 'notes': notes, 'summary': summary(walks)}


def report_lines(runs, walks, notes):
    s = summary(walks)
    lines = ['# route spans: %d run(s) read (%d duplicate), %d walk(s), %d span(s): %d validated, %d assisted, '
             '%d uncertain; %d failed approach(es)' % (
                 sum(1 for r in runs if not r.get('duplicate_of')), sum(1 for r in runs if r.get('duplicate_of')),
                 len(walks), sum(len(w['spans']) for w in walks),
                 sum(x['validated'] for x in s.values()), sum(x['assisted'] for x in s.values()),
                 sum(x['uncertain'] for x in s.values()), sum(1 for w in walks if w['failed_approach']))]
    for w in walks:
        why = sorted({b for sp in w['spans'] for b in sp['breaks']})
        lines.append('%s %s %s %s: %s%s; credited %s, eligible through %s; spans %d (%s)%s%s' % (
            w['route'] or '-', w['file'], w['run'], w['revision'], w['outcome'],
            ' at point %s' % w['failed_point'] if w['failed_point'] else '',
            '%d point(s)' % len(w['credits']), w['eligible_through'], len(w['spans']),
            ', '.join('%s %d' % (g, sum(1 for sp in w['spans'] if sp['grade'] == g))
                      for g in ('validated', 'assisted', 'uncertain') if any(sp['grade'] == g for sp in w['spans']))
            or 'none', '; breaks: ' + ', '.join(why) if why else '',
            '; help: ' + ', '.join(w['help']) if w['help'] else ''))
    lines += ['# ' + n for n in notes]
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('saved', help='the folder of saved routes and their index.txt')
    ap.add_argument('runs', nargs='+', help='run folders, or folders holding runs')
    ap.add_argument('--out', help='write the spans (format %s) into this file' % FORMAT)
    ap.add_argument('--samples', action='store_true', help='keep every span\'s footsteps in the file (else counts)')
    a = ap.parse_args(argv)
    try:
        runs, walks, notes = read_runs(a.saved, a.runs)
    except (OSError, ValueError) as error:
        print('route_spans: %s' % error, file=sys.stderr)
        return 2
    if not runs:
        print('route_spans: no run (no console log) in %s' % ', '.join(a.runs), file=sys.stderr)
        return 2
    if a.out:
        Path(a.out).write_text(json.dumps(to_json(a.saved, runs, walks, notes, a.samples), indent=1) + '\n',
                               encoding='utf-8', newline='\n')
    print('\n'.join(report_lines(runs, walks, notes)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
