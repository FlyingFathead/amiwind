/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The stdio buffer of the next file COM_FOpenFile opens from a directory (common.c; 0: its 16 KiB). A caller that only
 * binary-searches a file (aw_inventory.c: focus.awf's contents, owners and references) sets a small one around its
 * open, so a search step reads a few hundred bytes instead of refilling 16 KiB (TRADEHOUSE-LONG-FRAME-59). -1: none (the
 * file unbuffered, each fread one read straight into the caller's block): a file kept open that is read only in whole
 * pieces, an animation table's (aw_skel_load.c, FAST-RAM-FALLS-ON-REPEATED-VISITS-75). Its own file so that common.c,
 * aw_inventory.c and aw_skel_load.c each link without the others (the native tests). */
int com_fopen_buffer;
/* STORAGE-AUDIT-SINGLE-PARTITION-77: how a file, or a record of one, that is packed as a whole is read (aw_blockfile.h). Set at
 * the start (host.c), before the first of them. Here for the same reason: common.c and aw_inventory.c read through it */
#include "aw_blockfile.h"
const aw_modelpack_t *aw_packed_whole;
