/* SPDX-License-Identifier: GPL-2.0-or-later
 * aga_localroute_world.c: the local route search (engine/aga/src/aw_localroute.c) driven over a build's baked standing
 * hull (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): tests/test_local_route_world.py builds this with aw_localroute.c as a shared
 * library and gives it the probes (the box dropped and swept through the CHIM world's frames, as tools/walk_route.py
 * traces them) through two callbacks. One plan runs to its end with the engine's budget a frame, its frames counted.
 * GOTO-NO-DROP-TO-LOWER-FLOOR-76: lrw_drops sets the drops of the plans after it (aw_localroute.h DROPS, as
 * aw_pathfind.c AW_PathfindLocalDrops does), lrw_drop reads the last plan's drop and its counts. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "aw_localroute.h"

typedef int (*lrw_floor_fn)(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker);
typedef int (*lrw_sweep_fn)(void *context,const float a[3],const float b[3],int *blocker);

static aw_lr_io_t io;
static aw_lr_fails_t fails;
static aw_lr_search_t s;
static void *block;
static float drop_most,drop_look,land_lo,land_hi;   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the plans' drops (0 none) */

void lrw_probes(lrw_floor_fn floor_fn,lrw_sweep_fn sweep_fn){io.context=NULL;io.floor=floor_fn;io.sweep=sweep_fn;}
void lrw_fails_clear(void){AW_LocalFailsClear(&fails);}
void lrw_fail_add(const float at[3],const float dir[2],int being,double now){AW_LocalFailAdd(&fails,at,dir,being,now);}

/* one plan on lattice K from START to GOAL within REACH (GOAL_LEVEL: its height counts) at NOW: its state; the route
 * into ROUTE (AW_LR_POINTS x 3), the counts into the rest (CLOSED AW_LR_KINDS longs, BLOCKERS 4 ints) */
int lrw_plan(const float start[3],const float goal[3],int k,float reach,int goal_level,double now,float *route,
             int *points,float *length,float *left,long *traces,long *frames,long *expanded,long *closed,int *blockers,
             int *blocker_n,int *size,float *step){
    int st,i;
    if(!block && !(block=malloc(AW_LocalSearchBytes(AW_LR_SIZE1)>AW_LocalSearchBytes(AW_LR_SIZE2)?
                                AW_LocalSearchBytes(AW_LR_SIZE1):AW_LocalSearchBytes(AW_LR_SIZE2))))return -1;
    AW_LocalSearchBegin(&s,block,AW_LocalSize(k),AW_LocalSpacing(k),start,goal,goal_level,reach,&io,&fails,now);
    if(drop_most>0)AW_LocalSearchDrops(&s,drop_most,drop_look,land_lo,land_hi);
    *frames=0;
    do{st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES);(*frames)++;}while(st==AW_LR_RUNNING);
    memcpy(route,s.route,sizeof(s.route));
    *points=s.points;*length=s.length;*left=s.left;*traces=s.traces;*expanded=s.expanded;
    for(i=0;i<AW_LR_KINDS;i++)closed[i]=s.closed[i];
    for(i=0;i<4;i++)blockers[i]=s.blockers[i];
    *blocker_n=s.blocker_n;*size=s.size;*step=s.step;
    return st;
}
/* the side check (aw_pathfind.c AW_PathfindSideOpen): the box walked from A along DIR for DISTANCE */
int lrw_walk(const float a[3],const float dir[2],float distance,float step,float end[3],int *blocker,long *traces){
    return AW_LocalWalk(&io,a,dir,distance,step,end,blocker,traces);
}
int lrw_prefer_grid(float checked,float left,float grid){return AW_LocalPreferGrid(checked,left,grid);}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76 (aw_localroute.h DROPS): the plans from now take drops of at most MOST units (0
 * none), their floor looked for down to LOOK, the landing's box heights LO to HI; lrw_drop: the last plan's drop (the
 * index of its top in the route, -1 none; its top and its landing), the drop steps it found open and the shallowest
 * landing it refused as too deep (0 none) */
void lrw_drops(float most,float look,float lo,float hi){drop_most=most;drop_look=look;land_lo=lo;land_hi=hi;}
int lrw_drop(float from[3],float to[3],long *steps,float *least){
    memcpy(from,s.drop_from,sizeof(s.drop_from));memcpy(to,s.drop_to,sizeof(s.drop_to));
    *steps=s.drop_steps;*least=s.fall_least;
    return s.drop_at;
}
const char *lrw_kind(int k){return AW_LocalKindName(k);}
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77 (aw_localroute.h THE BUDGET): the last plan's probe limit, whether it was spent (its
 * search cut there), whether it met its lattice's edge and whether its goal lay inside the lattice; and the lattice the
 * engine plans on after lattice K's plan with no way (aw_interact.c lr_planned: AW_LocalNextLattice, -1 none) */
long lrw_last(int *spent,int *edge,int *goal_inside){*spent=s.spent;*edge=s.edge;*goal_inside=s.goal_inside;return s.limit;}
int lrw_next(int k){return AW_LocalNextLattice(k,&s);}
/* WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES): a place judged; the last plan's steps closed for a ledge, kept over
 * one, and the probes its route was looked at with; a route walked a frame's SPEED at a time straight at the steering
 * point (BEND 0: its bends cut as up to v0.0.78), his places into AT (MOST x 3): how many, -1 when it never ended */
int lrw_ledge(float x,float y,float from,float *z){return AW_LocalLedge(&io,x,y,from,z,NULL);}
int lrw_floor(float x,float y,float from,float *z){return AW_LocalFloor(&io,x,y,from,z);}
int lrw_one_way(float from,float to,float run){return AW_LocalOneWay(from,to,run);}
void lrw_ledges(int *again,int *kept,long *traces){*again=s.again;*kept=s.ledge_kept;*traces=s.ck_traces;}
int lrw_walked(const float *route,int points,float speed,int bend,float *places,int most){
    const float (*r)[3]=(const float (*)[3])route;
    float at[3],to[3],along,off,x,y,l,z;int seg=0,n;
    memcpy(at,r[0],sizeof(at));
    for(n=0;n<most;n++){
        if(AW_LocalFollow(r,points,at,&seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off)==AW_LR_FOLLOW_END)return n;
        if(bend)AW_LocalBend(&io,r,points,seg,at,to,NULL);
        x=to[0]-at[0];y=to[1]-at[1];l=x*x+y*y;
        if(l<0.0001f)return -1;
        l=speed/(float)sqrt(l);
        at[0]+=x*l;at[1]+=y*l;
        AW_LocalLedge(&io,at[0],at[1],at[2],&z,NULL);   /* the floor under him, when there is one */
        at[2]=z;
        memcpy(places+n*3,at,sizeof(at));
    }
    return -1;
}
