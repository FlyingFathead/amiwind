/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg menudelay's queue (engine/aga/src/aw_menudelay_rules.c, DBG-MENUSPEED-75): the words, today's speed while off, a
 * key press after the delay, a glide whose parts add up to the move and take the delay, a button's release in the next
 * frame, a check right after the input before it, the order kept, the held seconds, the delay turned off with inputs
 * waiting, a full queue. Frames of 1/50 s, as a PAL Amiga's. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/aw_menudelay.h"

#define FRAME 0.02
static aw_md_t m;
static double now;
static aw_md_act_t out[8];

static aw_md_event_t ev(int kind,int key,int down,int dx,int dy,int tag)
{
    aw_md_event_t e;memset(&e,0,sizeof(e));
    e.kind=(unsigned char)kind;e.key=key;e.down=(unsigned char)down;e.dx=dx;e.dy=dy;e.tag=tag;
    return e;
}
static int step(void){now+=FRAME;return AW_MdFrame(&m,now,out,8);}

int main(void)
{
    char why[120],line[300];int ms=-1,n,i,frames,sx,sy;aw_md_event_t e;

    /* the words */
    assert(AW_MdParse("",&ms,why,sizeof why)==0 && ms==-1);
    assert(AW_MdParse("off",&ms,why,sizeof why)==1 && ms==0);
    assert(AW_MdParse("400",&ms,why,sizeof why)==1 && ms==400);
    assert(AW_MdParse("0",&ms,why,sizeof why)==1 && ms==0);
    assert(AW_MdParse("10000",&ms,why,sizeof why)==1 && ms==10000);
    assert(AW_MdParse("10001",&ms,why,sizeof why)==-1 && strstr(why,"over the 10000 ms limit"));
    assert(AW_MdParse("fast",&ms,why,sizeof why)==-1 && strstr(why,"no number"));
    assert(AW_MdParse("-5",&ms,why,sizeof why)==-1);

    /* off (the default): an input goes at once; nothing is held */
    memset(&m,0,sizeof m);now=10;
    assert(AW_MdImmediate(&m));
    AW_MdStatus(&m,line,sizeof line);assert(strstr(line,"Menu delay: off (") && strstr(line,"not saved"));

    /* 400 ms: a key press waits 400 ms (20 frames) after it was queued, then goes whole, once */
    AW_MdSetDelay(&m,400);assert(!AW_MdImmediate(&m));
    e=ev(AW_MD_KEY,'h',0,0,0,7);assert(AW_MdQueue(&m,&e,now));
    for(frames=1;;frames++){n=step();if(n)break;assert(frames<100);}
    assert(n==1 && out[0].kind==AW_MD_KEY && out[0].key=='h' && out[0].last && out[0].tag==7);
    assert(frames>=20 && frames<=21);
    assert(!m.count && m.held>=0.4-1e-9 && m.held<=0.42+1e-9);
    for(i=0;i<5;i++)assert(!step());   /* nothing more */
    AW_MdStatus(&m,line,sizeof line);assert(strstr(line,"Menu delay: 400 ms before each scripted window key press"));

    /* a glide of 120 50 over 400 ms: parts in every frame, none larger than the frame's share, adding up to the move */
    e=ev(AW_MD_MOVE,0,0,120,50,1);assert(AW_MdQueue(&m,&e,now));
    sx=sy=0;
    for(frames=1;frames<100;frames++){
        n=step();
        for(i=0;i<n;i++){assert(out[i].kind==AW_MD_MOVE);sx+=out[i].dx;sy+=out[i].dy;
                          assert(out[i].dx<=7 && out[i].dy<=4);}   /* 120/20 frames = 6 a frame (rounded) */
        if(n && out[n-1].last)break;
        assert(!m.count || sx<120);
    }
    assert(sx==120 && sy==50 && frames>=20 && frames<=21);

    /* a press rests the delay on the target; its release comes in the next frame; a check right after the release */
    e=ev(AW_MD_BUTTON,1001,1,0,0,2);AW_MdQueue(&m,&e,now);
    e=ev(AW_MD_BUTTON,1001,0,0,0,3);AW_MdQueue(&m,&e,now);
    e=ev(AW_MD_CHECK,0,0,0,0,9);AW_MdQueue(&m,&e,now);
    for(frames=1;;frames++){n=step();if(n)break;assert(frames<100);}
    assert(n==1 && out[0].kind==AW_MD_BUTTON && out[0].down==1 && frames>=20);
    n=step();
    assert(n==2 && out[0].kind==AW_MD_BUTTON && out[0].down==0 && out[1].kind==AW_MD_CHECK && out[1].tag==9);
    assert(!m.count);

    /* the order kept: shifted capital, a key, a check: each key its own wait, the check at once after the second */
    e=ev(AW_MD_KEY,'h',0,0,0,0);e.shift=1;AW_MdQueue(&m,&e,now);
    e=ev(AW_MD_KEY,'o',0,0,0,0);AW_MdQueue(&m,&e,now);
    e=ev(AW_MD_CHECK,0,0,0,0,4);AW_MdQueue(&m,&e,now);
    {int got=0,at1=0,at2=0;
     for(frames=1;frames<100 && got<3;frames++){
         n=step();
         for(i=0;i<n;i++){
             if(got==0){assert(out[i].key=='h' && out[i].shift);at1=frames;}
             if(got==1){assert(out[i].key=='o' && !out[i].shift);at2=frames;}
             if(got==2){assert(out[i].kind==AW_MD_CHECK && out[i].tag==4 && frames==at2);}
             got++;
         }
     }
     assert(got==3 && at2-at1>=20);}

    /* the delay turned off with inputs waiting: they all go in the next frame, in their order */
    for(i=0;i<3;i++){e=ev(AW_MD_KEY,'a'+i,0,0,0,0);AW_MdQueue(&m,&e,now);}
    assert(!step());
    AW_MdSetDelay(&m,0);
    assert(!AW_MdImmediate(&m));   /* still waiting: a new input goes behind them */
    n=step();
    assert(n==3 && out[0].key=='a' && out[1].key=='b' && out[2].key=='c' && !m.count && AW_MdImmediate(&m));

    /* held seconds only while something waits */
    {double h=m.held;for(i=0;i<10;i++)step();assert(m.held==h);}

    /* a full queue refuses; a clear drops what waits and keeps the delay */
    AW_MdSetDelay(&m,250);
    for(i=0;i<AW_MD_QUEUE;i++){e=ev(AW_MD_KEY,'x',0,0,0,0);assert(AW_MdQueue(&m,&e,now));}
    e=ev(AW_MD_KEY,'y',0,0,0,0);assert(!AW_MdQueue(&m,&e,now));
    AW_MdClear(&m);assert(!m.count && m.ms==250);
    AW_MdSetDelay(&m,99999);assert(m.ms==AW_MD_MAX_MS);

    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2: a hold over frames (a walk held for its fight back and rest): the held
     * clock counts it as the time passes, renewed each frame; nested holds, the seconds another pause gives and the
     * queue's own waiting inside it count once; its release ends it there; one nobody renews ends after
     * AW_MD_HOLD_STALE. Fails on ec750c5199, which had no such hold (the time given at the release only) */
    {double h,t;
     memset(&m,0,sizeof m);now=100;AW_MdSetDelay(&m,400);
     h=AW_MdHeldNow(&m,now);assert(h==0 && !m.holders);
     AW_MdHold(&m,1u,1,now);
     for(i=0;i<50;i++){now+=FRAME;assert(AW_MdHeldNow(&m,now)-h<=(i+1)*FRAME+1e-9);AW_MdHold(&m,1u,1,now);}
     assert(AW_MdHeldNow(&m,now)-h>1.0-1e-9 && AW_MdHeldNow(&m,now)-h<1.0+1e-9);   /* 50 frames: 1 s, as it passed */
     /* nested: a second holder for 0.5 s, a pause's seconds and the queue waiting, all inside: still one second a second */
     t=AW_MdHeldNow(&m,now);
     AW_MdHold(&m,2u,1,now);
     e=ev(AW_MD_KEY,'z',0,0,0,0);assert(AW_MdQueue(&m,&e,now));
     for(i=0;i<25;i++){
         now+=FRAME;AW_MdHeldAdd(&m,FRAME);n=AW_MdFrame(&m,now,out,8);(void)n;
         AW_MdHold(&m,1u,1,now);AW_MdHold(&m,2u,1,now);
     }
     AW_MdHold(&m,2u,0,now);
     assert(AW_MdHeldNow(&m,now)-t>0.5-1e-9 && AW_MdHeldNow(&m,now)-t<0.5+1e-9);   /* 0.5 s, not 0.5 x 4 */
     /* the outer one let go: nothing more counts while nothing waits */
     AW_MdClear(&m);AW_MdHold(&m,1u,0,now);t=AW_MdHeldNow(&m,now);
     for(i=0;i<10;i++)step();
     assert(AW_MdHeldNow(&m,now)==t && !m.holders);
     /* ... and AW_MdHeldAdd counts again with no hold on */
     AW_MdHeldAdd(&m,.3);assert(AW_MdHeldNow(&m,now)-t>.3-1e-9 && AW_MdHeldNow(&m,now)-t<.3+1e-9);
     /* a key waiting through a hold: the hold's 0.2 s, then the queue's own frame from the release, never over the
      * hold again */
     e=ev(AW_MD_KEY,'q',0,0,0,0);AW_MdQueue(&m,&e,now);t=AW_MdHeldNow(&m,now);
     AW_MdHold(&m,1u,1,now);now+=.2;AW_MdHold(&m,1u,0,now);
     now+=FRAME;AW_MdFrame(&m,now,out,8);
     assert(AW_MdHeldNow(&m,now)-t>.2+FRAME-1e-9 && AW_MdHeldNow(&m,now)-t<.2+FRAME+1e-9);
     AW_MdClear(&m);
     /* a hold nobody renews: counted to its last renewal and AW_MD_HOLD_STALE, then over */
     t=AW_MdHeldNow(&m,now);AW_MdHold(&m,1u,1,now);
     now+=AW_MD_HOLD_STALE*3;
     assert(AW_MdHeldNow(&m,now)-t>AW_MD_HOLD_STALE-1e-9 && AW_MdHeldNow(&m,now)-t<AW_MD_HOLD_STALE+1e-9 && !m.holders);
     /* holder 0 does nothing */
     AW_MdHold(&m,0u,1,now);assert(!m.holders);
     /* round 4 (the review of 39d1b79b52): a hold renewed every frame, the clock read first in each frame, with one frame
      * of 3 s among frames of 1/50 s (past AW_MD_HOLD_STALE): counted whole, 3 s, and still on after it. Fails on
      * 0bb5cda68e, which had no frame count (AW_MdHoldAt): that frame ended the hold after 1 s of it */
     {unsigned long f=1000;
      AW_MdClear(&m);AW_MdHoldAt(&m,1u,1,now,f);
      for(i=0;i<10;i++){now+=FRAME;f++;AW_MdHeldNowAt(&m,now,f);AW_MdHoldAt(&m,1u,1,now,f);}
      t=AW_MdHeldNowAt(&m,now,f);
      now+=3.0;f++;   /* the long frame */
      assert(AW_MdHeldNowAt(&m,now,f)-t>3.0-1e-9 && AW_MdHeldNowAt(&m,now,f)-t<3.0+1e-9 && m.holders);
      AW_MdHoldAt(&m,1u,1,now,f);
      now+=FRAME;f++;assert(AW_MdHeldNowAt(&m,now,f)-t>3.0+FRAME-1e-9 && m.holders);
      AW_MdHoldAt(&m,1u,1,now,f);
      /* ... and one no frame renews: two frames on, the stale span from the last frame that saw it, then over */
      t=AW_MdHeldNowAt(&m,now,f);
      now+=3.0;f+=2;
      assert(AW_MdHeldNowAt(&m,now,f)-t>AW_MD_HOLD_STALE-1e-9 && AW_MdHeldNowAt(&m,now,f)-t<AW_MD_HOLD_STALE+1e-9 &&
             !m.holders);
      AW_MdHoldAt(&m,0u,1,now,f);assert(!m.holders);}}
    puts("menudelay: the words, off at once, a key after the delay, a glide adding up, press rest and release, "
         "the order, off with inputs waiting, held seconds, a full queue; a hold over frames counted as it passes, once");
    return 0;
}
