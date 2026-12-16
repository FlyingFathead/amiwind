/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c, aw_fight_rules.c and aw_aimat_rules.c together (AIM-LEVEL-WALK-CENTRE-MASS-74): the same target
 * gives the same aim point to dbg interact's face, the automated fight's aim and aw_aim's view (and so the stats gym's
 * ring, which follows its partner through aw_aim). Until v0.0.74 they were three rules: a person at three quarters of
 * its box for interact, 70 % for the fight and two thirds for aw_aim; a creature at three quarters of its box for
 * interact and at its middle for the fight. Only the callers' own functions are called here (a person is kind 1, a
 * creature kind 2), so this runs on a tree from before the one rule too, and fails there. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "aw_interact.h"
#include "aw_fight.h"
#include "aw_aimat.h"

static int near(float a,float b){return fabs(a-b)<=.0001f;}

static void same_point(float floor,float zmin,float zmax,int creature){
    float o[3]={100,200,0},eye[3]={20,180,0},at[3],fight,y1=0,p1,y2=0,p2;
    o[2]=floor;eye[2]=floor+31.1763f;
    AW_InteractAimPoint(o,zmin,zmax,creature?2:1,at);
    fight=AW_FightAimHeight(creature,floor+zmin,floor+zmax,0,0);
    printf("%s, box %.2f..%.2f over the floor: interact %.3f, fight %.3f\n",creature?"creature":"person",zmin,zmax,
           at[2]-floor,fight-floor);
    assert(near(at[2],fight));
    if(!creature){
        /* aw_aim's view (it aims at people and creatures alike by its box): the angles to interact's point */
        AW_AimAtAngles(eye,o,zmin,zmax,&y1,&p1);AW_InteractView(eye,at,&y2,&p2);
        printf("  aw_aim pitch %.3f, to interact's point %.3f\n",p1,p2);
        assert(near(p1,p2) && near(y1,y2));
    }
}

int main(void){
    same_point(0,0,33.25f,0);        /* a resident: the box 0..33.25 over its feet */
    same_point(18,-24,9.25f,0);      /* a fighter's box from 24 below its position */
    same_point(5,0,20,1);            /* a creature known by its box alone: its middle */
    puts("one aim point ok");
    return 0;
}
