/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_localroute.c alone (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): the local route search on made-up ground, answered by the
 * probes as the engine's box traces answer them (the player's standing box, 14.64 x 14.24 x 33.25 map units, dropped
 * onto the ground or swept across it). The ground: a height field (flat, a walkable slope up and down, a slope too
 * steep, a terrace) with obstacles standing on it: upright posts and trunks (round), rocks and walls (boxes; a rock may
 * be stood on), a rope between two posts at chest height, water, ground with no collision loaded, low beams over the
 * floor, and an upper floor over a lower one with a hole through it (the drops, GOTO-NO-DROP-TO-LOWER-FLOOR-76). Every case is
 * judged on the route the search hands back: found, the way it goes (round the side that is open, away from the goal
 * first, through the gap), that every stretch of it is walkable by the same probes, the probes a frame and a plan, and
 * the dead end named by what closed it. Prints the probes, points expanded and time of each plan (the cost rows of
 * docs/performance/DEBUG_COST.md come from it). A pocket the walk cannot leave forward, backed out of along the
 * player's own trail (WALK-WEDGED-BALMORA-CAIUS-77). And one real ground: the land and rocks east of Seyda Neen as a build's
 * collision stands on them (aga_localroute_seyda.h), walked plan after plan round the big rock on the land. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "aw_localroute.h"
#include "aga_localroute_seyda.h"

#define HX 7.32f
#define HY 7.12f
#define HZ 16.625f

/* ---- the made-up ground ---- */
enum {G_FLAT,G_SLOPE,G_RIDGE,G_TERRACE,G_SHELF,G_LIP,G_WEDGE,G_SLIDE};
typedef struct {int kind;float x0,y0,x1,y1,top;int stand;float bottom;} solid_t;   /* a box: a rock, a wall (stand: its
    top a floor); from far below, or from BOTTOM up when that is above 0 (an upper floor over a lower one) */
typedef struct {float x,y,r,top;} post_t;                              /* a post or trunk, from the ground up */
typedef struct {float a[2],b[2],z;} rope_t;                            /* a rope at height z between two points */
static struct {
    int ground;float slope;            /* G_SLOPE: rise per unit along +x (negative: down) */
    float ridge_x0,ridge_x1,ridge_gap_y0,ridge_gap_y1,ridge_rise;   /* G_RIDGE: a steep band with a walkable ramp */
    float ter_x,ter_h,ramp_y0,ramp_y1;                              /* G_TERRACE: a step up at x, a ramp at y0..y1 */
    float lip_x,lip_h,lip_slope;      /* G_LIP: a floor climbing LIP_SLOPE a unit to a lip of LIP_H at x, a ramp at y0..y1 */
    float wedge_box[4],wedge_n[2][2]; /* G_WEDGE: two banks meeting at 0 0 within the box X0 Y0 X1 Y1, their feet's
                                       * inward normals */
    float sl_x0,sl_x1,sl_top,sl_grad,sl_low;   /* G_SLIDE: a floor SL_TOP high, a slope too steep from x0 to x1, SL_LOW */
    solid_t solid[16];int solids;
    post_t post[16];int posts;
    rope_t rope[4];int ropes;
    float water_x0,water_x1,water_y1;int water;   /* deep water for x in x0..x1, y under y1 */
    float sea_z;int sea;              /* ROUTE-WALK-SWIM-POINT-NO-WAY-77: a sea, its surface at SEA_Z over all the ground */
    float sea_bottom;int sea_layer;   /* SEA_LAYER: the sea's water only from SEA_BOTTOM up (a layer over a dry gap) */
    float unloaded_x;int unloaded;
    long floors,sweeps,drops;         /* DROPS: the floor probes that found no floor in range (their outputs untouched) */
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
    case G_LIP:
        /* LOCALROUTE-LIP-BETWEEN-POINTS-76: up LIP_SLOPE a unit along +x to a lip of LIP_H at x = LIP_X, level over it;
         * for y in RAMP the lip is a ramp up to its top instead, 0.5 rise per unit */
        {
            float top=w.lip_slope*w.lip_x+w.lip_h,h=w.lip_slope*x;
            if(x>=w.lip_x)return top;
            if(y>=w.ramp_y0 && y<=w.ramp_y1 && top-(w.lip_x-x)*0.5f>h)return top-(w.lip_x-x)*0.5f;
            return h;
        }
    case G_WEDGE:
        /* WALK-WEDGED-BALMORA-CAIUS-77: the floor between two banks that meet at 0 0 (both feet's inner sides), each
         * bank rising 2 a unit (63 degrees, too steep) from its foot; outside the box WEDGE_BOX the land, flat */
        {
            float in0=w.wedge_n[0][0]*x+w.wedge_n[0][1]*y,in1=w.wedge_n[1][0]*x+w.wedge_n[1][1]*y,out;
            if(x<w.wedge_box[0] || y<w.wedge_box[1] || x>w.wedge_box[2] || y>w.wedge_box[3])return 0;
            out=in0<in1?-in0:-in1;
            return out>0?out*2.0f:0;
        }
    case G_SLIDE:
        /* GOTO-WAYPOINT-BELOW-NO-DROP-77: a floor SL_TOP high for x under SL_X0, down SL_GRAD a unit along +x (steeper
         * than walkable) to SL_X1, then SL_LOW for good: the slope's own foot, or a cliff under its end */
        if(x<w.sl_x0)return w.sl_top;
        if(x<w.sl_x1)return w.sl_top-(x-w.sl_x0)*w.sl_grad;
        return w.sl_low;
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
    return x+HX>s->x0 && x-HX<s->x1 && y+HY>s->y0 && y-HY<s->y1 && zlo<s->top && zhi>(s->bottom>0?s->bottom:-1000);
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
    for(i=0;i<w.solids;i++){   /* a rock's top it may stand on (an upper floor's only from above it: the box under it
                                * falls to the floor below) */
        const solid_t *s=&w.solid[i];
        if(s->stand && x+HX>s->x0 && x-HX<s->x1 && y+HY>s->y0 && y-HY<s->y1 && s->top+HZ>rest &&
           !(s->bottom>0 && top<s->top+HZ-0.01f))rest=s->top+HZ;
    }
    if(rest<bottom){w.drops++;return AW_LR_DROP;}   /* *Z and *NZ untouched, as the engine's lr_floor leaves them */
    if(rest>top)return AW_LR_SOLID;
    /* the box falls past every post's top and the ropes too (a fall that meets one is blocked: none are low here) */
    *z=rest;
    *nz=rest>ground+0.01f?1.0f:ground_nz;   /* a rock's top is level */
    if(w.water && x>w.water_x0 && x<w.water_x1 && y<w.water_y1)return AW_LR_WATER;
    /* the box's middle under the sea's surface (and in its layer) */
    if(w.sea && rest<w.sea_z && !(w.sea_layer && rest<w.sea_bottom))return AW_LR_WATER;
    return AW_LR_OPEN;
}
/* the sea's water at X Y Z (under its surface, over the ground, in its layer, outside every solid) */
static int water_probe(void *context,float x,float y,float z){
    int i;
    (void)context;
    if(!w.sea || !(z<w.sea_z) || z<terrain(x,y) || (w.sea_layer && z<w.sea_bottom))return 0;
    for(i=0;i<w.solids;i++){
        const solid_t *o=&w.solid[i];
        if(x>o->x0 && x<o->x1 && y>o->y0 && y<o->y1 && z<o->top && z>(o->bottom>0?o->bottom:-1000))return 0;
    }
    return 1;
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
static const aw_lr_io_t io={NULL,floor_probe,sweep_probe,water_probe};
static const aw_lr_io_t *plan_io=&io;   /* the ground the plans are made on (the real ground of seyda_rock) */

/* ---- a plan run as the engine runs it: AW_LR_FRAME_TRACES a call ---- */
static aw_lr_search_t s;
static int calls;
static double plan_ms;
static float drop_most,drop_lo,drop_hi;   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the plans' drops (DROP_MOST 0: none) */
static int swim_on;static float swim_surface;   /* ROUTE-WALK-SWIM-POINT-NO-WAY-77: the plans swim (SWIMS) */
static float corr_a[2],corr_b[2],corr_half;     /* ROUTE-WALK-DETOUR-LEAVES-LINE-77: their corridor (0: none) */
static long most_over;   /* the most probes a frame ran past its budget, over every plan (printed at the end) */
static void *plan_block;  /* the last plan's lattice */
static int plan(const float start[3],const float goal[3],int level,float reach,int size,const aw_lr_fails_t *fails,
                double now){
    void *block=malloc(AW_LocalSearchBytes(size));int st;long before;clock_t t0=clock();
    float step=AW_LocalSpacing(size==AW_LR_SIZE0?0:size==AW_LR_SIZE1?1:2);   /* the lattice of that size */
    assert(block);
    AW_LocalSearchBegin(&s,block,size,step,start,goal,level,reach,plan_io,fails,now);
    if(drop_most>0)AW_LocalSearchDrops(&s,drop_most,AW_LR_FALL_LOOK,drop_lo,drop_hi);
    if(swim_on)assert(AW_LocalSearchSwim(&s,swim_surface));
    if(corr_half>0)AW_LocalSearchCorridor(&s,corr_a,corr_b,corr_half);
    calls=0;
    do{
        before=s.traces;
        st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES);
        /* the frame's budget: the last step judged in it runs past by its own probes at most (aw_localroute.h THE
         * BUDGET: up to v0.0.76-dev3 "by two", while a step's floor alone could take three) */
        assert(s.traces-before<=AW_LR_FRAME_TRACES-1+AW_LR_STEP_PROBES);
        if(s.traces-before-AW_LR_FRAME_TRACES>most_over)most_over=s.traces-before-AW_LR_FRAME_TRACES;
        calls++;
    }while(st==AW_LR_RUNNING);
    /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: within the plan's own limit (the lattice's: aw_localroute.h THE BUDGET), its
     * frames counted as the engine's line counts them */
    assert(s.limit==AW_LocalPlanTraces(size,step));
    assert(s.traces-s.ck_traces<=s.limit-1+AW_LR_STEP_PROBES);   /* LEDGES: the route's own look has its own limit */
    assert(s.ck_traces<=AW_LR_LEDGE_TRACES-1+AW_LR_LEDGE_PROBES);
    assert(s.frames==calls);
    assert(!s.spent || s.traces>=s.limit);
    plan_ms=(double)(clock()-t0)*1000.0/CLOCKS_PER_SEC;
    free(plan_block);plan_block=block;   /* kept until the next plan: S's points, flags and heights read after it */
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
 * between within a step, under a low ceiling as high as it lets the box rise) meets nothing, and no floor on it is
 * steeper than walkable; the stretch SKIP (a drop: -1 none) is not walked */
