/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ambient behaviour: the residents' Wander packages (aw_ambient.c, docs/NPC_PATHFINDING.md; NPC-WANDER-NOT-EXECUTED-35).
 *
 * The builder compiles every placed actor's Wander package and its cell's path grid routes (tools/ambient_lut.py,
 * id1/npc-ambient.lut, AWAM1); the engine runs a tiny state machine per actor that is near the player and never
 * searches: idle (an Idle2..Idle9 group of the shared animation table, picked by the original's chances), walk a
 * precompiled route to a destination, idle again. The rules are the original's as OpenMW 0.51 implements them
 * (apps/openmw/mwmechanics/aiwander.cpp); our own code. Default ON since v0.0.57 ("chim actors ambient off" keeps every actor standing, not saved).
 *
 * The pure part (no engine state, host-tested by tests/aga_ambient_test.c with AW_AMBIENT_HOST_TEST) reads the
 * table and makes every decision from integers; the engine part moves and animates.
 */
#ifndef AW_AMBIENT_H
#define AW_AMBIENT_H

#define AW_AMBIENT_HEADER	32
#define AW_AMBIENT_ROW		28
#define AW_AMBIENT_POINT	8
#define AW_AMBIENT_PROFILE	16
#define AW_AMBIENT_NONE		255
#define AW_AMBIENT_MAX_DEST	128	/* destinations per actor (the builder keeps 64 grid points + the extras) */
/* point kinds */
#define AW_AMBIENT_GRID		0
#define AW_AMBIENT_HOME		1
#define AW_AMBIENT_PARTWAY	2
/* row flags */
#define AW_AMBIENT_REPEAT	1
#define AW_AMBIENT_CREATURE	2
#define AW_AMBIENT_FLYER	4
#define AW_AMBIENT_SWIMMER	8
#define AW_AMBIENT_LEVELLED	16
#define AW_AMBIENT_ROUTES	32	/* ACTOR-PACKAGES-NOT-HELD-66: routes only (its record's first package is no Wander:
					   its list, npc-packages.lut, says what it does; the routes serve its Travels) */
/* Levelled creatures (v0.0.57, ACTORS-ALIVE-56): a levelled reference's routes are the row (reference,
 * AW_AMBIENT_LEVELLED_HASH), compiled at the largest Wander distance its list can give; the picked creature's package
 * is the row (AW_AMBIENT_LEVELLED_REF, its id hash). Both keys are reserved by the builder (tools/ambient_lut.py). */
#define AW_AMBIENT_LEVELLED_HASH	0ul
#define AW_AMBIENT_LEVELLED_REF		0ul
/* Rows per block of the engine's row index: only the first key of every block stays in memory (8 bytes per block);
 * a lookup reads one block (AW_AMBIENT_BLOCK x AW_AMBIENT_ROW bytes) from the file. */
#define AW_AMBIENT_BLOCK	32

typedef struct {
	unsigned long	ref, hash;
	unsigned short	distance, duration;	/* original units; game hours */
	unsigned char	hour, flags, points, destinations;
	unsigned long	first_point, first_hop;
	unsigned short	profile;
} aw_ambient_row_t;

/* The resident part: header and rows (from the start of the file) and the idle profiles (its end). The points and
 * hops of one actor are read from the file when it starts its package (AW_AmbientBlobAt). */
typedef struct {
	const unsigned char	*rows_data;		/* rows x AW_AMBIENT_ROW */
	const unsigned char	*profile_data;	/* profiles x AW_AMBIENT_PROFILE */
	long	rows, points, hop_bytes, profiles;
	unsigned	multiplier;					/* fIdleChanceMultiplier x 65535 */
	long	points_at, hops_at, profiles_at;	/* file offsets */
} aw_ambient_table_t;

/* Bytes of the header and rows (the first resident part), or -1 when HEAD (AW_AMBIENT_HEADER bytes) is not AWAM1
 * or does not fit FILE_SIZE. */
long AW_AmbientRowsSize (const unsigned char *head, long file_size);
/* 1 and *t filled when ROWS (AW_AmbientRowsSize bytes) and PROFILES (the file's last profiles x 16 bytes) are a
 * valid table of a file of FILE_SIZE bytes: every row's points and hops inside the file, every profile index
 * inside, rows sorted. */
int AW_AmbientOpen (aw_ambient_table_t *t, const unsigned char *rows, long rows_size, const unsigned char *profiles,
	long file_size);
/* The counts and file offsets of HEAD (AW_AMBIENT_HEADER bytes) into *t (no rows, no profiles): 1 when they fit
 * FILE_SIZE exactly. */
int AW_AmbientHeader (aw_ambient_table_t *t, const unsigned char *head, long file_size);
/* 1 when row R fits table T (points, hops, profile inside) and comes after PREV (NULL for the first row). */
int AW_AmbientRowValid (const aw_ambient_table_t *t, const aw_ambient_row_t *r, const aw_ambient_row_t *prev);
/* A levelled reference's routes row ROUTES takes the picked creature's PACKAGE row (distance at most the routes',
 * duration, hour, flags with AW_AMBIENT_LEVELLED, idle profile). */
void AW_AmbientLevelled (aw_ambient_row_t *routes, const aw_ambient_row_t *package);
long AW_AmbientProfilesSize (const aw_ambient_table_t *t);
/* 1 when REF is a reference made in play that takes its record's package row (AW_AMBIENT_LEVELLED_REF, its id hash):
 * a script's placement or a debug spawn, never a summoned creature (SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69). */
int AW_AmbientMadeInPlay (unsigned long ref);
/* FNV-1a 32 of the lower-case id (tools/ambient_lut.py fnv). */
unsigned long AW_AmbientHash (const char *id);
/* The row of a placement (reference number and id hash), or -1. */
long AW_AmbientFind (const aw_ambient_table_t *t, unsigned long ref, unsigned long hash);
void AW_AmbientRow (const aw_ambient_table_t *t, long index, aw_ambient_row_t *out);
/* The file offsets and byte counts of a row's points and of its hops (two reads: they are not adjacent). */
void AW_AmbientBlobAt (const aw_ambient_table_t *t, const aw_ambient_row_t *r, long *points_at, long *points_bytes,
	long *hops_at, long *hops_bytes);
