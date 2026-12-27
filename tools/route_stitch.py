#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Where the saved routes meet, and where they do not (GOTO-VALIDATED-ROUTE-RECOVERY-77, CHIM-OFFLINE-WORLD-NAVIGATION-
GRAPH-77): the junctions found along whole legs, not only at route ends, and the gaps left between the groups of
routes that no junction joins. A generated layer beside the maintainer's routes: nothing here changes a saved file.

    python3 tools/route_stitch.py SAVED [--spans SPANS.json] [--out STITCH.json]

SAVED is the folder of saved routes and their index.txt (the routes as they are now, tools/route_network.py load);
--spans the walked evidence (tools/route_spans.py --out, with --samples for the walked tracks).

THE SEARCH. Every leg of every route (route, leg N from point N to N+1, a share along it: the source interval) is put
into every square of BUCKET units its bounds cross, grown by the search radius (floor division: -1 is in square -1,
not 0); two legs of two routes in the same place (outdoors in global units, or the same room) that share a square are
measured: the closest points of the two legs on the level, their distance, and the drawn height at each. Pairs within
JOIN_UNITS (256) that touch one another (the next or previous leg of either) are cut at each crossing into stretches,
and each stretch is one CONTACT, named by its kind:
  shared     the two routes run on the same line (within SAME_UNITS, 8) over at least one whole leg: forward (both
             drawn the same way) or reversed; the common geometry is listed once with both routes' points, and where
             they part;
  crossing   a leg of one crosses a leg of the other inside both (a junction halfway along a long leg);
  parallel   the two run side by side within JOIN_UNITS over PARALLEL_UNITS (512) or more, at most PARALLEL_DEGREES
             apart, without touching: two tracks of one road, or two sides of something between them; kept apart;
  end        a route's first or last point within JOIN_UNITS of the other route's leg or point (a T, or two ends);
  near       the closest approach of two routes within JOIN_UNITS anywhere else (a point beside a leg).
Two drawings of one road that run side by side and cross now and then (several stretches, PARALLEL_UNITS or more
together, at most PARALLEL_DEGREES apart) are one contact, an OVERLAP (forward or reversed), its stretches inside it.
Each contact names the nearest two drawn points of its stretch (where a join between drawn points would go).
Each contact's anchor is its closest pair of points, one on each route. Its LAYER is judged from the heights there:
the walked height (where the player stood, the nearest sample of a walked span within ANCHOR_SAMPLE units) where a
span exists, else the drawn height (a hint, marked so); a contact whose two heights differ by more than a step (34) and
more than JOIN_SLOPE (30 degrees) over its distance is on another layer (a bridge over a road, a deck over the ground)
and joins nothing: a shared XY never merges two floors. Anchors of different contacts within CLUSTER_UNITS of each
other and on one layer are one HUB (several routes meeting at one spot).

