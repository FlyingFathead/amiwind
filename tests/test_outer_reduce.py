# SPDX-License-Identifier: GPL-3.0-only
"""The outer-measures reduction of an actor model (tools/outer_reduce.py; MESH-SEAM-METHOD-62): the switch, the weld,
the relative-error weights, the reducer's weights held to one call, a reduction that keeps the girth of a thin limb
where the plain one thins it, and the bake's own texture work on the already reduced geometry (outer_reduce.given:
npc_geometry._bake unchanged, its reducer replaced for one bake). Synthetic shapes, no game files."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import outer_reduce as R  # noqa: E402

GEOMETRY = all(importlib.util.find_spec(n) for n in ('scipy', 'PIL'))
if GEOMETRY:
    # imported while src/ is ahead of tools/ (npc_seam_audit, imported later by the check, puts tools/ first)
    import npc_geometry as G  # noqa: E402


def tube(radius, z0, z1, around=16, rings=8, bottom=False, top=False, centre=(0.0, 0.0)):
    pts = []
    for k in range(rings + 1):
        z = z0 + (z1 - z0) * k / rings
        for i in range(around):
            a = 2 * np.pi * i / around
            pts.append((centre[0] + radius * np.cos(a), centre[1] + radius * np.sin(a), z))
    faces = []
    for k in range(rings):
        for i in range(around):
            a, b = k * around + i, k * around + (i + 1) % around
            faces += [(a, b, b + around), (a, b + around, a + around)]
    if bottom:
        pts.append((centre[0], centre[1], z0))
        faces += [(len(pts) - 1, (i + 1) % around, i) for i in range(around)]
    if top:
        pts.append((centre[0], centre[1], z1))
        base = rings * around
        faces += [(len(pts) - 1, base + i, base + (i + 1) % around) for i in range(around)]
    return np.array(pts, float), np.array(faces, int)


def shape(name, pts, faces, part=3, bone='bip01 spine'):
    return {'name': name, 'part': part, 'positions': np.asarray(pts, float)[None], 'faces': np.asarray(faces, int),
            'uv': np.zeros((len(pts), 2)), 'colours': np.ones((len(pts), 4)), 'material': 0,
            'bone_name': np.array([bone] * len(pts), dtype=object)}


def body_and_limb():
    """A thick closed body and a thin closed limb beside it, each on its own bone."""
    return [shape('Tri Body', *tube(6.0, 0.0, 20.0, around=24, rings=12, bottom=True, top=True)),
            shape('Tri Arm', *tube(0.8, 2.0, 18.0, around=12, rings=16, bottom=True, top=True, centre=(9.0, 0.0)),
                  part=13, bone='bip01 r upperarm')]


class SwitchTests(unittest.TestCase):
    def test_default_is_today_and_outer_is_kept(self):
        # the default is today's reduction (the numbered methods of tools/seam_methods.py decide per model)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('AMIWIND_ACTOR_REDUCER', None)
            self.assertEqual(R.mode(), 'today')
        with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_REDUCER': 'outer'}):
            self.assertEqual(R.mode(), 'outer')
        with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_REDUCER': 'free'}):
            with self.assertRaises(ValueError):
                R.mode()
        for value in ('shared', 'needed'):          # the shared-vertex A/B modes
            with mock.patch.dict(os.environ, {'AMIWIND_ACTOR_REDUCER': value}):
                self.assertEqual(R.mode(), value)


class WeldTests(unittest.TestCase):
    def test_shared_points_become_one_and_repeats_go(self):
        pts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1.00001, 0, 0], [1, 1, 0]], float)
        faces = np.array([[0, 1, 2], [3, 4, 2], [0, 1, 2], [0, 0, 1]])
        w, ff, src = R.weld(pts, faces)
        self.assertEqual(len(w), 4)
        self.assertEqual(len(ff), 2)
        self.assertEqual(sorted(src.tolist()), [0, 1])

    def test_a_thin_group_weighs_more(self):
        shapes = body_and_limb()
        import outer_hull as H
        sp, sf = H.source_whole(shapes)
        groups = H.bone_faces(shapes)
        w = R.weights(sp, sf, R.group_of_faces(groups, len(sf)))
        body = len(shapes[0]['faces'])
        self.assertGreater(w[body:].mean(), w[:body].mean())

    def test_the_weights_hold_for_one_call_only(self):
        import mold_shell
        original = mold_shell._plane_quadric
        with R.weighted(np.array([2.0])):
            self.assertIsNot(mold_shell._plane_quadric, original)
            p = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
            np.testing.assert_allclose(mold_shell._plane_quadric(*p), 2 * original(*p))
        self.assertIs(mold_shell._plane_quadric, original)


@unittest.skipUnless(GEOMETRY, 'scipy and PIL are needed for the reduction and its check')
class ReduceTests(unittest.TestCase):
    def test_reduction_keeps_the_thin_limb_and_passes(self):
        import outer_hull as H
        shapes = body_and_limb()
        groups = H.bone_faces(shapes)
        total = sum(len(s['faces']) for s in shapes)
        found = R.reduce(shapes, total // 2, groups)
        self.assertIsNotNone(found)
        v, f, row = found
        self.assertLessEqual(len(f), total // 2)
        self.assertEqual(row['problems'], [])
        self.assertGreaterEqual(row['girth']['bip01 r upperarm'], H.GIRTH_KEEP)

    def test_the_points_to_lock_are_kept(self):
        # method 8 of tools/seam_methods.py: the rim points of the joins kept by the whole's reduction
        import outer_hull as H
        shapes = body_and_limb()
        lock = shapes[0]['positions'][0][[30, 61, 100, 151]]
        total = sum(len(s['faces']) for s in shapes)
        v, f, _ = R.reduce(shapes, total // 3, H.bone_faces(shapes), keep_failing=True, lock_points=lock)
        used = v[np.unique(f)]
        for p in lock:
            self.assertLess(np.linalg.norm(used - p, axis=1).min(), R.LOCK_NEAR)

    def test_nothing_to_reduce_keeps_today(self):
        import outer_hull as H
        shapes = body_and_limb()
        self.assertIsNone(R.reduce(shapes, 10 ** 6, H.bone_faces(shapes)))

    def test_the_bake_takes_the_reduced_geometry_as_given(self):
        shapes = body_and_limb()
        pts = np.concatenate([s['positions'][0] for s in shapes])
        off = len(shapes[0]['positions'][0])
        entries = [(False, pts, shapes[0]['faces'][:40]), (False, pts, shapes[1]['faces'][:20] + off)]
        materials = [{'texture_index': None, 'diffuse': [1.0, 1.0, 1.0]}]
        palette = bytes(range(256)) * 3
        parts, owners = [], []
        before = (G.simplify_shape, G.keep_head_inside_cover, G.keep_outside_surface)
        with R.given(shapes, entries) as complete:
            frames, faces, uv, skin = G._bake(shapes, materials, {}, palette, 666, None, [0, 0], None, frozenset(),
                                              False, face_parts=parts, face_shapes=owners)
            self.assertTrue(complete())
        self.assertEqual((G.simplify_shape, G.keep_head_inside_cover, G.keep_outside_surface), before)
        self.assertEqual(len(faces), 60)
        self.assertEqual(owners, [0] * 40 + [1] * 20)
        self.assertEqual(parts, [3] * 40 + [13] * 20)
        np.testing.assert_allclose(frames[0][faces[0][[0, 2, 1]]], pts[shapes[0]['faces'][0]], atol=1e-6)

    def test_a_reducer_call_out_of_order_is_refused(self):
        shapes = body_and_limb()
        pts = np.concatenate([s['positions'][0] for s in shapes])
        entries = [(False, pts, shapes[0]['faces'][:40]), (False, pts, shapes[1]['faces'][:20])]
        with R.given(shapes, entries) as complete:
            limb = np.unique(np.round(shapes[1]['positions'][0], 5), axis=0)
            with self.assertRaises(R.OutOfOrder):
                G.simplify_shape(limb, shapes[1]['faces'], 0)
            self.assertFalse(complete())

    def test_the_bake_module_is_not_changed(self):
        # npc_geometry is in the key of most build stages: the reduction reaches it only for the length of a bake
        source = (ROOT / 'tools' / 'npc_geometry.py').read_text(encoding='utf-8')
        self.assertNotIn('outer_reduce', source)
        self.assertNotIn('reduced_override', source)


class SharedVertices(unittest.TestCase):
    """The shared-vertex output (outer_reduce.shared_shapes, charts, tinted, closest_bary)."""

    def test_the_closest_point_of_a_triangle(self):
        a, b, c = np.array([[0.0, 0, 0]]), np.array([[1.0, 0, 0]]), np.array([[0.0, 1, 0]])
        inside = R.closest_bary(np.array([[0.25, 0.25, 3.0]]), a, b, c)
        np.testing.assert_allclose(inside, [[0.5, 0.25, 0.25]], atol=1e-9)
        np.testing.assert_allclose(R.closest_bary(np.array([[-1.0, -1, 0]]), a, b, c), [[1, 0, 0]])
        np.testing.assert_allclose(R.closest_bary(np.array([[0.5, -2.0, 0]]), a, b, c), [[0.5, 0.5, 0]], atol=1e-9)

    def test_a_texture_seam_is_two_charts(self):
        joined = np.array([[0, 1, 2], [1, 3, 2]])
        self.assertEqual(len(set(R.charts(joined, 4))), 1)
        seam = np.array([[0, 1, 2], [4, 3, 5]])           # the second face repeats points 1 and 2 as 4 and 5
        self.assertEqual(len(set(R.charts(seam, 6))), 2)

    def seam_quad(self):
        """A unit quad of two faces on two texture charts: its middle edge on two vertices with other coordinates."""
        pts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 0], [0, 1, 0]], float)
        uv = np.array([[0, 0], [0.5, 0], [0, 0.5], [1, 1], [1, 0.5], [0.5, 1]], float)
        return {'name': 'Tri Quad', 'part': 3, 'positions': pts[None], 'faces': np.array([[0, 1, 2], [3, 5, 4]]),
                'uv': uv, 'colours': np.ones((6, 4)), 'material': 0}

    def test_faces_share_vertices_within_a_chart_and_split_on_its_seam(self):
        quad = self.seam_quad()
        welded = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
        faces = np.array([[0, 1, 2], [3, 2, 1]])
        parts, facts = R.shared_shapes([quad], welded, faces, np.array([0, 0]))
        self.assertEqual((facts['vertices'], facts['charts']), (6, 2))      # the seam's two points, once per chart
        shape = parts[0]
        corners = shape['uv'][shape['faces']]
        np.testing.assert_allclose(sorted(map(tuple, corners[0])), [(0, 0), (0, 0.5), (0.5, 0)], atol=1e-9)
        np.testing.assert_allclose(sorted(map(tuple, corners[1])), [(0.5, 1), (1, 0.5), (1, 1)], atol=1e-9)

    def test_one_chart_shares_every_vertex(self):
        pts, faces = tube(1.0, 0.0, 4.0, around=8, rings=4)
        uv = np.column_stack((np.arange(len(pts)) % 8 / 8.0, np.arange(len(pts)) // 8 / 5.0))
        body = shape('Tri Body', pts, faces)
        body['uv'] = uv
        parts, facts = R.shared_shapes([body], pts, faces, np.zeros(len(faces), int))
        self.assertEqual(facts['vertices'], len(pts))
        self.assertLess(facts['vertices'], 3 * len(faces))

    def test_a_tint_moves_into_a_texture_of_its_own(self):
        plain = {'material': 0, 'colours': np.ones((3, 4))}
        tinted = {'material': 1, 'colours': np.ones((3, 4))}
        materials = [{'texture_index': 'a', 'diffuse': [1.0, 1.0, 1.0]}, {'texture_index': 'a', 'diffuse': [0.5, 1.0, 1.0]}]
        textures = {'a': np.full((2, 2, 4), 200, np.uint8)}
        shapes, mats, tex = R.tinted([plain, tinted], materials, textures)
        self.assertIs(shapes[0], plain)
        self.assertEqual(mats[shapes[1]['material']]['diffuse'], [1.0, 1.0, 1.0])
        image = tex[mats[shapes[1]['material']]['texture_index']]
        self.assertEqual(int(image[0, 0, 0]), 100)
        self.assertEqual(int(textures['a'][0, 0, 0]), 200)             # the original texture unchanged

    @unittest.skipUnless(GEOMETRY, 'scipy and PIL are needed')
    def test_the_shared_encoding_writes_the_chart_vertices(self):
        quad = self.seam_quad()
        welded = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
        parts, _ = R.shared_shapes([quad], welded, np.array([[0, 1, 2], [3, 2, 1]]), np.array([0, 0]))
        parts = [{**s, 'positions': np.concatenate((s['positions'], s['positions'] + [8.0, 0, 0]))} for s in parts]
        materials = [{'texture_index': 'a', 'diffuse': [1.0, 1.0, 1.0]}]
        frames, faces, st, skin = G.shared_vertex_mdl(parts, materials, {'a': np.full((8, 8, 4), 90, np.uint8)},
                                                      bytes(range(256)) * 3)
        self.assertEqual(frames.shape, (2, 6, 3))
        self.assertEqual(len(faces), 2)

    @unittest.skipUnless(GEOMETRY, 'scipy and PIL are needed for the reduction and its check')
    def test_keep_failing_returns_the_reduction_with_its_problems(self):
        import outer_hull as H
        shapes = body_and_limb()
        groups = H.bone_faces(shapes)
        with mock.patch.object(H, 'problems', return_value=['a measure under its limit']):
            self.assertIsNone(R.reduce(shapes, 200, groups, rounds=1))
            v, f, row = R.reduce(shapes, 200, groups, rounds=1, keep_failing=True)
        self.assertLessEqual(len(f), 200)
        self.assertEqual(row['problems'], ['a measure under its limit'])
        # nothing to reduce: the welded whole itself, measured
        v, f, row = R.reduce(shapes, 10 ** 6, groups, keep_failing=True)
        self.assertEqual(len(f), sum(len(s['faces']) for s in shapes))
        self.assertEqual(row['problems'], [])


class RoundsTests(unittest.TestCase):
    """SEAM-CASES-METHODS-OPEN-72: a round the reducer could not bring to its target no longer ends the search; its
    thin bones weigh more in the next round (the Imperial Guard's first round stopped over 1,600 faces)."""

    def run_rounds(self, counts, thin):
        """reduce() with the reducer giving COUNTS faces round by round and the girth THIN (bone names) per round."""
        import mold_shell
        import outer_hull as H
        shapes = body_and_limb()
        groups = H.bone_faces(shapes)
        sp, sf = H.source_whole(shapes)
        calls = []

        def simplify(pts, ff, targets, **kwargs):
            n = counts[min(len(calls), len(counts) - 1)]
            calls.append(n)
            return {targets[0]: (pts, np.asarray(ff)[:n])}

        def girth(*args):
            names = thin[min(len(calls) - 1, len(thin) - 1)]
            return {k: (0.3 if k in names else 0.95) for k in groups}
        row = {'extent': [1.0, 1.0, 1.0], 'girth': {}, 'least_girth': 1.0, 'lost': [], 'hull': 1.0, 'open': 0,
               'seam_gap': 0.0, 'seam_open': 0.0}
        with mock.patch.object(mold_shell, 'quadric_simplify', simplify), \
                mock.patch.object(H, 'girth', girth), mock.patch.object(H, 'measure', return_value=dict(row)):
            found = R.reduce(shapes, 200, groups)
        return found, calls

    def test_a_round_over_its_target_goes_on_to_the_next(self):
        found, calls = self.run_rounds([260, 200], [{'bip01 r upperarm'}, set()])
        self.assertIsNotNone(found)
        self.assertEqual(calls, [260, 200])
        self.assertEqual(len(found[1]), 200)
        self.assertEqual(found[2]['problems'], [])

    def test_a_round_over_its_target_with_nothing_thin_ends_it(self):
        # the next round would be this one again
        found, calls = self.run_rounds([260], [set()])
        self.assertIsNone(found)
        self.assertEqual(calls, [260])


class NeededLadderTests(unittest.TestCase):
    """SEAM-CASES-METHODS-OPEN-72: the needed search goes on above 1,600 faces to the engine's limits (2,048 triangles,
    2,000 shared vertices), as one rule for every model; a model that passes at 1,600 is searched as before."""

    def search(self, passes, vertices, today=660, source=4360):
        """needed_bake with shared_bake faked: a target passes when PASSES(target) and its vertices (VERTICES(target))
        fit the limit; the targets asked, in order, and the target found."""
        asked = []

        def shared(shapes, materials, textures, palette, sources, targets, parents=None, bone_names=None,
                   keep_failing=False, report=None):
            t = int(targets[0])
            asked.append(t)
            if not passes(t):
                return None
            if vertices(t) > R.SHARED_VERTEX_LIMIT:
                report['vertices'] = vertices(t)
                return None
            return (None, None, None, None, {'problems': []}, {'target': t, 'vertices': vertices(t)})
        import outer_hull as H
        whole = (np.zeros((1, 3)), np.zeros((source, 3), int))
        with mock.patch.object(R, 'labelled', lambda shapes, *a, **k: shapes), \
                mock.patch.object(R, 'shared_bake', shared), mock.patch.object(H, 'source_whole', return_value=whole):
            found = R.needed_bake([], [], {}, b'', [], today)
        return asked, (found[5]['target'] if found is not None else None)

    def test_a_model_failing_at_1600_is_searched_up_to_the_engine_limit(self):
        # passes from 1,800 faces; 2,048 faces take 2,100 shared vertices, so the ceiling is lowered to fit 2,000
        asked, target = self.search(lambda t: t >= 1800, lambda t: int(t * 2100 / 2048))
        self.assertEqual(asked[:4], [660, R.NEEDED_MAX, R.NEEDED_LIMIT, int(2048 * 2000 / 2100)])
        self.assertIsNotNone(target)
        self.assertGreaterEqual(target, 1800)
        self.assertLess(target, 1800 + R.NEEDED_STEP)

    def test_a_model_passing_at_1600_is_searched_below_it_as_before(self):
        asked, target = self.search(lambda t: t >= 1000, lambda t: t)
        self.assertEqual(asked[:2], [660, R.NEEDED_MAX])
        self.assertNotIn(R.NEEDED_LIMIT, asked)
        self.assertGreaterEqual(target, 1000)
        self.assertLess(target, 1000 + R.NEEDED_STEP)

    def test_today_passing_is_kept(self):
        asked, target = self.search(lambda t: True, lambda t: t)
        self.assertEqual((asked, target), ([660], 660))

    def test_no_count_passing_is_none(self):
        asked, target = self.search(lambda t: False, lambda t: t)
        self.assertIsNone(target)
        self.assertEqual(asked, [660, R.NEEDED_MAX, R.NEEDED_LIMIT])

    def test_a_source_under_the_ceiling_is_its_own_ceiling(self):
        asked, target = self.search(lambda t: t >= 1200, lambda t: t, source=1300)
        self.assertEqual(asked[:2], [660, 1300])
        self.assertNotIn(R.NEEDED_LIMIT, asked)


@unittest.skipUnless(GEOMETRY, 'scipy and PIL are needed for the reduction and the bake')
class ShapeTagTests(unittest.TestCase):
    """Method 5 ('whole') on the Imperial Guard was refused with 'A baked vertex lost its shape tag': the bake carries
    a vertex placed off its shape's surface by the best-fit turn of a triangle with two corners on one point, up to
    0.002 off the tag (SEAM-CASES-METHODS-OPEN-72). outer_bake writes the tag from the bake's own face-to-shape list."""

    def test_the_whole_reduction_keeps_every_shape_tag_exact(self):
        from skeletal_actor import SHAPE_TAG
        shapes = body_and_limb()
        tagged = [{**s, 'positions': np.concatenate((s['positions'], s['positions'][:1] + [(k + 1) * SHAPE_TAG, 0, 0]))}
                  for k, s in enumerate(shapes)]
        real = G.transfer_vertex

        def off(point, triangles):
            # the carried point as the bake gave it on the Imperial Guard's chest: 0.002 off in the tag frame
            out = np.array(real(point, triangles), float)
            out[-1] += [0.002, 0.0, 0.0]
            return out
        materials = [{'texture_index': None, 'diffuse': [1.0, 1.0, 1.0]}]
        total = sum(len(s['faces']) for s in shapes)
        with mock.patch.object(R, 'labelled', lambda shapes, *a, **k: shapes), \
                mock.patch.object(G, 'transfer_vertex', off):
            found = R.outer_bake(tagged, materials, {}, bytes(range(256)) * 3, None, total // 2, keep_failing=True)
        self.assertIsNotNone(found)
        frames = found[0]
        tag = frames[-1] - frames[0]
        shape_of = np.rint(tag[:, 0] / SHAPE_TAG).astype(int) - 1
        # skeletal_actor._skeletal_finish refuses a vertex more than 0.001 off (the check as it reads it)
        self.assertLessEqual(float(np.abs(tag[:, 0] - (shape_of + 1) * SHAPE_TAG).max()), 1e-9)
        self.assertLessEqual(float(np.abs(tag[:, 1:]).max()), 1e-9)
        self.assertEqual(sorted(set(shape_of.tolist())), [0, 1])

    def test_frames_without_the_tag_are_left_as_they_are(self):
        shapes = body_and_limb()                         # one frame each: no tag frame
        frames = np.zeros((2, 6, 3))
        self.assertIs(R.exact_tag(shapes, frames, [0, 1]), frames)
        moved = [{**s, 'positions': np.concatenate((s['positions'], s['positions'] + [5.0, 0, 0]))} for s in shapes]
        self.assertIs(R.exact_tag(moved, frames, [0, 1]), frames)
        self.assertIs(R.exact_tag(moved, frames, [0]), frames)     # the face list does not match the frames


if __name__ == '__main__':
    unittest.main()
