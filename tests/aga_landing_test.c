/* SPDX-License-Identifier: GPL-2.0-or-later
 * tests/aga_landing_test.c: dbg landing's pure rules (engine/aga/src/aw_landing_rules.c, LANDING-SANITY-75): the change
 * that begins a check and its order, which check a newer change replaces, the settling (TRANSITION, the air and an
 * unloaded floor are waited for, never judged on the spot; noclip is not judged), the time limit, the verdicts (an
 * ordinary landing is OK, only an anomaly warns) and a load's missed arrival per kind, each line tested just below, at
 * and just above it. Run by tests/test_landing.py. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_pathfind.h"
#include "aw_landing.h"

#define DT 0.0625          /* a 16 fps frame, exact in binary: the sums below are exact */
#define FEET (-24.0f)      /* the player's box bottom under his origin */

static aw_land_seen_t seen(int state,int swim,int lev,int ww,unsigned long arrivals){
    aw_land_seen_t s;
    memset(&s,0,sizeof(s));
    s.valid=1;s.state=state;s.swim=swim;s.levitating=lev;s.water_walk=ww;s.arrivals=arrivals;
    return s;
}
/* frames of STATE until the check answers, at most N; the answer, the frames in *FRAMES */
static int frames_of(aw_land_check_t *c,int state,int n,int *frames){
    int i,r=0;
    for(i=0;i<n && !r;i++)r=AW_LandingSettle(c,state,DT);
    if(frames)*frames=i;
    return r;
}
static void set3(float v[3],float x,float y,float z){v[0]=x;v[1]=y;v[2]=z;}

