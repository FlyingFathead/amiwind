/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_actor_clip.h: a creature collides only as high as its drawn body (SOL-SEA-INVISIBLE-BLOCKER-68,
 * ACTOR-CLIP-ABOVE-DRAWN-BODY-69), and is aimed at and struck in its own box (CREATURE-RACER-BODY-ABOVE-POSITION-69).
 * See aw_actor_clip.c. */
#ifndef AW_ACTOR_CLIP_H
#define AW_ACTOR_CLIP_H

#define AW_ACTOR_CLIP_MIN 1.0f      /* the lowest top a creature keeps (map units): a body is never flat */

/* 1 (the default, also written into id1/default-game.cfg): a creature's box collides up to its drawn body's top;
 * 0: the person box for every actor, the method before v0.0.69. Not saved. */
extern cvar_t aw_actor_clip;
/* world.c: the top a body collides up to (NULL: its box top) */
extern float (*aw_actor_clip_top)(const edict_t *e);

/* The rule (pure, host tested): the top a box of top BOX_TOP collides up to, for a body whose drawn top is DRAWN
 * model units above its origin, drawn at SCALE; BOX_TOP when DRAWN or SCALE is not a positive number. Never above
 * BOX_TOP, never below AW_ACTOR_CLIP_MIN. */
float AW_ActorClipTopRule(float box_top, float drawn, float scale);
/* The highest point above its origin of an alias model's drawn poses: a skeletal actor's rest frame (the idle pose
 * it stands in), every stored frame of any other; 0 when the model is no alias model or holds no frame. */
float AW_ActorModelTop(model_t *m);
/* After every new box of an entity (pr_cmds.c SetMinMaxSize: world.qc aw_npc_floor's person box, the arena's): a
 * creature's top from its model; any other entity keeps its box. */
void AW_ActorClipSet(edict_t *e);
/* The top E collides up to (world.c through aw_actor_clip_top): its own box top, or the lower one set above. */
float AW_ActorClipTop(const edict_t *e);
void AW_ActorClipInit(void);

/* A creature's own box for aiming and the melee contact height (CREATURE-RACER-BODY-ABOVE-POSITION-69; see
 * aw_actor_clip.c): the table id1/progs/creature_boxes.dat of tools/creature_boxes.py. */
#define AW_CREATURE_BOX_VERSION 1
#define AW_CREATURE_BOX_FIXED 16        /* the table's values are sixteenths of a unit */
#define AW_CREATURE_BOX_MAX 2048        /* rows a table may hold (375 for the three masters) */
/* 1 (the default, also written into id1/default-game.cfg): a creature is aimed at and struck in its own box; 0: the
 * person box, the method before v0.0.70. Not saved. */
extern cvar_t aw_creature_box;
/* The table's key of a record id: the 32-bit FNV-1a hash of its bytes, A-Z lowered (tools/creature_boxes.py key). */
unsigned AW_CreatureBoxKey(const char *id);
/* Take RAW (SIZE bytes) as the table: its row count, or 0 when it is no valid table (then there is none). */
int AW_CreatureBoxDecode(const byte *raw, int size);
/* The row of KEY in the table, -1 when it has none. */
int AW_CreatureBoxFind(unsigned key);
/* The rule (pure, host tested): row ROW's box drawn at SCALE into MINS..MAXS (either may be NULL; units over the
 * origin, in the model's own axes) and its melee contact height (twice its half height), 0 for no row. */
float AW_CreatureBoxRule(int row, float scale, float mins[3], float maxs[3]);
/* 1 and E's own box in MINS..MAXS when E is a creature with a row (the setting on), else 0. */
int AW_CreatureOwnBox(const edict_t *e, float mins[3], float maxs[3]);
/* E's melee contact height: twice its own box's half height, else its box's height. */
float AW_CreatureContactHeight(const edict_t *e);
/* Read the table (start-up: AW_ActorClipInit). */
void AW_CreatureBoxLoad(void);
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73 (aw_scene.c, beside AW_NPCTargetReach): the actor the player P's melee blow takes in
 * the exact hit mode: the one whose aim box (a creature's own box above, a person's body) the view's column crosses
 * nearest within LIMIT along the ground, low or high within ANGLE_Z (fCombatAngleZ / 90) of the view, less than REACH
 * above his head or below his feet, in sight (aw_activate.h AW_MeleeColumn); the eye DROP lower (sneaking). An actor for
 * which DEAD (may be NULL) says 1 is passed by, a body as in the original's hit contact. *NEAR_HIT: where the column
 * enters its box, along the ground from the eye; -1 and NULL for none. LARGE selects the small creature fallback. */
edict_t *AW_NPCMeleeTarget(edict_t *p, float drop, float limit, float reach, float angle_z, int (*dead)(edict_t *e),
                           float *near_hit,int large);
/* DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79 (aw_scene.c, beside it): where the player P's blow looks from (EYE: his own eye, DROP
 * lower while he sneaks) and along (ANGLES: the local player's own view, else the server's v_angle), whatever camera
 * draws the picture. The one source of AW_NPCMeleeTarget and of the automated fight's crosshair (aw_inspect.c
 * AW_InspectTargetPast). */
void AW_PlayerBlowView(edict_t *p, float drop, float *eye, float *angles);

#endif
