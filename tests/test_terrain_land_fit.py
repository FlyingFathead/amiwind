# SPDX-License-Identifier: GPL-3.0-only
"""The land fit of the CHIM frame ground (chim.land_fit, prepare_world_regions.terrain_triangles land_fit,
chim.build.shoreline_ground land_fit and land_fit_check; TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75).

The coarse 128-unit tiles take every fourth LAND vertex; over a road cut along a slope below a cliff the coarse
plane is the cliff's slope laid over the road, standing over it and too steep to walk. Synthetic grounds only, no
game data: a sampler of frame-local heights (map units) on the 32-unit original grid.
"""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):
    sys.path.insert(0, str(p))
from chim.build import land_fit_check, shoreline_ground  # noqa: E402
from chim.land_fit import (TOLERANCE, Original, failures, failure_text, land_fit_on, plain_tile,  # noqa: E402
                           tile_over)
from player_hull import STEP_HEIGHT, WALKABLE_Z  # noqa: E402

STEP = 128


def road_under_cliff(x, y):
    """A road rising gently (0.3, 17 degrees) for 96 units, then a cliff (5, 79 degrees) to the tile's edge; the
    same again every tile across (x only)."""
    u = x % STEP
    base = (x - u) / STEP * 188.8
    return base + (0.3 * u if u <= 96 else 28.8 + 5.0 * (u - 96))


def bench_over_cliff(x, y):
    """A cliff (5, 79 degrees) for 32 units, then a bench rising gently (0.3, 17 degrees) to the tile's edge; the
    coarse plane (56 degrees) runs under the bench."""
    u = x % STEP
    base = (x - u) / STEP * 188.8
    return base + (5.0 * u if u <= 32 else 160.0 + 0.3 * (u - 32))


def sampler(f):
    return lambda x, y: (float(f(x, y)), 1)


def heights_of(f, low, high):
    return [[f(x, y) for x in range(low[0], high[0] + 1, STEP)] for y in range(low[1], high[1] + 1, STEP)]


