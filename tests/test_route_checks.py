# SPDX-License-Identifier: GPL-3.0-only
"""The route checks list (tools/route_checks.py): one line per saved route of a folder's index with its map check
(what the crossing check lists, the heights under a deck said apart, steep legs, its end) and VERIFIED only from a
passed walk record. Synthetic routes and objects in temporary folders only, never the game's."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import map_paths as mp  # noqa: E402
import route_checks as rc  # noqa: E402


def square(cx, cy, half):
    return [cx - half, cy - half, cx + half, cy - half, cx + half, cy + half, cx - half, cy + half]


# rows as tools/game_map.py writes them: kind, id, centre x, y, top, outline, ref, bottom, axis
OBJECTS = {'format': mp.OBJECTS_FORMAT, 'objects': [
    ['building', 'ex_t_house_01', 1000, 1000, 600, square(1000, 1000, 256), 101, 0, None],
    ['bridge', 'ex_t_bridge_01', 5000, 1000, 320, [4600, 936, 5400, 936, 5400, 1064, 4600, 1064], 104, -300, None],
    ['wall', 'ex_t_wall_gate_01', 7000, 1000, 400, [6744, 984, 7256, 984, 7256, 1016, 6744, 1016], 109, 0, None],
    ['door', 't_door_01', 3000, 3000, 100, [2960, 2990, 3040, 2990, 3040, 3010, 2960, 3010], 103, -100, None]]}

ROUTES = {
    'r001': ('into_the_house.awpoint', 'Into the house', '', [(500, 1000, 0), (1500, 1000, 0)], None),
    'r002': ('round_the_house.awpoint', 'Into the house (checked)', 'r001',
             [(500, 1000, 0), (500, 1500, 0), (1500, 1500, 0)], None),
    'r003': ('over_the_bridge.awpoint', 'Over the bridge', '',
             [(5000, 600, 0), (5000, 1000, 0), (5000, 1400, 0)], None),
    'r004': ('through_the_gate.awpoint', 'Through the gate', '',
             [(7000, 600, 0), (7000, 1400, 0), (7000, 1500, 200), (7000, 1520, 210)], 'FIND door ref 103')}


def awpoint(title, points, find):
    lines = ['AWPOINT 1', 'TITLE ' + title, 'EXTERIOR', 'FOLLOWGROUND on'] + ['%d %d %d' % p for p in points]
    return '\n'.join(lines + ([find] if find else [])) + '\n'


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.saved = self.dir / 'saved'
        self.saved.mkdir()
        index = ['# awpoint index v1']
        for rid, (name, title, replaces, points, find) in ROUTES.items():
            (self.saved / name).write_text(awpoint(title, points, find), encoding='utf-8')
            index.append('\t'.join([rid, name, title, '', '', replaces, '']))
        (self.saved / 'index.txt').write_text('\n'.join(index) + '\n', encoding='ascii')
        self.objects = mp.object_rows(OBJECTS)

    def tearDown(self):
        self.tmp.cleanup()

    def walks(self, *lines):
        (self.saved / 'walks.txt').write_text(rc.WALKS_HEADER + '\n' + ''.join(l + '\n' for l in lines), encoding='utf-8')

    def rows(self):
        rows, problems = rc.route_rows(self.saved, self.objects)
        return {r['id']: r for r in rows}, problems


class Walks(Base):
    def test_newest_walk_decides_and_bad_lines_are_named(self):
        self.walks('r002\tfailed\tv0.0.77-dev1\tfollowmap-r002-1\t2026-12-26 03:00 UTC',
                   'r002\tpassed\tv0.0.77-dev2\tfollowmap-r002-2\t2026-12-26 04:00 UTC',
                   'r003\tpassed\tv0.0.77-dev2\tfollowmap-r003-1\t2026-12-26 04:10 UTC',
                   'r003\tfailed\tv0.0.77-dev3\tfollowmap-r003-2\t2026-12-26 05:00 UTC',
                   'r004\twalked\tv0.0.77-dev2\trun\t2026-12-26 04:00 UTC',
                   'route4\tpassed\tv0.0.77-dev2\trun\t2026-12-26 04:00 UTC',
                   'r004 passed v0.0.77-dev2 run 2026-12-26',
                   'r099\tpassed\tv0.0.77-dev2\trun\t2026-12-26 04:00 UTC')
        rows, problems = self.rows()
        self.assertEqual({k: r['verified'] for k, r in rows.items()},
                         {'r001': False, 'r002': True, 'r003': False, 'r004': False})
        self.assertEqual(rows['r002']['in_game'], 'passed on v0.0.77-dev2 run followmap-r002-2 2026-12-26 04:00 UTC')
        self.assertEqual(rows['r003']['in_game'][:10], 'failed on ')    # passed once, failed since: not verified
        self.assertEqual(rows['r001']['in_game'], 'not walked')
        self.assertEqual(len(problems), 4)
        self.assertIn('walks.txt line 6: the result is passed, failed or intervened', problems[0])
        self.assertIn('is not a route id', problems[1])
        self.assertIn('1 fields, a walk record has 5', problems[2])
        self.assertIn('a walk of r099, which is not in the index', problems[3])

    def record(self, rid='r002', **extra):
        raw = (self.saved / ROUTES[rid][0]).read_bytes()
        r = {'id': rid, 'result': 'passed', 'build': 'v0.0.77-dev2', 'run': 'run-1', 'utc': '2026-12-26 12:00 UTC',
             'file': ROUTES[rid][0], 'bytes': len(raw), 'fnv1a': '%08x' % rc.awpoint.fnv1a(raw), 'point': None,
             'place': 'map seyda, Exterior, cell 0,0 (r), local 1 2 3, global 1 2 3, facing N', 'why': None}
        r.update(extra)
        return r

    def test_v2_records_carry_the_bytes_walked_and_v1_lines_stay(self):
        self.walks('r003\tpassed\tv0.0.77-dev1\tfollowmap-r003-1\t2026-12-26 03:00 UTC')
        self.assertEqual((self.saved / 'walks.txt').read_text(encoding='utf-8').split('\n')[0], rc.WALKS_HEADER)
        (self.saved / 'walks.txt').write_text(rc.WALKS_HEADER_V1 + '\nr003\tpassed\tv1\tr\t2026-12-26 03:00 UTC\n',
                                              encoding='utf-8')
        lines = rc.append_walks(self.saved, [self.record(), self.record('r004', result='failed', point=3,
                                                                        why='failed: blocked: point 1 2 3')])
        text = (self.saved / 'walks.txt').read_text(encoding='utf-8').split('\n')
        self.assertEqual(text, [rc.WALKS_HEADER, 'r003\tpassed\tv1\tr\t2026-12-26 03:00 UTC'] + lines + [''])
        self.assertEqual(len(lines[0].split('\t')), len(rc.WALK_FIELDS))
        rows, problems = self.rows()
        self.assertEqual(problems, [])
        self.assertEqual({k: r['verified'] for k, r in rows.items()},
                         {'r001': False, 'r002': True, 'r003': True, 'r004': False})
        self.assertEqual(rows['r004']['in_game'], 'failed at point 3 on v0.0.77-dev2 run run-1 2026-12-26 12:00 UTC; '
                                                  'at map seyda, Exterior, cell 0,0 (r), local 1 2 3, global 1 2 3, '
                                                  'facing N; failed: blocked: point 1 2 3')
        rc.append_walks(self.saved, [self.record('r002', result='intervened', why='its done line says '
                                                                                  'teleport-assisted')])
        rows, _ = self.rows()
        self.assertFalse(rows['r002']['verified'])
        self.assertTrue(rows['r002']['in_game'].startswith('intervened on v0.0.77-dev2 run run-1 2026-12-26 12:00 '
                                                           'UTC: its done line says teleport-assisted; at map'))

    def test_a_walk_with_debug_help_verifies_the_path_and_says_so(self):
        """ROUTE-WALK-DEBUG-ASSIST-77: a walk run with the declared debug help names it in its why (the v2 record as it
        is): passed, the route is VERIFIED as a path and its in-game words, the finishing record's status line and the
        Map's mark say with debug help; failed or intervened, the help is said beside the reason, never cut."""
        words = 'god mode, every attribute and skill 100, fightallhostiles on, smite on'
        item = rc.HELP_ITEM % words
        self.assertEqual(item, 'walked with debug help: %s: it verifies the path, never the play' % words)
        rc.append_walks(self.saved, [self.record(why=rc.with_help('', words))])
        line = (self.saved / 'walks.txt').read_text(encoding='utf-8').split('\n')[1]
        self.assertEqual(line.split('\t')[-1], item)
        self.assertEqual(rc.parse_walk(line)[1], None)
        rows, problems = self.rows()
        self.assertEqual(problems, [])
        self.assertTrue(rows['r002']['verified'])                         # the path verified
        self.assertEqual(rows['r002']['in_game'], 'passed with debug help (%s) on v0.0.77-dev2 run run-1 2026-12-26 '
                                                  '12:00 UTC: the path verified, never the play' % words)
        self.assertEqual({k: rows['r002']['walk_mark'][k] for k in ('result', 'help', 'why')},
                         {'result': 'passed', 'help': words, 'why': None})
        self.assertIn('Status: VERIFIED: walked in the game to its end (passed with debug help (%s)' % words,
                      rc.status_line('r002', {r['id']: r for r in rows.values()}, {}))
        text = rc.checks_text(list(rows.values()), problems, '2026-12-26 12:30 UTC')
        self.assertIn('\nr002\tround_the_house.awpoint\tVERIFIED\tpassed with debug help (', text)
        self.assertIn('# with debug help = walked with the debug help', text)
        # a failed walk with it: the reason first, the help after it and never cut, the record within its limit
        why = rc.with_help('failed: blocked: point 1 2 3 ' + 'x' * 500, words)
        self.assertLessEqual(len(why), rc.WALK_TEXT_MAX)
        self.assertTrue(why.startswith('failed: blocked: point 1 2 3 x') and why.endswith('; ' + item), why)
        mark = rc.walk_mark(self.record(result='failed', point=2, why=why), None, 3)
        self.assertEqual(mark['help'], words)
        self.assertTrue(mark['why'].startswith('failed: blocked: point 1 2 3') and 'debug help' not in mark['why'])
        rc.append_walks(self.saved, [self.record(result='intervened', why=rc.with_help('a teleport inside the walk',
                                                                                         words))])
        rows, _ = self.rows()
        self.assertFalse(rows['r002']['verified'])
        self.assertEqual(rc.walk_help(rows['r002']['walk']), (words, 'a teleport inside the walk'))
        # no help: as before
        self.assertEqual(rc.with_help('a teleport inside the walk', ''), 'a teleport inside the walk')
        self.assertEqual(rc.walk_help(self.record()), (None, None))
        self.assertEqual(rc.walk_help(self.record(why='-')), (None, None))

    def test_a_record_that_would_not_read_back_is_refused_before_writing(self):
        for bad in (dict(result='failed'), dict(point=2), dict(result='intervened'), dict(fnv1a='xyz'),
                    dict(file='Bad Name.awpoint'), dict(build=''), dict(place='x' * 401), dict(result='walked')):
            with self.assertRaises(ValueError, msg=bad):
                rc.append_walks(self.saved, [self.record(), self.record(**bad)])
            self.assertFalse((self.saved / 'walks.txt').exists(), bad)
        walk, why = rc.parse_walk('r002\tintervened\tb\tr\tu')
        self.assertEqual((walk, why), (None, 'an intervened walk is a v2 record (it names why)'))

    def test_what_the_map_marks(self):
        """walk_mark: what /map-paths/list.json carries for the Map (a red X where a failed walk stopped, a green check
        where a passed one ended): the point, the route's waypoints as the walk's words count them, the place's global
        X Y Z; none for a route not walked; a v1 line has no place and no bytes to compare."""
        stop = ('map vf0930, Exterior, cell 0,-6 (Ascadian Isles Region), local 1524 1822 3, global 2001 -45959 13, '
                'facing W 255 P:0')
        why = ('failed: blocked: point -2275 -56401 850 (waypoint 3 of 4) no way to point -2275 -56401 850 (waypoint 3 '
               'of 4) within the local route\'s lattices')
        rc.append_walks(self.saved, [self.record(), self.record('r004', result='failed', point=3, place=stop, why=why)])
        rows, _ = self.rows()
        self.assertEqual(rows['r004']['walk_mark'], {
            'result': 'failed', 'point': 3, 'of': 4, 'target': [-2275, -56401, 850],      # where it was heading
            'global': [2001, -45959, 13], 'place': stop, 'why': why, 'help': None,
            'build': 'v0.0.77-dev2', 'run': 'run-1', 'utc': '2026-12-26 12:00 UTC', 'changed': False})
        self.assertEqual({k: rows['r002']['walk_mark'][k] for k in ('result', 'point', 'of', 'global', 'why')},
                         {'result': 'passed', 'point': None, 'of': 3, 'global': [1, 2, 3], 'why': None})
        self.assertEqual((rows['r001']['walk_mark'], rows['r003']['walk_mark']), (None, None))    # not walked
        self.walks('r003\tfailed\tv0.0.77-dev1\tfollowmap-r003-1\t2026-12-26 03:00 UTC')
        rows, _ = self.rows()
        self.assertEqual(rows['r003']['walk_mark'], {
            'result': 'failed', 'point': None, 'of': 3, 'target': None, 'global': None, 'place': None, 'why': None,
            'help': None, 'build': 'v0.0.77-dev1', 'run': 'followmap-r003-1', 'utc': '2026-12-26 03:00 UTC', 'changed': False})
        room = dict(self.record(), place='map r1, Interior, cell "a room", local 1 2 3, facing N')
        self.assertIsNone(rc.walk_mark(room, None, 2)['global'])              # no global X Y Z in a room
        later = dict(self.record('r004'), result='failed', point=5, why='point 1 2 3 (waypoint 4 of 9); (waypoint 5 of 8)')
        self.assertEqual(rc.walk_mark(later, None, 4)['of'], 8)               # the words for its own point
        self.assertEqual(rc.walk_mark(dict(later, why='(waypoint 4 of 9)'), None, 7)['of'], 7)   # else the route's
        # the target is the point of its own waypoint only, and only for a failed walk
        self.assertIsNone(rc.walk_mark(later, None, 4)['target'])                  # point 4 named, it failed at 5
        self.assertEqual(rc.walk_mark(dict(later, point=4), None, 4)['target'], [1, 2, 3])
        self.assertIsNone(rc.walk_mark(dict(later, point=4, result='passed'), None, 4)['target'])
        self.assertTrue(rc.walk_mark(self.record(), (1, '00000000'), 3)['changed'])

    def test_a_generated_walk_is_never_credited_to_a_route_of_the_map(self):
        self.walks('r900001\tpassed\tdev3\tqueue-1\t2026-12-26 18:00 UTC',
                   'r001\tpassed\tdev3\tqueue-1\t2026-12-26 18:01 UTC')
        walks, problems = rc.read_walks(self.saved)
        self.assertEqual(sorted(walks), ['r001'])
        self.assertIn('r900001 is a generated walk\'s id', '\n'.join(problems))
        self.assertFalse(rc.creditable(self.saved, 'r900001'))
        self.assertTrue(rc.creditable(self.saved, 'r001'))
        (self.saved / 'queue.txt').write_text('# id\n', encoding='utf-8')     # a generated folder: its own ids count
        walks, problems = rc.read_walks(self.saved)
        self.assertEqual((sorted(walks), problems), (['r001', 'r900001'], []))

    def test_no_walks_no_route_verified(self):
        rows, problems = self.rows()
        self.assertEqual((problems, [r['verified'] for r in rows.values()]), ([], [False] * 4))