static void stretch_walkable(int k);
static void route_walkable_but(int skip){
    int k;
    for(k=0;k+1<s.points;k++)if(k!=skip)stretch_walkable(k);
}
static void stretch_walkable(int k){
    {
        const float *a=s.route[k],*b=s.route[k+1];
        float d=(float)sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])),last=a[2];
        int n=(int)ceil(d/0.5f),i;
        if(n<1)n=1;
        for(i=0;i<=n;i++){
            float t=(float)i/n,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,z,nz;int bl;
            int st=plan_io->floor(plan_io->context,x,y,last+AW_LR_STEP_HEIGHT+1,last-AW_LR_STEP_HEIGHT-1,&z,&nz,&bl);
            if(st==AW_LR_SOLID)st=plan_io->floor(plan_io->context,x,y,last+1,last-AW_LR_STEP_HEIGHT-1,&z,&nz,&bl);
            if(st==AW_LR_SOLID)st=plan_io->floor(plan_io->context,x,y,last+0.25f,last-AW_LR_STEP_HEIGHT-1,&z,&nz,&bl);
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
static void route_walkable(void){route_walkable_but(-1);}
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
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77. 30. r010's shape: the goal 32 east of the player on a platform's top 168 over the
 *     ground (Balmora's strider port, map balmora, Exterior, cell -3,-3: the player at local -257 -1467 120 on the
 *     ground, the drawn point's X Y on the port's top at local z 288, its height in the file the ground's under it and
 *     the walk following X and Y: goal level 0, reach 16), its side a wall too high to step, the only way up a ramp at
 *     0.5 a unit whose foot lies 320 west and 280 north: about 1040 units of way for 32 on the level. The quick plan on
 *     the 48 by 8 lattice spends its probes round the player, far from its edge, and the 72 by 8 one expands the same
 *     points again (the same counts: AW_LocalNextLattice skips it); the widest, with the probes to search all of it,
 *     finds the way up the ramp. Up to v0.0.77-dev2 all three stopped at 3000 probes and said no way */
static void walkway_ramp(void){
    float a[3]={0,0,HZ},g[3]={32,0,168+HZ},*e;int st,k,up=0;long traces0,expanded0;
    world_clear();w.ground=G_TERRACE;w.ter_x=16;w.ter_h=168;w.ramp_y0=260;w.ramp_y1=300;
    st=plan(a,g,0,16,AW_LR_SIZE0,NULL,0);said("walkway ramp (48 by 8)",st);
    assert(st==AW_LR_NONE && s.spent && !s.edge && s.goal_inside && s.limit==AW_LR_PLAN_TRACES);
    assert(AW_LocalNextLattice(0,&s)==2);
    traces0=s.traces;expanded0=s.expanded;
    st=plan(a,g,0,16,AW_LR_SIZE1,NULL,0);said("walkway ramp (72 by 8, the same again)",st);
    assert(st==AW_LR_NONE && s.spent && s.traces==traces0 && s.expanded==expanded0);
    st=plan(a,g,0,16,AW_LR_SIZE2,NULL,0);said("walkway ramp (64 by 16)",st);
    assert(st==AW_LR_FOUND && !s.spent && s.limit==(long)AW_LR_SIZE2*AW_LR_SIZE2*AW_LR_POINT_TRACES);
    for(k=0;k<s.points;k++)if(s.route[k][1]>=AW_LR_STEP_WIDE*15 && s.route[k][2]>HZ+40)up=1;   /* by the ramp */
    e=s.route[s.points-1];
    assert(up && s.length>900);
    assert(fabs(e[2]-(168+HZ))<1 && sqrt((e[0]-g[0])*(e[0]-g[0])+(e[1]-g[1])*(e[1]-g[1]))<=16);   /* on its top */
    route_walkable();
    assert(AW_LocalNextLattice(2,&s)==-1 && AW_LocalNextLattice(1,&s)==2);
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
/* LOCALROUTE-LIP-BETWEEN-POINTS-76. 23. a lip across the way at the top of a gentle slope, the Hall of Centrifuge's
 *     shape (Arkngthand, map ri0affe0bf72: the ramp ex_dwrv_wall40, reference 468521, up onto the bridge 468519): the
 *     floor climbing 0.1 a unit to the lip at x 67.5, level over it, a ramp round it at y 60 to 100. The box's rest
 *     jumps where its front reaches the lip, at x 60.18, between the lattice's points at x 56 and 64 (and 48 and 64 on
 *     the widest), which lie 8.92 to 9.74 apart: more than a step, within the walkable slope over a diagonal step's run
 *     (11.86) and over the widest lattice's (16.8). A lip of 8.52 (the ramp's top as built at local x -256) is more than
 *     the step move climbs: with the ramp the route goes round by it, every stretch of it walkable (the box coming off
 *     the ramp's side onto the floor before the lip is a dip the walk does not climb out of); without it there is no
 *     way over, the route ends before the lip; up to v0.0.76-dev3 rule 2 took a diagonal step over it whole and the
 *     route crossed it. One of 8.4, just under the step height, is climbed: without the ramp the route goes over it on
 *     both lattices, rule 4 probing its straight steps (their ends 8.8 apart, the slope's climb with the lip's; on the
 *     72 by 8 lattice past rule 2's step height, found by rule 1's wider range: LOCALROUTE-SLOPE-THEN-LIP-76; up to
 *     v0.0.76-dev3 rule 2 refused those there and with them every diagonal over it, judge's corner check: no way) */
static void lip_world_on(float lip,int ramp,float slope){
    world_clear();w.ground=G_LIP;w.lip_x=67.5f;w.lip_h=lip;w.lip_slope=slope;
    w.ramp_y0=ramp?60.f:1e9f;w.ramp_y1=ramp?100.f:-1e9f;
}
static void lip_world(float lip,int ramp){lip_world_on(lip,ramp,0.1f);}
static void lip_between_points(void){
    float a[3]={0,0,0},g[3]={120,0,0};int st,k,i;
    for(k=0;k<2;k++){
        int size=k?AW_LR_SIZE2:AW_LR_SIZE1;
        lip_world(8.52f,1);
        a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
        st=plan(a,g,1,8,size,NULL,0);
        said(k?"a lip of 8.52 (64 by 16): round by the ramp":"a lip of 8.52 (72 by 8): round by the ramp",st);
        assert(st==AW_LR_FOUND && s.closed[AW_LR_RISE]>0);
        assert(route_side(30,58,70)==1);   /* over the lip's line by the ramp, north of y 30 */
        route_walkable();
        lip_world(8.52f,0);
        st=plan(a,g,1,8,size,NULL,0);said(k?"a lip of 8.52 (64 by 16): no way":"a lip of 8.52 (72 by 8): no way",st);
        assert(st!=AW_LR_FOUND && s.closed[AW_LR_RISE]>0);
        for(i=0;i<s.points;i++)assert(s.route[i][0]<w.lip_x-HX);   /* never over the lip */
        route_walkable();
        lip_world(8.4f,0);
        a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
        st=plan(a,g,1,8,size,NULL,0);said(k?"a lip of 8.4 (64 by 16): over it":"a lip of 8.4 (72 by 8): over it",st);
        assert(st==AW_LR_FOUND && s.route[s.points-1][0]>w.lip_x);
        route_walkable();
    }
    /* one step on its own (AW_LocalStep, the side check's): across the 8.52 lip refused as a rise, the 8.4 one open */
    {
        float from[3]={56,0,0},to[3];int bl;long traces=0;
        lip_world(8.52f,0);from[2]=ground_under(from[0],from[1])+HZ;
        assert(AW_LocalStep(&io,from,64,8,to,&bl,&traces)==AW_LR_RISE);
        lip_world(8.4f,0);from[2]=ground_under(from[0],from[1])+HZ;
        assert(AW_LocalStep(&io,from,64,8,to,&bl,&traces)==AW_LR_OPEN && fabs(to[2]-from[2])>AW_LR_STEP_HEIGHT);
        printf("aga_localroute_test: %-34s %ld probes for the two steps across it\n","a lip on its own",traces);
    }
}
/* 17b. LOCALROUTE-SLOPE-THEN-LIP-76: a walkable slope, 0.8 a unit (39 degrees), up to a lip of 8 (the Hall of
 *      Centrifuge's ramp onto the bridge: 0.65 a unit up to a lip of 8.0 to 8.5 on its west side). A straight step
 *      across it climbs the slope's part and the lip, 11.3, past rule 2's step height (the lattices 8 apart; their
 *      diagonals over it are refused with it by the corner check): found by rule 1's wider range and taken as the walk
 *      takes it (rule 4); up to v0.0.76-dev3 no way on either lattice 8 apart. A lip of 8.52 there still refused. A band
 *      too steep to walk (10 up over 6, 59 degrees) between two floors, its steps' ends no further apart than the
 *      slope's ones: refused (rule 4's middles on it, steep), never opened by the wider range; a slope too steep
 *      (1.3 a unit, 52 degrees), its floor itself steep */
static void slope_then_lip(void){
    float a[3]={0,0,0},g[3]={120,0,0},from[3],to[3];int st,k,i,bl;long traces=0;
    for(k=0;k<2;k++){
        int size=k?AW_LR_SIZE1:AW_LR_SIZE0;
        lip_world_on(8.0f,0,0.8f);
        a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
        st=plan(a,g,1,8,size,NULL,0);
        said(k?"a slope onto a lip of 8 (72 by 8)":"a slope onto a lip of 8 (48 by 8)",st);
        assert(st==AW_LR_FOUND && s.route[s.points-1][0]>w.lip_x);
        route_walkable();
        lip_world_on(8.52f,0,0.8f);
        a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
        st=plan(a,g,1,8,size,NULL,0);
        said(k?"a slope onto a lip of 8.52 (72 by 8)":"a slope onto a lip of 8.52 (48 by 8)",st);
        assert(st!=AW_LR_FOUND && s.closed[AW_LR_RISE]>0);
        for(i=0;i<s.points;i++)assert(s.route[i][0]<w.lip_x-HX);   /* never over the lip */
    }
    /* one step across it on its own (AW_LocalStep): open, its ends past the step height and the slope's rise */
    lip_world_on(8.0f,0,0.8f);from[0]=56;from[1]=0;from[2]=ground_under(56,0)+HZ;
    assert(AW_LocalStep(&io,from,64,0,to,&bl,&traces)==AW_LR_OPEN && to[2]-from[2]>8*AW_LR_SLOPE_RISE &&
           to[2]-from[2]>AW_LR_STEP_HEIGHT);
    lip_world_on(8.52f,0,0.8f);from[2]=ground_under(56,0)+HZ;
    assert(AW_LocalStep(&io,from,64,0,to,&bl,&traces)==AW_LR_RISE);
    /* the steep band, no ramp through it */
    world_clear();w.ground=G_RIDGE;w.ridge_x0=60;w.ridge_x1=66;w.ridge_rise=10;w.ridge_gap_y0=1e9f;w.ridge_gap_y1=-1e9f;
    a[2]=ground_under(a[0],a[1])+HZ;g[2]=ground_under(g[0],g[1])+HZ;
    st=plan(a,g,1,8,AW_LR_SIZE1,NULL,0);said("a steep band (59 degrees, 10 high)",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_STEEP]>0);
    for(i=0;i<s.points;i++)assert(s.route[i][0]<w.ridge_x0);
    from[0]=52;from[1]=0;from[2]=ground_under(52,0)+HZ;
    assert(AW_LocalStep(&io,from,60,0,to,&bl,&traces)==AW_LR_STEEP);
    /* the slope too steep: its floor itself */
    world_clear();w.ground=G_SLOPE;w.slope=1.3f;
    from[0]=0;from[1]=0;from[2]=ground_under(0,0)+HZ;
    assert(AW_LocalStep(&io,from,8,0,to,&bl,&traces)==AW_LR_STEEP);
    printf("aga_localroute_test: %-34s %ld probes for the five steps on their own\n","a slope then a lip",traces);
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
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: one doorway only. A stop in it closes it to the walk that met it and to the later
     * ones; a later walk that finds no way forgets the earlier walk's stops, and only those */
    w.solid[1].y0=-400;   /* the gap at y 40..60 is left */
    {float mouth[3]={86,50,HZ},in[3]={94,50,HZ};
    AW_LocalFailsClear(&f);
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);assert(st==AW_LR_FOUND);
    AW_LocalFailAdd(&f,mouth,dir,0,0);
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);said("one doorway, a stop in it",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_FAILED]>0);
    assert(!AW_LocalFailsForget(&f,0) && AW_LocalFailHit(&f,mouth,in,0));   /* this walk's own stop stays */
    AW_LocalFailsAge(&f);                                                   /* the next walk */
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_FAILED]>0);                    /* another way is looked for first */
    AW_LocalFailAdd(&f,at,dir,0,0);
    assert(AW_LocalFailsForget(&f,0)==1 && !AW_LocalFailHit(&f,mouth,in,0) && AW_LocalFailHit(&f,at,b,0));
    assert(!AW_LocalFailsForget(&f,0));                                     /* once */
    /* WALK-STUCK-NEAREST-ROAD-77: put aside by a walk that goes over the roads, an earlier walk's stop is neither looked at nor
     * forgotten; back again it is as old as it was, and one that came meanwhile is this walk's own */
    AW_LocalFailsClear(&f);AW_LocalFailAdd(&f,mouth,dir,0,0);AW_LocalFailsAge(&f);
    assert(AW_LocalFailHit(&f,mouth,in,0));                                 /* an earlier walk's still counts */
    AW_LocalFailsAside(&f,1);
    assert(!AW_LocalFailHit(&f,mouth,in,0) && !AW_LocalFailsForget(&f,0));
    AW_LocalFailAdd(&f,at,dir,0,0);assert(AW_LocalFailHit(&f,at,b,0));
    AW_LocalFailsAside(&f,0);
    assert(AW_LocalFailHit(&f,mouth,in,0) && AW_LocalFailHit(&f,at,b,0));
    assert(AW_LocalFailsForget(&f,0)==1 && !AW_LocalFailHit(&f,mouth,in,0) && AW_LocalFailHit(&f,at,b,0));
    AW_LocalFailsClear(&f);AW_LocalFailAdd(&f,mouth,dir,1,100.0);AW_LocalFailsAge(&f);
    assert(!AW_LocalFailsForget(&f,100.0+AW_LR_BEING_SECONDS));             /* a person's, gone by itself: none to forget */
    st=plan(a,g,1,8,AW_LR_SIZE0,&f,0);said("the same, the earlier walk's stop forgotten",st);assert(st==AW_LR_FOUND);}
    w.solid[1].y0=-40;
    /* the estimate left counts it on the line, not off it */
    AW_LocalFailsClear(&f);
    AW_LocalFailAdd(&f,at,dir,0,0);
    assert(AW_LocalFailsOnLine(&f,a,g,0)==1);
    {float off[3]={0,100,HZ},g2[3]={200,100,HZ};assert(AW_LocalFailsOnLine(&f,off,g2,0)==0);}
    /* the table keeps the newest AW_LR_FAILS */
    for(k=0;k<AW_LR_FAILS+3;k++){float p[3]={(float)k*100,500,HZ};AW_LocalFailAdd(&f,p,dir,0,0);}
    assert(!AW_LocalFailHit(&f,at,b,0));
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76. 21. low beams over the floor, 7 over the box (the Hall of Fyr's upper floor, map
 *     ri7f818982ea: 7 to 18 units of headroom): walked under. Up to v0.0.76-dev2 the floor probe was dropped from a
 *     step over the box only, met them, and closed every step under them as solid (aw_localroute.c floor_at) */
static void beam(float x0,float y0,float x1,float y1,float floor_top,float over){
    solid_t *b=&w.solid[w.solids++];
    b->x0=x0;b->y0=y0;b->x1=x1;b->y1=y1;b->bottom=floor_top+2*HZ+over;b->top=b->bottom+8;
}
static void low_beams(void){
    float a[3]={0,0,HZ},g[3]={120,0,HZ};int st,k;
    world_clear();
    for(k=0;k<3;k++)beam(40+24*(float)k,-400,48+24*(float)k,400,0,7);
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("low beams over the floor, 7 over the box",st);
    assert(st==AW_LR_FOUND && s.closed[AW_LR_SOLID]==0 && s.route[s.points-1][0]>=g[0]-8);
    route_walkable();
}
/* 22. the Hall of Fyr's shape (the main quest's walk from Divayth Fyr's floor to the Onyx Hall's door, reference
 *     370712, its floor 129 lower): an upper floor 17 thick, 129 over the lower one, a hole through it, a low beam over
 *     the way to the hole, the target on the lower floor under the overhang, within the walk's stop (32) on the level
 *     of the place right over it. Without drops (as up to v0.0.76-dev2) the plan ends on the upper floor over the
 *     target; with drops of up to 200 it walks off the hole's edge and lands on the target's floor (the region of
 *     the box heights it is used from: the plan's end), its every other stretch walkable; the plan from where he lands
 *     (no drops) reaches it; with drops of up to 100 the way down is refused, the shallowest drop named */
