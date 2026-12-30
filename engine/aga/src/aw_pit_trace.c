/* SPDX-License-Identifier: GPL-2.0-or-later
 * Grounded Vivec Arena Pit only. Use SV_Move to include AW_SceneryClip
 * (ChimRoom_Clip), barriers and solid scenery, never commit an edict here.
 */
#include "quakedef.h"
#include "aw_pit_trace.h"

int ChimRoom_Loaded(char *name,int size,unsigned long *serial);

static int ready(edict_t *p) {
    char name[24];
    if(!p || p->free || !sv.active || strcmp(sv.name,"vai000") ||
       p->v.mins[0]>=0 || p->v.maxs[0]<=0 || p->v.maxs[2]<=p->v.mins[2] ||
       !ChimRoom_Loaded(name,sizeof(name),NULL))return 0;
    return !strcmp(name,"vai000") || !strcmp(name,"vai000t0") ||
           !strcmp(name,"vai000t1") || !strcmp(name,"vai000t2");
}

/* Inputs to SV_Move are hull origins. Only the adapter converts feet. */
static int ground(edict_t *p,const float at[3],float drop,float feet[3]) {
    vec3_t a,b;
    trace_t tr;
    memcpy(a,at,sizeof(a));memcpy(b,a,sizeof(b));b[2]-=drop;
    tr=SV_Move(a,p->v.mins,p->v.maxs,b,MOVE_NOBODIES,p);
    if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z)return 0;
    memcpy(feet,tr.endpos,sizeof(tr.endpos));feet[2]+=p->v.mins[2];
    return 1;
}

int AW_PitSpawns(void *world,float feet[2][3],unsigned short yaw[2]) {
    edict_t *p=world;
    vec3_t a={0,-150,-60},b={0,150,-60};
    if(!feet || !yaw || !ready(p) || !ground(p,a,512,feet[0]) || !ground(p,b,512,feet[1]))return 0;
    yaw[0]=16384;yaw[1]=49152;
    return 1;
}

/* Horizontal motion in the bowl. No floor within one walking step, or an
 * attempt to exit the floor envelope, leaves that player where it stood. */
static int walk(edict_t *p,const float from[3],const float delta[3],float out[3]) {
    vec3_t a,b;
    trace_t tr;
    memcpy(a,from,sizeof(a));a[2]-=p->v.mins[2];
    b[0]=a[0]+delta[0];b[1]=a[1]+delta[1];b[2]=a[2];
    if(delta[0]!=0 || delta[1]!=0){
        tr=SV_Move(a,p->v.mins,p->v.maxs,b,MOVE_NOBODIES,p);
        if(tr.startsolid || tr.allsolid)return 0;
        if(tr.endpos[0]>=-277 && tr.endpos[0]<=284 && tr.endpos[1]>=-221 &&
           tr.endpos[1]<=222 && ground(p,tr.endpos,8.5f,out))return 1;
    }
    return ground(p,a,8.5f,out);
}

/* Clip both moves at their first shared contact. Sweeping the relative
 * displacement also catches two fast fighters whose endpoints pass through.
 * A small margin keeps the published pair above the 14.64 minimum. */
static float contact(const float from[2][3],const float to[2][3]) {
    double x=from[0][0]-from[1][0],y=from[0][1]-from[1][1];
    double u=to[0][0]-to[1][0]-x,v=to[0][1]-to[1][1]-y;
    double a=u*u+v*v,b=x*u+y*v,c=x*x+y*y-14.68*14.68,d=b*b-a*c;
    if(b>=0 || a==0 || d<=0)return 1;
    if(c<=0)return 0;
    return (float)(c/(sqrt(d)-b));
}

int AW_PitTrace(void *world,const float from[2][3],const float delta[2][3],
                float out[2][3],int *clear) {
    edict_t *p=world;
    int i;
    float t;
    vec3_t a,b;
    trace_t tr;
    if(!from || !delta || !out || !clear || !ready(p))return 0;
    *clear=0;
    for(i=0;i<2;i++)if(!walk(p,from[i],delta[i],out[i]))return 0;
    t=contact(from,out);
    if(t<1){
        for(i=0;i<2;i++){
            a[0]=from[i][0]+(out[i][0]-from[i][0])*t;
            a[1]=from[i][1]+(out[i][1]-from[i][1])*t;
            a[2]=from[i][2]-p->v.mins[2];
            if(!ground(p,a,8.5f,out[i])){
                memcpy(out,from,2*sizeof(vec3_t));
                break;
            }
        }
    }
    memcpy(a,out[0],sizeof(a));memcpy(b,out[1],sizeof(b));a[2]+=24;b[2]+=24;
    /* a point trace: the engine's own zero box (the hull contract, test_engine_hulls) */
    tr=SV_Move(a,vec3_origin,vec3_origin,b,MOVE_NOBODIES,p);
    *clear=!tr.startsolid && !tr.allsolid && tr.fraction==1;
    return 1;
}
