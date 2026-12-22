/* SPDX-License-Identifier: GPL-2.0-or-later
 * FAST-RAM-FALLS-ON-REPEATED-VISITS-75 (v0.0.76): the real animation table store (engine/aga/src/aw_skel_load.c) over
 * two places visited in turn, four rounds and a fifth arrival, as a retention run visits two towns at fixed camera
 * spots. On the builder's own tables (tools/skeletal_actor.py write_table, tools/creature_tables.py to_appended), written
 * by tests/test_skel_map_change.py into the folder given as the argument.
 *
 * A visit is the engine's map change, then the stay. The change: the old area's models flushed (model.c Mod_ClearAll;
 * the player's kept body stays), the new place's models loaded (each links its table: AW_SkelLinkAlias, AW_SkelTableFor),
 * then the store's map change (r_main.c R_NewMap -> aw_skel_release.c -> AW_SkelTablesNewMap, when the engine has it),
 * and the reading at the scene's start. The stay: the poses, a kind met in play (a model loaded when first drawn), and
 * the reading at the census. Place A shows the same woman and creature every visit; place B its own man and creature,
 * and in rounds 3 and 4 a kind met only in that visit (a creature that walked in; an appended table resting on the
 * common table), as the retention run met new kinds on its third and fourth visits of the second town.
 *
 * The reading: the store's live heap bytes (its own allocations, counted through --wrap=malloc and --wrap=free), its
 * files open, and the stdio buffer the target's COM_FOpenFile gives each open (common.c: 16 KiB from the C library's
 * pool, or what com_fopen_buffer asks for, none at -1), held while the file is open.
 *
 * Checked: (1) every visit of a place reads the same at its start from round 2 on, and place A the same at its census;
 * (2) an open table file holds no stdio buffer; (3) A's census holds exactly the files A's models use; (4) a table given
 * back is loaded again into the same slot and poses the same, and the player's table is opened once in the whole run;
 * (5) the whole store given back after (a room's growth) closes every file and frees every byte. Fails on the engine
 * before v0.0.76: no map change gave anything back, so each kind met stayed loaded with its open file, its 16 KiB
 * buffer and every frame read, and the start of A's fourth visit held the creature met on B's third. */
#include "quakedef.h"
#include "aw_skel.h"
#include <assert.h>
#include <math.h>

long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t)) __attribute__((weak));
void AW_SkelTablesCensusPrint (const char *map) __attribute__((weak));
unsigned long AW_SkelTablesRelease (void);
void AW_SkelTablesBytes (unsigned long *held, unsigned long *disk, unsigned long *index);
extern int com_fopen_buffer;	/* aw_fopenbuf.c: the next open's stdio buffer (0: 16 KiB, -1: none) */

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

/* ---- the opens, as the target's COM_FOpenFile makes them (common.c COM_FindFile) ---- */
#define FILES	64
static const char *dir;
static int opens, closes, human_opens;
static struct {FILE *f; long buffer;} open_files[FILES];
static long stdio_bytes;		/* the stdio buffers the target holds for the files open now */
int COM_FOpenFile (char *name, FILE **file)
{
	char path[512];
	long size, buffer;
	int k;
	snprintf (path, sizeof(path), "%s/%s", dir, name);
	*file = fopen (path, "rb");
	if (!*file)
		return -1;
	/* before any read: the C library's 16 KiB, a small one asked for, or none (-1) */
	buffer = com_fopen_buffer < 0 ? 0 : com_fopen_buffer > 0 ? com_fopen_buffer : 16384;
	if (com_fopen_buffer < 0)
		setvbuf (*file, NULL, _IONBF, 0);
	for (k=0 ; k<FILES && open_files[k].f ; k++)
		;
	assert (k < FILES);
	open_files[k].f = *file;
	open_files[k].buffer = buffer;
	stdio_bytes += buffer;
	opens++;
	if (!strcmp (name, "progs/human.awsk"))
		human_opens++;
	fseek (*file, 0, SEEK_END);
	size = ftell (*file);
	fseek (*file, 0, SEEK_SET);
	return (int)size;
}
int __real_fclose (FILE *f);
int __wrap_fclose (FILE *f);
int __wrap_fclose (FILE *f)
{
	int k;
	for (k=0 ; k<FILES && open_files[k].f != f ; k++)
		;
	if (k < FILES)
	{
		stdio_bytes -= open_files[k].buffer;
		open_files[k].f = NULL;
	}
	closes++;
	return __real_fclose (f);
}
void Con_Printf (char *fmt, ...)
{
	va_list a;
	va_start (a, fmt);
	vprintf (fmt, a);
	va_end (a);
}

