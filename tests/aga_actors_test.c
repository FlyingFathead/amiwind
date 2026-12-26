/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_actors.c (the type 1 window's actors, EXPERIMENTAL, "chim crossing 1") with small stubs: the spawn queue and
 * its per-tick budget, the warm step's order (model, voice, spawn, then the client's new sounds one per tick), the
 * client lists keeping mover models lazy, actor-table queue entries (record placement, reference id, instance
 * scale on the entity) and the levelled roll (the same pick for the same seed, kept for a later join).
 *
 * usage: check MODE TABLE FRAME SEED FRAME2
 *   MODE queue | warm | lazy | table | roll | save | home | homejoin | samemap | arrivalroom   (roll prints its picks;
 *   the Python side compares two runs; save: the change list through a save's export and a load's import; home: the
 *   home map's own actors; homejoin: a new map's home cell joins its levelled points, the old map's queue dropped;
 *   samemap: the same map spawned again, by a reload and by a save's load, joins again; arrivalroom: an arrival in a
 *   town map applies its residents' moved rows and reads nothing of the map text past the worldspawn; full: a full
 *   entity table refuses an actor's spawn and the session goes on)
 * The engine pieces it stands in for: the edicts and their QuakeC fields (GetEdictFieldValue), ED_ParseEdict (the
 * "key" "value" pairs this module reads), the spawn function (PR_ExecuteProgram: precaches the model, the voice, a
 * footstep sound of the animation layout and, for models named "*_mover.mdl", a mover model by name only, as
 * aw_anim.c does), the model and sound caches (each first load logged), the file system (the frame map and the actor
 * table are real files).
 */
#include "quakedef.h"
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#include "aw_actors.h"
#include "aw_character.h"
#include "aw_save.h"
#include "aw_state.h"
#include "aw_ledger.h"

server_t sv;
server_static_t svs;
client_state_t cl;
aw_character_t aw_character;
char com_token[1024];
static globalvars_t globals;
globalvars_t *pr_global_struct = &globals;
static dfunction_t functions[3];		/* aw_npc, aw_creature, aw_npc_floor (the first think) */
dfunction_t *pr_functions = functions;
static dprograms_t programs;
dprograms_t *progs = &programs;
static char strings[1 << 16];
char *pr_strings = strings;
static int nstrings = 1;
void (*chim_actors_join)(int cx, int cy, const char *map, const float *offset);
void (*chim_actors_leave)(int cx, int cy);
void (*chim_actors_tick)(void);
void (*chim_actors_cmd)(void);
/* the save's hooks (aw_save_codec.c) and the game clock's state (aw_state.c): this module fills and reads them */
int (*aw_save_changes_export)(aw_changes_t *changes);
void (*aw_save_changes_import)(const aw_changes_t *changes);
aw_state_t aw_state;
/* the game clock (amiwind:clock:*): stopped (0) unless a check sets test_hours (ACTOR-RESPAWN-CORPSE-RULES-66) */
static long test_hours;
int32_t AW_StateGet (const aw_state_t *state, int kind, const char *id)
{
	if (!test_hours)
		return 0;
	if (!strcmp (id, "amiwind:clock:ready"))
		return 1;
	if (!strcmp (id, "amiwind:clock:days"))
		return (int32_t)(test_hours / 24);
	if (!strcmp (id, "amiwind:clock:ms"))
		return (int32_t)((test_hours % 24) * 3600000L);
	return 0;
}
uint32_t AW_SaveChangeKey (uint32_t reference)
{
	return reference >= 0x800000U && reference <= 0xffffffU ? AW_CHANGE_BUILDER | (reference - 0x800000U) : reference;
}
/* the codec's list of change entries (aw_save_codec.c, SAVE-CHANGE-ENTRIES-FIXED-TABLES-72), the same rules: grown from
 * the heap up to AW_SAVE_CHANGES_MAX */
aw_change_t *AW_SaveChangeAdd (aw_changes_t *c, uint32_t key)
{
	aw_change_t *e;
	if (!c || c->count >= AW_SAVE_CHANGES_MAX)
		return NULL;
	if (c->count >= c->capacity)
	{
		int grown = c->capacity > 0 ? c->capacity * 2 : 16;
		aw_change_t *more;
		if (grown > AW_SAVE_CHANGES_MAX)
			grown = AW_SAVE_CHANGES_MAX;
		if (!(more = (aw_change_t *)realloc (c->entry, sizeof(aw_change_t) * (size_t)grown)))
			return NULL;
		c->entry = more;
		c->capacity = grown;
	}
	e = &c->entry[c->count++];
	memset (e, 0, sizeof(*e));
	e->key = key;
	return e;
}
void AW_SaveChangesClear (aw_changes_t *c)
{
	if (!c)
		return;
	free (c->entry);
	c->entry = NULL;
	c->count = c->capacity = 0;
}
void Q_strncpy (char *dest, char *src, int count) {strncpy (dest, src, count); if (count > 0) dest[count-1] = 0;}

/* ---- events: every first-time load and every spawn, in order */
static char events[256][96];
static int nevents;
static void event (const char *what, const char *name)
{
	assert (nevents < 256);
	snprintf (events[nevents++], sizeof(events[0]), "%s %s", what, name);
}

/* ---- edicts with their QuakeC fields */
#define EDICTS MAX_EDICTS		/* the engine's table, so a check can fill it (ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77) */
#define FIELDS 12
static edict_t ents[EDICTS];
static struct {char name[24]; eval_t v[3];} fields[EDICTS][FIELDS];
edict_t *EDICT_NUM (int n) {assert (n >= 0 && n < EDICTS); return &ents[n];}
int NUM_FOR_EDICT (edict_t *e) {return (int)(e - ents);}
eval_t *GetEdictFieldValue (edict_t *e, char *name)
{
	int n = (int)(e - ents), i;
	static const char *known[] = {"aw_ref", "aw_ground_baked", "aw_ground_valid", "aw_scale", "aw_source_id", "aw_voice"};
	for (i=0 ; i<(int)(sizeof(known)/sizeof(known[0])) ; i++)
		if (!strcmp (name, known[i]))
			break;
	if (i == (int)(sizeof(known)/sizeof(known[0])))
		return NULL;
	if (!fields[n][i].name[0])
		strcpy (fields[n][i].name, name);
	return fields[n][i].v;
}
static string_t NewString (const char *s)
{
	int at = nstrings;
	assert (nstrings + (int)strlen (s) + 1 < (int)sizeof(strings));
	strcpy (strings + at, s);
	nstrings += (int)strlen (s) + 1;
	return at;
}
edict_t *ED_Alloc (void)
{
	int i;
	for (i=2 ; i<EDICTS ; i++)		/* 0 world, 1 the player */
		if (i >= sv.num_edicts || ents[i].free)
		{
			memset (&ents[i], 0, sizeof(ents[i]));
			memset (fields[i], 0, sizeof(fields[i]));
			if (i >= sv.num_edicts)
				sv.num_edicts = i + 1;
			return &ents[i];
		}
	assert (0);
	return NULL;
}
void ED_Free (edict_t *e) {e->free = true;}
char *ED_ParseEdict (char *data, edict_t *ent)
{
	char key[64], value[256];
	eval_t *v;
	for (;;)
	{
		char *s = strchr (data, '"'), *e;
		if (!s || (strchr (data, '}') && strchr (data, '}') < s))
			break;
		e = strchr (s + 1, '"');
		memcpy (key, s + 1, e - s - 1);
		key[e - s - 1] = 0;
		s = strchr (e + 1, '"');
		e = strchr (s + 1, '"');
		memcpy (value, s + 1, e - s - 1);
		value[e - s - 1] = 0;
		data = e + 1;
		if (!strcmp (key, "classname"))
			ent->v.classname = NewString (value);
		else if (!strcmp (key, "model"))
			ent->v.model = NewString (value);
		else if (!strcmp (key, "netname"))
			ent->v.netname = NewString (value);
		else if (!strcmp (key, "origin"))
			sscanf (value, "%f %f %f", &ent->v.origin[0], &ent->v.origin[1], &ent->v.origin[2]);
		else if (!strcmp (key, "aw_ref") && (v = GetEdictFieldValue (ent, "aw_ref")) != NULL)
			v->_float = (float)atof (value);
		else if (!strcmp (key, "aw_voice") && (v = GetEdictFieldValue (ent, "aw_voice")) != NULL)
			v->string = NewString (value);
	}
	return strchr (data, '}') ? strchr (data, '}') + 1 : data;
}
dfunction_t *ED_FindFunction (char *name)
{
	return !strcmp (name, "aw_npc") ? &functions[0] : !strcmp (name, "aw_creature") ? &functions[1] :
		!strcmp (name, "aw_npc_floor") ? &functions[2] : NULL;
}

/* ---- the model and sound caches */
#define MODELS 32
static model_t models[MODELS];
static int nmodels;
static int cached[MODELS];
model_t *Mod_FindName (char *name)
{
	int i;
	for (i=0 ; i<nmodels ; i++)
		if (!strcmp (models[i].name, name))
			return &models[i];
	assert (nmodels < MODELS);
	strcpy (models[nmodels].name, name);
	models[nmodels].needload = 1;		/* NL_NEEDS_LOADED */
	models[nmodels].type = mod_alias;
	return &models[nmodels++];
}
model_t *Mod_ForName (char *name, qboolean crash)
{
	model_t *m = Mod_FindName (name);
	if (m->needload || !m->cache.data)
	{
		event ("load model", name);
		m->needload = 0;
		m->cache.data = &cached[m - models];
	}
	return m;
}
void *Cache_Check (cache_user_t *c) {return c->data;}
#define SOUNDS 32
static sfx_t sounds[SOUNDS];
static int nsounds, sound_cached[SOUNDS];
sfx_t *S_FindName (char *name)
{
	int i;
	for (i=0 ; i<nsounds ; i++)
		if (!strcmp (sounds[i].name, name))
			return &sounds[i];
	assert (nsounds < SOUNDS);
	strcpy (sounds[nsounds].name, name);
	return &sounds[nsounds++];
}
sfx_t *S_PrecacheSound (char *name)
{
	sfx_t *s = S_FindName (name);
	if (!s->cache.data)
	{
		event ("load sound", name);
		s->cache.data = &sound_cached[s - sounds];
	}
	return s;
}
static void flush_caches (void)
{
	int i;
	for (i=0 ; i<nmodels ; i++)
		models[i].cache.data = NULL;
	for (i=0 ; i<nsounds ; i++)
		sounds[i].cache.data = NULL;
}

/* ---- the spawn function (QuakeC aw_npc/aw_creature, world.qc) as far as this module sees it */
static int precache_model (const char *name, int lazy)
{
	int i;
	for (i=1 ; i<MAX_MODELS && sv.model_precache[i] ; i++)
		if (!strcmp (sv.model_precache[i], name))
			return i;
	sv.model_precache[i] = pr_strings + NewString (name);
	sv.models[i] = lazy ? Mod_FindName (sv.model_precache[i]) : Mod_ForName (sv.model_precache[i], true);
	return i;
}
static void precache_sound (const char *name)
{
	int i;
	for (i=1 ; i<MAX_SOUNDS && sv.sound_precache[i] ; i++)
		if (!strcmp (sv.sound_precache[i], name))
			return;
	sv.sound_precache[i] = pr_strings + NewString (name);
}
static int floor_thinks;
void PR_ExecuteProgram (func_t fnum)
{
	edict_t *e = PROG_TO_EDICT(pr_global_struct->self);
	const char *model = pr_strings + e->v.model;
	eval_t *voice = GetEdictFieldValue (e, "aw_voice");
	char step[96], mover[96];
	if (fnum == 2)
	{
		/* world.qc aw_npc_floor, as an actor's first think runs: on the floor, its box, solid; then its idle */
		assert (pr_global_struct->other == EDICT_TO_PROG(sv.edicts) && pr_global_struct->time == (float)sv.time);
		e->v.solid = SOLID_SLIDEBOX;
		e->v.maxs[2] = 33.25f;
		e->v.think = 9;		/* aw_npc_idle */
		e->v.nextthink = pr_global_struct->time + 0.5f;
		floor_thinks++;
		return;
	}
	assert (sv.state == ss_loading);	/* precache only in a spawn function */
	e->v.modelindex = (float)precache_model (model, 0);
	if (voice && voice->string)
	{
		precache_sound (pr_strings + voice->string);
		S_PrecacheSound (pr_strings + voice->string);	/* the server's precache loads it (snd_dma.c) */
	}
	snprintf (step, sizeof(step), "step/%s.wav", model + 6);	/* the layout's footstep */
	precache_sound (step);
	if (strstr (model, "_mover"))
	{
		snprintf (mover, sizeof(mover), "progs/worn_%s", model + 6);	/* registered by name, loaded while worn */
		precache_model (mover, 1);
	}
	event ("spawn", model);
}
int AW_AnimLazy (const char *name) {return strstr (name, "worn_") != NULL;}

/* ---- the rest of the engine */
static const char *table_path, *frame_path, *frame2_path;
int COM_FOpenFile (char *path, FILE **file)
{
	const char *p = !strcmp (path, "maps/chim-actors.cca") ? table_path : strstr (path, "frame2") ? frame2_path : frame_path;
	long n;
	*file = p ? fopen (p, "rb") : NULL;
	if (!*file)
		return -1;
	fseek (*file, 0, SEEK_END);
	n = ftell (*file);
	fseek (*file, 0, SEEK_SET);
	return (int)n;
}
char *COM_Parse (char *data)
{
	while (data && *data && (*data == ' ' || *data == '\n' || *data == '\t' || *data == '\r'))
		data++;
	if (!data || !*data)
		return NULL;
	com_token[0] = *data;
	com_token[1] = 0;
	return data + 1;
}
void AW_MapPath (const char *name, char *out, int size) {snprintf (out, size, "maps/%s.chim", name);}
static double now;
double Sys_FloatTime (void) {return now += 0.0001;}
void Con_Printf (char *fmt, ...)
{
	va_list ap;
	va_start (ap, fmt);
	vprintf (fmt, ap);
	va_end (ap);
}
static char *argv_[6];
static int argc_;
int Cmd_Argc (void) {return argc_;}
char *Cmd_Argv (int i) {return i < argc_ ? argv_[i] : "";}
static void command (const char *a, const char *b)
{
	argv_[0] = "chim"; argv_[1] = "actors"; argv_[2] = (char *)a; argv_[3] = (char *)b;
	argc_ = b ? 4 : 3;
	chim_actors_cmd ();
}
void SV_LinkEdict (edict_t *e, qboolean touch) {}
float Q_atof (char *str) {return (float)atof (str);}	/* common.c; the Amiga build avoids strtod, a host test may not */
void Sys_Error (char *error, ...) {va_list ap; va_start (ap, error); vprintf (error, ap); va_end (ap); abort ();}
void AW_AnimPrep (edict_t *e) {}
void AW_ItemsPrep (edict_t *e) {}
int AW_CompanionEdict (edict_t *e) {return 0;}
/* combat: the reference DEAD_REF counts as killed (slot state 2) */
static float dead_ref;
static int is_laid (float ref);
static int on_map (float ref);
int AW_CombatSlotState (edict_t *e, float *health)
{
	eval_t *v = GetEdictFieldValue (e, "aw_ref");
	return v && ((dead_ref && v->_float == dead_ref) || is_laid (v->_float)) ? 2 : 0;
}
/* ACTOR-DEAD-RESPAWN-INTERIOR-65: the bodies laid down (AW_CombatTestEngage with DEAD), as the combat slots hold them;
 * the scene's set-up empties them (AW_CombatSceneSpawn: combat_scene_reset) */
static float laid[8];
static int nlaid;
int AW_CombatTestEngage (edict_t *e, int dead)
{
	eval_t *v = GetEdictFieldValue (e, "aw_ref");
	if (!dead || !v || nlaid == 8)
		return 0;
	laid[nlaid++] = v->_float;
	return 1;
}
/* a saved death laid down again (OUTDOOR-DEAD-BODY-GONE-66): the same corpse, counted apart */
static int nlay_saved;
int AW_CombatLayCorpse (edict_t *e) {nlay_saved++; return AW_CombatTestEngage (e, 1);}
static void combat_scene_reset (void) {nlaid = 0;}
static int is_laid (float ref)
{
	int i;
	for (i=0 ; i<nlaid ; i++)
		if (laid[i] == ref)
			return 1;
	return 0;
}
int AW_CombatSetHealth (edict_t *e, float health) {return 0;}
void AW_CombatForget (edict_t *e) {}
void AW_CompanionKillMode (void) {}
void AW_CompanionKillCrime (void) {}	/* dbg kill crime (CRIME-59) */
void AW_CompanionDespawnMode (void) {}	/* dbg despawn (DBG-SPAWN-MENU-67) */
void AW_SpawnCommand (const char *id, const char *how) {(void)id; (void)how;}
void AW_MwscriptDespawnAll (void) {}
/* the town seam test (seam_case): a town map has no window; the window's home cell (the session's origin) may be
 * another than 0 0 */
static int seam_town_map, seam_home[2];
int ChimChunks_OriginCell (int *cx, int *cy) {*cx = seam_home[0]; *cy = seam_home[1]; return 1;}
/* the residents' recipe tables (aw_npc_parts.c, BUILD-NPC-RECIPES-PER-CELL-59): in with a join, out with a leave */
static int parts_cells_in, parts_cells_out, parts_rooms;
void AW_NpcPartsCell (int cx, int cy, int in) {if (in) parts_cells_in++; else parts_cells_out++;}
void AW_NpcPartsRoom (const char *map) {parts_rooms++;}
/* The window's cell of a position: here the cell the test says is leaving (every actor stands in it), held by the
 * window (a tick releases nobody). */
static int leaving_cx, leaving_cy;
/* grid mode (the home frame test): the cell of a position around home cell 0 0, held when listed in HELD_CELLS */
static int grid_mode, held_cells[4][2], nheld;
int ChimChunks_WindowCell (const vec3_t origin, int *cx, int *cy, int *held)
{
	if (seam_town_map)
		return 0;				/* a town map: no window */
	if (grid_mode)
	{
		int k;
		*cx = seam_home[0] + (int)floor ((origin[0] + 1024) / 2048);
		*cy = seam_home[1] + (int)floor ((origin[1] + 1024) / 2048);
		for (*held=0, k=0 ; k<nheld ; k++)
			*held |= held_cells[k][0] == *cx && held_cells[k][1] == *cy;
		return 1;
	}
	*cx = leaving_cx;
	*cy = leaving_cy;
	*held = 1;
	return 1;
}

/* ---- checks */
static int count (const char *what)
{
	int i, n = 0;
	for (i=0 ; i<nevents ; i++)
		n += !strncmp (events[i], what, strlen (what));
	return n;
}
static int index_of (const char *ev)
{
	int i;
	for (i=0 ; i<nevents ; i++)
		if (!strcmp (events[i], ev))
			return i;
	return -1;
}
static int actors_alive (void)
{
	int i, n = 0;
	for (i=2 ; i<sv.num_edicts ; i++)
		n += !ents[i].free && ents[i].v.classname;
	return n;
}
static void reset_level (void)
{
	int i;
	memset (sv.model_precache, 0, sizeof(sv.model_precache));
	memset (sv.sound_precache, 0, sizeof(sv.sound_precache));
	memset (cl.model_precache, 0, sizeof(cl.model_precache));
	memset (cl.sound_precache, 0, sizeof(cl.sound_precache));
	for (i=2 ; i<sv.num_edicts ; i++)
		ents[i].free = true;
	nevents = 0;
}

static void queue_and_budget (void)
{
	static const float none[2] = {0, 0}, east[2] = {1024, 0};
	int ticks;
	/* budget 1 (the default): the frame's three actors one per tick, the nearest to the player first */
	chim_actors_join (0, 0, "frame", none);
	assert (actors_alive () == 0);			/* a join only queues */
	chim_actors_tick ();
	assert (actors_alive () == 1 && count ("spawn") == 1);
	assert (!strcmp (events[index_of ("spawn progs/a_near.mdl")], "spawn progs/a_near.mdl"));
	assert (index_of ("spawn progs/a_near.mdl") >= 0 && index_of ("spawn progs/a_far_mover.mdl") < 0);
	chim_actors_tick ();
	chim_actors_tick ();
	assert (actors_alive () == 3 && count ("spawn") == 3);
	assert (index_of ("spawn progs/a_far_mover.mdl") > index_of ("spawn progs/a_mid.mdl"));
	/* the same frame joining again: alive actors are not spawned twice */
	chim_actors_join (0, 0, "frame", none);
	for (ticks=0 ; ticks<4 ; ticks++)
		chim_actors_tick ();
	assert (actors_alive () == 3 && count ("spawn") == 3);
	/* budget 0 (all at once): the next frame's three actors in one tick, moved by the frame's offset */
	command ("budget", "0");
	chim_actors_join (1, 0, "frame2", east);
	chim_actors_tick ();
	assert (actors_alive () == 6 && count ("spawn") == 6);
	assert (ents[sv.num_edicts - 1].v.origin[0] >= 1024);
	command ("budget", "1");
	assert (parts_cells_in >= 3 && parts_rooms >= 0);	/* every join brings its cell's recipe table in */
	puts ("queue and budget passed");
}

/* Object state (v0.0.51): a script's Disable keeps an actor of the window from spawning; since v0.0.62 the Enable
 * spawns it on the next tick, its cell still in the window (SCRIPTED-EVENT-FALLING-MAGE-61), and a later join of the
 * same cell does not spawn it twice (aw_mwhost.c sets aw_actor_disabled and calls aw_actor_enabled in the engine). */
static unsigned disabled_ref;
static int disabled_stub (unsigned reference)
{
	return reference == disabled_ref;
}
static void disabled_actor (void)
{
	static const float none[2] = {0, 0};
	reset_level ();
	command ("budget", "0");
	disabled_ref = 502;
	aw_actor_disabled = disabled_stub;
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	assert (actors_alive () == 2 && index_of ("spawn progs/a_mid.mdl") < 0);
	chim_actors_tick ();
	assert (actors_alive () == 2);			/* kept, not spawned, while disabled */
	aw_actor_enabled (999);				/* another reference's Enable: nothing */
	chim_actors_tick ();
	assert (actors_alive () == 2);
	disabled_ref = 0;			/* Enable: on the next tick, no join needed */
	assert (aw_actor_enabled != NULL);
	aw_actor_enabled (502);
	chim_actors_tick ();
	assert (actors_alive () == 3 && index_of ("spawn progs/a_mid.mdl") >= 0);
	chim_actors_join (0, 0, "frame", none);	/* the cell joining again: alive, not spawned twice */
	chim_actors_tick ();
	assert (actors_alive () == 3);
	/* disabled again and its cell left and joined: kept again; the Enable after the leave of its cell does nothing */
	reset_level ();
	disabled_ref = 502;
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	assert (actors_alive () == 2);
	chim_actors_leave (0, 0);
	disabled_ref = 0;
	aw_actor_enabled (502);
	chim_actors_tick ();
	assert (index_of ("spawn progs/a_mid.mdl") < 0);
	aw_actor_disabled = NULL;
	command ("budget", "1");
	puts ("disabled actor passed");
}

static void warm_order (int on)
{
	static const float none[2] = {0, 0};
	int ticks, spawn;
	reset_level ();
	flush_caches ();
	command ("warm", on ? "1" : "0");
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	if (on)
	{
		/* tick 1: the nearest actor's model only; tick 2: its voice only; tick 3: the spawn, its sounds wait */
		assert (nevents == 1 && !strcmp (events[0], "load model progs/a_near.mdl"));
		chim_actors_tick ();
		assert (nevents == 2 && !strcmp (events[1], "load sound npc/near.wav"));
		chim_actors_tick ();
		assert (nevents == 3 && !strcmp (events[2], "spawn progs/a_near.mdl"));
		assert (!cl.sound_precache[2]);		/* the footstep reaches the client on a later tick */
		chim_actors_tick ();					/* the voice joins the client list (already loaded) */
		assert (nevents == 3 && cl.sound_precache[1] && !cl.sound_precache[2]);
		chim_actors_tick ();
		assert (nevents == 4 && !strcmp (events[3], "load sound step/a_near.mdl.wav") && cl.sound_precache[2]);
	}
	else
	{
		/* one tick: the model, the voice, the spawn and the client's sounds together */
		spawn = index_of ("spawn progs/a_near.mdl");
		assert (spawn > 0 && index_of ("load model progs/a_near.mdl") < spawn &&
			index_of ("load sound npc/near.wav") < spawn && index_of ("load sound step/a_near.mdl.wav") > spawn);
	}
	for (ticks=0 ; ticks<16 ; ticks++)
		chim_actors_tick ();
	assert (actors_alive () == 3 && count ("spawn") == 3 && count ("load model") == 3);
	/* every actor's model was loaded before its spawn, in both modes */
	assert (index_of ("load model progs/a_far_mover.mdl") >= 0 &&
		index_of ("load model progs/a_far_mover.mdl") < index_of ("spawn progs/a_far_mover.mdl"));
	printf ("warm %d order passed\n", on);
}

static void lazy_movers (void)
{
	static const float none[2] = {0, 0};
	int i, worn = 0, plain = 0;
	reset_level ();
	flush_caches ();
	command ("warm", "0");
	chim_actors_join (0, 0, "frame", none);
	for (i=0 ; i<8 ; i++)
		chim_actors_tick ();
	for (i=1 ; i<MAX_MODELS && sv.model_precache[i] ; i++)
	{
		assert (cl.model_precache[i]);
		if (strstr (sv.model_precache[i], "worn_"))
		{
			assert (cl.model_precache[i]->needload);	/* named, not loaded (as CL_ParseServerInfo) */
			worn++;
		}
		else
		{
			assert (!cl.model_precache[i]->needload);
			plain++;
		}
	}
	assert (worn == 1 && plain == 3 && count ("load model progs/worn_") == 0);
	puts ("lazy mover models passed");
}

/* The actor table's cell 0 0 joined at an offset of 2048 units: print every spawned actor's id, placement, yaw,
 * model and instance scale (aw_scale); the Python side checks them against the table's records. */
static void table_entries (void)
{
	static const float east[2] = {2048, 0};
	int i;
	eval_t *v, *s;
	reset_level ();
	command ("table", "1");
	chim_actors_join (0, 0, "frame", east);
	for (i=0 ; i<16 ; i++)
		chim_actors_tick ();
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
		{
			s = GetEdictFieldValue (&ents[i], "aw_scale");
			printf ("table ref %.0f at %.3f %.3f %.3f yaw %.3f model %s scale %.4f\n", v->_float, ents[i].v.origin[0],
				ents[i].v.origin[1], ents[i].v.origin[2], ents[i].v.angles[1], pr_strings + ents[i].v.model,
				s && s->_float ? s->_float : 1.0f);
		}
}

/* The levelled references of cells 0 0 and 1 0 rolled with seed SEED: print the picks (key and model or "none") */
static void roll (unsigned seed)
{
	static const float none[2] = {0, 0}, east[2] = {1024, 0};
	char s[16];
	int i, pass;
	eval_t *v;
	reset_level ();
	command ("table", "1");
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	for (pass=0 ; pass<2 ; pass++)
	{
		chim_actors_join (0, 0, "frame", none);
		chim_actors_join (1, 0, "frame", east);
		for (i=0 ; i<16 ; i++)
			chim_actors_tick ();
		for (i=2 ; i<sv.num_edicts ; i++)
			if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL &&
				(v->_float == 11 || v->_float == 12 || v->_float == 21 || v->_float == 22))
				printf ("pick pass %d ref %.0f %s\n", pass, v->_float, pr_strings + ents[i].v.model);
		/* both cells leave (released to the change list: the player is far away, nothing keeps them), then join
		 * again: the picks kept in the change list */
		ents[1].v.origin[0] = 100000;
		chim_actors_leave (0, 0);	/* the stub puts every actor in cell 0 0 */
		ents[1].v.origin[0] = 0;
		for (i=2 ; i<sv.num_edicts ; i++)
			if (!ents[i].free && ents[i].v.classname)
				printf ("left alive %s at %.1f %.1f\n", pr_strings + ents[i].v.model, ents[i].v.origin[0], ents[i].v.origin[1]);
		assert (actors_alive () == 0);
	}
}

