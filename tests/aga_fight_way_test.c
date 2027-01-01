/* SPDX-License-Identifier: GPL-2.0-or-later
 * ARCHER-WAITS-UNDER-PLAYER-79: a walking fighter whose target is on another floor of its room, out of its sight, or that
 * lost the straight way, walks the room's path grid to it (aw_fightway.c, aw_combat.c way_goal).
 *
 * The combat fixture's synthetic server (included below, its main renamed) with its traces and the actor's step replaced
 * by a small room of two floors, the shape of the place in the Andrano Ancestral Tomb where it was seen: the lower floor,
 * a gallery 96 units over it where the player stands, and a flight of stairs at the far side. The real parts: the fight's
 * think, the path finder (aw_npcpath.c), the grid's table, its search (aw_pathfind_rules.c) and the way itself. Seen from
 * above (x to the right, y up):
 *
 *   y 320 +--------------------------------------------+
 *         |  3 - 4 ==stairs up=======> 5 ---- 6  landing |   z 96 at the landing
 *   y 240 |  |   +-------------------------+ | bridge   |
 *         |  2                               7          |   lower floor under it all, z 0
 *   y 120 |  |       +#### parapet ##########+-------- +|
 *         |  0 --- (1)      10 ---- 9 ------ 8 gallery  |   z 96; point 1 lies under it, on the lower floor
 *   y 0   +--------------------------------------------+
 *          x 180     x 300                 x 600
 *
 * (the parapet hides the player from everywhere but the gallery and the bridge), and a second room, one floor cut by a
 * wall with its one gap 260 units from both of them.
 *
 * Only functions the engine had before the change are called, so this file builds against the engine before it
 * (AMIWIND_RUNTIME_SOURCE) and fails there by its checks. */
#include <stdarg.h>
#define main aga_combat_main
#define Con_Printf aga_combat_con_printf
#define SV_Move fixture_sv_move
#define AW_ActorStep fixture_actor_step
#define AW_AmbientFlags fixture_ambient_flags
#include "aga_combat_test.c"
#undef AW_AmbientFlags
#undef AW_ActorStep
#undef SV_Move
#undef Con_Printf
#undef main
#include "aw_actors.h"                        /* AW_CombatTestEngage */
#include "aw_ambient.h"                       /* AW_AMBIENT_FLYER */

static char log_text[65536];static int log_len,flee_lines;
void Con_Printf(char *f,...){
    char line[2048];va_list ap;int n;
    va_start(ap,f);n=vsnprintf(line,sizeof(line),f,ap);va_end(ap);
    printed++;
    if(n<0)return;
    n=(int)strlen(line);
    if(strstr(line,"cannot reach you and flees"))flee_lines++;
    if(log_len+n<(int)sizeof(log_text)){memcpy(log_text+log_len,line,(size_t)n+1);log_len+=n;}
}
static void log_clear(void){log_len=0;log_text[0]=0;flee_lines=0;}
static int failures,passes;
#define CHECK(cond,text) do{int ok_=(cond)!=0;printf("%s  %s\n",ok_?"PASS":"FAIL",text);if(ok_)passes++;else failures++;}while(0)

