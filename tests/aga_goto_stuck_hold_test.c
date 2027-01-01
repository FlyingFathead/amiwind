/* SPDX-License-Identifier: GPL-2.0-or-later
 * A stuck walk on its way to a road or along one, held by a fight or a rest while the same map is loaded anew, on the real
 * engine glue (WALK-STUCK-NEAREST-ROAD-77): engine/aga/src/aw_interact.c (the walk, its local route, the roads, the holds,
 * the map border) and engine/aga/src/aw_fight.c (the fight back, dbg autorest) linked whole with their rules, the planner,
 * the tables' readers and the local route's search, around a fixture world. Only commands are typed and only what comes out
 * is read: the console's lines, the move each frame leaves in the player's usercmd, the blocks held.
 *
 * 1. THE WALK ITSELF, the control: a wall between him and his target that no search finds a way through, and road_a's walk
 *    went through: stuck at the wall, back to road_a, along it, over the join, along road_b against its walk, and from its
 *    end to the target: reached, 3980 over the roads.
 * 2. A LOAD WHILE IT IS HELD. On the way to the road, and along it: a fighter at him (the fight back holds the walk), or the
 *    rest after the fight (dbg autorest); the same map loaded meanwhile, all there again before the hold ends, and he stands
 *    at the end of the way he was on. The hold over: not a step on the old way and nothing of it counted as walked; the way
 *    planned again from where he stands, and then reached.
 * 3. A MAP BORDER IS NO SUCH LOAD. The next map of the open world loaded as he walks over its border, on the way to the road
 *    and along it: the same way goes on, nothing planned again, all of it counted; and the same map loaded anew after that,
 *    in a fight: planned again once. So over a border reached in a fight that stands him still with no fighter near.
 * 4. A LOAD SEEN BY THE WALK ITSELF, nothing holding it: the run ends there as every walk does, once.
 * 5. NO TABLE, OR ONE OF ANOTHER PAIR (ARGUMENT 2: a folder with none; 3: the stretches table and another one's roads): dbg goto
 *    roads says so, the walk ends blocked at the wall, over no road, and so does the next one with the right pair there; asked
 *    again by hand the pair is found, and the walk after that is the one of 1.
 * 6. WHAT HE FAILED AT BEFORE HE WAS STUCK: remembered stalls shut every step from the place at the wall where he is stuck. The
 *    way to road_a is not shut by them, the walk is the one of 1, and after it they are all remembered again. A stall on the way
 *    to a road is remembered and counts: he does not get on at all there, and the walk ends blocked, once.
 * 7. ROUND WHAT IS IN THE WAY. A block across road_b, which no walk went that way: the check finds the road open by a way round,
 *    and so he walks it, never through the block, and on along the road: reached, all of it counted. The block at the road's
 *    first step: round it from there.
 * 8. THE OTHER TWO ENDS OF A STUCK WALK (ARGUMENT 2 "rock", ARGUMENT 1 the folder of its own road). He stands on a rock 400 high,
 *    the target at its foot, 400 past the edge or 140. No search finds the way down, a walk went it. The switch off: the run
 *    ends "not reached", a ledge on the straight way to it or another floor. On: over the road down and round the rock, and
 *    reached. On, and the road shut off from him: "not reached" with the same words first and what the roads said last, never
 *    "blocked"; so too with a target 20 past the edge: no road leads on, for nearer is measured on the level; and when a fish he
 *    cannot fight back keeps him on the road. ARGUMENT 2 "off": the switch off alone, all it prints.
 *
 * tests/test_goto_stuck.py builds it, with the weak stand-ins tests/test_fightback_glue.py generates. ARGUMENT 1: the folder
 * with the two tables (tests/test_goto_stuck.py GROUND). */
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
#include "aw_move.h"
#include "aw_activate.h"
#include "aw_hinged_door.h"
#include "aw_security.h"
#include "aw_effects.h"
#include "aw_localroute.h"
#include "aw_pathfind.h"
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
void (*aw_fight_frame)(void);
extern void (*aw_interact_frame)(usercmd_t *cmd);
aw_character_t aw_character;
cvar_t cl_forwardspeed,cl_movespeedkey;
int com_fopen_buffer;

