/* SPDX-License-Identifier: GPL-2.0-or-later
 * The movement rules as pure functions (aw_move.h; tests/aga_move_rules_test.c).
 * Rules from OpenMW 0.51 (files named in aw_move.h); independent code.
 */
#include <ctype.h>
#include <math.h>
#include <string.h>
#include "aw_move.h"

static const char *names[AW_MOVE_SETTING_COUNT]={
    "fMinWalkSpeed","fMaxWalkSpeed","fEncumberedMoveEffect","fBaseRunMultiplier","fAthleticsRunBonus",
    "fSwimRunBase","fSwimRunAthleticsMult","fSneakSpeedMultiplier","fEncumbranceStrMult",
    "fMinFlySpeed","fMaxFlySpeed",
    "fJumpAcrobaticsBase","fJumpAcroMultiplier","fJumpEncumbranceBase","fJumpEncumbranceMultiplier",
    "fJumpRunMultiplier","fJumpMoveBase","fJumpMoveMult",
    "fFatigueRunBase","fFatigueRunMult","fFatigueSwimWalkBase","fFatigueSwimWalkMult",
    "fFatigueSwimRunBase","fFatigueSwimRunMult","fFatigueSneakBase","fFatigueSneakMult",
    "fFatigueJumpBase","fFatigueJumpMult","fFatigueBase","fFatigueMult",
    "fFallDamageDistanceMin","fFallDistanceBase","fFallDistanceMult","fFallAcroBase","fFallAcroMult",
    "fWerewolfRunMult","fMinWalkSpeedCreature","fMaxWalkSpeedCreature"};
/* Morrowind.esm values of the same settings, in the same order. */
static const float originals[AW_MOVE_SETTING_COUNT]={
    100,200,.3f,1.75f,1, .5f,.1f,.75f,5, 5,300, 128,4,.5f,1, 1,.5f,.5f,
    5,2,2.5f,0, 7,0,1.5f,1.5f, 5,0,1.25f,.5f, 400,0,.07f,.25f,.01f, 1.3f, 5,300};

const char *AW_MoveSettingName(int index) {
    return index>=0 && index<AW_MOVE_SETTING_COUNT?names[index]:0;
}
int AW_MoveSettingIndex(const char *name) {
    int i;
    if(!name)return -1;
    for(i=0;i<AW_MOVE_SETTING_COUNT;i++){
        const char *a=names[i],*b=name;
        while(*a && (*a|32)==(*b|32)){a++;b++;}
        if(!*a && !*b)return i;
    }
    return -1;
}
int AW_MoveSettingSet(aw_move_settings_t *s,const char *name,float value) {
    int i=AW_MoveSettingIndex(name);
    if(i<0 || !(value==value))return 0;
    ((float *)s)[i]=value;return 1;
}
void AW_MoveSettingsDefault(aw_move_settings_t *s) {
    memcpy(s,originals,sizeof(originals));
}

/* DBG-NOBURDEN-62 (aw_move.h): no load in any rule while the debug mode is on */
void AW_MoveNoBurden(aw_move_inputs_t *in) {
    if(in)in->carried=in->burden=in->feather=0;
}
/* Npc::getCapacity: modified Strength x fEncumbranceStrMult. */
float AW_MoveCapacity(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    return in->strength*s->fEncumbranceStrMult;
}
/* Actor::getEncumbrance (carried - Feather + Burden, Burden ignored in godmode,
 * not below 0) over the capacity; Class::getNormalizedEncumbrance (0 when
 * nothing is carried, over capacity when the capacity is 0). */
