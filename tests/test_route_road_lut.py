# SPDX-License-Identifier: GPL-3.0-only
"""The roads table (tools/route_road_lut.py, AWVR1, id1/route-roads.lut; WALK-STUCK-NEAREST-ROAD-77): the made roads of
tests/route_roads_fixture.py become exactly the places, junctions and joins worked out there by hand; every refusal of
the reader, by the tool and by the engine's own reader (tests/aga_roadplan_test.c); a table of three times the routes the
repository began with inside one plan's memory and its frames; and the repository's own digest, whatever walks it holds:
every place on its stretch, every join by tools/route_network.py's rule, a road from Balmora to Pelagiad."""
import contextlib
import heapq
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_network  # noqa: E402
import route_road_lut as T  # noqa: E402
import route_roads_fixture as fr  # noqa: E402
import route_stretch_lut as L  # noqa: E402
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def repository():
    """The stretches table of the repository's digest."""
    return L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())[0]


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def rule_holds(a, b):
    """True when tools/route_network.py would make a join between the spots A and B."""
    d = route_network.level(a, b)
    return d <= route_network.JOIN_UNITS and route_network.judge(a, (a[2], a[2]), b, (b[2], b[2]), d, None)[1] is None


class Layout(unittest.TestCase):
    def test_the_header_the_tool_the_writer_and_the_page_agree(self):
        d = {m.group(1): m.group(2) for m in re.finditer(r'^#define AW_VR_(\w+) (\S+)', code('aw_roadplan.h'), flags=re.M)}
        number = {k: int(v.rstrip('ulL'), 0) for k, v in d.items() if re.fullmatch(r'(0x[0-9A-Fa-f]+|\d+)[ulL]*', v)}
        self.assertEqual(d['MAGIC'], '"AWVR"')
        for name, tool, writer in (
                ('VERSION', T.VERSION, fr.VERSION), ('HEADER', T.HEADER.size, fr.HEADER), ('PLACE', T.PLACE.size, fr.PLACE),
                ('JUNCTION', T.JUNCTION.size, fr.JUNCTION), ('JOIN', T.JOIN.size, fr.JOIN), ('UNIT', T.UNIT, fr.UNIT),
                ('ALONG', T.ALONG, fr.ALONG), ('AGAINST', T.AGAINST, fr.AGAINST), ('BACK', T.BACK, fr.BACK),
                ('ONE_WAY', T.ONE_WAY, fr.ONE_WAY), ('SWIM', T.SWIM, fr.SWIM), ('END', T.END, fr.END),
                ('SAMPLE', T.SAMPLE_MASK, 0x07FF), ('MAX_PLACES', T.MAX_PLACES, 65534), ('MAX_JOINS', T.MAX_JOINS, 65534),
                ('SEARCH', T.SEARCH_BYTES, 10), ('BUFFER', T.BUFFER, 4092), ('PLAN_OWN', T.PLAN_OWN, 4344),
                ('PLAN_MOST', T.PLAN_MOST, 128 * 1024)):
            self.assertEqual((number[name], tool), (writer, writer), name)
        codes = re.search(r'enum \{AW_VR_MORE=-1,(.*?)\};', code('aw_roadplan.h'), flags=re.S).group(1)
        self.assertEqual(tuple(c.strip()[len('AW_VR_'):] for c in codes.split(',')), T.WHY)
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        section = page[page.index('### The roads\n'):]
        section = section[:section.index('\n## ')]
        for words in ('`id1/route-roads.lut`', '| Header | 40 |', '| Junction row | 8 |', '| Join row | 4 |',
                      '| Place row | 12 |', '128 KB'):
            self.assertIn(words, section, words)

    def test_the_rules_are_the_networks(self):
        self.assertEqual((T.JOIN_UNITS, T.STEP_UNITS, T.JOIN_SLOPE, T.WALK_LIMIT),
                         (route_network.JOIN_UNITS, route_network.STEP_UNITS, route_network.JOIN_SLOPE,
                          route_network.WALK_LIMIT))
        # both sides of each: the distance, the step, the slope
        a = (0, 0, 0)
        for b, holds in (((256, 0, 0), True), ((257, 0, 0), False), ((10, 0, 34), True), ((10, 0, 35), False),
                         ((200, 0, 115), True), ((200, 0, 116), False), ((200, 0, -115), True), ((200, 0, -116), False)):
            self.assertEqual((T.may_join(a, b), rule_holds(a, b)), (holds, holds), b)
        for b, falls in (((100, 0, -104), False), ((100, 0, -105), True), ((10, 0, -34), False), ((10, 0, -35), True),
                         ((100, 0, 300), False)):
            self.assertEqual(T.fell(a, b), falls, b)


