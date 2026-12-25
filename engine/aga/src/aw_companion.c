/* SPDX-License-Identifier: GPL-2.0-or-later
 * Debug companion: one NPC that follows the player (pathfinding prototype;
 * docs/DEBUG_OVERLAYS.md, "NPC companion test"). dbg companion test spawns a
 * copy of a resident actor beside the player; dbg companion pick makes the
 * NPC under the crosshair follow instead. Not saved: the spawned companion
 * is no aw_npc and the Quake save writes it as a free slot; a picked NPC is
 * saved at its home spot and returns there when released.
 *
 * Quake first: the follower is an edict with a think on Quake's cadence
 * (nextthink 0.1 s, run from SV_Physics after the entities). The think is C,
 * not QuakeC: our progs are data-built and minimal, and the C side owns the
 * actor step (AW_ActorStep: the player's own SV_WalkMove stairs and slides;
 * the stock monster step refuses ground the player walks). The decisions
 * are aw_npcpath.c (integer, budgeted). Between thinks it costs one pointer
 * test per frame. The follower is SOLID_NOT and the player is passed through
 * for the follower's own sweeps, so neither blocks the other.
 *
 * Load doors: AW_CompanionSceneSpawn is the hand-over point after a scene
 * change. Today the test companion respawns beside the player there; a
 * picked NPC stays home. Carrying a follower through a door needs only the
 * small record below (model, kind) and the arrival spot.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_links.h"
#include "aw_npcpath.h"
#include "aw_anim.h"
#include "aw_actors.h"   /* AW_CombatSlotState, AW_CombatTestEngage (dbg kill) */
#include "aw_crime.h"    /* dbg kill crime (CRIME-59) */
#include "aw_follow.h"   /* the follow think, per follower (ESCORT-FOLLOW-63) */

#define DISTANCE_MIN 48         /* dbg companion distance: follow distance clamp */
#define DISTANCE_MAX 512
#define FAR_TELEPORT 640        /* hopelessly far (at least 3 x the distance): the stuck response */
#define STUCK_THINKS 60         /* net movement under 48 units for this long: the stuck response */
#define PICK_REACH 384
#define STEP_UP 8.5f
#define HEAVY_STEP 24           /* traces: a normal step costs 3-16, an unstick search far more */

extern unsigned long aw_sv_move_calls;
static char companion_class[]="aw_companion",companion_name[]="Test companion";

/* All companion state: one follower at a time. */
static struct {
    edict_t *e;                 /* follower, NULL = none */
    unsigned char kind;         /* 0 none, 1 spawned test companion, 2 picked NPC */
    unsigned char wanted;       /* respawn the test companion after a scene load */
    float next_think, last_think;
    aw_follow_t f;              /* the follow state (aw_follow.h, ESCORT-FOLLOW-63: shared with the script packages) */
    /* picked NPC: its own state, restored on release */
    vec3_t home, home_angles;
    float home_solid, home_nextthink, home_frame, home_flags;
    func_t home_think;
} c;

static struct {
    unsigned long thinks, teleports_far, teleports_stuck, respawns, move_traces, picks, slow_thinks, heavy_steps;
    unsigned long wait_unseen, retries, flees, level_keeps;
    double started, think_seconds, think_max;
} stats;

static struct {unsigned char on, click, red, drawn, kill, crime, despawn; int frame; edict_t *target;} pick;   /* kill: dbg kill's pick (DBG-KILL-60); crime: dbg kill crime's (CRIME-59); despawn: dbg despawn's (DBG-SPAWN-MENU-67) */
void (*aw_companion_despawn)(edict_t *e);
int (*aw_companion_placeholder)(edict_t *e);
static cvar_t think_interval={"aw_companion_think","0.1"};
/* How close the follower keeps (feet to feet, game units). 96: out of the
 * player's way in a doorway, still in view. Not saved. */
static cvar_t follow_distance={"aw_companion_distance","96"};
/* Match the player's speed (aw_npcpath.c AW_PathSpeed); 0: fixed walk/run. */
static cvar_t mimic_speed={"aw_companion_mimic","1"};
/* Which kind of actor the test companion plays (the stuck policy differs):
 * 0 follower or escort, 1 summon, 2 hostile chaser; and a debug "in combat"
 * switch for the summon rule. Stuck methods per kind: aw_npcpath.h. */
static cvar_t kind_setting={"aw_companion_kind","0"};
static cvar_t companion_combat={"aw_companion_combat","0"};
static cvar_t stuck_follower={"aw_stuck_follower","1"};
static cvar_t stuck_summon={"aw_stuck_summon","1"};
static cvar_t stuck_hostile={"aw_stuck_hostile","1"};
static int companion_kind(void) {int k=(int)kind_setting.value;return k<0||k>=AW_ACTOR_KINDS?0:k;}
int AW_CompanionDistance(void) {
    int d=(int)follow_distance.value;
    return d<DISTANCE_MIN?DISTANCE_MIN:d>DISTANCE_MAX?DISTANCE_MAX:d;
}
int AW_CompanionMimic(void) {return mimic_speed.value!=0;}

static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static int feet_z(edict_t *e) {return (int)floor(e->v.origin[2]+e->v.mins[2]);}
/* The follower's origin is at its feet (mins z 0, as aw_npc). */
static void feet(edict_t *e,int out[3]) {
    out[0]=(int)floor(e->v.origin[0]);out[1]=(int)floor(e->v.origin[1]);out[2]=feet_z(e);
}
static float field(edict_t *e,char *name,float fallback) {
    eval_t *v=GetEdictFieldValue(e,name);return v && v->_float>0?v->_float:fallback;
}
static void set_field(edict_t *e,char *name,float value) {
    eval_t *v=GetEdictFieldValue(e,name);if(v)v->_float=value;
}
int AW_CompanionEdict(edict_t *e) {return e && c.e==e;}
static int alive(void) {
    if(!c.e)return 0;
    if(c.e->free || (c.kind==1 && c.e->v.classname!=companion_class-pr_strings)){c.e=NULL;c.kind=0;return 0;}
    return 1;
}

