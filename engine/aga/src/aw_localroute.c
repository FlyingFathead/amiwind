/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_localroute.c: the local route search (aw_localroute.h; GOTO-AVOIDANCE-ONE-SIDE-ONLY-75), no engine dependencies
 * (tests/aga_localroute_test.c): the lattice round the player, A* over its steps as the player's movement takes them,
 * the probes budgeted, the failed approaches, the route straightened and followed. */
#include <math.h>
#include <string.h>
#include "aw_localroute.h"

#define COST_UNIT 16.0f       /* the costs are kept in 1/16 units */
#define NO_STEP 255
#define F_STOOD 1
#define F_CLOSED 2
#define F_QUEUED 4
#define F_OBJECT 8            /* stood on an object's top, not the land (the floor probe's *blocker) */
#define F_LIP 16              /* a step between it and a point stood on refused as a rise (judge's rules 2 and 4) */
#define F_SLIDE 32            /* slid on, not stood on: a floor too steep to stand on, reached down a slide (aw_localroute.h
                               * SLIDES; a plan with drops only) */
#define F_SWIM 64             /* swum, not stood on: the box's middle in water (aw_localroute.h SWIMS; a plan that swims) */
#define F_STEEP 128           /* a floor too steep to stand on found there, not above the point it was looked for from
                               * (aw_localroute.h LEDGES) */
#define Z_UNIT 8.0f           /* the heights are kept in 1/8 units from the start's */

static const char *const kind_names[AW_LR_KINDS]={"open","solid","steep","drop","rise","water","not loaded",
                                                   "failed before","corner","too deep to fall","outside the corridor"};
const char *AW_LocalKindName(int kind){return kind>=0 && kind<AW_LR_KINDS?kind_names[kind]:"?";}
static const signed char step_dx[8]={1,1,0,-1,-1,-1,0,1};
static const signed char step_dy[8]={0,1,1,1,0,-1,-1,-1};
static const unsigned char order[8]={0,2,4,6,1,3,5,7};   /* the side steps first: a diagonal needs both open */

int AW_LocalSize(int k){return k<=0?AW_LR_SIZE0:k==1?AW_LR_SIZE1:AW_LR_SIZE2;}
float AW_LocalSpacing(int k){return k>=2?AW_LR_STEP_WIDE:AW_LR_STEP;}
float AW_LocalSearchSpan(const aw_lr_search_t *s){return (float)(s->size-1)*s->step;}
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77 (aw_localroute.h THE BUDGET): the widest lattice searched to its end, the others the
 * quick plan's limit */
long AW_LocalPlanTraces(int size,float step){
    return step>=AW_LR_STEP_WIDE?(long)size*(long)size*AW_LR_POINT_TRACES:AW_LR_PLAN_TRACES;
}
/* the next lattice after K's plan S with no way: the one of the same spacing and more points only when S met its edge or
 * its goal lay past it (else it repeats S point for point), then the widest; none after the widest */
int AW_LocalNextLattice(int k,const aw_lr_search_t *s){
    if(k>=AW_LR_SIZES-1)return -1;
    if(k==0 && s && !s->edge && s->goal_inside)return 2;
    return k+1;
}

/* ---- failed approaches ---- */
static float flat2(const float *a,const float *b){
    float x=b[0]-a[0],y=b[1]-a[1];
    return x*x+y*y;
}
static int alive(const aw_lr_fail_t *f,double now){
    return f->used && !(f->used&AW_LR_FAIL_ASIDE) && (f->until<=0 || now<f->until);
}
void AW_LocalFailsClear(aw_lr_fails_t *t){memset(t,0,sizeof(*t));}
void AW_LocalFailsAside(aw_lr_fails_t *t,int on){
    int i;
    for(i=0;i<AW_LR_FAILS;i++)if(t->f[i].used)t->f[i].used=(t->f[i].used&~AW_LR_FAIL_ASIDE)|(on?AW_LR_FAIL_ASIDE:0);
}
void AW_LocalFailAdd(aw_lr_fails_t *t,const float at[3],const float dir[2],int being,double now){
    aw_lr_fail_t *f=&t->f[t->next];float len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);
    t->next=(t->next+1)%AW_LR_FAILS;
    f->at[0]=at[0];f->at[1]=at[1];f->at[2]=at[2];
    f->dir[0]=len>0?dir[0]/len:1;f->dir[1]=len>0?dir[1]/len:0;
    f->until=being?now+AW_LR_BEING_SECONDS:0;f->used=1;
}
void AW_LocalFailsAge(aw_lr_fails_t *t){
    int i;
    for(i=0;i<AW_LR_FAILS;i++)if(t->f[i].used)t->f[i].used=2|(t->f[i].used&AW_LR_FAIL_ASIDE);
}
int AW_LocalFailsForget(aw_lr_fails_t *t,double now){
    int i,n=0;
    for(i=0;i<AW_LR_FAILS;i++)if(t->f[i].used==2){n+=alive(&t->f[i],now);t->f[i].used=0;}
    return n;
}
int AW_LocalFailHit(const aw_lr_fails_t *t,const float a[3],const float b[3],double now){
    float d[2],len;int i;
    if(!t)return 0;
    d[0]=b[0]-a[0];d[1]=b[1]-a[1];len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<=0)return 0;
    d[0]/=len;d[1]/=len;
    for(i=0;i<AW_LR_FAILS;i++){
        const aw_lr_fail_t *f=&t->f[i];
        if(!alive(f,now) || flat2(a,f->at)>AW_LR_FAIL_NEAR*AW_LR_FAIL_NEAR || fabs(a[2]-f->at[2])>AW_LR_LEVEL)continue;
        if(d[0]*f->dir[0]+d[1]*f->dir[1]>=0.7071f)return 1;
    }
    return 0;
}
int AW_LocalFailsOnLine(const aw_lr_fails_t *t,const float a[3],const float goal[3],double now){
    float d[2],len,u,px,py;int i,n=0;
    if(!t)return 0;
    d[0]=goal[0]-a[0];d[1]=goal[1]-a[1];len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<=0)return 0;
    d[0]/=len;d[1]/=len;
    for(i=0;i<AW_LR_FAILS;i++){
        const aw_lr_fail_t *f=&t->f[i];
        if(!alive(f,now) || d[0]*f->dir[0]+d[1]*f->dir[1]<0.5f)continue;
        u=(f->at[0]-a[0])*d[0]+(f->at[1]-a[1])*d[1];
        if(u<-AW_LR_FAIL_NEAR || u>len)continue;
        if(u<0)u=0;
        px=a[0]+d[0]*u-f->at[0];py=a[1]+d[1]*u-f->at[1];
        if(px*px+py*py<=AW_LR_FAIL_NEAR*AW_LR_FAIL_NEAR)n++;
    }
    return n;
}