static edict_t ed[4];
static client_t client;
static char strings[128];
static int s_player,fighters,fish,somewhere,resting,rest_answer=AW_REST_HEALED_STARTED,loading;
static unsigned long spawns;
static float map_x;              /* where this map lies, the original's units */
static const char *folder;
static eval_t field_hand,field_goal;

static int add_string(int *at,const char *s){int r=*at;strcpy(strings+*at,s);*at+=(int)strlen(s)+1;return r;}
edict_t *EDICT_NUM(int n){return n>=0 && n<4?&ed[n]:&ed[0];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ed);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e==&ed[1] && !strcmp(name,"aw_hand_state")){field_hand._float=2;return &field_hand;}
    if(e==&ed[1] && !strcmp(name,"aw_hand_goal")){field_goal._float=1;return &field_goal;}
    return NULL;
}
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference){
    if(n<0 || n>=fighters)return NULL;
    if(distance)*distance=600;
    if(pure_water)*pure_water=fish;
    if(reference)*reference=9001;
    return "Fixture Fighter";
}
int AW_PlayerInCombat(void){return fighters>0 || somewhere;}
void AW_MovePlayerInputs(aw_move_inputs_t *in){memset(in,0,sizeof(*in));}      /* no fall he survives */
int AW_RestHealedBegin(char *why,int size){
    if(why && size>0)Q_snprintf(why,size,"the fixture's rest");
    if(rest_answer==AW_REST_HEALED_STARTED)resting=1;
    return rest_answer;
}
int AW_RestHealedBusy(void){return resting;}
int AW_RestHealedAllHours(void){return 0;}
const char *AW_RemoteScreen(void){return "game";}
int AW_HingedDoorRow(unsigned reference){(void)reference;return -1;}
const char *AW_UINoticeLatest(unsigned long *count){if(count)*count=0;return "";}
int AW_SceneStarting(void){return loading;}
unsigned long AW_MwscriptServerSpawns(void){return spawns;}
int AW_BodyStateOf(edict_t *p,aw_body_t *b,int look){
    (void)p;(void)look;memset(b,0,sizeof(*b));b->onground=1;return b->state=AW_BODY_GROUND;
}
/* the open world all about him: one cell, every place of it in the map in play, a unit here four of the original's */
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    if(x)*x=2;if(y)*y=2;if(region)*region="Fixture Region";
    if(id && size>0)Q_snprintf(id,size,"Fixture Exterior");
    return 1;
}
int AW_SourceToWorld(const char *map,const float *global,float *local){
    (void)map;local[0]=(global[0]-map_x)/4;local[1]=(global[1]+2000)/4;local[2]=global[2]/4;return 1;
}
int AW_WorldToSource(const char *map,const float *local,float *global){
    (void)map;global[0]=local[0]*4+map_x;global[1]=local[1]*4-2000;global[2]=local[2]*4;return 1;
}
int AW_WorldContains(const char *map,const float *local){(void)map;(void)local;return 1;}
int AW_PathfindInPlay(const float *local){(void)local;return 1;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;(void)start;(void)mins;(void)maxs;(void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);return t;
}
int Q_strcasecmp(char *s1,char *s2){
    for(;;s1++,s2++){int a=tolower((unsigned char)*s1),b=tolower((unsigned char)*s2);if(a!=b)return a-b;if(!a)return 0;}
}

/* ---- the tables, and the ground: a level floor everywhere, the local route's own search on it with what he failed at, and a
 * wall from north to south at 20500: the searches meet it, the walk along road_a, which a walk went, does not ---- */