/* ---- the rooms ---- */
#define UP 96.0f
#define BODY 33.25f
enum {ROOM_STOREYS,ROOM_WALL};
static int room_kind,flyer_edict;
static int gallery(float x,float y){
    return room_kind==ROOM_STOREYS && ((x>=240 && y<=120) || (x>=560 && y>=120 && y<=240));
}
/* the solid flight and landing: the height of its top at X Y, -1 beside it */
static float flight(float x,float y){
    if(room_kind!=ROOM_STOREYS || y<240 || x<240)return -1;
    return x>=480?UP:(x-240)*UP/240;
}
static int solid(float x,float y,float lo,float hi){
    if(x<0 || x>640 || y<0 || y>320 || lo<-.01f)return 1;
    if(lo<flight(x,y)-.01f)return 1;
    if(gallery(x,y) && hi>UP-4+.01f && lo<UP-.01f)return 1;
    if(room_kind==ROOM_STOREYS && x>=240 && x<560 && y>=116 && y<=120 && hi>UP && lo<UP+60)return 1;
    if(room_kind==ROOM_WALL && x>=312 && x<=328 && y<280)return 1;
    return 0;
}
static unsigned long traces;
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;edict_t *p=&edicts[1];float dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2];
    float len=(float)sqrt(dx*dx+dy*dy+dz*dz);int k,n=(int)len+1;
    traces++;aw_sv_move_calls++;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    for(k=0;k<=n;k++){
        float f=(float)k/n,x=a[0]+dx*f,y=a[1]+dy*f,z=a[2]+dz*f;
        /* a shot meets the player's body */
        if(type==MOVE_NORMAL && mi==vec3_origin && e!=p && fabs(x-p->v.origin[0])<8 && fabs(y-p->v.origin[1])<8 &&
           fabs(z-p->v.origin[2])<16.625f){t.fraction=f;t.ent=p;t.endpos[0]=x;t.endpos[1]=y;t.endpos[2]=z;return t;}
        if(solid(x,y,z+mi[2],z+ma[2])){
            float lo,hi;int i;
            if(k==0){t.startsolid=1;t.fraction=0;VectorCopy(a,t.endpos);return t;}
            lo=(float)(k-1)/n;hi=f;
            for(i=0;i<12;i++){
                float m=(lo+hi)*.5f;
                if(solid(a[0]+dx*m,a[1]+dy*m,a[2]+dz*m+mi[2],a[2]+dz*m+ma[2]))hi=m;else lo=m;
            }
            t.fraction=lo;t.endpos[0]=a[0]+dx*lo;t.endpos[1]=a[1]+dy*lo;t.endpos[2]=a[2]+dz*lo;
            if(dz<0 && !dx && !dy)t.plane.normal[2]=1;else t.plane.normal[0]=dx>0?-1:1;
            t.ent=&edicts[0];return t;
        }
    }
    return t;
}
/* the actor's step (aw_walk.c AW_ActorStep): a floor within a stair of its feet where it steps, room for its body */
qboolean AW_ActorStep(edict_t *e,vec3_t move,double dt){
    float x=e->v.origin[0]+move[0],y=e->v.origin[1]+move[1],feet=e->v.origin[2]+e->v.mins[2],best=-1e9f,f=flight(x,y);
    (void)dt;aw_sv_move_calls+=3;steps++;
    if(x<0 || x>640 || y<0 || y>320)return false;
    if(fabs(feet)<=8.75f)best=0;
    if(f>=0 && fabs(f-feet)<=8.75f && f>best)best=f;
    if(gallery(x,y) && fabs(UP-feet)<=8.75f)best=UP;
    if(best<-1 || solid(x,y,best,best+BODY))return false;
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=best-e->v.mins[2];
    return true;
}
int AW_AmbientFlags(struct edict_s *e){return (int)(e-edicts)==flyer_edict?AW_AMBIENT_FLYER:0;}