#define FYR_UP 129.0f
static void slab(float x0,float y0,float x1,float y1){
    solid_t *f=&w.solid[w.solids++];
    f->x0=x0;f->y0=y0;f->x1=x1;f->y1=y1;f->top=FYR_UP;f->bottom=FYR_UP-17;f->stand=1;
}
static void fyr_world(void){
    world_clear();
    slab(-300,40,300,300);slab(-300,-300,-24,40);slab(24,-300,300,40);slab(-24,-300,24,-60);   /* round the hole */
    beam(-300,90,300,98,FYR_UP,7);                                                              /* over the way to it */
}
static void floor_below(void){
    float a[3]={0,150,FYR_UP+HZ},g[3]={-80,-10,HZ},land[3],from[3],to[3];int st,at;
    fyr_world();
    drop_most=0;
    st=plan(a,g,0,32,AW_LR_SIZE0,NULL,0);said("a floor below: no drops (as before)",st);
    /* over the target on the upper floor, never down: up to v0.0.76-dev2 the walk ended there, out of reach */
    assert(st==AW_LR_FOUND && s.route[s.points-1][2]>FYR_UP && s.drop_at<0);
    drop_most=200;drop_lo=HZ-12;drop_hi=HZ+40;
    st=plan(a,g,0,32,AW_LR_SIZE0,NULL,0);said("a floor below: drops of 200 at most",st);
    at=s.drop_at;memcpy(from,s.drop_from,sizeof(from));memcpy(to,s.drop_to,sizeof(to));
    printf("aga_localroute_test: %-34s from %.1f %.1f %.1f to %.1f %.1f %.1f, %.1f down; %ld drop steps open\n",
           "  its drop",from[0],from[1],from[2],to[0],to[1],to[2],from[2]-to[2],s.drop_steps);
    assert(st==AW_LR_FOUND && at>=0 && at+1<s.points && s.drop_steps>0);
    assert(fabs(from[2]-(FYR_UP+HZ))<0.2f && fabs(to[2]-HZ)<0.2f);                     /* off the upper floor, onto the lower */
    assert(fabs(s.route[at][0]-from[0])<0.01f && fabs(s.route[at+1][1]-to[1])<0.01f);   /* the route holds it */
    assert(fabs(to[0])<24 && to[1]<40 && to[1]>-60);                                     /* through the hole */
    assert(s.route[s.points-1][2]>=drop_lo && s.route[s.points-1][2]<=drop_hi);
    route_walkable_but(at);
    /* from where he lands: on the lower floor to the target */
    memcpy(land,to,sizeof(land));drop_most=0;
    st=plan(land,g,0,32,AW_LR_SIZE0,NULL,0);said("a floor below: from the landing",st);
    assert(st==AW_LR_FOUND && s.drop_at<0 && fabs(s.route[s.points-1][2]-HZ)<0.2f &&
           sqrt((s.route[s.points-1][0]-g[0])*(s.route[s.points-1][0]-g[0])+(s.route[s.points-1][1]-g[1])*
                (s.route[s.points-1][1]-g[1]))<=32);
    route_walkable();
    /* a fall he would not survive: refused, the shallowest named */
    drop_most=100;
    st=plan(a,g,0,32,AW_LR_SIZE0,NULL,0);said("a floor below: drops of 100 at most",st);
    printf("aga_localroute_test: %-34s %ld refused as too deep, the shallowest %.1f\n","  its drops",s.closed[AW_LR_FALL],
           s.fall_least);
    assert(st!=AW_LR_FOUND && s.drop_at<0 && s.closed[AW_LR_FALL]>0 && fabs(s.fall_least-FYR_UP)<1);
    assert(s.points==0 || s.route[s.points-1][2]>FYR_UP);
    assert(strcmp(AW_LocalKindName(AW_LR_FALL),"too deep to fall")==0);
    drop_most=0;
}
/* GOTO-WAYPOINT-BELOW-NO-DROP-77. 35. q017's raised floor (map balmora, Exterior, cell -2,-2, West Gash Region): the
 *     walk to its point 2 (local 1298 -138 105, global -15285 -12842 422), a point on the ground, ended on a raised
 *     floor beside it at local 1322 -185 212 (global -15189 -13029 848, facing W 271; tilt not in its log), 53 from it
 *     on the level and about 90 over the floor under it (the box there at 117), the raised floor's edge a narrow strip
 *     too steep, then the drop: its 27 plans took no drops (aw_interact.c drop_wanted never asked for them on a
 *     waypoint walk). The shape: a raised floor 90 high, a strip half a unit wide too steep at its edge, the floor
 *     below. With drops to the floor under the point (the box's height there +- a step, as drop_wanted now sets them)
 *     the plan steps off the edge and lands on it; without, it stays on the raised floor */
static void waypoint_cliff(void){
    float a[3]={-40,0,90+HZ},g[3]={40,10,HZ};int st,at;
    world_clear();w.ground=G_SLIDE;w.sl_x0=0;w.sl_x1=0.5f;w.sl_top=90;w.sl_grad=2;w.sl_low=0;
    drop_most=0;
    st=plan(a,g,0,29,AW_LR_SIZE0,NULL,0);said("q017's raised floor: no drops",st);
    assert(st!=AW_LR_FOUND && s.drop_at<0 && (s.points==0 || s.route[s.points-1][2]>90));
    drop_most=512;drop_lo=HZ-AW_LR_STEP_HEIGHT;drop_hi=HZ+AW_LR_STEP_HEIGHT;   /* god mode: AW_LR_FALL_LOOK */
    st=plan(a,g,0,29,AW_LR_SIZE0,NULL,0);said("q017's raised floor: drops",st);
    at=s.drop_at;
    printf("aga_localroute_test: %-34s from %.1f %.1f %.1f to %.1f %.1f %.1f, %.1f down; %ld drop steps open\n",
           "  its drop",s.drop_from[0],s.drop_from[1],s.drop_from[2],s.drop_to[0],s.drop_to[1],s.drop_to[2],
           s.drop_from[2]-s.drop_to[2],s.drop_steps);
    assert(st==AW_LR_FOUND && at>=0 && fabs(s.drop_from[2]-(90+HZ))<0.2f && fabs(s.drop_to[2]-HZ)<0.2f);
    assert(s.route[s.points-1][2]>=drop_lo && s.route[s.points-1][2]<=drop_hi);
    route_walkable_but(at);
    drop_most=0;
}
/* GOTO-WAYPOINT-BELOW-NO-DROP-77. 36. r010's slope (map vf0944, Exterior, cell 0,-2, Molag Amur Region): the walk to
 *     its point 38 (local 1432 -139 595, global 1632 -12845 2380) stood at local 1419 -196 659 (facing and tilt not in
 *     its log) on walkable ground at the top of a slope of 47 to 50 degrees (its floor's normal 0.64 to 0.68 upright)
 *     that falls north-north-west to the land about 80 lower (near local 1400 -120, the box there at 579); point 38 lies
 *     on the slope, 37 or more from any place on the land. The shape: a floor, then a slope of 1.15 a unit (49 degrees,
 *     the normal 0.66) 70 long, the land at its foot 80.5 lower. With drops to the land the plan slides down it (SLIDES:
 *     onto the slope no higher than he stands, on down it, onto the land), the slide the route's drop from its top to
 *     its landing; up to v0.0.77-dev3 every step onto the slope was closed as steep, with drops and without. The slope
 *     is climbed by no plan; a fall deeper than the plan takes is refused at the landing, the shallowest named; and a
 *     point on the slope (point 38's place) ends no plan: nobody stands there */
static void slide_down(void){
    float a[3]={-24,0,HZ},g[3]={110,0,HZ-80.5f},on[3]={35,0,0};int st,at,k;
    world_clear();w.ground=G_SLIDE;w.sl_x0=0;w.sl_x1=70;w.sl_top=0;w.sl_grad=1.15f;w.sl_low=-80.5f;
    drop_most=0;
    st=plan(a,g,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: no drops",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_STEEP]>0 && s.drop_at<0 && s.slide_steps==0);
    /* outside a plan with drops a floor too steep to stand on is closed as before (STEEP): never slid down, never
     * climbed (below), never a plan's end: a point on the slope (point 38's place), no drops */
    on[2]=w.sl_top-(on[0]-HX-w.sl_x0)*w.sl_grad+HZ;   /* the box there rests on its corners up the slope */
    st=plan(a,on,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: a point on it, no drops",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_STEEP]>0 && s.slide_steps==0);
    for(k=0;k<s.points;k++)assert(s.route[k][0]-HX<=w.sl_x0 || s.route[k][0]-HX>=w.sl_x1);
    drop_most=512;drop_lo=g[2]-AW_LR_STEP_HEIGHT;drop_hi=g[2]+AW_LR_STEP_HEIGHT;
    st=plan(a,g,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: drops to the land",st);
    at=s.drop_at;
    printf("aga_localroute_test: %-34s from %.1f %.1f %.1f to %.1f %.1f %.1f, %.1f down; %ld slide steps open\n",
           "  its slide",s.drop_from[0],s.drop_from[1],s.drop_from[2],s.drop_to[0],s.drop_to[1],s.drop_to[2],
           s.drop_from[2]-s.drop_to[2],s.slide_steps);
    assert(st==AW_LR_FOUND && at>=0 && s.slide_steps>0);
    assert(fabs(s.drop_from[2]-HZ)<0.2f && s.drop_from[0]-HX<=w.sl_x0);    /* from the floor over the slope */
    assert(fabs(s.drop_to[2]-g[2])<0.2f && s.drop_to[0]-HX>=w.sl_x1);      /* onto the land past its foot */
    assert(s.route[s.points-1][2]>=drop_lo && s.route[s.points-1][2]<=drop_hi);
    for(k=0;k<s.points;k++)assert(s.route[k][0]-HX<=w.sl_x0 || s.route[k][0]-HX>=w.sl_x1);   /* none slid on */
    route_walkable_but(at);
    /* climbed by none: from the land to the floor over it, with drops (to the floor) and without */
    drop_most=0;
    st=plan(g,a,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: up it, no drops",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_STEEP]>0 && s.slide_steps==0);
    drop_most=512;drop_lo=HZ-AW_LR_STEP_HEIGHT;drop_hi=HZ+AW_LR_STEP_HEIGHT;
    st=plan(g,a,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: up it, drops",st);
    assert(st!=AW_LR_FOUND && s.closed[AW_LR_STEEP]>0 && s.slide_steps==0);
    /* a fall he would not survive: refused at the landing, its depth named */
    drop_most=50;drop_lo=g[2]-AW_LR_STEP_HEIGHT;drop_hi=g[2]+AW_LR_STEP_HEIGHT;
    st=plan(a,g,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: falls of 50 at most",st);
    printf("aga_localroute_test: %-34s %ld refused as too deep, the shallowest %.1f\n","  its landings",
           s.closed[AW_LR_FALL],s.fall_least);
    assert(st!=AW_LR_FOUND && s.drop_at<0 && s.closed[AW_LR_FALL]>0 && fabs(s.fall_least-80.5f)<1);
    /* point 38's place: on the slope, the floor there +- a step (drop_wanted's band): no plan ends there */
    drop_most=512;drop_lo=on[2]-AW_LR_STEP_HEIGHT;drop_hi=on[2]+AW_LR_STEP_HEIGHT;
    st=plan(a,on,0,29,AW_LR_SIZE0,NULL,0);said("r010's slope: a point on it",st);
    assert(st!=AW_LR_FOUND);
    for(k=0;k<s.points;k++)assert(s.route[k][0]-HX<=w.sl_x0 || s.route[k][0]-HX>=w.sl_x1);
    drop_most=0;
}
/* the grid against the checked way: over the whole journey left, never against a bare line (leg 5 of the main quest's
 * walk to Balmora, the dev11 path grid: the line 5690, the grid 3465 + 167 + 3646) */
static void grid_or_local(void){
    assert(!AW_LocalPreferGrid(5800,0,3465+167+3646));          /* the checked way open all the way: it */
    assert(!AW_LocalPreferGrid(400,5400,3465+167+3646));        /* a first plan checked, the rest estimated: it */
    assert(AW_LocalPreferGrid(2400,5400+AW_LR_FAIL_COST,7278)); /* a long detour checked: the grid */
}
/* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: a walked route (a back-out's, a plan's) ends on its last stretch near its last
 * point, never within the caller's window of it: the back-outs of the v0.0.77-dev2 route walks (r005 29 28 46, r014 31
 * 27 27, r017 26 39 35 units planned) were "walked" after 0 to 6 units, a route point's window about 51 at a run's
 * frame; r006's plan 10 at Moonmoth Legion Fort (map vf0930), a route of 85 units, "walked" about 4 units on. A drop's
 * top keeps its rule */
static void checked_end(void){
    static const float lengths[]={26,27,28,29,31,35,39,46};
    static const float bend[3][3]={{0,0,0},{0,30,0},{7,0,0}};   /* round a wall: its end 7 from its start */
    float r[2][3]={{0,0,0},{0,0,0}},at[3]={0,0,0},to[3],along,off;
    const float (*line)[3]=(const float (*)[3])r;
    int i,seg;
    for(i=0;i<(int)(sizeof(lengths)/sizeof(lengths[0]));i++){
        float len=lengths[i];
        r[1][1]=len;seg=0;at[0]=0;at[1]=0;
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING && to[1]>0 && along==0);
        assert(AW_LocalFollowDrop(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_END);   /* the old rule */
        at[1]=6;
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING);
        at[1]=len-AW_LR_END_NEAR-1;
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING);
        at[1]=len-AW_LR_END_NEAR;   /* at the line: it ends (only beyond it does it not) */
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_END && to[1]==len);
        at[1]=len;
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_END);
        at[1]=len+AW_LR_END_PAST;   /* past it by a frame's step */
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_END);
        at[1]=len+AW_LR_END_PAST+1;   /* past it farther: back to it */
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING && to[1]==len);
        at[0]=AW_LR_END_PAST+1;at[1]=len+1;   /* past it, wide of it */
        assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING);
    }
    r[1][1]=30;seg=0;at[0]=0;at[1]=27;   /* a smaller window is its own */
    assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,2,to,&along,&off)==AW_LR_FOLLOW_GOING);
    seg=0;at[0]=0;at[1]=0;
    assert(AW_LocalFollowDrop(bend,3,at,&seg,AW_LR_LOOK,8,to,&along,&off)==AW_LR_FOLLOW_END);   /* the old rule */
    seg=0;
    assert(AW_LocalFollow(bend,3,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING && seg==0 && to[1]>0);
    at[1]=30;
    assert(AW_LocalFollow(bend,3,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING && seg==1);
    at[0]=6.5f;at[1]=1;
    assert(AW_LocalFollow(bend,3,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_END && seg==1);
    /* a drop's top as before: past it on its last stretch within AW_LR_OFF_TRACK of it */
    r[1][1]=8;seg=0;at[0]=16;at[1]=9;
    assert(AW_LocalFollowDrop(line,2,at,&seg,AW_LR_LOOK,2,to,&along,&off)==AW_LR_FOLLOW_END);
    assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,2,to,&along,&off)==AW_LR_FOLLOW_GOING);
    printf("aga_localroute_test: %-34s %d back-outs of 26 to 46 units: going at their start (a window of 51), at their "
           "end within %.0f or past it by %.0f\n","a walked route's end",(int)(sizeof(lengths)/sizeof(lengths[0])),
           AW_LR_END_NEAR,AW_LR_END_PAST);
}
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77: the plan's evidence (the plan's line says it; nothing decides by it). A clear goal 32
 * away: found within its reach, short of the probe limit; behind a barrier the two lattices 8 apart stop at the probe
 * limit, no step off the edge, and the widest searches to its end, its edge met; the popped point nearest the goal 24
 * from it (32 on the widest, its points 16 apart: the start); a start shut in by four posts stops with its queue empty
 * after the one point, its eight steps closed by their kinds */
