/* SPDX-License-Identifier: GPL-2.0-or-later
 * The script browser (DBG-SCRIPT-MENU-PLAYTHROUGH-76; aw_scriptmenu.c, the rules aw_scriptmenu_rules.c): dbg scriptmenu
 * (also dbg script menu, dbg scripts) lists the scripts of this copy of the game by their titles in the console-font
 * list box (aw_listbox.h), type to find one by its title, its file name or its main quest rung, and runs the one picked,
 * from its checkpoint or from the game as it is. Its rows: awdbg/menu.idx, the catalogue the image step writes from the
 * macro library (tools/macro_library.py catalogue), and the scripts of the awdbg/ folders' top level (the player's own,
 * a recorded macro). Read when the browser opens, freed when it closes; nothing of it is held in play.
 *
 * menu.idx is text, one row a line, the fields between '|' (tests/macros/README.md "The script browser"):
 *   AWSM1
 *   # a comment
 *   e|NAME|TITLE|CATEGORY|RUNG|START|LEAVES|KIND   an entry: CATEGORY 1 main quest, 2 quests, 3 tests, 4 gym; RUNG
 *                                                   a number or -; START m:MAP, s:SAVE, f:SAVE, t or p; LEAVES the
 *                                                   saves it keeps or -; KIND f w r t x d
 *   m|TITLE|FROM|TO                                 the whole main quest: the c rows from rung FROM to TO
 *   c|RUNG|NAME|ROLE                                the main quest in one session, in order: ROLE r, v or b
 * Other rows are left out (a later catalogue may add some); a bad e, m or c row refuses the file, named by its line.
 */
#ifndef AW_SCRIPTMENU_H
#define AW_SCRIPTMENU_H

#define AW_SM_FILE_MAX 65536     /* menu.idx at most (tools/macro_library.py CATALOGUE_LIMIT) */
#define AW_SM_TITLE 31           /* a title and its NUL (TITLE_MAX 30) */
#define AW_SM_NAME 64            /* a script's name and its NUL (aw_script.c SCRIPT_NAME) */

/* the browser's category buttons: All, then each row's */
enum {AW_SM_ALL=0,AW_SM_MSQ,AW_SM_QUESTS,AW_SM_TESTS,AW_SM_GYM,AW_SM_USER,AW_SM_CATEGORIES};
/* where a row starts (START) */
enum {AW_SM_START_NONE=0,AW_SM_START_MAP,AW_SM_START_SAVE,AW_SM_START_FILE,AW_SM_START_TITLE,AW_SM_START_PLAY};

typedef struct {
    const char *name,*title;   /* the script (its name under awdbg/, no suffix) and its title */
    const char *place;         /* START's word: the map or the save ("" for t and p) */
    const char *leaves;        /* the saves it keeps ("-": none) */
    short category,rung;       /* AW_SM_*; the main quest's rung, -1 none */
    char start,kind;           /* AW_SM_START_*; the kind letter, 0 for a script of the folders */
} aw_sm_entry_t;
typedef struct {const char *name;short rung;char role;} aw_sm_step_t;   /* ROLE 'r', 'v' or 'b' */
typedef struct {
    aw_sm_entry_t *entries;int entry_count;
    aw_sm_step_t *steps;int step_count;
    const char *whole;int whole_from,whole_to;   /* the m row: its title (NULL: the file has none) and its rungs */
} aw_sm_catalogue_t;

/* the e rows and c rows of TEXT (SIZE bytes), for the caller's arrays; -1 when its first line is not AWSM1 */
int AW_SmCount(const char *text,long size,int *entries,int *steps);
/* TEXT (SIZE bytes and a NUL after them) parsed IN PLACE, its '|' and line ends made NULs, into C, whose arrays hold
 * the counts AW_SmCount gave (C's counts are set); 1, or 0 with WHY ("line N: ...") */
int AW_SmParse(char *text,long size,aw_sm_catalogue_t *c,char *why,int why_size);
/* the row of the entry NAME (case ignored), -1 */
int AW_SmFind(const aw_sm_catalogue_t *c,const char *name);
/* the entry played for rung N in the chain (its step of role r or v), -1 */
int AW_SmRungEntry(const aw_sm_catalogue_t *c,int rung);
/* 1 when E's LEAVES (its saves, a comma between them) holds SAVE (case ignored); the first entry that leaves SAVE, -1 */
int AW_SmLeaves(const aw_sm_entry_t *e,const char *save);
int AW_SmLeaverOf(const aw_sm_catalogue_t *c,const char *save);

/* KIND is a shortcut's (t teleport-assisted, x forced-target, d debug-intervention): a chain step of it is INTERVENED
 * (kind 'c' is the browser's own row for the whole main quest, AW_SmWholeEntry, never a catalogue row's) */
