/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_pathfind_rules.c alone (DBG-PATHFIND-73): the path grid table read back (rows found by cell and by room, a bad
 * size or a link out of its grid refused); on a small made-up grid the route rules: the shortest way by length (not by
 * the number of points), one-way links kept, the end the start reaches nearest the goal (said when another point is
 * nearer), two neighbouring cells joined only where their points meet at the border, OpenMW's straight and
 * past-the-first-point rules; and the look ahead that steps the walker aside (to the side away from the one in the
 * way, never for a hostile one, nobody behind or out of reach, half the correction for a body); the window of a long
 * way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the goal of one plan within 4 x 4 cells, Seyda Neen to Balmora among them),
 * and the cells an outdoor route reads (a cell without a grid passed over, the player's and the target's included).
 * GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the body's state from the engine's flags, what each place expects, and when a
 * route point counts (the four checks; never a hold, a stall or the proximity alone), Wolverine Hall's dock case, the
 * expected-state table and the frame rate's window.
 * With two arguments (TABLE EXPECT), the reader agrees with tools/path_grid_lut.py on every row, point and link. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_pathfind.h"

static int near(float a,float b,float e){return fabs(a-b)<=e;}

/* ---- a table written here, the layout of aw_pathfind.h ---- */
static void put16(FILE *f,unsigned v){fputc((int)(v>>8&255),f);fputc((int)(v&255),f);}
static void put32(FILE *f,unsigned long v){put16(f,(unsigned)(v>>16));put16(f,(unsigned)(v&65535u));}
typedef struct {const char *map;int cx,cy,points;const short (*xyz)[3];const unsigned char *counts;int links;
                const unsigned short *to;} grid_t;
static long write_table(FILE *f,const grid_t *g,int n,int spoil){
    int k,i;unsigned long points=0,links=0;
    for(k=0;k<n;k++){points+=(unsigned long)g[k].points;links+=(unsigned long)g[k].links;}
    fwrite("AWPG",1,4,f);put16(f,1);put16(f,0);put32(f,(unsigned long)n);put32(f,points);put32(f,links);put32(f,0);
    points=links=0;
    for(k=0;k<n;k++){
        char map[AW_PG_MAP];memset(map,0,sizeof(map));strncpy(map,g[k].map,sizeof(map)-1);
        fwrite(map,1,AW_PG_MAP,f);
        put16(f,(unsigned)(g[k].cx&0xFFFF));put16(f,(unsigned)(g[k].cy&0xFFFF));put32(f,points);put32(f,links);
        put16(f,(unsigned)g[k].points);put16(f,(unsigned)g[k].links);
        points+=(unsigned long)g[k].points;links+=(unsigned long)g[k].links;
    }
    for(k=0;k<n;k++)for(i=0;i<g[k].points;i++){
        put16(f,(unsigned)(g[k].xyz[i][0]&0xFFFF));put16(f,(unsigned)(g[k].xyz[i][1]&0xFFFF));
        put16(f,(unsigned)(g[k].xyz[i][2]&0xFFFF));fputc(g[k].counts[i],f);fputc(0,f);
    }
    for(k=0;k<n;k++)for(i=0;i<g[k].links;i++)put16(f,spoil && k==n-1 && i==0?(unsigned)g[k].points:g[k].to[i]);
    fflush(f);
    return ftell(f);
}

/* the made-up grids. Cell 0,0: 0 (0,0) - 1 (1000,0) the long way round by 4 (500,800), the short way by 2 (333,0)
 * and 3 (666,0) - 1, so the cheapest is three links and the fewest two; 1 -> 5 (1000,1000) one way only; 6
 * (4000,8150) near the north border. Cell 0,1: 0 (4000,60) meets cell 0,0's point 6 across the border (102 apart);
 * 1 (4100,40,300) is as near flat but 300 higher (no join); 2 (4000,2000). Cell 1,1 (a corner away): 0 (10,10), never
 * joined to cell 0,0. */
static const short a_xyz[7][3]={{0,0,0},{1000,0,0},{333,0,0},{666,0,0},{500,800,0},{1000,1000,0},{4000,8150,0}};
static const unsigned char a_counts[7]={3,3,2,2,2,0,0};
static const unsigned short a_to[]={2,4,6, 3,4,5, 0,3, 2,1, 0,1};
static const short b_xyz[3][3]={{4000,60,0},{4100,40,300},{4000,2000,0}};
static const unsigned char b_counts[3]={1,1,2};
static const unsigned short b_to[]={2, 2, 0,1};
static const short c_xyz[1][3]={{10,10,0}};
static const unsigned char c_counts[1]={0};
static const unsigned short c_to[1]={0};
static const short r_xyz[2][3]={{-5,-5,0},{40,0,8}};
static const unsigned char r_counts[2]={1,1};
static const unsigned short r_to[]={1,0};
static grid_t grids[4];

static void table_checks(void){
    FILE *f=tmpfile();aw_pg_file_t t;aw_pg_row_t r;long size;short xyz[8][3];unsigned char counts[8];
    unsigned short to[16];
    /* the rows sorted as the builder writes them: the exterior cells (empty map) by cell, then the rooms */
    grid_t sorted[4];
    sorted[0]=grids[0];sorted[1]=grids[1];sorted[2]=grids[2];sorted[3]=grids[3];
    assert(f);
    size=write_table(f,sorted,4,0);
    assert(AW_PathGridOpen(f,0,size,&t) && t.grids==4 && t.points==13 && t.links==18);
    assert(!AW_PathGridOpen(f,0,size-1,&t) && !AW_PathGridOpen(f,0,size+2,&t));   /* the size must add up */
    assert(AW_PathGridOpen(f,0,size,&t));
    assert(AW_PathGridFindCell(f,&t,0,1,&r)==1 && r.cx==0 && r.cy==1 && r.points==3 && r.links==4 && !r.map[0]);
    assert(AW_PathGridFindCell(f,&t,1,1,&r)==2 && r.points==1);
    assert(AW_PathGridFindCell(f,&t,0,0,&r)==0 && r.points==7 && r.first_point==0);
    assert(AW_PathGridFindCell(f,&t,5,5,&r)<0 && AW_PathGridFindCell(f,&t,-1,0,&r)<0);   /* no grid: none */
    assert(AW_PathGridFindMap(f,&t,"census",&r)==3 && r.points==2 && r.first_point==11 && r.first_link==16);
    assert(AW_PathGridFindMap(f,&t,"tradehouse",&r)<0 && AW_PathGridFindMap(f,&t,"",&r)<0);
    assert(AW_PathGridFindCell(f,&t,0,1,&r)==1 && AW_PathGridRead(f,&t,&r,xyz,counts,to));
    assert(xyz[0][0]==4000 && xyz[0][1]==60 && xyz[1][2]==300 && counts[2]==2 && to[2]==0 && to[3]==1);
    assert(AW_PathGridFindCell(f,&t,0,0,&r)==0 && AW_PathGridRead(f,&t,&r,xyz,counts,to) && xyz[6][1]==8150);
    fclose(f);
    /* a link to a point the grid does not have: the grid is refused */
    f=tmpfile();assert(f);
    size=write_table(f,sorted,4,1);
    assert(AW_PathGridOpen(f,0,size,&t) && AW_PathGridFindMap(f,&t,"census",&r)==3);
    assert(!AW_PathGridRead(f,&t,&r,xyz,counts,to));
    /* not a table */
    fseek(f,0,SEEK_SET);fputc('X',f);fflush(f);assert(!AW_PathGridOpen(f,0,size,&t));
    fclose(f);
}

