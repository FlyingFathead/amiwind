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
 *    the first is left out (the same rule).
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

/* ---- walking it ---- */
/* a route point is reached within this flat distance of the player's feet: 1.2 of his half width and two frames of
 * his step (OpenMW aipackage.cpp getPointTolerance), at least AW_PF_REACH_MIN */
#define AW_PF_REACH_MIN 8.0f
float AW_RoutePointReach(float half,float speed,float frame_seconds);
/* ROUTE-POINT-REACH-CUTS-CORNER-74: a route point within REACH of the player's feet (DISTANCE, flat) counts as walked
 * only when the way on is in sight from where he stands: NEXT_CLEAR (his box goes straight to the next point; 1 when
 * the point is the route's last), or he stands within AW_PF_REACH_MIN of it, or he gets no nearer to it: DISTANCE past
 * BEST (the least so far within the reach) by AW_PF_PASSED (walked by it), or STILL seconds without coming
 * AW_PF_PASSED nearer (AW_PF_HOLD_SECONDS: held; then it counts as before). Otherwise he walks on to the point itself.
 * The original's points stand round counters, tables and corners; with the reach of a slow frame (26 units at the
 * emulator's rate) the straight line on from short of a corner point can cross what the grid goes round (OpenMW
 * pathfinding.cpp skips a point early only after its navigator's shortcut check, isValidShortcut). 1 walked, 0 not */
#define AW_PF_PASSED 1.0f
#define AW_PF_HOLD_SECONDS 1.0
int AW_RoutePointDone(float distance,float reach,int next_clear,float best,double still);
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
 * AW_PF_EVADE_SECONDS; the side RIGHT_OPEN / LEFT_OPEN says is free (right when both or neither): +1 right, -1 left */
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
/* 1 when the player's box can move AW_PF_SIDE_LOOK to the SIDE (+1 right, -1 left) of the way to TO; PAST (an edict
 * number, 0 none): the one in the way, met first on that side, is looked past (the walls and fixed shapes decide) */
int AW_PathfindSideOpen(struct edict_s *p,const float to[3],int side,int past);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the person or creature the player's box meets right ahead on the way to TO (the
 * walk's stall: 24 units on), when it is not SKIP (the target's edict), not a body and not fighting the player: its
 * edict number and *SIDE (+1 right, -1 left of the way); 0 none */
int AW_PathfindBeingAhead(struct edict_s *p,const float to[3],int skip,int *side);
/* 1 when the player's box goes straight to the ground point TO (the past-the-first-point rule's test) */
int AW_PathfindLineClear(struct edict_s *p,const float to[3]);

#endif
