# SPDX-License-Identifier: GPL-3.0-only
"""A ground coverage sample that lies on a face edge (chim.validate.terrain_coverage, SAMPLE_SIDES, sample_edge_band;
BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76).

The land fit (chim.land_fit, prepare_world_regions.terrain_triangles land_fit) lays a tile's triangles between any of
its original 32-unit samples. A line of direction (1, 3) in 32-unit steps passes through a check sample: the tile-local
sample (128 * 4.37 / 7, 128 * 2.61 / 7) = (79.909, 47.726) lies on the edge 64,0 - 96,96. The check used to count a
sample on an edge as held by no face, so a ground whose two triangles meet there failed as "covered 0 times". The
sample is now decided on both sides of the edge, and each side must be covered exactly once, at the precision the faces
are stored in (float32: a vertex the compiler puts on the edge is rounded off its line, sample_edge_band). The broken
cases below still fail: a face missing on either side, an overlap, an opening on either side, a hole bordering the
sample on either side, for the ground, the water and the lava alike; a gap or an overlap of twice the band and ten
times the band fails, one of half the band (storage rounding) passes. The build's frame check names every sample it
decided on both sides of an edge in its log.

Synthetic grounds only, no game data: the triangle layout of a land-fit tile (corners on the 32-unit grid) with made-up
heights, compiled by the converter's own chunk terrain (chim.terrain.terrain_unit) and placed as a terrain reference
(chim.format.translate_image), as the build does.
"""
import contextlib
import io
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):
    sys.path.insert(0, str(p))
import numpy as np  # noqa: E402

import chim.validate as V  # noqa: E402
from chim import format as F  # noqa: E402
from chim.ground import TriangleGround  # noqa: E402
from chim.terrain import TERRAIN_LIGHT, terrain_unit  # noqa: E402

STEP = 128
PLACE = (1280.0, -1792.0)            # the tile's low corner, frame-local
# the triangles of one land-fit tile (tile-local corners on the 32-unit grid); 64,0 - 96,96 is the (1, 3) edge
LAYOUT = [
    [(128, 64), (128, 128), (96, 96)],
    [(128, 128), (0, 128), (96, 96)],
    [(96, 96), (0, 128), (32, 64)],
    [(64, 0), (96, 96), (32, 64)],          # the left of the edge
    [(64, 0), (128, 0), (128, 64)],
    [(64, 0), (128, 64), (96, 96)],         # the right of the edge
    [(0, 128), (0, 0), (32, 64)],
    [(0, 0), (64, 0), (32, 64)],
]
SAMPLE = (PLACE[0] + 128 * 4.37 / 7, PLACE[1] + 128 * 2.61 / 7)      # FRACTIONS_X[4], FRACTIONS_Y[2]
EDGE_A, EDGE_C = (PLACE[0] + 64, PLACE[1]), (PLACE[0] + 96, PLACE[1] + 96)
RIGHT = (3 / math.sqrt(10), -1 / math.sqrt(10))       # the unit normal of the edge A -> C, to its right
AT = (SAMPLE[1] - EDGE_A[1]) / (EDGE_C[1] - EDGE_A[1])  # the sample's place along A -> C (0.497)


def dry(x, y):
    """Made-up heights: no two triangles of the layout in one plane."""
    return 40.0 + 0.25 * x + 0.1 * y + 0.002 * (x - 64) ** 2 + 0.003 * (y - 48) ** 2


def wet(x, y):
    return -6.0 - 0.02 * x - 0.01 * y - 0.0004 * (x - 64) ** 2 - 0.0003 * (y - 48) ** 2


def compiled(height=dry, pools=None):
    """(unit, rows): the tile laid as LAYOUT over HEIGHT, compiled tile-local by the converter's chunk terrain."""
    rows = [[v for x, y in tri for v in (float(x), float(y), float(height(x, y)))] + [1] for tri in LAYOUT]
    task = {'box': (0, 0, STEP, STEP), 'step': STEP, 'heights': None, 'materials': None,
            'triangles': [[0, 0, rows]], 'floor': -1024, 'ceiling': 2048, 'water': 0.0, 'light': TERRAIN_LIGHT,
            'collision_box': (0, 0, STEP, STEP)}
    if pools:
        task['liquids'] = pools
    return terrain_unit(task), rows