/* ---- the lattice ---- */
unsigned long AW_LocalSearchBytes(int size){
    unsigned long n=(unsigned long)size*(unsigned long)size;
    /* g, heights, heap, places in it, from, flags, open, tried, the column clear over it */
    return n*(sizeof(unsigned long)+sizeof(short)+2*sizeof(unsigned short)+5);
}
static void point_of(const aw_lr_search_t *s,int n,float out[3]){
    out[0]=s->ox+(float)(n%s->size)*s->step;out[1]=s->oy+(float)(n/s->size)*s->step;
    out[2]=s->z0+(float)s->z[n]/Z_UNIT;
}
static int neighbour(const aw_lr_search_t *s,int n,int d){
    int i=n%s->size+step_dx[d],j=n/s->size+step_dy[d];
    if(i<0 || j<0 || i>=s->size || j>=s->size)return -1;
    return j*s->size+i;
}
static float goal_flat(const aw_lr_search_t *s,int n){
    float p[3];point_of(s,n,p);
    return (float)sqrt(flat2(p,s->goal));
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: point N stood on the floor the target is used from (a plan with drops) */
static int landed(const aw_lr_search_t *s,int n){
    float z;
    if(!(s->drop_most>0) || !(s->flags[n]&F_STOOD) || (s->flags[n]&(F_SLIDE|F_SWIM)))return 0;   /* swum: no floor */
    z=s->z0+(float)s->z[n]/Z_UNIT;
    return z>=s->land_lo && z<=s->land_hi;
}
static int in_region(const aw_lr_search_t *s,int n){
    float p[3],flat;int k;
    for(k=0;k<s->not_ends;k++)if(s->not_end[k]==n)return 0;   /* AW_LocalSearchNotThere */
    point_of(s,n,p);flat=(float)sqrt(flat2(p,s->goal));
    /* a plan with drops (aw_localroute.h DROPS): the target's floor; the goal's reach on another floor is no end; a
     * point slid on is none (GOTO-WAYPOINT-BELOW-NO-DROP-77: nobody stands there) */
    if(s->drop_most>0)return !(s->flags[n]&F_SLIDE) && (landed(s,n) || (!s->goal_inside && flat<=s->region));
    if(!s->goal_inside)return flat<=s->region;
    return flat<=s->reach && (!s->goal_level || AW_LocalLevelOk(p[2]-s->goal[2],flat));
}
static unsigned long estimate(const aw_lr_search_t *s,int n){
    float left=goal_flat(s,n)-(s->goal_inside?s->reach:s->region);
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: in a plan with drops a point stood on above the target's floor has at least its
     * height over that floor left (step_cost: a stair down and a drop each cost the height they go down), so the floor
     * round the target above it is not searched before its edges */
    if(s->drop_most>0 && (s->flags[n]&F_STOOD)){
        float z=s->z0+(float)s->z[n]/Z_UNIT;
        if(left<0)left=0;
        if(z>s->land_hi)left+=(z-s->land_hi)*AW_LR_CLIMB;
    }
    return left>0?(unsigned long)(left*COST_UNIT):0;
}
/* the heap of queued points, by cost + AW_LR_GREED x estimate */
static unsigned long key(const aw_lr_search_t *s,int n){return s->g[n]+(unsigned long)(AW_LR_GREED*(float)estimate(s,n));}
static void heap_set(aw_lr_search_t *s,int k,int n){s->heap[k]=(unsigned short)n;s->at[n]=(unsigned short)k;}
static void heap_up(aw_lr_search_t *s,int k){
    int n=s->heap[k];unsigned long kn=key(s,n);
    while(k>0){
        int up=(k-1)/2;
        if(key(s,s->heap[up])<=kn)break;
        heap_set(s,k,s->heap[up]);k=up;
    }
    heap_set(s,k,n);
}
static void heap_down(aw_lr_search_t *s,int k){
    int n=s->heap[k];unsigned long kn=key(s,n);
    for(;;){
        int c=2*k+1;
        if(c>=s->heap_n)break;
        if(c+1<s->heap_n && key(s,s->heap[c+1])<key(s,s->heap[c]))c++;
        if(key(s,s->heap[c])>=kn)break;
        heap_set(s,k,s->heap[c]);k=c;
    }
    heap_set(s,k,n);
}
static void queue(aw_lr_search_t *s,int n){
    if(s->flags[n]&F_QUEUED){heap_up(s,s->at[n]);return;}
    s->flags[n]|=F_QUEUED;
    heap_set(s,s->heap_n,n);s->heap_n++;
    heap_up(s,s->heap_n-1);
}
static int unqueue(aw_lr_search_t *s){
    int n=s->heap[0];
    s->heap_n--;
    if(s->heap_n>0){heap_set(s,0,s->heap[s->heap_n]);heap_down(s,0);}
    s->flags[n]&=(unsigned char)~F_QUEUED;
    return n;
}

void AW_LocalSearchBegin(aw_lr_search_t *s,void *block,int size,float step,const float start[3],const float goal[3],
                         int goal_level,float reach,const aw_lr_io_t *io,const aw_lr_fails_t *fails,double now){
    unsigned long n=(unsigned long)size*(unsigned long)size;unsigned char *b=(unsigned char *)block;
    int c=size/2,first;float progress;
    memset(s,0,sizeof(*s));
    memset(block,0,AW_LocalSearchBytes(size));
    s->size=size;s->step=step;s->cells=(int)n;s->block=block;s->io=io;s->fails=fails;s->now=now;
    s->g=(unsigned long *)b;b+=n*sizeof(unsigned long);
    s->z=(short *)b;b+=n*sizeof(short);
    s->heap=(unsigned short *)b;b+=n*sizeof(unsigned short);
    s->at=(unsigned short *)b;b+=n*sizeof(unsigned short);
    s->from=b;b+=n;s->flags=b;b+=n;s->open=b;b+=n;s->tried=b;b+=n;s->clear=b;
    memset(s->from,NO_STEP,n);
    s->limit=AW_LocalPlanTraces(size,step);   /* GOTO-LOCAL-SEARCH-PROBE-CAP-77 */
    s->ox=start[0]-(float)c*step;s->oy=start[1]-(float)c*step;s->z0=start[2];
    s->goal[0]=goal[0];s->goal[1]=goal[1];s->goal[2]=goal[2];s->goal_level=goal_level;
    s->reach=reach<step*0.75f?step*0.75f:reach;
    s->start_left=(float)sqrt(flat2(start,goal));
    /* the goal inside the lattice (two points short of its edge): its own reach; else the plan goes most of the way
     * across: every point that much nearer to it */
    progress=(float)(c-4)*step;
    s->goal_inside=fabs(goal[0]-start[0])<=(float)(c-2)*step && fabs(goal[1]-start[1])<=(float)(c-2)*step;
    s->region=s->start_left-progress;
    first=c*size+c;
    s->flags[first]=F_STOOD;s->z[first]=0;s->g[first]=0;
    s->current=-1;s->end=-1;s->best=-1;s->state=AW_LR_RUNNING;s->drop_at=-1;s->closest=-1;
    queue(s,first);
}
void AW_LocalSearchDrops(aw_lr_search_t *s,float most,float look,float land_lo,float land_hi){
    if(!(most>0)){s->drop_most=0;return;}
    s->drop_most=most;
    s->fall_look=look>AW_LR_FALL_LOOK?look:AW_LR_FALL_LOOK;
    if(s->fall_look<most)s->fall_look=most;
    s->land_lo=land_lo;s->land_hi=land_hi;
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (aw_localroute.h SWIMS): he swims with the box's middle at X Y H where SV_CheckWater
 * reads waterlevel 2 (sv_phys.c): the point of his feet (AW_LR_SWIM_FEET under the middle) and the middle both in water
 * or slime (IO->water: a point's contents, no trace; lava is walked). 0 with no water probe. Up to 30e2c3b714 the middle
 * alone was asked: the box's middle in a layer of water with the feet in the dry gap under it read as swum */
static int swims_at(const aw_lr_io_t *io,float x,float y,float h){
    return io->water && io->water(io->context,x,y,h-AW_LR_SWIM_FEET) && io->water(io->context,x,y,h);
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (aw_localroute.h SWIMS): the swim height under the water's SURFACE; a start in the
 * water swims at its own height (the depth he swims at: no sink, no lift), and is swum */
int AW_LocalSearchSwim(aw_lr_search_t *s,float surface){
    int c=s->size/2,first=c*s->size+c;
    if(!s->io || !s->io->water)return 0;
    s->swim=1;s->swim_z=surface-AW_LR_SWIM_DEPTH;
    if(swims_at(s->io,s->ox+(float)c*s->step,s->oy+(float)c*s->step,s->z0)){
        s->swim_z=s->z0;s->flags[first]|=F_SWIM;
    }
    return 1;
}
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77 (aw_localroute.h THE CORRIDOR) */
void AW_LocalSearchCorridor(aw_lr_search_t *s,const float a[2],const float b[2],float half){
    if(!(half>0) || !a || !b){s->corridor_half=0;return;}
    s->corridor_a[0]=a[0];s->corridor_a[1]=a[1];s->corridor_b[0]=b[0];s->corridor_b[1]=b[1];s->corridor_half=half;
}
float AW_LocalCorridorOff(const aw_lr_search_t *s,float x,float y){
    float dx=s->corridor_b[0]-s->corridor_a[0],dy=s->corridor_b[1]-s->corridor_a[1],l2=dx*dx+dy*dy,t,px,py;
    t=l2>0?((x-s->corridor_a[0])*dx+(y-s->corridor_a[1])*dy)/l2:0;
    t=t<0?0:t>1?1:t;
    px=s->corridor_a[0]+dx*t-x;py=s->corridor_a[1]+dy*t-y;
    return (float)sqrt(px*px+py*py);
}

/* ---- a step ---- */
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77 (aw_localroute.h THE CORRIDOR): the wall, from the popped point nearest the goal (N),
 * the step in direction D toward the goal closed by KIND: an object met (a solid) before any other kind, then the step
 * most toward the goal; a corner, a failed approach and the corridor's own edge are none */
static void wall_seen(aw_lr_search_t *s,int n,int d,int kind,int blocker){
    float a[3],gx,gy,gl,toward;int was,is;
    if(kind==AW_LR_CORNER || kind==AW_LR_FAILED || kind==AW_LR_CORRIDOR)return;
    point_of(s,n,a);
    gx=s->goal[0]-a[0];gy=s->goal[1]-a[1];gl=(float)sqrt(gx*gx+gy*gy);
    toward=gl>0?((float)step_dx[d]*gx+(float)step_dy[d]*gy)/(gl*((d&1)?1.41421356f:1.f)):0;
    if(!(toward>0))return;   /* away from the goal: not in its way */
    was=s->wall_kind==AW_LR_SOLID;is=kind==AW_LR_SOLID;
    if(s->wall_kind!=AW_LR_OPEN && (was>is || (was==is && toward<=s->wall_toward)))return;
    s->wall_kind=kind;s->wall_blocker=blocker;s->wall_toward=toward;
    memcpy(s->wall_from,a,sizeof(a));
    s->wall_to[0]=a[0]+(float)step_dx[d]*s->step;s->wall_to[1]=a[1]+(float)step_dy[d]*s->step;s->wall_to[2]=a[2];
}
static void close_step(aw_lr_search_t *s,int n,int d,int m,int kind,int blocker,int both){
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]&=(unsigned char)~(1u<<d);
    if(both && m>=0){s->tried[m]|=(unsigned char)(1u<<((d+4)&7));s->open[m]&=(unsigned char)~(1u<<((d+4)&7));}
    if(both && m>=0 && kind==AW_LR_RISE){s->flags[n]|=F_LIP;s->flags[m]|=F_LIP;}   /* line_ok's step beside */
    if(n==s->closest)s->why[d]=(unsigned char)kind;   /* the nearest popped point's steps, said */
    if(n==s->closest)wall_seen(s,n,d,kind,blocker);   /* ... and what is in its way (THE CORRIDOR) */
    s->closed[kind]++;
    if(kind!=AW_LR_CORNER && kind!=AW_LR_CORRIDOR)s->near=1;   /* the corridor's edge is nothing to keep clear of */
    if(kind==AW_LR_SOLID && blocker>=0){
        int i;
        for(i=0;i<s->blocker_n;i++)if(s->blockers[i]==blocker)break;
        if(i==s->blocker_n && s->blocker_n<4)s->blockers[s->blocker_n++]=blocker;
    }
}
static int has_step(const aw_lr_search_t *s,int n,int d){return (s->tried[n]>>d&1) && (s->open[n]>>d&1);}
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77 (aw_localroute.h THE COST OF A POINT): point N just stood on by a floor probe that
 * dropped the box from TOP: its column clear from its height up to there (rounded down, at most 255 / AW_LR_CLEAR_UNIT);
 * and whether the box raised at N to the box height Z stays in that column */
static void keep_clear(aw_lr_search_t *s,int n,float top){
    float over=(top-(s->z0+(float)s->z[n]/Z_UNIT))*AW_LR_CLEAR_UNIT;
    s->clear[n]=(unsigned char)(over>=255.f?255:over>0?(int)over:0);
}
static int column_clear(const aw_lr_search_t *s,int n,float z){
    return s->clear[n] && s->z0+(float)s->z[n]/Z_UNIT+(float)s->clear[n]/AW_LR_CLEAR_UNIT>=z;
}
/* the most a step in direction D rises or falls (judge's rule 2 below) */
static float step_limit(const aw_lr_search_t *s,int d){
    float run=(d&1)?s->step*1.41421356f:s->step,limit=run*AW_LR_SLOPE_RISE;
    return limit<AW_LR_STEP_HEIGHT?AW_LR_STEP_HEIGHT:limit;
}
/* the floor at BX BY for a step from A that rises or falls at most LIMIT (judge's rule 1 below, AW_LocalStep): the box
 * dropped there from LIMIT (and the probe's margin) over A's height. GOTO-NO-DROP-TO-LOWER-FLOOR-76: under a low
 * ceiling the box that high there meets it while the player walks on under it, as his step up rises only as high as
 * the ceiling lets it (sv_move.c SV_StepMove's move up is a trace): then dropped from half the rise over A, then from
 * A's own height (AW_LR_LIFT over it), each tried only when the one before started in something; a rise past the
 * height it was dropped from is not found there. Up to v0.0.76-dev2 the first was the only probe, and on the Hall of
 * Fyr's floors (7 to 18 units of headroom over the box) nearly every step read solid. DEEPER: the first probe looked
 * that much further down (rule 1's wider range down, LOCALROUTE-SLOPE-THEN-LIP-76: the first floor met from the same
 * height, so within the limit the floor found is the same, and past it the trace the range needs is this one). *TOP the
 * height it was dropped from; each probe counted in *TRACES */
static int floor_at(const aw_lr_io_t *io,float bx,float by,const float a[3],float limit,float deeper,float *top,float *z,
                    float *nz,int *blocker,long *traces){
    const float over[3]={limit+AW_LR_RISE_MARGIN,limit*.5f,AW_LR_LIFT};int kind=AW_LR_SOLID,k;
    for(k=0;k<3 && kind==AW_LR_SOLID;k++){
        *top=a[2]+over[k];
        if(traces)(*traces)++;
        kind=io->floor(io->context,bx,by,*top,a[2]-limit-AW_LR_RISE_MARGIN-(k?0.f:deeper),z,nz,blocker);
    }
    return kind;
}
/* LOCALROUTE-LIP-BETWEEN-POINTS-76 (aw_localroute.h rule 4): the rise between the box's origins P and Q (a step's two
 * ends standing, or a part of one) as the walk takes it. Within the step height one step move takes it, whatever lies
 * between (sv_move.c SV_StepMove: up STEPSIZE, across, down); past it only a floor that climbs all the way: the floor
 * probed at the middle (floor_at from the lower end, the rise or the step height its limit, the larger: dropped from
 * over the higher end's height), each half judged so again; a rise past the step height within AW_LR_LIP_RUN is a lip,
 * AW_LR_RISE. FORCE: the middle probed even when the ends lie within the step height (a dip between them that the walk
 * steps down into and not out of), and the halves so while they run longer than AW_LR_DIP_RUN. KEPT: bit 1 P's
 * height, bit 2 Q's, a point's kept height (s->z, to 1/Z_UNIT), up to KEPT_OFF off the floor found: a part with such
 * an end is taken whole only within the step height less KEPT_OFF (a lip of 8.52 is told from 8.5: a middle's height
 * is the probe's own). A middle with no floor in that range, a solid one, one under water or not loaded: its kind
 * (*BLOCKER what it met). STEEP (a step past the walkable slope's rise, rule 1's wider range): a middle on a floor
 * steeper than AW_LR_WALKABLE_Z, AW_LR_STEEP. At most AW_LR_LIP_PROBES probes in all (*PROBES), each counted in
 * *TRACES; past them a rise past the line is AW_LR_RISE */
#define KEPT_OFF (0.5f/Z_UNIT)
static int lip_free(const aw_lr_io_t *io,const float p[3],const float q[3],int force,int kept,int steep,int wet,
                    int *probes,long *traces,int *blocker){
    float dx=q[0]-p[0],dy=q[1]-p[1],rise=(float)fabs(q[2]-p[2]),line=AW_LR_STEP_HEIGHT-(kept?KEPT_OFF:0.f),m[3],top,nz;
    int kind;
    if(rise<=line && !force)return AW_LR_OPEN;
    if(dx*dx+dy*dy<=AW_LR_LIP_RUN*AW_LR_LIP_RUN || *probes>=AW_LR_LIP_PROBES)return rise<=line?AW_LR_OPEN:AW_LR_RISE;
    m[0]=p[0]+dx*.5f;m[1]=p[1]+dy*.5f;m[2]=0;
    (*probes)++;
    kind=floor_at(io,m[0],m[1],p[2]<=q[2]?p:q,rise>AW_LR_STEP_HEIGHT?rise:AW_LR_STEP_HEIGHT,0.f,&top,&m[2],&nz,
                  blocker,traces);
    /* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (SWIMS): WET, a step with a swum end: a middle whose floor probe met a liquid
     * (WATER: lr_floor groups water, slime and lava) or no floor in range is swum only where he swims (swims_at, the
     * check swim_step makes of a point), at the higher of its floor and the lower end's height (the swimmer's level);
     * else its kind, as a step with no swum end has it. Up to 30e2c3b714 a liquid floor was swum unchecked: a middle in
     * lava, or on a bed whose raised height is dry, held up a swimmer's step */
    if(wet && (kind==AW_LR_WATER || kind==AW_LR_DROP)){
        float h=p[2]<=q[2]?p[2]:q[2];
        if(kind==AW_LR_WATER && m[2]>h)h=m[2];   /* the bed higher than the swimmer's level: at its height */
        if(swims_at(io,m[0],m[1],h)){kind=AW_LR_OPEN;m[2]=h;nz=1;}
    }
    if(kind!=AW_LR_OPEN)return kind;
    if(steep && nz<AW_LR_WALKABLE_Z)return AW_LR_STEEP;   /* a climb past the slope's rise: a slope that steep slides */
    *blocker=-1;   /* what the floor stood on, not a blocker */
    force=force && (dx*dx+dy*dy)*.25f>AW_LR_DIP_RUN*AW_LR_DIP_RUN;   /* a dip probed every AW_LR_DIP_RUN at most */
    kind=lip_free(io,p,m,force,kept&1,steep,wet,probes,traces,blocker);
    return kind!=AW_LR_OPEN?kind:lip_free(io,m,q,force,kept&2,steep,wet,probes,traces,blocker);
}
/* WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES). The box dropped from a step over FROM, lower under a low ceiling
 * (as floor_at), down to AW_LR_LEDGE_DROP under it. 1 a ledge, 0 none, -1 not known: ground asked about is not loaded */
static int ledge_at(const aw_lr_io_t *io,float x,float y,float from,float *z,long *traces,int *floor){
    static const float round[8][2]={{1,0},{-1,0},{0,1},{0,-1},{.7071f,.7071f},{-.7071f,.7071f},{.7071f,-.7071f},
                                    {-.7071f,-.7071f}};
    const float over[3]={AW_LR_STEP_HEIGHT,AW_LR_STEP_HEIGHT*.5f,AW_LR_LIFT};
    float h=from,nz=1,h2,nz2,top=from;int kind=AW_LR_SOLID,k,blocker=-1,known=1;
    *z=from;*floor=0;
    for(k=0;k<3 && kind==AW_LR_SOLID;k++){
        top=from+over[k];
        if(traces)(*traces)++;
        kind=io->floor(io->context,x,y,top,from-AW_LR_LEDGE_DROP,&h,&nz,&blocker);
    }
    if(kind==AW_LR_DROP)return 1;
    if(kind==AW_LR_UNLOADED)return -1;
    if(kind!=AW_LR_OPEN)return 0;
    *z=h;*floor=1;
    if(nz>=AW_LR_WALKABLE_Z || h>from+1.0f)return 0;   /* stood on; or a slope up from him: it lets him no farther */
    for(k=0;k<8;k++){
        if(traces)(*traces)++;
        kind=io->floor(io->context,x+round[k][0]*AW_LR_LEDGE_SIDE,y+round[k][1]*AW_LR_LEDGE_SIDE,top,h-AW_LR_LEDGE_DROP,
                       &h2,&nz2,&blocker);
        if(kind==AW_LR_DROP)return 1;
        if(kind==AW_LR_UNLOADED)known=0;
    }
    return known?0:-1;
}
int AW_LocalLedge(const aw_lr_io_t *io,float x,float y,float from,float *z,long *traces){
    int floor;
    return ledge_at(io,x,y,from,z,traces,&floor)>0;
}
int AW_LocalFloor(const aw_lr_io_t *io,float x,float y,float from,float *z){
    int floor,ledge=ledge_at(io,x,y,from,z,NULL,&floor);
    return ledge>0?1:floor?0:-1;
}
int AW_LocalOneWay(float from,float to,float run){return from-to>AW_LR_STEP_HEIGHT+run*AW_LR_SLOPE_RISE;}
/* LOCALROUTE-SLOPE-THEN-LIP-76 (aw_localroute.h rule 1): floor_at's box at BX BY started in a solid from every height
 * within LIMIT over A: dropped once more from the step height higher (a walkable slope and a step up one after the
 * other); the floor found is judged by rule 4 alone (down, floor_at's first probe looks the step height deeper).
 * Counted in *TRACES */
static int climb_at(const aw_lr_io_t *io,float bx,float by,const float a[3],float limit,float *top,float *z,float *nz,
                    int *blocker,long *traces){
    *top=a[2]+limit+AW_LR_STEP_HEIGHT+AW_LR_RISE_MARGIN;
    if(traces)(*traces)++;
    return io->floor(io->context,bx,by,*top,a[2]-limit-AW_LR_RISE_MARGIN,z,nz,blocker);
}
/* LOCALROUTE-LIP-BETWEEN-POINTS-76: a diagonal step from N in direction D whose corner point (stood on: judge's corner
 * check) lies more than the step height under HIGH, its higher end: the box between may come off a raised floor's edge
 * onto the lower floor beside it (rule 4's dip) */
static int low_corner(const aw_lr_search_t *s,int n,int d,float high){
    float c[3];int k,e;
    for(k=0;k<2;k++){
        e=neighbour(s,n,k?(d+1)&7:(d+7)&7);
        if(e<0 || !(s->flags[e]&F_STOOD))continue;
        point_of(s,e,c);
        if(high-c[2]>AW_LR_STEP_HEIGHT-2*KEPT_OFF)return 1;   /* both heights kept */
    }
    return 0;
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the step from N in direction D to M, found open, is a drop step (down past what a
 * step takes: only a plan with drops opens one) */
static int drop_of(const aw_lr_search_t *s,int n,int d,int m){
    /* ROUTE-WALK-SWIM-POINT-NO-WAY-77: an entry into the water is no drop (SWIMS) */
    return s->drop_most>0 && !((s->flags[n]|s->flags[m])&F_SWIM) && (float)(s->z[n]-s->z[m])/Z_UNIT>step_limit(s,d)+0.01f;
}
/* GOTO-WAYPOINT-BELOW-NO-DROP-77 (aw_localroute.h SLIDES): the height of the place the slide down to point N began, the
 * last point on N's way stood on, not slid on (N itself when it is stood on): he is off the ground from there until he
 * lands, so a landing's fall is counted from it (aw_move.c player_fall: the height fallen since he left the ground) */
static float slide_top(const aw_lr_search_t *s,int n){
    int k=0,e;
    while((s->flags[n]&F_SLIDE) && s->from[n]!=NO_STEP && k++<s->cells && (e=neighbour(s,n,(s->from[n]+4)&7))>=0)n=e;
    return s->z0+(float)s->z[n]/Z_UNIT;
}
/* SLIDES: the fall from where the slide to a landing at Z from N began: deeper than the plan takes, refused as too deep
 * to fall (the shallowest kept for the words, a landing only: STEEP, a point slid on, is no landing). 1 taken */
static int slide_fall(aw_lr_search_t *s,int n,int d,int m,float z,int steep){
    float fall=slide_top(s,n)-z;
    if(steep){   /* still sliding: no landing yet; never past the depth a drop's floor is looked for */
        if(fall>s->fall_look){close_step(s,n,d,m,AW_LR_FALL,-1,0);return 0;}
        return 1;
    }
    if(fall>s->drop_most){   /* a fall he would not survive: refused, the shallowest kept for the words */
        if(!(s->fall_least>0) || fall<s->fall_least)s->fall_least=fall;
        close_step(s,n,d,m,AW_LR_FALL,-1,0);return 0;
    }
    return 1;
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76 (aw_localroute.h DROPS): no floor at B within a step of A's height: its floor looked
 * for again from the same TOP down by the plan's LOOK. A walkable floor no deeper than the fall taken is a drop step
 * from N in direction D to M, one way: the box swept level over the edge at A's height (the walk off the ledge), the
 * fall below B this probe's own trace. GOTO-WAYPOINT-BELOW-NO-DROP-77 (SLIDES): a floor there too steep to stand on is
 * a slide on from where he lands (M slid on), the fall counted at the landing; the fall from N slid on counted from
 * where its slide began. 1 open */
static int drop_step(aw_lr_search_t *s,int n,int d,int m,const float a[3],float b[3],float top){
    float z,nz,lo[3],hi[3];int kind,blocker=-1,steep=0;
    s->traces++;
    kind=s->io->floor(s->io->context,b[0],b[1],top,a[2]-s->fall_look,&z,&nz,&blocker);
    if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z){
        if((s->flags[m]&F_STOOD) && !(s->flags[m]&F_SLIDE))kind=AW_LR_STEEP;   /* a point stood on is never slid on */
        else steep=1;
    }
    if(kind!=AW_LR_OPEN){close_step(s,n,d,m,kind,blocker,0);return 0;}
    if((s->flags[m]&F_SLIDE) && !steep){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}   /* another level */
    if(!slide_fall(s,n,d,m,z,steep))return 0;   /* a fall: down from A, whether it lands or slides on */
    if(s->flags[m]&F_STOOD){
        if(fabs(z-b[2])>1.0f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}   /* another level, stood on before */
    }else{
        float k=(z-s->z0)*Z_UNIT;
        if(k>32767.f || k<-32767.f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}
        s->z[m]=(short)(k<0?k-0.5f:k+0.5f);s->flags[m]|=F_STOOD;s->stood++;
        if(steep)s->flags[m]|=F_SLIDE;
        if(blocker>=0)s->flags[m]|=F_OBJECT;   /* landed on an object's top, not the land (as judge) */
        keep_clear(s,m,top);
    }
    b[2]=s->z0+(float)s->z[m]/Z_UNIT;
    blocker=-1;   /* what the floor stood on, not a blocker of the sweep */
    memcpy(lo,a,sizeof(lo));memcpy(hi,b,sizeof(hi));lo[2]=hi[2]=a[2]+AW_LR_LIFT;
    s->traces++;
    if(!s->io->sweep(s->io->context,lo,hi,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,0);return 0;}
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]|=(unsigned char)(1u<<d);
    s->closed[AW_LR_OPEN]++;s->drop_steps++;
    if(steep || (s->flags[n]&F_SLIDE))s->slide_steps++;
    return 1;
}
/* SLIDES: the step from N in direction D from height ZA onto a floor at ZB (STEEP: too steep to stand on, a point slid
 * on) is one the player takes: from a point stood on, onto a floor too steep no higher than his (he slides from
 * there); from a point slid on, on down the slope (onto one too steep at least the walkable slope's rise over half the
 * run's square, down within 45 degrees of its fall line at the walkable limit, never across it), or onto a walkable
 * floor no higher (the landing). 1 taken */
static int slide_ok(const aw_lr_search_t *s,int n,int d,float za,float zb,int steep){
    float run=(d&1)?s->step*1.41421356f:s->step;
    if(!(s->flags[n]&F_SLIDE))return steep && zb<=za+1.0f/Z_UNIT;
    if(steep)return za-zb>=run*AW_LR_SLOPE_RISE*0.70710678f;
    return zb<=za+1.0f/Z_UNIT;
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (aw_localroute.h SWIMS): the floor probe at B from A's height (dropped from TOP; a
 * step rises or falls LIMIT at most) found the box's middle under water there (KIND AW_LR_WATER, standing at Z) or no
 * floor in range (AW_LR_DROP; Z then the swim height). B is swum at the swim height (the bed's where it lies higher) when
 * he swims there (swims_at: his feet and the box's middle in water) and the box is clear (the floor probe dropped it
 * through that height, else one more probe from the same TOP on down to it). -1: no water to swim in there (lava, the water's surface lower, a dry floor under the range: the step
 * judged as before); 0 closed; 1 an entry, down into the water past a step from a point stood on, open (one way: the box
 * swept level over the edge at A's height, its fall the floor probes' own column); 2 B swum, its height in B[2] (rules 2
 * and 3 judge the step) */
static int swim_step(aw_lr_search_t *s,int n,int d,int m,const float a[3],float b[3],float top,float limit,int kind,
                     float z){
    float h=s->swim_z,nz,lo[3],hi[3];int blocker=-1;
    if(kind==AW_LR_WATER && z>h)h=z;   /* the bed higher than the swim height: he swims at its height */
    if(h>top)return -1;
    if(kind==AW_LR_DROP && h<a[2]-limit-AW_LR_RISE_MARGIN){   /* below the probe's range: on down to it */
        if(a[2]-h>AW_LR_FALL_LOOK)return -1;
        s->traces++;
        kind=s->io->floor(s->io->context,b[0],b[1],top,h,&z,&nz,&blocker);
        if(kind==AW_LR_OPEN)return -1;   /* a dry floor over the swim height: a drop */
        if(kind==AW_LR_WATER && z>h)h=z;
        else if(kind!=AW_LR_DROP && kind!=AW_LR_WATER){close_step(s,n,d,m,kind,blocker,0);return 0;}
    }
    if(!swims_at(s->io,b[0],b[1],h))return -1;   /* his feet and the middle: points' contents, no trace */
    if(s->flags[m]&F_STOOD){   /* one height a point: swum before at this one, else another level */
        if(!(s->flags[m]&F_SWIM) || fabs(h-b[2])>1.0f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}
    }else{
        float k=(h-s->z0)*Z_UNIT;
        if(k>32767.f || k<-32767.f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}
        s->z[m]=(short)(k<0?k-0.5f:k+0.5f);s->flags[m]|=F_STOOD|F_SWIM;s->stood++;
        keep_clear(s,m,top);
    }
    b[2]=s->z0+(float)s->z[m]/Z_UNIT;
    if(a[2]-b[2]<=limit || (s->flags[n]&F_SWIM))return 2;   /* within a step (or swum on): rules 2 and 3 */
    /* an entry: off the edge at A's height, then down the column the floor probes dropped the box through */
    memcpy(lo,a,sizeof(lo));memcpy(hi,b,sizeof(hi));lo[2]=hi[2]=a[2]+AW_LR_LIFT;
    s->traces++;
    if(!s->io->sweep(s->io->context,lo,hi,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,0);return 0;}
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]|=(unsigned char)(1u<<d);
    s->closed[AW_LR_OPEN]++;s->swim_steps++;s->swim_entries++;
    return 1;
}
/* judge the step from point N in direction D (aw_localroute.h): 1 open */
static int judge(aw_lr_search_t *s,int n,int d){
    float a[3],b[3],lo[3],hi[3],z,nz,run,rise,top,limit;int m=neighbour(s,n,d),kind,blocker=-1,wide=0,steep=0,slide;
    int sliding;
    if(m<0){s->edge=1;return 0;}   /* the lattice's edge (GOTO-LOCAL-SEARCH-PROBE-CAP-77: said, and decides) */
    if(s->tried[n]>>d&1){   /* judged from the other side already */
        if(!(s->open[n]>>d&1))s->near=1;
        return s->open[n]>>d&1;
    }
    if(s->replay)return 0;   /* LEDGES: the steps judged alone: no probe, nothing closed */
    if((d&1) && !(has_step(s,n,(d+7)&7) && has_step(s,n,(d+1)&7))){close_step(s,n,d,m,AW_LR_CORNER,-1,0);return 0;}
    point_of(s,n,a);point_of(s,m,b);
    if(AW_LocalFailHit(s->fails,a,b,s->now)){close_step(s,n,d,m,AW_LR_FAILED,-1,0);return 0;}
    /* ROUTE-WALK-DETOUR-LEAVES-LINE-77 (aw_localroute.h THE CORRIDOR): out of the drawn leg's corridor and no nearer its
     * line than A, closed without a probe */
    if(s->corridor_half>0){
        float off=AW_LocalCorridorOff(s,b[0],b[1]);
        if(off>s->corridor_half && off>=AW_LocalCorridorOff(s,a[0],a[1])-0.01f){
            close_step(s,n,d,m,AW_LR_CORRIDOR,-1,0);return 0;
        }
    }
    run=(d&1)?s->step*1.41421356f:s->step;
    limit=run*AW_LR_SLOPE_RISE;
    if(limit<AW_LR_STEP_HEIGHT)limit=AW_LR_STEP_HEIGHT;
    sliding=(s->flags[n]&F_SLIDE)!=0;   /* SLIDES: N slid on (a plan with drops only) */
    /* 1. the floor at B, from A's height: once found it is kept (from another neighbour at another height its
     *    floor is looked for again; another floor there is another level, not this point's) */
    if(!(s->flags[m]&F_STOOD) || fabs(b[2]-a[2])>limit+AW_LR_RISE_MARGIN){
        /* a plan with drops takes a fall past the limit as a drop step; one without, a slope then a step down (rule 4) */
        kind=floor_at(s->io,b[0],b[1],a,limit,s->drop_most>0?0.f:AW_LR_STEP_HEIGHT,&top,&z,&nz,&blocker,&s->traces);
        if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z){
            kind=AW_LR_STEEP;
            if(z<=a[2]+1.0f && !(s->flags[m]&F_STEEP)){s->flags[m]|=F_STEEP;s->steeps++;}   /* LEDGES */
            /* GOTO-WAYPOINT-BELOW-NO-DROP-77 (SLIDES): in a plan with drops a floor too steep to stand on is slid on (B
             * slid on, judged below), never a point stood on before */
            if(s->drop_most>0 && !((s->flags[m]&F_STOOD) && !(s->flags[m]&F_SLIDE))){kind=AW_LR_OPEN;steep=1;}
        }
        /* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (SWIMS): water at B, or no floor: swum when the box's middle is in water */
        if(s->swim && !sliding && (kind==AW_LR_WATER || kind==AW_LR_DROP)){
            /* Z only on WATER: on DROP the floor probe writes nothing (aw_pathfind.c lr_floor), the swim height stands
             * in (up to 30e2c3b714 the unset Z was passed, and not read) */
            int swum=swim_step(s,n,d,m,a,b,top,limit,kind,kind==AW_LR_WATER?z:s->swim_z);
            if(swum==0 || swum==1)return swum;
            if(swum==2){kind=AW_LR_OPEN;z=b[2];nz=1;blocker=-1;}   /* B's height kept (stood, below) */
        }
        if(kind==AW_LR_DROP && s->drop_most>0)return drop_step(s,n,d,m,a,b,top);   /* a plan with drops */
        if(kind==AW_LR_SOLID && !sliding){   /* a slope then a step up: past the limit, rule 4's alone */
            int k2,b2=-1;float t2,z2,n2;
            k2=climb_at(s->io,b[0],b[1],a,limit,&t2,&z2,&n2,&b2,&s->traces);
            if(k2==AW_LR_OPEN && fabs(z2-a[2])>limit){
                if(n2<AW_LR_WALKABLE_Z){kind=AW_LR_STEEP;blocker=-1;}   /* a floor there, too steep to stand on */
                else{kind=k2;z=z2;nz=n2;blocker=b2;top=t2;wide=1;}
            }
        }
        if(kind!=AW_LR_OPEN){close_step(s,n,d,m,kind,blocker,0);return 0;}
        /* SLIDES: a slide up, or across the slope, refused before B's floor is kept (steep, as before) */
        if((steep || sliding) && !slide_ok(s,n,d,a[2],z,steep)){close_step(s,n,d,m,AW_LR_STEEP,-1,0);return 0;}
        if(s->flags[m]&F_STOOD){
            if(fabs(z-b[2])>1.0f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}   /* another level */
        }else{
            float k=(z-s->z0)*Z_UNIT;
            if(k>32767.f || k<-32767.f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}
            s->z[m]=(short)(k<0?k-0.5f:k+0.5f);s->flags[m]|=F_STOOD;s->stood++;
            if(steep)s->flags[m]|=F_SLIDE;
            if(blocker>=0)s->flags[m]|=F_OBJECT;   /* an object's top, not the land */
            keep_clear(s,m,top);
        }
        b[2]=s->z0+(float)s->z[m]/Z_UNIT;
        blocker=-1;   /* what the floor stood on, not a blocker of the sweeps */
    }
    /* SLIDES: a step onto a point slid on, or off one, only down (slide_ok), one way, the landing's fall counted from
     * where the slide began; rules 2 and 4 are a walk's, not a slide's */
    if(s->flags[m]&F_SLIDE)steep=1;
    slide=steep || sliding;
    if(slide){
        if(!slide_ok(s,n,d,a[2],b[2],steep)){close_step(s,n,d,m,AW_LR_STEEP,-1,0);return 0;}
        if(!slide_fall(s,n,d,m,b[2],steep))return 0;
    }
    /* 2. the rise within the step height or the walkable slope over the run */
    rise=b[2]-a[2];
    if(!slide && fabs(rise)>limit+0.001f){
        wide=fabs(rise)<=limit+AW_LR_STEP_HEIGHT+0.001f;   /* a slope then a step: rule 4 judges it */
        if(!wide){close_step(s,n,d,m,AW_LR_RISE,-1,1);return 0;}
    }
    /* 3. the box raised at the lower point to the higher one's height, then across; GOTO-LOCAL-SEARCH-PROBE-CAP-77: the
     *    raise not traced where the lower point's floor probe dropped the box through it (column_clear) */
    if(a[2]<=b[2]){memcpy(lo,a,sizeof(lo));memcpy(hi,b,sizeof(hi));}else{memcpy(lo,b,sizeof(lo));memcpy(hi,a,sizeof(hi));}
    z=hi[2]+AW_LR_LIFT;
    if(hi[2]-lo[2]>0.01f && !column_clear(s,a[2]<=b[2]?n:m,z)){
        float s0[3],s1[3];
        s0[0]=s1[0]=lo[0];s0[1]=s1[1]=lo[1];s0[2]=lo[2]+AW_LR_LIFT;s1[2]=z;
        s->traces++;
        if(!s->io->sweep(s->io->context,s0,s1,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,!slide);return 0;}
    }
    lo[2]=z;hi[2]=z;
    s->traces++;
    if(!s->io->sweep(s->io->context,lo,hi,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,!slide);return 0;}
    /* 4. a rise past the step height, or a diagonal past a corner that far down: the floor between, as the walk climbs
     *    it (LOCALROUTE-LIP-BETWEEN-POINTS-76) */
    if(!slide){
        int dip=(d&1) && low_corner(s,n,d,a[2]>b[2]?a[2]:b[2]);
        if(fabs(rise)>AW_LR_STEP_HEIGHT-KEPT_OFF || dip){   /* both ends' heights kept */
            int probes=0;
            kind=lip_free(s->io,a,b,dip,3,wide,((s->flags[n]|s->flags[m])&F_SWIM)!=0,&probes,&s->traces,&blocker);
            if(kind!=AW_LR_OPEN){close_step(s,n,d,m,kind==AW_LR_DROP?AW_LR_RISE:kind,blocker,1);return 0;}
        }
    }
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]|=(unsigned char)(1u<<d);
    if(!slide){s->tried[m]|=(unsigned char)(1u<<((d+4)&7));s->open[m]|=(unsigned char)(1u<<((d+4)&7));}
    else s->slide_steps++;
    if((s->flags[n]|s->flags[m])&F_SWIM)s->swim_steps++;   /* SWIMS */
    s->closed[AW_LR_OPEN]++;
    return 1;
}
/* one step on its own (aw_localroute.h AW_LocalStep): the rules of judge above, nothing kept */
int AW_LocalStep(const aw_lr_io_t *io,const float a[3],float bx,float by,float b[3],int *blocker,long *traces){
    float lo[3],hi[3],z,nz,run,limit,top;int kind,wide=0;
    *blocker=-1;
    run=(float)sqrt((bx-a[0])*(bx-a[0])+(by-a[1])*(by-a[1]));
    limit=run*AW_LR_SLOPE_RISE;
    if(limit<AW_LR_STEP_HEIGHT)limit=AW_LR_STEP_HEIGHT;
    kind=floor_at(io,bx,by,a,limit,AW_LR_STEP_HEIGHT,&top,&z,&nz,blocker,traces);
    if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z)kind=AW_LR_STEEP;
    if(kind==AW_LR_SOLID){   /* a slope then a step up (rule 1's wider range) */
        int k2,b2=-1;float t2,z2,n2;
        k2=climb_at(io,bx,by,a,limit,&t2,&z2,&n2,&b2,traces);
        if(k2==AW_LR_OPEN && fabs(z2-a[2])>limit){
            if(n2<AW_LR_WALKABLE_Z){kind=AW_LR_STEEP;*blocker=-1;}   /* a floor there, too steep to stand on */
            else{kind=k2;z=z2;nz=n2;*blocker=b2;}
        }
    }
    if(kind!=AW_LR_OPEN)return kind;
    *blocker=-1;   /* what the floor stood on (the land or an object's top), not a blocker */
    b[0]=bx;b[1]=by;b[2]=z;
    if(fabs(z-a[2])>limit+0.001f){
        wide=fabs(z-a[2])<=limit+AW_LR_STEP_HEIGHT+0.001f;
        if(!wide)return AW_LR_RISE;
    }
    if(a[2]<=b[2]){memcpy(lo,a,sizeof(lo));memcpy(hi,b,sizeof(hi));}else{memcpy(lo,b,sizeof(lo));memcpy(hi,a,sizeof(hi));}
    z=hi[2]+AW_LR_LIFT;
    if(hi[2]-lo[2]>0.01f){
        float s0[3],s1[3];
        s0[0]=s1[0]=lo[0];s0[1]=s1[1]=lo[1];s0[2]=lo[2]+AW_LR_LIFT;s1[2]=z;
        if(traces)(*traces)++;
        if(!io->sweep(io->context,s0,s1,blocker))return AW_LR_SOLID;
    }
    lo[2]=z;hi[2]=z;
    if(traces)(*traces)++;
    if(!io->sweep(io->context,lo,hi,blocker))return AW_LR_SOLID;
    if(fabs(b[2]-a[2])>AW_LR_STEP_HEIGHT){   /* 4. the floor between (LOCALROUTE-LIP-BETWEEN-POINTS-76) */
        int probes=0;
        kind=lip_free(io,a,b,0,0,wide,0,&probes,traces,blocker);   /* A the caller's, B the probe's: neither kept */
        return kind==AW_LR_DROP?AW_LR_RISE:kind;
    }
    return AW_LR_OPEN;
}
int AW_LocalWalk(const aw_lr_io_t *io,const float a[3],const float dir[2],float distance,float step,float end[3],
                 int *blocker,long *traces){
    float at[3],b[3];int k,n,kind;
    n=(int)(distance/step+0.5f);
    if(n<1)n=1;
    memcpy(at,a,sizeof(at));
    for(k=1;k<=n;k++){
        float t=distance*(float)k/(float)n;
        kind=AW_LocalStep(io,at,a[0]+dir[0]*t,a[1]+dir[1]*t,b,blocker,traces);
        if(kind!=AW_LR_OPEN){if(end)memcpy(end,at,sizeof(at));return kind;}
        memcpy(at,b,sizeof(at));
    }
    if(end)memcpy(end,at,sizeof(at));
    return AW_LR_OPEN;
}
/* the most a plane of normal N lifts a box of half widths WIDE over the ground under its middle */
static float slope_lift(const float n[3],const float wide[2]){
    return ((float)fabs(n[0])*wide[0]+(float)fabs(n[1])*wide[1])/n[2];
}
/* the ground followed from under the middle of a box standing at AT, its middle at Z (G the height there), to the corner a
 * slope of normal N carries it by, a ray at every quarter of the way: 1 when it is walkable, gets to the box's feet FEET
 * and has no jump of more than a step. A walkable slope falls by LEN / 4 x AW_LR_SLOPE_RISE at most between two rays, so
 * a rise of a step less that is the most that hides no higher jump; a slope without a break rises by less */
