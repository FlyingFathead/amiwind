/* aw_skel_load.c: the shared animation tables skeletal models name (aw_skel.h), each loaded once by its path and
 * kept while a loaded model uses it: one table serves every humanoid (docs/MODULAR_NPCS.md, "Runtime method C"). A
 * table that cannot be read or is invalid says so once on the console; its models then draw their rest frame. A table
 * only one look uses (the werewolf's) is given back on its own when that look ends (AW_SkelTableRelease) and loaded
 * again by the next lookup; at every map change the tables no loaded model uses are given back the same way, and the
 * frames the stay that ended did not pose (AW_SkelTablesNewMap, FAST-RAM-FALLS-ON-REPEATED-VISITS-75). A slot whose
 * table was given back takes another table when every slot has a name (slot_for, v0.0.76). */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_tryalloc.h"
#ifdef AMIGA
#include <proto/exec.h>
#include <exec/memory.h>
/* The toolchain's malloc never returns NULL: when exec has no block for it, its allocator (libc malloc.o,
 * MemMap::alloc) stores through the NULL AllocMem gave it and stops on TRAP #7, a Software Failure #80000027
 * (SKEL-16MB-TRAP-52: the female table at 16 MB of Fast RAM). A table is only asked for when the largest free block
 * holds it with room to spare; otherwise it is refused as unreadable and its models draw their rest frame. */
#define AW_SKEL_ALLOC_SPARE	65536L
static void *table_alloc (long size)
{
	long largest = (long)AvailMem (MEMF_LARGEST);
	if (largest < size + 4 + AW_SKEL_ALLOC_SPARE)
	{
		Con_Printf ("Animation table: no memory for %ld bytes (largest free block %ld)\n", size, largest);
		return NULL;
	}
	return AW_TryMalloc (size);
}
#else
#define table_alloc(size)	AW_TryMalloc (size)
#endif

extern int com_fopen_buffer;	/* aw_fopenbuf.c: the stdio buffer of the next COM_FOpenFile (-1 none, 0 16 KiB) */

/* THE SLOTS (v0.0.76, ANIM-TABLE-SLOTS-RUN-OUT-76, found with FAST-RAM-FALLS-ON-REPEATED-VISITS-75). A slot holds one
 * table name: a file's table, a view of one ("NAME|f") or an appended table. 64 is set from the measured need: the most
 * tables in use at once, the
 * views counted, in the busiest stay of the shipped game (the v0.0.75 image's models and actor table, counted per
 * map: placed actors and every level of their levelled lists). An exterior is one stay (its cells stream in without a
 * map change, and a model met stays loaded until the cache needs its block): up to 42 on Vvardenfell, 22 on Solstheim;
 * the busiest room map 14. With the player's 6 (the common table, its woman's view, the beast's and the first-person
 * tables, the werewolf's two) and the summoned creatures' 16: 49 on Vvardenfell, 41 on Solstheim, 34 in that room.
 * The image names 95 tables in all. 540 bytes a slot on the 68040 build (34,560 for 64; 24 slots of 544 were 13,056).
 * Before, a slot was named for the whole session (a table given back kept its slot for its own name), so after 24 names
 * in a session, about 18 creature kinds besides the humanoid tables, every new kind drew its rest frame until a room's
 * growth gave the whole store back. Now a name the store does not hold takes a slot whose table was given back
 * (slot_for); a slot whose table is in use is kept. 24 before, from CREATURE-TABLES-54 (8 before the creature tables). */
#define AW_SKEL_TABLES	64

/* released (WEREWOLF-TABLES-STAY-LOADED-68): the table given back on its own (AW_SkelTableRelease); the slot keeps its
 * name, so the next lookup of that name loads the same file into the same slot, until slot_for gives the slot to
 * another name. busy: the table is being loaded (its view's file or its appended table's base looked up meanwhile):
 * never given back under it */
