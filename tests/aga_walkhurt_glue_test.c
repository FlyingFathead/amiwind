/* SPDX-License-Identifier: GPL-2.0-or-later
 * A walk never travels on hurt after dbg autorest's recovery fails, on the real engine glue (PLAYTHROUGH-HEALTH-CHECK-REST-77
 * round 3): engine/aga/src/aw_interact.c (dbg goto, dbg interact, dbg lane) and engine/aga/src/aw_fight.c (dbg autorest,
 * the walk's fight back) linked whole with their rules, around a fixture world. Only the commands are typed and only
 * what reaches the game is read: the captured command buffer (every key and command a run sends: +speed, aw_tp_id,
 * aw_teleport), the console lines, and the move each frame leaves in the player's usercmd.
 *
 * 1. THE WAY OUT IS ASKED BEFORE IT IS SENT. Dbg autorest at 60 of 100 after a fight, its rest refused where only Wait
 *    is offered (BLOCKED). Then, in the assisted lane: a goto of a record in another scene (the teleport fallback through
 *    the keys stage), a run to a point in the room, a run to a point of the open world on another map (the way over the
 *    map borders): no teleport command and no run key sent, one failed done line each. A use in reach where he stands (a
 *    bed, a shrine: no travel) goes on.
 * 2. A RECOVERY A WALK GAVE UP ON STAYS GIVEN UP. Its rest under way and never ending: the walk holds for it for its
 *    AW_IX_REST_WAIT, then ends failed. The same walk started again at once (the same fight's request, still hurt): no
 *    run key, no new hold, one failed done line, as often as it is started; healed by a potion it walks, and with dbg
 *    autorest turned off it walks.
 * 3. A FIGHTER THE WALK CANNOT KEEP ENDS THE WALK. Nine fighters at him that a fight back leaves alive (out of its
 *    reach): eight are kept, the ninth ends the walk, named; nothing is fought or walked after it.
 * ROUND 4 (the review of 0bb5cda68e):
 * 4. HIS OWN LEVITATE IS ASKED BEFORE IT IS USED. After the refused rest at 60 of 100, a use of a target straight
 *    overhead in the room, out of reach, no path, magic any, a Levitate potion carried and no Telekinesis: nothing of
 *    his is used (the counted start of his own magic, its potion), no move, one failed done line.
 * 5. A RECOVERY STILL PENDING IS WAITED FOR. The assisted lane's teleport of a record in another scene typed just after
 *    the last fighter left, still hurt, inside dbg autorest's settle: no command and no key while it is pending; then
 *    the rest refused (only Wait): one failed done line and still nothing sent; or the rest under way and then healed:
 *    the teleport's command sent once.
 * 6. A USE IN REACH: A BED GOES ON, A DOOR DOES NOT. After the refused rest: the bed in reach is used (the use key's
 *    press and its release, the rest window it opens as the done line's outcome), no way out sent before he is healed in
 *    it, and the walk after it sets out once he is healed (100 of 100); a shrine in reach heals him by its effect, its
 *    done line names it; a load door in reach is not used (no use key), one failed done line. The fixture applies each
 *    frame's move (the walk speed set), so "no move" counts, and a walk that sets out is seen moving.
 * 7. A FIGHT THE HOLD CANNOT FIGHT BACK IS HELD FOR. In a rest hold, hurt, a new fighter at him (not a kept one) while a
 *    window is over the game: the hold goes on, no release; once the game has the keys again it is fought back.
 * ROUND 5 (the review of d0b19ef832):
 * 8. A FIGHT ON WHEN A WAY SETS OUT IS FOUGHT BACK FIRST. The assisted lane's teleport typed at 60 of 100 while fighter
 *    9001, not kept (a fresh run keeps none), fights him: after the run's first frame no teleport command and no run
 *    key, its fight back started; the fighter gone before it ends (not kept), then the rest refused: one failed done
 *    line, nothing sent; or healed: the teleport once. The positive control: the fighter still at him through the fight
 *    back, kept by it: every fighter at him kept, the way goes once, hurt (the one exception).
 *
 * THE LEAF OF A HINGED DOOR (its own mode, "leaf": DBG-GOTO-HINGED-DOOR-NAMED-MAP-74): dbg interact on a hinged door is
 * its real use, and the door here turns as aw_hinged_door.c turns it (90 degrees in a second, held while the player
 * stands in its swing, turning on by itself once he does not; its open flag set at the press, aw_door_open). The door
 * is told open, or closed, only when its leaf rests there: out of its swing; held against the player, who steps back
 * out of it by the back key; held with no room to step back, or by somebody else, the run ending "failed: obstructed".
 *
 * tests/test_fightback_glue.py builds it, with weak stand-ins (each returns 0) generated for the engine functions the
 * linked files call and this file does not define. AMIWIND_RUNTIME_SOURCE selects another engine tree: the control. */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_fight.h"
#include "aw_aimpoint.h"
#include "aw_interact.h"
#include "aw_listbox.h"
#include "aw_character.h"
#include "aw_rest.h"
#include "aw_exec.h"
#include "aw_world.h"
#include "aw_ownmagic.h"
#include "aw_move.h"
#include "aw_activate.h"
#include "aw_hinged_door.h"
#include "aw_security.h"
#include "aw_effects.h"
#include <stdarg.h>
#include <ctype.h>

/* ---- the engine's data the linked files read ---- */
server_t sv;
server_static_t svs;
client_state_t cl;
client_static_t cls;
keydest_t key_dest;
double realtime,host_frametime;
int host_framecount;
char *pr_strings;
void (*aw_fight_frame)(void);   /* aw_exec.c's: the executor's frame calls it */
extern void (*aw_interact_frame)(usercmd_t *cmd);   /* aw_interact.c's: a run going, else NULL (aw_debug.c calls it) */
aw_character_t aw_character;
cvar_t cl_forwardspeed,cl_movespeedkey;   /* the walk's speed (round 4: set in main, so a walk's move is seen) */

