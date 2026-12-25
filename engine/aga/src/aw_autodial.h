/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_autodial.h: dbg autodialogue (DBG-AUTODIALOGUE-73; docs/FS-UAE-DEVELOPMENT.md "Talking by script"): a
 * conversation played by script through the dialogue window's own pointer and left button, as a player clicks:
 *   dbg autodialogue [id WORDS ...] guided STEP [STEP ...]   the given topics, links, Choice rows and Goodbye in turn
 *   dbg autodialogue [id WORDS ...] explore                  every topic row the window shows now, in turn
 *   dbg autodialogue [id WORDS ...] branch                   the Choice rows open now, listed (each is its own run)
 *   dbg autodialogue status / stop / report
 * id WORDS: the speaker is reached and talked to first with dbg interact's words (aw_goto_use: a record id [N] or
 * ref REFERENCE, then walk / run / tp / auto); without id a conversation must be open. A STEP is a target's id as
 * the screen report writes it (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): topic:NAME, link:NAME, choice:N,
 * service:NAME, row:NAME or goodbye (a bare word: a topic); a '_' in NAME stands for a space; "=ENTRY" after it: the INFO entry its answer
 * must be. service:NAME (DBG-TRAVEL-SERVICE-75) is a row above the topics (Barter, Travel, ...): its outcome is the
 * service chosen and not refused by the speaker's Service Refusal (AW_DialServed); Travel ends the conversation and
 * its menu opens (dbg travel, aw_scene.c).
 * persuade:ACTION [until N] [max N] (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): ACTION admire, intimidate, taunt, bribe10,
 * bribe100 or bribe1000, the rows of the window's Persuasion page. The step clicks the list's Persuasion entry (when the
 * page is not open yet), then the action's row, try after try, each click the same path as a topic's, and the game's
 * own persuasion (aw_dialwin.c persuade: the roll, the disposition, Fight and Flee, a bribe's gold) decides it; nothing
 * is set. Each try prints one line: its action, success or failure, the disposition before and after, and for a bribe
 * the player's and the speaker's gold before and after. It stops at the goal (until N: the disposition the bar shows
 * at N or more; for taunt at N or less), at the try limit (max N; 1 without a goal, AW_AD_PERSUADE_TRIES with one),
 * when a bribe is more than the player's gold (its row greyed), or when the speaker attacks or the conversation ends,
 * and says which. With a goal only reaching it is OK (else WRONG OUTCOME); without one every such stop is. Then the
 * page's Back is clicked, unless the next step persuades too or the conversation is over.
 * row:NAME (AUTODIAL-NO-SERVICE-ROW-STEP-76): a row of the Training, Spells or Repair page, by its name as the page
 * shows it, the price left off ("Axe" for the row "Axe - 450gp", "Back" for its Back). It is found by that name among
 * the page's rows (the list's bar scrolled as for a topic row), clicked as any target, and before the press the
 * window's own hover (AW_DialHoverRow, the "Dial hover: list row N LABEL" line's) must name that row. The window's own
 * training, spell sale or repair decides it (aw_dialwin.c train, buy_spell, mend: the gold, the trainer's skill, the
 * governing attribute); its outcome is the pick the window recorded (AW_DialPicked): that row, done, and the gold
 * fallen by the row's price; a training also the skill's base exactly one up and AW_AD_TRAIN_HOURS of the game's hours
 * passed, as the original's (OpenMW 0.53 trainingwindow.cpp 194 skillLevelUp, 222-223 rest(2) and advanceTime(2)),
 * both on its line, and a clock that was not running before it (no hours read) is not measured, never a pass. A spell
 * bought or a piece mended also needs the row's price in the speaker's trading gold (OpenMW 0.53 spellbuyingwindow.cpp
 * 191-193, merchantrepair.cpp 165-167: the gold pool plus the price); a spell bought the spell itself among the
 * player's spells after it and not before (spellbuyingwindow.cpp 129, 188); a piece mended the same piece (its record
 * id and the slot of its worn copy, or the kind's plain copies) below its maximum before and at it after
 * (merchantrepair.cpp 60-67, 156-157), the condition in the whole points the page lists. A refusal, a price not the
 * row's, a skill not one up, other hours, the speaker's gold not up by the price, a spell known before or not after, or
 * a piece not mended to its maximum are WRONG OUTCOME with the numbers and the spell's or the piece's id; a field the
 * window did not read is not measured, never a pass. A row it greys (more than the player's gold) is TARGET NOT FOUND,
 * shown but taking no click. Back: the page left, the conversation still open.
 *
 * One step, a frame each: the target read by its id from the window's own report (AW_DialScreen: the rectangles a
 * click tests); the pointer moved to its centre through the mouse's own path (IN_AWMouseEvent); on the next frame the
 * pointer must be there, the target lit under it and the window's layout unchanged since it was read (changed: read
 * again, at most AW_AD_REREADS times); the left button pressed (Key_Event K_MOUSE1), released on the next frame; then
 * what the window asked (AW_DialAsked) must be that target and its answer an INFO entry (the one given, if one was).
 * A topic or service row the list does not draw now (AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: the list draws only its first rows)
 * is looked for as a player does: the list's scroll bar (its target AW_AD_LIST_BAR) clicked at an arrow end, a line a
 * click and the rows read again after each, down to the list's end, then up to its start; TARGET NOT FOUND only when
 * the topic is in none of its rows (or the list still moved after AW_AD_SCROLLS clicks).
 * The first failure ends the run as exactly one of TARGET NOT FOUND, HOVER FAILED, WRONG SELECTION or WRONG OUTCOME
 * (docs/DEBUG_SCREEN_REPORT.md "How a scripted run uses it"), with the expected id, what was lit or asked instead, the
 * layout generation and the pointer. Every step prints its line (the run's trace); the last line is
 * "Autodialogue: done: OK (...)" or "Autodialogue: done: FAILED step K/N ID: KIND: ..." (or STOPPED), the line a batch
 * waits for.
 *
 * COST: nothing while no run is on (the executor's frame tests one pointer, aw_exec.c); a run allocates its record
 * (aw_ad_run_t, kept for report until the next run or New Game) and the window's report (aw_screen_t, freed at the
 * run's end), and reads the window's targets once a frame.
 *
 * The pure rules (aw_autodial_rules.c, with the screen report's id rule of aw_screen_rules.c) are native-tested
 * (tests/aga_autodial_test.c); the glue is aw_autodial.c. Not in quakedef.h's include closure. */
#ifndef AW_AUTODIAL_H
#define AW_AUTODIAL_H

#include "aw_screen.h"

#define AW_AD_STEPS 48            /* steps of one run (explore: the topic rows shown, at most this many) */
#define AW_AD_ARGS 64             /* words of one command */
#define AW_AD_NAME 64             /* a topic's name */
#define AW_AD_WORDS 160           /* id's words for dbg interact */
#define AW_AD_REREADS 3           /* a layout that moves while aimed at is read again this often, then it fails */
#define AW_AD_START_WAIT 5.0      /* seconds for dbg interact to start (a refusal prints its own line) */
#define AW_AD_OPEN_WAIT 300.0     /* seconds the walk and the talk may take */
#define AW_AD_AFTER_TALK 1.0      /* seconds after dbg interact ends for the window to open */
#define AW_AD_OUT 3000            /* one frame's lines */
#define AW_AD_WIN "dialogue"      /* the window's name in the screen report */
#define AW_AD_LIST_BAR "bar:list" /* the topic list's scroll bar in the window's report (aw_dialwin.c AW_DialScreen) */
#define AW_AD_ARROW_IN 1          /* its arrow ends are clicked this many pixels inside the bar's ends (aw_dial_links.c
                                     AW_DialBarClick: an arrow end is a line up or down) */
#define AW_AD_SCROLLS 400         /* clicks on the bar for one step, at most: a list of about 200 rows down and up */
/* the persuasion step (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the six actions in aw_dial.h AW_PERSUADE_* order (admire,
 * intimidate, taunt, bribe10, bribe100, bribe1000), then the page's Back and the list's Persuasion entry */
#define AW_AD_PERSUADE_KINDS 6
#define AW_AD_PERSUADE_BACK 6
#define AW_AD_PERSUADE_ENTRY 7
#define AW_AD_PERSUADE_ROWS 8
#define AW_AD_PERSUADE_TRIES 25   /* the tries of a step with a goal and no max */
#define AW_AD_PERSUADE_MAX 99     /* the most tries a step takes */
/* a row step's training (AUTODIAL-NO-SERVICE-ROW-STEP-76): the game's hours it passes (OpenMW 0.53
 * trainingwindow.cpp 222-223, aw_dialwin.c train AW_RestPass(2,0)) and how far the hours read may be off them: 0.01,
 * 36 seconds of game time. The pick's hours are floats of the whole game time (AW_LedgerGameHours, single precision),
 * whose rounding stays under half of that up to 32768 hours, the first three years and nine months of game time;
 * later the float itself is coarser than this test */
#define AW_AD_TRAIN_HOURS 2
#define AW_AD_HOURS_OFF 0.01

/* the forms */
enum {AW_AD_NONE,AW_AD_GUIDED,AW_AD_EXPLORE,AW_AD_BRANCH,AW_AD_STATUS,AW_AD_STOP,AW_AD_REPORT};
/* how a step or a run ended */
enum {AW_AD_OK,AW_AD_NOT_FOUND,AW_AD_HOVER_FAILED,AW_AD_WRONG_SELECTION,AW_AD_WRONG_OUTCOME,AW_AD_NOT_OPENED,
      AW_AD_STOPPED,AW_AD_RESULTS};
/* entry -1: any answer. A persuasion step: PERSUADE its action + 1 (0: another step), UNTIL its goal (-1 none), TRIES
 * its try limit. ROW 1: a row step (AUTODIAL-NO-SERVICE-ROW-STEP-76), its id "row:" and the name */
typedef struct {char id[AW_SCREEN_ID];long entry;int persuade,until,tries,row;} aw_ad_step_t;
typedef struct {
    int mode;                                  /* AW_AD_GUIDED ... AW_AD_REPORT */
    char words[AW_AD_WORDS];                   /* id's words, "" none */
    int steps;
    aw_ad_step_t step[AW_AD_STEPS];
} aw_ad_args_t;
/* the command's words (the words after "dbg autodialogue"): 1, or 0 with the reason in WHY */
int AW_AdArgs(int argc,char **argv,aw_ad_args_t *a,char *why,int capacity);
/* one step's word as a target id (topic:NAME, link:NAME, choice:N, service:NAME, row:NAME, persuade:ACTION,
 * button:goodbye) and
 * its INFO entry (-1 any): 1, or 0 with the reason in WHY. A persuasion step's until and max are the words after it
 * (AW_AdArgs); here it has neither (one try). */
int AW_AdStep(const char *word,aw_ad_step_t *s,char *why,int capacity);
const char *AW_AdResultName(int result);       /* "OK", "TARGET NOT FOUND", ... */

/* the window's targets: the index of the target with this id in the conversation's part of S, -1 none; the one lit
 * under the pointer, -1 none */
int AW_AdFind(const aw_screen_t *s,const char *id);
int AW_AdLit(const aw_screen_t *s);

/* One persuasion as the window made it (aw_dialwin.c persuade). */
typedef struct {
    int kind,success,hostile;                  /* the action (AW_PERSUADE_* order); the roll's result; the speaker attacks */
    int before,after;                          /* the disposition the window's bar shows, before and after it */
    long gold_before,gold_after;               /* the player's gold */
    long their_before,their_after;             /* the speaker's own gold, -1 unknown */
} aw_ad_persuasion_t;
/* the window's pages a step tells apart (AW_DialPage; AUTODIAL-NO-SERVICE-ROW-STEP-76) */
enum {AW_AD_PAGE_OTHER,AW_AD_PAGE_TOPICS,AW_AD_PAGE_PERSUASION,AW_AD_PAGE_TRAINING,AW_AD_PAGE_SPELLS,AW_AD_PAGE_REPAIR};
/* One row picked on the Training, Spells or Repair page as the window made it (aw_dialwin.c train, buy_spell, mend,
 * and the page's Back): its page, its label as drawn, DONE (trained, bought, mended, the page left) or WHY not, the
 * row's PRICE, the player's gold, a trained skill's base (-1 none) and the game's hours, before and after.
 * AUTODIAL-NO-SERVICE-ROW-STEP-76, read only while a run is on (aw_autodial_frame set; -1 and "" else): the speaker's
 * trading gold (AW_MwscriptMerchantGold) before and after; THING the spell's or the piece's record id; a spell's
 * KNOWN by the player (1, 0) before and after; a piece's SLOT (its worn copy's, -1 the kind's plain copies) and its
 * CONDITION in whole points before and after, and its maximum (the record's health). 64 bytes on the 68k. */
#define AW_AD_THING 40            /* a record id (aw_dial.h aw_dial_ware_t id) */
typedef struct {
    int page,done,back,price;
    char label[AW_AD_NAME],why[AW_AD_NAME];
    long gold_before,gold_after;
    int skill_before,skill_after;
    float hours_before,hours_after;
    long pool_before,pool_after;
    int condition_before,condition_after,condition_max;
    char thing[AW_AD_THING];
    signed char known_before,known_after,slot;
} aw_ad_pick_t;
/* What the engine sees in one frame. */
typedef struct {
    int open;                                  /* a conversation's window is open */
    int input;                                 /* it takes the pointer and the button now (no console, no box over it) */
    int interact;                              /* dbg interact's run goes on */
    const aw_screen_t *screen;                 /* the window's part of the screen report, read this frame (open only) */
    unsigned long mark;                        /* AW_DialScreenMark: moves when the window's texts or targets do */
    int px,py;                                 /* the window's pointer */
    unsigned long asked;                       /* AW_DialAsked: the asks so far */
    int asked_choice;                          /* the last ask's Choice row from 1; 0 a topic */
    long asked_entry;                          /* its answer's INFO entry, -1 none */
    char asked_topic[AW_AD_NAME];              /* the last ask's topic */
    unsigned long served;                      /* AW_DialServed: the service rows chosen so far */
    int served_refused;                        /* the last one kept shut by the speaker's Service Refusal */
    long served_entry;                         /* that refusal's INFO entry, -1 none */
    char served_name[AW_AD_NAME];              /* the last one's label, as its row shows it */
    /* AW_DialPersuaded (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) */
    int disposition;                           /* the speaker's disposition as the window's bar shows it, -1 none */
    long gold;                                 /* the player's gold */
    unsigned long persuaded;                   /* the persuasions made so far */
    aw_ad_persuasion_t persuasion;             /* the last one */
    const char *persuade_label[AW_AD_PERSUADE_ROWS];   /* the persuasion rows' labels as the window draws them
                                                          (AW_DialPersuasionLabel; NULL: the game's English word) */
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
    int page;                                  /* AW_DialPage: the page the window shows (AW_AD_PAGE_*) */
    int hover_row;                             /* AW_DialHoverRow: the list row lit under the pointer, -1 none */
    char hover_label[AW_SCREEN_TEXT];          /* its label */
    unsigned long picked;                      /* AW_DialPicked: the rows picked so far */
    aw_ad_pick_t pick;                         /* the last one */
    double now;                                /* seconds */
} aw_ad_seen_t;
/* what the engine does for the run in that frame */
enum {AW_AD_ACT_NONE,AW_AD_ACT_TALK,AW_AD_ACT_MOVE,AW_AD_ACT_PRESS,AW_AD_ACT_RELEASE};
typedef struct {int kind,dx,dy;} aw_ad_act_t;
/* a step as it went (report) */
typedef struct {
    char id[AW_SCREEN_ID],topic[AW_AD_NAME];   /* a persuasion step: TOPIC why it stopped */
    int result,x,y;
    unsigned long gen;
    long entry;
    int tries,from,to;                         /* a persuasion step: its tries, the disposition before and after them */
} aw_ad_record_t;
typedef struct {
    aw_ad_args_t a;
    int on,phase,at,rereads,talk_seen,waiting,held,result,done;
    double started,phase_at,talk_end;
    unsigned long mark,gen,gen_read,asked_before,served_before;
    int tx,ty;                                 /* the aimed point */
    int scrolling,scroll_dir,scrolls;          /* aimed at the list's bar, not the step's row; 1 down, -1 up, 0 not
                                                  yet; the step's clicks on the bar */
    unsigned long scroll_gen;                  /* the layout's generation when the bar was pressed */
    char aim[AW_SCREEN_ID];                    /* the target the step aims at now: its own id, but a persuasion step's
                                                  Persuasion entry, action row or Back */
    char tag[2*AW_SCREEN_ID+4];                /* the step and that target, as its lines name them */
    int psub,ptries,pfrom,pto;                 /* a persuasion step: its stage, its tries, the disposition at its start
                                                  and the last one seen */
    char pwhy[AW_AD_NAME];                     /* why it stopped */
    unsigned long persuaded_before;
    unsigned long picked_before;               /* a row step: the window's picks at the press */
    aw_screen_target_t want;                   /* the target as read before the move */
    char speaker[AW_AD_NAME];
    aw_ad_record_t rec[AW_AD_STEPS];
    char last[512];                            /* the result line */
} aw_ad_run_t;
/* a run from its words (a guided, explore or branch form) at NOW; its first line into OUT */
void AW_AdStart(aw_ad_run_t *r,const aw_ad_args_t *a,double now,char *out,int capacity);
/* one frame: what to do into ACT, the lines to print into OUT ("" none; each ends in a line end); 1 while the run goes
 * on, 0 at its end (r->result) */
int AW_AdFrame(aw_ad_run_t *r,const aw_ad_seen_t *s,aw_ad_act_t *act,char *out,int capacity);
/* dbg autodialogue stop: the run ends STOPPED (its line into OUT); 1 when the left button is still held by it (the
 * engine releases it) */
int AW_AdStop(aw_ad_run_t *r,char *out,int capacity);
/* dbg autodialogue status and report (R NULL: no run yet) */
void AW_AdStatus(const aw_ad_run_t *r,double now,char *out,int capacity);
void AW_AdReport(const aw_ad_run_t *r,char *out,int capacity);

/* ---- the engine's side ---- */
void AW_AutodialInit(void);                    /* aw_autodial.c: the command and its New Game reset */
extern void (*aw_autodial_frame)(void);        /* aw_exec.c AW_ExecFrame calls it; NULL while no run is on */
/* aw_dialwin.c: the asks so far, and the last one's Choice row (0: a topic), its answer's INFO entry (-1 none) and
 * its topic's name (TOPIC "" none) */
unsigned long AW_DialAsked(int *choice_row,long *entry,char *topic,int capacity);
/* aw_dialwin.c (DBG-TRAVEL-SERVICE-75): the service rows chosen so far, the last one's label, whether the speaker's
 * Service Refusal kept it shut and that answer's INFO entry (-1 none) */
unsigned long AW_DialServed(char *name,int capacity,int *refused,long *entry);
/* aw_dialwin.c (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the persuasions made so far and the last one into P, the disposition
 * the window's bar shows now (-1: no conversation, or the speaker is no person) and the player's gold now. Nothing is
 * persuaded through it. */
unsigned long AW_DialPersuaded(aw_ad_persuasion_t *p,int *disposition,long *gold);
/* aw_dialwin.c: the label the window draws for the persuasion row ROW (0..5 the actions, AW_AD_PERSUADE_BACK the
 * page's Back, AW_AD_PERSUADE_ENTRY the list's Persuasion entry), from the game's words */
const char *AW_DialPersuasionLabel(int row);
/* aw_dialwin.c (AUTODIAL-NO-SERVICE-ROW-STEP-76): the rows picked on the Training, Spells and Repair pages so far and
 * the last one into P; the page shown now (AW_AD_PAGE_*); the list row lit under the pointer now as hover_find finds
 * it (its index, its label into LABEL; -1 none), the one the "Dial hover: list row" line names. Nothing is picked
 * through them. */
unsigned long AW_DialPicked(aw_ad_pick_t *p);
int AW_DialPage(void);
int AW_DialHoverRow(char *label,int capacity);

#endif
