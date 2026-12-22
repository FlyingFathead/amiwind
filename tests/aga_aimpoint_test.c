/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimpoint_rules.c, with the three box rules that are it (aw_interact_rules.c, aw_fight_rules.c, aw_aimat_rules.c;
 * AIM-LEVEL-WALK-CENTRE-MASS-74): the one aim point of the automated walks, talks and fights.
 *   a person: three quarters of its DRAWN height above its feet, its race and sex's height times its own scale (a male
 *     wood elf 0.90 and a high elf 1.10 from the original's race records), never three quarters of the 33.25 box every
 *     race shares; an unknown race or a height or scale out of bounds counts as 1;
 *   a creature: the middle of its drawn body, else of its own box, else of its box: a mudcrab below a person's chest
 *     and below the eye, a cliff racer in flight above the eye;
 *   an object: the middle of its box;
 *   the console's words name the kind, the share, the heights, the race and the scale;
 *   interact's face, the fight's aim and aw_aim's view give the same point for the same target. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_aimpoint.h"
#include "aw_interact.h"
#include "aw_fight.h"
#include "aw_aimat.h"

static int near(float a,float b,float e){return fabs(a-b)<=e;}
/* the eye of a person of race height 1 standing on the floor: the original's Camera bone, 124.7052 units, over 4 */
#define EYE 31.1763f

static void person(aw_aimpoint_in_t *in,float floor,const char *race,int female,float race_height,float scale){
    memset(in,0,sizeof(*in));
    in->kind=AW_AIMPOINT_PERSON;in->origin[0]=100;in->origin[1]=-50;in->origin[2]=floor;
    in->zmin=0;in->zmax=33.25f;                  /* the residents' box, the same for every race (world.qc aw_npc) */
    in->race=race;in->female=female;in->race_height=race_height;in->scale=scale;
}
static void creature(aw_aimpoint_in_t *in,float floor,float zmin,float zmax,int own,int frame,float frame_z){
    memset(in,0,sizeof(*in));
    in->kind=AW_AIMPOINT_CREATURE;in->origin[0]=-947;in->origin[1]=339;in->origin[2]=floor;
    in->zmin=zmin;in->zmax=zmax;in->own_box=own;
    in->frame_known=frame;in->frame_centre[0]=-946;in->frame_centre[1]=338;in->frame_centre[2]=floor+frame_z;
}

/* a short race and a tall one at three quarters of their DRAWN height, not of the shared box */
static void race_heights(void){
    aw_aimpoint_in_t in;aw_aimpoint_t a,box;float share_of_box=33.25f*.75f;
    person(&in,18,"Wood Elf",0,0.90f,1);AW_AimPointRule(&in,&a);
    assert(a.kind==AW_AIMPOINT_PERSON && a.by==AW_AIMPOINT_BY_HEIGHT && a.race_known);
    assert(near(a.height,29.925f,.001f) && near(a.above,22.44375f,.001f) && near(a.point[2],18+22.44375f,.001f));
    assert(a.point[0]==100 && a.point[1]==-50);
    assert(a.above<share_of_box-2);                       /* 2.5 below the box's three quarters: his chest, not his chin */
    person(&in,18,"High Elf",1,1.10f,1);AW_AimPointRule(&in,&a);
    assert(near(a.height,36.575f,.001f) && near(a.point[2],18+27.43125f,.001f) && a.female);
    assert(a.above>share_of_box+2);                       /* 2.5 above it: her chest, not her belly */
    /* race height 1 (a dark elf, an imperial): the same as the box's three quarters */
    person(&in,0,"Dark Elf",0,1,1);AW_AimPointRule(&in,&box);assert(near(box.above,share_of_box,.001f));
    /* the reference's own scale on top: a Nord drawn 1.2 times his race's size */
    person(&in,0,"Nord",0,1.06f,1.2f);AW_AimPointRule(&in,&a);
    assert(near(a.height,33.25f*1.06f*1.2f,.001f) && near(a.above,33.25f*1.06f*1.2f*.75f,.001f) && near(a.scale,1.2f,.0001f));
    /* a taller box changes nothing: the person's height is its race's, never its box's */
    in.zmax=66;AW_AimPointRule(&in,&box);assert(near(box.point[2],a.point[2],.0001f));
    /* the feet are the box's bottom (a fighter's box from -24) */
    person(&in,10,"Wood Elf",0,0.90f,1);in.zmin=-24;in.zmax=9.25f;AW_AimPointRule(&in,&a);
    assert(near(a.point[2],10-24+22.44375f,.001f));
    /* not known, or out of bounds: 1 */
    person(&in,0,NULL,0,0,0);AW_AimPointRule(&in,&a);
    assert(!a.race_known && near(a.race_height,1,0) && near(a.scale,1,0) && near(a.above,share_of_box,.001f));
    person(&in,0,"Orc",0,3.0f,100);AW_AimPointRule(&in,&a);
    assert(!a.race_known && near(a.height,33.25f,.001f));
    assert(near(AW_AimPointPersonHeight(0.90f,1),29.925f,.001f) && near(AW_AimPointPersonHeight(.4f,-1),33.25f,.001f));
}

