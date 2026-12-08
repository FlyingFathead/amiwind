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
 *
 * Pure C, no engine headers (native tests: tests/test_mwscript.py EffectTests). */
#ifndef AW_EFFECTS_H
#define AW_EFFECTS_H
#include "aw_actorstate.h"

#define AW_EFFECTS_MAX 64          /* active effects at once, every actor together */
#define AW_EFFECTS_PLAYER 32       /* of them at most on the player; the rest stay for the NPCs */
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
/* The AWA_* stat of a GROUP and its ARG (attribute or skill index); -1 when it has none. */
int AW_EffectStat(int group,int arg);

void AW_EffectsReset(void);
/* An effect lands on A: EFFECT 0..142, ARG its attribute or skill (AW_EFFECT_NO_ARG), MAGNITUDE rolled already
 * (>= 0), SECONDS its duration (0: once), SOURCE the spell (ASPT row) or AW_EFFECT_NO_SOURCE. An effect that acts
 * each second with no duration acts at once; one applied once with no duration does nothing. 1 taken, 0 refused. */
int AW_EffectsLand(aw_actor_t *a,int effect,int arg,float magnitude,float seconds,int source);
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
/* The summed magnitude of EFFECT on OWNER (ARG AW_EFFECT_NO_ARG: every argument). */
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg);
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
/* OWNER's effects of NUMBER end now, each undone as at its end when A is OWNER's record (A may be NULL: nothing to
 * undo, as for a summoning effect); how many (a summoned creature died: OpenMW ends its effect). */
int AW_EffectsEnd(aw_actor_t *a,uint32_t owner,int number);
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
/* HUD-ACTIVE-EFFECTS-ROW-64: OWNER's active effects in one pass of the pool (the HUD's icons each frame), up to MAX;
 * their count. */
int AW_EffectsList(uint32_t owner,aw_effect_info_t *out,int max);
unsigned long AW_EffectsRefused(void);
/* Saved games: "AWEF" u8 2 u8 count, then per effect u32 owner u8 effect u8 arg u16 source f32 magnitude f32 seconds
 * left (big-endian), 16 bytes. Export: bytes or -1 too small; Import: 1, or 0 for a bad block (then nothing is
 * active); v0.0.57's version 1 blocks (the player's, 10 bytes an effect) still load. The records' stats were saved
 * as they stood, so an import only restores the list; nothing is applied again. v0.0.70: a block that holds an
 * always-active spell's entry is version 3, each effect a byte longer (17): its kind (1 an always-active spell's, 2
 * with it an ability's); a block without one is version 2, the bytes it always was. */
int AW_EffectsExport(unsigned char *out,int capacity);
int AW_EffectsImport(const unsigned char *data,int bytes);
/* The bytes of the AWEF block at DATA (of AVAILABLE bytes), by its version: 10 an effect in version 1, 16 in 2, 17 in
 * 3; -1 not one or cut (SAVE-EFFECTS-BLOCK-SIZE-61: the save reader took 10 for every block, so a v0.0.61 save with an
 * effect active lost its effects and every block after them). */
int AW_EffectsBlockBytes(const unsigned char *data,unsigned long available);
#endif
