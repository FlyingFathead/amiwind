/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ambient behaviour: the residents' Wander packages (aw_ambient.h, docs/NPC_PATHFINDING.md; NPC-WANDER-NOT-EXECUTED-35).
 *
 * Rules (OpenMW 0.51 apps/openmw/mwmechanics/aiwander.cpp, our own code): choose an action: an idle by the
 * original's roll (Idle2..Idle9 of the actor's animation table, played once), or with no idle and a distance, walk
 * to a random allowed destination other than the current one along the grid route; with no allowed destination
 * walk now and then (4 % per reaction, a flyer or a swimmer 8 %) to a random spot within 0.2..1 x the distance of the
 * start, straight, one that is neither hidden nor taken by another actor (ten tries), stopping at the roll after its
 * obstacle check side-steps, and turn toward it (v0.0.76, near_start); arrive within 64 original units; ten failed
 * steps in a row end a walk on the routes; a greeting pauses it; an
 * idle actor further than 1.6 x the activation distance (192) from every allowed destination walks back. The
 * reaction (destinations, the manual roll) runs every 0.25 s; the think (steps, frames) every think interval (0.1 s; chim actors ambient think S).
 * Actors further than OpenMW's processing range (7168 original units) from the player do nothing. Combat owns an
 * actor while it fights (AW_CombatSlotState): this module yields and resumes at the choice after.
 * Levelled creatures (v0.0.57): the creature a levelled reference gave runs its own record's Wander package on the
 * reference's compiled routes (find_actor). Creatures this module moves also check aggro on sight (aggro below).
 * Memory: only the first key of every 32 rows and the idle profiles stay resident; a lookup reads one block of rows.
 * Flyers (v0.0.57) fly straight to their destinations off the ground (fly below).
 * Doors (v0.0.66, WANDER-DOOR-RULE-66; door_ahead below): every 1.5 s of an idle, a wanderer on its routes that faces a
 * door within 1.6 x the activation distance walks on; a walker stuck with a door ahead within the activation distance
 * drops its destination and those its route passes, and walks to another.
 * Where the collision does not hold the ground (v0.0.69, CHIM-COLLISION-WALKS-67; aw_ambient.h AW_AmbientGroundMove):
 * the CHIM frame world holds the ground only around the player, so a walker farther out walks its route without the
 * collision (the original keeps every processed actor's cell in its physics) and is set on the floor when it is held
 * again; a walk without a route waits there. "chim actors ambient offground on|off" (default on).
 * Not done (said in docs/NPC_PATHFINDING.md): the package is not saved (an actor starts it again where it stands); a
 * spot near the start over water is not skipped for a walker. Occupied spots near the start are skipped since v0.0.76
 * (the original checks no other destination).
 * The records' package lists (v0.0.76, ACTOR-PACKAGES-NOT-HELD-66; seq_* below, aw_ambient.h AW_AmbientSequences): a
 * record whose list is more than one Wander runs its Wander, Travel, Follow, Escort and Activate packages in order, each
 * on the code the scripts' packages use, from id1/npc-packages.lut.
 * Routes at the placement (v0.0.67, WANDER-DOOR-AFTER-LOAD-67; AW_AmbientHomeOf, AW_AmbientPlacedAt): the compiled
 * routes are offsets from the reference's position, so a slot adds them to where the actor's placement put it, also
 * when a saved game or a left place's row moved the actor before its slot was made, and takes the destination nearest
 * where the actor stands as its current one (OpenMW 0.51 keeps the package's start in the save, aiwander.cpp
 * mInitialActorPosition, and getAllowedNodes ends in setCurrentPositionToClosestAllowedPosition). Before, a slot made
 * after the save's row moved its actor took its start from the saved spot (every destination moved by saved - placed),
 * and one made before the move went on with the walk it had begun at the placement: in the v0.0.67-dev2 opening
 * journey that walk took Fargoth from his saved spot toward his grid point by the Seyda Neen census office's street
 * door, where the player stood, and he stayed there.
 * Where a walk starts (v0.0.70, GUARD-STUCK-FACING-WALL-70; route_from_here, aw_ambient.h AW_AmbientRouteStart): at the
 * grid point nearest where the walker stands (OpenMW builds every path from the actor's position), not at the next
 * point after the walk before's destination; a step closer to its waypoint by less than half the step counts toward
 * the stuck steps (OpenMW's obstacle check, AW_AmbientSameSpot). "chim actors ambient routestart|progress on|off".
 */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_ambient.h"
#include "aw_maps.h"   /* AW_TerrainId (AW_AmbientMapExterior) */
#include "aw_town.h"

static unsigned long rd32(const unsigned char *p) {return (unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|p[3];}
static unsigned rd16(const unsigned char *p) {return (unsigned)p[0]<<8|p[1];}
static int sx16(unsigned v) {return v&0x8000u?(int)v-0x10000:(int)v;}

long AW_AmbientRowsSize(const unsigned char *h,long file_size) {
    unsigned long rows;
    if(memcmp(h,"AWAM",4) || rd16(h+4)!=1 || rd16(h+6)!=AW_AMBIENT_ROW)return -1;
    rows=rd32(h+8);
    if(rows>(unsigned long)(file_size/AW_AMBIENT_ROW))return -1;
    return AW_AMBIENT_HEADER+(long)rows*AW_AMBIENT_ROW;
}
long AW_AmbientProfilesSize(const aw_ambient_table_t *t) {return t->profiles*AW_AMBIENT_PROFILE;}

int AW_AmbientHeader(aw_ambient_table_t *t,const unsigned char *d,long file_size) {
    unsigned long points,hops,prof;long size;
    memset(t,0,sizeof(*t));
    if((size=AW_AmbientRowsSize(d,file_size))<0)return 0;
    t->rows=(long)rd32(d+8);points=rd32(d+12);hops=rd32(d+16);prof=rd32(d+20);
    t->multiplier=rd16(d+24);
    if(points>(unsigned long)(file_size/AW_AMBIENT_POINT) || hops>(unsigned long)file_size ||
       prof>(unsigned long)(file_size/AW_AMBIENT_PROFILE))return 0;
    t->points=(long)points;t->hop_bytes=(long)hops;t->profiles=(long)prof;
    t->points_at=size;t->hops_at=t->points_at+t->points*AW_AMBIENT_POINT;t->profiles_at=t->hops_at+t->hop_bytes;
    return t->profiles_at+t->profiles*AW_AMBIENT_PROFILE==file_size;
}
int AW_AmbientRowValid(const aw_ambient_table_t *t,const aw_ambient_row_t *r,const aw_ambient_row_t *prev) {
    if(!r->points || !r->destinations || r->destinations>r->points || r->destinations>AW_AMBIENT_MAX_DEST)return 0;
    if(r->first_point+r->points>(unsigned long)t->points)return 0;
    if(r->first_hop+(unsigned long)r->points*r->destinations>(unsigned long)t->hop_bytes)return 0;
    if((long)r->profile>=t->profiles)return 0;
    if(prev && (prev->ref>r->ref || (prev->ref==r->ref && prev->hash>=r->hash)))return 0;
    return 1;
}
int AW_AmbientOpen(aw_ambient_table_t *t,const unsigned char *d,long size,const unsigned char *profiles,long file_size) {
    long i;aw_ambient_row_t r,q;
    if(size<AW_AMBIENT_HEADER || AW_AmbientRowsSize(d,file_size)!=size || !AW_AmbientHeader(t,d,file_size))return 0;
    t->rows_data=d+AW_AMBIENT_HEADER;t->profile_data=profiles;
    for(i=0;i<t->rows;i++){
        AW_AmbientRow(t,i,&r);
        if(!AW_AmbientRowValid(t,&r,i?&q:NULL))return 0;
        q=r;
    }
    return 1;
}
void AW_AmbientLevelled(aw_ambient_row_t *routes,const aw_ambient_row_t *package) {
    /* the routes row keeps its reference, points and hops; the creature's package gives the rest */
    routes->distance=package->distance<routes->distance?package->distance:routes->distance;
    routes->duration=package->duration;routes->hour=package->hour;
    routes->flags=(unsigned char)(package->flags|AW_AMBIENT_LEVELLED);routes->profile=package->profile;
}
/* SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69: 1 for a reference made in play that takes its record's package: a script's
 * placement (aw_actors.h AW_ACTORS_PLACED, 0xF00000..0xFFFFFF) or a debug spawn (AW_ACTORS_SPAWNED, 0xE10000..0xE100FF);
 * never a summoned creature (AW_ACTORS_SUMMONED, 0xE00000..0xE000FF: it follows its caster) and never a reference of the
 * game's files. The numbers are aw_actors.h's (kept equal by tests/test_ambient_lut.py). */
int AW_AmbientMadeInPlay(unsigned long ref) {
    return (ref>=0xF00000ul && ref<=0xFFFFFFul) || (ref>=0xE10000ul && ref<0xE10100ul);
}
unsigned long AW_AmbientHash(const char *id) {
    unsigned long h=0x811C9DC5ul;int c;
    for(;*id;id++){c=(unsigned char)*id;if(c>='A' && c<='Z')c+=32;h=((h^(unsigned long)c)*0x01000193ul)&0xFFFFFFFFul;}
    return h;
}
void AW_AmbientRow(const aw_ambient_table_t *t,long i,aw_ambient_row_t *r) {
    const unsigned char *p=t->rows_data+i*AW_AMBIENT_ROW;
    r->ref=rd32(p);r->hash=rd32(p+4);r->distance=(unsigned short)rd16(p+8);r->duration=(unsigned short)rd16(p+10);
    r->hour=p[12];r->flags=p[13];r->points=p[14];r->destinations=p[15];
    r->first_point=rd32(p+16);r->first_hop=rd32(p+20);r->profile=(unsigned short)rd16(p+24);
}
long AW_AmbientFind(const aw_ambient_table_t *t,unsigned long ref,unsigned long hash) {
    long lo=0,hi=t->rows-1;
    while(lo<=hi){
        long mid=(lo+hi)/2;const unsigned char *p=t->rows_data+mid*AW_AMBIENT_ROW;
        unsigned long r=rd32(p),h=rd32(p+4);
        if(r==ref && h==hash)return mid;
        if(r<ref || (r==ref && h<hash))lo=mid+1;else hi=mid-1;
    }
    return -1;
}
void AW_AmbientBlobAt(const aw_ambient_table_t *t,const aw_ambient_row_t *r,long *points_at,long *points_bytes,
                      long *hops_at,long *hops_bytes) {
    *points_at=t->points_at+(long)r->first_point*AW_AMBIENT_POINT;*points_bytes=(long)r->points*AW_AMBIENT_POINT;
    *hops_at=t->hops_at+(long)r->first_hop;*hops_bytes=(long)r->points*r->destinations;
}
void AW_AmbientProfile(const aw_ambient_table_t *t,int index,unsigned short cdf[8]) {
    int i;
    for(i=0;i<8;i++)cdf[i]=(unsigned short)(index>=0 && index<t->profiles?rd16(t->profile_data+AW_AMBIENT_PROFILE*index+2*i):0);
}

void AW_AmbientIdleProfile(const unsigned char chances[8],unsigned multiplier,unsigned short cdf[8]) {
    unsigned long weight[8],run=0;int c[8],i,j,x2;
    for(i=0;i<8;i++)c[i]=chances[i]>100?100:chances[i];
    if(multiplier>65535)multiplier=65535;
    for(i=0;i<8;i++){
        unsigned long total=0;
        for(x2=1;x2<200 && x2<2*c[i];x2+=2){
            unsigned long p=65536ul;
            for(j=0;j<8;j++)if(j!=i){
                int below=x2<2*c[j]?x2:2*c[j];
                p=p*(unsigned long)(200-2*c[j]+below)/200ul;
            }
            total+=p;
        }
        weight[i]=total/100ul;
    }
    for(i=0;i<8;i++){
        run+=weight[i]*multiplier/65535ul;
        cdf[i]=(unsigned short)(run>65535ul?65535ul:run);
    }
}
int AW_AmbientPickIdle(const unsigned short cdf[8],unsigned roll) {
    int i;
    for(i=0;i<8;i++)if(roll<cdf[i])return i+2;
    return 0;
}
int AW_AmbientWithin(int x,int y,int z,unsigned distance) {
    unsigned long d;
    if(x<-16383 || x>16383 || y<-16383 || y>16383 || z<-16383 || z>16383)return 0;
    d=(unsigned long)((long)x*x)+(unsigned long)((long)y*y)+(unsigned long)((long)z*z);
    return d<=(unsigned long)distance*distance/16ul;
}

void AW_AmbientPoint(const aw_ambient_pkg_t *p,int i,int xyz[3],int *kind) {
    const unsigned char *b=p->blob+AW_AMBIENT_POINT*i;
    xyz[0]=sx16(rd16(b));xyz[1]=sx16(rd16(b+2));xyz[2]=sx16(rd16(b+4));
    if(kind)*kind=b[6];
}
static int allowed(const aw_ambient_pkg_t *p,int i) {return (p->allowed[i>>3]>>(i&7))&1;}
void AW_AmbientAllow(aw_ambient_pkg_t *p,unsigned distance) {
    int i,grid=0,kind,xyz[3];
    memset(p->allowed,0,sizeof(p->allowed));p->count=0;p->cur=0;p->distance=(unsigned short)distance;
    if(distance)for(i=0;i<p->destinations;i++){
        AW_AmbientPoint(p,i,xyz,&kind);
        if(kind==AW_AMBIENT_GRID && AW_AmbientWithin(xyz[0],xyz[1],xyz[2],distance)){p->allowed[i>>3]|=(unsigned char)(1<<(i&7));grid++;}
    }
    if(grid==1)for(i=0;i<p->destinations;i++){
        AW_AmbientPoint(p,i,xyz,&kind);
        if(kind==AW_AMBIENT_HOME || (kind==AW_AMBIENT_PARTWAY && distance==p->record_distance))
            p->allowed[i>>3]|=(unsigned char)(1<<(i&7));
    }
    for(i=0;i<p->destinations;i++)if(allowed(p,i))p->count++;
    AW_AmbientCurrent(p,0,0,0);                    /* the one closest to the start */
    p->manual=(unsigned char)(distance>0 && p->count<2);
}
/* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74 (aw_ambient.h): the same around a centre at an offset from the start. The start
 * and the part-way points belong to the start: away from it they are not added (one grid point is too few there: the
 * package wanders near its centre by hand). */
void AW_AmbientAllowAt(aw_ambient_pkg_t *p,unsigned distance,int x,int y,int z) {
    int i,kind,xyz[3];
    if(!x && !y && !z){AW_AmbientAllow(p,distance);return;}
    memset(p->allowed,0,sizeof(p->allowed));p->count=0;p->cur=0;p->distance=(unsigned short)distance;
    if(distance)for(i=0;i<p->destinations;i++){
        AW_AmbientPoint(p,i,xyz,&kind);
        if(kind==AW_AMBIENT_GRID && AW_AmbientWithin(xyz[0]-x,xyz[1]-y,xyz[2]-z,distance))
            p->allowed[i>>3]|=(unsigned char)(1<<(i&7));
    }
    for(i=0;i<p->destinations;i++)if(allowed(p,i))p->count++;
    AW_AmbientCurrent(p,x,y,z);                    /* the one closest to the centre */
    p->manual=(unsigned char)(distance>0 && p->count<2);
}
/* WANDER-DOOR-AFTER-LOAD-67 (aw_ambient.h): the allowed destination nearest an offset, the first of equals */
static long axis(long d) {return d<-16383?-16383:d>16383?16383:d;}   /* three squares within a 32-bit long */
void AW_AmbientCurrent(aw_ambient_pkg_t *p,int x,int y,int z) {
    int i,xyz[3];long best=-1,d,dx,dy,dz;
    for(i=0;i<p->destinations;i++)if(allowed(p,i)){
        AW_AmbientPoint(p,i,xyz,NULL);
        dx=axis((long)xyz[0]-x);dy=axis((long)xyz[1]-y);dz=axis((long)xyz[2]-z);d=dx*dx+dy*dy+dz*dz;
        if(best<0 || d<best){best=d;p->cur=(unsigned char)i;}
    }
}
void AW_AmbientHomeOf(const float origin[3],const float *placed,int routes,float home[3]) {
    const float *from=routes && placed?placed:origin;
    home[0]=from[0];home[1]=from[1];home[2]=from[2];
}
int AW_AmbientPickDestination(const aw_ambient_pkg_t *p,unsigned roll) {
    /* the allowed destinations other than cur (WANDER-DOOR-RULE-66: cur itself may have been dropped) */
    int i,k,n=p->count-(p->count && p->cur<p->destinations && allowed(p,p->cur));
    if(n<1)return -1;
    k=(int)(roll%(unsigned)n);
    for(i=0;i<p->destinations;i++)if(allowed(p,i) && i!=p->cur && k--==0)return i;
    return -1;
}
/* ---- WANDER-DOOR-RULE-66: the doors (rules from OpenMW 0.51 apps/openmw/mwmechanics/obstacle.cpp getNearbyDoor and
 * aiwander.cpp onIdleStatePerFrameActions, evadeObstacles, trimAllowedPositions, setPathToAnAllowedPosition; our own
 * code) ---- */
void AW_AmbientForward(float sin_yaw,float cos_yaw,float forward[2]) {
    forward[0]=-sin_yaw;forward[1]=cos_yaw;     /* a converted character faces its local +Y: yaw + 90 degrees */
}
int AW_AmbientDoorAhead(const float at[2],const float forward[2],const float door[2],float distance) {
    float dx=door[0]-at[0],dy=door[1]-at[1],d2=dx*dx+dy*dy,along=dx*forward[0]+dy*forward[1];
    if(!(d2>0) || d2>distance*distance)return 0;   /* on the actor's own spot (OpenMW: no direction), or too far */
    return along>0 && 4*along*along>=d2;          /* no more than 60 degrees off: the cosine at least 0.5 */
}
int AW_AmbientIdleCheck(const aw_ambient_pkg_t *p) {return p->distance && !p->manual;}
int AW_AmbientTrimRoute(aw_ambient_pkg_t *p,int at,int goal) {
    int i,n=0,step,others=0;
    if(at<0 || at>=p->points || goal<0 || goal>=p->destinations)return 0;
    /* the allowed destinations the route passes after AT and before GOAL (OpenMW keeps the remaining path's first
     * point, the waypoint walked to) */
    for(i=at,step=0;i!=goal && step<p->points;step++){
        if((i=AW_AmbientHop(p,i,goal))<0)break;
        if(i!=goal && i<p->destinations && allowed(p,i)){p->allowed[i>>3]&=(unsigned char)~(1u<<(i&7));n++;}
    }
    /* the goal itself while at least three others stay (OpenMW puts it back after the next pick otherwise) */
    for(i=0;i<p->destinations;i++)if(i!=goal && allowed(p,i))others++;
    if(others>=3 && allowed(p,goal)){p->allowed[goal>>3]&=(unsigned char)~(1u<<(goal&7));n++;}
    p->count=(unsigned char)(others+allowed(p,goal));
    p->manual=(unsigned char)(p->distance>0 && p->count<2);   /* fewer than two left: near its start, as OpenMW */
    return n;
}
int AW_AmbientHop(const aw_ambient_pkg_t *p,int from,int goal) {
    int h;
    if(from<0 || from>=p->points || goal<0 || goal>=p->destinations)return -1;
    h=p->blob[AW_AMBIENT_POINT*p->points+from*p->destinations+goal];
    return h==AW_AMBIENT_NONE || h>=p->points?-1:h;
}
int AW_AmbientNearest(const aw_ambient_pkg_t *p,int x,int y,int z) {
    int i,best=-1,xyz[3];long d,bd=0;
    for(i=0;i<p->points;i++){
        AW_AmbientPoint(p,i,xyz,NULL);
        d=(long)(xyz[0]-x)*(xyz[0]-x)+(long)(xyz[1]-y)*(xyz[1]-y)+(long)(xyz[2]-z)*(xyz[2]-z);
        if(best<0 || d<bd){best=i;bd=d;}
    }
    return best;
}
/* AITravel's planning (v0.0.57; rules in the engine part's AITravel note): the range check and the route ends */
int AW_AmbientTravelInRange(int dx,int dy,int dz) {return AW_AmbientWithin(dx,dy,dz,7168u);}
int AW_AmbientTravelPlan(const aw_ambient_pkg_t *p,int fx,int fy,int fz,int tx,int ty,int tz,int *goal) {
    int i,best=-1,xyz[3];long bd=0;
    *goal=-1;
    if(!p || !p->blob || !p->destinations)return -1;
    for(i=0;i<p->destinations;i++){
        long dx,dy,dz,d;AW_AmbientPoint(p,i,xyz,NULL);
        dx=xyz[0]-tx;dy=xyz[1]-ty;dz=xyz[2]-tz;d=dx*dx+dy*dy+dz*dz;
        if(best<0 || d<bd){best=i;bd=d;}
    }
    *goal=best;
    return AW_AmbientNearest(p,fx,fy,fz);
}
/* AIFollowCell and AIEscort (v0.0.62; rules from OpenMW 0.51 aifollow.cpp and aiescort.cpp execute, our own code; the
 * distances in engine units, original units x 0.25). The follow: done near the final point only in the place the
 * package names. The escort: it waits outside its place; while the target is within the keep-up distance (450 at the
 * start, then the actor's half extent + 450 while near) it walks on, and it waits once the target falls behind (the
 * half extent + 250 then, so the two do not flip); arrived within 64 (the travel's tolerance), it is done. */
#define ESCORT_START 112.5f     /* aiescort.hpp mMaxDist 450 */
#define ESCORT_NEAR 112.5f      /* maxHalfExtent + 450 */
#define ESCORT_FAR 62.5f        /* maxHalfExtent + 250 */
#define ESCORT_ARRIVE 16.0f     /* 64: the travel's arrival tolerance */
static int in_place(long place,long room) {return place>0?room==place:place<0?room==0:1;}
int AW_AmbientFollowDone(long place,long room,float dist2,float fd) {
    if(place<0 || (place>0 && room!=place))return 0;
    return dist2<fd*fd;
}
int AW_AmbientEscortStep(long place,long room,float target2,float dest2,float hull,float *max) {
    if(!in_place(place,room))return AW_ESCORT_WAIT;
    if(*max<=0)*max=ESCORT_START;
    if(target2<=*max**max){
        if(dest2<=ESCORT_ARRIVE*ESCORT_ARRIVE)return AW_ESCORT_DONE;
        *max=hull+ESCORT_NEAR;
        return AW_ESCORT_WALK;
    }
    *max=hull+ESCORT_FAR;
    return AW_ESCORT_WAIT;
}
/* CHIM-COLLISION-WALKS-67 (aw_ambient.h): the walk where the collision does not hold the ground */
int AW_AmbientGroundMove(int ground_here,int ground_there,int route,int on) {
    if(!on || (ground_here && ground_there))return AW_AMBIENT_MOVE_STEP;
    return route?AW_AMBIENT_MOVE_ROUTE:AW_AMBIENT_MOVE_WAIT;
}
float AW_AmbientRouteHeight(float z,float target_z,float step,float len) {
    if(!(len>step) || !(len>0))return target_z;
    return z+(target_z-z)*step/len;
}
/* GUARD-STUCK-FACING-WALL-70 (aw_ambient.h): a walk's first waypoint from where the actor stands, and the progress rule.
 * Differences are clamped as AW_AmbientCurrent's (axis), so three products stay within a 32-bit long. */
int AW_AmbientRouteStart(const aw_ambient_pkg_t *p,int x,int y,int z,int goal,int *beyond) {
    int i,near=-1,kind,xyz[3],a[3],next;long d,bd=0,dx,dy,dz;
    *beyond=-1;
    if(!p || !p->blob || goal<0 || goal>=p->destinations)return -1;
    for(i=0;i<p->points;i++){
        AW_AmbientPoint(p,i,xyz,&kind);
        if(kind!=AW_AMBIENT_GRID)continue;
        dx=axis((long)xyz[0]-x);dy=axis((long)xyz[1]-y);dz=axis((long)xyz[2]-z);d=dx*dx+dy*dy+dz*dz;
        if(near<0 || d<bd){near=i;bd=d;}
    }
    if(near<0)return -1;
    if(near==goal)return goal;
    AW_AmbientPoint(p,goal,xyz,&kind);
    if(kind!=AW_AMBIENT_GRID){
        dx=axis((long)xyz[0]-x);dy=axis((long)xyz[1]-y);dz=axis((long)xyz[2]-z);
        if(dx*dx+dy*dy+dz*dz<bd)return goal;   /* the start or a part-way point nearer than every grid point */
    }
    if((next=AW_AmbientHop(p,near,goal))<0)return -1;
    if(next!=near){
        AW_AmbientPoint(p,near,a,NULL);AW_AmbientPoint(p,next,xyz,NULL);
        if(axis((long)xyz[0]-a[0])*axis((long)x-a[0])+axis((long)xyz[1]-a[1])*axis((long)y-a[1])+
           axis((long)xyz[2]-a[2])*axis((long)z-a[2])>0)*beyond=next;
    }
    return near;
}
int AW_AmbientSameSpot(float before,float after,float step) {return !(before-after>=0.5f*step);}
/* aw_ambient.h: a follower through a door (OpenMW actionteleport.cpp; the order of its checks: not dead and
 * following, then stayoutside, then the distance, then the fight with the player) */
int AW_AmbientFollowerChoice(int running,int combat,int fights_player,int stay_outside,int from_exterior,
                             int to_exterior,float dist2) {
    if(combat==2)return AW_FOLLOWER_DEAD;
    if(running==2)return AW_FOLLOWER_ESCORTS;
    if(running==3)return AW_FOLLOWER_PURSUES;
    if(running!=1)return AW_FOLLOWER_ENDED;
    if(stay_outside==1 && from_exterior && !to_exterior)return AW_FOLLOWER_STAYS_OUT;
    if(!(dist2<=AW_FOLLOWER_RANGE*AW_FOLLOWER_RANGE))return AW_FOLLOWER_FAR;
    if(combat==1 && fights_player)return AW_FOLLOWER_FIGHTS_YOU;
    return AW_FOLLOWER_COMES;
}
int AW_AmbientMapExterior(const char *map) {
    int t;
    if(!map || !map[0])return 0;
    if((t=AW_TerrainId(map))>=0)return t<AW_MOURNHOLD_TERRAIN_BASE;
    return AW_TownFind(map)>=0 || AW_TownRegionMap(map)>=0;
}
int AW_AmbientTravelNear(float dist_xy,float half_height,float step,float dt,float *near_for) {
    float tolerance=step>AW_AMBIENT_TRAVEL_TOLERANCE?step:AW_AMBIENT_TRAVEL_TOLERANCE;
    if(!(dist_xy-half_height<=tolerance)){*near_for=0;return 0;}   /* farther: the time starts over */
    if(dt>0)*near_for+=dt;
    return *near_for>=AW_AMBIENT_TRAVEL_FINISH;
}
int AW_AmbientTravelEnd(int cause,int straight,float dist2,float arrive) {
    if(cause<0 || cause>=AW_AMBIENT_ENDS)return AW_AMBIENT_GO_ON;
    /* the routes brought it to their last point, not strictly within the arrival of the target: straight on */
    if(cause==AW_AMBIENT_END_ARRIVED && !straight && !(dist2<arrive*arrive))return AW_AMBIENT_GO_ON;
    return cause;
}
const char *AW_AmbientEndName(int reason) {
    static const char *const names[AW_AMBIENT_ENDS+1]={"ARRIVED","PROXIMITY","STUCK","INTERRUPTED","GROUND","DURATION",
                                                       "NOT-ENDED"};
    return reason>=0 && reason<=AW_AMBIENT_ENDS?names[reason]:"?";
}
const char *AW_AmbientEndOutcome(int reason) {
    static const char *const outcomes[AW_AMBIENT_ENDS+1]={"came to its target","came to its target","gave up","replaced",
                                                          "gave up","its time ran out","running"};
    return reason>=0 && reason<=AW_AMBIENT_ENDS?outcomes[reason]:"?";
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): OpenMW's obstacle check on a travel's walk (aw_ambient.h; the OpenMW
 * 0.53 tree, obstacle.cpp ObstacleCheck::update and takeEvasiveAction) and the old end rule after its rounds */
static const signed char evade_ways[AW_AMBIENT_EVADE_WAYS][2]={{1,1},{1,0},{1,-1},{0,-1},{-1,-1},{-1,0},{-1,1}};
static float span3(const float *a,const float *b) {
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return (float)sqrt(x*x+y*y+z*z);
}
void AW_AmbientObstacleStart(aw_ambient_obstacle_t *o) {
    memset(o,0,sizeof(*o));o->state=AW_OBSTACLE_INITIAL;o->dir=AW_AMBIENT_EVADE_WAYS-1;o->leg=-1;
}
int AW_AmbientObstacleUpdate(aw_ambient_obstacle_t *o,const float pos[3],const float dest[3],float speed,float dt,
                             float goal,int leg,int give_up) {
    float same,before,now;int k;
    if(o->state==AW_OBSTACLE_INITIAL){                    /* the first think: where it stands (no check) */
        o->state=AW_OBSTACLE_NORM;o->duration=0;
        for(k=0;k<3;k++){o->prev[k]=pos[k];o->dest[k]=dest[k];}
        o->initial=span3(dest,pos);
        return AW_OBSTACLE_WALK;
    }
    if(o->state==AW_OBSTACLE_EVADE){                      /* the side-step runs its second, then it walks on */
        o->duration+=dt;
        if(!(o->duration<AW_AMBIENT_EVADE_TIME)){
            o->state=AW_OBSTACLE_NORM;o->duration=0;for(k=0;k<3;k++)o->prev[k]=pos[k];
            return AW_OBSTACLE_WALK;
        }
        return AW_OBSTACLE_SIDESTEP;
    }
    if(dest[0]!=o->dest[0] || dest[1]!=o->dest[1] || dest[2]!=o->dest[2]){   /* a new point: measured from the last place */
        o->initial=span3(dest,o->prev);for(k=0;k<3;k++)o->dest[k]=dest[k];
    }
    same=AW_AMBIENT_SAME_SPOT*speed*dt;before=span3(dest,o->prev);now=span3(dest,pos);
    for(k=0;k<3;k++)o->prev[k]=pos[k];
    if(before-now>=same && o->initial-now>=same){o->state=AW_OBSTACLE_NORM;o->duration=0;return AW_OBSTACLE_WALK;}
    if(o->state==AW_OBSTACLE_NORM){o->state=AW_OBSTACLE_CHECK;o->duration=dt;o->initial=now;return AW_OBSTACLE_WALK;}
    o->duration+=dt;
    if(o->duration<AW_AMBIENT_SAME_SPOT_TIME)return AW_OBSTACLE_WALK;
    /* an evasion starts: one more of this run, or the first of a new one (on another leg, or nearer the target) */
    if(o->rounds && leg==o->leg && !(goal<=o->mark-AW_AMBIENT_TRAVEL_TOLERANCE)){
        if(o->rounds>=AW_AMBIENT_EVADE_ROUNDS){
            if(give_up)return AW_OBSTACLE_GIVE_UP;
        }else o->rounds++;
    }else{o->rounds=1;o->leg=(short)leg;o->mark=goal;}
    o->state=AW_OBSTACLE_EVADE;o->duration=0;o->dir=(unsigned char)((o->dir+1)%AW_AMBIENT_EVADE_WAYS);
    if(o->evasions<65535)o->evasions++;
    return AW_OBSTACLE_SIDESTEP;
}
void AW_AmbientEvadeMove(int dir,float fx,float fy,float step,float out[2]) {
    float len=(float)sqrt(fx*fx+fy*fy),x,y,n;
    out[0]=out[1]=0;
    if(dir<0 || dir>=AW_AMBIENT_EVADE_WAYS || !(len>0))return;
    fx/=len;fy/=len;
    /* its right hand is its facing turned a quarter clockwise (fy, -fx); the way's parts: to the right, forward */
    x=evade_ways[dir][0]*fy+evade_ways[dir][1]*fx;y=-evade_ways[dir][0]*fx+evade_ways[dir][1]*fy;
    n=(float)sqrt(x*x+y*y);
    out[0]=x/n*step;out[1]=y/n*step;
}
const char *AW_AmbientObstacleName(int state) {
    static const char *const names[AW_OBSTACLE_STATES]={"start","walking","same spot","side-stepping"};
    return state>=0 && state<AW_OBSTACLE_STATES?names[state]:"?";
}
void AW_AmbientShadowStart(aw_ambient_shadow_t *w) {
    memset(w,0,sizeof(*w));w->timer=AW_OPENMW_TRAVEL_FINISH;w->at=-1;w->tolerance=AW_OPENMW_END_TOLERANCE;
}
static void shadow_finish(aw_ambient_shadow_t *w,float since,int how) {if(!w->finished){w->finished=how;w->at=since;}}
int AW_AmbientShadowTick(aw_ambient_shadow_t *w,float since,float dt,float plane,float dist3,float half,float speed,
                         int three_d,int greeting) {
    float tolerance;
    if(!(dt>0))return w->finished;
    if(greeting){w->greeting+=dt;return w->finished;}               /* aitravel.cpp 79-82: nothing runs */
    if((three_d?dist3:plane)<AW_OPENMW_PATH_TOLERANCE)shadow_finish(w,since,2);   /* pathTo done (94) */
    w->tolerance=tolerance=speed*dt>AW_OPENMW_END_TOLERANCE?speed*dt:AW_OPENMW_END_TOLERANCE;
    if(plane-half>tolerance){w->timer=AW_OPENMW_TRAVEL_FINISH;w->near_run=0;return w->finished;}   /* 112-115 */
    w->near_run+=dt;if(w->near_run>w->near_best)w->near_best=w->near_run;
    w->timer-=dt;                                                    /* 118-123 */
    if(!(w->timer>0))shadow_finish(w,since,1);
    return w->finished;
}
int AW_AmbientShadowCell(int ours,int openmw) {
    int done=ours==AW_AMBIENT_END_ARRIVED || ours==AW_AMBIENT_END_PROXIMITY || ours==AW_AMBIENT_END_STUCK ||
             ours==AW_AMBIENT_END_GROUND || ours==AW_AMBIENT_END_DURATION;
    return done?(openmw?AW_SHADOW_BOTH_DONE:AW_SHADOW_OURS_DONE):(openmw?AW_SHADOW_OPENMW_DONE:AW_SHADOW_BOTH_GOING);
}
const char *AW_AmbientShadowCellName(int cell) {
    static const char *const names[AW_SHADOW_CELLS]={"both done","ours done, OpenMW going","ours going, OpenMW done",
                                                     "both going"};
    return cell>=0 && cell<AW_SHADOW_CELLS?names[cell]:"?";
}
int AW_AmbientShadowVerdict(const aw_ambient_shadow_t *w,int ours,float plane,float half) {
    if(AW_AmbientShadowCell(ours,0)!=AW_SHADOW_OURS_DONE)return AW_SHADOW_INTERRUPTED;
    if(w->finished)return AW_SHADOW_QUALIFIED;
    return plane-half>w->tolerance?AW_SHADOW_OUTSIDE:AW_SHADOW_NEAR_PENDING;
}
const char *AW_AmbientShadowVerdictName(int verdict) {
    static const char *const names[AW_SHADOW_VERDICTS]={"QUALIFIED","NEAR_PENDING","OUTSIDE","INTERRUPTED"};
    return verdict>=0 && verdict<AW_SHADOW_VERDICTS?names[verdict]:"?";
}
int AW_AmbientShadowEarly(int ours,int verdict) {return ours==AW_AMBIENT_END_STUCK && verdict==AW_SHADOW_OUTSIDE;}
int AW_AmbientTravelRecordLine(char *out,int size,const aw_ambient_travel_record_t *r) {
    char by[160],journal[128],openmw[64],verdict[64];
    if(r->dialogue[0] && r->entry>=0)
        snprintf(by,sizeof(by),"the dialogue result of topic %s, table entry %ld, script %s",r->dialogue,r->entry,
                 r->script[0]?r->script:"none");
    else snprintf(by,sizeof(by),"script %s",r->script[0]?r->script:"none");
    if(r->quest[0] && r->before>=0)snprintf(journal,sizeof(journal),"journal %s %ld at the start, %ld now",r->quest,r->before,
                                            r->after);
    else snprintf(journal,sizeof(journal),"journal none");
    if(r->openmw)snprintf(openmw,sizeof(openmw),"yes, at %.2f s (%s)",r->openmw_at,r->openmw==2?"its path's end":"its timer");
    else snprintf(openmw,sizeof(openmw),"no");
    if(r->verdict==AW_SHADOW_NEAR_PENDING)snprintf(verdict,sizeof(verdict),"NEAR_PENDING, %.2f s of its timer left",r->left);
    else snprintf(verdict,sizeof(verdict),"%s%s",AW_AmbientShadowVerdictName(r->verdict),
                  AW_AmbientShadowEarly(r->reason,r->verdict)?", possibly early":"");
    return snprintf(out,(size_t)size,"travel %s (%s): reference %lu (%s), ordered by %s, %s; target %.1f %.1f %.1f, at %.1f "
                    "%.1f %.1f (original units): %.1f left in the plane, half height %.1f, %d evasions in a row (the old end "
                    "after %d), near the target %.2f s at most; OpenMW's end rule on this walk: %s, would finish: %s; "
                    "greeting %.2f s; after %.2f s: %s",
                    AW_AmbientEndName(r->reason),AW_AmbientEndOutcome(r->reason),r->ref,r->id[0]?r->id:"no record id",by,
                    journal,r->target[0],r->target[1],r->target[2],r->final[0],r->final[1],r->final[2],r->plane,r->half,
                    r->stuck,r->stuck_steps,r->near_best,verdict,openmw,r->greeting,r->seconds,
                    AW_AmbientShadowCellName(AW_AmbientShadowCell(r->reason,r->openmw)));
}

/* ---- ACTOR-PACKAGES-NOT-HELD-66: the record package lists (aw_ambient.h AW_AmbientSequences and after) ---- */
long AW_AmbientSequences(const unsigned char *d,long size) {
    unsigned long records,entries,i,prev=0;
    if(!d || size<AW_PK_HEADER || memcmp(d,"AWRP",4) || rd16(d+4)!=1 || rd16(d+6)!=AW_PK_ENTRY)return -1;
    records=rd32(d+8);entries=rd32(d+12);
    if(records>65535ul || entries>65535ul ||
       (unsigned long)size!=AW_PK_HEADER+AW_PK_RECORD*records+AW_PK_ENTRY*entries)return -1;
    for(i=0;i<records;i++){
        const unsigned char *r=d+AW_PK_HEADER+AW_PK_RECORD*i;unsigned long h=rd32(r),first=rd16(r+4),count=r[6];
        if((i && h<=prev) || !count || count>AW_PK_MAX || first+count>entries)return -1;
        prev=h;
    }
    for(i=0;i<entries;i++)if(d[AW_PK_HEADER+AW_PK_RECORD*records+AW_PK_ENTRY*i]>AW_PK_ACTIVATE)return -1;
    return (long)records;
}
int AW_AmbientSequenceFind(const unsigned char *d,long records,unsigned long hash,unsigned *first) {
    long lo=0,hi=records-1;
    while(lo<=hi){
        long mid=(lo+hi)/2;const unsigned char *r=d+AW_PK_HEADER+AW_PK_RECORD*mid;unsigned long h=rd32(r);
        if(h==hash){if(first)*first=rd16(r+4);return r[6];}
        if(h<hash)lo=mid+1;else hi=mid-1;
    }
    return 0;
}
static float rdf32(const unsigned char *p) {unsigned long v=rd32(p);unsigned int u=(unsigned int)v;float f;memcpy(&f,&u,4);return f;}
void AW_AmbientSequenceEntry(const unsigned char *d,long records,unsigned index,aw_ambient_seq_entry_t *e) {
    const unsigned char *p=d+AW_PK_HEADER+AW_PK_RECORD*records+AW_PK_ENTRY*(unsigned long)index;int i;
    memset(e,0,sizeof(*e));
    e->kind=p[0];e->flags=p[1];e->duration=(int)rd16(p+2);
    if(e->kind==AW_PK_WANDER){e->distance=(int)rd16(p+4);e->hour=p[6];memcpy(e->idle,p+8,8);}
    else for(i=0;i<3;i++)e->xyz[i]=rdf32(p+4+4*i);
    e->target=rd32(p+16);
    {unsigned long v=rd32(p+20);e->place=v&0x80000000ul?-(long)(~v&0x7FFFFFFFul)-1:(long)v;}   /* i32, any long */
}
int AW_AmbientSequenceNext(int count,int at,int repeat,unsigned long *gone) {
    int k;
    if(count<=0 || count>AW_PK_MAX || at<0 || at>=count)return -1;
    if(!repeat)*gone|=1ul<<at;
    for(k=1;k<=count;k++){int j=(at+k)%count;if(!(*gone&(1ul<<j)))return j;}
    return -1;
}

#ifndef AW_AMBIENT_HOST_TEST
/* ------------------------------------------------------------------ the engine part */
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_skel.h"
#include "aw_npcpath.h"
#include "aw_follow.h"   /* the one follow think (ESCORT-FOLLOW-63) */
#include "aw_actors.h"
#include "aw_move.h"
#include "aw_clock.h"
#include "aw_tryalloc.h"
#include "aw_mwvm.h"
#include "aw_combat.h"
#include "aw_combat_were.h"   /* the werewolf's Fight on sight (WEREWOLF-FORM-NO-REACTION-71): not in aw_combat.h */
#include "aw_dial.h"
#include "aw_spike.h"
#include "aw_crime.h"
#include "aw_actorstate.h"
#include "aw_effects.h"       /* AW_EffectsMagnitude: a Paralyze holds a walker (ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76) */
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_rest.h"          /* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the rest's enemies rule (AW_RestEnemyNear) */
#include "aw_inventory.h"   /* AW_ActivateDistance, AW_PlacedDoors (WANDER-DOOR-RULE-66) */
#include "aw_hinged_door.h" /* AW_HingedDoorShut (WANDER-DOOR-RULE-66) */
#include "aw_actor_clip.h"  /* a creature's own box at its drawn scale: its eye level (CREATURE-SCALE-NOT-HELD-66) */
#include "aw_story.h"       /* AW_StoryRestricted (OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69) */
int AW_AreaPlaceKeys(unsigned long *keys,int max,unsigned long *generation);   /* aw_inventory.c */

#define SLOTS 128
#define ACTOR_RANGE 1792.0f       /* OpenMW's actors processing range 7168 x 0.25 */
#define REGISTER_RANGE 2048.0f
#define ARRIVE 16.0f            /* aiwander.cpp destinationTolerance 64 x 0.25 */
#define IDLE_CHECK 1.5f         /* idlePositionCheckInterval */
#define NEAR_ALLOWED 76.8f      /* iMaxActivateDist 192 x 1.6 x 0.25 */
#define STUCK_STEPS 10          /* countBeforeReset */
#define REACTION 0.25f          /* aitimer.hpp AI_REACTION_TIME */
#define NEAR_TRIES 10           /* aiwander.cpp wanderNearStart: ten spots at most a roll (OpenMW 0.53 388) */
/* S_MOVE (v0.0.76, AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75): a Wander with no allowed destination that drew no idle
 * (aiwander.cpp Wander_MoveNow, 587-590): nothing until its next roll (react) */
enum {S_CHOOSE,S_IDLE,S_WALK,S_OFF,S_MOVE};

typedef struct {
    edict_t *e;float ref;vec3_t home;
    aw_ambient_pkg_t pkg;unsigned char *mem;
    unsigned short cdf[8];
    unsigned char flags,state,goal,repeat,idle,manual_walk,stuck,fighting,greeting,mover,bad,can_walk;
    unsigned char note;         /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: its travel's note (notes, 1-based), 0 none */
    short at;                   /* the waypoint walked to (local point), -1 none */
    short num;                  /* the edict number (never computed from a stale pointer) */
    short fight;                /* the record's Fight (0 not read yet, -1 never hostile at any distance or no sheet) */
    float engage_at;            /* the next aggro check (OpenMW actor.hpp mEngageCombat: 1 s, deviating by 0.25 s) */
    float t,next_think,last_think,react_at,check_at,remain;int minutes;
    aw_anim_play_t play;
    int skel_first,skel_count;float skel_rate;
    unsigned char were_idle;    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: its idle plays on the werewolf's table (play_idle) */
    unsigned char paralysed;    /* ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76: a Paralyze holds it where it stands (paralysis_holds) */
    float idle_secs;            /* that idle's length (its end when no send drives it) */
    float manual_goal[2];
    unsigned char travel;       /* AITravel (v0.0.57): 1 walking to travel_to, 2 arrived (the package is done);
                                   AIFollow: 3 following follow_num, 4 following and active (seen once in range);
                                   AIEscort (v0.0.62): 5 leading follow_num to travel_to */
    unsigned char ended;        /* FOLLOW-DONE-READS-AS-TRAVEL-74: with travel 2, the package that ended in OpenMW's
                                   numbers (3 a follow, 2 an escort; 0 a travel), what GetCurrentAIPackage reads with
                                   its done; every new package clears it (AW_AmbientTravel, AW_AmbientFollow,
                                   AW_AmbientPackage, AW_AmbientWander) */
    vec3_t centre;              /* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: the wander's centre (map units), where the
                                   actor stood when its Wander started (OpenMW aiwander.cpp mInitialActorPosition);
                                   the record's own package: the spawn (home). Four places, kept apart: the spawn
                                   (home: the compiled routes' origin), where it stands (the edict), a travel's target
                                   (travel_to) and this */
    unsigned char scripted;     /* the Wander is a script's (AW_AmbientWander): saved with its centre (state 6) */
    unsigned char wander_idle[8];unsigned short wander_distance,wander_hours;   /* its arguments (the save, a repeat) */
    float travel_to[3];
    float travel_near;          /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the seconds a travel has stood near its target
                                   (AW_AmbientTravelNear; 0 at its start) */
    aw_ambient_obstacle_t obstacle;   /* v0.0.76: a travel's obstacle check and its side-steps (AW_AmbientObstacleUpdate;
                                   started with the travel) */
    unsigned char waited;       /* v0.0.76: a travel's last step waited for ground it could not hold (its give-up: GROUND) */
    short follow_num;           /* AIFollow: the followed edict's number; AIEscort: the escorted one's */
    float follow_hours,follow_check;int follow_minutes;unsigned char follow_moving;
    unsigned char follow_final; /* a follow's or an escort's final point: 0 none; 1 travel_to holds it in this map's
                                   units (the package ends near it); 2 (ESCORT-FOLLOW-QUESTS-IN-PLAY-74) an AIFollow
                                   without a cell in a map that is no exterior: travel_to holds it in the original's
                                   units, it ends nothing here (aifollow.cpp: only outdoors) and goes on through a door */
    long follow_place;          /* v0.0.62: the place an AIFollowCell / AIEscortCell names (AW_AmbientPackage) */
    float escort_max;           /* AIEscort: the keep-up distance (AW_AmbientEscortStep) */
    aw_dial_npc_cache_t disp;   /* an NPC's disposition facts for the aggro (DIALOGUE-FIGHT-DISPOSITION-57) */
    unsigned short unsticks;    /* AMBIENT-UNSTUCK-FLOOD-61: stuck searches its steps ran since the counters' reset */
    unsigned char standing;     /* ROOM-CREATURES-NO-AGGRO-62: no package, the slot runs the engage check alone */
    unsigned char follower;     /* ESCORT-FOLLOW-63: its follow state in follow_pool (index + 1), 0 none */
    unsigned char off_ground;   /* CHIM-COLLISION-WALKS-67: it walked its route where the collision did not hold the
                                   ground (its height from the route's points); set on the floor when it is held again */
    unsigned char seq_hold;     /* ACTOR-PACKAGES-NOT-HELD-66: its list's package waits to start (its kind + 1, tried again
                                   once a second at follow_check), SEQ_SKIP one that ended at once, 0 none */
    float route_dz;             /* the compiled points' heights are from the reference's authored height, which the
                                   build moved onto the ground (aw_authored_z - aw_ground_baked z; 0 when not told) */
    /* ACTOR-PACKAGES-NOT-HELD-66 (v0.0.76): its record's package list (id1/npc-packages.lut): SEQ_N packages from entry
     * SEQ_FIRST, SEQ_AT the one running, SEQ_GONE the non-repeating ones that ended (bit per package); SEQ_N 0 none (a
     * script's package cancels the list) */
    unsigned char seq_n,seq_at;unsigned short seq_first;unsigned long seq_gone;
} slot_t;
/* ESCORT-FOLLOW-63: the follow states of the following and escorting slots, the debug companion's follow think
 * (aw_follow.h, aw_companion.c) per follower; 8 at once (the game's scripts start at most 3 in one area). An entry
 * belongs to the slot whose `follower` names it; a released slot's entry is free again. NULL hooks (the host test
 * builds without aw_companion.c): the slot's own walk, as before. */
#define FOLLOWERS 8
static struct {aw_follow_t f;short owner;} follow_pool[FOLLOWERS];
void (*aw_ambient_follow_start)(aw_follow_t *f,edict_t *e);
int (*aw_ambient_follow_think)(aw_follow_t *f,edict_t *e,edict_t *target,const float goal[3],
                               const aw_follow_rules_t *r,float dt);
static int aggro_on;static void aggro_facts(slot_t *s);   /* below (aggro on sight) */
static void travel_end(slot_t *s,int cause);
static void package_end(slot_t *s,int reason,const char *how);   /* below the trace (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74) */
static void atrace_note(slot_t *s,const char *text);
/* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: the traced actor's spot near the start, WHAT it was (taken, hidden, ...),
 * GOAL in map units; nothing while no trace names the actor */
static void atrace_spot(slot_t *s,const char *what,const float goal[2]);
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the traced actor's wander idle as it starts (NAME idle2..idle9; WERE: a turned
 * NPC's, on the werewolf's table); nothing while no trace names the actor */
static void atrace_idle(slot_t *s,const char *name,int were);
static void atrace_greeting(slot_t *s,float left);
static void atrace_finish(void);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: OpenMW's AiTravel end rule on our walker's path (aw_ambient.h
 * AW_AmbientShadowTick), diagnostics only: a note per running script travel (16 at once; one more is counted, not
 * noted), its record at its end, its replacement or the trace's end; the last 8 records and the comparison's counters in
 * "chim actors ambient" */
#define TRAVEL_NOTES 16
#define TRAVEL_RECORDS 8
typedef struct {short slot;unsigned char used;int topic;float t0,from[2];aw_ambient_shadow_t w;aw_ambient_travel_record_t r;}
        travel_note_t;
static travel_note_t notes[TRAVEL_NOTES];
static aw_ambient_travel_record_t records[TRAVEL_RECORDS];
static unsigned long records_made,notes_full,shadow_cells[AW_SHADOW_CELLS],shadow_verdicts[AW_SHADOW_VERDICTS],
                     shadow_early;
int32_t AW_MwscriptQuestIndex(int i);   /* aw_mwhost.c: a journal topic's index */
static void follow_think(slot_t *s,float dt);
static void escort_think(slot_t *s,float dt);
static void commands_reset(void);   /* Command (SPELL-EFFECTS-57), below AIFollow */
static void commands_check(void);
/* Saved AI packages (v0.0.57, SAVEGAME-COMPLETE-57): a loaded game's travel and follow packages, waiting until their
 * actor is in the map (applied at the once-a-second scan). SAVE-PACKAGES-LOAD-READS-64-75 (v0.0.75): as many as the
 * saved block can hold (its one-byte count), so a load reads every package a save writes; before, a load read 64 while
 * a save wrote every travel, follow and escort package of the 128 slots and the waiting ones, and a block of more was
 * refused whole (none kept). The save writes the window's packages first (128 at most: they always fit), then the
 * waiting ones; a waiting one past the limit is left out, named on the console and counted (dbg save status, dbg
 * savecheck's packages part). */
#define SAVED_PACKAGES 255
/* COMMANDED (SPELL-EFFECTS-57): a follower that goes through a door with the player while a Command holds it: in the
 * next map it follows again as commanded (AW_AmbientCommandStart), never as a script's follow; never saved (a save keeps
 * the package under the command, package_at) */
typedef struct {float ref,follow_ref,hours,to[3];unsigned char travel,final,ended,idle[8],commanded;long place;} saved_pkg_t;
static saved_pkg_t pend[SAVED_PACKAGES];static int npend;
static void apply_saved_packages(edict_t *p);
static void wander_centre(slot_t *s,const float c[3]);

int (*aw_ambient_speed_attribute)(edict_t *e);
int (*aw_ambient_forced_run)(edict_t *e);
extern unsigned long aw_sv_move_calls;
int AW_CompanionEdict(edict_t *e);

/* "chim actors ambient on|off|think S|list|reset" (no command or cvar of its own: the resident registry budget).
 * Default ON since v0.0.57 (the compiled Wander packages run with the compiled scripts); "chim actors ambient off"
 * keeps every actor standing. Not saved. */
static int ambient_on=1;
static float think_interval=0.1f;
static aw_ambient_table_t table;
static unsigned char *resident,*profiles;
static FILE *file;long file_base;
static int loaded;              /* 0 not tried, 1 usable, -1 unavailable */
static long resident_size;      /* rows + idle profiles kept (the console answer) */
static slot_t slots[SLOTS];
/* the slot's follow state (ESCORT-FOLLOW-63): its own pool entry, else a free one, started at its place; NULL when the
 * pool is full or the hooks are not set (then the slot walks as before, counted) */
static unsigned long follow_pool_full;
static aw_follow_t *follower_of(slot_t *s) {
    int me=(int)(s-slots)+1,k;
    if(!aw_ambient_follow_think || !aw_ambient_follow_start)return NULL;
    if(s->follower>0 && s->follower<=FOLLOWERS && follow_pool[s->follower-1].owner==me)return &follow_pool[s->follower-1].f;
    for(k=0;k<FOLLOWERS;k++){
        int o=follow_pool[k].owner;
        if(o<=0 || o>SLOTS || slots[o-1].follower!=k+1){
            follow_pool[k].owner=(short)me;s->follower=(unsigned char)(k+1);
            aw_ambient_follow_start(&follow_pool[k].f,s->e);
            return &follow_pool[k].f;
        }
    }
    follow_pool_full++;return NULL;
}
static short slot_of[MAX_EDICTS];   /* slot + 1 per edict */
static float none_ref[MAX_EDICTS];
/* WEREWOLF-FORM-NO-REACTION-71: the reference an actor without a package had when its standing slot was tried with the
 * werewolf's Fight in force (scan below; 2,400 bytes), and the werewolf's Fight the scan saw last (a change tries them
 * all again) */
static float were_ref[MAX_EDICTS];static int were_seen;
/* WANDER-DOOR-AFTER-LOAD-67: where each actor's placement put it, per edict with its reference (aw_actors.c tells,
 * AW_AmbientPlacedAt; 16 bytes an edict, 9,600 in all), until the next server spawn; 0 reference: not told */
static float placed_at[MAX_EDICTS][3],placed_ref[MAX_EDICTS];
static int last_dry;               /* the contents at the last swim spot refused (status line) */  /* the reference an edict had when it was not found in the table */
static model_t *slots_world;
static unsigned long rng=1;
static float scan_at;
static struct {unsigned long thinks,steps,traces,walks,idles,bad_idles,registered,unknown,no_walk,blob_bytes,manual,stuck,
               levelled,aggro_checks,aggro_engaged,aggro_full,flights,dry,travels,travels_done,travels_near,follows,follows_done,
               follows_started,follow_unseen,
               unsticks,unstick_tests,settles,settled,escorts,crossed,standing,were_standing,were_tries,
               were_idles,were_idle_waits,       /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: turned NPCs' idles (play_idle) */
               door_checks,door_tests,door_found,door_idles,door_stuck,door_dropped,
               placed,away,current,disabled,made_in_play,
               route_steps,ground_waits,rejoined,rejoin_missed,
               route_starts,route_moved,route_skips,slides,slide_stops,
               seq_lists,seq_starts,seq_ends,seq_holds,seq_skips,seq_cancels,
               evasions,travel_giveups,                  /* v0.0.76: a travel's side-steps and its old-rule give-ups */
               /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75 (v0.0.76): the walks to a spot near the start (near_start) */
               near_tries,near_hidden,near_taken,near_none,near_ended,near_evaded,near_turns,near_traces,near_boxes;
               unsigned long ends[3][AW_AMBIENT_ENDS];   /* travel, follow, escort: how each ended (package_end) */
               double seconds,worst,elapsed;} st;
/* "chim actors ambient offground on|off" (CHIM-COLLISION-WALKS-67; default on, id1/default-game.cfg; no cvar of its own:
 * the resident registry budget; not saved): a walker where the collision does not hold the ground walks its route
 * without it (aw_ambient.h AW_AmbientGroundMove); off = every step against the collision, the method before (a resident
 * out there finds nothing under its step and stands). */
static int offground_on=1;
static unsigned long steep_base;   /* aw_walk.c's steep-contact steps at the counters' reset */
/* sv_phys.c SV_CheckStuck: every search for a clear spot (a box that starts in solid), its position tests, and the
 * searches that found none (AMBIENT-UNSTUCK-FLOOD-61) */
extern unsigned long aw_stuck_searches,aw_stuck_tests,aw_stuck_failed;
static unsigned long stuck_base,stuck_tests_base,stuck_failed_base;
/* "chim actors ambient settle on|off" (default on, id1/default-game.cfg; AMBIENT-UNSTUCK-FLOOD-61; no cvar of its own:
 * the resident registry budget): a walker whose step started in solid and failed is moved once onto the clear spot the
 * stuck search finds, so its next steps start clear; off = the old way (the failed step puts it back inside, and every
 * following step searches again: up to 10 searches a walk). Not saved. */
static int settle_on=1;
/* GUARD-STUCK-FACING-WALL-70 (aw_ambient.h AW_AmbientRouteStart, AW_AmbientSameSpot; no cvar of their own: the resident
 * registry budget; default on, id1/default-game.cfg; not saved): "chim actors ambient routestart on|off": a Wander walk
 * starts at the grid point nearest where the actor stands (off = the old way: at the next point after cur, the walk
 * before's destination, wherever the actor stands); "chim actors ambient progress on|off": a step that brings a Wander
 * walker closer to its waypoint by less than half the step counts toward the stuck steps (off = only a step that does
 * not move counts). */
static int routestart_on=1,progress_on=1;
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76; aw_ambient.h AW_AmbientObstacleUpdate; no cvar of its own: the
 * resident registry budget; not saved): "chim actors ambient travelend openmw|old" (dbg travelend): how a blocked travel
 * ends. Both side-step as OpenMW's obstacle check does; old (the default until the maintainer decides) gives the travel
 * up after the evasion's rounds, its script then sees GetAIPackageDone; openmw never gives it up, as OpenMW's AiTravel. */
static int travelend_openmw=0;
static const char path[]="npc-ambient.lut";
static aw_move_settings_t move_defaults;

static unsigned roll16(void) {rng=rng*1103515245ul+12345ul;return (unsigned)((rng>>8)&0xFFFFu);}
static float field(edict_t *e,char *name,float fallback) {eval_t *v=GetEdictFieldValue(e,name);return v?v->_float:fallback;}
static void set_field(edict_t *e,char *name,float value) {eval_t *v=GetEdictFieldValue(e,name);if(v)v->_float=value;}
static edict_t *player(void) {return sv.active && svs.clients && svs.clients[0].active?svs.clients[0].edict:NULL;}

static void unload(void) {
    if(file){fclose(file);file=NULL;}
    if(resident)free(resident);
    if(profiles)free(profiles);
    resident=profiles=NULL;memset(&table,0,sizeof(table));loaded=0;
}
/* Rows START.. (at most AW_AMBIENT_BLOCK) into BLOCK; the count read, 0 on a read error. */
static long read_block(long start,unsigned char *block) {
    long n=table.rows-start;
    if(n>AW_AMBIENT_BLOCK)n=AW_AMBIENT_BLOCK;
    if(n<=0 || fseek(file,file_base+AW_AMBIENT_HEADER+start*AW_AMBIENT_ROW,SEEK_SET) ||
       (long)fread(block,1,(size_t)(n*AW_AMBIENT_ROW),file)!=n*AW_AMBIENT_ROW)return 0;
    return n;
}
static int load(void) {
    long size,i,blocks;unsigned char head[AW_AMBIENT_HEADER],block[AW_AMBIENT_BLOCK*AW_AMBIENT_ROW];
    aw_ambient_row_t r,q;aw_ambient_table_t view;
    if(loaded)return loaded>0;
    loaded=-1;
    size=COM_FOpenFile((char *)path,&file);
    if(size<AW_AMBIENT_HEADER || !file){if(file)fclose(file);file=NULL;Con_DPrintf("Ambient table: %s not in this build\n",path);return 0;}
    file_base=ftell(file);
    if(fread(head,1,AW_AMBIENT_HEADER,file)!=AW_AMBIENT_HEADER || !AW_AmbientHeader(&table,head,size)){
        Con_Printf("Ambient table: %s is not AWAM1\n",path);fclose(file);file=NULL;memset(&table,0,sizeof(table));return 0;
    }
    /* outside the Quake heap, once per session: the first key of every block of rows (v0.0.57: the rows themselves
     * stay on disk, ACTORS-ALIVE-56) and the idle profiles; a lookup reads one block, the routes are read per actor */
    blocks=(table.rows+AW_AMBIENT_BLOCK-1)/AW_AMBIENT_BLOCK;
    resident=(unsigned char *)AW_TryMalloc((unsigned long)(blocks*8+1));
    profiles=(unsigned char *)AW_TryMalloc((unsigned long)(table.profiles*AW_AMBIENT_PROFILE+1));
    if(!resident || !profiles){Con_Printf("Ambient table: no memory for its index\n");unload();loaded=-1;return 0;}
    if(fseek(file,file_base+size-table.profiles*AW_AMBIENT_PROFILE,SEEK_SET) ||
       (long)fread(profiles,1,(size_t)(table.profiles*AW_AMBIENT_PROFILE),file)!=table.profiles*AW_AMBIENT_PROFILE){
        Con_Printf("Ambient table: %s is damaged\n",path);unload();loaded=-1;return 0;
    }
    table.profile_data=profiles;
    /* every row checked once (as AW_AmbientOpen does), block by block */
    memset(&view,0,sizeof(view));view.rows_data=block;
    for(i=0;i<blocks;i++){
        long n=read_block(i*AW_AMBIENT_BLOCK,block),k;
        if(!n){Con_Printf("Ambient table: %s is damaged\n",path);unload();loaded=-1;return 0;}
        for(k=0;k<n;k++){
            AW_AmbientRow(&view,k,&r);
            if(!AW_AmbientRowValid(&table,&r,i||k?&q:NULL)){Con_Printf("Ambient table: %s is damaged\n",path);unload();loaded=-1;return 0;}
            if(!k)memcpy(resident+8*i,block,8);
            q=r;
        }
    }
    resident_size=blocks*8+table.profiles*AW_AMBIENT_PROFILE;
    Con_DPrintf("Ambient table: %ld actors, %ld bytes resident\n",table.rows,resident_size);
    loaded=1;
    return 1;
}
/* The row of (REF, HASH) into *r: the block whose first key is the last at or before it, read and searched. */
static int find(unsigned long ref,unsigned long hash,aw_ambient_row_t *r) {
    long lo=0,hi=(table.rows+AW_AMBIENT_BLOCK-1)/AW_AMBIENT_BLOCK-1,b=-1,n,i;
    unsigned char block[AW_AMBIENT_BLOCK*AW_AMBIENT_ROW];aw_ambient_table_t view;
    while(lo<=hi){
        long mid=(lo+hi)/2;unsigned long kr=rd32(resident+8*mid),kh=rd32(resident+8*mid+4);
        if(kr<ref || (kr==ref && kh<=hash)){b=mid;lo=mid+1;}else hi=mid-1;
    }
    if(b<0 || !(n=read_block(b*AW_AMBIENT_BLOCK,block)))return 0;
    memset(&view,0,sizeof(view));view.rows_data=block;view.rows=n;
    if((i=AW_AmbientFind(&view,ref,hash))<0)return 0;
    AW_AmbientRow(&view,i,r);
    return 1;
}
/* ---- AMBIENT-WALK-PER-AREA-60: the packages per area (id1/npc-ambient.awa, tools/prepare_area_tables.py
 * build_ambient). Its index (12 bytes an area) and the levelled creatures' package rows (one small AWAM1 table) stay
 * in memory; an area's own AWAM1 table (its placed actors' rows, points, hops, idle profiles) is read with one seek and
 * one read when the place changes (the room, or the 3 x 3 exterior cells, as the container tables:
 * AW_AreaPlaceKeys) and searched in memory; a package's routes are copied from it, no file read in play.
 * aw_ambient_areas 1 (the default, id1/default-game.cfg); 0 = the island-wide npc-ambient.lut searched by seek and read
 * as before (the A/B). Without a place (a compiled room without a number) the island-wide file answers, counted. */
static cvar_t ambient_areas_cvar={"aw_ambient_areas","1"};
#define AMB_AREAS 9
typedef struct {unsigned long key;unsigned char *blob;long bytes;aw_ambient_table_t t;} amb_area_t;
static amb_area_t amb[AMB_AREAS];static int amb_count;
static FILE *amb_file;static long amb_base,amb_length;
static unsigned char *amb_index,*amb_shared;static unsigned long amb_keys;static aw_ambient_table_t amb_shared_t;
static int amb_tried;             /* 0 not tried, 1 ready, -1 no pack */
static unsigned long amb_gen;static int amb_synced;static int amb_mode;static float world_at;
static struct {unsigned long loads,bytes,hits,misses,fallbacks,deferred;double seconds,last;long last_bytes;int last_n;} ast;
static unsigned long le32(const unsigned char *p) {return (unsigned long)p[0]|(unsigned long)p[1]<<8|(unsigned long)p[2]<<16|(unsigned long)p[3]<<24;}
/* BLOB (BYTES, a whole AWAM1 table) opened into *t: every row checked, offsets relative to BLOB */
static int amb_open(aw_ambient_table_t *t,const unsigned char *blob,long bytes) {
    long rows_size,prof;aw_ambient_table_t h;
    if(bytes<AW_AMBIENT_HEADER || (rows_size=AW_AmbientRowsSize(blob,bytes))<0 || !AW_AmbientHeader(&h,blob,bytes))return 0;
    prof=h.profiles*AW_AMBIENT_PROFILE;
    return AW_AmbientOpen(t,blob,rows_size,blob+bytes-prof,bytes);
}
static int amb_ready(void) {
    unsigned char head[16];long length;unsigned long shared_at,shared_bytes;
    if(amb_tried)return amb_tried>0;
    amb_tried=-1;
    length=COM_FOpenFile("npc-ambient.awa",&amb_file);
    if(!amb_file)return 0;
    amb_base=ftell(amb_file);amb_length=length;
    if(length<16 || fread(head,1,16,amb_file)!=16 || memcmp(head,"AWM1",4) || (amb_keys=le32(head+4))>65535 ||
       16+amb_keys*12>(unsigned long)length)goto bad;
    shared_at=le32(head+8);shared_bytes=le32(head+12);
    if(shared_at+shared_bytes>(unsigned long)length || shared_bytes>256*1024ul)goto bad;
    if(!(amb_index=(unsigned char *)AW_TryMalloc((unsigned long)(amb_keys*12+1))) ||
       !(amb_shared=(unsigned char *)AW_TryMalloc(shared_bytes+1)) ||
       fread(amb_index,1,amb_keys*12,amb_file)!=amb_keys*12 ||
       fseek(amb_file,amb_base+(long)shared_at,SEEK_SET) || fread(amb_shared,1,shared_bytes,amb_file)!=shared_bytes ||
       !amb_open(&amb_shared_t,amb_shared,(long)shared_bytes))goto bad;
    Con_DPrintf("Ambient areas: %lu areas; in memory the index %lu bytes and %ld levelled packages (%lu bytes)\n",
                amb_keys,amb_keys*12,amb_shared_t.rows,shared_bytes);
    amb_tried=1;
    return 1;
 bad:
    if(amb_index)free(amb_index);
    if(amb_shared)free(amb_shared);
    amb_index=amb_shared=NULL;memset(&amb_shared_t,0,sizeof(amb_shared_t));
    fclose(amb_file);amb_file=NULL;
    Con_Printf("Ambient areas: npc-ambient.awa is not a pack this engine reads; the island-wide table answers.\n");
    return 0;
}
static void amb_free(amb_area_t *a) {if(a->blob)free(a->blob);memset(a,0,sizeof(*a));}
/* the area KEY's table read (0: the pack has none for it: no package placed there, or it does not read) */
static int amb_read(unsigned long key,amb_area_t *a) {
    long lo=0,hi=(long)amb_keys-1;
    memset(a,0,sizeof(*a));
    while(lo<=hi){
        long mid=(lo+hi)/2;const unsigned char *b=amb_index+mid*12;unsigned long k=le32(b);
        if(k==key){
            unsigned long offset=le32(b+4),bytes=le32(b+8);
            if(bytes<AW_AMBIENT_HEADER || offset+bytes>(unsigned long)amb_length || bytes>1024*1024ul)return 0;
            if(!(a->blob=(unsigned char *)AW_TryMalloc(bytes)))return 0;
            if(fseek(amb_file,amb_base+(long)offset,SEEK_SET) || fread(a->blob,1,bytes,amb_file)!=bytes ||
               !amb_open(&a->t,a->blob,(long)bytes)){amb_free(a);return 0;}
            a->key=key;a->bytes=(long)bytes;
            return 1;
        }
        if(k<key)lo=mid+1;else hi=mid-1;
    }
    return 0;
}
/* the place's tables loaded (those already in memory kept); 1 in step with the place, 0 the place is not known */
static int amb_sync(void) {
    unsigned long keys[AMB_AREAS],gen;int n,i,j,count=0;amb_area_t next[AMB_AREAS];double t0;long bytes=0;
    if((n=AW_AreaPlaceKeys(keys,AMB_AREAS,&gen))<0)return 0;
    if(amb_synced && gen==amb_gen)return 1;
    t0=Sys_FloatTime();
    for(i=0;i<n;i++){
        for(j=0;j<amb_count;j++)if(amb[j].blob && amb[j].key==keys[i])break;
        if(j<amb_count){next[count++]=amb[j];memset(&amb[j],0,sizeof(amb[j]));continue;}
        if(amb_read(keys[i],&next[count])){bytes+=next[count].bytes;count++;ast.loads++;}
    }
    for(j=0;j<amb_count;j++)amb_free(&amb[j]);
    memcpy(amb,next,(size_t)count*sizeof(amb_area_t));amb_count=count;
    amb_gen=gen;amb_synced=1;
    memset(none_ref,0,sizeof(none_ref));     /* "not in the tables" was said of the place before */
    ast.last=Sys_FloatTime()-t0;ast.seconds+=ast.last;ast.bytes+=(unsigned long)bytes;ast.last_bytes=bytes;ast.last_n=count;
    return 1;
}
/* the row of (REF, HASH) from the loaded areas (reference 0: the levelled packages); its table */
static int amb_find(unsigned long ref,unsigned long hash,aw_ambient_row_t *r,const aw_ambient_table_t **t) {
    int i;long k;
    if(ref==AW_AMBIENT_LEVELLED_REF){
        if((k=AW_AmbientFind(&amb_shared_t,ref,hash))<0)return 0;
        AW_AmbientRow(&amb_shared_t,k,r);*t=&amb_shared_t;return 1;
    }
    for(i=0;i<amb_count;i++)if((k=AW_AmbientFind(&amb[i].t,ref,hash))>=0){AW_AmbientRow(&amb[i].t,k,r);*t=&amb[i].t;return 1;}
    return 0;
}
/* which tables answer now: 1 the areas, 0 the island-wide file, -1 wait (the new map's place is read in a frame) */
static int mode_now(void) {
    if(!ambient_areas_cvar.value || !amb_ready())return 0;
    if(amb_sync())return 1;
    if(sv.time-world_at<3.0f){ast.deferred++;return -1;}
    return 0;
}
/* ready for a lookup (a script's package: never waits, the file answers then) */
static int ready_now(void) {
    int m=mode_now();
    amb_mode=m>0;
    if(!amb_mode && ambient_areas_cvar.value && amb_tried>0)ast.fallbacks++;
    return amb_mode || load();
}
/* the table a found row's points and hops are in (NULL: the island-wide file) and the one its idle profile is in */
static const aw_ambient_table_t *found_t,*found_prof;
static int find_in(unsigned long ref,unsigned long hash,aw_ambient_row_t *r,const aw_ambient_table_t **t) {
    if(amb_mode){int k=amb_find(ref,hash,r,t);if(k)ast.hits++;return k;}
    *t=NULL;return find(ref,hash,r);
}

/* The package of actor E: its placement's row, or for a levelled creature its reference's routes with the picked
 * creature's package (OpenMW 0.51: the picked creature runs its own record's packages, mwclass/creature.cpp). */
static int find_actor(edict_t *e,aw_ambient_row_t *r);

/* ---- slots ---- */
static void give_back_mover(slot_t *s);
static void release(slot_t *s,int give_back) {
    edict_t *e=s->e;
    if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"its slot let go");
    /* only an edict of the running world is touched: after a map change the old pointers are stale (the crash on a
     * teleport, NUM_FOR_EDICT: bad pointer, ACTOR-AMBIENT-STALE-EDICT-57); the slot keeps its edict number */
    if(give_back && e && slots_world==sv.worldmodel && !e->free){
        give_back_mover(s);
        set_field(e,"aw_moving",0);
    }
    if(s->mem)free(s->mem);
    if(e && s->num>0 && s->num<MAX_EDICTS && slot_of[s->num]==(short)(s-slots+1))slot_of[s->num]=0;
    memset(s,0,sizeof(*s));
}
static void reset_all(void) {
    int i;
    for(i=0;i<SLOTS;i++)if(slots[i].e)release(&slots[i],0);
    commands_reset();                                /* their slots went: the commands with them */
    memset(slot_of,0,sizeof(slot_of));memset(none_ref,0,sizeof(none_ref));memset(were_ref,0,sizeof(were_ref));
    slots_world=sv.worldmodel;rng=1;scan_at=0;
    world_at=(float)sv.time;amb_synced=0;
}
/* SV_SpawnServer: every slot's edict is stale, also on a reload of the same map, which the world check cannot see
 * (HORS-AFTER-HALLOWEEN-CRASH-58): the next tick resets every slot without touching its old edict. */
void AW_AmbientServerReset(void) {slots_world=NULL;memset(placed_ref,0,sizeof(placed_ref));}
int AW_AmbientEnabled(void) {return ambient_on;}
/* ResetActors (OpenMW 0.51 worldimp.cpp World::resetActors: every active actor but the player back at its placed
 * position, its walking packages started again): a walker of this map at its home (its placement since v0.0.67, else
 * where it was taken in), its slot released so it chooses its package again at the next think. Nothing resident. */
int AW_AmbientResetActors(void) {
    int i,n=0;vec3_t home;edict_t *e;
    if(slots_world!=sv.worldmodel)return 0;
    for(i=0;i<SLOTS;i++){
        /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the dead by the record and the body (a resident's edict has no health) */
        if(!(e=slots[i].e) || e->free || e==sv_player || AW_MwscriptEdictDead(e))continue;
        VectorCopy(slots[i].home,home);
        release(&slots[i],1);
        VectorCopy(home,e->v.origin);VectorCopy(vec3_origin,e->v.velocity);SV_LinkEdict(e,false);n++;
    }
    return n;
}
static slot_t *free_slot(void) {int i;for(i=0;i<SLOTS;i++)if(!slots[i].e)return &slots[i];return NULL;}
static int is_actor(edict_t *e) {
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
static const char *source_id(edict_t *e) {eval_t *v=GetEdictFieldValue(e,"aw_source_id");return v && v->string?pr_strings+v->string:"";}
static int can_walk(edict_t *e) {
    const aw_anim_t *a=AW_AnimOf(e);
    return a && ((a->from_layout && a->g[AW_ANIM_WALK].present) || a->mover[0]);
}
static void minutes_now(int *m) {int y,mo,d,h,mi;AW_ClockDate(&y,&mo,&d,&h,&mi);*m=d*1440+h*60+mi;}
/* A package for E from its row (or none: a script's package for an actor outside the table). */
static int find_actor(edict_t *e,aw_ambient_row_t *r) {
    unsigned long ref=(unsigned long)field(e,"aw_ref",0),hash=AW_AmbientHash(source_id(e));aw_ambient_row_t pkg;
    if(find_in(ref,hash,r,&found_t)){found_prof=found_t;return 1;}
    /* SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69: an actor a script made (PlaceAtPC and the like) or the debug spawn made
     * has a reference of its own, which no row of the build can name; its record's Wander package is the row
     * (AW_AMBIENT_LEVELLED_REF, its id hash), written for every record a script places (tools/ambient_lut.py) as for
     * the creatures a levelled list gives. That row has one point, the actor's own spot: it stands there with its
     * record's idles and the engage check (OpenMW gives a placed actor its record's packages, mwclass/npc.cpp and
     * creature.cpp: getAiSequence().fill(mBase->mAiPackage)). Walking to random points near the spot is
     * AIWANDER-NO-PATH-GRID-RANDOM-POINTS-69. A summoned creature never comes here: it has its follow slot. */
    if(AW_AmbientMadeInPlay(ref) && find_in(AW_AMBIENT_LEVELLED_REF,hash,r,&found_t)){
        found_prof=found_t;r->ref=ref;st.made_in_play++;return 1;}
    if(!find_in(ref,AW_AMBIENT_LEVELLED_HASH,r,&found_t) || !find_in(AW_AMBIENT_LEVELLED_REF,hash,&pkg,&found_prof)){
        if(amb_mode)ast.misses++;
        return 0;
    }
    AW_AmbientLevelled(r,&pkg);st.levelled++;
    return 1;
}
/* The row flags tools/ambient_lut.py row_flags gives a creature, from the actor record (mwscript.awm ACTB: kind and
 * flags); 0 for an NPC or an actor without a record. One read of the record when a slot without a row is made. */
static unsigned char record_flags(edict_t *e) {
    aw_actor_base_t b;int row;unsigned char f;
    if(!AW_ActorStateReady() || (row=AW_ActorFind(source_id(e)))==AW_ACTOR_NONE || row<0 || !AW_ActorBase(row,&b) || b.kind!=1)
        return 0;
    f=AW_AMBIENT_CREATURE;
    if(b.flags&AWR_FLIES)f|=AW_AMBIENT_FLYER;
    if((b.flags&AWR_SWIMS) && !(b.flags&AWR_WALKS))f|=AW_AMBIENT_SWIMMER;
    return f;
}
/* CREATURE-FLOATING-62 (aw_scene.c aw_actor_walks): a creature by its record that neither flies nor swims */
extern int (*aw_actor_walks)(edict_t *e);
static int drop_on=1;   /* "chim actors ambient drop on|off" (default on, id1/default-game.cfg; not saved) */
static int walks_on_ground(edict_t *e) {
    aw_actor_base_t b;int row;
    if(!drop_on || !e || !AW_ActorStateReady() || (row=AW_ActorFind(source_id(e)))==AW_ACTOR_NONE || row<0 || !AW_ActorBase(row,&b))
        return 0;
    return b.kind==1 && !(b.flags&(AWR_FLIES|AWR_SWIMS));
}
/* HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: a creature whose record neither walks, swims, flies nor is bipedal never moves
 * (OpenMW 0.51 mwclass/creature.cpp canWalk/canSwim/canFly, isBipedal; mwmechanics/aipackage.cpp: no movement when
 * the actor can move by none of them): the Heart of Lorkhan and the Kwama Queens of Morrowind.esm. It plays its loop
 * where it stands, and in a fight it only strikes what comes within its reach (aw_combat.c). One memoized lookup. */
int AW_ActorStationary(edict_t *e) {
    aw_actor_base_t b;int row;
    if(!e || !AW_ActorStateReady() || (row=AW_ActorFind(source_id(e)))==AW_ACTOR_NONE || row<0 || !AW_ActorBase(row,&b))
        return 0;
    return AW_ActorBaseStationary(b.kind,b.flags);
}
static slot_t *start(edict_t *e,const aw_ambient_row_t *row) {
    slot_t *s=free_slot();aw_ambient_row_t r;long pa,pb,ha,hb;int n=NUM_FOR_EDICT(e);
    if(!s || n<0 || n>=MAX_EDICTS)return NULL;
    memset(s,0,sizeof(*s));
    if(row){
        /* the row's table: a loaded area's (in memory) or the island-wide file's (found_t NULL) */
        const aw_ambient_table_t *pt=found_t?found_t:&table;
        r=*row;AW_AmbientBlobAt(pt,&r,&pa,&pb,&ha,&hb);
        if(!(s->mem=(unsigned char *)AW_TryMalloc((unsigned long)(pb+hb))))return NULL;
        if(found_t){memcpy(s->mem,found_t->rows_data-AW_AMBIENT_HEADER+pa,(size_t)pb);
                    memcpy(s->mem+pb,found_t->rows_data-AW_AMBIENT_HEADER+ha,(size_t)hb);}
        else if(fseek(file,file_base+pa,SEEK_SET) || (long)fread(s->mem,1,(size_t)pb,file)!=pb ||
           fseek(file,file_base+ha,SEEK_SET) || (long)fread(s->mem+pb,1,(size_t)hb,file)!=hb){free(s->mem);s->mem=NULL;return NULL;}
        st.blob_bytes+=(unsigned long)(pb+hb);
        s->pkg.blob=s->mem;s->pkg.points=r.points;s->pkg.destinations=r.destinations;s->pkg.record_distance=r.distance;
        AW_AmbientProfile(found_prof?found_prof:&table,r.profile,s->cdf);
        s->flags=r.flags;s->repeat=(unsigned char)((r.flags&AW_AMBIENT_REPEAT)!=0);s->remain=r.duration;
        /* flyers wander on the routes or near the start (v0.0.57, fly() below); swimmers ignore the path grid
         * (OpenMW aiwander.cpp: "pathgrids don't usually include water, so swimmers ignore them") and swim to random
         * spots near the start that are in water */
        AW_AmbientAllow(&s->pkg,r.distance);
        if(r.flags&AW_AMBIENT_SWIMMER){memset(s->pkg.allowed,0,sizeof(s->pkg.allowed));s->pkg.count=0;s->pkg.manual=(unsigned char)(r.distance>0);}
    }
    else s->flags=record_flags(e);   /* no row: creature, flyer and swimmer from the actor record (as the builder's row) */
    s->e=e;s->ref=field(e,"aw_ref",0);
    /* WANDER-DOOR-AFTER-LOAD-67: the routes where the placement put the actor (told by aw_actors.c), wherever a saved
     * row has moved it since; the current destination the one nearest where it stands (OpenMW: the package's start is
     * kept in the save, the current position the allowed one closest to the actor) */
    AW_AmbientHomeOf(e->v.origin,s->ref>0 && placed_ref[n]==s->ref?placed_at[n]:NULL,row!=NULL,s->home);
    VectorCopy(s->home,s->centre);              /* the record's own Wander: around the spawn */
    if(row){
        AW_AmbientCurrent(&s->pkg,(int)(e->v.origin[0]-s->home[0]),(int)(e->v.origin[1]-s->home[1]),
                          (int)(e->v.origin[2]-s->home[2]));
        if(s->home[0]!=e->v.origin[0] || s->home[1]!=e->v.origin[1])st.away++;
        /* CHIM-COLLISION-WALKS-67: the routes' heights are offsets from the reference's authored height; the build put
         * the actor on the ground under it (tools/chim/frame_map.py: aw_authored_z kept, aw_ground_baked the fit) */
        {
            eval_t *a=GetEdictFieldValue(e,"aw_authored_z"),*v=GetEdictFieldValue(e,"aw_ground_valid"),
                   *b=GetEdictFieldValue(e,"aw_ground_baked");
            s->route_dz=a && v && b && v->_float==1 && a->_float!=0?a->_float-b->vector[2]:0;
        }
    }
    if(aggro_on)aggro_facts(s);
    s->state=S_CHOOSE;s->at=-1;s->can_walk=(unsigned char)can_walk(e);
    if(!s->can_walk && s->pkg.distance){st.no_walk++;}
    s->next_think=s->last_think=s->react_at=(float)sv.time;s->check_at=(float)sv.time+IDLE_CHECK;
    minutes_now(&s->minutes);
    s->num=(short)n;slot_of[n]=(short)(s-slots+1);st.registered++;
    return s;
}
/* FOCUS-NPC-OVERRIDES-ITEM-62 (aw_scene.c aw_actor_creature, the use key's actor box): 1 when E's slot is a creature's
 * (its row's flag, tools/ambient_lut.py row_flags, or its record's, record_flags), 0 an NPC's, -1 when E has no slot.
 * It only looks: no slot is made, released or reset, no file is read. */
extern int (*aw_actor_creature)(edict_t *e);
static int slot_creature(edict_t *e) {
    int n;const slot_t *s;
    if(!e || e->free || slots_world!=sv.worldmodel)return -1;
    n=NUM_FOR_EDICT(e);
    if(n<0 || n>=MAX_EDICTS || !slot_of[n])return -1;
    s=&slots[slot_of[n]-1];
    if(s->e!=e || s->ref!=field(e,"aw_ref",0))return -1;
    return (s->flags&AW_AMBIENT_CREATURE)!=0;
}
static slot_t *slot_for(edict_t *e) {
    int n;slot_t *s;
    if(slots_world!=sv.worldmodel)reset_all();          /* a new map: every slot is stale */
    n=NUM_FOR_EDICT(e);
    if(n<0 || n>=MAX_EDICTS || !slot_of[n])return NULL;
    s=&slots[slot_of[n]-1];
    if(s->e!=e || s->ref!=field(e,"aw_ref",0)){release(s,0);slot_of[n]=0;return NULL;}
    return s;
}
/* ---- ACTOR-PACKAGES-NOT-HELD-66 (v0.0.76; rules from OpenMW 0.51 apps/openmw/mwmechanics/aisequence.cpp fill and
 * execute, written independently): an actor runs its record's packages in the record's order, one at a time; when the
 * running one ends (a travel arrives, a follow's or an escort's hours run out or its final point is reached, a Wander's
 * duration runs out) the next one starts, a repeating one goes again after the others and a non-repeating one is gone
 * (execute: the ended package leaves the front of the list, a repeating one is put at its back; aw_ambient.h
 * AW_AmbientSequenceNext). The lists come from id1/npc-packages.lut (AW_AmbientSequences; read whole once, outside the
 * Quake heap: 8,216 bytes for the base game), and each package runs on this module's code for the scripts' packages
 * (AW_AmbientWander, AW_AmbientTravel, AW_AmbientFollow, AW_AmbientPackage), the points converted as the scripts'
 * AITravel converts them (AW_MwscriptLocalUnits). A script's package cancels the list (aisequence.cpp stack: a
 * script's package cancels every package that can be cancelled, the record's among them; seq_cancel). A package that
 * cannot start yet waits where the actor stands and is tried again once a second: a Follow or an Escort whose target is
 * not here (aifollow.cpp, aiescort.cpp wait for it), a Travel beyond its maximum range from where the actor stands
 * (aitravel.cpp: it does not run, and never ends). Not run, ended at once: an Activate (aiactivate.cpp walks to its
 * target and uses it; it ends at once when the target is not here), an Escort without a destination and a Travel
 * without a point. A Wander first in the list with its placement's row runs that row (its compiled routes, around the
 * spawn); a later Wander is centred where the actor stands when it starts (OpenMW: where it stood when that package
 * first ran). Not saved: after a load or on a new map the actor starts its list again from the first package (OpenMW
 * keeps the list's place in the save). An actor whose list is a single Wander has no list here: its row runs as before. */
#define SEQ_SKIP 255
/* aw_mwhost.c: a point of the original's in this map's units (the scripts' AITravel rule); declared here, not in
 * quakedef.h (keyed by the CHIM world stages) */
void AW_MwscriptLocalUnits(const float game[3],float out[3]);
/* aw_scene.c: how the last load started ("door 182002", "region crossing", ...), as aw_interact.c reads it */
const char *AW_SceneLoadVia(void);
static unsigned char *seq_data;static long seq_records,seq_bytes;static int seq_tried;
static int seq_running;          /* 1 while a list starts one of its packages: the public entries then keep the list */
static void stop_walk(slot_t *s);
static int seq_ready(void) {
    FILE *f=NULL;long size;
    if(seq_tried)return seq_tried>0;
    seq_tried=-1;
    size=COM_FOpenFile("npc-packages.lut",&f);
    if(!f){Con_DPrintf("Packages: npc-packages.lut not in this build: the record package lists do not run\n");return 0;}
    if(size<AW_PK_HEADER || size>256*1024L || !(seq_data=(unsigned char *)AW_TryMalloc((unsigned long)size)) ||
       (long)fread(seq_data,1,(size_t)size,f)!=size || (seq_records=AW_AmbientSequences(seq_data,size))<0){
        fclose(f);if(seq_data)free(seq_data);seq_data=NULL;seq_records=0;
        Con_Printf("Packages: npc-packages.lut is not a table this engine reads: the record package lists do not run\n");
        return 0;
    }
    fclose(f);seq_bytes=size;seq_tried=1;
    Con_DPrintf("Packages: %ld record package lists, %ld bytes\n",seq_records,size);
    return 1;
}
/* E's record's list: its package count (0 none), *FIRST its first entry; a lookup in memory */
static int seq_find(edict_t *e,unsigned *first) {
    if(!seq_ready() || !seq_records)return 0;
    return AW_AmbientSequenceFind(seq_data,seq_records,AW_AmbientHash(source_id(e)),first);
}
/* a Follow's or an Escort's target: the player, or the first actor here of the record id (OpenMW searchPtr: the first
 * reference of that id in the active cells); NULL when it is not here */
static edict_t *seq_target(const aw_ambient_seq_entry_t *q) {
    int i;
    if(q->flags&AW_PK_PLAYER)return player();
    for(i=1;i<sv.num_edicts;i++){edict_t *t=EDICT_NUM(i);if(is_actor(t) && AW_AmbientHash(source_id(t))==q->target)return t;}
    return NULL;
}
/* the list's first Wander again on its placement's row (start() set it at first; another package may have changed it) */
static void seq_wander_row(slot_t *s,const aw_ambient_seq_entry_t *q) {
    edict_t *e=s->e;
    if(s->state==S_WALK)stop_walk(s);
    AW_AmbientIdleProfile(q->idle,amb_tried>0?amb_shared_t.multiplier:loaded>0?table.multiplier:49151u,s->cdf);
    s->repeat=(unsigned char)((q->flags&AW_PK_REPEAT)!=0);s->remain=(float)q->duration;minutes_now(&s->minutes);
    s->scripted=0;s->wander_distance=(unsigned short)q->distance;s->wander_hours=(unsigned short)q->duration;
    memcpy(s->wander_idle,q->idle,8);
    AW_AmbientAllow(&s->pkg,q->distance);
    if(s->flags&AW_AMBIENT_SWIMMER){memset(s->pkg.allowed,0,sizeof(s->pkg.allowed));s->pkg.count=0;s->pkg.manual=(unsigned char)(q->distance>0);}
    VectorCopy(s->home,s->centre);
    AW_AmbientCurrent(&s->pkg,(int)(e->v.origin[0]-s->home[0]),(int)(e->v.origin[1]-s->home[1]),(int)(e->v.origin[2]-s->home[2]));
    s->state=S_CHOOSE;s->at=-1;s->travel=0;s->ended=0;s->standing=0;
    AW_MwvmStateChanged();
}
/* the list's package SEQ_AT starts (or waits, or ends at once) */
static void seq_run(slot_t *s) {
    aw_ambient_seq_entry_t q;edict_t *e=s->e,*t;float to[3],*point=NULL;int ok=-1;
    AW_AmbientSequenceEntry(seq_data,seq_records,(unsigned)s->seq_first+s->seq_at,&q);
    seq_running=1;
    switch(q.kind){
    case AW_PK_WANDER:
        if(!s->seq_at && s->pkg.blob && !(s->flags&AW_AMBIENT_ROUTES)){seq_wander_row(s,&q);ok=1;}
        else ok=AW_AmbientWander(e,q.distance,q.duration,q.hour,q.idle,(q.flags&AW_PK_REPEAT)!=0);
        break;
    case AW_PK_TRAVEL:
        if(q.flags&AW_PK_POINT){AW_MwscriptLocalUnits(q.xyz,to);ok=AW_AmbientTravel(e,to);}
        break;
    case AW_PK_FOLLOW:case AW_PK_ESCORT:
        if(!(t=seq_target(&q)) || t==e){ok=0;break;}
        if((q.flags&AW_PK_POINT) && (q.xyz[0]!=0 || q.xyz[1]!=0 || q.xyz[2]!=0)){AW_MwscriptLocalUnits(q.xyz,to);point=to;}
        if(q.kind==AW_PK_ESCORT){if(point)ok=AW_AmbientPackage(e,t,2,(float)q.duration,point,q.place);}
        else if(q.place)ok=AW_AmbientPackage(e,t,3,(float)q.duration,point,q.place);
        /* aifollow.cpp: without a cell its final point counts only outdoors */
        else ok=AW_AmbientFollow(e,t,(float)q.duration,point && AW_AmbientMapExterior(sv.name)?point:NULL);
        break;
    }
    seq_running=0;
    if(ok>0){s->seq_hold=0;st.seq_starts++;return;}
    if(ok<0){s->seq_hold=SEQ_SKIP;st.seq_skips++;return;}           /* ends at once: the next one at the next think */
    if(!s->seq_hold)st.seq_holds++;
    s->seq_hold=(unsigned char)(q.kind+1);s->follow_check=(float)sv.time+1.0f;
    if(s->state==S_WALK)stop_walk(s);
    s->state=S_OFF;
}
/* the list's running package ended: the next one */
static void seq_next(slot_t *s) {
    aw_ambient_seq_entry_t q;int next;
    AW_AmbientSequenceEntry(seq_data,seq_records,(unsigned)s->seq_first+s->seq_at,&q);
    next=AW_AmbientSequenceNext(s->seq_n,s->seq_at,(q.flags&AW_PK_REPEAT)!=0,&s->seq_gone);
    st.seq_ends++;s->seq_hold=0;
    if(next<0){s->seq_n=0;if(s->state==S_WALK)stop_walk(s);s->state=S_OFF;AW_MwvmStateChanged();return;}   /* none left */
    s->seq_at=(unsigned char)next;
    seq_run(s);
}
/* a new slot runs its record's list of COUNT packages from entry FIRST; its first Wander with a row runs as start() set it */
static void seq_begin(slot_t *s,unsigned first,int count) {
    aw_ambient_seq_entry_t q;
    s->seq_first=(unsigned short)first;s->seq_n=(unsigned char)count;s->seq_at=0;s->seq_gone=0;s->seq_hold=0;st.seq_lists++;
    AW_AmbientSequenceEntry(seq_data,seq_records,first,&q);
    if(q.kind==AW_PK_WANDER && s->pkg.blob && !(s->flags&AW_AMBIENT_ROUTES)){st.seq_starts++;return;}
    seq_run(s);
}
/* a think of a slot with a list: 1 when the think ends here (a package waits, or the next one just started) */
static int seq_step(slot_t *s) {
    if(s->seq_hold==SEQ_SKIP){seq_next(s);return 1;}
    if(s->seq_hold){
        if(sv.time<s->follow_check)return 1;
        s->follow_check=(float)sv.time+1.0f;
        seq_run(s);
        return s->seq_hold!=0;
    }
    if(s->travel==2){seq_next(s);return 1;}      /* a travel, a follow or an escort ended */
    return 0;
}
/* a script's package: the record's list is cancelled (not while the list itself starts one) */
static void seq_cancel(slot_t *s) {
    if(seq_running || !s->seq_n)return;
    s->seq_n=0;s->seq_hold=0;st.seq_cancels++;
}
/* WEREWOLF-FORM-NO-REACTION-71: standing slots tried for the werewolf per scan (each reads the actor's sheet and its
 * disposition facts from disk: a few a second after a change of form, never a town's worth in one frame) */
#define WERE_STANDING_PER_SCAN 3
static int can_reach(const slot_t *s);   /* aggro on sight, below */
/* Once a second: actors near the player that have a row get a package (lazy: an actor never near never costs). */
static void scan(edict_t *p) {
    int i,were=AW_CombatWerewolfFightAdd(1),budget=WERE_STANDING_PER_SCAN;edict_t *e;vec3_t d;
    /* the werewolf's Fight changed (the player changed form, or is now known as a werewolf): an actor without a package
     * whose Fight could not reach 100 before is tried again (OpenMW runs the engage check for every actor in range) */
    if(were!=were_seen){were_seen=were;memset(were_ref,0,sizeof(were_ref));}
    commands_check();                                /* SPELL-EFFECTS-57: a command that no longer holds ends */
    for(i=1;i<sv.num_edicts;i++){
        aw_ambient_row_t r;float ref;
        e=EDICT_NUM(i);
        if(!is_actor(e) || slot_for(e))continue;
        VectorSubtract(e->v.origin,p->v.origin,d);
        if(fabs(d[0])>REGISTER_RANGE || fabs(d[1])>REGISTER_RANGE || fabs(d[2])>REGISTER_RANGE)continue;
        ref=field(e,"aw_ref",0);
        if(ref<=0){slot_of[i]=0;continue;}
        if(none_ref[i]==ref){                      /* looked up before: not in the table (no disk read again) */
            /* WEREWOLF-FORM-NO-REACTION-71: with the werewolf's Fight in force, its standing slot is tried once more (a
             * person of Fight 0 can reach 100 now); a few a scan */
            if(were>0 && aggro_on && were_ref[i]!=ref && budget>0){
                slot_t *s;
                were_ref[i]=ref;budget--;st.were_tries++;
                if((s=start(e,NULL))!=NULL){
                    if(can_reach(s)){s->state=S_OFF;s->standing=1;st.standing++;st.were_standing++;}
                    else{release(s,0);st.registered--;}
                }
            }
            continue;
        }
        /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening (aw_intro_role) gets the
         * engage check like anyone (the standing slot below), never a walking package or its record's package list:
         * the opening moves it, and the records of the five have no Wander package or one of distance 0 (the build's
         * rows). Before, the role gave it no slot at all. */
        if(!field(e,"aw_intro_role",0)){   /* ACTOR-PACKAGES-NOT-HELD-66: its record's package list (its row, when it has one, holds its routes) */
            unsigned first;int count=seq_find(e,&first);
            if(count>0){
                slot_t *s=start(e,find_actor(e,&r)?&r:NULL);
                if(!s)break;
                seq_begin(s,first,count);continue;
            }
        }
        if(field(e,"aw_intro_role",0) || !find_actor(e,&r)){
            /* ROOM-CREATURES-NO-AGGRO-62: OpenMW 0.51 runs the engage check (Actors::engageCombat) for every actor in
             * its processing range, whatever its packages; an actor without a Wander row (a room's placed or levelled
             * creature the place's table does not answer, an actor whose first package is not Wander or who has none)
             * gets a standing slot for that check alone, kept only when its Fight can reach 100 (with the werewolf's
             * Fight when it is in force, WEREWOLF-FORM-NO-REACTION-71) */
            slot_t *s=aggro_on?start(e,NULL):NULL;
            if(s && can_reach(s)){s->state=S_OFF;s->standing=1;st.standing++;if(were>0)st.were_standing++;continue;}
            if(s){release(s,0);st.registered--;}
            none_ref[i]=ref;if(were>0)were_ref[i]=ref;st.unknown++;continue;
        }
        if(!start(e,&r))break;
    }
}

/* ---- animation ---- */
static const aw_skel_table_t *table_of(edict_t *e) {
    int i=(int)e->v.modelindex;model_t *m;const aliashdr_t *h;
    if(i<=0 || i>=MAX_MODELS || !(m=sv.models[i]) || m->type!=mod_alias)return NULL;
    h=(const aliashdr_t *)Mod_Extradata(m);
    return h && h->aw_skel?(const aw_skel_table_t *)h->aw_skel_table:NULL;
}
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (aw_mwhost.c and aw_animkit.c; declared here, not in a header a build stage keys):
 * whether E is an NPC in werewolf form, its idle on the werewolf's table, and whether that idle still plays */
int AW_MwscriptWerewolfNpc(struct edict_s *e);
int AW_MwscriptForcedSneak(struct edict_s *e);
float AW_AnimPickWereIdle(edict_t *e,const char *group);
int AW_AnimPickWereIdlePlaying(edict_t *e);
/* Plays IdleN once (playAnimationGroup "idleN", loop count 1); 0 when the actor has no such group (a bad idle), -1
 * when a turned NPC is not on the werewolf's table yet (chosen again at the next think). A person steps the idle's
 * frames of its own table here (its view's own groups first: a woman's idle4 and idle5, a dancer's idle9); a turned
 * NPC plays the werewolf's own idleN, on the table its body is drawn with (ACTOR-ANIM-GROUPS-NEVER-PLAYED-76). */
static int play_idle(slot_t *s,int idle) {
    const aw_skel_table_t *t=table_of(s->e);char name[8];int g;aw_skel_group_t grp;
    name[0]='i';name[1]='d';name[2]='l';name[3]='e';name[4]=(char)('0'+idle);name[5]=0;
    s->were_idle=0;
    if(AW_MwscriptWerewolfNpc(s->e)){
        float secs=AW_AnimPickWereIdle(s->e,name);
        if(secs<0){st.were_idle_waits++;return -1;}
        if(!(secs>0))return 0;
        s->were_idle=1;s->idle_secs=secs;s->idle=(unsigned char)idle;s->t=0;st.were_idles++;
        set_field(s->e,"aw_moving",1);   /* its idle think holds the frame; the send shows the werewolf's idle */
        atrace_idle(s,name,1);
        return 1;
    }
    if(!t)return 0;
    if((g=AW_SkelGroup(t,name))<0)return 0;
    AW_SkelGroupAt(t,g,&grp);
    s->skel_first=(int)grp.first;s->skel_count=(int)(grp.last-grp.first+1);s->skel_rate=t->rate>0?t->rate:10;
    s->idle=(unsigned char)idle;s->t=0;
    set_field(s->e,"aw_moving",1);s->e->v.frame=(float)s->skel_first;
    atrace_idle(s,name,0);
    return 1;
}
/* CREATURE-COMBAT-FRAMES-MISSING-61: the walker's mover is taken off only while no fight holds the actor. An actor
 * that starts a fight on sight while it walks keeps the mover it wears: combat laid its groups out on the mover's
 * frames (aw_combat.c AW_CombatEngage) and takes it off itself when the fight ends. Taking it off here left the
 * ancestor ghost fighting with the mover's run and attack frames (16-29) on its 16-frame standing model. */
static void give_back_mover(slot_t *s) {
    if(!s->mover)return;
    if(!AW_CombatFighter(s->e))AW_AnimMover(s->e,0);
    s->mover=0;
}
static void stop_walk(slot_t *s) {
    give_back_mover(s);
    set_field(s->e,"aw_moving",0);s->at=-1;s->manual_walk=0;s->stuck=0;
}
static float walk_speed(slot_t *s) {
    aw_move_inputs_t in;int attr=aw_ambient_speed_attribute?aw_ambient_speed_attribute(s->e):-1;
    memset(&in,0,sizeof(in));in.speed=(float)(attr>=0?attr:50);in.scale=1;
    /* ForceRun (OpenMW controlextensions.cpp OpSetMovementFlag; character.cpp: the forced flag makes the actor run) */
    in.running=aw_ambient_forced_run && aw_ambient_forced_run(s->e);
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: ForceSneak (OpenMW 0.53 npc.cpp getWalkSpeed 1370-1386: the walk times
     * fSneakSpeedMultiplier; read, not copied); the send plays the sneak gaits (aw_animkit.c drive) */
    in.sneaking=!(s->flags&AW_AMBIENT_CREATURE) && AW_MwscriptForcedSneak(s->e);
    /* ACTOR-MECHANICS-USE-STATS-66: a creature walks by the creature speeds (OpenMW 0.51 creature.cpp getWalkSpeed; a
     * flyer by the fly speeds), an NPC by the NPC walk as before */
    if(s->flags&AW_AMBIENT_CREATURE)
        return AW_MoveActorSpeed(&move_defaults,1,(s->flags&AW_AMBIENT_FLYER)?AW_MEDIUM_AIR:AW_MEDIUM_GROUND,in.speed,0,0)*
               AW_MOVE_UNIT_SCALE;
    return AW_MoveWalkSpeed(&move_defaults,&in)*AW_MOVE_UNIT_SCALE;
}
static void walk_frames(slot_t *s,float speed,float dt) {
    const aw_anim_t *a=AW_AnimOf(s->e);float rate;int group,medium;unsigned long crossed=0;
    if(!a || !a->from_layout)return;
    medium=AW_AnimMedium(s->e);
    group=AW_AnimMoveGroup(a,speed,medium==AW_ANIM_SWIMMING,&rate);
    s->e->v.frame=(float)AW_AnimAdvance(a,&s->play,group,dt,rate,&crossed);
    AW_AnimSounds(s->e,a,group,crossed,medium);
}
static void begin_walk(slot_t *s) {
    const aw_anim_t *a=AW_AnimOf(s->e);
    /* by what is worn, not the slot's own mark: a fight that ended took the mover off (aw_combat.c release) */
    /* an opening actor walked by its script (aw_intro_role set: the ship and the dock) keeps its own walk frames; its
     * full kit is for a fight only (CENSUS-NPC-NO-ATTACK-ANIM-65) */
    if(a && a->mover[0] && field(s->e,"aw_intro_role",0)<=0 && !AW_AnimMoving(s->e) && AW_AnimMover(s->e,1))s->mover=1;
    else if(!AW_AnimMoving(s->e))s->mover=0;
    set_field(s->e,"aw_moving",1);memset(&s->play,0,sizeof(s->play));s->stuck=0;s->state=S_WALK;st.walks++;
}

/* ---- aggro on sight in the world (ACTORS-ALIVE-56, ACTOR-WANDER-AGGRO-52) ----
 * OpenMW 0.51 Actors::engageCombat (apps/openmw/mwmechanics/actors.cpp), every actor on its engage timer (actor.hpp
 * mEngageCombat, 1 s deviating by 0.25 s): an actor that is not fighting starts a fight with the player when
 * MechanicsManager::isAggressive holds (mechanicsmanagerimp.cpp: Fight + combat.cpp getFightDistanceBias
 * (iFightDistanceBase - fFightDistanceMultiplier x distance) + getFightDispositionBias >= 100) and it sees the player
 * (World::getLOS). The rule and the start of the fight are aw_combat.c's (AW_CombatAggro, the combat playground's
 * aggro mode); this module runs it for the actors it moves. Our own code. A creature's disposition bias takes 50; an
 * NPC's is its derived disposition toward the player (DIALOGUE-FIGHT-DISPOSITION-57; aw_dialwin.c AW_DialNpcDisposition:
 * the NPC's own facts looked up once into the slot, then only its current disposition and the player's side). */
/* a check with no fight slot free waits (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the slots themselves are asked, which
 * also counts fights between two actors and fallen fighters; a literal 4 against the player's hostiles before) */
int AW_CombatSlotsFree(void);   /* aw_combat.c; declared here: aw_combat.h is keyed by the CHIM world stage */
static int aggro_on=1;          /* "chim actors ambient aggro on|off" (default on, not saved) */
/* The aggro's facts, read once when the slot is made (the cell's load, with the actor's other data) and never on an
 * engage tick (a disk read in a fight stutters): the record's Fight, and an NPC's own disposition facts. A Fight that
 * cannot reach 100 even at distance 0 and disposition 0 never checks. */
int (*aw_ambient_fight_now)(edict_t *e);
/* the Fight kept for the aggro: the record's (or the live record's), at least 1 (0 means not read yet); -1 no sheet.
 * WEREWOLF-FORM-NO-REACTION-71: whether it can reach 100 is asked at each check (can_reach), with the werewolf's Fight
 * when it is in force; before, an actor that could not reach 100 without it was cut here for good (-1). */
static short fight_kept(int fight) {
    return (short)(fight>0?fight:1);
}
/* even at distance 0 and disposition 0 its rating can reach 100: its kept Fight, the distance base, a person's whole
 * disposition bias and the werewolf's Fight a person adds now (AW_CombatWerewolfFightAdd, isAggressive 632-646) */
static int can_reach(const slot_t *s) {
    int npc=!(s->flags&AW_AMBIENT_CREATURE);
    return s->fight>0 && s->fight+aw_combat_ai.iFightDistanceBase+(npc?50.0f*aw_combat_ai.fFightDispMult:0)+
           (npc?AW_CombatWerewolfFightAdd(1):0)>=100;
}
static void aggro_facts(slot_t *s) {
    aw_fighter_t sheet;int npc=!(s->flags&AW_AMBIENT_CREATURE),now;
    if(!AW_CombatAiLoaded() || !AW_CombatActorLoad(source_id(s->e),&sheet)){s->fight=-1;return;}
    now=aw_ambient_fight_now?aw_ambient_fight_now(s->e):-1;
    s->fight=fight_kept(now>=0?now:sheet.fight);
    if(npc && can_reach(s))AW_DialNpcPrepare(s->e,&s->disp);
}
static void aggro(slot_t *s) {
    aw_fighter_t sheet;int got,disposition=50,npc=!(s->flags&AW_AMBIENT_CREATURE),now=-1,were;
    if(!aggro_on || sv.time<s->engage_at || !s->fight)return;   /* 0: not read yet (aggro_facts) */
    /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening starts no fight by this check
     * while character creation runs (AW_StoryRestricted: CharGenState 0 or over). By the rule's own numbers none of
     * the five can: rating = Fight + int(iFightDistanceBase 20 - fFightDistanceMultiplier 0.005 x distance + (50 -
     * disposition) x fFightDispMult 0.2); the highest Fight among them is the deck guard's 70 (chargen boat guard 1;
     * the others 30 and 40), so at any distance over 0 and any disposition from 0 to 100 the rating is at most
     * 70 + int(19.995 + 10) = 99, under the 100 that starts a fight (tests/test_opening_role_lifted.py keeps the
     * numbers). The hold makes it certain whatever a later change gives them; after character creation they are
     * checked like anyone. */
    if(AW_StoryRestricted() && field(s->e,"aw_intro_role",0))return;
    s->engage_at=(float)sv.time+0.75f+0.5f*(float)(roll16()&1023)/1023.0f;
    /* v0.0.63 (COMBAT-ACTOR-VS-ACTOR-62; OpenMW actors.cpp engageCombat): the player's own followers and escorts
     * never start a fight with the player by their Fight value */
    if((s->travel==3 || s->travel==4 || s->travel==5) && sv_player && s->follow_num==NUM_FOR_EDICT(sv_player))return;
    if(!AW_CombatAiLoaded())return;
    /* DIALOGUE-AGGRO-62: a script's or an answer's SetFight / ModFight on this actor (not only the speaker's: a
     * dialogue result may raise a bystander's Fight, "sosia caristiana"->SetFight 100) counts from the next check, as
     * OpenMW's actors update reads the actor's current Fight; read once a check (about 1 s), from the live record (no
     * file). One made hostile this way after its slot was made has no disposition facts read (that read is the slot's,
     * DIALOGUE-FIGHT-DISPOSITION-57): its disposition reads 50 until the slot is made again */
    if(s->fight>0 && aw_ambient_fight_now && (now=aw_ambient_fight_now(s->e))>=0)s->fight=fight_kept(now);
    if(!can_reach(s))return;
    st.aggro_checks++;
    /* WEREWOLF-FORM-NO-REACTION-71: a person's rating adds the werewolf's Fight (isAggressive 632-646). A slot made
     * before it was in force read no disposition facts (the engage tick reads nothing): its disposition reads 50, as
     * for DIALOGUE-AGGRO-62; with iWerewolfFightMod 100 the bias (at most 10) decides nothing within the actors' range */
    were=npc?AW_CombatWerewolfFightAdd(1):0;
    {
        /* the rating from the kept Fight first (no file read while it stays under 100); distance in original units */
        edict_t *p=player();vec3_t d;
        if(!p)return;
        if(npc)disposition=AW_DialNpcDisposition(s->e,&s->disp);
        VectorSubtract(s->e->v.origin,p->v.origin,d);
        if(AW_CombatFightRating(&aw_combat_ai,s->fight,disposition,(float)Length(d)/AW_MOVE_UNIT_SCALE)+were<100)return;
    }
    if(AW_CombatSlotsFree()<=0){st.aggro_full++;return;}
    if(!AW_CombatActorLoad(source_id(s->e),&sheet)){s->fight=-1;return;}
    if(now>=0)sheet.fight=(unsigned char)(now>100?100:now);   /* the Fight it has now, not the record's */
    got=AW_CombatAggro(s->e,&sheet,NULL,disposition,NULL,NULL);
    if(got>0){st.aggro_engaged++;if(s->state==S_WALK)stop_walk(s);}
    else if(got<0 && !AW_CombatAiLoaded())s->fight=-1;
}

/* ---- REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75 (aw_ambient.h AW_AmbientEnemiesNearby; the rule is aw_rest.h
 * AW_RestEnemyNear, OpenMW 0.53 actors.cpp getEnemiesNearby and combat.cpp isAggressive): the slots' actors read as the
 * rest or wait window opens or a bed is used. Before v0.0.75 only a fight with the player refused (aw_combat.c
 * AW_PlayerInCombat, WAIT-DURING-COMBAT-36, kept as it is beside this): an aggressive actor that had not engaged yet (no
 * line of sight, too far for its engage check's rating, the player invisible) let him rest. Per actor: the distance
 * between the origins in game units (as GetDistance and the engage check read it), its Fight now (the live record's, a
 * script's SetFight in it, with its Frenzy and Calm), a person's disposition toward the player (its kept facts, the
 * crime's change in it: getDerivedDisposition) or 50, the aggro distance (the plane one for a flier or one swimming that
 * can swim), the werewolf's add for a person. The record is read only for an actor whose Fight can reach 100 at all
 * (its kind's flags: a pure water creature, a flier, a swimmer); nothing per frame. ---- */
extern int (*aw_combat_ai_effects)(struct edict_s *e,int mod[2]);   /* aw_combat.c (a hook kept out of aw_combat.h) */
/* S follows the player P (number PN) with an AiFollow, or follows one who does (actors.cpp getActorsFollowing: the
 * packages that follow the target through doors, AiFollow only; an escort is not one) */
static int follows_player(const slot_t *s,int pn) {
    int depth,n;
    for(depth=0;depth<4 && s;depth++){
        if(s->travel!=3 && s->travel!=4)return 0;
        if(s->follow_num==pn)return 1;
        n=s->follow_num;
        s=n>0 && n<MAX_EDICTS && slot_of[n] && slots[slot_of[n]-1].e?&slots[slot_of[n]-1]:NULL;
    }
    return 0;
}
static int rest_actor(slot_t *s,edict_t *p,aw_rest_actor_t *a) {
    edict_t *e=s->e;vec3_t d,q;float dist,aggro_d;int npc=!(s->flags&AW_AMBIENT_CREATURE),fight,now,mod[2],fx=0,were,
    disposition=50,row,flier,swimmer;aw_actor_base_t b;
    memset(a,0,sizeof(*a));a->rating=-1;
    VectorSubtract(e->v.origin,p->v.origin,d);
    dist=(float)Length(d)/AW_MOVE_UNIT_SCALE;a->distance=dist;
    if(dist>AW_REST_ENEMY_RANGE)return 0;
    a->dead=(unsigned char)AW_ActorIsDead(e);      /* the one reading (aw_actorhealth.c): a fight's body included */
    if(a->dead || !AW_CombatAiLoaded())return 0;
    a->follower=(unsigned char)follows_player(s,NUM_FOR_EDICT(p));
    if(!s->fight)aggro_facts(s);                   /* not read yet (the engage check switched off): read now */
    if(s->fight<0)return 0;                        /* no sheet: never aggressive */
    fight=s->fight;
    if(aw_ambient_fight_now && (now=aw_ambient_fight_now(e))>=0)fight=now;
    if(aw_combat_ai_effects && (fx=aw_combat_ai_effects(e,mod))!=0)fight=AW_CombatAiSetting(fight,mod[0],1);
    were=npc?AW_CombatWerewolfFightAdd(1):0;
    /* its best rating (at distance 0, disposition 0) under 100: never aggressive here, nothing more read */
    if(fight+aw_combat_ai.iFightDistanceBase+(npc?50.0f*aw_combat_ai.fFightDispMult:0)+were<100){
        a->rating=AW_CombatFightRating(&aw_combat_ai,fight,npc?0:50,0)+were;return 0;}
    a->passive=(unsigned char)((fx&AW_AI_FX_CALM) || AW_ActorStationary(e));
    flier=(s->flags&AW_AMBIENT_FLYER)!=0;swimmer=npc;
    if(AW_ActorStateReady() && (row=AW_ActorFind(source_id(e)))!=AW_ACTOR_NONE && row>=0 && AW_ActorBase(row,&b) && b.kind==1){
        a->pure_water=(unsigned char)((b.flags&AWR_SWIMS) && !(b.flags&(AWR_WALKS|AWR_FLIES|AWR_BIPEDAL)));
        flier=(b.flags&AWR_FLIES)!=0;swimmer=(b.flags&(AWR_SWIMS|AWR_BIPEDAL))!=0;
    }
    VectorCopy(e->v.origin,q);q[2]+=e->v.mins[2]+.9f*(e->v.maxs[2]-e->v.mins[2]);   /* isSwimming: fSwimHeightScale */
    aggro_d=flier || (swimmer && AW_AmbientInWater(q))?(float)sqrt(d[0]*d[0]+d[1]*d[1])/AW_MOVE_UNIT_SCALE:dist;
    if(npc){
        if(!s->disp.ready)AW_DialNpcPrepare(e,&s->disp);
        disposition=AW_DialNpcDisposition(e,&s->disp)+AW_CrimeDispositionOf((unsigned long)s->ref);
    }
    a->rating=AW_CombatFightRating(&aw_combat_ai,fight,disposition,aggro_d)+were;
    return 1;
}
int AW_AmbientEnemiesNearby(edict_t *p,char *first,int size) {
    int i,n=0;float best=1e30f;aw_rest_actor_t a;
    if(first && size>0)first[0]=0;
    if(!p || slots_world!=sv.worldmodel)return 0;
    for(i=0;i<SLOTS;i++){
        slot_t *s=&slots[i];
        if(!s->e || s->e->free || s->ref!=field(s->e,"aw_ref",0) || s->e==p)continue;
        /* out of the world: a script's Disable, a story's hiding (OpenMW: not in the scene, not an actor in range) */
        if((s->ref>=1 && s->ref<=16777215.0f && AW_ObjectDisabled((unsigned int)s->ref)) || field(s->e,"aw_story_hidden",0))continue;
        rest_actor(s,p,&a);
        if(!AW_RestEnemyNear(&a))continue;
        n++;
        if(first && size>0 && a.distance<best){
            best=a.distance;
            snprintf(first,(size_t)size,"%s (reference %lu, Fight term %d at %.0f units)",
                     s->e->v.netname?pr_strings+s->e->v.netname:source_id(s->e),(unsigned long)s->ref,a.rating,
                     (double)a.distance);
        }
    }
    return n;
}

/* ---- GUARD-STUCK-FACING-WALL-70: where a Wander walk starts (rules from OpenMW 0.51 aiwander.cpp
 * setPathToAnAllowedPosition: the route from the grid point closest to where the actor stands; pathfinding.cpp
 * buildPathByPathgridImpl: that point left out when the actor already stands past it toward the next one and a ray to
 * the next, 16 original units over the feet, meets nothing of the world; our own code, aw_ambient.h
 * AW_AmbientRouteStart). The route used to start at cur, the walk before's destination, also after that walk had ended
 * stuck elsewhere: the Seyda Neen guard (reference 128965) stopped by the tree south of a house on his way to its west
 * side then walked straight from there toward a point on the far side and stood facing the house's wall. ---- */
static int ground_at(const float *p);
/* the line from the actor's feet to local point POINT is clear (the world only, as the original's ray: no actor) */
static int line_clear(slot_t *s,int point) {
    int xyz[3],kind;vec3_t a,b;trace_t tr;
    AW_AmbientPoint(&s->pkg,point,xyz,&kind);
    b[0]=s->home[0]+xyz[0];b[1]=s->home[1]+xyz[1];
    b[2]=s->home[2]+xyz[2]+(kind==AW_AMBIENT_GRID?s->route_dz:kind==AW_AMBIENT_PARTWAY?s->route_dz*.5f:0)+s->e->v.mins[2]+4;
    a[0]=s->e->v.origin[0];a[1]=s->e->v.origin[1];a[2]=s->e->v.origin[2]+s->e->v.mins[2]+4;
    /* where the collision does not hold the ground nothing can be seen: the route as stored (its points) */
    if(!ground_at(s->e->v.origin) || !ground_at(b))return 0;
    tr=SV_Move(a,vec3_origin,vec3_origin,b,MOVE_NOMONSTERS,s->e);
    return !tr.startsolid && !tr.allsolid && tr.fraction>=1;
}
/* the waypoint a walk to GOAL starts at; OLD: the one the way before this rule takes (routestart off, no grid point) */
static int route_from_here(slot_t *s,int goal,int old) {
    int first,beyond;
    if(!routestart_on)return old;
    first=AW_AmbientRouteStart(&s->pkg,(int)(s->e->v.origin[0]-s->home[0]),(int)(s->e->v.origin[1]-s->home[1]),
                               (int)(s->e->v.origin[2]-s->home[2]),goal,&beyond);
    if(first<0)return old;
    if(beyond>=0 && line_clear(s,beyond)){first=beyond;st.route_skips++;}
    st.route_starts++;if(first!=old)st.route_moved++;
    return first;
}
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: whether S's idle is over (aiwander.cpp onIdleStatePerFrameActions, checkIdle): a
 * turned NPC's once it plays on the werewolf's table no more, or a second past its length (no send drove it); every
 * other actor's at the end of the idle's frames, which it steps here */
static int idle_over(slot_t *s) {
    if(s->were_idle)return s->t>=s->idle_secs+1 || !AW_AnimPickWereIdlePlaying(s->e);
    s->e->v.frame=(float)(s->skel_first+(int)(s->t*s->skel_rate));
    return (int)(s->t*s->skel_rate)>=s->skel_count;
}
/* ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76 (v0.0.76): a Paralyze magnitude above 0 holds an actor that is in no fight where
 * it stands, as aw_combat.c paralysis_holds holds a fighter (MAGIC-PARALYZE-DOES-NOT-HOLD-72). OpenMW 0.53, read, not
 * copied: creaturestats.cpp 207 isParalyzed (the magnitude above 0); npc.cpp 869 and creature.cpp 497 getMaxSpeed 0;
 * actors.cpp 1719-1720 skipAnim and character.cpp 2455 and 2488-2490: its animation is not advanced and its movement is
 * dropped, whatever package it runs. Here the think stops before its package: no step of a wander, a travel, a follow
 * or an escort, no idle frame, and its standing pose is held too (aw_moving 1: world.qc aw_npc_idle steps no pose).
 * The package's own clocks wait meanwhile (OpenMW runs the package and drops its movement: a follow's hours count the
 * held minutes at its next think here). The engage check before it still runs (OpenMW engageCombat does not ask it),
 * and a fight that starts holds it in aw_combat.c. When the effect ends it goes on from where it stood. The effect
 * pool's entries on its reference only (aw_effects.c, at most AW_EFFECTS_MAX: a cast, a scroll, a potion, a strike, a
 * trap); the always-active spells of its list are not read here (one in the masters: a disease's Paralyze). */
static int paralysis_holds(slot_t *s) {
    int held=s->ref>=1 && s->ref<=16777215.0f &&
             AW_EffectsMagnitude((uint32_t)s->ref,AW_EFFECT_PARALYZE,AW_EFFECT_NO_ARG)>0;
    if(held!=s->paralysed){
        s->paralysed=(unsigned char)held;
        if(held){atrace_note(s,"held: paralysed (a Paralyze on it), it stands where it is, its package waits");
                 set_field(s->e,"aw_moving",1);}
        else{atrace_note(s,"moves again: the Paralyze ended, its package goes on");
             set_field(s->e,"aw_moving",(s->state==S_WALK && !s->greeting) || s->state==S_IDLE);}
    }
    return held;
}
/* ---- the think ---- */
static void choose(slot_t *s) {
    int idle=AW_AmbientPickIdle(s->cdf,roll16()),played;
    if(idle && !((s->bad>>(idle-2))&1)){
        if((played=play_idle(s,idle))>0){s->state=S_IDLE;st.idles++;return;}
        if(played<0)return;      /* a turned NPC before its first send on the werewolf's table: chosen again */
        s->bad|=(unsigned char)(1<<(idle-2));st.bad_idles++;return;   /* aiwander.cpp mBadIdles */
    }
    if(!idle && s->pkg.distance && s->can_walk && !s->pkg.manual){
        int goal=AW_AmbientPickDestination(&s->pkg,roll16()),hop;
        if(goal<0)return;
        hop=route_from_here(s,goal,AW_AmbientHop(&s->pkg,s->pkg.cur,goal));   /* GUARD-STUCK-FACING-WALL-70 */
        if(hop<0)return;
        s->goal=(unsigned char)goal;s->at=(short)hop;s->pkg.cur=(unsigned char)goal;   /* mCurrentPosition = destination */
        begin_walk(s);
    }
    /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75 (v0.0.76): with no allowed destination and no idle drawn it moves now
     * (aiwander.cpp 587-590 Wander_MoveNow), which is nothing until its next roll (react): a walker draws again after a
     * roll that failed, a flyer or a swimmer after its next walk; before, it drew an idle again at every think */
    else if(!idle && s->pkg.distance && s->can_walk && s->pkg.manual)s->state=S_MOVE;
}
/* ---- AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75 (v0.0.76): a Wander with no allowed destination, by OpenMW 0.53
 * apps/openmw/mwmechanics/aiwander.cpp (read, not copied; our own code): reactionTimeActions 308-362, wanderNearStart
 * 384-456, isDestinationHidden 74-93, evadeObstacles 608-635, and the arrival of aipackage.cpp pathTo 124-125 and
 * 195-201. Before, the spot lay on the circle, nothing was checked, a failed roll left the actor drawing idles at every
 * think, and an obstacle ended the walk after ten failed steps. Delmene Helas (482631) in the Hall of Wisdom, whose
 * wander distance 64 is the arrival distance itself, walks nowhere in the original either: she turns toward her spots.
 * Placed actors this concerns in Morrowind.esm: 1,167 with no grid point in reach, 750 of them with a distance of 128
 * or more (229 flyers or swimmers). ---- */
/* the collision box an actor has: its own model's for a creature that has one (as eye_level reads it), else the
 * edict's; LO and HI from its origin */
static void own_box(const edict_t *e,float lo[3],float hi[3]) {
    if(!AW_CreatureOwnBox(e,lo,hi)){VectorCopy(e->v.mins,lo);VectorCopy(e->v.maxs,hi);}
}
/* the largest half extent of E's box (getPathfindingAgentBounds mHalfExtents: max of x, y, z) and its half height */
static float half_extent(const edict_t *e,float lo[3],float *half_z) {
    float hi[3],h,m=0;int k;
    own_box(e,lo,hi);
    for(k=0;k<3;k++){h=(hi[k]-lo[k])*.5f;if(h>m)m=h;}
    *half_z=(hi[2]-lo[2])*.5f;
    return m;
}
/* isDestinationHidden (74-93): a ray from where the actor stands (its feet) to the spot's middle (a flyer's or a
 * swimmer's: the spot itself), carried on past it by the box's largest half extent, against the world, the doors and
 * the actors (SV_Move, a point: the world, every solid entity); GOAL in the plane at the wander centre's height. A
 * start inside a solid that the ray leaves is not a hit (the trace's fraction stays 1). */
static int spot_hidden(slot_t *s,const float goal[2]) {
    edict_t *e=s->e;float lo[3],half_z,ext=half_extent(e,lo,&half_z),d[3],len;vec3_t a,b;trace_t tr;int k;
    int air=(s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0;
    a[0]=e->v.origin[0];a[1]=e->v.origin[1];a[2]=e->v.origin[2]+lo[2];
    b[0]=goal[0];b[1]=goal[1];b[2]=s->centre[2]+lo[2];
    for(k=0;k<3;k++)d[k]=b[k]-a[k];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
    if(len>0)for(k=0;k<3;k++)b[k]+=d[k]/len*ext;
    if(!air)b[2]+=half_z;
    tr=SV_Move(a,vec3_origin,vec3_origin,b,MOVE_NORMAL,e);st.near_traces++;
    return tr.fraction<1;
}
/* World::isAreaOccupiedByOtherActor (worldimp.cpp 3792-3797, physicssystem.cpp 844-858): another actor's box, the
 * player's too, within twice the box's largest half extent of the spot (the sphere against the box); the spot at the
 * wander centre's height, at the feet. The bodies are the slide boxes: every person and creature (world.qc
 * aw_npc_floor) and the player (PutClientInServer), as the original's actor collision holds them. */
static int spot_taken(slot_t *s,const float goal[2]) {
    float lo[3],hi[3],half_z,r=2*half_extent(s->e,lo,&half_z),p[3],d,q,a,b;int i,k;edict_t *o;
    p[0]=goal[0];p[1]=goal[1];p[2]=s->centre[2]+lo[2];
    for(i=1;i<sv.num_edicts;i++){
        o=EDICT_NUM(i);
        if(o==s->e || o->free || o->v.solid!=SOLID_SLIDEBOX)continue;
        own_box(o,lo,hi);st.near_boxes++;
        for(d=0,k=0;k<3;k++){
            a=o->v.origin[k]+lo[k];b=o->v.origin[k]+hi[k];
            q=p[k]<a?a-p[k]:p[k]>b?p[k]-b:0;d+=q*q;
        }
        if(d<=r*r)return 1;
    }
    return 0;
}
/* wanderNearStart (384-456): up to ten spots a roll, each (0.2..1) x the distance from the wander's centre
 * (getRandomPointAround(mInitialActorPosition), the centre, not the spawn): a walker's anywhere inside that circle, as the
 * navigation mesh's random point is (findRandomPointAroundCircle: a random place of the walkable area within the radius,
 * by area; we have no mesh: uniform over the disc), a flyer's or a swimmer's on it; skipped when it is hidden or another
 * actor stands at it, a swimmer's when it is not in water (ours: OpenMW 0.53 asks a water creature nothing and its
 * physics keeps it in the water; it takes one of the ten). Not modelled: a walker's spot over water is not skipped
 * (destinationIsAtWater 461-468). The first spot that passes is walked to straight, with the obstacle check. */
static void near_start(slot_t *s) {
    int air=(s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0,tries,heading;unsigned r;float radius,goal[2];
    for(tries=0;tries<NEAR_TRIES;tries++){
        r=roll16();radius=(0.2f+0.8f*(float)(r&1023)/1023.0f)*s->pkg.distance*AW_MOVE_UNIT_SCALE;
        heading=(int)(roll16()%AW_PATH_FAN);
        if(!air)radius*=(float)sqrt((float)(roll16()&1023)/1023.0f);
        goal[0]=s->centre[0]+aw_path_fan[heading][0]*radius/AW_PATH_FAN_RADIUS;
        goal[1]=s->centre[1]+aw_path_fan[heading][1]*radius/AW_PATH_FAN_RADIUS;
        st.near_tries++;
        if(s->flags&AW_AMBIENT_SWIMMER){
            vec3_t at;at[0]=goal[0];at[1]=goal[1];at[2]=s->centre[2];
            if(!AW_AmbientInWater(at)){last_dry=SV_PointContents(at);st.dry++;atrace_spot(s,"out of water",goal);continue;}   /* water, as aw_anim.c reads it (<= CONTENTS_WATER) */
        }
        if(spot_hidden(s,goal)){st.near_hidden++;atrace_spot(s,"hidden",goal);continue;}
        if(spot_taken(s,goal)){st.near_taken++;atrace_spot(s,"taken by another actor",goal);continue;}
        s->manual_goal[0]=goal[0];s->manual_goal[1]=goal[1];
        s->manual_walk=1;begin_walk(s);AW_AmbientObstacleStart(&s->obstacle);st.manual++;
        atrace_spot(s,"walks to",goal);
        return;
    }
    st.near_none++;
}
/* completeManualWalking (470-475): the walk to the spot ends, IdleNow, which draws again at once (no idle runs) */
static void end_near_walk(slot_t *s,const char *why) {
    atrace_spot(s,why,s->manual_goal);
    stop_walk(s);s->state=S_CHOOSE;st.near_ended++;
}
/* reactionTimeActions (308-362), every 0.25 s: a flyer or a swimmer rolls 92 or more for a walk to a spot near the start
 * when it is not walking one already, any other walker 96 or more when it is not walking to a spot; a walker's other
 * rolls are its IdleNow, which draws again (an idle, or MoveNow). While it walks to its spot, the walk ends at the roll
 * after its obstacle check began to side-step (337-341), and when the spot is hidden from it or another actor stands at
 * it (359-362). */
static void react(slot_t *s) {
    int air=(s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0;
    if(!s->pkg.manual || !s->can_walk)return;
    if(s->state==S_WALK){
        if(!s->manual_walk || s->travel)return;
        if(s->obstacle.state==AW_OBSTACLE_EVADE){st.stuck++;st.near_evaded++;end_near_walk(s,"stopped by an obstacle");return;}
        if(spot_hidden(s,s->manual_goal)){end_near_walk(s,"ended: the spot is hidden now");return;}
        if(spot_taken(s,s->manual_goal))end_near_walk(s,"ended: another actor stands at the spot");
        return;
    }
    if(roll16()%100>=(air?92u:96u)){near_start(s);return;}
    if(!air && s->state==S_MOVE)s->state=S_CHOOSE;
}
/* aipackage.cpp pathTo 195-201 with steering.cpp smoothTurn and steering.hpp getAngularVelocity: a walker at its spot
 * turns toward it for the one frame it arrives in (the package chooses again after it, aiwander.cpp 560-570), by at
 * most one frame of the turn rate: 15 degrees (the rate's own constants: 15 a frame, 60 frames a second) times its
 * speed over 200 original units when it is faster ("smooth movement" off: settings-default.cfg 346); its facing on our
 * walk's fan of headings (AW_PathHeading), as the walk faces. One frame at 60, not one of our thinks (a few a second):
 * a think's worth (up to 180 degrees) would spin it round at once, where the original nudges it. */
static void face_spot(slot_t *s,float dx,float dy,float speed) {
    float want,diff,limit,game=speed/AW_MOVE_UNIT_SCALE;
    if(!(dx*dx+dy*dy>0))return;
    want=AW_PathHeading((int)(dx*64),(int)(dy*64))*360.0f/AW_PATH_FAN-90;
    diff=want-s->e->v.angles[1];
    while(diff>180)diff-=360;
    while(diff<-180)diff+=360;
    limit=15.0f*(game>200?game/200:1);
    if(diff>limit)diff=limit;else if(diff<-limit)diff=-limit;
    if(diff!=0){s->e->v.angles[1]+=diff;st.near_turns++;}
}
/* the walk to a spot near the start: OpenMW's obstacle check (pathTo 223, evadeObstacles 608-635) to DEST, the spot (the
 * walker's own height: a spot has none of its own), as a travel's (travel_obstacle) but with no give-up; OUT the
 * side-step */
static int wander_obstacle(slot_t *s,const float dest[3],float speed,float dt,float out[2]) {
    int r=AW_AmbientObstacleUpdate(&s->obstacle,s->e->v.origin,dest,speed,dt,0,-2,0);
    if(r==AW_OBSTACLE_SIDESTEP)
        AW_AmbientEvadeMove(s->obstacle.dir,dest[0]-s->e->v.origin[0],dest[1]-s->e->v.origin[1],speed*dt,out);
    return r;
}
static int near_allowed(slot_t *s) {
    int i,xyz[3];float dx,dy;
    if(!s->pkg.count)return 1;
    for(i=0;i<s->pkg.destinations;i++)if((s->pkg.allowed[i>>3]>>(i&7))&1){
        AW_AmbientPoint(&s->pkg,i,xyz,NULL);
        dx=s->home[0]+xyz[0]-s->e->v.origin[0];dy=s->home[1]+xyz[1]-s->e->v.origin[1];
        if(dx*dx+dy*dy<NEAR_ALLOWED*NEAR_ALLOWED)return 1;
    }
    return 0;
}
/* Back onto the routes (displaced by a fight, an idle far from its destinations or facing a door, stuck by a door):
 * straight to where its route starts from here (GUARD-STUCK-FACING-WALL-70; routestart off: the nearest local
 * point), then its route. */
static void rejoin(slot_t *s) {
    int near=AW_AmbientNearest(&s->pkg,(int)(s->e->v.origin[0]-s->home[0]),(int)(s->e->v.origin[1]-s->home[1]),
                               (int)(s->e->v.origin[2]-s->home[2])),goal=AW_AmbientPickDestination(&s->pkg,roll16());
    if(near<0 || goal<0 || !s->can_walk)return;
    near=route_from_here(s,goal,near);
    if(near<0)return;
    s->goal=(unsigned char)goal;s->at=(short)near;s->pkg.cur=(unsigned char)goal;begin_walk(s);
}
/* ---- WANDER-DOOR-RULE-66: doors (rules from OpenMW 0.51 apps/openmw/mwmechanics/obstacle.cpp proximityToDoor /
 * getNearbyDoor and aiwander.cpp, our own code; the pure decisions are AW_AmbientDoorAhead, AW_AmbientIdleCheck and
 * AW_AmbientTrimRoute above) ----
 * The doors a resident can stand in front of: the place's load doors at their references' positions (aw_inventory.c
 * AW_PlacedDoors: the focus table's door rows of the room, or of the 3 x 3 exterior cells around the player, which hold
 * every actor this module runs) and the map's hinged doors that stand shut and still (aw_hinged_door.c
 * AW_HingedDoorShut); a disabled door never counts (OpenMW: not enabled or deleted). One pass over them a check, the
 * first door ahead ends it (as OpenMW's visitor). OpenMW asks the doors of the actor's own cell only; outdoors this
 * asks the 3 x 3 cells, so a door just across a cell border counts too.
 * "chim actors ambient doors on|off" (default on, id1/default-game.cfg; no cvar of its own: the resident registry
 * budget; not saved): off = no door rule, the behaviour before v0.0.66. */
#define DOOR_IDLE_SCALE 1.6f    /* aiwander.cpp: an idle wanderer, 1.6 x getMaxActivationDistance (iMaxActivateDist) */
static int doors_on=1;
static int door_ahead(slot_t *s,float distance) {
    float at[2],forward[2],door[2],shift[3],origin[3],sy,cy;const float *p;unsigned ref;int i,n;
    if(!doors_on)return 0;
    st.door_checks++;
    Q_SinCosDeg(s->e->v.angles[1],&sy,&cy);      /* the table sine, never the C library's (ENGINE-FPU-UNIMPL-31) */
    AW_AmbientForward(sy,cy,forward);
    at[0]=s->e->v.origin[0];at[1]=s->e->v.origin[1];
    n=AW_PlacedDoors(shift);
    for(i=0;i<n;i++){
        if(!(p=AW_PlacedDoorAt(i,&ref)))continue;
        door[0]=p[0]+shift[0];door[1]=p[1]+shift[1];st.door_tests++;
        if(AW_AmbientDoorAhead(at,forward,door,distance) && !AW_ObjectDisabled(ref)){st.door_found++;return 1;}
    }
    n=AW_HingedDoorCount();
    for(i=0;i<n;i++){
        if(!AW_HingedDoorShut(i,origin,&ref))continue;
        door[0]=origin[0];door[1]=origin[1];st.door_tests++;
        if(AW_AmbientDoorAhead(at,forward,door,distance) && !AW_ObjectDisabled(ref)){st.door_found++;return 1;}
    }
    return 0;
}
/* aiwander.cpp evadeObstacles: a Wander walker on its routes that is stuck (OpenMW: it has to evade) with a door ahead
 * within the activation distance drops its destination and the allowed ones its route passes after the waypoint it
 * walks to (AW_AmbientTrimRoute; never given back while the package runs, as in OpenMW) and walks to another at once.
 * A travel, a follow or an escort, or a walk to a spot near the start, ends as before. 1 when it took this way. */
static int stuck_by_door(slot_t *s) {
    int at=s->at,goal=s->goal;
    if(s->travel || s->manual_walk || at<0 || !door_ahead(s,AW_ActivateDistance()))return 0;
    stop_walk(s);s->state=S_CHOOSE;
    st.door_dropped+=(unsigned long)AW_AmbientTrimRoute(&s->pkg,at,goal);st.door_stuck++;
    if(!s->pkg.manual)rejoin(s);
    return 1;
}
/* "chim actors ambient steplog on": one console line per failed step, for the collision owner: where the actor
 * stood, where it stepped, and what the standing hull's sweep met (the brush model or entity, the plane normal) or,
 * when the sweep was free, that the floor or step height refused it (aw_walk.c support / step_height_ok). */
static int steplog;
static void log_failed_step(slot_t *s,const vec3_t move) {
    trace_t tr;vec3_t end;edict_t *e=s->e;const char *what="no floor or step too high (sweep free)";
    VectorAdd(e->v.origin,move,end);
    tr=SV_Move(e->v.origin,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    if(tr.startsolid)what="starts in solid";
    else if(tr.fraction<1)what=tr.ent && tr.ent!=sv.edicts?"an entity":"the world";
    static const char *const test[]={"none","move (no horizontal progress)","support (no floor within 8.75)",
                                     "step_height_ok (rise too steep)","lava"};
    Con_Printf("Ambient step failed: %s at %.1f %.1f %.1f dir %.2f %.2f, %s%s%s, frac %.3f solid %d/%d normal %.2f %.2f %.2f\n",
               source_id(e),e->v.origin[0],e->v.origin[1],e->v.origin[2],move[0],move[1],what,
               tr.ent && tr.ent!=sv.edicts && tr.ent->v.model?" ":"",
               tr.ent && tr.ent!=sv.edicts && tr.ent->v.model?pr_strings+tr.ent->v.model:"",
               tr.fraction,(int)tr.startsolid,(int)tr.allsolid,tr.plane.normal[0],tr.plane.normal[1],tr.plane.normal[2]);
    Con_Printf("  refused by %s; walk move reached %.1f %.1f %.1f; support there frac %.3f normal %.2f %.2f %.2f solid %d\n",
               test[aw_actor_step_fail>=0 && aw_actor_step_fail<=4?aw_actor_step_fail:0],aw_actor_step_reached[0],
               aw_actor_step_reached[1],aw_actor_step_reached[2],aw_actor_step_floor[0],aw_actor_step_floor[1],
               aw_actor_step_floor[2],aw_actor_step_floor[3],(int)aw_actor_step_floor[4]);
}
/* With the steplog on (AMBIENT-UNSTUCK-FLOOD-61): a walker whose standing box already starts in solid before its step
 * (the step's stuck search follows): who, where, and what the box is in, the world alone or a body or brush entity. */
static void log_start_solid(slot_t *s) {
    edict_t *e=s->e;trace_t all,world;
    all=SV_Move(e->v.origin,e->v.mins,e->v.maxs,e->v.origin,MOVE_NORMAL,e);
    if(!all.startsolid)return;
    world=SV_Move(e->v.origin,e->v.mins,e->v.maxs,e->v.origin,MOVE_NOMONSTERS,e);
    Con_Printf("Ambient start in solid: %s at %.2f %.2f %.2f in %s%s%s%s\n",source_id(e),e->v.origin[0],e->v.origin[1],
               e->v.origin[2],world.startsolid?"the world":"a body",
               !world.startsolid && all.ent && all.ent!=sv.edicts && all.ent->v.classname?" ":"",
               !world.startsolid && all.ent && all.ent!=sv.edicts && all.ent->v.classname?pr_strings+all.ent->v.classname:"",
               !world.startsolid && all.ent && all.ent!=sv.edicts?(is_actor(all.ent)?" (an actor)":all.ent==player()?" (the player)":""):"");
}
/* Water for a swimmer: the map's liquid contents, or outdoors anything below the sea level (z 0: the exterior water
 * height, OpenMW's cell water level). A CHIM world's sea is a drawn surface with a thin water volume (seen in game,
 * 31 October 2026: slaughterfish at z -150 read CONTENTS_EMPTY), so the contents alone strand every fish. */
int AW_AmbientInWater(const vec3_t p) {
    vec3_t q;VectorCopy(p,q);
    return SV_PointContents(q)<=CONTENTS_WATER || (!AW_Interior() && p[2]<0);
}/* Flying creatures (v0.0.57, ACTORS-ALIVE-56, ACTOR-MOVING-RUNTIME-GROUND-48): OpenMW 0.51 aiwander.cpp moves a pure
 * flying creature along a straight path (buildStraightPath), its random spot near the start at the start's height
 * (getRandomPointAround), with no ground under it, and gives up a blocked walk after one failed step
 * (getCountBeforeReset). Here: the standing hull swept straight toward the target in 3D (SV_Move), no floor test, no
 * gravity, never put on the ground (its aw_ground_mode is 1 from the record's flags, tools/creature_library.py).
 * 1 when it moved. */
static int fly(slot_t *s,const float target[3],float step) {
    edict_t *e=s->e;vec3_t d,end;trace_t tr;float len;
    VectorSubtract(target,e->v.origin,d);len=(float)Length(d);
    if(len<=0)return 1;
    if(step>len)step=len;
    VectorMA(e->v.origin,step/len,d,end);
    tr=SV_Move(e->v.origin,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    if(tr.startsolid || tr.allsolid || tr.fraction<=0)return 0;
    if((s->flags&AW_AMBIENT_SWIMMER) && !AW_AmbientInWater(tr.endpos))return 0;   /* a swimmer stays in water */
    VectorCopy(tr.endpos,e->v.origin);SV_LinkEdict(e,false);
    return tr.fraction>=1;
}
/* CHIM-COLLISION-WALKS-67: does the collision hold the ground at P (aw_walk.c aw_chim_ground; NULL: always) */
static int ground_at(const float *p) {return !aw_chim_ground || aw_chim_ground(p);}
/* ... and a walker that walked its route without it stands on the floor once it is held again (aw_walk.c
 * AW_ActorGroundSettle: up at most 16 under its headroom, down at most 32 below, as the spawn's bounded snap) */
static void ground_back(slot_t *s) {
    if(!s->off_ground || !ground_at(s->e->v.origin))return;
    s->off_ground=0;
    if(AW_ActorGroundSettle(s->e,16.0f,32.0f))st.rejoined++;else st.rejoin_missed++;
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): a travel's obstacle check before its step (aw_ambient.h
 * AW_AmbientObstacleUpdate): DEST its next point, 3D; AW_OBSTACLE_SIDESTEP: this step is the evasion's (OUT, map units,
 * in the plane); AW_OBSTACLE_GIVE_UP: the old end rule gave it up (counted). Nothing for any other walk: a Wander on its
 * routes keeps its own rule (AW_AmbientSameSpot); its walk to a spot near the start has its own check (wander_obstacle,
 * no give-up, v0.0.76). */
static int travel_obstacle(slot_t *s,const float dest[3],float speed,float dt,int flyer,float out[2]) {
    float gx=s->travel_to[0]-s->e->v.origin[0],gy=s->travel_to[1]-s->e->v.origin[1],gz=s->travel_to[2]-s->e->v.origin[2];
    float goal=(float)sqrt(gx*gx+gy*gy+(flyer?gz*gz:0));unsigned short n=s->obstacle.evasions;
    int r=AW_AmbientObstacleUpdate(&s->obstacle,s->e->v.origin,dest,speed,dt,goal,s->manual_walk?-2:s->at,!travelend_openmw);
    if(r==AW_OBSTACLE_GIVE_UP){st.stuck++;st.travel_giveups++;return r;}
    if(s->obstacle.evasions!=n)st.evasions++;
    if(r==AW_OBSTACLE_SIDESTEP)
        AW_AmbientEvadeMove(s->obstacle.dir,dest[0]-s->e->v.origin[0],dest[1]-s->e->v.origin[1],speed*dt,out);
    return r;
}
static void walk(slot_t *s,float dt) {
    float target[2],dx,dy,len,speed=walk_speed(s),step;vec3_t move,from;int xyz[3],heading,stepped,kind=AW_AMBIENT_GRID;
    unsigned long before,searches,tests;
    int flyer=(s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0;   /* swimmers move the same way, in water */
    float tz=s->manual_walk && !s->travel?s->centre[2]:s->home[2];   /* a spot near the wander's centre: its height */
    int straight=s->travel==1 && s->manual_walk,evade=AW_OBSTACLE_WALK;float side[2]={0,0};
    int wander=s->manual_walk && !s->travel;   /* a walk to a spot near the start (near_start; the console's put) */
    if(AW_ActorStationary(s->e))return;   /* HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: it cannot move: no step */
    if(s->travel==1){
        /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: near the target for 2 s is done, as in OpenMW (aitravel.cpp: the
         * distance in the plane less the half height, within the end tolerance or this frame's step): a target inside a
         * shelf or against a wall is never reached within the arrival distance, and a step that slides along the
         * obstacle moves, so the stuck steps may never count (Mehra Milo at the back of the Library of Vivec stopped 12
         * to 16 units short of her point and only the stuck steps ended her walk) */
        float tx=s->travel_to[0]-s->e->v.origin[0],ty=s->travel_to[1]-s->e->v.origin[1],tz3=s->travel_to[2]-s->e->v.origin[2];
        if(AW_AmbientTravelNear((float)sqrt(tx*tx+ty*ty),(s->e->v.maxs[2]-s->e->v.mins[2])*.5f,speed*dt,dt,
                                &s->travel_near)){
            st.travels_near++;travel_end(s,AW_AMBIENT_END_PROXIMITY);return;}   /* it ends where it stands: no last straight leg */
        /* v0.0.76: on its straight leg it has arrived strictly within 32 original units of the target (OpenMW
         * PathFinder::update, DEFAULT_TOLERANCE), in the plane for a walker, in 3D for a flyer or a swimmer */
        if(straight && tx*tx+ty*ty+(flyer?tz3*tz3:0)<AW_AMBIENT_TRAVEL_ARRIVE*AW_AMBIENT_TRAVEL_ARRIVE){
            travel_end(s,AW_AMBIENT_END_ARRIVED);return;}
    }
    if(s->manual_walk){target[0]=s->manual_goal[0];target[1]=s->manual_goal[1];if(straight)tz=s->travel_to[2];}
    else{AW_AmbientPoint(&s->pkg,s->at,xyz,&kind);target[0]=s->home[0]+xyz[0];target[1]=s->home[1]+xyz[1];tz=s->home[2]+xyz[2];}
    if(flyer){
        float t3[3],dz=tz-s->e->v.origin[2];
        dx=target[0]-s->e->v.origin[0];dy=target[1]-s->e->v.origin[1];
        if(!straight && dx*dx+dy*dy+dz*dz<=ARRIVE*ARRIVE){
            int next;
            if(wander)face_spot(s,dx,dy,speed);   /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: it turns toward its spot */
            if(s->manual_walk || s->at==s->goal || (next=AW_AmbientHop(&s->pkg,s->at,s->goal))<0){
                if(s->travel==1){travel_end(s,AW_AMBIENT_END_ARRIVED);return;}
                stop_walk(s);s->state=S_CHOOSE;return;}
            s->at=(short)next;return;
        }
        heading=AW_PathHeading((int)dx,(int)dy);
        s->e->v.angles[1]=heading*360.0f/AW_PATH_FAN-90;s->e->v.angles[0]=s->e->v.angles[2]=0;
        t3[0]=target[0];t3[1]=target[1];t3[2]=tz;
        if(s->travel==1){   /* v0.0.76: a blocked flyer side-steps in the plane (OpenMW's obstacle check), then gives up */
            if((evade=travel_obstacle(s,t3,speed,dt,1,side))==AW_OBSTACLE_GIVE_UP){travel_end(s,AW_AMBIENT_END_STUCK);return;}
            if(evade==AW_OBSTACLE_SIDESTEP){t3[0]=s->e->v.origin[0]+side[0];t3[1]=s->e->v.origin[1]+side[1];t3[2]=s->e->v.origin[2];}
            if(fly(s,t3,speed*dt)){st.steps++;st.flights++;walk_frames(s,speed,dt);}else walk_frames(s,0,dt);
            return;
        }
        if(wander){
            /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: to its spot near the start a flyer or a swimmer side-steps in the
             * plane when blocked (the obstacle check) and stops at its first think of side-stepping (evadeObstacles
             * 624-634: counted while it evades, getCountBeforeReset 1 for a pure flyer or swimmer), or at the roll
             * after it (react); before, its first blocked step ended the walk */
            if(wander_obstacle(s,t3,speed,dt,side)==AW_OBSTACLE_SIDESTEP){
                t3[0]=s->e->v.origin[0]+side[0];t3[1]=s->e->v.origin[1]+side[1];t3[2]=s->e->v.origin[2];}
            if(fly(s,t3,speed*dt)){st.steps++;st.flights++;walk_frames(s,speed,dt);}else walk_frames(s,0,dt);
            if(s->obstacle.state==AW_OBSTACLE_EVADE){st.stuck++;st.near_evaded++;end_near_walk(s,"stopped by an obstacle");}
            return;
        }
        if(fly(s,t3,speed*dt)){s->stuck=0;st.steps++;st.flights++;walk_frames(s,speed,dt);}
        else{st.stuck++;if(!stuck_by_door(s)){stop_walk(s);s->state=S_CHOOSE;}}   /* getCountBeforeReset: 1 for a flyer */
        return;
    }
    dx=target[0]-s->e->v.origin[0];dy=target[1]-s->e->v.origin[1];
    /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: a walk to a spot near the start arrives by the true distance (pathTo
     * 124-125 isDestReached); AW_PathLength reads up to 6.75 % long */
    len=straight || wander?(float)sqrt(dx*dx+dy*dy):(float)AW_PathLength((int)dx,(int)dy);
    if(!straight && len<=ARRIVE){
        int next;
        if(wander)face_spot(s,dx,dy,speed);   /* it turns toward its spot (pathTo 195-201) */
        if(s->manual_walk || s->at==s->goal || (next=AW_AmbientHop(&s->pkg,s->at,s->goal))<0){
            if(s->travel==1){travel_end(s,AW_AMBIENT_END_ARRIVED);return;}
            stop_walk(s);s->state=S_CHOOSE;return;}
        s->at=(short)next;return;
    }
    step=speed*dt;if(step>len)step=len;
    move[0]=dx*step/len;move[1]=dy*step/len;move[2]=0;
    heading=AW_PathHeading((int)dx,(int)dy);
    s->e->v.angles[1]=heading*360.0f/AW_PATH_FAN-90;s->e->v.angles[0]=s->e->v.angles[2]=0;
    if(s->travel==1){
        /* v0.0.76: OpenMW's obstacle check on every step of a travel, to its next point where it stands at it (a route
         * point at the route's height, the target itself on the straight leg); a side-step replaces the step */
        float d3[3];
        d3[0]=target[0];d3[1]=target[1];
        d3[2]=straight?s->travel_to[2]:tz+(kind==AW_AMBIENT_GRID?s->route_dz:kind==AW_AMBIENT_PARTWAY?s->route_dz*.5f:0);
        evade=travel_obstacle(s,d3,speed,dt,0,side);
        if(evade==AW_OBSTACLE_GIVE_UP){travel_end(s,s->waited?AW_AMBIENT_END_GROUND:AW_AMBIENT_END_STUCK);return;}
    }
    else if(wander){
        /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: the walk to a spot near the start runs the obstacle check too, its
         * side-step replacing the step (below), in the plane (the spot has no height of its own) */
        float d3[3];
        d3[0]=target[0];d3[1]=target[1];d3[2]=s->e->v.origin[2];
        evade=wander_obstacle(s,d3,speed,dt,side);
    }
    {
        /* CHIM-COLLISION-WALKS-67 (aw_ambient.h AW_AmbientGroundMove): where the collision does not hold the ground,
         * under the walker or where it steps, a route walker walks its route without the collision (no trace: the
         * original's path grid is walkable on the original's collision, which holds every actor's cell in range), its
         * height going to the waypoint's (the authored height's offset for a grid point, the ground under the start
         * for the start, between them for a part-way point); a walk without a route waits */
        vec3_t there;int mode;
        there[0]=s->e->v.origin[0]+move[0];there[1]=s->e->v.origin[1]+move[1];there[2]=s->e->v.origin[2];
        mode=AW_AmbientGroundMove(ground_at(s->e->v.origin),ground_at(there),!s->manual_walk && s->at>=0,offground_on);
        if(mode==AW_AMBIENT_MOVE_ROUTE){
            float rz=tz+(kind==AW_AMBIENT_GRID?s->route_dz:kind==AW_AMBIENT_PARTWAY?s->route_dz*.5f:0);
            VectorCopy(s->e->v.origin,s->e->v.oldorigin);
            s->e->v.origin[2]=AW_AmbientRouteHeight(s->e->v.origin[2],rz,step,len);
            s->e->v.origin[0]=there[0];s->e->v.origin[1]=there[1];
            VectorCopy(vec3_origin,s->e->v.velocity);SV_LinkEdict(s->e,false);
            s->off_ground=1;s->stuck=0;st.steps++;st.route_steps++;
            walk_frames(s,dt>0?step/dt:speed,dt);
            return;
        }
        if(s->travel==1)s->waited=0;
        if(mode==AW_AMBIENT_MOVE_STEP && evade==AW_OBSTACLE_SIDESTEP){
            /* v0.0.76: the side-step instead, where the collision holds the ground under it too */
            move[0]=side[0];move[1]=side[1];
            there[0]=s->e->v.origin[0]+move[0];there[1]=s->e->v.origin[1]+move[1];
            if(!ground_at(there))mode=AW_AMBIENT_MOVE_WAIT;
        }
        if(mode==AW_AMBIENT_MOVE_WAIT){
            st.ground_waits++;
            /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a travel's wait is a step that did not move: its obstacle check
             * counts it as one (v0.0.76; before, ten of them ended it), so a travel whose ground never comes side-steps
             * and, by the old end rule, gives up as a blocked walk does (GROUND), and its script sees GetAIPackageDone;
             * a follow's or an escort's straight leg waits on */
            if(s->travel==1){walk_frames(s,0,dt);s->waited=1;return;}
            if(s->travel){walk_frames(s,0,dt);return;}   /* a follow's straight leg waits for its ground */
            stop_walk(s);s->state=S_CHOOSE;return;        /* a walk to a random spot near the start: back to its roll */
        }
    }
    before=aw_sv_move_calls;VectorCopy(s->e->v.origin,from);
    if(steplog)log_start_solid(s);
    searches=aw_stuck_searches;tests=aw_stuck_tests;
    stepped=AW_ActorStep(s->e,move,host_frametime>0?host_frametime:dt);   /* the velocity is moved over one frame */
    if(aw_stuck_searches!=searches){
        s->unsticks+=(unsigned short)(aw_stuck_searches-searches);st.unsticks+=aw_stuck_searches-searches;
        st.unstick_tests+=aw_stuck_tests-tests;
        /* the step started in solid and failed: AW_ActorStep put the walker back inside. Settle it once on the clear
         * spot the search finds (a unit aside or a few up at most: SV_CheckStuck), so the next step starts clear. */
        if(!stepped && settle_on){
            tests=aw_stuck_tests;
            if(AW_ActorSettle(s->e))st.settled++;   /* a clear spot found: the walker stands there now */
            st.settles++;st.unstick_tests+=aw_stuck_tests-tests;
        }
    }
    {
    int slid=0;
    if(stepped){
        /* WALK-CYCLES-57: the walk plays by the distance the step covered (a step cut by a wall or the waypoint plays
         * that much of the cycle), so the feet do not slide; the phase is AW_AnimAdvance's speed over the own speed */
        float gone=(float)sqrt((s->e->v.origin[0]-from[0])*(s->e->v.origin[0]-from[0])+(s->e->v.origin[1]-from[1])*(s->e->v.origin[1]-from[1]));
        st.steps++;walk_frames(s,dt>0 && gone>0 && gone<speed*dt*2?gone/dt:speed,dt);
        /* GUARD-STUCK-FACING-WALL-70, the original's obstacle check (aw_ambient.h AW_AmbientSameSpot): a Wander step
         * that took the walker closer to its waypoint by less than half the step (along a wall it walks into) counts
         * as a step that did not move; distances in 3D to where it stands at the waypoint (the route's height, as the
         * walk without the collision takes it), so a ramp's rise is progress. A travel keeps its own rule. */
        if(progress_on && !s->travel){
            /* a spot near the start has no height of its own: in the plane */
            float wz=tz+(kind==AW_AMBIENT_GRID?s->route_dz:kind==AW_AMBIENT_PARTWAY?s->route_dz*.5f:0);
            float ax=target[0]-from[0],ay=target[1]-from[1],az=s->manual_walk?0:wz-from[2],
                  bx=target[0]-s->e->v.origin[0],by=target[1]-s->e->v.origin[1],bz=s->manual_walk?0:wz-s->e->v.origin[2];
            slid=AW_AmbientSameSpot((float)sqrt(ax*ax+ay*ay+az*az),(float)sqrt(bx*bx+by*by+bz*bz),step);
        }
        if(slid)st.slides++;else if(!wander)s->stuck=0;
    }
    else if(steplog)log_failed_step(s,move);
    if(s->travel==1){if(!stepped)walk_frames(s,0,dt);}   /* v0.0.76: a travel's blocked step is its obstacle check's */
    else if(wander){
        /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75: a blocked walk to a spot near the start presses on until its obstacle
         * check side-steps (1.5 s at the same spot), then ends at the roll after it (react) or at its tenth think of
         * side-stepping (evadeObstacles 624-634: counted only while it evades); before, ten failed steps ended it */
        if(!stepped)walk_frames(s,0,dt);
        if(s->obstacle.state==AW_OBSTACLE_EVADE && ++s->stuck>=STUCK_STEPS){
            st.stuck++;st.near_evaded++;end_near_walk(s,"stopped by an obstacle");}
    }
    else if(!stepped || slid){
        /* countBeforeReset; a Wander walker with a door ahead takes another destination (WANDER-DOOR-RULE-66) */
        if(++s->stuck>=STUCK_STEPS){st.stuck++;st.slide_stops+=(unsigned long)slid;if(!stuck_by_door(s)){stop_walk(s);s->state=S_CHOOSE;}}
        else if(!stepped)walk_frames(s,0,dt);
    }
    }
    st.traces+=aw_sv_move_calls-before;
}
static void think(slot_t *s,float dt) {
    edict_t *e=s->e;int fighting;
    ground_back(s);                                          /* CHIM-COLLISION-WALKS-67: back on held ground */
    fighting=AW_CombatSlotState(e,NULL);
    if(fighting){                                            /* combat owns it (it restores the model when done) */
        if(!s->fighting)atrace_note(s,fighting==2?"held: dead (a fight's body or placed dead), its package stays as it was":
                                               "held: a fight owns it, its package waits");
        s->fighting=1;s->mover=0;return;}
    if(s->fighting){s->fighting=0;s->state=S_CHOOSE;s->at=-1;s->manual_walk=0;set_field(e,"aw_moving",0);
                    if(s->travel==1){   /* a travel goes on after the fight, straight to its target */
                        s->manual_goal[0]=s->travel_to[0];s->manual_goal[1]=s->travel_to[1];s->manual_walk=1;begin_walk(s);
                        AW_AmbientObstacleStart(&s->obstacle);   /* its obstacle check from where the fight left it */
                        return;}
                    if(s->travel==2){s->state=S_OFF;return;}
                    if(!near_allowed(s)){rejoin(s);}
                    return;}
    AW_SPIKE_STAGE(AW_SP_AMBAGGRO,aggro(s));    /* a finished package does not end the engage check (OpenMW) */
    if(AW_CombatSlotState(e,NULL)){atrace_note(s,"held: a fight owns it, its package waits");s->fighting=1;s->mover=0;return;}
    if(paralysis_holds(s))return;               /* ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76: no package, no step */
    /* ACTOR-PACKAGES-NOT-HELD-66: its record's list goes on (a waiting package tried again, an ended one followed by the
     * next; seq_step) */
    if(s->seq_n && seq_step(s))return;
    if(s->travel==3 || s->travel==4){follow_think(s,dt);return;}
    if(s->travel==5){escort_think(s,dt);return;}
    if(s->state==S_OFF || s->standing)return;
    /* a greeting pauses the package (aiwander.cpp: the greeting interrupts wandering) */
    if(field(e,"aw_face_until",0)>sv.time){
        if(!s->greeting){atrace_greeting(s,field(e,"aw_face_until",0)-(float)sv.time);s->greeting=1;if(s->state==S_WALK)set_field(e,"aw_moving",0);if(s->state==S_IDLE){s->state=S_CHOOSE;set_field(e,"aw_moving",0);}}
        return;
    }
    if(s->greeting){atrace_greeting(s,0);s->greeting=0;if(s->state==S_WALK)set_field(e,"aw_moving",1);}
    s->t+=dt;
    if(sv.time>=s->react_at){
        int m;
        s->react_at=(float)sv.time+REACTION;
        minutes_now(&m);
        if(s->remain>0 && m!=s->minutes){
            int delta=m-s->minutes;if(delta<0)delta+=1440;
            s->remain-=delta/60.0f;s->minutes=m;
            if(s->remain<=0){
                aw_ambient_row_t r;
                /* ACTOR-PACKAGES-NOT-HELD-66: a Wander of its record's list ended: the next package of the list */
                if(s->seq_n){stop_walk(s);s->state=S_OFF;seq_next(s);return;}
                /* repeat: again, for its own duration (a script's: the one it gave; aiwander.cpp mDuration) */
                if(s->repeat){if(s->scripted)s->remain=s->wander_hours;else if(find_actor(e,&r))s->remain=r.duration;}
                else{stop_walk(s);s->state=S_OFF;AW_MwvmStateChanged();return;}   /* done: it stands; scripts wake */
            }
        }
        react(s);
    }
    switch(s->state){
    case S_CHOOSE:AW_SPIKE_STAGE(AW_SP_AMBCHOOSE,choose(s));break;
    case S_IDLE:
        if(idle_over(s)){if(!s->were_idle)e->v.frame=(float)s->skel_first;s->were_idle=0;set_field(e,"aw_moving",0);s->state=S_CHOOSE;}
        else if(sv.time>=s->check_at){
            /* aiwander.cpp onIdleStatePerFrameActions: a wanderer on its routes that faces a door within 1.6 x the
             * activation distance (WANDER-DOOR-RULE-66), or is far from every allowed destination, walks on */
            int door=0;
            s->check_at=(float)sv.time+IDLE_CHECK;
            if(AW_AmbientIdleCheck(&s->pkg) &&
               ((door=door_ahead(s,DOOR_IDLE_SCALE*AW_ActivateDistance())) || !near_allowed(s))){
                if(door)st.door_idles++;
                set_field(e,"aw_moving",0);rejoin(s);
            }
        }
        break;
    case S_WALK:AW_SPIKE_STAGE(AW_SP_AMBWALK,walk(s,dt));break;
    case S_MOVE:break;   /* MoveNow with no allowed destination: its next roll decides (react) */
    }
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: "chim actors ambient trace REF [LINES] [RADIUS]" (off: REF 0 or "off"): a
 * bounded trace of one actor's package before and after each of its thinks, and of its script's runs (aw_mwvm.c
 * AW_MwvmTrace, "script" lines). An "ai" line goes out while its travel runs within RADIUS map units of the target
 * (default 64, 256 of the original's) and at every change of its travel, walk state, waypoint, straight leg, stuck count
 * or greeting pause anywhere; one equal to the last is counted. Why a frame passed it by (beyond the actor range,
 * another owner, disabled, no slot holds it) goes out once per change. LINES lines at most for each (default 2000). The
 * values: its position in map units and in the original's (the GetPos rule, AW_MwscriptGameUnits), the target, the
 * distance in the plane, half its height, the distance less the half height (OpenMW aitravel.cpp), the arrival distance,
 * the walk speed and this think's step, the ground here and at the target and how the next step moves, the greeting's
 * pause (aw_face_until, which holds the package), its hello distance and the player's distance in the plane; for a
 * travel (v0.0.76) its obstacle check instead of the stuck count: the state, the evasions in a row and the travel's
 * evasions, and the end rule (travelend). A readout only: nothing the actor or its script does changes. */
static struct {
    float ref,radius;int left;char last[520];unsigned long same;double first_same;const char *skip;
    int travel,state,at,manual,stuck,paused,valid;
} atrace;
static void atrace_out(const char *line){Con_Printf("trace %.2f %s\n",sv.time,line);}
static void atrace_emit(const char *text){
    if(atrace.left<=0)return;
    Con_Printf("trace %.2f %s\n",sv.time,text);
    if(--atrace.left<=0){Con_Printf("trace %.2f ai trace: its line budget is used up, the trace stops\n",sv.time);
                         atrace_finish();atrace.ref=0;}
}
static void atrace_same_out(void){
    char b[96];unsigned long n=atrace.same;
    if(!n)return;
    atrace.same=0;
    snprintf(b,sizeof(b),"ai from %.2f: the same again %lu time%s",atrace.first_same,n,n==1?"":"s");
    atrace_emit(b);
}
/* a line told once and kept as the last one: the same again is counted, as the think's lines */
static void atrace_line(const char *text){
    if(!strcmp(text,atrace.last)){if(!atrace.same++)atrace.first_same=sv.time;return;}
    atrace_same_out();
    snprintf(atrace.last,sizeof(atrace.last),"%s",text);
    atrace_emit(text);
}
static void atrace_note(slot_t *s,const char *text){
    char b[200];
    if(!atrace.ref || s->ref!=atrace.ref)return;
    snprintf(b,sizeof(b),"ai: %s",text);atrace_line(b);
}
static void atrace_spot(slot_t *s,const char *what,const float goal[2]){
    char b[200];float dx,dy,c[3],g[3];
    if(!atrace.ref || s->ref!=atrace.ref)return;
    dx=goal[0]-s->centre[0];dy=goal[1]-s->centre[1];
    c[0]=goal[0];c[1]=goal[1];c[2]=s->centre[2];AW_MwscriptGameUnits(c,g);
    snprintf(b,sizeof(b),"ai: near the start: %s the spot %.2f %.2f (game %.1f %.1f), %.2f from the centre, %.2f from it",
             what,goal[0],goal[1],g[0],g[1],(float)sqrt(dx*dx+dy*dy),
             (float)sqrt((goal[0]-s->e->v.origin[0])*(goal[0]-s->e->v.origin[0])+(goal[1]-s->e->v.origin[1])*(goal[1]-s->e->v.origin[1])));
    atrace_line(b);
}
static void atrace_idle(slot_t *s,const char *name,int were){
    char b[96];
    if(!atrace.ref || s->ref!=atrace.ref)return;
    snprintf(b,sizeof(b),"plays %s, a wander idle by its record's chances%s",name,were?" (the werewolf's table)":"");
    atrace_note(s,b);
}
/* a greeting holds a travel or a wander (think: aw_face_until; OpenMW aitravel.cpp and aiwander.cpp stop for it) */
static void atrace_greeting(slot_t *s,float left){
    char b[120];
    if(!atrace.ref || s->ref!=atrace.ref)return;
    if(left>0)snprintf(b,sizeof(b),"held: a greeting holds its package for %.2f s",left);
    else snprintf(b,sizeof(b),"the greeting's hold ends");
    atrace_note(s,b);
}
/* the travel's note (none: a travel started while 16 others ran) */
static travel_note_t *note_of(slot_t *s){
    travel_note_t *n;
    if(!s->note || s->note>TRAVEL_NOTES)return NULL;
    n=&notes[s->note-1];
    return n->used && n->slot==(short)(s-slots)?n:NULL;
}
/* where the actor stands against its target now (only an entity of the running world is read) */
static void note_measure(slot_t *s,travel_note_t *n){
    edict_t *e=s->e;float tx=s->travel_to[0]-e->v.origin[0],ty=s->travel_to[1]-e->v.origin[1];
    n->r.plane=(float)sqrt(tx*tx+ty*ty)/AW_MOVE_UNIT_SCALE;
    n->r.half=(e->v.maxs[2]-e->v.mins[2])*.5f/AW_MOVE_UNIT_SCALE;
    AW_MwscriptGameUnits(e->v.origin,n->r.final);
}
/* ENGINE-FLOAT-INT-STORE-CLOBBER-72: the slot's reference as an integer, returned in a register, never converted
 * straight into notes[i].r.ref: the 68040 build's float-to-integer conversion stored there used its own FPCR scratch
 * register as the note's index (tools/check_fpcr_store_clobber.py refused it in the engine build of gate 18087) */
#if defined(__GNUC__)
#define NOTE_APART __attribute__((noinline))
#else
#define NOTE_APART
#endif
static NOTE_APART unsigned long note_ref_of(float f){return (unsigned long)f;}
/* AW_AmbientTravel: a travel starts (its slot's earlier note and any note left by a slot without a travel are freed) */
static void note_start(slot_t *s){
    int i;travel_note_t *n=NULL;eval_t *v;
    for(i=0;i<TRAVEL_NOTES;i++)
        if(notes[i].used && (notes[i].slot==(short)(s-slots) || slots[notes[i].slot].travel!=1 ||
                             slots[notes[i].slot].note!=i+1))notes[i].used=0;
    s->note=0;
    for(i=0;i<TRAVEL_NOTES && !n;i++)if(!notes[i].used)n=&notes[i];
    if(!n){notes_full++;return;}
    memset(n,0,sizeof(*n));n->used=1;n->slot=(short)(s-slots);s->note=(unsigned char)(n-notes+1);
    AW_AmbientShadowStart(&n->w);n->t0=(float)sv.time;n->from[0]=s->e->v.origin[0];n->from[1]=s->e->v.origin[1];
    n->topic=-1;n->r.before=n->r.after=n->r.entry=-1;n->r.ref=note_ref_of(s->ref);n->r.stuck_steps=AW_AMBIENT_EVADE_ROUNDS;
    if((v=GetEdictFieldValue(s->e,"aw_source_id"))!=NULL && v->string)
        snprintf(n->r.id,sizeof(n->r.id),"%s",pr_strings+v->string);
    AW_MwscriptGameUnits(s->travel_to,n->r.target);
    note_measure(s,n);
}
/* aw_mwhost.c AITravel (aw_mwscript_travel_by): the script that ordered it, the dialogue result it ran in (its topic
 * and table entry) and the quest its run named before */
static void travel_by(edict_t *e,const char *script,int topic,const char *quest,long index,const char *dialogue,
                      long entry){
    slot_t *s=e && !e->free?slot_for(e):NULL;travel_note_t *n=s?note_of(s):NULL;
    if(!n)return;
    snprintf(n->r.script,sizeof(n->r.script),"%s",script?script:"");
    if(dialogue && entry>=0){snprintf(n->r.dialogue,sizeof(n->r.dialogue),"%s",dialogue);n->r.entry=entry;}
    if(quest && topic>=0){n->topic=topic;snprintf(n->r.quest,sizeof(n->r.quest),"%s",quest);n->r.before=index;}
}
/* one tick of the shadow, before the think (a fight's package runs instead of the travel, here as in OpenMW) */
static void shadow_tick(slot_t *s,float dt){
    travel_note_t *n=note_of(s);edict_t *e=s->e;float tx,ty,tz,mx,my,dist3,speed;
    if(!n || AW_CombatSlotState(e,NULL))return;
    tx=s->travel_to[0]-e->v.origin[0];ty=s->travel_to[1]-e->v.origin[1];tz=s->travel_to[2]-e->v.origin[2];
    mx=e->v.origin[0]-n->from[0];my=e->v.origin[1]-n->from[1];
    note_measure(s,n);
    dist3=(float)sqrt(tx*tx+ty*ty+tz*tz)/AW_MOVE_UNIT_SCALE;
    speed=dt>0?(float)sqrt(mx*mx+my*my)/AW_MOVE_UNIT_SCALE/dt:0;   /* our walker's own speed since the last tick */
    AW_AmbientShadowTick(&n->w,(float)sv.time-n->t0,dt,n->r.plane,dist3,n->r.half,speed,
                         (s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0,field(e,"aw_face_until",0)>sv.time);
    n->from[0]=e->v.origin[0];n->from[1]=e->v.origin[1];
}
/* the travel's record with REASON (AW_AMBIENT_NOT_ENDED: it runs on) into OUT; FINAL: counted, kept among the last
 * records, its note freed. 0 when it has no note. */
static int travel_record(slot_t *s,int reason,int final,char *out,int size){
    travel_note_t *n=note_of(s);aw_ambient_travel_record_t r;
    if(!n)return 0;
    if(s->e && slots_world==sv.worldmodel && !s->e->free)note_measure(s,n);
    r=n->r;r.reason=reason;r.stuck=s->obstacle.rounds;r.near_best=n->w.near_best;r.openmw=n->w.finished;r.openmw_at=n->w.at;
    r.greeting=n->w.greeting;r.seconds=(float)sv.time-n->t0;
    r.after=n->topic>=0 && r.before>=0?(long)AW_MwscriptQuestIndex(n->topic):-1;
    r.verdict=AW_AmbientShadowVerdict(&n->w,reason,r.plane,r.half);r.left=n->w.timer;
    if(final){
        shadow_cells[AW_AmbientShadowCell(reason,r.openmw)]++;shadow_verdicts[r.verdict]++;
        if(AW_AmbientShadowEarly(reason,r.verdict))shadow_early++;
        records[records_made++%TRAVEL_RECORDS]=r;
        n->used=0;s->note=0;
    }
    AW_AmbientTravelRecordLine(out,size,&r);
    return 1;
}
/* the trace ends: the traced actor's travel, if one runs, told as it stands (outside the line budget) */
static void atrace_finish(void){
    int i;char b[720],line[740];
    if(!atrace.ref || slots_world!=sv.worldmodel)return;
    for(i=0;i<SLOTS;i++)
        if(slots[i].e && slots[i].ref==atrace.ref && slots[i].travel==1 &&
           travel_record(&slots[i],AW_AMBIENT_NOT_ENDED,0,b,sizeof(b))){snprintf(line,sizeof(line),"ai end: %s",b);atrace_out(line);}
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a travel's, a follow's or an escort's end, counted by its reason; the traced
 * actor's "ai end" line names the reason, its distance in the plane to the target (a follow without a final point: the
 * followed actor) and the target point. Only an entity of the running world is read. */
static void package_end(slot_t *s,int reason,const char *how){
    int kind=s->travel==1?0:s->travel==5?2:s->travel>=3?1:-1;
    float to[3],g[3],dx,dy;char b[720];edict_t *t=NULL;
    if(kind<0 || reason<0 || reason>=AW_AMBIENT_ENDS)return;
    st.ends[kind][reason]++;
    if(kind==0 && travel_record(s,reason,1,b,sizeof(b))){   /* a script travel's record: its line names everything */
        if(atrace.ref && s->ref==atrace.ref){char line[sizeof(b)+16];snprintf(line,sizeof(line),"ai end: %s",b);atrace_line(line);}
        return;
    }
    if(!atrace.ref || s->ref!=atrace.ref || !s->e || slots_world!=sv.worldmodel || s->e->free)return;
    if(kind==1 && s->follow_final!=1 && s->follow_num>0 && s->follow_num<sv.num_edicts)t=EDICT_NUM(s->follow_num);
    if(t && !t->free){VectorCopy(t->v.origin,to);}else VectorCopy(s->travel_to,to);
    dx=to[0]-s->e->v.origin[0];dy=to[1]-s->e->v.origin[1];
    AW_MwscriptGameUnits(to,g);
    snprintf(b,sizeof(b),"ai end: %s %s%s%s%s, %.2f from its target in the plane, the target %.1f %.1f %.1f (game %.1f "
             "%.1f %.1f), %s %u of %d, %s",kind==0?"travel":kind==1?"follow":"escort",AW_AmbientEndName(reason),
             how?" (":"",how?how:"",how?")":"",(float)sqrt(dx*dx+dy*dy),to[0],to[1],to[2],g[0],g[1],g[2],
             kind==0?"evasions in a row":"stuck",kind==0?(unsigned)s->obstacle.rounds:(unsigned)s->stuck,
             kind==0?AW_AMBIENT_EVADE_ROUNDS:STUCK_STEPS,s->manual_walk?"straight":"on routes");
    atrace_line(b);
}
static void atrace_skip(const char *why){
    char b[160];
    if(!atrace.ref || why==atrace.skip)return;
    atrace.skip=why;
    if(!why)return;
    atrace_same_out();
    snprintf(b,sizeof(b),"ai: passed by, %s",why);atrace_emit(b);
}
static void atrace_think(slot_t *s,const char *when,float dt){
    char b[520],stuck[120];edict_t *p=sv_player;
    float tx,ty,plane,half,g[3],pause,speed,px=0,py=0;int here,there,mode,paused,changed,count,key;
    if(!atrace.ref || s->ref!=atrace.ref)return;
    atrace.skip=NULL;
    tx=s->travel_to[0]-s->e->v.origin[0];ty=s->travel_to[1]-s->e->v.origin[1];
    plane=(float)sqrt(tx*tx+ty*ty);half=(s->e->v.maxs[2]-s->e->v.mins[2])*.5f;
    pause=field(s->e,"aw_face_until",0)-(float)sv.time;paused=pause>0;
    count=s->travel==1?s->obstacle.state*256+s->obstacle.rounds:s->stuck;   /* a travel: its obstacle check */
    if(s->manual_walk && !s->travel)count=s->obstacle.state*256+s->stuck;  /* a walk to a spot near the start: both */
    key=s->state==S_MOVE?S_CHOOSE:s->state;   /* MoveNow and the choice it waits on are one state to the trace */
    changed=!atrace.valid || atrace.travel!=s->travel || atrace.state!=key || atrace.at!=s->at ||
            atrace.manual!=s->manual_walk || atrace.stuck!=count || atrace.paused!=paused;
    if(!changed && !(s->travel==1 && plane<=atrace.radius))return;
    atrace.valid=1;atrace.travel=s->travel;atrace.state=key;atrace.at=s->at;atrace.manual=s->manual_walk;
    atrace.stuck=count;atrace.paused=paused;
    speed=walk_speed(s);
    here=ground_at(s->e->v.origin);there=ground_at(s->travel_to);
    mode=AW_AmbientGroundMove(here,there,!s->manual_walk && s->at>=0,offground_on);
    AW_MwscriptGameUnits(s->e->v.origin,g);
    if(p){px=p->v.origin[0]-s->e->v.origin[0];py=p->v.origin[1]-s->e->v.origin[1];}
    if(s->travel==1)
        snprintf(stuck,sizeof(stuck),"obstacle %s, %u evasions in a row of %u in all (%s)",
                 AW_AmbientObstacleName(s->obstacle.state),(unsigned)s->obstacle.rounds,(unsigned)s->obstacle.evasions,
                 travelend_openmw?"travelend openmw: no give-up":"travelend old: gives up after 7");
    else if(s->manual_walk && !s->travel)
        snprintf(stuck,sizeof(stuck),"obstacle %s, stuck %u of %d (counted while it side-steps)",
                 AW_AmbientObstacleName(s->obstacle.state),(unsigned)s->stuck,STUCK_STEPS);
    else snprintf(stuck,sizeof(stuck),"stuck %u of %d",(unsigned)s->stuck,STUCK_STEPS);
    snprintf(b,sizeof(b),"travel %d state %d at %d goal %u %s %s; at %.1f %.1f %.1f (game %.1f %.1f %.1f); "
             "target %.1f %.1f %.1f: plane %.2f, half height %.2f, less it %.2f, arrival %.0f; speed %.1f step %.2f; "
             "ground %d at the target %d move %s; greeting pause %.2f s, hello distance %.0f, the player %.1f away",
             s->travel,s->state,s->at,(unsigned)s->goal,s->manual_walk?"straight":"routes",stuck,
             s->e->v.origin[0],s->e->v.origin[1],s->e->v.origin[2],g[0],g[1],g[2],s->travel_to[0],s->travel_to[1],
             s->travel_to[2],plane,half,plane-half,s->travel==1 && s->manual_walk?AW_AMBIENT_TRAVEL_ARRIVE:ARRIVE,speed,
             speed*dt,here,there,
             mode==AW_AMBIENT_MOVE_STEP?"step":mode==AW_AMBIENT_MOVE_ROUTE?"route":"wait",paused?pause:0.0f,
             field(s->e,"aw_hello_distance",0),(float)sqrt(px*px+py*py));
    if(!strcmp(b,atrace.last)){if(!atrace.same++)atrace.first_same=sv.time;return;}
    atrace_same_out();
    memcpy(atrace.last,b,sizeof(atrace.last));
    {char line[560];snprintf(line,sizeof(line),"ai %s dt %.3f: %s",when,dt,b);atrace_emit(line);}
}
void AW_AmbientPhysics(void) {
    edict_t *p;int i,m,traced=0;float interval;double t0;
    if(!ambient_on || !(p=player()))return;
    st.elapsed+=host_frametime;                   /* the per-second counters (status) */
    if(slots_world!=sv.worldmodel)reset_all();
    m=mode_now();
    amb_mode=m>0;
    if(!m && !load())return;                     /* the island-wide file (aw_ambient_areas 0, or no place) */
    /* m < 0: the new place's tables come next frame; no scan (no file search) meanwhile */
    if(m>=0 && sv.time>=scan_at){
        if(!m && ambient_areas_cvar.value && amb_tried>0)ast.fallbacks++;
        scan_at=(float)sv.time+1.0f;AW_SPIKE_STAGE(AW_SP_AMBSCAN,{scan(p);if(npend)apply_saved_packages(p);});}
    interval=think_interval;
    t0=Sys_FloatTime();
    for(i=0;i<SLOTS;i++){
        slot_t *s=&slots[i];vec3_t d;float dt;
        if(!s->e)continue;
        if(s->e->free || s->ref!=field(s->e,"aw_ref",0)){
            if(atrace.ref && s->ref==atrace.ref)atrace_skip("its slot released (its entity freed or its reference changed)");
            release(s,0);continue;}
        if(atrace.ref && s->ref==atrace.ref)traced=1;
        if(sv.time<s->next_think)continue;
        dt=(float)(sv.time-s->last_think);s->last_think=(float)sv.time;s->next_think=(float)sv.time+interval;
        VectorSubtract(s->e->v.origin,p->v.origin,d);
        if(DotProduct(d,d)>ACTOR_RANGE*ACTOR_RANGE){   /* OpenMW: no actor is processed beyond this range */
            if(atrace.ref && s->ref==atrace.ref){atrace_skip("beyond the actor range");}continue;}
        /* combat first (it stops the actor's think while it fights); then anyone else holding the think (the
         * companion, the animation stage) owns the actor */
        if(!AW_CombatSlotState(s->e,NULL) && !s->fighting &&
           (AW_CompanionEdict(s->e) || s->e->v.nextthink<=0 || field(s->e,"aw_story_hidden",0))){
            if(atrace.ref && s->ref==atrace.ref)atrace_skip("another owner holds it (a companion, no think, hidden)");
            continue;}
        /* PLAZA-FABRICANTS-LIVE-AT-START-67: a script's Disable takes the actor out of the world (OpenMW World::disable:
         * out of the scene, its packages not run): no aggro check, no wander, no idle while disabled; it goes on where
         * it stood when a script enables it (the Plaza's fabricants, fab_attack_1 / fab_attack_2, until FabAttack is 1) */
        if(!AW_CombatSlotState(s->e,NULL) && s->ref>=1 && s->ref<=16777215.0f && AW_ObjectDisabled((unsigned int)s->ref)){
            if(atrace.ref && s->ref==atrace.ref){atrace_skip("disabled");}st.disabled++;continue;}
        if(dt>.5f)dt=.5f;
        if(s->travel==1)shadow_tick(s,dt);   /* OpenMW's end rule on this walk (diagnostics only) */
        {double a0;atrace_think(s,"before",dt);AW_SPIKE_BEGIN(a0);st.thinks++;think(s,dt);atrace_think(s,"after",dt);
         if(aw_spike_on && a0>0)AW_SpikeEnt(s->num,Sys_FloatTime()-a0);}   /* the slowest actor named on the spike line */
    }
    if(atrace.ref && !traced)atrace_skip("no slot holds it");
    t0=Sys_FloatTime()-t0;st.seconds+=t0;if(t0>st.worst)st.worst=t0;
}

/* ---- AITravel (v0.0.57, MWSCRIPT-MORE-57; rules from OpenMW 0.51 apps/openmw/mwmechanics/aitravel.cpp, written
 * independently) ----
 * A travel goes only to a point within 7168 original units (isWithinMaxRange); farther, the package does not run.
 * The actor walks its compiled routes from the point nearest it to the destination nearest the target, then straight
 * to the target; it never crosses a door (the routes are one cell's or one room's). Arrival (v0.0.76, OpenMW's
 * PathFinder::update): strictly within 32 original units of the target (AW_AMBIENT_TRAVEL_ARRIVE; before, the walk's
 * arrival distance, 64), in the plane for a walker, in 3D for a flyer or a swimmer; standing near the target for 2 s ends
 * it too (AW_AmbientTravelNear, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74). A blocked walker side-steps as OpenMW's
 * obstacle check does (AW_AmbientObstacleUpdate); by the old end rule (travelend old, the default) it gives up after the
 * evasion's rounds (STUCK, GROUND), by travelend openmw never (before v0.0.76: ten steps that did not move, a flyer at its
 * first blocked step). Done is reported to GetAIPackageDone; the actor then stands. The pure planning is
 * AW_AmbientTravelPlan (above). */
static void travel_end(slot_t *s,int cause) {
    float dx=s->travel_to[0]-s->e->v.origin[0],dy=s->travel_to[1]-s->e->v.origin[1],dz=s->travel_to[2]-s->e->v.origin[2];
    int flyer=(s->flags&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER))!=0;
    int why=AW_AmbientTravelEnd(cause,s->manual_walk,dx*dx+dy*dy+(flyer?dz*dz:0),AW_AMBIENT_TRAVEL_ARRIVE);
    if(why==AW_AMBIENT_GO_ON){
        /* the routes brought it to the destination nearest the target: the last leg is straight */
        s->manual_goal[0]=s->travel_to[0];s->manual_goal[1]=s->travel_to[1];s->manual_walk=1;s->stuck=0;
        return;
    }
    package_end(s,why,NULL);                    /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: how it ended */
    stop_walk(s);s->travel=2;s->ended=0;s->state=S_OFF;s->manual_walk=0;st.travels_done++;
    AW_MwvmStateChanged();                      /* GetAIPackageDone changes */
}
/* ---- AIFollow (v0.0.57; rules from OpenMW 0.51 apps/openmw/mwmechanics/aifollow.cpp, written independently) ----
 * The follow distance is 64 original units plus the target's half width plus twice the actor's (16 engine units +
 * the hulls); the package becomes active only once the target is within that distance + 384 original units and in
 * sight, eye to eye (checked every 0.5 s; eye_level below, FOLLOW-START-SIGHT-FROM-FEET-74: from the follower's soles
 * to the target's origin before v0.0.74); then the actor walks straight toward the target when it is farther than the
 * distance (30 original units of hysteresis between moving and stopping) and stands facing it when near. A duration
 * (game hours) ends it, and so does reaching the final point when one is given (AIFollowCell, v0.0.62: only in the room
 * it names; a cell that is no room: never, as OpenMW). Since v0.0.62 the player's followers within 800 original units go
 * through a door, a travel or a region map's load with the player (AW_AmbientFollowersOf; OpenMW actionteleport.cpp
 * getFollowers); within one map they are never warped. Every distance here is feet to feet, as OpenMW's positions
 * (v0.0.76; the player's origin is its box's middle), and the follower runs beyond 450 original units and walks again
 * under 325, as aifollow.cpp sets its run flag (v0.0.76; before, it ran beyond twice its distance, about 300).
 * FOLLOW-DONE-READS-AS-TRAVEL-74: an ended follow or escort reads as itself with its done (3 or 2, done 1), no longer as
 * a finished travel (1): the scripts that nest GetAIPackageDone inside GetCurrentAIPackage == 3 (fourteen followers of
 * the base game: Hides-His-Foot, Huleeya, Falura Llervu, Sinnammu Mirpal and ten more) now see their follow's end.
 * OpenMW 0.51 aisequence.cpp execute records the running package's type before it runs (mLastAiPackage, read by
 * aiextensions.cpp OpGetCurrentAIPackage) and sets mDone when it returns true; the type reads as None only at the next
 * execute with an empty stack. Here the ended kind stays with its done until the next package, as a finished travel's
 * 1 always has. And a target that is not here (its edict gone, or disabled) is waited for: OpenMW aifollow.cpp execute
 * returns false then ("Target is not here right now, wait for it to return"), the follow neither ends nor counts its
 * duration; it ended here, so its script took the follow for finished in the wrong place.
 * NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: every end names its REASON (aw_ambient.h AW_AMBIENT_END_*; HOW a few words
 * more for the trace), counted and told on the traced actor's "ai end" line (package_end). */
static void follow_done(slot_t *s,int reason,const char *how) {
    package_end(s,reason,how);                       /* reads the kind from s->travel: before it changes */
    s->ended=(unsigned char)(s->travel==5?2:3);      /* the package that ended: an escort (5) or a follow (3, 4) */
    stop_walk(s);s->travel=2;s->state=S_OFF;st.follows_done++;AW_MwvmStateChanged();
}
/* the followed or escorted actor is not here: its edict is gone, or it is disabled (OpenMW: no target, a count of 0,
 * not enabled) */
static int target_absent(const edict_t *t) {
    float ref;
    if(!t || t->free)return 1;
    ref=field((edict_t *)t,"aw_ref",0);
    return ref>=1 && ref<=16777215.0f && AW_ObjectDisabled((unsigned int)ref);
}
/* FOLLOW-START-SIGHT-FROM-FEET-74: E's eye level as the original's line of sight between two actors takes it (OpenMW
 * 0.53 mwphysics/mtphysics.cpp hasLineOfSight 754-772, through worldimp.cpp getLOS and physicssystem.cpp
 * getLineOfSight: the collision box's centre plus 0.9 of its half height, for both actors): the middle of E's box plus
 * 0.9 of its half height, wherever its origin stands in that box. A person's box runs from its soles to 33.25 map units
 * (world.qc aw_npc_floor: the origin at the soles, no view offset), the player's from 16.625 below its origin to 16.625
 * above (PutClientInServer): 31.59 map units over the feet for both, as the original's person box gives it (the
 * "Bounding Box" of base_anim.nif: centre 66.5 and half height 66.5 game units). The follow's start tested from the
 * follower's origin plus its view offset, its soles, to the target's origin, so a counter or a low step between them
 * kept a follow from starting that the original starts. CREATURE-SCALE-NOT-HELD-66 (v0.0.76): a creature's collision
 * box is its own model's, scaled by its reference's scale times its record's (OpenMW actor.cpp updateScaleUnsafe
 * 250-262, creature.cpp adjustScale 850-854): its own box (aw_actor_clip.c, at that drawn scale) when it has one. */
static void eye_level(const edict_t *e,vec3_t out) {
    float lo[3],hi[3],half;
    if(!AW_CreatureOwnBox(e,lo,hi)){lo[2]=e->v.mins[2];hi[2]=e->v.maxs[2];}
    half=(hi[2]-lo[2])*.5f;
    VectorCopy(e->v.origin,out);out[2]+=lo[2]+half+0.9f*half;
}
static void follow_think(slot_t *s,float dt) {
    edict_t *t=s->follow_num>0 && s->follow_num<sv.num_edicts?EDICT_NUM(s->follow_num):NULL,*e=s->e;
    vec3_t d;float fd,th,dist2;
    if(target_absent(t)){
        /* it waits where it stands; its duration does not run meanwhile (aifollow.cpp returns before it counts): a
         * hold, told on the trace as a fight's (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74), never an end */
        atrace_note(s,"held: the followed actor is not here, its follow waits");
        if(s->state==S_WALK)stop_walk(s);
        s->state=S_CHOOSE;s->follow_moving=0;minutes_now(&s->follow_minutes);
        return;
    }
    VectorSubtract(t->v.origin,e->v.origin,d);d[2]+=t->v.mins[2]-e->v.mins[2];dist2=DotProduct(d,d);
    /* FOLLOWER-FALLS-BEHIND-ON-WALK-74: feet to feet, as OpenMW's positions (aifollow.cpp 120-122; an actor's position
     * is at its feet, the player's origin here is its box's middle: before v0.0.76 the follower stood 16.6 units short of
     * its distance on the player's floor, FOLLOW-DISTANCE-FROM-PLAYER-MIDDLE-74) */
    fd=16.0f+t->v.maxs[0]+2*e->v.maxs[0];
    if(s->travel==3){
        if(sv.time<s->follow_check)return;
        s->follow_check=(float)sv.time+0.5f;
        if(dist2<(fd+96)*(fd+96)){
            /* in sight eye to eye, the world only (doors included, actors not), as getLOS (eye_level above) */
            vec3_t from,to;trace_t tr;
            eye_level(e,from);eye_level(t,to);
            tr=SV_Move(from,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,e);
            if(tr.fraction>=1 && !tr.startsolid && !tr.allsolid){s->travel=4;st.follows_started++;}
            else st.follow_unseen++;
        }
        if(s->travel==3)return;
    }
    if(s->follow_hours>0){
        int m;minutes_now(&m);
        if(m!=s->follow_minutes){int delta=m-s->follow_minutes;if(delta<0)delta+=1440;s->follow_hours-=delta/60.0f;s->follow_minutes=m;}
        if(s->follow_hours<=0){follow_done(s,AW_AMBIENT_END_DURATION,NULL);return;}
    }
    if(s->follow_final==1){
        float fx=s->travel_to[0]-e->v.origin[0],fy=s->travel_to[1]-e->v.origin[1],fz=s->travel_to[2]-e->v.origin[2];
        if(AW_AmbientFollowDone(s->follow_place,s->follow_place?AW_ActorsRoom():0,fx*fx+fy*fy+fz*fz,fd)){follow_done(s,AW_AMBIENT_END_ARRIVED,NULL);return;}
    }
    th=s->follow_moving?fd-7.5f:fd+7.5f;
    if(dist2<=th*th){
        if(s->state==S_WALK)stop_walk(s);
        s->state=S_CHOOSE;s->follow_moving=0;
        e->v.angles[1]=(float)(atan2(d[1],d[0])*180.0/M_PI)-90;   /* a converted character faces its local +Y */
        return;
    }
    s->manual_goal[0]=t->v.origin[0];s->manual_goal[1]=t->v.origin[1];s->manual_walk=1;
    if(s->state!=S_WALK)begin_walk(s);
    s->follow_moving=1;
    {
        /* ESCORT-FOLLOW-63: the companion's follow think moves it (its path search, stuck detectors and response;
         * OpenMW's follow distance; no placement near the target inside a cell, no speed matching; OpenMW's run and
         * walk, aifollow.cpp 217-228: it runs beyond 450 original units and walks again under 325, v0.0.76) */
        aw_follow_t *f=follower_of(s);
        if(f){
            aw_follow_rules_t r;float at[3];
            r.distance=(int)fd;r.kind=AW_ACTOR_FOLLOWER;r.mimic=AW_FOLLOW_SPEED_AIFOLLOW;r.place=0;r.name="Follower";
            at[0]=t->v.origin[0];at[1]=t->v.origin[1];at[2]=t->v.origin[2]+t->v.mins[2];
            aw_ambient_follow_think(f,e,t,at,&r,dt);st.steps++;
            return;
        }
    }
    walk(s,dt);
}
int AW_AmbientFollow(edict_t *e,edict_t *target,float hours,const float *final) {
    slot_t *s;aw_ambient_row_t r;
    if(!e || e->free || !is_actor(e) || !target || target->free || target==e)return 0;
    if(!(s=slot_for(e)) && !(s=start(e,ready_now() && find_actor(e,&r)?&r:NULL)))return 0;
    if(!s->can_walk)return 0;
    seq_cancel(s);                                   /* ACTOR-PACKAGES-NOT-HELD-66: a script's follow ends the list */
    if(s->state==S_WALK)stop_walk(s);
    if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"replaced by a follow");
    s->travel=3;s->ended=0;s->scripted=0;s->follow_num=(short)NUM_FOR_EDICT(target);s->follow_hours=hours>0?hours:0;minutes_now(&s->follow_minutes);
    s->follow_check=0;s->follow_moving=0;s->remain=0;s->repeat=0;s->state=S_CHOOSE;
    s->follow_final=(unsigned char)(final && (final[0]!=0 || final[1]!=0 || final[2]!=0));
    if(s->follow_final)VectorCopy(final,s->travel_to);
    /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: OpenMW 0.51 aifollow.cpp execute (174-190) ends a follow without a cell at its
     * final point only with the actor in an exterior cell. In a room or a Mournhold district the point ends nothing; it
     * is kept in the original's units (final 2) for the exterior a door may take the follower to (Dandsa out of
     * Abernanit, Ragash out of Arvs-Drelen: their scripts wait for this end) */
    if(s->follow_final && !AW_AmbientMapExterior(sv.name)){AW_MwscriptGameUnits(final,s->travel_to);s->follow_final=2;}
    s->follow_place=0;s->escort_max=0;
    s->follower=0;                                   /* a fresh follow state at the first think (ESCORT-FOLLOW-63) */
    st.follows++;AW_MwvmStateChanged();
    return 1;
}
/* ---- Command Creature and Command Humanoid (SPELL-EFFECTS-57; rules from OpenMW 0.53 mwmechanics/aifollow.cpp 65-78,
 * aisequence.cpp stack 386-406, actors.cpp isCommanded and adjustCommandedActor 70-105, spelleffects.cpp
 * removeMagicEffect 1007-1018, read, not copied) ----
 * A Command that holds (aw_cast.h AW_CastCommandRule) makes its target follow its caster with no duration and no final
 * point, a follow that starts as every follow does (its caster near and in sight); unlike a script's AIFollow it cancels no package: the target's own package (its
 * Wander, a script's travel, follow or escort, its record's list and its place in it) waits under the command and goes
 * on when the command no longer holds: no Command of its kind on it whose magnitude reaches its level any more (the
 * host's aw_ambient_commander, asked once a second at the scan; OpenMW asks at every actor update), whatever ended it
 * (its time, a Dispel, a load). A package another gives it meanwhile (a script's) takes the command's place, as a
 * script's AiFollow cancels a commanded one; then nothing waits under it to come back. A second caster's Command over a
 * held one makes it follow the second, its own package still the one kept. The commander is never one it fights by its
 * Fight (aggro: the player's followers), and its fight stops as the command starts (the host: AW_CombatActorEnd).
 * Declared in aw_mwhost.c, not in aw_ambient.h (the builder's tools read that header). Not done: the commanded one's
 * allies stop fighting the commander's side and the other way round (aisequence.cpp 394-404). */
#define COMMANDS 8
typedef struct {
    short num,by;                       /* the commanded edict's number and its commander's; num 0: a free entry */
    float ref;                          /* the commanded one's reference (an edict number used again is not it) */
    unsigned char lapsed;               /* another package took the command's place: nothing to give back */
    /* the package under the command */
    unsigned char travel,ended,scripted,state,standing,follow_final,seq_n,seq_at,seq_hold;
    unsigned short seq_first;unsigned long seq_gone;short follow_num;
    float follow_hours,remain,travel_to[3],escort_max;long follow_place;
} command_t;
static command_t commands[COMMANDS];
static unsigned long commands_started,commands_ended,commands_lapsed,commands_full;
edict_t *(*aw_ambient_commander)(edict_t *e);
int AW_AmbientCommandStart(edict_t *e,edict_t *by);
edict_t *AW_AmbientCommandedBy(edict_t *e);
void AW_AmbientCommandCounts(unsigned long out[4]);
static command_t *command_of(edict_t *e) {
    int i,n;float ref;
    if(!e || e->free)return NULL;
    n=NUM_FOR_EDICT(e);ref=field(e,"aw_ref",0);
    for(i=0;i<COMMANDS;i++)if(commands[i].num==n && commands[i].ref==ref)return &commands[i];
    return NULL;
}
/* S follows its commander as the command made it (not replaced since) */
static int command_runs(const slot_t *s,const command_t *c) {
    return !c->lapsed && (s->travel==3 || s->travel==4) && s->follow_num==c->by;
}
/* the package under the command onto S (its fields only: where it stands and its walk are S's own) */
static void command_package(slot_t *s,const command_t *c) {
    s->travel=c->travel;s->ended=c->ended;s->scripted=c->scripted;s->standing=c->standing;s->follow_final=c->follow_final;
    s->seq_n=c->seq_n;s->seq_at=c->seq_at;s->seq_hold=c->seq_hold;s->seq_first=c->seq_first;s->seq_gone=c->seq_gone;
    s->follow_num=c->follow_num;s->follow_hours=c->follow_hours;s->remain=c->remain;VectorCopy(c->travel_to,s->travel_to);
    s->escort_max=c->escort_max;s->follow_place=c->follow_place;
}
int AW_AmbientCommandStart(edict_t *e,edict_t *by) {
    slot_t *s;aw_ambient_row_t r;command_t *c;int i;
    if(!e || e->free || !is_actor(e) || !by || by->free || by==e)return 0;
    if((c=command_of(e))!=NULL){
        if(c->by==NUM_FOR_EDICT(by))return 1;       /* held by it already (or its command gave way: so it stays) */
        if((s=slot_for(e))!=NULL && command_runs(s,c)){
            c->by=(short)NUM_FOR_EDICT(by);s->follow_num=c->by;s->travel=3;s->follow_check=0;s->follow_moving=0;
            if(s->state==S_WALK)stop_walk(s);
            s->state=S_CHOOSE;commands_started++;AW_MwvmStateChanged();
            return 1;
        }
        memset(c,0,sizeof(*c));                     /* the old one gave way: this is a new command */
    }
    if(!(s=slot_for(e)) && !(s=start(e,ready_now() && find_actor(e,&r)?&r:NULL)))return 0;
    if(!s->can_walk)return 0;
    for(i=0;i<COMMANDS && commands[i].num;i++);
    if(i==COMMANDS){commands_full++;return 0;}
    c=&commands[i];
    c->num=(short)NUM_FOR_EDICT(e);c->by=(short)NUM_FOR_EDICT(by);c->ref=field(e,"aw_ref",0);c->lapsed=0;
    c->travel=s->travel;c->ended=s->ended;c->scripted=s->scripted;c->state=s->state;c->standing=s->standing;
    c->follow_final=s->follow_final;c->seq_n=s->seq_n;c->seq_at=s->seq_at;c->seq_hold=s->seq_hold;
    c->seq_first=s->seq_first;c->seq_gone=s->seq_gone;c->follow_num=s->follow_num;c->follow_hours=s->follow_hours;
    c->remain=s->remain;VectorCopy(s->travel_to,c->travel_to);c->escort_max=s->escort_max;c->follow_place=s->follow_place;
    if(s->state==S_WALK)stop_walk(s);
    /* a follow not started yet (travel 3, aifollow.cpp 73 mActive false): it starts with its caster near and in sight */
    s->travel=3;s->ended=0;s->follow_num=c->by;s->follow_hours=0;minutes_now(&s->follow_minutes);s->follow_check=0;
    s->follow_moving=0;s->follow_final=0;s->follow_place=0;s->escort_max=0;s->seq_hold=0;s->standing=0;s->state=S_CHOOSE;
    s->follower=0;                                   /* a fresh follow state at the first think (ESCORT-FOLLOW-63) */
    commands_started++;AW_MwvmStateChanged();
    atrace_note(s,"commanded: it follows its commander, its own package waits under the command");
    return 1;
}
/* the command C ends: the package under it goes on, from where the actor stands now */
static void command_end(command_t *c) {
    edict_t *e=c->num>0 && c->num<sv.num_edicts?EDICT_NUM(c->num):NULL;slot_t *s=e && !e->free?slot_for(e):NULL;
    if(s && command_runs(s,c)){
        if(s->state==S_WALK)stop_walk(s);
        command_package(s,c);
        s->follower=0;s->follow_check=0;s->follow_moving=0;s->at=-1;s->manual_walk=0;
        minutes_now(&s->minutes);minutes_now(&s->follow_minutes);   /* its hours did not run under the command */
        if(!s->travel && s->pkg.blob)
            AW_AmbientCurrent(&s->pkg,(int)(e->v.origin[0]-s->home[0]),(int)(e->v.origin[1]-s->home[1]),
                              (int)(e->v.origin[2]-s->home[2]));
        s->state=c->state==S_OFF?S_OFF:S_CHOOSE;
        if(s->travel==1){   /* a travel goes on to its target, as after a fight */
            s->manual_goal[0]=s->travel_to[0];s->manual_goal[1]=s->travel_to[1];s->manual_walk=1;begin_walk(s);
        }
        atrace_note(s,"the command ended: its own package goes on");
        AW_MwvmStateChanged();
    }
    commands_ended++;memset(c,0,sizeof(*c));
}
/* once a second (the scan): each command that no longer holds ends (adjustCommandedActor) */
static void commands_check(void) {
    int i;
    for(i=0;i<COMMANDS;i++){
        command_t *c=&commands[i];edict_t *e,*by;slot_t *s;
        if(!c->num)continue;
        e=c->num<sv.num_edicts?EDICT_NUM(c->num):NULL;
        if(!e || e->free || field(e,"aw_ref",0)!=c->ref || !(s=slot_for(e))){commands_ended++;memset(c,0,sizeof(*c));continue;}
        if(!c->lapsed && !command_runs(s,c)){c->lapsed=1;commands_lapsed++;}
        by=aw_ambient_commander?aw_ambient_commander(e):NULL;
        if(!by || NUM_FOR_EDICT(by)!=c->by)command_end(c);
    }
}
edict_t *AW_AmbientCommandedBy(edict_t *e) {
    command_t *c=command_of(e);slot_t *s=c?slot_for(e):NULL;
    return s && command_runs(s,c) && c->by<sv.num_edicts?EDICT_NUM(c->by):NULL;
}
static void commands_reset(void) {memset(commands,0,sizeof(commands));}
/* dbg cast resist: started (a second commander's included), ended, given way to another package, refused (8 at once) */
void AW_AmbientCommandCounts(unsigned long out[4]) {
    out[0]=commands_started;out[1]=commands_ended;out[2]=commands_lapsed;out[3]=commands_full;
}
/* ---- AIEscort / AIEscortCell (v0.0.62; rules from OpenMW 0.51 aiescort.cpp, written independently; the decision is
 * AW_AmbientEscortStep above) ----
 * The actor walks straight to the destination (as a travel's last leg) while the escorted target keeps up, stands
 * when it falls behind, and pauses outside the place an AIEscortCell names (OpenMW: the player brings it back through
 * a door; an escort itself never goes through one). A duration (game hours) ends it too. */
static void escort_think(slot_t *s,float dt) {
    edict_t *t=s->follow_num>0 && s->follow_num<sv.num_edicts?EDICT_NUM(s->follow_num):NULL,*e=s->e;
    vec3_t d;float dx,dy,hull;int step;
    if(s->follow_hours>0){
        int m;minutes_now(&m);
        if(m!=s->follow_minutes){int delta=m-s->follow_minutes;if(delta<0)delta+=1440;s->follow_hours-=delta/60.0f;s->follow_minutes=m;}
        if(s->follow_hours<=0){follow_done(s,AW_AMBIENT_END_DURATION,NULL);return;}
    }
    if(!t || t->free){if(s->state==S_WALK)stop_walk(s);s->state=S_CHOOSE;return;}   /* the target is not here: it waits */
    VectorSubtract(t->v.origin,e->v.origin,d);
    dx=s->travel_to[0]-e->v.origin[0];dy=s->travel_to[1]-e->v.origin[1];
    hull=e->v.maxs[0]>e->v.maxs[1]?e->v.maxs[0]:e->v.maxs[1];
    step=AW_AmbientEscortStep(s->follow_place,s->follow_place?AW_ActorsRoom():0,DotProduct(d,d),dx*dx+dy*dy,hull,
                              &s->escort_max);
    if(step==AW_ESCORT_DONE){follow_done(s,AW_AMBIENT_END_ARRIVED,NULL);return;}
    if(step==AW_ESCORT_WAIT){
        if(s->state==S_WALK)stop_walk(s);
        s->state=S_CHOOSE;
        return;
    }
    s->manual_goal[0]=s->travel_to[0];s->manual_goal[1]=s->travel_to[1];s->manual_walk=1;
    if(s->state!=S_WALK)begin_walk(s);
    {
        /* ESCORT-FOLLOW-63: the companion's follow think walks it to the destination (the escort rule above decides
         * when it waits and when it is done) */
        aw_follow_t *f=follower_of(s);
        if(f){
            aw_follow_rules_t r;
            r.distance=1;r.kind=AW_ACTOR_FOLLOWER;r.mimic=0;r.place=0;r.name="Escort";
            aw_ambient_follow_think(f,e,NULL,s->travel_to,&r,dt);st.steps++;
            return;
        }
    }
    walk(s,dt);
}
int AW_AmbientPackage(edict_t *e,edict_t *target,int kind,float hours,const float *point,long place) {
    slot_t *s;
    if(kind==3){
        /* AIFollowCell: a follow whose final point counts only in its place (a cell that is no room: never) */
        if(!AW_AmbientFollow(e,target,hours,place<0?NULL:point) || !(s=slot_for(e)))return 0;
        if(place>0 && point){VectorCopy(point,s->travel_to);s->follow_final=1;}
        s->follow_place=place;
        return 1;
    }
    if(kind!=2 || !point)return 0;
    {
        aw_ambient_row_t r;
        if(!e || e->free || !is_actor(e) || !target || target->free || target==e)return 0;
        if(!(s=slot_for(e)) && !(s=start(e,ready_now() && find_actor(e,&r)?&r:NULL)))return 0;
    }
    if(!s->can_walk)return 0;
    seq_cancel(s);                                   /* ACTOR-PACKAGES-NOT-HELD-66: a script's escort ends the list */
    if(s->state==S_WALK)stop_walk(s);
    if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"replaced by an escort");
    s->travel=5;s->ended=0;s->scripted=0;s->follow_num=(short)NUM_FOR_EDICT(target);s->follow_hours=hours>0?hours:0;minutes_now(&s->follow_minutes);
    VectorCopy(point,s->travel_to);s->follow_final=1;s->follow_place=place;s->escort_max=0;
    s->follow_moving=0;s->remain=0;s->repeat=0;s->state=S_CHOOSE;s->follower=0;   /* ESCORT-FOLLOW-63 */
    st.escorts++;AW_MwvmStateChanged();
    return 1;
}
/* A slot's package as a saved one (the save, and a follower going through a door) */
static void keep_package(slot_t *s,saved_pkg_t *k) {
    edict_t *t;
    memset(k,0,sizeof(*k));k->ref=s->ref;k->travel=s->travel;k->hours=s->follow_hours;k->place=s->follow_place;
    k->ended=s->travel==2?s->ended:0;
    if(!s->travel && s->scripted){
        /* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: a script's Wander (state 6): its centre, the hours left, its distance,
         * repeat (1) and ended (2), its duration and idle chances (OpenMW aiwander.cpp writeState: POS_ and the rest) */
        k->travel=6;VectorCopy(s->centre,k->to);k->hours=s->remain;k->follow_ref=(float)s->wander_distance;
        k->final=(unsigned char)((s->repeat?1:0)|(s->state==S_OFF?2:0));k->place=(long)s->wander_hours;
        memcpy(k->idle,s->wander_idle,8);
        return;
    }
    if(s->travel>=3){
        t=s->follow_num>0 && s->follow_num<sv.num_edicts?EDICT_NUM(s->follow_num):NULL;
        k->follow_ref=!t || t->free?0:t==player()?-1:field(t,"aw_ref",0);
        k->final=s->follow_final;
        /* SPELL-EFFECTS-57: a commanded one's follow is kept as commanded (a door with the player) */
        {command_t *c=s->travel<=4?command_of(s->e):NULL;if(c && command_runs(s,c))k->commanded=1;}
    }else k->final=1;
    VectorCopy(s->travel_to,k->to);
    /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: an AIFollow's final point without a cell is kept in the original's units (final
     * 2), so the next map reads it in its own: a door's, a region map's or a load's. Kept in this map's units it named
     * another spot there (a room's units outdoors, one region map's in the next), and the follow never ended at it */
    if((s->travel==3 || s->travel==4) && !s->follow_place && s->follow_final==1){AW_MwscriptGameUnits(s->travel_to,k->to);k->final=2;}
    /* and an AIEscort's destination (no cell named), which a region map's load carries to the next area map */
    if(s->travel==5 && !s->follow_place){AW_MwscriptGameUnits(s->travel_to,k->to);k->final=2;}
}
/* the one E's follow, escort or pursuit moves after (a guard's pursuit to arrest is a follow of the player here: pursue
 * below), NULL none; a read only. Not in aw_ambient.h (quakedef.h includes it: the CHIM world's key). */
edict_t *AW_AmbientChaseOf(edict_t *e);
edict_t *AW_AmbientChaseOf(edict_t *e) {
    slot_t *s;edict_t *t;
    if(!e || e->free || slots_world!=sv.worldmodel || !(s=slot_for(e)))return NULL;
    if(s->travel!=3 && s->travel!=4 && s->travel!=5)return NULL;
    if(s->follow_num<=0 || s->follow_num>=sv.num_edicts)return NULL;
    t=EDICT_NUM(s->follow_num);
    return t->free?NULL:t;
}
/* aw_ambient.h: the actor E follows or escorts (AIFollow, AIFollowCell, AIEscort, AIEscortCell), NULL none; a read
 * only (the fights' sides, COMBAT-ACTOR-VS-ACTOR-62; OpenMW AiPackage::sideWithTarget). GUARDS-FIGHT-EACH-OTHER-65: a
 * guard's pursuit to arrest is none. Only a follow and an escort side with their target in a fight (OpenMW 0.53
 * apps/openmw/mwmechanics/aifollow.hpp 61 and aiescort.hpp 41 set mSideWithTarget; aipackage.hpp 41 leaves it false
 * for every other package, AiPursue's too; actors.cpp getActorsSidingWith 2175 and engageCombat 778 read it; read,
 * not copied). Before v0.0.76 the pursuit was read here as the player's follower, so a guard pursuing the player
 * joined every fight on the player's side (aw_mwhost.c join_fights: anyone fighting the player is a follower's enemy)
 * and struck the other guard of the same crime, who fought the player. The pursuit itself still moves after the player
 * (AW_AmbientChaseOf above: the actors' tables in a stay keep it, aw_skel_release.c). */
edict_t *AW_AmbientLeaderOf(edict_t *e) {
    slot_t *s;
    if(!e || e->free || slots_world!=sv.worldmodel || !(s=slot_for(e)))return NULL;
    if((s->travel==3 || s->travel==4) && AW_CrimePursues((unsigned long)s->ref))return NULL;   /* AiPursue */
    return AW_AmbientChaseOf(e);
}
/* quakedef.h: a follower's script local by name, read only (aw_mwhost.c) */
int (*aw_ambient_script_local)(edict_t *e,const char *name,long *value);
int AW_AmbientFollowersOf(edict_t *p,edict_t **out,int max) {
    int i,j,n=0,pn,from_out,to_out,more,region;const char *to,*via;unsigned char seen[SLOTS];
    if(!p || !out || max<=0 || slots_world!=sv.worldmodel)return 0;
    pn=NUM_FOR_EDICT(p);
    /* OpenMW getFollowers: stayoutside counts when the follower is in an exterior cell and the destination is no
     * exterior; a load whose map is not known here (none pending) is taken as one to an exterior */
    to=AW_SceneLoadTarget();
    from_out=AW_AmbientMapExterior(sv.name);to_out=!to || AW_AmbientMapExterior(to);
    /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: a region map's load (the player walking on into the next area map of the open
     * world) is no door: the original's exterior is one world, and an actor walking across a cell border keeps its
     * packages (OpenMW moves it into the next cell, mwworld/worldimp.cpp moveObject). So an escort comes along there,
     * by the follower's rules (in reach, no fight with the player); through a door, a travel or a script's Position it
     * still stays (aiescort.hpp: no door for an escort) */
    via=to?AW_SceneLoadVia():NULL;region=via && !strcmp(via,"region crossing");
    /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: the followers of a follower come too, by the same rules (OpenMW 0.51 actors.cpp
     * getActorsFollowing, 2222: the set of the player's followers takes in each one's own followers; actionteleport.cpp
     * getFollowers then weighs each against the player): a pack guar behind the merchant the player escorts. A round
     * per depth; a slot is weighed once */
    memset(seen,0,sizeof(seen));
    for(more=1;more;){more=0;
    for(i=0;i<SLOTS;i++){
        slot_t *s=&slots[i];vec3_t d;saved_pkg_t k;edict_t *foe=NULL;int combat,fights=0,choice,running,stay=0,named;
        float dist2;const char *id;long ref,value=0;
        if(seen[i] || !s->e || s->e->free)continue;
        if(s->follow_num!=pn){
            /* an AIFollow (started or not) of one taken already */
            for(j=0;j<n && !((s->travel==3 || s->travel==4) && s->follow_num==NUM_FOR_EDICT(out[j]));j++);
            if(j>=n)continue;
        }
        seen[i]=1;
        /* the fight as the fight module keeps it (no script call: GetHealth would weigh the fight again) */
        combat=AW_CombatSlotState(s->e,NULL);
        if(combat!=2 && AW_ActorIsDead(s->e))combat=2;   /* a record marked dead: the one reading (ACTOR-HEALTH-STATES-74) */
        if(combat==1)foe=AW_CombatTargetOf(s->e,&fights);
        /* OpenMW actionteleport.cpp getFollowers 102-104: the two positions, at the feet (FOLLOWER-FALLS-BEHIND-ON-
         * WALK-74; before v0.0.76 the player's origin, its box's middle 16.6 units up: a follower on the player's floor
         * 798 to 800 original units away was left behind, and one standing higher up taken from beyond 800) */
        VectorSubtract(s->e->v.origin,p->v.origin,d);d[2]+=s->e->v.mins[2]-p->v.mins[2];dist2=DotProduct(d,d);
        id=source_id(s->e);ref=(long)s->ref;
        /* a guard's pursuit to arrest is a follow of the player here (aw_crime.c, the crime row says it pursues); in
         * OpenMW an AiPursue, which goes through no door */
        running=s->travel==3 || s->travel==4?(AW_CrimePursues((unsigned long)s->ref)?3:1):s->travel==5?2:0;
        if(running==2 && region)running=1;          /* an escort across a region map's border: it walks on with you */
        /* its script's stayoutside, read only when it can count: a follow, out of an exterior into an interior */
        if(running==1 && from_out && !to_out && aw_ambient_script_local){
            named=aw_ambient_script_local(s->e,"stayoutside",&value);
            if(named>0)stay=(int)value;
            else if(named<0)Con_Printf("Followers: %s (ref %ld): its script's variable names cannot be read; stayoutside "
                                       "taken as 0\n",id,ref);
        }
        choice=AW_AmbientFollowerChoice(running,combat,fights,stay,from_out,to_out,dist2);
        switch(choice){
        case AW_FOLLOWER_COMES:
            if(n>=max){Con_Printf("Followers: %s (ref %ld): not taken, %d come already (the most at once)\n",id,ref,n);break;}
            keep_package(s,&k);
            if(!k.ref){Con_Printf("Followers: %s: not taken, it has no reference\n",id);break;}
            for(j=0;j<npend && pend[j].ref!=k.ref;j++);
            if(j==npend){
                if(npend>=SAVED_PACKAGES){
                    Con_Printf("Followers: %s (ref %ld): not taken, no room to keep its package (%d kept)\n",id,ref,npend);
                    break;
                }
                npend++;
            }
            pend[j]=k;
            out[n++]=s->e;st.crossed++;more=1;
            if(foe)Con_Printf("Followers: %s (ref %ld), %.0f units away: comes along; its fight with %s (ref %ld) stays here\n",
                              id,ref,sqrt(dist2),source_id(foe),(long)field(foe,"aw_ref",0));
            else Con_Printf("Followers: %s (ref %ld), %.0f units away: comes along\n",id,ref,sqrt(dist2));
            break;
        case AW_FOLLOWER_FAR:
            Con_Printf("Followers: %s (ref %ld), %.0f units away: left behind, farther than %.0f\n",id,ref,sqrt(dist2),
                       AW_FOLLOWER_RANGE);
            break;
        case AW_FOLLOWER_FIGHTS_YOU:
            /* OpenMW ActionTeleport::teleport: stopCombat, and it stays. Its row was taken at the leave (AW_SaveLeave,
             * before this): taken again without the fight, so it does not take the fight up when the player is back */
            AW_CombatActorEnd(s->e);AW_ActorsCapture(s->e);
            Con_Printf("Followers: %s (ref %ld), %.0f units away: not taken, it fights you; its fight ends\n",id,ref,
                       sqrt(dist2));
            break;
        case AW_FOLLOWER_DEAD:
            Con_Printf("Followers: %s (ref %ld): not taken, dead\n",id,ref);
            break;
        case AW_FOLLOWER_ESCORTS:
            Con_Printf("Followers: %s (ref %ld): not taken, it escorts you (an escort goes through no door)\n",id,ref);
            break;
        case AW_FOLLOWER_PURSUES:
            Con_Printf("Followers: %s (ref %ld): not taken, it pursues you (a pursuer goes through no door)\n",id,ref);
            break;
        case AW_FOLLOWER_STAYS_OUT:
            Con_Printf("Followers: %s (ref %ld), %.0f units away: not taken, its stayoutside is 1 (it stays out of %s, "
                       "an interior)\n",id,ref,sqrt(dist2),to);
            break;
        default:
            Con_Printf("Followers: %s (ref %ld): not taken, no follow of you runs now (package %s)\n",id,ref,
                       s->travel==1?"travel":s->travel==2?"ended":"wander");
            break;
        }
    }}
    return n;
}
/* aw_ambient.h, MARK-RECALL-73: the player's followers on this map, read only (no package, fight or count changes) */
int AW_AmbientFollowersRead(edict_t *p,const char *left_by) {
    int i,n=0,pn;vec3_t d;const char *how;
    if(!p || slots_world!=sv.worldmodel)return -1;
    pn=NUM_FOR_EDICT(p);
    for(i=0;i<SLOTS;i++){
        slot_t *s=&slots[i];
        if(!s->e || s->e->free || s->follow_num!=pn || (s->travel!=3 && s->travel!=4 && s->travel!=5))continue;
        if(AW_ActorIsDead(s->e))continue;          /* the one reading (aw_actorhealth.c): a fight's body included */
        VectorSubtract(s->e->v.origin,p->v.origin,d);d[2]+=s->e->v.mins[2]-p->v.mins[2];n++;   /* feet to feet */
        how=s->travel==5?"escorts":AW_CrimePursues((unsigned long)s->ref)?"pursues":"follows";
        if(left_by)Con_Printf("Followers: %s (ref %ld), %.0f units away: left behind, %s takes nobody (it %s you)\n",
                              source_id(s->e),(long)s->ref,sqrt(DotProduct(d,d)),left_by,how);
        else Con_Printf("Followers: %s (ref %ld), %.0f units away: %s you on this map\n",source_id(s->e),(long)s->ref,
                        sqrt(DotProduct(d,d)),how);
    }
    return n;
}
int AW_AmbientTravel(edict_t *e,const float to[3]) {
    slot_t *s;aw_ambient_row_t r;int goal=-1,from;
    if(!e || e->free || !is_actor(e) || !to)return 0;
    if(!AW_AmbientTravelInRange((int)(to[0]-e->v.origin[0]),(int)(to[1]-e->v.origin[1]),(int)(to[2]-e->v.origin[2])))
        return 0;                               /* aitravel.cpp: beyond the maximum range the package does not run */
    if(!(s=slot_for(e)) && !(s=start(e,ready_now() && find_actor(e,&r)?&r:NULL)))return 0;
    if(!s->can_walk)return 0;
    seq_cancel(s);                              /* ACTOR-PACKAGES-NOT-HELD-66: a script's travel ends its record's list */
    if(s->state==S_WALK)stop_walk(s);
    if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"replaced by a new travel");
    VectorCopy(to,s->travel_to);s->travel=1;s->ended=0;s->scripted=0;s->remain=0;s->repeat=0;s->stuck=0;s->travel_near=0;
    AW_AmbientObstacleStart(&s->obstacle);s->waited=0;   /* v0.0.76: its obstacle check from where it stands */
    from=AW_AmbientTravelPlan(&s->pkg,(int)(e->v.origin[0]-s->home[0]),(int)(e->v.origin[1]-s->home[1]),
                              (int)(e->v.origin[2]-s->home[2]),(int)(to[0]-s->home[0]),(int)(to[1]-s->home[1]),
                              (int)(to[2]-s->home[2]),&goal);
    if(from>=0 && goal>=0 && !s->pkg.manual){s->goal=(unsigned char)goal;s->at=(short)from;s->manual_walk=0;}
    else{s->manual_goal[0]=to[0];s->manual_goal[1]=to[1];s->manual_walk=1;}   /* no routes: straight there */
    s->state=S_WALK;begin_walk(s);st.travels++;
    /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: its shadow and record (a script's travel; a record list's has none, so
     * the sixteen notes stay the scripts') */
    if(seq_running)s->note=0;else note_start(s);
    AW_MwvmStateChanged();                      /* a package started */
    return 1;
}

/* ---- saved packages (v0.0.57, SAVEGAME-COMPLETE-57; OpenMW keeps the package sequence in the actor's state:
 * components/esm3/aisequence.cpp, here only travel and follow) ----
 * "AWPK" u8 1 u8 count, then per package: f32 the actor's reference, u8 state (1 travelling, 2 done, 3/4 following),
 * u8 a final point given, f32 x y z (the travel's target or the follow's final point, map coordinates), f32 the
 * followed actor's reference (-1 the player), f32 hours of following left. 26 bytes a package.
 * Version 2 (v0.0.62): u8 state 5 an escort too (the escorted actor's reference where the followed one's is), and after
 * the hours an i32 the place an AIFollowCell or AIEscortCell names (0 none, -1 a cell that is no room, else the room's
 * stable number): 30 bytes a package. A version 1 block still loads (no place).
 * Version 3 (v0.0.74, FOLLOW-DONE-READS-AS-TRAVEL-74): after the place a u8, for state 2, the package that ended (0 a
 * travel, 2 an escort, 3 a follow; 0 for every other state): 31 bytes a package. A version 1 or 2 block loads with 0:
 * a done package from an older save reads as a finished travel, as the builds that wrote it read it.
 * Version 4 (v0.0.74, AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74): u8 state 6 a script's Wander (x y z its centre, the
 * hours left where a follow keeps them, its distance where the followed actor's reference stands, the final byte
 * 1 repeat and 2 ended, its duration in hours where the place stands), and after the ended byte the eight idle
 * chances (zero for every other state): 39 bytes a package. Versions 1 to 3 still load (they hold no Wander). */
#define SAVED_PKG_BYTES 39
#define SAVED_PKG_BYTES_V3 31
#define SAVED_PKG_BYTES_V2 30
#define SAVED_PKG_BYTES_V1 26
static unsigned char *putf32(unsigned char *p,float f){unsigned int v;memcpy(&v,&f,4);p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;return p+4;}
static float getf32(const unsigned char *p){unsigned int v=((unsigned int)p[0]<<24)|((unsigned int)p[1]<<16)|((unsigned int)p[2]<<8)|p[3];float f;memcpy(&f,&v,4);return f;}
static const char *const pkg_kinds[7]={"?","travel","ended","follow","follow","escort","wander"};
static int pkg_written,pkg_left;   /* the last save's packages: written, left out (dbg save status) */
/* package I of the window (I < SLOTS) or of the waiting list (after them) into *K, as a save keeps it; 0 none there (an
 * empty slot, one without a package, a waiting one its actor's slot holds now, one that cannot be found again) */
static int package_at(int i,saved_pkg_t *k) {
    if(i<SLOTS){
        slot_t *s=&slots[i],under;command_t *c=s->e?command_of(s->e):NULL;
        /* SPELL-EFFECTS-57: a commanded one keeps the package under the command (after the load the host commands it
         * again from the saved Command effect while that holds) */
        if(c && command_runs(s,c)){under=*s;command_package(&under,c);s=&under;}
        /* ACTOR-PACKAGES-NOT-HELD-66: a record list's package is not saved (the list starts again after a load) */
        if(!s->e || s->seq_n || (!s->travel && !s->scripted))return 0;
        keep_package(s,k);
    }else{
        /* not applied yet: kept for the next save (a follower that went through a door is both until it arrives) */
        int j;*k=pend[i-SLOTS];
        for(j=0;j<SLOTS && !(slots[j].e && (slots[j].travel || slots[j].scripted) && slots[j].ref==k->ref);j++);
        if(j<SLOTS || k->commanded)return 0;   /* a commanded one's follow is no package of its own to save */
    }
    return k->ref && !(k->travel>=3 && k->travel<=5 && !k->follow_ref);
}
int AW_AmbientPackagesExport(unsigned char *out,int capacity) {
    int i,n=0,pass,left=0;unsigned char *p=out+6;
    if(capacity<6)return -1;
    /* the window's packages first (its travel, follow and escort packages, then its Wanders), then the waiting ones the
     * same way: the window's 128 always fit; a waiting one past SAVED_PACKAGES is left out and named */
    for(pass=0;pass<4;pass++)for(i=pass<2?0:SLOTS;i<(pass<2?SLOTS:SLOTS+npend);i++){
        saved_pkg_t k;
        if(!package_at(i,&k) || (k.travel==6)!=(pass&1))continue;
        if(n>=SAVED_PACKAGES){
            char with[48]="";
            left++;
            if(k.travel>=3 && k.travel<=5){
                if(k.follow_ref<0)snprintf(with,sizeof(with)," (%s the player)",k.travel==5?"escorting":"following");
                else snprintf(with,sizeof(with)," (%s reference %.0f)",k.travel==5?"escorting":"following",k.follow_ref);
            }
            Con_Printf("Saved AI packages: the %s package of reference %.0f%s left out of the save, %s; the save keeps at "
                       "most %d\n",pkg_kinds[k.travel<=6?k.travel:0],k.ref,with,i<SLOTS?"in the window":"waiting for its "
                       "actor",SAVED_PACKAGES);
            continue;
        }
        if(p+SAVED_PKG_BYTES>out+capacity)return -1;
        p=putf32(p,k.ref);*p++=k.travel;*p++=k.final;p=putf32(p,k.to[0]);p=putf32(p,k.to[1]);p=putf32(p,k.to[2]);
        p=putf32(p,k.follow_ref);p=putf32(p,k.hours);
        {unsigned long v=(unsigned long)k.place;p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);
         p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;p+=4;}
        *p++=k.ended;
        memcpy(p,k.idle,8);p+=8;
        n++;
    }
    if(left)Con_Printf("Saved AI packages: %d written, %d left out (the save keeps at most %d)\n",n,left,SAVED_PACKAGES);
    pkg_written=n;pkg_left=left;
    memcpy(out,"AWPK",4);out[4]=4;out[5]=(unsigned char)n;
    return 6+SAVED_PKG_BYTES*n;
}
/* declared here and in their callers (aw_save.c, aw_savecmd.c), not in aw_ambient.h: the builder's own tools read that
 * header, and a change there could re-key what they make */
int AW_AmbientPackagesLast(int *left);
int AW_AmbientPackagesHere(uint32_t **list,int *window,int *waiting);
/* the last save's packages: written (the return), left out (*LEFT) */
int AW_AmbientPackagesLast(int *left) {if(left)*left=pkg_left;return pkg_written;}
static int package_order(const void *a,const void *b) {
    const uint32_t *x=(const uint32_t *)a,*y=(const uint32_t *)b;int i;
    for(i=0;i<3;i++)if(x[i]!=y[i])return x[i]<y[i]?-1:1;
    return 0;
}
/* dbg savecheck's packages part: every package a save would keep now, the window's and the waiting ones (none left
 * out), as (reference, kind, the followed or escorted reference) sorted; the kind 1 a travel (ended or not), 3 a follow
 * (started or not), 5 an escort, 6 a Wander, so a travel that arrives or a follow that starts is the same package. *LIST
 * from the heap (the caller frees it; NULL when none); *WINDOW and *WAITING how many are where; -1 no memory. */
int AW_AmbientPackagesHere(uint32_t **list,int *window,int *waiting) {
    int i,n=0;uint32_t *got;
    *list=NULL;*window=*waiting=0;
    if(!(got=(uint32_t *)AW_TryMalloc(sizeof(uint32_t)*3UL*(unsigned long)(SLOTS+SAVED_PACKAGES))))return -1;
    for(i=0;i<SLOTS+npend;i++){
        saved_pkg_t k;
        if(!package_at(i,&k))continue;
        got[3*n]=(uint32_t)k.ref;
        got[3*n+1]=k.travel==2?1U:k.travel==4?3U:(uint32_t)k.travel;
        got[3*n+2]=k.travel>=3 && k.travel<=5?(uint32_t)(int32_t)k.follow_ref:0U;
        n++;
        if(i<SLOTS)(*window)++;else (*waiting)++;
    }
    if(!n){free(got);return 0;}
    qsort(got,(size_t)n,sizeof(uint32_t)*3,package_order);
    *list=got;
    return n;
}
int AW_AmbientPackagesImport(const unsigned char *data,int bytes) {
    int i,n,size;
    npend=0;
    if(bytes<6 || memcmp(data,"AWPK",4) || data[4]<1 || data[4]>4)return 0;
    n=data[5];size=data[4]==4?SAVED_PKG_BYTES:data[4]==3?SAVED_PKG_BYTES_V3:data[4]==2?SAVED_PKG_BYTES_V2:SAVED_PKG_BYTES_V1;
    if(bytes!=6+size*n || n>SAVED_PACKAGES)return 0;
    for(i=0;i<n;i++){
        const unsigned char *p=data+6+size*i;saved_pkg_t *k=&pend[npend];
        memset(k,0,sizeof(*k));
        k->ref=getf32(p);k->travel=p[4];k->final=p[5];k->to[0]=getf32(p+6);k->to[1]=getf32(p+10);k->to[2]=getf32(p+14);
        k->follow_ref=getf32(p+18);k->hours=getf32(p+22);
        k->place=size>=SAVED_PKG_BYTES_V2?(long)(int32_t)(((uint32_t)p[26]<<24)|((uint32_t)p[27]<<16)|((uint32_t)p[28]<<8)|p[29]):0;
        k->ended=size>=SAVED_PKG_BYTES_V3 && k->travel==2 && (p[30]==2 || p[30]==3)?p[30]:0;
        if(size==SAVED_PKG_BYTES && k->travel==6)memcpy(k->idle,p+31,8);
        if(!(k->ref>0) || k->travel<1 || k->travel>(size==SAVED_PKG_BYTES?6:5))continue;
        npend++;
    }
    return 1;
}
static edict_t *edict_by_ref(float ref) {
    int i;
    for(i=1;i<sv.num_edicts;i++){edict_t *e=EDICT_NUM(i);if(!e->free && field(e,"aw_ref",0)==ref)return e;}
    return NULL;
}
static void apply_saved_packages(edict_t *p) {
    int i;
    for(i=0;i<npend;){
        saved_pkg_t *k=&pend[i];edict_t *e=edict_by_ref(k->ref),*t;int ok=0;
        if(!e){i++;continue;}                  /* its actor is not in this map (yet): it waits */
        if(k->travel==1)ok=AW_AmbientTravel(e,k->to);
        else if(k->travel==2){slot_t *s=slot_for(e);aw_ambient_row_t r;
            if(!s)s=start(e,ready_now() && find_actor(e,&r)?&r:NULL);
            if(s){stop_walk(s);s->travel=2;s->ended=k->ended;s->state=S_OFF;ok=1;AW_MwvmStateChanged();}}
        else if(k->travel==6){slot_t *s;
            /* a script's Wander, again around its saved centre with the hours it had left (OpenMW: the AiWander
             * constructor from the save keeps POS_ and the remaining duration) */
            ok=AW_AmbientWander(e,(int)k->follow_ref,(int)k->place,0,k->idle,k->final&1);
            if(ok && (s=slot_for(e))!=NULL){
                wander_centre(s,k->to);s->remain=k->hours;
                if(k->final&2){stop_walk(s);s->state=S_OFF;}}}
        else{t=k->follow_ref<0?p:edict_by_ref(k->follow_ref);
            if(!t){i++;continue;}              /* the followed or escorted actor is not here (yet): it waits too */
            if(k->travel==5 && k->final==2){
                /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: the destination in the original's units, read in this map's */
                float to[3];AW_MwscriptLocalUnits(k->to,to);ok=AW_AmbientPackage(e,t,2,k->hours,to,k->place);
            }else if(k->travel==5)ok=AW_AmbientPackage(e,t,2,k->hours,k->to,k->place);
            else if(k->commanded)ok=AW_AmbientCommandStart(e,t);   /* SPELL-EFFECTS-57: still commanded after the door */
            else if(k->place)ok=AW_AmbientPackage(e,t,3,k->hours,k->final?k->to:NULL,k->place);
            else if(k->final==2){
                /* ESCORT-FOLLOW-QUESTS-IN-PLAY-74: the final point in the original's units, read in this map's (in a
                 * room AW_AmbientFollow keeps it so again) */
                float to[3];AW_MwscriptLocalUnits(k->to,to);ok=AW_AmbientFollow(e,t,k->hours,to);
            }else ok=AW_AmbientFollow(e,t,k->hours,k->final?k->to:NULL);
            /* FOLLOWER-STANDS-AFTER-DOOR-74: a follow that had started stays started, through a door and a saved game.
             * OpenMW 0.51 keeps the whole package: a door moves the same actor with its packages (actionteleport.cpp
             * teleport, moveObject) and a save keeps the follow's mActive (aifollow.cpp writeState, and the constructor
             * from the save); only a follow that never started needs the target in reach and in sight again
             * (aifollow.cpp execute). Here AW_AmbientFollow made every kept follow wait for that start again, from the
             * actor's feet: Huleeya, carried from the Black Shalk Cornerclub to the Lower Waistworks, stood where she
             * arrived and never followed, and her quest stopped at its stage. The kept follow goes on as it was; its
             * remaining hours, final point and place are the kept ones (above). */
            if(ok && k->travel==4){slot_t *s=slot_for(e);if(s && s->travel==3)s->travel=4;}}
        /* each saved package's result before its entry goes: a refused one left no trace before (a read-only line); a
         * follow's says whether it follows at once (the player's followers after a door, read in the console) */
        {static const char *const kinds[7]={"?","travel","ended","follow","follow","escort","wander"};
         if(ok && (k->travel==3 || k->travel==4))
             Con_Printf("Ambient: saved %s package of reference %.0f started again (%s)\n",kinds[k->travel],k->ref,
                        k->travel==4?"started before: it follows at once":"not started yet: it starts with its target near and in sight");
         else if(ok)Con_DPrintf("Ambient: saved %s package of reference %.0f started again\n",kinds[k->travel<=6?k->travel:0],k->ref);
         else Con_Printf("Ambient: saved %s package of reference %.0f refused (the actor cannot take it here): dropped\n",
                         kinds[k->travel<=6?k->travel:0],k->ref);}
        pend[i]=pend[--npend];                 /* applied (or not possible here): done */
    }
}

/* ---- MWScript AIWander (the interpreter's call) ----
 * AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: the wander's centre C (map units) and what it allows: the compiled grid points
 * within its distance of C (the routes stay the spawn's, home; aw_ambient.h AW_AmbientAllowAt), the current destination
 * the allowed one nearest the actor (WANDER-DOOR-AFTER-LOAD-67, OpenMW getAllowedNodes); with fewer than two, it
 * wanders near C by hand (react). */
static void wander_centre(slot_t *s,const float c[3]) {
    float dx=c[0]-s->home[0],dy=c[1]-s->home[1];
    /* at its spawn (within the arrival distance, the height aside: the spawn's ground snap) the centre is the spawn
     * itself, so a Wander given where the actor was placed keeps the record's start and part-way points as before */
    if(dx*dx+dy*dy<=ARRIVE*ARRIVE){VectorCopy(s->home,s->centre);}
    else{VectorCopy(c,s->centre);}
    if(s->pkg.blob){
        AW_AmbientAllowAt(&s->pkg,s->wander_distance,(int)(s->centre[0]-s->home[0]),(int)(s->centre[1]-s->home[1]),
                          (int)(s->centre[2]-s->home[2]));
        /* WANDER-DOOR-AFTER-LOAD-67: the current destination the allowed one nearest the actor (OpenMW getAllowedNodes) */
        AW_AmbientCurrent(&s->pkg,(int)(s->e->v.origin[0]-s->home[0]),(int)(s->e->v.origin[1]-s->home[1]),
                          (int)(s->e->v.origin[2]-s->home[2]));
    }
    else{s->pkg.distance=s->wander_distance;s->pkg.manual=(unsigned char)(s->wander_distance>0);}
}
int AW_AmbientWander(edict_t *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat) {
    slot_t *s;aw_ambient_row_t r;
    if(!e || e->free || !is_actor(e))return 0;
    if(distance<0)distance=0;
    if(distance>65535)distance=65535;
    if(!(s=slot_for(e))){
        if(!(s=start(e,ready_now() && find_actor(e,&r)?&r:NULL)))return 0;
    }
    seq_cancel(s);                              /* ACTOR-PACKAGES-NOT-HELD-66: a script's Wander ends the record's list */
    if(s->state==S_WALK)stop_walk(s);
    (void)hour;                                 /* stored by OpenMW, read nowhere */
    AW_AmbientIdleProfile(idle,amb_tried>0?amb_shared_t.multiplier:loaded>0?table.multiplier:49151u,s->cdf);
    s->repeat=(unsigned char)(repeat!=0);s->remain=(float)(duration>0?duration:0);s->bad=0;
    /* AIWANDER-DURATION-COUNTED-FROM-SLOT-76: its duration counts from now (the think subtracts the game minutes since
     * s->minutes, which only a running duration moves on: the slot's start, hours before, ended it at once) */
    minutes_now(&s->minutes);
    s->scripted=1;s->wander_distance=(unsigned short)distance;s->wander_hours=(unsigned short)(duration>0?duration:0);
    if(idle)memcpy(s->wander_idle,idle,8);else memset(s->wander_idle,0,8);
    /* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: it wanders where it stands now (OpenMW aiwander.cpp: mInitialActorPosition,
     * the actor's position when the package first runs), never back at its spawn: after a travel, an escort, a follow
     * or a move, its Wander is centred there */
    wander_centre(s,e->v.origin);
    if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"replaced by a wander");
    s->state=S_CHOOSE;s->at=-1;s->travel=0;s->ended=0;s->standing=0;
    AW_MwvmStateChanged();                      /* a package started: GetCurrentAIPackage / GetAIPackageDone change */
    return 1;
}
/* The scripts' GetCurrentAIPackage / GetAIPackageDone (the script host's aw_mwscript_ai_package, set in AW_AmbientInit
 * since v0.0.69-dev9): the actor's current package in OpenMW's numbers (aisequence.cpp /
 * aiextensions.cpp; combat and pursue never show): 1 Travel, 2 Escort, 3 Follow, 0 Wander for an actor this module runs
 * or whose placement has a compiled Wander package, -1 otherwise (Activate is not run yet and reads as none); *done 1
 * once a travel, escort or follow ended or a non-repeating Wander's duration has run out (OpenMW AiSequence mDone,
 * aisequence.cpp execute: set when the running package's execute returns true). An ended package reads as its own
 * kind with its done, until the next package (FOLLOW-DONE-READS-AS-TRAVEL-74: a follow's end read as a travel's). */
int AW_AmbientAiPackage(edict_t *e,int *done) {
    slot_t *s;
    if(done)*done=0;
    if(!e || e->free || !is_actor(e))return -1;
    if((s=slot_for(e))!=NULL){
        /* ACTOR-PACKAGES-NOT-HELD-66: its list's package that waits to start is its current one, not done */
        if(s->seq_n && s->seq_hold && s->seq_hold!=SEQ_SKIP)return s->seq_hold-1;
        if(s->travel==5){return 2;}                          /* AIEscort: OpenMW's package 2 (v0.0.62) */
        if(s->travel>=3){return 3;}                          /* AIFollow: OpenMW's package 3, done when it ends */
        if(s->travel==2 && s->ended){if(done)*done=1;return s->ended;}   /* an ended follow (3) or escort (2) */
        if(s->travel){if(done)*done=s->travel==2;return 1;}   /* AITravel: OpenMW's package 1 */
        if(s->standing)return -1;                            /* no package: the engage check's slot alone */
        if(done){*done=s->state==S_OFF;}
        return 0;
    }
    {
        aw_ambient_row_t r;int n=NUM_FOR_EDICT(e);float ref=field(e,"aw_ref",0);unsigned first;
        /* ACTOR-PACKAGES-NOT-HELD-66: an actor with its record's list, no slot yet: the list's first package (in memory) */
        if(ref>0 && seq_find(e,&first)>0){aw_ambient_seq_entry_t q;AW_AmbientSequenceEntry(seq_data,seq_records,first,&q);return q.kind;}
        if(n>=0 && n<MAX_EDICTS && ref>0 && none_ref[n]==ref)return -1;   /* known absent: no disk read */
        if(ready_now() && find_actor(e,&r))return 0;
        if(n>=0 && n<MAX_EDICTS && ref>0)none_ref[n]=ref;
    }
    return -1;
}

/* The row flags of the package E runs (AW_AMBIENT_FLYER, ...), 0 when it runs none: the combat layer's chase asks
 * whether a fighter flies (COMBAT-FLYER-FLEES-57). No disk read: only an actor with a slot answers. */
int AW_AmbientFlags(edict_t *e) {
    slot_t *s;
    if(!e || e->free || !is_actor(e) || !(s=slot_for(e)))return 0;
    return s->flags;
}

/* ---- WANDER-DOOR-AFTER-LOAD-67: the placements (aw_ambient.h AW_AmbientPlacedAt; aw_actors.c tells) ----
 * Kept per edict with its reference: a slot made later adds its routes there (start). A slot made before its actor's
 * row moved it (the scan and the first window tick come in either order: in a session from the v0.0.67-dev2 journey's
 * quicksave 11 of the 17 moved residents had one, Fargoth among them) took its routes where the actor stood when it was
 * made, its placement, and may already have begun a walk from there; its actor now stands elsewhere, so that walk ends
 * (before, it went on from the saved spot toward a waypoint chosen at the placement) and the destination nearest the
 * actor becomes its current one. Its start is kept as the placement, not where the walk had brought the actor. */
extern void (*aw_actors_placed)(edict_t *ent,const float placed[3],int spawned);   /* aw_actors.c */
void AW_AmbientPlacedAt(edict_t *e,const float placed[3],int spawned) {
    int n;float ref;slot_t *s;
    if(!e || e->free || !placed || (n=NUM_FOR_EDICT(e))<=0 || n>=MAX_EDICTS || (ref=field(e,"aw_ref",0))<=0)return;
    s=slots_world==sv.worldmodel?slot_for(e):NULL;
    /* a spawn tells where the placement put the actor; a later move by its row only when no spawn told it (a window's
     * actor moved there at its spawn already: it stands at its row's spot, not at its placement), and then a slot with
     * routes made before the move knows the placement better (its start, before any step it took) */
    if(spawned || placed_ref[n]!=ref){
        const float *from=!spawned && s && s->pkg.blob?s->home:placed;
        VectorCopy(from,placed_at[n]);placed_ref[n]=ref;st.placed++;}
    if(!s || !s->pkg.blob || s->travel)return;
    if(s->state==S_WALK){stop_walk(s);s->state=S_CHOOSE;}
    VectorCopy(placed_at[n],s->home);
    AW_AmbientCurrent(&s->pkg,(int)(e->v.origin[0]-s->home[0]),(int)(e->v.origin[1]-s->home[1]),
                      (int)(e->v.origin[2]-s->home[2]));
    st.current++;
}

/* ---- console ---- */
static void status(void) {
    int i,active=0,walking=0,idling=0;
    for(i=0;i<SLOTS;i++)if(slots[i].e){active++;walking+=slots[i].state==S_WALK;idling+=slots[i].state==S_IDLE;}
    Con_Printf("Ambient (chim actors ambient %s, think %.2f s): table %s, %ld rows; %d actors registered (%d walking, %d in an idle)\n",
               ambient_on?"on":"off",think_interval,loaded>0?"loaded":loaded<0?"unavailable":"not read",loaded>0?table.rows:0L,active,walking,idling);
    Con_Printf("  since reset: %lu thinks, %lu steps, %lu traces, %lu walks (%lu manual, %lu stuck), %lu idles, %lu bad idles\n",
               st.thinks,st.steps,st.traces,st.walks,st.manual,st.stuck,st.idles,st.bad_idles);
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 */
    Con_Printf("  turned NPCs: %lu idles on the werewolf's table, %lu chosen again before its first send\n",
               st.were_idles,st.were_idle_waits);
    Con_Printf("  %lu registered, %lu actors not in the table, %lu cannot walk (no walk animation), %lu route bytes read\n",
               st.registered,st.unknown,st.no_walk,st.blob_bytes);
    Con_Printf("  %lu flying or swimming steps (straight, off the ground; %lu swim spots out of water skipped, last contents %d)\n",st.flights,st.dry,last_dry);
    /* AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75 */
    Con_Printf("  near the start: %lu spots tried, %lu hidden, %lu taken by another actor, %lu rolls with no spot; "
               "%lu walks ended before the spot (%lu by an obstacle); %lu turns toward the spot; %lu traces, %lu boxes\n",
               st.near_tries,st.near_hidden,st.near_taken,st.near_none,st.near_ended,st.near_evaded,st.near_turns,
               st.near_traces,st.near_boxes);
    Con_Printf("  %lu levelled creatures on their reference's routes; aggro %s: %lu checks, %lu fights started, %lu waited (4 fighting); "
               "%lu actors without a package watched for it; %lu thinks skipped for a disabled actor\n",
               st.levelled,aggro_on?"on":"off",st.aggro_checks,st.aggro_engaged,st.aggro_full,st.standing,st.disabled);
    /* WEREWOLF-FORM-NO-REACTION-71 */
    Con_Printf("  werewolf: people's Fight +%d now; %lu actors without a package watched for it (%lu tried again, %d a scan)\n",
               AW_CombatWerewolfFightAdd(1),st.were_standing,st.were_tries,WERE_STANDING_PER_SCAN);
    Con_Printf("  %lu actors made in play (a script's placement, a debug spawn) on their record's package\n",st.made_in_play);
    {long held=0;int k;for(k=0;k<amb_count;k++)held+=amb[k].bytes;
     Con_Printf("  per area (aw_ambient_areas %d): %s; %d areas in memory (%ld bytes, levelled packages %ld rows); %lu loads, "
                "%lu bytes, %d ms in all, last %d areas %ld bytes %d ms; %lu rows found in memory, %lu actors in none; "
                "%lu scans on the island-wide file, %lu waits for the place\n",(int)ambient_areas_cvar.value,
                amb_tried>0?"npc-ambient.awa":amb_tried<0?"no npc-ambient.awa":"not read",amb_count,held,amb_shared_t.rows,
                ast.loads,ast.bytes,(int)(ast.seconds*1000),ast.last_n,ast.last_bytes,(int)(ast.last*1000),ast.hits,ast.misses,
                ast.fallbacks,ast.deferred);}
    {double secs=st.elapsed>0?st.elapsed:1;   /* game time the residents ran since the reset (map loads included) */
     Con_Printf("  stuck searches (start in solid, AMBIENT-UNSTUCK-FLOOD-61) over %.0f s: residents' steps %lu (%.2f/s), "
                "settled %lu of %lu (settle %s), %lu position tests; every body %lu (%lu tests, %lu found no "
                "clear spot)\n",secs,st.unsticks,st.unsticks/secs,st.settled,st.settles,settle_on?"on":"off",
                st.unstick_tests,aw_stuck_searches-stuck_base,aw_stuck_tests-stuck_tests_base,aw_stuck_failed-stuck_failed_base);}
    {float shift[3];
     Con_Printf("  doors (%s, WANDER-DOOR-RULE-66): %d load doors and %d hinged doors here; %lu checks over %lu doors, %lu "
                "with a door ahead; %lu idle residents sent on, %lu stuck walkers to another destination (%lu "
                "destinations dropped)\n",doors_on?"on":"off",AW_PlacedDoors(shift),AW_HingedDoorCount(),st.door_checks,
                st.door_tests,st.door_found,st.door_idles,st.door_stuck,st.door_dropped);}
    Con_Printf("  routes at the placement (WANDER-DOOR-AFTER-LOAD-67): %lu placements told, %lu packages started away from "
               "their placement (a saved place), %lu running packages given the destination where their actor stands\n",
               st.placed,st.away,st.current);
    Con_Printf("  script packages: travels %lu (%lu done, %lu of them after 2 s near the target), follows %lu, escorts "
               "%lu (%lu follows and escorts done); followers through a door with the player %lu\n",st.travels,
               st.travels_done,st.travels_near,st.follows,st.escorts,st.follows_done,st.crossed);
    /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): a blocked travel's side-steps and its end rule */
    Con_Printf("  a blocked travel (travelend %s): %lu evasions (side-steps of OpenMW's obstacle check), %lu travels given "
               "up after %d evasions in a row%s\n",travelend_openmw?"openmw":"old",st.evasions,st.travel_giveups,
               AW_AMBIENT_EVADE_ROUNDS,travelend_openmw?" (none now: openmw never gives one up)":"");
    /* FOLLOW-START-SIGHT-FROM-FEET-74: a follow starts once its target is near and in sight eye to eye (eye_level) */
    Con_Printf("  follow starts (the target near and in sight, eye to eye): %lu started, %lu checks with the target "
               "near but out of sight\n",st.follows_started,st.follow_unseen);
    /* ACTOR-PACKAGES-NOT-HELD-66: the records' package lists (their travels, follows and escorts are counted above too) */
    {   int n=0,held=0;   /* the status's own i serves (no second one to shadow it) */
        for(i=0;i<SLOTS;i++)if(slots[i].e && slots[i].seq_n){n++;if(slots[i].seq_hold && slots[i].seq_hold!=SEQ_SKIP)held++;}
        Con_Printf("  record package lists: %ld in the table (%ld bytes; %s), %d actors run one now (%d waiting to start a "
                   "package); %lu lists begun, %lu packages started, %lu ended, %lu waits (a target not here, a point out of "
                   "range), %lu ended at once (Activate, no destination), %lu lists cancelled by a script's package\n",
                   seq_records,seq_bytes,seq_tried>0?"read":seq_tried<0?"not in this build":"not read yet",n,held,
                   st.seq_lists,st.seq_starts,st.seq_ends,st.seq_holds,st.seq_skips,st.seq_cancels);
    }
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: how they ended (aw_ambient.h AW_AMBIENT_END_*) */
        static const char *const kinds[3]={"travel","follow","escort"};char b[512];int k,r,n=0;
        for(k=0;k<3;k++){
            n+=snprintf(b+n,sizeof(b)-(size_t)n,"%s%s",k?"; ":"",kinds[k]);
            for(r=0;r<AW_AMBIENT_ENDS && n<(int)sizeof(b);r++)
                n+=snprintf(b+n,sizeof(b)-(size_t)n," %s %lu",AW_AmbientEndName(r),st.ends[k][r]);
        }
        Con_Printf("  script package ends: %s\n",b);
    }
    {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: OpenMW's travel end rule on our walks (a shadow: it decides nothing) */
        char b[720];int k;   /* the status's own i (its slot loop) serves here too: a second one shadowed it */
        Con_Printf("  OpenMW's travel end rule on our walks (diagnostics only): both done %lu, ours done and OpenMW going "
                   "%lu, ours going and OpenMW done %lu, both going %lu; at our end QUALIFIED %lu, NEAR_PENDING %lu, "
                   "OUTSIDE %lu (possibly early: OUTSIDE at our STUCK %lu), INTERRUPTED %lu; %lu travels not noted (16 ran)\n",
                   shadow_cells[AW_SHADOW_BOTH_DONE],shadow_cells[AW_SHADOW_OURS_DONE],shadow_cells[AW_SHADOW_OPENMW_DONE],
                   shadow_cells[AW_SHADOW_BOTH_GOING],shadow_verdicts[AW_SHADOW_QUALIFIED],
                   shadow_verdicts[AW_SHADOW_NEAR_PENDING],shadow_verdicts[AW_SHADOW_OUTSIDE],shadow_early,
                   shadow_verdicts[AW_SHADOW_INTERRUPTED],notes_full);
        for(k=0;k<TRAVEL_RECORDS && (unsigned long)k<records_made;k++){
            i=(int)((records_made-1-(unsigned long)k)%TRAVEL_RECORDS);
            AW_AmbientTravelRecordLine(b,sizeof(b),&records[i]);Con_Printf("    %s\n",b);
        }
        if(slots_world==sv.worldmodel)
            for(i=0;i<SLOTS;i++)
                if(slots[i].e && slots[i].travel==1 && travel_record(&slots[i],AW_AMBIENT_NOT_ENDED,0,b,sizeof(b)))
                    Con_Printf("    %s\n",b);
    }
    {int k,off=0;for(k=0;k<SLOTS;k++)off+=slots[k].e && slots[k].off_ground;
     Con_Printf("  where the collision does not hold the ground (offground %s, CHIM-COLLISION-WALKS-67): %lu route steps "
                "without it, %lu waits (no route), %d actors off it now, %lu set on the floor when it came back (%lu "
                "found none); steep-contact steps (steep %s) %lu\n",offground_on?"on":"off",st.route_steps,
                st.ground_waits,off,st.rejoined,st.rejoin_missed,aw_actor_steep?"on":"off",aw_actor_steep_steps-steep_base);}
    Con_Printf("  where a walk starts (routestart %s, GUARD-STUCK-FACING-WALL-70): %lu walks from the grid point nearest the "
               "walker, %lu of them elsewhere than the old way's, %lu past that point (the next one in clear view); "
               "progress %s: %lu steps closer by less than half a step, %lu walks ended by them\n",
               routestart_on?"on":"off",st.route_starts,st.route_moved,st.route_skips,progress_on?"on":"off",st.slides,
               st.slide_stops);
    Con_Printf("  cost: %.3f ms per think, worst frame %.3f ms\n",st.thinks?st.seconds*1000.0/st.thinks:0.0,st.worst*1000.0);
}
/* "chim actors ambient [on|off|think S|list|trace REF [LINES] [RADIUS]|travelend [openmw|old]|reset]" (aw_actors.c
 * forwards it; arguments from the fourth word) */
void AW_AmbientCommand(void) {
    const char *a=Cmd_Argc()>3?Cmd_Argv(3):"status";
    if(!strcmp(a,"on") || !strcmp(a,"off")){
        ambient_on=a[1]=='n';
        if(!ambient_on){int i;for(i=0;i<SLOTS;i++)if(slots[i].e)release(&slots[i],1);}
        /* the answer says what it does and what was loaded (DBG-MWSCRIPT-SILENT-56) */
        Con_Printf("Ambient: %s (default on, not saved): %s\n",ambient_on?"ON":"OFF",ambient_on?
                   "placed actors run their compiled Wander packages (id1/npc-ambient.lut): walks inside the "
                   "package's distance along the cell's path grid, idles by the package's chances; MWScript "
                   "AIWander sets a package here":"every actor stands; chim actors ambient on walks them again");
        if(ambient_on && load())
            Con_Printf("Ambient table: id1/%s AWAM1, %ld actors, %ld bytes resident (routes read per actor)\n",path,
                       table.rows,resident_size);
        else if(ambient_on)Con_Printf("Ambient table: id1/%s not loaded (%s)\n",path,
                                      loaded<0?"not in this image, or damaged":"not read");
    }
    else if(!strcmp(a,"think") && Cmd_Argc()>4){
        float v=(float)Q_atof(Cmd_Argv(4));
        think_interval=v<.05f?.05f:v>.5f?.5f:v;
        Con_Printf("Ambient: think every %.2f s\n",think_interval);
    }
    else if(!strcmp(a,"steplog") && Cmd_Argc()>4){
        steplog=aw_actor_step_diag=!strcmp(Cmd_Argv(4),"on");Con_Printf("Ambient: failed-step log %s\n",steplog?"on":"off");
    }
    else if(!strcmp(a,"aggro") && Cmd_Argc()>4){
        aggro_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: aggro on sight %s (default on, not saved): creatures with a Fight that reaches 100 at "
                   "their distance attack the player they see (OpenMW's fight-distance rule)\n",aggro_on?"ON":"OFF");
    }
    else if(!strcmp(a,"drop") && Cmd_Argc()>4){
        drop_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: drop %s (default on, not saved): %s\n",drop_on?"ON":"OFF",drop_on?
                   "a walking creature without a baked ground point is put on what is under it (up to a cell, OpenMW)":
                   "the old way: every actor snaps at most 32 units down onto the ground");
    }
    else if(!strcmp(a,"doors") && Cmd_Argc()>4){
        doors_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: doors %s (default on, not saved): %s\n",doors_on?"ON":"OFF",doors_on?
                   "an idle wanderer facing a door within 1.6 x the activation distance walks on, and a walker stuck "
                   "by a door takes another destination (OpenMW's door rule)":
                   "the old way: no door rule, a wanderer can stand in front of a door");
    }
    else if(!strcmp(a,"offground") && Cmd_Argc()>4){
        offground_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: offground %s (default on, not saved): %s\n",offground_on?"ON":"OFF",offground_on?
                   "a walker where the collision does not hold the ground (far from the player) walks its route without "
                   "it, and stands on the floor again once it is held; a walk without a route waits there":
                   "the old way: every step against the collision; a walker out there finds no floor and stands");
    }
    else if(!strcmp(a,"steep") && Cmd_Argc()>4){
        aw_actor_steep=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: steep %s (default on, not saved): %s\n",aw_actor_steep?"ON":"OFF",aw_actor_steep?
                   "an actor's step into a too-steep face slides along it as along a wall, and one on such a face "
                   "that does not rise holds where walkable ground lies under the box's centre within OpenMW's ground "
                   "test (64 original units), as the player's walk goes on there":
                   "the old way: such a step is refused");
    }
    else if(!strcmp(a,"settle") && Cmd_Argc()>4){
        settle_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: settle %s (default on, not saved): %s\n",settle_on?"ON":"OFF",settle_on?
                   "a walker whose failed step started inside solid stands once on the clear spot the stuck search finds":
                   "the old way: a failed step puts the walker back inside, and its next steps search again");
    }
    else if(!strcmp(a,"routestart") && Cmd_Argc()>4){
        routestart_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: routestart %s (default on, not saved): %s\n",routestart_on?"ON":"OFF",routestart_on?
                   "a walk starts at the grid point nearest where the walker stands, or at the next one when it already "
                   "stands past it and that one is in clear view (OpenMW's path from the actor's position)":
                   "the old way: a walk starts at the next point after the walk before's destination, wherever the "
                   "walker stands");
    }
    else if(!strcmp(a,"progress") && Cmd_Argc()>4){
        progress_on=!strcmp(Cmd_Argv(4),"on");
        Con_Printf("Ambient: progress %s (default on, not saved): %s\n",progress_on?"ON":"OFF",progress_on?
                   "a step that brings a wanderer closer to its waypoint by less than half the step (along a wall it "
                   "walks into) counts toward the ten stuck steps (OpenMW's obstacle check)":
                   "the old way: only a step that does not move counts");
    }
    else if(!strcmp(a,"travelend")){
        /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): "chim actors ambient travelend [openmw|old]" (dbg travelend;
         * bare: which one) */
        if(Cmd_Argc()>4 && (!strcmp(Cmd_Argv(4),"openmw") || !strcmp(Cmd_Argv(4),"old")))
            travelend_openmw=!strcmp(Cmd_Argv(4),"openmw");
        else if(Cmd_Argc()>4){Con_Printf("Ambient: travelend openmw or old\n");return;}
        Con_Printf("Ambient: travelend %s (default old, not saved): %s\n",travelend_openmw?"openmw":"old",travelend_openmw?
                   "a blocked travel side-steps as OpenMW's obstacle check does and goes on until it arrives or stands "
                   "near its target for 2 s, as OpenMW's AiTravel (its script waits for it as long as that takes)":
                   "a blocked travel side-steps as OpenMW's obstacle check does and gives up after 7 evasions in a row that "
                   "took it neither to another leg nor 64 original units nearer (about 19 s held still), and its script "
                   "goes on");
    }
    else if(!strcmp(a,"put") && Cmd_Argc()>7){
        /* "chim actors ambient put SLOT X Y Z [GX GY]" (AMBIENT-UNSTUCK-FLOOD-61, for the collision owner): the
         * slot's actor ("list" numbers them) stands at X Y Z (map units, as "list" prints them), with GX GY it walks
         * straight there (a manual walk, a walk to a spot near the start's rules since v0.0.76: its obstacle check ends
         * it, it turns toward the goal on arrival); without, it chooses again. Not saved. */
        int i=Q_atoi(Cmd_Argv(4));slot_t *s=i>=0 && i<SLOTS?&slots[i]:NULL;
        if(!s || !s->e)Con_Printf("Ambient: no actor in slot %d\n",i);
        else{
            s->e->v.origin[0]=(float)Q_atof(Cmd_Argv(5));s->e->v.origin[1]=(float)Q_atof(Cmd_Argv(6));
            s->e->v.origin[2]=(float)Q_atof(Cmd_Argv(7));VectorCopy(s->e->v.origin,s->e->v.oldorigin);
            SV_LinkEdict(s->e,false);stop_walk(s);s->state=S_CHOOSE;
            if(Cmd_Argc()>9){
                s->manual_goal[0]=(float)Q_atof(Cmd_Argv(8));s->manual_goal[1]=(float)Q_atof(Cmd_Argv(9));
                s->manual_walk=1;begin_walk(s);AW_AmbientObstacleStart(&s->obstacle);
            }
            Con_Printf("Ambient: %s put at %.2f %.2f %.2f%s (%s)\n",source_id(s->e),s->e->v.origin[0],s->e->v.origin[1],
                       s->e->v.origin[2],s->manual_walk?", walking straight to the goal":"",
                       SV_TestEntityPosition(s->e)?"inside solid":"clear");
        }
    }
    else if(!strcmp(a,"reset")){
        int i;memset(&st,0,sizeof(st));records_made=notes_full=shadow_early=0;memset(shadow_cells,0,sizeof(shadow_cells));
        memset(shadow_verdicts,0,sizeof(shadow_verdicts));stuck_base=aw_stuck_searches;stuck_tests_base=aw_stuck_tests;stuck_failed_base=aw_stuck_failed;
        steep_base=aw_actor_steep_steps;
        for(i=0;i<SLOTS;i++)slots[i].unsticks=0;
        Con_Printf("Ambient: counters reset\n");
    }
    else if(!strcmp(a,"trace") && Cmd_Argc()>4){
        /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the bounded trace of one actor (atrace, above AW_AmbientPhysics) */
        float ref=!strcmp(Cmd_Argv(4),"off")?0:(float)Q_atof(Cmd_Argv(4));
        int lines=Cmd_Argc()>5?Q_atoi(Cmd_Argv(5)):2000;
        if(atrace.ref){atrace_same_out();atrace_finish();}
        memset(&atrace,0,sizeof(atrace));
        if(ref>0 && lines>0){atrace.ref=ref;atrace.left=lines;atrace.radius=Cmd_Argc()>6?(float)Q_atof(Cmd_Argv(6)):64;}
        AW_MwvmTrace(atrace.ref>0?(uint32_t)ref:0,atrace.ref>0?lines:0,atrace_out);
        if(atrace.ref>0)Con_Printf("Ambient: trace of reference %ld on, %d lines at most each for its package (ai) and its script (script), within %.0f of a travel's target\n",(long)ref,lines,atrace.radius);
        else Con_Printf("Ambient: trace off\n");
    }
    else if(!strcmp(a,"list")){
        int i;
        for(i=0;i<SLOTS;i++)if(slots[i].e){
            slot_t *s=&slots[i];
            /* "home": where its routes start (its placement since v0.0.67, WANDER-DOOR-AFTER-LOAD-67) */
            Con_Printf("%3d %-24s ref %ld state %d dist %u dests %u/%u cur %u goal %u at %d%s%s%s at %.0f %.0f %.0f home %.0f %.0f %.0f flags %u ground %.0f scale %.3f unsticks %u model %s%s%s\n",
                       i,source_id(s->e),(long)s->ref,s->state,s->pkg.distance,s->pkg.count,s->pkg.destinations,s->pkg.cur,
                       s->goal,s->at,s->pkg.manual?" manual":"",s->can_walk?"":" no-walk",
                       s->travel==1?" TRAVEL":s->travel==2?" TRAVEL-DONE":s->travel==5?" ESCORT":s->travel>=3?" FOLLOW":"",
                       s->e->v.origin[0],s->e->v.origin[1],
                       s->e->v.origin[2],s->home[0],s->home[1],s->home[2],s->flags,field(s->e,"aw_ground_mode",-1),
                       field(s->e,"aw_scale",1),s->unsticks,
                       s->e->v.model?pr_strings+s->e->v.model:"-",AW_CombatSlotState(s->e,NULL)?" fighting":"",
                       s->off_ground?" offground":"");
            if(s->travel==1 || s->travel==2){
                /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: what the travel's end rules read (travel_end: the arrival
                 * strictly within AW_AMBIENT_TRAVEL_ARRIVE, v0.0.76; its obstacle check; OpenMW aitravel.cpp: the
                 * distance in the plane less the half height) and how its next step would move (AW_AmbientGroundMove
                 * toward the target). A readout only: nothing is changed. */
                float tx=s->travel_to[0]-s->e->v.origin[0],ty=s->travel_to[1]-s->e->v.origin[1];
                float plane=(float)sqrt(tx*tx+ty*ty),half=(s->e->v.maxs[2]-s->e->v.mins[2])*.5f;
                int here=ground_at(s->e->v.origin),there=ground_at(s->travel_to),
                    mode=AW_AmbientGroundMove(here,there,!s->manual_walk && s->at>=0,offground_on);
                Con_Printf("    travel to %.1f %.1f %.1f: %.1f in the plane (arrival %.0f), half height %.1f, beyond it "
                           "%.1f; obstacle %s, %u evasions in a row of %u in all, %s, ground here %d at the target %d, "
                           "move %s\n",
                           s->travel_to[0],s->travel_to[1],s->travel_to[2],plane,AW_AMBIENT_TRAVEL_ARRIVE,half,plane-half,
                           AW_AmbientObstacleName(s->obstacle.state),(unsigned)s->obstacle.rounds,
                           (unsigned)s->obstacle.evasions,s->manual_walk?"straight":"on routes",here,there,
                           mode==AW_AMBIENT_MOVE_STEP?"step":mode==AW_AMBIENT_MOVE_ROUTE?"route":"wait");
            }
        }
    }
    else status();
}
/* CRIME-59 (aw_crime.h aw_crime_pursue; OpenMW 0.51 aipursue.cpp): an alarmed guard pursues the player to arrest: the
 * follow above toward the player at once (not waiting until the player is near), with no duration; ON 0 ends it.
 * The crime rules' tick talks when it is near (aw_crime.c). OpenMW makes the pursuer run; here it walks at the
 * follow's pace. */