static void stop_evidence(void){
    float a[3]={0,0,HZ},g[3]={32,0,HZ-11.25f};int i,d,st;
    world_clear();
    st=plan(a,g,0,16,AW_LR_SIZE0,NULL,0);said("near, clear",st);
    assert(st==AW_LR_FOUND && !s.spent && s.closest>=0 && s.closest_flat<=16 && s.frames==calls);
    w.solids=1;w.solid[0].x0=19;w.solid[0].x1=60;w.solid[0].y0=-200;w.solid[0].y1=200;w.solid[0].top=120;
    for(i=0;i<AW_LR_SIZES;i++){
        st=plan(a,g,0,16,AW_LocalSize(i),NULL,0);said("near, a barrier",st);
        printf("aga_localroute_test: %-34s lattice %d: stopped %s after %ld frames, nearest %.1f at %.1f %.1f, edge %d\n",
               "  its evidence",i,s.spent?"at the probe limit":"with its queue empty",s.frames,s.closest_flat,
               s.closest_at[0],s.closest_at[1],s.edge);
        assert(st==AW_LR_NONE && s.frames==calls);
        /* the quick lattices cut at their limit, their edge not met; the widest searched to its end (b3d0fb50eb: its
         * limit 8 probes a point), round the barrier's ends to its edge */
        assert(i<2?s.spent && !s.edge && s.limit==AW_LR_PLAN_TRACES:!s.spent && s.edge && s.traces<s.limit);
        assert(fabs(s.closest_flat-(i==2?32:24))<0.01f);
        assert(fabs(sqrt((s.closest_at[0]-g[0])*(s.closest_at[0]-g[0])+(s.closest_at[1]-g[1])*(s.closest_at[1]-g[1]))-
                    s.closest_flat)<0.01f);
    }
    world_clear();
    w.posts=4;
    for(i=0;i<4;i++){
        w.post[i].x=i==0?12:i==1?-12:0;w.post[i].y=i==2?12:i==3?-12:0;w.post[i].top=120;w.post[i].r=2;
    }
    st=plan(a,g,0,16,AW_LR_SIZE0,NULL,0);said("near, a start shut in",st);
    assert(st==AW_LR_NONE && !s.spent && s.expanded==1 && fabs(s.closest_flat-32)<0.01f);
    for(d=0;d<8;d++)assert(s.why[d]>AW_LR_OPEN && s.why[d]<AW_LR_KINDS);
    world_clear();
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
    {
        /* LOCALROUTE-FOLLOW-HELD-AT-SHARP-TURN-76: west along a stretch, then back north-east (a turn of 135 degrees),
         * as the Hall of Centrifuge's route along the ramp's top and over the lip: he cuts the corner and stands on the
         * next stretch short of the first one's end (more than half a step from it): on the next stretch, the steering
         * point LOOK on along it. Up to v0.0.76-dev3 he stayed on the first, its steering point where he stood */
        float t[4][3]={{0,0,0},{-32,0,0},{-24,8,0},{-24,48,0}};
        seg=0;at[0]=-27;at[1]=5;at[2]=0;
        st=AW_LocalFollow((const float (*)[3])t,4,at,&seg,AW_LR_LOOK,8,to,&along,&off);
        printf("aga_localroute_test: %-34s on stretch %d, %.2f off it, the steering point %.2f away\n",
               "past a sharp turn's corner",seg,off,sqrt((to[0]-at[0])*(to[0]-at[0])+(to[1]-at[1])*(to[1]-at[1])));
        assert(st==AW_LR_FOLLOW_GOING && seg==1 && off<0.01f);
        assert((to[0]-at[0])*(to[0]-at[0])+(to[1]-at[1])*(to[1]-at[1])>AW_LR_LOOK*0.5f*AW_LR_LOOK*0.5f);
        assert(along>32);
    }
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
/* ---- 21. the real ground east of Seyda Neen (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75; aga_localroute_seyda.h) ----
 * The walk from Seyda Neen to the crossroads signpost east of it (reference 363600, global -1944 -69915) leaves the
 * town's path grid; past it the land has none. From where the walk came to the big rock east of the town (global
 * -8705 -67566, on the land west of it), the plans head for the signpost far past their lattice, plan after plan, each
 * from the last one's end, the next lattice when one has no way, the ground loaded SEYDA_RING round each plan's start.
 * The rock's west side is walkable and its east side a cliff: the search that knew no land from rock (before
 * AW_LR_OBJECT_COST) went up it and ended its plans on its top (11 of its 13 route points, the box's middle up to 830
 * original units high, at global -7425 -68206 739 no way on the 48 and 72 lattices, the 64 one down its south side);
 * the land before an object's top goes round its west foot and south to the road's line (y -69166), 6 plans, about as
 * many probes (12905 to 12859). Kept: every route point on the land, no plan with no way, past the rock within the
 * plans, every route point and stretch as the probes find it, every plan within its probes. */
#define SEYDA_RING 400.0f   /* docs/NPC_PATHFINDING.md: the nearest chunk without ground about 400 map units away */
#define SEYDA_PAST (-7100.0f)
static float seyda_cx,seyda_cy;
static int seyda_cell(float x,float y,int *i,int *j,float *u,float *v){
    float fu=(x/0.25f-SEYDA_X0)/SEYDA_STEP,fv=(y/0.25f-SEYDA_Y0)/SEYDA_STEP;
    *i=(int)floor(fu);*j=(int)floor(fv);*u=fu-(float)*i;*v=fv-(float)*j;
    return *i>=0 && *j>=0 && *i+1<SEYDA_N && *j+1<SEYDA_N;
}
/* the box's middle standing at X Y (map units): the samples' heights, bilinear; -1e9 outside the samples */
static float seyda_stand(float x,float y){
    int i,j;float u,v;
    if(!seyda_cell(x,y,&i,&j,&u,&v))return -1e9f;
    return 0.25f*((1-u)*(1-v)*seyda_z[j][i]+u*(1-v)*seyda_z[j][i+1]+(1-u)*v*seyda_z[j+1][i]+u*v*seyda_z[j+1][i+1]);
}
static int seyda_object(float x,float y){   /* the nearest sample stands on a placed object */
    int i,j;float u,v;
    if(!seyda_cell(x,y,&i,&j,&u,&v))return 0;
    return seyda_on[j+(v>=0.5f)][i+(u>=0.5f)]=='o';
}
static int seyda_loaded(float x,float y){
    return (x-seyda_cx)*(x-seyda_cx)+(y-seyda_cy)*(y-seyda_cy)<=SEYDA_RING*SEYDA_RING && seyda_stand(x,y)>-1e8f;
}
static int seyda_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    float h,gx,gy;
    (void)context;
    w.floors++;
    *blocker=-1;
    if(!seyda_loaded(x,y))return AW_LR_UNLOADED;
    h=seyda_stand(x,y);
    if(h>top){*blocker=0;return AW_LR_SOLID;}
    if(h<bottom)return AW_LR_DROP;
    gx=seyda_stand(x+0.5f,y)-seyda_stand(x-0.5f,y);gy=seyda_stand(x,y+0.5f)-seyda_stand(x,y-0.5f);
    *z=h;*nz=1.0f/(float)sqrt(1+gx*gx+gy*gy);
    if(h<0)return AW_LR_WATER;
    if(seyda_object(x,y))*blocker=0;   /* on an object's top, as the engine's probe says it (aw_pathfind.c lr_floor) */
    return AW_LR_OPEN;
}
static int seyda_sweep(void *context,const float a[3],const float b[3],int *blocker){
    float d=(float)sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1]));int n=(int)ceil(d/0.5f),i;
    (void)context;
    w.sweeps++;
    if(n<1)n=1;
    for(i=0;i<=n;i++){
        float t=(float)i/n,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,z=a[2]+(b[2]-a[2])*t;
        if(!seyda_loaded(x,y) || z<seyda_stand(x,y)-0.5f){*blocker=0;return 0;}
    }
    return 1;
}
static const aw_lr_io_t seyda_io={NULL,seyda_floor,seyda_sweep};
/* every point of the route stood on as the search judged it (open, walkable, its height), every stretch between two
 * of them clear: at each half unit a floor within a step of the last, nothing solid, no drop, no water. The slope is
 * judged at the lattice's points: between them the samples' interpolated slope across a straightened stretch may pass
 * the walkable limit for a few units (route_walkable's half-unit slope check is the made-up ground's) */
static void seyda_walkable(void){
    int k,i,bl;float z,nz;
    for(k=0;k<s.points;k++){
        const float *p=s.route[k];
        int st=seyda_floor(NULL,p[0],p[1],p[2]+1,p[2]-1,&z,&nz,&bl);
        assert(st==AW_LR_OPEN && nz>=AW_LR_WALKABLE_Z-0.001f && fabs(z-p[2])<0.5f);
    }
    for(k=0;k+1<s.points;k++){
        const float *a=s.route[k],*b=s.route[k+1];
        float d=(float)sqrt((b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])),last=a[2];int n=(int)ceil(d/0.5f);
        if(n<1)n=1;
        for(i=0;i<=n;i++){
            float t=(float)i/n,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t;
            int st=seyda_floor(NULL,x,y,last+AW_LR_STEP_HEIGHT+1,last-AW_LR_STEP_HEIGHT-1,&z,&nz,&bl);
            if(st!=AW_LR_OPEN || fabs(z-last)>AW_LR_STEP_HEIGHT){
                printf("  stretch %d (global %.0f %.0f) -> (%.0f %.0f) not clear at %.0f %.0f: %s\n",k,a[0]/0.25f,
                       a[1]/0.25f,b[0]/0.25f,b[1]/0.25f,x/0.25f,y/0.25f,AW_LocalKindName(st));
                assert(0);
            }
            last=z;
        }
    }
}
static void seyda_rock(void){
    float at[3],goal[3]={-1944*0.25f,-69915*0.25f,880*0.25f},highest=0;
    int k=0,plans=0,nones=0,on=0,points=0,st=0,i;long probes=0;double ms=0;
    plan_io=&seyda_io;
    at[0]=-8705*0.25f;at[1]=-67566*0.25f;at[2]=seyda_stand(at[0],at[1]);
    while(plans<12 && at[0]/0.25f<=SEYDA_PAST){
        seyda_cx=at[0];seyda_cy=at[1];
        st=plan(at,goal,0,32,AW_LocalSize(k),NULL,0);plans++;probes+=s.traces;ms+=plan_ms;
        printf("aga_localroute_test:   plan %d on the %d lattice from global %.0f %.0f %.0f: %s, %d points, "
               "%ld probes, %.2f ms\n",plans,s.size,at[0]/0.25f,at[1]/0.25f,at[2]/0.25f,st==AW_LR_FOUND?"found":
               st==AW_LR_PARTIAL?"partial":"no way",s.points,s.traces,plan_ms);
        if(st==AW_LR_NONE){nones++;if((k=AW_LocalNextLattice(k,&s))>=0)continue;break;}   /* as the walk orders them */
        seyda_walkable();
        for(i=1;i<s.points;i++){
            int o=seyda_object(s.route[i][0],s.route[i][1]);
            printf("    to global %.0f %.0f %.0f%s\n",s.route[i][0]/0.25f,s.route[i][1]/0.25f,s.route[i][2]/0.25f,
                   o?": on an object's top":"");
            on+=o;points++;
            if(s.route[i][2]>highest)highest=s.route[i][2];
        }
        k=0;
        memcpy(at,s.route[s.points-1],sizeof(at));
    }
    printf("aga_localroute_test: %-34s %s at global %.0f %.0f %.0f in %d plans (%d with no way), %ld probes, %.2f ms; "
           "%d of %d route points on an object's top, the highest at %.0f\n","the rock east of Seyda Neen",
           at[0]/0.25f>SEYDA_PAST?"past":"NOT past",at[0]/0.25f,at[1]/0.25f,at[2]/0.25f,plans,nones,probes,ms,on,points,
           highest/0.25f);
    plan_io=&io;
    assert(on==0);          /* round the rock on the land, not over its top */
    assert(nones==0);       /* never on a top with no way down toward the goal */
    assert(at[0]/0.25f>SEYDA_PAST);
}
/* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT). 34. A pocket the walk enters and cannot leave forward:
 *     a wedge between two banks too steep to walk (63 degrees) that meet at its apex, its floor between the headings 190
 *     and 215 degrees from the apex, the banks 160 long, the land flat round them. The player walked in along the wedge's
 *     middle until his box was held between the banks, half a unit short of where it just fits: no lattice heading lies
 *     within the wedge's 25 degrees, so every step from his place meets a bank and no plan on any lattice finds a way
 *     (the shape of the v0.0.76 rung's end in Balmora: map balmora, Exterior, cell -2,-2, local 1071 -989 139, global
 *     -16193 -16244 558, facing E 105, tilt 0, between a house wall and the hillside; its plans 1 point expanded, 0 stood
 *     on, steps closed solid 1 steep 2 failed before 1 corner 4). Backed out along his own trail he stands out of the
 *     wedge, where another way is open, and the plans from there walk round the banks to the goal. And the same wedge
 *     come into off a ledge (a platform 20 high over its mouth half, dropped off into it): the way back is closed, and
 *     the back-out says by what */
