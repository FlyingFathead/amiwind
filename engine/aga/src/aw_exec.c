/* SPDX-License-Identifier: GPL-2.0-or-later
 * The frame-driven step executor (CONSOLE-HOST-CHANNEL-FAST-73; aw_exec.h). A batch of steps (aw_exec_rules.h) runs
 * on the game's frames, never on a host's sleep: AW_ExecFrame, just before the command buffer runs (host.c), starts
 * the next step or judges the one running.
 *   A COMMAND STEP goes into the command buffer at its front, followed by this file's end marker ("aw_batch end-step
 *   N"), so it runs in this frame's command pass the way a typed line runs; everything it puts in the buffer itself
 *   (an alias, exec, a dbg word's handler, a map) runs before the marker. The marker ends the step: completed, or
 *   failed when an unknown command (cmd.c, aw_console.c) or a Host_Error (host.c) came between.
 *   SEVERAL COMMAND STEPS A FRAME, when the batch asks for it (its first line's "frame N", 2 to 8; 1, the default, is
 *   one step a frame): a command step's marker starts the next step at once, in the same command pass, when that step
 *   is a command too; at most N steps a frame, and only while nothing else waits in the command
 *   buffer (text a command added runs first, the next step then in the next frame, as before), the game is in play on
 *   the game screen and the map and scene are those of the frame's first step (a place change or a window ends the
 *   frame's run). Everything else (a sleep, a waitfor, an if, an assert, a repeat's next try, the batch's end) starts
 *   in the next frame. Each step keeps its own lines. (Session acc6, 2026-12-11: one step a frame made a 60-step batch
 *   take 60 frames, 82 ms each, against 365 ms for the same 60 lines in one command file.)
 *   SLEEP S ends after S seconds of emulated time (the host's realtime).
 *   WAITFOR judges its condition every frame: completed when true; timed-out when its time ran out while frames went on.
 *   HANG: a frame that came after the hang limit of emulated time, or a command step whose marker did not come within
 *   it while frames went on. Emulated time, so a warp run, whose frames come faster, never trips it.
 * On a failed, timed-out or hung step the batch stops (the rest not-run) unless it was sent with "onerror continue";
 * a batch out of its own time ends timed-out. Nothing is ever run twice: a batch whose name already ran is refused.
 * EVENTS (aw_exec.h): a message box, the level-up box, the dialogue, the player's death or an arrest that comes while
 * a waitfor or sleep runs suspends that step while a script's handler for it runs, then the step resumes.
 *
 * WHAT IT WRITES. On the console (and so console.log): "batch ID accepted: ...", one line per step ("batch ID step
 * K/N STATE in T s: TEXT (detail)"), "batch ID done: STATE (counts) in T s"; never as notify lines over the picture.
 * With the remote console on, every line also goes to <aw_remote_dir>exec-trace.txt at once (the console log collects
 * for half a second): a running line when a step starts and its end line, so after a crash the file shows the last step
 * that started and the last that ended (the format: aw_exec_rules.h AW_ExecTraceLine). The file is HELD OPEN for the
 * batch: opened once when it is accepted (one seek to the end), each line one unbuffered write (dos Write() on the
 * Amiga, which hands it to the folder's handler at once), closed at the batch's end; a refusal outside a batch is one
 * append. (Session acc3, 2026-12-11: an open, seek, write and close for each of a step's two lines made a 60-step batch
 * take 160 ms a frame against the scene's 32-53 ms.)
 * The state file's "batch" line says "ID STATE K N" (K steps ended of N). */
#include "quakedef.h"
#include "aw_exec.h"
#include "aw_remote.h"
#include "aw_clock.h"
#include "aw_fight.h"
#include "aw_autodial.h"
#ifdef AMIGA
#include <proto/dos.h>
#endif
int AW_SceneInPlay(void);             /* aw_scene.c: in play at a good spot, no load in flight, no recovery */
int AW_SaveLoadPending(void);          /* aw_save.c: a saved game's load waits for its map */
const char *AW_SceneName(void);        /* aw_scene.c: the scene the player stands in */
extern sizebuf_t cmd_text;             /* cmd.c: the command buffer */
extern int con_notify_quiet;           /* console.c */
extern int con_asked_reply;            /* console.c: > 0 while a reply a script asked for prints (the debug text switch) */
extern int (*aw_exec_step_running)(void);   /* console.c: the debug text switch asks whether a batch step runs */
extern void (*S_StartedHook)(const char *name);   /* snd_dma.c: every sound started, while a batch runs */
#define SETTLE_SECONDS 1.0             /* waitfor loaded: in play this long ... */
#define SETTLE_FRAMES 5                /* ... and for this many frames */
#define RECENT 16

static aw_exec_batch_t run,staged;     /* the batch running or the last one; the one being made */
static int active,current=-1,ended,last_state=AW_EXEC_SUBMITTED;
static int end_as;                     /* the batch's own end (cancelled, timed out) over its steps' states; 0 none */
static int marker,step_failed,printing,clock_prev,settle_frames;
static int jump_to=-1;                 /* the step an if or else goes on at (-1: the next) */
static int again;                      /* a retry step starts again in the next frame */
static int at_once;                    /* the step before ended in the frame it started (LINE CONDITIONS) */
static int frame_steps;                /* steps started in this frame */
static unsigned batch_ends;            /* batch_end calls so far (a handler's end included) */
static char frame_place[96];           /* the map and scene when this frame's first step started */
static char step_why[160],state_line[96];
/* LINE CONDITIONS (waitfor, assert, if and until line TEXT): true when TEXT was printed on the console (the executor's
 * own lines left out) while the step before ran or while this one runs, so the reply of the command just before it
 * counts however much that command printed after it. No copy of the console is kept: each print is matched as it comes
 * against the texts the batch's line conditions name (each text once, at most 64), and each text keeps two bits,
 * printed in the running step's time and printed in the step before's. A text split over two prints is found through
 * the unfinished line's last bytes (a text never holds a newline: the step parser refuses control characters).
 * Until v0.0.74-dev2 the newest 2,047 bytes of each step's text were kept and searched instead. On 2026-12-14 `dbg aw
 * hors` printed "Created Hors: ..." and then, in the same step, the new game's map load printed 20 lines, 2,102 bytes
 * (the heap, memory and loading-step lines, all in one frame of 4.19 s), and the next step's waitfor never saw the
 * reply (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74); the stats gym's entry line went the same way after 2,191 bytes
 * (EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73). A step that was true at once (a waitfor already true, an assert, an if, else,
 * until or end, ended in the frame it started) took no time of its own, so it does not cut the look back: what it could
 * see, the step after it sees too, until a command, a sleep or a wait of a frame or more has run. Without that a second
 * look at the same reply failed whenever the first was true at once (DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75).
 * The macro recorder's until (AW_ExecConditionLook with a batch of its own) has
 * one text more, slot 0, matched from its first look and kept while it is looked at. */