class OneRule(unittest.TestCase):
    def test_both_tools_ask_the_one_rule(self):
        """tools/route_network.py has no copy of it, and what it says decides there."""
        def net():
            return route_network.Network([
                {'id': rid, 'points': pts, 'place': 'EXTERIOR', 'where': 'EXTERIOR', 'from': '', 'to': '', 'find': None}
                for rid, pts in (('r001', [[-600, 0, 156], [0, 0, 156], [600, 0, 156]]),
                                 ('r002', [[0, -600, 76], [0, -200, 76], [0, 0, 76], [0, 600, 76]]))])
        self.assertIs(route_network.route_road_lut, T)
        self.assertEqual(net().joins, [])
        with unittest.mock.patch.object(T, 'over', lambda *_: False):
            self.assertEqual([(j['at_a'], j['at_b']) for j in net().joins], [([0, 0, 156], [0, -200, 76])])

    def test_where_two_ways_come_nearest(self):
        a, b = (0, 0, 0), (100, 0, 50)
        self.assertEqual(T.nearest(a, b, (25, -50, 0), (25, 50, 0)), [(0.0, .25, .5)])                  # they cross
        self.assertEqual(T.nearest(a, b, (0, 30, 0), (100, 30, 0)), [(30, 0, 0), (30, 1, 1), (30, 0, 0), (30, 1, 1)])
        self.assertEqual(T.nearest(a, b, (50, 10, 0), (50, 10, 9))[2], (10, .5, 0))                      # a way of no length
        self.assertEqual(T.between((a, b), .5, ((0, 0, 100), (0, 9, 200)), .25), 100)
        self.assertTrue(T.over([(a, b)], [((50, -9, 80), (50, 9, 80))]))
        self.assertFalse(T.over([(a, b)], [((50, -9, 80), (50, 9, 80))], lambda *_: 34))


