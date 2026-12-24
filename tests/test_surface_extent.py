# SPDX-License-Identifier: GPL-3.0-only
"""The surface route (tools/surface_extent.py, ENGINE-SURFACE-EXTENT-67): the configurable cut, the per-surface plan
(texel density, repeat bake), the derived textures, the table, the settings and the twin kinds. Synthetic shapes,
textures and tables only; no game data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import surface_extent as se  # noqa: E402
from mesh_geometry import split_surface  # noqa: E402

ENVS = (se.ENV_LIMIT, se.ENV_ROUTE, se.ENV_DENSITY, se.ENV_BAKE)


def area(poly):
    p = np.asarray(poly, float)
    return float(np.linalg.norm(np.cross(p[1:-1] - p[0], p[2:] - p[0]).sum(axis=0))) / 2


def quad(w, h):
    return np.array([[0., 0., 0.], [w, 0., 0.], [w, h, 0.], [0., h, 0.]])


AXES = np.array([[1., 0., 0., 0.3], [0., 1., 0., 0.7]])     # one texel per unit, off the grid


class Clean(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {k: v for k, v in os.environ.items() if k not in ENVS}, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()


class CutTests(Clean):
    def test_at_256_the_cut_is_split_surface_exactly(self):
        rng = np.random.default_rng(67)
        for _ in range(300):
            n = int(rng.integers(3, 7))
            angle = np.sort(rng.uniform(0, 2 * np.pi, n))
            r = rng.uniform(5, 900)
            poly = np.column_stack((np.cos(angle) * r, np.sin(angle) * r * rng.uniform(.1, 1.), np.zeros(n)))
            ax = np.array([[rng.uniform(-3, 3), rng.uniform(-3, 3), 0., rng.uniform(-50, 50)],
                           [rng.uniform(-3, 3), rng.uniform(-3, 3), 0., rng.uniform(-50, 50)]])
            ours, theirs = se.split_at(poly, ax, 256), split_surface(poly, ax)
            self.assertEqual(len(ours), len(theirs))
            for a, b in zip(ours, theirs):
                np.testing.assert_array_equal(np.asarray(a), np.asarray(b))

    def test_margin_kept_at_every_limit(self):
        for n in se.SUPPORTED:
            with self.subTest(limit=n):
                self.assertEqual((se.keep_span(n), se.cut_offset(n)), (n - 16, n - 32))
                pieces = se.split_at(quad(3000., 40.), AXES, n)
                self.assertAlmostEqual(sum(area(p) for p in pieces), 3000. * 40.)
                for p in pieces:
                    uv = np.asarray(p) @ AXES[:, :3].T + AXES[:, 3]
                    self.assertLessEqual(se.span(uv[:, 0])[0], n - 16)
        self.assertEqual((se.keep_span(256), se.cut_offset(256)), (240, 224))

    def test_a_larger_limit_cuts_fewer_pieces(self):
        counts = [len(se.split_at(quad(1000., 40.), AXES, n)) for n in se.SUPPORTED]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(counts[0], 5)
        self.assertEqual(counts[-1], 1)


class PlanTests(Clean):
    def test_nothing_changes_within_the_limit_or_with_both_switches_off(self):
        f, ax = se.plan(quad(200., 40.), AXES, 64, 256, 'fit', 'on')
        self.assertEqual(f, (1, 1))
        self.assertIs(ax, AXES)
        f, ax = se.plan(quad(900., 40.), AXES, 64, 256, 'off', 'off')
        self.assertEqual(f, (1, 1))

    def test_density_takes_the_least_coarsening_that_fits_on_the_axis_that_needs_it(self):
        f, ax = se.plan(quad(400., 40.), AXES, 64, 256, 'fit', 'off')
        self.assertEqual(f, (2, 1))
        np.testing.assert_allclose(ax[0], AXES[0] / 2)
        np.testing.assert_allclose(ax[1], AXES[1])
        self.assertEqual(len(se.split_at(quad(400., 40.), ax, 256)), 1)
        f, _ = se.plan(quad(800., 40.), AXES, 64, 256, 'fit', 'off')
        self.assertEqual(f, (4, 1))
        f, ax = se.plan(quad(2000., 40.), AXES, 64, 256, 'fit', 'off')     # quarter, and the cut takes the rest
        self.assertEqual(f, (4, 1))
        self.assertEqual(len(se.split_at(quad(2000., 40.), ax, 256)), 3)
        f, _ = se.plan(quad(400., 40.), AXES, 32, 256, 'fit', 'off')       # a 32-texel texture: half at most
        self.assertEqual(f, (2, 1))
        f, _ = se.plan(quad(400., 40.), AXES, 16, 256, 'fit', 'off')       # 16: none
        self.assertEqual(f, (1, 1))

    def test_the_repeat_bake_averages_an_axis_repeated_past_the_threshold(self):
        # a 10-unit strip whose texture repeats 999 times along it: 63,936 texels at 64
        ax = np.array([[6393.6, 0., 0., 0.], [0., 1., 0., 0.]])
        poly = quad(10., 40.)
        f, out = se.plan(poly, ax, 64, 256, 'off', 'on')
        self.assertEqual(f, (se.AVERAGED, 1))
        uv = poly @ out[:, :3].T + out[:, 3]
        self.assertAlmostEqual(float(np.ptp(uv[:, 0])), 16.)                # BAKE_TEXELS_PER_UNIT x 10, at least 16
        self.assertEqual(len(se.split_at(poly, out, 256)), 1)
        np.testing.assert_allclose(out[1], ax[1])
        # a long strip: one texel per unit, capped where the cut would still take it
        f, out = se.plan(quad(3000., 40.), np.array([[100., 0., 0., 0.], [0., 1., 0., 0.]]), 64, 256, 'off', 'on')
        uv = quad(3000., 40.) @ out[:, :3].T + out[:, 3]
        self.assertLessEqual(se.span(uv[:, 0])[0], 240)
        # under the threshold the bake leaves it to the density (or the cut)
        f, _ = se.plan(quad(500., 40.), np.array([[0.5, 0., 0., 0.], [0., 1., 0., 0.]]) * [1, 1, 1, 1], 64, 256,
                       'fit', 'on')
        self.assertEqual(f, (2, 1))


class TextureTests(Clean):
    def test_filter_per_axis(self):
        rgb = np.arange(64 * 64 * 3, dtype=float).reshape(64, 64, 3)
        self.assertEqual(se.filter_rgb(rgb, (2, 1)).shape, (64, 32, 3))
        self.assertEqual(se.filter_rgb(rgb, (1, 4)).shape, (16, 64, 3))
        avg = se.filter_rgb(rgb, (se.AVERAGED, 1))
        self.assertEqual(avg.shape, (64, 16, 3))
        np.testing.assert_allclose(avg[:, 0], rgb.mean(axis=1))
        np.testing.assert_allclose(avg[:, 5], avg[:, 0])
        both = se.filter_rgb(rgb, (se.AVERAGED, se.AVERAGED))
        self.assertEqual(both.shape, (16, 16, 3))
        np.testing.assert_allclose(both[3, 7], rgb.reshape(-1, 3).mean(axis=0))
        np.testing.assert_allclose(se.filter_rgb(rgb, (2, 2)).mean(axis=(0, 1)), rgb.mean(axis=(0, 1)))
        self.assertEqual(se.texel_size(64, (2, se.AVERAGED)), (32, 16))

    def test_derived_records_and_materials(self):
        records = [{'sha256': 'a' * 64, 'source': 'textures/rope.dds', 'offset': 1}, {'sha256': 'b' * 64}]
        models = [{'source': 'meshes/x.nif', 'materials': [{'texture_index': 0, 'diffuse': [1, 1, 1]},
                                                           {'texture_index': 1, 'diffuse': [1, 1, 1]}]},
                  {'source': 'meshes/y.nif', 'materials': [{'texture_index': 0, 'diffuse': [1, 1, 1]}]}]
        lod = {'texel_materials': [[0, se.AVERAGED, 1], [1, 2, 1]]}
        prepared = {0: (None, None, [], [], lod), 1: (None, None, [], [], {'texel_materials': [[0, 0, 1]]})}
        m2, r2 = se.extend_records(models, prepared, records)
        self.assertEqual(len(r2), 4)                                    # (rope, averaged s) shared by both models
        self.assertEqual(len(m2[0]['materials']), 2 + 1 + 2)            # materials, the panel slot, two derived
        self.assertEqual(m2[0]['materials'][3]['texel_filter'], [0, 1])
        self.assertEqual(m2[0]['materials'][3]['texture_index'], m2[1]['materials'][2]['texture_index'])
        derived = r2[m2[0]['materials'][3]['texture_index']]
        self.assertEqual((derived['offset'], derived['source'], derived['texel_filter']), (1, None, [0, 1]))
        self.assertNotEqual(derived['sha256'], records[0]['sha256'])
        # read with the base payload's hash (the archive reader checks the payload against it)
        self.assertEqual(se.read_base(derived)['sha256'], records[0]['sha256'])
        self.assertIs(se.read_base(records[0]), records[0])
        self.assertIs(se.extend_records(models, {0: (None, None, [], [], {})}, records)[1], records)
        self.assertEqual(models[0]['materials'][0], {'texture_index': 0, 'diffuse': [1, 1, 1]})   # inputs untouched


class SettingsTests(Clean):
    def test_tested_values_only(self):
        self.assertEqual(se.limit(), 256)
        for n in se.SUPPORTED:
            self.assertEqual(se.limit(n), n)
        for bad in (300, 128, 2048, 'x'):
            with self.assertRaises(ValueError):
                se.limit(bad)
        with patch.dict(os.environ, {se.ENV_LIMIT: '640'}):
            with self.assertRaises(ValueError):
                se.limit()
        self.assertIsNone(se.engine_define(256))
        self.assertEqual(se.engine_define(512), '-DAW_SURF_EXTENT=512')
        self.assertEqual(se.lightmap_side(256), 17)

    def test_default_options_set_nothing(self):
        import argparse
        p = argparse.ArgumentParser()
        se.add_options(p)
        record = se.apply_args(p.parse_args([]))
        self.assertEqual(record['selected_by'], 'shipped default')
        self.assertEqual(record['route'], 'off')                    # EXPERIMENTAL: no model takes the route
        self.assertEqual([e for e in ENVS if e in os.environ], [])
        self.assertEqual(se.stage_arguments(), [])
        se.apply_args(p.parse_args(['--surface-extent', '512', '--surface-route', 'own', '--repeat-bake', 'on']))
        self.assertEqual(se.settings(), {'limit': 512, 'route': 'own', 'density': None, 'repeat_bake': 'on'})
        self.assertEqual(se.stage_arguments(), ['--surface-extent', '512', '--surface-route', 'own',
                                                '--repeat-bake', 'on'])
        se.apply_args(p.parse_args(['--surface-extent', '256', '--surface-route', 'off']))
        self.assertEqual([e for e in ENVS if e in os.environ], [])
        self.assertEqual(se.stage_arguments(), [])


class TableTests(Clean):
    MODEL = {'source': 'meshes\\i\\In_Rope.nif', 'source_sha256': 'c' * 64}

    def table(self, **row):
        base = {'source_sha256': 'c' * 64, 'source': {}, 'counts': {}, 'ab': 'x'}
        return {'format': 1, 'models': {'meshes/i/in_rope.nif': dict(base, **row)}}

    def test_the_shipped_table_loads(self):
        data = se.load_table()
        self.assertEqual(data['format'], 1)

    def test_rows_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 't.json'
            for bad in ({'density': 'half'}, {'repeat_bake': 'yes'}, {'limit': 300}, {'source_sha256': 'c'}):
                path.write_text(json.dumps(self.table(**bad)), encoding='utf-8')
                with self.subTest(row=bad), self.assertRaises(ValueError):
                    se.load_table(path)
            row = self.table()
            del row['models']['meshes/i/in_rope.nif']['ab']
            path.write_text(json.dumps(row), encoding='utf-8')
            with self.assertRaises(ValueError):
                se.load_table(path)

    def test_off_by_default_every_profile_and_kind_as_before(self):
        """The route is EXPERIMENTAL and off by default: with nothing set, every profile comes back as the stage made
        it (the same object, so the same mesh unit key), a method-2 mesh keeps its own kind and every other mesh the
        default one, and the mesh runner hands the whole list to model_method2.run_mesh_units unchanged."""
        self.assertEqual(se.route(), 'off')
        profile, hand = {'ratio': 0.5}, {'visual_method2': {'kind': 'x'}}
        for row in ({'density': 'fit'}, {'repeat_bake': 'on'}, {'limit': 512, 'density': 'fit'}):
            with self.subTest(row=row):
                self.assertIs(se.apply_route(profile, self.MODEL, self.table(**row)), profile)
                self.assertIs(se.apply_route(hand, self.MODEL, self.table(**row)), hand)
        import model_method2
        self.assertEqual(se.unit_kind(profile), 'mesh')
        self.assertEqual(se.unit_kind(hand), model_method2.UNIT_KIND)
        self.assertEqual(se.unit_kind(profile, 'mesh-stair'), 'mesh-stair')
        seen = []

        def method2(items, worker, jobs, cache, kind='mesh'):
            seen.append((list(items), worker, kind))
            return ['r%d' % i for i in range(len(items))]
        items = [('a', (0, self.MODEL, profile, 'x', [])), ('b', (1, self.MODEL, hand, 'x', []))]
        with patch.object(model_method2, 'run_mesh_units', method2):
            self.assertEqual(se.run_mesh_units(items, 'W', 1, None), ['r0', 'r1'])
        self.assertEqual(seen, [(items, 'W', 'mesh')])
        # a method-2 mesh never takes the route, even when the build asks for it
        with patch.dict(os.environ, {se.ENV_ROUTE: 'own'}):
            self.assertIs(se.apply_route(hand, self.MODEL, self.table(density='fit')), hand)

    def test_route_only_for_a_matching_row_that_asks_for_something(self):
        with patch.dict(os.environ, {se.ENV_ROUTE: 'own'}):                             # a build that takes it
            self.route_taken()

    def route_taken(self):
        profile = {'ratio': 0.5}
        self.assertIs(se.apply_route(profile, self.MODEL, self.table()), profile)       # nothing asked at 256
        out = se.apply_route(profile, self.MODEL, self.table(density='fit'))
        self.assertEqual(out['surface_route']['density'], 'fit')
        self.assertEqual(out['surface_route']['limit'], 256)
        self.assertEqual(out['ratio'], 0.5)
        self.assertEqual(se.unit_kind(out), 'mesh-extent')
        other = dict(self.MODEL, source_sha256='d' * 64)                                # another file: no row
        self.assertIs(se.apply_route(profile, other, self.table(density='fit')), profile)
        with patch.dict(os.environ, {se.ENV_ROUTE: 'off'}):
            self.assertIs(se.apply_route(profile, self.MODEL, self.table(density='fit')), profile)
        with patch.dict(os.environ, {se.ENV_LIMIT: '512'}):
            out = se.apply_route(profile, self.MODEL, self.table())                     # the build's limit
            self.assertEqual(out['surface_route']['limit'], 512)
            self.assertEqual(se.variant_limit(out), 512)
            out = se.apply_route(profile, self.MODEL, self.table(limit=256, repeat_bake='on'))   # the row's cap
            self.assertEqual((out['surface_route']['limit'], se.variant_limit(out)), (256, None))
        with patch.dict(os.environ, {se.ENV_BAKE: 'on'}):
            out = se.apply_route(profile, self.MODEL, self.table())                     # the A/B override
            self.assertEqual(out['surface_route']['repeat_bake'], 'on')


class TwinTests(Clean):
    def test_plain_tasks_run_as_before_and_routed_ones_on_their_twin(self):
        calls = []

        def run_units(kind, items, worker, jobs, cache):
            calls.append((kind, [t['n'] for _, t in items], worker))
            return [(kind, t['n']) for _, t in items]
        items = [('a', {'n': 0}), ('b', {'n': 1, 'surface_extent': 512}), ('c', {'n': 2})]
        out = se.run_twinned(run_units, 'variant-placed', items[::2], 'W', 1, None)
        self.assertEqual(calls, [('variant-placed', [0, 2], 'W')])
        calls.clear()
        out = se.run_twinned(run_units, 'variant-placed', items, 'W', 1, None)
        self.assertEqual(out, [('variant-placed', 0), ('variant-placed-extent', 1), ('variant-placed', 2)])
        self.assertEqual(calls[1][2], se.variant_unit_placed_extent)
        with self.assertRaisesRegex(ValueError, 'not supported with unit kind cut'):
            se.run_twinned(run_units, 'cut', items, 'W', 1, None)

    def test_the_twin_checks_at_its_limit_and_restores(self):
        import surface_grid
        seen = []
        se._with_limit(lambda task: seen.append(surface_grid.MAX_EXTENT), {'surface_extent': 768})
        self.assertEqual((seen, surface_grid.MAX_EXTENT), ([768], 256))
        with self.assertRaises(KeyError):
            se._with_limit(lambda task: {}['x'], {'surface_extent': 512})
        self.assertEqual(surface_grid.MAX_EXTENT, 256)


if __name__ == '__main__':
    unittest.main()
