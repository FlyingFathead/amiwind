/* SPDX-License-Identifier: GPL-2.0-or-later
 * Numbered debug marks (dbg mark / dbg recall, DBG-MARK-RECALL-73; docs/CAMERA_MARKS.md "Debug marks"). A debug mark is a place the
 * player stood, kept as one line of a text file on disk (saves/debug-marks.txt in the game folder): never in memory
 * between commands and never in a saved game, so it costs no Fast RAM, outlives saves, loads and New Game, can be
 * edited by hand and travels with a test or a bug report. dbg recall moves the player there by the debug teleport's own
 * routes; it never casts, gives no skill use and never touches the game's one Mark (the spell's, dbg mark spell) or the
 * scripts' no-teleport switch.
 * aw_dbgmark_rules.c: the file's line, no engine dependencies (host-tested, tests/aga_dbgmark_test.c); aw_dbgmark.c: the
 * console commands. */
#ifndef AW_DBGMARK_H
#define AW_DBGMARK_H

#define AW_DBGMARK_MAGIC "AWDM1"
#define AW_DBGMARK_FILE "debug-marks.txt"   /* in the game folder's saves/, beside the private camera marks */
#define AW_DBGMARK_NAME 32          /* a name: 1..31 of A-Z a-z 0-9 _ - ., the first a letter (matched without case) */
#define AW_DBGMARK_MAP 16           /* a map name: 1..15 of a-z 0-9 _ */
#define AW_DBGMARK_PLACE 96         /* the place as words: printable, no "|" */
#define AW_DBGMARK_NOTE 96
#define AW_DBGMARK_LINE 384         /* one line, without its line end */
#define AW_DBGMARK_FILE_BYTES 32768 /* the whole file: about 200 marks */
#define AW_DBGMARK_MAX 9999         /* the highest mark number */
#define AW_DBGMARK_LOCAL_BOUND 32768.0     /* a map's own units (aw_coord.h: the engine applies its own range too) */
#define AW_DBGMARK_GLOBAL_BOUND 2000000.0  /* original coordinates, as dbg tp X Y Z */

typedef struct {
    int number;                   /* 1..AW_DBGMARK_MAX, kept for good: dbg mark del never renumbers the others */
    char name[AW_DBGMARK_NAME];   /* "" = none */
    char map[AW_DBGMARK_MAP];     /* the map the player stood in */
    float point[3];               /* the player's origin in that map's own units */
    float yaw,pitch;              /* yaw 0..<360, pitch -89..89, the look range (aw_look.h; as dbg cam and aw_aim) */
    int global;                   /* 1: outdoors, GROUND holds the original coordinates of the feet (dbg tp X Y Z's) */
    float ground[3];
    char place[AW_DBGMARK_PLACE]; /* the cell in words, as dbg cell says it ("-" unknown) */
    char note[AW_DBGMARK_NOTE];   /* the game version and the game's date when it was set */
} aw_dbgmark_t;

/* 1 when NAME may name a mark: 1..31 of A-Z a-z 0-9 _ - ., starting with a letter, and none of the command words
 * (list, del, clear, spell, yes). */
int AW_DbgMarkValidName(const char *name);
/* The mark number TEXT writes (1..AW_DBGMARK_MAX, digits only, no leading zero), else 0. */
int AW_DbgMarkNumber(const char *text);
/* 1 when KEY (a number or a name, the name without case) names MARK. */
int AW_DbgMarkMatches(const aw_dbgmark_t *mark,const char *key);
/* 1 = a mark, 0 = a comment or an empty line, -1 = invalid. LINE has no line end. */
int AW_DbgMarkParse(const char *line,aw_dbgmark_t *mark);
/* The line for MARK without its line end, its length; 0 when it does not fit or is invalid. */
int AW_DbgMarkFormat(const aw_dbgmark_t *mark,char *out,int size);
/* PLACE or NOTE made fit for the line: other characters and "|" become spaces, cut to SIZE-1 bytes ("-" when empty). */
void AW_DbgMarkCleanText(const char *in,char *out,int size);
/* aw_dbgmark.c: the console commands aw_dbgmark and aw_dbgrecall (the catalogue's dbg mark and dbg recall). */
void AW_DbgMarkInit(void);
/* The place player P stands now as MARK (its map, origin, view, outdoors the original coordinates of the feet, the cell
 * in words and the note); MARK's number and name are left as they are. 0 when the map's name does not fit. The game's
 * Mark (aw_spellmark.c) takes the same place. */
struct edict_s;
int AW_DbgMarkPlace(struct edict_s *p,aw_dbgmark_t *mark);
#endif