int COM_FOpenFile(char *name,FILE **f){
    char path[600];long size;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*f=fopen(path,"rb")))return -1;
    fseek(*f,0,SEEK_END);size=ftell(*f);fseek(*f,0,SEEK_SET);
    return (int)size;
}
static int rock,fell;            /* 1 the rock, 2 its road shut off from him; the times he went over its edge */
static float high(float x,float y){     /* the ground there, his box's middle on it */
    x=x*4+map_x;y=y*4-2000;
    if(!rock)return 19;
    if(x>19700 && x<=20700 && y>19600 && y<20100)return 119;
    return x>20700 && x<21300 && y>19900 && y<20100?119-(x-20700)/6:19;      /* the road's way down */
}
static int wall(float x,float y){
    x=x*4+map_x;y=y*4-2000;
    if(!rock)return x>20430 && x<20570;
    return y>19600 && y<20100 && ((x>20630 && x<20690) || (rock==2 && y>19840 && y<19880));
}
static float block_y;            /* a block across road_b (22200), its middle here, 120 wide and 24 deep: between two samples; 0 none */
static int blocked(float x,float y){
    x=x*4+map_x;y=y*4-2000;
    return block_y && fabs(x-22200)<60 && fabs(y-block_y)<12;
}
static int floor_at(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    (void)context;*blocker=-1;
    if(rock && x*4+map_x<=19700)return AW_LR_UNLOADED;      /* the map is not there yet: so a walk with no way goes straight on */
    if(wall(x,y) || blocked(x,y) || top<high(x,y))return AW_LR_SOLID;
    if(bottom>high(x,y))return AW_LR_DROP;
    *z=high(x,y);*nz=1;return AW_LR_OPEN;
}
static int sweep(void *context,const float a[3],const float b[3],int *blocker){
    int i;(void)context;*blocker=-1;
    for(i=0;i<=8;i++){
        float x=a[0]+(b[0]-a[0])*i/8,y=a[1]+(b[1]-a[1])*i/8;
        if(wall(x,y) || blocked(x,y) || high(x,y)>a[2]+(b[2]-a[2])*i/8+4)return 0;
    }
    return 1;
}
static const aw_lr_io_t ground={NULL,floor_at,sweep,NULL};static aw_lr_fails_t fails;
void AW_PathfindFailAdd(const float at[3],const float dir[2],int being){AW_LocalFailAdd(&fails,at,dir,being,realtime);}
void AW_PathfindFailsAside(int on){AW_LocalFailsAside(&fails,on);}
static aw_lr_search_t around;static void *block;static float taken[AW_LR_POINTS][3];static int ntaken;
unsigned long AW_PathfindLocalBytes(void){return AW_LocalSearchBytes(AW_LocalSize(1));}
int AW_PathfindLocalBegin(edict_t *p,const float goal[3],int level,float reach,int k,const float *from){
    if(!block)block=malloc(AW_PathfindLocalBytes());
    AW_LocalSearchBegin(&around,block,AW_LocalSize(k),AW_LocalSpacing(k),from?from:p->v.origin,goal,level,reach,&ground,&fails,
                        realtime);
    return 1;
}
int AW_PathfindLocalRun(void){return block?AW_LocalSearchRun(&around,AW_LR_FRAME_TRACES):AW_LR_NONE;}
const aw_lr_search_t *AW_PathfindLocal(void){return block?&around:NULL;}
int AW_PathfindLocalTake(void){
    if(!block || around.points<1)return 0;
    memcpy(taken,around.route,sizeof(taken[0])*around.points);ntaken=around.points;return 1;
}
int AW_PathfindLocalDrop(float *from,float *to){(void)from;(void)to;return -1;}
const float (*AW_PathfindLocalRoute(int *points))[3]{*points=ntaken;return block && ntaken?(const float (*)[3])taken:NULL;}
void AW_PathfindLocalLooks(int most){AW_LocalSearchLooks(&around,most);}
int AW_PathfindLocalNotThere(void){return block?AW_LocalSearchNotThere(&around):0;}
void AW_PathfindLocalFree(void){free(block);block=NULL;ntaken=0;}
void AW_PathfindLineBegin(edict_t *p,aw_lr_line_t *l,const float (*way)[3],const unsigned char *marks,int points,float reach,
                          float level){
    (void)p;AW_LocalLineBegin(l,&ground,way,marks,points,reach,level);
}
int AW_PathfindLineRun(edict_t *p,aw_lr_line_t *l){(void)p;return AW_LocalLineRun(l,AW_LR_FRAME_TRACES);}
int AW_PathfindLineClear(edict_t *p,const float *to){      /* the wall does not stop a walk along road_a */
    int i;
    for(i=0;i<=8;i++)if(blocked(p->v.origin[0]+(to[0]-p->v.origin[0])*i/8,p->v.origin[1]+(to[1]-p->v.origin[1])*i/8))return 0;
    return 1;
}
int AW_PathfindWayAhead(edict_t *p,const float *to,float ahead,int *blocker){
    float d[2],end[3],len;int b=-1,kind;
    d[0]=to[0]-p->v.origin[0];d[1]=to[1]-p->v.origin[1];len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(blocker)*blocker=-1;
    if(len<1)return AW_LR_OPEN;
    d[0]/=len;d[1]/=len;
    kind=AW_LocalWalk(&ground,p->v.origin,d,ahead<len?ahead:len,AW_LR_STEP,end,&b,NULL);
    if(blocker)*blocker=b;
    return kind;
}
int AW_PathfindAvoid(edict_t *p,const float *to,float goal_distance,int skip,float *move,char *who,int size){   /* nobody there */
    (void)p;(void)to;(void)goal_distance;(void)skip;(void)move;(void)who;(void)size;return -1;
}
int AW_PathfindBeingAhead(edict_t *p,const float *to,int skip,int *side){(void)p;(void)to;(void)skip;(void)side;return -1;}
int AW_PathfindBackoutBegin(edict_t *p){(void)p;return AW_LR_NONE;}      /* no trail of his kept */
int AW_PathfindPointSurface(edict_t *p,const float *point,int middle,float *floor_z,int *kind){      /* his own floor, or not */
    float h=high(point[0],point[1]);
    (void)middle;if(floor_z)*floor_z=h-24;if(kind)*kind=AW_LR_OPEN;
    return fabs(h-p->v.origin[2])>AW_LR_STEP_HEIGHT?AW_PF_SURF_OTHER:AW_PF_SURF_SAME;
}
int AW_PathfindLedge(edict_t *p,float x,float y,float *z){return AW_LocalFloor(&ground,x,y,p->v.origin[2],z);}
unsigned long AW_FastLargest(void){return 999999;}