/* the graph of the three exterior grids (and their seams), as the engine lays it out */
static aw_pf_graph_t graph;
static void *block;
static aw_pf_grid_t pf[3];
static int seams;
static void graph_build(void){
    unsigned short pairs[AW_PF_MAX_SEAMS][2];int k,base[3]={0,7,10};
    for(k=0;k<3;k++){
        pf[k].exterior=1;pf[k].cx=grids[k].cx;pf[k].cy=grids[k].cy;pf[k].points=grids[k].points;
        pf[k].links=grids[k].links;pf[k].xyz=grids[k].xyz;pf[k].counts=grids[k].counts;pf[k].to=grids[k].to;
    }
    seams=AW_RouteSeams(&pf[0],base[0],&pf[1],base[1],pairs,AW_PF_MAX_SEAMS);
    /* a corner away (0,0 and 1,1) and two cells sharing no side are never joined */
    assert(!AW_RouteSeams(&pf[0],base[0],&pf[2],base[2],pairs+seams,AW_PF_MAX_SEAMS-seams));
    assert(!AW_RouteSeams(&pf[1],base[1],&pf[2],base[2],pairs+seams,AW_PF_MAX_SEAMS-seams));   /* no points near
                                                                                                * their border */
    block=malloc((size_t)AW_RouteGraphBytes(16,40));assert(block);
    AW_RouteGraphInit(&graph,block,16,40);
    assert(AW_RouteGraphBuild(&graph,pf,3,(const unsigned short (*)[2])pairs,seams));
    assert(graph.points==11 && graph.links==12+4+0+2*seams);
    /* too small a graph: refused, never cut */
    {aw_pf_graph_t small;void *b=malloc((size_t)AW_RouteGraphBytes(8,40));assert(b);
     AW_RouteGraphInit(&small,b,8,40);assert(!AW_RouteGraphBuild(&small,pf,3,(const unsigned short (*)[2])pairs,seams));
     free(b);}
}
static void seam_checks(void){
    unsigned short pairs[8][2];
    /* exactly one join: cell 0,0's point 6 (4000,8150) and cell 0,1's point 0 (4000, 8192+60): 102 apart; the
     * higher point 1 (300 up) is not joined */
    assert(seams==1);
    assert(AW_RouteSeams(&pf[0],0,&pf[1],7,pairs,8)==1 && pairs[0][0]==6 && pairs[0][1]==7);
    /* the points are global: cell 0,1's point 0 at y 8192 + 60 */
    assert(near(graph.at[7][1],8252,0) && near(graph.at[6][1],8150,0) && near(graph.at[10][0],8202,0));
    /* the seam is a two-way link marked as one */
    {int e,found=0;for(e=graph.first[6];e<graph.first[7];e++)if(graph.to[e]==7){assert(graph.seam[e]);found=1;}
     assert(found);}
    /* the lines themselves: 256 apart flat and 128 in height join (equal is inside), a unit more does not; the
     * cells must share a side (not a corner, not two apart), and a room never joins */
    {
        static const short west[1][3]={{8192-100,4000,0}};   /* cell 0,0, 100 short of the border x 8192 */
        static short east[1][3];
        static const unsigned char none[1]={0};
        aw_pf_grid_t ga={1,0,0,1,0,west,none,NULL},gb={1,1,0,1,0,(const short (*)[3])east,none,NULL};
        east[0][0]=156;east[0][1]=4000;east[0][2]=0;           /* 8192+156: 256 apart */
        assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==1 && pairs[0][0]==0 && pairs[0][1]==1);
        assert(AW_RouteSeams(&gb,1,&ga,0,pairs,8)==1 && pairs[0][0]==1 && pairs[0][1]==0);
        east[0][0]=157;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0);                    /* 257 */
        east[0][0]=60;east[0][1]=4000+200;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0); /* 160 x 200: 256.1 */
        east[0][1]=4000+190;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==1);             /* 160 x 190: 248.4 */
        east[0][1]=4000;east[0][2]=128;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==1);  /* 128 up */
        east[0][2]=-129;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0);                 /* 129 down */
        east[0][2]=0;gb.cy=1;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0);            /* a corner */
        gb.cy=0;gb.cx=2;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0);                 /* two cells apart */
        gb.cx=1;gb.exterior=0;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,8)==0);           /* a room */
        gb.exterior=1;assert(AW_RouteSeams(&ga,0,&gb,1,pairs,0)==0);                   /* no room for a pair */
    }
}
static void route_checks(void){
    unsigned short route[32];aw_pf_plan_t plan;int near_[3],n;float at[3],goal[3],first[3],second[3];
    /* the nearest points, ties to the lower number */
    at[0]=500;at[1]=0;at[2]=0;
    n=AW_RouteNearest(&graph,at,near_,3);
    assert(n==3 && near_[0]==3 && near_[1]==2 && near_[2]==0);
    at[0]=499.5f;n=AW_RouteNearest(&graph,at,near_,2);assert(n==2 && near_[0]==2 && near_[1]==3);   /* a tie */
    /* the shortest way by length: 0-2-3-1 (1000), not 0-4-1 (two links, 1887) */
    at[0]=-10;at[1]=-10;goal[0]=1000;goal[1]=-20;goal[2]=0;
    assert(AW_RoutePlan(&graph,at,-1,goal,route,32,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.count==4 && route[0]==0 && route[1]==2 && route[2]==3 && route[3]==1 && near(plan.length,1000,.5f));
    assert(plan.end_nearest && !plan.seams && !strcmp(AW_RouteKindName(plan.kind),"grid"));
    /* across the cells: 0 .. 6, the seam, 7, 9 (cell 0,1's far point) */
    goal[0]=4000;goal[1]=8192+2000;goal[2]=0;
    assert(AW_RoutePlan(&graph,at,-1,goal,route,32,&plan)==AW_PF_ROUTE_GRID);
    assert(route[0]==0 && route[plan.count-3]==6 && route[plan.count-2]==7 && route[plan.count-1]==9);
    assert(plan.seams==1 && plan.end==9 && plan.end_nearest);
    /* one-way: from 5 nothing is reached; the end is 5 itself, and the point nearest the goal is not it */
    at[0]=1000;at[1]=1010;goal[0]=0;goal[1]=0;
    assert(AW_RouteSearch(&graph,5)==1 && AW_RouteNearestReached(&graph,goal)==5);
    AW_RoutePlan(&graph,at,5,goal,route,32,&plan);
    assert(plan.start==5 && plan.end==5 && !plan.end_nearest);
    /* the corner cell's point is reached by nobody: a goal next to it ends at the nearest point reached */
    at[0]=-10;at[1]=-10;goal[0]=8192+10;goal[1]=8192+10;
    AW_RoutePlan(&graph,at,-1,goal,route,32,&plan);
    assert(plan.end!=10 && !plan.end_nearest);
    /* a point the engine cleared (outside the scene) is never used: without 6 the far cell is out of reach */
    graph.ok[6]=0;
    goal[0]=4000;goal[1]=8192+2000;
    AW_RoutePlan(&graph,at,-1,goal,route,32,&plan);
    assert(plan.end!=9 && plan.end!=7 && !plan.end_nearest);
    graph.ok[6]=1;
    /* the straight rule: the target nearer than either end's grid point: straight */
    at[0]=2000;at[1]=3000;at[2]=0;goal[0]=2050;goal[1]=3000;goal[2]=0;
    assert(AW_RoutePlan(&graph,at,-1,goal,route,32,&plan)==AW_PF_ROUTE_STRAIGHT && !strcmp(AW_RouteKindName(1),"straight"));
    first[0]=0;first[1]=0;first[2]=0;second[0]=100;second[1]=0;second[2]=0;
    assert(AW_RouteStraightRule(at,goal,first,second));
    at[0]=0;at[1]=-5;goal[0]=1000;goal[1]=0;
    assert(!AW_RouteStraightRule(at,goal,first,second));
    /* past the first point toward the second (flat): leave the first out */
    at[0]=10;at[1]=50;assert(AW_RoutePastFirst(at,first,second));
    at[0]=-10;assert(!AW_RoutePastFirst(at,first,second));
    at[0]=0;assert(!AW_RoutePastFirst(at,first,second));                  /* level with it: not past */
    /* nothing usable: no route */
    {int k;for(k=0;k<graph.points;k++)graph.ok[k]=0;}
    assert(AW_RoutePlan(&graph,at,-1,goal,route,32,&plan)==AW_PF_ROUTE_NONE && !strcmp(AW_RouteKindName(0),"none"));
    {int k;for(k=0;k<graph.points;k++)graph.ok[k]=1;}
    /* a route that does not fit the caller's list: none, never a cut route */
    at[0]=-10;at[1]=-10;goal[0]=4000;goal[1]=8192+2000;
    assert(AW_RoutePlan(&graph,at,-1,goal,route,3,&plan)==AW_PF_ROUTE_NONE);
}
/* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a walker standing on dry ground, the point beside him on his floor (the probe's
 * answer SURFACE) unless a check below says otherwise */
static aw_pf_credit_t credit_on(float flat,float dz,int surface){
    aw_pf_credit_t c;
    memset(&c,0,sizeof(c));
    c.flat=flat;c.near=flat;c.dz=dz;c.reach=27;c.at=AW_RoutePointAt(7.32f);c.next_clear=0;
    c.state=AW_BODY_GROUND;c.expect=AW_EXPECT_WALKABLE;c.surface=surface;
    return c;
}
static aw_body_t body(int onground,int waterlevel,int water_under,int levitating){
    aw_body_t b;
    memset(&b,0,sizeof(b));
    b.walking=1;b.loaded=1;b.onground=onground;b.waterlevel=waterlevel;b.water_under=water_under;
    b.levitating=levitating;
    return b;
}
static void body_checks(void){
    aw_body_t b;aw_pf_credit_t c;
    /* the states from the flags the engine computed (aw_walk.c, sv_phys.c SV_CheckWater, aw_move.c) */
    b=body(1,0,0,0);assert(AW_BodyState(&b)==AW_BODY_GROUND);
    b.support_z=.95f;assert(AW_BodyState(&b)==AW_BODY_GROUND);
    b.support_z=.75f;assert(AW_BodyState(&b)==AW_BODY_SLOPE);   /* steeper than 35 degrees, still walkable */
    b=body(1,1,1,0);assert(AW_BodyState(&b)==AW_BODY_WADING);
    b=body(0,2,1,0);assert(AW_BodyState(&b)==AW_BODY_SWIMMING);
    b=body(0,3,1,0);assert(AW_BodyState(&b)==AW_BODY_SWIMMING);
    /* swimming wins over a Levitate (the walk swims first) */
    b=body(0,2,1,1);assert(AW_BodyState(&b)==AW_BODY_SWIMMING);
    b=body(0,0,0,1);assert(AW_BodyState(&b)==AW_BODY_LEVITATING);
    b=body(0,0,0,0);assert(AW_BodyState(&b)==AW_BODY_AIRBORNE);
    b=body(0,1,1,0);assert(AW_BodyState(&b)==AW_BODY_AIRBORNE);   /* dropping into the water, not on its floor yet */
    /* Water Walking: aw_walk.c water_walk sets the ground flag and waterlevel 0 on the surface; the flags alone would
     * read GROUND; the point under the feet is the water */
    b=body(1,0,1,0);assert(AW_BodyState(&b)==AW_BODY_WATER_WALKING);
    /* the spell on, standing on a dock over the water: the dock holds him, not the water */
    b=body(1,0,0,0);b.water_walk=5;assert(AW_BodyState(&b)==AW_BODY_GROUND);
    /* the invalid ones, kept apart, and a hold or a load first */
    b=body(1,0,0,0);b.held=1;assert(AW_BodyState(&b)==AW_BODY_TRANSITION);
    b=body(1,0,0,0);b.loaded=0;assert(AW_BodyState(&b)==AW_BODY_UNLOADED);
    b=body(1,0,0,0);b.startsolid=1;assert(AW_BodyState(&b)==AW_BODY_STARTSOLID);
    b=body(1,0,0,0);b.startsolid=1;b.allsolid=1;assert(AW_BodyState(&b)==AW_BODY_ALLSOLID);
    b=body(0,0,0,0);b.embedded=1;assert(AW_BodyState(&b)==AW_BODY_EMBEDDED);
    b=body(1,0,0,0);b.walking=0;assert(AW_BodyState(&b)==AW_BODY_UNKNOWN);   /* noclip, dbg vanish */
    assert(AW_BodyState(NULL)==AW_BODY_UNKNOWN);
    assert(!strcmp(AW_BodyStateName(AW_BODY_WATER_WALKING),"WATER_WALKING") && !strcmp(AW_BodyStateName(99),"UNKNOWN"));
    assert(!strcmp(AW_BodyExpectName(AW_EXPECT_SOLID_GROUND),"SOLID_GROUND"));
    /* what each expectation takes: the air, a hold and the invalid ones never */
    assert(AW_BodyFits(AW_BODY_GROUND,AW_EXPECT_WALKABLE) && AW_BodyFits(AW_BODY_SLOPE,AW_EXPECT_WALKABLE) &&
           AW_BodyFits(AW_BODY_WADING,AW_EXPECT_WALKABLE));
    assert(!AW_BodyFits(AW_BODY_SWIMMING,AW_EXPECT_WALKABLE) && !AW_BodyFits(AW_BODY_WATER_WALKING,AW_EXPECT_WALKABLE) &&
           !AW_BodyFits(AW_BODY_LEVITATING,AW_EXPECT_WALKABLE) && !AW_BodyFits(AW_BODY_AIRBORNE,AW_EXPECT_WALKABLE));
    assert(!AW_BodyFits(AW_BODY_WADING,AW_EXPECT_SOLID_GROUND) && AW_BodyFits(AW_BODY_GROUND,AW_EXPECT_SOLID_GROUND));
    assert(AW_BodyFits(AW_BODY_SWIMMING,AW_EXPECT_SWIM) && !AW_BodyFits(AW_BODY_WADING,AW_EXPECT_SWIM));
    assert(AW_BodyFits(AW_BODY_WATER_WALKING,AW_EXPECT_WATER_SURFACE) &&
           AW_BodyFits(AW_BODY_SWIMMING,AW_EXPECT_WATER_SURFACE));
    assert(AW_BodyFits(AW_BODY_LEVITATING,AW_EXPECT_FLY) && !AW_BodyFits(AW_BODY_AIRBORNE,AW_EXPECT_FLY) &&
           !AW_BodyFits(AW_BODY_GROUND,AW_EXPECT_FLY));
    assert(AW_BodyFits(AW_BODY_WATER_WALKING,AW_EXPECT_LAND) && !AW_BodyFits(AW_BODY_SWIMMING,AW_EXPECT_LAND));
    {   int s,e;
        for(e=0;e<AW_EXPECTS;e++)
            for(s=AW_BODY_AIRBORNE;s<AW_BODY_STATES;s++)
                if(s!=AW_BODY_LEVITATING)assert(!AW_BodyFits(s,e));
        for(e=0;e<AW_EXPECTS;e++)assert(!AW_BodyFits(AW_BODY_UNKNOWN,e));
    }

    /* the window: 1.2 half widths and two frames' steps, at least the floor */
    assert(near(AW_RoutePointReach(7.32f,50,.02f),10.784f,.001f));
    assert(near(AW_RoutePointReach(1,1,.001f),AW_PF_REACH_MIN,0));
    assert(near(AW_RoutePointAt(7.32f),8.784f,.001f) && AW_RoutePointAt(1)==AW_PF_REACH_MIN);
    /* F, the frame rate: the window follows the frame up to AW_PF_REACH_FRAME_MAX (10 a second) and no further: at 5
     * a second, on a single 1 s hitch or a broken frame time it is the same (before: about 48 at 5 a second, about 200
     * on a 1 s hitch at a run of 100 a second) */
    assert(near(AW_RoutePointReach(7.32f,100,.05f),18.784f,.001f));                       /* 20 a second */
    assert(near(AW_RoutePointReach(7.32f,100,AW_PF_REACH_FRAME_MAX),28.784f,.001f));      /* 10 a second */
    assert(AW_RoutePointReach(7.32f,100,.2f)==AW_RoutePointReach(7.32f,100,AW_PF_REACH_FRAME_MAX));   /* 5 a second */
    assert(AW_RoutePointReach(7.32f,100,1)==AW_RoutePointReach(7.32f,100,AW_PF_REACH_FRAME_MAX));     /* a hitch */
    assert(AW_RoutePointReach(7.32f,100,(float)strtod("nan",NULL))==AW_RoutePointReach(7.32f,100,AW_PF_REACH_FRAME_MAX));
    assert(AW_RoutePointReach(7.32f,100,-1)==AW_RoutePointAt(7.32f));
    /* the move segment: a step of 20 over the point (5 a second at a run) passes it; one beside it by 12 does not */
    {   float a[3]={-10,0,0},b2[3]={10,0,0},p[3]={0,0,0},q[3]={0,12,0},r[3]={30,0,0};
        assert(near(AW_RouteSegmentNear(a,b2,p),0,.001f) && near(AW_RouteSegmentNear(a,b2,q),12,.001f));
        assert(near(AW_RouteSegmentNear(a,b2,r),20,.001f));                     /* past its end: from the end */
        assert(near(AW_RouteSegmentNear(a,a,q),(float)sqrt(244.0),.001f));      /* no move: from where he stands */
    }
    /* a real overshoot at a low rate still counts: 10 past the point now, the frame's move went over it */
    c=credit_on(10,0,AW_PF_SURF_SAME);c.near=0;c.at=AW_RoutePointAt(7.32f);
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* ... but never from beyond the capped window on a hitch: 60 away with the way on in sight */
    c=credit_on(60,0,AW_PF_SURF_SAME);c.next_clear=1;c.reach=AW_RoutePointReach(7.32f,100,1);
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_OUT);

    /* ROUTE-POINT-REACH-CUTS-CORNER-74 kept, the Black Shalk Cornerclub's case (the room's point 7 at the bar counter's
     * corner): 26 short in the window of a slow frame, the way on to point 5 across the counter: on to the point itself;
     * nearer: still not; the way on in sight: counted on its floor */
    c=credit_on(26.1f,0,AW_PF_SURF_SAME);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_ON);
    c=credit_on(15,0,AW_PF_SURF_SAME);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_ON);
    c.next_clear=1;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* at the point itself: whatever is ahead (the last point: the way on is 1) */
    c=credit_on(AW_PF_REACH_MIN,0,AW_PF_SURF_SAME);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* outside the window: never, the way on in sight or not */
    c=credit_on(27.5f,0,AW_PF_SURF_SAME);c.next_clear=1;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_OUT);
    /* THE ABSOLUTE RULE: a hold, a stall, a timeout or the proximity alone is not arrival. The old rule counted a point
     * held 1 s in the window without coming nearer (AW_RoutePointDone(20,27,0,20,AW_PF_HOLD_SECONDS) was 1, the test
     * here required it); "farther than the best" counted it too. Now in the window, short of it, the way on not in sight
     * is ON (walk on: the stall then starts the recovery) whatever the time held; nothing here takes a time */
    c=credit_on(20,0,AW_PF_SURF_SAME);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_ON);
    c=credit_on(12+AW_PF_PASSED+.1f,0,AW_PF_SURF_SAME);c.near=12;   /* came within 12, now walking away: not passed over */
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_ON);
    /* every free check passed and nothing probed yet: the probe, at that moment only */
    c=credit_on(5,0,AW_PF_SURF_UNPROBED);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_PROBE);
    assert(!AW_PF_COUNTS(AW_PF_CREDIT_PROBE) && AW_PF_COUNTS(AW_PF_CREDIT_REACHED) && AW_PF_COUNTS(AW_PF_CREDIT_WARNING));
    assert(!strcmp(AW_RouteCreditName(AW_PF_CREDIT_WARNING),"reached, warning"));
    assert(!strcmp(AW_RouteSurfaceName(AW_PF_SURF_OTHER),"another floor"));

    /* A, Wolverine Hall's dock (map vf2380, Exterior, base, cell 18,3, Azura's Coast Region), the v0.0.75-dev11 run:
     * the route's first point, cell 18,3 point 82, at global 148960 27051 41 (local -648 -405 10); the player in the water
     * south of it at global 148973 26958 -50 (local -644 -428 -12, his feet at -29), facing N 353, tilt 0: 23 from it on
     * the level, its floor 39 over his feet, the window of that frame about 48, the way on (82 to 81) not in sight. The
     * old rule counted it after a second held there; now: on to it, and in reach still never from the water */
    c=credit_on(23.1f,39.4f,AW_PF_SURF_UNPROBED);c.reach=48;c.state=AW_BODY_SWIMMING;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_ON);
    c.next_clear=1;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    c.flat=c.near=4;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);   /* right under the deck's edge */
    /* water walking beside the raised dock: the surface holds him, not the deck: no */
    c.state=AW_BODY_WATER_WALKING;c.dz=10;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    /* on the deck by any way: its floor, counted */
    c.state=AW_BODY_GROUND;c.dz=0;c.surface=AW_PF_SURF_SAME;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);

    /* the expected-state table: point | player | counted */
    /* dock | swimming under it | no */
    c=credit_on(3,20,AW_PF_SURF_UNPROBED);c.state=AW_BODY_SWIMMING;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    /* dock | on the deck | yes */
    c=credit_on(3,0,AW_PF_SURF_SAME);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* shore | still swimming | no */
    c=credit_on(5,6,AW_PF_SURF_UNPROBED);c.state=AW_BODY_SWIMMING;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    /* shore | wading on ground | yes */
    c=credit_on(5,2,AW_PF_SURF_SAME);c.state=AW_BODY_WADING;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* stairs | on a walkable step, the point 20 up the flight 20 on | yes */
    c=credit_on(20,20,AW_PF_SURF_SAME);c.next_clear=1;c.state=AW_BODY_SLOPE;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* balcony | falling past it | no */
    c=credit_on(2,-5,AW_PF_SURF_UNPROBED);c.near=0;c.state=AW_BODY_AIRBORNE;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    /* flight point | levitating there | yes (no floor probed for it) */
    c=credit_on(3,4,AW_PF_SURF_UNPROBED);c.state=AW_BODY_LEVITATING;c.expect=AW_EXPECT_FLY;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* ... and a ground checkpoint levitated over: no */
    c.expect=AW_EXPECT_WALKABLE;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    /* water point | swimming | yes */
    c=credit_on(3,0,AW_PF_SURF_UNPROBED);c.state=AW_BODY_SWIMMING;c.expect=AW_EXPECT_SWIM;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* floor below | straight under the point | no: 64 under (a storey) by the height alone */
    c=credit_on(0,64,AW_PF_SURF_UNPROBED);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_FLOOR);
    c.dz=-64;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_FLOOR);   /* over a basement's point */
    /* B, height: a low floor within the height's tolerance is told by the probe: under a balcony 24 over him, under a
     * staircase, on a roof over a room's point: the probe finds its floor and his walk ends on another one */
    c=credit_on(5,24,AW_PF_SURF_OTHER);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_SURFACE);
    c=credit_on(0,-30,AW_PF_SURF_OTHER);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_SURFACE);
    /* the height's line: equal passes, past it not (33.25 + the slope's rise over the level) */
    c=credit_on(10,AW_PF_POINT_FLOOR+10*AW_PF_SLOPE_RISE,AW_PF_SURF_SAME);c.next_clear=1;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    c.dz+=.01f;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_FLOOR);
    /* no walk onto it from here (a wall, a drop, water between), or its ground not loaded: no */
    c=credit_on(5,0,AW_PF_SURF_NOWAY);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_SURFACE);
    c=credit_on(5,0,AW_PF_SURF_UNLOADED);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_SURFACE);
    /* G, a warning only: no floor at the grid's own height (its height off) while his own walk reaches its place:
     * counted, the evidence said */
    c=credit_on(5,12,AW_PF_SURF_NONE);assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_WARNING);
    /* C, water and magic: wading ashore counts at a ground point; swimming at it, water walking beside it do not */
    c=credit_on(4,1,AW_PF_SURF_SAME);c.state=AW_BODY_WADING;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    c.expect=AW_EXPECT_SOLID_GROUND;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    c=credit_on(4,1,AW_PF_SURF_UNPROBED);c.state=AW_BODY_WATER_WALKING;c.expect=AW_EXPECT_WATER_SURFACE;
    assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_REACHED);
    /* a hold or a load is not a landing yet; nor are the invalid states */
    c=credit_on(2,0,AW_PF_SURF_SAME);c.state=AW_BODY_TRANSITION;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    c.state=AW_BODY_STARTSOLID;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    c.state=AW_BODY_UNLOADED;assert(AW_RoutePointCredit(&c)==AW_PF_CREDIT_STATE);
    assert(AW_RoutePointCredit(NULL)==AW_PF_CREDIT_OUT);
}
static void walk_checks(void){
    float self[3]={0,0,0},fwd[2]={0,1},move[2],alive;aw_pf_actor_t o;
    memset(&o,0,sizeof(o));o.half=7.32f;o.half_z=16;
    /* a person standing ahead, a little to the right: the walker turns left, still forward */
    o.at[0]=3;o.at[1]=30;
    assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==0);
    assert(move[0]<-.3f && move[1]>.5f && near(move[0]*move[0]+move[1]*move[1],1,.001f));
    alive=move[1];
    /* ... to the left: the walker turns right */
    o.at[0]=-3;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==0 && move[0]>.3f);
    /* the walker facing another way: the same, turned */
    {float east[2]={1,0};o.at[0]=30;o.at[1]=-3;
     assert(AW_RouteAvoid(self,east,50,7.32f,16,0,&o,1,move)==0 && move[0]<-.3f);}
    o.at[0]=3;o.at[1]=30;
    /* a body: half the correction forward, so it goes on more */
    o.dead=1;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==0 && move[1]>alive);o.dead=0;
    /* a hostile one is never stepped round */
    o.hostile=1;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1 && move[0]==0 && move[1]==1);o.hostile=0;
    /* behind, out of reach, above: nothing */
    o.at[1]=-20;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1);
    o.at[1]=60;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1);
    o.at[1]=30;o.at[2]=40;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1);o.at[2]=0;
    /* one walking ahead at the walker's speed is never met */
    o.vel[1]=50;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1);o.vel[1]=0;
    /* one passing far to the side is never met */
    o.at[0]=40;assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,&o,1,move)==-1);o.at[0]=3;
    /* the destination nearer than the meeting: nothing */
    assert(AW_RouteAvoid(self,fwd,50,7.32f,16,.1f,&o,1,move)==-1);
    /* standing still: nothing */
    assert(AW_RouteAvoid(self,fwd,0,7.32f,16,0,&o,1,move)==-1);
    /* two: the one met first */
    {aw_pf_actor_t two[2];two[0]=o;two[1]=o;two[0].at[1]=45;two[1].at[0]=-3;two[1].at[1]=28;
     assert(AW_RouteAvoid(self,fwd,50,7.32f,16,0,two,2,move)==1 && move[0]>0);}
    /* DBG-GOTO-AVOIDS-DISABLED-ACTOR-75, the Samarys Ancestral Tomb's case (map ri84f3427b6b, Interior, "Samarys
     * Ancestral Tomb"): the walk to the ash urn urn_ash_Brinne00_unique stepped aside twice round the ancestor ghost, an
     * actor its script keeps disabled (its edict kept with model 0 and no collision), at local 57 125 16 facing E 091,
     * tilt 0, and at local 72 141 16 facing E 107, tilt 0 (v0.0.75-dev2). Only a drawn one is counted: a disabled one
     * (model 0) never, a living one and a body (both keep their model) as before */
    assert(!AW_RouteActorDrawn(0) && AW_RouteActorDrawn(1) && AW_RouteActorDrawn(37));
    /* the way round a blocked link: right unless only the left is open; GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: both shut is
     * no side (5247ee961 pressed right into the wall: the stall at leg 5 of the first rung's walk on Balmora's hillside
     * read both sides shut and went right into the slope) */
    assert(AW_RouteEvadeSide(1,1)==1 && AW_RouteEvadeSide(1,0)==1 && AW_RouteEvadeSide(0,0)==0);
    assert(AW_RouteEvadeSide(0,1)==-1);
}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the Hall of Wisdom's case (map vpi008, Interior, Vivec, Hall of Wisdom; the
 * route from the room's point 4 to its point 3 toward the south door, reference 482638): the player at local 1303 776
 * 3184 facing S 168, tilt 0, stood 18 s behind Delmene Helas (reference 482631, AI wander distance 64, placed on that
 * link at local 1310 762), went round once to the walled right and gave up (v0.0.75-dev2). Now: round first, a step
 * back and a wait for her, round again, AW_PF_WAITS waits at a point, then blocked by name; the map in the way keeps
 * the one round and the stop; round her by the walls, away from her first, else round her far side */
