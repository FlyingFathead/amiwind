/* SPDX-License-Identifier: GPL-2.0-or-later
 * ROOM-FIRST-LOAD-SLOW-67 (fix 3): aw_spike.h AW_DiskFseek keeps a seek to the place a read-only stream already stands
 * at and passes every other one on. The fseek the wrapper calls is counted here (an object-like macro, so the
 * wrapper's "(fseek)" calls it); the C library's own read-only test (newlib's flags on the Amiga) is replaced by
 * AW_SEEK_KNOWN = the stream the test names. Every read is checked against the file's bytes, so a kept seek that left
 * the stream elsewhere fails. Counted in seeks, never timed. */
#define AMIGA 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fs_seeks;
static int counted_fseek (FILE *f, long offset, int whence)
{
	fs_seeks++;
	return fseek (f, offset, whence);
}
static FILE *known;
#define AW_SEEK_KNOWN(f)	((f) == known)
#define fseek counted_fseek
#define AW_DISKWAIT_WRAPPED
#define AW_SEEK_SAME_BODY
#include "aw_spike.h"

double aw_wait_time[AW_WAITS];
int aw_disk_depth;
double Sys_FloatTime (void) { return 0.0; }
int aw_loadtrace_on;
void (*aw_load_disk_tick)(void);	/* LOADING-PROGRESS-BAR-73: no load here */
unsigned long AW_LoadTraceBegin (int op, const void *file, const char *name, long bytes)
{
	(void)op; (void)file; (void)name; (void)bytes;
	return 0;
}
void AW_LoadTraceEnd (unsigned long seq, long result, const void *file) { (void)seq; (void)result; (void)file; }
int aw_seek_same = 1;
unsigned long aw_seeks_asked, aw_seeks_kept;

#define BYTES	100000L
static int failures;
static void expect (const char *what, long got, long want)
{
	if (got != want)
	{
		printf ("FAIL %s: %ld, expected %ld\n", what, got, want);
		failures++;
	}
}

/* seek to AT through the wrapper and read N bytes; every byte checked against the file's pattern */
static void read_at (FILE *f, long at, int n, const char *what)
{
	unsigned char buf[512];
	int i;
	expect (what, fseek (f, at, SEEK_SET), 0);
	expect (what, (long)fread (buf, 1, (size_t)n, f), n);
	for (i = 0; i < n; i++)
		if (buf[i] != (unsigned char)((at + i) * 7 + 3))
		{
			printf ("FAIL %s: byte %ld is %d\n", what, at + i, buf[i]);
			failures++;
			return;
		}
}

static void counts (const char *what, int seeks, unsigned long asked, unsigned long kept)
{
	char line[128];
	snprintf (line, sizeof line, "%s: seeks reaching the library", what);
	expect (line, fs_seeks, seeks);
	snprintf (line, sizeof line, "%s: asked", what);
	expect (line, (long)aw_seeks_asked, (long)asked);
	snprintf (line, sizeof line, "%s: kept", what);
	expect (line, (long)aw_seeks_kept, (long)kept);
	printf ("%s: %d seeks reached the library, %lu asked, %lu kept\n", what, fs_seeks, aw_seeks_asked, aw_seeks_kept);
	fs_seeks = 0;
	aw_seeks_asked = aw_seeks_kept = 0;
}

int main (int argc, char **argv)
{
	FILE *w, *f;
	long i;
	unsigned char c;
	const char *path = argc > 1 ? argv[1] : "seek-same.bin";
	w = (fopen) (path, "wb");
	if (!w)
		return 2;
	for (i = 0; i < BYTES; i++)
	{
		c = (unsigned char)(i * 7 + 3);
		(fwrite) (&c, 1, 1, w);
	}
	(fclose) (w);
	f = (fopen) (path, "rb");
	if (!f)
		return 2;
	setvbuf (f, NULL, _IOFBF, 16384);
	known = f;

	/* a model's header and lumps one after another (from the place the open left it at), a far texture's header and
	 * pixels, and back to the next lump: the four seeks to where the stream stood kept, the two jumps asked */
	read_at (f, 0, 124, "header");
	read_at (f, 124, 400, "lump 1, where the header ended");
	read_at (f, 524, 300, "lump 2, where lump 1 ended");
	read_at (f, 90000, 40, "a texture header far on");
	read_at (f, 90040, 500, "its pixels, where the header ended");
	read_at (f, 824, 200, "lump 3, back");
	counts ("switch on", 2, 2, 4);

	/* switch off: every seek passed on, the bytes the same */
	aw_seek_same = 0;
	read_at (f, 0, 124, "off: header");
	read_at (f, 124, 400, "off: lump 1");
	read_at (f, 524, 300, "off: lump 2");
	counts ("switch off", 3, 3, 0);
	aw_seek_same = 1;

	/* not SEEK_SET, or a stream the library cannot vouch for: passed on */
	expect ("seek by 0 from the current place", fseek (f, 0L, SEEK_CUR), 0);
	known = NULL;
	read_at (f, 824, 100, "unknown stream at its own place");
	known = f;
	counts ("SEEK_CUR and an unknown stream", 2, 2, 0);

	/* at the end of the file: the seek clears it, so it is passed on, and the read after it gets its bytes */
	read_at (f, BYTES - 100, 100, "the last bytes");
	{
		unsigned char more[8];
		expect ("a read past the end", (long)fread (more, 1, sizeof more, f), 0);
	}
	expect ("the end is seen", feof (f) != 0, 1);
	expect ("a seek where it stands at the end", fseek (f, BYTES, SEEK_SET), 0);
	expect ("the end cleared by the seek", feof (f) != 0, 0);
	read_at (f, BYTES - 8, 8, "back before the end");
	counts ("at the end of the file", 3, 3, 0);

	(fclose) (f);
	if (failures)
		return 1;
	printf ("seek same ok\n");
	return 0;
}