void AW_AmbientProfile (const aw_ambient_table_t *t, int index, unsigned short cdf[8]);

/* The idle roll (aiwander.cpp getRandomIdle) as a cumulative table: chances[8] (Idle2..Idle9, 0..100, larger
 * clamped), multiplier x 65535 (fIdleChanceMultiplier); exact at 1 % steps, the builder's rule (ambient_lut.py
 * idle_profile). For a script's AIWander. */
void AW_AmbientIdleProfile (const unsigned char chances[8], unsigned multiplier, unsigned short cdf[8]);
/* The idle a roll (0..65535) picks: 2..9, or 0 for none. */
int AW_AmbientPickIdle (const unsigned short cdf[8], unsigned roll);
/* 1 when an offset (engine units) is within DISTANCE (original units): 16 (x^2 + y^2 + z^2) <= distance^2. */
int AW_AmbientWithin (int x, int y, int z, unsigned distance);

/* One actor's compiled package (pure decisions). blob: points (AW_AMBIENT_POINT each) then the hop bytes
 * (points x destinations), as read from the file. */
typedef struct {
	const unsigned char	*blob;
	unsigned char	points, destinations;
	unsigned short	distance, record_distance;
	unsigned char	allowed[AW_AMBIENT_MAX_DEST / 8];	/* bit per destination */
	unsigned char	count;		/* allowed destinations */
	unsigned char	manual;		/* no destination: walk now and then to a random spot near the start */
	unsigned char	cur;		/* the destination the actor stands at (OpenMW mCurrentPosition) */
} aw_ambient_pkg_t;
void AW_AmbientPoint (const aw_ambient_pkg_t *p, int index, int xyz[3], int *kind);
/* The allowed destinations for DISTANCE (aiwander.cpp fillAllowedPositions): grid points within it; with exactly
 * one, also the starting position and (only at the record's own distance) the part-way points; with none, the
 * package wanders manually (distance > 0) or stands. cur = the allowed destination closest to the start. */
void AW_AmbientAllow (aw_ambient_pkg_t *p, unsigned distance);
/* AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: the same for a wander centred at the offset X Y Z (engine units from the start:
 * where the actor stood when its package started, OpenMW aiwander.cpp mInitialActorPosition): the grid points within
 * DISTANCE of it; the start and the part-way points only for a centre at the start (offset 0, AW_AmbientAllow); cur the
 * allowed destination nearest the centre. Fewer than two: the package wanders near its centre by hand. */
void AW_AmbientAllowAt (aw_ambient_pkg_t *p, unsigned distance, int x, int y, int z);
/* An allowed destination other than cur, picked uniformly by ROLL (setPathToAnAllowedPosition), or -1 when there is none
 * (cur itself may have been dropped by AW_AmbientTrimRoute: then every allowed destination can come up). */
int AW_AmbientPickDestination (const aw_ambient_pkg_t *p, unsigned roll);
/* WANDER-DOOR-RULE-66, the doors (rules from OpenMW 0.51 apps/openmw/mwmechanics/obstacle.cpp getNearbyDoor and
 * aiwander.cpp; our own code):
 *   AW_AmbientForward   the unit direction (x y) an actor faces from the sine and cosine of its Quake yaw (the engine
 *                       takes them from Q_SinCosDeg): a converted character faces its local +Y, yaw + 90 degrees
 *                       (OpenMW: the attitude times (0, 1, 0)).
 *   AW_AmbientDoorAhead 1 when a door at DOOR (x y) lies within DISTANCE (inclusive) of an actor at AT facing FORWARD
 *                       and no more than 60 degrees off it; heights left out (the original flattens both points), a
 *                       door on the actor's own spot is not ahead. Engine units in and out.
 *   AW_AmbientIdleCheck 1 when the idle check (every 1.5 s of an idle, onIdleStatePerFrameActions: a door ahead within
 *                       1.6 x the activation distance, or no allowed destination near) can send the actor on: it has a
 *                       wander distance (OpenMW isStationary) and routes (a package that wanders near its start only
 *                       goes back to its roll in OpenMW).
 *   AW_AmbientTrimRoute a walker stuck by a door (evadeObstacles, trimAllowedPositions, mTrimCurrentPosition): the
 *                       allowed destinations its route passes after the waypoint AT (a local point) and before GOAL
 *                       are dropped, then GOAL too while at least three others stay; with fewer than two left the
 *                       package wanders near its start (manual). The number dropped. */
void AW_AmbientForward (float sin_yaw, float cos_yaw, float forward[2]);
int AW_AmbientDoorAhead (const float at[2], const float forward[2], const float door[2], float distance);
int AW_AmbientIdleCheck (const aw_ambient_pkg_t *p);
int AW_AmbientTrimRoute (aw_ambient_pkg_t *p, int at, int goal);
/* The next local point from local point FROM toward destination GOAL, or -1 (no route). */
int AW_AmbientHop (const aw_ambient_pkg_t *p, int from, int goal);
/* AITravel (v0.0.57; OpenMW aitravel.cpp): 1 when an offset (engine units) is within the travel's maximum range
 * (7168 original units, isWithinMaxRange); the route ends for a travel from offset F to target offset T (offsets from
 * the start): returns the local point nearest F (-1 none) and *GOAL the destination nearest T (-1 none). */
