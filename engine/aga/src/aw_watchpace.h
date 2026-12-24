/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_watchpace.h: dbg watchpace on|off (TOOLKIT-LIVE-TEST-VIEW-73; docs/FS-UAE-DEVELOPMENT.md "A watchable pace"): an
 * automated playthrough at a pace a person can follow on a live view. Off (the default) is today's speed: the automated
 * walk and aim (dbg goto, dbg interact, dbg view walk, aw_aim, aw_aim actor and follow, the fight helper) set the view
 * in one frame (the fight helper at its own 360 degrees a second), and every scripted press goes at once. On:
 * 1. THE TURN: the automated view turns at AW_WP_TURN_RATE degrees a second, up and down and round each, never faster
 *    than the game's own turn keys turn it (cl_yawspeed, cl_pitchspeed). While it turns the automation waits (its frame
 *    is not called, the move keys are up), its clocks and the step executor's stand still for the time of the turn (no
 *    stall, wait or timeout runs out because of it), and no script step starts. Anything else that turns the view
 *    (the server at a teleport or a door, the player) ends the turn there.
 * 2. THE READING PAUSE: a scripted key or button press while a message box, a conversation's new text, a book or
 *    scroll page, or a notice over them (the journal's "Your journal has been updated.") shows text not read yet waits
 *    1 s for each AW_WP_WORDS_PER_SECOND words of it first, AW_WP_READ_MIN_MS at least and AW_WP_READ_MAX_MS at most;
 *    it waits in dbg menudelay's queue (aw_menudelay.h: the same entry points, the same held seconds), and no script
 *    step starts while it waits. A text counts as read once its pause was given.
 * Only the timing changes, never what is pressed or the game's state. Not saved: a load and New Game set it off.
 *
 * The rules below have no engine dependencies and are host-tested (tests/aga_watchpace_test.c). */
#ifndef AW_WATCHPACE_H
#define AW_WATCHPACE_H

#define AW_WP_TURN_RATE 120.0f      /* degrees a second: a half turn in 1.5 s (the turn keys: 140 round, 150 up and down) */
#define AW_WP_TURN_MIN 30.0f        /* the slowest turn: turn keys set slower still never stall a run */
#define AW_WP_WORDS_PER_SECOND 3    /* the reading pace: 180 words a minute */
#define AW_WP_READ_MIN_MS 1500      /* the shortest reading pause: a one-line box */
#define AW_WP_READ_MAX_MS 15000     /* the longest: a full book page */
#define AW_WP_FOREIGN 2.0f          /* degrees: a view moved further than this between two frames of a turn was turned
                                     * by something else (the server's setangle, the player): the turn ends there */

/* the rate of a turn: RATE, at most KEY (the game's own turn key speed; ignored when not above 0), never below
 * AW_WP_TURN_MIN */
float AW_WpRate(float rate,float key);
/* WANT - FROM in degrees, -180 to 180: the short way round */
float AW_WpAngle(float want,float from);
/* one frame of a turn of VIEW (pitch, yaw) toward WANT over DT seconds, at most PITCH_RATE and YAW_RATE degrees a
 * second each (a rate of 0 or less: at once); 1 when VIEW has reached WANT (set to it exactly), 0 while it goes on */
int AW_WpTurn(float view[2],const float want[2],float pitch_rate,float yaw_rate,double dt);
/* 1 when the view's change FROM -> TO in one frame of DT seconds is more than the rates allow (a turn to make), 0 when
 * it is within them (a walk's own small turns pass as they are) */
int AW_WpBeyond(const float from[2],const float to[2],float pitch_rate,float yaw_rate,double dt);
/* the words in TEXT (N bytes; -1: to its end): runs of characters above the space, between spaces and control codes */
int AW_WpWords(const char *text,int n);
/* the reading pause for WORDS words, in milliseconds: 0 for none, else 1 s for each AW_WP_WORDS_PER_SECOND words,
 * from AW_WP_READ_MIN_MS to AW_WP_READ_MAX_MS */
int AW_WpReadMs(int words);

/* THE ENGINE SIDE (aw_watchpace.c) */
void AW_WatchPaceInit(void);
/* > 0 while the script browser's chain runs (aw_scriptmenu.c, DBG-SCRIPT-MENU-PLAYTHROUGH-76): New Game and a load
 * leave the watch pace on when it is on (a turn under way ends), so a whole main quest in one session keeps its pace */
extern int aw_watchpace_keep;

#endif
