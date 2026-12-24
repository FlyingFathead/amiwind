/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_EXEC_H
#define AW_EXEC_H
#include "aw_exec_rules.h"
/* The frame-driven step executor (aw_exec.c, CONSOLE-HOST-CHANNEL-FAST-73). Three layers kept apart: the TRANSPORT
 * brings a batch (aw_remote.c: the host's command file; later the in-game one-line form), this EXECUTOR runs its steps
 * on the game's frames, and the GAMEPLAY ACTIONS are the console commands the steps name. */
void AW_ExecInit(void);
void AW_ExecFrame(void);                            /* host.c: every frame, just before the command buffer runs */
/* aw_remote.c: a command file that begins "awbatch " (OVERSIZE: larger than the file limit); 1 when taken as a batch
 * (run or refused, with its line), 0 when it is not one */
int AW_ExecFromFile(const char *text,int oversize);
/* THE SEAM for any other way in (the one-line dbg script to come): an empty batch named ID to give steps with
 * AW_ExecAddStep, then AW_ExecSubmit. One staging batch: a second AW_ExecStage starts it again. */
aw_exec_batch_t *AW_ExecStage(const char *id,const char *source);
int AW_ExecSubmit(aw_exec_batch_t *b);              /* 1 accepted; 0 refused (its line says why) */
void AW_ExecUnknown(const char *name);              /* cmd.c: an unknown command ran */
void AW_ExecHostError(const char *text);            /* host.c Host_Error */
void AW_ExecConsole(const char *text);              /* console.c: every console print */
void AW_ExecSound(const char *name);                /* snd_dma.c S_StartSound (S_StartedHook while a batch runs) */
const char *AW_ExecStateLine(void);                 /* aw_remote.c state.txt "batch" line: "ID STATE K N", or "" */
int AW_ExecStepRunning(void);                       /* 1 while a batch step runs (its replies are asked for) */
int AW_ExecActive(void);                            /* 1 while a batch runs */
/* the macro recorder's repeat (aw_recorder.c): step STEP of B, an assert, looked at now: 1 true, 0 false, -1 unreadable */
int AW_ExecConditionLook(const aw_exec_batch_t *b,int step,char *seen,int size);
int AW_ExecEnded(void);                             /* the running batch's steps ended so far (0: none runs) */
void AW_ExecCancel(const char *why);                /* the running batch stops: its step cancelled, the rest not run */
/* DBG-STUCK-TEST-75 (aw_stucktest.c): the player is stuck: the running step fails with LINE, never retried, and the
 * batch stops whatever its onerror (between steps: an event line, the batch failed) */
void AW_ExecStuck(const char *line);
/* dbgscript (aw_script.c) listens: each step's end line (not-run ones too, and every try of a repeated step: its last
 * line is its result), and the batch's end with its "done" line */
extern void (*AW_ExecStepHook)(const aw_exec_batch_t *b,int step,const char *line);
extern void (*AW_ExecEndHook)(const aw_exec_batch_t *b,int state,const char *line);
/* DBGSCRIPT-SAYS-WHICH-SCRIPT-75: dbgscript is told as each step of a batch starts (each try of it too), before its
 * command runs (the macros the step is in); AW_ExecSay prints a line as the executor prints its own: with the debug
 * text off too, and never seen by a line condition */
extern void (*AW_ExecStartHook)(const aw_exec_batch_t *b,int step);
void AW_ExecSay(const char *text);
/* SCREEN RECORDS (screen73's form, the coordinator 2026-12-11): the screen report's own hook (aw_screen.c
 * aw_screen_logged, one summary line after every report it prints) is pointed at AW_ExecScreenLine while a batch runs
 * and set back to NULL at its end, so each screen change is one trace record of the step running then:
 *   awx1 ID K/N screen t=.. f=.. took=0.000 | SUMMARY | - | -     (K/N while step K runs, 0/N between steps)
 * aw_exec_screen_hook is the ADDRESS of that hook, set at start-up where both files are linked; NULL (a build or a
 * fixture without the screen report): nothing is set and nothing is written. */
extern void (**aw_exec_screen_hook)(const char *summary);
void AW_ExecScreenLine(const char *summary);
/* THE GAME'S STATE A CONDITION READS (aw_exec_rules.h: health ... target), only what a player can see or learn: COND
 * (AW_EXEC_W_*) with ARG (the item, quest, actor or name; "" for none) into *VALUE (the number; dead, alive, hostile,
 * target: 1 or 0) and SEEN (what was there, for the step's line). 1 read; 0 not readable now (no such id, no
 * character, a state this build has no reader for): the step then fails, naming it. Set by AW_ExecValuesInit, which
 * AW_ExecInit calls: the engine's own in aw_exec_values.c, a fixture's in its test. NULL: nothing readable. */
extern int (*aw_exec_value)(int cond,const char *arg,double *value,char *seen,int size);
void AW_ExecValuesInit(void);
/* EVENTS (the coordinator 2026-12-11; aw_exec_rules.h AW_EXEC_EV_*). While a waitfor or sleep step runs (a command,
 * assert, if or end is never interrupted: a change during one is seen at the next waitfor or sleep), the executor
 * looks each frame at which events are present now; one that was not there at the last look has come:
 *   with a handler (a script file's "on EVENT call NAME [WORD ...]", built by AW_ExecHandlerHook): the step is
 *     SUSPENDED, its clock stopped, and the handler's steps run as their own batch (named ID.on-EVENT-R, R its run in
 *     the batch) within what is left of the batch's time; then the step RESUMES where it stopped, its timeout going on
 *     from there, and is judged by its own condition again (a handler that passed never passes it). A handler step
 *     that does not complete fails the suspended step, naming the handler and its step, and stops the batch whatever
 *     its "onerror" (a script stops too, --continue or not).
 *   without one: "event EVENT: no handler" in the trace, and the step goes on as before.
 *   while a handler runs: "event EVENT ignored: handler NAME running" in the trace; never queued.
 * Death is looked at first, then an arrest (when the arrest has a handler, the dialogue it opened is not a second
 * event), then the screens. The lines: "event EVENT: handler NAME" and "resume step K/N: TEXT" on the console and in
 * the trace (state word "event", step K the suspended one), the others in the trace only.
 * aw_exec_events: the events present now, one bit each (1u << AW_EXEC_EV_*); arrest is set once for each new arrest
 * talk. Set by AW_ExecValuesInit (the engine's in aw_exec_values.c, a fixture's in its test). NULL: none looked for. */
extern unsigned (*aw_exec_events)(void);
/* aw_script.c: the handler of EVENT for the running batch B, its steps into H (already named; its origin set by the
 * hook): 1 built (NAME: the handler's macro), 0 none, -1 it could not be built now (NAME: why) */
extern int (*AW_ExecHandlerHook)(const aw_exec_batch_t *b,int event,aw_exec_batch_t *h,char *name,int size);
int AW_ExecHandlerStopped(void);   /* 1: the batch that ended last was stopped by a handler that did not complete */
/* aw_remote.c, for the executor: the state file's screen name, and one append to a file in the remote folder at once
 * (its trace). Declared here, not in aw_remote.h: that header is in the CHIM world stages' keys (basic 19), so a
 * change to it would rebuild the world. */
const char *AW_RemoteScreen(void);
void AW_RemoteAppend(const char *name,const char *data,int len);
void AW_RemotePath(char *out,int size,const char *name);   /* <aw_remote_dir>NAME */
#endif