int main(void){
    aw_land_seen_t a,b;aw_land_check_t c;float asked[3],placed[3],settled[3],by;int r,n,i;

    /* ---- the change that begins a check ---- */
    a=seen(AW_BODY_GROUND,0,0,0,7);b=a;
    assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);                 /* nothing changed */
    a.valid=0;b=seen(AW_BODY_AIRBORNE,0,0,0,8);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);                 /* the first frame only looks */
    assert(AW_LandingEvent(NULL,&b)==AW_LAND_NONE);
    a=seen(AW_BODY_GROUND,0,0,0,7);
    b=seen(AW_BODY_TRANSITION,0,0,0,8);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_LOAD);                 /* a spawn moved the count */
    b=seen(AW_BODY_AIRBORNE,1,0,0,8);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_LOAD);                 /* the load first, whatever else changed */
    /* a jump or a fall: into the air from standing, a slope, wading or the water's surface */
    b=seen(AW_BODY_AIRBORNE,0,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_AIR);
    a.state=AW_BODY_SLOPE;assert(AW_LandingEvent(&a,&b)==AW_LAND_AIR);
    a.state=AW_BODY_WADING;assert(AW_LandingEvent(&a,&b)==AW_LAND_AIR);
    a.state=AW_BODY_WATER_WALKING;assert(AW_LandingEvent(&a,&b)==AW_LAND_AIR);
    /* not from a hold (the load's), nor from the air already, nor from noclip */
    a.state=AW_BODY_TRANSITION;assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);
    a.state=AW_BODY_AIRBORNE;assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);
    a.state=AW_BODY_UNKNOWN;assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);
    /* landing itself begins nothing: the check began when he left the ground */
    a=seen(AW_BODY_AIRBORNE,0,0,0,7);b=seen(AW_BODY_GROUND,0,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_NONE);
    /* Levitate ending: before the fall it starts and before the water it may end in */
    a=seen(AW_BODY_LEVITATING,0,1,0,7);b=seen(AW_BODY_AIRBORNE,0,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_LEVITATE_END);
    b=seen(AW_BODY_SWIMMING,1,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_LEVITATE_END);
    /* Water Walking ending: he sinks */
    a=seen(AW_BODY_WATER_WALKING,0,0,1,7);b=seen(AW_BODY_SWIMMING,1,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_WATERWALK_END);
    /* going under and coming up */
    a=seen(AW_BODY_WADING,0,0,0,7);b=seen(AW_BODY_SWIMMING,1,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_SWIM_IN);
    assert(AW_LandingEvent(&b,&a)==AW_LAND_SWIM_OUT);
    /* a swimmer leaping out of the water: the water's change, then (the next frames) nothing new */
    a=seen(AW_BODY_SWIMMING,1,0,0,7);b=seen(AW_BODY_AIRBORNE,0,0,0,7);
    assert(AW_LandingEvent(&a,&b)==AW_LAND_SWIM_OUT);

    /* ---- which check a newer change replaces ---- */
    assert(!AW_LandingReplaces(AW_LAND_LOAD,AW_LAND_AIR));          /* the load's landing keeps its check */
    assert(!AW_LandingReplaces(AW_LAND_LOAD,AW_LAND_SWIM_IN));
    assert(AW_LandingReplaces(AW_LAND_LOAD,AW_LAND_LOAD));          /* a newer load takes its place */
    assert(AW_LandingReplaces(AW_LAND_AIR,AW_LAND_AIR));            /* a second jump before the first settled */
    assert(AW_LandingReplaces(AW_LAND_AIR,AW_LAND_LOAD));
    assert(AW_LandingReplaces(AW_LAND_LEVITATE_END,AW_LAND_SWIM_IN));
    assert(!AW_LandingReplaces(AW_LAND_AIR,AW_LAND_NONE) && !AW_LandingReplaces(AW_LAND_AIR,AW_LAND_EVENTS));

    /* ---- settling ---- */
    /* an ordinary jump: in the air 0.5 s (waited for), then standing AW_LAND_SETTLE_SECONDS: judged, not timed */
    AW_LandingBegin(&c,AW_LAND_AIR);
    assert(!frames_of(&c,AW_BODY_AIRBORNE,8,&n) && n==8 && c.settled==0 && c.waited==0.5);
    r=frames_of(&c,AW_BODY_GROUND,100,&n);
    assert(r==1 && n==8 && !c.timed && !c.on);                      /* 8 frames of 1/16 s = 0.5 s */
    assert(AW_LandingSettle(&c,AW_BODY_GROUND,DT)==0);              /* ended: nothing more */
    /* one frame short of the settling time is not settled */
    AW_LandingBegin(&c,AW_LAND_AIR);
    assert(!frames_of(&c,AW_BODY_GROUND,7,&n) && n==7 && c.on);
    /* a bounce: the air again resets the settling, the waiting goes on */
    assert(!frames_of(&c,AW_BODY_AIRBORNE,1,NULL) && c.settled==0);
    assert(frames_of(&c,AW_BODY_SLOPE,100,&n)==1 && n==8);
    /* every held body settles: wading, swimming, the water's surface, Levitate */
    AW_LandingBegin(&c,AW_LAND_SWIM_IN);assert(frames_of(&c,AW_BODY_SWIMMING,100,&n)==1 && n==8);
    AW_LandingBegin(&c,AW_LAND_LOAD);assert(frames_of(&c,AW_BODY_WATER_WALKING,100,&n)==1 && n==8);
    AW_LandingBegin(&c,AW_LAND_LOAD);assert(frames_of(&c,AW_BODY_LEVITATING,100,&n)==1 && n==8);
    AW_LandingBegin(&c,AW_LAND_LOAD);assert(frames_of(&c,AW_BODY_WADING,100,&n)==1 && n==8);
    /* TRANSITION is not a failed landing: a load's hold is waited for, then the landing after it is judged */
    AW_LandingBegin(&c,AW_LAND_LOAD);
    assert(!frames_of(&c,AW_BODY_TRANSITION,128,&n) && n==128 && c.on);   /* 8 s of the arrival hold */
    assert(frames_of(&c,AW_BODY_GROUND,100,&n)==1 && n==8 && !c.timed);
    /* an unloaded floor is waited for too (the ring may still come) */
    AW_LandingBegin(&c,AW_LAND_LOAD);
    assert(!frames_of(&c,AW_BODY_UNLOADED,40,NULL) && c.on && c.settled==0);
    assert(frames_of(&c,AW_BODY_GROUND,100,&n)==1 && n==8 && !c.timed);
    /* the time limit: still in the air at 12 s is judged as it is (timed); one frame before, not yet */
    AW_LandingBegin(&c,AW_LAND_LEVITATE_END);
    r=frames_of(&c,AW_BODY_AIRBORNE,(int)(AW_LAND_LIMIT_SECONDS/DT)-1,&n);
    assert(!r && c.on && c.waited==AW_LAND_LIMIT_SECONDS-DT);
    assert(AW_LandingSettle(&c,AW_BODY_AIRBORNE,DT)==1 && c.timed && !c.on);
    /* still held at the limit, still unloaded at the limit: timed too */
    AW_LandingBegin(&c,AW_LAND_LOAD);
    assert(frames_of(&c,AW_BODY_TRANSITION,1000,&n)==1 && c.timed && n==(int)(AW_LAND_LIMIT_SECONDS/DT));
    AW_LandingBegin(&c,AW_LAND_LOAD);
    assert(frames_of(&c,AW_BODY_UNLOADED,1000,NULL)==1 && c.timed);
    /* noclip, dbg vanish, the debug flight (UNKNOWN): dropped, never judged */
    AW_LandingBegin(&c,AW_LAND_AIR);
    assert(!frames_of(&c,AW_BODY_AIRBORNE,3,NULL));
    assert(AW_LandingSettle(&c,AW_BODY_UNKNOWN,DT)==-1 && !c.on);
    /* a long frame counts AW_LAND_FRAME_MAX: one 5 s hitch neither settles a landing nor reaches the limit */
    AW_LandingBegin(&c,AW_LAND_AIR);
    assert(!AW_LandingSettle(&c,AW_BODY_GROUND,5.0) && c.settled==AW_LAND_FRAME_MAX && c.waited==AW_LAND_FRAME_MAX);
    assert(AW_LandingFrame(-1)==0 && AW_LandingFrame(0)==0 && AW_LandingFrame(0.1)==0.1);
    assert(AW_LandingFrame(sqrt(-1.0))==0);
    /* a new map's game time starts again: the negative difference counts nothing */
    assert(!AW_LandingSettle(&c,AW_BODY_GROUND,-30.0) && c.settled==AW_LAND_FRAME_MAX);

    /* ---- the verdicts ---- */
    assert(AW_LandingVerdict(AW_BODY_GROUND,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(AW_LandingVerdict(AW_BODY_SLOPE,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(AW_LandingVerdict(AW_BODY_SWIMMING,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(AW_LandingVerdict(AW_BODY_WATER_WALKING,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(AW_LandingVerdict(AW_BODY_LEVITATING,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(AW_LandingVerdict(AW_BODY_WADING,AW_LAND_MISS_NONE)==AW_LAND_OK);
    assert(!AW_LandingWarns(AW_LAND_OK) && !AW_LandingWarns(AW_LAND_SKIPPED) && !AW_LandingWarns(AW_LAND_GOING));
    /* the anomalies warn; inside a solid, fallen through and unloaded come before a missed arrival */
    assert(AW_LandingVerdict(AW_BODY_STARTSOLID,AW_LAND_MISS_FLAT)==AW_LAND_STARTSOLID);
    assert(AW_LandingVerdict(AW_BODY_ALLSOLID,AW_LAND_MISS_NONE)==AW_LAND_ALLSOLID);
    assert(AW_LandingVerdict(AW_BODY_EMBEDDED,AW_LAND_MISS_BELOW)==AW_LAND_EMBEDDED);
    assert(AW_LandingVerdict(AW_BODY_UNLOADED,AW_LAND_MISS_NONE)==AW_LAND_UNLOADED);
    assert(AW_LandingVerdict(AW_BODY_AIRBORNE,AW_LAND_MISS_NONE)==AW_LAND_IN_AIR);
    assert(AW_LandingVerdict(AW_BODY_TRANSITION,AW_LAND_MISS_NONE)==AW_LAND_HELD);
    assert(AW_LandingVerdict(AW_BODY_GROUND,AW_LAND_MISS_FELL)==AW_LAND_MISSED);
    assert(AW_LandingVerdict(AW_BODY_UNKNOWN,AW_LAND_MISS_FLAT)==AW_LAND_SKIPPED);
    for(i=AW_LAND_STARTSOLID;i<AW_LAND_VERDICTS;i++)assert(AW_LandingWarns(i));
    assert(!AW_LandingWarns(AW_LAND_VERDICTS) && !AW_LandingWarns(-1));

    /* ---- a load's arrival ---- */
    /* the kinds of miss are the enum's own numbers, never a distance's macro under the same name (the first draft had
     * one: AW_LandingMiss then returned 48 for a miss across, which these comparisons alone would not have caught) */
    assert(AW_LAND_MISS_NONE==0 && AW_LAND_MISS_FLAT==1 && AW_LAND_MISS_ABOVE==2 && AW_LAND_MISS_BELOW==3 &&
           AW_LAND_MISS_FELL==4);
    /* NONE (a saved game) and EXACT (a region crossing) never miss */
    set3(asked,0,0,0);set3(placed,500,0,0);set3(settled,500,0,-900);
    assert(AW_LandingMiss(AW_LAND_ASKED_NONE,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE && by==0);
    assert(AW_LandingMiss(AW_LAND_ASKED_EXACT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    /* FLAT, every kind with a point: 48 across is no miss, past it is (the scene's own line) */
    set3(asked,100,200,40);set3(placed,148,200,40);memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    placed[0]=148.5f;memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_FLAT && by==48.5f);
    assert(AW_LandingMiss(AW_LAND_ASKED_XY,asked,placed,settled,FEET,&by)==AW_LAND_MISS_FLAT);
    set3(placed,100,200,40-24+48);memcpy(settled,placed,sizeof(settled));placed[1]=248.5f;
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_FLAT);
    /* ... measured where the spawn placed him: a being arrival's step beside its being afterwards is not a miss */
    set3(placed,100,200,40);set3(settled,190,200,40);
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    /* MARKER: above it by 32 is no miss, past it is (the map's highest floor, a roof); below it by 96 likewise */
    set3(placed,100,200,72);memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    placed[2]=72.5f;memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_ABOVE && by==32.5f);
    set3(placed,100,200,-48);set3(settled,100,200,-56);   /* the deepest the search reaches (88) and a little more */
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    settled[2]=-56.5f;
    r=AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by);
    assert(r==AW_LAND_MISS_BELOW && by==96.5f);
    /* MARKER and XY: placed on a floor, then fell: 64 below it is no miss, past it is */
    set3(placed,100,200,40);set3(settled,100,200,-24);
    assert(AW_LandingMiss(AW_LAND_ASKED_MARKER,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    assert(AW_LandingMiss(AW_LAND_ASKED_XY,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    settled[2]=-24.5f;
    assert(AW_LandingMiss(AW_LAND_ASKED_XY,asked,placed,settled,FEET,&by)==AW_LAND_MISS_FELL && by==64.5f);
    set3(placed,100,200,1000);set3(settled,100,200,900);   /* x y asks no height: a high floor is no miss */
    assert(AW_LandingMiss(AW_LAND_ASKED_XY,asked,placed,settled,FEET,&by)==AW_LAND_MISS_FELL && by==100);
    settled[2]=1000;
    assert(AW_LandingMiss(AW_LAND_ASKED_XY,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    /* HEIGHT (a feet height): feet 64 below it is no miss, past it is (the arrival hold's own line) */
    set3(asked,100,200,300);set3(placed,100,200,300+24);
    set3(settled,100,200,300-64+24);
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    settled[2]-=0.5f;
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_BELOW && by==64.5f);
    /* ... and feet above it by 32 is no miss, past it is */
    set3(placed,100,200,300+24+32);memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_NONE);
    placed[2]+=0.5f;memcpy(settled,placed,sizeof(settled));
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,&by)==AW_LAND_MISS_ABOVE && by==32.5f);
    /* a NULL BY is allowed */
    assert(AW_LandingMiss(AW_LAND_ASKED_HEIGHT,asked,placed,settled,FEET,NULL)==AW_LAND_MISS_ABOVE);

    /* ---- the words ---- */
    assert(!strcmp(AW_LandingEventName(AW_LAND_AIR),"a jump or a fall"));
    assert(!strcmp(AW_LandingEventName(AW_LAND_WATERWALK_END),"Water Walking ending"));
    assert(!strcmp(AW_LandingEventName(99),"nothing") && !strcmp(AW_LandingEventName(-1),"nothing"));
    assert(!strcmp(AW_LandingVerdictName(AW_LAND_EMBEDDED),"EMBEDDED"));
    assert(!strcmp(AW_LandingVerdictName(AW_LAND_IN_AIR),"IN THE AIR"));
    assert(!strcmp(AW_LandingVerdictName(42),"GOING"));
    assert(strstr(AW_LandingVerdictWords(AW_LAND_UNLOADED),"loaded collision"));
    assert(strstr(AW_LandingVerdictWords(AW_LAND_SKIPPED),"not judged"));
    assert(!strcmp(AW_LandingAskedName(AW_LAND_ASKED_HEIGHT),"height") && !strcmp(AW_LandingAskedName(9),"none"));
    assert(!strcmp(AW_LandingMissWords(AW_LAND_MISS_FELL),"fell below where he was placed"));
    assert(!strcmp(AW_LandingMissWords(AW_LAND_MISS_NONE),"reached"));

    printf("aga_landing_test: ok\n");
    return 0;
}
