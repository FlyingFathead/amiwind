/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact.h: dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73), the commands a test
 * macro uses to reach a placed person, creature or object and to use it the way a player does:
 *   dbg goto <record id> [N] [walk|run|tp|auto|fly] [path] [noorbit] [usable]   dbg goto ref <reference> [walk|run|tp|auto|fly] ...
 *   dbg interact <record id> [N] [walk|run|tp|auto|fly] [path] [noorbit] [jump] [magic active|any|NAME] [usable]
 *   dbg interact ref <reference> ...
 *   dbg goto stop | status                            (dbg interact stop | status: the same)
 *   dbg goto point X Y Z [walk|run] [path]            (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a place, no object)
 * point: a place on the way, as a player picks a point along a road where the original's cells have no path grid (most
 * of the wild cells between Seyda Neen and Balmora): outdoors X Y Z in the original's global units (the debug HUD's
 * "global"), in a room in its own units (the HUD's "local"). Walked to by the same keys and stages as a target, over the
 * path grid with path and over the map borders outdoors; there when the player stands within a route point's reach of it
 * on the level (aw_pathfind.h AW_RoutePointReach, as a route point is reached), never faced, never used. Never a
 * teleport: tp, auto and fly are refused with it, and dbg interact refuses a point (nothing to use).
 * fly (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75): a levitating player flies there by his own Levitate movement, the view
 * tilted and turned to the way and the forward key held (aw_move.c air: the flight goes along the view at the effect's
 * fly speed), straight when that line is open and within the view's tilt, else up and across by one point beside it
 * (AW_InteractFlyRoute); refused when he is not levitating (never a fly cheat, never a teleport), stopped by what stops
 * him, ended "interrupted" when the Levitate ends in the air; a line every two seconds with the effect's time left.
 * The target is one placed reference: the record id's placement N (the id table id1/tp-ids.lut, as dbg tp id reads it)
 * or the reference itself (its stable number, the debug HUD's "source ref"). It must be in the game now (a person or
 * creature alive in its scene, an object not taken or disabled), else the run ends "missing reference".
 * Getting there: walk (the default) and run hold the player's own forward key toward it in a straight line, the view
 * turned to it, as the movement keys and the mouse would (cl_input.c's move hook): collision, locks and every window
 * stop him as they stop a player; it never goes through a door into another scene. Outdoors it walks over the map
 * borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a target placed in the open world on another map is walked toward, and
 * the engine's own handoff at the border loads the next map as it does for a player (aw_scene.c AW_SceneTick: his
 * place, view and speed kept); the walk goes on there, its route planned again (AW_InteractFarWay,
 * AW_InteractCrossVerdict). tp is the debug teleport of dbg tp id (in reach of it, facing it); auto walks where the walk
 * reaches it, over the map borders outdoors too, and takes the teleport from where the walk stopped (or at once when it
 * is in a room the player is not in, or the player is indoors). Every end line names the run's kind: "full gameplay"
 * (walked straight), "waypoint-assisted" (walked over the path grid's route) or "teleport-assisted".
 * The view stays level while he walks. Facing it: the one aim point of the automated aims (aw_aimpoint.h,
 * AIM-LEVEL-WALK-CENTRE-MASS-74): a person at three quarters of its drawn height above its feet (its race's height and
 * its own scale: the upper chest, the head in the frame), a creature at the middle of its drawn body, an object at its
 * box's point nearest the eye (aw_interact.c box_aim). Using it (interact): the use key's own command (+aw_use, cl_input.c
 * IN_AWUseDown: every lock, the census office's rule and the scripts' OnActivate as for the key), only when the frame's
 * focus is the target; then what the use changed, watched for a few seconds.
 * The orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, on unless the word noorbit): when the use key's focus from where the
 * face stands is not an object (after the aim points over its box), the run looks for it as a player does: it strafes
 * round it with its own strafe keys, the view held on it (a turn and a tilt, up as well as down), reading the focus as
 * it goes; it stops at a stand every AW_IX_ORBIT_STEP degrees round it, on rings at several distances, and at each one
 * turns the crosshair over its box and a little round its middle, standing and, when it lies lower than the eye,
 * crouched (the player's own sneak key: the eye the view is drawn from, lower, which the use key's focus looks from,
 * aw_move.h AW_MoveEyeDrop). Every stand and stance is said in a line; the use runs at the first that gives the focus.
 * dbg goto ... auto does the same for an object the use key's focus can hold.
 * The jump (DBG-INTERACT-FIND-LADDER-75, dbg interact ... jump): last of the player's keys, for a target above the eye
 * that nothing before gave the focus on ("the jump" below). His own magic (dbg interact ... magic, the same item): what
 * the script allows of what he really has, for a target out of reach or above ("the player's own magic" below).
 * Lines (machine-readable; a macro waits for "goto: done" or "interact: done"): "goto: start ...", "goto: cell ...",
 * "goto: walk stopped ...", "goto: reached ...", then one "goto: done: reached ..." or "goto: done: failed: REASON: ...";
 * interact adds "interact: use ..." and ends with "interact: done: OUTCOME: ..." or "interact: done: failed: REASON: ...".
 * Every one of them names the place: the map, Interior or Exterior, the cell, the local (and global) XYZ, the facing.
 * The rules below have no engine dependencies and are host-tested (tests/aga_goto_test.c); aw_interact.c is the engine's
 * half. Off (nothing running) the frame costs one pointer test in the move hook (aw_debug.c walkto_move). */
#ifndef AW_INTERACT_H
#define AW_INTERACT_H

#include <stdio.h>
#include "aw_ownmagic.h"   /* what a run may use of the player's own magic (DBG-INTERACT-FIND-LADDER-75) */
#include "aw_look.h"       /* the player's look range, the view's below (PLAYER-LOOK-RANGE-ORIGINAL-76) */

/* how the player gets there (the command's last word; walk when none) */
enum {AW_IX_WALK,AW_IX_RUN,AW_IX_TP,AW_IX_AUTO,AW_IX_FLY,AW_IX_HOWS};
/* what the words ask for */
enum {AW_IX_GO=1,AW_IX_STOP,AW_IX_STATUS};
#define AW_IX_ID 64
typedef struct {
    int verb;                  /* AW_IX_GO, AW_IX_STOP, AW_IX_STATUS */
    char id[AW_IX_ID];         /* the record id's words, one space between them ("" with a reference) */
    unsigned long reference;   /* ref N: the placed reference (0: by the record id) */
    long copy;                 /* N: the id's placement (0: not given) */
    int how;                   /* AW_IX_* */
    int path;                  /* path: the way over the path grids (aw_pathfind.h; DBG-PATHFIND-73) */
    int noorbit;               /* noorbit: no orbit round an object the face could not focus (a test's switch) */
    int jump;                  /* jump: the player's own jump for a target above (dbg interact; DBG-INTERACT-FIND-LADDER-75) */
    aw_om_allow_t magic;       /* magic active, magic any or magic NAME (up to AW_OM_NAMES of them): aw_ownmagic.h */
    int magic_said;            /* the word given: 0 no (active), 1 active or any, 2 names */
    int usable;                /* usable: the walk ends where the use key's focus is it (DBG-USE-WHEN-FOCUS-75) */
    /* point X Y Z (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75): a place on the way, no object: walked to and there within a
     * route point's reach; outdoors the original's global units (the debug HUD's "global"), in a room the room's own
     * (its "local") */
    int point;
    float at[3];
} aw_ix_args_t;
/* The words after the command into OUT: [ref NUMBER | point X Y Z | ID WORDS [N]] [walk|run|tp|auto|fly] [path]
 * [noorbit] [jump] [magic WORD], or stop, or status (the way, path, noorbit, jump and magic in any order; magic takes
 * the next word: active, any, or a spell's, item's, scroll's or potion's name or record id, quoted when it has spaces,
 * and magic NAME again for one more). A quoted id is one word. 1 when
 * they parse; 0 not (no target, ref without its number, a copy with a reference, a second number, a word after them
 * that is no way of getting there, a way, path, noorbit or jump twice, path with tp: a teleport walks no route; path
 * with fly: the path grid is on the ground; a point without its three numbers (a sign, at most 7 digits, at most 3
 * after a point), or with tp, auto, fly, noorbit or jump: a point is walked to, never teleported to, flown to, orbited
 * or jumped at, and no magic). dbg goto refuses jump and magic itself (aw_interact.c command): a goto uses nothing.
 * usable (DBG-USE-WHEN-FOCUS-75, AW_InteractUsableAsk) once, beside the others; never at a point (no target to focus) and
 * never with tp (a teleport walks nothing on the way). */
int AW_InteractArgs(int argc,char **argv,aw_ix_args_t *out);
/* dbg goto route [walk|run] [path] X Y Z [X Y Z ...] (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): a list of points walked one
 * after the other, each from where the walk to the one before it ended, as dbg goto point walks it (the first from
 * where the player stands); never a teleport. One line, not a block of lines: the step executor runs each line of a
 * batch as one console command (AW_EXEC_STEP_TEXT, 255 characters), and a line of bare numbers would be run as a
 * command of its own; one line of a batch holds about 11 points at the widest coordinates the debug HUD shows, the
 * console tokenizer 80 words (cmd.c MAX_ARGS); a longer way is several route lines, each waited for. */
#define AW_IX_ROUTE_POINTS 16
#define AW_IX_ROUTE_WORDS (3+3*AW_IX_ROUTE_POINTS)   /* route, the way, path, then the numbers */
typedef struct {
    int how;                              /* AW_IX_WALK or AW_IX_RUN */
    int path;                             /* path: each point over the path grid and the local route */
    int points;                           /* 1 to AW_IX_ROUTE_POINTS */
    float at[AW_IX_ROUTE_POINTS][3];      /* as dbg goto point takes them (outdoors global units, in a room local) */
} aw_ix_route_t;
/* The words after the command into OUT: route, then walk or run and path (each at most once, in any order), then the
 * points' numbers, three a point (as dbg goto point takes them). 1 when they parse; 0 not (no point, a point short of
 * its three numbers, more than AW_IX_ROUTE_POINTS, a word among the numbers, tp, auto, fly or noorbit: a route is
 * walked) */
int AW_InteractRouteArgs(int argc,char **argv,aw_ix_route_t *out);
/* DBG-READMAP-ROUTE-77: dbg goto waypoint FILE [walk|run] [path] [from N] [to M] [reverse] [resume]
 * [followground on|off]: a waypoint file's
 * points (aw_route_rules.h WAYPOINT FILES, awdbg/waypoints/NAME.awpoint) walked as dbg goto route walks its points, a
 * leg of AW_IX_ROUTE_POINTS read from the file at a time, so a file is not held to one line's 16 points. Every point
 * keeps the file's own number: from N starts at point N (the failed line names the point a walk did not reach), to M
 * ends at point M, reverse walks the file from its last point to its first (from N and to M still the file's numbers),
 * resume starts at the point where the last walk of the same file in the same direction ended failed (from its first
 * when none did). followground on (AWPOINT-FOLLOWGROUND-77) is the walk's way with the word or without it, and wins over
 * the file's FOLLOWGROUND line; off is taken here and refused by the engine (not yet: fly legs come later). FILE is
 * checked by aw_route_rules.c AW_WaypointStem in the engine (aw_interact.c), not here. */
#define AW_IX_WAYPOINT_WORD 256   /* a route's title from the index included (in quotes when it holds a blank) */
typedef struct {
    char file[AW_IX_WAYPOINT_WORD];   /* the route's word as typed: an index id, NAME or NAME.awpoint, or a title */
    int how;                          /* AW_IX_WALK or AW_IX_RUN */
    int path;                         /* path: each point over the path grid and the local route */
    long from,to;                     /* the file's point numbers, 1 on; 0 not given */
    int reverse,resume;
    int ground;                       /* followground: 0 not given, 1 on, 2 off */
} aw_ix_waypoint_t;
/* The words after the command into OUT: waypoint, FILE, then walk or run, path, from N, to M, reverse, resume and
 * followground on|off, each at most once, in any order (N and M of 1 to 5 digits, not 0). 1 when they parse; 0 not (no
 * file, a word the form does not take, tp, auto or fly: a waypoint is walked; a word twice; resume with from: resume
 * finds its own start; followground without on or off) */
int AW_InteractWaypointArgs(int argc,char **argv,aw_ix_waypoint_t *out);
const char *AW_InteractHowName(int how);
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_interact.c, engine only): where the player stands, as the debug HUD and the
 * goto lines say it ("map M, Exterior, cell X,Y (Region), local x y z, global x y z, facing W 270 P:19" or "map M,
 * Interior, cell \"C\", local x y z, facing ..."), into OUT (SIZE bytes): the rest's end line and dbg events' box,
 * dialogue and attack lines. 0 and "no game" when no game runs. */
int AW_InteractPlaceWords(char *out,int size);
/* DBG-INTERACT-ROUTES-73 part 2 (aw_interact.c, engine only; dbg route play, aw_route.c): how the last dbg goto or
 * dbg interact ended, the outcome of its done line ("reached", "door used", "failed: REASON", ...; "" before the
 * first), and in *COUNT (may be NULL) how many have ended since the boot (a dbg goto route counts once, at its end) */
const char *AW_InteractLastDone(unsigned long *count);
/* DBG-STUCK-TEST-75 (aw_interact.c, engine only; dbg stucktest, aw_stucktest.c): the running walk's last refusal of a
 * point ("" none); and the running walk's STUCK: it ends "failed: stuck" with DETAIL and 0 is returned (0 too when
 * none runs), or, in the assisted lane (MSQ-ASSISTED-LANE-75, AW_InteractStuckFallback), it takes the teleport and 1
 * is returned: the step waiting for it goes on, the batch is not stopped */
const char *AW_InteractRefusal(void);
int AW_InteractStuck(const char *detail);
/* MSQ-ASSISTED-LANE-75: dbg lane honest|assisted, the lane of every goto and interact run this session. A command,
 * never a setting: nothing saves it, the game always starts honest and New Game keeps it. HONEST, the default: each
 * way ends as it says (walk, run, a point and fly by name where they stop, a STUCK a failure of its own, auto by the
 * teleport from there). ASSISTED, a second, quick check of what comes after a walk that does not get there: a walk,
 * a run, a point's walk or a flight that cannot go on, and a walk found STUCK by dbg stucktest, takes the teleport
 * from there (a record: auto's own dbg tp id; a point: dbg tp X Y Z to its own numbers), so its done line says
 * "teleport-assisted" (the quest ladder holds that step only as an intervention, or a walked road's failure, never a
 * played pass); every start and done line names the lane, and the debug HUD shows "LANE: ASSISTED". tp is the
 * teleport already; a point in a room's own units keeps its way (dbg tp takes the original's global units only). */
