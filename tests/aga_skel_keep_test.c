/* SPDX-License-Identifier: GPL-2.0-or-later
 * ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76 (v0.0.76): the real animation table store (aw_skel.c, aw_skel_load.c), its
 * engine side (aw_skel_release.c: the map change, the make-room, the announcement of a slot given to another table) and
 * the real animation kit (aw_animkit.c: the forced groups, the picks at the send) over the builder's own tables
 * (tools/skeletal_actor.py write_table), written by tests/test_anim_table_keep.py into the folder given as the first
 * argument. The rest of the engine is stood in for here: the model cache (a model is in memory or not; drawn again, it is
 * read again and links its table by name, as model.c and AW_SkelLinkAlias do), the edicts, the clock, the follow and
 * fight reads (aw_ambient.c AW_AmbientChaseOf and AW_AmbientLeaderOf, aw_combat.c AW_CombatTargetOf) and every other
 * module as a no-op. A pursuit moves after the player (the chase) but is on no side in a fight (the leader read gives
 * NULL for it, GUARDS-FIGHT-EACH-OTHER-65): the stay's pursuer keeps its table only by the chase.
 *
 * The second argument is the phase:
 *  door   the player goes through a door with a companion and his summon (what aw_mwhost.c followers() carries), an escort
 *         and a pursuer behind (they go through no door: OpenMW and the original), then the map change (Mod_ClearAll, the
 *         new map's models, R_NewMap) and the arrival: the carried tables kept, no file read for them;
 *  stay   in the middle of a stay, out of view, a companion, an escort, a pursuer and a fighter of the player, a guard
 *         pursuing someone else and a stranger, while more kinds are met than the store has slots: the tables of those
 *         moving after the player kept, the others' slots given to other kinds; then the runner's run group, and after
 *         the whole store given back (a room's growth) the pursuer's;
 *  state  actors out of view whose table slots go to other kinds while one casts, one plays a scripted loop, one walks
 *         and two run (a pursuer of someone else, a fighter): once drawn again, the cast plays to its stop once and the
 *         caster's think comes back, the loop goes on, the walker walks, the runners run, health and speed unchanged.
 * Every check prints "ok: ..." or "FAILED: ..."; the last line counts the failures. */
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_animkit.h"
#include "aw_animpick.h"
#include "aw_skel.h"
#include "aw_combat.h"
#include "aw_items.h"
#include "aw_fastrelease.h"
#include <assert.h>
#include <math.h>
#include <stdarg.h>
#include <strings.h>

/* the engine's crossing (ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76): absent before it (weak), so this file builds there */
void AW_SkelCrossing (edict_t *e) __attribute__((weak));
void AW_SkelCrossingEnd (void) __attribute__((weak));
const aw_skel_table_t *AW_SkelTableLoaded (const char *name);
unsigned long AW_SkelTablesRelease (void);
void AW_SkelTablesBytes (unsigned long *held, unsigned long *disk, unsigned long *index);
void AW_AnimPickServerReset (void);
struct edict_s *AW_AmbientLeaderOf (struct edict_s *e);
struct edict_s *AW_AmbientChaseOf (struct edict_s *e);

static int failed;
static void check (int ok, const char *fmt, ...)
{
	va_list a;
	printf ("%s: ", ok ? "ok" : "FAILED");
	va_start (a, fmt);
	vprintf (fmt, a);
	va_end (a);
	printf ("\n");
	if (!ok)
		failed++;
}

/* ---- the files: every open counted by name (common.c COM_FOpenFile) ---- */
static const char *dir;
#define NAMES	256
static struct {char name[64]; int opens;} opened[NAMES];
static int opens_total;
static int *opens_of (const char *name)
{
	int i;
	for (i=0 ; i<NAMES && opened[i].name[0] && strcmp (opened[i].name, name) ; i++)
		;
	assert (i < NAMES);
	if (!opened[i].name[0])
		snprintf (opened[i].name, sizeof(opened[i].name), "%s", name);
	return &opened[i].opens;
}
int COM_FOpenFile (char *name, FILE **file)
{
	char path[512];
	long size;
	snprintf (path, sizeof(path), "%s/%s", dir, name);
	*file = fopen (path, "rb");
	if (!*file)
		return -1;
	(*opens_of (name))++;
	opens_total++;
	fseek (*file, 0, SEEK_END);
	size = ftell (*file);
	fseek (*file, 0, SEEK_SET);
	return (int)size;
}
static char last_newmap[512];
void Con_Printf (char *fmt, ...)
{
	char line[1024];
	va_list a;
	va_start (a, fmt);
	vsnprintf (line, sizeof(line), fmt, a);
	va_end (a);
	printf ("console: %s", line);
	if (!strncmp (line, "Animation tables at the map change", 34))
	{
		size_t n = strlen (last_newmap);
		snprintf (last_newmap + n, sizeof(last_newmap) - n, "%s", line);
	}
}

