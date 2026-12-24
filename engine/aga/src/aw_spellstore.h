/* SPDX-License-Identifier: GPL-2.0-or-later
 * The always-active spells of an actor's list (MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68, v0.0.70; docs/MAGIC_EFFECTS.md
 * "Always-active spells"): an ability, disease, blight or curse that joins an actor's list by a script's AddSpell (or
 * a disease caught) acts on that actor's stats while it is there, and RemoveSpell or a cure takes it away again.
 *
 * Rules from OpenMW 0.53 (apps/openmw/mwmechanics/activespells.cpp, spelleffects.cpp), written independently:
 * - every spell of the list that is not a castable spell or a power stays active with no end (update 296-308,
 *   ActiveSpellParams 114-127: Flag_SpellStore, an ability also Flag_AffectsBaseValues), its Self effects only, with no
 *   resistance (addEffects 50-71: range Self, duration -1, Flag_Ignore_Resistances);
 * - when the spell leaves the list its effects are removed (update 241-259: onMagicEffectRemoved), so a Drain comes
 *   back and a Fortify goes;
 * - each magnitude is rolled once; here the middle of its range, the rule the engine keeps for these spells since
 *   v0.0.62 (aw_actorstate.h AW_ActorPassiveMagnitude; the game data's abilities have one value, its diseases a range),
 *   so the same number is taken away as was given.
 * How it acts is the effect system's (aw_effects.h AW_EffectsStoreAct, AW_EffectsLandStore). What is kept: the added
 * spell's change on the record carries AW_ACTOR_SPELL_APPLIED once it acts (saved with the record; the player's in
 * its own block, aw_actorstate.h AW_ActorPlayerSpellsExport), the per-second entries in the pool (saved with it).
 *
 * ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70-dev5), the parts the first slice left:
 * - SUN DAMAGE (OpenMW 0.53 spelleffects.cpp 760-776): a vampire's Sun Damage is an entry of the pool as any per-second
 *   effect, and every Sun Damage lands its magnitude times the sun's share (aw_effects.h aw_effects_sun):
 *   AW_SpellStoreSunShare below; nothing indoors (the host: the map has no sky) and nothing in god mode (the player's
 *   health is held there, aw_mwhost.c player_store).
 * - CORPRUS (activespells.cpp 186-202 worsen and shouldWorsen, creaturestats.hpp 30 CorprusStats::sWorseningPeriod 24
 *   game hours; spelleffects.cpp 1380-1384 the first landing, 1240-1252 a worsening, 1208-1228 the removal): a spell
 *   with the Corprus effect (132; the game data's "corprus" is a blight) starts at its first landing with no worsening
 *   and the next due 24 game hours later; each time the clock passes it, one worsening a call (a long wait is caught
 *   up one a frame, as the original's update does): the spell's effects that act once (its Drains and Fortifies of
 *   attributes) act again, and the player reads sMagicCorprusWorsens. When the spell leaves (RemoveSpell; a Cure Blight
 *   never reaches it: spells.cpp 175 purgeBlightDisease skips Corprus) its harmful ones are undone once more for each
 *   worsening (the Drains all come back) and every effect once, so what the worsenings gave by Fortify stays. Kept per
 *   actor and spell (AW_SPELLSTORE_CORPRUS of them, a guard far above the game's: one NPC's own list and the player),
 *   saved as the "AWCO" block (AW_SpellStoreCorprusExport), emptied by New Game and every load.
 * - THE GAME DATA'S OWN LISTS (activespells.cpp 296-308 activates every such spell of the list, the record's own and
 *   the race's, mwclass/npc.cpp 345): a record made from its base (aw_actorstate.h aw_actor_made) has the effects that
 *   act once of its own list's abilities, diseases, blights and curses applied at once (AW_SpellStoreSpawn: a vampire
 *   NPC's gains, an ash creature's blight, a quest NPC's fortified skills), and is marked AWL_BASE_SPELLS, so a
 *   RemoveSpell or a cure of one undoes it and an AddSpell of one back applies it again. Per spell what it does is kept
 *   once read (a static table of 512 answers, 2 KiB; the spells a list holds are seldom of these types). Their effects
 *   that act each second are the regenerations (OWN-LIST-REGEN-NOT-ACTING-70, below): kept as rates by reference, not
 *   as pool entries (one per loaded actor would take the pool's places for the people and creatures).
 * Not here (as before): the player's spells from character creation (the sheet holds what the race and the birthsign
 * give).
 *
 * Pure C, no engine headers (native tests: tests/test_spell_store.py). */
