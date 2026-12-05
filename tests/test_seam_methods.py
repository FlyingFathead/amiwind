# SPDX-License-Identifier: GPL-3.0-only
"""The numbered reduction methods of an actor model (tools/seam_methods.py, config/actor-reduction-methods.json;
MESH-SEAM-METHOD-62): the switch and its order (the build-wide number, a model's override, the file's default, which
stays 1, today's reduction), the refusals of a bad method file, the joins found in a source, and the three per-part
methods closing a join: border-locked (both sides keep the join's points), stitched (the rims moved onto one set of
points) and the seam-line strip (faces only along the join). Synthetic shapes, no game files."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import seam_methods as SM  # noqa: E402

GEOMETRY = all(importlib.util.find_spec(n) for n in ('scipy',))


def tube(radius, z0, z1, around=16, rings=4):
    """An open tube (no caps) around the z axis: points, faces (outward winding)."""
    pts = []
    for k in range(rings + 1):
        z = z0 + (z1 - z0) * k / rings
        for i in range(around):
            a = 2 * np.pi * i / around
            pts.append((radius * np.cos(a), radius * np.sin(a), z))
    faces = []
    for k in range(rings):
        for i in range(around):
            a, b = k * around + i, k * around + (i + 1) % around
            faces += [(a, b, b + around), (a, b + around, a + around)]
    return np.array(pts, float), np.array(faces, int)


def shape(name, pts, faces, part):
    return {'name': name, 'part': part, 'positions': np.asarray(pts, float)[None], 'faces': np.asarray(faces, int)}


def two_tubes(around_a=16, around_b=16):
    """A lower tube (z 0..10) and an upper one (z 10..20) of one radius, welded at z 10 in the source."""
    return [shape('Tri Body', *tube(6.0, 0.0, 10.0, around_a), part=3),
            shape('Tri Leg', *tube(6.0, 10.0, 20.0, around_b), part=13)]


def open_edges(parts):
    """The rim edges of the parts welded into one surface (as npc_geometry._bake welds a shape)."""
    points = np.concatenate([p for p, _ in parts])
    offsets = np.cumsum([0] + [len(p) for p, _ in parts[:-1]])
    faces = np.concatenate([f + o for (_, f), o in zip(parts, offsets)])
    pts, ff = SM.welded(points, faces)
    return [(pts[a], pts[b]) for a, b in SM.rim(ff)]


def at_join(edges, z=10.0):
    return [e for e in edges if abs(e[0][2] - z) < 1e-6 and abs(e[1][2] - z) < 1e-6]


class SwitchTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop('AMIWIND_ACTOR_METHOD', None)
        os.environ.pop('AMIWIND_ACTOR_REDUCER', None)

    def test_the_repo_file_is_valid_and_its_default_is_todays_reduction(self):
        data = SM.load()
        self.assertEqual(data['default'], 1)
        self.assertEqual(SM.METHODS[1], 'today')
        # a model without an override takes the default
        self.assertEqual(SM.reducer_for('r/kwama forager.nif', data), 'today')
        self.assertEqual(SM.reducer_for(None, data), 'today')
        # the maintainer's picks of 5 December 2026 from the gallery: the guar and the White Guar by method 6, the pack
        # guar by method 5 (CREATURE-MESH-HOLES-62, ACTOR-PACK-GUAR-MESH-BROKEN-64)
        self.assertEqual(SM.reducer_for('r/guar.nif', data), 'needed')
        self.assertEqual(SM.reducer_for('r/guar_white.nif', data), 'needed')
        self.assertEqual(SM.reducer_for('r/guar_withpack.nif', data), 'whole')
        # every override names a method and the reason it was taken (the A/B table), never a bare number
        for key, entry in data['overrides'].items():
            self.assertIn(int(entry['method']), SM.METHODS, key)
            self.assertTrue(entry['reason'], key)

    def test_the_build_wide_number_wins_over_an_override_and_the_default(self):
        data = {'default': 1, 'methods': {str(k): v for k, v in SM.METHODS.items()},
                'overrides': {'r/guar.nif': {'method': 2, 'reason': 'the fewest faces that pass both checks'}}}
        self.assertEqual(SM.method_of('r/guar.nif', data), 2)
        self.assertEqual(SM.method_of('r/kagouti.nif', data), 1)
        with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_METHOD': '4'}):
            self.assertEqual(SM.method_of('r/guar.nif', data), 4)
            self.assertEqual(SM.reducer_for('r/kagouti.nif', data), 'seamline')
        for bad in (str(max(SM.METHODS) + 1), 'two', '0'):
            with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_METHOD': bad}):
                with self.assertRaises(ValueError):
                    SM.method_of('r/guar.nif', data)
        # the earlier reducer switch (tools/outer_reduce.py) still sets every model's reducer over the file
        with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_REDUCER': 'outer', 'AMIWIND_ACTOR_METHOD': '4'}):
            self.assertEqual(SM.reducer_for('r/guar.nif', data), 'outer')

    def test_a_bad_method_file_is_refused(self):
        good = {'default': 1, 'methods': {str(k): v for k, v in SM.METHODS.items()}, 'overrides': {}}
        SM.check(good)
        for bad in (dict(good, default=max(SM.METHODS) + 1),
                    dict(good, methods=dict(good['methods'], **{'2': 'locked'})),
                    dict(good, overrides={'r/guar.nif': {'method': 3}}),
                    dict(good, overrides={'r/guar.nif': {'method': max(SM.METHODS) + 1, 'reason': 'x'}})):
            with self.assertRaises(ValueError):
                SM.check(bad)


@unittest.skipUnless(GEOMETRY, 'scipy is needed for the joins of a source')
class JoinTests(unittest.TestCase):
    def test_a_welded_rim_is_one_closed_join_locked_on_both_sides(self):
        shapes = two_tubes()
        joins, locks = SM.source_joins(shapes)
        self.assertEqual(len(joins), 1)
        join = joins[0]
        self.assertEqual((join['a'], join['b'], join['closed']), (0, 1, True))
        self.assertEqual(len(join['line']), 17)              # the 16 rim points and the first again
        np.testing.assert_allclose(join['line'][:, 2], 10.0)
        for k, s in enumerate(shapes):
            pts, _ = SM.welded(s['positions'][0], s['faces'])
            self.assertEqual(sorted(np.flatnonzero(np.isclose(pts[:, 2], 10.0)).tolist()), sorted(locks[k]))

    def test_the_rim_of_a_part_resting_on_another_is_what_method_8_locks(self):
        # a small patch lying on a large plate: the patch's rim rests on the plate (not on its rim)
        def grid(n, size, z):
            xs, ys = np.meshgrid(np.linspace(-size, size, n + 1), np.linspace(-size, size, n + 1))
            pts = np.column_stack((xs.ravel(), ys.ravel(), np.full(xs.size, z)))
            faces = []
            for j in range(n):
                for i in range(n):
                    a = j * (n + 1) + i
                    faces += [(a, a + 1, a + n + 2), (a, a + n + 2, a + n + 1)]
            return pts, np.array(faces)
        plate, patch = shape('Tri Chest', *grid(8, 10.0, 0.0), part=3), shape('Tri Belt', *grid(4, 2.0, 0.01), part=7)
        found = SM.resting_points([plate, patch])
        self.assertEqual(len(found), 16)                     # the patch's 16 rim points, none of the plate's
        np.testing.assert_allclose(found[:, 2], 0.01)
        self.assertTrue(np.all(np.isclose(np.abs(found[:, :2]).max(axis=1), 2.0)))

    def test_today_parts_read_the_bake_layout_back(self):
        # npc_geometry._bake writes three vertices per face, in the alias winding (the source's corners 0, 2, 1)
        shapes = two_tubes()
        src = [SM.welded(s['positions'][0], s['faces']) for s in shapes]
        rest, faces, shape_of = [], [], []
        for k, (p, f) in enumerate(src):
            for tri in f:
                base = len(rest)
                rest += [p[tri[0]], p[tri[1]], p[tri[2]]]
                faces.append([base, base + 2, base + 1])
                shape_of += [k] * 3
        today = SM.today_parts(shapes, np.array(rest), np.array(faces), shape_of)
        for (p, f), (sp, sf) in zip(today, src):
            self.assertEqual(len(p), len(sp))
            got = {tuple(np.round(p[t], 5).ravel()) for t in f}
            want = {tuple(np.round(sp[t], 5).ravel()) for t in sf}
            self.assertEqual(got, want)                      # the same triangles, in the source's winding


@unittest.skipUnless(GEOMETRY, 'scipy is needed for the joins of a source')
class ClosingTests(unittest.TestCase):
    """Today's parts that disagree along their join: the upper tube's reduced rim keeps every second point of the
    lower one's, so the welded whole is open along the join (a T-junction at every point the upper rim lacks)."""

    def setUp(self):
        self.source = two_tubes()
        self.joins, _ = SM.source_joins(self.source)
        self.today = [SM.welded(*tube(6.0, 0.0, 10.0, 16)), SM.welded(*tube(6.0, 10.0, 20.0, 8))]
        self.assertEqual(len(at_join(open_edges(self.today))), 24)   # 16 + 8 rim edges that do not meet

    def test_the_seam_line_strip_closes_the_join_with_one_face_per_missing_point(self):
        parts, facts = SM.seamline_parts(self.today, self.joins)
        self.assertEqual(facts['closed'], 1)
        self.assertEqual(facts['added'], 8)
        self.assertEqual(at_join(open_edges(parts)), [])
        self.assertEqual(len(open_edges(parts)), 16 + 8)             # the two far ends only
        self.assertEqual(sum(len(f) for _, f in parts), sum(len(f) for _, f in self.today) + 8)

    def test_the_stitch_splits_the_upper_rim_at_the_points_it_lacks(self):
        parts, facts = SM.stitch_parts(self.today, self.joins)
        self.assertEqual(facts['closed'], 1)
        self.assertEqual(facts['added'], 8)
        self.assertEqual(facts['folded'], 0)
        self.assertEqual(at_join(open_edges(parts)), [])
        self.assertEqual(len(open_edges(parts)), 16 + 8)

    def test_the_stitch_closes_the_edge_that_wraps_over_the_loops_start(self):
        # the upper rim on the odd points: the lower rim's last point lies on the upper rim's wrapping edge
        p, f = tube(6.0, 10.0, 20.0, 8)
        turn = np.pi / 8
        rot = np.array([[np.cos(turn), -np.sin(turn), 0], [np.sin(turn), np.cos(turn), 0], [0, 0, 1]])
        today = [self.today[0], SM.welded(p @ rot.T, f)]
        parts, facts = SM.stitch_parts(today, self.joins)
        self.assertEqual(facts['added'], 8)
        self.assertEqual(at_join(open_edges(parts)), [])

    def test_the_border_locked_reduction_ends_both_parts_on_the_same_points(self):
        quota = [(None, np.zeros((40, 3), int)), (None, np.zeros((40, 3), int))]
        _, locks = SM.source_joins(self.source)
        parts = SM.border_parts(self.source, quota, locks)
        for p, f in parts:
            self.assertLessEqual(len(f), 64)                         # reduced (the source has 128 a tube)
            self.assertEqual(int(np.isclose(p[:, 2], 10.0).sum()), 16)
        self.assertEqual(at_join(open_edges(parts)), [])

    def test_fewer_locks_then_the_stitch_close_the_join(self):
        # method 9: the join's Douglas-Peucker points locked on both sides (the same points), the rest stitched
        locks = SM.dp_locks(self.source, self.joins, tol=1.0)
        points = [SM.welded(s['positions'][0], s['faces'])[0] for s in self.source]
        sides = [sorted(map(tuple, np.round(points[k][sorted(locks[k])], 5))) for k in (0, 1)]
        self.assertEqual(sides[0], sides[1])
        self.assertLess(len(locks[0]), 16)
        quota = [(None, np.zeros((40, 3), int)), (None, np.zeros((40, 3), int))]
        parts, facts = SM.stitch_parts(SM.border_parts(self.source, quota, locks), self.joins)
        self.assertEqual(facts['closed'], 1)
        self.assertEqual(at_join(open_edges(parts)), [])

    def test_the_head_keeps_todays_geometry(self):
        source = [dict(self.source[0], part=0), self.source[1]]
        quota = [self.today[0], (None, np.zeros((40, 3), int))]
        _, locks = SM.source_joins(source)
        parts = SM.border_parts(source, quota, locks)
        self.assertIs(parts[0], self.today[0])


if __name__ == '__main__':
    unittest.main()