static edict_t ed[4];
static client_t client;
static char strings[128];
static int s_player;
static eval_t field_hand,field_goal;
static int where_now=2;          /* aw_hud.c AW_HudPlayerCell: 1 the open world, 2 a room */
static int fighters;             /* fighters at him (aw_combat.c AW_CombatPlayerFighter) */
static int rest_answer=AW_REST_HEALED_WAIT_ONLY,resting;   /* aw_wait.c: the rest window's answer, its rest under way */
static const char *screen_now="game";   /* aw_remote.c AW_RemoteScreen: "rest" while the bed's rest window is up */
static unsigned focus_ref;       /* the use key's focus (aw_scene.c): that placement's reference, 0 nothing */
static int focus_door;           /* ... and it is a load door (AW_FOCUS_DOOR), else a thing (AW_FOCUS_THING) */
static int bed_mark=-1,bed_open; /* the bed's use: the command buffer's length when its run began; its window opened */
static int shrine_mark=-1,shrine_used;   /* the shrine's use (79): its Restore Health lands on him and heals him */
/* a hinged door 20 units in front of his eye (reference 99), as aw_hinged_door.c keeps one: LEAF_IN it is here; how
 * far it is open, its turn, held against the player; the open flag, set at the press (use_door calls aw_door_open).
 * He stands in its swing past LEAF_EDGE on X, where it cannot pass LEAF_STOP degrees; LEAF_OTHER: somebody else stands
 * there instead (not told as held); LEAF_WALL: a wall behind him, so no step back; LEAF_BACK: its turn reversed once
 * it is that far (somebody else's use) */
static int leaf_in,leaf_dir,leaf_held,leaf_flag,leaf_uses,leaf_other,leaf_wall,leaf_mark,leaf_subtitles;
static float leaf_amount,leaf_edge,leaf_stop,leaf_back;
/* his own magic (aw_ownmagic.c): a Levitate potion carried, no Telekinesis. MAGIC_USED counts what a start uses (the real
 * one drinks the potion or presses the attack key in its first frame: aw_ownmagic.c drink_it, OM_READY), its drink
 * marked in the command buffer; LEVITATING once it is on him */
static int magic_used,levitating,om_state;
static void healed_now(void){ed[1].v.health=100;aw_character.current[0]=100;}   /* his health at its maximum */

static int add_string(int *at,const char *s){int r=*at;strcpy(strings+*at,s);*at+=(int)strlen(s)+1;return r;}
edict_t *EDICT_NUM(int n){return n>=0 && n<4?&ed[n]:&ed[0];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ed);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e==&ed[1] && !strcmp(name,"aw_hand_state")){field_hand._float=2;return &field_hand;}   /* hands ready */
    if(e==&ed[1] && !strcmp(name,"aw_hand_goal")){field_goal._float=1;return &field_goal;}
    return NULL;
}
/* fighter N of the player's: reference 9001 + N, 600 + 40 N units away; alive and at him for as long as FIGHTERS says */
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference){
    static char name[16][32];
    if(n<0 || n>=fighters || n>=16)return NULL;
    Q_snprintf(name[n],sizeof(name[n]),"Fixture Fighter %d",n+1);
    if(distance)*distance=600.0f+40.0f*(float)n;
    if(pure_water)*pure_water=0;
    if(reference)*reference=9001ul+(unsigned long)n;
    return name[n];
}
int AW_RestHealedBegin(char *why,int size){
    if(why && size>0)Q_snprintf(why,size,rest_answer==AW_REST_HEALED_WAIT_ONLY?"the fixture's room offers only Wait":
                                "the fixture's rest");
    if(rest_answer==AW_REST_HEALED_STARTED)resting=1;
    return rest_answer;
}
int AW_RestHealedBusy(void){return resting;}
int AW_RestHealedAllHours(void){return 0;}
const char *AW_RemoteScreen(void){return screen_now;}
int AW_SceneFocusKind(void){return leaf_in?AW_FOCUS_HINGED:!focus_ref?AW_FOCUS_NONE:focus_door?AW_FOCUS_DOOR:AW_FOCUS_THING;}
unsigned AW_PlacedAimReference(void){return focus_door?0:focus_ref;}
int AW_SceneAimedLoadDoor(unsigned *reference,float origin[3],char *name,int size){
    (void)origin;if(name && size>0)name[0]=0;
    if(reference)*reference=focus_door?focus_ref:0;
    return focus_door && focus_ref;
}
/* the one hinged door, only in the leaf scenes: every other door here is a load door */
int AW_HingedDoorRow(unsigned reference){return leaf_in && reference==99?0:-1;}
int AW_HingedDoorAimed(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *story){
    (void)origin;(void)level;(void)original;(void)story;
    if(name && size>0)name[0]=0;
    if(reference)*reference=leaf_in?99:0;
    return leaf_in;
}
int AW_HingedDoorPose(unsigned reference,float *amount,int *dir,int *held){
    if(!leaf_in || reference!=99)return 0;
    if(amount)*amount=leaf_amount;
    if(dir)*dir=leaf_dir;
    if(held)*held=leaf_held;
    return 1;
}
extern int (*aw_use_gate)(void);   /* the run's send check, asked by the use key's own command (cl_input.c) */
static int leaf_open(unsigned reference,int set){(void)reference;if(set>=0)leaf_flag=set;return leaf_flag;}
int (*aw_door_open)(unsigned reference,int set)=leaf_open;
/* the leaf's frame (aw_hinged_door.c use_door, AW_HingedDoorTick): the use key's command, then its turn */
static void leaf_frame(int uses){
    float next;int blocked;
    if(!leaf_in)return;
    if(uses>leaf_uses && aw_use_gate && !aw_use_gate())leaf_uses=uses;   /* the key dropped */
    if(uses>leaf_uses){leaf_uses=uses;leaf_dir=leaf_dir?-leaf_dir:leaf_amount>0?-1:1;leaf_flag=leaf_dir>0;}
    if(leaf_back && leaf_dir>0 && leaf_amount>=leaf_back){leaf_dir=-1;leaf_flag=0;leaf_back=0;}
    if(!leaf_dir)return;
    next=leaf_amount+90.0f*(float)host_frametime*leaf_dir;
    if(next>90)next=90;
    if(next<0)next=0;
    blocked=(leaf_other || ed[1].v.origin[0]>leaf_edge) &&
            (leaf_dir>0?next>leaf_stop && leaf_amount<=leaf_stop:next<leaf_stop && leaf_amount>=leaf_stop);
    if(blocked){
        if(!leaf_other){if(!leaf_held)leaf_subtitles++;leaf_held=1;}
        return;
    }
    leaf_held=0;leaf_amount=next;
    if((leaf_dir>0 && next>=90) || (leaf_dir<0 && next<=0))leaf_dir=0;
}
/* the notice lines shown so far (aw_ui.c): none in the fixture (the count written, as the game's does) */
const char *AW_UINoticeLatest(unsigned long *count){if(count)*count=0;return "";}
/* the player's active magic effects (aw_effects.c): the shrine's Restore Health once it was used */
int AW_EffectsList(uint32_t owner,aw_effect_info_t *out,int max){
    if(!shrine_used || max<1 || owner!=AW_ACTOR_PLAYER_REF)return 0;
    memset(out,0,sizeof(*out));
    out->owner=owner;out->effect=75;out->arg=-1;out->source=1;out->magnitude=40;out->left=5;out->kind=0;
    return 1;
}
int AW_OwnMagicHas(int effect,float need,const aw_om_allow_t *allow,char *why,int size){
    int has=allow->policy!=AW_OM_ACTIVE && effect==AW_InteractMagicEffect(AW_IX_MAGIC_LEVITATE);
    (void)need;
    if(why && size>0)Q_snprintf(why,size,"%s",has?"":"he has no spell, item, scroll or potion of it");
    return has;
}
int AW_OwnMagicStart(int effect,float need,const aw_om_allow_t *allow,const char *who,char *why,int size){
    (void)who;
    if(!AW_OwnMagicHas(effect,need,allow,why,size))return 0;
    magic_used++;Cbuf_AddText("fixture: the potion Fixture Levitation drunk\n");
    levitating=1;om_state=AW_OM_LANDED;
    return 1;
}
int AW_OwnMagicState(void){return om_state;}
const char *AW_OwnMagicSaid(void){return om_state?"the potion Fixture Levitation drunk":"";}
void AW_OwnMagicEnd(void){om_state=AW_OM_IDLE;}
int AW_MoveLevitating(float *speed,const char **why){
    if(speed)*speed=levitating?120.0f:0;
    if(why)*why=levitating?"":"no Levitate on him";
    return levitating;
}
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    if(where_now==1){if(x)*x=-2;if(y)*y=-9;if(region)*region="Fixture Region";}
    if(id && size>0)Q_snprintf(id,size,where_now==1?"Fixture Exterior":"Fixture Room");
    return where_now;
}
/* the open world's units are the map's own in the fixture: every place converts */
int AW_SourceToWorld(const char *map,const float *global,float *local){(void)map;VectorCopy(global,local);return 1;}
/* the map in play's own placements: 4242 in another room, 77 a bed 20 units in front of his eye, 88 a load door there,
 * 7878 a shelf straight over his head, 378 above his eye */
