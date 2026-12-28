/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stucktest.c: dbg stucktest, the engine side (aw_stucktest.h, DBG-STUCK-TEST-75). The test's rules are
 * aw_stucktest_rules.c; here the hooks:
 * - cl_input.c CL_SendMove: after the game's locks (AW_IntroMove), the move as sent (aw_stucktest_sent). While no
 *   test runs, auto's watch reads it (auto: a dbg goto / interact walk only; on: any move keys; off: the hook is
 *   NULL); while one runs, it says whether the test's keys reached the move.
 * - cl_input.c CL_SendMove, before the move hook (aw_debug.c walkto_move): while a test runs, it takes the frame
 *   (aw_stucktest_take): the walk, aw_aim follow and dbg view walk wait, their clocks and the step executor's held
 *   (AW_InteractHold, AW_ScriptHeld) as for dbg watchpace's turn; the test's keys go into the move as the player's keys
 *   would (cl_forwardspeed and the others, Shift scaling).
 *   Shift and the jump key are the player's own +speed and +jump commands; Shift is put back as the test found it.
 * - aw_exec.c: no script step starts while a test runs (aw_stucktest_hold); a STUCK fails the running step and stops
 *   the batch (AW_ExecStuck); a dbg goto / interact walk under way ends "failed: stuck" (AW_InteractStuck), or in the
 *   assisted lane (dbg lane, MSQ-ASSISTED-LANE-75) takes its teleport, declared, and the batch goes on.
 * Nothing here moves the player, writes his place or turns his view: the keys only. Not saved; the mode and the numbers
 * stay as set until the engine ends (a load or New Game ends a test under way: the scene changed). */
#include <string.h>
#include "quakedef.h"
#include "aw_format.h"
#include "aw_pathfind.h"
#include "aw_stucktest.h"

extern int (*aw_stucktest_take)(usercmd_t *cmd);          /* cl_input.c CL_SendMove: a test takes the frame */
extern void (*aw_stucktest_sent)(const usercmd_t *cmd);   /* cl_input.c CL_SendMove: the move after the game's locks */
extern int (*aw_stucktest_hold)(void);                    /* aw_exec.c: no step starts while it says 1 */
extern void (*aw_interact_frame)(usercmd_t *cmd);         /* aw_interact.c: a dbg goto / interact walk runs */
extern kbutton_t in_jump;                                 /* cl_input.c */
extern int con_asked_reply;                               /* console.c: printed with the debug text off too */
float AW_CombatPlayerFatigue(float *maximum);             /* aw_combat.c */
void AW_ScriptHeld(double seconds);                       /* aw_menudelay.c: the step executor's clocks stand still */
void AW_InteractHold(double seconds);                     /* aw_interact.c: the walk's clocks stand still */
int AW_InteractPlaceWords(char *out,int size);            /* aw_interact.c: the place as the debug HUD writes it */
const char *AW_InteractRefusal(void);                     /* aw_interact.c: the walk's last refusal, "" none */
int AW_InteractStuck(const char *detail);   /* aw_interact.c: the walk under way ends "failed: stuck" (0), or 1: it
                                            * took the assisted lane's teleport (MSQ-ASSISTED-LANE-75) */
void AW_ExecStuck(const char *line);                      /* aw_exec.c: the running step fails, the batch stops */
int AW_InteractFightBack(void);   /* aw_interact.c: 1 while the walk holds for its fight back or a rest (aw_interact.h) */

#define WHY 96
static struct {
    int mode;                         /* AW_ST_OFF, AW_ST_AUTO (set at the start), AW_ST_ON */
    float min;double limit;           /* the threshold (units) and the time limit (seconds) */
    aw_st_watch_t watch;double watch_last;char watch_scene[64];
    aw_st_test_t test;
    double last;char scene[64];       /* the last frame of the test; the scene it began in */
    int expect,arrived;               /* the test pressed move keys last frame; they reached the move (1), taken (0) */
    int speed_was,jump_down;          /* Shift as the test found it; the jump key down */
    float fatigue_start,fatigue_try,fatigue_max;
    char why[WHY];                    /* what began it */
    unsigned long tests,unstuck,stuck,held;
    char last_line[160];              /* the last verdict, short (the status line) */
} st;

