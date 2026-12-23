/* SPDX-License-Identifier: GPL-2.0-or-later
 * SOL-SEA-INVISIBLE-BLOCKER-68, ACTOR-CLIP-ABOVE-DRAWN-BODY-69 (v0.0.69): a creature collides only as high as its
 * drawn body. CREATURE-RACER-BODY-ABOVE-POSITION-69 (v0.0.70): and it is aimed at and struck in its own box (the
 * second part of this file).
 *
 * Every actor stood in the same person-sized box (world.qc aw_npc_floor: -7.32 -7.12 0 .. 7.32 7.12 33.25, the
 * original's NPC box), creatures included. A creature lower than a person therefore had a column of collision over its
 * back where nothing is drawn: a horker (bm_horker_large, drawn 11.34 units tall in its idle pose) rolled by the
 * levelled list bm_ex_horker_h20 swims at its placed depth in Solstheim's sea, wholly under the water surface (the
 * one at cell -19,17: origin 22.2 units below the surface, drawn top 10.86 units below it), while its box reached
 * 11.05 units ABOVE the surface: a player walking on the water from Khuul stopped against open sea (dbg blockers: the
 * horker's model progs/c_9d8917efa100_k.mdl). The same column stood over every rat, mudcrab or scrib on land.
 *
 * The original gives a creature the box of its own model (OpenMW 0.53 apps/openmw/mwphysics/actor.cpp 40-63, the
 * model's "Bounding Box" node: components/nifbullet/bulletnifloader.cpp 85-108), never a person's. Here the rule is
 * the one that can be checked against what is drawn: once its spawn has set the person box (pr_cmds.c SetMinMaxSize
 * asks AW_ActorClipSet after every new box, so world.qc and the CHIM world's stage key stay as they are), a creature
 * collides up to the top of its drawn idle pose (the skeletal actor's rest frame, tools/skeletal_actor.py; every stored
 * frame of any
 * other model), times its drawn scale (its reference's, aw_scale, times its record's own: the third part), never higher
 * than the box it was given. A person collides in the person box times his reference's scale (OpenMW actor.cpp
 * updateScaleUnsafe 250-262; npc.cpp adjustScale 1082-1086 adds the race only to what is drawn), lowered the same way
 * when that scale is below 1 (High Pockets in Mournhold, 0.94; a script's SetScale). Only collision changes
 * (world.c SV_HullForEntity, AW_BodyOverlap, AW_BodyOverlapping read the top through aw_actor_clip_top): the box
 * itself, the hull a creature walks the world with, its eye height, its combat reach and its spell shells are as
 * before. A step never lands on a body (sv_phys.c SV_WalkMove; OpenMW stepper.cpp canStepDown), so a low creature is
 * walked around, not climbed.
 *
 * Which actors: a creature by its ambient slot (aw_scene.c aw_actor_creature), else an outdoor creature of the
 * creature library by its model name (progs/c_*); people keep the person box. Cost: 4.8 KB for the per-edict tops,
 * 4 KB for the per-model tops (600 edicts, 512 models, a pointer and a float each); one pass over a model's rest vertices the first time a scene spawns that model, one
 * table read per collision test against a body. */
#include "quakedef.h"
#include "aw_actor_clip.h"

cvar_t aw_actor_clip = {"aw_actor_clip", "1"};
/* aw_scene.c (FOCUS-NPC-OVERRIDES-ITEM-62): 1 a creature, 0 a person, -1 no slot; NULL in tests */
extern int (*aw_actor_creature)(edict_t *e);

static model_t *top_model[MAX_MODELS];    /* the model each top_value was measured from (a new map: another model) */
static float top_value[MAX_MODELS];
static model_t *clip_model[MAX_EDICTS];   /* the model of the edict when its top was set (none: not lowered) */
static float clip_top[MAX_EDICTS];
static void creature_box_set(edict_t *e, int n, model_t *m, float scale);
static model_t *box_model[MAX_EDICTS];    /* the model of the edict when its own box was found (none: no own box) */
static void scale_set(edict_t *e, int n);
static unsigned char scale_row[MAX_EDICTS];   /* the edict's row in the scale table plus 1 (0: none; the third part) */