int AW_AmbientTravelInRange (int dx, int dy, int dz);
int AW_AmbientTravelPlan (const aw_ambient_pkg_t *p, int fx, int fy, int fz, int tx, int ty, int tz, int *goal);
/* The local point nearest an offset from the start (an actor put off its route, after a fight), or -1. */
int AW_AmbientNearest (const aw_ambient_pkg_t *p, int x, int y, int z);
/* WANDER-DOOR-AFTER-LOAD-67 (rules from OpenMW 0.51 aiwander.cpp: the package keeps mInitialActorPosition in the save,
 * writeState / the AiSequence::AiWander constructor, and getAllowedNodes ends in setCurrentPositionToClosestAllowedPosition;
 * our own code):
 *   AW_AmbientHomeOf   the origin a package's compiled routes are added to (they are offsets from the reference's
 *                      position, tools/ambient_lut.py): PLACED, where the actor's placement put it, when it is known
 *                      and the package has routes; else ORIGIN, where it stands (a script's package without routes
 *                      wanders near the spot it starts on, as OpenMW's initial position). An actor a saved game or a
 *                      left place's row put elsewhere keeps its routes where the game data has them.
 *   AW_AmbientCurrent  cur = the allowed destination nearest the offset X Y Z (engine units from the start: where the
 *                      actor stands); unchanged when none is allowed. At offset 0 it is AW_AmbientAllow's own choice. */
void AW_AmbientHomeOf (const float origin[3], const float *placed, int routes, float home[3]);
void AW_AmbientCurrent (aw_ambient_pkg_t *p, int x, int y, int z);
/* AIFollowCell (v0.0.62; OpenMW 0.51 aifollow.cpp execute): 1 when a follow whose final point lies DIST2 (squared engine
 * units) from the actor is done by its position at follow distance FD. PLACE 0: no cell named, done near the point
 * anywhere (AmiWind's AIFollow before v0.0.62, kept); > 0: only in that room (ROOM the loaded room's stable number, 0
 * outdoors); -1: never (OpenMW: a cell named that is no interior). */
int AW_AmbientFollowDone (long place, long room, float dist2, float fd);
/* AIEscort / AIEscortCell (v0.0.62; OpenMW 0.51 aiescort.cpp execute), one decision: AW_ESCORT_WAIT the actor stands
 * (the target too far, or not in the package's place), AW_ESCORT_WALK it walks on to the destination, AW_ESCORT_DONE
 * it arrived. TARGET2 / DEST2: squared distances (engine units) to the escorted target and to the destination; HULL the
 * actor's largest half extent; PLACE and ROOM as AW_AmbientFollowDone (-1: outdoors only); *MAX the keep-up distance,
 * kept between calls (0 at the start: 450 original units, then the half extent + 450 while near, + 250 once too far). */
enum {AW_ESCORT_WAIT, AW_ESCORT_WALK, AW_ESCORT_DONE};
int AW_AmbientEscortStep (long place, long room, float target2, float dest2, float hull, float *max);
/* CHIM-COLLISION-WALKS-67 (AMBIENT-WALK-STUCK-COLLISION-54), a walker on the ground where the collision may not hold
 * its ground. The original runs every actor within the processing range on its cell's collision: OpenMW 0.51 keeps the
 * 3 x 3 cells around the player's in the physics (components/misc/constants.hpp CellGridRadius 1; mwworld/scene.cpp
 * loads each active cell's height field and objects) and processes actors within 7168 units of the player
 * (mwmechanics/actors.cpp, "actors processing range"; aipackage.cpp stops a mover only next to an inactive cell, which
 * that range never reaches: a cell is 8192 units). AmiWind's CHIM frame world holds the ground only around the player
 * (the grafted chunks, about 450 engine units = 1,800 original units in the 32 MB towns), so a resident farther out
 * found nothing under its step and stood (the v0.0.69-dev5 Seyda Neen census: every one of the five standing movers).
 *   AW_AmbientGroundMove  how it moves this think: AW_AMBIENT_MOVE_STEP (the collision step: the ground under it and
 *                         under its step is held, or ON 0, the method before), AW_AMBIENT_MOVE_ROUTE (it walks its
 *                         compiled route without collision: the route's points are the original's path grid, which the
 *                         original walks on its own collision), AW_AMBIENT_MOVE_WAIT (no ground held and no route: a
 *                         walk to a random spot, a travel's or follow's straight leg, waits, as no obstacle can be seen).
 *   AW_AmbientRouteHeight the height a route walker goes to on the way to a waypoint at TARGET_Z, from Z, by STEP of the
 *                         LEN units (in the plane) left: evenly over the distance left; TARGET_Z at the end. */
enum {AW_AMBIENT_MOVE_STEP, AW_AMBIENT_MOVE_ROUTE, AW_AMBIENT_MOVE_WAIT};
int AW_AmbientGroundMove (int ground_here, int ground_there, int route, int on);
float AW_AmbientRouteHeight (float z, float target_z, float step, float len);
/* GUARD-STUCK-FACING-WALL-70, where a walk starts and when a walker is stuck (rules from OpenMW 0.51
 * apps/openmw/mwmechanics/aiwander.cpp setPathToAnAllowedPosition, pathfinding.cpp buildPathByPathgridImpl and
 * obstacle.cpp ObstacleCheck::update; our own code):
 *   AW_AmbientRouteStart  the first waypoint of a walk to destination GOAL for an actor standing at the offset X Y Z
 *                         (engine units from the start): the grid point nearest it (Misc::getClosestPoint, the first
 *                         of equals), or GOAL itself when GOAL is that point, or when GOAL is no grid point (the start,
 *                         a part-way point) and lies nearer than it (buildPathByPathgridImpl: straight to the end);
 *                         -1 when the package has no grid point or no route from it (the caller keeps the hop from
 *                         cur). *BEYOND: the next point of the route from the nearest one when the actor already stands
 *                         past the nearest toward it (the dot product of nearest->next and nearest->actor above 0),
 *                         else -1; the caller takes it instead when the line to it is clear (the original's raycast).
 *                         The route used to start at cur, the destination of the walk before, also when that walk had
 *                         ended stuck elsewhere: the actor then walked straight from where it stood to the next point
 *                         after cur, through whatever lay between (a house, a tree).
 *   AW_AmbientSameSpot    1 when a step of STEP units took the walker from BEFORE to AFTER units of its waypoint,
 *                         closer by less than half the step (distanceSameSpot 0.5): a step along a wall it walks into
 *                         at a steep angle counts toward the stuck steps as a step that did not move (OpenMW evades
 *                         after 1.5 s of such steps and its Wander gives up ten frames later). */