static struct {
	char			name[AW_SKEL_TABLE_NAME];
	unsigned char	*data;
	long			size;
	aw_skel_table_t	table;
	unsigned char	failed, released, busy;
} tables[AW_SKEL_TABLES];

/* set by the engine (aw_skel_release.c AW_SkelReleaseInit), NULL in the native tests unless a test sets them:
 * aw_skel_rebound, called with a slot's table pointer just before the slot holds another table (NULL: every slot, the
 * whole store given back), so that every cache keyed by a table pointer forgets it; aw_skel_make_room, the tables no
 * loaded model uses given back now (the models in memory read at the asking), when no slot is free */
void (*aw_skel_rebound) (const aw_skel_table_t *t);
long (*aw_skel_make_room) (void);
static int rebind_next;			/* the slot after the last one given to another name: the next looked at */
static unsigned long slots_reused, slots_refused;	/* dbg memcensus: slots given to another name, lookups refused */
static int refused_said;		/* the refusal said in this stay (once a map) */

/* ---- paged frames (WALK-CYCLES-57) ----
 * A table is held as its index (header, bones, groups, keys, base keys: 39 KB of the common table's 602 KB) and its
 * frames are read from the file in chunks of AW_SKEL_CHUNK the first time a pose needs one, then kept with the table:
 * a town whose people idle, turn, walk and run holds those groups' frames, not the 139 groups (deaths, attacks,
 * spellcasts, swims) nobody plays there. A chunk read is AW_SKEL_CHUNK x row bytes (3 KB for the common table), at the
 * moment an actor first poses a frame of it; the pose cache (r_alias.c) keeps the posed vertices as before. Frame 0's
 * row is read with the index and stands in for a chunk that cannot be read. aw_skel_paged 0: the previous method (the
 * whole file in one block), for the next table loaded. Rule: docs/MODULAR_NPCS.md "Paged animation frames". */
#define AW_SKEL_CHUNK	16
typedef struct {
	FILE			*f;				/* open without a stdio buffer (AW_SkelTableFor) */
	long			rows;			/* the file position of frame 0's row */
	int				row, frames, chunks;
	unsigned char	**chunk;		/* chunks pointers, NULL until read */
	unsigned char	*stamp;			/* per chunk, the map change count when a pose last asked for it (in chunk's block) */
	unsigned char	*row0;
	int				said;
} aw_skel_pages_t;
int aw_skel_paged = 1;
static unsigned long paged_held, paged_disk;	/* frame bytes read and kept / frame bytes in the paged files */
static unsigned char skel_map;	/* the map changes so far (AW_SkelTablesNewMap): a chunk posed in the stay now has it */

static void pages_free (aw_skel_pages_t *p)
{
	int c;
	if (!p)
		return;
	if (p->chunk)
	{
		for (c=0 ; c<p->chunks ; c++)
			if (p->chunk[c])
				free (p->chunk[c]);
		free (p->chunk);
	}
	if (p->row0)
		free (p->row0);
	if (p->f)
		fclose (p->f);
	free (p);
}

static const unsigned char *paged_row (const aw_skel_table_t *t, int frame)
{
	aw_skel_pages_t *p = (aw_skel_pages_t *)t->pages;
	int c, n;
	unsigned char *buf;
	if (!p || frame < 0 || frame >= p->frames)
		return p ? p->row0 : NULL;
	c = frame / AW_SKEL_CHUNK;
	if (!p->chunk[c])
	{
		n = p->frames - c * AW_SKEL_CHUNK;
		if (n > AW_SKEL_CHUNK)
			n = AW_SKEL_CHUNK;
		buf = table_alloc ((long)n * p->row);
		if (!buf || fseek (p->f, p->rows + (long)c * AW_SKEL_CHUNK * p->row, SEEK_SET) ||
			fread (buf, 1, (size_t)n * p->row, p->f) != (size_t)n * p->row)
		{
			if (buf)
				free (buf);
			if (!p->said)
				Con_Printf ("Animation table: frames %d.. could not be read; frame 0 stands in\n", c * AW_SKEL_CHUNK);
			p->said = 1;
			return p->row0;
		}
		p->chunk[c] = buf;
		paged_held += (unsigned long)n * p->row;
	}
	p->stamp[c] = skel_map;		/* posed in this stay: kept at the next map change */
	return p->chunk[c] + (long)(frame - c * AW_SKEL_CHUNK) * p->row;
}

