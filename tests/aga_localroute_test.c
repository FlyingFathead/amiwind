/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_localroute.c alone (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): the local route search on made-up ground, answered by the
 * probes as the engine's box traces answer them (the player's standing box, 14.64 x 14.24 x 33.25 map units, dropped
 * onto the ground or swept across it). The ground: a height field (flat, a walkable slope up and down, a slope too
 * steep, a terrace) with obstacles standing on it: upright posts and trunks (round), rocks and walls (boxes; a rock may
 * be stood on), a rope between two posts at chest height, water, and ground with no collision loaded. Every case is
 * judged on the route the search hands back: found, the way it goes (round the side that is open, away from the goal
 * first, through the gap), that every stretch of it is walkable by the same probes, the probes a frame and a plan, and
 * the dead end named by what closed it. Prints the probes, points expanded and time of each plan (the cost rows of
 * docs/performance/DEBUG_COST.md come from it). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "aw_localroute.h"

#define HX 7.32f
#define HY 7.12f
#define HZ 16.625f

/* ---- the made-up ground ---- */
enum {G_FLAT,G_SLOPE,G_RIDGE,G_TERRACE,G_SHELF};
typedef struct {int kind;float x0,y0,x1,y1,top;int stand;} solid_t;   /* a box: a rock, a wall (stand: its top a floor) */
typedef struct {float x,y,r,top;} post_t;                              /* a post or trunk, from the ground up */
typedef struct {float a[2],b[2],z;} rope_t;                            /* a rope at height z between two points */
static struct {
    int ground;float slope;            /* G_SLOPE: rise per unit along +x (negative: down) */
    float ridge_x0,ridge_x1,ridge_gap_y0,ridge_gap_y1,ridge_rise;   /* G_RIDGE: a steep band with a walkable ramp */
    float ter_x,ter_h,ramp_y0,ramp_y1;                              /* G_TERRACE: a step up at x, a ramp at y0..y1 */
    solid_t solid[16];int solids;
    post_t post[16];int posts;
    rope_t rope[4];int ropes;
    float water_x0,water_x1,water_y1;int water;   /* deep water for x in x0..x1, y under y1 */
    float unloaded_x;int unloaded;
    long floors,sweeps;
} w;
static void world_clear(void){memset(&w,0,sizeof(w));}
static float terrain(float x,float y){
    switch(w.ground){
    case G_SLOPE:return w.slope*x;
    case G_RIDGE:
        /* flat, then a band rising RIDGE_RISE over its width (steeper than walkable), flat above; within the gap's y the
         * band rises over the ramp's own run: a ramp from x0 - ramp to x1 */
        if(y>=w.ridge_gap_y0 && y<=w.ridge_gap_y1){
            float r0=w.ridge_x1-w.ridge_rise/0.5f;   /* a ramp of 0.5 rise per unit */
            if(x<=r0)return 0;
            if(x>=w.ridge_x1)return w.ridge_rise;
            return (x-r0)*0.5f;
        }
        if(x<=w.ridge_x0)return 0;
        if(x>=w.ridge_x1)return w.ridge_rise;
        return (x-w.ridge_x0)/(w.ridge_x1-w.ridge_x0)*w.ridge_rise;
    case G_TERRACE:
        /* a step of TER_H at x = TER_X (too high to step), a ramp across it for y in RAMP: 0.5 rise per unit */
        if(y>=w.ramp_y0 && y<=w.ramp_y1){
            float r0=w.ter_x-w.ter_h/0.5f;
            if(x<=r0)return 0;
            if(x>=w.ter_x)return w.ter_h;
            return (x-r0)*0.5f;
        }
        return x>=w.ter_x?w.ter_h:0;
    }
    return 0;
}
/* the highest ground under the box's footprint (its corners, edges' middles and middle) */
static float rest_x,rest_y;   /* where the box rests (the highest of those points): its floor's normal is there */
static float ground_under(float x,float y){
    static const float k[9][2]={{0,0},{1,1},{1,-1},{-1,1},{-1,-1},{1,0},{-1,0},{0,1},{0,-1}};
    float best=-1e9f;int i;
    for(i=0;i<9;i++){
        float px=x+k[i][0]*HX,py=y+k[i][1]*HY,h=terrain(px,py);
        if(h>best+0.001f){best=h;rest_x=px;rest_y=py;}
    }
    return best;
}
/* the floor's normal's upright part where the box rests: the ground's slope there, one-sided where the ground breaks
 * (the edge of a step: the box rests on its top) */
