/* SPDX-License-Identifier: GPL-2.0-or-later
 * PROTOTYPE (branch v0.0.46-type1-stateful, not for the dev line as is):
 * stateful actors for the type 1 window ("chim crossing 1", chim_chunks.c).
 *
 * An actor belongs to its position, not to a frame:
 * - a frame that joins the window spawns its actors (aw_npc, aw_creature) from
 *   its own frame map's entity text with the engine's own machinery
 *   (ED_ParseEdict, the QuakeC spawn function), at the frame's offset in the
 *   session; an actor the change list marks dead is not spawned, one still
 *   alive in the session (it followed or pursued the player) is not spawned
 *   twice, one that moved is put where it was left;
 * - a frame that leaves releases the actors standing in its cell, except a
 *   companion, an actor in a fight (alive) and an actor within the behaviour range of
 *   the player (OpenMW's 7168-unit processing range, 1,792 local units): those
 *   stay alive with their health, target and behaviour state; a released actor's
 *   state (position, alive or dead) goes to the change list keyed by its
 *   reference id (aw_ref);
 * - every window tick, a kept actor whose cell is no longer in the window and
 *   which no rule keeps any more is released the same way.
 *
 * Shortcut of the prototype (labelled): a model or sound precached by a join
 * after the sign-on is handed to the client directly (one process, loopback);
 * the design is a precache message to the client (svc_aw_precache).
 * Console (a "chim" subcommand, no command or cvar of its own): chim actors (status),
 * chim actors list, chim actors trace 0/1, chim actors resetstats, chim actors budget N, chim actors warm 0/1
 * (spawns per tick, 0 = all at once; default 1), chim actors fight (the nearest resident
 * attacks the player), chim actors kill (the nearest resident dies), chim actors summon
 * (TEST: a copy of the nearest resident at the player's feet; chim actors summon REF copies the living resident of
 * that reference instead), chim actors hash LABEL,
 * chim actors clear (forget the change list), chim actors seed N (the levelled lists' session seed), chim actors
 * roomlookup 0/1 (the room number from the worldspawn block, 1, or the whole map text, 0: RoomNumber).
 *
 * Levelled creature lists (actor table version 2, tools/chim/actors.py): a levelled reference of a joining cell is
 * rolled once with the player's level (ChimActors_LevelledPick: the game's rule, read from OpenMW 0.51) and the
 * pick kept in the change list under the reference, so a later join spawns the same creature (or nothing); the
 * spawned creature keeps the list reference's id, so its death and moves are kept the same way. The roll's
 * random numbers come from the reference's key and the session seed (EXPERIMENTAL: OpenMW uses the world's random
 * generator and saves the pick; here a pick that does not fit the change list is rolled again with the same
 * numbers, which gives the same creature at the same level). Not done: the respawn (OpenMW rolls a list again
 * when its creature has been dead min(fCorpseRespawnDelay, fCorpseClearDelay) game hours, 72 in Morrowind.esm,
 * at the next cell load).
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_actors.h"
#include "aw_anim.h"
#include "aw_items.h"
#include "chim/chim_format.h"
#include "chim/chim_actor_table.h"
#include "aw_character.h"
#include "aw_save.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_town.h"          /* the towns' names (OldPlace) */
#include "aw_placemark.h"     /* what a row says of its place: the island's, or an earlier save's, not judged yet */

/* "chim actors ambient ..." (aw_ambient.c sets it at init; NULL: not in this engine) */
void (*aw_ambient_cmd)(void);
#include "aw_state.h"

#define AI_RANGE		1792.0f		/* local units: OpenMW's actors processing range 7168 x 0.25 */

/* CELL-CHANGES-59 slice 6 (ACTOR-STATE-POOL-LIMITS-54): the actors' changes are rows of the world change list
 * (aw_ledger.h ACTORS), one per reference, sorted, no 2,048 ceiling: origin is the ISLAND position (session + origin
 * cell) so a recentre keeps it, or room-local with ROOM; pick a levelled reference's roll (0 not rolled, 1 nothing,
 * 2 + the base it gave); health when left (moved); hours the game time when captured. */
#include "aw_ledger.h"
typedef aw_ledger_actor_t change_t;
#define nchanges	(aw_ledger.actor_count)
#define changes		(aw_ledger.actor)
static long RoomNumber (void);

static aw_changes_t	carried;		/* loaded change entries this module does not place (kept for the next save) */
static int			apply_pending;	/* a load's changes wait for the next window tick (ApplyLoaded) */
static int			apply_of_load;	/* 1: that apply is a save's load's (SaveImport; JoinList) */
static void ApplyLoaded (void);
static int		aw_actors_trace;		/* aw_actors trace 1: one line per tick that spawns */
static struct
{
	unsigned long	joins, leaves, spawned, skipped_dead, skipped_alive, released, kept, rehomed, frees_by_tick, spawn_ticks;
	unsigned long	skipped_disabled, skipped_away, away, visitors;
	unsigned long	cleared;		/* bodies cleared away (ACTOR-RESPAWN-CORPSE-RULES-66) */
	unsigned long	disposed, dispose_kept;	/* bodies the player disposed of; refused as Persistent (CORPSE-DISPOSE-MISSING-65) */
	unsigned long	corpses;		/* dead bodies of a joining cell laid down (OUTDOOR-DEAD-BODY-GONE-66) */
	double			join_time, leave_time, spawn_time, spawn_worst;
} st;

/* Object state (aw_mwhost.c sets it; NULL without the scripts): 1 when a script disabled the placement REFERENCE. */
int (*aw_actor_disabled)(unsigned reference);
/* SCRIPTED-EVENT-FALLING-MAGE-61: a script's Enable of REFERENCE (aw_mwhost.c calls it; set here at init) */
void (*aw_actor_enabled)(unsigned reference);
extern void (*chim_actors_join)(int cx, int cy, const char *map, const float *offset);
extern void (*chim_actors_leave)(int cx, int cy);
extern void (*chim_actors_tick)(void);
extern void (*chim_actors_cmd)(void);
extern void (*aw_levelled_entity)(edict_t *ent);	/* pr_edict.c: an "aw_levelled" entity of a loading map */
int AW_CompanionEdict (edict_t *e);
#include "aw_mappath.h"
#include "aw_tryalloc.h"
dfunction_t *ED_FindFunction (char *name);

static int IsActor (edict_t *e)
{
	const char *c;
	if (e->free || !e->v.classname)
		return 0;
	c = pr_strings + e->v.classname;
	return !strcmp (c, "aw_npc") || !strcmp (c, "aw_creature");
}

/* dbg creatures on|off ("chim actors creatures 0|1"; no command or cvar of its own: the resident registry budget):
 * the outdoor creatures of the actor library (models progs/c_*, tools/creature_library.py) and aw_creature actors.
 * Off: the ones alive are released as a leaving cell releases them (their state kept in the change list) and no new
 * one spawns; on: they come back with their cells' next joins. Default on, not saved. Room creatures (resident
 * models, progs/a_*) are not told apart from the room's NPCs yet. */
static int		creatures_on = 1;
static unsigned long	creatures_skipped;
/* OUTDOOR-DEAD-BODY-GONE-66 ("chim actors corpses 0|1", default 1): a joining cell's dead actor whose body is not yet
 * cleared is spawned and laid down as a body (lootable until fCorpseClearDelay, as the original); 0 = the method before
 * v0.0.66, a dead actor of a joining cell is not spawned at all (its body gone at once). Not saved. */
static int		corpses_on = 1;

static int IsCreature (edict_t *e)
{
	const char *m;
	if (e->free || !e->v.classname)
		return 0;
	if (!strcmp (pr_strings + e->v.classname, "aw_creature"))
		return 1;
	m = e->v.model ? pr_strings + e->v.model : "";
	return !strncmp (m, "progs/c_", 8);
}

static float RefOf (edict_t *e)
{
	eval_t *v = GetEdictFieldValue (e, "aw_ref");
	return v ? v->_float : 0;
}

/* The row of a reference (MAKE: made when missing; NULL when the list cannot take it). The pointer holds until the
 * next made row. */
static change_t *Change (float ref, int make)
{
	if (!(ref >= 1 && ref <= 16777215.0f))
		return NULL;
	return AW_LedgerActor (&aw_ledger, (uint32_t)ref, make);
}

/* LOAD-JOINS-READ-OLD-LIST-REROLL-75: a save's load spawns its map, and the player's scene set-up primes the window
 * (aw_scene.c AW_SceneSpawn: its cells join, TownJoin, HomeJoin), before the save's spawn (aw_save.c AW_SaveSpawn)
 * makes the save's world change list the session's. The joins of that map read the save's list (aw_save.c
 * AW_SaveLoadLedger) and roll nothing again: a levelled point keeps what the save says it gave, a dead creature stays
 * as the save left it; the creatures they queue wait until the list is the session's (SpawnQueued), and their spawn and
 * the load's first apply bring no actor back and clear no body (OpenMW 0.51 statemanagerimp.cpp loadGame changes cell
 * without its change event: scene.cpp Scene::loadCell with respawn false, no CellStore::respawn at a save's load; the
 * next load of a cell in play does both). Before, the joins read the game before the load: a point that had rolled
 * nothing rolled again, a creature stood where the loaded list says the point gave nothing, and the roll went into the
 * list the load then dropped (Seyda Neen, v0.0.75-dev3: 53 creatures queued at the save, 62 after its load). */
static aw_ledger_t *JoinList (void)
{
	aw_ledger_t *l = AW_SaveLoadLedger ();
	return l ? l : &aw_ledger;
}
static change_t *JoinChange (float ref, int make)
{
	if (!(ref >= 1 && ref <= 16777215.0f))
		return NULL;
	return AW_LedgerActor (JoinList (), (uint32_t)ref, make);
}

static edict_t *Player (void)
{
	return svs.clients && svs.clients[0].active ? svs.clients[0].edict : NULL;
}

/* Kept alive: a companion, a fighter that is alive, or within the behaviour range. */
static int Keep (edict_t *e)
{
	edict_t *p = Player ();
	vec3_t d;
	if (AW_CompanionEdict (e) || AW_CombatSlotState (e, NULL) == 1)
		return 1;
	if (!p)
		return 0;
	VectorSubtract (e->v.origin, p->v.origin, d);
	d[2] = 0;
	return DotProduct (d, d) < AI_RANGE * AI_RANGE;
}

/* The actors the session's own map spawned at its start (its entity text, ED_LoadFromFile; the home frame's join is
 * never run for that reason) belong to the home frame, wherever they stand: a town frame covers several cells, and
 * its residents in the cells beside its own were released at once as "left the window", although the frame that
 * holds their ground was in it (CHIM-ACTORS-TOWN-RETURN-EMPTY-47). Such an actor stays while the home frame is in the
 * window or its own cell's frame is, and goes when the last of them leaves. Marked at the first window tick of a
 * map (and after a load); an edict a join spawns is never one. */
static unsigned char	home_own[MAX_EDICTS];
static float			home_ref[MAX_EDICTS];

static void MarkHome (void)
{
	int i;
	memset (home_own, 0, sizeof(home_own));
	for (i=1 ; i<sv.num_edicts && i<MAX_EDICTS ; i++)
	{
		edict_t *e = EDICT_NUM(i);
		if (IsActor (e))
		{
			home_own[i] = 1;
			home_ref[i] = RefOf (e);
		}
	}
}

static int HomeOwned (edict_t *e)
{
	int i = NUM_FOR_EDICT (e);
	return i > 0 && i < MAX_EDICTS && home_own[i] && home_ref[i] == RefOf (e);
}

/* The home frame's cell and whether the window holds it (0 without a window). */
static int HomeCell (int *cx, int *cy, int *held)
{
	return ChimChunks_WindowCell (vec3_origin, cx, cy, held);
}

/* This map's units and the island's: map position + D = island position (the world-state hash's rule). Where the map's
 * frame is centred on a cell D is the centre of the session's origin cell (chim_chunks.c WindowFits: every frame of the
 * country, and of the towns Balmora's). The middle of Seyda Neen's map and of Vivec's is no cell's centre, so they have
 * no origin cell: there D is the town map's own origin, the one TownJoin places the cells' creatures by (aw_town_frame).
 * 1 when one of them is known; 0 (D all 0, positions stay as they are) in a room and outside a CHIM session. A room keeps
 * its own coordinates whatever this says: the callers ask RoomNumber.
 * OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): before, D was 0 on a town's map without an origin cell, so a place there was
 * written into the change list in the town map's own units and read as an island place by the next map, and the other
 * way round: of the creatures around Seyda Neen only those without a row were left on the road beside it (a slaughterfish
 * at -4429 555 of the town's map, -7245 -17365 on the island, stood at 2739 17963 of the frame beside the town, whose
 * place for it is -77 43, and was let go at once as out of the window). Guarded by tests/test_aw_actors_native.py
 * test_places_hold_between_a_town_and_the_wild_beside_it. */
extern int (*aw_town_frame)(const char *map, float *origin, float *core);	/* set below, with TownJoin */
static int IslandOffset (float *d)
{
	int ox, oy;
	float core[4];
	d[0] = d[1] = d[2] = 0;
	if (ChimChunks_OriginCell (&ox, &oy))
	{
		d[0] = ox * 2048.0f + 1024;
		d[1] = oy * 2048.0f + 1024;
		return 1;
	}
	return aw_town_frame && aw_town_frame (sv.name, d, core);
}

/* Game hours since the game's start (the game clock's globals; 0 before the clock runs). */
static float GameHours (void)
{
	if (AW_StateGet (&aw_state, AW_GLOBAL, "amiwind:clock:ready") != 1)
		return 0;
	return AW_StateGet (&aw_state, AW_GLOBAL, "amiwind:clock:days") * 24.0f +
		AW_StateGet (&aw_state, AW_GLOBAL, "amiwind:clock:ms") / 3600000.0f;
}

/* The loaded room's stable number (worldspawn "_aw_cell_int", tools/cell_numbers.py; the same reading as aw_mwhost.c),
 * 0 outdoors or when the map has none (v0.0.57, SAVEGAME-COMPLETE-57: a change entry is keyed by its room).
 *
 * CHIM-CROSSING-SLUGGISH-43 (v0.0.72): the key is looked for in the worldspawn only, the text's first block, up to its
 * closing brace (about 300 bytes). The method before searched the whole map text first and kept the key only when it lay
 * inside the worldspawn: on an outdoor map, which has no such key, every lookup read all of it (Seyda Neen's town map:
 * 231,449 bytes, 1,041 entities), and the first frame after an arrival makes two lookups for every moved actor's row
 * (ApplyLoaded): the long frame of every crossing into a town (the maintainer's v0.0.67 game: 654 ms, the CHIM tick 520
 * of it, its first file at +510 ms, the music stopped 512 ms). The answer is the same either way. "chim actors roomlookup
 * 0|1" (default 1; not saved): 0 = the whole text, the method before, for a comparison in one session. The lookups are
 * counted and timed (the apply's console line, "chim actors"). */
/* REGRESSION CHIM-CROSSING-SLUGGISH-43: broke in v0.0.57 by 9b5c100fd, 0a245fe24; fixed in v0.0.72-dev1 (dd28405f2); guarded by tests/test_aw_actors_native.py::ActorsNativeTests.test_an_arrival_reads_only_the_worldspawn_for_the_room_number; a change here must keep that test passing */
static int			roomlookup_block = 1;
static unsigned long	roomlookup_calls;
static double		roomlookup_time;
#define CELL_INT_KEY		"\"_aw_cell_int\""
#define CELL_INT_KEY_LEN	14
static long RoomNumber (void)
{
	const char *p = sv.worldmodel ? sv.worldmodel->entities : NULL, *key = NULL, *end = NULL, *s;
	long n = 0;
	double t0 = Sys_FloatTime ();
	roomlookup_calls++;
	if (p && roomlookup_block)
	{
		/* the worldspawn block only: nothing after its closing brace is read */
		if ((end = strchr (p, '}')) != NULL)
			for (s = p ; s + CELL_INT_KEY_LEN <= end && !key ; s++)
				if (*s == '"' && !strncmp (s, CELL_INT_KEY, CELL_INT_KEY_LEN))
					key = s;
	}
	else if (p)
	{
		key = strstr (p, CELL_INT_KEY);		/* the method before v0.0.72: the whole map text */
		end = strchr (p, '}');
	}
	roomlookup_time += Sys_FloatTime () - t0;
	if (!p || !key || !end || key > end)
		return 0;
	key += CELL_INT_KEY_LEN;
	while (*key == ' ' || *key == '\t')
		key++;
	if (*key != '"')
		return 0;
	for (key++ ; *key >= '0' && *key <= '9' && n < 0xFFFFFF ; key++)
		n = n * 10 + (*key - '0');
	return *key == '"' ? n : 0;
}
/* REGRESSION CHIM-CROSSING-SLUGGISH-43 end */

/* An actor's state into its change entry (when it leaves, and for a save): dead, where, health, fight, follow. Its
 * death and health as the game keeps them (aw_actorhealth.h: its fight sheet while it fights, else its record), never
 * its entity's health field, which an actor's entity does not carry (ACTOR-HEALTH-STATES-74). */
static void Capture (edict_t *e, change_t *c)
{
	aw_vitals_t v;
	float d[3];
	int state = AW_CombatSlotState (e, NULL), dead;
	int known;
	/* a fighter's values onto its record first: a map change empties the fight slots with no release, so the capture
	 * before it is the fight's last write (aw_actorhealth.h "THE FIGHT SHEET") */
	if (state)
		AW_ActorSheetSync (e);
	AW_ActorVitals (e, &v);
	dead = v.dead || AW_ActorIsDead (e);
	known = IslandOffset (d);
	/* death stays until its respawn (slice 7, Respawned): an actor a level change spawned again from its map is not
	 * alive again; the time it is first kept dead is its time of death */
	if (!c->dead && dead)
		c->died = GameHours () > 0 ? GameHours () : 0;
	c->dead = c->dead || dead;
	c->fight = state == 1 && !dead;
	c->follow = AW_CompanionEdict (e) ? 1 : 0;
	c->moved = 1;
	c->health = v.current[AW_VITAL_HEALTH];
	c->room = RoomNumber ();
	if (c->room)
		d[0] = d[1] = d[2] = 0;		/* a room keeps its own coordinates */
	VectorAdd (e->v.origin, d, c->origin);
	VectorCopy (e->v.angles, c->angles);
	c->angles[1] = anglemod (c->angles[1]);
	/* within the saved form's checks (aw_ledger.c), so one odd value never refuses the whole save */
	if (!(c->health >= -10000 && c->health <= 100000))
		c->health = c->health > 0 ? 100000 : -10000;
	c->hours = GameHours ();
	if (!(c->hours >= 0 && c->hours <= 10000000))
		c->hours = 0;
	/* a row of play now, no longer a load's scene row (SceneTaken below); outdoors its place is the island's */
	c->unused = known && !c->room ? AW_PLACE_ISLAND : 0;
}

/* SAVE-LOAD-ACTOR-ROWS-GROW-75: a row a load made from the save's entry of an actor alive then (aw_ledger.h
 * AW_LEDGER_ACTOR_SCENE), now that its actor has taken it (ApplyLoaded, SpawnOne): a death, a fight or a levelled pick
 * stays a row, as play keeps one for them (the fight's capture every tick, the roll, the death); a row of nothing else
 * (where it stood, following) goes, as that actor had no row before the save. Before, every such row stayed: a save
 * at Seyda Neen's start held 97 rows and the town map's 17 actors as entries, its load kept 114 rows, and a save after
 * that load wrote all 114 as rows (no entry), each of the 17 keeping a row for the rest of the game as no actor
 * without a save in between does. */
static void SceneTaken (uint32_t key)
{
	change_t *c = AW_LedgerActor (&aw_ledger, key, 0);
	if (!c || !(c->unused & AW_LEDGER_ACTOR_SCENE))
		return;
	if (c->dead || c->fight || c->pick)
		c->unused &= ~AW_LEDGER_ACTOR_SCENE;	/* what it says of its place stays (aw_placemark.h) */
	else
		AW_LedgerActorDrop (&aw_ledger, key);
}

/* OUTDOOR-CREATURES-REGRESSION-66, THE PLACES OF EARLIER SAVES (v0.0.79). Until v0.0.79 a place on a town's map without an
 * origin cell (IslandOffset) went into the list in the town map's own units, and a save made there holds such a place for
 * every actor alive then. Such a place has two readings: the island's, and the numbers on a town's map T (the place on
 * the island is then the numbers plus T's origin). A town's map centred on a cell (CellCentred: Balmora's) is never such
 * a T: every version kept the island's places there, so that reading is never the true one. WHICH PLACES ARE JUDGED:
 * those of a save no engine from v0.0.79 on has written (it has no AW_PLACES_FACT; SaveImport), each once, when its actor
 * takes its row; until then the row says so from save to save (AW_PLACE_OLD in its UNUSED byte, its facing in a save:
 * aw_placemark.h). A place this engine wrote or judged is AW_PLACE_ISLAND and never judged again. A row without either
 * mark in a save with the fact was written by an earlier engine in between: it may be either (-4429 555 is a place of
 * Seyda Neen's map and one a script may have chosen on the island, 18,140 units away), so it stays as stored and is
 * counted; "dbg oldplaces next" has the next load judge those too, for the player to try on a copy of the save. THE
 * BOUND: a reading is possible when it puts the actor within OLD_PLACE_NEAR units (two exterior cells of 2048) of where
 * its own placement stands on the island; a follower's, of where the player stands. The stored place is put right only when the island's
 * reading is not possible and exactly one town's is, its numbers lying on T's map (the core and one cell around it). In
 * every other case, both possible or neither, it is left as stored. Seyda Neen's origin is 18,140 units from the
 * island's zero and Vivec's 24,450: there the two readings are never both possible. Known limit, in an earlier version's
 * save and after "next", a true place read as a town map's, its actor then back near its own point: an actor of Seyda
 * Neen or Vivec that a script moved outdoors to the country around the island's zero (Balmora's), where the place's
 * numbers happen to lie within 4,096 of its own point's on the town map. An actor a script made has no placement to
 * measure from: left as stored. Guarded by tests/test_aw_actors_native.py
 * test_an_earlier_saves_places_on_a_town_map_are_put_right, test_a_town_map_centred_on_a_cell_has_an_origin_cell and
 * test_this_versions_places_are_never_read_as_an_earlier_saves. */
