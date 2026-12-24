# SPDX-License-Identifier: GPL-3.0-only
"""The engine's table trace in Python (tools/chim/placed_clip.py, ROOM-SCENE-TRACES-HULL-NOT-TABLE-76) against the
engine's own (engine/aga/src/chim/chim_placed_clip.c ChimPlaced_TableLoad, ChimPlaced_AnglesMatrix and
ChimPlaced_TraceTable, compiled from the tree with tests/aga_placed_table.c): synthetic piece tables (chim.placed
piece_table, the builder's own) placed yawed and tilted, the tilt of the Hall of Centrifuge's ramp (pitch -84.27, yaw
-90, roll -90) among them, traced with the standing box and with a point. The same tables are loaded or refused, the same
traces go over the engine's scratch, start solid and end at the same point (the engine's contact margin added to the
Python crossing). No game data."""
import ctypes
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
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
SRC = ROOT / 'engine' / 'aga' / 'src'
F3 = ctypes.c_float * 3

try:
    import numpy as np
    import scipy.spatial  # noqa: F401  (chim.placed.piece_rows)
except ImportError:  # pragma: no cover - the gate image has both
    np = None

ANGLES = [(0.0, 0.0, 0.0), (0.0, 30.0, 0.0), (0.0, -45.0, 0.0), (0.0, -90.0, 0.0), (0.0, -360.0, 0.0),
          (-84.27, -90.0, -90.0), (10.0, 20.0, 30.0), (45.0, 0.0, 0.0), (0.0, 0.0, 60.0), (89.9, 10.0, 0.0),
          (-30.0, 135.0, 170.0)]
ORIGIN = (137.5, -64.25, 20.0)
STANDING = ((-7.32, -7.12, -16.625), (7.32, 7.12, 16.625))
POINT = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))


def shapes():
    """Convex pieces (point sets, local units) of a few synthetic meshes: test_chim_placed_clip's and a ramp's wedge"""
    from test_chim_placed_clip import shapes as base
    out = dict(base())
    out['wedge'] = [np.array([[-40, -8, 0], [40, -8, 0], [40, -8, 30], [-40, 8, 0], [40, 8, 0], [40, 8, 30]], float)]
    return out


def table_of(parts):
    from chim import placed as P
    return P.piece_table([(np.asarray(p, float),) for p in parts])


def engine(tmp):
    """tests/aga_placed_table.c with the engine's placed collision, as a shared library"""
    from test_chim_engine_native import WARN
    so = Path(tmp) / 'libplacedtable.so'
    cmd = ['cc', '-std=gnu89', '-O1', '-fPIC', '-shared', *WARN, '-I' + str(SRC), '-I' + str(SRC / 'chim'),
           str(ROOT / 'tests' / 'aga_placed_table.c'), str(SRC / 'mathlib.c'), str(SRC / 'chim' / 'chim_placed_clip.c'),
           str(SRC / 'chim' / 'chim_format.c'), '-lm', '-o', str(so)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    lib = ctypes.CDLL(str(so))
    lib.pt_add.argtypes = [ctypes.c_char_p, ctypes.c_long, ctypes.POINTER(ctypes.c_float),
                           ctypes.POINTER(ctypes.c_float)]
    lib.pt_trace.argtypes = [ctypes.c_int] + [ctypes.POINTER(ctypes.c_float)] * 5
    lib.pt_matrix.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_float)]
    return lib


def engine_fraction(hit, start, end):
    """A placed_clip trace result as the engine reports it: the contact margin pulled back off the crossing"""
    from chim.placed_clip import DIST_EPSILON
    if hit is None:
        return 1.0
    if hit['startsolid']:
        return 0.0 if hit['allsolid'] else hit['fraction']
    speed = abs(sum((end[i] - start[i]) * hit['normal'][i] for i in range(3)))
    return max(0.0, hit['fraction'] - DIST_EPSILON / speed) if speed > 0 else hit['fraction']