/* ---- the loaded models: the table each points into (model.h aliashdr_t aw_skel_table) ---- */
#define MODELS	16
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
static const aw_skel_table_t *load_model (const char *table)
{
	const aw_skel_table_t *t = AW_SkelTableFor (table);
	assert (t && loaded_count < MODELS);
	loaded[loaded_count++] = t;
	return t;
}

/* frames FROM..TO posed (a paged table reads the chunks they are in): one bone's world matrix summed over them */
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

typedef struct {long heap, stdio; int files;} reading_t;
static reading_t reading (void)
{
	reading_t r;
	r.heap = heap_live;
	r.stdio = stdio_bytes;
	r.files = opens - closes;
	return r;
}
static long total (reading_t r) {return r.heap + r.stdio;}
static int same (reading_t a, reading_t b) {return a.heap == b.heap && a.stdio == b.stdio && a.files == b.files;}

#define ROUNDS	5		/* four rounds, and the fifth arrival at A */
static reading_t start[2][ROUNDS + 1], census[2][ROUNDS + 1];
static int failed;
static void check (int ok, const char *what)
{
	if (!ok)
	{
		printf ("FAILED: %s\n", what);
		failed++;
	}
}

static int close_to (double a, double b) {return fabs (a - b) <= 1e-6 * (1 + fabs (b));}

