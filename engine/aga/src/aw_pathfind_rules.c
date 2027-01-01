/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_pathfind_rules.c: the rules of the computed route (aw_pathfind.h; DBG-PATHFIND-73), no engine dependencies
 * (tests/aga_pathfind_test.c): the path grid table, the grids joined at the cell borders, the nearest points, the
 * shortest way over the links, OpenMW's straight and past-the-first-point rules, the look ahead that steps the
 * walker aside, and the body's state and when a route point counts (GOTO-POINT-COUNTED-WHILE-BLOCKED-75). */
#include <math.h>
#include <string.h>
#include "aw_pathfind.h"

/* ---- the table ---- */
static unsigned long be32(const unsigned char *p){
    return (unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|p[3];
}
static unsigned be16(const unsigned char *p){return (unsigned)p[0]<<8|p[1];}
static int sbe16(const unsigned char *p){unsigned v=be16(p);return v>=0x8000u?(int)v-0x10000:(int)v;}
int AW_PathGridOpen(FILE *f,long base,long size,aw_pg_file_t *t){
    unsigned char h[AW_PG_HEADER];unsigned long grids,points,links;
    if(!f || !t || size<AW_PG_HEADER || fseek(f,base,SEEK_SET) || fread(h,1,AW_PG_HEADER,f)!=AW_PG_HEADER)return 0;
    if(memcmp(h,"AWPG",4) || be16(h+4)!=1)return 0;
    grids=be32(h+8);points=be32(h+12);links=be32(h+16);
    if(grids>0x100000ul || points>0x1000000ul || links>0x1000000ul)return 0;
    if((unsigned long)size!=AW_PG_HEADER+grids*AW_PG_ROW+points*AW_PG_POINT+links*AW_PG_LINK)return 0;
    t->grids=(long)grids;t->points=(long)points;t->links=(long)links;
    t->rows_at=base+AW_PG_HEADER;
    t->points_at=t->rows_at+t->grids*AW_PG_ROW;
    t->links_at=t->points_at+t->points*AW_PG_POINT;
    return 1;
}
int AW_PathGridRow(FILE *f,const aw_pg_file_t *t,long index,aw_pg_row_t *r){
    unsigned char b[AW_PG_ROW];
    if(index<0 || index>=t->grids || fseek(f,t->rows_at+index*AW_PG_ROW,SEEK_SET) || fread(b,1,AW_PG_ROW,f)!=AW_PG_ROW)
        return 0;
    memcpy(r->map,b,AW_PG_MAP-1);r->map[AW_PG_MAP-1]=0;
    r->cx=sbe16(b+16);r->cy=sbe16(b+18);
    r->first_point=(long)be32(b+20);r->first_link=(long)be32(b+24);
    r->points=(int)be16(b+28);r->links=(int)be16(b+30);
    return r->first_point+r->points<=t->points && r->first_link+r->links<=t->links;
}
/* the rows' order: the map name's bytes, then the cell (tools/path_grid_lut.py row_key) */
static int row_order(const aw_pg_row_t *r,const char *map,int cx,int cy){
    int c=strcmp(r->map,map);
    if(c)return c;
    if(r->cx!=cx)return r->cx<cx?-1:1;
    if(r->cy!=cy)return r->cy<cy?-1:1;
    return 0;
}
long AW_PathGridFindCell(FILE *f,const aw_pg_file_t *t,int cx,int cy,aw_pg_row_t *r){
    long lo=0,hi=t->grids-1,mid;int c;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(!AW_PathGridRow(f,t,mid,r))return -1;
        c=row_order(r,"",cx,cy);
        if(!c)return mid;
        if(c<0)lo=mid+1;else hi=mid-1;
    }
    return -1;
}
long AW_PathGridFindMap(FILE *f,const aw_pg_file_t *t,const char *map,aw_pg_row_t *r){
    long lo=0,hi=t->grids,mid;
    if(!map || !map[0] || strlen(map)>=AW_PG_MAP)return -1;
    while(lo<hi){                              /* the first row not before MAP */
        mid=lo+(hi-lo)/2;
        if(!AW_PathGridRow(f,t,mid,r))return -1;
        if(strcmp(r->map,map)<0)lo=mid+1;else hi=mid;
    }
    if(lo>=t->grids || !AW_PathGridRow(f,t,lo,r) || strcmp(r->map,map))return -1;
    return lo;
}
int AW_PathGridRead(FILE *f,const aw_pg_file_t *t,const aw_pg_row_t *r,short (*xyz)[3],unsigned char *counts,
                    unsigned short *to){
    unsigned char b[64*AW_PG_POINT];int i,k,n,sum=0;
    if(fseek(f,t->points_at+r->first_point*AW_PG_POINT,SEEK_SET))return 0;
    for(i=0;i<r->points;i+=n){
        n=r->points-i<64?r->points-i:64;
        if(fread(b,AW_PG_POINT,(size_t)n,f)!=(size_t)n)return 0;
        for(k=0;k<n;k++){
            const unsigned char *p=b+k*AW_PG_POINT;
            xyz[i+k][0]=(short)sbe16(p);xyz[i+k][1]=(short)sbe16(p+2);xyz[i+k][2]=(short)sbe16(p+4);
            counts[i+k]=p[6];sum+=p[6];
        }
    }
    if(sum!=r->links || fseek(f,t->links_at+r->first_link*AW_PG_LINK,SEEK_SET))return 0;
    for(i=0;i<r->links;i+=n){
        n=r->links-i<256?r->links-i:256;
        if(fread(b,AW_PG_LINK,(size_t)n,f)!=(size_t)n)return 0;
        for(k=0;k<n;k++)if((to[i+k]=(unsigned short)be16(b+k*AW_PG_LINK))>=r->points)return 0;
    }
    return 1;
}

