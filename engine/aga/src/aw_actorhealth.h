/* SPDX-License-Identifier: GPL-2.0-or-later
 * An actor's health, magicka, fatigue and death: the one place they are read (ACTOR-HEALTH-STATES-74,
 * docs/ACTOR_STATE.md "Health, magicka, fatigue and death: one authority").
 *
 * THE AUTHORITY. For every actor but the player, its live record (aw_actorstate.h: dyn_base and dyn_cur, health 0,
 * magicka 1, fatigue 2; AWL_DEAD) holds the maximum, the current value and death, as the original's creature stats
 * do (OpenMW 0.51 mwmechanics/creaturestats.cpp: dead is health below 1, kept with the actor). A fight works on a
 * copy, its fight sheet (aw_combat.h aw_fighter_t); while an actor fights, its sheet is the newer of the two and is
 * what these calls read. The entity's own health field (v.health) and its deadflag are the player's and Quake's: for
 * every other actor they are never filled (world.qc aw_npc sets neither) and nothing reads them;
 * tests/test_actor_health_guard.py refuses a new read outside this module, and a death question asked of the fight
 * slot alone.
 *
 * WHAT EACH KIND OF ENTITY READS:
 * - the player: his entity's health (and his character sheet, aw_character, for its maximum, magicka and fatigue);
 *   dead at 0 health or below;
 * - a placed actor (an aw_npc or aw_creature entity with a reference, aw_ref: one of the game data, a script's or a
 *   spell's summon, a dbg spawn, the stats gym's partner): its fight sheet while it fights, else its record. Without a
 *   record it never changed since the game data made it (an unchanged record may be dropped from the pool, a changed
 *   one never, and a death always marks its record changed): it is alive, and AW_ActorVitals makes its record from its
 *   base to read its values, as the script host does for GetHealth;
 * - a body the game data places dead (classname aw_corpse): dead, no values;
 * - an actor without a reference (the arena's opponents, which exist only in their fight; a role the builder made,
 *   which the save keeps on its own row, aw_save.c row_of): its fight sheet while it fights; out of a fight it is
 *   alive and has no values (AW_VITALS_NONE);
 * - no actor table (a map before its tables, a build without one): the fight sheet while it fights, else alive with
 *   no values (AW_VITALS_NONE), counted (AW_ActorHealthCounts "no table").
 * Never the entity's health field for any but the player.
 *
 * COST. A record is found by the entity's number in a table of MAX_EDICTS rows (the pool index and the reference it
 * was found for, checked against the record on every read): a read costs one row and one record, no pool search. A
 * search (the pool's records, AW_ACTOR_POOL_MAX at most) runs once per entity and record: a record made or dropped,
 * an entity given to another actor. An actor found without a record keeps that answer until the pool makes or loads
 * any record again (AW_ActorStateGeneration). The table is MAX_EDICTS x 12 bytes (7.2 KB). */
#ifndef AW_ACTORHEALTH_H
#define AW_ACTORHEALTH_H

#define AW_VITAL_HEALTH 0
#define AW_VITAL_MAGICKA 1
#define AW_VITAL_FATIGUE 2
/* where AW_ActorVitals read the values */
#define AW_VITALS_NONE 0     /* not an actor, a body, or an actor with no values (see above): all 0 */
#define AW_VITALS_PLAYER 1   /* the player's entity and character sheet */
#define AW_VITALS_RECORD 2   /* the live record (made from its base when it had none) */
#define AW_VITALS_SHEET 3    /* its fight sheet, the working copy while it fights (magicka's maximum the record's) */
typedef struct {
    float current[3],maximum[3];   /* AW_VITAL_* */
    int dead;                      /* 1 dead */
    int source;                    /* AW_VITALS_* */
} aw_vitals_t;

struct edict_s;
/* E's values now (see above); 1 when E is an actor, a body or the player, 0 otherwise (OUT all 0) */
int AW_ActorVitals(struct edict_s *e,aw_vitals_t *out);
/* 1 when E is dead: the player at 0 health or below; any other actor by its fight (a fight's body) or its record
 * (marked dead, AWL_DEAD, or out of a fight its health below 1, AW_ACTOR_HEALTH_DEAD, as the original's isDead); a
 * body placed dead. 0 when alive or not an actor. Never makes a record. */
int AW_ActorIsDead(struct edict_s *e);
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76: a saved death laid down again on E (aw_combat.c AW_CombatLayCorpse: a load's, a
 * room's or a joining cell's body): its record (made from its base when it has none) takes the death as the save held
 * it, AW_ActorKillSaved: no OnDeath mark, no death report. 1 when its record had lost the death (a save of other game
 * data), 0 when the record was dead already (its OnDeath mark as saved) or E is no placed person or creature. */
int AW_ActorSavedDeath(struct edict_s *e);
/* 1 when E is a living person or creature (an aw_npc or aw_creature entity) or the living player */
int AW_ActorIsAlive(struct edict_s *e);
/* E's current health (AW_ActorVitals); 0 when it has none */
float AW_ActorHealth(struct edict_s *e);
/* 1 when E's health is below its maximum by more than half a point: its fight sheet while it fights, else its
 * record; an actor without a record is not hurt (the save contract, rule 2: aw_actors.c AW_ActorsCapture). Never
 * makes a record. */
