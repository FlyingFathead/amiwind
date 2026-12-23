/* SPDX-License-Identifier: GPL-2.0-or-later
 * Supported walking for the scaled town. Camera bob remains in view.c.
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_ambient.h"	/* AW_ActorStep's failure diagnostics */
#include "aw_drown.h"	/* fSwimHeightScale for the Water Walking cast check */
#include "chim/chim.h"
/* CHIM ring loading and actor freezing (chim/chim_world.c sets them only
 * when its data exists). */
void (*aw_chim_player)(vec3_t);
int (*aw_chim_frozen)(edict_t *);
/* CHIM terrain floor (chim/chim_far.c; CHIM-GRAFT-REPACK-EMPTY-33): where the
 * frame's resident far terrain covers a point, the lowest height a body may
 * reach there and the ground to lift it onto. NULL or 0: no floor (legacy maps,
 * outside the layer, chim_terrain_floor 0). */
int (*aw_chim_floor)(const vec3_t origin, float *lowest, float *surface);
/* CHIM-COLLISION-WALKS-67: 1 when the collision holds the ground at a point (chim_world.c Ground: the chunk under it
 * is grafted into the frame world, which CHIM keeps only around the player), 0 when it does not. NULL or a map that
 * is no CHIM frame (rooms, legacy maps): the ground is always there. aw_ambient.c asks it before a walker's step. */
int (*aw_chim_ground)(const float *origin);
/* CREATURE-HOSTILE-FLEES-67: the lowest and highest ground of the CHIM chunk under a point (chim_world.c GroundSpan: the
 * frame's chunk directory, its terrain's corners and the water level where water lies in it); 0 where the frame has no
 * chunk there. NULL on a map that is no CHIM frame. aw_combat.c asks it for a fighter beyond the collision. */
int (*aw_chim_ground_span)(const float *origin, float *zmin, float *zmax);
/* Step rules (docs/STEP_MOVEMENT.md, STEP-MOVEMENT-OPENMW-RULES-48): 1 = Morrowind's step and slope rules as
 * OpenMW states them (sv_phys.c SV_StepRulesStep, quakedef.h AW_WALKABLE); 0 (default) = the Quake rules. Not saved:
 * the default stays until the maintainer decides. */
cvar_t aw_step_rules={"aw_step_rules","0"};
static int floor_held;  /* the player stands on the terrain floor: the world has no ground under it */
static int actor_step;  /* AW_ActorStep is walking an actor through AW_WalkPlayer */
static int actor_water; /* and that step starts on the water's surface (ACTOR-WATER-WALKING-NOT-APPLIED-75) */
extern qboolean SV_CheckWater(edict_t *ent);
extern void SV_CheckStuck(edict_t *ent);
extern void SV_AddGravity(edict_t *ent);
extern void SV_WalkMove(edict_t *ent);

/* Debug flight follows full camera pitch, not the model's reduced pitch.
 * E/Q remains world-vertical. No inertia: released input produces zero speed. */
void AW_NoclipVelocity(vec3_t view, usercmd_t *cmd, float maximum, vec3_t out)
{
    vec3_t forward,right,up;float speed,limit;int i;
    AngleVectors(view,forward,right,up);
    limit=fabs(cmd->forwardmove);
    if(fabs(cmd->sidemove)>limit)limit=fabs(cmd->sidemove);
    if(fabs(cmd->upmove)>limit)limit=fabs(cmd->upmove);
    if(limit>maximum)limit=maximum;
    if(limit<0)limit=0;
    for(i=0;i<3;i++)out[i]=forward[i]*cmd->forwardmove+right[i]*cmd->sidemove;
    out[2]+=cmd->upmove;
    speed=VectorNormalize(out);if(speed>limit)speed=limit;
    VectorScale(out,speed,out);
}

void AW_NoclipDebugVelocity(vec3_t view,usercmd_t *cmd,float maximum,
                           int fast,int shifted,float shift_scale,vec3_t out)
{
    usercmd_t flight=*cmd;
    if(fast){
        float factor=shifted?1:shift_scale;
        flight.forwardmove*=factor;flight.sidemove*=factor;flight.upmove*=factor;
    }
    AW_NoclipVelocity(view,&flight,maximum,out);
    if(fast){VectorScale(out,2,out);}
}

static qboolean support(edict_t *p, float depth, trace_t *t)
{
    vec3_t end;
    VectorCopy(p->v.origin,end);end[2]-=depth;
    *t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    return !t->startsolid && !t->allsolid && t->fraction<1 &&
           AW_WALKABLE(t->plane.normal[2]) && t->ent && t->ent->v.solid==SOLID_BSP;
}

/* Anything of the world (not bodies) within depth below the box. */
static qboolean world_below(edict_t *p, float depth)
{
    vec3_t end;trace_t t;
    VectorCopy(p->v.origin,end);end[2]-=depth;
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
    return t.startsolid || t.allsolid || t.fraction<1;
}

