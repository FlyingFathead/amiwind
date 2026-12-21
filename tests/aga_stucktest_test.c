/* SPDX-License-Identifier: GPL-2.0-or-later
 * tests/aga_stucktest_test.c: dbg stucktest's pure rules (engine/aga/src/aw_stucktest_rules.c, DBG-STUCK-TEST-75): the
 * order of the 24 tries and their keys, the gain that counts (never in the air, never inside a solid), the verdicts
 * UNSTUCK, STUCK and HELD, the time limit, auto's watch. Run by tests/test_stucktest.py. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_pathfind.h"
#include "aw_stucktest.h"

#define DT 0.0625          /* a 16 fps frame, exact in binary: the sums below are exact */
#define SPEED 30.0f        /* a walk's units a second; a run twice it */

static int dir_of(int forward,int side){
    int d,f,s;
    for(d=0;d<AW_ST_DIRECTIONS;d++){AW_StuckDirKeys(d,&f,&s);if(f==forward && s==side)return d;}
    return -1;
}
/* a small world: forward is +Y and right +X; a direction whose bit is in WALLS does not move him; the keys of a frame
 * reach the move unless TAKEN; STATE his body throughout */
static int run(aw_st_test_t *t,float pos[3],unsigned walls,int state,int taken,int *frames){
    aw_st_keys_t k;int v=AW_ST_GOING,n,arrived=-1,d;
    for(n=0;n<20000 && v==AW_ST_GOING;n++){
        v=AW_StuckTestFrame(t,pos,state,arrived,DT,&k);
        if(v!=AW_ST_GOING)break;
        if(k.setup)assert(!k.forward && !k.side);   /* a try's first frame: its Shift and jump key only */
        if(k.forward || k.side){
            arrived=!taken;
            d=dir_of(k.forward,k.side);
            assert(d>=0);
            if(!taken && !(walls&(1u<<d))){
                float step=(float)(SPEED*(k.run?2:1)*DT),len=(float)sqrt((double)(k.forward*k.forward+k.side*k.side));
                pos[0]+=step*k.side/len;pos[1]+=step*k.forward/len;
            }
        }
        else arrived=-1;
    }
    if(frames)*frames=n;
    return v;
}