class PlacedTraceContractTests(unittest.TestCase):
    def test_the_limits_are_the_engines(self):
        from chim import placed_clip as C
        header = (SRC / 'chim' / 'chim_placed_clip.h').read_text(encoding='utf-8')
        for name, value in (('CHIM_PLACED_PIECE_PLANES', C.PIECE_PLANES), ('CHIM_PLACED_SCRATCH_PLANES',
                                                                            C.SCRATCH_PLANES),
                            ('CHIM_PLACED_SCRATCH_PIECES', C.SCRATCH_PIECES)):
            self.assertEqual(int(re.search(r'#define %s\s+(\d+)' % name, header).group(1)), value, name)
        body = (SRC / 'chim' / 'chim_placed_clip.c').read_text(encoding='utf-8')
        self.assertEqual(float(re.search(r'#define PLACED_DIST_EPSILON\s+\(([\d.]+)f\)', body).group(1)),
                         C.DIST_EPSILON)

    def test_a_room_placement_tries_its_table_first(self):
        """chim_chunks.c ChimChunks_ClipPlace: with a matrix (every room placement, chim_room.c) the piece table, the
        turned stored hull only without a usable table or over the scratch: RoomTableScene's order"""
        chunks = (SRC / 'chim' / 'chim_chunks.c').read_text(encoding='utf-8')
        clip = chunks[chunks.index('void ChimChunks_ClipPlace ('):]
        clip = clip[:clip.index('\n}\n')]
        self.assertLess(clip.index('if (cm->pieces)'), clip.index('ChimPlaced_TraceTable'))
        self.assertLess(clip.index('ChimPlaced_TraceTable'), clip.index('ClipModelTurned'))
        room = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        self.assertIn('ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, best);', room)


