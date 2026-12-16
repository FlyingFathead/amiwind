/* SPDX-License-Identifier: GPL-2.0-or-later
 * Held and falling actors (v0.0.62, SCRIPTED-EVENT-FALLING-MAGE-61; docs/MWSCRIPT_BYTECODE.md "Held actors and falls").
 *
 * The original's falling mage north of Seyda Neen stands on an invisible platform; his journal's script disables the
 * platform and the game's physics drops him (OpenMW 0.51: World::disable takes the platform's collision away, the
 * actor falls under gravity, mwphysics/movementsolver.cpp, and the landing's fall damage kills him,
 * mwmechanics/character.cpp). The same holds for any actor the builder finds standing on an object some script
 * disables (tools/mwscript/events.py, the HELD section of id1/mwscript.awm, one row an actor). Here:
 * - HELD: while the object is in the world the actor stays at its placed position (the builder's row; no ground snap,
 *   aw_scene.c AW_NPCFloor asks aw_fall_held);
 * - FALLING: once the object is disabled (or taken), the actor falls with OpenMW's gravity in physics steps of 1/60 s,
 *   Slowfall on the actor slowing it (aw_move_rules.c AW_MoveFallStep), the drop counted as the fall height (none
 *   while a Slowfall is on), until its hull meets the ground or water. It starts only once something is under it
 *   (the streamed ground may not be collidable yet: COMBAT-CHASE-CHIM-STUCK-46);
 * - LANDED: the fall damage of AW_MoveFallLoss (its Acrobatics, the Jump magnitude and its fatigue from its actor
 *   record) comes off its health, the game's Health Damage sound plays on it; at 0 it dies as by a blow (OnDeath
 *   reads 1, the body is laid down and can be searched).
 * Cost: nothing while the file has no HELD rows; else one look over the edicts every half second for held actors (a
 * float compare each) and per tracked actor a few traces a frame while it falls (at most FALLS at once).
 *
 * DEAD BODIES (v0.0.72, DEAD-BODY-FALLS-72): a dead body falls when the ground it rests on goes, as the original's
 * physics drops a dead actor (OpenMW 0.51 physicssystem.cpp 672-676: a dead actor is an inert body; movementsolver.cpp
 * 430-437: gravity whenever it is not on the ground). Dagoth Ur's second form dies by the end script's SetHealth 0
 * while the bridge collapses; before, a body never moved again once its death had played (aw_combat.c body_rest put it
 * on the ground once). Every half second the map's bodies whose death has played (AW_CombatBodyStill: a fight's body,
 * one laid again, one placed dead; at most BODIES) are looked at:
 * - a body seen the first time keeps how high its root stands over the ground under it (a point trace down within
 *   BODY_REACH map units); one over nothing within the reach falls from where it is;
 * - its ground looked at again: gone within the reach, or more than BODY_DROP lower (AW_MoveBodyFalls), it falls with
 *   OpenMW's gravity in physics steps of 1/60 s (no Slowfall, no damage: it is dead) until the ground under its root is
 *   met (it lies as high over it as it lay before), a liquid's surface or FALL_MAX; then it rests again;
 * - a fall starts only with ground somewhere under it within FALL_MAX (the streamed world), as a released actor's.
 * Cost: a look over the edicts every half second (a class compare each), a point trace a tracked body every half
 * second, a few a frame while one falls; none of it with no body on the map.
 */
#include "quakedef.h"
#include "aw_move.h"
#include "aw_mwvm.h"
#include "aw_effects.h"
#include "aw_actorstate.h"
#include "aw_combat.h"
#include "aw_world.h"
#include "aw_actors.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74 */

extern int (*aw_fall_held)(edict_t *e);          /* aw_scene.c */
int AW_ObjectDisabled(unsigned int reference);    /* aw_mwhost.c */
aw_actor_t *AW_MwscriptActorOf(edict_t *e,int *row);
/* DEAD-BODY-FALLS-72: aw_combat.c and aw_move_rules.c; declared here and there, not in aw_combat.h or aw_move.h (the
 * CHIM world stage keys aw_combat.h) */