THE TWO GRAPHS, SIDE BY SIDE. THE CANDIDATE GRAPH: routes joined by a contact on one layer (any kind: each still
unverified) form a GROUP (groups, gaps). Between two groups in one place the nearest anchors are searched in stages of
256, 512, 1024 and 2048 units (STAGES: radii to look in, never a distance a walker may stop short by; the first stage
is the contacts themselves, so a candidate gap lies beyond JOIN_UNITS), at most GAP_PAIRS anchor pairs per two groups,
each at least GAP_SPACING from the others, nearest first. A walked height is compared with a drawn one less
WALKED_ABOVE_DRAWN (the player's origin above the drawn point, measured on the walks); a point on a leg has the range of
its leg's two heights; the first credit of a walk (where the session placed the player) gives no walked height.
THE VERIFIED GRAPH (verified): only connections the walks showed, by direction. A VERIFIED TRACE is a run of one walk's
validated spans (never assisted or uncertain) in the walk's order, the placement left out; two traces of two routes
MEET where they come within MEET_UNITS (64) on the level at heights a step apart (both the player's walked places, so
like with like); a meeting verifies the connection from A to B when A's trace came MEET_UNITS or more into the spot
and B's went MEET_UNITS or more on from it (a walk that ended there verifies nothing onward). Routes joined by a
meeting that verifies a direction form a verified group; the gaps between verified groups are searched as above, the
drawn contacts within JOIN_UNITS included (each is then a connector still to be walked, named by its contact). ONLY
THE VERIFIED GRAPH DECIDES WHETHER A CONNECTOR IS STILL NEEDED: a gap inside one candidate group is one the drawn
contacts hid ("hidden"). A contact a meeting lies on (within JOIN_UNITS of its anchors or of the line it shares) has
the directions the meeting verified marked "verified".

THE EVIDENCE. Each anchor names what shows its leg was walked: the spans of route_spans that cover it, per direction
and grade (validated, assisted), or "drawn only". With --spans holding samples, the walked tracks are searched too:
a walked track of one route that comes within JOIN_UNITS of another route or its track is a contact of its own, with
evidence "walked track".

DIRECTIONS. Every contact is two connections, from A to B and from B to A, each "unverified" until a walk in the game
went from one to the other through it (a meeting of the verified graph). A forward pass never covers the reverse.

THE FILE (--out, format aw-route-stitch-1): the radii, the routes (id, file, bytes, FNV-1a, both groups), the shared
lines, the contacts (id, kind, anchors with route, leg, share, point, height and its source, the evidence, distance,
rise, layer, hub, the two directions), the candidate groups and gaps, and the verified graph (its traces, meetings,
groups and gaps); without --out a report is printed. Exit 0; 2 no readable index.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import awpoint  # noqa: E402
import route_network  # noqa: E402

FORMAT = 'aw-route-stitch-1'
BUCKET = 512.0
JOIN_UNITS = 256.0
SAME_UNITS = 8.0
PARALLEL_UNITS = 512.0
PARALLEL_DEGREES = 20.0
STEP_UNITS = route_network.STEP_UNITS          # 34
JOIN_SLOPE = route_network.JOIN_SLOPE          # 30 degrees
CLUSTER_UNITS = 64.0
ANCHOR_SAMPLE = 64.0           # a walked sample this near an anchor gives its walked height (a credit's reach is 16-51)
STAGES = (256.0, 512.0, 1024.0, 2048.0)
# the player's origin (the trail's and the goto lines' global Z) above the drawn point he was credited at: the median
# of 1882 GROUND credits of the 26 December 2026 walks (quartiles 63 and 89); a drawn height is the ground there, a hint
WALKED_ABOVE_DRAWN = 76.0
GAP_PAIRS = 3
GAP_SPACING = 512.0
MEET_UNITS = CLUSTER_UNITS     # two verified traces this near on the level, a step apart in height, met at one spot
EPS = 1e-9


# ---- the geometry ----

def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def lerp(a, b, t):
    return [a[i] + t * (b[i] - a[i]) for i in range(3)]


def _point_leg(p, a, b):
    """(distance, t): the point of the leg A-B nearest P on the level."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dd = dx * dx + dy * dy
    t = 0.0 if dd == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / dd))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy), t


def closest(a, b, c, d):
    """(distance, s, t, crossing) of the closest points of the legs A-B and C-D on the level: A + s(B-A) and
    C + t(D-C), crossing True when they cross inside both."""
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) > EPS:
        qx, qy = c[0] - a[0], c[1] - a[1]
        s, t = (qx * sy - qy * sx) / den, (qx * ry - qy * rx) / den
        if -EPS <= s <= 1 + EPS and -EPS <= t <= 1 + EPS:
            s, t = min(1.0, max(0.0, s)), min(1.0, max(0.0, t))
            return 0.0, s, t, (1e-6 < s < 1 - 1e-6 and 1e-6 < t < 1 - 1e-6)
    best = None
    for dist, s, t in ((_point_leg(a, c, d)[0], 0.0, _point_leg(a, c, d)[1]),
                       (_point_leg(b, c, d)[0], 1.0, _point_leg(b, c, d)[1]),
                       (_point_leg(c, a, b)[0], _point_leg(c, a, b)[1], 0.0),
                       (_point_leg(d, a, b)[0], _point_leg(d, a, b)[1], 1.0)):
        if best is None or dist < best[0] - EPS:
            best = (dist, s, t, False)
    return best


def heading(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def angle_between(h1, h2):
    """The angle of two lines (0 to 90: a line has no direction here)."""
    d = abs((h1 - h2 + 180.0) % 360.0 - 180.0)
    return min(d, 180.0 - d)


class Buckets:
    """Squares of SIZE units: a key in every square its bounds (grown by GROW) cross; floor division for negatives."""

    def __init__(self, size=BUCKET):
        self.size, self.cells = float(size), {}

    def span(self, x0, y0, x1, y1):
        s = self.size
        for gx in range(int(math.floor(x0 / s)), int(math.floor(x1 / s)) + 1):
            for gy in range(int(math.floor(y0 / s)), int(math.floor(y1 / s)) + 1):
                yield gx, gy

    def add(self, key, a, b, grow):
        for cell in self.span(min(a[0], b[0]) - grow, min(a[1], b[1]) - grow, max(a[0], b[0]) + grow,
                              max(a[1], b[1]) + grow):
            self.cells.setdefault(cell, []).append(key)

    def near(self, a, b):
        out = set()
        for cell in self.span(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])):
            out.update(self.cells.get(cell, ()))
        return out


# ---- the lines: routes and walked tracks ----

class Line:
    """A polyline searched: a saved route (kind 'route') or a walked track (kind 'track': the samples of the walked
    spans of one walk, from point FIRST); its id, the route it belongs to, its place, its points [x, y, z]."""

    def __init__(self, lid, route, where, points, kind='route', meta=None):
        self.id, self.route, self.where, self.points, self.kind = lid, route, where, points, kind
        self.meta = meta or {}

    def legs(self):
        return range(len(self.points) - 1)


def route_lines(routes):
    return [Line(r['id'], r['id'], r['where'], [list(map(float, p)) for p in r['points']]) for r in routes]


def track_lines(spans_doc):
    """The walked tracks of a spans file with samples: one line per walk and run of its validated or assisted spans
    that follow one another (an uncertain span ends a track)."""
    out = []
    for w in spans_doc.get('walks', []):
        if not w.get('route') or w.get('revision') != 'current':
            continue
        run, pts, legs = [], [], []
        for sp in w['spans'] + [None]:
            usable = sp is not None and sp['grade'] in ('validated', 'assisted') and sp.get('path') and \
                sp['where'] == 'Exterior'
            if usable and run and run[-1]['to'] == sp['from']:
                run.append(sp)
                pts.extend(sp['path'][1:])
                continue
            if len(pts) >= 2:
                out.append(Line('track:%s:%s:%d-%d' % (w['route'], w['run'], run[0]['from'], run[-1]['to']),
                                w['route'], 'EXTERIOR', [list(map(float, p)) for p in pts], 'track',
                                {'run': w['run'], 'from': run[0]['from'], 'to': run[-1]['to'],
                                 'grades': sorted({s['grade'] for s in run})}))
            run, pts = ([sp], list(sp['path'])) if usable else ([], [])
    return out


def _once(points):
    """POINTS as floats, a sample repeated in place kept once."""
    out = []
    for p in points:
        q = [float(v) for v in p[:3]]
        if not out or q != out[-1]:
            out.append(q)
    return out


def verified_traces(spans_doc):
    """The VERIFIED TRACES of a spans file with samples: per walk, each run of its VALIDATED spans (never assisted or
    uncertain) of one leg each that follow one another in one direction, as one line (kind 'trace') of the places the
    player walked through, in the walk's order; the samples of the walk's first span within ANCHOR_SAMPLE of its first
    one (where the session placed him) left out, a sample repeated in place kept once."""
    out = []
    for w in (spans_doc or {}).get('walks', []):
        if not w.get('route') or w.get('revision') != 'current':
            continue
        run, pts = [], []
        for sp in w['spans'] + [None]:
            usable = sp is not None and sp['grade'] == 'validated' and bool(sp.get('path')) and \
                sp.get('where') == 'Exterior' and abs(sp['to'] - sp['from']) == 1
            if usable and run and run[-1]['to'] == sp['from'] and run[-1]['direction'] == sp['direction']:
                run.append(sp)
                pts.extend(sp['path'][1:])
                continue
            pts = _once(pts)
            if len(pts) >= 2:
                out.append(Line('trace:%s:%s:%d-%d' % (w['route'], w['run'], run[0]['from'], run[-1]['to']),
                                w['route'], 'EXTERIOR', pts, 'trace',
                                {'run': w['run'], 'from': run[0]['from'], 'to': run[-1]['to'],
                                 'direction': run[0]['direction']}))
            run, pts = [], []
            if usable:
                path = list(sp['path'])
                if sp['from'] == w['range'][0]:
                    path = [q for q in path if level(q, path[0]) > ANCHOR_SAMPLE]
                run, pts = [sp], path
    return out


def along(points):
    """The distance walked on the level to each of POINTS from the first."""
    out = [0.0]
    for a, b in zip(points, points[1:]):
        out.append(out[-1] + level(a, b))
    return out


# ---- the evidence of a leg ----

class Evidence:
    """The walked spans of the routes, by (route, leg from point K to K+1, 1-based K) and direction."""

    def __init__(self, spans_doc=None):
        self.legs = {}
        for w in (spans_doc or {}).get('walks', []):
            if not w.get('route') or w.get('revision') != 'current':
                continue
            for sp in w['spans']:
                if sp['grade'] not in ('validated', 'assisted'):
                    continue
                k = min(sp['from'], sp['to'])
                if abs(sp['to'] - sp['from']) != 1:
                    continue
                path = sp.get('path') or []
                if sp['from'] == w['range'][0] and path:
                    # the walk's first credit is where the session placed him (above the point): no walked height
                    path = [q for q in path if level(q, path[0]) > ANCHOR_SAMPLE]
                self.legs.setdefault((w['route'], k), []).append(dict(sp, run=w['run'], path=path))

    def of(self, route, leg, point=None):
        """{walked: {forward: {validated: n, assisted: n}, reverse: ...}, sample: the nearest walked sample to POINT
        within ANCHOR_SAMPLE ([x, y, z], its distance), source: 'walked' or 'drawn only'}."""
        got = self.legs.get((route, leg), [])
        out = {'forward': {}, 'reverse': {}}
        best = None
        for sp in got:
            d = out[sp['direction']]
            d[sp['grade']] = d.get(sp['grade'], 0) + 1
            if point is not None:
                for q in sp.get('path') or ():
                    dist = level(point, q)
                    if dist <= ANCHOR_SAMPLE and (best is None or dist < best[1]):
                        best = (q, dist)
        return {'walked': {k: v for k, v in out.items() if v}, 'source': 'walked' if got else 'drawn only',
                'sample': None if best is None else {'at': [round(v, 1) for v in best[0]],
                                                     'units': round(best[1], 1)}}


# ---- the contacts ----

def pairs(lines, radius, keep=None):
    """{(i, j): [(k, m, distance, s, t, crossing)]} of every two legs of LINES[i] and LINES[j] (i < j, the same place,
    another route, KEEP(i, j) when given) whose closest points lie within RADIUS."""
    index = Buckets()
    for i, ln in enumerate(lines):
        for k in ln.legs():
            index.add((i, k), ln.points[k], ln.points[k + 1], radius)
    out = {}
    for i, ln in enumerate(lines):
        for k in ln.legs():
            a, b = ln.points[k], ln.points[k + 1]
            for j, m in index.near(a, b):
                if j <= i:
                    continue
                other = lines[j]
                if other.route == ln.route or other.where != ln.where or (keep and not keep(i, j)):
                    continue
                c, d = other.points[m], other.points[m + 1]
                if min(a[0], b[0]) - radius > max(c[0], d[0]) or min(c[0], d[0]) - radius > max(a[0], b[0]) or \
                        min(a[1], b[1]) - radius > max(c[1], d[1]) or min(c[1], d[1]) - radius > max(a[1], b[1]):
                    continue
                dist, s, t, crossing = closest(a, b, c, d)
                if dist <= radius + EPS:
                    out.setdefault((i, j), []).append((k, m, dist, s, t, crossing))
    return out


def clusters(found):
    """The groups of leg pairs of one two-line list FOUND that touch: the next or previous leg of either."""
    keyed = {(k, m): row for row in found for k, m in [(row[0], row[1])]}
    seen, out = set(), []
    for key in sorted(keyed):
        if key in seen:
            continue
        stack, group = [key], []
        seen.add(key)
        while stack:
            k, m = stack.pop()
            group.append(keyed[(k, m)])
            for dk in (-1, 0, 1):
                for dm in (-1, 0, 1):
                    n = (k + dk, m + dm)
                    if n in keyed and n not in seen:
                        seen.add(n)
                        stack.append(n)
        out.append(sorted(group))
    return out


def on_line(p, line):
    """(distance, position k + t) of the point of LINE nearest P on the level."""
    best = None
    for k in line.legs():
        dist, t = _point_leg(p, line.points[k], line.points[k + 1])
        if best is None or dist < best[0] - EPS:
            best = (dist, k + t)
    return best


def shared_runs(la, lb, group):
    """[(first, last, b_first, b_last, way)]: the runs of LA's points (0-based) that lie on LB within SAME_UNITS over at
    least one whole leg, with LB's positions at their ends and the way LB runs along them (forward, reversed)."""
    ks = sorted({row[0] for row in group} | {row[0] + 1 for row in group})
    on = [(i, on_line(la.points[i], lb)) for i in ks if i < len(la.points)]
    out, run = [], []
    for i, got in on + [(None, None)]:
        if got is not None and got[0] <= SAME_UNITS and (not run or run[-1][0] == i - 1):
            run.append((i, got[1]))
            continue
        if len(run) >= 2:
            way = 'forward' if run[-1][1] > run[0][1] else 'reversed'
            out.append((run[0][0], run[-1][0], run[0][1], run[-1][1], way))
        run = [(i, got[1])] if got is not None and got[0] <= SAME_UNITS else []
    return out


def pos_words(pos):
    """A position on a line: point N (1-based), or leg N at a share."""
    k = int(math.floor(pos + 1e-9))
    t = pos - k
    return {'leg': k + 1, 'share': round(t, 4)} if t > 1e-4 else {'point': k + 1}


def leg_share(line, pos):
    """(leg k, 0-based, share t) of a position K + T on LINE (its last point: the last leg at 1)."""
    k = min(int(math.floor(pos + 1e-9)), len(line.points) - 2)
    return k, pos - k


def anchor(line, k, t, evidence):
    """The anchor on LINE's leg K (0-based) at share T: its source interval, point, heights and evidence."""
    p = lerp(line.points[k], line.points[k + 1], t)
    pos = k + t
    if t >= 1 - 1e-4:
        pos = k + 1.0
    out = {'line': line.id, 'route': line.route, 'kind': line.kind, 'at': pos_words(pos),
           'point': [round(v, 2) for v in p], 'drawn_z': round(p[2], 1)}
    if line.kind == 'route':
        ev = evidence.of(line.route, int(math.floor(pos + 1e-9)) + 1 if pos < len(line.points) - 1 else
                         len(line.points) - 1, p)
        out['evidence'] = ev
        sample = ev['sample']
        out['z'], out['z_from'] = (sample['at'][2], 'walked') if sample else (round(p[2], 1), 'drawn')
        if not sample and 1e-4 < t < 1 - 1e-4:
            # a point on a leg has no drawn height of its own: the range of its leg's two heights
            out['z_range'] = sorted([line.points[k][2], line.points[k + 1][2]])
    else:
        out['evidence'] = {'source': 'walked track', 'run': line.meta.get('run'), 'grades': line.meta.get('grades')}
        out['z'], out['z_from'] = round(p[2], 1), 'walked'
    return out


def layer(units, a, b):
    """(rise, 'one' or 'another') of the anchors A and B, UNITS apart: like heights compared with like (two walked
    heights, or two drawn ones); a walked height against a drawn one less WALKED_ABOVE_DRAWN."""
    ra, rb = a.get('z_range') or [a['z'], a['z']], b.get('z_range') or [b['z'], b['z']]
    if a['z_from'] != b['z_from']:
        ra, rb = [[z - WALKED_ABOVE_DRAWN for z in r] if x['z_from'] == 'walked' else r for r, x in ((ra, a), (rb, b))]
    rise = max(0.0, rb[0] - ra[1], ra[0] - rb[1])
    allow = max(STEP_UNITS, units * math.tan(math.radians(JOIN_SLOPE)))
    return round(rise, 1), ('one' if rise <= allow + EPS else 'another')


def contact_id(a, b):
    text = '%s|%s|%s|%s' % (a['line'], json.dumps(a['at'], sort_keys=True), b['line'],
                            json.dumps(b['at'], sort_keys=True))
    return 'j' + hashlib.sha256(text.encode()).hexdigest()[:10]


def classify(la, lb, group, evidence):
    """The contacts of one touching group of leg pairs of LA and LB: [contact]."""
    out = []
    runs = shared_runs(la, lb, group) if la.kind == lb.kind == 'route' else []
    covered = set()
    for first, last, bf, bl, way in runs:
        covered.update(range(max(0, first - 1), last + 1))     # the run and one leg each side: where they part
        a0, b0 = anchor(la, *leg_share(la, first), evidence), anchor(lb, *leg_share(lb, bf), evidence)
        rise, lay = layer(0.0, a0, b0)
        row = {'kind': 'shared', 'way': way, 'a': a0, 'b': b0, 'units': 0.0, 'rise': rise, 'layer': lay,
               'a_points': [first + 1, last + 1], 'b_points': [round(bf + 1, 2), round(bl + 1, 2)],
               'length': round(sum(level(la.points[i], la.points[i + 1]) for i in range(first, last)), 1)}
        row['parts'] = [p for p, ok in (('before point %d' % (first + 1), first > 0),
                                        ('after point %d' % (last + 1), last < len(la.points) - 1)) if ok]
        out.append(row)
    rest = [row for row in group if row[0] not in covered]
    parts = [contact(la, lb, part, evidence) for part in stretches(la, rest)]
    legs = sorted({r[0] for r in rest})
    along = sum(level(la.points[k], la.points[k + 1]) for k in legs)
    angles = sorted(angle_between(heading(la.points[r[0]], la.points[r[0] + 1]),
                                  heading(lb.points[r[1]], lb.points[r[1] + 1])) for r in rest)
    if len(parts) > 1 and along >= PARALLEL_UNITS and angles[len(angles) // 2] <= PARALLEL_DEGREES:
        # one road drawn twice: the two lines run side by side, crossing now and then; one contact, its stretches
        # kept inside it
        ms = sorted(rest)
        way = 'forward' if ms[-1][1] >= ms[0][1] else 'reversed'
        lead = next((p for p in parts if p['kind'] == 'crossing'), min(parts, key=lambda p: p['units']))
        ones = [p for p in parts if p['layer'] == 'one']
        if lead['layer'] != 'one' and ones:
            lead = next((p for p in ones if p['kind'] == 'crossing'), min(ones, key=lambda p: p['units']))
        row = dict(lead, kind='overlap' if any(p['kind'] == 'crossing' or p['units'] <= SAME_UNITS for p in parts)
                   else 'parallel', way=way, length=round(along, 1),
                   a_points=[legs[0] + 1, legs[-1] + 2],
                   b_points=[min(r[1] for r in rest) + 1, max(r[1] for r in rest) + 2],
                   inside=[{k: p[k] for k in ('kind', 'a', 'b', 'units', 'rise', 'layer', 'points') if k in p}
                           for p in parts])
        row.pop('ends', None)
        return out + [row]
    return out + parts


def stretches(la, rest):
    """The leg pairs REST of one touching group cut into the stretches that are a contact each: every crossing (those
    within CLUSTER_UNITS of another one count once) with the pairs of the legs next to it, and each run of LA's legs
    between them."""
    crossings = []
    for r in sorted(r for r in rest if r[5]):
        p = lerp(la.points[r[0]], la.points[r[0] + 1], r[3])
        if not any(level(p, q) <= CLUSTER_UNITS for q, _ in crossings):
            crossings.append((p, r))
    taken, out = set(), []
    for p, r in crossings:
        part = [x for x in rest if abs(x[0] - r[0]) <= 1 and x not in taken and (not x[5] or x is r or
                                                                               level(lerp(la.points[x[0]],
                                                                                          la.points[x[0] + 1], x[3]),
                                                                                     p) <= CLUSTER_UNITS)]
        taken.update(part)
        out.append((r, part))
    left = sorted(x for x in rest if x not in taken)
    run = []
    for x in left + [None]:
        if x is not None and (not run or x[0] - run[-1][0] <= 1):
            run.append(x)
            continue
        if run:
            out.append((None, run))
        run = [x] if x is not None else []
    return sorted(out, key=lambda o: min(x[0] for x in o[1]))


def contact(la, lb, part, evidence):
    """One contact of LA and LB from a stretch (its crossing or None, its leg pairs)."""
    crossing, rows = part
    best = crossing or min(rows, key=lambda r: (r[2], r[0], r[1]))
    k, m, dist, s, t, _ = best
    a, b = anchor(la, k, s, evidence), anchor(lb, m, t, evidence)
    rise, lay = layer(dist, a, b)
    ends_a = (k == 0 and s < 1e-4) or (k == len(la.points) - 2 and s > 1 - 1e-4)
    ends_b = (m == 0 and t < 1e-4) or (m == len(lb.points) - 2 and t > 1 - 1e-4)
    along = sum(level(la.points[r], la.points[r + 1]) for r in sorted({row[0] for row in rows}))
    angles = sorted(angle_between(heading(la.points[r[0]], la.points[r[0] + 1]),
                                  heading(lb.points[r[1]], lb.points[r[1] + 1])) for r in rows)
    if crossing:
        kind = 'crossing'
    elif along >= PARALLEL_UNITS and angles[len(angles) // 2] <= PARALLEL_DEGREES and dist > SAME_UNITS:
        kind = 'parallel'
    elif ends_a or ends_b:
        kind = 'end'
    else:
        kind = 'near'
    row = {'kind': kind, 'a': a, 'b': b, 'units': round(dist, 2), 'rise': rise, 'layer': lay}
    if ends_a or ends_b:
        row['ends'] = [w for w, e in (('a', ends_a), ('b', ends_b)) if e]
    if kind == 'parallel':
        row['length'] = round(along, 1)
    if la.kind == lb.kind == 'route':
        # the nearest two drawn points of the stretch: where a join between drawn points would go
        pa = sorted({r[0] for r in rows} | {r[0] + 1 for r in rows})
        pb = sorted({r[1] for r in rows} | {r[1] + 1 for r in rows})
        near = min((level(la.points[i], lb.points[j]), i, j) for i in pa for j in pb)
        if near[0] <= JOIN_UNITS:
            row['points'] = {'a': near[1] + 1, 'b': near[2] + 1, 'units': round(near[0], 2)}
    return row


class Stitch:
    """The contacts, hubs, groups and gaps of ROUTES (route_network.load) with the walked EVIDENCE (a spans file)."""

    def __init__(self, routes, spans_doc=None, tracks=True):
        self.routes = {r['id']: r for r in routes}
        self.order = [r['id'] for r in routes]
        self.evidence = Evidence(spans_doc)
        self.lines = route_lines(routes)
        self.tracks = track_lines(spans_doc) if (spans_doc and tracks) else []
        self.contacts = []
        self._contacts(self.lines, 'drawn')
        if self.tracks:
            self._contacts(self.lines + self.tracks, 'walked', only_tracks=True)
        for c in self.contacts:
            c['id'] = contact_id(c['a'], c['b'])
            c['directions'] = {'%s>%s' % (c['a']['route'], c['b']['route']): 'unverified',
                               '%s>%s' % (c['b']['route'], c['a']['route']): 'unverified'}
        self._hubs()
        # the candidate graph: every contact on one layer joins its routes
        self.groups, self.group_of = self._groups((c['a']['route'], c['b']['route']) for c in self.contacts
                                                  if c['layer'] == 'one')
        self.gaps = self._gaps(self.group_of)
        # the verified graph: only what the walks showed, by direction
        self.traces = verified_traces(spans_doc)
        self.meetings = self._meetings()
        self.verified_groups, self.verified_of = self._groups(
            tuple(m['routes']) for m in self.meetings if 'verified' in m['directions'].values())
        self.verified_gaps = self._gaps(self.verified_of, contacts_too=True)
        for g in self.verified_gaps:
            g['hidden'] = self.group_of[g['a']['route']] == self.group_of[g['b']['route']]
        self.needed, self.apart = self._needed()

    def _needed(self):
        """The CONNECTORS STILL NEEDED: the fewest verified gaps on one layer, nearest first, that join every verified
        group they can reach (one per two parts joined); and the parts left apart, [[routes]]."""
        parent = list(range(len(self.verified_groups)))

        def top(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        out = []
        for g in sorted((g for g in self.verified_gaps if g['layer'] == 'one'), key=lambda g: (g['units'], g['id'])):
            a, b = top(g['groups'][0]), top(g['groups'][1])
            if a != b:
                parent[a] = b
                out.append(g['id'])
        parts = {}
        for n, grp in enumerate(self.verified_groups):
            parts.setdefault(top(n), []).extend(grp)
        return out, sorted((sorted(p) for p in parts.values()), key=lambda p: (-len(p), p[0]))

    def _contacts(self, lines, source, only_tracks=False):
        keep = None
        if only_tracks:
            def keep(i, j):
                return lines[i].kind == 'track' or lines[j].kind == 'track'
        drawn = list(self.contacts)
        for (i, j), found in sorted(pairs(lines, JOIN_UNITS, keep).items()):
            la, lb = lines[i], lines[j]
            for group in clusters(found):
                for c in classify(la, lb, group, self.evidence):
                    c['found_on'] = source
                    if source == 'walked' and self._confirms(c, drawn):
                        continue
                    self.contacts.append(c)

    def _confirms(self, c, drawn):
        """True when the walked contact C lies at a drawn contact of the same two routes (within JOIN_UNITS of its
        anchor, or of the line two routes share): its track is noted on that contact, not listed apart."""
        pair = {c['a']['route'], c['b']['route']}
        tracks = [x['line'] for x in (c['a'], c['b']) if x['kind'] == 'track']
        for d in drawn:
            if {d['a']['route'], d['b']['route']} != pair:
                continue
            near = any(level(c[x]['point'], d[y]['point']) <= JOIN_UNITS for x in 'ab' for y in 'ab')
            if not near and d.get('a_points'):
                pts = self.routes[d['a']['route']]['points'][d['a_points'][0] - 1:d['a_points'][1]]
                line = Line('', '', '', [list(map(float, p)) for p in pts])
                near = len(pts) >= 2 and any(on_line(c[x]['point'], line)[0] <= JOIN_UNITS for x in 'ab')
            if near:
                got = d.setdefault('walked_tracks', [])
                got.extend(t for t in tracks if t not in got)
                return True
        return False

    def _hubs(self):
        parent = list(range(len(self.contacts)))

        def top(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        index = Buckets(CLUSTER_UNITS * 4)
        for n, c in enumerate(self.contacts):
            index.add(n, c['a']['point'], c['a']['point'], CLUSTER_UNITS)
        for n, c in enumerate(self.contacts):
            for o in index.near(c['a']['point'], c['a']['point']):
                d = self.contacts[o]
                if o != n and level(c['a']['point'], d['a']['point']) <= CLUSTER_UNITS and \
                        abs(c['a']['z'] - d['a']['z']) <= STEP_UNITS and c['layer'] == d['layer'] == 'one':
                    parent[top(o)] = top(n)
        names = {}
        for n, c in enumerate(self.contacts):
            c['hub'] = names.setdefault(top(n), 'h%d' % (len(names) + 1))
        sizes = {}
        for c in self.contacts:
            sizes[c['hub']] = sizes.get(c['hub'], 0) + 1
        for c in self.contacts:
            if sizes[c['hub']] == 1:
                c['hub'] = None

    def _groups(self, edges):
        """(groups, {route: its group}) of the routes joined by EDGES (route pairs), the largest first."""
        parent = {rid: rid for rid in self.order}

        def top(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in edges:
            parent[top(a)] = top(b)
        groups = {}
        for rid in self.order:
            groups.setdefault(top(rid), []).append(rid)
        out = sorted(groups.values(), key=lambda g: (-len(g), g[0]))
        return out, {rid: n for n, g in enumerate(out) for rid in g}

    def _meetings(self):
        """Where two verified traces of two routes meet (MEET_UNITS on the level, a step apart in height), one meeting
        per touching run of their legs: its best spot, and the directions it verifies (from A to B when A's trace came
        MEET_UNITS or more into the spot and B's went MEET_UNITS or more on from it, else 'not shown')."""
        tr = self.traces
        walked = [along(t.points) for t in tr]
        out = []
        for (i, j), found in sorted(pairs(tr, MEET_UNITS).items()):
            ta, tb = tr[i], tr[j]
            for group in clusters(found):
                best, dirs = None, {}
                for k, m, dist, s, t, _ in group:
                    pa = lerp(ta.points[k], ta.points[k + 1], s)
                    pb = lerp(tb.points[m], tb.points[m + 1], t)
                    rise = abs(pa[2] - pb[2])
                    if rise > max(STEP_UNITS, dist * math.tan(math.radians(JOIN_SLOPE))) + EPS:
                        continue
                    ca = walked[i][k] + s * (walked[i][k + 1] - walked[i][k])
                    cb = walked[j][m] + t * (walked[j][m + 1] - walked[j][m])
                    row = (round(dist, 3), round(rise, 3), k, m, pa, pb, ca, cb)
                    best = row if best is None or row[:4] < best[:4] else best
                    for name, came, went in (('%s>%s' % (ta.route, tb.route), ca, walked[j][-1] - cb),
                                             ('%s>%s' % (tb.route, ta.route), cb, walked[i][-1] - ca)):
                        if came >= MEET_UNITS - EPS and went >= MEET_UNITS - EPS and \
                                (name not in dirs or row[:4] < dirs[name][:4]):
                            dirs[name] = row
                if best is None:
                    continue
                dist, rise, k, m, pa, pb, ca, cb = best
                spot = [round((pa[n] + pb[n]) / 2, 1) for n in range(3)]
                ends = []
                for tl, p, came in ((ta, pa, ca), (tb, pb, cb)):
                    r = self.routes.get(tl.route)
                    at = None
                    if r and len(r['points']) >= 2:
                        rl = Line(tl.route, tl.route, tl.where, [list(map(float, q)) for q in r['points']])
                        far, pos = on_line(p, rl)
                        at = dict(pos_words(pos), units=round(far, 1))
                    ends.append({'route': tl.route, 'trace': tl.id, 'place': [round(v, 1) for v in p],
                                 'walked_in': round(came, 1), 'at': at})
                names = ['%s>%s' % (ta.route, tb.route), '%s>%s' % (tb.route, ta.route)]
                row = {'routes': [ta.route, tb.route], 'a': ends[0], 'b': ends[1], 'point': spot,
                       'units': round(dist, 1), 'rise': round(rise, 1),
                       'directions': {n: 'verified' if n in dirs else 'not shown' for n in names}, 'contacts': []}
                row['id'] = 'v' + hashlib.sha256(json.dumps([ta.id, tb.id, k, m]).encode()).hexdigest()[:10]
                out.append(row)
        for mt in out:
            for c in self.contacts:
                if {c['a']['route'], c['b']['route']} != set(mt['routes']) or c['layer'] != 'one' or \
                        not self._lies_on(c, mt['point']):
                    continue
                mt['contacts'].append(c['id'])
                for name, state in mt['directions'].items():
                    if state == 'verified' and name in c['directions']:
                        c['directions'][name] = 'verified'
                        got = c.setdefault('verified_by', [])
                        if mt['id'] not in got:
                            got.append(mt['id'])
        return out

    def _lies_on(self, c, p):
        """True when the spot P lies at the contact C: within JOIN_UNITS of an anchor, or of the line two routes share
        (a shared or overlapping contact's points of its first route)."""
        if any(level(c[x]['point'], p) <= JOIN_UNITS for x in 'ab'):
            return True
        if c.get('a_points') and c['a']['kind'] == 'route':
            pts = self.routes[c['a']['route']]['points'][int(c['a_points'][0]) - 1:int(c['a_points'][1])]
            if len(pts) >= 2:
                return on_line(p, Line('', '', '', [list(map(float, q)) for q in pts]))[0] <= JOIN_UNITS
        return False

    def _gaps(self, group_of, contacts_too=False):
        """The nearest anchor pairs between two groups (GROUP_OF) in one place, by stages; CONTACTS_TOO: the pairs
        within JOIN_UNITS as well (a drawn contact between two verified groups is a connector still to be walked; its
        contact named)."""
        lines = self.lines
        found = pairs(lines, STAGES[-1], keep=lambda i, j: group_of[lines[i].route] != group_of[lines[j].route])
        by = {}
        for (i, j), rows in found.items():
            ga, gb = group_of[lines[i].route], group_of[lines[j].route]
            for k, m, dist, s, t, crossing in rows:
                if (ga, i) > (gb, j):
                    by.setdefault((gb, ga), []).append((dist, j, m, t, i, k, s))
                else:
                    by.setdefault((ga, gb), []).append((dist, i, k, s, j, m, t))
        out = []
        for (ga, gb), rows in sorted(by.items()):
            rows.sort()
            picked = []
            for dist, i, k, s, j, m, t in rows:
                pa = lerp(lines[i].points[k], lines[i].points[k + 1], s)
                if any(level(pa, q) < GAP_SPACING for q in (p['a']['point'] for p in picked)):
                    continue
                if dist <= JOIN_UNITS and not contacts_too:
                    continue            # within the join radius: a contact already, with its own verdict
                a, b = anchor(lines[i], k, s, self.evidence), anchor(lines[j], m, t, self.evidence)
                rise, lay = layer(dist, a, b)
                stage = next(r for r in STAGES if dist <= r + EPS)
                gap = {'groups': [ga, gb], 'a': a, 'b': b, 'units': round(dist, 2), 'rise': rise, 'layer': lay,
                       'stage': stage}
                if contacts_too:
                    gap['contact'] = next((c['id'] for c in self.contacts if {c['a']['route'], c['b']['route']} ==
                                           {a['route'], b['route']} and c['layer'] == 'one' and
                                           self._lies_on(c, a['point'])), None)
                picked.append(gap)
                if len(picked) >= GAP_PAIRS:
                    break
            out.extend(picked)
        out.sort(key=lambda g: (g['units'], g['a']['route']))
        for g in out:
            g['id'] = 'g' + contact_id(g['a'], g['b'])[1:]
            g['directions'] = {'%s>%s' % (g['a']['route'], g['b']['route']): 'unverified',
                               '%s>%s' % (g['b']['route'], g['a']['route']): 'unverified'}
        return out

    def find(self, ra, rb, kind=None):
        return [c for c in self.contacts if {c['a']['route'], c['b']['route']} == {ra, rb} and
                (kind is None or c['kind'] == kind) and c['a']['kind'] == c['b']['kind'] == 'route']

    def to_json(self, saved=None):
        routes = []
        for rid in self.order:
            r = self.routes[rid]
            row = {'id': rid, 'file': r['file'], 'where': r['where'], 'points': len(r['points']),
                   'group': self.group_of[rid], 'verified_group': self.verified_of[rid]}
            if saved:
                try:
                    raw = (Path(saved) / r['file']).read_bytes()
                    row.update(bytes=len(raw), fnv1a='%08x' % awpoint.fnv1a(raw))
                except OSError:
                    pass
            routes.append(row)
        return {'format': FORMAT, 'radii': {'join': JOIN_UNITS, 'same': SAME_UNITS, 'parallel': PARALLEL_UNITS,
                                            'cluster': CLUSTER_UNITS, 'stages': list(STAGES), 'bucket': BUCKET},
                'routes': routes, 'contacts': self.contacts, 'groups': self.groups, 'gaps': self.gaps,
                'tracks': [{'id': t.id, 'route': t.route, 'samples': len(t.points)} for t in self.tracks],
                'verified': {'meet': MEET_UNITS,
                             'traces': [{'id': t.id, 'route': t.route, 'from': t.meta['from'], 'to': t.meta['to'],
                                         'direction': t.meta['direction'], 'samples': len(t.points),
                                         'length': round(along(t.points)[-1], 1)} for t in self.traces],
                             'meetings': self.meetings, 'groups': self.verified_groups, 'gaps': self.verified_gaps,
                             'needed': self.needed, 'apart': self.apart}}


def at_words(a):
    at = a['at']
    return '%s %s' % (a['route'], 'point %d' % at['point'] if 'point' in at else 'leg %d at %.2f' % (
        at['leg'], at['share']))


def report_lines(st):
    kinds = {}
    for c in st.contacts:
        kinds[(c['kind'], c['found_on'])] = kinds.get((c['kind'], c['found_on']), 0) + 1
    lines = ['# route stitch: %d routes, %d contacts (%s), %d on another layer, %d hubs; the candidate graph: %d '
             'groups; %d gaps' % (
        len(st.order), len(st.contacts), ', '.join('%s %s %d' % (k, s, n) for (k, s), n in sorted(kinds.items())),
        sum(1 for c in st.contacts if c['layer'] == 'another'), len({c['hub'] for c in st.contacts if c['hub']}),
        len(st.groups), len(st.gaps))]
    for n, g in enumerate(st.groups):
        lines.append('group %d: %s' % (n, ' '.join(g)))
    for c in st.contacts:
        extra = ''
        if c.get('a_points'):
            extra = ' %s, points %s-%s of %s by %s-%s of %s, %d units%s' % (
                c['way'], c['a_points'][0], c['a_points'][1], c['a']['route'], c['b_points'][0], c['b_points'][1],
                c['b']['route'], c['length'], ', %d stretches inside' % len(c['inside']) if c.get('inside') else '')
        if c.get('points'):
            extra += ' (drawn points %d and %d %s apart)' % (c['points']['a'], c['points']['b'], c['points']['units'])
        lines.append('%s %s%s: %s - %s, %s units, rise %s (%s/%s), %s layer%s; evidence %s / %s' % (
            c['id'], c['kind'], extra, at_words(c['a']) if c['a']['kind'] == 'route' else c['a']['line'],
            at_words(c['b']) if c['b']['kind'] == 'route' else c['b']['line'], c['units'], c['rise'],
            c['a']['z_from'], c['b']['z_from'], c['layer'], ', hub ' + c['hub'] if c['hub'] else '',
            c['a']['evidence']['source'], c['b']['evidence']['source']))
    for g in st.gaps:
        lines.append('%s gap groups %d-%d stage %d: %s - %s, %s units, rise %s, %s layer' % (
            g['id'], g['groups'][0], g['groups'][1], g['stage'], at_words(g['a']), at_words(g['b']), g['units'],
            g['rise'], g['layer']))
    return lines + verified_lines(st)


def verified_lines(st):
    """The report of the verified graph: its traces, meetings, groups, and its gaps (those the candidate graph hid
    marked)."""
    both = sum(1 for m in st.meetings if set(m['directions'].values()) == {'verified'})
    one = sum(1 for m in st.meetings if list(m['directions'].values()).count('verified') == 1)
    hidden = [g for g in st.verified_gaps if g['hidden']]
    lines = ['# the verified graph: %d traces, %d meetings (%d verified both ways, %d one way, %d neither); %d groups; '
             '%d gaps, %d of them inside one candidate group (hidden by the candidate graph), %d at a drawn contact' % (
                 len(st.traces), len(st.meetings), both, one, len(st.meetings) - both - one, len(st.verified_groups),
                 len(st.verified_gaps), len(hidden), sum(1 for g in st.verified_gaps if g.get('contact')))]
    for n, g in enumerate(st.verified_groups):
        lines.append('verified group %d (candidate group %d): %s' % (n, st.group_of[g[0]], ' '.join(g)))
    for m in st.meetings:
        lines.append('%s meeting %s: %s - %s, %s apart, rise %s, at %s; %s%s' % (
            m['id'], ' '.join(m['routes']), _meet_words(m['a']), _meet_words(m['b']), m['units'], m['rise'],
            ' '.join('%g' % v for v in m['point']),
            ', '.join('%s %s' % kv for kv in sorted(m['directions'].items())),
            '; contacts ' + ' '.join(m['contacts']) if m['contacts'] else ''))
    need = set(st.needed)
    for g in st.verified_gaps:
        lines.append('%s verified gap groups %d-%d stage %d: %s - %s, %s units, rise %s, %s layer%s%s%s' % (
            g['id'], g['groups'][0], g['groups'][1], g['stage'], at_words(g['a']), at_words(g['b']), g['units'],
            g['rise'], g['layer'], ', at drawn contact ' + g['contact'] if g.get('contact') else '',
            ', HIDDEN by the candidate graph' if g['hidden'] else '', ', NEEDED' if g['id'] in need else ''))
    lines.append('# connectors still needed: %d (the fewest verified gaps on one layer, nearest first, joining every '
                 'verified group they reach); %d parts left apart: %s' % (
                     len(st.needed), len(st.apart), '; '.join(' '.join(p) for p in st.apart)))
    return lines


def _meet_words(end):
    at = end.get('at')
    if not at:
        return end['route']
    return '%s %s (%s from it)' % (end['route'], 'point %d' % at['point'] if 'point' in at else 'leg %d at %.2f' % (
        at['leg'], at['share']), at['units'])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('saved', help='the folder of saved routes and their index.txt')
    ap.add_argument('--spans', help='the walked evidence (tools/route_spans.py --out, --samples for the tracks)')
    ap.add_argument('--out', help='write the contacts, groups and gaps (format %s) here' % FORMAT)
    a = ap.parse_args(argv)
    try:
        routes, _, problems = route_network.load(a.saved)
    except ValueError as error:
        print('route_stitch: %s' % error, file=sys.stderr)
        return 2
    spans_doc = json.loads(Path(a.spans).read_text(encoding='utf-8')) if a.spans else None
    st = Stitch(routes, spans_doc)
    if a.out:
        Path(a.out).write_text(json.dumps(st.to_json(a.saved), indent=1) + '\n', encoding='utf-8', newline='\n')
    print('\n'.join(report_lines(st) + ['# ' + p for p in problems]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
