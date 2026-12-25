/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_autodial.c: dbg autodialogue's engine side (aw_autodial.h; DBG-AUTODIALOGUE-73; docs/FS-UAE-DEVELOPMENT.md
 * "Talking by script"). The command; the run's frame, called by the step executor's frame (aw_exec.c) while a run is
 * on: what the conversation shows (its part of the screen report, AW_DialScreen, with the rectangles its clicks
 * test), what it asked (AW_DialAsked), the rows picked on its service pages (AW_DialPicked), where its pointer is and
 * the row its hover names (AW_DialHoverRow); and what the rules ask for, through the inputs a player
 * uses: dbg interact's command to walk to the speaker and talk, the pointer moved by the mouse's own entry point
 * (IN_AWMouseEvent) and the left button pressed and released by Key_Event, as sys_amiga.c gives a real mouse's.
 * Nothing in the game is set directly. New Game ends a run (AW_ResetRegister). */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_autodial.h"
#include "aw_tryalloc.h"
#include "aw_reset.h"
#include "aw_msgbox.h"
#include "aw_menudelay.h"

int AW_DialWindowActive(void);                                 /* aw_dialwin.c */
void AW_WorldUIPointer(int *x,int *y);                         /* aw_worldui.c: the world windows' pointer */
void IN_AWMouseEvent(int dx,int dy);                           /* in_amiga.c: the mouse's move, as Intuition gives it */
extern void (*aw_interact_frame)(usercmd_t *cmd);              /* aw_interact.c: dbg goto or interact running, else NULL */
extern int con_asked_reply;                                    /* console.c: printed with the debug text off too */

static aw_ad_run_t *run;       /* the run, kept after its end for report; New Game frees it */
static aw_screen_t *screen;    /* the window's report while a run is on, freed at its end */
static int held;               /* the left button pressed by the run and not released yet */

/* lines a script asked for: printed with the debug text off too (console.c, DEBUG-TEXT-STREAM-SWITCH-73) */
static void say(const char *text){if(text && text[0]){con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;}}
/* DBG-MENUSPEED-75: the pointer and the button go in through dbg menudelay's queue (aw_menudelay.c): at once while the
 * delay is off, as before; with a delay the move glides and the press rests on its target first, the run's next look
 * waits until they have been given, and the run's clock leaves out the time they waited, so its own waits keep their
 * length */
static double run_clock(void){return realtime-AW_MenuDelayHeld();}
static void release(void){if(held){held=0;AW_ScriptButton(K_MOUSE1,0,0);}}
/* the run's end: the button never left held, the report's memory given back, the frame hook off */
static void finish(void){
    release();
    if(screen){free(screen);screen=NULL;}
    aw_autodial_frame=NULL;
}
/* the texts of the window's report are not wanted here, only its targets */
static int no_text(void *report,const char *win,const char *kind,const int rect[4],const char *text){
    (void)report;(void)win;(void)kind;(void)rect;(void)text;
    return 0;
}
static void frame(void){
    aw_ad_seen_t s;aw_ad_act_t act;aw_screen_sink_t k;char out[AW_AD_OUT];int on,i;
    if(!run || !run->on || !screen){finish();return;}
    if(AW_ScriptBusy())return;   /* its last move or click still waits for dbg menudelay */
    memset(&s,0,sizeof(s));
    s.open=AW_DialWindowActive() && AW_WorldUIActive();
    s.input=s.open && key_dest!=key_console && !AW_MsgBoxActive();
    s.interact=aw_interact_frame!=NULL;
    s.px=s.py=-1;
    if(s.open){
        AW_ScreenReset(screen);AW_ScreenSink(&k,screen);k.text=no_text;
        AW_DialScreen(&k);
        s.screen=screen;s.mark=AW_DialScreenMark();
        AW_WorldUIPointer(&s.px,&s.py);
    }
    s.asked=AW_DialAsked(&s.asked_choice,&s.asked_entry,s.asked_topic,sizeof(s.asked_topic));
    s.served=AW_DialServed(s.served_name,sizeof(s.served_name),&s.served_refused,&s.served_entry);   /* DBG-TRAVEL-SERVICE-75 */
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasions the window made, its bar's disposition, the player's gold, the
     * persuasion rows' labels (read only: the persuasion step clicks the rows) */
    s.persuaded=AW_DialPersuaded(&s.persuasion,&s.disposition,&s.gold);
    for(i=0;i<AW_AD_PERSUADE_ROWS;i++)s.persuade_label[i]=AW_DialPersuasionLabel(i);
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76: the page the window shows, the list row its own hover names (the "Dial hover:
     * list row" line's answer), the rows picked on its Training, Spells and Repair pages (read only: the row step clicks
     * the rows) */
    s.page=AW_DialPage();
    s.hover_row=s.open?AW_DialHoverRow(s.hover_label,sizeof(s.hover_label)):-1;
    s.picked=AW_DialPicked(&s.pick);
    s.now=run_clock();
    on=AW_AdFrame(run,&s,&act,out,sizeof(out));
    say(out);   /* the step's line first: the window's own lines of the click follow it */
    switch(act.kind){
    case AW_AD_ACT_TALK:   /* dbg interact's own command: the walk, the facing and the use key */
        Cbuf_AddText("aw_goto_use ");Cbuf_AddText(run->a.words);Cbuf_AddText("\n");
        break;
    case AW_AD_ACT_MOVE:AW_ScriptMove(act.dx,act.dy,0);break;
    case AW_AD_ACT_PRESS:held=1;AW_ScriptButton(K_MOUSE1,1,0);break;
    case AW_AD_ACT_RELEASE:release();break;
    default:break;
    }
    if(!on)finish();
}