/* ---- traces for aw_npcpath.c, with the player passed through ---- */
static float player_solid;
static void pass_player(int on) {
    edict_t *p=player();if(!p)return;
    if(on){player_solid=p->v.solid;p->v.solid=SOLID_NOT;}else p->v.solid=player_solid;
}
static int sweep(void *context,int dx,int dy) {
    edict_t *e=context;vec3_t start,end;trace_t tr;
    VectorCopy(e->v.origin,start);start[2]+=STEP_UP;
    VectorCopy(start,end);end[0]+=dx;end[1]+=dy;
    tr=SV_Move(start,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    return !tr.startsolid && !tr.allsolid && tr.fraction==1;
}
/* ACTOR-WATER-WALKING-NOT-APPLIED-75 (aw_walk.c, aw_links.h): the water's surface is a floor for an actor with Water
 * Walking, as its step keeps it (a weak "none" in the host fixtures without aw_walk.c) */
int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z);
static int standing(edict_t *e,float x,float y,float z,int *floor_z,float *exact) {
    vec3_t start,end;trace_t tr;float water;int ground;
    start[0]=end[0]=x;start[1]=end[1]=y;start[2]=z+AW_PATH_STEP;end[2]=z-AW_PATH_STEP;
    tr=SV_Move(start,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    ground=!(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z);
    /* the surface where it lies over the ground (or no ground is in the step's reach) */
    if(AW_WalkWaterCell(e,x,y,z,AW_PATH_STEP,&water) && (!ground || water>tr.endpos[2])){
        if(floor_z)*floor_z=(int)floor(water);
        if(exact)*exact=water;
        return 1;
    }
    if(!ground)return 0;
    if(floor_z)*floor_z=(int)floor(tr.endpos[2]);
    if(exact)*exact=tr.endpos[2];   /* placement keeps the trace's own height: a whole unit down is in the floor */
    return 1;
}
static int cell(void *context,int x,int y,int z,int *floor_z) {return standing(context,x,y,z,floor_z,NULL);}

/* ---- placement next to the player ---- */
/* Candidate k: a ring of 8 spots 32 units out, starting behind the player.
 * Standing room and a clear line from the player's eye. Two traces. */
static int candidate(edict_t *e,edict_t *p,int k,vec3_t out) {
    /* behind the player: its yaw as a heading index, plus half a turn (no trig) */
    int yaw=(int)floor(anglemod(p->v.angles[1])*AW_PATH_FAN/360.0f+.5f);
    int h=(yaw+AW_PATH_FAN/2+((k&1)?(k+1)/2:-(k/2))*4)&(AW_PATH_FAN-1);
    vec3_t eye,spot;float z;trace_t tr;
    spot[0]=p->v.origin[0]+aw_path_fan[h][0]/2;spot[1]=p->v.origin[1]+aw_path_fan[h][1]/2;spot[2]=feet_z(p);
    if(!standing(e,spot[0],spot[1],spot[2],NULL,&z))return 0;
    spot[2]=z;VectorAdd(p->v.origin,p->v.view_ofs,eye);
    {vec3_t mid;VectorCopy(spot,mid);mid[2]+=16;tr=SV_Move(eye,vec3_origin,vec3_origin,mid,MOVE_NOMONSTERS,e);}
    if(tr.fraction<1)return 0;
    VectorCopy(spot,out);return 1;
}
static void put(aw_follow_t *f,edict_t *e,vec3_t spot) {
    VectorCopy(spot,e->v.origin);VectorCopy(spot,e->v.oldorigin);VectorCopy(vec3_origin,e->v.velocity);
    e->v.flags=(int)e->v.flags|FL_ONGROUND;SV_LinkEdict(e,false);
    AW_PathReset(&f->path,(int)floor(spot[0]),(int)floor(spot[1]));
    f->anchor[0]=(int)floor(spot[0]);f->anchor[1]=(int)floor(spot[1]);f->stuck=0;
    f->trail_n=0;f->obstacle=0;f->evades=0;   /* beside the player now: the trail behind and the check start again */
}
static void put_at_player(aw_follow_t *f,edict_t *e,edict_t *p) {
    vec3_t spot;VectorCopy(p->v.origin,spot);spot[2]=p->v.origin[2]+p->v.mins[2];put(f,e,spot);
}

/* ---- the think ---- */
static void face(edict_t *e,int heading) {e->v.angles[1]=heading*360.0f/AW_PATH_FAN-90;e->v.angles[0]=e->v.angles[2]=0;}
/* speed: units/s actually moved this think (0 = standing). A model with an
 * animation layout (<model>.anm) picks walk, run or swim by speed with a
 * speed-matched rate and plays its footsteps; without one, the previous
 * frames: walk 13..20 on 21-frame town actors, else idle 0..7. */
static void animate(aw_follow_t *f,edict_t *e,float speed,float dt) {
    float t=(float)sv.time,rate;const aw_anim_t *a=AW_AnimOf(e);int walking=speed>0,group,medium;unsigned long crossed;
    if(a->from_layout){
        medium=AW_AnimMedium(e);
        group=AW_AnimMoveGroup(a,speed,medium==AW_ANIM_SWIMMING,&rate);
        e->v.frame=(float)AW_AnimAdvance(a,&f->play,group,dt,rate,&crossed);
        AW_AnimSounds(e,a,group,crossed,medium);
        return;
    }
    if(walking && f->walk_frames)e->v.frame=13+((int)(t/field(e,"aw_walk_step",.125f)))%8;
    else if(f->idle_frames)e->v.frame=((int)(t/field(e,"aw_idle_step",.15f)))%8;
    else e->v.frame=0;
}
/* Is the actor out of the player's view: behind the player, outside a
 * 60-degree half-angle in front, or hidden from the eye? Rarely called (only
 * when a stuck response may place it); the cone test needs no trace. */
int AW_ActorOutOfView(edict_t *e,edict_t *p) {
    int yaw=(int)floor(anglemod(p->v.angles[1])*AW_PATH_FAN/360.0f+.5f)&(AW_PATH_FAN-1);
    int dx=(int)(e->v.origin[0]-p->v.origin[0]),dy=(int)(e->v.origin[1]-p->v.origin[1]),dot,len;
    vec3_t eye,mid;trace_t tr;
    dx=dx>16384?16384:dx<-16384?-16384:dx;dy=dy>16384?16384:dy<-16384?-16384:dy;
    dot=dx*aw_path_fan[yaw][0]+dy*aw_path_fan[yaw][1];len=AW_PathLength(dx,dy);
    if(dot<=0 || dot*2<len*AW_PATH_FAN_RADIUS)return 1;     /* behind, or beyond 60 degrees */
    VectorAdd(p->v.origin,p->v.view_ofs,eye);
    VectorCopy(e->v.origin,mid);mid[2]+=(e->v.mins[2]+e->v.maxs[2])/2;
    tr=SV_Move(eye,vec3_origin,vec3_origin,mid,MOVE_NOMONSTERS,p);
    return tr.fraction<1;
}
/* The method setting of an actor kind (aw_stuck_follower, _summon, _hostile). */
int AW_StuckMethod(int kind) {
    float v=kind==AW_ACTOR_SUMMON?stuck_summon.value:kind==AW_ACTOR_HOSTILE?stuck_hostile.value:stuck_follower.value;
    return v<0?0:v>2?2:(int)v;
}
static void teleport_step(aw_follow_t *f,edict_t *e,edict_t *p,const aw_follow_rules_t *r) {
    vec3_t spot,from;int found=0,last=f->unseen?5:8;
    VectorCopy(e->v.origin,from);
    /* Out of view: only spots behind or beside the player (headings up to 90
     * degrees from behind), and no placement on the player itself. */
    if(f->teleport<=last){found=candidate(e,p,f->teleport-1,spot);f->teleport++;}
    if(!found && f->teleport<=last)return;   /* next candidate next think (2 traces each) */
    if(!found && f->unseen){f->teleport=0;f->cooldown=10;stats.wait_unseen++;return;}
    if(found)put(f,e,spot);else put_at_player(f,e,p);
    if(f->teleport_why==1)stats.teleports_far++;else stats.teleports_stuck++;
    Con_Printf("%s placed (%s, %s): %ld %ld %ld -> %ld %ld %ld\n",r->name,f->teleport_why==1?"too far":"stuck",
        AW_PathKindName(r->kind),(long)from[0],(long)from[1],(long)from[2],
        (long)e->v.origin[0],(long)e->v.origin[1],(long)e->v.origin[2]);
    f->teleport=0;f->near=0;f->heavy=0;
}
/* FOLLOWER-FALLS-BEHIND-ON-WALK-74: what the follower's search is doing, for its lines */
static const char *search_words(int mode) {
    static const char *const words[]={"straight at it","its ping round","on a detour","its flood fill","on the flood's "
        "route","nothing found"};
    return mode>=0 && mode<=AW_PATH_LOST?words[mode]:"?";
}
#define SAY_EVERY 5.0f          /* a follower that stays stuck says so again after this many seconds */
/* The stuck or far response, a policy per actor kind (aw_npcpath.c); a caller that may not place (r->place 0: the
 * script packages, as OpenMW's inside a cell) takes the method that never places. FOLLOWER-FALLS-BEHIND-ON-WALK-74:
 * every response is told with its place, the gap and the search (once a change of response, else every SAY_EVERY
 * seconds: a stick never goes silent), and keep trying keeps the search's count of failed detours (AW_PathResume), so
 * a stall that comes back reaches the flood fill; before, each retry reset it and the flood never ran. */
static int stuck_response(aw_follow_t *f,edict_t *e,edict_t *p,int far_now,int gap,const aw_follow_rules_t *r) {
    int kind=r->kind,method=r->place && p?AW_StuckMethod(kind):2,res,view=0;
    if(kind!=AW_ACTOR_HOSTILE && !(kind==AW_ACTOR_SUMMON && companion_combat.value) && method==1)
        view=AW_ActorOutOfView(e,p);
    res=AW_PathStuckResponse(kind,method,companion_combat.value!=0,view);
    f->policy=(unsigned char)res;
    if(res!=f->last_policy || (float)sv.time-f->said_at>=SAY_EVERY){
        Con_Printf("%s stuck (%s): %s, %s; at %ld %ld %ld, %d away, its search %s\n",r->name,
            far_now?"too far":"no progress",AW_PathKindName(kind),AW_PathStuckName(res),(long)floor(e->v.origin[0]),
            (long)floor(e->v.origin[1]),(long)floor(e->v.origin[2]),gap,search_words(f->path.mode));
        f->said_at=(float)sv.time;
    }
    f->last_policy=(unsigned char)res;
    switch(res){
    case AW_STUCK_PLACE:
        f->teleport=1;f->unseen=method==1;f->teleport_why=far_now?1:2;teleport_step(f,e,p,r);return 1;
    case AW_STUCK_WAIT_UNSEEN:
        f->cooldown=10;stats.wait_unseen++;return 0;                 /* look again in a second */
    case AW_STUCK_FLEE:
        f->flee=30;f->cooldown=30;f->heavy=0;f->stuck=0;stats.flees++;
        AW_PathReset(&f->path,(int)floor(e->v.origin[0]),(int)floor(e->v.origin[1]));return 0;
    default:                                                        /* keep trying, on a cooldown */
        f->cooldown=20;f->heavy=0;f->stuck=0;stats.retries++;
        AW_PathResume(&f->path,(int)floor(e->v.origin[0]),(int)floor(e->v.origin[1]));return 0;
    }
}

/* ---- FOLLOWER-FALLS-BEHIND-ON-WALK-74: the way to the followed actor, and OpenMW's obstacle check ----
 * OpenMW's follow (aifollow.cpp execute -> aipackage.cpp pathTo) walks straight at the followed actor only while the
 * world leaves that way clear (shortcutPath, aipackage.cpp 138: a ray through the world and the doors, then
 * checkWayIsClearForActor); otherwise it walks a path to it (buildLimitedPath, 148, over the navigation mesh, on the
 * levels it can walk). Ours walked straight at it whatever stood between, and a follower that met a wall or a person
 * at a corner took whatever way its local search found nearer: on the escort's walk in the Lower Waistworks
 * (vqi007) that was the stairs beside the walkway, down to the corridor under the player's, where it stood at the
 * dead end, 190 to 200 units from the player at the door, or held at the corridor's mouth 369 away. The engine has
 * no navigation mesh; the followed actor's own trail is the path: where it walked, on its level, round what stood in
 * its way. */
#define TRAIL_REACH 6           /* a trail point this near (flat, and on the follower's level) is reached */
/* On the follower's level: within its own height (at least 24) of its feet. A level above or below is a body's height
 * away or more (the Lower Waistworks' corridors 64 apart); a stair's or a slope's rise between two trail points is
 * far less. */
static int same_level(const edict_t *e,int dz) {
    int level=(int)(e->v.maxs[2]-e->v.mins[2]);
    if(level<24)level=24;
    return dz<level && dz>-level;
}
static void trail_note(aw_follow_t *f,const int at[3]) {
    aw_follow_point_t *t;
    if(f->trail_noted && AW_PathLength(at[0]-f->trail_last.x,at[1]-f->trail_last.y)<AW_FOLLOW_TRAIL_GAP &&
       abs(at[2]-f->trail_last.z)<AW_FOLLOW_TRAIL_GAP/2)return;
    if(f->trail_n==AW_FOLLOW_TRAIL){f->trail_at=(unsigned char)((f->trail_at+1)%AW_FOLLOW_TRAIL);f->trail_n--;}
    t=&f->trail[(f->trail_at+f->trail_n)%AW_FOLLOW_TRAIL];
    t->x=at[0];t->y=at[1];t->z=at[2];f->trail_last=*t;f->trail_n++;f->trail_noted=1;
}
/* Where to walk this think (*SUB): the followed actor itself while its way is clear (one sweep of the box, raised a
 * step, MOVE_NORMAL with the player passed: a person in the way counts, as the trail goes round them), and the trail
 * is dropped; else the oldest trail point not yet reached (a point is reached within TRAIL_REACH, or passed when the
 * follower, within two of the trail's gaps of it, is as near the next one as it is); else the actor itself (the
 * search finds a way). */
static int way_to(aw_follow_t *f,edict_t *e,const int self[3],const int goal[3],int sub[3]) {
    int dz=goal[2]-self[2],d;aw_follow_point_t *t,*n;
    sub[0]=goal[0];sub[1]=goal[1];sub[2]=goal[2];
    if(same_level(e,dz) && sweep(e,goal[0]-self[0],goal[1]-self[1])){f->trail_n=0;return 1;}
    while(f->trail_n){
        t=&f->trail[f->trail_at];n=f->trail_n>1?&f->trail[(f->trail_at+1)%AW_FOLLOW_TRAIL]:NULL;
        d=AW_PathLength(t->x-self[0],t->y-self[1]);
        if(!same_level(e,t->z-self[2]) || (d>TRAIL_REACH && (!n || d>2*AW_FOLLOW_TRAIL_GAP ||
           AW_PathLength(n->x-self[0],n->y-self[1])>AW_PathLength(n->x-t->x,n->y-t->y)))){
            sub[0]=t->x;sub[1]=t->y;sub[2]=t->z;return 0;
        }
        f->trail_at=(unsigned char)((f->trail_at+1)%AW_FOLLOW_TRAIL);f->trail_n--;
    }
    return 0;
}
/* Off the straight way, the follower keeps to the level of where it is going (the trail point, or the followed actor
 * when no trail is left): a step that takes its feet more than a stair's step (AW_PATH_STEP) from that height, and
 * farther from it than before, is taken back. The trail carries the followed actor's own stairs and slopes, so a
 * follower still goes up and down wherever it went; what it no longer does is take a stair the actor never took
 * because the stair led nearer it on the map (the Lower Waistworks' stairs beside the walkway, down to the corridor
 * under the player's), which OpenMW's path on the navigation mesh never does either. */
static int leaves_level(float from,float to,int level) {
    int a=abs((int)floor(from)-level),b=abs((int)floor(to)-level);
    return b>AW_PATH_STEP && b>a;
}
/* OpenMW obstacle.cpp ObstacleCheck::update (142-216) and takeEvasiveAction (218-222), on the follow's destination
 * this think: no nearer it by half the step (distanceSameSpot 0.5 x the speed x the time) for durationSameSpot (1.5 s)
 * is stuck, and the actor evades for durationToEvade (1 s) in the next of its evadeDirections (right and forward,
 * right, right and back, back, left and back, left, left and forward), as turns of the heading to the destination.
 * obstacle.cpp computes the next direction (196-205) but never keeps it, so OpenMW evades left and forward every
 * time; here the next one is kept, as written there. The evade's step slides along what it meets, as OpenMW's
 * movement does (the walk's own slide, no traces of its own); a step that gets nowhere takes the next direction at
 * once (AW_FollowThink), and an evade ends after OB_EVADE_REACH units as well as after its second. The time stands
 * still while the search's flood fill looks for a route (the follower stands then); a route walked without getting
 * nearer is evaded like any other way. 1: walk *HEADING this think (an evade); 0: the search walks. */
#define OB_SAME_SPOT 2          /* distanceSameSpot 0.5: the step over 2 */
#define OB_STUCK 1.5f           /* durationSameSpot */
#define OB_EVADE 1.0f           /* durationToEvade */
#define OB_LOOK 32              /* the trail points this near are passed when an evade starts */
#define OB_EVADE_REACH 32       /* an evade ends this far from where it began: OpenMW's second at a walk */
enum {OB_INITIAL,OB_NORM,OB_CHECK,OB_EVADING};
static const signed char evade_turn[7]={-4,-8,-12,16,12,8,4};      /* the fan counts anticlockwise: a quarter turn 8 */
static const char *const evade_words[7]={"to the right and forward","to the right","to the right and back","back",
    "to the left and back","to the left","to the left and forward"};
static int obstacle(aw_follow_t *f,edict_t *e,const aw_follow_rules_t *r,const int self[3],const int sub[3],int gap,
                    int step,float dt,int *heading) {
    int d=AW_PathLength(sub[0]-self[0],sub[1]-self[1]),same=step/OB_SAME_SPOT,moved,h;
    if(f->path.mode==AW_PATH_FLOOD && f->obstacle!=OB_EVADING)return 0;    /* the fill stands while it looks: no time */
    if(same<1)same=1;
    if(f->obstacle!=OB_EVADING){
        if(f->obstacle==OB_INITIAL){
            f->obstacle=OB_NORM;f->obstacle_time=0;f->obstacle_initial=d;
            f->obstacle_prev[0]=self[0];f->obstacle_prev[1]=self[1];f->obstacle_dest[0]=sub[0];f->obstacle_dest[1]=sub[1];
            return 0;
        }
        if(f->obstacle_dest[0]!=sub[0] || f->obstacle_dest[1]!=sub[1]){
            f->obstacle_initial=AW_PathLength(sub[0]-f->obstacle_prev[0],sub[1]-f->obstacle_prev[1]);
            f->obstacle_dest[0]=sub[0];f->obstacle_dest[1]=sub[1];
        }
        moved=AW_PathLength(sub[0]-f->obstacle_prev[0],sub[1]-f->obstacle_prev[1])-d;
        f->obstacle_prev[0]=self[0];f->obstacle_prev[1]=self[1];
        if(moved>=same && f->obstacle_initial-d>=same){f->obstacle=OB_NORM;f->obstacle_time=0;return 0;}
        if(f->obstacle==OB_NORM){f->obstacle=OB_CHECK;f->obstacle_time=dt;f->obstacle_initial=d;return 0;}
        f->obstacle_time+=dt;
        if(f->obstacle_time<OB_STUCK)return 0;
        /* stuck: evade, and the trail points within the box's look of it are passed (the next lies past the one in
         * the way) */
        f->obstacle=OB_EVADING;f->obstacle_time=0;f->evade_dir=(unsigned char)((f->evade_dir+1)%7);
        f->obstacle_prev[0]=self[0];f->obstacle_prev[1]=self[1];               /* where the evade starts */
        if(f->evades<255)f->evades++;
        while(f->trail_n && AW_PathLength(f->trail[f->trail_at].x-self[0],f->trail[f->trail_at].y-self[1])<=OB_LOOK){
            f->trail_at=(unsigned char)((f->trail_at+1)%AW_FOLLOW_TRAIL);f->trail_n--;
        }
        Con_Printf("%s evades (no nearer for a second and a half, evade %d): %s; at %ld %ld %ld, %d away, its search "
                   "%s\n",r->name,f->evades,evade_words[f->evade_dir],(long)floor(e->v.origin[0]),
                   (long)floor(e->v.origin[1]),(long)floor(e->v.origin[2]),gap,search_words(f->path.mode));
        f->said_at=(float)sv.time;
    }else{
        f->obstacle_time+=dt;
        /* tried to evade (its second, or the box's look away from where it began: OpenMW's second at a walk is about
         * that far): assume all is well, and walk on from here */
        if(f->obstacle_time>=OB_EVADE ||
           AW_PathLength(self[0]-f->obstacle_prev[0],self[1]-f->obstacle_prev[1])>=OB_EVADE_REACH){
            f->obstacle=OB_NORM;f->obstacle_time=0;f->obstacle_prev[0]=self[0];f->obstacle_prev[1]=self[1];
            AW_PathResume(&f->path,self[0],self[1]);
            return 0;
        }
    }
    h=AW_PathHeading(sub[0]-self[0],sub[1]-self[1]);
    *heading=(h+evade_turn[f->evade_dir]+AW_PATH_FAN)&(AW_PATH_FAN-1);
    return 1;
}
/* aw_follow.h: the one follow think (the companion's, ESCORT-FOLLOW-63). TARGET: the followed actor (its speed for
 * the speed rule, the placement near it), NULL for a point. */
int AW_FollowThink(aw_follow_t *f,edict_t *e,edict_t *p,const float goal_at[3],const aw_follow_rules_t *r,float dt) {
    int self[3],goal[3],sub[3],dx,dy,dz,gap,step,heading,moved=0,speed,near=r->distance,far,far_now,routing,go,straight,
        evading;
    unsigned long before;aw_path_io_t io;
    if(near<1)near=1;
    far=3*near>FAR_TELEPORT?3*near:FAR_TELEPORT;
    feet(e,self);
    goal[0]=(int)floor(goal_at[0]);goal[1]=(int)floor(goal_at[1]);goal[2]=(int)floor(goal_at[2]);
    dx=goal[0]-self[0];dy=goal[1]-self[1];dz=goal[2]-self[2];
    gap=AW_PathLength(dx,dy);
    if(p)trail_note(f,goal);                    /* where the followed actor walks (FOLLOWER-FALLS-BEHIND-ON-WALK-74) */
    if(f->teleport && p){teleport_step(f,e,p,r);return 0;}
    if(f->cooldown)f->cooldown--;
    far_now=gap>far || dz>448 || dz<-448;
    /* Same detectors for every kind; the response is the kind's policy. The no-progress one waits while the search's
     * flood fill or its route runs (a retry there threw the route away). */
    routing=f->path.mode==AW_PATH_FLOOD || f->path.mode==AW_PATH_WALK;
    if(!f->cooldown && !f->flee && (far_now || f->heavy>=2 || (f->stuck>=STUCK_THINKS && !routing)) &&
       stuck_response(f,e,p,far_now,gap,r))
        return 0;
    if(f->flee){
        /* Flee: walk away from the target and keep distance; chase again after it. */
        f->flee--;goal[0]=self[0]-dx;goal[1]=self[1]-dy;
        if(!f->flee)AW_PathReset(&f->path,self[0],self[1]);
        gap=near+AW_PathLength(dx,dy);   /* never "close enough" while fleeing */
    }else if(gap<=(f->near?near+near/4:near) && dz<24 && dz>-24){
        /* Early out: close enough (resume a quarter beyond), no traces at all. */
        if(!f->near){AW_PathIdle(&f->path,self[0],self[1]);f->near=1;}
        f->anchor[0]=self[0];f->anchor[1]=self[1];f->stuck=0;f->last_policy=255;f->obstacle=OB_INITIAL;f->evades=0;
        f->trail_n=0;f->trail_noted=0;  /* caught up: the trail starts again where the followed actor walks from */
        animate(f,e,0,dt);return 1;
    }
    f->near=0;
    /* The target's horizontal speed, read once per think (no square root). */
    if(r->mimic==AW_FOLLOW_SPEED_AIFOLLOW){
        /* OpenMW AiFollow's run flag (aifollow.cpp 217-228; FOLLOWER-FALLS-BEHIND-ON-WALK-74): feet to feet in 3D, kept
         * in the dead zone, at our walk and run speeds */
        f->run=(unsigned char)AW_PathFollowRun(f->run,dx,dy,dz);
        speed=AW_PathSpeedRun(f->run,gap,near);
    }else speed=AW_PathSpeed(r->mimic && p,p?AW_PathLength((int)p->v.velocity[0],(int)p->v.velocity[1]):0,gap,near);
    step=(int)(speed*dt);
    if(step>gap-near)step=gap-near;     /* stop at the distance: no overshoot */
    if(step<1)step=1;
    io.context=e;io.sweep=sweep;io.cell=cell;
    pass_player(1);
    /* FOLLOWER-FALLS-BEHIND-ON-WALK-74: the way this think (straight, or the followed actor's trail), OpenMW's
     * obstacle check and evade on it, else the search toward it */
    if(p && !f->flee)straight=way_to(f,e,self,goal,sub);
    else{sub[0]=goal[0];sub[1]=goal[1];sub[2]=goal[2];straight=1;}
    evading=f->flee?0:obstacle(f,e,r,self,sub,gap,step,dt,&heading);
    go=evading?1:AW_PathThink(&f->path,&io,self,sub,step,&heading);
    if(go){
        vec3_t move;
        move[0]=aw_path_fan[heading][0]*step/(float)AW_PATH_FAN_RADIUS;
        move[1]=aw_path_fan[heading][1]*step/(float)AW_PATH_FAN_RADIUS;move[2]=0;
        /* The player's walk runs Quake's unstick search (SV_CheckStuck, up to
         * 164 position tests) when the box starts in solid. Never pay that
         * every think: after two such steps in a row no step is taken until
         * the kind's stuck response has run (placement, retry or flee). */
        if(f->heavy<2){
            vec3_t was,was_old;float was_flags=e->v.flags;int was_ground=e->v.groundentity;
            VectorCopy(e->v.origin,was);VectorCopy(e->v.oldorigin,was_old);
            before=aw_sv_move_calls;
            moved=AW_ActorStep(e,move,host_frametime>0?host_frametime:dt);
            before=aw_sv_move_calls-before;stats.move_traces+=before;
            if(before>HEAVY_STEP){f->heavy++;stats.heavy_steps++;}else f->heavy=0;
            if(moved && !straight && p && !f->flee &&
               leaves_level(was[2]+e->v.mins[2],e->v.origin[2]+e->v.mins[2],sub[2])){   /* the feet, as SUB's */
                /* taken back as a failed step is (aw_walk.c AW_ActorStep's own way back) */
                VectorCopy(was,e->v.origin);VectorCopy(was_old,e->v.oldorigin);e->v.flags=was_flags;
                e->v.groundentity=was_ground;SV_LinkEdict(e,false);moved=0;stats.level_keeps++;
            }
            if(evading && !moved)f->evade_dir=(unsigned char)((f->evade_dir+1)%7);  /* shut that way: the next */
            face(e,heading);
        }
    }
    pass_player(0);
    animate(f,e,moved && dt>0?step/dt:0,dt);
    feet(e,self);
    if(abs(self[0]-f->anchor[0])+abs(self[1]-f->anchor[1])>=48){f->anchor[0]=self[0];f->anchor[1]=self[1];f->stuck=0;}
    else if(f->stuck<65535)f->stuck++;
    return 0;
}
static void think(edict_t *e,edict_t *p,float dt) {
    aw_follow_rules_t r;float at[3];
    r.distance=AW_CompanionDistance();r.kind=companion_kind();r.mimic=AW_CompanionMimic();r.place=1;r.name="Companion";
    at[0]=(float)floor(p->v.origin[0]);at[1]=(float)floor(p->v.origin[1]);at[2]=(float)feet_z(p);
    AW_FollowThink(&c.f,e,p,at,&r,dt);
}

/* SV_Physics, after the entities: the follower's think on Quake's cadence. */
void AW_CompanionPhysics(void) {
    edict_t *p;double t0;float dt,interval;
    if(!c.e)return;
    if(!alive() || !(p=player()))return;
    if(sv.time<c.next_think)return;
    interval=think_interval.value;if(interval<.05f)interval=.05f;if(interval>.2f)interval=.2f;
    dt=(float)(sv.time-c.last_think);if(dt>.3f)dt=.3f;if(dt<0)dt=interval;
    c.last_think=(float)sv.time;c.next_think=(float)sv.time+interval;
    {
        unsigned long moves=aw_sv_move_calls,search=aw_path_stats.traces;int mode=c.f.path.mode,tele=c.f.teleport;
        t0=Sys_FloatTime();
        think(c.e,p,dt);
        t0=Sys_FloatTime()-t0;stats.thinks++;stats.think_seconds+=t0;
        /* A slow think says what it did: the search is capped, the step is the player's walk. */
        if(t0>.02){
            stats.slow_thinks++;
            if(t0>stats.think_max)Con_Printf("Companion think %.1f ms: %s, %lu traces (%lu search); %s policy: %s\n",t0*1000,
                tele||c.f.teleport?"placement":c.f.near?"standing":mode==AW_PATH_PING?"ping":mode==AW_PATH_FLOOD?"flood":"walk",
                aw_sv_move_calls-moves,aw_path_stats.traces-search,AW_PathKindName(companion_kind()),
                c.f.last_policy<AW_STUCK_RESPONSES?AW_PathStuckName(c.f.last_policy):"none");
        }
        if(t0>stats.think_max)stats.think_max=t0;
    }
}

/* ---- spawn, pick, release ---- */
static void reset_stats(void) {
    memset(&stats,0,sizeof(stats));memset(&aw_path_stats,0,sizeof(aw_path_stats));stats.started=sv.time;
}
/* aw_follow.h: a fresh follower state at E's place */
void AW_FollowStart(aw_follow_t *f,edict_t *e) {
    int i=(int)e->v.modelindex,n=i>0 && i<MAX_MODELS && sv.models[i]?sv.models[i]->numframes:0;
    memset(f,0,sizeof(*f));f->last_policy=255;f->play.group=255;
    f->evade_dir=6;f->said_at=-1e9f;   /* obstacle.cpp's constructor: the last direction, so the first evade is the first */
    f->walk_frames=n>=21;f->idle_frames=n>=8;
    AW_PathReset(&f->path,(int)floor(e->v.origin[0]),(int)floor(e->v.origin[1]));
    f->anchor[0]=(int)floor(e->v.origin[0]);f->anchor[1]=(int)floor(e->v.origin[1]);
}
static void follow(edict_t *e) {
    c.e=e;c.next_think=c.last_think=(float)sv.time;
    AW_AnimMover(e,1);              /* the full-kit model while it follows (aw_anim.c) */
    AW_FollowStart(&c.f,e);
}
/* A resident actor to copy: the nearest with walk frames, else the nearest. */
static edict_t *model_source(edict_t *p) {
    edict_t *e,*best=NULL;int i,walk,best_walk=0;float d,best_d=1e30f;vec3_t delta;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !e->v.modelindex || strcmp(pr_strings+e->v.classname,"aw_npc"))continue;
        walk=(int)e->v.modelindex<MAX_MODELS && sv.models[(int)e->v.modelindex] && sv.models[(int)e->v.modelindex]->numframes>=21;
        if(!walk)walk=AW_AnimOf(e)->mover[0]!=0;     /* a standing kit model with a mover walks too (aw_anim.c) */
        VectorSubtract(e->v.origin,p->v.origin,delta);d=DotProduct(delta,delta);
        if(walk>best_walk || (walk==best_walk && d<best_d)){best=e;best_d=d;best_walk=walk;}
    }
    return best;
}
/* A copy of a resident actor: its model, frames and its box (set by the
 * QuakeC setsize), so the scene needs nothing precached for it. */