#define OLD_PLACE_NEAR	4096.0f
static unsigned long	old_places;		/* stored places put right, this session */
static int				old_places_next;	/* dbg oldplaces next: the next load judges the rows without a mark too */
/* the list's places outdoors without a mark; *WAIT: those of an earlier save, still to be judged */
static int PlacesBare (const aw_ledger_t *l, int *wait)
{
	int i, bare = 0;
	for (*wait = i = 0 ; i<l->actor_count ; i++)
		if (l->actor[i].moved && !l->actor[i].room)
		{
			bare += !(l->actor[i].unused & AW_PLACE_STATES);
			*wait += (l->actor[i].unused & AW_PLACE_OLD) != 0;
		}
	return bare;
}
static void OldPlacesSay (void)
{
	int wait, bare = PlacesBare (&aw_ledger, &wait);
	Con_Printf ("chim actors: %lu places of an earlier version's save put right (kept in a town map's own units)\n",
		old_places);
	Con_Printf ("chim actors: %d places of an earlier version's save wait for their actors; %d without a mark, written by an "
		"earlier version after this one, stay as stored%s\n", wait, bare,
		old_places_next ? "; the next load judges those of its save too (dbg oldplaces cancel)" : "");
}
static int OldPlaceNear (const float *place, const float *shift, const float *own)
{
	float x = place[0] + shift[0] - own[0], y = place[1] + shift[1] - own[1];
	return x*x + y*y <= OLD_PLACE_NEAR*OLD_PLACE_NEAR;
}
/* ORIGIN, the middle of a town's map on the island, is a cell's centre: the map has an origin cell (IslandOffset) */
static int CellCentred (const float *origin)
{
	float x = (origin[0] - 1024) / 2048.0f, y = (origin[1] - 1024) / 2048.0f;
	return x == floor (x) && y == floor (y);
}
/* C's actor takes its row on this map; PLACED, where the map or the table placed it, and D, the offset, in its units */
static void OldPlace (change_t *c, const float *placed, const float *d)
{
	float own[3], origin[3], core[4], found[3];
	edict_t *p = c->follow ? Player () : NULL;
	int i, n = 0;
	if (!(c->unused & AW_PLACE_OLD) || !c->moved || c->room || !aw_town_frame)
		return;
	c->unused = (c->unused & ~AW_PLACE_STATES) | AW_PLACE_ISLAND;	/* judged, whatever comes of it: its actor stands there */
	if (p)
		placed = p->v.origin;
	VectorAdd (placed, d, own);
	VectorCopy (vec3_origin, found);
	if (OldPlaceNear (c->origin, vec3_origin, own))
		return;
	for (i=0 ; i<AW_TOWN_COUNT ; i++)
		if (aw_town_frame (AW_Town (i)->name, origin, core) && !CellCentred (origin) &&
			c->origin[0] >= core[0] - 2048 && c->origin[0] <= core[2] + 2048 &&
			c->origin[1] >= core[1] - 2048 && c->origin[1] <= core[3] + 2048 && OldPlaceNear (c->origin, origin, own))
		{
			VectorCopy (origin, found);
			n++;
		}
	if (n != 1)
		return;
	VectorAdd (c->origin, found, c->origin);
	old_places++;
}

/* CELL-CHANGES-59 slice 7, respawn (aw_ledger.h; the rules of OpenMW 0.51 Creature::respawn, Npc::respawn and
 * CreatureLevList::respawn, run at the cell's load): a dead actor whose reference is a levelled creature list's, or whose
 * record is flagged Respawn (the build's reference identity table), comes back as the game data has it once
 * min(fCorpseRespawnDelay, fCorpseClearDelay) game hours have passed since its death: its row goes back to nothing
 * (a levelled list rolls again) and its live record goes. Any other dead actor stays dead. 1 when it came back. */
/* aw_mwhost.c binds these (NULL in builds and tests without them: no flags known, the GMSTs' defaults, no record) */
uint32_t (*aw_actors_ref_flags)(uint32_t key, aw_ledger_respawn_t *rule);
int (*aw_actors_forget)(uint32_t reference);
static uint32_t RefFlags (uint32_t key, aw_ledger_respawn_t *rule)
{
	return aw_actors_ref_flags ? aw_actors_ref_flags (key, rule) : 0;
}
static int Respawned (change_t *c)
{
	aw_ledger_respawn_t rule = AW_LEDGER_RESPAWN_DEFAULT;
	uint32_t flags;
	if (!c || !c->dead)
		return 0;
	flags = RefFlags (c->key, &rule);
	if (!AW_LedgerActorRespawns (c, (flags & (AW_REFS_RESPAWN | AW_REFS_LEVELLED)) != 0, GameHours (), &rule))
		return 0;
	if (aw_actors_forget)
		aw_actors_forget (c->key);
	/* CORPSE-LOOT-60: what was taken from or put into the body goes too (it comes back with its data's inventory,
	 * its levelled entries rolled again on the next open) */
	if (aw_ledger_on)
		AW_LedgerContentDrop (&aw_ledger, c->key);
	AW_LedgerActorReset (c);
	aw_ledger_events.actors++;
	Con_Printf ("Respawn: actor %lu is back as the game data has it.\n", (unsigned long)c->key);
	return 1;
}

/* ACTOR-RESPAWN-CORPSE-RULES-66, the body clearing (aw_ledger.h AW_LedgerActorClears; OpenMW 0.51 cellstore.cpp
 * clearCorpse): at the cell's load a dead actor that does not come back (no Respawn flag, no levelled list) and whose
 * record is not Persistent loses its body fCorpseClearDelay game hours after its death (72 in Morrowind.esm): the body
 * and what it carried go for good, the actor stays dead (its row keeps DEAD and CLEARED). 1 when the body is gone. */
static int Cleared (change_t *c)
{
	aw_ledger_respawn_t rule = AW_LEDGER_RESPAWN_DEFAULT;
	uint32_t flags;
	if (!c || !c->dead)
		return 0;
	if (c->cleared)
		return 1;
	flags = RefFlags (c->key, &rule);
	if (!AW_LedgerActorClears (c, flags, GameHours (), &rule))
		return 0;
	if (aw_ledger_on)
		AW_LedgerContentDrop (&aw_ledger, c->key);	/* the body's loot goes with it */
	st.cleared++;
	Con_Printf ("Corpse: actor %lu's body is cleared away (dead for good).\n", (unsigned long)c->key);
	return 1;
}

/* ACTOR-DEAD-RESPAWN-INTERIOR-65 (ACTOR-STATE-NOT-READ-ON-SPAWN-54): the actor record (aw_actorstate.c) is the other
 * keeper of a death: a script's SetHealth 0, a spell or a fall kills the record (AW_ActorKill) without a fight's slot,
 * so the change list may not know it. aw_mwhost.c binds this: 1 when the live record of REFERENCE is dead (NULL in
 * builds and tests without the scripts). */
int (*aw_actor_dead_record)(unsigned reference);

/* The change row of REF with the record's death on it: a record that is dead gives its row the death (made when
 * missing, the time of death now), so the spawn and the map's own actors keep it dead as a fight's death. */
static change_t *DeadRow (float ref)
{
	change_t *c = Change (ref, 0);
	if ((c && c->dead) || !aw_actor_dead_record || !(ref >= 1 && ref <= 16777215.0f) ||
		!aw_actor_dead_record ((unsigned)ref))
		return c;
	if (!c && !(c = Change (ref, 1)))
		return NULL;
	c->died = GameHours () > 0 ? GameHours () : 0;
	c->dead = 1;
	return c;
}

/* A map's change list waits until the player has spawned (the scene's set-up empties the combat slots before that). */
static int ApplyWaits (void)
{
	return svs.maxclients < 1 || !svs.clients || !svs.clients[0].active || !svs.clients[0].spawned;
}

static void Release (edict_t *e)
{
	change_t *c = Change (RefOf (e), 1);
	if (c)
		Capture (e, c);
	AW_SaveCaptureActor (e);	/* its saved row (its greetings) first: unloaded, never lost (SAVE-ACTOR-ROWS-256-66) */
	AW_CombatForget (e);
	ED_Free (e);
	st.released++;
}

/* The client learns models and sounds a join precached (prototype shortcut). */
static int			warm_on;		/* chim actors warm 0/1 (below) */
static struct {unsigned long models, voices, sounds; double model_time, voice_time, sound_time, worst;} wst;

static void ClientLists (int sounds)
{
	int i;
	/* as CL_ParseServerInfo: a mover model (registered by name at a spawn, AW_AnimLazy) is not loaded here; it
	 * loads while worn */
	for (i=1 ; i<MAX_MODELS && sv.model_precache[i] ; i++)
		if (!cl.model_precache[i])
			cl.model_precache[i] = AW_AnimLazy (sv.model_precache[i]) ? Mod_FindName (sv.model_precache[i]) :
				Mod_ForName (sv.model_precache[i], false);
	if (sounds)
		for (i=1 ; i<MAX_SOUNDS && sv.sound_precache[i] ; i++)
			if (!cl.sound_precache[i])
				cl.sound_precache[i] = S_PrecacheSound (sv.sound_precache[i]);
}

/* chim actors warm 1: the sounds a spawn added (its animation layout's footsteps and the like) reach the client one
 * per tick on the ticks after it, never in the spawn's own tick; until then such a sound does not play (the client
 * plays nothing for an index it has not loaded). 1 when this tick loaded one. */
static int ClientSoundStep (void)
{
	int i;
	double t0;
	for (i=1 ; i<MAX_SOUNDS && sv.sound_precache[i] ; i++)
		if (!cl.sound_precache[i])
		{
			t0 = Sys_FloatTime ();
			cl.sound_precache[i] = S_PrecacheSound (sv.sound_precache[i]);
			t0 = Sys_FloatTime () - t0;
			wst.sounds++;
			wst.sound_time += t0;
			if (t0 > wst.worst)
				wst.worst = t0;
			if (aw_actors_trace)
				Con_Printf ("actors: tick warmed client sound %s in %.1f ms\n", sv.sound_precache[i], t0*1000);
			return 1;
		}
	return 0;
}

static int AliveWithRef (float ref, edict_t *self)
{
	int i;
	edict_t *e;
	if (!ref)
		return 0;
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (e != self && IsActor (e) && RefOf (e) == ref)
			return 1;
	}
	return 0;
}

/* A joining frame's actors wait in a queue and are spawned a few per tick
 * (chim actors budget N, default 1; 0 = all at once, the first prototype's way),
 * the nearest to where the player will be in half a second first. */
#define MAX_PENDING		256
typedef struct
{
	char	*text;			/* the entity's text after its '{' */
	vec3_t	origin;			/* session position (frame offset added) */
	vec3_t	offset;
	short	cx, cy;
	short	warmed;			/* chim actors warm 1: loads already done ahead of the spawn (0 model, 1 voice, 2 both) */
	short	table;			/* 1: from the actor table, REC holds the placement */
	chim_actor_record_t	rec;
	float	scale;			/* the table's instance scale (1: none) */
	short	visitor;		/* 1: an actor of another place a PositionCell brought here (its row places it) */
	float	ref;			/* its reference (aw_ref), once read (kept: disabled) */
	unsigned	levelled;	/* a levelled list's pick: its record's base hash (0 none; MWSCRIPT-UNPLACED-ATTACH-62) */
	short	loaded;			/* 1: queued by a save's load (JoinList): its spawn brings none back, clears no body */
} pending_t;
void (*aw_actors_levelled_spawned)(edict_t *ent, unsigned hash);
/* WANDER-DOOR-AFTER-LOAD-67: an actor's placement, told when it is spawned (SpawnOne, SPAWNED 1) or moved off it by its
 * row (ApplyLoaded, SPAWNED 0: a window's actor its spawn told already keeps that one): aw_ambient.c
 * AW_AmbientPlacedAt keeps its package's routes there (NULL: nothing told) */
void (*aw_actors_placed)(edict_t *ent, const float placed[3], int spawned);
/* COMBAT-RESUMED-FIGHT-TARGETS-PLAYER-68: a row's kept fight starts again (SpawnOne, ApplyLoaded) through the script
 * host, which knows whom the actor was told to fight (aw_mwhost.c fight_resume: its order's target, the player only
 * when the order names the player or there is none). NULL (builds and tests without the script host): against the
 * player, as before. 1 when it fights. */
int (*aw_actors_fight_resume)(edict_t *ent);
static int FightResume (edict_t *ent)
{
	return aw_actors_fight_resume ? aw_actors_fight_resume (ent) : AW_CombatTestEngage (ent, 0);
}
static edict_t	*spawned_last;	/* SpawnOne's edict when it spawned one */

static pending_t	pending[MAX_PENDING];
static int			npending;
/* SCRIPTED-EVENT-FALLING-MAGE-61 (a): the actors of joined cells that were not spawned because a script had disabled
 * them, kept with their entity text (a few hundred bytes each) while their cell is in the window, so a script's Enable
 * spawns the actor at once (the next tick), not at its cell's next join; dropped with their cell, a full list keeps the
 * old way (the next join). */
#define MAX_KEPT		16
static pending_t	waitq[MAX_KEPT];
static int			nwaitq;
static unsigned long	kept_full, kept_enabled;
#define SPAWN_DISABLED	(-1)
#define SPAWN_FULL		(-2)	/* no entity slot to spare: refused, the session goes on (ActorRoom) */
static int			budget_n = 1;		/* chim actors budget N: spawns per tick (0: all at once) */
/* chim actors warm 1 (default 0, experimental): a queued actor's first-time loads (its model file, then its voice)
 * each take a tick of their own before the tick that spawns it, so no single tick pays a model load, a voice load
 * and the spawn together. A load that was already done costs nothing and takes no tick. */
sfx_t *S_FindName (char *name);		/* snd_dma.c */

/* The value of key in an entity's text (the pending copy), or "" */
static void TextValue (const char *text, const char *key, char *out, int size)
{
	char pat[64];
	const char *s, *e;
	int n;
	out[0] = 0;
	snprintf (pat, sizeof(pat), "\"%s\" \"", key);
	if (!(s = strstr (text, pat)))
		return;
	s += strlen (pat);
	if (!(e = strchr (s, '"')) || (n = (int)(e - s)) <= 0 || n >= size)
		return;
	memcpy (out, s, n);
	out[n] = 0;
}

/* One warm step for q: 1 when it used this tick for a load (the spawn waits for a later tick). */
static char warm_note[MAX_QPATH+64];
static int WarmStep (pending_t *q)
{
	char name[MAX_QPATH];
	double t0;
	model_t *m;
	sfx_t *sfx;
	while (q->warmed < 2)
	{
		TextValue (q->text, q->warmed ? "aw_voice" : "model", name, sizeof(name));
		q->warmed++;
		if (!name[0])
			continue;
		t0 = Sys_FloatTime ();
		if (q->warmed == 1)
		{
			m = Mod_FindName (name);
			if (!m->needload && (m->type != mod_alias || Cache_Check (&m->cache)))
				continue;		/* already in memory */
			Mod_ForName (name, false);
			t0 = Sys_FloatTime () - t0;
			wst.models++;
			wst.model_time += t0;
		}
		else
		{
			sfx = S_FindName (name);
			if (!sfx || Cache_Check (&sfx->cache))
				continue;
			S_PrecacheSound (name);
			t0 = Sys_FloatTime () - t0;
			wst.voices++;
			wst.voice_time += t0;
		}
		if (t0 > wst.worst)
			wst.worst = t0;
		/* printed after the tick is timed (SpawnQueued): a console line inside the tick would be counted as its work */
		if (aw_actors_trace)
			snprintf (warm_note, sizeof(warm_note), "actors: tick warmed %s %s in %.1f ms\n",
				q->warmed == 1 ? "model" : "voice", name, t0*1000);
		return 1;
	}
	return 0;
}

static void PendingDrop (int i)
{
	free (pending[i].text);
	pending[i] = pending[--npending];
}

/* A queued actor a script had disabled: kept (its text moves with it) in island coordinates, so a recentre of the
 * session between now and the Enable does not move it; 1 kept, 0 the list is full (the caller frees it). */
static int KeepDisabled (pending_t *q)
{
	float d[3];
	int i;
	for (i=0 ; i<nwaitq ; i++)
		if (waitq[i].ref == q->ref)
		{
			free (waitq[i].text);		/* the same reference joined again: the newer copy */
			waitq[i] = waitq[--nwaitq];
			break;
		}
	if (nwaitq == MAX_KEPT)
	{
		kept_full++;
		return 0;
	}
	IslandOffset (d);
	waitq[nwaitq] = *q;
	waitq[nwaitq].offset[0] += d[0];
	waitq[nwaitq].offset[1] += d[1];
	waitq[nwaitq].origin[0] += d[0];
	waitq[nwaitq].origin[1] += d[1];
	nwaitq++;
	return 1;
}

static void KeptDrop (int i)
{
	free (waitq[i].text);
	waitq[i] = waitq[--nwaitq];
}

/* A script's Enable (aw_mwhost.c): a kept actor of a cell still in the window goes back to the queue, the nearest
 * first as every queued one (it spawns on the next tick). Nothing for an actor not kept here (not loaded, a room's,
 * or hidden as an edict: aw_mwhost.c shows that one again). */
static void Enabled (unsigned reference)
{
	float d[3];
	int i;
	for (i=0 ; i<nwaitq ; i++)
		if (waitq[i].ref == (float)reference)
		{
			if (npending == MAX_PENDING)
				return;		/* the queue is full: it stays kept for the next Enable or its cell's next join */
			IslandOffset (d);
			pending[npending] = waitq[i];
			pending[npending].offset[0] -= d[0];
			pending[npending].offset[1] -= d[1];
			pending[npending].origin[0] -= d[0];
			pending[npending].origin[1] -= d[1];
			pending[npending].warmed = 0;
			pending[npending].loaded = 0;		/* an Enable in play */
			npending++;
			waitq[i] = waitq[--nwaitq];		/* the text went with it */
			kept_enabled++;
			if (aw_actors_trace)
				Con_Printf ("actors: reference %lu enabled: spawns on the next tick\n", (unsigned long)reference);
			return;
		}
}

/* ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77: an actor takes an entity slot only while the slots held for what play adds
 * besides actors stay free: the companion and the arena foe, four fighters' held weapon and shield, the dropped items
 * and the carried lights (the map gate's runtime reserve, tools/map_engine_limits.py runtime_edicts, and the sum
 * aw_combat.c ITEMS_KEPT keeps; tests/test_aw_actors_native.py holds them equal). Before, every actor's spawn (a window
 * cell's, a room's levelled creature, and through AW_ActorsSpawnVisitor a summon, a follower or visitor, a script's
 * placement, a rest's creature, a resurrection, dbg spawn) went straight to ED_Alloc, which ends the session when the
 * table is full, while the dropped items, the script-placed objects and the Halloween stage were refused. A spare slot
 * is one never used on this map or a freed one past ED_Alloc's half second (its own rule); the common case, a table
 * far from full, looks at no edict. */
#define ACTORS_EDICTS_KEPT	(2 + 4 * AW_ITEMS_KINDS + AW_INVENTORY_DROPS + AW_ITEMS_CARRIERS)
static unsigned long	full_refused;		/* actors refused for want of a spare slot, this session */
static float			full_said_ref = -2;	/* the last refused reference named on the console, and when */
static double			full_said_at;
int AW_ActorsEdictRoom (int spare);		/* the rule alone, for its test: SPARE slots let one more actor in */
int AW_ActorsEdictRoom (int spare)
{
	return spare > ACTORS_EDICTS_KEPT;
}
static int ActorRoom (void)
{
	int i, spare = MAX_EDICTS - sv.num_edicts;
	edict_t *e;
	if (AW_ActorsEdictRoom (spare))
		return 1;
	for (i=svs.maxclients+1 ; i<sv.num_edicts && !AW_ActorsEdictRoom (spare) ; i++)
	{
		e = EDICT_NUM(i);
		if (e->free && (e->freetime < 2 || sv.time - e->freetime > 0.5))
			spare++;
	}
	return AW_ActorsEdictRoom (spare);
}
/* The refusal on the console: what (the spawn's kind, its reference, record id and model, read from its text) and
 * where (its place in session units, the map), with the table's use. The same reference again only after 5 s: the
 * window's queue asks again every tick while it waits. */
static void Refused (const pending_t *q, const char *kind)
{
	char id[64], model[MAX_QPATH], at[64];
	float ref = q->table ? (float)q->rec.key : q->ref;
	int i, live = 0;
	full_refused++;
	if (!q->table && ref <= 0)
	{
		TextValue (q->text, "aw_ref", at, sizeof(at));
		ref = at[0] ? Q_atof (at) : 0;
	}
	if (ref == full_said_ref && sv.time - full_said_at < 5)
		return;
	full_said_ref = ref;
	full_said_at = sv.time;
	TextValue (q->text, "aw_source_id", id, sizeof(id));
	TextValue (q->text, "model", model, sizeof(model));
	if (q->table)
		snprintf (at, sizeof(at), "%.0f %.0f %.0f", q->rec.origin[0] + q->offset[0], q->rec.origin[1] + q->offset[1],
			q->rec.origin[2]);
	else
	{
		TextValue (q->text, "origin", at, sizeof(at));
		if (!at[0])
			snprintf (at, sizeof(at), "%s", q->visitor ? "its row's place" : "?");
	}
	for (i=0 ; i<sv.num_edicts ; i++)
		if (!EDICT_NUM(i)->free)
			live++;
	Con_Printf ("actors: no entity slot to spare for %s %s (ref %.0f, model %s) at %s in %s: %ld of %ld used, %ld live; "
		"refused, the session goes on (%d kept free for items, lights, drops, companion and arena)\n", kind,
		id[0] ? id : "?", ref, model[0] ? model : "?", at, sv.name, (long)sv.num_edicts, (long)MAX_EDICTS, (long)live,
		ACTORS_EDICTS_KEPT);
}