int AW_TpMapRow(unsigned long reference,aw_tp_place_t *row,char *words,int size){
    memset(row,0,sizeof(*row));
    if(words && size>0)Q_snprintf(words,size,"the fixture's placement");
    if(reference!=4242 && reference!=77 && reference!=79 && reference!=88 && reference!=7878 &&
       !(leaf_in && reference==99))return 0;
    row->reference=reference;row->kind=reference==88 || reference==99?AW_TPI_DOOR:AW_TPI_ACTIVATOR;row->layer=0;row->flags=AW_TP_MAPROW;
    if(reference==4242){
        Q_snprintf(row->map,sizeof(row->map),"fixture_elsewhere");Q_snprintf(row->id,sizeof(row->id),"fixture_far_thing");
        row->x=100;row->y=200;row->z=0;
        return 1;
    }
    Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);
    Q_snprintf(row->id,sizeof(row->id),"%s",reference==77?"fixture_bed":reference==79?"fixture_shrine":
               reference==88?"fixture_door":reference==99?"fixture_leaf":"fixture_shelf");
    if(reference==7878){row->x=0;row->y=0;row->z=400;}
    else{row->x=20;row->y=0;row->z=22;}
    return 1;
}
float AW_ActivateDistance(void){return 48;}
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir){(void)reference;(void)eye;(void)dir;return -1;}
/* nothing in the way of any trace: the open floor of the fixture */
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;(void)start;(void)mins;(void)maxs;(void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);return t;
}
int Q_strcasecmp(char *s1,char *s2){
    for(;;s1++,s2++){int a=tolower((unsigned char)*s1),b=tolower((unsigned char)*s2);if(a!=b)return a-b;if(!a)return 0;}
}

/* ---- the command buffer, the console and the commands ---- */
static char cbuf[65536];static int cbuf_n;
void Cbuf_AddText(char *text){int n=(int)strlen(text);if(cbuf_n+n<(int)sizeof(cbuf)){memcpy(cbuf+cbuf_n,text,n);cbuf_n+=n;cbuf[cbuf_n]=0;}}
static char con[1<<20];static int con_n;
void Con_Printf(char *fmt,...){
    char line[4096];va_list a;int n;
    va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);
    printf("  | %s",line);
    n=(int)strlen(line);
    if(con_n+n<(int)sizeof(con)){memcpy(con+con_n,line,n);con_n+=n;con[con_n]=0;}
}
void Con_DPrintf(char *fmt,...){(void)fmt;}
static struct {const char *name;xcommand_t f;} commands[32];static int ncommands;
void Cmd_AddCommand(char *name,xcommand_t f){if(ncommands<32){commands[ncommands].name=name;commands[ncommands++].f=f;}}
static char argv_text[256];static char *argv_now[16];static int argc_now;
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int arg){return arg>=0 && arg<argc_now?argv_now[arg]:"";}
/* LINE typed at the console: its words, its command run */
static void typed(const char *line){
    char *s;int i;
    printf("] %s\n",line);
    Q_snprintf(argv_text,sizeof(argv_text),"%s",line);
    for(argc_now=0,s=strtok(argv_text," ");s && argc_now<16;s=strtok(NULL," "))argv_now[argc_now++]=s;
    for(i=0;i<ncommands;i++)if(argc_now && !strcmp(commands[i].name,argv_now[0])){commands[i].f();return;}
    printf("FIXTURE: no command %s\n",line);
}

static int passed,failed;
static void check(int ok,const char *what){printf("%s  %s\n",ok?"PASS":"FAIL",what);if(ok)passed++;else failed++;}
static int count_in(const char *from,const char *text){
    int n=0;size_t k=strlen(text);
    for(;(from=strstr(from,text))!=NULL;from+=k)n++;
    return n;
}
static int sent(int mark,const char *text){return count_in(cbuf+mark,text);}
static int said(int mark,const char *text){return count_in(con+mark,text);}
static int presses(int mark){return sent(mark,"+forward") || sent(mark,"+back") || sent(mark,"+moveleft") ||
                                    sent(mark,"+moveright") || sent(mark,"+attack") || sent(mark,"+speed") ||
                                    sent(mark,"+jump") || sent(mark,"aw_tp_id") || sent(mark,"aw_teleport");}