static int spawn_test(edict_t *p) {
    edict_t *e,*src=model_source(p);vec3_t spot;int k;
    if(!src){Con_Printf("Test companion: no resident actor in this scene to copy.\n");c.wanted=0;return 0;}
    e=ED_Alloc();memcpy(&e->v,&src->v,progs->entityfields*4);
    e->v.classname=companion_class-pr_strings;e->v.netname=companion_name-pr_strings;
    e->v.solid=SOLID_NOT;e->v.movetype=MOVETYPE_NONE;e->v.think=e->v.touch=0;e->v.nextthink=0;
    set_field(e,"aw_ref",0);set_field(e,"aw_intro_role",0);set_field(e,"aw_hello_distance",0);set_field(e,"aw_moving",0);
    e->v.angles[1]=p->v.angles[1];c.kind=1;
    for(k=0;k<8 && !candidate(e,p,k,spot);k++);
    follow(e);
    if(k<8)put(&c.f,e,spot);else put_at_player(&c.f,e,p);
    Con_Printf("Test companion: a copy of %s, %s.\n",pr_strings+src->v.netname,
        AW_AnimMoving(e)?"wearing its mover model":c.f.walk_frames?"walk frames":"no walk frames (idle pose)");
    return 1;
}
static void release(int quiet) {
    edict_t *e=c.e;
    if(!alive()){c.kind=0;return;}
    AW_AnimMover(e,0);              /* back to the standing model; the mover's memory is freed */
    if(c.kind==1){ED_Free(e);if(!quiet)Con_Printf("Test companion removed.\n");}
    else if(c.kind==2){
        VectorCopy(c.home,e->v.origin);VectorCopy(c.home,e->v.oldorigin);VectorCopy(c.home_angles,e->v.angles);
        e->v.solid=c.home_solid;e->v.think=c.home_think;e->v.nextthink=c.home_nextthink>0?(float)sv.time+.1f:0;
        e->v.frame=c.home_frame;e->v.flags=c.home_flags;set_field(e,"aw_moving",0);SV_LinkEdict(e,false);
        if(!quiet)Con_Printf("%s returns home.\n",pr_strings+e->v.netname);
    }
    c.e=NULL;c.kind=0;
}
static void pick_npc(edict_t *e) {
    if(c.e==e)return;
    release(1);c.wanted=0;
    VectorCopy(e->v.origin,c.home);VectorCopy(e->v.angles,c.home_angles);
    c.home_solid=e->v.solid;c.home_think=e->v.think;c.home_nextthink=e->v.nextthink;
    c.home_frame=e->v.frame;c.home_flags=e->v.flags;
    e->v.solid=SOLID_NOT;e->v.nextthink=0;SV_LinkEdict(e,false);   /* its QuakeC idle stops */
    c.kind=2;follow(e);reset_stats();stats.picks++;
    AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("Companion: %s follows you (dbg companion off sends it home).\n",pr_strings+e->v.netname);
}

