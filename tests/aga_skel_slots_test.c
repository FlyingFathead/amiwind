/* SPDX-License-Identifier: GPL-2.0-or-later
 * The animation table store's slots (engine/aga/src/aw_skel_load.c, v0.0.76): a session that meets more kinds of actor
 * than the store has slots. On the builder's own tables (tools/skeletal_actor.py write_table, tools/creature_tables.py
 * to_appended), written by tests/test_skel_slots.py into the folder given as the argument: the common table, 100
 * creature kinds (one table each, as tools/creature_tables.py writes one per creature mesh; some of them appended
 * tables resting on a second base table, some met through a view "NAME|f"), each kind's frames and pose its own.
 *
 * Before v0.0.76 a slot was named for the whole session: a table given back (no loaded model used it) kept its slot for
 * its own name, so once every slot had held a name (24, about 18 creature kinds after the humanoid tables), every kind
 * met after drew its rest frame until a room's growth gave the whole store back.
 *
 * Four parts, the store's map change as the engine runs it (the old area's models flushed, the new place's models
 * loaded, then AW_SkelTablesNewMap):
 * (1) a journey: 30 places in turn, three new kinds each, the player's table, a companion woman (a view of the common
 *     table) and a companion creature kept loaded the whole way; then the first five places again. Every kind met has
 *     its table, with its own frames, posing as at its first sight; the kept kinds keep the same table all the way.
 * (2) one long stay (an exterior walk: cells stream in, no map change): 90 kinds met one after another, each model
 *     leaving memory four kinds later (the model cache needs its block). Every kind has its table.
 * (3) more kinds in use at once than there are slots: a lookup past the last free slot is refused, said once, counted;
 *     no kind in use loses its table; after the next map change the next kind has its table again.
 * (4) every slot given to another table is announced first (aw_skel_rebound), never one a loaded model uses; the
 *     whole store given back closes every file and frees every byte.
 * The kind met last in (1) and in (2) must animate. */
#include "quakedef.h"
#include "aw_skel.h"
#include <assert.h>
#include <math.h>

long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t));
void AW_SkelTablesCensusPrint (const char *map);
const aw_skel_table_t *AW_SkelTableLoaded (const char *name);	/* held now, never loaded for the asking */
unsigned long AW_SkelTablesRelease (void);
void AW_SkelTablesBytes (unsigned long *held, unsigned long *disk, unsigned long *index);
/* v0.0.76 (weak: absent from the engine before it) */
long AW_SkelTablesUnused (int (*in_use) (const aw_skel_table_t *t)) __attribute__((weak));
extern long (*aw_skel_make_room) (void) __attribute__((weak));
extern void (*aw_skel_rebound) (const aw_skel_table_t *t) __attribute__((weak));
extern int com_fopen_buffer;	/* aw_fopenbuf.c */

/* ---- the store's own heap bytes ---- */
static long heap_live;
void *__real_malloc (size_t n);
void __real_free (void *p);
void *__wrap_malloc (size_t n);
void __wrap_free (void *p);
void *__wrap_malloc (size_t n)
{
	size_t *p = (size_t *)__real_malloc (n + 2 * sizeof(size_t));
	if (!p)
		return NULL;
	p[0] = n;
	heap_live += (long)n;
	return p + 2;
}
void __wrap_free (void *q)
{
	size_t *p;
	if (!q)
		return;
	p = (size_t *)q - 2;
	heap_live -= (long)p[0];
	__real_free (p);
}

/* ---- the opens, as the target's COM_FOpenFile makes them ---- */
static const char *dir;
static int opens, closes;
int COM_FOpenFile (char *name, FILE **file)
{
	char path[512];
	long size;
	snprintf (path, sizeof(path), "%s/%s", dir, name);
	*file = fopen (path, "rb");
	if (!*file)
		return -1;
	if (com_fopen_buffer < 0)
		setvbuf (*file, NULL, _IONBF, 0);
	opens++;
	fseek (*file, 0, SEEK_END);
	size = ftell (*file);
	fseek (*file, 0, SEEK_SET);
	return (int)size;
}
int __real_fclose (FILE *f);
int __wrap_fclose (FILE *f);
int __wrap_fclose (FILE *f)
{
	closes++;
	return __real_fclose (f);
}

/* the console: printed, and the refusals counted */
static int said_full;
static char census[1024];
void Con_Printf (char *fmt, ...)
{
	char line[1024];
	va_list a;
	va_start (a, fmt);
	vsnprintf (line, sizeof(line), fmt, a);
	va_end (a);
	fputs (line, stdout);
	if (strstr (line, "slots hold a table in use"))
		said_full++;
	if (!strncmp (line, "Memory census", 13))
		snprintf (census, sizeof(census), "%s", line);
}

/* ---- the kinds: what each table must be ---- */
#define KINDS		100
#define BASE2_FRAMES	60
static int kind_appended (int d) {return d % 10 == 9;}
static int kind_view (int d) {return d % 10 == 4;}
static int kind_frames (int d) {return 20 + d % 37 + (kind_appended (d) ? BASE2_FRAMES : 0);}
static void kind_name (int d, char *out)
{
	sprintf (out, "progs/k_%03d.awsk%s", d, kind_view (d) ? "|f" : "");
}

