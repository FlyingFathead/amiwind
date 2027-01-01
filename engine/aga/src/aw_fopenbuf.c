/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The stdio buffer of the next file COM_FOpenFile opens from a directory (common.c; 0: its 16 KiB). A caller that only
 * binary-searches a file (aw_inventory.c: focus.awf's contents, owners and references) sets a small one around its
 * open, so a search step reads a few hundred bytes instead of refilling 16 KiB (TRADEHOUSE-LONG-FRAME-59). -1: none (the
 * file unbuffered, each fread one read straight into the caller's block): a file kept open that is read only in whole
 * pieces, an animation table's (aw_skel_load.c, FAST-RAM-FALLS-ON-REPEATED-VISITS-75). Its own file so that common.c,
 * aw_inventory.c and aw_skel_load.c each link without the others (the native tests). */
int com_fopen_buffer;
/* FILE-LOOKUPS-FEWER-SHORTER-79: the file closed last is handed on when the same name is asked next.
 * A model's loaders each open it by name (the brush loader reads 124 bytes, the sprite loader 4, the model loader the
 * file): three searches, three walks of a folder's name chain, three lengths and three fills of the 16 KiB buffer for one
 * file. The search (common.c COM_FindFile) notes the file it opened last (AW_KeptOpened); when its reader closes it, the
 * close is left out (AW_KeptClosed, from aw_spike.h AW_DiskFclose) and the next search for that name, with the same buffer
 * asked, gets it back (AW_KeptAgain; the caller sets it to its start). One file at most, and never for long: it is
 * really closed before any other file is opened (aw_spike.h AW_DiskFopen: reads and writes alike, so a save, a screenshot
 * and a config file find nothing of ours open), before a file is deleted or renamed (amiga_stubs.c, aw_editdisk.h) and at
 * the end of every frame (aw_spike.c AW_SpikeFrame), so nothing is held between two frames.
 * The note names a stream by its address, and the C library gives a closed stream's address out again: so the note goes
 * before the stream does. A close that is not left out takes it (AW_KeptClosed), every open here drops it, and a unit without
 * the wrappers that closes a stream of the search calls AW_KeptForget first. None does: the two units that open files
 * without them (aw_log.c, aw_loadtrace.c) close their own (tests/test_file_once.py). */
#include <stdio.h>
#include <string.h>
#define AW_KEPT_NAME 128		/* common.h MAX_OSPATH: a longer name is not kept */
static struct
{
	FILE	*file;		/* the file the search opened last; NULL: none */
	int		closed;		/* its reader has closed it: ours to hand on or to close */
	int		size, buffer;
	long	start;
	char	name[AW_KEPT_NAME];
} aw_kept;
unsigned long aw_files_kept;	/* searches answered this way since the last scene (aw_loadtrace.c prints them) */
void AW_KeptDrop (void);		/* the same lines stand in aw_spike.h, for the units with the wrappers */
void AW_KeptOpened (FILE *f, const char *name, int size, long start);
int AW_KeptClosed (FILE *f);
void AW_KeptForget (const FILE *f);
FILE *AW_KeptAgain (const char *name, int *size, long *start);

void AW_KeptDrop (void)
{
	FILE *f = aw_kept.closed ? aw_kept.file : NULL;
	aw_kept.file = NULL;
	aw_kept.closed = 0;
	if (f)
		fclose (f);
}

void AW_KeptOpened (FILE *f, const char *name, int size, long start)
{
	size_t n = strlen (name);
	if (aw_kept.closed)
		AW_KeptDrop ();
	aw_kept.file = NULL;
	if (!f || n >= sizeof (aw_kept.name))
		return;
	memcpy (aw_kept.name, name, n + 1);
	aw_kept.file = f;
	aw_kept.size = size;
	aw_kept.start = start;
	aw_kept.buffer = com_fopen_buffer;
}

/* 1: F's close is left out. 0: the caller closes it really, and nothing here names its address any more (a stream that saw an
 * error, one closed twice) */
int AW_KeptClosed (FILE *f)
{
	if (!f || f != aw_kept.file)
		return 0;
	if (!aw_kept.closed && !ferror (f))
		return aw_kept.closed = 1;
	aw_kept.file = NULL;
	aw_kept.closed = 0;
	return 0;
}

void AW_KeptForget (const FILE *f)
{
	if (f && f == aw_kept.file && !aw_kept.closed)
		aw_kept.file = NULL;		/* its address is another file's now, or is about to be */
}

FILE *AW_KeptAgain (const char *name, int *size, long *start)
{
	FILE *f = aw_kept.file;
	if (!aw_kept.closed || aw_kept.buffer != com_fopen_buffer || strcmp (aw_kept.name, name))
		return NULL;
	aw_kept.closed = 0;
	*size = aw_kept.size;
	*start = aw_kept.start;
	aw_files_kept++;
	return f;
}
/* STORAGE-AUDIT-SINGLE-PARTITION-77: how a file, or a record of one, that is packed as a whole is read (aw_blockfile.h). Set at
 * the start (host.c), before the first of them. Here for the same reason: common.c and aw_inventory.c read through it */
#include "aw_blockfile.h"
const aw_modelpack_t *aw_packed_whole;
