/* What the use key acts on (FOCUS-NPC-OVERRIDES-ITEM-62): the rules as pure functions (aw_activate.h); host tested by
 * tests/aga_activate_rules_test.c. */
#include <math.h>
#include "aw_activate.h"

int AW_RayBox(const float origin[3],const float dir[3],const float mins[3],const float maxs[3],float *near_hit,
              float *far_hit){
    float lo=0,hi=1e30f,a,b,t;int j;
    for(j=0;j<3;j++){
        if(fabs(dir[j])<0.00001f){
            if(origin[j]<mins[j] || origin[j]>maxs[j])return 0;
            continue;
        }
        a=(mins[j]-origin[j])/dir[j];b=(maxs[j]-origin[j])/dir[j];
        if(a>b){t=a;a=b;b=t;}
        if(a>lo)lo=a;
        if(b<hi)hi=b;
        if(lo>hi)return 0;
    }
    if(near_hit)*near_hit=lo;
    if(far_hit)*far_hit=hi;
    return 1;
}
int AW_ActivateItemFirst(float item,float actor_near,float actor_far){
    if(item<0)return 0;
    if(actor_far<0)return 1;
    /* the item before the actor, or inside his box (the box is coarser than his body); behind him, he is in the way */
    (void)actor_near;
    return item<=actor_far;
}
float AW_ActivateNearest(float a,float b){
    if(a<0)return b;
    if(b<0)return a;
    return a<b?a:b;
}
void AW_AimEye(const float at[3],float dx,float dy,float lift,float eye[3],float *yaw,float *pitch){
    float flat;
    if(lift<0)lift=0;
    if(lift>AW_AIM_EYE-1)lift=AW_AIM_EYE-1;
    flat=(float)sqrt(AW_AIM_EYE*AW_AIM_EYE-lift*lift);
    eye[0]=at[0]+dx*flat;eye[1]=at[1]+dy*flat;eye[2]=at[2]+lift;
    *yaw=(float)(atan2(-dy,-dx)*180/3.14159265358979);
    *pitch=(float)(atan2(lift,flat)*180/3.14159265358979);
}
/* DBG-CONTAINER-AIM-NO-SPOT-59, DBG-CONTAINER-AIM-STALE-ROW-75 (aw_activate.h) */
int AW_AimLineClear(float stop,float length,float entry){
    if(!(length>0) || !(stop>=0))return 0;
    if(stop>=length-AW_AIM_LINE_SLACK)return 1;                    /* nothing before the point */
    return entry>=0 && entry<length && stop>=entry-AW_AIM_LINE_SLACK;   /* stopped at the target's own box */
}
/* FOCUS-NPC-OVERRIDES-ITEM-62 (aw_activate.h): a person's use box from his body, not from the every-pose box */
int AW_ActorPersonHull(const float mins[3],const float maxs[3]){
    static const float lo[3]={-AW_PERSON_HALF_X,-AW_PERSON_HALF_Y,0},hi[3]={AW_PERSON_HALF_X,AW_PERSON_HALF_Y,AW_PERSON_TOP};
    int j;
    if(!mins || !maxs)return 0;
    for(j=0;j<3;j++)if(fabs(mins[j]-lo[j])>0.01f || fabs(maxs[j]-hi[j])>0.01f)return 0;
    return 1;
}
int AW_ActorUseBox(int frames,int dead,int person,float scale,const float mins[3],const float maxs[3],float out_mins[3],
                   float out_maxs[3]){
    float lo[3],hi[3],half;int j;
    for(j=0;j<3;j++){lo[j]=mins[j];hi[j]=maxs[j];}   /* read first: OUT may be the stored box itself */
    for(j=0;j<3;j++){out_mins[j]=lo[j];out_maxs[j]=hi[j];}
    if(frames!=1 || !person)return AW_USEBOX_STORED;
    if(!(scale>0.01f && scale<64.0f))scale=1;
    if(dead){
        if(lo[2]+AW_BODY_TOP*scale<hi[2])out_maxs[2]=lo[2]+AW_BODY_TOP*scale;
        return AW_USEBOX_LYING;
    }
    /* a stored box beside the origin (a model drawn off its feet) is kept whole */
    for(j=0;j<2;j++){
        half=(j?AW_PERSON_HALF_Y:AW_PERSON_HALF_X)*scale;
        if(lo[j]>half || hi[j]<-half)return AW_USEBOX_STORED;
    }
    for(j=0;j<2;j++){
        half=(j?AW_PERSON_HALF_Y:AW_PERSON_HALF_X)*scale;
        if(lo[j]<-half)out_mins[j]=-half;
        if(hi[j]>half)out_maxs[j]=half;
    }
    return AW_USEBOX_BODY;
}
/* PLANT-BOX-AIM-69 (aw_activate.h): what stands inside a container's measured box wins over that container */
int AW_BoxHolds(const float centre[3],const float axis[3][3],const float point[3]){
    float d[3],len,e;int j,k;
    if(!centre || !axis || !point)return 0;
    for(j=0;j<3;j++)d[j]=point[j]-centre[j];
    for(k=0;k<3;k++){
        len=axis[k][0]*axis[k][0]+axis[k][1]*axis[k][1]+axis[k][2]*axis[k][2];
        if(!(len>1e-6f))return 0;
        e=(d[0]*axis[k][0]+d[1]*axis[k][1]+d[2]*axis[k][2])/len;   /* the box's own coordinate along k, -1..1 inside */
        if(e<-1 || e>1)return 0;
    }
    return 1;
}
int AW_AimTakes(float t,float nearest,float reach,int have_best,int best_box_holds_t,int own_box_holds_nearest){
    if(!(t>=0) || t>reach)return 0;
    if(!have_best)return t<=nearest;
    if(t<=nearest)return !own_box_holds_nearest;
    return best_box_holds_t;
}
int AW_PlantFirst(float item,float plant,int item_box_holds_plant){
    if(plant<0)return 0;
    if(item<0)return 1;
    return plant<item || item_box_holds_plant;
}
/* NAMED-ACTIVATOR-FOCUS-66 (aw_activate.h) */
float AW_FocusThingBesideActor(float thing,int named,float actor_near,float actor_far){
    if(!named || !(thing>=0) || !(actor_far>=0))return thing;
    return thing<actor_near?thing:-1;
}
float AW_FocusDistance(const aw_focus_aim_t *aim,int kind){
    if(!aim)return -1;
    switch(kind){
    case AW_FOCUS_ACTOR:return aim->actor_far<0?-1:aim->actor_near;
    case AW_FOCUS_THING:return aim->thing;
    case AW_FOCUS_DOOR:return aim->door;
    case AW_FOCUS_HINGED:return aim->hinged;
    }
    return -1;
}
/* TELEKINESIS-EFFECT-73 (aw_activate.h) */
float AW_TelekinesisReach(float magnitude){
    if(!(magnitude>0))return 0;
    if(magnitude>100000.0f)magnitude=100000.0f;   /* far past any map; keeps the product finite */
    return magnitude*AW_TELEKINESIS_UNITS_PER_FOOT*AW_TELEKINESIS_MAP_SCALE;
}
int AW_UseAtRange(float distance,float base){return distance>base;}
int AW_FocusTelekinesis(int kind,float distance,float base,int open){
    if(kind<=AW_FOCUS_NONE || kind>=AW_FOCUS_KINDS || !AW_UseAtRange(distance,base))return kind;
    if(kind==AW_FOCUS_ACTOR)return AW_FOCUS_NONE;            /* mwclass/actor.cpp 60-63 */
    if(kind==AW_FOCUS_DOOR && open)return AW_FOCUS_NONE;     /* mwclass/door.cpp 247-253 */
    return kind;                                              /* mwworld/class.hpp 320 */
}
/* HUD-TEXTS-OVERLAP-67 (aw_activate.h): the kinds in the order a tie goes */
int AW_FocusChoose(const aw_focus_aim_t *aim,int previous){
    static const int order[4]={AW_FOCUS_ACTOR,AW_FOCUS_THING,AW_FOCUS_HINGED,AW_FOCUS_DOOR};
    float d,best_d=-1,held;int i,best=AW_FOCUS_NONE,actor_out;
    if(!aim)return AW_FOCUS_NONE;
    /* an item or plant before the actor or inside his box takes him out of the choice (FOCUS-NPC-OVERRIDES-ITEM-62);
     * FOCUS-EYE-INSIDE-ACTOR-BOX-68: so does a load or hinged door the ray meets while the eye is INSIDE the actor's use
     * box (its entry 0): the box then says nothing of where his body is along the ray, and the original's focus is what
     * the crosshair ray meets first (OpenMW World::getFacedObject, a ray against the drawn meshes). A creature whose
     * drawn box is far wider than its body (a dreugh beside the sunken Unmarked Shipwreck, its box 0..50 around the
     * swimmer's eye) kept the focus from the trapdoor the crosshair was on (20 units off), and E did nothing. */
    actor_out=aim->actor_far<0 || AW_ActivateItemFirst(aim->thing,aim->actor_near,aim->actor_far) ||
              (aim->actor_near<=0 && (aim->door>=0 || aim->hinged>=0));
    for(i=0;i<4;i++){
        if(order[i]==AW_FOCUS_ACTOR && actor_out)continue;
        d=AW_FocusDistance(aim,order[i]);
        if(d<0)continue;
        if(best==AW_FOCUS_NONE || d<best_d){best=order[i];best_d=d;}
    }
    /* the frame before's kind stays while it is still met and the new one is not clearly nearer */
    if(best!=AW_FOCUS_NONE && previous!=best && previous>AW_FOCUS_NONE && previous<AW_FOCUS_KINDS &&
       !(previous==AW_FOCUS_ACTOR && actor_out) && (held=AW_FocusDistance(aim,previous))>=0 && held-best_d<AW_FOCUS_HOLD)
        return previous;
    return best;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73 (aw_activate.h): the sine of looking at the point ALONG the ground and UP from the
 * eye (0 at the eye itself) */
static float sine_at(float along,float up){
    float n=(float)sqrt(along*along+up*up);
    return n>0?up/n:0;
}
int AW_MeleeColumn(const aw_melee_aim_t *a,const float mins[3],const float maxs[3],float *near_hit,float aim[2]){
    float flat=(float)sqrt(a->dir[0]*a->dir[0]+a->dir[1]*a->dir[1]),lo=0,hi=a->limit,d,t0,t1,q,up,down,top,bottom,at,z;
    int j;
    if(!(a->limit>=0))return 0;
    /* the column along the ground: where its line enters and leaves the box's ground plan (a 2D slab test from 0) */
    for(j=0;j<2;j++){
        d=flat>.001f?a->dir[j]/flat:0;
        if(fabs(d)<0.00001f){             /* along the other axis, or looking straight up or down: the eye's own line */
            if(a->eye[j]<mins[j] || a->eye[j]>maxs[j])return 0;
            continue;
        }
        t0=(mins[j]-a->eye[j])/d;t1=(maxs[j]-a->eye[j])/d;
        if(t0>t1){q=t0;t0=t1;t1=q;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
        if(lo>hi)return 0;
    }
    /* the reach up and down: OpenMW isInMeleeReach's height difference, between the two bodies here */
    if(mins[2]-a->top>=a->reach || a->feet-maxs[2]>=a->reach)return 0;
    /* the body's highest and lowest sines in the column: a top above the eye is steepest at the near side, a top below
     * it at the far end; a bottom below the eye is steepest at the near side, one above it at the far end */
    up=maxs[2]-a->eye[2];down=mins[2]-a->eye[2];
    top=sine_at(up>0?lo:hi,up);bottom=sine_at(down<0?lo:hi,down);
    if(a->dir[2]-a->angle_z>top || a->dir[2]+a->angle_z<bottom)return 0;
    if(near_hit)*near_hit=lo;
    if(aim){
        at=lo+(hi-lo<2?(hi-lo)*.5f:1);
        z=flat>.001f?a->eye[2]+at*a->dir[2]/flat:(mins[2]+maxs[2])*.5f;
        q=(maxs[2]-mins[2])*.25f;
        if(z<mins[2]+q)z=mins[2]+q;
        if(z>maxs[2]-q)z=maxs[2]-q;
        aim[0]=at;aim[1]=z;
    }
    return 1;
}

/* Offset the aim line sideways only as far as the real silhouette. Raising its top changes only the angle test.
 * Keep the reach checks and the sight trace on the real body. Units are the same as a dagger's 32-unit reach. */
int AW_LargeMeleeColumn(const aw_melee_aim_t *a,const float mins[3],const float maxs[3],float *near_hit,float point[3]){
    aw_melee_aim_t b=*a;
    float flat=(float)sqrt(a->dir[0]*a->dir[0]+a->dir[1]*a->dir[1]),x,y,cx,cy,side,radius,offset;
    float high[3],near,aim[2],h=maxs[2]-mins[2];
    if(flat<.001f || h<=0 || h>22 || maxs[2]>=a->eye[2] || a->feet-maxs[2]>=a->reach)return 0;
    x=a->dir[0]/flat;y=a->dir[1]/flat;
    cx=(mins[0]+maxs[0])*.5f-a->eye[0];cy=(mins[1]+maxs[1])*.5f-a->eye[1];
    if(x*cx+y*cy<=0)return 0;
    side=x*cy-y*cx;
    radius=.5f*(fabs(y)*(maxs[0]-mins[0])+fabs(x)*(maxs[1]-mins[1]));
    offset=fabs(side)-radius;
    if(offset>3)return 0;
    if(offset<0)offset=0;
    else if(offset<2.99f && radius>.01f)offset+=.01f;   /* just inside a rotated corner */
    if(side<0)offset=-offset;
    b.eye[0]-=y*offset;b.eye[1]+=x*offset;
    high[0]=maxs[0];high[1]=maxs[1];high[2]=maxs[2]+10;
    if(high[2]>a->eye[2])high[2]=a->eye[2];
    if(!AW_MeleeColumn(&b,mins,high,&near,aim))return 0;
    near=(float)sqrt(near*near+offset*offset);
    if(near>a->limit)return 0;
    *near_hit=near;
    point[0]=b.eye[0]+x*aim[0];point[1]=b.eye[1]+y*aim[0];
    point[2]=(mins[2]+maxs[2])*.5f;
    return 1;
}