/* "dbg animkit": the frame bytes held against the frame bytes on disk of the paged tables, and the index bytes */
void AW_SkelTablesBytes (unsigned long *held, unsigned long *disk, unsigned long *index)
{
	int i;
	*held = paged_held;
	*disk = paged_disk;
	*index = 0;
	for (i=0 ; i<AW_SKEL_TABLES ; i++)
		if (tables[i].data)
			*index += (unsigned long)tables[i].size;
}

/* Every table given back (aw_skel_release.c, before a room takes Fast RAM): the next lookup loads it again from its
 * file. The caller has flushed every model that points into them. Returns the bytes given back. */
unsigned long AW_SkelTablesRelease (void)
{
	unsigned long given = paged_held;
	int i;
	for (i=0 ; i<AW_SKEL_TABLES ; i++)
		if (tables[i].data)
		{
			free (tables[i].data);
			given += (unsigned long)tables[i].size;
			pages_free ((aw_skel_pages_t *)tables[i].table.pages);	/* a view's pages are its file's: data NULL */
		}
	memset (tables, 0, sizeof(tables));
	paged_held = paged_disk = 0;
	rebind_next = refused_said = 0;
	if (aw_skel_rebound)
		aw_skel_rebound (NULL);	/* the next lookups fill the slots anew: no kept table pointer means its table now */
	return given;
}

/* ---- one table given back (WEREWOLF-TABLES-STAY-LOADED-68, v0.0.68) ----
 * The maintainer's rule (every swap releases the previous set at once, FP-ARMS-NO-MODEL-SLOT-67): the werewolf's two
 * tables (progs/werewolf.awsk 431,734 bytes, progs/werewolf_1st.awsk 80,460 bytes on disk) are held only while the form
 * is drawn. AW_SkelTableRelease gives back the table NAME (a file's table, not a view): its index, the frames read so
 * far, its open file, and the views of it ("NAME|f": copies that point into it). The slots keep their names (released),
 * so the next lookup loads the same file into the same slot, until slot_for gives the slot to another table (v0.0.76:
 * announced first, so that a table pointer a caller kept is forgotten, never taken for the other table). IN_USE (the caller's model table, aw_view.c) says whether a loaded model still points into a table; a table a
 * model or an appended table (its base link, AW_SkelAppend) still uses is kept. Returns the bytes given back, 0 when the
 * table is not held, -1 when it is kept. */
static unsigned long pages_held_bytes (const aw_skel_pages_t *p)
{
	unsigned long bytes = 0;
	int c, n;
	for (c=0 ; p && p->chunk && c<p->chunks ; c++)
		if (p->chunk[c])
		{
			n = p->frames - c * AW_SKEL_CHUNK;
			bytes += (unsigned long)(n > AW_SKEL_CHUNK ? AW_SKEL_CHUNK : n) * (unsigned long)p->row;
		}
	return bytes;
}

static int is_view_of (const char *view, const char *name)
{
	size_t n = strlen (name);
	return !strncmp (view, name, n) && view[n] == '|';
}

/* declared here, as AW_SkelLinkAlias below, not in aw_skel.h: that header is in the reach of the build stages that read
 * the engine's limits (tools/build_cache.py C_HEADER_READERS), and its one caller declares it (aw_view.c) */