static void command(void){
    aw_ad_args_t a;char *argv[AW_AD_ARGS],why[200],out[AW_AD_OUT];int argc=0,i;
    for(i=1;i<Cmd_Argc() && argc<AW_AD_ARGS;i++)argv[argc++]=Cmd_Argv(i);
    if(Cmd_Argc()-1>AW_AD_ARGS){Con_Printf("Autodialogue: REFUSED: at most %d words\n",AW_AD_ARGS);return;}
    if(!AW_AdArgs(argc,argv,&a,why,sizeof(why))){Con_Printf("Autodialogue: REFUSED: %s\n",why);return;}
    switch(a.mode){
    case AW_AD_STATUS:AW_AdStatus(run,run_clock(),out,sizeof(out));say(out);return;
    case AW_AD_REPORT:AW_AdReport(run,out,sizeof(out));say(out);return;
    case AW_AD_STOP:
        if(!run || !run->on){say("Autodialogue: no run to stop\n");return;}
        AW_AdStop(run,out,sizeof(out));
        say(out);finish();   /* a button the run still holds is released */
        return;
    default:break;
    }
    if(run && run->on){Con_Printf("Autodialogue: REFUSED: a run goes on (dbg autodialogue stop ends it)\n");return;}
    if(!sv.active){Con_Printf("Autodialogue: REFUSED: start or load a game first\n");return;}
    if(!a.words[0] && !AW_DialWindowActive()){
        Con_Printf("Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the speaker)\n");return;
    }
    if(a.words[0] && AW_DialWindowActive()){
        Con_Printf("Autodialogue: REFUSED: a conversation is open already (without id it is played as it is)\n");return;
    }
    if(!run && !(run=(aw_ad_run_t *)AW_TryMalloc(sizeof(aw_ad_run_t)))){
        Con_Printf("Autodialogue: REFUSED: no memory for a run (%lu bytes)\n",(unsigned long)sizeof(aw_ad_run_t));return;
    }
    if(!screen && !(screen=(aw_screen_t *)AW_TryMalloc(sizeof(aw_screen_t)))){
        Con_Printf("Autodialogue: REFUSED: no memory for the window's report (%lu bytes)\n",(unsigned long)sizeof(aw_screen_t));
        return;
    }
    held=0;
    AW_AdStart(run,&a,run_clock(),out,sizeof(out));
    say(out);
    aw_autodial_frame=frame;   /* from the next frame on (the executor's frame, aw_exec.c) */
}

/* New Game and dbg restartgame end a run and forget the last one (debug state: a fresh start has none) */
static void autodial_reset(int new_game){
    (void)new_game;
    release();
    if(screen){free(screen);screen=NULL;}
    if(run){free(run);run=NULL;}
    aw_autodial_frame=NULL;
}
static unsigned long autodial_digest(void){
    unsigned char s[2];
    s[0]=(unsigned char)(run && run->on);s[1]=(unsigned char)held;
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
void AW_AutodialInit(void){
    Cmd_AddCommand("aw_autodialogue",command);   /* dbg autodialogue (DBG-AUTODIALOGUE-73) */
    AW_ResetRegister("the dialogue autoclicker (dbg autodialogue)",autodial_reset,autodial_digest);
}