static int SpawnOne (pending_t *q, const char *kind)
{
	edict_t *ent;
	dfunction_t *func;
	server_state_t was = sv.state;
	change_t *c;
	float ref, placed[3];
	char *data;

	if (!ActorRoom ())
	{
		Refused (q, kind);
		return SPAWN_FULL;
	}
	ent = ED_Alloc ();
	if (NUM_FOR_EDICT (ent) < MAX_EDICTS)
		home_own[NUM_FOR_EDICT (ent)] = 0;		/* a window join's actor: its cell's, never the home frame's */
	data = ED_ParseEdict (q->text, ent);
	if (!data || !IsActor (ent))
	{
		ED_Free (ent);
		return 0;
	}
	if (!creatures_on && IsCreature (ent))
	{
		ED_Free (ent);			/* dbg creatures off: its levelled pick and state stay for when they are on */
		creatures_skipped++;
		return 0;
	}
	if (q->table)
	{
		/* the actor table (EXPERIMENTAL): the base's text, the record's placement in its cell's local units */
		eval_t *v;
		VectorCopy (q->rec.origin, ent->v.origin);
		ent->v.angles[0] = ent->v.angles[2] = 0;
		ent->v.angles[1] = q->rec.yaw;
		if ((v = GetEdictFieldValue (ent, "aw_ref")) != NULL)
			v->_float = (float)q->rec.key;
		if ((v = GetEdictFieldValue (ent, "aw_ground_baked")) != NULL)
			VectorCopy (q->rec.origin, v->vector);
		if ((v = GetEdictFieldValue (ent, "aw_ground_valid")) != NULL)
			v->_float = (q->rec.flags & CHIM_ACTOR_BAKED) ? 1 : 0;
		/* the instance scale (version 3): the entity's aw_scale, which the client draws (AWU_SCALE); not when the
		 * base names a model already baked at that scale (record flag CHIM_ACTOR_SCALED_MODEL, the older method) */
		if (q->scale != 1.0f && !(q->rec.flags & CHIM_ACTOR_SCALED_MODEL) &&
			(v = GetEdictFieldValue (ent, "aw_scale")) != NULL)
			v->_float = q->scale;
	}
	ref = RefOf (ent);
	/* the record's death too (ACTOR-DEAD-RESPAWN-INTERIOR-65); a room's levelled creature spawned while a save's load
	 * waits for its spawn: the save's row (its records are the save's only at that spawn; ApplyLoaded reads both) */
	c = q->loaded && AW_SaveLoadLedger () ? JoinChange (ref, 0) : DeadRow (ref);
	if (!q->loaded)
	{
		Respawned (c);		/* slice 7: a dead one whose time has come is back */
		Cleared (c);		/* ACTOR-RESPAWN-CORPSE-RULES-66: or its body goes for good */
	}						/* a save's load: as the save left it (JoinList) */
	if (c && c->dead && (c->cleared || !corpses_on))
	{
		/* its body was cleared away (dead for good), or chim actors corpses 0 (the method before v0.0.66: a dead
		 * actor of a joining cell is not spawned at all) */
		ED_Free (ent);
		st.skipped_dead++;
		return 0;
	}
	/* a script's Disable (aw_mwhost.c object state, v0.0.51): not spawned while disabled; kept by the caller (KeepDisabled)
	 * so a later Enable spawns it at once (SCRIPTED-EVENT-FALLING-MAGE-61), else with its cell's next join */
	if (aw_actor_disabled && ref > 0 && aw_actor_disabled ((unsigned)ref))
	{
		ED_Free (ent);
		st.skipped_disabled++;
		q->ref = ref;
		return SPAWN_DISABLED;
	}
	if (AliveWithRef (ref, ent))
	{
		ED_Free (ent);
		st.skipped_alive++;
		return 0;
	}
	/* PositionCell (v0.0.62): an actor its row puts in a room other than this place is there, not here */
	if (c && c->moved && !c->follow && c->room && c->room != RoomNumber ())
	{
		ED_Free (ent);
		st.skipped_away++;
		return 0;
	}
	if (q->visitor)
	{
		/* an actor of another place: its home's baked ground point means nothing here; the row places it */
		eval_t *v;
		float d[3];
		if (!c || !c->moved)
		{
			ED_Free (ent);
			return 0;
		}
		/* the row's place in this session's units: a room keeps its own, outdoors the island position less the
		 * session's origin (v0.0.62: a placed actor outdoors; the spawn function sees where it really stands) */
		IslandOffset (d);
		if (c->room)
			d[0] = d[1] = d[2] = 0;
		if ((v = GetEdictFieldValue (ent, "aw_ground_valid")) != NULL)
			v->_float = 0;
		if ((v = GetEdictFieldValue (ent, "aw_ground_baked")) != NULL)
			VectorSubtract (c->origin, d, v->vector);
		VectorSubtract (c->origin, d, ent->v.origin);
		ent->v.angles[0] = ent->v.angles[2] = 0;
		ent->v.angles[1] = c->angles[1];
	}
	ent->v.origin[0] += q->offset[0];
	ent->v.origin[1] += q->offset[1];
	{
		/* The builder's baked ground point (aw_ground_baked, AW_NPCFloor) moves with the frame's offset, so a
		 * joined frame's actor keeps its exact standing height as at a level start. */
		eval_t *baked = GetEdictFieldValue (ent, "aw_ground_baked");
		if (baked)
		{
			baked->vector[0] += q->offset[0];
			baked->vector[1] += q->offset[1];
		}
	}
	func = ED_FindFunction (pr_strings + ent->v.classname);
	if (!func)
	{
		ED_Free (ent);
		return 0;
	}
	pr_global_struct->self = EDICT_TO_PROG(ent);
	sv.state = ss_loading;		/* the spawn function precaches its model and voice */
	PR_ExecuteProgram (func - pr_functions);
	sv.state = was;
	VectorCopy (ent->v.origin, placed);	/* WANDER-DOOR-AFTER-LOAD-67: where the placement puts it, before its row */
	if (c && c->moved && !ent->free)
	{
		float d[3];
		if (IslandOffset (d) && !q->visitor)
			OldPlace (c, placed, d);	/* an earlier save's place in a town map's own units (v0.0.79) */
		if (c->room)
			d[0] = d[1] = d[2] = 0;		/* a room keeps its own coordinates */
		VectorSubtract (c->origin, d, ent->v.origin);
		VectorCopy (c->angles, ent->v.angles);
		SV_LinkEdict (ent, false);
		/* a fight it was in goes on, with the health it had (the combat sheet's) */
		if (!c->dead && c->fight && FightResume (ent))
			AW_CombatSetHealth (ent, c->health);
	}
	/* its package's routes stay where the placement put it, wherever its row moved it (aw_ambient.c) */
	if (aw_actors_placed && !ent->free)
		aw_actors_placed (ent, placed, 1);
	if (c && c->dead && !ent->free)
	{
		/* OUTDOOR-DEAD-BODY-GONE-66: the body lies where it fell, lootable, until its clear delay (OpenMW 0.51
		 * cellstore.cpp clearCorpse at the cell's load; the same as a room's or the home map's bodies, ApplyLoaded).
		 * A saved death laid down again: no second essential message. Without a combat slot to hold it, it is not
		 * left standing: freed as before, a finding in the log. */
		if (!AW_CombatLayCorpse (ent))
		{
			Con_Printf ("actors: ref %.0f dead: no combat slot, its body not laid down\n", ref);
			ED_Free (ent);
			st.skipped_dead++;
			return 0;
		}
		st.corpses++;		/* and below: its record's script runs on a body too (OpenMW) */
	}
	if (!ent->free && ref >= 1 && ref <= 16777215.0f)
		SceneTaken ((uint32_t)ref);	/* a load's scene row, taken now (SAVE-LOAD-ACTOR-ROWS-GROW-75) */
	st.spawned++;
	spawned_last = ent;
	if (q->levelled && aw_actors_levelled_spawned && !ent->free)
		aw_actors_levelled_spawned (ent, q->levelled);	/* its record's script (aw_mwhost.c) */
	return 1;
}

/* The actor table (EXPERIMENTAL, "chim actors table 1"; tools/chim/actors.py): a joining frame's actors come
 * from the island-wide table, the records of the frame's cell, instead of its frame map's entity text. Off by
 * default: the frame maps' actors, as before. */
static int		table_on;
static struct
{
	int					tried, ok;
	chim_actor_head_t	head;
	unsigned char		*cells, *bases, *lists, *scales;
	unsigned long		joins, records, spawnable, no_model, not_actor, full;
	unsigned long		levelled, levelled_none, levelled_no_model, levelled_kept;
	unsigned long		load_nothing_kept;	/* points a save's load kept empty (LOAD-JOINS-READ-OLD-LIST-REROLL-75) */
} table;
static unsigned		roll_seed;			/* chim actors seed N */

/* LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71 (OUTDOOR-CREATURES-MISSING-66, v0.0.71): a levelled creature point's pick when its
 * cell loads (an outdoor cell's join, a room's levelled entity). A creature the point gave is kept (its row's pick, 2 +
 * the base) until it has been dead long enough (Respawned). A point never rolled rolls with its reference's own numbers
 * and the session seed (ChimActors_RollSeed: the builder's prediction, tools/chim/actors.py levelled_pick). A point that
 * rolled NOTHING rolls again at every later load of its cell, as the original's: OpenMW 0.51
 * apps/openmw/mwworld/cellstore.cpp CellStore::respawn runs at each load of a cell and calls respawn() for every levelled
 * creature reference (outside the iMonthsToRespawn check, which only containers have), and
 * apps/openmw/mwclass/creaturelevlist.cpp CreatureLevList::respawn sets mSpawn when no creature was spawned, so
 * insertObjectRendering rolls getLevelledItem again with the world's random numbers. Before, the nothing stayed in the
 * change list for good, and with the fixed seed the same points stayed empty in every game: 17 of the 29 levelled points
 * around the Ascadian Isles spot of the maintainer's v0.0.70-dev7 game, 47 of Seyda Neen's 97. Such a roll takes numbers
 * of its own (its reference's mixed with a count of these rolls and the game's minute), so a later load can give a
 * creature; what it gives is kept as any pick (the save carries it), a nothing again rolls at the next load.
 * "chim actors reroll 0|1" (default 1; not saved): 0 = the method before (a nothing kept for good), for a comparison.
 * The native test tests/test_aw_actors_native.py test_a_point_that_rolled_nothing_rolls_again_at_its_next_load fails on
 * the method before. */
static int				reroll_on = 1;
static unsigned long	rerolled, rerolled_some;

/* THE TOWN SEAM, ONE ROLL (OUTDOOR-CREATURES-MISSING-66, v0.0.77): the original rolls an empty point again when its
 * cell LOADS, and a cell stays loaded while it is in the 3 x 3 cells around the player (OpenMW 0.51 scene.cpp
 * Scene::changeCellGrid unloads only the cells that leave the grid and loads, with CellStore::respawn, only the ones
 * that enter it). Here a town and the wild beside it are two maps: walking out of Seyda Neen is a level change, and the
 * points on both sides of the seam join again in the new map. Every empty point a map joined (none_now, with the cell
 * whose Leave unloads it) is carried to the next map (none_before) when the level changes; its first join there keeps
 * the nothing, as the original keeps the cell. A room in between, a save's load, a Leave of its cell and the next
 * level change end it: then it rolls again at its next join, as before. NONE_MAX points a map (a fuller map rolls its
 * others again, the method before). */
#define NONE_MAX	128
typedef struct {uint32_t key; short cx, cy;} none_point_t;
static none_point_t		none_now[NONE_MAX], none_before[NONE_MAX];
static int				nnone_now, nnone_before;
static unsigned long	none_carried_kept, none_carried_full;
static void NoneJoined (uint32_t key, int cx, int cy)
{
	int i;
	for (i=0 ; i<nnone_now ; i++)
		if (none_now[i].key == key)
		{
			none_now[i].cx = (short)cx;
			none_now[i].cy = (short)cy;
			return;
		}
	if (nnone_now == NONE_MAX)
	{
		none_carried_full++;
		return;
	}
	none_now[nnone_now].key = key;
	none_now[nnone_now].cx = (short)cx;
	none_now[nnone_now].cy = (short)cy;
	nnone_now++;
}
static int NoneCarried (uint32_t key)
{
	int i;
	for (i=0 ; i<nnone_before ; i++)
		if (none_before[i].key == key)
		{
			none_before[i] = none_before[--nnone_before];		/* once: a later join of this map rolls it again */
			none_carried_kept++;
			return 1;
		}
	return 0;
}
static void NoneLeave (int cx, int cy)
{
	int i;
	for (i=nnone_now-1 ; i>=0 ; i--)
		if (none_now[i].cx == cx && none_now[i].cy == cy)
			none_now[i] = none_now[--nnone_now];
}
/* A level change: KEEP 1 the points of the map before go with it (a town map and the wild beside it); 0 none
 * (a save's load reads its own list, a room unloads the open world). */
static void NoneMapChange (int keep)
{
	if (keep)
		memcpy (none_before, none_now, sizeof(none_now[0]) * (size_t)nnone_now);
	nnone_before = keep ? nnone_now : 0;
	nnone_now = 0;
}
static unsigned LevelledPoint (change_t *c, unsigned key, unsigned list)
{
	unsigned state, salt = 0;
	int level, got;
	if (c && c->pick > 1)
		return c->pick;				/* a creature, kept (the caller counts it) */
	if (c && c->pick == 1)
	{
		if (!reroll_on)
			return 1;				/* the method before: a nothing for good */
		rerolled++;
		salt = (unsigned)rerolled * 2654435761u ^ (unsigned)(GameHours () * 60.0f) * 40503u;
	}
	state = ChimActors_RollSeed (key ^ salt, roll_seed);
	level = aw_character.valid && aw_character.level > 0 ? aw_character.level : 1;
	got = ChimActors_LevelledPick (table.lists, list, level, &state);
	if (salt && got >= 0)
		rerolled_some++;
	return got < 0 ? 1 : (unsigned)got + 2;
}

static FILE *TableOpen (long *at, int *bytes)
{
	FILE *f = NULL;
	*bytes = COM_FOpenFile (CHIM_ACTOR_FILE, &f);
	if (f)
		*at = ftell (f);
	return f;
}

static int TableLoad (void)
{
	unsigned char head[CHIM_ACTOR_HEADER_BYTES];
	long at;
	int bytes;
	unsigned long nc, nb;
	FILE *f;
	if (table.tried)
		return table.ok;
	table.tried = 1;
	if (!(f = TableOpen (&at, &bytes)))
	{
		Con_Printf ("actors: no actor table (%s)\n", CHIM_ACTOR_FILE);
		return 0;
	}
	nc = nb = 0;
	if (fread (head, 1, sizeof(head), f) == sizeof(head) && ChimActors_Header (head, bytes, &table.head))
	{
		nc = (unsigned long)table.head.cells * CHIM_ACTOR_CELL_BYTES;
		nb = (unsigned long)table.head.bases * CHIM_ACTOR_BASE_BYTES;
		table.cells = AW_TryMalloc (nc + 1);
		table.bases = AW_TryMalloc (nb + 1);
		table.ok = table.cells && table.bases &&
			!fseek (f, at + (long)table.head.cells_at, SEEK_SET) && fread (table.cells, 1, nc, f) == nc &&
			!fseek (f, at + (long)table.head.bases_at, SEEK_SET) && fread (table.bases, 1, nb, f) == nb;
	}
	if (table.ok && table.head.version != CHIM_ACTOR_VERSION)
	{
		/* the levelled creature lists: small (the exterior's 61 lists: about 3 KB), kept whole; version 3: the
		 * instance scales after them (5 references in the game data) */
		unsigned long nl = table.head.bytes - table.head.lists_at, nlist = nl;
		table.lists = AW_TryMalloc (nl + 1);
		if (table.lists && !fseek (f, at + (long)table.head.lists_at, SEEK_SET) && fread (table.lists, 1, nl, f) == nl &&
			table.head.version == CHIM_ACTOR_VERSION_SCALES)
		{
			nlist = ChimActors_ListBytes (table.lists, nl);
			if (nlist && ChimActors_ScalesValid (table.lists + nlist, nl - nlist, table.head.records))
				table.scales = table.lists + nlist;
			else
				nlist = 0;
		}
		if (!table.lists || !nlist || !ChimActors_ListsValid (table.lists, nlist, table.head.bases))
		{
			free (table.lists);
			table.lists = table.scales = NULL;
			Con_Printf ("actors: the actor table's levelled lists cannot be read; levelled references are left out\n");
		}
		else
			table.head.lists = ChimFormat_U32 (table.lists);
	}
	fclose (f);
	if (!table.ok)
	{
		free (table.cells);
		free (table.bases);
		table.cells = table.bases = NULL;
		Con_Printf ("actors: the actor table %s cannot be read\n", CHIM_ACTOR_FILE);
		return 0;
	}
	Con_Printf ("actors: actor table: %lu records in %lu cells, %lu bases, %lu levelled lists\n",
		(unsigned long)table.head.records, (unsigned long)table.head.cells, (unsigned long)table.head.bases,
		(unsigned long)table.head.lists);
	return 1;
}

/* The records of cell CX CY queued for spawning (the frame map is not read). WHICH: JOIN_ALL a joining frame's cell
 * (every kind); JOIN_CREATURES a town map's own cell (its residents and dead come with the town frame's resident
 * stage; only the creatures and the levelled points come from the table, OUTDOOR-CREATURES-MISSING-66); JOIN_LEVELLED
 * the window's home cell (its people and placed creatures come with the region frame map's own entity text, which holds
 * no levelled point: tools/chim/region_actors.py defers every one to the table, HomeJoin below). */
#define JOIN_ALL		0
#define JOIN_CREATURES	1
#define JOIN_LEVELLED	2
static void TableJoinKinds (int cx, int cy, const float *offset, int which);
static void TableJoin (int cx, int cy, const float *offset)
{
	TableJoinKinds (cx, cy, offset, JOIN_ALL);
}

/* OUTDOOR-CREATURES-MISSING-66 (CHIM-EXTERIOR-ACTORS-MISSING-46): the cells inside a town map's core never join the
 * window (AW_CellMap gives no region map there), and the town frame's resident stage places NPCs only, so the original's
 * creatures and levelled creature points of those cells (Seyda Neen: 3 placed and 97 levelled in 16 cells; Balmora:
 * 1 and 15) were never spawned. aw_world.c sets the hook (NULL in tests without the world directory): MAP's origin and
 * core in its local units, 1 for a town map. */
int (*aw_town_frame)(const char *map, float *origin, float *core);
static unsigned long	town_joins;

/* OUTDOOR-CREATURES-MISSING-66, THE TOWN SEAM (v0.0.77, OUTDOOR-CREATURES-REGRESSION-66): a town map shows its core
 * and a band of ground around it (config/<town>.json terrain_margin, 768 units), and a region frame of the window
 * shows its cell and a band of 896 units into each cell beside it (tools/chim/regions.py TERRAIN_MARGIN). The
 * creatures of those bands never joined: a town map joined only the cells of its core (TownJoin), and a town's cells
 * have no frame in the world, so in the window nothing ever joined them (chim_chunks.c SlotJoin joins a cell's actors
 * only when AW_CellMap names its map). On the road out of Seyda Neen the creatures within a cell of the town's edge
 * were missing on both sides of it, while in the original the 3 x 3 cells around the player are all loaded (OpenMW
 * 0.51 apps/openmw/mwworld/scene.cpp Scene::changeCellGrid, Constants::CellGridRadius 1). Counted by the rule below
 * on the v0.0.76 actor table's records (the game's own exterior references; each frame's ground taken as its whole
 * rectangle, which its own grid can hold less of): 31 levelled points of Seyda Neen's cells
 * join on the wild frames' ground and 26 of the cells beside it on the town map's ground; Balmora 14 and 16, Vivec 50
 * and 47 (placed creatures and levelled points); 71 cells in all. Now the seam's points join on the ground that shows
 * them:
 *   SEAM_TOWN    a town map's TownJoin also joins the cells beside its core (one cell, any cell: the wild, another
 *                town's): their creatures and levelled points that stand on the town frame's own ground
 *                (aw_actors_frame_ground);
 *   SEAM_WINDOW  a window slot's join (Join, and the home frame's HomeJoin) also joins each cell beside it that has no
 *                map of its own (a town's cell): the creatures and levelled points of that cell that stand on the
 *                slot's ground (aw_actors_slot_ground) and that the slot OWNS: of the framed cells beside the point's
 *                cell, the one whose core is nearest to the point (ties: the first of the order below), whatever
 *                frames the window holds now. So every point of a town's cell has one window route, never two: one
 *                roll and one actor, whichever slots join, leave and join again.
 * A point stands SEAM_INSET inside the ground it joins on (its body and its first steps). Only creatures and levelled
 * points join this way (a town's residents are its resident stage's); the pending entry of a SEAM_WINDOW point
 * carries the owner's cell, so the owner's Leave drops it. An actor standing in a cell with no map of its own (a seam
 * actor, or a creature that walked into a town's cell) is released when no slot of the window holds its ground
 * (Leave, the tick's release), not at once: the cell itself is never "held". The hooks (aw_debug.c sets them; NULL in
 * a test that does not set them: no seam join, as before): */