static int pursue(edict_t *e,int on) {
    slot_t *s;edict_t *p=player();
    if(!e || e->free || !p)return 0;
    if(!on){
        if((s=slot_for(e))!=NULL && (s->travel==3 || s->travel==4) && s->follow_num==NUM_FOR_EDICT(p))follow_done(s,AW_AMBIENT_END_INTERRUPTED,"the pursuit called off");
        return 1;
    }
    if(!AW_AmbientFollow(e,p,0,NULL) || !(s=slot_for(e)))return 0;
    s->travel=4;                                    /* active now: the pursuit does not wait to be in sight */
    return 1;
}
extern void (*aw_ambient_cmd)(void);   /* aw_actors.c: "chim actors ambient" */
void AW_AmbientInit(void) {
    aw_ambient_cmd=AW_AmbientCommand;
    Cvar_RegisterVariable(&ambient_areas_cvar);      /* AMBIENT-WALK-PER-AREA-60 */
    /* the actor record's two hooks (aw_mwhost.c): the scripts' AIWander sets this package; the walk speed is the
     * record's Speed attribute (-1 without one: the stand-in 50) */
    aw_mwscript_wander=AW_AmbientWander;
    aw_mwscript_travel=AW_AmbientTravel;aw_mwscript_travel_by=travel_by;
    aw_mwscript_follow=AW_AmbientFollow;
    aw_mwscript_package=AW_AmbientPackage;           /* AIFollowCell, AIEscort, AIEscortCell (v0.0.62) */
    /* GetCurrentAIPackage / GetAIPackageDone (v0.0.69-dev9, FARGOTH-STASH-STUMP-69): declared with the reader in v0.0.54
     * and never set, so every script read -1 and "not done" and waited for ever after an AITravel (Fargoth's night
     * walk stood at its first leg, lookoutScript's walkstate 3) */
    aw_mwscript_ai_package=AW_AmbientAiPackage;
    aw_mwscript_followers=AW_AmbientFollowersOf;     /* the followers through a door (v0.0.62) */
    aw_actor_walks=walks_on_ground;                  /* CREATURE-FLOATING-62: aw_scene.c AW_NPCFloor's drop */
    aw_actor_creature=slot_creature;                 /* FOCUS-NPC-OVERRIDES-ITEM-62: aw_scene.c's use box */
    aw_mwscript_packages_export=AW_AmbientPackagesExport;
    aw_mwscript_packages_import=AW_AmbientPackagesImport;
    aw_ambient_speed_attribute=AW_MwscriptSpeedAttribute;
    aw_ambient_forced_run=AW_MwscriptForcedRun;      /* ForceRun (v0.0.63, MWSCRIPT-GAPS-63) */
    aw_ambient_follow_start=AW_FollowStart;          /* the companion's follow think (v0.0.63, ESCORT-FOLLOW-63) */
    aw_ambient_follow_think=AW_FollowThink;
    aw_crime_pursue=pursue;                          /* CRIME-59: the guards' pursuit to arrest */
    aw_actors_placed=AW_AmbientPlacedAt;             /* WANDER-DOOR-AFTER-LOAD-67: the routes at the placement */
    AW_MoveSettingsDefault(&move_defaults);
}
#endif
