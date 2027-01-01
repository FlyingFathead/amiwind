/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_pathfind.c: the engine's half of the computed route (aw_pathfind.h, DBG-PATHFIND-73), used only by a running
 * dbg goto ... path or dbg interact ... path (aw_interact.c). The plan reads the path grids of the scene in play from
 * id1/path-grids.lut (outdoors: the cells from the player's to the target's, joined where their points meet at the
 * borders; in a room: its own grid), places every point in the scene's units (a point outside the scene's ground is
 * never used), and keeps only the route's points: the table and the graph are freed before the walk begins. A cell
 * of the way without a grid is never walked through by a guess: outdoors it is passed over, the start's and the
 * target's as the cells between (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the route runs over the others' grids, and with
 * none the caller walks straight); a room without one refuses the route by name. The look ahead (AW_PathfindAvoid)
 * reads the people and creatures near the walker and steps it aside (only the drawn ones: one a script disabled keeps
 * its edict, with no model and no collision, DBG-GOTO-AVOIDS-DISABLED-ACTOR-75).
 * The local route (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, aw_localroute.h): its probes, its block and the failed approaches
 * of the scene in play, at the end of this file; the side check (AW_PathfindSideOpen) walks the box by its step rule,
 * and so does the ground ahead of a stall (AW_PathfindWayAhead). A place of the open world is in play when the running
 * map's terrain holds it or the CHIM window holds its cell's frame (AW_PathfindInPlay, the same file's end).
 * Nothing here runs while no path run is on: no frame work, no memory but the few words below (and the failed
 * approaches' table, AW_LR_FAILS rows). */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_tryalloc.h"     /* the allocations that can say no (SDK-MALLOC-TRAPS-52) */
#include "aw_world.h"
#include "aw_activate.h"      /* AW_PERSON_HALF_X */
#include "aw_pathfind.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_ambient.h"       /* aw_chim_ground: the collision holds the ground there (the local route's probes) */
#include "aw_inspect.h"       /* aw_chim_pick: the placement a local plan's wall is (ROUTE-WALK-DETOUR-LEAVES-LINE-77) */

int AW_CombatSlotState(edict_t *e,float *health);             /* aw_combat.c: 2 dead */
edict_t *AW_CombatTargetOf(edict_t *e,int *fights_player);    /* aw_combat.c: *FIGHTS_PLAYER its fight is the player */

static const char grids_path[]="path-grids.lut";
static aw_pf_step_t *steps;           /* the route of the run (allocated at its plan, freed at its end) */
static int step_count;
#define SEEN_MAX 8                    /* the people near the walker whose last place gives their speed */
static struct {int num;float at[2];double t;} seen[SEEN_MAX];
/* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: the links the run left out (one way each, by their points' cells and numbers in
 * their grids) and the point its next plan starts at; kept from plan to plan, cleared at the run's start and end */
static struct {unsigned char exterior;short acx,acy,bcx,bcy;unsigned short a,b;} left_out[AW_PF_LEFT_OUT_MAX];
static int left_out_count;
static struct {unsigned char set,exterior;short cx,cy;unsigned short point;} start_at;
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the routes' first points found blocked from the player's place (no start for
 * the run's next plans: AW_RouteStartAfter), kept and cleared as the left-out links are */
static struct {unsigned char exterior;short cx,cy;unsigned short point;} no_start[AW_PF_NO_START_MAX];
static int no_start_count;

static void words(char *out,int size,const char *fmt,...){
    va_list ap;
    va_start(ap,fmt);vsnprintf(out,(size_t)size,fmt,ap);va_end(ap);
}
static long cell_of(float v){return (long)floor(v/AW_PG_CELL);}
void AW_PathfindFree(void){
    if(steps)free(steps);
    steps=NULL;step_count=0;
    memset(seen,0,sizeof(seen));
}
int AW_PathfindSteps(void){return step_count;}
void AW_PathfindLeaveOutClear(void){left_out_count=0;memset(&start_at,0,sizeof(start_at));no_start_count=0;}
int AW_PathfindLeftOut(void){return left_out_count;}
int AW_PathfindLeaveOut(int k){
    const aw_pf_step_t *a=AW_PathfindStep(k-1),*b=AW_PathfindStep(k);int i;
    if(k<1 || !a || !b || left_out_count>=AW_PF_LEFT_OUT_MAX)return 0;
    for(i=0;i<left_out_count;i++)
        if(left_out[i].exterior==a->exterior && left_out[i].a==a->point && left_out[i].b==b->point &&
           left_out[i].acx==a->cell[0] && left_out[i].acy==a->cell[1] && left_out[i].bcx==b->cell[0] &&
           left_out[i].bcy==b->cell[1])return 0;
    left_out[left_out_count].exterior=a->exterior;
    left_out[left_out_count].acx=a->cell[0];left_out[left_out_count].acy=a->cell[1];left_out[left_out_count].a=a->point;
    left_out[left_out_count].bcx=b->cell[0];left_out[left_out_count].bcy=b->cell[1];left_out[left_out_count].b=b->point;
    left_out_count++;
    start_at.set=1;start_at.exterior=a->exterior;start_at.cx=a->cell[0];start_at.cy=a->cell[1];start_at.point=a->point;
    return 1;
}
int AW_PathfindLeaveOutStart(void){
    const aw_pf_step_t *a=AW_PathfindStep(0);int i;
    if(!a || no_start_count>=AW_PF_NO_START_MAX)return 0;
    for(i=0;i<no_start_count;i++)
        if(no_start[i].exterior==a->exterior && no_start[i].point==a->point && no_start[i].cx==a->cell[0] &&
           no_start[i].cy==a->cell[1])return 0;
    no_start[no_start_count].exterior=a->exterior;no_start[no_start_count].cx=a->cell[0];
    no_start[no_start_count].cy=a->cell[1];no_start[no_start_count].point=a->point;
    no_start_count++;
    return 1;
}
/* the player's box goes straight to the ground point POINT (AW_RouteStartAfter's CLEAR; CTX the player) */
static int start_clear(const float point[3],void *ctx){return AW_PathfindLineClear((edict_t *)ctx,point);}
/* the graph's number of the point POINT of the grid of cell CX,CY (-1 none) */
static int graph_point(const aw_pf_graph_t *g,const aw_pf_grid_t *grid,int cx,int cy,int point){
    int k;
    for(k=0;k<g->points;k++)
        if(g->index[k]==point && grid[g->grid[k]].cx==cx && grid[g->grid[k]].cy==cy)return k;
    return -1;
}
const aw_pf_step_t *AW_PathfindStep(int k){return k>=0 && k<step_count?&steps[k]:NULL;}
void AW_PathfindStepName(int k,char *out,int size){
    const aw_pf_step_t *s=AW_PathfindStep(k);
    if(!s)words(out,size,"no point");
    else if(s->exterior)words(out,size,"cell %d,%d point %u",s->cell[0],s->cell[1],(unsigned)s->point);
    else words(out,size,"the room's point %u",(unsigned)s->point);
}

/* the rows of the grids to load: outdoors the cells from CX,CY to the target's GX,GY (aw_pathfind.h AW_RouteCellRows:
 * MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, a cell without a grid, the player's and the target's included, passed over like
 * the cells between; NO_GRID set when none of them has one), in a room the map's own */
typedef struct {aw_pg_row_t row[AW_PF_GRIDS];int count;} rows_t;
static int exterior_rows(FILE *f,const aw_pg_file_t *t,long cx,long cy,long gx,long gy,rows_t *out,char *why,int size,
                         char *skipped,int skipped_size,int *no_grid){
    short gap[AW_PF_GRIDS][2];int gaps=0,k;
    skipped[0]=0;*no_grid=0;
    out->count=AW_RouteCellRows(f,t,cx,cy,gx,gy,out->row,gap,&gaps);
    if(out->count<0){
        out->count=0;
        words(why,size,"the target is in cell %ld,%ld, %ld by %ld cells from the player's %ld,%ld; a path route covers "
              "at most %d by %d cells",gx,gy,(gx>cx?gx-cx:cx-gx)+1,(gy>cy?gy-cy:cy-gy)+1,cx,cy,AW_PF_CELLS_SIDE,
              AW_PF_CELLS_SIDE);
        return 0;
    }
    for(k=0;k<gaps;k++)
        words(skipped+strlen(skipped),skipped_size-(int)strlen(skipped),"%s%d,%d",skipped[0]?" ":"",gap[k][0],
              gap[k][1]);
    if(!out->count){
        *no_grid=1;
        words(why,size,"none of the cells from the player's %ld,%ld to the target's %ld,%ld has a path grid",cx,cy,gx,
              gy);
    }
    return out->count;
}
static int room_rows(FILE *f,const aw_pg_file_t *t,const char *map,const char *cell,rows_t *out,char *why,int size){
    aw_pg_row_t r;long k=AW_PathGridFindMap(f,t,map,&r);
    out->count=0;
    while(k>=0 && k<t->grids && out->count<AW_PF_GRIDS && AW_PathGridRow(f,t,k,&r) && !strcmp(r.map,map)){
        out->row[out->count++]=r;k++;
    }
    if(!out->count)words(why,size,"the room \"%s\" (map %s) has no path grid; a path walk never guesses "
                         "through a room without one",cell,map);
    return out->count;
}

int AW_PathfindPlan(const float feet[3],const float goal[3],const float goal_global[3],aw_pf_plan_t *plan,char *why,
                    int size,char *about,int about_size){
    FILE *f=NULL;long file_size,cx=0,cy=0,bytes;aw_pg_file_t t;rows_t rows;aw_pf_grid_t grid[AW_PF_GRIDS];
    int k,j,points=0,links=0,seams=0,exterior,kind,usable=0,start=-1,dropped=0,skips=0;unsigned char *raw=NULL,*at;
    int skip[AW_PF_NO_START_MAX];
    void *block=NULL;
    unsigned short (*pairs)[2];unsigned short *route;aw_pf_graph_t g;char cell[64],skipped[96];const char *region;
    struct {unsigned char set,exterior;short cx,cy;unsigned short point;} start_from;
    memset(plan,0,sizeof(*plan));plan->start=plan->end=-1;
    why[0]=0;about[0]=0;skipped[0]=0;
    AW_PathfindFree();
    memcpy(&start_from,&start_at,sizeof(start_from));start_at.set=0;   /* the start a left-out link gave: this plan's */
    exterior=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(!exterior){words(why,size,"the player's cell is unknown");return AW_PF_ROUTE_NONE;}
    exterior=exterior==1;
    file_size=COM_FOpenFile((char *)grids_path,&f);
    if(!f || file_size<AW_PG_HEADER){
        if(f)fclose(f);
        words(why,size,"%s is not on this disk",grids_path);return AW_PF_ROUTE_NONE;
    }
    if(!AW_PathGridOpen(f,ftell(f),file_size,&t)){
        fclose(f);words(why,size,"%s is not a path grid table",grids_path);return AW_PF_ROUTE_NONE;
    }
    if(exterior){
        if(!goal_global){fclose(f);words(why,size,"the target is not outdoors");return AW_PF_ROUTE_NONE;}
        if(!exterior_rows(f,&t,cx,cy,cell_of(goal_global[0]),cell_of(goal_global[1]),&rows,why,size,skipped,
                          sizeof(skipped),&plan->no_grid)){fclose(f);return AW_PF_ROUTE_NONE;}
    }else if(!room_rows(f,&t,sv.name,cell,&rows,why,size)){fclose(f);return AW_PF_ROUTE_NONE;}
    /* the grids, as stored */
    for(k=0;k<rows.count;k++){points+=rows.row[k].points;links+=rows.row[k].links;}
    if(points>AW_PF_MAX_POINTS || links>AW_PF_MAX_LINKS){
        fclose(f);words(why,size,"%d points and %d links are more than a route reads (%d, %d)",points,links,
                        AW_PF_MAX_POINTS,AW_PF_MAX_LINKS);
        return AW_PF_ROUTE_NONE;
    }
    bytes=(long)points*(long)(6+1)+(long)links*2+AW_PF_MAX_SEAMS*4+AW_PF_GRIDS+8;
    if(!(raw=(unsigned char *)AW_TryMalloc((unsigned long)bytes))){
        fclose(f);words(why,size,"no memory for %ld bytes",bytes);return AW_PF_ROUTE_NONE;
    }
    pairs=(unsigned short (*)[2])raw;at=raw+AW_PF_MAX_SEAMS*4;
    for(k=0;k<rows.count;k++){
        short (*xyz)[3]=(short (*)[3])at;unsigned char *counts;unsigned short *to;
        at+=rows.row[k].points*6;
        to=(unsigned short *)at;at+=rows.row[k].links*2;
        counts=at;at+=rows.row[k].points;
        if(!AW_PathGridRead(f,&t,&rows.row[k],xyz,counts,to)){
            fclose(f);free(raw);
            words(why,size,"the path grid of %s is unreadable",exterior?"a cell":"the room");
            return AW_PF_ROUTE_NONE;
        }
        grid[k].exterior=exterior;grid[k].cx=rows.row[k].cx;grid[k].cy=rows.row[k].cy;
        grid[k].points=rows.row[k].points;grid[k].links=rows.row[k].links;
        grid[k].xyz=(const short (*)[3])xyz;grid[k].counts=counts;grid[k].to=to;
        if(((unsigned long)at)&1)at++;
    }
    fclose(f);
    /* the joins at the cells' borders */
    if(exterior){
        int base_a=0,base_b;
        for(k=0;k<rows.count;base_a+=grid[k].points,k++){
            base_b=base_a+grid[k].points;
            for(j=k+1;j<rows.count;base_b+=grid[j].points,j++)
                seams+=AW_RouteSeams(&grid[k],base_a,&grid[j],base_b,pairs+seams,AW_PF_MAX_SEAMS-seams);
        }
    }
    bytes=AW_RouteGraphBytes(points,links+2*seams)+(long)points*2;
    if(!(block=AW_TryMalloc((unsigned long)bytes))){free(raw);words(why,size,"no memory for %ld bytes",bytes);
                                                    return AW_PF_ROUTE_NONE;}
    AW_RouteGraphInit(&g,block,points,links+2*seams);
    route=(unsigned short *)((unsigned char *)block+AW_RouteGraphBytes(points,links+2*seams));
    if(!AW_RouteGraphBuild(&g,grid,rows.count,(const unsigned short (*)[2])pairs,seams)){
        free(raw);free(block);words(why,size,"the path grids do not fit together");return AW_PF_ROUTE_NONE;
    }
    /* every point in the scene's units; outdoors one outside the scene's ground is not used (GOTO-AVOIDANCE-ONE-SIDE-
     * ONLY-75: the ground in play, the frames the CHIM window holds counted: AW_PathfindInPlay) */
    if(exterior)for(k=0;k<g.points;k++){
        float local[3];
        g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local) && AW_PathfindInPlay(local);
        if(g.ok[k]){VectorCopy(local,g.at[k]);usable++;}
    }else usable=g.points;
    if(!usable){
        free(raw);free(block);
        words(why,size,"no point of the path grid%s is in the scene in play",rows.count>1?"s":"");
        return AW_PF_ROUTE_NONE;
    }
    /* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: the links this run left out, and the point the plan starts at after one */
    for(k=0;k<left_out_count;k++)if(left_out[k].exterior==(unsigned char)exterior){
        int a=graph_point(&g,grid,left_out[k].acx,left_out[k].acy,left_out[k].a);
        int b=graph_point(&g,grid,left_out[k].bcx,left_out[k].bcy,left_out[k].b);
        if(a>=0 && b>=0)dropped+=AW_RouteGraphDropLink(&g,a,b);
    }
    if(start_from.set && start_from.exterior==(unsigned char)exterior)
        start=graph_point(&g,grid,start_from.cx,start_from.cy,start_from.point);
    /* INTERACT-WALK-BLOCKED-BY-WANDERER-75: a first point found blocked from the player's place is no start: the
     * nearest other one he walks to straight */
    for(k=0;start<0 && k<no_start_count;k++)if(no_start[k].exterior==(unsigned char)exterior){
        int s=graph_point(&g,grid,no_start[k].cx,no_start[k].cy,no_start[k].point);
        if(s>=0)skip[skips++]=s;
    }
    if(skips){
        edict_t *p=sv.active && svs.maxclients==1 && svs.clients?svs.clients[0].edict:NULL;
        start=AW_RouteStartAfter(&g,feet,skip,skips,p?start_clear:NULL,p);
        if(start<0){
            free(raw);free(block);
            words(why,size,"no other grid point is walked to straight from the player's place (%d found blocked from "
                  "here)",skips);
            return AW_PF_ROUTE_NONE;
        }
    }
    kind=AW_RoutePlan(&g,feet,start,goal,route,points,plan);
    if(exterior)words(about,about_size,"%d cell%s from %ld,%ld to %ld,%ld (%d seam%s between them)%s%s%s",rows.count,
                      rows.count==1?"":"s",cx,cy,cell_of(goal_global[0]),cell_of(goal_global[1]),seams,seams==1?"":"s",
                      skipped[0]?"; cells without a grid, never entered: ":"",skipped,"");
    else words(about,about_size,"the room's path grid (%d points)",g.points);
    if(dropped){
        k=(int)strlen(about);
        words(about+k,about_size-k,"; %d blocked link%s left out%s",dropped,dropped==1?"":"s",start>=0 && !skips?
              ", from the last link's first point":"");
    }
    if(skips){
        k=(int)strlen(about);
        words(about+k,about_size-k,"; %d first point%s found blocked from the player's place not the start",skips,
              skips==1?"":"s");
    }
    if(kind==AW_PF_ROUTE_GRID &&
       (steps=(aw_pf_step_t *)AW_TryMalloc((unsigned long)sizeof(aw_pf_step_t)*(unsigned long)plan->count))!=NULL){
        for(k=0;k<plan->count;k++){
            int n=route[k],e;
            VectorCopy(g.at[n],steps[k].at);
            steps[k].exterior=(unsigned char)exterior;steps[k].point=g.index[n];
            steps[k].cell[0]=(short)grid[g.grid[n]].cx;steps[k].cell[1]=(short)grid[g.grid[n]].cy;
            steps[k].seam=0;
            if(k)for(e=g.first[route[k-1]];e<g.first[route[k-1]+1];e++)if(g.to[e]==n)steps[k].seam=g.seam[e];
        }
        step_count=plan->count;
    }else if(kind==AW_PF_ROUTE_GRID){kind=AW_PF_ROUTE_NONE;words(why,size,"no memory for its points");}
    else if(kind==AW_PF_ROUTE_NONE)words(why,size,"the grid's points are not reached from the player");
    plan->kind=kind;
    free(raw);free(block);
    return kind;
}

/* the speed of an actor near the walker, from its place a moment ago (the ambient walkers move by their place, not
 * by a speed: aw_ambient.c) */
static void actor_speed(int num,const float *at,float *vel){
    int k,free_slot=-1,oldest=0;double dt;
    vel[0]=vel[1]=0;
    for(k=0;k<SEEN_MAX;k++){
        if(seen[k].num==num){
            dt=realtime-seen[k].t;
            if(dt>0.02 && dt<1){vel[0]=(float)((at[0]-seen[k].at[0])/dt);vel[1]=(float)((at[1]-seen[k].at[1])/dt);}
            if(dt>0.02){seen[k].at[0]=at[0];seen[k].at[1]=at[1];seen[k].t=realtime;}
            return;
        }
        if(!seen[k].num && free_slot<0)free_slot=k;
        if(seen[k].t<seen[oldest].t)oldest=k;
    }
    k=free_slot>=0?free_slot:oldest;
    seen[k].num=num;seen[k].at[0]=at[0];seen[k].at[1]=at[1];seen[k].t=realtime;
}
int AW_PathfindAvoid(edict_t *p,const float to[3],float goal_distance,int skip,float move[2],char *who,int size){
    aw_pf_actor_t o[AW_PF_NEAR_MAX];int nums[AW_PF_NEAR_MAX],n=0,i,hit;float self[3],fwd[2],len,speed,half,half_z;
    vec3_t eye,other;trace_t tr;
    move[0]=0;move[1]=1;if(size>0)who[0]=0;
    fwd[0]=to[0]-p->v.origin[0];fwd[1]=to[1]-p->v.origin[1];
    len=(float)sqrt(fwd[0]*fwd[0]+fwd[1]*fwd[1]);
    speed=(float)sqrt(p->v.velocity[0]*p->v.velocity[0]+p->v.velocity[1]*p->v.velocity[1]);
    if(len<1 || speed<1)return -1;
    fwd[0]/=len;fwd[1]/=len;
    VectorCopy(p->v.origin,self);self[2]+=p->v.mins[2];
    half=p->v.maxs[0];half_z=(p->v.maxs[2]-p->v.mins[2])*.5f;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    for(i=1;i<sv.num_edicts && n<AW_PF_NEAR_MAX;i++){
        edict_t *e=EDICT_NUM(i);const char *c;float d[2];int fights=0;
        if(i==skip || e->free || !e->v.classname)continue;
        c=pr_strings+e->v.classname;
        if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))continue;
        /* DBG-GOTO-AVOIDS-DISABLED-ACTOR-75: a disabled one keeps its edict, with no model and no collision */
        if(!AW_RouteActorDrawn(e->v.modelindex))continue;
        d[0]=e->v.origin[0]-self[0];d[1]=e->v.origin[1]-self[1];
        if(d[0]*d[0]+d[1]*d[1]>AW_PF_LOOK*AW_PF_LOOK*4)continue;
        memset(&o[n],0,sizeof(o[n]));
        VectorCopy(e->v.origin,o[n].at);o[n].at[2]+=e->v.mins[2];
        o[n].half=e->v.maxs[0]>=1?e->v.maxs[0]:AW_PERSON_HALF_X;
        o[n].half_z=(e->v.maxs[2]-e->v.mins[2])*.5f;
        o[n].dead=AW_ActorIsDead(e);
        AW_CombatTargetOf(e,&fights);
        o[n].hostile=!o[n].dead && fights;
        actor_speed(i,e->v.origin,o[n].vel);
        /* only one the walker can see (OpenMW: the line of sight between them) */
        VectorCopy(e->v.origin,other);other[2]+=e->v.view_ofs[2]>0?e->v.view_ofs[2]:o[n].half_z;
        tr=SV_Move(eye,vec3_origin,vec3_origin,other,MOVE_NOMONSTERS,p);
        if(tr.fraction<1)continue;
        nums[n++]=i;
    }
    hit=AW_RouteAvoid(self,fwd,speed,half,half_z,speed>0?goal_distance/speed:0,o,n,move);
    if(hit<0)return -1;
    {
        edict_t *e=EDICT_NUM(nums[hit]);eval_t *v=GetEdictFieldValue(e,"aw_source_id");
        words(who,size,"%s%s",v && v->string?pr_strings+v->string:e->v.netname?pr_strings+e->v.netname:"someone",
              o[hit].dead?" (a body)":"");
        return nums[hit];
    }
}
static void lr_probes(edict_t *p,int type);
static aw_lr_io_t lr_io;
int AW_PathfindSideOpen(edict_t *p,const float to[3],int side,int past){
    float d[2],len,dir[2],end[3];int blocker,kind;
    d[0]=to[0]-p->v.origin[0];d[1]=to[1]-p->v.origin[1];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<1)return 1;
    /* the right of the way is the way turned a quarter clockwise */
    dir[0]=d[1]/len*(float)side;dir[1]=-d[0]/len*(float)side;
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the box walked AW_PF_SIDE_LOOK to that side as the player's movement takes the
     * ground (aw_localroute.h AW_LocalWalk: steps of AW_LR_STEP, each up or down a walkable slope or a step, swept up at
     * its low end and across at its high end), never one level sweep: on a hillside that met the ground itself and read
     * both sides shut (the stall at leg 5 of the main quest's first rung, Balmora's hillside) */
    lr_probes(p,MOVE_NORMAL);
    kind=AW_LocalWalk(&lr_io,p->v.origin,dir,AW_PF_SIDE_LOOK,AW_LR_STEP,end,&blocker,NULL);
    if(kind==AW_LR_OPEN)return 1;
    if(kind!=AW_LR_SOLID || past<=0 || past>=sv.num_edicts || blocker!=past)return 0;
    /* only the one in the way met on that side: open when the walls and fixed shapes let the box by (MOVE_NOMONSTERS
     * passes every box but the map's and the brush models') */
    lr_probes(p,MOVE_NOMONSTERS);
    return AW_LocalWalk(&lr_io,p->v.origin,dir,AW_PF_SIDE_LOOK,AW_LR_STEP,end,&blocker,NULL)==AW_LR_OPEN;
}
int AW_PathfindBeingAhead(edict_t *p,const float to[3],int skip,int *side){
    vec3_t end;trace_t tr;float d[2],len,rel[2];edict_t *e;const char *c;int fights=0;
    if(side)*side=0;
    d[0]=to[0]-p->v.origin[0];d[1]=to[1]-p->v.origin[1];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<1)return 0;
    d[0]/=len;d[1]/=len;
    /* the box's way 24 units on (aw_interact.c walk_blocker's trace) */
    VectorCopy(p->v.origin,end);end[0]+=d[0]*24;end[1]+=d[1]*24;
    tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    e=tr.ent;
    if(tr.fraction>=1 || !e || e==sv.edicts || e->free || !e->v.classname || NUM_FOR_EDICT(e)==skip)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    if(AW_ActorIsDead(e))return 0;                          /* a body never steps off the way */
    AW_CombatTargetOf(e,&fights);
    if(fights)return 0;                                     /* the walker's own fight is fought, never waited for */
    /* its side of the way: the way turned a quarter clockwise is the right */
    rel[0]=e->v.origin[0]-p->v.origin[0];rel[1]=e->v.origin[1]-p->v.origin[1];
    if(side)*side=rel[0]*d[1]-rel[1]*d[0]>=0?1:-1;
    return NUM_FOR_EDICT(e);
}
int AW_PathfindLineClear(edict_t *p,const float to[3]){
    vec3_t end;trace_t tr;
    VectorCopy(to,end);end[2]-=p->v.mins[2];          /* the box's middle above the point */
    tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
    return tr.fraction>=1 && !tr.startsolid;
}

