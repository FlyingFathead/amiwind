/* SPDX-License-Identifier: GPL-2.0-or-later
 * One follow implementation (v0.0.63, ESCORT-FOLLOW-63). The follow think of the debug companion (aw_companion.c), with its state per
 * follower, used by the companion and by the script packages (aw_ambient.c: AIFollow, AIFollowCell, AIEscort,
 * AIEscortCell): the budgeted path search (aw_npcpath.c), the speed rule, the stuck detectors and the kind's stuck
 * response. The packages' own rules (hours, the place, the end, GetAIPackageDone) stay in aw_ambient.c.
 */
#ifndef AW_FOLLOW_H
#define AW_FOLLOW_H
#include "aw_npcpath.h"
#include "aw_anim.h"

struct edict_s;
/* FOLLOWER-FALLS-BEHIND-ON-WALK-74: the followed actor's trail, the way it walked (its feet every AW_FOLLOW_TRAIL_GAP
 * units it moved): the follower's path when the straight way to it is shut (aw_companion.c way_to). 16 points: 256
 * units of its walk, past the reach of a door that takes followers along (aw_ambient.h AW_FOLLOWER_RANGE, 200). */
#define AW_FOLLOW_TRAIL 16
#define AW_FOLLOW_TRAIL_GAP 16
typedef struct {int x, y, z;} aw_follow_point_t;
/* One follower's state: 320 bytes in the host build (the path 48, the animation play state 8, the stuck counters, the
 * trail 204 and the obstacle check; 80 before the trail). */
typedef struct {
    unsigned char walk_frames, idle_frames, near;
    unsigned char teleport;     /* teleport search: next candidate + 1 (0 = none) */
    unsigned char teleport_why; /* 1 far, 2 stuck */
    unsigned char heavy;        /* steps in a row that ran the unstick search */
    unsigned char unseen;       /* the placement must stay out of the player's view */
    unsigned char cooldown;     /* thinks before the stuck response may run again */
    unsigned char flee;         /* thinks of fleeing left (hostile kind) */
    unsigned char policy, last_policy;  /* last stuck response (AW_STUCK_*), last printed */
    int anchor[2];              /* net-movement anchor */
    unsigned short stuck;       /* thinks since the anchor */
    aw_path_t path;
    aw_anim_play_t play;        /* animation kit play state (aw_anim.c) */
    /* the trail (above): TRAIL_N points from TRAIL_AT (the oldest not yet reached), and the newest one noted */
    aw_follow_point_t trail[AW_FOLLOW_TRAIL], trail_last;
    unsigned char trail_at, trail_n, trail_noted;
    /* OpenMW obstacle.cpp's check (aw_companion.c obstacle): its state, the evade direction last taken (0..6, its
     * evadeDirections), the evades since the follower last stood at its distance */
    unsigned char obstacle, evade_dir, evades;
    unsigned char run;          /* OpenMW AiFollow's run flag (AW_FOLLOW_SPEED_AIFOLLOW), kept between thinks */
    int obstacle_prev[2], obstacle_dest[2], obstacle_initial;
    float obstacle_time;        /* seconds in the state */
    float said_at;              /* the server time of the last stuck line (a stuck follower says so every few seconds) */
} aw_follow_t;
/* The speed rules (aw_follow_rules_t mimic). The walk and run speeds are ours (aw_npcpath.h AW_PATH_WALK_SPEED,
 * AW_PATH_RUN_SPEED); AIFOLLOW is OpenMW AiFollow's choice between them (aifollow.cpp 217-228, aw_npcpath.c
 * AW_PathFollowRun: run beyond 450 original units feet to feet, walk under 325, the flag kept in the dead zone). */
#define AW_FOLLOW_SPEED_FIXED 0     /* walk, run beyond twice the distance */
#define AW_FOLLOW_SPEED_MATCH 1     /* the target's own speed, a quarter more beyond twice the distance */
#define AW_FOLLOW_SPEED_AIFOLLOW 2  /* OpenMW AiFollow's run flag (v0.0.76, FOLLOWER-FALLS-BEHIND-ON-WALK-74) */
/* What one caller asks of the think: the distance to keep (feet to feet, game units), the actor kind (AW_ACTOR_*,
 * its stuck policy), the speed rule (AW_FOLLOW_SPEED_*), whether the stuck response may
 * place the follower near the target (0: never, as OpenMW's packages inside a cell), and a name for the log. */
typedef struct {
    int distance, kind, mimic, place;
    const char *name;
} aw_follow_rules_t;

/* A fresh follower state at E's place (its animation frames read from its model). */
void AW_FollowStart(aw_follow_t *f, struct edict_s *e);
/* One think of E following toward GOAL (feet, game units; the target TARGET's feet for a follow, a point for an
 * escort; TARGET may be NULL for a point) for DT seconds. 1 when E stands within the distance this think. */
int AW_FollowThink(aw_follow_t *f, struct edict_s *e, struct edict_s *target, const float goal[3],
                   const aw_follow_rules_t *r, float dt);
#endif
