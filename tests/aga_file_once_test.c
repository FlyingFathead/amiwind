/* SPDX-License-Identifier: GPL-2.0-or-later
 * FILE-LOOKUPS-FEWER-SHORTER-79: how often the engine asks the disk for a name, and what a length costs. The Amiga's side of
 * common.c, sys_file_amiga.c and aw_fopenbuf.c (compiled with AMIGA, the DOS calls faked here over the host's files): every
 * fopen that reaches the C library is a search of the folders, counted by name; a seek to a file's end counts the
 * extension blocks FFS would walk (72 data blocks each); the streams open at once are counted. The readers are the ones of
 * model.c: each opens the model by name itself. Counted, never timed. */
#include "quakedef.h"
#include <assert.h>
#include <sys/stat.h>
#include <proto/dos.h>
#define AW_SEEK_SAME_BODY
#define AW_SEEK_KNOWN(f)	1		/* every stream here is opened read-only through the search */
#define AW_SEEK_BUFFERED(f,at)	0	/* the library's own buffer: tests/aga_seek_buffer_test.c */
#include "aw_spike.h"

/* ---- the C library's calls, counted (linked with --wrap) */
extern FILE *__real_fopen (const char *path, const char *mode);
extern int __real_fclose (FILE *f);
extern int __real_fseek (FILE *f, long offset, int whence);
static int opens, misses, writes, closes, open_now, open_most, walked, examined, locks;
static char last_open[256];
/* SAME_PLACE: a stream closed is set aside and the next open gets its address, as the C library does when it has just freed
 * that block; here always, whatever the host's library would do */
static int same_place;
static FILE *aside;
FILE *__wrap_fopen (const char *path, const char *mode)
{
	FILE *f = aside ? freopen (path, mode, aside) : __real_fopen (path, mode);
	aside = NULL;
	opens++;
	snprintf (last_open, sizeof (last_open), "%s", path);
	if (*mode != 'r')
		writes++;
	if (!f)
		misses++;
	else if (++open_now > open_most)
		open_most = open_now;
	return f;
}
int __wrap_fclose (FILE *f)
{
	closes++;
	open_now--;
	if (!same_place || aside)
		return __real_fclose (f);
	aside = freopen ("/dev/null", "rb", f);
	assert (aside == f);
	return 0;
}
int __wrap_fseek (FILE *f, long offset, int whence)
{
	int r = __real_fseek (f, offset, whence);
	if (whence == SEEK_END)
	{
		long blocks = (ftell (f) + 511) / 512;
		walked += blocks ? (int)((blocks - 1) / 72) : 0;
	}
	return r;
}
/* ---- dos.library: a lock is a path, its Examine the header block's length */
static char locked[256];
static int examine_fails;
BPTR Lock (char *path, long mode)
{
	struct stat st;
	(void)mode;
	locks++;
	if (stat (path, &st))
		return 0;
	snprintf (locked, sizeof (locked), "%s", path);
	return 1;
}
int Examine (BPTR lock, struct FileInfoBlock *info)
{
	struct stat st;
	examined++;
	if (!lock || examine_fails || stat (locked, &st))
		return 0;
	info->fib_DirEntryType = S_ISDIR (st.st_mode) ? 2 : -3;
	info->fib_Size = st.st_size;
	return 1;
}
void UnLock (BPTR lock) {(void)lock; locks--;}

/* ---- the engine around it */
static char heap[1 << 20];
static int used;
static void *room (int size) {void *p = heap + used; used += (size + 15) & ~15; assert (used <= (int)sizeof (heap)); return p;}
void *Hunk_Alloc (int size) {return memset (room (size), 0, size);}
void *Hunk_AllocName (int size, char *name) {(void)name; return Hunk_Alloc (size);}
void *Hunk_TempAlloc (int size) {return room (size);}
void *Z_Malloc (int size) {return Hunk_Alloc (size);}
void *Cache_Alloc (cache_user_t *c, int size, char *name) {(void)name; return c->data = room (size);}
void Con_Printf (char *fmt, ...) {(void)fmt;}
void Con_DPrintf (char *fmt, ...) {(void)fmt;}
void Sys_Printf (char *fmt, ...) {(void)fmt;}
void Sys_Error (char *error, ...) {printf ("Sys_Error: %s\n", error); exit (3);}
double Sys_FloatTime (void) {return 0;}
void Cmd_AddCommand (char *name, xcommand_t f) {(void)name; (void)f;}
void Cvar_RegisterVariable (cvar_t *v) {(void)v;}
void Cvar_Set (char *name, char *value) {(void)name; (void)value;}
void Draw_BeginDisc (void) {}
void Draw_EndDisc (void) {}
void CRC_Init (unsigned short *crc) {*crc = 0;}
void CRC_ProcessByte (unsigned short *crc, byte data) {*crc += data;}
unsigned short CRC_Value (unsigned short crc) {return crc;}
quakeparms_t host_parms;
sizebuf_t net_message;
qboolean aw_loading_music;
void (*aw_load_audio_tick)(void);
void (*S_ExtraUpdateHook)(void);
void (*aw_load_disk_tick)(void);
int aw_loadtrace_on, aw_disk_depth, aw_seek_same = 1;
unsigned long aw_seeks_asked, aw_seeks_kept;
double aw_wait_time[AW_WAITS];
long com_fopen_expect = -1;
extern int com_fopen_buffer;	/* aw_fopenbuf.c */
static int found_names, missed_names;
void AW_SpikeFile (const char *name, int found) {(void)name; if (found) found_names++; else missed_names++;}
void AW_SpikeFileRead (long bytes) {(void)bytes;}
unsigned long AW_LoadTraceBegin (int op, const void *file, const char *name, long bytes)
	{(void)op; (void)file; (void)name; (void)bytes; return 0;}