/* The change list through a save: the frame's actors leave (one killed, one moved), the session's changes are
 * exported (aw_save_changes_export), forgotten (chim actors clear) and imported again (as a load); the frame joining
 * again spawns the living ones where they were left and not the dead one. */
static void save_round_trip (void)
{
	static const float none[2] = {0, 0};
	static aw_changes_t saved;
	int i, n, pass, found = 0;
	eval_t *v;
	reset_level ();
	command ("budget", "0");
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	assert (actors_alive () == 3);
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL && v->_float == 502)
			ents[i].v.origin[1] = 333;			/* a_mid walked */
	dead_ref = 501;							/* a_near was killed */
	ents[1].v.origin[0] = 100000;
	chim_actors_leave (0, 0);
	assert (parts_cells_out > 0);		/* the leaving cell's recipe table goes with it */
	ents[1].v.origin[0] = 0;
	dead_ref = 0;
	assert (actors_alive () == 0);
	assert (aw_save_changes_export && aw_save_changes_import);
	/* CELL-CHANGES-59 slice 6: the three let go are rows of the world change list (one killed where it fell, one
	 * moved), not entries of the save's own list (only actors alive at the save go there) */
	assert (aw_ledger.actor_count == 3);
	for (i=0 ; i<aw_ledger.actor_count ; i++)
	{
		assert (aw_ledger.actor[i].moved);
		assert (!aw_ledger.actor[i].dead == (aw_ledger.actor[i].key != 501));
	}
	n = aw_save_changes_export (&saved);
	assert (n == 0 && saved.count == 0);
	for (pass=0 ; pass<2 ; pass++)
	{
		/* pass 0: a save of this engine (the list in its sixth form); pass 1: a save made before slice 6, whose
		 * three actor entries are migrated onto the list at the load */
		static aw_ledger_t loaded;
		static unsigned char bytes[65536];
		int k;
		AW_LedgerClear (&loaded);
		if (!pass)
		{
			k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
			assert (k > 0 && !memcmp (bytes, "AWL6", 4) && AW_LedgerDecode (bytes, k, &loaded));
			saved.count = 0;
		}
		else
		{
			saved.count = 0;
			for (i=0 ; i<aw_ledger.actor_count ; i++)
			{
				aw_change_t *e = AW_SaveChangeAdd (&saved, aw_ledger.actor[i].key);
				assert (e);
				e->flags = AW_CHANGE_MOVED | (aw_ledger.actor[i].dead ? AW_CHANGE_DEAD : 0);
				memcpy (e->position, aw_ledger.actor[i].origin, sizeof(e->position));
				e->health = aw_ledger.actor[i].health;
			}
		}
		saved.ledger = &loaded;
		command ("clear", NULL);
		assert (aw_ledger.actor_count == 0);
		aw_save_changes_import (&saved);
		AW_LedgerMove (&aw_ledger, &loaded);		/* as aw_save.c: the save's list is the session's */
		assert (aw_ledger.actor_count == 3);
		chim_actors_join (0, 0, "frame", none);
		chim_actors_tick ();
		/* OUTDOOR-DEAD-BODY-GONE-66: the killed one is back as its body, laid down where it fell (the clock stopped:
		 * its clear delay has not passed) */
		assert (actors_alive () == 3 && on_map (501) && is_laid (501));
		found = 0;
		for (i=2 ; i<sv.num_edicts ; i++)
			if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
			{
				if (v->_float == 502)
				{
					assert (fabs (ents[i].v.origin[1] - 333) < 0.01f);
					found++;
				}
			}
		assert (found == 1);
		/* leave again so the next pass starts from the rows alone */
		ents[1].v.origin[0] = 100000;
		chim_actors_leave (0, 0);
		ents[1].v.origin[0] = 0;
		assert (actors_alive () == 0 && aw_ledger.actor_count == 3);
	}
	saved.ledger = NULL;
	command ("budget", "1");
	puts ("save round trip passed");
}