int main (int argc, char **argv)
{
	const aw_skel_table_t *player, *woman, *crab, *man, *rat, *guar, *beast;
	const aw_skel_table_t *crab_first = NULL, *rat_first = NULL;
	double crab_pose = 0, rat_pose = 0, woman_pose = 0, man_pose = 0, d;
	int round, place, newmap = AW_SkelTablesNewMap != NULL;
	unsigned long held, disk, index;
	assert (argc == 2);
	dir = argv[1];
	printf ("the store's map change: %s\n", newmap ? "present" : "absent (the engine before v0.0.76)");
	/* the player's kept body (pinned: Mod_ClearAll leaves it): on the common table for the whole run */
	player = load_model ("progs/human.awsk");
	assert (player->pages && player->row_of && player->frames == 100);
	for (round=1 ; round<=ROUNDS ; round++)
		for (place=0 ; place<2 ; place++)
		{
			if (round == ROUNDS && place == 1)
				break;		/* the fifth round is A's arrival only */
			/* the map change: the old area's models flushed, the new place's loaded, then the store's change */
			loaded_count = 1;
			if (!place)
			{
				woman = load_model ("progs/human.awsk|f");
				crab = load_model ("progs/crab.awsk");
				assert (woman->frames == 100 && !strcmp (woman->prefix, "f:"));
			}
			else
			{
				man = load_model ("progs/human.awsk");
				rat = load_model ("progs/rat.awsk");
			}
			if (newmap)
				AW_SkelTablesNewMap (in_use);
			start[place][round] = reading ();
			if (round == ROUNDS)
				break;
			/* the stay: the player idles, the place's people and creature move */
			pose (player, 0, 15);
			if (!place)
			{
				d = pose (woman, 16, 47);
				if (round == 1)
					woman_pose = d;
				check (close_to (d, woman_pose), "A: the woman poses as on the first visit");
				d = pose (crab, 0, 39);
				if (round == 1)
				{
					crab_pose = d;
					crab_first = crab;
				}
				check (crab == crab_first, "A: the creature's table in the same slot on every visit");
				check (close_to (d, crab_pose), "A: the creature poses as on the first visit");
			}
			else
			{
				d = pose (man, 48, 79);
				if (round == 1)
					man_pose = d;
				check (close_to (d, man_pose), "B: the man poses as on the first visit");
				d = pose (rat, 0, 39);
				if (round == 1)
				{
					rat_pose = d;
					rat_first = rat;
				}
				check (rat == rat_first, "B: the creature's table in the same slot on every visit");
				check (close_to (d, rat_pose), "B: the creature poses as on the first visit");
				if (round == 3)
				{	/* a kind met only in this visit: a creature that walked in, drawn when first seen */
					guar = load_model ("progs/guar.awsk");
					pose (guar, 0, 59);
				}
				if (round == 4)
				{	/* and one on an appended table resting on the common table */
					beast = load_model ("progs/beast.awsk");
					assert (beast->more == player);
					pose (beast, 0, 12);
					pose (beast, 13 + 48, 13 + 79);	/* the base's frames through it: the man's, posed here anyway */
				}
			}
			census[place][round] = reading ();
			if (!place && round == 4 && AW_SkelTablesCensusPrint)
				AW_SkelTablesCensusPrint ("a");
		}
	printf ("visit         start: heap bytes, stdio bytes, files   census: heap bytes, stdio bytes, files\n");
	for (round=1 ; round<=ROUNDS ; round++)
		for (place=0 ; place<2 ; place++)
		{
			if (round == ROUNDS && place == 1)
				break;
			if (round == ROUNDS)
				printf ("%c round %d     %7ld %7ld %3d   (arrival only)\n", 'A' + place, round, start[place][round].heap,
					start[place][round].stdio, start[place][round].files);
			else
				printf ("%c round %d     %7ld %7ld %3d            %7ld %7ld %3d\n", 'A' + place, round,
					start[place][round].heap, start[place][round].stdio, start[place][round].files,
					census[place][round].heap, census[place][round].stdio, census[place][round].files);
		}
	for (round=3 ; round<=ROUNDS ; round++)
		printf ("A round %d start against round 2: %+ld bytes, %+d files\n", round,
			total (start[0][round]) - total (start[0][2]), start[0][round].files - start[0][2].files);
	for (round=3 ; round<=4 ; round++)
		printf ("B round %d start against round 2: %+ld bytes, %+d files\n", round,
			total (start[1][round]) - total (start[1][2]), start[1][round].files - start[1][2].files);
	/* (1) flat after the first round */
	for (round=3 ; round<=ROUNDS ; round++)
		check (same (start[0][round], start[0][2]), "(1) A's start reads as on round 2");
	for (round=3 ; round<=4 ; round++)
	{
		check (same (start[1][round], start[1][2]), "(1) B's start reads as on round 2");
		check (same (census[0][round], census[0][2]), "(1) A's census reads as on round 2");
	}
	/* (2) no stdio buffer with an open table file */
	for (round=1 ; round<=ROUNDS ; round++)
		for (place=0 ; place<2 ; place++)
			if (!(round == ROUNDS && place == 1))
				check (!start[place][round].stdio && (round == ROUNDS || !census[place][round].stdio),
					"(2) the open table files hold no stdio buffer");
	/* (3) A's census: the common table (the player, the woman's view) and A's creature, nothing else */
	for (round=1 ; round<=4 ; round++)
		check (census[0][round].files == 2, "(3) A's census: two files open (the common table, A's creature)");
	/* (4) the player's table never given back: opened once */
	check (human_opens == 1, "(4) the player's table opened once in the whole run");
	printf ("flat from round 2: A start %ld bytes %d files, A census %ld bytes %d files, B start %ld bytes %d files\n",
		total (start[0][2]), start[0][2].files, total (census[0][2]), census[0][2].files, total (start[1][2]),
		start[1][2].files);
	/* (5) the whole store given back (aw_skel_release.c, before a room) */
	AW_SkelTablesRelease ();
	AW_SkelTablesBytes (&held, &disk, &index);
	check (!held && !disk && !index && opens == closes && !heap_live && !stdio_bytes,
		"(5) the whole store given back: every file closed, every byte freed");
	printf ("whole store given back: %d files opened, %d closed, %ld heap bytes, %ld stdio bytes held\n", opens, closes,
		heap_live, stdio_bytes);
	printf ("%s: %d checks failed\n", failed ? "FAILED" : "passed", failed);
	return failed ? 1 : 0;
}
