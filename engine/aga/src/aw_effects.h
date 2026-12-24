/* SPDX-License-Identifier: GPL-2.0-or-later
 * Active spell effects (SPELL-EFFECTS-57; docs/MWSCRIPT_BYTECODE.md "Spell effects: the design", docs/MAGIC_EFFECTS.md
 * "Active effects"). v0.0.57's first slice held Fortify, Drain, Damage and Restore on the player; v0.0.61 keeps any
 * magic effect of the game (its effect number 0..142, OpenMW's MGEF index) on any actor record, by the actor's
 * reference: the player and the NPCs and creatures a spell lands on.
 *
 * Rules from OpenMW 0.51 (apps/openmw/mwmechanics/activespells.cpp, spelleffects.cpp applyMagicEffect,
 * components/esm3/loadmgef.cpp), written independently:
 * - an effect that is not "applied once" acts every second it is active, its magnitude a second (elemental damage,
 *   poison, sun damage, Damage and Restore of a stat, Absorb Health/Magicka/Fatigue, the disintegrations, the cures);
 *   with no duration it acts once, its whole magnitude;
 * - every other effect is applied once when it lands and undone when it ends: Fortify and Drain move the stat,
 *   Absorb Attribute/Skill drain the target; the rest (Light, Levitate, Shield, Feather, Night Eye, ...) only add
 *   their magnitude to the actor's effect magnitudes, which the engine's systems read (AW_EffectsMagnitude);
 * - effects on an actor whose record is not loaded do not tick (OpenMW updates only the actors in the active cells).
 * A fixed pool, no allocation: AW_EFFECTS_PLAYER entries at most on the player, AW_EFFECTS_MAX in all; a full pool
 * refuses a new effect (counted).
 * MAGIC-ACTIVE-EFFECTS-CAP-32-75: the original and OpenMW keep a list that grows, with no such limit; it was 32 on the
 * player here. The last fight alone passes that: Wraithguard 8, Sunder 5, Moon-and-Star 2, two Sujamma 4, the Amulet of
 * Heartheal 4 and fifteen healing potions 15 are 38, and past the limit a potion did nothing and neither did a
 * hostile spell that lasts. 64 for the player and still 32 for all the others together.
 *
 * Pure C, no engine headers (native tests: tests/test_mwscript.py EffectTests). */
#ifndef AW_EFFECTS_H
#define AW_EFFECTS_H
#include "aw_actorstate.h"

#define AW_EFFECTS_MAX 96          /* active effects at once, every actor together */
#define AW_EFFECTS_PLAYER 64       /* of them at most on the player; the rest stay for the NPCs */
#if AW_EFFECTS_PLAYER>=AW_EFFECTS_MAX || AW_EFFECTS_MAX>255
#error The share of the player must leave places for the others, and a saved game counts the effects in one byte
#endif
#define AW_EFFECT_COUNT 143        /* the game's magic effect numbers 0..142 */
#define AW_EFFECT_NO_ARG 0xFF
#define AW_EFFECT_NO_SOURCE 0xFFFF
/* v0.0.61 (PLAYER-CASTING-59): a constant effect (a worn item's Constant Effect enchantment, OpenMW activespells.cpp
 * Flag_Equipment) lands with SECONDS AW_EFFECT_CONSTANT and a SOURCE from AW_EFFECT_SOURCE_CONSTANT up (the item's
 * equipment slot added); it never ends on the clock (a per-second one acts each second) and goes with
 * AW_EffectsRemoveSource, undone as at an end. Saved like the others, with 1e7 seconds left. Sources below
 * AW_EFFECT_SOURCE_ITEM are spells (ASPT rows); from AW_EFFECT_SOURCE_ITEM up, the effects of a used or striking item. */
#define AW_EFFECT_CONSTANT (-1.0f)
#define AW_EFFECT_SOURCE_ITEM 0xF000
#define AW_EFFECT_SOURCE_CONSTANT 0xF800
/* v0.0.62 (MWSCRIPT-GAP-FUNCTIONS-62): a script's base modifier of an effect (OpenMW MagicEffects::modifyBase, by
 * SetResistFire and the like): a constant entry of this source, its magnitude may be below 0, saved as the others */