/* Saves: a picked NPC is written at its home spot. */
int AW_CompanionHome(edict_t *e,vec3_t origin,vec3_t angles) {
    if(!e || c.kind!=2 || c.e!=e || !alive())return 0;
    VectorCopy(c.home,origin);VectorCopy(c.home_angles,angles);return 1;
}
/* Quake's own save (host_cmd.c): swap the picked NPC's home state in while
 * the edicts are written; the spawned companion is written as a free slot. */
void AW_CompanionSaveSwap(int begin) {
    static vec3_t origin,angles;static float solid,nextthink;static func_t think_function;edict_t *e=c.e;
    if(c.kind!=2 || !alive())return;
    if(begin){
        VectorCopy(e->v.origin,origin);VectorCopy(e->v.angles,angles);solid=e->v.solid;nextthink=e->v.nextthink;think_function=e->v.think;
        VectorCopy(c.home,e->v.origin);VectorCopy(c.home_angles,e->v.angles);e->v.solid=c.home_solid;
        e->v.think=c.home_think;e->v.nextthink=c.home_nextthink;
    }else{
        VectorCopy(origin,e->v.origin);VectorCopy(angles,e->v.angles);e->v.solid=solid;e->v.nextthink=nextthink;e->v.think=think_function;
    }
}
int AW_CompanionSkipSave(edict_t *e) {return e && c.kind==1 && c.e==e && alive();}