/* A town frame's own residents (spawned by its map, not by a join) in a cell beside the home cell: kept while the
 * home frame is in the window, kept while their own cell's frame is, released when neither is
 * (CHIM-ACTORS-TOWN-RETURN-EMPTY-47: they were released at once as "left the window"). */
static edict_t *map_actor (const char *text)
{
	edict_t *e = ED_Alloc ();
	ED_ParseEdict ((char *)text, e);
	return e;
}
static void home_frame (void)
{
	edict_t *near, *beside;
	int i;
	reset_level ();
	grid_mode = 1;
	nheld = 1;
	held_cells[0][0] = held_cells[0][1] = 0;				/* the window holds the home frame only */
	strcpy (sv.name, "town");
	near = map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_near.mdl\" \"origin\" \"100 0 0\" \"aw_ref\" \"601\" }");
	beside = map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_mid.mdl\" \"origin\" \"3000 0 0\" \"aw_ref\" \"602\" }");
	for (i=0 ; i<30 ; i++)
		chim_actors_tick ();
	assert (!near->free && !beside->free);		/* cell 1 0 is not held, the home frame that spawned it is */
	/* cell 1 0's frame joins; the home frame leaves with the player far away: the home cell's resident goes, the
	 * one standing in the held cell stays */
	nheld = 2;
	held_cells[1][0] = 1;
	held_cells[1][1] = 0;
	ents[1].v.origin[0] = 100000;
	chim_actors_leave (0, 0);
	held_cells[0][0] = 1;
	nheld = 1;
	assert (near->free && !beside->free);
	for (i=0 ; i<30 ; i++)
		chim_actors_tick ();
	assert (!beside->free);
	/* its own cell leaves too: released */
	chim_actors_leave (1, 0);
	nheld = 0;
	assert (beside->free);
	ents[1].v.origin[0] = 0;
	grid_mode = 0;
	sv.name[0] = 0;
	puts ("home frame actors passed");
}

/* A room's levelled creatures (CREATURE-ROOM-LEVELLED-54): an "aw_levelled" entity of the room map (aw_ref, sounds =
 * the list's index) handed over as ED_LoadFromFile does: rolled on every list of the table at levels 1 and 30, the
 * picked creature spawned at the entity's place with its reference; the room loaded again gives the same creature.
 * Prints "room LIST LEVEL REF MODEL|none X Y". */
void (*aw_levelled_entity)(edict_t *ent);
static void room_levelled (void)
{
	int list, level, pass, i;
	reset_level ();
	assert (aw_levelled_entity);
	for (level=1 ; level<=30 ; level+=29)
	{
		aw_character.valid = 1;
		aw_character.level = level;
		command ("clear", NULL);
		for (list=0 ; list<4 ; list++)
		{
			char first[64] = "";
			for (pass=0 ; pass<2 ; pass++)
			{
				edict_t *e = ED_Alloc ();
				eval_t *v = GetEdictFieldValue (e, "aw_ref");
				int before = sv.num_edicts, found = 0;
				char got[64] = "none";
				e->v.classname = NewString ("aw_levelled");
				e->v.origin[0] = 10.0f * list;
				e->v.origin[1] = 7.0f;
				e->v.sounds = list;
				v->_float = 900 + list;
				aw_levelled_entity (e);
				ED_Free (e);
				for (i=2 ; i<sv.num_edicts ; i++)
					if (!ents[i].free && ents[i].v.classname && strcmp (pr_strings + ents[i].v.classname, "aw_levelled") &&
						(v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL && v->_float == 900 + list)
					{
						snprintf (got, sizeof(got), "%s", pr_strings + ents[i].v.model);
						assert (fabs (ents[i].v.origin[0] - 10.0f * list) < 0.01f && fabs (ents[i].v.origin[1] - 7.0f) < 0.01f);
						ents[i].free = true;		/* the room is left: its creature goes */
						found++;
					}
				assert (found <= 1);
				(void)before;
				if (!pass)
					snprintf (first, sizeof(first), "%s", got);
				else	/* loaded again: the kept creature; a point that gave nothing rolls again (LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71) */
					assert (!strcmp (first, "none") || !strcmp (first, got));
			}
			printf ("room %d %d %d %s\n", list, level, 900 + list, first);
		}
	}
	puts ("room levelled passed");
}

/* ACTOR-DEAD-RESPAWN-INTERIOR-65: the dead stay dead across an area change and a save. A town map's own residents
 * (701 killed in a fight, 702 killed by a script on its actor record only), a room entered and left, the town map
 * spawned again: its first window tick runs inside the player's scene set-up (not spawned yet), which then empties the
 * combat slots; after that both bodies lie dead, 703 lives. The same after a save of the change list and a load. */
static client_t *test_client;
extern int (*aw_actor_dead_record)(unsigned reference);
void AW_ActorsRoomTick (void);
void AW_ActorsServerReset (void);	/* aw_actors.c; sv_main.c SV_SpawnServer calls it (ACTOR-TABLE-SAME-MAP-RELOAD-67) */
static int record_dead_stub (unsigned reference) {return reference == 702;}
static void town_residents (void)
{
	reset_level ();
	strcpy (sv.name, "town");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_near.mdl\" \"origin\" \"100 0 0\" \"aw_ref\" \"701\" }");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_mid.mdl\" \"origin\" \"200 0 0\" \"aw_ref\" \"702\" }");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_far_mover.mdl\" \"origin\" \"300 0 0\" \"aw_ref\" \"703\" }");
}
static void scene_arrives (void)
{
	int i;
	test_client->spawned = false;		/* AW_SceneSpawn primes the ring: the first window tick of the map */
	chim_actors_tick ();
	combat_scene_reset ();				/* then AW_CombatSceneSpawn empties the slots */
	test_client->spawned = true;
	for (i=0 ; i<4 ; i++)
	{
		chim_actors_tick ();
		AW_ActorsRoomTick ();			/* every server frame (sv_phys.c), outdoors too */
	}
	assert (is_laid (701) && is_laid (702) && !is_laid (703));
}
static void dead_stay_dead (void)
{
	static model_t room;
	static aw_ledger_t loaded;
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	int i, k, pass;
	nlaid = 0;
	command ("clear", NULL);
	town_residents ();
	for (i=0 ; i<3 ; i++)
		chim_actors_tick ();
	dead_ref = 701;							/* killed in a fight */
	chim_actors_tick ();
	dead_ref = 0;
	aw_actor_dead_record = record_dead_stub;	/* 702: SetHealth 0 of a script, no fight */
	for (pass=0 ; pass<2 ; pass++)
	{
		/* a room: its map holds its cell number; its tick clears the town's map memory */
		reset_level ();
		strcpy (sv.name, "room");
		room.entities = "{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n";
		sv.worldmodel = &room;
		for (i=0 ; i<4 ; i++)
			AW_ActorsRoomTick ();
		sv.worldmodel = NULL;
		/* back out: the town map spawns its residents again */
		combat_scene_reset ();
		town_residents ();
		scene_arrives ();
	}
	/* a save of the change list and a load of it (the map spawned again by the load) */
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	AW_LedgerClear (&loaded);
	assert (k > 0 && AW_LedgerDecode (bytes, k, &loaded));
	saved.count = 0;
	saved.ledger = &loaded;
	command ("clear", NULL);
	assert (aw_ledger.actor_count == 0);
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &loaded);
	saved.ledger = NULL;
	combat_scene_reset ();
	town_residents ();
	scene_arrives ();
	for (i=0, k=0 ; i<aw_ledger.actor_count ; i++)
		k += aw_ledger.actor[i].dead;
	assert (k == 2);
	aw_actor_dead_record = NULL;
	sv.name[0] = 0;
	puts ("dead stay dead passed");
}