int (*aw_actors_cell_map)(int cx, int cy, char *name, int size);	/* aw_world.c AW_CellMap */
int (*aw_actors_slot_ground)(int cx, int cy, const float *origin);	/* aw_debug.c seam_slot_ground */
int (*aw_actors_held_ground)(const float *origin, int cx, int cy);	/* aw_debug.c seam_held_ground */
int (*aw_actors_frame_ground)(const float *origin);			/* aw_debug.c seam_frame_ground */
#define SEAM_TOWN		1
#define SEAM_WINDOW		2
#define SEAM_CELL		2048.0f		/* an exterior cell in local units (8192 x 0.25, tools/chim/actors.py LOCAL) */
#define SEAM_INSET		64.0f
static struct
{
	int			mode;			/* 0: a join of every record of the cell (the rest of this file) */
	int			ox, oy;			/* SEAM_WINDOW: the slot's frame, the owner */
	int			sx, sy;			/* SEAM_WINDOW: the slot's frame from the joining cell (-1, 0 or 1) */
	unsigned	framed;			/* SEAM_WINDOW: bit (dy+1)*3+dx+1: the cell beside the joining cell has a map */
	unsigned long	matched;	/* the records of this join on the seam's ground */
} seam;
static unsigned long	seam_town_cells, seam_town_points, seam_window_cells, seam_window_points, seam_ground_kept;

/* Whether cell CX CY has a region map (its actors join with a slot of its own): AW_CellMap through a small cache (the
 * lookup scans the world's rows and asks for the map's file; the directory does not change while the game runs). 1
 * without the hook. */
#define CELL_MAP_CACHE	32
static struct {short cx, cy; signed char framed;} cell_map_cache[CELL_MAP_CACHE];
static int	cell_map_cached, cell_map_next;
static int CellFramed (int cx, int cy)
{
	char map[MAX_QPATH];
	int i;
	if (!aw_actors_cell_map)
		return 1;
	for (i=0 ; i<cell_map_cached ; i++)
		if (cell_map_cache[i].cx == cx && cell_map_cache[i].cy == cy)
			return cell_map_cache[i].framed;
	i = cell_map_next;
	cell_map_next = (cell_map_next + 1) % CELL_MAP_CACHE;
	if (cell_map_cached < CELL_MAP_CACHE)
		cell_map_cached++;
	cell_map_cache[i].cx = (short)cx;
	cell_map_cache[i].cy = (short)cy;
	map[0] = 0;
	cell_map_cache[i].framed = (signed char)(aw_actors_cell_map (cx, cy, map, sizeof(map)) != 0);
	return cell_map_cache[i].framed;
}

/* The seam's ground under a point P (session or map units) and SEAM_INSET around it. */
static int SeamGround (const float *p)
{
	static const float d[5][2] = {{0, 0}, {-SEAM_INSET, 0}, {SEAM_INSET, 0}, {0, -SEAM_INSET}, {0, SEAM_INSET}};
	float q[3];
	int k;
	for (k=0 ; k<5 ; k++)
	{
		q[0] = p[0] + d[k][0];
		q[1] = p[1] + d[k][1];
		q[2] = p[2];
		if (seam.mode == SEAM_TOWN ? !aw_actors_frame_ground (q) : !aw_actors_slot_ground (seam.ox, seam.oy, q))
			return 0;
	}
	return 1;
}

/* SEAM_WINDOW: whether the joining slot owns a point at LOCAL (the record's place from its cell's centre): of the
 * cells beside the point's cell that have a map (seam.framed), the one whose core is nearest; ties go to the first in
 * the order south-west, south, south-east, west, east, north-west, north, north-east. */
static int SeamOwner (const float *local)
{
	int dx = seam.sx, dy = seam.sy;
	int ex, ey, bx = 2, by = 2;
	float best = 0;
	for (ey=-1 ; ey<=1 ; ey++)
		for (ex=-1 ; ex<=1 ; ex++)
		{
			float gx, gy, d;
			if ((!ex && !ey) || !(seam.framed & (1u << ((ey+1)*3 + ex+1))))
				continue;
			gx = (float)fabs (local[0] - ex*SEAM_CELL) - SEAM_CELL/2;
			gy = (float)fabs (local[1] - ey*SEAM_CELL) - SEAM_CELL/2;
			d = (gx > 0 ? gx*gx : 0) + (gy > 0 ? gy*gy : 0);
			if (bx == 2 || d < best)
			{
				best = d;
				bx = ex;
				by = ey;
			}
		}
	return bx == dx && by == dy;
}

/* The slot of frame OX OY joined (offset OFFSET from the session's origin): the creatures and levelled points of each
 * cell beside it without a map of its own that stand on its ground and that it owns (SeamOwner). */
static void BandJoin (int ox, int oy, const float *offset)
{
	int dx, dy, ex, ey;
	float at[3];
	if (!table_on || !aw_actors_cell_map || !aw_actors_slot_ground)
		return;
	for (dy=-1 ; dy<=1 ; dy++)
		for (dx=-1 ; dx<=1 ; dx++)
		{
			int tx = ox + dx, ty = oy + dy;
			if ((!dx && !dy) || CellFramed (tx, ty))
				continue;		/* the slot's own cell, or a cell that joins with a slot of its own */
			seam.framed = 0;
			for (ey=-1 ; ey<=1 ; ey++)
				for (ex=-1 ; ex<=1 ; ex++)
					if ((ex || ey) && CellFramed (tx + ex, ty + ey))
						seam.framed |= 1u << ((ey+1)*3 + ex+1);
			seam.mode = SEAM_WINDOW;
			seam.ox = ox;
			seam.oy = oy;
			seam.sx = -dx;
			seam.sy = -dy;
			at[0] = offset[0] + dx*SEAM_CELL;
			at[1] = offset[1] + dy*SEAM_CELL;
			at[2] = 0;
			TableJoinKinds (tx, ty, at, JOIN_CREATURES);
			seam.mode = 0;
		}
}

/* Whether an actor standing in cell EX EY (no slot holds it) stands on the seam: the cell has no map of its own and a
 * slot of the window but frame CX CY has its ground there. */
static int SeamHeld (edict_t *e, int ex, int ey, int cx, int cy)
{
	return aw_actors_held_ground && aw_actors_held_ground (e->v.origin, cx, cy) && !CellFramed (ex, ey);
}

/* A town map's TownJoin: the cells beside its core (SEAM_TOWN). CX CY's centre is X Y in the map's units. */
static void TownBand (int cx, int cy, float x, float y, const float *core)
{
	float offset[3];
	if (!aw_actors_frame_ground || x < core[0] - SEAM_CELL || x > core[2] + SEAM_CELL || y < core[1] - SEAM_CELL ||
		y > core[3] + SEAM_CELL)
		return;
	offset[0] = x;
	offset[1] = y;
	offset[2] = 0;
	seam.mode = SEAM_TOWN;
	TableJoinKinds (cx, cy, offset, JOIN_CREATURES);
	seam.mode = 0;
}

static void TownJoin (void)
{
	float origin[3], core[4], offset[3];
	chim_actor_cell_t cell;
	unsigned i;
	if (!table_on || !aw_town_frame || !aw_town_frame (sv.name, origin, core) || !TableLoad ())
		return;
	for (i=0 ; i<table.head.cells ; i++)
	{
		float x, y;
		ChimActors_Cell (table.cells + i*CHIM_ACTOR_CELL_BYTES, &cell);
		/* the cell centre in the town map's units (tools/chim/actors.py cell_centre x LOCAL; AW_CellMap's rule) */
		x = ((float)cell.cx + 0.5f) * 8192.0f * 0.25f - origin[0];
		y = ((float)cell.cy + 0.5f) * 8192.0f * 0.25f - origin[1];
		if (x < core[0] || x > core[2] || y < core[1] || y > core[3])
		{
			TownBand (cell.cx, cell.cy, x, y, core);	/* the town seam: a cell beside the core */
			continue;
		}
		offset[0] = x;
		offset[1] = y;
		offset[2] = 0;
		TableJoinKinds (cell.cx, cell.cy, offset, JOIN_CREATURES);
		town_joins++;
	}
}

/* OUTDOOR-CREATURES-HOME-CELL-67 (OUTDOOR-CREATURES-REGRESSION-66): the window's home frame (the region frame map the
 * session loaded: after a teleport, a load, a door out of a room or a town, a level change) never joins the window
 * (chim_chunks.c SlotJoin joins the actors of every slot but the first one's, whose actors come with the map's own
 * entity text), and a region frame map holds its cell's people and placed creatures but none of its levelled creature
 * points (tools/chim/region_actors.py defers them all: the table rolls them when the cell joins). So the cell the
 * player arrived in had none of its levelled creatures, about nine in ten of the wild's creatures, until its frame
 * left the window and joined again. When such a map starts, its home cell's levelled points join from the table as a
 * joining cell's do (rolled at the player's level, the picks kept in the change list, spawned at the per-tick budget).
 * A town map has no window (its cells: TownJoin). */
static unsigned long	home_joins;
/* REGRESSION OUTDOOR-CREATURES-REGRESSION-66: broke in v0.0.47-dev3 by b0bd00e74; fixed in v0.0.67-dev2 (635f6a10c); guarded by tests/test_aw_actors_native.py::ActorsNativeTests.test_home_cell_joins_its_levelled_points; a change here must keep that test passing */
static void HomeJoin (void)
{
	static const float none[3] = {0, 0, 0};		/* the session's origin is the home cell's centre */
	int hx, hy, held;
	if (!table_on || !HomeCell (&hx, &hy, &held) || !held || !TableLoad ())
		return;
	TableJoinKinds (hx, hy, none, JOIN_LEVELLED);
	home_joins++;
	BandJoin (hx, hy, none);		/* the town seam: a town's cell beside it, on its ground (OUTDOOR-CREATURES-MISSING-66) */
}
/* REGRESSION OUTDOOR-CREATURES-REGRESSION-66 end */

static void TableJoinKinds (int cx, int cy, const float *offset, int which)
{
	chim_actor_cell_t cell;
	chim_actor_record_t r;
	chim_actor_base_t b;
	unsigned char raw[CHIM_ACTOR_RECORD_BYTES];
	unsigned i, k;
	int bytes, queued = 0;
	long at;
	FILE *f;
	if (!TableLoad ())
		return;
	for (i=0 ; i<table.head.cells ; i++)
	{
		ChimActors_Cell (table.cells + i*CHIM_ACTOR_CELL_BYTES, &cell);
		if (cell.cx == cx && cell.cy == cy)
			break;
	}
	if (!seam.mode)
		table.joins++;
	if (i == table.head.cells || cell.first + cell.count > table.head.records || !(f = TableOpen (&at, &bytes)))
		return;
	seam.matched = 0;
	for (k=0 ; k<cell.count ; k++)
	{
		pending_t *q;
		unsigned picked = 0;		/* a levelled pick's record hash (MWSCRIPT-UNPLACED-ATTACH-62) */
		if (fseek (f, at + (long)table.head.records_at + (long)(cell.first + k)*CHIM_ACTOR_RECORD_BYTES, SEEK_SET) ||
			fread (raw, 1, sizeof(raw), f) != sizeof(raw) || !ChimActors_Record (raw, &table.head, &r) ||
			!ChimActors_Base (table.bases + r.base*CHIM_ACTOR_BASE_BYTES, &table.head, &b))
			break;
		if (!seam.mode)
			table.records++;
		if (which == JOIN_CREATURES && b.kind != CHIM_ACTOR_KIND_LEVELLED && b.kind != CHIM_ACTOR_KIND_CREATURE)
			continue;			/* a town's residents and dead: its resident stage placed them */
		if (which == JOIN_LEVELLED && b.kind != CHIM_ACTOR_KIND_LEVELLED)
			continue;			/* the home frame map's own people, creatures and dead came with it */
		if (seam.mode)
		{
			/* the town seam: only a point on the ground this join shows (and, in the window, that its slot owns) */
			float p[3];
			p[0] = r.origin[0] + offset[0];
			p[1] = r.origin[1] + offset[1];
			p[2] = r.origin[2];
			if ((seam.mode == SEAM_WINDOW && !SeamOwner (r.origin)) || !SeamGround (p))
				continue;
			seam.matched++;
			table.records++;
			if (seam.mode == SEAM_TOWN)
				seam_town_points++;
			else
				seam_window_points++;
		}
		if (b.kind == CHIM_ACTOR_KIND_LEVELLED && table.lists)
		{
			/* a levelled reference: its kept creature, or a roll at the player's level (kept in the change list); a
			 * point that rolled nothing rolls again at this load (LevelledPoint, LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71),
			 * unless it was joined in the map just before and still is (NoneCarried: a map change at the town seam) */
			change_t *c = JoinChange ((float)r.key, 0);		/* a save's load: the save's list (JoinList) */
			unsigned pick;
			int at_load = AW_SaveLoadPending ();
			table.levelled++;
			if (!at_load)
				Respawned (c);	/* slice 7: its creature dead long enough: the list rolls again */
			if (c && (c->pick > 1 || (c->pick == 1 && (!reroll_on || at_load || NoneCarried (r.key)))))
			{
				pick = c->pick;	/* a save's load rolls no nothing again (JoinList) */
				table.levelled_kept++;
				if (at_load && pick == 1)
					table.load_nothing_kept++;
			}
			else
			{
				pick = LevelledPoint (c, r.key, b.at);
				if ((c = JoinChange ((float)r.key, 1)) != NULL)
					c->pick = (unsigned short)pick;
			}
			if (pick == 1 || !ChimActors_Base (table.bases + (pick-2)*CHIM_ACTOR_BASE_BYTES, &table.head, &b))
			{
				if (pick == 1)
					NoneJoined (r.key, seam.mode == SEAM_WINDOW ? seam.ox : cx, seam.mode == SEAM_WINDOW ? seam.oy : cy);
				table.levelled_none++;
				continue;
			}
			if (!b.bytes)
			{
				table.levelled_no_model++;		/* the creature it gave has no model in this build */
				table.no_model++;
				continue;
			}
			picked = b.hash;
		}
		if (!b.bytes)
		{
			table.no_model++;			/* no actor model in this build */
			continue;
		}
		if (b.kind != CHIM_ACTOR_KIND_NPC && b.kind != CHIM_ACTOR_KIND_CREATURE)
		{
			table.not_actor++;			/* a dead resident (aw_corpse) or a levelled list */
			continue;
		}
		if (npending == MAX_PENDING)
		{
			table.full++;
			continue;
		}
		q = &pending[npending];
		if (!(q->text = AW_TryMalloc (b.bytes + 3)))
			break;
		if (fseek (f, at + (long)table.head.text_at + (long)b.at, SEEK_SET) ||
			fread (q->text, 1, b.bytes, f) != b.bytes)
		{
			free (q->text);
			break;
		}
		q->text[b.bytes] = '}';
		q->text[b.bytes+1] = 0;
		q->table = 1;
		q->warmed = 0;
		q->rec = r;
		q->scale = table.scales ? ChimActors_Scale (table.scales, cell.first + k) : 1.0f;
		q->visitor = 0;
		q->levelled = picked;
		q->loaded = AW_SaveLoadPending () != 0;
		VectorCopy (r.origin, q->origin);
		q->offset[0] = offset[0];
		q->offset[1] = offset[1];
		q->offset[2] = 0;
		q->origin[0] += offset[0];
		q->origin[1] += offset[1];
		q->cx = (short)(seam.mode == SEAM_WINDOW ? seam.ox : cx);	/* a seam point leaves with its owner slot */
		q->cy = (short)(seam.mode == SEAM_WINDOW ? seam.oy : cy);
		npending++;
		queued++;
		table.spawnable++;
	}
	fclose (f);
	if (!seam.mode)
		Con_Printf ("actors: cell %ld %ld joins from the actor table: %ld actors queued (%ld waiting)\n", (long)cx,
			(long)cy, (long)queued, (long)npending);
	else if (seam.matched && seam.mode == SEAM_TOWN)
	{
		seam_town_cells++;
		Con_Printf ("actors: cell %ld %ld joins on the town map's ground (town seam): %ld points, %ld actors queued "
			"(%ld waiting)\n", (long)cx, (long)cy, (long)seam.matched, (long)queued, (long)npending);
	}
	else if (seam.matched)
	{
		seam_window_cells++;
		Con_Printf ("actors: cell %ld %ld joins on the ground of frame %ld %ld (town seam): %ld points, %ld actors "
			"queued (%ld waiting)\n", (long)cx, (long)cy, (long)seam.ox, (long)seam.oy, (long)seam.matched, (long)queued,
			(long)npending);
	}
}

/* A room's levelled creature (CREATURE-ROOM-LEVELLED-54): the room map's "aw_levelled" entity (aw_ref = the reference
 * number, sounds = the list's index in the actor table's lists: chim.actors.table_list_order, the same order the
 * table is written in), handed over by ED_LoadFromFile (pr_edict.c aw_levelled_entity) while the map loads. Rolled as
 * an outdoor levelled reference is (ChimActors_LevelledPick at the player's level, the pick kept in the change list
 * under the reference, so the room gives the same creature again, or nothing), and the creature spawned there and
 * then (the map is loading: its spawn function may precache). The entity itself is freed by the caller. */
static void LevelledEntity (edict_t *ent)
{
	chim_actor_base_t b;
	pending_t q;
	eval_t *v = GetEdictFieldValue (ent, "aw_ref");
	float ref = v ? v->_float : 0;
	unsigned list = (unsigned)ent->v.sounds, pick;
	change_t *c;
	int at_load = AW_SaveLoadPending ();
	if (!TableLoad () || !table.lists || list >= table.head.lists)
		return;
	table.levelled++;
	c = JoinChange (ref, 0);	/* a save's load: the save's list, nothing rolled again (JoinList) */
	if (!at_load)
		Respawned (c);		/* slice 7: as TableJoin */
	if (c && (c->pick > 1 || (c->pick == 1 && (!reroll_on || at_load))))
	{
		pick = c->pick;
		table.levelled_kept++;
		if (at_load && pick == 1)
			table.load_nothing_kept++;
	}
	else
	{
		/* the room's load: a point that rolled nothing rolls again (LevelledPoint, LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71) */
		pick = LevelledPoint (c, (unsigned)ref, list);
		if ((c = JoinChange (ref, 1)) != NULL)
			c->pick = (unsigned short)pick;
	}
	if (pick == 1 || !ChimActors_Base (table.bases + (pick-2)*CHIM_ACTOR_BASE_BYTES, &table.head, &b))
	{
		table.levelled_none++;
		return;
	}
	if (!b.bytes)
	{
		table.levelled_no_model++;
		return;
	}
	{
		long at;
		int bytes;
		FILE *f = TableOpen (&at, &bytes);
		memset (&q, 0, sizeof(q));
		if (!f)
			return;
		if (!(q.text = AW_TryMalloc (b.bytes + 3)) || fseek (f, at + (long)table.head.text_at + (long)b.at, SEEK_SET) ||
			fread (q.text, 1, b.bytes, f) != b.bytes)
		{
			free (q.text);
			fclose (f);
			return;
		}
		fclose (f);
	}
	q.text[b.bytes] = '}';
	q.text[b.bytes+1] = 0;
	q.table = 1;
	q.scale = 1.0f;
	q.rec.key = (unsigned)ref;
	VectorCopy (ent->v.origin, q.rec.origin);
	q.rec.yaw = ent->v.angles[1];
	q.rec.flags = 0;
	q.levelled = b.hash;		/* its record's script (MWSCRIPT-UNPLACED-ATTACH-62) */
	q.loaded = at_load != 0;	/* spawned at once (the map is loading): brings none back (JoinList) */
	if (SpawnOne (&q, "a room's levelled creature") > 0)		/* SPAWN_FULL: its point stays as it was */
		table.spawnable++;
	free (q.text);
}

/* COMBAT-PLAYGROUND-CREATURE-HUMANOID-61 (aw_arena.c): the model the world draws a creature or NPC record ID with,
 * from its base in the actor table (the first base of that id, by tools/chim/actors.py fnv of the lower-cased id, that
 * names a model); 1 found, 0 none (no table, no such base, no model). The table is the one outdoor spawning keeps
 * (cells and bases resident; loaded here if this session has not yet); one base text is read from the file. */
int AW_ActorsBaseModel (const char *id, char *model, int size)
{
	chim_actor_base_t b;
	unsigned h = 2166136261u, i;
	const char *s;
	char *text;
	long at;
	int bytes, found = 0;
	FILE *f;
	model[0] = 0;
	if (!id || !*id || !TableLoad ())
		return 0;
	for (s = id; *s; s++)
		h = (h ^ (unsigned char)(*s >= 'A' && *s <= 'Z' ? *s + 32 : *s)) * 16777619u;
	for (i = 0; i < table.head.bases && !found; i++)
	{
		if (!ChimActors_Base (table.bases + i*CHIM_ACTOR_BASE_BYTES, &table.head, &b) || b.hash != h || !b.bytes ||
			(b.kind != CHIM_ACTOR_KIND_CREATURE && b.kind != CHIM_ACTOR_KIND_NPC))
			continue;
		if (!(f = TableOpen (&at, &bytes)))
			return 0;
		if ((text = AW_TryMalloc (b.bytes + 1)) != NULL && !fseek (f, at + (long)table.head.text_at + (long)b.at, SEEK_SET) &&
			fread (text, 1, b.bytes, f) == b.bytes)
		{
			text[b.bytes] = 0;
			TextValue (text, "model", model, size);
			found = model[0] != 0;
		}
		free (text);
		fclose (f);
	}
	return found;
}