static int slope_way(void *context,aw_lr_land_t land,const float at[2],float z,float feet,float g,const float n[3],
                     const float wide[2]){
    float x=n[0]>0?-wide[0]:n[0]<0?wide[0]:0,y=n[1]>0?-wide[1]:n[1]<0?wide[1]:0,h,hn[3],t;
    float fall=(float)sqrt(x*x+y*y)*AW_LR_SLOPE_RISE*.25f;int k;
    for(k=1;k<=4;k++){
        t=k<4?k*.25f:.99f;   /* the last one just inside the box's own corner */
        if(land(context,at[0]+x*t,at[1]+y*t,z,g-fall-AW_LR_RISE_MARGIN,0,&h,hn)!=1 || hn[2]<AW_LR_WALKABLE_Z ||
           h-g>AW_LR_STEP_HEIGHT-fall)return 0;
        g=h;
    }
    return feet-g<=AW_LR_RISE_MARGIN;
}
int AW_LocalSlopeFloor(void *context,aw_lr_land_t land,const float at[2],float o,float half,const float wide[2],
                       float *z){
    float low=o+AW_LR_STEP_HEIGHT+AW_LR_RISE_MARGIN,top,n[3],g,gn[3],lift,more,feet;int k=0;
    /* the box from over the most a walkable slope lifts it (its fall line along the box's diagonal), lowered under a
     * ceiling, down to what the first starts tried */
    top=low+(float)sqrt(wide[0]*wide[0]+wide[1]*wide[1])*AW_LR_SLOPE_RISE;
    for(;top>low && !k;top-=AW_LR_SLOPE_LOWER)k=land(context,at[0],at[1],top,o,1,z,n);
    if(k!=1 || n[2]<AW_LR_WALKABLE_Z)return 0;
    /* the ground straight under its middle: within a step of the place, else the place is another floor's */
    if(land(context,at[0],at[1],*z,o-half-AW_LR_STEP_HEIGHT,0,&g,gn)!=1 || gn[2]<AW_LR_WALKABLE_Z ||
       g>o-half+AW_LR_STEP_HEIGHT)return 0;
    /* and the box over that ground by no more than the slope it rests on, or the one under its middle, lifts it */
    lift=slope_lift(n,wide);more=slope_lift(gn,wide);feet=*z-half;
    if(feet-g>(more>lift?more:lift)+AW_LR_RISE_MARGIN)return 0;
    /* one floor from the one to the other: a raised ramp's end under the box's corner is no part of the place's */
    if(lift<=AW_LR_RISE_MARGIN && more<=AW_LR_RISE_MARGIN)return 1;
    return (lift>AW_LR_RISE_MARGIN && slope_way(context,land,at,*z,feet,g,n,wide)) ||
           (more>AW_LR_RISE_MARGIN && slope_way(context,land,at,*z,feet,g,gn,wide));
}
static unsigned long step_cost(const aw_lr_search_t *s,int n,int d,int m){
    float run=(d&1)?s->step*1.41421356f:s->step,dz=(float)fabs((float)(s->z[m]-s->z[n])/Z_UNIT),c,slope;
    c=run;
    if((s->flags[n]|s->flags[m])&F_SWIM){   /* SWIMS: its run AW_LR_SWIM_COST times (its time), and its height */
        c*=AW_LR_SWIM_COST;
        if(s->near)c*=AW_LR_NEAR;
        return (unsigned long)((c+dz*AW_LR_CLIMB)*COST_UNIT+0.5f);
    }
    if((s->flags[n]|s->flags[m])&F_SLIDE){   /* SLIDES: its run and its height, the drop's own cost on the step onto it */
        if(s->near)c*=AW_LR_NEAR;
        return (unsigned long)((c+dz*AW_LR_CLIMB+((s->flags[n]&F_SLIDE)?0.f:AW_LR_DROP_COST))*COST_UNIT+0.5f);
    }
    if(drop_of(s,n,d,m)){   /* a drop step (aw_localroute.h DROPS): its run, its height and the drop's own cost */
        if(s->near)c*=AW_LR_NEAR;
        return (unsigned long)((c+dz*AW_LR_CLIMB+AW_LR_DROP_COST)*COST_UNIT+0.5f);
    }
    slope=dz/run;
    if(slope>AW_LR_EASY_RISE){
        float k=(slope-AW_LR_EASY_RISE)/(AW_LR_SLOPE_RISE-AW_LR_EASY_RISE);
        c+=run*AW_LR_STEEP_COST*(k>1?1:k);
    }
    if(s->near)c*=AW_LR_NEAR;
    if(s->flags[m]&F_OBJECT)c+=run*AW_LR_OBJECT_COST;   /* the land before an object's top */
    c+=dz*AW_LR_CLIMB;
    return (unsigned long)(c*COST_UNIT+0.5f);
}

