# SPDX-License-Identifier: GPL-3.0-only
"""Active effects in the rules that read a stat, and what stacks (MAGIC-STAT-EFFECTS-IN-RULES-72).

The original reads a stat in two ways (OpenMW 0.53 apps/openmw/mwmechanics/stat.cpp): getModified (base + Fortify -
Drain - Damage, never below 0) in what the stat does (the jump, the carry limit, the run speed, the hit chance, the
dialogue conditions, the governing attribute that caps training) and getBase where the stat itself is worked on (a
skill's progress requirement npcstats.cpp 188, its cap, the training price trainingwindow.cpp 119/172, the trainer's
"cannot teach" check 179-180, the faction rank skills npcstats.cpp 352). The engine kept the player's skill as one
number with its Fortify in it, so a Fortify Acrobatics stopped Acrobatics from rising at all while it lasted, a fortified
skill could not be trained, and a Damage Skill went into the base and no Restore Skill gave it back. Training compared
that skill against the BASE governing attribute.

What stacks (activespells.cpp addToSpells 484-503, spellcasting.cpp 233-236 and 318-320): a potion or an ingredient
stacks; a spell, a scroll or an item's enchantment cast again on the same one by the same caster replaces the earlier
cast (its effects end, the new ones land); another spell, another caster or another kind of scroll stacks. The engine
added every cast: two Icarian Flight scrolls gave Acrobatics 2035, two casts of one spell twice its Fortify.

The harness runs the engine's own code on the path a cast takes: the host's player_record, player_store,
player_attribute and the training reads cut out of aw_mwhost.c as they are, the recast step cut out of its
AW_MwscriptLandFrom, the effects pool (aw_effects.c), the levelling rules (aw_levelup_rules.c) and the movement rules
(aw_move_rules.c) the jump, carry limit and run speed come from. Against the engine before the change it builds (a
missing step is left out, the training read falls back to the one the engine had) and its lines show the old numbers:
the lines marked so fail there. AMIWIND_RUNTIME_SOURCE names another engine tree."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
NATIVE = os.name != 'nt' and bool(shutil.which('cc'))

HOST = ('static aw_actor_t *player_record(void){', 'static void player_store(aw_actor_t *a){',
        'static float player_attribute(int i){', 'int AW_MwscriptPlayerSkill(int which,int raise){')
SKILL_BASE = 'int AW_MwscriptPlayerSkillBase(int which){'
ATTRIBUTE = 'int AW_MwscriptPlayerAttribute(int attribute){'
LAND = 'int AW_MwscriptLandFrom('
RECAST = 'if(!AW_EffectsStacks(source)){'

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_move.h"
#ifdef AW_CHARACTER_SKILL_BASE
#define SPLIT 1
#else
#define SPLIT 0
#define AW_CHARACTER_SKILL_BASE(c,i) ((c)->skills[i])   /* the engine before: one number */
#endif
/* the host around the cut functions: the player's entity (none here), his record, the hooks they call */
struct edict_s {struct {float health,flags;} v;};
typedef struct edict_s edict_t;
#define FL_GODMODE 64
#define AW_Vanished(e) 0
edict_t *sv_player;
aw_character_t aw_character;
static aw_actor_t you;
aw_actor_t *AW_ActorPlayer(void){return &you;}
static void creation_spells(aw_actor_t *a){(void)a;}
float AW_LevelupMagickaMult(void){return 1.0f;}
float AW_CombatGodHealth(int god,float before,float after,float maximum){(void)god;(void)before;(void)maximum;return after;}
void AW_MwvmStateChanged(void){}
static unsigned long god_health_held;
int AW_EffectsItemSource(const char *id,int row) __attribute__((weak));   /* absent before: an item's source was one */
#include "host_slice.c"
#ifndef HAVE_SKILL_BASE
int AW_MwscriptPlayerSkillBase(int which){return AW_MwscriptPlayerSkill(which,0);}   /* the training's read before */
#endif

/* the landing's own steps as AW_MwscriptLandFrom takes them: the recast step (cut out of it), then each effect of the
 * range lands with its argument */
static unsigned long recasts_renewed;
static int cast_on(aw_actor_t *a,uint32_t by,const aw_spell_effect_t *e,int n,int range,int source){
    int i,landed=0;
#include "recast.inc"
    for(i=0;i<n;i++){
        int arg;
        if(e[i].range!=range)continue;
        arg=e[i].attribute>=0?e[i].attribute:e[i].skill>=0?e[i].skill:AW_EFFECT_NO_ARG;
        landed+=AW_EffectsLandBy(a,e[i].effect,arg,(float)e[i].magnitude_min,(float)e[i].duration,source,by);
    }
    return landed;
}
/* on the player: his record from the sheet, the landing, the record back onto the sheet (the host's order) */
static void on_you(uint32_t by,aw_spell_effect_t e,int source){
    aw_actor_t *a=player_record();cast_on(a,by,&e,1,e.range,source);player_store(a);
}
static void wait_s(int seconds){
    int i;
    for(i=0;i<seconds;i++){aw_actor_t *a=player_record();AW_EffectsTick(a,1.0f);player_store(a);}
}
static aw_spell_effect_t fx(int effect,int skill,int attribute,int range,int seconds,int magnitude){
    aw_spell_effect_t e;
    memset(&e,0,sizeof(e));e.effect=(int16_t)effect;e.skill=(signed char)skill;e.attribute=(signed char)attribute;
    e.range=(unsigned char)range;e.duration=(unsigned short)seconds;
    e.magnitude_min=e.magnitude_max=(unsigned short)magnitude;
    return e;
}
#define SELF 0
#define TARGET 2
#define FORTIFY_ATTRIBUTE 79
#define FORTIFY_SKILL 83
#define DRAIN_ATTRIBUTE 17
#define DAMAGE_SKILL 26
#define RESTORE_SKILL 78
#define STRENGTH 0
#define INTELLIGENCE 1
#define AGILITY 3
#define SPEED 4
#define ATHLETICS 8
#define ALCHEMY 16
#define ACROBATICS 20
#define POTION AW_EFFECT_SOURCE_ITEM
#define YOU AW_ACTOR_PLAYER_REF

static aw_levelup_rules_t rules;
static aw_class_t k;
static aw_move_settings_t moves;
/* the shipped game settings (tests/aga_levelup_rules_test.c's) */
static void settings(void){
    static const struct {const char *name;float value;} rows[]={
        {"fMajorSkillBonus",.75f},{"fMinorSkillBonus",1},{"fMiscSkillBonus",1.25f},{"fSpecialSkillBonus",.8f},
        {"fLevelUpHealthEndMult",.1f},{"iLevelupTotal",10},{"iLevelupMajorMult",1},{"iLevelupMinorMult",1},
        {"iLevelupMajorMultAttribute",1},{"iLevelupMinorMultAttribute",1},{"iLevelupMiscMultAttriubte",1},
        {"iLevelupSpecialization",1},{"iLevelUp01Mult",2},{"iLevelUp02Mult",2},{"iLevelUp03Mult",2},{"iLevelUp04Mult",2},
        {"iLevelUp05Mult",3},{"iLevelUp06Mult",3},{"iLevelUp07Mult",3},{"iLevelUp08Mult",4},{"iLevelUp09Mult",4},
        {"iLevelUp10Mult",5}};
    static const int attribute[27]={5,5,5,0,0,0,0,5,4,1,2,2,6,1,2,2,1,4,1,3,0,3,4,3,6,6,4};
    static const int special[27]={0,0,0,0,0,0,0,0,2,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2};
    float use[4]={1,1,1,1};int i;
    memset(&rules,0,sizeof(rules));
    for(i=0;i<(int)(sizeof(rows)/sizeof(rows[0]));i++)AW_LevelupSettingSet(&rules,rows[i].name,rows[i].value);
    for(i=0;i<27;i++)AW_LevelupSkillRow(&rules,i,attribute[i],special[i],use);
    rules.loaded=1;
    memset(&k,0,sizeof(k));k.special=0;
    {static const unsigned char pairs[10]={6,5,7,0,4,3,2,8,26,1};memcpy(k.skills,pairs,10);}
    AW_MoveSettingsDefault(&moves);
}
/* a character: every attribute 40, Speed 50; every skill 30, Acrobatics 35, Alchemy 40 */
static void fresh(void){
    int i;
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;aw_character.level=1;
    for(i=0;i<8;i++)aw_character.attributes[i]=40;
    aw_character.attributes[SPEED]=50;
    for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.skills[ACROBATICS]=35;aw_character.skills[ALCHEMY]=40;
    for(i=0;i<3;i++)aw_character.maximum[i]=aw_character.current[i]=100;
    memset(&you,0,sizeof(you));you.reference=YOU;
    AW_EffectsReset();
}
/* the movement rules' inputs as the engine gathers them for the player (aw_move.c AW_MovePlayerInputs) */
static aw_move_inputs_t inputs(void){
    aw_move_inputs_t in;
    memset(&in,0,sizeof(in));
    in.speed=player_attribute(SPEED);in.strength=player_attribute(STRENGTH);
    in.athletics=aw_character.skills[ATHLETICS];in.acrobatics=aw_character.skills[ACROBATICS];
    in.scale=1;in.fatigue=in.fatigue_max=100;
    return in;
}
static float jump_at(float acrobatics){aw_move_inputs_t in=inputs();in.acrobatics=acrobatics;return AW_MoveJumpVelocity(&moves,&in);}
static int scroll_source(void){return AW_EffectsItemSource?AW_EffectsItemSource("sc_icarianflight",-1):AW_EFFECT_SOURCE_ITEM;}

int main(void){
    aw_move_inputs_t in;float before;int r;
    settings();
    printf("split %d\n",SPLIT);
    /* the same spell cast twice on oneself: renewed, not doubled */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),5);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),5);
    printf("spell-twice strength %.0f entries %d\n",player_attribute(STRENGTH),AW_EffectsCountOn(YOU));
    /* two different spells of the same effect: both */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),5);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),6);
    printf("two-spells strength %.0f entries %d\n",player_attribute(STRENGTH),AW_EffectsCountOn(YOU));
    /* two Fortify Strength potions: they stack, and the carry limit follows the modified Strength */
    fresh();before=AW_MoveCapacity(&moves,(in=inputs(),&in));
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),POTION);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),POTION);
    in=inputs();
    printf("potions strength %.0f entries %d capacity %.1f before %.1f mult %.1f\n",player_attribute(STRENGTH),
           AW_EffectsCountOn(YOU),AW_MoveCapacity(&moves,&in),before,moves.fEncumbranceStrMult);
    /* two Icarian Flight scrolls read (sc_icarianflight: Fortify Acrobatics 1000 for 7 seconds): one scroll's
     * Acrobatics and jump */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,7,1000),scroll_source());
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,7,1000),scroll_source());
    in=inputs();
    printf("scrolls acrobatics %d entries %d jump %.1f at1035 %.1f\n",aw_character.skills[ACROBATICS],
           AW_EffectsCountOn(YOU),AW_MoveJumpVelocity(&moves,&in),jump_at(1035));
    wait_s(7);in=inputs();
    printf("scrolls-end acrobatics %d entries %d jump %.1f at35 %.1f\n",aw_character.skills[ACROBATICS],
           AW_EffectsCountOn(YOU),AW_MoveJumpVelocity(&moves,&in),jump_at(35));
    /* another's Drain Strength on the player twice: renewed; a second caster's: stacks */
    fresh();on_you(0x300u,fx(DRAIN_ATTRIBUTE,-1,STRENGTH,TARGET,30,10),7);on_you(0x300u,fx(DRAIN_ATTRIBUTE,-1,STRENGTH,TARGET,30,10),7);
    printf("npc-twice strength %.0f entries %d\n",player_attribute(STRENGTH),AW_EffectsCountOn(YOU));
    on_you(0x301u,fx(DRAIN_ATTRIBUTE,-1,STRENGTH,TARGET,30,10),7);
    printf("npc-other strength %.0f entries %d\n",player_attribute(STRENGTH),AW_EffectsCountOn(YOU));
    /* the same source with other effects: they join it (OpenMW merge) */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),8);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,AGILITY,SELF,60,10),8);
    printf("merge strength %.0f agility %.0f entries %d\n",player_attribute(STRENGTH),player_attribute(AGILITY),
           AW_EffectsCountOn(YOU));
    /* a Drain Speed of 20 (a potion's): the run speed follows the modified Speed */
    fresh();in=inputs();in.running=1;before=AW_MoveRunSpeed(&moves,&in);
    on_you(AW_EFFECT_NO_CASTER,fx(DRAIN_ATTRIBUTE,-1,SPEED,SELF,30,20),POTION);
    in=inputs();in.running=1;
    {aw_move_inputs_t ref=in;ref.speed=30;
     printf("drain-speed speed %.0f run %.2f at30 %.2f before %.2f\n",player_attribute(SPEED),AW_MoveRunSpeed(&moves,&in),
            AW_MoveRunSpeed(&moves,&ref),before);}
    /* a skill at base 95 under a Fortify of 20 still rises (its cap is the base's), and keeps the raise at the end */
    fresh();aw_character.skills[ACROBATICS]=95;
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,60,20),9);
    r=AW_LevelupSkillRaise(&rules,&k,&aw_character,ACROBATICS,AW_RAISE_USAGE);
    printf("cap raised %d skill %d base %d\n",r,aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    wait_s(60);
    printf("cap-end skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    /* under the Icarian scroll's 1000 a jump still trains Acrobatics, against the base's requirement */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,7,1000),scroll_source());
    r=AW_LevelupSkillUsed(&rules,&k,&aw_character,ACROBATICS,0,1);
    printf("progress result %d progress %.4f need %.2f\n",r,aw_character.progress[ACROBATICS],
           AW_LevelupRequirement(&rules,&k,ACROBATICS,35));
    /* a Damage Skill of 10, then a Restore Skill of 10 */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(DAMAGE_SKILL,ACROBATICS,-1,SELF,0,10),10);
    printf("damage skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_SKILL,ACROBATICS,-1,SELF,0,10),11);
    printf("restore skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    /* a load during a Fortify Acrobatics of 20: the saved effects give the share again */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,60,20),9);
    {static unsigned char saved[8192];int bytes=AW_EffectsExport(saved,sizeof(saved));
#if SPLIT
     int i;for(i=0;i<27;i++)aw_character.skill_mod[i]=7;aw_character.skill_mod_generation=12345;   /* the last game's */
#endif
     AW_EffectsImport(saved,bytes);}
    printf("load skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    AW_LevelupSkillRaise(&rules,&k,&aw_character,ACROBATICS,AW_RAISE_USAGE);
    printf("load-raise skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    wait_s(60);
    printf("load-end skill %d base %d\n",aw_character.skills[ACROBATICS],AW_MwscriptPlayerSkillBase(ACROBATICS));
    /* training Alchemy under a Fortify Intelligence of 20 and a Fortify Alchemy of 30 (aw_dialwin.c train: the skill's
     * read against the governing attribute's; the price takes the same skill read) */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,INTELLIGENCE,SELF,60,20),12);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ALCHEMY,-1,SELF,60,30),13);
    {int base=AW_MwscriptPlayerSkillBase(ALCHEMY),attribute=AW_MwscriptPlayerAttribute(INTELLIGENCE);
     printf("training skill %d base %d attribute %d trainable %d\n",aw_character.skills[ALCHEMY],base,attribute,
            !(base>=attribute));}
    printf("renewed %lu\n",recasts_renewed);
    return 0;
}
'''


def cut(text, head, start=0):
    """HEAD's function or block, from its head to its closing brace, as the engine has it."""
    start = text.index(head, start)
    depth, at = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def read(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def slices():
    """The host functions the harness runs and the recast step, as the engine tree has them (absent ones left out)."""
    host = read('aw_mwhost.c')
    parts = [cut(host, head) for head in HOST]
    if SKILL_BASE in host:
        parts += ['#define HAVE_SKILL_BASE 1', cut(host, SKILL_BASE)]
    parts.append(cut(host, ATTRIBUTE))
    land = cut(host, LAND)
    recast = cut(land, RECAST) if RECAST in land else ''
    return '\n'.join(parts) + '\n', recast + '\n'


@unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
class StatRulesNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-stat-rules-'))
        try:
            host, recast = slices()
            (tmp / 'host_slice.c').write_text(host, encoding='utf-8')
            (tmp / 'recast.inc').write_text(recast, encoding='utf-8')
            (tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-fsanitize=address,undefined',
                                    '-fno-sanitize-recover=all', '-I' + str(SRC), '-I' + str(tmp), str(tmp / 'h.c'),
                                    str(SRC / 'aw_effects.c'), str(SRC / 'aw_levelup_rules.c'),
                                    str(SRC / 'aw_move_rules.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            if built.returncode:
                raise AssertionError(built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        cls.lines = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in out.splitlines() if ' ' in l}

    def words(self, name):
        w = self.lines[name].split()
        return {w[i]: w[i + 1] for i in range(0, len(w) - 1, 2)}

    # fails before: the same spell twice gave 60 and two entries
    def test_a_spell_cast_again_renews_it(self):
        self.assertEqual(self.lines['spell-twice'], 'strength 50 entries 1')

    def test_two_spells_stack(self):
        self.assertEqual(self.lines['two-spells'], 'strength 60 entries 2')

    def test_two_potions_stack_and_the_carry_limit_follows(self):
        w = self.words('potions')
        self.assertEqual((w['strength'], w['entries']), ('60', '2'))
        self.assertEqual(float(w['capacity']), float(w['mult']) * 60)   # Npc::getCapacity: modified Strength x 5
        self.assertEqual(float(w['before']), float(w['mult']) * 40)

    # fails before: two scrolls gave Acrobatics 2035 and a jump past one scroll's
    def test_a_second_icarian_scroll_renews_and_the_jump_is_one_scrolls(self):
        w = self.words('scrolls')
        self.assertEqual((w['acrobatics'], w['entries']), ('1035', '1'))
        self.assertEqual(w['jump'], w['at1035'])
        end = self.words('scrolls-end')
        self.assertEqual((end['acrobatics'], end['entries']), ('35', '0'))
        self.assertEqual(end['jump'], end['at35'])
        self.assertGreater(float(w['jump']), float(end['jump']))

    # fails before: the same caster's Drain twice took 20
    def test_another_casters_recast_renews_and_a_second_caster_stacks(self):
        self.assertEqual(self.lines['npc-twice'], 'strength 30 entries 1')
        self.assertEqual(self.lines['npc-other'], 'strength 20 entries 2')

    def test_other_effects_of_the_same_source_join_it(self):
        self.assertEqual(self.lines['merge'], 'strength 50 agility 50 entries 2')

    def test_a_drain_speed_slows_the_run(self):
        w = self.words('drain-speed')
        self.assertEqual(w['speed'], '30')
        self.assertEqual(w['run'], w['at30'])
        self.assertLess(float(w['run']), float(w['before']))

    # fails before: at 115 with the Fortify the raise was refused (raised 0, skill 115), and the end left 95
    def test_a_fortified_skill_still_rises_and_keeps_the_raise(self):
        self.assertEqual(self.lines['cap'], 'raised 1 skill 116 base 96')
        self.assertEqual(self.lines['cap-end'], 'skill 96 base 96')

    # fails before: at 1035 a use was refused (-1), no progress
    def test_a_skill_trains_under_the_icarian_scroll_against_its_base(self):
        w = self.words('progress')
        self.assertEqual(w['result'], '0')
        self.assertAlmostEqual(float(w['progress']), 1 / float(w['need']), places=3)   # one use of value 1

    # fails before: the Restore Skill restored nothing (25)
    def test_a_restore_skill_gives_back_a_damage_skill(self):
        self.assertEqual(self.lines['damage'], 'skill 25 base 35')
        self.assertEqual(self.lines['restore'], 'skill 35 base 35')

    # fails before: the base read 55 (the Fortify in it)
    def test_a_load_works_the_share_out_from_the_saved_effects(self):
        self.assertEqual(self.lines['load'], 'skill 55 base 35')
        self.assertEqual(self.lines['load-raise'], 'skill 56 base 36')
        self.assertEqual(self.lines['load-end'], 'skill 36 base 36')

    # fails before: the base read 70 and the attribute 40: "cannot train past Intelligence"
    def test_training_reads_the_base_skill_against_the_modified_attribute(self):
        self.assertEqual(self.lines['training'], 'skill 70 base 40 attribute 60 trainable 1')

    def test_the_recasts_are_counted(self):
        self.assertEqual(self.lines['renewed'], '3')   # spell-twice, scrolls, npc-twice


class StatRulesSource(unittest.TestCase):
    """Where the engine reads the base and where the modified value (the reads the harness does not run)."""

    def test_training_reads_the_base_skill_and_the_modified_attribute(self):
        win = read('aw_dialwin.c')
        self.assertIn('train_price[i]=AW_DialTrainingPrice(&table,AW_MwscriptPlayerSkillBase(train_skill[i]),', win)
        train = cut(win, 'static void train(int k){')
        self.assertIn('base=AW_MwscriptPlayerSkillBase(which)', train)
        self.assertIn('base>=AW_MwscriptPlayerAttribute(attribute)', train)
        self.assertIn('return aw_character.valid && attribute>=0 && attribute<8?(int)player_attribute(attribute):0;',
                      cut(read('aw_mwhost.c'), ATTRIBUTE))

    def test_the_rank_requirement_reads_the_base_skills(self):
        conditions = cut(read('aw_mwhost.c'), 'static int live_function(const aw_glut_cond_t *c,unsigned fn,long *out){')
        self.assertIn('base_skills[k]=(short)AW_CHARACTER_SKILL_BASE(&aw_character,k);', conditions)
        self.assertIn('aw_character.attributes,base_skills,', conditions)

    def test_the_levelling_rules_read_the_base(self):
        rules = read('aw_levelup_rules.c')
        self.assertIn('AW_CHARACTER_SKILL_BASE(c,skill)>=100)return 0;', rules)
        self.assertIn('need=AW_LevelupRequirement(r,k,skill,AW_CHARACTER_SKILL_BASE(c,skill));', rules)
        self.assertIn('change=AW_CrimeJailSkill(sk,AW_CHARACTER_SKILL_BASE(&aw_character,sk));', read('aw_crime.c'))
        # dbg levelup use / raise and its status rows show the base the progress counts on, and the value with the
        # effects beside it while an effect moves it
        levelup = read('aw_levelup.c')
        self.assertIn('(long)AW_CHARACTER_SKILL_BASE(&aw_character,sk),(long)(aw_character.progress[sk]*100)', levelup)
        self.assertEqual(levelup.count('Con_Printf(" (modified %ld)"'), 2)

    def test_an_items_cast_has_its_own_source_and_potions_share_one(self):
        cast = read('aw_cast.c')
        self.assertIn('src=AW_EffectsItemSource(it->id,-1);', cast)
        self.assertIn('k=AW_EffectsItemSource(NULL,item);', cast)
        self.assertIn('int src=AW_EffectsItemSource(id,item);', cast)
        # a potion, an ingredient and an alchemy brew land on the one item source: they stack
        self.assertGreaterEqual(read('aw_alchemy.c').count('AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM)'), 3)

    def test_the_movement_reads_the_modified_values_never_below_0(self):
        move = read('aw_move.c')
        self.assertIn('in->speed=attribute(AW_SPD);in->strength=attribute(AW_STR);', move)
        self.assertIn('return (float)(v>0?v:0);', cut(move, 'static float attribute(int i) {'))
        self.assertIn('in->acrobatics=aw_character.skills[SKILL_ACROBATICS]>0?aw_character.skills[SKILL_ACROBATICS]:0;',
                      move)
        # the air move's factor reads the same modified Acrobatics, never below 0
        self.assertIn('(float)aw_character.skills[SKILL_ACROBATICS]:0);', move)

    def test_a_fighters_sheet_takes_its_records_modified_stats(self):
        body = cut(read('aw_actorhealth.c'), 'void AW_ActorRecordToSheet(const aw_actor_t *a,aw_fighter_t *f){')
        self.assertIn('f->attributes[i]=(unsigned char)(v>255?255:v);', body)
        self.assertIn('f->skills[i]=(unsigned char)(v>255?255:v);', body)


if __name__ == '__main__':
    unittest.main()