def materials_of(low, high):
    return [[1] * ((high[0] - low[0]) // STEP) for _ in range((high[1] - low[1]) // STEP)]


def normal_z(tri):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    return abs(nz) / math.sqrt(nx * nx + ny * ny + nz * nz)


def ground(f, low=(0, 0), high=(256, 128), fit=TOLERANCE, origin=(0., 0.)):
    return shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP, shoreline=True,
                            grid_origin=origin, land_fit=fit)


class MeasureTests(unittest.TestCase):
    def test_the_tolerance_is_one_step(self):
        self.assertEqual(TOLERANCE, STEP_HEIGHT)
        self.assertEqual(TOLERANCE, 8.5)

    def test_the_coarse_tile_over_the_road_is_measured_where_the_road_meets_the_cliff(self):
        heights = heights_of(road_under_cliff, (0, 0), (128, 128))
        over = tile_over(Original(road_under_cliff, 0, 0, STEP), plain_tile(heights, 0, 0, (0, 0), STEP))
        # the coarse plane rises 188.8 over the tile (1.475 a unit); the road ends at 96 at 28.8: 141.6 - 28.8
        self.assertAlmostEqual(over[0], 112.8, places=6)
        self.assertAlmostEqual(over[1], 96.0, places=6)
        # the coarse plane is too steep to stand on (56 degrees) where the road is 17 degrees
        self.assertLess(normal_z(plain_tile(heights, 0, 0, (0, 0), STEP)[0]), WALKABLE_Z)

    def test_a_steep_coarse_plane_under_a_walkable_bench_is_measured(self):
        heights = heights_of(bench_over_cliff, (0, 0), (128, 128))
        tris = plain_tile(heights, 0, 0, (0, 0), STEP)
        over = tile_over(Original(bench_over_cliff, 0, 0, STEP), tris)
        # the coarse plane at the cliff's top (32) is 47.2, the bench 160: 112.8 under it, on a 56-degree slope
        self.assertAlmostEqual(over[0], 112.8, places=6)
        self.assertAlmostEqual(over[1], 32.0, places=6)
        # ground under the land where the ground itself is walkable is not judged (a box stands on it): a level
        # tile 25.6 under an 11-degree slope at its far side
        flat = [[(0, 0, 0.), (128, 0, 0.), (128, 128, 0.)], [(0, 0, 0.), (128, 128, 0.), (0, 128, 0.)]]
        self.assertLessEqual(tile_over(Original(lambda x, y: 0.2 * x, 0, 0, STEP), flat)[0], 1e-9)

    def test_between_the_samples_the_original_diagonal_is_measured(self):
        # a saddle quad (0 10 0 10): the original's diagonal 0-2 (even parity) runs at 0, the other at 10; the
        # ground split on the other diagonal stands 10 over the land at the quad's centre, at no sample
        def f(x, y):
            return 10.0 if (x, y) in ((32, 0), (0, 32)) else 0.0
        o = Original(f, 0, 0, STEP)
        tris = []
        for b in range(4):
            for a in range(4):
                X, Y = a * 32, b * 32
                q = [(X, Y, f(X, Y)), (X + 32, Y, f(X + 32, Y)), (X + 32, Y + 32, f(X + 32, Y + 32)),
                     (X, Y + 32, f(X, Y + 32))]
                ids = ((0, 1, 3), (1, 2, 3)) if (a, b) == (0, 0) else ((0, 1, 2), (0, 2, 3))
                tris += [[q[i] for i in t] for t in ids]
        over = tile_over(o, tris)
        self.assertAlmostEqual(over[0], 10.0, places=6)         # the diagonals cross at the centre: 10 over 0
        self.assertEqual((round(over[1], 6), round(over[2], 6)), (16.0, 16.0))
        # odd parity there (the grid shifted one sample): the same split is the original's own, nothing over
        self.assertLessEqual(tile_over(Original(f, 0, 0, STEP, grid_origin=(32., 0.)), tris)[0], 1e-9)

    def test_cliffs_and_water_are_not_judged(self):
        steep = lambda x, y: 3.0 * abs(x - 64)                  # a cliff gorge, 72 degrees
        heights = heights_of(steep, (0, 0), (128, 128))
        self.assertIsNone(tile_over(Original(steep, 0, 0, STEP), plain_tile(heights, 0, 0, (0, 0), STEP)))
        sea = lambda x, y: -200.0 + 0.5 * abs(x - 64)           # a walkable hollow under the water
        heights = heights_of(sea, (0, 0), (128, 128))
        self.assertIsNone(tile_over(Original(sea, 0, 0, STEP), plain_tile(heights, 0, 0, (0, 0), STEP)))

    def test_failures_name_the_tiles_worst_first_and_the_text_names_the_line(self):
        low, high = (0, 0), (256, 128)
        misses = failures(road_under_cliff, low, high, STEP, heights=heights_of(road_under_cliff, low, high))
        self.assertEqual([(round(m[0], 3), m[1], m[2]) for m in misses], [(112.8, 0, 0), (112.8, 1, 0)])
        text = failure_text('test', misses, 0.25, centre=(1000., 2000.))
        self.assertIn('more than 8.5 units (one step, 34 original units) off the original LAND', text)
        self.assertIn('in 2 tiles', text)
        self.assertIn('tile 0,0 112.8 units off at 96.0', text)
        self.assertIn('(global 1384 2', text)

    def test_modes(self):
        self.assertTrue(land_fit_on(None))
        self.assertTrue(land_fit_on({'terrain_land_fit': 'on'}))
        self.assertFalse(land_fit_on({'terrain_land_fit': 'off'}))
        with self.assertRaises(ValueError):
            land_fit_on({'terrain_land_fit': 'maybe'})


class FitTests(unittest.TestCase):
    def assertOnTheLand(self, g, f, low, high):
        self.assertEqual(failures(f, low, high, STEP, ground=g), [])

    def test_the_road_gets_the_original_samples_and_is_walkable(self):
        low, high = (0, 0), (256, 128)
        g = ground(road_under_cliff, low, high)
        self.assertOnTheLand(g, road_under_cliff, low, high)
        self.assertEqual(g.land_fit, {(0, 0), (1, 0)})
        self.assertEqual(g.land_fit_full, set())                # the samples alone bring it onto the land
        self.assertEqual(g.refined, {(0, 0), (1, 0)})
        for (i, j), rows in g.tiles.items():
            for tri, _ in rows:
                if max(p[0] for p in tri) - i * STEP <= 96:      # over the road
                    self.assertGreaterEqual(normal_z(tri), WALKABLE_Z)
        # on the samples the ground is the land
        for x in range(0, 257, 32):
            for y in range(0, 129, 32):
                self.assertAlmostEqual(g.height(x, y, near=(min(x, 255), min(y, 127))), road_under_cliff(x, y),
                                       places=6)

    def test_the_bench_over_the_cliff_gets_the_original_samples_and_is_walkable(self):
        low, high = (0, 0), (256, 128)
        before = shoreline_ground(sampler(bench_over_cliff), materials_of(low, high), low, high, STEP)
        self.assertEqual(len(failures(bench_over_cliff, low, high, STEP, ground=before)), 2)
        g = ground(bench_over_cliff, low, high)
        self.assertOnTheLand(g, bench_over_cliff, low, high)
        self.assertEqual(g.land_fit, {(0, 0), (1, 0)})
        for (i, j), rows in g.tiles.items():
            for tri, _ in rows:
                if min(p[0] for p in tri) - i * STEP >= 32:        # over the bench
                    self.assertGreaterEqual(normal_z(tri), WALKABLE_Z)

    def test_the_measure_refuses_the_method_before_and_passes_the_fit(self):
        low, high = (0, 0), (256, 128)
        before = shoreline_ground(sampler(road_under_cliff), materials_of(low, high), low, high, STEP)
        self.assertEqual(sum(len(r) for r in before.tiles.values()), 4)       # two plain tiles
        with self.assertRaises(ValueError) as caught:
            land_fit_check('test', road_under_cliff, low, high, STEP, None, heights_of(road_under_cliff, low, high),
                           (0., 0.))
        self.assertIn('in 2 tiles', str(caught.exception))
        with self.assertRaises(ValueError):
            land_fit_check('test', road_under_cliff, low, high, STEP, before, None, (0., 0.))
        self.assertEqual(len(land_fit_check('test', road_under_cliff, low, high, STEP, before, None, (0., 0.),
                                            enforced=False)), 2)
        self.assertEqual(land_fit_check('test', road_under_cliff, low, high, STEP, ground(road_under_cliff, low, high),
                                        None, (0., 0.)), [])

    def test_a_hollow_across_the_tiles_keeps_the_ground_closed(self):
        # a walkable hollow (26.6 degrees) along x = 192, the middle of tile 1 of three, one row: every edge the tiles
        # share holds the same vertices on both sides
        f = lambda x, y: 0.5 * abs(x - 192) + 0.1 * y
        low, high = (0, 0), (384, 256)
        g = ground(f, low, high)
        self.assertOnTheLand(g, f, low, high)
        for (i, j) in g.tiles:
            for di, dj, axis, at in ((1, 0, 0, (i + 1) * STEP), (0, 1, 1, (j + 1) * STEP)):
                other = (i + di, j + dj)
                if other not in g.tiles:
                    continue
                mine = {(p[0], p[1], p[2]) for t, _ in g.tiles[(i, j)] for p in t if p[axis] == at}
                theirs = {(p[0], p[1], p[2]) for t, _ in g.tiles[other] for p in t if p[axis] == at}
                self.assertEqual(mine, theirs, (i, j, other))
        before = shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP)
        self.assertTrue(failures(f, low, high, STEP, ground=before))

    def test_an_edge_takes_only_the_samples_it_needs_and_both_tiles_agree(self):
        # one dent on the edge the two tiles share (y = 128): that sample alone goes in, on both sides
        f = lambda x, y: 100.0 + 0.1 * x + 0.05 * y - (14.0 if (x, y) == (64, 128) else 0.0)
        low, high = (0, 0), (128, 256)
        g = ground(f, low, high)
        self.assertOnTheLand(g, f, low, high)
        for t in ((0, 0), (0, 1)):
            self.assertEqual({p[0] for tri, _ in g.tiles[t] for p in tri if p[1] == 128}, {0., 64., 128.})
        before = shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP)
        self.assertTrue(failures(f, low, high, STEP, ground=before))

    def test_a_miss_on_the_border_lays_that_edge_on_both_tiles_not_every_sample(self):
        # a cliff (73 degrees) for 32 units, then a bench (23 degrees: 0.3 along x and along y): the coarse planes are
        # just too steep (46.8 degrees) and stand under the bench; the interior samples leave the triangles against
        # the edges steep there, so each edge the bench crosses takes its samples, on both tiles, and no tile is laid
        # in full
        f = lambda x, y: 100.0 + (3.2 * x if x <= 32 else 102.4 + 0.3 * (x - 32)) + 0.3 * y
        low, high = (0, 0), (128, 256)
        before = shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP)
        self.assertEqual(len(failures(f, low, high, STEP, ground=before)), 2)
        g = ground(f, low, high)
        self.assertOnTheLand(g, f, low, high)
        self.assertEqual(g.land_fit_edges, {('h', 0, 0), ('h', 0, 128)})
        self.assertEqual(g.land_fit_full, set())
        for t in ((0, 0), (0, 1)):
            self.assertEqual({p[0] for tri, _ in g.tiles[t] for p in tri if p[1] == 128}, {0., 32., 64., 96., 128.})

    def test_ground_that_does_not_stand_over_the_land_is_left_as_it_was(self):
        low, high = (0, 0), (256, 256)
        for f in (lambda x, y: 0.2 * x + 0.1 * y + 5,              # a plane
                  lambda x, y: 200.0 - 0.004 * ((x - 128) ** 2 + (y - 128) ** 2),  # a dome: the coarse ground under it
                  lambda x, y: 3.0 * abs(x - 64)):                  # a cliff gorge: no walkable land
            g = ground(f, low, high)
            plain = shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP)
            self.assertEqual(g.tiles, plain.tiles)
            self.assertEqual((g.land_fit, g.land_fit_full, g.land_fit_edges, g.refined), (set(), set(), set(), set()))

    def test_a_checkerboard_of_hollows_is_brought_onto_the_land(self):
        # every other sample of tile 0 a 12-unit hollow (saddle quads, 20 degrees): the coarse ground stands 12 over
        # them, the edges sag; with every sample in, each quad takes the original's own diagonal
        def f(x, y):
            if 0 <= x < 128 and 0 <= y < 128 and (x // 32 + y // 32) % 2:
                return 28.0
            return 40.0
        low, high = (0, 0), (384, 128)
        g = ground(f, low, high)
        self.assertOnTheLand(g, f, low, high)
        self.assertIn((0, 0), g.land_fit)
        for t in g.land_fit_full:
            self.assertEqual(len(g.tiles[t]), 32)
        before = shoreline_ground(sampler(f), materials_of(low, high), low, high, STEP)
        self.assertTrue(failures(f, low, high, STEP, ground=before))

    def test_a_tile_left_over_the_land_takes_every_sample_and_its_neighbours_the_edge(self):
        # the fallback alone: a land fit that inserts nothing (the coarse tile as it was) leaves the road's tiles over
        # the land, so they are laid in full and their neighbours take the shared edge's samples
        import prepare_world_regions
        from unittest import mock
        real = prepare_world_regions.terrain_triangles

        def no_samples(terrain, x, y, edges=(), full=False, origin=(0., 0.), land_fit=None):
            return real(terrain, x, y, edges, full, origin, None)

        f = lambda x, y: road_under_cliff(x, y) if x < 128 else 188.8 + 0.1 * (x - 128)
        low, high = (0, 0), (256, 128)
        with mock.patch.object(prepare_world_regions, 'terrain_triangles', no_samples):
            g = ground(f, low, high)
        self.assertOnTheLand(g, f, low, high)
        self.assertEqual(g.land_fit_full, {(0, 0)})
        self.assertEqual(len(g.tiles[(0, 0)]), 32)
        # the neighbour keeps its own plane and takes the shared edge's samples (x = 128): five vertices there
        self.assertEqual({p[1] for tri, _ in g.tiles[(1, 0)] for p in tri if p[0] == 128}, {0., 32., 64., 96., 128.})
        self.assertIn((1, 0), g.refined)

    def test_off_is_the_method_before(self):
        low, high = (0, 0), (256, 128)
        off = ground(road_under_cliff, low, high, fit=None)
        plain = shoreline_ground(sampler(road_under_cliff), materials_of(low, high), low, high, STEP)
        self.assertEqual(off.tiles, plain.tiles)
        self.assertEqual((off.land_fit, off.land_fit_full), (set(), set()))

    def test_the_fit_follows_the_global_sample_grid(self):
        # a frame whose low corner sits one sample off the global parity: the measure and the fit read the same grid
        low, high = (0, 0), (256, 128)
        g = ground(road_under_cliff, low, high, origin=(32., 0.))
        self.assertEqual(failures(road_under_cliff, low, high, STEP, ground=g, grid_origin=(32., 0.)), [])
        with self.assertRaises(ValueError):
            ground(road_under_cliff, low, high, origin=(16., 0.))


if __name__ == '__main__':
    unittest.main()