int AW_SmAssisted(int kind);
/* a kind letter in words ("walked, waypoints"); "" for 0 */
const char *AW_SmKindWords(int kind);
/* the box's label of E: "[RUNG ]TITLE", a tab, NAME (the dimmer ink; the search finds every part) */
void AW_SmLabel(const aw_sm_entry_t *e,char *out,int size);
/* the line under the list: that E takes a shortcut, where it starts and what it leaves ("From save sharn_errand >
 * llevule_skull", "Assisted, map seyda > puzzle_box", "In play") */
void AW_SmDetail(const aw_sm_entry_t *e,char *out,int size);
/* a script's name made readable, its title when it has none: its last part, '_' and '-' as spaces, the first letter a
 * capital, at most AW_SM_TITLE-1 characters (quests/main/seg_box_ok: "Seg box ok") */
void AW_SmReadable(const char *name,char *out,int size);
/* a script file's title row ("#% title: Text" among its first lines) from LINE into OUT; 1 when LINE is one */
int AW_SmTitleLine(const char *line,char *out,int size);
/* the console lines that bring the game to E's start (its checkpoint): "map MAP\n" (m), "dbg loadgame file SAVE\n"
 * (f, when FILE_THERE says the named save is on this disk), "disconnect\naw_main_menu\n" (t), "" (p, in play); 0 when
 * this copy cannot get there itself (s: a character's quick save another run kept; f without its file; p at the
 * title), WHY saying what it needs */
int AW_SmStartLines(const aw_sm_entry_t *e,int in_play,int file_there,char *out,int size,char *why,int why_size);
/* the words of the browser's command after it (dbg scriptmenu WORDS): *CATEGORY a button word (all msq quests tests gym
 * user), *RUNG a number (-1 none), SEARCH the other words (one space between them); the chain's words are the caller's */
void AW_SmArgs(int argc,char **argv,int *category,int *rung,char *search,int size);

/* THE CHAIN (dbg scripts chain FROM TO, the browser's whole main quest): the c rows of the rungs FROM to TO played in
 * order in ONE session, each step started where the one before it ended (no save loaded between them; a rung's bridge,
 * role b, plays on to the place the next rung starts from). A rung ends with its last step: PASS when its steps
 * completed and none takes a shortcut (AW_SmAssisted), INTERVENED when they completed and one does (never counted as
 * a pass), FAILED when a step did not complete; the chain stops at the first rung that fails, and when it is stopped. */
enum {AW_SM_PASS=0,AW_SM_INTERVENED,AW_SM_FAILED,AW_SM_STOPPED};
typedef struct {
    int first,last,at;          /* the catalogue's c rows played (indexes into its steps) and the one running */
    int from,to;                /* their rungs */
    int verdict;                /* the running rung's so far: AW_SM_PASS or AW_SM_INTERVENED */
    long rung_started,started;  /* the running rung's start and the chain's, in whole seconds of the caller's clock */
    int passed,intervened;      /* the rungs ended so far */
    int ended;                  /* 0 running; the chain's end: AW_SM_PASS (every rung ended), AW_SM_FAILED, AW_SM_STOPPED */
} aw_sm_chain_t;
/* the chain of the rungs FROM to TO in CH (FROM -1: the m row's first; TO -1: its last), NOW the caller's clock: 1, or 0
 * with WHY (no chain rows, a rung outside them, FROM over TO, a step whose script the catalogue does not list) */
int AW_SmChainStart(aw_sm_chain_t *ch,const aw_sm_catalogue_t *c,int from,int to,long now,char *why,int why_size);
/* the running step's script (its name under awdbg/, no suffix), NULL when the chain has ended */
const char *AW_SmChainStep(const aw_sm_chain_t *ch,const aw_sm_catalogue_t *c);
/* the running step ended with OUTCOME (AW_SM_PASS it completed, AW_SM_FAILED it did not, STATE the end state's word,
 * AW_SM_STOPPED it was stopped) at NOW: LINE gets the rung's result line when its rung ended ("" while the rung goes on),
 * END the chain's end line when the chain ended (""); 1 the next step runs (ch->at), 0 the chain has ended */
int AW_SmChainEnded(aw_sm_chain_t *ch,const aw_sm_catalogue_t *c,int outcome,const char *state,long now,char *line,
                    int size,char *end,int end_size);
/* the browser's row for the whole main quest, from the m row: E (kind 'c', category MSQ, no rung) starts where the first
 * rung starts and leaves what the last one leaves; its name NAME ("rungs FROM to TO"); 0 when the catalogue has none */
int AW_SmWholeEntry(const aw_sm_catalogue_t *c,aw_sm_entry_t *e,char *name,int size);

#endif