/* CREATURE-SCALE-NOT-HELD-66 (v0.0.76): a creature record's own scale (the third part below). Declared here and where
 * they are called (sv_main.c, pr_edict.c, aw_items.c, aw_corpse_rest.c, aw_mwhost.c, aw_ambient.c, aw_aimat.c), not in
 * aw_actor_clip.h: aw_combat.c includes that header and the CHIM world stages key aw_combat.c's include closure
 * (tools/build_cache.py C_HEADER_READERS), so a line there would rebuild the world. */
#define AW_CREATURE_SCALE_VERSION 1
#define AW_CREATURE_SCALE_MAX 255       /* rows a table may hold: an edict keeps its row in one byte (42 for the masters) */
/* Take RAW (SIZE bytes) as the scale table: its row count (0: a valid empty table, Morrowind.esm alone has no scaled
 * creature record), or -1 when it is no valid table (then there is none). */
int AW_CreatureScaleDecode(const byte *raw, int size);
/* The scale of KEY's row (AW_CreatureBoxKey of the record id), 1 when the table has none. */
float AW_CreatureScaleOf(unsigned key);
/* The record's own scale of E (a creature or its body, by its record id, aw_source_id): the row found at E's last new
 * box (AW_ActorClipSet), 1 for every other entity and before. */
float AW_ActorRecordScale(const edict_t *e);
/* The scale E is drawn at: its reference's (aw_scale; 1 when unset) times its record's own. */
float AW_ActorDrawnScale(const edict_t *e);
/* pr_edict.c ED_ClearEdict and ED_ParseEdict: a new entity in E's edict has no record scale until its first box. */
void AW_ActorClipClear(edict_t *e);
/* Read the scale table (start-up: AW_ActorClipInit). */
void AW_CreatureScaleLoad(void);

float AW_ActorClipTopRule(float box_top, float drawn, float scale)
{
	float top;
	if (!(drawn > 0) || !(scale > 0) || !(box_top > 0))
		return box_top;
	top = drawn * scale;
	if (top < AW_ACTOR_CLIP_MIN)
		top = AW_ACTOR_CLIP_MIN;
	return top < box_top ? top : box_top;
}

float AW_ActorModelTop(model_t *m)
{
	aliashdr_t *h;
	mdl_t *md;
	trivertx_t *v;
	float top = 0, z;
	int f, i, any = 0;
	if (!m || m->type != mod_alias)
		return 0;
	h = (aliashdr_t *)Mod_Extradata (m);
	if (!h)
		return 0;
	md = (mdl_t *)((byte *)h + h->model);
	for (f = 0 ; f < md->numframes ; f++)
	{
		if (h->frames[f].type != ALIAS_SINGLE)
			continue;
		v = (trivertx_t *)((byte *)h + h->frames[f].frame);
		for (i = 0 ; i < md->numverts ; i++)
		{
			z = v[i].v[2] * md->scale[2] + md->scale_origin[2];
			if (!any || z > top)
				top = z;
			any = 1;
		}
		if (h->aw_skel)
			break;		/* a skeletal actor stores one frame: the rest pose it stands in */
	}
	return any && top > 0 ? top : 0;
}

static int is_creature(edict_t *e)
{
	int c = aw_actor_creature ? aw_actor_creature (e) : -1;
	if (c >= 0)
		return c;
	return e->v.model && !strncmp (pr_strings + e->v.model, "progs/c_", 8);
}

/* an actor (world.qc aw_npc: a person or a creature) or a body placed dead (aw_corpse), by its class name */
static int is_actor(edict_t *e, int person)
{
	const char *c = e->v.classname ? pr_strings + e->v.classname : "";
	return !strcmp (c, "aw_npc") || (!person && !strcmp (c, "aw_corpse"));
}

