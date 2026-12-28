/* SPDX-License-Identifier: GPL-2.0-or-later
 * PLAYER-MELEE-MISSES-LOW-CREATURE-73: the player's melee blow at a low creature, in the exact hit mode
 * (aw_activate_rules.c AW_MeleeColumn, which aw_scene.c AW_NPCMeleeTarget applies to each actor and aw_combat.c
 * melee_target measures), against the view's thin ray that took the opening blow before (aw_scene.c AW_NPCTargetReach:
 * AW_RayBox from the eye, reach + 16 long).
 *
 * The bodies are the creatures' own boxes as the game builds them (a model's Bounding Box node, in game units: a
 * mudcrab 33.6 wide, 40.75 long and 20.25 high, its box 6.4 ahead of its point; a rat 11 by 29.9 by 14.9; a kwama
 * forager 6.6 by 15.5 by 12.1; a scrib 15.1 by 21.1 by 10.9), each facing the player and side-on, placed by the gap
 * between the collision boxes (aw_combat.c gap_to: the points' distance along the ground less 7.32 each). The player
 * stands on the same ground: feet 0, head 33.25, the standing eye 31.18 over the feet (the race's eye height), the
 * sneaking eye 7.79 lower (view.c SNEAK_DROP .25 of the eye's height: the drawn camera only, the server's eye stays),
 * half width 7.32. A dagger's reach is 32 (fCombatDistance 128 x its reach 1.0, in game units a quarter); the column
 * goes 48 along the ground, the ray went 48 along itself; the vertical tolerance is fCombatAngleZ 60 / 90. The blow's
 * gap is the nearer of the body's near side along the column less the player's half width and gap_to.
 *
 * Prints the table of today's ray and the column for each case (run the built check by hand to read it). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_activate.h"

#define EYE 31.176f       /* the standing eye over the feet */
#define DROP 7.794f       /* the drawn eye's drop while sneaking: .25 x 31.176 */
#define HALF 7.32f        /* the player's half width, and a creature's collision box's */
#define REACH 32.0f       /* a dagger's (and the fists') reach */
#define LIMIT 48.0f       /* reach + 16: the ray's length before, the column's along the ground now */
#define ANGLE_Z (60.0f/90.0f)

typedef struct {const char *name;float half_w,half_l,shift,bottom,high;} creature_t;
static const creature_t creatures[]={
    {"mudcrab",16.8125f,20.375f,6.4375f,.0625f,20.25f},
    {"rat",5.5f,14.9375f,0,0,14.875f},
    {"kwama forager",3.3125f,7.75f,0,0,12.125f},
    {"scrib",7.5625f,10.5625f,.0625f,-.0625f,10.875f},
};

/* the creature straight ahead, GAP_OLD between the collision boxes, facing the player or side-on */
static void box_at(const creature_t *c,int side_on,float gap_old,float mins[3],float maxs[3]){
    float d=HALF+HALF+gap_old;
    if(side_on){mins[0]=d-c->half_w;maxs[0]=d+c->half_w;mins[1]=c->shift-c->half_l;maxs[1]=c->shift+c->half_l;}
    else{mins[0]=d-c->shift-c->half_l;maxs[0]=d-c->shift+c->half_l;mins[1]=-c->half_w;maxs[1]=c->half_w;}
    mins[2]=c->bottom;maxs[2]=c->bottom+c->high;
}
static void aim_setup(aw_melee_aim_t *a,float eye,float yaw,float pitch_down){
    float p=pitch_down*(float)M_PI/180,y=yaw*(float)M_PI/180;
    memset(a,0,sizeof(*a));
    a->eye[2]=eye;
    a->dir[0]=(float)(cos(p)*cos(y));a->dir[1]=(float)(cos(p)*sin(y));a->dir[2]=(float)-sin(p);
    a->feet=0;a->top=33.25f;a->limit=LIMIT;a->reach=REACH;a->angle_z=ANGLE_Z;
}
/* the column (now): found, and in reach by the blow's gap */
static int column_hits(const aw_melee_aim_t *a,const float mins[3],const float maxs[3],float gap_old,float *gap){
    float near,aim[2],g;
    if(!AW_MeleeColumn(a,mins,maxs,&near,aim))return 0;
    assert(near>=0 && near<=a->limit);
    assert(aim[0]>=near-.001f && aim[0]<=a->limit+1.001f);
    assert(aim[1]>=mins[2]-.001f && aim[1]<=maxs[2]+.001f);
    g=near-HALF<gap_old?near-HALF:gap_old;
    if(gap)*gap=g;
    return g<=REACH;
}
/* today's ray (before): from the server's standing eye, the view's line 48 long, in reach by gap_to */
static int ray_hits(const aw_melee_aim_t *a,const float mins[3],const float maxs[3],float gap_old){
    float lo,hi,eye[3];
    eye[0]=0;eye[1]=0;eye[2]=EYE;
    return AW_RayBox(eye,a->dir,mins,maxs,&lo,&hi) && lo<LIMIT && gap_old<=REACH;
}
/* the pitch from EYE that looks at the middle of the body (down, in degrees) */
static float pitch_at_body(float eye,const float mins[3],const float maxs[3]){
    float x=(mins[0]+maxs[0])*.5f,z=(mins[2]+maxs[2])*.5f;
    if(x<1)x=1;
    return (float)(atan2(eye-z,x)*180/M_PI);
}

