/* SPDX-License-Identifier: GPL-2.0-or-later
 * FILE-LOOKUPS-FEWER-SHORTER-79: aw_spike.h AW_SeekStraight: a seek of a read-only stream goes to the start of the place's sector,
 * so its buffer is filled by one disk command, and what the caller sees stays the library's: the returned value, ftell, feof,
 * ferror, the bytes and the length of every read, at every place from 0 to past the end of a file of odd length, for every
 * size of buffer the engine gives a stream and with the library's own path taken, not taken and by chance
 * (aga_newlib_stream.h). The other stream, the one it is compared with, is the library alone. */
#include "aga_newlib_stream.h"

#define ODD 1047L
#define BIG 300001L
static unsigned char bytes[BIG];
static int failures;
static void expect (const char *what, long where, int size, long got, long want)
{
	if (got == want)
		return;
	if (failures++ < 12)
		printf ("FAIL %s at %ld with a buffer of %d: %ld, expected %ld\n", what, where, size, got, want);
}

/* the state both streams have to share */
static void alike (const char *what, long where, int size, mini_t *ours, mini_t *library)
{
	char line[96];
	expect (what, where, size, feof (ours), feof (library));
	snprintf (line, sizeof line, "%s: an error", what);
	expect (line, where, size, ferror (ours), ferror (library));
	snprintf (line, sizeof line, "%s: where it stands", what);
	expect (line, where, size, ftell (ours), ftell (library));
}
static void read_both (const char *what, long where, int size, mini_t *ours, mini_t *library, int n)
{
	static unsigned char a[4096], b[4096];
	int i;
	memset (a, 0xee, sizeof a); memset (b, 0xee, sizeof b);
	i = (int)fread (a, 1, (size_t)n, ours);
	expect (what, where, size, i, (long)mini_fread (b, 1, (size_t)n, library));
	expect (what, where, size, memcmp (a, b, sizeof a), 0);
	alike (what, where, size, ours, library);
}
/* a seek of both, the library's with its own path off */
static void seek_both (const char *what, int size, mini_t *ours, mini_t *library, long at, int whence)
{
	int luck = mini_luck, got = fseek (ours, at, whence), want;
	mini_luck = 0;
	want = mini_fseek (library, at, whence);
	mini_luck = luck;
	expect (what, at, size, got, want);
	alike (what, at, size, ours, library);
}

static void every_place (int size)
{
	static unsigned char buffer[2][16384];
	static const int lengths[] = {1, 63, 7, 600, 98, 0};
	mini_t ours, library;
	long at;
	int k = 0;
	mini_bytes = ODD;
	mini_open (&ours, buffer[0], size); mini_open (&library, buffer[1], size);
	for (at=0 ; at<=1100 ; at++, k++)		/* one after another on the same stream */
	{
		seek_both ("a seek", size, &ours, &library, at, SEEK_SET);
		read_both ("the read after it", at, size, &ours, &library, lengths[k % 6]);
		if (k % 5 == 0)
			read_both ("one more", at, size, &ours, &library, 40);
	}
	for (at=1100 ; at>=0 ; at--)			/* the first seek of a new stream, before or after a first read */
	{
		mini_open (&ours, buffer[0], size); mini_open (&library, buffer[1], size);
		if (at & 1)
			read_both ("the first read", at, size, &ours, &library, 16);
		seek_both ("the first seek", size, &ours, &library, at, SEEK_SET);
		read_both ("the read after it", at, size, &ours, &library, lengths[at % 6]);
		seek_both ("back by some", size, &ours, &library, -(at % 9), SEEK_CUR);
		read_both ("the read after going back", at, size, &ours, &library, 5);
		seek_both ("from the end", size, &ours, &library, -(at % 1000), SEEK_END);
		read_both ("the read before the end", at, size, &ours, &library, 30);
		seek_both ("a place before the file", size, &ours, &library, -1 - at, SEEK_SET);
		read_both ("the read after it", at, size, &ours, &library, 3);
	}
}