static qboolean box_clear(edict_t *p)
{
    trace_t t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,p->v.origin,MOVE_NOMONSTERS,p);
    return !t.startsolid && !t.allsolid;
}

/* The terrain floor (owner rule: with noclip off the terrain is the lowest
 * height). A body whose feet are below the lowest height at its X/Y (the world
 * under it is missing: the streamer emptied its frame world, or it fell through
 * a seam) is lifted onto the terrain surface with one console line; never while
 * anything of the world lies below it (its own ground, however low, wins). The player
 * is then held on that surface while the world has no ground under it, so it
 * walks on the terrain instead of falling and being lifted again; the world's
 * own ground or water ends the hold. Noclip and flight never come here
 * (SV_Physics_Client calls AW_WalkPlayer only for MOVETYPE_WALK, SV_Physics_Step
 * only in free fall); the movetype test keeps it so. Returns 1 when it moved e. */
int AW_TerrainFloor(edict_t *e, int player)
{
    float lowest,surface,feet;int k;
    if(!aw_chim_floor || e->v.movetype==MOVETYPE_NOCLIP || e->v.movetype==MOVETYPE_FLY ||
       !aw_chim_floor(e->v.origin,&lowest,&surface)) {
        if(player)floor_held=0;
        return 0;
    }
    feet=e->v.origin[2]+e->v.mins[2];
    if(player && floor_held) {
        if(feet>surface)return 0;                       /* above it: a jump, a step down */
        if(world_below(e,64)){floor_held=0;return 0;}   /* the world's ground is back */
        e->v.origin[2]=surface-e->v.mins[2];
    } else {
        if(feet>=lowest || world_below(e,4096))return 0; /* the world has ground below */
        Con_Printf("Terrain floor: %s %ld units below the ground at %ld %ld, lifted onto it\n",
                   player?"the player":"a body",(long)(surface-feet),(long)e->v.origin[0],(long)e->v.origin[1]);
        e->v.origin[2]=surface-e->v.mins[2]+1;
        for(k=0;k<8 && !box_clear(e);k++)e->v.origin[2]+=8;
        if(player)floor_held=1;
    }
    if(e->v.velocity[2]<0)e->v.velocity[2]=0;
    e->v.flags=(int)e->v.flags | FL_ONGROUND;
    e->v.groundentity=EDICT_TO_PROG(sv.edicts);
    return 1;
}

static void ground(edict_t *p, trace_t *t)
{
    VectorCopy(t->endpos,p->v.origin);
    p->v.flags=(int)p->v.flags | FL_ONGROUND;
    p->v.groundentity=EDICT_TO_PROG(t->ent);
}

/* WATER-WALKING-NOT-ON-SURFACE-68 (v0.0.68): Water Walking. The rule is the original's as OpenMW 0.51 states it,
 * written independently: with a Water Walking magnitude over 0 in a cell with water the actor collides with the water
 * surface, a level plane (apps/openmw/mwphysics/physicssystem.cpp 656-665 setCanWaterWalk, 836-841 the plane;
 * mwphysics/actor.cpp 147-155: the collision mask takes CollisionType_Water), so it stands, walks, runs and jumps on it
 * as on ground and lands on it from a fall; an actor whose feet are under the surface when the effect holds is lifted
 * onto it at the start of the physics step when the way up is clear (mwphysics/mtphysics.cpp 177-182; actor.cpp
 * 325-335 canMoveToWaterSurface: one sweep of its box from where it is to the surface), else it stays and swims. When
 * the magnitude is gone nothing holds the player: he drops into the water and swims as before. Swimming itself is not
 * changed. The surface is the contents boundary over the feet (hull 0, as SV_CheckWater reads the water), never an
 * assumed height. The hook gives the player's magnitude (aw_move.c: the active effects and the always-active spells,
 * as the breath asks Water Breathing); NULL (the fixtures, a build without it): none. Asked only while the feet are in
 * the water. Lava is walked on already (docs/LAVA.md) and never counts here. */
float (*aw_walk_water_walking)(edict_t *p);
static unsigned long water_walk_lifts,water_walk_refused;
#define WATER_WALK_REACH 8192.0f    /* how far over the feet the surface is looked for (map units) */
static int walk_water(const vec3_t at)
{
    vec3_t q;int c;
    VectorCopy(at,q);c=SV_PointContents(q);
    return c==CONTENTS_WATER || c==CONTENTS_SLIME;   /* what SV_CheckWater swims in, lava aside */
}
/* The height where the water over FEET (a point in it) ends: up in doubling steps to a point out of it, then halved
 * down to 1/32 unit (the side out of the water kept). 0 when it ends in anything but open air (a solid, the sky) or
 * not within reach: no surface to stand on. */
