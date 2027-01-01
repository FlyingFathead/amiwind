/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_EXEC_RULES_H
#define AW_EXEC_RULES_H
/* The step executor's rules (CONSOLE-HOST-CHANNEL-FAST-73): what a step is, how a batch's text is read and checked,
 * the state words, the result and trace lines. No engine state here: aw_exec.c runs the steps on the frames, and the
 * native fixture tests/aga_exec_test.c runs these rules on the host.
 *
 * ONE STEP LANGUAGE, TWO WAYS IN. A step is one line: a console command as typed ("dbg tp vivec"), or one of the
 * executor's own words, "sleep SECONDS" (a timed wait: Quake's own "wait" is one frame and keeps that meaning) and
 * "waitfor CONDITION ... [timeout SECONDS]". The host's command file brings a whole batch (AW_ExecParseBatch); the
 * in-game one-line form that comes later (dbg script) splits its line at '|' (or '>>') and hands each piece to
 * AW_ExecAddStep, the same call. So '|' and '>>' are refused inside a step, and so is ';' outside quotes (Quake's
 * command separator and the original's comment mark): a step is exactly one command. */
#define AW_EXEC_MAX_STEPS 64
#define AW_EXEC_STEP_TEXT 255          /* one step, as one console line */
#define AW_EXEC_POOL 4096              /* the steps' text of one batch: the command file's size (aw_remote.c) */
#define AW_EXEC_ID 32                  /* a batch name: 1 to 31 of A-Z a-z 0-9 _ - . */
#define AW_EXEC_WAIT_DEFAULT 60.0      /* a waitfor without its own timeout */
#define AW_EXEC_WAIT_MAX 3600.0        /* the longest sleep, waitfor timeout, batch timeout or hang limit */
#define AW_EXEC_BATCH_DEFAULT 600.0    /* a batch without its own timeout */
#define AW_EXEC_HANG_DEFAULT 120.0     /* no frame, or a command step without its end, for this long: a hang */

/* "assert CONDITION" (DBG-SCRIPT-LOADFILE-73): a waitfor's condition looked at once, in the frame the step starts; true
 * = completed, false = failed ("assert failed: ..."); it takes no timeout */
/* CONDITIONS (the maintainer's "not just dumb execution", 2026-12-11): "if CONDITION" (looked at once, like assert),
 * "else", "end" (or "endif": a session script's batch block itself ends at a bare "end"). A false if goes on after its
 * else (or its end); an else reached from the then-part goes on after its end. The steps passed over end "skipped",
 * each with its own line. Blocks nest up to AW_EXEC_DEPTH and close within their batch (a script's part never cuts
 * one); the decision is the if step's detail: the branch taken and what was seen. */
/* REPEATS (the coordinator 2026-12-11): "retry N STEP" runs one step up to N times in all until it completes (a try
 * that does not complete writes its own end line, and the step starts again in the next frame); "until CONDITION
 * [tries N]" ... "end" runs its steps, then looks at the condition at its end: true ends the block, false runs the
 * steps again, up to N tries in all (10 when not given), and then fails naming the condition and what was seen. From
 * the second try on, a step's lines read "try T/N: TEXT". One repeat at a time: no until inside an until, no retry
 * inside an until, no retry of a retry, an until or a block word. */
enum {AW_EXEC_CMD,AW_EXEC_SLEEP,AW_EXEC_WAITFOR,AW_EXEC_ASSERT,AW_EXEC_IF,AW_EXEC_ELSE,AW_EXEC_END,AW_EXEC_UNTIL};
#define AW_EXEC_DEPTH 8
#define AW_EXEC_TRIES_MAX 99
#define AW_EXEC_TRIES_DEFAULT 10
/* THE GAME'S STATE (the coordinator 2026-12-11; only what a player can see or learn): "health OP N", "magicka OP N",
 * "fatigue OP N" (the player's current; "N%" compares it in percent of the player's own maximum), "bounty OP N",
 * "item ID OP N" (the player's count), "journal QUEST OP N" (the quest's stage), "skill NAME OP N" and "attribute NAME OP N" (the player's, as the stats window shows them: the
 * macro recorder's repeat until a target, GAME-RECORDER-61; NAME as the window writes it, case, spaces, '-' and '_'
 * not counted: "skill light armor >= 30", "attribute strength > 50"), OP one of < <= = != >= >; "dead ID" and "alive
 * ID" (an actor by its record id), "hostile" (someone fights the player), "target NAME" (the actor under the
 * crosshair, its name contains NAME), "focus ID" or "focus ref N" (DBG-INTERACT-FIND-LADDER-75: the use key would take
 * that record's copy, or that one placement, now, in its own order, and nothing holds the key back; aw_interact.h
 * AW_InteractFocusIs; "target" reads only a person's name and takes no thing, door or held key into account). The
 * engine reads them through aw_exec_value (aw_exec.h); a state this build cannot read fails the step, never counts as
 * false. The number conditions run from HEALTH to ATTRIBUTE. */