#define LINE_NOW 1                     /* printed while the running step runs */
#define LINE_PREV 2                    /* printed while the step before it ran */
#define LINE_TEXTS (AW_EXEC_MAX_STEPS+1)
static signed char line_step[LINE_TEXTS];        /* text K (1..lines): the argument of this step of the running batch */
static unsigned char line_seen[LINE_TEXTS];      /* LINE_NOW, LINE_PREV for each text (0: the recorder's) */
static int lines,line_max,tail_len,extra_looked; /* texts; the longest; the unfinished line's bytes kept; a look came */
static char line_extra[AW_EXEC_STEP_TEXT+1];     /* the recorder's text ("": none) */
static char line_tail[AW_EXEC_STEP_TEXT+1];      /* the unfinished line's last line_max-1 bytes */
static char sounds[200];static int sounds_len,sounds_more;   /* the sound names started during the running step */
/* EVENTS (aw_exec.h): the events present at the last look, a handler running, and the batch whose step waits for it */
unsigned (*aw_exec_events)(void);
/* DBG-FIGHTALLHOSTILES-73: the debug fight controller and autoheal (aw_fight.c) take their frame here; NULL while
 * neither is on (and in the fixtures) */
void (*aw_fight_frame)(void);
/* ROUTE-WALK-DEBUG-ASSIST-77: dbg smite (aw_smite.c) takes its frame just before them, so one who fights the player
 * within its radius is dead before a fight picks it; NULL while it is off (and in the fixtures) */
void (*aw_smite_frame)(void);
/* DBG-AUTODIALOGUE-73: dbg autodialogue's run (aw_autodial.c) takes its frame beside them; NULL while no run is on */
void (*aw_autodial_frame)(void);
/* DBG-INTERACT-FIND-LADDER-75: the player's own magic used for a dbg interact run (aw_ownmagic.c), beside them: its
 * windows are opened here, between two frames; NULL while none is used */
void (*aw_ownmagic_frame)(void);
/* DBG-MENUSPEED-75: dbg menudelay's queue of scripted input (aw_menudelay.c) gives its inputs first; NULL while nothing
 * waits. Its held seconds (only growing; NULL in the fixtures without it): while scripted input waits for the delay, the
 * running step's clock and the batch's stand still, as for a handler (handler_end), so no waitfor and no batch timeout
 * runs out because of the delay. */
void (*aw_menudelay_frame)(void);
void (*aw_keycombo_frame)(void);   /* aw_keycombo.c: set only while dbg sendkeycombo holds a key */
void (*aw_playstate_frame)(void);  /* aw_playstate.c: set only while the readout of dbg playstate is on */
double (*aw_menudelay_held)(void);
static double menudelay_seen;
/* OPENING-PLAYED-FROM-RESTART-75: dbg charactermenu's step (aw_charmenu.c) looks at its window and presses its next key
 * here; NULL while no step waits */
void (*aw_charmenu_frame)(void);
/* TOOLKIT-LIVE-TEST-VIEW-73: dbg watchpace (aw_watchpace.c), 1 while the view turns at a player's rate or scripted input
 * waits (a reading pause): no step starts until it ends, so a command after a turn or a press comes after it, as a
 * player's would; a running step goes on being judged, its clock standing still by the held seconds above. NULL while
 * the watch pace is off (the default, and in the fixtures without it) */
int (*aw_watchpace_hold)(void);
/* DBG-STUCK-TEST-75: dbg stucktest (aw_stucktest.c), 1 while its test runs: no step starts until it ends, so the step
 * after "dbg stucktest now" comes after the verdict and none starts while the test holds the keys; a running step goes
 * on being judged, its clock standing still by the held seconds above. NULL while no test runs */
int (*aw_stucktest_hold)(void);
int (*AW_ExecHandlerHook)(const aw_exec_batch_t *b,int event,aw_exec_batch_t *h,char *name,int size);
static unsigned events_prev;
static int handling,handler_runs,handler_stopped;
/* THE HELD STEP'S LINES WHILE ITS HANDLER RUNS: a print that is not the reply of one of the handler's own command steps
 * (the game's, a controller's from its frame, a command's later result) is matched against the held batch's texts too,
 * so the waitfor the handler interrupted sees it when it resumes; the handler's own replies stay the handler's. Until
 * v0.0.75-dev3 nothing printed during a handler reached the held step: on 2026-12-18 a fight's result and place lines,
 * printed by its controller in the frames a death's message box handler took, never ended the waitfor for them
 * (DBGSCRIPT-WAITFOR-LINE-LOST-IN-HANDLER-75). */
static struct {
    aw_exec_batch_t run;
    int current,ended,jump_to,again,end_as,clock_prev,tail_len,sounds_len,sounds_more;
    int lines,line_max;                /* the held batch's texts (LINE CONDITIONS) */
    double started,paused;             /* the batch's start; when its step was suspended */
    signed char line_step[LINE_TEXTS];
    unsigned char line_seen[LINE_TEXTS];
    char line_tail[AW_EXEC_STEP_TEXT+1],sounds[200],name[64];
} held;
/* LINE CONDITIONS (above): text I, the running batch's texts, the text of a line condition seen or not */
static const char *line_text(int i){return i?AW_ExecStepArg(&run,line_step[i]):line_extra;}
static void lines_watch(void)          /* the running batch's texts, each once: a batch accepted, a handler's start or end */
{
    int i,k,n;const char *a;
    lines=0;line_max=(int)strlen(line_extra);
    for(i=0;i<run.count;i++){
        if(run.steps[i].cond!=AW_EXEC_W_LINE)continue;
        a=AW_ExecStepArg(&run,i);
        for(k=1;k<=lines && strcmp(line_text(k),a);k++);
        if(k<=lines)continue;
        line_step[++lines]=(signed char)i;
        if((n=(int)strlen(a))>line_max)line_max=n;
    }
}
static void line_extra_watch(const char *arg)   /* the recorder's text, from its first look on */
{
    int n;
    extra_looked=1;
    if(!strcmp(line_extra,arg))return;
    snprintf(line_extra,sizeof(line_extra),"%s",arg);
    line_seen[0]=0;held.line_seen[0]=0;
    if((n=(int)strlen(line_extra))>line_max)line_max=n;
    if(n>held.line_max)held.line_max=n;
}
static int line_found(const char *arg)
{
    int i;
    for(i=1;i<=lines;i++)if(!strcmp(line_text(i),arg))return line_seen[i]!=0;
    return line_extra[0] && !strcmp(line_extra,arg) && line_seen[0];
}
/* THE TRACE FOLLOWS THE BATCH: written when the channel (aw_remote) was on as the batch was accepted, to its end, even
 * after a step switched the channel off (the channel benchmark's off window); never for a batch accepted with it off
 * (no remote folder there: a normal game never calls a file for it) */