/* ---- the loaded models: the table each points into (model.h aliashdr_t aw_skel_table) ---- */
#define MODELS	160
static const aw_skel_table_t *loaded[MODELS];
static int loaded_count;
static int in_use (const aw_skel_table_t *t)
{
	int i;
	for (i=0 ; i<loaded_count ; i++)
		if (loaded[i] == t)
			return 1;
	return 0;
}

/* frames posed one after another: one bone's world matrix summed over them */
static double pose (const aw_skel_table_t *t, int from, int to)
{
	static float world[AW_SKEL_MAX_BONES][3][4];
	double sum = 0;
	int f, r, c;
	for (f=from ; f<=to ; f++)
	{
		AW_SkelPose (t, (float)f, world);
		for (r=0 ; r<3 ; r++)
			for (c=0 ; c<4 ; c++)
				sum += world[t->bones - 1][r][c] * (1 + f % 7);
	}
	return sum;
}
static int close_to (double a, double b) {return fabs (a - b) <= 1e-6 * (1 + fabs (b));}

static int failed;
static int said_of[16];
static void check (int ok, int kind, const char *what)
{
	if (ok)
		return;
	failed++;
	if (said_of[kind]++ < 3)
		printf ("FAILED: %s\n", what);
	else if (said_of[kind] == 4)
		printf ("FAILED: (more of the same not printed)\n");
}

/* a kind met: its model loaded (it links its table); the table checked against the kind; NULL when it has none */
static double first_pose[KINDS];
static int met[KINDS];
static const aw_skel_table_t *meet (int d, int part, const char *where)
{
	char name[64], what[256];
	const aw_skel_table_t *t;
	double s;
	kind_name (d, name);
	t = AW_SkelTableFor (name);
	if (!t)
	{
		snprintf (what, sizeof(what), "%s: %s has no table (it draws its rest frame)", where, name);
		check (0, part, what);
		return NULL;
	}
	snprintf (what, sizeof(what), "%s: %s has %d frames, its own %d", where, name, t->frames, kind_frames (d));
	check (t->frames == kind_frames (d), part, what);
	s = pose (t, 0, t->frames - 1);
	if (!met[d]++)
		first_pose[d] = s;
	snprintf (what, sizeof(what), "%s: %s poses as at its first sight", where, name);
	check (close_to (s, first_pose[d]), part, what);
	assert (loaded_count < MODELS);
	loaded[loaded_count++] = t;
	return t;
}

/* the engine's make-room (aw_skel_release.c AW_SkelMakeRoom): the models in memory read now */
static int rooms;
static long room_now (void)
{
	rooms++;
	return AW_SkelTablesUnused (in_use);
}

/* every slot given to another table is announced first, never one a loaded model uses */
static int rebinds, rebinds_in_use, rebinds_all;
static void rebound (const aw_skel_table_t *t)
{
	if (!t)
	{
		rebinds_all++;
		return;
	}
	rebinds++;
	if (in_use (t))
		rebinds_in_use++;
}

static const aw_skel_table_t *player, *woman, *companion;
static double player_pose, woman_pose, companion_pose;
static void kept_check (const char *where, int part)
{
	char what[256];
	snprintf (what, sizeof(what), "%s: the kept kinds keep their tables and pose as before", where);
	check (AW_SkelTableLoaded ("progs/human.awsk") == player && AW_SkelTableLoaded ("progs/human.awsk|f") == woman &&
		AW_SkelTableLoaded ("progs/k_000.awsk") == companion && close_to (pose (player, 0, 99), player_pose) &&
		close_to (pose (woman, 0, 99), woman_pose) && close_to (pose (companion, 0, companion->frames - 1),
		companion_pose), part, what);
}
/* the map change: the old area's models flushed (the kept ones stay), the new place's loaded by the caller, then this */
static void flush (void) {loaded_count = 3;}
static void newmap (void) {AW_SkelTablesNewMap (in_use);}