class Small(unittest.TestCase):
    def test_the_made_roads_are_what_was_worked_out_by_hand(self):
        data, report = T.build(fr.stretches())
        tab = T.read_table(data)
        self.assertEqual([(p['stretch'], p['sample'], p['units']) for p in tab['places']], [p[:3] for p in fr.PLACES])
        self.assertEqual([(j['place'], j['units'], j['marks']) for j in tab['junctions']], fr.JUNCTIONS)
        self.assertEqual([(a, b, c - 256) for a, b, c in tab['joins'] if a < b], fr.JOINS)
        self.assertEqual(data, fr.small())
        self.assertEqual((report['places'], report['junctions'], report['joins'], report['chains'], report['one_way']),
                         (len(fr.PLACES), len(fr.JUNCTIONS), len(fr.JOINS), fr.CHAINS, 2))
        self.assertEqual(report['plan_bytes'], fr.plan_bytes(len(fr.JUNCTIONS), len(fr.JOINS)))
        # road_a, _b, _d and _f hang together; the bridge, the far road, the road in two chains and the fall do not
        self.assertEqual(report['groups'], [13, 4, 4, 4, 2, 2])
        self.assertEqual([x['stretch'] for x in report['left']], [14])
        self.assertIn('both ways along stretch 8', report['left'][0]['why'])
        self.assertEqual(T.check_table(data, fr.stretches()), [])

    def test_a_run_side_by_side_keeps_its_ends_and_one_join_every_run_units(self):
        def two(length, apart, bend=0, legs=5):
            rows = [(0, k + 1, k + 2, 0, fr.line(length * k, 0, length * (k + 1), 0)) for k in range(legs)]
            rows += [(1, k + 1, k + 2, 0, fr.line(length * k, apart, length * (k + 1), apart)) for k in range(legs)]
            if bend:                                       # the second road goes round between its second and third point
                rows[legs + 1] = (1, 2, 3, 0, fr.line(length, apart, length, apart + bend) +
                                  fr.line(length, apart + bend, 2 * length, apart + bend)[1:] +
                                  fr.line(2 * length, apart + bend, 2 * length, apart)[1:])
            tab = T.read_table(T.build(fr.stretches(['road_x', 'road_y'], rows, [legs + 1] * 2))[0])
            return [round(tab['places'][tab['junctions'][a]['place']]['at'][0] / length) for a, b, _ in tab['joins'] if a < b]
        self.assertEqual(two(800, 100), [0, 3, 5])         # 2400 on is the first past 2048, 4000 the last
        self.assertEqual(two(3000, 100), [0, 1, 2, 3, 4, 5])               # further apart than a run reaches
        self.assertEqual(two(800, 200, bend=400), [0, 1, 2, 5])            # round it: 1600 against 800, two runs

    def test_a_way_too_long_for_a_row_gets_a_junction(self):
        far = [(0, k + 1, k + 2, 0, fr.line(1000 * k - 40000, 0, 1000 * k - 39000, 0)) for k in range(70)]
        tab = T.read_table(T.build(fr.stretches(['road_a'], far, [71]))[0])
        self.assertEqual([(j['place'], j['units']) for j in tab['junctions']], [(0, 60000), (60, 10000), (70, 0)])

    def test_a_stretch_past_a_place_rows_reach_is_left_out_and_said(self):
        rows = list(fr.STRETCHES)
        rows[12] = (7, 1, 2, 0, fr.line(600000, 0, 600300, 0))
        _, report = T.build(fr.stretches(rows=rows))
        self.assertEqual([x['stretch'] for x in report['left']], [12, 14])
        self.assertIn('past what a place row holds', report['left'][0]['why'])

    def test_what_only_both_tables_show(self):
        st, places = fr.stretches(), len(fr.small()) - fr.PLACE * len(fr.PLACES)

        def wrong(k, at, value, data=None):
            d = bytearray(data or fr.small())
            struct.pack_into('>H', d, places + fr.PLACE * k + at, value)
            return fr.rehash(d)
        self.assertIn('is not sample', T.check_table(wrong(3, 0, 5), st)[0])                # moved off its sample
        # 10 units taken from one way and given to the next: the junctions still agree, the samples do not
        self.assertEqual(['its samples make 1000' in p or 'its samples make 500' in p
                          for p in T.check_table(wrong(1, 6, 510, wrong(0, 6, 990)), st)], [True, True])
        # a fall the table does not mark, and a mark where nothing falls
        for k, mark in ((6, 0), (0, fr.ALONG)):
            place = fr.JUNCTIONS[k][0]
            d = bytearray(fr.small())
            struct.pack_into('>H', d, fr.HEADER + fr.JUNCTION * k + 6, mark)
            for p in range(place, fr.JUNCTIONS[k + 1][0]):
                struct.pack_into('>H', d, places + fr.PLACE * p + 10, fr.PLACES[p][1] | (fr.ONE_WAY if mark else 0))
            self.assertIn('one-way mark', T.check_table(fr.rehash(d), st)[0])
        # a join between a road and the bridge over it, which no reader can tell from its cost
        over = fr.table(fr.PLACES, fr.JUNCTIONS, sorted(fr.JOINS + [(0, 11, 200)]), fr.CHAINS, st)
        self.assertEqual(T.check_table(over, st), ['the join of junctions 0 and 11, for 456, breaks the rule'])
        far = fr.table(fr.PLACES, fr.JUNCTIONS, [(1, 9, 5)] + fr.JOINS[1:], fr.CHAINS, st)
        self.assertEqual(T.check_table(far, st), ['the join of junctions 1 and 9, for 261, breaks the rule'])

    def test_nothing_to_write(self):
        far = [(0, 1, 2, 0, fr.line(600000, 0, 600300, 0))]
        with self.assertRaises(ValueError):
            T.build(fr.stretches(['road_a'], far, [2]))


def joined(*roads):
    """The joins, [(spot, spot)], of ROADS, each its legs' samples; the table passes its own checks."""
    rows = [(r, k + 1, k + 2, 0, leg) for r, legs in enumerate(roads) for k, leg in enumerate(legs)]
    st = fr.stretches(['road_%d' % r for r in range(len(roads))], rows, [len(legs) + 1 for legs in roads])
    tab = T.read_table(T.table_of(st)[0])
    held = T.stretches_of(L.read_table(st))
    spot = [held[p['stretch']]['samples'][p['sample']] for p in (tab['places'][j['place']] for j in tab['junctions'])]
    return [(spot[a], spot[b]) for a, b, _ in tab['joins'] if a < b]