void AW_LoadTraceEnd (unsigned long seq, long result, const void *file) {(void)seq; (void)result; (void)file;}

/* ---- the checks */
static int failures;
static void expect (const char *what, long got, long want)
{
	if (got == want)
		return;
	printf ("FAIL %s: %ld, expected %ld\n", what, got, want);
	failures++;
}
static void start (void) {opens = misses = writes = closes = walked = examined = found_names = missed_names = 0; open_most = open_now;}
static unsigned char pattern (const char *name, long at) {return (unsigned char)(at * 7 + name[strlen (name) - 5] + (at >> 9));}
/* N bytes of NAME from where F stands (AT) */
static void bytes_are (const char *name, FILE *f, long at, long n)
{
	static unsigned char buf[1 << 17];
	long i;
	assert (n <= (long)sizeof (buf));
	expect (name, (long)fread (buf, 1, (size_t)n, f), n);
	for (i=0 ; i<n ; i++)
		if (buf[i] != pattern (name, at + i))
		{
			printf ("FAIL %s: byte %ld\n", name, at + i);
			failures++;
			return;
		}
}
static FILE *ask (const char *name, long size)
{
	FILE *f = NULL;
	expect (name, COM_FOpenFile ((char *)name, &f), size);
	expect ("com_filesize", com_filesize, size);
	if (!f)
		exit ((printf ("FAIL %s: no file\n", name), 1));
	return f;
}
/* model.c Mod_ReadModel: the brush loader's look at the header, the sprite loader's, then the model with its shape */
static void load_model (const char *name, long size, const char *shape, long shape_size)
{
	FILE *f, *s;
	f = ask (name, size); bytes_are (name, f, 0, 124); fclose (f);
	f = ask (name, size); bytes_are (name, f, 0, 4); fclose (f);
	f = ask (name, size); bytes_are (name, f, 0, 200);
	fseek (f, 84, SEEK_SET); bytes_are (name, f, 84, size - 84);
	if (shape) {s = ask (shape, shape_size); bytes_are (shape, s, 0, shape_size); fclose (s);}
	fclose (f);
}
static void frame_end (void) {AW_KeptDrop ();}

