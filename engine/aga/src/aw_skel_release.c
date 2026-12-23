/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_skel_release.c: the skeletal actors' session memory given back before a room takes Fast RAM for its models
 * (chim_world.c Chim_RoomGrow; SKEL-ROOM-AFTER-TOWN-52). At 32 MB Akulakhan's Chamber loads when it is the first map
 * (its models take 4 MiB of the free Fast RAM) but failed after Balmora: the animation tables (about 1.9 MB) and the
 * large pose cache (384 KB) held since the town left it 2 MiB. Both are made again on demand: the skeletal models in
 * the model cache are flushed first (each holds a pointer into its table), so the next draw loads the model, which
 * looks its table up again (aw_skel_load.c). And at every map change, what the new map does not use (AW_SkelNewMap). */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_fastrelease.h"

extern int		mod_numknown;	/* slots through Mod_Known (model.c, ENGINE-MODEL-TABLE-58) */

static unsigned long AW_SkelReleaseAll (void)
{
	unsigned long given;
	int i, flushed = 0;
	for (i=0 ; i<mod_numknown ; i++)
	{
		model_t *m = Mod_Known (i);
		const aliashdr_t *h;
		if (m->type != mod_alias || !(h = (const aliashdr_t *)Cache_Check (&m->cache)) || !h->aw_skel)
			continue;
		Cache_Free (&m->cache);
		flushed++;
	}
	given = R_AliasPoseCacheRelease () + AW_SkelTablesRelease ();
	if (given)
		Con_Printf ("Animation tables and posed frames given back: %lu KiB (%d skeletal models flushed)\n",
			given/1024, flushed);
	return given;
}

/* FAST-RAM-FALLS-ON-REPEATED-VISITS-75: at every map change (r_main.c R_NewMap: the old area's models flushed by
 * Mod_ClearAll, the new map's loaded, the posed frames given back) the tables no loaded model points into are given
 * back, and the frames the stay that ended did not pose (aw_skel_load.c AW_SkelTablesNewMap). In use: a table a model
 * whose header is in memory points into (the player's kept parts and the new map's models), read from the model table
 * without touching the cache's order; more tables than the list holds keep every table. The list holds as many as the
 * store has slots (aw_skel_load.c AW_SKEL_TABLES, 64 since v0.0.76; 32 before, against 24 slots), so it never fills:
 * every table in use is a slot's. */
#define SKEL_USED_MAX	64
static const void	*skel_used_table[SKEL_USED_MAX];
static int			skel_used_count, skel_used_all;

static int AW_SkelUsed (const aw_skel_table_t *t)
{
	int i;
	if (skel_used_all)
		return 1;
	for (i=0 ; i<skel_used_count ; i++)
		if (skel_used_table[i] == (const void *)t)
			return 1;
	return 0;
}

long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t));	/* aw_skel_load.c, declared there */
long AW_SkelTablesUnused (int (*in_use) (const aw_skel_table_t *t));	/* aw_skel_load.c, declared there */

/* the tables the models in memory use now, into the list AW_SkelUsed reads */
static void skel_used_scan (void)
{
	int i, j;
	skel_used_count = skel_used_all = 0;
	for (i=0 ; i<mod_numknown && !skel_used_all ; i++)
	{
		model_t *m = Mod_Known (i);
		const aliashdr_t *h;
		if (m->type != mod_alias || !(h = (const aliashdr_t *)m->cache.data) || !h->aw_skel || !h->aw_skel_table)
			continue;
		for (j=0 ; j<skel_used_count && skel_used_table[j] != (const void *)h->aw_skel_table ; j++)
			;
		if (j < skel_used_count)
			continue;
		if (skel_used_count == SKEL_USED_MAX)
			skel_used_all = 1;
		else
			skel_used_table[skel_used_count++] = (const void *)h->aw_skel_table;
	}
}