static float wedge_stand(float x,float y){   /* the box's middle standing at X Y, dropped from high above */
    float z=0,nz=0;int bl,st=floor_probe(NULL,x,y,500,-500,&z,&nz,&bl);
    assert(st==AW_LR_OPEN);
    return z;
}
static void back_run(aw_lr_back_t *b,const aw_lr_trail_t *t,const float from[3]){
    int st;long before;
    AW_LocalBackBegin(b,t,from,&io);
    do{
        before=b->traces;
        st=AW_LocalBackRun(b,AW_LR_FRAME_TRACES);
        assert(b->traces-before<=AW_LR_FRAME_TRACES-1+AW_LR_STEP_PROBES);   /* a frame's budget, as the search's */
    }while(st==AW_LR_RUNNING);
    assert(b->traces<=AW_LR_BACK_TRACES-1+AW_LR_STEP_PROBES);
}
static void walk_in(aw_lr_trail_t *t,const float at[3],const float out[2]){   /* from 200 out along OUT to AT */
    float p[3];int j,added=0;
    AW_LocalTrailClear(t);
    for(j=200;j>=1;j--){   /* a frame each unit walked */
        p[0]=at[0]+out[0]*(float)j;p[1]=at[1]+out[1]*(float)j;p[2]=wedge_stand(p[0],p[1]);
        added+=AW_LocalTrailAdd(t,p);
    }
    assert(added>=12 && t->n==added);   /* 200, 184 ... out: one each AW_LR_TRAIL_STEP */
}
static void trail_kept(void){
    static aw_lr_trail_t t;float p[3]={0,0,HZ};int k;
    AW_LocalTrailClear(&t);
    for(k=0;k<40*16;k++){p[0]=(float)k;assert(AW_LocalTrailAdd(&t,p)==(k%16==0));}
    assert(t.n==AW_LR_TRAIL && AW_LocalTrailAt(&t,0)[0]==39*16 && AW_LocalTrailAt(&t,AW_LR_TRAIL-1)[0]==8*16);
    assert(AW_LocalTrailAt(&t,AW_LR_TRAIL)==NULL);
    AW_LocalTrailCut(&t,3);
    assert(t.n==AW_LR_TRAIL-3 && AW_LocalTrailAt(&t,0)[0]==36*16);
    p[0]=36*16+AW_LR_TRAIL_JUMP+1;   /* a teleport: a new trail */
    assert(AW_LocalTrailAdd(&t,p)==1 && t.n==1);
}
static void pocket(void){
    const float pi=3.14159265f,a0=190*pi/180,a1=215*pi/180,mid=(a0+a1)*0.5f;
    float out[2],h0,h1,det,fit[2],at[3],goal[3],pick[3],back2;
    static aw_lr_trail_t trail;static aw_lr_back_t b;static aw_lr_fails_t fails;int st,k,plans=0,nones=0,failed;
    trail_kept();
    world_clear();w.ground=G_WEDGE;
    w.wedge_box[0]=-160;w.wedge_box[1]=-240;w.wedge_box[2]=240;w.wedge_box[3]=160;   /* its mouth at x -160 */
    w.wedge_n[0][0]=-(float)sin(a0);w.wedge_n[0][1]=(float)cos(a0);   /* the 190 degree bank's foot: inward toward 215 */
    w.wedge_n[1][0]=(float)sin(a1);w.wedge_n[1][1]=-(float)cos(a1);   /* the 215 degree bank's: toward 190 */
    out[0]=(float)cos(mid);out[1]=(float)sin(mid);
    /* where the box just fits: its corners on the floor's side of both feet (each foot's normal against the box's half
     * sizes); he stands half a unit out of it along the middle */
    h0=HX*fabs(w.wedge_n[0][0])+HY*fabs(w.wedge_n[0][1]);h1=HX*fabs(w.wedge_n[1][0])+HY*fabs(w.wedge_n[1][1]);
    det=w.wedge_n[0][0]*w.wedge_n[1][1]-w.wedge_n[0][1]*w.wedge_n[1][0];
    fit[0]=(h0*w.wedge_n[1][1]-w.wedge_n[0][1]*h1)/det;fit[1]=(w.wedge_n[0][0]*h1-h0*w.wedge_n[1][0])/det;
    at[0]=fit[0]+out[0]*0.5f;at[1]=fit[1]+out[1]*0.5f;at[2]=wedge_stand(at[0],at[1]);
    assert(fabs(at[2]-HZ)<0.01f);   /* on the wedge's floor */
    goal[0]=-200;goal[1]=240;goal[2]=wedge_stand(goal[0],goal[1]);   /* on the land north-west of the banks */
    /* 1. held there: no way on any lattice, no step from his place open */
    for(k=0;k<AW_LR_SIZES;k++){
        st=plan(at,goal,0,8,AW_LocalSize(k),NULL,0);
        said(k==0?"pocket, held (48 by 8)":k==1?"pocket, held (72 by 8)":"pocket, held (64 by 16)",st);
        assert(st==AW_LR_NONE && s.stood==0 && s.closed[AW_LR_STEEP]>0);
    }
    /* 2. backed out along his trail, walked in along the middle: out of the wedge, another way open there */
    walk_in(&trail,at,out);
    back_run(&b,&trail,at);
    memcpy(pick,b.route[b.points-1],sizeof(pick));
    back2=(pick[0]-at[0])*(pick[0]-at[0])+(pick[1]-at[1])*(pick[1]-at[1]);
    printf("aga_localroute_test: %-34s %s, %ld probes, %ld headings looked along, %.1f back over %d trail points to "
           "%.1f %.1f %.1f, %.1f from where he was held, the way on heading %.0f\n","the pocket backed out",
           b.state==AW_LR_FOUND?"found":"none",b.traces,b.looked,b.length,b.points-1,pick[0],pick[1],pick[2],
           (float)sqrt(back2),(float)(atan2(b.way[1],b.way[0])*180/pi));
    assert(b.state==AW_LR_FOUND && b.why==AW_LR_BACK_FOUND && b.pick>=1 && b.pick<b.n);
    assert(back2>=96*96);               /* back past the wedge's narrow half, not a step out of where he was held */
    assert(b.closed[AW_LR_STEEP]>0);   /* the headings looked along in the wedge met its banks */
    s.points=b.points;memcpy(s.route,b.route,sizeof(b.route));
    route_walkable();                   /* the way back: every stretch of it walkable */
    /* the way into the wedge remembered as failed, as the walk remembers it */
    AW_LocalFailsClear(&fails);
    failed=AW_LocalBackFails(&b,&fails,AW_LR_BACK_FAILS,0);
    assert(failed==AW_LR_BACK_FAILS);
    {   /* the step from the pick back toward where he came from is refused, the way on is not */
        float in[3],on[3];
        in[0]=pick[0]-out[0]*8;in[1]=pick[1]-out[1]*8;in[2]=pick[2];
        on[0]=pick[0]+b.way[0]*8;on[1]=pick[1]+b.way[1]*8;on[2]=pick[2];
        assert(AW_LocalFailHit(&fails,pick,in,0) && !AW_LocalFailHit(&fails,pick,on,0));
    }
    /* 3. the plans from there, as the walk makes them (part of the way, then the next from its end): to the goal */
    memcpy(at,pick,sizeof(at));k=0;st=AW_LR_NONE;
    while(plans<8){
        st=plan(at,goal,0,8,AW_LocalSize(k),&fails,0);plans++;
        said("pocket, planned from the back-out",st);
        if(st==AW_LR_NONE){nones++;if((k=AW_LocalNextLattice(k,&s))>=0)continue;break;}   /* as the walk orders them */
        route_walkable();
        memcpy(at,s.route[s.points-1],sizeof(at));k=0;
        if(st==AW_LR_FOUND && s.goal_inside)break;
    }
    printf("aga_localroute_test: %-34s %s at %.1f %.1f %.1f in %d plans (%d with no way), %.1f from the goal\n",
           "the pocket, then to the goal",st==AW_LR_FOUND && s.goal_inside?"reached":"NOT reached",at[0],at[1],at[2],
           plans,nones,(float)sqrt((at[0]-goal[0])*(at[0]-goal[0])+(at[1]-goal[1])*(at[1]-goal[1])));
    assert(st==AW_LR_FOUND && s.goal_inside);
    /* the trail cut at the pick: its newest point is the pick's */
    AW_LocalTrailCut(&trail,b.pick);
    assert(fabs(AW_LocalTrailAt(&trail,0)[0]-pick[0])<0.5f && fabs(AW_LocalTrailAt(&trail,0)[1]-pick[1])<0.5f);
    /* 3b. WALK-WEDGED-BALMORA-CAIUS-77 (reopened, 37): held with his box 3 units into the floor (r010's stall on
     *     v0.0.77-dev2 at Molag Amur, map vf0944, Exterior, cell 0,-2: local 1457 -241 687, global 1734 -13253 2749,
     *     facing NW 327, tilt 0, at the foot of the rock reference 234306, the box solid there from 2 under to 3 over
     *     his height and clear 4 over it): the way back starts where the walk's own unstick puts him (sv_phys.c
     *     SV_CheckStuck's order), and backs out as from where the box is clear. Up to v0.0.77-dev3 it was judged from
     *     inside the floor: "the way back closed 0 units back", solid, in 3 probes */
    {
        static aw_lr_back_t e;float held[3];const float *to;
        memcpy(held,b.from,sizeof(held));held[2]-=3;
        walk_in(&trail,b.from,out);
        back_run(&e,&trail,held);
        printf("aga_localroute_test: %-34s %s, %ld probes, held at %.1f %.1f %.1f, %.1f back over %d trail points to "
               "%.1f %.1f %.1f: %s\n","the pocket, his box in the floor",e.state==AW_LR_FOUND?"found":"none",e.traces,
               held[0],held[1],held[2],e.length,e.points-1,e.route[e.points-1][0],e.route[e.points-1][1],
               e.route[e.points-1][2],AW_LocalKindName(e.kind));
        to=e.route[e.points-1];
        assert(e.state==AW_LR_FOUND && e.why==AW_LR_BACK_FOUND && e.pick>=1);
        assert(fabs(e.route[0][2]-held[2])<0.01f);   /* from where he is held */
        assert((to[0]-held[0])*(to[0]-held[0])+(to[1]-held[1])*(to[1]-held[1])>=96*96);   /* past the narrow half */
        s.points=e.points;memcpy(s.route,e.route,sizeof(e.route));
        route_walkable();
    }
    /* 4. the same wedge come into off a ledge: the way back closed by the ledge, said by what, nothing picked */
    memcpy(at,b.from,sizeof(at));
    w.solid[0].x0=-2000;w.solid[0].x1=at[0]+out[0]*60;w.solid[0].y0=-2000;w.solid[0].y1=2000;w.solid[0].top=20;
    w.solid[0].stand=1;w.solids=1;
    walk_in(&trail,at,out);
    back_run(&b,&trail,at);
    printf("aga_localroute_test: %-34s %s: the way back closed after %.1f at %.1f %.1f: %s\n","the pocket come in off a "
           "ledge",b.state==AW_LR_FOUND?"found":"none",b.length,b.at[0],b.at[1],AW_LocalKindName(b.kind));
    assert(b.state==AW_LR_NONE && b.why==AW_LR_BACK_CLOSED && b.kind!=AW_LR_OPEN && b.pick<0);
    /* 5. no trail: nothing to back out along */
    AW_LocalTrailClear(&trail);
    AW_LocalBackBegin(&b,&trail,at,&io);
    assert(b.state==AW_LR_NONE && b.why==AW_LR_BACK_NO_TRAIL && AW_LocalBackRun(&b,AW_LR_FRAME_TRACES)==AW_LR_NONE);
    world_clear();
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (aw_localroute.h SWIMS): every stretch of a route that swims taken as the player
 * takes it: on the land walkable (stretch_walkable); with a swum end the box swept level at the higher end's height
 * across, nothing met, then down its lower end's column to it (off a dock's edge: the fall), and the box's middle at
 * a swum end in water. The swum points counted into *SWUM, the entries into *ENTRIES */
static void route_swimmable(int *swum,int *entries){
    int k;
    *swum=*entries=0;
    for(k=0;k+1<s.points;k++){
        const float *a=s.route[k],*b=s.route[k+1];float hi,p[3],q[3];
        int wa=water_probe(NULL,a[0],a[1],a[2]),wb=water_probe(NULL,b[0],b[1],b[2]),bl=-1;
        if(!k && wa)(*swum)++;
        if(wb)(*swum)++;
        if(!wa && !wb){stretch_walkable(k);continue;}
        if(a[2]-b[2]>AW_LR_STEP_HEIGHT*2 && !wa && wb)(*entries)++;
        hi=(a[2]>b[2]?a[2]:b[2])+AW_LR_LIFT;
        p[0]=a[0];p[1]=a[1];p[2]=hi;q[0]=b[0];q[1]=b[1];q[2]=hi;
        if(!sweep_probe(NULL,p,q,&bl)){
            printf("  stretch %d (%.1f %.1f %.1f) -> (%.1f %.1f %.1f) not swum: met %d at %.1f\n",k,a[0],a[1],a[2],b[0],
                   b[1],b[2],bl,hi);
            assert(0);
        }
        p[0]=q[0]=a[2]<b[2]?a[0]:b[0];p[1]=q[1]=a[2]<b[2]?a[1]:b[1];q[2]=(a[2]<b[2]?a[2]:b[2])+AW_LR_LIFT;
        assert(sweep_probe(NULL,p,q,&bl));   /* down the lower end's column (to the lift over it: its kept height) */
    }
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77. 37. a dock into the sea, the shape of the Khuul dock's first water point (r058's and
 *     r170's walks on v0.0.77-dev2 to dev4 stopped there, "no way to point ... within the local route's lattices": map
 *     Khuul, Exterior, cell -9,17, West Gash Region; the player on the dock at local 460 -210 0, global -67788 142519
 *     -3, facing N 348, tilt 0; the points at global -67892 142726 0 and -67984 142720 0, under the sea's surface,
 *     walked to at it): the shore 10 over the water, a pier 96 long and 32 wide out into it, the sea 40 deep; the player
 *     on the pier, the point 64 north of it on the water. Without swims (as up to v0.0.77-dev5, the plan's steps off the
 *     pier all drops) no way; with them, off the pier's edge into the water (an entry, one way) and swum to the point,
 *     the box's middle 1 under the surface */
static void dock_to_water(void){
    float a[3]={80,0,50+HZ},g[3]={80,64,40};int st,swum,entries,k;
    world_clear();w.sea=1;w.sea_z=40;
    w.solid[0].x0=-48;w.solid[0].x1=0;w.solid[0].y0=-48;w.solid[0].y1=48;w.solid[0].top=50;w.solid[0].stand=1;
    w.solid[1].x0=0;w.solid[1].x1=96;w.solid[1].y0=-16;w.solid[1].y1=16;w.solid[1].top=50;w.solid[1].stand=1;w.solids=2;
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("a dock into the sea: no swims",st);
    assert(st==AW_LR_NONE && s.closed[AW_LR_DROP]>0 && s.swim_steps==0);
    swim_on=1;swim_surface=w.sea_z;w.drops=0;
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("a dock into the sea: swum to the point",st);
    assert(st==AW_LR_FOUND && s.swim && fabs(s.swim_z-(w.sea_z-AW_LR_SWIM_DEPTH))<0.01f && s.swim_entries>=1);
    assert(w.drops>0);   /* the steps off the pier: no floor in range, the probe's outputs untouched (round 2) */
    route_swimmable(&swum,&entries);
    assert(entries==1 && swum>=1);
    assert(fabs(s.route[0][2]-a[2])<0.01f);   /* from the pier */
    for(k=0;k<s.points && !water_probe(NULL,s.route[k][0],s.route[k][1],s.route[k][2]);k++)
        assert(fabs(s.route[k][2]-a[2])<0.2f);   /* on the pier to its edge */
    assert(k>=1 && k<s.points);
    for(;k<s.points;k++)assert(fabs(s.route[k][2]-s.swim_z)<0.2f);   /* then at the swim height to the end */
    assert(sqrt((s.route[s.points-1][0]-g[0])*(s.route[s.points-1][0]-g[0])+(s.route[s.points-1][1]-g[1])*
                (s.route[s.points-1][1]-g[1]))<=8);
    /* the way back up onto the pier from the water: none (a dock 10 over it, no ladder) */
    {
        float in[3]={80,40,39},pier[3]={80,0,50+HZ};
        st=plan(in,pier,0,8,AW_LR_SIZE0,NULL,0);said("the sea back onto the dock: no ladder",st);
        assert(st!=AW_LR_FOUND && (s.flags[(AW_LR_SIZE0/2)*AW_LR_SIZE0+AW_LR_SIZE0/2]&64));   /* started swimming */
    }
    swim_on=0;world_clear();
}
/* 38. a swim across open water: the player swimming (4 under the surface: he keeps that depth), a rock 40 by 72
 *     standing out of the sea on the line, the bed rising to a beach past it and the goal on the land. Round the rock at his depth,
 *     up the bank (the bed's height where it lies higher), out onto the beach by a step and on to the goal; without
 *     swims no way from the water at all */