/* ---- the graph ---- */
static void global_of(const aw_pf_grid_t *g,int i,float out[3]){
    out[0]=(float)g->xyz[i][0];out[1]=(float)g->xyz[i][1];out[2]=(float)g->xyz[i][2];
    if(g->exterior){out[0]+=(float)g->cx*AW_PG_CELL;out[1]+=(float)g->cy*AW_PG_CELL;}
}
int AW_RouteSeams(const aw_pf_grid_t *a,int base_a,const aw_pf_grid_t *b,int base_b,unsigned short (*pairs)[2],int max){
    int i,j,n=0,axis,da,db;float border,pa[3],pb[3],dx,dy;
    if(!a->exterior || !b->exterior)return 0;
    da=a->cx-b->cx;db=a->cy-b->cy;
    if(!((da==0 && (db==1 || db==-1)) || (db==0 && (da==1 || da==-1))))return 0;
    axis=da?0:1;
    border=(float)(axis?(a->cy>b->cy?a->cy:b->cy):(a->cx>b->cx?a->cx:b->cx))*AW_PG_CELL;
    for(i=0;i<a->points && n<max;i++){
        global_of(a,i,pa);
        if(fabs(pa[axis]-border)>AW_PF_SEAM)continue;          /* only the points near the shared side */
        for(j=0;j<b->points && n<max;j++){
            global_of(b,j,pb);
            if(fabs(pb[axis]-border)>AW_PF_SEAM)continue;
            dx=pa[0]-pb[0];dy=pa[1]-pb[1];
            if(dx*dx+dy*dy>AW_PF_SEAM*AW_PF_SEAM || fabs(pa[2]-pb[2])>AW_PF_SEAM_Z)continue;
            pairs[n][0]=(unsigned short)(base_a+i);pairs[n][1]=(unsigned short)(base_b+j);n++;
        }
    }
    return n;
}
static long aligned(long n){return (n+3)&~3l;}
long AW_RouteGraphBytes(int points,int links){
    long p=points,l=links;
    return aligned(p*12)+aligned(p*4)+aligned((p+1)*2)+aligned(l*2)+aligned(l)+4*aligned(p*2)+2*aligned(p);
}
void AW_RouteGraphInit(aw_pf_graph_t *g,void *block,int points,int links){
    unsigned char *b=(unsigned char *)block;long p=points,l=links;
    memset(g,0,sizeof(*g));
    g->max_points=points;g->max_links=links;
    g->at=(float (*)[3])b;b+=aligned(p*12);
    g->cost=(float *)b;b+=aligned(p*4);
    g->first=(unsigned short *)b;b+=aligned((p+1)*2);
    g->to=(unsigned short *)b;b+=aligned(l*2);
    g->seam=b;b+=aligned(l);
    g->index=(unsigned short *)b;b+=aligned(p*2);
    g->from=(unsigned short *)b;b+=aligned(p*2);
    g->heap=(unsigned short *)b;b+=aligned(p*2);
    g->slot=(unsigned short *)b;b+=aligned(p*2);
    g->ok=b;b+=aligned(p);
    g->grid=b;
}
int AW_RouteGraphBuild(aw_pf_graph_t *g,const aw_pf_grid_t *grids,int count,const unsigned short (*pairs)[2],int n){
    int k,i,j,at,total=0,links=0,base;
    for(k=0;k<count;k++){total+=grids[k].points;links+=grids[k].links;}
    links+=2*n;
    if(count>AW_PF_GRIDS || total>g->max_points || links>g->max_links || total>=(int)AW_PF_NONE || links>0xFFFF)return 0;
    /* each point's links: its own, then its seams */
    for(i=0;i<=total;i++)g->first[i]=0;
    for(k=0,base=0;k<count;base+=grids[k].points,k++)
        for(i=0;i<grids[k].points;i++)g->first[base+i]=grids[k].counts[i];
    for(j=0;j<n;j++){
        if(pairs[j][0]>=total || pairs[j][1]>=total)return 0;
        g->first[pairs[j][0]]++;g->first[pairs[j][1]]++;
    }
    for(i=0,at=0;i<=total;i++){int c=g->first[i];g->first[i]=(unsigned short)at;at+=i<total?c:0;}
    for(k=0,base=0;k<count;base+=grids[k].points,k++){
        const unsigned short *to=grids[k].to;int used=0;
        for(i=0;i<grids[k].points;i++){
            int p=base+i;
            global_of(&grids[k],i,g->at[p]);
            g->ok[p]=1;g->grid[p]=(unsigned char)k;g->index[p]=(unsigned short)i;
            g->slot[p]=g->first[p];                     /* the fill cursor */
            for(j=0;j<grids[k].counts[i];j++,used++){
                if(used>=grids[k].links || to[used]>=grids[k].points)return 0;
                g->to[g->slot[p]]=(unsigned short)(base+to[used]);g->seam[g->slot[p]++]=0;
            }
        }
        if(used!=grids[k].links)return 0;
    }
    for(j=0;j<n;j++){
        int a=pairs[j][0],b=pairs[j][1];
        g->to[g->slot[a]]=(unsigned short)b;g->seam[g->slot[a]++]=1;
        g->to[g->slot[b]]=(unsigned short)a;g->seam[g->slot[b]++]=1;
    }
    g->points=total;g->links=links;
    return 1;
}

