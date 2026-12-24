/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_watchpace.c: dbg watchpace on|off, the engine side (aw_watchpace.h, TOOLKIT-LIVE-TEST-VIEW-73). Off (the default)
 * it costs nothing: none of its hooks is set (the move hook stays aw_debug.c's own, the step executor's hold, dbg
 * menudelay's reading pause and aw_aim's turn are NULL, the fight helper's rate 0) and nothing is allocated. On:
 * - the move hook (cl_input.c aw_walkto_move, aw_debug.c's walkto_move, where aw_aim follow, dbg goto / interact and
 *   dbg view walk set the view before the move is sent) is wrapped: a view the automation set further than one frame's
 *   turn is put back and turned there at the watch rate, the move keys up and the automation's frame not called
 *   meanwhile; dbg goto / interact's clocks (AW_InteractHold) and the scripted input's held seconds (AW_ScriptHeld:
 *   the step executor's waits, dbg autodialogue's) move on by the time of the turn;
 * - aw_aim YAW PITCH and aw_aim actor, console commands that set the view at once, hand the turn over (turned);
 * - the fight helper turns at the watch rate instead of the quick mouse's (aw_fight.c aw_fight_watch_rate);
 * - dbg menudelay's entry points ask for the reading pause before a scripted key or button (aw_menudelay_rest);
 * - the step executor starts no step while a turn or scripted input waits (aw_exec.c aw_watchpace_hold).
 * Each part's own rule is the host-tested aw_watchpace_rules.c. Not saved: New Game (the reset registry) and a load
 * (aw_save.c's load hook) set it off; while the script browser's chain runs (aw_watchpace_keep) it stays on. */
#include <string.h>
#include <math.h>
#include "quakedef.h"
#include "aw_watchpace.h"
#include "aw_menudelay.h"
#include "aw_reset.h"

extern void (*aw_walkto_move)(usercmd_t *cmd);          /* cl_input.c: the move hook (aw_debug.c walkto_move) */
extern int (*aw_watchpace_hold)(void);                  /* aw_exec.c: no step starts while it says 1 */
extern int (*aw_menudelay_rest)(int take);              /* aw_menudelay.c: the reading pause before a scripted press */
extern void (*aw_watchpace_turned)(const float *from);  /* aw_aimat.c: a command set the view at once */
extern float aw_fight_watch_rate;                       /* aw_fight.c: the fight helper's turn rate, 0 its own */
extern void (*aw_save_load_started)(void);              /* aw_save.c */
extern int con_asked_reply;                             /* console.c: printed with the debug text off too */
extern int aw_remote_watch;                             /* aw_remote.c: the state file's pace line */
const char *AW_MsgBoxText(void);                        /* aw_msgbox.c */
unsigned long AW_MsgBoxScreenMark(void);                /* aw_msgbox.c: 0 no box shown, else a number for each box */
int AW_ReaderPageText(const char **out);                /* aw_reader.c */
int AW_DialWindowActive(void);                          /* aw_dialwin.c */
unsigned long AW_DialWindowWords(void);                 /* aw_dialwin.c */
const char *AW_UINoticeLatest(unsigned long *count);    /* aw_ui.c */
void AW_InteractHold(double seconds);                   /* aw_interact.c: dbg goto / interact's clocks move on */

static struct {
    int on,turning;
    float want[2],left[2];            /* the view the turn goes to (pitch, yaw) and the view its last frame left */
    double last;                      /* realtime at the last move hook */
    char scene[64];                   /* the scene the turn began in */
    unsigned long turns,pauses;       /* turns and reading pauses since it went on (the status line) */
    double turned_for,paused_for;     /* their seconds */
    unsigned long box,dial,notice,page;   /* what was read: the box's mark, the conversation's words, the notice's
                                           * count, the page's hash */
} wp;
static void (*move_before)(usercmd_t *cmd);   /* the move hook it wraps while on */
static void (*load_before)(void);

static void say(const char *text){if(text && text[0]){con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;}}
static float yaw_rate(void){return AW_WpRate(AW_WP_TURN_RATE,cl_yawspeed.value);}
static float pitch_rate(void){return AW_WpRate(AW_WP_TURN_RATE,cl_pitchspeed.value);}
static edict_t *player(void){return sv.active && svs.clients?svs.clients[0].edict:NULL;}

/* the view (pitch, yaw) now; a set-angle the server sends this frame (an automation's fixangle) says the same */
static void view_set(const float v[2])
{
    edict_t *p=player();
    cl.viewangles[PITCH]=v[0];cl.viewangles[YAW]=v[1];
    if(p && p->v.fixangle){p->v.angles[0]=v[0];p->v.angles[1]=v[1];}
}
/* a turn FROM -> TO begins: the view put back at FROM and turned its first frame */
static void turn_begin(const float from[2],const float to[2])
{
    float v[2];
    wp.want[0]=to[0];wp.want[1]=to[1];
    v[0]=from[0];v[1]=from[1];
    wp.turning=!AW_WpTurn(v,wp.want,pitch_rate(),yaw_rate(),host_frametime);
    V_StopPitchDrift();view_set(v);
    wp.left[0]=v[0];wp.left[1]=v[1];
    snprintf(wp.scene,sizeof(wp.scene),"%s",sv.name);
    wp.turns++;
    Con_DPrintf("Watch pace: the view turns from yaw %.0f pitch %.0f to yaw %.0f pitch %.0f\n",(double)from[1],
                (double)from[0],(double)to[1],(double)to[0]);
}
/* a frame of the turn: 1 handled (the automation waits: the move keys up, its frame not called, its clocks and the held
 * seconds moved on); 0 the turn ended because something else turned the view or the scene changed */
static int turn_frame(usercmd_t *cmd)
{
    float v[2];double d=realtime-wp.last;
    v[0]=cl.viewangles[PITCH];v[1]=cl.viewangles[YAW];
    if(strcmp(wp.scene,sv.name) || fabs(AW_WpAngle(v[0],wp.left[0]))>AW_WP_FOREIGN ||
       fabs(AW_WpAngle(v[1],wp.left[1]))>AW_WP_FOREIGN){
        wp.turning=0;
        Con_DPrintf("Watch pace: the turn ended there: the view was turned by something else or the scene changed\n");
        return 0;
    }
    if(AW_WpTurn(v,wp.want,pitch_rate(),yaw_rate(),host_frametime))wp.turning=0;
    V_StopPitchDrift();view_set(v);
    wp.left[0]=v[0];wp.left[1]=v[1];
    cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
    if(d>0){wp.turned_for+=d;AW_InteractHold(d);AW_ScriptHeld(d);}
    return 1;
}
/* the move hook while on: a turn under way takes the frame; else the automation runs (aw_debug.c walkto_move) and a
 * view it set further than a frame's turn becomes a turn */
static void paced_move(usercmd_t *cmd)
{
    float from[2],to[2];
    if(!AW_DialWindowActive())wp.dial=AW_DialWindowWords();   /* a conversation's words count from its opening */
    if(wp.turning && turn_frame(cmd)){wp.last=realtime;return;}
    wp.last=realtime;
    from[0]=cl.viewangles[PITCH];from[1]=cl.viewangles[YAW];
    if(move_before)move_before(cmd);
    to[0]=cl.viewangles[PITCH];to[1]=cl.viewangles[YAW];
    if(AW_WpBeyond(from,to,pitch_rate(),yaw_rate(),host_frametime)){
        turn_begin(from,to);
        cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;   /* the turn first, then the walk */
    }
}
/* aw_aim YAW PITCH, aw_aim actor: the view was set at once from FROM (pitch, yaw, roll) */
static void turned(const float *from)
{
    float f[2],t[2];
    f[0]=from[PITCH];f[1]=from[YAW];t[0]=cl.viewangles[PITCH];t[1]=cl.viewangles[YAW];
    if(AW_WpBeyond(f,t,pitch_rate(),yaw_rate(),host_frametime))turn_begin(f,t);
}
static int hold(void){return wp.turning || AW_ScriptBusy();}

static unsigned long text_hash(const char *t,int n)
{
    unsigned long h=2166136261UL;int i;
    for(i=0;i<n;i++){h^=(unsigned char)t[i];h=(h*16777619UL)&0xffffffffUL;}
    return h^(unsigned long)n;
}
/* the words shown and not read yet where a scripted press answers them (a message box, the book or scroll page, the
 * conversation's new text, and a notice over them); TAKE: they count as read from here; *WHAT names the first */
static int unread(int take,const char **what)
{
    int words=0,shown=0,n;const char *t,*first=NULL;unsigned long mark;
    if((mark=AW_MsgBoxScreenMark())!=0){
        shown=1;
        if(mark!=wp.box){words+=AW_WpWords(AW_MsgBoxText(),-1);first="the message box";if(take)wp.box=mark;}
    }
    if((n=AW_ReaderPageText(&t))>=0){
        shown=1;
        if((mark=text_hash(t,n))!=wp.page){
            words+=AW_WpWords(t,n);
            if(!first)first="the page";
            if(take)wp.page=mark;
        }
    }
    if(AW_DialWindowActive()){
        shown=1;
        if((mark=AW_DialWindowWords())!=wp.dial){
            words+=mark-wp.dial>100000UL?100000:(int)(mark-wp.dial);
            if(!first)first="the conversation";
            if(take)wp.dial=mark;
        }
    }
    if(shown){   /* the journal's "Your journal has been updated." and any notice over them, once */
        t=AW_UINoticeLatest(&mark);
        if(mark!=wp.notice && t && t[0] && AW_UISubtitleIs(t)){
            words+=AW_WpWords(t,-1);
            if(!first)first="the notice";
            if(take)wp.notice=mark;
        }
    }
    *what=first?first:"";
    return words;
}
/* dbg menudelay's question before a scripted key or button: the reading pause due in ms (0: none); TAKE: it is given */
static int reading_rest(int take)
{
    const char *what;int words=unread(take,&what),ms=AW_WpReadMs(words);
    if(take && ms>0){
        char line[200];
        wp.pauses++;wp.paused_for+=ms/1000.0;
        snprintf(line,sizeof(line),"Watch pace: a reading pause of %.1f s for %d words (%s) before the scripted press\n",
                 ms/1000.0,words,what);
        say(line);
    }
    return ms;
}

static void status(void)
{
    char line[600];
    if(!wp.on)
        snprintf(line,sizeof(line),"Watch pace: off (the automated view turns in one frame and scripted presses go at "
                 "once: full speed; not saved: a load and New Game set it off)\n");
    else
        snprintf(line,sizeof(line),"Watch pace: on: the automated walk, aim and fight turn the view at %.0f degrees a "
                 "second round and %.0f up and down (the turn keys' speed at most); a scripted press under text not read "
                 "yet (a message box, a conversation, a book or scroll page, the journal notice) waits 1 s for each %d "
                 "words of it, %.1f s at least and %.0f s at most; since it went on %lu turns (%.1f s) and %lu reading "
                 "pauses (%.1f s); not saved: a load and New Game set it off\n",(double)yaw_rate(),(double)pitch_rate(),
                 AW_WP_WORDS_PER_SECOND,AW_WP_READ_MIN_MS/1000.0,AW_WP_READ_MAX_MS/1000.0,wp.turns,wp.turned_for,
                 wp.pauses,wp.paused_for);
    say(line);
}
/* on: every hook set, what is shown now counts as read; off: every hook back as it was (a turn under way ends where
 * it is wanted, at once, as without the pace) */
static void watchpace_set(int on)
{
    if(on && !wp.on){
        unsigned long n=0;
        memset(&wp,0,sizeof(wp));
        wp.on=1;wp.last=realtime;
        wp.dial=AW_DialWindowWords();AW_UINoticeLatest(&n);wp.notice=n;
        if(aw_walkto_move!=paced_move){move_before=aw_walkto_move;aw_walkto_move=paced_move;}
        aw_watchpace_hold=hold;aw_menudelay_rest=reading_rest;aw_watchpace_turned=turned;
        aw_fight_watch_rate=yaw_rate()<pitch_rate()?yaw_rate():pitch_rate();
    }else if(!on && wp.on){
        if(wp.turning){V_StopPitchDrift();view_set(wp.want);}
        if(aw_walkto_move==paced_move)aw_walkto_move=move_before;
        aw_watchpace_hold=NULL;aw_menudelay_rest=NULL;aw_watchpace_turned=NULL;aw_fight_watch_rate=0;
        wp.on=0;wp.turning=0;
    }
    aw_remote_watch=wp.on;
}
static void command(void)
{
    char *w=Cmd_Argc()>1?Cmd_Argv(1):"";
    if(Cmd_Argc()>2 || (w[0] && Q_strcasecmp(w,"on") && Q_strcasecmp(w,"off"))){
        Con_Printf("dbg watchpace [on / off]: on, the automated walk, aim and fight turn the view at a player's rate and "
                   "a scripted press waits a reading pause for the text it answers; no argument: the status\n");
        return;
    }
    if(w[0])watchpace_set(!Q_strcasecmp(w,"on"));
    status();
}
int aw_watchpace_keep;   /* aw_watchpace.h: the script browser's chain keeps the pace over New Game and loads */
/* a game ends under the pace the chain keeps: a turn under way ends there (the view the new game or the load sets is
 * its own), the pace stays on */
static void watchpace_kept(void){wp.turning=0;}
/* New Game and dbg restartgame: off (debug state: a fresh start has none), unless the chain keeps it */
static void watchpace_reset(int new_game){(void)new_game;if(aw_watchpace_keep && wp.on)watchpace_kept();else watchpace_set(0);}
static unsigned long watchpace_digest(void)
{
    int s[2];
    s[0]=aw_watchpace_keep?0:wp.on;s[1]=wp.turning;   /* a pace the chain keeps is no state a game left behind */
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
static void watchpace_load_started(void)
{
    if(wp.on && aw_watchpace_keep)watchpace_kept();
    else if(wp.on){watchpace_set(0);Con_Printf("Watch pace: off (a load)\n");}
    if(load_before)load_before();
}
void AW_WatchPaceInit(void)
{
    Cmd_AddCommand("aw_watchpace",command);   /* dbg watchpace (TOOLKIT-LIVE-TEST-VIEW-73) */
    AW_ResetRegister("the watchable pace (dbg watchpace)",watchpace_reset,watchpace_digest);
    if(aw_save_load_started!=watchpace_load_started){load_before=aw_save_load_started;aw_save_load_started=watchpace_load_started;}
}