void AW_ActorClipSet(edict_t *e)
{
	int n, mi, creature;
	model_t *m;
	float scale, top;
	if (!e || e->free)
		return;
	n = NUM_FOR_EDICT (e);
	if (n <= 0 || n >= MAX_EDICTS)
		return;
	clip_model[n] = NULL;
	box_model[n] = NULL;
	scale_row[n] = 0;
	creature = is_creature (e);
	if (!creature && !is_actor (e, 0))
		return;					/* no actor: no record scale, its box as given */
	scale_set (e, n);			/* its record's own scale (the third part), whatever model it has */
	mi = (int)e->v.modelindex;
	if (mi <= 0 || mi >= MAX_MODELS || !(m = sv.models[mi]))
		return;
	scale = AW_ActorDrawnScale (e);
	if (!creature)
	{
		/* a person: the person box times his reference's scale, lowered only (the race is drawn, never collided) */
		if (scale < 1 && is_actor (e, 1))
		{
			top = AW_ActorClipTopRule (e->v.maxs[2], e->v.maxs[2], scale);
			if (top < e->v.maxs[2])
			{
				clip_model[n] = m;
				clip_top[n] = top;
			}
		}
		return;
	}
	if (top_model[mi] != m)
	{
		top_model[mi] = m;
		top_value[mi] = AW_ActorModelTop (m);
	}
	creature_box_set (e, n, m, scale);	/* its own box for aiming and contact (below) */
	top = AW_ActorClipTopRule (e->v.maxs[2], top_value[mi], scale);
	if (top < e->v.maxs[2])
	{
		clip_model[n] = m;
		clip_top[n] = top;
	}
}

float AW_ActorClipTop(const edict_t *e)
{
	int n, mi;
	if (!aw_actor_clip.value)
		return e->v.maxs[2];
	n = NUM_FOR_EDICT ((edict_t *)e);
	mi = (int)e->v.modelindex;
	if (n > 0 && n < MAX_EDICTS && clip_model[n] && mi > 0 && mi < MAX_MODELS &&
		clip_model[n] == sv.models[mi] && clip_top[n] < e->v.maxs[2])
		return clip_top[n];
	return e->v.maxs[2];
}

/* ---- A creature's own box for aiming and the melee contact height (CREATURE-RACER-BODY-ABOVE-POSITION-69,
 * CREATURE-BOX-NOT-OWN-MODEL-69; v0.0.70).
 *
 * The original gives a creature the box of its own model's "Bounding Box" node (OpenMW 0.53
 * components/nifbullet/bulletnifloader.cpp 85-108; apps/openmw/mwphysics/actor.cpp 28-29 and 175-201: at the actor's
 * position plus the box's centre, scaled with the actor). The player's melee contact reaches from the target's position
 * up to twice that box's half height (apps/openmw/mwmechanics/combat.cpp getHitContact 735-749), and the focus is a ray
 * against the drawn shapes, which that box encloses (apps/openmw/mwworld/worldimp.cpp getFocusObject 1712-1740). Here
 * every actor stood in the person box (0 .. 33.25): the cliff racer, drawn as the original draws it with its body 49 to
 * 75 units above its position, was named by the aim and the focus below its body where nothing is drawn, and a swing at
 * the drawn body could not connect, its head line being the person box's top.
 *
 * The builder writes every creature record's box (tools/creature_boxes.py, id1/progs/creature_boxes.dat: centre and
 * half extents in sixteenths of a unit, sorted by the record id's key), read once at start-up onto the Hunk below the
 * boot mark (about 6 KB). After every new box (AW_ActorClipSet) a creature finds its row by its record id
 * (aw_source_id); its own box is then its aim box (aw_scene.c AW_NPCTargetReach and the use key's hold, aw_aimat.c) and
 * twice its half height its melee contact height (aw_combat.c contact_target). Collision keeps the box the creature was
 * given (CREATURE-BOX-NOT-OWN-MODEL-69 keeps the widths and the rotating box). aw_creature_box 0: the person box for
 * aiming and contact, the method before v0.0.70. Cost: 6 KB for the per-edict rows (a pointer, a short and a float
 * each), one field read and a binary search over the table per creature spawn; per frame only the edict's row where its
 * box was read before. */
