/* SPDX-License-Identifier: GPL-2.0-or-later
 * FILE-LOOKUPS-FEWER-SHORTER-79: the streams of the Amiga build's C library (newlib 3.0) for the host tests of aw_spike.h's seek
 * wrapper: the same fields and the same steps as its setvbuf, fseeko, ftello, fread, fgetc, refill and flush (read off the
 * library's own code), over one file of bytes in memory.
 * - Its fstat answers 0 and fills nothing in, so fseek's own path hangs on what lay on the stack: MINI_LUCK 0 never takes it,
 *   1 always, 2 by chance. The length fstat would tell is as unknown: -12345 here.
 * - MINI_STRICT: a seek past the end of the file is refused, as AmigaDOS does; 0: it is taken.
 * - Counted: the seeks and the reads that reach AmigaDOS (a seek that asks for the place is two), and the disk commands a
 *   read takes (MINI_COMMANDS: whole sectors to an even address in one, every other sector alone; the emulator's disk log
 *   shows 1, 2 and 32 to 33 for 16 KiB from a sector's start, an even and an odd place). MINI_BUFFERS: as many sectors read
 *   alone stay in the file system's buffers, the one not used for longest thrown out first (0: none stays).
 * After this header FILE, fopen, fread, fseek, fclose, ftell, fgetc, feof, ferror and clearerr are the library's stand-ins. */
#include <stdio.h>
#include <string.h>

typedef struct {
	unsigned char *_p;
	int _r;
	short _flags;
	struct {unsigned char *_base; int _size;} _bf;
	struct {unsigned char *_base;} _ub;
	unsigned char *_up;
	int _ur;
	long _offset;
	int _blksize;
	long pos;			/* where AmigaDOS stands */
	unsigned char own[1024];	/* the buffer the library makes when nobody gave it one */
} mini_t;
#undef __SNBF
#undef __SRD
#undef __SWR
#undef __SRW
#undef __SEOF
#undef __SERR
#undef __SOPT
#undef __SNPT
#undef __SOFF
#define __SNBF	0x0002
#define __SRD	0x0004
#define __SWR	0x0008
#define __SRW	0x0010
#define __SEOF	0x0020
#define __SERR	0x0040
#define __SOPT	0x0400
#define __SNPT	0x0800
#define __SOFF	0x1000

static unsigned char *mini_disk;		/* the file */
static long mini_bytes, mini_broken = -1;	/* its length; a sector that can not be read (-1 none) */
static int mini_luck, mini_strict;
static long mini_seeks, mini_reads, mini_commands;
static unsigned long mini_stack = 77;
#define MINI_MOST 500
static int mini_buffers;
static long mini_sector[MINI_MOST];
static unsigned long mini_used[MINI_MOST], mini_clock;

static void mini_alone (long sector)
{
	int i, oldest = 0;
	for (i=0 ; i<mini_buffers ; i++)
	{
		if (mini_used[i] && mini_sector[i] == sector)
		{
			mini_used[i] = ++mini_clock;
			return;
		}
		if (mini_used[i] < mini_used[oldest])
			oldest = i;
	}
	mini_commands++;
	if (mini_buffers)
	{
		mini_sector[oldest] = sector;
		mini_used[oldest] = ++mini_clock;
	}
}

