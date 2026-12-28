/* SPDX-License-Identifier: GPL-2.0-or-later
 * The walk's fight back and its end, on the real engine glue (engine/aga/src/aw_fight.c, linked whole with its rules):
 * a dbg goto walk attacked by a reachable hostile starts dbg fightallhostiles once (AW_FightBackStart); when the walk
 * ends (dbg goto stop, dbg interact stop, a failed or finished walk: aw_interact.c fb_off calls AW_FightBackEnd, and
 * AW_InteractFightBack turns 0) that fighter ends with its held keys let go, and no further movement or attack input
 * comes once the game has the keys again. A run that was going already (dbg fightallhostiles on) is never the walk's.
 *
 * The world is a fixture: one player and one hostile cliff racer on a small map, the player's hands ready (or in a
 * swing), the combat layer saying the racer fights him. The command buffer is captured: every key the fight presses
 * or lets go is in it. tests/test_fightback_glue.py builds it, with weak stand-ins (each returns 0) generated for the
 * engine functions aw_fight.c calls and this file does not define. */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_fight.h"
#include "aw_aimpoint.h"
#include "aw_interact.h"
#include <stdarg.h>
#include <ctype.h>

/* ---- the engine's data aw_fight.c reads ---- */
server_t sv;
server_static_t svs;
client_state_t cl;
keydest_t key_dest;
double realtime,host_frametime;
char *pr_strings;
void (*aw_fight_frame)(void);   /* aw_exec.c's: the executor's frame calls it */

static edict_t ed[4];
static client_t client;
static char strings[128];
static int s_creature,s_racer,s_racer_id;
static eval_t field_ref,field_id,field_hand,field_goal;
static float hand_state;        /* the player's hands: 2 ready, 3 in a swing */
static int walk_holds;          /* aw_interact.c AW_InteractFightBack: a walk holds for its fight back */
static int hostile_on=1;

/* an engine tree before the walk's fighter was told apart (AMIWIND_RUNTIME_SOURCE, the control): its start takes no
 * owner and there is no end of it to call; the same checks then show what that tree does */
#ifdef AW_FIGHT_BACK_OWNED
#define FB_START(w,s,o) AW_FightBackStart(w,s,o)
#define FB_END(o) AW_FightBackEnd(o)
#else
#define FB_START(w,s,o) (*(o)=1,AW_FightBackStart(w,s))
#define FB_END(o) ((void)(o))
#endif
static int add_string(int *at,const char *s){int r=*at;strcpy(strings+*at,s);*at+=(int)strlen(s)+1;return r;}

/* ---- what the fight reads of the game ---- */
edict_t *EDICT_NUM(int n){return n>=0 && n<4?&ed[n]:&ed[0];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ed);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e==&ed[2] && !strcmp(name,"aw_ref"))return &field_ref;
    if(e==&ed[2] && !strcmp(name,"aw_source_id"))return &field_id;
    if(e==&ed[1] && !strcmp(name,"aw_hand_state")){field_hand._float=hand_state;return &field_hand;}
    if(e==&ed[1] && !strcmp(name,"aw_hand_goal"))return &field_goal;
    return NULL;
}
int AW_CombatFighterEdicts(struct edict_s **out,int max){if(!hostile_on || max<1)return 0;out[0]=&ed[2];return 1;}
int AW_CombatSlotState(edict_t *e,float *health){(void)e;if(health)*health=40;return hostile_on?1:0;}
struct edict_s *AW_CombatTargetOf(struct edict_s *e,int *fights){(void)e;if(fights)*fights=hostile_on;return &ed[1];}
int AW_ActorIsDead(struct edict_s *e){(void)e;return 0;}
int AW_ActorIsAlive(struct edict_s *e){(void)e;return 1;}
float AW_ActorHealth(struct edict_s *e){(void)e;return 40;}
int AW_AimPointOf(struct edict_s *e,aw_aimpoint_t *out){
    memset(out,0,sizeof(*out));VectorCopy(e->v.origin,out->point);out->point[2]+=22;return 1;
}
int AW_InspectTargetPast(int *edict,float *focal,int (*pass)(struct edict_s *e)){
    (void)pass;if(edict)*edict=2;if(focal)VectorCopy(ed[2].v.origin,focal);return 1;
}
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how){(void)p;if(gap)*gap=0;if(how)*how="the cone";return &ed[2];}
float AW_CombatReach(const aw_combat_settings_t *s,const aw_fighter_t *f){(void)s;(void)f;return 160;}   /* 40 map units */
int AW_IntroButtons(int which){(void)which;return 0xffff;}
int AW_ControlAllowed(int controls){(void)controls;return 1;}
int AW_InteractFightBack(void){return walk_holds;}
int AW_InteractRestMay(void){return 1;}

