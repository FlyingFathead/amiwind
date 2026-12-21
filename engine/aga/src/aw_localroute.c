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
#define Z_UNIT 8.0f           /* the heights are kept in 1/8 units from the start's */

static const char *const kind_names[AW_LR_KINDS]={"open","solid","steep","drop","rise","water","not loaded",
                                                   "failed before","corner"};
const char *AW_LocalKindName(int kind){return kind>=0 && kind<AW_LR_KINDS?kind_names[kind]:"?";}
static const signed char step_dx[8]={1,1,0,-1,-1,-1,0,1};
static const signed char step_dy[8]={0,1,1,1,0,-1,-1,-1};
static const unsigned char order[8]={0,2,4,6,1,3,5,7};   /* the side steps first: a diagonal needs both open */

int AW_LocalSize(int k){return k<=0?AW_LR_SIZE0:k==1?AW_LR_SIZE1:AW_LR_SIZE2;}
float AW_LocalSpacing(int k){return k>=2?AW_LR_STEP_WIDE:AW_LR_STEP;}
float AW_LocalSearchSpan(const aw_lr_search_t *s){return (float)(s->size-1)*s->step;}

/* ---- failed approaches ---- */
static float flat2(const float *a,const float *b){
    float x=b[0]-a[0],y=b[1]-a[1];
    return x*x+y*y;
}
static int alive(const aw_lr_fail_t *f,double now){return f->used && (f->until<=0 || now<f->until);}
void AW_LocalFailsClear(aw_lr_fails_t *t){memset(t,0,sizeof(*t));}
void AW_LocalFailAdd(aw_lr_fails_t *t,const float at[3],const float dir[2],int being,double now){
    aw_lr_fail_t *f=&t->f[t->next];float len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);
    t->next=(t->next+1)%AW_LR_FAILS;
    f->at[0]=at[0];f->at[1]=at[1];f->at[2]=at[2];
    f->dir[0]=len>0?dir[0]/len:1;f->dir[1]=len>0?dir[1]/len:0;
    f->until=being?now+AW_LR_BEING_SECONDS:0;f->used=1;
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
    /* g, heights, heap, places in it, from, flags, open, tried */
    return n*(sizeof(unsigned long)+sizeof(short)+2*sizeof(unsigned short)+4);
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
static int in_region(const aw_lr_search_t *s,int n){
    float p[3],flat;
    point_of(s,n,p);flat=(float)sqrt(flat2(p,s->goal));
    if(!s->goal_inside)return flat<=s->region;
    return flat<=s->reach && (!s->goal_level || AW_LocalLevelOk(p[2]-s->goal[2],flat));
}
static unsigned long estimate(const aw_lr_search_t *s,int n){
    float left=goal_flat(s,n)-(s->goal_inside?s->reach:s->region);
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
    s->from=b;b+=n;s->flags=b;b+=n;s->open=b;b+=n;s->tried=b;
    memset(s->from,NO_STEP,n);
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
    s->current=-1;s->end=-1;s->best=-1;s->state=AW_LR_RUNNING;
    queue(s,first);
}