int AW_AmbientRouteStart (const aw_ambient_pkg_t *p, int x, int y, int z, int goal, int *beyond);
int AW_AmbientSameSpot (float before, float after, float step);
/* Whether a follower of the player goes through a door, a travel or a region map's load with the player (OpenMW
 * actionteleport.cpp: executeImp collects the followers with includeHostiles set; getFollowers keeps one within 800
 * original units in 3D, feet to feet (v0.0.76), exactly 800 kept; teleport leaves one in combat WITH THE PLAYER behind and stops its combat;
 * one fighting anyone else goes along). RUNNING: 1 its follow runs, 2 it escorts, 3 it pursues the player (a guard's
 * pursuit to arrest), 0 no follow running; COMBAT: aw_combat.c AW_CombatSlotState (0 none, 1 in a fight, 2 dead);
 * FIGHTS_PLAYER: its fight is against the player; STAY_OUTSIDE: its script's local stayoutside (0 when it has none);
 * FROM_EXTERIOR, TO_EXTERIOR: the map left and the map loaded hold the original's exterior cells
 * (AW_AmbientMapExterior); DIST2: its squared distance from the player in 3D, engine units. One of AW_FOLLOWER_*.
 * Only a package that follows the player through doors counts (OpenMW AiPackage::Options followTargetThroughDoors,
 * set by AiFollow alone: an escort and a pursuit stay; actors.cpp getActorsFollowing); a follower whose stayoutside
 * is 1 does not go from an exterior into an interior (getFollowers). */
#define AW_FOLLOWER_COMES      0
#define AW_FOLLOWER_FAR        1   /* farther than AW_FOLLOWER_RANGE */
#define AW_FOLLOWER_DEAD       2
#define AW_FOLLOWER_FIGHTS_YOU 3   /* its fight ends and it stays */
#define AW_FOLLOWER_ESCORTS    4   /* an escort never goes through a door (AW_AmbientPackage) */
#define AW_FOLLOWER_ENDED      5   /* it followed or escorted the player; nothing of that runs now */
#define AW_FOLLOWER_PURSUES    6   /* a pursuer never goes through a door */
#define AW_FOLLOWER_STAYS_OUT  7   /* stayoutside 1, from an exterior into an interior */
#define AW_FOLLOWER_RANGE      200.0f   /* 800 original units */
int AW_AmbientFollowerChoice (int running, int combat, int fights_player, int stay_outside, int from_exterior,
                              int to_exterior, float dist2);
/* 1 when map MAP holds the original's exterior cells: an open-world map of Vvardenfell or Solstheim (vfNNNN, slNNNN),
 * a town's map or one of its region maps (aw_town.h); 0 a room, and Mournhold's district maps (mhNNNN): their cells
 * are interior cells that behave like an exterior (cell flag 0x80, tools/actor_library.py DISTRICT_FLAG). */
int AW_AmbientMapExterior (const char *map);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74, the end of a travel near its target (OpenMW 0.51 apps/openmw/mwmechanics/aitravel.cpp
 * execute, "give up like Morrowind"; our own code):
 *   AW_AmbientTravelNear  1 when a travel is done because its actor stood near the target long enough: DIST_XY, its
 *                         distance to the target in the plane (engine units), less HALF_HEIGHT (its box's half
 *                         height: OpenMW subtracts the half extent), within AW_AMBIENT_TRAVEL_TOLERANCE (64 original
 *                         units) or STEP (the step of this think) if longer, for AW_AMBIENT_TRAVEL_FINISH seconds in a
 *                         row. *NEAR_FOR keeps the seconds so far (0 when the travel starts) and goes back to 0 when
 *                         the actor is farther (pushed away). A target the walk cannot reach exactly (a shelf, a
 *                         table or a wall at the point) ends there, as in the original; before, such a travel ran
 *                         for ever and its script waited for GetAIPackageDone. */
#define AW_AMBIENT_TRAVEL_TOLERANCE 16.0f
#define AW_AMBIENT_TRAVEL_FINISH 2.0f
int AW_AmbientTravelNear (float dist_xy, float half_height, float step, float dt, float *near_for);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): a travel's arrival and its blocked walker, by OpenMW's rules (the
 * OpenMW 0.53 tree; aitravel.cpp execute, aipackage.cpp pathTo and evadeObstacles, pathfinding.cpp PathFinder::update,
 * obstacle.cpp ObstacleCheck; our own code):
 *   AW_AMBIENT_TRAVEL_ARRIVE  arrived: closer to the target than 32 original units (pathfinding.hpp DEFAULT_TOLERANCE:
 *                             PathFinder::update takes the path's last point off strictly within it), in the plane for
 *                             a walker, in 3D for a flyer or a swimmer (UpdateFlag_CanMoveByZ). The compiled routes'
 *                             own points keep the walk's arrival distance (64 original units); before v0.0.76 the
 *                             target itself was reached at 64 too.
 *   The obstacle check: a walker that did not come nearer its next point (in 3D) by half its step (distanceSameSpot 0.5
 *   of its speed times the time) for 1.5 s (durationSameSpot) side-steps for 1 s (durationToEvade) in the next of seven
 *   ways (evadeDirections: right and forward, right, right and back, back, left and back, left, left and forward; the
 *   first one taken is the first of the list), still facing its point, and then walks on. Not modelled: a door near
 *   it is opened first (our routes never cross one), and a way whose animation the actor lacks is skipped.
 *   AW_AmbientObstacleStart   a travel's check from its start (OpenMW's Initial state, the way index at the last one)
 *   AW_AmbientObstacleUpdate  one think of DT seconds: POS where the walker stands, DEST its next point (map units),
 *                             SPEED its walk speed (map units a second); GOAL its distance to the travel's target and
 *                             LEG its leg (the waypoint it walks to; another number on the straight leg); GIVE_UP the
 *                             old end rule below. AW_OBSTACLE_WALK: its step this think goes toward its point;
 *                             AW_OBSTACLE_SIDESTEP: it is the side-step of way O->DIR (AW_AmbientEvadeMove);
 *                             AW_OBSTACLE_GIVE_UP (GIVE_UP set only): an evasion would start after the run's last one.
 *   AW_AmbientEvadeMove       the side-step of way DIR for a walker facing FX FY (in the plane, any length): STEP map
 *                             units into OUT, the way's two parts made one length as the character's movement is
 *                             (character.cpp).
 *   AW_AmbientObstacleName    the state's word for the readouts.
 * A blocked travel's end, "chim actors ambient travelend openmw|old" (dbg travelend; not saved; old is the default until
 * the maintainer decides): openmw as OpenMW, whose AiTravel ends only at its arrival and by the near rule
 * (AW_AmbientTravelNear), so a walker that cannot come near walks and side-steps for as long as its travel runs; old
 * (ours: the end the scripts always had) lets the evasion run first and ends the travel STUCK (GROUND when the walker
 * waits for unsupported ground) when an evasion would start after AW_AMBIENT_EVADE_ROUNDS in a row that took it neither
 * to another leg nor 64 original units (AW_AMBIENT_TRAVEL_TOLERANCE) nearer its target than it was at the run's first:
 * a walker held still from its first think gives up 19.25 s on at thinks of 0.25 s, about 19.1 s at thinks of 0.1 s
 * (the first evasion after 1.5 s, the next 2.5 s apart; tests/aga_ambient_test.c). Before v0.0.76 ten steps that did
 * not move ended a travel, one second at thinks of 0.1 s. */