/* nothing in the way of any trace: the open floor of the fixture */
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;(void)start;(void)mins;(void)maxs;(void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);return t;
}
int Q_strcasecmp(char *s1,char *s2){
    for(;;s1++,s2++){int a=tolower((unsigned char)*s1),b=tolower((unsigned char)*s2);if(a!=b)return a-b;if(!a)return 0;}
}
/* ---- the command buffer and the console ---- */
static char cbuf[16384];static int cbuf_n;
void Cbuf_AddText(char *text){int n=(int)strlen(text);if(cbuf_n+n<(int)sizeof(cbuf)){memcpy(cbuf+cbuf_n,text,n);cbuf_n+=n;cbuf[cbuf_n]=0;}}
void Con_Printf(char *fmt,...){va_list a;printf("  | ");va_start(a,fmt);vprintf(fmt,a);va_end(a);}
void Con_DPrintf(char *fmt,...){(void)fmt;}
static xcommand_t all_command;static const char *argv_now[4];static int argc_now;
void Cmd_AddCommand(char *name,xcommand_t f){if(!strcmp(name,"aw_fightallhostiles"))all_command=f;}
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int arg){return arg>=0 && arg<argc_now?(char *)argv_now[arg]:"";}

static int passed,failed;
static void check(int ok,const char *what){printf("%s  %s\n",ok?"PASS":"FAIL",what);if(ok)passed++;else failed++;}
/* the captured buffer from MARK on holds TEXT */
static int has(int mark,const char *text){return strstr(cbuf+mark,text)!=NULL;}
static int presses(int mark){return has(mark,"+forward") || has(mark,"+back") || has(mark,"+moveleft") ||
                                    has(mark,"+moveright") || has(mark,"+attack") || has(mark,"+aw_alt");}

static void world(float gap_x,float hands){
    int at=1;
    memset(ed,0,sizeof(ed));memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(&cl,0,sizeof(cl));
    memset(strings,0,sizeof(strings));
    s_creature=add_string(&at,"aw_creature");s_racer=add_string(&at,"Cliff Racer");s_racer_id=add_string(&at,"cliff racer");
    pr_strings=strings;
    sv.active=1;sv.num_edicts=3;Q_strcpy_bounded(sv.name,"fixture",sizeof(sv.name));
    svs.maxclients=1;svs.clients=&client;client.edict=&ed[1];
    ed[1].v.maxs[0]=16;ed[1].v.view_ofs[2]=22;ed[1].v.health=100;   /* alive (quakedef.h AW_PlayerDead) */
    ed[2].v.classname=s_creature;ed[2].v.netname=s_racer;ed[2].v.origin[0]=gap_x;ed[2].v.maxs[0]=16;ed[2].v.maxs[2]=32;
    field_ref._float=101;field_id.string=s_racer_id;field_goal._float=1;hand_state=hands;
    key_dest=key_game;host_frametime=.05;hostile_on=1;
}
static void frames(int n){int i;for(i=0;i<n;i++){realtime+=host_frametime;if(aw_fight_frame)aw_fight_frame();}}
static void typed(const char *a1){argv_now[0]="aw_fightallhostiles";argv_now[1]=a1;argc_now=2;all_command();}

/* the walk's fight back during HANDS (2 pursuit, 3 a held swing) at GAP, then the walk's end by WAY (1 the walk's
 * own end, AW_FightBackEnd as aw_interact.c fb_off calls it; 0 only no walk holding any more) during the console */
