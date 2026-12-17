/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact.h: dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73), the commands a test
 * macro uses to reach a placed person, creature or object and to use it the way a player does:
 *   dbg goto <record id> [N] [walk|run|tp|auto] [path] [noorbit]   dbg goto ref <reference> [walk|run|tp|auto] ...
 *   dbg interact <record id> [N] [walk|run|tp|auto] [path] [noorbit] dbg interact ref <reference> [walk|run|tp|auto] ...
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
 * The view stays level while he walks. Facing it: the one aim point of the automated aims (aw_aimpoint.h,
 * AIM-LEVEL-WALK-CENTRE-MASS-74): a person at three quarters of its drawn height above its feet (its race's height and
 * its own scale: the upper chest, the head in the frame), a creature at the middle of its drawn body, an object at its
 * box's point nearest the eye (aw_interact.c box_aim). Using it (interact): the use key's own command (+aw_use, cl_input.c
 * IN_AWUseDown: every lock, the census office's rule and the scripts' OnActivate as for the key), only when the frame's
 * focus is the target; then what the use changed, watched for a few seconds.
 * The orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, on unless the word noorbit): when the use key's focus from where the
 * face stands is not an object (after the aim points over its box), the run looks for it as a player does: it strafes
 * round it with its own strafe keys, the view held on it (a turn and a tilt, up as well as down), reading the focus as
 * it goes; it stops at a stand every AW_IX_ORBIT_STEP degrees round it, on rings at several distances, and at each one
 * turns the crosshair over its box and a little round its middle, standing and, when it lies lower than the eye,
 * crouched (the player's own sneak key: the eye the view is drawn from, lower, which the use key's focus looks from,
 * aw_move.h AW_MoveEyeDrop). Every stand and stance is said in a line; the use runs at the first that gives the focus.
 * dbg goto ... auto does the same for an object the use key's focus can hold.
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
    int noorbit;               /* noorbit: no orbit round an object the face could not focus (a test's switch) */
} aw_ix_args_t;
/* The words after the command into OUT: [ref NUMBER | ID WORDS [N]] [walk|run|tp|auto] [path] [noorbit], or stop, or
 * status (the way, path and noorbit in any order). A quoted id is one word. 1 when they parse; 0 not (no target, ref
 * without its number, a copy with a reference, a second number, a word after them that is no way of getting there, a
 * way, path or noorbit twice, path with tp: a teleport walks no route). */
int AW_InteractArgs(int argc,char **argv,aw_ix_args_t *out);
const char *AW_InteractHowName(int how);
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_interact.c, engine only): where the player stands, as the debug HUD and the
 * goto lines say it ("map M, Exterior, cell X,Y (Region), local x y z, global x y z, facing W 270 P:19" or "map M,
 * Interior, cell \"C\", local x y z, facing ..."), into OUT (SIZE bytes): the rest's end line and dbg events' box,
 * dialogue and attack lines. 0 and "no game" when no game runs. */
int AW_InteractPlaceWords(char *out,int size);

/* A reference in the other form the engine keeps for an expansion's reference (aw_mwhost.c ref_other_form: master
 * index x 2^22 + number for a script's instance, x 2^20 for the stable one); a base game number is both. */
unsigned long AW_InteractRefOther(unsigned long reference);
/* The placement of REFERENCE (its stable number) in the id table (F at BASE, SIZE bytes; aw_listbox.h AWTI): its
 * number, with the record id that holds it in ID (AW_TP_ID bytes, as the table writes it), that id's first placement
 * (*FIRST) and its count (*COUNT); -1 when no placement is that reference (or the table is bad). Reads the placements
 * in blocks of AW_IX_SCAN rows from the file (nothing allocated), then one id row a step of a binary search. */
#define AW_IX_SCAN 32
long AW_InteractRefFind(FILE *f,long base,long size,unsigned long reference,char *id,long *first,long *count);

