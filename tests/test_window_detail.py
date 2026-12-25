# SPDX-License-Identifier: GPL-3.0-only
"""The facade window rule (tools/window_detail.py, config/window-detail.json; SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76):
in the areas the table names a Nord window is a low-poly model, not the exterior rule's flat panel, and its acceptance
check stops what does not keep the window's shape."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

try:
    import numpy as np
    READY = True
except ImportError:          # pragma: no cover - the builder image has numpy
    READY = False

WIN1 = 'meshes/x/ex_nord_win_01.nif'
WIN2 = 'meshes/x/ex_nord_win_02.nif'


def box(points, faces, lo, hi, mat):
    """An open-backed box (no face toward +y, as the window's blocks stand in a wall): five sides, two triangles each,
    each side mapped on its own plane."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    sides = [((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),     # front, facing -y
             ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),     # +x
             ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),     # -x
             ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),     # top
             ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0))]     # bottom
    for quad in sides:
        b = len(points)
        for k, (x, y, z) in enumerate(quad):
            u, w = ((0, 0), (1, 0), (1, 1), (0, 1))[k]
            points.append([x, y, z, u, w, 255, 255, 255, 255])
        faces += [[b, b + 1, b + 2, mat], [b, b + 2, b + 3, mat]]


def synthetic_window():
    """A window like the Nord ones, in source units: a stone surround of four blocks standing 16 units out of the wall
    plane y=0 (material 0) around an opening, a shutter quad 8 units back from the surround's front (material 1)."""
    points, faces = [], []
    for lo, hi in (((-40, -16, -48), (40, 16, -36)), ((-40, -16, 36), (40, 16, 48)),
                   ((-40, -16, -36), (-28, 16, 36)), ((28, -16, -36), (40, 16, 36))):
        box(points, faces, lo, hi, 0)
    b = len(points)
    for k, (x, z) in enumerate(((-28, -36), (28, -36), (28, 36), (-28, 36))):
        points.append([x, -8, z, (0, 1, 1, 0)[k], (0, 0, 1, 1)[k], 255, 255, 255, 255])
    faces += [[b, b + 1, b + 2, 1], [b, b + 2, b + 3, 1]]
    return points, faces


