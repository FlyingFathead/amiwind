/* SPDX-License-Identifier: GPL-2.0-or-later
 * FOLLOWER-FALLS-BEHIND-ON-WALK-74: a script follower (aw_ambient.c follow_think's rules: OpenMW's follow distance, no
 * placement inside a cell, no speed matching) keeps up with the player on a real walk, so the door takes it along.
 *
 * The walk is the escort's last leg in the Lower Waistworks (Vivec, map vqi007, Interior, base game): the player's
 * goto from the room's point 39 (1027 1145) along the north hall, down the walkway at x 960, west into the corridor
 * whose mouth a resident (Seryn Othralen, ref 287896, spawn spot 957 1041) wanders in, and on to Jobasha's door
 * (ref 216250, reached at local 575 977). Two of the v0.0.74-dev9 escort runs give the player's points, at their
 * pace: fix4 (the run that left the follower 369 behind: its second and a half held at 948 1010 with the resident in
 * the way, then round its north side) and fix2 (side steps south round the resident at the mouth). Where the resident
 * stands is read from the goto's side-step lines (fix2 and fix4 at the mouth, fix3 and fix5 on the walkway beside the
 * stairs' landing), checked against the player's track: the player's box never passes through it (fair_spot).
 *
 * The room, on two levels: where a person's box (14.64 x 14.24, the actors' and the player's) has standing room, read
 * from that build's room record (chimi/rooms/vqi007.crm: its placements' collision piece tables) on a one- and
 * two-unit grid, written below as the rectangles the box's centre may stand in. The corridor to the door runs over a
 * second corridor of the same width one level down, the dead end reached by the stairs beside the walkway.
 *
 * The follower walks through aw_companion.c AW_FollowThink with the ladder of aw_npcpath.c and the rules of
 * aw_ambient.c follow_think (distance 16 + both boxes, kind follower, OpenMW AiFollow's run and walk
 * AW_FOLLOW_SPEED_AIFOLLOW, place 0, a think every 0.1 s, standing within the distance less 7.5 and walking again
 * beyond it plus 7.5, the distance feet to feet). Its step slides along the box faces it meets, as the player's walk
 * does (aw_walk.c AW_ActorStep through AW_WalkPlayer), and goes up and down the stairs.
 *
 * The check: when the player reaches the door (no wait there), the follower kept up: on the player's level and within
 * half the door's reach of followers (aw_ambient.h AW_FOLLOWER_RANGE, 200; OpenMW actionteleport.cpp getFollowers,
 * 800 of the original's), the distance feet to feet as AW_AmbientFollowersOf measures it (OpenMW's positions; from
 * the player's box's middle before v0.0.76). Before the change, the follower was held in the mouth (fix2's walk, 374
 * at the door) or went down the stairs to the corridor below (fix4's walk, 215 there, one level down). And a follower
 * held for good says so on the console with its place, again and again, never only once.
 *
 * A crowd: people standing on the walk (on the walkway, at the stairs' landing and in the north hall, each where the
 * player's box went by it), the follower keeps up through them. The run and the walk: OpenMW's follow runs when the
 * followed actor is farther than 450 original units and walks again under 325 (aifollow.cpp 217-228; ours ran beyond
 * twice its distance, about 300, and walked under it).
 *
 * Run with arguments it is a probe: X Y of the resident [mode] [t: traced, 2: fix2's walk] [WX WY LEG: where the
 * resident walks, from the player's point LEG]; or "crowd 4|2 MODE [t] X Y ...": people standing at X Y, the walk of
 * fix4 or fix2. */
#include "quakedef.h"
#include <assert.h>
#include "aw_anim.h"
#include "aw_follow.h"
#include <stdarg.h>

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;keydest_t key_dest;
int host_framecount;double host_frametime=.1;char *pr_strings;dprograms_t *progs;byte *host_basepal;
unsigned long aw_sv_move_calls;
int (*aw_companion_crosshair)(int,int);int (*aw_companion_buttons)(int);
void (*aw_companion_scene)(edict_t *);int (*aw_companion_home)(edict_t *,vec3_t,vec3_t);
static char strings[64]="\0aw_npc\0Huleeya\0";
static edict_t edicts[8];static client_t client;static dprograms_t program;static model_t model;
static byte palette[768];static eval_t fields[8][8];static double clock_now;