/* aw_scene.c, after a scene spawned: the old edicts are gone. */
void AW_CompanionSceneSpawn(edict_t *p) {
    int was=c.kind;
    c.e=NULL;c.kind=0;pick.on=0;pick.target=NULL;
    if(was==2)Con_Printf("The picked companion stayed in the previous scene.\n");
    if(c.wanted && p){spawn_test(p);stats.respawns++;Con_Printf("Test companion rejoined you in %s.\n",sv.name);}
}

/* ---- dbg pickcompanion: red crosshair on a pickable NPC, attack picks ---- */
static edict_t *pick_target(void) {
    edict_t *p=player();
    if(!pick.on || !p || key_dest!=key_game || AW_PlayerDead())return NULL;   /* dead: no target */
    if(pick.frame!=host_framecount){
        pick.frame=host_framecount;pick.target=AW_NPCTargetReach(p,cl.viewangles,PICK_REACH);
        if(pick.target && pick.target==c.e)pick.target=NULL;
        if(pick.kill && pick.target && AW_ActorIsDead(pick.target))pick.target=NULL;   /* a body is not killed twice */
        /* dbg despawn: a model-only placeholder of dbg spawn is no NPC to the aim; the thing the view's ray hits */
        if(pick.despawn && !pick.target && aw_companion_placeholder){
            vec3_t eye,end,f,r,u;trace_t tr;
            VectorAdd(p->v.origin,p->v.view_ofs,eye);AngleVectors(cl.viewangles,f,r,u);VectorMA(eye,PICK_REACH,f,end);
            tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
            if(tr.ent && !tr.ent->free && aw_companion_placeholder(tr.ent))pick.target=tr.ent;
        }
    }
    return pick.target;
}
/* A click in pick mode: dbg companion pick makes the actor follow, dbg kill (DBG-KILL-60) kills it through the same call
 * as "chim actors kill" (AW_CombatTestEngage dead: it lies down, is not solid, its death is on the change list at once). */