static long mini_dos_seek (mini_t *f, long to)
{
	mini_seeks++;
	if (to < 0 || (mini_strict && to > mini_bytes))
		return -1;
	f->pos = to;
	return to;
}
static long mini_lseek (mini_t *f, long at, int whence)	/* _lseek: asks for the place afterwards, but not after SEEK_SET */
{
	long to = mini_dos_seek (f, whence == SEEK_SET ? at : whence == SEEK_END ? mini_bytes + at : f->pos + at);
	if (to < 0)
	{
		f->_flags &= ~__SOFF;
		return -1;
	}
	if (whence != SEEK_SET)
		mini_seeks++;
	f->_flags |= __SOFF;
	f->_offset = to;
	return to;
}
static int mini_sread (mini_t *f, unsigned char *to, int n)
{
	long at = f->pos, left, i, half;
	mini_reads++;
	if (n > mini_bytes - at)
		n = mini_bytes > at ? (int)(mini_bytes - at) : 0;
	if (mini_broken >= 0 && n > 0 && at / 512 <= mini_broken && (at + n - 1) / 512 >= mini_broken)
	{
		f->_flags &= ~__SOFF;
		return -1;
	}
	for (i=at, left=n ; left>0 ; i+=half, left-=half)
	{
		half = 512 - i % 512;
		if (half > left)
			half = left;
		if (half == 512 && !(((to - f->_bf._base) + (i - at)) & 1))	/* whole sectors from here, in one command */
		{
			half = left / 512 * 512;
			mini_commands++;
		}
		else
			mini_alone (i / 512);
	}
	memcpy (to, mini_disk + at, (size_t)n);
	f->pos += n;
	f->_offset += n;
	return n;
}
static int mini_refill (mini_t *f)
{
	f->_r = 0;
	if (f->_flags & __SEOF)
		return -1;
	if (f->_ub._base)
	{
		f->_ub._base = NULL;
		if ((f->_r = f->_ur) != 0)
		{
			f->_p = f->_up;
			return 0;
		}
	}
	if (!f->_bf._base)
	{
		f->_bf._base = f->own;
		f->_bf._size = sizeof (f->own);
	}
	f->_p = f->_bf._base;
	f->_r = mini_sread (f, f->_p, f->_bf._size);
	if (f->_r > 0)
		return 0;
	f->_flags |= f->_r ? __SERR : __SEOF;
	f->_r = 0;
	return -1;
}
static size_t mini_fread (void *out, size_t size, size_t count, mini_t *f)
{
	size_t want = size * count, left = want;
	unsigned char *to = out;
	if (!want)
		return 0;
	while (left > (size_t)f->_r)
	{
		memcpy (to, f->_p, (size_t)f->_r);
		to += f->_r; left -= (size_t)f->_r; f->_p += f->_r;
		if (mini_refill (f))
			return (want - left) / size;
	}
	memcpy (to, f->_p, left);
	f->_p += left; f->_r -= (int)left;
	return count;
}
static int mini_fgetc (mini_t *f)
{
	if (f->_r <= 0 && mini_refill (f))
		return -1;
	f->_r--;
	return *f->_p++;
}
static long mini_ftell (mini_t *f)
{
	long at = f->_flags & __SOFF ? f->_offset : mini_lseek (f, 0, SEEK_CUR);
	if (at < 0)
		return -1;
	return at - f->_r - (f->_ub._base ? f->_ur : 0);
}
static int mini_flush (mini_t *f)		/* __sflush_r of a stream that reads: back to where the reader stands */
{
	long at;
	f->_flags |= __SNPT;
	if (f->_r <= 0 && !(f->_ub._base && f->_ur > 0))
		return 0;
	at = f->_flags & __SOFF ? f->_offset : mini_lseek (f, 0, SEEK_CUR);
	if (at < 0)
		return -1;
	if (mini_lseek (f, at - f->_r - (f->_ub._base ? f->_ur : 0), SEEK_SET) < 0)
		return -1;
	f->_flags &= ~__SNPT;
	f->_r = 0; f->_p = f->_bf._base; f->_ub._base = NULL;
	return 0;
}
static int mini_regular (void)			/* does what lies on the stack look like a file's status? */
{
	mini_stack = mini_stack * 1103515245UL + 12345UL;
	return mini_luck == 1 || (mini_luck == 2 && (mini_stack >> 16) % 3 == 0);
}
static int mini_fseek (mini_t *f, long at, int whence)
{
	long stood = 0, start, first;
	int known = 0;
	if (whence == SEEK_CUR)
	{
		mini_flush (f);
		stood = f->_flags & __SOFF ? f->_offset : mini_lseek (f, 0, SEEK_CUR);
		if (stood < 0)
			return -1;
		stood -= f->_r;
		at += stood; whence = SEEK_SET; known = 1;
	}
	if (!f->_bf._base)
	{
		f->_bf._base = f->own;
		f->_bf._size = sizeof (f->own);
	}
	if (f->_flags & (__SWR | __SRW | __SNPT))
		goto plain;
	if (!(f->_flags & __SOPT))
	{
		if (!mini_regular ())
		{
			f->_flags |= __SNPT;
			goto plain;
		}
		f->_blksize = 1024;
		f->_flags |= __SOPT;
	}
	if (whence == SEEK_END)
		start = at - 12345;		/* the length its fstat never told */
	else
		start = at;
	if (!known)
	{
		stood = f->_flags & __SOFF ? f->_offset : mini_lseek (f, 0, SEEK_CUR);
		if (stood < 0)
			goto plain;
	}
	stood -= f->_r + (f->_p - f->_bf._base);	/* the file's place of the buffer's first byte */
	if (!f->_ub._base && start >= stood && start < stood + (f->_p - f->_bf._base) + f->_r)
	{
		int all = (int)(f->_p - f->_bf._base) + f->_r;
		f->_p = f->_bf._base + (start - stood);
		f->_r = all - (int)(start - stood);
		f->_flags &= ~__SEOF;
		return 0;
	}
	first = start & ~(long)(f->_blksize - 1);
	if (mini_lseek (f, first, SEEK_SET) < 0)
		goto plain;
	f->_r = 0; f->_p = f->_bf._base; f->_ub._base = NULL;
	f->_flags &= ~__SEOF;
	if (start - first)
	{
		if (mini_refill (f) || f->_r < start - first)
			goto plain;
		f->_p += start - first;
		f->_r -= (int)(start - first);
	}
	return 0;
plain:
	if (mini_flush (f) || mini_lseek (f, at, whence) < 0)
		return -1;
	f->_ub._base = NULL;
	f->_p = f->_bf._base; f->_r = 0;
	f->_flags &= ~(__SEOF | __SNPT);
	return 0;
}
static void mini_clearerr (mini_t *f) {f->_flags &= ~(__SEOF | __SERR);}
/* fopen and setvbuf: BUFFER bytes of SIZE (1: no buffer; a size other than the library's own keeps the first seek plain) */
static void mini_open (mini_t *f, unsigned char *buffer, int size)
{
	memset (f, 0, sizeof (*f));
	f->_flags = (short)(size == 1 ? __SRD | __SNBF : size == 1024 ? __SRD : __SRD | __SNPT);
	f->_p = f->_bf._base = buffer;
	f->_bf._size = size;
}
static mini_t *mini_fopen (const char *path, const char *mode) {(void)path; (void)mode; return NULL;}
static int mini_fclose (mini_t *f) {(void)f; return 0;}
#define FILE mini_t
#undef feof
#undef ferror
#undef clearerr
#undef fgetc
#define feof(f) (((f)->_flags & __SEOF) != 0)
#define ferror(f) (((f)->_flags & __SERR) != 0)
#define clearerr mini_clearerr
#define ftell mini_ftell
#define fgetc mini_fgetc
#define fopen mini_fopen
#define fread mini_fread
#define fseek mini_fseek
#define fclose mini_fclose

/* what the wrapper's header needs beside them, and the wrapper itself */
#define AMIGA 1
#define AW_DISKWAIT_WRAPPED
#define AW_SEEK_SAME_BODY
#include "aw_spike.h"
double aw_wait_time[AW_WAITS];
int aw_disk_depth;
double Sys_FloatTime (void) {return 0.0;}
int aw_loadtrace_on;
void (*aw_load_disk_tick)(void);
unsigned long AW_LoadTraceBegin (int op, const void *file, const char *name, long bytes)
	{(void)op; (void)file; (void)name; (void)bytes; return 0;}
void AW_LoadTraceEnd (unsigned long seq, long result, const void *file) {(void)seq; (void)result; (void)file;}
int aw_seek_same = 1;
unsigned long aw_seeks_asked, aw_seeks_kept;