long AW_SkelTableRelease (const char *name, int (*in_use) (const aw_skel_table_t *t));
long AW_SkelTableRelease (const char *name, int (*in_use) (const aw_skel_table_t *t))
{
	int i, j;
	unsigned long given;
	aw_skel_pages_t *p;
	if (!name || strchr (name, '|'))
		return 0;
	for (i=0 ; i<AW_SKEL_TABLES && strcmp (tables[i].name, name) ; i++)
		;
	if (i == AW_SKEL_TABLES || tables[i].failed || tables[i].released || !tables[i].data)
		return 0;
	if (tables[i].busy)
		return -1;			/* being loaded: its appended table's base is looked up now */
	for (j=0 ; j<AW_SKEL_TABLES && tables[j].name[0] ; j++)
	{
		if (j == i || tables[j].failed || tables[j].released)
			continue;
		if (tables[j].table.more == &tables[i].table)
			return -1;		/* an appended table rests on it */
		if (is_view_of (tables[j].name, name) && in_use && in_use (&tables[j].table))
			return -1;
	}
	if (in_use && in_use (&tables[i].table))
		return -1;
	p = (aw_skel_pages_t *)tables[i].table.pages;
	given = (unsigned long)tables[i].size + pages_held_bytes (p);
	if (p)
	{
		paged_held -= pages_held_bytes (p);
		paged_disk -= (unsigned long)p->frames * (unsigned long)p->row;
		pages_free (p);		/* its chunks, frame 0's row and the open file */
	}
	free (tables[i].data);
	tables[i].data = NULL;
	tables[i].size = 0;
	memset (&tables[i].table, 0, sizeof(tables[i].table));
	tables[i].released = 1;
	for (j=0 ; j<AW_SKEL_TABLES && tables[j].name[0] ; j++)
		if (!tables[j].failed && !tables[j].released && is_view_of (tables[j].name, name))
		{
			memset (&tables[j].table, 0, sizeof(tables[j].table));
			tables[j].released = 1;
		}
	return (long)given;
}

/* ---- the map change (FAST-RAM-FALLS-ON-REPEATED-VISITS-75, v0.0.76) ----
 * The area change rule (model.c Mod_ClearAll, AREA-CHANGE-MEMORY-64: every area change frees the old area, nothing is
 * kept across it but the player's kept parts) for the tables. Before, every table a session met stayed loaded, with its
 * file open and every frame chunk it had read, until a room's growth gave them all back: each new kind of actor met (a
 * creature walking in, a fight) kept its index and its frames for good, and free Fast RAM fell on later visits of the
 * same place (at 32 MB, two towns in turn: 32 to 66 KiB at each visit that met a new kind, never given back). At every
 * map change (r_main.c R_NewMap, the new map's models loaded and the posed frames given back), IN_USE says whether a
 * loaded model points into a table: every file's table no loaded model (and no view of it) uses is given back by
 * AW_SkelTableRelease (its index, its frames, its file; the slot keeps its name, so the next lookup loads the same file
 * into the same slot), an appended table before the table it rests on; of the tables kept, the frame chunks no pose
 * asked for since the previous map change go too (read again when posed). Returns the bytes given back. */
static unsigned long newmap_changes, newmap_bytes, newmap_last;	/* every change: count, bytes; the last: bytes */
static int newmap_tables, newmap_chunks;		/* the last change: tables and frame chunks given back */

long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t));
long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t))
{
	unsigned long given = 0;
	long one;
	int i, c, n, again = 1;
	aw_skel_pages_t *p;
	newmap_tables = newmap_chunks = 0;
	refused_said = 0;		/* a refusal in the new stay is said again */
	while (again)		/* again while one goes: the table an appended table rested on may go next */
	{
		again = 0;
		for (i=0 ; i<AW_SKEL_TABLES && tables[i].name[0] ; i++)
			if (tables[i].data && !tables[i].failed && !tables[i].released && !strchr (tables[i].name, '|') &&
				(one = AW_SkelTableRelease (tables[i].name, in_use)) > 0)
			{
				given += (unsigned long)one;
				newmap_tables++;
				again = 1;
			}
	}
	for (i=0 ; i<AW_SKEL_TABLES && tables[i].name[0] ; i++)
	{
		/* a view's pages are its file's (data NULL): each file's chunks once */
		if (!tables[i].data || tables[i].failed || tables[i].released || !(p = (aw_skel_pages_t *)tables[i].table.pages))
			continue;
		for (c=0 ; c<p->chunks ; c++)
			if (p->chunk[c] && p->stamp[c] != skel_map)
			{
				n = p->frames - c * AW_SKEL_CHUNK;
				n = (n > AW_SKEL_CHUNK ? AW_SKEL_CHUNK : n) * p->row;
				free (p->chunk[c]);
				p->chunk[c] = NULL;
				paged_held -= (unsigned long)n;
				given += (unsigned long)n;
				newmap_chunks++;
			}
	}
	skel_map++;
	newmap_changes++;
	newmap_bytes += given;
	newmap_last = given;
	return (long)given;
}

