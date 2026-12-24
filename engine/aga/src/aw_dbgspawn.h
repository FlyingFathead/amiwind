/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg spawn (DBG-SPAWN-MENU-67): the people and creatures of the build in a list box like dbg tp's (find, their names,
 * the buttons All / NPCs / Creatures and Hostile / Not hostile (GYM-MENU-SPAR-PICKER-75), a line of the selected one's
 * properties, the switch "spawn in with base attributes", on by default); the chosen one appears in front of the player
 * (aw_mwhost.c AW_MwscriptSpawn), or, picked for the stats gym's spar, goes to its ring (AW_SpawnPick). The rules
 * below have no engine dependencies (tests/aga_dbgspawn_test.c builds aw_dbgspawn.c with AW_DBGSPAWN_RULES_ONLY). */
#ifndef AW_DBGSPAWN_HEADER
#define AW_DBGSPAWN_HEADER
#include "aw_combat.h"

#define AW_SPAWN_LABEL 72        /* a row's label: the name, a tab, the record id (the list box shows the id dimmer) */
#define AW_SPAWN_DETAIL 96       /* the selected row's line */
enum {AW_SPAWN_CAT_ALL=0,AW_SPAWN_CAT_NPC,AW_SPAWN_CAT_CREATURE,AW_SPAWN_CATS};

/* GYM-MENU-SPAR-PICKER-75: the buttons Hostile / Not hostile (the list box's filter row) and a row's stance, 0 when it is
 * not known (no actor record, or the image has no aggro settings) */
enum {AW_SPAWN_STANCE_UNKNOWN=0,AW_SPAWN_STANCE_HOSTILE,AW_SPAWN_STANCE_PEACEFUL,AW_SPAWN_STANCES};
#define AW_SPAWN_STANCE_DISTANCE 120.0f   /* original units: where dbg spawn puts it (aw_mwhost.c SPAWN_DISTANCE) */
#define AW_SPAWN_STANCE_CREATURE_DISPOSITION 50   /* a creature has none: isAggressive takes 50, as AW_CombatAggro's callers */

/* What the line of properties says: the record's kind (0 NPC, 1 creature), level, health, magicka, Fight and Flee, a
 * creature's type (0 creature, 1 daedra, 2 undead, 3 humanoid: the record's), its stance (AW_SPAWN_STANCE_*: the word
 * beside the Fight; 0 none), an NPC's race and class as written. */
typedef struct {int kind,level,health,magicka,fight,flee,type,stance;char race[32],cls[32];} aw_spawn_facts_t;

/* GYM-MENU-SPAR-PICKER-75: whether a record attacks the player on sight with nothing else changed, by the engine's own
 * on-sight rule: AW_CombatFightRating (aw_combat_rules.c: OpenMW isAggressive's Fight with the distance and disposition
 * biases) judged by AW_CombatAttacksOnSight, the test aw_combat.c AW_CombatAggro starts a fight by. KIND 0 an NPC, by its
 * record's DISPOSITION; 1 a creature, by 50; at AW_SPAWN_STANCE_DISTANCE (where dbg spawn puts it); WERE the werewolf's
 * Fight a person adds now (AW_CombatWerewolfFightAdd(1); a creature adds none). No AI settings (a NULL pointer): unknown. */
int AW_SpawnStance(const aw_combat_ai_t *ai,int kind,int fight,int disposition,int were);
/* "hostile", "not hostile", "" (unknown) */
const char *AW_SpawnStanceWord(int stance);

/* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74: why record ID cannot be spawned when the actor table (the island's outdoor
 * people, its placed rows and every creature a levelled or placed list can give) has no base for it, from where the id
 * table puts it (aw_listbox.h AW_TpIdsWhere: FOUND, KIND, PLACES, ROOMS of the first AW_TPI_WHERE_ROWS, the first room's
 * MAP; FOUND -1 the id table could not be read). A person or creature that lives only in rooms is written into each
 * room's map as a resident there, never as a table base; up to v0.0.76-dev2 every refusal said the record had no model
 * in the build (Estirdalin of the Balmora Mages Guild, whose model and parts the room's map carries). OUT is SIZE bytes,
 * one line with its newline; the length. */
int AW_SpawnMissWords(const char *id,int found,int kind,long places,long rooms,const char *map,char *out,int size);

/* "Name<tab>id" into OUT (SIZE bytes), the id alone when NAME is empty; the name gives way to keep the whole id. The
 * length, -1 when the id does not fit or is empty. */
int AW_SpawnLabel(const char *name,const char *id,char *out,int size);
/* The record id of a label (the part after the tab, or the whole label) into OUT; 1 when it fits. */
int AW_SpawnLabelId(const char *label,char *out,int size);
/* Labels in the list's order: by name, case ignored, then by id; <0, 0, >0. */
int AW_SpawnCompare(const char *a,const char *b);
/* The line of properties: "Level 5, health 60, magicka 20, Fight 30<tab>Dark Elf Commoner" (a creature: "<tab>creature",
 * "daedra", ...), the stance after the Fight when known: "Fight 30 (not hostile)". The length. */
int AW_SpawnDetail(const aw_spawn_facts_t *f,char *out,int size);
/* The second word of dbg spawn ID [WORD]: none, "full" or "attributes" 1 (its base attributes), "model" or
 * "placeholder" 0 (its model only); -1 anything else. */
int AW_SpawnHow(const char *word);

/* GYM-MENU-SPAR-PICKER-75: the same box for another use (dbg gym spar with no ID): TITLE over it, and the chosen row's
 * record id handed to THEN instead of a spawn in front of the player (THEN spawns it where it wants it); 0 when the box
 * cannot open (the reason printed). The game side only. */
int AW_SpawnPick(const char *title,void (*then)(const char *id));
/* the stance of record ID (AW_SPAWN_STANCE_*) from its actor record, as the list shows it; unknown without a record or
 * the image's aggro settings. The game side only (the spar's log, aw_gym.c). */
int AW_SpawnStanceOf(const char *id);

#endif