static int trace_on;
#ifdef AMIGA
static BPTR trace_fh;                  /* exec-trace.txt while a batch runs (0: not open, each line one append) */
#else
static FILE *trace_fh;
#endif
static void trace_open(void)
{
    char path[MAX_OSPATH];
    AW_RemotePath(path,sizeof(path),"exec-trace.txt");
#ifdef AMIGA
    trace_fh=Open((STRPTR)path,MODE_READWRITE);   /* the file as it is, or a new one */
    if(trace_fh && Seek(trace_fh,0,OFFSET_END)<0){Close(trace_fh);trace_fh=0;}
#else
    trace_fh=fopen(path,"ab");
    if(trace_fh)setvbuf(trace_fh,NULL,_IONBF,0);
#endif
}
static void trace_close(void)
{
    if(!trace_fh)return;
#ifdef AMIGA
    Close(trace_fh);
#else
    fclose(trace_fh);
#endif
    trace_fh=0;
}
static int trace_write(const char *line,int len)   /* 0: not written (the line goes as an append, the handle is closed) */
{
#ifdef AMIGA
    if(Write(trace_fh,(APTR)line,len)==len)return 1;
#else
    if((int)fwrite(line,1,(size_t)len,trace_fh)==len)return 1;
#endif
    trace_close();
    return 0;
}
void (**aw_exec_screen_hook)(const char *summary);   /* aw_exec.h SCREEN RECORDS */
int (*aw_exec_value)(int cond,const char *arg,double *value,char *seen,int size);   /* aw_exec.h */
/* aw_script.c (dbgscript) listens: each step's end line, and the batch's end (its state and its "done" line) */
void (*AW_ExecStepHook)(const aw_exec_batch_t *b,int step,const char *line);
void (*AW_ExecEndHook)(const aw_exec_batch_t *b,int state,const char *line);
void (*AW_ExecStartHook)(const aw_exec_batch_t *b,int step);   /* dbgscript's macro names (aw_exec.h) */
static double batch_started,last_frame,settle_since;
static char recent[RECENT][AW_EXEC_ID];static int recent_state[RECENT],recent_next;

static int running(void){return active && current>=0 && current<run.count && run.steps[current].state==AW_EXEC_RUNNING;}

/* step I's text as its lines show it: "try T/N: TEXT" from a repeat's second try on (a retry: the step's own tries; a
 * step inside an until, its end too: the until's) */
static const char *shown(int i,char *out,int size)
{
    const aw_exec_step_t *s=&run.steps[i],*u=s->repeat?&run.steps[s->repeat-1]:NULL;
    int t=s->tries?s->tried:u?u->tried:1,n=s->tries?s->tries:u?u->tries:1;
    if(t<=1)snprintf(out,size,"%s",AW_ExecStepText(&run,i));   /* always into OUT: callers use it after */
    else snprintf(out,size,"try %d/%d: %s",t,n,AW_ExecStepText(&run,i));
    return out;
}

static void quiet(const char *text)
{
    printing=1;con_notify_quiet=1;con_asked_reply++;   /* the executor's own lines print with the debug text off */
    Con_Printf("%s",text);
    con_asked_reply--;con_notify_quiet=0;printing=0;
}
void AW_ExecSay(const char *text){if(text)quiet(text);}   /* aw_exec.h: dbgscript's lines, as the executor's own */

static void trace_sounds(const aw_exec_batch_t *b,int step,int state,double took,const char *text,const char *detail,
                         const char *heard)
{
    char line[1200];   /* a screen record's summary is up to 900 bytes */
    if((b==&run && active)?!trace_on:!AW_RemoteLogging())return;   /* a refused one: the channel as it is now */
    AW_ExecTraceLine(line,sizeof(line),b,step,state,realtime,(long)host_framecount,took,text,detail,heard);
    if(b==&run && active && trace_fh && trace_write(line,(int)strlen(line)))return;
    AW_RemoteAppend("exec-trace.txt",line,(int)strlen(line));
}
static void trace(const aw_exec_batch_t *b,int step,int state,double took,const char *text,const char *detail)
{
    trace_sounds(b,step,state,took,text,detail,NULL);
}

static void refuse(const aw_exec_batch_t *b,const char *why)
{
    char text[400],head[64];
    snprintf(text,sizeof(text),"batch %s refused: %s\n",b->id[0]?b->id:"?",why);
    quiet(text);
    snprintf(head,sizeof(head),"awbatch begin %s",b->id[0]?b->id:"?");
    trace(b,0,AW_EXEC_REFUSED,0,head,why);
}

static int recent_find(const char *id)
{
    int i;
    for(i=0;i<RECENT;i++)if(recent[i][0] && !strcmp(recent[i],id))return i;
    return -1;
}

static void not_run_rest(void)   /* the steps that never started: each its not-run line */
{
    int i;char text[400];
    for(i=0;i<run.count;i++)if(run.steps[i].state==AW_EXEC_SUBMITTED){
        run.steps[i].state=AW_EXEC_NOT_RUN;
        snprintf(text,sizeof(text),"batch %s step %d/%d not-run: %s\n",run.id,i+1,run.count,AW_ExecStepText(&run,i));
        quiet(text);
        if(AW_ExecStepHook)AW_ExecStepHook(&run,i,text);
        trace(&run,i+1,AW_EXEC_NOT_RUN,0,AW_ExecStepText(&run,i),NULL);
    }
}

static void handler_end(void);
static void batch_end(void)
{
    int state;char counts[160],t[24],text[400],head[48];
    batch_ends++;   /* a marker's chain never goes on into another batch (chain) */
    if(handling){handler_end();return;}   /* a handler's batch: the batch that waited goes on (aw_exec.h EVENTS) */
    not_run_rest();
    state=end_as?end_as:AW_ExecBatchState(&run);
    AW_ExecCounts(&run,counts,sizeof(counts));
    snprintf(text,sizeof(text),"batch %s done: %s (%s) in %s s\n",run.id,AW_ExecStateName(state),counts,
             AW_ExecSeconds(t,sizeof(t),realtime-batch_started));
    quiet(text);
    snprintf(head,sizeof(head),"awbatch end %s",run.id);
    trace(&run,0,state,realtime-batch_started,head,counts);
    trace_close();
    if(aw_exec_screen_hook)*aw_exec_screen_hook=NULL;
    active=0;last_state=state;ended=run.count;S_StartedHook=NULL;
    snprintf(recent[recent_next],AW_EXEC_ID,"%s",run.id);recent_state[recent_next]=state;
    recent_next=(recent_next+1)%RECENT;
    if(AW_ExecEndHook)AW_ExecEndHook(&run,state,text);   /* dbgscript: the next part of its file, or its end */
}

/* the running step ends in STATE; the batch stops after a failure unless it goes on on errors */
static void step_end(int state,const char *detail)
{
    aw_exec_step_t *s=&run.steps[current];char t[24],text[600],at[96],show[AW_EXEC_STEP_TEXT+24];
    int retry=state!=AW_EXEC_COMPLETED && state!=AW_EXEC_CANCELLED && s->tries && s->tried<s->tries && !end_as &&
              !handler_stopped;
    s->state=state;s->took=realtime-s->started;if(s->took<0)s->took=0;
    if(!retry)ended++;
    at[0]=0;   /* a script file's step: where it is written */
    if(run.origin[0] && s->line>0)snprintf(at,sizeof(at)," at %s:%d",run.origin,s->line);
    snprintf(text,sizeof(text),"batch %s step %d/%d %s in %s s: %s%s%s%s%s%s\n",run.id,current+1,run.count,
             AW_ExecStateName(state),AW_ExecSeconds(t,sizeof(t),s->took),shown(current,show,sizeof(show)),
             detail && *detail?" (":"",detail?detail:"",detail && *detail?")":"",at,retry?", again":"");
    quiet(text);
    if(AW_ExecStepHook)AW_ExecStepHook(&run,current,text);   /* a script's result file keeps every step's line */
    if(sounds_more)snprintf(text,sizeof(text),"%s,+%d more",sounds,sounds_more);
    else snprintf(text,sizeof(text),"%s",sounds_len?sounds:"-");
    trace_sounds(&run,current+1,state,s->took,show,detail,text);
    if(retry){s->state=AW_EXEC_SUBMITTED;again=1;return;}   /* this try's end is written; the step again next frame */
    if(state==AW_EXEC_CANCELLED || (state!=AW_EXEC_COMPLETED && !run.on_error_continue))batch_end();
}

