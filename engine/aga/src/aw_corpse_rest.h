/* SPDX-License-Identifier: GPL-2.0-or-later
 * A dead body rests on the ground where its death's fall takes it (CORPSE-SINKS-INTO-GROUND-70, v0.0.71).
 *
 * The original's rule as OpenMW plays it (read, not copied): an actor's animation moves the actor by the horizontal
 * travel of its accumulation root ("bip01", else "root bone"), the height staying in the skeleton
 * (apps/openmw/mwmechanics/character.cpp 918-920, setAccumulation(1, 1, 0)); a death plays that way too: while a death
 * state is set the movement is the animation's (2753-2756 isMovementAnimationControlled, 2454-2509 queueMovement). A dead
 * actor stays in the physics, inert but under gravity, its collision with the world kept (mwmechanics/actors.cpp
 * 1731-1732 setActorCollisionMode, the world collision always, the other actors' only until the death animation has
 * finished; mwphysics/physicssystem.cpp 672-676 inert = dead), so the movement solver carries the body over the ground,
 * up a step or a walkable slope, stopped by a wall, and its ground test sets it sGroundOffset over the ground where it
 * ends (mwphysics/movementsolver.cpp 379-409; gravity 430-443 while it is not on the ground).
 *
 * AmiWind draws the death with its root's travel in the pose (docs/ANIMATION.md: death keeps its root motion; the
 * skeletal tables hold only the moving loops in place) and kept the actor's origin where it fell, at the height it
 * stood: the lying body was drawn up to 30 units (120 original) away at that height, under the ground wherever the
 * ground there is higher (a slope, a cave floor) and over it where lower. Now the dead actor's origin follows the ground
 * under its drawn root: the root's place is walked over the world from where the actor fell, as the original's
 * movement carries the body (a stride at a time: up a step's height and a walkable slope's rise, across, down onto
 * the ground, or a fall off a ledge), and the origin is set so that the drawn root lies there, sGroundOffset over the
 * ground. A wall, a face too steep to lie on, a drop deeper than a fall is followed, or the water's edge ends the walk
 * where it is: the origin then moves back by the travel the body could not make, so the drawn root stays at the wall.
 * A body that died in water is left to the water's rule.
 *
 * The walk carries the actor's standing box; where it ends, the height is the ground under the drawn root itself, a
 * point traced down from the box's floor. The box does not lie on the ground under its middle: on a slope it stands on
 * its uphill corner, and anything higher anywhere under its 14.6 by 14.2 units holds it up too. With the box's own
 * height a body rested 5 to 7.3 units over the ground of the maintainer's slope in v0.0.71-dev2 (the LAND there alone
 * lifts the box 3.1 to 3.6 units at its uphill corner). A ground under the root deeper than a box on walkable ground can
 * stand over it (half its diagonal x AW_REST_SLOPE_RISE, AW_REST_REACH_SLACK more: a gap narrower than the box, a
 * ledge's edge) or too steep to lie on keeps the box's height: the body bridges it.
 *
 * The rules here are pure: the world is asked through the caller's sweep (host-tested: tests/aga_corpse_rest_test.c
 * through tests/test_corpse_rest.py). aw_corpse_rest.c applies them in the engine; aw_combat.c calls it for every dead
 * fighter while its death plays, `dbg combat bodyrest on/off` (not saved) switches it (off: the method before
 * v0.0.71), and `aw_placed body` prints the numbers of the nearest body. */
#ifndef AW_CORPSE_REST_H
#define AW_CORPSE_REST_H

#include "aw_skel.h"

/* map units (the original's x 0.25) */
#define AW_REST_STEP_UP      8.75f   /* a step the body is carried up (sStepSizeUp 34 over sGroundOffset 1) */
#define AW_REST_GROUND_TEST 16.0f    /* the ground under it, below a stride's end (sStepSizeDown 62 + 2 sGroundOffset) */
#define AW_REST_STRIDE       8.0f    /* the walk's stride */
#define AW_REST_FALL       256.0f    /* the deepest drop off a ledge followed (1,024 original units) */
#define AW_REST_CLEARANCE    0.25f   /* over the ground (sGroundOffset 1), as the spawn's floor snap */
#define AW_REST_WALKABLE     0.69f   /* the steepest ground a body lies on (quakedef.h AW_WALKABLE_Z; sMaxSlope 46) */
#define AW_REST_STILL_UNDER  0.5f    /* a travel shorter than this leaves the origin as it is */
#define AW_REST_SLOPE_RISE   1.049f  /* the rise per unit across of the steepest ground a body lies on: sqrt(1 - 0.69^2) / 0.69 */
#define AW_REST_REACH_SLACK  1.0f    /* a unit more for the hulls' rounding */