enum {AW_IX_LANE_HONEST,AW_IX_LANE_ASSISTED,AW_IX_LANES};
int AW_InteractLaneWord(const char *word);   /* "honest" or "assisted" (any case): the lane; -1 otherwise */
const char *AW_InteractLaneName(int lane);   /* "honest" / "assisted" */
/* a switch's word (dbg npcaim), A-Z folded: 1 on, true, 1; 0 off, false, 0; 2 status; -1 another */
int AW_InteractSwitchWord(const char *word);
/* what a run goes to: a record (dbg tp id), a point outdoors (the original's global units: dbg tp X Y Z) or a point
 * in a room's own units (no dbg tp form) */
enum {AW_IX_TO_RECORD,AW_IX_TO_POINT,AW_IX_TO_ROOM_POINT};
/* 1 when a run by HOW to TARGET (AW_IX_TO_*) that cannot go on by its own way takes the teleport in LANE */
int AW_InteractTeleportFallback(int how,int target,int lane);
/* 1 when such a run, found STUCK by dbg stucktest, takes the teleport instead of failing: the assisted lane only, and
 * once (TELEPORTED: it took one already, a STUCK after it fails) */
int AW_InteractStuckFallback(int how,int target,int lane,int teleported);
/* (aw_interact.c, engine only) 1 while the lane is ASSISTED: the debug HUD's mark (aw_hud.c). In the host test
 * programs, which link only the files they test, a weak reference: without aw_interact.c it is NULL, the lane honest */
#if defined(AMIGA) && defined(__m68k__)
int AW_InteractLaneAssisted(void);
#define AW_INTERACT_LANE_ASSISTED() AW_InteractLaneAssisted()
#else
int AW_InteractLaneAssisted(void) __attribute__((weak));
#define AW_INTERACT_LANE_ASSISTED() (AW_InteractLaneAssisted?AW_InteractLaneAssisted():0)
#endif

/* A reference in the other form the engine keeps for an expansion's reference (aw_mwhost.c ref_other_form: master
 * index x 2^22 + number for a script's instance, x 2^20 for the stable one); a base game number is both. */
unsigned long AW_InteractRefOther(unsigned long reference);
/* The placement of REFERENCE (its stable number) in the id table (F at BASE, SIZE bytes; aw_listbox.h AWTI): its
 * number, with the record id that holds it in ID (AW_TP_ID bytes, as the table writes it), that id's first placement
 * (*FIRST) and its count (*COUNT); -1 when no placement is that reference (or the table is bad). Reads the placements
 * in blocks of AW_IX_SCAN rows from the file (nothing allocated), then one id row a step of a binary search. */
#define AW_IX_SCAN 32
long AW_InteractRefFind(FILE *f,long base,long size,unsigned long reference,char *id,long *first,long *count);
/* A person or creature a script moved (PositionCell; DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75): its placement row is
 * where it stood at the game's start, never where it is now, so the run looks for it as its change row says. BEING 1 for
 * a person or creature; MOVED 1 when its change row says a script moved it (aw_actors.h AW_ActorsMovedPlace: ROOM its
 * room's stable number, 0 outdoors); HERE the place loaded now (AW_ActorsRoom); ALIVE 1 when an edict of its reference
 * lives in the scene in play. AW_IX_MOVED_NO: not moved, its placement row as before; AW_IX_MOVED_HERE: that edict is
 * the target; AW_IX_MOVED_GONE: moved here but not alive in the scene now; AW_IX_MOVED_AWAY: moved to another place.
 * GONE and AWAY end the run (never its placement, never a teleport). */
enum {AW_IX_MOVED_NO,AW_IX_MOVED_HERE,AW_IX_MOVED_GONE,AW_IX_MOVED_AWAY};
int AW_InteractMovedTarget(int being,int moved,long room,long here,int alive);

/* The point a target is faced at when only its box is known (its race, scale and drawn frame not; the engine's face
 * takes the whole rule, aw_aimpoint.c AW_AimPointOf): the one rule of aw_aimpoint_rules.c. BEING the target's kind,
 * aw_aimpoint.h's numbers: AW_AIMPOINT_PERSON (1) three quarters of a person's height above its feet (the box's
 * bottom; race height 1, scale 1: 24.9 up), AW_AIMPOINT_CREATURE (2) the middle of its box, AW_AIMPOINT_OBJECT (0) the
 * middle of its box; ZMIN..ZMAX its box above ORIGIN (under one unit high: the residents' standing box, 0 to 33.25). */
void AW_InteractAimPoint(const float origin[3],float zmin,float zmax,int being,float out[3]);
/* The player's own view range (aw_look.h, the one place: cl_input.c CL_AdjustAngles and in_amiga.c IN_Move, the keys
 * and the mouse; 89 down and 89 up, the original's almost straight up and down, PLAYER-LOOK-RANGE-ORIGINAL-76; Quake's
 * 80 down and 70 up until v0.0.76-dev4): every automated aim and stand uses all of it, never a narrower limit of its
 * own (DBG-INTERACT-PLACE-POINT-CROUCH-74: a target high above, a flying creature in a fight, a shelf over the head) */
#define AW_IX_VIEW_DOWN AW_LOOK_DOWN
#define AW_IX_VIEW_UP AW_LOOK_UP
/* The view from EYE to AT: *YAW 0..<360 (left as given straight above or below), *PITCH positive looks down, within
 * the view's range (-AW_IX_VIEW_UP..AW_IX_VIEW_DOWN). The distance. */
float AW_InteractView(const float eye[3],const float at[3],float *yaw,float *pitch);

/* The straight walk's verdict a frame. DISTANCE: from the eye to the aim point, less its half width (dbg tp id's
 * AW_TpReach); STOP: close enough; CLEAR: the line from the eye to it is open. ARRIVED: within STOP and clear. STALLED:
 * no gain of AW_IX_STALL_GAIN units for AW_IX_STALL_SECONDS. TOO_LONG: walking for AW_IX_WALK_SECONDS. NOW: seconds. */
#define AW_IX_STALL_SECONDS 1.5
#define AW_IX_STALL_GAIN 8.0f
#define AW_IX_WALK_SECONDS 90.0
enum {AW_IX_GOING,AW_IX_ARRIVED,AW_IX_STALLED,AW_IX_TOO_LONG};
typedef struct {double started,best_at;float best;int judged;} aw_ix_walk_t;
void AW_InteractWalkStart(aw_ix_walk_t *w,double now);
int AW_InteractWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now);
/* the same verdict with its own time limit LIMIT (seconds) in place of AW_IX_WALK_SECONDS: the flight's */
int AW_InteractJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now,double limit);

/* ---- the flight (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75) ----
 * A levitating player flies along the view (aw_move.c air: OpenMW movementsolver.cpp, the move turned by the view's
 * pitch and yaw), so a leg is flown with the view turned and tilted at its end point and the forward key held. The
 * view tilts at most 89 up and 89 down (the player's own range, AW_IX_VIEW_UP/DOWN); a leg steeper than that would be
 * flown at the limit and pass under or over its point, so every leg keeps within AW_IX_FLY_UP up and AW_IX_FLY_DOWN
 * down. The route: straight to the aim point when that line is open (the player's box traced along it) and within the
 * tilt; else up and across by one point beside it: AW_IX_FLY_RADII distances out from it (x the stop distance) in
 * AW_IX_FLY_TURNS ways round it (the way back to the player first, then 45 degrees either side, and so on round), level
 * with it and one stop distance above it, each tried in that order until one whose two legs are open and within the
 * tilt is found (the engine traces them, a few a frame). Its speed is the effect's (the forward key's fly speed).
 * FLY-PLANNER-NO-RISE-OVER-RIM-75: last, rise first by one point beside the START: AW_IX_FLY_RADII distances out from
 * the eye in AW_IX_FLY_TURNS ways round it (the way toward the aim first, then 45 degrees either side, and so on round)
 * and AW_IX_FLY_RISES heights over it (1, 2 and 4 stop distances), then down to the aim. A player on a floor walled by
 * a rim he cannot step over (Tel Naga's walkway) leaves it so, as a levitating player rises before he crosses a wall:
 * every leg of the routes before it starts down into the floor or crosses the rim below its top. Tried after the 49
 * routes above, so a flight one of those flies keeps its route.
 * FLY-PLANNER-NO-SHAFT-CLIMB-75: a plumb leg (within AW_IX_FLY_PLUMB of the vertical through its start) keeps within the
 * tilt too: the view at its limit (89 up, 89 down) and turned toward the line each frame, the player rises or sinks
 * along it and swings round it by a step at most (aw_move.c air: the flight along the view, no inertia), as a player in
 * a shaft looks up and flies against its wall. So, very last, straight up (or down) first from the start to one of
 * AW_IX_FLY_PLUMBS heights (an eighth, a quarter, a half and one stop distance over the aim's, then its own: the lowest
 * first, as the hall at a shaft's top may be little higher than the player, and a frame's flight past the point lifts
 * the box further), then across to the aim: the way up a shaft no wider than the player's box and its swing (Tel
 * Branora's Upper Tower, the shafts up to Therana's Chamber, whose hall at the top is about one and a half players high
 * with a lip round the hole), where every route above leaves the shaft below its top. The climb counts as flown only
 * once the eye is at its point's height (AW_InteractFlyLegFlown), never the frame or two short of it another leg may
 * end, so the leg across never starts under the rim it was traced over. The straight line to a point right above or
 * below him is such a leg too. */
/* PLAYER-LOOK-RANGE-ORIGINAL-76: the same 5 degrees under the view's range as before (65 up and 75 down under Quake's
 * 70 and 80 until v0.0.76-dev4) */
#define AW_IX_FLY_MARGIN 5              /* degrees under the view's range */
#define AW_IX_FLY_UP (AW_IX_VIEW_UP-AW_IX_FLY_MARGIN)       /* degrees: the steepest leg up (84) */
#define AW_IX_FLY_DOWN (AW_IX_VIEW_DOWN-AW_IX_FLY_MARGIN)   /* the steepest leg down (84) */
#define AW_IX_FLY_UP_TAN 9.5143645f     /* tan(84 degrees): no tangent call (mathlib.c's FPU-safe trig only) */
#define AW_IX_FLY_DOWN_TAN 9.5143645f   /* tan(84 degrees) */
#define AW_IX_FLY_LEGS 2                /* points of a route at most: the one beside it, then the aim point */
#define AW_IX_FLY_TURNS 8               /* ways round the aim point (or the start), 45 degrees apart */
#define AW_IX_FLY_RADII 3               /* distances out from it: 2, 4 and 8 stop distances */
#define AW_IX_FLY_HEIGHTS 2             /* level with it, one stop distance above it */
#define AW_IX_FLY_ACROSS (1+AW_IX_FLY_HEIGHTS*AW_IX_FLY_RADII*AW_IX_FLY_TURNS)   /* the straight line and up and across */
#define AW_IX_FLY_RISES 3               /* rise first: 1, 2 and 4 stop distances over the start */
#define AW_IX_FLY_PLUMB_FIRST (AW_IX_FLY_ACROSS+AW_IX_FLY_RISES*AW_IX_FLY_RADII*AW_IX_FLY_TURNS)   /* the plumb ones */
#define AW_IX_FLY_PLUMBS 5              /* straight up or down first: 1/8, 1/4, 1/2, 1 stop over the aim's height, none */
#define AW_IX_FLY_PLUMB 1.0f            /* a leg's level length at most that counts as plumb (units) */
#define AW_IX_FLY_ROUTES (AW_IX_FLY_PLUMB_FIRST+AW_IX_FLY_PLUMBS)
#define AW_IX_FLY_SECONDS 300.0         /* a flight at most (the walk's 90 s is short for a climb at the slowest speed) */
#define AW_IX_FLY_SAY_SECONDS 2.0       /* a progress line this often */
/* 1 when the leg FROM -> TO keeps within the flight's tilt (a leg with no length, and a plumb one: 1) */
int AW_InteractFlyTilt(const float from[3],const float to[3]);
/* Route K from EYE to the aim point AIM, STOP the stop distance: K 0 the straight line (LEGS[0] the aim point), K 1 ..
 * AW_IX_FLY_ACROSS-1 up and across (LEGS[0] the point beside it, LEGS[1] the aim point), K AW_IX_FLY_ACROSS ..
 * AW_IX_FLY_PLUMB_FIRST-1 rise first (LEGS[0] the point beside and over the start, LEGS[1] the aim point),
 * AW_IX_FLY_PLUMB_FIRST .. AW_IX_FLY_ROUTES-1 straight up or down first (LEGS[0] the point right over or under the
 * start, an eighth, a quarter, a half, one and no stop over the aim's height, LEGS[1] the aim point). The count of its
 * points; 0 past the last. */
int AW_InteractFlyRoute(const float eye[3],const float aim[3],float stop,int k,float legs[AW_IX_FLY_LEGS][3]);
/* A route's words for the lines and the done line ("straight" / "up and across by local X Y Z, R from it, H above
 * it"), LEGS of COUNT points to AIM. The length written. */
int AW_InteractFlyRouteWords(const float legs[AW_IX_FLY_LEGS][3],int count,const float aim[3],char *out,int size);
/* The same for route K flown from EYE: a rise first route's words are "rise first by local X Y Z, R out from the
 * start, H above it", a plumb one's "straight up first to local X Y Z, H above the start" (or "straight down first
 * ..., H below the start"); the others' as AW_InteractFlyRouteWords. The length written. */
int AW_InteractFlyRouteWordsFrom(int k,const float eye[3],const float legs[AW_IX_FLY_LEGS][3],int count,
                                 const float aim[3],char *out,int size);