class MapCheck(Base):
    def test_what_each_route_shows(self):
        rows, _ = self.rows()
        self.assertEqual((rows['r001']['map_check'], rows['r001']['look']),
                         ('1 to look at', ['leg 1 ex_t_house_01 (ref 101)']))
        self.assertEqual((rows['r002']['map_check'], rows['r002']['look'], rows['r002']['replaced_by']),
                         ('no crossing to look at', [], None))
        self.assertEqual(rows['r001']['replaced_by'], 'r002')
        # the bridge: walked on, a point on it at the water's height is a height to put right, said apart
        self.assertEqual((rows['r003']['map_check'], rows['r003']['look'], rows['r003']['walkable']),
                         ('no crossing to look at; heights under a deck on legs 1-2', [], 1))
        # the gate: listed, its opening not checked; the end found by its FIND line; the climb at its end steep
        self.assertEqual(rows['r004']['look'], ['leg 1 ex_t_wall_gate_01 (ref 109) (gate: opening not checked)'])
        self.assertEqual(rows['r004']['ends'], 'FIND door ref 103')
        self.assertEqual(rows['r001']['ends'], 'no door (no FIND line)')
        self.assertEqual(rows['r004']['steep'], [(2, 63, True, False)])
        self.assertEqual(rc.steep_text(rows['r004']['steep']), '2:63*')

    def test_without_a_map_and_a_missing_file(self):
        (self.saved / 'over_the_bridge.awpoint').rename(self.saved / 'elsewhere.txt')
        rows, _ = rc.route_rows(self.saved, None)
        rows = {r['id']: r for r in rows}
        self.assertEqual(rows['r001']['map_check'], 'not checked: no map with its placed objects')
        self.assertEqual(rows['r003']['map_check'], 'the file is missing')

    def test_a_retired_route_is_listed_and_not_checked(self):
        """MAP-PATH-PICK-AND-RETIRE-77: a route whose file was moved into retired/ (its index's '# retired' line)
        keeps its row in the list, says so with its reason, and has nothing to look at; its walks read the moved
        file; the map check kept from the list before is not put back on it."""
        import waypoint_index
        (self.saved / 'retired').mkdir()
        rc.write(self.saved, self.objects, '2026-12-28 05:00 UTC')
        (self.saved / 'over_the_bridge.awpoint').rename(self.saved / 'retired' / 'over_the_bridge.awpoint')
        waypoint_index.note(self.saved, waypoint_index.RETIRED_MARK, 'r003', 'over_the_bridge.awpoint',
                            'retired/over_the_bridge.awpoint', '2026-12-28 05:10:02 UTC', 'the maintainer', 'the wrong bank')
        rows, problems = self.rows()
        self.assertEqual(problems, [])
        r = rows['r003']
        self.assertEqual((r['map_check'], r['look'], r['walk_mark'], r['retired']['moved']),
                         ('retired (retired/over_the_bridge.awpoint): the wrong bank', [], None, 'retired/over_the_bridge.awpoint'))
        self.assertIsNone(rows['r001']['retired'])
        rc.write(self.saved, None, '2026-12-28 05:11 UTC', keep_map=True)
        line = next(l for l in (self.saved / rc.CHECKS).read_text(encoding='utf-8').splitlines() if l.startswith('r003\t'))
        self.assertIn('\tretired (retired/over_the_bridge.awpoint): the wrong bank\t', line)

    def test_a_stray_end_is_listed_first(self):
        """A first point far off the rest (map_paths.stray_ends) is to look at, with or without a map."""
        f = self.saved / 'stray.awpoint'
        f.write_text(awpoint('stray', [(60100, 100, 0), (100, 100, 0), (300, 100, 0), (500, 100, 0)], None), encoding='utf-8')
        alone = rc.check_route(f, None)
        self.assertEqual(alone['look'], ['point 1 stray end (60000 units from point 2)'])
        self.assertEqual(alone['map_check'], 'not checked: no map with its placed objects; 1 stray end point(s)')
        mapped = rc.check_route(f, mp.object_rows(OBJECTS))
        self.assertEqual(mapped['look'][0], 'point 1 stray end (60000 units from point 2)')
        self.assertTrue(mapped['map_check'].startswith('%d to look at' % len(mapped['look'])))
        f.write_text(awpoint('stray', [(100, 100, 0), (300, 100, 0), (500, 100, 0)], None), encoding='utf-8')
        self.assertEqual(rc.check_route(f, None)['look'], [])

    def test_steep_legs(self):
        self.assertEqual(rc.steep_legs([(0, 0, 0), (10, 0, 30)]), [])          # within a step: climbed
        self.assertEqual(rc.steep_legs([(0, 0, 0), (100, 0, 50)]), [])         # 27 degrees
        self.assertEqual(rc.steep_legs([(0, 0, 0), (100, 0, 70), (200, 0, 200)]), [(1, 35, False, False),
                                                                                  (2, 52, True, False)])
        self.assertEqual(rc.legs_text([3, 1, 2, 7, 9, 10]), '1-3 7 9-10')