int AW_CombatBodyStill(edict_t *e);
int AW_MoveBodyFalls(int ground_now,float at_now,float at_rest,float drop_min);
int AW_GlutLand(edict_t *e,int water);   /* aw_glut.c (LANDING-SOUND-SILENT-70); declared here, as above */

#define FALLS 8
#define SKILL_ACROBATICS 20
#define FALL_MAX 40000.0f        /* original units: no ground met by then (a hole in the streamed world): it lands */
enum {HELD,WAITING,FALLING,LANDED};
static const char *state_names[]={"held","waiting for ground","falling","landed"};
/* the server times of each step (SCRIPTED-EVENTS-FALLING-MAGE-62: the delay between the platform's removal and the
 * fall is measured from these, aw_mwscript_status): tracked, saw the object gone, started falling, landed (0: not yet) */
typedef struct {int edict,state;uint32_t ref,support;float vz,height;double t_tracked,t_gone,t_fall,t_land;} fall_t;
static double last_tracked,last_gone,last_fall,last_land;
static fall_t falls[FALLS];static int nfalls;
static void *map_of;static double next_scan;
static struct {unsigned long scans,tracked,full,fell,landed,water,hurt,killed,no_record,slowed,no_ground;float height,loss;} st;

static int is_actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
static uint32_t ref_of(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>=1 && v->_float<=16777215.0f?(uint32_t)v->_float:0;
}
/* aw_fall_held: an actor of a HELD row whose object is still there */
static int held(edict_t *e){
    uint32_t ref,support;int row;
    if(!AW_MwvmHeldCount() || !is_actor(e) || !(ref=ref_of(e)) || (row=AW_MwvmHeldFind(ref))<0)return 0;
    return AW_MwvmHeld(row,NULL,&support,NULL) && !AW_ObjectDisabled(support);
}
static void scan(void){
    int i,k,row;uint32_t ref,support;float at[3];vec3_t local;edict_t *e;
    st.scans++;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!is_actor(e) || !(ref=ref_of(e)) || (row=AW_MwvmHeldFind(ref))<0)continue;
        for(k=0;k<nfalls && !(falls[k].edict==i && falls[k].ref==ref);k++);
        if(k<nfalls)continue;
        if(nfalls==FALLS){st.full++;continue;}
        if(!AW_MwvmHeld(row,NULL,&support,at))continue;
        memset(&falls[nfalls],0,sizeof(fall_t));
        falls[nfalls].edict=i;falls[nfalls].ref=ref;falls[nfalls].support=support;
        falls[nfalls].t_tracked=last_tracked=sv.time;
        if(AW_CombatSlotState(e,NULL)==2)falls[nfalls].state=LANDED;          /* a body: as it lies */
        else if(!AW_ObjectDisabled(support)){
            /* where the game data puts it: a ground bake of its frame or of the actor table would have moved it */
            falls[nfalls].state=HELD;
            if(AW_SourceToWorld(sv.name,at,local)){VectorCopy(local,e->v.origin);}
            e->v.flags=(float)((int)e->v.flags&~FL_ONGROUND);
            SV_LinkEdict(e,false);
        }else falls[nfalls].state=WAITING;           /* already gone (a load): it falls from where it stands */
        nfalls++;st.tracked++;
    }
}
static void play(edict_t *e,int key,float gain){
    const char *path=AW_CombatSoundPath(key);sfx_t *s;
    if(!path || !*path || !(s=S_PrecacheSound((char *)path)))return;
    S_StartSound(NUM_FOR_EDICT(e),4,s,e->v.origin,gain,1);       /* the body channel, on the actor */
}
static void landed(edict_t *e,fall_t *f,int water){
    aw_actor_t *a;float acrobatics=0,fatigue=1,fatigue_max=1,loss,health;int knockdown=0;
    f->state=LANDED;st.landed++;st.height=f->height;f->t_land=last_land=sv.time;
    e->v.flags=(float)((int)e->v.flags|FL_ONGROUND);
    SV_LinkEdict(e,false);
    /* LANDING-SOUND-SILENT-70: an NPC's landing sound, DefaultLandWater in water, else DefaultLand (OpenMW 0.53
     * character.cpp 2279-2290: NPCs only; a creature's landing is its sound generator's) */
    if(e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_npc"))AW_GlutLand(e,water);
    if(water){st.water++;return;}                     /* OpenMW: no fall damage landing in water */
    if(!(f->height>0) || AW_CombatSlotState(e,NULL)==2)return;
    if(!(a=AW_MwscriptActorOf(e,NULL))){st.no_record++;return;}
    if(a->flags&AWL_DEAD)return;
    acrobatics=(float)(a->skill_base[SKILL_ACROBATICS]+a->skill_mod[SKILL_ACROBATICS]);
    fatigue=a->dyn_cur[2];fatigue_max=a->dyn_base[2];
    loss=AW_MoveFallLoss(f->height,acrobatics,AW_EffectsMagnitude(f->ref,AW_EFFECT_JUMP,AW_EFFECT_NO_ARG),
                         fatigue,fatigue_max,&knockdown);
    st.loss=loss;
    if(!(loss>0))return;
    st.hurt++;
    AW_ActorSheetSync(e);    /* a fight's values are the live ones (aw_actorhealth.c) */
    a->dyn_cur[0]-=loss;health=a->dyn_cur[0];
    play(e,AW_SND_HEALTH,1);
    if(AW_ACTOR_HEALTH_DEAD(health)){     /* under 1 is death (MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66) */
        a->dyn_cur[0]=0;
        /* dies as by a blow: laid down, on the change list, its body searchable (aw_combat.c) */
        if(!AW_CombatSpellHit(e,0,0))AW_CombatTestEngage(e,1);
        play(e,AW_SND_FALL,1);
        AW_ActorKill(a);st.killed++;
    }else AW_CombatSpellHit(e,health,0);
    (void)knockdown;     /* a knockdown outside a fight: not yet (the combat layer's states start in a fight) */
    AW_MwvmStateChanged();
    Con_DPrintf("Fall: %s fell %.0f units, lost %.1f health (%.1f left)\n",e->v.netname?pr_strings+e->v.netname:"an actor",
                f->height,loss,health>0?health:0);
}
static void step(edict_t *e,fall_t *f,float dt){
    float slow,t=dt,move,drop;vec3_t end;trace_t tr;int contents;
    slow=AW_MoveSlowFallFactor(AW_EffectsMagnitude(f->ref,AW_EFFECT_SLOWFALL,AW_EFFECT_NO_ARG));
    if(slow<1)st.slowed++;
    while(t>0 && f->state==FALLING){
        float s=t<AW_MOVE_PHYSICS_STEP?t:AW_MOVE_PHYSICS_STEP;
        t-=s;
        f->vz=AW_MoveFallStep(f->vz,s,AW_MOVE_GRAVITY,slow);
        move=f->vz*s*AW_MOVE_UNIT_SCALE;
        VectorCopy(e->v.origin,end);end[2]+=move;
        tr=SV_Move(e->v.origin,e->v.mins,e->v.maxs,end,MOVE_NOMONSTERS,e);
        drop=e->v.origin[2]-tr.endpos[2];
        if(!tr.allsolid)VectorCopy(tr.endpos,e->v.origin);
        /* mtphysics.cpp: the height grows with every drop and starts again while a Slowfall is on */
        if(slow<1)f->height=0;else if(drop>0)f->height+=drop/AW_MOVE_UNIT_SCALE;
        contents=SV_PointContents(e->v.origin);
        if(contents==CONTENTS_WATER || contents==CONTENTS_SLIME){landed(e,f,1);break;}
        if(tr.fraction<1 || tr.allsolid || f->height>FALL_MAX){landed(e,f,0);break;}
    }
    SV_LinkEdict(e,false);
}
/* something under the actor (the streamed ground collidable) within FALL_MAX */
static int ground_below(edict_t *e){
    vec3_t end;trace_t tr;
    VectorCopy(e->v.origin,end);end[2]-=FALL_MAX*AW_MOVE_UNIT_SCALE;
    tr=SV_Move(e->v.origin,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
    return tr.fraction<1;
}
/* a HELD row within NEAR_HELD original units of the player (outdoors), or a room (no outdoor position: its few edicts
 * are looked at): only then the edicts are looked over */
#define NEAR_HELD 24576.0f
static int held_near(void){
    float at[3],row[3],dx,dy;int k,n=AW_MwvmHeldCount();
    if(!sv_player || !AW_WorldToSource(sv.name,sv_player->v.origin,at))return 1;
    for(k=0;k<n;k++){
        if(!AW_MwvmHeld(k,NULL,NULL,row))continue;
        dx=row[0]-at[0];dy=row[1]-at[1];
        if(dx*dx+dy*dy<NEAR_HELD*NEAR_HELD)return 1;
    }
    return 0;
}
/* --- DEAD BODIES (DEAD-BODY-FALLS-72, the header above) --- */
#define BODIES 32
#define BODY_REACH 64.0f         /* map units under a body's root looked at for its ground */
#define BODY_DROP 4.0f           /* map units its ground may lie lower before it falls (a step, a slope's error) */
#define BODY_LIFT 8.0f           /* the look starts this far over the root (a root drawn just under the ground) */
#define BODY_GAP_UNSEEN 0.25f    /* a body first seen over nothing: its root that high over its landing (aw_corpse_rest.h
                                  * AW_REST_CLEARANCE, the rest's own clearance) */
enum {BODY_RESTING,BODY_FALLING};
typedef struct {int edict,state;uint32_t ref;float gap,ground,vz,height;} body_t;
static body_t bodies[BODIES];static int nbodies;static void *bodies_map;static double bodies_next;
static struct {unsigned long tracked,full,fell,rested,liquid,solid,no_ground;float last;} bs;
static int is_body(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature") && strcmp(c,"aw_corpse"))return 0;
    return AW_CombatBodyStill(e)==1;
}
static int in_liquid(edict_t *e){
    int c=SV_PointContents(e->v.origin);
    return c==CONTENTS_WATER || c==CONTENTS_SLIME || c==CONTENTS_LAVA;
}
/* the ground under E's root within REACH map units: 1 found (its height in *AT), 0 none, -1 the look starts in a solid */
static int ground_under(edict_t *e,float reach,float *at){
    vec3_t start,end;trace_t tr;
    VectorCopy(e->v.origin,start);start[2]+=BODY_LIFT;
    VectorCopy(e->v.origin,end);end[2]-=reach;
    tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
    if(tr.startsolid || tr.allsolid)return -1;
    if(tr.fraction>=1)return 0;
    *at=tr.endpos[2];
    return 1;
}
static void body_rests(edict_t *e,body_t *b,int liquid){
    float at;
    b->state=BODY_RESTING;b->vz=0;bs.rested++;bs.last=b->height;
    if(liquid)bs.liquid++;
    b->ground=ground_under(e,BODY_REACH,&at)>0?at:e->v.origin[2]-b->gap;   /* a liquid: where it floats */
}
static void body_step(edict_t *e,body_t *b,float dt){
    float t=dt,move,now;vec3_t start,end;trace_t tr;
    while(t>0 && b->state==BODY_FALLING){
        float s=t<AW_MOVE_PHYSICS_STEP?t:AW_MOVE_PHYSICS_STEP;
        t-=s;
        b->vz=AW_MoveFallStep(b->vz,s,AW_MOVE_GRAVITY,1);
        move=b->vz*s*AW_MOVE_UNIT_SCALE;                    /* map units, under 0 */
        VectorCopy(e->v.origin,start);start[2]+=BODY_LIFT;
        VectorCopy(e->v.origin,end);end[2]+=move-b->gap;
        tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
        if(!tr.startsolid && !tr.allsolid && tr.fraction<1){   /* the ground under its root: it lies on it as before */
            now=tr.endpos[2]+b->gap;
            if(now<e->v.origin[2]){b->height+=(e->v.origin[2]-now)/AW_MOVE_UNIT_SCALE;e->v.origin[2]=now;}
            body_rests(e,b,0);break;
        }
        e->v.origin[2]+=move;b->height-=move/AW_MOVE_UNIT_SCALE;
        if(in_liquid(e)){body_rests(e,b,1);break;}
        if(b->height>FALL_MAX){body_rests(e,b,0);break;}
    }
    SV_LinkEdict(e,false);
}
/* a body not yet tracked: kept with how high its root stands over its ground; one over nothing falls from there */
static void bodies_scan(void){
    int i,k,g;edict_t *e;float at=0;body_t *b;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!is_body(e))continue;
        for(k=0;k<nbodies && bodies[k].edict!=i;k++);
        if(k<nbodies)continue;
        if(nbodies==BODIES){bs.full++;continue;}
        if((g=ground_under(e,BODY_REACH,&at))<0){bs.solid++;continue;}   /* in a solid: looked at again later */
        b=&bodies[nbodies++];memset(b,0,sizeof(*b));
        b->edict=i;b->ref=ref_of(e);bs.tracked++;
        if(g){b->state=BODY_RESTING;b->ground=at;b->gap=e->v.origin[2]-at;}
        else{b->state=BODY_FALLING;b->gap=BODY_GAP_UNSEEN;b->ground=e->v.origin[2];bs.fell++;}
    }
}
/* REGRESSION CENSUS-FLOOR-CEILING-NOT-DRAWN-73: broke in v0.0.72-dev6 by bad0d3c0f; fixed in v0.0.73-dev5 (8431bfe0d); guarded by tests/test_actor_death_native.py::FallListsNewMapTests.test_a_tracked_body_is_checked_every_tick_before_a_step; a change here must keep that test passing */
/* CENSUS-FLOOR-CEILING-NOT-DRAWN-73: a class a body can have (the class compare of is_body, without its fight look) */
static int body_class(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature") || !strcmp(c,"aw_corpse");
}
static void bodies_tick(float dt){
    int i,look=0,g;edict_t *e;float at=0;
    if(!sv.active){nbodies=0;return;}
    if(bodies_map!=(void *)sv.worldmodel){bodies_map=(void *)sv.worldmodel;nbodies=0;bodies_next=0;}
    if(sv.time>=bodies_next){bodies_next=sv.time+0.5;look=1;}
    for(i=0;i<nbodies;){
        body_t *b=&bodies[i];
        e=b->edict<sv.num_edicts?EDICT_NUM(b->edict):NULL;
        /* gone, freed, another thing in its edict (its reference or its class changed: checked every tick, never only
         * at the look, so no step ever moves an edict that is not the body; CENSUS-FLOOR-CEILING-NOT-DRAWN-73), or
         * taken up again (Resurrect, at the look): let go */
        if(!e || e->free || ref_of(e)!=b->ref || !body_class(e) || (look && !is_body(e))){
            bodies[i]=bodies[--nbodies];continue;}
        /* REGRESSION CENSUS-FLOOR-CEILING-NOT-DRAWN-73 end */
        if(look && b->state==BODY_RESTING && !in_liquid(e) && (g=ground_under(e,BODY_REACH,&at))>=0 &&
           AW_MoveBodyFalls(g,at,b->ground,BODY_DROP)){
            b->state=BODY_FALLING;b->vz=0;b->height=0;bs.fell++;
        }
        if(b->state==BODY_FALLING && dt>0){if(ground_below(e))body_step(e,b,dt);else bs.no_ground++;}
        i++;
    }
    if(look)bodies_scan();
}
void AW_FallTick(float dt){
    int i;
    if(dt>0.25f)dt=0.25f;
    bodies_tick(dt);     /* DEAD-BODY-FALLS-72: every map, with or without HELD rows */
    if(!sv.active || !AW_MwvmHeldCount()){nfalls=0;return;}
    if(map_of!=(void *)sv.worldmodel){map_of=(void *)sv.worldmodel;nfalls=0;next_scan=0;}
    if(sv.time>=next_scan){next_scan=sv.time+0.5;if(held_near())scan();}
    if(!(dt>0))return;                 /* the world stands (a menu, a message box) */
    if(dt>0.25f)dt=0.25f;
    for(i=0;i<nfalls;){
        fall_t *f=&falls[i];edict_t *e=f->edict<sv.num_edicts?EDICT_NUM(f->edict):NULL;
        if(!e || e->free || ref_of(e)!=f->ref){falls[i]=falls[--nfalls];continue;}   /* released, freed */
        /* SCRIPTED-EVENTS-FALLING-MAGE-62: released in the tick its object goes (OpenMW: the physics drops it at once);
         * only a step with no collidable ground anywhere under it waits (the streamed world not there yet), so it
         * never falls through a hole in the stream, and the fall goes on from where it hangs once ground arrives */
        if(f->state==HELD && AW_ObjectDisabled(f->support)){f->state=WAITING;st.fell++;f->t_gone=last_gone=sv.time;}
        if(f->state==WAITING){f->state=FALLING;f->vz=0;f->height=0;f->t_fall=last_fall=sv.time;
            e->v.flags=(float)((int)e->v.flags&~FL_ONGROUND);}
        if(f->state==FALLING){if(ground_below(e))step(e,f,dt);else st.no_ground++;}
        i++;
    }
}
void AW_FallStatus(void){
    int i;
    Con_Printf("held actors: %d rows in the file, %d tracked here; %lu fell, %lu landed (%lu in water), %lu hurt, %lu "
               "killed, %lu without an actor record, %lu slowed steps; last fall %.0f units, %.1f health\n",
               AW_MwvmHeldCount(),nfalls,st.fell,st.landed,st.water,st.hurt,st.killed,st.no_record,st.slowed,st.height,st.loss);
    Con_Printf("  last times (server s): tracked %.2f, object gone %.2f, fall started %.2f, landed %.2f; now %.2f; "
               "%lu ticks waited for ground under a released actor\n",last_tracked,last_gone,last_fall,last_land,sv.time,
               st.no_ground);
    for(i=0;i<nfalls;i++)
        Con_Printf("  ref %lu on %lu: %s (tracked %.2f, gone %.2f, fall %.2f, landed %.2f)\n",(unsigned long)falls[i].ref,
                   (unsigned long)falls[i].support,state_names[falls[i].state],falls[i].t_tracked,falls[i].t_gone,
                   falls[i].t_fall,falls[i].t_land);
    /* DEAD-BODY-FALLS-72 */
    Con_Printf("dead bodies: %d at rest or falling here (of %d); %lu tracked, %lu fell, %lu came to rest again (%lu on a "
               "liquid), %lu not tracked (the list full), %lu looks from inside a solid, %lu ticks waited for ground; last "
               "drop %.0f units\n",nbodies,BODIES,bs.tracked,bs.fell,bs.rested,bs.liquid,bs.full,bs.solid,bs.no_ground,bs.last);
    for(i=0;i<nbodies && i<8;i++)
        Con_Printf("  body ref %lu edict %d: %s, root %.1f over its ground at %.1f\n",(unsigned long)bodies[i].ref,
                   bodies[i].edict,bodies[i].state==BODY_FALLING?"falling":"at rest",bodies[i].gap,bodies[i].ground);
}
/* SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62: the edict is a live far event's actor (held on its object or falling), drawn
 * through the fog and past the draw distance (r_main.c, after the fog pass), so the fall is seen and the actor can
 * be aimed at and saved. A body (landed) is drawn as any other actor. Cost: nothing without HELD rows. */