static void AW_SkelNewMap (void)
{
	long given;
	skel_used_scan ();
	given = AW_SkelTablesNewMap (AW_SkelUsed);
	if (given > 0)
		Con_Printf ("Animation tables at the map change: %ld KiB given back (the tables no model uses now and the "
			"frames the last stay did not pose; dbg memcensus)\n", given / 1024);
}

/* THE SLOTS (v0.0.76): no slot free for a table asked for in the middle of a stay (aw_skel_load.c slot_for: an exterior
 * walk meets kinds without a map change, and a model met earlier may have left the cache since): the tables no model
 * in memory uses now are given back, their frames read with them; the frames of the tables kept stay. Runs only then. */
static long AW_SkelMakeRoom (void)
{
	skel_used_scan ();
	return AW_SkelTablesUnused (AW_SkelUsed);
}

/* THE SLOTS (v0.0.76): a slot of the store about to hold another table (T its table pointer; NULL every slot, the whole
 * store given back): every table pointer kept across calls forgets it, so that nothing posed, looked up or picked on the
 * table it held is taken for the new one's. Each forgets only its own copies of T (a few compares at a table request,
 * nothing per frame). Before v0.0.76 a slot never held another name, so a kept pointer always meant its table.
 * tests/test_skel_slots.py lists every such pointer of the engine. */
void R_AliasPoseTableForget (const void *t);			/* r_alias.c: the bones posed last */
void AW_AnimkitTableForget (const void *t);			/* aw_animkit.c: storm keys, the actors' picks, the stages */
void AW_ItemsTableForget (const void *t);				/* aw_items.c: the storm frame and the held items' bones */
void AW_ViewTableForget (const void *t);				/* aw_view.c: the player body's and arms' look-ups and poses */
void AW_InventoryPreviewTableForget (const void *t);	/* aw_head.c: the inventory preview's bones */
void AW_FaceTrackTableForget (const void *t);			/* aw_facetrack.c: the head's reference turn */
void AW_HalloweenTableForget (const void *t);			/* aw_halloween.c: the dancers' groups */

static void AW_SkelRebound (const aw_skel_table_t *t)
{
	R_AliasPoseTableForget (t);
	AW_AnimkitTableForget (t);
	AW_ItemsTableForget (t);
	AW_ViewTableForget (t);
	AW_InventoryPreviewTableForget (t);
	AW_FaceTrackTableForget (t);
	AW_HalloweenTableForget (t);
}

extern int (*aw_alias_skel_link)(aliashdr_t *h, byte *block, long size, int verts, int *frames);
int AW_SkelLinkAlias (aliashdr_t *h, byte *block, long size, int verts, int *frames);
extern unsigned long (*r_alias_fast_largest)(void);	/* r_alias.c: the posed frames' grant line */
extern void (*r_skel_newmap)(void);	/* r_main.c R_NewMap: the map change above */
extern long (*aw_skel_make_room) (void);	/* aw_skel_load.c: no slot free, in the middle of a stay */
extern void (*aw_skel_rebound) (const aw_skel_table_t *t);	/* aw_skel_load.c: a slot about to hold another table */

void AW_SkelReleaseInit (void)
{
	aw_alias_skel_link = AW_SkelLinkAlias;	/* model.c's generic alias loader links skeletal blocks too */
	r_alias_fast_largest = AW_FastLargest;	/* the largest free block, named when the posed frames are asked for */
	r_skel_newmap = AW_SkelNewMap;			/* the tables and frames given back at every map change */
	aw_skel_make_room = AW_SkelMakeRoom;	/* the tables no model uses given back when no slot is free */
	aw_skel_rebound = AW_SkelRebound;		/* every kept table pointer forgets a slot given to another table */
	/* the first releaser of aw_fastrelease.c: called before a large block is sized from the free Fast RAM */
	AW_FastReleaseRegister ("animation tables and posed frames", AW_SkelReleaseAll);
}
