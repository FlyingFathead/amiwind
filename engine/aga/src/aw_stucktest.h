/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stucktest.h: dbg stucktest, "am I stuck?" (DBG-STUCK-TEST-75). A test run by the player's own keys only (the move
 * keys, Shift to run, the jump key; never a teleport, noclip or a written position): a walk in each of 8 directions
 * round his facing, then a run in each, then a hop in each. Each try's gain is the farthest he got from where it began
 * on a frame his body was held by something (the ground, a slope, the water, Water Walking, Levitate; never a frame in
 * the air or inside a solid). The first try that gains more than the threshold ends it: UNSTUCK, by that try, and the
 * run goes on. None within the time limit (or all 24 made): STUCK, one line with his place, view, body and fatigue and
 * each try's gain, and the step executor fails the running step with it (aw_exec.h AW_ExecStuck): a failure of its
 * own, never a pass or an intervention. In the assisted lane (dbg lane, MSQ-ASSISTED-LANE-75) a dbg goto / interact
 * walk under way takes its teleport instead, declared teleport-assisted (an intervention), and the batch goes on.
 * Keys the game takes (a script's DisablePlayerControls, the opening, a window, a knock-down) give no verdict: HELD.
 * Why: a run that stopped moving (a walk pressed into a wall, a swimmer under a dock, a body caught in a gap) ended as
 * a walk's timeout or "blocked" with no word of whether he could move at all; this says it, with the place, at once.
 * auto (the default) starts it by itself when a dbg goto / interact walk held the move keys for AW_ST_AUTO_SECONDS
 * and he moved less than the threshold; on, the player's own and a script's held keys too; off, never.
 * The rules here are pure (tests/aga_stucktest_test.c); the engine side is aw_stucktest.c. */
#ifndef AW_STUCKTEST_H
#define AW_STUCKTEST_H

#define AW_ST_DIRECTIONS 8
#define AW_ST_TRIES 24                 /* 8 directions x walk, run, hop */
enum {AW_ST_WALK,AW_ST_RUN,AW_ST_HOP};
enum {AW_ST_OFF,AW_ST_AUTO,AW_ST_ON};
#define AW_ST_MIN_DEFAULT 8.0f         /* engine units (the HUD's local units): the walk's own stall gain */
#define AW_ST_MIN_LOW 1.0f
#define AW_ST_MIN_HIGH 256.0f
#define AW_ST_SECONDS_DEFAULT 40.0     /* the 24 tries take about 30 s when none moves him */
#define AW_ST_SECONDS_LOW 5.0
#define AW_ST_SECONDS_HIGH 300.0
#define AW_ST_AUTO_SECONDS 3.0         /* auto: keys held that long without the threshold's gain (the walk's own stall
                                        * recovery, 1.5 s, comes first) */
#define AW_ST_KEYS_SECONDS 1.0         /* a walk or run try: its keys held that long (a laden walker still makes 8) */
#define AW_ST_HOP_SECONDS 1.5          /* a hop: its keys held until he lands again, that long at most */
#define AW_ST_SETTLE_SECONDS 1.0       /* after the keys: until his body is held again, that long at most */
#define AW_ST_HELD_SECONDS 2.0         /* the game took the keys that long in a row: no verdict (HELD) */
#define AW_ST_FRAME_MAX 0.25           /* one frame counts that long at most (a load's or a hitch's long frame) */

/* the test's answer a frame */
enum {AW_ST_GOING,AW_ST_UNSTUCK,AW_ST_STUCK,AW_ST_HELD};
enum {AW_ST_SETUP,AW_ST_KEYS,AW_ST_SETTLE};

/* try I (0..23): its direction (0 forward, then clockwise in steps of 45 degrees: 1 forward-right, 2 right, ... 7
 * forward-left) and how (AW_ST_WALK the 8 first, AW_ST_RUN the next 8, AW_ST_HOP the last 8) */
void AW_StuckTryOf(int i,int *dir,int *how);
/* DIR's keys as the player presses them: FORWARD 1 (forward), -1 (back) or 0, SIDE 1 (right), -1 (left) or 0 */
void AW_StuckDirKeys(int dir,int *forward,int *side);
const char *AW_StuckDirName(int dir);   /* "forward", "forward-right", ... */
const char *AW_StuckHowName(int how);   /* "walk", "run", "hop" */
/* 1: a body state (aw_pathfind.h AW_BODY_) where a gain counts: held by the ground, a slope, the water, its surface or
 * Levitate; 0 in the air, held by a load, inside a solid, fallen through, outside the loaded collision, unknown */
int AW_StuckHeldBody(int state);
float AW_StuckGain(const float from[3],const float at[3]);   /* the straight distance */
/* a frame's seconds as counted: 0 for none or not a number, AW_ST_FRAME_MAX at most */
double AW_StuckFrame(double d);

/* auto's watch: HELD the move keys reached the move this frame, AT where he is, D the frame's seconds. 1 (and the
 * watch starts again) when the keys were held AW_ST_AUTO_SECONDS of frames, without a gap, and he got no farther than
 * MIN from where that began; a frame without keys starts it again, a gain past MIN starts it again from there */
typedef struct {int held;double time;float at[3];} aw_st_watch_t;
int AW_StuckWatch(aw_st_watch_t *w,int held,const float at[3],double d,float min);

/* the test's keys for a frame (the engine side turns them into the move and the key commands) */
typedef struct {
    int forward,side;   /* the move keys (AW_StuckDirKeys), 0 0 none */
    int run;            /* Shift held (a run or a hop) */
    int setup;          /* a try begins: Shift set for it, and the jump key pressed for a hop */
    int jump_up;        /* a hop's jump key let go */
} aw_st_keys_t;
typedef struct {
    int on,phase,try_no;          /* a test under way; its phase; the try now (0..23) */
    float min;double limit;       /* the threshold and the time limit */
    double time,phase_time;       /* seconds since it began; in this phase (the keys' phase: frames they reached) */
    double held_for;              /* seconds in a row the game took its keys */
    float start[3];               /* where this try began */
    float gain[AW_ST_TRIES];      /* each try's gain; -1: not made */
    int state[AW_ST_TRIES];       /* each try's body state at its end */
    int left_ground;              /* a hop: he was in the air */
    int tries;                    /* tries made */
    int unstuck_by;               /* the try that moved him past MIN; -1 none */
} aw_st_test_t;
void AW_StuckTestStart(aw_st_test_t *t,float min,double limit);
/* one frame: AT where he is, STATE his body (AW_BODY_), ARRIVED the last frame's keys reached the move (1), the game
 * took them (0), none were pressed (-1); D the seconds since the last frame. KEYS: what to press this frame.
 * AW_ST_GOING, or the verdict (the test is then off): UNSTUCK (t->unstuck_by), STUCK, HELD */
int AW_StuckTestFrame(aw_st_test_t *t,const float at[3],int state,int arrived,double d,aw_st_keys_t *keys);
/* each try's gain as the STUCK line writes it, by how and direction (F forward, FR forward-right, R, BR, B, BL, L, FL):
 * "walk F 0.3 FR 0.0 ...; run F ...; hop F ..."; "-" for a try not made */
void AW_StuckGainWords(const aw_st_test_t *t,char *out,int size);
const char *AW_StuckModeName(int mode);   /* "off", "auto", "on" */
/* aw_stucktest.c (engine only): the command aw_stucktest and auto from the start (aw_debug.c AW_DebugInit) */
void AW_StuckTestInit(void);

#endif