/* SAVE-LOAD-ACTOR-ROWS-GROW-75: a load holds what its save held, and a save at once after it writes the same rows and
 * entries. Seyda Neen's start in small: the town map's own residents (911 to 914, no row of the list: unchanged, 912
 * walked) alive at the save, two rows of the list (951 a levelled point that gave nothing, 952 an actor let go where it
 * stood), and the entry of an actor alive at the save that the load does not spawn (990, its cell not joined yet).
 * The save: the list's bytes and the save's entries. The load, in aw_save.c's order: the entries imported into the
 * decoded list, that list made the session's; the map spawns its residents again at the game data's places and the
 * scene is set up. Then each resident stands where it was saved, the list keeps its two rows and the entry no actor
 * took (3; before, the load kept every entry as a row: 7, and wrote them as rows), its bytes are the save's, and a save
 * at once writes the same five entries (none before). Prints "load rows: list N rows, entries A then B". */
static void town_seyda (void)
{
	reset_level ();
	strcpy (sv.name, "seyda");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_near.mdl\" \"origin\" \"100 0 0\" \"aw_ref\" \"911\" }");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_mid.mdl\" \"origin\" \"200 0 0\" \"aw_ref\" \"912\" }");
	map_actor ("\"classname\" \"aw_npc\" \"model\" \"progs/a_near.mdl\" \"origin\" \"300 0 0\" \"aw_ref\" \"913\" }");
	map_actor ("\"classname\" \"aw_creature\" \"model\" \"progs/a_mid.mdl\" \"origin\" \"400 0 0\" \"aw_ref\" \"914\" }");
}
static edict_t *by_ref (float ref)
{
	int i;
	eval_t *v;
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && ents[i].v.classname && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL && v->_float == ref)
			return &ents[i];
	return NULL;
}
static void scene_set_up (void)
{
	int i;
	test_client->spawned = false;		/* the scene set-up's first tick: the change list waits for the spawn */
	chim_actors_tick ();
	combat_scene_reset ();
	test_client->spawned = true;
	for (i=0 ; i<4 ; i++)
	{
		chim_actors_tick ();
		AW_ActorsRoomTick ();
	}
}
static int entry_order (const void *a, const void *b)
{
	uint32_t x = ((const aw_change_t *)a)->key, y = ((const aw_change_t *)b)->key;
	return x < y ? -1 : x > y;		/* the codec writes them sorted (aw_save_codec.c) */
}
static void load_rows (void)
{
	static aw_ledger_t loaded;
	static unsigned char first[65536], again[65536];
	static aw_changes_t saved, resaved;
	static aw_change_t at_save[16];
	static const float where[4][2] = {{100, 0}, {200, 77}, {300, 0}, {400, 0}};
	aw_ledger_actor_t *c;
	aw_change_t *e;
	edict_t *r;
	int i, k, k2, entries;
	nlaid = 0;
	command ("clear", NULL);
	town_seyda ();
	scene_set_up ();
	assert (aw_ledger.actor_count == 0);			/* the residents keep no row: unchanged, nothing to keep */
	by_ref (912)->v.origin[1] = 77;					/* 912 walked */
	assert ((c = AW_LedgerActor (&aw_ledger, 951, 1)) != NULL);
	c->pick = 1;									/* a levelled point that gave nothing */
	assert ((c = AW_LedgerActor (&aw_ledger, 952, 1)) != NULL);
	c->moved = 1;									/* let go where it stood */
	c->origin[0] = 5000; c->origin[1] = 6000; c->origin[2] = 10; c->health = 40;
	/* the save: the list's bytes, the entries of the actors alive now, and one alive whose cell the load does not join */
	k = AW_LedgerEncode (&aw_ledger, first, sizeof(first));
	assert (k > 0);
	assert (aw_save_changes_export (&saved) == 4 && saved.count == 4);
	assert ((e = AW_SaveChangeAdd (&saved, 990)) != NULL);
	e->flags = AW_CHANGE_MOVED;
	e->position[0] = 7000; e->position[1] = 7100; e->position[2] = 20; e->yaw = 45; e->health = 10;
	e->where = (int32_t)((3U << 16) | 3U);			/* its cell 3 3, as the save writes an outdoor place */
	entries = saved.count;
	memcpy (at_save, saved.entry, sizeof(aw_change_t) * (size_t)entries);
	qsort (at_save, (size_t)entries, sizeof(aw_change_t), entry_order);
	/* the load */
	AW_LedgerClear (&loaded);
	assert (AW_LedgerDecode (first, k, &loaded));
	saved.ledger = &loaded;
	command ("clear", NULL);
	assert (aw_ledger.actor_count == 0);
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &loaded);
	saved.ledger = NULL;
	AW_SaveChangesClear (&saved);
	town_seyda ();									/* the map spawns its residents at the game data's places */
	scene_set_up ();
	for (i=0 ; i<4 ; i++)
	{
		assert ((r = by_ref (911 + i)) != NULL);
		assert (fabs (r->v.origin[0] - where[i][0]) < 0.01f && fabs (r->v.origin[1] - where[i][1]) < 0.01f);
	}
	/* the list: its two rows and the entry no actor took; its bytes the save's */
	k2 = AW_LedgerEncode (&aw_ledger, again, sizeof(again));
	/* a save at once: the same entries */
	i = aw_save_changes_export (&resaved);
	printf ("load rows: list %d rows, entries %d then %d\n", aw_ledger.actor_count, entries, i);
	assert (aw_ledger.actor_count == 3 && AW_LedgerActor (&aw_ledger, 990, 0) != NULL);
	assert (k2 == k && !memcmp (first, again, (size_t)k));
	assert (i == entries && resaved.count == entries);
	qsort (resaved.entry, (size_t)resaved.count, sizeof(aw_change_t), entry_order);
	for (i=0 ; i<entries ; i++)
		assert (!memcmp (&resaved.entry[i], &at_save[i], sizeof(aw_change_t)));
	AW_SaveChangesClear (&resaved);
	sv.name[0] = 0;
	puts ("load rows passed");
}

/* ACTOR-RESPAWN-CORPSE-RULES-66: the original's death rules over time (OpenMW 0.51 CellStore::respawn and clearCorpse,
 * Morrowind.esm's fCorpseRespawnDelay 72 and fCorpseClearDelay 72). Three town residents die at game hour 10: 701 an
 * ordinary NPC (no flag), 702 flagged Respawn, 703 Persistent. At hour 81 (71 h later) the town is entered again: all
 * three lie dead. At hour 83 (73 h): 701's body is cleared away and it stays dead for good (its row DEAD and CLEARED),
 * 702 is back alive as the game data has it, 703's body still lies there. The same after a save and a load, and still
 * after another 10,000 hours (701 never comes back). */
extern uint32_t (*aw_actors_ref_flags)(uint32_t key, aw_ledger_respawn_t *rule);
extern int (*aw_actors_forget)(uint32_t reference);
static int forgot_702;
static uint32_t ref_flags_stub (uint32_t key, aw_ledger_respawn_t *rule)
{
	aw_ledger_respawn_t r = AW_LEDGER_RESPAWN_DEFAULT;
	if (rule)
		*rule = r;
	return key == 702 ? AW_REFS_RESPAWN : key == 703 ? AW_REFS_PERSISTENT : 0;
}
static int forget_stub (uint32_t reference) {if (reference == 702) forgot_702 = 1; return 1;}
static int record_dead_three (unsigned reference) {return reference == 701 || reference == 703 || (reference == 702 && !forgot_702);}
static int on_map (float ref)
{
	int i;
	for (i=2 ; i<sv.num_edicts ; i++)
	{
		eval_t *v = GetEdictFieldValue (&ents[i], "aw_ref");
		if (!ents[i].free && v && v->_float == ref)
			return 1;
	}
	return 0;
}
static void town_again (void)
{
	static model_t room;
	int i;
	reset_level ();
	strcpy (sv.name, "room");
	room.entities = "{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n";
	sv.worldmodel = &room;
	for (i=0 ; i<4 ; i++)
		AW_ActorsRoomTick ();
	sv.worldmodel = NULL;
	combat_scene_reset ();
	town_residents ();
	test_client->spawned = false;
	chim_actors_tick ();
	combat_scene_reset ();
	test_client->spawned = true;
	for (i=0 ; i<4 ; i++)
	{
		chim_actors_tick ();
		AW_ActorsRoomTick ();
	}
}
static void corpse_rules (void)
{
	static aw_ledger_t loaded;
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	{
	aw_ledger_actor_t *a;
	int k;
	nlaid = 0;
	command ("clear", NULL);
	aw_actors_ref_flags = ref_flags_stub;
	aw_actors_forget = forget_stub;
	aw_actor_dead_record = record_dead_three;
	test_hours = 10;
	town_residents ();
	for (k=0 ; k<3 ; k++)
		chim_actors_tick ();
	town_again ();
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->died == 10 && !a->cleared);
	test_hours = 81;					/* 71 h after: nothing yet */
	town_again ();
	assert (is_laid (701) && is_laid (702) && is_laid (703) && !forgot_702);
	test_hours = 83;					/* 73 h after */
	town_again ();
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->cleared && !on_map (701) && !is_laid (701));
	assert (forgot_702 && on_map (702) && !is_laid (702));		/* back alive */
	assert ((a = AW_LedgerActor (&aw_ledger, 703, 0)) && a->dead && !a->cleared && is_laid (703));
	/* a save and a load: the cleared body stays gone, the persistent one lies there */
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	AW_LedgerClear (&loaded);
	assert (k > 0 && !memcmp (bytes, "AWL7", 4) && AW_LedgerDecode (bytes, k, &loaded));
	saved.count = 0;
	saved.ledger = &loaded;
	command ("clear", NULL);
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &loaded);
	saved.ledger = NULL;
	test_hours = 10083;					/* long after: the ordinary NPC never comes back */
	town_again ();
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->cleared && !on_map (701));
	assert (on_map (702) && is_laid (703));
	}
	aw_actors_ref_flags = NULL;
	aw_actors_forget = NULL;
	aw_actor_dead_record = NULL;
	test_hours = 0;
	sv.name[0] = 0;
	puts ("corpse rules passed");
}

/* OUTDOOR-DEAD-BODY-GONE-66: an outdoor cell's actor (a window join, not a map's own) killed at hour 10 lies there as
 * its body on every later join until its clear delay (fCorpseClearDelay 72, OpenMW 0.51 cellstore.cpp clearCorpse):
 * at hour 50 the body is laid down again (as a saved death: no second essential message); "chim actors corpses 0" (the
 * method before) does not spawn it; at hour 83 the body is cleared away and stays gone. */
static void join_frame_again (void)
{
	static const float none[2] = {0, 0};
	ents[1].v.origin[0] = 100000;
	chim_actors_leave (0, 0);
	ents[1].v.origin[0] = 0;
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
}
static void outdoor_corpse (void)
{
	static const float none[2] = {0, 0};
	aw_ledger_actor_t *a;
	int lays;
	reset_level ();
	nlaid = 0;
	command ("clear", NULL);
	command ("budget", "0");
	aw_actors_ref_flags = ref_flags_stub;		/* 501: no Respawn flag, not Persistent */
	test_hours = 10;
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	assert (actors_alive () == 3 && on_map (501));
	dead_ref = 501;					/* killed in a fight */
	ents[1].v.origin[0] = 100000;
	chim_actors_leave (0, 0);
	ents[1].v.origin[0] = 0;
	dead_ref = 0;
	assert ((a = AW_LedgerActor (&aw_ledger, 501, 0)) && a->dead && a->died == 10 && !a->cleared);
	test_hours = 50;				/* 40 h later: the body lies there, lootable */
	lays = nlay_saved;
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	assert (actors_alive () == 3 && on_map (501) && is_laid (501) && nlay_saved == lays + 1);
	command ("corpses", "0");			/* the older method: not spawned */
	join_frame_again ();
	assert (actors_alive () == 2 && !on_map (501));
	command ("corpses", "1");
	join_frame_again ();
	assert (on_map (501));
	test_hours = 83;				/* 73 h after: cleared away, dead for good */
	join_frame_again ();
	assert (actors_alive () == 2 && !on_map (501));
	assert ((a = AW_LedgerActor (&aw_ledger, 501, 0)) && a->dead && a->cleared);
	test_hours = 10083;
	join_frame_again ();
	assert (!on_map (501));
	aw_actors_ref_flags = NULL;
	test_hours = 0;
	command ("budget", "1");
	puts ("outdoor corpse passed");
}

/* CORPSE-DISPOSE-MISSING-65: Dispose of Corpse on a dead actor's body (the loot window's button, aw_cstrip.c; the script
 * host's share_dispose, aw_mwhost.c, frees an actor through AW_ActorsDispose), as OpenMW 0.51 does it
 * (mwgui/container.cpp onDisposeCorpseButtonClicked: the body deleted unless its record is Persistent; npc.cpp and
 * creature.cpp respawn: a deleted reference flagged Respawn comes back after fCorpseClearDelay). The three town residents
 * of corpse_rules die at hour 10; at hour 11 the player disposes of all three: 701 (no flag) and 702 (Respawn) are gone at
 * once, their rows DEAD and CLEARED with the death time kept (the death itself stands); 703 (Persistent) is refused and
 * its body stays. The town entered again at hour 20 (before any delay): no body of 701 or 702 is laid down, 703's is. At
 * hour 81 702 is still away; at 82 (72 h after its death) it is back alive; 701 never comes back, also after a save and a
 * load and 10,000 hours. An actor alive is no body to dispose of. Before: no such call (the bodies lay until the clear
 * delay, 702's never cleared). */