/* EVENTS (aw_exec.h). An event's line: in the trace (step STEP, the word "event"), and on the console (and a script's
 * result file) when PRINT */
static void event_line(int step,const char *text,const char *detail,int print)
{
    char line[600];
    if(print){
        snprintf(line,sizeof(line),"batch %s %s%s%s%s\n",run.id,text,detail?" (":"",detail?detail:"",detail?")":"");
        quiet(line);
        if(AW_ExecStepHook)AW_ExecStepHook(&run,step-1,line);
    }
    trace(&run,step,AW_EXEC_EVENT,0,text,detail);
}
/* the suspended step ends STATE (failed, or cancelled) because of its handler: never retried, and the batch stops
 * whatever its onerror */
static void stop_for_handler(int state,const char *why)
{
    handler_stopped=1;run.on_error_continue=0;
    step_end(state,why);
}
/* EVENT came while the running step waits: its handler starts (1), there is none (0), or it could not be built and
 * the step failed (-1) */
static int handler_start(int event)
{
    aw_exec_batch_t *h=&staged;char id[AW_EXEC_ID],name[200],text[400],t[24],head[200];int r,i,n;
    n=(int)strlen(run.id);if(n>14)n=14;   /* ID.on-EVENT-R in the 31 characters of a name (a script's ID is short) */
    memcpy(id,run.id,n);
    snprintf(id+n,sizeof(id)-n,".on-%.10s-%u",AW_ExecEventName(event),(unsigned)(handler_runs+1)%100u);
    AW_ExecBatchInit(h,id,"script");
    name[0]=0;
    r=AW_ExecHandlerHook?AW_ExecHandlerHook(&run,event,h,name,sizeof(name)):0;
    if(!r){snprintf(text,sizeof(text),"event %s: no handler",AW_ExecEventName(event));event_line(current+1,text,NULL,0);
           return 0;}
    if(r<0 || !h->count){
        snprintf(text,sizeof(text),"event %s: its handler could not be read",AW_ExecEventName(event));
        event_line(current+1,text,name[0]?name:"no steps",1);
        snprintf(text,sizeof(text),"the handler of %s could not be read: %s",AW_ExecEventName(event),name[0]?name:"no steps");
        stop_for_handler(AW_EXEC_FAILED,text);
        return -1;
    }
    snprintf(text,sizeof(text),"event %s: handler %s",AW_ExecEventName(event),name);
    event_line(current+1,text,NULL,1);
    /* the batch and its waiting step, held as they are */
    memcpy(&held.run,&run,sizeof(run));
    held.current=current;held.ended=ended;held.jump_to=jump_to;held.again=again;held.end_as=end_as;
    held.clock_prev=clock_prev;held.started=batch_started;held.paused=realtime;
    memcpy(held.line_seen,line_seen,sizeof(line_seen));memcpy(held.line_tail,line_tail,tail_len);held.tail_len=tail_len;
    memcpy(held.line_step,line_step,sizeof(line_step));held.lines=lines;held.line_max=line_max;
    memcpy(held.sounds,sounds,sizeof(sounds));held.sounds_len=sounds_len;held.sounds_more=sounds_more;
    snprintf(held.name,sizeof(held.name),"%.63s",name);   /* a macro's name: under 64 */
    /* the handler: its own batch, within what is left of the batch's time, stopping at its first step that does not
     * complete */
    memcpy(&run,h,sizeof(run));
    run.timeout=held.run.timeout-(realtime-held.started);if(run.timeout<0)run.timeout=0;
    run.hang=held.run.hang;run.on_error_continue=0;
    for(i=0;i<run.count;i++)run.steps[i].state=AW_EXEC_SUBMITTED;
    current=-1;ended=0;end_as=0;jump_to=-1;again=0;batch_started=realtime;handling=1;handler_runs++;
    lines_watch();memset(line_seen,0,sizeof(line_seen));tail_len=0;sounds_len=0;sounds_more=0;sounds[0]=0;
    AW_ExecSeconds(t,sizeof(t),run.timeout);
    snprintf(text,sizeof(text),"batch %s accepted: %d steps, the handler of %s for step %d/%d of %s, within %s s\n",run.id,
             run.count,AW_ExecEventName(event),held.current+1,held.run.count,held.run.id,t);
    quiet(text);
    snprintf(head,sizeof(head),"awbatch begin %s steps %d onerror stop timeout %s",run.id,run.count,t);
    trace(&run,0,AW_EXEC_ACCEPTED,0,head,"handler");
    return 1;
}
/* the handler's batch ended: its done line; the batch that waited comes back as it was, and its step resumes with its
 * clock going on from where it stopped, or fails naming the handler's step that did not complete */
static void handler_end(void)
{
    int i,k=-1,state;double paused;char counts[160],t[24],text[600],why[400],head[64],show[AW_EXEC_STEP_TEXT+24];
    not_run_rest();
    state=end_as?end_as:AW_ExecBatchState(&run);
    for(i=0;i<run.count && k<0;i++)
        if(run.steps[i].state!=AW_EXEC_COMPLETED && run.steps[i].state!=AW_EXEC_SKIPPED &&
           run.steps[i].state!=AW_EXEC_NOT_RUN)k=i;
    AW_ExecCounts(&run,counts,sizeof(counts));
    snprintf(text,sizeof(text),"batch %s done: %s (%s) in %s s\n",run.id,AW_ExecStateName(state),counts,
             AW_ExecSeconds(t,sizeof(t),realtime-batch_started));
    quiet(text);
    if(AW_ExecStepHook)AW_ExecStepHook(&run,-1,text);
    snprintf(head,sizeof(head),"awbatch end %s",run.id);
    trace(&run,0,state,realtime-batch_started,head,counts);
    if(k>=0)snprintf(why,sizeof(why),"handler %s step %d/%d %s: %s",held.name,k+1,run.count,
                     AW_ExecStateName(run.steps[k].state),AW_ExecStepText(&run,k));
    else snprintf(why,sizeof(why),"handler %s %s",held.name,AW_ExecStateName(state));
    paused=realtime-held.paused;
    memcpy(&run,&held.run,sizeof(run));
    current=held.current;ended=held.ended;jump_to=held.jump_to;again=held.again;end_as=held.end_as;
    clock_prev=held.clock_prev;batch_started=held.started;settle_frames=0;
    lines_watch();memcpy(line_seen,held.line_seen,sizeof(line_seen));
    memcpy(line_tail,held.line_tail,held.tail_len);tail_len=held.tail_len;
    memcpy(sounds,held.sounds,sizeof(sounds));sounds_len=held.sounds_len;sounds_more=held.sounds_more;
    handling=0;
    run.steps[current].started+=paused;   /* its clock stood still while the handler ran */
    if(state==AW_EXEC_COMPLETED){
        snprintf(text,sizeof(text),"resume step %d/%d: %s",current+1,run.count,shown(current,show,sizeof(show)));
        snprintf(why,sizeof(why),"handler %s completed in %s s",held.name,AW_ExecSeconds(t,sizeof(t),paused));
        event_line(current+1,text,why,1);
        return;
    }
    stop_for_handler(state==AW_EXEC_CANCELLED?AW_EXEC_CANCELLED:AW_EXEC_FAILED,why);
}
/* the events now against the last look: each new one in order (death, an arrest, the screens) */
static void events_look(void)
{
    static const int order[AW_EXEC_EVENTS]={AW_EXEC_EV_DEATH,AW_EXEC_EV_ARREST,AW_EXEC_EV_MESSAGEBOX,AW_EXEC_EV_LEVELUP,
                                            AW_EXEC_EV_DIALOGUE};
    unsigned now=aw_exec_events(),fired=now&~events_prev;int i,e,arrest=0;char text[200];
    events_prev=now;
    for(i=0;i<AW_EXEC_EVENTS && fired && active;i++){
        e=order[i];
        if(!(fired&(1u<<e)))continue;
        if(e==AW_EXEC_EV_DIALOGUE && arrest)continue;   /* the dialogue the arrest opened: the same event */
        if(handling){   /* one handler at a time: never queued */
            snprintf(text,sizeof(text),"event %s ignored: handler %s running",AW_ExecEventName(e),held.name);
            event_line(current+1,text,NULL,0);
            if(e==AW_EXEC_EV_ARREST)arrest=1;
            continue;
        }
        switch(handler_start(e)){
        case 1:if(e==AW_EXEC_EV_ARREST)arrest=1;break;
        case -1:return;
        default:break;
        }
    }
}