/* The frames joined this session, newest last (v0.0.62, AW_ActorsFrameMap): a cell's frame map name, 32 at most */
#define JOINED 32
static struct {short cx, cy; char map[MAX_QPATH];} joined[JOINED];
static int njoined;
static void Joined (int cx, int cy, const char *map)
{
	int i;
	for (i=0 ; i<njoined ; i++)
		if (joined[i].cx == cx && joined[i].cy == cy)
			break;
	if (i == njoined)
	{
		if (njoined < JOINED)
			njoined++;
		else
			memmove (joined, joined + 1, sizeof(joined[0]) * (JOINED - 1)), i = JOINED - 1;
	}
	joined[i].cx = (short)cx;
	joined[i].cy = (short)cy;
	Q_strncpy (joined[i].map, (char *)map, sizeof(joined[i].map) - 1);
	joined[i].map[sizeof(joined[i].map) - 1] = 0;
}
int AW_ActorsFrameMap (edict_t *e, char *map, int size)
{
	eval_t *v;
	int cx, cy, held, i;
	if (!e || e->free || size < 2 || !(v = GetEdictFieldValue (e, "aw_ground_baked")) ||
		!ChimChunks_WindowCell (v->vector, &cx, &cy, &held))
		return 0;
	for (i=njoined-1 ; i>=0 ; i--)
		if (joined[i].cx == cx && joined[i].cy == cy)
		{
			Q_strncpy (map, joined[i].map, size - 1);
			map[size - 1] = 0;
			return 1;
		}
	return 0;
}

static void Join (int cx, int cy, const char *map, const float *offset)
{
	char path[MAX_QPATH+16], *text, *data, *start;
	unsigned char head[12];
	FILE *f = NULL;
	int bytes, at, queued = 0, k;
	long length;
	double t0 = Sys_FloatTime (), took;

	if (!sv.active)
		return;
	AW_NpcPartsCell (cx, cy, 1);	/* the cell's residents' recipe table comes with them (aw_npc_parts.c) */
	if (table_on)
	{
		TableJoin (cx, cy, offset);
		BandJoin (cx, cy, offset);		/* the town seam: a town's cell beside it, on its ground */
		return;
	}
	AW_MapPath (map, path, sizeof(path));
	bytes = COM_FOpenFile (path, &f);
	if (!f)
		return;
	Joined (cx, cy, map);
	at = ftell (f);
	if (fread (head, 1, sizeof(head), f) != sizeof(head))
	{
		fclose (f);
		return;
	}
	k = head[4] | (head[5] << 8) | (head[6] << 16) | (head[7] << 24);
	length = (long)(head[8] | (head[9] << 8) | (head[10] << 16) | ((unsigned long)head[11] << 24));
	if (k < 0 || length <= 0 || length > 4*1024*1024 || (long)k + length > bytes || !(text = AW_TryMalloc (length + 1)))
	{
		fclose (f);
		return;
	}
	if (fseek (f, at + k, SEEK_SET) || fread (text, 1, (size_t)length, f) != (size_t)length)
		length = 0;
	fclose (f);
	text[length] = 0;
	/* Each entity block: queued when it is an actor (the text is copied, the
	 * spawn happens later), skipped otherwise. */
	data = text;
	while ((data = COM_Parse (data)) != NULL && com_token[0] == '{' && npending < MAX_PENDING)
	{
		char *end = strchr (data, '}'), *o;
		pending_t *q;
		start = data;
		if (!end)
			break;
		*end = 0;
		if ((strstr (start, "\"aw_npc\"") || strstr (start, "\"aw_creature\"")) &&
			(q = &pending[npending], (q->text = AW_TryMalloc (strlen (start) + 3)) != NULL))
		{
			sprintf (q->text, "%s}", start);
			q->origin[0] = q->origin[1] = q->origin[2] = 0;
			if ((o = strstr (start, "\"origin\"")) != NULL)
			{
				/* Q_atof, never sscanf %f (strtod reaches 68040-unimplemented instructions) */
				char *v = o + 8;
				int axis;
				while (*v == ' ' || *v == '\t' || *v == '"')
					v++;
				for (axis=0 ; axis<3 && *v && *v != '"' ; axis++)
				{
					q->origin[axis] = Q_atof (v);
					while (*v && *v != ' ' && *v != '"')
						v++;
					while (*v == ' ')
						v++;
				}
			}
			q->offset[0] = offset[0];
			q->offset[1] = offset[1];
			q->offset[2] = 0;
			q->origin[0] += offset[0];
			q->origin[1] += offset[1];
			q->cx = (short)cx;
			q->cy = (short)cy;
			q->warmed = 0;
			q->table = 0;
			q->scale = 1.0f;
			q->visitor = 0;
			q->levelled = 0;
			q->loaded = 0;
			npending++;
			queued++;
		}
		data = end + 1;
	}
	free (text);
	took = Sys_FloatTime () - t0;
	st.joins++;
	st.join_time += took;
	Con_Printf ("actors: frame %ld %ld joins: %ld actors queued (%ld waiting), %.1f ms\n", (long)cx, (long)cy,
		(long)queued, (long)npending, took*1000);
}

/* This tick's spawns: up to the budget, nearest to the player's position half
 * a second ahead first. */
static void SpawnQueued (void)
{
	edict_t *p = Player ();
	vec3_t ahead, d;
	int n, best, i, spawned = 0, limit = budget_n;
	float bd, dd;
	double t0, tl;
	if (!p)
		return;
	if (AW_SaveLoadLedger ())
		return;		/* a save's load: its queue waits until its list is the session's (JoinList) */
	if (warm_on && limit > 0 && ClientSoundStep ())
		return;		/* this tick loaded a sound the client was still missing */
	if (!npending)
		return;
	t0 = Sys_FloatTime ();
	VectorMA (p->v.origin, 0.5f, p->v.velocity, ahead);
	for (n=0 ; npending && (limit <= 0 || n < limit) ; n++)
	{
		best = -1;
		bd = 1e30f;
		for (i=0 ; i<npending ; i++)
		{
			VectorSubtract (pending[i].origin, ahead, d);
			d[2] = 0;
			dd = DotProduct (d, d);
			if (dd < bd)
			{
				bd = dd;
				best = i;
			}
		}
		if (warm_on && limit > 0 && WarmStep (&pending[best]))
			break;		/* this tick loaded; the spawn comes on a later one */
		{
			int r = SpawnOne (&pending[best], "a window cell's actor");
			if (r == SPAWN_FULL)
				break;		/* no slot to spare: it waits in the queue for a later tick (its cell's leave drops it) */
			if (r == SPAWN_DISABLED && KeepDisabled (&pending[best]))
				pending[best] = pending[--npending];		/* its text moved to the kept list */
			else
			{
				if (r > 0)
					spawned += r;
				PendingDrop (best);
			}
		}
	}
	/* a tick that only loaded (warm) added nothing to the precache lists: no client list pass */
	tl = Sys_FloatTime ();
	if (spawned || !(warm_on && limit > 0))
		ClientLists (!(warm_on && budget_n > 0));
	tl = Sys_FloatTime () - tl;
	t0 = Sys_FloatTime () - t0;
	st.spawn_ticks++;
	st.spawn_time += t0;
	if (t0 > st.spawn_worst)
		st.spawn_worst = t0;
	if (aw_actors_trace)
	{
		if (warm_note[0])
			Con_Printf ("%s", warm_note);
		Con_Printf ("actors: tick spawned %ld in %.1f ms (client lists %.1f ms; %ld waiting, edicts %ld)\n",
			(long)spawned, t0*1000, tl*1000, (long)npending, (long)sv.num_edicts);
	}
	warm_note[0] = 0;
}

static void Leave (int cx, int cy)
{
	int i, ex, ey, held, released = 0, kept = 0, dropped = 0;
	unsigned long r0 = st.released;
	double t0 = Sys_FloatTime ();
	edict_t *e;
	if (!sv.active)
		return;
	AW_NpcPartsCell (cx, cy, 0);	/* the cell's recipe table goes with the cell (a resident kept alive keeps its parts) */
	NoneLeave (cx, cy);				/* its empty points unload: their next join rolls them again */
	for (i=npending-1 ; i>=0 ; i--)
		if (pending[i].cx == cx && pending[i].cy == cy)
		{
			PendingDrop (i);
			dropped++;
		}
	for (i=nwaitq-1 ; i>=0 ; i--)
		if (waitq[i].cx == cx && waitq[i].cy == cy)
			KeptDrop (i);		/* its next join reads it again (and keeps it again while disabled) */
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		int own, hx, hy, hheld, band;
		e = EDICT_NUM(i);
		if (!IsActor (e) || !ChimChunks_WindowCell (e->v.origin, &ex, &ey, &held))
			continue;
		own = HomeOwned (e) && HomeCell (&hx, &hy, &hheld);
		/* the town seam: it stands in a cell without a map of its own (a town's), on the leaving frame's ground */
		band = !held && (ex != cx || ey != cy) && aw_actors_slot_ground && aw_actors_slot_ground (cx, cy, e->v.origin) &&
			!CellFramed (ex, ey);
		if ((ex != cx || ey != cy) && !(own && hx == cx && hy == cy) && !band)
			continue;
		/* still on ground the window keeps (the leaving frame counts as held until it is gone): its own cell's frame,
		 * or the home frame for the home map's own actors, or, on the seam, another frame's ground */
		if ((held && (ex != cx || ey != cy)) || (own && hheld && (hx != cx || hy != cy)))
			continue;
		if (band && SeamHeld (e, ex, ey, cx, cy))
		{
			seam_ground_kept++;
			continue;
		}
		if (Keep (e))
		{
			kept++;
			continue;
		}
		Release (e);
	}
	released = (int)(st.released - r0);
	st.kept += kept;
	st.leaves++;
	st.leave_time += Sys_FloatTime () - t0;
	Con_Printf ("actors: frame %ld %ld leaves: %ld released to the change list (%ld entries), %ld kept alive, "
		"%ld never spawned dropped, %.1f ms\n", (long)cx, (long)cy, (long)released, (long)nchanges, (long)kept,
		(long)dropped, (Sys_FloatTime () - t0)*1000);
}

/* A room (no CHIM window, so no window tick): on a new map or after a load, the room's actors take their change
 * entries (SAVEGAME-COMPLETE-57: an actor moved in a room is where it was left after a save and a reload, and after
 * leaving and coming back); when the room is left, its actors' state goes into the change list (Capture). */
static char tick_map[64];		/* the map of the last window tick (Tick) */
static char room_map[64];		/* the map of the last room tick (AW_ActorsRoomTick) */

/* ACTOR-TABLE-SAME-MAP-RELOAD-67: every server spawn starts a new map for the actors, the same map's name included
 * (sv_main.c SV_SpawnServer calls this). The ticks told a new map by its name alone, so a reload of the map the player
 * stood in (a save made there loaded, dbg aw hors 0, "map" of the same name) joined none of its cells from the actor
 * table: the town join and the home join never ran again and the creatures stayed missing until the next map change
 * (Seyda Neen: 16 cells and 53 creatures at the first spawn, 0 after the reload). Declared by its callers (sv_main.c,
 * the native test), not in aw_actors.h: the CHIM world stage keys that header, so a change there re-keys the world. */
void AW_ActorsServerReset (void);
void AW_ActorsServerReset (void)
{
	tick_map[0] = 0;
	room_map[0] = 0;
	apply_of_load = 0;		/* a load's apply is its own spawn's (SaveImport sets it after this) */
}

void AW_ActorsRoomTick (void)
{
	static long room;
	int i;
	if (!sv.active)
		return;
	if (strncmp (room_map, sv.name, sizeof(room_map) - 1))
	{
		Q_strncpy (room_map, sv.name, sizeof(room_map) - 1);
		room = RoomNumber ();
		if (room)
			AW_NpcPartsRoom (sv.name);	/* the room's residents' recipe table (aw_npc_parts.c); goes with the map */
		if (room)
			NoneMapChange (0);		/* a room unloads the open world: its empty points roll again on the way out */
		/* ACTORS-TOWN-ROOM-RETURN-59: the window's map memory goes, so the town entered again from this room applies
		 * the change list to its own residents (a killed one stays dead) */
		if (room)
			tick_map[0] = 0;
		if (room && (nchanges || aw_actor_dead_record))
			apply_pending = 1;
	}
	if (!room)
		return;
	/* CORPSE-LOOT-60: not in the map's settle frames: the player's scene set-up (aw_combat.c AW_CombatSceneSpawn) comes
	 * after them and empties the combat slots, so a body laid down there stood up again with nothing to search; until
	 * then nothing is captured either (the map's own placement would overwrite where a body lies) */
	if (apply_pending && ApplyWaits ())
		return;
	if (apply_pending)
	{
		/* the actors a PositionCell brought into this room come first (v0.0.62), so the rows place them too */
		if (aw_actors_visitors)
			aw_actors_visitors (room);
		ApplyLoaded ();
	}
	/* keep the room's actors captured as they stand: the room's map goes away without a leave of its own.
	 * ROOM-CREATURES-NO-AGGRO-62: one in a fight every tick, as outdoors (Tick), so a fight the player walks out of
	 * through a load door is on its row when the room goes: the actor stays behind (only followers and escorts go
	 * through, AW_AmbientFollowersOf, never one fighting the player) and takes the fight up again when the player comes back
	 * (ApplyLoaded: AW_CombatTestEngage with its health), as in the original and OpenMW 0.51 */
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		edict_t *e = EDICT_NUM(i);
		change_t *c;
		if (!IsActor (e) || !RefOf (e) || (((int)sv.time * 2 + i) % 64 && AW_CombatSlotState (e, NULL) == 0))
			continue;			/* a few actors a frame, each about every half minute of frames; fighters always */
		if ((c = Change (RefOf (e), 1)) != NULL)
			Capture (e, c);
	}
}

/* Every window tick: the queued spawns; every tenth, kept actors whose cell
 * left the window are released once no rule keeps them. */
static void Tick (void)
{
	static int n;
	int i, ex, ey, held;
	edict_t *e;
	if (!sv.active)
		return;
	{
		/* a new map (a level change into a town frame, or a load): the actors its own entities spawned take
		 * their change list state (a killed resident stays dead, as a joining frame's do: SpawnOne); a room in
		 * between (no window tick there) clears it, so the same town map entered again is a new map too */
		if (strncmp (tick_map, sv.name, sizeof(tick_map) - 1))
		{
			Q_strncpy (tick_map, sv.name, sizeof(tick_map) - 1);
			while (nwaitq)
				KeptDrop (nwaitq - 1);	/* another map: its cells join again */
			/* ACTOR-QUEUE-OTHER-MAP-67: the queue of the map before goes too. Its places are that map's (the
			 * v0.0.66 delivery smoke: 16 of Seyda Neen's 53 queued creatures still waiting when Balmora started,
			 * to be spawned there at Seyda Neen's coordinates); the cells of this map join on their own, after this
			 * (WindowUpdate runs the actors' tick before the window's joins) */
			if (npending)
			{
				Con_Printf ("actors: %ld queued actors of the map before dropped (their cells join again)\n",
					(long)npending);
				while (npending)
					PendingDrop (npending - 1);
			}
			MarkHome ();
			NoneMapChange (!AW_SaveLoadPending ());	/* the town seam: the empty points of the map before */
			TownJoin ();		/* a town map's own cells: their creatures from the table (OUTDOOR-CREATURES-MISSING-66) */
			HomeJoin ();		/* a region frame map's own cell: its levelled points (OUTDOOR-CREATURES-HOME-CELL-67) */
			{
				/* the home frame's own residents came with the map (no join): its cell's recipe table now */
				int hx, hy, hheld;
				if (HomeCell (&hx, &hy, &hheld))
					AW_NpcPartsCell (hx, hy, 1);
			}
			if (nchanges || aw_actor_dead_record)
				apply_pending = 1;
		}
	}
	/* ACTOR-DEAD-RESPAWN-INTERIOR-65: not before the player has spawned. The first window tick of a map runs inside the
	 * player's scene set-up (aw_scene.c AW_SceneSpawn primes the ring), before that set-up empties the combat slots
	 * (AW_CombatSceneSpawn): a body laid down there lost its slot at once and stood up alive, so every actor killed
	 * outdoors was back after a room or a load. The room's tick waits the same way (CORPSE-LOOT-60). */
	if (apply_pending && ApplyWaits ())
		;
	else if (apply_pending)
		ApplyLoaded ();
	/* CELL-CHANGES-59 slice 6: an actor killed or in a fight (hurt) is recorded on the list as it stands, every tick
	 * (only the few with a combat slot), so a level change that frees the town frame's own residents without a release
	 * keeps it (a room does the same for all its actors, AW_ActorsRoomTick) */
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (IsActor (e) && AW_CombatSlotState (e, NULL) != 0)
		{
			change_t *c = Change (RefOf (e), 1);
			if (c)
				Capture (e, c);
		}
	}
	SpawnQueued ();
	if (++n % 10)
		return;
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (!IsActor (e) || !ChimChunks_WindowCell (e->v.origin, &ex, &ey, &held) || held || Keep (e))
			continue;
		if (HomeOwned (e))
		{
			int hx, hy, hheld;
			if (HomeCell (&hx, &hy, &hheld) && hheld)
				continue;		/* the home map's own actor: the home frame holds its ground */
		}
		if (SeamHeld (e, ex, ey, ex, ey))
			continue;			/* the town seam: in a town's cell, on ground a frame of the window holds */
		Con_Printf ("actors: %s left the window (cell %ld %ld): released to the change list\n",
			e->v.netname ? pr_strings + e->v.netname : "actor", (long)ex, (long)ey);
		Release (e);
		st.frees_by_tick++;
	}
}

static edict_t *tried[MAX_EDICTS];
static int ntried;

/* OUTDOOR-CREATURES-MISSING-66 (v0.0.71; the smoke stack's wild stops read this line): the creatures within RANGE units
 * of the player (horizontal; default 2048, one cell), alive, and of those how many the client got in the last frame
 * message and holds in its draw list. One process (the loopback connection): a server edict's number is the client's
 * entity number, and the client drops an entity the last message left out (cl_main.c CL_RelinkEntities: msgtime
 * against cl.mtime[0]), so "sent" is what reached the client in that message. Also the dead bodies there, the alive
 * ones farther away, and the nearest alive one (its distance, its height against the player's feet, its name).
 * Read only: nothing is spawned, moved or sent. The client side is asked through aw_actors_client_shown (aw_sweep.c
 * sets it: the client's tables are not linked into the native tests of this file): 0 the entity was not in the last
 * frame message, 1 it was, 2 it is in the draw list too; NULL: not known, said so. */
int (*aw_actors_client_shown)(int num);
static void CreaturesNear (float range)
{
	edict_t *p = Player (), *e, *best = NULL;
	int i, shown, alive = 0, sent = 0, drawn = 0, dead = 0, farther = 0;
	float bd = 1e30f, dd;
	vec3_t d;
	if (!sv.active || !p)
	{
		Con_Printf ("Creatures near: no map is running\n");
		return;
	}
	if (!aw_actors_client_shown)
	{
		Con_Printf ("Creatures near: the client's side is not known in this build\n");
		return;
	}
	if (!(range > 0))
		range = 2048.0f;
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (!IsCreature (e))
			continue;
		VectorSubtract (e->v.origin, p->v.origin, d);
		d[2] = 0;
		dd = DotProduct (d, d);
		if (AW_ActorIsDead (e))
		{
			dead += dd <= range * range;
			continue;
		}
		if (dd > range * range)
		{
			farther++;
			continue;
		}
		alive++;
		if (dd < bd)
		{
			bd = dd;
			best = e;
		}
		shown = aw_actors_client_shown (i);
		sent += shown >= 1;
		drawn += shown >= 2;
	}
	Con_Printf ("Creatures near: %d alive within %.0f units of the player (%d sent to the client in the last frame, %d in "
		"its draw list); %d dead there, %d alive farther away", alive, range, sent, drawn, dead, farther);
	if (best)
		Con_Printf ("; the nearest %s at %.0f units, %.0f units above the player's feet", best->v.netname ?
			pr_strings + best->v.netname : "?", sqrt (bd), best->v.origin[2] - (p->v.origin[2] + p->v.mins[2]));
	Con_Printf ("\n");
}

static edict_t *Nearest (void)
{
	edict_t *p = Player (), *e, *best = NULL;
	float bd = 1e30f, d;
	vec3_t v;
	int i, k;
	if (!p)
		return NULL;
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (!IsActor (e) || AW_ActorIsDead (e))
			continue;
		for (k=0 ; k<ntried && tried[k]!=e ; k++)
			;
		if (k < ntried)
			continue;
		VectorSubtract (e->v.origin, p->v.origin, v);
		d = DotProduct (v, v);
		if (d < bd)
		{
			bd = d;
			best = e;
		}
	}
	return best;
}

/* "chim actors hash LABEL": the world-state hash of the streamed-world acceptance
 * test (the same route run with both crossing methods must give the same hashes): the actors in the player's cell and every
 * actor in a fight or following (the companion), each as reference id, position in island
 * coordinates on a 32-unit grid, combat state and health; then the dead references. Independent
 * of the method: positions are converted from the session's origin cell (a town map's own origin) to island coordinates.
 * One line per actor ("hash LABEL actor ...") so a difference names the actor and the field, then
 * "hash LABEL = FNV32". */
static unsigned Fnv (unsigned h, const char *s)
{
	for ( ; *s ; s++)
		h = (h ^ (unsigned char)*s) * 16777619u;
	return h;
}

static int CmpFloat (const void *a, const void *b)
{
	float x = *(const float *)a, y = *(const float *)b;
	return x < y ? -1 : x > y;
}

