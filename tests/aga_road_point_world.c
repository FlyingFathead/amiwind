/* SPDX-License-Identifier: GPL-2.0-or-later
 * aga_road_point_world.c: when a road point counts, judged over a build's baked standing hull (GOTO-ROAD-POINT-
 * UNDERFOOT-NOT-REACHED-76): tests/test_road_point_world.py builds this as a shared library with the engine's own rules
 * (aw_pathfind_rules.c: the four checks, the body's state, the point's window and whether a place is in play;
 * aw_interact_rules.c: the far walk's arrival; aw_localroute.c: the walk's step rule) and gives it the probes (the box
 * dropped and swept through the CHIM world's frames, as tools/walk_route.py traces them) through two callbacks, as
 * tests/aga_localroute_world.c does. Its one copy is rpw_surface: the engine's AW_PathfindPointSurface (aw_pathfind.c)
 * over those probes instead of SV_Move, its lines kept the engine's (tests/test_road_point_world.py pins them both
 * ways). Linked with --no-undefined: a tree without a rule this calls does not build. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "aw_localroute.h"
#include "aw_pathfind.h"
#include "aw_interact.h"

typedef int (*rpw_floor_fn)(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker);
typedef int (*rpw_sweep_fn)(void *context,const float a[3],const float b[3],int *blocker);

static aw_lr_io_t io;
static aw_lr_land_t land;

/* mathlib.c's error exit (sys_*.c in the engine): nothing here divides by zero; a call ends the process */
void Sys_Error(char *error,...){(void)error;abort();}

void rpw_probes(rpw_floor_fn floor_fn,rpw_sweep_fn sweep_fn){io.context=NULL;io.floor=floor_fn;io.sweep=sweep_fn;}
/* the box or a point dropped (aw_localroute.h aw_lr_land_t); none given: a call of it ends the process */
static int no_land(void *c,float x,float y,float top,float bottom,int box,float *z,float n[3]){
    (void)c;(void)x;(void)y;(void)top;(void)bottom;(void)box;(void)z;(void)n;
    abort();
}
void rpw_land(aw_lr_land_t land_fn){land=land_fn?land_fn:no_land;}

/* the engine's numbers, by name (never copied into the test) */
float rpw_number(const char *name){
    if(!strcmp(name,"point_floor"))return AW_PF_POINT_FLOOR;
    if(!strcmp(name,"slope_rise"))return AW_PF_SLOPE_RISE;
    if(!strcmp(name,"surf_same_z"))return AW_PF_SURF_SAME_Z;
    if(!strcmp(name,"step_height"))return AW_LR_STEP_HEIGHT;
    if(!strcmp(name,"rise_margin"))return AW_LR_RISE_MARGIN;
    if(!strcmp(name,"walkable_z"))return AW_LR_WALKABLE_Z;
    if(!strcmp(name,"lr_step"))return AW_LR_STEP;
    if(!strcmp(name,"slope_z"))return AW_BODY_SLOPE_Z;
    if(!strcmp(name,"slope_probes"))return AW_LR_SLOPE_PROBES;
    return -1;
}
int rpw_enum(const char *name){
    if(!strcmp(name,"expect_walkable"))return AW_EXPECT_WALKABLE;
    if(!strcmp(name,"expect_any_valid"))return AW_EXPECT_ANY_VALID;
    if(!strcmp(name,"surf_unprobed"))return AW_PF_SURF_UNPROBED;
    if(!strcmp(name,"credit_probe"))return AW_PF_CREDIT_PROBE;
    if(!strcmp(name,"credit_reached"))return AW_PF_CREDIT_REACHED;
    if(!strcmp(name,"lr_open"))return AW_LR_OPEN;
    if(!strcmp(name,"lr_solid"))return AW_LR_SOLID;
    if(!strcmp(name,"lr_drop"))return AW_LR_DROP;
    return -1;
}

/* the player's state standing as the run's stop says (aw_pathfind_rules.c AW_BodyState): walked, the ground loaded,
 * ONGROUND, WATERLEVEL, his floor's upright part SUPPORT_Z */
int rpw_state(int onground,int waterlevel,float support_z){
    aw_body_t b;
    memset(&b,0,sizeof(b));
    b.walking=1;b.loaded=1;b.onground=onground;b.waterlevel=waterlevel;b.support_z=support_z;
    return AW_BodyState(&b);
}
const char *rpw_state_name(int state){return AW_BodyStateName(state);}