@unittest.skipUnless(READY, 'numpy required')
class WindowDetailTests(unittest.TestCase):
    def setUp(self):
        from mwad.scene import pack_geometry
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        points, faces = synthetic_window()
        raw = pack_geometry(points, faces, 2)
        self.archive = Path(self.tmp.name) / 'scene.mwpak'
        self.archive.write_bytes(raw)
        self.model = {'source': WIN1, 'offset': 0, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'triangles': len(faces),
                      'materials': [{'texture_index': None, 'diffuse': [1, 1, 1]},
                                    {'texture_index': None, 'diffuse': [1, 1, 1]}]}
        # the profile the exterior rule gives the window (config/surface-flattening.json), with the collision rules
        self.flat = {'flatten': {'axis': 1, 'facing': -1, 'plane': 0, 'texture_size': 64,
                                 'type': 'decorative_windows'}, 'stair_plates': True, 'visible_treads': True}

    def prepare(self, profile):
        from prepare_mesh_bsp import _prepare_model
        return _prepare_model((0, self.model, profile, self.archive, []))[1]

    def test_shipped_table_names_seyda_and_both_windows(self):
        import window_detail as W
        table = W.load()
        self.assertEqual(table['areas'], ['seyda'])
        self.assertEqual(sorted(table['models']), [WIN1, WIN2])
        for row in table['models'].values():
            self.assertEqual(row['ladder'][-1], {'method': 'merge'})
            self.assertEqual(row['facing'], {'axis': 1, 'sign': -1})
        self.assertIsNotNone(W.row_of('seyda', 'Meshes\\X\\Ex_Nord_Win_01.NIF', table))
        # every other area keeps the flat panel: Caldera's and Dagon Fel's frames, the one by Seyda Neen, Balmora
        for area in ('rcm2_p1', 'rcm2_p2', 'rcm3_p0', 'rcm3_p1', 'rcp7_p21', 'rcm1_m7', 'balmora'):
            self.assertIsNone(W.row_of(area, WIN1, table), area)
            profile, ladder = W.first_rung(area, {'source': WIN1}, self.flat, table=table)
            self.assertIs(profile, self.flat)
            self.assertIsNone(ladder)

    def test_table_refusals(self):
        import window_detail as W
        good = json.loads(W.CONFIG.read_text(encoding='utf-8'))
        path = Path(self.tmp.name) / 'table.json'

        def refused(change):
            data = json.loads(json.dumps(good))
            change(data)
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                W.load(path)
        refused(lambda d: d.update(format='other'))
        refused(lambda d: d['acceptance'].pop('hausdorff_max'))
        refused(lambda d: d['acceptance'].update(front_min=1.5))
        refused(lambda d: d.update(areas='seyda'))
        refused(lambda d: d['models'][WIN1]['ladder'].pop())                       # the original is not the last rung
        refused(lambda d: d['models'][WIN1]['ladder'].insert(0, {'method': 'converter'}))
        refused(lambda d: d['models'][WIN1]['ladder'][0].pop('ratio'))
        refused(lambda d: d['models'][WIN1]['ladder'][0].update(meshopt_error_share=0.2))
        refused(lambda d: d['models'][WIN1].update(facing={'axis': 1, 'sign': 0}))
        refused(lambda d: d['models'].update({'Meshes/X/Ex_Nord_Win_01.nif': d['models'][WIN1]}))
        path.write_text(json.dumps(good), encoding='utf-8')
        self.assertEqual(W.load(path)['areas'], ['seyda'])

    def test_rung_profiles_leave_the_panel_out(self):
        from mesh_methods import MERGE_VERSION
        import window_detail as W
        reduced = W.rung_profile(self.flat, {'method': 'meshopt+merge', 'ratio': 0.1, 'meshopt_error_share': 0.01},
                                 WIN1)
        self.assertNotIn('flatten', reduced)
        self.assertEqual((reduced['reducer'], reduced['faces'], reduced['ratio'], reduced['meshopt_error_share']),
                         ('meshopt', 'merge', 0.1, 0.01))
        self.assertTrue(reduced['method_version'].startswith(MERGE_VERSION + '|meshopt-'))
        self.assertTrue(reduced['stair_plates'] and reduced['visible_treads'])
        exact = W.rung_profile(dict(self.flat, ratio=0.5, reducer='default'), {'method': 'merge'}, WIN1)
        self.assertEqual({k: exact.get(k) for k in ('flatten', 'ratio', 'reducer', 'faces', 'method_version')},
                         {'flatten': None, 'ratio': None, 'reducer': None, 'faces': 'merge',
                          'method_version': MERGE_VERSION})

    def test_window_model_passes_and_the_flat_panel_fails(self):
        import window_detail as W
        profile, ladder = W.first_rung('seyda', self.model, self.flat)
        self.assertNotIn('flatten', profile)
        result = self.prepare(profile)
        chosen, kept, record = W.settle(ladder, result, lambda candidate: self.fail('the first rung passes'))
        self.assertIs(chosen, profile)
        self.assertIs(kept, result)
        self.assertEqual(record['rung'], 1)
        measures = record['tried'][0]['measures']
        self.assertEqual(measures['outer'], [1.0, 1.0, 1.0])
        self.assertEqual(sorted(measures['parts']), ['0', '1'])
        self.assertEqual((measures['new_open'], measures['lost_open']), (0, 0))
        self.assertGreaterEqual(record['faces'], 21)       # 4 blocks of 5 sides and the shutter
        # the exterior rule's panel, measured the same way: one face, no depth, its parts gone
        flat = self.prepare(self.flat)
        self.assertEqual(len(flat[2]), 1)
        bad = W.failures(W.measure(self.model, self.flat, flat, ladder['row']), ladder['acceptance'])
        self.assertTrue(any(b.startswith('outer measures') for b in bad), bad)

    def test_broken_candidates_fail(self):
        import window_detail as W
        profile, ladder = W.first_rung('seyda', self.model, self.flat)
        v, f, polys, pieces, lod = self.prepare(profile)
        row, acceptance = ladder['row'], ladder['acceptance']

        def judged(new_polys):
            return W.failures(W.measure(self.model, profile, (v, f, new_polys, pieces, lod), row), acceptance)
        self.assertEqual(judged(polys), [])
        # the window thinned: its depth at 50 % and just under the line (98.9 %) fails the outer measures; just over
        # the line (99.5 %) those pass, and only the cover check stops it (the faces are no longer the unit's mesh)
        for share, thin in ((0.5, True), (0.989, True), (0.995, False)):
            bad = judged([(np.asarray(p) * [1, share, 1], *rest) for p, *rest in polys])
            outer = [b for b in bad if 'outer measures' in b]
            self.assertEqual(bool(outer), thin, (share, bad))
            self.assertTrue(any(b.startswith('written faces cover') for b in bad), (share, bad))
        # the shutter left out
        bad = judged([p for p in polys if p[1] != 1])
        self.assertIn('part 1 missing', bad)
        # larger than the original
        bad = judged([(np.asarray(p) * 1.01, *rest) for p, *rest in polys])
        self.assertTrue(any(b.startswith('larger than the original') for b in bad), bad)
        # an opening: the reduction lost a triangle (the written faces no longer cover the reduced mesh either)
        from static_lod import reduce_for_profile as real
        with patch('static_lod.reduce_for_profile', lambda vv, ff, *a, **k: (vv, ff[1:], {})):
            bad = W.failures(W.measure(self.model, dict(profile, ratio=0.5), (v, f, polys, pieces, lod), row),
                             acceptance)
        self.assertIs(real, __import__('static_lod').reduce_for_profile)
        self.assertTrue(any(b.startswith('new_open') for b in bad), bad)

    def test_lines_are_kept_at_equality_and_refused_below(self):
        import window_detail as W
        acceptance = W.load()['acceptance']

        def measures(**change):
            m = {'outer': [1.0, 1.0, 1.0], 'larger_by': 0.0, 'new_open': 0, 'lost_open': 0, 'seam_torn': 0.0,
                 'rim_torn': 0.0, 'hausdorff': 0.0, 'area_match': 1.0,
                 'parts': {'0': {'outer': [1.0, 1.0, 1.0], 'front': 1.0, 'sides': 1.0}}}
            part = change.pop('part', {})
            m.update(change)
            m['parts']['0'].update(part)
            return m
        self.assertEqual(W.failures(measures(outer=[acceptance['outer_min']] * 3), acceptance), [])
        self.assertTrue(W.failures(measures(outer=[acceptance['outer_min'] - 1e-4, 1, 1]), acceptance))
        self.assertEqual(W.failures(measures(part={'front': acceptance['front_min']}), acceptance), [])
        self.assertTrue(W.failures(measures(part={'front': acceptance['front_min'] - 1e-4}), acceptance))
        self.assertEqual(W.failures(measures(part={'sides': acceptance['sides_min']}), acceptance), [])
        self.assertTrue(W.failures(measures(part={'sides': acceptance['sides_min'] - 1e-4}), acceptance))
        self.assertEqual(W.failures(measures(hausdorff=acceptance['hausdorff_max']), acceptance), [])
        self.assertTrue(W.failures(measures(hausdorff=acceptance['hausdorff_max'] + 1e-4), acceptance))
        self.assertTrue(W.failures(measures(seam_torn=None), acceptance))        # unmeasured is no pass
        self.assertTrue(W.failures(measures(area_match=None), acceptance))
        self.assertTrue(W.failures({'missing': 'no faces written'}, acceptance))

    def test_a_failing_rung_falls_back_to_the_original_and_none_passing_stops(self):
        import window_detail as W
        profile, ladder = W.first_rung('seyda', self.model, self.flat)
        result = self.prepare(profile)
        real = W.failures
        built = []

        def run(candidate):
            built.append(candidate)
            return self.prepare(candidate)
        with patch.object(W, 'failures', lambda m, a: ['forced'] if m['triangles'] and built == [] else real(m, a)):
            chosen, kept, record = W.settle(ladder, result, run)
        self.assertEqual(record['rung'], 2)
        self.assertEqual(len(built), 1)
        self.assertNotIn('ratio', chosen)
        self.assertEqual(chosen['faces'], 'merge')
        self.assertEqual([t['failures'] for t in record['tried']], [['forced'], []])
        with patch.object(W, 'failures', lambda m, a: ['forced']):
            with self.assertRaisesRegex(ValueError, 'passes no rung'):
                W.settle(ladder, result, run)

    def test_release_files_list_the_rule(self):
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for path in ('config/window-detail.json', 'tools/window_detail.py', 'tests/test_window_detail.py'):
            self.assertIn(path, listed)


