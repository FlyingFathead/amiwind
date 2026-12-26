/* SPDX-License-Identifier: GPL-3.0-only
 * SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77: actors placed in one place each get a spot of their own. place_ground,
 * place_spot and the functions between them (spot_taken, spot_stand) are cut unchanged out of the engine tree's
 * aw_mwhost.c into spawn_spot_slice.c by tests/test_spawn_spot_native.py and run here over a world of boxes (SV_Move
 * below: a floor at z 0, walls, a pit) and the bodies standing in it (the edicts: the player, standing actors in the
 * person box of world.qc aw_npc_floor, and actors placed a moment ago that still wait for their first think, not solid
 * and with no box, as world.qc aw_npc leaves them). Map units throughout; the reference's feet at 0 0 0 facing yaw 0
 * (ahead +x, right -y). Each case prints the spot it got: NAME X Y Z.
 *
 * Usage: aga_spawn_spot_test OUT */
#include "quakedef.h"
#include "aw_activate.h"
#include "aw_npcpath.h"
#include <stdio.h>
#include <string.h>

server_t sv;
edict_t *sv_player;
dfunction_t *pr_functions;
#define FLOOR_THINK 5            /* world.qc aw_npc_floor's function number in this fixture */
static dfunction_t functions[8];
#define EDICTS 32
static edict_t edicts[EDICTS];
edict_t *EDICT_NUM(int n){return &edicts[n];}
dfunction_t *ED_FindFunction(char *name){return strcmp(name,"aw_npc_floor")?NULL:&functions[FLOOR_THINK];}
static int placeholder_edict(edict_t *e){(void)e;return 0;}   /* no dbg spawn model here */

/* the world: boxes, each solid inside */
typedef struct{float lo[3],hi[3];}box_t;
static box_t solids[16];static int nsolids;
static void solid(float x0,float y0,float z0,float x1,float y1,float z1){
    box_t *b=&solids[nsolids++];
    b->lo[0]=x0;b->lo[1]=y0;b->lo[2]=z0;b->hi[0]=x1;b->hi[1]=y1;b->hi[2]=z1;
}
/* the sweep of the box MINS..MAXS from START to END against every solid box (its sum with the moving box): the first
 * face met, its outward normal; a start strictly inside one is startsolid. Bodies are left out (MOVE_NOMONSTERS: the
 * only kind the cut functions ask) */
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;int i,k,axis;float best=1,enter,leave,t0,t1,d,lo,hi,normal,s;
    (void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);
    for(i=0;i<nsolids;i++){
        int inside=1,missed=0;
        enter=-1e30f;leave=1e30f;axis=-1;normal=0;
        for(k=0;k<3;k++){
            lo=solids[i].lo[k]-maxs[k];hi=solids[i].hi[k]-mins[k];
            if(!(start[k]>lo && start[k]<hi))inside=0;
            d=end[k]-start[k];
            if(d==0){if(start[k]<=lo || start[k]>=hi)missed=1;continue;}
            t0=(lo-start[k])/d;t1=(hi-start[k])/d;
            if(t0>t1){s=t0;t0=t1;t1=s;}
            if(t0>enter){enter=t0;axis=k;normal=d>0?-1:1;}
            if(t1<leave)leave=t1;
        }
        if(inside){t.startsolid=t.allsolid=1;t.fraction=0;VectorCopy(start,t.endpos);return t;}
        if(missed || axis<0 || enter>=leave || enter<0 || enter>=best)continue;
        best=enter;memset(&t.plane,0,sizeof(t.plane));t.plane.normal[axis]=normal;
    }
    if(best<1){t.fraction=best;for(k=0;k<3;k++)t.endpos[k]=start[k]+best*(end[k]-start[k]);}
    return t;
}

#include "spawn_spot_slice.c"

static FILE *out;
/* a fresh world: the floor everywhere at z 0, the player standing at 0 0 (his box from his middle,
 * PutClientInServer) */