/* ---- the route ---- */
/* LOCALROUTE-LIP-BETWEEN-POINTS-76: a straight line taken along the side step from N in direction D passes it off its
 * row, toward direction E, up to half a step: where a rise was refused at the points beside it there (F_LIP: a lip
 * along the way, its way over beside it), the line is taken only if the step beside it, from N's neighbour toward E in
 * direction D, was found open too (the box between the two rows stands on what both stand on) */
static int beside_ok(const aw_lr_search_t *s,int n,int d,int e){
    int n2=neighbour(s,n,e),m=neighbour(s,n,d),m2=m>=0?neighbour(s,m,e):-1;
    if(!(n2>=0 && (s->flags[n2]&F_LIP)) && !(m2>=0 && (s->flags[m2]&F_LIP)))return 1;
    return n2>=0 && has_step(s,n2,d);
}
static int line_ok(const aw_lr_search_t *s,int a,int b){
    int i=a%s->size,j=a/s->size,i1=b%s->size,j1=b/s->size,si=(i1>i)-(i1<i),sj=(j1>j)-(j1<j);
    long ni=i1>i?i1-i:i-i1,nj=j1>j?j1-j:j-j1,ki=0,kj=0;
    int n=a;
    while(ki<ni || kj<nj){
        long side=(1+2*ki)*nj-(1+2*kj)*ni;
        int d,m,e=-1;   /* E: the side the line passes the step on, off its row (-1 on it) */
        long off;       /* the line's way off the row where it crosses the step's middle, in 1/(2 N) steps */
        if(kj>=nj || (ki<ni && side<0)){
            d=si>0?0:4;off=(1+2*ki)*nj-2*kj*ni;
            if(off!=0)e=(off>0)==(sj>0)?2:6;
            ki++;
        }else if(ki>=ni || side>0){
            d=sj>0?2:6;off=(1+2*kj)*ni-2*ki*nj;
            if(off!=0)e=(off>0)==(si>0)?0:4;
            kj++;
        }
        else{   /* through a corner: both points beside it stood on, the diagonal step found open */
            int c1=n+si,c2=n+sj*s->size;
            if(!(s->flags[c1]&F_STOOD) || !(s->flags[c2]&F_STOOD))return 0;
            d=si>0?(sj>0?1:7):(sj>0?3:5);ki++;kj++;
        }
        if(!has_step(s,n,d))return 0;
        m=neighbour(s,n,d);
        if(m<0 || drop_of(s,n,d,m))return 0;   /* never across a drop step: its top and its landing stay points */
        if((s->flags[n]|s->flags[m])&F_SLIDE)return 0;   /* nor a slide (SLIDES) */
        if((s->flags[n]^s->flags[m])&F_SWIM)return 0;   /* nor the shore: its points stay route points (SWIMS) */
        if(e>=0 && !beside_ok(s,n,d,e))return 0;
        n=m;
    }
    return 1;
}
/* LEDGES: a lattice point at or beside the place X Y was found too steep; *N the point nearest it */
static int steep_near(const aw_lr_search_t *s,float x,float y,int *n){
    int i=(int)((x-s->ox)/s->step+.5f),j=(int)((y-s->oy)/s->step+.5f),k,m;
    i=i<0?0:i>=s->size?s->size-1:i;j=j<0?0:j>=s->size?s->size-1:j;
    *n=j*s->size+i;
    if(s->flags[*n]&F_STEEP)return 1;
    for(k=0;k<8;k++)if((m=neighbour(s,*n,k))>=0 && (s->flags[m]&F_STEEP))return 1;
    return 0;
}
/* LEDGES: the line from point A to point B, from the sample CK_N on: 1 a ledge on it, 0 none (or the plan's probes for
 * them used, or its ground not loaded: UNLOOKED), -1 the frame's probes used (LIMIT): on from there in the next. Its two ends were stood on. Samples -2 to
 * 0: the bend at A, from the route's stretch before it, cut from AW_LR_BEND_CUT before it to as far after it */
