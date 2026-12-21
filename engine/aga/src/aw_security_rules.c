/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of locks, traps and tools (aw_security.h), pure: no engine state, host tested (tests/aga_security_test.c).
 * Read in OpenMW 0.53 (not copied): apps/openmw/mwmechanics/security.cpp pickLock 51-53 and probeTrap 101-103 (the
 * chances), 58-72 and 108-123 (the roll), spelleffects.cpp 1269-1322 (Lock and Open), mechanicsmanagerimp.cpp 954-965
 * (unlockAttempted), creaturestats.cpp getFatigueTerm. */
#include <string.h>
#include "aw_security.h"

/* GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: OpenMW works these rules out in single precision, each step rounded to a
 * float, and near a class's edge the rounding decides it: Agility 30, Luck 40, Security 6, a pick of quality 1 and a
 * fatigue term of 1.25 at a level 20 lock give exactly 0, too complex. The 68040's FSADD and FSMUL round each step
 * themselves, and so does an emulator's interpreter, but an emulator's JIT FPU keeps the extended result unless its
 * strict setting is on (FS-UAE 3.1.66 jit/compemu_fpp.cpp FSADD and FSMUL, fpu_strict off by default): there the same
 * try came out 0.000000186, a roll that fails, as soon as the code ran compiled. A store to memory rounds a value to a
 * float on every one of them (FMOVE.S to memory), so each step goes through one: the result is the original's on the
 * real 68040, in the interpreter and in the JIT alike. */
static float single(float v){volatile float r=v;return r;}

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
    float share=maximum>=1?single(current/maximum):1;   /* a maximum whose whole part is 0 counts as full */
    if(!(share>0))share=0;
    return single(s->fatigue_base-single(s->fatigue_mult*single(1-share)));
}
/* 0.2 AGILITY + 0.1 LUCK + SECURITY, step by step as security.cpp 51 and 101 */
static float base_of(float agility,float luck,float security){
    return single(single(single(.2f*agility)+single(.1f*luck))+security);
}
float AW_SecurityPickChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                            float fatigue_term,int level){
    float x=base_of(agility,luck,security);
    x=single(x*single(quality*fatigue_term));
    return single(x+single(s->pick_lock_mult*(float)level));
}
float AW_SecurityProbeChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                             float fatigue_term,int cost){
    float x=base_of(agility,luck,security);
    x=single(x+single(s->trap_cost_mult*(float)cost));
    return single(x*single(quality*fatigue_term));   /* x *= quality x fatigue term (probeTrap 103), not (x x q) x t */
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
    return single(single(single(single(.1f*strength)+single(.1f*luck))+armorer)*fatigue_term);   /* as the chances above */
}
/* REPAIR-AMOUNT-EXTENDED-PRECISION-75: (fRepairAmountMult x quality) x the roll, each step a float (repair.cpp 57), as
 * the chances above: unrounded, 3 x 1.3 (a Master's Hammer) x 10 is 38.9999986, cut to 38; the original's is 39 */
int AW_SecurityRepairAmount(const aw_security_settings_t *s,float quality,int roll){
    float y=single(single(s->repair_amount_mult*quality)*(float)roll);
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
/* LOCK-TRAP-PROMPT-WORDS-75: the action line of a locked or trapped door or container (aw_security.h) */
int AW_SecurityLockAction(int locked,int trapped,int key,int tool){
    if(locked && key)return AW_LOCK_ACT_UNLOCK;                      /* the key: the lock and its trap at one use */
    if(locked && tool==AW_LOCK_TOOL_PICK)return AW_LOCK_ACT_PICK;
    if(trapped && tool==AW_LOCK_TOOL_PROBE)return AW_LOCK_ACT_DISARM;
    return AW_LOCK_ACT_OPEN;
}
int AW_SecurityLockLine(int action,const char *word,const char *use,const char *attack,char *line,int size){
    const char *say,*key;size_t k,w;
    if(!line || size<1)return 0;
    line[0]=0;
    if(!use || !use[0])use="Use";
    if(!attack || !attack[0])attack="Attack";
    switch(action){
    case AW_LOCK_ACT_OPEN:key=use;say=word?word:"";break;
    case AW_LOCK_ACT_UNLOCK:key=use;say="Unlock";break;
    case AW_LOCK_ACT_PICK:key=attack;say="Pick lock";break;
    case AW_LOCK_ACT_DISARM:key=attack;say="Disarm trap";break;
    default:return 0;
    }
    k=strlen(key);w=strlen(say);
    if(!w || k+2+w+1>(size_t)size)return 0;
    memcpy(line,key,k);memcpy(line+k,": ",2);memcpy(line+k+2,say,w+1);
    return 1;
}
