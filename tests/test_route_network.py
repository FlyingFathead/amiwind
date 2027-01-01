# SPDX-License-Identifier: GPL-3.0-only
"""The road network of the saved routes (tools/route_network.py): routes joined where they meet (a point within the
join distance of another route's point, else of its leg, or two legs that cross), the joins a rise, a placed object or
a deck refuses, one-way legs, the planned walk between two places as one waypoint file with its pieces, the stretches
it cuts, the report, the network file and the nearest point a walker can reach. Synthetic routes and objects in
temporary folders, and a fixture of six routes as drawn on the game map (their points and place names, no notes)."""
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import map_paths as mp  # noqa: E402
import route_network as rn  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'route_network_fixture.json'


def awpoint(title, points, find=None, place='EXTERIOR', notes=None):
    lines = ['AWPOINT 1', 'TITLE ' + title, place, 'FOLLOWGROUND on']
    for k, p in enumerate(points):
        lines.append('%d %d %d' % tuple(p))
        lines += ['NOTE ' + n for n in (notes or {}).get(k + 1, [])]
    return '\n'.join(lines + ([find] if find else [])) + '\n'


def route(rid, points, frm='', to='', title=None, replaces='', find=None, place='EXTERIOR', notes=None):
    return {'id': rid, 'points': points, 'from': frm, 'to': to, 'title': title or '%s to %s' % (frm or rid, to or rid),
            'replaces': replaces, 'find': find, 'place': place, 'notes': notes}


def square(cx, cy, half):
    return [cx - half, cy - half, cx + half, cy - half, cx + half, cy + half, cx - half, cy + half]


# rows as tools/game_map.py writes them: kind, id, centre x, y, top, outline, ref, bottom, axis
OBJECTS = {'format': mp.OBJECTS_FORMAT, 'objects': [
    ['wall', 'ex_t_wall_01', 1000, 150, 400, [800, 140, 1200, 140, 1200, 160, 800, 160], 201, 0, None],
    ['bridge', 'ex_t_bridge_01', 5000, 1000, 320, [4600, 936, 5400, 936, 5400, 1064, 4600, 1064], 104, -300, None],
    ['door', 't_door_01', 3000, 3000, 100, [2960, 2990, 3040, 2990, 3040, 3010, 2960, 3010], 103, -100, None]]}