class Lava(Base):
    """A leg into a lava pool's visible part is to look at ("lava: it hurts"); one over its buried part is not; a leg
    over the land's lava rock is said in the map check as information, never to look at."""
    POOL = ['lava', 'in_t_lava_01', 9000, 1000, 150, square(9000, 1000, 256), 120, 150, None, None, None, None,
            {'dps': 20.0, 'visible': [[8744, 744, 9256, 1000]]}]

    def route(self, name, points):
        f = self.saved / name
        f.write_text(awpoint(name, points, None), encoding='utf-8')
        return f

    def test_a_pool_and_the_rock(self):
        objects = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': OBJECTS['objects'] + [self.POOL]})
        squares = [1] * 512
        for i in (0, 1, 2):
            squares[256 + 1 * 16 + i] = 3                      # cell 1,0: x 8192 to 9728, y 512 to 1024
        ground = mp.LavaGround([[0, 0], [1, 0]], squares, [{'n': 1, 'id': 'T_grass', 'lava': False},
                                                           {'n': 3, 'id': 'T_lava03', 'lava': True}])
        across = rc.check_route(self.route('across.awpoint', [(8600, 900, 80), (9400, 900, 80)]), objects, ground=ground)
        self.assertEqual(across['look'], ['leg 1 in_t_lava_01 (ref 120) (lava: it hurts)'])
        self.assertEqual(across['map_check'], '1 to look at; on lava rock ground (a land texture; it does not hurt): '
                                              'leg 1-2 (T_lava03)')
        self.assertEqual(across['lava_ground'], [1])
        buried = rc.check_route(self.route('buried.awpoint', [(8600, 1200, 230), (9400, 1200, 230)]), objects, ground=ground)
        self.assertEqual((buried['look'], buried['map_check'], buried['lava_ground']),
                         ([], 'no crossing to look at', []))
        beside = rc.check_route(self.route('beside.awpoint', [(8600, 400, 0), (9400, 400, 0)]), objects, ground=ground)
        self.assertEqual((beside['look'], beside['map_check']), ([], 'no crossing to look at'))
        self.assertEqual(rc.check_route(self.route('across2.awpoint', [(8600, 900, 80), (9400, 900, 80)]), objects)
                         ['map_check'], '1 to look at')                   # no ground read: nothing said of it
        self.assertEqual(rc.check_route(self.saved / 'none.awpoint', objects, ground=ground)['lava_ground'], [])

    def test_the_command_reads_the_rock(self):
        gm = self.dir / 'game-map'
        (gm / 'maps' / 'm1').mkdir(parents=True)
        (gm / 'maps' / 'm1' / 'objects.json').write_text(json.dumps(OBJECTS), encoding='utf-8')
        squares = [1] * 256
        squares[1 * 16 + 1] = 3                                  # x 512 to 1024, y 512 to 1024: under the house
        (gm / 'maps' / 'm1' / 'squares.u16').write_bytes(b''.join(v.to_bytes(2, 'little') for v in squares))
        (gm / 'index.json').write_text(json.dumps({
            'root': 'maps/m1', 'cells': [[0, 0]], 'layers': {'objects': 'objects.json', 'squares': 'squares.u16'},
            'textures': [{'n': 1, 'id': 'T_grass', 'lava': False}, {'n': 3, 'id': 'T_lava03', 'lava': True}]}),
            encoding='utf-8')
        self.assertEqual(rc.main([str(self.saved), '--map', str(gm)]), 0)
        self.assertIn('\t1 to look at; on lava rock ground (a land texture; it does not hurt): leg 1-2 (T_lava03)\t',
                      (self.saved / 'checks.txt').read_text(encoding='utf-8'))
        self.assertIsNone(rc.map_lava_ground(self.dir / 'nothing'))
        old = self.dir / 'old-map'                               # a map made before its textures said lava
        (old / 'maps' / 'm1').mkdir(parents=True)
        (old / 'index.json').write_text(json.dumps({'root': 'maps/m1', 'cells': [[0, 0]], 'textures': [
            {'n': 3, 'id': 'T_lava03'}], 'layers': {'squares': 'squares.u16'}}), encoding='utf-8')
        self.assertIsNone(rc.map_lava_ground(old))