/* ---- the models: in memory or not; drawn again, read again (model.c), linking its table by name ---- */
#define MODELS		240
#define PLAYER_MODEL	1
#define KIND_MODEL(k)	((k) + 10)
static model_t models[MODELS];
static aliashdr_t headers[MODELS];
static char model_table[MODELS][48];
static int model_reads[MODELS];
int mod_numknown = MODELS;
model_t *Mod_Known (int i) {return &models[i];}
void *Mod_Extradata (model_t *m)
{
	int i = (int)(m - models);
	if (!m->cache.data)
	{
		const aw_skel_table_t *t = AW_SkelTableFor (model_table[i]);
		memset (&headers[i], 0, sizeof(headers[i]));
		headers[i].aw_skel = t ? 1 : 0;
		headers[i].aw_skel_table = t;
		m->cache.data = &headers[i];
		model_reads[i]++;
	}
	return m->cache.data;
}
void *Cache_Check (cache_user_t *c) {return c->data;}
void *Cache_Resident (cache_user_t *c) {return c->data;}
void Cache_Free (cache_user_t *c) {c->data = NULL;}
static void evict (int mi) {models[mi].cache.data = NULL;}
static void evict_all_but_player (void)		/* model.c Mod_ClearAll: the kept parts stay */
{
	int i;
	for (i=0 ; i<MODELS ; i++)
		if (i != PLAYER_MODEL)
			evict (i);
}

/* ---- the server: edicts, the player, the clock ---- */
#define EDICTS	32
server_t sv;
server_static_t svs;
client_state_t cl;
entity_t cl_entities[MAX_EDICTS];
static client_t client;
static edict_t edicts[EDICTS];
static char strings[] = "\0aw_npc\0player";
char *pr_strings = strings;
double realtime;
vec3_t vec3_origin;
edict_t *EDICT_NUM (int n) {assert (n >= 0 && n < EDICTS); return &edicts[n];}
int NUM_FOR_EDICT (edict_t *e) {return (int)(e - edicts);}
static double now = 1.0;
double AW_WorldClock (void) {return now;}

/* the follow and fight reads the engine already has (aw_ambient.c, aw_combat.c), as each actor's state here sets them:
 * LEADER the one it moves after by a follow, an escort or a pursuit (AW_AmbientChaseOf); PURSUES a guard's pursuit,
 * which sides with no one in a fight (AW_AmbientLeaderOf: NULL for it; OpenMW aipackage.hpp 41, AiPursue keeps
 * mSideWithTarget false) */
static edict_t *leader[EDICTS];
static int fights_you[EDICTS], pursues[EDICTS];
struct edict_s *AW_AmbientChaseOf (struct edict_s *e) {return leader[NUM_FOR_EDICT (e)];}
struct edict_s *AW_AmbientLeaderOf (struct edict_s *e) {int n = NUM_FOR_EDICT (e); return pursues[n] ? NULL : leader[n];}
struct edict_s *AW_CombatTargetOf (struct edict_s *e, int *fights_player)
{
	if (fights_player)
		*fights_player = fights_you[NUM_FOR_EDICT (e)];
	return NULL;
}
static aw_fighter_t fighter_sheet;
static edict_t *fighter;
const aw_fighter_t *AW_CombatFighter (struct edict_s *e) {return e && e == fighter ? &fighter_sheet : NULL;}

/* the layout's engine groups the drivers set frames in: idle 0..9, walk 10..19, run 20..29 */
static aw_anim_t layout;
const aw_anim_t *AW_AnimOf (struct edict_s *e) {(void)e; return &layout;}
#define DRIVER_IDLE	2
#define DRIVER_WALK	12
#define DRIVER_RUN	22

/* every slot given to another table, as the engine's forgets hear it (aw_skel_release.c AW_SkelRebound) */
#define REBINDS	1024
static const void *rebound[REBINDS];
static int rebinds, whole_store_given_back;
void AW_ItemsTableForget (const void *t)
{
	if (!t)
		whole_store_given_back++;
	else if (rebinds < REBINDS)
		rebound[rebinds++] = t;
}
static int announced (const void *t)
{
	int i;
	for (i=0 ; i<rebinds ; i++)
		if (rebound[i] == t)
			return 1;
	return 0;
}