edict_t *EDICT_NUM(int n){return &edicts[n];}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    static const char *names[]={"aw_ref","aw_intro_role","aw_hello_distance","aw_moving","aw_walk_step","aw_idle_step"};
    int i;for(i=0;i<6;i++)if(!strcmp(name,names[i]))return &fields[e-edicts][i];
    return NULL;
}
edict_t *ED_Alloc(void){edict_t *e=&edicts[sv.num_edicts++];memset(e,0,sizeof(*e));return e;}
void ED_Free(edict_t *e){e->free=1;}
void SV_LinkEdict(edict_t *e,qboolean touch){(void)e;(void)touch;}
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach){(void)p;(void)angles;(void)reach;return NULL;}
int AW_CombatSlotState(edict_t *e,float *health){(void)e;(void)health;return 0;}
int AW_CombatTestEngage(edict_t *t,int dead){(void)t;(void)dead;return 0;}
void Draw_Fill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
double Sys_FloatTime(void){return clock_now+=.0001;}
const aw_anim_t *AW_AnimOf(edict_t *e){
    static aw_anim_t a;int i=(int)e->v.modelindex;AW_AnimDefault(&a,i>0 && i<MAX_MODELS && sv.models[i]?sv.models[i]->numframes:1);return &a;
}
void AW_AnimSounds(edict_t *e,const aw_anim_t *a,int group,unsigned long crossed,int medium){(void)e;(void)a;(void)group;(void)crossed;(void)medium;}
int AW_AnimMedium(edict_t *e){(void)e;return AW_ANIM_DRY;}
int AW_AnimMover(edict_t *e,int on){(void)e;(void)on;return 0;}
int AW_AnimMoving(edict_t *e){(void)e;return 0;}
static char console[65536];
void Con_Printf(char *f,...){va_list v;size_t n=strlen(console);va_start(v,f);
    if(n<sizeof(console)-512){vsnprintf(console+n,sizeof(console)-n,f,v);}
    va_end(v);}
void Sys_Error(char *f,...){(void)f;abort();}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float Q_atof(char *s){return (float)atof(s);}
void Cmd_AddCommand(char *name,xcommand_t f){(void)name;(void)f;}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
void Cvar_SetValue(char *name,float value){(void)name;(void)value;}
int Cmd_Argc(void){return 0;}
char *Cmd_Argv(int i){(void)i;return "";}

/* aw_ambient.h AW_FOLLOWER_RANGE (tests/test_companion_native.py keeps the two equal) */
#define AW_FOLLOWER_RANGE_TEST 200.0f

/* ---- the room: where a person's box centre has standing room, on two levels and the stairs between ----
 * Read from the room record's collision on a two-unit grid at the feet heights 3360 (the walk's level), 3344, 3328,
 * 3312 (the north stairs) and 3296 (the level below): the corridor to the door runs over a second corridor of the same
 * width (y 1012..1036) one level down, reached by the stairs that go down west from the landing beside the walkway
 * (the room's points 31, 87 and 16: 960 1088 3360, 860 1087 3328, 768 1088 3296). Each rectangle holds box centres;
 * its floor rises from Z0 at X0 to Z1 at X1 (the stairs: 16 units every 32, written as their slope), and the box fits
 * under TOP. The second stairs at the walkway's south end (points 28, 86, 13) are left out. */