int AW_RouteGraphDropLink(aw_pf_graph_t *g,int a,int b){
    int e,n=0;
    if(a<0 || b<0 || a>=g->points || b>=g->points || a==b)return 0;
    for(e=g->first[a];e<g->first[a+1];e++)if(g->to[e]==b){g->to[e]=(unsigned short)a;g->seam[e]=0;n++;}
    return n;
}

/* ---- the route ---- */
static float dist2(const float *a,const float *b){
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return x*x+y*y+z*z;
}
int AW_RouteNearest(const aw_pf_graph_t *g,const float at[3],int *out,int k){
    float best[16];int n=0,i,j;
    if(k>16)k=16;
    for(i=0;i<g->points && k>0;i++){
        float d;
        if(!g->ok[i])continue;
        d=dist2(g->at[i],at);
        if(n==k && d>=best[n-1])continue;
        j=n<k?n++:n-1;
        while(j>0 && best[j-1]>d){best[j]=best[j-1];out[j]=out[j-1];j--;}   /* equals stay before: the lower number */
        best[j]=d;out[j]=i;
    }
    return n;
}
/* the search's heap of points by their way's length (slot: a point's place in it; AW_PF_NONE outside it) */
static void heap_up(aw_pf_graph_t *g,int at){
    unsigned short v=g->heap[at];
    while(at>0){
        int up=(at-1)/2;
        if(g->cost[g->heap[up]]<=g->cost[v])break;
        g->heap[at]=g->heap[up];g->slot[g->heap[at]]=(unsigned short)at;at=up;
    }
    g->heap[at]=v;g->slot[v]=(unsigned short)at;
}
static void heap_down(aw_pf_graph_t *g,int at,int size){
    unsigned short v=g->heap[at];
    for(;;){
        int c=2*at+1;
        if(c>=size)break;
        if(c+1<size && g->cost[g->heap[c+1]]<g->cost[g->heap[c]])c++;
        if(g->cost[g->heap[c]]>=g->cost[v])break;
        g->heap[at]=g->heap[c];g->slot[g->heap[at]]=(unsigned short)at;at=c;
    }
    g->heap[at]=v;g->slot[v]=(unsigned short)at;
}
int AW_RouteSearchBegin(aw_pf_graph_t *g,int start){
    int i;
    for(i=0;i<g->points;i++){g->cost[i]=-1;g->from[i]=AW_PF_NONE;g->slot[i]=AW_PF_NONE;}
    if(start<0 || start>=g->points || !g->ok[start])return 0;
    g->cost[start]=0;g->heap[0]=(unsigned short)start;g->slot[start]=0;
    return 1;
}
int AW_RouteSearchStep(aw_pf_graph_t *g,int *heap_size,int n){
    int size=*heap_size,reached=0;
    while(size>0 && reached<n){
        int u=g->heap[0],e;
        g->slot[u]=AW_PF_NONE-1;                       /* done */
        if(--size>0){g->heap[0]=g->heap[size];g->slot[g->heap[0]]=0;heap_down(g,0,size);}
        reached++;
        for(e=g->first[u];e<g->first[u+1];e++){
            int v=g->to[e];float c;
            if(!g->ok[v] || g->slot[v]==AW_PF_NONE-1)continue;
            c=g->cost[u]+(float)sqrt(dist2(g->at[u],g->at[v]));
            if(g->cost[v]>=0 && c>=g->cost[v])continue;
            g->cost[v]=c;g->from[v]=(unsigned short)u;
            if(g->slot[v]==AW_PF_NONE){g->heap[size]=(unsigned short)v;g->slot[v]=(unsigned short)size;size++;}
            heap_up(g,g->slot[v]);
        }
    }
    *heap_size=size;
    return reached;
}
int AW_RouteSearch(aw_pf_graph_t *g,int start){
    int size=AW_RouteSearchBegin(g,start);
    return AW_RouteSearchStep(g,&size,g->points);
}
int AW_RouteNearestReached(const aw_pf_graph_t *g,const float at[3]){
    int i,best=-1;float bd=0,d;
    for(i=0;i<g->points;i++){
        if(!g->ok[i] || g->cost[i]<0)continue;
        d=dist2(g->at[i],at);
        if(best<0 || d<bd){best=i;bd=d;}
    }
    return best;
}
int AW_RouteWay(const aw_pf_graph_t *g,int end,unsigned short *route,int max){
    int n=0,u=end,i;
    if(end<0 || end>=g->points || g->cost[end]<0)return 0;
    while(u!=(int)AW_PF_NONE){
        if(n>=max || n>g->points)return 0;
        route[n++]=(unsigned short)u;u=g->from[u];
    }
    for(i=0;i<n/2;i++){unsigned short t=route[i];route[i]=route[n-1-i];route[n-1-i]=t;}
    return n;
}
int AW_RouteStraightRule(const float start[3],const float goal[3],const float first[3],const float last[3]){
    float line=dist2(start,goal);
    return line<dist2(first,start) || line<dist2(last,goal);
}
int AW_RoutePastFirst(const float start[3],const float first[3],const float second[3]){
    return (second[0]-first[0])*(start[0]-first[0])+(second[1]-first[1])*(start[1]-first[1])>0;
}
static int seam_between(const aw_pf_graph_t *g,int u,int v){
    int e;
    for(e=g->first[u];e<g->first[u+1];e++)if(g->to[e]==v)return g->seam[e];
    return 0;
}
int AW_RoutePlan(aw_pf_graph_t *g,const float start[3],int start_point,const float goal[3],unsigned short *route,int max,
                 aw_pf_plan_t *out){
    int nearest=-1,i;
    memset(out,0,sizeof(*out));
    out->start=out->end=-1;
    if(start_point<0 || start_point>=g->points || !g->ok[start_point]){
        if(AW_RouteNearest(g,start,&start_point,1)<1)return out->kind=AW_PF_ROUTE_NONE;
    }
    AW_RouteSearch(g,start_point);
    out->start=start_point;
    out->end=AW_RouteNearestReached(g,goal);
    AW_RouteNearest(g,goal,&nearest,1);
    out->end_nearest=out->end==nearest;
    if(AW_RouteStraightRule(start,goal,g->at[start_point],g->at[out->end]))return out->kind=AW_PF_ROUTE_STRAIGHT;
    out->count=AW_RouteWay(g,out->end,route,max);
    if(!out->count)return out->kind=AW_PF_ROUTE_NONE;
    for(i=1;i<out->count;i++)out->seams+=seam_between(g,route[i-1],route[i]);
    out->length=g->cost[out->end];
    return out->kind=AW_PF_ROUTE_GRID;
}