/* ---- the rest of the engine: no-ops ---- */
cvar_t aw_cache_peek = {"aw_cache_peek", "1"};
const char *const aw_anim_group_names[AW_ANIM_GROUPS] = {"idle"};
int aw_anim_kit_enabled;
float aw_anim_kit_speed = 1;
int (*R_AliasTorsoLayer) (const entity_t *e, float *layer_frame, int *root);
int (*aw_items_torso_layer) (edict_t *actor, float *layer_frame, int *root);
void (*aw_items_spawned) (edict_t *actor);
int (*aw_items_storm_frame) (int entity, float *frame);
float (*aw_combat_shot_release) (int weapon);
void (*aw_player_steps) (void);
int (*aw_alias_skel_link) (aliashdr_t *h, byte *block, long size, int verts, int *frames);
unsigned long (*r_alias_fast_largest) (void);
void (*r_skel_newmap) (void);
int AW_AnimAdvance (const aw_anim_t *a, aw_anim_play_t *p, int group, float dt, float rate, unsigned long *crossed)
{(void)a; (void)p; (void)group; (void)dt; (void)rate; (void)crossed; return 0;}
int AW_AnimMedium (struct edict_s *e) {(void)e; return 0;}
int AW_AnimMoving (struct edict_s *e) {(void)e; return 0;}
void AW_AnimSounds (struct edict_s *e, const aw_anim_t *a, int group, unsigned long crossed, int medium)
{(void)e; (void)a; (void)group; (void)crossed; (void)medium;}
int AW_CombatAttackType (struct edict_s *e) {(void)e; return 0;}
int AW_CombatHitClock (edict_t *e, float *seconds, float *progress) {(void)e; (void)seconds; (void)progress; return 0;}
static int draws[EDICTS];	/* a draw begun: the weapon held out of the hand until its attach key (aw_animkit.c drive) */
void AW_CombatItemsInHand (edict_t *e, int in_hand) {if (!in_hand) draws[NUM_FOR_EDICT (e)]++;}
int AW_CombatKnockState (edict_t *e) {(void)e; return 0;}
void AW_CombatSheathed (edict_t *e) {(void)e;}
void AW_CombatSpellHand (edict_t *e, int in_hand) {(void)e; (void)in_hand;}
int AW_CombatSpellStance (edict_t *e) {(void)e; return 0;}
float AW_CombatShotReleaseShare (int from, int release, int to, int frames)
{(void)from; (void)release; (void)to; (void)frames; return 0;}
int AW_CombatSwingClock (edict_t *e, float *seconds, float *hit, float *progress)
{(void)e; (void)seconds; (void)hit; (void)progress; return 0;}
float AW_CombatSwingStrength (edict_t *e) {(void)e; return -1;}
int AW_CombatWieldType (edict_t *e) {(void)e; return -100;}
void AW_CycleItemsFrame (void) {}
void AW_FaceTrackTableForget (const void *t) {(void)t;}
unsigned long AW_FastLargest (void) {return 0;}
int AW_FastReleaseRegister (const char *name, aw_fast_release_t fn) {(void)name; (void)fn; return 1;}
void AW_HalloweenTableForget (const void *t) {(void)t;}
void AW_HandsTick (void) {}
void AW_InventoryPreviewTableForget (const void *t) {(void)t;}
unsigned long AW_ItemsHeldScaled (void) {return 0;}
void AW_ItemsHide (struct edict_s *items[AW_ITEMS_KINDS]) {(void)items;}
int AW_ItemsKinds (struct edict_s *actor) {(void)actor; return 0;}
void AW_ItemsOwnCounts (unsigned long out[3]) {out[0] = out[1] = out[2] = 0;}
void AW_ItemsPreSendCount (unsigned long *sets, unsigned long *lights, float *far_units, int *shown_now)
{*sets = *lights = 0; *far_units = 0; *shown_now = 0;}
int AW_ItemsShow (struct edict_s *actor, struct edict_s *out[AW_ITEMS_KINDS]) {(void)actor; (void)out; return 0;}
unsigned long AW_ItemsStickArmed (void) {return 0;}
int AW_ItemsStormFrame (const void *skel_table, int frame) {(void)skel_table; (void)frame; return 1;}
int AW_ItemsTables (edict_t *actor, int counts[11], const char **model, int info[3])
{(void)actor; (void)counts; (void)model; (void)info; return 0;}
int AW_ItemsTorsoRoot (const model_t *m, const void *skel_table) {(void)m; (void)skel_table; return -1;}
void AW_ItemsUpdate (struct edict_s *actor, struct edict_s *items[AW_ITEMS_KINDS]) {(void)actor; (void)items;}
int AW_MwscriptCreatureNotBiped (struct edict_s *e) {(void)e; return 0;}
int AW_MwscriptForcedSneak (struct edict_s *e) {(void)e; return 0;}
int AW_MwscriptKeySound (edict_t *e, const char *id) {(void)e; (void)id; return 0;}
int AW_MwscriptWeaponType (struct edict_s *e) {(void)e; return -1;}
int AW_MwscriptWerewolfNpc (struct edict_s *e) {(void)e; return 0;}
int AW_MwscriptWerewolfNpcs (void) {return 0;}
edict_t *AW_NPCTargetReach (edict_t *player, vec3_t angles, float reach) {(void)player; (void)angles; (void)reach; return NULL;}
void AW_SkelCastSound (edict_t *e, const aw_skel_table_t *t, int group, int from, int to)
{(void)e; (void)t; (void)group; (void)from; (void)to;}
const aw_skel_table_t *AW_ViewBodyTable (void) {return NULL;}
const aw_skel_table_t *AW_ViewHandsTable (void) {return NULL;}
void AW_ViewTableForget (const void *t) {(void)t;}
void AW_ViewWereNpcSend (int what, int entity) {(void)what; (void)entity;}
const aw_skel_table_t *AW_ViewWereNpcTable (void) {return NULL;}
int AW_WeatherStorm (float dir[2]) {dir[0] = dir[1] = 0; return 0;}
void AngleVectors (vec3_t angles, vec3_t forward, vec3_t right, vec3_t up)
{(void)angles; memset (forward, 0, sizeof(vec3_t)); memset (right, 0, sizeof(vec3_t)); memset (up, 0, sizeof(vec3_t));}
void Cmd_AddCommand (char *cmd_name, xcommand_t function) {(void)cmd_name; (void)function;}
int Cmd_Argc (void) {return 0;}
char *Cmd_Argv (int arg) {(void)arg; return "";}
void Cvar_RegisterVariable (cvar_t *variable) {variable->value = (float)atof (variable->string);}
void Cvar_SetValue (char *var_name, float value) {(void)var_name; (void)value;}
float Q_CosRad (float radians) {return cosf (radians);}
float Q_SinRad (float radians) {return sinf (radians);}
int Q_atoi (char *str) {return atoi (str);}
int Q_snprintf (char *out, size_t size, const char *format, ...)
{
	va_list a;
	int n;
	va_start (a, format);
	n = vsnprintf (out, size, format, a);
	va_end (a);
	return n;
}
int Q_strcasecmp (char *s1, char *s2) {return strcasecmp (s1, s2);}
int Q_strncasecmp (char *s1, char *s2, int n) {return strncasecmp (s1, s2, (size_t)n);}
unsigned long R_AliasPoseCacheRelease (void) {return 0;}
void R_AliasPoseTableForget (const void *t) {(void)t;}
void SV_LinkEdict (edict_t *ent, qboolean touch_triggers) {(void)ent; (void)touch_triggers;}
trace_t SV_Move (vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, int type, edict_t *passedict)
{
	trace_t t;
	(void)start; (void)mins; (void)maxs; (void)end; (void)type; (void)passedict;
	memset (&t, 0, sizeof(t));
	t.fraction = 1;
	return t;
}
void VectorMA (vec3_t veca, float scale, vec3_t vecb, vec3_t vecc)
{vecc[0] = veca[0] + scale * vecb[0]; vecc[1] = veca[1] + scale * vecb[1]; vecc[2] = veca[2] + scale * vecb[2];}
void VectorScale (vec3_t in, vec_t scale, vec3_t out) {out[0] = in[0] * scale; out[1] = in[1] * scale; out[2] = in[2] * scale;}
float anglemod (float a) {return a;}