static float rest_normal(void){
    float h=terrain(rest_x,rest_y),gx,gy,a,b;
    a=terrain(rest_x+0.5f,rest_y)-h;b=h-terrain(rest_x-0.5f,rest_y);gx=fabs(a)<fabs(b)?a:b;
    a=terrain(rest_x,rest_y+0.5f)-h;b=h-terrain(rest_x,rest_y-0.5f);gy=fabs(a)<fabs(b)?a:b;
    gx*=2;gy*=2;
    return 1.0f/(float)sqrt(1+gx*gx+gy*gy);
}
static int box_meets_post(float x,float y,float zlo,float zhi,const post_t *p){
    float dx=fabs(p->x-x)-HX,dy=fabs(p->y-y)-HY,base=terrain(p->x,p->y);
    if(dx<0)dx=0;
    if(dy<0)dy=0;
    return dx*dx+dy*dy<p->r*p->r && zlo<base+p->top && zhi>base-64;
}
static int box_meets_solid(float x,float y,float zlo,float zhi,const solid_t *s){
    return x+HX>s->x0 && x-HX<s->x1 && y+HY>s->y0 && y-HY<s->y1 && zlo<s->top && zhi>-1000;
}
static int box_meets_rope(float x,float y,float zlo,float zhi,const rope_t *r){
    int i;
    if(!(zlo<r->z+0.5f && zhi>r->z-0.5f))return 0;
    for(i=0;i<=64;i++){
        float t=(float)i/64,px=r->a[0]+(r->b[0]-r->a[0])*t,py=r->a[1]+(r->b[1]-r->a[1])*t;
        if(fabs(px-x)<HX+0.5f && fabs(py-y)<HY+0.5f)return 1;
    }
    return 0;
}
/* what the box at X Y with its middle at Z meets: -1 nothing, 0 the ground, 1 + index an obstacle */
static int box_hit(float x,float y,float z){
    float lo=z-HZ,hi=z+HZ;int i;
    if(lo<ground_under(x,y)-0.01f)return 0;
    for(i=0;i<w.posts;i++)if(box_meets_post(x,y,lo,hi,&w.post[i]))return 1+i;
    for(i=0;i<w.solids;i++)if(box_meets_solid(x,y,lo,hi,&w.solid[i]))return 20+i;
    for(i=0;i<w.ropes;i++)if(box_meets_rope(x,y,lo,hi,&w.rope[i]))return 40+i;
    return -1;
}
/* the probes (aw_localroute.h aw_lr_io_t) */
static int floor_probe(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    float rest,ground,ground_nz;int i;
    (void)context;
    w.floors++;
    *blocker=-1;
    if(w.unloaded && x>w.unloaded_x)return AW_LR_UNLOADED;
    if((*blocker=box_hit(x,y,top))>=0)return AW_LR_SOLID;
    ground=ground_under(x,y)+HZ;ground_nz=rest_normal();
    rest=ground;
    for(i=0;i<w.solids;i++){   /* a rock's top it may stand on */
        const solid_t *s=&w.solid[i];
        if(s->stand && x+HX>s->x0 && x-HX<s->x1 && y+HY>s->y0 && y-HY<s->y1 && s->top+HZ>rest)rest=s->top+HZ;
    }
    if(rest<bottom)return AW_LR_DROP;
    if(rest>top)return AW_LR_SOLID;
    /* the box falls past every post's top and the ropes too (a fall that meets one is blocked: none are low here) */
    *z=rest;
    *nz=rest>ground+0.01f?1.0f:ground_nz;   /* a rock's top is level */
    if(w.water && x>w.water_x0 && x<w.water_x1 && y<w.water_y1)return AW_LR_WATER;
    return AW_LR_OPEN;
}
static int sweep_probe(void *context,const float a[3],const float b[3],int *blocker){
    float d=(float)sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])+(b[2]-a[2])*(b[2]-a[2]));
    int n=(int)ceil(d/0.5f),i;
    (void)context;
    w.sweeps++;
    if(n<1)n=1;
    for(i=0;i<=n;i++){
        float t=(float)i/n;int k=box_hit(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t);
        if(k>=0){*blocker=k;return 0;}
    }
    return 1;
}
static const aw_lr_io_t io={NULL,floor_probe,sweep_probe};