static void owned_run(const char *name,float gap,float hands,int way){
    char line[160],why[160];unsigned owned=0;int mark,ok;
    printf("-- %s\n",name);
    world(gap,hands);walk_holds=1;cbuf_n=0;cbuf[0]=0;
    ok=FB_START(why,sizeof(why),&owned);
    Q_snprintf(line,sizeof(line),"%s: the walk's fight back starts and is the walk's own (run %u)",name,owned);
    check(ok && owned!=0 && AW_FightBackRunning(),line);
    frames(30);   /* the next look takes the racer, then it is fought */
    if(hands==3)Q_snprintf(line,sizeof(line),"%s: a swing held (+attack in the buffer)",name);
    else Q_snprintf(line,sizeof(line),"%s: the pursuit walks in (+forward in the buffer)",name);
    check(hands==3?has(0,"+attack"):has(0,"+forward"),line);
    /* dbg goto stop typed: the console has the keys while the command runs */
    key_dest=key_console;mark=cbuf_n;
    walk_holds=0;
    if(way)FB_END(owned);
    frames(1);
    Q_snprintf(line,sizeof(line),"%s: its held keys let go (%s)",name,hands==3?"-attack":"-forward");
    check(has(mark,hands==3?"-attack":"-forward"),line);
    Q_snprintf(line,sizeof(line),"%s: no fighter the walk started is left (fight back not running, no fight frame)",name);
    check(!AW_FightBackRunning() && aw_fight_frame==NULL,line);
    /* the console closed: the game has the keys again; the hostile still alive and at him */
    key_dest=key_game;mark=cbuf_n;
    frames(60);
    Q_snprintf(line,sizeof(line),"%s: no movement or attack input after the stop, over 60 frames with the keys",name);
    check(!presses(mark),line);
    FB_END(owned);   /* a second end of the same run changes nothing */
    check(!AW_FightBackRunning(),"... and a second end of it changes nothing");
}

int main(void){
    char why[160];unsigned owned=1;int mark;
    setvbuf(stdout,NULL,_IONBF,0);   /* every line out before anything goes wrong */
    AW_FightInit();
    check(all_command!=NULL,"dbg fightallhostiles is registered");
    owned_run("stop during the pursuit, the walk's own end",400,2,1);
    owned_run("stop during a held swing, the walk's own end",30,3,1);
    owned_run("stop during the pursuit, no walk holding any more",400,2,0);
    owned_run("stop during a held swing, no walk holding any more",30,3,0);
    /* a run already going (dbg fightallhostiles on, typed): the walk's fight back takes it as it is, never its own */
    printf("-- a run already going\n");
    world(400,2);walk_holds=0;cbuf_n=0;cbuf[0]=0;
    typed("on");
    check(AW_FightBackRunning() || aw_fight_frame!=NULL,"dbg fightallhostiles on runs");
    walk_holds=1;
    check(FB_START(why,sizeof(why),&owned) && owned==0,"the walk's fight back: the run going takes the foe, "
          "not the walk's (owned 0)");
    frames(30);
    check(has(0,"+forward"),"the run going fights (+forward)");
    key_dest=key_console;walk_holds=0;FB_END(owned);frames(1);
    key_dest=key_game;mark=cbuf_n;frames(30);
    check(aw_fight_frame!=NULL && presses(mark),"after the walk's end the run going still fights (the player's own run)");
    typed("off");
    /* the walk's own run, replaced by one typed: the typed one is kept */
    printf("-- the walk's run replaced by a typed one\n");
    world(400,2);walk_holds=1;cbuf_n=0;cbuf[0]=0;
    check(FB_START(why,sizeof(why),&owned) && owned!=0,"the walk's fight back starts (its own)");
    frames(5);
    typed("on");   /* the run going stops for this one: a new run, the player's */
    walk_holds=0;FB_END(owned);
    key_dest=key_game;mark=cbuf_n;frames(30);
    check(aw_fight_frame!=NULL && presses(mark),"the typed run that replaced it is kept after the walk's end");
    typed("off");
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed?1:0;
}