/* THE SLOTS' MAKE-ROOM (v0.0.76): the same give-back as the map change's first part, asked for in the middle of a stay
 * when no slot is free (aw_skel_release.c AW_SkelMakeRoom, with the models in memory read at that moment): the frames
 * of the tables kept stay (the stay goes on), and a table being loaded is kept (busy). Returns the bytes given back. */
long AW_SkelTablesUnused (int (*in_use) (const aw_skel_table_t *t));
long AW_SkelTablesUnused (int (*in_use) (const aw_skel_table_t *t))
{
	unsigned long given = 0;
	long one;
	int i, again = 1;
	while (again)		/* again while one goes: the table an appended table rested on may go next */
	{
		again = 0;
		for (i=0 ; i<AW_SKEL_TABLES && tables[i].name[0] ; i++)
			if (tables[i].data && !tables[i].failed && !tables[i].released && !strchr (tables[i].name, '|') &&
				(one = AW_SkelTableRelease (tables[i].name, in_use)) > 0)
			{
				given += (unsigned long)one;
				again = 1;
			}
	}
	return (long)given;
}

/* THE SLOTS (v0.0.76): a free slot when every slot has a name: one whose table was given back (no loaded model used
 * it), or with FAILED one whose name could not be read; looked at in turn from the one after the slot last given to
 * another name, so the slots given back longest ago go first. -1 none */
static int free_slot (int failed)
{
	int k, i;
	for (k=0 ; k<AW_SKEL_TABLES ; k++)
	{
		i = (rebind_next + k) % AW_SKEL_TABLES;
		if (!tables[i].busy && (failed ? tables[i].failed : tables[i].released))
			return i;
	}
	return -1;
}

/* A slot for NAME, which no slot holds, when every slot has a name: a slot whose table was given back, then one whose
 * name could not be read (that name is tried again when it is asked for again); with neither, the tables no loaded
 * model uses are given back now (aw_skel_make_room) and a slot whose table was given back is taken. The slot's table
 * pointer is announced (aw_skel_rebound) before it means NAME, so that no cache keyed by it (the bones posed last, a
 * group's keys, a pick) takes it for the table it held. -1 when every slot holds a table in use: the caller's model
 * draws its rest frame, said once a stay and counted (dbg memcensus). Runs at a table request only, never per frame. */
static int slot_for (const char *name)
{
	int i = free_slot (0);
	if (i < 0)
		i = free_slot (1);
	if (i < 0 && aw_skel_make_room)
	{
		aw_skel_make_room ();
		i = free_slot (0);
	}
	if (i < 0)
	{
		slots_refused++;
		if (!refused_said)
			Con_Printf ("Animation tables: all %d slots hold a table in use; %s draws its rest frame (dbg memcensus)\n",
				AW_SKEL_TABLES, name);
		refused_said = 1;
		return -1;
	}
	rebind_next = (i + 1) % AW_SKEL_TABLES;
	if (aw_skel_rebound)
		aw_skel_rebound (&tables[i].table);
	if (tables[i].data)
		free (tables[i].data);		/* a name that failed with the whole-file method (aw_skel_paged 0) kept its block */
	memset (&tables[i], 0, sizeof(tables[i]));
	strncpy (tables[i].name, name, AW_SKEL_TABLE_NAME - 1);
	slots_reused++;
	return i;
}