cvar_t aw_creature_box = {"aw_creature_box", "1"};
static const byte *box_table;             /* the rows (16 bytes each), sorted by key; NULL: no table */
static int box_count;
static short box_row[MAX_EDICTS];
static float box_scale[MAX_EDICTS];

unsigned AW_CreatureBoxKey(const char *id)
{
	unsigned h = 0x811C9DC5u, c;
	for ( ; id && *id ; id++)
	{
		c = (unsigned char)*id;
		if (c >= 'A' && c <= 'Z')
			c += 'a' - 'A';
		h = (h ^ c) * 0x01000193u;
	}
	return h;
}

static unsigned box_u32(const byte *p)
{
	return (unsigned)p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16) | ((unsigned)p[3] << 24);
}

static float box_fixed(const byte *p)
{
	short v = (short)(p[0] | (p[1] << 8));
	return v / (float)AW_CREATURE_BOX_FIXED;
}

int AW_CreatureBoxDecode(const byte *raw, int size)
{
	int count, i;
	box_table = NULL;
	box_count = 0;
	if (!raw || size < 12 || memcmp (raw, "AWCB", 4) || box_u32 (raw + 4) != AW_CREATURE_BOX_VERSION)
		return 0;
	count = (int)box_u32 (raw + 8);
	if (count <= 0 || count > AW_CREATURE_BOX_MAX || size != 12 + 16 * count)
		return 0;
	for (i = 1 ; i < count ; i++)
		if (box_u32 (raw + 12 + 16 * i) <= box_u32 (raw + 12 + 16 * (i - 1)))
			return 0;	/* sorted, and no key twice */
	box_table = raw + 12;
	box_count = count;
	return count;
}

int AW_CreatureBoxFind(unsigned key)
{
	int lo = 0, hi = box_count - 1, mid;
	unsigned k;
	while (lo <= hi)
	{
		mid = (lo + hi) / 2;
		k = box_u32 (box_table + 16 * mid);
		if (k == key)
			return mid;
		if (k < key)
			lo = mid + 1;
		else
			hi = mid - 1;
	}
	return -1;
}

float AW_CreatureBoxRule(int row, float scale, float mins[3], float maxs[3])
{
	const byte *r;
	float c, h;
	int j;
	if (row < 0 || row >= box_count)
		return 0;
	if (!(scale > 0))
		scale = 1;
	r = box_table + 16 * row + 4;
	for (j = 0 ; j < 3 ; j++)
	{
		c = box_fixed (r + 2 * j);
		h = box_fixed (r + 6 + 2 * j);
		if (mins)
			mins[j] = (c - h) * scale;
		if (maxs)
			maxs[j] = (c + h) * scale;
	}
	return 2 * box_fixed (r + 10) * scale;
}

static void creature_box_set(edict_t *e, int n, model_t *m, float scale)
{
	eval_t *v;
	int row;
	if (!box_count)
		return;
	v = GetEdictFieldValue (e, "aw_source_id");
	if (!v || !v->string || !*(pr_strings + v->string))
		return;
	row = AW_CreatureBoxFind (AW_CreatureBoxKey (pr_strings + v->string));
	if (row < 0)
		return;
	box_model[n] = m;
	box_row[n] = (short)row;
	box_scale[n] = scale;
}