#define AW_EFFECT_SOURCE_SCRIPT 0xFFFE
/* v0.0.73 (DBG-LEVITATE-73): the debug command's own constant entry on the player (dbg levitate, aw_move.c): no worn
 * slot and no spell; never saved (AW_EffectsExport leaves it out), so a load or a New Game ends it */
#define AW_EFFECT_SOURCE_DEBUG 0xFFFD
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68 (v0.0.70; aw_spellstore.h): the always-active spells of an actor's list (an
 * ability, disease, blight or curse a script added; OpenMW 0.53 activespells.cpp update 296-308 keeps every such spell
 * of the list active with no end, Flag_SpellStore). Their effects that act once (Fortify, Drain) act on the record
 * itself, once when the spell joins the list and undone when it leaves (AW_EffectsStoreAct); those that act each second
 * (Restore, Damage) are constant entries of the pool whose source is the spell's ASPT row (AW_EffectsLandStore), gone
 * with AW_EffectsRemoveStore. An ability's own changes move base values (OpenMW Flag_AffectsBaseValues,
 * spelleffects.cpp 712-713, 733-738, 808-868 and their removal 1134-1190): Fortify Attribute and Fortify Skill raise
 * the base, Damage Health, Magicka and Fatigue lower base and current (modDynamicStat 77-85), Damage Skill the base;
 * its Drain, Restore and the other Fortify act as a cast's. The other effects of those spells (resistances, Water
 * Breathing, ...) are read from the list itself (aw_actorstate.h AW_ActorPassiveMagnitude). */
enum {AW_FX_DRAIN=0,AW_FX_DAMAGE=1,AW_FX_RESTORE=2,AW_FX_FORTIFY=3};
/* Some effect numbers the engine reads (OpenMW's MGEF indexes). */
enum {AW_EFFECT_WATER_BREATHING=0,AW_EFFECT_SWIFT_SWIM=1,AW_EFFECT_WATER_WALKING=2,AW_EFFECT_SHIELD=3,
      AW_EFFECT_FEATHER=8,AW_EFFECT_BURDEN=7,AW_EFFECT_JUMP=9,AW_EFFECT_LEVITATE=10,AW_EFFECT_SLOWFALL=11,
      AW_EFFECT_FIRE_DAMAGE=14,AW_EFFECT_SHOCK_DAMAGE=15,AW_EFFECT_FROST_DAMAGE=16,AW_EFFECT_POISON=27,
      AW_EFFECT_INVISIBILITY=39,AW_EFFECT_CHAMELEON=40,AW_EFFECT_LIGHT=41,AW_EFFECT_NIGHT_EYE=43,
      AW_EFFECT_CHARM=44,AW_EFFECT_PARALYZE=45,AW_EFFECT_SILENCE=46,AW_EFFECT_SOUND=48,AW_EFFECT_SUN_DAMAGE=135,
      AW_EFFECT_SPELL_ABSORPTION=67,   /* SPELL-ABSORPTION-NOT-IN-ENGINE-72 (aw_cast.h AW_CastProtection) */
      AW_EFFECT_REFLECT=68,            /* SPELL-EFFECTS-57 (aw_cast.h AW_CastProtection) */
      AW_EFFECT_DISPEL=57,             /* MAGIC-DISPEL-NO-EFFECT-72 (AW_EffectsDispel) */
      /* the Fight and Flee effects (MAGIC-FIGHT-FLEE-EFFECTS-NONE-72, aw_combat.h AW_CombatAiEffects) */
      AW_EFFECT_CALM_HUMANOID=49,AW_EFFECT_CALM_CREATURE=50,AW_EFFECT_FRENZY_HUMANOID=51,AW_EFFECT_FRENZY_CREATURE=52,
      AW_EFFECT_DEMORALIZE_HUMANOID=53,AW_EFFECT_DEMORALIZE_CREATURE=54,AW_EFFECT_RALLY_HUMANOID=55,
      AW_EFFECT_RALLY_CREATURE=56,AW_EFFECT_TURN_UNDEAD=101};

/* What an effect does to the stats: AW_FX_* (KIND) on the stat GROUP (0 attribute, 1 health, 2 magicka, 3 fatigue,
 * 4 skill), or -1 for an effect that only adds its magnitude. */
int AW_EffectKind(int effect,int *group);
/* 1 when the effect acts each second (not applied once). */
int AW_EffectPerSecond(int effect);
/* 1 when the effect is harmful: an attack when it lands on an actor (OpenMW's hardcoded harmful flag; the game
 * data's MGEF flags do not carry it). */
