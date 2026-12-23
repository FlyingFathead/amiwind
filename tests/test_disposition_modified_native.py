# SPDX-License-Identifier: GPL-3.0-only
"""The player's MODIFIED Personality and Luck in the disposition, the prices and the persuasion rolls, and the modified
attributes in the dialogue conditions (DISPOSITION-PRICES-BASE-PERSONALITY-75, DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75,
DISPOSITION-MAGIC-IN-PLAY-75).

The original reads the player's Personality and Luck with getModified() wherever a person's regard or a price is
worked out: OpenMW 0.53 apps/openmw/mwmechanics/mechanicsmanagerimp.cpp getDerivedDisposition 491-494 and
getBarterOffer 578-583, mwgui/tradewindow.cpp haggle 76-81 and the persuasion ratings, so a Fortify Personality
(a potion, the Charisma spell), a Fortify Luck and a birthsign's attribute ability (The Lady's Personality) count, and
a Damage or Drain takes off (UESP Morrowind:Hints, Cheap Training: a Fortify Personality cast before the talk lowers
the prices). The engine read the BASE values (aw_mwhost.c AW_MwscriptDispositionFacts, AW_MwscriptDispositionNow,
AW_MwscriptPersons: aw_character.attributes[6] and [7]), so none of those changed a thing.

The harness runs the engine's own code on the path a potion takes: the effect lands on the player's record and acts
on its modifier (aw_effects.c), the record goes onto the character sheet as the host's player_store puts it
(aw_levelup_rules.c AW_LevelupSheetStore), the host's own player_attribute (cut out of aw_mwhost.c as it is) reads it,
and the dialogue rules (aw_dial.c AW_DialDisposition, AW_DialBarterOffer) work the disposition and a fare from it.
Before this change the host had no player_attribute and read the base: this test fails there (the cut finds no
function, and the source checks find the base reads)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
NATIVE = os.name != 'nt' and bool(shutil.which('cc'))
HEAD = 'static float player_attribute(int i){'

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_dial.h"
#include "aw_levelup.h"
aw_character_t aw_character;
#include "slice.c"
static unsigned char settings[4*AW_DIAL_SETTINGS];
static void put_setting(int s,float value){
    union {unsigned long u;float f;} v;v.f=value;
    settings[4*s]=(unsigned char)(v.u>>24);settings[4*s+1]=(unsigned char)(v.u>>16);
    settings[4*s+2]=(unsigned char)(v.u>>8);settings[4*s+3]=(unsigned char)v.u;
}
static aw_actor_t player;
/* the host's player_record and player_store, as far as the attributes go (aw_mwhost.c 1414-1438) */
static void record(void){
    int i;
    for(i=0;i<8;i++){player.attr_base[i]=aw_character.attributes[i];
                     player.attr_mod[i]=(short)(aw_character.modifiers[i]-aw_character.damage[i]);
                     AW_EffectsPlayerDamage()[i]=aw_character.damage[i];}   /* PLAYER-FORTIFY-END-AS-DAMAGE-61 */
}
static void store(void){
    AW_LevelupSheetStore(&aw_character,player.attr_base,player.attr_mod,player.dyn_base,player.dyn_cur,1.0f,NULL,
                         AW_EffectsPlayerDamage());
}
static void line(const char *what,aw_dial_t *d){
    aw_dial_facts_t f;aw_dial_person_t pc,npc;int disposition;
    memset(&f,0,sizeof(f));f.base=50;f.personality=player_attribute(6);
    disposition=AW_DialDisposition(d,&f,1);
    memset(&pc,0,sizeof(pc));memset(&npc,0,sizeof(npc));
    pc.personality=player_attribute(6);pc.luck=player_attribute(7);pc.mercantile=5;pc.fatigue=1;
    npc.personality=38;npc.luck=40;npc.mercantile=29;npc.fatigue=1;   /* Darvame Hleran (autocalc, level 0) */
    printf("%s personality %.0f luck %.0f disposition %d fare %d price %d\n",what,(double)pc.personality,
           (double)pc.luck,disposition,AW_DialBarterOffer(d,13,1,&pc,&npc,disposition),
           AW_DialBarterOffer(d,100,1,&pc,&npc,disposition));
}
int main(void){
    aw_dial_t d;int i;
    memset(&d,0,sizeof(d));d.data=settings;d.settings=settings;
    put_setting(AW_DIAL_SET_PERSONALITY_MULT,0.5f);put_setting(AW_DIAL_SET_PERSONALITY_BASE,50);
    put_setting(AW_DIAL_SET_FATIGUE_BASE,1.25f);put_setting(AW_DIAL_SET_FATIGUE_MULT,0.5f);
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;
    for(i=0;i<8;i++)aw_character.attributes[i]=40;
    aw_character.attributes[6]=30;   /* the preset (a Nord Barbarian): Personality 30, Luck 40 */
    memset(&player,0,sizeof(player));player.reference=AW_ACTOR_PLAYER_REF;player.dyn_base[0]=player.dyn_cur[0]=50;
    AW_EffectsReset();
    line("base",&d);
    /* Exclusive Fortify Personality (p_fortify_personality_e: 20 points, 60 s) and a Fortify Luck of 10 for 30 s */
    record();AW_EffectsLand(&player,79,6,20,60,1);AW_EffectsLand(&player,79,7,10,30,2);store();
    line("fortified",&d);
    record();for(i=0;i<31;i++)AW_EffectsTick(&player,1.0f);store();
    line("luck-ended",&d);
    record();for(i=0;i<30;i++)AW_EffectsTick(&player,1.0f);store();
    line("ended",&d);
    /* a birthsign's ability on the sheet (The Lady: Personality +25, a modifier; the ended fortify left none: both set
     * here) */
    aw_character.modifiers[6]=25;aw_character.damage[6]=0;
    line("lady",&d);
    /* a Drain Personality past the value: read as 0, never below */
    aw_character.modifiers[6]=0;record();AW_EffectsLand(&player,17,6,50,10,3);store();
    line("drained",&d);
    return 0;
}
'''


def cut(text, head):
    """HEAD's function, from its head to its closing brace, as the engine has it."""
    start = text.index(head)
    depth, at = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def host():
    return (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')


@unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
class ModifiedAttributeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(prefix='aw-disposition-modified-'))
        try:
            (tmp / 'slice.c').write_text(cut(host(), HEAD) + '\n', encoding='utf-8')
            (tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-DAW_GLUT_HOST_TEST', '-I' + str(SRC),
                                    '-I' + str(tmp), str(tmp / 'h.c'), str(SRC / 'aw_effects.c'),
                                    str(SRC / 'aw_dial.c'), str(SRC / 'aw_glut.c'), str(SRC / 'aw_levelup_rules.c'),
                                    '-lm', '-o', str(tmp / 'h')], capture_output=True, text=True)
            if built.returncode:
                raise AssertionError(built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        cls.lines = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in out.splitlines() if ' ' in l}

    # The figures: the disposition is own 50 + fDispPersonalityMult 0.5 x (Personality - fDispPersonalityBase 50); the
    # fare of a 13-gold ride (Seyda Neen to Balmora) and the price of a 100-gold thing through getBarterOffer: the
    # player's Mercantile 5, min(Luck / 10, 10) and min(Personality / 5, 10) against Darvame Hleran's 29, 4 and 7.6,
    # both rested (fatigue term 1.25). Worked independently by tools/dialogue_lut.py derived_disposition and
    # barter_offer (single precision, the same rule): base 40, 15, 122; Personality 50 and Luck 50: 50, 14, 112; Luck
    # back to 40: 50, 14, 113; Personality 55: 52, 14, 112; Personality 0: 25, 17, 135 (test_figures_match_the_mirror)
    def test_a_fortified_personality_raises_the_disposition_and_lowers_the_prices(self):
        self.assertEqual(self.lines['base'], 'personality 30 luck 40 disposition 40 fare 15 price 122')
        self.assertEqual(self.lines['fortified'], 'personality 50 luck 50 disposition 50 fare 14 price 112')

    def test_it_ends_with_the_effect(self):
        self.assertEqual(self.lines['luck-ended'], 'personality 50 luck 40 disposition 50 fare 14 price 113')
        self.assertEqual(self.lines['ended'], 'personality 30 luck 40 disposition 40 fare 15 price 122')

    def test_a_birthsigns_ability_counts_and_a_drain_takes_off_but_never_below_0(self):
        self.assertEqual(self.lines['lady'], 'personality 55 luck 40 disposition 52 fare 14 price 112')
        self.assertEqual(self.lines['drained'], 'personality 0 luck 40 disposition 25 fare 17 price 135')

    def test_figures_match_the_mirror(self):
        import sys
        sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
        import dialogue_lut as D
        table = {'settings': {'fFatigueBase': 1.25, 'fFatigueMult': 0.5, 'fDispRaceMod': 5.0,
                              'fDispPersonalityMult': 0.5, 'fDispPersonalityBase': 50.0, 'fDispFactionMod': 3.0,
                              'fDispFactionRankBase': 1.0, 'fDispFactionRankMult': 0.5, 'fDispCrimeMod': 0.0,
                              'fDispDiseaseMod': -10.0, 'fDispWeaponDrawn': -5.0}, 'factions': [], 'reactions': []}
        npc = dict(mercantile=29, luck=40, personality=38, fatigue=1.0)
        for name in ('base', 'fortified', 'luck-ended', 'ended', 'lady', 'drained'):
            w = self.lines[name].split()
            pers, luck = float(w[1]), float(w[3])
            d = D.derived_disposition(table, 50, False, pers, 0, None, {})
            pc = dict(mercantile=5, luck=luck, personality=pers, fatigue=1.0)
            self.assertEqual((int(w[5]), int(w[7]), int(w[9])),
                             (d, D.barter_offer(table, 13, True, pc, npc, d), D.barter_offer(table, 100, True, pc, npc, d)),
                             name)

    def test_the_host_reads_the_modified_values(self):
        text = host()
        self.assertIn('AW_LevelupModified(&aw_character,m);', cut(text, HEAD))
        facts = cut(text, 'void AW_MwscriptDispositionFacts(')
        now = cut(text, 'void AW_MwscriptDispositionNow(')
        persons = cut(text, 'int AW_MwscriptPersons(')
        for body in (facts, now):
            self.assertIn('f->personality=aw_character.valid?player_attribute(6):50.0f;', body)
        self.assertIn('player->personality=player_attribute(6);player->luck=player_attribute(7);', persons)
        for body in (facts, now, persons):
            self.assertNotIn('aw_character.attributes[6]', body)
            self.assertNotIn('aw_character.attributes[7]', body)

    def test_the_dialogue_conditions_read_the_modified_attributes(self):
        # DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75: PcStrength (function 10) and PcIntelligence to PcLuck (51-57) as
        # OpenMW 0.53 mwdialogue/filter.cpp 393-404 reads them, getModified(); before, the base (aw_character.attributes)
        conditions = cut(host(), 'static int live_function(const aw_glut_cond_t *c,unsigned fn,long *out){')
        self.assertIn('if(fn==10){*out=(long)player_attribute(0);return 1;}', conditions)
        self.assertIn('if(fn>=51 && fn<=57){*out=(long)player_attribute((int)fn-50);return 1;}', conditions)
        self.assertNotIn('*out=aw_character.attributes[', conditions)
        # the faction rank requirement keeps the base attributes and skills, as OpenMW's
        # hasFactionRankSkillRequirements (filter.cpp 699-700) and hasSkillsForRank (npcstats.cpp 352);
        # MAGIC-STAT-EFFECTS-IN-RULES-72 keeps the skills' active share apart (aw_character.h skill_mod)
        self.assertIn('aw_character.attributes,base_skills,', conditions)


if __name__ == '__main__':
    unittest.main()