/* ---- the command buffer, the console and the commands ---- */
void Cbuf_AddText(char *text){(void)text;}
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
static void typed(const char *line){
    char *s;int i;
    printf("] %s\n",line);
    Q_snprintf(argv_text,sizeof(argv_text),"%s",line);
    for(argc_now=0,s=strtok(argv_text," ");s && argc_now<16;s=strtok(NULL," "))argv_now[argc_now++]=s;
    for(i=0;i<ncommands;i++)if(argc_now && !strcmp(commands[i].name,argv_now[0])){commands[i].f();return;}
    printf("FIXTURE: no command %s\n",line);
}

static int passed,failed;
static void check(int ok,const char *name,const char *what){
    printf("%s  %s: %s\n",ok?"PASS":"FAIL",name,what);if(ok)passed++;else failed++;
}
static int said(int mark,const char *text){
    int n=0;size_t k=strlen(text);const char *from=con+mark;
    for(;(from=strstr(from,text))!=NULL;from+=k)n++;
    return n;
}

/* ---- the frames ---- */
static int moved,glued,through;static float at_border;static int over_it;
static void map_loads(const char *name,float lies){   /* the map NAME in play, he on the same place of the open world */
    float g[3];
    AW_WorldToSource(sv.name,ed[1].v.origin,g);
    Q_strcpy_bounded(sv.name,name,sizeof(sv.name));map_x=lies;spawns++;
    AW_SourceToWorld(sv.name,g,ed[1].v.origin);
}
static void frame(void){
    usercmd_t c;
    realtime+=host_frametime;host_framecount++;
    if(loading && at_border){loading=0;over_it=1;map_loads("next",map_x+4000);}
    else if(at_border && !over_it && ed[1].v.origin[0]*4+map_x>at_border)loading=1;
    if(aw_fight_frame)aw_fight_frame();
    if(!aw_interact_frame)return;
    memset(&c,0,sizeof(c));
    aw_interact_frame(&c);
    if(c.forwardmove){
        double yaw=cl.viewangles[1]*M_PI/180.0;float was[2];int i;
        was[0]=ed[1].v.origin[0];was[1]=ed[1].v.origin[1];
        moved++;
        if(glued)return;
        ed[1].v.origin[0]+=(float)(c.forwardmove*host_frametime*cos(yaw));
        ed[1].v.origin[1]+=(float)(c.forwardmove*host_frametime*sin(yaw));
        if(rock){
            float z=high(ed[1].v.origin[0],ed[1].v.origin[1]);
            fell+=z<ed[1].v.origin[2]-AW_LR_STEP_HEIGHT;ed[1].v.origin[2]=z;
            ed[1].v.velocity[0]=(float)(c.forwardmove*cos(yaw));ed[1].v.velocity[1]=(float)(c.forwardmove*sin(yaw));
        }
        for(i=1;i<=8;i++)
            through+=blocked(was[0]+(ed[1].v.origin[0]-was[0])*i/8,was[1]+(ed[1].v.origin[1]-was[1])*i/8);
    }
}
static void until(int mark,const char *text){
    int n=0;
    while(aw_interact_frame && !said(mark,text) && n++<20000)frame();
}
static void ends(void){int n=0;while(aw_interact_frame && n++<40000)frame();}
static void he_stands(float x,float y){
    float g[3];g[0]=x;g[1]=y;g[2]=76;AW_SourceToWorld(sv.name,g,ed[1].v.origin);
}