#define AW_AMBIENT_TRAVEL_ARRIVE 8.0f
#define AW_AMBIENT_SAME_SPOT 0.5f
#define AW_AMBIENT_SAME_SPOT_TIME 1.5f
#define AW_AMBIENT_EVADE_TIME 1.0f
#define AW_AMBIENT_EVADE_WAYS 7
#define AW_AMBIENT_EVADE_ROUNDS 7
enum {AW_OBSTACLE_INITIAL, AW_OBSTACLE_NORM, AW_OBSTACLE_CHECK, AW_OBSTACLE_EVADE, AW_OBSTACLE_STATES};
enum {AW_OBSTACLE_WALK, AW_OBSTACLE_SIDESTEP, AW_OBSTACLE_GIVE_UP};
typedef struct {               /* 44 bytes on the 68k, one in each of the 128 actor slots */
    unsigned char state, dir; /* AW_OBSTACLE_*; the way of the last side-step (AW_AMBIENT_EVADE_WAYS - 1 at the start) */
    unsigned char rounds;     /* the evasions of this run */
    short leg;                /* the leg the run began on */
    unsigned short evasions;  /* every evasion of the travel (held at 65535) */
    float duration, initial, mark, prev[3], dest[3];   /* the state's time; OpenMW's distances; GOAL at the run's start */
} aw_ambient_obstacle_t;
void AW_AmbientObstacleStart (aw_ambient_obstacle_t *o);
int AW_AmbientObstacleUpdate (aw_ambient_obstacle_t *o, const float pos[3], const float dest[3], float speed, float dt,
                              float goal, int leg, int give_up);
void AW_AmbientEvadeMove (int dir, float fx, float fy, float step, float out[2]);
const char *AW_AmbientObstacleName (int state);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: how a travel, a follow or an escort ended (the trace's "ai end" line and the
 * counters of "chim actors ambient"):
 *   ARRIVED      a travel within AW_AMBIENT_TRAVEL_ARRIVE of its target; a follow's or an escort's final point reached
 *   PROXIMITY    a travel near its target long enough (AW_AmbientTravelNear above: 2 s within the end tolerance)
 *   STUCK        a travel given up by the old end rule (above), its evasion's rounds done
 *   INTERRUPTED  replaced by a new package, its slot let go (its entity freed or its reference changed, a new map, the
 *                residents reset or the module switched off), a pursuit called off
 *   GROUND       as STUCK, its walker waiting for unsupported ground at the end
 *   DURATION     a follow's or an escort's game hours ran out
 * A fight, a script's Disable, a death and a followed or escorted actor that is not here end nothing: they hold the
 * package where it is (FOLLOW-DONE-READS-AS-TRAVEL-74: the follow waits for its target, as OpenMW's aifollow.cpp).
 *   AW_AmbientTravelEnd  a travel's walk asks at its point (CAUSE ARRIVED), given up (STUCK, GROUND) or near long
 *                        enough (PROXIMITY): AW_AMBIENT_GO_ON when it walked its routes (STRAIGHT 0) to their last point
 *                        and that is not strictly within ARRIVE of the target (DIST2 its squared distance): its last leg
 *                        goes straight on to the target; else how it ended, CAUSE.
 *   AW_AmbientEndName    the reason's word as the trace and the counters print it, "?" for any other number.
 *   AW_AmbientEndOutcome what the reason means for the travel, as its record prints it: "came to its target" (ARRIVED,
 *                        PROXIMITY), "gave up" (STUCK, GROUND), "replaced" (INTERRUPTED), "its time ran out" (DURATION),
 *                        "running" (AW_AMBIENT_NOT_ENDED), "?" for any other number. */
enum {AW_AMBIENT_END_ARRIVED, AW_AMBIENT_END_PROXIMITY, AW_AMBIENT_END_STUCK, AW_AMBIENT_END_INTERRUPTED,
      AW_AMBIENT_END_GROUND, AW_AMBIENT_END_DURATION, AW_AMBIENT_ENDS};
#define AW_AMBIENT_GO_ON (-1)
int AW_AmbientTravelEnd (int cause, int straight, float dist2, float arrive);
const char *AW_AmbientEndName (int reason);
const char *AW_AmbientEndOutcome (int reason);
#define AW_AMBIENT_NOT_ENDED AW_AMBIENT_ENDS   /* a travel without an end yet (its record at the trace's end, a running one) */
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: OpenMW 0.51's end of an AiTravel (aitravel.cpp 79-123) applied to OUR walker's
 * own path, a shadow that decides nothing here: OpenMW's ending rule on our trajectory, not OpenMW's navigation (its
 * paths, its steps and its obstacle evasion are not ours). Original units. Each tick of DT seconds, SINCE seconds after
 * the travel started:
 *   - a greeting in progress (79-82) runs nothing: its time is counted apart (GREETING), the timer is left as it is;
 *   - pathTo done (94): the path's last point within DEFAULT_TOLERANCE 32 (pathfinding.hpp; PathFinder::update: in the
 *     plane, in 3D for an actor that moves by Z, THREE_D). That point is taken as the target itself: OpenMW's navmesh
 *     path can end up to 100 units short of a target it cannot reach (aipackage.cpp pathTo 172), which is not modelled;
 *   - else the distance in the plane less the half height (106-107) against max(64, SPEED x DT) (108): farther, the
 *     timer goes back to 2 s (112-115); within it, the timer goes down by DT and the travel finishes at 0 (118-123).
 * NEAR_RUN and NEAR_BEST: the current and the longest continuous time within that tolerance; TOLERANCE the last
 * tick's. AT: SINCE at the tick it would have finished first (-1 not yet); FINISHED from then on (what
 * AW_AmbientShadowTick returns): 1 its 2 s timer ran out, 2 its path's end was reached. */
