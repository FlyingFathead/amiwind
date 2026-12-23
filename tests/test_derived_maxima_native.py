# SPDX-License-Identifier: GPL-3.0-only
"""MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68: the magicka and fatigue maxima follow the modified attributes.

Found in the main quest ladder (rung 16, Juno Burial): an ancestor wraith's arrow damaged the player's Agility to 0 and
the fatigue maximum stayed 180; five Restore Agility potions brought Agility back to 32 and the maximum still did not
move. The original works both maxima out again on every change of the attributes they come from (OpenMW 0.51
creaturestats.cpp setAttribute 131-155 and recalculateMagicka 397-417): the fatigue maximum is Strength + Willpower +
Agility + Endurance, the magicka maximum the factor x Intelligence, each modified (base + fortify - damage), each current
kept at its share of the maximum before.

The real aw_effects.c moves the player's record (the Damage, Drain, Restore and Fortify a spell, a potion or an arrow
lands), and the real aw_levelup_rules.c AW_LevelupSheetStore takes the record back onto the sheet, as aw_mwhost.c
player_store does after every one of them (and after a script's SetAgility, ModIntelligence and the rest), with the
running Fortify Magicka and Fortify Fatigue counted as player_store counts them. Fails on the store before the fix
(the maxima copied from the record unchanged: 162 after the Damage, and after the Restore).
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_levelup.h"
static aw_character_t c;
static aw_actor_t p;
/* the player's record from the sheet, as aw_mwhost.c player_record makes it */
static void record(void){
    int i;
    memset(&p,0,sizeof(p));p.reference=AW_ACTOR_PLAYER_REF;
    for(i=0;i<8;i++){p.attr_base[i]=c.attributes[i];p.attr_mod[i]=(short)(c.modifiers[i]-c.damage[i]);
                     AW_EffectsPlayerDamage()[i]=c.damage[i];}   /* its damage apart (PLAYER-FORTIFY-END-AS-DAMAGE-61) */
    for(i=0;i<3;i++){p.dyn_base[i]=c.maximum[i];p.dyn_cur[i]=c.current[i];}
}
/* its changes back onto the sheet as aw_mwhost.c player_store hands them: the running Fortify Magicka and Fatigue */
static int store(void){
    float extra[2];
    extra[0]=AW_EffectsMagnitude(p.reference,AW_LEVELUP_FORTIFY_MAGICKA,AW_EFFECT_NO_ARG);
    extra[1]=AW_EffectsMagnitude(p.reference,AW_LEVELUP_FORTIFY_FATIGUE,AW_EFFECT_NO_ARG);
    return AW_LevelupSheetStore(&c,p.attr_base,p.attr_mod,p.dyn_base,p.dyn_cur,1.5f,extra,AW_EffectsPlayerDamage());
}
static void say(const char *what,int moved){
    printf("%s: moved %d agility %d intelligence %d fatigue %.1f of %.1f magicka %.1f of %.1f record %.1f of %.1f\n",
           what,moved,c.attributes[3]+c.modifiers[3]-c.damage[3],c.attributes[1]+c.modifiers[1]-c.damage[1],
           c.current[2],c.maximum[2],c.current[1],c.maximum[1],p.dyn_cur[2],p.dyn_base[2]);
}
/* Strength 50, Intelligence 40, Willpower 40, Agility 32, Speed 50, Endurance 40: fatigue 162, magicka 40 x 1.5 */
static void sheet(void){
    static const short a[8]={50,40,40,32,50,40,30,40};
    memset(&c,0,sizeof(c));c.valid=1;memcpy(c.attributes,a,sizeof(a));
    c.maximum[0]=c.current[0]=60;c.maximum[1]=c.current[1]=60;c.maximum[2]=c.current[2]=162;
}
/* SECONDS of play in frames of 0.05 s, the record made and stored each frame as the game's effect tick does */
static void play(float seconds){
    int i,n=(int)(seconds*20+.5f);
    for(i=0;i<n;i++){record();if(AW_EffectsTick(&p,.05f))store();}
}
int main(void){
    sheet();AW_EffectsReset();
    /* 1. a Damage Agility of 32 (the wraith's arrow), once: the fatigue maximum 32 lower; full stays full */
    record();AW_EffectsAdd(&p,AW_FX_DAMAGE,AWA_ATTRIBUTE+3,32,0);say("damage",store());
    /* 2. half the fatigue spent, then a Restore Agility of 32: the maximum back, the share kept */
    c.current[2]=65;record();AW_EffectsAdd(&p,AW_FX_RESTORE,AWA_ATTRIBUTE+3,32,0);say("restore",store());
    /* 3. a Damage Fatigue moves no attribute: no maximum moves */
    record();AW_EffectsAdd(&p,AW_FX_DAMAGE,AWA_FATIGUE,10,0);say("fatigue",store());
    /* 4. a Fortify Fatigue of 50 for 10 s across a Drain Agility of 20 for 5 s: the fortify stays on the maximum while
     *    the drain moves it; each end takes off only what it gave */
    sheet();AW_EffectsReset();
    record();AW_EffectsAdd(&p,AW_FX_FORTIFY,AWA_FATIGUE,50,10);say("fortify",store());
    record();AW_EffectsAdd(&p,AW_FX_DRAIN,AWA_ATTRIBUTE+3,20,5);say("drain",store());
    play(6);say("drain end",0);
    play(5);say("fortify end",0);
    /* 5. a Drain Intelligence of 10 with half the magicka spent: the magicka maximum 1.5 x 30, the share kept */
    c.current[1]=30;record();AW_EffectsAdd(&p,AW_FX_DRAIN,AWA_ATTRIBUTE+1,10,5);say("intelligence",store());
    play(6);say("intelligence end",0);
    /* 6. a current above its maximum (a script's ModCurrentFatigue): its share is kept, a finite number the save
     *    writes (tests/test_save_value_ranges_native.py) */
    sheet();AW_EffectsReset();c.current[2]=200;
    record();AW_EffectsAdd(&p,AW_FX_DAMAGE,AWA_ATTRIBUTE+3,32,0);say("above",store());
    return 0;
}
'''


def build_run(tmp, harness, sources):
    (tmp / 'maxima.c').write_text(harness, encoding='utf-8')
    built = subprocess.run(['cc', '-std=gnu89', '-O1', '-Wall', '-Werror', '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=all', '-I' + str(SRC), str(tmp / 'maxima.c'),
                            *(str(SRC / n) for n in sources), '-lm', '-o', str(tmp / 'maxima')],
                           capture_output=True, text=True)
    if built.returncode:
        raise AssertionError(built.stdout + built.stderr)
    run = subprocess.run([str(tmp / 'maxima')], capture_output=True, text=True)
    if run.returncode:
        raise AssertionError(run.stdout + run.stderr)
    return run.stdout.splitlines()


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class DerivedMaxima(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='aw-maxima-'))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_maxima_follow_the_attributes_an_effect_moves(self):
        out = build_run(self.tmp, HARNESS, ('aw_effects.c', 'aw_levelup_rules.c'))
        self.assertEqual(out, [
            'damage: moved 2 agility 0 intelligence 40 fatigue 130.0 of 130.0 magicka 60.0 of 60.0 record 130.0 of 130.0',
            'restore: moved 2 agility 32 intelligence 40 fatigue 81.0 of 162.0 magicka 60.0 of 60.0 record 81.0 of 162.0',
            'fatigue: moved 0 agility 32 intelligence 40 fatigue 71.0 of 162.0 magicka 60.0 of 60.0 record 71.0 of 162.0',
            'fortify: moved 0 agility 32 intelligence 40 fatigue 212.0 of 212.0 magicka 60.0 of 60.0 record 212.0 of 212.0',
            'drain: moved 2 agility 12 intelligence 40 fatigue 192.0 of 192.0 magicka 60.0 of 60.0 record 192.0 of 192.0',
            'drain end: moved 0 agility 32 intelligence 40 fatigue 212.0 of 212.0 magicka 60.0 of 60.0 '
            'record 212.0 of 212.0',
            'fortify end: moved 0 agility 32 intelligence 40 fatigue 162.0 of 162.0 magicka 60.0 of 60.0 '
            'record 162.0 of 162.0',
            'intelligence: moved 1 agility 32 intelligence 30 fatigue 162.0 of 162.0 magicka 22.5 of 45.0 '
            'record 162.0 of 162.0',
            'intelligence end: moved 0 agility 32 intelligence 40 fatigue 162.0 of 162.0 magicka 30.0 of 60.0 '
            'record 162.0 of 162.0',
            'above: moved 2 agility 0 intelligence 40 fatigue 160.5 of 130.0 magicka 60.0 of 60.0 record 160.5 of 130.0',
        ])


class PlayerStoreWiring(unittest.TestCase):
    def test_every_way_back_to_the_sheet_follows(self):
        host = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_mwhost.c').read_text(encoding='latin-1'), flags=re.S)
        store = host[host.index('static void player_store(aw_actor_t *a){'):]
        store = store[:store.index('\n}\n')]
        # the attributes reach the sheet only through the rule, with the running fortify counted
        # and the record's damage as it is (PLAYER-FORTIFY-END-AS-DAMAGE-61)
        self.assertIn('AW_LevelupSheetStore(&aw_character,a->attr_base,a->attr_mod,a->dyn_base,a->dyn_cur,'
                      'AW_LevelupMagickaMult(),extra,AW_EffectsPlayerDamage());', re.sub(r'\s+', '', store))
        self.assertIn('extra[1]=AW_EffectsMagnitude(a->reference,AW_LEVELUP_FORTIFY_FATIGUE,AW_EFFECT_NO_ARG);', store)
        self.assertNotIn('aw_character.attributes[i]=', store)
        self.assertNotIn('aw_character.maximum[i]=a->dyn_base[i]', store)
        # the level-up box raises attributes on the sheet itself: it follows too
        levelup = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_levelup.c').read_text(encoding='latin-1'), flags=re.S)
        box = levelup[levelup.index('static int box_ok(void)'):]
        box = box[:box.index('\n}\n')]
        self.assertLess(box.index('AW_LevelupModified(&aw_character,before);'), box.index('AW_LevelupApply('))
        self.assertLess(box.index('AW_LevelupApply('),
                        box.index('AW_LevelupMaximaFollow(&aw_character,before,AW_LevelupMagickaMult(),extra);'))


if __name__ == '__main__':
    unittest.main()