def slanted(x0, y0, x1, y1, z, n):
    return [(round(x0 + (x1 - x0) * k / n), round(y0 + (y1 - y0) * k / n), z) for k in range(n + 1)]


class Stacked(unittest.TestCase):
    """A bridge and the road under it: the straight from the one to the other is a gentle slope when it is drawn long
    enough, and leads through the air."""
    NORTH = [fr.line(0, -600, 0, 600)]

    def test_a_low_bridge_does_not_join_the_road_under_it(self):
        self.assertEqual(joined([fr.line(-600, 0, 600, 0, 156)], self.NORTH), [])
        # the two in the table's other order, and the bridge to the north
        self.assertEqual(joined(self.NORTH, [fr.line(-600, 0, 600, 0, 156)]), [])
        self.assertEqual(joined([fr.line(-600, 0, 600, 0)], [fr.line(0, -600, 0, 600, 156)]), [])

    def test_nor_from_a_point_its_walk_counted_over_the_road(self):
        for height in (156, 176, 200):
            self.assertEqual(joined([fr.line(-600, 0, 0, 0, height), fr.line(0, 0, 600, 0, height)], self.NORTH), [], height)
        # and with the road's own point under it
        self.assertEqual(joined([fr.line(-600, 0, 600, 0, 156)], [fr.line(0, -600, 0, 0), fr.line(0, 0, 0, 600)]), [])

    def test_nor_where_the_roads_cross_between_two_legs(self):
        bridge = [fr.line(-620, 0, -20, 0, 156), fr.line(20, 0, 620, 0, 156)]         # a leg ends 40 before the next begins
        self.assertEqual(joined(bridge, self.NORTH), [])

    def test_nor_where_the_road_ends_under_it_or_runs_along_under_it(self):
        bridge = [fr.line(-600, 0, 600, 0, 156)]
        self.assertEqual(joined(bridge, [fr.line(0, -620, 0, -20)]), [])
        self.assertEqual(joined(bridge, [fr.line(-600, 40, 600, 40)]), [])
        self.assertEqual(joined(bridge, [fr.line(-600, 0, 600, 0)]), [])

    def test_nor_where_they_cross_at_a_narrow_angle(self):
        # 300 from the crossing the two are 155 apart: 27 degrees up
        self.assertEqual(joined([fr.line(-600, 0, 600, 0, 156)], [slanted(-520, -300, 520, 300, 76, 12)]), [])

    def test_a_level_crossing_stays_joined_and_so_does_a_step(self):
        cross = lambda up: [((0, 0, 76 + up), (0, 0, 76))]                                       # noqa: E731
        for up in (0, 34):
            self.assertEqual(joined([fr.line(-600, 0, 600, 0, 76 + up)], self.NORTH), cross(up))
            self.assertEqual(joined([fr.line(-600, 0, 0, 0, 76 + up), fr.line(0, 0, 600, 0, 76 + up)], self.NORTH), cross(up))
        self.assertEqual(joined([fr.line(-600, 0, 600, 0, 76 + 35)], self.NORTH), [])

    def test_a_road_that_comes_down_from_the_bridge_joins_there(self):
        # over the road at 0, down along 1000 units, back to the road 1500 north of the bridge
        down = [(1000, 1500 * k // 15, 156 - 80 * k // 15) for k in range(16)]
        way = [fr.line(-600, 0, 1000, 0, 156), down, fr.line(1000, 1500, -600, 1500)]
        self.assertEqual(joined(way, [fr.line(0, -600, 0, 2000)]), [((0, 1500, 76), (0, 1500, 76))])

    def test_a_hillside_stays_joined(self):
        # side by side, one 60 higher: 22 degrees between them
        up = lambda apart, rise: joined([fr.line(0, 0, 600, 0)], [fr.line(0, apart, 600, apart, 76 + rise)])   # noqa: E731
        self.assertEqual(up(150, 60), [((0, 0, 76), (0, 150, 136)), ((600, 0, 76), (600, 150, 136))])
        # both sides of what can be walked: a slope of 46 degrees is walked slantwise, one of 46.4 is a wall
        self.assertEqual([p[1][0] - p[0][0] for p in up(100, 104)], [200, -200, 200, -200])
        self.assertEqual(up(100, 105), [])

    def test_a_table_with_such_a_join_is_not_written(self):
        rows = [(0, 1, 2, 0, fr.line(-600, 0, 600, 0, 156)), (1, 1, 2, 0, self.NORTH[0])]
        st = fr.stretches(['road_a', 'road_b'], rows, [2, 2])
        with unittest.mock.patch.object(T, 'lies_over', lambda *_: False):
            data = T.table_of(st)[0]                                             # as the straight's own slope has it
        self.assertEqual([p.split(' leads ')[1] for p in T.check_table(data, st)],
                         ['from a road to one that lies over it'])

    def test_one_routes_two_walks_past_a_point_on_two_floors_are_not_joined_there(self):
        """The walk to the point ended on a bridge, the walk on from it began on the road under it, further along: one
        point, two chains, and a gentle slope between them that leads through the air. From the digest, as the build makes
        its tables."""
        def table(up, south):
            line = lambda x0, y0, x1, y1, z: [[x, y, z] for x, y, z in fr.line(x0, y0, x1, y1, z, 64)]          # noqa: E731
            legs = [{'stem': 'road_a', 'from': 1, 'to': 2, 'samples': line(-640, 0, 0, 0, up)},
                    {'stem': 'road_a', 'from': 2, 'to': 3, 'samples': line(0, south, 0, 640, 76)}]
            raw = L.digest_text(L.digest_of(legs, {'road_a': {'fnv1a': 1, 'bytes': 9, 'points': 3}}))
            st = L.table_of_digest(raw)[0]
            data, report = T.table_of(st)                         # which refuses a table that breaks a rule
            self.assertEqual(len(T.read_table(data)['joins']), 2 * report['joins'])
            return report['chains'], report['joins']
        self.assertEqual((table(156, -192), table(112, -64)), ((2, 0), (2, 0)))
        self.assertEqual((table(110, -192), table(76, -192)), ((2, 1), (2, 1)))
        self.assertEqual((table(110, -64), table(76, -64)), ((1, 0), (1, 0)))    # near enough: the walk goes on

    def test_one_routes_two_walks_at_a_point_a_step_apart_and_one_unit_more(self):
        """The step is the line, whichever way the two legs were walked and whichever of them is the higher: the walk to the
        point ends at it, the walk on from it begins 64 to 256 short of it on the far side and runs under or over the first.
        34 apart they stay one way, 35 apart they are none, and the table is written either way."""
        def joined(rise, offset, back, higher):
            z = [76 + rise * (higher == k) for k in (0, 1)]
            ways = [fr.line(-640, 0, 0, 0, z[0], 64), fr.line(0, -offset, 0, 640, z[1], 64)]
            legs = [{'stem': 'road_a', 'from': k + 1 + back, 'to': k + 2 - back,
                     'samples': [list(s) for s in (way[::-1] if back else way)]} for k, way in enumerate(ways)]
            raw = L.digest_text(L.digest_of(legs, {'road_a': {'fnv1a': 1, 'bytes': 9, 'points': 3}}))
            report = T.table_of(L.table_of_digest(raw)[0])[1]     # which refuses a table that breaks a rule
            return report['chains'] - report['joins'] == 1        # one chain, or two and the join between them
        wrong = []
        for offset in range(64, 257, 32):
            for back in (0, 1):
                for higher in (0, 1):
                    for rise, wanted in ((34, True), (35, False)):
                        try:
                            got = joined(rise, offset, back, higher)
                        except ValueError as e:
                            got = str(e)
                        if got != wanted:
                            wrong.append((rise, offset, back, higher, got))
        self.assertEqual(wrong, [], '%d of 56' % len(wrong))

    def test_a_crossing_where_two_legs_meet_a_step_apart(self):
        """The first leg ends 34 up and the next begins 68 up, over the same spot: the table keeps the second, which the
        road under it does not reach. The way's next sample does."""
        east = [fr.line(-500, 0, 0, 0, 34), fr.line(0, 0, 500, 0, 68)]
        north = [[(0, y, -abs(y) // 2) for y in range(-500, 501, 100)]]
        self.assertEqual(joined(east, north), [((-100, 0, 34), (0, 0, 0))])
        self.assertEqual(joined(north, east), [((0, 0, 0), (-100, 0, 34))])


class Reader(unittest.TestCase):
    def test_the_tools_reader_gives_every_variant_its_code(self):
        pair = L.read_header(fr.stretches())
        for name, (data, why) in fr.variants().items():
            with self.subTest(name):
                if data is None:
                    continue
                if why == 'OK':
                    self.assertEqual(T.read_table(data, pair)['header']['places'], len(fr.PLACES))
                    continue
                with self.assertRaises(T.Refused) as got:
                    T.read_table(data, pair)
                self.assertEqual(got.exception.why, why, str(got.exception))

    def test_a_plans_most_is_all_of_its_block(self):
        """3500 roads of two places: 130,092 bytes of rows, search and buffer, 134,436 with the plan's own numbers."""
        self.assertEqual((T.plan_bytes(7000, 0) - T.PLAN_OWN, T.plan_bytes(7000, 0)), (130092, 134436))
        most = max(n for n in range(1, 4000) if T.plan_bytes(2 * n, 0) <= T.PLAN_MOST)
        data = fr.separate(most)
        self.assertEqual(T.read_table(data)['header']['plan_bytes'], fr.plan_bytes(2 * most, 0))
        for more in (most + 1, 3500):
            with self.assertRaises(T.Refused) as got:
                T.read_table(fr.separate(more))
            self.assertEqual(got.exception.why, 'BIG')
        # and the build does not write one
        rows = [(k // 100, k % 100 + 1, k % 100 + 2, 0, [(500 * (k % 100), 1000 * (k // 100), 76),
                                                         (500 * (k % 100) + 100, 1000 * (k // 100), 76)]) for k in range(3500)]
        with self.assertRaises(ValueError) as got:
            T.build(fr.stretches(['road_%d' % k for k in range(35)], rows, [101] * 35))
        self.assertIn('a plan of 134436 bytes (131072 at most)', str(got.exception))

    def test_every_refusal_has_a_variant(self):
        self.assertEqual({why for _, why in fr.variants().values()}, set(T.WHY) - {'READ'})    # aga_roadplan_test.c cuts one

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_engines_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, listed = Path(tmp), []
            for name, (data, why) in fr.variants().items():
                listed.append('%s %s' % (name, why))
                if data is not None:
                    (folder / (name + '.lut')).write_bytes(data)
            (folder / 'verdicts.txt').write_text('\n'.join(listed) + '\n', encoding='ascii')
            (folder / 'stretches.lut').write_bytes(fr.stretches())
            (folder / 'based.lut').write_bytes(b'p' * 37 + fr.small())
            for name, st in (('large', fr.large()[0]), ('real', repository())):
                (folder / (name + '-stretches.lut')).write_bytes(st)
                (folder / (name + '.lut')).write_bytes(T.table_of(st)[0])
            native.NativeSourceTests().compile_run(
                'aga_roadplan_test.c', [SRC / 'aw_roadplan_rules.c', SRC / 'aw_routenet_rules.c'], cflags=UBSAN,
                arguments=(tmp, 'large.lut', 'large-stretches.lut', 'real.lut', 'real-stretches.lut'))

    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_reader_compiles_with_the_own_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
            r = subprocess.run(['cc', '-fsyntax-only', '-std=gnu89', '-Wall', '-Wextra', '-Wno-unused-parameter',
                                '-Wno-missing-field-initializers', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes',
                                '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + tmp, '-I' + str(SRC),
                                str(SRC / 'aw_roadplan_rules.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            self.assertEqual([x for x in r.stderr.splitlines() if 'warning:' in x and 'aga_test_files' not in x], [])


class Large(unittest.TestCase):
    def test_three_times_the_routes_stay_under_100_kb_a_plan(self):
        st, routes = fr.large()
        data, report = T.table_of(st)                                          # its own checks pass
        self.assertGreaterEqual(routes, 150)
        self.assertEqual(report['routes'], routes)
        self.assertEqual(len(report['groups']), 1)                             # every road crosses into one network
        self.assertLessEqual(report['plan_bytes'], 100000)
        self.assertEqual(report['left'], [])
        # a table that would take more than a plan may is refused when it is built, not when a walk needs it
        with unittest.mock.patch.object(T, 'PLAN_MOST', report['plan_bytes'] - 1):
            with self.assertRaises(ValueError) as got:
                T.build(st)
            self.assertIn('more than a plan takes', str(got.exception))


def ways(tab):
    """{place: [(place, cost)]} of the table's view TAB, one-way ways one way."""
    out = {}
    for k, p in enumerate(tab['places']):
        if not p['end']:
            if not (p['one_way'] and p['back']):
                out.setdefault(k, []).append((k + 1, p['units']))
            if not (p['one_way'] and not p['back']):
                out.setdefault(k + 1, []).append((k, p['units']))
    for a, b, cost in tab['joins']:
        out.setdefault(tab['junctions'][a]['place'], []).append((tab['junctions'][b]['place'], cost))
    return out


@unittest.skipUnless((ROOT / 'config' / L.DIGEST).is_file(), 'the repository digest')
class RepositoryRoads(unittest.TestCase):
    """The roads of the digest that is there: properties, never its counts (a new walk changes those)."""
    @classmethod
    def setUpClass(cls):
        cls.st = repository()
        cls.data, cls.report = T.table_of(cls.st)
        cls.tab = T.read_table(cls.data, L.read_header(cls.st))
        cls.held = T.stretches_of(L.read_table(cls.st))

    def spot(self, p):
        return self.held[p['stretch']]['samples'][p['sample']]

    def test_every_place_stands_on_its_stretch_and_every_leg_is_on_a_road(self):
        used = set()
        for p in self.tab['places']:
            at = self.spot(p)
            used.add(p['stretch'])
            self.assertLessEqual(max(abs(at[0] - p['at'][0]), abs(at[1] - p['at'][1])), T.UNIT / 2)
            self.assertEqual(at[2], p['at'][2])
        left = {x['stretch'] for x in self.report['left']}
        self.assertEqual(used | left, set(range(len(self.held))))
        self.assertFalse(used & left)

    def test_every_join_keeps_the_road_networks_rule(self):
        self.assertTrue(self.tab['joins'])
        chain, at = [], 0
        for j in self.tab['junctions']:
            chain.append(at)
            at += not j['units']
        for a, b, cost in self.tab['joins']:
            self.assertNotEqual(chain[a], chain[b])
            p, q = (self.spot(self.tab['places'][self.tab['junctions'][x]['place']]) for x in (a, b))
            self.assertTrue(rule_holds(p, q), (a, b, p, q))
            self.assertEqual(cost, round(route_network.level(p, q)) + 256)

    def test_no_join_climbs_from_a_road_to_one_over_it(self):
        """Every join that climbs more than a step, its two walks held against each other a spot every 8 units."""
        def about(p):
            s = self.held[p['stretch']]['samples']
            out, k = [], p['sample']
            for way in (s[k::-1], s[k:]):
                run = 0.0
                for a, b in zip(way, way[1:]):
                    n = max(1, round(T.level(a, b) / 8))
                    out += [tuple(a[i] + (b[i] - a[i]) * m / n for i in range(3)) for m in range(n + 1)]
                    run += T.level(a, b)
                    if run > 256:
                        break
            return out
        climbs = 0
        for a, b, _ in self.tab['joins']:
            one, two = (self.tab['places'][self.tab['junctions'][x]['place']] for x in (a, b))
            if a > b or abs(self.spot(one)[2] - self.spot(two)[2]) <= 34:
                continue
            climbs += 1
            for p in about(one):
                for q in about(two):
                    # a spot of 8 units either way: half a step more than the rule's own step
                    if T.level(p, q) <= 8:
                        self.assertLessEqual(abs(p[2] - q[2]), 34 + 17, (self.spot(one), self.spot(two), p, q))
        self.assertGreater(climbs, 0)

    def test_the_table_and_a_plan_within_their_bytes(self):
        self.assertEqual(self.report['bytes'], len(self.data))
        self.assertLessEqual(self.report['bytes'], 256 * 1024)
        self.assertLessEqual(self.report['plan_bytes'], T.PLAN_MOST)
        longest = max(math.ceil(T.level(a, b)) for s in self.held for a, b in zip(s['samples'], s['samples'][1:]))
        self.assertLessEqual(self.report['longest'], T.PLACE_UNITS + longest)

    def test_balmora_to_pelagiad_has_a_road(self):
        places, on = self.tab['places'], ways(self.tab)
        start, end = (-21415, -17052), (1385, -56731)
        near = [k for k, p in enumerate(places) if T.level(p['at'], start) <= 2048]
        there = {k for k, p in enumerate(places) if T.level(p['at'], end) <= 2048}
        self.assertTrue(near and there)
        cost, heap, got = dict.fromkeys(near, 0), [(0, k) for k in near], None
        heapq.heapify(heap)
        while heap:
            c, k = heapq.heappop(heap)
            if c > cost[k]:
                continue
            if k in there:
                got = c
                break
            for m, units in on.get(k, ()):
                if c + units < cost.get(m, math.inf):
                    cost[m] = c + units
                    heapq.heappush(heap, (c + units, m))
        self.assertIsNotNone(got)
        self.assertLess(got, 2.5 * T.level(start, end))


class Image(unittest.TestCase):
    def test_the_image_step_writes_the_table_beside_the_stretches(self):
        with tempfile.TemporaryDirectory(prefix='route-roads-') as tmp:
            id1, out = Path(tmp) / 'id1', Path(tmp) / 'out'
            id1.mkdir()
            (id1 / L.NAME).write_bytes(fr.stretches())
            with contextlib.redirect_stdout(io.StringIO()) as said:
                report = T.image_step(id1, out)
            self.assertEqual((id1 / T.NAME).read_bytes(), fr.small())
            saved = json.loads((out / 'route-roads-table.json').read_text(encoding='utf-8'))
            self.assertEqual((saved['sha256'], saved['plan_bytes']), (report['sha256'], report['plan_bytes']))
            self.assertIn('Roads table: route-roads.lut, %d bytes: %d places' % (len(fr.small()), len(fr.PLACES)),
                          said.getvalue())
            self.assertIn('0 bytes resident', said.getvalue())
            self.assertEqual(report['key'], T.table_key(fr.stretches()))
            self.assertNotEqual(report['key']['key'], T.table_key(fr.stretches() + b' ')['key'])

    def test_the_build_makes_it_right_after_the_stretches(self):
        text = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        self.assertLess(text.index('    route_stretch_step(id1, out)\n'), text.index('    route_road_step(id1, out)\n'))
        self.assertIn('from route_road_lut import image_step as route_road_step', text)
        import build_profile
        self.assertIn(('build_aga image', 'route_road_lut:image_step'), build_profile.PHASES)
        self.assertIn('route_road_lut:image_step', build_profile.INSTRUMENT['build_aga image'])

    def test_the_key_holds_no_version(self):
        import code_key
        made = code_key.code_key([('tools/route_road_lut.py', 'table_of')])
        self.assertFalse(made['uncertain'])
        reached = set(made['files'])
        self.assertIn('tools/route_road_lut.py', reached)
        self.assertIn('tools/route_stretch_lut.py', reached)
        for name in ('VERSION', 'tools/project_version.py', 'tools/route_network.py'):
            self.assertNotIn(name, reached)

    def test_the_engine_builds_the_reader_and_the_release_carries_it(self):
        self.assertTrue('aw_body.c aw_routenet_rules.c aw_roadplan_rules.c ' in
                        (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='latin-1'))
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/route_road_lut.py', 'engine/aga/src/aw_roadplan.h', 'engine/aga/src/aw_roadplan_rules.c',
                     'tests/aga_roadplan_test.c', 'tests/route_roads_fixture.py', 'tests/test_route_road_lut.py'):
            self.assertIn(name, files)


class Commands(unittest.TestCase):
    def test_write_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            st, out, rep = Path(tmp) / L.NAME, Path(tmp) / T.NAME, Path(tmp) / 'report.json'
            st.write_bytes(fr.stretches())
            with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(T.main(['write', '--stretches', str(st), '--out', str(out), '--report', str(rep)]), 0)
                self.assertEqual(T.main(['check', str(out), '--stretches', str(st)]), 0)
                self.assertEqual(T.main(['check', str(out), '--stretches', str(st), '--json']), 0)
                (Path(tmp) / 'bad.lut').write_bytes(b'AWVX' + out.read_bytes()[4:])
                self.assertEqual(T.main(['check', str(Path(tmp) / 'bad.lut'), '--stretches', str(st)]), 1)
                self.assertEqual(T.main(['check', str(Path(tmp) / 'none.lut'), '--stretches', str(st)]), 2)
            self.assertIn('NOT_A_TABLE', said.getvalue())
            self.assertIn('0 problems', said.getvalue())
            self.assertEqual(json.loads(rep.read_text(encoding='utf-8'))['places'], len(fr.PLACES))


if __name__ == '__main__':
    unittest.main()