/* The point a target is faced at when only its box is known (its race, scale and drawn frame not; the engine's face
 * takes the whole rule, aw_aimpoint.c AW_AimPointOf): the one rule of aw_aimpoint_rules.c. BEING the target's kind,
 * aw_aimpoint.h's numbers: AW_AIMPOINT_PERSON (1) three quarters of a person's height above its feet (the box's
 * bottom; race height 1, scale 1: 24.9 up), AW_AIMPOINT_CREATURE (2) the middle of its box, AW_AIMPOINT_OBJECT (0) the
 * middle of its box; ZMIN..ZMAX its box above ORIGIN (under one unit high: the residents' standing box, 0 to 33.25). */
void AW_InteractAimPoint(const float origin[3],float zmin,float zmax,int being,float out[3]);
/* The player's own view range (cl_input.c CL_AdjustAngles and in_amiga.c, the keys and the mouse: 80 down, 70 up):
 * every automated aim and stand uses all of it, never a narrower limit of its own (DBG-INTERACT-PLACE-POINT-CROUCH-74:
 * a target high above, a flying creature in a fight, a shelf over the head) */
#define AW_IX_VIEW_DOWN 80
#define AW_IX_VIEW_UP 70
/* The view from EYE to AT: *YAW 0..<360 (left as given straight above or below), *PITCH positive looks down, within
 * the view's range (-AW_IX_VIEW_UP..AW_IX_VIEW_DOWN). The distance. */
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
 * level, and the view to the aim point tilts at most AW_IX_TILT_DOWN down or AW_IX_TILT_UP up: the player's whole view
 * range (DBG-INTERACT-PLACE-POINT-CROUCH-74; before, 70 down and 60 up, ten degrees short of it, so a shelf over the
 * head or an object at the feet sent the walk back where a player looks at it; a steeper aim than the range puts the
 * crosshair past it). The eye 32 units over the floor is 32 from an
 * object lying there, so the eye's own distance alone (the walk's stop before) was met only standing on top of it.
 *   OK: a good place.          NEARER: too far on the level (or no good place on this level: the ground may change).
 *   BACK: too steep, over it or right under it, with a good place further back on the level: a step back.
 *   OUT: too steep and no good place on this level at all (more than about the reach less the margin below or above
 *   the eye): not usable from this floor. */
#define AW_IX_REACH_MARGIN 8.0f
#define AW_IX_TILT_DOWN AW_IX_VIEW_DOWN
#define AW_IX_TILT_UP AW_IX_VIEW_UP
#define AW_IX_TILT_DOWN_TAN 5.6712818f   /* tan(80 degrees): no tangent call (mathlib.c's FPU-safe trig only) */
#define AW_IX_TILT_UP_TAN 2.7474774f     /* tan(70 degrees) */
enum {AW_IX_STAND_NEARER,AW_IX_STAND_OK,AW_IX_STAND_BACK,AW_IX_STAND_OUT};
int AW_InteractStand(float flat,float half,float dz,float reach,float stop);
/* The good band on the level of the same rule: *LEAST to *MOST from the aim point (FLAT within it: OK). 0 when there is
 * none on this level (AW_IX_STAND_OUT everywhere). */
