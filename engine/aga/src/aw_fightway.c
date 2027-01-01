/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fightway.c: a fighter's way to its target over the path grid of its room (aw_fightway.h,
 * ARCHER-WAITS-UNDER-PLAYER-79). The grid's table, the graph and the search are the computed walk's (aw_pathfind.h,
 * aw_pathfind_rules.c); the room's graph is held here while its fighters may ask for it. */
#include "quakedef.h"
#include "aw_tryalloc.h"     /* the allocations that can say no (SDK-MALLOC-TRAPS-52) */
#include "aw_pathfind.h"
#include "aw_fightway.h"

#define NEAR 6               /* the grid points near a fighter looked at for its way's start */
#define LIFT 8.5f            /* a clear line is swept a stair's height over the floor (aw_combat.c STEP_UP) */

/* a fighter's way: ON it; HARD, taken because the straight walk was lost; the ways taken in a row to the same END; the
 * points kept (ROUTE, COUNT of them, AT the one it walks to, WHOLE when the last is the end); when it may look for a
 * clear line and plan again. 48 bytes in the game's build, 768 for the 16 */
typedef struct {unsigned char on,hard,tries,count,at,whole;short end;unsigned short route[AW_WAY_KEPT];
                float look_at,plan_at;} way_t;
static way_t ways[AW_FIGHTWAY_SLOTS];
/* the grid of the map in play: READ 1 once it was looked for, BLOCK NULL when it has none */
static struct {char map[64];int read;void *block;long bytes;aw_pf_graph_t g;} room;
static unsigned long counts[AW_WAY_GRID];
/* the search under way in the room's graph: its fighter's slot + 1 (OWNER, 0 none), the point it STARTs at, the point of
 * the way it is planned anew FROM (-1 from where the fighter stood), its heap's SIZE, when it last went on (AT) */
static struct {int owner,start,from,size;double at;} job;
/* the frame of the game and the weight still free in it (aw_fightway.h Cost: no count of every look at a point) */
static struct {double at;int left;} frame;

void AW_FightWayForget(int slot){
    if(slot>=0){
        if(job.owner==slot+1)job.owner=0;
        if(slot<AW_FIGHTWAY_SLOTS)memset(&ways[slot],0,sizeof(ways[slot]));
        return;
    }
    memset(ways,0,sizeof(ways));memset(&job,0,sizeof(job));memset(&frame,0,sizeof(frame));
    if(room.block)free(room.block);
    memset(&room,0,sizeof(room));
}
void AW_FightWayCounts(unsigned long out[AW_WAY_COUNTS]){
    memcpy(out,counts,sizeof(counts));
    out[AW_WAY_GRID]=room.block?(unsigned long)room.g.points:0;out[AW_WAY_BYTES]=(unsigned long)room.bytes;
}

/* the grids ROW (N of them) of the table T in F into the room's graph; 1, else 0 and nothing held */
static int graph_read(FILE *f,const aw_pg_file_t *t,const aw_pg_row_t *row,int n){
    aw_pf_grid_t grid[AW_PF_GRIDS];unsigned char *raw,*at;int k,points=0,links=0,ok=1;
    for(k=0;k<n;k++){points+=row[k].points;links+=row[k].links;}
    if(!points || points>AW_PF_MAX_POINTS || links>AW_PF_MAX_LINKS)return 0;
    /* as stored: a point's place and its count of links, and the links */
    if(!(raw=(unsigned char *)AW_TryMalloc((unsigned long)points*7+(unsigned long)links*2+AW_PF_GRIDS)))return 0;
    for(k=0,at=raw;k<n && ok;k++){
        short (*xyz)[3]=(short (*)[3])at;unsigned short *to;unsigned char *links_of;
        at+=row[k].points*6;
        to=(unsigned short *)at;at+=row[k].links*2;
        links_of=at;at+=row[k].points;
        if(((unsigned long)at)&1)at++;
        memset(&grid[k],0,sizeof(grid[k]));
        grid[k].points=row[k].points;grid[k].links=row[k].links;
        grid[k].xyz=(const short (*)[3])xyz;grid[k].counts=links_of;grid[k].to=to;
        ok=AW_PathGridRead(f,t,&row[k],xyz,links_of,to);
    }
    if(ok){
        room.bytes=AW_RouteGraphBytes(points,links);
        room.block=AW_TryMalloc((unsigned long)room.bytes);
        if(room.block){
            AW_RouteGraphInit(&room.g,room.block,points,links);
            ok=AW_RouteGraphBuild(&room.g,grid,n,NULL,0);
        }else ok=0;
    }
    free(raw);
    if(!ok){if(room.block)free(room.block);room.block=NULL;room.bytes=0;}
    return ok;
}
static void room_read(void){
    FILE *f=NULL;long size=COM_FOpenFile("path-grids.lut",&f),k;aw_pg_file_t t;aw_pg_row_t row[AW_PF_GRIDS];int n=0;
    if(!f)return;
    if(size>=AW_PG_HEADER && AW_PathGridOpen(f,ftell(f),size,&t)){
        k=AW_PathGridFindMap(f,&t,sv.name,&row[0]);
        while(k>=0 && k<t.grids && n<AW_PF_GRIDS && AW_PathGridRow(f,&t,k,&row[n]) && !strcmp(row[n].map,sv.name)){n++;k++;}
        if(n)graph_read(f,&t,row,n);
    }
    fclose(f);
}
/* the graph of the map in play, NULL outdoors and in a room without a grid */
static aw_pf_graph_t *room_graph(void){
    if(!room.read || strcmp(room.map,sv.name)){
        AW_FightWayForget(-1);
        room.read=1;Q_strcpy_bounded(room.map,sv.name,sizeof(room.map));
        if(AW_Interior())room_read();
    }
    return room.block?&room.g:NULL;
}