/* waitfor's condition now; SEEN says what was there */
static int loaded_now(void)
{
    const char *screen=AW_RemoteScreen();
    return sv.active && cls.signon==SIGNONS && cl.worldmodel && cl.worldmodel->numleafs>0 && AW_SceneInPlay() &&
           !AW_SaveLoadPending() && (!strcmp(screen,"game") || !strcmp(screen,"messagebox"));
}
static int settled(void)
{
    if(!loaded_now()){settle_frames=0;return 0;}
    if(!settle_frames++)settle_since=realtime;
    return settle_frames>=SETTLE_FRAMES && realtime-settle_since>=SETTLE_SECONDS;
}
static int clock_minute(void)
{
    int y,mo,d,h,mi;
    if(!AW_ClockEnsure())return -1;
    AW_ClockDate(&y,&mo,&d,&h,&mi);
    return h*60+mi;
}
static int condition(const aw_exec_step_t *s,const char *arg,char *seen,int size)
{
    int ok=0,m;const char *map=sv.active?sv.name:"none";
    switch(s->cond){
    /* an assert looks once: in play now (a waitfor holds a second and five frames: settled) */
    case AW_EXEC_W_LOADED:ok=s->kind!=AW_EXEC_WAITFOR?loaded_now():settled();break;
    case AW_EXEC_W_MAP:ok=(s->kind!=AW_EXEC_WAITFOR?loaded_now():settled()) && (strstr(map,arg) || strstr(AW_SceneName(),arg));
        break;
    case AW_EXEC_W_SCREEN:ok=!strcmp(AW_RemoteScreen(),arg);break;
    case AW_EXEC_W_LINE:ok=line_found(arg);break;
    case AW_EXEC_W_CLOCK:
        m=clock_minute();
        ok=m>=0 && AW_ExecClockPassed(clock_prev,m,s->minute);
        if(m>=0)clock_prev=m;
        snprintf(seen,size,"the game's clock %02d:%02d",m>=0?m/60:0,m>=0?m%60:0);
        return ok;
    default:
        if(s->cond>=AW_EXEC_W_HEALTH && s->cond<=AW_EXEC_W_FOCUS){   /* the game's state (aw_exec.h): -1 unreadable */
            double v=0;char got[128];
            got[0]=0;
            if(!aw_exec_value || !aw_exec_value(s->cond,arg,&v,got,sizeof(got))){
                snprintf(seen,size,"%s%s%s: not readable now%s%s%s",AW_ExecCondName(s->cond),*arg?" ":"",arg,
                         got[0]?" (":"",got,got[0]?")":"");
                return -1;
            }
            snprintf(seen,size,"%s",got);
            return s->cond<=AW_EXEC_W_ATTRIBUTE?AW_ExecCompare(v,s->op,s->number):v!=0;
        }
        break;
    }
    snprintf(seen,size,"map %s, scene %s, screen %s, %s",map,AW_SceneName(),AW_RemoteScreen(),
             loaded_now()?"in play":"not in play");
    return ok;
}
/* the macro recorder's repeat until a target (aw_recorder.c, GAME-RECORDER-61): step STEP of B (an assert) looked at
 * now as the running batch's conditions are, with the lines the running batch saw: 1 true, 0 false, -1 not readable.
 * A line text of its own is matched from this first look on (LINE CONDITIONS, the top of this file) */
int AW_ExecConditionLook(const aw_exec_batch_t *b,int step,char *seen,int size)
{
    if(step<0 || step>=b->count){snprintf(seen,size,"no condition");return -1;}
    if(b!=&run && b->steps[step].cond==AW_EXEC_W_LINE)line_extra_watch(AW_ExecStepArg(b,step));
    return condition(&b->steps[step],AW_ExecStepArg(b,step),seen,size);
}