/* dbg memcensus (aw_census.c, MAP the map's name): the file tables held now with their open files, index and frames
 * read, what the last map change and all of them gave back, and the slots: in use (a table or a view held), free (never
 * named or given back), unreadable (a name that could not be read), given to another name, lookups refused */
void AW_SkelTablesCensusPrint (const char *map);
void AW_SkelTablesCensusPrint (const char *map)
{
	unsigned long index = 0;
	int i, held = 0, files = 0, used = 0, free_slots = 0, unreadable = 0;
	for (i=0 ; i<AW_SKEL_TABLES ; i++)
	{
		if (tables[i].data)
		{
			held++;
			index += (unsigned long)tables[i].size;
			if (tables[i].table.pages && ((aw_skel_pages_t *)tables[i].table.pages)->f)
				files++;
		}
		if (!tables[i].name[0] || tables[i].released)
			free_slots++;
		else if (tables[i].failed)
			unreadable++;
		else
			used++;
	}
	Con_Printf ("Memory census (%s): animation tables %d held, %d files open, index %lu KiB, frames %lu KiB read; "
		"the last map change gave back %d tables and %d frame chunks, %lu KiB (%lu KiB at %lu changes); "
		"slots: %d of %d in use, %d free, %d unreadable, %lu reused, %lu refused\n", map, held,
		files, index / 1024, paged_held / 1024, newmap_tables, newmap_chunks, newmap_last / 1024, newmap_bytes / 1024,
		newmap_changes, used, AW_SKEL_TABLES, free_slots, unreadable, slots_reused, slots_refused);
}

/* The table at NAME's open file F (SIZE bytes) as its index and paged frames; 0 when it cannot be (said by the caller) */
static int load_paged (int i, FILE *f, int size)
{
	unsigned char head[AW_SKEL_HEADER + AW_SKEL_TABLE_NAME];
	long have = size < (int)sizeof(head) ? size : (long)sizeof(head), index, start = ftell (f);
	aw_skel_pages_t *p;
	if (start < 0 || fread (head, 1, (size_t)have, f) != (size_t)have || (index = AW_SkelIndexBytes (head, have)) < 0 ||
		index > size || !(tables[i].data = table_alloc (index)))
		return 0;
	tables[i].size = index;
	memcpy (tables[i].data, head, (size_t)(have < index ? have : index));
	if ((index > have && fread (tables[i].data + have, 1, (size_t)(index - have), f) != (size_t)(index - have)) ||
		!AW_SkelParseIndex (tables[i].data, index, size, &tables[i].table) || tables[i].table.own_frames < 1 ||
		!(p = (aw_skel_pages_t *)table_alloc (sizeof(*p))))
		return 0;
	memset (p, 0, sizeof(*p));
	tables[i].table.pages = p;
	p->f = f;
	p->rows = start + index;
	p->row = tables[i].table.row;
	p->frames = tables[i].table.own_frames;
	p->chunks = (p->frames + AW_SKEL_CHUNK - 1) / AW_SKEL_CHUNK;
	/* the chunk pointers, then one stamp a chunk (the map change count of its last pose), in one block */
	if (!(p->chunk = (unsigned char **)table_alloc ((long)p->chunks * (long)(sizeof(*p->chunk) + 1))) ||
		!(p->row0 = table_alloc (p->row > 0 ? p->row : 1)))
		return 0;
	memset (p->chunk, 0, (size_t)p->chunks * (sizeof(*p->chunk) + 1));
	p->stamp = (unsigned char *)(p->chunk + p->chunks);
	if (p->row > 0 && fread (p->row0, 1, (size_t)p->row, f) != (size_t)p->row)
		return 0;
	tables[i].table.row_of = paged_row;
	paged_disk += (unsigned long)p->frames * (unsigned long)p->row;
	return 1;
}