int AW_ActorHurt(struct edict_s *e);
/* E's health as a share of its maximum, 0 to 100 (a dialogue's or a voice's Health Percent): the player's, an actor's
 * fight sheet while it fights, else its record; -1 when it has none (no record: unchanged since the game data, whole,
 * which a caller reads as 100). Never makes a record. */
int AW_ActorHealthPercent(struct edict_s *e);
#ifdef AW_ACTORSTATE_H
/* E's live record, NULL when it has none (MAKE 1: made from its base, as the script host makes it); NULL for the
 * player (his record is AW_ActorPlayer) and an entity without a reference. For a file that includes aw_actorstate.h
 * first. */
aw_actor_t *AW_ActorHealthRecord(struct edict_s *e,int make);
#endif
/* the counts since the start (dbg actorstate): reads, table hits, pool searches, records made by a read, no table */
void AW_ActorHealthCounts(unsigned long out[5]);
/* the records this module made since the start, by whom: AW_ActorVitals (a read of an actor that had none: its record
 * made from its base, unchanged) and the fight sheet's load and store (a fight on an actor that had none) */
void AW_ActorHealthMadeCounts(unsigned long out[2]);

/* THE FIGHT SHEET (FIGHT-START-HEALS-HURT-RESIDENT-74; ACTOR-HEALTH-STATES-74 H1, H2). A fight works on a copy of the
 * record's health, magicka and fatigue; the copy is made when the fight starts and written back while it lasts and
 * when it ends:
 * - LOAD at every fight start (aw_combat.c AW_CombatEngage, whatever started it: a blow, a shot, a spell, sight, a
 *   script's StartCombat, a crime, an ally's join, a fight resumed after a map change, the stats gym's ring): the
 *   record's current values and maxima into the new sheet, never the sheet the caller read from the actor table (a hurt
 *   resident stays hurt; before v0.0.74 an engage from the table gave a hurt resident its full health back);
 * - STORE the sheet onto the record: every frame a fight is under way (aw_mwhost.c actors_from_fights), at a death (the
 *   record's death at once), before a slot is let go (a fight that ends, calm, a fight between actors, a slot taken over
 *   by a new fighter) and before an existing slot is started again, at a capture (aw_actors.c: a place left in the
 *   middle of a fight), before a place unloads (aw_save.c AW_SaveLeave) and before a save copies the records
 *   (aw_mwhost.c actor_records_export: aw_combat.c AW_CombatSheetsStore). A map change empties the slots with no release
 *   (their entities are gone): the unload before it has stored them.
 * A READ WRITES NOTHING: a script's GetHealth, GetMagicka, GetFatigue, their ratios and the other reads of a fighter read
 * its live values from the sheet over a copy of the record (AW_ActorSheetView); before v0.0.74 the script host wrote
 * the sheet into the record first, so a read during a fight was a sync of its own and an observer hid what the frame's
 * sync missed. */
/* E's sheet onto its record when E fights; 1 when the record's health or death changed */
int AW_ActorSheetSync(struct edict_s *e);
/* what the next store is (dbg actorstate trace): frame, release, death, engage, all; NULL or none set: sync. Kept
 * for that one store only */
void AW_ActorSheetWhy(const char *why);
/* the counts since the start: loads, loads with no record, loads of a dead record, stores, stores that changed it */
void AW_ActorSheetCounts(unsigned long out[5]);
#ifdef AW_COMBAT_H
/* a fight that starts on E: its record's values into SHEET (the record made from its base when it has none). 1 loaded;
 * 0 E has no record (no actor table, no reference: the caller's sheet stands); -1 its record is marked dead (the values
 * loaded: only a body's slot is taken, aw_combat.c engage_dead); a health under 1 not yet marked loads (a death on its
 * way, which the fight gives) */
int AW_ActorSheetLoad(struct edict_s *e,aw_fighter_t *sheet);
/* SHEET onto E's record (its death too); 1 when the record's health or death changed */
int AW_ActorSheetStore(struct edict_s *e,const aw_fighter_t *sheet);
#ifdef AW_ACTORSTATE_H
/* the copies themselves, for a caller that holds the record (the script host's reads and changes of a fighter) */
void AW_ActorRecordToSheet(const aw_actor_t *a,aw_fighter_t *f);
void AW_ActorSheetToRecord(aw_actor_t *a,const aw_fighter_t *f);
/* VIEW: a copy of record A with sheet F's live values (and its death) over it, for a read; A is not changed */
void AW_ActorSheetView(const aw_actor_t *a,const aw_fighter_t *f,aw_actor_t *view);
/* dbg actorstate trace (aw_actorhealth_dbg.c): called at every load and store while set; NULL otherwise, the default
 * (off: one test of the pointer per load and store). WHAT: AW_SHEET_TRACE_*; A: the record after (NULL: none);
 * BEFORE: a load's incoming sheet, a store's record before it (health, magicka, fatigue, dead); SHEET: the sheet after
 * a load, the sheet stored; WHY: engage for a load, the store's reason (AW_ActorSheetWhy) */
#define AW_SHEET_TRACE_LOAD 0    /* loaded from the record */
#define AW_SHEET_TRACE_NONE 1    /* no record: the caller's sheet stands */
#define AW_SHEET_TRACE_DEAD 2    /* the record is marked dead: no fight */
#define AW_SHEET_TRACE_STORE 3   /* the sheet onto the record */
extern void (*aw_actorhealth_trace)(int what,struct edict_s *e,const aw_actor_t *a,const float before[4],
                                    const aw_fighter_t *sheet,const char *why);
#endif
#endif
#endif