/* ---- a step ---- */
static void close_step(aw_lr_search_t *s,int n,int d,int m,int kind,int blocker,int both){
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]&=(unsigned char)~(1u<<d);
    if(both && m>=0){s->tried[m]|=(unsigned char)(1u<<((d+4)&7));s->open[m]&=(unsigned char)~(1u<<((d+4)&7));}
    s->closed[kind]++;
    if(kind!=AW_LR_CORNER)s->near=1;
    if(kind==AW_LR_SOLID && blocker>=0){
        int i;
        for(i=0;i<s->blocker_n;i++)if(s->blockers[i]==blocker)break;
        if(i==s->blocker_n && s->blocker_n<4)s->blockers[s->blocker_n++]=blocker;
    }
}
static int has_step(const aw_lr_search_t *s,int n,int d){return (s->tried[n]>>d&1) && (s->open[n]>>d&1);}
/* judge the step from point N in direction D (aw_localroute.h): 1 open */
static int judge(aw_lr_search_t *s,int n,int d){
    float a[3],b[3],lo[3],hi[3],z,nz,run,rise,top,limit;int m=neighbour(s,n,d),kind,blocker=-1;
    if(m<0)return 0;   /* the lattice's edge */
    if(s->tried[n]>>d&1){   /* judged from the other side already */
        if(!(s->open[n]>>d&1))s->near=1;
        return s->open[n]>>d&1;
    }
    if((d&1) && !(has_step(s,n,(d+7)&7) && has_step(s,n,(d+1)&7))){close_step(s,n,d,m,AW_LR_CORNER,-1,0);return 0;}
    point_of(s,n,a);point_of(s,m,b);
    if(AW_LocalFailHit(s->fails,a,b,s->now)){close_step(s,n,d,m,AW_LR_FAILED,-1,0);return 0;}
    run=(d&1)?s->step*1.41421356f:s->step;
    limit=run*AW_LR_SLOPE_RISE;
    if(limit<AW_LR_STEP_HEIGHT)limit=AW_LR_STEP_HEIGHT;
    top=a[2]+limit+AW_LR_RISE_MARGIN;
    /* 1. the floor at B, from A's height: once found it is kept (from another neighbour at another height its
     *    floor is looked for again; another floor there is another level, not this point's) */
    if(!(s->flags[m]&F_STOOD) || fabs(b[2]-a[2])>limit+AW_LR_RISE_MARGIN){
        s->traces++;
        kind=s->io->floor(s->io->context,b[0],b[1],top,a[2]-limit-AW_LR_RISE_MARGIN,&z,&nz,&blocker);
        if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z)kind=AW_LR_STEEP;
        if(kind!=AW_LR_OPEN){close_step(s,n,d,m,kind,blocker,0);return 0;}
        if(s->flags[m]&F_STOOD){
            if(fabs(z-b[2])>1.0f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}   /* another level */
        }else{
            float k=(z-s->z0)*Z_UNIT;
            if(k>32767.f || k<-32767.f){close_step(s,n,d,m,AW_LR_RISE,-1,0);return 0;}
            s->z[m]=(short)(k<0?k-0.5f:k+0.5f);s->flags[m]|=F_STOOD;s->stood++;
        }
        b[2]=s->z0+(float)s->z[m]/Z_UNIT;
    }
    /* 2. the rise within the step height or the walkable slope over the run */
    rise=b[2]-a[2];
    if(fabs(rise)>limit+0.001f){close_step(s,n,d,m,AW_LR_RISE,-1,1);return 0;}
    /* 3. the box raised at the lower point to the higher one's height, then across */
    if(a[2]<=b[2]){memcpy(lo,a,sizeof(lo));memcpy(hi,b,sizeof(hi));}else{memcpy(lo,b,sizeof(lo));memcpy(hi,a,sizeof(hi));}
    z=hi[2]+AW_LR_LIFT;
    if(hi[2]-lo[2]>0.01f){
        float s0[3],s1[3];
        s0[0]=s1[0]=lo[0];s0[1]=s1[1]=lo[1];s0[2]=lo[2]+AW_LR_LIFT;s1[2]=z;
        s->traces++;
        if(!s->io->sweep(s->io->context,s0,s1,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,1);return 0;}
    }
    lo[2]=z;hi[2]=z;
    s->traces++;
    if(!s->io->sweep(s->io->context,lo,hi,&blocker)){close_step(s,n,d,m,AW_LR_SOLID,blocker,1);return 0;}
    s->tried[n]|=(unsigned char)(1u<<d);s->open[n]|=(unsigned char)(1u<<d);
    s->tried[m]|=(unsigned char)(1u<<((d+4)&7));s->open[m]|=(unsigned char)(1u<<((d+4)&7));
    s->closed[AW_LR_OPEN]++;
    return 1;
}
/* one step on its own (aw_localroute.h AW_LocalStep): the rules of judge above, nothing kept */
int AW_LocalStep(const aw_lr_io_t *io,const float a[3],float bx,float by,float b[3],int *blocker,long *traces){
    float lo[3],hi[3],z,nz,run,limit,top;int kind;
    *blocker=-1;
    run=(float)sqrt((bx-a[0])*(bx-a[0])+(by-a[1])*(by-a[1]));
    limit=run*AW_LR_SLOPE_RISE;
    if(limit<AW_LR_STEP_HEIGHT)limit=AW_LR_STEP_HEIGHT;
    top=a[2]+limit+AW_LR_RISE_MARGIN;
    if(traces)(*traces)++;
    kind=io->floor(io->context,bx,by,top,a[2]-limit-AW_LR_RISE_MARGIN,&z,&nz,blocker);
    if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z)kind=AW_LR_STEEP;
    if(kind!=AW_LR_OPEN)return kind;
    b[0]=bx;b[1]=by;b[2]=z;
    if(fabs(z-a[2])>limit+0.001f)return AW_LR_RISE;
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
static unsigned long step_cost(const aw_lr_search_t *s,int n,int d,int m){
    float run=(d&1)?s->step*1.41421356f:s->step,dz=(float)fabs((float)(s->z[m]-s->z[n])/Z_UNIT),c,slope;
    c=run;
    slope=dz/run;
    if(slope>AW_LR_EASY_RISE){
        float k=(slope-AW_LR_EASY_RISE)/(AW_LR_SLOPE_RISE-AW_LR_EASY_RISE);
        c+=run*AW_LR_STEEP_COST*(k>1?1:k);
    }
    if(s->near)c*=AW_LR_NEAR;
    c+=dz*AW_LR_CLIMB;
    return (unsigned long)(c*COST_UNIT+0.5f);
}