static int line_ledge(aw_lr_search_t *s,int a,int b,long limit){
    float p[3],q[3],z,x,y,t,in,on;int samples,n,off,floor;long before;
    if((s->flags[a]|s->flags[b])&(F_SWIM|F_SLIDE))return 0;
    point_of(s,a,p);point_of(s,b,q);
    samples=(int)((float)sqrt(flat2(p,q))/AW_LR_LEDGE_RUN+.5f);
    for(;s->ck_n<=0 || s->ck_n<samples;s->ck_n++){
        if(s->ck_n<=0){
            const float *b4=s->points>1?s->route[s->points-2]:p;
            in=(float)sqrt(flat2(b4,p));on=(float)sqrt(flat2(p,q));
            if(in<1 || on<1)continue;
            t=(float)(s->ck_n+3)*.25f;   /* along the cut */
            in=(1-t)*(in<AW_LR_BEND_CUT?1:AW_LR_BEND_CUT/in);on=t*(on<AW_LR_BEND_CUT?1:AW_LR_BEND_CUT/on);
            x=p[0]+(b4[0]-p[0])*in+(q[0]-p[0])*on;y=p[1]+(b4[1]-p[1])*in+(q[1]-p[1])*on;
        }else{t=(float)s->ck_n/(float)samples;x=p[0]+(q[0]-p[0])*t;y=p[1]+(q[1]-p[1])*t;}
        if(!steep_near(s,x,y,&n) && !s->looks){s->ck_follow=0;continue;}
        if(s->ck_traces>=(s->looks?s->looks:AW_LR_LEDGE_TRACES)){s->unlooked++;return 0;}
        if(s->traces>=limit)return -1;
        /* the floor followed from sample to sample; its first height the nearest point's, else the line's own */
        if(!s->ck_follow)s->ck_z=(s->flags[n]&(F_STOOD|F_SWIM|F_SLIDE))==F_STOOD?s->z0+(float)s->z[n]/Z_UNIT:
                                 s->ck_n<=0?p[2]:p[2]+(q[2]-p[2])*t;
        before=s->traces;
        off=ledge_at(s->io,x,y,s->ck_z,&z,&s->traces,&floor);
        s->ck_traces+=s->traces-before;
        if(off>0)return 1;
        if(off<0)s->unlooked++;
        s->ck_z=z;s->ck_follow=s->ck_n>0;
    }
    return 0;
}
static void make_route(aw_lr_search_t *s,int end){
    /* the points from the start to END (the queue's array holds them, end first: the search is over) */
    int count=0,n=end,i,k,top=-1,land=-1;unsigned short *chain=s->heap;float p[3],q[3];
    while(n>=0 && count<s->cells){
        chain[count++]=(unsigned short)n;
        if(s->from[n]==NO_STEP)break;
        n=neighbour(s,n,(s->from[n]+4)&7);
    }
    for(i=0;i<count/2;i++){unsigned short t=chain[i];chain[i]=chain[count-1-i];chain[count-1-i]=t;}
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the route's first drop step, its top and its landing. GOTO-WAYPOINT-BELOW-NO-DROP-77
     * (SLIDES): or its first slide that ends more than a step lower: from the point stood on it began at to the point it
     * lands on (the points slid on between are not walked: he slides); a shallower one stays route points */
    s->drop_at=-1;
    for(i=1;i<count && top<0;i++){
        if(s->from[chain[i]]==NO_STEP)continue;
        if((s->flags[chain[i]]&F_SLIDE) && !(s->flags[chain[i-1]]&F_SLIDE)){
            for(k=i;k<count && (s->flags[chain[k]]&F_SLIDE);k++);
            if(k<count && (float)(s->z[chain[i-1]]-s->z[chain[k]])/Z_UNIT>AW_LR_STEP_HEIGHT){top=i-1;land=k;}
            else i=k;
        }
        else if(!(s->flags[chain[i-1]]&F_SLIDE) && drop_of(s,chain[i-1],s->from[chain[i]],chain[i])){top=i-1;land=i;}
    }
    if(top>=0){point_of(s,chain[top],s->drop_from);point_of(s,chain[land],s->drop_to);}
    s->length=0;
    for(i=1;i<count;i++){point_of(s,chain[i-1],p);point_of(s,chain[i],q);s->length+=(float)sqrt(flat2(p,q));}
    s->points=0;
    point_of(s,chain[0],s->route[s->points++]);
    s->unlooked=0;s->looked=s->points;
    s->ck_on=1;s->ck_count=count;s->ck_top=top;s->ck_land=land;s->ck_i=s->ck_k=0;
}
/* its stretches (straightened), each looked at for a ledge (aw_localroute.h LEDGES) with the frame's probes up to LIMIT:
 * 1 the route is done, 0 on in the next frame, -1 a step over a ledge closed: the way is searched again */
