# SPDX-License-Identifier: GPL-3.0-only
"""A save keeps what the original's save keeps (SAVE-STATE-PARITY-73; docs/SAVEGAME_PLAN.md "The selected spell, the
powers used, the breath and a stored copy's own state").

Three things OpenMW 0.53 writes into its save that the engine kept for the session only:
  - the selected spell (components/esm3/spellstate.cpp save 96-109, SLCT; mwgui/windowmanagerimp.cpp 2093-2098,
    REC_ASPL): a load kept the session's selection, a row of another character's list (SAVE-SELECTED-SPELL-NOT-KEPT-77);
  - the powers used and the game time of each use (spellstate.cpp USED/TIME; mwmechanics/spells.cpp canUsePower
    200-205: ready 24 game hours after the last use): every power was ready again after a load, and New Game reset
    none (POWER-COOLDOWN-NOT-SAVED-66);
  - the breath left under water (components/esm3/npcstats.cpp 214-215, DRTI): a load gave a full breath.
All three are kept as the world change list's named facts (no save section of their own, so an older save, which has
none, loads as a new game has them). Natively: the real selection and load of aw_cast.c on a fact store, the rules of
aw_cast_rules.c and aw_breath_rules.c (tests/aga_save_state_parity_test.c); the engine glue in the source."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
# src before tools (TEST-WORKER-SYSPATH-32)
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SaveStateParityNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            exe = tmp / 'save-state-parity'
            built = subprocess.run(['cc', '-std=gnu89', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp), '-I' + str(SRC),
                                    str(ROOT / 'tests/aga_save_state_parity_test.c'), str(SRC / 'aw_cast.c'),
                                    str(SRC / 'aw_cast_rules.c'), str(SRC / 'aw_breath_rules.c'),
                                    str(ROOT / 'tests/aga_hook_stubs.c'), str(SRC / 'aw_format.c'), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            assert built.returncode == 0, built.stdout + built.stderr
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, run.stdout + run.stderr
            cls.out = run.stdout

    def line(self, key):
        return next(l for l in self.out.splitlines() if l.startswith(key + ':') or l.startswith(key + ' '))

    def test_the_selection_is_kept_by_record_id(self):
        self.assertEqual(self.line('select mark'), 'select mark: selected row 1; castsel 1 castselid mark')
        self.assertEqual(self.line('select the power'), 'select the power: selected row 2; castsel 1 castselid wombburn')
        self.assertEqual(self.line('select made 1'), 'select made 1: selected made 1; castsel 2 castselid -')
        self.assertEqual(self.line('select none'), 'select none: selected none -1; castsel 0 castselid -')

    def test_a_load_selects_the_saved_spell_in_another_builds_row(self):
        # the save names mark; this build has it at row 3: the load selects row 3, never the saved row
        self.assertEqual(self.line('load mark, another build'),
                         'load mark, another build: selected row 3; castsel 1 castselid mark')
        self.assertEqual(self.line('load made 1'), 'load made 1: selected made 1; castsel 2 castselid -')

    def test_a_load_never_keeps_the_sessions_selection(self):
        # a spell the loaded character does not know, an older save without the facts, damaged facts: none selected
        self.assertEqual(self.line('load mark, not known'), 'load mark, not known: selected none -1; castsel 0 castselid -')
        self.assertEqual(self.line('load an older save'), 'load an older save: selected none -1; castsel 0 castselid -')
        self.assertEqual(self.line('load damaged'), 'load damaged: selected none -1; castsel 0 castselid -')

    def test_a_used_power_stays_used_through_the_load(self):
        self.assertEqual(self.line('power kept through load'), 'power kept through load: yes at 1120403456')   # 100.0f

    def test_the_power_rules(self):
        # canUsePower: ready again when the last use + 24 game hours <= now; another power is not held by it
        self.assertEqual(self.line('power ready'), 'power ready 123.9 0 124 1 other 1')
        # a ninth power takes the oldest use's slot (the power used at 130 game hours), never a newer one
        self.assertEqual(self.line('ninth power'), 'ninth power: wombburn ready, first other used, last other used')

    def test_the_facts_round_trip_and_damage_reads_as_none(self):
        self.assertEqual(self.line('round trip'), 'round trip 1 same 1')
        self.assertEqual(self.line('older save'), 'older save 0')
        self.assertEqual(self.line('one power twice'), 'one power twice -1 kind 0')
        self.assertEqual(self.line('negative hours'), 'negative hours -1')
        self.assertEqual(self.line('nan hours'), 'nan hours -1')
        self.assertEqual(self.line('spell without id'), 'spell without id -1')
        self.assertEqual(self.line('names'), 'names amiwind:castsel amiwind:power0 amiwind:powerat7 []')

    def test_the_breath_left_as_its_fact(self):
        # tenths of a second plus 1; a full breath (unset, or at the hold) is no fact
        self.assertEqual(self.line('breath'), 'breath 3.26 34 full -1 0 at hold 0 zero 1')
        self.assertEqual(self.line('back'), 'back 34 3.3 1 0.0 0 -1.0 -5 -1.0 1000 20.0')

    def test_selecting_a_spell_clears_the_magic_item(self):
        self.assertEqual(self.line('magic cleared'), 'magic cleared 1')


class ContainerOwnStateTests(unittest.TestCase):
    """CONTAINER-ITEM-OWN-STATE-LOST-72: a copy put into a container keeps its own condition and charge there (OpenMW
    0.53 components/esm3/containerstate.hpp 13-26 and cellref.cpp save 205-223: each stored item keeps its INTV
    condition and XCHG charge); the world change list's tenth form (tests/aga_ledger_cstate_test.c)."""

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
    def test_the_states_through_the_list_and_its_saved_form(self):
        from test_aga_native_source import NativeSourceTests
        NativeSourceTests.compile_run(self, 'aga_ledger_cstate_test.c', [SRC / 'aw_ledger.c'],
                                      cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                              '-Wno-unused-parameter', '-fsanitize=undefined,address',
                                              '-fno-sanitize-recover=all'])

    def test_a_put_keeps_the_leaving_copies_states_and_a_take_gives_them_back(self):
        inv = code('aw_inventory.c')
        put = re.sub(r'\s+', '', body(inv, 'int AW_ContainerPut(unsigned reference,const char *id,int count,const char **why){'))
        # before the copies leave: AW_ItemAdd clears the kind's marks with its last copy
        self.assertLess(put.index('cstate_put(reference,item.id,count);'), put.index('AW_ItemAdd(&aw_state,item.id,-count);'))
        take = re.sub(r'\s+', '', body(inv, 'int AW_ContainerTake(unsigned reference,const char *id,int count,int owned,'))
        self.assertIn('cstate_taking=1;moved=AW_ContainerChange(reference,item.id,-count,owned);cstate_taking=0;', take)
        self.assertLess(take.index('carried=AW_StateGet(&aw_state,AW_ITEM,item.id);'), take.index('AW_ItemAdd(&aw_state,item.id,count)'))
        self.assertIn('cstate_take(reference,item.id,carried,moved);', take)
        change = re.sub(r'\s+', '', body(inv, 'int AW_ContainerChange(unsigned reference,const char *id,int count,int owner_mark){'))
        self.assertIn('if(count<0&&!cstate_taking)(void)AW_LedgerCStateTrim(&aw_ledger,reference,id,have+count);', change)
        # the plain copies leave first, then the instances from the last (aw_state.c inst_trim's order)
        state = code('aw_state.c')
        self.assertIn('the instances past that go, the last first (the plain copies went first)',
                      (SRC / 'aw_state.c').read_text(encoding='utf-8'))
        self.assertIn('for(i=s->items.inst_count-1;i>=0 && AW_ItemInstCopies(s,row)>now;i--)', state)
        cput = re.sub(r'\s+', '', body(inv, 'static void cstate_put(unsigned reference,const char *id,int count){'))
        self.assertIn('n=AW_ItemPlain(&aw_state,row);', cput)
        self.assertIn('for(i=AW_ItemInstCount(&aw_state)-1;i>=0&&count>0;i--)', cput)

    def test_the_dump_shows_them_and_a_refill_drops_them(self):
        cmd = code('aw_savecmd.c')
        self.assertIn('"cstate:%lu:%.60s:%d"', cmd)
        sys.path.insert(0, str(ROOT / 'tools'))
        import save_equivalence
        self.assertEqual(save_equivalence.FORMS['objects']['cstate'], ('count', 'flags', 'cond', 'charge'))
        drop = re.sub(r'\s+', '', body(code('aw_ledger.c'), 'int AW_LedgerContentDrop(aw_ledger_t *l,uint32_t key){'))
        self.assertIn('cstate_drop_key(l,key);', drop)