/* The leg's end is reached this near: the step of a frame at SPEED (units/s, FRAME seconds) twice, at least
 * AW_IX_FLY_REACH_MIN units. GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the frame counted at most AW_IX_FLY_REACH_FRAME_MAX
 * seconds, as the route window's (aw_pathfind.h AW_PF_REACH_FRAME_MAX). What went wrong: up to v0.0.75-dev12 (the
 * walker's verdict audit of 5b65ff087, read in the source, no run in play) the frame had no cap, so a long frame or a
 * hitch widened the reach with it: at 200 units/s a 1 s frame counted a leg flown 400 units short of its point, and the
 * next leg then started from where the flight really was, as the Ministry of Truth climb's legs do
 * (tests/macros/mechanics/spell-effects/levitate_ministry_ascent.awdbg). Why the check is there: a leg is flown only
 * near its point; a frame's flight past it is judged by its own segment (AW_InteractFlyLegPassed), never by a wider
 * window. */
#define AW_IX_FLY_REACH_MIN 8.0f
#define AW_IX_FLY_REACH_FRAME_MAX 0.1f
float AW_InteractFlyLegReach(float speed,float frame);
/* the least distance (3D) from TO to this frame's flight, the eye from FROM to EYE (a straight move; FROM == EYE: the
 * distance to the eye) */
float AW_InteractFlySegmentNear(const float from[3],const float eye[3],const float to[3]);
/* FLY-PLANNER-NO-SHAFT-CLIMB-75: 1 when leg LEG of route K is flown, the eye now at EYE, the leg's point TO, REACH its
 * reach (AW_InteractFlyLegReach), FROM_Z the eye's height where the flight began: within the reach of its point; the
 * climb (or the sink) of a straight up (down) first route only once the eye is at or over (under) its point's height
 * as well, so the leg across never starts lower (higher) than it was traced */
int AW_InteractFlyLegFlown(int k,int leg,float from_z,const float eye[3],const float to[3],float reach);
/* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the same, the frame's flight FROM -> EYE judged as well: flown when the eye is
 * within REACH of TO now (AW_InteractFlyLegFlown), or this frame's flight passed within AW_IX_FLY_REACH_MIN of it (a
 * frame longer than the capped window flies past the point; its segment is where he was), the climb's (sink's) height
 * rule on the eye now as before. FROM NULL: the eye alone */
int AW_InteractFlyLegPassed(int k,int leg,float from_z,const float from[3],const float eye[3],const float to[3],
                            float reach);

/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the same verdict for a walk over the open world's maps, whose way can take minutes:
 * a walk that still gets nearer is never TOO_LONG (each gain moves its best by AW_IX_STALL_GAIN at least, so the distance
 * bounds it). Past AW_IX_WALK_SECONDS it is STALLED when its last gain is AW_IX_STALL_SECONDS old, else it goes on with
 * its clock started again. */
int AW_InteractLongWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now);
/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the walk to a point (dbg goto point X Y Z) a frame. FLAT: the player's distance to
 * it on the level; REACH: a route point's reach at his speed now (aw_pathfind.h AW_RoutePointReach, at least
 * AW_PF_REACH_MIN): ARRIVED within it, nothing else to judge (no line, no stand, no face: a point is no object).
 * LONG_WALK (outdoors, the point in the open world: the way can take minutes): AW_InteractLongWalkJudge, only a stall
 * ends it; else AW_InteractWalkJudge. */
int AW_InteractPointJudge(aw_ix_walk_t *w,float flat,float reach,int long_walk,double now);

/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the way to a target that is not in the scene in play. HOW: the run's way
 * (AW_IX_WALK ...); EXTERIOR: the target is placed in the open world; OUTDOORS: the player stands in it. FAR_WALK: walked
 * to over the map borders by the movement keys (walk, run and auto), the engine's handoff loading each next map;
 * FAR_TP: the teleport (tp always; auto when no walk goes there: a room, or the player indoors); FAR_FAIL: named, a walk
 * never goes through a door. */
enum {AW_IX_FAR_WALK,AW_IX_FAR_TP,AW_IX_FAR_FAIL};
int AW_InteractFarWay(int how,int exterior,int outdoors);
/* A scene change while an outdoor run walks: the map border's handoff keeps the player's place in the open world
 * (aw_scene.c load_scene with region_crossing: the arrival is his global place in the next map's units). OUTDOORS: he
 * stands in the open world after it; MOVED: how far his global place (the original's units, flat) is from where he
 * stood before it, below 0 when it could not be placed. CROSS_ON: the handoff, the walk goes on; CROSS_ROOM: a room
 * (a door, a script); CROSS_AWAY: moved further than AW_IX_CROSS_MOVED (a teleport, a load) or not placed. */
#define AW_IX_CROSS_MOVED 1024.0f
enum {AW_IX_CROSS_ON,AW_IX_CROSS_ROOM,AW_IX_CROSS_AWAY};
int AW_InteractCrossVerdict(int outdoors,float moved);
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the walk toward another map of the open world (FAR) at a point (dbg goto point; SPOT
 * 1): FLAT its level distance, REACH a route point's reach at the player's speed (aw_pathfind.h AW_RoutePointReach),
 * COUNTS its four checks count where he stands (aw_pathfind.h AW_PF_COUNTS: its height, his body's state, its floor).
 * 1: reached there, though no map border was crossed and the scene in play never said it holds the point (a type 1
 * crossing keeps the running map's name; aw_pathfind.h AW_RouteInPlay). Up to v0.0.76-dev1 such a walk ended only by a
 * map border's handoff or the point found in the scene, and one that stood on its point stopped there "0 from it, in
 * the way: nothing" (leg 6 of the main quest's first rung, four tries). An object, a person or a creature (SPOT 0) is
 * never ended so: its face and use need it in the scene. */
int AW_InteractFarAtPoint(int spot,float flat,float reach,int counts);
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the words for what the ground ahead closes a stalled walk with, when the player's
 * box swept ahead meets nothing (aw_localroute.h AW_LR_ kinds, judged by his own step rule: aw_pathfind.c
 * AW_PathfindWayAhead): a slope too steep to walk, a step too high, a drop, water, the ground not loaded yet; NULL for
 * AW_LR_OPEN, AW_LR_SOLID (its blocker is named by the caller) and any other kind. Up to v0.0.76-dev1 every such stall
 * read "nothing in the box's way (a step too high, a slope, or the controls held)", whichever it was. */
const char *AW_InteractGroundWords(int kind);

/* Where the player may stand to use it (INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74), judged from where he stands. FLAT: the
 * level distance from the eye to the aim point; HALF: its half width (0 not measured); DZ: the aim point's height over
 * the eye (below: negative); REACH: the use reach; STOP: the walk's stop. A place is good when the eye is within REACH
 * less AW_IX_REACH_MARGIN of it (dbg tp id's AW_TpReach: FLAT less HALF, then with DZ), at most STOP from its box on the
 * level, and the view to the aim point tilts at most AW_IX_TILT_DOWN down or AW_IX_TILT_UP up: the player's whole view
 * range (DBG-INTERACT-PLACE-POINT-CROUCH-74; before, 70 down and 60 up, ten degrees short of it, so a shelf over the
 * head or an object at the feet sent the walk back where a player looks at it; a steeper aim than the range puts the
 * crosshair past it). The eye 32 units over the floor is 32 from an
 * object lying there, so the eye's own distance alone (the walk's stop before) was met only standing on top of it.
 *   OK: a good place.          NEARER: too far on the level (or no good place on this level: the ground may change).
 *   BACK: too steep, over it or right under it, with a good place further back on the level: a step back.
 *   OUT: too steep and no good place on this level at all (more than about the reach less the margin below or above
 *   the eye): not usable from this floor. */
#define AW_IX_REACH_MARGIN 8.0f
#define AW_IX_TILT_DOWN AW_IX_VIEW_DOWN
#define AW_IX_TILT_UP AW_IX_VIEW_UP
#define AW_IX_TILT_DOWN_TAN AW_LOOK_DOWN_TAN   /* tan(89 degrees): no tangent call (mathlib.c's FPU-safe trig only) */
#define AW_IX_TILT_UP_TAN AW_LOOK_UP_TAN       /* tan(89 degrees); 80 and 70 until v0.0.76-dev4 */
enum {AW_IX_STAND_NEARER,AW_IX_STAND_OK,AW_IX_STAND_BACK,AW_IX_STAND_OUT};
int AW_InteractStand(float flat,float half,float dz,float reach,float stop);
/* The good band on the level of the same rule: *LEAST to *MOST from the aim point (FLAT within it: OK). 0 when there is
 * none on this level (AW_IX_STAND_OUT everywhere). */
int AW_InteractStandBand(float half,float dz,float reach,float stop,float *least,float *most);
/* OPENING-HATCH-OUT-OF-REACH-DEV1-76: whether a path run keeps its grid route without weighing a local route against
 * it. The local route plans on the player's own floor and ends within the walk's stop of the target on the level, its
 * height not counted (aw_interact.c lr_target); so a target that no place on his floor can use (the stand band of
 * AW_InteractStandBand empty there: DZ_HERE, its aim point's height over his eye now, HALF its half width from there)
 * but a place on the floor of the grid route's last point can (DZ_END, HALF_END: the same over the eye of the player
 * standing at that point) is reached only by the grid route's way to that floor. 1: the grid route is kept; 0: the two
 * are weighed as before (both floors can use it, or neither can: then the stand decides where the walk ends).
 * Origin: on the v0.0.76-dev1 image (and every image since 548ca76b9, the local route in every path walk, first in the
 * v0.0.75-dev12 line) the opening's walk to the prison ship's hatch (chargen_shipdoor, reference 397569) took a 72-unit
 * local route under the hatch on the hold's floor (map prison, Interior, cell "Imperial Prison Ship", local 25 22 -9,
 * facing S 192, P:0; the aim point 78 over the eye, the deck between) over the 785-unit grid route up the stairs to the
 * landing (local 42 8 64), where up to v0.0.75-dev11 the player looked 10 degrees up at it, 14 from the eye, and used
 * it; the run ended out of reach and a new game never left the ship. */
int AW_InteractGridToFloor(float half,float dz_here,float half_end,float dz_end,float reach,float stop);
/* The stand band on the player's floor in words, for an end with no good place there (aw_interact.c no_stand): "the
 * stand band on this floor is empty: ..." with what closes it (the height past the use reach less its margin, or the
 * view's tilt range meeting the reach), or "the stand band on this floor: L to M from it on the level". OUT ended. */
int AW_InteractBandWords(float half,float dz,float reach,float stop,char *out,int size);
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76: how far on the level from a measured object's box a path run's local route to it
 * may end (aw_interact.c lr_target): the use reach REACH less AW_IX_REACH_MARGIN at the height DZ of the box's point
 * nearest the eye over the eye (the original's activation distance and OpenMW's use ray: the eye's distance to what it
 * hits), at least the walk's stop STOP; STOP itself when no place on this floor is in that reach (the height past it:
 * the stand band's own rule decides there, AW_InteractGridToFloor and no_stand). The walk on from the route's end is
 * judged as before (aw_interact.c walk_frame: a good place, or stalled within the reach less its margin with a clear
 * line). Measured to the box, never to its middle: a load door's use box can lie behind the doorway the player's box
 * meets. Origin, 548ca76b9 (the local route in every path walk, first in the v0.0.75-dev12 line): the last stretch was
 * planned to within the stop (32) of the use box's middle. The Foreign Quarter's Lower Waistworks door
 * (ex_velothi_loaddoor_01, reference 186512, Morrowind.esm) has its use box (door bank: x -106.55 to -105.48) behind
 * the canton's entrance piece ex_vivec_ent_b_01 (reference 196228), which stops the player's box 34.8 from the box
 * (x -70.7 on the walkway at z 464.8, v0.0.76-dev2 build's collision): no way on any lattice, four tries, and the main
 * quest's walk stopped at map vivec_city, Exterior, cell 3,-10 (Ascadian Isles Region / Vivec, Foreign Quarter), local
 * -59 3004 464, global 32531 -80143 1859, facing N 006, tilt 0, 187 from the door (v0.0.76-dev2 image); on the
 * v0.0.75-dev2 image the walk stalled there and used it, 34 from the eye. A door's reach 56 less 8 at its height: 48. */
float AW_InteractLocalReach(float dz,float reach,float stop);
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76, the walk that begins near its door: how near the local route ends, AWAY from the
 * goal on the level now, ROOM what AW_InteractLocalReach gives, STOP the walk's stop. The stop only for a walk that
 * goes on already (WALKING: the WALK stage, whose keys begin before its route is planned) and stands within ROOM: a
 * way round what is in its line. From farther off ROOM, stalled or not: nearer is what it lacks. Origin: up to
 * v0.0.78-dev3 every plan of the WALK stage took the stop, so also the first plan of a walk begun nearer its door
 * than the path grid's points. The outer door of Arkngthand (reference 83130) keeps the player's box 44 from its use
 * box's middle: from map vf0944, Exterior, cell 0,-2, local 1874 -811 933, facing S 184, tilt 0, 68 away, no
 * lattice had a place within 32, and the walk stood 65 from it, beyond its use reach 56, stall after stall. */
float AW_InteractLocalEnd(int walking,float away,float room,float stop);
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the way down to a target on a floor below by a drop, as the player steps off a ledge
 * (aw_localroute.h DROPS; aw_interact.c lr_target, drop_frame), never a teleport, a levitation or a debug shortcut.
 * AW_InteractDropWanted: 1 when no place on the player's floor can use the target (the band of AW_InteractStandBand
 * empty for DZ_HERE, its aim point's height over his eye now, HALF its half width) and it lies below (DZ_HERE under 0):
 * a path run's local route then takes drops; 0: as before.
 * AW_InteractDropWindow: the eye heights from which the band is not empty for an aim point on a box whose upright
 * bounds are LO to HI (the point nearest the eye: level from an eye between them, at HI from one above, at LO from one
 * below; LO = HI for a point): *EYE_LO = LO less the most the view tilts up to within the reach, *EYE_HI = HI plus the
 * most it tilts down to (each to a hundredth, by the same band). 0 when there is none (the reach within its margin).
 * For a door's use box 31 high (reach 56, stop 32, HALF 0) it is about 45 under its bottom to 47 over its top.
 * AW_InteractDropMost: the deepest fall in original units, up to LOOK, whose landing leaves at least AW_IX_DROP_SPARE
 * of HEALTH, LOSS(CTX, H) the game's own health loss landing from H original units (aw_move.c AW_MoveFallLoss from the
 * player's Acrobatics, Jump and fatigue: fFallDamageDistanceMin, the Acrobatics rule; OpenMW apps/openmw/mwmechanics/
 * character.cpp); LOSS NULL (god mode: no fall damage) LOOK; 0 when no fall is survived. A drop deeper than it is
 * refused, by name and with its loss. Origin: on v0.0.76-dev2 the main quest's walk from Divayth Fyr's floor to the
 * Onyx Hall's door (reference 370712; map ri7f818982ea, Interior, base game, "Tower of Tel Fyr, Hall of Fyr", from
 * local 1033 1183 3724 beside him to the door's use box round local 964 980 3598, its floor about 129 lower: 516
 * original units) ended "out of reach" at local 972 1005 3729 on the floor above it, facing S 201, its aim point 144
 * below the eye: the local route closed every step down past a step's height as a drop, and the upper floor's low
 * beams (7 to 18 units over the box) closed most of its steps there as solid (aw_localroute.c floor_at). */
#define AW_IX_DROP_SPARE 1.0f
#define AW_IX_DROPS_MAX 4        /* drops a run takes, at most */
int AW_InteractDropWanted(float half,float dz_here,float reach,float stop);
int AW_InteractDropWindow(float half,float lo,float hi,float reach,float stop,float *eye_lo,float *eye_hi);
float AW_InteractDropMost(float (*loss)(void *ctx,float height),void *ctx,float health,float look);
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the use key's own reach for a target, as its focus measures it (aw_scene.c
 * focus_base): a person or creature (BEING) AW_IX_TALK_REACH (aw_scene.c USE_ACTOR_REACH), a door (DOOR), a load door
 * or a hinged one, AW_IX_DOOR_REACH (aw_scene.c USE_DOOR_REACH, aw_hinged_door.c HD_REACH), anything else ACTIVATE (the
 * original's iMaxActivateDist in map units, aw_inventory.c AW_ActivateDistance: 48). The walk, the face and their lines
 * take it; up to v0.0.75-dev5 a door's was taken as 48. */
#define AW_IX_TALK_REACH 72.0f
#define AW_IX_DOOR_REACH 56.0f
float AW_InteractUseReach(int being,int door,float activate);
/* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: the same with the player's Telekinesis, EXTRA map units (aw_scene.c
 * AW_SceneUseExtra, the focus's own reading; 0 without the effect), on OWN, the reach above. As the focus gives it
 * (aw_activate.h AW_FocusTelekinesis): none for a person or creature (BEING), nor for a load door that is unlocked and
 * untrapped (OPEN_WAY: no travel at range); a thing, a hinged door, a locked or trapped load door have it. An outside
 * review found, and v0.0.75-dev12's source showed, that dbg interact judged every place by OWN alone: with the effect
 * running a target 60 over the eye was "out of reach" from everywhere, and a walk stopped 60 short asked no focus, where
 * the player's own use has it. How near the walk goes is as before (AW_InteractStand's STOP). The effect is the
 * player's own and already running; nothing here casts it. */
float AW_InteractReachNow(int being,int open_way,float own,float extra);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): the words and the verdict of the use key's reach for a debug
 * command that stands in for the player's own use of a placed thing (dbg rest N bed REF, dbg levelup bed REF and dbg
 * levelup read REF: aw_interact.c AW_InteractUseRange). WHAT names the thing ("bed", "book") and REFERENCE it;
 * DISTANCE is from the eye to where the line to its middle meets its shape (below 0: it is not placed in this scene),
 * REACH the use key's own (AW_InteractUseReach, Telekinesis's AW_InteractReachNow). In the honest lane (ASSISTED 0) 1
 * only within the reach (DISTANCE at most REACH), else 0 and OUT says why, with the distance; in the assisted lane 1, and
 * OUT says no reach check was made. Up to v0.0.76-dev1 these commands used a bed or a book from anywhere on the map, so
 * a rung that never walked to it read as played. */
