/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact.h: dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73), the commands a test
 * macro uses to reach a placed person, creature or object and to use it the way a player does:
 *   dbg goto <record id> [N] [walk|run|tp|auto]      dbg goto ref <reference> [walk|run|tp|auto]
 *   dbg interact <record id> [N] [walk|run|tp|auto]  dbg interact ref <reference> [walk|run|tp|auto]
 *   dbg goto stop | status                            (dbg interact stop | status: the same)
 * The target is one placed reference: the record id's placement N (the id table id1/tp-ids.lut, as dbg tp id reads it)
 * or the reference itself (its stable number, the debug HUD's "source ref"). It must be in the game now (a person or
 * creature alive in its scene, an object not taken or disabled), else the run ends "missing reference".
 * Getting there: walk (the default) and run hold the player's own forward key toward it in a straight line, the view
 * turned to it, as the movement keys and the mouse would (cl_input.c's move hook): collision, locks and every window
 * stop him as they stop a player; it never crosses into another scene (a route through doors is DBG-PATHFIND-73).
 * tp is the debug teleport of dbg tp id (in reach of it, facing it); auto walks where the straight walk reaches it and
 * takes the teleport from where the walk stopped (or at once when it is in another scene). Every end line names the
 * run's kind: "full gameplay" (walked) or "teleport-assisted".
 * Facing it: a person or creature at AW_IX_FACE_SHARE of its height above its feet (the upper chest: the head in the
 * frame), an object at the middle of its box. Using it (interact): the use key's own command (+aw_use, cl_input.c
 * IN_AWUseDown: every lock, the census office's rule and the scripts' OnActivate as for the key), only when the frame's
 * focus is the target; then what the use changed, watched for a few seconds.
 * Lines (machine-readable; a macro waits for "goto: done" or "interact: done"): "goto: start ...", "goto: cell ...",
 * "goto: walk stopped ...", "goto: reached ...", then one "goto: done: reached ..." or "goto: done: failed: REASON: ...";
 * interact adds "interact: use ..." and ends with "interact: done: OUTCOME: ..." or "interact: done: failed: REASON: ...".
 * Every one of them names the place: the map, Interior or Exterior, the cell, the local (and global) XYZ, the facing.
 * The rules below have no engine dependencies and are host-tested (tests/aga_goto_test.c); aw_interact.c is the engine's
 * half. Off (nothing running) the frame costs one pointer test in the move hook (aw_debug.c walkto_move). */
#ifndef AW_INTERACT_H
#define AW_INTERACT_H

#include <stdio.h>

/* how the player gets there (the command's last word; walk when none) */
enum {AW_IX_WALK,AW_IX_RUN,AW_IX_TP,AW_IX_AUTO,AW_IX_HOWS};
/* what the words ask for */
enum {AW_IX_GO=1,AW_IX_STOP,AW_IX_STATUS};
#define AW_IX_ID 64
typedef struct {
    int verb;                  /* AW_IX_GO, AW_IX_STOP, AW_IX_STATUS */
    char id[AW_IX_ID];         /* the record id's words, one space between them ("" with a reference) */
    unsigned long reference;   /* ref N: the placed reference (0: by the record id) */
    long copy;                 /* N: the id's placement (0: not given) */
    int how;                   /* AW_IX_* */
    int path;                  /* path: the way over the path grids (aw_pathfind.h; DBG-PATHFIND-73) */
} aw_ix_args_t;
/* The words after the command into OUT: [ref NUMBER | ID WORDS [N]] [walk|run|tp|auto] [path], or stop, or status
 * (the way and path in either order). A quoted id is one word. 1 when they parse; 0 not (no target, ref without its
 * number, a copy with a reference, a second number, a word after them that is no way of getting there, a way or path
 * twice, path with tp: a teleport walks no route). */
int AW_InteractArgs(int argc,char **argv,aw_ix_args_t *out);
const char *AW_InteractHowName(int how);

/* A reference in the other form the engine keeps for an expansion's reference (aw_mwhost.c ref_other_form: master
 * index x 2^22 + number for a script's instance, x 2^20 for the stable one); a base game number is both. */
unsigned long AW_InteractRefOther(unsigned long reference);
/* The placement of REFERENCE (its stable number) in the id table (F at BASE, SIZE bytes; aw_listbox.h AWTI): its
 * number, with the record id that holds it in ID (AW_TP_ID bytes, as the table writes it), that id's first placement
 * (*FIRST) and its count (*COUNT); -1 when no placement is that reference (or the table is bad). Reads the placements
 * in blocks of AW_IX_SCAN rows from the file (nothing allocated), then one id row a step of a binary search. */
#define AW_IX_SCAN 32
long AW_InteractRefFind(FILE *f,long base,long size,unsigned long reference,char *id,long *first,long *count);

/* The point a target is faced at. BEING 1 (a person or creature): AW_IX_FACE_SHARE of its height above its feet, the
 * upper chest (the head is in the frame); ZMIN..ZMAX its box above ORIGIN (under one unit high: AW_IX_STANDING, the
 * residents' standing box). BEING 0 (an object): the middle of that box. */
#define AW_IX_FACE_SHARE 0.75f
#define AW_IX_STANDING 33.25f
void AW_InteractAimPoint(const float origin[3],float zmin,float zmax,int being,float out[3]);
/* The view from EYE to AT: *YAW 0..<360 (left as given straight above or below), *PITCH positive looks down, within
 * -70..80 (the view's range). The distance. */
float AW_InteractView(const float eye[3],const float at[3],float *yaw,float *pitch);