/* ---- the route ---- */
static int line_ok(const aw_lr_search_t *s,int a,int b){
    int i=a%s->size,j=a/s->size,i1=b%s->size,j1=b/s->size,si=(i1>i)-(i1<i),sj=(j1>j)-(j1<j);
    long ni=i1>i?i1-i:i-i1,nj=j1>j?j1-j:j-j1,ki=0,kj=0;
    int n=a;
    while(ki<ni || kj<nj){
        long side=(1+2*ki)*nj-(1+2*kj)*ni;
        int d,m;
        if(kj>=nj || (ki<ni && side<0)){d=si>0?0:4;ki++;}
        else if(ki>=ni || side>0){d=sj>0?2:6;kj++;}
        else{   /* through a corner: both points beside it stood on, the diagonal step found open */
            int c1=n+si,c2=n+sj*s->size;
            if(!(s->flags[c1]&F_STOOD) || !(s->flags[c2]&F_STOOD))return 0;
            d=si>0?(sj>0?1:7):(sj>0?3:5);ki++;kj++;
        }
        if(!has_step(s,n,d))return 0;
        m=neighbour(s,n,d);
        if(m<0)return 0;
        n=m;
    }
    return 1;
}
static void make_route(aw_lr_search_t *s,int end){
    /* the points from the start to END (the queue's array holds them, end first: the search is over) */
    int count=0,n=end,i,k;unsigned short *chain=s->heap;float p[3],q[3];
    while(n>=0 && count<s->cells){
        chain[count++]=(unsigned short)n;
        if(s->from[n]==NO_STEP)break;
        n=neighbour(s,n,(s->from[n]+4)&7);
    }
    for(i=0;i<count/2;i++){unsigned short t=chain[i];chain[i]=chain[count-1-i];chain[count-1-i]=t;}
    s->length=0;
    for(i=1;i<count;i++){point_of(s,chain[i-1],p);point_of(s,chain[i],q);s->length+=(float)sqrt(flat2(p,q));}
    s->points=0;
    point_of(s,chain[0],s->route[s->points++]);
    for(i=0;i<count-1;){
        k=i+1;
        while(k+1<count && line_ok(s,chain[i],chain[k+1]))k++;
        if(s->points>=AW_LR_POINTS){s->state=AW_LR_PARTIAL;break;}   /* the next plan from the last one kept */
        point_of(s,chain[k],s->route[s->points++]);
        i=k;
    }
    point_of(s,end,p);
    s->left=goal_flat(s,end)+AW_LR_FAIL_COST*(float)AW_LocalFailsOnLine(s->fails,p,s->goal,s->now);
}
static void finish(aw_lr_search_t *s){
    /* the region of a goal outside the lattice is part of the way: its next plan from there */
    if(s->end>=0){s->state=s->goal_inside?AW_LR_FOUND:AW_LR_PARTIAL;make_route(s,s->end);return;}
    if(s->best>=0){s->state=AW_LR_PARTIAL;make_route(s,s->best);return;}
    s->state=AW_LR_NONE;s->points=0;s->length=0;s->left=s->start_left;
}
/* a point popped: the best partial end so far, at least AW_LR_GAIN nearer: its route's cost plus its estimate left
 * (failed approaches counted), the estimate weighed as the search weighs it (AW_LR_GREED: of two ends on one straight
 * way the farther along it) */