static void stall_checks(void){
    float self[2]={1303,776},to[2]={1312,737},her[2]={1310,762},clear=7.32f+7.32f+AW_PF_GAP;
    int w,r,k,order[2*AW_PF_WAITS+2];
    /* the map in the way: once round, then the stop (as before) */
    assert(AW_RouteStallNext(0,0,0)==AW_PF_STALL_ROUND);
    assert(AW_RouteStallNext(0,0,1)==AW_PF_STALL_STOP);
    /* a person in the way: round, wait, round, wait, ... the waits spent and the last round gone: the stop */
    for(w=0,r=0,k=0;k<(int)(sizeof(order)/sizeof(order[0]));k++){
        order[k]=AW_RouteStallNext(1,w,r);
        if(order[k]==AW_PF_STALL_ROUND)r++;else if(order[k]==AW_PF_STALL_WAIT)w++;else break;
    }
    assert(k==2*AW_PF_WAITS+1 && w==AW_PF_WAITS && r==AW_PF_WAITS+1);
    for(k=0;k<2*AW_PF_WAITS+1;k++)assert(order[k]==(k%2?AW_PF_STALL_WAIT:AW_PF_STALL_ROUND));
    assert(AW_RouteStallNext(1,AW_PF_WAITS,AW_PF_WAITS+1)==AW_PF_STALL_STOP);
    /* she stands in the way where she was placed, and off it a step aside, behind the player or past the point */
    assert(AW_RouteInTheWay(self,to,her,clear));
    {float aside[2]={1310+20,762},beside[2]={1303+clear+2,776},behind[2]={1303,776+clear+5},past[2]={1312,737-clear-5};
     assert(!AW_RouteInTheWay(self,to,aside,clear));
     assert(!AW_RouteInTheWay(self,to,behind,clear) && !AW_RouteInTheWay(self,to,past,clear));
     assert(!AW_RouteInTheWay(self,to,beside,clear));}
    /* the player on the point itself: in the way within the clearance round him */
    assert(AW_RouteInTheWay(to,to,her,40) && !AW_RouteInTheWay(to,to,her,20));
    /* the wait is over when she is off the way, or has moved AW_PF_WAIT_MOVED from where she stood (her wander spot
     * lies on the link itself, 64 of the original's units round it: the walk tries again each time she moved) */
    {float stood[2]={1310,762},shuffled[2]={1310+4,762+4},walked[2]={1310,762-AW_PF_WAIT_MOVED};
     assert(!AW_RouteWaitOver(self,to,her,stood,clear));
     assert(!AW_RouteWaitOver(self,to,shuffled,stood,clear));
     assert(AW_RouteWaitOver(self,to,walked,stood,clear));
     {float off_way[2]={1310+25,762};assert(AW_RouteWaitOver(self,to,off_way,off_way,clear));}}
    /* the side: she stands on the left of the way south (east of it); the right walled, the left open by the walls:
     * round her far side, the left (v0.0.75-dev2 went right: both sides shut, her own box closing the left) */
    assert(AW_RouteEvadeSideRound(0,1,-1)==-1);
    /* away from her when that side is open */
    assert(AW_RouteEvadeSideRound(1,1,-1)==1 && AW_RouteEvadeSideRound(1,1,1)==-1 && AW_RouteEvadeSideRound(1,0,1)==1);
    /* both walled: no side (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: a wait for her, or the local route); no one in the way:
     * AW_RouteEvadeSide itself */
    assert(AW_RouteEvadeSideRound(0,0,-1)==0 && AW_RouteEvadeSideRound(0,1,0)==-1 && AW_RouteEvadeSideRound(1,1,0)==1);
}