int AW_InteractStandBand(float half,float dz,float reach,float stop,float *least,float *most);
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

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74) ----
 * An object the use key's focus does not reach from where the face stands (the Dwemer puzzle box on the open lower board
 * of the Dwemer bookshelf in Arkngthand, Cells of Hollow Hand: from local 850 682 3688, looking NE 067 down 35, the line
 * meets the shelf's side 11 short of it; from local 845 693 3688, looking E 088 down 34, the focus is the box and it is
 * taken). The run looks for it as a player does: round it on rings (the first where the face stood, then further out
 * where the view to it is shallower, then nearer in), a stand every AW_IX_ORBIT_STEP degrees, reached by the strafe keys
 * with the view held on it and the focus read on the way; at each stand the crosshair positions of AW_InteractSweepPoint,
 * standing and, when the aim point lies lower than the standing eye, crouched (the sneak stance's lower eye). */
#define AW_IX_ORBIT_STEP 30             /* degrees round it from one stand to the next */
#define AW_IX_ORBIT_STANDS 12           /* stands on a ring: once round it */
#define AW_IX_ORBIT_RINGS 3
#define AW_IX_ORBIT_RING_APART 4.0f     /* a ring this near another one is the same ring */
#define AW_IX_ORBIT_REACHED 2.0f        /* a stand is reached this near (units: along the ring and in or out) */
#define AW_IX_ORBIT_CARROT 10.0f        /* degrees: the strafe steers to the point this far on along the ring */
#define AW_IX_ORBIT_SECONDS 180.0       /* the whole orbit at most; then it ends, said so */
#define AW_IX_SWEEP 9                   /* crosshair positions at a stand, in each stance */
#define AW_IX_SWEEP_TAN 0.0349208f      /* "a little" round its middle: a turn or a tilt of two degrees (tan 2) */
/* A ring round its middle CENTRE (on the level) of radius RADIUS[RING], its stands counted in steps of
 * AW_IX_ORBIT_STEP degrees from where it starts (U0: the way from the middle to there), + to the player's right as he
 * faces it (the strafe right key; counterclockwise seen from above). Number 0 first (where the ring starts: where the
 * player stands on the first ring, the same way out on the others), then one step to SIDE, one step the other way and
 * on that way round to the stand before the first side's (once round), each walked to from the one before; a way the
 * strafe could not go on (AW_InteractOrbitMoved with 0) is given up, and the stands left are taken from the first
 * side's on. */
typedef struct {
    float centre[2],u0[2];
    float radius[AW_IX_ORBIT_RINGS];
    int rings,ring;
    int side;                   /* +1 the right first, -1 the left */
    int phase;                  /* 0 the ring's start, 1 the first side's step, 2 the other way, 3 the first side on, 4 done */
    int lo,hi;                  /* the steps reached round the ring */
    int blocked[2];             /* the way given up: [0] the right, [1] the left */
    int target;                 /* the step being walked to */
    int stands;                 /* stands reached, every ring */
} aw_ix_orbit_t;
/* The rings round an object from FLAT (the level distance from its middle to the player now), its good band LEAST..MOST
 * on the level (AW_InteractStandBand) and NEAREST (the least the player's box beside its box allows): the first FLAT
 * kept within the band, then MOST less 2 (further out, the view shallower) and LEAST plus 2 (nearer in, not under
 * NEAREST), each only AW_IX_ORBIT_RING_APART from the rings before it. The count, 0 with no band. */
int AW_InteractOrbitRings(float flat,float least,float most,float nearest,float radius[AW_IX_ORBIT_RINGS]);
/* The orbit round CENTRE from FROM (the player's place on the level), the RINGS radii of AW_InteractOrbitRings, SIDE
 * first (AW_InteractOrbitFirstSide) */
void AW_InteractOrbitStart(aw_ix_orbit_t *o,const float centre[2],const float from[2],const float *radius,int rings,
                           int side);
/* The next stand of the ring now: 1 and *STEP; 0 the ring is done (every stand reached, or no way left to strafe). */
int AW_InteractOrbitNext(aw_ix_orbit_t *o,int *step);
/* The walk to the stand of AW_InteractOrbitNext ended: REACHED 1 there, 0 the strafe stalled (that way is given up; the
 * ring's own start not reached: the ring is given up). */
void AW_InteractOrbitMoved(aw_ix_orbit_t *o,int reached);
/* The next ring, starting the same way out as the player at FROM: 1, 0 none left. */
int AW_InteractOrbitNextRing(aw_ix_orbit_t *o,const float from[2]);
/* Stand STEP of the ring now, on the level */
void AW_InteractOrbitStandAt(const aw_ix_orbit_t *o,int step,float out[2]);
/* The first side: the one whose first stand's line to its middle stops less short (RIGHT_SHORT, LEFT_SHORT: how far
 * short, 0 clear); the right on a tie. +1 the right, -1 the left. */
int AW_InteractOrbitFirstSide(float right_short,float left_short);
/* Degrees round CENTRE from FROM to TO, + to the right (counterclockwise seen from above), -180..180: the strafe's
 * progress round it, summed each frame */
float AW_InteractTurned(const float centre[2],const float from[2],const float to[2]);
/* The strafe round it: the player at POS (on the level) facing along FACING (on the level, any length; the view held on
 * its middle), LEFT degrees still to go round CENTRE (+ to the right) on a ring of RADIUS: the forward and the strafe
 * right moves (*FORWARD, *SIDE, -1..1 of each key's speed, together at most 1) toward the point AW_IX_ORBIT_CARROT
 * degrees on along the ring (the stand itself when nearer), in or out to the ring on the way; slower within 8 units of
 * the stand. The distance still to go (along the ring and in or out to it). */
float AW_InteractOrbitKeys(const float centre[2],float radius,const float pos[2],const float facing[2],float left,
                           float *forward,float *side);
/* A crosshair position at a stand: K 0 the middle of its box LO..HI, 1..4 the aim points over it (AW_InteractAimTry),
 * 5..8 a little above, below, left and right of its middle seen from EYE (a turn or a tilt of two degrees, kept within
 * the box). With no box (LO == HI, its placed point): K 0 the point, 1..4 two degrees round it, 5..8 four. 0 past the
 * last (OUT untouched). */
int AW_InteractSweepPoint(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]);
const char *AW_InteractSweepName(int k);
/* 1 when crouching may help: the aim point AIM_Z lower than the standing eye EYE_Z */
int AW_InteractCrouchHelps(float aim_z,float eye_z);
/* One try of the orbit, as its line says it */
typedef struct {
    int stand,ring,step;        /* the stand (1 the first), its ring (1 the first), its steps round from the ring's start */
    float radius;               /* the ring's distance from its middle, on the level */
    int crouched;               /* 0 standing, 1 crouched */
    int position;               /* the crosshair position (AW_InteractSweepName), -1 while strafing */
    float yaw,pitch;            /* the view (pitch positive looks down) */
    const char *focus;          /* what the use key's focus was ("it" when the object) */
} aw_ix_try_t;
/* "orbit stand 3 of ring 1 (30 degrees to the left of where the ring starts, 31 from its middle), crouched, the
 * crosshair on a little above its middle, facing E 088 P:34: the focus is it" */
