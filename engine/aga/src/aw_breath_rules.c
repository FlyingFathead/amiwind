/* SPDX-License-Identifier: GPL-2.0-or-later
 * Breath and drowning rules as pure functions (aw_breath.h, UNDERWATER-BREATH-62). No engine state: the host test
 * runs them as they are (tests/aga_breath_rules_test.c). */
#include "aw_breath.h"

void AW_BreathSettingsDefault(aw_breath_settings_t *s) {
    s->hold=AW_BREATH_HOLD_DEFAULT;s->suffocation=AW_BREATH_SUFFOCATION_DEFAULT;
}
static int same(const char *a,const char *b) {
    while(*a && *b && (*a|32)==(*b|32)){a++;b++;}
    return !*a && !*b;
}
int AW_BreathSettingSet(aw_breath_settings_t *s,const char *name,float value) {
    if(!s || !name || !(value>=0) || value>1e6f)return 0;
    if(same(name,"fHoldBreathTime")){s->hold=value;return 1;}
    if(same(name,"fSuffocationDamage")){s->suffocation=value;return 1;}
    return 0;
}
int AW_BreathSubmerged(int watertype,int waterlevel) {
    return waterlevel>=3 && (watertype==AW_BREATH_WATER || watertype==AW_BREATH_SLIME);
}
int AW_BreathListenerUnder(int contents,int interior,float z) {
    return contents==AW_BREATH_WATER || contents==AW_BREATH_SLIME || (!interior && z<0);
}
float AW_BreathNearWaterVolume(int under,int interior,int has_water,float water_z,float feet_z,int sea_points,int points,
                               float indoor_tol,float outdoor_tol) {
    float d=water_z-feet_z,v;
    if(under)return 1;
    if(!has_water)return 0;
    if(d<0)d=-d;
    if(!interior && d<outdoor_tol){
        if(points<=1)return (outdoor_tol-d)/outdoor_tol;
        v=(float)sea_points*2.0f/(float)(points*points);
        return v>1?1:v<0?0:v;
    }
    if(interior && d<indoor_tol)return (indoor_tol-d)/indoor_tol;
    return 0;
}
float AW_BreathNearWaterOffset(int i,int points,float radius) {
    if(points<=1)return 0;
    return -radius+(float)i*(radius*2.0f/(float)(points-1));
}
float AW_BreathStep(float left,float hold,int submerged,int breathing,float dt) {
    if(!(hold>0))hold=0;
    if(!submerged || breathing)return hold;
    if(left<0 || left>hold)left=hold;
    if(dt>0)left-=dt;
    return left>0?left:0;
}
float AW_BreathDamage(float left,float suffocation,float dt) {
    float d;
    if(left>0 || !(dt>0) || !(suffocation>0))return 0;
    d=suffocation*dt;
    return d>0?d:0;
}
int AW_BreathBarShown(float left,float hold) {
    return left>=0 && hold>0 && left<hold;
}
float AW_BreathFraction(float left,float hold) {
    float f;
    if(!(hold>0))return 0;
    if(left<0)return 1;
    f=left/hold;
    return f<0?0:f>1?1:f;
}
long AW_BreathFactValue(float left,float hold) {
    if(!(hold>0) || left<0 || !(left<hold))return 0;   /* full (a NaN too) */
    return (long)(left*10.0f+0.5f)+1;
}
float AW_BreathFromFact(long value,float hold) {
    float left;
    if(value<=0 || !(hold>0))return -1;
    left=(float)(value-1)/10.0f;
    return left<hold?left:hold;
}
