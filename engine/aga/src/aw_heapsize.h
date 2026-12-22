/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game heap for this start (aw_heapsize.c, ENGINE-HEAP-FIXED-SIZE-43).
 */
#ifndef AW_HEAPSIZE_H
#define AW_HEAPSIZE_H

#include <string.h>

#define AW_HEAP_GROW_MIN_MB		8	/* the room must hold the built heap plus this before it grows */
#define AW_HEAP_AUTO_MAX_MB		24	/* the most it grows to on its own (-heapmb goes further) */
/* The heap the 32 MiB minimum always gets (BALMORA-LF5-CACHE-32MB-73): every delivered build from v0.0.70 to
 * v0.0.73-dev4 ran its 32 MB smokes with 13 MiB; v0.0.73-dev5's engine, 61 KiB larger, left the largest free block
 * just under the quarter rule's step and fell back to 11, and Balmora stopped loading. From the 32 MiB minimum
 * (the boot check's AW_FAST_SAFE_KIB) the heap is at least this whenever the room holds it. */
#define AW_HEAP_FLOOR_MB		13
#define AW_HEAP_FLOOR_TOTAL_KIB	32704

/* MiB for this start; *grown 1 when it is larger than built_mb. */
int AW_HeapAuto (int built_mb, int asked_mb, unsigned long largest, unsigned long total, int off, int *grown);
/* 1 when config.cfg's text holds aw_autoram 0. */
int AW_HeapAutoOff (const char *config_text);
/* The same rule fed config.cfg in pieces of any size, as it is read (BOOT-CONFIG-READ-CUT-8K-75): *state starts at
 * AW_HEAP_AUTOOFF_START and is carried from one piece to the next; 1 once the line has been seen. */
#define AW_HEAP_AUTOOFF_START	0
int AW_HeapAutoOffFeed (int *state, const char *data, unsigned long n);

#endif