/* he sets out from 20000 19700, 300 from road_a's first place, to 22500 21980, 300 from road_b's end */
static void a_new_game(void){
    int at=1;
    memset(ed,0,sizeof(ed));memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(&cl,0,sizeof(cl));
    memset(&cls,0,sizeof(cls));memset(strings,0,sizeof(strings));memset(&aw_character,0,sizeof(aw_character));
    s_player=add_string(&at,"player");pr_strings=strings;
    sv.active=1;sv.num_edicts=2;sv.edicts=ed;Q_strcpy_bounded(sv.name,"here",sizeof(sv.name));map_x=1000;
    svs.maxclients=1;svs.clients=&client;client.edict=&ed[1];
    ed[1].v.classname=s_player;ed[1].v.health=100;
    ed[1].v.mins[0]=ed[1].v.mins[1]=-16;ed[1].v.mins[2]=-24;ed[1].v.maxs[0]=ed[1].v.maxs[1]=16;ed[1].v.maxs[2]=32;
    ed[1].v.view_ofs[2]=22;
    aw_character.current[0]=aw_character.maximum[0]=100;aw_character.current[1]=aw_character.maximum[1]=50;
    cls.signon=SIGNONS;key_dest=key_game;host_frametime=.05;
    fighters=fish=somewhere=resting=loading=over_it=glued=through=rock=fell=0;at_border=block_y=0;spawns++;
    AW_LocalFailsClear(&fails);
    he_stands(20000,19700);
}
static int sets_out(void){
    int mark;
    a_new_game();
    typed("aw_goto roads stuck on");
    mark=con_n;
    typed("aw_goto point 22500 21980 76 walk path");
    return mark;
}
/* on the way to the road, or ON it: some way along */
static void on_the_way(int mark,int on){
    int n;
    until(mark,on?"joined at its entry":"roads: stuck: to the road road_a");
    for(moved=n=0;aw_interact_frame && moved<(on?10:3) && n<20000;n++)frame();
}
/* the same map loaded anew while the walk is held, all of it there again before the hold ends; he stands at X Y then */
static void loaded_anew(float x,float y){map_loads(sv.name,map_x);he_stands(x,y);}

/* the walk held by a fighter at him, or by the rest after him */
static void held_by(int rest){
    int mark=con_n;
    if(rest){typed("aw_autorest on");ed[1].v.health=aw_character.current[0]=60;}
    fighters=1;until(mark,"attacked while");
    if(!rest)return;
    fighters=0;until(mark,"the walk holds for dbg autorest's rest");
}
static void let_go(void){fighters=0;resting=0;ed[1].v.health=aw_character.current[0]=100;}