@unittest.skipIf(np is None, 'numpy and scipy are required')
@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class PlacedTraceNativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='amiwind-placedtable-')
        self.lib = engine(self.tmp.name)

    def tearDown(self):
        self.lib.pt_clear()
        self.tmp.cleanup()

    def add(self, table, angles, origin=ORIGIN):
        return self.lib.pt_add(table, len(table), F3(*angles), F3(*origin))

    def run_engine(self, k, start, end, box):
        out = (ctypes.c_float * 6)()
        used = self.lib.pt_trace(k, F3(*start), F3(*end), F3(*box[0]), F3(*box[1]), out)
        return used, list(out)

    def test_the_matrix_is_the_engines(self):
        from chim.placed_clip import angles_matrix
        table = table_of(shapes()['slab'])
        for angles in ANGLES:
            k = self.add(table, angles)
            out = (ctypes.c_float * 9)()
            self.lib.pt_matrix(k, out)
            m = angles_matrix(angles)
            for i in range(3):
                for j in range(3):
                    self.assertAlmostEqual(m[i][j], out[3 * i + j], delta=2e-6, msg=angles)

    def test_every_trace_ends_where_the_engines_does(self):
        from chim.placed_clip import PlacedTable, table_pieces, FULL
        rng = random.Random(7676)
        counts = dict(traces=0, hits=0, solid=0)
        tied = 0
        for name, parts in shapes().items():
            table = table_of(parts)
            pieces = table_pieces(table)
            self.assertIsNotNone(pieces, name)
            for angles in ANGLES:
                k = self.add(table, angles)
                self.assertGreaterEqual(k, 0, (name, angles))
                for box in (STANDING, POINT):
                    shape = PlacedTable(pieces, angles, ORIGIN, *box)
                    lo, hi = shape.lo, shape.hi
                    for t in range(120):
                        a = [rng.uniform(lo[i] - 20, hi[i] + 20) for i in range(3)]
                        b = ([a[0], a[1], a[2] - rng.uniform(20, 120)] if t % 3 == 0 else
                             [a[0] + rng.uniform(-40, 40), a[1] + rng.uniform(-40, 40), a[2] + rng.uniform(-8, 8)]
                             if t % 3 == 1 else [rng.uniform(lo[i] - 20, hi[i] + 20) for i in range(3)])
                        used, out = self.run_engine(k, a, b, box)
                        mine = shape.trace(a, b)
                        where = (name, angles, box is STANDING, a, b)
                        self.assertTrue(used, where)
                        self.assertIsNot(mine, FULL, where)
                        counts['traces'] += 1
                        self.assertEqual((bool(out[4]), bool(out[5])),
                                         (bool(mine and mine['startsolid']), bool(mine and mine['allsolid'])), where)
                        if mine and mine['startsolid']:
                            counts['solid'] += 1
                            continue
                        length = math.dist(a, b)
                        self.assertLess(abs(out[0] - engine_fraction(mine, a, b)) * length, 0.005, where)
                        if mine is not None and mine['fraction'] < 1:
                            counts['hits'] += 1
                            if sum(out[1 + i] * mine['normal'][i] for i in range(3)) < 0.999:
                                tied += 1      # a hit on an edge may name either face
        self.assertGreater(counts['hits'], 1500, counts)
        self.assertGreater(counts['solid'], 200, counts)
        self.assertLess(tied, 0.02 * counts['hits'], (tied, counts))

    def test_a_trace_over_the_scratch_falls_back_as_the_engines_does(self):
        from chim.placed_clip import PlacedTable, table_pieces, FULL, SCRATCH_PIECES
        cubes = [np.array([[x, y, z] for x in (i * 10.0, i * 10.0 + 6) for y in (0.0, 6.0) for z in (0.0, 6.0)])
                 for i in range(SCRATCH_PIECES + 6)]
        table = table_of(cubes)
        pieces = table_pieces(table)
        k = self.add(table, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        shape = PlacedTable(pieces, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), *STANDING)
        for a, b, over in (((-30.0, 3.0, 3.0), (760.0, 3.0, 3.0), True), ((-30.0, 3.0, 3.0), (25.0, 3.0, 3.0), False)):
            used, out = self.run_engine(k, a, b, STANDING)
            mine = shape.trace(a, b)
            self.assertEqual(not used, over, (a, b))
            self.assertEqual(mine is FULL, over, (a, b))
            if not over:
                self.assertLess(abs(out[0] - engine_fraction(mine, a, b)) * math.dist(a, b), 0.005)

    def test_the_tables_the_engine_refuses(self):
        from chim import placed as P
        from chim.placed_clip import table_pieces, PIECE_PLANES
        rng = np.random.default_rng(76)
        u = rng.normal(size=(160, 3))
        ball = u / np.linalg.norm(u, axis=1)[:, None] * 20
        big = table_of([ball])
        self.assertGreater(len(P.read_piece_table(big)[0][0]), PIECE_PLANES)
        good = table_of(shapes()['post'])
        empty = P.piece_table([])
        for what, table, usable in (('a piece over the plane limit', big, False), ('the post', good, True),
                                    ('no pieces', empty, True), ('not a table', b'PCS0' + good[4:], False),
                                    ('cut short', good[:-8], False)):
            k = self.add(table, (0.0, 45.0, 0.0))
            self.assertEqual(k >= 0, usable, what)
            self.assertEqual(table_pieces(table) is not None, usable, what)
        # an empty table is used: the placement collides with nothing (its stored hull is not traced)
        from chim.placed_clip import PlacedTable
        self.assertIsNone(PlacedTable(table_pieces(empty), (0.0, 45.0, 0.0), ORIGIN, *STANDING).trace(
            (0.0, 0.0, 50.0), (0.0, 0.0, -50.0)))

    def test_the_box_stays_world_aligned_on_a_tilted_ramp(self):
        """The ramp's tilt: the standing box stands where the world-aligned box meets the turned wedge (the engine),
        not where a box turned with it would (the stored hull's way, chim.room_scene.RoomScene)"""
        from chim.placed_clip import PlacedTable, table_pieces, angles_matrix
        parts = shapes()['wedge']
        angles = (-84.27, -90.0, -90.0)
        table = table_of(parts)
        k = self.add(table, angles)
        shape = PlacedTable(table_pieces(table), angles, ORIGIN, *STANDING)
        # the box turned with the model: the model-frame pieces expanded by the box in the model's frame, the
        # trace turned into it (ClipModelTurned's way, with exact bevels)
        m = angles_matrix(angles)
        turned = PlacedTable(table_pieces(table), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), *STANDING)
        moved = 0
        for x in range(-10, 11, 5):
            for y in range(-10, 11, 5):
                a = (ORIGIN[0] + x, ORIGIN[1] + y, ORIGIN[2] + 120.0)
                b = (a[0], a[1], ORIGIN[2] - 120.0)
                used, out = self.run_engine(k, a, b, STANDING)
                mine = shape.trace(a, b)
                self.assertLess(abs(out[0] - engine_fraction(mine, a, b)) * 240, 0.005, (x, y))
                local = [tuple(sum(m[j][i] * (p[j] - ORIGIN[j]) for j in range(3)) for i in range(3)) for p in (a, b)]
                other = turned.trace(*local)
                if mine is not None and other is not None and abs(mine['fraction'] - other['fraction']) * 240 > 1:
                    moved += 1
        self.assertGreater(moved, 0)


if __name__ == '__main__':
    unittest.main()