int AW_EffectHarmful(int effect);
/* 1 for a summoning effect (Summon Scamp 102 .. Summon Storm Atronach 116, Summon Centurion Sphere 134, the
 * expansions' 137 .. 142): while it is active on an actor, the creature its game setting names stands by that actor
 * (SUMMONED-CREATURES-62; aw_mwhost.c, rule from OpenMW 0.51 apps/openmw/mwmechanics/summoning.cpp). */
int AW_EffectSummon(int effect);
/* EFFECT-FIXED-FLAGS-MISSING-73: the flags the original engine fixes for an effect (the MGEF records carry only
 * Spellmaking 0x200, Enchanting 0x400 and Negative 0x800): the effect editors OR them into the record's flags. 0 for a
 * number outside 0..142. */
#define AW_EFFECT_FIXED_SKILL 0x1u
#define AW_EFFECT_FIXED_ATTRIBUTE 0x2u
#define AW_EFFECT_FIXED_NO_DURATION 0x4u
#define AW_EFFECT_FIXED_NO_MAGNITUDE 0x8u
#define AW_EFFECT_FIXED_SELF 0x40u
#define AW_EFFECT_FIXED_TOUCH 0x80u
#define AW_EFFECT_FIXED_TARGET 0x100u
#define AW_EFFECT_FIXED_APPLIED_ONCE 0x1000u
unsigned AW_EffectFixedFlags(int effect);
/* 1 for an Absorb (Attribute 85, Health 86, Magicka 87, Fatigue 88, Skill 89). */
int AW_EffectAbsorb(int effect);
/* The AWA_* stat of a GROUP and its ARG (attribute or skill index); -1 when it has none. */
int AW_EffectStat(int group,int arg);

void AW_EffectsReset(void);
/* An effect lands on A: EFFECT 0..142, ARG its attribute or skill (AW_EFFECT_NO_ARG), MAGNITUDE rolled already
 * (>= 0), SECONDS its duration (0: once), SOURCE the spell (ASPT row) or AW_EFFECT_NO_SOURCE. An effect that acts
 * each second with no duration acts at once; one applied once with no duration does nothing. 1 taken, 0 refused. */