/* ---- the local route (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, aw_localroute.h) ----
 * The probes: the player's standing box traced through the map and the brush models (MOVE_NOMONSTERS: the people and
 * creatures are met by the walk's look ahead and waits, never planned round as fixed shapes), nothing moved, nothing
 * touched (SV_Move only). The search, its lattice and the route followed are one block allocated at a run's first
 * local plan and freed at its end; the failed approaches are kept for the scene in play (cleared when it changes and at
 * New Game), 16 of them. */
typedef struct {edict_t *p;int type;} lr_probe_t;
typedef struct {aw_lr_search_t s;float follow[AW_LR_POINTS][3];int points;int drop_at;float drop[2][3];} lr_block_t;
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the drops every plan from now takes (aw_localroute.h DROPS; 0: none) */
static float lr_drop_most,lr_drop_look,lr_land_lo,lr_land_hi;
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77, ROUTE-WALK-DETOUR-LEAVES-LINE-77: their swims and their corridor (0: none) */
static int lr_swim_on;static float lr_swim_surface,lr_corr_ax,lr_corr_ay,lr_corr_bx,lr_corr_by,lr_corr_half;
#define LR_HEAD ((sizeof(lr_block_t)+7)&~(size_t)7)   /* the lattice after it, on an 8-byte boundary */
static lr_block_t *lr;                /* the run's block, NULL none (AW_PathfindLocalFree) */
static lr_probe_t lr_who;
static aw_lr_fails_t lr_fails;
static unsigned long lr_scene;       /* the scene they belong to (its name's hash; 0 none) */
static int lr_blocker(const trace_t *tr){return tr->ent && tr->ent!=sv.edicts?NUM_FOR_EDICT(tr->ent):0;}
#define LR_ON_LAND 1.0f   /* the world's own floor within this under the floor found: the box stands on the land */
static int lr_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    const lr_probe_t *w=(const lr_probe_t *)context;edict_t *e=w->p;vec3_t a,b;trace_t tr,land;int c;float lo,hi;
    *blocker=-1;
    a[0]=x;a[1]=y;a[2]=top;
    if(aw_chim_ground && !aw_chim_ground(a))return AW_LR_UNLOADED;   /* the CHIM world does not hold the ground there */
    b[0]=x;b[1]=y;b[2]=bottom;
    sv_move_world=&land;                           /* the same trace's world part: the land alone */
    tr=SV_Move(a,e->v.mins,e->v.maxs,b,w->type,e);
    sv_move_world=NULL;
    if(tr.startsolid || tr.allsolid){*blocker=lr_blocker(&tr);return AW_LR_SOLID;}
    if(tr.fraction>=1)return AW_LR_DROP;
    *z=tr.endpos[2];*nz=tr.plane.normal[2];
    VectorCopy(tr.endpos,a);                       /* the box's middle standing there */
    c=SV_PointContents(a);
    if(c==CONTENTS_WATER || c==CONTENTS_SLIME || c==CONTENTS_LAVA)return AW_LR_WATER;
    /* on an object's top, not the land (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75, aw_localroute.h): in a CHIM exterior
     * frame the world's own hull is the grafted land, the placed rocks and houses and the brush models come after it;
     * a floor above the world's own is an object's. Elsewhere (a room, a map that is no frame) all is the land. */
    if(aw_chim_ground_span && aw_chim_ground_span(a,&lo,&hi) &&
       (land.fraction>=1 || land.endpos[2]<tr.endpos[2]-LR_ON_LAND))*blocker=lr_blocker(&tr);
    return AW_LR_OPEN;
}
static int lr_sweep(void *context,const float a[3],const float b[3],int *blocker){
    const lr_probe_t *w=(const lr_probe_t *)context;edict_t *ent=w->p;vec3_t s,e;trace_t tr;
    VectorCopy(a,s);VectorCopy(b,e);
    tr=SV_Move(s,ent->v.mins,ent->v.maxs,e,w->type,ent);
    if(tr.fraction>=1 && !tr.startsolid)return 1;
    *blocker=lr_blocker(&tr);
    return 0;
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77 (aw_localroute.h SWIMS): the water he swims in at X Y Z, as SV_CheckWater reads his
 * box's middle (sv_phys.c: waterlevel 2): water or slime; lava is walked (LAVA.md) */
static int lr_water(void *context,float x,float y,float z){
    vec3_t a;int c;
    (void)context;
    a[0]=x;a[1]=y;a[2]=z;
    c=SV_PointContents(a);
    return c==CONTENTS_WATER || c==CONTENTS_SLIME;
}
static void lr_probes(edict_t *p,int type){
    lr_who.p=p;lr_who.type=type;
    lr_io.context=&lr_who;lr_io.floor=lr_floor;lr_io.sweep=lr_sweep;lr_io.water=lr_water;
}
int AW_PathfindFloorUnder(edict_t *p,float x,float y,float top,float bottom,float *z,float *nz){
    lr_probe_t who;int blocker;
    who.p=p;who.type=MOVE_NOMONSTERS;   /* the plans' own probe (AW_PathfindLocalBegin), its state left as it is */
    return lr_floor(&who,x,y,top,bottom,z,nz,&blocker);
}
/* WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES): asked where he stands, the plans' own probe, its state left */
static void lr_ask(aw_lr_io_t *io,lr_probe_t *who,edict_t *p){
    memset(io,0,sizeof(*io));
    who->p=p;who->type=MOVE_NOMONSTERS;
    io->context=who;io->floor=lr_floor;
}
int AW_PathfindLedge(edict_t *p,float x,float y,float *z){
    aw_lr_io_t io;lr_probe_t who;
    lr_ask(&io,&who,p);
    return AW_LocalFloor(&io,x,y,p->v.origin[2],z);
}
int AW_PathfindBend(edict_t *p,const float (*route)[3],int points,int seg,float to[3]){
    aw_lr_io_t io;lr_probe_t who;
    if(!((int)p->v.flags&FL_ONGROUND) || p->v.waterlevel>=2)return 0;   /* in the air or swimming: no floor to keep to */
    lr_ask(&io,&who,p);
    return AW_LocalBend(&io,route,points,seg,p->v.origin,to,NULL);
}
/* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT): his trail in the scene in play and the back-out */
static aw_lr_trail_t lr_trail;
static aw_lr_back_t lr_back;
static void lr_scene_now(void){
    unsigned long h=5381;const char *c;
    for(c=sv.name;*c;c++)h=h*33u+(unsigned char)*c;
    if(!h)h=1;
    if(h!=lr_scene){AW_LocalFailsClear(&lr_fails);AW_LocalTrailClear(&lr_trail);lr_scene=h;}
}
unsigned long AW_PathfindLocalBytes(void){
    unsigned long most=0,b;int k;
    for(k=0;k<AW_LR_SIZES;k++){b=AW_LocalSearchBytes(AW_LocalSize(k));if(b>most)most=b;}
    return (unsigned long)LR_HEAD+most;
}
int AW_PathfindLocalBegin(edict_t *p,const float goal[3],int goal_level,float reach,int k,const float *from){
    float start[3];
    if(!lr){
        lr=(lr_block_t *)AW_TryMalloc(AW_PathfindLocalBytes());
        if(!lr)return 0;
        lr->points=0;lr->drop_at=-1;
    }
    lr_scene_now();
    lr_probes(p,MOVE_NOMONSTERS);
    if(from){start[0]=from[0];start[1]=from[1];start[2]=from[2];}
    else VectorCopy(p->v.origin,start);
    AW_LocalSearchBegin(&lr->s,(unsigned char *)lr+LR_HEAD,AW_LocalSize(k),AW_LocalSpacing(k),start,goal,
                        goal_level,reach,&lr_io,&lr_fails,realtime);
    if(lr_drop_most>0)AW_LocalSearchDrops(&lr->s,lr_drop_most,lr_drop_look,lr_land_lo,lr_land_hi);
    if(lr_swim_on)AW_LocalSearchSwim(&lr->s,lr_swim_surface);   /* ROUTE-WALK-SWIM-POINT-NO-WAY-77 */
    if(lr_corr_half>0){   /* ROUTE-WALK-DETOUR-LEAVES-LINE-77 */
        float a[2],b[2];
        a[0]=lr_corr_ax;a[1]=lr_corr_ay;b[0]=lr_corr_bx;b[1]=lr_corr_by;
        AW_LocalSearchCorridor(&lr->s,a,b,lr_corr_half);
    }
    return 1;
}
void AW_PathfindLocalDrops(float most,float look,float land_lo,float land_hi){
    lr_drop_most=most>0?most:0;lr_drop_look=look;lr_land_lo=land_lo;lr_land_hi=land_hi;
}
void AW_PathfindLocalSwim(int on,float surface){lr_swim_on=on!=0;lr_swim_surface=surface;}
void AW_PathfindLocalCorridor(const float *a,const float *b,float half){
    if(!a || !b || !(half>0)){lr_corr_half=0;return;}
    lr_corr_ax=a[0];lr_corr_ay=a[1];lr_corr_bx=b[0];lr_corr_by=b[1];lr_corr_half=half;
}
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77: the last plan's wall, named. The probe that closed the step names an entity it met
 * (WALL_BLOCKER above 0: a door, a brush model; AW_PathfindBlockerName), and that is the wall. A placed model of a
 * CHIM frame collides as the map (blocker 0), so no probe of the plan says which placement stopped it: the frame says
 * only which placement a ray along the step meets (aw_inspect.h aw_chim_pick, as the inspect pin asks it), at the box's
 * middle and 12 under and over it, from the step's start to a step past its end, among the placements alone (the land
 * between is not looked at). That placement is named with *CANDIDATE 1, always: a candidate, never the wall. Up to
 * 30e2c3b714 it was named the wall with nothing to say it might not be; up to cec6ba7664 it was CONFIRMED where the
 * box, traced again along the step at its start's height, stopped on the map within the box's half diagonal of where
 * the ray met it, which a model behind a nearer obstruction passes (the box's front short of it), and the step's own
 * level sweep is at the higher end's height (aw_localroute.c judge), not the start's */
int AW_PathfindLocalWall(float at[3],char *name,int size,int *candidate){
    const aw_lr_search_t *s=lr?&lr->s:NULL;
    name[0]=0;*candidate=0;
    if(!s || s->wall_kind==AW_LR_OPEN)return AW_LR_OPEN;
    at[0]=s->wall_to[0];at[1]=s->wall_to[1];at[2]=s->wall_to[2];
    if(s->wall_kind!=AW_LR_SOLID)return s->wall_kind;
    if(s->wall_blocker<=0 && aw_chim_pick){
        static const float lift[3]={0,-12,12};aw_chim_pick_t hit;float a[3],b[3];int k;
        for(k=0;k<3;k++){
            a[0]=s->wall_from[0];a[1]=s->wall_from[1];a[2]=s->wall_from[2]+lift[k];
            b[0]=2*s->wall_to[0]-s->wall_from[0];b[1]=2*s->wall_to[1]-s->wall_from[1];b[2]=a[2];
            if(aw_chim_pick(a,b,&hit)){
                *candidate=1;   /* a ray's, not the closing probe's */
                words(name,size,"%s (reference %u, model %u) at local %ld %ld %ld",hit.name[0]?hit.name:"a placed model",
                      hit.ref,hit.model,(long)hit.origin[0],(long)hit.origin[1],(long)hit.origin[2]);
                return AW_LR_SOLID;
            }
        }
    }
    AW_PathfindBlockerName(s->wall_blocker,name,size);
    return AW_LR_SOLID;
}
int AW_PathfindLocalRun(void){
    if(!lr)return AW_LR_NONE;
    if(lr->s.state!=AW_LR_RUNNING)return lr->s.state;
    return AW_LocalSearchRun(&lr->s,AW_LR_FRAME_TRACES);
}
const aw_lr_search_t *AW_PathfindLocal(void){return lr?&lr->s:NULL;}
int AW_PathfindLocalTake(void){
    if(!lr)return 0;
    memcpy(lr->follow,lr->s.route,sizeof(lr->follow));lr->points=lr->s.points;
    lr->drop_at=lr->s.drop_at;
    VectorCopy(lr->s.drop_from,lr->drop[0]);VectorCopy(lr->s.drop_to,lr->drop[1]);
    return lr->points;
}
int AW_PathfindLocalDrop(float from[3],float to[3]){
    if(!lr || lr->drop_at<0 || lr->drop_at+1>=lr->points)return -1;
    VectorCopy(lr->drop[0],from);VectorCopy(lr->drop[1],to);
    return lr->drop_at;
}
const float (*AW_PathfindLocalRoute(int *points))[3]{
    *points=lr?lr->points:0;
    if(!lr)return NULL;
    return (const float (*)[3])lr->follow;
}
void AW_PathfindLocalLooks(int most){if(lr)AW_LocalSearchLooks(&lr->s,most);}
int AW_PathfindLocalNotThere(void){return lr?AW_LocalSearchNotThere(&lr->s):0;}
void AW_PathfindLocalFree(void){if(lr)free(lr);lr=NULL;}
/* WALK-STUCK-NEAREST-ROAD-77 (aw_localroute.h A LINE) */
void AW_PathfindLineBegin(edict_t *p,aw_lr_line_t *l,const float (*way)[3],const unsigned char *marks,int points,
                          float reach,float level){
    lr_probes(p,MOVE_NOMONSTERS);   /* the map and the brush models, as the plans' */
    AW_LocalLineBegin(l,&lr_io,way,marks,points,reach,level);
}
int AW_PathfindLineRun(edict_t *p,aw_lr_line_t *l){
    lr_probes(p,MOVE_NOMONSTERS);
    return AW_LocalLineRun(l,AW_LR_FRAME_TRACES);
}
void AW_PathfindFailAdd(const float at[3],const float dir[2],int being){
    lr_scene_now();
    AW_LocalFailAdd(&lr_fails,at,dir,being,realtime);
}
int AW_PathfindFails(void){
    int i,n=0;
    lr_scene_now();
    for(i=0;i<AW_LR_FAILS;i++)if(lr_fails.f[i].used && !(lr_fails.f[i].used&AW_LR_FAIL_ASIDE) &&
        (lr_fails.f[i].until==0 || lr_fails.f[i].until>realtime))n++;
    return n;
}
void AW_PathfindFailsClear(void){AW_LocalFailsClear(&lr_fails);lr_scene=0;}
void AW_PathfindFailsAge(void){lr_scene_now();AW_LocalFailsAge(&lr_fails);}
int AW_PathfindFailsForget(void){lr_scene_now();return AW_LocalFailsForget(&lr_fails,realtime);}
void AW_PathfindFailsAside(int on){AW_LocalFailsAside(&lr_fails,on);}
int AW_PathfindTrailAdd(edict_t *p){
    lr_scene_now();
    if(!((int)p->v.flags&FL_ONGROUND) || p->v.waterlevel>=2)return 0;   /* in the air, swimming: no place stood on */
    return AW_LocalTrailAdd(&lr_trail,p->v.origin);
}
int AW_PathfindTrailCount(void){lr_scene_now();return lr_trail.n;}
void AW_PathfindTrailClear(void){AW_LocalTrailClear(&lr_trail);}
int AW_PathfindBackoutBegin(edict_t *p){
    lr_scene_now();
    lr_probes(p,MOVE_NOMONSTERS);   /* the map and the brush models, as the plans' */
    AW_LocalBackBegin(&lr_back,&lr_trail,p->v.origin,&lr_io);
    return lr_back.state;
}
int AW_PathfindBackoutRun(edict_t *p){
    if(lr_back.state!=AW_LR_RUNNING)return lr_back.state;
    lr_probes(p,MOVE_NOMONSTERS);
    return AW_LocalBackRun(&lr_back,AW_LR_FRAME_TRACES);
}
const aw_lr_back_t *AW_PathfindBackout(void){return &lr_back;}
int AW_PathfindBackoutTaken(void){
    int n;
    if(lr_back.state!=AW_LR_FOUND)return 0;
    lr_scene_now();
    n=AW_LocalBackFails(&lr_back,&lr_fails,AW_LR_BACK_FAILS,realtime);
    AW_LocalTrailCut(&lr_trail,lr_back.pick);
    lr_back.state=AW_LR_NONE;   /* taken once */
    return n;
}
/* ---- a point's place (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, aw_pathfind.h): read only, SV_Move through the local
 * route's probes, at a point's credit only ---- */
/* aw_localroute.h aw_lr_land_t: the player's box, or a point, dropped */
static int lr_land(void *context,float x,float y,float top,float bottom,int box,float *z,float n[3]){
    const lr_probe_t *w=(const lr_probe_t *)context;edict_t *e=w->p;vec3_t a,b;trace_t tr;
    a[0]=b[0]=x;a[1]=b[1]=y;a[2]=top;b[2]=bottom;
    tr=box?SV_Move(a,e->v.mins,e->v.maxs,b,w->type,e):SV_Move(a,vec3_origin,vec3_origin,b,w->type,e);
    if(tr.startsolid || tr.allsolid)return 0;
    if(tr.fraction>=1)return -1;
    *z=tr.endpos[2];VectorCopy(tr.plane.normal,n);
    return 1;
}
int AW_PathfindPointSurface(edict_t *p,const float point[3],int middle,float *floor_z,int *kind){
    float half=-p->v.mins[2],o,top,bottom,z=0,nz=0,dir[2],len,walk,end[3],tol;int k,blocker,have;
    if(floor_z)*floor_z=0;
    if(kind)*kind=AW_LR_OPEN;
    lr_scene_now();
    lr_probes(p,MOVE_NOMONSTERS);   /* the map and the brush models; the people are the walk's waits */
    /* 1. the point's own floor: P's box dropped at its x y, from a step over it to a player's height under it; a
     *    place given as a box middle (MIDDLE: the HUD's) may be a floor's height too: the range a box height wider.
     *    A point the box cannot stand on (by a counter, in a corner: the grid's points stand close to them) keeps its
     *    own height: the walk below then ends short of it */
    o=point[2]+(middle?0:half);
    top=o+AW_LR_STEP_HEIGHT+AW_LR_RISE_MARGIN+(middle?half:0);
    bottom=o-AW_PF_POINT_FLOOR-(middle?half:0);
    k=lr_floor(&lr_who,point[0],point[1],top,bottom,&z,&nz,&blocker);
    if(k==AW_LR_SOLID)k=lr_floor(&lr_who,point[0],point[1],o,bottom,&z,&nz,&blocker);   /* a low ceiling over it */
    /* GRID-POINT-IN-SLOPE-NOT-COUNTED-78: a point inside a slope (aw_localroute.h AW_LocalSlopeFloor). In the Balmora
     * Guild of Fighters (map bmfighters, Interior) point 30 lies in the stairs at local 248 66 -62: the ground under it
     * is 7.5 higher and the box stands there with its feet at -47. Neither start above was free, the point kept its own
     * height, and he stood on it and was told "another floor" */
    if(k==AW_LR_SOLID && AW_LocalSlopeFloor(&lr_who,lr_land,point,o,half,p->v.maxs,&z)){k=AW_LR_OPEN;nz=1;}
    if(k==AW_LR_UNLOADED){if(kind)*kind=k;return AW_PF_SURF_UNLOADED;}
    have=(k==AW_LR_OPEN && nz>=AW_LR_WALKABLE_Z) || k==AW_LR_WATER;   /* a floor (under the water too: a ford) */
    if(k==AW_LR_SOLID){have=1;z=o;}
    if(have && floor_z)*floor_z=z-half;
    /* 2. joined: P's box walked from where he stands toward its x y by the walk's step rule, up to the point's own
     *    window (AW_RoutePointAt) short of it; the rest counted at the steepest walkable rise and a step */
    dir[0]=point[0]-p->v.origin[0];dir[1]=point[1]-p->v.origin[1];len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);
    if(len>0.01f){dir[0]/=len;dir[1]/=len;}else{dir[0]=1;dir[1]=0;len=0;}
    walk=len-AW_RoutePointAt(p->v.maxs[0]);
    if(walk>0)k=AW_LocalWalk(&lr_io,p->v.origin,dir,walk,AW_LR_STEP,end,&blocker,NULL);
    else{walk=0;k=AW_LR_OPEN;VectorCopy(p->v.origin,end);}
    if(kind)*kind=k;
    if(k==AW_LR_UNLOADED)return AW_PF_SURF_UNLOADED;
    if(k!=AW_LR_OPEN)return AW_PF_SURF_NOWAY;
    if(!have)return AW_PF_SURF_NONE;
    tol=AW_PF_SURF_SAME_Z+(len>walk?(len-walk)*AW_LR_SLOPE_RISE+AW_LR_STEP_HEIGHT:0);
    return fabs(end[2]-z)<=tol?AW_PF_SURF_SAME:AW_PF_SURF_OTHER;
}
/* ---- in play, and the ground ahead (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, aw_pathfind.h): read only ---- */
int ChimChunks_WindowCell(const vec3_t origin,int *cx,int *cy,int *held);   /* chim/chim_chunks.c (aw_actors.h) */
int AW_PathfindInPlay(const float *local){
    int cx=0,cy=0,held=0,window;
    if(AW_WorldContains(sv.name,local))return AW_RouteInPlay(1,0,0);
    window=ChimChunks_WindowCell(local,&cx,&cy,&held);
    return AW_RouteInPlay(0,window,held);
}
int AW_PathfindWayAhead(edict_t *p,const float to[3],float ahead,int *blocker){
    float d[2],len,end[3];int b=-1,kind;
    if(blocker)*blocker=-1;
    d[0]=to[0]-p->v.origin[0];d[1]=to[1]-p->v.origin[1];len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<1 || ahead<=0)return AW_LR_OPEN;
    d[0]/=len;d[1]/=len;
    lr_probes(p,MOVE_NOMONSTERS);
    kind=AW_LocalWalk(&lr_io,p->v.origin,d,ahead<len?ahead:len,AW_LR_STEP,end,&b,NULL);
    if(blocker)*blocker=b;
    return kind;
}
void AW_PathfindBlockerName(int blocker,char *out,int size){
    edict_t *e;
    if(blocker<=0 || blocker>=sv.num_edicts){words(out,size,"the map");return;}
    e=EDICT_NUM(blocker);
    if(e->free){words(out,size,"entity %d",blocker);return;}
    words(out,size,"%s (entity %d)",e->v.netname && pr_strings[e->v.netname]?pr_strings+e->v.netname:
          e->v.classname?pr_strings+e->v.classname:"an entity",blocker);
}
