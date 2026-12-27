# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic cases only. An installed game is not needed."""
import base64
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
try:
    import numpy as np
    import vivec_map as v
except ModuleNotFoundError as error:
    if error.name != 'numpy':
        raise
    np = None


@unittest.skipIf(np is None, 'needs numpy')
class City(unittest.TestCase):
    def test_stacked_decks_and_reversed_face(self):
        def face(z):
            return [[v.WEST, v.NORTH, z], [v.WEST, v.NORTH-96, z], [v.WEST+96, v.NORTH, z]]
        mesh = np.array([face(750), face(2000), face(2200)[::-1]], dtype=float)
        a = np.concatenate(list(v.samples(mesh, .69)))
        self.assertEqual(list(a[a[:, 0] == 0, 1]), [750, 2000])

    def test_ramp_interpolation_clipping_and_steep_rejection(self):
        x, y = v.WEST, v.NORTH
        mesh = np.array([[[x-16, y, 100], [x-16, y-128, 100], [x+112, y, 164]]], dtype=float)
        a = np.concatenate(list(v.samples(mesh, .69)))
        self.assertEqual(a[a[:, 0] == 0, 1].item(), 112)
        self.assertTrue((a[:, 0] >= 0).all())
        mesh[0, 2, 2] = 500
        self.assertEqual(list(v.samples(mesh, .69)), [])

    def test_directed_grid_offsets_only_xy(self):
        pts = struct.pack('<iiiBBH', 50, 72, 350, 0, 1, 0) + struct.pack('<iiiBBH', 99, 46, 600, 0, 0, 0)
        nodes, links = v.grid([('DATA', struct.pack('<iiHH', 3, -13, 0, 2)), ('PGRP', pts),
                               ('PGRC', struct.pack('<i', 1))])
        self.assertEqual(nodes[0], [3*8192+50, -13*8192+72, 350, '3,-13/0'])
        self.assertEqual(links, [[0, 1]])

    NODES = [[30300, -99300, 3500, '3,-13/0'], [30500, -99400, 3510, '3,-13/1'], [30700, -99500, 3520, '3,-13/2']]

    def atlas_page(self, hull=None, places=()):
        """The atlas page's own script (tests/test_vivec_atlas.js) on a made-up atlas: two samples, Z 3500 at pixel 0
        and Z 3510 at pixel 1, a path grid of three nodes, Alvela and the Ministry's upper back door; HULL: the
        hull fields (codes and rises a sample) of a build's standing hull."""
        pack = lambda b: base64.b64encode(zlib.compress(b)).decode('ascii')      # noqa: E731
        atlas = {'format': 'aw-vivec-1', 'west': 30208, 'north': -99200, 'step': 16, 'width': 64, 'height': 64,
                 'masters': ['Morrowind.esm'], 'parts': [['ex_vivec_prisonmoon_01', 117198]],
                 'raster': pack(struct.pack('<6i', 0, 3500, 0, 1, 3510, 0)), 'coast': pack(struct.pack('<64h', *[-1] * 64)),
                 'count': 2, 'nodes': self.NODES, 'edges': [[0, 1], [1, 2], [2, 1], [1, 0]], 'rooms': {},
                 'actors': [{'name': 'Alvela', 'job': 'Guard', 'reference': 295994, 'id': 'a', 'x': 30310, 'y': -99310,
                             'z': 3500}],
                 'doors': [{'name': 'Ministry of Truth, Hall of Processing', 'x': 30710, 'y': -99600, 'z': 3633,
                            'id': 'ex_velothi_loaddoor_02', 'reference': 117273, 'interior': True}]}
        if hull:
            codes, rises = hull
            atlas['hull'] = {'build': 'a-build', 'names': list(v.HULL_CODES), 'step': 34,
                             'codes': pack(bytes(codes)), 'rises': pack(struct.pack('<%db' % len(rises), *rises)),
                             'counts': {n: codes.count(i) for i, n in enumerate(v.HULL_CODES)}}
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'atlas.json'
            f.write_text(json.dumps(atlas), encoding='utf-8')
            got = subprocess.run(['node', str(ROOT / 'tests' / 'test_vivec_atlas.js'), str(ROOT / 'amiwind-toolkit'), str(f),
                                  json.dumps([list(p) for p in places])], capture_output=True, text=True, timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr)
        return json.loads(got.stdout)

    @unittest.skipIf(shutil.which('node') is None, 'needs node')
    def test_the_export_reads_as_the_game_reads_it(self):
        """The atlas page's own export (amiwind-toolkit/vivec.html routeText) of its example route on a made-up atlas:
        the game's waypoint reader (tools/awpoint.py, the engine's twin, which the session generator uses) takes it:
        FOLLOWGROUND on, each point's Z the level chosen, its comment naming that level, the FIND door by its
        reference; the Toolkit's reader (map_paths.py) reads the same points."""
        import awpoint
        import map_paths
        nodes = self.NODES
        out = self.atlas_page()
        self.assertEqual(out['example'], [n[:3] for n in nodes])
        w = awpoint.read(out['text'].encode('ascii'))           # refused with the game's own line otherwise
        self.assertEqual(w.points, [tuple(n[:3]) for n in nodes])
        self.assertTrue(w.ground, 'FOLLOWGROUND on, the one value the game takes')
        self.assertEqual((w.find, w.find_ref), ('door', 117273))
        self.assertIn('FOLLOWGROUND on\n', out['text'])
        for n in nodes:
            self.assertIn('level Z %d: path grid %s' % (n[2], n[3]), out['text'])
        doc = map_paths.awpoint_path(out['text'], 'reopened')
        self.assertEqual([p['g'] for p in doc['points']], [n[:3] for n in nodes])
        self.assertEqual(doc['find'], {'kind': 'door', 'ref': 117273})

    @unittest.skipIf(shutil.which('node') is None, 'needs node')
    def test_a_sample_the_hull_does_not_hold_is_never_a_deck(self):
        """With a build's standing hull, the page offers a held sample as a level (with the hull's Z) and never one the
        hull does not hold: it is left out of the levels, a click there names it not walkable on this build and
        chooses nothing, and it is painted apart; without the hull both are levels as before."""
        p0, p1 = (30216, -99208), (30232, -99208)          # the centres of pixels 0 and 1
        plain = self.atlas_page(places=(p0, p1))
        self.assertEqual([pl['levels'] for pl in plain['places']], [[{'z': 3500}], [{'z': 3510}]])
        out = self.atlas_page(hull=([v.HELD, v.NO_FLOOR], [2, 0]), places=(p0, p1))
        held, barred = out['places']
        self.assertEqual(held['levels'], [{'z': 3500, 'hull': 3502}])
        self.assertEqual(held['chosen'], 3500)
        self.assertIn('Hull Z 3502 on a-build', held['detail'])
        self.assertEqual(barred['levels'], [])
        self.assertEqual(barred['all'], [{'z': 3510, 'held': False, 'why': 'no floor'}])
        self.assertEqual(barred['name'], 'Not walkable on this build')
        self.assertIsNone(barred['chosen'])
        self.assertIn('Z 3510 (no floor, ref 117198)', barred['detail'])
        self.assertEqual(out['paint'][4:8], [118, 40, 52, 220], 'the sample the hull does not hold, painted apart')
        self.assertNotEqual(out['paint'][0:4], out['paint'][4:8])
        self.assertIn('1 of 2 held by the standing hull of a-build', out['source'])

    def test_stand_codes(self):
        """stand_code: the box set a step above a sample and dropped two steps: held on a walkable floor (the hull's
        surface minus the sample's Z, from the box's origin), no room when it starts inside a hull, steep, no floor."""
        from player_hull import MINS
        origin = lambda z: z * 0.25 - MINS[2]                                     # noqa: E731
        self.assertEqual(v.stand_code({'status': 'supported', 'height': origin(803), 'reference': 89698}, 801),
                         (v.HELD, 2, 89698))
        self.assertEqual(v.stand_code({'status': 'supported', 'height': origin(400), 'reference': 1}, 801)[:2],
                         (v.HELD, -127))
        self.assertEqual(v.stand_code({'status': 'blocked', 'fraction': 0, 'reference': 'chunk 4,-12'}, 801),
                         (v.NO_ROOM, 0, 'chunk 4,-12'))
        self.assertEqual(v.stand_code({'status': 'steep', 'height': origin(790), 'reference': 7}, 801)[0], v.STEEP)
        self.assertEqual(v.stand_code({'status': 'unsupported'}, 801), (v.NO_FLOOR, 0, None))

    def test_sample_points_are_pixel_centres(self):
        a = np.array([[0, 801, 0], [v.WIDTH + 1, -12, 1]], dtype=np.int32)
        self.assertEqual(v.sample_points(a).tolist(),
                         [[v.WEST + 8, v.NORTH - 8, 801], [v.WEST + 24, v.NORTH - 24, -12]])

    def test_scenery_filter(self):
        for s in ('ex_vivec_b_wb_gap_01', 'Ex_Vivec_C_04', 'ex_vivec_prisonmoon_01', 'ex_v_dock_01'):
            self.assertTrue(v.STRUCTURES.match(s))
        for s in ('ex_vivec_waterfall_01', 'ex_vivec_p_water_01', 'ex_vivec_lp_02'):
            self.assertFalse(v.STRUCTURES.match(s))


if __name__ == '__main__':
    unittest.main()