/* ---- a plan run as the engine runs it: AW_LR_FRAME_TRACES a call ---- */
static aw_lr_search_t s;
static int calls;
static double plan_ms;
static int plan(const float start[3],const float goal[3],int level,float reach,int size,const aw_lr_fails_t *fails,
                double now){
    void *block=malloc(AW_LocalSearchBytes(size));int st;long before;clock_t t0=clock();
    float step=AW_LocalSpacing(size==AW_LR_SIZE0?0:size==AW_LR_SIZE1?1:2);   /* the lattice of that size */
    assert(block);
    AW_LocalSearchBegin(&s,block,size,step,start,goal,level,reach,&io,fails,now);
    calls=0;
    do{
        before=s.traces;
        st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES);
        assert(s.traces-before<=AW_LR_FRAME_TRACES+2);   /* the frame's budget: a step's last traces past it by two */
        calls++;
    }while(st==AW_LR_RUNNING);
    assert(s.traces<=AW_LR_PLAN_TRACES+2);
    plan_ms=(double)(clock()-t0)*1000.0/CLOCKS_PER_SEC;
    free(block);
    return st;
}
static void said(const char *name,int st){
    int k;
    for(k=0;k<s.points;k++)printf("    route %d: %.1f %.1f %.1f\n",k,s.route[k][0],s.route[k][1],s.route[k][2]);
    printf("    closed:");
    for(k=0;k<AW_LR_KINDS;k++)printf(" %s %ld",AW_LocalKindName(k),s.closed[k]);
    printf("\n");
    printf("aga_localroute_test: %-34s %-7s %4ld probes in %3d frames, %4ld points expanded, %2d route points, "
           "%6.1f long, %.2f ms\n",name,st==AW_LR_FOUND?"found":st==AW_LR_PARTIAL?"partial":"none",s.traces,calls,
           s.expanded,s.points,s.length,plan_ms);
}
/* every stretch of the route walkable: the box carried along it on the ground (its floor at each half unit, a rise
 * between within a step) meets nothing, and no floor on it is steeper than walkable */
static void route_walkable(void){
    int k,i;
    for(k=0;k+1<s.points;k++){
        const float *a=s.route[k],*b=s.route[k+1];
        float d=(float)sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])),last=a[2];
        int n=(int)ceil(d/0.5f);
        if(n<1)n=1;
        for(i=0;i<=n;i++){
            float t=(float)i/n,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,z,nz;int bl;
            int st=floor_probe(NULL,x,y,last+AW_LR_STEP_HEIGHT+1,last-AW_LR_STEP_HEIGHT-1,&z,&nz,&bl);
            /* a rise within the step height in half a unit: a step the player's movement steps up (SV_WalkMove) */
            if(st!=AW_LR_OPEN || nz<AW_LR_WALKABLE_Z || fabs(z-last)>AW_LR_STEP_HEIGHT){
                printf("  stretch %d (%.1f %.1f) -> (%.1f %.1f) not walkable at %.1f %.1f: %s nz %.2f dz %.2f\n",k,a[0],
                       a[1],b[0],b[1],x,y,AW_LocalKindName(st),st==AW_LR_OPEN?nz:0,st==AW_LR_OPEN?z-last:0);
                assert(0);
            }
            last=z;
        }
    }
}
static float route_max_dist_from(const float p[2]){
    int k;float best=0;
    for(k=0;k<s.points;k++){float d=(float)sqrt((s.route[k][0]-p[0])*(s.route[k][0]-p[0])+(s.route[k][1]-p[1])*
                                                   (s.route[k][1]-p[1]));if(d>best)best=d;}
    return best;
}
static int route_side(float y_line,float x0,float x1){   /* +1 the route passes x0..x1 north of the line, -1 south */
    int k,i;
    for(k=0;k+1<s.points;k++)for(i=0;i<=16;i++){
        float t=(float)i/16,x=s.route[k][0]+(s.route[k+1][0]-s.route[k][0])*t,y=s.route[k][1]+(s.route[k+1][1]-
                                                                                          s.route[k][1])*t;
        if(x>=x0 && x<=x1)return y>y_line?1:-1;
    }
    return 0;
}