static void the_walk(void){
    int mark=sets_out();
    ends();
    check(said(mark,"goto: done: reached")==1,"1. the walk","reached");
    check(said(mark,"roads: stuck (time 1 of 6 a run)")==1 && said(mark,"stuck no more")==1,"1. the walk","stuck once, over the roads");
    check(said(mark,"3980 long over the roads that passed in play")==1,"1. the walk","3980 over them");
}
static void a_load_while_held(const char *name,int on,int rest){
    int mark=sets_out(),n,plans,before;
    on_the_way(mark,on);held_by(rest);
    check(aw_interact_frame && AW_InteractFightBack(),name,"the walk is held");
    plans=said(mark,"roads: planning over");before=con_n;
    /* at the end of the way he was on: of road_a's last place, or of the road's first */
    if(on)loaded_anew(22000,20000);else loaded_anew(20015,20000);
    for(n=0;n<5;n++)frame();
    let_go();moved=0;
    until(before,"walk resumed after");
    check(said(before,"walk resumed after")==1,name,"the hold is over");
    for(n=0;n<5;n++)frame();
    check(!moved,name,"not a step on the old way");
    check(!said(before,"joined at its entry") && !said(before,"over a join"),name,"nothing of it taken as walked");
    check(said(before,"the scene was loaded anew")==1 && said(mark,"roads: planning over")==plans+1,name,
          "planned again from where he stands, once");
    ends();
    check(said(mark,"goto: done: reached")==1,name,"reached, one done line");
    check(said(mark,on?"1980 long over the roads that passed in play":"3980 long over the roads that passed in play")==1,name,
          "what he walked of the roads counted, and no more");
    typed("aw_autorest off");
}
static void over_a_border(const char *name,int on){
    int mark=sets_out(),plans;
    on_the_way(mark,0);
    plans=said(mark,"roads: planning over");
    if(on)on_the_way(mark,1);
    at_border=on?21000:1;
    until(mark,"by the engine's handoff");
    check(said(mark,"recovery: map border: ")==1,name,"the way goes on in the next map");
    if(!on){ends();check(said(mark,"roads: planning over")==plans,name,"nothing planned again for it");}
    else{
        int before=con_n,n;
        check(said(mark,"roads: planning over")==plans,name,"nothing planned again for it");
        held_by(0);loaded_anew(22000,20000);
        for(n=0;n<3;n++)frame();
        let_go();ends();
        check(said(before,"the scene was loaded anew")==1 && said(mark,"roads: planning over")==plans+1,name,
              "the next map loaded anew in a fight: planned again once");
    }
    check(said(mark,"goto: done: reached")==1,name,"reached, one done line");
    check(said(mark,on?"1980 long over the roads that passed in play":"3980 long over the roads that passed in play")==1,name,
          "all he walked of the roads counted");
}
/* the fight holds the walk along the road, and the next map is in play before it is over */
static void over_a_border_in_a_fight(const char *name){
    int mark=sets_out(),n,plans;
    on_the_way(mark,1);plans=said(mark,"roads: planning over");
    somewhere=1;for(n=0;n<20;n++)frame();
    moved=0;for(n=0;n<5;n++)frame();
    check(!moved && aw_interact_frame && !AW_InteractFightBack(),name,"he stands still for the fight");
    loading=1;frame();loading=0;map_loads("next",map_x+4000);
    for(n=0;n<20;n++)frame();
    check(!moved && said(mark,"by the engine's handoff")==1 && said(mark,"recovery: map border: ")==1,name,
          "the way is the next map's, and he still stands");
    somewhere=0;ends();
    check(said(mark,"roads: planning over")==plans,name,"nothing planned again for it");
    check(said(mark,"goto: done: reached")==1 && said(mark,"3980 long over the roads that passed in play")==1,name,
          "reached, all he walked of the roads counted");
}
/* as the walk sees it: the next map asked for, or the one in play spawned already and the player not in it yet (SPAWNED) */
static void a_load_seen(const char *name,int on,int spawned){
    int mark=sets_out(),n,before;
    on_the_way(mark,on);before=con_n;
    loading=!spawned;cls.signon=0;if(spawned)spawns++;
    for(n=0;n<5;n++)frame();
    loaded_anew(22000,20000);loading=0;cls.signon=SIGNONS;
    ends();
    check(said(before,"goto: done: failed")==1 && said(before,"goto: done:")==1,name,"ended once, as every walk does");
    check(!said(before,"roads: planning over"),name,"nothing planned after it");
}