/* ---- the body's physical state (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, aw_pathfind.h) ---- */
static const char *const body_names[AW_BODY_STATES]={"UNKNOWN","GROUND","SLOPE","WADING","SWIMMING","WATER_WALKING",
                                                      "AIRBORNE","LEVITATING","TRANSITION","STARTSOLID","ALLSOLID",
                                                      "UNLOADED","EMBEDDED"};
static const char *const expect_names[AW_EXPECTS]={"ANY_VALID","WALKABLE","SOLID_GROUND","SWIM","WATER_SURFACE","FLY",
                                                    "LAND","INTERACT","TRANSFER"};
const char *AW_BodyStateName(int state){return state>=0 && state<AW_BODY_STATES?body_names[state]:"UNKNOWN";}
const char *AW_BodyExpectName(int expect){return expect>=0 && expect<AW_EXPECTS?expect_names[expect]:"ANY_VALID";}
int AW_BodyState(const aw_body_t *b){
    if(!b)return AW_BODY_UNKNOWN;
    if(b->held)return AW_BODY_TRANSITION;
    if(!b->loaded)return AW_BODY_UNLOADED;
    if(b->allsolid)return AW_BODY_ALLSOLID;
    if(b->startsolid)return AW_BODY_STARTSOLID;
    if(b->embedded)return AW_BODY_EMBEDDED;
    if(!b->walking)return AW_BODY_UNKNOWN;
    if(b->waterlevel>=2)return AW_BODY_SWIMMING;          /* the walk swims before anything else (aw_walk.c) */
    if(b->levitating)return AW_BODY_LEVITATING;
    if(b->onground){
        if(b->waterlevel<=0 && b->water_under)return AW_BODY_WATER_WALKING;   /* the surface holds him (water_walk) */
        if(b->waterlevel==1)return AW_BODY_WADING;
        return b->support_z>0 && b->support_z<AW_BODY_SLOPE_Z?AW_BODY_SLOPE:AW_BODY_GROUND;
    }
    return AW_BODY_AIRBORNE;
}
int AW_BodyFits(int state,int expect){
    switch(expect){
    case AW_EXPECT_WALKABLE:return state==AW_BODY_GROUND || state==AW_BODY_SLOPE || state==AW_BODY_WADING;
    case AW_EXPECT_SOLID_GROUND:return state==AW_BODY_GROUND || state==AW_BODY_SLOPE;
    case AW_EXPECT_SWIM:return state==AW_BODY_SWIMMING;
    case AW_EXPECT_WATER_SURFACE:return state==AW_BODY_WATER_WALKING || state==AW_BODY_SWIMMING;
    case AW_EXPECT_FLY:return state==AW_BODY_LEVITATING;
    case AW_EXPECT_LAND:return state==AW_BODY_GROUND || state==AW_BODY_SLOPE || state==AW_BODY_WADING ||
                               state==AW_BODY_WATER_WALKING;
    default:   /* ANY_VALID, INTERACT, TRANSFER: settled somewhere a walker can be */
        return state==AW_BODY_GROUND || state==AW_BODY_SLOPE || state==AW_BODY_WADING || state==AW_BODY_SWIMMING ||
               state==AW_BODY_WATER_WALKING || state==AW_BODY_LEVITATING;
    }
}

