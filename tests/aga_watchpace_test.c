/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg watchpace's rules (engine/aga/src/aw_watchpace_rules.c, TOOLKIT-LIVE-TEST-VIEW-73): the turn at the watch rate
 * (a half turn in 1.5 s, never more than a frame's share, the short way round, up and down at once, ended exactly where
 * it was wanted) and the one-frame turn with the pace off; which view changes are a turn and which pass as a walk's own;
 * the rate held to the turn keys; the words of a text and the reading pause they give (1 s for each 3 words, 1.5 s at
 * least, 15 s at most); and dbg menudelay's queue with a reading pause on an input (aw_menudelay_rules.c): the press
 * waits it, the delay on top, a check waits it, and without one nothing changes. Frames of 1/50 s. Fails on an engine
 * without dbg watchpace (no aw_watchpace.h, no rest on a queued input). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../src/aw_watchpace.h"
#include "../src/aw_menudelay.h"

#define FRAME 0.02
#define NEAR(a,b) (fabs((double)(a)-(double)(b))<1e-3)

/* a turn from (PITCH0, YAW0) to (PITCH1, YAW1) at RATE: its frames; each frame's change within the rate's share */
static int turn_frames(float pitch0,float yaw0,float pitch1,float yaw1,float rate)
{
    float v[2],want[2],before[2];int frames=0,done=0;
    v[0]=pitch0;v[1]=yaw0;want[0]=pitch1;want[1]=yaw1;
    while(!done){
        before[0]=v[0];before[1]=v[1];
        done=AW_WpTurn(v,want,rate,rate,FRAME);frames++;
        if(rate>0){
            assert(fabs(v[0]-before[0])<=rate*FRAME+1e-3);
            assert(fabs(AW_WpAngle(v[1],before[1]))<=rate*FRAME+1e-3);
        }
        assert(frames<10000);
    }
    assert(v[0]==want[0] && v[1]==want[1]);   /* ended exactly where it was wanted */
    return frames;
}

static aw_md_event_t ev(int kind,int key,int down,int tag,int rest)
{
    aw_md_event_t e;memset(&e,0,sizeof(e));
    e.kind=(unsigned char)kind;e.key=key;e.down=(unsigned char)down;e.tag=tag;e.rest=rest;
    return e;
}