#define AW_OPENMW_TRAVEL_FINISH 2.0f    /* aitravel.cpp TRAVEL_FINISH_TIME */
#define AW_OPENMW_END_TOLERANCE 64.0f   /* aitravel.cpp: endTolerance at least 64 */
#define AW_OPENMW_PATH_TOLERANCE 32.0f  /* pathfinding.hpp DEFAULT_TOLERANCE: the path's last point reached */
typedef struct {float timer, greeting, near_run, near_best, at, tolerance; int finished;} aw_ambient_shadow_t;
void AW_AmbientShadowStart (aw_ambient_shadow_t *w);
int AW_AmbientShadowTick (aw_ambient_shadow_t *w, float since, float dt, float plane, float dist3, float half,
                          float speed, int three_d, int greeting);
/* the comparison at a travel's record: OURS its end reason (AW_AMBIENT_NOT_ENDED: none yet), OPENMW the shadow's
 * FINISHED. Ours is done once its end told its script so (GetAIPackageDone): ARRIVED, PROXIMITY, STUCK, GROUND,
 * DURATION; INTERRUPTED and NOT-ENDED are going. */
enum {AW_SHADOW_BOTH_DONE, AW_SHADOW_OURS_DONE, AW_SHADOW_OPENMW_DONE, AW_SHADOW_BOTH_GOING, AW_SHADOW_CELLS};
int AW_AmbientShadowCell (int ours, int openmw);
const char *AW_AmbientShadowCellName (int cell);
/* the shadow's verdict where our travel ended by itself (OURS one of the done reasons above): QUALIFIED its end rule had
 * finished the travel (the timer or the path's end); NEAR_PENDING within its tolerance (PLANE less HALF against the
 * last tick's) with its timer still running (the seconds left are W's timer); OUTSIDE farther. INTERRUPTED: the
 * observation ended for another reason (ours INTERRUPTED or NOT-ENDED; whether OpenMW's rule had finished it is the
 * record's own field). Only OUTSIDE with our STUCK is counted as possibly early (AW_AmbientShadowEarly); NEAR_PENDING
 * is counted apart, never as early. */
enum {AW_SHADOW_QUALIFIED, AW_SHADOW_NEAR_PENDING, AW_SHADOW_OUTSIDE, AW_SHADOW_INTERRUPTED, AW_SHADOW_VERDICTS};
int AW_AmbientShadowVerdict (const aw_ambient_shadow_t *w, int ours, float plane, float half);
const char *AW_AmbientShadowVerdictName (int verdict);
int AW_AmbientShadowEarly (int ours, int verdict);
/* one travel's record (its end, its replacement, the trace's end while it runs): every value read from the engine */
typedef struct {
    unsigned long ref;                  /* the actor's reference */
    char id[24], script[24], quest[24]; /* its record id, the script that ordered it, the quest that script's run named */
    char dialogue[32];                  /* a dialogue result that ordered it: its topic ("" none) */
    long entry;                         /* that answer's entry in the dialogue table (-1 none) */
    int verdict;                        /* AW_AmbientShadowVerdict */
    float left;                         /* the shadow's timer at the record (NEAR_PENDING: the seconds it still needed) */
    float target[3], final[3];          /* the target and where the actor stands, original (game) units */
    float plane, half;                  /* the distance left in the plane and the half height, original units */
    float near_best, openmw_at, greeting, seconds;   /* the shadow's numbers; the travel's own time */
    int stuck, stuck_steps;             /* the evasions in a row (AW_AmbientObstacleUpdate) and the old end's rounds */
    int reason, openmw;
    long before, after;                 /* the quest's journal index at the travel's start and at the record; -1 none */
} aw_ambient_travel_record_t;
int AW_AmbientTravelRecordLine (char *out, int size, const aw_ambient_travel_record_t *r);
/* ACTOR-PACKAGES-NOT-HELD-66 (v0.0.76; rules from OpenMW 0.51 apps/openmw/mwmechanics/aisequence.cpp fill and execute,
 * written independently): the people's and creatures' record package lists, in the record's order, from
 * id1/npc-packages.lut "AWRP" 1 (tools/ambient_lut.py package_table; big-endian): a 16-byte header (the magic, u16
 * version 1, u16 entry size 24, u32 records, u32 entries), 8 bytes a record, sorted by its id hash (u32 hash, u16 first
 * entry, u8 count, u8 0), then 24 bytes an entry: u8 kind AW_PK_*, u8 flags AW_PK_REPEAT / POINT / PLAYER, u16 duration
 * (game hours); 12 bytes: a Wander's u16 distance, u8 hour, u8 0 and its eight idle chances, a Travel's, Follow's or
 * Escort's f32 x y z (the original's units; zero without a point); u32 the target's id hash (Follow, Escort, Activate);
 * i32 the room its cell is (0 none named, -1 a cell that is no room). Only a record whose list is more than one Wander
 * is in it (a single Wander is its row in npc-ambient.lut, as before).
 *   AW_AmbientSequences      the records of the table D of SIZE bytes, -1 when it is not one this engine reads
 *   AW_AmbientSequenceFind   the package count of the record HASH (0 none), *FIRST its first entry
 *   AW_AmbientSequenceEntry  entry INDEX (below the table's entry count) into *E
 *   AW_AmbientSequenceNext   which package runs after package AT of COUNT ended (execute: the ended one leaves the front;
 *                            a repeating one, REPEAT 1, goes again at the back): the next not marked gone, in order and
 *                            round; a non-repeating one is marked in *GONE (bit AT) first and never runs again; -1 when
 *                            none is left (OpenMW: an empty sequence, the actor stands) */
