/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of locks, traps and tools (engine/aga/src/aw_security_rules.c; aw_security.h), against numbers worked out
 * by hand from the original's rules as OpenMW 0.53 reads them (mwmechanics/security.cpp pickLock 51-72 and probeTrap
 * 101-123, spelleffects.cpp 1269-1322, mechanicsmanagerimp.cpp unlockAttempted 954-965, creaturestats.cpp
 * getFatigueTerm). LOCKPICK-OPEN-67, LOCKED-CONTAINERS-NEVER-OPEN-67, TRAPS-WHEN-OPENED-63. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_security.h"

static int near(float a,float b){return fabsf(a-b)<1e-3f;}

/* GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: the pick chance near 0, against OpenMW's single precision arithmetic
 * (security.cpp 51-53: each step a float). Rested (fatigue term 1.25), the game's picks; the values are exact: 0, and a
 * step of the lock's float either side (2^-18 = 0.000003814697265625, 2^-19 = 0.0000019073486328125). As the JIT FPU of
 * an emulator runs the 68040 code without rounding between the steps (tests/test_security.py builds this file once that
 * way too, AW_TEST_X87), the same inputs gave 0.000000358, 0.000000186, 0.000000231 and -0.00000097. */
static const struct {const char *where;float agility,luck,security,quality;int level;float chance;int roll,result;} edge[]={
    {"below",82,28,16,1.0f,44,-3.814697265625e-06f,0,AW_SEC_IMPOSSIBLE},
    {"at",30,40,6,1.0f,20,0,0,AW_SEC_IMPOSSIBLE},                       /* the v0.0.74-dev6 gym's both workout */
    {"above",20,84,6,1.0f,23,1.9073486328125e-06f,0,AW_SEC_SUCCESS},   /* roll 0 is at or below it */
    {"above",20,84,6,1.0f,23,1.9073486328125e-06f,1,AW_SEC_FAIL},
    {"above, master's pick",84,22,5,1.3f,39,3.814697265625e-06f,1,AW_SEC_FAIL},
};
/* the old rule's arithmetic, unrounded between its steps, on inputs the compiler cannot fold: the control that this build
 * keeps them (the x87 build: 0.000000186 > 0) or rounds them (the host's own: exactly 0) */
static volatile float in[6]={30,40,6,1.0f,1.25f,20};
static float unrounded(void){
    float x=.2f*in[0]+.1f*in[1]+in[2];
    x*=in[3]*in[4];
    return x+(-1.0f)*in[5];
}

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
    /* GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: near 0 the class is OpenMW's, in this build and in the x87 one */
#ifdef AW_TEST_X87
    assert(unrounded()>0);    /* the build keeps the steps unrounded, as the emulator's JIT FPU did */
#else
    assert(unrounded()==0);
