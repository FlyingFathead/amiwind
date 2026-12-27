#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Which walked samples feed the recovery's network (GOTO-VALIDATED-ROUTE-RECOVERY-77, docs/ROUTE_RECOVERY.md): the
places the player walked through on the stretches a validated walk passed, by exterior cell, with their counts and
sizes. The host side only: the selection, made on the build host from the walked evidence; the file the game reads
is written to the engine's own layout from this selection.

    python3 tools/route_samples.py select SPANS [--out FILE]   SPANS: tools/route_spans.py --out ... --samples
    python3 tools/route_samples.py near SELECTION X Y Z [--owed X Y Z] [--radius R] [--most N]

WHAT IS KEPT. Per walk of the spans file (the current revision of its route), each run of its VALIDATED spans of one
leg each that follow one another in one direction is a STRETCH: its route, the points it runs from and to, its
direction, the walked conditions of its spans (CONDITIONS: running, walking, wading, swimming), and its SAMPLES: the
player's walked places (the trail's global X and Y and the origin's Z, original units), in the walk's order, at least
SPACING (64) apart on the level, each point a span credited kept as it was walked (a MARK: the point's number, its
sample, the conditions of the span that ends there). The walk's first span loses the samples within 64 units of where
the session placed the player (setup, not walking) and its first point's mark. One walk per leg and direction: the
newest walk that passed it; an older one's span there ends its stretch. ASSISTED spans (god mode, the fight helper)
make stretches the same way, kept apart and never in the network; uncertain spans make none.

BY CELL. A PIECE is a stretch's run of samples inside one exterior cell (8192 units, floor division), with the sample
before it and the one after it so that a stretch is followed across a cell border from either side. The counts per
cell (stretches, pieces, samples) and the bytes of the samples at SAMPLE_BYTES (6: three 16-bit numbers, the page's
figure) are given for the whole island, the busiest cell and the busiest block of three by three cells round one
(what the game would read round the player); the bytes of the tables beside the samples follow from the counts once
the engine's layout is fixed.

THE SELECTION FILE (--out, format FORMAT): the source's FNV-1a and name, the stretches (validated), the assisted ones
apart, the cells with their pieces, and the counts. Z is the player's own origin as the trail records it, so a lookup
compares it with the player's origin (like with like); the ground lies about 76 units below.