/* the running step: its end, when it has one */
static void judge(double gap)
{
    aw_exec_step_t *s=&run.steps[current];char why[240],seen[160],t[24],u[24];double age=realtime-s->started;
    if(gap>=run.hang){
        snprintf(why,sizeof(why),"no frame for %s s of emulated time",AW_ExecSeconds(t,sizeof(t),gap));
        step_end(AW_EXEC_HANG,why);return;
    }
    if(s->kind==AW_EXEC_CMD){
        if(age>=run.hang){
            snprintf(why,sizeof(why),"its command did not end within %s s while frames went on",AW_ExecSeconds(t,sizeof(t),run.hang));
            step_end(AW_EXEC_HANG,why);
        }
        return;   /* else its end marker ends it */
    }
    if(s->kind==AW_EXEC_SLEEP){
        if(age>=s->seconds)step_end(AW_EXEC_COMPLETED,NULL);
        return;
    }
    if(s->kind==AW_EXEC_IF){   /* looked at once like assert; the decision (branch and what was seen) is its detail */
        int ok=condition(s,AW_ExecStepArg(&run,current),seen,sizeof(seen));
        if(ok<0){step_end(AW_EXEC_FAILED,seen);return;}   /* unreadable: never taken as false */
        if(!ok)jump_to=s->jump;
        snprintf(why,sizeof(why),"%s: %s",ok?"true, then":run.steps[s->jump-1].kind==AW_EXEC_ELSE?"false, else":
                 "false, to its end",seen);
        step_end(AW_EXEC_COMPLETED,why);return;
    }
    if(s->kind==AW_EXEC_ELSE){jump_to=s->jump;step_end(AW_EXEC_COMPLETED,"the then part ran: to its end");return;}
    if(s->kind==AW_EXEC_UNTIL){   /* its steps run; its end looks at the condition */
        snprintf(why,sizeof(why),"up to %d tries",s->tries);step_end(AW_EXEC_COMPLETED,why);return;}
    if(s->kind==AW_EXEC_END){
        aw_exec_step_t *us=s->jump>=0 && s->jump<run.count?&run.steps[s->jump]:NULL;
        if(us && us->kind==AW_EXEC_UNTIL && us->jump==current){   /* the end of an until: the decision */
            int ok=condition(us,AW_ExecStepArg(&run,s->jump),seen,sizeof(seen)),i,o=s->jump;
            if(ok<0){step_end(AW_EXEC_FAILED,seen);return;}
            if(ok){snprintf(why,sizeof(why),"true after %d of %d tries: %s",us->tried,us->tries,seen);
                   step_end(AW_EXEC_COMPLETED,why);return;}
            if(us->tried>=us->tries){
                snprintf(why,sizeof(why),"%s: not true after %d tries: %s",AW_ExecStepText(&run,o),us->tries,seen);
                step_end(AW_EXEC_FAILED,why);return;}
            snprintf(why,sizeof(why),"false after try %d of %d, again: %s",us->tried,us->tries,seen);
            step_end(AW_EXEC_COMPLETED,why);
            if(!active)return;
            for(i=o+1;i<=current;i++){   /* its steps again: each ends once more */
                if(run.steps[i].state!=AW_EXEC_SUBMITTED)ended--;
                run.steps[i].state=AW_EXEC_SUBMITTED;
            }
            us->tried++;current=o+1;again=1;   /* the next frame starts its first step */
            return;
        }
        step_end(AW_EXEC_COMPLETED,NULL);return;
    }
    if(s->kind==AW_EXEC_ASSERT){   /* looked at once, in the frame it starts */
        if(condition(s,AW_ExecStepArg(&run,current),seen,sizeof(seen))>0)step_end(AW_EXEC_COMPLETED,seen);
        else{snprintf(why,sizeof(why),"assert failed: %s",seen);step_end(AW_EXEC_FAILED,why);}
        return;
    }
    /* a waitfor: a state not readable yet (a load under way) is waited for like a false one; its timeout names it */
    if(condition(s,AW_ExecStepArg(&run,current),seen,sizeof(seen))>0){step_end(AW_EXEC_COMPLETED,seen);return;}
    if(age>=s->seconds){
        snprintf(why,sizeof(why),"not true after %s s (timeout %s s): %s",AW_ExecSeconds(t,sizeof(t),age),
                 AW_ExecSeconds(u,sizeof(u),s->seconds),seen);
        step_end(AW_EXEC_TIMED_OUT,why);
    }
}

static void start_command(const char *text)
{
    char buf[AW_EXEC_STEP_TEXT+40],line[AW_EXEC_STEP_TEXT+2];int len;
    marker++;
    len=snprintf(buf,sizeof(buf),"%s\naw_batch end-step %d\n",text,marker);
    if(cmd_text.cursize+len>=cmd_text.maxsize){step_end(AW_EXEC_FAILED,"the command buffer is full");return;}
    step_failed=0;step_why[0]=0;
    snprintf(line,sizeof(line),"%s\n",text);
    AW_RecorderLine(line);    /* a recording keeps the command with its frame, as a command file's (GAME-RECORDER-61) */
    Cbuf_InsertText(buf);
}

static void skip_step(int i)   /* a step in the branch an if did not take: its own line, never run */
{
    char text[400],show[AW_EXEC_STEP_TEXT+24];
    run.steps[i].state=AW_EXEC_SKIPPED;ended++;
    snprintf(text,sizeof(text),"batch %s step %d/%d skipped: %s\n",run.id,i+1,run.count,shown(i,show,sizeof(show)));
    quiet(text);
    if(AW_ExecStepHook)AW_ExecStepHook(&run,i,text);
    trace(&run,i+1,AW_EXEC_SKIPPED,0,show,NULL);
}
/* step I starts (a try of its own, or of its until) */
static void start_step(int i)
{
    aw_exec_step_t *s=&run.steps[i];char show[AW_EXEC_STEP_TEXT+24];int k;
    current=i;
    if(s->tried<255)s->tried++;
    s->state=AW_EXEC_RUNNING;s->started=realtime;s->frame=host_framecount;
    trace(&run,current+1,AW_EXEC_RUNNING,0,shown(current,show,sizeof(show)),NULL);
    if(AW_ExecStartHook)AW_ExecStartHook(&run,i);   /* dbgscript: the macros it is in (DBGSCRIPT-SAYS-WHICH-SCRIPT-75) */
    /* the step before's text: the one ending, and all it saw itself when it was true at once
     * (DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75) */
    for(k=0;k<=lines;k++)line_seen[k]=(at_once?line_seen[k]:line_seen[k]&LINE_NOW)?LINE_PREV:0;
    at_once=0;
    clock_prev=-1;settle_frames=0;sounds_len=0;sounds_more=0;sounds[0]=0;
    if(s->kind==AW_EXEC_CMD)start_command(AW_ExecStepText(&run,current));
}
/* the next step starts (after the steps an if or else passes over); 0 when there was none (the batch ended) */
static int next_step(void)
{
    int to=jump_to>=0?jump_to:current+1;
    jump_to=-1;
    while(current+1<to && current+1<run.count)skip_step(++current);
    if(current+1>=run.count){batch_end();return 0;}
    start_step(current+1);
    return 1;
}

static void place(char *out,int size){snprintf(out,size,"%s|%s",sv.active?sv.name:"none",AW_SceneName());}
/* a command step's marker came (it ended in this command pass): the next step starts now if it is a command too and
 * this frame may run it (SEVERAL COMMAND STEPS A FRAME, the top of this file) */
static void chain(void)
{
    char now[96];int to;
    if(!active || running() || again || (cmd_text.cursize && !AW_RemoteOnlyAskedMarks()) || frame_steps>=run.per_frame)
        return;
    if(aw_watchpace_hold && aw_watchpace_hold())return;   /* dbg watchpace: not before the turn or reading pause ends */
    if(aw_stucktest_hold && aw_stucktest_hold())return;   /* dbg stucktest: not before its verdict */
    to=jump_to>=0?jump_to:current+1;
    if(to>=run.count || run.steps[to].kind!=AW_EXEC_CMD)return;
    if(!loaded_now() || strcmp(AW_RemoteScreen(),"game"))return;
    place(now,sizeof(now));
    if(strcmp(now,frame_place))return;
    frame_steps++;
    next_step();
}