static void Hash (const char *label)
{
	/* ENGINE-STATIC-BUFFER-AUDIT-75: the actor lines and their sort keys are taken with the dead list when the command
	 * runs and freed when it ends. They were static tables, 76,800 + 2,400 bytes of .bss for the whole game (the m68k
	 * build's objects, nm), for a debug command run a few times in a test session. Without the memory the command says
	 * so and prints no hash line, so a comparison of two runs never takes it for a match. */
	char (*lines)[128];
	float *refs, *dead;
	int i, j, n = 0, nd = 0, pcx, pcy, ecx, ecy, state, comp;
	unsigned h = 2166136261u;
	edict_t *e, *p = Player ();
	float health, gx, gy, gz, d[3];
	char buf[128];
	if (!p || !IslandOffset (d))		/* the window's origin cell, or a town map's own origin */
	{
		Con_Printf ("hash %s: no player or no CHIM region frame\n", label);
		return;
	}
	/* one block: the lines, then their keys, then the dead list (every part a multiple of 4 bytes from the start) */
	if (!(lines = (char (*)[128])AW_TryMalloc (sizeof(*lines) * MAX_EDICTS +
			sizeof(float) * (unsigned long)(MAX_EDICTS + nchanges + MAX_EDICTS))))
	{
		Con_Printf ("hash %s: no memory\n", label);
		return;
	}
	refs = (float *)(lines + MAX_EDICTS);
	dead = refs + MAX_EDICTS;
	pcx = (int)floor ((p->v.origin[0] + d[0]) / 2048.0f);
	pcy = (int)floor ((p->v.origin[1] + d[1]) / 2048.0f);
	for (i=1 ; i<sv.num_edicts && n<MAX_EDICTS ; i++)
	{
		e = EDICT_NUM(i);
		comp = !e->free && AW_CompanionEdict (e);
		if (!comp && !IsActor (e))
			continue;
		state = AW_CombatSlotState (e, &health);
		if (state != 2 || !comp)
		{
			if (state == 2)
			{
				dead[nd++] = RefOf (e);
				continue;
			}
		}
		gx = e->v.origin[0] + d[0];
		gy = e->v.origin[1] + d[1];
		gz = e->v.origin[2] + d[2];
		ecx = (int)floor (gx / 2048.0f);
		ecy = (int)floor (gy / 2048.0f);
		if (!comp && state != 1 && (ecx != pcx || ecy != pcy))
			continue;
		snprintf (lines[n], sizeof(lines[n]), "%s ref %.0f at %ld %ld %ld state %d health %ld",
			comp ? "companion" : "actor", comp ? 0 : RefOf (e), (long)floor (gx / 32 + .5f), (long)floor (gy / 32 + .5f),
			(long)floor (gz / 32 + .5f), state, state ? (long)(health + .5f) : -1L);
		refs[n] = comp ? -1 : RefOf (e);
		n++;
	}
	for (i=0 ; i<nchanges ; i++)
		if (changes[i].dead)
			dead[nd++] = (float)changes[i].key;
	/* the levelled picks (only with the actor table's lists): one line each, by reference (the rows are sorted by
	 * reference, so the hash does not depend on the order the entries were made in) */
	for (i=0 ; i<nchanges ; i++)
		if (changes[i].pick)
		{
			snprintf (buf, sizeof(buf), "pick %lu %ld", (unsigned long)changes[i].key, (long)changes[i].pick - 2);
			Con_Printf ("hash %s %s\n", label, buf);
			h = Fnv (h, buf);
		}
	/* sort the lines by reference id (insertion sort: few) */
	for (i=1 ; i<n ; i++)
		for (j=i ; j>0 && refs[j-1] > refs[j] ; j--)
		{
			float t = refs[j]; refs[j] = refs[j-1]; refs[j-1] = t;
			memcpy (buf, lines[j], sizeof(buf)); memcpy (lines[j], lines[j-1], sizeof(buf)); memcpy (lines[j-1], buf, sizeof(buf));
		}
	qsort (dead, nd, sizeof(float), CmpFloat);
	for (i=0 ; i<n ; i++)
	{
		Con_Printf ("hash %s %s\n", label, lines[i]);
		h = Fnv (h, lines[i]);
	}
	for (i=0 ; i<nd ; i++)
		if (!i || dead[i] != dead[i-1])
		{
			snprintf (buf, sizeof(buf), "dead %.0f", dead[i]);
			Con_Printf ("hash %s %s\n", label, buf);
			h = Fnv (h, buf);
		}
	Con_Printf ("hash %s = %08lx (%ld actors, player cell %ld %ld)\n", label, (unsigned long)h, (long)n, (long)pcx, (long)pcy);
	free (lines);
}

static void Command (void)
{
	char *a = Cmd_Argv (2);
	if (!strcmp (a, "ambient"))
	{
		if (aw_ambient_cmd)
			aw_ambient_cmd ();		/* the Wander packages (aw_ambient.c sets it) */
		else
			Con_Printf ("chim actors ambient: not in this engine\n");
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "hash"))
	{
		Hash (Cmd_Argv (3));
		return;
	}
	int i, n = 0, cx, cy, held;
	edict_t *e;
	float h;
	/* The settings first: they hold without a running map. default-game.cfg runs before any map starts, so a
	 * settings line behind the running-map check below was dropped without a word: "chim actors table 1" never
	 * took, every joining frame read its frame map, and the 5,082 levelled creature references of the exterior were
	 * never rolled (CHIM-EXTERIOR-ACTORS-MISSING-46, found 2026-10-27 in the v0.0.53 final: "actors: frame 1 -7
	 * joins", never "joins from the actor table"). */
	if (Cmd_Argc () == 4 && !strcmp (a, "budget"))
	{
		budget_n = atoi (Cmd_Argv (3));
		Con_Printf ("chim actors: %d spawns per tick (0: all at once)\n", budget_n);
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "warm"))
	{
		warm_on = atoi (Cmd_Argv (3)) != 0;
		Con_Printf ("chim actors: warm %d (first-time model and voice loads on ticks of their own)\n", warm_on);
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "corpses"))
	{
		corpses_on = atoi (Cmd_Argv (3)) != 0;
		Con_Printf ("chim actors: corpses %d (%s)\n", corpses_on, corpses_on ?
			"a joining cell's dead lie there until their clear delay" : "a joining cell's dead are not spawned, the older method");
		return;
	}
	if (Cmd_Argc () >= 3 && !strcmp (a, "table"))
	{
		if (Cmd_Argc () == 4)
			table_on = atoi (Cmd_Argv (3)) != 0;
		Con_Printf ("chim actors table %d (%s): joins %lu, records %lu, queued %lu, without a model %lu, "
			"not an actor %lu, queue full %lu; levelled %lu (kept picks %lu, nothing %lu, no model %lu; player level %ld, "
			"seed %lu); town cells joined %lu, home cells joined %lu; empty points rolled again %lu (%lu gave a creature; "
			"reroll %d); kept empty at a save's load %lu; town seam: %lu points in %lu cells on a town map's ground, "
			"%lu points in %lu cells on a window frame's ground, %lu actors kept on another frame's ground, %lu empty "
			"points kept across a level change (%lu over the list)\n", table_on, table_on ?
			"actors join from the actor table" : "actors join from the frame maps", table.joins, table.records,
			table.spawnable, table.no_model, table.not_actor, table.full, table.levelled, table.levelled_kept,
			table.levelled_none, table.levelled_no_model,
			(long)(aw_character.valid && aw_character.level > 0 ? aw_character.level : 1), (unsigned long)roll_seed,
			town_joins, home_joins, rerolled, rerolled_some, reroll_on, table.load_nothing_kept, seam_town_points,
			seam_town_cells, seam_window_points, seam_window_cells, seam_ground_kept, none_carried_kept,
			none_carried_full);
		return;
	}
	/* LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71: "chim actors reroll 0|1" (LevelledPoint) */
	if (Cmd_Argc () == 4 && !strcmp (a, "reroll"))
	{
		reroll_on = atoi (Cmd_Argv (3)) != 0;
		Con_Printf ("chim actors: reroll %d (%s)\n", reroll_on, reroll_on ?
			"a levelled point that rolled nothing rolls again when its cell loads again, as the original" :
			"a levelled point that rolled nothing stays empty for good, the method before v0.0.71");
		return;
	}
	/* CHIM-CROSSING-SLUGGISH-43: "chim actors roomlookup [0|1]" (RoomNumber; bare: the counts) */
	if (Cmd_Argc () >= 3 && !strcmp (a, "roomlookup"))
	{
		if (Cmd_Argc () == 4)
			roomlookup_block = atoi (Cmd_Argv (3)) != 0;
		Con_Printf ("chim actors: roomlookup %d (%s); %lu lookups, %.1f ms\n", roomlookup_block, roomlookup_block ?
			"the room number read from the worldspawn block only" :
			"the whole map text searched for the room number, the method before v0.0.72", roomlookup_calls,
			roomlookup_time*1000);
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "seed"))
	{
		roll_seed = (unsigned)strtoul (Cmd_Argv (3), NULL, 10);
		Con_Printf ("chim actors: levelled lists seed %lu (picks already kept stay)\n", (unsigned long)roll_seed);
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "trace"))
	{
		aw_actors_trace = atoi (Cmd_Argv (3));
		return;
	}
	/* OUTDOOR-CREATURES-MISSING-66 (v0.0.71): "chim actors creatures near [RANGE]" (dbg creatures near): the creatures as
	 * the player meets them, where the count below is the whole map's (every creature edict anywhere, bodies too) */
	if (Cmd_Argc () >= 4 && !strcmp (a, "creatures") && !Q_strcasecmp (Cmd_Argv (3), "near"))
	{
		CreaturesNear (Cmd_Argc () > 4 ? (float)Q_atof (Cmd_Argv (4)) : 2048.0f);
		return;
	}
	if (Cmd_Argc () >= 3 && !strcmp (a, "creatures"))
	{
		int released = 0, alive = 0;
		if (Cmd_Argc () == 4)
		{
			char *w = Cmd_Argv (3);
			int on = !Q_strcasecmp (w, "on") || !Q_strcasecmp (w, "true") || !strcmp (w, "1") ? 1 :
				!Q_strcasecmp (w, "off") || !Q_strcasecmp (w, "false") || !strcmp (w, "0") ? 0 : -1;
			if (on < 0)
			{
				Con_Printf ("Usage: dbg creatures [on/off, true/false or 1/0]\n");
				return;
			}
			creatures_on = on;
		}
		else
			creatures_on = !creatures_on;	/* DBG-SUPERSPEED-62: bare turns it the other way */
		if (!creatures_on)
			AW_DebugUse (AW_DEBUG_USE_WORLD);	/* SAVE-ANCESTRY-75: the debug-use mark: the creatures released */
		for (i=1 ; sv.active && i<sv.num_edicts ; i++)
		{
			e = EDICT_NUM(i);
			if (!IsCreature (e))
				continue;
			if (!creatures_on && !AW_CompanionEdict (e))
			{
				Release (e);
				released++;
			}
			else
				alive++;
		}
		Con_Printf ("Creatures %s: %d alive, %d released now, %lu spawns skipped while off (outdoor creatures; not saved)\n",
			creatures_on ? "on" : "off", alive, released, creatures_skipped);
		return;
	}
	if (!sv.active)
		return;
	/* CELL-CHANGES-59 slice 7 checks: "chim actors near" lists the nearest actors with their references and whether they
	 * respawn (the record flag or a levelled list, the build's reference identity table); "chim actors kill REF" kills
	 * the actor of that reference */
	if (Cmd_Argc () == 3 && !strcmp (a, "near"))
	{
		edict_t *p = Player ();
		int shown = 0;
		ntried = 0;
		while (p && shown < 12 && (e = Nearest ()) != NULL && ntried < MAX_EDICTS)
		{
			aw_ledger_respawn_t rule;
			uint32_t fl = RefFlags ((uint32_t)RefOf (e), &rule);
			vec3_t v;
			tried[ntried++] = e;
			VectorSubtract (e->v.origin, p->v.origin, v);
			Con_Printf ("  actor %.0f %s at %.0f: %s\n", RefOf (e), e->v.netname ? pr_strings + e->v.netname : "?", Length (v),
				fl & AW_REFS_LEVELLED ? "a levelled creature: respawns" : fl & AW_REFS_RESPAWN ? "flagged Respawn: respawns" :
				fl & AW_REFS_PERSISTENT ? "does not respawn; persistent: its body stays" :
				"does not respawn; its body clears after fCorpseClearDelay");
			shown++;
		}
		return;
	}
	if (Cmd_Argc () == 3 && !strcmp (a, "killpick"))
	{
		AW_CompanionKillMode ();	/* dbg kill: the red crosshair pick (aw_companion.c) */
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "killpick") && !strcmp (Cmd_Argv (3), "crime"))
	{
		AW_CompanionKillCrime ();	/* dbg kill crime (CRIME-59): the pick's kill is the player's */
		return;
	}
	/* DBG-SPAWN-MENU-67: dbg spawn [ID [model]] (the list box, or that record; aw_dbgspawn.c), dbg despawn (the red
	 * crosshair pick, aw_companion.c) and dbg despawn all (every spawned one here, aw_mwhost.c); no command of their own */
	if (Cmd_Argc () >= 3 && Cmd_Argc () <= 5 && !strcmp (a, "spawn"))
	{
		AW_SpawnCommand (Cmd_Argc () > 3 ? Cmd_Argv (3) : NULL, Cmd_Argc () > 4 ? Cmd_Argv (4) : NULL);
		return;
	}
	if (Cmd_Argc () == 3 && !strcmp (a, "despawnpick"))
	{
		AW_CompanionDespawnMode ();
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "despawn") && !strcmp (Cmd_Argv (3), "all"))
	{
		AW_DebugUse (AW_DEBUG_USE_WORLD);	/* SAVE-ANCESTRY-75: the debug-use mark */
		AW_MwscriptDespawnAll ();
		return;
	}
	if (Cmd_Argc () == 4 && !strcmp (a, "kill"))
	{
		float want = (float)Q_atof (Cmd_Argv (3));
		int k;
		for (k=1 ; k<sv.num_edicts ; k++)
		{
			e = EDICT_NUM(k);
			if (IsActor (e) && RefOf (e) == want && AW_CombatSlotState (e, NULL) != 2 && AW_CombatTestEngage (e, 1))
			{
				AW_DebugUse (AW_DEBUG_USE_WORLD);	/* SAVE-ANCESTRY-75: the debug-use mark */
				Con_Printf ("chim actors kill: %s (ref %.0f) at %.1f game hours\n", e->v.netname ? pr_strings + e->v.netname : "?",
					RefOf (e), GameHours ());
				return;
			}
		}
		Con_Printf ("chim actors kill: no living actor of reference %s here\n", Cmd_Argv (3));
		return;
	}
	if ((Cmd_Argc () == 3 && (!strcmp (a, "fight") || !strcmp (a, "kill"))) || (Cmd_Argc () == 4 && !strcmp (a, "hurt")))
	{
		/* the nearest resident that has a combat sheet; hurt N: a fight with its health set to N (CELL-CHANGES-59
		 * slice 6 checks: a hurt actor keeps its health across a map change and a load) */
		ntried = 0;
		while ((e = Nearest ()) != NULL && !AW_CombatTestEngage (e, a[0] == 'k') && ntried < MAX_EDICTS)
			tried[ntried++] = e;
		if (!e)
		{
			Con_Printf ("chim actors %s: no resident with a combat sheet near\n", a);
			return;
		}
		if (a[0] == 'h')
			AW_CombatSetHealth (e, (float)Q_atof (Cmd_Argv (3)));
		/* SAVE-ANCESTRY-75: the debug-use mark: a fight, a kill or a health set by command */
		AW_DebugUse (AW_DEBUG_USE_WORLD);
		Con_Printf ("chim actors %s: %s (ref %.0f, edict %ld)\n", a, e->v.netname ? pr_strings + e->v.netname : "?",
			RefOf (e), (long)NUM_FOR_EDICT(e));
		return;
	}
	if ((Cmd_Argc () == 3 || Cmd_Argc () == 4) && !strcmp (a, "summon"))
	{
		/* TEST: a copy of the nearest resident standing exactly where the player stands (the player's feet: ground
		 * the player's own hull rests on, so the copy's support test and path search find it), with its own
		 * reference id; then "chim actors fight" makes it the pursuer. Same command, same place in both methods.
		 * "chim actors summon REF" copies the living resident of that reference instead of the nearest one
		 * (JOURNEY-STEP7-FIGHTER-NEAREST-66: a fixed, armed fighter for the journey's step 7). */
		static int summoned;
		edict_t *src = NULL, *p = Player (), *copy;
		eval_t *v;
		if (Cmd_Argc () == 4)
		{
			float want = (float)Q_atof (Cmd_Argv (3));
			int k;
			for (k=1 ; k<sv.num_edicts ; k++)
			{
				e = EDICT_NUM(k);
				if (IsActor (e) && RefOf (e) == want && !AW_ActorIsDead (e))
				{
					src = e;
					break;
				}
			}
			if (!src)
			{
				Con_Printf ("chim actors summon: no living actor of reference %s here\n", Cmd_Argv (3));
				return;
			}
		}
		else
			src = Nearest ();
		if (!src || !p)
		{
			Con_Printf ("chim actors summon: no resident to copy\n");
			return;
		}
		if (!ActorRoom ())
		{
			full_refused++;
			Con_Printf ("chim actors summon: no entity slot to spare in %s (%ld of %ld used, %d kept free); refused\n",
				sv.name, (long)sv.num_edicts, (long)MAX_EDICTS, ACTORS_EDICTS_KEPT);
			return;
		}
		copy = ED_Alloc ();
		memcpy (&copy->v, &src->v, progs->entityfields * 4);
		copy->v.origin[0] = p->v.origin[0];
		copy->v.origin[1] = p->v.origin[1];
		copy->v.origin[2] = p->v.origin[2] + p->v.mins[2];
		VectorCopy (p->v.angles, copy->v.angles);
		copy->v.flags = (float)((int)copy->v.flags | FL_ONGROUND);
		if ((v = GetEdictFieldValue (copy, "aw_ref")) != NULL)
			v->_float = (float)(900500 + summoned++);
		if ((v = GetEdictFieldValue (copy, "aw_ground_valid")) != NULL)
			v->_float = 0;
		AW_AnimPrep (copy);
		AW_ItemsPrep (copy);
		SV_LinkEdict (copy, false);
		Con_Printf ("chim actors summon: a copy of %s (ref %.0f) at %.0f %.0f %.0f\n", copy->v.netname ?
			pr_strings + copy->v.netname : "?", RefOf (copy), copy->v.origin[0], copy->v.origin[1], copy->v.origin[2]);
		return;
	}
	if (Cmd_Argc () == 3 && !strcmp (a, "resetstats"))
	{
		memset (&st, 0, sizeof(st));
		memset (&wst, 0, sizeof(wst));
		roomlookup_calls = 0;
		roomlookup_time = 0;
		return;
	}
	/* "chim actors oldplaces [next / cancel]" (dbg oldplaces, OUTDOOR-CREATURES-REGRESSION-66, v0.0.79): a save an earlier
	 * version wrote after this one has places without a mark, left as stored (OldPlace). next: the next load judges them
	 * as an earlier save's, once, for the player to try on a copy of the save; alone: the counts */
	if (Cmd_Argc () >= 3 && !strcmp (a, "oldplaces"))
	{
		char *w = Cmd_Argc () == 4 ? Cmd_Argv (3) : "";
		if (Cmd_Argc () > 4 || (*w && Q_strcasecmp (w, "next") && Q_strcasecmp (w, "cancel")))
		{
			Con_Printf ("Usage: dbg oldplaces [next / cancel]\n");
			return;
		}
		if (*w)
			old_places_next = !Q_strcasecmp (w, "next");
		OldPlacesSay ();
		if (old_places_next)
			Con_Printf ("chim actors: that can also move a creature a script has put somewhere: load a copy of the save\n");
		return;
	}
	if (Cmd_Argc () == 3 && !strcmp (a, "clear"))
	{
		AW_LedgerActorsClear (&aw_ledger);
		AW_SaveChangesClear (&carried);
		NoneMapChange (0);			/* a new game's list: no empty point carried */
		Con_Printf ("chim actors: change list cleared\n");
		return;
	}
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (!IsActor (e))
			continue;
		n++;
		if (Cmd_Argc () == 3 && !strcmp (a, "list"))
		{
			int state = AW_CombatSlotState (e, &h);
			float d[3];
			if (!ChimChunks_WindowCell (e->v.origin, &cx, &cy, &held))
			{
				/* no window: on a town's map the island's cell, outside where the map has no ground; a room 0 0 (outside) */
				cx = cy = held = 0;
				if (IslandOffset (d))
				{
					cx = (int)floor ((e->v.origin[0] + d[0]) / 2048.0f);
					cy = (int)floor ((e->v.origin[1] + d[1]) / 2048.0f);
					held = !aw_actors_frame_ground || aw_actors_frame_ground (e->v.origin);
				}
			}
			Con_Printf ("  %ld %s ref %.0f cell %ld %ld%s at %.0f %.0f %.0f%s%s\n", (long)i,
				e->v.netname ? pr_strings + e->v.netname : "?", RefOf (e), (long)cx, (long)cy, held ? "" : " (outside)",
				e->v.origin[0], e->v.origin[1], e->v.origin[2], AW_ActorIsDead (e) ? " DEAD" : state == 1 ? " FIGHTING" : "",
				AW_CompanionEdict (e) ? " COMPANION" : "");
		}
	}
	Con_Printf ("chim actors: %ld actors alive, %ld edicts; joins %lu (%.1f ms reading); spawned %lu in %lu ticks "
		"(%.1f ms, worst tick %.1f ms, budget %ld per tick, %ld waiting; dead skipped %lu, alive skipped %lu, disabled "
		"skipped %lu, elsewhere skipped %lu); leaves %lu (released %lu, kept %lu, by tick %lu, %.1f ms); change list %ld; "
		"PositionCell: %lu left for another place, %lu arrived\n",
		(long)n, (long)sv.num_edicts, st.joins, st.join_time*1000, st.spawned, st.spawn_ticks, st.spawn_time*1000,
		st.spawn_worst*1000, (long)budget_n, (long)npending, st.skipped_dead, st.skipped_alive, st.skipped_disabled,
		st.skipped_away, st.leaves, st.released, st.kept, st.frees_by_tick, st.leave_time*1000, (long)nchanges, st.away,
		st.visitors);
	Con_Printf ("chim actors: bodies cleared away %lu (dead for good; fCorpseClearDelay); bodies laid down on a join %lu "
		"(corpses %d)\n", st.cleared, st.corpses, corpses_on);
	Con_Printf ("chim actors: bodies disposed of %lu, kept as Persistent %lu (the loot window's Dispose of Corpse)\n",
		st.disposed, st.dispose_kept);
	Con_Printf ("chim actors: warm %d; warmed %lu models (%.1f ms), %lu voices (%.1f ms), %lu client sounds (%.1f ms), worst warm tick %.1f ms\n",
		warm_on, wst.models, wst.model_time*1000, wst.voices, wst.voice_time*1000, wst.sounds, wst.sound_time*1000, wst.worst*1000);
	Con_Printf ("chim actors: %ld disabled actors kept for a script's Enable (of %d; %lu not kept: list full), %lu enabled "
		"and spawned at once\n", (long)nwaitq, MAX_KEPT, kept_full, kept_enabled);
	OldPlacesSay ();
	Con_Printf ("chim actors: %lu refused for want of an entity slot (%d of %ld kept free for items, lights, drops, "
		"companion and arena)\n", full_refused, ACTORS_EDICTS_KEPT, (long)MAX_EDICTS);
}