/* left to the library: a stream that writes too, a pushed-back byte, no buffer, the switch off; a sector that can not be read */
static void left_alone (void)
{
	static unsigned char buffer[2][16384], pushed[1];
	mini_t ours, library;
	long before;
	int kind;
	mini_bytes = BIG;
	for (kind=0 ; kind<4 ; kind++)
	{
		static const char *const name[] = {"a stream that writes too", "a pushed-back byte", "no buffer", "the switch off"};
		mini_open (&ours, buffer[0], kind == 2 ? 1 : 16384); mini_open (&library, buffer[1], kind == 2 ? 1 : 16384);
		mini_luck = 0;
		read_both (name[kind], 0, kind, &ours, &library, 20);
		if (kind == 0)
			{ours._flags |= __SRW; library._flags |= __SRW;}
		if (kind == 1)
			{ours._ub._base = library._ub._base = pushed; ours._ur = library._ur = 1;}
		aw_seek_same = kind != 3;
		mini_seeks = 0;
		(void)fseek (&ours, 5001, SEEK_SET);
		before = mini_seeks; mini_seeks = 0;
		(void)mini_fseek (&library, 5001, SEEK_SET);
		aw_seek_same = 1;
		expect (name[kind], 5001, kind, before, mini_seeks);
		expect (name[kind], 5001, kind, ours._offset, 5001);
		read_both (name[kind], 5001, kind, &ours, &library, 20);
	}
	for (kind=0 ; kind<2 ; kind++)			/* the sector of the place, and the one before it */
	{
		mini_open (&ours, buffer[0], 512); mini_open (&library, buffer[1], 512);
		mini_broken = 20 - kind;
		seek_both ("a sector that can not be read", kind, &ours, &library, 20 * 512 + 100, SEEK_SET);
		read_both ("its bytes", kind, 512, &ours, &library, 50);
		mini_broken = -1;
		clearerr (&ours); clearerr (&library);
		seek_both ("after the error", kind, &ours, &library, 7000, SEEK_SET);
		read_both ("the bytes after the error", kind, 512, &ours, &library, 50);
	}
}

/* what the disk does for it, against the library's plain seek: (seeks, reads, commands) */
static void cost (const char *what, int size, long at, int n)
{
	static unsigned char buffer[16384], got[4096];
	mini_t s;
	long plain[3];
	int k;
	for (k=0 ; k<2 ; k++)
	{
		mini_open (&s, buffer, size);
		aw_seek_same = k;
		(void)fread (got, 1, 16, &s);		/* its header, then on to AT */
		mini_seeks = mini_reads = mini_commands = 0;
		(void)fseek (&s, at, SEEK_SET);
		(void)fread (got, 1, (size_t)n, &s);
		if (!k)
			{plain[0] = mini_seeks; plain[1] = mini_reads; plain[2] = mini_commands;}
	}
	printf ("%s: %ld seeks, %ld reads, %ld disk commands; before %ld, %ld, %ld\n", what, mini_seeks, mini_reads, mini_commands,
		plain[0], plain[1], plain[2]);
	expect (what, at, size, mini_seeks <= plain[0] && mini_reads <= plain[1] && mini_commands <= plain[2], 1);
}

/* a walk over a long file: seeks kept, and never more calls than the library alone */
static void walk (int size, int luck)
{
	static unsigned char buffer[2][16384], got[2048];
	mini_t ours, library;
	unsigned long seed = 5;
	long i, sum[2][3], at = 0;
	int k, n;
	memset (sum, 0, sizeof sum);
	mini_open (&ours, buffer[0], size); mini_open (&library, buffer[1], size);
	aw_seeks_kept = aw_seeks_asked = 0;
	mini_luck = luck;
	for (i=0 ; i<20000 ; i++)
	{
		seed = seed * 1103515245UL + 12345UL;
		at = (i & 3) ? (at + (long)((seed >> 9) % 3000)) % (BIG - 2048) : (long)((seed >> 8) % (BIG - 2048));
		n = (int)((seed >> 12) % 98) + 1;
		for (k=0 ; k<2 ; k++)
		{
			mini_seeks = mini_reads = mini_commands = 0;
			expect ("walk", at, size, k ? fseek (&ours, at, SEEK_SET) : mini_fseek (&library, at, SEEK_SET), 0);
			expect ("walk", at, size, (long)mini_fread (got, 1, (size_t)n, k ? &ours : &library), n);
			expect ("walk: the bytes", at, size, memcmp (got, mini_disk + at, (size_t)n), 0);
			sum[k][0] += mini_seeks; sum[k][1] += mini_reads; sum[k][2] += mini_commands;
		}
		if (failures)
			return;
	}
	printf ("walk, buffer %d, the library's own path %s: %ld seeks, %ld reads, %ld disk commands, %lu kept; before %ld, %ld, %ld\n",
		size, luck == 1 ? "taken" : luck ? "by chance" : "not taken", sum[1][0], sum[1][1], sum[1][2], aw_seeks_kept,
		sum[0][0], sum[0][1], sum[0][2]);
	/* never more than the library at its best, but for the first seek and a fiftieth */
	expect ("walk: seeks", 0, size, sum[1][0] <= sum[0][0] + 2, 1);
	expect ("walk: reads", 0, size, sum[1][1] <= sum[0][1] + sum[0][1] / 50, 1);
	expect ("walk: disk commands", 0, size, size < 1024 || sum[1][2] <= sum[0][2] + sum[0][2] / 50, 1);
}