/* E's edict number when it has its own box now (the setting on, its row found for the model it still has), else -1 */
static int creature_row(const edict_t *e)
{
	int n, mi;
	if (!aw_creature_box.value || !e || e->free || !box_count)
		return -1;
	n = NUM_FOR_EDICT ((edict_t *)e);
	mi = (int)e->v.modelindex;
	if (n <= 0 || n >= MAX_EDICTS || !box_model[n] || mi <= 0 || mi >= MAX_MODELS || box_model[n] != sv.models[mi])
		return -1;
	return n;
}

int AW_CreatureOwnBox(const edict_t *e, float mins[3], float maxs[3])
{
	int n = creature_row (e);
	if (n < 0)
		return 0;
	AW_CreatureBoxRule (box_row[n], box_scale[n], mins, maxs);
	return 1;
}

float AW_CreatureContactHeight(const edict_t *e)
{
	int n = creature_row (e);
	if (n < 0)
		return e->v.maxs[2] - e->v.mins[2];
	return AW_CreatureBoxRule (box_row[n], box_scale[n], NULL, NULL);
}

void AW_CreatureBoxLoad(void)
{
	extern int com_filesize;
	byte *raw = COM_LoadHunkFile ("progs/creature_boxes.dat");
	if (raw && !AW_CreatureBoxDecode (raw, com_filesize))
		Con_Printf ("Invalid creature box table: creatures are aimed at in the person box.\n");
}

/* ---- A creature record's own scale (CREATURE-SCALE-NOT-HELD-66, v0.0.76).
 *
 * A creature record may carry a scale of its own (XSCL; OpenMW 0.53 components/esm3/loadcrea.cpp 154-155, 1 when
 * absent): 42 records of the three masters do, all of the expansions, from 0.8 (the durzogs of Mournhold) to 2.0 (an
 * aspect of Hircine): goblin_grunt 1.2, bm_draugr01 1.2, the snow bear unique 1.7. The original draws such a creature
 * at its reference's scale times the record's (apps/openmw/mwclass/creature.cpp adjustScale 850-854: scale *= the
 * record's, for the drawn node, apps/openmw/mwrender/objects.cpp 66-69, and for the collision box, apps/openmw/
 * mwphysics/actor.cpp updateScaleUnsafe 250-262), so its eye and the melee contact height (twice its box's half
 * height) follow. Here one creature model serves every record of its mesh (tools/creature_library.py) and an entity
 * carried only its reference's scale (aw_scale): every one of them was drawn, aimed at and collided at the size of
 * its mesh. The builder writes every creature record's own scale other than 1 (tools/creature_boxes.py write_scales,
 * id1/progs/creature_scales.dat: the record id's key and the scale, sorted by the key), read once at start-up onto the
 * Hunk below the boot mark (348 bytes for the masters). After every new box (AW_ActorClipSet) an actor or a body
 * finds its row by its record id (aw_source_id), kept for its edict until the next entity takes that edict (pr_edict.c
 * ED_ClearEdict, ED_ParseEdict). Its drawn scale (AW_ActorDrawnScale: aw_scale times the row's) is what the client
 * draws (sv_main.c SV_AliasScale), what its collision top and own box are scaled by (above), what the items it holds
 * are placed and drawn at (aw_items.c) and where its body comes to rest (aw_corpse_rest.c). aw_scale stays the
 * reference's own scale, which GetScale, SetScale and OutputRefInfo read and write as the original's do (the
 * reference's, transformationextensions.cpp). Cost: 600 bytes for the per-edict rows; one field read and a binary
 * search over the table per actor spawn; per drawn entity and frame one edict number and one table read. */
static const byte *scale_table;           /* the rows (8 bytes each: key, float32), sorted by key; NULL: no table */
static int scale_count;

static float scale_value(int row)
{
	unsigned u = box_u32 (scale_table + 8 * row + 4);
	float f;
	memcpy (&f, &u, sizeof f);
	return f;
}

