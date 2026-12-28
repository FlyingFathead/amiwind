/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-SLOT-TITLES-SHOWN-77: what the Save game and Load game lists show of a slot, and the title a manual save is
 * given. The lists named only the slot ("Manual 1") and, for the selected row alone, "name / map id / L1"; nothing
 * asked for a title, so after a save nobody could see what was in which slot. Now each row shows the slot, its title
 * and the character, level, place and game time, read from the file's first bytes only (AW_SaveHeadRead), and a manual
 * save asks for a title, kept in the save's label (OpenMW 0.53 mwgui/savegamedialog.cpp, read, not copied: the list
 * shows each save's description, the name field takes the chosen slot's description, the details name the cell, the
 * level and the date).
 *
 * THE TITLE IS THE LABEL. The save's 32-byte label (aw_save.h aw_save_t.label) held the slot's name ("Quicksave",
 * "Manual 2", "Autosave 3"); a manual save now writes its typed title there instead, at most 29 characters (the label's
 * bytes 30 and 31 are the debug-use mark, aw_save_codec.c AW_SaveSetDebugMarks). No field, section or feature bit is
 * added: a titled save loads in an older build (which reads the label and never shows it), and an older save loads here
 * and shows the default title made from its own header. A label that is a slot's own name, or empty, is no title.
 *
 * No engine dependencies: host tested (tests/aga_save_titles_test.c). */
#ifndef AW_SAVELIST_H
#define AW_SAVELIST_H
#include <stdint.h>

/* The bytes of a save file the list reads: the fixed fields (aw_save_codec.c fields(), the same layout in AWS1 to AWS4)
 * up to and with the 32 named values (AW_STATE_VALUES rows of a 64-byte name and a 4-byte value) that hold the game's
 * clock (aw_clock.c: amiwind:clock:ready, :days, :ms). The rest of the file is never read for the list. */
#define AW_SAVE_HEAD_FIXED 760
#define AW_SAVE_HEAD_VALUES 32
#define AW_SAVE_HEAD_BYTES (AW_SAVE_HEAD_FIXED+AW_SAVE_HEAD_VALUES*68)   /* 2,936 */
/* the most bytes a save file has (aw_save.h AW_SAVE_MAX_BYTES; the test keeps the two equal) */
#define AW_SAVE_HEAD_FILE_MAX 4194304
/* a typed title: at most 29 characters, its end, in 30 bytes */
#define AW_SAVE_TITLE_MAX 29
#define AW_SAVE_TITLE_BYTES 30

/* What the head of one save file says */
typedef struct aw_save_head_s {
    uint32_t sequence,profile;   /* the generation (the newer is the higher) and the character's folder number */
    unsigned char content[32];   /* the game data's fingerprint it was written with */
    char scene[16];              /* the map */
    char label[32];              /* the label as written: a typed title, or the slot's own name */
    char name[32];               /* the character's name */
    float position[3];           /* the player's local XYZ on that map */
    int level;
    float health,health_max;     /* the current and the maximum health */
    int has_time;                /* 1: DAYS and MS hold the save's game time */
    int32_t days,ms;             /* days since the start (0 = 16 Last Seed 3E 427), the time of day in milliseconds */
    long bytes;                  /* the file's length as its head gives it */
    int other;                   /* set by aw_save.c: 1 when written with other game data (it loads migrated) */
} aw_save_head_t;

/* DATA, BYTES of a save file's first bytes (at most AW_SAVE_HEAD_BYTES are looked at), ENDED 1 when those are the whole
 * file: its head into H. 1 when it is a save's head: "AWS1" to "AWS4", the length field the file's own (ENDED) or more
 * than was read (not ENDED) and at most the largest save, a generation and a profile, the place, label and name ended
 * within their bytes with no control character (the place and name not empty), a finite position, a level of at least 1,
 * and the named values whole within the bytes read. The checksum and everything after the named values are the load's
 * to check (aw_save_codec.c): the list never reads the whole file. */
int AW_SaveHeadRead(const unsigned char *data,int bytes,int ended,aw_save_head_t *h);
/* 1 when LABEL names no title: empty, or a slot's own name ("Quicksave", "Manual 1" to "Manual 4", "Autosave 1" to
 * "Autosave 16"; aw_saveslot.h AW_SaveSlotLabel). Every save before v0.0.77 is one; so is a manual save whose title was
 * left as offered. */
int AW_SaveTitleIsDefault(const char *label);
/* IN as a title into OUT (SIZE bytes, at most AW_SAVE_TITLE_MAX characters kept): the characters from 32 up (127 left
 * out), the spaces at both ends taken away. Returns its length, 0 when nothing is left. */
int AW_SaveTitleClean(const char *in,char *out,int size);
/* The default title, "character, place, time" ("Hors, Molag Amur Region, 18 Last Seed 5 a.m."): the parts that are not
 * empty, joined by ", ". Returns the length, 0 when it does not fit in SIZE or nothing is known. */
int AW_SaveTitleDefault(char *out,int size,const char *name,const char *place,const char *date);
/* A row's second line, "Hors, level 1, Molag Amur Region, 18 Last Seed 5 a.m.": the character and level, the place and
 * the game time, the parts that are known. Returns the length, 0 when it does not fit in SIZE. */
int AW_SaveFactsLine(char *out,int size,const char *name,int level,const char *place,const char *date);
/* A key in the title field: C a character from 32 to 126 added at the end while there is room (AW_SAVE_TITLE_MAX),
 * ERASE the last one taken away. *FRESH (the title as offered, not typed in yet): the first character replaces it and
 * the first erase clears it, as a name field offered with a suggestion does; any key clears *FRESH. 1 when TITLE
 * changed. */
int AW_SaveTitleType(char title[AW_SAVE_TITLE_BYTES],int *fresh,int c,int erase);
#endif