int AW_InteractRangeWords(int assisted,float distance,float reach,const char *what,unsigned long reference,char *out,
                          int size);
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): the words a blocked walk's end adds when the link it could not pass
 * is held by one who is not fighting and still stood in the way after the waits and the ways round it (aw_interact.c
 * held_note): "held by a person who is not fighting and stays in the way: WHO (reference R), standing at local X Y Z,
 * still there after N waits; the walk does not pass there" (CREATURE 1: "a creature that is not fighting"; WHO NULL or
 * "": "someone"; REFERENCE 0: "no reference"; AT NULL: "standing at a place not measured"; AT in the scene's units, cut
 * toward zero as the place words are). The length written, cut to SIZE, never past it. */
int AW_InteractHeldWords(const char *who,int creature,unsigned long reference,const float at[3],int waits,char *out,
                         int size);
/* A walk stopped short with something in the line from the eye to the aim point (a doorway's frame, a counter's edge):
 * the target is used from where the player stands, as a player presses the use key there, when the walk's VERDICT is
 * AW_IX_STALLED (never TOO_LONG), DISTANCE (from the eye to where the line to the aim point enters its box, the walk's
 * own measure; below 0 unmeasured) is within REACH (the use key's own, AW_InteractUseReach) and FOCUS: the use key's
 * focus from there, the view turned to the aim point or one of the face's aim points over its box, is the target
 * (in the use key's own order: the opening's own object, aw_opening.c, then aw_scene.c AW_SceneFocusFrom; never a
 * looser test of its own). 1 then; else 0 and the stall goes on as before: the door's front (AW_InteractDoorFront),
 * round it, then blocked by name (auto: the teleport), and one line says why it was not used there. On v0.0.75-dev4
 * and dev5 the walk to the Hall of Wisdom's north canton door (reference 117172) stopped 36 from its use box at the
 * east side of its entrance, which stood in every line from the eye to the box (so the focus there was not the door,
 * rightly), and ended blocked four times at
 * map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region / Vivec, St. Olms), local 298 -1358 160, global 33963 -97592 643, facing SW 219, tilt 0 */
int AW_InteractStallUse(int verdict,float distance,float reach,int focus);
/* DBG-USE-WHEN-FOCUS-75 (the word usable, dbg goto and dbg interact; the maintainer, 2026-12-21: go somewhere and find
 * the thing until interacting is possible, and interact when it becomes possible): the walk asks the use key's focus
 * as it goes, the way the stall's ask above does (from where the player stands, the view turned and tilted to the aim
 * point, then to the face's aim points over its box, in the use key's own order), and ends the moment the focus is
 * the target: the face takes it from there (interact: the use; goto: faced). Asked only while DISTANCE (the eye's,
 * the walk's own measure; below 0 unmeasured) is within REACH, the use key's own, and at most once in
 * AW_IX_USABLE_FRAMES frames: FRAME the frame now, LAST the frame of the last ask (0: none yet). 1: ask now. Without
 * the word nothing is asked during a walk, as before. Cost of an ask: up to AW_IX_AIM_TRIES focus traces. */
#define AW_IX_USABLE_FRAMES 4
int AW_InteractUsableAsk(float distance,float reach,unsigned long frame,unsigned long last);
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: whether the line from the eye to the aim point is blocked: what it meets lies
 * more than ALLOW short of the aim point (SHORT_BY; the aim point lies that far inside its box) and is not the target's
 * own collision (OWN: a being's edict, or an object's own collision box or the map within it: the CHIM frame map keeps
 * a box with no faces for every reference of aw_activated.h, tools/chim/frame_map.py keep_activated, its model's box
 * grown by 1). 1 blocked. On v0.0.75-dev5 the line to the census office yard barrel (chargen barrel fatigue, reference
 * 172851, aimed at its placed point, ALLOW 12) entered that barrel's own box 12.06 short of the point (measured on the
 * build's own boxes from the stop; the map's own collision of the barrel lay 9.7 short) and was called blocked by
 * "func_wall"; the walk never arrived, stopped 32 from it and never pressed the use key, at
 * map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 104 -47 57, global -10846 -71869 230, facing E 083, tilt 0 */
int AW_InteractLineBlocks(float short_by,float allow,int own);
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: a load door's front, where a player lines up with a doorway before he walks to
 * it. LO..HI: its use box (its door bank row's, as the use key tests it); FROM: the player's place (its level counts).
 * The box's face is its thinner level side when the other is at least AW_IX_FRONT_RATIO times as wide (a door's slab; a
 * box near square, a trapdoor or a hatch lying flat, has none), its front the side FROM stands on. When FROM stands off
 * the face's span (along the face, more than its half width less AW_IX_FRONT_INSET from its middle line), *AT is the
 * point straight out from the face's middle on that side, FROM's own distance from the face plus AW_IX_FRONT_BACK, kept
 * within AW_IX_FRONT_MIN .. AW_IX_FRONT_MAX, at FROM's height: 1. Else 0 (no face, or FROM in front of it already). The
 * walk goes there after a stall at the door, once a run, before it goes round (aw_interact.c front_next): the use key's
 * focus takes a load door only along a line clear to within 16 of its box (aw_scene.c door_along, DOOR_USE_SLACK), and
 * a doorway's frame stands in every line from beside it. On v0.0.75-dev5 the walk to the Hall of Wisdom's north canton
 * door (ex_velothi_loaddoor_01, reference 117172, its use box 256.0 -1388.2 143.7 to 287.6 -1387.1 191.4) came at it
 * from the north-east and stopped against the east side of its entrance (the Velothi entrance placement, reference
 * 137141), every line from the eye to the box meeting that entrance 23 to 31 before the box (measured on the build's
 * own collision), and ended blocked four times at
 * map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region / Vivec, St. Olms), local 298 -1358 160, global 33963 -97592 643, facing SW 219, tilt 0;
 * its front from there is 37.65 out, at local 271.8 -1350.0, and from straight in front of the door the line to the box
 * meets the door itself */
#define AW_IX_FRONT_RATIO 4.0f
#define AW_IX_FRONT_INSET 4.0f
#define AW_IX_FRONT_BACK 8.0f
#define AW_IX_FRONT_MIN 24.0f
#define AW_IX_FRONT_MAX 40.0f
int AW_InteractDoorFront(const float lo[3],const float hi[3],const float from[3],float at[3]);
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: the walk to a load door's front (AW_InteractDoorFront's AT) is there when FROM
 * (the player's feet) stands in front of the face of the use box LO..HI (along it within its half width less
 * AW_IX_FRONT_INSET of its middle line: where AW_InteractDoorFront finds him in front already), or on the level within
 * AW_IX_FRONT_REACH of AT: 1. Else 0, and the walk goes on (a stall still ends it, aw_interact.c front_frame). Never
 * the route points' reach (aw_pathfind.h AW_RoutePointReach, 1.2 times the player's half width plus two frames of the
 * walk), which at the game's frame rate is as far as the front stands from a stall beside the door: on the
 * v0.0.75-dev8 image the walk to the Hall of Wisdom's north canton door (reference 117172) counted as arrived 25 from
 * its front after 2 units, never lined up with the doorway, and ended blocked four times at
 * map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region / Vivec, St. Olms), local 298 -1358 160, global 33963 -97592 643, facing SW 219, tilt 0
 * (the run that went in that day was pushed in front of it by side steps round a passer-by, at local 287 -1352) */
#define AW_IX_FRONT_REACH 8.0f   /* aw_pathfind.h AW_PF_REACH_MIN: a route point stood on */
int AW_InteractFrontReached(const float lo[3],const float hi[3],const float from[3],const float at[3]);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: where a path run's plan over the path grid goes for its target. A load door
 * measured by its door bank row's use box (DOOR_BOX 1: the box the use key tests for it, its corners LO and HI) is
 * planned to that box's middle, set at its bottom: the door the player walks to and uses, the route ending at the grid
 * point nearest it and the straight rule judged against it. Anything else, a load door with no box included, keeps its
 * placed point PLACED (DOOR_BOX 0). GOAL gets the point (it may be PLACED itself); 1 the box's, 0 the placed point.
 * A load door's model may stand far from its placement: an Ashlander yurt's door is placed at the yurt's middle while
 * its flap, and its use box, is on the yurt's side. On v0.0.75-dev4 the plan to the door of a yurt in Urshilaku Camp
 * (ex_ashl_door_01, reference 129902) ended at the grid point nearest that middle, on the yurt's far side from the
 * flap; the straight leg met the yurt's hide and stopped 102 from the use box, four tries, at
 * map vf0747, Exterior, cell -4,18 (Ashlands Region / Urshilaku Camp), local 326 44 202, global -27367 151731 811, facing SE 134, tilt 0 */
int AW_InteractPlanGoal(int door_box,const float placed[3],const float lo[3],const float hi[3],float goal[3]);
/* The aim points over an object's measured box LO..HI seen from EYE, tried in turn while the use key's focus is not the
 * target (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the skill book on the lighthouse's floor shows only its strip in front of
 * the bench; its middle lies under the bench's edge, behind the paper on it), as a player moves the crosshair over what
 * shows of it: 0 the middle, 1 the middle of the side facing the eye most on the level, 2 the near corner, 3 the middle
 * of the other near side, 4 the middle of its top; each AW_IX_AIM_INSET inside the box (half its size at most), at the
 * box's middle height but for the top. 0 for K past the last (OUT untouched). */
