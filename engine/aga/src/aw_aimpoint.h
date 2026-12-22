/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimpoint.h: the ONE aim point of the automated walks, talks and fights (AIM-LEVEL-WALK-CENTRE-MASS-74; the
 * maintainer's rule: aim at the centre of mass, turned and tilted, a person's upper body with the head in view, a
 * small creature looked down at). Every caller takes its point from here: dbg interact's face (aw_interact.c), the
 * automated fight's aim every frame (aw_fight.c: dbg npcattack, dbg npcloot, dbg fightallhostiles), aw_aim actor and
 * aw_aim follow (aw_aimat.c), and so the stats gym's ring, which keeps its partner in view through the follow
 * (aw_gym.c ring_aim). While the player walks from point to point (dbg goto, dbg interact: walk, run and path) the
 * view stays level (aw_interact.c); this is the point it turns and tilts to at the end, and every frame of a fight.
 *   a person    three quarters of its drawn height above its feet: AW_AIMPOINT_PERSON_HEIGHT (33.25, the original's
 *               133-unit person) times its race and sex's height (the recipe's race rows, view/parts.txt R: the
 *               numbers its body is drawn at; the original's race records: a male wood elf 0.90, a high elf 1.10)
 *               times the reference's own scale. Never the collision box: that is 33.25 high for every race, as in
 *               the original.
 *   a creature  the middle of its drawn body (the centre of its drawn frame's box, the box the crosshair's pick
 *               tests), else the middle of its own box (aw_actor_clip.c), else of its box: low for a mudcrab, high
 *               for a cliff racer in flight.
 *   an object   its box's middle (dbg interact measures an object by the use key's own focus box and aims at that
 *               box's point nearest the eye, aw_interact.c box_aim: a small object's middle).
 * A box under one unit high is the residents' standing box (0 to 33.25 above the position).
 * The rules (aw_aimpoint_rules.c) have no engine dependencies and are host-tested (tests/aga_aimpoint_test.c); a
 * target's reads (its kind, its record's race and sex, its scale, its drawn frame and boxes) are aw_aimpoint.c. */
#ifndef AW_AIMPOINT_H
#define AW_AIMPOINT_H

/* a person of race height 1 at scale 1: the original's 133 units (base_anim.nif's box, the person's collision box) */
#define AW_AIMPOINT_PERSON_HEIGHT 33.25f
/* the share of a person's drawn height above its feet the view looks at: the upper chest, the head in view */
#define AW_AIMPOINT_PERSON_SHARE 0.75f
/* the recipe's bounds of a race's height (aw_player_parts.c AW_PartsRaceScales) and the engine's of a reference's
 * scale (sv_main.c SV_AliasScale); outside them: 1 */
#define AW_AIMPOINT_RACE_MIN 0.5f
#define AW_AIMPOINT_RACE_MAX 2.0f
#define AW_AIMPOINT_SCALE_MIN 0.01f
#define AW_AIMPOINT_SCALE_MAX 64.0f
/* a race's record id as kept (aw_player_parts.h AW_PARTS_RACE) */
#define AW_AIMPOINT_RACE 24

/* the target's kind (aw_interact.h AW_InteractAimPoint takes these numbers) */
enum { AW_AIMPOINT_OBJECT, AW_AIMPOINT_PERSON, AW_AIMPOINT_CREATURE };
/* what the point was found from */
enum { AW_AIMPOINT_BY_HEIGHT, AW_AIMPOINT_BY_FRAME, AW_AIMPOINT_BY_OWN_BOX, AW_AIMPOINT_BY_BOX };

typedef struct {
    int kind;                   /* AW_AIMPOINT_PERSON, AW_AIMPOINT_CREATURE or AW_AIMPOINT_OBJECT */
    float origin[3];            /* its position */
    float zmin, zmax;           /* its box's bottom and top above the position (a creature's own box when own_box) */
    int own_box;
    const char *race;           /* a person: its record's race id (NULL or "": not known) and sex */
    int female;
    float race_height;          /* a person: the race and sex's height (0: not known) */
    float scale;                /* the reference's own scale (0: 1) */
    int frame_known;            /* a creature: frame_centre holds the centre of its drawn frame's box */
    float frame_centre[3];
} aw_aimpoint_in_t;

typedef struct {
    float point[3];             /* the point the view turns and tilts to */
    int kind, by;
    int race_known;             /* a person: race_height is its race's (else 1) */
    char race[AW_AIMPOINT_RACE];
    int female;
    float race_height, scale;   /* as used */
    float height;               /* a person: its drawn height; a creature or object: its box's height */
    float above;                /* the point's height above a person's feet, above a creature's or object's position */
} aw_aimpoint_t;

/* A person's drawn height: AW_AIMPOINT_PERSON_HEIGHT x RACE_HEIGHT x SCALE (either out of its bounds: 1). */
float AW_AimPointPersonHeight(float race_height, float scale);
/* The aim point of IN (the rule above). */
void AW_AimPointRule(const aw_aimpoint_in_t *in, aw_aimpoint_t *out);
/* THE OTHER HEIGHTS of a person (dbg npcaim, DBG-INTERACT-FIND-LADDER-75; asked for by the maintainer, 2026-12-21, with
 * the outside review's heights): dbg interact looks at the one aim point first; when the use key's focus is not he there
 * (a counter, a table or another person before his chest), at AW_AimPointShare(1), (2) and (3) of the same drawn height,
 * head first, then the lower chest. Up to dff4ede (v0.0.75-dev12) the one height was all: the run ended "refused" or
 * "blocked" with his head in plain sight (read in the source, not seen in a run). K 0: the aim point itself. Worked out
 * from A as it stands this frame, so it follows him as he moves. 1 with POINT written; 0 (POINT untouched) for no such
 * height, and for a creature or an object: a creature has no known build, its aim is its drawn body's middle. */
#define AW_AIMPOINT_HEIGHTS 4
float AW_AimPointShare(int k);
int AW_AimPointHeight(const aw_aimpoint_t *a, int k, float point[3]);
/* The console's words for it, e.g. "person, 3/4 of its height: 22.4 of 29.9 above its feet (Wood Elf male, race
 * height 0.90, scale 1.00)" or "creature, the middle of its drawn body, 5.0 above its position"; the length. */
int AW_AimPointWords(const aw_aimpoint_t *a, char *out, int size);

/* ---- aw_aimpoint.c, the engine's half ---- */
struct edict_s;
/* E a creature: its fight sheet, else its actor record (kind 1), else its class (aw_creature) */
int AW_AimPointIsCreature(struct edict_s *e);
/* E's aim point as it stands this frame (a person or a creature: the automated aims meet no other); 0 no edict */
int AW_AimPointOf(struct edict_s *e, aw_aimpoint_t *out);

#endif