/* The straight walk's verdict a frame. DISTANCE: from the eye to the aim point, less its half width (dbg tp id's
 * AW_TpReach); STOP: close enough; CLEAR: the line from the eye to it is open. ARRIVED: within STOP and clear. STALLED:
 * no gain of AW_IX_STALL_GAIN units for AW_IX_STALL_SECONDS. TOO_LONG: walking for AW_IX_WALK_SECONDS. NOW: seconds. */
#define AW_IX_STALL_SECONDS 1.5
#define AW_IX_STALL_GAIN 8.0f
#define AW_IX_WALK_SECONDS 90.0
enum {AW_IX_GOING,AW_IX_ARRIVED,AW_IX_STALLED,AW_IX_TOO_LONG};
typedef struct {double started,best_at;float best;int judged;} aw_ix_walk_t;
void AW_InteractWalkStart(aw_ix_walk_t *w,double now);
int AW_InteractWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now);

/* Where the player may stand to use it (INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74), judged from where he stands. FLAT: the
 * level distance from the eye to the aim point; HALF: its half width (0 not measured); DZ: the aim point's height over
 * the eye (below: negative); REACH: the use reach; STOP: the walk's stop. A place is good when the eye is within REACH
 * less AW_IX_REACH_MARGIN of it (dbg tp id's AW_TpReach: FLAT less HALF, then with DZ), at most STOP from its box on the
 * level, and the view to the aim point tilts at most AW_IX_TILT_DOWN down or AW_IX_TILT_UP up (the view's range is 80
 * down and 70 up; a steeper aim puts the crosshair past a low target). The eye 32 units over the floor is 32 from an
 * object lying there, so the eye's own distance alone (the walk's stop before) was met only standing on top of it.
 *   OK: a good place.          NEARER: too far on the level (or no good place on this level: the ground may change).
 *   BACK: too steep, over it or right under it, with a good place further back on the level: a step back.
 *   OUT: too steep and no good place on this level at all (more than about the reach less the margin below or above
 *   the eye): not usable from this floor. */
#define AW_IX_REACH_MARGIN 8.0f
#define AW_IX_TILT_DOWN 70
#define AW_IX_TILT_UP 60
#define AW_IX_TILT_DOWN_TAN 2.7474774f   /* tan(70 degrees): no tangent call (mathlib.c's FPU-safe trig only) */
#define AW_IX_TILT_UP_TAN 1.7320508f     /* tan(60 degrees) */
enum {AW_IX_STAND_NEARER,AW_IX_STAND_OK,AW_IX_STAND_BACK,AW_IX_STAND_OUT};
int AW_InteractStand(float flat,float half,float dz,float reach,float stop);
/* The aim points over an object's measured box LO..HI seen from EYE, tried in turn while the use key's focus is not the
 * target (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the skill book on the lighthouse's floor shows only its strip in front of
 * the bench; its middle lies under the bench's edge, behind the paper on it), as a player moves the crosshair over what
 * shows of it: 0 the middle, 1 the middle of the side facing the eye most on the level, 2 the near corner, 3 the middle
 * of the other near side, 4 the middle of its top; each AW_IX_AIM_INSET inside the box (half its size at most), at the
 * box's middle height but for the top. 0 for K past the last (OUT untouched). */
#define AW_IX_AIM_TRIES 5
#define AW_IX_AIM_INSET 1.5f
int AW_InteractAimTry(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]);
const char *AW_InteractAimTryName(int k);

/* What a use changed. The screen by the remote console's names (aw_remote.c screen_name, AW_RemoteScreen). */
enum {AW_IX_SCREEN_GAME,AW_IX_SCREEN_DIALOGUE,AW_IX_SCREEN_CONTAINER,AW_IX_SCREEN_BOOK,AW_IX_SCREEN_MESSAGEBOX,
      AW_IX_SCREEN_OTHER};
int AW_InteractScreen(const char *name);
/* one look at the game: the screen, the scene (AW_InteractHash of its name), whether a load is on, the carried count
 * of the target's id (-1: not an item), the target taken or disabled, the movers away from their start, a hinged
 * door's pose (1 open, 0 closed, -1 not one) */
typedef struct {int screen;unsigned long scene;int loading;long items;int gone,movers,door;} aw_ix_seen_t;
unsigned long AW_InteractHash(const char *text);
/* The changes from BEFORE to NOW as bits, in the order they are told (AW_InteractMain): the scene, a window, the
 * item, a mover, a hinged door, a message box. Nothing while NOW is loading. */
enum {AW_IX_DOOR_USED=1,AW_IX_DIALOGUE=2,AW_IX_CONTAINER=4,AW_IX_BOOK=8,AW_IX_ITEM=16,AW_IX_LEVER=32,AW_IX_OPENED=64,
      AW_IX_CLOSED=128,AW_IX_MESSAGE=256,AW_IX_OUTCOMES=9};
unsigned AW_InteractChanges(const aw_ix_seen_t *before,const aw_ix_seen_t *now);
/* the first of BITS in that order (0 none) and its words ("dialogue opened", "door used", "lever moved", ...) */
unsigned AW_InteractMain(unsigned bits);
const char *AW_InteractOutcome(unsigned bit);
/* 1 when BITS hold a change that ends the watch (a window over the game: at once; another scene: once it has settled
 * AW_IX_SETTLE_SECONDS, aw_interact.c used_frame) */
int AW_InteractFinal(unsigned bits);
/* the watch: how long after the use a first change is waited for, and how long the other changes after it */
#define AW_IX_WATCH_SECONDS 4.0
#define AW_IX_SETTLE_SECONDS 0.75

/* ---- aw_interact.c, the engine's half ---- */
void AW_InteractInit(void);

#endif