/* the reader against the builder's own reading (tests/test_path_grid_lut.py): rows "row\tMAP\tCX\tCY\tPOINTS\tLINKS"
 * (MAP "-" for an exterior cell), then each point "point\tX\tY\tZ\tLINK,LINK" ("-" none), then "find\tCX\tCY\tINDEX"
 * and "map\tMAP\tINDEX" */
static int agree(const char *table,const char *expect){
    FILE *f=fopen(table,"rb"),*e=fopen(expect,"r");aw_pg_file_t t;aw_pg_row_t r;long size,row=-1;int point=0,rows=0;
    char line[4096];static short xyz[AW_PF_MAX_POINTS][3];static unsigned char counts[AW_PF_MAX_POINTS];
    static unsigned short to[AW_PF_MAX_LINKS];long firsts[AW_PF_MAX_POINTS];
    assert(f && e);
    fseek(f,0,SEEK_END);size=ftell(f);
    assert(AW_PathGridOpen(f,0,size,&t));
    while(fgets(line,sizeof(line),e)){
        char map[64],links[3000];int cx,cy,np,nl,x,y,z;long index;
        if(sscanf(line,"row\t%63s\t%d\t%d\t%d\t%d",map,&cx,&cy,&np,&nl)==5){
            int k;row++;point=0;rows++;
            assert(AW_PathGridRow(f,&t,row,&r));
            assert(!strcmp(r.map,strcmp(map,"-")?map:"") && r.cx==cx && r.cy==cy && r.points==np && r.links==nl);
            assert(np<=AW_PF_MAX_POINTS && nl<=AW_PF_MAX_LINKS && AW_PathGridRead(f,&t,&r,xyz,counts,to));
            for(k=1,firsts[0]=0;k<np;k++)firsts[k]=firsts[k-1]+counts[k-1];
        }else if(sscanf(line,"point\t%d\t%d\t%d\t%2999s",&x,&y,&z,links)==4){
            int n=0;char *w;
            assert(point<r.points && xyz[point][0]==x && xyz[point][1]==y && xyz[point][2]==z);
            if(strcmp(links,"-"))for(w=strtok(links,",");w;w=strtok(NULL,","),n++)
                assert(to[firsts[point]+n]==(unsigned short)atoi(w));
            assert(n==counts[point]);
            point++;
        }else if(sscanf(line,"find\t%d\t%d\t%ld",&cx,&cy,&index)==3){
            assert(AW_PathGridFindCell(f,&t,cx,cy,&r)==index);
        }else if(sscanf(line,"map\t%63s\t%ld",map,&index)==2){
            assert(AW_PathGridFindMap(f,&t,map,&r)==index);
        }else assert(!"a line the test does not know");
    }
    assert(rows==t.grids);
    fclose(f);fclose(e);
    printf("aga_pathfind_test: the reader agrees on %d grids, %ld points, %ld links\n",rows,t.points,t.links);
    return 0;
}