int main(void)
{
    float from[2],to[2],v[2],want[2];int frames,n,i;aw_md_t m;aw_md_act_t out[8];aw_md_event_t e;double now;

    /* THE TURN, the pace on: a half turn at 120 degrees a second takes 1.5 s (75 frames of 2.4 degrees) */
    frames=turn_frames(0,0,0,180,AW_WP_TURN_RATE);
    assert(frames>=75 && frames<=76);
    /* the short way round: 350 to 10 is 20 degrees up through 360 (9 frames), never 340 the other way */
    v[0]=0;v[1]=350;want[0]=0;want[1]=10;
    assert(!AW_WpTurn(v,want,AW_WP_TURN_RATE,AW_WP_TURN_RATE,FRAME) && NEAR(v[1],352.4f));
    frames=turn_frames(0,350,0,10,AW_WP_TURN_RATE);assert(frames==9);
    frames=turn_frames(0,-170,0,170,AW_WP_TURN_RATE);assert(frames==9);   /* the engine's -180..180 yaw too */
    /* up and down at the same rate, both at once: done when the longer one is */
    frames=turn_frames(0,0,60,0,AW_WP_TURN_RATE);assert(frames>=25 && frames<=26);
    frames=turn_frames(-30,0,30,90,AW_WP_TURN_RATE);assert(frames>=38 && frames<=39);
    /* THE PACE OFF: no rate (0), the view is where it is wanted in one frame, as the automation sets it today */
    v[0]=10;v[1]=0;want[0]=-20;want[1]=200;
    assert(AW_WpTurn(v,want,0,0,FRAME) && v[0]==-20 && v[1]==200);
    assert(turn_frames(0,0,0,180,0)==1);

    /* a turn or a walk's own: a change within the frame's share passes as it is (a walk steering 2 degrees), a jump
     * past it is a turn; the frame's time decides the share */
    from[0]=0;from[1]=90;
    to[0]=0;to[1]=92;assert(!AW_WpBeyond(from,to,AW_WP_TURN_RATE,AW_WP_TURN_RATE,FRAME));
    to[0]=0;to[1]=135;assert(AW_WpBeyond(from,to,AW_WP_TURN_RATE,AW_WP_TURN_RATE,FRAME));
    assert(!AW_WpBeyond(from,to,AW_WP_TURN_RATE,AW_WP_TURN_RATE,0.5));   /* a long frame: 60 degrees allowed */
    to[0]=-30;to[1]=90;assert(AW_WpBeyond(from,to,AW_WP_TURN_RATE,AW_WP_TURN_RATE,FRAME));   /* tilt alone */
    to[0]=0;to[1]=-268;assert(!AW_WpBeyond(from,to,AW_WP_TURN_RATE,AW_WP_TURN_RATE,FRAME));  /* the same way, 360 on */
    assert(!AW_WpBeyond(from,to,0,0,FRAME));   /* no rate: never a turn */

    /* the rate: the watch rate, at most the game's turn keys (140 round and 150 up and down by default), never below
     * the slowest */
    assert(AW_WpRate(AW_WP_TURN_RATE,140)==AW_WP_TURN_RATE);
    assert(AW_WpRate(AW_WP_TURN_RATE,150)==AW_WP_TURN_RATE);
    assert(AW_WpRate(AW_WP_TURN_RATE,100)==100);
    assert(AW_WpRate(AW_WP_TURN_RATE,0)==AW_WP_TURN_RATE);
    assert(AW_WpRate(AW_WP_TURN_RATE,5)==AW_WP_TURN_MIN);
    assert(AW_WP_TURN_RATE<=140);   /* the default is slower than a player's turn keys */

    /* THE READING PAUSE: the words of a text */
    assert(AW_WpWords("Your journal has been updated.",-1)==5);
    assert(AW_WpWords("  one\ttwo\nthree  \f four ",-1)==4);
    assert(AW_WpWords("one two three",7)==2);
    assert(AW_WpWords("",-1)==0 && AW_WpWords(NULL,-1)==0 && AW_WpWords("   \n",-1)==0);
    /* their pause: none for no words, 1 s for each 3, 1.5 s at least, 15 s at most */
    assert(AW_WpReadMs(0)==0 && AW_WpReadMs(-3)==0);
    assert(AW_WpReadMs(1)==AW_WP_READ_MIN_MS && AW_WP_READ_MIN_MS==1500);
    assert(AW_WpReadMs(5)==1666);              /* the journal notice: 1.7 s */
    assert(AW_WpReadMs(30)==10000);            /* a message box of 30 words: 10 s */
    assert(AW_WpReadMs(45)==15000 && AW_WpReadMs(100)==AW_WP_READ_MAX_MS && AW_WP_READ_MAX_MS==15000);
    assert(AW_WpReadMs(2000000000)==AW_WP_READ_MAX_MS);

    /* dbg menudelay's queue with a reading pause, the delay off: the press waits the pause (2 s), its release follows
     * in the same frame as without a delay, and the queue held input for the pause's time */
    memset(&m,0,sizeof m);now=10;
    assert(AW_MdImmediate(&m));   /* nothing waits: without a pause an input goes at once, as today */
    e=ev(AW_MD_BUTTON,1001,1,2,2000);assert(AW_MdQueue(&m,&e,now));
    e=ev(AW_MD_BUTTON,1001,0,3,0);assert(AW_MdQueue(&m,&e,now));
    for(frames=1;;frames++){now+=FRAME;n=AW_MdFrame(&m,now,out,8);if(n)break;assert(frames<1000);}
    assert(frames>=101 && frames<=102);   /* (its wait counts from the first frame after it was queued) */
    assert(n==2 && out[0].kind==AW_MD_BUTTON && out[0].down==1 && out[0].tag==2 && out[1].down==0 && out[1].tag==3);
    assert(!m.count && m.held>=2.0-1e-9 && m.held<=2.04+1e-9 && AW_MdImmediate(&m));
    /* a key with the delay on top: 400 ms + a 1.5 s pause = 1.9 s */
    AW_MdSetDelay(&m,400);
    e=ev(AW_MD_KEY,'y',0,5,1500);AW_MdQueue(&m,&e,now);
    for(frames=1;;frames++){now+=FRAME;n=AW_MdFrame(&m,now,out,8);if(n)break;assert(frames<1000);}
    assert(n==1 && out[0].key=='y' && out[0].tag==5 && frames>=96 && frames<=97);
    /* a check (the book reader's take) waits its pause too, then goes with its tag */
    AW_MdSetDelay(&m,0);
    e=ev(AW_MD_CHECK,0,0,AW_SI_READER,1666);AW_MdQueue(&m,&e,now);
    for(frames=1;;frames++){now+=FRAME;n=AW_MdFrame(&m,now,out,8);if(n)break;assert(frames<1000);}
    assert(n==1 && out[0].kind==AW_MD_CHECK && out[0].tag==AW_SI_READER && out[0].last && frames>=84 && frames<=86);
    /* without a pause nothing changes: a key and a check queued behind nothing go in the next frame */
    e=ev(AW_MD_KEY,'z',0,0,0);AW_MdQueue(&m,&e,now);
    e=ev(AW_MD_CHECK,0,0,9,0);AW_MdQueue(&m,&e,now);
    now+=FRAME;n=AW_MdFrame(&m,now,out,8);
    assert(n==2 && out[0].key=='z' && out[1].tag==9 && !m.count);
    for(i=0;i<5;i++){now+=FRAME;assert(!AW_MdFrame(&m,now,out,8));}
    puts("watchpace: a half turn in 1.5 s within each frame's share, the short way, up and down, one frame with the pace "
         "off, a turn or a walk's own, the rate under the turn keys, the words and their reading pause, the pause in "
         "the menu delay's queue on a press, a key and a check, nothing changed without one");
    return 0;
}