/* What a walk did (AW_CorpseRestWalk's return, the counters of `dbg combat`). */
enum {
    AW_REST_STILL,      /* no travel to follow: the origin as it is */
    AW_REST_RESTED,     /* the whole travel walked: the drawn root on the ground there */
    AW_REST_SHORT,      /* a wall, a face too steep, a drop too deep or the water's edge ended the walk on the way */
    AW_REST_STUCK,      /* the body starts inside solid: the origin as it is */
    AW_REST_NO_GROUND,  /* no ground under it within a fall: the origin as it is */
    AW_REST_IN_WATER,   /* it died in water, slime or lava: the water's rule, the origin as it is */
    AW_REST_KINDS
};

/* The world as the walk asks it. sweep: the box MINS..MAXS from START to END through the world, actors left out; it
 * gives the FRACTION of the way it went, where it stopped (ENDPOS) and the NORMAL of what stopped it, and returns 1
 * when the box starts inside solid. liquid: 1 when the point is in water, slime or lava (NULL: no liquids). */
typedef struct {
    int (*sweep)(void *ctx, const float start[3], const float mins[3], const float maxs[3], const float end[3],
                 float *fraction, float endpos[3], float normal[3]);
    int (*liquid)(void *ctx, const float point[3]);
    void *ctx;
} aw_rest_world_t;

/* The body's origin OUT for a death whose drawn root lies TRAVEL (world x y, map units) from the origin, the actor
 * having fallen at BASE (its origin at the death, its feet on the ground there) in the box MINS..MAXS. WALKED (may be
 * NULL): how far the root's place was walked. Returns an AW_REST_* kind; OUT is BASE for STILL, STUCK, NO_GROUND and
 * IN_WATER. */
int AW_CorpseRestWalk(const aw_rest_world_t *w, const float base[3], const float mins[3], const float maxs[3],
                      const float travel[2], float out[3], float *walked);

/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: a knocked-down or knocked-out person or creature lies the same way. Its knockdown and
 * knockout groups carry the fall's root travel too: the humanoid and beast tables' knockout ends 18.2 map units from
 * where it began (its get-up included), 19.6 while it lies; their knockdown goes 12.3 away and comes back; a creature's
 * own knockdown or knockout ends up to 51 away (31 to 34 of the 53 tables of v0.0.71-dev5 that have one end over a unit
 * away). The original moves the actor by that travel while the hit state is set (character.cpp 2753-2756
 * isMovementAnimationControlled, 2454-2509 the animation's movement queued to the physics, 918-920 setAccumulation:
 * horizontal only), so it lies on the ground there and gets up where it lies. AmiWind drew the travel from an origin kept
 * where the actor was knocked, at that height: on a slope the body lay in or over the ground, and when the get-up ended
 * and the next group stood at the origin the body jumped back by the whole travel. Now the knocked actor's origin
 * follows the ground under its drawn root while it is down, as a body's (OUT of this walk), and when it gets up it
 * stands where its standing box rests at the drawn root's place (PLACE, may be NULL: its origin there AW_REST_CLEARANCE
 * over the ground the box stands on; BASE for STILL, STUCK, NO_GROUND and IN_WATER). */
int AW_CorpseRestWalkTo(const aw_rest_world_t *w, const float base[3], const float mins[3], const float maxs[3],
                        const float travel[2], float out[3], float *walked, float place[3]);

/* MODEL (x across, y along the model's own axes; Quake's alias frame: x forward at yaw 0, y to the left) turned by the
 * yaw whose cosine and sine are given into the world's x y. The caller's trigonometry: the engine's Q_CosRad and
 * Q_SinRad (the C library's cos reaches instructions the 68040 does not have: tools/check_fpu_unimplemented.py). */
void AW_CorpseRestTurn(float cos_yaw, float sin_yaw, const float model[2], float out[2]);

/* The accumulation root of table T: its first bone that moves (AW_SKEL_MOVES). The builder writes the root first among
 * the bones a rig's animations move (tools/skeletal_actor.py ACCUM_ROOTS, tools/creature_tables.py): bip01 on the
 * humanoid tables, the creatures' bip01 or root bone under the file's own root node. -1 when no bone moves. */
int AW_CorpseRestRoot(const aw_skel_table_t *t);

/* Where table T draws its accumulation root at FRAME, x y in the skeleton's own units (the original's); 0 when the table
 * has no moving bone. */
int AW_CorpseRestRootAt(const aw_skel_table_t *t, float frame, float out[2]);

/* aw_corpse_rest.c (the engine): sets aw_combat.c's rest hooks (the body's, and the knocked actor's:
 * ACTOR-KNOCKOUT-DRAWN-AWAY-71) and aw_corpse.c's report (aw_debug.c's init list) */
void AW_CorpseRestInit(void);

#endif