NEAR (the host's form of the recovery's Consult, no probe; a reference for the engine's): the samples within RADIUS
of a place on the level whose height differs by at most a step (34) or the slope of JOIN_SLOPE over the distance
(another floor otherwise), on a stretch that goes on at least SPACING after them; ranked by the whole length: to the
entry, along the stretch to its exit (the sample after the entry nearest the point owed) and from the exit to the
point owed, a unit off the stretches (unknown ground, a straight line) counted UNKNOWN (2) times, so that a far entry
reached by cutting across does not beat a near one; without a point owed, by the distance to the entry. The place's
cell and the eight round it are read; one entry per stretch, the best.

Exit 0; 2 a file that does not read; 1 nothing near (near)."""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import awpoint  # noqa: E402
import route_stitch  # noqa: E402

FORMAT = 'aw-route-samples-1'
CELL = 8192
SPACING = 64.0
PLACED = route_stitch.ANCHOR_SAMPLE         # the samples this near where the session placed the player: setup
STEP = route_stitch.STEP_UNITS              # 34
JOIN_SLOPE = route_stitch.JOIN_SLOPE        # 30 degrees
CONDITIONS = {'running': 1, 'walking': 2, 'wading': 4, 'swimming': 8}
SAMPLE_BYTES = 6
RADIUS = 512.0
MOST = 8
UNKNOWN = 2.0                               # a unit off the stretches (to the entry, from the exit) costs this many


def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def conditions_of(sp):
    bits = 0
    for m in sp.get('mode') or ():
        bits |= CONDITIONS.get(m, 0)
    if (sp.get('surface') or '').lower() in ('wading', 'swimming'):
        bits |= CONDITIONS[sp['surface'].lower()]
    return bits


def words_of(bits):
    return [k for k, v in CONDITIONS.items() if bits & v]


# ---------------------------------------------------------------------------------------------------- the stretches
def stretches(spans_doc, grade='validated'):
    """[{route, from, to, direction, conditions, samples: [[x, y, z]], marks: [[point, sample, conditions]], length,
    run}] of SPANS_DOC's spans of GRADE (module docstring, WHAT IS KEPT)."""
    walks = [w for w in (spans_doc or {}).get('walks', []) if w.get('route') and w.get('revision') == 'current']
    walks.sort(key=lambda w: (w.get('started') or ''), reverse=True)            # the newest first
    taken, out = set(), []
    for w in walks:
        run = []
        for sp in list(w['spans']) + [None]:
            usable = sp is not None and sp['grade'] == grade and bool(sp.get('path')) and \
                sp.get('where') == 'Exterior' and abs(sp['to'] - sp['from']) == 1 and \
                (w['route'], min(sp['from'], sp['to']), sp['direction']) not in taken
            if usable and run and run[-1]['to'] == sp['from'] and run[-1]['direction'] == sp['direction']:
                run.append(sp)
                continue
            if run:
                got = _stretch(w, run)
                if got:
                    out.append(got)
            run = [sp] if usable else []
        for sp in w['spans']:
            if sp['grade'] == grade:
                taken.add((w['route'], min(sp['from'], sp['to']), sp['direction']))
    out.sort(key=lambda s: (s['route'], s['from'], s['direction'], s['run'] or ''))
    return out


def _stretch(w, run):
    """One stretch of walk W's spans RUN: its samples thinned, its marks kept."""
    samples, marks, legs = [], [], 0
    for sp in run:
        path = [[float(v) for v in q[:3]] for q in sp['path']]
        placed = sp['from'] == w['range'][0]
        if placed:
            path = [q for q in path if level(q, path[0]) > PLACED]
        if not path:
            continue
        legs += 1
        if not samples and not placed:
            marks.append([sp['from'], 0, 0])            # the stretch's first point, where the walk credited it
        for q in path:
            if not samples or q != samples[-1]:          # a span begins where the one before it ended
                samples.append(q)
        marks.append([sp['to'], len(samples) - 1, conditions_of(sp)])
    if len(samples) < 2:
        return None
    keep = {m[1] for m in marks} | {0, len(samples) - 1}
    thin, index = [], {}
    for k, q in enumerate(samples):
        if k in keep or level(q, thin[-1]) >= SPACING:
            thin.append(q)
        index[k] = len(thin) - 1
    cond = 0
    for sp in run:
        cond |= conditions_of(sp)
    return {'route': w['route'], 'from': run[0]['from'], 'to': run[-1]['to'], 'direction': run[0]['direction'],
            'conditions': cond, 'legs': legs, 'samples': thin, 'raw_samples': len(samples),
            'marks': [[p, index[s], c] for p, s, c in marks],
            'length': round(sum(level(a, b) for a, b in zip(thin, thin[1:])), 1), 'run': w.get('run')}


def legs(spans_doc, grade='validated', revisions=('current',)):
    """(legs, left): each leg of SPANS_DOC as one walk of GRADE walked it, the newest walk per leg and direction:
    [{route, file, from, to, reverse, swim, conditions, samples: [[x, y, z]] whole numbers, run}], the samples at
    least SPACING apart on the level but the last (where the walk credited the point), the placement left out as in
    stretches(); and the legs LEFT out [{route, from, to, run, why}] (fewer than two samples once thinned). Only the
    walks of REVISIONS (None: every walk; the caller has chosen them)."""
    walks = [w for w in (spans_doc or {}).get('walks', []) if w.get('route') and
             (revisions is None or w.get('revision') in revisions)]
    walks.sort(key=lambda w: (w.get('started') or ''), reverse=True)            # the newest first
    taken, out, left = set(), [], []
    for w in walks:
        for sp in w['spans']:
            key = (w['route'], min(sp['from'], sp['to']), sp['direction'])
            if sp['grade'] != grade or key in taken or sp.get('where') != 'Exterior' or \
                    abs(sp['to'] - sp['from']) != 1 or not sp.get('path'):
                continue
            taken.add(key)
            path = [[int(round(float(v))) for v in q[:3]] for q in sp['path']]
            if sp['from'] == w['range'][0]:
                path = [q for q in path if level(q, path[0]) > PLACED]
            got = []
            for q in path:
                if not got or level(q, got[-1]) >= SPACING:
                    got.append(q)
            if path and got and path[-1] != got[-1]:
                got.append(path[-1])                    # the credit's place, which may be nearer
            row = {'route': w['route'], 'file': w.get('file'), 'from': sp['from'], 'to': sp['to'],
                   'reverse': sp['to'] < sp['from'], 'conditions': conditions_of(sp),
                   'swim': bool(conditions_of(sp) & CONDITIONS['swimming']), 'samples': got, 'run': w.get('run')}
            if len(got) < 2:
                left.append({k: row[k] for k in ('route', 'from', 'to', 'run')} |
                            {'kind': 'short', 'why': 'fewer than two samples once thinned (%d walked)' % len(path)})
                continue
            out.append(row)
    out.sort(key=lambda s: (s['route'], min(s['from'], s['to']), s['reverse']))
    return out, left


def cell_of(p):
    return int(math.floor(p[0] / CELL)), int(math.floor(p[1] / CELL))


def pieces(stretch_list):
    """{(cx, cy): [(stretch k, first sample in the stretch, count)]}: each stretch's runs of samples in one cell, with
    the sample before and the one after."""
    out = {}
    for k, st in enumerate(stretch_list):
        s = st['samples']
        cells = [cell_of(p) for p in s]
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and cells[j + 1] == cells[i]:
                j += 1
            a, b = max(0, i - 1), min(len(s) - 1, j + 1)
            out.setdefault(cells[i], []).append((k, a, b - a + 1))
            i = j + 1
    return out


def counts(stretch_list, cells):
    """The counts and the samples' bytes: the whole, per cell, the busiest cell, the busiest three by three block."""
    per = {c: {'stretches': len({k for k, _, _ in rows}), 'pieces': len(rows), 'samples': sum(n for _, _, n in rows)}
           for c, rows in cells.items()}
    for v in per.values():
        v['bytes'] = v['samples'] * SAMPLE_BYTES
    whole = sum(v['samples'] for v in per.values())
    busiest = max(per, key=lambda c: (per[c]['samples'], c)) if per else None
    block = None
    for (cx, cy) in per:
        n = sum(per.get((cx + dx, cy + dy), {}).get('samples', 0) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        if block is None or n > block[1]:
            block = ((cx, cy), n)
    sizes = sorted(v['samples'] for v in per.values())
    return {'stretches': len(stretch_list), 'routes': len({s['route'] for s in stretch_list}),
            'legs': sum(s['legs'] for s in stretch_list), 'marks': sum(len(s['marks']) for s in stretch_list),
            'walked_samples': sum(s['raw_samples'] for s in stretch_list),
            'samples': sum(len(s['samples']) for s in stretch_list), 'stored_samples': whole,
            'cells': len(per), 'pieces': sum(v['pieces'] for v in per.values()),
            'sample_bytes': whole * SAMPLE_BYTES,
            'busiest_cell': None if busiest is None else dict(per[busiest], cell=list(busiest)),
            'median_cell_samples': sizes[len(sizes) // 2] if sizes else 0,
            'busiest_block': None if block is None else {'centre': list(block[0]), 'samples': block[1],
                                                         'bytes': block[1] * SAMPLE_BYTES},
            'per_cell': {'%d,%d' % c: v for c, v in sorted(per.items())}}


def select(spans_doc, source=None):
    """The selection (module docstring, THE SELECTION FILE)."""
    sts = stretches(spans_doc)
    cells = pieces(sts)
    assisted = stretches(spans_doc, 'assisted')
    return {'format': FORMAT, 'source': source or {}, 'cell': CELL, 'spacing': SPACING, 'sample_bytes': SAMPLE_BYTES,
            'stretches': sts, 'cells': [{'cell': list(c), 'pieces': [list(p) for p in rows]}
                                        for c, rows in sorted(cells.items())],
            'counts': counts(sts, cells),
            'assisted': {'stretches': [{k: s[k] for k in ('route', 'from', 'to', 'direction', 'run', 'length')} |
                                       {'samples': len(s['samples'])} for s in assisted],
                         'counts': counts(assisted, pieces(assisted))}}


# ---------------------------------------------------------------------------------------------------- the lookup
def near(sel, place, owed=None, radius=RADIUS, most=MOST):
    """The entries round PLACE in the selection SEL (module docstring, NEAR): [{stretch, route, at, entry, units, rise,
    exit_at, exit_point, along, to_owed, exit_mark, cost}], best first; and the samples passed over, [{..., why}]."""
    sts = sel['stretches']
    cells = {tuple(c['cell']): c['pieces'] for c in sel['cells']}
    cx, cy = cell_of(place)
    seen, cands = set(), []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for k, first, count in cells.get((cx + dx, cy + dy), ()):
                for at in range(first, first + count):
                    if (k, at) in seen:
                        continue
                    seen.add((k, at))
                    p = sts[k]['samples'][at]
                    d = level(place, p)
                    if d <= radius:
                        cands.append((d, k, at))
    best, passed = {}, []
    for d, k, at in sorted(cands):
        st = sts[k]
        p = st['samples'][at]
        rise = abs(p[2] - place[2])
        row = {'stretch': k, 'route': st['route'], 'from': st['from'], 'to': st['to'], 'at': at, 'entry': p,
               'units': round(d, 1), 'rise': round(rise, 1)}
        if rise > max(STEP, d * math.tan(math.radians(JOIN_SLOPE))):
            passed.append(dict(row, why='another floor'))
            continue
        pts = st['samples']
        walked, ahead = {}, 0.0
        for n in range(at + 1, len(pts)):
            ahead += level(pts[n - 1], pts[n])
            walked[n] = ahead
        if ahead < SPACING:
            passed.append(dict(row, why='the stretch ends there (%.0f on)' % ahead))
            continue
        if owed is not None:
            ex = min(walked, key=lambda n: (level(pts[n], owed), n))
            row.update(exit_at=ex, exit_point=pts[ex], along=round(walked[ex], 1), to_owed=round(level(pts[ex], owed),
                                                                                                    1))
            row['cost'] = round(UNKNOWN * d + walked[ex] + UNKNOWN * level(pts[ex], owed), 1)
        else:
            row['cost'] = round(UNKNOWN * d, 1)
        row['exit_mark'] = _mark_at(st, row.get('exit_at', len(pts) - 1))
        if k not in best or row['cost'] < best[k]['cost']:
            best[k] = row
    got = sorted(best.values(), key=lambda r: (r['cost'], r['stretch'], r['at']))
    return got[:most], passed


def _mark_at(st, at):
    """The point of stretch ST credited at or before its sample AT (its last such mark), or None."""
    got = [m for m in st['marks'] if m[1] <= at]
    return got[-1][0] if got else None


# ---------------------------------------------------------------------------------------------------- the commands
def report_lines(sel):
    c, a = sel['counts'], sel['assisted']['counts']
    out = ['# route_samples.py: %d stretches of %d routes (validated), %d legs, %d samples at least %d apart (of %d '
           'walked), %d marks; %d cells, %d pieces, %d samples stored (with the ones over a cell border), %d bytes of '
           'samples at %d each' % (c['stretches'], c['routes'], c['legs'], c['samples'], SPACING, c['walked_samples'],
                                   c['marks'], c['cells'], c['pieces'], c['stored_samples'], c['sample_bytes'],
                                   SAMPLE_BYTES)]
    if c['busiest_cell']:
        b, k = c['busiest_cell'], c['busiest_block']
        out.append('busiest cell %d,%d: %d samples of %d stretches in %d pieces, %d bytes; the middle cell %d samples; '
                   'the busiest three by three block round %d,%d: %d samples, %d bytes' % (
                       b['cell'][0], b['cell'][1], b['samples'], b['stretches'], b['pieces'], b['bytes'],
                       c['median_cell_samples'], k['centre'][0], k['centre'][1], k['samples'], k['bytes']))
    out.append('assisted, kept apart (never in the network): %d stretches of %d routes, %d samples' % (
        a['stretches'], a['routes'], a['samples']))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('select', help='the selection from a spans file with samples')
    s.add_argument('spans')
    s.add_argument('--out')
    n = sub.add_parser('near', help='the entries round a place')
    n.add_argument('selection')
    n.add_argument('xyz', nargs=3, type=float)
    n.add_argument('--owed', nargs=3, type=float)
    n.add_argument('--radius', type=float, default=RADIUS)
    n.add_argument('--most', type=int, default=MOST)
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'select':
            raw = Path(a.spans).read_bytes()
            sel = select(json.loads(raw.decode('utf-8')), {'file': Path(a.spans).name,
                                                           'fnv1a': '%08x' % awpoint.fnv1a(raw)})
            if a.out:
                Path(a.out).write_text(json.dumps(sel) + '\n', encoding='utf-8', newline='\n')
            print('\n'.join(report_lines(sel)))
            return 0
        sel = json.loads(Path(a.selection).read_text(encoding='utf-8'))
        if sel.get('format') != FORMAT:
            raise ValueError('%s is not a selection (%s)' % (a.selection, FORMAT))
    except (OSError, ValueError) as error:
        print('route_samples: %s' % error, file=sys.stderr)
        return 2
    got, passed = near(sel, a.xyz, a.owed, a.radius, a.most)
    for r in got:
        print(json.dumps(r))
    print('# %d entries, %d samples passed over (%s)' % (len(got), len(passed), ', '.join(
        '%s %d' % (why, sum(1 for p in passed if p['why'] == why)) for why in sorted({p['why'] for p in passed}))))
    return 0 if got else 1


if __name__ == '__main__':
    sys.exit(main())