/* ---- the world ---- */
static const char *kind (int k)	/* eight names in turn: two in one call never share a buffer */
{
	static char names[8][48];
	static int next;
	char *n = names[next++ & 7];
	snprintf (n, 48, "progs/k_%03d.awsk", k);
	return n;
}
static int same_vec (const vec3_t a, const vec3_t b) {return a[0] == b[0] && a[1] == b[1] && a[2] == b[2];}
static void world (void)
{
	int i;
	memset (&layout, 0, sizeof(layout));
	layout.from_layout = 1;
	layout.g[AW_ANIM_IDLE].base = 0;
	layout.g[AW_ANIM_WALK].base = 10;
	layout.g[AW_ANIM_RUN].base = 20;
	layout.g[AW_ANIM_IDLE].count = layout.g[AW_ANIM_WALK].count = layout.g[AW_ANIM_RUN].count = 10;
	layout.g[AW_ANIM_IDLE].present = layout.g[AW_ANIM_WALK].present = layout.g[AW_ANIM_RUN].present = 1;
	layout.g[AW_ANIM_IDLE].step = layout.g[AW_ANIM_WALK].step = layout.g[AW_ANIM_RUN].step = .1f;
	for (i=1 ; i<MODELS ; i++)
	{
		models[i].type = mod_alias;
		snprintf (models[i].name, sizeof(models[i].name), "progs/m_%03d.mdl", i);
		snprintf (model_table[i], sizeof(model_table[i]), "%s", i == PLAYER_MODEL ? "progs/human.awsk" :
			i >= KIND_MODEL (0) ? kind (i - KIND_MODEL (0)) : "progs/human.awsk");
		if (i < MAX_MODELS)
			sv.models[i] = &models[i];
	}
	sv.active = true;
	sv.worldmodel = &models[0];
	sv.edicts = edicts;
	sv.num_edicts = EDICTS;
	for (i=0 ; i<EDICTS ; i++)
		edicts[i].free = i < 2 ? false : true;	/* the world and the player */
	client.edict = &edicts[1];
	svs.clients = &client;
	svs.maxclients = 1;
	edicts[1].v.modelindex = PLAYER_MODEL;
	edicts[1].v.classname = 8;	/* "player" */
	Mod_Extradata (&models[PLAYER_MODEL]);	/* the player's kept body: pinned, never flushed */
	realtime = sv.time = now;
	AW_AnimKitInit ();
}
static edict_t *place (int n, int k, float frame)
{
	edict_t *e = &edicts[n];
	memset (&e->v, 0, sizeof(e->v));
	e->free = false;
	e->v.classname = 1;		/* "aw_npc" */
	e->v.modelindex = (float)KIND_MODEL (k);
	e->v.frame = frame;
	e->v.health = 100;
	e->v.nextthink = (float)now + .1f;
	Mod_Extradata (&models[KIND_MODEL (k)]);
	return e;
}
static const void *table_now (edict_t *e)
{
	const aliashdr_t *h = (const aliashdr_t *)models[(int)e->v.modelindex].cache.data;
	return h ? h->aw_skel_table : NULL;
}
static float sent_frame[EDICTS];
static char sent_group[EDICTS][AW_PICK_NAME];
static void send (void)		/* sv_main.c: the picks just before the frames go out, the drivers' frames back after */
{
	int i;
	AW_AnimPickPreSend ();
	for (i=2 ; i<EDICTS ; i++)
	{
		sent_frame[i] = edicts[i].v.frame;
		if (!AW_AnimPickGroup (&edicts[i], sent_group[i], sizeof(sent_group[i])))
			sent_group[i][0] = 0;
	}
	AW_AnimPickPostSend ();
}
static void tick (float dt)
{
	now += dt;
	realtime = sv.time = now;
	AW_AnimKitTick ();
	send ();
}
static void draw_all (int from, int to)	/* in view: each model in memory again (read again if it had left) */
{
	int n;
	for (n=from ; n<=to ; n++)
		if (!edicts[n].free)
			Mod_Extradata (&models[(int)edicts[n].v.modelindex]);
}
/* kinds met while walking on: each drawn when first seen and left behind, until every table in WATCH was announced */
static int meet_kinds (int first, int limit, const void *const *watch, int count)
{
	int k, i, all;
	for (k=first ; k<first+limit ; k++)
	{
		for (all=1, i=0 ; i<count ; i++)
			if (watch[i] && !announced (watch[i]))
				all = 0;
		if (all && count)
			break;
		Mod_Extradata (&models[KIND_MODEL (k)]);
		evict (KIND_MODEL (k));
	}
	return k - first;
}