static void pick_act(edict_t *e) {
    int can=0;
    /* dbg despawn (DBG-SPAWN-MENU-67): the aimed one goes (aw_mwhost.c: a spawned one for good, a game actor until its
     * place loads again) */
    if(pick.despawn){
        AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
        if(aw_companion_despawn)aw_companion_despawn(e);
        pick.target=NULL;pick.frame=-1;
        return;
    }
    if(!pick.kill){pick_npc(e);return;}
    /* dbg kill crime (CRIME-59): canCommitCrimeAgainst before the blow, then actorKilled (the murder when it is one) */
    if(pick.crime)can=AW_CrimeCanCommit(e);
    if(AW_CombatTestEngage(e,1)){
        eval_t *r=GetEdictFieldValue(e,"aw_ref");
        AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: dbg kill */
        Con_Printf("dbg kill: %s (ref %.0f) is dead\n",e->v.netname?pr_strings+e->v.netname:"?",r?r->_float:0.0f);
        if(pick.crime)Con_Printf("dbg kill crime: %s\n",AW_CrimeKilled(e,can)?"a murder (aw_placed crime shows it)":
                                 "no crime (not an NPC, or it was fair to kill)");
    }else Con_Printf("dbg kill: %s has no combat sheet and cannot be killed\n",e->v.netname?pr_strings+e->v.netname:"?");
}
/* view.c: 0 = not picking (normal crosshair rule), 1 = picking, no target
 * (white crosshair, even if the crosshair is off), 2 = red: click picks. */
