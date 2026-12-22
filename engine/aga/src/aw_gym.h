/* SPDX-License-Identifier: GPL-2.0-or-later
 * The stats gym (STATS-GYM-73, DBG-GYM-KITS-73; docs/STATS_GYM.md): a plain test grid (id1/maps/gym.bsp,
 * tools/build_gym.py) the player enters with dbg gym and leaves with dbg gym leave, as the same character: every gain
 * made there through the game's own rules goes back to the world. A debug harness: off and costing one pointer test a
 * hook until dbg gym is typed. Not included by quakedef.h (the CHIM world stage keys read that header tree). */
#ifndef AW_GYM_H
#define AW_GYM_H

#define AW_GYM_MAP "gym"
/* the gym's items: a gym copy of a game item is "aw_gym_" + its id (named "Gym: <name>", value 0, the original's
 * stats); taken out when ditched, at dbg gym reset, when leaving the gym and at a load or New Game */
#define AW_GYM_ITEM_PREFIX "aw_gym_"
/* the gym's box: its reference lies above every reference of the three masters (master index x 2^22 + its own number:
 * below 12,582,912), so it is no object of the game; the map's func_wall carries it (aw_ref) */
#define AW_GYM_BOX_REF 16776960u
#define AW_GYM_BOX_ID "aw_gym_box"
/* the box's place in the map (tools/build_gym.py BOX and STATION: map units) and the player's station before it */
#define AW_GYM_BOX_X 0
#define AW_GYM_BOX_Y 0
#define AW_GYM_BOX_Z 9
#define AW_GYM_STATION_X (-36)
#define AW_GYM_STATION_Y 0
#define AW_GYM_STATION_Z 17
/* the ring (GYM-SPAWN-ANY-ACTOR-73; tools/build_gym.py RING): the player's station on the open floor beside the
 * Security room, facing +x; dbg gym spawn puts the player there first, so the one spawned stands 30 map units ahead of
 * him (the game's spawn distance, aw_mwhost.c SPAWN_DISTANCE), facing him */
#define AW_GYM_RING_X (-60)
#define AW_GYM_RING_Y 80
#define AW_GYM_RING_Z 17
/* the ring's partner stands this far ahead of the player along +x (tools/build_gym.py SPAWN_AHEAD), facing him */
#define AW_GYM_RING_AHEAD 30
/* the movement stations (STATS-GYM-73; tools/build_gym.py RUN_LANE, JUMP_SPOT), on the floor (the stations' Z 17), one
 * way: the run lane from its start along +x to the end line, then recalled to the start (no walking back); the jump spot
 * where the player jumps in place */
#define AW_GYM_RUN_START_X (-130)
#define AW_GYM_RUN_END_X 120
#define AW_GYM_RUN_Y (-80)
#define AW_GYM_JUMP_X 100
#define AW_GYM_JUMP_Y 80
/* the casting spot (tools/build_gym.py CAST_SPOT): facing the east wall, clear of everything a spell could land on */
#define AW_GYM_CAST_X 100
#define AW_GYM_CAST_Y (-20)
/* the fall shaft (GYM-FALL-STATION-74; tools/build_gym.py FALL_SPOT, FALL_TOP): the fall spot on the floor under a
 * 64 x 64 shaft through the ceiling, its cap's underside at FALL_TOP map units; dbg gym fall puts the player over the
 * spot at the drop's height (a teleport) and the game's own fall takes him to the floor */
#define AW_GYM_FALL_X 40
#define AW_GYM_FALL_Y 96
#define AW_GYM_FALL_TOP 2048
/* the highest drop, in original units (4 to a map unit): the standing player's top stays 14 map units under the cap
 * ((2048 - 17 - 17 - 14) x 4); over the knockdown height at Acrobatics 100 and full fatigue (about 7,693) */
#define AW_GYM_FALL_MAX 8000
/* the debug token in the box: a gym copy of the Dwemer coin (misc_dwrv_coin00) */
#define AW_GYM_TOKEN_BASE "misc_dwrv_coin00"
/* the trap a workout sets when it asks for one and names none: one of the game's own trap spells */
#define AW_GYM_TRAP_DEFAULT "trap_shock00"
/* the largest workout (tries): a run is sized and its time printed before it starts; never a sweep */
#define AW_GYM_TRIES_MAX 2000

void AW_GymInit(void);       /* aw_debug.c, after AW_AlchemyInit: the command, New Game reset and the hooks */
int AW_GymActive(void);      /* 1 while the player is in the gym's map of a gym session */

#endif