int AW_EffectsLand(aw_actor_t *a,int effect,int arg,float magnitude,float seconds,int source);
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72 (v0.0.72): the same, cast by CASTER (a reference, AW_ACTOR_PLAYER_REF the player,
 * AW_EFFECT_NO_CASTER not known). An Absorb (AW_EffectAbsorb) cast by another keeps its caster, who gains what A loses
 * (OpenMW 0.53 spelleffects.cpp applyActorMagicEffect 872-930, the removal 1193-1207, read, not copied): Absorb Health,
 * Magicka and Fatigue take the magnitude from A each second and add it to the caster's current, never past its maximum
 * unless it was past it already, then kept (adjustDynamicStat: stat.cpp setCurrent 69-91); Absorb Attribute and Skill
 * drain A's and raise the caster's modifier while they last (fortifyAttribute, fortifySkill: a creature has no skills),
 * both undone at their end, by every way an entry ends (the clock, a Dispel, a removal, A's death: AW_EffectsForget). A
 * dead caster's Absorbs end (actors.cpp 1849 purgeSpellEffects): one that acts each second takes nothing more, an
 * Attribute or Skill one is undone. A caster not loaded gains nothing (worldModel getPtr finds none); the Absorb acts on
 * A all the same. A worn item's constant Absorb and one cast on oneself keep no caster. */
#define AW_EFFECT_NO_CASTER 0u
int AW_EffectsLandBy(aw_actor_t *a,int effect,int arg,float magnitude,float seconds,int source,uint32_t caster);
/* MAGIC-STAT-EFFECTS-IN-RULES-72 (v0.0.76): WHAT STACKS, as OpenMW 0.53 mwmechanics/activespells.cpp addToSpells
 * 484-503 and spellcasting.cpp 233-236, 315-320, 391-395 (read, not copied). A potion and an ingredient are
 * Flag_Stackable: every drink adds its own effects, so two Fortify Strength potions add twice; their SOURCE is
 * AW_EFFECT_SOURCE_ITEM. A spell (SOURCE its ASPT row) and an item's enchantment (a scroll, a used item, a weapon's or a
 * round's strike: SOURCE AW_EffectsItemSource, its record's own) are not: cast again on the same one by the same caster,
 * the effects already active from it end (undone, as at their end) and the new ones land, so a recast renews the spell
 * and never doubles it; when none of its effects already active is one of the new ones (another range of the same
 * spell), the new ones join them (merge). Different spells, different items and different casters stack. */
/* 1 when SOURCE's effects stack (a potion's, an ingredient's, an unknown source); 0 a spell's or an item's own */
int AW_EffectsStacks(int source);
/* an item's own SOURCE: AW_EFFECT_SOURCE_ITEM + 1 + a hash of its record ID (any case; else of its actor-table ROW)
 * below AW_EFFECT_SOURCE_CONSTANT; AW_EFFECT_SOURCE_ITEM when it has neither. Such entries are an item's as
 * AW_EFFECT_SOURCE_ITEM's are (never a spell's: no Dispel takes them). Two records whose hashes meet (one in 2047) share
 * it: a recast of one then renews the other's. */
int AW_EffectsItemSource(const char *id,int row);
/* the recast's end of the old effects on A: when SOURCE does not stack and an entry of A from SOURCE by CASTER (not a
 * worn item's, not an always-active spell's) is one of the N new EFFECTS with its ARGS (-1 none), every entry of A from
 * SOURCE by CASTER ends, undone as at its end (one that acts each second gives out its last part of a point, rounded, as
 * at its end). How many ended. The caster is saved with the game (AWEF version 4, kind 8): after a load the same caster's recast
 * renews the spell; a save of an older engine kept only an Absorb's and a Soultrap's, so after its load another's spell
 * cast before the save is not met by its caster's recast and the recast adds once. The player's own spells on himself
 * are cast with no caster and are always met. */
int AW_EffectsRecast(aw_actor_t *a,int source,uint32_t caster,const int *effects,const int *args,int n);
/* OWNER's skill modifiers from its active effects (aw_character.h skill_mod): each skill's Fortify Skill entries less
 * its Drain and Absorb Skill entries, plus what its own Absorb Skill on another gains it; none that acts each second (a
 * Damage Skill's is lost by a load of an older save), none of an always-active spell. A pass over the pool: after the
 * load of a save that holds no skill parts (aw_character.h skill_parts_saved). */
void AW_EffectsSkillMods(uint32_t owner,short out[27]);
/* PLAYER-FORTIFY-END-AS-DAMAGE-61: the player's damage on each attribute (0..7) and skill (8..34), kept apart from his
 * modifier as OpenMW keeps base, modifier and damage (stat.cpp 119-189). The player's record holds modifier - damage
 * (attr_mod, skill_mod) as every record does; this array holds the damage while his record is out: the host fills it
 * from the sheet with the record (aw_mwhost.c player_record) and takes it back with it (player_store). On the player
 * (and on him as an Absorb's caster) a Fortify moves the modifier and its end moves it back (what would take it below 0
 * is damage); a Drain, an Absorb and a Damage are damage, and a Drain's end and a Restore give back damage and nothing
 * else, whatever the modifier holds. Before, the record's one number was split on the sheet by guess: a Fortify's end
 * was taken for damage and a Restore lifted the attribute for good; a Restore did nothing while the modifier was above
 * 0. Other actors' records keep the one number (modifier - damage; their record has no room for more). 0 after a
 * reset. */
#define AW_EFFECTS_DAMAGE_STATS 35
short *AW_EffectsPlayerDamage(void);
/* PLAYER-FORTIFY-END-AS-DAMAGE-61: OWNER's Fortify entries (FORTIFY, the gains of the Absorbs it cast on others
 * included) and its Drain and Absorb entries (DRAIN) on each attribute (0..7) and skill (8..34); none that acts each
 * second, none of an always-active spell. For the load of a save made before the parts were kept apart. */
void AW_EffectsStatParts(uint32_t owner,short fortify[AW_EFFECTS_DAMAGE_STATS],short drain[AW_EFFECTS_DAMAGE_STATS]);
/* The host's caster record (aw_mwhost.c; NULL in the fixtures that set none: no caster gains): the record of CASTER with
 * its live values (a fight's sheet read into it), NULL when it is not loaded; *DEAD 1 when it is dead (its record still
 * given: an Attribute or Skill Absorb that ends takes its gain back from a dead caster too). After a change
 * aw_effects_caster_done(C) hands the record's values back (the fight's sheet, the player's character). */
extern aw_actor_t *(*aw_effects_caster)(uint32_t caster,int *dead);
extern void (*aw_effects_caster_done)(aw_actor_t *c);
/* dbg cast resist: the caster's gains made (OUT[0]) and the Absorbs ended by their caster's death (OUT[1]). */
void AW_EffectsCasterCounts(unsigned long out[2]);
/* SPELL-EFFECTS-57: Disintegrate Weapon (37) and Disintegrate Armor (38) wear their owner's gear (OpenMW 0.53
 * spelleffects.cpp 931-961 and disintegrateSlot 139-174): each second of the effect its magnitude of condition points,
 * built up on the entry and given out in whole points as OpenMW keeps the part below a point on the item (its charge
 * remainder); one without a duration all of its magnitude as it lands. The host's AW_EffectsWear (aw_mwhost.c; NULL in
 * the fixtures that set none: nothing worn) takes POINTS off A's piece: the weapon in the right hand (37), else the first
 * armour piece worn with a condition in the original's order (38). */
#define AW_EFFECT_DISINTEGRATE_WEAPON 37
#define AW_EFFECT_DISINTEGRATE_ARMOR 38
extern int (*aw_effects_wear)(aw_actor_t *a,int effect,int points);
/* v0.0.57's call: KIND AW_FX_* on the AWA_* STAT (the effect number is found from them). */
int AW_EffectsAdd(aw_actor_t *a,int kind,int stat,float magnitude,float seconds);
/* The game clock moved DT seconds for A: its per-second effects act, ended ones are undone and leave. 1 when A
 * changed. */
int AW_EffectsTick(aw_actor_t *a,float dt);
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70): the share 0..1 of a Sun Damage's magnitude that lands on OWNER now
 * (OpenMW 0.53 mwmechanics/spelleffects.cpp 760-776: outdoors only, by the sun's height and its visibility through the
 * weather; aw_spellstore.h AW_SpellStoreSunShare has the rule). The host sets it (aw_mwhost.c); NULL (the fixtures): no
 * sun, so a Sun Damage lands nothing. Every Sun Damage the pool holds is scaled by it, a vampire's ability's and a
 * cast one's alike, and the once-landing of one without a duration. */