/* ---- door ---- */
static void door (void)
{
	edict_t *companion, *summon, *escort, *pursuer, *resident;
	const void *t_companion, *t_summon, *t_escort, *t_pursuer;
	int before_companion, before_summon, crossing = AW_SkelCrossing != NULL && AW_SkelCrossingEnd != NULL, i;
	unsigned long held, disk, index;
	printf ("the engine's crossing: %s\n", crossing ? "present" : "absent (the engine before v0.0.76)");
	companion = place (2, 100, DRIVER_IDLE);	/* a beast's table the player's does not share */
	summon = place (3, 101, DRIVER_IDLE);
	escort = place (4, 102, DRIVER_WALK);
	pursuer = place (5, 103, DRIVER_RUN);
	resident = place (6, 104, DRIVER_IDLE);
	leader[2] = leader[3] = leader[4] = leader[5] = &edicts[1];
	pursues[5] = 1;		/* the pursuer: no side in a fight */
	(void)resident;
	for (i=0 ; i<4 ; i++)
		tick (.05f);
	t_companion = table_now (companion);
	t_summon = table_now (summon);
	t_escort = table_now (escort);
	t_pursuer = table_now (pursuer);
	/* the door (aw_scene.c load_scene -> aw_mwhost.c followers(p,1)): the follower and the summon go along; the escort
	 * and the pursuer stay (aw_ambient.c AW_AmbientFollowerChoice: AW_FOLLOWER_ESCORTS, AW_FOLLOWER_PURSUES) */
	if (crossing)
	{
		AW_SkelCrossing (companion);
		AW_SkelCrossing (summon);
	}
	/* the map change: Host_ClearMemory -> Mod_ClearAll, the old edicts gone, the new map's models (cl_parse.c), R_NewMap */
	evict_all_but_player ();
	for (i=2 ; i<EDICTS ; i++)
		edicts[i].free = true;
	memset (leader, 0, sizeof(leader));
	AW_AnimPickServerReset ();
	place (7, 105, DRIVER_IDLE);		/* the new map's own resident */
	before_companion = *opens_of (kind (100));
	before_summon = *opens_of (kind (101));
	last_newmap[0] = 0;
	assert (r_skel_newmap);
	r_skel_newmap ();
	printf ("the map change said: %s", last_newmap[0] ? last_newmap : "(nothing)\n");
	check (AW_SkelTableLoaded (kind (100)) == t_companion, "the companion's table kept through the map change (%s)",
		AW_SkelTableLoaded (kind (100)) ? "held" : "given back");
	check (AW_SkelTableLoaded (kind (101)) == t_summon, "the player's summon's table kept through the map change (%s)",
		AW_SkelTableLoaded (kind (101)) ? "held" : "given back");
	/* the escort and the pursuer stayed in the place left: their tables go with it */
	printf ("the escort's table (it goes through no door): %s; the pursuer's: %s\n",
		AW_SkelTableLoaded (kind (102)) ? "held" : "given back", AW_SkelTableLoaded (kind (103)) ? "held" : "given back");
	check (!AW_SkelTableLoaded (kind (102)) && !AW_SkelTableLoaded (kind (103)) && t_escort && t_pursuer,
		"the escort's and the pursuer's tables, left behind with them, given back");
	/* the arrival (followers(p,0)): each carried follower spawned beside the player, its model read, its table linked */
	if (crossing)
		AW_SkelCrossingEnd ();
	companion = place (2, 100, DRIVER_RUN);
	leader[2] = &edicts[1];
	summon = place (3, 101, DRIVER_RUN);	/* the summon back at its summoner (aw_mwhost.c summons_tick) */
	leader[3] = &edicts[1];
	check (*opens_of (kind (100)) == before_companion, "the companion's table file not read again at its arrival (%d reads)",
		*opens_of (kind (100)) - before_companion);
	check (*opens_of (kind (101)) == before_summon, "the summon's table file not read again at its return (%d reads)",
		*opens_of (kind (101)) - before_summon);
	check (table_now (companion) == t_companion && table_now (summon) == t_summon,
		"the companion and the summon on the very tables they had before the door");
	/* keeping up with the player after the door: the run group (aw_animkit.c drive: run from the driver's group) */
	for (i=0 ; i<6 ; i++)
		tick (.05f);
	check (!strncmp (sent_group[2], "run", 3) && !strncmp (sent_group[3], "run", 3),
		"after the door the companion and the summon keeping up play the run group (%s, %s)", sent_group[2], sent_group[3]);
	AW_SkelTablesBytes (&held, &disk, &index);
	printf ("after the arrival: index %lu bytes, frames %lu bytes held; table file reads in all %d\n", index, held,
		opens_total);
}