/* 1-3. flat, a walkable slope up and down: straight, one stretch */
static void open_ground(void){
    float a[3]={0,0,HZ},g[3]={150,40,HZ};int st;
    world_clear();
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("flat",st);
    assert(st==AW_LR_FOUND && s.points<=6 && s.closed[AW_LR_SOLID]==0 && s.length<175);
    route_walkable();
    world_clear();w.ground=G_SLOPE;w.slope=0.55f;   /* 29 degrees up */
    a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("walkable uphill (29 degrees)",st);
    assert(st==AW_LR_FOUND && s.points<=6 && s.length<175);
    route_walkable();
    world_clear();w.ground=G_SLOPE;w.slope=-0.55f;
    a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("walkable downhill",st);
    assert(st==AW_LR_FOUND && s.points<=6 && s.length<175);
    route_walkable();
}
/* 4. too steep straight up (a band at 63 degrees), a ramp at 27 degrees to the north: round by it */
static void too_steep(void){
    float a[3]={0,0,HZ},g[3]={150,0,60+HZ};int st;
    world_clear();w.ground=G_RIDGE;w.ridge_x0=70;w.ridge_x1=100;w.ridge_rise=60;w.ridge_gap_y0=80;w.ridge_gap_y1=120;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("too steep, a ramp round",st);
    assert(st==AW_LR_FOUND);
    assert(s.closed[AW_LR_STEEP]+s.closed[AW_LR_RISE]>0);
    assert(route_side(0,75,95)==1);
    route_walkable();
}
/* 5. a tree trunk on a hillside, right on the line: round it, and every stretch clear of it */
static void tree_on_hillside(void){
    float a[3]={0,0,0},g[3]={160,0,0};int st;
    world_clear();w.ground=G_SLOPE;w.slope=0.45f;
    w.post[0].x=80;w.post[0].y=2;w.post[0].r=6;w.post[0].top=200;w.posts=1;
    a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("tree trunk on a hillside",st);
    assert(st==AW_LR_FOUND && s.points>=3 && s.closed[AW_LR_SOLID]>0);
    route_walkable();
}
/* 6. a rope between two posts across the way, its south end against a wall: round the open north end */
static void roped_post(void){
    float a[3]={0,0,HZ},g[3]={160,0,HZ};int st;
    world_clear();
    w.post[0].x=80;w.post[0].y=-60;w.post[0].r=3;w.post[0].top=40;
    w.post[1].x=80;w.post[1].y=50;w.post[1].r=3;w.post[1].top=40;w.posts=2;
    w.rope[0].a[0]=80;w.rope[0].a[1]=-60;w.rope[0].b[0]=80;w.rope[0].b[1]=50;w.rope[0].z=20;w.ropes=1;
    w.solid[0].x0=60;w.solid[0].x1=100;w.solid[0].y0=-200;w.solid[0].y1=-60;w.solid[0].top=200;w.solids=1;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("rope between posts, one side open",st);
    assert(st==AW_LR_FOUND && route_side(0,79,81)==1);
    route_walkable();
}
/* 7. a big rock on the line; 8. a rock field with a narrow passage (20 units: the box is 14.64 wide) */
static void rocks(void){
    float a[3]={0,0,HZ},g[3]={168,0,HZ};int st,k;   /* inside the lattice: found */
    world_clear();
    w.solid[0].x0=70;w.solid[0].x1=130;w.solid[0].y0=-30;w.solid[0].y1=40;w.solid[0].top=120;w.solids=1;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("a big rock on the line",st);
    assert(st==AW_LR_FOUND && s.points>=3);
    route_walkable();
    world_clear();
    /* a row of rocks across the way at x 90..110, one gap of 20 at y -10..10, the rest shut far to both sides */
    w.solid[0].x0=90;w.solid[0].x1=110;w.solid[0].y0=-400;w.solid[0].y1=-10;w.solid[0].top=120;
    w.solid[1].x0=90;w.solid[1].x1=110;w.solid[1].y0=10;w.solid[1].y1=400;w.solid[1].top=120;w.solids=2;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("rock field, a narrow passage",st);
    assert(st==AW_LR_FOUND);
    for(k=0;k<s.points;k++)assert(fabs(s.route[k][1])<=10);
    route_walkable();
}
/* 9. a U of rocks open away from the goal, the player inside it: first away from the goal */
static void u_shape(void){
    float a[3]={0,0,HZ},g[3]={150,0,HZ},from_goal;int st,k,away=0;
    world_clear();
    w.solid[0].x0=30;w.solid[0].x1=45;w.solid[0].y0=-60;w.solid[0].y1=60;w.solid[0].top=120;      /* its bottom */
    w.solid[1].x0=-90;w.solid[1].x1=45;w.solid[1].y0=45;w.solid[1].y1=60;w.solid[1].top=120;      /* its arms */
    w.solid[2].x0=-90;w.solid[2].x1=45;w.solid[2].y0=-60;w.solid[2].y1=-45;w.solid[2].top=120;w.solids=3;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("U of rocks, away from the goal first",st);
    assert(st==AW_LR_FOUND);
    from_goal=150;
    for(k=1;k<s.points;k++)if(sqrt((s.route[k][0]-g[0])*(s.route[k][0]-g[0])+(s.route[k][1]-g[1])*
                                   (s.route[k][1]-g[1]))>from_goal+40)away=1;
    assert(away);
    route_walkable();
}
/* 10. a fence corner: a long fence across the way and along it, the way round 300 units off the line */
static void fence_corner(void){
    float a[3]={0,0,HZ},g[3]={120,0,HZ};int st;
    world_clear();
    w.solid[0].x0=60;w.solid[0].x1=64;w.solid[0].y0=-300;w.solid[0].y1=250;w.solid[0].top=60;     /* across */
    w.solid[1].x0=-300;w.solid[1].x1=64;w.solid[1].y0=-304;w.solid[1].y1=-300;w.solid[1].top=60;  /* along, south */
    w.solids=2;
    st=plan(a,g,1,8,AW_LR_SIZE2,NULL,0);said("fence corner, a long way round",st);
    assert(st==AW_LR_FOUND && route_max_dist_from(a)>240 && route_side(0,61,63)==1);
    route_walkable();
}
/* 12. a dead end: the goal walled in; no way at any size, named by what closed it */
static void dead_end(void){
    float a[3]={0,0,HZ},g[3]={100,0,HZ};int st,k;
    world_clear();
    w.solid[0].x0=70;w.solid[0].x1=75;w.solid[0].y0=-40;w.solid[0].y1=40;w.solid[0].top=200;
    w.solid[1].x0=125;w.solid[1].x1=130;w.solid[1].y0=-40;w.solid[1].y1=40;w.solid[1].top=200;
    w.solid[2].x0=70;w.solid[2].x1=130;w.solid[2].y0=35;w.solid[2].y1=40;w.solid[2].top=200;
    w.solid[3].x0=70;w.solid[3].x1=130;w.solid[3].y0=-40;w.solid[3].y1=-35;w.solid[3].top=200;w.solids=4;
    for(k=0;k<AW_LR_SIZES;k++){
        st=plan(a,g,1,8,AW_LocalSize(k),NULL,0);
        said(k==0?"dead end (48 by 8)":k==1?"dead end (72 by 8)":"dead end (64 by 16)",st);
        /* the goal is walled in: never found; the best end no nearer than the wall (a partial plan to the wall at
         * most: the plan after it, from there, gets no nearer) */
        assert(st!=AW_LR_FOUND && s.closed[AW_LR_SOLID]>0 && s.blocker_n>0);
    }
    {
        float b[3]={60,0,HZ};
        st=plan(b,g,1,8,AW_LR_SIZE0,NULL,0);said("dead end, from the wall",st);
        assert(st==AW_LR_NONE);
    }
}
/* 17. a point refused from one neighbour (a step too high) and reached from another at its height (the ramp): never
 *     closed by the first refusal (aw_npcpath.c's flood marks it seen first and never tries it again) */