extern float (*aw_effects_sun)(uint32_t owner);
int AW_EffectsCount(void);                       /* every actor */
int AW_EffectsCountOn(uint32_t owner);
/* GetEffect: 1 when an effect of NUMBER is active on the player (AW_EffectsHas) or on OWNER. */
int AW_EffectsHas(int number);
int AW_EffectsHasOn(uint32_t owner,int number);
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: how many active entries of NUMBER OWNER carries (a script's base modifier not
 * counted): each is an effect of its own, started and ended apart (OpenMW onMagicEffectAdded / Removed per entry) */
int AW_EffectsEntries(uint32_t owner,int number);
/* The summed magnitude of EFFECT on OWNER (ARG AW_EFFECT_NO_ARG: every argument). */
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg);
/* ENCHANTING-61 (v0.0.73): Soultrap (the game's MGEF 58). One another cast (AW_EffectsLandBy with a CASTER that is not
 * the owner, never a worn item's) keeps its caster, saved with it (the version 4 block, as an Absorb's). TrapCasters:
 * the casters of OWNER's active Soultraps whose magnitude is above 0, in the pool's order, at most MAX into OUT; how
 * many (OpenMW 0.53 actors.cpp soulTrap 177-185: each active Soultrap effect of magnitude above 0 with an actor caster,
 * in turn, until a gem of its caster takes the soul; aw_soulgem.h). */
#define AW_EFFECT_SOULTRAP 58
int AW_EffectsTrapCasters(uint32_t owner,uint32_t *out,int max);
/* SPELL-EFFECTS-57: who commands OWNER (OpenMW 0.53 actors.cpp isCommanded 70-87: an active entry of EFFECT, Command
 * Humanoid on a person or Command Creature on a creature, whose own magnitude is at least the owner's LEVEL): the
 * caster of the first such entry in the pool's order, AW_EFFECT_NO_CASTER none (or one cast by no one known). */
