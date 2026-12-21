/* SPDX-License-Identifier: GPL-2.0-or-later
 * The journal book's quest pages (JOURNAL-BOOK-32-QUESTS-59, docs/WORLD_MAP_AND_JOURNAL.md "Quests"): which quests
 * the book lists and which entries it reads, built when the book opens from the quests' kept stages on the world
 * change list (aw_ledger.h QUESTS, by the name hash of the quest id: every quest, no 32-quest ceiling) and the dated
 * entries the game recorded (aw_state.h journal). Rules from OpenMW 0.51 mwgui/journalviewmodel.cpp (read, not
 * copied): the book lists quest NAMES, each name once (several quest ids can share one), sorted by name; a quest
 * without a name is not listed (its entries still read under "All entries"); a name is finished when any of its
 * quests is finished, and the default list shows the active ones only ("Show all" adds the finished). A quest is
 * finished when the last of its entries with a status mark, in the order earned, is a finished one (QSTF), and active
 * again after a restart entry (QSTR; mwdialogue/quest.cpp addEntry, see aw_qb_status_fn). Entries: the dated ones in the order recorded, then, for every started quest whose kept stage has no dated
 * entry (a quest past the old 32 slots, or a save's stages without their dates), that stage's entry, undated, in
 * the catalogue's order. Pure C: no engine headers, so the native test compiles it as it is. */
#ifndef AW_QUESTBOOK_H
#define AW_QUESTBOOK_H
#include <stdint.h>
#include "aw_ledger.h"

#define AW_QB_ID 64          /* a quest id with its NUL (world/quests.awq, world/journal.awj) */
#define AW_QB_TITLE 96       /* a quest name with its NUL (world/quests.awq) */
#define AW_QB_QUESTS 10000   /* catalogue rows at most (the files' own bound) */
#define AW_QB_UNDATED (-1)

/* A catalogue row: the quest's id (lower case) and its name ("" = none). */
typedef struct {char id[AW_QB_ID],title[AW_QB_TITLE];} aw_qb_quest_t;
/* A dated entry as the game recorded it: the quest's id, the stage, its date. */
typedef struct {const char *id;int32_t stage,days,milliseconds;} aw_qb_dated_t;
typedef struct {
    int quest;                   /* its catalogue row, -1 when the catalogue has none */
    int group;                   /* its name's row in the list, -1 when unnamed */
    int dated;                   /* the dated entry's index, AW_QB_UNDATED for a kept stage without a date */
    int32_t stage,days,milliseconds;
} aw_qb_entry_t;
typedef struct {
    int quest;                   /* the name's first quest (catalogue row) */
    int finished;                /* 1 when any quest of the name is finished */
} aw_qb_group_t;
typedef struct {
    aw_qb_group_t *group;int groups;      /* by name (case-blind), sorted */
    aw_qb_entry_t *entry;int entries;     /* in reading order */
    int started;                          /* quests with a stage */
    int finished;                         /* of those, the finished ones */
} aw_questbook_t;
/* The quest status marks of quest ID's entry at STAGE (the journal index's AWJ2 flags, world/journal.awj):
 * AW_QB_FINISHED (QSTF) and AW_QB_RESTART (QSTR); 0 for an entry without a mark or no entry at all. CTX the
 * caller's. NULL: no quest is ever finished. JOURNAL-QUEST-ENDINGS-64: the marks are replayed over the quest's
 * entries in the order earned (OpenMW 0.53 mwdialogue/quest.cpp addEntry), so a success and a failure ending both
 * finish it, a restart entry reopens it, and an index without an entry changes nothing. */
#define AW_QB_FINISHED 1
#define AW_QB_RESTART 2
typedef int (*aw_qb_status_fn)(const char *id,int32_t stage,void *ctx);

/* Builds B (emptied first) from the catalogue (QUESTS, N rows, any order), the kept stages L (NULL: none) and the dated
 * entries (DATED, ND). 1 built; 0 out of memory (B left empty). */