int main (int argc, char **argv)
{
	char where[64];
	int p, d, k, ok, last_ok, store_v076;
	const aw_skel_table_t *t, *last = NULL;
	unsigned long held, disk, index;
	assert (argc == 2);
	dir = argv[1];
	store_v076 = AW_SkelTablesUnused != NULL && &aw_skel_make_room && &aw_skel_rebound;
	printf ("the store's slot reuse: %s\n", store_v076 ? "present" : "absent (the engine before v0.0.76)");
	if (store_v076)
	{
		aw_skel_make_room = room_now;
		aw_skel_rebound = rebound;
	}
	/* the kept kinds: the player, a companion woman (a view of the common table), a companion creature */
	player = AW_SkelTableFor ("progs/human.awsk");
	woman = AW_SkelTableFor ("progs/human.awsk|f");
	companion = AW_SkelTableFor ("progs/k_000.awsk");
	assert (player && woman && companion && player->frames == 100 && companion->frames == kind_frames (0));
	loaded[0] = player;
	loaded[1] = woman;
	loaded[2] = companion;
	loaded_count = 3;
	player_pose = pose (player, 0, 99);
	woman_pose = pose (woman, 0, 99);
	companion_pose = pose (companion, 0, companion->frames - 1);

	/* (1) the journey: 30 places, three new kinds each, then the first five again */
	last_ok = 1;
	for (p=0 ; p<35 ; p++)
	{
		snprintf (where, sizeof(where), "(1) place %d%s", p % 30 + 1, p >= 30 ? " again" : "");
		flush ();
		for (k=0 ; k<3 ; k++)
		{
			t = meet (1 + 3 * (p % 30) + k, 1, where);
			if (p == 29 && k == 2)
				last = t;
			if (p >= 30 && !t)
				last_ok = 0;
		}
		newmap ();
		kept_check (where, 2);
	}
	printf ("(1) the kind met last on the journey's first pass, progs/k_090.awsk: %s\n",
		last ? "its table, its own frames, posed" : "no table: it draws its rest frame");
	check (last != NULL, 3, "(1) the kind met last on the journey's first pass animates");
	printf ("(1) the first five places again: %s\n", last_ok ? "every kind its table, posed as at its first sight" :
		"a kind without its table");

	/* (2) one long stay: 90 kinds one after another, each model leaving memory four kinds later */
	flush ();
	newmap ();
	ok = 1;
	for (d=5 ; d<95 ; d++)
	{
		snprintf (where, sizeof(where), "(2) the long stay, kind %d of 90", d - 4);
		if (loaded_count == 3 + 4)
		{
			memmove (&loaded[3], &loaded[4], 3 * sizeof(loaded[0]));	/* the oldest out of memory */
			loaded_count--;
		}
		if (!(t = meet (d, 4, where)))
			ok = 0;
		last = t;
	}
	printf ("(2) the kind met last in the long stay, progs/k_094.awsk: %s; %s\n", last ? "its table, posed" :
		"no table: it draws its rest frame", ok ? "every kind of the stay had its table" : "kinds without a table");
	check (last != NULL, 5, "(2) the kind met last in the long stay animates");
	kept_check ("(2) the long stay", 6);

	/* (3) more kinds in use at once than there are slots: kinds loaded and kept until three lookups are refused */
	flush ();
	newmap ();
	said_full = 0;
	{
		static int kind_of[MODELS];
		char name[64];
		for (d=1, k=0 ; d<KINDS && k<3 ; d++)
		{
			kind_name (d, name);
			if ((t = AW_SkelTableFor (name)) != NULL)
			{
				assert (loaded_count < MODELS);
				kind_of[loaded_count] = d;
				loaded[loaded_count++] = t;
				check (t->frames == kind_frames (d), 7, "(3) a kind in use has its own frames");
			}
			else
				k++;
		}
		printf ("(3) %d kinds in use at once (the 3 kept among them), then %d lookups refused; said %d time(s)\n",
			loaded_count, k, said_full);
		check (k == 3, 7, "(3) a lookup past the last free slot is refused (the store holds kinds in use only)");
		check (said_full == 1, 7, "(3) the refusal is said once");
		ok = 1;
		for (p=3 ; p<loaded_count ; p++)
		{
			const aw_skel_table_t *u = loaded[p];
			d = kind_of[p];
			kind_name (d, name);
			if (AW_SkelTableLoaded (name) != u || u->frames != kind_frames (d) ||
				(met[d] && !close_to (pose (u, 0, u->frames - 1), first_pose[d])))
				ok = 0;
		}
	}
	check (ok, 8, "(3) no kind in use lost its table: each one still its own, posing as at its first sight");
	kept_check ("(3) over the slots", 8);
	AW_SkelTablesCensusPrint ("full");
	printf ("(3) census: %s", census);
	check (strstr (census, "refused") != NULL, 9, "(3) dbg memcensus counts the refused lookups");
	flush ();
	t = meet (99, 9, "(3) after the map change");
	newmap ();
	printf ("(3) after the map change, progs/k_099.awsk: %s\n", t ? "its table" : "no table");

	/* (4) the announcements, then the whole store given back */
	printf ("(4) slots given to another table: %d, announced while a loaded model used them: %d; make-room runs: %d\n",
		rebinds, rebinds_in_use, rooms);
	check (store_v076 && rebinds > 0 && !rebinds_in_use, 10,
		"(4) every slot given to another table was announced first, none a loaded model used");
	AW_SkelTablesCensusPrint ("end");
	printf ("(4) census: %s", census);
	AW_SkelTablesRelease ();
	AW_SkelTablesBytes (&held, &disk, &index);
	check (!held && !disk && !index && opens == closes && !heap_live, 11,
		"(4) the whole store given back: every file closed, every byte freed");
	check (!store_v076 || rebinds_all == 1, 11, "(4) the whole store given back is announced once");
	printf ("whole store given back: %d files opened, %d closed, %ld heap bytes held\n", opens, closes, heap_live);
	printf ("%s: %d checks failed\n", failed ? "FAILED" : "passed", failed);
	return failed ? 1 : 0;
}
