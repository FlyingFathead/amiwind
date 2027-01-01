#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The roads table (AWVR1, id1/route-roads.lut; WALK-STUCK-NEAREST-ROAD-77): the validated stretches of
tools/route_stretch_lut.py joined into one graph of roads, for a debug walk that plans from any place to any place over
the roads that passed in play (engine/aga/src/aw_roadplan.h, docs/WAYPOINT_PATHS.md "The roads"). The stretches table
holds where every walk stood; this one holds which stretch leads to which and how long each is. Nothing of it is
resident: a plan reads it and is freed before the walk begins.

It is made from the stretches table's own bytes, never from another source: its header carries that table's hash, and
the reader refuses a pair that does not belong together. Nothing is added to what was walked but the joins.

THE ROADS. A chain is a run of one route's legs whose walked samples follow each other: a leg goes on into the next when
its last sample and the next one's first lie within SPACING (64) of each other on the level and within a step in height.
Each leg is the stretch walked the way the route is drawn, or the one walked back when only that is there. A chain may be
taken both ways, though its walk went one: that the other goes as well is concluded from its slopes, never seen, and a
plan counts it apart. Where a step of its walk fell by more than a step (STEP_UNITS, 34) and more steeply than the
engine's walk limit (WALK_LIMIT, 46.4 degrees) it goes one way, as it was walked; a stretch that was walked the
other way there is then a chain of its own. A place is a spot on a chain where a plan can begin or end: every point a
walk's own check counted, every spot a join meets, and one at least every PLACE_UNITS (1024) along the way. A junction is
a place where a plan can turn: a chain's two ends, a join, each end of a way that goes one way only, and one more where
the way from the last would not fit its row. A plan holds the junctions and the joins alone; the places are read past it
once, a piece at a time, for the nearest to where it begins and ends.