static int water_surface(const vec3_t feet,float *surface)
{
    vec3_t q;float low=feet[2],high,step=2,middle;
    VectorCopy(feet,q);
    for(;;){
        high=low+step;q[2]=high;
        if(!walk_water(q))break;
        low=high;step*=2;
        if(low-feet[2]>WATER_WALK_REACH)return 0;
    }
    while(high-low>0.03125f){
        middle=(low+high)*.5f;q[2]=middle;
        if(walk_water(q))low=middle;else high=middle;
    }
    q[2]=high;
    if(SV_PointContents(q)!=CONTENTS_EMPTY)return 0;
    *surface=high;
    return 1;
}
/* The player on the surface: feet in the water and the magnitude over 0 = up onto the surface if the box gets there,
 * standing (on the ground flag, no fall speed, not in the water for the swim and the breath). 1 when it held him.
 * An actor's step keeps the same rule in its own place (AW_ActorStep: water_floor, water_step), so this one is the
 * player's alone. */
static int water_walk(edict_t *p)
{
    vec3_t feet,up;trace_t t;float surface;
    if(!aw_walk_water_walking || actor_step || p->v.movetype!=MOVETYPE_WALK)return 0;
    VectorCopy(p->v.origin,feet);feet[2]+=p->v.mins[2];
    if(!walk_water(feet) || !(aw_walk_water_walking(p)>0))return 0;
    if(!water_surface(feet,&surface)){water_walk_refused++;return 0;}   /* ice, a roof over the water: he swims */
    VectorCopy(p->v.origin,up);up[2]=surface-p->v.mins[2];
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,up,MOVE_NORMAL,p);
    if(t.startsolid || t.allsolid || t.fraction<1){water_walk_refused++;return 0;}   /* no room up there */
    VectorCopy(up,p->v.origin);
    if(p->v.velocity[2]<0)p->v.velocity[2]=0;
    p->v.flags=(int)p->v.flags | FL_ONGROUND;
    p->v.groundentity=EDICT_TO_PROG(sv.edicts);
    p->v.waterlevel=0;p->v.watertype=CONTENTS_EMPTY;
    water_walk_lifts++;
    return 1;
}
/* how often the surface held the player and how often it could not (tests/aga_waterwalk_test.c reads them) */
void AW_WaterWalkCounts(unsigned long *lifts,unsigned long *refused)
{
    if(lifts)*lifts=water_walk_lifts;
    if(refused)*refused=water_walk_refused;
}
/* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68 (v0.0.70): may Water Walking land on E now? The original's rule as OpenMW 0.53
 * states it, written independently: apps/openmw/mwworld/worldimp.cpp 2153-2171 isWaterWalkingCastableOnTarget is no
 * when the point (fSwimHeightScale + 1) x the body's height over its feet (worldimp.cpp 2128-2139 isUnderwater: 2 x the
 * half height) is under the water, or when its feet are under the water and its box cannot rise to the surface
 * (mwphysics/actor.cpp 325-334 canMoveToWaterSurface: one sweep from where it stands to standing on the surface);
 * spelleffects.cpp 985-997 then takes the effect away and tells the player sMagicInvalidEffect. Dry feet: yes. The
 * surface and the sweep are the walk's own (water_surface, water_walk above): no surface over the feet (a roof, ice,
 * out of reach) is no room up. Lava is never water here. Read once per cast effect, never per frame. */
int AW_WaterWalkCastable(edict_t *e)
{
    vec3_t feet,up;trace_t t;float surface,height;
    if(!e)return 1;
    VectorCopy(e->v.origin,feet);feet[2]+=e->v.mins[2];
    if(!walk_water(feet))return 1;
    height=e->v.maxs[2]-e->v.mins[2];
    if(!water_surface(feet,&surface))return 0;
    if(surface>feet[2]+(AW_DROWN_SWIM_HEIGHT_SCALE+1)*height)return 0;   /* too deep */
    VectorCopy(e->v.origin,up);up[2]=surface-e->v.mins[2];
    t=SV_Move(e->v.origin,e->v.mins,e->v.maxs,up,MOVE_NORMAL,e);
    return !t.startsolid && !t.allsolid && t.fraction>=1;
}

/* JUMP-LEVITATE-ICARIAN-PHYSICS-72 (aw_move.c sets them under aw_jump_rules; NULL in the fixtures without it):
 * aw_walk_levitating 1 while the player flies: no gravity, no hold on the ground, no glue to it;
 * aw_walk_fall: the player's fall this frame (the host's frame time, read there) by the original's gravity in OpenMW's
 * physics steps, as *MOVE_VZ (the up speed that moves him as those steps do this frame) and *END_VZ (his up speed after
 * them); 0 = Quake's sv_gravity. */
