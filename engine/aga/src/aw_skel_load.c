/* aw_skel_load.c: the shared animation tables skeletal models name (aw_skel.h), each loaded once by its path and
 * kept while a loaded model uses it: one table serves every humanoid (docs/MODULAR_NPCS.md, "Runtime method C"). A
 * table that cannot be read or is invalid says so once on the console; its models then draw their rest frame. A table
 * only one look uses (the werewolf's) is given back on its own when that look ends (AW_SkelTableRelease) and loaded
 * again by the next lookup; at every map change the tables no loaded model uses are given back the same way, and the
 * frames the stay that ended did not pose (AW_SkelTablesNewMap, FAST-RAM-FALLS-ON-REPEATED-VISITS-75). */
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

/* 24: the three humanoid tables and their views, and the creatures on their own or appended tables (one each) that a
 * window or a room shows at once (8 before the creature tables, CREATURE-TABLES-54) */
#define AW_SKEL_TABLES	24

/* released (WEREWOLF-TABLES-STAY-LOADED-68): the table given back on its own (AW_SkelTableRelease); the slot keeps its
 * name, so the next lookup of that name loads the same file into the same slot */
static struct {
	char			name[AW_SKEL_TABLE_NAME];
	unsigned char	*data;
	long			size;
	aw_skel_table_t	table;
	int				failed, released;
} tables[AW_SKEL_TABLES];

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
	return given;
}

/* ---- one table given back (WEREWOLF-TABLES-STAY-LOADED-68, v0.0.68) ----
 * The maintainer's rule (every swap releases the previous set at once, FP-ARMS-NO-MODEL-SLOT-67): the werewolf's two
 * tables (progs/werewolf.awsk 431,734 bytes, progs/werewolf_1st.awsk 80,460 bytes on disk) are held only while the form
 * is drawn. AW_SkelTableRelease gives back the table NAME (a file's table, not a view): its index, the frames read so
 * far, its open file, and the views of it ("NAME|f": copies that point into it). The slots keep their names (released),
 * so the next lookup loads the same file into the same slot and a table pointer a caller kept never means another
 * table. IN_USE (the caller's model table, aw_view.c) says whether a loaded model still points into a table; a table a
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

/* dbg memcensus (aw_census.c, MAP the map's name): the file tables held now with their open files, index and frames
 * read, and what the last map change and all of them gave back */
void AW_SkelTablesCensusPrint (const char *map);
void AW_SkelTablesCensusPrint (const char *map)
{
	unsigned long index = 0;
	int i, held = 0, files = 0;
	for (i=0 ; i<AW_SKEL_TABLES ; i++)
		if (tables[i].data)
		{
			held++;
			index += (unsigned long)tables[i].size;
			if (tables[i].table.pages && ((aw_skel_pages_t *)tables[i].table.pages)->f)
				files++;
		}
	Con_Printf ("Memory census (%s): animation tables %d held, %d files open, index %lu KiB, frames %lu KiB read; "
		"the last map change gave back %d tables and %d frame chunks, %lu KiB (%lu KiB at %lu changes)\n", map, held,
		files, index / 1024, paged_held / 1024, newmap_tables, newmap_chunks, newmap_last / 1024, newmap_bytes / 1024,
		newmap_changes);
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
	if (i == AW_SKEL_TABLES)
		return NULL;		/* more tables than any game has: refuse quietly, the rest frame draws */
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
			if (!(of = AW_SkelTableFor (file)))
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
		of = strcmp (base, name) ? AW_SkelTableFor (base) : NULL;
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
