/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimpoint_rules.c: the one aim point of the automated walks, talks and fights (AIM-LEVEL-WALK-CENTRE-MASS-74), no
 * engine dependencies (tests/aga_aimpoint_test.c): a person at three quarters of its drawn height above its feet (its
 * race and sex's height, its own scale), a creature at the middle of its drawn body, an object at its box's middle;
 * and the console's words for it. aw_aimpoint.h. */
#include <stdio.h>
#include <string.h>
#include "aw_aimpoint.h"

float AW_AimPointPersonHeight(float race_height,float scale){
    if(!(race_height>=AW_AIMPOINT_RACE_MIN && race_height<=AW_AIMPOINT_RACE_MAX))race_height=1;
    if(!(scale>AW_AIMPOINT_SCALE_MIN && scale<AW_AIMPOINT_SCALE_MAX))scale=1;
    return AW_AIMPOINT_PERSON_HEIGHT*race_height*scale;
}

void AW_AimPointRule(const aw_aimpoint_in_t *in,aw_aimpoint_t *out){
    float zmin=in->zmin,zmax=in->zmax,feet;
    memset(out,0,sizeof(*out));
    out->kind=in->kind;out->race_height=out->scale=1;
    if(zmax<zmin){float t=zmin;zmin=zmax;zmax=t;}
    if(!(zmax-zmin>=1.0f)){zmin=0;zmax=AW_AIMPOINT_PERSON_HEIGHT;}   /* no box: the residents' standing box */
    feet=in->origin[2]+zmin;
    out->point[0]=in->origin[0];out->point[1]=in->origin[1];
    if(in->kind==AW_AIMPOINT_PERSON){
        /* three quarters of its drawn height above its feet: its race's height and its own scale, never its box's */
        out->race_known=in->race_height>=AW_AIMPOINT_RACE_MIN && in->race_height<=AW_AIMPOINT_RACE_MAX;
        if(out->race_known)out->race_height=in->race_height;
        if(in->scale>AW_AIMPOINT_SCALE_MIN && in->scale<AW_AIMPOINT_SCALE_MAX)out->scale=in->scale;
        if(in->race && in->race[0]){
            size_t n=strlen(in->race);
            if(n>sizeof(out->race)-1)n=sizeof(out->race)-1;
            memcpy(out->race,in->race,n);out->race[n]=0;
        }
        out->female=in->female!=0;
        out->height=AW_AimPointPersonHeight(out->race_height,out->scale);
        out->above=out->height*AW_AIMPOINT_PERSON_SHARE;
        out->point[2]=feet+out->above;
        out->by=AW_AIMPOINT_BY_HEIGHT;
        return;
    }
    out->height=zmax-zmin;
    if(in->kind==AW_AIMPOINT_CREATURE && in->frame_known){
        /* the middle of its drawn body: the box the crosshair's pick tests */
        out->point[0]=in->frame_centre[0];out->point[1]=in->frame_centre[1];out->point[2]=in->frame_centre[2];
        out->by=AW_AIMPOINT_BY_FRAME;
    }else{
        out->point[2]=feet+(zmax-zmin)*0.5f;
        out->by=in->kind==AW_AIMPOINT_CREATURE && in->own_box?AW_AIMPOINT_BY_OWN_BOX:AW_AIMPOINT_BY_BOX;
    }
    out->above=out->point[2]-in->origin[2];
}

/* DBG-INTERACT-FIND-LADDER-75 (aw_aimpoint.h "the other heights") */
static const float shares[AW_AIMPOINT_HEIGHTS]={AW_AIMPOINT_PERSON_SHARE,0.83f,0.90f,0.70f};
float AW_AimPointShare(int k){return shares[k>=0 && k<AW_AIMPOINT_HEIGHTS?k:0];}
int AW_AimPointHeight(const aw_aimpoint_t *a,int k,float point[3]){
    if(!a || a->kind!=AW_AIMPOINT_PERSON || k<0 || k>=AW_AIMPOINT_HEIGHTS || !(a->height>0))return 0;
    point[0]=a->point[0];point[1]=a->point[1];
    point[2]=a->point[2]-a->above+a->height*shares[k];   /* above his feet, as the aim point is */
    return 1;
}

int AW_AimPointWords(const aw_aimpoint_t *a,char *out,int size){
    int n;
    if(!out || size<1)return 0;
    if(a->kind==AW_AIMPOINT_PERSON){
        char race[AW_AIMPOINT_RACE+48];
        if(a->race_known)snprintf(race,sizeof(race),"%s %s, race height %.2f",a->race[0]?a->race:"its race",
                                  a->female?"female":"male",(double)a->race_height);
        else if(a->race[0])snprintf(race,sizeof(race),"%s %s: no height of it known, race height 1",a->race,
                                    a->female?"female":"male");
        else snprintf(race,sizeof(race),"race not known: race height 1");
        n=snprintf(out,(size_t)size,"person, 3/4 of its height: %.1f of %.1f above its feet (%s, scale %.2f)",
                   (double)a->above,(double)a->height,race,(double)a->scale);
    }else if(a->kind==AW_AIMPOINT_CREATURE)
        n=snprintf(out,(size_t)size,"creature, the middle of its %s, %.1f above its position",
                   a->by==AW_AIMPOINT_BY_FRAME?"drawn body":a->by==AW_AIMPOINT_BY_OWN_BOX?"own box (its drawn body "
                   "not known)":"box (its drawn body not known)",(double)a->above);
    else n=snprintf(out,(size_t)size,"object, the middle of its box, %.1f above its position",(double)a->above);
    if(n<0)n=0;
    return n<size?n:size-1;
}