/* the disk of a build with split folders: NAMES holds "asked name TAB place on the disk" lines (tools/disk_folders.py) */
int COM_ParseFileFolders (char *text, int bytes);
int COM_FolderPath (const char *filename, char *out, int size);
static int parse (const char *text)
{
	static char copy[2048];
	snprintf (copy, sizeof (copy), "%s", text);
	return COM_ParseFileFolders (copy, (int)strlen (copy));
}
static int folders (char *names, int base)
{
	FILE *f = fopen (names, "rb"), *g = NULL;
	char line[512], inner[MAX_OSPATH], *tab, many[2048];
	int i, n = 0, handle;
	assert (f);
	while (fgets (line, sizeof (line), f))
	{
		line[strcspn (line, "\n")] = 0;
		tab = strchr (line, '\t');
		assert (tab);
		*tab++ = 0;
		i = COM_FolderPath (line, inner, sizeof (inner));
		if (strcmp (i ? inner : line, tab))
		{
			printf ("FAIL %s: %s, expected %s\n", line, i ? inner : "its plain path", tab);
			failures++;
		}
		n++;
	}
	fclose (f);
	printf ("%d names where the disk has them\n", n);
	start ();
	f = ask ("progs/m0007.mdl", 3000); bytes_are ("progs/m0007.mdl", f, 0, 3000); fclose (f); frame_end ();
	expect ("a split file: searches", opens, 1);
	start ();
	f = ask ("PROGS/M0007.MDL", 3000); fclose (f); frame_end ();
	expect ("a split file asked in capitals: the subfolder of the same letters", strstr (last_open, "/M0007.MDL") - strrchr (last_open, 'S'), 4);
	start ();
	f = ask ("progs/loose.mdl", 700); bytes_are ("progs/loose.mdl", f, 0, 700); fclose (f); frame_end ();
	expect ("a file at the plain path: found after its subfolder", opens, 2);
	start ();
	expect ("a file that is nowhere", COM_FOpenFile ("progs/none.mdl", &g), -1);
	expect ("a file that is nowhere: its subfolder and its folder", opens, 2);
	start ();
	f = ask ("progs/body/b.mdl", 900); fclose (f); frame_end ();
	expect ("a folder below a split one: one search", opens, 1);
	start ();
	expect ("through a handle", COM_OpenFile ("progs/m0007.mdl", &handle), 3000);
	COM_CloseFile (handle);
	expect ("through a handle: the subfolder", strstr (last_open, "progs/m0007.mdl") == NULL, 1);
	/* the folder of a modification, searched before id1: its loose file wins over the disk's split one */
	COM_AddGameDirectory (va ("%s/mod", host_parms.basedir));
	f = ask ("progs/m0007.mdl", 50); fclose (f); frame_end ();
	expect ("all closed at the end", open_now, base);
	/* a list that is not one is not used */
	expect ("a good list", parse ("AWFOLDERS1 72\nprogs/\ndoors-\n"), 2);
	expect ("doors- names the loose files only", COM_FolderPath ("doors-seyda.txt", inner, sizeof (inner)), 1);
	expect ("not the bare prefix", COM_FolderPath ("doors-", inner, sizeof (inner)), 0);
	expect ("no room", COM_FolderPath ("doors-seyda.txt", inner, 18), 0);
	expect ("just room", COM_FolderPath ("doors-seyda.txt", inner, 19), 1);
	expect ("another number of subfolders", parse ("AWFOLDERS1 16\nprogs/\n"), 0);
	expect ("nothing is split after a bad list", COM_FolderPath ("progs/m0007.mdl", inner, sizeof (inner)), 0);
	expect ("no rows", parse ("AWFOLDERS1 72\n"), 0);
	expect ("cut short", parse ("AWFOLDERS1 72\nprogs/"), 0);
	expect ("a row too long", parse ("AWFOLDERS1 72\n0123456789012345678901234567890123/\n"), 0);
	strcpy (many, "AWFOLDERS1 72\n");
	for (i=0 ; i<24 ; i++)
		sprintf (many + strlen (many), "f%d/\n", i);
	expect ("24 rows", parse (many), 24);
	strcat (many, "g/\n");
	expect ("25 rows", parse (many), 0);
	if (failures)
		return 1;
	printf ("file folders ok\n");
	return 0;
}

/* The address of a closed stream is given out again. Whatever file stands there next, and whoever closes it, the name asked
 * first gets its own bytes and length. HOW: the first file's close: 0 after an error, 1 twice, 2 by a unit without the wrappers */
static void address_again (const char *game, int base)
{
	static const char *closes_of[3] = {"closed after an error", "closed twice", "closed without the wrappers"};
	char path[256];
	FILE *f, *g;
	int how;
	snprintf (path, sizeof (path), "%s/id1/progs/guar.mdl", game);
	for (how=0 ; how<3 ; how++)
	{
		start ();
		same_place = 1;
		f = ask ("progs/rat.mdl", 30000);
		bytes_are ("progs/rat.mdl", f, 0, 300);
		if (!how)
		{
			fputc ('x', f);			/* a stream opened to read only: an error */
			expect ("the stream saw an error", ferror (f) != 0, 1);
			fclose (f);
		}
		else if (how == 1)
		{
			fclose (f);
			fclose (f);
		}
		else
		{
			AW_KeptForget (f);
			(fclose) (f);
		}
		expect (closes_of[how], open_now, base);
		g = (fopen) (path, "rb");		/* without the wrappers */
		same_place = 0;
		expect ("another file at the same address", g == f, 1);
		bytes_are ("progs/guar.mdl", g, 0, 300);
		fclose (g);
		expect ("the other file: really closed", open_now, base);
		f = ask ("progs/rat.mdl", 30000);
		bytes_are ("progs/rat.mdl", f, 0, 30000);
		expect ("the first name: its own file's end", getc (f), EOF);
		fclose (f);
		frame_end ();
		expect ("all closed", open_now, base);
		if (failures)
		{
			printf ("FAIL an address given out again, %s\n", closes_of[how]);
			return;
		}
	}
	printf ("an address given out again: each name its own file\n");
}