float AW_MoveEncumbrance(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float weight=in->carried-in->feather+(in->godmode?0:in->burden),capacity=AW_MoveCapacity(s,in);
    /* Npc::getEncumbrance: in werewolf form nothing carried weighs (WEREWOLF-TRANSFORM-RULES-PARTIAL-68) */
    if(in->werewolf)return 0;
    if(weight<0)weight=0;
    if(weight==0)return 0;
    if(capacity<=0)return 1.000001f;
    return weight/capacity;
}
float AW_MoveWalkSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float walk=s->fMinWalkSpeed+.01f*in->speed*(s->fMaxWalkSpeed-s->fMinWalkSpeed);
    walk*=1-s->fEncumberedMoveEffect*AW_MoveEncumbrance(s,in);
    if(walk<0)walk=0;
    if(in->sneaking)walk*=s->fSneakSpeedMultiplier;
    return walk;
}
float AW_MoveRunSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    /* npc.cpp getMaxSpeed: a werewolf's run times fWerewolfRunMult (WEREWOLF-RUN-SPEED-63) while nothing is drawn (the
     * draw state Nothing: the claws put away, werewolf 1; readied, 2, the run is a man's) */
    return AW_MoveWalkSpeed(s,in)*(.01f*in->athletics*s->fAthleticsRunBonus+s->fBaseRunMultiplier)*
           (in->werewolf==1?s->fWerewolfRunMult:1);
}
float AW_MoveSwimSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float base=in->running?AW_MoveRunSpeed(s,in):AW_MoveWalkSpeed(s,in);
    return base*(1+.01f*in->swift_swim)*(s->fSwimRunBase+.01f*in->athletics*s->fSwimRunAthleticsMult);
}
/* WEREWOLF-PLAYER-NO-ATTACK-73 (aw_move.h): character.cpp 2516-2544, the WolfRun loop's rule */
int AW_MoveWolfRunSound(const aw_move_inputs_t *in,int moving) {
    return in && moving && in->werewolf==1 && !in->dead && !in->knocked && in->running && !in->sneaking && !in->swimming;
}
float AW_MoveMaxSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float e;
    if(in->paralyzed || in->knocked || in->dead)return 0;
    e=AW_MoveEncumbrance(s,in);
    if(e>1)return 0;
    if(in->levitate>0 && in->levitation_enabled){
        float fly=.01f*(in->speed+in->levitate);
        fly=s->fMinFlySpeed+fly*(s->fMaxFlySpeed-s->fMinFlySpeed);
        fly*=1-s->fEncumberedMoveEffect*e;
        return fly<0?0:fly;
    }
    if(in->swimming)return AW_MoveSwimSpeed(s,in);
    if(in->running && !in->sneaking)return AW_MoveRunSpeed(s,in);
    return AW_MoveWalkSpeed(s,in);
}
/* ACTOR-MECHANICS-USE-STATS-66 (aw_move.h) */
float AW_MoveActorSpeed(const aw_move_settings_t *s,int creature,int medium,float speed,float athletics,int running) {
    aw_move_inputs_t in;float base;
    if(speed<0)speed=0;
    if(medium==AW_MEDIUM_AIR){
        float fly=s->fMinFlySpeed+.01f*speed*(s->fMaxFlySpeed-s->fMinFlySpeed);
        return fly<0?0:fly;
    }
    memset(&in,0,sizeof(in));in.speed=speed;in.athletics=athletics;in.scale=1;
    if(creature)base=s->fMinWalkSpeedCreature+.01f*speed*(s->fMaxWalkSpeedCreature-s->fMinWalkSpeedCreature);
    else base=running?AW_MoveRunSpeed(s,&in):AW_MoveWalkSpeed(s,&in);
    /* actor.hpp getSwimSpeedImpl: the speed on foot x (fSwimRunBase + Athletics / 100 x fSwimRunAthleticsMult) */
    if(medium==AW_MEDIUM_WATER)base*=s->fSwimRunBase+.01f*athletics*s->fSwimRunAthleticsMult;
    return base;
}
/* ACTOR-MECHANICS-USE-STATS-66 row 23 (aw_move.h) */
float AW_MoveActorLoaded(const aw_move_settings_t *s,int creature,int medium,float base,float load) {
    float v=base;
    if(load>1)return 0;
    if(load>0 && (!creature || medium==AW_MEDIUM_AIR))v*=1-s->fEncumberedMoveEffect*load;
    return v<0?0:v;
}
int AW_MoveStrafing(float forward,float side) {
    return fabs(side)>fabs(forward)*2;
}
float AW_MoveCurrentSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in,float factor,int strafing) {
    float speed;
    if(factor<0)factor=0;
    if(factor>1)factor=1;
    speed=AW_MoveMaxSpeed(s,in)*factor;
    if(strafing)speed*=.75f;
    return speed*(in->scale>0?in->scale:1);
}
/* STORM-WALK-NOT-SLOWED-68 (aw_move.h): movementsolver.cpp 179-186, the velocity x (1 + mult x its cosine to the wind) */
float AW_MoveStormFactor(const float wind[2],const float velocity[3],float mult) {
    float length;
    if(!wind || !velocity)return 1;
    length=(float)sqrt((double)(velocity[0]*velocity[0]+velocity[1]*velocity[1]+velocity[2]*velocity[2]));
    if(!(length>0))return 1;
    return 1+mult*(wind[0]*velocity[0]+wind[1]*velocity[1])/length;
}
/* CreatureStats::getFatigueTerm. */
float AW_MoveFatigueTerm(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float normalised=in->fatigue_max>0?in->fatigue/in->fatigue_max:1;
    if(normalised<0)normalised=0;
    return s->fFatigueBase-s->fFatigueMult*(1-normalised);
}
/* x^g for x >= 0 with add, multiply and divide only (as mathlib.c Q_GammaPow, ENGINE-GAMMA-POW-35): the C library
 * pow executes FPU instructions the 68040 does not implement (tools/check_fpu_unimplemented.py fails the build).
 * A whole exponent (fJumpAcroMultiplier is 4 in the original settings) is exact; others use ln/exp series. */