/* as the command says it, and then a walk: 1 reached over the roads, 0 blocked and over none */
static void no_pair(const char *name,const char *there,const char *right,const char *why){
    int mark;
    folder=there;mark=con_n;typed("aw_goto roads status");
    check(said(mark,why)==1 && !said(mark,"belong together"),name,"said at once, and why");
    mark=sets_out();ends();
    check(said(mark,"goto: done: failed: blocked")==1 && !said(mark,"roads: stuck"),name,"blocked, over no road");
    folder=right;mark=sets_out();ends();
    check(said(mark,"goto: done: failed: blocked")==1 && !said(mark,"roads: stuck"),name,"none this session, the right pair there or not");
    mark=con_n;typed("aw_goto roads status");
    check(said(mark,"the tables belong together: route-roads.lut, ")==1,name,"asked by hand: they belong together");
    the_walk();
    mark=sets_out();typed("aw_goto roads status");
    check(said(mark,"not looked at while a run is on")==1,name,"not looked at while a run is on");
    ends();check(said(mark,"goto: done: reached")==1,name,"and that run goes on");
}

static void failed_before(const char *name){
    float at[3],dir[2];int mark,n,k,kept;
    mark=sets_out();until(mark,"roads: stuck (time 1 of 6 a run)");VectorCopy(ed[1].v.origin,at);ends();
    mark=sets_out();
    for(n=0;aw_interact_frame && n<20000 && hypot(ed[1].v.origin[0]-at[0],ed[1].v.origin[1]-at[1])>.5;n++)frame();
    for(k=0;k<8;k++){dir[0]=(float)cos(k*M_PI/4);dir[1]=(float)sin(k*M_PI/4);AW_PathfindFailAdd(at,dir,0);}
    check(!said(mark,"roads: stuck"),name,"every step from the place at the wall failed before, and he is not stuck yet");
    ends();
    check(said(mark,"roads: stuck (time 1 of 6 a run)")==1,name,"stuck there");
    check(said(mark,"goto: done: reached")==1 && said(mark,"3980 long over the roads that passed in play")==1,name,
          "reached over the roads all the same");
    for(kept=k=0;k<AW_LR_FAILS;k++)kept+=fails.f[k].used==1;
    check(kept>=8,name,"remembered again after it");
    mark=sets_out();until(mark,"roads: stuck: to the road road_a");glued=1;k=con_n;ends();
    check(said(k,"remembered as failed")>0 && said(k,"failed before")>0,"6. no step on the way to the road","its stalls are remembered and count");
    check(said(mark,"goto: done: failed: blocked")==1 && said(mark,"goto: done:")==1,"6. no step on the way to the road","ended blocked, once");
}

static void a_block(const char *name,float y){
    int mark=sets_out();
    block_y=y;ends();
    check(said(mark,"goto: done: reached")==1,name,"reached");
    check(said(mark,"is shut straight on: ")==1 && said(mark,"roads: stuck (time 1 of 6 a run)")==1,name,"one way round");
    check(!through,name,"never through the block");
    check(said(mark,"3980 long over the roads that passed in play")==1 && !said(mark,"left out that way"),name,
          "all of the road walked and counted, none left out");
}