static void swim_across(void){
    float a[3]={-120,0,36},g[3]={150,0,0.2f*150+HZ};int st,swum,entries,k,went_round=0;
    world_clear();w.sea=1;w.sea_z=40;w.ground=G_SLOPE;w.slope=0.2f;   /* the bed 0.2 a unit up: the beach at x 117 */
    w.solid[0].x0=-20;w.solid[0].x1=20;w.solid[0].y0=-36;w.solid[0].y1=36;w.solid[0].top=200;w.solids=1;
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("open water: no swims",st);
    assert(st==AW_LR_NONE && s.closed[AW_LR_DROP]+s.closed[AW_LR_WATER]>0);
    swim_on=1;swim_surface=w.sea_z;
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("open water: swum round a rock, onto the beach",st);
    assert(st==AW_LR_FOUND && s.swim && fabs(s.swim_z-a[2])<0.01f && s.swim_steps>0 && s.swim_entries==0);
    route_swimmable(&swum,&entries);
    assert(entries==0 && swum>=2);
    for(k=0;k<s.points;k++){
        int in=water_probe(NULL,s.route[k][0],s.route[k][1],s.route[k][2]);
        if(in)assert(s.route[k][2]>=a[2]-0.2f && s.route[k][2]<w.sea_z);   /* his depth, or the bank's higher */
        if(fabs(s.route[k][1])>=36+HY)went_round=1;
    }
    assert(went_round && route_side(0,-20,20)!=0);   /* round the rock */
    assert(!water_probe(NULL,s.route[s.points-1][0],s.route[s.points-1][1],s.route[s.points-1][2]));   /* on the land */
    assert(fabs(s.route[s.points-1][0]-g[0])<=8);
    swim_on=0;world_clear();
}
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77. 39. a wall across a waypoint leg, 400 long: its way round 200 off the line (r129's
 *     walk on the v0.0.77-dev3 image left its leg by 520 on Red Mountain, map vf1343's neighbour, Exterior, cell 1,6, Red
 *     Mountain Region, local -1680 925 2296, global 13756 56950 9185, facing E 095, tilt 0, between its points 5 and
 *     6, and died there). Without the corridor round it; with it (64 either side of the drawn line) on every lattice a
 *     part of the way at most, up to the wall, and from its end (the next plan, as the walk plans it) no way, the
 *     corridor's closed steps counted, and the wall named: the step east from the point nearest the goal, closed by the
 *     wall (blocker 20), in front of it on the line */
static void corridor_blocks(void){
    float a[3]={0,0,HZ},g[3]={200,0,HZ},most=0,from[3];int st,k,i;
    world_clear();
    w.solid[0].x0=96;w.solid[0].x1=112;w.solid[0].y0=-200;w.solid[0].y1=200;w.solid[0].top=200;w.solids=1;
    st=plan(a,g,0,8,AW_LR_SIZE2,NULL,0);said("a long wall across a leg, no corridor",st);
    for(i=0;i<s.points;i++)if(fabs(s.route[i][1])>most)most=(float)fabs(s.route[i][1]);
    assert(st==AW_LR_FOUND && most>200);   /* round its end, 200 and more off the line */
    route_walkable();
    corr_a[0]=a[0];corr_a[1]=a[1];corr_b[0]=g[0];corr_b[1]=g[1];corr_half=AW_LR_CORRIDOR_HALF;
    for(k=0;k<AW_LR_SIZES;k++){
        st=plan(a,g,0,8,AW_LocalSize(k),NULL,0);
        said(k==0?"the wall in the corridor (48 by 8)":k==1?"the wall in the corridor (72 by 8)":
             "the wall in the corridor (64 by 16)",st);
        assert(st!=AW_LR_FOUND);
        memcpy(from,a,sizeof(from));
        if(st==AW_LR_PARTIAL){   /* up to the wall, inside the corridor */
            for(i=0;i<s.points;i++)assert(AW_LocalCorridorOff(&s,s.route[i][0],s.route[i][1])<=AW_LR_CORRIDOR_HALF);
            route_walkable();
            memcpy(from,s.route[s.points-1],sizeof(from));
            assert(from[0]+HX<=96);
            st=plan(from,g,0,8,AW_LocalSize(k),NULL,0);said("  and from its end",st);
        }
        printf("    the wall: %s, blocker %d, from %.1f %.1f %.1f to %.1f %.1f\n",AW_LocalKindName(s.wall_kind),
               s.wall_blocker,s.wall_from[0],s.wall_from[1],s.wall_from[2],s.wall_to[0],s.wall_to[1]);
        assert(st==AW_LR_NONE && s.closed[AW_LR_CORRIDOR]>0 && !s.spent);
        assert(s.wall_kind==AW_LR_SOLID && s.wall_blocker==20);
        assert(s.wall_from[0]+HX<=96 && s.wall_to[0]+HX>96 && fabs(s.wall_from[1])<=AW_LR_CORRIDOR_HALF);
        assert(fabs(s.wall_from[2]-HZ)<0.2f);
        for(i=0;i<s.cells;i++)   /* nothing stood on out of the corridor */
            if(s.flags[i]&1)assert(AW_LocalCorridorOff(&s,s.ox+(float)(i%s.size)*s.step,
                                                       s.oy+(float)(i/s.size)*s.step)<=AW_LR_CORRIDOR_HALF);
    }
    corr_half=0;world_clear();
}
/* 40. a rock on a land leg, 40 across: gone round inside the corridor, the same route with it as without it (and with
 *     swims on and no water anywhere); a plan begun outside the corridor walks back into it */
static void corridor_keeps_a_short_detour(void){
    float a[3]={0,0,HZ},g[3]={200,0,HZ},route[AW_LR_POINTS][3],off[3]={0,100,HZ};int st,points,k;
    world_clear();
    w.solid[0].x0=90;w.solid[0].x1=110;w.solid[0].y0=-20;w.solid[0].y1=20;w.solid[0].top=120;w.solids=1;
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("a rock on a land leg, no corridor",st);
    assert(st==AW_LR_FOUND && s.points>=3);
    route_walkable();
    points=s.points;memcpy(route,s.route,sizeof(route));
    corr_a[0]=a[0];corr_a[1]=a[1];corr_b[0]=g[0];corr_b[1]=g[1];corr_half=AW_LR_CORRIDOR_HALF;
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("a rock on a land leg, its corridor",st);
    assert(st==AW_LR_FOUND && s.points==points && !memcmp(route,s.route,sizeof(float)*3*(size_t)points));
    for(k=0;k<s.points;k++)assert(AW_LocalCorridorOff(&s,s.route[k][0],s.route[k][1])<=AW_LR_CORRIDOR_HALF);
    swim_on=1;swim_surface=-1000;   /* swims on, no water: the land as before */
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("a rock on a land leg, swims on",st);
    assert(st==AW_LR_FOUND && s.points==points && !memcmp(route,s.route,sizeof(float)*3*(size_t)points));
    assert(s.swim_steps==0);
    swim_on=0;
    st=plan(off,g,0,8,AW_LR_SIZE1,NULL,0);said("begun 100 off the line: back into it",st);
    assert(st==AW_LR_FOUND);
    for(k=1;k<s.points;k++)   /* every point nearer the line than the one before, or inside the corridor */
        assert(AW_LocalCorridorOff(&s,s.route[k][0],s.route[k][1])<=AW_LR_CORRIDOR_HALF ||
               AW_LocalCorridorOff(&s,s.route[k][0],s.route[k][1])<AW_LocalCorridorOff(&s,s.route[k-1][0],
                                                                                       s.route[k-1][1]));
    route_walkable();
    corr_half=0;world_clear();
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 round 2 (the review of 30e2c3b714). 41. a deep crossing: the player swimming 4 under
 *     the surface of a sea 700 deep, the point 200 east on the water. Every step's floor probe finds no floor in its
 *     range (AW_LR_DROP) and, as the engine's lr_floor, writes neither its height nor its normal; the swim's step takes
 *     the swim height then (judge passes it to swim_step: up to 30e2c3b714 the unset height was passed, and not read).
 *     Swum across at his depth; without swims no way */
static void deep_crossing(void){
    float a[3]={0,0,696},g[3]={200,0,700},z=-12345,nz=-6789;int st,swum,entries,k,bl;
    world_clear();w.sea=1;w.sea_z=700;
    assert(floor_probe(NULL,8,0,a[2]+9,a[2]-17.5f,&z,&nz,&bl)==AW_LR_DROP && z==-12345 && nz==-6789);
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("a deep crossing: no swims",st);
    assert(st==AW_LR_NONE && s.closed[AW_LR_DROP]>0 && s.swim_steps==0);
    swim_on=1;swim_surface=w.sea_z;w.drops=0;
    st=plan(a,g,0,8,AW_LR_SIZE1,NULL,0);said("a deep crossing: swum at his depth",st);
    assert(st==AW_LR_FOUND && s.swim && fabs(s.swim_z-a[2])<0.01f && s.swim_steps>0 && s.swim_entries==0);
    assert(w.drops>0);
    route_swimmable(&swum,&entries);
    assert(entries==0 && swum>=1);
    for(k=0;k<s.points;k++)assert(fabs(s.route[k][2]-a[2])<0.2f);
    assert(fabs(s.route[s.points-1][0]-g[0])<=8);
    swim_on=0;world_clear();
}
/* 42. the feet: SV_CheckWater gives waterlevel 2 only with the point of his feet in water as well as the box's middle
 *     (sv_phys.c). A layer of water 10 deep at the surface over a dry gap (the bed far under it): the middle in it at the
 *     swim height, the feet in the gap, so he does not swim there and no step is swum (up to 30e2c3b714 the middle alone
 *     was asked, and it was swum across); with the layer 20 deep, his feet in it too, swum across */
static void water_layer(void){
    float a[3]={0,0,36},g[3]={100,0,40};int st;
    world_clear();w.sea=1;w.sea_z=40;w.sea_layer=1;w.sea_bottom=30;
    swim_on=1;swim_surface=w.sea_z;
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("a layer of water, feet in the gap",st);
    assert(st==AW_LR_NONE && s.swim_steps==0 && !(s.flags[(AW_LR_SIZE0/2)*AW_LR_SIZE0+AW_LR_SIZE0/2]&64));
    w.sea_bottom=20;
    st=plan(a,g,0,8,AW_LR_SIZE0,NULL,0);said("a layer of water, feet in it",st);
    assert(st==AW_LR_FOUND && s.swim_steps>0 && fabs(s.swim_z-a[2])<0.01f);
    swim_on=0;world_clear();
}
/* 43. rule 4's middle of a swimmer's step (aw_localroute.h SWIMS: a step with a swum end), on a made-up io answering
 *     each probe by where it is asked, so that the floor probe and the water probe can disagree (in the engine
 *     lr_floor's WATER is water, slime or lava; lr_water's water is water or slime). The player swims at 0 0, height 0
 *     (deep water: his feet and middle in it); the bank's point east of him, 8 away, stands 8.5 higher (past the step
 *     height less a kept height's 1/16, so rule 4 probes the middle at 4 0); every other step solid. The middle's floor
 *     says liquid: it holds up the step only where he swims there (the same check as a swum point's, at the higher of
 *     its floor and the lower end's height); up to 30e2c3b714 any liquid floor did */
static struct {float mid_z,wet_lo,wet_hi;long mids;} wm;
static int wm_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    float at;
    (void)context;
    *blocker=-1;
    if(fabs(y)>0.01f || (fabs(x-8)>0.01f && fabs(x-4)>0.01f)){*blocker=0;return AW_LR_SOLID;}
    if(fabs(x-4)<0.01f)wm.mids++;
    at=fabs(x-8)<0.01f?8.5f:wm.mid_z;
    if(at<bottom)return AW_LR_DROP;
    if(at>top){*blocker=0;return AW_LR_SOLID;}
    *z=at;*nz=1;
    return fabs(x-8)<0.01f?AW_LR_OPEN:AW_LR_WATER;
}
static int wm_sweep(void *context,const float a[3],const float b[3],int *blocker){return 1;}
static int wm_water(void *context,float x,float y,float z){
    if(fabs(y)>0.01f)return 0;
    if(fabs(x)<0.01f)return z<1;                                   /* where he swims */
    return fabs(x-4)<0.01f && z>=wm.wet_lo && z<wm.wet_hi;          /* the middle's water, if any */
}
static const aw_lr_io_t wm_io={NULL,wm_floor,wm_sweep,wm_water};
static void wet_midpoint(void){
    static const struct {const char *name;float mid_z,wet_lo,wet_hi;int found;} cases[]={
        {"a swimmer's middle: lava",4.25f,0,0,0},                    /* liquid, no water at all */
        {"a swimmer's middle: water",4.25f,-100,5,1},                /* the control: swum */
        {"a swimmer's middle: a bed dry raised",6,-100,3,0},         /* water at his level, dry at the bed's height */
        {"a swimmer's middle: feet dry",4.25f,0,5,0}};               /* the middle wet, the feet's point not */
    float a[3]={0,0,0},g[3]={8,0,8.5f};int st,k;
    plan_io=&wm_io;swim_on=1;swim_surface=1;
    for(k=0;k<(int)(sizeof(cases)/sizeof(cases[0]));k++){
        wm.mid_z=cases[k].mid_z;wm.wet_lo=cases[k].wet_lo;wm.wet_hi=cases[k].wet_hi;wm.mids=0;
        st=plan(a,g,0,2,AW_LR_SIZE0,NULL,0);said(cases[k].name,st);
        assert(s.swim && (s.flags[(AW_LR_SIZE0/2)*AW_LR_SIZE0+AW_LR_SIZE0/2]&64) && wm.mids>=1);   /* rule 4 asked it */
        if(cases[k].found)assert(st==AW_LR_FOUND && s.swim_steps>=1);
        else assert(st==AW_LR_NONE && s.closed[AW_LR_WATER]==1 && s.swim_steps==0);
    }
    plan_io=&io;swim_on=0;world_clear();
}
/* WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES), the ground given where the box's middle stands. BEND: a floor
 * round an inner corner at 0 0 (x under 0, or y under 0), along its inside a strip LW_STRIP wide too steep to stand on
 * (upright 0.67), past that nothing (BANK 1: a floor 30 down there instead). NARROW: a way 8 wide along y 0, steep on both
 * sides, and one place on it, x 43 to 47, too steep: no other way; 2: open flat floor behind it, at x under 0 */
static struct {int narrow,bank;} lw;
#define LW_STRIP 8.0f
static int lw_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    float h=0,up=1,d;
    (void)context;*blocker=-1;
    if(lw.narrow==2 && x<0)d=0;   /* the open floor */
    else if(lw.narrow){
        d=(float)fabs(y)-4.1f;
        if(d>LW_STRIP)return AW_LR_DROP;
        if(d>0){h=-d;up=.67f;}
        else if(x>43 && x<47){h=-1;up=.67f;}
    }else{
        d=x<y?x:y;
        if(d>LW_STRIP){if(!lw.bank)return AW_LR_DROP;h=-30;}
        else if(d>0){h=-d*1.1f;up=.67f;}
    }
    if(h<bottom)return AW_LR_DROP;
    if(h>top)return AW_LR_SOLID;
    *z=h;*nz=up;
    return AW_LR_OPEN;
}
static int lw_sweep(void *context,const float a[3],const float b[3],int *blocker){
    (void)context;(void)a;(void)b;(void)blocker;return 1;
}
static const aw_lr_io_t lw_io={NULL,lw_floor,lw_sweep,NULL};
/* the places of the route that are a ledge, looked at every half unit */
static int ledges_on(const float (*r)[3],int n){
    int k,i,bad=0;float z;
    for(k=0;k+1<n;k++)for(i=0;i<=200;i++){
        float f=(float)i/200;
        if(AW_LocalLedge(&lw_io,r[k][0]+(r[k+1][0]-r[k][0])*f,r[k][1]+(r[k+1][1]-r[k][1])*f,0,&z,NULL))bad++;
    }
    return bad;
}
/* the route walked as aw_interact.c walks it, SPEED a frame, straight at the steering point: how far over the strip (or
 * past it) he came, 0 never; BEND 0: the bends cut as up to v0.0.78. *FRAMES to its end (-1: never) */
