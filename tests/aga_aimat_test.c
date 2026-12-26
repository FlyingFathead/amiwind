/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimat_rules.c alone (PARADE-CAMERA-FACES-FIGHTER-69): the view's angles from the eye to an actor's chest in
 * front, behind, to the sides, above and below (pitch kept in aw_aim's range); the pick skips the player and dead
 * actors and finds a name or record id in any case; a follow keeps going only while its actor is there and alive, and
 * off stops it. */
#include <assert.h>
#include <math.h>
#include <string.h>
#include "aw_aimat.h"

static int near(float a,float b,float e){return fabs(a-b)<=e;}

/* the slots of a small scene: 0 nothing drawn, 1 the player, 2 a dead actor right beside him, 3 the Hlaalu guard,
 * 4 Ulumpha, 5 a second guard further away */
static aw_aimat_actor_t scene[6];static int drawn[6];
static int each(void *ctx,int i,aw_aimat_actor_t *out){
    (void)ctx;
    if(i<0 || i>=6 || !drawn[i])return 0;
    *out=scene[i];
    return 1;
}
static void put(int i,float x,float y,float z,const char *name,const char *id,int player,int dead){
    scene[i].origin[0]=x;scene[i].origin[1]=y;scene[i].origin[2]=z;
    scene[i].name=name;scene[i].id=id;scene[i].player=player;scene[i].dead=dead;drawn[i]=1;
}

int main(void){
    /* AIM-LEVEL-WALK-CENTRE-MASS-74: a person's aim point with its box alone is three quarters of a person's height
     * above its feet (the one rule, aw_aimpoint_rules.c; race height 1, scale 1: 24.94; until v0.0.74 two thirds of the
     * box, 22.17) */
    float eye[3]={0,0,30},at[3],yaw,pitch,d,chest=33.25f*.75f;
    aw_aimat_follow_t f;aw_aimat_actor_t now;char longname[64];int i;

    /* in front (east, +x): yaw 0, a little down to the chest (24.94 above the feet, the eye at 30) */
    at[0]=100;at[1]=0;at[2]=0;yaw=123;
    d=AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(near(yaw,0,.01f) && near(pitch,(float)(atan2(30-chest,100)*180/3.14159265358979),.01f) && pitch>0);
    assert(near(d,(float)sqrt(100*100+(30-chest)*(30-chest)),.01f));
    /* behind (west), north (+y), south (-y): yaw 180, 90, 270 (0..<360, never negative) */
    at[0]=-100;yaw=0;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(yaw,180,.01f));
    at[0]=0;at[1]=100;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(yaw,90,.01f));
    at[1]=-100;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(yaw,270,.01f) && yaw<360);
    /* a diagonal behind to the left: 225 */
    at[0]=-50;at[1]=-50;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(yaw,225,.01f));
    /* above: the view looks up (negative pitch), and never past aw_aim's -89, the player's look range (aw_look.h,
     * PLAYER-LOOK-RANGE-ORIGINAL-76; -70 before: 87 up, 10 off and 195 over the eye, was cut there) */
    at[0]=50;at[1]=0;at[2]=100;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(pitch<0 && near(pitch,(float)(-atan2(100+chest-30,50)*180/3.14159265358979),.01f));
    at[0]=10;at[2]=200;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(near(pitch,(float)(-atan2(200+chest-30,10)*180/3.14159265358979),.01f) && pitch<-87);
    at[0]=2;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(pitch,AW_AIMAT_PITCH_MIN,.001f) && pitch==-89);
    /* below: down (positive), never past 89 (80 before) */
    at[0]=50;at[2]=-100;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(pitch>0 && near(pitch,(float)(atan2(30-(-100+chest),50)*180/3.14159265358979),.01f));
    at[0]=5;at[2]=-200;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(near(pitch,(float)(atan2(30-(-200+chest),5)*180/3.14159265358979),.01f) && pitch>88);
    at[0]=2;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(pitch,AW_AIMAT_PITCH_MAX,.001f) && pitch==89);
    /* straight above the eye: no direction to turn to, the yaw is left as it was */
    at[0]=0;at[1]=0;at[2]=300;yaw=42;AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);
    assert(near(yaw,42,.001f) && near(pitch,AW_AIMAT_PITCH_MIN,.001f));
    /* a box with no height set: the residents' standing box (the same angles as 0..33.25) */
    at[0]=100;at[1]=0;at[2]=0;AW_AimAtAngles(eye,at,0,0,&yaw,&pitch);
    {float y2=0,p2;AW_AimAtAngles(eye,at,0,33.25f,&y2,&p2);assert(near(pitch,p2,.001f) && near(yaw,y2,.001f));}
    /* a taller box, its origin in the middle: the person's point from the box's bottom (its feet), not from its height */
    AW_AimAtAngles(eye,at,-20,40,&yaw,&pitch);
    assert(near(pitch,(float)(-atan2(-20+chest-30,100)*180/3.14159265358979),.01f));
    /* the view to a point (the aim point the engine hands it, aw_aimpoint.c): the same angles */
    {float y2=0,p2,point[3]={100,0,chest};AW_AimAtView(eye,point,&y2,&p2);
     AW_AimAtAngles(eye,at,0,33.25f,&yaw,&pitch);assert(near(pitch,p2,.001f) && near(yaw,y2,.001f));}

    /* names: any case, NULL is empty */
    assert(AW_AimAtSameName("Hlaalu Guard","hlaalu GUARD") && !AW_AimAtSameName("Hlaalu Guard","Hlaalu Guar"));
    assert(AW_AimAtSameName(NULL,"") && !AW_AimAtSameName(NULL,"x") && AW_AimAtSameName("ri'shajirr","Ri'Shajirr"));

    /* the pick: the player and the dead one are nearest, and never picked */
    memset(drawn,0,sizeof(drawn));
    put(1,0,0,-16.6f,"Hors","player",1,0);
    put(2,20,0,0,"Dead Guard","dead guard",0,1);
    put(3,200,0,0,"Hlaalu Guard","hlaalu guard",0,0);
    put(4,0,100,0,"Ulumpha gra-Sharob","ulumpha gra-sharob",0,0);
    put(5,400,0,0,"Hlaalu Guard","hlaalu guard",0,0);
    assert(AW_AimAtPick(each,NULL,6,eye,NULL,&d)==4 && near(d,(float)sqrt(100*100+30*30),.01f));
    assert(AW_AimAtPick(each,NULL,6,eye,"",NULL)==4);
    /* by shown name or record id, any case; of two the same, the nearer */
    assert(AW_AimAtPick(each,NULL,6,eye,"HLAALU GUARD",NULL)==3);
    assert(AW_AimAtPick(each,NULL,6,eye,"ulumpha gra-sharob",NULL)==4);
    assert(AW_AimAtPick(each,NULL,6,eye,"Ulumpha gra-Sharob",NULL)==4);
    /* a dead one, the player, an unknown name: none */
    assert(AW_AimAtPick(each,NULL,6,eye,"dead guard",&d)==-1 && d==0);
    assert(AW_AimAtPick(each,NULL,6,eye,"Hors",NULL)==-1);
    assert(AW_AimAtPick(each,NULL,6,eye,"nobody",NULL)==-1);
    assert(AW_AimAtPick(each,NULL,0,eye,NULL,NULL)==-1);
    /* nothing but the player and the dead: none */
    drawn[3]=drawn[4]=drawn[5]=0;assert(AW_AimAtPick(each,NULL,6,eye,NULL,NULL)==-1);

    /* the follow: kept while the same actor is there and alive */
    memset(&f,0,sizeof(f));
    assert(AW_AimAtFollowCheck(&f,1,&scene[4])==AW_AIMAT_OFF);              /* not on: nothing turns */
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    for(i=0;i<3;i++)assert(AW_AimAtFollowCheck(&f,1,&scene[4])==AW_AIMAT_KEEP && f.on);
    /* it dies: the follow ends and says so once, then it is off */
    now=scene[4];now.dead=1;
    assert(AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_DEAD && !f.on);
    assert(AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_OFF);
    assert(!strcmp(f.name,"Ulumpha gra-Sharob"));                             /* kept for the message */
    /* gone: its slot empty, another actor in its slot (an edict used again), the player there */
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    assert(AW_AimAtFollowCheck(&f,0,NULL)==AW_AIMAT_GONE && !f.on);
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    assert(AW_AimAtFollowCheck(&f,1,&scene[3])==AW_AIMAT_GONE && !f.on);
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    now=scene[4];now.id="ulumpha_copy";assert(AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_GONE);
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    now=scene[4];now.player=1;assert(AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_GONE);
    /* follow off stops it: nothing turns after it */
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);
    assert(AW_AimAtFollowCheck(&f,1,&scene[4])==AW_AIMAT_KEEP);
    AW_AimAtFollowStop(&f);
    assert(!f.on && AW_AimAtFollowCheck(&f,1,&scene[4])==AW_AIMAT_OFF);
    /* a following of another: the newest start wins */
    AW_AimAtFollowStart(&f,4,scene[4].name,scene[4].id);AW_AimAtFollowStart(&f,3,scene[3].name,scene[3].id);
    assert(f.slot==3 && AW_AimAtFollowCheck(&f,1,&scene[3])==AW_AIMAT_KEEP && AW_AimAtFollowCheck(&f,1,&scene[4])==AW_AIMAT_GONE);
    /* a name longer than the kept copy: kept cut, still the same actor */
    memset(longname,'x',sizeof(longname)-1);longname[sizeof(longname)-1]=0;
    now=scene[4];now.name=longname;
    AW_AimAtFollowStart(&f,4,now.name,now.id);
    assert(strlen(f.name)==AW_AIMAT_NAME-1 && AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_KEEP);
    AW_AimAtFollowStart(&f,4,NULL,NULL);now.name=NULL;now.id=NULL;
    assert(!f.name[0] && AW_AimAtFollowCheck(&f,1,&now)==AW_AIMAT_KEEP);
    return 0;
}