static void refused_then_reached(void){
    float a[3]={0,0,HZ},g[3]={120,0,30+HZ};int st;
    world_clear();w.ground=G_TERRACE;w.ter_x=60;w.ter_h=30;w.ramp_y0=60;w.ramp_y1=100;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("refused from below, reached by the ramp",st);
    assert(st==AW_LR_FOUND && s.closed[AW_LR_RISE]+s.closed[AW_LR_SOLID]>0 && route_side(0,58,62)==1);
    route_walkable();
}
/* 18. the goal on a shelf 64 above, within the reach (30) of the ground beside it on the level: not there until the
 *     shelf is walked onto by its stairs (the arrival counts the height) */
static void another_floor(void){
    float a[3]={0,-100,HZ},g[3]={20,-30,64+HZ};int st,i;
    assert(!AW_LocalLevelOk(64,0) && !AW_LocalLevelOk(64,30));
    assert(AW_LocalLevelOk(16,0) && !AW_LocalLevelOk(20,0) && AW_LocalLevelOk(-25,10) && !AW_LocalLevelOk(30,10));
    world_clear();
    w.solid[0].x0=12;w.solid[0].x1=80;w.solid[0].y0=-40;w.solid[0].y1=40;w.solid[0].top=64;w.solid[0].stand=1;
    w.solids=1;
    /* its stairs from the west: 15 steps of 4 up, 8 wide */
    for(i=0;i<15;i++){
        solid_t *r=&w.solid[w.solids++];
        r->x0=12-8*(float)(15-i);r->x1=r->x0+8;r->y0=-40;r->y1=40;r->top=4*(float)(i+1);r->stand=1;
    }
    st=plan(a,g,1,30,AW_LR_SIZE1,NULL,0);said("goal on another floor",st);
    assert(st==AW_LR_FOUND && s.route[s.points-1][2]>60);
}
/* 16. open ground far beyond the lattice: partial, most of the way across; 19. no collision loaded past x 120: the
 *     plan stops at it, named */