static void feet_of(const edict_t *e,float out[3]){
    out[0]=e->v.origin[0];out[1]=e->v.origin[1];out[2]=e->v.origin[2]+e->v.mins[2];
}
static int same_floor(const float *a,const float *b){
    float d=a[2]-b[2];
    return d<=AW_WAY_FLOOR && d>=-AW_WAY_FLOOR;
}
static float apart(const float *a,const float *b,int level){
    float x=a[0]-b[0],y=a[1]-b[1],z=level?0:a[2]-b[2];
    return x*x+y*y+z*z;
}
/* E stands at the grid point AT: on its floor and within its box's reach of it */
static int stands_at(const edict_t *e,const float *feet,const float *at){
    float reach=AW_RoutePointAt(e->v.maxs[0]);
    return same_floor(feet,at) && apart(feet,at,1)<=reach*reach;
}
/* E's box goes straight to the floor point TO through the map and its doors (the people are not counted) */
static int clear_to(edict_t *e,const float *to){
    vec3_t a,b;trace_t tr;
    VectorCopy(e->v.origin,a);a[2]+=LIFT;
    VectorCopy(to,b);b[2]+=LIFT-e->v.mins[2];
    tr=SV_Move(a,e->v.mins,e->v.maxs,b,MOVE_NOMONSTERS,e);
    return tr.fraction>=1 && !tr.startsolid;
}

/* the weight still free in this frame of the game */
static int frame_left(void){
    if(frame.at!=sv.time){frame.at=sv.time;frame.left=AW_WAY_FRAME;}
    return frame.left;
}
static void frame_take(int n){
    unsigned long used;
    frame.left-=n;used=(unsigned long)(AW_WAY_FRAME-frame.left);
    if(used>counts[AW_WAY_PEAK])counts[AW_WAY_PEAK]=used;
}
static int at_once(const aw_pf_graph_t *g){return g->points<=AW_WAY_FRAME;}
/* somebody's search is under way; slot SLOT's is. One left alone for AW_WAY_IDLE is nobody's any more */
static int searching(void){
    if(job.owner && sv.time>job.at+AW_WAY_IDLE)job.owner=0;
    return job.owner;
}
static int searches(int slot){return searching()==slot+1;}
/* E's way to T into W: from the grid point FROM of its way, or (-1) from where it stands. 0: none; -1: not yet, its
 * search goes on in the next frames or could not start in this one. A grid of up to AW_WAY_FRAME points is searched at
 * once */