class Switches(Base):
    """ROUTE-SWITCH-PRESS-77: a gate of the switch table (tools/route_switches.py) a leg passes with no USE of its
    switch is listed to look at, with or without a map; the end's way to a FIND door behind a gate too."""
    TABLE = {'schema': 'route-switches 1', 'doors': [{'ref': 103, 'id': 't_door_01', 'at': [7000, 1700, 210]}],
             'gates': [{'ref': 109, 'id': 'ex_t_wall_gate_01', 'verb': 'moves', 'at': [7000, 1000, 0],
                        'switches': [{'ref': 201, 'id': 't_switch_a', 'at': [7000, 800, 0]},
                                     {'ref': 202, 'id': 't_switch_a', 'at': [7000, 1200, 0]}]},
                       {'ref': 110, 'id': 't_door_gate', 'verb': 'turns', 'at': [7000, 1600, 210],
                        'switches': [{'ref': 203, 'id': 't_crank', 'at': [7050, 1560, 200]}]}]}

    def test_a_gate_passed_without_its_switch(self):
        rows, _ = rc.route_rows(self.saved, self.objects, self.TABLE)
        rows = {r['id']: r for r in rows}
        self.assertEqual(rows['r004']['look'], [
            'leg 1 ex_t_wall_gate_01 (ref 109) (gate: opening not checked)',
            'leg 1 ex_t_wall_gate_01 (ref 109) (its switch not used: USE ref 201 before point 2)',
            'the end (FIND door ref 103) t_door_gate (ref 110) (its switch not used: USE ref 203 before point 4)'])
        self.assertEqual(rows['r004']['map_check'], '3 to look at')
        self.assertEqual(rows['r001']['look'], ['leg 1 ex_t_house_01 (ref 101)'])     # nowhere near a gate
        rows, _ = rc.route_rows(self.saved, None, self.TABLE)
        self.assertEqual({r['id']: r for r in rows}['r004']['map_check'],
                         'not checked: no map with its placed objects; 2 gate(s) passed without their switch')

    def test_its_switch_used(self):
        text = awpoint('Through the gate', [], None).replace('FOLLOWGROUND on\n', 'FOLLOWGROUND on\n7000 600 0\n'
                                                              'USE ref 201\n7000 1400 0\n7000 1500 200\n'
                                                              'USE activator t_crank\n7000 1520 210\nFIND door ref 103\n')
        (self.saved / 'through_the_gate.awpoint').write_text(text, encoding='utf-8')
        rows, _ = rc.route_rows(self.saved, self.objects, self.TABLE)
        self.assertEqual({r['id']: r for r in rows}['r004']['look'],
                         ['leg 1 ex_t_wall_gate_01 (ref 109) (gate: opening not checked)'])
        # the same file indoors: the table is outdoors only
        (self.saved / 'through_the_gate.awpoint').write_text(text.replace('EXTERIOR', 'INTERIOR "a room"').replace(
            'USE ref 201\n', ''), encoding='utf-8')
        got = rc.check_route(self.saved / 'through_the_gate.awpoint', None, self.TABLE)
        self.assertEqual(got['look'], [])

    def test_the_repo_table_by_default(self):
        self.assertEqual(rc.switch_items(mp.parse_awpoint((ROOT / 'tests/macros/waypoints/examples/switch.awpoint')
                                                          .read_text(encoding='ascii')), rc.route_switches.load()), [])
        bare = 'AWPOINT 1\nEXTERIOR\n20769 38483 1183\n20792 42003 1684\n'
        self.assertEqual(rc.switch_items(mp.parse_awpoint(bare), rc.route_switches.load()), [
            'leg 1 ex_gg_portcullis_01 (ref 248226) (its switch not used: USE ref 296005 before point 2)',
            'leg 1 ex_gg_portcullis_02 (ref 248225) (its switch not used: USE ref 437731 before point 2)'])


