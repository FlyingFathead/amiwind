/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SAVEDISK_H
#define AW_SAVEDISK_H
/* SAVEGAME-ANY-DRIVE-77: a save on a drive the player names (DF0:name, VOLUME:folder/name), never searched for.
 * READING: the file is loaded as AW_SaveRead loads a slot, into a new local character (profile 0), so the other drive
 * is never written to. WRITING a copy there never replaces a file: the copy goes to aw-save.new beside it, is read
 * back, and only then takes its name; every move and delete after aw-save.new is made is bound to the volume it was
 * made on (aw_editdisk.h edit_vol_t) and touches nothing when that volume, that file or its bytes cannot be proven.
 * Writing is held (aw_save_disk_writes 0, the shipped default) until it is checked on the Amiga; the save list then
 * offers it with F in Save game too. Returns 1 when the save was written, or when the load began; NOTICE gets the
 * line for the player. */
extern int aw_save_disk_writes;
int AW_SaveDisk(const char *input,int reading,char *notice,int capacity);
#endif