#define AW_IX_AIM_TRIES 5
#define AW_IX_AIM_INSET 1.5f
int AW_InteractAimTry(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]);
const char *AW_InteractAimTryName(int k);

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74) ----
 * An object the use key's focus does not reach from where the face stands (the Dwemer puzzle box on the open lower board
 * of the Dwemer bookshelf in Arkngthand, Cells of Hollow Hand: from local 850 682 3688, looking NE 067 down 35, the line
 * meets the shelf's side 11 short of it; from local 845 693 3688, looking E 088 down 34, the focus is the box and it is
 * taken). The run looks for it as a player does: round it on rings (the first where the face stood, then further out
 * where the view to it is shallower, then nearer in), a stand every AW_IX_ORBIT_STEP degrees, reached by the strafe keys
 * with the view held on it and the focus read on the way; at each stand the crosshair positions of AW_InteractSweepPoint,
 * standing and, when the aim point lies lower than the standing eye, crouched (the sneak stance's lower eye). */
#define AW_IX_ORBIT_STEP 30             /* degrees round it from one stand to the next */
#define AW_IX_ORBIT_STANDS 12           /* stands on a ring: once round it */
#define AW_IX_ORBIT_RINGS 3
#define AW_IX_ORBIT_RING_APART 4.0f     /* a ring this near another one is the same ring */
#define AW_IX_ORBIT_REACHED 2.0f        /* a stand is reached this near (units: along the ring and in or out) */
#define AW_IX_ORBIT_CARROT 10.0f        /* degrees: the strafe steers to the point this far on along the ring */
#define AW_IX_ORBIT_SECONDS 180.0       /* the whole orbit at most; then it ends, said so */
#define AW_IX_SWEEP 9                   /* crosshair positions at a stand, in each stance */
#define AW_IX_SWEEP_TAN 0.0349208f      /* "a little" round its middle: a turn or a tilt of two degrees (tan 2) */
/* A ring round its middle CENTRE (on the level) of radius RADIUS[RING], its stands counted in steps of
 * AW_IX_ORBIT_STEP degrees from where it starts (U0: the way from the middle to there), + to the player's right as he
 * faces it (the strafe right key; counterclockwise seen from above). Number 0 first (where the ring starts: where the
 * player stands on the first ring, the same way out on the others), then one step to SIDE, one step the other way and
 * on that way round to the stand before the first side's (once round), each walked to from the one before; a way the
 * strafe could not go on (AW_InteractOrbitMoved with 0) is given up, and the stands left are taken from the first
 * side's on. */
typedef struct {
    float centre[2],u0[2];
    float radius[AW_IX_ORBIT_RINGS];
    int rings,ring;
    int side;                   /* +1 the right first, -1 the left */
    int phase;                  /* 0 the ring's start, 1 the first side's step, 2 the other way, 3 the first side on, 4 done */
    int lo,hi;                  /* the steps reached round the ring */
    int blocked[2];             /* the way given up: [0] the right, [1] the left */
    int target;                 /* the step being walked to */
    int stands;                 /* stands reached, every ring */
} aw_ix_orbit_t;
/* The rings round an object from FLAT (the level distance from its middle to the player now), its good band LEAST..MOST
 * on the level (AW_InteractStandBand) and NEAREST (the least the player's box beside its box allows): the first FLAT
 * kept within the band, then MOST less 2 (further out, the view shallower) and LEAST plus 2 (nearer in, not under
 * NEAREST), each only AW_IX_ORBIT_RING_APART from the rings before it. The count, 0 with no band. */
int AW_InteractOrbitRings(float flat,float least,float most,float nearest,float radius[AW_IX_ORBIT_RINGS]);
/* The orbit round CENTRE from FROM (the player's place on the level), the RINGS radii of AW_InteractOrbitRings, SIDE
 * first (AW_InteractOrbitFirstSide) */
void AW_InteractOrbitStart(aw_ix_orbit_t *o,const float centre[2],const float from[2],const float *radius,int rings,
                           int side);
/* The next stand of the ring now: 1 and *STEP; 0 the ring is done (every stand reached, or no way left to strafe). */
int AW_InteractOrbitNext(aw_ix_orbit_t *o,int *step);
/* The walk to the stand of AW_InteractOrbitNext ended: REACHED 1 there, 0 the strafe stalled (that way is given up; the
 * ring's own start not reached: the ring is given up). */
void AW_InteractOrbitMoved(aw_ix_orbit_t *o,int reached);
/* The next ring, starting the same way out as the player at FROM: 1, 0 none left. */
int AW_InteractOrbitNextRing(aw_ix_orbit_t *o,const float from[2]);
/* Stand STEP of the ring now, on the level */
void AW_InteractOrbitStandAt(const aw_ix_orbit_t *o,int step,float out[2]);
/* The first side: the one whose first stand's line to its middle stops less short (RIGHT_SHORT, LEFT_SHORT: how far
 * short, 0 clear); the right on a tie. +1 the right, -1 the left. */
int AW_InteractOrbitFirstSide(float right_short,float left_short);
/* Degrees round CENTRE from FROM to TO, + to the right (counterclockwise seen from above), -180..180: the strafe's
 * progress round it, summed each frame */
float AW_InteractTurned(const float centre[2],const float from[2],const float to[2]);
/* The strafe round it: the player at POS (on the level) facing along FACING (on the level, any length; the view held on
 * its middle), LEFT degrees still to go round CENTRE (+ to the right) on a ring of RADIUS: the forward and the strafe
 * right moves (*FORWARD, *SIDE, -1..1 of each key's speed, together at most 1) toward the point AW_IX_ORBIT_CARROT
 * degrees on along the ring (the stand itself when nearer), in or out to the ring on the way; slower within 8 units of
 * the stand. The distance still to go (along the ring and in or out to it). */
float AW_InteractOrbitKeys(const float centre[2],float radius,const float pos[2],const float facing[2],float left,
                           float *forward,float *side);
/* A crosshair position at a stand: K 0 the middle of its box LO..HI, 1..4 the aim points over it (AW_InteractAimTry),
 * 5..8 a little above, below, left and right of its middle seen from EYE (a turn or a tilt of two degrees, kept within
 * the box). With no box (LO == HI, its placed point): K 0 the point, 1..4 two degrees round it, 5..8 four. 0 past the
 * last (OUT untouched). */
int AW_InteractSweepPoint(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]);
const char *AW_InteractSweepName(int k);
/* 1 when crouching may help: the aim point AIM_Z lower than the standing eye EYE_Z */
int AW_InteractCrouchHelps(float aim_z,float eye_z);
/* One try of the orbit, as its line says it */
typedef struct {
    int stand,ring,step;        /* the stand (1 the first), its ring (1 the first), its steps round from the ring's start */
    float radius;               /* the ring's distance from its middle, on the level */
    int crouched;               /* 0 standing, 1 crouched */
    int position;               /* the crosshair position (AW_InteractSweepName), -1 while strafing */
    float yaw,pitch;            /* the view (pitch positive looks down) */
    const char *focus;          /* what the use key's focus was ("it" when the object) */
} aw_ix_try_t;
/* "orbit stand 3 of ring 1 (30 degrees to the left of where the ring starts, 31 from its middle), crouched, the
 * crosshair on a little above its middle, facing E 088 P:34: the focus is it" */
int AW_InteractTryWords(const aw_ix_try_t *t,char *out,int size);
/* A view as the debug HUD writes it (aw_hud.c: +Y north, yaw 0 east, the tilt P positive looking down): "E 088 P:34" */
int AW_InteractViewWords(float yaw,float pitch,char *out,int size);

/* What a use changed. The screen by the remote console's names (aw_remote.c screen_name, AW_RemoteScreen). */
enum {AW_IX_SCREEN_GAME,AW_IX_SCREEN_DIALOGUE,AW_IX_SCREEN_CONTAINER,AW_IX_SCREEN_BOOK,AW_IX_SCREEN_MESSAGEBOX,
      AW_IX_SCREEN_OTHER,
      /* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 4: the rest window ("rest", aw_wait.c AW_WaitWindowName), which a bed's
       * use opens (its script's ShowRestMenu, aw_mwhost.c, AW_RestOpen with the bed). Up to 0bb5cda68e it read as
       * OTHER, so a bed used by dbg interact ended "failed: nothing happened" with its window up (read in the source and
       * run natively, tests/aga_walkhurt_glue_test.c; not seen in a run) */
      AW_IX_SCREEN_REST};
int AW_InteractScreen(const char *name);
/* OPENING-PLAYED-FROM-RESTART-75: a script's message box over the game while the run walks (WALKING: a stage that
 * moves the player by his keys: the walk, the route, the outdoor walk, the door in the way, the orbit), its scene still
 * the run's (SAME_SCENE) and the player alive (ALIVE): the run holds, its keys let go, until the box is answered (the
 * macro's handler presses its button, as a player reads it and presses Ok), then the stage goes on with its clocks
 * moved on by the time held (no stall, wait or timeout runs out because of the box); a box up AW_IX_BOX_WAIT seconds
 * ends the run "interrupted". Every other window, the console, another scene or the player's death interrupts it as
 * before. On the v0.0.75-dev3 image the opening's tutorial box at the hatch (the script CharGenCustomsDoor, reference
 * 397569, at map prison, Interior, "Imperial Prison Ship", local 32 54 43, facing S 164, P:0) ended the hatch walk
 * "interrupted" ten points into its route. 1 while the run holds */
#define AW_IX_BOX_WAIT 60.0
int AW_InteractBoxHold(int walking,int screen,int same_scene,int alive);
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: one of the player's active magic effects as the watch sees it (aw_effects.h
 * aw_effect_info_t): its number 0..142, the attribute or skill it names (-1 none), its source (the spell's row, an
 * item's), its magnitude and the seconds it has left (below 0: constant) */
#define AW_IX_FX 64           /* the player's effects at most (aw_effects.h AW_EFFECTS_PLAYER) */
typedef struct {short effect,arg;int source;float magnitude,left;} aw_ix_fx_t;
/* one look at the game: the screen, the scene (AW_InteractHash of its name), whether a load is on, the carried count
 * of the target's id (-1: not an item), the target taken or disabled, the movers away from their start, a hinged
 * door's leaf (DOOR: AW_IX_LEAF_*, "the leaf" below; DEGREES how far it is open, HELD against the player in its swing),
 * the count of notice lines shown so far (a line with no speaker in the
 * notice box: a script's MessageBox without buttons, which the original shows as a fading notice, not a window; aw_ui.c
 * AW_UINoticeLatest), and the player's active magic effects (FX_COUNT of them in FX). INTERACT-SAME-MAP-DOOR-
 * NOTHING-HAPPENED-75: LOADED, a load the watch saw since the use (aw_interact.c used_frame: its loading branch), so a
 * load door whose destination is in the same map, which loads that map again under the same name (aw_scene.c use_link,
 * load_scene: "map voi010" from voi010), is the door used as a door into another map is; look() writes it 0 */
typedef struct {int screen;unsigned long scene;int loading,loaded;long items;int gone,movers,door,degrees,held;
                unsigned long notices;int fx_count;aw_ix_fx_t fx[AW_IX_FX];
                int whose,by_it;   /* DBG-INTERACT-FIND-LADDER-75, "the proof" below */
                /* the target is the stats gym's box and its visit is in play: its own counts (AW_GymBoxNow) */
                int gym;unsigned long gym_opens,gym_tokens;long gym_carried;
               } aw_ix_seen_t;
/* THE LEAF (DBG-GOTO-HINGED-DOOR-NAMED-MAP-74): a hinged door is open when its leaf rests at its open angle, closed when
 * it rests shut, and neither while it turns or is held part way by somebody in its swing. Seen on v0.0.79-dev1 in Andrano
 * Ancestral Tomb, map ri8c361151ce, Interior, at the door with reference 332331, local 256 1426: "door opened" and
 * "VERIFIED ... it stands open now, was closed" while the leaf was held against the player ("The door is obstructed. Step
 * aside."). The look read the door's open flag (aw_hinged_door.h aw_door_open), which its use sets at the press.
 * AW_InteractLeaf: the state of a leaf AMOUNT degrees open with its turn DIR (AW_HingedDoorPose: +1, -1, 0 still).
 * The use's watch (aw_interact.c used_frame) goes on while the leaf is part way, AW_IX_WAYDOOR_SECONDS at most, and
 * steps the player back out of its swing by his back key while it is held against him, as the walk does at a door in
 * its way: the leaf turns on by itself then, and a second use would turn it back. Still part way after that: "failed:
 * obstructed", which says how far it is open and that he should step aside. The settling time of an ordinary door runs
 * from the leaf's first turn, so its use ends as soon as the leaf rests */
enum {AW_IX_LEAF_NONE=-1,AW_IX_LEAF_SHUT,AW_IX_LEAF_OPEN,AW_IX_LEAF_PART};
int AW_InteractLeaf(float amount,int dir);
#define AW_IX_LEAF_REACH 32.0f   /* an ordinary leaf's length: how far behind him an edge is looked for, at most */
unsigned long AW_InteractHash(const char *text);
/* The changes from BEFORE to NOW as bits, in the order they are told (AW_InteractMain): the scene (another scene, or
 * NOW->loaded: the same one loaded again), a window, the item, a mover, a hinged door, a message box, the rest window
 * (round 4: a bed's, AW_IX_SCREEN_REST; a window over the game, it ends the watch at once), a notice, a magic effect on
 * the player. Nothing while NOW is loading. */
enum {AW_IX_DOOR_USED=1,AW_IX_DIALOGUE=2,AW_IX_CONTAINER=4,AW_IX_BOOK=8,AW_IX_ITEM=16,AW_IX_LEVER=32,AW_IX_OPENED=64,
      AW_IX_CLOSED=128,AW_IX_MESSAGE=256,AW_IX_REST=512,AW_IX_NOTICE=1024,AW_IX_EFFECT=2048,AW_IX_OUTCOMES=12};
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the quiet changes, a notice and a magic effect on the player: told as the
 * outcome only when nothing else changed by the watch's end, never ending the watch nor starting its settling time, so a
 * window, a door's load or an item that comes after them is still the outcome; with another outcome they follow it
 * after "also", the notice with its text and the effect with its name */
#define AW_IX_QUIET (AW_IX_NOTICE|AW_IX_EFFECT)
unsigned AW_InteractChanges(const aw_ix_seen_t *before,const aw_ix_seen_t *now);
/* the first of BITS in that order (0 none) and its words ("dialogue opened", "door used", "lever moved", "notice",
 * "magic effect on the player", ...) */
unsigned AW_InteractMain(unsigned bits);
const char *AW_InteractOutcome(unsigned bit);
/* 1 when BITS hold a change that ends the watch (a window over the game: at once; another scene: once it has settled
 * AW_IX_SETTLE_SECONDS, aw_interact.c used_frame) */
int AW_InteractFinal(unsigned bits);
/* The effects of NOW that are new since BEFORE: no entry of BEFORE with the same effect, attribute or skill and source
 * whose seconds left are at least NOW's (the same spell cast again has its whole time again: new), each entry of BEFORE
 * standing for one of NOW only (DBG-INTERACT-SECOND-SAME-EFFECT-NOT-NEW-75: a second potion of the same kind is new).
 * Of several alike the new ones are those with the most time left. Their indexes in NOW->fx into WHICH, lowest first
 * (MAX at most; WHICH may be NULL); how many. */
int AW_InteractNewEffects(const aw_ix_seen_t *before,const aw_ix_seen_t *now,int *which,int max);
/* An effect's words for the done line: the record's NAME with the attribute or skill ARG it names in place of the
 * record's word for it, as the original's spell windows write it ("Fortify Attribute" and Speed: "Fortify Speed";
 * aw_spelllist_rules.c effect_name), "effect N" without a name; its magnitude in whole points when it has one, and
 * "for N s" (the seconds it has left) or "constant": "Fortify Speed 10 for 180 s". The length written. */
int AW_InteractEffectWords(int effect,const char *name,const char *arg,float magnitude,float left,char *out,int size);
/* A notice's text for the done line: at most AW_IX_NOTICE_TEXT characters of TEXT, its line breaks as spaces, cut
 * with "..." when longer. The length written. */
#define AW_IX_NOTICE_TEXT 160
int AW_InteractNoticeWords(const char *text,char *out,int size);
/* the watch: how long after the use a first change is waited for, and how long the other changes after it */
#define AW_IX_WATCH_SECONDS 4.0
#define AW_IX_SETTLE_SECONDS 0.75
/* INTERACT-DOOR-WINDOW-LONG-FRAME-74: the watch for a first change counts the game's time, not the clock's: each
 * frame at most AW_IX_FRAME_CAP of it (the host's own longest step, host.c Host_FilterTime). One long frame (a
 * script tick of seconds in the frame of the use, 4.3 s on a 64 MB replay) then never spends the watch before the
 * change the use starts, a door's load, can be seen. AW_InteractWatchStep: the part of a frame's clock time
 * SECONDS the watch counts. */
#define AW_IX_FRAME_CAP 0.1
double AW_InteractWatchStep(double seconds);

/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: a hinged door in the walk's way, met as a player meets one (aw_interact.c
 * door_next and the DOOR stage). A room's hinged door is a placement of its map with no entity, so the map's own trace
 * at a stall meets the world there ("the map"); the door module asks each door's own collision (aw_hinged_door.h
 * AW_HingedDoorInWay). AW_InteractDoorFirst: that door is what stopped the walk's box when the box meets it (DOOR_AT, a
 * fraction of the move) no later than the map's trace stops (TRACE_AT), within AW_IX_WAYDOOR_FIRST (the same collision
 * gives the same stop; a wall before the door stops the trace sooner).
 * AW_InteractDoorNext: what the walk does there, from the door's degrees open AMOUNT, its turn DIR (+1 opening, -1
 * closing, 0 still), PASSES (the player's use gets through its lock: not locked, or its key carried, god mode,
 * vanish), TRAPPED (an armed trap his use would spring) and the USES of the use key on it so far:
 *   USE      shut, part open or closing, and his use gets through and springs nothing: the crosshair on it, the use key
 *   WAIT     opening: watched till it stands open (the back key while it holds against him in its swing)
 *   PASS     open and still: nothing to open; the stall goes on as for anything else in the way (round it)
 *   TRIED    the use key on it AW_IX_WAYDOOR_USES times already: the same
 *   LOCKED   locked to him: the walk stops there, the door named with its lock
 *   TRAPPED  an armed trap: the walk stops there, named (a probe or its key disarms it; the walk never springs it)
 * The rule is OpenMW's for its actors (apps/openmw/mwmechanics/aipackage.cpp AiPackage::openDoors: an idle door on the
 * way to the next path point is activated when it has neither a trap nor a lock, or when the actor carries its key);
 * here by the player's own use key, and his god mode or vanish passes a lock as his use does. */
