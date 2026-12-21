# SPDX-License-Identifier: GPL-3.0-only
"""dbg inventory repair (REPAIR-ALL-WORD-75; docs/FS-UAE-DEVELOPMENT.md "Repairing by script"): every damaged weapon
and armour piece repaired with the player's own tools through the inventory window and the repair list, as played.
The rules over a stand-in that can break every rule (tests/aga_repairall_test.c), the rules and the engine side over the
engine's own repair window, list box, window keys and levelling rules (tests/aga_repairall_game_test.c), and the wear,
Shield, repair and smith's price numbers worked by hand on the unmodified rules (tests/aga_wear_shield_test.c); then the
source contracts: the word presses keys and reads, and never repairs, spends, trains or sets anything itself."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src first (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def code(name):
    """SRC/NAME without its comments."""
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RepairAllNativeTests(unittest.TestCase):
    def test_the_rules_over_a_stand_in_that_can_break_them(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_repairall_test.c', [SRC / 'aw_repairall_rules.c'],
                                               cflags=['-Wall', '-Wextra', *UBSAN])

    def test_the_word_over_the_engines_repair_window(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run(
            'aga_repairall_game_test.c',
            [SRC / 'aw_repairall.c', SRC / 'aw_repairall_rules.c', SRC / 'aw_winkeys_rules.c', SRC / 'aw_listbox_rules.c',
             SRC / 'aw_levelup_rules.c', SRC / 'aw_security_rules.c'], cflags=UBSAN)

    def test_wear_shield_repair_and_the_smiths_price_by_hand(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_wear_shield_test.c',
                                               [SRC / 'aw_combat_rules.c', SRC / 'aw_security_rules.c', SRC / 'aw_dial.c'],
                                               standard='gnu99', cflags=UBSAN)


class RepairAllSourceTests(unittest.TestCase):
    def test_the_word_presses_keys_and_reads_only(self):
        glue = code('aw_repairall.c')
        # every key through Key_Event, as the keyboard gives it; the tool's use through the inventory window's keys
        self.assertIn('static void key(int k){Key_Event(k,true);Key_Event(k,false);}', glue)
        self.assertIn('AW_WinKeysRun(AW_WINKEYS_REPAIR,id,1,NULL)', glue)
        # nothing repaired, spent, trained, given, set or opened by the word itself
        for call in ('AW_MwscriptMendCopy', 'AW_MwscriptMend', 'AW_InventorySetCondition', 'AW_InventorySlotSetCondition',
                     'AW_ItemAdd', 'AW_ItemInstRemove', 'AW_LevelupUse', 'AW_LevelupSkillUsed', 'AW_StateSet',
                     'AW_ListBoxOpen', 'AW_ListBoxRows', 'AW_CombatEquipmentStore', 'aw_worldui_use', 'aw_inventory_use'):
            self.assertIsNone(re.search(r'\b%s\s*\(' % call, glue), call)
        # a fight is no reason to refuse (OpenMW 0.53's repair window and rule check for none)
        self.assertNotIn('AW_PlayerInCombat', glue)
        rules = code('aw_repairall_rules.c')
        self.assertEqual(sorted(re.findall(r'#include\s+[<"]([^>"]+)[>"]', rules)),
                         ['aw_repairall.h', 'stdarg.h', 'stdio.h', 'string.h'])   # the rules alone, host-tested

    def test_the_tool_row_by_its_record_id_and_the_route(self):
        rules = code('aw_winkeys_rules.c')
        branch = rules[rules.index('if(what==AW_WINKEYS_REPAIR){', rules.index('AW_WinKeysInventory(')):]
        self.assertLess(branch.index('if(!same(raw,item)){'), branch.index('w->press(w->ctx,AW_WINKEYS_KEY_USE);'))
        self.assertIn('if(a.what==AW_WINKEYS_REPAIR){(void)AW_RepairAllRun();return;}', code('aw_winkeys.c'))
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_winkeys_rules.c aw_winkeys.c aw_repairall_rules.c aw_repairall.c', make)
        # the repair list's reads for the word: read, never set
        security = code('aw_security.c')
        for name in ('int AW_SecurityRepairListRows(', 'int AW_SecurityRepairListRow(', 'void AW_SecurityRepairCounts(',
                     'int AW_SecurityRepairLast(', 'int AW_SecurityRepairPoints('):
            self.assertIn(name, security)
        self.assertIn('repair_last_roll=r;repair_last_chance=chance;', security)

    def test_the_docs_name_the_word(self):
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Repairing by script', dev)
        self.assertIn('- [Repairing by script](#repairing-by-script)', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| Repairing by script ([Repairing by script](../FS-UAE-DEVELOPMENT.md#repairing-by-script)) | '
                      '`dbg inventory repair` |', cost)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg inventory repair` | - |', page)


if __name__ == '__main__':
    unittest.main()