int (*aw_walk_levitating)(edict_t *p);
int (*aw_walk_fall)(edict_t *p, float *move_vz, float *end_vz);
void AW_WalkPlayer(edict_t *p)
{
    trace_t floor;
    qboolean swimming, held=false, waterjump;
    int air=0;float move_vz=0,end_vz=0;
    /* CHIM: load the chunk ring around the player before moving it. */
    if(aw_chim_player)aw_chim_player(p->v.origin);
    /* Water Walking: feet under the surface go up onto it before the move (OpenMW's step start) */
    water_walk(p);
    swimming=SV_CheckWater(p);
    waterjump=((int)p->v.flags & FL_WATERJUMP)!=0;
    SV_CheckStuck(p);
    if(!actor_step && !swimming && !waterjump && aw_walk_levitating && aw_walk_levitating(p))air=1;
    if(!air && !swimming && !waterjump && p->v.velocity[2]<=0 && support(p,0.5f,&floor)) {
        held=true;ground(p,&floor);
        if(!actor_step)floor_held=0;
        /* Follow an uphill tangent without converting gravity to sideways
         * motion. Keep the commanded horizontal speed on walkable slopes. */
        p->v.velocity[2]=-(floor.plane.normal[0]*p->v.velocity[0]+
                           floor.plane.normal[1]*p->v.velocity[1])/floor.plane.normal[2];
        if(!p->v.velocity[0] && !p->v.velocity[1]) {
            p->v.velocity[2]=0;return;
        }
    } else if(actor_step && actor_water && !swimming && !waterjump) {
        /* an actor's step from the water's surface under Water Walking (AW_ActorStep): the surface is its ground, a
         * level floor: no fall, and the walk's stair step up onto a quay or a rock as from any ground */
        held=true;
        p->v.flags=(int)p->v.flags | FL_ONGROUND;p->v.groundentity=EDICT_TO_PROG(sv.edicts);
        p->v.velocity[2]=0;
        if(!p->v.velocity[0] && !p->v.velocity[1])return;
    } else {
        p->v.flags=(int)p->v.flags & ~FL_ONGROUND;
        if(!air && !swimming && !waterjump) {
            if(!actor_step && aw_walk_fall && aw_walk_fall(p,&move_vz,&end_vz)) {
                air=2;p->v.velocity[2]=move_vz;
            } else SV_AddGravity(p);
        }
    }
    SV_WalkMove(p);
    /* Off the ground still: the up speed is the fall's own after the steps; a collision does not change it (OpenMW
     * keeps the inertia, movementsolver.cpp: a ceiling holds the rising player until it is spent) */
    if(air==2 && !((int)p->v.flags & FL_ONGROUND))p->v.velocity[2]=end_vz;
    /* Only a previously supported walker follows downward steps. Jumping,
     * free fall, swimming and noclip must never be glued to nearby ground. */
    /* The step rules follow the ground down as OpenMW's ground test does: 64 Morrowind units (16). */
    /* (an actor held by the water is not glued to the bottom under it: AW_ActorStep puts it on the floor it stands on) */
    if(held && !(actor_step && actor_water) && support(p,aw_step_rules.value?16.0f:8.75f,&floor)) {
        ground(p,&floor);p->v.velocity[2]=0;
    }
    /* Never below the terrain (the player; an actor's trial step is atomic). */
    if(!actor_step){if(swimming)floor_held=0;else AW_TerrainFloor(p,1);}
    /* Water Walking: the surface stops the move as ground does (a step, a fall, gravity's pull) */
    water_walk(p);
}

/* Use the same stair/slide behavior for scripted humanoids. The old monster
 * corner-support test rejects parts of the ship that the player can walk.
 * A failed trial restores every movement field and cannot step off a ledge. */
/* Feet in lava (CONTENTS_LAVA, docs/LAVA.md): the point SV_CheckWater tests first. */
static int feet_in_lava(edict_t *p,const vec3_t at)
{
    vec3_t feet;
    feet[0]=at[0];feet[1]=at[1];feet[2]=at[2]+p->v.mins[2]+1;
    return SV_PointContents(feet)==CONTENTS_LAVA;
}
/* How far a trial step may rise or fall: a stair's height (8.75), plus, on a
 * slope, what that slope climbs over the step's length. The walk follows the
 * slope's tangent, so a 22-unit step on a walkable 0.90 slope moves 10.6 units
 * up or down; the fixed 8.75 stopped every actor there
 * (COMBAT-PURSUIT-SLOPE-STALL-46). The slope is the floor's under the box after
 * the step, so a flat floor further down (a ledge) still fails the support test. */