def fixture(height=dry, pools=None):
    """(chunk, box, source) of one tile laid as LAYOUT over HEIGHT, compiled and placed at PLACE as the build does."""
    unit, rows = compiled(height, pools)
    image = F.translate_image(F.brush_image(unit['lumps'])[0], (PLACE[0], PLACE[1], 0.0))
    placed = [([(r[k] + PLACE[0], r[k + 1] + PLACE[1], r[k + 2]) for k in (0, 3, 6)], 1) for r in rows]
    ground = TriangleGround(placed, STEP, PLACE, (1, 1))
    corners = [[height(0, 0), height(STEP, 0)], [height(0, STEP), height(STEP, STEP)]]
    source = {'terrain_step': STEP, 'terrain_low': list(PLACE), 'terrain_heights': corners,
              'terrain_size': [1, 1], 'terrain_triangles': ground.rows(), 'water_level': 0.0,
              'terrain_liquids': [dict(p, hull=[[x + PLACE[0], y + PLACE[1]] for x, y in p['hull']])
                                  for p in (pools or ())], 'lava_depth': 8.0}
    box = (PLACE[0], PLACE[1], PLACE[0] + STEP, PLACE[1] + STEP)
    return {'image': image, 'cx': 12, 'cy': 0}, box, source


def coverage(chunk, box, source, faces=None, decided=None):
    """The failures of terrain_coverage; faces(polys) -> polys changes the image's faces first (a broken case)."""
    fails = V.Failures()
    extra = () if decided is None else (decided,)
    if faces is None:
        V.terrain_coverage(chunk, box, source, fails, *extra)
    else:
        real = V.face_polygons
        with mock.patch.object(V, 'face_polygons', lambda lumps: faces(real(lumps))):
            V.terrain_coverage(chunk, box, source, fails, *extra)
    return list(fails)


def on_sample(polys, liquid=False):
    """The faces (index, polygon) of POLYS (ground, or upward liquid) whose edge holds SAMPLE."""
    return [(k, p) for k, p in enumerate(polys) if bool(p[2] & 1) == liquid and (not liquid or p[1][2] > 0)
            and V.inside_convex_xy(p[0], *SAMPLE) is None]


def side_of(poly):
    """+1 when the face lies on the side SAMPLE_NUDGE points to from SAMPLE, -1 on the other."""
    return 1 if V.inside_convex_xy(poly, SAMPLE[0], SAMPLE[1], toward=V.SAMPLE_NUDGE) else -1


def shrunk(face, factor=1e-3):
    """The face pulled towards its centroid: an opening of about a hundredth of a unit (twenty bands) at the sample."""
    pts = np.array(face[0], dtype=float)
    c = pts.mean(axis=0)
    return (c + (pts - c) * (1 - factor),) + tuple(face[1:])