/* the script table as a room of people asks it: each one's row, its items and their rows, and a search for a name, in turns;
 * three tables and the names lie far from each other. Through a stream of SIZE bytes, over 160 buffers of the file system */
static void rows (int size)
{
	static unsigned char buffer[16384], got[128];
	mini_t s;
	long seek, calls;
	int round, who, k;
	mini_bytes = BIG; mini_strict = 1; mini_luck = 1; mini_buffers = 160;
	memset (mini_used, 0, sizeof mini_used);
	mini_open (&s, buffer, size);
	(void)ftell (&s);
	mini_seeks = mini_reads = mini_commands = 0;
	for (round=0 ; round<200 ; round++)
		for (who=0 ; who<9 ; who++)
			for (k=0 ; k<6 ; k++)
			{
				int n = k == 0 ? 98 : k == 1 ? 6 : k == 2 ? 32 : k == 3 ? 2 : k == 4 ? 4 : 63;
				seek = k == 0 ? 120000L + 98 * 37 * who : k == 1 ? 200000L + 6 * (211 * who + round % 7) :
					k == 2 ? 250000L + 32 * (who * 5 + round % 3) : k == 3 ? 120000L + 98 * (800 >> (round % 8)) :
					k == 4 ? 4096L + 4 * (3000 >> (round % 8)) : 40000L + 21 * (3000 >> (round % 8));
				expect ("rows: the seek", seek, size, fseek (&s, seek, SEEK_SET), 0);
				expect ("rows: the length", seek, size, (long)fread (got, 1, (size_t)n, &s), n);
				expect ("rows: the bytes", seek, size, memcmp (got, mini_disk + seek, (size_t)n), 0);
			}
	calls = mini_seeks + mini_reads;
	printf ("rows through %d bytes: %ld calls, %ld disk commands\n", size, calls, mini_commands);
	mini_buffers = 0; mini_luck = 0; mini_strict = 0;
}

int main (void)
{
	static const int sizes[] = {16384, 1024, 512, 256, 128, 1};
	long i;
	int k;
	for (i=0 ; i<BIG ; i++)
		bytes[i] = (unsigned char)(i * 7 + (i >> 8) + (i >> 13) + 3);
	mini_disk = bytes;
	for (mini_strict=0 ; mini_strict<2 ; mini_strict++)
		for (mini_luck=0 ; mini_luck<3 ; mini_luck++)
			for (k=0 ; k<6 ; k++)
				every_place (sizes[k]);
	mini_luck = 0;
	left_alone ();
	mini_bytes = BIG;
	cost ("16 KiB from an odd place", 16384, 5001, 600);
	cost ("16 KiB from an even place", 16384, 5002, 600);
	cost ("a row through 128 bytes", 128, 5001, 63);
	for (i=0 ; i<3 ; i++)
		for (k=0 ; k<5 ; k++)
			walk (sizes[k], (int)i);
	rows (1024);
	rows (256);
	rows (128);
	if (failures)
	{
		printf ("%d failures\n", failures);
		return 1;
	}
	printf ("seek sector ok\n");
	return 0;
}