static double move_pow(double x,double g) {
    const double ln2=0.69314718055994530942;
    double m,z,z2,term,sum,y,scale,r;
    int i,n;
    if(!(x>0))return 0;
    if(g==(double)(n=(int)g) && n>=0 && n<=64) {for(r=1;n>0;n--)r*=x;return r;}
    for(m=x,y=0;m<.5;m*=2)y-=ln2;
    for(;m>1;m*=.5)y+=ln2;
    z=(m-1)/(m+1);z2=z*z;term=z;sum=0;
    for(i=1;i<40;i+=2){sum+=term/i;term*=z2;}
    y=g*(y+2*sum);
    if(y<-60)return 0;
    if(y>60)y=60;
    for(scale=1;y<0;y+=ln2)scale*=.5;
    for(;y>=ln2;y-=ln2)scale*=2;
    for(r=1,term=1,i=1;i<20;i++){term*=y/i;r+=term;}
    return r*scale;
}
/* getJump (OpenMW npc.cpp), with its terms kept for the jump readout (MAGIC-EFFECTS-PARITY-TABLE-72) */
void AW_MoveJumpTerms(const aw_move_settings_t *s,const aw_move_inputs_t *in,aw_move_jump_terms_t *t) {
    float e=AW_MoveEncumbrance(s,in),a=in->acrobatics,b=0,x;
    t->acrobatics=in->acrobatics;t->load=e;
    t->air_factor=AW_MoveAirFactor(s,in->acrobatics);
    if(a>50){b=a-50;a=50;}
    x=s->fJumpAcrobaticsBase+(float)move_pow(a/15.0f,s->fJumpAcroMultiplier);
    x+=3*b*s->fJumpAcroMultiplier;
    t->skill_term=x;
    t->jump_term=in->jump*64;
    x+=t->jump_term;
    t->load_term=s->fJumpEncumbranceBase+s->fJumpEncumbranceMultiplier*(1-e);
    x*=t->load_term;
    t->run_term=in->running?s->fJumpRunMultiplier:1;
    if(in->running)x*=s->fJumpRunMultiplier;
    t->fatigue_term=AW_MoveFatigueTerm(s,in);
    x*=t->fatigue_term;
    x+=AW_MOVE_GRAVITY;        /* minus -GravityUnits (components/misc/constants.hpp) */
    t->velocity=e>1 || in->paralyzed || in->knocked || in->dead?0:x/3;
}
float AW_MoveJumpVelocity(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    aw_move_jump_terms_t t;
    AW_MoveJumpTerms(s,in,&t);
    return t.velocity;
}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72 (aw_move.h): character.cpp 2217-2224 */
float AW_MoveAirFactor(const aw_move_settings_t *s,float acrobatics) {
    float f=s->fJumpMoveBase+s->fJumpMoveMult*acrobatics/100;
    if(f>1)f=1;
    return f>0?f:0;
}
/* character.cpp 2227-2237 */
void AW_MoveJumpVector(float v,float dx,float dy,float out[3]) {
    float len=(float)sqrt((double)(dx*dx+dy*dy));
    if(!(len>0)){out[0]=out[1]=0;out[2]=v;return;}
    out[0]=dx/len*v*AW_MOVE_JUMP_SHARE;out[1]=dy/len*v*AW_MOVE_JUMP_SHARE;out[2]=v*AW_MOVE_JUMP_SHARE;
}
/* movementsolver.cpp 203-205 (the move by the velocity at the step's start) and 430-443 (the inertia after it) */
float AW_MoveFlightSteps(float *vz,float xy[2],float seconds,float gravity,float slowfall,float cap) {
    float moved=0,step,v=*vz;int n;
    for(n=0;seconds>0 && n<60;n++){
        step=seconds<AW_MOVE_PHYSICS_STEP?seconds:AW_MOVE_PHYSICS_STEP;
        seconds-=step;
        moved+=v*step;
        v-=step*gravity;
        if(v<0)v*=slowfall;
        if(v<cap)v=cap;
        if(xy && slowfall<1){xy[0]*=slowfall;xy[1]*=slowfall;}
    }
    *vz=v;
    return moved;
}
float AW_MoveFatigueRate(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float e;
    if(in->godmode)return 0;
    e=AW_MoveEncumbrance(s,in);
    if(e>1)return 0;
    if(in->sneaking)return s->fFatigueSneakBase+e*s->fFatigueSneakMult;
    if(in->swimming)return in->running?s->fFatigueSwimRunBase+e*s->fFatigueSwimRunMult:
        s->fFatigueSwimWalkBase+e*s->fFatigueSwimWalkMult;
    if(in->running)return s->fFatigueRunBase+e*s->fFatigueRunMult;
    return 0;
}
float AW_MoveJumpFatigue(const aw_move_settings_t *s,const aw_move_inputs_t *in) {
    float e=AW_MoveEncumbrance(s,in);
    if(in->godmode)return 0;
    if(e>1)e=1;
    return s->fFatigueJumpBase+e*s->fFatigueJumpMult;
}
float AW_MoveFatigueAfter(float fatigue,float loss) {
    float after=fatigue-loss;
    if(loss<=0)return fatigue;
    if(after<0 && fatigue>=0)after=0;
    return after;
}
/* Falls (aw_move.h): physicssystem.cpp, movementsolver.cpp, character.cpp getFallDamage. */
float AW_MoveSlowFallFactor(float magnitude) {
    float x=magnitude*.005f;
    if(!(x>0))x=0;
    if(x>1)x=1;
    return 1-x;
}
float AW_MoveFallStep(float vz,float step,float gravity,float slowfall) {
    vz-=step*gravity;
    if(vz<0)vz*=slowfall;
    return vz;
}
/* DEAD-BODY-FALLS-72 (aw_fall.c): a body at rest falls once the ground it rests on is gone (GROUND_NOW 0: nothing under
 * it within the look's reach) or lies lower than where it rested (AT_NOW under AT_REST by more than DROP_MIN, map
 * units: a step or a slope's error under that stays). OpenMW 0.51 simulates a dead actor as an inert body
 * (physicssystem.cpp 672-676) and gives it gravity whenever it is not on the ground (movementsolver.cpp 430-437).
 * Declared here and by its caller, not in aw_move.h. */