/* every frame: the executor's (the fight, dbg autorest), then the move with the walk's say over it; MOVED counts the
 * frames whose move a run set, WALKED the frames a run had */
static int moved,walked;
static void frames(int n){
    int i;usercmd_t c;
    for(i=0;i<n;i++){
        realtime+=host_frametime;host_framecount++;
        /* the bed's use: its command runs at this frame's start (the command buffer), and the bed opens the rest window
         * (aw_wait.c AW_RestOpen: modal 3, the keys on the menu) */
        if(bed_mark>=0 && !bed_open && sent(bed_mark,"+aw_use")){bed_open=1;screen_now="rest";key_dest=key_menu;}
        if(shrine_mark>=0 && !shrine_used && sent(shrine_mark,"+aw_use")){shrine_used=1;healed_now();}
        leaf_frame(leaf_in?sent(leaf_mark,"+aw_use\n"):0);
        if(aw_fight_frame)aw_fight_frame();
        if(aw_interact_frame){
            memset(&c,0,sizeof(c));walked++;
            aw_interact_frame(&c);
            if(c.forwardmove || c.sidemove || c.upmove)moved++;
            /* the move made: forward along the view on the open floor (the walk's judge sees its gain) */
            if(c.forwardmove && !(leaf_in && leaf_wall)){
                double yaw=cl.viewangles[1]*M_PI/180.0;
                ed[1].v.origin[0]+=(float)(c.forwardmove*host_frametime*cos(yaw));
                ed[1].v.origin[1]+=(float)(c.forwardmove*host_frametime*sin(yaw));
            }
        }
    }
}
static int seconds(double s){return (int)(s/host_frametime+0.5);}

static void world(int where,float health){
    int at=1;
    memset(ed,0,sizeof(ed));memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(&cl,0,sizeof(cl));
    memset(&cls,0,sizeof(cls));memset(strings,0,sizeof(strings));memset(&aw_character,0,sizeof(aw_character));
    s_player=add_string(&at,"player");pr_strings=strings;
    sv.active=1;sv.num_edicts=2;sv.edicts=ed;
    Q_strcpy_bounded(sv.name,where==1?"fixture_exterior":"fixture_room",sizeof(sv.name));
    svs.maxclients=1;svs.clients=&client;client.edict=&ed[1];
    ed[1].v.classname=s_player;ed[1].v.health=health;
    ed[1].v.mins[0]=ed[1].v.mins[1]=-16;ed[1].v.mins[2]=-24;ed[1].v.maxs[0]=ed[1].v.maxs[1]=16;ed[1].v.maxs[2]=32;
    ed[1].v.view_ofs[2]=22;
    aw_character.current[0]=health;aw_character.maximum[0]=100;aw_character.current[1]=aw_character.maximum[1]=50;
    cls.signon=SIGNONS;key_dest=key_game;host_frametime=.05;
    where_now=where;fighters=0;resting=0;rest_answer=AW_REST_HEALED_WAIT_ONLY;
    screen_now="game";focus_ref=0;focus_door=0;bed_mark=-1;bed_open=0;shrine_mark=-1;shrine_used=0;levitating=0;
    om_state=AW_OM_IDLE;
    leaf_in=leaf_dir=leaf_held=leaf_flag=leaf_uses=leaf_other=leaf_wall=leaf_subtitles=0;
    leaf_amount=leaf_edge=leaf_stop=leaf_back=0;leaf_mark=cbuf_n;
}
/* the real dbg autorest after a fight: the fighter at him, then gone; quiet for its settle, its rest asked (ANSWER) */
static void fight_then_rest(int answer){
    rest_answer=answer;
    typed("aw_autorest on");
    fighters=1;frames(4);
    fighters=0;frames(seconds(AW_AUTOREST_SETTLE+1.0));
}
static void end_scene(void){
    if(aw_interact_frame)typed("aw_goto stop");
    typed("aw_autorest off");
    typed("aw_lane honest");
    resting=0;fighters=0;
}

/* 1. a way out asked for with the recovery blocked (WAIT_ONLY at 60 of 100): LINE in the assisted lane, in the open
 * world when OUTDOORS; nothing of the way sent (KEY: the command or key it would send), one failed done line */