static qboolean step_height_ok(const vec3_t delta,const trace_t *under)
{
    float run=sqrt(delta[0]*delta[0]+delta[1]*delta[1]),nz=under->plane.normal[2];
    if(nz>1)nz=1;
    return fabs(delta[2])<=8.75f+run*sqrt(1-nz*nz)/nz;
}
int aw_actor_step_diag,aw_actor_step_fail;float aw_actor_step_reached[3],aw_actor_step_floor[5];   /* aw_ambient.h */
/* CHIM-COLLISION-WALKS-67 (AMBIENT-WALK-STUCK-COLLISION-54): a step whose box meets a too-steep face at its support
 * test. The player's walk goes on there: the face clips its move (sv_phys.c SV_WalkMove) and gravity takes it down
 * the face; OpenMW's ground test marks such an actor as on a slope and lets it slide, never refusing the move
 * (apps/openmw/mwphysics/movementsolver.cpp 379-428: the trace down sStepSizeDown, isOnSlope = !isWalkableSlope).
 * The actor's trial step refused it whole (the support test wants a walkable floor), so a resident whose box touched
 * the foot of a rock or a wall stopped where the player walks on: in the v0.0.69-dev5 Seyda Neen session 32 of 654
 * refused steps, at faces of normal z 0.55 and 0.21 with walkable ground 1.8 to 4.8 under the box's centre; in Balmora
 * a Hlaalu guard stood on a crate's steep top edge (normal z 0.49 and 0.69), the street 11.2 below, for 38 steps.
 * aw_actor_steep 1 (the default; "chim actors ambient steep on|off", not saved, no cvar of its own), OpenMW's rules for
 * such a face, our own code: a step INTO it slides along it level, as along a wall (movementsolver.cpp 279-287: a
 * too-steep face met on the ground has its normal laid flat; 363-370: no sliding up a too-steep slope): the step is
 * tried again with the move's part into the face taken out, and holds by the usual support test. A step that did not
 * rise and has the face under it within OpenMW's ground test holds as the walk move left it (no snap onto the face)
 * when the point under the box's centre has walkable ground within that test too (sStepSizeDown 62 + 2 x sGroundOffset
 * 1 = 64 original units, 16 here: mwphysics/constants.hpp, movementsolver.cpp 384): the actor is on a slope and gravity
 * takes it down the face in its next steps, as the player. So no too-steep face is climbed (Quake's own walk crawls up
 * one: tests/aga_step_rules_test.c) and no ledge higher than the test is walked off. 0 = refused, the method before. */
#define ACTOR_SLOPE_TEST 16.0f
int aw_actor_steep=1;
unsigned long aw_actor_steep_steps;   /* steps taken by that rule (the ambient status) */
static qboolean steep_contact(edict_t *p,float depth,trace_t *t)
{
    vec3_t end;
    VectorCopy(p->v.origin,end);end[2]-=depth;
    *t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    return !t->startsolid && !t->allsolid && t->fraction<1 && !AW_WALKABLE(t->plane.normal[2]) &&
           t->ent && t->ent->v.solid==SOLID_BSP;
}
/* walkable ground of the world (no bodies) under the box's centre within DEPTH below its feet */
static qboolean centre_ground(edict_t *p,float depth)
{
    vec3_t start,end;trace_t t;
    VectorCopy(p->v.origin,start);start[2]+=p->v.mins[2]+0.25f;
    VectorCopy(start,end);end[2]-=depth+0.25f;
    t=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
    return !t.startsolid && !t.allsolid && t.fraction<1 && AW_WALKABLE(t.plane.normal[2]);
}
/* The steep rule's second trial: P from ORIGIN by MOVE over DT through the player's walk, as the first trial in
 * AW_ActorStep; DELTA what it moved. */
static void slide_move(edict_t *p,const vec3_t origin,const vec3_t move,double dt,float movetype,vec3_t delta)
{
    void (*ring)(vec3_t)=aw_chim_player;int i;
    VectorCopy(origin,p->v.oldorigin);
    for(i=0;i<2;i++)p->v.velocity[i]=move[i]/dt;
    aw_chim_player=NULL;actor_step=1;
    p->v.velocity[2]=0;p->v.movetype=MOVETYPE_WALK;AW_WalkPlayer(p);p->v.movetype=movetype;
    aw_chim_player=ring;actor_step=0;
    VectorSubtract(p->v.origin,origin,delta);
}
/* A refused step's too-steep face (aw_actor_steep above): 1 when the step holds now. A box that started its step
 * inside solid is left to the stuck search's own rule (AW_ActorSettle, AMBIENT-UNSTUCK-FLOOD-61). */