/* ---- the path grid's table (aw_pathfind.h: big-endian), one room's grid ---- */
#define POINTS 400
static short point[POINTS][3];static int npoints,link_of[POINTS][4],nlinks[POINTS];
static void points_clear(void){npoints=0;memset(nlinks,0,sizeof(nlinks));}
static int add_point(float x,float y,float z){
    assert(npoints<POINTS);
    point[npoints][0]=(short)x;point[npoints][1]=(short)y;point[npoints][2]=(short)z;return npoints++;
}
static void join(int a,int b){assert(nlinks[a]<4 && nlinks[b]<4);link_of[a][nlinks[a]++]=b;link_of[b][nlinks[b]++]=a;}
static void put(FILE *f,unsigned long v,int bytes){while(bytes-->0)fputc((int)(v>>(8*bytes))&255,f);}
static void grid_write(const char *map){
    FILE *f;char path[160],name[16];int i,j,links=0;
    for(i=0;i<npoints;i++)links+=nlinks[i];
    sprintf(path,"%s/path-grids.lut",dir);f=fopen(path,"wb");assert(f);
    fwrite("AWPG",1,4,f);put(f,1,2);put(f,0,2);put(f,1,4);put(f,npoints,4);put(f,links,4);put(f,0,4);
    memset(name,0,sizeof(name));strcpy(name,map);fwrite(name,1,16,f);
    put(f,0,2);put(f,0,2);put(f,0,4);put(f,0,4);put(f,npoints,2);put(f,links,2);
    for(i=0;i<npoints;i++){for(j=0;j<3;j++)put(f,(unsigned short)point[i][j],2);put(f,nlinks[i],1);put(f,0,1);}
    for(i=0;i<npoints;i++)for(j=0;j<nlinks[i];j++)put(f,link_of[i][j],2);
    fclose(f);
}
/* the two storeys' grid: STAIRS 0 leaves the flight's link out; every link cut into pieces of at most PIECE units */
static void storeys_grid(int stairs,float piece){
    static const float at[11][3]={{180,60,0},{300,60,0},{180,180,0},{180,280,0},{232,280,0},{490,280,UP},{600,280,UP},
                                  {600,180,UP},{600,60,UP},{420,60,UP},{310,60,UP}};
    static const int link[10][2]={{0,1},{0,2},{2,3},{3,4},{4,5},{5,6},{6,7},{7,8},{8,9},{9,10}};
    int i,k;
    points_clear();
    for(i=0;i<11;i++)add_point(at[i][0],at[i][1],at[i][2]);
    for(i=0;i<10;i++){
        const float *a=at[link[i][0]],*b=at[link[i][1]];int n,last=link[i][0];
        if(i==4 && !stairs)continue;
        n=(int)(sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1]))/piece)+1;
        for(k=1;k<n;k++){
            float x=a[0]+(b[0]-a[0])*k/n,y=a[1]+(b[1]-a[1])*k/n,z=flight(x,y);int m;
            if(z<0)z=a[2];
            m=add_point(x,y,z);join(last,m);last=m;
        }
        join(last,link[i][1]);
    }
}

/* ---- the cases ---- */
static void stand(edict_t *e,float x,float y,float feet){
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=feet-e->v.mins[2];e->v.flags=(float)FL_ONGROUND;
}
static float feet_of_edict(const edict_t *e){return e->v.origin[2]+e->v.mins[2];}
/* a new server on map NAME: its grid is read anew */
static void scene(const char *name,int kind){
    AW_CombatClear();AW_CombatSceneSpawn();room_kind=kind;strcpy(sv.name,name);interior_map=1;flyer_edict=0;
    edicts[1].v.health=5000;edicts[1].v.flags=(float)FL_ONGROUND;edicts[2].v.solid=SOLID_BBOX;edicts[2].v.health=0;
    log_clear();
}
static void archer(edict_t *e){
    aw_fighter_t a;
    assert(AW_CombatActorLoad("mevil molor",&a));
    a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;a.flee=0;
    a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
    ranged_actor=1;arrows=20;removed=0;
    assert(AW_CombatEngage(e,&a,NULL));
}
/* the counts of the engine's own line (dbg combat): plans, taken, points, ended, given up, none found, the grid's
 * points and bytes; -1 in an engine without it */