/* ---- stay ---- */
static void stay (void)
{
	edict_t *e[6];
	const void *t[6], *watch[2];
	static const char *const who[6] = {"companion", "escort", "pursuer", "fighter", "guard pursuing another", "stranger"};
	int i, met, reads[6], kept;
	unsigned long held, disk, index;
	for (i=0 ; i<6 ; i++)
		e[i] = place (2 + i, 110 + i, i == 2 || i == 3 || i == 4 ? DRIVER_RUN : i == 1 ? DRIVER_WALK : DRIVER_IDLE);
	leader[2] = leader[3] = leader[4] = &edicts[1];	/* follows, escorts, pursues the player (AW_AmbientChaseOf) */
	pursues[4] = 1;						/* the pursuer is on no side (AW_AmbientLeaderOf NULL) */
	fights_you[5] = 1;					/* fights the player (AW_CombatTargetOf) */
	leader[6] = &edicts[9];					/* a guard after someone else */
	pursues[6] = 1;
	edicts[9].free = false;
	for (i=0 ; i<5 ; i++)
		tick (.05f);
	for (i=0 ; i<6 ; i++)
		t[i] = table_now (e[i]);
	check (!strncmp (sent_group[6], "run", 3), "the guard pursuing someone plays the run group before (%s)", sent_group[6]);
	/* out of view: every one of their models leaves the cache (an exterior walk meets more) */
	for (i=0 ; i<6 ; i++)
		evict ((int)e[i]->v.modelindex);
	watch[0] = t[4];
	watch[1] = t[5];
	met = meet_kinds (0, 100, watch, 2);
	printf ("kinds met in the stay before the stranger's and the guard's slots went to others: %d (%d slots)\n", met, 64);
	for (i=0 ; i<6 ; i++)
		reads[i] = *opens_of (kind (110 + i));
	draw_all (2, 7);
	for (kept=0, i=0 ; i<4 ; i++)
	{
		int same = table_now (e[i]) == t[i] && !announced (t[i]) && *opens_of (kind (110 + i)) == reads[i];
		kept += same;
		check (same, "the %s's table kept while it moves after the player out of view (slot %s, %d reads on its return)",
			who[i], announced (t[i]) ? "given to another kind" : "its own", *opens_of (kind (110 + i)) - reads[i]);
	}
	check (announced (t[4]) && announced (t[5]), "the guard's and the stranger's slots went to other kinds (%s, %s)",
		announced (t[4]) ? "yes" : "no", announced (t[5]) ? "yes" : "no");
	for (i=0 ; i<6 ; i++)
		tick (.05f);
	check (!strncmp (sent_group[4], "run", 3), "the pursuer plays the run group (%s)", sent_group[4]);
	check (!strncmp (sent_group[5], "run", 3), "the fighter plays the run group (%s)", sent_group[5]);
	check (!strncmp (sent_group[6], "run", 3), "the guard pursuing someone plays the run group after its slot went to "
		"another kind (%s)", sent_group[6]);
	check (!strncmp (sent_group[3], "walk", 4), "the escort walking plays the walk group (%s)", sent_group[3]);
	/* a room's growth gives the whole store back (aw_skel_release.c AW_SkelReleaseAll): the pursuer runs on after it */
	evict_all_but_player ();
	AW_SkelTablesRelease ();
	draw_all (2, 7);
	for (i=0 ; i<6 ; i++)
		tick (.05f);
	check (whole_store_given_back > 0 && !strncmp (sent_group[4], "run", 3),
		"after the whole store given back, the pursuer plays the run group (%s)", sent_group[4]);
	AW_SkelTablesBytes (&held, &disk, &index);
	printf ("kept for the actors moving after the player: %d of 4; index %lu bytes, frames %lu bytes held\n", kept, index,
		held);
}

