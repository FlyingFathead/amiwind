/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_PIT_TRACE_H
#define AW_PIT_TRACE_H
/* world is the host's live player edict. The caller pins the room load
 * serial, store revision and resolved room variant during the match. */
int AW_PitSpawns(void *world,float feet[2][3],unsigned short yaw[2]);
int AW_PitTrace(void *world,const float from[2][3],const float delta[2][3],
                float out[2][3],int *clear);
#endif