static void ways(long c[8]){
    char *keep=(char *)malloc(sizeof(log_text));int len=log_len,flees=flee_lines;const char *l;int i;
    memcpy(keep,log_text,sizeof(log_text));log_clear();run("aw_combat_cmd");
    for(i=0;i<8;i++)c[i]=-1;
    if((l=strstr(log_text,"Ways over the room's path grid: "))!=NULL && (l=strstr(l,"; plans "))!=NULL)
        assert(sscanf(l,"; plans %ld, taken %ld, points walked to %ld, ended %ld, given up %ld, none found %ld; the grid "
                      "held: %ld points, %ld bytes",&c[0],&c[1],&c[2],&c[3],&c[4],&c[5],&c[6],&c[7])==8);
    memcpy(log_text,keep,sizeof(log_text));log_len=len;flee_lines=flees;free(keep);
}
typedef struct {double up_at,shot_at,struck_at;float off_course;int wrong_way,fled;} watch_t;
/* N frames of the fight of E, the player still: when it came up to the player's floor, shot and struck; how far its
 * facing was off the stairs' way while it climbed them (degrees, at most, once it had turned) */
static watch_t watch(edict_t *e,int n){
    watch_t w;int i;double t0=sv.time;unsigned long swings=AW_CombatStats()->npc_swings;int shots=removed;
    memset(&w,0,sizeof(w));w.up_at=w.shot_at=w.struck_at=-1;
    for(i=0;i<n;i++){
        float x=e->v.origin[0];
        tick(1);
        if(w.up_at<0 && feet_of_edict(e)>UP-1)w.up_at=sv.time-t0;
        if(w.shot_at<0 && removed>shots)w.shot_at=sv.time-t0;
        if(w.struck_at<0 && AW_CombatStats()->npc_swings>swings && removed==shots)w.struck_at=sv.time-t0;
        if(x>260 && x<400 && e->v.origin[0]>x && feet_of_edict(e)>4 && feet_of_edict(e)<UP-1){
            float d=e->v.angles[1]+90;d-=360*(float)floor((d+180)/360);if(d<0)d=-d;
            if(d>w.off_course)w.off_course=d;
        }
        if(AW_CombatActorFleeing(e))w.fled=1;
    }
    printf("    at the end at %.0f %.0f, feet %.0f; up %.1f s, first shot %.1f s, first blow %.1f s in (-1 never); "
           "\"cannot reach you and flees\" %d times\n",e->v.origin[0],e->v.origin[1],feet_of_edict(e),w.up_at,w.shot_at,
           w.struck_at,flee_lines);
    return w;
}

/* the most the fighters' searches were charged in one frame, as dbg combat says it; -1 in an engine without the count */
static long peak(void){
    char *keep=(char *)malloc(sizeof(log_text));int len=log_len,flees=flee_lines;const char *l;long n=-1;
    memcpy(keep,log_text,sizeof(log_text));log_clear();run("aw_combat_cmd");
    if((l=strstr(log_text,"search weight in a frame: "))!=NULL)n=atol(l+26);
    memcpy(log_text,keep,sizeof(log_text));log_len=len;flee_lines=flees;free(keep);return n;
}
/* the way itself, asked as the chase asks it (aw_fightway.h; absent before the change) */
extern int AW_FightWay(int slot,struct edict_s *e,struct edict_s *t,int ask,int sight,int goal[3]) __attribute__((weak));
extern void AW_FightWayForget(int slot) __attribute__((weak));
enum {ASK_HIGH=1,ASK_LOST=2,IS_NONE=0,IS_TAKEN=2,IS_WAIT=4};