static edict_t *copy_of (float ref);
static void dispose_rules (void)
{
	static aw_ledger_t loaded;
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	aw_ledger_actor_t *a;
	edict_t *e;
	int k;
	reset_level ();
	nlaid = 0;
	forgot_702 = 0;
	command ("clear", NULL);
	aw_actors_ref_flags = ref_flags_stub;		/* 701 no flag, 702 Respawn, 703 Persistent */
	aw_actors_forget = forget_stub;
	aw_actor_dead_record = record_dead_three;
	test_hours = 10;
	town_residents ();
	for (k=0 ; k<3 ; k++)
		chim_actors_tick ();
	town_again ();
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->died == 10 && !a->cleared);
	assert (is_laid (701) && is_laid (702) && is_laid (703));
	test_hours = 11;
	assert ((e = copy_of (701)) && AW_ActorsDispose (e) == 1 && !on_map (701));
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->died == 10 && a->cleared);
	assert ((e = copy_of (702)) && AW_ActorsDispose (e) == 1 && !on_map (702));
	assert ((a = AW_LedgerActor (&aw_ledger, 702, 0)) && a->dead && a->died == 10 && a->cleared);
	assert ((e = copy_of (703)) && AW_ActorsDispose (e) == -1 && on_map (703));
	assert ((a = AW_LedgerActor (&aw_ledger, 703, 0)) && a->dead && !a->cleared);
	assert (!AW_ActorsDispose (NULL));
	/* the town again before any delay: no body of 701 or 702, 703's lies there */
	test_hours = 20;
	town_again ();
	assert (!on_map (701) && !is_laid (701) && !on_map (702) && !is_laid (702) && !forgot_702);
	assert (on_map (703) && is_laid (703));
	/* 702 (Respawn) back at its clear delay from its death, alive; 701 still away */
	test_hours = 81;
	town_again ();
	assert (!on_map (702) && !forgot_702 && !on_map (701));
	test_hours = 82;
	town_again ();
	assert (forgot_702 && on_map (702) && !is_laid (702) && !on_map (701));
	assert ((e = copy_of (702)) && AW_ActorsDispose (e) == 0 && on_map (702));	/* alive: no body */
	/* a save and a load: the disposed body stays gone */
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	AW_LedgerClear (&loaded);
	assert (k > 0 && AW_LedgerDecode (bytes, k, &loaded));
	saved.count = 0;
	saved.ledger = &loaded;
	command ("clear", NULL);
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &loaded);
	saved.ledger = NULL;
	test_hours = 10083;
	town_again ();
	assert ((a = AW_LedgerActor (&aw_ledger, 701, 0)) && a->dead && a->cleared && a->died == 10 && !on_map (701));
	assert (on_map (702) && is_laid (703));
	aw_actors_ref_flags = NULL;
	aw_actors_forget = NULL;
	aw_actor_dead_record = NULL;
	forgot_702 = 0;
	test_hours = 0;
	sv.name[0] = 0;
	puts ("dispose rules passed");
}

/* JOURNEY-STEP7-FIGHTER-NEAREST-66: "chim actors summon" copies the nearest resident; "chim actors summon REF" copies the
 * living resident of that reference (the journey's step 7 names the Seyda Neen guard), and says so when nobody of that
 * reference lives here (a dead one counts as nobody). The copy stands at the player's feet with its own reference. */
static edict_t *copy_of (float ref)
{
	int i;
	for (i=2 ; i<sv.num_edicts ; i++)
	{
		eval_t *v = GetEdictFieldValue (&ents[i], "aw_ref");
		if (!ents[i].free && v && v->_float == ref)
			return &ents[i];
	}
	return NULL;
}
static void summon_by_reference (void)
{
	edict_t *c, *far_one, *mid;
	programs.entityfields = sizeof(entvars_t) / 4;		/* the copy takes the source's fields as the engine's progs say */
	reset_level ();
	nlaid = 0;
	dead_ref = 0;
	command ("clear", NULL);
	town_residents ();
	chim_actors_tick ();
	assert (on_map (701) && on_map (702) && on_map (703));
	far_one = copy_of (703);
	mid = copy_of (702);
	ents[1].v.origin[0] = 0;
	/* without a reference: the nearest resident (701, at 100 east) */
	command ("summon", NULL);
	assert ((c = copy_of (900500)) != NULL && c->v.model == copy_of (701)->v.model);
	/* with one: that resident, though it is the farthest (703, at 300 east) */
	command ("summon", "703");
	assert ((c = copy_of (900501)) != NULL && c->v.model == far_one->v.model && c->v.model != mid->v.model);
	assert (c->v.origin[0] == ents[1].v.origin[0] && c->v.origin[1] == ents[1].v.origin[1]);
	/* the reference of nobody here: no copy, the count of copies stays */
	command ("summon", "999");
	assert (!copy_of (900502));
	/* a dead resident is nobody */
	dead_ref = 702;
	command ("summon", "702");
	assert (!copy_of (900502));
	dead_ref = 0;
	command ("summon", "702");
	assert ((c = copy_of (900502)) != NULL && c->v.model == mid->v.model);
	puts ("summon by reference passed");
}

/* COMBAT-PLAYGROUND-CREATURE-HUMANOID-61: a creature record ID's world model from its table base (any case); a
 * creature with no model in this build, an unknown id and a buffer too small for the path give none */
static void base_model (void)
{
	char model[64];
	assert (AW_ActorsBaseModel ("CRAB", model, sizeof(model)) && !strcmp (model, "progs/c_crab.mdl"));
	assert (AW_ActorsBaseModel ("crab", model, sizeof(model)) && !strcmp (model, "progs/c_crab.mdl"));
	assert (!AW_ActorsBaseModel ("racer", model, sizeof(model)) && !model[0]);
	assert (!AW_ActorsBaseModel ("nobody", model, sizeof(model)) && !model[0]);
	assert (!AW_ActorsBaseModel ("crab", model, 8) && !model[0]);
	assert (!AW_ActorsBaseModel ("", model, sizeof(model)));
	printf ("base model %s\n", AW_ActorsBaseModel ("Crab", model, sizeof(model)) ? model : "none");
	puts ("base model passed");
}

/* v0.0.67 (REST-CUT-NO-CREATURE-67, MWSCRIPT-PLACE-OTHER-KINDS-62): a list the engine rolls by its id (the builder's
 * named lists: 'unused', no exterior reference, gives the crab; 'late' gives nothing below level 4): the creature's
 * text and hash, the same pick again for the same reference, none for an unknown id, and the list is no NPC or creature
 * base (AW_ActorsBaseText stays NULL); prints "named KEY TEXT-MODEL" for the Python side */
static void named_lists (void)
{
	unsigned long n = 0, m = 0;
	unsigned hash = 0, again = 0;
	char *text, *second;
	reset_level ();
	aw_character.valid = 1;
	aw_character.level = 1;
	text = AW_ActorsLevelledText ("UNUSED", 0xE10005u, &n, &hash);
	assert (text && n >= 2 && text[0] == '{' && text[n-1] == '}' && strstr (text, "progs/c_crab.mdl") && hash);
	second = AW_ActorsLevelledText ("unused", 0xE10005u, &m, &again);
	assert (second && m == n && !strcmp (text, second) && again == hash);	/* kept under the reference */
	printf ("named unused %s\n", strstr (text, "progs/c_crab.mdl") ? "progs/c_crab.mdl" : "?");
	free (text);
	free (second);
	assert (!AW_ActorsLevelledText ("late", 0xE10006u, &n, &hash));		/* nothing at level 1 */
	assert (!AW_ActorsLevelledText ("no_such_list", 0xE10007u, &n, &hash));
	assert (!AW_ActorsLevelledText ("", 0xE10007u, &n, &hash));
	assert (!AW_ActorsBaseText ("unused", &n));
	puts ("named lists passed");
}

/* DBG-SPAWN-MENU-67: dbg spawn's list reads every base that spawns a living actor (classname aw_npc) with its record id,
 * name and kind (aw_actors.c AW_ActorsBaseEach); prints "each ID|NAME|KIND" per base given and "base each N" */
static void each_base (void *ctx, const char *id, const char *name, int kind)
{
	(*(int *)ctx)++;
	printf ("each %s|%s|%d\n", id, name, kind);
}
static void base_each (void)
{
	int seen = 0;
	assert (AW_ActorsBaseEach (NULL, NULL) == -1);
	printf ("base each %d\n", AW_ActorsBaseEach (each_base, &seen));
	assert (seen >= 0);
	printf ("base each seen %d\n", seen);
}

/* OUTDOOR-CREATURES-HOME-CELL-67: a region frame map's own cell never joins the window (its people and placed
 * creatures come with the map's entity text, which holds no levelled point), so its levelled creatures were never
 * rolled. A new map's first window tick joins the home cell's levelled points from the table, and only those (the
 * crab 14 and the villager 13 of cell 0 0 came with the map); prints "homejoin ref R MODEL" for the Python side to
 * compare with the builder's roll for SEED. Then the queue of the map before: cell 0 0 joins again with budget 1 and
 * the map changes before its first spawn: the queued actors are dropped (their places are the old map's), so the
 * crab is not spawned in the new map, and the new map's home cell gives its levelled points again (the kept picks). */
static void home_join (unsigned seed)
{
	static const float none[2] = {0, 0};
	char s[16];
	int i, spawned = 0;
	eval_t *v;
	reset_level ();
	command ("clear", NULL);
	command ("table", "1");
	command ("budget", "0");
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	leaving_cx = leaving_cy = 0;			/* the window's home cell, held */
	strcpy (sv.name, "region");			/* a new map: its first window tick */
	chim_actors_tick ();
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
		{
			assert (v->_float == 11 || v->_float == 12);	/* the home cell's levelled points, nothing else */
			printf ("homejoin ref %.0f %s\n", v->_float, pr_strings + ents[i].v.model);
			spawned++;
		}
	assert (!on_map (14) && !on_map (13));
	command ("table", NULL);			/* the status line: home cells joined 1 */
	/* the cell joins (every kind) with budget 1; the map changes before the first spawn: the queue is dropped */
	reset_level ();
	command ("budget", "1");
	chim_actors_join (0, 0, "frame", none);
	strcpy (sv.name, "region2");
	reset_level ();					/* the old map's edicts went with it */
	command ("budget", "0");
	chim_actors_tick ();
	assert (!on_map (14));				/* the crab queued in the map before is not spawned here */
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
			assert (v->_float == 11 || v->_float == 12);
	command ("table", NULL);			/* home cells joined 2 */
	sv.name[0] = 0;
	command ("budget", "1");
	printf ("homejoin spawned %d\n", spawned);
	puts ("home join passed");
}

/* ACTOR-TABLE-SAME-MAP-RELOAD-67: the map the player stands in spawned again under the same name (a save made there
 * loaded, dbg aw hors 0, "map" of the same name). The ticks told a new map by its name alone, so the second spawn
 * joined none of its cells and its table creatures stayed missing. Every server spawn now calls AW_ActorsServerReset
 * (sv_main.c SV_SpawnServer). Prints "samemap PASS ref R MODEL" per pass for the Python side (the builder's roll for SEED,
 * the same picks every time: kept in the change list, and through the save). */
static int levelled_alive (const char *pass)
{
	int i, n = 0;
	eval_t *v;
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
		{
			assert (v->_float == 11 || v->_float == 12);
			printf ("samemap %s ref %.0f %s\n", pass, v->_float, pr_strings + ents[i].v.model);
			n++;
		}
	return n;
}
static void same_map (unsigned seed)
{
	static model_t room;
	static aw_ledger_t loaded;
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	char s[16];
	int first, k, rooms;
	reset_level ();
	command ("clear", NULL);
	command ("table", "1");
	command ("budget", "0");
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	leaving_cx = leaving_cy = 0;
	strcpy (sv.name, "region");
	AW_ActorsServerReset ();				/* the first spawn of the map */
	chim_actors_tick ();
	first = levelled_alive ("first");
	assert (first > 0);
	/* the same map spawned again: the spawn frees every edict; without the reset the name alone said "the same map" and
	 * nothing joined (the v0.0.67-dev1 engine: 0 creatures after dbg aw hors 0) */
	reset_level ();
	chim_actors_tick ();
	assert (actors_alive () == 0);
	reset_level ();
	AW_ActorsServerReset ();
	chim_actors_tick ();
	assert (levelled_alive ("reload") == first);
	/* a save made here and loaded here: the change list through the save's encoding, the map spawned by the load */
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	AW_LedgerClear (&loaded);
	assert (k > 0 && AW_LedgerDecode (bytes, k, &loaded));
	saved.count = 0;
	saved.ledger = &loaded;
	command ("clear", NULL);
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &loaded);
	saved.ledger = NULL;
	reset_level ();
	AW_ActorsServerReset ();
	chim_actors_tick ();
	assert (levelled_alive ("load") == first);	/* the same picks, kept through the save */
	command ("table", NULL);				/* home cells joined 3 */
	/* a room loaded again under its own name takes its room set-up again (its recipe table, its change rows) */
	reset_level ();
	strcpy (sv.name, "room");
	room.entities = "{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n";
	sv.worldmodel = &room;
	AW_ActorsServerReset ();
	AW_ActorsRoomTick ();
	rooms = parts_rooms;
	AW_ActorsRoomTick ();
	assert (parts_rooms == rooms);			/* the same spawn: once */
	AW_ActorsServerReset ();
	AW_ActorsRoomTick ();
	assert (parts_rooms == rooms + 1);		/* spawned again: again */
	sv.worldmodel = NULL;
	sv.name[0] = 0;
	command ("budget", "1");
	puts ("same map passed");
}