static void reset(void){
    edict_t *p;
    memset(edicts,0,sizeof(edicts));nsolids=0;sv.num_edicts=2;
    p=sv_player=&edicts[1];
    p->v.solid=SOLID_SLIDEBOX;p->v.origin[2]=16.625f;
    p->v.mins[0]=-AW_PERSON_HALF_X;p->v.mins[1]=-AW_PERSON_HALF_Y;p->v.mins[2]=-16.625f;
    p->v.maxs[0]=AW_PERSON_HALF_X;p->v.maxs[1]=AW_PERSON_HALF_Y;p->v.maxs[2]=16.625f;
}
static void ground(void){solid(-4096,-4096,-4096,4096,4096,0);}
/* a standing actor: solid, the person box from its feet */
static void stand(float x,float y){
    edict_t *e=&edicts[sv.num_edicts++];
    e->v.solid=SOLID_SLIDEBOX;e->v.origin[0]=x;e->v.origin[1]=y;
    e->v.mins[0]=-AW_PERSON_HALF_X;e->v.mins[1]=-AW_PERSON_HALF_Y;
    e->v.maxs[0]=AW_PERSON_HALF_X;e->v.maxs[1]=AW_PERSON_HALF_Y;e->v.maxs[2]=AW_PERSON_TOP;
}
/* an actor just placed at AT: not solid, no box, its first think (aw_npc_floor) a tenth of a second away */
static void placed(const vec3_t at){
    edict_t *e=&edicts[sv.num_edicts++];
    VectorCopy(at,e->v.origin);e->v.solid=SOLID_NOT;e->v.think=FLOOR_THINK;e->v.nextthink=1.1f;
}
static void spot(const char *name,int distance,int direction,int actor){
    vec3_t base={0,0,0},at;
    place_spot(base,0,(float)distance,direction,actor,at);
    fprintf(out,"%s %.2f %.2f %.2f\n",name,at[0],at[1],at[2]);
    if(actor)placed(at);
}
int main(int argc,char **argv){
    int i;char name[16];
    if(argc<2 || !(out=fopen(argv[1],"w")))return 2;
    pr_functions=functions;

    /* no body near: OpenMW's own spot (ahead; to the right with a wall ahead; an item never moves aside) */
    reset();ground();spot("free",30,0,1);
    reset();ground();solid(15,-100,0,17,100,100);spot("freewall",30,0,1);
    reset();ground();stand(30,0);spot("item",30,0,0);

    /* six spawns from one standing place, each placed before the next is asked for */
    reset();ground();
    for(i=1;i<=6;i++){sprintf(name,"six%d",i);spot(name,30,0,1);}

    /* a summon where an actor stands */
    reset();ground();stand(30,0);spot("summon",30,0,1);

    /* a wall ahead and an actor on the right: the left */
    reset();ground();solid(15,-100,0,17,100,100);stand(0,-30);spot("wall",30,0,1);

    /* the four ways taken; ahead-right behind a pillar, ahead-left over a pit 60 deep: the ring's next spot */
    reset();
    solid(-4096,-4096,-4096,11,4096,0);solid(31,-4096,-4096,4096,4096,0);
    solid(11,-4096,-4096,31,11,0);solid(11,31,-4096,31,4096,0);solid(11,11,-4096,31,31,-60);
    solid(10,-14,0,14,-10,100);
    stand(30,0);stand(0,-30);stand(0,30);stand(-30,0);
    spot("ring",30,0,1);

    /* a corridor 20 wide along x, ahead and behind taken: the next ring along it */
    reset();ground();solid(-4096,10,0,4096,12,100);solid(-4096,-12,0,4096,-10,100);
    stand(30,0);stand(-30,0);spot("corridor",30,0,1);

    /* the corridor full on every ring: OpenMW's spot (the two walk apart, world.c AW_BodyOverlap) */
    reset();ground();solid(-4096,10,0,4096,12,100);solid(-4096,-12,0,4096,-10,100);
    stand(30,0);stand(50,0);stand(70,0);stand(-30,0);stand(-50,0);stand(-70,0);spot("full",30,0,1);

    fclose(out);
    return 0;
}
