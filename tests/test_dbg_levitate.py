# SPDX-License-Identifier: GPL-3.0-only
"""dbg levitate (DBG-LEVITATE-73): the player's own Levitate effect, on until it is switched off.

The effect pool natively (the real aw_effects.c): the debug entry is a constant Levitate of its own source that the
clock, a Dispel and the purge of temporary effects leave on, that a removal by its source takes, that is never saved
(a load brings back the spell's Levitate, not the debug one, and moves the pool's generation, which ends the command)
and that a reset ends; the lookup the command makes each frame finds it without a copy of the list. The engine's
wiring here: the command and its New Game reset are registered, the scripts' levitation switch is read and never
written, the effect is put back after a removal, the one test a frame while off, the HUD's effect row names it, the
debug help row and its page, the docs."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import console_commands_doc as doc  # noqa: E402

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
int AW_EffectsHasFrom(uint32_t owner,int effect,int source);
static int roll(void){return 0;}
static int is_spell(int source){(void)source;return 1;}
#define P AW_ACTOR_PLAYER_REF
#define LEV AW_EFFECT_LEVITATE
static float lev(void){return AW_EffectsMagnitude(P,LEV,AW_EFFECT_NO_ARG);}
static int debug_on(void){return AW_EffectsHasFrom(P,LEV,AW_EFFECT_SOURCE_DEBUG);}
int main(void){
    static aw_actor_t p;static unsigned char block[4096];int i,n,gone=0;unsigned long g;
    memset(&p,0,sizeof(p));p.reference=P;
    AW_EffectsReset();
    i=AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,10,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_DEBUG);
    printf("land %d %d\n",i,AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,5,30,7));
    printf("now %.1f %d %d\n",lev(),debug_on(),AW_EffectsHasFrom(P,LEV,7));
    for(i=0;i<60;i++)AW_EffectsTick(&p,1.0f);
    printf("clock %.1f %d %d\n",lev(),debug_on(),AW_EffectsHasFrom(P,LEV,7));
    AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,5,30,7);
    n=AW_EffectsDispel(&p,100,-1,roll,is_spell,&gone);
    printf("dispel %d %.1f %d\n",n,lev(),debug_on());
    AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,5,30,7);
    n=AW_EffectsPurgeTemporary(&p);
    printf("purge %d %.1f %d\n",n,lev(),debug_on());
    AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,5,30,7);
    n=AW_EffectsExport(block,sizeof(block));g=AW_EffectsGeneration();
    n=AW_EffectsImport(block,n)>0;   /* each call apart: the order of a call's arguments is not C's to keep */
    printf("load %d %.1f %d %d\n",n,lev(),debug_on(),AW_EffectsGeneration()!=g);
    AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,10,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_DEBUG);
    n=AW_EffectsRemoveSource(&p,AW_EFFECT_SOURCE_DEBUG);
    printf("off %d %.1f %d\n",n,lev(),debug_on());
    AW_EffectsLand(&p,LEV,AW_EFFECT_NO_ARG,10,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_DEBUG);g=AW_EffectsGeneration();
    AW_EffectsReset();
    printf("reset %.1f %d %d\n",lev(),debug_on(),AW_EffectsGeneration()!=g);
    return 0;
}
'''


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EffectPool(unittest.TestCase):
    def test_the_debug_entry_stays_until_its_source_goes_and_is_never_saved(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-dbglev-'))
        try:
            (tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(SRC), str(tmp / 'h.c'),
                                    str(SRC / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(out, [
            'land 1 1',
            'now 15.0 1 1',          # the debug 10 and a spell's 5: one Levitate of 15, as two casts add up
            'clock 10.0 1 0',        # a minute of the clock: the spell's 30 s ended, the debug one has no clock
            'dispel 1 10.0 1',       # a Dispel of 100 takes the spell, never the debug entry
            'purge 1 10.0 1',        # nor the purge of temporary effects (a change of form)
            'load 1 5.0 0 1',        # saved and loaded: the spell's 5 back, no debug entry, the generation moved
            'off 1 5.0 0',           # dbg levitate off: its source goes, the spell's stays
            'reset 0.0 0 1',         # New Game
        ])


class Command(unittest.TestCase):
    def setUp(self):
        self.move = code('aw_move.c')
        self.bare = uncommented(self.move)

    def test_registered_with_its_new_game_reset(self):
        init = function(self.bare, 'void AW_MoveInit(void) {')
        self.assertIn('Cmd_AddCommand("aw_levitate",levitate_command);', init)
        self.assertIn('AW_ResetRegister("debug levitate (dbg levitate)",debug_levitate_reset,debug_levitate_digest);', init)
        engine = ''.join(f.read_text(encoding='latin-1') for f in sorted(SRC.rglob('*.c')))
        self.assertEqual(engine.count('Cmd_AddCommand("aw_levitate"'), 1)

    def test_flies_where_the_scripts_disable_it_and_never_writes_their_switch(self):
        self.assertIn('static int levitation_allowed(void) {return AW_ControlAllowed(AW_CONTROL_LEVITATION) || '
                      'dbg_lev.on;}', self.bare)
        self.assertIn('return rules_on(p) && levitation_allowed() &&', self.bare)
        self.assertIn('in->levitation_enabled=levitation_allowed();', self.bare)
        # the switch is read in three places: levitation_allowed, the spells' removal where it is off, the status line
        self.assertEqual(self.bare.count('AW_ControlAllowed(AW_CONTROL_LEVITATION)'), 3)
        start = self.bare.index('static int debug_levitate_entry(void) {')
        block = self.bare[start:self.bare.index('void AW_MoveInit(void)')]
        for word in ('AW_ControlSet(', 'AW_CONTROL_LEVITATION,', 'AW_EffectsEnd(', 'S_StartSound', 'SV_StartSound',
                     'S_LocalSound', 'Cvar_Set'):
            self.assertNotIn(word, block, word)
        # a spell's Levitate is still taken off where the scripts disable it; the debug entry is put back at once
        forbidden = function(self.bare, 'static void levitation_forbidden(')
        self.assertIn('>(dbg_lev.on?dbg_lev.magnitude:0)', forbidden)
        self.assertIn('if(dbg_lev.on)debug_levitate_land();', forbidden)

    def test_one_test_a_frame_while_off_and_the_entry_kept(self):
        after = function(self.bare, 'static void after(')
        self.assertEqual(after.count('dbg_lev'), 1)
        self.assertIn('if(dbg_lev.on)debug_levitate_keep();', after)
        keep = function(self.bare, 'static void debug_levitate_keep(void) {')
        self.assertIn('AW_EffectsGeneration()!=dbg_lev.generation', keep)
        self.assertIn('!debug_levitate_entry() && !debug_levitate_land()', keep)
        self.assertIn('AW_EffectsHasFrom(AW_ACTOR_PLAYER_REF,AW_EFFECT_LEVITATE,AW_EFFECT_SOURCE_DEBUG)', self.bare)
        land = function(self.bare, 'static int debug_levitate_land(void) {')
        self.assertIn('AW_EffectsLand(a,AW_EFFECT_LEVITATE,AW_EFFECT_NO_ARG,dbg_lev.magnitude,AW_EFFECT_CONSTANT,'
                      'AW_EFFECT_SOURCE_DEBUG)', land)

    def test_never_saved_and_named_as_the_debug_command(self):
        effects = uncommented(code('aw_effects.c'))
        export = function(effects, 'int AW_EffectsExport(')
        self.assertEqual(export.count('AW_EFFECT_SOURCE_DEBUG'), 2)   # not counted, not written
        fxrow = uncommented(code('aw_fxrow.c'))
        self.assertIn('if(fx[i].source==AW_EFFECT_SOURCE_DEBUG){e->from=AW_FX_FROM_DEBUG;', fxrow)
        self.assertIn('"debug command"', uncommented(code('aw_fxrow_rules.c')))
        # the debug source sits apart from the spells, the items and the worn slots
        header = code('aw_effects.h')
        values = {k: int(v, 16) for k, v in re.findall(r'#define (AW_EFFECT_SOURCE_\w+|AW_EFFECT_NO_SOURCE) (0x[0-9A-F]+)',
                                                         header)}
        self.assertEqual(values['AW_EFFECT_SOURCE_DEBUG'], 0xFFFD)
        self.assertEqual(len(set(values.values())), len(values))
        self.assertLess(values['AW_EFFECT_SOURCE_CONSTANT'], values['AW_EFFECT_SOURCE_DEBUG'])

    def test_help_row_page_and_docs(self):
        rows = doc.entries(doc.CATALOGUE.read_text(encoding='utf-8'))
        row = [r for r in rows if r[1] == 'levitate']
        self.assertEqual(len(row), 1)
        group, _, handler, help_text = row[0]
        self.assertEqual((group, handler), ('WORLD / TRAVEL', 'aw_levitate'))
        for words in ('on [MAGNITUDE] / off', 'no argument toggles', 'not saved', 'one test a frame while off'):
            self.assertIn(words, help_text)
        self.assertIn('`dbg levitate`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('**`dbg levitate`**', (ROOT / 'docs' / 'PLAYER_MOVEMENT.md').read_text(encoding='utf-8'))
        self.assertIn('`dbg levitate`', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))
        self.assertIn('debug levitate (dbg levitate)', (ROOT / 'docs' / 'GAME_STATE_RESET.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
