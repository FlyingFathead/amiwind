/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_DUEL_HOST_H
#define AW_DUEL_HOST_H

#define AW_DUEL_HZ 20
#define AW_DUEL_ATTACK 1
#define AW_DUEL_BLOCK 2
enum { AW_DUEL_OFF, AW_DUEL_PLAY, AW_DUEL_P0, AW_DUEL_P1, AW_DUEL_DRAW };
typedef struct {
    signed char forward, side;   /* -127..127, side positive to right */
    unsigned short yaw;          /* 65536 per turn */
    short pitch;                 /* +/-16384, Quake positive down */
    unsigned short held;
    unsigned char tap;           /* 0 only in the ground melee slice */
} aw_duel_input_t;

typedef struct {
    float pos[3], health, fatigue;  /* feet in engine coordinates */
    unsigned short yaw;
    short pitch;
    unsigned char attacking, blocking, knocked, dead;
} aw_duel_player_t;

typedef struct {
    unsigned long tick;           /* completed simulation ticks since spawn */
    unsigned char phase;
    aw_duel_player_t player[2];
} aw_duel_state_t;

int AW_DuelInputValid(const aw_duel_input_t *in);

#include "aw_combat.h"

/* Pure swept pair query. Reject if Pit CHIM collision is unavailable, a spawn
 * is invalid, or the cell changed. A wall clips movement, it is not a failure.
 * On spawn delta is zero. Return grounded feet and clear melee sight. */
typedef int (*aw_duel_trace_t)(void *world, const float from[2][3],
    const float delta[2][3], float out[2][3], int *clear);

typedef struct {
    aw_duel_state_t state;
    aw_fighter_t fighter[2];
    aw_combat_rng_t rng;
    unsigned short charge[2], cooldown[2], down[2];
    float speed[2];                 /* host walking speeds in engine units/s */
    const aw_combat_settings_t *rules;
    aw_duel_trace_t trace;
    void *world;
} aw_duel_host_t;

int AW_DuelHostStart(aw_duel_host_t *host, const char *map,
    const aw_combat_settings_t *rules, const aw_fighter_t fighter[2],
    const float spawn[2][3], const unsigned short yaw[2], const float speed[2],
    unsigned long seed, aw_duel_trace_t trace, void *world);
int AW_DuelHostStep(aw_duel_host_t *host, const aw_duel_input_t input[2]);
#endif
