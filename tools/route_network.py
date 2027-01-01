#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""One road network from a folder of saved routes (the Toolkit Map's saved paths and their index.txt,
tools/waypoint_index.py): every current route is road, the routes are joined where they meet, and a walk between two
named places is planned over them and written as one waypoint file (docs/WAYPOINT_PATHS.md "The road network").

  python3 tools/route_network.py build SAVED [--map MAP] [--join UNITS] [--out NETWORK.json]
  python3 tools/route_network.py plan SAVED FROM TO [--map MAP] [--join UNITS] [--out FILE.awpoint]
  python3 tools/route_network.py report SAVED [--map MAP] [--join UNITS]

THE ROAD. Every index line that no other line replaces is a route (a line another one replaces is history and is left
out); a file that does not read is named and left out. A route's points are the network's points, its legs the roads
between them, each as long as its level (horizontal) distance: a point's Z is the height where it was drawn, a hint,
and the walk follows the ground. A route is walked as drawn and backwards too, except a leg that would climb steeper
than the engine's walk limit when walked backwards (46.4 degrees between its points' own heights,
route_checks.steep_legs; a leg on steps or stairs, known only with --map, goes both ways): that leg goes one way.

THE JOINS. Two routes in the same place (EXTERIOR, or the same INTERIOR "MAP") are joined where they meet:
  point     each point of one route joins the other route's nearest point within JOIN_UNITS (256, level);
  leg       a point of one route with no point of the other within JOIN_UNITS joins the other's nearest leg within it:
            a point is put on that leg where it comes nearest (its foot);
  crossing  two legs that cross where the two routes have no join within JOIN_UNITS: a point is put on both.
