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
/* the box's place in the map (tools/build_gym.py BOX and STATION: map units) and the player's station before it */
#define AW_GYM_BOX_X 0
#define AW_GYM_BOX_Y 0
#define AW_GYM_BOX_Z 9
#define AW_GYM_STATION_X (-36)
#define AW_GYM_STATION_Y 0
#define AW_GYM_STATION_Z 17
/* the debug token in the box: a gym copy of the Dwemer coin (misc_dwrv_coin00) */
#define AW_GYM_TOKEN_BASE "misc_dwrv_coin00"
/* the trap a workout sets when it asks for one and names none: one of the game's own trap spells */
#define AW_GYM_TRAP_DEFAULT "trap_shock00"
/* the largest workout (tries): a run is sized and its time printed before it starts; never a sweep */
#define AW_GYM_TRIES_MAX 2000

void AW_GymInit(void);       /* aw_debug.c, after AW_AlchemyInit: the command, New Game reset and the hooks */
int AW_GymActive(void);      /* 1 while the player is in the gym's map of a gym session */

#endif