uint32_t AW_EffectsCommander(uint32_t owner,int effect,float level);
/* NIGHT-EYE-DETECT-NO-EFFECT-71: the light the player's Night Eye of MAGNITUDE adds to everything lit, in the
 * renderer's light units (255 is full light: a colour map row 0 texel shows its own colour). OpenMW 0.53 player.cpp
 * 502-503 takes min(1, (int)magnitude / 100) as the factor and renderingmanager.cpp updateAmbient 1328-1329 adds 0.7
 * times it to the ambient of every lit object (0..1 colours): 179 at 100 and more, 89 at 50, 0 at 0 or less. */
#define AW_NIGHT_EYE_LIGHT_X10 1785   /* 0.7 x 255, in tenths */
int AW_EffectsNightEyeLight(float magnitude);
/* OWNER's base modifier of EFFECT (no argument) moved by DELTA (OpenMW MagicEffects::modifyBase): one entry of
 * AW_EFFECT_SOURCE_SCRIPT, gone when it comes back to 0; it only adds to the magnitude (the resistances and the
 * effects without a stat). 1 kept, 0 refused (a stat effect, a full pool). */
int AW_EffectsBaseModify(uint32_t owner,int effect,float delta);
/* The other actors that carry effects (not the player), up to MAX; their count. */
int AW_EffectsOwners(uint32_t *out,int max);
/* OWNER's effects go without being undone (it died or left the game); how many. */
int AW_EffectsForget(uint32_t owner);
/* A's effects of SOURCE go, each undone as at its end (an item taken off); how many. */
int AW_EffectsRemoveSource(aw_actor_t *a,int source);
/* WEREWOLF-BODY-63 (v0.0.68): A's temporary effects end now, each undone as at its end: every effect but a worn item's
 * constant one and a script's base modifier, the original's temporary spells (what was cast on A, drunk or eaten;
 * OpenMW 0.51 mwmechanics/mechanicsmanagerimp.cpp setWerewolf 1917-1919 purges the Flag_Temporary ones, which
 * spellcasting.cpp gives every cast, potion and ingredient: read, not copied). The change of form both ways. How many. */
int AW_EffectsPurgeTemporary(aw_actor_t *a);
/* MAGIC-DISPEL-NO-EFFECT-72: a Dispel of MAGNITUDE lands on A (OpenMW 0.53 spelleffects.cpp 460-475 and activespells.cpp
 * purge 556-565, read, not copied): each temporary spell on A whose source is a spell of the plain kind (IS_SPELL(SOURCE)
 * 1: the original's ST_Spell; the host reads the spell's type) goes whole when ROLL() (0..99) is below MAGNITUDE, one
 * roll for each such spell, in the pool's order; its effects are undone as at their end. Never a potion's, a scroll's,
 * an item's (their sources are AW_EFFECT_SOURCE_ITEM and up), a worn item's or a script's constant entry, an always-
 * active spell's, or a spell of another kind (a power, read by IS_SPELL). CURRENT is the spell the Dispel itself came
 * with (-1 none): the original puts a cast spell on the list before its effects act (activespells.cpp initParams
 * 471-481), so it is among those rolled, last, even before any effect of it landed; *CURRENT_GONE is 1 when it went
 * (its effects after the Dispel never land: Tribunal's gaenor_spell, Dispel then Chameleon). The original keeps each
 * cast apart: two casts of one spell on A are one spell here, rolled once. How many effects went. */
int AW_EffectsDispel(aw_actor_t *a,float magnitude,int current,int (*roll)(void),int (*is_spell)(int source),
                     int *current_gone);
/* OWNER's effects of NUMBER end now, each undone as at its end when A is OWNER's record (A may be NULL: nothing to
 * undo, as for a summoning effect); how many (a summoned creature died: OpenMW ends its effect). */
int AW_EffectsEnd(aw_actor_t *a,uint32_t owner,int number);
/* INVISIBILITY-NEVER-BROKEN-75: OWNER's own act broke its effect NUMBER (a cast, an attack, an item used, a pick-up, a
 * drop end an Invisibility: aw_cast.c break_invisibility): every entry of NUMBER ends, each undone as at its end when A
 * is OWNER's record (A may be NULL: an effect without a stat), a worn item's constant entry included (it comes back
 * when an item is worn again), but never a script's base modifier (AW_EFFECT_SOURCE_SCRIPT: SetInvisible and
 * ModInvisible stay, as the original's base modifiers are no spell on the actor). OpenMW 0.53 worldimp.cpp
 * breakInvisibility and activespells.cpp purgeEffect, read, not copied. How many. */