/* ---- the cells an outdoor route reads (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
static int has_gap(short gap[AW_PF_GRIDS][2],int gaps,int x,int y){
    int k;for(k=0;k<gaps;k++)if(gap[k][0]==x && gap[k][1]==y)return 1;
    return 0;
}
static void cell_rows_checks(void){
    FILE *f=tmpfile();aw_pg_file_t t;aw_pg_row_t rows[AW_PF_GRIDS];short gap[AW_PF_GRIDS][2];int gaps=-1;long size;
    assert(f);
    size=write_table(f,grids,4,0);
    assert(AW_PathGridOpen(f,0,size,&t));
    /* the player's cell 1,0 has no grid, the target's 0,0 has: its grid is read, the player's cell passed over (up to
     * v0.0.74 the route was refused: "cell 1,0 (the player's) has no path grid") */
    assert(AW_RouteCellRows(f,&t,1,0,0,0,rows,gap,&gaps)==1 && rows[0].cx==0 && rows[0].cy==0);
    assert(gaps==1 && has_gap(gap,gaps,1,0));
    /* the target's cell -1,0 without a grid, the player's 0,0 with one: the same */
    assert(AW_RouteCellRows(f,&t,0,0,-1,0,rows,gap,&gaps)==1 && rows[0].cx==0 && rows[0].cy==0);
    assert(gaps==1 && has_gap(gap,gaps,-1,0));
    /* the player's cell and the target's both without a grid, gridded cells between them in the rectangle (from 1,0
     * to -1,1: 0,0, 0,1 and 1,1 have one): their three grids read, the three others passed over */
    assert(AW_RouteCellRows(f,&t,1,0,-1,1,rows,gap,&gaps)==3 && gaps==3);
    assert(has_gap(gap,gaps,1,0) && has_gap(gap,gaps,-1,0) && has_gap(gap,gaps,-1,1) && !has_gap(gap,gaps,0,0));
    /* no cell with a grid: no rows, every cell a gap (the caller walks straight) */
    assert(AW_RouteCellRows(f,&t,5,5,6,6,rows,gap,&gaps)==0 && gaps==4 && has_gap(gap,gaps,6,5));
    /* the whole window, 4 x 4 cells: every row it has; a cell more on either axis: refused */
    assert(AW_RouteCellRows(f,&t,0,0,3,3,rows,gap,&gaps)==3 && gaps==13);
    assert(AW_RouteCellRows(f,&t,0,0,4,0,rows,gap,&gaps)==-1 && AW_RouteCellRows(f,&t,3,-1,3,3,rows,gap,&gaps)==-1);
    /* a room's grid is never an exterior cell's */
    assert(AW_RouteCellRows(f,&t,0,0,0,0,rows,gap,&gaps)==1 && !rows[0].map[0] && rows[0].points==7);
    fclose(f);
}