static float ledges_from(const float from[3],const float (*r)[3],int n,float speed,int bend,int *frames_out){
    float at[3],to[3],along,off,l,d,bad=0;int seg=0,k;
    memcpy(at,from,sizeof(at));
    for(k=0;k<2000;k++){
        if(AW_LocalFollow(r,n,at,&seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off)==AW_LR_FOLLOW_END){*frames_out=k;return bad;}
        if(bend)AW_LocalBend(&lw_io,r,n,seg,at,to,NULL);
        l=(float)sqrt((to[0]-at[0])*(to[0]-at[0])+(to[1]-at[1])*(to[1]-at[1]));
        if(l<0.01f)break;
        at[0]+=(to[0]-at[0])/l*speed;at[1]+=(to[1]-at[1])/l*speed;
        d=at[0]<at[1]?at[0]:at[1];
        if(d>bad)bad=d;
    }
    *frames_out=-1;
    return bad;
}
static float ledges_walked(const float (*r)[3],int n,float speed,int bend,int *frames_out){
    return ledges_from(r[0],r,n,speed,bend,frames_out);
}
static void ledges(void){
    static const float straight[2][3]={{-40,-6,0},{60,-6,0}};static const float beside[3]={-4,16,0};
    static const float strip[3][3]={{-9,60,0},{-1,-1,0},{60,-9,0}};   /* a bend right at the corner */
    float a[3]={0,0,0},g[3]={0,0,0},z,d,cut=0,kept=0;int i,j,k,st,most=0,plans=0,frames,probes=0;long traces=0;
    plan_io=&lw_io;memset(&lw,0,sizeof(lw));
    assert(AW_LocalLedge(&lw_io,-5,50,0,&z,&traces)==0 && z==0 && traces==1);        /* the floor: one probe */
    assert(AW_LocalLedge(&lw_io,4,50,0,&z,NULL)==1);                                  /* the strip: he slides off */
    assert(AW_LocalFloor(&lw_io,-5,50,0,&z)==0 && z==0 && AW_LocalFloor(&lw_io,4,50,0,&z)==1);   /* the fight's reading */
    assert(!AW_LocalOneWay(0,-8,0) && AW_LocalOneWay(0,-9,0));                        /* a step down, and more than one */
    assert(!AW_LocalOneWay(0,-14,6) && AW_LocalOneWay(0,-15,6) && !AW_LocalOneWay(0,30,2));   /* over a run; up */
    assert(AW_LocalLedge(&lw_io,30,50,0,&z,NULL)==1);                                 /* nothing under him */
    assert(AW_LocalLedge(&lw_io,4,50,-10,&z,NULL)==0);   /* under it, the strip a slope up: it lets him no farther */
    lw.bank=1;
    assert(AW_LocalLedge(&lw_io,4,50,0,&z,NULL)==0);                                  /* a bank down to a floor */
    lw.bank=0;
    /* every offset of the lattice from the corner: no route over a ledge, whatever the lattice's points miss */
    for(i=0;i<8;i++)for(j=0;j<8;j++){
        a[0]=-20-(float)i;a[1]=90+(float)j;g[0]=90;g[1]=-20;
        st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);
        assert(st==AW_LR_FOUND && s.ledge_kept==0);
        if(ledges_on((const float (*)[3])s.route,s.points)){said("a ledge on its route",st);assert(0);}
        /* walked at 2, 3 and 4 units a frame: the route may run along the strip's very edge, so the bend's least cut
         * (AW_LR_BEND_LOOK) may touch it, by less than a unit; with the bends cut as before, twice that */
        for(k=2;k<5;k++){
            d=ledges_walked((const float (*)[3])s.route,s.points,(float)k,1,&frames);assert(frames>0);
            if(d>kept)kept=d;
            d=ledges_walked((const float (*)[3])s.route,s.points,(float)k,0,&frames);assert(frames>0);
            if(d>cut)cut=d;
        }
        if(s.again)plans++;
        if(s.again>most)most=s.again;
        if((int)s.ck_traces>probes)probes=(int)s.ck_traces;
    }
    said("round a corner over nothing",st);
    printf("aga_localroute_test: %-34s %.2f over the strip at most, %.2f with the bends cut as before\n","ledges walked",
           kept,cut);
    assert(kept<1.0f && cut>1.5f);
    printf("aga_localroute_test: %-34s 64 offsets: %d searched again (at most %d times), at most %d probes for the route\n",
           "ledges",plans,most,probes);
    /* a bend at the corner itself, no plan's: cut well over the strip as before, close round it now */
    for(k=2;k<5;k++){
        d=ledges_walked(strip,3,(float)k,0,&frames);assert(frames>0);
        kept=ledges_walked(strip,3,(float)k,1,&frames);assert(frames>0);
        printf("aga_localroute_test: %-34s %.2f over the strip, %.2f with the bend cut as before\n","a bend at its corner",kept,d);
        assert(d>1.5f && kept<1.0f);
    }
    /* back to a straight route from 22 beside it (a fight took him there), the corner between: straight at the steering point
     * he goes over the strip; the way back looked at, he comes to the line first */
    for(k=2;k<5;k++){
        d=ledges_from(beside,straight,2,(float)k,0,&frames);assert(frames>0);
        kept=ledges_from(beside,straight,2,(float)k,1,&frames);assert(frames>0);
        printf("aga_localroute_test: %-34s %.2f over the strip, %.2f straight at the steering point as before\n",
               "back to the route",kept,d);
        assert(d>1.5f && kept<1.0f);
    }
    /* on the line of a straight stretch nothing is probed */
    traces=0;a[0]=0;a[1]=-6-AW_LR_BEND_OFF+.1f;g[0]=12;g[1]=-6;
    assert(!AW_LocalBend(&lw_io,straight,2,0,a,g,&traces) && traces==0 && g[0]==12);
    /* a bank down to a floor: no ledge, nothing searched again */
    lw.bank=1;a[0]=-23;a[1]=93;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("round a bank",st);
    assert(st==AW_LR_FOUND && s.again==0 && s.ledge_kept==0);
    /* the only way over one: the walk is not refused for it, the route is the one there was */
    memset(&lw,0,sizeof(lw));lw.narrow=1;a[0]=0;a[1]=0;g[0]=100;g[1]=0;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("the only way over a ledge",st);
    assert(st==AW_LR_FOUND && s.again>0 && s.ledge_kept>0 && s.route[s.points-1][0]>=92);
    /* the same with an open floor behind him: the search made again goes all over it and spends the plan's probes before it
     * has any way. The route there was is kept, without a probe more, and it is a whole one: its probes were not spent */
    lw.narrow=2;
    st=plan(a,g,1,8,AW_LR_SIZE0,NULL,0);said("the only way, an open floor behind",st);
    assert(st==AW_LR_FOUND && s.replay && !s.spent && s.ledge_kept>0 && s.route[s.points-1][0]>=92);
    assert(s.traces-s.ck_traces>=s.limit);                                            /* it was spent on the way */
    {   /* that last search takes no probe of its own: with no step judged before it there is no way */
        void *block=malloc(AW_LocalSearchBytes(AW_LR_SIZE0));
        assert(block);
        AW_LocalSearchBegin(&s,block,AW_LR_SIZE0,AW_LR_STEP,a,g,1,8,&lw_io,NULL,0);
        s.replay=1;
        assert(AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES)==AW_LR_NONE && !s.traces && !s.stood);
        free(block);
    }
    memset(&lw,0,sizeof(lw));plan_io=&io;
}
/* ---- a line of places (WALK-STUCK-NEAREST-ROAD-77, aw_localroute.h A LINE) ---- */
static aw_lr_line_t ln;static int ln_calls;
static int line(const aw_lr_io_t *on,const float (*way)[3],int points,float reach,float level,int walked,int swim){
    static unsigned char marks[4];
    memset(marks,(walked?AW_LR_LINE_WALKED:0)|(swim?AW_LR_LINE_SWIM:0),sizeof(marks));
    long was;
    AW_LocalLineBegin(&ln,on,way,walked || swim?marks:NULL,points,reach,level);
    for(ln_calls=0;ln.state==AW_LR_RUNNING;ln_calls++){
        was=ln.traces;AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES);
        assert(ln.traces-was<AW_LR_FRAME_TRACES+AW_LR_LINE_PROBES && ln_calls<1000);
        if(ln.traces-was-AW_LR_FRAME_TRACES>most_over)most_over=ln.traces-was-AW_LR_FRAME_TRACES;
    }
    {   /* a step at a time: none takes more than it may, and the line ends the same */
        aw_lr_line_t one;
        AW_LocalLineBegin(&one,on,way,walked || swim?marks:NULL,points,reach,level);
        while(one.state==AW_LR_RUNNING){was=one.traces;AW_LocalLineRun(&one,1);assert(one.traces-was<=AW_LR_LINE_PROBES);}
        assert(!memcmp(&one,&ln,sizeof(one)));
    }
    return ln.state==AW_LR_FOUND;
}
#define LINE(w,points) (const float (*)[3])(w),(points)
#define ON_FLOOR AW_LR_STEP_HEIGHT
static void line_of_places(void){
    static const float corner[3][3]={{0,0,HZ},{60,0,HZ},{60,80,HZ}};float a[2][3],b[2][3];
    /* flat ground, round a corner; the box ends on the last place */
    world_clear();
    assert(line(&io,LINE(corner,3),0,ON_FLOOR,0,0) && ln.k==2 && fabs(ln.at[0]-60)<.01f && fabs(ln.at[1]-80)<.01f);
    assert(ln_calls>1);
    /* a rope over the second stretch closes it there; gone round, the rest is open */
    w.ropes=1;w.rope[0].a[0]=40;w.rope[0].a[1]=40;w.rope[0].b[0]=80;w.rope[0].b[1]=40;w.rope[0].z=20;
    assert(!line(&io,LINE(corner,3),0,ON_FLOOR,0,0) && ln.k==1 && ln.kind==AW_LR_SOLID && ln.blocker==40 && ln.stands);
    assert(ln.at[1]>20 && ln.at[1]<40 && fabs(ln.from[0]-60)<.01f && fabs(ln.from[1])<.01f && ln.off==0 && !ln.ledge);
    assert(line(&io,LINE(corner,3),0,ON_FLOOR,1,0)==0);          /* walked the other way or not */
    AW_LocalLineFrom(&ln,2);assert(ln.state==AW_LR_FOUND);
    AW_LocalLineBegin(&ln,&io,(const float (*)[3])corner,NULL,3,0,ON_FLOOR);AW_LocalLineFrom(&ln,1);
    while(AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES)==AW_LR_RUNNING);
    assert(ln.state==AW_LR_NONE && ln.k==1);
    /* each way by its own marks: a walk went the second this way, so what lies over it is not looked at, and the first is;
     * the other way about the first is not and the second closes. Where the last one is open, the line is */
    {
        static const unsigned char second[2]={0,AW_LR_LINE_OPEN},first[2]={AW_LR_LINE_OPEN,0},both[2]={1,1};
        AW_LocalLineBegin(&ln,&io,(const float (*)[3])corner,second,3,0,ON_FLOOR);
        while(AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES)==AW_LR_RUNNING);
        assert(ln.state==AW_LR_FOUND && ln.traces>8 && AW_LocalLineMarks(&ln)==0);
        AW_LocalLineBegin(&ln,&io,(const float (*)[3])corner,first,3,0,ON_FLOOR);
        while(AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES)==AW_LR_RUNNING);
        assert(ln.state==AW_LR_NONE && ln.k==1 && ln.kind==AW_LR_SOLID && fabs(ln.from[0]-60)<.01f && fabs(ln.from[1])<.01f);
        AW_LocalLineBegin(&ln,&io,(const float (*)[3])corner,both,3,0,ON_FLOOR);
        assert(AW_LocalLineMarks(&ln)==AW_LR_LINE_OPEN && AW_LocalLineRun(&ln,1)==AW_LR_FOUND && !ln.traces);
    }
    /* a bridge over a street: the street under it, the deck along it; the street does not lead to a place on the deck
     * over it, nor the deck's edge down to the street */
    world_clear();
    w.solids=1;w.solid[0].kind=1;w.solid[0].stand=1;w.solid[0].x0=40;w.solid[0].x1=160;w.solid[0].y0=-20;w.solid[0].y1=20;
    w.solid[0].bottom=60;w.solid[0].top=64;
    a[0][0]=0;a[1][0]=100;b[0][0]=60;b[1][0]=140;a[0][1]=a[1][1]=b[0][1]=b[1][1]=0;a[0][2]=a[1][2]=HZ;b[0][2]=b[1][2]=64+HZ;
    assert(line(&io,LINE(a,2),0,ON_FLOOR,0,0) && line(&io,LINE(b,2),0,ON_FLOOR,0,0));
    memcpy(a[1],b[1],sizeof(a[1]));
    assert(!line(&io,LINE(a,2),0,ON_FLOOR,0,0) && !ln.k && ln.off==-64 && ln.kind==AW_LR_RISE);
    assert(!line(&io,LINE(a,2),20,AW_LR_LEVEL,0,0) && ln.off==-64 && line(&io,LINE(a,2),20,-1,0,0));
    memcpy(b[1],b[0],sizeof(b[1]));b[1][0]=0;b[1][2]=HZ;
    assert(!line(&io,LINE(b,2),0,ON_FLOOR,0,0) && ln.kind==AW_LR_DROP && ln.at[0]>30 && ln.off==0);
    /* a step the walk takes, up and down; one it does not take, neither way */
    for(b[0][2]=8;b[0][2]<13;b[0][2]+=4){
        float up=b[0][2];int k,open;
        world_clear();w.ground=G_TERRACE;w.ter_x=30;w.ter_h=up;w.ramp_y0=500;w.ramp_y1=501;
        a[0][0]=0;a[1][0]=60;a[0][2]=HZ;a[1][2]=HZ+up;
        for(k=0;k<2;k++){
            open=line(&io,LINE(a,2),0,ON_FLOOR,1,0);
            assert(open==(up<=AW_LR_STEP_HEIGHT));
            memcpy(corner[0]==a[0]?a[0]:b[1],a[0],sizeof(a[0]));memcpy(a[0],a[1],sizeof(a[0]));memcpy(a[1],b[1],sizeof(a[1]));
        }
    }
    /* off a dock into the water where a walk swam, never back up the dock: open one way, shut the other */
    world_clear();w.ground=G_TERRACE;w.ter_x=30;w.ter_h=44;w.ramp_y0=500;w.ramp_y1=501;w.sea=1;w.sea_z=36;
    a[0][0]=60;a[1][0]=-40;a[0][2]=44+HZ;a[1][2]=35;
    assert(line(&io,LINE(a,2),0,ON_FLOOR,0,1) && ln.at[2]==35);
    assert(!line(&io,LINE(a,2),0,ON_FLOOR,0,0));                 /* not where none swam */
    {   /* only on the way that was swum */
        static const unsigned char dry[2]={AW_LR_LINE_SWIM,0},wet[2]={0,AW_LR_LINE_SWIM};float o[3][3];
        memcpy(o[0],a[0],sizeof(o[0]));memcpy(o[1],a[0],sizeof(o[1]));o[1][0]=50;memcpy(o[2],a[1],sizeof(o[2]));
        AW_LocalLineBegin(&ln,&io,(const float (*)[3])o,dry,3,0,ON_FLOOR);
        while(AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES)==AW_LR_RUNNING);
        assert(ln.state==AW_LR_NONE && ln.k==1);
        AW_LocalLineBegin(&ln,&io,(const float (*)[3])o,wet,3,0,ON_FLOOR);
        while(AW_LocalLineRun(&ln,AW_LR_FRAME_TRACES)==AW_LR_RUNNING);
        assert(ln.state==AW_LR_FOUND);
    }
    memcpy(b[0],a[1],sizeof(b[0]));memcpy(b[1],a[0],sizeof(b[1]));
    assert(!line(&io,LINE(b,2),0,ON_FLOOR,1,1) && ln.stands && ln.kind==AW_LR_SOLID && ln.at[2]==35 && ln.at[0]>0);
    /* his feet in the water as well as his middle, where he sets out and at each step (water_layer, above): a layer of
     * water over a dry gap is not swum; one deep enough for both is */
    w.sea_layer=1;w.sea_bottom=26;
    assert(!line(&io,LINE(a,2),0,ON_FLOOR,0,1) && ln.stands && ln.at[0]>-10 && ln.at[0]<40);
    w.sea_bottom=19;assert(line(&io,LINE(a,2),0,ON_FLOOR,0,1) && ln.at[2]==35);
    world_clear();w.sea=1;w.sea_z=40;w.sea_layer=1;w.sea_bottom=30;
    a[0][0]=0;a[1][0]=100;a[0][2]=a[1][2]=36;
    assert(!line(&io,LINE(a,2),0,ON_FLOOR,0,1) && !ln.stands);
    w.sea_bottom=20;assert(line(&io,LINE(a,2),0,ON_FLOOR,0,1) && ln.at[2]==36);
    /* in deep water: up a slope he swims, a step's height a step; not straight up */
    world_clear();w.sea=1;w.sea_z=200;
    a[0][0]=0;a[1][0]=40;a[0][2]=60;a[1][2]=90;
    assert(line(&io,LINE(a,2),0,ON_FLOOR,1,1) && ln.at[2]==90);
    a[1][0]=8;assert(!line(&io,LINE(a,2),0,ON_FLOOR,1,1) && ln.kind==AW_LR_RISE && ln.off==-30);
    /* ground not loaded is not shut: said as that */
    world_clear();w.unloaded=1;w.unloaded_x=30;
    assert(!line(&io,LINE(corner,3),0,ON_FLOOR,0,0) && ln.kind==AW_LR_UNLOADED && ln.stands && ln.at[0]>20);
    w.unloaded_x=-9;assert(!line(&io,LINE(corner,3),0,ON_FLOOR,0,0) && ln.kind==AW_LR_UNLOADED && !ln.stands);
    /* the last place within reach before what stands on it (a door in its wall), no nearer */
    world_clear();w.solids=1;w.solid[0].x0=50;w.solid[0].x1=90;w.solid[0].y0=-90;w.solid[0].y1=30;w.solid[0].top=200;
    assert(line(&io,LINE(corner,2),24,AW_LR_LEVEL,0,0) && !line(&io,LINE(corner,2),4,AW_LR_LEVEL,0,0) && ln.blocker==20);
    /* no one stands at its start: in a wall */
    a[0][0]=70;a[1][0]=200;a[0][2]=a[1][2]=HZ;
    assert(!line(&io,LINE(a,2),0,ON_FLOOR,0,0) && !ln.stands && ln.kind==AW_LR_SOLID && ln.at[0]==70);
    /* a ledge between two steps (a way 8 wide with a steep place on it): looked at where no walk stood */
    memset(&lw,0,sizeof(lw));lw.narrow=1;
    a[0][0]=0;a[1][0]=88;a[0][2]=a[1][2]=0;
    assert(!line(&lw_io,LINE(a,2),0,ON_FLOOR,0,0) && ln.ledge && ln.at[0]<44 && line(&lw_io,LINE(a,2),0,ON_FLOOR,1,0));
    memset(&lw,0,sizeof(lw));
    world_clear();
    printf("aga_localroute_test: %-34s ok\n","a line of places");
}
/* flat open ground at 19 where the box stands, but not known where GAP says so: 1 at x 2 alone, 2 at y past 9 (beside the
 * line: where the floor at x 2 is too steep, STEEP its normal, 0 none, a ledge is looked for round it), 3 the same, and
 * nothing at y under -9. SET its normal where he sets out, at x 0; POST 1: the steep floor at 8 0 alone instead */