int AW_EffectsBreak(aw_actor_t *a,uint32_t owner,int number);
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68 (above): an always-active spell's EFFECT (ARG, MAGNITUDE) that acts once acts
 * on A: SIGN +1 when the spell joined A's list, -1 when it left (undone); ABILITY 1 for an ability's (base values). 1
 * when it acted; 0 for an effect that acts each second or has no stat. */
int AW_EffectsStoreAct(aw_actor_t *a,int effect,int arg,float magnitude,int ability,int sign);
/* An always-active spell's EFFECT that acts each second is active on A: a constant entry of source SPELL (its ASPT row)
 * that never ends on the clock. 1 taken, 0 not one of those effects, -1 refused (the pool is full: counted). */
int AW_EffectsLandStore(aw_actor_t *a,int effect,int arg,float magnitude,int spell,int ability);
/* 1 when OWNER has an entry of the always-active SPELL. */
int AW_EffectsStoreHas(uint32_t owner,int spell);
/* A's entries of the always-active SPELL go (SPELL -1: every one of A's); they act each second, so nothing is undone;
 * how many. */
int AW_EffectsRemoveStore(aw_actor_t *a,int spell);
/* Moves with every reset and every load of a saved game (the worn items' effects are checked again then). */
unsigned long AW_EffectsGeneration(void);
/* The I-th active effect (0..AW_EffectsCount()-1), for the HUD and the status line; 1 when there is one. KIND: 0 one
 * with a duration, 1 a worn item's or a script's constant one, 2 an always-active spell's (its icon comes from the
 * actor's list: aw_fxrow.c). */
typedef struct {uint32_t owner;int effect,arg,source;float magnitude,left;int kind;} aw_effect_info_t;
int AW_EffectsAt(int i,aw_effect_info_t *out);
/* the active effects one after the other in one pass of the pool, *AT 0 before the first; 0 after the last. For what
 * runs each frame: AW_EffectsAt looks from the first entry again at each call. */
int AW_EffectsNext(int *at,aw_effect_info_t *out);
/* HUD-ACTIVE-EFFECTS-ROW-64: OWNER's active effects in one pass of the pool (the HUD's icons each frame), up to MAX;
 * their count. */
int AW_EffectsList(uint32_t owner,aw_effect_info_t *out,int max);
unsigned long AW_EffectsRefused(void);
/* Saved games: "AWEF" u8 2 u8 count, then per effect u32 owner u8 effect u8 arg u16 source f32 magnitude f32 seconds
 * left (big-endian), 16 bytes. Export: bytes or -1 too small; Import: 1, or 0 for a bad block, or one with more
 * effects on the player or on the others than their shares (then nothing is active); v0.0.57's version 1 blocks (the player's, 10 bytes an effect) still load. The records' stats were saved
 * as they stood, so an import only restores the list; nothing is applied again. v0.0.70: a block that holds an
 * always-active spell's entry is version 3, each effect a byte longer (17): its kind (1 an always-active spell's, 2
 * with it an ability's); a block without one is version 2, the bytes it always was. v0.0.72
 * (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72): a block that holds an Absorb's caster is version 4, each effect 21 bytes: the
 * kind byte (4 added: it has a caster) and then u32 the caster's reference (0 for none). v0.0.76
 * (MAGIC-STAT-EFFECTS-IN-RULES-72): a cast another made is version 4 too, its kind byte's 8 added: its caster kept for
 * its recast (AW_EffectsRecast), acting on nothing. An engine before it refuses such a block whole (no effects active
 * after the load) and, its size known, still loads what is saved after it; a new version number would have cost that
 * too. */
int AW_EffectsExport(unsigned char *out,int capacity);
int AW_EffectsImport(const unsigned char *data,int bytes);
/* The bytes of the AWEF block at DATA (of AVAILABLE bytes), by its version: 10 an effect in version 1, 16 in 2, 17 in
 * 3, 21 in 4; -1 not one or cut (SAVE-EFFECTS-BLOCK-SIZE-61: the save reader took 10 for every block, so a v0.0.61 save
 * with an effect active lost its effects and every block after them). */
int AW_EffectsBlockBytes(const unsigned char *data,unsigned long available);
#endif
