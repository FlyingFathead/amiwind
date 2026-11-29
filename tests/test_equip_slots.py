# SPDX-License-Identifier: GPL-3.0-only
"""The original's equipment slot rules in a sequence and the drawn parts of the outfit (tests/aga_equip_slots_test.c;
ROBE-PART-NOT-BAKED-62, EQUIP-ACTION-REGRESSION-62)."""
import os
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


class EquipSlotSequenceTests(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
    def test_slot_sequence_and_drawn_parts(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import NativeSourceTests
        NativeSourceTests.compile_run(self, 'aga_equip_slots_test.c',
                                      [SRC / 'aw_inventory.c', SRC / 'aw_state.c', SRC / 'aw_player_parts.c'],
                                      defines=['AW_INVENTORY_RULES_ONLY'],
                                      cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                              '-Wno-unused-parameter', '-fsanitize=address,undefined',
                                              '-fno-sanitize-recover=all'])

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
    def test_every_route_off_a_slot_tells_the_items_script(self):
        # SCRIPTED-ITEMS-IN-PLAY-70: another item into the slot, the two-handed weapon and the shield, the rings' turn,
        # Unequip and a drop of the last worn copy (both drop lists) tell the item's script (its OnPCEquip back to 0,
        # OpenMW 0.53 InventoryStore::unequipSlot); RemoveItem of the last copy and an unworn copy's drop do not
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import NativeSourceTests
        NativeSourceTests.compile_run(self, 'aga_unequip_script_test.c',
                                      [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c',
                                                         'aw_ledger_drops.c', 'aw_save_codec.c', 'aw_story.c')],
                                      defines=['AW_INVENTORY_RULES_ONLY'],
                                      cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                              '-Wno-unused-parameter', '-fsanitize=address,undefined',
                                              '-fno-sanitize-recover=all'])

    def test_the_engine_sets_the_hook_and_resets_on_pc_equip(self):
        # SCRIPTED-ITEMS-IN-PLAY-70: aw_mwhost.c hands slot_left to the inventory and sets the item's OnPCEquip to 0 on
        # the values its equipping set
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('aw_inventory_slot_left=slot_left;', host)
        body = host[host.index('static void slot_left(aw_state_t *s,const char *id){'):]
        body = body[:body.index('\n}\n')]
        self.assertIn('AW_MwvmLocalSet(key,r.script,r.on,0);', body)
        self.assertIn('s!=&aw_state', body)


if __name__ == '__main__':
    unittest.main()
