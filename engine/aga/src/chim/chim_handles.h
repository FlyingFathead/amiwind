/* SPDX-License-Identifier: GPL-2.0-or-later
 * ROOM-FIRST-LOAD-SLOW-67: the pack handles a room load may keep open at once (chim_world.c). Kept out of
 * chim_local.h, whose limits the builder's CHIM world stages read (tools/engine_limits.py): a change here re-keys the
 * engine only, never a world stage.
 */
#ifndef CHIM_HANDLES_H
#define CHIM_HANDLES_H

#include "chim_local.h"

/* The most handles a room load may keep open (chim_room_handles, Chim_FilesWiden), and the bytes one extension block
 * of the Fast File System maps (72 data blocks of 512 bytes): a seek within that span of a handle's position walks no
 * block list (the host tests set their own, as their FFS layer's FFS_EXT). */
#define CHIM_HANDLES_MAX	16
#ifndef CHIM_FFS_SPAN
#define CHIM_FFS_SPAN		36864L
#endif
#if CHIM_HANDLES_MAX < CHIM_OPEN_FILES
#error CHIM_HANDLES_MAX below CHIM_OPEN_FILES
#endif

/* While a room loads (Chim_FilesWiden .. Chim_FilesNarrow), a read at OFFSET of file ROW gets the handle of that file
 * whose position walks the fewest extension blocks to it (never one a stream holds), or one more handle of the file;
 * otherwise, and with chim_room_handles at CHIM_OPEN_FILES or less, Chim_File (ROW). */
chim_pack_t *Chim_FileAt (int row, long offset);
void Chim_FilesWiden (void);
void Chim_FilesNarrow (const char *room);
int Chim_FilesOpen (int *extra);

#endif
