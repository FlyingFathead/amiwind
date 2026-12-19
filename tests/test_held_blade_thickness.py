"""HELD-BLADE-EDGE-ON-61: a weapon's item model is at least npc_items.ITEM_MIN_THICKNESS thick along its thinnest axis
(seen edge-on from behind, a held blade of a few tenths of a unit drew no pixel); other items keep their shape.
PICKPROBE-HELD-MODEL-70: a lockpick's or probe's model, held in the right hand in both views, is at least that thick
across its length both ways (the lockpick, 0.34 by 0.19 across, was drawn as the bare hand), and the item model stage
stops on one that is not."""
import os
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))          # ahead of tools/ (tools/mwad.py is a command, src/mwad the package)
import npc_items  # noqa: E402


class HeldBladeThickness(unittest.TestCase):
    def test_thin_axis_spread_about_its_middle(self):
        blade = np.array([[[0, 0, -0.2], [2, 28, 0.27], [-2, 10, 0], [1, -3, 0.1]]], float)   # 28.7 long, 0.47 thick
        out = npc_items.thicken(blade, 1.0)
        extent = out[0].max(axis=0) - out[0].min(axis=0)
        self.assertAlmostEqual(extent[2], 1.0, places=6)
        np.testing.assert_allclose(out[..., :2], blade[..., :2])                     # length and width unchanged
        self.assertAlmostEqual((out[0, :, 2].max() + out[0, :, 2].min()) / 2, 0.035, places=6)   # same middle

    def test_thick_enough_flat_or_off_unchanged(self):
        thick = np.array([[[0, 0, 0], [3, 20, 2]]], float)
        np.testing.assert_array_equal(npc_items.thicken(thick, 1.0), thick)
        card = np.array([[[0, 0, 0], [3, 20, 0]]], float)
        np.testing.assert_array_equal(npc_items.thicken(card, 1.0), card)
        thin = np.array([[[0, 0, 0], [3, 20, 0.3]]], float)
        np.testing.assert_array_equal(npc_items.thicken(thin, 0), thin)

    def test_weapons_only_and_the_switch(self):
        self.assertTrue(npc_items.is_weapon_mesh('w\\W_claymore.nif'))
        self.assertTrue(npc_items.is_weapon_mesh('meshes/w/w_iron_dagger.nif'))
        self.assertFalse(npc_items.is_weapon_mesh('m\\misc_com_plate_01.nif'))
        self.assertFalse(npc_items.is_weapon_mesh('a\\a_steel_shield.nif'))
        old = os.environ.pop(npc_items.ITEM_MIN_THICKNESS_ENV, None)
        try:
            self.assertEqual(npc_items.item_min_thickness(), npc_items.ITEM_MIN_THICKNESS)
            os.environ[npc_items.ITEM_MIN_THICKNESS_ENV] = '0'
            self.assertEqual(npc_items.item_min_thickness(), 0)
            os.environ[npc_items.ITEM_MIN_THICKNESS_ENV] = '9'
            with self.assertRaises(ValueError):
                npc_items.item_min_thickness()
        finally:
            os.environ.pop(npc_items.ITEM_MIN_THICKNESS_ENV, None)
            if old is not None:
                os.environ[npc_items.ITEM_MIN_THICKNESS_ENV] = old


# The apprentice's lockpick as the v0.0.75-dev2 image held it (m/pick_apprentice_01.nif, its item model
# m34fc5d587c988c72.mdl decoded: 0.34 x 5.5 x 0.19 game units): a rod along y, a hooked tip.
PICK = np.array([[[0.0, 0.0, 0.0], [0.34, 0.4, 0.19], [0.17, 5.5, 0.1], [0.3, 5.2, 0.02], [0.05, 2.7, 0.15]]], float)


def stand_in_bake(frames):
    """npc_geometry's assemble and bake as the conversion calls them, for a model of FRAMES (no game data)."""
    from PIL import Image
    skin = Image.new('P', (8, 8))
    faces = np.array([[0, 1, 2], [0, 2, 3], [1, 2, 4]])
    uv = np.array([[0, 0], [7, 0], [7, 7], [0, 7], [3, 3]], float)
    return (lambda assets, appearance, rest, times: ([], [], {}),
            lambda shapes, materials, textures, palette, budget=None: (np.array(frames, float), faces, uv, skin))