static void far_and_unloaded(void){
    float a[3]={0,0,HZ},g[3]={2000,300,HZ};int st;
    world_clear();
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("open ground, goal past the lattice",st);
    /* part of the way (the next plan from its end), most of the lattice nearer, the rest left by estimate */
    assert(st==AW_LR_PARTIAL && s.left>1800 && s.start_left-sqrt((s.route[s.points-1][0]-g[0])*(s.route[s.points-1][0]-g[0])+
                                               (s.route[s.points-1][1]-g[1])*(s.route[s.points-1][1]-g[1]))>=150);
    world_clear();w.unloaded=1;w.unloaded_x=120;
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("collision not loaded past 120",st);
    assert(st==AW_LR_PARTIAL && s.closed[AW_LR_UNLOADED]>0 && s.route[s.points-1][0]<=120 &&
           s.route[s.points-1][0]>=100);   /* up to the loaded ground's edge */
    world_clear();w.water=1;w.water_x0=60;w.water_x1=100;w.water_y1=150;
    w.solid[0].x0=55;w.solid[0].x1=105;w.solid[0].y0=-400;w.solid[0].y1=-30;w.solid[0].top=100;w.solids=1;
    g[0]=200;g[1]=0;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("deep water across, a way round",st);
    assert(st==AW_LR_FOUND && s.closed[AW_LR_WATER]>0 && route_side(0,75,85)==1);
    route_walkable();
}
/* 20 and 13. a failed approach is not walked again (that heading from there), another side of the same place stays
 *     open; a person's expires */