#define AW_PK_HEADER  16
#define AW_PK_RECORD  8
#define AW_PK_ENTRY   24
#define AW_PK_MAX     32
enum {AW_PK_WANDER, AW_PK_TRAVEL, AW_PK_ESCORT, AW_PK_FOLLOW, AW_PK_ACTIVATE};   /* OpenMW aipackagetypeid.hpp */
#define AW_PK_REPEAT  1
#define AW_PK_POINT   2
#define AW_PK_PLAYER  4
typedef struct {
    int kind, flags, duration;          /* AW_PK_*, AW_PK_REPEAT|POINT|PLAYER, game hours */
    int distance, hour;                 /* a Wander's */
    unsigned char idle[8];              /* a Wander's Idle2..Idle9 chances */
    float xyz[3];                       /* a Travel's, Follow's or Escort's point, the original's units */
    unsigned long target;               /* the target's id hash */
    long place;                         /* its cell's room: 0 none named, -1 no room */
} aw_ambient_seq_entry_t;
long AW_AmbientSequences (const unsigned char *d, long size);
int AW_AmbientSequenceFind (const unsigned char *d, long records, unsigned long hash, unsigned *first);
void AW_AmbientSequenceEntry (const unsigned char *d, long records, unsigned index, aw_ambient_seq_entry_t *e);
int AW_AmbientSequenceNext (int count, int at, int repeat, unsigned long *gone);

#ifndef AW_AMBIENT_HOST_TEST
struct edict_s;
void AW_AmbientInit (void);
/* SV_Physics, after combat: every registered actor near the player thinks every think interval (0.1 s). */
void AW_AmbientPhysics (void);
/* SV_SpawnServer: a new server (a same-map reload too): every slot reset at the next tick, no old edict touched. */
void AW_AmbientServerReset (void);
/* WANDER-DOOR-AFTER-LOAD-67 (aw_actors.c SpawnOne and ApplyLoaded): actor E, of this server, was placed at PLACED (this
 * map's units: its reference's position, as the window or the map spawned it) and a saved row may have moved it since;
 * its package's routes stay at PLACED (AW_AmbientHomeOf), and a package it already runs takes the destination nearest
 * where it stands now as its current one. SPAWNED 1: told at its spawn (always kept); 0: told when its row moved it
 * later (kept only when its spawn told nothing). Kept per edict until the next server spawn. */
void AW_AmbientPlacedAt (struct edict_s *e, const float placed[3], int spawned);
/* aw_actors.c (v0.0.57, SAVEGAME-COMPLETE-57): in a room, the change list's room entries applied after a load or on
 * entry, and the room's actors captured as they stand; called by SV_Physics after AW_AmbientPhysics. */
void AW_ActorsRoomTick (void);
/* "chim actors ambient [on|off|think S|list|reset]", forwarded by aw_actors.c (no command or cvar of its own). */
void AW_AmbientCommand (void);
/* v0.0.63 (MWSCRIPT-GAPS-63): 1 while the walking packages run ("chim actors ambient on", the default); MWScript
 * ToggleAI flips it through that command. */
int AW_AmbientEnabled (void);
/* v0.0.63 (MWSCRIPT-GAPS-63, MWScript ResetActors): every actor this module walks stands again where it was taken in
 * (its spawn spot) and chooses its package anew; the number moved. */
int AW_AmbientResetActors (void);
/* MWScript's AIWander (the interpreter's call; v054-actorstate): the package of E becomes DISTANCE (original
 * units), DURATION (game hours), HOUR (stored, unused as in OpenMW), IDLE[8] (Idle2..Idle9 chances, 0..100) and
 * REPEAT, as OpenMW's OpAiWander stacks it. Returns 1 when set (the actor is then run by this module; an actor
 * outside the table walks manually when DISTANCE > 0 and its cell has no compiled route). */
int AW_AmbientWander (struct edict_s *e, int distance, int duration, int hour, const unsigned char idle[8], int repeat);
/* AITravel (v0.0.57; a public entry the wander code may use too): E walks its routes to the destination nearest TO
 * (this map's coordinates), then straight to TO; done when it arrives or is stuck (GetAIPackageDone). 0 when E is no
 * actor here, cannot walk, or TO is beyond the maximum range (the package does not run). */
int AW_AmbientTravel (struct edict_s *e, const float to[3]);
/* AIFollow (v0.0.57; OpenMW aifollow.cpp): E follows TARGET for HOURS of game time (0: until another package),
 * ending at FINAL (this map's coordinates; NULL or 0 0 0: none). 0 when E is no actor here or cannot walk. */
int AW_AmbientFollow (struct edict_s *e, struct edict_s *target, float hours, const float *final);
/* AIFollowCell (KIND 3) and AIEscort / AIEscortCell (KIND 2) (v0.0.62, MWSCRIPT-POSITIONCELL-ACTORS-62): E follows or
 * leads TARGET for HOURS (0: no limit) to POINT (the map's units; for PLACE > 0 that room map's own) in PLACE (the room's
 * stable number; 0 none named; -1 a cell that is no room). 0 when E is no actor here or cannot walk. */
