/* SPDX-License-Identifier: GPL-2.0-or-later
 * What a cable duel shows and sounds, worked out from the duel's state alone
 * (ARENA-DUEL-NO-ANIMATIONS-78). The duel ran and was decided, but the rival
 * stood on one frame and no blow was heard: nothing turned the state into a
 * picture. Both computers work it out the same way, from the state each has:
 * the host's own, the guest's last snapshot. It reads the state and changes
 * nothing in it. No engine calls: the caller sets the frame and plays the
 * sounds. */
#ifndef AW_PIT_SHOW_H
#define AW_PIT_SHOW_H
#include "aw_duel_host.h"

/* What happened to a fighter since the last call (a set of bits) */
enum {AW_PIT_SWUNG=1,        /* its blow or its miss: the weapon went through the air */
      AW_PIT_HURT=2,         /* it lost health */
      AW_PIT_FELL=4,         /* it was knocked down or out */
      AW_PIT_DIED=8,
      AW_PIT_DRAWS=16};      /* it begins a wind-up */
/* A fighter's groups of frames, as arena/fighters.txt lays them out */
enum {AW_PIT_IDLE,AW_PIT_RUN,AW_PIT_ATTACK,AW_PIT_HIT,AW_PIT_KNOCK,AW_PIT_DEATH,AW_PIT_GROUPS};
/* What it is doing now */
enum {AW_PIT_STANDS,AW_PIT_WINDS,AW_PIT_BLOW,AW_PIT_REELS,AW_PIT_DOWN,AW_PIT_RISES,AW_PIT_LIES};

typedef struct {
    double since,moved;             /* when this act began, when it last changed its place */
    unsigned long swung;            /* the duel's tick of its last blow */
    float pos[2],health;
    unsigned char act,held,struck,knocked,dead;
} aw_pit_actor_t;
typedef struct {
    float step[AW_PIT_GROUPS];      /* seconds a frame */
    short base[AW_PIT_GROUPS];
    unsigned char count[AW_PIT_GROUPS];
    unsigned char hit,seen;         /* the attack group's frame of the blow; a state was read */
    aw_pit_actor_t actor[2];
} aw_pit_show_t;

/* A new duel. LAYOUT: "idle:0:8:0.3333 run:... attack:16:8:0.1500:0.667 ...", of a
 * model of FRAMES frames. 0: a group is missing or out of the model; the events still
 * work, AW_PitShowFrame gives frame 0. */
int AW_PitShowStart(aw_pit_show_t *s,const char *layout,int frames);
/* The state now. Call it every frame: the same state twice gives no event twice. */
void AW_PitShowStep(aw_pit_show_t *s,const aw_duel_state_t *duel,double now,int event[2]);
/* The model frame of fighter I (0 the host, 1 the guest) */
int AW_PitShowFrame(const aw_pit_show_t *s,int i,double now);
#endif
