/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_PIT_WIRE_H
#define AW_PIT_WIRE_H
#include "aw_duel_host.h"
#define AW_PIT_FRAME 80
enum { AW_PIT_WAIT=1, AW_PIT_PLAY, AW_PIT_RESULT, AW_PIT_LOST, AW_PIT_MISMATCH };
typedef struct {
    unsigned long local, peer, data;
    unsigned short sent, seen;
    int status, host, received, have_input, bad, used, confirmed;
    unsigned char wire[AW_PIT_FRAME];
    double last;
    aw_duel_input_t remote;
    aw_duel_state_t view;
    double taunt_tx_at, taunt_rx_at;
    unsigned short taunt_out[2], taunt_in[2];
    unsigned char taunt_queued, taunt_ready, taunt_window;
    unsigned char remote_press;  /* an attack press accepted since the host last took the input */
} aw_pit_link_t;
/* Fresh nonzero nonce per endpoint and round. The content id identifies the
 * scene and rules. The receiver only ever accepts fixed fields for its role. */
int AW_PitStart(aw_pit_link_t *p, int host, const char *scene, unsigned long nonce,
                unsigned long content_id, double now);
void AW_PitFeed(aw_pit_link_t *p, const unsigned char *data, int bytes, double now);
/* Best effort, PLAY only. Two unsigned numbers, 2*race+female and a local ATTACK
 * line index. The playback adapter checks that the selected line exists.
 * AW_PitSend returns a byte count that may include a second delimited frame. */
int AW_PitTaunt(aw_pit_link_t *p,const unsigned short voice[2],double now);
int AW_PitTakeTaunt(aw_pit_link_t *p,unsigned short voice[2]);
int AW_PitSend(aw_pit_link_t *p, const aw_duel_input_t *local, const aw_duel_state_t *state,
               unsigned char out[AW_PIT_FRAME]);
int AW_PitPoll(aw_pit_link_t *p, double now);
/* Host only. The guest's latest input for one host step, with an attack press that arrived since the last step
 * (a press and its release both received before one step) added once, then cleared. Movement and aim are the
 * latest packet's only; nothing older is replayed. 0 without a current input. */
int AW_PitTakeInput(aw_pit_link_t *p, aw_duel_input_t *out);
#endif
