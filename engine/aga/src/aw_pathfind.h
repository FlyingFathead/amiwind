/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_pathfind.h: the computed route of dbg goto and dbg interact ... path (DBG-PATHFIND-73): the player walks to the
 * target along the original's path grids (the cells' PGRD records, id1/path-grids.lut, tools/path_grid_lut.py) and
 * steps aside for the people and creatures in the way, by his own movement keys (aw_interact.c, the engine's half).
 * The rules, as OpenMW 0.51 has them (our own code, nothing copied):
 *  - the route (apps/openmw/mwmechanics/pathfinding.cpp buildPathByPathgridImpl, pathgrid.cpp aStarSearch): the grid
 *    point nearest the player and, of the points his one reaches, the one nearest the target; the cheapest way over
 *    the grid's links between them (links are one-way as stored). OpenMW weighs a link by its Manhattan length; this
 *    weighs it by its straight length, so the route is the shortest one walked. When the straight line to the target
 *    is shorter than the way to either end's grid point, the walk goes straight (the same rule). When the player
 *    already stands past the first point toward the second (and the line to the second is clear, the engine's test),
 *    the first is left out (the same rule; GOTO-POINT-COUNTED-WHILE-BLOCKED-75: only while he walks, never from the
 *    water or the air; a point left out is never counted as walked).
 *  - an exterior route may cross cells: the grids of the cells between the player's and the target's (at most
 *    AW_PF_CELLS_SIDE a side) are joined where two neighbouring cells' grids have points within AW_PF_SEAM flat units
 *    and AW_PF_SEAM_Z height of each other across their border (the original's grids end at the cell borders; the
 *    designers put matching points on both sides). Such a join is a "seam", counted and named in the route's lines.
 *    A cell with no grid is never crossed by a guess: the route goes no further (the start's or the target's cell
 *    without one refuses the route by name).
 *  - stepping aside (apps/openmw/mwmechanics/actors.cpp predictAndAvoidCollisions): the walker looks AW_PF_AHEAD
 *    seconds ahead (at most AW_PF_LOOK units, AW_PF_GAP apart) for a person or creature it would meet and turns its
 *    movement sideways by the original's correction, never backward; a dead body is passed with half the correction;
 *    the walker's own fight (here: anyone fighting the player) is not avoided. Distances here are the engine's units
 *    (the original's x 0.25).
 * Everything below is pure (tests/aga_pathfind_test.c); off, nothing of it runs (a run allocates its graph at its
 * start and frees it at its end). */
#ifndef AW_PATHFIND_H
#define AW_PATHFIND_H

#include <stdio.h>
#include "aw_localroute.h"   /* the local route search (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75) */

/* ---- the table (big-endian): header AW_PG_HEADER bytes "AWPG", u16 version 1, u16 0, u32 grids, u32 points,
 * u32 links, u32 0; grid rows x AW_PG_ROW: map[16] (a room's map name, NUL-padded; empty for an exterior cell),
 * i16 cell x, i16 cell y (0 0 for a room), u32 first point, u32 first link, u16 points, u16 links; rows sorted by map
 * then cell (the exterior cells first); points x AW_PG_POINT: i16 x, y, z (an exterior cell's points in the original's
 * units from the cell's corner, a room's in the room map's units), u8 links, u8 0; links x 2: u16 the point a link
 * goes to (in its own grid), every point's links in point order. ---- */
#define AW_PG_HEADER 24
#define AW_PG_ROW 32
#define AW_PG_POINT 8
#define AW_PG_LINK 2
#define AW_PG_MAP 16
#define AW_PG_CELL 8192          /* an exterior cell's side, the original's units */
typedef struct {long grids,points,links,rows_at,points_at,links_at;} aw_pg_file_t;
typedef struct {char map[AW_PG_MAP];int cx,cy,points,links;long first_point,first_link;} aw_pg_row_t;
/* 1 and *T when the file F at BASE (SIZE bytes) is a table whose parts add up to SIZE */
int AW_PathGridOpen(FILE *f,long base,long size,aw_pg_file_t *t);
int AW_PathGridRow(FILE *f,const aw_pg_file_t *t,long index,aw_pg_row_t *r);
/* the row of exterior cell CX,CY (binary search), or of the first grid of room map MAP; its index, -1 none */
long AW_PathGridFindCell(FILE *f,const aw_pg_file_t *t,int cx,int cy,aw_pg_row_t *r);
long AW_PathGridFindMap(FILE *f,const aw_pg_file_t *t,const char *map,aw_pg_row_t *r);
/* a row's points (XYZ, COUNTS: its links per point) and links (TO): 1 when read and every link is inside its grid */
int AW_PathGridRead(FILE *f,const aw_pg_file_t *t,const aw_pg_row_t *r,short (*xyz)[3],unsigned char *counts,
                    unsigned short *to);

/* ---- the graph: the loaded grids, joined ---- */
#define AW_PF_CELLS_SIDE 4       /* an exterior route covers at most 4 x 4 cells */
#define AW_PF_GRIDS 16
#define AW_PF_MAX_POINTS 8192
#define AW_PF_MAX_LINKS 32768
#define AW_PF_SEAM 256.0f        /* a seam: two neighbouring cells' points this near (flat, original units) */
#define AW_PF_SEAM_Z 128.0f      /* ... and this near in height */
#define AW_PF_MAX_SEAMS 512
#define AW_PF_NONE 0xFFFFu
typedef struct {int exterior,cx,cy,points,links;const short (*xyz)[3];const unsigned char *counts;
                const unsigned short *to;} aw_pf_grid_t;
/* the seams between exterior grids A and B (their points numbered from BASE_A and BASE_B in the graph): pairs of
 * points within AW_PF_SEAM flat and AW_PF_SEAM_Z high of each other, when the two cells share a side; into PAIRS
 * (at most MAX); the count */
int AW_RouteSeams(const aw_pf_grid_t *a,int base_a,const aw_pf_grid_t *b,int base_b,unsigned short (*pairs)[2],int max);
typedef struct {
    int points,links,max_points,max_links;
    float (*at)[3];              /* an exterior point in the original's global units until the engine places it in
                                  * the scene's units; a room's in the room map's units */
    unsigned char *ok;           /* 1: a point the walk may use (the engine clears the ones outside the scene) */
    unsigned char *grid;         /* the loaded grid it comes from */
    unsigned short *index;       /* its number in that grid */
    unsigned short *first;       /* max_points + 1: the links of point i are to[first[i] .. first[i+1]) */
    unsigned short *to;
    unsigned char *seam;         /* per link: 1 a seam */
    float *cost;                 /* the search: the way's length from the start, -1 not reached */
    unsigned short *from,*heap,*slot;
} aw_pf_graph_t;
/* the bytes one block holds for a graph of POINTS and LINKS, and the graph laid out in BLOCK */
long AW_RouteGraphBytes(int points,int links);
void AW_RouteGraphInit(aw_pf_graph_t *g,void *block,int points,int links);
/* GRIDS (COUNT) and the seams (PAIRS, N, both ways) into G: 1, or 0 when they do not fit its sizes */
int AW_RouteGraphBuild(aw_pf_graph_t *g,const aw_pf_grid_t *grids,int count,const unsigned short (*pairs)[2],int n);
/* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: the link from point A to point B of G left out of its searches, that way only (the
 * link from B to A stays): it is turned back on A, which a search never takes; the number left out (0: no such link) */
int AW_RouteGraphDropLink(aw_pf_graph_t *g,int a,int b);

/* ---- the route ---- */
enum {AW_PF_ROUTE_NONE,AW_PF_ROUTE_STRAIGHT,AW_PF_ROUTE_GRID};
/* the K usable points nearest AT, nearest first (equal distances: the lower number), into OUT; the count */
int AW_RouteNearest(const aw_pf_graph_t *g,const float at[3],int *out,int k);
/* the cheapest ways from START over the usable points (cost, from); the number of points reached */
int AW_RouteSearch(aw_pf_graph_t *g,int start);
/* the same search in parts, for a game that runs on meanwhile (ARCHER-WAITS-UNDER-PLAYER-79): Begin gives the SIZE of its
 * heap (0: START is no usable point), Step looks at up to N points more and gives how many it did; over when SIZE is 0.
 * Nothing else may use the graph's search in between */
int AW_RouteSearchBegin(aw_pf_graph_t *g,int start);
int AW_RouteSearchStep(aw_pf_graph_t *g,int *size,int n);
/* the reached point nearest AT (equal: the lower number), -1 none */
int AW_RouteNearestReached(const aw_pf_graph_t *g,const float at[3]);
/* the points from the search's start to END into ROUTE (at most MAX), start first; the count, 0 when END was not
 * reached or the route does not fit */
int AW_RouteWay(const aw_pf_graph_t *g,int end,unsigned short *route,int max);
/* OpenMW's straight rule: 1 when the line from START to GOAL is shorter than START to the first grid point FIRST or
 * GOAL to the last LAST (3D) */
int AW_RouteStraightRule(const float start[3],const float goal[3],const float first[3],const float last[3]);
/* 1 when START stands past FIRST toward SECOND (flat: the dot product of FIRST->SECOND and FIRST->START above 0) */
int AW_RoutePastFirst(const float start[3],const float first[3],const float second[3]);
typedef struct {
    int kind;                    /* AW_PF_ROUTE_* */
    int start,end;               /* the grid points (graph numbers) */
    int end_nearest;             /* 1: END is the point nearest the goal; 0: that one is not reached from START */
    int count;                   /* points in the route */
    int seams;                   /* seams on it */
    float length;                /* its length, start point to end point */
    int no_grid;                 /* AW_PathfindPlan: 1 outdoors when none of the cells it reads has a path grid */
} aw_pf_plan_t;
/* The plan from START (the player's feet) to GOAL with START_POINT the grid point chosen for him (-1: the nearest):
 * the route's points into ROUTE (at most MAX). The kind; AW_PF_ROUTE_NONE when G has no usable point. */
int AW_RoutePlan(aw_pf_graph_t *g,const float start[3],int start_point,const float goal[3],unsigned short *route,int max,
                aw_pf_plan_t *out);

/* ---- the body's physical state (GOTO-POINT-COUNTED-WHILE-BLOCKED-75) ----
 * What holds a walker now, read from what the engine computed already (aw_body.c AW_BodyStateOf reads it off an
 * edict; any caller may ask, the walker at a credit and a debug diagnostic of a landing alike). Nothing here moves
 * anyone or changes a movement rule. The states:
 *   GROUND / SLOPE: on the ground flag (FL_ONGROUND), dry feet, a walkable floor under the box (SLOPE: steeper than
 *     AW_BODY_SLOPE_Z, still walkable; a floor not traced counts as GROUND);
 *   WADING: on the ground flag with the feet in the water and the waist out (waterlevel 1);
 *   SWIMMING: the waist under the water (waterlevel 2 or 3: sv_phys.c SV_CheckWater, the walk swims);
 *   WATER_WALKING: on the ground flag with dry feet over water: the point just under the feet is water. aw_walk.c
 *     water_walk lifts the player onto the surface and sets FL_ONGROUND, the world as his ground and waterlevel 0, so
 *     the flags alone read GROUND there; the point under the feet tells the two apart. A Water Walking magnitude over
 *     0 is not the same: on a dock with the spell on he stands on the dock (GROUND);
 *   AIRBORNE: off the ground, out of the water, not flying (a jump, a fall);
 *   LEVITATING: the move's own flight (aw_move.c AW_MoveLevitating: a Levitate magnitude while the scripts allow it and
 *     nothing paralyses him), out of the water (the walk swims first);
 *   TRANSITION: held by a load, a placement or an arrival hold (not walking yet: aw_scene.c arrival_hold_begin sets
 *     MOVETYPE_NONE) or no game running: no landing to judge yet;
 *   UNKNOWN: not moved by the walk (noclip, dbg vanish's or the debug flight's movement);
 * and, kept apart, the invalid ones: STARTSOLID (his box starts in a solid), ALLSOLID (wholly in one), UNLOADED (the
 * collision does not hold the ground there yet), EMBEDDED (his feet under the terrain's lowest height with no
 * support: fallen through). */
enum {AW_BODY_UNKNOWN,AW_BODY_GROUND,AW_BODY_SLOPE,AW_BODY_WADING,AW_BODY_SWIMMING,AW_BODY_WATER_WALKING,
      AW_BODY_AIRBORNE,AW_BODY_LEVITATING,AW_BODY_TRANSITION,AW_BODY_STARTSOLID,AW_BODY_ALLSOLID,AW_BODY_UNLOADED,
      AW_BODY_EMBEDDED,AW_BODY_STATES};
#define AW_BODY_SLOPE_Z 0.8192f   /* cos 35 degrees (aw_localroute.h AW_LR_EASY_RISE): a floor less upright is a slope */
typedef struct {
    /* what the state is judged from */
    int walking;          /* moved by the walk (MOVETYPE_WALK) */
    int held;             /* a load, a placement or an arrival hold has him (MOVETYPE_NONE), or no game runs */
    int loaded;           /* the collision holds the ground where he is (1 when the engine cannot tell) */
    int startsolid,allsolid;   /* his box where it stands, traced (0 when not traced) */
    int embedded;         /* under the terrain's lowest height with no support (0 when not traced) */
    int onground;         /* FL_ONGROUND */
    int waterlevel;       /* 0 dry, 1 the feet, 2 the waist, 3 the eyes (SV_CheckWater) */
    int water_under;      /* the point just under the feet is water or slime */
    int levitating;       /* the move's own flight test */
    float support_z;      /* the supporting floor's normal's upright part; 0: none found or not traced */
    /* the evidence said with it (never judged from) */
    float feet[3];        /* the feet (the box's bottom middle) */
    float vz;             /* the up speed */
    float water_walk;     /* the Water Walking magnitude (0 none) */
    float support_height; /* the supporting floor's height (support_z 0: none) */
    int watertype;        /* the contents at the feet (sv_phys.c: CONTENTS_WATER -3, SLIME -4, LAVA -5; EMPTY -1) */
    int ground;           /* the ground entity's number (0 the world, -1 none) */
    int traced;           /* the box traces were run (AW_BodyStateOf with TRACE) */
    int state;            /* AW_BodyState's answer, set by AW_BodyStateOf */
} aw_body_t;
int AW_BodyState(const aw_body_t *b);
const char *AW_BodyStateName(int state);   /* "GROUND", "SWIMMING", ... */
/* What a place expects of a walker there: ANY_VALID (any valid state but the air: a place of no kind given),
 * WALKABLE (standing on it, wading counts: a path grid point), SOLID_GROUND (standing, dry), SWIM (in the water),
 * WATER_SURFACE (on the water: swimming or held by it), FLY (levitating: a flight point), LAND (anything a fall can end
 * on: ground, a slope, wading, the water's surface), INTERACT (the reference used by the normal rules: judged by its
 * own reach and focus, any valid state here), TRANSFER (a door, travel, a spell or a script moved him: any valid state
 * once settled) */
enum {AW_EXPECT_ANY_VALID,AW_EXPECT_WALKABLE,AW_EXPECT_SOLID_GROUND,AW_EXPECT_SWIM,AW_EXPECT_WATER_SURFACE,
      AW_EXPECT_FLY,AW_EXPECT_LAND,AW_EXPECT_INTERACT,AW_EXPECT_TRANSFER,AW_EXPECTS};
const char *AW_BodyExpectName(int expect);   /* "WALKABLE", ... */
/* 1 when STATE is one EXPECT takes; 0 not (yet: AIRBORNE, TRANSITION and the invalid states are never one) */
int AW_BodyFits(int state,int expect);

/* ---- walking it ---- */
/* a route point's window: 1.2 of the walker's half width and two frames of his step (OpenMW aipackage.cpp
 * getPointTolerance), at least AW_PF_REACH_MIN; GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the frame counted at most
 * AW_PF_REACH_FRAME_MAX seconds (a long frame, a hitch, a slow rate never widens it past that: on the v0.0.75-dev11
 * image the window was about 48 at Wolverine Hall's dock; a 1 s hitch at a run made it about 200). A longer frame's
 * step past the point is judged by its move segment (AW_RouteSegmentNear) */
#define AW_PF_REACH_MIN 8.0f
#define AW_PF_REACH_FRAME_MAX 0.1f
float AW_RoutePointReach(float half,float speed,float frame_seconds);
/* AT the point: 1.2 of the walker's half width, at least AW_PF_REACH_MIN (the window without its frames) */
float AW_RoutePointAt(float half);
/* the least level distance from POINT to the walker's move this frame, from FROM to TO (his feet then and now) */
float AW_RouteSegmentNear(const float from[3],const float to[3],const float point[3]);
/* progress along a local route (aw_interact.c local_frame): more than this along it is progress */
#define AW_PF_PASSED 1.0f
/* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: when a route point (or a dbg goto point) counts. ROUTE-POINT-REACH-CUTS-CORNER-74
 * kept: within the window the point counts early only when the way on is in sight. Four checks, all of them:
 *   1. PROXIMITY on the level AND in height: AT the point (FLAT, or this frame's move segment NEAR, within AT) or within
 *      the window REACH with the way on in sight; and the point's height over the feet (DZ) within the player's height
 *      (AW_PF_POINT_FLOOR) and what the steepest walkable slope rises over FLAT;
 *   2. the PHYSICAL STATE is one the point EXPECTS (AW_BodyFits; a grid point expects WALKABLE, a flight point FLY);
 *   3. the SURFACE: the point's floor is the one the walker stands on, or a walkable floor his walk reaches it on
 *      (SURFACE, the engine's probe at the credit's moment: AW_PathfindPointSurface); not probed for a flight or a
 *      water place;
 *   4. PROGRESS: at the point, or the way on in sight (NEXT_CLEAR; 1 for the route's last point).
 * A stall, a timeout, a hold without coming nearer or the proximity alone is never one of them: on the v0.0.75-dev11
 * image the walk counted Wolverine Hall's dock point 82 (map vf2380, Exterior, cell 18,3, Azura's Coast Region, global
 * 148960 27051 41) from the water 23 short of it and 39 under its floor after a second held there (the old rule's
 * hold), then stopped blocked at its next link. A point not counted is walked on to; its stall starts the recovery
 * (round it, a wait, a local route, the route again without it) and only then the run stops, by name.
 * The verdicts: OUT (not in the window), ON (in the window, the way on not in sight: walk on to the point itself),
 * STATE (not in the state it expects), FLOOR (another floor: too far above or below), PROBE (every free check passed:
 * the surface is to be probed now), SURFACE (the probe says it is not his floor, or no walk reaches it), REACHED, and
 * WARNING (counted: no floor at the point's own height, his floor reaching its place; the grid's heights are not
 * always exact: counted with the evidence said). */
#define AW_PF_POINT_FLOOR 33.25f   /* the player's height (2 x AW_LR_LEVEL) */
#define AW_PF_SLOPE_RISE 1.0487f   /* the steepest walkable floor's rise per run (aw_localroute.h AW_LR_SLOPE_RISE) */
enum {AW_PF_SURF_UNPROBED,AW_PF_SURF_SAME,AW_PF_SURF_OTHER,AW_PF_SURF_NONE,AW_PF_SURF_NOWAY,AW_PF_SURF_UNLOADED,
      AW_PF_SURFS};
#define AW_PF_SURF_SAME_Z 2.0f    /* the walk's end and the point's floor found at one place: the same floor within it */
#define AW_PF_PROBE_MOVE 8.0f     /* a probe's answer kept for its point until the walker moves this far (level) */
const char *AW_RouteSurfaceName(int surface);
typedef struct {
    float flat;        /* the level distance from the feet to the point now */
    float near;        /* the least level distance of this frame's move to it (AW_RouteSegmentNear; >= 0) */
    float dz;          /* the point's height over the feet */
    float reach,at;    /* AW_RoutePointReach, AW_RoutePointAt */
    int next_clear;    /* the way on in sight (1: the route's last point) */
    int state,expect;  /* AW_BodyState's, what the point expects (AW_EXPECT_) */
    int surface;       /* AW_PF_SURF_: the probe's answer, UNPROBED before it ran */
} aw_pf_credit_t;
enum {AW_PF_CREDIT_OUT,AW_PF_CREDIT_ON,AW_PF_CREDIT_STATE,AW_PF_CREDIT_FLOOR,AW_PF_CREDIT_PROBE,AW_PF_CREDIT_SURFACE,
      AW_PF_CREDIT_REACHED,AW_PF_CREDIT_WARNING,AW_PF_CREDITS};
int AW_RoutePointCredit(const aw_pf_credit_t *c);
const char *AW_RouteCreditName(int verdict);   /* "out of reach", "on to it", ..., "reached", "reached, warning" */
/* 1 when VERDICT counts the point (REACHED or WARNING) */
#define AW_PF_COUNTS(v) ((v)==AW_PF_CREDIT_REACHED || (v)==AW_PF_CREDIT_WARNING)
/* stepping aside: the look ahead (engine units, the original's 10, 200 and 100 x 0.25) */
#define AW_PF_GAP 2.5f
#define AW_PF_LOOK 50.0f
#define AW_PF_LOOK_STRICT 25.0f
#define AW_PF_AHEAD 2.0f
typedef struct {float at[3],vel[2],half,half_z;int hostile,dead;} aw_pf_actor_t;
/* The walker at SELF (its feet), moving along FWD (a flat unit vector) at SPEED units a second, HALF its half width
 * and HALF_Z its half height, its destination LIMIT seconds away: its movement MOVE (x right, y forward; (0, 1)
 * walking straight on) turned to pass the first of the N actors O it would meet within AW_PF_AHEAD seconds (OpenMW
 * actors.cpp predictAndAvoidCollisions). A hostile one is not avoided. The index of the actor passed, -1 none (MOVE
 * then (0, 1)). */
int AW_RouteAvoid(const float self[3],const float fwd[2],float speed,float half,float half_z,float limit,
                 const aw_pf_actor_t *o,int n,float move[2]);
/* DBG-GOTO-AVOIDS-DISABLED-ACTOR-75: 1 when a person or creature is one the look ahead counts: drawn (its model,
 * MODELINDEX, not 0). A script's Disable keeps the actor's edict with no model and no collision (aw_mwhost.c
 * object_hide, ledger_hide): nothing stands where it stood, and the walk goes straight on, as a player's does. A body
 * keeps its model and is passed as before. */
int AW_RouteActorDrawn(float modelindex);
/* the way round a blocked link, tried once (OpenMW obstacle.cpp's evasion): forward and to the side for
 * AW_PF_EVADE_SECONDS; the side RIGHT_OPEN / LEFT_OPEN says is free (right when both): +1 right, -1 left; 0 when both
 * are shut (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: no side step into a wall; the local route plans round it instead) */
#define AW_PF_EVADE_SECONDS 1.0
int AW_RouteEvadeSide(int right_open,int left_open);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: a person or creature that is not fighting stands in the way, on BEING_SIDE of it
 * (+1 right, -1 left); RIGHT_OPEN and LEFT_OPEN say whether the player's box moves AW_PF_SIDE_LOOK that way through
 * the fixed shapes alone (the one in the way left out, as a player sees the room round it). The side to go round it:
 * away from it when that side is open, else round its far side when that one is, else AW_RouteEvadeSide's */
int AW_RouteEvadeSideRound(int right_open,int left_open,int being_side);
/* What a stalled stretch of a path run does next. BEING: the one in the way is a person or creature that is not
 * fighting (a wanderer's package moves it about its own spot, and the player waits for it as a player does: in OpenMW
 * a standing person gives way to no one by default, its setting "NPCs avoid collisions" being off); WAITS: the waits
 * at this point so far; ROUNDS: the times gone round at this point. AW_PF_STALL_ROUND: once round (first, and again
 * after each wait); AW_PF_STALL_WAIT: a step back (the back key for AW_PF_WAIT_BACK_SECONDS) and the keys let go until
 * it is off the way (AW_RouteInTheWay) or AW_PF_WAIT_SECONDS pass, AW_PF_WAITS times a point at most;
 * AW_PF_STALL_STOP: blocked, by name. The map in the way has the one round and the stop. */
#define AW_PF_WAITS 3
#define AW_PF_WAIT_SECONDS 8.0
#define AW_PF_WAIT_BACK_SECONDS 0.5
enum {AW_PF_STALL_ROUND,AW_PF_STALL_WAIT,AW_PF_STALL_STOP};
int AW_RouteStallNext(int being,int waits,int rounds);
/* 1 while one standing at AT (flat) is in the way from SELF to TO (flat): not behind SELF and not past TO by CLEAR or
 * more, and nearer the line between them than CLEAR (the two half widths and AW_PF_GAP) */
int AW_RouteInTheWay(const float self[2],const float to[2],const float at[2],float clear);
/* 1 when a wait for the one in the way is over: it is off the way (AW_RouteInTheWay) or has moved AW_PF_WAIT_MOVED from
 * FROM, where it stood when the wait began (a wanderer's spot can lie on the way itself: the walk tries again, its
 * steps aside and once round, each time it moved) */
#define AW_PF_WAIT_MOVED 8.0f
int AW_RouteWaitOver(const float self[2],const float to[2],const float at[2],const float from[2],float clear);
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the plan after a blocked link was left out (DETOUR) no longer reaches the grid
 * point nearest the target (NEAREST_NOW 0) while the plan before it did (NEAREST_BEFORE 1): the only way on is the
 * left-out link, and the run ends blocked by what is in it, by name, as when no route is left at all. A walk on from
 * the nearest point the detour reaches, straight toward the target, meets the map instead and ends far from the reason:
 * on the v0.0.75-dev3 image the walk to Mehra Milo's door (reference 482765, on the Hall of Wisdom's upper floor) left
 * out the corridor's link from the room's point 3 to its point 4, where Delmene Helas stood (map vpi008, Interior,
 * "Vivec, Hall of Wisdom", local 1324 747 3184, facing N 357, P:0), walked its one-point plan, went straight into the
 * wall below the gallery and ended "blocked ... the map" at local 1296 685 3184, facing W 270, P:0. 1 blocked */
int AW_RouteDetourBlocked(int detour,int nearest_before,int nearest_now);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the start of a plan after the first link of the route (from the player's place
 * to its first point) stayed blocked once gone round, which AW_PathfindLeaveOut cannot leave out (no grid point stands
 * behind it). The usable point nearest AT (his feet, 3D; equal: the lower number) that is not one of SKIP (the first
 * points found blocked from here, SKIPS of them), that he climbs to straight: its rise or fall from AT no steeper than
 * the walk takes (AW_PF_WALKABLE_Z: a gallery or a stair above the floor he stands on is not walked to straight), and
 * to which CLEAR(POINT, CTX) says his box goes straight (CLEAR NULL: every one; the AW_PF_START_TRIES nearest are
 * asked, nearest first); when none is clear, the nearest the slope allows; -1 none. On the v0.0.75-dev8 image the walk from the Hall of Wisdom's corridor to its north door
 * (reference 482647) started three times at the room's point 3, south behind Delmene Helas and the corridor's wall,
 * and ended blocked with none of its points walked (map vpi008, Interior, "Vivec, Hall of Wisdom", local 1297 782 3184,
 * facing S 162, P:0); the run's next plan starts at point 4, north on the same floor (the nearer 12, 11, 18 and 13
 * are on the gallery 64 above, 10 on its ramp). */
#define AW_PF_WALKABLE_Z 0.69f   /* quakedef.h AW_WALKABLE_Z, the steepest ground walked (test_pathfind_route.py: equal) */
#define AW_PF_NO_START_MAX 4
#define AW_PF_START_TRIES 8
int AW_RouteStartAfter(const aw_pf_graph_t *g,const float at[3],const int *skip,int skips,
                       int (*clear)(const float point[3],void *ctx),void *ctx);
/* the words of a route kind */
const char *AW_RouteKindName(int kind);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: one window of a long exterior way. FROM (the player) and GOAL (the target) in the
 * original's global units: OUT is GOAL itself when its cell lies fewer than AW_PF_CELLS_SIDE cells from FROM's on both
 * axes (0); else (1) the point on the line from FROM to GOAL where it leaves the AW_PF_CELLS_SIDE x AW_PF_CELLS_SIDE
 * cells that start at FROM's cell and go toward GOAL (the last unit inside the last of them), its height taken along
 * the line. The walk plans to that point, walks, and plans the next window from where it got to (another map, once
 * the engine's handoff at the map border has loaded it). */
int AW_RouteWindowGoal(const float from[3],const float goal[3],float out[3]);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the exterior cells an outdoor route reads, from the player's CX,CY to the
 * target's GX,GY (the rectangle between them, both corners in): each cell's row with a path grid into ROWS, each cell
 * without one into GAP (*GAPS of them); ROWS and GAP hold AW_PF_GRIDS (the AW_PF_CELLS_SIDE x AW_PF_CELLS_SIDE cells of
 * a window). The rows read; -1 when the rectangle is wider or taller than AW_PF_CELLS_SIDE cells. A cell without a
 * grid, the player's and the target's included, is passed over: the route runs over the grids of the others, never
 * through it by a guess (the original leaves most of its wild cells without a grid, the road cells -1,-9, 0,-9 and
 * -2,-3 between Seyda Neen and Balmora among them); 0 rows: no grid route at all. */
int AW_RouteCellRows(FILE *f,const aw_pg_file_t *t,long cx,long cy,long gx,long gy,aw_pg_row_t rows[AW_PF_GRIDS],
                     short gap[AW_PF_GRIDS][2],int *gaps);
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: a place of the open world is in play when the running map's terrain holds it
 * (IN_MAP: aw_world.c AW_WorldContains, its region row's cover less the 24-unit margin) or the CHIM window holds the
 * frame of its cell (WINDOW: there is a window, HELD: its cell is one of the window's; chim_chunks.c
 * ChimChunks_WindowCell). A type 1 crossing streams the next frame in while the running map keeps its name and its
 * units, so the map's own terrain ends where the window's next frame begins: up to v0.0.76-dev1 the walk's "here" and
 * the path grid's usable points read the map's terrain alone, and a point of the next frame stood on was never in
 * play (leg 6 of the main quest's first rung, map vf0930, its terrain ending 44 short of the point, in cell -1,-6 of
 * the frame vf0931 the window held). 1 in play, else 0 (the walk goes on toward its map). */
int AW_RouteInPlay(int in_map,int window,int held);

/* ---- the engine's half (aw_pathfind.c; only a running dbg goto ... path or dbg interact ... path calls it) ---- */
#define AW_PF_NEAR_MAX 16        /* the people and creatures near the walker looked at, at most */
#define AW_PF_SIDE_LOOK 32.0f    /* a side is open when the player's box moves this far to it */
typedef struct {float at[3];short cell[2];unsigned short point;unsigned char exterior,seam;} aw_pf_step_t;
struct edict_s;
/* The route from FEET (the player's) to GOAL (the target's place, the scene's units; GOAL_GLOBAL the same in the
 * original's global units outdoors, NULL in a room) over the scene's path grids: the kind; its points are kept
 * (AW_PathfindStep) for a grid route; WHY the reason a route is refused ("no route: ..."), ABOUT the grids used.
 * GOAL may be a way point toward a target further on (on another map, or past the 4 x 4 cells: AW_RouteWindowGoal).
 * MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: outdoors a cell without a grid, the player's and the target's included, is passed
 * over like a cell between them: the route runs over the grids of the cells that have one (the original's open world
 * leaves most of its wild cells without one), never through a gridless cell by a guess; when none of them has one,
 * PLAN's no_grid is 1 and the route is none (the caller walks straight). A room without a grid refuses the route. */
int AW_PathfindPlan(const float feet[3],const float goal[3],const float goal_global[3],aw_pf_plan_t *plan,char *why,
                    int size,char *about,int about_size);
int AW_PathfindSteps(void);
const aw_pf_step_t *AW_PathfindStep(int k);
void AW_PathfindStepName(int k,char *out,int size);   /* "cell -3,-2 point 152", "the room's point 12" */
void AW_PathfindFree(void);                           /* the run's end, New Game */
/* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: a link of the route still blocked after the walk went round it once (a wall the
 * grid's straight line between its two points crosses, met from that side only: going south in Seyda Neen, cell -2,-9
 * point 34 to point 24, at
 * map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local -44 99 64, global -11441 -71280 258,
 * facing S 159, tilt 0;
 * the same link walked north passes). AW_PathfindLeaveOut: the link from route point K-1 to K is left out, that way
 * only, of every later plan of the run, and the next plan starts at point K-1, as a player takes another way from the
 * last place he stood on it: 1, or 0 when K is not a link of the route, it is already left out or AW_PF_LEFT_OUT_MAX
 * are. AW_PathfindLeaveOutClear: none left out (a run's start and end); AW_PathfindLeftOut: how many are */
#define AW_PF_LEFT_OUT_MAX 8
int AW_PathfindLeaveOut(int k);
void AW_PathfindLeaveOutClear(void);
int AW_PathfindLeftOut(void);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the first link of the route (from the player's place to point 0) still blocked
 * after the walk went round it once: point 0 is no start from here for every later plan of the run, which starts at
 * the nearest other point he walks to (AW_RouteStartAfter): 1, or 0 when there is no route, the point is already one
 * or AW_PF_NO_START_MAX are. AW_PathfindLeaveOutClear clears them too. */
int AW_PathfindLeaveOutStart(void);
/* the walker P going to TO, GOAL_DISTANCE from its destination: its movement MOVE turned round the first person or
 * creature it would meet (not SKIP, the target's edict; never a hostile one); that one's edict and WHO its id, -1
 * none */
int AW_PathfindAvoid(struct edict_s *p,const float to[3],float goal_distance,int skip,float move[2],char *who,int size);
/* 1 when the player's box can move AW_PF_SIDE_LOOK to the SIDE (+1 right, -1 left) of the way to TO, its ground
 * followed as his movement takes it (aw_localroute.h AW_LocalWalk); PAST (an edict number, 0 none): the one in the
 * way, met first on that side, is looked past (the walls and fixed shapes decide) */
int AW_PathfindSideOpen(struct edict_s *p,const float to[3],int side,int past);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the person or creature the player's box meets right ahead on the way to TO (the
 * walk's stall: 24 units on), when it is not SKIP (the target's edict), not a body and not fighting the player: its
 * edict number and *SIDE (+1 right, -1 left of the way); 0 none */
int AW_PathfindBeingAhead(struct edict_s *p,const float to[3],int skip,int *side);
/* 1 when the player's box goes straight to the ground point TO (the past-the-first-point rule's test) */
int AW_PathfindLineClear(struct edict_s *p,const float to[3]);
/* GOTO-POINT-COUNTED-WHILE-BLOCKED-75 (aw_body.c): the body state of E (any edict; the Levitate test is the player's
 * own, 0 for another), into B, and its AW_BODY_ state. The flags and two point contents always (no trace: cheap enough
 * for every frame); TRACE also its box where it stands and the floor under it (two box traces: STARTSOLID, ALLSOLID,
 * the floor's slope and height, EMBEDDED). Read only: nothing is moved, nothing touched. Callable from anywhere a game
 * runs (the walker's credit, a debug diagnostic of a landing). */
int AW_BodyStateOf(struct edict_s *e,aw_body_t *b,int trace);
/* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the place of POINT against where the player P stands, probed at the moment it
 * would count (aw_pathfind.h AW_RoutePointCredit's SURFACE): its floor found by P's box dropped at its x y (POINT a
 * floor's height; MIDDLE: a box middle's, as the HUD gives a place, the range then a box height wider; a point the box
 * cannot stand on, by a counter or in a corner, keeps its own height; one inside a walkable slope that runs through
 * under it takes the slope's floor: aw_localroute.h AW_LocalSlopeFloor), and P's box walked from where he stands toward
 * its x y by the walk's step rule (aw_localroute.h AW_LocalWalk: each step up or down a walkable slope or a step, swept;
 * the people and creatures not counted) up to the point's window (AW_RoutePointAt) short of it, the rest counted at the
 * steepest walkable rise and a step. SAME: the walk ends on that floor; OTHER: on another one (under a balcony, a
 * staircase, on the floor below); NONE: no floor near its height and the walk reaches its place (the grid's height
 * off); NOWAY: no walk from here onto it (a wall, a drop, water between); UNLOADED. *FLOOR_Z (may be NULL): the floor's
 * height found (the feet's), *KIND (may be NULL): what closed the walk (aw_localroute.h AW_LR_). At most
 * 2 + AW_LR_SLOPE_PROBES + 3 x (its level distance / AW_LR_STEP + 1) traces, the slope's only at a point the box
 * cannot stand on. */
int AW_PathfindPointSurface(struct edict_s *p,const float point[3],int middle,float *floor_z,int *kind);
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: 1 when LOCAL (the scene's units) is in play (AW_RouteInPlay above: the running map's
 * terrain, or a cell whose frame the CHIM window holds). The walk's "here" (aw_interact.c) and the outdoor path grid's
 * usable points (AW_PathfindPlan) ask it; read only, one region row and one window lookup */
int AW_PathfindInPlay(const float *local);
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the ground AHEAD units on toward TO (at most to it), judged by the player's own step
 * rule (aw_localroute.h AW_LocalWalk, the map and the brush models; the people and creatures are the walk's waits):
 * AW_LR_OPEN, or what closes it: AW_LR_STEEP (a slope too steep to walk), AW_LR_RISE (a step too high), AW_LR_DROP,
 * AW_LR_WATER, AW_LR_UNLOADED, AW_LR_SOLID (*BLOCKER as AW_PathfindBlockerName reads it; may be NULL). A walk's stall
 * whose box sweeps ahead clear names it by this (aw_interact.c walk_blocker); at most 3 x (AHEAD / AW_LR_STEP + 1) box
 * traces, only at a stall */
int AW_PathfindWayAhead(struct edict_s *p,const float to[3],float ahead,int *blocker);

/* ---- the local route (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, aw_localroute.h): the engine's half ----
 * AW_PathfindLocalBegin: a plan for the player P from FROM (NULL: where his box stands now; a route's end, to plan the
 * next one while he walks this one) to GOAL (his box's middle there; GOAL_LEVEL: its height counts) within REACH, on
 * lattice K (0 .. AW_LR_SIZES-1); the run's block is allocated at its first plan (AW_PathfindLocalBytes bytes), 0 when
 * it cannot be. AW_PathfindLocalRun: AW_LR_FRAME_TRACES probes more of it, its state (AW_LR_RUNNING or its end).
 * AW_PathfindLocal: the plan (NULL none). AW_PathfindLocalTake: its route becomes the one followed (its points);
 * AW_PathfindLocalRoute: the route followed. AW_PathfindLocalFree: the block freed (the run's end, New Game).
 * The failed approaches of the scene in play (aw_localroute.h AW_LocalFailAdd): AW_PathfindFailAdd at AT heading DIR
 * (BEING: a person's or creature's, it expires), AW_PathfindFails the ones alive, AW_PathfindFailsClear (New Game; a
 * scene change clears them by itself); AW_PathfindFailsAge (a new walk begins) and AW_PathfindFailsForget (an earlier
 * walk's dropped, how many) as aw_localroute.h has them; AW_PathfindFailsAside (a stuck walk over the roads: those of
 * now put aside, ON 0 they count again). AW_PathfindBlockerName: the words of a probe's blocker (0 the map).
 * GOTO-NO-DROP-TO-LOWER-FLOOR-76: AW_PathfindLocalDrops: every plan begun from now takes drops of at most MOST units,
 * their floor looked for down to LOOK, its region the box heights LAND_LO to LAND_HI (aw_localroute.h DROPS;
 * MOST 0: none, as before). AW_PathfindLocalDrop: the route followed's drop: the index of its top (-1 none), its top
 * and its landing in FROM and TO. GOTO-WAYPOINT-BELOW-NO-DROP-77: AW_PathfindFloorUnder: the floor at X Y as the plans'
 * floor probe reads it (P's box dropped from TOP to BOTTOM, people and creatures passed through): its kind
 * (aw_localroute.h AW_LR_OPEN, AW_LR_SOLID, AW_LR_DROP none in range, AW_LR_WATER, AW_LR_UNLOADED), on AW_LR_OPEN the
 * box's middle standing there in *Z and the floor's normal's upright part in *NZ; nothing kept.
 * WALK-FALLS-OFF-RAMP-EDGE-78 (aw_localroute.h LEDGES), nothing kept: AW_PathfindLedge: 1 when the place X Y is a ledge
 * for P where he stands now, 0 a floor, where his box's middle would stand on it in *Z, -1 a wall, water or ground not
 * loaded (the fight asks it before a step: aw_fight.h AW_FightKeepOff). AW_PathfindBend: P on stretch
 * SEG of ROUTE, walking to TO: when that cuts a bend over a ledge, TO is a nearer point of the route and 1 is
 * returned; not in the air or in water.
 * ROUTE-WALK-SWIM-POINT-NO-WAY-77: AW_PathfindLocalSwim: every plan begun from now swims (ON; 0: none, as before), the
 * water's surface at SURFACE (the box's middle's units: aw_localroute.h SWIMS; the water as the engine's SV_CheckWater
 * reads it, water or slime). ROUTE-WALK-DETOUR-LEAVES-LINE-77: AW_PathfindLocalCorridor: the search of every plan begun
 * from now is constrained to HALF either side of the line from A to B (level, local units; its points only, not where
 * the walk carries him; NULL or HALF 0: none, as before; aw_localroute.h THE CORRIDOR). AW_PathfindLocalWall: what
 * closed the last plan's step from its point nearest the goal most toward it (aw_localroute.h WALL): its kind
 * (AW_LR_OPEN: none), *AT the step's far end (local), NAME the object met: in a CHIM frame the placement a ray along that
 * step hits (its model's name, reference and model id), always with *CANDIDATE 1 (no probe of the plan names a
 * placement: it collides as the map); else the entity the closing probe met, by name; else "the map"; "" for the kinds
 * of ground */
unsigned long AW_PathfindLocalBytes(void);
void AW_PathfindLocalSwim(int on,float surface);
void AW_PathfindLocalCorridor(const float *a,const float *b,float half);
int AW_PathfindLocalWall(float at[3],char *name,int size,int *candidate);
int AW_PathfindLocalBegin(struct edict_s *p,const float goal[3],int goal_level,float reach,int k,const float *from);
void AW_PathfindLocalDrops(float most,float look,float land_lo,float land_hi);
int AW_PathfindLocalDrop(float from[3],float to[3]);
int AW_PathfindFloorUnder(struct edict_s *p,float x,float y,float top,float bottom,float *z,float *nz);
int AW_PathfindLedge(struct edict_s *p,float x,float y,float *z);
int AW_PathfindBend(struct edict_s *p,const float (*route)[3],int points,int seg,float to[3]);
int AW_PathfindLocalRun(void);
/* after AW_PathfindLocalBegin: its route looked at for ledges all along (aw_localroute.h AW_LocalSearchLooks) */
void AW_PathfindLocalLooks(int most);
/* its end is none after all: the same search on past it (aw_localroute.h AW_LocalSearchNotThere) */
int AW_PathfindLocalNotThere(void);
const aw_lr_search_t *AW_PathfindLocal(void);
int AW_PathfindLocalTake(void);
const float (*AW_PathfindLocalRoute(int *points))[3];
void AW_PathfindLocalFree(void);
/* WALK-STUCK-NEAREST-ROAD-77 (aw_localroute.h A LINE): the line L through WAY, asked of the plans' own probes (the player
 * P's standing box, nothing moved); AW_PathfindLineRun: AW_LR_FRAME_TRACES probes more of it, its state */
void AW_PathfindLineBegin(struct edict_s *p,aw_lr_line_t *l,const float (*way)[3],const unsigned char *marks,int points,
                          float reach,float level);
int AW_PathfindLineRun(struct edict_s *p,aw_lr_line_t *l);
void AW_PathfindFailAdd(const float at[3],const float dir[2],int being);
int AW_PathfindFails(void);
void AW_PathfindFailsClear(void);
void AW_PathfindFailsAge(void);
int AW_PathfindFailsForget(void);
void AW_PathfindFailsAside(int on);
void AW_PathfindBlockerName(int blocker,char *out,int size);
/* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT): his trail in the scene in play, kept over the runs (a
 * road's points are a run each; a scene change clears it by itself, AW_PathfindTrailClear at New Game).
 * AW_PathfindTrailAdd: P's place now when he stands on the ground out of deep water (1 added); AW_PathfindTrailCount:
 * its points. The back-out from where P stands along it: AW_PathfindBackoutBegin (its state: AW_LR_RUNNING, or
 * AW_LR_NONE with no trail), AW_PathfindBackoutRun (AW_LR_FRAME_TRACES probes more, P's box), AW_PathfindBackout (it,
 * its way back in ROUTE), AW_PathfindBackoutTaken (walked to its pick: the way into the pocket remembered as failed,
 * AW_LR_BACK_FAILS at most, their count; the trail cut at the pick) */
int AW_PathfindTrailAdd(struct edict_s *p);
int AW_PathfindTrailCount(void);
void AW_PathfindTrailClear(void);
int AW_PathfindBackoutBegin(struct edict_s *p);
int AW_PathfindBackoutRun(struct edict_s *p);
const aw_lr_back_t *AW_PathfindBackout(void);
int AW_PathfindBackoutTaken(void);

#endif