void AW_ExecFrame(void)
{
    double gap;char why[96],t[24];int pending=again;   /* a repeat set before this frame starts now; one set in it, next */
    /* the debug fight controller and autoheal (aw_fight.c, DBG-FIGHTALLHOSTILES-73): their inputs go in before the
     * frame's commands, a batch running or not, a window open or not (the body's window is worked through its keys);
     * one pointer test while neither is on */
    if(aw_keycombo_frame)aw_keycombo_frame();     /* dbg sendkeycombo's keys that end now come up first */
    if(aw_menudelay_frame)aw_menudelay_frame();   /* dbg menudelay's waiting scripted inputs, before those below */
    if(aw_smite_frame)aw_smite_frame();   /* dbg smite (aw_smite.c): a fighter of the player in its radius dies first */
    if(aw_fight_frame)aw_fight_frame();
    if(aw_autodial_frame)aw_autodial_frame();   /* dbg autodialogue's pointer and button, the same way */
    if(aw_ownmagic_frame)aw_ownmagic_frame();   /* the magic of a dbg interact run, the same way */
    if(aw_charmenu_frame)aw_charmenu_frame();   /* dbg charactermenu's keys, the same way */
    if(aw_playstate_frame)aw_playstate_frame(); /* dbg playstate's two lines, once a second while it is on */
    if(aw_menudelay_held){   /* the time scripted input waited for the delay since the last frame: the clocks stand still */
        double h=aw_menudelay_held(),d=h-menudelay_seen;
        menudelay_seen=h;
        if(d>0 && active){
            batch_started+=d;
            if(handling)held.started+=d;
            if(running())run.steps[current].started+=d;
        }
    }
    if(!active)return;
    gap=realtime-last_frame;last_frame=realtime;
    if(aw_exec_events && realtime-batch_started<run.timeout &&
       (handling || (running() && (run.steps[current].kind==AW_EXEC_WAITFOR || run.steps[current].kind==AW_EXEC_SLEEP)))){
        events_look();   /* may suspend the step and start its handler, which starts below (aw_exec.h EVENTS) */
        if(!active)return;
    }
    if(running())judge(gap);
    if(!active)return;
    if(realtime-batch_started>=run.timeout){
        snprintf(why,sizeof(why),"the batch's timeout of %s s",AW_ExecSeconds(t,sizeof(t),run.timeout));
        end_as=AW_EXEC_TIMED_OUT;
        if(running())step_end(AW_EXEC_TIMED_OUT,why);
        if(active && end_as==AW_EXEC_TIMED_OUT)batch_end();   /* (a batch the end hook started has end_as 0) */
        return;
    }
    if(running())return;
    if(aw_watchpace_hold && aw_watchpace_hold())return;   /* dbg watchpace: the next step waits for a turn or a reading pause */
    if(aw_stucktest_hold && aw_stucktest_hold())return;   /* dbg stucktest: the next step waits for its verdict */
    frame_steps=1;place(frame_place,sizeof(frame_place));   /* the frame's first step: the place its run keeps */
    if(again){   /* a retry's next try, or an until's next pass: never in the frame the last one ended */
        if(!pending)return;
        again=0;start_step(current);
    }
    else if(!next_step())return;
    /* a waitfor already true, an assert, an if, else or end ends in this frame */
    if(running() && run.steps[current].kind!=AW_EXEC_CMD && run.steps[current].kind!=AW_EXEC_SLEEP){
        judge(0);
        if(active && !running())at_once=1;   /* the next step sees what this one saw (LINE CONDITIONS) */
    }
}

aw_exec_batch_t *AW_ExecStage(const char *id,const char *source)
{
    AW_ExecBatchInit(&staged,id,source);
    return &staged;
}

int AW_ExecSubmit(aw_exec_batch_t *b)
{
    char why[200],text[300],head[200],t1[24],t2[24],fr[24];int i;
    why[0]=0;
    if(!b->id[0])snprintf(why,sizeof(why),"a batch without a name");
    else if(active)snprintf(why,sizeof(why),"batch %s is still running (one batch at a time)",run.id);
    else if((i=recent_find(b->id))>=0)
        snprintf(why,sizeof(why),"a batch named %s already ran (%s); a batch never runs twice",b->id,
                 AW_ExecStateName(recent_state[i]));
    else if(!b->count)snprintf(why,sizeof(why),"a batch without steps");
    else AW_ExecBlockOpen(b,why,sizeof(why));
    if(why[0]){refuse(b,why);return 0;}
    if(b!=&run)memcpy(&run,b,sizeof(run));
    for(i=0;i<run.count;i++)run.steps[i].state=AW_EXEC_SUBMITTED;
    active=1;current=-1;ended=0;end_as=0;jump_to=-1;again=0;batch_started=realtime;last_frame=realtime;trace_on=AW_RemoteLogging();
    handling=0;handler_runs=0;handler_stopped=0;events_prev=aw_exec_events?aw_exec_events():0;   /* what is there now is no event */
    if(!extra_looked)line_extra[0]=0;   /* the recorder's text: kept only while it is looked at */
    extra_looked=0;lines_watch();memset(line_seen,0,sizeof(line_seen));tail_len=0;
    S_StartedHook=AW_ExecSound;
    if(trace_on)trace_open();
    if(aw_exec_screen_hook)*aw_exec_screen_hook=AW_ExecScreenLine;
    AW_ExecSeconds(t1,sizeof(t1),run.timeout);AW_ExecSeconds(t2,sizeof(t2),run.hang);
    snprintf(text,sizeof(text),"batch %s accepted: %d steps, on error %s, timeout %s s, hang %s s\n",run.id,run.count,
             run.on_error_continue?"continue":"stop",t1,t2);
    quiet(text);
    fr[0]=0;
    if(run.per_frame>1)snprintf(fr,sizeof(fr)," frame %d",run.per_frame);   /* (1, the default, is not written) */
    snprintf(head,sizeof(head),"awbatch begin %s steps %d onerror %s timeout %s hang %s%s",run.id,run.count,
             run.on_error_continue?"continue":"stop",t1,t2,fr);
    trace(&run,0,AW_EXEC_ACCEPTED,0,head,run.source);
    return 1;
}

int AW_ExecFromFile(const char *text,int oversize)
{
    char why[200];
    if(!AW_ExecIsBatch(text))return 0;
    if(!AW_ExecParseBatch(text,oversize,&staged,why,sizeof(why))){refuse(&staged,why);return 1;}
    AW_ExecSubmit(&staged);
    return 1;
}

void AW_ExecUnknown(const char *name)
{
    if(!running() || run.steps[current].kind!=AW_EXEC_CMD || step_failed)return;
    step_failed=1;
    snprintf(step_why,sizeof(step_why),"unknown command \"%s\"",name?name:"");
}

void AW_ExecHostError(const char *text)
{
    if(!running() || run.steps[current].kind!=AW_EXEC_CMD)return;
    /* the step ends here: the command buffer keeps its marker, which then names no running step */
    snprintf(step_why,sizeof(step_why),"Host_Error: %s",text?text:"");
    step_end(AW_EXEC_FAILED,step_why);
}

/* snd_dma.c S_StartSound, through S_StartedHook while a batch runs: every sound the engine starts (the sound system
 * running, sounds on), kept for the running step's trace line, so a later check can ask which sounds an action played
 * (SFX-ALL-MAPPED-73). Outside a batch the hook is NULL: one pointer test a sound. */
void AW_ExecSound(const char *name)
{
    if(!running() || !name)return;
    if(!AW_ExecSoundAdd(sounds,sizeof(sounds),&sounds_len,name))sounds_more++;
}

/* the screen report's summary of a change (aw_exec.h SCREEN RECORDS): one record of the step running now, or of the
 * batch (0/N) between steps */
void AW_ExecScreenLine(const char *summary)
{
    char s[904];int i;
    if(!active || !summary)return;
    for(i=0;summary[i] && i<900;i++)s[i]=summary[i]=='|' || (unsigned char)summary[i]<32?' ':summary[i];
    s[i]=0;   /* one line, no field separator (the report promises both; kept here too) */
    trace(&run,running()?current+1:0,AW_EXEC_SCREEN,0,s,NULL);
}

/* one print matched against the texts of batch B (STEP: the step whose argument each text is, N of them; 0, the
 * recorder's), each found one marked LINE_NOW in SEEN; TAIL keeps the unfinished line's last MAX-1 bytes (*TAIL_N) */