static edict_t *player(void){return sv.active && svs.clients && svs.clients[0].edict?svs.clients[0].edict:NULL;}
static void say(const char *text){con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;}
static float fatigue(void){float m=0,f=AW_CombatPlayerFatigue(&m);st.fatigue_max=m;return f;}
static void place(char *out,int size){if(!AW_InteractPlaceWords(out,size))Q_snprintf(out,size,"no game");}
static void try_words(int i,char *out,int size){
    int dir,how;
    AW_StuckTryOf(i,&dir,&how);
    Q_snprintf(out,size,"%s %s",AW_StuckHowName(how),AW_StuckDirName(dir));
}
static void sent(const usercmd_t *cmd);
static int take(usercmd_t *cmd);
static int hold(void){return st.test.on;}
/* the hooks for the mode: the watch while not off or while a test runs; the frame and the steps' hold only in a test */
static void hooks(void){
    aw_stucktest_sent=st.mode!=AW_ST_OFF || st.test.on?sent:NULL;
    aw_stucktest_take=st.test.on?take:NULL;
    aw_stucktest_hold=st.test.on?hold:NULL;
}
/* Shift and the jump key back as the test found them (the walk's own run key held: Shift down again) */
static void keys_back(void){
    if(st.jump_down){Cbuf_AddText("-jump\n");st.jump_down=0;}
    if(((in_speed.state&1)!=0)!=st.speed_was)Cbuf_AddText(st.speed_was?"+speed\n":"-speed\n");
}

static void begin(const char *why){
    edict_t *p=player();aw_body_t body;char at[256],line[640];
    if(!p || st.test.on)return;
    AW_StuckTestStart(&st.test,st.min,st.limit);
    st.last=realtime;Q_snprintf(st.scene,sizeof(st.scene),"%s",sv.name);
    st.expect=0;st.arrived=-1;
    st.speed_was=(in_speed.state&1)!=0;st.jump_down=0;
    st.fatigue_start=st.fatigue_try=fatigue();
    Q_snprintf(st.why,sizeof(st.why),"%s",why);
    st.tests++;
    hooks();
    place(at,sizeof(at));
    AW_BodyStateOf(p,&body,0);
    Q_snprintf(line,sizeof(line),"Stuck test: begins (%s) at %s: walk, run and hop in 8 directions round the facing, "
               "more than %.0f units counts, %.0f s at most; body %s, fatigue %.0f of %.0f",st.why,at,
               (double)st.test.min,st.test.limit,AW_BodyStateName(body.state),(double)st.fatigue_start,
               (double)st.fatigue_max);
    say(line);
}
/* the test ends: V its verdict (AW_ST_UNSTUCK, AW_ST_STUCK, AW_ST_HELD; -1 ended without one, for WHY) */
static void finish(int v,const char *why){
    edict_t *p=player();aw_body_t body;char at[256],gains[400],line[1400],what[40],detail[360];
    const char *refusal;int i=st.test.unstuck_by;
    keys_back();
    st.test.on=0;st.watch.held=0;
    hooks();
    place(at,sizeof(at));
    switch(v){
    case AW_ST_UNSTUCK:
        st.unstuck++;try_words(i,what,sizeof(what));
        Q_snprintf(line,sizeof(line),"Stuck test: unstuck by try %d of %d, %s: %.1f units (more than %.0f) after %.1f "
                   "s; at %s; the run goes on",i+1,AW_ST_TRIES,what,(double)st.test.gain[i],(double)st.test.min,
                   st.test.time,at);
        say(line);
        Q_snprintf(st.last_line,sizeof(st.last_line),"unstuck by %s",what);
        break;
    case AW_ST_HELD:
        st.held++;
        Q_snprintf(line,sizeof(line),"Stuck test: no verdict: the game took the movement keys for %.0f s in a row (a "
                   "script's DisablePlayerControls, the opening, a window, a knock-down) at %s",AW_ST_HELD_SECONDS,at);
        say(line);
        Q_snprintf(st.last_line,sizeof(st.last_line),"no verdict: the game took the keys");
        break;
    case AW_ST_STUCK:
        /* DBG-STUCK-TEST-75: STUCK is a failure of its own, never a pass or an intervention: the line carries what a
         * report needs to find the spot again (the bug report schema's place rows: map, Interior or Exterior, cell,
         * region, local and global XYZ, facing and tilt), the body traced (inside a solid, fallen through, outside the
         * loaded collision), the fatigue (an exhausted runner hops less) and each try's gain; then the walk under way
         * ends and the step executor fails the running step and stops the batch (in the assisted lane: below) */
        st.stuck++;
        refusal=AW_InteractRefusal();
        if(p)AW_BodyStateOf(p,&body,1);else memset(&body,0,sizeof(body));
        AW_StuckGainWords(&st.test,gains,sizeof(gains));
        Q_snprintf(line,sizeof(line),"STUCK: no try moved him more than %.0f units in %.1f s (%d of %d tries made; "
                   "begun by %s): at %s; feet local %ld %ld %ld; body %s; fatigue %.0f of %.0f (%.0f at the start); "
                   "gains %s; the walker's last refusal: %s",(double)st.test.min,st.test.time,st.test.tries,AW_ST_TRIES,
                   st.why,at,(long)body.feet[0],(long)body.feet[1],(long)body.feet[2],AW_BodyStateName(body.state),
                   (double)fatigue(),(double)st.fatigue_max,(double)st.fatigue_start,gains,
                   refusal && refusal[0]?refusal:"none");
        say(line);
        Q_snprintf(st.last_line,sizeof(st.last_line),"STUCK at %.120s",at);
        /* the executor's step line keeps the place and the body (its detail is one console line with the step) */
        Q_snprintf(detail,sizeof(detail),"STUCK: no try moved him more than %.0f units; at %s; body %s",
                   (double)st.test.min,at,AW_BodyStateName(body.state));
        /* MSQ-ASSISTED-LANE-75: in the assisted lane (dbg lane) the goto or interact walk under way takes its teleport
         * instead (the STUCK line above is printed either way, and the run's own lines and done line say it was stuck)
         * and the batch goes on: up to 30faf5331 (v0.0.75-dev12) a STUCK stopped the batch in that lane too, so the
         * rungs after it stayed unchecked in the very pass meant to reach them (the lane's limits, read in its source
         * and reported; no run in play). With no walk under way, or in the honest lane, the step fails as before */
        if(!AW_InteractStuck(detail))AW_ExecStuck(detail);
        break;
    default:
        Q_snprintf(line,sizeof(line),"Stuck test: no verdict: %s",why?why:"ended");
        say(line);
        Q_snprintf(st.last_line,sizeof(st.last_line),"no verdict: %.100s",why?why:"ended");
        break;
    }
}
/* a try ended: its line (the gain, the body at its end, the fatigue before and after) */
static void try_line(int i){
    char what[40],line[200];float now=fatigue();
    if(i<0 || i>=AW_ST_TRIES || st.test.gain[i]<0)return;
    try_words(i,what,sizeof(what));
    Q_snprintf(line,sizeof(line),"Stuck test: try %d of %d, %s: %.1f units, body %s, fatigue %.0f -> %.0f",i+1,
               AW_ST_TRIES,what,(double)st.test.gain[i],AW_BodyStateName(st.test.state[i]),(double)st.fatigue_try,
               (double)now);
    say(line);
    st.fatigue_try=now;
}

