/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimat.h: the view turned to an actor, once or kept on it every frame (the console's aw_aim actor [NAME] and
 * aw_aim follow [NAME] / off; PARADE-CAMERA-FACES-FIGHTER-69). A test aid for scripted sessions (the weapon parade's
 * clips): only the view's angles are set, as the mouse sets them; the player stays in play (walking, collision,
 * targeting and every actor's fight behaviour unchanged: no noclip, no notarget, no detached camera).
 * The rules (aw_aimat_rules.c) have no engine dependencies and are host-tested (tests/aga_aimat_test.c); the console
 * words, the edict reads and the frame hook are aw_aimat.c. */
#ifndef AW_AIMAT_H
#define AW_AIMAT_H
#include "aw_look.h"   /* the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

/* aw_aim's pitch range (positive looks down): the player's own look range, 89 up and 89 down (aw_look.h; Quake's 70 up
 * and 80 down until v0.0.76-dev4) */
#define AW_AIMAT_PITCH_MIN (-(float)AW_LOOK_UP)
#define AW_AIMAT_PITCH_MAX ((float)AW_LOOK_DOWN)
/* the copies a follow keeps of its actor's name and record id (the game's fields hold up to 32 characters) */
#define AW_AIMAT_NAME 40

/* The view from EYE to the point AT: *YAW 0..<360 (left as given when the point is straight above or below the eye)
 * and *PITCH in aw_aim's range (positive looks down). Returns the distance from the eye to that point. The point is
 * the one aim point of the automated aims (aw_aimpoint.h, AIM-LEVEL-WALK-CENTRE-MASS-74: a person at three quarters of
 * its drawn height above its feet, a creature at the middle of its drawn body; aw_aimat.c aimat_view). */
float AW_AimAtView(const float eye[3], const float at[3], float *yaw, float *pitch);
/* The same view to a person standing at ORIGIN whose box is ZMIN..ZMAX above the origin, when only its box is known
 * (its race and scale not: the rule's person of race height 1 at scale 1, three quarters of 33.25 above its feet, the
 * box's bottom; a box under one unit high: the residents' standing box, 0 to 33.25 above the origin). */
float AW_AimAtAngles(const float eye[3], const float origin[3], float zmin, float zmax, float *yaw, float *pitch);

/* One slot of the pick as the engine sees it (an edict) */
typedef struct {
    float origin[3];
    const char *name, *id;      /* its shown name and its record id ("" or NULL: none) */
    int player, dead;           /* the player himself; a dead actor */
} aw_aimat_actor_t;
/* EACH(CTX, I, OUT): slot I (0..COUNT-1) holds an actor the game draws: OUT filled, 1; else 0 */
typedef int (*aw_aimat_each_fn)(void *ctx, int i, aw_aimat_actor_t *out);
/* The live actor WANT names (its shown name or its record id, case-insensitive; NULL or "" the nearest one), never the
 * player and never a dead one: its slot, the nearest of those named; -1 none. *DISTANCE (when given) its distance from
 * EYE. */
int AW_AimAtPick(aw_aimat_each_fn each, void *ctx, int count, const float eye[3], const char *want, float *distance);
/* 1 when A and B are the same ASCII name, case-insensitive (NULL is "") */
int AW_AimAtSameName(const char *a, const char *b);

/* A follow: on, the slot followed and what that slot held when it started */
typedef struct {
    int on, slot;
    char name[AW_AIMAT_NAME], id[AW_AIMAT_NAME];
} aw_aimat_follow_t;
enum { AW_AIMAT_KEEP, AW_AIMAT_GONE, AW_AIMAT_DEAD, AW_AIMAT_OFF };
void AW_AimAtFollowStart(aw_aimat_follow_t *f, int slot, const char *name, const char *id);
/* off; the name and id are kept for the message that says so */
void AW_AimAtFollowStop(aw_aimat_follow_t *f);
/* A frame's check of the follow. PRESENT 0: its slot holds no actor the game draws now; else NOW is what it holds.
 * AW_AIMAT_KEEP: the same actor, alive: turn the view to it. AW_AIMAT_GONE (no actor there, another one, the player)
 * or AW_AIMAT_DEAD: the follow has ended (f->on 0). AW_AIMAT_OFF: it was not on. */
int AW_AimAtFollowCheck(aw_aimat_follow_t *f, int present, const aw_aimat_actor_t *now);

/* ---- aw_aimat.c, the engine's half ---- */
/* the follow; its "on" is the one test a frame (aw_debug.c's input hook) */
extern aw_aimat_follow_t aw_aimat_follow;
/* aw_aim actor [NAME], aw_aim follow [NAME], aw_aim follow off: 1 when the words were these (handled), 0 not */
int AW_AimAtCommand(void);
/* the view kept on the followed actor this frame (called only while aw_aimat_follow.on) */
void AW_AimAtFrame(void);
/* the follow's New Game reset (aw_reset.h) */
void AW_AimAtInit(void);

#endif