static void blocked_way(const char *name,int outdoors,const char *line,const char *key){
    int mc,ml;char what[256];
    printf("-- 1. %s\n",name);
    world(outdoors?1:2,60);
    typed("aw_lane assisted");
    ml=con_n;fight_then_rest(AW_REST_HEALED_WAIT_ONLY);
    Q_snprintf(what,sizeof(what),"%s: dbg autorest's rest refused at 60 of 100, only Wait offered",name);
    check(said(ml,"dbg autorest: no rest here:")==1,what);
    mc=cbuf_n;ml=con_n;moved=walked=0;
    typed(line);
    frames(seconds(2));
    Q_snprintf(what,sizeof(what),"%s: nothing of the way sent (no %s, no run key, no teleport)",name,key);
    check(!presses(mc),what);
    Q_snprintf(what,sizeof(what),"%s: one failed done line",name);
    check(said(ml,"goto: done: failed")==1,what);
    Q_snprintf(what,sizeof(what),"%s: the failure names the recovery that cannot heal him",name);
    check(said(ml,"recovery after the fight cannot heal him")==1,what);
    Q_snprintf(what,sizeof(what),"%s: no move pressed, the run over",name);
    check(!moved && aw_interact_frame==NULL,what);
    end_scene();
}
static void blocked_use_in_reach(void){
    int mc,ml,mw;
    printf("-- 1. / 6. a use in reach where he stands (a bed): no travel, kept; healed in it, then the walk\n");
    world(2,60);
    typed("aw_lane assisted");
    fight_then_rest(AW_REST_HEALED_WAIT_ONLY);
    mc=cbuf_n;ml=con_n;moved=0;
    focus_ref=77;bed_mark=cbuf_n;
    typed("aw_goto_use ref 77");
    frames(seconds(1));
    check(said(ml,"interact: reached activator fixture_bed")==1,
          "a use in reach: reached where he stands (in reach, no walk)");
    check(!said(ml,"cannot heal him") && !said(ml,"does not set out") && !said(ml,"done: failed"),
          "a use in reach: not stopped for the recovery (the use where he stands is no travel)");
    check(sent(mc,"+aw_use\n")==1 && sent(mc,"-aw_use\n")==1 && bed_open,
          "6. the bed: the use key pressed once and let go, and the bed's rest window is up");
    /* the use's outcome: the rest window it opened, the run's done line at once (a window over the game); up to
     * 0bb5cda68e the watch read the rest window as no change and ended "failed: nothing happened" 4 s later */
    check(said(ml,"interact: done: rest window opened: fixture_bed")==1 && !said(ml,"done: failed") &&
          aw_interact_frame==NULL,"6. the bed: its done line's outcome is the rest window it opened, not a failure");
    check(ed[1].v.health==60,"6. the bed: 60 of 100 when its window opens (the run healed nothing)");
    /* the window opening heals nothing (60 of 100 above): the fixture stands in for the rest in it (aw_wait.c, its hours)
     * by setting his health, then the window closes */
    healed_now();screen_now="game";key_dest=key_game;bed_mark=-1;
    frames(seconds(AW_IX_WATCH_SECONDS+1.0));
    check(!sent(mc,"aw_tp_id") && !sent(mc,"aw_teleport") && !sent(mc,"+speed") && !moved && aw_interact_frame==NULL,
          "a use in reach: nothing of a way out sent before he is healed in it, no move; the run over");
    mw=cbuf_n;ml=con_n;
    typed("aw_goto point 30 0 0 run");
    frames(2);
    check(ed[1].v.health==100 && sent(mw,"+speed")==1 && !said(ml,"done: failed") && aw_interact_frame!=NULL,
          "6. the bed: the walk after it sets out once he is at 100 of 100 (the fixture's rest in it; the window alone "
          "heals nothing)");
    end_scene();
}
/* 6. a shrine in reach after the refused rest: its use heals him where he stands (its Restore Health on him) */
static void blocked_shrine_in_reach(void){
    int mc,ml,mw;
    printf("-- 6. a shrine in reach where he stands: used, its outcome, healed, then the walk\n");
    world(2,60);
    typed("aw_lane assisted");
    fight_then_rest(AW_REST_HEALED_WAIT_ONLY);
    mc=cbuf_n;ml=con_n;moved=0;
    focus_ref=79;shrine_mark=cbuf_n;
    typed("aw_goto_use ref 79");
    frames(seconds(AW_IX_WATCH_SECONDS+2.0));
    check(sent(mc,"+aw_use\n")==1 && sent(mc,"-aw_use\n")==1,"6. the shrine: the use key pressed once and let go");
    check(said(ml,"interact: done: magic effect on the player")==1 && !said(ml,"done: failed"),
          "6. the shrine: its done line's outcome is its effect on him, not a failure");
    check(ed[1].v.health==100 && !sent(mc,"aw_tp_id") && !sent(mc,"aw_teleport") && !sent(mc,"+speed") && !moved &&
          aw_interact_frame==NULL,"6. the shrine: 100 of 100 at its end, nothing of a way out sent, no move");
    mw=cbuf_n;ml=con_n;
    typed("aw_goto point 30 0 0 run");
    frames(2);
    check(sent(mw,"+speed")==1 && !said(ml,"done: failed") && aw_interact_frame!=NULL,
          "6. the shrine: the walk after it sets out, at 100 of 100");
    end_scene();
}
/* 6. a load door in reach after the refused rest: its use is a way out, asked before the use key */
static void blocked_door_in_reach(void){
    int mc,ml;
    printf("-- 6. a load door in reach where he stands: a way out, not used\n");
    world(2,60);
    typed("aw_lane assisted");
    fight_then_rest(AW_REST_HEALED_WAIT_ONLY);
    focus_ref=88;focus_door=1;
    mc=cbuf_n;ml=con_n;moved=walked=0;
    typed("aw_goto_use ref 88");
    frames(seconds(3));
    check(said(ml,"interact: reached door fixture_door")==1,"6. the door: reached where he stands (in reach, no walk)");
    check(!sent(mc,"+aw_use") && !presses(mc),"6. the door: the use key not sent, nothing of a way out");
    check(said(ml,"the door's use does not set out")==1 && said(ml,"interact: done: failed: interrupted")==1,
          "6. the door: one failed done line, its use refused for the recovery that cannot heal him");
    check(!moved && aw_interact_frame==NULL,"6. the door: no move, the run over");
    end_scene();
}
/* 4. a shelf straight overhead after the refused rest: his own Levitate is asked before it is used */
static void blocked_levitate(void){
    int mc,ml;
    printf("-- 4. his own Levitate for a target overhead, after the refused rest\n");
    world(2,60);
    typed("aw_lane honest");
    fight_then_rest(AW_REST_HEALED_WAIT_ONLY);
    mc=cbuf_n;ml=con_n;moved=walked=0;magic_used=0;
    typed("aw_goto_use ref 7878 magic any");
    frames(seconds(3));
    check(said(ml,"own magic: Telekinesis: he has no spell")==1,"4. Levitate: no Telekinesis (the ladder's first rung)");
    check(!magic_used && !sent(mc,"Fixture Levitation") && !sent(mc,"+attack") && !levitating,
          "4. Levitate: nothing of his used (no start of his own magic, no potion, no cast)");
    check(said(ml,"his own Levitate does not set out")==1 && said(ml,"interact: done: failed")==1,
          "4. Levitate: one failed done line, asked before it was used");
    check(!presses(mc) && !moved && aw_interact_frame==NULL,"4. Levitate: no move, no key, the run over");
    end_scene();
}
/* 5. the teleport typed while the recovery is still pending (inside its settle); HEALS: its rest heals him, else the
 * window offers only Wait */