/* a mudcrab is looked down at, below a person's chest; a cliff racer in flight is looked up at, above the eye */
static void creatures(void){
    aw_aimpoint_in_t in;aw_aimpoint_t crab,racer,man;
    person(&in,0,"Imperial",0,1,1);AW_AimPointRule(&in,&man);
    /* the mudcrab: a low body (its drawn frame's middle 4.5 over its position) in a box as tall as a person's */
    creature(&in,0,0,33.25f,0,1,4.5f);AW_AimPointRule(&in,&crab);
    assert(crab.by==AW_AIMPOINT_BY_FRAME && near(crab.point[2],4.5f,.001f) && crab.point[0]==-946 && crab.point[1]==338);
    assert(crab.point[2]<man.point[2]-15 && crab.point[2]<EYE-20);
    /* its drawn body not known: its own box's middle (a mudcrab's own box 0..9) */
    creature(&in,0,0,9,1,0,0);AW_AimPointRule(&in,&crab);
    assert(crab.by==AW_AIMPOINT_BY_OWN_BOX && near(crab.point[2],4.5f,.001f) && crab.point[2]<man.point[2]);
    /* the cliff racer: its body 49..75 over its position (its own box, CREATURE-RACER-BODY-ABOVE-POSITION-69) */
    creature(&in,0,49,75,1,0,0);AW_AimPointRule(&in,&racer);
    assert(racer.by==AW_AIMPOINT_BY_OWN_BOX && near(racer.point[2],62,.001f) && racer.point[2]>EYE+20);
    creature(&in,0,49,75,1,1,60);AW_AimPointRule(&in,&racer);
    assert(racer.by==AW_AIMPOINT_BY_FRAME && near(racer.point[2],60,.001f) && racer.point[2]>EYE+20);
    /* neither: its box's middle; no box: the standing box's */
    creature(&in,10,0,20,0,0,0);AW_AimPointRule(&in,&crab);assert(crab.by==AW_AIMPOINT_BY_BOX && near(crab.point[2],20,.001f));
    creature(&in,10,0,0,0,0,0);AW_AimPointRule(&in,&crab);assert(near(crab.point[2],10+33.25f*.5f,.001f));
    /* an object: its box's middle */
    memset(&in,0,sizeof(in));in.kind=AW_AIMPOINT_OBJECT;in.origin[2]=5;in.zmin=-10;in.zmax=10;
    AW_AimPointRule(&in,&crab);assert(near(crab.point[2],5,.001f) && crab.kind==AW_AIMPOINT_OBJECT);
}

/* the console's words name the kind plainly */
static void words(void){
    aw_aimpoint_in_t in;aw_aimpoint_t a;char out[200];int n;
    person(&in,18,"Wood Elf",0,0.90f,1);AW_AimPointRule(&in,&a);
    n=AW_AimPointWords(&a,out,sizeof(out));
    assert(n==(int)strlen(out));
    assert(!strcmp(out,"person, 3/4 of its height: 22.4 of 29.9 above its feet (Wood Elf male, race height 0.90, scale 1.00)"));
    person(&in,0,"High Elf",1,1.10f,1.5f);AW_AimPointRule(&in,&a);AW_AimPointWords(&a,out,sizeof(out));
    assert(!strcmp(out,"person, 3/4 of its height: 41.1 of 54.9 above its feet (High Elf female, race height 1.10, scale 1.50)"));
    person(&in,0,"Khajiit",0,0,1);AW_AimPointRule(&in,&a);AW_AimPointWords(&a,out,sizeof(out));
    assert(strstr(out,"(Khajiit male: no height of it known, race height 1, scale 1.00)"));
    person(&in,0,NULL,0,0,1);AW_AimPointRule(&in,&a);AW_AimPointWords(&a,out,sizeof(out));
    assert(strstr(out,"person, 3/4 of its height: 24.9 of 33.2") && strstr(out,"(race not known: race height 1, scale 1.00)"));
    creature(&in,0,0,33.25f,0,1,4.5f);AW_AimPointRule(&in,&a);AW_AimPointWords(&a,out,sizeof(out));
    assert(!strcmp(out,"creature, the middle of its drawn body, 4.5 above its position"));
    creature(&in,0,49,75,1,0,0);AW_AimPointRule(&in,&a);AW_AimPointWords(&a,out,sizeof(out));
    assert(!strcmp(out,"creature, the middle of its own box (its drawn body not known), 62.0 above its position"));
    /* cut to the room given, never past it */
    person(&in,18,"Wood Elf",0,0.90f,1);AW_AimPointRule(&in,&a);
    n=AW_AimPointWords(&a,out,12);assert(n==11 && !strcmp(out,"person, 3/4"));
    assert(AW_AimPointWords(&a,out,0)==0);
}