def data_folder():
    """The folder with the player's Morrowind.bsa (AMIWIND_DATA_FILES, else /owned), None without it."""
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and (Path(value) / 'Morrowind.bsa').is_file():
            return Path(value)
    return None


@unittest.skipUnless(READY and data_folder(), "the player's Morrowind.bsa is not mounted")
class SeydaNordWindows(unittest.TestCase):
    """The two Nord windows through the Seyda Neen frame's profile chain (the exterior rule's flat panel, the CHIM
    collision rules, the mesh method, the window rule) and the builder's mesh worker: the numbers measured 2026-12-24.
    Before the rule the frame drew each as one flat face."""

    def window(self, source):
        from prepare_scenery import model_geometry, nif_reader
        from mwad.audit import BSA
        from mwad.esm import read_bsa_asset
        from prepare_mesh_bsp import _prepare_model
        from surface_flatten import load_profiles
        from chim.build import apply_mesh_method, chim_collision_rules
        import window_detail as W
        raw = read_bsa_asset(BSA(data_folder() / 'Morrowind.bsa'), source)
        packet, materials, *_ = model_geometry(raw, nif_reader(), repair_uv=True)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        archive = Path(tmp.name) / 'scene.mwpak'
        archive.write_bytes(packet)
        model = {'source': source, 'offset': 0, 'bytes': len(packet), 'sha256': hashlib.sha256(packet).hexdigest(),
                 'materials': [dict(m, texture_index=None) for m in materials]}
        flat = apply_mesh_method(chim_collision_rules({'flatten': load_profiles(scene_kind='exterior')[source]},
                                                      source), source, None)
        profile, ladder = W.first_rung('seyda', model, flat)
        result = _prepare_model((0, model, profile, archive, []))[1]
        flat_result = _prepare_model((0, model, flat, archive, []))[1]
        return W.settle(ladder, result, lambda c: _prepare_model((0, model, c, archive, []))[1]), flat_result

    def check(self, source, faces, triangles):
        (profile, result, record), flat = self.window(source)
        self.assertEqual(len(flat[2]), 1)                 # the flat panel the frame drew before
        self.assertEqual(record['rung'], 1)
        self.assertEqual((record['faces'], record['triangles']), (faces, triangles))
        m = record['tried'][0]['measures']
        self.assertEqual(record['tried'][0]['failures'], [])
        self.assertGreaterEqual(min(m['outer']), 0.99)
        self.assertEqual(m['larger_by'], 0.0)
        self.assertEqual(len(m['parts']), 4)               # shutter, metal strips, stone surround, hinges
        self.assertLessEqual(m['hausdorff'], 1.5)
        self.assertEqual((m['new_open'], m['lost_open'], m['seam_torn'], m['rim_torn']), (0, 0, 0.0, 0.0))

    def test_nord_window_01(self):
        self.check(WIN1, 132, 151)

    def test_nord_window_02(self):
        self.check(WIN2, 114, 136)


if __name__ == '__main__':
    unittest.main()
