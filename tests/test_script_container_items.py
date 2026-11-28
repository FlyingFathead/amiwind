# SPDX-License-Identifier: GPL-3.0-only
"""A script's and the console's AddItem on a placed container reach its contents (CONSOLE-ADDITEM-PLACED-CONTAINER-69).

Fargoth's hiding place is a placed container with no contents in the data (flora_treestump_unique, the hollow
treestump of Seyda Neen); lookoutScript fills it at night: "flora_treestump_unique"->additem "gold_001" 300 and
"pick_journeyman_01" 1 (and Fargoth's ring when he got it back). In the original a container's store answers AddItem,
RemoveItem and GetItemCount however the line names it (OpenMW 0.51 containerextensions.cpp OpAddItem on the reference's
container store; a typed console line runs as a script line on the console's target, mwgui/console.cpp). The script
host took the container route (aw_mwhost.c host_item, CELL-CHANGES-59 slice 3) only for an object of the compiled
file's table (the id form): the console's target (console_begin: a scratch instance on the reference, the target
AW_MWVM_SELF) and a container's own script never reached it, so "flora_treestump_unique"->additem gold_001 300 typed on
the console answered 0 and the stump stayed empty. Now target_reference gives the reference for all three, one rule.

The behaviour runs natively: a synthetic master compiled by the builder's own compiler and writer (a lookout that
fills the stump by its id as lookoutScript does, a stash whose own script adds to itself), the real interpreter, the
real actor table reader, the real container store over a focus file holding both containers with no contents, the
world change list, and aw_mwhost.c's own item call cut out of the file (tests/aga_mwhost_container_test.c).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the console's and the own
script's lines add nothing."""
import os
import re
import shutil
import struct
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
from test_mwscript import record, sub, scpt, cell_exterior  # noqa: E402

STUMP, LOOKOUT, STASH = 479183, 480381, 500      # Morrowind.esm's references of the stump and the lookout's chime
SCRIPTS = {
    # lookoutScript's walkstate 12 lines, then what the stump holds by GetItemCount
    'LookoutTest': '''Begin LookoutTest
short state
short gold
short pick
if ( state == 0 )
    "flora_treestump_unique"->additem "gold_001" 300
    "flora_treestump_unique"->additem "pick_journeyman_01" 1
    set gold to ( "flora_treestump_unique"->GetItemCount "gold_001" )
    set pick to ( "flora_treestump_unique"->GetItemCount "pick_journeyman_01" )
    set state to 1
endif
End''',
    # a container's own script: AddItem with no target
    'StashSelf': '''Begin StashSelf
short done
if ( done == 0 )
    AddItem "gold_001" 5
    set done to 1
endif
End''',
    # the stump's own script as the original's treestumpScript has it, less the journal line
    'StumpUse': '''Begin StumpUse
if ( OnActivate == 0 )
    return
endif
Activate
End''',
}
HEADS = ('static uint32_t target_reference(int instance,int target){',
         'static void folded_item_id(int item,char *out,int capacity){',
         'static int32_t host_item(int instance,int target,int verb,int item,int32_t count){')