#define FLOOR 3360.0f
#define BELOW 3296.0f
#define HALF_X 7.32f
#define HALF_Y 7.12f
#define TALL 33.25f
typedef struct {float x0,x1,y0,y1,z0,z1,top;} region_t;
#define UP(x0,x1,y0,y1) {x0,x1,y0,y1,FLOOR,FLOOR,3424}
#define DOWN(x0,x1,y0,y1) {x0,x1,y0,y1,BELOW,BELOW,3352}
static const region_t room[]={
    UP(938,1100,1138,1166),UP(946,1100,1124,1138),      /* the north hall (from the room's point 39 east to west) */
    UP(946,988,962,1124),                               /* the walkway at x 960 */
    UP(908,946,1074,1102),                              /* the stairs' top landing beside the walkway */
    UP(562,946,1012,1036),                              /* the corridor west to the door */
    UP(924,946,1036,1037.5f),UP(926,946,1037.5f,1039.5f),UP(938,946,1039.5f,1040.5f),   /* the mouth's north corner */
    UP(940,946,1040.5f,1041.5f),UP(943,946,1041.5f,1043.5f),UP(944,946,1043.5f,1046.5f),
    UP(922,946,1010.5f,1012),UP(926,946,1008.5f,1010.5f),UP(938,946,1007.5f,1008.5f),   /* the mouth's south corner */
    UP(940,946,1006.5f,1007.5f),UP(943,946,1004.5f,1006.5f),UP(944,946,1001.5f,1004.5f),
    UP(562,590,950,1046),                               /* the door's alcove at the corridor's west end */
    {795,923,1074,1102,BELOW,FLOOR,3424},               /* the north stairs, down west from the landing */
    DOWN(756,806,1074,1088),DOWN(772,806,1088,1102),    /* their foot, and the way south to the lower corridor */
    DOWN(756,784,1040,1074),DOWN(748,790,1036,1040),
    DOWN(748,1040,1012,1036)                            /* the lower corridor, under the corridor to the door */
};
#define REGIONS (int)(sizeof(room)/sizeof(room[0]))
static float floor_of(const region_t *r,float x){
    float t=r->x1>r->x0?(x-r->x0)/(r->x1-r->x0):0;
    return r->z0+(r->z1-r->z0)*(t<0?0:t>1?1:t);
}
static float blocker[2],spot[2]={933,1016};static int blocked_by_resident=1;
static int overlap(float x,float y,const float at[2]){return fabs(x-at[0])<2*HALF_X && fabs(y-at[1])<2*HALF_Y;}
/* the floor under a box centre at (x,y) within RISE of FEET (the highest such), the box fitting above it; 0 none */
static int floor_near(float x,float y,float feet,float rise,float *z){
    int i,found=0;float best=0,f;
    for(i=0;i<REGIONS;i++){
        const region_t *r=&room[i];
        if(x<r->x0 || x>r->x1 || y<r->y0 || y>r->y1)continue;
        f=floor_of(r,x);
        if(f>feet+rise || f<feet-rise || f+TALL>r->top)continue;
        if(!found || f>best){best=f;found=1;}
    }
    if(found && z)*z=best;
    return found;
}
/* the resident stands on the walk's level */
/* and the people standing on the walk's level (a crowd; none but the resident unless a case sets them) */
#define CROWD 8
static float crowd[CROWD][2];static int crowd_n;
static int resident_at(float x,float y,float feet){
    int i;
    if(!(feet<FLOOR+TALL && feet+TALL>FLOOR))return 0;
    for(i=0;i<crowd_n;i++)if(overlap(x,y,crowd[i]))return 1;
    return blocked_by_resident && overlap(x,y,blocker);
}
/* a box with its feet at FEET at (x,y): inside the open space (some floor at or below it, the box under that space's
 * top) and clear of the resident */
static int box_free3(float x,float y,float feet){
    int i;
    if(resident_at(x,y,feet))return 0;
    for(i=0;i<REGIONS;i++){
        const region_t *r=&room[i];
        if(x<r->x0 || x>r->x1 || y<r->y0 || y>r->y1)continue;
        if(floor_of(r,x)<=feet+.01f && feet+TALL<=r->top)return 1;
    }
    return 0;
}
static int room_free(float x,float y){return floor_near(x,y,FLOOR,.01f,NULL);}
static int box_free(float x,float y){return !resident_at(x,y,FLOOR) && room_free(x,y);}
/* The resident's wander after the player went by: to the one point of the room's path grid within its wander's reach
 * (32 units of its own spot 957 1041): point 29, 960 1024, the walkway at the corridor's mouth (OpenMW aiwander.cpp's
 * allowed nodes; from 933 1016, 34.6 from its spot, every destination lies that way), at a person's walk (150 of the
 * original's units a second), a step every tenth of a second; a step into the follower's or the player's box is
 * refused, and ten refused steps in a row end its walk where it stands (aw_ambient.c STUCK_STEPS, the original's
 * countBeforeReset), as a resident met head on does. WANDER_LEG: the player's point it starts at. */