#ifndef AW_SPELLSTORE_H
#define AW_SPELLSTORE_H
#include "aw_actorstate.h"

/* 1 for the ASPT types that act always: 1 ability, 2 blight, 3 disease, 4 curse (0 spell and 5 power only when cast). */
int AW_SpellStoreType(int type);
/* AddSpell: SPELL joins A's list; an always-active one acts on A now. A spell A has already: nothing. 1 when A has it. */
int AW_SpellStoreAdd(aw_actor_t *a,int spell);
/* RemoveSpell: SPELL leaves A's list; what it did to A is undone first. 1 as AW_ActorRemoveSpell. */
int AW_SpellStoreRemove(aw_actor_t *a,int spell);
/* A cure: every spell of TYPE (2 blight, 3 disease, 4 curse) leaves A's list, each undone first; a Cure Blight leaves
 * Corprus; how many were removed. */
int AW_SpellStoreRemoveType(aw_actor_t *a,int type);
/* SPELL-EFFECTS-57: Cure Corprus Disease (effect 71) on A (OpenMW 0.53 spelleffects.cpp 451-453 purgeEffect of the
 * Corprus effect; activespells.cpp purgeEffect 651-662 and applyPurges 612-628; the Corprus effect's removal
 * spelleffects.cpp 1208-1228): each always-active spell of A's list with the Corprus effect that still acts has its
 * effects undone as RemoveSpell undoes them (the harmful ones that act once once more for each worsening, so every
 * drain comes back and what the worsenings fortified stays), its worsening ends, and it STAYS in the list with nothing
 * of it acting (aw_actorstate.h AW_ACTOR_SPELL_SPENT): GetSpell and GetSpellEffects read 1 as in the original, a later
 * RemoveSpell undoes nothing more, and an AddSpell of it changes nothing. How many were cured. The main quest's cure
 * (Divayth Fyr's potion) does not use this effect: its dialogue result removes the spell (RemoveSpell). */
#define AW_EFFECT_CURE_CORPRUS 71
int AW_SpellStoreCureCorprus(aw_actor_t *a);
unsigned long AW_SpellStoreCorprusCured(void);   /* the Corprus spells cured so, since the start (dbg cast resist) */
/* GetSpellEffects of a spell of the list (OpenMW ActiveSpells::isSpellActive): 1 when SPELL is in A's list and is
 * of a type that acts always (the base list's and character creation's too). */
int AW_SpellStoreActive(const aw_actor_t *a,int spell);
/* The spells applied, undone, and the per-second effects the pool refused, since the start. */
void AW_SpellStoreCounts(unsigned long out[3]);

/* Sun Damage: the share of its magnitude that lands at game HOUR 0..24 with the sun's VISIBILITY 0..1 through the
 * weather (OpenMW weather.cpp getSunVisibility 1041-1055: the weather's Glare View) and BLOCKED the game setting
 * fMagicSunBlockedMult (0.5 in Morrowind.esm): clamp(max(visibility x risen, blocked x risen), 0, 1), RISEN the sun's
 * height (weather.cpp getSunPercentage 1030-1039 with the shipped Morrowind.ini [Weather] Sunrise Time 6, Sunset Time
 * 18, Sunrise Duration 2, Sunset Duration 2: 0 up to 6:00 and from 20:00, rising to 1 by 8:00, 1 to 18:00, falling to
 * 0 by 20:00). Outdoors only: the caller gives 0 indoors. */
#define AW_SUN_RISE_HOUR 6.0f
#define AW_SUN_SET_HOUR 18.0f
#define AW_SUN_RISE_HOURS 2.0f
#define AW_SUN_SET_HOURS 2.0f
float AW_SpellStoreSunRisen(float hour);
float AW_SpellStoreSunShare(float hour,float visibility,float blocked);

/* Corprus (above). The game clock in game minutes (days x 1440 + the minute of the day), the host's (aw_mwhost.c);
 * NULL: 0. */
#define AW_EFFECT_CORPRUS 132
#define AW_CORPRUS_PERIOD_MINUTES 1440L
#define AW_SPELLSTORE_CORPRUS 64
extern long (*aw_spellstore_clock)(void);
/* A's Corprus at game minute NOW: one worsening of each of its Corprus spells that is due (the effects that act once
 * act again; the record is kept as changed); how many worsened. */