class SaveStateParitySourceTests(unittest.TestCase):
    def test_the_load_takes_them_back_after_the_list_is_the_sessions(self):
        spawn = re.sub(r'\s+', '', body(code('aw_save.c'), 'void AW_SaveSpawn(void)'))
        markers = spawn.index('if(aw_save_markers_loaded)aw_save_markers_loaded();')
        self.assertGreater(spawn.index('if(aw_save_cast_loaded)aw_save_cast_loaded();'), markers)
        self.assertGreater(spawn.index('if(aw_save_breath_loaded)aw_save_breath_loaded();'), markers)
        self.assertGreater(markers, spawn.index('AW_LedgerMove(&aw_ledger,&pending_ledger);'))
        self.assertGreater(markers, spawn.index('if(aw_save_actors_import)aw_save_actors_import('))
        codec = code('aw_save_codec.c')
        self.assertIn('void (*aw_save_cast_loaded)(void);', codec)
        self.assertIn('void (*aw_save_breath_loaded)(void);', codec)

    def test_the_hooks_are_set_at_the_start_up(self):
        # AW_CastFrame runs with a game only: the first load after the start-up must have the hook already
        self.assertIn('aw_save_cast_loaded=AW_CastLoaded;', body(code('aw_magic.c'), 'void AW_MagicInit(void) {'))
        breath = code('aw_breath.c')
        self.assertIn('aw_save_breath_loaded=breath_loaded;', body(breath, 'void AW_BreathInit(void) {'))
        physics = re.sub(r'\s+', '', body(breath, 'void AW_BreathPhysics(void) {'))
        self.assertLess(physics.index('breath_player();'), physics.index('breath_keep();'))

    def test_the_powers_are_kept_by_record_id(self):
        cast = code('aw_cast.c')
        self.assertNotIn('powers[', cast)
        self.assertIn('static int power_ready(int row){return AW_CastKeepPowerReady(&keep,power_hash(row),'
                      'AW_LedgerGameHours());}', cast)
        self.assertIn('static void power_used(int row){AW_CastKeepPowerUse(&keep,power_hash(row),AW_LedgerGameHours());'
                      'keep_store();}', cast)
        self.assertIn('keep_store();', body(cast, 'void AW_CastSelect(int kind,int index){'))

    def test_new_game_selects_nothing_and_uses_no_power(self):
        reset = re.sub(r'\s+', '', body(code('aw_cast.c'), 'static void ready_reset(int new_game){'))
        self.assertIn('sel_kind=-1;sel_index=-1;memset(&spell,0,sizeof(spell));memset(&keep,0,sizeof(keep));keep_store();',
                      reset)
        self.assertIn('breath_fact=0;', code('aw_breath.c')[code('aw_breath.c').index('static void reset_breath('):][:200])


if __name__ == '__main__':
    unittest.main()