static void pending_way(int heals){
    int mc,ml;const char *name=heals?"5. pending, then healed":"5. pending, then refused";char what[256];
    printf("-- %s\n",name);
    world(2,60);
    typed("aw_lane assisted");
    rest_answer=heals?AW_REST_HEALED_STARTED:AW_REST_HEALED_WAIT_ONLY;
    typed("aw_autorest on");
    fighters=1;frames(4);
    fighters=0;frames(2);   /* the last fighter just gone: dbg autorest's settle (AW_AUTOREST_SETTLE) not passed */
    mc=cbuf_n;ml=con_n;moved=walked=0;
    typed("aw_goto ref 4242");
    frames(seconds(AW_AUTOREST_SETTLE*0.5));
    Q_snprintf(what,sizeof(what),"%s: while it is pending nothing is sent (no teleport, no key), the run waits",name);
    check(!presses(mc) && !said(ml,"dbg autorest: no rest") && said(ml,"the teleport waits: dbg autorest's recovery")==1 &&
          aw_interact_frame!=NULL,what);
    frames(seconds(AW_AUTOREST_SETTLE+1.0));
    if(!heals){
        Q_snprintf(what,sizeof(what),"%s: the rest refused (only Wait): one failed done line, nothing sent",name);
        check(said(ml,"dbg autorest: no rest here:")==1 && said(ml,"goto: done: failed: interrupted")==1 &&
              said(ml,"recovery after the fight cannot heal him")==1 && !presses(mc),what);
        Q_snprintf(what,sizeof(what),"%s: no move, the run over",name);
        check(!moved && aw_interact_frame==NULL,what);
    }else{
        Q_snprintf(what,sizeof(what),"%s: the rest under way: still nothing sent",name);
        check(resting && !presses(mc) && aw_interact_frame!=NULL,what);
        healed_now();resting=0;   /* the rest's hours restored him, its window closed */
        frames(seconds(1));
        Q_snprintf(what,sizeof(what),"%s: healed: the teleport's command sent once, at 100 of 100, not failed",name);
        check(sent(mc,"aw_tp_id")==1 && ed[1].v.health==100 && !said(ml,"done: failed"),what);
        frames(seconds(2));
        Q_snprintf(what,sizeof(what),"%s: ... and only once",name);
        check(sent(mc,"aw_tp_id")==1 && !sent(mc,"+speed"),what);
    }
    end_scene();
}
/* 8. round 5: a fresh teleport typed at 60 of 100 while a fighter the walk does not keep fights him (dbg autorest's
 * recovery FIGHTING; a fresh run keeps none): its fight back first, nothing of the way sent meanwhile (the fight's own
 * keys allowed); the fighter gone before the fight back ends (so not kept), then the recovery after it: refused (only
 * Wait), one failed done line; HEALS: healed by its rest, the teleport's command once */
static void fight_at_set_out(int heals){
    int mc,ml,m1;const char *name=heals?"8. attacked as it sets out, then healed":"8. attacked as it sets out, then refused";
    char what[256];
    printf("-- %s\n",name);
    world(2,60);
    typed("aw_lane assisted");
    rest_answer=heals?AW_REST_HEALED_STARTED:AW_REST_HEALED_WAIT_ONLY;
    typed("aw_autorest on");
    fighters=1;frames(4);   /* the fight on, fighter 9001 still at him: the recovery FIGHTING */
    mc=cbuf_n;ml=con_n;moved=walked=0;
    typed("aw_goto ref 4242");
    frames(1);
    /* the buffer read at once, after the run's first frame (its keys stage chose the teleport) */
    Q_snprintf(what,sizeof(what),"%s: the first frame: no teleport command, no run key (the fight back before the way)",
               name);
    check(!sent(mc,"aw_tp_id") && !sent(mc,"aw_teleport") && !sent(mc,"+speed"),what);
    Q_snprintf(what,sizeof(what),"%s: the teleport waits for the fight back of the fighter it does not keep",name);
    check(said(ml,"the teleport waits: Fixture Fighter 1 (reference 9001) fights the player")==1 &&
          said(ml,"goto: attacked while")==1 && aw_interact_frame!=NULL,what);
    fighters=0;m1=cbuf_n;   /* gone before the fight back ends: not kept */
    frames(seconds(AW_AUTOREST_SETTLE*0.5));
    Q_snprintf(what,sizeof(what),"%s: the fight back over, the fighter not kept: nothing of the way sent, no move",name);
    check(!sent(mc,"aw_tp_id") && !sent(mc,"aw_teleport") && !sent(mc,"+speed") && !moved && !said(ml,"kept (not") &&
          aw_interact_frame!=NULL,what);
    frames(seconds(AW_AUTOREST_SETTLE+1.0));
    if(!heals){
        Q_snprintf(what,sizeof(what),"%s: the rest refused (only Wait): one failed done line, nothing of the way sent",
                   name);
        check(said(ml,"dbg autorest: no rest here:")==1 && said(ml,"goto: done: failed: interrupted")==1 &&
              said(ml,"recovery after the fight cannot heal him")>=1 && !sent(mc,"aw_tp_id") &&
              !sent(mc,"aw_teleport") && !sent(mc,"+speed"),what);
        Q_snprintf(what,sizeof(what),"%s: no move, the run over",name);
        check(!moved && aw_interact_frame==NULL,what);
    }else{
        Q_snprintf(what,sizeof(what),"%s: the rest under way: still nothing sent",name);
        check(resting && !sent(mc,"aw_tp_id") && !sent(mc,"+speed") && aw_interact_frame!=NULL,what);
        healed_now();resting=0;   /* the rest's hours restored him (the fixture's), its window closed */
        frames(seconds(1));
        Q_snprintf(what,sizeof(what),"%s: healed: the teleport's command sent once, at 100 of 100, not failed",name);
        check(sent(mc,"aw_tp_id")==1 && ed[1].v.health==100 && !said(ml,"done: failed"),what);
        frames(seconds(2));
        Q_snprintf(what,sizeof(what),"%s: ... and only once",name);
        check(sent(mc,"aw_tp_id")==1 && !sent(mc,"+speed"),what);
    }
    (void)m1;
    end_scene();
}
/* 8. the positive control: the fighter stays at him through the fight back (kept by it), so every fighter at him is a
 * kept one: the way chosen again goes, hurt, the one exception (he goes away from the fighter he cannot reach) */