static float wander_to[2]={960,1024};static int wander_leg=8;
static int resident_walks,resident_refused,resident_idle;
#define RESIDENT_IDLE 30        /* a stopped wander chooses again after an idle (aw_ambient.c S_CHOOSE): 3 s */
static void resident_step(const edict_t *p,const edict_t *e){
    float dx=wander_to[0]-blocker[0],dy=wander_to[1]-blocker[1],d=(float)sqrt(dx*dx+dy*dy),s=37.5f*.1f,to[2];
    if(resident_idle && !--resident_idle){resident_walks=1;resident_refused=0;}
    if(!resident_walks)return;
    if(d<=s){to[0]=wander_to[0];to[1]=wander_to[1];}
    else{to[0]=blocker[0]+dx/d*s;to[1]=blocker[1]+dy/d*s;}
    if(overlap(e->v.origin[0],e->v.origin[1],to) || overlap(p->v.origin[0],p->v.origin[1],to) || !room_free(to[0],to[1])){
        if(++resident_refused>=10){resident_walks=0;resident_idle=RESIDENT_IDLE;}
        return;
    }
    blocker[0]=to[0];blocker[1]=to[1];resident_refused=0;
    if(d<=s)resident_walks=0;                   /* there */
}
/* a box swept level from A to B with its feet at FEET: clear when every quarter unit along it is open */
static float swept(const float a[2],const float b[2],float feet){
    float dx=b[0]-a[0],dy=b[1]-a[1],len=(float)sqrt(dx*dx+dy*dy);int n=(int)(len*4)+1,i;
    for(i=1;i<=n;i++)if(!box_free3(a[0]+dx*i/n,a[1]+dy*i/n,feet))return (float)(i-1)/n;
    return 1;
}
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;float z;(void)type;(void)e;aw_sv_move_calls++;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    if(mi[0]==0 && ma[0]==0)return t;                         /* point traces (sight): clear */
    if(!box_free3(a[0],a[1],a[2]+mi[2])){t.startsolid=t.allsolid=1;t.fraction=0;return t;}
    if(a[0]==b[0] && a[1]==b[1]){                             /* the box dropped: the floor it meets on the way */
        float top=a[2]+mi[2],bottom=b[2]+mi[2];
        if(bottom<top && floor_near(a[0],a[1],(top+bottom)/2,(top-bottom)/2,&z)){
            t.fraction=(top-z)/(top-bottom);t.endpos[2]=z-mi[2];t.plane.normal[2]=1;
        }
        return t;
    }
    t.fraction=swept(a,b,a[2]+mi[2]);
    t.endpos[0]=a[0]+(b[0]-a[0])*t.fraction;t.endpos[1]=a[1]+(b[1]-a[1])*t.fraction;
    return t;
}
/* the actor's step: the move in quarter-unit slices, each on the floor within a step of the feet (the stairs' rise
 * taken, as the player's walk climbs and goes down them), sliding along the face it meets (the axis that is free) */
static int steps,slid;
static int step_to(float x,float y,float *feet){
    float z;
    if(!floor_near(x,y,*feet,8.75f,&z) || resident_at(x,y,z))return 0;
    *feet=z;return 1;
}
qboolean AW_ActorStep(edict_t *e,vec3_t move,double dt){
    float len=(float)sqrt(move[0]*move[0]+move[1]*move[1]),sx,sy,x=e->v.origin[0],y=e->v.origin[1],z=e->v.origin[2];
    int n,i,moved=0;
    (void)dt;aw_sv_move_calls+=3;steps++;
    if(len<=0)return false;
    n=(int)(len*4)+1;sx=move[0]/n;sy=move[1]/n;
    for(i=0;i<n;i++){
        if(step_to(x+sx,y+sy,&z)){x+=sx;y+=sy;moved=1;}
        else if(sx!=0 && step_to(x+sx,y,&z)){x+=sx;moved=1;slid++;}
        else if(sy!=0 && step_to(x,y+sy,&z)){y+=sy;moved=1;slid++;}
    }
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=z;
    return moved;
}

/* ---- the player's walks: the goto's points of two runs of the escort, at their pace ---- */
static const float track4[][3]={                 /* the run that left the follower behind: x, y, seconds held there */
    {1027,1145,0},{967,1151,0},{960,1095,0},{960,1027,0},{960,1026,0},
    {948,1010,1.5f},                             /* no nearer for a second and a half: the resident in the way */
    {948,1032,0},{916,1032,0},                   /* once round it to the right (north) */
    {912,1018,0},{903,1021,0},{839,1024,0},{775,1023,0},{711,1023,0},{647,1024,0},{579,1024,0},{576,980,0},{575,977,0}
};
static const float track2[][3]={                 /* the run before it: side steps to the left (south) round the resident */
    {1029,1148,0},{967,1153,0},{960,1095,0},{960,1031,0},{960,1030,0},{959,1021,0},{958,1021,0},{954,1015,0},
    {954,1014,0},{917,1016,0},{903,1021,0},{835,1024,0},{775,1024,0},{707,1023,0},{647,1024,0},{579,1024,0},{576,971,0}
};
static const float (*track)[3]=track4;static int TRACK=(int)(sizeof(track4)/sizeof(track4[0]));
static float PACE=52.0f;    /* fix4: 1127 units in 25 s, less the long frame (2.2 s) and the hold; fix2: 1143 in 23 s */
static void use_track(int run){
    if(run==2){track=track2;TRACK=(int)(sizeof(track2)/sizeof(track2[0]));PACE=50.0f;}
    else{track=track4;TRACK=(int)(sizeof(track4)/sizeof(track4[0]));PACE=52.0f;}
}
static int leg;static float held;
static int player_walk(edict_t *p,float dt){            /* 1 when the door is reached */
    float left=PACE*dt;
    while(left>0 && leg<TRACK-1){
        float dx=track[leg+1][0]-p->v.origin[0],dy=track[leg+1][1]-p->v.origin[1],d=(float)sqrt(dx*dx+dy*dy);
        if(held>0){held-=dt;return 0;}
        if(d<=left){p->v.origin[0]=track[leg+1][0];p->v.origin[1]=track[leg+1][1];left-=d;leg++;held=track[leg][2];
                    if(held>0)return 0;continue;}
        p->v.origin[0]+=dx/d*left;p->v.origin[1]+=dy/d*left;left=0;
    }
    return leg>=TRACK-1;
}

