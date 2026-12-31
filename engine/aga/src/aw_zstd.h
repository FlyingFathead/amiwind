/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_zstd.h: one Zstandard frame unpacked into a buffer of its known size (STORAGE-AUDIT-SINGLE-PARTITION-77).
 *
 * Written from the format's public description (RFC 8878), for the packed game files' blocks: each block is a frame of its
 * own, unpacked whole into the reader's buffer. What it reads: every block kind (stored, one byte repeated, compressed),
 * every literals kind (stored, repeated, Huffman in one or four streams, the last table again) and every kind of the three
 * sequence tables (the format's own, one symbol, described, the last again), repeat offsets, more than one block a frame.
 * What it refuses: a dictionary, a skippable frame, a frame that is not exactly SRC_N bytes or does not make exactly DST_N.
 *
 * Memory: the caller's WORK (AW_ZSTD_WORK bytes, any alignment of 4), nothing else: no allocation, no static, under 512
 * bytes of stack. A compressed block's Huffman literals are unpacked into the end of DST itself: what is still to be
 * written always takes at least the room of the literals left, so the output never runs over them (checked at each step).
 *
 * Damaged input: every read lies in SRC, every write in DST, the time is bounded by the sizes; the answer is an error or,
 * where the damage still makes a frame, wrong bytes: the reader's own checksum of the block decides. A frame's checksum,
 * when it has one, is stepped over and not checked. */
#ifndef AW_ZSTD_H
#define AW_ZSTD_H
#define AW_ZSTD_WORK 9728   /* bytes; aw_zstd.c refuses to compile when its tables need more */
enum {AW_ZSTD_OK=0,AW_ZSTD_SHORT=-1,AW_ZSTD_FRAME=-2,AW_ZSTD_DICT=-3,AW_ZSTD_SIZE=-4,AW_ZSTD_BLOCK=-5,AW_ZSTD_LITERALS=-6,
      AW_ZSTD_TABLE=-7,AW_ZSTD_SEQUENCE=-8};
/* AW_ZSTD_OK when SRC's SRC_N bytes are one frame that made exactly DST_N bytes in DST; else why not. DST's bytes mean
 * nothing after an error. SRC and DST do not overlap */
int AW_ZstdFrame(void *work,const unsigned char *src,long src_n,unsigned char *dst,long dst_n);
const char *AW_ZstdWhy(int error);
#endif
