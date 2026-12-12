# SPDX-License-Identifier: GPL-3.0-only
"""The prison ship's hold carries its fine dressing (tools/room_map_dressing.py; PRISON-SHIP-DRESSING-LEFT-OUT-69,
WORLD-OBJECT-PARITY-SWEEP-72). The hold is a classic room map of the interior stage, which the CHIM rooms' fine dressing
(tools/chim/room_dressing.py) never reached: up to v0.0.72-dev1 its 79 hooks, hanging baskets, ropes, bones and skulls
were left out by the interior converter's rule. Here: the rooms' method decides (deferred = the hold as before), the
pieces come back in the cell's order and nothing else does (items, markers), the converter's rule stays as it is for
every other room stage, and the interior stage applies it before the export. A synthetic cell, no game data."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]      # src before tools, whatever PYTHONPATH says
                                                              # (the mwad package, not tools/mwad.py: TEST-WORKER-SYSPATH-32)

from mwad.interior import omission_reason, select_geometry  # noqa: E402
import room_map_dressing  # noqa: E402


def ref(number, ident, kind, model):
    return {'number': number, 'id': ident, 'type': kind, 'model': model, 'position': [0., 0., 0.],
            'rotation_radians': [0., 0., 0.], 'scale': 1.}


def cell():
    return {'name': 'Imperial Prison Ship', 'refs': [
        ref(1, 'in_prison_ship', 'STAT', 'i\\In_Prison_Ship.NIF'),
        ref(2, 'furn_de_shack_hook', 'STAT', 'f\\Furn_De_Shack_Hook.NIF'),
        ref(3, 'misc_com_bottle_01', 'MISC', 'm\\Misc_Com_Bottle_01.NIF'),          # a small item: stays out
        ref(4, 'furn_de_rope_03', 'STAT', 'f\\Furn_De_Rope_03.NIF'),
        ref(5, 'furn_bone_skull_01', 'STAT', 'f\\Furn_Bone_Skull_01.NIF'),
        ref(6, 'furn_de_shack_basket_01', 'STAT', 'f\\Furn_De_Shack_Basket_01.NIF'),
        ref(7, 'chargen_ship_trapdoor', 'DOOR', 'd\\Door_Trapdoor.NIF'),
        ref(8, 'NorthMarker', 'STAT', 'Marker_North.nif')]}                         # an editor marker: stays out


class TheHoldCarriesItsFineDressing(unittest.TestCase):
    def test_deferred_keeps_the_hold_as_it_was(self):
        c = cell()
        refs, omitted = select_geometry(c)
        out = room_map_dressing.carry(c, refs, omitted, 'deferred')
        self.assertIs(out[0], refs)
        self.assertIs(out[1], omitted)
        self.assertEqual(out[2], [])
        self.assertEqual([r['number'] for r in refs], [1, 7])

    def test_carried_takes_back_the_pieces_in_the_cells_order(self):
        c = cell()
        refs, omitted = select_geometry(c)
        refs, omitted, carried = room_map_dressing.carry(c, refs, omitted, 'carried')
        self.assertEqual([r['number'] for r in refs], [1, 2, 4, 5, 6, 7])
        self.assertEqual(carried, [2, 4, 5, 6])
        self.assertEqual({o['reference']: o['reason'] for o in omitted},
                         {3: 'small item or actor deferred', 8: 'editor marker'})
        self.assertIs(refs[1], c['refs'][1])      # the cell's own reference, as select_geometry gives it

    def test_the_budget_keeps_the_hold_as_it_was(self):
        """PRISON-SHIP-UPPER-DECK-WORLD-GONE-73: the default carried all 79 pieces from v0.0.72-dev3 on, the upper deck's
        view then needed about 17,000 surfaces of the renderer's 12,288 a frame and the ship's own floors and walls were
        the ones dropped. Until a carried set is measured to fit every view of the hold, budget carries none: this test
        fails on the code of v0.0.72-dev3 to v0.0.73-dev4, which returned [2, 4, 5, 6] here."""
        c = cell()
        refs, omitted = select_geometry(c)
        out = room_map_dressing.carry(c, refs, omitted, 'budget')
        self.assertIs(out[0], refs)
        self.assertIs(out[1], omitted)
        self.assertEqual(out[2], [])
        self.assertEqual([r['number'] for r in refs], [1, 7])

    def test_a_hold_without_fine_dressing_is_unchanged(self):
        c = cell()
        c['refs'] = [r for r in c['refs'] if r['number'] in (1, 3, 7)]
        refs, omitted = select_geometry(c)
        out = room_map_dressing.carry(c, refs, omitted, 'budget')
        self.assertEqual((out[0], out[1], out[2]), (refs, omitted, []))

    def test_the_method_is_the_rooms_own(self):
        """room_dressing_env.room_fine_dressing: --room-fine-dressing (AMIWIND_ROOM_FINE_DRESSING), else the config."""
        for value, carried in (('deferred', []), ('budget', []), ('carried', [2, 4, 5, 6])):
            with self.subTest(value=value), mock.patch.dict(os.environ, {'AMIWIND_ROOM_FINE_DRESSING': value}):
                c = cell()
                self.assertEqual(room_map_dressing.carry(c, *select_geometry(c))[2], carried)
        with mock.patch.dict(os.environ, {'AMIWIND_ROOM_FINE_DRESSING': 'all'}):
            with self.assertRaisesRegex(ValueError, 'deferred, carried or budget'):
                room_map_dressing.carry(cell(), *select_geometry(cell()))

    def test_the_converters_rule_is_unchanged_for_every_other_room_stage(self):
        """The room stages keep leaving the pieces out (the CHIM rooms stage carries them by its own method)."""
        self.assertEqual(omission_reason(ref(2, 'furn_de_shack_hook', 'STAT', 'f\\Furn_De_Shack_Hook.NIF')),
                         room_map_dressing.RULE)
        self.assertEqual(omission_reason(ref(4, 'furn_de_rope_03', 'STAT', 'f\\Furn_De_Rope_03.NIF')),
                         room_map_dressing.RULE)

    def test_the_interior_stage_carries_them_before_the_export(self):
        source = (ROOT / 'tools/prepare_interior.py').read_text(encoding='utf-8')
        self.assertIn('refs,omitted,fine_dressing=carry(cell,refs,omitted,dressing_method)', source)
        self.assertLess(source.index('carry(cell,refs,omitted,dressing_method)'), source.index('export_refs('))
        self.assertLess(source.index('carry(cell,refs,omitted,dressing_method)'), source.index("shell=next("))
        self.assertIn("report['fine_dressing']={'method':dressing_method,'carried':fine_dressing}", source)


if __name__ == '__main__':
    unittest.main()