/* ---- walking it ---- */
float AW_RoutePointReach(float half,float speed,float frame_seconds){
    float r;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the frame had no cap up to v0.0.75-dev12, so a slow frame widened every
     * route point's window with it: about 48 units on the dev11 image's run wolverine_dock_swim_r1 at Wolverine Hall's
     * dock (map vf2380, Exterior, cell 18,3), about 200 on a 1 s hitch at a run. Capped so a point counts only near it;
     * a long frame's step past it is judged by its move segment (AW_RouteSegmentNear), never by a wider window */
    if(!(frame_seconds<=AW_PF_REACH_FRAME_MAX))frame_seconds=AW_PF_REACH_FRAME_MAX;   /* NaN too */
    if(!(frame_seconds>=0))frame_seconds=0;
    r=1.2f*half+2*speed*frame_seconds;
    return r<AW_PF_REACH_MIN?AW_PF_REACH_MIN:r;
}
float AW_RoutePointAt(float half){
    float r=1.2f*half;
    return r<AW_PF_REACH_MIN?AW_PF_REACH_MIN:r;
}
float AW_RouteSegmentNear(const float from[3],const float to[3],const float point[3]){
    float dx=to[0]-from[0],dy=to[1]-from[1],len2=dx*dx+dy*dy,t=0,x,y;
    if(len2>0)t=((point[0]-from[0])*dx+(point[1]-from[1])*dy)/len2;
    if(t<0)t=0;
    if(t>1)t=1;
    x=from[0]+dx*t-point[0];y=from[1]+dy*t-point[1];
    return (float)sqrt(x*x+y*y);
}
static const char *const surface_names[AW_PF_SURFS]={"not probed","its floor","another floor","no floor at its height",
                                                       "no walk onto it","not loaded"};