/* a resident standing at AT is consistent with the walk: the player's box, all along its track, stays clear of it */
static int fair_spot(const float at[2]){
    int i,k,n;
    for(i=0;i+1<TRACK;i++){
        float dx=track[i+1][0]-track[i][0],dy=track[i+1][1]-track[i][1];
        n=(int)(sqrt(dx*dx+dy*dy)*2)+1;
        for(k=0;k<=n;k++)if(overlap(track[i][0]+dx*k/n,track[i][1]+dy*k/n,at))return 0;
    }
    return 1;
}
/* the distance follow_think and AW_AmbientFollowersOf measure: feet to feet, in 3D (OpenMW's positions; v0.0.76) */
static float gap_feet(edict_t *a,edict_t *b){
    float dx=a->v.origin[0]-b->v.origin[0],dy=a->v.origin[1]-b->v.origin[1],
          dz=a->v.origin[2]+a->v.mins[2]-b->v.origin[2]-b->v.mins[2];
    return (float)sqrt(dx*dx+dy*dy+dz*dz);
}
static int count(const char *text,const char *what){int n=0;for(;(text=strstr(text,what));text++)n++;return n;}

/* One walk: the follower starts on the player's track 38 units behind; RESIDENT 0: none; 1: the resident stands in the
 * mouth where the player went round it; 2: and walks back toward its own spot once the player is past it. */
static int tracing;static float level_at_door;
static float walk(int resident,float *worst,float *gap_at_door){
    static aw_follow_t f;edict_t *p=&edicts[1],*e=&edicts[2];float fd,th,d;int moving=0,i,done=0;size_t said=0;
    blocked_by_resident=resident!=0;blocker[0]=spot[0];blocker[1]=spot[1];resident_walks=resident_refused=resident_idle=0;
    memset(p,0,sizeof(*p));memset(e,0,sizeof(*e));
    p->v.origin[0]=track[0][0];p->v.origin[1]=track[0][1];p->v.origin[2]=FLOOR+16.625f;
    p->v.mins[0]=-HALF_X;p->v.mins[1]=-HALF_Y;p->v.mins[2]=-16.625f;p->v.maxs[0]=HALF_X;p->v.maxs[1]=HALF_Y;p->v.maxs[2]=16.625f;
    p->v.view_ofs[2]=13;p->v.health=100;
    e->v.origin[0]=track[0][0]+38;e->v.origin[1]=track[0][1];e->v.origin[2]=FLOOR;e->v.modelindex=1;e->v.solid=SOLID_SLIDEBOX;
    e->v.mins[0]=-HALF_X;e->v.mins[1]=-HALF_Y;e->v.maxs[0]=HALF_X;e->v.maxs[1]=HALF_Y;e->v.maxs[2]=33.25f;
    AW_FollowStart(&f,e);leg=0;held=0;*worst=0;console[0]=0;
    for(i=0;i<1200 && !done;i++){
        aw_follow_rules_t r;float at[3];
        sv.time+=.1;host_framecount++;
        done=player_walk(p,.1f);
        if(resident==2 && leg>=wander_leg && !resident_walks && !resident_idle && blocker[0]==spot[0] && blocker[1]==spot[1])
            resident_walks=1;                     /* the player is past it (912 1018): its wander takes it home */
        resident_step(p,e);
        /* aw_ambient.c follow_think: OpenMW's distance (16 + both boxes), stand within it less 7.5, walk beyond plus 7.5,
         * feet to feet */
        fd=16.0f+p->v.maxs[0]+2*e->v.maxs[0];th=moving?fd-7.5f:fd+7.5f;d=gap_feet(p,e);
        if(d<=th)moving=0;
        else{
            moving=1;
            r.distance=(int)fd;r.kind=AW_ACTOR_FOLLOWER;r.mimic=AW_FOLLOW_SPEED_AIFOLLOW;r.place=0;r.name="Follower";
            at[0]=p->v.origin[0];at[1]=p->v.origin[1];at[2]=p->v.origin[2]+p->v.mins[2];
            AW_FollowThink(&f,e,p,at,&r,.1f);
        }
        d=gap_feet(p,e);if(d>*worst)*worst=d;
        if(tracing){
            printf("%5.1f player %4.0f %4.0f follower %6.2f %7.2f %6.1f mode %d gap %3.0f resident %6.2f %7.2f%s",
                   i*.1,p->v.origin[0],p->v.origin[1],e->v.origin[0],e->v.origin[1],e->v.origin[2],f.path.mode,d,
                   blocker[0],blocker[1],strlen(console)>said?"; ":"\n");
            if(strlen(console)>said){fputs(console+said,stdout);said=strlen(console);}
        }
    }
    assert(done);
    *gap_at_door=gap_feet(p,e);
    level_at_door=e->v.origin[2];
    printf("follow walk, %s%s: the door reached at %.1f s; the follower %.0f from the player there (at %.0f %.0f %.0f), "
           "%.0f at most on the way; %d stuck lines, %d evade lines\n",resident==2?"the resident steps into the mouth":
           resident?"the resident in the mouth":"no resident",resident && !fair_spot(spot)?" (in the player's way)":"",
           i*.1,*gap_at_door,e->v.origin[0],e->v.origin[1],e->v.origin[2],*worst,count(console,"Follower stuck"),
           count(console,"evades"));
    return *gap_at_door;
}

