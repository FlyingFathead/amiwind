/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of locks, traps and tools (engine/aga/src/aw_security_rules.c; aw_security.h), against numbers worked out
 * by hand from the original's rules as OpenMW 0.53 reads them (mwmechanics/security.cpp pickLock 51-72 and probeTrap
 * 101-123, spelleffects.cpp 1269-1322, mechanicsmanagerimp.cpp unlockAttempted 954-965, creaturestats.cpp
 * getFatigueTerm). LOCKPICK-OPEN-67, LOCKED-CONTAINERS-NEVER-OPEN-67, TRAPS-WHEN-OPENED-63. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "aw_security.h"

static int near(float a,float b){return fabsf(a-b)<1e-3f;}

int main(void){
    aw_security_settings_t s;float ft;
    AW_SecurityDefaults(&s);
    /* the masters' settings */
    assert(s.pick_lock_mult==-1 && s.trap_cost_mult==0 && s.repair_amount_mult==3 && near(s.fatigue_base,1.25f) &&
           near(s.fatigue_mult,.5f));
    /* the fatigue term: rested 1.25, exhausted .75, half way 1.0; a maximum of 0 counts as full; never below .75 */
    assert(near(AW_SecurityFatigueTerm(&s,100,100),1.25f) && near(AW_SecurityFatigueTerm(&s,0,100),.75f));
    assert(near(AW_SecurityFatigueTerm(&s,50,100),1.0f) && near(AW_SecurityFatigueTerm(&s,0,0),1.25f));
    assert(near(AW_SecurityFatigueTerm(&s,-20,100),.75f));
    ft=AW_SecurityFatigueTerm(&s,100,100);
    /* pickLock: (0.2 x 50 + 0.1 x 40 + 30) x 1.0 x 1.25 - 50 = 55 - 50 = 5 */
    assert(near(AW_SecurityPickChance(&s,50,40,30,1.0f,ft,50),5));
    /* the lock past it: 55 - 60 = -5, too complex */
    assert(near(AW_SecurityPickChance(&s,50,40,30,1.0f,ft,60),-5));
    /* a grandmaster's pick (quality 5) on a level 100 lock: 44 x 5 x 1.25 - 100 = 175 */
    assert(near(AW_SecurityPickChance(&s,50,40,30,5.0f,ft,100),175));
    /* tired: 44 x 1.0 x 0.75 - 30 = 3 */
    assert(near(AW_SecurityPickChance(&s,50,40,30,1.0f,AW_SecurityFatigueTerm(&s,0,100),30),3));
    /* the roll: at or below the chance passes; a chance of 0 or less is impossible (no roll) */
    assert(AW_SecurityRoll(5,5)==AW_SEC_SUCCESS && AW_SecurityRoll(5,0)==AW_SEC_SUCCESS && AW_SecurityRoll(5,6)==AW_SEC_FAIL);
    assert(AW_SecurityRoll(0,0)==AW_SEC_IMPOSSIBLE && AW_SecurityRoll(-5,0)==AW_SEC_IMPOSSIBLE);
    assert(AW_SecurityRoll(175,99)==AW_SEC_SUCCESS && AW_SecurityRoll(99.5f,99)==AW_SEC_SUCCESS);
    /* probeTrap: (0.2 x 50 + 0.1 x 40 + 30 + 0 x cost) x 1.0 x 1.25 = 55, whatever the spell's cost in the masters */
    assert(near(AW_SecurityProbeChance(&s,50,40,30,1.0f,ft,100),55));
    /* a game setting of the data file: fTrapCostMult 0.1 and a spell of cost 100: (44 + 10) x 1.25 = 67.5 */
    assert(AW_SecuritySetting(&s,"fTrapCostMult",.1f) && near(AW_SecurityProbeChance(&s,50,40,30,1.0f,ft,100),67.5f));
    assert(AW_SecuritySetting(&s,"fPickLockMult",-2) && near(AW_SecurityPickChance(&s,50,40,30,1.0f,ft,20),15));
    assert(!AW_SecuritySetting(&s,"fNotOneOfThem",1) && !AW_SecuritySetting(&s,"fPickLockMult",NAN) && s.pick_lock_mult==-2);
    AW_SecurityDefaults(&s);
    /* Open: a magnitude at or above the level unlocks a locked lock; at or above an unlocked one does nothing; below
     * it fails (the Open Lock Fail sound) */
    assert(AW_SecurityOpen(50,1,50)==AW_OPEN_UNLOCKS && AW_SecurityOpen(50,1,80)==AW_OPEN_UNLOCKS);
    assert(AW_SecurityOpen(50,1,49)==AW_OPEN_FAILS && AW_SecurityOpen(0,0,5)==AW_OPEN_NOTHING);
    /* Lock: only a magnitude above the level locks (to the magnitude) */
    assert(AW_SecurityLock(0,20) && !AW_SecurityLock(30,20) && !AW_SecurityLock(20,20));
    /* unlockAttempted: an owned lock that is, or ever was, locked, or a trapped one, is trespassing */
    assert(!AW_SecurityTrespass(0,50,50,1) && !AW_SecurityTrespass(1,0,0,0));
    assert(AW_SecurityTrespass(1,50,50,0) && AW_SecurityTrespass(1,0,50,0) && AW_SecurityTrespass(1,0,0,1));
    /* a tool's uses as its copy's condition share: 25 uses */
    assert(AW_SecurityUsesLeft(1,25)==25 && AW_SecurityUsesLeft(.96f,25)==24 && AW_SecurityUsesLeft(0,25)==0);
    assert(AW_SecurityUsesLeft(1.5f,25)==25 && AW_SecurityUsesLeft(.5f,0)==0 && AW_SecurityUsesLeft(NAN,25)==0);
    assert(near(AW_SecurityUsesShare(24,25),.96f) && AW_SecurityUsesShare(0,25)==0 && AW_SecurityUsesShare(25,25)==1);
    assert(AW_SecurityUsesShare(30,25)==1 && AW_SecurityUsesShare(3,0)==0);
    /* every use from full to the last, as the engine spends them: the share keeps the count exact */
    {int left=25;float share=1;
     while(left>0){assert(AW_SecurityUsesLeft(share,25)==left);left--;share=AW_SecurityUsesShare(left,25);}
     assert(AW_SecurityUsesLeft(share,25)==0);}
    /* REPAIR-WITH-TOOLS-70, Repair::repair: (0.1 x 50 + 0.1 x 40 + 30) x 1.25 = 48.75 */
    assert(near(AW_SecurityRepairChance(50,40,30,ft),48.75f) && near(AW_SecurityRepairChance(50,40,30,.75f),29.25f));
    /* the points: the whole part of fRepairAmountMult (3) x quality x the roll, at least 1 */
    assert(AW_SecurityRepairAmount(&s,1.5f,40)==180 && AW_SecurityRepairAmount(&s,1,0)==1 && AW_SecurityRepairAmount(&s,.5f,1)==1);
    assert(AW_SecurityRepairAmount(&s,2,7)==42 && AW_SecurityRepairAmount(&s,.25f,3)==2);   /* 2.25: its whole part */
    /* up to the full condition */
    assert(AW_SecurityRepaired(45,180,80)==80 && AW_SecurityRepaired(10,5,80)==15 && AW_SecurityRepaired(-3,5,80)==5);
    assert(AW_SecurityRepaired(80,1,80)==80);
    /* GEAR-DURABILITY-REPAIR-PLAY-73, the repair window's line: the chance in percent is the share of the rolls 0..99 at
     * or below it (48.75: the rolls 0..48, 49 %; exactly 48: 49 too, the roll 48 succeeds); none below 0, all from 99 on */
    assert(AW_SecurityRepairPercent(48.75f)==49 && AW_SecurityRepairPercent(48)==49 && AW_SecurityRepairPercent(0)==1);
    assert(AW_SecurityRepairPercent(-.5f)==0 && AW_SecurityRepairPercent(99)==100 && AW_SecurityRepairPercent(250)==100);
    assert(AW_SecurityRepairPercent(98.9f)==99 && AW_SecurityRepairPercent(NAN)==0);
    /* each percent against the roll itself: the rolls that pass AW_SecurityRoll's rule (at or below the chance) */
    {float c;int r,pass;
     for(c=-2;c<=102;c+=.25f){
         for(r=0,pass=0;r<100;r++)pass+=(float)r<=c;
         assert(AW_SecurityRepairPercent(c)==pass);
     }}
    /* the most one success restores: the amount of the highest roll that succeeds (3 x 1.5 x 48 = 216), 0 when none can */
    assert(AW_SecurityRepairMost(&s,1.5f,48.75f)==216 && AW_SecurityRepairMost(&s,1.5f,250)==AW_SecurityRepairAmount(&s,1.5f,99));
    assert(AW_SecurityRepairMost(&s,1,0)==1 && AW_SecurityRepairMost(&s,1,-1)==0 && AW_SecurityRepairMost(&s,2,NAN)==0);
    /* the fatigue share: rounded; empty 0, a maximum of 0 counts as full, never above 100 */
    assert(AW_SecurityFatiguePercent(100,100)==100 && AW_SecurityFatiguePercent(50,100)==50 && AW_SecurityFatiguePercent(0,100)==0);
    assert(AW_SecurityFatiguePercent(2,3)==67 && AW_SecurityFatiguePercent(0,0)==100 && AW_SecurityFatiguePercent(150,100)==100);
    assert(AW_SecurityFatiguePercent(-5,100)==0 && AW_SecurityFatiguePercent(NAN,100)==0);
    /* OPEN-SPELL-TARGET-BOLT-LOCKS-70: a Target bolt reaches the lock 300 units along its line when its step takes it
     * there, or when the world stops it at most AW_SEC_BOLT_SLACK (12) short of it; never well short, never before */
    assert(AW_SEC_BOLT_SLACK==12);
    assert(AW_SecurityBoltReaches(290,10,0,300) && AW_SecurityBoltReaches(250,60,0,300));     /* there in this step */
    assert(!AW_SecurityBoltReaches(250,40,0,300));                                           /* still flying */
    assert(AW_SecurityBoltReaches(250,40,1,300) && AW_SecurityBoltReaches(250,38,1,300));    /* stopped 10, 12 short */
    assert(!AW_SecurityBoltReaches(250,37,1,300) && !AW_SecurityBoltReaches(100,20,1,300));  /* stopped 13, 180 short */
    assert(AW_SecurityBoltReaches(0,0,1,5) && AW_SecurityBoltReaches(0,0,0,0));             /* a lock at the eye */
    assert(!AW_SecurityBoltReaches(0,10,1,NAN) && !AW_SecurityBoltReaches(NAN,10,1,300) && !AW_SecurityBoltReaches(0,NAN,1,0));
    assert(!AW_SecurityBoltReaches(0,10,1,-1));                                              /* no lock */
    printf("security rules ok\n");
    return 0;
}
