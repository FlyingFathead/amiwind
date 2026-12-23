# SPDX-License-Identifier: GPL-2.0-only
"""The player's attribute and skill parts kept apart, and casts that renew after a load (PLAYER-FORTIFY-END-AS-DAMAGE-61,
MAGIC-STAT-EFFECTS-IN-RULES-72).

OpenMW 0.53 keeps each attribute and skill as three numbers (apps/openmw/mwmechanics/stat.cpp 119-189): the base, the
modifier and the damage. A Fortify raises the modifier and its end lowers it again (a modifier that would go below 0
is 0 and the rest damage); a Drain, an Absorb on its target and a Damage are damage; a Drain's end and a Restore take
back damage, as much as there is (spelleffects.cpp 87-137 and the removal 1155-1207). The engine kept the player's
record as one number (modifier less damage) and the sheet took it apart by guess: an ended Fortify Attribute was kept
as a modifier raised for good with as much damage, so a Restore Attribute afterwards gave the Fortify back for good; a
Restore was held back by the race's and birthsign's modifier and by a running Fortify; a Damage Skill went into the base
at a load. A cast by another character renewed only until a save (its caster was not saved); a per-second effect's last
part of a point was lost when it was cast again; a character preset in play took a running Fortify Skill into the base;
an item another character used stacked on every use.

The harness runs the engine's own code: the host's player_record, player_store, player_attribute, the skill reads and the
load's conversion of an older save (player_parts_loaded) cut out of aw_mwhost.c as they are, the recast step cut out of
its AW_MwscriptLandFrom, the preset's keeping of the parts cut out of aw_character.c, the effects pool (aw_effects.c)
and the levelling rules (aw_levelup_rules.c). The save's own round trip of the skills' parts runs through the save codec
(tests/aga_stat_parts_codec_test.c). Against the engine before the change both build (what it lacks is left out) and
the lines marked so show the old numbers. AMIWIND_RUNTIME_SOURCE names another engine tree."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_magic_stat_rules_native import ATTRIBUTE, HOST, LAND, NATIVE, RECAST, SKILL_BASE, SRC, cut, read

PARTS_LOADED = 'static void player_parts_loaded(void){'
KEPT = ('static void skills_kept(const aw_character_t *old,aw_character_t *c){',
        'static void attributes_kept(const aw_character_t *old,aw_character_t *c){')
NPC_ITEM_CAST = 'static int npc_item_cast('

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_character.h"
#include "aw_levelup.h"
#ifdef AW_EFFECTS_DAMAGE_STATS
#define APART 1
#else
#define APART 0
#endif
struct edict_s {struct {float health,flags;} v;};
typedef struct edict_s edict_t;
#define FL_GODMODE 64
#define AW_Vanished(e) 0
edict_t *sv_player;
aw_character_t aw_character;
aw_race_t aw_races[16];aw_birth_t aw_births[16];
int aw_race_count=1,aw_birth_count=1;
static aw_actor_t you;
aw_actor_t *AW_ActorPlayer(void){return &you;}
static void creation_spells(aw_actor_t *a){(void)a;}
float AW_LevelupMagickaMult(void){return 1.0f;}
float AW_CombatGodHealth(int god,float before,float after,float maximum){(void)god;(void)before;(void)maximum;return after;}
void AW_MwvmStateChanged(void){}
static unsigned long god_health_held,parts_converted;
int AW_EffectsItemSource(const char *id,int row) __attribute__((weak));
#include "host_slice.c"
#include "kept_slice.c"
#include "npc.inc"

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
static void on_you(uint32_t by,aw_spell_effect_t e,int source){
    aw_actor_t *a=player_record();cast_on(a,by,&e,1,e.range,source);player_store(a);
}
static void tick(float seconds){aw_actor_t *a=player_record();AW_EffectsTick(a,seconds);player_store(a);}
static void wait_s(int seconds){int i;for(i=0;i<seconds;i++)tick(1.0f);}
static aw_spell_effect_t fx(int effect,int skill,int attribute,int range,int seconds,int magnitude){
    aw_spell_effect_t e;
    memset(&e,0,sizeof(e));e.effect=(int16_t)effect;e.skill=(signed char)skill;e.attribute=(signed char)attribute;
    e.range=(unsigned char)range;e.duration=(unsigned short)seconds;
    e.magnitude_min=e.magnitude_max=(unsigned short)magnitude;
    return e;
}
#define SELF 0
#define TARGET 2
#define DRAIN_ATTRIBUTE 17
#define DAMAGE_ATTRIBUTE 22
#define DAMAGE_SKILL 26
#define RESTORE_ATTRIBUTE 74
#define RESTORE_SKILL 78
#define FORTIFY_ATTRIBUTE 79
#define FORTIFY_SKILL 83
#define STRENGTH 0
#define AGILITY 3
#define SPEED 4
#define ACROBATICS 20
#define POTION AW_EFFECT_SOURCE_ITEM
#define YOU AW_ACTOR_PLAYER_REF
#define NPC 0x300u

/* a character: race 0 with Strength +10, birthsign 0 with Agility +25 (their modifiers on the sheet, as the rebuild
 * gives them); every attribute 40, every skill 30, Acrobatics 35 */
static void fresh(void){
    int i;
    memset(aw_races,0,sizeof(aw_races));memset(aw_births,0,sizeof(aw_births));
    aw_races[0].modifiers[STRENGTH]=10;aw_births[0].modifiers[AGILITY]=25;
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;aw_character.level=1;
    for(i=0;i<8;i++){aw_character.attributes[i]=40;aw_character.modifiers[i]=(short)(aw_races[0].modifiers[i]+aw_births[0].modifiers[i]);}
    for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.skills[ACROBATICS]=35;
    for(i=0;i<3;i++)aw_character.maximum[i]=aw_character.current[i]=100;
    memset(&you,0,sizeof(you));you.reference=YOU;
    AW_EffectsReset();
}
static void sheet(const char *label,int i){
    printf("%s value %.0f modifier %d damage %d\n",label,player_attribute(i),aw_character.modifiers[i],aw_character.damage[i]);
}
static void skill(const char *label,int i){
    printf("%s skill %d base %d\n",label,aw_character.skills[i],AW_MwscriptPlayerSkillBase(i));
}
/* a save and its load: the effects through their block (AW_EffectsExport / Import), the sheet as the save codec gives
 * it back (tests/aga_stat_parts_codec_test.c: the skills' parts with the feature bit, PARTS 1; before the change, and in
 * an older save, the skills' share is not in the save), then the load's conversion */
static void save_load(int parts){
    static unsigned char saved[8192];int bytes=AW_EffectsExport(saved,sizeof(saved));aw_character_t kept=aw_character;
    AW_EffectsImport(saved,bytes);
    aw_character=kept;aw_character.skill_mod_generation=12345;   /* the last game's */
#if APART
    aw_character.skill_parts_saved=parts;
    if(!parts){memset(aw_character.skill_mod,0,sizeof(aw_character.skill_mod));
               memset(aw_character.skill_damage,0,sizeof(aw_character.skill_damage));}
#else
    (void)parts;memset(aw_character.skill_mod,0,sizeof(aw_character.skill_mod));
#endif
    loaded();
}
/* a preset in play (dbg aw hors, a direct start's character) as aw_character.c's preset() builds the new sheet:
 * the parts kept from the old one, then AW_CharacterRebuild's base skills with the share on top and the race's and
 * birthsign's modifiers, then the attributes' parts kept */
static void preset_in_play(void){
    aw_character_t c;int i;
    memset(&c,0,sizeof(c));c.valid=1;c.level=1;c.race=0;c.birth=0;
    keep_skills(&aw_character,&c);
    for(i=0;i<27;i++)c.skills[i]=(short)(30+(i==ACROBATICS?5:0)+c.skill_mod[i]);
    for(i=0;i<8;i++){c.attributes[i]=40;c.modifiers[i]=(short)(aw_races[0].modifiers[i]+aw_births[0].modifiers[i]);c.damage[i]=0;}
    for(i=0;i<3;i++)c.maximum[i]=c.current[i]=100;
    keep_attributes(&aw_character,&c);
    aw_character=c;
}

int main(void){
    printf("apart %d\n",APART);
    /* a Fortify Strength of 10 for 5 seconds ends; then a Restore Strength of 10 */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,5,10),5);
    sheet("fortify",STRENGTH);
    wait_s(5);sheet("fortify-end",STRENGTH);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_ATTRIBUTE,-1,STRENGTH,SELF,0,10),6);sheet("fortify-end-restore",STRENGTH);
    /* a Drain Agility of 10 (a potion's) on the birthsign's +25, then a Restore Agility of 10 */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(DRAIN_ATTRIBUTE,-1,AGILITY,SELF,30,10),POTION);sheet("drain-sign",AGILITY);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_ATTRIBUTE,-1,AGILITY,SELF,0,10),6);sheet("drain-sign-restore",AGILITY);
    wait_s(30);sheet("drain-sign-end",AGILITY);
    /* a Fortify Speed of 20 and a Drain Speed of 10 running, then a Restore Speed of 10; then both end */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,SPEED,SELF,60,20),5);
    on_you(AW_EFFECT_NO_CASTER,fx(DRAIN_ATTRIBUTE,-1,SPEED,SELF,60,10),POTION);sheet("fortify-drain",SPEED);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_ATTRIBUTE,-1,SPEED,SELF,0,10),6);sheet("fortify-drain-restore",SPEED);
    wait_s(60);sheet("fortify-drain-end",SPEED);
    /* a Damage Skill of 10 on Acrobatics through a save and its load, then a Restore Skill of 10 */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(DAMAGE_SKILL,ACROBATICS,-1,SELF,0,10),10);skill("damage-skill",ACROBATICS);
    save_load(1);skill("damage-skill-load",ACROBATICS);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_SKILL,ACROBATICS,-1,SELF,0,10),11);skill("damage-skill-restore",ACROBATICS);
    /* another's Drain Strength of 10 on the player, a save and its load, then the same cast again */
    fresh();on_you(NPC,fx(DRAIN_ATTRIBUTE,-1,STRENGTH,TARGET,30,10),7);save_load(1);
    on_you(NPC,fx(DRAIN_ATTRIBUTE,-1,STRENGTH,TARGET,30,10),7);
    printf("recast-load value %.0f entries %d\n",player_attribute(STRENGTH),AW_EffectsCountOn(YOU));
    wait_s(30);sheet("recast-load-end",STRENGTH);
    /* another character's magic item (a Drain Speed of 10) used twice on the player, with the source its cast gives */
    fresh();on_you(NPC,fx(DRAIN_ATTRIBUTE,-1,SPEED,TARGET,30,10),npc_item_source());
    on_you(NPC,fx(DRAIN_ATTRIBUTE,-1,SPEED,TARGET,30,10),npc_item_source());
    printf("npc-item value %.0f entries %d\n",player_attribute(SPEED),AW_EffectsCountOn(YOU));
    /* two potions another character drinks: they stack, as the player's */
    {aw_actor_t npc;aw_spell_effect_t e=fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10);
     memset(&npc,0,sizeof(npc));npc.reference=NPC;npc.attr_base[STRENGTH]=40;
     cast_on(&npc,NPC,&e,1,SELF,POTION);cast_on(&npc,NPC,&e,1,SELF,POTION);
     printf("npc-potions value %d entries %d\n",npc.attr_base[STRENGTH]+npc.attr_mod[STRENGTH],AW_EffectsCountOn(NPC));}
    /* another's Damage Strength of 1 a second, 2.5 seconds of it, then the same cast again */
    fresh();on_you(NPC,fx(DAMAGE_ATTRIBUTE,-1,STRENGTH,TARGET,10,1),14);
    tick(.5f);tick(.5f);tick(.5f);tick(.5f);tick(.5f);sheet("carry",STRENGTH);
    on_you(NPC,fx(DAMAGE_ATTRIBUTE,-1,STRENGTH,TARGET,10,1),14);sheet("carry-recast",STRENGTH);
    /* a preset in play during a Fortify Acrobatics of 20 and a Fortify Strength of 10; then both end */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_SKILL,ACROBATICS,-1,SELF,60,20),9);
    on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,STRENGTH,SELF,60,10),5);
    preset_in_play();skill("preset",ACROBATICS);sheet("preset-strength",STRENGTH);
    wait_s(60);skill("preset-end",ACROBATICS);sheet("preset-end-strength",STRENGTH);
    /* an older save made after a Fortify Strength of 10 ended (the sheet as the rule before kept it) */
    fresh();aw_character.modifiers[STRENGTH]=20;aw_character.damage[STRENGTH]=10;save_load(0);
    sheet("old-ended",STRENGTH);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_ATTRIBUTE,-1,STRENGTH,SELF,0,10),6);sheet("old-ended-restore",STRENGTH);
    /* an older save made during a Fortify Speed of 20 and a Drain Speed of 10 (the drain outweighed: no damage kept) */
    fresh();on_you(AW_EFFECT_NO_CASTER,fx(FORTIFY_ATTRIBUTE,-1,SPEED,SELF,60,20),5);
    on_you(AW_EFFECT_NO_CASTER,fx(DRAIN_ATTRIBUTE,-1,SPEED,SELF,60,10),POTION);
    aw_character.modifiers[SPEED]=10;aw_character.damage[SPEED]=0;save_load(0);
    sheet("old-drain",SPEED);
    on_you(AW_EFFECT_NO_CASTER,fx(RESTORE_ATTRIBUTE,-1,SPEED,SELF,0,10),6);sheet("old-drain-restore",SPEED);
    wait_s(60);sheet("old-drain-end",SPEED);
    printf("converted %lu\n",parts_converted);
    printf("renewed %lu\n",recasts_renewed);
    return 0;
}
'''

# the engine's pieces the harness needs that an engine before the change lacks: its behaviour then
FALLBACK_SKILL_BASE = '\nint AW_MwscriptPlayerSkillBase(int which){return AW_MwscriptPlayerSkill(which,0);}\n'
FALLBACK_LOADED = '\nstatic void loaded(void){}\n'
FALLBACK_KEPT = ('\nstatic void keep_skills(const aw_character_t *old,aw_character_t *c){(void)old;(void)c;}\n'
                 'static void keep_attributes(const aw_character_t *old,aw_character_t *c){(void)old;(void)c;}\n')


def slices():
    """The host functions, the preset's keeping, the recast step and the item source as the engine tree has them."""
    host = read('aw_mwhost.c')
    parts = [cut(host, head) for head in HOST]
    parts.append(cut(host, SKILL_BASE) if SKILL_BASE in host else FALLBACK_SKILL_BASE)
    parts.append(cut(host, ATTRIBUTE))
    if PARTS_LOADED in host:
        parts += [cut(host, PARTS_LOADED), 'static void loaded(void){player_parts_loaded();}']
    else:
        parts.append(FALLBACK_LOADED)
    character = read('aw_character.c')
    if all(head in character for head in KEPT):
        kept = '\n'.join(cut(character, head) for head in KEPT) + (
            '\nstatic void keep_skills(const aw_character_t *old,aw_character_t *c){skills_kept(old,c);}'
            '\nstatic void keep_attributes(const aw_character_t *old,aw_character_t *c){attributes_kept(old,c);}\n')
    else:
        kept = FALLBACK_KEPT
    land = cut(host, LAND)
    recast = cut(land, RECAST) if RECAST in land else ''
    own = 'AW_EffectsItemSource(' in cut(read('aw_cast.c'), NPC_ITEM_CAST)
    npc = ('static int npc_item_source(void){return %s;}\n' %
           ('AW_EffectsItemSource("bm_ring_drain",7)' if own else 'AW_EFFECT_SOURCE_ITEM'))
    return '\n'.join(parts) + '\n', kept, recast + '\n', npc


@unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
class StatPartsNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-stat-end-'))
        try:
            host, kept, recast, npc = slices()
            for name, text in (('host_slice.c', host), ('kept_slice.c', kept), ('recast.inc', recast),
                               ('npc.inc', npc), ('h.c', HARNESS)):
                (tmp / name).write_text(text, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-fsanitize=address,undefined',
                                    '-fno-sanitize-recover=all', '-I' + str(SRC), '-I' + str(tmp), str(tmp / 'h.c'),
                                    str(SRC / 'aw_effects.c'), str(SRC / 'aw_levelup_rules.c'), '-lm',
                                    '-o', str(tmp / 'h')], capture_output=True, text=True)
            if built.returncode:
                raise AssertionError(built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        cls.lines = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in out.splitlines() if ' ' in l}

    # fails before: the end was kept as a modifier of 20 with a damage of 10
    def test_a_fortify_attribute_that_ends_leaves_no_damage(self):
        self.assertEqual(self.lines['fortify'], 'value 60 modifier 20 damage 0')
        self.assertEqual(self.lines['fortify-end'], 'value 50 modifier 10 damage 0')
        self.assertEqual(self.lines['fortify-end-restore'], 'value 50 modifier 10 damage 0')

    # fails before: the Restore gave nothing back (55), held by the birthsign's +25
    def test_a_restore_gives_back_a_drain_over_the_birthsigns_modifier(self):
        self.assertEqual(self.lines['drain-sign'], 'value 55 modifier 25 damage 10')
        self.assertEqual(self.lines['drain-sign-restore'], 'value 65 modifier 25 damage 0')
        self.assertEqual(self.lines['drain-sign-end'], 'value 65 modifier 25 damage 0')

    # fails before: the Restore gave nothing back (50) while the Fortify ran
    def test_a_restore_gives_back_a_drain_while_a_fortify_runs(self):
        self.assertEqual(self.lines['fortify-drain'], 'value 50 modifier 20 damage 10')
        self.assertEqual(self.lines['fortify-drain-restore'], 'value 60 modifier 20 damage 0')
        self.assertEqual(self.lines['fortify-drain-end'], 'value 40 modifier 0 damage 0')

    # fails before: after the load the damage was in the base (25) and the Restore gave nothing back
    def test_a_damage_skill_stays_damage_through_a_save_and_its_load(self):
        self.assertEqual(self.lines['damage-skill'], 'skill 25 base 35')
        self.assertEqual(self.lines['damage-skill-load'], 'skill 25 base 35')
        self.assertEqual(self.lines['damage-skill-restore'], 'skill 35 base 35')

    # fails before: the caster was not saved, so the cast after the load stacked (30, two entries)
    def test_another_casters_recast_renews_after_a_load(self):
        self.assertEqual(self.lines['recast-load'], 'value 40 entries 1')
        self.assertEqual(self.lines['recast-load-end'], 'value 50 modifier 10 damage 0')

    # fails before: every use of another character's item stacked (30, two entries)
    def test_another_characters_item_used_again_renews(self):
        self.assertEqual(self.lines['npc-item'], 'value 30 entries 1')

    def test_another_characters_potions_stack_as_the_players(self):
        self.assertEqual(self.lines['npc-potions'], 'value 60 entries 2')

    # fails before: the recast dropped the half point the first cast had built up (48)
    def test_a_per_second_effect_cast_again_gives_its_last_part_of_a_point(self):
        self.assertEqual(self.lines['carry'], 'value 48 modifier 10 damage 2')
        self.assertEqual(self.lines['carry-recast'], 'value 47 modifier 10 damage 3')

    # fails before: the preset took the Fortify Skill off the base (15) and the Fortify Attribute's end below the race's
    def test_a_preset_in_play_keeps_the_running_effects_share(self):
        self.assertEqual(self.lines['preset'], 'skill 55 base 35')
        self.assertEqual(self.lines['preset-strength'], 'value 60 modifier 20 damage 0')
        self.assertEqual(self.lines['preset-end'], 'skill 35 base 35')
        self.assertEqual(self.lines['preset-end-strength'], 'value 50 modifier 10 damage 0')

    # fails before: the older save's ended Fortify stayed a modifier of 20 with a damage of 10
    def test_an_older_saves_ended_fortify_is_taken_apart_at_its_load(self):
        self.assertEqual(self.lines['old-ended'], 'value 50 modifier 10 damage 0')
        self.assertEqual(self.lines['old-ended-restore'], 'value 50 modifier 10 damage 0')

    # fails before: the older save's outweighed Drain had no damage, so the Restore gave nothing back (50)
    def test_an_older_saves_outweighed_drain_is_damage_at_its_load(self):
        self.assertEqual(self.lines['old-drain'], 'value 50 modifier 20 damage 10')
        self.assertEqual(self.lines['old-drain-restore'], 'value 60 modifier 20 damage 0')
        self.assertEqual(self.lines['old-drain-end'], 'value 40 modifier 0 damage 0')
        self.assertEqual(self.lines['converted'], '2')

    def test_the_recasts_are_counted(self):
        self.assertEqual(self.lines['renewed'], '3')   # recast-load, npc-item, carry-recast (before: carry-recast)


@unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
class StatPartsCodec(unittest.TestCase):
    """The skills' parts through the save codec (AWS4 feature 32768)."""

    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        tmp = Path(tempfile.mkdtemp(prefix='aw-stat-parts-codec-'))
        try:
            out = tmp / 'out.txt'
            NativeSourceTests.compile_run(
                cls('test_a_save_without_parts_is_as_before'), 'aga_stat_parts_codec_test.c',
                [SRC / n for n in ('aw_character.c', 'aw_story.c', 'aw_state.c', 'aw_save_codec.c', 'aw_clock.c',
                                   'aw_levelup_rules.c')],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'], arguments=[str(out)])
            cls.lines = {l.split(' ', 1)[0]: l.split(' ', 1)[1]
                         for l in out.read_text(encoding='ascii').splitlines() if ' ' in l}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_save_without_parts_is_as_before(self):
        w = self.lines['plain'].split()
        self.assertEqual(dict(zip(w[::2], w[1::2]))['saved'], '0')

    # fails before: the share and the damage were not saved (mod 0, damage -1)
    def test_the_skills_parts_come_back_from_the_save(self):
        self.assertRegex(self.lines['parts'],
                         r'^ok 1 acrobatics \d+ mod -10 damage 10 alchemy \d+ mod 20 strength-damage 5 saved 1$')

    def test_the_parts_cost_their_bytes_only_when_used(self):
        w = self.lines['bytes'].split()
        self.assertGreater(int(w[3]), int(w[1]))


class StatPartsSource(unittest.TestCase):
    """The wiring the harness does not run."""

    def has(self, text, line):
        self.assertTrue(line in text, 'missing: ' + line)
        return text.index(line)

    def test_the_player_store_takes_the_damage_apart(self):
        store = cut(read('aw_mwhost.c'), HOST[1])
        self.has(store, 'AW_EffectsPlayerDamage());')
        self.has(store, 'aw_character.skill_damage[i]=AW_EffectsPlayerDamage()[8+i];')

    def test_a_scripts_set_or_mod_on_the_player_moves_his_damage(self):
        self.has(read('aw_mwhost.c'),
                 'if(a->reference==AW_ACTOR_PLAYER_REF && (verb==AWV_SET || verb==AWV_MOD))player_damage_set(a,stat);')

    def test_the_preset_keeps_the_parts_around_the_rebuild(self):
        character = read('aw_character.c')
        body = cut(character, 'static int preset(')
        kept, rebuilt = self.has(body, 'skills_kept(&aw_character,&c);'), self.has(body, 'AW_CharacterRebuild(&c)')
        self.assertLess(kept, rebuilt)
        self.assertLess(rebuilt, self.has(body, 'attributes_kept(&aw_character,&c);'))
        self.has(cut(character, 'int AW_CharacterRebuild(aw_character_t *c)'), '+c->skill_mod[i];')
        self.has(cut(character, 'int AW_CharacterSet('), 'attributes_kept(c,&trial);')

    def test_an_npc_item_lands_with_its_own_source(self):
        cast = cut(read('aw_cast.c'), NPC_ITEM_CAST)
        self.has(cast, 'src=AW_EffectsItemSource(id,item);')
        self.assertFalse('AW_EFFECT_SOURCE_ITEM' in cast, 'an NPC item still lands on the potions\' source')
        self.has(read('aw_combat.c'), 'AW_CombatReach(&aw_combat_settings,&s->f)*SCALE,s->mi[k].item)')

    def test_the_load_converts_an_older_save_once_the_effects_are_in(self):
        importer = cut(read('aw_mwhost.c'), 'static void actors_import(const unsigned char *data,int bytes){')
        self.assertLess(self.has(importer, 'AW_EffectsImport('), self.has(importer, 'if(data)player_parts_loaded();'))

    def test_the_stats_window_colours_by_the_base(self):
        win = read('aw_statswin.c')
        self.has(win, 'stat_colour(s->attributes[i],s->base[i],gold)')
        self.has(win, 'stat_colour(s->skills[r],s->skill_base[r],gold)')


if __name__ == '__main__':
    unittest.main()