#define AW_IX_WAYDOOR_FIRST 0.02f
#define AW_IX_WAYDOOR_OPEN 89.5f        /* degrees: open (aw_hinged_door.h AW_HINGE_OPEN_DEGREES, 90, less a half) */
#define AW_IX_WAYDOOR_USES 3            /* uses of the key on one door at most (a trap or a script may take one) */
#define AW_IX_WAYDOOR_AIMS 12           /* crosshair positions tried on it (AW_InteractDoorAim) */
#define AW_IX_WAYDOOR_QUIET 0.75        /* seconds after a use with no turn: the use did not open it */
#define AW_IX_WAYDOOR_SECONDS 6.0       /* seconds after a use for it to stand open (its turn takes one) */
enum {AW_IX_WAYDOOR_USE,AW_IX_WAYDOOR_WAIT,AW_IX_WAYDOOR_PASS,AW_IX_WAYDOOR_TRIED,AW_IX_WAYDOOR_LOCKED,
      AW_IX_WAYDOOR_TRAPPED};
int AW_InteractDoorFirst(float door_at,float trace_at);
int AW_InteractDoorNext(float amount,int dir,int passes,int trapped,int uses);
/* The crosshair positions tried on it, from the way on (the walk's direction, level) outward: K's turn (degrees, + to
 * the left) and tilt (+ down); 0 past the last. */
int AW_InteractDoorAim(int k,float *turn,float *tilt);
/* OPENING-PLAYED-FROM-RESTART-75: a hinged door that is itself the target and has no box of its own for the aim (no
 * room placement, no drawn model measured: DOOR 1, MEASURED 0, HINGED 1, its row in the hinged doors' table): its placed
 * point is the foot of its hinge, and the view put on it looks at the floor by the hinge. The face then tries the
 * crosshair positions a door in the walk's way is tried at (AW_InteractDoorAim), from a level view toward that point,
 * before the focus is called another's: their count (AW_IX_WAYDOOR_AIMS), 0 for any other target (a person or
 * creature, an object, a load door with its use box, a hinged door with a box: their own aim points as before).
 * AW_InteractHingedAim: K's point to put the view on, from EYE toward PLACED, turned and tilted to crosshair position K,
 * at the flat distance to PLACED (at least AW_IX_HINGED_NEAR) into AT; 0 past the last (AT untouched). On v0.0.75-dev4
 * the face on the census office's hall door (chargen door hall, reference 172860, placed at local 65 64 47) looked 62
 * degrees down at its hinge's foot, the focus there was nothing and the use was refused, at
 * map census, Interior, cell "Seyda Neen, Census and Excise Office", local 57 47 64, facing NE 024, tilt 62;
 * the next walk met the same door in its way and the use key took it at the first of these positions, the view level. */
#define AW_IX_HINGED_NEAR 8.0f
int AW_InteractHingedTries(int door,int measured,int hinged);
int AW_InteractHingedAim(int k,const float eye[3],const float placed[3],float at[3]);
/* Its words, never "the map": "the hinged door NAME (reference R), POSE, LOCK[, trapped: SPELL]" (POSE: shut, open,
 * "N of 90 degrees open", "opening, N of 90 degrees open", "closing, ..."; LOCK: "not locked", "locked by the story",
 * "locked: lock L, its key KEY, carried" or "..., not carried", "locked: lock L, no key"). The length written. */
typedef struct {
    const char *name,*key,*trap;   /* its name, its key's id and its armed trap's spell ("" or NULL: none) */
    unsigned long reference;
    float amount;                  /* degrees open */
    int dir,locked,level,story_lock,key_carried;
} aw_ix_door_t;
int AW_InteractDoorWords(const aw_ix_door_t *d,char *out,int size);

/* ---- the find ladder (DBG-INTERACT-FIND-LADDER-75) ----
 * The maintainer, 2026-12-21, on dbg interact: once in range, say where the target is from the eye (above or below,
 * in reach, in view); try the ways a player has, in one bounded order; and end, when none of them gives the use key's
 * focus, in an UNREACHABLE line that names the target, its height from the eye, every way tried and the place, never a
 * silent pass. Before, the face's failure named only the focus and the aim points (aw_interact.c face_frame: "out of
 * reach", "blocked", "refused"); whether the view's tilt, a step back, a crouch or the orbit had been tried was in
 * earlier lines or nowhere. The outcome words stay as they were (tools/quest_ladder.py reads them); the UNREACHABLE line
 * comes just before the done line.
 * THE HEIGHT LINE, once a run, when the face first reads the focus. DZ: the aim point's height over the eye (below 0:
 * under it), level within AW_IX_LEVEL; DISTANCE from the eye (aw_interact.c reach_of) against the use key's REACH;
 * TILT_OK: the view to it within the player's own range (AW_IX_VIEW_UP up, AW_IX_VIEW_DOWN down); BLOCKER: what the line
 * from the eye to it meets SHORT_BY short of it (NULL or "": clear). "its aim point 41 above the eye, 60 from the eye,
 * within the use reach 72; in view (the view tilts to it within its range, the line from the eye is clear)". */
#define AW_IX_LEVEL 8.0f
int AW_InteractHeightWords(float dz,float distance,float reach,int tilt_ok,const char *blocker,float short_by,char *out,
                           int size);
/* 1 when PITCH (positive looks down) is within the player's own view range */
int AW_InteractTiltOk(float pitch);
/* THE LADDER, in its order, as one run tried it: the crosshair over its box (AIMS points, 1 its aim point alone; with
 * MEASURED 0 no box was measured: its placed point), a hinged door's positions (HINGES), the view's tilt (TILT_PAST 1:
 * from where the walk ended the view to it tilted past its range), the step back (BACKED 1 taken), the use key's focus
 * asked where the walk stopped short (STALL 1), the orbit (ORBIT: AW_IX_LADDER_*; RINGS, STANDS, POSITIONS, CROUCHED
 * when it ran; ORBIT_WHY its own words, "" none), the jump (JUMPS made, at most AW_IX_JUMP_TRIES; with none, JUMP_WHY
 * the AW_IX_JUMP_* verdict that held it and HEADROOM the room measured above the head; RISE the highest the feet rose,
 * FATIGUE_BEFORE and FATIGUE_AFTER the player's fatigue before the first and after the last, of FATIGUE_MAX), and before
 * it the half round of a person or a door (SIDE_WHY the AW_IX_SIDE_* verdict; when it ran the stands reached SIDE_RIGHT
 * and SIDE_LEFT and the crosshair positions tried there SIDE_POSITIONS; an object's has no words, the orbit has), and
 * last the player's own magic (MAGIC the policy, MAGICS each one's AW_IX_MG_*: AW_InteractMagicWords). "the
 * crosshair on 5 points over its box; the view tilted to it within its range; no step back needed; the orbit: 3 rings,
 * 36 stands, 324 crosshair positions, standing and crouched; the jump: 2 tries, the feet 38 up at most, fatigue 152 ->
 * 141 of 200, the focus never it; the player's own magic (active): Telekinesis does not run on him". The length
 * written. */
/* A person or creature (BEING: AW_AIMPOINT_PERSON or AW_AIMPOINT_CREATURE, 0 neither) has no points over a box: a person
 * the HEIGHTS of his body looked at (aw_aimpoint.h "the other heights"; HEIGHTS_OFF 1: dbg npcaim off, the one aim point
 * alone), a creature the middle of its drawn body. Before, both read "on its placed point (no box of it measured)". */
enum {AW_IX_LADDER_ORBIT_RAN,AW_IX_LADDER_ORBIT_BEING,AW_IX_LADDER_ORBIT_DOOR,AW_IX_LADDER_ORBIT_NOORBIT,
      AW_IX_LADDER_ORBIT_HELD,AW_IX_LADDER_ORBIT_BEGIN,AW_IX_LADDER_ORBITS};
typedef struct {
    int being,heights,heights_off;
    int aims,hinges,measured,tilt_past,backed,stall;
    int orbit,rings,stands,positions,crouched;
    const char *orbit_why;
    int jumps,jump_why;
    float headroom,rise,fatigue_before,fatigue_after,fatigue_max;
    int side_why,side_right,side_left,side_positions;
    const char *magic;const signed char *magics;   /* the policy's word; each effect's end */
} aw_ix_ladder_t;
/* room for the longest of these words (tests/aga_goto_test.c writes them all): a cut line would lose its last words,
 * the magic, and read as if it had not been looked for (880 since the magic's words, 704 before) */
#define AW_IX_LADDER_SIZE 880
int AW_InteractLadderWords(const aw_ix_ladder_t *l,char *out,int size);
/* THE JUMP (the maintainer's list, 2026-12-21, with the fatigue it costs told; the outside review's lead: its own
 * opt-in step with support, headroom and no-boost checks). dbg interact ... jump: when the face, its aim points, the
 * view's tilt, the step back and the orbit have not given the use key's focus on a target ABOVE the eye, the player's
 * own jump key at the stand, the view held on its aim point and the focus read every frame in the air; the use key
 * the moment the focus is it (its send check reads the focus again), else up to AW_IX_JUMP_TRIES jumps, each a line
 * with the rise and the fatigue before and after. A jump costs fatigue and trains Acrobatics, as a player's does: so
 * only when the word asks. Never a velocity of ours: the game's own jump rules make it.
 * The verdict, in this order: UNASKED (no word jump), SPENT (TRIES made), NOT_ABOVE (DZ, the aim point over the eye,
 * within AW_IX_LEVEL: a jump only lifts the eye), BOOSTED (superspeed, or the player not moved by his own walk: noclip,
 * a debug flight, an arrival's hold; a jump then is no player's), FOOTING (ON_GROUND 0: falling, swimming or flying),
 * CROUCHED (the sneak stance), CANNOT (VELOCITY, the game's jump now, 0: the load over its limit), ROOMLESS (HEADROOM,
 * the player's box's clear rise, under AW_IX_JUMP_ROOM), OK. */
#define AW_IX_JUMP_TRIES 2
#define AW_IX_JUMP_ROOM 16.0f       /* a box that cannot rise this far lifts the eye too little to be a try */
#define AW_IX_JUMP_PROBE 32.0f      /* how far up the room is measured */
#define AW_IX_JUMP_TAKEOFF 0.5      /* seconds the key may take to leave the ground */
#define AW_IX_JUMP_AIR 2.0          /* one jump's longest time in the air before it counts as landed */
enum {AW_IX_JUMP_OK,AW_IX_JUMP_UNASKED,AW_IX_JUMP_SPENT,AW_IX_JUMP_NOT_ABOVE,AW_IX_JUMP_BOOSTED,AW_IX_JUMP_FOOTING,
      AW_IX_JUMP_CROUCHED,AW_IX_JUMP_CANNOT,AW_IX_JUMP_ROOMLESS,AW_IX_JUMPS};
int AW_InteractJumpVerdict(int asked,int tries,float dz,int boosted,int on_ground,int crouched,float velocity,
                           float headroom);
/* why no jump was made, for the ladder's "no jump (...)" (ROOMLESS with HEADROOM's number; OK, a verdict never taken:
 * "not judged") */