#endif
    {int i;
     for(i=0;i<(int)(sizeof(edge)/sizeof(edge[0]));i++){
         float c=AW_SecurityPickChance(&s,edge[i].agility,edge[i].luck,edge[i].security,edge[i].quality,ft,edge[i].level);
         int r=AW_SecurityRoll(c,edge[i].roll);
         if(c!=edge[i].chance || r!=edge[i].result){
             printf("pick chance %s 0 (Agility %g, Luck %g, Security %g, quality %.9g, lock %d): %.9g gives %d at roll %d, "
                    "the original's %.9g gives %d\n",edge[i].where,edge[i].agility,edge[i].luck,edge[i].security,
                    edge[i].quality,edge[i].level,c,r,edge[i].roll,edge[i].chance,edge[i].result);
             return 1;
         }
     }}
    /* the roll: at or below the chance passes; a chance of 0 or less is impossible (no roll) */
    assert(AW_SecurityRoll(5,5)==AW_SEC_SUCCESS && AW_SecurityRoll(5,0)==AW_SEC_SUCCESS && AW_SecurityRoll(5,6)==AW_SEC_FAIL);
    assert(AW_SecurityRoll(0,0)==AW_SEC_IMPOSSIBLE && AW_SecurityRoll(-5,0)==AW_SEC_IMPOSSIBLE);
    assert(AW_SecurityRoll(175,99)==AW_SEC_SUCCESS && AW_SecurityRoll(99.5f,99)==AW_SEC_SUCCESS);
    /* probeTrap: (0.2 x 50 + 0.1 x 40 + 30 + 0 x cost) x 1.0 x 1.25 = 55, whatever the spell's cost in the masters */
    assert(near(AW_SecurityProbeChance(&s,50,40,30,1.0f,ft,100),55));
    /* x *= quality x fatigue term (probeTrap 103), in that order: a journeyman's probe (0.75) at fatigue 30 of 100 (term
     * 0.9) with Agility 20, Luck 20, Security 34: 40 x (0.75 x 0.9) = 26.999998, roll 27 fails; (40 x 0.75) x 0.9 = 27
     * would pass it */
    {float c=AW_SecurityProbeChance(&s,20,20,34,.75f,AW_SecurityFatigueTerm(&s,30,100),0);
     if(c!=26.9999980926513671875f || AW_SecurityRoll(c,27)!=AW_SEC_FAIL){
         printf("probe chance %.9g, the original's 26.9999981 (roll 27 fails)\n",c);return 1;}}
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
    /* REPAIR-AMOUNT-EXTENDED-PRECISION-75: every tool of the masters (Repair Prongs 0.5, the Apprentice's 0.8,
     * Journeyman's 1.0, Master's 1.3 and Grandmaster's 1.7 Hammers, Sirollus Saccus' Hammer 2.0) at every roll 0..99,
     * against OpenMW's arithmetic (repair.cpp 57: fRepairAmountMult x quality, then x the roll, each a float, the whole
     * part, at least 1), its steps rounded here through volatile floats; in the x87 build too. Unrounded, 3 x 1.3 x 10
     * is 38.9999986, which the 68k's fintrz cuts to 38 where the JIT keeps it in a register; this host's x87 build turns
     * a float into a whole number through a single-precision store (cvttss2si), which rounds it to 39 first, so the old
     * rule passed here too: tests/test_security.py checks the rounding of each step in the source */
    assert(AW_SecurityRepairAmount(&s,1.3f,10)==39);
    {static volatile float quality[6]={.5f,.8f,1.0f,1.3f,1.7f,2.0f};volatile float a,b;int q,r,want;
     for(q=0;q<6;q++)for(r=0;r<100;r++){
         a=s.repair_amount_mult*quality[q];b=a*(float)r;want=b>=1?(int)b:1;
         if(AW_SecurityRepairAmount(&s,quality[q],r)!=want){
             printf("repair amount, quality %.9g, roll %d: %d, the original's %d\n",quality[q],r,
                    AW_SecurityRepairAmount(&s,quality[q],r),want);
             return 1;
         }
     }}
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
    /* LOCK-TRAP-PROMPT-WORDS-75: the action line of a locked or trapped door or container, one state each (the code
     * before had no such rule: a locked one read "Locked", a hinged door "Open: E" or "Close: E", whatever was carried
     * or readied) */
    {static const struct {int locked,trapped,key,tool,action;const char *line;} words[]={
         {1,0,0,AW_LOCK_TOOL_NONE,AW_LOCK_ACT_OPEN,"E: Open"},              /* locked: the use, the status line says it */
         {1,0,1,AW_LOCK_TOOL_NONE,AW_LOCK_ACT_UNLOCK,"E: Unlock"},          /* locked, its key carried */
         {1,0,0,AW_LOCK_TOOL_PICK,AW_LOCK_ACT_PICK,"Mouse1: Pick lock"},    /* a lockpick readied */
         {0,1,0,AW_LOCK_TOOL_PROBE,AW_LOCK_ACT_DISARM,"Mouse1: Disarm trap"},   /* a probe readied on a trap */
         {0,1,0,AW_LOCK_TOOL_NONE,AW_LOCK_ACT_OPEN,"E: Open"},              /* trapped: E opens it (and springs it) */
         {1,1,0,AW_LOCK_TOOL_NONE,AW_LOCK_ACT_OPEN,"E: Open"},              /* both */
         {1,1,0,AW_LOCK_TOOL_PICK,AW_LOCK_ACT_PICK,"Mouse1: Pick lock"},    /* both, the pick on the lock */
         {1,1,0,AW_LOCK_TOOL_PROBE,AW_LOCK_ACT_DISARM,"Mouse1: Disarm trap"},   /* both, the probe on the trap */
         {1,1,1,AW_LOCK_TOOL_PICK,AW_LOCK_ACT_UNLOCK,"E: Unlock"},          /* the key wins: it takes the trap too */
         {1,1,1,AW_LOCK_TOOL_PROBE,AW_LOCK_ACT_UNLOCK,"E: Unlock"},
         {0,0,0,AW_LOCK_TOOL_PICK,AW_LOCK_ACT_OPEN,"E: Open"},              /* nothing for the pick to do */
         {0,1,0,AW_LOCK_TOOL_PICK,AW_LOCK_ACT_OPEN,"E: Open"},              /* a pick on a trap: no work for it */
         {1,0,0,AW_LOCK_TOOL_PROBE,AW_LOCK_ACT_OPEN,"E: Open"},             /* a probe on a lock: none either */
         {0,1,1,AW_LOCK_TOOL_NONE,AW_LOCK_ACT_OPEN,"E: Open"}};             /* unlocked: nothing to unlock */
     char line[40];int i;
     for(i=0;i<(int)(sizeof(words)/sizeof(words[0]));i++){
         int a=AW_SecurityLockAction(words[i].locked,words[i].trapped,words[i].key,words[i].tool);
         if(a!=words[i].action || !AW_SecurityLockLine(a,"Open","E","Mouse1",line,sizeof(line)) || strcmp(line,words[i].line)){
             printf("lock words %d: action %d line \"%s\", wanted %d \"%s\"\n",i,a,line,words[i].action,words[i].line);
             return 1;
         }
     }
     /* the use's own word: an open hinged door */
     assert(AW_SecurityLockLine(AW_LOCK_ACT_OPEN,"Close","E","Mouse1",line,sizeof(line)) && !strcmp(line,"E: Close"));
     /* the keys as bound: another use key; no key bound to either: the action's name stands in */
     assert(AW_SecurityLockLine(AW_LOCK_ACT_UNLOCK,"Open","F","Mouse1",line,sizeof(line)) && !strcmp(line,"F: Unlock"));
     assert(AW_SecurityLockLine(AW_LOCK_ACT_OPEN,"Open",NULL,"Mouse1",line,sizeof(line)) && !strcmp(line,"Use: Open"));
     assert(AW_SecurityLockLine(AW_LOCK_ACT_PICK,"Open","E","",line,sizeof(line)) && !strcmp(line,"Attack: Pick lock"));
     assert(AW_SecurityLockLine(AW_LOCK_ACT_DISARM,"Open","E",NULL,line,sizeof(line)) && !strcmp(line,"Attack: Disarm trap"));
     /* no room, no word for the use, an unknown action: nothing written */
     assert(!AW_SecurityLockLine(AW_LOCK_ACT_PICK,"Open","E","Mouse1",line,17) && !line[0]);
     assert(AW_SecurityLockLine(AW_LOCK_ACT_PICK,"Open","E","Mouse1",line,18) && !strcmp(line,"Mouse1: Pick lock"));
     assert(!AW_SecurityLockLine(AW_LOCK_ACT_OPEN,NULL,"E","Mouse1",line,sizeof(line)) && !line[0]);
     assert(!AW_SecurityLockLine(AW_LOCK_ACT_OPEN,"","E","Mouse1",line,sizeof(line)) && !line[0]);
     assert(!AW_SecurityLockLine(9,"Open","E","Mouse1",line,sizeof(line)) && !line[0]);
     assert(!AW_SecurityLockLine(AW_LOCK_ACT_UNLOCK,"Open","E","Mouse1",NULL,8));}
    printf("security rules ok\n");
    return 0;
}