class SampleOnASharedEdge(unittest.TestCase):
    def setUp(self):
        self.chunk, self.box, self.source = fixture()
        self.polys = V.face_polygons(F.read_brush_image(self.chunk['image']))

    def test_the_fixture_puts_a_sample_on_the_edge_two_faces_share(self):
        # the degenerate case itself: the (1, 3) edge through the check sample, in the compiled and placed image
        self.assertAlmostEqual(SAMPLE[0], PLACE[0] + V.FRACTIONS_X[4] * STEP, places=9)
        self.assertAlmostEqual(SAMPLE[1], PLACE[1] + V.FRACTIONS_Y[2] * STEP, places=9)
        edge = on_sample(self.polys)
        self.assertEqual(len(edge), 2, [p[0].tolist() for _, p in edge])
        self.assertEqual(sorted(side_of(p[0]) for _, p in edge), [-1, 1])
        # held by neither face when an edge counts as no face (the method before): the build's failure
        self.assertEqual(sum(1 for p in self.polys if not p[2] & 1 and V.inside_convex_xy(p[0], *SAMPLE)), 0)

    def test_two_faces_meeting_on_the_sample_cover_it_once(self):
        fails = V.Failures()
        self.assertEqual(V.terrain_coverage(self.chunk, self.box, self.source, fails), 1)
        self.assertEqual(list(fails), [])

    def test_the_sample_is_named_with_its_place(self):
        decided = []
        self.assertEqual(coverage(self.chunk, self.box, self.source, decided=decided), [])
        self.assertEqual(len(decided), 1)
        d = decided[0]
        self.assertEqual(d['chunk'], [12, 0])
        self.assertEqual(d['tile'], [0, 0])
        self.assertEqual(d['local'], [79.9086, 47.7257])
        self.assertLess(d['off'], 1e-6)
        self.assertFalse(d['band'])          # the exact line: the compiled corners are whole numbers
        line = V.edge_sample_text('frame of x (cell 1,2)', decided)
        self.assertIn('frame of x (cell 1,2): 1 terrain samples on a face edge', line)
        self.assertIn('chunk 12,0 tile 0,0 at 79.909 47.726', line)
        self.assertIsNone(V.edge_sample_text('frame', []))

    def test_a_face_missing_on_either_side_still_fails(self):
        for side in (1, -1):
            gone = {k for k, p in on_sample(self.polys) if side_of(p[0]) == side}
            self.assertEqual(len(gone), 1)
            found = coverage(self.chunk, self.box, self.source,
                             lambda polys: [p for k, p in enumerate(polys) if k not in gone])
            self.assertTrue(found, side)
            self.assertIn('covered 0 times', found[0])

    def test_an_overlap_still_fails(self):
        for side in (1, -1):
            twice = [k for k, p in on_sample(self.polys) if side_of(p[0]) == side][0]
            found = coverage(self.chunk, self.box, self.source, lambda polys: polys + [polys[twice]])
            self.assertTrue(found, side)
            self.assertIn('covered 2 times', found[0])

    def test_an_opening_beside_the_sample_still_fails_on_either_side(self):
        for side in (1, -1):
            pulled = {k for k, p in on_sample(self.polys) if side_of(p[0]) == side}
            found = coverage(self.chunk, self.box, self.source,
                             lambda polys: [shrunk(p) if k in pulled else p for k, p in enumerate(polys)])
            self.assertEqual(len(found), 1, side)
            self.assertIn('ground sample %.1f %.1f covered 0 times (on a face edge' % SAMPLE, found[0])


class TheBand(unittest.TestCase):
    def test_four_float32_steps_of_the_frames_largest_coordinate(self):
        region = {'terrain_step': 128, 'terrain_low': [-1920, -1920], 'terrain_size': [30, 30]}
        self.assertEqual(V.sample_edge_band(region), 4 * float(np.spacing(np.float32(1920))))
        self.assertAlmostEqual(V.sample_edge_band(region), 4.8828125e-4)
        town = {'terrain_step': 128, 'terrain_low': [-6912, -6912], 'terrain_size': [108, 108]}
        self.assertEqual(V.sample_edge_band(town), 4 * float(np.spacing(np.float32(6912))))
        heights = {'terrain_step': 128, 'terrain_low': [0, -3000], 'terrain_heights': [[0.0] * 5] * 3}
        self.assertEqual(V.sample_edge_band(heights), 4 * float(np.spacing(np.float32(3000))))
        for m in (1.0, 255.0, 256.0, 1000.5, 2047.9, 2048.0, 5000.0, 8191.0, 8192.0):
            self.assertEqual(V.float32_step(m), float(np.spacing(np.float32(m))), m)