enum {AW_EXEC_W_NONE,AW_EXEC_W_LOADED,AW_EXEC_W_MAP,AW_EXEC_W_SCREEN,AW_EXEC_W_LINE,AW_EXEC_W_CLOCK,
      AW_EXEC_W_HEALTH,AW_EXEC_W_MAGICKA,AW_EXEC_W_FATIGUE,AW_EXEC_W_BOUNTY,AW_EXEC_W_ITEM,AW_EXEC_W_JOURNAL,
      AW_EXEC_W_SKILL,AW_EXEC_W_ATTRIBUTE,
      AW_EXEC_W_DEAD,AW_EXEC_W_ALIVE,AW_EXEC_W_HOSTILE,AW_EXEC_W_TARGET,AW_EXEC_W_FOCUS,AW_EXEC_CONDS};
enum {AW_EXEC_OP_NONE,AW_EXEC_OP_LT,AW_EXEC_OP_LE,AW_EXEC_OP_EQ,AW_EXEC_OP_NE,AW_EXEC_OP_GE,AW_EXEC_OP_GT};
/* The states of a batch and of each step. A step: submitted (in a batch not yet run), running, then one end: completed,
 * failed (an unknown command, a Host_Error during it), timed-out (a waitfor that never came true while frames went on;
 * a step running when the batch's own time ran out), hang (no frame, or a command step without its end, for the hang
 * limit, both in emulated time), cancelled, not-run (after a stop). A batch: accepted, then its end state, or refused. */
enum {AW_EXEC_SUBMITTED,AW_EXEC_ACCEPTED,AW_EXEC_RUNNING,AW_EXEC_COMPLETED,AW_EXEC_FAILED,AW_EXEC_CANCELLED,
      AW_EXEC_TIMED_OUT,AW_EXEC_HANG,AW_EXEC_NOT_RUN,
      AW_EXEC_SKIPPED,                 /* a step in the branch an if did not take: not a failure */
      AW_EXEC_REFUSED,
      AW_EXEC_SCREEN,                  /* not a state: the word of a screen record in the trace (aw_exec.h) */
      AW_EXEC_EVENT,                   /* not a state: the word of an event's line in the trace (aw_exec.h EVENTS) */
      AW_EXEC_STATES};
/* EVENTS (the coordinator 2026-12-11): what a script file's "on EVENT call NAME [WORD ...]" answers. A message box, the
 * level-up box or the dialogue window opening, the player's death, and a guard's arrest talk (the dialogue it opens is
 * the arrest's). aw_exec.h EVENTS: when they are looked for and what a handler does. */
enum {AW_EXEC_EV_MESSAGEBOX,AW_EXEC_EV_LEVELUP,AW_EXEC_EV_DIALOGUE,AW_EXEC_EV_DEATH,AW_EXEC_EV_ARREST,AW_EXEC_EVENTS};
const char *AW_ExecEventName(int event);
int AW_ExecEventFind(const char *name);   /* the event's number; -1 when NAME is not one */

typedef struct {
    unsigned char kind,cond,state;
    unsigned short text;               /* the step's whole text in the pool */
    unsigned short arg;                /* waitfor map, screen, line: the condition's word or text in the pool ("%" for a
                                        * bar read in percent) */
    int minute;                        /* waitfor clock: the minute of the day */
    double seconds;                    /* sleep: its length; waitfor: its timeout */
    double started,took;               /* emulated time (the host's realtime) at its start, and its length */
    long frame;                        /* the host frame it started on */
    int line;                          /* a script file's step: its line in the file (0: not from a file) */
    short jump;                        /* if: the step after its else, or its end, when false; else and until: their end;
                                        * the end of an until: its until */
    unsigned char tries,tried;         /* retry and until: the most tries; the tries so far (every step: its runs) */
    unsigned char repeat;              /* a step inside an until (its end too): the until's index + 1; 0: none */
    unsigned char op;                  /* a number condition: its comparison (AW_EXEC_OP_*) */
    float number;                      /* ... and the number it compares with */
} aw_exec_step_t;