static int route_on(aw_lr_search_t *s,long limit){
    int count=s->ck_count,top=s->ck_top,land=s->ck_land,i=s->ck_i,k,off,end;unsigned short *chain=s->heap;float p[3];
    end=chain[count-1];
    while(i<count-1){
        if(!s->ck_k){
            k=i+1;
            if(i==top)k=land;   /* the drop's top, then its landing */
            else while(k+1<count && (top<0 || i>top || k+1<=top) && line_ok(s,chain[i],chain[k+1]))k++;
            s->ck_k=k;s->ck_n=-2;s->ck_follow=0;
        }
        k=s->ck_k;
        if(s->points>=AW_LR_POINTS){s->ck_state=AW_LR_PARTIAL;break;}   /* the next plan from the last one kept */
        off=(!s->steeps && !s->looks) || i==top?0:line_ledge(s,chain[i],chain[k],limit);
        if(off<0){s->ck_i=i;return 0;}
        if(off && k>i+1){s->ck_k=i+(k-i)/2;s->ck_n=-2;s->ck_follow=0;continue;}   /* half as far: a straight line too */
        if(off && !drop_of(s,chain[i],s->from[chain[k]],chain[k])){
            if(s->again<AW_LR_LEDGE_PLANS && s->traces-s->ck_traces<s->limit){
                s->ledge_at[s->ledges]=chain[i];s->ledge_way[s->ledges++]=s->from[chain[k]];
                close_step(s,chain[i],s->from[chain[k]],chain[k],AW_LR_STEEP,-1,1);
                return -1;
            }
            s->ledge_kept++;
        }
        point_of(s,chain[k],s->route[s->points++]);
        if(!s->unlooked)s->looked=s->points;
        i=k;s->ck_k=0;
    }
    for(k=0;k+1<s->points;k++)   /* the drop's top in the route kept (a route cut at AW_LR_POINTS may not hold it) */
        if(flat2(s->route[k],s->drop_from)<0.01f && flat2(s->route[k+1],s->drop_to)<0.01f &&
           fabs(s->route[k][2]-s->drop_from[2])<0.01f && fabs(s->route[k+1][2]-s->drop_to[2])<0.01f){s->drop_at=k;break;}
    point_of(s,end,p);
    s->left=goal_flat(s,end)+AW_LR_FAIL_COST*(float)AW_LocalFailsOnLine(s->fails,p,s->goal,s->now);
    s->ck_on=0;s->state=s->ck_state;
    return 1;
}
/* LEDGES: the search from its start again over the steps judged so far */
static void search_again(aw_lr_search_t *s){
    int n,c=s->size/2;
    for(n=0;n<s->cells;n++)s->flags[n]&=(unsigned char)~(F_CLOSED|F_QUEUED);
    memset(s->from,NO_STEP,(unsigned long)s->cells);
    s->heap_n=0;s->current=-1;s->end=-1;s->best=-1;s->closest=-1;s->spent=0;s->points=0;s->length=0;s->ck_on=0;
    s->wall_kind=AW_LR_OPEN;s->again++;
    queue(s,c*s->size+c);
}
/* the search ended: its route (its stretches looked at from here on: route_on), else none. LEDGES: a search made again
 * that ends worse than the first did (the plan's probes are spent by then as a rule): the steps closed for a ledge opened
 * again, and once more over the steps judged so far alone (REPLAY), none closed and none probed. Its SPENT is 0, as the
 * first one's was: a search that spent the plan's probes closes no step for a ledge (route_on) */
static void finish(aw_lr_search_t *s){
    int end=s->end>=0?s->end:s->best,k,state,m;
    /* the region of a goal outside the lattice is part of the way: its next plan from there */
    state=s->end>=0 && (s->goal_inside || landed(s,s->end))?AW_LR_FOUND:end>=0?AW_LR_PARTIAL:AW_LR_NONE;
    if(!s->again)s->first_state=state;
    else if(state>s->first_state && s->ledges){   /* FOUND, PARTIAL, NONE in that order */
        for(k=0;k<s->ledges;k++){
            m=neighbour(s,s->ledge_at[k],s->ledge_way[k]);
            s->open[s->ledge_at[k]]|=(unsigned char)(1u<<s->ledge_way[k]);
            if(m>=0)s->open[m]|=(unsigned char)(1u<<((s->ledge_way[k]+4)&7));
        }
        s->ledges=0;s->again=AW_LR_LEDGE_PLANS;s->replay=1;
        search_again(s);
        return;
    }
    if(end>=0){s->ck_state=state;make_route(s,end);return;}
    s->state=AW_LR_NONE;s->points=0;s->length=0;s->left=s->start_left;
}
/* a point popped: the best partial end so far, at least AW_LR_GAIN nearer: its route's cost plus its estimate left
 * (failed approaches counted), the estimate weighed as the search weighs it (AW_LR_GREED: of two ends on one straight
 * way the farther along it) */