int main(void){
    edict_t *p=&edicts[1],*a=&edicts[2];int i;watch_t w;long c0[8],c[8];float x0,y0;double t0;unsigned long tr0,tr1;
    setvbuf(stdout,NULL,_IONBF,0);
    strcpy(dir,"data");mkdir(dir,0700);
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);}
    write_file("combat/settings.txt","AWCS1\nfFatigueBase 1.25\nfFatigueMult 0.5\nfCombatDistance 128\nfHandToHandReach 1\n"
        "fMinHandToHandMult 0.1\nfMaxHandToHandMult 0.5\nfHandtoHandHealthPer 0.1\nfDamageStrengthBase 0.5\n"
        "fDamageStrengthMult 0.1\nfCombatArmorMinMult 0.25\nfCombatKODamageMult 1.5\nfCombatCriticalStrikeMult 4\n"
        "fKnockDownMult 0.5\niKnockDownOddsBase 50\niKnockDownOddsMult 50\nfFatigueAttackBase 2\nfFatigueAttackMult 0\n"
        "fWeaponFatigueMult 0.25\nfFatigueReturnBase 2.5\nfFatigueReturnMult 0.02\nfUnarmoredBase1 0.1\nfUnarmoredBase2 0.065\n"
        "iBlockMinChance 10\niBlockMaxChance 50\nfSwingBlockBase 1\nfSwingBlockMult 1\nfBlockStillBonus 1.25\n"
        "fFatigueBlockBase 4\nfFatigueBlockMult 0\nfWeaponFatigueBlockMult 1\nfCombatBlockLeftAngle -90\n"
        "fCombatBlockRightAngle 30\nfCombatDelayNPC 0.1\nfNPCHealthBarTime 3\nfNPCHealthBarFade 0.5\nfWeaponDamageMult 0.1\n"
        "fCombatAngleXY 60\nfCombatAngleZ 60\nfCombatInvisoMult 0.2\n"
        "anim knockdown 2.667\nanim block 1.333 0.25\n"
        "sound health combat/health.wav\nsound miss combat/miss.wav\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=8;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;
    p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.maxs[2]=16.625f;p->v.health=5000;p->v.flags=(float)FL_ONGROUND;
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    a->v.classname=add_string("aw_npc");a->v.netname=add_string("Mevil Molor");a->v.modelindex=1;
    a->v.solid=SOLID_BBOX;a->v.nextthink=2;a->v.think=7;
    a->v.mins[0]=-7.32f;a->v.mins[1]=-7.12f;a->v.maxs[0]=7.32f;a->v.maxs[1]=7.12f;a->v.maxs[2]=BODY;
    fields[2][3].string=add_string("mevil molor");fields[2][4]._float=1002;
    for(i=3;i<8;i++)edicts[i].free=1;
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    run("aw_combat_cmd seed 777");run("aw_combat_cmd flee off");

    log_clear();run("aw_combat_cmd");
    CHECK(strstr(log_text,"Ways over the room's path grid: on;")!=NULL,"A0 a game starts with the ways on");
    printf("=== A: an archer under the gallery the player stands on, the ways off ===\n");
    run("aw_combat_cmd ways off");
    storeys_grid(1,1000);grid_write("storeys");
    scene("storeys",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);archer(a);
    w=watch(a,1500);
    CHECK(w.up_at<0 && w.shot_at<0 && a->v.origin[0]>240,"A1 control, the straight walk alone: it goes under him, stays below and never shoots");
    ways(c);
    CHECK(c[0]<=0,"A2 and nothing is planned while the switch is off");

    printf("=== B: the same with the ways on, as a game starts ===\n");
    run("aw_combat_cmd ways on");
    scene("storeys",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);archer(a);ways(c0);
    w=watch(a,1500);ways(c);
    CHECK(w.up_at>0,"B1 it comes up the stairs");
    CHECK(feet_of_edict(a)>UP-1 && w.shot_at>w.up_at,"B2 and shoots at the player from his own floor");
    CHECK(w.shot_at>0 && w.shot_at<25,"B3 within 25 s");
    CHECK(flee_lines==0 && !w.fled,"B4 and never says it cannot reach him");
    CHECK(c[1]-c0[1]==1 && c[4]==c0[4] && c[6]==11,"B5 one way taken, none given up; the room's 11 points held");
    CHECK(w.off_course<12,"B6 on the stairs it faces the way it walks");
    x0=a->v.origin[0];y0=a->v.origin[1];ways(c0);
    w=watch(a,250);ways(c);
    CHECK(a->v.origin[0]==x0 && a->v.origin[1]==y0 && c[0]==c0[0],"B7 in range and in sight it stands, and nothing is planned");

    printf("=== C: one with a mace: the whole way, to the player himself ===\n");
    ranged_actor=0;
    scene("storeys",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));
    w=watch(a,1500);
    CHECK(w.struck_at>0 && feet_of_edict(a)>UP-1,"C1 it comes up to the player and strikes at him");
    CHECK(flee_lines==0,"C2 and never says it cannot reach him");

    printf("=== D: points 16 units apart, the player walking to and fro: how often it plans ===\n");
    storeys_grid(1,16);grid_write("dense");
    scene("dense",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));ways(c0);t0=sv.time;
    for(i=0;i<16;i++){stand(p,i&1?300:400,60,UP);tick(30);}
    ways(c);
    printf("    %ld plans in %.1f s, %ld points walked to of a grid of %ld (%ld bytes)\n",c[0]-c0[0],sv.time-t0,c[2]-c0[2],c[6],c[7]);
    CHECK(c[0]-c0[0]>=3 && c[0]-c0[0]<=(long)(sv.time-t0)+1,"D1 a plan a second at most, however near the points are");
    CHECK(c[2]-c0[2]>2*(c[0]-c0[0]),"D2 the points between are walked from the plan before");
    stand(p,300,60,UP);w=watch(a,1200);
    CHECK(w.struck_at>0 && feet_of_edict(a)>UP-1 && flee_lines==0,"D3 a way longer than the points kept is walked to its end");

    printf("=== E: one floor, a long wall between them, no way round it in the grid: as before ===\n");
    points_clear();
    add_point(260,20,0);add_point(260,300,0);add_point(380,300,0);add_point(380,20,0);join(0,1);join(2,3);
    grid_write("noway");
    scene("noway",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));ways(c0);t0=sv.time;
    w=watch(a,1500);ways(c);
    CHECK(flee_lines>1 && w.struck_at<0 && c[1]==c0[1] && c[5]>c0[5],"E1 it cannot reach the player and flees; no way is taken");
    CHECK(c[0]-c0[0]<=(long)(sv.time-t0)+1,"E2 and it asks once a second at most");
    i=flee_lines;
    run("aw_combat_cmd ways off");
    scene("noway",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));
    w=watch(a,1500);
    CHECK(i>=flee_lines-1 && i<=flee_lines+1,"E3 as often as with the ways off");

    printf("=== F: one floor, a long wall between them, its gap 260 units off ===\n");
    points_clear();
    add_point(260,20,0);add_point(260,300,0);add_point(380,300,0);add_point(380,20,0);join(0,1);join(1,2);join(2,3);
    grid_write("wall");
    scene("wall",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));
    w=watch(a,1500);
    CHECK(w.struck_at<0 && flee_lines>1,"F1 control, the ways off: it never comes round the wall");
    run("aw_combat_cmd ways on");
    scene("wall",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));ways(c0);
    w=watch(a,1500);ways(c);
    CHECK(w.struck_at>0 && flee_lines==0,"F2 once the straight way is lost it walks the grid round the wall and strikes");

    printf("=== G: the target on its floor and in sight, the ways off and on ===\n");
    storeys_grid(1,1000);grid_write("storeys");
    run("aw_combat_cmd ways off");run("aw_combat_cmd seed 5");
    scene("storeys",ROOM_STOREYS);stand(p,60,300,0);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));tr0=traces;
    tick(100);x0=a->v.origin[0];y0=a->v.origin[1];tr0=traces-tr0;
    run("aw_combat_cmd ways on");run("aw_combat_cmd seed 5");
    scene("storeys",ROOM_STOREYS);stand(p,60,300,0);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));ways(c0);tr1=traces;
    tick(100);tr1=traces-tr1;ways(c);
    CHECK(a->v.origin[0]==x0 && a->v.origin[1]==y0 && tr0==tr1 && c[0]==c0[0] && c[6]==0,
          "G1 the same steps and traces; nothing planned, the grid not even read");

    printf("=== H: a flyer ===\n");
    scene("storeys",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));flyer_edict=2;ways(c0);
    tick(500);ways(c);
    CHECK(c[0]==c0[0],"H1 it keeps its own way: nothing is planned for it");
    flyer_edict=0;

    printf("=== I: outdoors, and a room without a grid ===\n");
    scene("wall",ROOM_WALL);interior_map=0;stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));ways(c0);
    tick(1000);ways(c);
    CHECK(c[0]==c0[0] && c[6]==0 && flee_lines>0,"I1 outdoors nothing is read or planned, and it flees as before");
    scene("nogrid",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));ways(c0);
    tick(1000);ways(c);
    CHECK(c[0]==c0[0] && c[6]==0 && flee_lines>0,"I2 nor in a room the table has no grid of");

    printf("=== J: a new map while it walks its way ===\n");
    scene("storeys",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);assert(AW_CombatTestEngage(a,0));ways(c0);
    tick(150);ways(c);
    CHECK(c[1]-c0[1]==1 && c[6]==11,"J1 it is on its way");
    strcpy(sv.name,"elsewhere");tick(100);ways(c);
    CHECK(c[6]==0 && c[7]==0,"J2 another map's name alone: the old grid and the way over it are gone");
    scene("storeys",ROOM_STOREYS);ways(c);
    CHECK(c[6]==0 && c[7]==0,"J3 and a new server holds none");

    printf("=== K: a grid of the largest room's size: its search spread over frames ===\n");
    storeys_grid(1,6);grid_write("large");i=npoints;
    scene("large",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);archer(a);ways(c0);
    w=watch(a,1500);ways(c);
    printf("    %ld plans, %ld ways taken, %ld points walked to of a grid of %ld (%ld bytes); a search weight of %ld in a frame "
           "at most\n",c[0]-c0[0],c[1]-c0[1],c[2]-c0[2],c[6],c[7],peak());
    CHECK(i>200 && i<230 && c[6]==i && w.shot_at>w.up_at && w.up_at>0 && w.shot_at<25,
          "K1 the archer comes up the stairs and shoots from his floor, as in the small grid");
    CHECK(flee_lines==0 && !w.fled && c[1]-c0[1]==1 && c[4]==c0[4],"K2 one way taken, none given up, no flight");
    CHECK(c[0]-c0[0]>=3,"K3 planned anew on the way");
    CHECK(peak()>0 && peak()<=64,"K4 no frame was charged more than 64 points' weight of searching");
    {   /* a slow machine: the clock goes on by a tenth of a second a frame at most (host.c), one turn a frame */
        double keep=host_frametime;int f,from=-1,to=-1;
        host_frametime=.1;
        scene("large",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);archer(a);ways(c0);
        for(f=0;f<100 && to<0;f++){tick(1);ways(c);if(from<0 && c[0]>c0[0])from=f;if(c[1]>c0[1])to=f;}
        host_frametime=keep;
        printf("    at a tenth of a second a frame: %d frames from the search's start to the way\n",to-from+1);
        CHECK(from>=0 && to>from && to-from<10,"K10 and on a slow machine the way is there within ten frames");
    }
    points_clear();
    for(i=0;i<=46;i++){add_point(260,(float)(20+6*i),0);if(i)join(i-1,i);}
    for(i=0;i<=46;i++){add_point(380,(float)(296-6*i),0);join(46+i,47+i);}
    grid_write("longwall");ranged_actor=0;
    scene("longwall",ROOM_WALL);stand(p,380,30,0);stand(a,260,30,0);assert(AW_CombatTestEngage(a,0));ways(c0);
    w=watch(a,1500);ways(c);
    CHECK(c[6]==94 && w.struck_at>0 && flee_lines==0,"K5 one whose walk is lost stands while it is searched for, and never flees");
    storeys_grid(1,6);grid_write("crowd");
    scene("crowd",ROOM_STOREYS);stand(p,300,60,UP);stand(a,180,60,0);
    if(AW_FightWay){
        int goal[3],s,f,taken=0,done[16],waits=0,frames=0;float mid[3];
        memset(done,0,sizeof(done));
        for(f=0;f<400 && taken<16;f++,frames++)for(s=0,sv.time+=.05;s<16;s++)if(!done[s]){
            int way=AW_FightWay(s,a,p,s&1?ASK_LOST:ASK_HIGH,0,goal);
            if(way==IS_TAKEN){done[s]=1;taken++;}else if(way==IS_WAIT)waits++;
            else if(s&1)taken=-99;              /* none for a lost one: it would flee */
        }
        printf("    16 fighters at once: every way found after %d frames, a search weight of %ld in a frame at most\n",frames,peak());
        CHECK(taken==16 && waits>0 && peak()<=64,"K6 sixteen at once: one after the other, the same limit, and none who is lost is refused");
        AW_FightWayForget(-1);sv.time+=.05;
        AW_FightWay(0,a,p,ASK_HIGH,0,goal);AW_FightWay(1,a,p,ASK_HIGH,0,goal);AW_FightWayForget(0);
        for(f=1;f<20;f++){sv.time+=.05;if(AW_FightWay(1,a,p,ASK_HIGH,0,goal)==IS_TAKEN)break;}
        CHECK(f<=5,"K7 a fighter that falls leaves its search to the next at once");
        AW_FightWayForget(-1);sv.time+=.05;
        AW_FightWay(0,a,p,ASK_HIGH,0,goal);
        for(f=1;f<40;f++){sv.time+=.05;if(AW_FightWay(1,a,p,ASK_HIGH,0,goal)==IS_TAKEN)break;}
        CHECK(f>=10 && f<=17,"K8 and one that asks no more loses it after half a second");
        /* the same way as the whole search in one frame gives: point by point to the gallery's end under the player */
        AW_FightWayForget(-1);
        for(f=0;f<20;f++){sv.time+=.05;if(AW_FightWay(0,a,p,ASK_HIGH,0,goal)==IS_TAKEN)break;}
        for(f=0;f<400;f++){
            float x=a->v.origin[0],y=a->v.origin[1];
            stand(a,(float)goal[0]+.5f,(float)goal[1]+.5f,(float)goal[2]);
            if(f==60){mid[0]=a->v.origin[0];mid[1]=a->v.origin[1];mid[2]=(float)goal[2];}
            if(fabs(a->v.origin[0]-x)+fabs(a->v.origin[1]-y)>16)break;
            sv.time+=.05;if(AW_FightWay(0,a,p,ASK_HIGH,0,goal)==3)break;      /* the way is over */
        }
        CHECK(f>150 && f<400 && fabs(a->v.origin[0]-310)<2 && fabs(a->v.origin[1]-60)<2 && feet_of_edict(a)>UP-1,
              "K9 followed point by point, no step back and none left out, to its end by the player");
        /* it asks once at the foot, then no more for five seconds, and again from up the stairs */
        AW_FightWayForget(-1);sv.time+=.05;stand(a,180,60,0);AW_FightWay(0,a,p,ASK_HIGH,0,goal);
        sv.time+=5;stand(a,mid[0],mid[1],mid[2]);
        for(f=0;f<20;f++){if(AW_FightWay(0,a,p,ASK_HIGH,0,goal)==IS_TAKEN)break;sv.time+=.05;}
        CHECK(f<20 && fabs(goal[0]-mid[0])+fabs(goal[1]-mid[1])<20,
              "K11 a search left long ago is not taken up again: the way starts where it stands now");
        AW_FightWayForget(-1);
    }

    printf("VERDICT: %d passed, %d failed\n",passes,failures);
    return failures!=0;
}