int main(void){
    static const float gaps[]={0,4,8,16,24,32};
    aw_melee_aim_t a;float mins[3],maxs[3],gap,pitch;int c,side,g,stance,old_level=0,old_down=0,cases=0;
    printf("creature        side  gap  stance    level: ray column   down at body (pitch): ray column\n");
    for(c=0;c<4;c++)for(side=0;side<2;side++)for(g=0;g<6;g++)for(stance=0;stance<2;stance++){
        float eye=stance?EYE-DROP:EYE;int r_level,c_level,r_down,c_down;
        box_at(&creatures[c],side,gaps[g],mins,maxs);
        /* looking level, straight ahead */
        aim_setup(&a,eye,0,0);r_level=ray_hits(&a,mins,maxs,gaps[g]);c_level=column_hits(&a,mins,maxs,gaps[g],&gap);
        /* looking down at its body, from the eye the player sees with */
        pitch=pitch_at_body(eye,mins,maxs);
        aim_setup(&a,eye,0,pitch);r_down=ray_hits(&a,mins,maxs,gaps[g]);c_down=column_hits(&a,mins,maxs,gaps[g],NULL);
        printf("%-15s %-5s %4.0f  %-8s  %10s %6s   %5.1f %10s %6s\n",creatures[c].name,side?"side":"front",gaps[g],
               stance?"sneaking":"standing",r_level?"hit":"MISS",c_level?"hit":"MISS",pitch,r_down?"hit":"MISS",
               c_down?"hit":"MISS");
        old_level+=r_level;old_down+=r_down;cases++;
        /* the fix: a body within reach straight ahead is struck looked down at, standing and sneaking, and looked at
         * level from a gap of 8 on (nearer, the original's tolerance wants the view lowered too, as in the original) */
        if(gaps[g]>=8)assert(c_level && gap<=gaps[g]+.001f);
        assert(c_down);
    }
    /* today's ray: every one of these passes over a low creature looked at level, and runs out before a far one looked
     * down at: the kwama forager side-on at the end of the reach, its near side 43.3 along the ground and its middle
     * 25.1 below the eye, is met 49.1 along the ray, past its 48 */
    printf("today's ray: %d of %d looked at level, %d of %d looked down at\n",old_level,cases,old_down,cases);
    assert(old_level==0 && old_down<cases);
    box_at(&creatures[2],1,32,mins,maxs);aim_setup(&a,EYE,0,pitch_at_body(EYE,mins,maxs));
    assert(!ray_hits(&a,mins,maxs,32) && column_hits(&a,mins,maxs,32,NULL));
    /* the mudcrab facing the player reaches 26.8 ahead of its point: 40 apart by the collision boxes (out of reach
     * before, whatever the view), its claws are 20.5 from the player's side, in reach (the original measures to the
     * bounds: OpenMW getDistanceToBounds) */
    box_at(&creatures[0],0,40,mins,maxs);aim_setup(&a,EYE,0,0);
    assert(column_hits(&a,mins,maxs,40,&gap) && gap>20 && gap<21);

    /* what the exact mode is for: it never strikes what the view is clearly not on */
    box_at(&creatures[1],0,16,mins,maxs);
    aim_setup(&a,EYE,0,0);assert(AW_MeleeColumn(&a,mins,maxs,NULL,NULL));       /* straight ahead, level: struck */
    aim_setup(&a,EYE,45,0);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));     /* 45 degrees to the side */
    aim_setup(&a,EYE,-30,10);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));   /* 30 to the other side */
    aim_setup(&a,EYE,0,-60);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));    /* looking up at the sky */
    aim_setup(&a,EYE,0,-30);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));    /* up 30: past its top's tolerance */
    aim_setup(&a,EYE,180,0);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));    /* turned away: behind */
    /* the sides of the column are exact: the rat's flank 5.5 to the side of the view's line is struck, just past it
     * is not (the column has no width, as the crosshair) */
    aim_setup(&a,EYE,0,0);a.eye[1]=5.49f;assert(AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    a.eye[1]=5.51f;assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    /* along the ground: the column ends 48 from the eye, the blow's reach is 32 from the player's side */
    box_at(&creatures[2],1,36,mins,maxs);aim_setup(&a,EYE,0,0);                     /* near side 47.3 */
    assert(AW_MeleeColumn(&a,mins,maxs,&gap,NULL) && !column_hits(&a,mins,maxs,36,NULL));
    box_at(&creatures[2],1,37,mins,maxs);assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));   /* 48.3: past the column */
    /* height apart: a body whose top is the reach or more below the feet, or whose bottom is the reach or more over
     * the head, is out of it (OpenMW isInMeleeReach: the height difference under the reach) */
    box_at(&creatures[0],0,8,mins,maxs);mins[2]-=52.3125f;maxs[2]-=52.3125f;       /* its top 32 below the feet */
    aim_setup(&a,EYE,0,70);assert(maxs[2]==-32 && !AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    mins[2]+=.5f;maxs[2]+=.5f;assert(AW_MeleeColumn(&a,mins,maxs,NULL,NULL));       /* 31.5 below: in */
    box_at(&creatures[0],0,8,mins,maxs);mins[2]+=65.1875f;maxs[2]+=65.1875f;       /* its bottom 32 over the head */
    aim_setup(&a,EYE,0,-70);assert(mins[2]==65.25f && !AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    mins[2]-=.5f;maxs[2]-=.5f;assert(AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    /* standing over it, looking straight down: the column is the eye's own spot */
    box_at(&creatures[0],0,0,mins,maxs);mins[0]=-20;aim_setup(&a,EYE,0,90);
    assert(AW_MeleeColumn(&a,mins,maxs,&gap,NULL) && gap==0);
    mins[0]=1;assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
    /* Extra contact at very close range where even the standing Exact column passes over a forager. */
    {float point[3],near;
     box_at(&creatures[2],1,0,mins,maxs);aim_setup(&a,EYE,0,0);
     assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
     assert(AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     for(c=0;c<4;c++)for(side=0;side<2;side++)for(g=0;g<6;g++)for(stance=0;stance<2;stance++){
         int j;
         box_at(&creatures[c],side,gaps[g],mins,maxs);aim_setup(&a,stance?EYE-DROP:EYE,0,0);
         assert(AW_MeleeColumn(&a,mins,maxs,NULL,NULL) || AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
         if(AW_LargeMeleeColumn(&a,mins,maxs,&near,point))
             for(j=0;j<3;j++)assert(point[j]>=mins[j]-.001f && point[j]<=maxs[j]+.001f);
     }
     box_at(&creatures[1],0,16,mins,maxs);
     for(side=-1;side<=1;side+=2){
         aim_setup(&a,EYE,0,0);a.eye[1]=side*8.5f;
         assert(!AW_MeleeColumn(&a,mins,maxs,NULL,NULL));
         assert(AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
         assert(near>mins[0] && point[1]>=mins[1] && point[1]<=maxs[1] && point[2]<maxs[2]);
         a.eye[1]=side*8.51f;assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     }
     aim_setup(&a,EYE,180,0);assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     aim_setup(&a,EYE,0,-80);assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     aim_setup(&a,EYE,0,0);maxs[2]=28;assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     box_at(&creatures[2],1,37,mins,maxs);assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     box_at(&creatures[2],1,36,mins,maxs);assert(AW_LargeMeleeColumn(&a,mins,maxs,&near,point));
     assert(near-HALF>REACH);
     aim_setup(&a,EYE,0,60);mins[2]=-44;maxs[2]=-32;
     assert(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point));}
    puts("ok");
    return 0;
}