int AW_MoveBodyFalls(int ground_now,float at_now,float at_rest,float drop_min);
int AW_MoveBodyFalls(int ground_now,float at_now,float at_rest,float drop_min) {
    return !ground_now || at_now<at_rest-drop_min;
}
float AW_MoveFallDamage(const aw_move_settings_t *s,float height,float acrobatics,float jump) {
    float x,a;
    if(!(height>=s->fFallDamageDistanceMin))return 0;
    x=height-s->fFallDamageDistanceMin-(1.5f*acrobatics+jump);
    if(x<0)x=0;
    a=s->fFallAcroBase+s->fFallAcroMult*(100-acrobatics);
    return (s->fFallDistanceBase+s->fFallDistanceMult*x)*a;
}
float AW_MoveFallHealthLoss(float damage,float fatigue_term) {
    return damage>0?damage*(1-.25f*fatigue_term):0;
}
int AW_MoveFallKnockdown(float damage,float acrobatics,float fatigue_term) {
    return damage>0 && damage>acrobatics*fatigue_term;
}

/* MWSCRIPT-SMALL-FUNCTIONS-62: a script's angles and moves (aw_move.h). No fmod or floor (the 68040 lacks the
 * instructions they reach): a whole number of turns taken off by a truncating cast. */
static float wrap180(float a) {
    a-=360.0f*(float)(int)(a/360.0f);
    if(a>180)a-=360;
    else if(a<-180)a+=360;
    return a;
}
static int axis_of(int axis) {
    switch(axis){case 'x':case 'X':case 'u':case 'U':return 0;case 'y':case 'Y':case 'v':case 'V':return 1;
                 case 'z':case 'Z':case 'w':case 'W':return 2;}
    return -1;
}
float AW_MoveScriptAngle(const float quake[3],int axis,int actor) {
    float a;
    switch(axis_of(axis)){
    case 0:a=quake[0];
        if(actor){a=wrap180(a);if(a>90)a=90;else if(a<-90)a=-90;}
        return a;
    case 1:a=quake[2];return actor?wrap180(a):a;
    case 2:a=-quake[1];return actor?wrap180(a):a;
    }
    return 0;
}
int AW_MoveScriptAngleSet(int axis,float degrees,int actor,float *out) {
    switch(axis_of(axis)){
    case 0:if(actor){degrees=wrap180(degrees);if(degrees>90)degrees=90;else if(degrees<-90)degrees=-90;}
        *out=degrees;return 0;
    case 1:*out=actor?wrap180(degrees):degrees;return 2;
    case 2:*out=-(actor?wrap180(degrees):degrees);return 1;
    }
    return -1;
}
int AW_MoveScriptLocal(const float forward[3],const float right[3],const float up[3],int axis,float amount,float out[3]) {
    int i,k=axis_of(axis);
    if(k<0 || axis=='u' || axis=='U' || axis=='v' || axis=='V' || axis=='w' || axis=='W'){out[0]=out[1]=out[2]=0;return 0;}
    for(i=0;i<3;i++)out[i]=amount*(k==0?forward[i]:k==1?-right[i]:up[i]);
    return 1;
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59 (aw_move.h): an object's own axes, the original's x y z to Quake's roll, pitch, yaw
 * (each the other way round); only x, y and z (OpenMW OpRotate knows no other) */
static int object_axis(int axis) {
    switch(axis){case 'x':case 'X':return 2;case 'y':case 'Y':return 0;case 'z':case 'Z':return 1;}
    return -1;
}
int AW_MoveScriptObjectTurn(int axis,float degrees,float out[3]) {
    int k=object_axis(axis);
    out[0]=out[1]=out[2]=0;
    if(k<0)return 0;
    out[k]=-degrees;
    return 1;
}
float AW_MoveScriptObjectAngle(const float quake[3],int axis) {
    int k=object_axis(axis);
    return k<0?0:-quake[k];
}
int AW_MoveScriptObjectAngleSet(int axis,float degrees,float *out) {
    int k=object_axis(axis);
    if(k>=0)*out=-degrees;
    return k;
}
/* DBG-NOCLIP-USE-PROMPT-HIDDEN-75 (aw_move.h): WORD as typed against the lower-case W */
static int noclip_word(const char *word,const char *w) {
    for(;*word && *w;word++,w++)if(tolower((unsigned char)*word)!=*w)return 0;
    return !*word && !*w;
}
int AW_NoclipWanted(const char *arg,int now) {
    if(!arg || !*arg)return !now;
    if(noclip_word(arg,"on") || noclip_word(arg,"true") || noclip_word(arg,"1"))return 1;
    if(noclip_word(arg,"off") || noclip_word(arg,"false") || noclip_word(arg,"0"))return 0;
    return -1;
}
/* AW_UseLineShown is static inline in aw_move.h (the scene's native tests build aw_scene.c without this file) */