THE JOINS (tools/route_network.py's rules, on the walked places). Each counted point of one route joins every other route
that passes within JOIN_UNITS (256, level) of it, at that route's nearest spot: a counted point unless a sample is more
than SNAP_UNITS (64) nearer (a place less, and never a longer way than the rule allows). Two routes whose ways cross
where they have no join within JOIN_UNITS are joined at the crossing's nearest two samples. Two chains of one route are
joined where both hold the same point. A join is a way nobody walked, so each of them is made only over a rise of at most
a step, or a slope of at most JOIN_SLOPE (30 degrees); and a slope is no way where one of the two lies over the other:
where they come within BESIDE_UNITS (128) of each other, no further than OVER_UNITS (512) along both from the join's ends, more
than a step apart in height and more steeply than can be walked. A line from a bridge to the road under it, drawn long
enough, is a gentle slope through the air: no bridge joins the road under it. A join goes both ways and counts
JOIN_UNITS more than its length, so a plan changes road only where that saves more than a join's reach. Where two routes
run side by side (from join to join as long, within BESIDE_UNITS (128)) only the first join of the run, its last and one
every RUN_UNITS (2048) between are kept: the others lead nowhere the kept ones do not. A join is where the roads come near
enough, never proof that the ground between is open: the walk checks that before it takes one.

File (big-endian, the Amiga's order; every number unsigned unless it says i16):
  header 40: "AWVR", u16 version 1, u16 what a join counts more than its length (256), u32 places, u32 junctions, u32
             join rows, u32 chains, u32 the stretches of its stretches table, u32 that table's own hash (its header's),
             u32 FNV-1a of the junction rows and the join rows as stored, u32 FNV-1a of the place rows
  junction rows x 8, chain by chain, along each chain by its route's point numbers: u16 its place row, u16 the units to
             the chain's next junction (0 at a chain's end), u16 its first join row (they run to the next junction's
             first), u16 marks of the way to the next junction: ALONG 1 it goes that way only, AGAINST 2 only back
  join rows x 4, by their junction, then by the one they lead to, each once: u16 the junction it leads to, u16 what it
             costs, its length and the header's more (every join twice, once from each of its two junctions)
  place rows x 12, chain by chain as the junctions: i16 x, i16 y (the original's units over 16, to the nearest), i16 z,
             u16 the units walked to the next place (0 at a chain's end), u16 stretch, u16 spot: the sample's index along
             that stretch (bits 0 to 10), BACK 0x0800 (the chain runs against the stretch as it was walked), ONE_WAY
             0x1000 (the way to the next place is walked only as its stretch was), SWIM 0x2000 (its stretch swam), END
             0x4000 (a chain's last place), 0x8000 always 0
The size is exactly 40 + 8 junctions + 4 join rows + 12 places. The way from a place to the next follows its stretch from
its sample to the next place's sample, or to the stretch's end when the next place lies on another stretch.

read_table() makes the reader's checks (aw_roadplan.h AW_VRHeader, AW_VRLoadStep) and names a refusal by the reader's own
code (WHY): its magic (NOT_A_TABLE), version (OLD, NEWER), counts (COUNTS), size (SIZE), a plan over it that would take
more than PLAN_MOST bytes (BIG), another stretches table than the one given (PAIR), a hash of its rows (HASH), a junction
row (JUNCTION_BAD), a join row (JOIN_BAD) or a place row (PLACE_BAD) that is none. check_table() adds what only the two
tables together show.

  python3 tools/route_road_lut.py write --stretches route-stretches.lut --out route-roads.lut [--report FILE]
  python3 tools/route_road_lut.py check FILE --stretches route-stretches.lut [--json]
Exit 0; 1 a table refused, one with a problem, or nothing to write; 2 an input that does not read.
"""
import argparse
import hashlib
import json
import math
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_stretch_lut as stretch  # noqa: E402

NAME = 'route-roads.lut'
MAGIC = b'AWVR'
VERSION = 1
HEADER = struct.Struct('>4sHHIIIIIIII')
JUNCTION = struct.Struct('>HHHH')
JOIN = struct.Struct('>HH')
PLACE = struct.Struct('>hhhHHH')
UNIT = 16                            # a place's x and y are kept over this
ALONG, AGAINST = 1, 2
SAMPLE_MASK = 0x07FF
BACK, ONE_WAY, SWIM, END = 0x0800, 0x1000, 0x2000, 0x4000
FLAGS = BACK | ONE_WAY | SWIM | END
MAX_PLACES, MAX_JOINS = 0xFFFE, 0xFFFE
SEARCH_BYTES = 10                    # what one plan keeps a junction beside the rows (aw_roadplan.h AW_VR_SEARCH)
BUFFER = 341 * 12                    # and the piece of the place rows it reads at a time (AW_VR_BUFFER)
PLAN_OWN = 4344                      # and its own numbers: aw_vr_plan_t on the Amiga (AW_VR_PLAN_OWN)
PLAN_MOST = 131072                   # the most one plan's block may take, all of it (AW_VR_PLAN_MOST)
EDGE_MOST = 60000                    # the units between two junctions at most: a junction row's u16
# tools/route_network.py's rules (tests/test_route_road_lut.py holds the two together)
JOIN_UNITS = 256.0
STEP_UNITS = 34.0
JOIN_SLOPE = 30.0
WALK_LIMIT = math.degrees(math.atan(math.sqrt(1 - 0.69 * 0.69) / 0.69))    # 46.4, a floor's least normal Z 0.69
SNAP_UNITS = 64.0
PLACE_UNITS = 1024.0
BESIDE_UNITS, RUN_UNITS = 128.0, 2048.0
OVER_UNITS = 2 * JOIN_UNITS          # how far along two roads from a sloped join's ends one is looked for over the other
WHY = ('OK', 'MISSING', 'SHORT', 'NOT_A_TABLE', 'OLD', 'NEWER', 'COUNTS', 'SIZE', 'BIG', 'PAIR', 'HASH', 'JUNCTION_BAD',
       'JOIN_BAD', 'PLACE_BAD', 'READ')
KEY_FORM = 'route roads table key 1'
assert (HEADER.size, JUNCTION.size, JOIN.size, PLACE.size) == (40, 8, 4, 12)


class Refused(ValueError):
    """A table the reader refuses: WHY its code (one of WHY), the words why."""

    def __init__(self, why, words):
        assert why in WHY, why
        super().__init__('%s: %s' % (why, words))
        self.why, self.words = why, words


def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def may_join(a, b):
    """True when a join between the places A and B keeps the rule: near enough, and no steeper than it allows."""
    d = level(a, b)
    return d <= JOIN_UNITS and abs(b[2] - a[2]) <= max(STEP_UNITS, d * math.tan(math.radians(JOIN_SLOPE)))


def steep(units, rise):
    """True when a climb of RISE over UNITS on the level is more than a step and more than can be walked."""
    return rise > STEP_UNITS and rise > math.tan(math.radians(WALK_LIMIT)) * units


def fell(a, b):
    """True when the walk from A to B fell further than it could climb back."""
    return steep(level(a, b), a[2] - b[2])


def plan_bytes(junctions, joins):
    """One plan's block, all of it: its own numbers, the rows it holds, what the search keeps a junction, the piece of
    place rows it reads (aw_roadplan.h AW_VRPlanBlock)."""
    return PLAN_OWN + (JUNCTION.size + SEARCH_BYTES) * junctions + JOIN.size * joins + BUFFER


# ---------------------------------------------------------------------------------------------------- the roads
def stretches_of(tab):
    """[{route, from, to, swim, samples}] of the stretches table's view TAB (route_stretch_lut.read_table), by number."""
    out = [None] * tab['header']['stretches']
    for c in tab['cells']:
        if 'why' in c:
            raise ValueError('cell %d,%d of the stretches table is refused: %s' % (c['cx'], c['cy'], c['words']))
        for p in c['pieces']:
            s = out[p['stretch']]
            if s is None:
                s = out[p['stretch']] = {'route': p['route'], 'from': p['from'], 'to': p['to'], 'swim': False,
                                         'samples': [None] * p['total']}
            s['swim'] = s['swim'] or bool(p['flags'] & stretch.SWIM)
            s['samples'][p['first']:p['first'] + p['count']] = [tuple(q) for q in p['samples']]
    for n, s in enumerate(out):
        if s is None or None in s['samples']:
            raise ValueError('stretch %d of the stretches table is not whole' % n)
    return out


class Chain:
    """A run of one route's legs: LEGS, each {n: its stretch, back, swim, pts: its samples along the chain}, POINT the
    number of its first point. A place on it is (leg, sample along the chain); a leg's last sample is the next leg's
    first when there is one (place)."""

    def __init__(self, route, point):
        self.route, self.point, self.legs = route, point, []
        self.line = None

    def place(self, leg, k):
        if k == len(self.legs[leg]['pts']) - 1 and leg + 1 < len(self.legs):
            return leg + 1, 0
        return leg, k

    def at(self, leg, k):
        return self.legs[leg]['pts'][k]

    def ways(self):
        """[(the sample's (leg, sample), its spot, the next one's, how far along the chain it is)]: the way from each sample
        to the next, from a leg's last to the next leg's first as well."""
        if self.line is None:
            spots = [((g, k), p) for g, one in enumerate(self.legs) for k, p in enumerate(one['pts'])]
            self.line, run = [], 0.0
            for (at, p), (_, q) in zip(spots, spots[1:]):
                self.line.append((at, p, q, run))
                run += level(p, q)
        return self.line

    def about(self, leg, k):
        """[(a spot, the next one)]: the ways within OVER_UNITS along the chain of the sample K of LEG."""
        ways = self.ways()
        n = sum(len(one['pts']) for one in self.legs[:leg]) + k
        here = ways[n][3] if n < len(ways) else ways[-1][3] + level(*ways[-1][1:3])
        lo = hi = n
        while lo and ways[lo - 1][3] + level(*ways[lo - 1][1:3]) >= here - OVER_UNITS:
            lo -= 1
        while hi < len(ways) and ways[hi][3] <= here + OVER_UNITS:
            hi += 1
        return [w[1:3] for w in ways[lo:hi]]

    def points(self):
        """[((leg, sample), the route's point number)] of the counted points."""
        out = [((i, 0), self.point + i) for i in range(len(self.legs))]
        return out + [((len(self.legs) - 1, len(self.legs[-1]['pts']) - 1), self.point + len(self.legs))]


def follows(a, b):
    """True when leg B goes on where leg A ended."""
    p, q = a['pts'][-1], b['pts'][0]
    return level(p, q) <= stretch.SPACING and abs(p[2] - q[2]) <= STEP_UNITS


def chains_of(stretches):
    """([Chain], left): the chains of STRETCHES, route by route in the table's order, and the stretches LEFT out:
    [{stretch, why}] (a second walk of a leg that adds no way, or one too far out for a place row)."""
    legs, left = {}, []
    for n, s in enumerate(stretches):
        far = [p for p in s['samples'] if not all(-32768 <= round(v / UNIT) <= 32767 for v in p[:2])]
        if far:
            left.append({'stretch': n, 'why': 'its place %d %d is past what a place row holds' % far[0][:2]})
            continue
        if len(s['samples']) < 2 or len(s['samples']) > SAMPLE_MASK + 1:
            left.append({'stretch': n, 'why': '%d samples' % len(s['samples'])})
            continue
        legs.setdefault((s['route'], min(s['from'], s['to'])), {})[s['to'] < s['from']] = n

    def leg(n):
        s = stretches[n]
        back = s['to'] < s['from']
        return {'n': n, 'back': back, 'swim': s['swim'], 'pts': s['samples'][::-1] if back else s['samples']}
    chains, spare = [], []
    for route, low in sorted(legs):
        two = legs[route, low]
        main = leg(two[False] if False in two else two[True])
        last = chains[-1] if chains else None
        if not (last and last.route == route and last.point + len(last.legs) == low and follows(last.legs[-1], main)):
            last = Chain(route, low)
            chains.append(last)
        last.legs.append(main)
        if len(two) == 2:
            if any(fell(a, b) for a, b in zip(main['pts'], main['pts'][1:])):
                other = Chain(route, low)
                other.legs.append(leg(two[True]))
                spare.append(other)
            else:
                left.append({'stretch': two[True], 'why': 'its leg is walked both ways along stretch %d' % two[False]})
    return sorted(chains + spare, key=lambda c: (c.route, c.point, c.legs[0]['back'])), left


def shares(a, b, c, d):
    """(t, u): how far along the way A to B and the way C to D the two cross, 0 to 1, or None."""
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if den == 0:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    return (t, u) if 0 <= t <= 1 and 0 <= u <= 1 else None


def crossing(a, b, c, d):
    """The place (x, y) where the way A to B crosses the way C to D, or None."""
    met = shares(a, b, c, d)
    return met and tuple(a[i] + met[0] * (b[i] - a[i]) for i in range(2))


def nearest(a, b, c, d):
    """[(units on the level, t, u)] of the spots where the ways A to B and C to D come nearest, T and U the shares along
    them: where they cross, else from each end of the one to the nearest spot of the other."""
    met = shares(a, b, c, d)
    if met:
        return [(0.0,) + met]
    out = []
    for p, q, r, end, first in ((a, c, d, 0.0, True), (b, c, d, 1.0, True), (c, a, b, 0.0, False), (d, a, b, 1.0, False)):
        run = level(q, r) ** 2
        t = min(1.0, max(0.0, ((p[0] - q[0]) * (r[0] - q[0]) + (p[1] - q[1]) * (r[1] - q[1])) / run)) if run else 0.0
        out.append((level(p, [q[i] + t * (r[i] - q[i]) for i in range(2)]),) + ((end, t) if first else (t, end)))
    return out


def between(one, t, two, u):
    """How far apart in height the way ONE (a spot, the next one) at its share T and the way TWO at U are."""
    (a, b), (c, d) = one, two
    return abs(a[2] + t * (b[2] - a[2]) - c[2] - u * (d[2] - c[2]))


def over(ones, twos, apart=between):
    """True when of two roads the one lies over the other: somewhere on their ways ONES and TWOS, the stretches of the two
    near a join's ends (at most OVER_UNITS along each), they come within BESIDE_UNITS on the level, more than a step apart
    in height and more steeply than can be walked. A way's first two values are its two ends; APART(way, t, way, u) says
    how far apart in height two spots are. Both the roads table and tools/route_network.py ask this one."""
    return any(units <= BESIDE_UNITS and steep(units, apart(p, t, q, u))
               for p in ones for q in twos for units, t, u in nearest(*p[:2], *q[:2]))


def lies_over(ca, a, cb, b):
    """True when a join of the place A of the chain CA and the place B of the chain CB climbs more than a step where the
    one road lies over the other."""
    return abs(ca.at(*a)[2] - cb.at(*b)[2]) > STEP_UNITS and over(ca.about(*a), cb.about(*b))


def joins_of(chains):
    """The joins of CHAINS: a sorted list of ((chain, leg, sample), (chain, leg, sample)), the lower first."""
    side = JOIN_UNITS
    grid = {}                                    # the samples by square: [(chain, leg, sample)]
    counted = [dict(c.points()) for c in chains]
    for i, c in enumerate(chains):
        for g, one in enumerate(c.legs):
            for k, p in enumerate(one['pts']):
                if c.place(g, k) == (g, k):
                    grid.setdefault((p[0] // side, p[1] // side), []).append((i, g, k))

    def near(p, reach=1):
        cx, cy = p[0] // side, p[1] // side
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                yield from grid.get((cx + dx, cy + dy), ())
    out = set()

    def add(a, b):
        out.add((min(a, b), max(a, b)))
    for i, c in enumerate(chains):
        for (g, k), number in counted[i].items():
            p = c.at(g, k)
            best = {}                            # the other route: ((how far, a point first), its place)
            for j, h, m in near(p):
                other = chains[j]
                if j == i or not may_join(p, other.at(h, m)):
                    continue
                point = counted[j].get((h, m))
                if other.route == c.route:
                    # one point, two chains, unless the one walk stood on a floor over the other's
                    if point == number and not lies_over(c, (g, k), other, (h, m)):
                        add((i, g, k), (j, h, m))
                    continue
                d = level(p, other.at(h, m))
                cost = (d if point is not None else d + SNAP_UNITS, point is None, (j, h, m))
                if (other.route not in best or cost < best[other.route]) and not lies_over(c, (g, k), other, (h, m)):
                    best[other.route] = cost
            for cost in best.values():
                add((i, g, k), cost[2])
    # where two ways cross with no join of their two routes near
    places = {}                                  # two routes: the places of their joins
    for a, b in out:
        ra, rb = chains[a[0]].route, chains[b[0]].route
        places.setdefault((min(ra, rb), max(ra, rb)), []).extend(chains[x[0]].at(*x[1:]) for x in (a, b))
    ways = {}                                    # the ways between two samples by the squares they touch
    for i, c in enumerate(chains):
        for n, (_, p, q, _) in enumerate(c.ways()):
            for x in range(int(min(p[0], q[0]) // side), int(max(p[0], q[0]) // side) + 1):
                for y in range(int(min(p[1], q[1]) // side), int(max(p[1], q[1]) // side) + 1):
                    ways.setdefault((x, y), []).append((i, n))
    met = {}                                     # each pair of ways that cross, once: the spot
    for here in ways.values():
        for s, a in enumerate(here):
            for b in here[s + 1:]:
                ca, cb = chains[a[0]], chains[b[0]]
                if ca.route == cb.route or (a, b) in met:
                    continue
                spot = crossing(*ca.ways()[a[1]][1:3], *cb.ways()[b[1]][1:3])
                if spot:
                    met[a, b] = spot
    for (a, b), spot in sorted(met.items()):
        ca, cb = chains[a[0]], chains[b[0]]
        pair = places.setdefault((min(ca.route, cb.route), max(ca.route, cb.route)), [])
        if any(level(spot, p) <= JOIN_UNITS for p in pair):
            continue
        # a leg's last sample is kept as the next leg's first, up to a step higher or lower: judged there
        ends = [[c.place(*at) for at in ((g, k), (g, k + 1) if k + 1 < len(c.legs[g]['pts']) else (g + 1, 0))]
                for c, (g, k) in ((ca, ca.ways()[a[1]][0]), (cb, cb.ways()[b[1]][0]))]
        for _, x, y in sorted((level(ca.at(*x), cb.at(*y)), x, y) for x in ends[0] for y in ends[1]):
            p, q = ca.at(*x), cb.at(*y)
            if may_join(p, q) and not lies_over(ca, x, cb, y):
                add((a[0],) + x, (b[0],) + y)
                pair += [p, q]
                break
    return sorted(thinned(chains, out))


def thinned(chains, joins):
    """JOINS without the middle ones of a run: two routes side by side from join to join keep the first, the last and
    one every RUN_UNITS. A way that goes one way only ends a run: past it a join may be the only way back."""
    along = []                                   # each chain: {(leg, sample): (units from its start, falls before it)}
    for c in chains:
        at, run, falls = {}, 0.0, 0
        for g, one in enumerate(c.legs):
            for k, p in enumerate(one['pts']):
                if k:
                    q = one['pts'][k - 1]
                    run += level(q, p)
                    falls += fell(p, q) if one['back'] else fell(q, p)
                at[c.place(g, k)] = (run, falls)
        along.append(at)
    pairs = {}
    for a, b in joins:
        pairs.setdefault((a[0], b[0]), []).append((along[a[0]][a[1:]], along[b[0]][b[1:]], a, b))
    kept = set()
    for rows in pairs.values():
        rows.sort()
        run = []
        for k, r in enumerate(rows):
            run.append(r)
            if k + 1 < len(rows):
                n = rows[k + 1]
                da, db = n[0][0] - r[0][0], abs(n[1][0] - r[1][0])
                if da <= RUN_UNITS and abs(da - db) <= BESIDE_UNITS and n[0][1] == r[0][1] and n[1][1] == r[1][1]:
                    continue
            last = None
            for m, one in enumerate(run):
                if last is None or m == len(run) - 1 or one[0][0] - last >= RUN_UNITS:
                    kept.add(one[2:])
                    last = one[0][0]
            run = []
    return kept


def graph_of(stretches):
    """{places, junctions, joins, chains, left}: the graph of STRETCHES. A place {at, route, point, stretch, sample,
    back, swim, end, units, one_way}: UNITS and ONE_WAY of the way to the next place. A junction {place, units, marks}.
    JOINS [(junction, junction, cost)], the lower first."""
    chains, left = chains_of(stretches)
    joins = joins_of(chains)
    stops = [dict.fromkeys(spot for spot, _ in c.points()) for c in chains]      # each chain's places
    for a, b in joins:
        for i, g, k in (a, b):
            stops[i][g, k] = None
    places, number = [], {}
    for i, c in enumerate(chains):
        points = dict(c.points())
        for g, one in enumerate(c.legs):
            cuts = sorted({k for h, k in stops[i] if h == g} | {len(one['pts']) - 1})
            more = []
            for a, b in zip(cuts, cuts[1:]):     # one at least every PLACE_UNITS
                run = 0.0
                for k in range(a + 1, b):
                    run += level(one['pts'][k - 1], one['pts'][k])
                    if run + level(one['pts'][k], one['pts'][k + 1]) > PLACE_UNITS:
                        more.append(k)
                        run = 0.0
            cuts = sorted(cuts + more)
            last = g + 1 == len(c.legs)
            for a, b in zip(cuts, cuts[1:] + [None]):
                if b is None and not last:
                    break                        # the next leg's first place stands there
                total = len(one['pts'])
                way = one['pts'][a:b + 1] if b is not None else []
                units = sum(level(p, q) for p, q in zip(way, way[1:]))
                if b == total - 1 and not last:
                    units += level(way[-1], c.legs[g + 1]['pts'][0])
                # as it was walked: along the chain, or against it when the stretch runs back
                fall = any(fell(q, p) if one['back'] else fell(p, q) for p, q in zip(way, way[1:]))
                number[i, g, a] = len(places)
                places.append({'at': one['pts'][a], 'route': c.route, 'point': points.get((g, a)), 'stretch': one['n'],
                               'sample': total - 1 - a if one['back'] else a, 'back': one['back'], 'swim': one['swim'],
                               'end': b is None, 'units': 0 if b is None else max(1, round(units)), 'one_way': fall})
    joined = {number[x] for join in joins for x in join}
    junctions, on = [], {}
    begins, units = True, 0
    for k, p in enumerate(places):
        if begins or p['end'] or k in joined or marks(p) != marks(places[k - 1]) or units + p['units'] > EDGE_MOST:
            if not begins:
                junctions[-1]['units'] = units
            on[k] = len(junctions)
            junctions.append({'place': k, 'units': 0, 'marks': marks(p)})
            units = 0
        units += p['units']
        begins = p['end']
    found = []
    for a, b in joins:
        a, b = sorted((number[a], number[b]))
        found.append((on[a], on[b], round(level(places[a]['at'], places[b]['at'])) + int(JOIN_UNITS)))
    return {'places': places, 'junctions': junctions, 'joins': sorted(found), 'chains': len(chains), 'left': left}


def marks(p):
    """A junction row's marks of the way that begins at the place P."""
    return 0 if not p['one_way'] else AGAINST if p['back'] else ALONG


def build(data):
    """(the roads table's bytes, report) of the stretches table's bytes DATA."""
    tab = stretch.read_table(data)
    graph = graph_of(stretches_of(tab))
    places, junctions = graph['places'], graph['junctions']
    if not places:
        raise ValueError('no road to write')
    both = sorted([(a, b, c) for a, b, c in graph['joins']] + [(b, a, c) for a, b, c in graph['joins']])
    takes = plan_bytes(len(junctions), len(both))
    if len(places) > MAX_PLACES or len(both) > MAX_JOINS or takes > PLAN_MOST:
        raise ValueError('the roads are more than a plan takes: %d places, %d junctions, %d join rows, a plan of %d bytes '
                         '(%d at most)' % (len(places), len(junctions), len(both), takes, PLAN_MOST))
    held, first = [], 0
    for k, j in enumerate(junctions):
        held.append(JUNCTION.pack(j['place'], j['units'], first, j['marks']))
        while first < len(both) and both[first][0] == k:
            first += 1
    held = b''.join(held + [JOIN.pack(b, c) for _, b, c in both])
    rows = []
    for p in places:
        x, y, z = p['at']
        if not -32768 <= z <= 32767 or p['units'] > 0xFFFF:
            raise ValueError('a place at %d %d %d, %d units to the next, does not fit its row' % (x, y, z, p['units']))
        rows.append(PLACE.pack(int(math.floor(x / UNIT + 0.5)), int(math.floor(y / UNIT + 0.5)), z, p['units'],
                               p['stretch'], p['sample'] | (BACK if p['back'] else 0) | (SWIM if p['swim'] else 0) |
                               (ONE_WAY if p['one_way'] else 0) | (END if p['end'] else 0)))
    rows = b''.join(rows)
    head = HEADER.pack(MAGIC, VERSION, int(JOIN_UNITS), len(places), len(junctions), len(both), graph['chains'],
                       tab['header']['stretches'], tab['header']['index_hash'], stretch.fnv1a(held), stretch.fnv1a(rows))
    out = head + held + rows
    ends = {j['place'] for j in junctions if places[j['place']]['end']}
    return out, {'bytes': len(out), 'places': len(places), 'junctions': len(junctions), 'joins': len(graph['joins']),
                 'chains': graph['chains'], 'routes': len({p['route'] for p in places}), 'plan_bytes': takes,
                 'one_way': sum(p['one_way'] for p in places), 'units': sum(p['units'] for p in places),
                 'longest': max(p['units'] for p in places), 'left': graph['left'],
                 'groups': groups_of(len(junctions), [k for k, j in enumerate(junctions) if j['place'] not in ends],
                                     [j[:2] for j in graph['joins']])}


def groups_of(count, on, joins):
    """The sizes, in junctions, of the groups of roads that hang together, the largest first (ON: those with a next)."""
    up = list(range(count))

    def top(k):
        while up[k] != k:
            up[k] = up[up[k]]
            k = up[k]
        return k
    for a, b in [(k, k + 1) for k in on] + list(joins):
        up[top(a)] = top(b)
    size = {}
    for k in range(count):
        size[top(k)] = size.get(top(k), 0) + 1
    return sorted(size.values(), reverse=True)


# ---------------------------------------------------------------------------------------------------- the reader
def read_table(data, pair=None):
    """{header, places, junctions, joins} as the engine's reader sees DATA; Refused by its code. A join row (its
    junction, the one it leads to, its cost). PAIR: the header of the stretches table it stands beside
    (route_stretch_lut.read_header), checked when given."""
    if len(data) < HEADER.size:
        raise Refused('SHORT', '%d bytes: shorter than the header' % len(data))
    magic, version, more, np, nj, nr, nc, ns, own, held, rows = HEADER.unpack_from(data)
    if magic != MAGIC:
        raise Refused('NOT_A_TABLE', 'it starts %r, not %r' % (magic, MAGIC))
    if version != VERSION:
        raise Refused('OLD' if version < VERSION else 'NEWER', 'version %d, this reads %d' % (version, VERSION))
    if not (more and 2 <= np <= MAX_PLACES and 2 <= nj <= np and nr <= MAX_JOINS and not nr & 1 and 1 <= nc <= nj // 2 and
            1 <= ns <= stretch.MAX_STRETCHES):
        raise Refused('COUNTS', '%d places, %d junctions, %d join rows, %d chains, %d stretches, %d a join' % (
            np, nj, nr, nc, ns, more))
    at = HEADER.size + JUNCTION.size * nj + JOIN.size * nr
    if len(data) != at + PLACE.size * np:
        raise Refused('SIZE', '%d bytes, the counts make %d' % (len(data), at + PLACE.size * np))
    if plan_bytes(nj, nr) > PLAN_MOST:
        raise Refused('BIG', 'a plan of %d bytes, %d at most' % (plan_bytes(nj, nr), PLAN_MOST))
    if pair and (own, ns) != (pair['index_hash'], pair['stretches']):
        raise Refused('PAIR', 'made from the stretches table %08x of %d, not %08x of %d' % (
            own, ns, pair['index_hash'], pair['stretches']))
    if stretch.fnv1a(data[HEADER.size:at]) != held:
        raise Refused('HASH', 'its junctions and joins do not hash to %08x' % held)
    junctions = [dict(zip(('place', 'units', 'first', 'marks'), JUNCTION.unpack_from(data, HEADER.size + 8 * k)))
                 for k in range(nj)]
    ends = 0
    for k, j in enumerate(junctions):
        prev = junctions[k - 1] if k else {'place': -1, 'units': 0, 'first': 0}
        if (j['place'] <= prev['place'] or j['place'] >= np or j['first'] < prev['first'] or j['first'] > nr or
                (not k and (j['place'] or j['first'])) or j['marks'] & ~3 or j['marks'] == 3 or
                (not j['units'] and (j['marks'] or not prev['units'])) or
                (not prev['units'] and j['place'] != prev['place'] + 1) or (k == nj - 1 and j['units'])):
            raise Refused('JUNCTION_BAD', 'junction row %d: %r' % (k, j))
        ends += not j['units']
    if ends != nc:
        raise Refused('JUNCTION_BAD', '%d chains end, the header says %d' % (ends, nc))
    joins = []
    for k, j in enumerate(junctions):
        for r in range(j['first'], junctions[k + 1]['first'] if k + 1 < nj else nr):
            joins.append((k,) + JOIN.unpack_from(data, HEADER.size + 8 * nj + 4 * r))
    known = set(joins)
    for k, (a, b, cost) in enumerate(joins):
        if b >= nj or a == b or (k and joins[k - 1][:2] >= (a, b)) or (b, a, cost) not in known or \
                not more <= cost <= 2 * more:
            raise Refused('JOIN_BAD', 'join row %d: %d to %d for %d' % (k, a, b, cost))
    if len(joins) != nr:
        raise Refused('JOIN_BAD', '%d join rows are no junction\'s' % (nr - len(joins)))
    places, on, units = [], -1, 0
    for k in range(np):
        x, y, z, way, s, spot = PLACE.unpack_from(data, at + PLACE.size * k)
        p = {'at': (x * UNIT, y * UNIT, z), 'units': way, 'stretch': s, 'sample': spot & SAMPLE_MASK,
             'back': bool(spot & BACK), 'one_way': bool(spot & ONE_WAY), 'swim': bool(spot & SWIM),
             'end': bool(spot & END)}
        prev = places[-1] if places and not places[-1]['end'] else None
        if on + 1 < nj and junctions[on + 1]['place'] == k:
            good = on < 0 or units == junctions[on]['units']
            on, units = on + 1, 0
        else:
            good = not p['end']                  # a chain ends at a junction
        units += way
        if (not good or spot & 0x8000 or s >= ns or p['end'] != (way == 0) or p['end'] != (not junctions[on]['units']) or
                marks(p) != junctions[on]['marks'] or
                (prev and prev['stretch'] == s and (prev['back'] != p['back'] or (
                    p['sample'] >= prev['sample'] if p['back'] else p['sample'] <= prev['sample'])))):
            raise Refused('PLACE_BAD', 'place row %d: %r' % (k, p))
        places.append(p)
    if stretch.fnv1a(data[at:]) != rows:
        raise Refused('HASH', 'its places do not hash to %08x' % rows)
    return {'header': {'places': np, 'junctions': nj, 'joins': nr, 'chains': nc, 'stretches': ns, 'pair': own,
                       'join': more, 'size': len(data), 'plan_bytes': plan_bytes(nj, nr)},
            'places': places, 'junctions': junctions, 'joins': joins}


def check_table(data, stretches):
    """Problems only the two tables together show, [words]: a place that is not at its stretch's sample, a way whose
    units are not its samples', a one-way mark its fall does not make, a join that breaks the rule or costs another, or
    that leads from a road to one that lies over it."""
    st = stretch.read_table(stretches)
    tab = read_table(data, st['header'])
    held, problems = stretches_of(st), []
    places, junctions = tab['places'], tab['junctions']

    def spot(p):
        s = held[p['stretch']]['samples']
        return s[p['sample']] if p['sample'] < len(s) else None
    for k, p in enumerate(places):
        at = spot(p)
        if at is None or max(abs(at[0] - p['at'][0]), abs(at[1] - p['at'][1])) > UNIT / 2 or at[2] != p['at'][2]:
            problems.append('place %d at %r is not sample %d of stretch %d' % (k, p['at'], p['sample'], p['stretch']))
            continue
        if p['end']:
            continue
        m, s = places[k + 1], held[p['stretch']]['samples']
        last = m['sample'] if m['stretch'] == p['stretch'] else (0 if p['back'] else len(s) - 1)
        lo, hi = min(p['sample'], last), max(p['sample'], last)
        way = s[lo:hi + 1]
        units = sum(level(a, b) for a, b in zip(way, way[1:]))
        gap = 0.0
        if m['stretch'] != p['stretch'] and spot(m):
            gap = level(s[last], spot(m))
            if gap > stretch.SPACING or held[m['stretch']]['route'] != held[p['stretch']]['route']:
                problems.append('place %d: its chain goes on %d units away' % (k, gap))
        if max(1, round(units + gap)) != p['units']:
            problems.append('place %d: %d units to the next, its samples make %d' % (k, p['units'], round(units + gap)))
        if any(fell(a, b) for a, b in zip(way, way[1:])) != p['one_way']:
            problems.append("place %d: its one-way mark is not its samples'" % k)
    chains, where = chains_of(held)[0], {}
    for c in chains:
        for g, one in enumerate(c.legs):
            total = len(one['pts'])
            for k in range(total):
                where[one['n'], total - 1 - k if one['back'] else k] = c, (g, k)
    for a, b, cost in tab['joins']:
        one, two = (places[junctions[x]['place']] for x in (a, b))
        p, q = spot(one), spot(two)
        if a > b or not (p and q):
            continue
        if not (may_join(p, q) and cost == round(level(p, q)) + tab['header']['join']):
            problems.append('the join of junctions %d and %d, for %d, breaks the rule' % (a, b, cost))
        elif lies_over(*where[one['stretch'], one['sample']], *where[two['stretch'], two['sample']]):
            problems.append('the join of junctions %d and %d leads from a road to one that lies over it' % (a, b))
    return problems


def table_of(stretches):
    """(data, report) of the roads of the stretches table's bytes STRETCHES; ValueError when it shows a problem: the
    image never ships a table that fails its checks."""
    data, report = build(stretches)
    problems = check_table(data, stretches)
    if problems:
        raise ValueError('the roads table shows %d problems: %s' % (len(problems), '; '.join(problems[:3])))
    return data, dict(report, sha256=hashlib.sha256(data).hexdigest(),
                      stretches_sha256=hashlib.sha256(stretches).hexdigest())


def table_key(stretches, root=ROOT):
    """The table's key: the stretches table's bytes and the code that builds the roads from them, never the version
    (route_stretch_lut.table_key)."""
    import code_key
    code = code_key.code_key([('tools/route_road_lut.py', 'table_of')], root=root)
    value = {'form': KEY_FORM, 'stretches_sha256': hashlib.sha256(stretches).hexdigest(), 'code': code['digest'],
             'uncertain': code['uncertain']}
    return dict(value, key=hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest())


def words(report):
    return ('%s, %d bytes: %d places, %d junctions and %d joins on %d chains of %d routes, %d units of road in %d groups '
            '(the largest %d junctions), %d ways walked one way only; one plan takes %d bytes' % (
                NAME, report['bytes'], report['places'], report['junctions'], report['joins'], report['chains'],
                report['routes'], report['units'], len(report['groups']), report['groups'][0], report['one_way'],
                report['plan_bytes']))


def image_step(id1, out=None):
    """The image's roads table: id1/NAME from the stretches table route_stretch_lut.image_step just wrote there, its
    report beside the others in OUT (route-roads-table.json). A table that fails its checks stops the build. One core,
    about a second; nothing of it is resident (read when a debug walk plans, freed after)."""
    t0 = time.time()
    raw = (Path(id1) / stretch.NAME).read_bytes()
    data, report = table_of(raw)
    (Path(id1) / NAME).write_bytes(data)
    report = dict(report, key=table_key(raw), seconds=round(time.time() - t0, 2))
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'route-roads-table.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                          encoding='utf-8', newline='\n')
    print('Roads table: %s, key %s (took %.1f s, 1 core; 0 bytes resident)' % (words(report), report['key']['key'][:12],
                                                                               report['seconds']), flush=True)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    w = sub.add_parser('write', help='the roads of a stretches table')
    w.add_argument('--stretches', required=True)
    w.add_argument('--out', required=True)
    w.add_argument('--report')
    c = sub.add_parser('check', help="the reader's view of a roads table")
    c.add_argument('file')
    c.add_argument('--stretches', required=True)
    c.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        raw = Path(a.stretches).read_bytes()
        if a.cmd == 'write':
            data, report = table_of(raw)
            Path(a.out).write_bytes(data)
            if a.report:
                Path(a.report).write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                          newline='\n')
            print('Roads table: %s; %d stretches left out' % (words(report), len(report['left'])))
            return 0
        data = Path(a.file).read_bytes()
        problems = check_table(data, raw)
    except OSError as error:
        print('route_road_lut: MISSING: %s' % error, file=sys.stderr)
        return 2
    except ValueError as error:
        print('route_road_lut: refused: %s' % error)
        return 1
    h = read_table(data)['header']
    if a.json:
        print(json.dumps({'header': h, 'problems': problems}, sort_keys=True))
    else:
        print('%s: %d bytes, %d places, %d junctions, %d join rows, %d chains, a plan of %d bytes; %d problems' % (
            a.file, h['size'], h['places'], h['junctions'], h['joins'], h['chains'], h['plan_bytes'], len(problems)))
        for p in problems:
            print('  ' + p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