class HeldToolModel(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.pop(npc_items.ITEM_MIN_THICKNESS_ENV, None)

    def tearDown(self):
        os.environ.pop(npc_items.ITEM_MIN_THICKNESS_ENV, None)
        if self.old is not None:
            os.environ[npc_items.ITEM_MIN_THICKNESS_ENV] = self.old

    def test_a_rod_is_spread_across_both_ways(self):
        out = npc_items.thicken_section(PICK, 1.0)
        lo, hi = out[0].min(axis=0), out[0].max(axis=0)
        np.testing.assert_allclose(hi - lo, [1.0, 5.5, 1.0], atol=1e-9)
        np.testing.assert_allclose(out[..., 1], PICK[..., 1])                         # its length unchanged
        np.testing.assert_allclose((lo + hi) / 2, [0.17, 2.75, 0.095], atol=1e-9)   # the same middle
        # the blades' rule spreads the thinnest axis alone: the lockpick stays 0.34 across the other way
        blade_rule = npc_items.thicken(PICK, 1.0)
        self.assertAlmostEqual(blade_rule[0, :, 0].max() - blade_rule[0, :, 0].min(), 0.34, places=9)

    def test_thick_enough_flat_or_off_unchanged(self):
        thick = np.array([[[0, 0, 0], [1.5, 20, 2]]], float)
        np.testing.assert_array_equal(npc_items.thicken_section(thick, 1.0), thick)
        card = np.array([[[0, 0, 0], [0.3, 20, 0]]], float)                         # flat: its depth stays 0
        out = npc_items.thicken_section(card, 1.0)
        self.assertAlmostEqual(out[0, :, 0].max() - out[0, :, 0].min(), 1.0, places=9)
        np.testing.assert_array_equal(out[..., 2], card[..., 2])
        np.testing.assert_array_equal(npc_items.thicken_section(PICK, 0), PICK)

    def test_lockpicks_and_probes_are_the_held_tools(self):
        import prepare_item_models as pim
        from prepare_inventory import mesh_key
        items = {'pick_apprentice_01': {'kind': 'LOCK', 'source_model': 'm\\Pick_Apprentice_01.nif'},
                 'probe_apprentice_01': {'kind': 'PROB', 'source_model': 'm\\Probe_Apprentice_01.nif'},
                 'repair_prongs': {'kind': 'REPA', 'source_model': 'm\\Repair_Prongs.nif'},
                 'misc_com_plate_01': {'kind': 'MISC', 'source_model': 'm\\Misc_Com_Plate_01.nif'},
                 'iron dagger': {'kind': 'WEAP', 'source_model': 'w\\W_Iron_Dagger.nif'},
                 'no model': {'kind': 'LOCK', 'source_model': ''}}
        tools = set()
        wanted = pim.catalogue_meshes(items, tools)
        self.assertEqual(len(wanted), 5)
        self.assertEqual(tools, {mesh_key('m\\Pick_Apprentice_01.nif'), mesh_key('m\\Probe_Apprentice_01.nif')})
        self.assertEqual(pim.catalogue_meshes(items), wanted)
        self.assertIs(pim.converter(True), npc_items.held_tool_model)
        self.assertIs(pim.converter(False), npc_items.item_model)

    def test_the_stage_converts_a_tool_mesh_to_the_held_thickness(self):
        # the stage's own conversion (_convert, a pool worker's task) of the lockpick's mesh, its bake stood in
        import npc_geometry
        import prepare_item_models as pim
        key = 'm/pick_apprentice_01.nif'
        saved = npc_geometry.assemble, npc_geometry.bake, dict(pim._STATE)
        npc_geometry.assemble, npc_geometry.bake = stand_in_bake(PICK)
        pim._STATE.clear()
        pim._STATE.update(data='game', nif=None, assets=None)
        try:
            _, raw, _, error = pim._convert(('game', key, 'm\\Pick_Apprentice_01.nif', bytes(768), True))
            _, other, _, _ = pim._convert(('game', key, 'm\\Pick_Apprentice_01.nif', bytes(768), False))
        finally:
            npc_geometry.assemble, npc_geometry.bake = saved[0], saved[1]
            pim._STATE.clear()
            pim._STATE.update(saved[2])
        self.assertIsNone(error)
        # decoded as the engine reads it: 1.0 across both ways, its 5.5 length kept
        np.testing.assert_allclose(pim.model_extent(raw), [1.0, 5.5, 1.0], atol=1e-4)
        self.assertEqual(pim.check_held_tools({key: (raw, 0, None)}, {key}, 1.0), [])
        # the route every mesh took before (an item's conversion): the model the hand held, refused by the stage
        np.testing.assert_allclose(pim.model_extent(other), [0.34, 5.5, 0.19], atol=1e-4)
        thin = pim.check_held_tools({key: (other, 0, None)}, {key}, 1.0)
        self.assertEqual(len(thin), 1)
        self.assertIn('0.34 x 0.19', thin[0])
        # the authored thickness on request (AMIWIND_ITEM_MIN_THICKNESS=0): nothing to check
        self.assertEqual(pim.check_held_tools({key: (other, 0, None)}, {key}, 0), [])
        # a mesh not of a held tool is not judged
        self.assertEqual(pim.check_held_tools({key: (other, 0, None)}, set(), 1.0), [])

    def test_the_extent_reads_the_engines_header(self):
        import prepare_item_models as pim
        from npc_geometry import animated_mdl
        npc_geometry_bake = stand_in_bake(PICK)[1]
        frames, faces, uv, skin = npc_geometry_bake(None, None, None, None)
        raw = pim.squeeze(animated_mdl(frames, faces, uv, skin, names=['item00']))
        np.testing.assert_allclose(pim.model_extent(raw), [0.34, 5.5, 0.19], atol=1e-4)
        self.assertEqual(struct.unpack_from('<3f', raw, 8)[1] * 255, pim.model_extent(raw)[1])
        with self.assertRaises(ValueError):
            pim.model_extent(b'IDP2' + raw[4:])


if __name__ == '__main__':
    unittest.main()