static void line_match(const char *text,const aw_exec_batch_t *b,const signed char *step,int n,int max,
                       unsigned char *seen,char *tail,int *tail_n)
{
    char edge[2*AW_EXEC_STEP_TEXT+1];const char *t,*nl;int i,size,e,len,from,keep=max-1,tl=*tail_n;
    size=(int)strlen(text);
    if(tl>keep)tl=keep>0?keep:0;
    if(tl){   /* the unfinished line's bytes and the print's first ones: a text split over two prints */
        e=size<keep?size:keep;
        memcpy(edge,tail,tl);memcpy(edge+tl,text,e);edge[tl+e]=0;
    }
    for(i=line_extra[0]?0:1;i<=n;i++){
        if(seen[i]&LINE_NOW)continue;
        t=i?AW_ExecStepArg(b,step[i]):line_extra;
        if(strstr(text,t))seen[i]|=LINE_NOW;
        else if(tl){   /* only a match that ends in this print: one wholly in the kept bytes was looked at before */
            from=tl-(int)strlen(t)+1;
            if(strstr(edge+(from>0?from:0),t))seen[i]|=LINE_NOW;
        }
    }
    /* the unfinished line now: what follows the print's last newline, or the one before with the print added */
    nl=strrchr(text,'\n');
    if(nl){t=nl+1;len=size-(int)(t-text);tl=0;}
    else{t=text;len=size;}
    if(keep<=0)tl=0;
    else if(len>=keep){memcpy(tail,t+len-keep,keep);tl=keep;}
    else{
        if(tl+len>keep){memmove(tail,tail+tl+len-keep,keep-len);tl=keep-len;}
        memcpy(tail+tl,t,len);tl+=len;
    }
    *tail_n=tl;
}
/* console.c Con_Printf: every print while a batch runs, matched against the texts its line conditions name (LINE
 * CONDITIONS, the top of this file); nothing kept but the unfinished line's last bytes. While a handler runs, a print
 * that is not the reply of its own command step is matched for the held batch too (THE HELD STEP'S LINES, above). A
 * batch without a line condition: one more test */
void AW_ExecConsole(const char *text)
{
    if(!active || printing || !text)return;
    if(handling){
        if(running() && run.steps[current].kind==AW_EXEC_CMD)held.tail_len=0;   /* the handler's own reply */
        else if(held.lines || line_extra[0])
            line_match(text,&held.run,held.line_step,held.lines,held.line_max,held.line_seen,held.line_tail,
                       &held.tail_len);
    }
    if(!lines && !line_extra[0])return;
    line_match(text,&run,line_step,lines,line_max,line_seen,line_tail,&tail_len);
}

/* 1 while a batch step runs: its command's replies are asked for (the debug text switch lets them reach console.log) */
int AW_ExecStepRunning(void){return running();}
int AW_ExecActive(void){return active;}
int AW_ExecEnded(void){return active?(handling?held.ended:ended):0;}   /* the batch's own steps, a handler's not */
int AW_ExecHandlerStopped(void){return handler_stopped;}

void AW_ExecCancel(const char *why)
{
    if(!active)return;
    end_as=AW_EXEC_CANCELLED;
    if(running())step_end(AW_EXEC_CANCELLED,why);
    if(active && end_as==AW_EXEC_CANCELLED)batch_end();
}
/* DBG-STUCK-TEST-75: dbg stucktest found the player stuck (aw_stucktest.h: no walk, run or hop in any of 8 directions
 * moved him past its threshold within its time limit). LINE (its "STUCK: ..." words with the place) is a failure of its
 * own, never a pass, a retry or an intervention: the running step ends failed with it, never tried again, and the batch
 * stops whatever its onerror, since a body that cannot move fails every step after it too; between steps the batch ends
 * failed with an event line. In an event's handler the handler's step fails, and with it the step that waited
 * (handler_end). Why: before it, a run whose player could not move ended as a waitfor's timeout or the walk's "blocked"
 * minutes later, with nothing saying he could not move at all */
void AW_ExecStuck(const char *line)
{
    char why[400];
    if(!active)return;
    snprintf(why,sizeof(why),"%s",line && *line?line:"STUCK");
    end_as=AW_EXEC_FAILED;run.on_error_continue=0;
    if(running())step_end(AW_EXEC_FAILED,why);
    else event_line(current+1,"stuck",why,1);
    if(active && end_as==AW_EXEC_FAILED)batch_end();
}

const char *AW_ExecStateLine(void)
{
    if(!run.id[0])return "";
    if(handling){   /* the batch that waits for its handler: still running */
        snprintf(state_line,sizeof(state_line),"%s %s %d %d",held.run.id,AW_ExecStateName(AW_EXEC_RUNNING),held.ended,
                 held.run.count);
        return state_line;
    }
    snprintf(state_line,sizeof(state_line),"%s %s %d %d",run.id,
             active?AW_ExecStateName(running()?AW_EXEC_RUNNING:AW_EXEC_ACCEPTED):AW_ExecStateName(last_state),ended,run.count);
    return state_line;
}

/* aw_batch [status / list / cancel] (dbg batch); "end-step N" is the executor's own marker */
static void batch_command(void)
{
    char *w=Cmd_Argc()>1?Cmd_Argv(1):"status",t[24];int i;
    if(!Q_strcasecmp(w,"end-step")){
        if(Cmd_Argc()==3 && running() && run.steps[current].kind==AW_EXEC_CMD && Q_atoi(Cmd_Argv(2))==marker){
            unsigned ends=batch_ends;
            step_end(step_failed?AW_EXEC_FAILED:AW_EXEC_COMPLETED,step_why);
            if(ends==batch_ends)chain();   /* the same batch goes on; one that ended or came back starts next frame */
        }
        return;   /* an earlier step's marker: nothing */
    }
    if(!Q_strcasecmp(w,"cancel")){
        if(!active){Con_Printf("No batch is running.\n");return;}
        AW_ExecCancel("aw_batch cancel");
        return;
    }
    if(!Q_strcasecmp(w,"list")){
        if(!run.id[0]){Con_Printf("No batch has run.\n");return;}
        for(i=0;i<run.count;i++)
            Con_Printf("%d/%d %s %s s: %s\n",i+1,run.count,AW_ExecStateName(run.steps[i].state),
                       AW_ExecSeconds(t,sizeof(t),run.steps[i].took),AW_ExecStepText(&run,i));
        return;
    }
    if(!Q_strcasecmp(w,"status")){
        if(!run.id[0]){Con_Printf("No batch has run.\n");return;}
        Con_Printf("Batch %s: %s, %d of %d steps ended%s%s\n",run.id,
                   active?AW_ExecStateName(AW_EXEC_RUNNING):AW_ExecStateName(last_state),ended,run.count,
                   running()?"; running: ":"",running()?AW_ExecStepText(&run,current):"");
        return;
    }
    Con_Printf("aw_batch [status / list / cancel]: the step executor's batch (dbg batch)\n");
}

void AW_ExecInit(void)
{
    Cmd_AddCommand("aw_batch",batch_command);
    aw_exec_step_running = AW_ExecStepRunning;
    AW_ExecValuesInit();   /* the game's state the conditions read (aw_exec.h) */
}
