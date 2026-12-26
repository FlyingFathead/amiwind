/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg screenshot and dbg logtofile (aw_shotlog.c; MACRO-SHOT-AND-DONE-NOTIFY-74, DBG-LOGTOFILE-SEGMENTS-74). */
#ifndef AW_SHOTLOG_H
#define AW_SHOTLOG_H
/* A shot's or a segment's name: letters, digits, - and _, at most this many, so NAME.pcx and NAME.log keep to the 30
 * characters a name may have on the Amiga's own file system (FFS). */
#define AW_SHOTLOG_NAME 26
#define AW_SHOTLOG_BUFFER 8192         /* the open segment's lines, collected for one append (allocated while open) */
#define AW_SHOTLOG_PERIOD .5           /* seconds between the appends while lines wait */
#define AW_SHOTLOG_TABLE 2048          /* each of the segment's tables (frames.csv, combat.csv), allocated while open */
#define AW_SHOTLOG_PLACE 2048          /* the place text with the clicked object's pinned lines */
#define AW_SHOTLOG_LAST 9999           /* shot0001.pcx .. shot9999.pcx in one folder */
/* 1 while a segment is open: host.c's frame tests it, the one test a frame while it is off */
extern int aw_logtofile_open;
void AW_ShotLogInit(void);             /* aw_debug.c: the two commands */
void AW_LogToFileFrame(void);          /* host.c, only while open: the append twice a second */
void AW_LogToFileQuit(void);           /* host.c Host_Shutdown: the open segment closed with its line, its text written */
void AW_LogToFileFatal(const char *text);   /* sys_amiga.c Sys_Error: the text collected and the error, no place */
int AW_ShotNameOk(const char *name);   /* 1 when NAME is a valid shot or segment name */
/* DBG-WRITEMAP-ROUTE-77, the same file work for dbg writemap's trail (aw_route.c): REL under the game folder made
 * (1 there), REL there (1), LEN bytes of DATA appended to REL (1 every byte went), TEXT as one CSV field */
int AW_ShotLogFolder(const char *rel);
int AW_ShotLogExists(const char *rel);
int AW_ShotLogAppend(const char *rel,const char *data,int len);
void AW_ShotLogCsv(char *out,int size,const char *text);
/* the place now, as the debug HUD shows it, in one line: map, interior or exterior, base game / Tribunal / Bloodmoon,
 * cell, region, global and local XYZ, facing, tilt, game time, the clicked object (every field always named) */
void AW_ShotPlace(char *out,int size);
const char *AW_LogToFileSegment(void); /* the open segment's name, "" when none */
/* the palette the screen is shown in now (a film's, a window's own, else the game's; before the colour shifts and the
 * gamma): what dbg screenshot and aw_test_shot write into a PCX (DBG-SCREENSHOT-READING-PALETTE-76) */
byte *AW_ScreenPalette(void);
#endif