/* the four checks (aw_pathfind_rules.c AW_RoutePointCredit) on the evidence aw_interact.c point_credit gathers */
int rpw_credit(float flat,float near,float dz,float reach,float at,int next_clear,int state,int expect,int surface){
    aw_pf_credit_t c;
    memset(&c,0,sizeof(c));
    c.flat=flat;c.near=near;c.dz=dz;c.reach=reach;c.at=at;c.next_clear=next_clear;
    c.state=state;c.expect=expect;c.surface=surface;
    return AW_RoutePointCredit(&c);
}
const char *rpw_credit_name(int verdict){return AW_RouteCreditName(verdict);}
const char *rpw_surface_name(int surface){return AW_RouteSurfaceName(surface);}
int rpw_counts(int verdict){return AW_PF_COUNTS(verdict);}
float rpw_reach(float half,float speed,float frame_seconds){return AW_RoutePointReach(half,speed,frame_seconds);}
float rpw_at(float half){return AW_RoutePointAt(half);}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the place in play (aw_pathfind_rules.c AW_RouteInPlay) and the far walk's arrival
 * (aw_interact_rules.c AW_InteractFarAtPoint); neither exists before f42029e1e */
int rpw_in_play(int in_map,int window,int held){return AW_RouteInPlay(in_map,window,held);}
int rpw_far_at_point(int spot,float flat,float reach,int counts){return AW_InteractFarAtPoint(spot,flat,reach,counts);}

/* aw_pathfind.c AW_PathfindPointSurface over the probes: the player's box (its middle ORIGIN, HALF its half height,
 * MAXS its half widths x and y) and the place POINT (MIDDLE: a box middle's height, as dbg goto point's Z) */
int rpw_surface(const float origin[3],float half,const float maxs[2],const float point[3],int middle,
                float *floor_z,int *kind){
    float o,top,bottom,z=0,nz=0,dir[2],len,walk,end[3],tol;int k,blocker,have;
    if(floor_z)*floor_z=0;
    if(kind)*kind=AW_LR_OPEN;
    o=point[2]+(middle?0:half);
    top=o+AW_LR_STEP_HEIGHT+AW_LR_RISE_MARGIN+(middle?half:0);
    bottom=o-AW_PF_POINT_FLOOR-(middle?half:0);
    k=io.floor(io.context,point[0],point[1],top,bottom,&z,&nz,&blocker);
    if(k==AW_LR_SOLID)k=io.floor(io.context,point[0],point[1],o,bottom,&z,&nz,&blocker);
    if(k==AW_LR_SOLID && AW_LocalSlopeFloor(NULL,land,point,o,half,maxs,&z)){k=AW_LR_OPEN;nz=1;}
    if(k==AW_LR_UNLOADED){if(kind)*kind=k;return AW_PF_SURF_UNLOADED;}
    have=(k==AW_LR_OPEN && nz>=AW_LR_WALKABLE_Z) || k==AW_LR_WATER;   /* a floor (under the water too: a ford) */
    if(k==AW_LR_SOLID){have=1;z=o;}
    if(have && floor_z)*floor_z=z-half;
    dir[0]=point[0]-origin[0];dir[1]=point[1]-origin[1];len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);
    if(len>0.01f){dir[0]/=len;dir[1]/=len;}else{dir[0]=1;dir[1]=0;len=0;}
    walk=len-AW_RoutePointAt(maxs[0]);
    if(walk>0)k=AW_LocalWalk(&io,origin,dir,walk,AW_LR_STEP,end,&blocker,NULL);
    else{walk=0;k=AW_LR_OPEN;memcpy(end,origin,sizeof(end));}
    if(kind)*kind=k;
    if(k==AW_LR_UNLOADED)return AW_PF_SURF_UNLOADED;
    if(k!=AW_LR_OPEN)return AW_PF_SURF_NOWAY;
    if(!have)return AW_PF_SURF_NONE;
    tol=AW_PF_SURF_SAME_Z+(len>walk?(len-walk)*AW_LR_SLOPE_RISE+AW_LR_STEP_HEIGHT:0);
    return fabs(end[2]-z)<=tol?AW_PF_SURF_SAME:AW_PF_SURF_OTHER;
}