static void pick_escape(void) {if(pick.on && key_dest==key_menu){pick.on=0;pick.kill=0;pick.despawn=0;Con_Printf("Pick mode off.\n");}}
int AW_CompanionCrosshair(int x,int y) {
    static int red=-1;int i;long best=0x7fffffff,d,r,g,b;
    pick_escape();
    if(!pick.on)return 0;
    if(!pick_target())return 1;
    if(red<0)for(red=0,i=0;i<256 && host_basepal;i++){
        r=host_basepal[i*3]-255;g=host_basepal[i*3+1];b=host_basepal[i*3+2];
        d=r*r+g*g+b*b;if(d<best){best=d;red=i;}
    }
    Draw_Fill(x,y+3,8,2,red);Draw_Fill(x+3,y,2,8,red);   /* a red '+' */
    return 2;
}
/* cl_input.c: the attack button while picking picks instead of punching. */
int AW_CompanionButtons(int bits) {
    static int held;edict_t *t;
    pick_escape();
    if(!pick.on){held=bits&1;return bits;}
    if((bits&1) && !held){
        t=pick_target();
        if(t)pick_act(t);else Con_Printf("Pick: no NPC under the crosshair.\n");
    }
    held=bits&1;return bits&~1;
}
int AW_CompanionPickMode(void) {return pick.on;}
/* The right mouse button (+aw_alt) while picking: pick the NPC under the crosshair.
 * Returns 1 when pick mode handled the press. */
int AW_CompanionPickAim(void) {
    edict_t *t;
    pick_escape();
    if(!pick.on)return 0;
    if(pick.kill || pick.despawn){pick.on=0;pick.kill=0;pick.despawn=0;Con_Printf("Pick mode off.\n");return 1;}   /* dbg kill, dbg despawn: the right button leaves */
    t=pick_target();
    if(t)pick_act(t);else Con_Printf("Pick: no NPC under the crosshair.\n");
    return 1;
}

/* ---- commands ---- */
static void report(void) {
    double span=sv.time-stats.started;unsigned long thinks=stats.thinks;
    if(span<.001)span=.001;
    if(!alive())Con_Printf("Companion off.\n");
    else {
        int self[3],goal[3];edict_t *p=player();
        static const char *modes[]={"follow","ping","detour","flood","walk route","lost"};
        feet(c.e,self);if(p)feet(p,goal);else VectorCopy(self,goal);
        Con_Printf("Companion %s: %s, %s, %ld units away\n",c.kind==1?"(test)":"(picked)",pr_strings+c.e->v.netname,
            c.f.teleport?"teleporting":c.f.near?"standing":modes[c.f.path.mode<6?c.f.path.mode:0],
            (long)AW_PathLength(goal[0]-self[0],goal[1]-self[1]));
    }
    Con_Printf("thinks %lu (%.1f/s) stuck %lu pings %lu (%lu traces) detours %lu\n",thinks,thinks/span,
        aw_path_stats.stuck,aw_path_stats.pings,aw_path_stats.ping_traces,aw_path_stats.detours);
    Con_Printf("floods %lu (%lu cells) routes %lu lost %lu; placed: far %lu, stuck %lu; respawns %lu\n",
        aw_path_stats.floods,aw_path_stats.flood_cells,aw_path_stats.routes,aw_path_stats.lost,
        stats.teleports_far,stats.teleports_stuck,stats.respawns);
    Con_Printf("traces/s search %.2f move %.1f; ms/think avg %.3f max %.3f; over 20 ms %lu; unstick steps %lu\n",aw_path_stats.traces/span,
        stats.move_traces/span,thinks?stats.think_seconds*1000/thinks:0.0,stats.think_max*1000,stats.slow_thinks,stats.heavy_steps);
    Con_Printf("kind %s (stuck method %ld%s): waits for unseen %lu, retries %lu, flees %lu\n",
        AW_PathKindName(companion_kind()),(long)AW_StuckMethod(companion_kind()),companion_combat.value?", in combat":"",
        stats.wait_unseen,stats.retries,stats.flees);
    Con_Printf("distance %ld, mimic %s; bytes: path %ld, companion %ld, scratch %ld; no allocation\n",(long)AW_CompanionDistance(),AW_CompanionMimic()?"on":"off",(long)sizeof(aw_path_t),
        (long)sizeof(c),(long)AW_PathScratchBytes());
}
/* on/off, true/false, 1/0: 1 or 0; -1 for anything else. */
int AW_CompanionToggleWord(char *a) {
    if(!Q_strcasecmp(a,"on") || !Q_strcasecmp(a,"true") || !strcmp(a,"1"))return 1;
    if(!Q_strcasecmp(a,"off") || !Q_strcasecmp(a,"false") || !strcmp(a,"0"))return 0;
    return -1;
}
static int start_test(void) {
    edict_t *p=player();
    if(!p || cls.state!=ca_connected){Con_Printf("AmiWind: start the local scene first.\n");return 0;}
    if(alive() && c.kind==1){Con_Printf("Test companion already on.\n");return 0;}
    /* SAVE-ANCESTRY-75: the debug-use mark */
    release(0);reset_stats();c.wanted=1;AW_DebugUse(AW_DEBUG_USE_WORLD);return spawn_test(p);
}
static void stop(void) {
    c.wanted=0;pick.on=0;
    if(!alive())Con_Printf("Companion already off.\n");else release(0);
}
static void toggle_pick(void) {
    if(!player() || cls.state!=ca_connected){Con_Printf("AmiWind: start the local scene first.\n");return;}
    pick.on=!pick.on;pick.kill=0;pick.despawn=0;pick.frame=-1;pick.target=NULL;
    Con_Printf(pick.on?"Pick mode: aim at an NPC (red crosshair) and attack or right-click to pick; dbg companion pick or Escape leaves.\n":
        "Pick mode off.\n");
}
/* dbg kill toggles the kill pick ("chim actors killpick", aw_console.c routes it; no command of its own: the resident
 * registry budget); dbg kill REF is "chim actors kill REF". */
