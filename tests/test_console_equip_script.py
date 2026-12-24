# SPDX-License-Identifier: GPL-3.0-only
"""The console's Equip runs the item's script around the equipping (CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66).

In the original the player's Equip is the inventory window's use of the item (OpenMW 0.51
mwscript/containerextensions.cpp OpEquip calls WindowManager::useItem with force set; mwgui/inventorywindow.cpp useItem):
a script whose PCSkipEquip is 1 takes the equipping (its OnPCEquip set to 1, nothing worn); otherwise its OnPCEquip is
set to 0, the item is worn with its up sound, and its OnPCEquip is set to 1. The endgame needs it: Wraithguard's script
sets the global wraithguardEquipped only from its OnPCEquip, and Sunder and Keening hurt a bearer without it. The
console line "player->equip ITEM" wore the item alone, so the global stayed 0 while the window's own route set it.

The behaviour runs natively: a synthetic master compiled by the builder's own compiler and writer (a gauntlet whose
script sets a global from its OnPCEquip, as Wraithguard's does; a helmet whose script takes its equipping by
PCSkipEquip; a plain pair of boots), the real interpreter, the real inventory rules, and aw_mwhost.c's own code cut out
of the file: the console line's Equip case, the equip phases and the carried items' tick (tests/aga_console_equip_test.c).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the global stays 0."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, cell_exterior  # noqa: E402

SCRIPTS = {
    # wraithguardScript's form: the global follows the item's OnPCEquip
    'WraithTest': '''Begin WraithTest
short OnPCEquip
if ( OnPCEquip == 1 )
    set WraithWorn to 1
else
    set WraithWorn to 0
endif
End''',
    # a script that takes its item's equipping (its PCSkipEquip 1): it is asked by OnPCEquip, nothing is worn
    'SealedTest': '''Begin SealedTest
short OnPCEquip
short PCSkipEquip
if ( OnPCEquip == 1 )
    set SealedAsked to 1
    set OnPCEquip to 0
endif
End''',
}
# the code cut out of aw_mwhost.c: the carried items and the equip phases (from the CARRIED_ITEMS define to the end of
# equip_script, its own block with every helper it calls), and the console line's Equip case, to the next case
CARRIED = ('#define CARRIED_ITEMS 16\n', 'static int equip_script(const aw_inventory_item_t *it,int phase){')
SAME_ID = 'static int same_id(const char *a,const char *b){'
CASE = ('    case AW_MWCON_EQUIP:{', '    case AW_MWCON_ADDSPELL:')


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-console-equip-'))
    try:
        out = [record('TES3', sub('HEDR', b'\0' * 300))]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
        out += [glob('WraithWorn', 's', 0), glob('SealedAsked', 's', 0),
                record('ARMO', sub('NAME', 'wraith_test'), sub('FNAM', 'Gauntlet'), sub('SCRI', 'WraithTest')),
                record('ARMO', sub('NAME', 'sealed_test'), sub('FNAM', 'Helmet'), sub('SCRI', 'SealedTest')),
                record('ARMO', sub('NAME', 'plain_test'), sub('FNAM', 'Boots')),
                record('ACTI', sub('NAME', 'marker_test'))]
        out.append(cell_exterior(0, 0, [(301, 'marker_test', (0, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return prog, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def between(text, head, tail):
    """From HEAD (included) to TAIL (left out)."""
    at = text.index(head)
    return text[at:text.index(tail, at)]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def equip_slice(host):
    carried = host[host.index(CARRIED[0]):]
    carried = carried[:len(function(carried, CARRIED[1])) + carried.index(CARRIED[1])]
    case = between(host, *CASE)
    return ('/* cut from aw_mwhost.c by tests/test_console_equip_script.py */\n' + function(host, SAME_ID) + carried +
            'static void console_equip_case(int who,const aw_mwcon_line_t *l,char *answer,int capacity){\n'
            '    const char *name="equip";\n    switch(AW_MWCON_EQUIP){\n' + case + '    default:break;\n    }\n}\n')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ConsoleEquipNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        cls.prog, raw = compiled()
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        with tempfile.TemporaryDirectory(prefix='aw-console-equip-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            (tmp / 'equip_slice.c').write_text(equip_slice(host), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_the_console_equip_tells_the_items_script')
            NativeSourceTests.compile_run(
                case, 'aga_console_equip_test.c',
                [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'aw_save_codec.c',
                                   'aw_story.c', 'mathlib.c', 'aw_mwvm.c')],
                defines=['AW_INVENTORY_RULES_ONLY'],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-Wno-unused-variable',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all'],
                arguments=[str(out), str(tmp / 'test.awm'), str(cls.prog.globals.index['wraithworn']),
                           str(cls.prog.globals.index['sealedasked'])])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l for l in self.out if l.startswith(head + ' ')), head + ' (none)')

    def test_the_console_equip_tells_the_items_script(self):
        self.assertIn('done', self.out)
        # the compiler's EQUP rows: the gauntlet's OnPCEquip, the helmet's OnPCEquip and PCSkipEquip
        self.assertEqual(self.line('row wraith'), 'row wraith 0 -1')
        self.assertEqual(self.line('row sealed'), 'row sealed 0 1')
        self.assertEqual(self.line('before'), 'before 0 0')
        # player->equip wraith_test: worn, its script told: the global 1 (before the change: 0), with the item's up
        # sound and the fight sheet kept and read again around it, as the window's E
        self.assertEqual(self.line('answer-wraith'), 'answer-wraith []')
        self.assertEqual(self.line('wraith'), 'wraith 1 1 sound Item Armor Heavy Up 1 expected Item Armor Heavy Up '
                                              'sheet 1 1')
        self.assertEqual(self.line('again'), 'again 1 1')
        # the script takes the helmet's equipping: nothing worn, the script asked (OnPCEquip 1), no sound
        self.assertEqual(self.line('answer-sealed'),
                         'answer-sealed [equip: sealed_test taken by its script (PCSkipEquip): nothing worn.]')
        self.assertEqual(self.line('sealed'), 'sealed 1 0 sounds 0')
        # an item without a script is worn as before; refusals wear nothing
        self.assertEqual(self.line('plain'), 'plain [] 1')
        self.assertEqual(self.line('uncarried'),
                         'uncarried [equip: plain_test not equipped (no such item, or not carried).] 0')
        self.assertEqual(self.line('unknown'),
                         'unknown [equip: no_such_item not equipped (no such item, or not carried).]')
        self.assertEqual(self.line('other'), 'other [equip: the player only for now.]')


class ConsoleEquipWiringTests(unittest.TestCase):
    def test_the_console_case_runs_the_equip_phases_in_the_windows_order(self):
        case = between(code('aw_mwhost.c'), *CASE)
        order = ['equip_script(&it,0)', 'AW_InventoryItemSound(&it,1)', 'AW_CombatEquipmentStore();',
                 'AW_InventoryEquip(&aw_state,&it)', 'equip_script(&it,1);', 'AW_CombatEquipmentChanged();',
                 'ui_sound(sound);']
        at = [case.find(o) for o in order]
        self.assertNotIn(-1, at, case)
        self.assertEqual(at, sorted(at), case)


if __name__ == '__main__':
    unittest.main()
