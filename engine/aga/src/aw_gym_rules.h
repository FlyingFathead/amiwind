/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_gym_rules.h: the stats gym's rules that need no engine (GYM-MENU-SPAR-PICKER-75; docs/STATS_GYM.md "Sparring" and
 * "The menu"): the spar's words, its rounds and its end, and the menu's length box (the lengths a skill's station takes,
 * the box's rows and the console words a choice runs). Host-tested (tests/aga_gym_rules_test.c through
 * tests/test_stats_gym.py). Included by aw_gym.c and aw_gym_rules.c only: no engine header includes it. */
#ifndef AW_GYM_RULES_H
#define AW_GYM_RULES_H

/* ---- the spar: a free fight at the ring, ended by its time or its rounds ---- */
#define AW_GYM_SPAR_SECONDS 60        /* the length when none is given */
#define AW_GYM_SPAR_MAX_SECONDS 3600
#define AW_GYM_SPAR_MAX_ROUNDS 100
#define AW_GYM_SPAR_LINE 3            /* a round ends when a side's health falls under a third of its maximum */
#define AW_GYM_SPAR_WORDS 96          /* the words of a spar: dbg gym spar, a record id of up to 63, its length */
/* SECONDS of the game's time (0: none), ROUNDS (0: none), DEATH 1: a round ends at a death, not at the line */
typedef struct {int seconds,rounds,death;} aw_gym_spar_t;
/* dbg gym spar's words after "spar" (ARGC words in ARGV): the record id (its words joined by one space; "" none: the
 * list opens), then SECONDS or "rounds R" or both (the first reached ends it), then "death". Neither given: the default
 * seconds. 1 taken; 0 a length that is no whole number from 1 to its limit, "rounds" without one, a word after them, or an
 * id that does not fit SIZE. */
int AW_GymSparArgs(int argc,char **argv,char *id,int size,aw_gym_spar_t *out);
/* the length as the log and the console say it: "60 s", "1 round", "3 rounds", "60 s or 3 rounds", each with " to the
 * death" after it when DEATH; the length, -1 when it does not fit */
int AW_GymSparLength(const aw_gym_spar_t *s,char *out,int size);
/* the console words of a spar, as AW_GymSparArgs takes them back: dbg gym spar ID [SECONDS] [rounds R] [death], the id in
 * quotes when it holds a space; the length, -1 when it does not fit */
int AW_GymSparWords(const char *id,const aw_gym_spar_t *s,char *out,int size);
/* who is down: the player's health YOU of YOU_MAX, the partner's IT of IT_MAX (IT_DEAD: its death); under the line
 * (health x AW_GYM_SPAR_LINE < maximum), or with DEATH at a death only. Bits: AW_GYM_SPAR_YOU, AW_GYM_SPAR_IT; 0 both up */
#define AW_GYM_SPAR_YOU 1
#define AW_GYM_SPAR_IT 2
int AW_GymSparDown(float you,float you_max,float it,float it_max,int it_dead,int death);
/* the spar's end after SECONDS of it with ROUNDS ended: AW_GYM_SPAR_ROUNDS (its rounds, looked at first),
 * AW_GYM_SPAR_TIME (its seconds), AW_GYM_SPAR_LIMIT (rounds only, and an hour gone: AW_GYM_SPAR_MAX_SECONDS), 0 it goes
 * on */
#define AW_GYM_SPAR_TIME 1
#define AW_GYM_SPAR_ROUNDS 2
#define AW_GYM_SPAR_LIMIT 3
int AW_GymSparOver(const aw_gym_spar_t *s,double seconds,int rounds);

/* ---- the gym's own things (DBG-INTERACT-FIND-LADDER-75) ---- */
/* the row among COUNT focus rows of 96 bytes at ROWS (aw_gym.c own_rows: the reference little-endian at 4, the record id
 * at 64, 32 bytes) that REFERENCE names, or ID (A-Z folded) when REFERENCE is 0; -1 none */
#define AW_GYM_ROW_BYTES 96
int AW_GymRowOf(const unsigned char *rows,int count,unsigned long reference,const char *id);

/* ---- the menu's length box: after Enter on a skill, how many or how long; the station then starts ---- */
/* the stations of the menu (aw_gym.c ST_*, in the same order) */
enum {AW_GYM_AT_NONE,AW_GYM_AT_SECURITY,AW_GYM_AT_RUN,AW_GYM_AT_JUMP,AW_GYM_AT_RING,AW_GYM_AT_CAST,AW_GYM_AT_SHOOT};
/* the kinds of length */
enum {AW_GYM_LEN_NONE,AW_GYM_LEN_LAPS,AW_GYM_LEN_JUMPS,AW_GYM_LEN_FALLS,AW_GYM_LEN_CASTS,AW_GYM_LEN_SHOTS,AW_GYM_LEN_BLOWS,
      AW_GYM_LEN_SECONDS,AW_GYM_LEN_PROBE,AW_GYM_LEN_PICK,AW_GYM_LEN_BOTH,AW_GYM_LENS};
#define AW_GYM_LEN_KINDS 3            /* the most kinds one skill's box offers */
#define AW_GYM_LEN_ROWS 1000          /* the rows of one kind: 1 to 1000 (the stations take at most 1000) */
#define AW_GYM_LEVELS 100             /* the lock level box: 1 to 100 */
/* the ring's role a skill trains (aw_gym.c RG_*): 3 block for Block (0), 2 take for the armour skills and Unarmored
 * (2, 3, 21, 17), 1 strike for the weapon skills and Hand-to-hand (4, 5, 6, 7, 22, 26); 0 any other */
int AW_GymRingRoleOf(int skill);
/* the kinds of length station STATION (AW_GYM_AT_*) takes for skill SKILL into KINDS (AW_GYM_LEN_KINDS of room), in
 * the box's button order; their count (0: none, the box does not open) */
int AW_GymLengthKinds(int station,int skill,int *kinds);
/* the kind's button ("Laps", "Spar seconds", "Probe" ...; "" none) */
const char *AW_GymLengthButton(int kind);
/* 1: a lock level box follows (pick, both); 1: the station needs a partner at the ring (blows, shots: without one the
 * spawn list opens first; a spar opens its own) */
int AW_GymLengthNeedsLevel(int kind);
int AW_GymLengthNeedsPartner(int kind);
/* a row of the box: "20 laps", "1 lap", "45 seconds of sparring", "20 pick tries"; the length, -1 when it does not fit */
int AW_GymLengthLabel(int kind,int count,char *out,int size);
/* the box's rows for KINDS kinds: AW_GYM_LEN_ROWS counts each, one row a count and kind in turn (1 lap, 1 fall, 2 laps,
 * 2 falls ...), so the kind's button shows its own and the typed number finds its row in every kind; row ROW's kind
 * index (0..KINDS-1) and count (1..AW_GYM_LEN_ROWS); 0 when ROW is no row */
int AW_GymLengthRow(int kinds,int row,int *kind_index,int *count);
/* the console words that run the station: "dbg gym run 20", "dbg gym ring strike 20" (by AW_GymRingRoleOf(SKILL)),
 * "dbg gym spar 45" (its list opens), "dbg gym security pick LEVEL 20"; the length, -1 when the kind, the count (1 to
 * AW_GYM_LEN_ROWS), the level (1 to AW_GYM_LEVELS for pick and both) or the room is wrong */
int AW_GymLengthWords(int skill,int kind,int count,int level,char *out,int size);

#endif