/* ---- the window of a long way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
static long cell(float v){return (long)floor(v/AW_PG_CELL);}
static void window_checks(void){
    float from[3],goal[3],out[3];
    /* within 4 x 4 cells (3 apart at most on each axis): the goal itself */
    from[0]=100;from[1]=100;from[2]=0;goal[0]=3*8192.0f+5;goal[1]=-2*8192.0f;goal[2]=64;
    assert(!AW_RouteWindowGoal(from,goal,out) && out[0]==goal[0] && out[1]==goal[1] && out[2]==goal[2]);
    /* 10 cells east: cut where the line leaves cell 3, its last unit; the height along the line */
    goal[0]=10*8192.0f+100;goal[1]=100;goal[2]=800;
    assert(AW_RouteWindowGoal(from,goal,out));
    assert(out[0]==4*8192.0f-1 && cell(out[0])==3 && near(out[1],100,0.01f));
    assert(near(out[2],800*(out[0]-100)/(goal[0]-100),0.5f));
    /* west in negative cells: from cell -2 the window ends at the first unit of cell -5 */
    from[0]=-2*8192.0f+10;from[1]=0;goal[0]=-12*8192.0f;goal[1]=0;
    assert(AW_RouteWindowGoal(from,goal,out) && out[0]==-5*8192.0f && cell(out[0])==-5);
    /* the main quest's first road: Seyda Neen (cell -2,-9) to Balmora (cell -3,-2), 7 cells north: cut at cell -6,
     * the x along the line, still in cells -2 or -3 */
    from[0]=-11500;from[1]=-71000;from[2]=200;goal[0]=-21000;goal[1]=-14000;goal[2]=1200;
    assert(cell(from[0])==-2 && cell(from[1])==-9 && cell(goal[0])==-3 && cell(goal[1])==-2);
    assert(AW_RouteWindowGoal(from,goal,out));
    assert(out[1]==-5*8192.0f-1 && cell(out[1])==-6);
    assert(cell(out[0])>=-3 && cell(out[0])<=-2 && out[0]<from[0] && out[0]>goal[0]);
    /* both axes past the window: the nearer edge cuts, the other axis stays inside */
    from[0]=10;from[1]=10;goal[0]=20*8192.0f;goal[1]=8*8192.0f;
    assert(AW_RouteWindowGoal(from,goal,out) && cell(out[0])==3 && cell(out[1])>=0 && cell(out[1])<=3);
    goal[0]=8*8192.0f;goal[1]=-20*8192.0f;
    assert(AW_RouteWindowGoal(from,goal,out) && cell(out[1])==-3 && cell(out[0])>=0 && cell(out[0])<=3);
    /* every window ends within 4 x 4 cells of the start, and nearer the goal than the start (the next plan gains) */
    {
        long i;
        for(i=0;i<200;i++){
            float d0,d1;
            from[0]=(float)((i*7919L)%400000L-200000L);from[1]=(float)((i*104729L)%400000L-200000L);from[2]=0;
            goal[0]=(float)((i*1299709L)%400000L-200000L);goal[1]=(float)((i*15485863L)%400000L-200000L);goal[2]=0;
            if(!AW_RouteWindowGoal(from,goal,out))continue;
            assert(labs(cell(out[0])-cell(from[0]))<AW_PF_CELLS_SIDE && labs(cell(out[1])-cell(from[1]))<AW_PF_CELLS_SIDE);
            d0=(goal[0]-from[0])*(goal[0]-from[0])+(goal[1]-from[1])*(goal[1]-from[1]);
            d1=(goal[0]-out[0])*(goal[0]-out[0])+(goal[1]-out[1])*(goal[1]-out[1]);
            assert(d1<d0);
        }
    }
}

/* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: a route link left out, that way only. Seyda Neen's path grid, cell -2,-9: its
 * points 10, 24, 34, 35 and 32 as the master places them (in the cell) and the links among them. On v0.0.75-dev2 the
 * walk south from point 34 to point 24 stopped at a wall after going round once (map seyda, Exterior, cell -2,-9,
 * local -44 99 64, global -11441 -71280 258, facing S 159, tilt 0); the same link walked north passes. Without it the
 * route from 34 goes by point 35; the way north keeps it. */
static const short s_xyz[5][3]={{4769,1869,125},{5019,2242,182},{4896,2846,217},{5258,2687,208},{4882,3155,225}};
static const unsigned char s_counts[5]={1,3,3,2,1};
static const unsigned short s_to[]={1, 0,2,3, 1,4,3, 1,2, 2};
static void detour_checks(void){
    aw_pf_grid_t s;aw_pf_graph_t g;void *b;unsigned short route[16];aw_pf_plan_t plan;float at[3],goal[3],direct;
    s.exterior=1;s.cx=-2;s.cy=-9;s.points=5;s.links=10;s.xyz=s_xyz;s.counts=s_counts;s.to=s_to;
    b=malloc((size_t)AW_RouteGraphBytes(5,10));assert(b);
    AW_RouteGraphInit(&g,b,5,10);
    assert(AW_RouteGraphBuild(&g,&s,1,NULL,0) && g.points==5 && g.links==10);
    assert(g.at[2][0]==-11488 && g.at[2][1]==-70882 && g.at[1][0]==-11365 && g.at[1][1]==-71486);   /* 34 and 24 */
    /* from point 34 toward point 10: south over the link to 24 */
    at[0]=g.at[2][0];at[1]=g.at[2][1];at[2]=g.at[2][2];
    goal[0]=g.at[0][0];goal[1]=g.at[0][1]-20;goal[2]=g.at[0][2];
    assert(AW_RoutePlan(&g,at,-1,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.count==3 && route[0]==2 && route[1]==1 && route[2]==0);
    direct=plan.length;
    /* the link 34 -> 24 left out: the way goes by 35 */
    assert(AW_RouteGraphDropLink(&g,2,1)==1);
    assert(AW_RoutePlan(&g,at,-1,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.count==4 && route[0]==2 && route[1]==3 && route[2]==1 && route[3]==0 && plan.end_nearest);
    assert(plan.length>direct+200);
    /* from where the walk stopped the nearest point is 24 itself, past the wall: the plan starts at the link's first
     * point, 34, as AW_PathfindLeaveOut asks */
    at[0]=-11441;at[1]=-71280;at[2]=200;
    AW_RoutePlan(&g,at,-1,goal,route,16,&plan);
    assert(plan.start==1);
    assert(AW_RoutePlan(&g,at,2,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.start==2 && plan.count==4 && route[1]==3);
    /* the way north keeps its link: from 24 toward 32, over 34 */
    at[0]=g.at[1][0];at[1]=g.at[1][1];at[2]=g.at[1][2];
    goal[0]=g.at[4][0];goal[1]=g.at[4][1]+20;goal[2]=g.at[4][2];
    assert(AW_RoutePlan(&g,at,-1,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.count==3 && route[0]==1 && route[1]==2 && route[2]==4);
    /* again, a link there is not, the same point, a point outside: nothing */
    assert(!AW_RouteGraphDropLink(&g,2,1) && !AW_RouteGraphDropLink(&g,0,4) && !AW_RouteGraphDropLink(&g,2,2));
    assert(!AW_RouteGraphDropLink(&g,-1,0) && !AW_RouteGraphDropLink(&g,0,5));
    /* 35 -> 24 left out too: from 34 nothing reaches 24 or 10 any more; the route ends at the nearest point reached */
    assert(AW_RouteGraphDropLink(&g,3,1)==1);
    at[0]=g.at[2][0];at[1]=g.at[2][1];at[2]=g.at[2][2];
    goal[0]=g.at[0][0];goal[1]=g.at[0][1]-20;goal[2]=g.at[0][2];
    AW_RoutePlan(&g,at,2,goal,route,16,&plan);
    assert(plan.end==3 && !plan.end_nearest && AW_RouteSearch(&g,2)==3);
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: that detour's plan lost the point nearest the target, which the plan before
     * it reached (by 35): the only way on is a left-out link, blocked by name, never the straight walk from point 35
     * (the Hall of Wisdom's walk to Mehra Milo's door went straight into the wall below the gallery so, map vpi008,
     * Interior, local 1296 685 3184, facing W 270, P:0) */
    assert(AW_RouteDetourBlocked(1,1,plan.end_nearest)==1);
    assert(AW_RouteDetourBlocked(1,1,1)==0);   /* the detour reaches it: walked */
    assert(AW_RouteDetourBlocked(0,1,0)==0);   /* no detour: the first plan's own nearest point, walked on as before */
    assert(AW_RouteDetourBlocked(1,0,0)==0);   /* the plan before never reached it either: as before */
    free(b);
}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the Hall of Wisdom's grid round its corridor (the master's points 2, 3, 4, 5,
 * 10, 11, 12, 13, 18, 19 and 38 in the room's units, numbered 0 to 10 here, their links among them): the corridor
 * floor 2-3-4-38 and 4-5, the ramp 10-11 and the gallery 11-12-13, 12-18-19, 64 above the floor. On v0.0.75-dev8 the
 * walk to the north door stood south of the gallery, behind Delmene Helas and the corridor's wall, at local 1297 782
 * (map vpi008, Interior, facing S 162, P:0): its plans started three times at point 3, the nearest, and ended blocked
 * with none of the route walked. With point 3 no start from here, the next plan starts at point 4, north on the same
 * floor: not at 12, 11, 18 or 13 on the gallery (nearer, but steeper than the walk takes), nor at 10 on the ramp when
 * the box does not go straight there. */
static const short w_xyz[11][3]={{1312,562,3168},{1312,737,3168},{1315,882,3168},{1208,880,3168},{1224,815,3206},
                                 {1286,815,3232},{1312,798,3232},{1307,840,3232},{1312,739,3232},{1311,681,3232},
                                 {1311,1010,3168}};
static const unsigned char w_counts[11]={1,2,3,1,1,3,3,2,2,1,1};
static const unsigned short w_to[]={1, 0,2, 1,3,10, 2, 5, 4,6,7, 5,8,7, 5,6, 6,9, 8, 2};
static int not_clear[11];
static int clear_unless(const float point[3],void *ctx){
    const aw_pf_graph_t *g=(const aw_pf_graph_t *)ctx;int i;
    for(i=0;i<g->points;i++)if(g->at[i]==point)return !not_clear[i];
    assert(0);
    return 0;
}
static void start_checks(void){
    aw_pf_grid_t w;aw_pf_graph_t g;void *b;unsigned short route[16];aw_pf_plan_t plan;float at[3],goal[3];
    int skip[8],n,i;
    w.exterior=0;w.cx=0;w.cy=0;w.points=11;w.links=20;w.xyz=w_xyz;w.counts=w_counts;w.to=w_to;
    b=malloc((size_t)AW_RouteGraphBytes(11,20));assert(b);
    AW_RouteGraphInit(&g,b,11,20);
    assert(AW_RouteGraphBuild(&g,&w,1,NULL,0) && g.points==11 && g.links==20);
    at[0]=1297;at[1]=782;at[2]=3168;                       /* the player's feet where the walks ended */
    goal[0]=1311;goal[1]=1030;goal[2]=3168;                /* toward the north door, past point 38 */
    /* today's plan starts at the nearest point, 3, south behind the wall: the route goes back through it */
    assert(AW_RouteNearest(&g,at,&n,1)==1 && n==1);
    assert(AW_RoutePlan(&g,at,-1,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.start==1 && plan.count==3 && route[0]==1 && route[1]==2 && route[2]==10);
    /* point 3 no start: the nearest the walk climbs to straight is 10 on the ramp (38 up over 80); 12, 11, 18 and 13
     * on the gallery, nearer, rise 64 over 22 to 59: steeper than the walkable 46.4 degrees */
    skip[0]=1;
    assert(AW_RouteStartAfter(&g,at,skip,1,NULL,NULL)==4);
    /* the box does not go straight to 10 (the ramp's side): point 4, north on the floor */
    memset(not_clear,0,sizeof(not_clear));not_clear[4]=1;
    assert(AW_RouteStartAfter(&g,at,skip,1,clear_unless,&g)==2);
    assert(AW_RoutePlan(&g,at,2,goal,route,16,&plan)==AW_PF_ROUTE_GRID);
    assert(plan.start==2 && plan.count==2 && route[0]==2 && route[1]==10 && plan.end_nearest);
    /* 10 found blocked too: 4 without asking the box */
    skip[1]=4;
    assert(AW_RouteStartAfter(&g,at,skip,2,NULL,NULL)==2);
    /* none clear: the nearest the slope allows, as before the box was asked */
    for(i=0;i<11;i++)not_clear[i]=1;
    assert(AW_RouteStartAfter(&g,at,skip,1,clear_unless,&g)==4);
    /* every point he climbs to straight found blocked: none (the gallery is left) */
    skip[2]=2;skip[3]=3;skip[4]=9;skip[5]=0;skip[6]=10;
    assert(AW_RouteStartAfter(&g,at,skip,7,NULL,NULL)==-1);
    /* an unusable point is never the start */
    g.ok[2]=0;
    assert(AW_RouteStartAfter(&g,at,skip,2,NULL,NULL)==9);
    g.ok[2]=1;
    /* the slope's edge: a point 10 flat away rises at most 10 x 0.7238 / 0.69 = 10.49 */
    {
        aw_pf_grid_t e;aw_pf_graph_t h;void *c;static const short e_xyz[2][3]={{10,0,10},{0,10,11}};
        static const unsigned char e_counts[2]={0,0};static const unsigned short e_to[1]={0};
        e.exterior=0;e.cx=0;e.cy=0;e.points=2;e.links=0;e.xyz=e_xyz;e.counts=e_counts;e.to=e_to;
        c=malloc((size_t)AW_RouteGraphBytes(2,1));assert(c);
        AW_RouteGraphInit(&h,c,2,1);
        assert(AW_RouteGraphBuild(&h,&e,1,NULL,0));
        at[0]=0;at[1]=0;at[2]=0;
        assert(AW_RouteStartAfter(&h,at,NULL,0,NULL,NULL)==0);   /* 45 degrees: walked */
        at[2]=-0.5f;
        assert(AW_RouteStartAfter(&h,at,NULL,0,NULL,NULL)==-1);  /* 10.5 over 10 and 11.5 over 10: neither */
        at[2]=0.5f;
        assert(AW_RouteStartAfter(&h,at,NULL,0,NULL,NULL)==0);   /* 9.5 over 10 walked, 10.5 over 10 not */
        free(c);
    }
    free(b);
}
int main(int argc,char **argv){
    if(argc==3)return agree(argv[1],argv[2]);
    grids[0].map="";grids[0].cx=0;grids[0].cy=0;grids[0].points=7;grids[0].xyz=a_xyz;grids[0].counts=a_counts;
    grids[0].links=12;grids[0].to=a_to;
    grids[1].map="";grids[1].cx=0;grids[1].cy=1;grids[1].points=3;grids[1].xyz=b_xyz;grids[1].counts=b_counts;
    grids[1].links=4;grids[1].to=b_to;
    grids[2].map="";grids[2].cx=1;grids[2].cy=1;grids[2].points=1;grids[2].xyz=c_xyz;grids[2].counts=c_counts;
    grids[2].links=0;grids[2].to=c_to;
    grids[3].map="census";grids[3].cx=0;grids[3].cy=0;grids[3].points=2;grids[3].xyz=r_xyz;grids[3].counts=r_counts;
    grids[3].links=2;grids[3].to=r_to;
    table_checks();
    graph_build();
    seam_checks();
    route_checks();
    body_checks();
    walk_checks();
    stall_checks();
    cell_rows_checks();
    window_checks();
    detour_checks();
    start_checks();
    free(block);
    puts("aga_pathfind_test: ok");
    return 0;
}