int AW_InteractTryWords(const aw_ix_try_t *t,char *out,int size);
/* A view as the debug HUD writes it (aw_hud.c: +Y north, yaw 0 east, the tilt P positive looking down): "E 088 P:34" */
int AW_InteractViewWords(float yaw,float pitch,char *out,int size);

/* What a use changed. The screen by the remote console's names (aw_remote.c screen_name, AW_RemoteScreen). */
enum {AW_IX_SCREEN_GAME,AW_IX_SCREEN_DIALOGUE,AW_IX_SCREEN_CONTAINER,AW_IX_SCREEN_BOOK,AW_IX_SCREEN_MESSAGEBOX,
      AW_IX_SCREEN_OTHER};
int AW_InteractScreen(const char *name);
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: one of the player's active magic effects as the watch sees it (aw_effects.h
 * aw_effect_info_t): its number 0..142, the attribute or skill it names (-1 none), its source (the spell's row, an
 * item's), its magnitude and the seconds it has left (below 0: constant) */
#define AW_IX_FX 32           /* the player's effects at most (aw_effects.h AW_EFFECTS_PLAYER) */
typedef struct {short effect,arg;int source;float magnitude,left;} aw_ix_fx_t;
/* one look at the game: the screen, the scene (AW_InteractHash of its name), whether a load is on, the carried count
 * of the target's id (-1: not an item), the target taken or disabled, the movers away from their start, a hinged
 * door's pose (1 open, 0 closed, -1 not one), the count of notice lines shown so far (a line with no speaker in the
 * notice box: a script's MessageBox without buttons, which the original shows as a fading notice, not a window; aw_ui.c
 * AW_UINoticeLatest), and the player's active magic effects (FX_COUNT of them in FX) */
typedef struct {int screen;unsigned long scene;int loading;long items;int gone,movers,door;
                unsigned long notices;int fx_count;aw_ix_fx_t fx[AW_IX_FX];} aw_ix_seen_t;
unsigned long AW_InteractHash(const char *text);
/* The changes from BEFORE to NOW as bits, in the order they are told (AW_InteractMain): the scene, a window, the
 * item, a mover, a hinged door, a message box, a notice, a magic effect on the player. Nothing while NOW is loading. */
enum {AW_IX_DOOR_USED=1,AW_IX_DIALOGUE=2,AW_IX_CONTAINER=4,AW_IX_BOOK=8,AW_IX_ITEM=16,AW_IX_LEVER=32,AW_IX_OPENED=64,
      AW_IX_CLOSED=128,AW_IX_MESSAGE=256,AW_IX_NOTICE=512,AW_IX_EFFECT=1024,AW_IX_OUTCOMES=11};
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the quiet changes, a notice and a magic effect on the player: told as the
 * outcome only when nothing else changed by the watch's end, never ending the watch nor starting its settling time, so a
 * window, a door's load or an item that comes after them is still the outcome; with another outcome they follow it
 * after "also", the notice with its text and the effect with its name */
#define AW_IX_QUIET (AW_IX_NOTICE|AW_IX_EFFECT)
unsigned AW_InteractChanges(const aw_ix_seen_t *before,const aw_ix_seen_t *now);
/* the first of BITS in that order (0 none) and its words ("dialogue opened", "door used", "lever moved", "notice",
 * "magic effect on the player", ...) */
unsigned AW_InteractMain(unsigned bits);
const char *AW_InteractOutcome(unsigned bit);
/* 1 when BITS hold a change that ends the watch (a window over the game: at once; another scene: once it has settled
 * AW_IX_SETTLE_SECONDS, aw_interact.c used_frame) */
int AW_InteractFinal(unsigned bits);
/* The effects of NOW that are new since BEFORE: no entry of BEFORE with the same effect, attribute or skill and source
 * whose seconds left are at least NOW's (the same spell cast again has its whole time again: new). Their indexes in
 * NOW->fx into WHICH (MAX at most; WHICH may be NULL); how many. */
int AW_InteractNewEffects(const aw_ix_seen_t *before,const aw_ix_seen_t *now,int *which,int max);
/* An effect's words for the done line: the record's NAME with the attribute or skill ARG it names in place of the
 * record's word for it, as the original's spell windows write it ("Fortify Attribute" and Speed: "Fortify Speed";
 * aw_spelllist_rules.c effect_name), "effect N" without a name; its magnitude in whole points when it has one, and
 * "for N s" (the seconds it has left) or "constant": "Fortify Speed 10 for 180 s". The length written. */
int AW_InteractEffectWords(int effect,const char *name,const char *arg,float magnitude,float left,char *out,int size);
/* A notice's text for the done line: at most AW_IX_NOTICE_TEXT characters of TEXT, its line breaks as spaces, cut
 * with "..." when longer. The length written. */
#define AW_IX_NOTICE_TEXT 160
int AW_InteractNoticeWords(const char *text,char *out,int size);
/* the watch: how long after the use a first change is waited for, and how long the other changes after it */
#define AW_IX_WATCH_SECONDS 4.0
#define AW_IX_SETTLE_SECONDS 0.75
/* INTERACT-DOOR-WINDOW-LONG-FRAME-74: the watch for a first change counts the game's time, not the clock's: each
 * frame at most AW_IX_FRAME_CAP of it (the host's own longest step, host.c Host_FilterTime). One long frame (a
 * script tick of seconds in the frame of the use, 4.3 s on a 64 MB replay) then never spends the watch before the
 * change the use starts, a door's load, can be seen. AW_InteractWatchStep: the part of a frame's clock time
 * SECONDS the watch counts. */
#define AW_IX_FRAME_CAP 0.1
double AW_InteractWatchStep(double seconds);

/* ---- aw_interact.c, the engine's half ---- */
void AW_InteractInit(void);

#endif