/* from the rock to a target at its foot, at the original's Y 19200, 19460 or 19580; the edge is at 19600 */
static int from_the_rock(int y,int on,int shut){
    int mark;char line[96];
    a_new_game();
    rock=shut?2:1;ed[1].v.origin[2]=119;ed[1].v.flags=FL_ONGROUND;
    typed(on?"aw_goto roads stuck on":"aw_goto roads stuck off");
    mark=con_n;
    snprintf(line,sizeof(line),"aw_goto point 20250 %d 76 walk path",y);
    typed(line);
    return mark;
}
/* the done line printed since MARK */
static const char *done_line(int mark){
    static char line[2048];const char *at=strstr(con+mark,"goto: done: ");
    snprintf(line,sizeof(line),"%.*s",at?(int)strcspn(at,"\n"):0,at?at:"");
    return line;
}
static int times(const char *in,const char *what){int n=0;while((in=strstr(in,what))!=NULL){n++;in+=strlen(what);}return n;}
/* no road got him on: not reached, once, WHY and what was refused as the run without the roads said it, then the roads' words */
static void ends_as_it_was(const char *name,int mark,const char *why,int refused){
    const char *line=done_line(mark),*first=strstr(line,why),*last=strstr(line,"; roads: none that he can reach leads there");
    check(!strncmp(line,"goto: done: failed: not reached: ",33) && first && last && first<last && !fell,name,
          "not reached, why, and last what the roads said");
    check(said(mark,"goto: done: ")==1 && !said(mark,"failed: blocked") && !said(mark,"roads: stuck no more"),name,
          "one end, and never blocked");
    check(times(line,why)==1 && times(line,"not counted where")==refused && (!last || !strstr(last,"not counted where")),name,
          "nothing said twice");
}
static void the_other_ends(int off){
    static const char *const names[3]={"8. a ledge before it","8. another floor","8. right over it"},
                             *const whys[3]={": a ledge on the straight way to it",": another floor",": another floor"};
    static const int y[3]={19200,19460,19580};
    int k,mark,refused;char name[64];const char *line;
    for(k=0;k<3;k++){
        mark=from_the_rock(y[k],0,0);ends();line=done_line(mark);refused=times(line,"not counted where");
        check(!strncmp(line,"goto: done: failed: not reached: ",33) && strstr(line,whys[k]) && !fell,names[k],
              "the switch off: not reached, and why");
        check(!said(mark,"roads") && said(mark,"goto: done: ")==1,names[k],"the switch off: not a word of the roads");
        if(off)continue;
        mark=from_the_rock(y[k],1,0);ends();line=done_line(mark);
        check(said(mark,"roads: stuck (time 1 of 6 a run)")==1,names[k],"stuck once");
        if(k==2){ends_as_it_was(names[k],mark,whys[k],refused);continue;}
        check(said(mark,"stuck no more")==1 && !strncmp(line,"goto: done: reached",19) && said(mark,"goto: done: ")==1 && !fell,
              names[k],"over the road and reached, never over the edge");
        snprintf(name,sizeof(name),"%s, no road for him",names[k]);
        mark=from_the_rock(y[k],1,1);ends();ends_as_it_was(name,mark,whys[k],refused);
        mark=from_the_rock(y[k],1,0);on_the_way(mark,1);fighters=fish=1;ends();line=done_line(mark);
        check(!strncmp(line,"goto: done: failed: not reached: ",33) && times(line,whys[k])==1 &&
              times(line,"not counted where")==refused && strstr(line,"; recovery: a fight held it 60 s"),names[k],
              "a fight on the road that does not end: not reached, why, and the fight");
    }
}

int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);
    if(argc<2)return 2;
    folder=argv[1];
    cl_forwardspeed.value=200;cl_movespeedkey.value=2;
    AW_FightInit();
    AW_InteractInit();
    if(argc==3){
        the_other_ends(!strcmp(argv[2],"off"));
        printf("VERDICT: %d passed, %d failed\n",passed,failed);
        return failed?1:0;
    }
    the_walk();
    a_load_while_held("2. to the road, a fight",0,0);
    a_load_while_held("2. to the road, a rest",0,1);
    a_load_while_held("2. along the road, a fight",1,0);
    a_load_while_held("2. along the road, a rest",1,1);
    over_a_border("3. to the road, a border",0);
    over_a_border("3. along the road, a border",1);
    over_a_border_in_a_fight("3. along the road, a border in a fight");
    a_load_seen("4. to the road, a load",0,0);
    a_load_seen("4. along the road, a load",1,0);
    a_load_seen("4. to the road, a map just spawned",0,1);
    a_load_seen("4. along the road, a map just spawned",1,1);
    failed_before("6. failed before");
    a_block("7. a block across the road",21017);
    a_block("7. a block at its first step",20035);
    if(argc>3){
        no_pair("5. no table",argv[2],argv[1],"goto: roads: none to plan over this session (route-stretches.lut: ");
        no_pair("5. another pair",argv[3],argv[1],"goto: roads: none to plan over this session (route-roads.lut: ");
    }
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed?1:0;
}