A join is a leg nobody drew, so it is made only where the route check would not list it as steep: a rise of at most a
step (STEP_UNITS, 34) or a slope of at most JOIN_SLOPE (30 degrees, route_checks.STEEP_DEGREES). A drawn point's height
is its own Z. A point put on a leg has none of its own: with --map it takes the map's ground height there (the land, or
the water's surface over it) when its leg is drawn on the ground at both ends and the spot is on no deck; otherwise it
stands for the range of its leg's two heights and the rise is the gap to that range. Each join says which height each
of its points was judged by (drawn, map ground, leg ends). With --map, a join whose line runs into a
placed object (map_paths.crossings: a wall, a gate, a building, stairs from the side) is not made, nor one with a point
on the ground under a deck while the other lies more than a step higher (one may be on the deck), nor a crossing on a
deck (which of the two legs is on it is not known). A join that climbs more than a step is not made either where the one
road lies over the other: where, no further than OVER_UNITS (512) along both from its ends, the two come within
BESIDE_UNITS (128) of each other on the level, more than a step apart in height and more steeply than can be walked
(tools/route_road_lut.py over, the roads table's own rule; the heights those of the spots there as above). A line from a
bridge to the road under it, drawn long enough, is a gentle slope through the air, with a map or without. Every join that
is not made is listed with why.

THE PLACES. A route's first point is named by its index line's from, its last point by its to; with --map also by the
named place whose cells hold it (the map's places.json: the game's own world map markers) and, for a FIND door at its
end, by the name of the place that door leads to. A place is asked for by its words as tools/waypoint_presets.py
place_words compares them (lower case, words apart), whole or the part before a comma or " (" ("Vivec" finds "Vivec,
Hlaalu"); or by a route: r045 is its first point as a start and its last point as an end, r045:12 its point 12.

THE PLAN is the shortest walk from any route end of the place FROM to any route end of the place TO (a route end both
places name is walked to, not from: "Balmora" to a house in Balmora), by level distance;
each join counts JOIN_UNITS more in the search, so the walk changes route only where that saves more than a join's
reach (no zigzag between two routes drawn along one road); the units printed are the walk's own. It is written as one
waypoint file:
  AWPOINT 1
  TITLE FROM to TO (planned)
  # pieces: r045 1-118, r047 2-18, r048 1-15, r049 1-99   each piece: the route and its points in the order walked;
  # pieces+ ...                                            18-2 backwards, 33.42 a point put on leg 33, 42 % along it
  # cut: ...                                               a stretch a join made the walk leave out (below)
  # from: FROM, # to: TO, # planned by: ...
  EXTERIOR
  FOLLOWGROUND on
  the points, each with its NOTE lines, then the last route's FIND when the walk ends at that route's last point
A CUT is a stretch two routes drawn along one road in opposite ways (a spur into a place and back out) make, which the
walk leaves out by a shorter join: it is named with its units and the place it led to, and the route that drew it still
walks it. The planned file is then checked as tools/route_checks.py checks a saved route (steep legs; with --map the
placed objects): a planned walk is NOT VERIFIED until a walk in the game has passed it.

THE REPORT: the groups of routes that are joined together with their places, every join (a run of joins along a road
two routes share as one line), the joins not made and why, the near misses (a route end that joins no route whose
point or leg lies within NEAR_UNITS, 2048: where a link may be missing), the one-way legs, and the lone pieces (routes
that join nothing).

THE NETWORK FILE (build --out, format aw-route-network-1): its rules, the routes, every point of the network (route,
index: its point number, 33.42 for a point put on leg 33; at: the same as the pieces write it; x, y, z; the places it
is named by), every leg one way at a time (from and to as places in the points list, units, cost: a join's units plus
JOIN_UNITS, kind road (with its route) or join), the joins, the joins not made and the groups.
Network.nearest(x, y, z, within) gives the nearest point of the network a walker at X Y Z can reach.

Exit 0 done; 1 plan: no walk joins the two places; 2 a folder without a readable index, an unknown place, a map that
is no map."""
import argparse
import heapq
import json
import math
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_scratch  # noqa: E402
import map_paths  # noqa: E402
import route_checks  # noqa: E402
import route_road_lut  # noqa: E402
import waypoint_index  # noqa: E402
from waypoint_presets import place_words  # noqa: E402

FORMAT = 'aw-route-network-1'
REPORT_HEADER = '# route network v1'
JOIN_UNITS = 256.0               # level units: a point this near another route's point or leg joins it
JOIN_SLOPE = route_checks.STEEP_DEGREES      # 30: a join no steeper than a leg the route check passes unlisted
STEP_UNITS = map_paths.STEP_UNITS            # 34: a rise climbed whatever the run (the engine's step)
WALK_LIMIT = route_checks.WALK_LIMIT         # 46.4: steeper than this a leg is not climbed
OVER_UNITS = route_road_lut.OVER_UNITS       # 512: how far along two routes from a join's ends one is looked for over the other
OVER_STEP = 128.0                # a long leg is looked at in parts of at most this (the map's own heights are so far apart)
NEAR_UNITS = 2048.0              # a route end this near a route it does not join is a near miss
PIECES = 'pieces'
CUT = 'cut'
ROUTE_QUERY = re.compile(r'^(r[0-9]{3,6})(?::([0-9]{1,6}))?$')
EPS = 1e-6
VERTS, VERTEX = 65, 128          # a land cell's heights: 65 x 65 points, 128 units apart (tools/game_map.py)
DRAWN, GROUND, LEG_ENDS = 'drawn', 'map ground', 'leg ends'     # where a point's height came from


class NetworkError(ValueError):
    """A request the network cannot answer (an unknown place or route); its text says why."""


def place_key(place):
    """A parsed .awpoint's place as one text: EXTERIOR or INTERIOR "MAP"."""
    return 'EXTERIOR' if place == 'EXTERIOR' else 'INTERIOR "%s"' % place[1]


def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def split(pos):
    """(k, t): POS as its leg k (0-based, from point k) and the share t along it (0 at a drawn point)."""
    k = int(math.floor(pos + EPS))
    t = pos - k
    return k, (0.0 if t < EPS else t)


def at(points, pos):
    """[x, y, z] of POINTS at position POS (a drawn point, or a point put on a leg)."""
    k, t = split(pos)
    if t == 0.0 or k >= len(points) - 1:
        return [float(v) for v in points[min(k, len(points) - 1)]]
    a, b = points[k], points[k + 1]
    return [a[i] + t * (b[i] - a[i]) for i in range(3)]


def height_range(points, pos):
    """(low, high): a drawn point's own height, or for a point put on a leg the range of its leg's two heights."""
    k, t = split(pos)
    if t == 0.0 or k >= len(points) - 1:
        z = points[min(k, len(points) - 1)][2]
        return z, z
    a, b = points[k][2], points[k + 1][2]
    return min(a, b), max(a, b)


def pos_text(pos):
    """POS as the pieces write it: a drawn point's number (1-based), or 33.42 for a point put on leg 33, 42 % along."""
    k, t = split(pos)
    if t == 0.0:
        return str(k + 1)
    return '%d.%02d' % (k + 1, min(99, max(1, int(t * 100))))


def foot(p, a, b):
    """(level distance, t) of the point of the leg A-B nearest P, t strictly inside the leg, or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dd = dx * dx + dy * dy
    if dd == 0:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / dd
    if not EPS < t < 1 - EPS:
        return None
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy), t


def cross(a, b, c, d):
    """(t, u) where the leg A-B crosses the leg C-D strictly inside both, or None (parallel legs never cross)."""
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if den == 0:
        return None
    qx, qy = c[0] - a[0], c[1] - a[1]
    t, u = (qx * sy - qy * sx) / den, (qx * ry - qy * rx) / den
    return (t, u) if EPS < t < 1 - EPS and EPS < u < 1 - EPS else None


def box_of(points, grow=0.0):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return [min(xs) - grow, min(ys) - grow, max(xs) + grow, max(ys) + grow]


def boxes_meet(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def in_box(p, box):
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def name_keys(name):
    """The words a place's name is found by: the whole name, and the part before a comma or " (" (place_words)."""
    keys = {place_words(name)}
    for sep in (',', ' ('):
        if sep in name:
            keys.add(place_words(name.split(sep, 1)[0]))
    keys.discard('')
    return keys


def one_way_legs(points, objects=None):
    """{leg (0-based): (rise, degrees)} of the legs that go one way: over the walk limit between their points' own
    heights (route_checks.steep_legs, not on stairs) and down as drawn, so walking them backwards would climb them."""
    out = {}
    for k, deg, over, stairs in route_checks.steep_legs(points, objects):
        a, b = points[k - 1], points[k]
        if over and not stairs and b[2] < a[2]:
            out[k - 1] = (a[2] - b[2], deg)
    return out


def judge(pa, ra, pb, rb, units, objects, crossing=False):
    """(rise, None) when a join between PA and PB ([x, y, z]; RA, RB their height ranges, height_range) UNITS apart
    may be made, else (rise, why not)."""
    rise = max(0.0, rb[0] - ra[1], ra[0] - rb[1])
    allow = max(STEP_UNITS, units * math.tan(math.radians(JOIN_SLOPE)))
    if rise > allow + EPS:
        return rise, 'a rise of %d over %d units (more than a step and steeper than %d degrees)' % (
            round(rise), round(units), JOIN_SLOPE)
    if objects:
        if crossing:
            deck = map_paths.deck_holds(pa[0], pa[1], objects)
            if deck:
                return rise, 'crosses on the deck of %s%s (which leg is on it is not known)' % (
                    deck['id'], ' (ref %d)' % deck['ref'] if deck['ref'] else '')
        elif units > 0:
            for h in map_paths.crossings([pa, pb], objects):
                what = h['id'] + (' (ref %d)' % h['ref'] if h['ref'] else '')
                if h['why'] == route_checks.UNDER_DECK:
                    if rise <= STEP_UNITS + EPS:
                        continue        # both at one level (both routes drawn at the ground there): no other deck
                    return rise, 'a point on the ground under the deck of %s, the other %d higher' % (what, rise)
                return rise, '%s %s' % (h['why'], what)
    return rise, None


class Ground:
    """The ground's height at a global point from a game map's heights layer (tools/game_map.py: each land cell's 65 x
    65 heights, 128 units apart, float32 little-endian, rows south to north; bilinear between them, as its LandHeights
    reads them), raised to the cell's water surface where the land lies under it (names.json); None where the map has
    no land."""

    def __init__(self, folder, pattern, water):
        self.folder, self.pattern, self.water, self.cells = Path(folder), pattern, water, {}

    def grid(self, cx, cy):
        if (cx, cy) not in self.cells:
            f = self.folder / self.pattern.replace('{x}', str(cx)).replace('{y}', str(cy))
            data = f.read_bytes() if f.is_file() else b''
            self.cells[cx, cy] = struct.unpack('<%df' % (VERTS * VERTS), data) if len(data) == 4 * VERTS * VERTS \
                else None
        return self.cells[cx, cy]

    def __call__(self, x, y):
        cx, cy = math.floor(x / map_paths.CELL), math.floor(y / map_paths.CELL)
        h = self.grid(cx, cy)
        if h is None:
            return None
        u, v = (x - cx * map_paths.CELL) / VERTEX, (y - cy * map_paths.CELL) / VERTEX
        i, j = min(int(u), VERTS - 2), min(int(v), VERTS - 2)
        fu, fv = u - i, v - j
        land = (h[j * VERTS + i] * (1 - fu) * (1 - fv) + h[j * VERTS + i + 1] * fu * (1 - fv) +
                h[(j + 1) * VERTS + i] * (1 - fu) * fv + h[(j + 1) * VERTS + i + 1] * fu * fv)
        water = self.water.get((cx, cy))
        return land if water is None else max(land, water)


def map_layers(map_folder):
    """(objects, places, ground) of the game map in MAP_FOLDER (tools/game_map.py make): the placed objects
    (route_checks.map_objects), the place markers ({'cells': {(cx, cy): [name]}, 'refs': {reference: name},
    'ids': {door id: {name}}}) and the Ground; places or ground None for a map made without them. A ValueError when
    it is no map."""
    objects = route_checks.map_objects(map_folder)
    folder = Path(map_folder)
    index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))     # read by map_objects already
    root = folder / index['root']
    layers = index['layers']
    ground = None
    if layers.get('heights'):
        water = {}
        if layers.get('names') and (root / layers['names']).is_file():
            try:
                for c in json.loads((root / layers['names']).read_text(encoding='utf-8')).get('cells') or []:
                    if c.get('water') is not None:
                        water[int(c['cell'][0]), int(c['cell'][1])] = float(c['water'])
            except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
                raise ValueError('%s: not read (%s)' % (root / layers['names'], error)) from None
        ground = Ground(root, layers['heights'], water)
    name = layers.get('places')
    f = root / name if name else None
    if f is None or not f.is_file():
        return objects, None, ground
    try:
        data = json.loads(f.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError('%s: not read (%s)' % (f, error)) from None
    cells, refs, ids = {}, {}, {}
    for p in data.get('places') or []:
        for c in p.get('cells') or []:
            cells.setdefault((int(c[0]), int(c[1])), []).append(str(p['name']))
    for d in data.get('doors') or []:
        refs[int(d.get('reference') or 0)] = str(d['name'])
        ids.setdefault(str(d.get('id', '')).casefold(), set()).add(str(d['name']))
    return objects, {'cells': cells, 'refs': refs, 'ids': ids}, ground


def load(folder):
    """(routes, history lines, problems) of the saved routes in FOLDER: one dict per index line no other line replaces
    whose file reads (id, file, title, from, to, place, points, notes, find), in the index's order. Raises ValueError
    for a folder without an index or an index that does not read (waypoint_index.read)."""
    folder = Path(folder)
    if not (folder / waypoint_index.INDEX).is_file():
        raise ValueError('%s: no %s (the saved routes\' index)' % (folder, waypoint_index.INDEX))
    rows = waypoint_index.read(folder)
    live = waypoint_index.current(rows)
    routes, problems = [], []
    for r in live:
        try:
            got = map_paths.parse_awpoint((folder / r['file']).read_text(encoding='utf-8'))
        except FileNotFoundError:
            problems.append('%s %s: the file is missing, left out' % (r['id'], r['file']))
            continue
        except (OSError, ValueError, UnicodeDecodeError) as error:
            problems.append('%s %s: not read (%s), left out' % (r['id'], r['file'], error))
            continue
        routes.append({'id': r['id'], 'file': r['file'], 'title': r['title'], 'from': r['from'], 'to': r['to'],
                       'place': got['place'], 'where': place_key(got['place']),
                       'points': [list(p) for p in got['points']], 'notes': got['notes'], 'find': got['find']})
    return routes, len(rows) - len(live), problems


class Network:
    """The road network of ROUTES (load): the joins, the points and legs, the names of the route ends."""

    def __init__(self, routes, objects=None, places=None, join=JOIN_UNITS, history=0, problems=(), folder=None,
                 map_folder=None, ground=None):
        self.routes = {r['id']: r for r in routes}
        self.order = [r['id'] for r in routes]
        self.objects, self.places, self.join, self.ground = objects, places, float(join), ground
        self._heights = {}
        self.history, self.problems = history, list(problems)
        self.folder, self.map_folder = folder, map_folder
        self.one_way = {rid: one_way_legs(r['points'], objects) for rid, r in self.routes.items()}
        self.joins, self.refused = [], []
        self._find_joins()
        self._graph()
        self.labels = self._labels()

    # ---- the heights ----

    def height(self, rid, pos):
        """(low, high, where from) of the height of route RID at POS: a drawn point's own Z (DRAWN); for a point put
        on a leg, with the map, the ground's height there (GROUND: the land, or the water's surface over it) when the
        leg is drawn on the ground at both its ends (each within a step of the ground there) and the spot is on no
        deck; else the range of its leg's two heights (LEG_ENDS)."""
        key = (rid, pos)
        if key not in self._heights:
            r = self.routes[rid]
            pts = r['points']
            k, t = split(pos)
            lo, hi = height_range(pts, pos)
            got = (lo, hi, DRAWN if t == 0.0 or k >= len(pts) - 1 else LEG_ENDS)
            if got[2] == LEG_ENDS and self.ground and r['where'] == 'EXTERIOR':
                p = at(pts, pos)
                ends = [self.ground(q[0], q[1]) for q in (pts[k], pts[k + 1])]
                g = self.ground(p[0], p[1])
                if g is not None and None not in ends and \
                        all(abs(q[2] - e) <= STEP_UNITS for q, e in zip((pts[k], pts[k + 1]), ends)) and \
                        not (self.objects and map_paths.deck_holds(p[0], p[1], self.objects)):
                    got = (g, g, GROUND)
            self._heights[key] = got
        return self._heights[key]

    def at(self, rid, pos):
        """[x, y, z] of route RID at POS: Z drawn, or for a point put on a leg the map's ground there (GROUND), else
        the leg's own height there between its end heights."""
        p = at(self.routes[rid]['points'], pos)
        lo, hi, how = self.height(rid, pos)
        if how == GROUND:
            p[2] = lo
        return p

    # ---- the joins ----

    def _about(self, rid, pos):
        """[(a spot, the next one, route, its position, the next one's)]: the ways of route RID within OVER_UNITS along it
        of POS, a long leg in parts."""
        pts, reach, out = self.routes[rid]['points'], max(OVER_UNITS, 2 * self.join), []
        for way in (-1, 1):
            here, left = pos, reach
            while left > EPS and (here > EPS if way < 0 else here < len(pts) - 1 - EPS):
                k = min(len(pts) - 2, split(here)[0]) if way > 0 else int(math.ceil(here - EPS)) - 1
                end, leg = float(k + (way > 0)), level(pts[k], pts[k + 1])
                units = leg * abs(end - here)
                if units > left:
                    end, units = here + way * left / leg, left
                parts = max(1, int(math.ceil(units / OVER_STEP)))
                spots = [here + (end - here) * i / parts for i in range(parts + 1)]
                out += [(at(pts, p), at(pts, q), rid, p, q) for p, q in zip(spots, spots[1:])]
                here, left = end, left - units
        return out

    def _apart(self, one, t, two, u):
        """How far apart in height two spots of the ways ONE and TWO (_about) are at the least, by what is known of each
        one's height (height)."""
        (alo, ahi, _), (blo, bhi, _) = (self.height(w[2], round(w[3] + s * (w[4] - w[3]), 6)) for w, s in ((one, t), (two, u)))
        return max(0.0, blo - ahi, alo - bhi)

    def _pairs(self, grow):
        """(A, B) of every two routes in the same place (A before B in the index) whose boxes come within GROW."""
        boxes = {rid: box_of(r['points'], grow) for rid, r in self.routes.items()}
        for i, a in enumerate(self.order):
            for b in self.order[i + 1:]:
                ra, rb = self.routes[a], self.routes[b]
                if ra['where'] == rb['where'] and boxes_meet(boxes[a], box_of(rb['points'])):
                    yield ra, rb

    def _find_joins(self):
        judged = {}

        def verdict(kind, ra, pa_pos, rb, pb_pos, units, crossing=False):
            key = ((ra['id'], pa_pos), (rb['id'], pb_pos))
            if key[0] > key[1]:
                key = (key[1], key[0])
            if key in judged:
                return judged[key]
            pa, pb = self.at(ra['id'], pa_pos), self.at(rb['id'], pb_pos)
            ha, hb = self.height(ra['id'], pa_pos), self.height(rb['id'], pb_pos)
            rise, why = judge(pa, ha[:2], pb, hb[:2], units, self.objects, crossing)
            if not why and rise > STEP_UNITS + EPS and \
                    route_road_lut.over(self._about(ra['id'], pa_pos), self._about(rb['id'], pb_pos), self._apart):
                why = 'a rise of %d where the one road lies over the other' % round(rise)
            (a, apos), (b, bpos) = key
            if (a, apos) != (ra['id'], pa_pos):
                pa, pb, ha, hb = pb, pa, hb, ha
            row = {'kind': kind, 'a': a, 'a_pos': apos, 'b': b, 'b_pos': bpos, 'units': units, 'rise': rise,
                   'at_a': pa, 'at_b': pb, 'a_height': ha[2], 'b_height': hb[2]}
            if why:
                row['why'] = why
            judged[key] = row
            return row

        for r1, r2 in self._pairs(self.join):
            pair = []
            for ra, rb in ((r1, r2), (r2, r1)):
                grown = box_of(rb['points'], self.join)
                pb = rb['points']
                for i, p in enumerate(ra['points']):
                    if not in_box(p, grown):
                        continue
                    cands = sorted((level(p, q), float(j)) for j, q in enumerate(pb)
                                   if abs(q[0] - p[0]) <= self.join and abs(q[1] - p[1]) <= self.join)
                    cands = [c for c in cands if c[0] <= self.join + EPS]
                    kind = 'point'
                    if not cands:
                        kind = 'leg'
                        for k in range(len(pb) - 1):
                            got = foot(p, pb[k], pb[k + 1])
                            if got and got[0] <= self.join + EPS:
                                cands.append((got[0], round(k + got[1], 6)))
                        cands.sort()
                    refused = None
                    for units, pos in cands:
                        row = verdict(kind, ra, float(i), rb, pos, units)
                        if 'why' not in row:
                            if all(row is not other for other in pair):
                                pair.append(row)
                            break
                        refused = refused or row
                    else:
                        if refused:
                            self.refused.append(refused)
            self.joins.extend(pair)
            # the crossings of the two routes' legs where they have no join near
            here = list(pair)
            pa, pb = r1['points'], r2['points']
            for i in range(len(pa) - 1):
                la = box_of([pa[i], pa[i + 1]])
                for k in range(len(pb) - 1):
                    if not boxes_meet(la, box_of([pb[k], pb[k + 1]])):
                        continue
                    got = cross(pa[i], pa[i + 1], pb[k], pb[k + 1])
                    if not got:
                        continue
                    spot = at(pa, i + got[0])
                    if any(level(spot, j['at_a']) <= self.join or level(spot, j['at_b']) <= self.join for j in here):
                        continue
                    row = verdict('crossing', r1, round(i + got[0], 6), r2, round(k + got[1], 6), 0.0, True)
                    if 'why' in row:
                        self.refused.append(row)
                    else:
                        self.joins.append(row)
                        here.append(row)
        seen, out = set(), []
        for r in self.refused:
            if id(r) not in seen:
                seen.add(id(r))
                out.append(r)
        self.refused = out

    # ---- the points and legs ----

    def _graph(self):
        stops = {rid: {float(k) for k in range(len(r['points']))} for rid, r in self.routes.items()}
        for j in self.joins:
            stops[j['a']].add(j['a_pos'])
            stops[j['b']].add(j['b_pos'])
        self.stops = {rid: sorted(s) for rid, s in stops.items()}
        self.edges = {}
        for rid, positions in self.stops.items():
            pts = self.routes[rid]['points']
            for p0, p1 in zip(positions, positions[1:]):
                units = level(at(pts, p0), at(pts, p1))
                self.edges.setdefault((rid, p0), []).append(((rid, p1), units, None))
                if split(p0)[0] not in self.one_way[rid]:
                    self.edges.setdefault((rid, p1), []).append(((rid, p0), units, None))
        for j in self.joins:
            a, b = (j['a'], j['a_pos']), (j['b'], j['b_pos'])
            self.edges.setdefault(a, []).append((b, j['units'], j))
            self.edges.setdefault(b, []).append((a, j['units'], j))

    def nodes(self):
        """Every point of the network as (route, position), route by route in the index's order."""
        return [(rid, pos) for rid in self.order for pos in self.stops[rid]]

    # ---- the names ----

    def _labels(self):
        out = {}

        def add(node, name):
            name = (name or '').strip()
            if name and name not in out.setdefault(node, []):
                out[node].append(name)
        for rid in self.order:
            r = self.routes[rid]
            pts = r['points']
            first, last = (rid, 0.0), (rid, float(len(pts) - 1))
            add(first, r['from'])
            add(last, r['to'])
            if self.places and r['where'] == 'EXTERIOR':
                for node, p in ((first, pts[0]), (last, pts[-1])):
                    for name in self.places['cells'].get(tuple(map_paths.cell_of(p[0], p[1])), []):
                        add(node, name)
                find = r['find']
                if find and find['kind'] == 'door':
                    if 'ref' in find:
                        add(last, self.places['refs'].get(find['ref']))
                    elif len(self.places['ids'].get(find['record'].casefold(), ())) == 1:
                        add(last, next(iter(self.places['ids'][find['record'].casefold()])))
        return out

    def place_names(self):
        """Every name a route end goes by, sorted by its words, each once."""
        seen = {}
        for names in self.labels.values():
            for n in names:
                seen.setdefault(place_words(n), n)
        return [seen[k] for k in sorted(seen)]

    def resolve(self, query, end):
        """[(node, name)] of QUERY as the start (END 'from') or the end ('to') of a walk: a route (r045: its first
        point as a start, its last as an end; r045:12 its point 12) or a place's name (name_keys). Raises
        NetworkError for none."""
        text = (query or '').strip()
        m = ROUTE_QUERY.match(text)
        if m:
            r = self.routes.get(m.group(1))
            if r is None:
                raise NetworkError('%s is not a current route of the network' % m.group(1))
            n = len(r['points'])
            if m.group(2):
                k = int(m.group(2))
                if not 1 <= k <= n:
                    raise NetworkError('%s has points 1 to %d, not %d' % (r['id'], n, k))
                return [((r['id'], float(k - 1)), '%s point %d' % (r['id'], k))]
            pos = 0.0 if end == 'from' else float(n - 1)
            name = (r['from'] if end == 'from' else r['to']) or r['id']
            return [((r['id'], pos), name)]
        key = place_words(text)
        out = []
        for node, names in self.labels.items():
            for n in names:
                if key and key in name_keys(n):
                    out.append((node, n))
                    break
        if not out:
            raise NetworkError('no route end is named "%s"; the places: %s' % (text, '; '.join(self.place_names())))
        return sorted(out)

    # ---- the walks ----

    def shortest(self, sources, targets):
        """(walked units, [node, ...]) of the shortest walk from any of SOURCES to any of TARGETS (each join
        JOIN_UNITS more in the search), or None."""
        targets = set(targets)
        best, prev, done = {}, {}, set()
        heap = []
        for s in sorted(set(sources)):
            best[s] = (0.0, 0.0)
            heapq.heappush(heap, (0.0, 0.0, s))
        while heap:
            cost, walked, node = heapq.heappop(heap)
            if node in done:
                continue
            done.add(node)
            if node in targets:
                path = [node]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return walked, path[::-1]
            for nxt, units, join in self.edges.get(node, ()):
                c = cost + units + (self.join if join else 0.0)
                if nxt not in best or c < best[nxt][0] - EPS:
                    best[nxt] = (c, walked + units)
                    prev[nxt] = node
                    heapq.heappush(heap, (c, walked + units, nxt))
        return None

    def plan(self, start, end):
        """The walk from START to END (resolve): {pieces, cuts, points, notes, find, units, from, to, place, path},
        or None when no walk joins them. NetworkError for an unknown place or one route end named by both."""
        froms, tos = self.resolve(start, 'from'), self.resolve(end, 'to')
        ends = {n for n, _ in tos}
        sources = [n for n, _ in froms if n not in ends]       # a route end both names: walked to, not from
        if not sources:
            raise NetworkError('"%s" and "%s" name the same route end' % (start, end))
        got = self.shortest(sources, ends)
        if got is None:
            return None
        units, path = got
        name_from = dict(froms)[path[0]]
        name_to = dict(tos)[path[-1]]
        runs = []
        for node in path:
            if runs and runs[-1][0] == node[0]:
                runs[-1][1].append(node[1])
            else:
                runs.append((node[0], [node[1]]))
        pieces, points, notes = [], [], []
        for rid, positions in runs:
            r = self.routes[rid]
            walked = sum(level(at(r['points'], p0), at(r['points'], p1)) for p0, p1 in zip(positions, positions[1:]))
            pieces.append({'route': rid, 'title': r['title'], 'first': positions[0], 'last': positions[-1],
                           'units': walked, 'text': piece_text(rid, positions[0], positions[-1])})
            for pos in positions:
                p = [int(round(v)) for v in self.at(rid, pos)]
                k, t = split(pos)
                own = list(r['notes'][k]) if t == 0.0 else []
                if points and points[-1][:2] == p[:2]:
                    notes[-1] = (notes[-1] + [n for n in own if n not in notes[-1]])[:map_paths.MAX_NOTES]
                    continue
                points.append(p)
                notes.append(own)
        last = runs[-1]
        lr = self.routes[last[0]]
        find = None
        if lr['find'] and last[1][-1] == float(len(lr['points']) - 1) and (len(last[1]) == 1 or
                                                                            last[1][-1] > last[1][0]):
            find = lr['find']
        return {'pieces': pieces, 'cuts': self.cuts(runs), 'points': points, 'notes': notes, 'find': find,
                'units': units, 'from': name_from, 'to': name_to, 'place': self.routes[path[0][0]]['place'],
                'path': path}

    def cuts(self, runs):
        """The spurs the walk of RUNS ([(route, [position, ...]), ...]) leaves out where it changes route: route A
        left at p for B at q while a join ties A beyond p (the way A went on) to B before q (the way B came), and that
        join is at A's last point that way or at B's first point that way: two routes drawn along one road in opposite
        ways to a route end (into a place and back out), which the join at p and q cuts short. One dict a cut."""
        out = []
        for (ra, pa), (rb, pb) in zip(runs, runs[1:]):
            if len(pa) < 2 or len(pb) < 2:
                continue
            p, q = pa[-1], pb[0]
            da, db = (1 if pa[-1] > pa[-2] else -1), (1 if pb[1] > pb[0] else -1)
            end_a = float(len(self.routes[ra]['points']) - 1) if da > 0 else 0.0
            start_b = 0.0 if db > 0 else float(len(self.routes[rb]['points']) - 1)
            far = None
            for j in self.joins:
                if {j['a'], j['b']} != {ra, rb}:
                    continue
                x, y = (j['a_pos'], j['b_pos']) if j['a'] == ra else (j['b_pos'], j['a_pos'])
                if (x - p) * da > EPS and (q - y) * db > EPS and (x == end_a or y == start_b) and \
                        (far is None or (x - p) * da > (far[0] - p) * da):
                    far = (x, y, j)
            if far is None:
                continue
            x, y, j = far
            along_a = abs(self._along(ra, p, x))
            along_b = abs(self._along(rb, y, q))
            ends, owners = [], []
            for rid, pos, way, end in ((ra, x, 'to', end_a), (rb, y, 'from', start_b)):
                if pos == end:
                    names = self.labels.get((rid, pos), [])
                    ends += names
                    owners.append((rid, way, names))
            out.append({'a': ra, 'a_from': p, 'a_to': x, 'b': rb, 'b_from': y, 'b_to': q,
                        'units': along_a + j['units'] + along_b, 'by': self._join_between(ra, p, rb, q),
                        'places': sorted(set(ends), key=place_words), 'routes': owners,
                        'text': '%s and %s' % (piece_text(ra, p, x), piece_text(rb, y, q))})
        return out

    def _along(self, rid, p0, p1):
        """The level units along route RID from position P0 to P1 (either way), through its drawn points."""
        lo, hi = min(p0, p1), max(p0, p1)
        stops = [lo] + [float(k) for k in range(int(math.floor(lo)) + 1, int(math.ceil(hi - EPS)) + 1)
                        if lo < k < hi] + [hi]
        pts = self.routes[rid]['points']
        return sum(level(at(pts, s0), at(pts, s1)) for s0, s1 in zip(stops, stops[1:]))

    def _join_between(self, ra, p, rb, q):
        for j in self.joins:
            if (j['a'], j['a_pos'], j['b'], j['b_pos']) in ((ra, p, rb, q), (rb, q, ra, p)):
                return j
        return None

    def nearest(self, x, y, z, within=None, where='EXTERIOR'):
        """The point of the network nearest X Y (level) within WITHIN units (JOIN_UNITS by default) that a walker at
        X Y Z can reach by the join rule (judge: a rise of a step, or no steeper than JOIN_SLOPE, a point put on a leg
        standing for its leg's height range; with the map, nothing placed in between), among the routes in WHERE:
        {route, at (pos_text), position, x, y, z, units, rise}, or None. Where a walk is stuck, this is the road to
        step back onto."""
        within = self.join if within is None else float(within)
        here = [x, y, z]
        best = None
        for rid in self.order:
            r = self.routes[rid]
            if r['where'] != where or not in_box(here, box_of(r['points'], within)):
                continue
            for pos in self.stops[rid]:
                p = self.at(rid, pos)
                units = level(here, p)
                if units > within + EPS or (best and units >= best['units']):
                    continue
                rise, why = judge(here, (z, z), p, self.height(rid, pos)[:2], units, self.objects)
                if why is None:
                    best = {'route': rid, 'at': pos_text(pos), 'position': pos, 'x': p[0], 'y': p[1], 'z': p[2],
                            'units': units, 'rise': rise}
        return best

    # ---- what is joined ----

    def groups(self):
        """[[route, ...], ...]: the routes joined together, largest first, each in the index's order."""
        parent = {rid: rid for rid in self.order}

        def top(r):
            while parent[r] != r:
                parent[r] = parent[parent[r]]
                r = parent[r]
            return r
        for j in self.joins:
            a, b = top(j['a']), top(j['b'])
            if a != b:
                parent[b] = a
        out = {}
        for rid in self.order:
            out.setdefault(top(rid), []).append(rid)
        return sorted(out.values(), key=lambda g: (-len(g), self.order.index(g[0])))

    def group_places(self, group):
        seen = {}
        for rid in group:
            r = self.routes[rid]
            for pos in (0.0, float(len(r['points']) - 1)):
                for n in self.labels.get((rid, pos), []):
                    seen.setdefault(place_words(n), n)
        return [seen[k] for k in sorted(seen)]

    def length(self, rid):
        pts = self.routes[rid]['points']
        return sum(level(a, b) for a, b in zip(pts, pts[1:]))

    def near_misses(self):
        """[{a, end ('start' or 'end'), position, b, b_at, units}]: a route end with no join to another route B
        whose nearest point or leg lies over the join distance but within NEAR_UNITS, and no join of the two within
        NEAR_UNITS of that end (where a link may be missing). Nearest first."""
        out = []
        for ra in self.order:
            r = self.routes[ra]
            pts = r['points']
            for word, pos in (('start', 0.0), ('end', float(len(pts) - 1))):
                if word == 'end' and pos == 0.0:
                    continue
                p = pts[int(pos)]
                for rb in self.order:
                    o = self.routes[rb]
                    if rb == ra or o['where'] != r['where'] or not in_box(p, box_of(o['points'], NEAR_UNITS)):
                        continue
                    if any({j['a'], j['b']} == {ra, rb} and
                           level(p, j['at_a'] if j['a'] == ra else j['at_b']) <= NEAR_UNITS for j in self.joins):
                        continue
                    best = min((level(p, q), float(k)) for k, q in enumerate(o['points']))
                    for k in range(len(o['points']) - 1):
                        got = foot(p, o['points'][k], o['points'][k + 1])
                        if got and got[0] < best[0]:
                            best = (got[0], round(k + got[1], 6))
                    if self.join < best[0] <= NEAR_UNITS:
                        out.append({'a': ra, 'end': word, 'position': pos, 'b': rb, 'b_at': best[1],
                                    'units': best[0]})
        return sorted(out, key=lambda m: (m['units'], m['a'], m['b']))

    # ---- the network file ----

    def to_json(self):
        nodes = self.nodes()
        index = {n: i for i, n in enumerate(nodes)}
        points = []
        for rid, pos in nodes:
            p = self.at(rid, pos)
            k, t = split(pos)
            row = {'route': rid, 'index': k + 1 if t == 0.0 else round(pos + 1, 4), 'at': pos_text(pos),
                   'x': round(p[0], 1), 'y': round(p[1], 1), 'z': round(p[2], 1)}
            if t != 0.0:
                row['height'] = self.height(rid, pos)[2]
            if (rid, pos) in self.labels:
                row['places'] = self.labels[(rid, pos)]
            points.append(row)
        legs = []
        for node in nodes:
            for nxt, units, join in self.edges.get(node, ()):
                leg = {'from': index[node], 'to': index[nxt], 'units': round(units, 1),
                       'cost': round(units + (self.join if join else 0.0), 1), 'kind': 'join' if join else 'road'}
                if not join:
                    leg['route'] = node[0]
                legs.append(leg)
        return {
            'format': FORMAT,
            'folder': str(self.folder) if self.folder else None,
            'map': str(self.map_folder) if self.map_folder else None,
            'rules': {'join_units': self.join, 'join_slope_degrees': JOIN_SLOPE, 'step_units': STEP_UNITS,
                      'walk_limit_degrees': round(WALK_LIMIT, 1), 'join_cost': self.join,
                      'near_units': NEAR_UNITS, 'distance': 'level (horizontal) units; a point\'s z is a hint'},
            'history_lines': self.history,
            'problems': self.problems,
            'routes': [{'id': rid, 'file': r['file'], 'title': r['title'], 'from': r['from'], 'to': r['to'],
                        'place': r['where'], 'points': len(r['points']), 'units': round(self.length(rid), 1),
                        'one_way_legs': [k + 1 for k in sorted(self.one_way[rid])]}
                       for rid, r in ((i, self.routes[i]) for i in self.order)],
            'points': points,
            'legs': legs,
            'joins': [join_json(j) for j in self.joins],
            'not_made': [dict(join_json(j), why=j['why']) for j in self.refused],
            'groups': self.groups(),
        }


def join_json(j):
    return {'kind': j['kind'], 'a': j['a'], 'a_at': pos_text(j['a_pos']), 'b': j['b'], 'b_at': pos_text(j['b_pos']),
            'units': round(j['units'], 1), 'rise': round(j['rise'], 1), 'a_height': j['a_height'],
            'b_height': j['b_height']}


def piece_text(rid, first, last):
    """'r045 1-118', 'r047 18-2' (backwards), 'r050 33.42-41', or 'r047 5' for one point."""
    if first == last:
        return '%s %s' % (rid, pos_text(first))
    return '%s %s-%s' % (rid, pos_text(first), pos_text(last))


def build(folder, map_folder=None, join=JOIN_UNITS):
    """The Network of the saved routes in FOLDER (with the game map in MAP_FOLDER: its objects and places)."""
    routes, history, problems = load(folder)
    objects = places = ground = None
    if map_folder:
        objects, places, ground = map_layers(map_folder)
    return Network(routes, objects, places, join, history, problems, folder, map_folder, ground)


def plan_text(net, plan):
    """The waypoint file of PLAN (Network.plan)."""
    title = waypoint_index.field('title', '%s to %s (planned)' % (plan['from'], plan['to']))
    head = map_paths.note_lines(PIECES, ', '.join(p['text'] for p in plan['pieces']))
    for c in plan['cuts']:
        head += map_paths.note_lines(CUT, cut_text(c))
    head += [map_paths.comment_line('from: ' + plan['from']), map_paths.comment_line('to: ' + plan['to']),
             '# planned by: tools/route_network.py from the saved routes (join %d units); not walked' % net.join]
    place = None if plan['place'] == 'EXTERIOR' else ('INTERIOR', plan['place'][1])
    return map_paths.awpoint_text(plan['points'], title=title, head=head, place=place, notes=plan['notes'],
                                  find=plan['find'], followground=True)


def cut_text(c):
    words = '%s left out, %d units' % (c['text'], round(c['units']))
    if c['places']:
        words += ' (the way to %s and back)' % '; '.join(c['places'])
    if c['by']:
        words += ', by the join %s %s - %s %s, %d units' % (c['by']['a'], pos_text(c['by']['a_pos']), c['by']['b'],
                                                         pos_text(c['by']['b_pos']), round(c['by']['units']))
    walked = ['%s itself still walks %s %s' % (rid, way, '; '.join(names)) for rid, way, names in c['routes'] if names]
    return words + '; ' + (', '.join(walked) if walked else 'the routes themselves still walk it')


def end_word(net, rid, pos):
    n = len(net.routes[rid]['points']) - 1
    return ' (start)' if pos == 0.0 else ' (end)' if pos == float(n) else ''


def join_line(net, j):
    """One join: its two points, kind, units and rise, and for a point put on a leg where its height came from."""
    words = {GROUND: 'at the map\'s ground height', LEG_ENDS: 'between its leg\'s end heights'}
    heights = ['%s %s %s' % (j[s], pos_text(j[s + '_pos']), words[j[s + '_height']])
               for s in ('a', 'b') if j[s + '_height'] != DRAWN]
    return '%s %s%s - %s %s%s: %s, %d units, rise %d%s' % (
        j['a'], pos_text(j['a_pos']), end_word(net, j['a'], j['a_pos']), j['b'], pos_text(j['b_pos']),
        end_word(net, j['b'], j['b_pos']), j['kind'], round(j['units']), round(j['rise']),
        ' (%s)' % ', '.join(heights) if heights else '')


def join_runs(joins):
    """JOINS grouped by their two routes, each pair's joins in runs along a road the two share: the next join one
    point or less further on the first route and two or less on the other. [[join, ...], ...] in the order found."""
    by = {}
    for j in joins:
        by.setdefault((j['a'], j['b']), []).append(j)
    out = []
    for rows in by.values():
        rows = sorted(rows, key=lambda j: (j['a_pos'], j['b_pos']))
        run = [rows[0]]
        for j in rows[1:]:
            if j['a_pos'] - run[-1]['a_pos'] <= 1.0 + EPS and abs(j['b_pos'] - run[-1]['b_pos']) <= 2.0 + EPS:
                run.append(j)
            else:
                out.append(run)
                run = [j]
        out.append(run)
    return out


def report_text(net):
    """The report: groups, joins, joins not made, near misses, one-way legs, lone pieces."""
    lines = ['%s: %d current route(s) of %s, %d history line(s) left out; map: %s' % (
        REPORT_HEADER, len(net.order), net.folder, net.history,
        ('%s (%d placed objects, %s)' % (net.map_folder, len(net.objects or []),
                                         'its places' if net.places else 'no places')) if net.map_folder else 'none'),
        '# a join: a point within %d level units of another route\'s point (else of its leg), or two legs that cross; '
        'a rise of at most %d or %d degrees' % (net.join, STEP_UNITS, JOIN_SLOPE) +
        ('; none through a placed object or under a deck' if net.objects else ''),
        '# positions: a drawn point\'s number; 33.42 is a point put on leg 33, 42 % along it']
    lines += ['# problem: %s' % p for p in net.problems]
    groups = net.groups()
    lines.append('')
    lines.append('groups: %d (routes joined together)' % len(groups))
    for n, g in enumerate(groups, 1):
        lines.append('  group %d: %d route(s), %d units: %s' % (n, len(g), round(sum(net.length(r) for r in g)),
                                                               ' '.join(g)))
        lines.append('    places: %s' % ('; '.join(net.group_places(g)) or '-'))
    runs = join_runs(net.joins)
    lines.append('')
    lines.append('joins: %d (%s)' % (len(net.joins), ', '.join(
        '%d %s' % (sum(1 for j in net.joins if j['kind'] == k), k) for k in ('point', 'leg', 'crossing'))))
    for run in runs:
        if len(run) == 1:
            lines.append('  ' + join_line(net, run[0]))
        else:
            a, b = run[0], run[-1]
            lines.append('  %s %s-%s along %s %s-%s: %d joins, %d to %d units' % (
                a['a'], pos_text(a['a_pos']), pos_text(b['a_pos']), a['b'], pos_text(a['b_pos']),
                pos_text(b['b_pos']), len(run), round(min(j['units'] for j in run)),
                round(max(j['units'] for j in run))))
    lines.append('')
    lines.append('joins not made: %d' % len(net.refused))
    for j in sorted(net.refused, key=lambda j: (j['a'], j['a_pos'], j['b'])):
        lines.append('  %s: %s' % (join_line(net, j), j['why']))
    misses = net.near_misses()
    lines.append('')
    lines.append('near misses: %d (a route end that joins no route whose point or leg is within %d units)' % (
        len(misses), NEAR_UNITS))
    for m in misses:
        names = net.labels.get((m['a'], m['position']), [])
        lines.append('  %s %s (%s%s) is %d units from %s %s%s' % (
            m['a'], pos_text(m['position']), m['end'], ': ' + '; '.join(names) if names else '', round(m['units']),
            m['b'], pos_text(m['b_at']), end_word(net, m['b'], m['b_at'])))
    lines.append('')
    ways = [(rid, k, v) for rid in net.order for k, v in sorted(net.one_way[rid].items())]
    lines.append('one-way legs: %d (walked only as drawn: backwards they would climb over the %.1f degree walk '
                 'limit)' % (len(ways), WALK_LIMIT))
    for rid, k, (rise, deg) in ways:
        lines.append('  %s leg %d (points %d-%d): down %d at %d degrees as drawn' % (rid, k + 1, k + 1, k + 2,
                                                                                      round(rise), deg))
    lone = [g[0] for g in groups if len(g) == 1]
    lines.append('')
    lines.append('lone pieces: %d (routes that join nothing)' % len(lone))
    for rid in lone:
        r = net.routes[rid]
        lines.append('  %s %s (%s to %s)' % (rid, r['title'], r['from'] or '-', r['to'] or '-'))
    return '\n'.join(lines) + '\n'


def summary(net):
    kinds = ', '.join('%d %s' % (sum(1 for j in net.joins if j['kind'] == k), k) for k in ('point', 'leg', 'crossing'))
    groups = net.groups()
    return ('route network: %d route(s) (%d history line(s) left out), %d points, %d one-way leg(s); %d join(s) '
            '(%s), %d not made; %d group(s), %d lone piece(s)' % (
                len(net.order), net.history, len(net.nodes()), sum(len(v) for v in net.one_way.values()),
                len(net.joins), kinds, len(net.refused), len(groups), sum(1 for g in groups if len(g) == 1)))


def check_lines(path, objects):
    """The route check (route_checks.check_route) of the waypoint file PATH, as lines."""
    got = route_checks.check_route(path, objects)
    return ['check: map check: %s' % got['map_check'],
            'check: walkable pieces: %s' % ('-' if got['walkable'] is None else got['walkable']),
            'check: to look at: %s' % ('; '.join(got['look']) or '-'),
            'check: steep legs (points): %s' % route_checks.steep_text(got['steep']),
            'check: ends: %s' % got['ends'],
            'check: NOT VERIFIED: a planned walk counts once a walk in the game has passed it']


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('build', 'plan', 'report'):
        p = sub.add_parser(name)
        p.add_argument('folder', help='the folder of saved routes and their index.txt')
        if name == 'plan':
            p.add_argument('start', metavar='FROM', help='a place (as the route ends are named) or a route (r045, '
                                                         'r045:12)')
            p.add_argument('end', metavar='TO')
        p.add_argument('--map', help='the game map folder (tools/game_map.py make): its placed objects and places')
        p.add_argument('--join', type=float, default=JOIN_UNITS, help='the join distance in level units (default '
                                                                      '%d)' % JOIN_UNITS)
        if name != 'report':
            p.add_argument('--out', help='the network file (build) or the planned waypoint file (plan) to write')
    a = ap.parse_args(argv)
    try:
        net = build(a.folder, a.map, a.join)
    except (OSError, ValueError) as error:
        print('route network: %s' % error, file=sys.stderr)
        return 2
    if a.cmd == 'report':
        print(report_text(net), end='')
        return 0
    if a.cmd == 'build':
        print(summary(net))
        for p in net.problems:
            print('problem: %s' % p)
        if a.out:
            Path(a.out).write_text(json.dumps(net.to_json(), indent=1) + '\n', encoding='utf-8', newline='\n')
            print('wrote %s' % a.out)
        return 0
    try:
        plan = net.plan(a.start, a.end)
    except NetworkError as error:
        print('route network: %s' % error, file=sys.stderr)
        return 2
    if plan is None:
        groups = net.groups()
        where = []
        for q, end in ((a.start, 'from'), (a.end, 'to')):
            found = sorted({n for node, _ in net.resolve(q, end) for n, grp in enumerate(groups, 1) if node[0] in grp})
            where.append('"%s" in group %s' % (q, ', '.join(str(n) for n in found)))
        print('route network: no walk joins "%s" and "%s" (%s; route_network.py report lists the groups)' % (
            a.start, a.end, ', '.join(where)))
        return 1
    try:
        text = plan_text(net, plan)
    except ValueError as error:
        print('route network: the planned walk is not a waypoint file: %s' % error, file=sys.stderr)
        return 2
    print('plan: %s to %s: %d units, %d points, %d piece(s)' % (plan['from'], plan['to'], round(plan['units']),
                                                               len(plan['points']), len(plan['pieces'])))
    for p in plan['pieces']:
        print('  %-18s %6d units  %s' % (p['text'], round(p['units']), p['title']))
    for c in plan['cuts']:
        print('cut: ' + cut_text(c))
    with build_scratch.scratch_dir('route-plan-') as tmp:            # the run's scratch folder, not the system temp
        path = Path(a.out) if a.out else tmp / 'planned.awpoint'
        path.write_text(text, encoding='utf-8', newline='\n')
        for line in check_lines(path, net.objects):
            print(line)
    if a.out:
        print('wrote %s' % a.out)
    else:
        print(text, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