int AW_InteractJumpWords(int verdict,float headroom,char *out,int size);
/* THE PLAYER'S OWN MAGIC (the end of the maintainer's list, 2026-12-21: Levitate, Feather, the jump scrolls and the
 * other spells that serve; DBG-INTERACT-FIND-LADDER-75): last of the ladder, where the walk finds no place on his level
 * in reach (aw_interact.c no_stand), and where it stalls short of it: what a player with the spell does. One effect at
 * a time, each at most once a run:
 *   Telekinesis  a target in plain sight past the use reach: from where he stands (nearer first when it is far away);
 *                never for a person or creature or an unlocked load door, which it does not reach (aw_activate.h)
 *   Levitate     a target above the eye, past the reach or behind an edge, or one past the reach that something keeps
 *                him from walking to (BLOCKED: a gap, a rail): the flight of dbg goto ... fly ("the
 *                flight") from where he stands, by his own effect; one that runs already serves with every policy
 *   Feather      with the word jump, when his load holds him on the ground: then the jump
 *   Jump         with the word jump, when his jumps were too low: AW_IX_JUMP_TRIES more, higher ones
 * What it may use is the word magic's (aw_ownmagic.h): active, the default, only what runs on him already; NAME only
 * the spells, items, scrolls and potions named; any whatever he has, a reserve kept. After it the face reads the use
 * key's focus again as ever: the magic is never by itself a use, and a run that needed it says so in its done line.
 * Why it is not in use by itself: it costs magicka, charges and carried things a later rung may need.
 * AW_InteractMagicNext: the effect to try now (AW_IX_MAGIC_*), AW_IX_MAGIC_NONE when none serves or each was TRIED (a
 * bit 1 << AW_IX_MAGIC_* each). DZ: the aim point over the eye; DISTANCE from it against the use REACH; CLEAR: nothing
 * in the line to it; JUMP_WHY: what held the last jump back (AW_IX_JUMP_*). */
enum {AW_IX_MAGIC_NONE,AW_IX_MAGIC_TELEKINESIS,AW_IX_MAGIC_LEVITATE,AW_IX_MAGIC_FEATHER,AW_IX_MAGIC_JUMP,AW_IX_MAGICS};
typedef struct {
    int being,open_way,clear,blocked,jump,jump_why;
    float dz,distance,reach;
    unsigned tried;
} aw_ix_magic_t;
int AW_InteractMagicNext(const aw_ix_magic_t *m);
int AW_InteractMagicEffect(int magic);       /* its magic effect's number (Telekinesis 59, Levitate 10 ...), -1 none */
const char *AW_InteractMagicName(int magic); /* "Telekinesis" ... */
/* the magnitude it takes: Telekinesis's feet for DISTANCE with the kind's OWN reach, whole feet up; 0 (any) for the
 * others */
float AW_InteractMagicNeed(int magic,float distance,float own);
/* how each one ended, for the ladder's words: NONE (it does not serve this target), UNASKED (the policy active and the
 * effect not on him), LACKING (nothing of it he may use, its line says why), FAILED (used, the effect never on him),
 * RAN (on him, the focus still never it), STOPPED (Levitate on him, its flight ended before the target). "; the player's
 * own magic (any): Telekinesis: nothing of it he may use, Levitate: ran, its flight stopped"; none serving: "; the
 * player's own magic: none of it serves here". STATE has AW_IX_MAGICS entries, NULL: none */
enum {AW_IX_MG_NONE,AW_IX_MG_UNASKED,AW_IX_MG_LACKING,AW_IX_MG_FAILED,AW_IX_MG_RAN,AW_IX_MG_STOPPED,AW_IX_MGS};
int AW_InteractMagicWords(const char *policy,const signed char *state,char *out,int size);
/* THE HALF ROUND (the maintainer's list: a strafe, a pivot; the outside review's cases: a person behind another, a door's
 * handle behind a guard). The orbit goes round objects only; a person or a door whose focus was not theirs from where
 * the face stood (someone or something in the line) was refused there. Now the player's own strafe keys round it, at the
 * distance the face stood at (the orbit's strafe, AW_InteractOrbitKeys, so the use reach does not change on the way), the
 * view held on it and the focus read as he goes: AW_IX_SIDE_STEPS stands, AW_IX_ORBIT_STEP degrees apart, to the right
 * of where the face stood, then as many to the left (a quarter round each way: behind a person or a door's frame there
 * is nothing more to see). At a stand the crosshair goes over a door as the face moves it; a person has the one aim
 * point. A side ends early where something blocks it; the use at the first place that gives the focus. The word noorbit
 * keeps the run at its one spot, as for the orbit.
 * The stand of step K (0 the first), in stands from where the face stood, right of it above 0: 1, 2, 3, then -1, -2, -3;
 * 0 after the last. */
#define AW_IX_SIDE_STEPS 3          /* stands a side */
#define AW_IX_SIDE_SECONDS 60.0     /* the half round at most; then it ends, said so */
#define AW_IX_SIDE_LEAST 8.0f       /* nearer than this on the level it is over or under him: no side of it to go to */
int AW_InteractSideStand(int k);
/* the step after K: the next, or with BLOCKED the first of the other side (past the last: no step) */
int AW_InteractSideNext(int k,int blocked);
/* whether it runs, in this order: ORBIT (BESIDE 0: an object, the orbit's), SPOT (the word noorbit), FAR (DISTANCE past
 * the use REACH: a step round it comes no nearer), OVER (FLAT, the level distance to it, under AW_IX_SIDE_LEAST), RUN */
enum {AW_IX_SIDE_ORBIT,AW_IX_SIDE_SPOT,AW_IX_SIDE_FAR,AW_IX_SIDE_OVER,AW_IX_SIDE_RUN,AW_IX_SIDES};
int AW_InteractSideVerdict(int beside,int noorbit,float distance,float reach,float flat);
/* one jump's line: try K of TRIES, the feet's RISE, the fatigue BEFORE -> AFTER of MAX, FOCUS what the focus was at its
 * top ("it" when it was the target), LEFT 1 when it never left the ground. "jump 1 of 2: the feet 38 up at the top,
 * fatigue 152 -> 147 of 200, the focus at the top: nothing". The length written. */
int AW_InteractJumpTryWords(int k,int tries,float rise,float before,float after,float max,const char *focus,int left,
                            char *out,int size);
/* THE SEND (the outside review's timing case, passed on by the maintainer 2026-12-21): the use key's command the face
 * puts in the command buffer runs at the next frame's start, after the server has moved the world; a person stepping in
 * front, a load, or the gym visit ending in between would have the key take something else, or nothing, in another
 * scene. So the use key's own handler (cl_input.c IN_AWUseDown) asks the run again at that instant: the scene the face
 * looked in (SAME_SCENE), the game's keys (GAME_KEYS: no window, console or load) and the focus (FOCUS_IS_IT). OK: the
 * key goes on; otherwise it is dropped and the run ends "refused", named by AW_InteractSendWords. */
enum {AW_IX_SEND_OK,AW_IX_SEND_SCENE,AW_IX_SEND_KEYS,AW_IX_SEND_FOCUS};
int AW_InteractSendVerdict(int same_scene,int game_keys,int focus_is_it);
const char *AW_InteractSendWords(int verdict);
/* THE PROOF (DBG-INTERACT-FIND-LADDER-75; the outside review's list, passed on by the maintainer 2026-12-21): three
 * things a run may have seen are never told as one another: READY, the use key's focus was the target; USED, the use
 * key's command went out with the focus on it; VERIFIED, the target's own expected result was seen. One line says
 * which, just before the done line of every dbg interact: "interact: proof: VERIFIED: fargoth (reference 119483): the
 * dialogue window is its own". The done line's outcome words stay (tools/quest_ladder.py reads them), and they name
 * only what changed: up to 349784d (v0.0.75-dev12 and this ladder's first slices) "dialogue opened" was told for any
 * dialogue window that came up in the use's watch, another person's own greeting of the player too, "container opened"
 * for any strip, "door used" for any load and "item taken" for a placement gone with nothing carried (read in the
 * source, aw_interact.c used_frame and look; none of them seen in a run).
 * WHOSE (aw_ix_seen_t): whose the window over the game is: NONE no dialogue, strip or reader; IT the target's; OTHER
 * another's, known; UNKNOWN not told by the window (a carried book, a speaker without a reference). BY_IT: the load
 * the watch saw was started by the target door (AW_InteractViaDoor of aw_scene.c's own record of the load).
 * VERIFIED per kind (AW_TPI_*), from the look BEFORE the use and the one that ended the watch:
 *   person, creature  the dialogue window, or the strip of its things (his pockets, his body), is its own
 *   container         the strip is its own (a plant picked and a container a script keeps shut open none: not verified)
 *   the gym's box     it opens no strip: its opens, its tokens and the tokens carried are each up by exactly one, in
 *                     the visit the use was made in. Two opens for one use, a token given and not carried, or another's
 *                     token counted in are not that (the outside review's cases: a second press, a stale success line)
 *   item, light       the reader has that very placement open; or taken: its placement gone AND the carried count up
 *   door              its leaf rests the other way now (a hinged door: AW_InteractLeaf, never part way); or the load
 *                     was its own (a load door)
 *   anything else     nothing: an activator has no result of its own to expect; the done line says what changed
 * AW_InteractProof: AW_IX_PROOF_VERIFIED or AW_IX_PROOF_USED for a use that went out, the reason in WHY (AW_IX_PROOF_TEXT
 * holds the longest); the run sets the other two itself. AW_InteractWrongWindow: 1 when a person's, creature's or
 * container's use ended with another's window and no proof: the run then ends "interrupted" (another's window came
 * between), never "dialogue opened" or "container opened" on its name. A door, an activator or an item whose script
 * makes someone speak is not that: its done line stays, not verified. */
enum {AW_IX_WHOSE_NONE,AW_IX_WHOSE_IT,AW_IX_WHOSE_OTHER,AW_IX_WHOSE_UNKNOWN};
enum {AW_IX_PROOF_NEVER,AW_IX_PROOF_READY,AW_IX_PROOF_USED,AW_IX_PROOF_VERIFIED,AW_IX_PROOFS};
#define AW_IX_PROOF_TEXT 160
int AW_InteractProof(int kind,const aw_ix_seen_t *before,const aw_ix_seen_t *now,char *why,int size);
int AW_InteractWrongWindow(int kind,const aw_ix_seen_t *before,const aw_ix_seen_t *now);
const char *AW_InteractProofWord(int proof);   /* "never READY", "READY, not used", "USED, not verified", "VERIFIED" */
/* 1 and *REFERENCE when VIA, the record of how a load started, is a load door's ("door 182002") */
int AW_InteractViaDoor(const char *via,unsigned long *reference);
/* 1 when ID is one of the four coin records beside gold_001 (gold_005, gold_010, gold_025, gold_100; A-Z folded) */
int AW_InteractCoins(const char *id);
/* LOOK (dbg focus and the batch condition "focus", shared with DBG-USE-WHEN-FOCUS-75): what the words ask for. WORDS
 * (the condition's text or the command's words joined): "ref N" (one exact placement, by its stable number) or a record
 * id (any of its copies). 1 and *REFERENCE (0 for a record id) with the id in ID (AW_IX_ID bytes); 0 for no words, a ref
 * with no number, or an id of AW_IX_ID characters or more. */
int AW_InteractFocusWords(const char *words,unsigned long *reference,char *id);

/* ---- aw_interact.c, the engine's half ---- */
void AW_InteractInit(void);
/* DBG-INTERACT-FIND-LADDER-75: a thing of the stats gym's own (its box) for dbg goto, dbg interact and the focus
 * condition. The box's reference lies above the masters' and its id is in no table of placements, so up to
 * v0.0.75-dev12 "dbg interact aw_gym_box" ended "not found", and only turns of the view by a session file aimed at it
 * (tests/sessions/trap_probe_gym_box.txt). aw_gym.c answers from the rows the gym gives the focus (own_rows), never from
 * a second list. Declared here, not in aw_gym.h: that header stays with the gym's own files (tests/test_stats_gym.py).
 * By REFERENCE, or by ID when it is 0. NONE: no thing of the gym's; AWAY: the gym's, and no visit is in play (its record
 * is kept on the way out too); HELD: there, and a station runs, whose keys, aim and counts a run beside it would mix
 * with its own; HERE: there and free. OUT's place is filled for HELD and HERE, its id also for AWAY. */
enum {AW_GYM_THING_NONE,AW_GYM_THING_AWAY,AW_GYM_THING_HELD,AW_GYM_THING_HERE};
typedef struct {unsigned long reference;char id[33];int at[3];} aw_gym_thing_t;   /* AT: this map's units */
int AW_GymThing(unsigned long reference,const char *id,aw_gym_thing_t *out);
/* the box now: how often it opened and how many tokens it gave this visit, the tokens carried, its lock (0 none) and
 * its trap (1 set). 1; 0 with no visit in play */
typedef struct {unsigned long opens,tokens;long carried;int lock,armed;} aw_gym_box_now_t;
int AW_GymBoxNow(aw_gym_box_now_t *out);
/* dbg watchpace (aw_watchpace.c, TOOLKIT-LIVE-TEST-VIEW-73): the run's clocks move on by SECONDS it waited for a turn */
void AW_InteractHold(double seconds);
/* LOOK for the batch condition "focus WORDS" (aw_exec_values.c; DBG-INTERACT-FIND-LADDER-75, DBG-USE-WHEN-FOCUS-75):
 * *VALUE 1 when the use key would take what WORDS name now (AW_InteractFocusWords: "ref N" that placement, else any copy
 * of the record id in the scene in play; a person or creature by its own record id), 0 when it would take something
 * else, nothing, or is held back (no keys, knocked down or out, paralysed, a script's DisablePlayerControls, the census
 * office's registration for anything but a person); SEEN what the focus is. 1 read; 0 not readable now (no player in a
 * world, no id table on the disk, or an id with more placements than are looked through, which is named by ref N): the
 * step names it, never counted as false. An id with no placement here is read, and false. */
int AW_InteractFocusIs(const char *words,double *value,char *seen,int size);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1, AW_InteractRangeWords): whether the player stands within the use
 * key's reach of placement REFERENCE, a WHAT ("bed", "book"), in this scene: the distance from the eye (eye_of) as the
 * use key's focus measures the thing (aw_inventory.c AW_PlacedEyeDistance: a named activator's box, a placed list
 * item's drawn model, a room placement's box; else the map's own placement box, aw_tpplaces.c AW_TpMapBox), against the
 * activation reach with the player's Telekinesis. 1 go on, 0 refused; WORDS the line's text either way. */
