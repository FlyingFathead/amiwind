# SPDX-License-Identifier: GPL-3.0-only
"""The plan over the roads (engine/aga/src/aw_roadplan_rules.c, WALK-STUCK-NEAREST-ROAD-77), run natively
(tests/aga_roadplan_ask.c) and judged here by a second, slower planner that shares no code with it: every way it gives is
walked again place by place (never against a way that goes one way only, never over what was found shut, every join one of
the table's), its price and its lengths added up again, its price held against the cheapest there is; today's way measured
again spot by spot. The rule's two sides, a long way round beside a way that walks have passed, a long road where nothing
else was walked, a bridge over a road, and the repository's own roads, whatever walks its digest holds."""
import heapq
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_road_lut as T  # noqa: E402
import route_roads_fixture as fr  # noqa: E402
import route_stretch_lut as L  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UNKNOWN, BESIDE, OFF_MOST = 2.5, 128, 8192
NONE, CUT, LONG, TODAY, ROAD = range(5)
NO_ROAD, NO_JOIN, NO_ENTRY, NO_EXIT = range(4)


def level(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def price(flat):
    return int(UNKNOWN * flat + .5)


class Roads:
    """A table and its stretches in a folder, as the slower planner sees them."""

    def __init__(self, folder, name, stretches):
        self.st = Path(folder) / (name + '-stretches.lut')
        self.st.write_bytes(stretches)
        self.path = Path(folder) / (name + '.lut')
        data = T.table_of(stretches)[0]
        self.path.write_bytes(data)
        tab = T.read_table(data)
        self.places = tab['places']
        self.row = [j['place'] for j in tab['junctions']]
        self.joins = {(self.row[a], self.row[b]): cost for a, b, cost in tab['joins']}
        self.from_ = {}
        for (a, b), cost in self.joins.items():
            self.from_.setdefault(a, []).append((b, cost))

    def step(self, a, b, shut=()):
        """the units from place row A to its neighbour B along their road, None when it may not be walked"""
        lo = self.places[min(a, b)]
        if lo['end'] or (lo['one_way'] and lo['back'] != (b < a)) or (NO_ROAD, a, b) in shut:
            return None
        return lo['units']

    def on(self, k, shut=()):
        """[(place, cost)] from K"""
        out = []
        for m in (k - 1, k + 1):
            if 0 <= m < len(self.places):
                units = self.step(k, m, shut)
                if units is not None:
                    out.append((m, units))
        return out + [(m, cost) for m, cost in self.from_.get(k, ()) if (NO_JOIN, k, m) not in shut]

    def near(self, at, kind, shut=()):
        """{place row: how far} of the places a way may begin or end at for the spot AT"""
        out = {}
        for k, p in enumerate(self.places):
            flat = level(p['at'], at)
            if flat <= OFF_MOST and abs(p['at'][2] - at[2]) <= 64 + .7 * flat and \
                    ((kind, 0, k) if kind == NO_ENTRY else (kind, k, 0)) not in shut:
                out[k] = flat
        return out

    def cheapest(self, start, target, shut=()):
        """the least a way over the roads costs, None when there is none"""
        ends = self.near(target, NO_EXIT, shut)
        cost = {k: price(flat) for k, flat in self.near(start, NO_ENTRY, shut).items()}
        heap, best = [(c, k) for k, c in cost.items()], None
        heapq.heapify(heap)
        while heap:
            c, k = heapq.heappop(heap)
            if best is not None and c >= best:
                break
            if c > cost[k]:
                continue
            if k in ends and (best is None or c + price(ends[k]) < best):
                best = c + price(ends[k])
            for m, units in self.on(k, shut):
                if c + units < cost.get(m, math.inf):
                    cost[m] = c + units
                    heapq.heappush(heap, (c + units, m))
        return best

    def beside(self, way, shut=(), spacing=32):
        """the units of WAY (points) that lie over ground a walk has passed that way, by a spot every SPACING units"""
        rows = []
        for k, (p, q) in enumerate(zip(self.places, self.places[1:])):
            if not p['end'] and p['units'] ** 2 - level(p['at'], q['at']) ** 2 <= (2 * BESIDE) ** 2:
                rows.append((p['at'], q['at'], self.step(k, k + 1, shut) is not None, self.step(k + 1, k, shut) is not None))
        got = 0.0
        for a, b in zip(way, way[1:]):
            leg = level(a, b)
            near = [r[:2] for r in rows if all(min(r[0][i], r[1][i]) - BESIDE <= max(a[i], b[i]) and
                                               max(r[0][i], r[1][i]) + BESIDE >= min(a[i], b[i]) for i in (0, 1)) and
                    r[2 if sum((b[i] - a[i]) * (r[1][i] - r[0][i]) for i in (0, 1)) >= 0 else 3]]
            n = max(1, round(leg / spacing))
            for k in range(n):
                t = (k + .5) / n
                x, y, z = (a[i] + t * (b[i] - a[i]) for i in range(3))
                for c, d in near:
                    run = level(c, d) ** 2
                    u = min(1, max(0, ((x - c[0]) * (d[0] - c[0]) + (y - c[1]) * (d[1] - c[1])) / run)) if run else 0
                    s = [c[i] + u * (d[i] - c[i]) for i in range(3)]
                    if level((x, y), s) <= BESIDE and abs(z - s[2]) <= 64 + .7 * level((x, y), s):
                        got += leg / n
                        break
        return got


class Plans(unittest.TestCase):
    """What runs the engine's planner."""
    @classmethod
    def setUpClass(cls):
        if os.name == 'nt' or not shutil.which('cc'):
            raise unittest.SkipTest('native fixtures run on Linux with a host C compiler, including the Docker gate')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.program = Path(cls.tmp.name) / 'ask'
        subprocess.run(['cc', '-std=gnu89', '-O1', '-g', '-Wall', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I' + str(SRC), str(ROOT / 'tests' / 'aga_roadplan_ask.c'),
                        str(SRC / 'aw_roadplan_rules.c'), str(SRC / 'aw_routenet_rules.c'), '-lm', '-o', str(cls.program)],
                       check=True)

    def roads(self, name, rows, **more):
        return Roads(self.tmp.name, name, fr.stretches(*rows, **more))

    def ask(self, asks):
        """the answers to ASKS: (roads, start, target, shut, today's points), each a dict"""
        lines = []
        for roads, start, target, shut, today in asks:
            lines.append(' '.join(str(v) for v in [roads.path, roads.st, *start, *target, len(shut)] +
                                  [v for s in shut for v in s] + [len(today)] + [v for p in today for v in p]))
        path = Path(self.tmp.name) / 'asks.txt'
        path.write_text('\n'.join(lines) + '\n', encoding='ascii')
        got = subprocess.run([str(self.program), str(path)], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        out = []
        for line in got.stdout.splitlines():
            head, _, runs = line.partition(' RUNS')
            v = head.split()
            if v[0] != '0':
                out.append({'why': int(v[0])})
                continue
            names = ('why way price length unknown entry exit joins today_price today_length today_unknown frames popped nin '
                     'nout bytes against').split()
            r = {n: float(x) if '.' in x else int(x) for n, x in zip(names, v)}
            r['runs'] = [tuple(int(k) for k in run.split('-')) for run in runs.split()]
            out.append(r)
        self.assertEqual(len(out), len(asks))
        return out

    def one(self, roads, start, target, shut=(), today=None):
        r, = self.ask([(roads, start, target, shut, [start, target] if today is None else today)])
        self.judged(roads, start, target, shut, r)
        return r

    def judged(self, roads, start, target, shut, r):
        """the way of R walked again: every step may be walked, and its numbers add up"""
        if not r['runs']:
            return
        places, walked, joined, against, last = roads.places, 0, 0, 0, None
        for a, b in r['runs']:
            if last is not None:
                self.assertIn((last, a), roads.joins)
                self.assertNotIn((NO_JOIN, last, a), shut)
                joined += roads.joins[last, a] - 256
            for k in range(a, b, 1 if b > a else -1):
                units = roads.step(k, k + (1 if b > a else -1), shut)
                self.assertIsNotNone(units, (k, a, b))
                walked += units
                against += units * (places[min(k, k + 1 if b > a else k - 1)]['back'] != (b < a))
            last = b
        first, end = r['runs'][0][0], r['runs'][-1][1]
        self.assertIn(first, roads.near(start, NO_ENTRY, shut))
        self.assertIn(end, roads.near(target, NO_EXIT, shut))
        entry, exit_ = level(start, places[first]['at']), level(places[end]['at'], target)
        self.assertEqual(r['joins'], len(r['runs']) - 1)
        self.assertEqual(r['against'], against if r['way'] == ROAD else 0)
        for name, value in (('entry', entry), ('exit', exit_), ('unknown', entry + exit_ + joined),
                            ('length', entry + exit_ + joined + walked),
                            ('price', price(entry) + price(exit_) + walked + joined + 256 * r['joins'])):
            self.assertAlmostEqual(r[name], value, delta=1.5, msg=name)


def road(route, *spots, z=76, step=90):
    """the legs of a road along SPOTS (x, y or x, y, z), a sample every 90 units or so"""
    out = []
    for k, (a, b) in enumerate(zip(spots, spots[1:])):
        a, b = (tuple(p) + (z,) * (3 - len(p)) for p in (a, b))
        n = max(1, round(level(a, b) / step))
        out.append((route, k + 1, k + 2, 0, [tuple(round(a[i] + (b[i] - a[i]) * m / n) for i in range(3))
                                             for m in range(n + 1)]))
    return out


def made(*roads, **more):
    """what fr.stretches takes, of ROADS: each the spots it goes by"""
    rows = [leg for k, spots in enumerate(roads) for leg in road(k, *spots, **more)]
    return ['road_%d' % k for k in range(len(roads))], rows, [len(s) for s in roads]


class Rule(Plans):
    def test_the_header_and_this_page_agree(self):
        text = (SRC / 'aw_roadplan.h').read_text(encoding='latin-1')
        for name, value in (('UNKNOWN', '2.5f'), ('BESIDE', '128.0f'), ('OFF_MOST', '8192.0f'), ('FAR', '2048.0f')):
            self.assertRegex(text, r'#define AW_VR_%s %s\s' % (name, re.escape(value)))
        self.assertIn('enum {AW_VR_NO_ROAD,AW_VR_NO_JOIN,AW_VR_NO_ENTRY,AW_VR_NO_EXIT};', text)
        self.assertIn('enum {AW_VR_WAY_NONE,AW_VR_WAY_CUT,AW_VR_WAY_LONG,AW_VR_WAY_TODAY,AW_VR_WAY_ROAD};', text)
        for name in ('tests/aga_roadplan_ask.c', 'tests/test_route_road_plan.py'):
            self.assertIn(name, json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        # the rule's number stands in one place
        rules = (SRC / 'aw_roadplan_rules.c').read_text(encoding='latin-1')
        self.assertNotIn('2.5', rules)

    def test_both_sides_of_the_price(self):
        """A road from the start to the target round two corners, longer and longer; nothing else was ever walked. The way
        straight there counts 2.5 a unit, but for the first and last 128, which the road's own ground covers."""
        start, target = (0, 0, 76), (4000, 0, 76)
        straight = 256 + 2.5 * (4000 - 256)
        for up, taken in ((2700, ROAD), (2780, ROAD), (2830, TODAY), (3300, TODAY)):
            roads = self.roads('rule', made([(0, 0), (0, up), (4000, up), (4000, 0)]))
            r = self.one(roads, start, target)
            self.assertAlmostEqual(r['today_price'], straight, delta=100)
            self.assertEqual(r['price'], min(4000 + 2 * up, 2.5 * 4000))
            self.assertEqual(r['way'], taken, (up, r))
            self.assertEqual(r['way'] == ROAD, r['price'] < r['today_price'])
            if r['way'] == ROAD:
                self.assertEqual((r['length'], r['unknown'], r['runs']), (4000 + 2 * up, 0, [(0, len(roads.places) - 1)]))

    def test_a_long_way_round_never_beats_a_way_that_walks_have_passed(self):
        """The road goes 16,700 where the straight way is 8,200 (walk 047 of the first main quest's plan), and ends 900
        from the target. On unknown ground that is the price's own way; once other walks have passed most of the straight
        way, in pieces no plan can join, it stays the walk's way, however long it is unknown between."""
        start, target = (0, 0, 76), (8200, 0, 76)
        far = [(0, 100), (0, 4300), (8200, 4300), (8200, 900)]
        alone = self.one(self.roads('detour', made(far)), start, target)
        self.assertEqual(alone['way'], ROAD)
        self.assertGreater(alone['length'], 2 * alone['today_length'])
        pieces = [[(x, -60), (x + 1700, -60)] for x in (400, 2800, 5200)]
        beside = self.one(self.roads('beside', made(far, *pieces)), start, target)
        self.assertEqual(beside['way'], TODAY)
        self.assertLess(beside['today_price'], beside['price'])
        # the same line at 2.5 all the way, as if nobody had walked there, would have lost
        self.assertGreater(2.5 * beside['today_length'], alone['price'])
        self.assertAlmostEqual(beside['today_unknown'], 8200 - 3 * (1700 + 2 * math.sqrt(128 ** 2 - 60 ** 2)), delta=200)

    def test_a_road_twice_as_long_through_country_nobody_walked_is_taken(self):
        """Walk 008: 37,000 of road where the straight way is 18,900, a mountain between and no walk over it."""
        roads = self.roads('country', made([(0, 0), (0, 9000, 1500), (18000, 9200, 1500), (18200, 3000), (18900, 0)]))
        r = self.one(roads, (0, -50, 76), (18913, 0, 76))
        self.assertEqual(r['way'], ROAD)
        self.assertGreater(r['length'], 1.9 * r['today_length'])
        self.assertLess(r['unknown'], 100)

    def test_a_way_wholly_over_walked_ground_is_taken_when_it_is_the_shorter(self):
        roads = self.roads('both', made([(0, 0), (6000, 0)], [(0, 120), (0, 2000), (6000, 2000), (6000, 120)]))
        r = self.one(roads, (0, 0, 76), (6000, 0, 76), today=[(0, 0, 76), (0, 2000, 76), (6000, 2000, 76), (6000, 0, 76)])
        self.assertEqual((r['way'], r['price'], r['today_unknown']), (ROAD, 6000, 0))
        self.assertEqual((r['today_price'], r['today_length']), (10000, 10000))
        self.assertEqual(r['runs'], [(0, next(k for k, p in enumerate(roads.places) if p['end']))])

    def test_a_bridge_stays_on_its_road(self):
        """Walk 015: the way goes over a river by a bridge, and a road runs under it along the bank. The two never join,
        whichever way they are asked, and the deck is no ground of a way that goes by under it."""
        deck = [(0, 0, 400), (1500, 0, 400), (3500, 0, 400), (5000, 0, 400), (5000, 3000, 400)]
        bank = [(2500, -3000, 80), (2500, 3000, 80)]
        roads = self.roads('bridge', made(deck, bank))
        self.assertEqual(roads.joins, {})
        r = self.one(roads, (50, 50, 400), (5000, 3300, 400))
        self.assertEqual((r['way'], len(r['runs'])), (ROAD, 1))
        self.assertEqual(r['unknown'], r['entry'] + r['exit'])
        end = next(k for k, p in enumerate(roads.places) if p['end'])
        self.assertEqual(r['runs'], [(0, end)])
        # from under the bridge to its far side: no way up, though the deck is 320 away
        low = self.one(roads, (2500, 0, 80), (5000, 3300, 400))
        self.assertGreater(low['runs'][0][0] if low['runs'] else 0, 0)
        self.assertFalse(any(abs(roads.places[a]['at'][0] - 2500) < 400 and roads.places[a]['at'][2] == 400
                             for a, _ in low['runs'][:1]))
        # today's way under it by points whose heights are known: the bank is walked ground, the deck over it is not
        under = [(2300, k, 80) for k in range(-3000, 3001, 250)]
        over = [(k, 90, 80) for k in range(1200, 1800, 100)]
        a, b = self.ask([(roads, w[0], w[-1], (), w) for w in (under, over)])
        self.assertEqual(a['today_unknown'], 6000)          # 200 beside the bank's road: not its ground
        self.assertEqual(b['today_unknown'], 500)           # 90 beside the deck's middle, 320 under it
        near = [(2450, k, 80) for k in range(-3000, 3001, 250)]
        self.assertEqual(self.ask([(roads, near[0], near[-1], (), near)])[0]['today_unknown'], 0)

    def test_a_deck_is_no_ground_of_a_long_straight_under_it(self):
        """A straight of 4096 under a bridge all its length, and a road round by 6144. However few points the straight is
        known by, only its first and last 128 lie on walked ground, where the road begins and ends."""
        street = [(0, 0, 80), (0, 1024, 80), (4096, 1024, 80), (4096, 0, 80)]
        deck = [(0, 0, 400), (4096, 0, 400)]
        roads = self.roads('decked', made(street, deck, step=128))
        self.assertEqual(roads.joins, {})
        start, target = (0, 0, 80), (4096, 0, 80)
        for apart in (4096, 256):
            r = self.one(roads, start, target, today=[(x, 0, 80) for x in range(0, 4097, apart)])
            self.assertEqual((r['today_length'], r['today_unknown'], r['today_price']), (4096, 3840, 9856), apart)
            self.assertEqual((r['way'], r['price'], r['length'], r['unknown']), (ROAD, 6144, 6144, 0), apart)
        # the deck alone: none of it for who goes under it, all of it for who goes over it
        alone = self.roads('deck', made(deck, step=128))
        for z, unknown in ((80, 4096), (400, 0)):
            for apart in (4096, 256):
                way = [(x, 0, z) for x in range(0, 4097, apart)]
                self.assertEqual(self.one(alone, way[0], way[-1], today=way)['today_unknown'], unknown, (z, apart))

    def test_what_goes_against_the_walks_is_counted_apart(self):
        """Two roads walked one way each, flat: the plan may go back over both, and says that no walk went so."""
        roads = self.roads('inferred', made([(0, 0), (4096, 0)], [(4096, 0), (4096, 4096)], step=128))
        a, b = (0, 0, 76), (4096, 4096, 76)
        there, back = self.one(roads, a, b, today=[]), self.one(roads, b, a, today=[])
        self.assertEqual([(r['way'], r['price'], r['joins'], r['unknown']) for r in (there, back)], [(ROAD, 8448, 1, 0)] * 2)
        self.assertEqual((there['against'], back['against']), (0, 8192))
        # what he found shut going back is shut going back alone
        k = back['runs'][0][0]
        shut = [(NO_ROAD, k, k - 1)]
        self.assertNotEqual(self.one(roads, b, a, shut, today=[])['runs'][:1], back['runs'][:1])
        self.assertEqual(self.one(roads, a, b, shut, today=[])['runs'], there['runs'])

    def test_a_road_walked_back_only_with_a_fall_in_it(self):
        """Walked from its second point to its first, down a fall: the chain runs against the walk and goes one way there."""
        down = [(6000 - 100 * k, 0, 600) for k in range(30)] + [(3000 - 100 * k, 0, 200) for k in range(31)]
        roads = self.roads('backfall', (['road_0'], [(0, 2, 1, fr.fx.REVERSE, down)], [2]))
        falls = [p for p in roads.places if p['one_way']]
        self.assertTrue(falls and all(p['back'] for p in roads.places))
        top, foot = (6000, 0, 600), (0, 0, 200)
        r = self.one(roads, top, foot, today=[])
        self.assertEqual((r['way'], r['runs'], r['against'], r['unknown']), (ROAD, [(len(roads.places) - 1, 0)], 0, 0))
        up = self.one(roads, foot, top, today=[])
        edge = roads.places.index(falls[0])
        self.assertFalse(any(a <= edge < b for a, b in up['runs']))

    def test_one_way_only(self):
        """A road with a drop in its middle, and another round it."""
        fall = [(0, 0, 600), (5000, 0, 600), (5050, 0, 200), (10000, 0, 200)]
        top, foot = (0, 0, 600), (10000, 0, 200)
        roads = self.roads('fall', made(fall))
        down = self.one(roads, top, foot, today=[])
        self.assertEqual((down['way'], down['runs'], down['unknown']), (ROAD, [(0, len(roads.places) - 1)], 0))
        edge = next(k for k, p in enumerate(roads.places) if p['one_way'])
        up = self.one(roads, foot, top, today=[])          # over the drop he finds no road, only ground nobody walked
        self.assertFalse(any(a > edge >= b for a, b in up['runs']))
        self.assertGreater(up['unknown'], 4900)
        roads = self.roads('round', made(fall, [(5300, 100, 200), (5300, 1500, 400), (4600, 1500, 500), (4600, 100, 600)]))
        up = self.one(roads, foot, top, today=[])
        self.assertEqual((up['way'], up['joins'], up['entry'], up['exit']), (ROAD, 2, 0, 0))
        # the way right along it is walked ground down the drop and not up it
        units = roads.places[edge]['units']
        down, up = self.ask([(roads, w[0], w[-1], (), w) for w in (fall, fall[::-1])])
        self.assertEqual(down['today_unknown'], 0)
        self.assertGreater(up['today_unknown'], 0)
        self.assertLessEqual(up['today_unknown'], units + 65)          # judged a spot every 64

    def test_what_was_found_shut_is_not_taken_again_that_way(self):
        roads = self.roads('shut', made([(0, 0), (3000, 0), (6000, 0)], [(3000, 200), (3000, 1000), (5800, 1000), (5800, 200)]))
        start, target = (0, 0, 76), (6000, 0, 76)
        # the straight way there lies on the road: as good, so it stays, until the road is shut in its way
        self.assertEqual(self.one(roads, start, target)['way'], TODAY)
        on = self.one(roads, start, target, [(NO_ROAD, 1, 2)])
        self.assertAlmostEqual(on['today_unknown'], roads.places[1]['units'] - 2 * BESIDE, delta=130)
        self.assertEqual(self.one(roads, target, start, [(NO_ROAD, 1, 2)])['today_unknown'], 0)

        def one(*ask):
            return self.one(*ask, today=[])
        first = one(roads, start, target)
        self.assertEqual((first['way'], first['joins']), (ROAD, 0))
        cut = next((a, b) for (a, b) in roads.joins if roads.places[a]['at'][:2] == (3008, 0))
        # the road past the first join: round by the other one, over both joins; back it is still open
        wall = (NO_ROAD, cut[0], cut[0] + 1)
        by = one(roads, start, target, [wall])
        self.assertEqual((by['way'], by['joins'], by['runs'][0][1], by['runs'][1][0]), (ROAD, 2) + cut)
        self.assertEqual(one(roads, target, start, [wall])['joins'], 0)
        # that join as well, in the direction he tried it: no way on but the walk's own
        both = one(roads, start, target, [wall, (NO_JOIN,) + cut])
        self.assertNotIn(cut, zip([b for _, b in both['runs']], [a for a, _ in both['runs'][1:]]))
        self.assertEqual(one(roads, target, start, [(NO_ROAD, cut[0] + 1, cut[0]), (NO_JOIN,) + cut])['joins'], 2)
        # a place he found no way to, and one with no way on to the target
        entry = one(roads, start, target, [(NO_ENTRY, 0, first['runs'][0][0])])
        self.assertNotEqual(entry['runs'][0][0], first['runs'][0][0])
        exit_ = one(roads, start, target, [(NO_EXIT, first['runs'][0][1], 0)])
        self.assertNotEqual(exit_['runs'][-1][1], first['runs'][0][1])

    def test_no_way(self):
        roads = self.roads('apart', made([(0, 0), (3000, 0)], [(3300, 0), (6000, 0)]))
        self.assertEqual(self.one(roads, (0, 0, 76), (20000, 0, 76))['way'], NONE)              # no road near the target
        self.assertEqual(self.one(roads, (0, 20000, 76), (3000, 0, 76))['way'], NONE)           # none near the player
        apart = self.roads('cut', made([(0, 0), (3000, 0)], [(19000, 0), (22000, 0)]))
        self.assertEqual(self.one(apart, (0, 0, 76), (22000, 0, 76))['way'], CUT)
        # over many short roads, each joined to the next: more than a way holds
        for count, way in ((64, ROAD), (65, LONG)):
            many = self.roads('many%d' % count, made(*[[(k * 500 - 16000, 0), (k * 500 - 15700, 0)] for k in range(count)]))
            r = self.one(many, (-16000, 0, 76), (count * 500 - 16200, 0, 76), today=[])
            self.assertEqual((r['way'], len(r['runs'])), (way, count if way == ROAD else 0))

    def test_no_way_of_todays_to_weigh_takes_any_road(self):
        roads = self.roads('any', made([(0, 0), (0, 7000), (3000, 7000), (3000, 0)]))
        self.assertEqual(self.one(roads, (0, 0, 76), (3000, 0, 76))['way'], TODAY)
        self.assertEqual(self.one(roads, (0, 0, 76), (3000, 0, 76), today=[])['way'], ROAD)

    def test_todays_way_by_more_points_than_it_keeps(self):
        roads = self.roads('points', made([(0, 0), (9000, 0)]))
        for count in (127, 128, 129, 255, 1000):
            way = [(9000 * k / count, 40 * (k % 2), 76) for k in range(count + 1)]
            r = self.one(roads, way[0], way[-1], today=way)
            self.assertAlmostEqual(r['today_length'], sum(level(a, b) for a, b in zip(way, way[1:])), delta=1)
            self.assertEqual(r['today_unknown'], 0)

    def test_a_table_that_ends_wrong_gives_no_way(self):
        roads = self.roads('bad', made([(0, 0), (3000, 0)]))
        data = bytearray(roads.path.read_bytes())
        data[-8] ^= 1
        roads.path.write_bytes(bytes(data))
        r, = self.ask([(roads, (0, 0, 76), (3000, 0, 76), (), [])])
        self.assertIn(r['why'], (T.WHY.index('HASH'), T.WHY.index('PLACE_BAD')))


class Judged(Plans):
    """Many plans from and to anywhere against the slower planner."""

    def many(self, roads, count, seed, judged=None):
        """JUDGED: more than so many of the COUNT plans have a way to weigh; without it, more than half of them."""
        rng = random.Random(seed)
        xs = [p['at'] for p in roads.places]
        asks, shuts = [], list(roads.joins)
        for n in range(count):
            a, b = rng.choice(xs), rng.choice(xs)
            if n % 3:                                       # most of them within a day's walk
                b = min((rng.choice(xs) for _ in range(12)), key=lambda p: level(a, p))
            off = [rng.choice((0, 0, 200, 1500)) for _ in range(4)]
            start = (a[0] + rng.uniform(-1, 1) * off[0], a[1] + rng.uniform(-1, 1) * off[1], a[2])
            target = (b[0] + rng.uniform(-1, 1) * off[2], b[1] + rng.uniform(-1, 1) * off[3], b[2])
            shut = []
            for _ in range(rng.choice((0, 0, 1, 4, 16))):
                k = rng.randrange(len(xs) - 1)
                shut.append(rng.choice(((NO_ROAD, k, k + 1), (NO_ROAD, k + 1, k), (NO_ENTRY, 0, k), (NO_EXIT, k, 0)) +
                                       (((NO_JOIN,) + rng.choice(shuts),) if shuts else ())))
            asks.append((roads, start, target, shut, [start, target]))
        got, worse = self.ask(asks), []
        for (_, start, target, shut, way), r in zip(asks, got):
            self.assertEqual(r['why'], 0)
            self.judged(roads, start, target, shut, r)
            best = roads.cheapest(start, target, shut)
            if best is None:
                self.assertIn(r['way'], (NONE, CUT))
                continue
            self.assertIn(r['way'], (TODAY, ROAD), (start, target, shut))
            self.assertGreaterEqual(r['price'], best)
            worse.append((r['price'] - best, r, best, start, target, shut))
            # a way begins and ends at the nearest place of a road, not at the one the sum likes best: by that it is dearer
            # by a place's spacing at each end at most, and by a tenth of what the ground to and from the road counts
            self.assertLessEqual(r['price'] - best, 2 * 1024 + .1 * UNKNOWN * (r['entry'] + r['exit']), worse[-1])
            if abs(r['price'] - r['today_price']) > .2:     # as printed; the same: the way without the roads
                self.assertEqual(r['way'], ROAD if r['price'] < r['today_price'] else TODAY)
            known = roads.beside(way, shut)
            step = max(64, r['today_length'] / 1024)
            self.assertAlmostEqual(r['today_length'] - r['today_unknown'], known,
                                   delta=max(3 * step, .03 * r['today_length']))
        self.assertGreater(len(worse), count / 2 if judged is None else judged)
        # and as good as the cheapest over all
        self.assertLessEqual(sum(w[0] for w in worse), .04 * sum(w[2] for w in worse))
        return got

    def test_the_made_roads(self):
        self.many(Roads(self.tmp.name, 'small', fr.stretches()), 300, 1)

    def test_three_times_the_routes(self):
        got = self.many(Roads(self.tmp.name, 'large', fr.large()[0]), 40, 2)
        self.assertLessEqual(max(r['frames'] for r in got), 120)
        self.assertLessEqual(max(r['bytes'] for r in got), 100000)

    @unittest.skipUnless((ROOT / 'config' / L.DIGEST).is_file(), 'the repository digest')
    def test_the_repositorys_roads(self):
        """Properties of whatever roads the digest makes, never a count of them."""
        roads = Roads(self.tmp.name, 'real', L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())[0])
        # the table holds the roads that passed, so many pairs have no way at all: more pairs, as many judged as ever
        got = self.many(roads, 240, 3, judged=60)
        self.assertLessEqual(max(r['bytes'] for r in got), T.PLAN_MOST)
        # Balmora's stop to Pelagiad, whose straight way no walk has passed but near its ends: over the roads
        start, target = (-21415, -17052, 504), (1385, -56731, 860)
        near = [min(roads.places, key=lambda p: level(p['at'], at))['at'][2] for at in (start, target)]
        start, target = (start[0], start[1], near[0]), (target[0], target[1], near[1])
        r = self.one(roads, start, target)
        self.assertEqual(r['way'], ROAD)
        self.assertLess(r['length'], 2.5 * level(start, target))
        self.assertGreaterEqual(r['length'], level(start, target))


if __name__ == '__main__':
    unittest.main()
