/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_landing.h: dbg landing, the landing check (LANDING-SANITY-75), a development diagnostic, off by default. In
 * Morrowind a player can land anywhere: a roof, a rock, the water, another floor. So an unusual landing is a WARNING
 * with its evidence, never a failure: the run goes on, and nothing here moves the player, snaps him to a floor or
 * teleports him. What it judges: the body's state (aw_pathfind.h AW_BodyStateOf, the same query the walker's credit
 * reads) once the body has settled after a change: a load (a door, travel, a teleport, a script's Position or
 * PositionCell, Mark and Recall, Divine and Almsivi Intervention, a saved game, a region crossing), a jump or a fall,
 * going under to swimming depth or coming up from it, Levitate ending, Water Walking ending. A body still held by a
 * load or an arrival (TRANSITION), in the air or outside the loaded collision is waited for, never judged on the spot;
 * a body not moved by the walk (noclip, dbg vanish, the debug flight) is not judged at all. A WARNING only for: his box
 * inside a solid (STARTSOLID, ALLSOLID), fallen through (EMBEDDED), outside the loaded collision (UNLOADED), not
 * settled within the time limit (still in the air, still held), or, after a load, the arrival it asked for missed. An
 * ordinary jump, fall or swim gives no line, only a count.
 * Why: the walker's arrival rule (GOTO-POINT-COUNTED-WHILE-BLOCKED-75) asks "is he where the point is, standing as the
 * point expects?" for its own points only. The maintainer decided on 2026-12-21 (v0.0.75-dev11) that an unusual landing
 * anywhere else in play is a warning with its place, never an automatic failure; this is that warning, play-wide.
 * The rules here are pure (tests/aga_landing_test.c); the engine side is aw_landing.c, the arrival record
 * aw_scene.c. */
#ifndef AW_LANDING_H
#define AW_LANDING_H

/* what began a check */
enum {AW_LAND_NONE,AW_LAND_LOAD,AW_LAND_AIR,AW_LAND_SWIM_IN,AW_LAND_SWIM_OUT,AW_LAND_LEVITATE_END,
      AW_LAND_WATERWALK_END,AW_LAND_EVENTS};
/* what a load asked for (aw_scene.c records it at the spawn):
 *   NONE: a saved game, a start, a typed map (the save sets his place after the spawn: no point to compare);
 *   MARKER: a door, travel, a room's point (PositionCell, Recall or an Intervention into a room): the marker, an
 *     origin, taken by the standing-spot search (8 units above it to 88 below: aw_scene.c standing_try, WET_REACH);
 *   XY: a teleport without a height (the highest floor at x y);
 *   HEIGHT: a teleport with a height (dbg tp X Y Z, a script's Position, Recall or an Intervention outdoors): the first
 *     floor at or below it, a feet height (aw_scene.c AW_MapPlaceBelow, arrival_hold_begin);
 *   EXACT: a region crossing or a camera mark: the very place he had (a crossing in mid-jump goes on falling) */
enum {AW_LAND_ASKED_NONE,AW_LAND_ASKED_MARKER,AW_LAND_ASKED_XY,AW_LAND_ASKED_HEIGHT,AW_LAND_ASKED_EXACT};
/* the verdicts: GOING while it waits; OK; SKIPPED (not moved by the walk); the warnings */
enum {AW_LAND_GOING,AW_LAND_OK,AW_LAND_SKIPPED,AW_LAND_STARTSOLID,AW_LAND_ALLSOLID,AW_LAND_EMBEDDED,
      AW_LAND_UNLOADED,AW_LAND_IN_AIR,AW_LAND_HELD,AW_LAND_MISSED,AW_LAND_VERDICTS};
/* how a load's arrival was missed */
enum {AW_LAND_MISS_NONE,AW_LAND_MISS_FLAT,AW_LAND_MISS_ABOVE,AW_LAND_MISS_BELOW,AW_LAND_MISS_FELL};

#define AW_LAND_SETTLE_SECONDS 0.5   /* held by something that long in a row: settled */
#define AW_LAND_LIMIT_SECONDS 12.0   /* not settled by then: judged as it is (the arrival hold lets go after 8 s) */
#define AW_LAND_FRAME_MAX 0.25       /* one frame counts that long at most (a load's or a hitch's long frame) */
#define AW_LAND_ACROSS 48.0f         /* placed farther than this across from the asked point: the scene's own
                                      * "placed ... instead" line (aw_scene.c AW_SceneSpawn) */
#define AW_LAND_MARKER_RISE 32.0f    /* a marker's search stands him at most 8 units above it: 32 is well past it */
#define AW_LAND_MARKER_DROP 96.0f    /* ... and at most 88 below it (WET_REACH): 96 is past it */
#define AW_LAND_HEIGHT_DROP 64.0f    /* a height asked: feet further below it are the arrival hold's case (64) */
#define AW_LAND_HEIGHT_RISE 32.0f    /* the first floor at or below the height: feet above it only by a fallback */
#define AW_LAND_FELL 64.0f           /* placed on a floor, then settled further below that floor than this */