/* cl_input.c CL_SendMove, while a test runs: its frame. 1: the frame is the test's (the move hook waits) */
static int take(usercmd_t *cmd){
    edict_t *p=player();aw_body_t body;aw_st_keys_t k;int v,before=st.test.try_no,dir,how;double d;float run;
    if(!st.test.on)return 0;
    if(!p || strcmp(st.scene,sv.name)){finish(-1,"the scene changed or the game ended during the test");return 0;}
    d=realtime-st.last;st.last=realtime;
    /* traced (two box traces a frame, only while a test runs): untraced, a box inside a solid or fallen under the
     * terrain reads GROUND or AIRBORNE from its flags, and a slide inside a solid would count as a gain */
    AW_BodyStateOf(p,&body,1);
    v=AW_StuckTestFrame(&st.test,p->v.origin,body.state,st.arrived,d,&k);
    if(d>0){AW_InteractHold(d);AW_ScriptHeld(d);}   /* the walk's and the step executor's clocks stand still */
    if(st.test.try_no!=before || v!=AW_ST_GOING)try_line(before);
    if(v!=AW_ST_GOING){
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        finish(v,NULL);
        return 1;
    }
    if(k.setup){   /* Shift for the try (a walk without it), the jump key for a hop: they reach the next frame */
        if(k.run && !(in_speed.state&1))Cbuf_AddText("+speed\n");
        else if(!k.run && (in_speed.state&1))Cbuf_AddText("-speed\n");
        AW_StuckTryOf(st.test.try_no,&dir,&how);
        if(how==AW_ST_HOP && !st.jump_down){Cbuf_AddText("+jump\n");st.jump_down=1;}
    }
    if(k.jump_up && st.jump_down){Cbuf_AddText("-jump\n");st.jump_down=0;}
    /* the move as CL_BaseMove makes it from the keys (Shift scales it by cl_movespeedkey) */
    run=k.run?cl_movespeedkey.value:1;
    cmd->forwardmove=k.forward>0?cl_forwardspeed.value*run:k.forward<0?-cl_backspeed.value*run:0;
    cmd->sidemove=k.side*cl_sidespeed.value*run;
    cmd->upmove=0;
    st.expect=k.forward || k.side;st.arrived=-1;
    return 1;
}
/* cl_input.c CL_SendMove, after the game's locks: the move as sent */
static void sent(const usercmd_t *cmd){
    edict_t *p;int held=cmd->forwardmove!=0 || cmd->sidemove!=0 || cmd->upmove!=0;double d;
    if(st.test.on){if(st.expect)st.arrived=held;return;}
    /* DBG-STUCK-TEST-75: auto watches the automated walk only (dbg goto / interact), never a script's own held keys,
     * which a collision test presses into a wall on purpose, nor the player's own hands; on watches those too */
    if(st.mode==AW_ST_OFF || (st.mode==AW_ST_AUTO && !aw_interact_frame) || !(p=player())){st.watch.held=0;return;}
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: nor while the walk holds for its fight back or a rest (aw_interact.h
     * AW_InteractFightBack): the fight's keys press against a foe, which is no stuck walk */
    if(st.mode==AW_ST_AUTO && AW_InteractFightBack()){st.watch.held=0;st.watch_last=realtime;return;}
    d=realtime-st.watch_last;st.watch_last=realtime;
    if(strcmp(st.watch_scene,sv.name)){Q_snprintf(st.watch_scene,sizeof(st.watch_scene),"%s",sv.name);st.watch.held=0;}
    if(AW_StuckWatch(&st.watch,held,p->v.origin,d,st.min)){
        char why[WHY];
        Q_snprintf(why,sizeof(why),"%s: the move keys held %.0f s without %.0f units",AW_StuckModeName(st.mode),
                   AW_ST_AUTO_SECONDS,(double)st.min);
        begin(why);
    }
}