class HandMadeFaces(unittest.TestCase):
    """The faces of a flat tile replaced by a partition of it: the two triangles beside the edge each cut round a point
    0.5 off the sample, so the sliver on the edge 2 units either side of the sample (no other sample in it) can be left
    out, moved across the edge or doubled."""

    Z = 50.0

    def setUp(self):
        self.chunk, self.box, self.source = fixture(height=lambda x, y: self.Z)
        self.flat = V.face_polygons(F.read_brush_image(self.chunk['image']))[0]
        self.band = V.sample_edge_band(self.source)

    def faces(self, drop_side=None, move_side=None, move=0.0, twice_side=None, split_off=None):
        """The layout's faces at Z. move: the sliver of MOVE_SIDE with its edge on the line A-C moved across it by
        MOVE units, positive into the sliver (a gap of MOVE at the sample), negative out of it (an overlap).
        split_off: the left triangle split instead at a vertex of the edge (a T-junction, as the compiler splits a
        face), that vertex SPLIT_OFF units off the line to the right (the float32 rounding of such a vertex)."""
        a, c = EDGE_A, EDGE_C
        out = []
        for tri in LAYOUT:
            pts = [(PLACE[0] + x, PLACE[1] + y) for x, y in tri]
            if not {(64, 0), (96, 96)} <= set(tri):
                out.append(pts)
                continue
            third = [p for p in pts if p not in (a, c)][0]
            s = 1 if (third[0] - a[0]) * RIGHT[0] + (third[1] - a[1]) * RIGHT[1] > 0 else -1    # +1: right
            if split_off is not None:
                if s == -1:
                    t = 0.85            # past the sample (AT)
                    v = (a[0] + t * (c[0] - a[0]) + split_off * RIGHT[0],
                         a[1] + t * (c[1] - a[1]) + split_off * RIGHT[1])
                    out += [[a, v, third], [v, c, third]]
                else:
                    out.append(pts)
                continue
            q = (SAMPLE[0] + 0.5 * s * RIGHT[0], SAMPLE[1] + 0.5 * s * RIGHT[1])
            p1, p2 = [(a[0] + t * (c[0] - a[0]), a[1] + t * (c[1] - a[1])) for t in (AT - 0.02, AT + 0.02)]
            out += [[a, p1, q], [p2, c, q], [c, third, q], [third, a, q]]     # the triangle less its sliver
            if drop_side == s:
                continue
            sliver = [p1, p2, q]
            if move_side == s:
                d = (move * s * RIGHT[0], move * s * RIGHT[1])
                sliver = [(p1[0] + d[0], p1[1] + d[1]), (p2[0] + d[0], p2[1] + d[1]), q]
            out.append(sliver)
            if twice_side == s:
                out.append(sliver)
        return [(np.array([(x, y, self.Z) for x, y in pts]),) + tuple(self.flat[1:]) for pts in out]

    def run_faces(self, decided=None, **kw):
        made = self.faces(**kw)
        return coverage(self.chunk, self.box, self.source, lambda polys: made, decided)

    def test_the_partition_covers_every_sample_once(self):
        self.assertEqual(self.run_faces(), [])

    def test_a_hole_bordering_the_sample_fails_on_either_side(self):
        for side in (1, -1):
            found = self.run_faces(drop_side=side)
            self.assertEqual(len(found), 1, side)
            self.assertRegex(found[0], r'^chunk 12,0: ground sample %.1f %.1f covered 0 times \(on a face edge, '
                             r'side [12] of 2\)$' % SAMPLE)

    def test_a_doubled_sliver_fails_on_either_side(self):
        for side in (1, -1):
            found = self.run_faces(twice_side=side)
            self.assertEqual(len(found), 1, side)
            self.assertIn('ground sample %.1f %.1f covered 2 times (on a face edge' % SAMPLE, found[0])

    def test_a_gap_at_the_sample_fails_from_twice_the_band(self):
        for side in (1, -1):
            for times in (2, 10, 100):
                found = self.run_faces(move_side=side, move=times * self.band)
                self.assertEqual(len(found), 1, (side, times))
                self.assertIn('ground sample %.1f %.1f covered 0 times (on a face edge' % SAMPLE, found[0])

    def test_an_overlap_at_the_sample_fails_from_twice_the_band(self):
        for side in (1, -1):
            for times in (2, 10, 100):
                found = self.run_faces(move_side=side, move=-times * self.band)
                self.assertEqual(len(found), 1, (side, times))
                self.assertIn('ground sample %.1f %.1f covered 2 times (on a face edge' % SAMPLE, found[0])

    def test_a_gap_or_an_overlap_of_half_the_band_is_the_stored_precision(self):
        for side in (1, -1):
            for move in (0.5 * self.band, -0.5 * self.band):
                decided = []
                self.assertEqual(self.run_faces(decided, move_side=side, move=move), [], (side, move))
                self.assertEqual(len(decided), 1)
                self.assertTrue(decided[0]['band'])          # named as decided by the band, with its distance
                self.assertAlmostEqual(decided[0]['off'], 0.5 * self.band, delta=1e-9)

    def test_a_split_vertex_rounded_off_the_edge(self):
        # the compiler splits the left triangle at a vertex on the edge and float32 rounds it off the line (measured
        # 6e-5 below it, 1.9e-5 across it, at a land-fit tile): the faces still meet at the sample
        self.assertEqual(self.run_faces(split_off=1.9e-5), [])
        self.assertEqual(self.run_faces(split_off=-1.9e-5), [])
        # the same vertex far enough off to open the edge or lay the faces over each other at the sample fails
        far = 10 * self.band * 0.85 / AT          # 10 bands across the line at the sample
        self.assertIn('covered 2 times', self.run_faces(split_off=far)[0])
        self.assertIn('covered 0 times', self.run_faces(split_off=-far)[0])