static void consider(aw_lr_search_t *s,int n){
    float flat=goal_flat(s,n),score,p[3];
    if(flat>s->start_left-AW_LR_GAIN)return;
    point_of(s,n,p);
    score=(float)s->g[n]/COST_UNIT+AW_LR_GREED*(flat+AW_LR_FAIL_COST*
                                                (float)AW_LocalFailsOnLine(s->fails,p,s->goal,s->now));
    if(s->best<0 || score<s->best_score){s->best=n;s->best_score=score;}
}
int AW_LocalSearchRun(aw_lr_search_t *s,int budget){
    long limit=s->traces+budget;
    if(s->state!=AW_LR_RUNNING)return s->state;
    while(s->traces<limit){
        int k,m;
        if(s->traces>=AW_LR_PLAN_TRACES){finish(s);return s->state;}
        if(s->current<0){
            if(!s->heap_n){finish(s);return s->state;}
            s->current=unqueue(s);s->flags[s->current]|=F_CLOSED;s->dir=0;s->near=0;s->expanded++;
            if(in_region(s,s->current)){s->end=s->current;finish(s);return s->state;}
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
int AW_LocalFollow(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,float to[3],
                   float *along,float *off){
    float done=0,len,t,dx,dy,px,py,rest;int k;
    if(points<2){if(points==1){to[0]=route[0][0];to[1]=route[0][1];to[2]=route[0][2];}*along=0;*off=0;
                 return AW_LR_FOLLOW_END;}
    if(*seg<0)*seg=0;
    if(*seg>points-2)*seg=points-2;
    for(;;){
        const float *a=route[*seg],*b=route[*seg+1];
        dx=b[0]-a[0];dy=b[1]-a[1];len=(float)sqrt(dx*dx+dy*dy);
        t=len>0?((at[0]-a[0])*dx+(at[1]-a[1])*dy)/(len*len):1;
        /* past this point (or at it, a step away): on to the next stretch */
        if(*seg<points-2 && (t>=1 || flat2(at,b)<=(AW_LR_STEP*0.5f)*(AW_LR_STEP*0.5f))){(*seg)++;continue;}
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
        if(flat2(at,route[points-1])<=reach*reach || (*seg==points-2 && t>=1 && *off<=AW_LR_OFF_TRACK)){
            to[0]=route[points-1][0];to[1]=route[points-1][1];to[2]=route[points-1][2];
            return AW_LR_FOLLOW_END;
        }
        /* the steering point LOOK on from the nearest point of the line */
        rest=look;k=*seg;
        {
            float sx=px,sy=py,sz=a[2]+(b[2]-a[2])*tc;
            for(;;){
                const float *e=route[k+1];float ex=e[0]-sx,ey=e[1]-sy,el=(float)sqrt(ex*ex+ey*ey);
                if(el>=rest || k+1>=points-1){
                    float f=el>0?(el<rest?1:rest/el):1;
                    to[0]=sx+ex*f;to[1]=sy+ey*f;to[2]=sz+(e[2]-sz)*f;
                    break;
                }
                rest-=el;sx=e[0];sy=e[1];sz=e[2];k++;
            }
        }
    }
    return AW_LR_FOLLOW_GOING;
}

int AW_LocalLevelOk(float dz,float flat){return fabs(dz)<=AW_LR_LEVEL+flat*AW_LR_SLOPE_RISE;}
int AW_LocalPreferGrid(float direct_checked,float direct_left,float grid_estimate){
    return grid_estimate<direct_checked+direct_left;
}
