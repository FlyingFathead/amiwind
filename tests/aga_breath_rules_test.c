/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_breath_rules.c alone (UNDERWATER-BREATH-62): the head under water, the breath falling and filling again, the
 * drowning damage once it is gone, Water Breathing, the bar, the settings. */
#include <assert.h>
#include <math.h>
#include "aw_breath.h"

static int near(float a,float b){return fabsf(a-b)<1e-4f;}

int main(void){
    aw_breath_settings_t s;float left=-1,taken=0;int i;
    AW_BreathSettingsDefault(&s);
    assert(s.hold==20 && s.suffocation==3);
    assert(AW_BreathSettingSet(&s,"fholdbreathtime",15) && s.hold==15);
    assert(AW_BreathSettingSet(&s,"fSuffocationDamage",4) && s.suffocation==4);
    assert(!AW_BreathSettingSet(&s,"fSwimRunBase",1) && !AW_BreathSettingSet(&s,"fHoldBreathTime",-1));
    assert(!AW_BreathSettingSet(&s,"fHoldBreathTime",NAN) && s.hold==15);
    AW_BreathSettingsDefault(&s);
    /* the head: the eyes in water or slime (waterlevel 3); lava, the feet or the waist are not */
    assert(AW_BreathSubmerged(-3,3) && AW_BreathSubmerged(-4,3));
    assert(!AW_BreathSubmerged(-3,2) && !AW_BreathSubmerged(-5,3) && !AW_BreathSubmerged(-1,3));
    /* UNDERWATER-SOUND-SILENT-70: the camera under water: in water or slime anywhere, outdoors below the sea level
     * (z 0) whatever the contents (a CHIM sea's thin volume reads empty under it); not in lava, the air of a room
     * below z 0, or exactly at the surface */
    assert(AW_BreathListenerUnder(-3,1,100) && AW_BreathListenerUnder(-4,0,50) && AW_BreathListenerUnder(-1,0,-0.5f));
    assert(AW_BreathListenerUnder(-1,0,-150));
    assert(!AW_BreathListenerUnder(-5,0,10) && !AW_BreathListenerUnder(-1,1,-150) && !AW_BreathListenerUnder(-1,0,0));
    assert(!AW_BreathListenerUnder(-1,0,64) && !AW_BreathListenerUnder(-2,1,0));
    /* NEAR-WATER-SOUND-SILENT-70: OpenMW 0.53 watersoundupdater.cpp getVolume with Morrowind.ini's values in map units
     * (radius 1000, 8 points, indoor 512, outdoor 1024, times 0.25: 250, 128, 256) */
    assert(AW_BreathNearWaterVolume(1,0,0,0,900,0,8,128,256)==1);          /* under water: 1, whatever else */
    assert(AW_BreathNearWaterVolume(1,1,0,0,900,0,8,128,256)==1);
    assert(AW_BreathNearWaterVolume(0,1,0,0,0,64,8,128,256)==0);            /* a room without water */
    assert(AW_BreathNearWaterVolume(0,0,1,0,10,0,8,128,256)==0);            /* outdoors, no point under water */
    assert(AW_BreathNearWaterVolume(0,0,1,0,10,16,8,128,256)==.5f);         /* 16 of 64, twice over */
    assert(AW_BreathNearWaterVolume(0,0,1,0,-10,32,8,128,256)==1);          /* half of them: full */
    assert(AW_BreathNearWaterVolume(0,0,1,0,10,64,8,128,256)==1);           /* never more than 1 */
    assert(AW_BreathNearWaterVolume(0,0,1,0,255.5f,64,8,128,256)==1);       /* just within the outdoor tolerance */
    assert(AW_BreathNearWaterVolume(0,0,1,0,256,64,8,128,256)==0);          /* at it: out (OpenMW: dist < tolerance) */
    assert(AW_BreathNearWaterVolume(0,0,1,0,-300,64,8,128,256)==0);         /* deep below the level, the camera dry */
    assert(AW_BreathNearWaterVolume(0,0,1,0,64,0,1,128,256)==.75f);         /* one point: the depth's ramp */
    assert(AW_BreathNearWaterVolume(0,1,1,40,40,0,8,128,256)==1);           /* indoors on the water: full */
    assert(AW_BreathNearWaterVolume(0,1,1,40,104,0,8,128,256)==.5f);        /* 64 over it: half */
    assert(AW_BreathNearWaterVolume(0,1,1,40,-24,0,8,128,256)==.5f);        /* 64 under it: half */
    assert(AW_BreathNearWaterVolume(0,1,1,40,168,0,8,128,256)==0);          /* 128 over it: out */
    assert(AW_BreathNearWaterOffset(0,8,250)==-250 && fabsf(AW_BreathNearWaterOffset(7,8,250)-250)<1e-3f);
    assert(fabsf(AW_BreathNearWaterOffset(1,8,250)-(-250+500.0f/7))<1e-4f);
    assert(AW_BreathNearWaterOffset(0,1,250)==0 && AW_BreathNearWaterOffset(3,0,250)==0);
    /* full on the surface, the bar hidden */
    left=AW_BreathStep(left,s.hold,0,0,.1f);
    assert(left==20 && !AW_BreathBarShown(left,s.hold) && !AW_BreathBarShown(-1,s.hold));
    assert(AW_BreathFraction(-1,s.hold)==1);
    /* 19.875 seconds under water in 1/8 s frames (exact in binary): the bar shows, no damage yet */
    for(i=0;i<159;i++){left=AW_BreathStep(left,s.hold,1,0,.125f);taken+=AW_BreathDamage(left,s.suffocation,.125f);}
    assert(left==.125f && taken==0 && AW_BreathBarShown(left,s.hold));
    assert(near(AW_BreathFraction(left,s.hold),.00625f));
    /* the breath is gone on the next frame; from it on 3 health a second, continuously: 8 frames = 1 s = 3 */
    for(i=0;i<8;i++){left=AW_BreathStep(left,s.hold,1,0,.125f);taken+=AW_BreathDamage(left,s.suffocation,.125f);}
    assert(left==0 && taken==3.0f && AW_BreathFraction(left,s.hold)==0 && AW_BreathBarShown(left,s.hold));
    /* surfacing fills it at once */
    left=AW_BreathStep(left,s.hold,0,0,.1f);
    assert(left==20 && AW_BreathDamage(left,s.suffocation,.1f)==0);
    /* Water Breathing (a race's ability, a potion, a spell, a worn item): never falls */
    for(i=0;i<500;i++)left=AW_BreathStep(left,s.hold,1,1,.1f);
    assert(left==20 && !AW_BreathBarShown(left,s.hold));
    /* from "full" (-1) under water at once; a paused frame changes nothing */
    left=AW_BreathStep(-1,s.hold,1,0,1);
    assert(left==19 && AW_BreathStep(left,s.hold,1,0,0)==19);
    /* no damage for a zero or negative frame or no breath setting; a zero hold drowns at once */
    assert(AW_BreathDamage(0,3,0)==0 && AW_BreathDamage(0,3,-1)==0 && AW_BreathDamage(0,0,1)==0);
    assert(AW_BreathStep(5,0,1,0,.1f)==0 && AW_BreathDamage(AW_BreathStep(5,0,1,0,.1f),3,.5f)==1.5f);
    assert(!AW_BreathBarShown(0,0) && AW_BreathFraction(3,0)==0);
    return 0;
}
