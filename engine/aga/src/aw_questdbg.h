/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg quest, the quest debugger (DBG-QUEST-STAGES-69, docs/WORLD_MAP_AND_JOURNAL.md "Quests"): every stage of a quest
 * from the game data (its journal entries, the index, the entry's text cut to a line, the finished and restart marks),
 * the stage the game keeps now marked, the stages earned with a date marked, and where each stage is set (the dialogue
 * answers and the scripts that call Journal or SetJournalIndex with it: the image's table world/quest-sources.awq,
 * tools/quest_sources.py). A stage is set as a script's Journal does (the dated entry, the notice; Journal never
 * lowers the index) or, quiet, as SetJournalIndex does (the index alone). dbg quest alone opens the list box dbg tp
 * uses (aw_listbox.c) with every quest of the journal catalogue by its shown name, the started ones first with their
 * stage, the buttons All / Active / Finished / To start; choosing one opens its stages in the same box, and choosing a
 * stage sets it (the switch "quiet" sets the index alone).
 *
 *   dbg quest                        the quest list box
 *   dbg quest ID or WORDS            every stage of that quest, the sources of each
 *   dbg quest ID N [quiet]           stage N as Journal does; quiet: as SetJournalIndex
 *   dbg quest ID menu                the stage list box of that quest
 *   dbg quest list [all]             the started quests with their stage, finished ones marked; all: the rest counted
 *
 * Nothing is resident: the files are read when a command asks (a binary search and the quest's own rows), the boxes'
 * rows are held only while a box is open. The rules below have no engine dependency: the native test
 * (tests/aga_questdbg_test.c) builds aw_questdbg.c with AW_QUESTDBG_RULES_ONLY over a small catalogue and its own host.
 */
#ifndef AW_QUESTDBG_HEADER
#define AW_QUESTDBG_HEADER
#include <stdio.h>
#include <stdint.h>

#define AW_QD_JOURNAL "world/journal.awj"   /* AWJ2 (tools/prepare_world_ui.py journal_assets), sorted by id, stage */
#define AW_QD_ENTRIES "world/entries.dat"   /* the entries' texts */
#define AW_QD_QUESTS "world/quests.awq"     /* AWQ1: id[64], shown name[96], sorted by id */
#define AW_QD_SOURCES "world/quest-sources.awq"   /* AWQX1 (tools/quest_sources.py) */
#define AW_QD_ID 64
#define AW_QD_TITLE 96
#define AW_QD_STAGES 64          /* a quest's stages listed at most (tools/quest_sources.py STAGES_MAX; the most: 30) */
#define AW_QD_TEXT 8192          /* an entry's text at most (prepare_world_ui.py's bound) */
#define AW_QD_LABEL 96           /* a box row */
#define AW_QD_DETAIL 96          /* the box's line about the selected row */
#define AW_QD_SOURCE 256         /* a source's text with its NUL */

/* a stage's flags: the journal row's own (AWJ2: 1 finished, 2 restart, 4 the quest's name), then ours */
#define AW_QD_FINISHED 1
#define AW_QD_RESTART 2
#define AW_QD_NAME 4
#define AW_QD_ENTRY 0x100        /* the stage has a journal entry (else an index only a script or an answer sets) */
#define AW_QD_START 0x200        /* the stage box's first row: back to the start (index 0, quiet only) */
/* a source's kind (AWQX1) */
#define AW_QX_SET 1              /* SetJournalIndex (else Journal) */
#define AW_QX_SCRIPT 2           /* in a script (else in a dialogue answer's result) */

typedef struct {int32_t stage;uint32_t offset,length,flags;int sources;} aw_qd_stage_t;
typedef struct {char id[AW_QD_ID],title[AW_QD_TITLE];} aw_qd_quest_t;

/* What the command needs from the game (aw_questdbg.c gives the engine's; the native test its own). */
typedef struct {
    void *ctx;
    long (*open)(void *ctx,const char *name,FILE **f);   /* a game file: its bytes, *F at its start; -1, *F NULL: none */
    void (*print)(void *ctx,const char *text);          /* whole lines */
    int (*quests)(void *ctx);                           /* the quests the scripts keep a stage for */
    const char *(*quest_id)(void *ctx,int i);
    int32_t (*get)(void *ctx,int i);                     /* the kept index (GetJournalIndex) */
    void (*set)(void *ctx,int i,int32_t index,int advance);   /* ADVANCE 1: Journal; 0: SetJournalIndex */
    /* the dated history in the order earned: entry I's quest (AW_QdHash), stage and day; 0 past the last */
    int (*history)(void *ctx,int i,uint32_t *quest,int32_t *stage,int32_t *days);
    int (*expand)(void *ctx,char *out,int capacity,const char *raw);   /* the text defines filled; NULL: as stored */
    int (*open_quests)(void *ctx);                      /* the quest box; 1 opened */
    int (*open_stages)(void *ctx,const char *id);       /* quest ID's stage box; 1 opened */
    int (*playing)(void *ctx);                          /* 1 while a game runs (a stage can be set, a box opened) */
    int width;                                          /* the console's characters a line */
} aw_qd_host_t;

/* ---- the rules ---- */
/* The quest id's name hash: the engine's AW_LedgerNameHash (FNV-1a, A-Z lowered, 0 read as 1), the source table's key. */
uint32_t AW_QdHash(const char *id);
/* TEXT on one line into OUT: runs of white space one space, the text defines' codes and other controls left out,
 * cut to WIDTH characters with "..." at the end when longer. The length. */
int AW_QdLine(const char *text,char *out,int width);
/* 1 when every word of TEXT (its letters and digits, case ignored) is in TITLE or in ID; TEXT without one: 0. */
int AW_QdWordsMatch(const char *title,const char *id,const char *text);

/* world/quests.awq (F at BASE, SIZE bytes): its rows, -1 when it is no AWQ1 catalogue; row I into Q (1 read). */
long AW_QdCatalogue(FILE *f,long base,long size);
int AW_QdCatalogueRow(FILE *f,long base,long i,aw_qd_quest_t *q);
/* The row of quest id ID (case ignored, a binary search) into Q, -1 none. */
long AW_QdCatalogueById(FILE *f,long base,long size,const char *id,aw_qd_quest_t *q);
/* The quest TEXT names: the id itself, else the one shown name equal to TEXT (letters and digits, case ignored), else
 * the only row whose name or id holds every word of TEXT. Its row into Q; -1 none; -2 several: *MATCHES how many, LIST
 * the first ones ("name (id); ..."), as many as fit. */
long AW_QdCatalogueFind(FILE *f,long base,long size,const char *text,aw_qd_quest_t *q,long *matches,char *list,int list_size);

/* Quest ID's stages: its journal rows (world/journal.awj, AWJ (F at JBASE, JSIZE bytes)) and the indexes only the source
 * table names (AWX, may be NULL), by stage, each with its count of sources; up to MAX. The count; -1 when the journal
 * file is no AWJ1 / AWJ2 index. */
int AW_QdStagesOf(FILE *awj,long jbase,long jsize,FILE *awx,long xbase,long xsize,const char *id,aw_qd_stage_t *out,int max);
/* The source rows of quest HASH (ALL 1: every stage, else STAGE's) in the table's order: FN with each one's stage, kind
 * and text. The count; -1 when the file is no AWQX1 table. */
typedef void (*aw_qd_source_fn)(void *ctx,int32_t stage,int kind,const char *text);
int AW_QdSourcesOf(FILE *f,long base,long size,uint32_t hash,int all,int32_t stage,aw_qd_source_fn fn,void *ctx);
/* Stage S's entry text (world/entries.dat, F at BASE, SIZE bytes) into OUT; 1 read, 0 none or it does not fit. */
int AW_QdEntryText(FILE *f,long base,long size,const aw_qd_stage_t *s,char *out,int capacity);

/* The quest the scripts keep for ID (case ignored): its number for the host, -1 when no script or answer sets it. */
int AW_QdTopic(const aw_qd_host_t *h,const char *id);
/* Finished now: the marks of the quest's earned stages replayed in the order earned (a finished mark finishes it, a
 * restart mark reopens it; OpenMW 0.53 mwdialogue/quest.cpp addEntry, the journal book's rule, aw_questbook.c), then
 * the kept stage's when no dated entry holds it. ST: the quest's N stages. */
int AW_QdFinished(const aw_qd_host_t *h,uint32_t hash,const aw_qd_stage_t *st,int n,int32_t kept);
/* A stage's mark: '>' the kept one (the start row when not started), '+' earned with a date, ' ' else. */
int AW_QdMark(const aw_qd_host_t *h,uint32_t hash,int32_t stage,int32_t kept);
/* Stage INDEX of quest ID set: QUIET 0 as Journal does, 1 as SetJournalIndex does; what happened is printed. 1 set. */
int AW_QdSet(const aw_qd_host_t *h,const char *id,int32_t index,int quiet);
/* dbg quest ARGS (the words after "quest"). 1 done, 0 refused (the usage printed). */
int AW_QuestDbgRun(const aw_qd_host_t *h,int argc,const char *const *argv);

/* The quest box's rows: every catalogue row, the started ones first (by name, then id), then the rest; a row's label
 * "  40  Fargoth's Hiding Place<tab>ms_lookout" (the stage and F for a finished quest, blank when not started; the id
 * after the tab, drawn dimmer) and its category. Held while the box is open. */
enum {AW_QD_CAT_ALL=0,AW_QD_CAT_ACTIVE,AW_QD_CAT_FINISHED,AW_QD_CAT_NEW,AW_QD_CATS};
typedef struct {
    char *pool;unsigned long used,cap;       /* the labels one after another */
    unsigned long *at;unsigned char *cat;    /* per catalogue row */
    int *order;int count;                    /* the rows in the box's order */
    int started,finished;
} aw_qd_list_t;
int AW_QdListBuild(const aw_qd_host_t *h,aw_qd_list_t *l);
void AW_QdListFree(aw_qd_list_t *l);
const char *AW_QdListLabel(const aw_qd_list_t *l,int row);
int AW_QdListCategory(const aw_qd_list_t *l,int row);
int AW_QdListId(const aw_qd_list_t *l,int row,char *out,int size);
/* The line about row ROW: "ms_lookout: stage 40 of 5<tab>active" and the like. The length. */
int AW_QdListDetail(const aw_qd_host_t *h,const aw_qd_list_t *l,int row,char *out,int size);

/* A quest's stage box: the start row (when the quest has no stage 0), then every stage; a row's label
 * ">  40  The text cut..." (the mark, the stage, F finishes / R restarts / N the name row, the text). */
typedef struct {
    char id[AW_QD_ID],title[AW_QD_TITLE];
    int topic;int32_t kept;
    aw_qd_stage_t stage[AW_QD_STAGES+1];int count;
    char label[AW_QD_STAGES+1][AW_QD_LABEL];
} aw_qd_stages_t;
int AW_QdStagesBuild(const aw_qd_host_t *h,const char *id,aw_qd_stages_t *s);
/* The line about row ROW: its first source and how many more ("Hrisskar Flat-Foot, topic ...<tab>Journal +1"). */
int AW_QdStagesDetail(const aw_qd_host_t *h,const aw_qd_stages_t *s,int row,char *out,int size);
/* Row ROW chosen: its stage set (QUIET as above); the start row only quiet. 1 set. */
int AW_QdStagesChoose(const aw_qd_host_t *h,const aw_qd_stages_t *s,int row,int quiet);

#ifndef AW_QUESTDBG_RULES_ONLY
/* ---- the game (aw_questdbg.c, aw_mwhost.c) ---- */
/* aw_mwscript_status quest ... (dbg quest, aw_console.c's route): Cmd_Argv(2) on. */
void AW_QuestDbgCommand(void);
/* aw_mwhost.c: the quests the compiled scripts keep a stage for (the JRNL topics: every journal quest a script or a
 * dialogue result names), one's id and kept index, and a stage set as Journal (ADVANCE 1) or SetJournalIndex does. */
int AW_MwscriptQuestCount(void);
const char *AW_MwscriptQuestId(int i);
int32_t AW_MwscriptQuestIndex(int i);
void AW_MwscriptQuestSet(int i,int32_t index,int advance);
#endif

#endif