static void kept_at_set_out(void){
    int mc,ml;
    printf("-- 8. attacked as it sets out, the fighter kept: the exception\n");
    world(2,60);
    typed("aw_lane assisted");
    typed("aw_autorest on");
    fighters=1;frames(4);
    mc=cbuf_n;ml=con_n;
    typed("aw_goto ref 4242");
    frames(seconds(2));
    check(said(ml,"goto: attacked while")==1 && said(ml,"still fighting the player, kept")==1,
          "8. the fighter kept: fought back once first, then kept (still at him)");
    check(sent(mc,"aw_tp_id")==1 && ed[1].v.health==60 && !said(ml,"done: failed"),
          "8. the fighter kept: every fighter at him kept, the way chosen again goes once, hurt (the exception)");
    end_scene();
}
/* 7. a rest hold, hurt, and a new fighter at him while a window is over the game (the hold cannot fight it back) */
static void fight_in_window(void){
    int mc,ml,m0=con_n;
    printf("-- 7. a fight the rest hold cannot fight back now\n");
    world(2,100);
    rest_answer=AW_REST_HEALED_STARTED;
    typed("aw_autorest on");
    typed("aw_goto point 4000 0 0");
    frames(2);
    fighters=1;frames(seconds(2));   /* attacked: the fight back, the fighter it leaves alive kept */
    ed[1].v.health=60;               /* ... hurt by it */
    fighters=0;frames(seconds(AW_AUTOREST_SETTLE+1.0));
    check(said(m0,"goto: attacked while")==1 && said(m0,"the walk holds for dbg autorest's rest")==1 && resting &&
          aw_interact_frame!=NULL,"7. fought back, then the walk holds for the rest under way");
    mc=cbuf_n;ml=con_n;moved=0;
    resting=0;fighters=2;key_dest=key_menu;   /* the rest cut by a new fighter (9002, not kept), a window up */
    frames(seconds(2));
    check(!said(ml,"walk resumed") && !moved && aw_interact_frame!=NULL,
          "7. a fighter not kept at him, a window up: the hold goes on, not released hurt");
    key_dest=key_game;
    frames(3);
    check(said(ml,"goto: attacked while")==1 && said(ml,"(reference 9002) fights the player")==1,
          "7. the keys back: the new fighter is fought back");
    (void)mc;
    end_scene();
}

/* 2. the rest under way never ends: the walk holds for it, then ends EXPIRED; started again with the same request */
static void expired_walk(void){
    int mc,ml;
    world(2,60);
    fight_then_rest(AW_REST_HEALED_STARTED);
    check(resting,"2. dbg autorest's rest asked after the fight and under way");
    mc=cbuf_n;ml=con_n;moved=0;
    typed("aw_goto point 30 0 0 run");
    frames(3);
    /* round 4: the walk is typed with the rest under way (pending): it holds before its run key, never after it (a walk
     * that set out healthy and was attacked holds after its key: 3. and 7.) */
    check(!sent(mc,"+speed") && !moved && said(ml,"the walk waits: dbg autorest's recovery")==1 &&
          said(ml,"the walk holds for dbg autorest's rest")==1,
          "2. the walk typed while the rest is under way holds for it before it sets out (no run key, no move)");
    frames(seconds(AW_IX_REST_WAIT+2.0));
    check(said(ml,"goto: done: failed: interrupted")==1 && said(ml,"did not come and pass")==1,
          "2. the rest never ended: the walk ends failed after its wait");
}
static void restart_given_up(const char *name){
    int mc,ml,i;char what[256];
    for(i=0;i<2;i++){
        mc=cbuf_n;ml=con_n;moved=walked=0;
        typed("aw_goto point 30 0 0 run");
        frames(seconds(2));
        Q_snprintf(what,sizeof(what),"2. %s, started again (%d): no run key, no new hold, one failed done line",name,i+1);
        check(!presses(mc) && !said(ml,"the walk holds for dbg autorest's rest") && said(ml,"goto: done: failed")==1,what);
        Q_snprintf(what,sizeof(what),"2. %s, started again (%d): the failure says a walk gave up on the recovery",name,i+1);
        check(said(ml,"a walk gave up on")>=1,what);
        Q_snprintf(what,sizeof(what),"2. %s, started again (%d): no move, the run over",name,i+1);
        check(!moved && aw_interact_frame==NULL,what);
    }
}
static void walks_now(const char *name){
    int mc,ml;char what[256];
    mc=cbuf_n;ml=con_n;moved=0;
    typed("aw_goto point 30 0 0 run");
    frames(2);
    Q_snprintf(what,sizeof(what),"2. %s: the walk sets out (its run key), not held, not failed",name);
    check(sent(mc,"+speed")==1 && !said(ml,"the walk holds for") && !said(ml,"done: failed") && aw_interact_frame!=NULL,
          what);
    Q_snprintf(what,sizeof(what),"2. %s: ... and moves him (the fixture's move is seen: the \"no move\" checks count)",
               name);
    check(moved>0,what);
    typed("aw_goto stop");
}

/* 3. nine fighters at him, each alive after a fight back (dbg fightallhostiles once finds none in its reach) */
static void nine_fighters(void){
    int mc,ml,mc2,ml2;
    printf("-- 3. nine fighters the fight back leaves alive\n");
    world(2,100);
    fighters=9;
    mc=cbuf_n;ml=con_n;moved=walked=0;
    typed("aw_goto point 400 0 0");
    frames(seconds(3));
    check(said(ml,"goto: attacked while")>=1,"3. attacked on the walk: the fight back starts");
    check(said(ml,"goto: done: failed: interrupted")==1,"3. the walk ends failed, once");
    check(said(ml,"Fixture Fighter 9 (reference 9009) still fights the player")==1,
          "3. the done line names the ninth (reference 9009) the kept list has no room for");
    check(said(ml,"the walk keeps 8 fighters already")==1,"3. ... and the eight it keeps");
    check(said(ml,"goto: attacked while")==1,"3. one fight back only: the ninth is never fought again");
    (void)mc;
    /* advanced past it twice over: two more fight backs' time and the walking between */
    mc2=cbuf_n;ml2=con_n;moved=walked=0;
    frames(seconds(6));
    check(!said(ml2,"attacked while") && !said(ml2,"fightallhostiles: once"),"3. after the end: no fight back armed again");
    check(!presses(mc2) && !moved && !walked,"3. after the end: no move, no key, no run");
    end_scene();
}

