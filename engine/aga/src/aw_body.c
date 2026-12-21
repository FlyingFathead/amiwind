/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_body.c: the body's physical state, read off an edict (GOTO-POINT-COUNTED-WHILE-BLOCKED-75): on the ground, on a
 * slope, wading, swimming, held by the water's surface, in the air, levitating, held by a load or an arrival, and the
 * invalid ones apart (aw_pathfind.h aw_body_t, AW_BodyState: the pure rule, tests/aga_pathfind_test.c). Read only, from
 * what the walk and the physics computed this frame (sv_phys.c SV_CheckWater's waterlevel, the ground flag and entity,
 * aw_walk.c water_walk's lift, aw_move.c's flight test): nothing is moved, nothing touched, no movement rule changed.
 * Shared: the walker asks it at a point's credit (aw_interact.c), and any debug diagnostic of a landing may ask it. */
#include "quakedef.h"
#include "aw_pathfind.h"
#include "aw_ambient.h"   /* aw_chim_ground: the collision holds the ground there */
#include "aw_links.h"     /* aw_walk_water_walking: the Water Walking magnitude */
#include "aw_move.h"      /* AW_MoveLevitating: the move's own flight test */

extern int (*aw_chim_floor)(const vec3_t origin,float *lowest,float *surface);   /* aw_walk.c */
static int water_at(const vec3_t at){
    vec3_t q;int c;
    VectorCopy(at,q);c=SV_PointContents(q);
    return c==CONTENTS_WATER || c==CONTENTS_SLIME;
}
/* aw_pathfind.h: the flags and two point lookups every call (cheap enough for every frame); TRACE adds two box traces:
 * the box where it stands (STARTSOLID, ALLSOLID) and the floor under it within a step (its slope and height), and the
 * terrain's lowest height for a box with nothing under it (EMBEDDED: fallen through) */
int AW_BodyStateOf(edict_t *e,aw_body_t *b,int trace){
    vec3_t feet,end;trace_t t;float lowest,surface;
    memset(b,0,sizeof(*b));
    b->loaded=1;b->ground=-1;b->watertype=CONTENTS_EMPTY;
    if(!e || e->free || !sv.active){b->held=1;b->state=AW_BodyState(b);return b->state;}
    VectorCopy(e->v.origin,feet);feet[2]+=e->v.mins[2];
    VectorCopy(feet,b->feet);
    b->walking=(int)e->v.movetype==MOVETYPE_WALK;
    b->held=(int)e->v.movetype==MOVETYPE_NONE;   /* aw_scene.c's arrival hold, a placement */
    if(aw_chim_ground && !aw_chim_ground(e->v.origin))b->loaded=0;
    b->onground=((int)e->v.flags&FL_ONGROUND)!=0;
    if(b->onground)b->ground=e->v.groundentity?NUM_FOR_EDICT(PROG_TO_EDICT(e->v.groundentity)):0;
    b->waterlevel=(int)e->v.waterlevel;b->watertype=(int)e->v.watertype;
    VectorCopy(feet,end);end[2]-=1;b->water_under=water_at(end);   /* the surface under the feet: water walking */
    b->vz=e->v.velocity[2];
    b->water_walk=aw_walk_water_walking?aw_walk_water_walking(e):0;
    b->levitating=svs.clients && e==svs.clients[0].edict && AW_MoveLevitating(NULL,NULL);
    if(trace){
        b->traced=1;
        t=SV_Move(e->v.origin,e->v.mins,e->v.maxs,e->v.origin,MOVE_NOMONSTERS,e);
        b->startsolid=t.startsolid!=0;b->allsolid=t.allsolid!=0;
        /* the floor under the box within a step (the walk's step down) */
        VectorCopy(e->v.origin,end);end[2]-=AW_LR_STEP_HEIGHT;
        t=SV_Move(e->v.origin,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
        if(!t.startsolid && !t.allsolid && t.fraction<1){
            b->support_z=t.plane.normal[2];b->support_height=t.endpos[2]+e->v.mins[2];
        }
        /* fallen through: under the terrain's lowest height with nothing under the box (aw_walk.c's rule) */
        if(!b->support_z && !b->onground && aw_chim_floor && aw_chim_floor(e->v.origin,&lowest,&surface) &&
           feet[2]<lowest)b->embedded=1;
    }
    b->state=AW_BodyState(b);
    return b->state;
}