int main(void){
    aw_st_test_t t;aw_st_keys_t k;aw_st_watch_t w;float pos[3],at[3];int i,dir,how,f,s,v,n;char words[400];

    /* the order: 8 walks clockwise from forward, then 8 runs, then 8 hops */
    AW_StuckTryOf(0,&dir,&how);assert(dir==0 && how==AW_ST_WALK);
    AW_StuckTryOf(2,&dir,&how);assert(dir==2 && how==AW_ST_WALK);
    AW_StuckTryOf(8,&dir,&how);assert(dir==0 && how==AW_ST_RUN);
    AW_StuckTryOf(23,&dir,&how);assert(dir==7 && how==AW_ST_HOP);
    AW_StuckTryOf(99,&dir,&how);assert(dir==7 && how==AW_ST_HOP);
    AW_StuckTryOf(-3,&dir,&how);assert(dir==0 && how==AW_ST_WALK);
    AW_StuckDirKeys(0,&f,&s);assert(f==1 && s==0);
    AW_StuckDirKeys(1,&f,&s);assert(f==1 && s==1);
    AW_StuckDirKeys(2,&f,&s);assert(f==0 && s==1);
    AW_StuckDirKeys(4,&f,&s);assert(f==-1 && s==0);
    AW_StuckDirKeys(6,&f,&s);assert(f==0 && s==-1);
    AW_StuckDirKeys(7,&f,&s);assert(f==1 && s==-1);
    assert(!strcmp(AW_StuckDirName(3),"back-right") && !strcmp(AW_StuckDirName(9),"none"));
    assert(!strcmp(AW_StuckHowName(AW_ST_HOP),"hop") && !strcmp(AW_StuckModeName(AW_ST_AUTO),"auto"));

    /* a gain counts where his body is held, never in the air, inside a solid, under the terrain or outside the loaded
     * collision */
    for(i=0;i<AW_BODY_STATES;i++)
        assert(AW_StuckHeldBody(i)==(i==AW_BODY_GROUND || i==AW_BODY_SLOPE || i==AW_BODY_WADING ||
                                     i==AW_BODY_SWIMMING || i==AW_BODY_WATER_WALKING || i==AW_BODY_LEVITATING));
    assert(AW_StuckFrame(NAN)==0 && AW_StuckFrame(-1)==0 && AW_StuckFrame(.1)==.1);
    assert(AW_StuckFrame(1)==AW_ST_FRAME_MAX);

    /* free: the first try (walk forward) moves him past the threshold and ends it, by that try */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    v=run(&t,pos,0,AW_BODY_GROUND,0,&n);
    assert(v==AW_ST_UNSTUCK && t.unstuck_by==0 && t.tries==1 && t.gain[0]>8 && !t.on);
    assert(t.time<AW_ST_KEYS_SECONDS);   /* at once, not at the end of the try */

    /* walled forward, forward-right, right and back-right: the first free try is the walk back (4) */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    v=run(&t,pos,(1u<<0)|(1u<<1)|(1u<<2)|(1u<<3),AW_BODY_GROUND,0,&n);
    assert(v==AW_ST_UNSTUCK && t.unstuck_by==4 && t.tries==5);
    for(i=0;i<4;i++)assert(t.gain[i]==0);
    for(i=5;i<AW_ST_TRIES;i++)assert(t.gain[i]<0);   /* not made */

    /* walled all round: every try made, none moved him: STUCK, within the time limit */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    v=run(&t,pos,0xff,AW_BODY_GROUND,0,&n);
    assert(v==AW_ST_STUCK && t.tries==AW_ST_TRIES && t.unstuck_by<0 && !t.on && t.time<40);
    for(i=0;i<AW_ST_TRIES;i++)assert(t.gain[i]==0);
    AW_StuckGainWords(&t,words,sizeof(words));
    assert(!strncmp(words,"walk F 0.0 FR 0.0 R 0.0",23));
    assert(strstr(words,"; run F 0.0") && strstr(words,"; hop F 0.0"));
    assert(strstr(words,"hop F 0.0 FR 0.0 R 0.0 BR 0.0 B 0.0 BL 0.0 L 0.0 FL 0.0"));
    /* a short buffer is cut, never overrun */
    AW_StuckGainWords(&t,words,12);assert(strlen(words)==11);

    /* the time limit: STUCK when it runs out, the tries not made written as such */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,5);
    v=run(&t,pos,0xff,AW_BODY_GROUND,0,&n);
    assert(v==AW_ST_STUCK && t.tries<AW_ST_TRIES && t.time>=5 && t.time<5+2*DT);
    AW_StuckGainWords(&t,words,sizeof(words));
    assert(strstr(words,"hop F -"));
    /* a time limit or threshold out of range: the defaults */
    AW_StuckTestStart(&t,0,1);assert(t.min==AW_ST_MIN_DEFAULT && t.limit==AW_ST_SECONDS_DEFAULT);
    AW_StuckTestStart(&t,NAN,NAN);assert(t.min==AW_ST_MIN_DEFAULT && t.limit==AW_ST_SECONDS_DEFAULT);

    /* moving inside a solid (or fallen through) is no gain: STUCK though the position changes */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    v=run(&t,pos,0,AW_BODY_STARTSOLID,0,&n);
    assert(v==AW_ST_STUCK && pos[1]>8);
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    assert(run(&t,pos,0,AW_BODY_EMBEDDED,0,&n)==AW_ST_STUCK);
    /* swimming or levitating, the move counts */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    assert(run(&t,pos,0,AW_BODY_SWIMMING,0,&n)==AW_ST_UNSTUCK && t.unstuck_by==0);
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    assert(run(&t,pos,0,AW_BODY_LEVITATING,0,&n)==AW_ST_UNSTUCK && t.unstuck_by==0);

    /* the game takes the keys (a script's lock, a window): no verdict, HELD, after AW_ST_HELD_SECONDS in a row */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    v=run(&t,pos,0,AW_BODY_GROUND,1,&n);
    assert(v==AW_ST_HELD && t.tries==1 && t.time>=AW_ST_HELD_SECONDS && t.time<AW_ST_HELD_SECONDS+4*DT);

    /* the keys of the tries: a setup frame, then the direction's keys, Shift for a run and a hop, the jump key up */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    t.try_no=8;   /* the first run */
    assert(AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k)==AW_ST_GOING);
    assert(k.setup && k.run && !k.forward && !k.side && !k.jump_up);
    assert(AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k)==AW_ST_GOING);
    /* the setup frame pressed no move key: no keys' time yet */
    assert(!k.setup && k.run && k.forward==1 && k.side==0 && !k.jump_up && t.phase_time==0);
    assert(AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,1,DT,&k)==AW_ST_GOING && t.phase_time==DT);
    AW_StuckTestStart(&t,8,40);
    t.try_no=16;  /* the first hop */
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    assert(k.setup && k.run);
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    assert(k.jump_up && k.forward==1);

    /* a hop: its height in the air is no gain; it lands where it began: on to the next try */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    t.try_no=16;
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    for(i=0;i<10;i++){
        at[0]=0;at[1]=0;at[2]=4.0f*(i+1);   /* 40 units up, in the air */
        assert(AW_StuckTestFrame(&t,at,AW_BODY_AIRBORNE,1,DT,&k)==AW_ST_GOING);
    }
    assert(t.gain[16]==0 && t.left_ground);
    assert(AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,1,DT,&k)==AW_ST_GOING);   /* landed where it began */
    assert(t.try_no==17 && k.setup && t.gain[16]==0);
    /* a hop that lands on a ledge 12 units on: unstuck by it */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    t.try_no=16;
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    at[0]=0;at[1]=6;at[2]=30;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_AIRBORNE,1,DT,&k)==AW_ST_GOING);
    at[0]=0;at[1]=12;at[2]=4;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_GROUND,1,DT,&k)==AW_ST_UNSTUCK && t.unstuck_by==16);
    /* a walk off a ledge: the fall is no gain until he lands */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    at[0]=0;at[1]=3;at[2]=-40;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_AIRBORNE,1,DT,&k)==AW_ST_GOING && t.gain[0]==0);
    at[2]=-60;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_GROUND,1,DT,&k)==AW_ST_UNSTUCK);
    /* exactly the threshold is not past it */
    memset(pos,0,sizeof(pos));
    AW_StuckTestStart(&t,8,40);
    AW_StuckTestFrame(&t,pos,AW_BODY_GROUND,-1,DT,&k);
    at[0]=0;at[1]=8;at[2]=0;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_GROUND,1,DT,&k)==AW_ST_GOING && t.gain[0]==8);
    /* a test that is off answers nothing and presses nothing */
    t.on=0;
    assert(AW_StuckTestFrame(&t,at,AW_BODY_GROUND,1,DT,&k)==AW_ST_GOING && !k.setup && !k.forward && !k.side);

    /* auto's watch: keys held AW_ST_AUTO_SECONDS of frames without the threshold's gain */
    memset(&w,0,sizeof(w));memset(pos,0,sizeof(pos));
    assert(!AW_StuckWatch(&w,1,pos,DT,8));   /* the first held frame starts it */
    for(i=0;i<(int)(AW_ST_AUTO_SECONDS/DT)-1;i++)assert(!AW_StuckWatch(&w,1,pos,DT,8));
    assert(AW_StuckWatch(&w,1,pos,DT,8));    /* 3 s of held keys, no gain */
    assert(!AW_StuckWatch(&w,1,pos,DT,8));   /* then it starts again */
    /* a frame without the keys starts it again */
    memset(&w,0,sizeof(w));
    for(i=0;i<30;i++)assert(!AW_StuckWatch(&w,1,pos,DT,8));
    assert(!AW_StuckWatch(&w,0,pos,DT,8));
    for(i=0;i<30;i++)assert(!AW_StuckWatch(&w,1,pos,DT,8));
    /* slow but moving: each gain past the threshold starts it again from there */
    memset(&w,0,sizeof(w));memset(pos,0,sizeof(pos));
    for(i=0;i<400;i++){pos[1]+=0.2f;assert(!AW_StuckWatch(&w,1,pos,DT,8));}   /* 3.2 units a second */
    /* creeping under the threshold for the whole window: it fires */
    memset(&w,0,sizeof(w));memset(pos,0,sizeof(pos));
    for(i=0,v=0;i<200 && !v;i++){pos[1]+=0.05f;v=AW_StuckWatch(&w,1,pos,DT,8);}
    assert(v);
    /* a long frame counts AW_ST_FRAME_MAX: one 5 s hitch never fires it alone */
    memset(&w,0,sizeof(w));memset(pos,0,sizeof(pos));
    assert(!AW_StuckWatch(&w,1,pos,DT,8));
    assert(!AW_StuckWatch(&w,1,pos,5.0,8));
    assert(w.time==AW_ST_FRAME_MAX);

    printf("aga_stucktest_test: ok\n");
    return 0;
}