/* Held for good: a person stands across the corridor (the box has no room past it on either side) between the
 * follower and the player, who walks on to the door and waits there 20 s. The follower cannot pass; the console says
 * so, with its place, the gap and its search, every few seconds, never only once. Returns the evade lines. */
static int held_walk(void){
    static aw_follow_t f;edict_t *p=&edicts[1],*e=&edicts[2];float fd,th,d;int moving=0,i,lines;const char *at;
    blocked_by_resident=1;blocker[0]=900;blocker[1]=1024;resident_walks=resident_refused=resident_idle=0;
    use_track(4);
    memset(p,0,sizeof(*p));memset(e,0,sizeof(*e));
    p->v.origin[0]=track[10][0];p->v.origin[1]=track[10][1];p->v.origin[2]=FLOOR+16.625f;
    p->v.mins[0]=-HALF_X;p->v.mins[1]=-HALF_Y;p->v.mins[2]=-16.625f;p->v.maxs[0]=HALF_X;p->v.maxs[1]=HALF_Y;p->v.maxs[2]=16.625f;
    p->v.view_ofs[2]=13;p->v.health=100;
    e->v.origin[0]=930;e->v.origin[1]=1024;e->v.origin[2]=FLOOR;e->v.modelindex=1;e->v.solid=SOLID_SLIDEBOX;
    e->v.mins[0]=-HALF_X;e->v.mins[1]=-HALF_Y;e->v.maxs[0]=HALF_X;e->v.maxs[1]=HALF_Y;e->v.maxs[2]=33.25f;
    AW_FollowStart(&f,e);leg=10;held=0;console[0]=0;
    for(i=0;i<300;i++){
        aw_follow_rules_t r;float goal[3];
        sv.time+=.1;host_framecount++;
        player_walk(p,.1f);
        fd=16.0f+p->v.maxs[0]+2*e->v.maxs[0];th=moving?fd-7.5f:fd+7.5f;d=gap_feet(p,e);
        if(d<=th)moving=0;
        else{
            moving=1;
            r.distance=(int)fd;r.kind=AW_ACTOR_FOLLOWER;r.mimic=AW_FOLLOW_SPEED_AIFOLLOW;r.place=0;r.name="Follower";
            goal[0]=p->v.origin[0];goal[1]=p->v.origin[1];goal[2]=p->v.origin[2]+p->v.mins[2];
            AW_FollowThink(&f,e,p,goal,&r,.1f);
        }
        if(tracing)printf("%5.1f player %4.0f %4.0f follower %6.2f %7.2f %6.1f mode %d gap %3.0f stuck %d\n",i*.1,
                          p->v.origin[0],p->v.origin[1],e->v.origin[0],e->v.origin[1],e->v.origin[2],f.path.mode,d,
                          (int)f.stuck);
    }
    lines=count(console,"Follower evades");
    printf("follow walk, held for good behind a person across the corridor: %d stuck lines, %d evade lines in 30 s; the "
           "follower at %.0f %.0f %.0f\n",count(console,"Follower stuck"),lines,e->v.origin[0],e->v.origin[1],
           e->v.origin[2]);
    for(at=console;(at=strstr(at,"Follower "));at++){                  /* each with its place, the gap and its search */
        const char *end=strchr(at,'\n');
        assert(end && strstr(at,"; at ") && strstr(at,"; at ")<end && strstr(at," away, its search ")<end);
    }
    return lines;
}

/* OpenMW AiFollow's run and walk (aifollow.cpp 217-228): the player stands in the corridor; the follower, set down
 * GAP east of it, takes a think's step. Returns the step's length (walk 12, run 20 in a think of 0.1 s). With RUNNING
 * the follower ran on its think before (its flag). */