static struct {int gap,post;float steep,set;} uk;
static int uk_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    (void)context;*blocker=-1;
    if(uk.gap==1?fabs(x-2)<.5f:uk.gap && y>9)return AW_LR_UNLOADED;
    if(uk.gap==3 && y<-9)return AW_LR_DROP;
    if(bottom>19)return AW_LR_DROP;
    if(top<19)return AW_LR_SOLID;
    *z=19;*nz=fabs(x)<.5f?uk.set:uk.steep>0 && (uk.post?fabs(x-8)<.5f && fabs(y)<.5f:fabs(x-2)<.5f)?uk.steep:1;
    return AW_LR_OPEN;
}
static const aw_lr_io_t uk_io={NULL,uk_floor,lw_sweep,NULL};
static void line_not_known(void){
    static const float way[2][3]={{0,0,19},{8,0,19}};float z;int k;
    memset(&uk,0,sizeof(uk));uk.set=1;
    assert(line(&uk_io,LINE(way,2),0,ON_FLOOR,0,0));
    /* not loaded where a ledge is looked for, or only beside a floor too steep to stand on: not known, whatever the rest
     * is; a ledge seen is one. Where a walk stood on both ends nobody looks */
    for(k=1;k<4;k++){
        uk.gap=k;uk.steep=k>1?.5f:0;
        assert(!line(&uk_io,LINE(way,2),0,ON_FLOOR,0,0) && ln.stands && ln.kind==(k==3?AW_LR_DROP:AW_LR_UNLOADED));
        assert(ln.ledge==(k==3) && line(&uk_io,LINE(way,2),0,ON_FLOOR,1,0));
    }
    /* those who walk by it take it for none, as before */
    uk.gap=1;uk.steep=0;assert(!AW_LocalLedge(&uk_io,2,0,19,&z,NULL) && AW_LocalFloor(&uk_io,2,0,19,&z)==-1);
    /* he sets out from a floor he stands on: not from one he slides on */
    for(k=0;k<3;k++){
        memset(&uk,0,sizeof(uk));uk.set=k==0?.5f:k==1?AW_LR_WALKABLE_Z-.001f:AW_LR_WALKABLE_Z;
        assert(line(&uk_io,LINE(way,2),0,ON_FLOOR,0,0)==(k==2) && ln.stands==(k==2) && (k==2 || ln.kind==AW_LR_STEEP));
        assert(line(&uk_io,LINE(way,2),0,ON_FLOOR,1,0)==(k==2));
    }
    printf("aga_localroute_test: %-34s ok\n","a line over ground not known");
}
/* A search's end is up to 6 from its goal: the way it found is one to its goal only where the rest is open, which the line
 * judges from that end on; shut, the same search goes on to another */
static void search_not_there(void){
    static const float way[2][3]={{0,0,HZ},{20,0,HZ}};static const unsigned char walked[1]={AW_LR_LINE_WALKED};
    float a[3]={0,0,HZ},g[3]={5,0,HZ},at[3];int k,st;
    world_clear();
    st=plan(a,g,1,4,AW_LR_SIZE0,NULL,0);assert(st==AW_LR_FOUND && s.points==1 && s.length==0);   /* where he stands */
    assert(AW_LocalSearchNotThere(&s) && s.state==AW_LR_RUNNING && !s.again);
    while((st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES))==AW_LR_RUNNING);
    assert(st==AW_LR_FOUND && s.points==2 && s.route[1][0]==8 && s.route[1][1]==0);              /* the point past it */
    assert(AW_LocalSearchNotThere(&s));
    while((st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES))==AW_LR_RUNNING);
    assert(st!=AW_LR_FOUND && s.not_ends==2 && !AW_LocalSearchNotThere(&s));                     /* no third one in reach */
    /* the goal in the middle of four points: each of them once, and no more */
    g[0]=g[1]=4;
    for(k=0;;k++){
        if(!k)st=plan(a,g,1,4,AW_LR_SIZE0,NULL,0);
        else while((st=AW_LocalSearchRun(&s,AW_LR_FRAME_TRACES))==AW_LR_RUNNING);
        if(st!=AW_LR_FOUND || !AW_LocalSearchNotThere(&s))break;
    }
    assert(k==AW_LR_NOT_ENDS && s.not_ends==AW_LR_NOT_ENDS && st!=AW_LR_FOUND);
    /* the line on from such an end: judged from there, looked at for ledges though a walk came the other way; where he
     * stood at the place before stays */
    AW_LocalLineBegin(&ln,&io,way,walked,2,0,ON_FLOOR);
    while(!ln.stands)AW_LocalLineRun(&ln,1);
    at[0]=16;at[1]=3;at[2]=HZ;AW_LocalLineAt(&ln,at);assert(ln.at[0]==16 && ln.from[0]==0 && ln.round && !ln.k);
    while(AW_LocalLineRun(&ln,1)==AW_LR_RUNNING);
    assert(ln.state==AW_LR_FOUND && ln.k==1 && !ln.round && ln.at[0]==20 && ln.at[1]==0);
    w.ropes=1;w.rope[0].a[0]=18;w.rope[0].a[1]=-90;w.rope[0].b[0]=18;w.rope[0].b[1]=90;w.rope[0].z=20;
    AW_LocalLineBegin(&ln,&io,way,walked,2,0,ON_FLOOR);while(!ln.stands)AW_LocalLineRun(&ln,1);
    AW_LocalLineAt(&ln,at);while(AW_LocalLineRun(&ln,1)==AW_LR_RUNNING);
    assert(ln.state==AW_LR_NONE && ln.kind==AW_LR_SOLID && ln.k==0 && ln.from[0]==0);
    memset(&uk,0,sizeof(uk));uk.set=1;uk.gap=1;
    {
        static const float over[2][3]={{0,0,19},{8,0,19}};
        AW_LocalLineBegin(&ln,&uk_io,over,walked,2,0,ON_FLOOR);while(!ln.stands)AW_LocalLineRun(&ln,1);
        at[0]=at[1]=0;at[2]=19;AW_LocalLineAt(&ln,at);while(AW_LocalLineRun(&ln,1)==AW_LR_RUNNING);
        assert(ln.state==AW_LR_NONE && ln.kind==AW_LR_UNLOADED);
    }
    /* a route past a floor too steep to stand on, the ground on its way there not loaded between two steps: found as
     * before, and said */
    plan_io=&uk_io;memset(&uk,0,sizeof(uk));uk.set=uk.post=1;uk.steep=.5f;a[2]=19;g[0]=16;g[1]=0;g[2]=19;
    st=plan(a,g,1,4,AW_LR_SIZE0,NULL,0);assert(st==AW_LR_FOUND && s.steeps && !s.unlooked);
    uk.gap=1;st=plan(a,g,1,4,AW_LR_SIZE0,NULL,0);
    assert(st==AW_LR_FOUND && s.steeps && s.unlooked>0 && !s.ledge_kept);
    plan_io=&io;world_clear();
    printf("aga_localroute_test: %-34s ok\n","a search's end beside its goal");
}
int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);   /* every line out before a failed check stops it */
    if(argc>1 && !strcmp(argv[1],"line")){line_of_places();line_not_known();search_not_there();return 0;}
    printf("aga_localroute_test: lattice %d/%d/%d points a side, %.0f/%.0f/%.0f apart, %lu/%lu/%lu bytes here (a long "
           "of %d bytes); %d probes a frame, %ld/%ld/%ld a plan\n",AW_LR_SIZE0,AW_LR_SIZE1,AW_LR_SIZE2,AW_LocalSpacing(0),
           AW_LocalSpacing(1),AW_LocalSpacing(2),AW_LocalSearchBytes(AW_LR_SIZE0),AW_LocalSearchBytes(AW_LR_SIZE1),
           AW_LocalSearchBytes(AW_LR_SIZE2),(int)sizeof(long),AW_LR_FRAME_TRACES,
           AW_LocalPlanTraces(AW_LR_SIZE0,AW_LocalSpacing(0)),AW_LocalPlanTraces(AW_LR_SIZE1,AW_LocalSpacing(1)),
           AW_LocalPlanTraces(AW_LR_SIZE2,AW_LocalSpacing(2)));
    assert(strcmp(AW_LocalKindName(AW_LR_STEEP),"steep")==0);
    open_ground();
    too_steep();
    tree_on_hillside();
    roped_post();
    rocks();
    u_shape();
    fence_corner();
    dead_end();
    walkway_ramp();
    refused_then_reached();
    lip_between_points();
    slope_then_lip();
    another_floor();
    far_and_unloaded();
    failed_approach();
    low_beams();
    floor_below();
    waypoint_cliff();
    slide_down();
    grid_or_local();
    checked_end();
    stop_evidence();
    follow();
    ledges();
    side_walk();
    pocket();
    seyda_rock();
    dock_to_water();
    swim_across();
    corridor_blocks();
    corridor_keeps_a_short_detour();
    deep_crossing();
    water_layer();
    wet_midpoint();
    line_of_places();
    line_not_known();
    search_not_there();
    printf("aga_localroute_test: %-34s %ld probes at most (a step's own: %d at most)\n","a frame past its budget",
           most_over,AW_LR_STEP_PROBES-1);
    puts("aga_localroute_test: ok");
    return 0;
}