int AW_SpellStoreCorprusTick(aw_actor_t *a,long now);
/* The actors with a Corprus that worsens (the player's own reference AW_ACTOR_PLAYER_REF among them), up to MAX; the
 * count. CorprusCount: every kept Corprus; CorprusOf: the worsenings of OWNER's SPELL, -1 none (and the next due in
 * *NEXT). Forget: OWNER's go (a respawn, the record forgotten). Reset: none (New Game, a load before its block). */
int AW_SpellStoreCorprusOwners(uint32_t *out,int max);
int AW_SpellStoreCorprusCount(void);
int AW_SpellStoreCorprusOf(uint32_t owner,int spell,long *next);
/* the worsenings since the start, and the Corprus spells not kept (the guard full) */
void AW_SpellStoreCorprusCounts(unsigned long out[2]);
void AW_SpellStoreForget(uint32_t owner);
void AW_SpellStoreReset(void);
/* The saved game's "AWCO" block: u8 version 1, u8 0, u16 entries, then u32 owner, u16 spell (ASPT row), i16
 * worsenings, i32 next due (game minutes) each, big-endian. Export: the bytes, 0 none kept, -1 too small; Bytes: the
 * block's length at DATA (AVAILABLE bytes), -1 not one or cut; Import: replaces what is kept, 1 good, 0 a bad block
 * (then none kept). */
int AW_SpellStoreCorprusExport(unsigned char *out,int capacity);
int AW_SpellStoreCorprusBytes(const unsigned char *data,unsigned long available);
int AW_SpellStoreCorprusImport(const unsigned char *data,int bytes);

/* The game data's own lists (above): A was made from its base with these SPELLS (N; NULL with N -1: its base list is
 * read); their effects that act once act on A now, and A is marked AWL_BASE_SPELLS. The player's record is left alone.
 * Spawns: the records seen, the spells applied to them. */
void AW_SpellStoreSpawn(aw_actor_t *a,const uint16_t *spells,int n);
void AW_SpellStoreSpawnCounts(unsigned long out[2]);

/* OWN-LIST-REGEN-NOT-ACTING-70 (v0.0.70): the regenerations of the game data's own lists. A record made from its base
 * whose own list holds an always-active spell with a Self Restore Health, Restore Magicka or Restore Fatigue (effects
 * 75, 76, 77; in the masters 60 records: the Bloodmoon bears, draugr, trolls, spriggans and bonewolves, the goblins,
 * fabricants and ogrims, Lame Corprus, Almalexia and her Hands, Gaenor, Karrod, Gedna Relvel, the Imperfect, Karstaag
 * and Hircine's aspects) keeps the summed magnitudes as rates a second by its reference, as Corprus' stages are kept:
 * AW_SPELLSTORE_REGEN of them (16 bytes each), not entries of the effect pool, whose 32 places for the people and
 * creatures stay for the spells cast on them. Each magnitude is the middle of its range, as the list's other effects.
 * OpenMW 0.53 (activespells.cpp update 296-308 keeps such a spell active; spelleffects.cpp 1359-1371 multiplies a
 * lasting effect's magnitude by the frame's seconds; 751-759 adjustDynamicStat, capped at the maximum): the stat comes
 * back by rate x seconds up to its maximum while the actor lives in the loaded world (the host ticks it, aw_mwhost.c
 * regen_tick: a fighter's health, fatigue and magicka on its fight sheet, else its record's). A RemoveSpell of such a
 * spell takes its rates away, an AddSpell of it back gives them again; a death ends them (actors.cpp 1847); a respawn
 * or a forgotten record drops them (AW_SpellStoreForget); New Game and a load empty the table (AW_SpellStoreReset) and
 * a load rebuilds it from the loaded records' own lists (AW_SpellStoreRegenRebuild). Nothing is saved: the rates are
 * the game data's. Rate: OWNER's rates (health, magicka, fatigue) into RATE, 1 when it has one; Tick: SECONDS of them on
 * A's record, 1 when a stat moved; Owners: the kept references, up to MAX; Count: how many; Counts: kept, refused (the
 * table full), the records the last rebuild found. */
#define AW_SPELLSTORE_REGEN 64
int AW_SpellStoreRegenRate(uint32_t owner,float rate[3]);
int AW_SpellStoreRegenTick(aw_actor_t *a,float seconds);
int AW_SpellStoreRegenOwners(uint32_t *out,int max);
int AW_SpellStoreRegenCount(void);
int AW_SpellStoreRegenRebuild(void);
void AW_SpellStoreRegenCounts(unsigned long out[3]);
#endif