const char *AW_RouteSurfaceName(int surface){return surface>=0 && surface<AW_PF_SURFS?surface_names[surface]:"?";}
static const char *const credit_names[AW_PF_CREDITS]={"out of reach","on to it","not in the state it expects",
                                                      "another floor","to be probed","not on its floor","reached",
                                                      "reached, warning"};
const char *AW_RouteCreditName(int verdict){return verdict>=0 && verdict<AW_PF_CREDITS?credit_names[verdict]:"?";}
int AW_RoutePointCredit(const aw_pf_credit_t *c){
    int at,window,ground;
    if(!c)return AW_PF_CREDIT_OUT;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75, what this replaces (AW_RoutePointDone up to v0.0.75-dev12): a point within
     * the window counted when he stood within 8 of it on the level whatever its height, when any frame found him
     * farther than his best (a swimmer passing under a dock's point "walked by it"), or after 1 s without coming
     * nearer. On the dev11 image (run wolverine_dock_swim_r1; map vf2380, Exterior, base game, cell 18,3, Azura's Coast
     * Region) that hold counted point 82 (global 148960 27051 41) from the water at global 148973 26958 -50, 23 engine
     * units short on the level and about 39 under its floor, and the walk then stopped blocked at its next link. Why: a
     * point counted that he did not reach sends the walk on from the wrong place and reports a success that is none */
    /* 1. proximity on the level: at it (now, or this frame's move passed over it), or in the window */
    at=c->flat<=c->at || (c->near>=0 && c->near<=c->at);
    window=c->flat<=c->reach;
    if(!at && !window)return AW_PF_CREDIT_OUT;
    /* 4. progress: in the window but not at it, only with the way on in sight (ROUTE-POINT-REACH-CUTS-CORNER-74) */
    if(!at && !c->next_clear)return AW_PF_CREDIT_ON;
    /* 2. the physical state it expects (a stall, a hold, a timeout are not states: they never get here as one); the
     *    Wolverine run's swimmer is SWIMMING where a grid point expects WALKABLE: refused here */
    if(!AW_BodyFits(c->state,c->expect))return AW_PF_CREDIT_STATE;
    /* 1. proximity in height: within the player's height and what the steepest walkable slope rises over the level
     *    (a player straight under a balcony's point, or on the floor under a landing, fails it; the Wolverine run's 39
     *    at 23 on the level is within it: the state above refuses that one) */
    if(!(fabs(c->dz)<=AW_PF_POINT_FLOOR+c->flat*AW_PF_SLOPE_RISE))return AW_PF_CREDIT_FLOOR;
    /* 3. the surface: a place stood on is probed; a flight point, a water place are not (no floor is theirs) */
    ground=c->expect!=AW_EXPECT_FLY && c->expect!=AW_EXPECT_SWIM && c->expect!=AW_EXPECT_WATER_SURFACE &&
           c->state!=AW_BODY_SWIMMING && c->state!=AW_BODY_LEVITATING && c->state!=AW_BODY_WATER_WALKING;
    if(!ground)return AW_PF_CREDIT_REACHED;
    switch(c->surface){
    case AW_PF_SURF_UNPROBED:return AW_PF_CREDIT_PROBE;
    case AW_PF_SURF_SAME:return AW_PF_CREDIT_REACHED;
    case AW_PF_SURF_NONE:return AW_PF_CREDIT_WARNING;
    default:return AW_PF_CREDIT_SURFACE;   /* OTHER, NOWAY, UNLOADED */
    }
}
int AW_RouteAvoid(const float self[3],const float fwd[2],float speed,float half,float half_z,float limit,
                  const aw_pf_actor_t *o,int n,float move[2]){
    float right[2],check=AW_PF_AHEAD,soonest,corr[2]={0,0},len;int i,who=-1;
    move[0]=0;move[1]=1;
    if(!(speed>0) || !o || n<1)return -1;
    right[0]=fwd[1];right[1]=-fwd[0];                  /* the forward direction turned a quarter clockwise */
    if(limit>0 && limit<check)check=limit;             /* no further ahead than the destination */
    soonest=check;
    for(i=0;i<n;i++){
        float d[3],rel[2],dist,os[2],rs[2],cd,rl,vr,v2,dh,t,at[2],coef,share;
        if(o[i].hostile)continue;                       /* the walker's own fight is never stepped round */
        d[0]=o[i].at[0]-self[0];d[1]=o[i].at[1]-self[1];d[2]=o[i].at[2]-self[2];
        rel[0]=d[0]*right[0]+d[1]*right[1];rel[1]=d[0]*fwd[0]+d[1]*fwd[1];
        dist=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
        if(dist>AW_PF_LOOK || rel[1]<0)continue;        /* too far, or behind */
        if(d[2]>half_z*2 || d[2]<-o[i].half_z*2)continue; /* above or below the walker's height */
        os[0]=o[i].vel[0]*right[0]+o[i].vel[1]*right[1];os[1]=o[i].vel[0]*fwd[0]+o[i].vel[1]*fwd[1];
        rs[0]=os[0];rs[1]=os[1]-speed;
        rl=(float)sqrt(rel[0]*rel[0]+rel[1]*rel[1]);
        cd=AW_PF_GAP+half+o[i].half;
        if(cd>rl)cd=rl;
        vr=rel[0]*rs[0]+rel[1]*rs[1];v2=rs[0]*rs[0]+rs[1]*rs[1];
        dh=vr*vr-v2*(rl*rl-cd*cd);
        if(dh<=0 || v2==0)continue;                     /* they never come within the gap */
        t=(-vr-(float)sqrt(dh))/v2;
        if(t<0 || t>soonest)continue;
        soonest=t;who=i;
        at[0]=rel[0]+rs[0]*t;at[1]=rel[1]+rs[1]*t;
        share=(AW_PF_LOOK-dist)/(AW_PF_LOOK-AW_PF_LOOK_STRICT);
        share=share<0?0:share>1?1:share;
        coef=(at[0]*rs[0]+at[1]*rs[1])/(cd*cd*speed)*share;
        corr[0]=at[0]*coef;corr[1]=at[1]*coef;
        if(o[i].dead)corr[1]*=.5f;                      /* a body: round it with half the correction */
    }
    if(who<0)return -1;
    move[0]=corr[0];move[1]=1+corr[1];
    if(move[1]<0)move[1]=0;                             /* aside, never backward */
    len=(float)sqrt(move[0]*move[0]+move[1]*move[1]);
    if(len<1e-6f){move[0]=0;move[1]=1;return who;}
    move[0]/=len;move[1]/=len;
    return who;
}
/* DBG-GOTO-AVOIDS-DISABLED-ACTOR-75 (aw_pathfind.h) */
int AW_RouteActorDrawn(float modelindex){return modelindex<0 || modelindex>0;}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: both shut is no side (it pressed right into the wall before) */
int AW_RouteEvadeSide(int right_open,int left_open){return right_open?1:left_open?-1:0;}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (aw_pathfind.h) */
int AW_RouteEvadeSideRound(int right_open,int left_open,int being_side){
    int away=being_side>0?-1:1;
    if(!being_side)return AW_RouteEvadeSide(right_open,left_open);
    if(away>0?right_open:left_open)return away;
    if(being_side>0?right_open:left_open)return being_side;
    return AW_RouteEvadeSide(right_open,left_open);
}
int AW_RouteStallNext(int being,int waits,int rounds){
    if(rounds<=(being?waits:0))return AW_PF_STALL_ROUND;   /* once round, and again after each wait */
    if(being && waits<AW_PF_WAITS)return AW_PF_STALL_WAIT;
    return AW_PF_STALL_STOP;
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75 (aw_pathfind.h) */
int AW_RouteDetourBlocked(int detour,int nearest_before,int nearest_now){return detour && nearest_before && !nearest_now;}
static int skipped(int i,const int *skip,int skips){
    int k;
    for(k=0;k<skips;k++)if(skip[k]==i)return 1;
    return 0;
}
/* the walk climbs from AT to P straight: the rise over the flat distance no steeper than the ground it walks
 * (h^2 z^2 <= flat^2 (1 - z^2), z the steepest ground's normal) */
static int climbable(const float at[3],const float p[3]){
    float x=p[0]-at[0],y=p[1]-at[1],h=p[2]-at[2],z=AW_PF_WALKABLE_Z;
    return h*h*z*z<=(x*x+y*y)*(1-z*z);
}
int AW_RouteStartAfter(const aw_pf_graph_t *g,const float at[3],const int *skip,int skips,
                       int (*clear)(const float point[3],void *ctx),void *ctx){
    int near_[AW_PF_START_TRIES],n=0,i,j;float best[AW_PF_START_TRIES],d;
    for(i=0;i<g->points;i++){
        if(!g->ok[i] || skipped(i,skip,skips) || !climbable(at,g->at[i]))continue;
        d=dist2(g->at[i],at);
        if(n==AW_PF_START_TRIES && d>=best[n-1])continue;
        j=n<AW_PF_START_TRIES?n++:n-1;
        while(j>0 && best[j-1]>d){best[j]=best[j-1];near_[j]=near_[j-1];j--;}   /* equals stay before: the lower number */
        best[j]=d;near_[j]=i;
    }
    if(!n)return -1;
    for(i=0;clear && i<n;i++)if(clear(g->at[near_[i]],ctx))return near_[i];
    return near_[0];
}
int AW_RouteInTheWay(const float self[2],const float to[2],const float at[2],float clear){
    float d[2],r[2],len,along,side;
    d[0]=to[0]-self[0];d[1]=to[1]-self[1];
    r[0]=at[0]-self[0];r[1]=at[1]-self[1];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<1)return r[0]*r[0]+r[1]*r[1]<clear*clear;
    d[0]/=len;d[1]/=len;
    along=r[0]*d[0]+r[1]*d[1];
    if(along<=-clear || along>=len+clear)return 0;   /* behind the player, or past the point */
    side=r[0]*d[1]-r[1]*d[0];
    return (side<0?-side:side)<clear;
}
int AW_RouteWaitOver(const float self[2],const float to[2],const float at[2],const float from[2],float clear){
    float m[2];
    m[0]=at[0]-from[0];m[1]=at[1]-from[1];
    return !AW_RouteInTheWay(self,to,at,clear) || m[0]*m[0]+m[1]*m[1]>=AW_PF_WAIT_MOVED*AW_PF_WAIT_MOVED;
}
const char *AW_RouteKindName(int kind){
    return kind==AW_PF_ROUTE_STRAIGHT?"straight":kind==AW_PF_ROUTE_GRID?"grid":"none";
}

/* ---- the cells of an outdoor route, and the window of a long way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
int AW_RouteCellRows(FILE *f,const aw_pg_file_t *t,long cx,long cy,long gx,long gy,aw_pg_row_t rows[AW_PF_GRIDS],
                     short gap[AW_PF_GRIDS][2],int *gaps){
    long x,y,x0=cx<gx?cx:gx,x1=cx<gx?gx:cx,y0=cy<gy?cy:gy,y1=cy<gy?gy:cy;int n=0;
    *gaps=0;
    if(x1-x0>=AW_PF_CELLS_SIDE || y1-y0>=AW_PF_CELLS_SIDE)return -1;
    for(x=x0;x<=x1;x++)for(y=y0;y<=y1;y++){
        if(AW_PathGridFindCell(f,t,(int)x,(int)y,&rows[n])>=0){n++;continue;}
        gap[*gaps][0]=(short)x;gap[*gaps][1]=(short)y;(*gaps)++;
    }
    return n;
}
static long window_cell(float v){return (long)floor(v/AW_PG_CELL);}
int AW_RouteWindowGoal(const float from[3],const float goal[3],float out[3]){
    float d[3],t=1,edge[2]={0,0},tk;int k,cut=-1;long c[2]={0,0},g;
    for(k=0;k<3;k++){out[k]=goal[k];d[k]=goal[k]-from[k];}
    for(k=0;k<2;k++){
        c[k]=window_cell(from[k]);g=window_cell(goal[k]);
        if(g-c[k]<AW_PF_CELLS_SIDE && c[k]-g<AW_PF_CELLS_SIDE)continue;
        /* the last unit inside the window's far cell toward the goal: cell C+3 going up, C-3 going down */
        edge[k]=g>c[k]?(float)((c[k]+AW_PF_CELLS_SIDE)*(long)AW_PG_CELL-1):
                       (float)((c[k]-AW_PF_CELLS_SIDE+1)*(long)AW_PG_CELL);
        tk=(edge[k]-from[k])/d[k];
        if(cut<0 || tk<t){t=tk;cut=k;}
    }
    if(cut<0)return 0;
    if(t<0)t=0;
    for(k=0;k<3;k++)out[k]=from[k]+t*d[k];
    out[cut]=edge[cut];   /* the axis that ends the window lands on its edge exactly */
    /* the other axis, rounded past its own window by a hair, kept inside it */
    k=1-cut;
    if(window_cell(out[k])-c[k]>=AW_PF_CELLS_SIDE)out[k]=(float)((c[k]+AW_PF_CELLS_SIDE)*(long)AW_PG_CELL-1);
    else if(c[k]-window_cell(out[k])>=AW_PF_CELLS_SIDE)out[k]=(float)((c[k]-AW_PF_CELLS_SIDE+1)*(long)AW_PG_CELL);
    return 1;
}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (aw_pathfind.h) */
int AW_RouteInPlay(int in_map,int window,int held){return in_map || (window && held);}