/* model.c's generic alias loader (aw_alias_skel_link, ANIMKIT-COVERAGE-35): the skeletal block BLOCK (SIZE bytes, in
 * the model's own memory after H) linked to its table as the alias stream links it (model_alias_stream.inc); 1 and
 * *frames the table's frames, 0 when the block or its table does not fit (the model keeps its rest frame). */
int AW_SkelLinkAlias (aliashdr_t *h, byte *block, long size, int verts, int *frames);
int AW_SkelLinkAlias (aliashdr_t *h, byte *block, long size, int verts, int *frames)
{
	aw_skel_block_t b;
	const aw_skel_table_t *table;
	if (!AW_SkelBlockParse (block, size, verts, &b) || !(table = AW_SkelTableFor (b.table)) ||
		table->frames != b.frames || !AW_SkelBlockFits (&b, table->bones))
	{
		Con_Printf ("Skeletal model (generic loader): animation table missing or not matching, rest pose\n");
		return 0;
	}
	h->aw_skel = (int)(block - (byte *)h);
	h->aw_skel_table = table;
	*frames = b.frames;
	return 1;
}

/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 (declared where it is used, aw_animkit.c; aw_skel.h keys build stages): the table
 * at game path NAME when it is in memory now (loaded and not given back), never loaded for the asking; NULL otherwise */
const aw_skel_table_t *AW_SkelTableLoaded (const char *name);
const aw_skel_table_t *AW_SkelTableLoaded (const char *name)
{
	int i;
	for (i=0 ; name && i<AW_SKEL_TABLES && tables[i].name[0] ; i++)
		if (!strcmp (tables[i].name, name))
			return tables[i].released || tables[i].failed ? NULL : &tables[i].table;
	return NULL;
}

/* FIGHT-FRAMES-REOPEN-MODELS-74 (v0.0.76; declared where it is used, aw_items.c bones_table; aw_skel.h keys build
 * stages): 1 when T is a slot's table that is in memory now (loaded, not given back, not failed, not being loaded), 0
 * otherwise; T is compared, never read. A slot given to another table tells its keepers first (aw_skel_release.c
 * AW_SkelRebound), so a kept T that is live is still its own table. */
int AW_SkelTableLive (const void *t);
int AW_SkelTableLive (const void *t)
{
	int i;
	for (i=0 ; t && i<AW_SKEL_TABLES ; i++)
		if ((const void *)&tables[i].table == t)
			return tables[i].name[0] && !tables[i].released && !tables[i].failed && !tables[i].busy;
	return 0;
}