static void failed_approach(void){
    float a[3]={0,0,HZ},g[3]={168,0,HZ},first[3],dir[2]={1,0},at[3]={8,0,HZ},b[3]={16,0,HZ},c[3]={8,8,HZ};
    aw_lr_fails_t f;int st,k,same=1;
    world_clear();
    /* two gaps in a wall at x 90..110: y -60..-40 and y 40..60 */
    w.solid[0].x0=90;w.solid[0].x1=110;w.solid[0].y0=-400;w.solid[0].y1=-60;w.solid[0].top=120;
    w.solid[1].x0=90;w.solid[1].x1=110;w.solid[1].y0=-40;w.solid[1].y1=40;w.solid[1].top=120;
    w.solid[2].x0=90;w.solid[2].x1=110;w.solid[2].y0=60;w.solid[2].y1=400;w.solid[2].top=120;w.solids=3;
    AW_LocalFailsClear(&f);
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);said("two gaps",st);
    assert(st==AW_LR_FOUND);
    first[1]=route_side(0,95,105)>0?50:-50;first[0]=86;first[2]=HZ;
    /* the stall at that gap's mouth, facing through it: the next plan takes the other gap */
    AW_LocalFailAdd(&f,first,dir,0,0);
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);said("the same, one gap failed before",st);
    assert(st==AW_LR_FOUND && s.closed[AW_LR_FAILED]>0);
    assert(route_side(0,95,105)==(first[1]>0?-1:1));
    for(k=0;k<s.points;k++)if(fabs(s.route[k][1]-first[1])<=8 && s.route[k][0]>80)same=0;
    assert(same);
    /* by heading: the same place, another way, is open */
    AW_LocalFailsClear(&f);
    AW_LocalFailAdd(&f,at,dir,0,0);
    assert(AW_LocalFailHit(&f,at,b,0) && !AW_LocalFailHit(&f,at,c,0));
    /* a person's: gone after AW_LR_BEING_SECONDS */
    AW_LocalFailsClear(&f);
    AW_LocalFailAdd(&f,at,dir,1,100.0);
    assert(AW_LocalFailHit(&f,at,b,100.0+AW_LR_BEING_SECONDS-0.5) && !AW_LocalFailHit(&f,at,b,100.0+AW_LR_BEING_SECONDS));
    /* the estimate left counts it on the line, not off it */
    AW_LocalFailsClear(&f);
    AW_LocalFailAdd(&f,at,dir,0,0);
    assert(AW_LocalFailsOnLine(&f,a,g,0)==1);
    {float off[3]={0,100,HZ},g2[3]={200,100,HZ};assert(AW_LocalFailsOnLine(&f,off,g2,0)==0);}
    /* the table keeps the newest AW_LR_FAILS */
    for(k=0;k<AW_LR_FAILS+3;k++){float p[3]={(float)k*100,500,HZ};AW_LocalFailAdd(&f,p,dir,0,0);}
    assert(!AW_LocalFailHit(&f,at,b,0));
}
/* the grid against the checked way: over the whole journey left, never against a bare line (leg 5 of the main quest's
 * walk to Balmora, the dev11 path grid: the line 5690, the grid 3465 + 167 + 3646) */
static void grid_or_local(void){
    assert(!AW_LocalPreferGrid(5800,0,3465+167+3646));          /* the checked way open all the way: it */
    assert(!AW_LocalPreferGrid(400,5400,3465+167+3646));        /* a first plan checked, the rest estimated: it */
    assert(AW_LocalPreferGrid(2400,5400+AW_LR_FAIL_COST,7278)); /* a long detour checked: the grid */
}
/* following a route: along it, round its corners, off it, at its end */
static void follow(void){
    float r[4][3]={{0,0,0},{100,0,0},{100,100,0},{0,100,0}},at[3],to[3],along,off;int seg=0,st;
    at[0]=50;at[1]=2;at[2]=0;
    st=AW_LocalFollow((const float (*)[3])r,4,at,&seg,AW_LR_LOOK,8,to,&along,&off);
    assert(st==AW_LR_FOLLOW_GOING && seg==0 && fabs(along-50)<0.01f && fabs(off-2)<0.01f && fabs(to[0]-62)<0.01f);
    at[0]=96;at[1]=0;
    st=AW_LocalFollow((const float (*)[3])r,4,at,&seg,AW_LR_LOOK,8,to,&along,&off);
    assert(seg==1 && fabs(to[0]-100)<0.01f && fabs(to[1]-12)<0.01f);   /* round the corner */
    at[0]=100;at[1]=150;   /* past the second corner on the level: on the third stretch */
    st=AW_LocalFollow((const float (*)[3])r,4,at,&seg,AW_LR_LOOK,8,to,&along,&off);
    assert(seg==2 && off>40);
    at[0]=4;at[1]=100;
    st=AW_LocalFollow((const float (*)[3])r,4,at,&seg,AW_LR_LOOK,8,to,&along,&off);
    assert(st==AW_LR_FOLLOW_END);
}
/* the side check (aw_pathfind.c AW_PathfindSideOpen): the box walked AW_PF_SIDE_LOOK (32) to the side across a
 * hillside follows the ground up and down it; a level sweep of the box meets the hillside itself (both sides read
 * shut on a slope: the stall at leg 5 of the main quest's first rung); a slope too steep, a post and a drop shut it */