class TheFrameCheckLog(unittest.TestCase):
    """The build's frame check (early_frame_failures) passes the tile and names the sample it decided on both sides
    of the edge in its log, from the cached result too."""

    def frame(self):
        unit, _ = compiled()
        _, _, source = fixture()
        # one chunk of one tile, chunk 12,0 of a frame whose chunk grain is the tile: its box is the tile at PLACE
        spec = {'frame': {'cell': (1, 2), 'low': (PLACE[0] - 12 * STEP, PLACE[1]), 'span': (13 * STEP, STEP)},
                'terrain': {(12, 0): dict(unit, offset=(PLACE[0], PLACE[1], 0.0))}}
        return spec, source

    def check(self, spec, source):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            found = V.early_frame_failures(spec, source, 'rcx', 1)
        return found, out.getvalue()

    def test_the_log_names_the_sample(self):
        spec, source = self.frame()
        with mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': 'off'}):
            found, log = self.check(spec, source)
        self.assertEqual(found, [])
        self.assertIn('[chim] frame of rcx (cell 1,2): 1 terrain samples on a face edge, decided on both sides of it '
                      '(0 of them by the stored-precision band', log)
        self.assertIn('chunk 12,0 tile 0,0 at 79.909 47.726', log)

    def test_the_cached_result_names_it_again(self):
        spec, source = self.frame()
        with tempfile.TemporaryDirectory() as cache, mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': cache}):
            first = self.check(spec, source)
            with mock.patch.object(V, '_early_chunks', side_effect=AssertionError('checked again')):
                again = self.check(spec, source)
        self.assertEqual(first, again)
        self.assertIn('chunk 12,0 tile 0,0 at 79.909 47.726', again[1])


class WaterAndLavaOnTheEdge(unittest.TestCase):
    def test_water_over_ground_below_the_level(self):
        chunk, box, source = fixture(height=wet)
        polys = V.face_polygons(F.read_brush_image(chunk['image']))
        self.assertEqual(len(on_sample(polys, liquid=True)), 2)
        # the water faces copy the ground's edge: held by none of them when an edge counts as no face
        self.assertEqual(sum(1 for p in polys if p[2] & 1 and p[1][2] > 0 and V.inside_convex_xy(p[0], *SAMPLE)), 0)
        self.assertEqual(coverage(chunk, box, source), [])
        for side in (1, -1):
            gone = {k for k, p in on_sample(polys, liquid=True) if side_of(p[0]) == side}
            found = coverage(chunk, box, source, lambda ps: [p for k, p in enumerate(ps) if k not in gone])
            self.assertTrue(found, side)
            self.assertIn('water sample', found[0])
            self.assertIn('covered 0 times', found[0])

    def test_lava_over_the_ground(self):
        pools = [{'hull': [[-16, -16], [144, -16], [144, 144], [-16, 144]], 'top': 150.0}]
        chunk, box, source = fixture(pools=pools)
        polys = V.face_polygons(F.read_brush_image(chunk['image']))
        self.assertGreaterEqual(len(on_sample(polys, liquid=True)), 2)
        # the lava faces lie over the ground's own faces: held by none of them when an edge counts as no face
        self.assertEqual(sum(1 for p in polys if p[2] & 1 and p[1][2] > 0 and V.inside_convex_xy(p[0], *SAMPLE)), 0)
        self.assertEqual(coverage(chunk, box, source), [])
        for side in (1, -1):
            gone = {k for k, p in on_sample(polys, liquid=True) if side_of(p[0]) == side}
            found = coverage(chunk, box, source, lambda ps: [p for k, p in enumerate(ps) if k not in gone])
            self.assertTrue(found, side)
            self.assertIn('lava sample', found[0])


if __name__ == '__main__':
    unittest.main()