const aw_skel_table_t *AW_SkelTableFor (const char *name)
{
	int i, size;
	FILE *f;
	for (i=0 ; i<AW_SKEL_TABLES && tables[i].name[0] ; i++)
		if (!strcmp (tables[i].name, name))
		{
			if (!tables[i].released)
				return tables[i].failed ? NULL : &tables[i].table;
			tables[i].released = 0;		/* given back on its own: loaded again into its own slot */
			break;
		}
	/* every slot named and none NAME's: a slot whose table was given back, said and counted when none is (slot_for) */
	if (i == AW_SKEL_TABLES && (i = slot_for (name)) < 0)
		return NULL;
	if (!tables[i].name[0])
		strncpy (tables[i].name, name, AW_SKEL_TABLE_NAME - 1);
	{
		/* "progs/humanoid.awsk|f": a view of a table, its file loaded once with the table's (SKEL-TABLE-SHARED-
		 * FEMALE-52: the female groups live in the common table as "f:..."); its lookups try "f:" + name first */
		const char *bar = strchr (name, '|');
		if (bar)
		{
			char file[AW_SKEL_TABLE_NAME];
			const aw_skel_table_t *of;
			int n = (int)(bar - name), k;
			/* "progs/humanoid.awsk|d|f": several prefixes in order (DANCER-OWN-ANIM-IGNORED-53), "d:f:" */
			if (n <= 0 || n >= AW_SKEL_TABLE_NAME || !bar[1] || strstr (bar, "||") || bar[strlen (bar) - 1] == '|' ||
				strlen (bar + 1) + 2 > AW_SKEL_PREFIX || strchr (bar, ':'))
			{
				tables[i].failed = 1;
				Con_Printf ("Animation table %s: not a table view\n", name);
				return NULL;
			}
			memcpy (file, name, n);
			file[n] = 0;
			tables[i].busy = 1;		/* its slot kept while the file takes one (slot_for) */
			of = AW_SkelTableFor (file);
			tables[i].busy = 0;
			if (!of)
			{
				tables[i].failed = 1;
				return NULL;
			}
			tables[i].table = *of;
			tables[i].table.prefix[0] = 0;
			for (k=1 ; ; k++)
			{
				if (!bar[k] || bar[k] == '|')
				{
					strcat (tables[i].table.prefix, ":");
					if (!bar[k])
						break;
					continue;
				}
				{
					char c[2] = {bar[k], 0};
					strcat (tables[i].table.prefix, c);
				}
			}
			return &tables[i].table;
		}
	}
	/* FAST-RAM-FALLS-ON-REPEATED-VISITS-75: a paged table's file stays open with the table and is read in whole pieces
	 * (its header, its index, frame 0's row, a chunk: one fseek and one fread each), so it is opened without a stdio
	 * buffer: each fread is one read into the table's own block. With the 16 KiB buffer every open gets (common.c
	 * COM_FOpenFile), each table held 16 KiB of the C library's memory pool for as long as it was loaded. */
	com_fopen_buffer = aw_skel_paged ? -1 : 0;
	size = COM_FOpenFile ((char *)name, &f);
	com_fopen_buffer = 0;
	if (!f || size <= 0)
	{
		tables[i].failed = 1;
		Con_Printf ("Animation table %s: not found\n", name);
		return NULL;
	}
	if (aw_skel_paged)
	{
		/* the index now, the frames when posed (the file stays open with the table) */
		if (!load_paged (i, f, size))
		{
			aw_skel_pages_t *p = (aw_skel_pages_t *)tables[i].table.pages;
			if (p)
			{
				p->f = NULL;
				pages_free (p);
			}
			if (tables[i].data)
				free (tables[i].data);
			tables[i].data = NULL;
			tables[i].table.pages = NULL;
			fclose (f);
			tables[i].failed = 1;
			Con_Printf ("Animation table %s: unreadable or invalid\n", name);
			return NULL;
		}
	}
	else
	{
		tables[i].data = table_alloc (size);
		tables[i].size = size;
		if (!tables[i].data || fread (tables[i].data, 1, size, f) != (size_t)size ||
			!AW_SkelParse (tables[i].data, size, &tables[i].table))
		{
			fclose (f);
			tables[i].failed = 1;
			Con_Printf ("Animation table %s: unreadable or invalid\n", name);
			return NULL;
		}
		fclose (f);
	}
	if (tables[i].table.base_name[0])
	{
		/* an appended table (version 3, CREATURE-APPENDED-TABLE-54): its base loaded once, shared (the creature's own
		 * file holds only its own groups; every other group is the base's) */
		char base[AW_SKEL_TABLE_NAME];
		const aw_skel_table_t *of;
		strcpy (base, tables[i].table.base_name);
		tables[i].busy = 1;		/* never given back while its base takes a slot (aw_skel_make_room) */
		of = strcmp (base, name) ? AW_SkelTableFor (base) : NULL;
		tables[i].busy = 0;
		if (!of || !AW_SkelAppend (&tables[i].table, of))
		{
			free (tables[i].data);
			tables[i].data = NULL;
			pages_free ((aw_skel_pages_t *)tables[i].table.pages);
			tables[i].table.pages = NULL;
			tables[i].failed = 1;
			Con_Printf ("Animation table %s: its base %s is missing or does not fit\n", name, base);
			return NULL;
		}
	}
	return &tables[i].table;
}