static float follow_step(aw_follow_t *f,float gap,int fresh){
    edict_t *p=&edicts[1],*e=&edicts[2];aw_follow_rules_t r;float at[3],was;
    blocked_by_resident=0;crowd_n=0;
    if(fresh){
        memset(p,0,sizeof(*p));memset(e,0,sizeof(*e));
        p->v.origin[0]=600;p->v.origin[1]=1024;p->v.origin[2]=FLOOR+16.625f;
        p->v.mins[0]=-HALF_X;p->v.mins[1]=-HALF_Y;p->v.mins[2]=-16.625f;p->v.maxs[0]=HALF_X;p->v.maxs[1]=HALF_Y;
        p->v.maxs[2]=16.625f;p->v.view_ofs[2]=13;p->v.health=100;
        e->v.origin[1]=1024;e->v.origin[2]=FLOOR;e->v.modelindex=1;e->v.solid=SOLID_SLIDEBOX;
        e->v.mins[0]=-HALF_X;e->v.mins[1]=-HALF_Y;e->v.maxs[0]=HALF_X;e->v.maxs[1]=HALF_Y;e->v.maxs[2]=33.25f;
        e->v.origin[0]=600+gap;AW_FollowStart(f,e);console[0]=0;
    }
    r.distance=(int)(16.0f+p->v.maxs[0]+2*e->v.maxs[0]);r.kind=AW_ACTOR_FOLLOWER;r.mimic=AW_FOLLOW_SPEED_AIFOLLOW;
    r.place=0;r.name="Follower";
    at[0]=p->v.origin[0];at[1]=p->v.origin[1];at[2]=p->v.origin[2]+p->v.mins[2];
    was=e->v.origin[0];sv.time+=.1;host_framecount++;
    AW_FollowThink(f,e,p,at,&r,.1f);
    return was-e->v.origin[0];
}
static void run_rule(void){
    static aw_follow_t f;float s,gap;int runs=0,walks=0;
    /* 100 away (400 original): it walks (before: it ran, beyond twice its distance of 38) */
    s=follow_step(&f,100,1);
    printf("follow run rule: 100 away, a step of %.1f\n",s);
    assert(s>11.5f && s<12.5f);
    /* 113 away (452): it runs; on in to 82 it keeps running (the dead zone, 325 to 450), under 81.25 it walks */
    s=follow_step(&f,113,1);
    printf("follow run rule: 113 away, a step of %.1f\n",s);
    assert(s>19.5f && s<20.5f);
    for(gap=113-s;gap>60;gap-=s){
        int before=(int)floor(edicts[2].v.origin[0])-600;
        s=follow_step(&f,0,0);
        printf("follow run rule: %d away, a step of %.1f\n",before,s);
        if(before>=82){assert(s>19.5f && s<20.5f);runs++;}
        else if(before<81){assert(s>11.5f && s<12.5f);walks++;}
    }
    assert(runs>=1 && walks>=1);
}

/* The crowd: people standing where the player's box went by them (fair_spot), the follower 38 behind at the start;
 * returns the gap at the door */
static float crowd_walk(int run,const float (*at)[2],int n,float *worst){
    float door;int i;
    use_track(run);crowd_n=0;
    for(i=0;i<n && i<CROWD;i++){
        assert(room_free(at[i][0],at[i][1]) && fair_spot(at[i]));
        crowd[crowd_n][0]=at[i][0];crowd[crowd_n][1]=at[i][1];crowd_n++;
    }
    walk(0,worst,&door);crowd_n=0;
    return door;
}