int AW_AmbientPackage (struct edict_s *e, struct edict_s *target, int kind, float hours, const float *point, long place);
/* The player's followers that go along (AW_AmbientFollowerChoice): up to MAX into OUT, and each one's package kept
 * (as a saved one) to be applied when the follower is in the next map; the count. One console line per actor that
 * follows or followed the player, with its choice and the reason ("Followers: ..."). */
int AW_AmbientFollowersOf (struct edict_s *player, struct edict_s **out, int max);
/* MARK-RECALL-73: the player's followers on this map, READ ONLY (nothing of their packages, fights or the crossing's
 * counts changes): the count of the actors whose follow, escort or pursuit of the player runs, the dead left out; -1
 * when the actors of this map are not set up yet. LEFT_BY (a spell's travel that takes nobody: Recall, Divine and
 * Almsivi Intervention, OpenMW ActionTeleport with teleportFollowers false) prints one line each, "Followers: ID (ref
 * N), D units away: left behind, LEFT_BY takes nobody (it follows you)"; NULL (dbg mark spell) prints "Followers: ID
 * (ref N), D units away: follows you on this map". D in the map's units. */
int AW_AmbientFollowersRead (struct edict_s *player, const char *left_by);
/* the actor E follows or escorts (its package's target), NULL none (COMBAT-ACTOR-VS-ACTOR-62: the fights' sides) */
struct edict_s *AW_AmbientLeaderOf (struct edict_s *e);
/* Saved games (v0.0.57, SAVEGAME-COMPLETE-57): the actors' travel and follow packages as an "AWPK" block (bytes, -1
 * too small); a loaded block's packages wait until their actors are in the map (1, or 0 for a bad block). */
int AW_AmbientPackagesExport (unsigned char *out, int capacity);
int AW_AmbientPackagesImport (const unsigned char *data, int bytes);
/* The speed attribute of an actor when the actor record has it (v054-actorstate sets it), else NULL / -1:
 * the walk speed then uses the attribute 50 (an AmiWind stand-in, said in docs/NPC_PATHFINDING.md). */
extern int (*aw_ambient_speed_attribute)(struct edict_s *e);
/* 1 when a script's ForceRun makes the actor walk its packages at its run speed (aw_mwhost.c; NULL: walk) */
extern int (*aw_ambient_forced_run)(struct edict_s *e);
/* GetCurrentAIPackage / GetAIPackageDone for the interpreter (AW_AmbientInit sets the script host's
 * aw_mwscript_ai_package hook to this; unset until v0.0.69-dev9): OpenMW's package number (-1 none, 0 Wander, 1 Travel, 2 Escort, 3 Follow; Activate is not run yet and reads
 * as none), *done 1 once a non-repeating Wander has run its duration or a travel, escort or follow ended; an ended
 * package reads as its own number until the next one (FOLLOW-DONE-READS-AS-TRAVEL-74: an ended follow read as 1). */
int AW_AmbientAiPackage (struct edict_s *e, int *done);
/* The row flags (AW_AMBIENT_FLYER, AW_AMBIENT_SWIMMER, ...) of the package E runs, 0 without one (no disk read). */
int AW_AmbientFlags (struct edict_s *e);
/* 1 when E's creature record can move by no means (no walk, swim, fly or biped flag: the Heart of Lorkhan, the Kwama
 * Queens): it never walks, wanders or chases (HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65; aw_actorstate.h
 * AW_ActorBaseStationary). */
int AW_ActorStationary (struct edict_s *e);
/* 1 when P is water for a swimmer: liquid contents, or outdoors below the sea level (z 0). */
int AW_AmbientInWater (const float p[3]);
/* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: how many actors of the slots keep the player P from resting now by the
 * original's rule (aw_rest.h AW_RestEnemyNear: aggressive toward him within 7168 game units, not his follower, not a
 * pure water creature; a fight with him is aw_combat.c's own check beside it); FIRST (SIZE bytes, NULL for none) names
 * the nearest: its name, reference, Fight term and distance. Asked when the rest or wait window opens or a bed is used,
 * never in play. */
int AW_AmbientEnemiesNearby (struct edict_s *p, char *first, int size);
/* AW_ActorStep's failure diagnostics (aw_walk.c), filled only while aw_actor_step_diag is set ("chim actors ambient
 * steplog on"): the refusing test, the position the walk move reached, and that position's support trace as
 * fraction, plane normal x y z, startsolid. */
enum {AW_STEP_FAIL_MOVE=1,AW_STEP_FAIL_SUPPORT,AW_STEP_FAIL_HEIGHT,AW_STEP_FAIL_LAVA};
extern int aw_actor_step_diag,aw_actor_step_fail;
extern float aw_actor_step_reached[3],aw_actor_step_floor[5];
/* CHIM-COLLISION-WALKS-67 (aw_walk.c): the collision's ground at a point (NULL or 1: there; 0: the CHIM frame world
 * does not hold it, chim_world.c Ground); the steep-contact step rule's switch (1 default) and the steps
 * it took; an actor back on collidable ground set on the floor (up at most UP under its headroom, then down at most
 * UP + DOWN; 1 when it stands on a floor now). */
extern int (*aw_chim_ground)(const float *origin);
extern int aw_actor_steep;
extern unsigned long aw_actor_steep_steps;
int AW_ActorGroundSettle (struct edict_s *e, float up, float down);
/* CREATURE-HOSTILE-FLEES-67 (aw_walk.c): the lowest and highest ground of the CHIM chunk under a point (chim_world.c
 * GroundSpan, the frame's chunk directory: its terrain and the water level where water lies in it); 0 where the frame
 * has no chunk there; NULL on a map that is no CHIM frame. */
extern int (*aw_chim_ground_span)(const float *origin, float *zmin, float *zmax);
#endif

#endif