/* OUTDOOR-CREATURES-MISSING-66 (v0.0.71): "chim actors creatures near [RANGE]" counts the creatures as the player meets
 * them: alive within RANGE (horizontal) of the player, of those the ones the client got in the last frame message and
 * holds in its draw list (the client's answer is stubbed per entity number: aw_sweep.c gives it in the engine), the dead
 * there and the alive farther away, and the nearest; a person is never counted. Without the client's answer (a build
 * that does not set the hook) it says so instead of a count. */
extern int (*aw_actors_client_shown)(int num);
static int shown_of[EDICTS];
static int client_shown (int num) {return num >= 0 && num < EDICTS ? shown_of[num] : 0;}
static edict_t *creature_at (const char *model, const char *name, float x, float y, float ref)
{
	edict_t *e = ED_Alloc ();
	e->v.classname = NewString ("aw_npc");
	e->v.model = NewString (model);
	e->v.netname = NewString (name);
	e->v.origin[0] = x;
	e->v.origin[1] = y;
	GetEdictFieldValue (e, "aw_ref")->_float = ref;
	return e;
}
static void near_command (const char *range)
{
	argv_[0] = "chim"; argv_[1] = "actors"; argv_[2] = "creatures"; argv_[3] = "near"; argv_[4] = (char *)range;
	argc_ = range ? 5 : 4;
	chim_actors_cmd ();
}
static void creatures_near (void)
{
	edict_t *e;
	near_command (NULL);			/* no client answer in this build: said, no count */
	aw_actors_client_shown = client_shown;
	e = creature_at ("progs/c_mudcrab_k.mdl", "Mudcrab", 300, 0, 601);
	shown_of[NUM_FOR_EDICT (e)] = 2;	/* sent and drawn */
	e = creature_at ("progs/c_rat_k.mdl", "Rat", 0, 1500, 602);
	shown_of[NUM_FOR_EDICT (e)] = 1;	/* sent, not in the draw list */
	creature_at ("progs/c_scrib_k.mdl", "Scrib", 1800, 0, 603);	/* alive, never sent */
	creature_at ("progs/c_guar_k.mdl", "Guar", 5000, 0, 604);		/* alive, farther than a cell */
	creature_at ("progs/c_kagouti_k.mdl", "Kagouti", 200, 200, 605);	/* dead there */
	dead_ref = 605;
	creature_at ("progs/a_guard.mdl", "Guard", 100, 0, 606);		/* a person: never counted */
	near_command (NULL);
	near_command ("1000");
	dead_ref = 0;
	aw_actors_client_shown = NULL;
	puts ("near passed");
}

/* LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71 (v0.0.71): cell 1 0 joins, its actors leave (the player far away), and it joins
 * again, PASSES times, with seed SEED (the Python side picks one whose first roll of reference 21, the list "outer" with
 * its 25 % chance of nothing, gives nothing; reference 22, "late", has nothing at level 1 whatever the numbers). Each
 * pass prints what references 21 and 22 spawned ("none" for nothing), then the table's counters; REROLL 0 runs the same
 * with "chim actors reroll 0", the method before. */