/* dbg npcaim's other heights of a person (DBG-INTERACT-FIND-LADDER-75): of the same drawn height above the same feet,
 * never of the box; following him; none for a creature, an object or a height there is not */
static void other_heights(void){
    aw_aimpoint_in_t in;aw_aimpoint_t a;float at[3],tall=33.25f*.9f;int k;
    static const float share[AW_AIMPOINT_HEIGHTS]={.75f,.83f,.90f,.70f};
    person(&in,18,"Wood Elf",0,0.90f,1);AW_AimPointRule(&in,&a);
    for(k=0;k<AW_AIMPOINT_HEIGHTS;k++){
        assert(near(AW_AimPointShare(k),share[k],.0001f));
        at[0]=at[1]=at[2]=-999;
        assert(AW_AimPointHeight(&a,k,at)==1 && at[0]==100 && at[1]==-50 && near(at[2],18+tall*share[k],.001f));
        assert(at[2]<18+tall);                                          /* on him, never over his head */
    }
    assert(AW_AimPointHeight(&a,0,at) && at[2]==a.point[2]);            /* the first is the one aim point */
    /* he walks down a step: the same height of him, where he is now */
    in.origin[0]=130;in.origin[2]=10;AW_AimPointRule(&in,&a);
    assert(AW_AimPointHeight(&a,2,at) && at[0]==130 && near(at[2],10+tall*.90f,.001f));
    /* a tall one, a box from below the position: his feet, not his position */
    person(&in,0,"High Elf",1,1.10f,1.5f);in.zmin=-24;in.zmax=9.25f;AW_AimPointRule(&in,&a);
    assert(AW_AimPointHeight(&a,1,at) && near(at[2],-24+33.25f*1.65f*.83f,.001f));
    /* untouched where there is none */
    at[0]=at[1]=at[2]=7;
    assert(!AW_AimPointHeight(&a,-1,at) && !AW_AimPointHeight(&a,AW_AIMPOINT_HEIGHTS,at) && !AW_AimPointHeight(NULL,1,at));
    creature(&in,0,0,33.25f,0,1,4.5f);AW_AimPointRule(&in,&a);assert(!AW_AimPointHeight(&a,1,at));
    memset(&in,0,sizeof(in));in.kind=AW_AIMPOINT_OBJECT;in.zmax=20;AW_AimPointRule(&in,&a);
    assert(!AW_AimPointHeight(&a,1,at) && at[0]==7 && at[1]==7 && at[2]==7);
    memset(&a,0,sizeof(a));a.kind=AW_AIMPOINT_PERSON;assert(!AW_AimPointHeight(&a,1,at));   /* never read: no height */
    assert(AW_AimPointShare(-1)==AW_AIMPOINT_PERSON_SHARE && AW_AimPointShare(99)==AW_AIMPOINT_PERSON_SHARE);
}

/* the three callers' rules with a box alone are this rule: interact's face, the fight's aim and aw_aim's view */
static void one_rule(void){
    float o[3]={100,200,10},at[3],eye[3]={0,0,40},y1=0,p1,y2=0,p2,h;aw_aimpoint_in_t in;aw_aimpoint_t a;
    person(&in,10,NULL,0,0,0);in.origin[0]=100;in.origin[1]=200;AW_AimPointRule(&in,&a);
    AW_InteractAimPoint(o,0,33.25f,AW_AIMPOINT_PERSON,at);
    assert(near(at[2],a.point[2],.0001f));
    h=AW_FightAimHeight(0,10,43.25f,0,0);assert(near(h,a.point[2],.0001f));
    AW_AimAtAngles(eye,o,0,33.25f,&y1,&p1);AW_AimAtView(eye,a.point,&y2,&p2);
    assert(near(p1,p2,.0001f) && near(y1,y2,.0001f));
    creature(&in,10,0,20,0,0,0);in.origin[0]=100;in.origin[1]=200;AW_AimPointRule(&in,&a);
    AW_InteractAimPoint(o,0,20,AW_AIMPOINT_CREATURE,at);assert(near(at[2],a.point[2],.0001f));
    assert(near(AW_FightAimHeight(1,10,30,0,0),a.point[2],.0001f));
    assert(near(AW_FightAimHeight(1,10,30,1,14.5f),14.5f,.0001f));
}

int main(void){
    race_heights();
    creatures();
    words();
    other_heights();
    one_rule();
    puts("aimpoint rules ok");
    return 0;
}