/* the body as one frame saw it (aw_landing.c fills it from an untraced AW_BodyStateOf) */
typedef struct {
    int valid;                /* 0: no frame seen yet (the first frame only looks) */
    int state;                /* aw_pathfind.h AW_BODY_ */
    int swim;                 /* waterlevel 2 or more (the walk swims) */
    int levitating;           /* the move's own flight test */
    int water_walk;           /* a Water Walking magnitude over 0 */
    unsigned long arrivals;   /* aw_scene.c's count of spawns: a load arrived when it moved */
} aw_land_seen_t;
/* the change from LAST to NOW, AW_LAND_ (NONE: none). One a frame, in this order: a load; Levitate ending; Water
 * Walking ending; going under or coming up; leaving the ground (a jump or a fall) from standing, a slope, wading or
 * the water's surface (from a flight that ended or the water that is the change above; from a load's hold it is the
 * load's) */
int AW_LandingEvent(const aw_land_seen_t *last,const aw_land_seen_t *now);
/* 1 when a change INCOMING takes the place of the check PENDING under way: a load's check keeps going through the
 * body's own changes after it (they are the same landing, and the load's arrival is judged with it); a newer load
 * takes its place; any change takes the place of a body's own check (the newest landing is the one to judge) */
int AW_LandingReplaces(int pending,int incoming);

typedef struct {
    int on,event;
    double waited;            /* game seconds since it began (frames capped) */
    double settled;           /* game seconds held by something, in a row */
    int timed;                /* judged at the limit, not settled */
} aw_land_check_t;
void AW_LandingBegin(aw_land_check_t *c,int event);
/* a frame of a check: STATE the body's untraced state, D the frame's game seconds. 0 going on; 1 judge it now (settled
 * AW_LAND_SETTLE_SECONDS in a row, or AW_LAND_LIMIT_SECONDS passed: c->timed); -1 dropped (not moved by the walk).
 * Waited for, never settled: TRANSITION (a load's or an arrival's hold), AIRBORNE, UNLOADED (the ring still loading);
 * settled: standing, a slope, wading, swimming, the water's surface, Levitate (and a traced invalid state) */
int AW_LandingSettle(aw_land_check_t *c,int state,double d);
/* the verdict from the TRACED state at the judgement and the arrival's MISS (AW_LAND_MISS_; NONE for a body's own
 * change): inside a solid, fallen through and outside the loaded collision first (a worse finding than a missed point),
 * then still in the air or still held (only at the limit: AW_LandingSettle never judges those earlier), then the
 * miss */
int AW_LandingVerdict(int state,int miss);
/* 1 for the verdicts that print a WARNING line */
int AW_LandingWarns(int verdict);
/* a load's arrival missed: KIND (AW_LAND_ASKED_), ASKED as the load asked it (map units; HEIGHT: a feet height), PLACED
 * his origin as the spawn set it (before a being arrival's step beside its being), SETTLED his origin at the judgement,
 * FEET the box's bottom under the origin (mins[2], negative). AW_LAND_MISS_ and *BY the units past it:
 *   FLAT: placed more than AW_LAND_ACROSS across from the asked point (MARKER, XY, HEIGHT: the scene's spawn or
 *     another fallback);
 *   ABOVE: placed above it by more than AW_LAND_MARKER_RISE (MARKER, origins) or AW_LAND_HEIGHT_RISE (HEIGHT, feet);
 *   BELOW: settled below it by more than AW_LAND_MARKER_DROP (MARKER) or AW_LAND_HEIGHT_DROP (HEIGHT, feet);
 *   FELL: settled more than AW_LAND_FELL below where he was placed (MARKER, XY: placed on a floor, then fell).
 * Exactly the line is no miss. NONE and EXACT never miss. */
int AW_LandingMiss(int kind,const float asked[3],const float placed[3],const float settled[3],float feet,float *by);
double AW_LandingFrame(double d);   /* a frame's seconds as counted: 0 for none, negative or not a number, the cap */
const char *AW_LandingEventName(int event);     /* "a jump or a fall", ... */
const char *AW_LandingVerdictName(int verdict); /* "OK", "STARTSOLID", ... */
const char *AW_LandingVerdictWords(int verdict);/* what it means, for the WARNING line */
const char *AW_LandingAskedName(int kind);      /* "marker", "x y", "height", "exact", "none" */
const char *AW_LandingMissWords(int miss);      /* "placed across from it", ... */

/* the engine side: aw_landing.c (dbg landing's command; its frame hook set while on) and aw_scene.c (the hook's call
 * each frame, and each spawn's arrival recorded while on: the count so far and the last one, any pointer NULL) */
void AW_LandingInit(void);
extern void (*aw_landing_tick)(void);
unsigned long AW_SceneArrival(int *kind,float asked[3],float placed[3],char *via,int size);

#endif