static void status(void){
    char line[800],now[120];
    now[0]=0;
    if(st.test.on){
        char what[40];try_words(st.test.try_no,what,sizeof(what));
        Q_snprintf(now,sizeof(now),"; under way: try %d of %d (%s), %.1f s",st.test.try_no+1,AW_ST_TRIES,what,
                   st.test.time);
    }
    Q_snprintf(line,sizeof(line),"Stuck test: %s (%s), more than %.0f units counts, %.0f s at most; since the start "
               "%lu tests: %lu unstuck, %lu stuck, %lu without a verdict%s%s%s",AW_StuckModeName(st.mode),
               st.mode==AW_ST_OFF?"it never begins by itself":st.mode==AW_ST_ON?"any move keys held 3 s without "
               "the threshold's gain begin it, the player's and a script's too":"a dbg goto or interact walk that "
               "holds the move keys 3 s without the threshold's gain begins it",(double)st.min,st.limit,st.tests,
               st.unstuck,st.stuck,st.held,st.last_line[0]?"; the last: ":"",st.last_line,now);
    say(line);
}
static void usage(void){
    Con_Printf("dbg stucktest [on / off / auto / now] [UNITS [SECONDS]]: am I stuck? A walk, a run and a hop in 8 "
               "directions by the player's own keys; the first that moves him more than UNITS (%.0f to %.0f, "
               "default %.0f) ends it, none within SECONDS (%.0f to %.0f, default %.0f) is STUCK, a failure. auto "
               "(default): it begins when a dbg goto or interact walk holds the keys 3 s without moving; on: any "
               "held keys; off: never; now: at once. No argument: the status\n",(double)AW_ST_MIN_LOW,
               (double)AW_ST_MIN_HIGH,(double)AW_ST_MIN_DEFAULT,AW_ST_SECONDS_LOW,AW_ST_SECONDS_HIGH,
               AW_ST_SECONDS_DEFAULT);
}
static void command(void){
    int argc=Cmd_Argc(),mode=-1;float min=st.min;double limit=st.limit;char *w;
    if(argc<2){status();return;}
    w=Cmd_Argv(1);
    if(!Q_strcasecmp(w,"on"))mode=AW_ST_ON;
    else if(!Q_strcasecmp(w,"off"))mode=AW_ST_OFF;
    else if(!Q_strcasecmp(w,"auto"))mode=AW_ST_AUTO;
    else if(Q_strcasecmp(w,"now")){usage();return;}   /* now: the test at once, below */
    if(argc>4){usage();return;}
    if(argc>=3){
        min=Q_atof(Cmd_Argv(2));
        if(!(min>=AW_ST_MIN_LOW && min<=AW_ST_MIN_HIGH)){usage();return;}
    }
    if(argc>=4){
        limit=Q_atof(Cmd_Argv(3));
        if(!(limit>=AW_ST_SECONDS_LOW && limit<=AW_ST_SECONDS_HIGH)){usage();return;}
    }
    st.min=min;st.limit=limit;
    if(mode>=0){
        st.mode=mode;st.watch.held=0;
        if(mode==AW_ST_OFF && st.test.on)finish(-1,"dbg stucktest off");
        hooks();
        status();
        return;
    }
    if(!player()){say("Stuck test: no game: nothing to test");return;}
    if(st.test.on){say("Stuck test: one is under way already");return;}
    begin("dbg stucktest now");
}
void AW_StuckTestInit(void)
{
    Cmd_AddCommand("aw_stucktest",command);   /* dbg stucktest (DBG-STUCK-TEST-75) */
    st.mode=AW_ST_AUTO;st.min=AW_ST_MIN_DEFAULT;st.limit=AW_ST_SECONDS_DEFAULT;
    hooks();
}