static qboolean steep_step(edict_t *p,const vec3_t move,double dt,const vec3_t origin,const vec3_t velocity,
                           float flags,float groundentity,float movetype,vec3_t delta)
{
    trace_t face,floor;vec3_t along;float nx,ny,level,into=0;
    if(!aw_actor_steep || !(delta[0]*delta[0]+delta[1]*delta[1]>.00001f) || !steep_contact(p,ACTOR_SLOPE_TEST,&face))
        return false;
    {trace_t at=SV_Move((float *)origin,p->v.mins,p->v.maxs,(float *)origin,MOVE_NOMONSTERS,p);if(at.startsolid)return false;}
    nx=face.plane.normal[0];ny=face.plane.normal[1];level=(float)sqrt(nx*nx+ny*ny);
    if(level>.0001f)into=(move[0]*nx+move[1]*ny)/level;
    along[0]=move[0]-nx/level*into;along[1]=move[1]-ny/level*into;along[2]=0;
    if(into<0 && along[0]*along[0]+along[1]*along[1]>.0001f){
        /* into the face: slide along it level, as along a wall */
        VectorCopy(origin,p->v.origin);VectorCopy(velocity,p->v.velocity);
        p->v.flags=flags;p->v.groundentity=groundentity;
        slide_move(p,origin,along,dt,movetype,delta);
        if(delta[0]*delta[0]+delta[1]*delta[1]>.00001f && support(p,8.75f,&floor) && step_height_ok(delta,&floor) &&
           !(feet_in_lava(p,p->v.origin) && !feet_in_lava(p,origin))){
            ground(p,&floor);return true;
        }
    }
    /* on the face without rising, walkable ground under its centre within the ground test: it is on a slope */
    return delta[0]*delta[0]+delta[1]*delta[1]>.00001f && delta[2]<=0.5f && steep_contact(p,ACTOR_SLOPE_TEST,&face) &&
           centre_ground(p,ACTOR_SLOPE_TEST) && !(feet_in_lava(p,p->v.origin) && !feet_in_lava(p,origin));
}
/* STORM-WALK-NOT-SLOWED-68 (v0.0.70): a storm's wind on an actor's step (aw_move.c sets it: 1 + fStromWalkMult x the
 * cosine between the storm's direction and the step while the weather outdoors is a storm, OpenMW 0.53
 * movementsolver.cpp 179-186, which moves every actor so); NULL (the fixtures without aw_move.c) or no storm: 1 */
float (*aw_walk_storm_factor)(const float *move);
/* ACTOR-WATER-WALKING-NOT-APPLIED-75 (v0.0.75): Water Walking holds EVERY actor on the water, not the player alone. The
 * rule is the one the player's walk keeps (WATER-WALKING-NOT-ON-SURFACE-68, water_walk above), read again in OpenMW 0.53
 * for any actor, written independently: apps/openmw/mwphysics/physicssystem.cpp 643-665 gives every active mobile actor
 * in a cell with water the water's collision while its Water Walking magnitude is over 0 (an ability counts: Sinnammu
 * Mirpal's "water walking (unique)", SPEL type 1, effect 2, magnitude 1); mwphysics/actor.cpp 147-155 puts the water in
 * its collision mask, so the surface is ground to its moves; mtphysics.cpp 177-182 lifts an actor whose position is
 * under the surface onto it at the step's start when actor.cpp 325-334 canMoveToWaterSurface (one sweep of its box from
 * where it is to standing on the surface) finds the way clear. Here the actor's step (AW_ActorStep, the step every
 * follower, escort, wanderer, traveller and fighter takes) does the same through the walk's own surface search
 * (walk_water, water_surface above):
 * - the step's start: feet in the water and the magnitude over 0 = up onto the surface when the sweep is clear; the step
 *   is measured from there (a failed step puts the actor back where it stood, as every failed trial does). A step that
 *   starts on the surface (lifted, or standing on it within a unit) walks as from ground (AW_WalkPlayer, actor_water):
 *   no fall, and the walk's stair step up onto a quay or a rock;
 * - the step's end: the water's surface is a level floor. Where it lies over the ground under the box (or no ground is
 *   in the step's reach, 8.75 units, the stair), the actor stands on it, within the stair's height of where the step
 *   began (a level floor: step_height_ok's 8.75 on flat ground); so it walks off a shore or a low quay onto the water and
 *   on over deep water, never off a ledge higher than a stair (no step does), and back onto land where the ground rises
 *   over the surface (the ground's own rule then).
 * Without the magnitude nothing changes: the actor wades on the bottom and is refused where the bottom drops away, as
 * before. The magnitude comes from aw_walk_water_walking (aw_move.c: the combat layer's hook, any edict: its active
 * effects and the always-active spells of its list) and is asked at most once a step, only where a point test found
 * water at the feet or just under them: a step on dry land costs two point tests at the start and one at the end, no
 * box trace (the end shares the step's own support trace), no ask. Lava is never water here. */
static float actor_magnitude;static int actor_magnitude_asked;   /* one ask a step */
static float actor_water_walking(edict_t *p)
{
    if(!actor_magnitude_asked){actor_magnitude=aw_walk_water_walking(p);actor_magnitude_asked=1;}
    return actor_magnitude;
}
/* Where the surface holds actor P: its feet in the water, or the surface within BELOW under them (0, or the ground
 * right under the feet: the feet only), the magnitude over 0, the surface open to the air above (no roof, no ice, within
 * reach) and the box able to get there from where it is (one sweep). *Z: the origin's height standing on it. */