/* ---- state ---- */
static void state (void)
{
	edict_t *caster, *looper, *walker, *runner, *fighting;
	const void *watch[5];
	float release, before_frame, cast_stop_seen = 0, think_back_at = -1, think_after;
	int i, met, loop_kept = 1, loop_frames = 0, caster_moved = 0, groups_seen = 0;
	vec3_t speed = {0, 120, 0};
	caster = place (2, 120, DRIVER_IDLE);
	looper = place (3, 121, DRIVER_IDLE);
	walker = place (4, 122, DRIVER_WALK);
	runner = place (5, 123, DRIVER_RUN);
	fighting = place (6, 124, DRIVER_RUN);
	fighter = fighting;
	leader[5] = &edicts[9];		/* pursuing someone else: no one keeps its table */
	pursues[5] = 1;
	edicts[9].free = false;
	caster->v.health = 37;		/* wounded */
	VectorCopy (speed, runner->v.velocity);
	VectorCopy (speed, fighting->v.velocity);
	for (i=0 ; i<12 ; i++)		/* the fighter's draw of its fists first (handtohand: equip start to stop) */
		tick (.05f);
	check (!strncmp (sent_group[4], "walk", 4) && !strncmp (sent_group[5], "run", 3) && !strncmp (sent_group[6], "run", 3),
		"before: the walker walks, the pursuer and the fighter run (%s, %s, %s)", sent_group[4], sent_group[5],
		sent_group[6]);
	check (draws[6] == 1, "before: the fighter drew its fists once (%d)", draws[6]);
	/* a script's LoopGroup on the looper (aw_mwhost.c LoopGroup -> AW_AnimPickScripted), 50 more plays */
	check (AW_AnimPickScripted (looper, "idle2", 50), "the looper's scripted loop started");
	for (i=0 ; i<3 ; i++)
		tick (.05f);
	check (!strcmp (sent_group[3], "idle2") && sent_frame[3] >= 20 && sent_frame[3] <= 39,
		"before: the looper plays its scripted group (%s, frame %.0f)", sent_group[3], sent_frame[3]);
	/* the caster's spell (aw_magic.c animate / aw_combat.c start_cast -> AW_AnimKitCast): its think held for the cast */
	release = AW_AnimKitCast (caster, "self");
	check (release > 0 && caster->v.nextthink == 0, "the cast started: its release in %.3f s, its think held (%.2f)",
		release, caster->v.nextthink);
	tick (.05f);
	/* all five out of view, and the walk goes on: more kinds met than there are slots */
	watch[0] = table_now (caster);
	watch[1] = table_now (looper);
	watch[2] = table_now (walker);
	watch[3] = table_now (runner);
	watch[4] = table_now (fighting);
	for (i=2 ; i<=6 ; i++)
		evict ((int)edicts[i].v.modelindex);
	met = meet_kinds (0, 110, watch, 5);
	check (announced (watch[0]) && announced (watch[1]) && announced (watch[2]) && announced (watch[3]) &&
		announced (watch[4]), "every one of the five tables' slots went to another kind (%d kinds met)", met);
	/* back in view: their models read again, their tables with them */
	draw_all (2, 6);
	before_frame = caster->v.frame;
	for (i=0 ; i<80 ; i++)		/* 4 seconds */
	{
		tick (.05f);
		if (caster->v.frame != before_frame)
			caster_moved = 1;
		if (caster->v.frame >= 79 && cast_stop_seen == 0)
			cast_stop_seen = (float)(now);
		if (caster->v.nextthink > 0 && think_back_at < 0)
		{
			think_back_at = (float)now;
			caster->v.frame = DRIVER_IDLE;	/* its think, back, sets its idle frame (the actor's own code, stood in for) */
		}
		if (strcmp (sent_group[3], "idle2") || sent_frame[3] < 20 || sent_frame[3] > 39)
			loop_kept = 0;
		else
			loop_frames++;
		groups_seen += !strncmp (sent_group[5], "run", 3) && !strncmp (sent_group[6], "run", 3) &&
			!strncmp (sent_group[4], "walk", 4);
	}
	think_after = caster->v.nextthink;
	printf ("the caster after its slot went to another kind: frame %.2f (was %.2f), think %.2f, the cast's stop frame "
		"79 %s, its think back %s\n", caster->v.frame, before_frame, think_after,
		cast_stop_seen > 0 ? "reached" : "never reached", think_back_at >= 0 ? "yes" : "never (held at 0)");
	check (caster_moved && cast_stop_seen > 0, "(b)(i) the cast plays on to its stop frame (frame %.2f)", caster->v.frame);
	check (think_after > 0, "(b)(i) the caster's think comes back once its cast is over (%.2f; 0 = held, its behaviour "
		"order stopped until the next map change)", think_after);
	check (think_back_at >= 0 && !strncmp (sent_group[2], "idle", 4) && sent_frame[2] >= 0 && sent_frame[2] <= 19,
		"(b)(i) once its think is back, the caster's frames are picked again: its idle (%s, frame %.0f; 60 to 79: "
		"still held in its cast)", sent_group[2][0] ? sent_group[2] : "none", sent_frame[2]);
	printf ("the looper after its slot went to another kind: %s, frame %.0f; %d of 80 sends in its scripted group\n",
		sent_group[3], sent_frame[3], loop_frames);
	check (loop_kept, "(b)(ii) the scripted loop is still on (%d of 80 sends in idle2)", loop_frames);
	check (caster->v.health == 37 && looper->v.health == 100, "(b)(iii) health unchanged (%.0f, %.0f)",
		caster->v.health, looper->v.health);
	check (groups_seen == 80, "after their slots went to other kinds the pursuer and the fighter run, the walker walks "
		"(%d of 80 sends; %s, %s, %s)", groups_seen, sent_group[5], sent_group[6], sent_group[4]);
	check (draws[6] == 1, "the fighter's fists stay drawn: no second draw after its slot went to another kind (%d "
		"draws)", draws[6]);
	check (same_vec (runner->v.velocity, speed) && same_vec (fighting->v.velocity, speed),
		"the runners' speed is theirs (the kit writes no velocity)");
}

int main (int argc, char **argv)
{
	assert (argc == 3);
	dir = argv[1];
	world ();
	if (!strcmp (argv[2], "door"))
		door ();
	else if (!strcmp (argv[2], "stay"))
		stay ();
	else if (!strcmp (argv[2], "state"))
		state ();
	else
		return 2;
	printf ("%s: %d checks failed\n", failed ? "FAILED" : "passed", failed);
	return failed ? 1 : 0;
}