static int plan(way_t *w,edict_t *e,edict_t *t,int from){
    aw_pf_graph_t *g=&room.g;int near[NEAR],n,k,start=from,end=-1,skip=0,stands,left=frame_left(),me=(int)(w-ways)+1,
                             ends=g->points/8;   /* the look for a start, and the one for the end, in points searched */
    float feet[3],goal[3],best=0,d;
    if(ends>AW_WAY_LEAST)ends=AW_WAY_LEAST;
    feet_of(e,feet);feet_of(t,goal);
    if(searching()!=me){
        if(job.owner)return -1;
        n=!at_once(g)?AW_WAY_FRAME:g->points<AW_WAY_LEAST?AW_WAY_LEAST:g->points;
        if(left<n)return -1;
        frame_take(at_once(g)?n:ends);
        w->plan_at=(float)sv.time+AW_WAY_EVERY;counts[AW_WAY_PLANS]++;
        if(from<0){
            int first=-1;
            n=AW_RouteNearest(g,feet,near,NEAR);
            for(k=0;k<n && start<0;k++)if(same_floor(g->at[near[k]],feet)){
                if(first<0)first=near[k];
                if(stands_at(e,feet,g->at[near[k]]) || clear_to(e,g->at[near[k]]))start=near[k];
            }
            if(start<0)start=first;
            if(start<0)return 0;
        }
        job.owner=me;job.start=start;job.from=from;job.size=AW_RouteSearchBegin(g,start);
    }
    job.at=sv.time;
    if(at_once(g))AW_RouteSearchStep(g,&job.size,g->points);
    else{
        if(job.size>0)frame_take(AW_RouteSearchStep(g,&job.size,frame_left()));
        if(job.size>0 || frame_left()<ends)return -1;
        frame_take(ends);
    }
    start=job.start;from=job.from;job.owner=0;
    stands=from>=0 && stands_at(e,feet,g->at[from]);
    for(k=0;k<g->points;k++){
        if(g->cost[k]<0 || !same_floor(g->at[k],goal))continue;
        d=apart(g->at[k],goal,0);
        if(end<0 || d<best){end=k;best=d;}
    }
    if(end<0 || (end==start && (from<0 || stands)))return 0;
    if(from<0){
        if(end!=w->end)w->tries=0;
        if(w->tries>=AW_WAY_TRIES)return 0;
        w->end=(short)end;w->tries++;
    }
    /* the whole way in the search's own heap (used up: a point is in it once at most), its first points kept */
    n=AW_RouteWay(g,end,g->heap,g->points);
    /* the start itself first, unless it stands there or past it on the way to the next with the line clear (the
     * original's rule: aw_pathfind.h AW_RoutePastFirst) */
    if(from>=0)skip=stands;   /* (or on its way to it while the search went on) */
    else if(stands_at(e,feet,g->at[start]) ||
            (AW_RoutePastFirst(feet,g->at[start],g->at[g->heap[1]]) && clear_to(e,g->at[g->heap[1]])))skip=1;
    w->whole=n-skip<=AW_WAY_KEPT;w->count=(unsigned char)(w->whole?n-skip:AW_WAY_KEPT);w->at=0;
    for(k=0;k<w->count;k++)w->route[k]=g->heap[k+skip];
    return 1;
}
/* E came to the point it walked to: the next one. 0: the way is over. */
static int next_point(way_t *w,edict_t *e,edict_t *t){
    int last=w->at+1>=w->count,once=at_once(&room.g),k;
    if(sv.time>=w->plan_at && (once || !last || !w->whole)){
        /* a search over several frames starts at the point it walks to meanwhile; at the end of its way it waits for none */
        k=plan(w,e,t,w->route[once || last?w->at:w->at+1]);
        if(k>=0)return k;
    }
    if(!last){w->at++;return 1;}
    return !w->whole;   /* the last one kept of a longer way: it waits there for its next plan */
}

int AW_FightWay(int slot,edict_t *e,edict_t *t,int ask,int sight,int goal[3]){
    way_t *w;const float *at;float feet[3],theirs[3];int k,answer=AW_WAY_ON;
    if(slot<0 || slot>=AW_FIGHTWAY_SLOTS)return AW_WAY_NONE;
    w=&ways[slot];
    if(!w->on && (ask==AW_WAY_KEEP || (sv.time<w->plan_at && !searches(slot))))return AW_WAY_NONE;
    if(!room_graph()){w->on=0;w->plan_at=(float)sv.time+AW_WAY_EVERY;return AW_WAY_NONE;}
    if(!w->on){   /* (a new map has just forgotten the one it was on) */
        if(ask==AW_WAY_KEEP)return AW_WAY_NONE;
        k=plan(w,e,t,-1);
        if(k<0)return ask==AW_WAY_LOST?AW_WAY_WAIT:AW_WAY_NONE;
        if(!k){counts[AW_WAY_REFUSED]++;return AW_WAY_NONE;}
        w->on=1;w->hard=ask==AW_WAY_LOST;w->look_at=(float)sv.time+AW_WAY_LOOK;
        counts[AW_WAY_TAKES]++;answer=AW_WAY_TAKEN;
    }else if(ask==AW_WAY_LOST){
        if(job.owner==slot+1)job.owner=0;
        w->on=0;counts[AW_WAY_GIVEN_UP]++;return AW_WAY_NONE;
    }else{
        int done=0;
        feet_of(e,feet);feet_of(t,theirs);
        k=searches(slot)?plan(w,e,t,job.from):1;
        if(!k)done=1;
        else if(stands_at(e,feet,room.g.at[w->route[w->at]])){
            if(k>0){counts[AW_WAY_POINTS]++;done=!next_point(w,e,t);}   /* else it waits there for its search */
        }
        else if(!w->hard && sight && same_floor(feet,theirs) && sv.time>=w->look_at){
            w->look_at=(float)sv.time+AW_WAY_LOOK;done=clear_to(e,theirs);
        }
        if(done){if(job.owner==slot+1)job.owner=0;w->on=0;counts[AW_WAY_ENDS]++;return AW_WAY_DONE;}
    }
    at=room.g.at[w->route[w->at]];
    for(k=0;k<3;k++)goal[k]=(int)floor(at[k]);
    return answer;
}