int AW_InteractUseRange(unsigned long reference,const char *what,char *words,int size);
/* PLAYTHROUGH-HEALTH-CHECK-REST-77: the walk attacked. A dbg goto or interact walk (a walk, a run, a route's point, a
 * waypoint file's point) in a stage that moves the player by his keys (the walk, the route, the outdoor walk, the door
 * in the way, the face, the orbit, the half round, the local route, the recovery: WALKING), its scene the run's
 * (SAME_SCENE), the player alive (ALIVE) with the keys in the game (KEYS): an actor that fights the player DISTANCE away
 * in the original's units, within the actors processing range (AW_IX_FIGHT_RANGE, as aw_combat.c AW_PlayerInCombat and
 * the rest window count it; equal is within), a pure water creature (PURE_WATER) only while the player is in the water
 * (IN_WATER), and not KEPT (left fighting the player after a fight back of this walk, so not fought again on it): 1,
 * the walk holds and the player fights back as dbg fightallhostiles once fights (aw_fight.h AW_FightBackStart: his own
 * keys, view and swings, autoheal's potions; the walk's keys let go). At the fight's end, with dbg autorest on, the walk
 * holds for its recovery (aw_fight.h AW_AutorestRecovery: the rest until healed, asked again while enemies near refuse
 * it) while that recovery is under way, AW_IX_REST_WAIT seconds at most; then the stage goes on from where he stands,
 * the walk's clocks moved on by the time held, and the step executor's held as the time passes (aw_menudelay.h
 * AW_ScriptHold), so no waitfor and no batch runs out during the hold. Each step one line: "attacked while ...", "the
 * fight back is over ...", "holds for dbg autorest's rest ...", "walk resumed ...", or the stop. Before (v0.0.77-dev4)
 * the walk walked on while he was hit.
 * NEVER ON HURT AFTER A RECOVERY THAT DID NOT HEAL (round 2, the review of ec750c5199): with dbg autorest on, a walk does
 * not travel on while the player's health is below its maximum after the recovery of a fight was refused (a cell
 * where the window offers only Wait, the water, the air), given up (enemies near past AW_AUTOREST_WAIT, the tries spent,
 * rests that restored no health) or did not come and pass in AW_IX_REST_WAIT: the walk ends failed with the reason,
 * no point or leg after it (AW_InteractNextLeg), resumed only after a recovery of the player's own (a potion, a spell, a
 * bed, dbg rest healed, or dbg autorest off). Healed is the live health against its current maximum, never the hours.
 * ROUND 3 (the review of 3a3bbe3544): (1) NO TRAVEL IS ASKED FOR BEFORE THE RULE IS: every way a run sets out (the walk
 * and its run key, the way over the map borders, the flight and the Levitate cast for it, the teleport and its command)
 * asks the rule first, as a leg after a point does (travels 1), so a run started hurt after such a recovery ends failed
 * with nothing sent; up to 3a3bbe3544 the run's first stage (its keys) was no travel, and the teleport's command, the
 * run key or the next leg went out before the rule saw a travelling stage. The use where he stands is no travel: the
 * face and its orbit and half round about a target in reach, the jump, his own magic, the use's watch (a bed, a shrine,
 * a healer used where he stands goes on). (2) A RECOVERY A WALK GAVE UP ON STAYS GIVEN UP: a walk that stopped because
 * the recovery did not come and pass in time (EXPIRED) or he was hurt again after it (HURT) marks it failed (aw_fight.h
 * AW_AutorestWalkFailed); every later walk then stops before it sets out (WHY FAILED), never held for it again with a new
 * wait, until he is healed, dbg autorest is turned off or a new fight brings a new recovery. Up to 3a3bbe3544 a walk
 * started again at once held anew for 360 s, and one after a HURT stop walked on hurt. (3) A FIGHTER THE WALK CANNOT
 * KEEP ENDS THE WALK: the kept list holds AW_IX_FIGHT_KEPT; one more still fighting him after a fight back (or one whose
 * fight back did not start) ends the walk failed with its reference (WHY KEPT), never fought again and again; up to
 * 3a3bbe3544 it was left out of the list and fought again at once, again and again. THE ONE DELIBERATE EXCEPTION to
 * "never on hurt": the fight back over, a fighter kept still fighting him (the recovery FIGHTING: no rest can be asked
 * with an enemy near) releases the walk hurt, so that he walks away from the fighter he cannot reach. Exactly (round 4,
 * the review of 0bb5cda68e): at the fight back's end every fighter still at him is kept (or the walk ends, KEPT), and a
 * REST hold releases on FIGHTING only while every fighter at him is a kept one (fighting_kept); any other fight on (one
 * the hold cannot fight back now: a window over the game, the run not walking, dbg fightallhostiles on's own) is held
 * for as a recovery under way, AW_IX_REST_WAIT at most, then EXPIRED when he is hurt.
 * ROUND 4 (the review of 0bb5cda68e): (1) A RECOVERY STILL PENDING IS WAITED FOR BEFORE ANY WAY IS SENT: a run started
 * (or a leg, a cast for a flight) while dbg autorest's recovery after a fight is still settling, due, asked or under
 * way, the player hurt or the fight new to this walk, sends nothing of its way: the walk holds for the rest as after a
 * fight back (aw_interact.c fb_defer, the run's KEYS stage kept), and once it settles the way is chosen afresh and asks
 * again: refused or given up, the run ends failed with nothing sent; healed, the way goes out once. The teleport and the
 * flight hold for it too. (2) HIS OWN LEVITATE IS A WAY OUT: asked before it is cast or drunk (aw_interact.c magic_try),
 * so no potion, scroll, charge or magicka is spent on a flight that may not set out. (3) A DOOR IS A WAY OUT: its use
 * (a load door moves him into another scene, a hinged one opens the way on) asks the rule first, like the walk; the
 * other uses where he stands go on (a bed, a shrine, a healer, an item: what a script of theirs does with him is the
 * game's and is not known before the use; every way after it asks again).
 * ROUND 5 (the review of d0b19ef832): A FIGHT ON IS FOUGHT BACK OR HELD FOR BEFORE ANY WAY IS SENT. A run starts with no
 * fighter kept, and its first stage (the keys) is no walking stage, so up to d0b19ef832 a fresh run typed while an
 * actor fought him (the recovery FIGHTING) set out at once, its teleport command included, hurt or not, the attacker
 * never seen by the hold. Every way about to set out now reads who fights him as a walking frame does (aw_interact.c
 * fb_set_out_view: an attacker not kept, and whether every fighter at him is a kept one): an attacker is fought back
 * first (START_FIGHT: aw_interact.c fb_fight_first, the KEYS stage kept), and once the fight back is over the way is
 * chosen afresh and asks again (the recovery after it held for: refused, the run ends failed; healed, the way goes out
 * once); a fight on with none to fight back now (the keys not in the game, a fight dbg autorest counts with no fighter
 * at him listed) is held for as the rest is (START_REST, AW_IX_REST_WAIT at most, then EXPIRED when he is hurt).
 * Every fighter at him kept, the way goes, the one exception above. A run of dbg fightallhostiles already going (typed,
 * another's) takes the foe: the walk holds for it and never ends it (aw_fight.h AW_FightBackStart, *OWNED 0). */
#define AW_IX_FIGHT_RANGE 7168.0f
#define AW_IX_FIGHT_KEPT 8        /* fighters kept (not fought again) on one walk at most; a route's points share them;
                                   * one more ends the walk (WHY KEPT) */
/* the kept fighters (a walk's: aw_interact.c fb.w.k): references, and one flag for all with no reference */
typedef struct {unsigned long kept[AW_IX_FIGHT_KEPT];int n,unnamed;} aw_ix_kept_t;
/* R is kept already (an unnamed one, 0: any unnamed kept) */
int AW_InteractFightKept(const aw_ix_kept_t *k,unsigned long r);
/* keep R: 1 kept now or already, 0 the list is full and R not in it (the walk ends, WHY KEPT) */
int AW_InteractFightKeep(aw_ix_kept_t *k,unsigned long r);
#define AW_IX_REST_WAIT 360.0     /* seconds a walk holds for dbg autorest's recovery to come and pass: past its own wait
                                   * for enemies near to go (aw_fight.h AW_AUTOREST_WAIT, 300 s), the rest's hours and the
                                   * level-up box after it; then, the player still hurt, the walk stops */
int AW_InteractFightBackDue(int walking,int same_scene,int alive,int keys,float distance,int pure_water,int in_water,
                            int kept);
/* THE HOLD'S DECISION, a frame at a time (pure; aw_interact.c fb_hold reads the game into the view and does what it
 * says). The hold: OFF the walk walks, FIGHT the fight back runs, REST the walk holds for the recovery. The recovery as
 * dbg autorest gives it (aw_fight.h AW_AUTOREST_RECOVERY_*, the same numbers): NONE (off, or no fight since it was on),
 * FIGHTING (a fight runs now), PENDING (its rest owed, asked, under way, or asked again once enemies near go), HEALED
 * (the last fight's recovery left his health at its maximum), BLOCKED (no rest will heal him: refused, given up). */
enum {AW_IX_FB_OFF,AW_IX_FB_FIGHT,AW_IX_FB_REST};
enum {AW_IX_RECOVERY_NONE,AW_IX_RECOVERY_FIGHTING,AW_IX_RECOVERY_PENDING,AW_IX_RECOVERY_HEALED,AW_IX_RECOVERY_BLOCKED};
typedef struct {
    int hold;            /* AW_IX_FB_*: the hold now */
    int dead;            /* the player is dead */
    int attacker;        /* a fighter to fight back now (AW_InteractFightBackDue; not asked while the fight back runs;
                          * round 5: read for a way about to set out too, whatever its stage) */
    int walking;         /* a walking stage of the run, its scene, the keys in the game: a rest hold may begin */
    int travels;         /* the run takes him away now, its scene, the keys: the walk, the route, the way over the map
                          * borders, the door in the way, the local route, the recovery, the flight and its plan, the
                          * teleport; or a way about to set out (asked before its key or command). Round 3: the face, its
                          * orbit and half round, the jump and his own magic are the use where he stands, no travel */
    int sets_out;        /* round 4: a way about to set out (aw_interact.c fb_set_out_view: a run, a leg, the teleport,
                          * a flight, his own Levitate): a recovery still pending is held for before it (START_REST),
                          * never after its key or command. A flight already in the air is not held (the rest is asked
                          * on the ground, as before) */
    int fight_running;   /* the fight back still goes on (aw_fight.h AW_FightBackRunning; read in FIGHT only) */
    int recovery;        /* AW_IX_RECOVERY_* now */
    int new_request;     /* the recovery is for a fight this walk has not held for yet */
    int injured;         /* live health below its current maximum */
    int failed;          /* a walk gave up on this recovery (aw_fight.h AW_AutorestFailed: EXPIRED or HURT), he is not
                          * healed since, no new fight */
    int fighting_kept;   /* REST and a way about to set out (rounds 4, 5): someone fights him and every fighter at him
                          * (within AW_IX_FIGHT_RANGE, a pure water one only while he is in the water: as dbg autorest
                          * counts a fight) is one the walk keeps; 0 when none is listed (dbg fightallhostiles on's own
                          * fight) */
    int box;             /* the level-up box a full rest opens is up (REST only): held for as a message box */
    double held;         /* seconds the REST hold has held so far (the walk's clocks stand still meanwhile) */
    double box_held;     /* seconds that box has been up (AW_IX_BOX_WAIT at most, then the walk ends so a script answers
                          * it: the walk is the step that runs) */
} aw_ix_fb_view_t;
/* What the frame does: WALK the walk's own frame goes on; START_FIGHT the fight back starts and the walk holds;
 * FIGHTING the fight's own keys and view move him, the walk leaves the move alone; START_REST the hold for the recovery
 * begins; HOLD it goes on; RELEASE the hold ends and the walk goes on from where he stands; STOP the walk ends failed
 * (*WHY), never walked on and no point or leg after it. Only WALK and FIGHTING leave the move as it is
 * (AW_InteractFightBackMoves); every other frame no key of the walk moves him. */
enum {AW_IX_FB_WALK,AW_IX_FB_START_FIGHT,AW_IX_FB_FIGHTING,AW_IX_FB_START_REST,AW_IX_FB_HOLD,AW_IX_FB_RELEASE,
      AW_IX_FB_STOP};
/* why a STOP: DIED he died in the fight back or the hold; BLOCKED the recovery cannot heal him (refused, given up)
 * and he is hurt; EXPIRED the recovery did not come and pass in AW_IX_REST_WAIT and he is hurt; HURT his health is below
 * its maximum after a recovery that had healed him; BOX the level-up box after the rest stayed up AW_IX_BOX_WAIT;
 * FAILED (round 3) a walk gave up on this recovery before (EXPIRED or HURT) and he is still hurt: the walk does not set
 * out (a use where he stands goes on); KEPT (round 3, aw_interact.c, never the rule's) one more fighter still at him
 * than the walk keeps */
enum {AW_IX_FB_WHY_NONE,AW_IX_FB_WHY_DIED,AW_IX_FB_WHY_BLOCKED,AW_IX_FB_WHY_EXPIRED,AW_IX_FB_WHY_HURT,
      AW_IX_FB_WHY_BOX,AW_IX_FB_WHY_FAILED,AW_IX_FB_WHY_KEPT};
int AW_InteractFightBackStep(const aw_ix_fb_view_t *v,int *why);
int AW_InteractFightBackMoves(int act);
/* the point or the leg after this run's: walked to only when the run REACHED its point (OUTCOME its done word, "reached")
 * and a point (POINT of the route's POINTS, 0 no route) or a leg of the waypoint file (MORE) follows; a failed run,
 * a STOP above included, ends the walk there */
int AW_InteractNextLeg(int points,int point,int more,const char *outcome);
/* (aw_interact.c, engine only) 1 while the running walk holds for its fight back or a rest: dbg stucktest's auto watch
 * leaves those frames alone (the fight's keys press against a foe, no stuck walk); AW_InteractRestMay: 1 when no walk
 * runs or the running one holds for a rest, the only time dbg autorest asks for one during a walk (a walk that ended
 * failed after a blocked recovery is no walk: the rest may be asked) */
int AW_InteractFightBack(void);
int AW_InteractRestMay(void);
/* (engine only) 1 while the running walk holds for its fight back and keeps this fighter (fought back once, still
 * fighting him: not fought again on this walk): the fight it started for another one takes no kept fighter on either
 * (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78: with one kept below a landing, a second attacker's fight went for the kept
 * one first again) */
int AW_InteractFightKeeps(unsigned long reference);

#endif