#define WATER_FLOOR_NEAR 0.25f   /* ground this close under the feet: only feet in the water put the surface over it */
static int water_floor(edict_t *p,float below,float *z)
{
    vec3_t q,to;trace_t t;float surface;
    if(!aw_walk_water_walking)return 0;
    VectorCopy(p->v.origin,q);q[2]+=p->v.mins[2];
    if(!walk_water(q)){
        if(!(below>WATER_FLOOR_NEAR))return 0;
        q[2]-=below;
        if(!walk_water(q))return 0;
    }
    if(!(actor_water_walking(p)>0) || !water_surface(q,&surface))return 0;
    VectorCopy(p->v.origin,to);to[2]=surface-p->v.mins[2];
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,to,MOVE_NORMAL,p);
    if(t.startsolid || t.allsolid || t.fraction<1)return 0;
    *z=to[2];
    return 1;
}
/* the end of a step that moved: on the water when its surface is the floor here (above); GROUND the step's support
 * trace (NULL: no ground in reach). DELTA then what the step moved from FROM. */
static qboolean water_step(edict_t *p,const vec3_t from,const trace_t *ground_under,vec3_t delta)
{
    float below=ground_under?p->v.origin[2]-ground_under->endpos[2]:8.75f,z;   /* ground in reach: only a surface over it */
    if(!water_floor(p,below,&z) || fabs(z-from[2])>8.75f)return false;
    p->v.origin[2]=z;
    VectorSubtract(p->v.origin,from,delta);
    p->v.flags=(int)p->v.flags | FL_ONGROUND;
    p->v.groundentity=EDICT_TO_PROG(sv.edicts);
    p->v.waterlevel=0;p->v.watertype=CONTENTS_EMPTY;
    return true;
}
/* ACTOR-WATER-WALKING-NOT-APPLIED-75, slice 1b (aw_links.h AW_WalkWaterCell): the same rule for a path search's cell
 * (aw_companion.c and aw_combat.c, the follow's and the fight's flood): where actor E would stand at X Y with its
 * origin within SPAN of Z, the water's surface is a floor when the water reaches up there from SPAN under it, the
 * surface is open to the air (water_surface: no roof, no ice), E's Water Walking magnitude is over 0 and its box fits
 * standing on it. *FLOOR_Z: the origin's height on it. The point test first: a dry cell costs one, no ask. */
