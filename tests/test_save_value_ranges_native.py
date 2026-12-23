# SPDX-License-Identifier: GPL-3.0-only
"""SAVE-REFUSED-VALUE-RANGE-NIBANI-75: no save is refused for a value the game itself made; a refusal names its field.

The case found in the main quest ladder (rung 16's quicksave, loaded by rung 17): the wraith's Ghost Curse had left the
player a Drain Fatigue of 9.924 with 6.9 s to run, beside a Drain Endurance, a Damage Fatigue and a Drain Strength. After
the load the fatigue came back toward its maximum (180); the Drain Fatigue then ended and gave its whole 9.924 back on
top, so the fatigue stood above its maximum, and the save's check "current above maximum" refused every save after
it with the unnamed line "the game state (a value out of its range)".

1. The real aw_effects.c, driven from that save's own active-effects block (its 70 bytes) and the save's sheet, with
   the game's fatigue recovery (aw_combat_rules.c AW_CombatRecover): the Drain's end brings the fatigue to its maximum
   and no further (OpenMW 0.53 spelleffects.cpp 1128-1133, stat.cpp setCurrent 69-80); the same for a Drain Health and
   a Drain Magicka healed meanwhile; a current already above its maximum stays; Restore and Fortify's end never pass it.
2. The real codec (aw_save_codec.c): a sheet with a current above its maximum, a negative fatigue maximum, a fortify
   past +1000 and a skill drained below 0 is written and read back exactly (each refused before); an actor row past the
   whole units' +-32767 is written (ROW_FAR) and read back; a near row's bytes are as before; every refusal names its
   field, value and range.
3. The save's line (aw_save.c): "Save refused: <field> <value> is out of its range <lo>..<hi>; previous saves retained."
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'

# rung 16's quicksave (generation 50, Juno Burial), its active-effects block as written (aw_effects.c AW_EffectsExport):
# the player's Drain Attribute (endurance) 5 and Drain Fatigue 9.924 of the Ghost Curse, 6.887 s left; a Damage
# Fatigue 2 a second, 4.325 s left; a Drain Attribute (strength) 4, 41.815 s left
EFFECTS_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static const unsigned char rung16[70]=
    "\x41\x57\x45\x46\x02\x04\xff\xff\xff\xff\x11\x05\x00\xc3\x40\xa0"
    "\x00\x00\x40\xdc\x64\x98\xff\xff\xff\xff\x14\xff\x00\xc3\x41\x1e"
    "\xca\x84\x40\xdc\x64\x98\xff\xff\xff\xff\x19\xff\x02\x3b\x40\x00"
    "\x00\x00\x40\x8a\x63\xae\xff\xff\xff\xff\x11\x00\x01\x81\x40\x80"
    "\x00\x00\x42\x27\x42\x47";
/* the game's fatigue recovery, Morrowind's fFatigueReturnBase 2.5 and fFatigueReturnMult 0.02 (aw_combat_rules.c
 * AW_CombatRecover: up to the maximum, nothing when at or past it) */
static void recover(aw_actor_t *p,float dt){
    float *cur=&p->dyn_cur[2],max=p->dyn_base[2];
    if(*cur<max){*cur+=dt*(2.5f+0.02f*(p->attr_base[5]+p->attr_mod[5]));if(*cur>max)*cur=max;}
}
static void player(aw_actor_t *p){
    static const short base[8]={70,30,40,32,50,52,30,40},mod[8]={-4,0,0,-32,25,-5,0,0};
    memset(p,0,sizeof(*p));p->reference=AW_ACTOR_PLAYER_REF;
    memcpy(p->attr_base,base,sizeof(base));memcpy(p->attr_mod,mod,sizeof(mod));
    p->dyn_base[0]=p->dyn_cur[0]=65.3f;p->dyn_base[1]=p->dyn_cur[1]=30;p->dyn_base[2]=180;p->dyn_cur[2]=157.42649841308594f;
}
static float most;
static void run(aw_actor_t *p,float seconds,int with_recovery){
    int i,n=(int)(seconds*20+.5f);
    for(i=0;i<n;i++){if(with_recovery)recover(p,.05f);AW_EffectsTick(p,.05f);if(p->dyn_cur[2]>most)most=p->dyn_cur[2];}
}
int main(void){
    static aw_actor_t p;int k,ok;
    /* 1. rung 16's own block on rung 16's sheet, ten seconds of play */
    player(&p);AW_EffectsReset();most=0;
    ok=AW_EffectsImport(rung16,(int)sizeof(rung16));   /* apart from the count: C keeps no order of a call's arguments */
    printf("import %d count %d\n",ok,AW_EffectsCount());
    /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the player's damage as the game's load gives it (aw_mwhost.c player_parts_loaded,
     * player_record): what the running Drain entries took; a Drain's end gives back only the damage there is */
    {short f[AW_EFFECTS_DAMAGE_STATS],d[AW_EFFECTS_DAMAGE_STATS];int i;
     AW_EffectsStatParts(AW_ACTOR_PLAYER_REF,f,d);for(i=0;i<AW_EFFECTS_DAMAGE_STATS;i++)AW_EffectsPlayerDamage()[i]=d[i];}
    run(&p,10,1);
    printf("rung16 fatigue %.1f of %.1f most %.1f endurance %d count %d\n",p.dyn_cur[2],p.dyn_base[2],most,
           p.attr_base[5]+p.attr_mod[5],AW_EffectsCount());
    /* 2. a Drain Health and a Drain Magicka of 20 for 5 s, the stat healed to full meanwhile, then the end */
    for(k=0;k<2;k++){
        player(&p);AW_EffectsReset();
        AW_EffectsAdd(&p,AW_FX_DRAIN,AWA_HEALTH+k,20,5);
        p.dyn_cur[k]=p.dyn_base[k];   /* a potion, a spell, a rest: back to full while drained */
        run(&p,6,0);
        printf("drain %s %.1f of %.1f\n",k?"magicka":"health",p.dyn_cur[k],p.dyn_base[k]);
    }
    /* 3. a current already above its maximum (a script's ModCurrentFatigue): drained by 10 and given back, it stays
     *    where the drain left it from (OpenMW stat.cpp 76-77: an increase past the maximum from above it is not made) */
    player(&p);AW_EffectsReset();p.dyn_cur[2]=200;
    AW_EffectsAdd(&p,AW_FX_DRAIN,AWA_FATIGUE,10,2);run(&p,3,0);
    printf("above fatigue %.1f of %.1f\n",p.dyn_cur[2],p.dyn_base[2]);
    /* 4. a drain that ends below the maximum gives the whole magnitude back */
    player(&p);AW_EffectsReset();AW_EffectsAdd(&p,AW_FX_DRAIN,AWA_FATIGUE,10,2);run(&p,3,0);
    printf("below fatigue %.2f of %.1f\n",p.dyn_cur[2],p.dyn_base[2]);
    /* 5. a Fortify Fatigue's end and a Restore at the maximum never leave it past the maximum */
    player(&p);AW_EffectsReset();p.dyn_cur[2]=180;AW_EffectsAdd(&p,AW_FX_FORTIFY,AWA_FATIGUE,50,2);
    printf("fortified fatigue %.1f of %.1f\n",p.dyn_cur[2],p.dyn_base[2]);
    run(&p,3,0);printf("fortify end fatigue %.1f of %.1f\n",p.dyn_cur[2],p.dyn_base[2]);
    AW_EffectsAdd(&p,AW_FX_RESTORE,AWA_FATIGUE,20,2);run(&p,3,0);
    printf("restore fatigue %.1f of %.1f\n",p.dyn_cur[2],p.dyn_base[2]);
    return 0;
}
'''

CODEC_HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_save.h"
#include "aw_maps.h"
static unsigned char raw[AW_SAVE_BYTES],other[AW_SAVE_BYTES];
static aw_save_t s;
static void say(const char *what,int n){printf("%s %s: %s\n",what,n?"kept":"refused",n?"":AW_SaveRefusedField());}
static int round_trip(const char *what,aw_save_t *back){
    int n=AW_SaveEncode(raw,sizeof(raw),&s);
    memset(back,0,sizeof(*back));
    if(n>0 && !AW_SaveDecode(raw,n,back)){printf("%s read back refused: %s\n",what,AW_SaveRefusedField());return 0;}
    say(what,n);return n;
}
int main(void){
    aw_save_t back;aw_saved_actor_t row;int n;
    aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    strcpy(aw_races[0].id,"test_race");strcpy(aw_classes[0].id,"test_class");strcpy(aw_births[0].id,"test_sign");
    strcpy(aw_parts[0].id,"test_head");strcpy(aw_parts[1].id,"test_hair");aw_parts[1].kind=1;
    memset(&s,0,sizeof(s));s.sequence=50;s.profile=0x5c14e8d3u;strcpy(s.scene,"seyda");strcpy(s.label,"Quicksave");
    strcpy(s.story.name,"Synthetic");s.story.stage=AW_STAGE_RELEASED;s.story.ship_disabled=1;s.story.captain=-1;
    s.story.dock=s.story.census=-1;s.story.hall=s.story.hall_open=1;
    s.character.hair=1;s.character.level=3;
    s.character.maximum[0]=65.3f;s.character.current[0]=65.3f;s.character.maximum[1]=s.character.current[1]=30;
    s.character.maximum[2]=180;s.character.current[2]=180;
    assert(AW_StateSet(&s.state,AW_GLOBAL,"chargenstate",-1));
    n=round_trip("full",&back);assert(n>0);AW_SaveRelease(&back);
    /* the rung 17 state: the Drain Fatigue's 9.924 given back on a full fatigue (the old end), and health a script set
     * over a lowered maximum: written and read back exactly (refused before) */
    s.character.current[2]=180+9.924f;s.character.current[0]=100;s.character.maximum[0]=40;
    n=round_trip("above",&back);assert(n>0);
    printf("above read %.3f of %.1f health %.1f of %.1f\n",back.character.current[2],back.character.maximum[2],
           back.character.current[0],back.character.maximum[0]);
    assert(back.character.current[2]==180+9.924f && back.character.current[0]==100);AW_SaveRelease(&back);
    s.character.current[0]=s.character.maximum[0]=65.3f;
    /* what else the game reaches: a fatigue maximum a script took below 0 (OpenMW OpModDynamic leaves the fatigue's
     * base unclamped), a Fortify Strength past +1000 (stacked potions), a Drain Skill past the skill */
    s.character.maximum[2]=-50;s.character.current[2]=-60;s.character.modifiers[0]=1500;s.character.skills[3]=-80;
    s.character.attributes[1]=2500;s.character.level=1200;
    n=round_trip("reach",&back);assert(n>0);
    printf("reach read %.1f of %.1f fortify %d skill %d attribute %d level %d\n",back.character.current[2],
           back.character.maximum[2],back.character.modifiers[0],back.character.skills[3],back.character.attributes[1],
           back.character.level);
    AW_SaveRelease(&back);
    s.character.maximum[2]=s.character.current[2]=180;s.character.modifiers[0]=s.character.skills[3]=0;
    s.character.attributes[1]=0;s.character.level=3;
    /* every refusal names its field, its value and its range */
    s.character.level=0;say("level",AW_SaveEncode(raw,sizeof(raw),&s));s.character.level=3;
    s.character.current[2]=NAN;say("nan",AW_SaveEncode(raw,sizeof(raw),&s));
    s.character.current[2]=INFINITY;say("infinite",AW_SaveEncode(raw,sizeof(raw),&s));s.character.current[2]=180;
    s.position[1]=2000000;say("position",AW_SaveEncode(raw,sizeof(raw),&s));s.position[1]=0;
    s.character.progress[4]=1.5f;say("progress",AW_SaveEncode(raw,sizeof(raw),&s));s.character.progress[4]=0;
    strcpy(s.scene,"nowhere");say("place",AW_SaveEncode(raw,sizeof(raw),&s));strcpy(s.scene,"seyda");
    n=AW_SaveEncode(raw,sizeof(raw),&s);assert(n>0);
    memcpy(other,raw,(size_t)n);other[n-1]^=1;
    printf("damaged %s: %s\n",AW_SaveDecode(other,n,&back)?"read":"refused",AW_SaveRefusedField());
    /* the actor rows: a near row as before (24 bytes of rows), a row past +-32767 (an actor fallen through the world)
     * written with ROW_FAR (30 bytes) and read back exactly; refused before */
    memset(&row,0,sizeof(row));row.reference=0x800005u;row.scene=(unsigned short)AW_MapId("seyda");row.fields=AW_ROW_ALL;
    row.position[0]=1118;row.position[1]=1797;row.position[2]=3126;row.health=50;
    s.actors=&row;s.actor_count=1;
    printf("near rows %d\n",AW_SaveActorRowsBytes(&s));
    n=round_trip("near",&back);assert(n>0 && back.actor_count==1 && back.actors[0].position[2]==3126);AW_SaveRelease(&back);
    row.position[2]=-40000.5f;row.health=-25000.25f;
    printf("far rows %d\n",AW_SaveActorRowsBytes(&s));
    n=round_trip("far",&back);assert(n>0 && back.actor_count==1);
    printf("far read %.1f %.1f %.1f health %.2f\n",back.actors[0].position[0],back.actors[0].position[1],
           back.actors[0].position[2],back.actors[0].health);
    AW_SaveRelease(&back);
    row.position[2]=-2000000;say("far place",AW_SaveEncode(raw,sizeof(raw),&s));
    s.actors=NULL;s.actor_count=0;
    AW_ItemsFree(&s.state);
    return 0;
}
'''


def build_run(tmp, name, harness, sources, std):
    (tmp / (name + '.c')).write_text(harness, encoding='utf-8')
    # the sections no call reaches are dropped (aw_character.c's screens), as tests/test_save_refusal_native.py does
    built = subprocess.run(['cc', '-std=' + std, '-O1', '-Wall', '-Werror', '-ffunction-sections', '-fdata-sections',
                            '-Wl,--gc-sections', '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=all', '-I' + str(SRC), str(tmp / (name + '.c')),
                            *(str(SRC / n) for n in sources), '-lm', '-o', str(tmp / name)],
                           capture_output=True, text=True)
    if built.returncode:
        raise AssertionError(built.stdout + built.stderr)
    run = subprocess.run([str(tmp / name)], capture_output=True, text=True)
    if run.returncode:
        raise AssertionError(run.stdout + run.stderr)
    return run.stdout.splitlines()


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SaveValueRanges(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='aw-saveranges-'))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_drain_that_ends_never_leaves_the_stat_past_its_maximum(self):
        out = build_run(self.tmp, 'fx', EFFECTS_HARNESS, ('aw_effects.c',), 'gnu89')
        self.assertEqual(out, [
            'import 1 count 4',
            # rung 16's block: the fatigue comes back to 180 and the Drain's end adds nothing past it (the old end left
            # it at 182.4, past its maximum, and every save after it was refused); the Drain Endurance's 5 is back;
            # the Drain Strength (41.8 s) still runs
            'rung16 fatigue 180.0 of 180.0 most 180.0 endurance 52 count 1',
            'drain health 65.3 of 65.3',
            'drain magicka 30.0 of 30.0',
            'above fatigue 190.0 of 180.0',   # a current above the maximum stays where it was: 200 - 10, not raised
            'below fatigue 157.43 of 180.0',  # a drain ending below the maximum gives the whole 10 back
            'fortified fatigue 230.0 of 230.0',
            'fortify end fatigue 180.0 of 180.0',
            'restore fatigue 180.0 of 180.0',
        ])

    def test_values_the_game_reaches_are_kept_and_every_refusal_names_its_field(self):
        out = build_run(self.tmp, 'codec', CODEC_HARNESS,
                        ('aw_character.c', 'aw_story.c', 'aw_state.c', 'aw_save_codec.c', 'aw_clock.c',
                         'aw_levelup_rules.c'), 'gnu99')
        self.assertEqual(out, [
            'full kept: ',
            'above kept: ',
            'above read 189.924 of 180.0 health 100.0 of 40.0',
            'reach kept: ',
            'reach read -60.0 of -50.0 fortify 1500 skill -80 attribute 2500 level 1200',
            "level refused: the character's level 0 is out of its range 1..2147483647",
            "nan refused: the character's current[fatigue] is not a number",
            "infinite refused: the character's current[fatigue] is infinite",
            "position refused: the player's position[1] 2000000.00 is out of its range -1000000.00..1000000.00",
            "progress refused: the character's skill progress[4] 1.50 is out of its range 0.00..1.00",
            'place refused: the place "nowhere" is no place of this game',
            "damaged refused: the file's checksum does not match its bytes (damaged)",
            'near rows 24',
            'near kept: ',
            'far rows 32',
            'far kept: ',
            'far read 1118.0 1797.0 -40000.5 health -25000.25',
            "far place refused: the actor row 800005's position[2] -2000000.00 is out of its range "
            "-1000000.00..1000000.00",
        ])


class SaveRefusalLine(unittest.TestCase):
    def test_the_line_names_the_field(self):
        save = (SRC / 'aw_save.c').read_text(encoding='latin-1')
        self.assertIn('Con_Printf("Save refused: %s; previous saves retained.\\n",field);', save)
        self.assertNotIn('a value out of its range', save)
        self.assertIn('return refused_field(bump);', save)
        codec = (SRC / 'aw_save_codec.c').read_text(encoding='latin-1')
        # every refusal goes through refuse(): the one place the error flag is set
        self.assertEqual(codec.count('error=1;'), 1)
        self.assertIn('static void refuse(const char *field,int index,const char *const *names,const char *what)', codec)
        # a current above its maximum is no refusal (it was: if(c->current[i]>c->maximum[i])error=1;)
        self.assertNotIn('current[i]>c->maximum[i]', codec)


if __name__ == '__main__':
    unittest.main()