#define AW_EXEC_FRAME_MAX 8            /* the most command steps one frame may run (a batch's "frame N") */
typedef struct {
    char id[AW_EXEC_ID];
    char source[12];                   /* "file": the host's command file; "script": dbgscript */
    char origin[64];                   /* a script file's name ("" otherwise): its steps' lines are reported as NAME:LINE */
    int count,on_error_continue;
    int per_frame;                     /* command steps one frame may run: header "frame N", 1 (the default) to 8 */
    double timeout,hang;
    aw_exec_step_t steps[AW_EXEC_MAX_STEPS];
    char pool[AW_EXEC_POOL];
    int used;
    int depth;                         /* blocks open while the steps are added (0 when the batch is whole) */
    unsigned char open[AW_EXEC_DEPTH]; /* their if (or else) steps, outermost first */
} aw_exec_batch_t;

/* 1 when a command file's text is a batch: its first line begins "awbatch " */
int AW_ExecIsBatch(const char *text);
/* An empty batch named ID (a bad name is checked by AW_ExecParseBatch), from SOURCE. */
void AW_ExecBatchInit(aw_exec_batch_t *b,const char *id,const char *source);
/* One step's text into B (the seam both ways in share). 1 added; 0 refused with the reason in WHY. */
int AW_ExecAddStep(aw_exec_batch_t *b,const char *line,char *why,int size);
/* 1 when a block of B is still open (WHY names its step): such a batch is refused whole */
int AW_ExecBlockOpen(const aw_exec_batch_t *b,char *why,int size);
/* The command file's text: "awbatch begin ID steps N [onerror stop|continue] [timeout S] [hang S]", the steps one a
 * line (blank lines and lines starting "//" left out), "awbatch end ID". OVERSIZE: the file was larger than the command
 * file's limit (refused whole, never cut). 1 a whole batch; 0 refused (B's id set when the header named one). */
int AW_ExecParseBatch(const char *text,int oversize,aw_exec_batch_t *b,char *why,int size);
const char *AW_ExecStepText(const aw_exec_batch_t *b,int step);   /* step 0..count-1 */
const char *AW_ExecStepArg(const aw_exec_batch_t *b,int step);
const char *AW_ExecStateName(int state);
const char *AW_ExecCondName(int cond);
const char *AW_ExecOpName(int op);                  /* "<", "<=", "=", "!=", ">=", ">" */
/* VALUE compared with NUMBER by OP: 1 true, 0 false */
int AW_ExecCompare(double value,int op,double number);
/* "12", "0.5": a plain decimal number of up to 9 digits (no sign, no exponent); 1 when WORD is one */
int AW_ExecNumber(const char *word,double *out);
/* SECONDS as "12.345" (three decimals, never negative), without the C library's float formatting (ENGINE-FPU-UNIMPL-31) */
const char *AW_ExecSeconds(char *out,int size,double seconds);
/* The game clock reached TARGET (minutes of the day) between PREVIOUS (exclusive; -1: the first look) and NOW
 * (inclusive), across midnight too. */
int AW_ExecClockPassed(int previous,int now,int target);
/* The batch's end state from its steps: cancelled, hang, timed-out, failed, completed, in that order. */
int AW_ExecBatchState(const aw_exec_batch_t *b);
/* "12 completed, 1 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run" */
void AW_ExecCounts(const aw_exec_batch_t *b,char *out,int size);
/* One trace line (with its line end):
 *   awx1 ID K/N STATE t=EMULATED f=FRAME took=SECONDS | TEXT | DETAIL | SOUNDS
 * STEP 1..N a step (TEXT its text), 0 the batch itself (TEXT the header or "awbatch end ID"); DETAIL "-" when empty;
 * SOUNDS the sound names the engine started during the step, comma-separated, on its end line ("-": none, or not a
 * step's end). Any '|' or control character in DETAIL or SOUNDS is turned into a space. */
void AW_ExecTraceLine(char *out,int size,const aw_exec_batch_t *b,int step,int state,double now,long frame,double took,
                      const char *text,const char *detail,const char *sounds);
/* NAME added to the comma-separated LIST (of SIZE bytes, LEN used) once; 0 when it no longer fits */
int AW_ExecSoundAdd(char *list,int size,int *len,const char *name);
#endif
