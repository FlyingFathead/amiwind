/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of locks, traps and tools (aw_security.h), pure: no engine state, host tested (tests/aga_security_test.c).
 * Read in OpenMW 0.53 (not copied): apps/openmw/mwmechanics/security.cpp pickLock 51-53 and probeTrap 101-103 (the
 * chances), 58-72 and 108-123 (the roll), spelleffects.cpp 1269-1322 (Lock and Open), mechanicsmanagerimp.cpp 954-965
 * (unlockAttempted), creaturestats.cpp getFatigueTerm. */
#include <string.h>
#include "aw_security.h"

void AW_SecurityDefaults(aw_security_settings_t *s){
    s->pick_lock_mult=-1;s->trap_cost_mult=0;s->repair_amount_mult=3;s->fatigue_base=1.25f;s->fatigue_mult=.5f;
}
int AW_SecuritySetting(aw_security_settings_t *s,const char *name,float value){
    if(!(value==value))return 0;
    if(!strcmp(name,"fPickLockMult"))s->pick_lock_mult=value;
    else if(!strcmp(name,"fTrapCostMult"))s->trap_cost_mult=value;
    else if(!strcmp(name,"fRepairAmountMult"))s->repair_amount_mult=value;
    else if(!strcmp(name,"fFatigueBase"))s->fatigue_base=value;
    else if(!strcmp(name,"fFatigueMult"))s->fatigue_mult=value;
    else return 0;
    return 1;
}
float AW_SecurityFatigueTerm(const aw_security_settings_t *s,float current,float maximum){
    float share=maximum>=1?current/maximum:1;   /* a maximum whose whole part is 0 counts as full */
    if(!(share>0))share=0;
    return s->fatigue_base-s->fatigue_mult*(1-share);
}
float AW_SecurityPickChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                            float fatigue_term,int level){
    float x=.2f*agility+.1f*luck+security;
    x*=quality*fatigue_term;
    return x+s->pick_lock_mult*(float)level;
}
float AW_SecurityProbeChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                             float fatigue_term,int cost){
    float x=.2f*agility+.1f*luck+security;
    x+=s->trap_cost_mult*(float)cost;
    return x*quality*fatigue_term;
}
int AW_SecurityRoll(float chance,int roll){
    if(!(chance>0))return AW_SEC_IMPOSSIBLE;
    return (float)roll<=chance?AW_SEC_SUCCESS:AW_SEC_FAIL;
}
int AW_SecurityOpen(int level,int locked,int magnitude){
    if(level>magnitude)return AW_OPEN_FAILS;
    return locked?AW_OPEN_UNLOCKS:AW_OPEN_NOTHING;
}
int AW_SecurityLock(int level,int magnitude){return level<magnitude;}
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70 (aw_security.h): the bolt gets to the lock's point along its line in this step, or
 * the world stops it no further short of that point than the slack (the lock's collision before its drawn face) */
int AW_SecurityBoltReaches(float flown,float step,int stopped,float distance){
    if(!(distance>=0) || !(flown>=0) || !(step>=0))return 0;      /* also not a number */
    if(flown+step>=distance)return 1;
    return stopped && flown+step+AW_SEC_BOLT_SLACK>=distance;
}
int AW_SecurityTrespass(int owned,int level,int original,int trapped){
    return owned && (level!=0 || original!=0 || trapped);
}
int AW_SecurityUsesLeft(float share,int uses){
    int left;
    if(uses<=0 || !(share>0))return 0;
    if(share>1)share=1;
    left=(int)(share*(float)uses+.5f);
    return left<0?0:left>uses?uses:left;
}
float AW_SecurityUsesShare(int left,int uses){
    if(uses<=0 || left<=0)return 0;
    return left>=uses?1.0f:(float)left/(float)uses;
}
/* REPAIR-WITH-TOOLS-70 (repair.cpp 37-62) */
float AW_SecurityRepairChance(float strength,float luck,float armorer,float fatigue_term){
    return (.1f*strength+.1f*luck+armorer)*fatigue_term;
}
int AW_SecurityRepairAmount(const aw_security_settings_t *s,float quality,int roll){
    float y=s->repair_amount_mult*quality*(float)roll;
    return y>=100000?100000:y>=1?(int)y:1;
}
int AW_SecurityRepaired(int now,int amount,int max){
    long sum;
    if(now<0)now=0;
    sum=(long)now+(long)amount;
    return sum>max?max:(int)sum;
}
/* GEAR-DURABILITY-REPAIR-PLAY-73: what the repair window's line shows (aw_security.h) */
static int highest_roll(float chance){        /* the highest roll 0..99 at or below CHANCE; -1: none */
    if(!(chance>=0))return -1;                /* also not a number */
    return chance>=99?99:(int)chance;         /* the whole part: a roll is a whole number */
}
int AW_SecurityRepairPercent(float chance){return highest_roll(chance)+1;}
int AW_SecurityRepairMost(const aw_security_settings_t *s,float quality,float chance){
    int r=highest_roll(chance);
    return r<0?0:AW_SecurityRepairAmount(s,quality,r);
}
int AW_SecurityFatiguePercent(float current,float maximum){
    float share=maximum>=1?current/maximum:1;   /* as AW_SecurityFatigueTerm: a maximum whose whole part is 0 is full */
    if(!(share>0))return 0;
    return share>=1?100:(int)(share*100+.5f);
}