static int far_event(int edict){
    int i;
    if(!nfalls || !sv.active)return 0;
    for(i=0;i<nfalls;i++)if(falls[i].edict==edict)return falls[i].state!=LANDED;
    return 0;
}
void AW_FallInit(void){aw_fall_held=held;aw_fall_far_event=far_event;}
/* CENSUS-FLOOR-CEILING-NOT-DRAWN-73: every server spawn empties both lists and their look times (sv_main.c
 * SV_SpawnServer calls this beside AW_MwscriptServerReset). The ticks told a new map only by its world model's pointer,
 * and Mod_FindName gives the new map's world model an unreferenced slot of the last one (model.c), the trap of
 * PLAZA-FABRICANTS-LIVE-AT-START-67: the docks' body waiting for ground in edict 3 stayed on the list when the Census
 * and Excise Office loaded, and its fall moved the office's room piece *1 (edict 3, ref 172861) from 48.0 down to
 * -13.7, its floor, wall and ceiling then drawn nowhere near the room. The look times were on the old map's clock too,
 * so the half-second look that lets a wrong edict go came late. Declared by its caller, not in a header. */
void AW_FallServerReset(void);
void AW_FallServerReset(void){
    nbodies=0;bodies_map=NULL;bodies_next=0;
    nfalls=0;map_of=NULL;next_scan=0;
}