class File(Base):
    def test_the_list_as_written(self):
        self.walks('r002\tpassed\tv0.0.77-dev2\tfollowmap-r002-2\t2026-12-26 04:00 UTC')
        rc.write(self.saved, self.objects, '2026-12-26 12:00 UTC')
        lines = (self.saved / 'checks.txt').read_text(encoding='utf-8').split('\n')
        self.assertEqual(lines[0], '# route checks v1: written by tools/route_checks.py at 2026-12-26 12:00 UTC, '
                                   'never by hand')
        head = [l for l in lines if l.startswith('# id\t')]
        self.assertEqual(head, ['# ' + '\t'.join(rc.COLUMNS)])
        rows = [l.split('\t') for l in lines if l.startswith('r0')]
        self.assertEqual([len(r) for r in rows], [len(rc.COLUMNS)] * 4)
        self.assertEqual(rows[0], ['r001', 'into_the_house.awpoint', 'NOT VERIFIED', 'not walked', '1 to look at', '0',
                                   'leg 1 ex_t_house_01 (ref 101)', '-', 'no door (no FIND line)', 'r002'])
        self.assertEqual(rows[1][2:4], ['VERIFIED', 'passed on v0.0.77-dev2 run followmap-r002-2 2026-12-26 04:00 UTC'])
        self.assertEqual(rows[3][7:9], ['2:63*', 'FIND door ref 103'])
        self.assertEqual(lines[-1], '')
        self.assertEqual([p.name for p in self.saved.iterdir() if p.name.endswith('.tmp')], [])

    def test_the_command(self):
        gm = self.dir / 'game-map'
        (gm / 'maps' / 'm1').mkdir(parents=True)
        (gm / 'maps' / 'm1' / 'objects.json').write_text(json.dumps(OBJECTS), encoding='utf-8')
        (gm / 'index.json').write_text(json.dumps({'root': 'maps/m1', 'layers': {'objects': 'objects.json'}}),
                                       encoding='utf-8')
        self.assertEqual(rc.main([str(self.saved), '--map', str(gm)]), 0)
        self.assertIn('\tleg 1 ex_t_house_01 (ref 101)\t', (self.saved / 'checks.txt').read_text(encoding='utf-8'))
        self.assertEqual(rc.main([str(self.saved), '--map', str(self.dir / 'nothing')]), 2)
        (self.saved / 'index.txt').write_text('not an index\n', encoding='ascii')
        self.assertEqual(rc.main([str(self.saved)]), 2)


if __name__ == '__main__':
    unittest.main()