/* The change list in a save (aw_save.c, AWS4 feature 8; aw_save.h): every change entry plus the actors alive in
 * the session now (captured, not released), keyed by AW_SaveChangeKey of the reference; entries a load brought
 * that this module does not place (old actor rows of a scene, builder-made keys) are carried through unchanged.
 * Returns the number written, -1 when they do not fit. */

static aw_change_t *Entry (aw_changes_t *out, uint32_t key)
{
	int i;
	for (i=0 ; i<out->count ; i++)
		if (out->entry[i].key == key)
			return &out->entry[i];
	/* SAVE-CHANGE-ENTRIES-FIXED-TABLES-72: the list grows from the heap (was a fixed table of 2,048) */
	return AW_SaveChangeAdd (out, key);
}

static int ToEntry (const change_t *c, aw_changes_t *out)
{
	uint32_t ref = c->key, flags;
	aw_change_t *e;
	int cx, cy;
	if (!ref || ref > 0xFFFFFFu)
		return 1;
	flags = (c->dead ? AW_CHANGE_DEAD : 0) | (c->moved ? AW_CHANGE_MOVED : 0) | (c->fight ? AW_CHANGE_FIGHT : 0) |
		(c->follow ? AW_CHANGE_FOLLOW : 0) | (c->pick ? AW_CHANGE_PICK : 0);
	if (!flags)
		return 1;			/* nothing to keep */
	if (!(e = Entry (out, AW_SaveChangeKey (ref))))
		return 0;
	e->flags = flags;
	e->pick = c->pick;
	VectorCopy (c->origin, e->position);
	e->yaw = anglemod (c->angles[1]);
	e->health = c->health;
	e->hours = c->hours;
	if (c->room > 0 && c->room <= 0xFFFFFF)
	{
		e->flags |= AW_CHANGE_ROOM;
		e->where = (int32_t)c->room;
		return 1;
	}
	if (c->moved)
		e->flags |= AW_PLACE_IN_ENTRY (c->unused & AW_PLACE_STATES);	/* into its facing, in the save (aw_placemark.h) */
	cx = (int)floor (c->origin[0] / 2048.0f);
	cy = (int)floor (c->origin[1] / 2048.0f);
	e->where = (int32_t)(((uint32_t)(cx & 0xFFFF) << 16) | (uint32_t)(cy & 0xFFFF));
	return 1;
}

static int SaveExport (aw_changes_t *out)
{
	int i;
	edict_t *e;
	change_t live;
	aw_change_t *to;
	out->count = 0;
	for (i=0 ; i<carried.count ; i++)
	{
		if (!(to = AW_SaveChangeAdd (out, carried.entry[i].key)))
			return -1;
		*to = carried.entry[i];
	}
	/* SAVE-LOAD-ACTOR-ROWS-GROW-75: a load's scene row that no actor has taken yet (its cell has not joined since the
	 * load) goes back as the entry it came from: the list's own form leaves it out (aw_ledger.h AW_LEDGER_ACTOR_SCENE);
	 * an actor of it alive now replaces it below (Entry finds the same key) */
	for (i=0 ; i<aw_ledger.actor_count ; i++)
		if ((aw_ledger.actor[i].unused & AW_LEDGER_ACTOR_SCENE) && !ToEntry (&aw_ledger.actor[i], out))
			return -1;
	/* slice 6: the rows of the actors let go are in the world change list (feature 32, AWL6); here only the actors
	 * alive in the session now (at most the edicts), whose capture replaces their row at a load */
	if (sv.active)
		for (i=1 ; i<sv.num_edicts ; i++)
		{
			e = EDICT_NUM(i);
			if (!IsActor (e) || !(RefOf (e) >= 1 && RefOf (e) <= 16777215.0f))
				continue;
			memset (&live, 0, sizeof(live));
			live.key = (uint32_t)RefOf (e);
			{
				change_t *c = Change (RefOf (e), 0);
				/* a row the list's form writes (a scene row, or one with no field left, is not saved there: the
				 * actor is captured as one without a row) */
				if (c && AW_LedgerActorSaved (c))
				{
					/* it has a row already (killed, hurt, moved before): the row is what is saved; one in a fight is
					 * brought up to now in place (the list's size, counted before this, does not change) */
					if (AW_CombatSlotState (e, NULL) != 0)
						Capture (e, c);
					continue;
				}
			}
			Capture (e, &live);
			if (!ToEntry (&live, out))
				return -1;
		}
	return out->count;
}

/* A loaded save's change list becomes the session's (before the window spawns its actors): the save's world change
 * list (IN->ledger, the session's once aw_save.c moves it in) already holds the rows of AWL6; the entries of feature 8
 * (the actors alive at the save, and every actor row of a save made before slice 6: migrated) are put into it, an
 * entry replacing the row of its reference, as scene rows (SAVE-LOAD-ACTOR-ROWS-GROW-75, SceneTaken). The console
 * line counts both: "N changes from the save (R rows of the list, E actors alive at the save; C carried ...)". */
static void SaveImport (const aw_changes_t *in)
{
	int i;
	aw_ledger_t *into = in->ledger ? in->ledger : &aw_ledger;
	int marked = AW_LedgerFact (into, AW_PLACES_FACT, NULL), all = !marked || old_places_next;
	old_places_next = 0;
	AW_SaveChangesClear (&carried);
	for (i=0 ; i<in->count ; i++)
	{
		const aw_change_t *e = &in->entry[i];
		change_t *c;
		if (e->flags & AW_CHANGE_SCENE)
			continue;		/* an old save's actor row (AW_SaveFoldActors): the save's actor rows keep it */
		if (!(e->key & AW_CHANGE_BUILDER) && !(e->flags & (AW_CHANGE_DEAD | AW_CHANGE_MOVED | AW_CHANGE_FIGHT |
			AW_CHANGE_FOLLOW | AW_CHANGE_PICK)))
			continue;		/* an object's entry (aw_mwhost.c reads it): nothing of an actor */
		if ((e->key & AW_CHANGE_BUILDER) || !(c = AW_LedgerActor (into, e->key, 1)))
		{
			aw_change_t *keep = AW_SaveChangeAdd (&carried, e->key);	/* not this module's: kept for the next save */
			if (keep)
				*keep = *e;
			else
				Con_Printf ("actors: a saved change of reference %lu not kept: no memory\n", (unsigned long)e->key);
			continue;
		}
		memset (c, 0, sizeof(*c));
		c->key = e->key;
		c->dead = (e->flags & AW_CHANGE_DEAD) ? 1 : 0;
		c->moved = (e->flags & AW_CHANGE_MOVED) ? 1 : 0;
		c->fight = (e->flags & AW_CHANGE_FIGHT) ? 1 : 0;
		c->follow = (e->flags & AW_CHANGE_FOLLOW) ? 1 : 0;
		c->pick = (unsigned short)((e->flags & AW_CHANGE_PICK) ? e->pick : 0);
		VectorCopy (e->position, c->origin);
		c->angles[0] = c->angles[2] = 0;
		c->angles[1] = e->yaw;
		c->health = e->health;
		c->hours = e->hours;
		c->room = (e->flags & AW_CHANGE_ROOM) ? (int32_t)e->where : 0;
		/* SAVE-LOAD-ACTOR-ROWS-GROW-75: a scene row, for the actor to take (SceneTaken); never written as a row of the
		 * list, a save before it is taken writes it back as this entry (SaveExport) */
		c->unused = (unsigned char)(AW_LEDGER_ACTOR_SCENE | AW_PLACE_OF_ENTRY (e->flags));
	}
	apply_pending = 1;
	apply_of_load = 1;		/* its apply brings none back and clears no body (JoinList) */
	{
		int rows = 0, scene = 0, wait, bare;
		for (i=0 ; i<into->actor_count ; i++)
		{
			change_t *c = &into->actor[i];
			rows += AW_LedgerActorSaved (c);
			scene += (c->unused & AW_LEDGER_ACTOR_SCENE) != 0;
			/* whose place is an earlier version's, to be judged when its actor takes it (OldPlace): every one of a save
			 * without the fact, where no facing is a mark; else the marked, and those without a mark only on request */
			if (c->moved && !c->room && (!marked || (all && !(c->unused & AW_PLACE_STATES))))
				c->unused = (c->unused & ~AW_PLACE_STATES) | AW_PLACE_OLD;
		}
		Con_Printf ("actors: %d changes from the save (%d rows of the list, %d entries of actors alive at the save; "
			"%d carried for other modules)\n", rows + scene, rows, scene, carried.count);
		if ((bare = PlacesBare (into, &wait)) > 0)
			Con_Printf ("actors: %d places outdoors without a mark, written by an earlier version after this one: left as "
				"stored (dbg oldplaces)\n", bare);
	}
}

/* After a load or a level change, at the first window tick (the scene's combat set-up has run by then): the actors
 * the new scene's own map spawned (a town frame's residents) take their saved state too: a killed one is dead again, a
 * fight goes on with its health, one that was moved stands where it was left. */
static void ApplyLoaded (void)
{
	float d[3];
	int i, applied = 0, of_load = apply_of_load, known;
	unsigned long old_n0 = old_places;
	/* CHIM-CROSSING-SLUGGISH-43: the apply's own time and its room lookups' share, on its console line */
	double t0 = Sys_FloatTime (), room_t0 = roomlookup_time;
	unsigned long room_n0 = roomlookup_calls;
	apply_pending = 0;
	apply_of_load = 0;
	MarkHome ();		/* a load spawned the map's actors again (the same map name: no new map seen) */
	known = IslandOffset (d);
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		edict_t *e = EDICT_NUM(i);
		change_t *c;
		if (!IsActor (e) || !(c = DeadRow (RefOf (e))))
			continue;
		if (!of_load && Respawned (c))
			continue;		/* slice 7: the map spawned it as the game data has it (never at a save's load) */
		if (of_load ? c->dead && c->cleared : Cleared (c))
		{
			/* ACTOR-RESPAWN-CORPSE-RULES-66: its body was cleared away: not on the map any more, dead for good */
			AW_CombatForget (e);
			ED_Free (e);
			SceneTaken (c->key);
			continue;
		}
		if (c->moved && !c->follow && c->room != RoomNumber ())
		{
			/* its row puts it in another place (a PositionCell, v0.0.62; OpenMW moves the reference there): it is
			 * there, not here */
			AW_CombatForget (e);
			ED_Free (e);
			st.away++;
			continue;
		}
		if (c->moved && c->room != RoomNumber ())
			;			/* a companion captured in another room (or outdoors): its position belongs there */
		else if (c->moved)
		{
			/* WANDER-DOOR-AFTER-LOAD-67: where the map placed it, for its package's routes (aw_ambient.c) */
			float placed[3];
			VectorCopy (e->v.origin, placed);
			if (c->room)
			{
				VectorCopy (c->origin, e->v.origin);	/* room-local */
			}
			else
			{
				if (known)
					OldPlace (c, placed, d);	/* an earlier save's place in a town map's own units (v0.0.79) */
				VectorSubtract (c->origin, d, e->v.origin);
			}
			VectorCopy (c->angles, e->v.angles);
			SV_LinkEdict (e, false);
			if (aw_actors_placed)
				aw_actors_placed (e, placed, 0);
		}
		if (c->dead)
		{
			int held = AW_CombatLayCorpse (e);	/* a saved death: no second essential message */
			/* one line per body on the map's first tick (a body that could not be laid down is a finding, CORPSE-LOOT-60) */
			Con_Printf ("actors: %s (ref %.0f) dead again: %s\n", e->v.netname ? pr_strings + e->v.netname : "?",
					RefOf (e), held ? "lying" : "no combat slot, not laid down");
		}
		else if (c->fight && FightResume (e))
			AW_CombatSetHealth (e, c->health);
		applied++;
		SceneTaken (c->key);	/* a load's scene row, taken now (SAVE-LOAD-ACTOR-ROWS-GROW-75); C goes with it */
	}
	Con_Printf ("actors: the save's changes applied to %d of the scene's actors in %.1f ms (room lookups %lu, %.1f ms; "
		"roomlookup %d)\n", applied, (Sys_FloatTime () - t0)*1000, roomlookup_calls - room_n0,
		(roomlookup_time - room_t0)*1000, roomlookup_block);
	if (old_places != old_n0)
		Con_Printf ("actors: %lu places of an earlier version's save, in a town map's own units, put right\n",
			old_places - old_n0);
}

/* PositionCell of an actor (v0.0.62, MWSCRIPT-POSITIONCELL-ACTORS-62; the rules of OpenMW 0.51
 * apps/openmw/mwscript/transformationextensions.cpp OpPositionCell, our own code): the actor's row of the world change
 * list says where it is now, so its home leaves it out (ApplyLoaded, SpawnOne) and the room it went to spawns it
 * (aw_mwhost.c reads its entity, AW_ActorsSpawnVisitor); a save keeps the row as every moved actor's. */
void (*aw_actors_visitors)(long room);
int AW_ActorsMoveTo (unsigned reference, long room, const float origin[3], float yaw)
{
	change_t *c = Change ((float)reference, 1);
	if (!c || room < 0 || room > 0xFFFFFF)
		return 0;
	c->moved = 1;
	c->unused = (c->unused & ~AW_PLACE_STATES) | (room ? 0 : AW_PLACE_ISLAND);	/* the caller gives the island's place */
	c->fight = 0;			/* OpenMW: a teleported actor's combat with the player does not carry over */
	c->room = (int32_t)room;
	VectorCopy (origin, c->origin);
	c->angles[0] = c->angles[2] = 0;
	c->angles[1] = anglemod (yaw);
	c->hours = GameHours ();
	if (!(c->hours >= 0 && c->hours <= 10000000))
		c->hours = 0;
	return 1;
}

/* The save contract, rule 2 (decided 2026-11-14, SAVE-ACTOR-ROWS-256-66): at a place's unload (aw_save.c AW_SaveLeave)
 * an actor without a row gets one only when its state differs from the game data: dead, in a fight, following the
 * player, or hurt below its record's base health (aw_actorhealth.c AW_ActorHurt; no record: never hurt). A calm,
 * unhurt actor at its wander keeps no row, so leaving a visited place costs nothing for the actors it did not
 * change; an actor that has a row keeps it current as before. EVERY-RESIDENT-SAVED-AS-HURT-74: the hurt test read
 * the entity's health field, 0 for every resident (world.qc aw_npc sets none), below every base: every actor of a
 * visited place got a row (moved, health 0) at its unload. */
void AW_ActorsCapture (edict_t *e)
{
	change_t *c;
	int state;
	if (!e || e->free || !IsActor (e))
		return;
	/* a load's scene row its actor has not taken (SAVE-LOAD-ACTOR-ROWS-GROW-75): as no row, and it goes */
	if (!(c = Change (RefOf (e), 0)) || (c->unused & AW_LEDGER_ACTOR_SCENE))
	{
		state = AW_CombatSlotState (e, NULL);
		if (state != 1 && !AW_ActorIsDead (e) && !AW_CompanionEdict (e) && !AW_ActorHurt (e))
		{
			if (c)
				AW_LedgerActorDrop (&aw_ledger, c->key);
			return;
		}
		c = Change (RefOf (e), 1);
	}
	if (c)
		Capture (e, c);
}

/* SAVE-LOAD-EQUIVALENCE-REGRESSION-76: the actors of the place as they stand now, for dbg savecheck list (aw_savecmd.c,
 * which declares it: the CHIM world stage keys aw_actors.h). Read only: no capture, no record made, no fight sheet
 * written back (a capture between two saves would change what the next save keeps). FN gets each actor's reference,
 * where it stands (the island's coordinates, as its change row keeps them; a room's own), its facing, its health as a
 * share of its maximum (0-100; -1 no record: unchanged since the game data) and its state (1 dead, 2 fighting, 4
 * following); the count. */
int AW_ActorsHereEach (void (*fn)(void *user, uint32_t reference, const float *origin, float yaw, int health, int state),
	void *user);
int AW_ActorsHereEach (void (*fn)(void *user, uint32_t reference, const float *origin, float yaw, int health, int state),
	void *user)
{
	int i, n = 0, state;
	float d[3], o[3];
	edict_t *e;
	if (!sv.active || !fn)
		return 0;
	IslandOffset (d);
	if (RoomNumber ())
		d[0] = d[1] = d[2] = 0;		/* a room keeps its own coordinates (Capture) */
	for (i=1 ; i<sv.num_edicts ; i++)
	{
		e = EDICT_NUM(i);
		if (!IsActor (e) || !(RefOf (e) >= 1 && RefOf (e) <= 16777215.0f))
			continue;
		state = (AW_ActorIsDead (e) ? 1 : 0) | (AW_CombatSlotState (e, NULL) == 1 ? 2 : 0) |
			(AW_CompanionEdict (e) ? 4 : 0);
		VectorAdd (e->v.origin, d, o);
		fn (user, (uint32_t)RefOf (e), o, anglemod (e->v.angles[1]), AW_ActorHealthPercent (e), state);
		n++;
	}
	return n;
}

/* Resurrect (v0.0.62, MWSCRIPT-GAP-FUNCTIONS-62; OpenMW 0.51 statsextensions.cpp OpResurrect: an actor other than the
 * player is reset to its game data, as the original engine does): its change row, its live record and what was taken
 * from or put into its body go, as a respawn does (Respawned). The caller removes and spawns the entity again. */
void AW_ActorsReset (unsigned reference)
{
	change_t *c = Change ((float)reference, 0);
	if (c)
		AW_LedgerActorReset (c);
	if (aw_actors_forget)
		aw_actors_forget (reference);
	if (aw_ledger_on)
		AW_LedgerContentDrop (&aw_ledger, reference);
}

void AW_ActorsRemove (edict_t *e)
{
	if (!e || e->free)
		return;
	AW_CombatForget (e);
	ED_Free (e);
	st.away++;
}

/* CORPSE-DISPOSE-MISSING-65: the loot window's Dispose of Corpse on the dead actor E (aw_cstrip.c, through aw_mwhost.c;
 * the rules of OpenMW 0.51 mwgui/container.cpp onDisposeCorpseButtonClicked and mwworld/worldimp.cpp deleteObject, our
 * own code). A body whose record is Persistent stays (-1: the caller shows the game's refusal, sDisposeCorpseFail), as
 * the original keeps quest bodies. Any other dead actor's body goes now: its row of the change list keeps it DEAD with
 * its time of death and is marked CLEARED, the mark the body clearing gives (Cleared above), so no later join, return
 * or load spawns it again and a save keeps it so (the seventh form). The death itself is not touched: the actor
 * record's death, its death count (GetDeadCount) and OnDeath stay as the fight left them. A Respawn-flagged or levelled
 * one still comes back by the game's rule for a disposed body (aw_ledger.h AW_LedgerActorRespawns). 1 disposed, 0 not
 * a dead actor. Cost: one change row and the edict freed, once per disposal. */
int AW_ActorsDispose (edict_t *e)
{
	change_t *c;
	float ref;
	if (!e || e->free || !IsActor (e) || !AW_ActorIsDead (e))
		return 0;
	ref = RefOf (e);
	if (ref >= 1 && ref <= 16777215.0f && (RefFlags ((uint32_t)ref, NULL) & AW_REFS_PERSISTENT))
	{
		st.dispose_kept++;
		return -1;
	}
	if ((c = Change (ref, 1)) != NULL)
	{
		Capture (e, c);			/* dead, its time of death, where it lay */
		c->fight = 0;
		c->cleared = 1;
		if (aw_ledger_on)
			AW_LedgerContentDrop (&aw_ledger, c->key);	/* the body's own list goes with it */
	}
	AW_CombatForget (e);
	ED_Free (e);
	st.disposed++;
	Con_Printf ("Corpse: actor %.0f's body is disposed of (dead for good).\n", ref);
	return 1;
}

long AW_ActorsRoom (void)
{
	return RoomNumber ();
}

/* A follower that came through a door with the player (v0.0.62): its row puts it here, at ORIGIN (this map's units)
 * facing YAW, as the place loaded now is a room (its number) or the outdoors (the island's units). */
int AW_ActorsArriveHere (unsigned reference, const float origin[3], float yaw)
{
	float d[3], at[3];
	long room = RoomNumber ();
	IslandOffset (d);
	if (room)
		d[0] = d[1] = d[2] = 0;
	VectorAdd (origin, d, at);
	return AW_ActorsMoveTo (reference, room, at, yaw);
}

int AW_ActorsMovedPlace (unsigned reference, long *room)
{
	change_t *c = Change ((float)reference, 0);
	if (!c || !c->moved || c->follow)
		return 0;
	*room = c->room;
	return 1;
}