static void consider(aw_lr_search_t *s,int n){
    float flat=goal_flat(s,n),score,p[3];
    if(flat>s->start_left-AW_LR_GAIN || (s->flags[n]&F_SLIDE))return;   /* never an end slid on (SLIDES) */
    point_of(s,n,p);
    score=(float)s->g[n]/COST_UNIT+AW_LR_GREED*(flat+AW_LR_FAIL_COST*
                                                (float)AW_LocalFailsOnLine(s->fails,p,s->goal,s->now));
    if(s->flags[n]&F_OBJECT)score+=AW_LR_OBJECT_END;   /* the next plan from the land, not from an object's top */
    if(s->best<0 || score<s->best_score){s->best=n;s->best_score=score;}
}
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77: point N popped: the nearest to the goal on the level so far kept, for the plan's line
 * (its steps' kinds from here on, close_step) */
static void popped(aw_lr_search_t *s,int n){
    float p[3],flat;
    point_of(s,n,p);flat=(float)sqrt(flat2(p,s->goal));
    if(s->closest>=0 && !(flat<s->closest_flat))return;
    s->closest=n;s->closest_flat=flat;memcpy(s->closest_at,p,sizeof(p));memset(s->why,0,sizeof(s->why));
    s->wall_kind=AW_LR_OPEN;   /* ROUTE-WALK-DETOUR-LEAVES-LINE-77: its wall from here on (close_step) */
}
void AW_LocalSearchLooks(aw_lr_search_t *s,int most){s->looks=most;}
int AW_LocalSearchNotThere(aw_lr_search_t *s){
    if(s->state!=AW_LR_FOUND || s->end<0 || s->not_ends>=AW_LR_NOT_ENDS || s->replay)return 0;
    s->not_end[s->not_ends++]=(unsigned short)s->end;
    search_again(s);s->again--;       /* none made for a ledge */
    s->state=AW_LR_RUNNING;
    return 1;
}
int AW_LocalSearchRun(aw_lr_search_t *s,int budget){
    long limit=s->traces+budget;int points=0;
    if(s->state!=AW_LR_RUNNING)return s->state;
    s->frames++;
    /* nothing too steep met, and none asked for: its route takes no probe */
    while(s->traces<limit || (s->ck_on && !s->steeps && !s->looks)){
        int k,m;
        if(s->ck_on){   /* LEDGES: the route found, looked at */
            k=route_on(s,limit);
            if(k>=0)return s->state;
            search_again(s);
        }
        /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: the plan's limit reached before its search ended: spent (the route's own
         * probes for ledges not counted) */
        if(!s->replay && s->traces-s->ck_traces>=s->limit){s->spent=1;finish(s);if(s->state!=AW_LR_RUNNING)return s->state;continue;}
        if(s->current<0){
            if(!s->heap_n){finish(s);if(s->state!=AW_LR_RUNNING)return s->state;continue;}
            if((s->again || s->not_ends) && points++>=AW_LR_AGAIN_POINTS)return s->state;   /* few of them probe: a frame's share */
            s->current=unqueue(s);s->flags[s->current]|=F_CLOSED;s->dir=0;s->near=0;s->expanded++;
            popped(s,s->current);
            if(in_region(s,s->current)){s->end=s->current;finish(s);continue;}   /* never NONE: its route next */
            consider(s,s->current);
        }
        if(s->dir<8){judge(s,s->current,order[s->dir]);s->dir++;continue;}
        /* every step of it judged: the open ones lead on */
        for(k=0;k<8;k++){
            unsigned long g;
            if(!has_step(s,s->current,k) || (m=neighbour(s,s->current,k))<0 || (s->flags[m]&F_CLOSED))continue;
            g=s->g[s->current]+step_cost(s,s->current,k,m);
            if((s->flags[m]&F_QUEUED) && g>=s->g[m])continue;
            s->g[m]=g;s->from[m]=(unsigned char)k;
            queue(s,m);
        }
        s->current=-1;
    }
    return s->state;
}

/* ---- following it ---- */
/* the level distance (squared) from AT to the stretch from A to B */
static float off_line2(const float a[3],const float b[3],const float at[3]){
    float dx=b[0]-a[0],dy=b[1]-a[1],l2=dx*dx+dy*dy,t=l2>0?((at[0]-a[0])*dx+(at[1]-a[1])*dy)/l2:1,px,py;
    t=t<0?0:t>1?1:t;
    px=a[0]+dx*t-at[0];py=a[1]+dy*t-at[1];
    return px*px+py*py;
}
/* the point LOOK on along the route from the place T (0 to 1) of its stretch K, at most its end */
static void look_on(const float (*route)[3],int points,int k,float t,float look,float to[3]){
    const float *a=route[k],*b=route[k+1];
    float sx=a[0]+(b[0]-a[0])*t,sy=a[1]+(b[1]-a[1])*t,sz=a[2]+(b[2]-a[2])*t;
    for(;;){
        const float *e=route[k+1];float ex=e[0]-sx,ey=e[1]-sy,el=(float)sqrt(ex*ex+ey*ey);
        if(el>=look || k+1>=points-1){
            float f=el>0?(el<look?1:look/el):1;
            to[0]=sx+ex*f;to[1]=sy+ey*f;to[2]=sz+(e[2]-sz)*f;
            return;
        }
        look-=el;sx=e[0];sy=e[1];sz=e[2];k++;
    }
}
/* CHECKED: a walked route's end (AW_LocalFollow), else a drop's top (AW_LocalFollowDrop); aw_localroute.h */
static int follow_line(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,
                       float to[3],float *along,float *off,int checked){
    float done=0,len,t,dx,dy,px,py;int k,end;
    if(points<2){if(points==1){to[0]=route[0][0];to[1]=route[0][1];to[2]=route[0][2];}*along=0;*off=0;
                 return AW_LR_FOLLOW_END;}
    if(*seg<0)*seg=0;
    if(*seg>points-2)*seg=points-2;
    for(;;){
        const float *a=route[*seg],*b=route[*seg+1];
        dx=b[0]-a[0];dy=b[1]-a[1];len=(float)sqrt(dx*dx+dy*dy);
        t=len>0?((at[0]-a[0])*dx+(at[1]-a[1])*dy)/(len*len):1;
        /* past this point (or at it, a step away), or nearer the next stretch than this one (a sharp turn's corner
         * cut: LOCALROUTE-FOLLOW-HELD-AT-SHARP-TURN-76, aw_localroute.h): on to the next stretch */
        if(*seg<points-2 && (t>=1 || flat2(at,b)<=(AW_LR_STEP*0.5f)*(AW_LR_STEP*0.5f) ||
                             off_line2(b,route[*seg+2],at)<off_line2(a,b,at))){(*seg)++;continue;}
        break;
    }
    for(k=0;k<*seg;k++)done+=(float)sqrt(flat2(route[k],route[k+1]));
    {
        const float *a=route[*seg],*b=route[*seg+1];float tc;
        dx=b[0]-a[0];dy=b[1]-a[1];len=(float)sqrt(dx*dx+dy*dy);
        tc=t<0?0:t>1?1:t;
        px=a[0]+dx*tc;py=a[1]+dy*tc;
        *off=(float)sqrt((at[0]-px)*(at[0]-px)+(at[1]-py)*(at[1]-py));
        *along=done+len*tc;
        if(checked){
            /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: on its last stretch only, near its last point (OFF is the distance
             * to it once past it): never the caller's window, which can be wider than the whole route */
            if(reach>AW_LR_END_NEAR)reach=AW_LR_END_NEAR;
            end=*seg==points-2 && (flat2(at,b)<=reach*reach || (t>=1 && *off<=AW_LR_END_PAST));
        }
        else end=flat2(at,route[points-1])<=reach*reach || (*seg==points-2 && t>=1 && *off<=AW_LR_OFF_TRACK);
        if(end){
            to[0]=route[points-1][0];to[1]=route[points-1][1];to[2]=route[points-1][2];
            return AW_LR_FOLLOW_END;
        }
        look_on(route,points,*seg,tc,look,to);   /* the steering point LOOK on from the nearest point of the line */
    }
    return AW_LR_FOLLOW_GOING;
}
int AW_LocalFollow(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,float to[3],
                   float *along,float *off){
    return follow_line(route,points,at,seg,look,reach,to,along,off,1);
}
int AW_LocalFollowDrop(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,float to[3],
                       float *along,float *off){
    return follow_line(route,points,at,seg,look,reach,to,along,off,0);
}

/* WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES, the walk) */
int AW_LocalBend(const aw_lr_io_t *io,const float (*route)[3],int points,int seg,const float at[3],float to[3],
                 long *traces){
    float x,y,len,z,look,t,sx,sy,line[2];int k,n,i,near=0;
    if(seg<0 || seg>points-2)return 0;
    for(k=seg;k<=seg+1;k++)   /* a bend (never one of the route's two ends) he is near, that the way to TO leaves */
        if(k>0 && k<points-1 && flat2(at,route[k])<=AW_LR_LOOK*AW_LR_LOOK && off_line2(at,to,route[k])>.25f)near=1;
    sx=route[seg+1][0]-route[seg][0];sy=route[seg+1][1]-route[seg][1];len=sx*sx+sy*sy;
    t=len>0?((at[0]-route[seg][0])*sx+(at[1]-route[seg][1])*sy)/len:0;
    t=t<0?0:t>1?1:t;
    line[0]=route[seg][0]+sx*t;line[1]=route[seg][1]+sy*t;
    if(!near && flat2(at,line)<=AW_LR_BEND_OFF*AW_LR_BEND_OFF)return 0;   /* on the line, no bend: looked at by the plan */
    for(look=AW_LR_LOOK;;look*=.5f){
        if(look<AW_LR_LOOK){
            if(look<AW_LR_BEND_LOOK)return 1;   /* the least look: close along the route itself */
            look_on(route,points,seg,t,look,to);
        }
        x=to[0]-at[0];y=to[1]-at[1];z=at[2];
        n=(int)((float)sqrt(x*x+y*y)/AW_LR_LEDGE_RUN+.99f);
        for(i=1;i<=n && !AW_LocalLedge(io,at[0]+x*(float)i/(float)n,at[1]+y*(float)i/(float)n,z,&z,traces);i++);
        if(i>n)return look<AW_LR_LOOK;   /* clear */
    }
}

/* ---- his trail and the back-out (aw_localroute.h THE BACK-OUT; WALK-WEDGED-BALMORA-CAIUS-77) ---- */
void AW_LocalTrailClear(aw_lr_trail_t *t){memset(t,0,sizeof(*t));}
const float *AW_LocalTrailAt(const aw_lr_trail_t *t,int k){
    if(k<0 || k>=t->n)return NULL;
    return t->p[(t->next-1-k+2*AW_LR_TRAIL)%AW_LR_TRAIL];
}
int AW_LocalTrailAdd(aw_lr_trail_t *t,const float at[3]){
    const float *newest=AW_LocalTrailAt(t,0);
    if(newest){
        float dz=at[2]-newest[2],d2=flat2(newest,at);
        if(d2+dz*dz>AW_LR_TRAIL_JUMP*AW_LR_TRAIL_JUMP)t->n=0;   /* a teleport, a load: a new trail */
        else if(d2<AW_LR_TRAIL_STEP*AW_LR_TRAIL_STEP)return 0;
    }
    memcpy(t->p[t->next],at,sizeof(t->p[0]));
    t->next=(t->next+1)%AW_LR_TRAIL;
    if(t->n<AW_LR_TRAIL)t->n++;
    return 1;
}
void AW_LocalTrailCut(aw_lr_trail_t *t,int k){
    if(k<=0)return;
    if(k>t->n)k=t->n;
    t->n-=k;t->next=(t->next-k+AW_LR_TRAIL)%AW_LR_TRAIL;
}
#define BACK_DIRS 8
void AW_LocalBackBegin(aw_lr_back_t *b,const aw_lr_trail_t *t,const float from[3],const aw_lr_io_t *io){
    const float *p;int k;
    memset(b,0,sizeof(*b));
    b->io=io;b->state=AW_LR_RUNNING;b->kind=AW_LR_OPEN;b->blocker=-1;b->pick=-1;b->dir=BACK_DIRS;
    memcpy(b->from,from,sizeof(b->from));memcpy(b->at,from,sizeof(b->at));
    memcpy(b->route[0],from,sizeof(b->route[0]));b->points=1;b->unstick=0;
    for(k=0;(p=AW_LocalTrailAt(t,k))!=NULL;k++)memcpy(b->trail[k],p,sizeof(b->trail[0]));
    b->n=k;
    if(!b->n){b->state=AW_LR_NONE;b->why=AW_LR_BACK_NO_TRAIL;}
}
/* heading D (0 east, counterclockwise, 45 degrees apart) as a level unit vector */
static void heading(int d,float h[2]){
    float len=(d&1)?1.41421356f:1.0f;
    h[0]=(float)step_dx[d]/len;h[1]=(float)step_dy[d]/len;
}
/* H within AW_LR_BACK_APART of the way from A to P (P on A: none) */
static int toward(const float a[3],const float p[3],const float h[2]){
    float dx=p[0]-a[0],dy=p[1]-a[1],len=(float)sqrt(dx*dx+dy*dy);
    if(len<0.5f)return 0;
    return (dx*h[0]+dy*h[1])/len>=AW_LR_BACK_APART;
}
/* at trail point K - 1 (just reached): H is the trail's own way, into the pocket (the newer point, or where he was
 * stuck) or on back (the older one) */
static int along_trail(const aw_lr_back_t *b,const float h[2]){
    const float *newer=b->k>=2?b->trail[b->k-2]:b->from;
    return toward(b->at,newer,h) || (b->k<b->n && toward(b->at,b->trail[b->k],h));
}
/* one step of the look along heading DIR from the trail point reached: closed, the next heading; AW_LR_BACK_LOOK open,
 * the pick */
