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
        self.assertIn('walks.txt line 6: the result is passed or failed', problems[0])
        self.assertIn('is not a route id', problems[1])
        self.assertIn('1 fields, a walk record has 5', problems[2])
        self.assertIn('a walk of r099, which is not in the index', problems[3])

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

    def test_steep_legs(self):
        self.assertEqual(rc.steep_legs([(0, 0, 0), (10, 0, 30)]), [])          # within a step: climbed
        self.assertEqual(rc.steep_legs([(0, 0, 0), (100, 0, 50)]), [])         # 27 degrees
        self.assertEqual(rc.steep_legs([(0, 0, 0), (100, 0, 70), (200, 0, 200)]), [(1, 35, False, False),
                                                                                  (2, 52, True, False)])
        self.assertEqual(rc.legs_text([3, 1, 2, 7, 9, 10]), '1-3 7 9-10')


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
