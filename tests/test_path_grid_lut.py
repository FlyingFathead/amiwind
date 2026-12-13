# SPDX-License-Identifier: GPL-3.0-only
"""The path grid table (tools/path_grid_lut.py, AWPG1, id1/path-grids.lut; DBG-PATHFIND-73) on a synthetic master:
every exterior cell's grid as stored (points from the cell's corner, the links one way each), a room's grid only for
a room the image holds and in the room map's units with its recentring, a point far outside any place left out with
its links and named, a link to a point that does not exist dropped and counted, a later record replacing an earlier
one, the rows in the order the engine's search needs; the C reader (engine/aga/src/aw_pathfind_rules.c) agreeing with
the builder on every row, point and link; and the builder writing it into the image."""
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import path_grid_lut as P  # noqa: E402
from world_doors import local_point  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


def rec(tag, subs, flags=0):
    body = b''.join(subs)
    return tag.encode() + struct.pack('<III', len(body), 0, flags) + body


def z(text):
    return text.encode('latin-1') + b'\0'


def cell(name, x, y, interior):
    return rec('CELL', [sub('NAME', z(name)), sub('DATA', struct.pack('<Iii', 1 if interior else 0, x, y))])


def pgrd(name, x, y, points, links):
    """points [(x, y, z)], links {i: [j..]}"""
    pg = b''.join(struct.pack('<iiiBBH', *p, 0, len(links.get(i, ())), 0) for i, p in enumerate(points))
    pc = b''.join(struct.pack('<I', j) for i in range(len(points)) for j in links.get(i, ()))
    return rec('PGRD', [sub('DATA', struct.pack('<iiHH', x, y, 256, len(points))), sub('NAME', z(name)),
                        sub('PGRP', pg), sub('PGRC', pc)])


FAR = -2147483648
ROOM_POINTS = [(100, 200, 40), (500, 200, 40), (500, -300, 40), (FAR, FAR, FAR)]


def master():
    """A held room ("Test Room": four points, the last far outside any place, linked from point 1), a room the image
    does not hold, two exterior cells (one with a link to a point it does not have), a grid without points, and an
    exterior grid written twice (the later one counts)."""
    return b''.join([
        rec('TES3', [sub('HEDR', b'\0' * 300)]),
        cell('Test Room', 0, 0, True),
        cell('Other Room', 0, 0, True),
        cell('', -3, -2, False),
        cell('', 0, 0, False),
        pgrd('Test Room', 0, 0, ROOM_POINTS, {0: [1], 1: [0, 2, 3], 2: [1], 3: [0]}),
        pgrd('Other Room', 0, 0, [(0, 0, 0), (10, 0, 0)], {0: [1], 1: [0]}),
        pgrd('', -3, -2, [(10, 20, 30), (8000, 100, 0)], {0: [1], 1: [0, 9]}),
        pgrd('', 0, 0, [(5, 5, 5)], {}),
        pgrd('', 0, 0, [(1, 1, 1), (2, 2, 2)], {0: [1]}),
        pgrd('', 4, 4, [], {}),
    ])


ROOMS = {'test room': 'testroom'}
OFFSETS = {'test room': [0, 0, 400]}


