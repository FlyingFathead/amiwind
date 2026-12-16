/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimat_rules.c: the rules of aw_aim actor and aw_aim follow (PARADE-CAMERA-FACES-FIGHTER-69), no engine
 * dependencies (tests/aga_aimat_test.c): the view's angles from the eye to an actor's aim point (the one rule,
 * aw_aimpoint_rules.c), the actor a name picks (or the nearest live one), and when a follow ends. aw_aimat.h. */
#include <math.h>
#include <string.h>
#include "aw_aimat.h"
#include "aw_aimpoint.h"   /* the one aim point (AIM-LEVEL-WALK-CENTRE-MASS-74) */
/* mathlib.c's FPU-safe arc tangent: libm's atan2 reaches instructions a 68040 does not implement */
double Q_atan2(double y,double x);
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

float AW_AimAtAngles(const float eye[3],const float origin[3],float zmin,float zmax,float *yaw,float *pitch){
    aw_aimpoint_in_t in;aw_aimpoint_t a;
    memset(&in,0,sizeof(in));
    in.kind=AW_AIMPOINT_PERSON;
    in.origin[0]=origin[0];in.origin[1]=origin[1];in.origin[2]=origin[2];in.zmin=zmin;in.zmax=zmax;
    AW_AimPointRule(&in,&a);
    return AW_AimAtView(eye,a.point,yaw,pitch);
}
float AW_AimAtView(const float eye[3],const float at[3],float *yaw,float *pitch){
    float dx,dy,dz,flat,y,p;
    dx=at[0]-eye[0];dy=at[1]-eye[1];dz=at[2]-eye[2];
    flat=(float)sqrt(dx*dx+dy*dy);
    if(flat>=0.01f){
        y=(float)(Q_atan2(dy,dx)*180/M_PI);
        if(y<0)y+=360;
        if(y>=360)y-=360;
        *yaw=y;
    }
    p=(float)(-Q_atan2(dz,flat)*180/M_PI);   /* down is +pitch, as aw_aim */
    *pitch=p<AW_AIMAT_PITCH_MIN?AW_AIMAT_PITCH_MIN:p>AW_AIMAT_PITCH_MAX?AW_AIMAT_PITCH_MAX:p;
    return (float)sqrt(flat*flat+dz*dz);
}

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
int AW_AimAtSameName(const char *a,const char *b){
    if(!a)a="";
    if(!b)b="";
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}

int AW_AimAtPick(aw_aimat_each_fn each,void *ctx,int count,const float eye[3],const char *want,float *distance){
    aw_aimat_actor_t a;int i,best=-1;float d,dx,dy,dz,nearest=0;
    for(i=0;i<count;i++){
        memset(&a,0,sizeof(a));
        if(!each(ctx,i,&a) || a.player || a.dead)continue;
        if(want && *want && !AW_AimAtSameName(want,a.name) && !AW_AimAtSameName(want,a.id))continue;
        dx=a.origin[0]-eye[0];dy=a.origin[1]-eye[1];dz=a.origin[2]-eye[2];d=dx*dx+dy*dy+dz*dz;
        if(best<0 || d<nearest){best=i;nearest=d;}
    }
    if(distance)*distance=best<0?0:(float)sqrt(nearest);
    return best;
}

/* the copy a follow keeps (cut to its field) and the comparison with what the slot holds now, cut the same way */
static void keep_copy(char *out,const char *in){
    size_t n=in?strlen(in):0;
    if(n>(size_t)(AW_AIMAT_NAME-1))n=(size_t)(AW_AIMAT_NAME-1);
    if(n)memcpy(out,in,n);
    out[n]=0;
}
static int same_as_kept(const char *kept,const char *now){
    char cut[AW_AIMAT_NAME];
    keep_copy(cut,now);
    return AW_AimAtSameName(kept,cut);
}
void AW_AimAtFollowStart(aw_aimat_follow_t *f,int slot,const char *name,const char *id){
    f->on=1;f->slot=slot;keep_copy(f->name,name);keep_copy(f->id,id);
}
void AW_AimAtFollowStop(aw_aimat_follow_t *f){f->on=0;}
int AW_AimAtFollowCheck(aw_aimat_follow_t *f,int present,const aw_aimat_actor_t *now){
    if(!f->on)return AW_AIMAT_OFF;
    if(!present || !now || now->player || !same_as_kept(f->name,now->name) || !same_as_kept(f->id,now->id)){
        f->on=0;return AW_AIMAT_GONE;
    }
    if(now->dead){f->on=0;return AW_AIMAT_DEAD;}
    return AW_AIMAT_KEEP;
}