void AW_CompanionKillMode(void) {
    if(!player() || cls.state!=ca_connected){Con_Printf("AmiWind: start the local scene first.\n");return;}
    if(pick.on && pick.kill){pick.on=0;pick.kill=0;pick.crime=0;Con_Printf("Pick mode off.\n");return;}
    pick.on=1;pick.kill=1;pick.crime=0;pick.despawn=0;pick.frame=-1;pick.target=NULL;
    Con_Printf("Kill mode: aim at an NPC or creature (red crosshair) and attack to kill it; dbg kill, a right click or Escape leaves.\n");
}
/* dbg despawn (DBG-SPAWN-MENU-67): the same pick, the attack (left button) removes the aimed NPC, creature or dbg spawn
 * placeholder; dbg despawn again, a right click or Escape leaves */
void AW_CompanionDespawnMode(void) {
    if(!player() || cls.state!=ca_connected){Con_Printf("AmiWind: start the local scene first.\n");return;}
    if(pick.on && pick.despawn){pick.on=0;pick.despawn=0;Con_Printf("Pick mode off.\n");return;}
    pick.on=1;pick.despawn=1;pick.kill=0;pick.crime=0;pick.frame=-1;pick.target=NULL;
    Con_Printf("Despawn mode: aim at an NPC or creature (red crosshair) and left-click to remove it; dbg despawn, a right click or Escape leaves.\n");
}
/* dbg kill crime (CRIME-59): the kill pick, each kill counted as the player's by the crime rules (a witnessed murder:
 * the bounty, the message, the reactions; an attacker or a creature: no crime) */
void AW_CompanionKillCrime(void) {
    AW_CompanionKillMode();
    if(pick.on && pick.kill){pick.crime=1;Con_Printf("Kill mode counts as the player's crime (dbg kill crime).\n");}
}
static void distance(void) {
    float v;
    if(Cmd_Argc()==2){Con_Printf("Companion follow distance %ld (%ld..%ld game units).\n",(long)AW_CompanionDistance(),(long)DISTANCE_MIN,(long)DISTANCE_MAX);return;}
    v=Q_atof(Cmd_Argv(2));
    if(!(v>0)){Con_Printf("Usage: dbg companion distance [%ld..%ld]\n",(long)DISTANCE_MIN,(long)DISTANCE_MAX);return;}
    Cvar_SetValue(follow_distance.name,v<DISTANCE_MIN?DISTANCE_MIN:v>DISTANCE_MAX?DISTANCE_MAX:v);
    Con_Printf("Companion follow distance %ld.\n",(long)AW_CompanionDistance());
}
static void mimic(void) {
    int on;
    if(Cmd_Argc()==3){Con_Printf("Companion mimic speed %s.\n",AW_CompanionMimic()?"on":"off");return;}
    if((on=AW_CompanionToggleWord(Cmd_Argv(3)))<0){Con_Printf("Usage: dbg companion mimic speed [on/off, true/false or 1/0]\n");return;}
    Cvar_SetValue(mimic_speed.name,(float)on);
    Con_Printf("Companion mimic speed %s.\n",on?"on":"off");
}
static void kind(void) {
    static const char *const words[AW_ACTOR_KINDS]={"follower","summon","hostile"};int k;
    if(Cmd_Argc()==3){
        for(k=0;k<AW_ACTOR_KINDS;k++)if(!Q_strcasecmp(Cmd_Argv(2),(char *)words[k]) || (k==0 && !Q_strcasecmp(Cmd_Argv(2),"escort")))break;
        if(k==AW_ACTOR_KINDS){Con_Printf("Usage: dbg companion kind [follower/escort/summon/hostile]\n");return;}
        Cvar_SetValue(kind_setting.name,(float)k);c.f.last_policy=255;
    }
    Con_Printf("Companion kind %s, stuck method %ld (aw_stuck_%s).\n",AW_PathKindName(companion_kind()),
        (long)AW_StuckMethod(companion_kind()),AW_PathKindName(companion_kind()));
}
static void combat(void) {
    int on;
    if(Cmd_Argc()==3){
        if((on=AW_CompanionToggleWord(Cmd_Argv(2)))<0){Con_Printf("Usage: dbg companion combat [on/off]\n");return;}
        Cvar_SetValue(companion_combat.name,(float)on);
    }
    Con_Printf("Companion in combat: %s (a summon in combat never warps).\n",companion_combat.value?"yes":"no");
}
/* dbg companion [pick/choose/test/off/distance N/mimic speed on|off/kind K/combat on|off]; no argument: status. */
static void companion(void) {
    char *a=Cmd_Argv(1);int n=Cmd_Argc();
    if(n==1)report();
    else if(n==2 && (!Q_strcasecmp(a,"pick") || !Q_strcasecmp(a,"choose")))toggle_pick();
    else if(n==2 && !Q_strcasecmp(a,"test"))start_test();
    else if(n==2 && !Q_strcasecmp(a,"off"))stop();
    else if(n<=3 && !Q_strcasecmp(a,"distance"))distance();
    else if(n>=3 && n<=4 && !Q_strcasecmp(a,"mimic") && !Q_strcasecmp(Cmd_Argv(2),"speed"))mimic();
    else if(n<=3 && !Q_strcasecmp(a,"kind"))kind();
    else if(n<=3 && !Q_strcasecmp(a,"combat"))combat();
    else Con_Printf("Usage: dbg companion [pick/choose/test/off/distance N/mimic speed on|off/kind follower|summon|hostile/combat on|off]\n");
}
/* Aliases: dbg companiontest on/off, dbg pickcompanion, dbg choosecompanion. */
static void companiontest(void) {
    int on=Cmd_Argc()==2?AW_CompanionToggleWord(Cmd_Argv(1)):-1;
    if(Cmd_Argc()==1)report();
    else if(on==1)start_test();
    else if(on==0)stop();
    else Con_Printf("Usage: dbg companiontest [on/off]\n");
}
static void pickcompanion(void) {toggle_pick();}
void AW_CompanionInit(void) {
    Cvar_RegisterVariable(&think_interval);Cvar_RegisterVariable(&follow_distance);Cvar_RegisterVariable(&mimic_speed);
    Cvar_RegisterVariable(&kind_setting);Cvar_RegisterVariable(&companion_combat);
    Cvar_RegisterVariable(&stuck_follower);Cvar_RegisterVariable(&stuck_summon);Cvar_RegisterVariable(&stuck_hostile);
    Cmd_AddCommand("aw_companion",companion);
    aw_companion_crosshair=AW_CompanionCrosshair;aw_companion_buttons=AW_CompanionButtons;
    aw_companion_scene=AW_CompanionSceneSpawn;aw_companion_home=AW_CompanionHome;
    Cmd_AddCommand("aw_companiontest",companiontest);
    Cmd_AddCommand("aw_pickcompanion",pickcompanion);
}