def misc(ident, name, value):
    return record('MISC', sub('NAME', ident), sub('FNAM', name), sub('MCDT', bytes(4) + value.to_bytes(4, 'little') +
                                                                    bytes(4)))


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-container-items-'))
    try:
        out = [record('TES3', sub('HEDR', b'\0' * 300))]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
        out += [misc('gold_001', 'Gold', 1),
                record('PROB', sub('NAME', 'pick_journeyman_01'), sub('FNAM', "Journeyman's Lockpick")),
                # organic (FLAG 1) and its own script, as Morrowind.esm's stump; no contents
                record('CONT', sub('NAME', 'flora_treestump_unique'), sub('FNAM', 'Hollow Treestump'),
                       sub('FLAG', (9).to_bytes(4, 'little')), sub('SCRI', 'StumpUse')),
                record('CONT', sub('NAME', 'stash_test'), sub('FNAM', 'Stash'), sub('FLAG', (8).to_bytes(4, 'little')),
                       sub('SCRI', 'StashSelf')),
                record('ACTI', sub('NAME', 'active_lookout_test'), sub('SCRI', 'LookoutTest')),
                # an actor, so the file has its actor table (the item rows are read through it)
                record('CREA', sub('NAME', 'lone_rat'),
                       sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)),
                       sub('FLAG', struct.pack('<I', 0x48)))]
        out.append(cell_exterior(-2, -9, [(STASH, 'stash_test', (16, 0, 0)), (STUMP, 'flora_treestump_unique', (0, 0, 0)),
                                          (LOOKOUT, 'active_lookout_test', (8, 0, 0)), (501, 'lone_rat', (24, 0, 0))]))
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


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ContainerItemsNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        cls.prog, raw = compiled()
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        with tempfile.TemporaryDirectory(prefix='aw-container-items-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            (tmp / 'item_slice.c').write_text('/* cut from aw_mwhost.c by tests/test_script_container_items.py */\n'
                                              + ''.join(function(host, h) for h in HEADS), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_the_three_forms_reach_the_contents')
            NativeSourceTests.compile_run(
                case, 'aga_mwhost_container_test.c',
                [SRC / n for n in ('aw_inventory.c', 'aw_cstrip_rules.c', 'aw_state.c', 'aw_ledger.c',
                                   'aw_ledger_drops.c', 'mathlib.c', 'aw_mwvm.c', 'aw_actorstate.c', 'aw_stats.c')],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(out), str(tmp / 'test.awm'), str(STUMP), str(STASH), str(LOOKOUT),
                           str(cls.prog.actors.item('gold_001'))])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l for l in self.out if l.startswith(head + ' ')), head + ' (none)')

    def test_the_three_forms_reach_the_contents(self):
        self.assertIn('done', self.out)
        # the stump: placed once, no actor record; listed with no contents, as a reference that is no container is not
        self.assertTrue(self.line('stump object').endswith('actor none'), self.out)
        self.assertEqual(self.line('before'), 'before 0 0 -1')
        self.assertEqual(self.line('attached'), 'attached 3')
        # the id form (lookoutScript's own lines): the stash is filled and the script counts it there
        self.assertEqual(self.line('lookout'), 'lookout 1 300 1')
        self.assertEqual(self.line('stump holds'), 'stump holds 2 gold_001=300 pick_journeyman_01=1')
        # a container's own script, no target (before: nothing)
        self.assertEqual(self.line('stash holds'), 'stash holds 1 gold_001=5')
        # the console's line on the stump as its target (before: AddItem answered 0)
        self.assertEqual(self.line('console additem'), 'console additem 307')
        self.assertEqual(self.line('console getitemcount'), 'console getitemcount 307')
        self.assertEqual(self.line('console removeitem'), 'console removeitem 300')
        self.assertEqual(self.line('stump at last holds'), 'stump at last holds 2 gold_001=300 pick_journeyman_01=1')
        # no item notice: a container's change is no gain of the player's
        self.assertTrue(self.line('calls').endswith('notices 0'), self.out)


class ContainerItemsWiringTests(unittest.TestCase):
    def test_one_rule_for_the_container_route(self):
        item = function(code('aw_mwhost.c'), HEADS[2])
        self.assertIn('if(!a && target!=AW_MWVM_PLAYER && aw_ledger_on){', item)
        self.assertIn('uint32_t ref=target_reference(instance,target);', item)
        self.assertNotIn('AW_MwvmObjectReference(target)', item)

    def test_the_console_target_is_a_scratch_instance_handed_to_the_item_call(self):
        host = code('aw_mwhost.c')
        begin = function(host, 'static int console_begin(const char *target,int *instance,int *who,edict_t **edict){')
        self.assertIn('(*instance=AW_MwvmScratch(ref,-1))<0', begin)
        self.assertIn('*who=AW_MWVM_SELF;', begin)
        command = function(host, 'static int console_command(const char *target,int command,const aw_mwcon_line_t *l,'
                                 'char *answer,int capacity){')
        self.assertIn('host_item(k,who,command==AW_MWCON_ADDITEM?1:command==AW_MWCON_REMOVEITEM?2:0,row,n)', command)


if __name__ == '__main__':
    unittest.main()
