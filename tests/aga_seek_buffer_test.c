/* SPDX-License-Identifier: GPL-2.0-or-later
 * FILE-LOOKUPS-FEWER-SHORTER-79: aw_spike.h AW_SeekKept keeps a seek to a place the stream's buffer holds. Over the stand-in of
 * the Amiga build's C library (aga_newlib_stream.h): every byte read after a kept seek is checked against the file's, and the
 * disk reads are counted. */
#include "aga_newlib_stream.h"

#define BYTES	60000L
static unsigned char disk[BYTES];

static int failures;
static void expect (const char *what, long got, long want)
{
	if (got == want)
		return;
	printf ("FAIL %s: %ld, expected %ld\n", what, got, want);
	failures++;
}
static void read_at (mini_t *f, long at, long n, const char *what)
{
	static unsigned char buf[BYTES];
	expect (what, fseek (f, at, SEEK_SET), 0);
	expect (what, (long)fread (buf, 1, (size_t)n, f), n);
	if (memcmp (buf, disk + at, (size_t)n))
	{
		printf ("FAIL %s: other bytes\n", what);
		failures++;
	}
}

int main (void)
{
	static unsigned char buffer[16384], none[1];
	mini_t s;
	unsigned long seed = 11;
	long i;
	for (i=0 ; i<BYTES ; i++)
		disk[i] = (unsigned char)(i * 7 + (i >> 8) + 3);
	mini_disk = disk; mini_bytes = BYTES;
	mini_open (&s, buffer, sizeof (buffer));

	/* a model's three looks: the header, four bytes, then the header again and the file on from its 84th byte */
	(void)ftell (&s);
	mini_seeks = 0;
	read_at (&s, 0, 124, "the brush loader's look");
	read_at (&s, 0, 4, "the sprite loader's look");
	read_at (&s, 0, 200, "the model's header");
	read_at (&s, 84, 30000, "back to the 84th byte and on");
	printf ("three looks: %ld disk reads, %ld disk seeks\n", mini_reads, mini_seeks);
	expect ("three looks: disk seeks", mini_seeks, 0);
	expect ("three looks: disk reads", mini_reads, 2);

	/* places on the buffer's edges: its first byte is held, the byte after its last is not (ftell answers that one) */
	mini_fseek (&s, 1000, SEEK_SET);
	read_at (&s, 1000, 10, "a buffer from 1000 on");
	mini_seeks = mini_reads = 0;
	read_at (&s, 1000, 5, "its first byte");
	read_at (&s, 1000 + 16383, 1, "its last byte");
	expect ("inside: disk seeks", mini_seeks, 0);
	expect ("inside: disk reads", mini_reads, 0);
	read_at (&s, 999, 5, "the byte before it");
	expect ("before it: disk seeks", mini_seeks, 1);
	expect ("before it: disk reads", mini_reads, 1);

	/* anything else is passed on: the switch off, a read and write stream, a pushed-back byte, no buffer */
	aw_seeks_asked = 0; aw_seek_same = 0;
	read_at (&s, 1000, 5, "the switch off"); aw_seek_same = 1;
	s._flags |= __SRW; read_at (&s, 1000, 5, "a stream that writes too"); s._flags &= ~__SRW;
	s._ub._base = none; read_at (&s, 1000, 5, "a pushed-back byte"); s._ub._base = NULL;
	s._flags |= __SNBF; read_at (&s, 1000, 5, "no buffer"); s._flags &= ~__SNBF;
	expect ("passed on", (long)aw_seeks_asked, 4);

	/* random places and lengths: every byte the file's own, and each seek kept or passed on */
	aw_seeks_asked = aw_seeks_kept = 0;
	for (i=0 ; i<20000 ; i++)
	{
		long at, n;
		seed = seed * 1103515245UL + 12345UL; at = (long)((seed >> 8) % (BYTES - 1));
		if (i & 1) {at = s._offset - (long)((seed >> 5) % 20000); if (at < 0) at = 0; if (at >= BYTES) at = BYTES - 1;}
		n = (long)((seed >> 12) % 700) + 1;
		if (n > BYTES - at) n = BYTES - at;
		read_at (&s, at, n, "a random place");
		if (failures) break;
	}
	printf ("random places: %lu kept, %lu passed on\n", aw_seeks_kept, aw_seeks_asked);
	expect ("random places: all counted", (long)(aw_seeks_kept + aw_seeks_asked), 20000);
	expect ("random places: some kept", aw_seeks_kept > 2000, 1);
	if (failures)
		return 1;
	printf ("seek buffer ok\n");
	return 0;
}