int main (int argc, char **argv)
{
	FILE *f, *g;
	byte *data;
	int base;
	char path[256];
	host_parms.basedir = argv[1];
	com_argc = 0;
	COM_InitFilesystem ();
	frame_end ();
	base = open_now;
	if (argc > 2)
		return folders (argv[2], base);

	start ();
	load_model ("progs/guar.mdl", 100000, "progs/shapes/guar.aws1", 5000);
	frame_end ();
	printf ("model and shape: %d searches, %d extension blocks walked for lengths, %d open at most\n", opens, walked, open_most - base);
	expect ("model and shape: searches", opens, 2);
	expect ("model and shape: counted lookups", found_names, 2);
	expect ("model and shape: extension blocks walked for the lengths", walked, 0);
	expect ("model and shape: open at once", open_most - base, 2);
	expect ("model and shape: open after the frame", open_now, base);

	start ();
	load_model ("progs/rat.mdl", 30000, NULL, 0);
	load_model ("progs/guar.mdl", 100000, NULL, 0);
	expect ("two models, one after the other: searches", opens, 2);
	expect ("two models: the first is closed before the second opens", open_most - base, 1);
	frame_end ();
	expect ("two models: open after the frame", open_now, base);

	/* a sound: read whole, once */
	start ();
	data = COM_LoadTempFile ("sound/pool/step.wav");
	expect ("a sound: read", data != NULL && data[1000] == pattern ("sound/pool/step.wav", 1000), 1);
	expect ("a sound: searches", opens, 1);
	expect ("a sound: extension blocks walked", walked, 0);
	frame_end ();

	/* a name that is nowhere: one miss per search path and ask, and nothing of the last file left open */
	start ();
	f = ask ("progs/rat.mdl", 30000); fclose (f);
	g = NULL;
	expect ("a missing file", COM_FOpenFile ("progs/none.mdl", &g), -1);
	expect ("a missing file: no stream", g == NULL, 1);
	expect ("a missing file: one search each", opens, 2);
	expect ("a missing file: nothing kept open", open_now, base);
	expect ("a missing file: counted", missed_names, 1);
	expect ("asked again it is searched again", COM_FOpenFile ("progs/none.mdl", &g), -1);
	expect ("asked again: searches", opens, 3);

	/* the large table: its length costs no walk; when the file system does not say, the seek to the end answers */
	start ();
	f = ask ("areas.awa", 2000000); fclose (f); frame_end ();
	expect ("a large file: extension blocks walked", walked, 0);
	examine_fails = 1;
	f = ask ("areas.awa", 2000000); fclose (f); frame_end ();
	expect ("no answer from Examine: the seek walks", walked, (2000000L + 511) / 512 / 72);
	examine_fails = 0;
	expect ("every lock is given back", locks, 0);

	/* written after it was read: closed before the write, and the next reader sees the new bytes and length */
	f = ask ("options.txt", 100); fclose (f);
	start ();
	snprintf (path, sizeof (path), "%s/id1/options.txt", argv[1]);
	f = fopen (path, "wb");
	assert (f);
	expect ("a write: nothing of ours open beside it", open_now, base + 1);
	fwrite ("new", 1, 3, f); fclose (f);
	f = ask ("options.txt", 3);
	expect ("a write: the new bytes", getc (f), 'n');
	expect ("a write: searched again", opens, 2);
	fclose (f); frame_end ();

	/* another buffer asked (a file read in whole pieces, a small random reader): opened anew, never with the old buffer */
	start ();
	f = ask ("progs/rat.mdl", 30000); fclose (f);
	com_fopen_buffer = -1;
	f = ask ("progs/rat.mdl", 30000); bytes_are ("progs/rat.mdl", f, 0, 300); fclose (f);
	com_fopen_buffer = 0;
	expect ("another buffer: opened anew", opens, 2);
	expect ("another buffer: one at a time", open_most - base, 1);
	frame_end ();

	/* still open at its reader's: a second reader gets a stream of its own */
	start ();
	f = ask ("progs/rat.mdl", 30000); bytes_are ("progs/rat.mdl", f, 0, 50);
	g = ask ("progs/rat.mdl", 30000); bytes_are ("progs/rat.mdl", g, 0, 70);
	expect ("two readers: two streams", f != g, 1);
	bytes_are ("progs/rat.mdl", f, 50, 50);
	fclose (g); fclose (f); frame_end ();
	expect ("two readers: all closed", open_now, base);

	/* an alias (file-aliases.txt): its second asking needs neither the miss nor the stored name */
	start ();
	f = ask ("progs/twin.mdl", 30000); fclose (f);
	opens = 0;
	f = ask ("progs/twin.mdl", 30000); bytes_are ("progs/rat.mdl", f, 0, 30000); fclose (f);
	expect ("an alias asked again: searches", opens, 0);
	frame_end ();
	expect ("all closed at the end", open_now, base);
	address_again (argv[1], base);
	if (failures)
		return 1;
	printf ("file once ok\n");
	return 0;
}