class Table(unittest.TestCase):
    def setUp(self):
        self.data, self.report = P.build(master(), ROOMS, OFFSETS)
        self.rows = P.read_table(self.data)

    def test_rows_in_the_engines_order(self):
        self.assertEqual([(r['map'], r['cx'], r['cy']) for r in self.rows],
                         [('', -3, -2), ('', 0, 0), ('testroom', 0, 0)])
        self.assertEqual(self.rows, sorted(self.rows, key=P.row_key))
        self.assertEqual(self.report['grids'], 3)
        self.assertEqual((self.report['exterior_grids'], self.report['room_grids']), (2, 1))

    def test_exterior_points_and_links_as_stored(self):
        ext = self.rows[0]
        self.assertEqual(ext['points'], [(10, 20, 30), (8000, 100, 0)])
        self.assertEqual(ext['links'], [[1], [0]])          # the link to point 9 that does not exist: dropped

    def test_a_later_record_replaces_the_earlier(self):
        self.assertEqual(self.rows[1]['points'], [(1, 1, 1), (2, 2, 2)])
        self.assertEqual(self.rows[1]['links'], [[1], []])

    def test_room_in_its_maps_units_with_its_recentring(self):
        room = self.rows[2]
        want = [tuple(int(round(v)) for v in local_point(p, 'room', OFFSETS['test room'])) for p in ROOM_POINTS[:3]]
        self.assertEqual(room['points'], want)
        self.assertEqual(want[0], (25, 50, -90))            # (x - 0, y - 0, z - 400) x 0.25
        # the far point is left out with every link to it; the rest keep their numbers
        self.assertEqual(room['links'], [[1], [0, 2], [1]])
        self.assertEqual(self.report['points_out_of_range'], ['Test Room: 1 of 4 points'])

    def test_counts(self):
        self.assertEqual(self.report['links_dropped'], 2)  # 9 (no such point) and 1 -> the far point
        self.assertEqual(self.report['room_grids_not_held'], 1)
        self.assertEqual(self.report['points'], 2 + 2 + 3)
        self.assertEqual(self.report['links'], 2 + 1 + 4)
        self.assertEqual(self.report['bytes'], len(self.data))
        self.assertEqual(len(self.data), P.HEADER + 3 * P.ROW + 7 * P.POINT + 7 * P.LINK)

    def test_room_map_names_the_engine_can_hold(self):
        for name in ('Test_Room', 'a_map_name_too_long'):
            data, report = P.build(master(), {'test room': name}, OFFSETS)
            self.assertEqual(report['room_grids'], 0, name)
            self.assertTrue(any(name in w for w in report['left_out']), name)

    def test_no_rooms_no_room_rows(self):
        data, report = P.build(master())
        self.assertEqual(report['room_grids'], 0)
        self.assertEqual(report['room_grids_not_held'], 2)

    def test_read_table_refuses_a_bad_size(self):
        with self.assertRaises(ValueError):
            P.read_table(self.data[:-1])
        with self.assertRaises(ValueError):
            P.read_table(b'XXXX' + self.data[4:])

    def test_image_step_writes_the_table_and_its_report(self):
        with tempfile.TemporaryDirectory(prefix='path-grids-') as tmp:
            id1 = Path(tmp) / 'id1'
            id1.mkdir()
            out = Path(tmp) / 'out'
            text = io.StringIO()
            with redirect_stdout(text):
                report = P.image_step(id1, ROOMS, master(), OFFSETS, out)
            self.assertEqual((id1 / P.NAME).read_bytes(), self.data)
            self.assertEqual(json.loads((out / 'path-grids-table.json').read_text(encoding='utf-8'))['sha256'],
                             report['sha256'])
            self.assertIn('Path grid table: path-grids.lut, 3 grids (2 exterior cells, 1 rooms)', text.getvalue())
            self.assertIn('0 bytes resident', text.getvalue())


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CReader(unittest.TestCase):
    def test_c_reader_agrees_with_the_builder(self):
        import test_aga_native_source as native
        data, report = P.build(master(), ROOMS, OFFSETS)
        rows = P.read_table(data)
        with tempfile.TemporaryDirectory(prefix='path-grids-native-') as tmp:
            table = Path(tmp) / P.NAME
            table.write_bytes(data)
            lines = []
            for r in rows:
                lines.append('row\t%s\t%d\t%d\t%d\t%d' % (r['map'] or '-', r['cx'], r['cy'], len(r['points']),
                                                         sum(len(l) for l in r['links'])))
                for p, l in zip(r['points'], r['links']):
                    lines.append('point\t%d\t%d\t%d\t%s' % (p[0], p[1], p[2], ','.join(map(str, l)) or '-'))
            lines += ['find\t-3\t-2\t0', 'find\t0\t0\t1', 'find\t5\t5\t-1', 'find\t-3\t-3\t-1',
                      'map\ttestroom\t2', 'map\totherroom\t-1']
            (Path(tmp) / 'expect.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
            native.NativeSourceTests().compile_run(
                'aga_pathfind_test.c', [SRC / 'aw_pathfind_rules.c'],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                arguments=[str(table), str(Path(tmp) / 'expect.tsv')])


class Builder(unittest.TestCase):
    def test_written_with_the_rooms_this_image_holds(self):
        text = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        rooms = text.index('    tp_places_rooms(id1, rooms, master_raw, out)\n')
        step = text.index('    path_grid_step(id1, rooms, master_raw, room_offsets(), out)\n')
        self.assertLess(rooms, step)
        self.assertIn('from path_grid_lut import image_step as path_grid_step', text)

    def test_listed_for_release(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/path_grid_lut.py', 'tests/test_path_grid_lut.py'):
            self.assertIn(name, files)


if __name__ == '__main__':
    unittest.main()
