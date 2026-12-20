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
 * Nothing here runs while no path run is on: no frame work, no memory but the few words below. */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_tryalloc.h"     /* the allocations that can say no (SDK-MALLOC-TRAPS-52) */
#include "aw_world.h"
#include "aw_activate.h"      /* AW_PERSON_HALF_X */
#include "aw_pathfind.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */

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
    /* every point in the scene's units; outdoors one outside the scene's ground is not used */
    if(exterior)for(k=0;k<g.points;k++){
        float local[3];
        g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local) && AW_WorldContains(sv.name,local);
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
int AW_PathfindSideOpen(edict_t *p,const float to[3],int side,int past){
    vec3_t end;trace_t tr;float d[2],len;
    d[0]=to[0]-p->v.origin[0];d[1]=to[1]-p->v.origin[1];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(len<1)return 1;
    /* the right of the way is the way turned a quarter clockwise */
    VectorCopy(p->v.origin,end);end[0]+=d[1]/len*side*AW_PF_SIDE_LOOK;end[1]-=d[0]/len*side*AW_PF_SIDE_LOOK;
    tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    if(tr.fraction>=1)return 1;
    if(past<=0 || past>=sv.num_edicts || tr.ent!=EDICT_NUM(past))return 0;
    /* only the one in the way met on that side: open when the walls and fixed shapes let the box by (MOVE_NOMONSTERS
     * passes every box but the map's and the brush models') */
    tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
    return tr.fraction>=1;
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