edict_t *AW_ActorsSpawnVisitor (const char *text, unsigned long length)
{
	pending_t q;
	int ok;
	if (!sv.active || !text || length < 2 || text[0] != '{' || text[length-1] != '}')
		return NULL;
	memset (&q, 0, sizeof(q));
	if (!(q.text = AW_TryMalloc (length + 1)))
		return NULL;
	memcpy (q.text, text + 1, length - 1);		/* after its '{', up to and with its '}' */
	q.text[length-1] = 0;
	q.scale = 1.0f;
	q.visitor = 1;
	spawned_last = NULL;
	/* SPAWN_FULL: NULL, as for any actor not spawned; every caller (aw_mwhost.c) says so and goes on */
	ok = SpawnOne (&q, "a placed or arriving actor (a summon, follower, script's placement, rest's or dbg spawn)");
	free (q.text);
	if (ok <= 0 || !spawned_last)
		return NULL;
	ClientLists (1);
	st.visitors++;
	return spawned_last;
}

/* --- actors a script placed (v0.0.62, MWSCRIPT-PLACE-OBJECTS-62; the rules of OpenMW 0.51
 * apps/openmw/mwscript/transformationextensions.cpp OpPlaceAt, OpPlaceItem, OpPlaceItemCell and
 * mwworld/worldimp.cpp safePlaceObject, our own code). A placed NPC or creature is a new reference: its key is in the
 * script-placed block (AW_ACTORS_PLACED: the content file index 15 no game file has; aw_mwhost.c chooses the rest),
 * and its row of the world change list (moved, its place and position) is all that keeps it: a save keeps the row as
 * every moved actor's, and AW_ActorsPlacedTick spawns it wherever the row says it is, as long as no edict of that
 * reference lives (leaving the area releases it as any actor of the window; a room's map change takes it with the
 * map). Dead stays dead (no respawn rule names a placed reference). */
static unsigned long	placed_spawns, placed_refused;

int AW_ActorsPlaceRow (unsigned reference, const float local[3], float yaw)
{
	change_t *c;
	float d[3];
	int summoned = reference >= AW_ACTORS_SUMMONED && reference < AW_ACTORS_SUMMONED + AW_ACTORS_SUMMONED_SLOTS;
	int spawned = reference >= AW_ACTORS_SPAWNED && reference < AW_ACTORS_SPAWNED + AW_ACTORS_SPAWNED_SLOTS;
	if ((!summoned && !spawned && (reference < AW_ACTORS_PLACED || reference > (AW_ACTORS_PLACED | 0xFFFFF))) ||
		!(c = Change ((float)reference, 1)))
		return 0;
	AW_LedgerActorReset (c);
	c->moved = 1;
	c->follow = summoned;		/* a summoned creature goes where its caster goes */
	c->room = (int32_t)RoomNumber ();
	if (IslandOffset (d) && !c->room)
		c->unused = AW_PLACE_ISLAND;
	if (c->room)
		d[0] = d[1] = d[2] = 0;		/* a room keeps its own coordinates */
	VectorAdd (local, d, c->origin);
	c->angles[1] = anglemod (yaw);
	c->hours = GameHours ();
	if (!(c->hours >= 0 && c->hours <= 10000000))
		c->hours = 0;
	return 1;
}

/* v0.0.62 (MWSCRIPT-GAP-FUNCTIONS-62): where a placed row puts REFERENCE in this session's units (a room its own,
 * outdoors the island position less the session's origin) and its angles; 1 when it has a place */
int AW_ActorsRowPlace (unsigned reference, float origin[3], float angles[3])
{
	change_t *c = Change ((float)reference, 0);
	float d[3];
	if (!c || !c->moved)
		return 0;
	IslandOffset (d);
	if (c->room)
		d[0] = d[1] = d[2] = 0;
	VectorSubtract (c->origin, d, origin);
	VectorCopy (c->angles, angles);
	return 1;
}

void AW_ActorsPlacedForget (unsigned reference)
{
	change_t *c = Change ((float)reference, 0);
	if (c && reference >= AW_ACTORS_SUMMONED && (reference >= AW_ACTORS_PLACED ||
		reference < AW_ACTORS_SUMMONED + AW_ACTORS_SUMMONED_SLOTS ||
		(reference >= AW_ACTORS_SPAWNED && reference < AW_ACTORS_SPAWNED + AW_ACTORS_SPAWNED_SLOTS)))
		AW_LedgerActorReset (c);	/* no field left: not saved, the key free again */
}

int AW_ActorsPlacedFree (unsigned reference)
{
	change_t *c = Change ((float)reference, 0);
	return (!c || (!c->moved && !c->dead)) && !AliveWithRef ((float)reference, NULL);
}

/* The entity text of record ID in the actor table (a base with a model, an NPC or a creature), as "{" .. "}" (a copy
 * the caller frees; *LENGTH its bytes), or NULL: no table, no such base. One base read from the file. */
char *AW_ActorsBaseText (const char *id, unsigned long *length)
{
	chim_actor_base_t b;
	unsigned h = 2166136261u, i;
	const char *s;
	char *text = NULL;
	long at;
	int bytes;
	FILE *f;
	if (!id || !*id || !TableLoad ())
		return NULL;
	for (s = id; *s; s++)
		h = (h ^ (unsigned char)(*s >= 'A' && *s <= 'Z' ? *s + 32 : *s)) * 16777619u;
	for (i = 0; i < table.head.bases; i++)
	{
		if (!ChimActors_Base (table.bases + i*CHIM_ACTOR_BASE_BYTES, &table.head, &b) || b.hash != h || !b.bytes ||
			(b.kind != CHIM_ACTOR_KIND_CREATURE && b.kind != CHIM_ACTOR_KIND_NPC))
			continue;
		if (!(f = TableOpen (&at, &bytes)))
			return NULL;
		if ((text = AW_TryMalloc (b.bytes + 3)) != NULL && !fseek (f, at + (long)table.head.text_at + (long)b.at, SEEK_SET) &&
			fread (text + 1, 1, b.bytes, f) == b.bytes)
		{
			text[0] = '{';
			text[b.bytes+1] = '}';
			text[b.bytes+2] = 0;
			*length = b.bytes + 2;
		}
		else
		{
			free (text);
			text = NULL;
		}
		fclose (f);
		return text;
	}
	return NULL;
}

/* v0.0.67 (REST-CUT-NO-CREATURE-67, MWSCRIPT-PLACE-OTHER-KINDS-62): one creature of the levelled list ID (a region's
 * sleep list, a list a script places), rolled for REFERENCE at the player's level as a levelled reference is
 * (ChimActors_LevelledPick, the game's rule read from OpenMW 0.51 levelledlist.cpp getLevelledItem; the pick kept in the
 * change list under REFERENCE, so the same reference gives the same creature again), as its entity text "{" .. "}" (a
 * copy the caller frees; *LENGTH its bytes) and *HASH the creature record's hash (its script: AW_MwvmLevelledScript).
 * The list is the last levelled base of the id's hash (the builder's named lists: tools/chim/actors.py named_lists).
 * NULL: no table or lists, no such list, the roll gave nothing (chance none, nothing at this level), or the creature has
 * no model in this build. One base read from the file. */
char *AW_ActorsLevelledText (const char *id, unsigned reference, unsigned long *length, unsigned *hash)
{
	chim_actor_base_t b, got;
	unsigned h = 2166136261u, i, list = 0, pick;
	int found = 0, bytes;
	const char *s;
	char *text = NULL;
	change_t *c;
	long at;
	FILE *f;
	if (!id || !*id || !TableLoad () || !table.lists)
		return NULL;
	for (s = id; *s; s++)
		h = (h ^ (unsigned char)(*s >= 'A' && *s <= 'Z' ? *s + 32 : *s)) * 16777619u;
	for (i = 0; i < table.head.bases; i++)
		if (ChimActors_Base (table.bases + i*CHIM_ACTOR_BASE_BYTES, &table.head, &b) && b.hash == h &&
			b.kind == CHIM_ACTOR_KIND_LEVELLED && b.at < table.head.lists)
		{
			list = b.at;
			found = 1;
		}
	if (!found)
		return NULL;
	table.levelled++;
	c = Change ((float)reference, 0);
	if (c && c->pick)
	{
		pick = c->pick;
		table.levelled_kept++;
	}
	else
	{
		unsigned state = ChimActors_RollSeed (reference, roll_seed);
		int level = aw_character.valid && aw_character.level > 0 ? aw_character.level : 1;
		int rolled = ChimActors_LevelledPick (table.lists, list, level, &state);
		pick = rolled < 0 ? 1 : (unsigned)rolled + 2;
		if ((c = Change ((float)reference, 1)) != NULL)
			c->pick = (unsigned short)pick;
	}
	if (pick == 1 || !ChimActors_Base (table.bases + (pick-2)*CHIM_ACTOR_BASE_BYTES, &table.head, &got))
	{
		table.levelled_none++;
		return NULL;
	}
	if (!got.bytes || (got.kind != CHIM_ACTOR_KIND_CREATURE && got.kind != CHIM_ACTOR_KIND_NPC))
	{
		table.levelled_no_model++;
		return NULL;
	}
	if (!(f = TableOpen (&at, &bytes)))
		return NULL;
	if ((text = AW_TryMalloc (got.bytes + 3)) != NULL &&
		!fseek (f, at + (long)table.head.text_at + (long)got.at, SEEK_SET) && fread (text + 1, 1, got.bytes, f) == got.bytes)
	{
		text[0] = '{';
		text[got.bytes+1] = '}';
		text[got.bytes+2] = 0;
		*length = got.bytes + 2;
		if (hash)
			*hash = got.hash;
	}
	else
	{
		free (text);
		text = NULL;
	}
	fclose (f);
	return text;
}

/* DBG-SPAWN-MENU-67: the value of KEY in a base's entity text T (N bytes, lines '"key" "value"'), into OUT; 1 found */
static int BaseField (const char *t, unsigned n, const char *key, char *out, int size)
{
	unsigned i = 0, k = (unsigned)strlen (key), j;
	int m;
	out[0] = 0;
	while (i + k + 4 < n)
	{
		if (t[i] == '"' && !strncmp (t + i + 1, key, k) && t[i+1+k] == '"')
		{
			for (j = i + k + 2; j < n && t[j] != '"' && t[j] != '\n'; j++)
				;
			if (j >= n || t[j] != '"')
				return 0;
			for (j++, m = 0; j < n && t[j] != '"' && t[j] != '\n'; j++)
				if (m < size - 1)
					out[m++] = t[j];
			out[m] = 0;
			return j < n && t[j] == '"';
		}
		while (i < n && t[i] != '\n')
			i++;
		i++;
	}
	return 0;
}

#define BASE_CHUNK	8192
int AW_ActorsBaseEach (void (*each)(void *ctx, const char *id, const char *name, int kind), void *ctx)
{
	chim_actor_base_t b;
	unsigned i, have_at = 0, have = 0;
	char *chunk, id[64], name[64], classname[16];
	long at;
	int bytes, given = 0;
	FILE *f;
	if (!each || !TableLoad () || !(f = TableOpen (&at, &bytes)))
		return -1;
	if (!(chunk = AW_TryMalloc (BASE_CHUNK)))
	{
		fclose (f);
		return -1;
	}
	for (i = 0; i < table.head.bases; i++)
	{
		if (!ChimActors_Base (table.bases + i*CHIM_ACTOR_BASE_BYTES, &table.head, &b) || !b.bytes ||
			b.bytes > BASE_CHUNK || (b.kind != CHIM_ACTOR_KIND_CREATURE && b.kind != CHIM_ACTOR_KIND_NPC))
			continue;
		/* the texts lie one after another: a chunk holds many; one more read when this one is not in it */
		if (!have || b.at < have_at || b.at + b.bytes > have_at + have)
		{
			if (fseek (f, at + (long)table.head.text_at + (long)b.at, SEEK_SET))
				break;
			have_at = b.at;
			have = (unsigned)fread (chunk, 1, BASE_CHUNK, f);
			if (have < b.bytes)
				break;
		}
		if (!BaseField (chunk + (b.at - have_at), b.bytes, "classname", classname, sizeof(classname)) ||
			strcmp (classname, "aw_npc") ||
			!BaseField (chunk + (b.at - have_at), b.bytes, "aw_source_id", id, sizeof(id)) || !id[0])
			continue;
		(void)BaseField (chunk + (b.at - have_at), b.bytes, "netname", name, sizeof(name));
		each (ctx, id, name, b.kind == CHIM_ACTOR_KIND_CREATURE ? 1 : 0);
		given++;
	}
	free (chunk);
	fclose (f);
	return given;
}

/* Once a second: every placed actor's row whose place is here (this room; outdoors a cell the window holds, or near
 * the player without a window), not dead and with no live edict, is spawned by SPAWN (aw_mwhost.c: its template); a
 * reference SPAWN refused is not tried again on this map. Cost: a binary search in the change list and the placed
 * rows (a handful in a game); nothing more while none is due. */
#define PLACED_FAILED	16
#define PLACED_NEAR		(2*2048.0f)		/* without a window: two exterior cells (map units) of the player */
void AW_ActorsPlacedTick (int (*spawn)(unsigned reference))
{
	static double next;
	static void *map;
	static unsigned failed[PLACED_FAILED];
	static int nfailed;
	int lo = 0, hi = nchanges, i, k, cx, cy, held;
	long room;
	float d[3];
	vec3_t p;
	edict_t *pl = Player ();
	if (!spawn || !sv.active || !pl)
		return;
	if (map != (void *)sv.worldmodel)
	{
		map = (void *)sv.worldmodel;
		nfailed = 0;
		next = 0;
	}
	if (Sys_FloatTime () < next)
		return;
	next = Sys_FloatTime () + 1.0;
	while (lo < hi)
	{
		int mid = (lo + hi) / 2;
		if (changes[mid].key < AW_ACTORS_PLACED)
			lo = mid + 1;
		else
			hi = mid;
	}
	room = RoomNumber ();
	IslandOffset (d);
	for (i = lo ; i < nchanges && changes[i].key <= (AW_ACTORS_PLACED | 0xFFFFF) ; i++)
	{
		change_t *c = &changes[i];
		unsigned key = c->key;
		if (!c->moved || c->dead || c->room != room)
			continue;
		if (!room)
		{
			VectorSubtract (c->origin, d, p);
			if (ChimChunks_WindowCell (p, &cx, &cy, &held))
			{
				if (!held)
					continue;
			}
			else
			{
				float dx = p[0] - pl->v.origin[0], dy = p[1] - pl->v.origin[1];
				if (dx*dx + dy*dy > PLACED_NEAR*PLACED_NEAR)
					continue;
			}
		}
		if (AliveWithRef ((float)key, NULL))
			continue;
		for (k = 0 ; k < nfailed && failed[k] != key ; k++)
			;
		if (k < nfailed)
			continue;
		if (spawn (key))
			placed_spawns++;
		else
		{
			placed_refused++;
			if (nfailed < PLACED_FAILED)
				failed[nfailed++] = key;
		}
		/* the spawn may have made rows (its levelled pick, its record): find this one again */
		for (k = 0 ; k < nchanges && changes[k].key != key ; k++)
			;
		i = k;
	}
}

void AW_ActorsPlacedStatus (void)
{
	int lo = 0, hi = nchanges, i, rows = 0, dead = 0, alive = 0;
	while (lo < hi)
	{
		int mid = (lo + hi) / 2;
		if (changes[mid].key < AW_ACTORS_PLACED)
			lo = mid + 1;
		else
			hi = mid;
	}
	for (i = lo ; i < nchanges && changes[i].key <= (AW_ACTORS_PLACED | 0xFFFFF) ; i++)
	{
		if (!changes[i].moved && !changes[i].dead)
			continue;
		rows++;
		dead += changes[i].dead;
		alive += AliveWithRef ((float)changes[i].key, NULL);
	}
	Con_Printf ("placed actors: %d kept (%d dead, %d here now); spawned again %lu, refused %lu\n", rows, dead, alive,
		placed_spawns, placed_refused);
}

/* A fallen fighter whose combat slot goes to a new fighter (aw_combat.c, COMBAT-PACK-SLOTS-57): its death into the
 * change list now, as Capture would record it when it leaves, so it does not come back alive. */
extern void (*aw_combat_actor_died)(struct edict_s *e);
static void Died (edict_t *e)
{
	change_t *c = Change (RefOf (e), 1);
	if (c)
	{
		if (!c->dead)
			c->died = GameHours () > 0 ? GameHours () : 0;		/* slice 7: the time of death */
		c->dead = 1;
	}
}

/* GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: a fight that starts before an actor's first think runs that think first
 * (aw_combat.c AW_CombatEngage, which then holds the actor's think until the fight ends). world.qc aw_npc spawns it with
 * no box and not solid; aw_npc_floor, its first think a tenth of a second later, sets it on the floor, gives it its box
 * (pr_cmds.c SetMinMaxSize: a creature's own clip) and makes it solid. Before, an actor engaged in that tenth of a second
 * fought the whole fight with no box: every shot passed through it (the stats gym's partner put back after a kill,
 * engaged the next frame). Run as SV_RunThink runs a think (sv_phys.c); the QuakeC state of a caller is kept. */
extern void (*aw_combat_actor_stand)(struct edict_s *e);
static void Stand (edict_t *e)
{
	dfunction_t *first;
	int self, other;
	float when;
	if (!e || e->free || e->v.solid != SOLID_NOT || e->v.nextthink <= 0 || !e->v.think)
		return;
	first = ED_FindFunction ("aw_npc_floor");
	if (!first || e->v.think != first - pr_functions)
		return;		/* not an actor waiting for its first think */
	self = pr_global_struct->self;
	other = pr_global_struct->other;
	when = pr_global_struct->time;
	e->v.nextthink = 0;
	pr_global_struct->time = sv.time;
	pr_global_struct->self = EDICT_TO_PROG(e);
	pr_global_struct->other = EDICT_TO_PROG(sv.edicts);
	PR_ExecuteProgram (e->v.think);
	pr_global_struct->self = self;
	pr_global_struct->other = other;
	pr_global_struct->time = when;
}

/* dbg savecheck's levelled part (aw_savecmd.c; LOAD-JOINS-READ-OLD-LIST-REROLL-75): the levelled creature points that
 * give a creature at this place now, as pairs of the point's reference and the creature's record hash (its base's id
 * hash, as the queue keeps it for MWSCRIPT-UNPLACED-ATTACH-62), sorted by reference, each once: queued for its spawn,
 * kept while a script has it disabled, or standing (an actor whose row holds a creature's pick, a body too). *PAIRS
 * (two numbers a point) is the caller's to free (NULL when none); the count of points, -1 no memory; *QUEUED and
 * *STANDING count each kind. A save and its load at the same place give the same pairs (the load's joins roll nothing
 * again, JoinList). Declared by its caller, not in aw_actors.h (the CHIM world stage keys that header). */
static int PairOrder (const void *a, const void *b)
{
	uint32_t x = ((const uint32_t *)a)[0], y = ((const uint32_t *)b)[0];
	return x < y ? -1 : x > y;
}
static unsigned PickHash (unsigned pick)
{
	chim_actor_base_t b;
	if (pick < 2 || !TableLoad () || pick - 2 >= table.head.bases ||
		!ChimActors_Base (table.bases + (pick-2)*CHIM_ACTOR_BASE_BYTES, &table.head, &b))
		return 0;
	return b.hash;
}
static int LevelledPair (uint32_t *p, int n, const pending_t *q)
{
	p[2*n] = q->rec.key;
	p[2*n+1] = q->levelled;
	return n + 1;
}
int AW_ActorsLevelledHere (uint32_t **pairs, int *queued, int *standing);
int AW_ActorsLevelledHere (uint32_t **pairs, int *queued, int *standing)
{
	uint32_t *p;
	int i, n = 0, k = 0, edicts = sv.active ? sv.num_edicts : 0;
	*pairs = NULL;
	*queued = *standing = 0;
	if (!(p = (uint32_t *)AW_TryMalloc (sizeof(uint32_t) * 2 * (unsigned long)(npending + nwaitq + edicts + 1))))
		return -1;
	for (i=0 ; i<npending ; i++)
		if (pending[i].levelled)
			n = LevelledPair (p, n, &pending[i]), (*queued)++;
	for (i=0 ; i<nwaitq ; i++)
		if (waitq[i].levelled)
			n = LevelledPair (p, n, &waitq[i]), (*queued)++;
	for (i=1 ; i<edicts ; i++)
	{
		edict_t *e = EDICT_NUM(i);
		change_t *c;
		if (!IsActor (e) || !(c = Change (RefOf (e), 0)) || c->pick < 2)
			continue;
		p[2*n] = c->key;
		p[2*n+1] = PickHash (c->pick);
		n++;
		(*standing)++;
	}
	qsort (p, (size_t)n, sizeof(uint32_t) * 2, PairOrder);
	for (i=0 ; i<n ; i++)
		if (!k || p[2*(k-1)] != p[2*i])
		{
			p[2*k] = p[2*i];
			p[2*k+1] = p[2*i+1];
			k++;
		}
	if (!k)
		free (p);
	else
		*pairs = p;
	return k;
}

void AW_ActorsInit (void)
{
	aw_combat_actor_died = Died;
	aw_combat_actor_stand = Stand;
	aw_save_changes_export = SaveExport;
	aw_save_changes_import = SaveImport;
	aw_save_actor_leave = AW_ActorsCapture;	/* a place unloaded: every NPC and creature on the list as it stands */
	chim_actors_join = Join;
	chim_actors_leave = Leave;
	chim_actors_tick = Tick;
	chim_actors_cmd = Command;		/* "chim actors ...": no command or cvar of its own (the resident registry budget) */
	aw_levelled_entity = LevelledEntity;	/* a room map's levelled creatures (pr_edict.c ED_LoadFromFile) */
	aw_actor_enabled = Enabled;		/* a script's Enable spawns a kept actor at once (SCRIPTED-EVENT-FALLING-MAGE-61) */
}