static void reroll_passes (unsigned seed, const char *reroll)
{
	static const float east[2] = {1024, 0};
	char s[16];
	int i, pass;
	eval_t *v;
	reset_level ();
	command ("clear", NULL);		/* a new game's change list: no pick kept yet */
	command ("table", "1");
	command ("reroll", reroll);
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	for (pass=0 ; pass<12 ; pass++)
	{
		const char *got21 = "none", *got22 = "none";
		chim_actors_join (1, 0, "frame", east);
		for (i=0 ; i<16 ; i++)
			chim_actors_tick ();
		for (i=2 ; i<sv.num_edicts ; i++)
			if (!ents[i].free && (v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
			{
				if (v->_float == 21)
					got21 = pr_strings + ents[i].v.model;
				if (v->_float == 22)
					got22 = pr_strings + ents[i].v.model;
			}
		printf ("reroll %s pass %d ref 21 %s ref 22 %s\n", reroll, pass, got21, got22);
		ents[1].v.origin[0] = 100000;		/* the player far away: nothing keeps them */
		chim_actors_leave (0, 0);			/* the stub puts every actor in cell 0 0 */
		ents[1].v.origin[0] = 0;
		assert (actors_alive () == 0);
	}
	command ("table", NULL);
	command ("reroll", "1");
	printf ("reroll %s passed\n", reroll);
}

/* LOAD-JOINS-READ-OLD-LIST-REROLL-75 (v0.0.75): a save's load spawns its map, and the player's scene set-up joins the
 * window's cells (aw_scene.c AW_SceneSpawn) before the save's spawn makes the save's world change list the session's
 * (aw_save.c AW_SaveSpawn). The joins read the list of the game before the load, and a levelled point that had rolled
 * nothing rolled again: at Seyda Neen 53 creatures were queued at the save and 62 after its load, the list itself equal.
 * Here AW_SaveLoadPending and AW_SaveLoadLedger are the save's (TEST_LOADING: the load waits for its spawn, its list
 * TEST_LOAD_LIST). The region map (home cell 0 0) and cell 1 0 join; the save is taken (seed SEED: reference 21 rolled
 * nothing); then play goes on and reference 21 gives the creature PICK (as a later join in play may); then twelve loads
 * of that save, each in the engine's order: the map's tick and the window's join while the load waits, then the save's
 * spawn (its entries, its list), then the ticks. After every load the place holds the actors it held at the save (each
 * reference and its model), and reference 21 stays empty on the list. Prints "loadjoin ..." lines for the Python side. */
static int test_loading;
static aw_ledger_t test_load_list;
int AW_SaveLoadPending (void) {return test_loading;}
struct aw_ledger_s *AW_SaveLoadLedger (void) {return test_loading ? &test_load_list : NULL;}
extern int AW_ActorsLevelledHere (uint32_t **pairs, int *queued, int *standing) __attribute__((weak));
#define PLACE_MAX 24
typedef struct {int n; float ref[PLACE_MAX]; char model[PLACE_MAX][48];} place_t;
static void place_take (place_t *s)
{
	int i, j;
	eval_t *v;
	s->n = 0;
	for (i=2 ; i<sv.num_edicts ; i++)
	{
		if (ents[i].free || !ents[i].v.classname || !(v = GetEdictFieldValue (&ents[i], "aw_ref")) || v->_float <= 0)
			continue;
		assert (s->n < PLACE_MAX);
		for (j=s->n ; j>0 && s->ref[j-1] > v->_float ; j--)
		{
			s->ref[j] = s->ref[j-1];
			memcpy (s->model[j], s->model[j-1], sizeof(s->model[j]));
		}
		s->ref[j] = v->_float;
		snprintf (s->model[j], sizeof(s->model[j]), "%s", pr_strings + ents[i].v.model);
		s->n++;
	}
}
static void place_print (const char *what, const place_t *s)
{
	int i;
	printf ("loadjoin %s:", what);
	for (i=0 ; i<s->n ; i++)
		printf (" %.0f=%s", s->ref[i], s->model[i]);
	printf ("\n");
}
static int place_same (const place_t *a, const place_t *b)
{
	int i;
	if (a->n != b->n)
		return 0;
	for (i=0 ; i<a->n ; i++)
		if (a->ref[i] != b->ref[i] || strcmp (a->model[i], b->model[i]))
			return 0;
	return 1;
}
/* the levelled points that give a creature here (aw_actors.c AW_ActorsLevelledHere; absent in an engine before it) */
static int levelled_here (const char *what, uint32_t *pairs, int max)
{
	uint32_t *p = NULL;
	int n, queued, standing;
	if (!AW_ActorsLevelledHere)
		return -2;
	n = AW_ActorsLevelledHere (&p, &queued, &standing);
	assert (n >= 0 && n <= max && queued + standing >= n);
	printf ("loadjoin %s: %d levelled points give a creature (%d standing, %d waiting)\n", what, n, standing, queued);
	if (n)
		memcpy (pairs, p, sizeof(uint32_t) * 2 * (size_t)n);
	free (p);
	return n;
}
static void load_join (unsigned seed, unsigned pick)
{
	static const float east[2] = {1024, 0};
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	static place_t at_save, now;
	uint32_t pairs_save[2*PLACE_MAX], pairs[2*PLACE_MAX];
	char s[16];
	int i, k, pass, n_save, n, differ = 0;
	aw_ledger_actor_t *row;
	assert (pick > 1);					/* a creature's pick: 2 + its base */
	reset_level ();
	command ("clear", NULL);
	command ("table", "1");
	command ("budget", "0");
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	leaving_cx = leaving_cy = 0;
	strcpy (sv.name, "region");
	AW_ActorsServerReset ();			/* a new game's map: its home cell joins */
	chim_actors_tick ();
	chim_actors_join (1, 0, "frame", east);	/* and the window's cell 1 0 */
	for (i=0 ; i<4 ; i++)
		chim_actors_tick ();
	row = AW_LedgerActor (&aw_ledger, 21, 0);
	assert (row && row->pick == 1);			/* the seed's first roll of 21: nothing */
	/* the save: the list's bytes and the entries of the actors alive now */
	place_take (&at_save);
	place_print ("at the save", &at_save);
	n_save = levelled_here ("at the save", pairs_save, PLACE_MAX);
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	assert (k > 0);
	saved.count = 0;
	aw_save_changes_export (&saved);
	/* play goes on: a later join gave 21 the creature PICK (the list the load must not read) */
	assert ((row = AW_LedgerActor (&aw_ledger, 21, 1)) != NULL);
	row->pick = (unsigned short)pick;
	for (pass=0 ; pass<12 ; pass++)
	{
		/* the load: its map spawns and the window joins while the load waits for its spawn */
		AW_LedgerClear (&test_load_list);
		assert (AW_LedgerDecode (bytes, k, &test_load_list));
		test_loading = 1;
		reset_level ();
		AW_ActorsServerReset ();
		chim_actors_tick ();
		chim_actors_join (1, 0, "frame", east);
		if (!pass)
			levelled_here ("while the load waits", pairs, PLACE_MAX);
		/* the save's spawn (AW_SaveSpawn): its entries, then its list is the session's */
		saved.ledger = &test_load_list;
		aw_save_changes_import (&saved);
		AW_LedgerMove (&aw_ledger, &test_load_list);
		saved.ledger = NULL;
		test_loading = 0;
		for (i=0 ; i<4 ; i++)
			chim_actors_tick ();
		place_take (&now);
		place_print (place_same (&now, &at_save) ? "after a load, as at the save" : "after a load, NOT as at the save", &now);
		differ += !place_same (&now, &at_save);
		row = AW_LedgerActor (&aw_ledger, 21, 0);
		printf ("loadjoin pass %d: list ref 21 pick %d\n", pass, row ? (int)row->pick : -1);
		differ += !row || row->pick != 1;
		n = levelled_here ("after a load", pairs, PLACE_MAX);
		if (n != -2)
			differ += n != n_save || (n > 0 && memcmp (pairs, pairs_save, sizeof(uint32_t) * 2 * (size_t)n));
	}
	command ("table", NULL);
	printf ("loadjoin: %d differences from the save in 12 loads\n", differ);
	assert (!differ);
	AW_SaveChangesClear (&saved);
	sv.name[0] = 0;
	command ("budget", "1");
	puts ("load join passed");
}

/* OUTDOOR-CREATURES-MISSING-66, THE TOWN SEAM (v0.0.77): cell 0 0 is a town's cell (no map of its own: seam_cell_map),
 * its core the town map "town" (seam_town: the cell, its centre the map's origin) with 768 units of ground around it
 * (seam_frame_ground); a frame of the window shows its cell and 896 units around it (seam_slot_ground, while the
 * window holds it). The fixture's cell 0 0 holds the levelled points 11 and 12 (a rat at level 1 each), the villager 13
 * and the crab 14 near its south-west corner; cell 1 0 the levelled points 21 ('outer': a rat, a crab or nothing) 25
 * units east of the town's edge and 22 ('late': nothing at level 1). The town map joins its core and, on its ground
 * beside it, 21 and 22; the window (home frame 0 -1, south of the town; then the west frame -1 0 and the east frame
 * 1 0) joins 12 and 14 with the home frame (the framed cell nearest to each: 12 is 12.5 units from its edge, 14 ties
 * south and west) and 11 with the west frame. Every step prints the place ("seam STEP: ref=model ...", each reference
 * at most once: asserted) and the table line; the Python side compares them with the builder's roll for SEED. The
 * hooks are weak: against an engine without the seam the check runs and its places show what is missing. */
extern int (*aw_actors_cell_map)(int cx, int cy, char *name, int size) __attribute__((weak));
extern int (*aw_actors_slot_ground)(int cx, int cy, const float *origin) __attribute__((weak));
extern int (*aw_actors_held_ground)(const float *origin, int cx, int cy) __attribute__((weak));
extern int (*aw_actors_frame_ground)(const float *origin) __attribute__((weak));
extern int (*aw_town_frame)(const char *map, float *origin, float *core);
void AW_ActorsRoomTick (void);
static int seam_cell_map (int cx, int cy, char *name, int size)
{
	if (!cx && !cy)
		return 0;				/* the town's cell */
	snprintf (name, (size_t)size, "frame");
	return 1;
}
static int seam_on_ground (int cx, int cy, const float *p)
{
	return fabs (p[0] - (cx - seam_home[0]) * 2048.0) <= 1920 && fabs (p[1] - (cy - seam_home[1]) * 2048.0) <= 1920;
}
static int seam_held (int cx, int cy)
{
	int k;
	for (k=0 ; k<nheld ; k++)
		if (held_cells[k][0] == cx && held_cells[k][1] == cy)
			return 1;
	return 0;
}
static int seam_slot_ground (int cx, int cy, const float *p)
{
	return !seam_town_map && seam_held (cx, cy) && seam_on_ground (cx, cy, p);
}
static int seam_held_ground (const float *p, int cx, int cy)
{
	int k;
	for (k=0 ; !seam_town_map && k<nheld ; k++)
		if ((held_cells[k][0] != cx || held_cells[k][1] != cy) && seam_on_ground (held_cells[k][0], held_cells[k][1], p))
			return 1;
	return 0;
}
static int seam_frame_ground (const float *p)
{
	return seam_town_map && fabs (p[0]) <= 1024 + 768 && fabs (p[1]) <= 1024 + 768;
}
static int seam_town (const char *map, float *origin, float *core)
{
	if (!seam_town_map || strcmp (map, "town"))
		return 0;
	origin[0] = origin[1] = 1024;		/* cell 0 0's centre in local units: the map's origin */
	origin[2] = 0;
	core[0] = core[1] = -1024;
	core[2] = core[3] = 1024;
	return 1;
}
/* a frame joins the window: held from now on (chim_chunks.c SlotJoin joins its actors once the slot is set up) */
static void seam_join (int cx, int cy)
{
	float offset[2];
	assert (nheld < 4 && !seam_held (cx, cy));
	held_cells[nheld][0] = cx;
	held_cells[nheld][1] = cy;
	nheld++;
	offset[0] = (float)((cx - seam_home[0]) * 2048);
	offset[1] = (float)((cy - seam_home[1]) * 2048);
	chim_actors_join (cx, cy, "frame", offset);
}
/* a frame leaves: its actors leave while it is still held (chim_chunks.c SlotLeave), then it is gone */
static void seam_leave (int cx, int cy)
{
	int k;
	chim_actors_leave (cx, cy);
	for (k=0 ; k<nheld ; k++)
		if (held_cells[k][0] == cx && held_cells[k][1] == cy)
		{
			held_cells[k][0] = held_cells[nheld-1][0];
			held_cells[k][1] = held_cells[nheld-1][1];
			nheld--;
			break;
		}
}
static void seam_ticks (int n)
{
	while (n-- > 0)
		chim_actors_tick ();
}
static place_t seam_now;
static void seam_place (const char *what)
{
	int i;
	place_take (&seam_now);
	printf ("seam %s:", what);
	for (i=0 ; i<seam_now.n ; i++)
	{
		printf (" %.0f=%s", seam_now.ref[i], seam_now.model[i]);
		assert (!i || seam_now.ref[i] != seam_now.ref[i-1]);		/* never twice */
	}
	printf ("\n");
	command ("table", NULL);
}
/* a level change into the town map (the map before goes with its edicts) */
static void seam_enter_town (void)
{
	reset_level ();
	seam_town_map = 1;
	grid_mode = 0;
	nheld = 0;
	strcpy (sv.name, "town");
	AW_ActorsServerReset ();
	seam_ticks (4);
}
/* a level change out of the town into the window: the home frame south of it, then the west and the east frame join;
 * TICKS ticks after (none while a save's load waits for its spawn) */
static void seam_enter_window (int ticks)
{
	reset_level ();
	seam_town_map = 0;
	grid_mode = 1;
	seam_home[0] = 0;
	seam_home[1] = -1;
	nheld = 1;
	held_cells[0][0] = 0;
	held_cells[0][1] = -1;
	strcpy (sv.name, "region");
	AW_ActorsServerReset ();
	chim_actors_tick ();			/* the new map's first tick: the home frame's join */
	seam_join (-1, 0);
	seam_join (1, 0);
	seam_ticks (ticks);
}
static void seam_case (unsigned seed)
{
	static unsigned char bytes[65536];
	static aw_changes_t saved;
	static place_t at_save, now;
	static model_t room;
	char s[16];
	int k;
	reset_level ();
	command ("clear", NULL);
	command ("table", "1");
	command ("budget", "0");
	snprintf (s, sizeof(s), "%u", seed);
	command ("seed", s);
	if (&aw_actors_cell_map && &aw_actors_slot_ground && &aw_actors_held_ground && &aw_actors_frame_ground)
	{
		aw_actors_cell_map = seam_cell_map;
		aw_actors_slot_ground = seam_slot_ground;
		aw_actors_held_ground = seam_held_ground;
		aw_actors_frame_ground = seam_frame_ground;
	}
	else
		puts ("seam: this engine has no town seam hooks");
	aw_town_frame = seam_town;
	/* 1. the town map: its core's creatures, and cell 1 0's on its ground beside the core */
	seam_enter_town ();
	seam_place ("town");
	/* 2. out of the town into the window: every point once, the town's picks, no empty point rolled again */
	seam_enter_window (4);
	seam_place ("window");
	/* 3. the home frame leaves (the player far away): 11, 12 and 14 stand on the west frame's ground too and stay;
	 * it joins again: none of them is spawned a second time; both leave: no frame holds their ground, they go */
	ents[1].v.origin[0] = 100000;
	seam_leave (0, -1);
	seam_ticks (20);
	seam_place ("south left");
	seam_join (0, -1);
	seam_ticks (4);
	seam_place ("south again");
	seam_leave (-1, 0);
	seam_leave (0, -1);
	seam_ticks (20);
	seam_place ("both left");
	seam_join (0, -1);
	seam_join (-1, 0);
	ents[1].v.origin[0] = 0;
	seam_ticks (4);
	seam_place ("joined again");
	/* 4. a save here and its load (the engine's order: the map's tick and the window's joins while the load waits for
	 * its spawn, then the save's entries and list): the same place, each point once, no empty point rolled again */
	place_take (&at_save);
	k = AW_LedgerEncode (&aw_ledger, bytes, sizeof(bytes));
	assert (k > 0);
	saved.count = 0;
	aw_save_changes_export (&saved);
	AW_LedgerClear (&test_load_list);
	assert (AW_LedgerDecode (bytes, k, &test_load_list));
	test_loading = 1;
	seam_enter_window (0);
	saved.ledger = &test_load_list;
	aw_save_changes_import (&saved);
	AW_LedgerMove (&aw_ledger, &test_load_list);
	saved.ledger = NULL;
	test_loading = 0;
	seam_ticks (4);
	seam_place ("after a load");
	place_take (&now);
	printf ("seam load: %s\n", place_same (&now, &at_save) ? "as at the save" : "NOT as at the save");
	/* 5. into the town again and out again: the same creatures, once */
	seam_enter_town ();
	seam_place ("town again");
	seam_enter_window (4);
	seam_place ("window again");
	/* 6. an empty point is carried once: the east frame leaves and joins again in this map (its cell unloaded): its
	 * empty points roll again, as since v0.0.71 */
	ents[1].v.origin[0] = 100000;
	seam_leave (1, 0);
	seam_ticks (20);
	ents[1].v.origin[0] = 0;
	seam_join (1, 0);
	seam_ticks (4);
	seam_place ("east again");
	/* 7. a room in between unloads the open world: on the way out the empty points roll again */
	reset_level ();
	seam_town_map = 0;
	grid_mode = 0;
	nheld = 0;
	strcpy (sv.name, "room");
	room.entities = "{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n";
	sv.worldmodel = &room;
	AW_ActorsServerReset ();
	AW_ActorsRoomTick ();
	sv.worldmodel = NULL;
	seam_enter_window (4);
	seam_place ("window after a room");
	AW_SaveChangesClear (&saved);
	if (&aw_actors_cell_map && &aw_actors_slot_ground && &aw_actors_held_ground && &aw_actors_frame_ground)
		aw_actors_cell_map = NULL, aw_actors_slot_ground = NULL, aw_actors_held_ground = NULL,
			aw_actors_frame_ground = NULL;
	aw_town_frame = NULL;
	seam_home[0] = seam_home[1] = 0;
	grid_mode = 0;
	nheld = 0;
	sv.name[0] = 0;
	command ("budget", "1");
	puts ("seam passed");
}

/* CHIM-CROSSING-SLUGGISH-43 (v0.0.72): the first frame after an arrival in a town map applies the change list to the
 * map's own residents (ApplyLoaded), two room-number lookups for every moved row. Each lookup read the whole map text
 * (Seyda Neen's town map: 231,449 bytes, no "_aw_cell_int" anywhere), so 15 to 17 rows made the long frame of every
 * crossing into the town. Here the town map's text is 64 pages that end at a page the process may not read, with no
 * NUL before it (as after a large map's worldspawn): sixteen residents with moved rows arrive, every row is applied
 * where it says, and the room number is still read from the worldspawn (a room's 77; a key outside the worldspawn
 * counts for nothing, either method). The method before reads past the worldspawn into that page and the check dies. */
static char *guarded_text (const char *worldspawn, size_t pages)
{
	static const char filler[] = "{\n\"classname\" \"aw_static\"\n\"model\" \"progs/s_rock.mdl\"\n\"origin\" \"0 0 0\"\n}\n";
	long page = sysconf (_SC_PAGESIZE);
	size_t size = pages * (size_t)page, n = strlen (worldspawn), k;
	char *base = mmap (NULL, size + (size_t)page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	assert (base != MAP_FAILED && n < size);
	assert (mprotect (base + size, (size_t)page, PROT_NONE) == 0);
	memcpy (base, worldspawn, n);
	for (k=n ; k<size ; k++)
		base[k] = filler[(k - n) % (sizeof(filler) - 1)];	/* entity text to the guard page, no NUL */
	return base;
}
static void arrival_room (void)
{
	static model_t town, room, later, guarded_room;
	static const char seyda[] = "{\n\"classname\" \"worldspawn\"\n\"message\" \"AmiWind / Seyda Neen\"\n\"_chim_frame\" \"-2 -9\"\n}\n";
	edict_t *e[16];
	char text[160];
	float at[3];
	int i, method;
	command ("clear", NULL);
	reset_level ();
	strcpy (sv.name, "seyda");
	town.entities = guarded_text (seyda, 64);
	sv.worldmodel = &town;
	for (i=0 ; i<16 ; i++)
	{
		snprintf (text, sizeof(text), "\"classname\" \"aw_npc\" \"model\" \"progs/a_near.mdl\" \"origin\" \"%d 0 0\" "
			"\"aw_ref\" \"%d\" }", 100 * i, 801 + i);
		e[i] = map_actor (text);
		/* its row: moved outdoors to an island position (the session's origin cell 0 0 has its centre at 1024 1024) */
		at[0] = 1024.0f + 100 * i;
		at[1] = 1024.0f + 500;
		at[2] = 0;
		assert (AW_ActorsMoveTo (801 + i, 0, at, 90));
	}
	test_client->spawned = false;		/* the scene set-up's first tick: the change list waits for the spawn */
	chim_actors_tick ();
	test_client->spawned = true;
	command ("roomlookup", NULL);
	chim_actors_tick ();				/* the first frame in play: ApplyLoaded, 32 room lookups */
	command ("roomlookup", NULL);
	for (i=0 ; i<16 ; i++)
		assert (!e[i]->free && e[i]->v.origin[0] == 100.0f * i && e[i]->v.origin[1] == 500.0f);
	assert (AW_ActorsRoom () == 0);
	/* the answer is the same with either method on a whole (NUL-ended) text */
	room.entities = "{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n";
	later.entities = "{\n\"classname\" \"worldspawn\"\n}\n{\n\"classname\" \"info_player_start\"\n\"_aw_cell_int\" \"9\"\n}\n";
	guarded_room.entities = guarded_text ("{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"763\"\n}\n", 4);
	for (method=1 ; method>=0 ; method--)
	{
		command ("roomlookup", method ? "1" : "0");
		sv.worldmodel = &room;
		assert (AW_ActorsRoom () == 77);
		sv.worldmodel = &later;
		assert (AW_ActorsRoom () == 0);
		sv.worldmodel = &guarded_room;		/* the key inside the worldspawn: found before the text ends, either way */
		assert (AW_ActorsRoom () == 763);
	}
	command ("roomlookup", "1");
	sv.worldmodel = &town;
	assert (AW_ActorsRoom () == 0);
	sv.worldmodel = NULL;
	sv.name[0] = 0;
	puts ("arrival room lookups passed");
}

/* GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the combat layer's first-think hook (aw_combat.c AW_CombatEngage calls it
 * before it holds the actor's think): an actor spawned less than a tenth of a second ago (world.qc aw_npc: no box, not
 * solid, its first think aw_npc_floor pending) runs that think now, as SV_RunThink would; the QuakeC state of the caller
 * is kept; an actor that has stood up, or whose think is another, is left as it is */
extern void (*aw_combat_actor_stand)(struct edict_s *e) __attribute__((weak));
static void first_think (void)
{
	edict_t *e = ED_Alloc (), *caller = ED_Alloc ();
	printf ("the combat layer's first-think hook: %s\n", &aw_combat_actor_stand && aw_combat_actor_stand ?
		"bound by the actors" : "none");
	fflush (stdout);
	assert (&aw_combat_actor_stand && aw_combat_actor_stand);	/* bound by AW_ActorsInit */
	sv.time = 12.5;
	pr_global_struct->self = EDICT_TO_PROG(caller);
	pr_global_struct->other = EDICT_TO_PROG(&ents[1]);
	pr_global_struct->time = 11.0f;
	e->v.solid = SOLID_NOT;
	e->v.think = 2;				/* aw_npc_floor, a tenth of a second after the spawn */
	e->v.nextthink = 12.55f;
	aw_combat_actor_stand (e);
	printf ("an actor engaged before its first think: %d first think(s) run, solid %d, height %.2f\n", floor_thinks,
		(int)e->v.solid, e->v.maxs[2]);
	assert (floor_thinks == 1 && e->v.solid == SOLID_SLIDEBOX && e->v.maxs[2] == 33.25f);
	assert (e->v.think == 9 && e->v.nextthink == 13.0f);	/* its idle next, which the fight holds */
	assert (pr_global_struct->self == EDICT_TO_PROG(caller) && pr_global_struct->other == EDICT_TO_PROG(&ents[1]) &&
		pr_global_struct->time == 11.0f);
	aw_combat_actor_stand (e);			/* stood up: nothing runs again */
	assert (floor_thinks == 1);
	e->v.solid = SOLID_NOT;			/* not solid, its think another (a body, a hidden one) */
	aw_combat_actor_stand (e);
	e->v.think = 2;
	e->v.nextthink = 0;			/* its first think held already */
	aw_combat_actor_stand (e);
	e->v.think = 0;
	e->v.nextthink = 12.55f;		/* no think at all */
	aw_combat_actor_stand (e);
	assert (floor_thinks == 1 && e->v.solid == SOLID_NOT);
	ED_Free (e);
	ED_Free (caller);
	puts ("first think before a fight passed");
}

/* ---- the C library's malloc and free as the fixture sees them (linked with --wrap=malloc,--wrap=free): while
 * WATCHING, every block taken is noted and must be given back; while REFUSING, every request is refused. */
void *__real_malloc (size_t n);
void __real_free (void *p);
static int watching, refusing, taken, given_back;
static size_t largest;
static void *watched[16];
void *__wrap_malloc (size_t n)
{
	void *p;
	if (refusing)
		return NULL;
	p = __real_malloc (n);
	if (watching && p)
	{
		assert (taken < 16);
		watched[taken++] = p;
		if (n > largest)
			largest = n;
	}
	return p;
}
void __wrap_free (void *p)
{
	int i;
	for (i=0 ; p && i<taken ; i++)
		if (watched[i] == p)
		{
			watched[i] = NULL;
			given_back++;
		}
	__real_free (p);
}
static void watch (int on)
{
	if (on)
	{
		memset (watched, 0, sizeof(watched));
		taken = given_back = 0;
		largest = 0;
	}
	watching = on;
}

/* ENGINE-STATIC-BUFFER-AUDIT-75: "chim actors hash" takes its rows when it runs and gives them back on every way out,
 * prints the same lines and hash, and says "no memory" with no hash line when the memory is not there. Three actors
 * of the player's cell (one dead) and three of the next cell (not in a fight, so left out). */
static void hash_rows (void)
{
	static const float none[2] = {0, 0}, east[2] = {1024, 0};
	reset_level ();
	command ("budget", "0");
	chim_actors_join (0, 0, "frame", none);
	chim_actors_join (1, 0, "frame2", east);
	chim_actors_tick ();
	assert (actors_alive () == 6);
	{
		/* the first and the last actor of the cell trade references, so the lines are sorted, not listed in order */
		eval_t *a = NULL, *b = NULL, *v;
		int i;
		float t;
		for (i=2 ; i<sv.num_edicts ; i++)
			if ((v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL)
			{
				if (v->_float == 501)
					a = v;
				else if (v->_float == 503)
					b = v;
			}
		assert (a && b);
		t = a->_float; a->_float = b->_float; b->_float = t;
	}
	dead_ref = 502;
	watch (1);
	command ("hash", "first");
	watch (0);
	printf ("hash rows: %d block(s) taken, %d given back\n", taken, given_back);
	assert (taken >= 1 && given_back == taken);
	refusing = 1;
	command ("hash", "refused");
	refusing = 0;
	watch (1);
	command ("hash", "again");		/* the refusal changed nothing: the same lines and hash */
	watch (0);
	assert (taken >= 1 && given_back == taken);
	{
		/* no player: the command stops before it takes anything */
		client_t *keep = svs.clients;
		svs.clients = NULL;
		svs.maxclients = 0;
		watch (1);
		command ("hash", "noplayer");
		watch (0);
		svs.clients = keep;
		svs.maxclients = 1;
		assert (taken == 0);
	}
	dead_ref = 0;
	command ("budget", "1");
	puts ("hash rows passed");
}

/* ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77: a full entity table refuses an actor's spawn, names it and where on the
 * console, and the session goes on: a window cell's actor waits in the queue for a slot, a placed actor (a summon, a
 * follower, a script's placement) comes back as none, a room's levelled creature is not spawned. A slot freed a moment
 * ago waits its half second, as ED_Alloc's own rule. The engine before took the slot past the kept ones and, with the
 * table full, ended the session in ED_Alloc (here: its stub's assert, so the check aborts). */
int AW_ActorsEdictRoom (int spare);
/* an engine tree before the rule (AMIWIND_RUNTIME_SOURCE) has none to link: this stand-in keeps the same 74, so the
 * check runs on to its spawns there and fails on what the engine does, not on the link */
__attribute__((weak)) int AW_ActorsEdictRoom (int spare) {return spare > 74;}
static void filler (int i)
{
	memset (&ents[i], 0, sizeof(ents[i]));		/* not free, no class: some other entity of the map */
	memset (fields[i], 0, sizeof(fields[i]));
}
static void fill_to (int used)
{
	int i;
	for (i=2 ; i<used ; i++)
		if (i >= sv.num_edicts || ents[i].free)
			filler (i);
	sv.num_edicts = used;
}
static int with_ref (float ref)
{
	int i, n = 0;
	eval_t *v;
	for (i=2 ; i<sv.num_edicts ; i++)
		if (!ents[i].free && ents[i].v.classname && strcmp (pr_strings + ents[i].v.classname, "aw_levelled") &&
			(v = GetEdictFieldValue (&ents[i], "aw_ref")) != NULL && v->_float == ref)
			n++;
	return n;
}
static void levelled_point (edict_t *e, int list, float ref)
{
	eval_t *v = GetEdictFieldValue (e, "aw_ref");
	e->v.classname = NewString ("aw_levelled");
	e->v.origin[0] = 10.0f * list;
	e->v.origin[1] = 7.0f;
	e->v.origin[2] = 0;
	e->v.sounds = list;
	v->_float = ref;
	aw_levelled_entity (e);
}
static void full_table (void)
{
	static const float none[2] = {0, 0};
	static const char placed[] = "{\n\"classname\" \"aw_npc\"\n\"model\" \"progs/a_placed.mdl\"\n\"origin\" \"5 6 7\"\n"
		"\"aw_ref\" \"777\"\n\"aw_source_id\" \"placed_one\"\n}";
	int keep, list, gave = -1, i;
	edict_t *e;
	for (keep=0 ; !AW_ActorsEdictRoom (keep + 1) ; keep++)
		;
	printf ("full keep %d of %d\n", keep, MAX_EDICTS);
	reset_level ();
	strcpy (sv.name, "fullmap");
	aw_character.valid = 1;
	aw_character.level = 30;
	command ("clear", NULL);
	/* a room's levelled point that gives a creature, found while the table has room (its pick is kept) */
	for (list=0 ; list<4 && gave < 0 ; list++)
	{
		e = ED_Alloc ();
		levelled_point (e, list, 950 + list);
		ED_Free (e);
		if (with_ref (950 + list))
			gave = list;
		for (i=2 ; i<sv.num_edicts ; i++)
			ents[i].free = true;		/* the room is left */
	}
	assert (gave >= 0);
	printf ("full levelled list %d gives a creature\n", gave);
	reset_level ();
	command ("budget", "0");
	chim_actors_tick ();		/* the map's first tick (a new map drops the queue of the one before) */
	/* one actor more would leave fewer than KEEP slots: refused, kept in the queue, named once */
	fill_to (MAX_EDICTS - keep);
	chim_actors_join (0, 0, "frame", none);
	chim_actors_tick ();
	chim_actors_tick ();
	printf ("full alive %d used %d\n", actors_alive (), sv.num_edicts);
	/* a freed slot (no half second to wait): the nearest actor takes it, the next is refused */
	ents[10].free = true;
	ents[10].freetime = 0;
	chim_actors_tick ();
	printf ("full freed alive %d used %d\n", actors_alive (), sv.num_edicts);
	/* a slot freed 0.2 s ago waits its half second: refused until then */
	sv.time = 10;
	ents[11].free = true;
	ents[11].freetime = 9.8f;
	chim_actors_tick ();
	printf ("full waiting alive %d\n", actors_alive ());
	sv.time = 10.6;
	chim_actors_tick ();
	printf ("full waited alive %d used %d\n", actors_alive (), sv.num_edicts);
	/* the table full to its last slot */
	fill_to (MAX_EDICTS);
	e = AW_ActorsSpawnVisitor (placed, sizeof(placed) - 1);
	printf ("full placed %s used %d\n", e ? "spawned" : "refused", sv.num_edicts);
	levelled_point (&ents[12], gave, 950 + gave);
	printf ("full levelled %s used %d\n", with_ref (950 + gave) ? "spawned" : "refused", sv.num_edicts);
	command ("list", NULL);
	sv.time = 0;
	command ("budget", "1");
	puts ("full table passed");
}

int main (int argc, char **argv)
{
	static client_t client;
	setvbuf (stdout, NULL, _IONBF, 0);		/* every line reaches the test even when a check aborts */
	assert (argc >= 4);
	table_path = argv[2];
	frame_path = argv[3];
	frame2_path = argc > 5 ? argv[5] : argv[3];
	sv.active = true;
	sv.edicts = ents;
	sv.num_edicts = 2;
	sv.state = ss_active;
	svs.clients = &client;
	client.active = true;
	client.spawned = true;		/* in play (the change list waits for it, ACTOR-DEAD-RESPAWN-INTERIOR-65) */
	svs.maxclients = 1;
	test_client = &client;
	client.edict = &ents[1];
	ents[1].v.origin[0] = 0;
	ents[1].v.origin[1] = 0;
	AW_ActorsInit ();
	if (!strcmp (argv[1], "queue"))
		queue_and_budget ();
	else if (!strcmp (argv[1], "warm"))
	{
		warm_order (0);
		warm_order (1);
	}
	else if (!strcmp (argv[1], "lazy"))
		lazy_movers ();
	else if (!strcmp (argv[1], "table"))
		table_entries ();
	else if (!strcmp (argv[1], "home"))
		home_frame ();
	else if (!strcmp (argv[1], "save"))
		save_round_trip ();
	else if (!strcmp (argv[1], "disabled"))
		disabled_actor ();
	else if (!strcmp (argv[1], "roll"))
		roll ((unsigned)atoi (argv[4]));
	else if (!strcmp (argv[1], "room"))
		room_levelled ();
	else if (!strcmp (argv[1], "basemodel"))
		base_model ();
	else if (!strcmp (argv[1], "baseeach"))
		base_each ();
	else if (!strcmp (argv[1], "named"))
		named_lists ();
	else if (!strcmp (argv[1], "deadstay"))
		dead_stay_dead ();
	else if (!strcmp (argv[1], "loadrows"))
		load_rows ();
	else if (!strcmp (argv[1], "corpse"))
		corpse_rules ();
	else if (!strcmp (argv[1], "outdoorcorpse"))
		outdoor_corpse ();
	else if (!strcmp (argv[1], "dispose"))
		dispose_rules ();
	else if (!strcmp (argv[1], "summonref"))
		summon_by_reference ();
	else if (!strcmp (argv[1], "homejoin"))
		home_join ((unsigned)atoi (argv[4]));
	else if (!strcmp (argv[1], "samemap"))
		same_map ((unsigned)atoi (argv[4]));
	else if (!strcmp (argv[1], "near"))
		creatures_near ();
	else if (!strcmp (argv[1], "arrivalroom"))
		arrival_room ();
	else if (!strcmp (argv[1], "firstthink"))
		first_think ();
	else if (!strcmp (argv[1], "hashrows"))
		hash_rows ();
	else if (!strcmp (argv[1], "loadjoin"))
		load_join ((unsigned)atoi (argv[4]), argc > 6 ? (unsigned)atoi (argv[6]) : 0);
	else if (!strcmp (argv[1], "seam"))
		seam_case ((unsigned)atoi (argv[4]));
	else if (!strcmp (argv[1], "full"))
		full_table ();
	else if (!strcmp (argv[1], "reroll"))
	{
		reroll_passes ((unsigned)atoi (argv[4]), "1");
		reroll_passes ((unsigned)atoi (argv[4]), "0");
	}
	else
		return 2;
	return 0;
}
