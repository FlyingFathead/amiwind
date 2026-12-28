/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_menudelay.c: dbg menudelay MS, the engine side (aw_menudelay.h, DBG-MENUSPEED-75). Scripted window input (dbg
 * pointer, dbg autodialogue, dbg charactermenu) goes in through AW_ScriptKey / AW_ScriptButton / AW_ScriptMove: at
 * once while the delay is off (the default, today's behaviour), else queued and given by this module's frame (called
 * by the step executor's frame, aw_exec.c, before the frame's commands) through the entry points a real keyboard and
 * mouse use: Key_Event (sys_amiga.c gives a real key's and button's) and IN_AWMouseEvent (the Intuition mouse move).
 * Costs nothing while off: no frame hook (NULL) and nothing allocated; on, one queue look a frame. Not saved: New Game
 * (the reset registry) and a load (aw_save.c's load hook) set it off and drop what waits, a button it pressed released;
 * while the script browser's chain runs (aw_menudelay_keep) they only drop what waits and the delay stays.
 * dbg watchpace (aw_watchpace.c, TOOLKIT-LIVE-TEST-VIEW-73) sets aw_menudelay_rest while it is on: a key or a button
 * given while the text it answers is not read yet waits its reading pause in this queue (AW_ScriptNow says so, so dbg
 * pointer queues it too); NULL (off) every input goes as above. */
#include <string.h>
#include "quakedef.h"
#include "aw_menudelay.h"
#include "aw_reset.h"

void IN_AWMouseEvent(int dx,int dy);              /* in_amiga.c: the mouse's move, as Intuition gives it */
extern void (*aw_menudelay_frame)(void);          /* aw_exec.c: called each frame while set */
extern double (*aw_menudelay_held)(void);         /* aw_exec.c: a running step's clock stands still while input waits */
extern void (*aw_save_load_started)(void);        /* aw_save.c */
extern int con_asked_reply;                       /* console.c: printed with the debug text off too */

static aw_md_t md;
/* dbg watchpace (aw_watchpace.c): the reading pause in ms due before a scripted key or button now, 0 none; TAKE 1: it is
 * given, the text counts as read. NULL while the watch pace is off (the default) */
int (*aw_menudelay_rest)(int take);
static void (*done_fn[AW_SI_TAGS])(int tag);
static int pressed1,pressed3;                     /* a button the queue pressed and has not released */
static void (*load_before)(void);

static void say(const char *text){if(text && text[0]){con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;}}
static void give(const aw_md_act_t *a)
{
    switch(a->kind){
    case AW_MD_KEY:
        if(a->shift)Key_Event(K_SHIFT,true);
        Key_Event(a->key,true);Key_Event(a->key,false);
        if(a->shift)Key_Event(K_SHIFT,false);
        break;
    case AW_MD_BUTTON:
        Key_Event(a->key,a->down?true:false);
        if(a->key==K_MOUSE1)pressed1=a->down;
        if(a->key==K_MOUSE3)pressed3=a->down;
        break;
    case AW_MD_MOVE:if(a->dx || a->dy)IN_AWMouseEvent(a->dx,a->dy);break;
    default:break;
    }
}
static void frame(void)
{
    aw_md_act_t out[8];int i,n;
    n=AW_MdFrame(&md,realtime,out,8);
    for(i=0;i<n;i++){
        give(&out[i]);
        if(out[i].last && out[i].tag>0 && out[i].tag<AW_SI_TAGS && done_fn[out[i].tag])done_fn[out[i].tag](out[i].tag);
    }
    if(!md.count)aw_menudelay_frame=NULL;   /* nothing waits: no frame hook (off costs nothing) */
}
static int put(const aw_md_event_t *e)
{
    if(!AW_MdQueue(&md,e,realtime)){
        say("Menu delay: FAILED: the scripted input queue is full; the input was not given\n");return -1;
    }
    aw_menudelay_frame=frame;
    return 0;
}
/* dbg watchpace: the reading pause due before this input (0: none, and always 0 while it is off), and E queued with it */
static int reading_rest(void){return aw_menudelay_rest?aw_menudelay_rest(1):0;}
static int resting(aw_md_event_t *e,int ms){e->rest=ms;return put(e);}
int AW_ScriptKey(int key,int shift,int tag)
{
    aw_md_event_t e;aw_md_act_t a;int r=reading_rest();
    memset(&e,0,sizeof(e));e.kind=AW_MD_KEY;e.key=key;e.shift=(unsigned char)shift;e.tag=tag;
    if(r>0)return resting(&e,r);   /* dbg watchpace: the text it answers is read first */
    if(AW_MdImmediate(&md)){
        memset(&a,0,sizeof(a));a.kind=AW_MD_KEY;a.key=key;a.shift=(unsigned char)shift;give(&a);return 1;
    }
    return put(&e);
}
int AW_ScriptButton(int key,int down,int tag)
{
    aw_md_event_t e;aw_md_act_t a;int r=reading_rest();
    memset(&e,0,sizeof(e));e.kind=AW_MD_BUTTON;e.key=key;e.down=(unsigned char)(down!=0);e.tag=tag;
    if(r>0)return resting(&e,r);   /* dbg watchpace: the text it answers is read first */
    if(AW_MdImmediate(&md)){
        memset(&a,0,sizeof(a));a.kind=AW_MD_BUTTON;a.key=key;a.down=(unsigned char)(down!=0);give(&a);return 1;
    }
    return put(&e);
}
int AW_ScriptMove(int dx,int dy,int tag)
{
    aw_md_event_t e;aw_md_act_t a;
    if(AW_MdImmediate(&md)){
        memset(&a,0,sizeof(a));a.kind=AW_MD_MOVE;a.dx=dx;a.dy=dy;give(&a);return 1;
    }
    memset(&e,0,sizeof(e));e.kind=AW_MD_MOVE;e.dx=dx;e.dy=dy;e.tag=tag;
    return put(&e);
}
int AW_ScriptCheck(int tag)
{
    aw_md_event_t e;
    if(AW_MdImmediate(&md))return 1;
    memset(&e,0,sizeof(e));e.kind=AW_MD_CHECK;e.tag=tag;
    return put(&e);
}
int AW_ScriptRead(int tag)
{
    aw_md_event_t e;int r=reading_rest();
    if(r<=0)return 1;   /* no reading pause due (the watch pace off, or the text read): at once, as without it */
    memset(&e,0,sizeof(e));e.kind=AW_MD_CHECK;e.tag=tag;
    return resting(&e,r);
}
void AW_ScriptHeld(double seconds){AW_MdHeldAdd(&md,seconds);}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 (aw_menudelay.h): a hold over frames; its seconds count as they pass (held_seconds,
 * which the step executor reads before its deadline checks), never all at its end */
/* round 4: with the host's frame count, so a long frame never ends a hold renewed every frame (aw_menudelay.h) */
void AW_ScriptHold(int holder,int on){
    if(holder>=0 && holder<32)AW_MdHoldAt(&md,1u<<holder,on,realtime,(unsigned long)host_framecount);
}
void AW_ScriptOnDone(int tag,void (*fn)(int tag)){if(tag>0 && tag<AW_SI_TAGS)done_fn[tag]=fn;}
int AW_ScriptBusy(void){return md.count>0;}
/* (dbg watchpace: a reading pause due counts as waiting, looked at without giving it) */
int AW_ScriptNow(void){return AW_MdImmediate(&md) && !(aw_menudelay_rest && aw_menudelay_rest(0)>0);}
int AW_MenuDelayMs(void){return md.ms;}
double AW_MenuDelayHeld(void){return AW_MdHeldNowAt(&md,realtime,(unsigned long)host_framecount);}
/* a hold over frames counted up to now */
static double held_seconds(void){return AW_MdHeldNowAt(&md,realtime,(unsigned long)host_framecount);}

/* everything waiting dropped and a button the queue pressed released; the delay off when OFF */
static void menudelay_drop(int off)
{
    int dropped=md.count;
    AW_MdClear(&md);aw_menudelay_frame=NULL;
    if(pressed1){pressed1=0;Key_Event(K_MOUSE1,false);}
    if(pressed3){pressed3=0;Key_Event(K_MOUSE3,false);}
    if(off)AW_MdSetDelay(&md,0);
    if(dropped)Con_Printf("Menu delay: %d scripted inputs dropped\n",dropped);
}
static void command(void)
{
    char why[120],line[300];int ms=md.ms,r;
    r=AW_MdParse(Cmd_Argc()>1?Cmd_Argv(1):"",&ms,why,sizeof(why));
    if(r<0 || Cmd_Argc()>2){
        Con_Printf("dbg menudelay [MS / off]: %s; MS 0 to %d, the pause before each scripted window key press and the "
                   "glide time of each scripted pointer move; no argument: the status\n",r<0?why:"one word",AW_MD_MAX_MS);
        return;
    }
    if(r>0)AW_MdSetDelay(&md,ms);
    if(r>0 && md.count)aw_menudelay_frame=frame;   /* off: what waits goes in the next frame, in its order */
    AW_MdStatus(&md,line,sizeof(line));
    say(line);
}
int aw_menudelay_keep;   /* aw_menudelay.h: the script browser's chain keeps the delay over New Game and loads */
/* New Game and dbg restartgame: the delay off, nothing waiting (debug state: a fresh start has none); while the chain
 * keeps it, the delay stays as set and only what waits goes */
static void menudelay_reset(int new_game){(void)new_game;if(aw_menudelay_keep)menudelay_drop(0);else menudelay_drop(1);}
static unsigned long menudelay_digest(void)
{
    int s[2];
    s[0]=aw_menudelay_keep?0:md.ms;s[1]=md.count;   /* a delay the chain keeps is no state a game left behind */
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
static void menudelay_load_started(void)
{
    if(aw_menudelay_keep){if(md.count)menudelay_drop(0);}   /* the chain keeps the delay: only what waits goes */
    else if(md.ms || md.count){menudelay_drop(1);Con_Printf("Menu delay: off (a load)\n");}
    if(load_before)load_before();
}
void AW_MenuDelayInit(void)
{
    Cmd_AddCommand("aw_menudelay",command);   /* dbg menudelay (DBG-MENUSPEED-75) */
    AW_ResetRegister("the scripted input pace (dbg menudelay)",menudelay_reset,menudelay_digest);
    if(aw_save_load_started!=menudelay_load_started){load_before=aw_save_load_started;aw_save_load_started=menudelay_load_started;}
    aw_menudelay_held=held_seconds;
}