int AW_CreatureScaleDecode(const byte *raw, int size)
{
	int count, i;
	float f;
	scale_table = NULL;
	scale_count = 0;
	if (!raw || size < 12 || memcmp (raw, "AWCS", 4) || box_u32 (raw + 4) != AW_CREATURE_SCALE_VERSION)
		return -1;
	count = (int)box_u32 (raw + 8);
	if (count < 0 || count > AW_CREATURE_SCALE_MAX || size != 12 + 8 * count)
		return -1;
	for (i = 1 ; i < count ; i++)
		if (box_u32 (raw + 12 + 8 * i) <= box_u32 (raw + 12 + 8 * (i - 1)))
			return -1;	/* sorted, and no key twice */
	scale_table = raw + 12;
	for (i = 0 ; i < count ; i++)
	{
		f = scale_value (i);
		if (!(f > 0.01f && f < 64.0f))
		{
			scale_table = NULL;	/* a scale the client could not draw (sv_main.c SV_AliasScale's range) */
			return -1;
		}
	}
	scale_count = count;
	return count;
}

static int scale_find(unsigned key)
{
	int lo = 0, hi = scale_count - 1, mid;
	unsigned k;
	while (lo <= hi)
	{
		mid = (lo + hi) / 2;
		k = box_u32 (scale_table + 8 * mid);
		if (k == key)
			return mid;
		if (k < key)
			lo = mid + 1;
		else
			hi = mid - 1;
	}
	return -1;
}

float AW_CreatureScaleOf(unsigned key)
{
	int row = scale_find (key);
	return row < 0 ? 1 : scale_value (row);
}

static void scale_set(edict_t *e, int n)
{
	eval_t *v;
	int row;
	scale_row[n] = 0;
	if (!scale_count)
		return;
	v = GetEdictFieldValue (e, "aw_source_id");
	if (!v || !v->string || !*(pr_strings + v->string))
		return;
	row = scale_find (AW_CreatureBoxKey (pr_strings + v->string));
	if (row >= 0)
		scale_row[n] = (unsigned char)(row + 1);
}

float AW_ActorRecordScale(const edict_t *e)
{
	int n;
	if (!e || !scale_count)
		return 1;
	n = NUM_FOR_EDICT ((edict_t *)e);
	if (n <= 0 || n >= MAX_EDICTS || !scale_row[n] || scale_row[n] > scale_count)
		return 1;
	return scale_value (scale_row[n] - 1);
}

float AW_ActorDrawnScale(const edict_t *e)
{
	eval_t *s = e ? GetEdictFieldValue ((edict_t *)e, "aw_scale") : NULL;
	return (s && s->_float > 0 ? s->_float : 1) * AW_ActorRecordScale (e);
}

void AW_ActorClipClear(edict_t *e)
{
	int n;
	if (!e || !sv.edicts || pr_edict_size <= 0)
		return;
	n = (int)(((byte *)e - (byte *)sv.edicts) / pr_edict_size);
	if (n > 0 && n < MAX_EDICTS)
		scale_row[n] = 0;
}

void AW_CreatureScaleLoad(void)
{
	extern int com_filesize;
	byte *raw = COM_LoadHunkFile ("progs/creature_scales.dat");
	if (raw && AW_CreatureScaleDecode (raw, com_filesize) < 0)
		Con_Printf ("Invalid creature scale table: creatures are drawn at their reference's scale only.\n");
}

/* dbg actorclip [on/off; no argument toggles] is the setting itself (config/debug-commands.txt routes onto it); what a
 * move hits is shown by dbg blockers. dbg creaturebox the same way for aw_creature_box; aw_aim actor prints the aimed
 * creature's own box, contact height and drawn scale. The tables are read here, at start-up, below the Hunk's boot
 * mark. */
void AW_ActorClipInit(void)
{
	Cvar_RegisterVariable (&aw_actor_clip);
	Cvar_RegisterVariable (&aw_creature_box);
	aw_actor_clip_top = AW_ActorClipTop;
	AW_CreatureBoxLoad ();
	AW_CreatureScaleLoad ();
}