/* ---- the leaf of a hinged door ("leaf") ---- */
/* NAME: the door shut (or OPEN) in front of him, in its swing past EDGE, where the leaf cannot pass STOP degrees */
static float leaf_took,leaf_at_end;static int leaf_turning,leaf_ml,leaf_mc;
static void leaf_scene(const char *name,int open,float edge,float stop){
    printf("-- leaf. %s\n",name);
    world(2,100);
    leaf_in=1;leaf_edge=edge;leaf_stop=stop;leaf_flag=open;leaf_amount=open?90:0;
    leaf_mc=cbuf_n;leaf_ml=con_n;leaf_mark=cbuf_n;moved=walked=0;
}
/* its use typed, the frames until the run is over, FRAMES_MOST at most: how long it took (seconds of the game), how far
 * the leaf was then and whether it still turned */
static void leaf_run(int frames_most){
    int i;
    typed("aw_goto_use ref 99");
    for(i=0;i<frames_most && aw_interact_frame;i++)frames(1);
    leaf_took=(float)(i*host_frametime);leaf_at_end=leaf_amount;leaf_turning=leaf_dir;
    printf("the run over after %.2f s of the game: the leaf at %.0f of 90 degrees, turning %d, held %d; he stands at %.0f\n",
           leaf_took,leaf_amount,leaf_dir,leaf_held,ed[1].v.origin[0]);
}
static void leaf_scenes(void){
    leaf_scene("out of its swing",0,1000,17);leaf_run(400);
    check(said(leaf_ml,"interact: done: door opened: fixture_leaf")==1 && leaf_at_end==90 && !leaf_turning,
          "leaf. out of its swing: told open once its leaf rests at 90 degrees");
    check(said(leaf_ml,"interact: proof: VERIFIED: fixture_leaf (door, reference 99): it stands open now, was closed")==1,
          "leaf. out of its swing: proved by the leaf at rest");
    check(!moved && sent(leaf_mc,"+aw_use\n")==1,"leaf. out of its swing: one use, no step");
    check(leaf_took<2.0,"leaf. out of its swing: the run is over within a second of the leaf's own turn");
    end_scene();

    leaf_scene("held against the player, room behind him",0,-15,17);leaf_run(400);
    check(leaf_subtitles==1,"leaf. held: the leaf was held against him once");
    check(said(leaf_ml,"interact: done: door opened: fixture_leaf")==1 && leaf_at_end==90 && !leaf_turning,
          "leaf. held: told open only once its leaf rests at 90 degrees");
    check(moved>0 && ed[1].v.origin[0]<=-15 && ed[1].v.origin[0]>-60,
          "leaf. held: he stepped back out of its swing, and no farther than it needed");
    check(sent(leaf_mc,"+aw_use\n")==1,"leaf. held: one use of the key (a second would turn the leaf back)");
    check(said(leaf_ml,"holds against the player in its swing: the back key")==1,"leaf. held: the step back is said once");
    end_scene();

    leaf_scene("held against the player, a wall behind him",0,-15,17);leaf_wall=1;leaf_run(400);
    check(said(leaf_ml,"interact: done: failed: obstructed: fixture_leaf")==1 && !said(leaf_ml,"done: door opened"),
          "leaf. no room: its own named result, never told open");
    check(said(leaf_ml,"of 90 degrees")>=1 && said(leaf_ml,"step aside, out of its swing")==1,
          "leaf. no room: how far the leaf came, and that he should step aside");
    check(said(leaf_ml,"interact: proof: USED, not verified: fixture_leaf (door, reference 99): its leaf is at 13 of 90 "
                       "degrees, held against the player")==1 && !said(leaf_ml,"proof: VERIFIED"),"leaf. no room: the use is not verified");
    check(leaf_took<8.0 && aw_interact_frame==NULL,"leaf. no room: the run ends by itself, within 8 s");
    end_scene();

    leaf_scene("somebody else in its swing",0,1000,17);leaf_other=1;leaf_run(400);
    check(said(leaf_ml,"interact: done: failed: obstructed: fixture_leaf")==1 && !said(leaf_ml,"done: door opened") &&
          !said(leaf_ml,"proof: VERIFIED"),"leaf. somebody else: obstructed, never told open");
    check(!moved && sent(leaf_mc,"+aw_use\n")==1,"leaf. somebody else: he does not move, one use");
    end_scene();

    leaf_scene("closing, held against the player",1,-15,73);leaf_run(400);
    check(said(leaf_ml,"interact: done: door closed: fixture_leaf")==1 && leaf_at_end==0 && !leaf_turning && moved>0,
          "leaf. closing: told closed only once its leaf rests shut, after his step back");
    end_scene();

    leaf_scene("its turn taken back by another use",0,1000,17);leaf_back=40;leaf_run(400);
    check(said(leaf_ml,"interact: done: failed: nothing happened: fixture_leaf")==1 && !said(leaf_ml,"done: door") &&
          leaf_at_end==0,"leaf. taken back: shut again as before, so nothing happened, never told open");
    end_scene();
}

int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);   /* every line out before anything goes wrong */
    cl_forwardspeed.value=200;cl_movespeedkey.value=2;   /* the game's defaults (cl_main.c) */
    AW_FightInit();
    AW_InteractInit();
    check(ncommands>=6,"dbg goto, dbg interact, dbg lane and dbg autorest are registered");
    if(argc>1 && !strcmp(argv[1],"leaf")){
        leaf_scenes();
        printf("VERDICT: %d passed, %d failed\n",passed,failed);
        return failed?1:0;
    }
    blocked_way("the teleport fallback of a record in another scene",0,"aw_goto ref 4242","aw_tp_id");
    blocked_way("a run to a point in the room",0,"aw_goto point 30 0 0 run","+speed");
    blocked_way("a run to a point of the open world on another map",1,"aw_goto point 90000 0 0 run","+speed");
    blocked_use_in_reach();
    blocked_shrine_in_reach();
    blocked_door_in_reach();
    blocked_levitate();
    pending_way(0);
    pending_way(1);
    fight_at_set_out(0);
    fight_at_set_out(1);
    kept_at_set_out();
    printf("-- 2. the rest under way never ends; a potion\n");
    expired_walk();
    restart_given_up("given up (expired)");
    ed[1].v.health=100;aw_character.current[0]=100;resting=0;   /* a potion: healed, the rest window closed */
    frames(3);
    walks_now("healed by a potion");
    end_scene();
    printf("-- 2. the rest under way never ends; dbg autorest off\n");
    expired_walk();
    restart_given_up("given up (expired)");
    typed("aw_autorest off");
    walks_now("dbg autorest turned off");
    end_scene();
    nine_fighters();
    fight_in_window();
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed?1:0;
}
