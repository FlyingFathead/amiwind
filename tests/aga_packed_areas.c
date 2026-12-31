/* SPDX-License-Identifier: GPL-2.0-or-later
 * Linked to the area table's checks when they run on packed records (tests/test_packed_files.py): the packed files' reader is
 * set before main, as the game's start sets it (host.c). */
#include "quakedef.h"
#include "aw_blockfile.h"
qboolean aw_loading_music;
void (*aw_load_audio_tick)(void);
static void set(void) __attribute__((constructor));
static void set(void){aw_packed_whole=&aw_modelpack_files;}
static void used(void) __attribute__((destructor));
/* a check that never came to a packed record proves nothing */
static void used(void){if(!aw_blockfile_count.unpacked || aw_blockfile_count.failed)abort();}