int main(int argc,char **argv){
    float worst,door;
    setvbuf(stdout,NULL,_IONBF,0);
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;host_basepal=palette;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=3;sv.models[1]=&model;model.numframes=21;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=&edicts[1];cls.state=ca_connected;key_dest=key_game;
    AW_CompanionInit();
    if(argc>=4 && !strcmp(argv[1],"crowd")){    /* a probe: crowd 4|2 MODE [t] X Y ...: people standing at X Y */
        int k=4;static float at[CROWD][2];int n=0;
        if(argc>k && argv[k][0]=='t'){tracing=1;k++;}
        for(;k+1<argc && n<CROWD;k+=2,n++){at[n][0]=(float)atof(argv[k]);at[n][1]=(float)atof(argv[k+1]);}
        use_track(atoi(argv[2])==2?2:4);crowd_n=0;
        for(k=0;k<n;k++){
            printf("person %d at %.0f %.0f: %s, %s\n",k,at[k][0],at[k][1],room_free(at[k][0],at[k][1])?"room":"no room",
                   fair_spot(at[k])?"clear of the player's walk":"in the player's way");
            crowd[crowd_n][0]=at[k][0];crowd[crowd_n][1]=at[k][1];crowd_n++;
        }
        walk(atoi(argv[3]),&worst,&door);fputs(console,stdout);return 0;
    }
    if(argc>=2 && !strcmp(argv[1],"held")){     /* a probe of the held walk [t: traced] */
        tracing=argc>2;held_walk();fputs(console,stdout);return 0;
    }
    if(argc>=3){                                 /* a probe: X Y of the resident [mode] [t: traced, 2: fix2's walk] */
        spot[0]=(float)atof(argv[1]);spot[1]=(float)atof(argv[2]);tracing=argc>4 && argv[4][0]=='t';
        use_track(argc>4 && strchr(argv[4],'2')?2:4);
        if(argc>7){wander_to[0]=(float)atof(argv[5]);wander_to[1]=(float)atof(argv[6]);wander_leg=atoi(argv[7]);}
        walk(argc>3?atoi(argv[3]):1,&worst,&door);fputs(console,stdout);return 0;
    }

    /* Kept up: at the door the follower is on the player's level and within half the door's reach of followers (it
     * walks at its distance, 46, behind; the door takes it along up to 200). */
#define KEPT_UP(door) ((door)<=AW_FOLLOWER_RANGE_TEST/2 && fabs(level_at_door-FLOOR)<24)
    /* the walks without the resident: the follower keeps its distance round the corner and through the corridor */
    use_track(4);walk(0,&worst,&door);
    assert(KEPT_UP(door) && worst<=AW_FOLLOWER_RANGE_TEST);
    use_track(2);walk(0,&worst,&door);
    assert(KEPT_UP(door) && worst<=AW_FOLLOWER_RANGE_TEST);

    /* fix4's walk, the resident in the mouth where the player waited for it and went round its north side (933 1016) */
    use_track(4);spot[0]=933;spot[1]=1016;assert(fair_spot(spot));
    walk(1,&worst,&door);
    assert(KEPT_UP(door));

    /* fix2's walk, the resident on the mouth's north side (931 1033), passed on its south as the player's side steps
     * went: before, the follower met it, searched round and was held in the mouth, about 370 behind at the door (fix4's
     * 369, left behind) */
    use_track(2);spot[0]=931;spot[1]=1033;assert(fair_spot(spot));
    walk(1,&worst,&door);
    fputs(console,stdout);
    assert(KEPT_UP(door));

    /* fix4's walk, a person on the walkway's east side beside the stairs' landing (976 1076; the goto of the runs
     * fix3 and fix5 stepped round the resident there, at 960 1092 and 960 1085 heading south): before, the follower
     * went round it through the landing, down the stairs toward the player and stood at the dead end of the corridor
     * one level down, 190 to 215 from the player at the door (fix2, fix3 and fix5 ended 194, 193 and 190 away and were
     * taken along by a few units) */
    use_track(4);spot[0]=976;spot[1]=1076;assert(fair_spot(spot));
    walk(1,&worst,&door);
    fputs(console,stdout);
    assert(KEPT_UP(door));

    /* the resident walks home through the mouth as the player goes by (its spot 957 1041, and the path grid's point 29,
     * 960 1024) */
    use_track(4);spot[0]=933;spot[1]=1016;wander_to[0]=957;wander_to[1]=1041;wander_leg=8;
    walk(2,&worst,&door);
    assert(KEPT_UP(door));
    wander_to[0]=960;wander_to[1]=1024;wander_leg=9;
    walk(2,&worst,&door);
    assert(KEPT_UP(door));

    /* a crowd on fix4's walk and on fix2's: people on the walkway beside the player's way down it, at the stairs'
     * landing, at the walkway's foot and in the north hall, each where the player's box went by it. Before the trail
     * and the evade (b504cd039e) the follower went round them down the stairs to the corridor one level below (203 and
     * 210 from the player at the door) or stood at the walkway's top (397): left behind */
    {
        static const float hall[][2]={{1006,1129},{976,1064},{981,994},{931,1094}};
        static const float walkway[][2]={{981,1114},{976,1044},{951,979},{926,1089}};
        door=crowd_walk(4,hall,4,&worst);
        assert(KEPT_UP(door));
        door=crowd_walk(2,hall,4,&worst);
        assert(KEPT_UP(door));
        door=crowd_walk(4,walkway,4,&worst);
        assert(KEPT_UP(door));
        door=crowd_walk(2,walkway,4,&worst);
        assert(KEPT_UP(door));
    }

    /* OpenMW's run and walk */
    run_rule();

    /* held for good: a stuck follower says so with its place, again and again (before: once, or never) */
    assert(held_walk()>=3);
    fputs(console,stdout);
    return 0;
}