int AW_QuestBookBuild(aw_questbook_t *b,const aw_qb_quest_t *quests,int n,const aw_ledger_t *l,
                      const aw_qb_dated_t *dated,int nd,aw_qb_status_fn status,void *ctx);
void AW_QuestBookFree(aw_questbook_t *b);
/* The rows of the list shown: ALL 0 = the active names only, 1 = every name. Into OUT (up to MAX) the group rows in
 * order; returns their count. */
int AW_QuestBookShown(const aw_questbook_t *b,int all,int *out,int max);
/* The kept stage of quest ID (0: not started). */
int32_t AW_QuestBookStage(const aw_ledger_t *l,const char *id);

/* ---- The dated journal (JOURNAL-ORIGINAL-VIEW-59): the book's first view, as the original game's ----
 * Every entry in the order earned, each day under its date heading in the original form, "16 Last Seed (Day 1)":
 * the day of the month, the month's name (the game data's GMSTs sMonthMorningstar .. sMonthEveningstar, English
 * values) and sDay ("Day") with the days passed counted from 1 (OpenMW 0.51 mwgui/journalviewmodel.cpp, read, not
 * copied). DAYS is the game's day count since the start, 0 = 16 Last Seed 3E 427 (the calendar's day 227 of 365).
 * Laid out into lines and pages by the caller's wrap (aw_ui.c AW_UILine in the game), so the native test pages it
 * with its own. No entry or page limit: the text, lines and pages grow as needed. */
typedef const char *(*aw_jv_wrap_fn)(const char *text,int width,char *out,int capacity);
typedef struct {uint32_t start;uint16_t len;uint8_t heading,blank;} aw_jv_line_t;
/* A page's links (JOURNAL-LOOK-NOT-ORIGINAL-75): the link marks opened before its first line, and whether a link runs
 * on into it from the page before (the marks: AW_JV_LINK_OPEN / AW_JV_LINK_CLOSE below). */
typedef struct {uint32_t opens;uint8_t inside;} aw_jv_links_t;
typedef struct {
    char *text;uint32_t used,cap;          /* paragraphs, each ending with a NUL */
    uint32_t *para;uint8_t *para_kind;int paras,para_cap;   /* kind 0 text, 1 heading, 2 blank */
    aw_jv_line_t *line;int lines,line_cap;
    int *page;int pages;                   /* the first line of each page */
    aw_jv_links_t *page_links;             /* per page, the links before it */
    int32_t last_day;int entries;
} aw_journalview_t;
/* The original's date heading of DAYS into OUT; the length, 0 when it does not fit. */
int AW_JournalDate(int32_t days,char *out,int capacity);
/* LORE-DATE-FORMAT-62: the one date layout of every window (OpenMW 0.51, read, not copied: mwgui/journalbooks.cpp,
 * waitdialog.cpp, savegamedialog.cpp; the hour on a 12-hour clock with a.m./p.m. as OpenMW's Calendar strings):
 *   JOURNAL  "18 Last Seed (Day 3)"            the journal's day heading
 *   REST     "18 Last Seed (Day 3) 9 a.m."     the rest and wait window
 *   SAVE     "18 Last Seed 9 a.m."             a saved game's line
 *   LORE     "18 Last Seed, 3E 427"            the date with the era year (dbg date)
 *   NUMERIC  "18/08/427"                       day/month/year (dbg date)
 * DAYS: days since the start (0 = 16 Last Seed 3E 427). The original shows no weekday anywhere, and its data has no
 * weekday names, so none is shown. Names: the game data's GMSTs through AW_DateNameSet (KEY sMonth... or sDay),
 * else their English values. Returns the length, 0 when it does not fit. */