int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z)
{
    vec3_t q;trace_t t;float surface;
    if(!e || !aw_walk_water_walking)return 0;
    q[0]=x;q[1]=y;q[2]=z+e->v.mins[2]-span;
    if(!walk_water(q) || !water_surface(q,&surface) || surface-e->v.mins[2]>z+span ||
       !(aw_walk_water_walking(e)>0))return 0;
    q[2]=surface-e->v.mins[2];
    t=SV_Move(q,e->v.mins,e->v.maxs,q,MOVE_NOMONSTERS,e);
    if(t.startsolid || t.allsolid)return 0;
    if(floor_z)*floor_z=q[2];
    return 1;
}
qboolean AW_ActorStep(edict_t *p,vec3_t move,double dt)
{
    vec3_t origin,from,oldorigin,velocity,delta,windblown;float flags,groundentity,movetype,z;trace_t floor;
    int i,stepped,grounded;
    void (*ring)(vec3_t)=aw_chim_player;
    if(dt<=0)return false;
    if(aw_walk_storm_factor){
        float wind=aw_walk_storm_factor(move);
        if(wind!=1){windblown[0]=move[0]*wind;windblown[1]=move[1]*wind;windblown[2]=move[2];move=windblown;}
    }
    VectorCopy(p->v.origin,origin);VectorCopy(p->v.oldorigin,oldorigin);VectorCopy(p->v.velocity,velocity);
    flags=p->v.flags;groundentity=p->v.groundentity;movetype=p->v.movetype;
    /* Water Walking (ACTOR-WATER-WALKING-NOT-APPLIED-75 above): an actor under the surface goes up onto it first; one
     * under it or standing on it (within a unit) walks from it as from ground */
    actor_magnitude_asked=0;VectorCopy(origin,from);
    if(water_floor(p,1.0f,&z) && z>=from[2]-1.0f){
        if(z>from[2]){from[2]=z;p->v.origin[2]=z;}
        actor_water=1;
    }
    VectorCopy(from,p->v.oldorigin);
    for(i=0;i<2;i++)p->v.velocity[i]=move[i]/dt;
    /* Only the player moves the CHIM chunk ring (CHIM-ACTOR-RING-33): an
     * actor stepping first in a frame would centre it on the actor. */
    aw_chim_player=NULL;actor_step=1;
    p->v.velocity[2]=0;p->v.movetype=MOVETYPE_WALK;AW_WalkPlayer(p);p->v.movetype=movetype;
    aw_chim_player=ring;actor_step=0;actor_water=0;
    VectorSubtract(p->v.origin,from,delta);
    stepped=delta[0]*delta[0]+delta[1]*delta[1]>.00001f;
    grounded=stepped && support(p,8.75f,&floor);
    /* Water Walking: the surface is the floor where it lies over the ground (above) */
    if(stepped && water_step(p,from,grounded?&floor:NULL,delta)){
        VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,true);return true;
    }
    /* Actors keep out of lava as Morrowind's AvoidNode on the pools makes them path around it: a step into lava
     * fails, so the navigation ladder (aw_npcpath.c) takes another way; an actor already in lava may step out. */
    if(grounded && step_height_ok(delta,&floor) && !(feet_in_lava(p,p->v.origin) && !feet_in_lava(p,from))) {
        ground(p,&floor);VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,true);return true;
    }
    /* a too-steep face under the box where the player's walk slides on (aw_actor_steep above) */
    if(steep_step(p,move,dt,from,velocity,flags,groundentity,movetype,delta)){
        VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,true);aw_actor_steep_steps++;return true;
    }
    /* Why the step failed, only while a diagnostic asks ("chim actors ambient steplog", aw_ambient.c): the test
     * that refused it at the position the walk move reached, and that position's support trace. */
    if(aw_actor_step_diag){
        int moved=delta[0]*delta[0]+delta[1]*delta[1]>.00001f,held=0;trace_t under;
        memset(&under,0,sizeof(under));
        if(moved)held=support(p,8.75f,&under);
        aw_actor_step_fail=!moved?AW_STEP_FAIL_MOVE:!held?AW_STEP_FAIL_SUPPORT:
            !step_height_ok(delta,&under)?AW_STEP_FAIL_HEIGHT:AW_STEP_FAIL_LAVA;
        VectorCopy(p->v.origin,aw_actor_step_reached);
        aw_actor_step_floor[0]=under.fraction;VectorCopy(under.plane.normal,(&aw_actor_step_floor[1]));
        aw_actor_step_floor[4]=(float)under.startsolid;
    }
    VectorCopy(origin,p->v.origin);VectorCopy(oldorigin,p->v.oldorigin);VectorCopy(velocity,p->v.velocity);
    p->v.flags=flags;p->v.groundentity=groundentity;SV_LinkEdict(p,false);return false;
}
/* AMBIENT-UNSTUCK-FLOOD-61: a failed step puts the actor back where it stood (above); when that box is inside solid
 * (a box snapped onto ground that touches a steep face: Quake's plane precision), every following step runs the stuck
 * search again (SV_CheckStuck in AW_WalkPlayer, up to 164 position tests). One search here, and its clear spot is
 * kept (one unit aside or up to 17 up, as Quake moves the player). 1 when it moved the actor, 0 when the box was clear
 * or no clear spot was found (it stays where it was). */
qboolean AW_ActorSettle(edict_t *p)
{
    vec3_t at;
    VectorCopy(p->v.origin,at);VectorCopy(p->v.origin,p->v.oldorigin);
    SV_CheckStuck(p);
    return at[0]!=p->v.origin[0] || at[1]!=p->v.origin[1] || at[2]!=p->v.origin[2];
}
/* CHIM-COLLISION-WALKS-67: an actor that walked its route where the collision did not hold the ground (aw_ambient.c:
 * its height then came from the route's points, not from a floor) stands on the ground again once it is there: the box
 * goes up by at most UP (a ceiling stops it, so it never lands on anything above it), then down by at most UP + DOWN
 * onto the first walkable floor, as the spawn's bounded snap does (aw_scene.c AW_NPCFloor: 32 down, never a storey).
 * 1 when it stands on that floor now, 0 when none was in reach (it stays where it is; its steps decide then). */
int AW_ActorGroundSettle(edict_t *p,float up,float down)
{
    vec3_t top,end;trace_t t;
    VectorCopy(p->v.origin,top);top[2]+=up;
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,top,MOVE_NOMONSTERS,p);
    if(t.allsolid)return false;
    VectorCopy(t.endpos,top);
    VectorCopy(top,end);end[2]=p->v.origin[2]-down;
    t=SV_Move(top,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
    if(t.startsolid || t.allsolid || t.fraction>=1 || !AW_WALKABLE(t.plane.normal[2]))return false;
    VectorCopy(t.endpos,p->v.origin);VectorCopy(t.endpos,p->v.oldorigin);
    p->v.flags=(int)p->v.flags|FL_ONGROUND;
    if(t.ent)p->v.groundentity=EDICT_TO_PROG(t.ent);
    SV_LinkEdict(p,false);
    return true;
}
