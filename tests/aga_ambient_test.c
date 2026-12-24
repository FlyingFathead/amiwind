/* SPDX-License-Identifier: GPL-2.0-or-later
 * The ambient table reader (engine/aga/src/aw_ambient.c pure part, AW_AMBIENT_HOST_TEST) on a real AWAM1 file the
 * builder made (tests/test_ambient_lut.py): aga_ambient_test TABLE EXPECTATIONS (tab-separated lines: row, point,
 * hop, profile, idle, hash, missing). Also the decisions: allowed destinations, picks, the idle roll's table, and the
 * door rule (WANDER-DOOR-RULE-66: a door ahead, the idle check, a stuck walker's dropped destinations). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_ambient.h"

static unsigned char *slurp(const char *path,long *size) {
    FILE *f=fopen(path,"rb");unsigned char *d;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    d=(unsigned char *)malloc((size_t)*size);assert(d);
    assert((long)fread(d,1,(size_t)*size,f)==*size);fclose(f);
    return d;
}
static aw_ambient_table_t t;
static unsigned char *data;
/* WANDER-DOOR-RULE-66: the facing of a Quake yaw (degrees) as the engine gets it, its sine and cosine (Q_SinCosDeg
 * there, the C library here) into AW_AmbientForward */
static void facing(double yaw,float f[2]) {double a=yaw*3.14159265358979323846/180.0;AW_AmbientForward((float)sin(a),(float)cos(a),f);}
/* GUARD-STUCK-FACING-WALL-70: 1 when the segment P..Q (in the plane) meets the box B (x0 y0 x1 y1): the slab test */
static int seg_box(float px,float py,float qx,float qy,const float b[4]) {
    float t0=0,t1=1,d[2],p[2],lo[2],hi[2];int k;
    d[0]=qx-px;d[1]=qy-py;p[0]=px;p[1]=py;lo[0]=b[0];lo[1]=b[1];hi[0]=b[2];hi[1]=b[3];
    for(k=0;k<2;k++){
        if(d[k]==0){if(p[k]<lo[k] || p[k]>hi[k])return 0;continue;}
        {float u=(lo[k]-p[k])/d[k],v=(hi[k]-p[k])/d[k];if(u>v){float w=u;u=v;v=w;}
         if(u>t0)t0=u;if(v<t1)t1=v;if(t0>t1)return 0;}
    }
    return 1;
}
static void pkg_of(long row,aw_ambient_pkg_t *p) {
    aw_ambient_row_t r;long pa,pb,ha,hb;unsigned char *blob;
    AW_AmbientRow(&t,row,&r);AW_AmbientBlobAt(&t,&r,&pa,&pb,&ha,&hb);
    blob=(unsigned char *)malloc((size_t)(pb+hb));assert(blob);
    memcpy(blob,data+pa,(size_t)pb);memcpy(blob+pb,data+ha,(size_t)hb);
    memset(p,0,sizeof(*p));p->blob=blob;p->points=r.points;p->destinations=r.destinations;p->record_distance=r.distance;
}
int main(int argc,char **argv) {
    long size,rows;char line[1024];FILE *x;int checks=0;
    /* SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69: which references take their record's package row: a script's
     * placement and a debug spawn; never a summoned creature (it follows its caster), never a game file's reference */
    assert(AW_AmbientMadeInPlay(0xF00000ul) && AW_AmbientMadeInPlay(0xF12345ul) && AW_AmbientMadeInPlay(0xFFFFFFul));
    assert(AW_AmbientMadeInPlay(0xE10000ul) && AW_AmbientMadeInPlay(0xE100FFul) && !AW_AmbientMadeInPlay(0xE10100ul));
    assert(!AW_AmbientMadeInPlay(0xE00000ul) && !AW_AmbientMadeInPlay(0xE000FFul));
    assert(!AW_AmbientMadeInPlay(0) && !AW_AmbientMadeInPlay(172852ul) && !AW_AmbientMadeInPlay(0xEFFFFFul) &&
           !AW_AmbientMadeInPlay(0x1000000ul));
    /* a third argument (AMBIENT-WALK-PER-AREA-60): a per-area table, its rows only (the decisions below need the
     * synthetic room's wanderer, which only one table holds) */
    assert(argc==3 || argc==4);
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a travel's walk ends of each kind as travel_end asks them (v0.0.76: the
         * arrival strictly within 8 map units, 32 original, OpenMW's PathFinder::update; before, 16 and at the line) */
        const float a=AW_AMBIENT_TRAVEL_ARRIVE;
        assert(a==8.0f);
        /* ARRIVED: under the line, on routes or straight; at the line and over it: not in (strictly within) */
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,7.99f*7.99f,a)==AW_AMBIENT_END_ARRIVED);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,a*a,a)==AW_AMBIENT_GO_ON);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,8.01f*8.01f,a)==AW_AMBIENT_GO_ON);
        /* the straight leg asks only when its walk measured itself in (walk: strictly within, in the plane or in 3D) */
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,1,7.99f*7.99f,a)==AW_AMBIENT_END_ARRIVED);
        /* Mehra Milo in the Library of Vivec (map vpi011, reference 294923; the v0.0.74 release's main quest rung 9,
         * console line 574): her routes' last point 14.13 map units (56.5 original) from her target. Before v0.0.76 the
         * travel ended ARRIVED there (16 and at the line); now its last leg goes straight on to the target */
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,14.13f*14.13f,a)==AW_AMBIENT_GO_ON);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,400.0f*400.0f,a)==AW_AMBIENT_GO_ON);
        /* STUCK (the old end rule's give-up), PROXIMITY and GROUND end where the walk is, on its routes too */
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_STUCK,0,400.0f*400.0f,a)==AW_AMBIENT_END_STUCK);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_STUCK,1,28.0f*28.0f,a)==AW_AMBIENT_END_STUCK);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_PROXIMITY,0,30.0f*30.0f,a)==AW_AMBIENT_END_PROXIMITY);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_END_GROUND,0,400.0f*400.0f,a)==AW_AMBIENT_END_GROUND);
        /* no reason: nothing ends */
        assert(AW_AmbientTravelEnd(-1,1,0,a)==AW_AMBIENT_GO_ON);
        assert(AW_AmbientTravelEnd(AW_AMBIENT_ENDS,1,0,a)==AW_AMBIENT_GO_ON);
        /* the words the trace and the counters print, and what each means for the travel */
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_ARRIVED),"ARRIVED"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_PROXIMITY),"PROXIMITY"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_STUCK),"STUCK"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_INTERRUPTED),"INTERRUPTED"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_GROUND),"GROUND"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_END_DURATION),"DURATION"));
        assert(!strcmp(AW_AmbientEndName(AW_AMBIENT_NOT_ENDED),"NOT-ENDED"));
        assert(!strcmp(AW_AmbientEndName(-1),"?") && !strcmp(AW_AmbientEndName(AW_AMBIENT_ENDS+1),"?"));
        assert(!strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_ARRIVED),"came to its target") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_PROXIMITY),"came to its target") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_STUCK),"gave up") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_GROUND),"gave up") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_INTERRUPTED),"replaced") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_END_DURATION),"its time ran out") &&
               !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_NOT_ENDED),"running") &&
               !strcmp(AW_AmbientEndOutcome(-1),"?") && !strcmp(AW_AmbientEndOutcome(AW_AMBIENT_ENDS+1),"?"));
        checks+=24;
    }
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): OpenMW's obstacle check on a travel (obstacle.cpp, the
         * OpenMW 0.53 tree): a walker at 40 map units a second, thinks of 0.25 s (half its step is 5.0 map units) */
        aw_ambient_obstacle_t o;float pos[3]={0,0,0},dest[3]={100,0,0},t=0,v[2];int i,r,first=-1,second=-1,give=-1,k;
        AW_AmbientObstacleStart(&o);
        assert(o.state==AW_OBSTACLE_INITIAL && o.dir==AW_AMBIENT_EVADE_WAYS-1 && o.rounds==0 && o.evasions==0);
        /* its first think only notes where it stands */
        assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_NORM);
        /* the same-spot line: under half its step (4.99) is the same spot, at it (5.0) and over it (5.01) progress */
        pos[0]=4.99f;assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,95,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_CHECK);
        AW_AmbientObstacleStart(&o);pos[0]=0;AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1);
        pos[0]=5.0f;assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,95,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_NORM);
        pos[0]=10.01f;assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,90,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_NORM);
        /* the progress is measured from where the check began too: back and forth across the line is no progress */
        pos[0]=4.0f;assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,96,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_CHECK);
        /* held still from the travel's first think: 1.5 s at the same spot (under it: walking on) */
        AW_AmbientObstacleStart(&o);pos[0]=0;t=0;
        for(i=0;i<200 && give<0;i++){
            t+=.25f;r=AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1);
            if(r==AW_OBSTACLE_SIDESTEP && o.duration==0){if(first<0)first=i;else if(second<0)second=i;}
            if(r==AW_OBSTACLE_GIVE_UP)give=i;
        }
        /* the first evasion on the 7th think (1.75 s: its first think, then 1.5 s at the same spot), the next 2.5 s on
         * (1 s side-stepping, then 1.5 s again); the old end rule gives up where the 8th would start: 19.25 s */
        assert(first==6 && second==16 && give==76 && o.rounds==AW_AMBIENT_EVADE_ROUNDS && o.evasions==7);
        assert(t==19.25f);
        /* the timers at their lines: the side-step runs its 1 s (4 thinks), the check its 1.5 s (the think that began it
         * counts its 0.25 s, then 5 more) */
        AW_AmbientObstacleStart(&o);pos[0]=0;
        for(i=0;i<7;i++)r=AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1);
        assert(r==AW_OBSTACLE_SIDESTEP && o.state==AW_OBSTACLE_EVADE && o.dir==0 && o.duration==0);
        for(i=0;i<3;i++)assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_SIDESTEP);
        assert(o.duration==.75f);
        assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_NORM);
        assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_WALK && o.state==AW_OBSTACLE_CHECK);
        for(i=0;i<4;i++)assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_WALK);
        assert(o.duration==1.5f-.25f);
        assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,1)==AW_OBSTACLE_SIDESTEP && o.dir==1 && o.rounds==2);
        /* the openmw end rule: never a give-up, the ways round and round (1000 s held still) */
        AW_AmbientObstacleStart(&o);pos[0]=0;
        for(i=0;i<4000;i++)assert(AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,100,0,0)!=AW_OBSTACLE_GIVE_UP);
        assert(o.rounds==AW_AMBIENT_EVADE_ROUNDS && o.evasions==400 && o.dir==(400-1)%AW_AMBIENT_EVADE_WAYS);
        /* a run starts over nearer its target by 16 map units (64 original) or more, or on another leg: give-up later */
        for(k=0;k<4;k++){
            float nearer=k==0?15.99f:k==1?16.0f:k==2?16.01f:0;int leg=k==3?1:0;
            AW_AmbientObstacleStart(&o);pos[0]=0;give=-1;
            for(i=0;i<200 && give<0;i++){
                /* from the 4th evasion on (think 36), it stands NEARER its target (the goal only: it is held) */
                float goal=i>=36?100-nearer:100;
                r=AW_AmbientObstacleUpdate(&o,pos,dest,40,.25f,goal,i>=36?leg:0,1);
                if(r==AW_OBSTACLE_GIVE_UP)give=i;
            }
            /* 15.99 nearer: the same run (19.25 s); 16 (at the line) and over it, or another leg: a new run from the
             * 4th, so 7 more: the give-up where the 11th would start, 26.75 s */
            assert(give==(k==0?76:106));
        }
        /* the seven ways in OpenMW's order (right and forward first), facing +x: right is -y */
        AW_AmbientEvadeMove(0,1,0,10,v);assert(fabsf(v[0]-7.0710678f)<1e-4f && fabsf(v[1]+7.0710678f)<1e-4f);
        AW_AmbientEvadeMove(1,1,0,10,v);assert(fabsf(v[0])<1e-6f && fabsf(v[1]+10)<1e-5f);
        AW_AmbientEvadeMove(2,1,0,10,v);assert(fabsf(v[0]+7.0710678f)<1e-4f && fabsf(v[1]+7.0710678f)<1e-4f);
        AW_AmbientEvadeMove(3,1,0,10,v);assert(fabsf(v[0]+10)<1e-5f && fabsf(v[1])<1e-6f);
        AW_AmbientEvadeMove(4,1,0,10,v);assert(fabsf(v[0]+7.0710678f)<1e-4f && fabsf(v[1]-7.0710678f)<1e-4f);
        AW_AmbientEvadeMove(5,1,0,10,v);assert(fabsf(v[0])<1e-6f && fabsf(v[1]-10)<1e-5f);
        AW_AmbientEvadeMove(6,1,0,10,v);assert(fabsf(v[0]-7.0710678f)<1e-4f && fabsf(v[1]-7.0710678f)<1e-4f);
        /* facing +y (any length of the facing): right is +x */
        AW_AmbientEvadeMove(1,0,3,4,v);assert(fabsf(v[0]-4)<1e-5f && fabsf(v[1])<1e-6f);
        AW_AmbientEvadeMove(7,1,0,10,v);assert(v[0]==0 && v[1]==0);
        AW_AmbientEvadeMove(0,0,0,10,v);assert(v[0]==0 && v[1]==0);
        assert(!strcmp(AW_AmbientObstacleName(AW_OBSTACLE_NORM),"walking") &&
               !strcmp(AW_AmbientObstacleName(AW_OBSTACLE_CHECK),"same spot") &&
               !strcmp(AW_AmbientObstacleName(AW_OBSTACLE_EVADE),"side-stepping") &&
               !strcmp(AW_AmbientObstacleName(AW_OBSTACLE_STATES),"?"));
        checks+=40;
    }
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): Fargoth's walk to the census office's road in Seyda Neen
         * (the macro mechanics/npc-ai/aitravel_ends_near, v0.0.74 release b4c5ce192: map seyda, exterior, base game):
         * held 27.55 map units (110.2 original) short of his target, his box 16.625 high on each side of its middle,
         * near the target for 1.77 s and 1 s at the same spot when the ten stuck steps ended his travel STUCK. Thinks of
         * 0.1 s, as walk asks them: the near rule first, then the obstacle check. Now his walk goes on and ends PROXIMITY
         * on the 3rd think, before any evasion. */
        aw_ambient_obstacle_t o;float near=1.77f,pos[3]={0,0,0},dest[3]={27.55f,0,0};int i,r=AW_OBSTACLE_WALK,end=-1;
        AW_AmbientObstacleStart(&o);AW_AmbientObstacleUpdate(&o,pos,dest,40,.1f,27.55f,-2,1);
        for(i=0;i<10;i++)AW_AmbientObstacleUpdate(&o,pos,dest,40,.1f,27.55f,-2,1);
        assert(o.state==AW_OBSTACLE_CHECK && fabsf(o.duration-1.0f)<1e-5f);
        for(i=0;i<40 && end<0;i++){
            if(AW_AmbientTravelNear(27.55f,16.625f,40*.1f,.1f,&near)){end=i;break;}
            r=AW_AmbientObstacleUpdate(&o,pos,dest,40,.1f,27.55f,-2,1);
            assert(r!=AW_OBSTACLE_GIVE_UP);
        }
        assert(end==2 && o.evasions==0);
        /* the near line on Mehra Milo's numbers (her box 16.625 on each side of its middle; the end tolerance 16 map
         * units, 64 original): under, at (near) and over (farther: the time starts over) */
        near=1.95f;assert(AW_AmbientTravelNear(32.624f,16.625f,4,.1f,&near)==1);
        near=1.95f;assert(AW_AmbientTravelNear(32.625f,16.625f,4,.1f,&near)==1);
        near=1.95f;assert(AW_AmbientTravelNear(32.626f,16.625f,4,.1f,&near)==0 && near==0);
        checks+=5;
    }
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: OpenMW's AiTravel end rule (aitravel.cpp 79-123) on a walk, ticks of
         * a quarter second, original units: a walker 30 units half high */
        aw_ambient_shadow_t w;int i;float t=0;
        /* far (100 less 30 is over 64): the timer stays at 2 s; then within (90 less 30): finished on the eighth tick */
        AW_AmbientShadowStart(&w);
        for(i=0;i<4;i++){t+=.25f;assert(!AW_AmbientShadowTick(&w,t,.25f,100,100,30,40,0,0));}
        assert(w.timer==AW_OPENMW_TRAVEL_FINISH && w.near_best==0 && w.at<0);
        for(i=0;i<7;i++){t+=.25f;assert(!AW_AmbientShadowTick(&w,t,.25f,90,90,30,40,0,0));}
        t+=.25f;assert(AW_AmbientShadowTick(&w,t,.25f,90,90,30,40,0,0)==1 && w.at==t && w.near_best==2.0f);
        /* at the line (94 less 30 = 64) is within; pushed away after a second: the timer goes back, the longest run kept */
        AW_AmbientShadowStart(&w);t=0;
        for(i=0;i<4;i++){t+=.25f;AW_AmbientShadowTick(&w,t,.25f,94,94,30,0,0,0);}
        assert(w.timer==1.0f && w.near_run==1.0f);
        t+=.25f;AW_AmbientShadowTick(&w,t,.25f,94.5f,94.5f,30,0,0,0);
        assert(w.timer==AW_OPENMW_TRAVEL_FINISH && w.near_run==0 && w.near_best==1.0f && !w.finished);
        /* a fast walker: its step (400 x 0.25 = 100) is the tolerance: 120 less 30 = 90 is within */
        AW_AmbientShadowStart(&w);AW_AmbientShadowTick(&w,.25f,.25f,120,120,30,400,0,0);
        assert(w.timer==AW_OPENMW_TRAVEL_FINISH-.25f);
        /* pathTo done: within 32 in the plane for a walker, at once; a flyer counts the height too */
        AW_AmbientShadowStart(&w);assert(AW_AmbientShadowTick(&w,.25f,.25f,31.9f,90,30,0,0,0)==2 && w.at==.25f);
        AW_AmbientShadowStart(&w);assert(!AW_AmbientShadowTick(&w,.25f,.25f,20,40,0,0,1,0) && w.timer==1.75f);
        AW_AmbientShadowStart(&w);assert(AW_AmbientShadowTick(&w,.25f,.25f,20,31,0,0,1,0));
        /* a greeting: its time apart, the timer untouched, the near run neither grown nor broken */
        AW_AmbientShadowStart(&w);t=0;
        for(i=0;i<4;i++){t+=.25f;AW_AmbientShadowTick(&w,t,.25f,60,60,30,0,0,0);}
        for(i=0;i<6;i++){t+=.25f;assert(!AW_AmbientShadowTick(&w,t,.25f,60,60,30,0,0,1));}
        assert(w.timer==1.0f && w.greeting==1.5f && w.near_run==1.0f);
        for(i=0;i<4;i++){t+=.25f;AW_AmbientShadowTick(&w,t,.25f,60,60,30,0,0,0);}
        assert(w.finished && w.at==t && w.near_best==2.0f && w.greeting==1.5f);
        assert(!AW_AmbientShadowTick(&w,t,0,60,60,30,0,0,0) || w.finished);   /* no time: nothing moves */
        /* the four cells, by each of our ends */
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_ARRIVED,1)==AW_SHADOW_BOTH_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_PROXIMITY,1)==AW_SHADOW_BOTH_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_STUCK,0)==AW_SHADOW_OURS_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_GROUND,0)==AW_SHADOW_OURS_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_DURATION,0)==AW_SHADOW_OURS_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_INTERRUPTED,1)==AW_SHADOW_OPENMW_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_NOT_ENDED,1)==AW_SHADOW_OPENMW_DONE);
        assert(AW_AmbientShadowCell(AW_AMBIENT_END_INTERRUPTED,0)==AW_SHADOW_BOTH_GOING);
        assert(AW_AmbientShadowCell(AW_AMBIENT_NOT_ENDED,0)==AW_SHADOW_BOTH_GOING);
        assert(!strcmp(AW_AmbientShadowCellName(AW_SHADOW_OPENMW_DONE),"ours going, OpenMW done"));
        assert(!strcmp(AW_AmbientShadowCellName(AW_SHADOW_OURS_DONE),"ours done, OpenMW going"));
        checks+=34;
    }
    {   /* the verdict where ours ended by itself, and the one count of "possibly early": OUTSIDE at our STUCK */
        aw_ambient_shadow_t w;int i;
        AW_AmbientShadowStart(&w);
        for(i=0;i<8;i++)AW_AmbientShadowTick(&w,.25f*(float)(i+1),.25f,60,60,30,0,0,0);
        assert(w.finished==1 && AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_ARRIVED,60,30)==AW_SHADOW_QUALIFIED);
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_STUCK,200,30)==AW_SHADOW_QUALIFIED);   /* it had finished */
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_INTERRUPTED,60,30)==AW_SHADOW_INTERRUPTED);
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_NOT_ENDED,60,30)==AW_SHADOW_INTERRUPTED);
        /* within the tolerance, 0.5 s into its timer: NEAR_PENDING with 1.5 s left, not early */
        AW_AmbientShadowStart(&w);
        AW_AmbientShadowTick(&w,.25f,.25f,90,90,30,0,0,0);AW_AmbientShadowTick(&w,.5f,.25f,90,90,30,0,0,0);
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_STUCK,94,30)==AW_SHADOW_NEAR_PENDING && w.timer==1.5f);
        assert(!AW_AmbientShadowEarly(AW_AMBIENT_END_STUCK,AW_SHADOW_NEAR_PENDING));
        /* outside it: OUTSIDE, early only at our STUCK */
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_STUCK,94.5f,30)==AW_SHADOW_OUTSIDE);
        assert(AW_AmbientShadowEarly(AW_AMBIENT_END_STUCK,AW_SHADOW_OUTSIDE));
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_GROUND,94.5f,30)==AW_SHADOW_OUTSIDE);
        assert(!AW_AmbientShadowEarly(AW_AMBIENT_END_GROUND,AW_SHADOW_OUTSIDE));
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_DURATION,500,30)==AW_SHADOW_OUTSIDE);
        assert(AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_PROXIMITY,80,30)==AW_SHADOW_NEAR_PENDING);
        assert(!AW_AmbientShadowEarly(AW_AMBIENT_END_STUCK,AW_SHADOW_QUALIFIED) &&
               !AW_AmbientShadowEarly(AW_AMBIENT_END_INTERRUPTED,AW_SHADOW_INTERRUPTED));
        /* the last tick's tolerance: a fast step (400 x 0.25 = 100) keeps 120 less 30 within */
        AW_AmbientShadowStart(&w);AW_AmbientShadowTick(&w,.25f,.25f,300,300,30,400,0,0);
        assert(w.tolerance==100.0f && AW_AmbientShadowVerdict(&w,AW_AMBIENT_END_STUCK,120,30)==AW_SHADOW_NEAR_PENDING);
        /* a greeting tick leaves the tolerance as it was */
        AW_AmbientShadowTick(&w,.5f,.25f,300,300,30,0,0,1);assert(w.tolerance==100.0f);
        assert(!strcmp(AW_AmbientShadowVerdictName(AW_SHADOW_QUALIFIED),"QUALIFIED") &&
               !strcmp(AW_AmbientShadowVerdictName(AW_SHADOW_NEAR_PENDING),"NEAR_PENDING") &&
               !strcmp(AW_AmbientShadowVerdictName(AW_SHADOW_OUTSIDE),"OUTSIDE") &&
               !strcmp(AW_AmbientShadowVerdictName(AW_SHADOW_INTERRUPTED),"INTERRUPTED") &&
               !strcmp(AW_AmbientShadowVerdictName(AW_SHADOW_VERDICTS),"?"));
        checks+=20;
    }
    {   /* a travel's record as one line (the trace's "ai end" line and the counters) */
        aw_ambient_travel_record_t r;char b[720];
        memset(&r,0,sizeof(r));
        r.ref=294923;strcpy(r.id,"test walker");strcpy(r.script,"_dlg_17");strcpy(r.quest,"TEST_quest");
        strcpy(r.dialogue,"latest rumors");r.entry=4321;r.verdict=AW_SHADOW_QUALIFIED;r.left=0;
        r.target[0]=4400.5f;r.target[1]=1730.0f;r.target[2]=-64.0f;r.final[0]=4410.0f;r.final[1]=1781.0f;r.final[2]=-64.0f;
        r.plane=51.9f;r.half=64.0f;r.near_best=3.5f;r.openmw_at=6.25f;r.greeting=2.5f;r.seconds=9.0f;
        r.stuck=7;r.stuck_steps=AW_AMBIENT_EVADE_ROUNDS;r.reason=AW_AMBIENT_END_STUCK;r.openmw=1;r.before=10;r.after=10;
        AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(!strcmp(b,"travel STUCK (gave up): reference 294923 (test walker), ordered by the dialogue result of topic "
                          "latest rumors, table entry 4321, script _dlg_17, journal TEST_quest 10 at the start, 10 now; "
                          "target 4400.5 1730.0 -64.0, at 4410.0 1781.0 -64.0 (original units): 51.9 left in the plane, half "
                          "height 64.0, 7 evasions in a row (the old end after 7), near the target 3.50 s at most; OpenMW's "
                          "end rule on this walk: QUALIFIED, would finish: yes, at 6.25 s (its timer); greeting 2.50 s; "
                          "after 9.00 s: both done"));
        /* v0.0.76: the macros' verdict reads the outcome word (mechanics/npc-ai/aitravel_ends_near) */
        r.reason=AW_AMBIENT_END_PROXIMITY;AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(!strncmp(b,"travel PROXIMITY (came to its target): reference 294923 (",57));
        r.reason=AW_AMBIENT_END_ARRIVED;AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(!strncmp(b,"travel ARRIVED (came to its target): reference 294923 (",55));
        r.reason=AW_AMBIENT_END_GROUND;AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(!strncmp(b,"travel GROUND (gave up): reference 294923 (",43));
        r.reason=AW_AMBIENT_END_STUCK;
        r.openmw=0;r.verdict=AW_SHADOW_NEAR_PENDING;r.left=1.25f;
        AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(strstr(b,"on this walk: NEAR_PENDING, 1.25 s of its timer left, would finish: no;") &&
               strstr(b,": ours done, OpenMW going"));
        r.verdict=AW_SHADOW_OUTSIDE;r.openmw=2;
        AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(strstr(b,"on this walk: OUTSIDE, possibly early, would finish: yes, at 6.25 s (its path's end);"));
        r.reason=AW_AMBIENT_NOT_ENDED;r.openmw=0;r.quest[0]=0;r.before=-1;r.script[0]=0;r.id[0]=0;r.dialogue[0]=0;r.entry=-1;
        r.verdict=AW_SHADOW_INTERRUPTED;
        AW_AmbientTravelRecordLine(b,sizeof(b),&r);
        assert(strstr(b,"travel NOT-ENDED (running): reference 294923 (no record id), ordered by script none, journal none;") &&
               strstr(b,"on this walk: INTERRUPTED, would finish: no;") && strstr(b,": both going"));
        checks+=7;
    }
    data=slurp(argv[1],&size);
    rows=AW_AmbientRowsSize(data,size);
    assert(rows>=AW_AMBIENT_HEADER);
    {   /* the profiles are the file's last bytes */
        long n=(long)((unsigned long)data[20]<<24|(unsigned long)data[21]<<16|(unsigned long)data[22]<<8|data[23]);
        assert(AW_AmbientOpen(&t,data,rows,data+size-16*n,size));
        {aw_ambient_table_t bad;assert(!AW_AmbientOpen(&bad,data,rows,data+size-16*n,size+4));}
    }
    x=fopen(argv[2],"r");assert(x);
    while(fgets(line,sizeof(line),x)){
        char *f[24];int n=0;char *p=strtok(line,"\t\n");
        while(p && n<24){f[n++]=p;p=strtok(NULL,"\t\n");}
        if(!n)continue;
        if(!strcmp(f[0],"row")){
            aw_ambient_row_t r;long i=atol(f[3]);
            assert(AW_AmbientFind(&t,strtoul(f[1],NULL,10),strtoul(f[2],NULL,10))==i);
            AW_AmbientRow(&t,i,&r);
            assert(r.points==atoi(f[4]) && r.destinations==atoi(f[5]) && r.profile==atoi(f[6]));
        }else if(!strcmp(f[0],"point")){
            aw_ambient_pkg_t pk;int xyz[3],kind;
            pkg_of(atol(f[1]),&pk);AW_AmbientPoint(&pk,atoi(f[2]),xyz,&kind);
            assert(xyz[0]==atoi(f[3]) && xyz[1]==atoi(f[4]) && xyz[2]==atoi(f[5]) && kind==atoi(f[6]));
            free((void *)pk.blob);
        }else if(!strcmp(f[0],"hop")){
            aw_ambient_pkg_t pk;
            pkg_of(atol(f[1]),&pk);
            assert(AW_AmbientHop(&pk,atoi(f[2]),atoi(f[3]))==atoi(f[4]));
            free((void *)pk.blob);
        }else if(!strcmp(f[0],"profile")){
            unsigned short cdf[8];int i;
            AW_AmbientProfile(&t,atoi(f[1]),cdf);
            for(i=0;i<8;i++)assert(cdf[i]==(unsigned short)atoi(f[2+i]));
        }else if(!strcmp(f[0],"idle")){
            unsigned char c[8];unsigned short cdf[8];int i;
            for(i=0;i<8;i++)c[i]=(unsigned char)atoi(f[1+i]);
            AW_AmbientIdleProfile(c,t.multiplier,cdf);
            for(i=0;i<8;i++)assert(cdf[i]==(unsigned short)atoi(f[9+i]));
            /* picks follow the table: a roll under the first step is Idle2, one at the top is none */
            if(cdf[0])assert(AW_AmbientPickIdle(cdf,0)==2);
            if(cdf[7]<65535)assert(AW_AmbientPickIdle(cdf,65535)==0);
        }else if(!strcmp(f[0],"hash")){
            assert(AW_AmbientHash(f[1])==strtoul(f[2],NULL,10));
        }else if(!strcmp(f[0],"missing")){
            assert(AW_AmbientFind(&t,strtoul(f[1],NULL,10),strtoul(f[2],NULL,10))==-1);
        }else if(!strcmp(f[0],"levelled")){
            /* a levelled reference's routes joined with the picked creature's package (aw_ambient.c find_actor) */
            aw_ambient_row_t routes,pkg;unsigned long ref=strtoul(f[1],NULL,10);
            long a=AW_AmbientFind(&t,ref,AW_AMBIENT_LEVELLED_HASH),b=AW_AmbientFind(&t,AW_AMBIENT_LEVELLED_REF,strtoul(f[2],NULL,10));
            assert(a>=0 && b>=0);
            AW_AmbientRow(&t,a,&routes);AW_AmbientRow(&t,b,&pkg);
            assert(routes.flags&AW_AMBIENT_LEVELLED);
            AW_AmbientLevelled(&routes,&pkg);
            assert(routes.ref==ref && routes.distance==(unsigned)atoi(f[3]) && routes.duration==(unsigned)atoi(f[4]) &&
                   routes.flags==(unsigned)atoi(f[5]) && routes.profile==(unsigned)atoi(f[6]) && routes.destinations>1);
            {aw_ambient_table_t h;assert(AW_AmbientHeader(&h,data,size) && h.rows==t.rows && h.profiles_at==t.profiles_at);}
        }else assert(0);
        checks++;
    }
    fclose(x);
    if(argc==3){   /* decisions on the synthetic room: the wanderer (reference 7) has four grid destinations at 900, three at
         * the record's 700 is still four (offset 148 x 4 = 592 < 700); at 100 one point, so its start joins; at 0
         * nothing (stands) */
        long row=-1,i;aw_ambient_pkg_t pk;int seen[AW_AMBIENT_MAX_DEST],k,goal;
        for(i=0;i<t.rows;i++){aw_ambient_row_t r;AW_AmbientRow(&t,i,&r);if(r.ref==7)row=i;}
        assert(row>=0);pkg_of(row,&pk);
        AW_AmbientAllow(&pk,700);assert(pk.count==4 && !pk.manual);
        {int xyz[3];AW_AmbientPoint(&pk,pk.cur,xyz,NULL);assert(xyz[0]==-2);}   /* the closest to the start */
        memset(seen,0,sizeof(seen));
        for(k=0;k<300;k++){goal=AW_AmbientPickDestination(&pk,(unsigned)k*7919u);assert(goal>=0 && goal!=pk.cur);seen[goal]++;}
        for(k=0,i=0;i<pk.destinations;i++)k+=seen[i]>0;
        assert(k==3);                                       /* every other destination comes up */
        AW_AmbientAllow(&pk,100);assert(pk.count==2 && !pk.manual);   /* the one point and the start */
        AW_AmbientAllow(&pk,0);assert(pk.count==0 && !pk.manual);
        {   /* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: a Wander centred away from the start allows the grid points within its
             * distance of that centre, its current destination the one nearest it; the start and the part-way points
             * join only a centre at the start (AW_AmbientAllow); with fewer than two it wanders near its centre by hand */
            aw_ambient_pkg_t at=pk,c=pk;int far=-1,xyz[3],kind;long fd=-1,d;
            for(i=0;i<pk.destinations;i++){
                AW_AmbientPoint(&pk,(int)i,xyz,&kind);d=(long)xyz[0]*xyz[0]+(long)xyz[1]*xyz[1];
                if(kind==AW_AMBIENT_GRID && d>fd){fd=d;far=(int)i;}
            }
            assert(far>=0);
            AW_AmbientAllow(&c,700);AW_AmbientAllowAt(&at,700,0,0,0);
            assert(at.count==c.count && at.cur==c.cur && at.manual==c.manual && !memcmp(at.allowed,c.allowed,sizeof(at.allowed)));
            AW_AmbientAllow(&c,100);AW_AmbientAllowAt(&at,100,0,0,0);   /* the one point and the start, as before */
            assert(at.count==2 && !memcmp(at.allowed,c.allowed,sizeof(at.allowed)));
            AW_AmbientPoint(&pk,far,xyz,NULL);
            AW_AmbientAllowAt(&at,1,xyz[0],xyz[1],xyz[2]);             /* centred on the farthest grid point */
            assert(at.count==1 && at.cur==far && at.manual);           /* that point, no start: by hand near it */
            for(i=0;i<pk.destinations;i++){
                int other[3];AW_AmbientPoint(&pk,(int)i,other,&kind);
                if(kind!=AW_AMBIENT_GRID)assert(!((at.allowed[i>>3]>>(i&7))&1));
            }
            AW_AmbientAllowAt(&at,700,xyz[0],xyz[1],xyz[2]);
            {   /* every allowed point within 700 of that centre, every grid point within it allowed */
                int j,q[3];
                for(j=0;j<pk.destinations;j++){
                    AW_AmbientPoint(&pk,j,q,&kind);
                    assert(((at.allowed[j>>3]>>(j&7))&1)==(kind==AW_AMBIENT_GRID &&
                                                         AW_AmbientWithin(q[0]-xyz[0],q[1]-xyz[1],q[2]-xyz[2],700)));
                }
                AW_AmbientPoint(&at,at.cur,q,NULL);assert(at.cur==far);   /* the nearest to the centre: itself */
            }
            AW_AmbientAllowAt(&at,700,12000,0,0);assert(at.count==0 && at.manual);   /* none near: by hand */
            AW_AmbientAllowAt(&at,0,xyz[0],xyz[1],xyz[2]);assert(at.count==0 && !at.manual);   /* distance 0: stands */
        }
        assert(AW_AmbientNearest(&pk,150,0,0)>=0);
        {   /* AITravel (v0.0.57): the route starts at the point nearest the actor and ends at the destination nearest
             * the target; a package without points plans nothing (the walk goes straight) */
            int from,xyz[3],best=-1,j;long bd=0,d;aw_ambient_pkg_t none;
            AW_AmbientPoint(&pk,pk.destinations-1,xyz,NULL);
            from=AW_AmbientTravelPlan(&pk,150,0,0,xyz[0]+1,xyz[1],xyz[2],&goal);
            assert(from==AW_AmbientNearest(&pk,150,0,0) && goal>=0 && goal<pk.destinations);
            for(j=0;j<pk.destinations;j++){int q[3];AW_AmbientPoint(&pk,j,q,NULL);
                d=(long)(q[0]-xyz[0]-1)*(q[0]-xyz[0]-1)+(long)(q[1]-xyz[1])*(q[1]-xyz[1])+(long)(q[2]-xyz[2])*(q[2]-xyz[2]);
                if(best<0 || d<bd){best=j;bd=d;}}
            assert(goal==best);
            memset(&none,0,sizeof(none));
            assert(AW_AmbientTravelPlan(&none,0,0,0,10,10,0,&goal)==-1 && goal==-1);
            /* the maximum range: 7168 original units = 1792 engine units */
            assert(AW_AmbientTravelInRange(1792,0,0) && !AW_AmbientTravelInRange(1793,0,0));
        }
        {   /* WANDER-DOOR-RULE-66 on the wanderer's routes: at 700 the four grid destinations lie on one line, cur (x -2)
             * at one end; FAR is the other end, FIRST the hop from cur toward it, MID the one between */
            int far=-1,first,mid,xyz[3],j,best=-1000,n,cur_was,seen3[AW_AMBIENT_MAX_DEST];
            static const float door_east[2]={30,0};
            float at[2],forward[2];
#define ALLOWED(p,i) (((p).allowed[(i)>>3]>>((i)&7))&1)
            AW_AmbientAllow(&pk,700);
            for(j=0;j<pk.destinations;j++)if(ALLOWED(pk,j)){AW_AmbientPoint(&pk,j,xyz,NULL);if(xyz[0]>best){best=xyz[0];far=j;}}
            first=AW_AmbientHop(&pk,pk.cur,far);mid=AW_AmbientHop(&pk,first,far);
            assert(far>=0 && first>=0 && mid>=0 && first!=far && mid!=far && ALLOWED(pk,first) && ALLOWED(pk,mid));
            assert(AW_AmbientHop(&pk,mid,far)==far);
            /* an idle wanderer at a destination, facing a door within 1.6 x the activation distance (76.8), walks on:
             * the idle check applies, the door is ahead, and it gets a destination other than where it stands */
            AW_AmbientPoint(&pk,pk.cur,xyz,NULL);at[0]=(float)xyz[0];at[1]=(float)xyz[1];
            facing(-90,forward);                                              /* facing +x, toward FIRST and the door */
            {float door[2];door[0]=at[0]+door_east[0];door[1]=at[1]+door_east[1];
             assert(AW_AmbientIdleCheck(&pk) && AW_AmbientDoorAhead(at,forward,door,76.8f));
             assert((n=AW_AmbientPickDestination(&pk,12345u))>=0 && n!=pk.cur);
             /* facing away from it, or the door farther than the distance: it stays in its idle */
             facing(90,forward);assert(!AW_AmbientDoorAhead(at,forward,door,76.8f));
             facing(-90,forward);door[0]=at[0]+80;assert(!AW_AmbientDoorAhead(at,forward,door,76.8f));}
            /* a stationary one (wander distance 0) and one that only wanders near its start never take the check */
            {aw_ambient_pkg_t still=pk;AW_AmbientAllow(&still,0);assert(!AW_AmbientIdleCheck(&still));
             still.distance=700;still.manual=1;assert(!AW_AmbientIdleCheck(&still));}
            /* a walker stuck by a door while walking to FIRST, bound for FAR, drops MID (its route after FIRST); FAR
             * stays while only two others would (OpenMW puts the destination back), and it never picks MID again */
            assert(AW_AmbientTrimRoute(&pk,first,far)==1);
            assert(!ALLOWED(pk,mid) && ALLOWED(pk,far) && ALLOWED(pk,first) && pk.count==3 && !pk.manual);
            for(k=0;k<300;k++){goal=AW_AmbientPickDestination(&pk,(unsigned)k*7919u);assert(goal>=0 && goal!=mid && goal!=pk.cur);}
            /* bound for FIRST (cur = its goal, as a walk sets it) with three others allowed: FIRST itself is dropped,
             * and every other destination can come up next, the start's included */
            AW_AmbientAllow(&pk,700);cur_was=pk.cur;pk.cur=(unsigned char)first;
            assert(AW_AmbientTrimRoute(&pk,cur_was,first)==1 && !ALLOWED(pk,first) && pk.count==3 && !pk.manual);
            memset(seen3,0,sizeof(seen3));
            for(k=0;k<300;k++){goal=AW_AmbientPickDestination(&pk,(unsigned)k*7919u);assert(goal>=0 && goal!=first);seen3[goal]++;}
            assert(seen3[cur_was] && seen3[mid] && seen3[far]);
            /* the routes behind a door take every other destination: one left, so the package wanders near its start */
            AW_AmbientAllow(&pk,700);pk.allowed[cur_was>>3]&=(unsigned char)~(1u<<(cur_was&7));pk.count=3;
            pk.cur=(unsigned char)far;
            assert(AW_AmbientTrimRoute(&pk,cur_was,far)==2 && pk.count==1 && pk.manual && ALLOWED(pk,far));
            assert(AW_AmbientPickDestination(&pk,0)==-1);
            assert(AW_AmbientTrimRoute(&pk,-1,far)==0 && AW_AmbientTrimRoute(&pk,cur_was,pk.destinations)==0);
#undef ALLOWED
            checks+=17;
        }
        free((void *)pk.blob);
    }
    assert(AW_AmbientWithin(0,0,0,0) && AW_AmbientWithin(25,0,0,100) && !AW_AmbientWithin(26,0,0,100));
    assert(!AW_AmbientWithin(20000,0,0,65535));
    {   /* AIFollowCell (v0.0.62, OpenMW aifollow.cpp): no place named: near the point anywhere; a room: only there;
         * a cell that is no room: never by its position */
        assert(AW_AmbientFollowDone(0,0,99,10) && !AW_AmbientFollowDone(0,0,100,10));
        assert(AW_AmbientFollowDone(7,7,1,10) && !AW_AmbientFollowDone(7,8,1,10) && !AW_AmbientFollowDone(7,0,1,10));
        assert(!AW_AmbientFollowDone(-1,0,0,10) && !AW_AmbientFollowDone(-1,5,0,10));
    }
    {   /* AIEscort (v0.0.62, OpenMW aiescort.cpp): 450 to start, then the half extent + 450 while near, + 250 once the
         * target fell behind; done within 64 of the destination; outside its place it waits */
        float max=0;
        assert(AW_AmbientEscortStep(0,0,100.0f*100.0f,500.0f*500.0f,16,&max)==AW_ESCORT_WALK && max==16+112.5f);
        assert(AW_AmbientEscortStep(0,0,120.0f*120.0f,500.0f*500.0f,16,&max)==AW_ESCORT_WALK);   /* 128.5 now */
        assert(AW_AmbientEscortStep(0,0,130.0f*130.0f,500.0f*500.0f,16,&max)==AW_ESCORT_WAIT && max==16+62.5f);
        assert(AW_AmbientEscortStep(0,0,100.0f*100.0f,500.0f*500.0f,16,&max)==AW_ESCORT_WAIT);   /* 78.5: still behind */
        assert(AW_AmbientEscortStep(0,0,70.0f*70.0f,500.0f*500.0f,16,&max)==AW_ESCORT_WALK);
        assert(AW_AmbientEscortStep(0,0,70.0f*70.0f,15.0f*15.0f,16,&max)==AW_ESCORT_DONE);
        max=0;
        assert(AW_AmbientEscortStep(9,3,0,0,16,&max)==AW_ESCORT_WAIT && max==0);   /* another room: waits */
        assert(AW_AmbientEscortStep(9,9,0,0,16,&max)==AW_ESCORT_DONE);
        assert(AW_AmbientEscortStep(-1,9,0,0,16,&max)==AW_ESCORT_WAIT);           /* outdoors only */
        assert(AW_AmbientEscortStep(-1,0,0,0,16,&max)==AW_ESCORT_DONE);
        checks+=14;
    }
    {   /* WANDER-DOOR-RULE-66 (OpenMW obstacle.cpp getNearbyDoor): ahead = within the distance and at most 60 degrees off
         * the facing; a converted character of yaw 0 faces +y, of yaw -90 +x; heights play no part */
        float at[2]={100,200},f[2],d[2];
        facing(0,f);assert(fabs(f[0])<1e-6 && fabs(f[1]-1)<1e-6);
        facing(-90,f);assert(fabs(f[0]-1)<1e-6 && fabs(f[1])<1e-6);
        facing(90,f);assert(fabs(f[0]+1)<1e-6 && fabs(f[1])<1e-6);
        facing(0,f);
        d[0]=100;d[1]=250;assert(AW_AmbientDoorAhead(at,f,d,76.8f));                     /* 50 straight ahead */
        d[0]=100;d[1]=276.8f;assert(AW_AmbientDoorAhead(at,f,d,76.8f));                  /* at the distance itself */
        d[0]=100;d[1]=277.5f;assert(!AW_AmbientDoorAhead(at,f,d,76.8f));                 /* past it */
        d[0]=100;d[1]=150;assert(!AW_AmbientDoorAhead(at,f,d,76.8f));                    /* behind */
        d[0]=100+50*(float)sin(55*3.14159265/180);d[1]=200+50*(float)cos(55*3.14159265/180);
        assert(AW_AmbientDoorAhead(at,f,d,76.8f));                                       /* 55 degrees off */
        d[0]=100+50*(float)sin(65*3.14159265/180);d[1]=200+50*(float)cos(65*3.14159265/180);
        assert(!AW_AmbientDoorAhead(at,f,d,76.8f));                                      /* 65 degrees off */
        d[0]=100;d[1]=200;assert(!AW_AmbientDoorAhead(at,f,d,76.8f));                    /* on its own spot */
        /* a walker's check uses the activation distance itself (48): a door 50 ahead is not by it */
        d[0]=100;d[1]=250;assert(!AW_AmbientDoorAhead(at,f,d,48.0f));
        checks+=12;
    }
    {   /* WANDER-DOOR-AFTER-LOAD-67: Fargoth (`fargoth`, reference 128964) as the v0.0.67-dev2 build compiled him
         * (npc-ambient.lut row 924: distance 512, five grid destinations and his start; offsets from his placement in
         * the Seyda Neen frame, 188.30493 115.45898 42.14743), his package started after a save's row put him at 228.3
         * 62.5 38.0, 54 units from the census office's street door (113833 at 247 11; where the old rule's walk left him
         * in the v0.0.67-dev2 journey). The routes stay where the game data has them (OpenMW keeps the package's start in
         * the save), his current destination is the one nearest him (P1, the grid point by the door), and a walk on from
         * the door goes to a destination away from it. With the old rule the routes started where the row put him:
         * every destination 40 units east and 53 south, one of them (P1's, at 285 9) 38 units from the door, and the
         * start's nearest (P3) taken as where he stood. */
        static const short off[6][3]={{-57,-28,-6},{57,-53,-11},{96,56,-9},{-9,38,2},{104,-35,-11},{0,0,0}};
        static const unsigned char kind[6]={AW_AMBIENT_GRID,AW_AMBIENT_GRID,AW_AMBIENT_GRID,AW_AMBIENT_GRID,
                                            AW_AMBIENT_GRID,AW_AMBIENT_HOME};
        static const float placed[3]={188.30493f,115.45898f,42.14743f},saved[3]={228.3f,62.5f,38.0f},door[2]={247,11};
        unsigned char blob[6*AW_AMBIENT_POINT+6*6];aw_ambient_pkg_t pk;float home[3],f[2],at[2],tx,ty;
        int i,j,k,xyz[3],goal,start_cur,seen[6];
        memset(blob,0,sizeof(blob));
        for(i=0;i<6;i++){
            for(j=0;j<3;j++){blob[AW_AMBIENT_POINT*i+2*j]=(unsigned char)((unsigned short)off[i][j]>>8);
                             blob[AW_AMBIENT_POINT*i+2*j+1]=(unsigned char)((unsigned short)off[i][j]&255);}
            blob[AW_AMBIENT_POINT*i+6]=kind[i];
            for(j=0;j<6;j++)blob[6*AW_AMBIENT_POINT+6*i+j]=(unsigned char)j;   /* every destination one hop away */
        }
        memset(&pk,0,sizeof(pk));pk.blob=blob;pk.points=6;pk.destinations=6;pk.record_distance=512;
        AW_AmbientPoint(&pk,1,xyz,NULL);assert(xyz[0]==57 && xyz[1]==-53 && xyz[2]==-11);
        AW_AmbientAllow(&pk,512);
        assert(pk.count==5 && !pk.manual && pk.cur==3);              /* five grid points; P3 nearest the start */
        start_cur=pk.cur;
        AW_AmbientCurrent(&pk,0,0,0);assert(pk.cur==start_cur);      /* at the start: AW_AmbientAllow's own choice */
        /* the routes' origin: his placement, not where the save put him; without a placement told, or for a script's
         * package without routes, where he stands (as before) */
        AW_AmbientHomeOf(saved,placed,1,home);
        assert(home[0]==placed[0] && home[1]==placed[1] && home[2]==placed[2]);
        {float h2[3];AW_AmbientHomeOf(saved,NULL,1,h2);assert(h2[0]==saved[0] && h2[1]==saved[1] && h2[2]==saved[2]);
         AW_AmbientHomeOf(saved,placed,0,h2);assert(h2[0]==saved[0] && h2[1]==saved[1]);}
        /* where he stands, P1 (17 units east, under the door's arrival side) is his current destination */
        AW_AmbientCurrent(&pk,(int)(saved[0]-home[0]),(int)(saved[1]-home[1]),(int)(saved[2]-home[2]));
        assert(pk.cur==1);
        AW_AmbientPoint(&pk,1,xyz,NULL);tx=home[0]+xyz[0];ty=home[1]+xyz[1];
        assert(fabs(tx-245.30493f)<0.01f && fabs(ty-62.45898f)<0.01f);   /* the game data's grid point */
        /* only P1 of his destinations lies by the door (within 1.6 x the activation distance, 76.8) */
        for(i=0;i<5;i++){
            float dx,dy;AW_AmbientPoint(&pk,i,xyz,NULL);dx=home[0]+xyz[0]-door[0];dy=home[1]+xyz[1]-door[1];
            assert((i==1)==(dx*dx+dy*dy<=76.8f*76.8f));
        }
        /* idle where he was saved, facing the door (54 units, within 76.8): the idle check sends him on, to a
         * destination other than P1, every one of them away from the door */
        at[0]=saved[0];at[1]=saved[1];
        {double a=atan2(door[1]-at[1],door[0]-at[0])*180.0/3.14159265358979323846-90.0;facing(a,f);}
        assert(AW_AmbientIdleCheck(&pk) && AW_AmbientDoorAhead(at,f,door,76.8f));
        memset(seen,0,sizeof(seen));
        for(k=0;k<300;k++){
            float dx,dy;goal=AW_AmbientPickDestination(&pk,(unsigned)k*7919u);
            assert(goal>=0 && goal!=1 && goal<5);seen[goal]++;
            AW_AmbientPoint(&pk,goal,xyz,NULL);dx=home[0]+xyz[0]-door[0];dy=home[1]+xyz[1]-door[1];
            assert(dx*dx+dy*dy>76.8f*76.8f);
        }
        assert(seen[0] && seen[2] && seen[3] && seen[4]);
        /* far from his routes: the nearest still found (5000 units: P4); past 16383 units on an axis the differences are
         * clamped there, so a 32-bit long never overflows (the undefined-behaviour check of this build would stop it) */
        AW_AmbientCurrent(&pk,5000,-5000,0);assert(pk.cur==4);
        AW_AmbientCurrent(&pk,30000,-30000,0);assert(pk.cur<5);
        checks+=14;
    }
    {   /* CHIM-COLLISION-WALKS-67: the v0.0.69-dev5 Seyda Neen session's five standing movers (the guard 128967, Fargoth,
         * Vodunius Nuccius, Erene Llenim, Dreamer_Talker05) had their ground in chunks the frame world did not hold:
         * every step was the collision step and found nothing. Now a route walker there walks its route; a walk without
         * a route (the dreamer's, the creatures' spots near their start) waits; held ground, or the switch off, steps */
        assert(AW_AmbientGroundMove(1,1,1,1)==AW_AMBIENT_MOVE_STEP && AW_AmbientGroundMove(1,1,0,1)==AW_AMBIENT_MOVE_STEP);
        assert(AW_AmbientGroundMove(0,0,1,1)==AW_AMBIENT_MOVE_ROUTE);   /* the guard 128967 at his placement */
        assert(AW_AmbientGroundMove(1,0,1,1)==AW_AMBIENT_MOVE_ROUTE);   /* the guard 128966 stepping into chunk 18,24 */
        assert(AW_AmbientGroundMove(0,1,1,1)==AW_AMBIENT_MOVE_ROUTE);
        assert(AW_AmbientGroundMove(0,0,0,1)==AW_AMBIENT_MOVE_WAIT && AW_AmbientGroundMove(1,0,0,1)==AW_AMBIENT_MOVE_WAIT);
        assert(AW_AmbientGroundMove(0,0,1,0)==AW_AMBIENT_MOVE_STEP && AW_AmbientGroundMove(0,0,0,0)==AW_AMBIENT_MOVE_STEP);
        /* the height on the way: evenly over the distance left, the waypoint's at the end (and past it) */
        assert(fabs(AW_AmbientRouteHeight(10,30,25,100)-15)<1e-4f);
        assert(fabs(AW_AmbientRouteHeight(15,30,25,75)-20)<1e-4f);
        assert(AW_AmbientRouteHeight(10,30,25,25)==30 && AW_AmbientRouteHeight(10,30,40,25)==30);
        assert(AW_AmbientRouteHeight(10,30,0,0)==30);
        checks+=10;
    }
    {   /* GUARD-STUCK-FACING-WALL-70: the Seyda Neen guard (`imperial guard`, reference 128965; Wander distance 2000, 40
         * destinations) as the v0.0.70-dev4 build compiled him (npc-ambient.lut row 925), seven of his grid points and his
         * start, offsets from his placement (engine units): F0 grid point 9 (-186 -367), F1 point 10, F2 point 22, F3 point
         * 23 (the house's west side), F4 point 24, F5 point 34, F6 point 35 (its east side), F7 his start; the next hops
         * among them are his table's (F5 -> F4 -> F1 -> F0 -> F2 -> F3 goes round the house's south side). In the dev4
         * frame's collision the house ex_nord_house_03 (reference 113842) fills the box below (its east wall met at -62 -283,
         * where his picture shows him, the door frame beside it at -65 -229), and the Bitter Coast tree flora_bc_tree_08
         * (reference 266728) stops the walk on the links F4 -> F1 (at -23 -405) and F1 -> F0. A walk that ends stuck
         * leaves cur on its unreached destination; the next walk began at the hop from cur, so a walker that stopped by
         * point 34 bound for F3 headed for F2 on the far side of the house, straight through its wall. Now the route
         * starts at the grid point nearest the walker (OpenMW 0.51 builds the path from the actor's position). */
        static const short off[8][3]={{-186,-367,-40},{-61,-461,-33},{-206,-274,-44},{-242,-189,-44},{1,-368,-19},
                                      {-30,-217,-10},{61,-257,-12},{0,0,0}};
        static const unsigned char hop[8][8]={{0,1,2,2,1,1,1,1},{0,1,0,0,4,4,4,4},{0,0,2,3,0,0,0,0},{2,2,2,3,2,2,2,2},
                                              {1,1,1,1,4,5,6,5},{4,4,4,4,4,5,6,7},{4,4,4,4,4,5,6,5},{5,5,5,5,5,5,5,7}};
        static const float house[4]={-191.66f,-298.61f,-63.66f,-143.61f};   /* x0 y0 x1 y1 */
        unsigned char blob[8*AW_AMBIENT_POINT+8*8],lone[AW_AMBIENT_POINT+1];aw_ambient_pkg_t pk,one;
        int i,j,xyz[3],a[3],beyond,first;
        memset(blob,0,sizeof(blob));
        for(i=0;i<8;i++){
            for(j=0;j<3;j++){blob[AW_AMBIENT_POINT*i+2*j]=(unsigned char)((unsigned short)off[i][j]>>8);
                             blob[AW_AMBIENT_POINT*i+2*j+1]=(unsigned char)((unsigned short)off[i][j]&255);}
            blob[AW_AMBIENT_POINT*i+6]=i==7?AW_AMBIENT_HOME:AW_AMBIENT_GRID;
            for(j=0;j<8;j++)blob[8*AW_AMBIENT_POINT+8*i+j]=hop[i][j];
        }
        memset(&pk,0,sizeof(pk));pk.blob=blob;pk.points=8;pk.destinations=8;pk.record_distance=2000;
        AW_AmbientAllow(&pk,2000);assert(pk.count==7 && !pk.manual);
        /* the route round the house's south side, as the table has it */
        assert(AW_AmbientHop(&pk,5,3)==4 && AW_AmbientHop(&pk,4,3)==1 && AW_AmbientHop(&pk,1,3)==0 &&
               AW_AmbientHop(&pk,0,3)==2 && AW_AmbientHop(&pk,2,3)==3);
#define CROSSES(px,py,qx,qy) seg_box((px),(py),(qx),(qy),house)
        {   /* stopped just past point 34 (the player or another body in the way) on the walk to F3, cur F3; the next
             * destination F6. The old start: the hop from F3 toward F6 is F2, and the line there goes through the house */
            static const int at[3]={-28,-225,-10};
            assert(AW_AmbientHop(&pk,3,6)==2);
            AW_AmbientPoint(&pk,2,xyz,NULL);assert(CROSSES(at[0],at[1],xyz[0],xyz[1]));
            /* the new start: point 34 (F5), the nearest; the walker already stands past it toward F6, so F6 when in view */
            first=AW_AmbientRouteStart(&pk,at[0],at[1],at[2],6,&beyond);
            assert(first==5 && beyond==6);
            AW_AmbientPoint(&pk,first,xyz,NULL);assert(!CROSSES(at[0],at[1],xyz[0],xyz[1]));
            AW_AmbientPoint(&pk,beyond,xyz,NULL);assert(!CROSSES(at[0],at[1],xyz[0],xyz[1]));
            /* bound for the west side again: still from point 34, then point 24, round the south */
            first=AW_AmbientRouteStart(&pk,at[0],at[1],at[2],3,&beyond);
            assert(first==5 && beyond==4);
            AW_AmbientPoint(&pk,beyond,xyz,NULL);assert(!CROSSES(at[0],at[1],xyz[0],xyz[1]));
        }
        {   /* stopped by the tree on the link from point 24 to point 10 (the dev4 collision's hit): the new start is point
             * 24 behind him (the next one, point 35, lies the other way: nothing skipped); the old one F2 again */
            static const int at[3]={-23,-405,-24};
            first=AW_AmbientRouteStart(&pk,at[0],at[1],at[2],6,&beyond);
            assert(first==4 && beyond==-1 && AW_AmbientHop(&pk,3,6)==2);
        }
        /* coming down from the north toward point 34 (not past it): nothing skipped */
        assert(AW_AmbientRouteStart(&pk,-33,-200,-10,6,&beyond)==5 && beyond==-1);
        /* by the destination itself: straight to it */
        assert(AW_AmbientRouteStart(&pk,60,-255,-12,6,&beyond)==6 && beyond==-1);
        /* the start as the destination, nearer than every grid point: straight to it (buildPathByPathgridImpl) */
        assert(AW_AmbientRouteStart(&pk,2,3,0,7,&beyond)==7 && beyond==-1);
        /* far out: the nearest still found (east of him: point 35); past 16383 units on an axis the differences are
         * clamped there, so a 32-bit long never overflows (this build's undefined-behaviour check would stop it) */
        assert(AW_AmbientRouteStart(&pk,5000,-300,0,3,&beyond)==6 && beyond==-1);
        first=AW_AmbientRouteStart(&pk,30000,-30000,0,3,&beyond);assert(first>=0 && first<7);
        /* no grid point, a destination out of range: no start (the walk keeps the hop from cur) */
        memset(lone,0,sizeof(lone));lone[6]=AW_AMBIENT_HOME;
        memset(&one,0,sizeof(one));one.blob=lone;one.points=1;one.destinations=1;
        assert(AW_AmbientRouteStart(&one,5,5,0,0,&beyond)==-1 && beyond==-1);
        assert(AW_AmbientRouteStart(&pk,0,0,0,8,&beyond)==-1 && AW_AmbientRouteStart(&pk,0,0,0,-1,&beyond)==-1);
        /* the obstacle check's progress (OpenMW obstacle.cpp distanceSameSpot 0.5): at the house's east wall bound for
         * F2, a 2.5-unit step straight would gain 2.5; the wall (normal 0.99 0.15 there) turns it into a slide of 0.51
         * units along the wall that gains 0.1: no progress. A clear step, a slide 45 degrees off the way (0.71 of the
         * step) and exactly half are progress; a step away is not. */
        {
            float w[2]={-62.2f,-282.6f},d[2],n[2]={0.989f,0.148f},m[2],dot,len,before,after;
            AW_AmbientPoint(&pk,2,a,NULL);d[0]=a[0]-w[0];d[1]=a[1]-w[1];len=sqrtf(d[0]*d[0]+d[1]*d[1]);
            m[0]=d[0]/len*2.5f;m[1]=d[1]/len*2.5f;dot=m[0]*n[0]+m[1]*n[1];
            assert(dot<0);m[0]-=dot*n[0];m[1]-=dot*n[1];               /* the slide along the wall */
            before=len;after=sqrtf((d[0]-m[0])*(d[0]-m[0])+(d[1]-m[1])*(d[1]-m[1]));
            assert(sqrtf(m[0]*m[0]+m[1]*m[1])>0.4f && before-after<0.2f);
            assert(AW_AmbientSameSpot(before,after,2.5f));
            assert(!AW_AmbientSameSpot(before,before-2.5f,2.5f));
            assert(!AW_AmbientSameSpot(100.0f,100.0f-2.5f*0.7071f,2.5f));
            assert(!AW_AmbientSameSpot(100.0f,98.75f,2.5f) && AW_AmbientSameSpot(100.0f,98.76f,2.5f));
            assert(AW_AmbientSameSpot(100.0f,101.0f,2.5f));
            assert(!AW_AmbientSameSpot(100.0f,100.0f,0.0f));          /* no step asked: nothing counted */
        }
        /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (OpenMW aitravel.cpp 100-123): Mehra Milo, 16 units of half height, stood about
         * 24 units short of her travel point at the back of the Library of Vivec and her travel never ended. Within
         * 16 units in the plane, less the half height, for 2 s in a row: done (thinks of 0.25 s, exact in binary);
         * pushed farther: the time starts over; the line itself is near, a hair past is not; a longer step widens it;
         * a think without time counts nothing. */
        {
            float near_for=0;int k;
            for(k=0;k<7;k++)assert(!AW_AmbientTravelNear(24.0f,16.0f,2.5f,0.25f,&near_for));
            assert(near_for==1.75f && AW_AmbientTravelNear(24.0f,16.0f,2.5f,0.25f,&near_for));
            near_for=1.5f;assert(!AW_AmbientTravelNear(40.0f,16.0f,2.5f,0.25f,&near_for) && near_for==0);
            near_for=0;assert(!AW_AmbientTravelNear(32.0f,16.0f,2.5f,0.25f,&near_for) && near_for==0.25f);
            near_for=0;assert(!AW_AmbientTravelNear(32.01f,16.0f,2.5f,0.25f,&near_for) && near_for==0);
            near_for=0;assert(!AW_AmbientTravelNear(40.0f,16.0f,30.0f,0.25f,&near_for) && near_for==0.25f);
            near_for=0;assert(!AW_AmbientTravelNear(0.0f,16.0f,2.5f,0.0f,&near_for) && near_for==0);
            near_for=1.75f;assert(AW_AmbientTravelNear(0.0f,16.0f,2.5f,0.25f,&near_for));
            /* just under the line counts too */
            near_for=0;assert(!AW_AmbientTravelNear(31.99f,16.0f,2.5f,0.25f,&near_for) && near_for==0.25f);
            /* other frame rates: 2 s of thinks of 0.1 s and of 0.05 s, never before 1.9 s and 1.95 s */
            near_for=0;for(k=0;k<19;k++)assert(!AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.1f,&near_for));
            assert(AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.1f,&near_for) || AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.1f,&near_for));
            near_for=0;for(k=0;k<39;k++)assert(!AW_AmbientTravelNear(20.0f,16.0f,1.0f,0.05f,&near_for));
            assert(AW_AmbientTravelNear(20.0f,16.0f,1.0f,0.05f,&near_for) || AW_AmbientTravelNear(20.0f,16.0f,1.0f,0.05f,&near_for));
            /* near for 1.5 s, pushed away, back: the full 2 s again */
            near_for=0;for(k=0;k<6;k++)assert(!AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.25f,&near_for));
            assert(!AW_AmbientTravelNear(60.0f,16.0f,2.5f,0.25f,&near_for) && near_for==0);
            for(k=0;k<7;k++)assert(!AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.25f,&near_for));
            assert(AW_AmbientTravelNear(20.0f,16.0f,2.5f,0.25f,&near_for));
            /* a distant blocked actor stays undone however long it stands */
            near_for=0;for(k=0;k<400;k++)assert(!AW_AmbientTravelNear(200.0f,16.0f,2.5f,0.25f,&near_for));
            assert(near_for==0);
        }
#undef CROSSES
        checks+=48;
    }
    printf("aga_ambient_test: %d checks passed\n",checks);
    free(data);
    return 0;
}
