/* SPDX-License-Identifier: GPL-2.0-or-later
 * The recorder's benchmark segments (GAME-RECORDER-61, slice 2: the segment marks; docs/GAME_RECORDER.md "Recordings
 * as benchmarks"), the rules alone, host-tested by tests/aga_segment_test.c (tests/test_recorder_segments.py).
 *
 * While a recording runs, the mark key (F3 by default, aw_recorder_mark_key) marks a segment: the first press begins it
 * at the frame being recorded, the second ends
 * it there (the segment holds the frames from its begin up to, not including, its end); the stop ends an open one. At
 * most AW_SEG_MAX segments a recording, one after another, never overlapping. The recording file keeps them after its
 * checkpoints as one block: "AWS1", u32 count, then each segment's u32 first frame and u32 end frame (little-endian);
 * a recording without segments has no block, byte for byte the file it was before.
 *
 * A playback measures each segment on the machine that replays it: for every played frame inside it, the frame's real
 * length (the host's clock from one frame to the next) and its recorded length (the recording machine's), and whether
 * the playback had already left the recording (a checkpoint that differed) when the segment began: such a segment's
 * numbers are not comparable. One line a segment at the playback's end (AW_SegLine), numbers written by hand (no
 * float printing: ENGINE-FPU-UNIMPL-31). */
#ifndef AW_SEGMENT_RULES_H
#define AW_SEGMENT_RULES_H

#include <stdint.h>

#define AW_SEG_MAX 16
#define AW_SEG_TAG "AWS1"
#define AW_SEG_BLOCK_BYTES(n) (8+8*(n))   /* the file's block for N segments */
#define AW_SEG_LINE 240

typedef struct {
    int count,open;                       /* open: the last segment has begun and not ended */
    uint32_t from[AW_SEG_MAX],to[AW_SEG_MAX];
    /* a playback's measures */
    uint32_t played[AW_SEG_MAX];
    float real[AW_SEG_MAX],worst[AW_SEG_MAX],recorded[AW_SEG_MAX];
    unsigned char diverged[AW_SEG_MAX];
} aw_seg_t;

void AW_SegClear(aw_seg_t *s);
/* the mark at the frame being recorded: 1 a segment begins, 2 the open one ends; 0 refused: AW_SEG_MAX segments already,
 * or an end at its own first frame (a segment of no frame) */
int AW_SegMark(aw_seg_t *s,uint32_t frame);
/* the stop after FRAMES frames: an open segment ends there; one of no frame is dropped */
void AW_SegClose(aw_seg_t *s,uint32_t frames);
/* the file's block into OUT: its bytes, 0 when there is no segment (no block), -1 when SIZE is too small */
int AW_SegBlockPut(unsigned char *out,int size,const aw_seg_t *s);
/* the N bytes after a recording's checkpoints: 1 read (N 0: no segments), 0 not a block of FRAMES frames' segments */
int AW_SegBlockGet(const unsigned char *p,unsigned long n,uint32_t frames,aw_seg_t *s);
/* a played frame: its number, its recorded and its real length in seconds, and whether the playback has differed */
void AW_SegFrame(aw_seg_t *s,uint32_t frame,float recorded,float real,int diverged);
/* the line of segment I ("RECORDER SEGMENT 1/2 frames 120-480: ..."): its length, 0 when I is not a segment */
int AW_SegLine(const aw_seg_t *s,int i,char *out,int size);

#endif