PLACES = {'places': [{'name': 'Test Town', 'x': 100, 'y': 100, 'cells': [[0, 0]], 'names': []}], 'regions': [],
          'doors': [{'name': 'Test Town, Inn', 'x': 3000, 'y': 3000, 'z': 0, 'cell': [0, 0], 'id': 't_door_01',
                     'reference': 103, 'interior': 'Test Town, Inn'}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def saved(self, *routes, name='saved'):
        folder = self.dir / name
        folder.mkdir()
        index = ['# awpoint index v1']
        for r in routes:
            f = '%s.awpoint' % r['id']
            (folder / f).write_text(awpoint(r['title'], r['points'], r['find'], r['place'], r['notes']),
                                    encoding='ascii')
            index.append('\t'.join([r['id'], f, r['title'], r['from'], r['to'], r['replaces'], '']))
        (folder / 'index.txt').write_text('\n'.join(index) + '\n', encoding='ascii')
        return folder

    def net(self, *routes, join=rn.JOIN_UNITS, map_folder=None):
        return rn.build(self.saved(*routes), map_folder, join)

    def game_map(self, places=True, name='map', heights=None):
        """A map folder as tools/game_map.py writes it: OBJECTS, PLACES and HEIGHTS ({(cx, cy): f(i, j)}: each land
        cell's 65 x 65 heights by column i and row j, rows south to north, every cell's water at 0)."""
        gm = self.dir / name
        (gm / 'maps' / 'm1').mkdir(parents=True)
        (gm / 'maps' / 'm1' / 'objects.json').write_text(json.dumps(OBJECTS), encoding='utf-8')
        layers = {'objects': 'objects.json'}
        if places:
            (gm / 'maps' / 'm1' / 'places.json').write_text(json.dumps(PLACES), encoding='utf-8')
            layers['places'] = 'places.json'
        if heights:
            (gm / 'maps' / 'm1' / 'heights').mkdir()
            for (cx, cy), f in heights.items():
                (gm / 'maps' / 'm1' / 'heights' / ('%d_%d.f32' % (cx, cy))).write_bytes(
                    struct.pack('<4225f', *[f(i, j) for j in range(65) for i in range(65)]))
            cells = [{'cell': list(c), 'name': '', 'region': '', 'water': 0.0} for c in heights]
            (gm / 'maps' / 'm1' / 'names.json').write_text(json.dumps({'format': 'aw-game-map-names-1',
                                                                       'regions': {}, 'cells': cells}),
                                                           encoding='utf-8')
            layers.update(heights='heights/{x}_{y}.f32', names='names.json')
        (gm / 'index.json').write_text(json.dumps({'root': 'maps/m1', 'layers': layers}), encoding='utf-8')
        return gm

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rn.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()


WEST = route('r001', [(0, 0, 0), (1000, 0, 0), (2000, 0, 0)], 'West End', 'Middle')


def north(gap, z=0, rid='r002'):
    return route(rid, [(2000, gap, z), (2000, gap + 1000, z)], 'Middle', 'North End')


def pieces(plan):
    return [p['text'] for p in plan['pieces']]


class Joins(Base):
    def test_a_point_within_the_join_distance_joins(self):
        net = self.net(WEST, north(200))
        self.assertEqual([(j['kind'], j['a'], rn.pos_text(j['a_pos']), j['b'], rn.pos_text(j['b_pos']),
                           round(j['units'])) for j in net.joins], [('point', 'r001', '3', 'r002', '1', 200)])
        plan = net.plan('West End', 'North End')
        self.assertEqual(pieces(plan), ['r001 1-3', 'r002 1-2'])
        self.assertEqual(round(plan['units']), 3200)          # the walk's own units, the join's search cost left out
        self.assertEqual(net.groups(), [['r001', 'r002']])

    def test_at_the_join_distance_joined_just_over_not_but_a_near_miss(self):
        self.assertEqual(len(self.net(WEST, north(256)).joins), 1)
        self.tmp.cleanup()
        self.setUp()
        net = self.net(WEST, north(257))
        self.assertEqual(net.joins, [])
        self.assertIsNone(net.plan('West End', 'North End'))
        self.assertIn({'a': 'r001', 'end': 'end', 'position': 2.0, 'b': 'r002', 'b_at': 0.0, 'units': 257.0},
                      net.near_misses())
        report = rn.report_text(net)
        self.assertIn('r001 3 (end: Middle) is 257 units from r002 1 (start)', report)
        self.assertIn('lone pieces: 2', report)
        code, out, _ = self.run_main('plan', self.dir / 'saved', 'West End', 'North End')
        self.assertEqual(code, 1)
        self.assertIn('no walk joins "West End" and "North End" ("West End" in group 1, "North End" in group 2',
                      out)

    def test_a_route_end_joins_another_route_s_leg(self):
        net = self.net(WEST, route('r002', [(500, 100, 0), (500, 2000, 0)], 'Middle', 'North End'))
        self.assertEqual([rn.join_line(net, j) for j in net.joins], [
            "r001 1.50 - r002 1 (start): leg, 100 units, rise 0 (r001 1.50 between its leg's end heights)"])
        plan = net.plan('r001', 'r002')
        self.assertEqual(pieces(plan), ['r001 1-1.50', 'r002 1-2'])
        self.assertEqual(plan['points'], [[0, 0, 0], [500, 0, 0], [500, 100, 0], [500, 2000, 0]])

    def test_a_route_joins_another_mid_route_and_a_piece_walks_backwards(self):
        # the second point of r002 lies 11 units from r001's third: neither is a route end
        net = self.net(route('r001', [(x, 0, 0) for x in range(0, 5000, 1000)], 'West End', 'East End'),
                       route('r002', [(2000, -1500, 0), (2008, 8, 0), (2000, 1500, 0)], 'South End', 'North End'))
        self.assertEqual([rn.join_line(net, j) for j in net.joins], ['r001 3 - r002 2: point, 11 units, rise 0'])
        self.assertEqual(pieces(net.plan('South End', 'East End')), ['r002 1-2', 'r001 3-5'])
        self.assertEqual(pieces(net.plan('North End', 'West End')), ['r002 3-2', 'r001 3-1'])

    def test_two_legs_that_cross_are_joined_where_they_cross(self):
        net = self.net(route('r001', [(-1000, 0, 0), (1000, 0, 0)], 'West End', 'East End'),
                       route('r002', [(0, -1000, 0), (0, 1000, 0)], 'South End', 'North End'))
        self.assertEqual([rn.join_line(net, j) for j in net.joins], [
            "r001 1.50 - r002 1.50: crossing, 0 units, rise 0 (r001 1.50 between its leg's end heights, r002 1.50 "
            "between its leg's end heights)"])
        plan = net.plan('West End', 'North End')
        self.assertEqual(pieces(plan), ['r001 1-1.50', 'r002 1.50-2'])
        self.assertEqual(plan['points'], [[-1000, 0, 0], [0, 0, 0], [0, 1000, 0]])     # the shared point once

    def test_a_rise_more_than_a_step_and_steeper_than_the_join_slope_is_not_joined(self):
        steep = self.net(WEST, north(100, 200))
        self.assertEqual(steep.joins, [])
        self.assertEqual([j['why'] for j in steep.refused],
                         ['a rise of 200 over 100 units (more than a step and steeper than 30 degrees)'])
        self.assertIn('joins not made: 1', rn.report_text(steep))
        for gap, z, joined in ((100, 57, True), (100, 58, False), (10, 34, True), (10, 35, False)):
            self.tmp.cleanup()
            self.setUp()
            self.assertEqual(bool(self.net(WEST, north(gap, z)).joins), joined, (gap, z))

    def test_a_bridge_does_not_join_the_road_under_it(self):
        # no map: the points alone. The straight from the bridge's point to the road's next one, 200 on, is 22 degrees
        def joins(up, south=((0, -600), (0, -200), (0, 0), (0, 600)), east=((-600, 0), (0, 0), (600, 0))):
            self.tmp.cleanup()
            self.setUp()
            net = self.net(route('r001', [(x, y, 76 + up) for x, y in east], 'West End', 'East End'),
                           route('r002', [(x, y, 76) for x, y in south], 'South End', 'North End'))
            return [(j['kind'], j['at_a'], j['at_b']) for j in net.joins], [j['why'] for j in net.refused]
        made, why = joins(80)
        self.assertEqual(made, [])
        self.assertIn('a rise of 80 over 0 units (more than a step and steeper than 30 degrees)', why)
        # one under the other by a point on a leg, or with no point near the crossing at all
        for south in (((0, -600), (0, -200), (0, 600)), ((0, -900), (0, 900)), ((0, -200), (0, 0)), ((0, -200), (0, -20))):
            self.assertEqual(joins(80, south)[0], [], south)
        self.assertEqual(joins(80, east=((-900, 0), (900, 0)))[0], [])
        # it lies over the road further on, 150 from the join's own ends
        made, why = joins(80, ((-150, -600), (-150, 600)), ((-600, 0), (0, 0)))
        self.assertEqual((made, why[0]), ([], 'a rise of 80 where the one road lies over the other'))
        # level, or a step: joined at the crossing's own points as before
        for up in (0, 34):
            self.assertEqual(joins(up), ([('point', [0, 0, 76 + up], [0, 0, 76]), ('point', [0, 0, 76 + up], [0, -200, 76])], []))

    def test_a_hillside_beside_a_road_stays_joined(self):
        # side by side, 150 apart, one 60 higher: 22 degrees between them all along, and no one under the other
        net = self.net(route('r001', [(x, 0, 0) for x in (0, 600, 1200)], 'West End', 'East End'),
                       route('r002', [(x, 150, 60) for x in (0, 600, 1200)], 'West Hill', 'East Hill'))
        self.assertEqual([(j['kind'], j['at_a'], j['at_b']) for j in net.joins],
                         [('point', [x, 0, 0], [x, 150, 60]) for x in (0, 600, 1200)])
        self.assertEqual(net.refused, [])

    def test_a_long_legs_own_height_between_its_ends_is_not_known(self):
        # the leg climbs from 0 to 300 along 3000 units: where it passes the road's end its height is anything between
        net = self.net(route('r001', [(-1500, 0, 0), (1500, 0, 300)], 'West End', 'East End'),
                       route('r002', [(0, 100, 30), (0, 1500, 30)], 'Middle', 'North End'))
        self.assertEqual([(j['kind'], j['rise']) for j in net.joins], [('leg', 0.0)])

    def test_routes_in_other_places_never_join(self):
        net = self.net(WEST, route('r002', [(2000, 0, 0), (2000, 900, 0)], 'Middle', 'Inn',
                                   place='INTERIOR "Test Town, Inn"'))
        self.assertEqual(net.joins, [])
        self.assertEqual(net.near_misses(), [])


class Walks(Base):
    def test_a_leg_over_the_walk_limit_down_as_drawn_goes_one_way(self):
        net = self.net(route('r001', [(0, 0, 0), (1000, 0, 0), (1050, 0, -100)], 'Top', 'Bottom'))
        self.assertEqual(sorted(net.one_way['r001']), [1])
        self.assertEqual(pieces(net.plan('Top', 'Bottom')), ['r001 1-3'])
        self.assertIsNone(net.plan('r001:3', 'r001:1'))
        self.assertIn('r001 leg 2 (points 2-3): down 100 at 63 degrees as drawn', rn.report_text(net))

    def test_history_lines_are_left_out(self):
        old = route('r001', [(0, 0, 0), (5000, 5000, 0)], 'West End', 'Middle')
        net = self.net(old, dict(WEST, id='r002', replaces='r001'))
        self.assertEqual(net.order, ['r002'])
        self.assertEqual(net.history, 1)
        self.assertIn('1 current route(s) of', rn.report_text(net))

    def test_the_plan_file_its_pieces_notes_find_and_check(self):
        folder = self.saved(dict(WEST, notes={2: ['look at the bridge']}),
                            dict(north(200), find='FIND door ref 7'))
        out = self.dir / 'planned.awpoint'
        code, text, _ = self.run_main('plan', folder, 'West End', 'north end', '--out', out)
        self.assertEqual(code, 0)
        self.assertIn('  r001 1-3', text)
        self.assertIn('check: NOT VERIFIED', text)
        plan = out.read_text(encoding='ascii')
        self.assertIn('\n# pieces: r001 1-3, r002 1-2\n', plan)
        self.assertIn('\n# planned by: tools/route_network.py', plan)
        got = mp.parse_awpoint(plan)
        self.assertEqual(got['title'], 'West End to North End (planned)')
        self.assertEqual(got['points'], [[0, 0, 0], [1000, 0, 0], [2000, 0, 0], [2000, 200, 0], [2000, 1200, 0]])
        self.assertEqual(got['notes'][1], ['look at the bridge'])
        self.assertEqual(got['find'], mp.parse_find('door ref 7'))
        # walked the other way, the walk does not end at the door
        self.assertIsNone(rn.build(folder).plan('North End', 'West End')['find'])

    def test_an_unknown_place_or_folder_is_refused(self):
        folder = self.saved(WEST)
        code, _, err = self.run_main('plan', folder, 'Nowhere', 'Middle')
        self.assertEqual(code, 2)
        self.assertIn('no route end is named "Nowhere"; the places: Middle; West End', err)
        self.assertEqual(self.run_main('plan', folder, 'r009', 'Middle')[0], 2)
        self.assertEqual(self.run_main('plan', folder, 'r001:4', 'Middle')[0], 2)
        self.assertEqual(self.run_main('plan', folder, 'Middle', 'Middle')[0], 2)
        self.assertEqual(self.run_main('report', self.dir / 'nothing')[0], 2)
        self.assertEqual(self.run_main('report', folder, '--map', self.dir / 'nothing')[0], 2)


class Map(Base):
    def test_a_join_through_a_placed_object_is_not_made(self):
        # r001's end and r002's start, 200 units apart, with a wall between them
        routes = (route('r001', [(0, 0, 0), (1000, 0, 0)], 'West End', 'Middle'),
                  route('r002', [(1000, 200, 0), (1000, 1200, 0)], 'Middle', 'North End'))
        self.assertEqual(len(rn.build(self.saved(*routes)).joins), 1)
        net = rn.build(self.dir / 'saved', self.game_map())
        self.assertEqual(net.joins, [])
        self.assertEqual([j['why'] for j in net.refused], ['runs into ex_t_wall_01 (ref 201)'])

    def test_legs_that_cross_on_a_deck_are_not_joined(self):
        net = self.net(route('r001', [(4000, 1000, 0), (6000, 1000, 0)], 'West End', 'East End'),
                       route('r002', [(5000, 0, 0), (5000, 2000, 0)], 'South End', 'North End'),
                       map_folder=self.game_map())
        self.assertEqual(net.joins, [])
        self.assertEqual([j['why'] for j in net.refused], ['crosses on the deck of ex_t_bridge_01 (ref 104) (which '
                                                           'leg is on it is not known)'])

    def test_a_point_put_on_a_long_leg_takes_the_map_s_ground_height(self):
        # the shape at Zergonipal: a 1695-unit leg drawn on the ground at 395 and 351 over a hollow at 287, and the
        # next route's first point 20 units from it in the hollow
        def ground(i, j):
            return 351.0 if i <= 7 else 395.0 if i >= 19 else 287.0
        routes = (route('r001', [(51640, 129876, 395), (49948, 129972, 351)], 'East', 'West'),
                  route('r002', [(51086, 129927, 287), (51363, 130973, 287)], 'Hollow', 'North'))
        old = rn.build(self.saved(*routes))
        self.assertEqual(old.joins, [])
        self.assertEqual([(j['a_height'], j['b_height'], round(j['rise'])) for j in old.refused],
                         [('leg ends', 'drawn', 64)])
        net = rn.build(self.dir / 'saved', self.game_map(heights={(6, 15): ground}))
        self.assertEqual([rn.join_line(net, j) for j in net.joins], [
            "r001 1.32 - r002 1 (start): leg, 20 units, rise 0 (r001 1.32 at the map's ground height)"])
        plan = net.plan('East', 'North')
        self.assertEqual(pieces(plan), ['r001 1-1.32', 'r002 1-2'])
        self.assertEqual(plan['points'][1][2], 287)            # the planned point at the ground, not between the ends
        # a map without its heights layer: the leg's end heights, as without a map
        bare = rn.build(self.dir / 'saved', self.game_map(name='bare'))
        self.assertEqual(bare.joins, [])

    def test_route_ends_are_named_by_the_map_s_places_and_doors(self):
        # r001's start in the cell of Test Town, the rest in the next cell (8192 units a side), r002 to the inn's door
        net = self.net(route('r001', [(100, 100, 0), (9000, 100, 0)], '', ''),
                       route('r002', [(9000, 300, 0), (12000, 2900, 0)], '', '', find='FIND door ref 103'),
                       map_folder=self.game_map())
        self.assertEqual(net.labels[('r001', 0.0)], ['Test Town'])
        self.assertIn('Test Town, Inn', net.labels[('r002', 1.0)])
        self.assertEqual(pieces(net.plan('Test Town', 'test town, inn')), ['r001 1-2', 'r002 1-2'])
        bare = rn.build(self.dir / 'saved', self.game_map(places=False, name='bare'))     # a map without places
        self.assertIsNone(bare.places)
        self.assertNotIn(('r001', 0.0), bare.labels)


class Nearest(Base):
    def test_the_nearest_point_a_walker_can_reach(self):
        net = self.net(WEST)
        got = net.nearest(1000, 100, 0)
        self.assertEqual((got['route'], got['at'], round(got['units'])), ('r001', '2', 100))
        self.assertIsNone(net.nearest(1000, 100, 0, within=50))
        self.assertIsNone(net.nearest(1000, 100, 500))          # 500 above the road: not reached
        self.assertEqual(net.nearest(1900, 10, 40)['at'], '3')  # 40 over 101 units: within the join slope


class NetworkFile(Base):
    def test_points_with_their_place_and_legs_with_their_cost(self):
        folder = self.saved(WEST, route('r002', [(500, 100, 0), (500, 2000, 0)], 'Middle', 'North End'))
        out = self.dir / 'network.json'
        code, text, _ = self.run_main('build', folder, '--out', out)
        self.assertEqual(code, 0)
        self.assertIn('route network: 2 route(s) (0 history line(s) left out), 6 points', text)
        data = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(data['format'], 'aw-route-network-1')
        self.assertIn({'route': 'r001', 'index': 1.5, 'at': '1.50', 'x': 500.0, 'y': 0.0, 'z': 0.0,
                       'height': 'leg ends'}, data['points'])
        self.assertEqual([(g['a_height'], g['b_height']) for g in data['joins']], [('leg ends', 'drawn')])
        self.assertIn({'route': 'r001', 'index': 1, 'at': '1', 'x': 0.0, 'y': 0.0, 'z': 0.0, 'places': ['West End']},
                      data['points'])
        joins = [g for g in data['legs'] if g['kind'] == 'join']
        self.assertEqual([(g['units'], g['cost']) for g in joins], [(100.0, 356.0), (100.0, 356.0)])
        roads = [g for g in data['legs'] if g['kind'] == 'road']
        self.assertEqual(len(roads), 2 * 4)        # r001's two legs, one cut by the join's point, and r002's: both ways
        self.assertTrue(all(g['route'] in ('r001', 'r002') for g in roads))
        self.assertEqual(data['groups'], [['r001', 'r002']])


class Fixture(Base):
    """Six routes as drawn on the game map: Molag Mar to Erabenimsun Camp, on to Tel Fyr, Uvirith's Grave, Zainab
    Camp and Tel Vos, and from Tel Vos (Vos) to Ahemmusa Camp."""

    def fixture(self, *ids):
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        rows = {r['id']: r for r in data['routes']}
        return [route(i, rows[i]['points'], rows[i]['from'], rows[i]['to'], rows[i]['title']) for i in ids]

    def test_molag_mar_to_zainab_camp(self):
        net = self.net(*self.fixture('r045', 'r047', 'r048', 'r049'))
        self.assertEqual(net.groups(), [['r045', 'r047', 'r048', 'r049']])
        plan = net.plan('Molag Mar', 'Zainab Camp')
        self.assertEqual(pieces(plan), ['r045 1-118', 'r047 2-18', 'r048 1-15', 'r049 1-99'])
        self.assertEqual(len(plan['points']), 118 + 17 + 15 + 99)
        # r045's way into Erabenimsun Camp and r047's way out run along one road: the walk turns where they meet
        self.assertEqual([c['text'] for c in plan['cuts']], ['r045 118-119 and r047 1-2'])
        self.assertEqual(plan['cuts'][0]['places'], ['Erabenimsun Camp'])
        self.assertTrue(rn.cut_text(plan['cuts'][0]).endswith(
            '; r045 itself still walks to Erabenimsun Camp, r047 itself still walks from Erabenimsun Camp'))
        self.assertIn('\n# cut: r045 118-119 and r047 1-2 left out', rn.plan_text(net, plan))
        self.assertEqual(pieces(net.plan('Molag Mar', 'Erabenimsun Camp')), ['r045 1-119'])
        joins = {rn.join_line(net, j) for j in net.joins}
        self.assertIn('r047 18 - r048 1 (start): point, 41 units, rise 7', joins)
        self.assertIn('r048 15 - r049 1 (start): point, 106 units, rise 0', joins)

    def test_tel_vos_to_ahemmusa_camp_joins_zainab_camp_to_tel_vos_mid_route(self):
        net = self.net(*self.fixture('r049', 'r050', 'r051'))
        mid = [j for j in net.joins if (j['a'], j['b']) == ('r050', 'r051') and j['b_pos'] == 1.0]
        self.assertEqual([(j['kind'], j['a_pos'], round(j['units'])) for j in mid], [('point', 32.0, 11)])
        self.assertIn('r049 99 (end) - r050 1 (start): point, 175 units, rise 4', {rn.join_line(net, j)
                                                                                    for j in net.joins})
        self.assertEqual(net.groups(), [['r049', 'r050', 'r051']])


if __name__ == '__main__':
    unittest.main()
