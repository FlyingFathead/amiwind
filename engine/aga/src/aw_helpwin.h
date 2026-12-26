/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-HELP-WINDOW-73: the console help. ONE command table feeds every listing: config/debug-commands.txt as the image
 * carries it (id1/debug-commands.txt), walked by aw_console.c (AW_ConsoleHelpWalk) for the console listing (dbg help
 * here, the pager), for the help window (aw_helpwin.c, dbg help win and dbg help with aw_console_help_displaystyle 2,
 * the default), for dbg help WORD and for the tests; the commands page is generated from the same file
 * (tools/console_commands_doc.py). Neither listing keeps a command's text of its own.
 * This header is not in quakedef.h's include closure: nothing here enters the world's keys. */
#ifndef AW_HELPWIN_H
#define AW_HELPWIN_H

/* DBG-CATALOGUE-HEADROOM-73: the command table's size cap, the one number of the engine's check (aw_console.c), the
 * console pager's and the help window's text blocks (both malloc'd only while they are open) and the builder's check
 * (tools/build_aga.py stage_debug_catalogues). 64 KiB until v0.0.73-dev4, whose merged table (66,421 bytes) passed it:
 * every dbg command was then refused. 96 KiB until v0.0.77-dev2, whose merged table (98,839 bytes: the waypoint route
 * and title menu commands) passed it (DBG-CATALOGUE-HEADROOM-77). 128 KiB: the pager holds 144 KiB and the help
 * window 136 KiB while open, nothing more while they are closed. */
#define AW_DEBUG_CATALOGUE_BYTES 131072L

/* One row of the walk: GROUP, WORDS (after the dbg prefix), ARGUMENTS (the row's help) and MARK (" (not in this build)"
 * or ""), in the catalogue's order. GROUP NULL: a note both listings show (ARGUMENTS holds it); the notes come before the
 * first row and after the last when the walk was asked for them. */
typedef void (*aw_help_row_fn)(void *ctx,const char *group,const char *words,const char *arguments,const char *mark);
/* aw_console.c: 1 walked; 0 the catalogue is missing or invalid (rows already given are to be dropped) */
int AW_ConsoleHelpWalk(aw_help_row_fn row,void *ctx,int notes);
/* 1 when WORDS start with the whole word WORD (any case): dbg help cast lists cast, cast now, ... but not castle */
int AW_ConsoleHelpPrefix(const char *words,const char *word);
/* 1 when WORD names GROUP (any case): the whole name or one of its words ("sky" names SKY / LIGHTING) */
int AW_ConsoleHelpGroup(const char *group,const char *word);

/* aw_helpwin.c: the window. Open: WORD NULL every row (the notes too); else the rows whose words start with WORD, or,
 * when none does, every row with the view at the group WORD names. 1 open; 0 nothing matches WORD (nothing said);
 * -1 not opened (not enough memory, the catalogue missing or invalid): the caller lists in the console instead. */
int AW_HelpWinOpen(const char *word);
void AW_HelpWinClose(void);
int AW_HelpWinActive(void);
/* a key down while the console has the keys (keys.c Key_Console through aw_console_pager_key, Esc and the left mouse
 * button from Key_Event): 1 taken. Esc clears a find, else closes the window and the console stays; the list keys of
 * every list window (aw_listnav.h) scroll it; F the find line, I the topic index (HELPWIN-SEARCH-TOPICS-73). */
int AW_HelpWinKey(int key);
/* console.c Con_DrawConsole: 1 when the window was drawn in the console's place (nothing else is then drawn) */
int AW_HelpWinDraw(void);

/* What the window holds and shows, for the tests and the screen report: the row count, the first row shown, the rows
 * shown at once, and row I: its kind, its command words (a command row) and its text. SPACE 1: a space of the row's text
 * was left at the wrap before it (the text goes on after one space). Returns 0 past the last row. */
enum {AW_HELP_GROUP=1,AW_HELP_COMMAND,AW_HELP_MORE,AW_HELP_NOTE,AW_HELP_BLANK};
int AW_HelpWinRows(void);
int AW_HelpWinTop(void);
int AW_HelpWinVisible(void);
int AW_HelpWinRow(int i,int *kind,const char **words,char *text,int capacity,int *space);
/* the screen report's change mark (DBG-SCREEN-REPORT-73, aw_screen.h): 0 while closed, else a mix of the view's first
 * row, the row count, the filter word, the view, the find, the picked command and the index's row; never formatted,
 * never the pointer */
unsigned long AW_HelpWinScreenMark(void);

/* HELPWIN-SEARCH-TOPICS-73: the find (F) and the topic index (I).
 * OPEN FIND: the window (every row) with the find set to TEXT (a kept find: the keys scroll, Esc clears it; TEXT empty:
 * the find line takes the keys); OPEN INDEX: the window at its topic index. Both return as AW_HelpWinOpen (dbg help find
 * WORDS, dbg help index; aw_console.c). */
int AW_HelpWinOpenFind(const char *text);
int AW_HelpWinOpenIndex(void);
/* in_amiga.c (aw_console_help_mouse, while the console has the keys): the mouse moved; 1 taken (the window is open).
 * The left button reaches AW_HelpWinKey as K_MOUSE1 (keys.c, before the button's binding). */
int AW_HelpWinMouse(int dx,int dy);
void AW_HelpWinPointer(int *x,int *y);   /* the pointer (the middle of the screen until it moves) */
/* what the window is doing: closed, the list (with a kept find or none), the find line taking the keys, the index */
enum {AW_HELPWIN_CLOSED,AW_HELPWIN_LIST,AW_HELPWIN_FIND,AW_HELPWIN_INDEX};
int AW_HelpWinState(void);
const char *AW_HelpWinFind(void);        /* the find's text ("" none) */
int AW_HelpWinShown(void);               /* the commands in the rows: all, or those the find holds */
const char *AW_HelpWinPicked(void);      /* the clicked command's words (NULL none): where Esc puts the full list */
int AW_HelpWinTopics(void);              /* the index's topics (the groups, in the table's order) */
int AW_HelpWinTopic(int i,const char **name,int *commands);
int AW_HelpWinTopicPicked(void);         /* the index's picked topic, -1 when the index is not shown */

#endif