#define AW_DATE_JOURNAL 0
#define AW_DATE_REST 1
#define AW_DATE_SAVE 2
#define AW_DATE_LORE 3
#define AW_DATE_NUMERIC 4
int AW_DateText(int form,int32_t days,int hour,int minute,char *out,int capacity);
int AW_DateNameSet(const char *key,const char *text);
const char *AW_DateMonthName(int month);
void AW_DateNamesEnsure(void);   /* the game's (aw_wait.c): the image's names, read once a session */
/* Adds one entry (DAYS < 0: a kept stage without a date, no heading) with its text; 1 added, 0 out of memory. */
int AW_JournalViewAdd(aw_journalview_t *v,int32_t days,const char *text);
/* Wraps every paragraph to WIDTH and pages the lines, PAGE_LINES a page: a page never starts with a blank line and a
 * heading never ends one; each page's links before it (page_links) counted from the lines' link marks. 1 laid out, 0
 * out of memory. */
int AW_JournalViewLayout(aw_journalview_t *v,aw_jv_wrap_fn wrap,int width,int page_lines);
/* READING-PAPER-BACKGROUNDS-75 (the v5 margins): the pages set by pixels (the maintainer's mockup sets the journal by
 * baselines: a heading, then the text 19 under it, 14 apart, 9 more between paragraphs). A page's first line at
 * FIRST_HEADING (a heading) or FIRST_TEXT (text); each next line BLANK below a blank line, HEADING below the last line
 * of a heading (the first text under it), else TEXT (a text line, and a heading's own next line when it wraps); a page
 * holds its lines while the last is at LAST or above. The same rules as AW_JournalViewLayout (which is this with every
 * step 1 and LAST PAGE_LINES - 1): never a blank line at a page's top, a heading moved to the next page when it and the
 * first line under it do not fit. */
typedef struct {short first_heading,first_text,last,text,heading,blank;} aw_jv_spacing_t;
int AW_JournalViewLayoutSpaced(aw_journalview_t *v,aw_jv_wrap_fn wrap,int width,const aw_jv_spacing_t *s);
/* the place of LINE on its page: S's first place for its kind when PREV is NULL (LINE starts the page), else PREV's
 * place PREV_Y and the step from PREV to LINE */
int AW_JournalViewLineY(const aw_jv_spacing_t *s,const aw_jv_line_t *prev,int prev_y,const aw_jv_line_t *line);

/* ---- The journal's links (JOURNAL-LOOK-NOT-ORIGINAL-75, JOURNAL-HYPERLINKS-QUEST-ENTRIES-67) ----
 * The journal's topic names in an entry's text, found as OpenMW 0.53 finds them (mwdialogue/keywordsearch.cpp
 * highlightKeywords and parseHyperText, mwgui/journalviewmodel.cpp: the search is seeded with the journal's topics;
 * read, not copied): a name is found where it starts the text (or the text after an explicit link) or follows one of
 * newline, return, space, tab, ' " ( [ ; in any case; no word end is needed after it ("Balmora's" holds Balmora).
 * Overlapping names: the matches in order of their start (then length); in each run of overlapping neighbours the
 * longest wins (the first of the longest), the ones it overlaps go, until none is left. An explicit link "@Name#"
 * shows as "Name" (trailing 127s dropped), a link when Name is one of the names (any case).
 * Writes TEXT into OUT with the dialogue's link marks around each link (AW_JV_LINK_OPEN before, AW_JV_LINK_CLOSE after:
 * no width, never drawn, aw_ui.c advance) and into TOPICS (up to MAX) the index in NAMES (N names, the first
 * AW_JV_LINK_NAMES looked at) each mark stands for, in mark order. Returns the links marked (past MAX the words stay
 * plain); -1 when OUT (CAPACITY bytes) cannot hold it (OUT then empty). */
#define AW_JV_LINK_OPEN 2
#define AW_JV_LINK_CLOSE 3
#define AW_JV_LINK_NAMES 256
#define AW_JV_LINK_MATCHES 96   /* matches of one stretch of text weighed at once; past it the rest stay plain */
int AW_JournalLinksMark(const char *text,const char *const *names,int n,char *out,int capacity,short *topics,int max);
/* The left page of the last spread (the book opens there), 0 when empty. */
int AW_JournalViewNewest(const aw_journalview_t *v);
void AW_JournalViewFree(aw_journalview_t *v);
#endif