static void side_walk(void){
    float a[3]={0,0,0},north[2]={0,1},south[2]={0,-1},end[3],lo[3],hi[3];int bl,kind;long traces=0;
    world_clear();w.ground=G_SLOPE;w.slope=0.6f;   /* rising along x: the side is across it */
    {
        /* across a slope the box goes level: open both ways; along it, up and down the slope */
        float east[2]={1,0},west[2]={-1,0};
        a[2]=ground_under(a[0],a[1])+HZ;
        assert(AW_LocalWalk(&io,a,north,32,AW_LR_STEP,end,&bl,&traces)==AW_LR_OPEN && fabs(end[1]-32)<0.01f);
        assert(AW_LocalWalk(&io,a,east,32,AW_LR_STEP,end,&bl,&traces)==AW_LR_OPEN && end[2]>a[2]+15);
        assert(AW_LocalWalk(&io,a,west,32,AW_LR_STEP,end,&bl,&traces)==AW_LR_OPEN && end[2]<a[2]-15);
        /* the level sweep the side check made before: the box moved 32 east level meets the slope */
        memcpy(lo,a,sizeof(lo));memcpy(hi,a,sizeof(hi));hi[0]+=32;
        assert(!sweep_probe(NULL,lo,hi,&bl));
    }
    world_clear();w.ground=G_SLOPE;w.slope=1.3f;   /* steeper than walkable */
    a[2]=ground_under(a[0],a[1])+HZ;
    {float east[2]={1,0};kind=AW_LocalWalk(&io,a,east,32,AW_LR_STEP,end,&bl,&traces);
     assert(kind!=AW_LR_OPEN && fabs(end[0]-a[0])<0.01f);}   /* the first step refused: no floor within reach of it */
    world_clear();
    a[2]=HZ;
    w.post[0].x=0;w.post[0].y=24;w.post[0].r=4;w.post[0].top=200;w.posts=1;
    assert(AW_LocalWalk(&io,a,north,32,AW_LR_STEP,end,&bl,&traces)==AW_LR_SOLID && end[1]<24);
    assert(AW_LocalWalk(&io,a,south,32,AW_LR_STEP,end,&bl,&traces)==AW_LR_OPEN);
    printf("aga_localroute_test: %-34s %ld probes for the six side walks\n","the side check on a hillside",traces);
}
int main(void){
    setvbuf(stdout,NULL,_IONBF,0);   /* every line out before a failed check stops it */
    printf("aga_localroute_test: lattice %d/%d/%d points a side, %.0f/%.0f/%.0f apart, %lu/%lu/%lu bytes here (a long "
           "of %d bytes); %d probes a frame, %d a plan\n",AW_LR_SIZE0,AW_LR_SIZE1,AW_LR_SIZE2,AW_LocalSpacing(0),
           AW_LocalSpacing(1),AW_LocalSpacing(2),AW_LocalSearchBytes(AW_LR_SIZE0),AW_LocalSearchBytes(AW_LR_SIZE1),
           AW_LocalSearchBytes(AW_LR_SIZE2),(int)sizeof(long),AW_LR_FRAME_TRACES,AW_LR_PLAN_TRACES);
    assert(strcmp(AW_LocalKindName(AW_LR_STEEP),"steep")==0);
    open_ground();
    too_steep();
    tree_on_hillside();
    roped_post();
    rocks();
    u_shape();
    fence_corner();
    dead_end();
    refused_then_reached();
    another_floor();
    far_and_unloaded();
    failed_approach();
    grid_or_local();
    follow();
    side_walk();
    puts("aga_localroute_test: ok");
    return 0;
}