static void look_step(aw_lr_back_t *b){
    float h[2],t,end[3];int kind,blocker=-1;
    heading(b->dir,h);
    if(!b->j){
        if(along_trail(b,h)){b->dir++;return;}
        memcpy(b->look,b->at,sizeof(b->look));b->looked++;
    }
    t=(float)(b->j+1)*AW_LR_STEP;
    kind=AW_LocalStep(b->io,b->look,b->at[0]+h[0]*t,b->at[1]+h[1]*t,end,&blocker,&b->traces);
    if(kind!=AW_LR_OPEN){b->closed[kind]++;b->dir++;b->j=0;return;}
    memcpy(b->look,end,sizeof(b->look));b->j++;
    if(t>=AW_LR_BACK_LOOK-0.001f){
        b->state=AW_LR_FOUND;b->why=AW_LR_BACK_FOUND;b->pick=b->k-1;b->way[0]=h[0];b->way[1]=h[1];
    }
}
/* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT): where the way back starts, one probe a call: where he is
 * stuck (UNSTICK 0), else place UNSTICK - 1 of the walk's own unstick (sv_phys.c SV_CheckStuck: Z 0 to 17 up, X and Y
 * a unit to either side, in its order; his own place not twice), the box at AW_LR_LIFT over it clear of everything */
#define BACK_UNSTICK (18*9)
static void unstick_step(aw_lr_back_t *b){
    float p[3];int blocker=-1;
    memcpy(p,b->from,sizeof(p));
    if(b->unstick>0){
        int k=b->unstick-1;
        if(k==4){k=5;b->unstick++;}   /* 0 0 0: his own place, tried first */
        p[0]+=(float)(k/3%3-1);p[1]+=(float)(k%3-1);p[2]+=(float)(k/9);
    }
    p[2]+=AW_LR_LIFT;
    b->traces++;
    if(b->io->sweep(b->io->context,p,p,&blocker)){p[2]-=AW_LR_LIFT;memcpy(b->at,p,sizeof(b->at));b->unstick=-1;return;}
    if(++b->unstick>BACK_UNSTICK){b->state=AW_LR_NONE;b->why=AW_LR_BACK_CLOSED;b->kind=AW_LR_SOLID;b->blocker=blocker;}
}
/* one step of the way back toward the next trail point (at most AW_LR_STEP, on the straight line to it); the point
 * reached: into the route, and looked at once it lies AW_LR_BACK_CLEAR from where he was stuck */
static void back_step(aw_lr_back_t *b){
    const float *t;float dx,dy,len,go,end[3];int kind,blocker=-1;
    if(b->k>=b->n){b->state=AW_LR_NONE;b->why=AW_LR_BACK_ENDED;return;}
    t=b->trail[b->k];
    dx=t[0]-b->at[0];dy=t[1]-b->at[1];len=(float)sqrt(dx*dx+dy*dy);
    if(len>0.5f){
        go=len<AW_LR_STEP+0.5f?len:AW_LR_STEP;   /* the last step takes the rest, never a step of half a unit */
        kind=AW_LocalStep(b->io,b->at,b->at[0]+dx/len*go,b->at[1]+dy/len*go,end,&blocker,&b->traces);
        if(kind!=AW_LR_OPEN){b->state=AW_LR_NONE;b->why=AW_LR_BACK_CLOSED;b->kind=kind;b->blocker=blocker;return;}
        memcpy(b->at,end,sizeof(b->at));b->length+=go;
        if(go<len)return;   /* on toward it */
    }
    if(flat2(b->route[b->points-1],b->at)>0.25f){memcpy(b->route[b->points],b->at,sizeof(b->at));b->points++;}
    b->k++;
    if(flat2(b->at,b->from)>=AW_LR_BACK_CLEAR*AW_LR_BACK_CLEAR){b->dir=0;b->j=0;}
}
int AW_LocalBackRun(aw_lr_back_t *b,int budget){
    long stop=b->traces+budget;
    while(b->state==AW_LR_RUNNING){
        if(b->traces>=stop)return AW_LR_RUNNING;
        if(b->traces>=AW_LR_BACK_TRACES){b->state=AW_LR_NONE;b->why=AW_LR_BACK_SPENT;break;}
        if(b->unstick>=0)unstick_step(b);   /* WALK-WEDGED-BALMORA-CAIUS-77: where the way back starts */
        else if(b->dir<BACK_DIRS)look_step(b);
        else back_step(b);
    }
    return b->state;
}
int AW_LocalBackFails(const aw_lr_back_t *b,aw_lr_fails_t *t,int most,double now){
    int k,n=0;float dir[2];
    if(b->state!=AW_LR_FOUND)return 0;
    for(k=b->points-1;k>=1 && n<most;k--){
        dir[0]=b->route[k-1][0]-b->route[k][0];dir[1]=b->route[k-1][1]-b->route[k][1];
        if(dir[0]*dir[0]+dir[1]*dir[1]<1)continue;
        AW_LocalFailAdd(t,b->route[k],dir,0,now);n++;
    }
    return n;
}

/* ---- a line of places (WALK-STUCK-NEAREST-ROAD-77, aw_localroute.h A LINE) ---- */
void AW_LocalLineBegin(aw_lr_line_t *l,const aw_lr_io_t *io,const float (*way)[3],const unsigned char *marks,int points,
                       float reach,float level){
    memset(l,0,sizeof(*l));
    l->io=io;l->way=way;l->marks=marks;l->points=points;l->reach=reach;l->level=level;
    l->state=points>1?AW_LR_RUNNING:AW_LR_FOUND;l->blocker=-1;
}
void AW_LocalLineFrom(aw_lr_line_t *l,int k){
    l->k=k;l->stands=l->look=l->ledge=l->round=0;l->off=0;l->kind=AW_LR_OPEN;l->blocker=-1;
    l->state=k+1<l->points?AW_LR_RUNNING:AW_LR_FOUND;
}
void AW_LocalLineAt(aw_lr_line_t *l,const float at[3]){
    memcpy(l->at,at,sizeof(l->at));
    l->stands=l->round=1;l->look=l->ledge=0;l->off=0;l->kind=AW_LR_OPEN;l->blocker=-1;l->state=AW_LR_RUNNING;
}
int AW_LocalLineMarks(const aw_lr_line_t *l){return l->marks && l->k+1<l->points?l->marks[l->k]:0;}
static int line_swims(const aw_lr_line_t *l){return (AW_LocalLineMarks(l)&AW_LR_LINE_SWIM)!=0;}
static void line_closed(aw_lr_line_t *l,int kind){l->state=AW_LR_NONE;l->kind=kind;}
/* he stands at place K: on its floor, or in its water where the line is swum */
static void line_stand(aw_lr_line_t *l){
    const float *a=l->way[l->k];float top,z,nz;int kind,blocker=-1;
    memcpy(l->at,a,sizeof(l->at));
    kind=floor_at(l->io,a[0],a[1],a,AW_LR_STEP_HEIGHT,0.f,&top,&z,&nz,&blocker,&l->traces);
    if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z){kind=AW_LR_STEEP;blocker=-1;}   /* no one stands there: he slides */
    if(line_swims(l) && (kind==AW_LR_WATER || kind==AW_LR_DROP) && swims_at(l->io,a[0],a[1],a[2])){
        kind=AW_LR_OPEN;z=a[2];
    }
    if(kind!=AW_LR_OPEN){l->blocker=blocker;line_closed(l,kind);return;}
    l->at[0]=a[0];l->at[1]=a[1];l->at[2]=z;
    memcpy(l->from,l->at,sizeof(l->from));
    l->stands=1;
}
/* a step from AT to X Y swum at height H: he swims there (swims_at), no more than a step up, the box's way free (over
 * the higher end, then down) */
static int line_swum(aw_lr_line_t *l,float x,float y,float h,float end[3]){
    float a[3],b[3],top=(h>l->at[2]?h:l->at[2])+AW_LR_LIFT;
    if(h>l->at[2]+AW_LR_STEP_HEIGHT || !swims_at(l->io,x,y,h))return 0;
    memcpy(a,l->at,sizeof(a));a[2]=top;b[0]=x;b[1]=y;b[2]=top;
    l->traces++;
    if(!l->io->sweep(l->io->context,a,b,&l->blocker))return 0;
    end[0]=x;end[1]=y;end[2]=h;
    if(top-h>AW_LR_LIFT+0.01f){
        l->traces++;
        if(!l->io->sweep(l->io->context,b,end,&l->blocker))return 0;
    }
    return 1;
}
/* at place K+1, or within the last one's REACH, LEFT from it on the level: on its floor? then on to the next */
static void line_there(aw_lr_line_t *l,float left){
    const float *b=l->way[l->k+1];int last=l->k+2>=l->points;float off=l->at[2]-b[2];
    if(!(last && l->level<0) && fabs(off)>l->level+left*AW_LR_SLOPE_RISE){
        l->off=off;line_closed(l,off>0?AW_LR_DROP:AW_LR_RISE);return;
    }
    memcpy(l->from,l->at,sizeof(l->from));
    l->k++;l->look=l->round=0;
    if(last)l->state=AW_LR_FOUND;
}
static void line_step(aw_lr_line_t *l){
    const float *a,*b;float dx,dy,len,go,x,y,end[3],whole,h,z;int kind,blocker=-1,last,floor;
    if(AW_LocalLineMarks(l)&AW_LR_LINE_OPEN){AW_LocalLineFrom(l,l->k+1);return;}
    if(!l->stands){line_stand(l);return;}
    a=l->way[l->k];b=l->way[l->k+1];last=l->k+2>=l->points;
    dx=b[0]-l->at[0];dy=b[1]-l->at[1];len=(float)sqrt(dx*dx+dy*dy);
    if(len<0.01f || (last && len<=l->reach)){line_there(l,len);return;}
    go=len<AW_LR_STEP+0.5f?len:AW_LR_STEP;   /* the last step takes the rest, never a step of half a unit */
    if(l->round || !(AW_LocalLineMarks(l)&AW_LR_LINE_WALKED)){   /* a look a call: a ledge between the two ends */
        if(!l->look)l->look_z=l->at[2];
        h=(float)(l->look+1)*AW_LR_LEDGE_RUN;
        if(h<go){
            l->look++;
            kind=ledge_at(l->io,l->at[0]+dx/len*h,l->at[1]+dy/len*h,l->look_z,&z,&l->traces,&floor);
            if(kind>0){l->ledge=1;line_closed(l,AW_LR_DROP);return;}
            if(kind<0){line_closed(l,AW_LR_UNLOADED);return;}   /* a ledge there or not: not known */
            l->look_z=z;
            return;
        }
    }
    x=l->at[0]+dx/len*go;y=l->at[1]+dy/len*go;
    kind=AW_LocalStep(l->io,l->at,x,y,end,&blocker,&l->traces);
    if(line_swims(l) && (kind==AW_LR_WATER || kind==AW_LR_DROP)){
        dx=b[0]-a[0];dy=b[1]-a[1];whole=(float)sqrt(dx*dx+dy*dy);
        h=whole>0.01f?b[2]+(a[2]-b[2])*(len-go)/whole:b[2];
        if(line_swum(l,x,y,h,end) || line_swum(l,x,y,a[2]<b[2]?a[2]:b[2],end))kind=AW_LR_OPEN;
    }
    if(kind!=AW_LR_OPEN){l->blocker=blocker;line_closed(l,kind);return;}
    memcpy(l->at,end,sizeof(l->at));
    l->look=0;
    if(go>=len)line_there(l,0);
}
int AW_LocalLineRun(aw_lr_line_t *l,int budget){
    long stop=l->traces+budget;
    while(l->state==AW_LR_RUNNING && l->traces<stop)line_step(l);
    return l->state;
}

int AW_LocalLevelOk(float dz,float flat){return fabs(dz)<=AW_LR_LEVEL+flat*AW_LR_SLOPE_RISE;}
int AW_LocalPreferGrid(float direct_checked,float direct_left,float grid_estimate){
    return grid_estimate<direct_checked+direct_left;
}
