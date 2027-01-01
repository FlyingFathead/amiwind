/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact.c: dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73), the engine's half
 * of aw_interact.h (its rules: aw_interact_rules.c). The commands aw_goto and aw_goto_use take the words, find the one
 * placed reference (id1/tp-ids.lut, as dbg tp id), and leave the rest to a frame function that runs from the move hook
 * (aw_debug.c walkto_move, every frame the client sends a move, a window over the game and the paused world included);
 * the hook's pointer is NULL while nothing runs, so off the frame costs that one test.
 * The stages: KEYS (the console closed, the scene in play; the target checked: in this scene, in the game now), WALK
 * (the player's own forward key and view turned to it, a straight line, judged each frame: arrived, stalled, too long),
 * TP (dbg tp id's teleport to that placement; its end awaited: AW_TpIdBusy), FACE (the view on its aim point a few
 * frames, so the frame's focus is computed from it), then for goto the end, for interact the focus checked and the use
 * key's own command (+aw_use), USED (what the use changed, AW_InteractChanges, until a window opens, another scene is
 * in play, the changes settle, or AW_IX_WATCH_SECONDS pass). A debug aid: no game state is written but what the
 * player's own keys write (and the teleport, said so in every line of a teleport-assisted run).
 * With the word path (DBG-PATHFIND-73) the walk follows the scene's path grids (aw_pathfind.h, aw_pathfind.c): the
 * route is planned at the KEYS stage, ROUTE walks its points one by one by the same keys (the view turned to each,
 * the strafe keys' move aside for a person or creature in the way, once round a blocked link), then the WALK stage
 * takes the last stretch straight to the target. Outdoors the cells without a grid are passed over and the grids of
 * the others used; none with a grid: straight toward the target, as toward another map (MSQ-FULL-GAMEPLAY-NO-
 * SHORTCUTS-75). No grid in the room: no route, named (auto: the teleport). Every done line ends with the route's
 * kind: straight, grid (the points walked), teleport or teleport fallback.
 * OVER THE MAP BORDERS (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a target placed in the open world on another map, the
 * player outdoors, is walked to (walk, run and auto; aw_interact.h AW_InteractFarWay): its place converted into the
 * scene's units (the conversion holds past the scene's ground), the route planned toward it (a long way one window of
 * 4 x 4 cells at a time, aw_pathfind.h AW_RouteWindowGoal), else FAR walks straight toward it, until the engine's own
 * handoff at the map border loads the next map (aw_scene.c AW_SceneTick, as for a player: his place, view and speed
 * kept). CROSS waits for that map, checks it is the handoff (outdoors, his place kept: AW_InteractCrossVerdict; a room
 * or a jump ends the run by name, a refused handoff too) and the KEYS stage plans again from there. A run to a target
 * of this scene crosses the same way when its walk takes it over a border. Only tp and auto ever teleport.
 * ORBIT (DBG-INTERACT-PLACE-POINT-CROUCH-74; interact, and goto ... auto, on an object the use key's focus can hold,
 * unless the word noorbit): when the face's focus is not the object after its aim points, the run goes round it as a
 * player does (aw_interact.h "the orbit"): on rings round its middle, a stand every AW_IX_ORBIT_STEP degrees, reached by
 * the strafe keys with the view held on it (turned and tilted, up as well as down) and the focus read on the way; at
 * each stand the crosshair over its box and a little round its middle (AW_InteractSweepPoint), standing and, where it
 * lies lower than the eye, crouched by the player's own sneak key (the use key's focus looks from the drawn eye, lower
 * while sneaking: aw_move.h AW_MoveEyeDrop). Every try is a line; where the focus is it, the FACE stage holds the view
 * there and uses it. The stance he had is put back at every end. */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_listbox.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_activate.h"
#include "aw_state.h"
#include "aw_hinged_door.h"
#include "aw_actor_clip.h"
#include "aw_exec.h"
#include "aw_security.h"      /* the focused door's reference: AW_SceneAimedLoadDoor, AW_HingedDoorAimed */
#include "aw_interact.h"
#include "aw_aimpoint.h"     /* the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74) */
#include "aw_pathfind.h"     /* the path grid route (DBG-PATHFIND-73) */
#include "aw_move.h"         /* the sneak stance and its drawn eye (DBG-INTERACT-PLACE-POINT-CROUCH-74) */
#include "aw_effects.h"      /* the player's active magic effects (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
#if AW_IX_FX!=AW_EFFECTS_PLAYER   /* MAGIC-ACTIVE-EFFECTS-CAP-32-75 */
#error A look at the game must hold every effect the player can have
#endif
#include "aw_statswin.h"     /* the attribute and skill names an effect's words take */
#include "aw_actors.h"       /* a being a script moved: its change row (DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75) */
#include "aw_story.h"        /* the use key's own gate: a script's DisablePlayerControls (DBG-INTERACT-FIND-LADDER-75) */
#include "aw_route_rules.h"  /* the waypoint file's lines (DBG-READMAP-ROUTE-77) */
#include "aw_route.h"        /* dbg writemap: the goto's lines into the trail (DBG-WRITEMAP-ROUTE-77) */
#include "aw_remote.h"       /* the remote folder, where a session's waypoint files are (DBG-READMAP-ROUTE-77) */
#include "aw_drown.h"        /* a room's water surface, a waypoint walk's swim (AWPOINT-FOLLOWGROUND-77) */
#include "aw_routenet.h"     /* the validated stretches, a stalled walk's recovery (GOTO-VALIDATED-ROUTE-RECOVERY-77) */
#include "aw_roadplan.h"     /* the roads between them, a far walk's plan (WALK-STUCK-NEAREST-ROAD-77) */
#include "aw_tryalloc.h"     /* ... its one block, an allocation that can say no */
#include "aw_fastrelease.h"  /* WALK-STUCK-NEAREST-ROAD-77: the largest free block, for the line of a plan's */
#include "aw_menudelay.h"    /* the step executor's clocks held during a fight back's hold (PLAYTHROUGH-HEALTH-CHECK-REST-77) */
int AW_FightEdgeAhead(edict_t *p,float x,float y,float most);   /* aw_fight.h: a ledge that way (WALK-FALLS-OFF-RAMP-EDGE-78) */

int AW_SceneStarting(void);                                   /* aw_scene.c */
/* GOTO-VALIDATED-ROUTE-RECOVERY-77: the fight that holds the recovery (aw_combat.c; aw_combat.h is keyed by the CHIM
 * world stage, so its callers declare these) */
int AW_PlayerInCombat(void);
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference);
int AW_CombatFighterEdicts(struct edict_s **out,int max);
struct edict_s *AW_CombatTargetOf(struct edict_s *e,int *fights_player);
int AW_CombatActorState(struct edict_s *e);
extern int com_fopen_buffer;   /* aw_fopenbuf.c: the buffer of the next COM_FOpenFile (0: 16 KiB) */
/* aw_ui.c: the count of notice lines shown so far and the newest one's text (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
const char *AW_UINoticeLatest(unsigned long *count);
float AW_ActivateDistance(void);                              /* aw_inventory.c: the activation reach of a thing */
extern float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);   /* aw_placed.c */
int AW_CombatSlotState(edict_t *e,float *health);             /* aw_combat.c: 2 dead */
int AW_DialWindowActive(void);
/* whose the open window is, and how the last load started (DBG-INTERACT-FIND-LADDER-75, aw_interact.h "the proof") */
struct edict_s *AW_DialWindowSpeaker(void);                   /* aw_dialwin.c */
unsigned AW_CStripReference(void);                            /* aw_cstrip.c */
unsigned AW_ReaderReference(void);                            /* aw_reader.c */
const char *AW_SceneLoadVia(void);                            /* aw_scene.c */
void AW_RemotePath(char *out,int size,const char *name);      /* aw_remote.c: NAME in the remote folder */
/* aw_script.c: a library file's name under awdbg/ as the image stores it (DBG-READMAP-ROUTE-77) */
int AW_ScriptImageName(const char *name,char *out,int size);
int AW_WorldContains(const char *name,const float *local);   /* aw_world.c: inside the map's terrain */
int AW_TpIdBusy(unsigned long *runs);                         /* aw_tpplaces.c: dbg tp id has not arrived yet */
/* aw_scene.c (MSQ-ASSISTED-LANE-75): dbg tp X Y Z's runs so far in *RUNS; 1: the last one was refused */
int AW_SceneTpRefused(unsigned long *runs);
unsigned AW_PlacedAimReference(void);                         /* aw_inventory.c: the aimed placed row's reference */
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);   /* aw_inventory.c: a placed-list item */
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]);      /* aw_inventory.c: the focus's own box */
const char *AW_PlacedAimName(void);                           /* aw_inventory.c: the aimed placed row's name */
int AW_DoorFocus(unsigned reference,int *level);              /* aw_hinged_door.c: bit 1 locked */
int AW_MwscriptSpeakerDisposition(const char *record,unsigned long reference,int fallback);   /* aw_mwhost.c */
int AW_PlacedFocusHolds(unsigned reference);                  /* aw_inventory.c: the use key's focus can hold it */
/* aw_scene.c: the focus as the use key would find it from another spot (the player put back) */
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor);
float AW_SceneUseExtra(void);   /* aw_scene.c: what the player's Telekinesis adds to the use's reach now */
/* aw_opening.c: the object the use key's opening rule holds from the player's eye along a view (NULL his own view: the
 * courtyard barrel); the use key asks it before the scene's focus (cl_input.c IN_AWUseDown) */
unsigned AW_OpeningFocusReference(const float *view);
extern int con_asked_reply;                                   /* console.c: printed with the debug text off too */
extern int (*aw_combat_input_locked)(void);   /* aw_intro.c, set by aw_combat.c: knocked down or out, or paralysed */
void (*aw_interact_frame)(usercmd_t *cmd);                    /* aw_debug.c walkto_move calls it; NULL: nothing runs */
/* cl_input.c IN_AWUseDown asks it first while it is set (DBG-INTERACT-FIND-LADDER-75, the send check): 0 drops the key */
extern int (*aw_use_gate)(void);
float AW_CombatPlayerFatigue(float *maximum);   /* aw_combat.c (aw_combat.h): the jump's fatigue, before and after */

static const char ids_path[]="tp-ids.lut";
#define IX_TALK_STOP 48      /* the walk to a person or creature stops this close (eye to its box) */
#define IX_THING_STOP 56      /* ... to an object, at most (and within its use reach) */
#define IX_KEYS_WAIT 60.0     /* seconds the run waits for the game to get the keys */
#define IX_JOIN_WAIT 3.0      /* seconds a person or creature of this scene may take to join it (aw_actors.c) */
#define IX_TP_WAIT 120.0      /* seconds the teleport may take, its load included */
#define IX_SETTLE 0.5         /* seconds after the teleport before the target is looked at */
#define IX_FACE_FRAMES 3      /* frames the view rests on the aim point before the focus is read */
#define IX_FACE_SECONDS 0.25
#define IX_PICK_MAX 512       /* an id's placements looked through for the one in this scene */
#define IX_DOWN_WAIT 60.0     /* seconds the run waits for the player to get up (knocked down or out, or paralysed) */
#define IX_PLANS_MAX 64       /* route plans a run makes at most (one per window and map border) */
#define IX_DETOURS_MAX 4      /* route links a run leaves out at most (DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75) */
#define IX_BACKOUTS 3         /* back-outs out of a pocket a run takes at most (WALK-WEDGED-BALMORA-CAIUS-77) */
#define IX_PERSON_PLANS 8     /* plans again to a person or creature that walked on (SHIP-GUARD-FOLLOW-STOPS-BELOW-78) */
#define IX_PLAN_GAIN 256.0f   /* a window's plan again only when the last one brought it this much nearer (flat) */
/* ROUTE-SWITCH-PRESS-77: a waypoint walk's USE waits, the player standing, until no scripted mover has moved for
 * IX_MOVERS_STILL s of the game's time (what the switch set going stands still: Ghostgate's portcullis rises for 3 s,
 * Morrowind.esm GG_OpenGate1 and GG_OpenGate2), IX_MOVERS_WAIT s at most (that gate stays up until 18 s after the press) */
#define IX_MOVERS_STILL 1.0
#define IX_MOVERS_WAIT 10.0
enum {IX_OFF,IX_KEYS,IX_WALK,IX_TP,IX_FACE,IX_USED,IX_ROUTE,IX_ORBIT,IX_FLYPLAN,IX_FLY,IX_FAR,IX_CROSS,
      IX_SIDE,IX_JUMP,IX_MAGIC,IX_MOVERS,IX_DOOR,IX_LOCAL,IX_RECOVER};
static const char *const stage_words[]={"off","waiting for the game","walking","teleporting","facing it","watching the use",
                                         "walking the path grid route","going round it for the use key's focus",
                                         "choosing the flight's route","flying",
                                         "walking toward its map","at the map border, the next map loading",
                                         "going half round it for the use key's focus","jumping for the use key's focus",
                                         "using his own magic for it",
                                         "waiting for what the switch set going to stand still",   /* ROUTE-SWITCH-PRESS-77 */
                                         "opening a door in the way","planning or walking the local route",
                                         /* GOTO-VALIDATED-ROUTE-RECOVERY-77 */
                                         "recovering along a validated stretch"};
#define IX_LR_APPROACH 32.0f
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the step off a ledge (drop_frame): walking to its top and off it, in the air; the
 * top and the landing counted reached this near on the level (or passed along the drop) */
enum {IX_DROP_NONE,IX_DROP_STEP,IX_DROP_AIR};
#define IX_DROP_OVER 2.0f
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: a point more than the player's height above or below him (33.25, the box), and what
 * the slope between gives, is on another floor */
#define IX_SPOT_FLOOR (2*AW_LR_LEVEL)  /* a way off the grid this long or longer is planned as a local route (aw_localroute.h) */
#define IX_FLY_PLAN_STEP 4    /* flight routes traced a frame while one is chosen (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75) */
#define IX_FLY_CLEAR 2.0f     /* the flight's end this far over the target's feet beyond the player's own eye height */
/* the orbit's own steps: the strafe to a stand, the crosshair positions there, the sneak key's change of stance */
enum {ORB_NONE,ORB_MOVE,ORB_SWEEP,ORB_STANCE,ORB_DONE};
#define IX_STANCE_WAIT 1.5    /* seconds the sneak key may take to change the stance */
#define IX_STANCE_EASE 0.25   /* then the drawn eye's ease (view.c SNEAK_EASE, .2 s) */
#define IX_ORBIT_QUIET 0.5    /* seconds the strafe reads no focus after the face found it was not it there */
/* the way a run took, for its done line: straight (the walk), grid (the path grid route), none (a path run with no
 * route), the teleport asked for, or the teleport after the walk could not get there (auto) */
enum {IX_RK_STRAIGHT,IX_RK_GRID,IX_RK_NONE};
static const char *const kind_words[AW_TPI_KINDS]={"thing","person","creature","container","door","activator","light",
                                                  "item","levelled spawn point"};
static const char *const layer_words[5]={"base game","Tribunal","Bloodmoon","another master","the stats gym's own"};
#define IX_LAYER_GYM 4   /* no layer of the id table: a thing of the gym's (gym_row) */
static const char *const focus_words[AW_FOCUS_KINDS]={"nothing","a person or creature","an item, plant or object",
                                                       "a load door","a hinged door"};
static struct {
    int stage,use,how,kind,layer,being,teleported,run_held,measured,frames,locked,lock_level,disposition;
    int lane;   /* MSQ-ASSISTED-LANE-75: dbg lane's lane when the run started (it keeps it to its end) */
    int stuck;  /* MSQ-ASSISTED-LANE-75: a STUCK took the teleport (the done line says so) */
    long copy,copies;
    unsigned long reference,tp_runs;
    char id[AW_TP_ID],label[AW_TP_NAME],map[AW_TP_MAP];
    float point[3];                  /* the placement: the room's units, or the original's global units outdoors */
    int edict;                       /* a being's live edict number, 0 none yet */
    double started,stage_at,first_change,cell_at;
    double watched,watch_last;       /* the watch's game time since the use, the clock at its last frame */
    aw_ix_walk_t walk;
    float walked,last[3],aim[3],half,yaw,pitch;
    float lo[3],hi[3];               /* an object's measured box (ix.measured), upright round it */
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: that box as measured (its middle and half axes, aw_listbox.h AW_BoxAim),
     * what it was read from (IX_BOX_*), its half width on the level, and how far the aim point lies inside it */
    float box_centre[3],box_axis[3][3],box_half,inside;
    int box_from;
    int aim_try,backing;             /* the aim point tried (AW_InteractAimTry); stepping back (AW_IX_STAND_BACK) */
    aw_aimpoint_t aimed;             /* a being's aim point and its words (AIM-LEVEL-WALK-CENTRE-MASS-74) */
    long cell[2];int cell_known;
    aw_ix_seen_t before;unsigned bits;int used_frame;
    double leaf_at;int leaf_backed;  /* the used door's leaf first seen turning; the step back out of its swing said */
    int loaded;                      /* a load seen since the use (INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75) */
    char notice[AW_IX_NOTICE_TEXT+1];  /* the first notice's text after the use (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
    char effects[200];int fx_told;     /* the words of the magic effects new on the player since the use, how many */
    char scene[64];                  /* the scene the stage began in */
    char aim_scene[64];              /* an object's aim point is measured once a scene (its placement does not move) */
    int path,route,leg,legs,seams,points_walked,sidesteps,retries,retried,evade_side,avoiding;
    double evade_until,walk_began;
    /* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the waits at this point and in the whole run for a person or creature in the
     * way (aw_pathfind.h AW_RouteStallNext), its edict, where it stood, the wait's start, the back key's and its end */
    int waits,all_waits,wait_ent;
    float wait_from[3];
    double wait_began,wait_back_until,wait_until;
    /* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): the one not fighting that still held the link when the waits and
     * the ways round it were used up (held_note): held 1, its edict, the waits for it, creature 1, its reference, place
     * and name; the blocked end names it (held_words); cleared when a point counts */
    int held,held_ent,held_waits,held_creature;
    unsigned long held_ref;
    float held_at[3];
    char held_who[64];
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: when a route point or a goto point counts (aw_pathfind.h
     * AW_RoutePointCredit; no hold any more: ROUTE-POINT-REACH-CUTS-CORNER-74's "held, then it counts" counted Wolverine
     * Hall's dock point from the water). The feet's place last frame and whether it was this stage's (the frame's move
     * segment), what the point expects and for which leg + 1, the surface probe's answer, kind, floor, its place and its
     * leg + 1, the verdict said last and for which leg + 1 (each said once a point), the points left out by the plans,
     * the probes run, the refusals said, the points counted with a warning, the points counted after a refusal there
     * (recovered) and the key refused last, the last refusal's words, and the words the run's end names (the last
     * refusal since a point last counted: kept over a new plan, so a swimmer's blocked end says there is no way out of
     * the water here) */
    int prev_ok,expect_leg,expect,probe_leg,probe_surface,probe_kind,said_leg,said_credit,bypassed,probes,refusals;
    int warnings,recovered,refused_key;
    float prev[3],probe_at[3],probe_floor;
    char refusal[200],end_why[200];
    char route_why[192];             /* why there is no route, or why the walk gave way to the teleport */
    /* DBG-TP-DOOR-REACH-MISMATCH-74: when the player went down (0 up) and how often in this run */
    double down_at;int downs;
    /* OPENING-PLAYED-FROM-RESTART-75: when a script's message box came up over the walk (0 none) and how many came */
    double box_at;int boxes;
    /* the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74): its rings and stands (aw_interact.h), its step (ORB_*), the stand
     * walked to, the crosshair position, the stance asked for and the step after it, its middle and box, the degrees
     * gone round from the ring's start, positions tried; the sneak key held (aw_sneak_toggle 0) and the toggled sneak
     * before it, put back at the end; what it found or why it ended, for the done line */
    int noorbit;
    aw_ix_orbit_t orbit;
    int orb,orb_step,orb_k,orb_want,orb_after,orb_tries,orb_stuck,orb_crouched,sneak_held,sneak_was,sneak_used;
    float orb_mid[3],orb_lo[3],orb_hi[3],orb_theta,orb_last[2];
    double orb_began,orb_at,orb_settled,orb_quiet;
    char orb_found[96],orb_why[192];
    /* over the map borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the run may cross (a target in the open world, the
     * player in it), its target is on another map now, the last plan's goal was a window's; the plans made, the grid
     * route walked in any of them, the route totals over them, the way left at the last plan; the player's last global
     * place (the original's units) and the maps crossed */
    int cross,far,window,plans,grid_used,crossings,global_ok,all_legs,all_points,all_seams;
    float plan_left,last_global[3];
    char cross_from[64],cross_path[160];
    /* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: the route's links left out after they stayed blocked, the plan made for one
     * (past the window's gain rule) and the last one's words */
    int detours,detour;
    char detour_words[192];
    /* WALK-STUCK-NEAREST-ROAD-77: the times it was stuck and went to a road; how far it went over them (the original's units) */
    int roads;float roads_gone;
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the last grid plan reached the grid point nearest the target (1) */
    int nearest_before;
    /* the flight (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75): its route's points and count, the leg flown, the next route
     * to trace, dbg levitate's own effect seen on the player, the way flown, the height at the start, the last line's
     * time, the route's words and the straight line's blocker (for a refusal) */
    float fly_legs[AW_IX_FLY_LEGS][3],fly_flown,fly_last[3],fly_from_z,fly_speed;
    int fly_count,fly_leg,fly_k,fly_debug;
    double fly_said,fly_began;
    char fly_words[128],fly_why[192];
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: a hinged door in the walk's way (DOOR): its reference and words, the point the
     * walk was going to, the stage it goes back to, the crosshair position tried, aiming (0) or watching (1), the uses
     * of the key on it, the back key said, the clock of the last step and of the stop; the doors opened in the run */
    unsigned long door_ref;
    char door_words[192];
    float door_to[3];
    int door_from,door_k,door_phase,door_uses,door_backed,doors;
    double door_at,door_began;
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the walk stopped short within the use key's reach and its focus was the
     * target from there (aw_interact.h AW_InteractStallUse): how far from it, that reach, what was in the way */
    int stall_used;
    float stall_at,stall_reach;
    char stall_what[96];
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the plan went to a load door's use box (aw_interact.h AW_InteractPlanGoal),
     * said once a run */
    int plan_box;
    /* OPENING-PLAYED-FROM-RESTART-75: the crosshair positions tried on a hinged door target with no box of its own
     * (aw_interact.h AW_InteractHingedAim), from its first */
    int hinge_try;
    /* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: the walk to a load door's front after a stall at the door (aw_interact.h
     * AW_InteractDoorFront; IX_FRONT_*), its point, and the run's edict of an object's own collision box (0 none known) */
    int front;
    float front_at[3];
    int own_edict;
    /* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the target is a point (dbg goto point X Y Z), no object: no reference, no face */
    int spot;
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local route (aw_localroute.h; aw_pathfind.c AW_PathfindLocal*): a plan being
     * searched with the keys let go (1), the next one searched ahead while this one is walked (1 running, 2 its answer
     * waiting), the lattice tried, what its end leads to (LR_END_*), its goal (the box's middle there), whether its
     * height counts, its reach; the route followed is part of the way (1) or reaches the goal (0), its stretch, the way
     * along it at its best and when that was; the grid route's estimate waiting on the first plan (0: nothing to weigh)
     * and what its taking added to the run's totals (taken back when the local route wins); the plans, stalls since the
     * last progress, re-plans, failed approaches and probes of the run; the leg whose way was planned (its number + 1);
     * the plan's goal of plan_route (lr_target) and the reason the route began */
    int lr_searching,lr_ahead,lr_k,lr_end,lr_level,lr_partial,lr_seg,lr_plans,lr_stalls,lr_replans,lr_fails,lr_used;
    int lr_leg_tried,lr_undo_legs,lr_undo_seams,lr_undo_used;
    /* ... and the grid routes planned again for a point on another floor (grid_again), one of them under way */
    short lr_goal_set,lr_floor,lr_regrids;signed char lr_regrid,lr_open;
    int person_plans;   /* plans again to a person or creature that walked on (person_moved) */
    float lr_goal[3],lr_reach,lr_best_along,lr_grid_estimate,lr_plan_goal[3];
    double lr_best_at;
    long lr_traces,lr_frames;
    char lr_why[96];
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76 (aw_interact.h AW_InteractDropWanted): the plans to the target take drops (1), the
     * deepest fall taken (map units) and the landing's box heights; the route followed has a drop (its top's index, -1
     * none: its top and its landing); the step off it (IX_DROP_*: walking off the ledge, in the air), the top passed
     * (1), the nearest to the landing on the level so far, where he left the ground and his health then; the drops
     * taken in the run */
    int lr_drop,lr_drop_route,lr_falling,lr_drops,lr_at_top;
    float lr_drop_most,lr_land_lo,lr_land_hi,lr_drop_from[3],lr_drop_to[3],lr_fall_from[3],lr_fall_health,lr_drop_best;
    char lr_drop_said[224];   /* the last plan with drops that took none: why (the run's end says it) */
    /* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h "the find ladder"): the height line said (1), a step back taken in this
     * run (1), the use key's focus asked where the walk stopped short (1), why the orbit ended (a fixed text, NULL none),
     * the use key's command waiting for its send check (1), and that check's verdict when it dropped the key
     * (AW_IX_SEND_*, 0 none) with what the focus was then */
    int height_said,backed,stall_asked,send_armed,send_refused;
    const char *orb_end;
    char send_focus[160];
    /* DBG-INTERACT-FIND-LADDER-75, the jump (aw_interact.h "the jump"): the word given, the jumps made, the one in the
     * air (0 the key going down, 1 waiting to leave the ground, 2 in the air), its key held, the verdict that held the
     * last one back and the room measured then, the feet's height at the take-off and the highest, the highest rise of
     * all, the fatigue before the first and after the last and its maximum, the focus found by a jump (1), the focus at
     * the top and the try's words */
    int jump,jumps,jump_phase,jump_down,jump_why,jump_found,jump_left;
    float jump_room,jump_z0,jump_top,jump_rise,jump_f0,jump_f1,jump_fmax,jump_before;
    char jump_focus[160],jump_said[192];
    /* DBG-INTERACT-FIND-LADDER-75, the half round of a person or a door (aw_interact.h "the half round"): SIDES_*, the
     * verdict (AW_IX_SIDE_*), the step walked to, at its stand (1), the crosshair position there, the stands reached
     * right and left, the positions tried, the focus found by them (1), the face's aim and door positions before them;
     * the distance kept on the level, the degrees gone round (+ right) and the player's place the frame before; when
     * they began, the position's start, no focus taken while strafing before; what found it, for the use's line */
    int sides,side_why,side_k,side_rest,side_pos,side_right,side_left,side_tries,side_found,side_aims,side_hinges;
    float side_ring,side_theta,side_last[2];
    double side_began,side_at,side_quiet;
    char side_said[96];
    /* DBG-INTERACT-FIND-LADDER-75, the player's own magic (aw_interact.h "the player's own magic"): what the script
     * allows, the effects tried (a bit each), the one under way (AW_IX_MAGIC_*) and where it was asked from (MG_*), the
     * walk nearer before it (0 none, 1 on it, 2 done), a flight of the ladder's own (1), how each one ended
     * (AW_IX_MG_*), the jumps made before the Jump effect, and what was used, for the done line */
    aw_om_allow_t magic;
    unsigned mg_tried;
    int mg_now,mg_from,mg_walk,mg_flight,jump_base;
    signed char mg_state[AW_IX_MAGICS];
    char mg_said[224];
    /* DBG-INTERACT-FIND-LADDER-75, the proof (aw_interact.h "the proof"): AW_IX_PROOF_* so far and its reason */
    int proof;
    char proof_why[AW_IX_PROOF_TEXT];
    int gym;   /* 1: the target is the stats gym's own box, AW_GymThing (DBG-INTERACT-FIND-LADDER-75) */
    /* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: 1 the target has no row of the id table, the map in play's own placement
     * (aw_tpplaces.c AW_TpMapRow: a static); its teleport is dbg tp id ref, its box its record's drawn box */
    int maprow;
    /* DBG-USE-WHEN-FOCUS-75, the word usable: asked during the walk, the frame of the last ask, how often, and where
     * the focus was it (found: the walk ended there; at: the eye's distance; walked: the units walked to there) */
    int usable,usable_asks,usable_found;unsigned long usable_frame;float usable_at,usable_walked;
    /* DBG-INTERACT-FIND-LADDER-75, dbg npcaim (aw_aimpoint.h "the other heights"): 1 when this run may look at a person at
     * the other heights (the command's setting when it started), the height it looks at now (0 the one aim point), the
     * others the face tried */
    int npc_heights,npc_at,npc_tried;
    /* AWPOINT-FOLLOWGROUND-77: a waypoint walk's point, judged at the player's own height (its Z a hint, never a
     * target: on the level within the route point's reach, landed on the floor he stands on, or swimming); swim: its
     * place under the water, walked to at the water's surface */
    int ground,swim;
    /* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT; aw_pathfind.c AW_PathfindBackout*): the local route's
     * no way on its widest lattice met by backing out along his own trail first: on (1 its pick searched with the keys
     * let go, 2 its way back walked), the back-outs of the run (IX_BACKOUTS at most), the stretch of the way back he is
     * on and the way made along it at its best (its stall's clock is lr_best_at), and why the last one did not get him
     * out (the blocked line ends with it) */
    int bo,backouts,bo_seg;
    float bo_best_along;
    char bo_said[224];
} ix;
static int npc_aim=1;   /* dbg npcaim: on by default; a debug setting, never saved */
enum {MG_FACE,MG_STAND,MG_FLY,MG_STALL};   /* the ladder's end at the face; no place on his level; dbg interact ...
                                          * fly; the walk to it stalled, out of the use reach */
enum {SIDES_NONE,SIDES_ON,SIDES_DONE};
enum {IX_FRONT_NONE,IX_FRONT_WALK,IX_FRONT_DONE};

static edict_t *player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static const char *verb(void){return ix.use?"interact":"goto";}
/* MSQ-ASSISTED-LANE-75: dbg lane (aw_interact.h), the session's lane: a static, so the game always starts honest, New
 * Game keeps it, and nothing (config.cfg, a save) holds it. Why its own switch and not a word of each walk: the same
 * macros run in both lanes unchanged, the assisted one a second, quick check of the rungs after a walk that stops,
 * never a copy of them with auto written in */
static int lane;
int AW_InteractLaneAssisted(void){return lane==AW_IX_LANE_ASSISTED;}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 (aw_interact.h AW_InteractFightBackDue): the walk's fight back and its hold for dbg
 * autorest's rest. The hold of the point walked now (FB_OFF none, FB_FIGHT the fight back runs, FB_REST the walk waits
 * for the rest), zeroed with every run; the counts and the fighters kept for the whole walk (a route's points and a
 * waypoint file's share them; zeroed when a walk of its own starts). Kept apart from ix, whose every clock
 * AW_InteractHold moves (tests/test_watchpace.py): these move there too. About 200 bytes, nothing allocated.
 * Round 2 (the review of ec750c5199): what each frame of the hold does is the pure rule (aw_interact_rules.c
 * AW_InteractFightBackStep); the step executor's clocks are held as the time passes (aw_menudelay.h AW_ScriptHold) */
enum {FB_OFF=AW_IX_FB_OFF,FB_FIGHT=AW_IX_FB_FIGHT,FB_REST=AW_IX_FB_REST};
static struct {
    int state,run_was,fought;                 /* the hold; the run key was held when it began; a fight in it */
    double at,rest_from,box_from;             /* the hold began; the hold for the rest began; the level-up box came */
    int e0,k0,f0;                             /* the fight's counts when it began (fightallhostiles on goes on) */
    unsigned fighter;                         /* the run this walk's fight back started (aw_fight.h AW_FightBackEnd),
                                               * 0 none or another's (a run already going is never the walk's) */
    struct {                                  /* the whole walk's (a route's points share it) */
        unsigned long owed;                   /* the dbg autorest fight it held for last (aw_fight.h AW_AutorestRecovery) */
        aw_ix_kept_t k;                       /* left fighting after a fight back: not fought again (aw_interact.h) */
        int fights,kills,fails,rests;         /* fights fought back, foes killed and failed, rests held for */
    } w;
    struct {unsigned long r;char who[64];float d;} over;   /* round 3: the fighter the kept list had no room for */
} fb;
static void fb_off(void);                     /* the hold ends (below, with the fight back) */
static int fb_leg_stops(char *why,int size);  /* a leg refused hurt after a recovery that cannot heal (finish) */
static int fb_sets_out(const char *way);      /* round 3: a way may set out now (its key or command after), else failed */
static char fb_leg_said[480];                 /* ... its done line's detail */
/* what the run goes to, for the lane's rule: a record, a point outdoors (global units) or a point in a room */
static int target_kind(void){return !ix.spot?AW_IX_TO_RECORD:ix.map[0]?AW_IX_TO_ROOM_POINT:AW_IX_TO_POINT;}
/* the run takes the teleport where its walk or flight cannot go on: auto's, or in the assisted lane a walk's, a run's,
 * an outdoor point's and a flight's (never tp or a room's point; AW_InteractTeleportFallback). Each place below that
 * teleports asks this, never ix.how alone */
static int falls_back(void){return AW_InteractTeleportFallback(ix.how,target_kind(),ix.lane);}
/* a start line's and a done line's words while the run is in the assisted lane ("" in the honest one) */
static const char *lane_words(void){
    if(ix.lane!=AW_IX_LANE_ASSISTED)return "";
    if(falls_back())return ", in the assisted lane (dbg lane: the teleport where the walk or flight stops)";
    return target_kind()==AW_IX_TO_ROOM_POINT?", in the assisted lane (dbg lane: no fallback for a room's point)":
                                              ", in the assisted lane (dbg lane: tp is the teleport)";
}
static const char *run_kind(void){
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: a flight on dbg levitate's own effect proves no Levitate of the game's */
    return ix.teleported?"teleport-assisted":ix.fly_debug?"debug-assisted (dbg levitate)":
           ix.route==IX_RK_GRID || ix.grid_used || ix.roads?"waypoint-assisted":"full gameplay";
}
static const char *kind_word(int k){return k>=0 && k<AW_TPI_KINDS?kind_words[k]:kind_words[0];}
static const char *layer_word(int l){return l>=0 && l<=IX_LAYER_GYM?layer_words[l]:layer_words[3];}
static const char *focus_word(int k){return k>=0 && k<AW_FOCUS_KINDS?focus_words[k]:"unknown";}
/* a line a script asked for: printed with the debug text off too (console.c, DEBUG-TEXT-STREAM-SWITCH-73) */
static void say(const char *fmt,...){
    char text[1536];va_list ap;   /* the UNREACHABLE line with every way of the ladder is the longest */
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;
    if(aw_trail_on)AW_TrailGoto(text);   /* DBG-WRITEMAP-ROUTE-77: its starts, points and ends kept in the trail */
}
/* a view as the debug HUD writes it (aw_hud.c: +Y north, yaw 0 east, the tilt P positive looking down): "W 270 P:19"
 * (aw_interact_rules.c AW_InteractViewWords, which the orbit's lines use too) */
static void view_words(const float *angles,char *out,int size){AW_InteractViewWords(angles[1],angles[0],out,size);}
/* where the player stands, as the debug HUD says it: map, Interior or Exterior, the cell, the points, the facing */
static void place_words(edict_t *p,char *out,int size){
    long cx=0,cy=0;char cell[64],view[24];const char *region=NULL;vec3_t g;int where;
    view_words(cl.viewangles,view,sizeof(view));
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    /* the word "map" passed apart: a format that starts "map %s" reads as a raw map command to the load checks
     * (tests/test_load_fallbacks.py), and this is a place, never a command */
    if(where==1 && AW_WorldToSource(sv.name,p->v.origin,g))
        Q_snprintf(out,size,"%s %s, Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s","map",
                   sv.name,cx,cy,region?region:"region unknown",(long)p->v.origin[0],(long)p->v.origin[1],
                   (long)p->v.origin[2],(long)g[0],(long)g[1],(long)g[2],view);
    else
        Q_snprintf(out,size,"%s %s, Interior, cell \"%s\", local %ld %ld %ld, facing %s","map",sv.name,
                   where==2?cell:"unknown",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],view);
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_interact.h): the same words for the rest's end line and dbg events */
int AW_InteractPlaceWords(char *out,int size){
    edict_t *p=player();
    if(!out || size<1)return 0;
    if(!p){Q_snprintf(out,size,"no game");return 0;}
    place_words(p,out,size);
    return 1;
}
/* DBG-INTERACT-ROUTES-73 part 2 (aw_interact.h; dbg route play): the last done line's outcome and the count of them */
static char last_done[80];static unsigned long done_count;
static void done_said(const char *outcome){Q_snprintf(last_done,sizeof(last_done),"%s",outcome);done_count++;}
const char *AW_InteractLastDone(unsigned long *count){if(count)*count=done_count;return last_done;}
static void fail(const char *reason,const char *fmt,...);
/* DBG-STUCK-TEST-75 (aw_stucktest.c): the walk's last refusal of a point while a walk runs (why the place where it
 * stopped did not count), "" when none runs or none was refused; the STUCK line names it */
const char *AW_InteractRefusal(void){return ix.stage!=IX_OFF && aw_interact_frame?ix.refusal:"";}
static void to_teleport(void);
/* DBG-STUCK-TEST-75: dbg stucktest found him stuck while this walk ran: the walk ends here, "failed: stuck", with the
 * test's DETAIL, instead of walking on into the same wall until its own limits end it; nothing else of the walk
 * changes, and a stuck walk is never a reached one. 0: it failed (or none runs), the test stops the batch.
 * MSQ-ASSISTED-LANE-75: in the assisted lane the run takes its teleport instead, once (AW_InteractStuckFallback), and 1
 * tells the test to leave the batch going: up to 30faf5331 (v0.0.75-dev12) a STUCK stopped the batch in that lane too,
 * so the rungs after a stuck walk stayed unchecked in the very pass meant to reach them (its limits, read in its source
 * and reported; no run in play). The STUCK line with his place, view and body is printed first by the test either way;
 * here the walk's own line says it, route_why carries it into the done line's route, and finish() says "after a STUCK"
 * in its detail, so the stuck is never hidden behind the teleport */
int AW_InteractStuck(const char *detail){
    if(ix.stage==IX_OFF || !aw_interact_frame)return 0;
    if(AW_InteractStuckFallback(ix.how,target_kind(),ix.lane,ix.teleported)){
        say("%s: stuck (%s); teleport-assisted from here (dbg lane assisted)",verb(),detail && *detail?detail:"STUCK");
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"stuck: %.180s",detail && *detail?detail:"STUCK");
        ix.stuck=1;
        to_teleport();
        return ix.stage!=IX_OFF;   /* a teleport that could not be asked for ended the run: the batch stops */
    }
    fail("stuck","%s",detail && *detail?detail:"STUCK");
    return 0;
}
static void stop_run_key(void){if(ix.run_held){Cbuf_AddText("-speed\n");ix.run_held=0;}}
/* run: the player's own Shift (+speed), pressed once a run (a walk over the map borders starts its walks again) */
static void run_key(void){if(ix.how==AW_IX_RUN && !ix.run_held){Cbuf_AddText("+speed\n");ix.run_held=1;}}
/* the use key's own command, pressed and released: the one place a run sends it (the face's use, a door in the way) */
static void press_use(void){Cbuf_AddText("+aw_use\n-aw_use\n");}
/* DBG-INTERACT-PLACE-POINT-CROUCH-74: the sneak key as the player presses it (cl_input.c IN_SneakDown): once to change
 * the stance (aw_sneak_toggle 1, the default), held down or let go (0) */
static void sneak_key(int down){
    ix.sneak_used=1;
    if(Cvar_VariableValue("aw_sneak_toggle"))Cbuf_AddText("+aw_sneak\n-aw_sneak\n");
    else if(down && !ix.sneak_held){Cbuf_AddText("+aw_sneak\n");ix.sneak_held=1;}
    else if(!down && ix.sneak_held){Cbuf_AddText("-aw_sneak\n");ix.sneak_held=0;}
}
/* at every end of a run whose orbit pressed the sneak key: the key let go, the toggled sneak as it was before */
static void stop_sneak_key(void){
    if(ix.sneak_held){Cbuf_AddText("-aw_sneak\n");ix.sneak_held=0;}
    if(ix.sneak_used && Cvar_VariableValue("aw_sneak_toggle") && AW_MoveSneakOn()!=ix.sneak_was)
        AW_MoveSneakSet(ix.sneak_was);
    ix.sneak_used=0;
}
/* the way the run took: straight, grid (its points walked), teleport or teleport fallback (and why) */
static void route_words(char *out,int size){
    /* MSQ-ASSISTED-LANE-75: a flight that took the assisted lane's teleport is named by it (its flight in route_why) */
    if(ix.how==AW_IX_FLY && !ix.teleported)
        Q_snprintf(out,size,"flight %s, %ld units flown in %ld s",ix.fly_words[0]?ix.fly_words:"not started",
                   (long)ix.fly_flown,ix.fly_began?(long)(realtime-ix.fly_began):0L);
    else if(ix.teleported && ix.how==AW_IX_TP)Q_snprintf(out,size,"teleport");
    else if(ix.teleported)Q_snprintf(out,size,"teleport fallback (%s%s)",ix.route==IX_RK_GRID || ix.grid_used?
                                     "after the grid route: ":"",ix.route_why[0]?ix.route_why:"the walk could not get there");
    else if(ix.route==IX_RK_NONE && !ix.grid_used)Q_snprintf(out,size,"none");
    else if(ix.route==IX_RK_GRID || ix.grid_used)
        Q_snprintf(out,size,"grid, %d of %d points walked, %d seam%s, %d side step%s, %d time%s round",
                   ix.all_points,ix.all_legs,ix.all_seams,ix.all_seams==1?"":"s",ix.sidesteps,ix.sidesteps==1?"":"s",
                   ix.retries,ix.retries==1?"":"s");
    else if(ix.lr_used)Q_snprintf(out,size,"local");   /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: its counts follow */
    else Q_snprintf(out,size,"straight%s%s%s",ix.path?" (":"",ix.path?ix.route_why[0]?ix.route_why:
                    "the target nearer than the path grid":"",ix.path?")":"");
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local routes planned and walked, their re-plans and failed approaches */
    if(ix.lr_used)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", local route: %d plan%s (%ld probes, %ld frames with the keys "
                   "let go), %d re-plan%s, %d failed approach%s remembered",ix.lr_plans,ix.lr_plans==1?"":"s",
                   ix.lr_traces,ix.lr_frames,ix.lr_replans,ix.lr_replans==1?"":"s",ix.lr_fails,ix.lr_fails==1?"":"es");
    /* WALK-WEDGED-BALMORA-CAIUS-77: the back-outs out of a pocket along his own trail */
    if(ix.backouts)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d back-out%s of a pocket along his trail",
                              ix.backouts,ix.backouts==1?"":"s");
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the drops stepped off on the way */
    if(ix.lr_drops)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d drop%s to a floor below",ix.lr_drops,
                              ix.lr_drops==1?"":"s");
    if(ix.path && ix.route!=IX_RK_GRID && !ix.grid_used && ix.sidesteps)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d side step%s",ix.sidesteps,ix.sidesteps==1?"":"s");
    /* INTERACT-WALK-BLOCKED-BY-WANDERER-75: the waits for someone in the way */
    if(ix.all_waits)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d wait%s for someone in the way",
                               ix.all_waits,ix.all_waits==1?"":"s");
    /* OPENING-PLAYED-FROM-RESTART-75: the scripts' message boxes the walk waited for */
    if(ix.boxes)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d message box%s waited for",ix.boxes,
                           ix.boxes==1?"":"es");
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: the fights fought back on the walk so far, and the rests held for */
    if(fb.w.fights)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d fight%s fought back (%d killed, %d failed)",
                              fb.w.fights,fb.w.fights==1?"":"s",fb.w.kills,fb.w.fails);
    if(fb.w.rests)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d rest%s until healed held for (dbg autorest)",
                             fb.w.rests,fb.w.rests==1?"":"s");
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: the hinged doors opened on the way by the use key */
    if(ix.doors)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d door%s opened on the way",ix.doors,
                           ix.doors==1?"":"s");
    /* WALK-STUCK-NEAREST-ROAD-77: the times it was stuck and went to a road, and how far it went over them */
    if(ix.roads)Q_snprintf(out+strlen(out),size-(int)strlen(out),", stuck %d time%s, %ld long over the roads that passed in "
                           "play (the original's units)",ix.roads,ix.roads==1?"":"s",(long)ix.roads_gone);
    /* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: the route's links left out after they stayed blocked */
    if(ix.detours)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d blocked link%s left out",ix.detours,
                             ix.detours==1?"":"s");
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75, kept apart: the points the plans left out (never counted as walked), the
     * points counted with a sanity warning, the refusals where the player stood and how many of them counted later */
    if(ix.bypassed)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d point%s left out by the plan (not walked)",
                              ix.bypassed,ix.bypassed==1?"":"s");
    if(ix.warnings)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d counted with a sanity warning",ix.warnings);
    if(ix.refusals)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d refusal%s where the player stood (%d recovered)",
                              ix.refusals,ix.refusals==1?"":"s",ix.recovered);
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: faced from where the walk stopped short, the use key's focus on it there */
    if(ix.stall_used)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", the walk stopped %ld from it (in the way: %s) within the use "
                   "key's reach %ld, its focus on it from there",(long)ix.stall_at,ix.stall_what,(long)ix.stall_reach);
    /* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: a stall at a load door, then its front walked to */
    if(ix.front)Q_snprintf(out+strlen(out),size-(int)strlen(out),", by the door's front after a stall at its side");
    /* DBG-USE-WHEN-FOCUS-75: the word usable: where the walk ended on the use key's focus, or how often it was asked */
    if(ix.usable_found)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", usable: the use key's focus was it %ld from the eye after "
                   "%ld units walked (%d ask%s on the way)",(long)ix.usable_at,(long)ix.usable_walked,ix.usable_asks,
                   ix.usable_asks==1?"":"s");
    else if(ix.usable)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", usable: the use key's focus asked %d time%s on the way, "
                   "never it before the walk's own end",ix.usable_asks,ix.usable_asks==1?"":"s");
    /* over the map borders: the plans and the maps walked through (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) */
    if(ix.plans>1)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d plans",ix.plans);
    if(ix.crossings)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d map border%s walked over (%s)",ix.crossings,
                               ix.crossings==1?"":"s",ix.cross_path);
    /* the orbit round it (DBG-INTERACT-PLACE-POINT-CROUCH-74): where it found the focus, or how far it went */
    if(ix.orb && ix.orb_found[0])
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", orbit: the focus at %s after %d crosshair position%s",
                   ix.orb_found,ix.orb_tries,ix.orb_tries==1?"":"s");
    else if(ix.orb && ix.orb_why[0])Q_snprintf(out+strlen(out),size-(int)strlen(out),", orbit: %s",ix.orb_why);
    /* DBG-INTERACT-FIND-LADDER-75: the half round of a person or a door, the same way */
    if(ix.side_found)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", half round: the focus %s after %d crosshair position%s",
                   ix.side_said,ix.side_tries,ix.side_tries==1?"":"s");
    else if(ix.sides)Q_snprintf(out+strlen(out),size-(int)strlen(out),", half round: %d stand%s to the right and %d to the "
                                "left, the focus never it",ix.side_right,ix.side_right==1?"":"s",ix.side_left);
    /* DBG-INTERACT-FIND-LADDER-75: his own magic: what was used (nothing under active), the ladder's flight */
    if(ix.mg_said[0])Q_snprintf(out+strlen(out),size-(int)strlen(out),", own magic: %s",ix.mg_said);
    if(ix.mg_flight)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %ld units flown by his own Levitate",
                               (long)ix.fly_flown);
}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: dbg goto route's points (aw_interact.h AW_InteractRouteArgs), the one walked now
 * (1-based; 0 none) and the next one's start under way; static, about 210 bytes, nothing allocated */
static struct {aw_ix_route_t r;int point,next,teleported;} rt;   /* teleported: MSQ-ASSISTED-LANE-75, below */
/* DBG-READMAP-ROUTE-77: dbg goto waypoint FILE: a waypoint file (aw_route_rules.h WAYPOINT FILES) walked as the route
 * above walks its points, one leg of AW_IX_ROUTE_POINTS read into rt.r at a time, every point by the file's own
 * number; static (with the route's words and the last failed walk below, 644 bytes, m68k-amigaos-size, and 32 more
 * since for the leg's two ends, ROUTE-WALK-DETOUR-LEAVES-LINE-77), nothing
 * allocated, the file open only while it is checked, a leg is read or a point's notes are printed */
static struct {
    int on;                           /* rt's legs come from the file */
    char name[AW_WAYPOINT_NAME],path[MAX_OSPATH+48];
    int total,first,last,step;        /* the file's points; the first and the last walked; +1, or -1 reverse */
    int leg_first;                    /* the file's number of rt.r.at[0] */
    int interior;char map[AW_ROUTE_MAP];
    long note_at[AW_IX_ROUTE_POINTS];  /* the leg's points: where the file goes on after a point with NOTE lines, 0 none */
    long noted;int noted_point;       /* the last point reached: its notes (dbg goto status shows them) */
    char title[AW_WAYPOINT_TITLE+1];  /* its TITLE, "": none (the file's name stands for it) */
    int ground_from,ground_line;      /* AWPOINT-FOLLOWGROUND-77: followground on, from 0 the default, 1 the file's
                                       * FOLLOWGROUND line (its number), 2 the command's word */
    int swim;                         /* the leg's next point lies under the water: walked to at its surface */
    float leg_from[3],leg_to[3];      /* ROUTE-WALK-DETOUR-LEAVES-LINE-77: the point walked to now and the one before, as */
    int leg_from_ok,leg_to_ok;        /* drawn (the file's units): the leg's line (lr_shape's corridor); 0 none yet */
    int find,finding,find_said;       /* the FIND line's kind (AW_WAYPOINT_FIND_, NONE none), 1 while its walk runs,
                                       * 1 once its found/REFUSED/FAILED line was said */
    unsigned long find_ref;char find_id[AW_WAYPOINT_FIND_ID];
    /* ROUTE-SWITCH-PRESS-77: the leg's points' USE lines (the file's offset of the first, how many, still to use), the
     * point whose USE lines are being used (-1 none) and where its next one is read; 1 while a USE's dbg interact
     * runs, 2 while the walk waits for what it set going; the USE used now, said once its FAILED/REFUSED line is out */
    long use_at[AW_IX_ROUTE_POINTS];unsigned char use_n[AW_IX_ROUTE_POINTS];
    int use_slot;long use_pos;int use_run,use_said;
    unsigned long use_ref;char use_id[AW_WAYPOINT_FIND_ID];
    unsigned long use_motion;double use_quiet,use_waited;   /* the movers' count of moves, the game's seconds since */
} wp;
/* ROUTE-SWITCH-PRESS-77: the USE's target as its lines name it: "ref 296005", "activator ex_gg_gateswitch_01" */
static const char *wp_use_words(void){
    static char said[AW_WAYPOINT_FIND_ID+16];
    if(wp.use_ref)Q_snprintf(said,sizeof(said),"ref %lu",wp.use_ref);
    else Q_snprintf(said,sizeof(said),"activator %s",wp.use_id);
    return said;
}
/* the FIND's target as its lines name it: "npc ref 32637", "door ex_common_door_01" */
static const char *wp_find_words(void){
    static char said[AW_WAYPOINT_FIND_ID+16];
    if(wp.find_ref)Q_snprintf(said,sizeof(said),"%s ref %lu",AW_WaypointFindWord(wp.find),wp.find_ref);
    else Q_snprintf(said,sizeof(said),"%s %s",AW_WaypointFindWord(wp.find),wp.find_id);
    return said;
}
static const char *ground_words(void){
    static char said[40];
    if(wp.ground_from==2)return "the command's word";
    if(wp.ground_from==1){Q_snprintf(said,sizeof(said),"the file's line %d",wp.ground_line);return said;}
    return "the default";
}
/* the route as its lines name it: route "TITLE" (NAME.awpoint), or route "NAME.awpoint" without a title */
static const char *wp_route(void){
    static char said[AW_WAYPOINT_TITLE+AW_WAYPOINT_NAME+24];
    if(wp.title[0])Q_snprintf(said,sizeof(said),"route \"%s\" (%s" AW_WAYPOINT_EXT ")",wp.title,wp.name);
    else Q_snprintf(said,sizeof(said),"route \"%s" AW_WAYPOINT_EXT "\"",wp.name);
    return said;
}
static void wp_notes(long at,int number);
/* the last waypoint walk that ended failed: its file, the point it ended at, its way and last point (resume) */
static struct {char name[AW_WAYPOINT_NAME];int point,step,last,find;} wp_failed;   /* find: only its FIND was not done */
static void wp_find_go(void);
static int wp_find_starting;static char wp_find_why[200];   /* the FIND's goto starting; why it did not start */
static int wp_use_starting;static char wp_use_why[200];     /* ROUTE-SWITCH-PRESS-77: the same for a USE's interact */
static int wp_use_go(void);
static void movers_frame(edict_t *p);
static int wp_number(int point){return wp.leg_first+wp.step*(point-1);}   /* rt's POINT (1 on) by its file number */
static int wp_more(void){return wp.on && rt.r.points && wp_number(rt.r.points)!=wp.last;}   /* a leg after this */
static void route_next(void);
static int use_gate(void);
static void stage(int s);                 /* ROUTE-SWITCH-PRESS-77: finish starts a USE's wait (movers_frame) */
static void ix_frame(usercmd_t *cmd);
static int usable_now(edict_t *p);   /* DBG-USE-WHEN-FOCUS-75, below the stall's ask */
static int use_from_here(edict_t *p);   /* DBG-INTERACT-SEARCHES-BEFORE-USE-79, below it */
/* GOTO-VALIDATED-ROUTE-RECOVERY-77 (aw_routenet.h, the recovery below local_frame): the last waypoint file read, its
 * points hash (AW_VSPointLine over the points as read: a validated stretch's route row names the same route by it) */
static unsigned long wp_points_hash;static long wp_points_bytes;
/* the recovery's states: RV_OFF none yet for this point (or consulting), RV_HOLD a fight holds it, RV_APPROACH the
 * local route to an entry, RV_FOLLOW along the stretch, RV_REJOIN the point handed back to the walk's own walk and
 * check, RV_DONE given up for this point (the walk's own end) */
enum {RV_OFF,RV_HOLD,RV_APPROACH,RV_FOLLOW,RV_REJOIN,RV_DONE};
#define RV_FIGHTERS 16   /* aw_combat.h AW_COMBAT_FIGHTERS_MAX */
/* the block, allocated at a Consult and freed when the point is handed back or the recovery ends (and with every
 * run's end): the table's work (aw_routenet.h aw_vs_work_t), the entry taken, its route row, the follow */
typedef struct {
    aw_vs_work_t w;
    aw_vs_entry_t e;                   /* the entry taken (the original's global units) */
    char route[AW_VS_NAME];int own;    /* its route row's name; 1 when that row is this walk's file (its points hash) */
    int n,seg;                         /* the stretch followed: its samples (w.u.follow local, w.s.global), its segment */
    float best_along;double best_at;   /* the way made along it, and when */
    aw_vr_legs_t legs;                 /* a stuck walk's (THE STUCK WALK): the legs of the road these samples are of */
    long shut;                         /* ... and the place row whose leg it goes round now, its way to the first sample; -1 */
} rv_t;
/* the whole of it while recovering, with the table's stdio buffer, within the design's bound (the build refuses more) */
typedef char rv_block_within_its_bound[(long)sizeof(rv_t)+AW_VS_FILE_BUFFER<=AW_VS_WORK_MOST?1:-1];
static rv_t *rv;   /* NULL but while a Consult, an approach, a join or a follow of the recovery runs */
/* what the recovery keeps for the point owed (a run is one point: cleared with its end), and the table's verdict for
 * this session (kept: the file does not change while the game runs) */
static struct {
    int state,after;                   /* RV_*; after a fight's hold the state it goes back to (RV_OFF: a Consult) */
    int tries,ntried,tried[AW_VS_TRIES];
    double fight_from;int avoid;       /* a fight's hold began; 1 once a hold ended with its fighters kept away from */
    float fighters[RV_FIGHTERS][3];int nfighters;   /* ... their places then (global) */
    int table;                         /* 0 not read yet, 1 a table, -1 none (said once a session) */
    char end[512];                     /* the walk's own blocked end the recovery stands for */
    const char *how;                   /* of a stuck walk: what that end is, "blocked" or "not reached" (rs_takes) */
    char said[384];                    /* its tries and why each did not get him on, one clause each */
} rvs;
static void rv_free(void){if(rv){free(rv);rv=NULL;}}
static void rv_reset(void){int table=rvs.table;rv_free();memset(&rvs,0,sizeof(rvs));rvs.table=table;}
/* WALK-STUCK-NEAREST-ROAD-77 (aw_roadplan.h, THE ROADS below the recovery): TABLE 0 not read yet this session, 1 both read,
 * -1 none (said once); ASKED once a run, at its first plan; PLAN while one is searched, its block, since BEGAN; both tables
 * open while plans and checks follow each other, F the roads table at BASE, S the stretches table at SBASE, their headers
 * ROADS and PAIR (rd_open: read through and compared once, when they are opened); BEFORE exec's largest free block then.
 * LET_GO 1 when they were taken from it before its end (rd_drop): planned anew from where the player stands then, if the run
 * is still in the stage it asked in, STAGE, and in that SCENE; LOADS the maps the game had loaded by then.
 * RUNS the way over the roads planned last (0: none), from FROM to TO (the original's units); CHECK while its ground is
 * checked, both tables open; OPEN how many of its pieces, from its start on, may be walked (aw_roadplan.h THE PIECES),
 * WHOLE 1 when that is all of them; LOOKED the frames the run's checks took so far; REFUSED what was found shut, for the
 * run's next plans. MORE 1 when a check from nearer by may tell more (rd_more): with NEXT, the piece it ended in (of a road
 * from its place row NEXT_AT on), from SPOT, the end of what is open (the original's units); GONE what is behind
 * him by then of a way to a road or from it, PAID the longest all of that way may be. GOAL the target's place here,
 * reached within REACH, there within LEVEL (below 0: its height does not count). For the line at the run's end (rd_said):
 * what the last plan came to (WAY, below 0 when it did not end), its lengths over the roads and without them and what of
 * each no walk passed; SHUT and JOINS the pieces refused and the joins of them; WALKED since that plan, to LAST */
#define RD_PLANS 6            /* the plans a run begins at most */
#define RD_JUMP 1024.0f       /* a move longer than this between two frames is no walk (a teleport), the original's units */
#define RD_FOLLOW 0           /* 1: the check goes on where the walk comes to the end of what it found open (rd_nearer). Off
                               * until the walk goes over the roads */
#define RD_THERE_LATTICE 2    /* a search from there past the first lattice goes on over this one */
#define RD_THERE 64.0f        /* he is at that end this near it on the level: two steps, the original's units */
static int rd_names_on;       /* dbg goto roads names: off; a debug setting, never saved */
static int rd_stuck_on;       /* dbg goto roads stuck: the same (THE STUCK WALK) */
static int rs_floor;          /* 1: the end told next is "not reached" before a ledge or on another floor */
/* what the stuck walks of one run take together (rs_spent). Nothing gives any of it back: no leg walked, no place reached */
#define RS_TRIES 6            /* the times it is stuck and goes to a road */
#define RS_PLANS 12           /* their plans; RD_PLANS of them at most with no leg walked between */
#define RS_ROUNDS 12          /* the ways round they take along their roads (rs_round) */
#define RS_LOOKS 3600         /* the frames of their checks, RD_LOOKS for them: the way to a road is searched on all three
                               * lattices, as the walk to it is, and the widest alone may take 2048. What a run refuses, AW_VR_REFUSED */
enum {RS_NOT,RS_ASKS,RS_WALKS};   /* what a stuck walk is at: nothing, a plan or a check, a road or the way to it */
/* the way's routes told by their names (aw_roadplan.h THE NAMES), before its ground is checked and in the check's block: how
 * far it came, the way from the last road to the target, the frames it took, and what is not said yet */
typedef struct {aw_vr_names_t at;float exit;int frames;char text[1100];} rd_names_t;
typedef struct {
    aw_vr_piece_t piece;long at;              /* the piece being checked; of a run the place row checked to */
    aw_vr_legs_t legs;aw_lr_line_t line;
    int searching,lattice,frames,rounds;      /* a way round is searched, on which lattice; the ways round found */
    int again,here;                           /* it goes on with NEXT; the piece is gone from where he stands */
    int closing,passed;                       /* from a way round's end on to the place it goes to; the place before it */
    int naming;                               /* 1 while the way's routes are told: no frame of the check's yet */
    float most;                               /* the longest way round taken, the original's units */
    long probes,searched;                     /* ... of them the search's own, counted already */
    unsigned long before,least,round;         /* exec's largest free block before the check's, and at the least while it
                                               * ran; the bytes of the block its ways round were searched in, 0 none */
    union {unsigned char cells[AW_VS_READ_MAX];float way[AW_VS_FOLLOW_MAX][3];} u;   /* WAY: this map's units */
    union {float samples[AW_VS_FOLLOW_MAX][3];rd_names_t names;} w;
    unsigned char marks[AW_VS_FOLLOW_MAX];    /* a mark for each way between two samples */
} rd_check_t;
static struct {
    int table,asked,plans,let_go,stage;
    aw_vr_plan_t *plan;rd_check_t *check;long bytes;double began;unsigned long before,loads;
    FILE *f,*s;long base,sbase;aw_vr_load_t roads;aw_vs_file_t pair;
    aw_vr_run_t runs[AW_VR_RUNS];int nruns,open,whole,looked;
    aw_vr_refused_t refused[AW_VR_REFUSED];int nrefused;
    float from[3],to[3],goal[3],reach,level;
    int more;aw_vr_piece_t next;long next_at;float spot[3],gone,paid;char scene[64];
    int way,shut,joins,seen;float length,unknown,today,today_unknown,walked,last[3];
    /* THE STUCK WALK: RS_...; the times it was stuck, its plans in all, those of the run before the last leg walked, and where
     * (the original's units); what the run refused in all, forgotten since or not (rd_forget); the
     * piece of the way he is in or goes to, its number (ENTRY 1), the place row of it he stands at or goes to; the way to a road or
     * over a join he goes before it (kind AW_VR_GO_START: none); of the piece after the last one open the place row it is
     * open to (-1: nothing); 1 once he went on since the last check; the place row he left the roads at (-1: none); HELD_IN:
     * the last check found his own box in something where he stands, so no other way from there is any better; ROUNDS: the
     * ways round taken along its roads */
    int stuck,tries,rs_plans,plans_then,refusals,held_in,rounds;float stuck_at[3];
    aw_vr_piece_t on,by;int nth,moved;long on_at,part,left;
} rd;
/* the blocks of a plan or of a check given back; the two tables stay open for the next one */
static void rd_give(void){
    if(rd.plan)free(rd.plan);
    if(rd.check){
        free(rd.check);
        AW_PathfindLocalFree();AW_PathfindLocalCorridor(NULL,NULL,0);   /* its ways round */
    }
    rd.plan=NULL;rd.check=NULL;rd.began=0;
}
static void rd_close(void){
    if(rd.f)fclose(rd.f);
    if(rd.s)fclose(rd.s);
    rd.f=rd.s=NULL;
}
static void rd_free(void){rd_give();rd_close();}
/* a plan or a check stopped for WHY before its end: all of it given back, and what is still held then counted */
static void rd_drop(const char *why){
    const char *what=rd.plan?"plan":"ground check";unsigned long before=rd.before;
    if(!rd.plan && !rd.check)return;
    rd_free();
    rd.nruns=rd.open=rd.whole=rd.more=0;rd.let_go=1;
    if(rd.stuck || rd.plans<RD_PLANS)rd.asked=0;
    say("%s: roads: %s: the %s is thrown away, %d blocks and %d files of it still held: the largest free block %lu before it, "
        "%lu now",verb(),why,what,(rd.plan!=NULL)+(rd.check!=NULL)+(AW_PathfindLocal()!=NULL),(rd.f!=NULL)+(rd.s!=NULL),
        before,AW_FastLargest());
}
/* it is no stuck walk now: what he failed at before he was stuck counts again in every plan (rs_takes put it aside) */
static void rs_over(void){rd.stuck=RS_NOT;AW_PathfindFailsAside(0);}
static void rd_reset(void){int table=rd.table;rd_free();rs_over();memset(&rd,0,sizeof(rd));rd.table=table;}
/* first in every frame of a run, before any hold: a load asked for, another scene than it was planned in, or the same one
 * loaded anew while the run was held, and what was begun before it goes at once: nothing of it is read or probed again.
 * The stage answers the change itself, once nothing holds it. A stuck walk on its way to a road or along one goes by the scene
 * it is in, over a map border the next one (rv_crossed): that one loaded anew, rs_stale. Another map, or one not there yet, is
 * the crossing's to tell (cross_now, cross_frame) */
unsigned long AW_MwscriptServerSpawns(void);   /* aw_mwhost.c: declared by its caller, as its reset is */
static void rs_stale(void);
static void rd_scene(void){
    int same,walks=rd.stuck==RS_WALKS && ix.stage!=IX_CROSS;
    if(!rd.plan && !rd.check && !rd.more && !walks)return;
    same=!AW_SceneStarting() && !strcmp(sv.name,rd.scene);
    if(same && rd.loads==AW_MwscriptServerSpawns())return;
    if(!walks){rd.more=0;rd_drop(same?"the scene was loaded anew":"the scene changes");}
    else if(same && cls.signon==SIGNONS)rs_stale();
}
/* a frame of a run that planned over the roads: how far he went, on the level as the plans count it, in the original's
 * units: a map border is no step */
static void rd_walked(edict_t *p){
    float at[3],x,y,d;
    if(!rd.plans || !AW_WorldToSource(sv.name,p->v.origin,at))return;
    x=at[0]-rd.last[0];y=at[1]-rd.last[1];d=(float)sqrt(x*x+y*y);
    if(rd.seen && d<=RD_JUMP)rd.walked+=d;
    VectorCopy(at,rd.last);rd.seen=1;
}
/* such a run ends: what was planned beside what was walked, before its done line. The way walked is today's until the walk
 * follows the roads */
static void rd_said(edict_t *p){
    char plan[256];
    if(!rd.plans || rd.tries)return;   /* a walk that was stuck: the done line's own words (route_words) */
    rd_walked(p);
    if(rd.way==AW_VR_WAY_ROAD || rd.way==AW_VR_WAY_TODAY)
        Q_snprintf(plan,sizeof(plan),"%s, %ld long over them, %ld of it where no walk passed, %ld and %ld without them%s",
                   AW_VRWayWords(rd.way),(long)rd.length,(long)rd.unknown,(long)rd.today,(long)rd.today_unknown,
                   rd.way!=AW_VR_WAY_ROAD?"":rd.whole?", all of it checked open, not walked":rd.open?
                   ", part of it checked open, not walked":", nothing of it checked open");
    else Q_snprintf(plan,sizeof(plan),"%s",rd.way<0?"not made to its end":AW_VRWayWords(rd.way));
    say("%s: roads: at the run's end: %d plan%s, %d piece%s refused, %d of them join%s; the last plan: %s; walked since, not "
        "over the roads: %ld (the original's units)",verb(),rd.plans,rd.plans==1?"":"s",rd.shut,rd.shut==1?"":"s",rd.joins,
        rd.joins==1?"":"s",plan,(long)rd.walked);
}
/* the end of a run: its one done line (OUTCOME "failed: REASON" or what it did), then nothing runs; a route's point
 * reached with more to go: its own line, and the next point walked to from here */
static void finish(const char *outcome,const char *detail){
    edict_t *p=player();char place[256],route[704],said[704];int next,find_next,use_run,used=0;
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    /* ROUTE-SWITCH-PRESS-77: a waypoint walk's USE ended (1: its interact, 2: the wait for what it set going) */
    use_run=rt.r.points && wp.on?wp.use_run:0;
    /* MSQ-ASSISTED-LANE-75: a run whose STUCK took the teleport says so in its detail, before its kind (the STUCK's own
     * place is in route_why, after "; route ": the detail never holds "; at ", where the quest ladder cuts it) */
    if(ix.stuck){Q_snprintf(said,sizeof(said),"%s, after a STUCK (dbg stucktest)",detail?detail:"");detail=said;}
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2 (aw_interact.h): a point reached with a point, a leg or a FIND after it
     * walks on only when no recovery that cannot heal leaves him hurt: else the walk ends failed here, resumed from
     * this point once he is healed */
    if(!use_run && outcome && !strcmp(outcome,"reached") && rt.r.points &&
       (rt.point<rt.r.points || wp_more() || (wp.on && wp.find && !wp.finding))){
        int n;
        Q_snprintf(fb_leg_said,sizeof(fb_leg_said),"%s, the point reached; no leg after it: the player is hurt and dbg "
                   "autorest's recovery after the fight cannot heal him (heal him, a potion, a spell, a bed or dbg rest "
                   "healed, or turn dbg autorest off, then walk on: resume): ",detail?detail:"");
        n=(int)strlen(fb_leg_said);
        if(fb_leg_stops(fb_leg_said+n,(int)sizeof(fb_leg_said)-n)){outcome="failed: interrupted";detail=fb_leg_said;}
    }
    stop_run_key();
    stop_sneak_key();
    if(p)rd_said(p);   /* WALK-STUCK-NEAREST-ROAD-77 */
    if(ix.jump_down){Cbuf_AddText("-jump\n");ix.jump_down=0;}   /* DBG-INTERACT-FIND-LADDER-75: no key outlives a run */
    if(ix.stage==IX_MAGIC)AW_OwnMagicEnd();   /* nor a cast: the stance and the selection as they were */
    route_words(route,sizeof(route));
    /* MSQ-ASSISTED-LANE-75: every line that ends a run says the lane when it is the assisted one, after the route (the
     * quest ladder reads the kind before "; route ", tools/quest_ladder.py ix_parts: a teleport there stays
     * "teleport-assisted", an intervention) */
    /* MSQ-ASSISTED-LANE-75: a dbg goto route's points are runs of their own (each its own record, zeroed), and its
     * one done line is the last point's: a point before it that took the assisted lane's teleport would leave that
     * line "waypoint-assisted" or "full gameplay". Since the assisted lane teleports a point (after 30faf5331) the
     * route counts them, and its done line says teleport-assisted and how many, so a teleport is never hidden behind
     * the walked points after it (read in the source; no macro uses dbg goto route yet) */
    if(rt.r.points && ix.teleported)rt.teleported++;
    if(rt.r.points && rt.teleported)
        Q_snprintf(route+strlen(route),(int)sizeof(route)-(int)strlen(route),", %d of the route's points by the "
                   "teleport",rt.teleported);
    /* DBG-READMAP-ROUTE-77: a waypoint walk names its file and the points it walks; a failed one the point it ended at,
     * which dbg goto waypoint FILE from N (or resume) walks on from */
    if(rt.r.points && wp.on)
        Q_snprintf(route+strlen(route),(int)sizeof(route)-(int)strlen(route),", waypoint %s, points %d to %d%s%s%s",
                   wp_route(),wp.first,wp.last,wp.step<0?" (reverse)":"",wp.find?", find ":"",
                   wp.find?wp_find_words():"");
    /* ROUTE-SWITCH-PRESS-77: a USE is the point after the last one reached's: resume walks on from that point, its USE
     * lines used again first */
    if(rt.r.points && wp.on && strcmp(outcome,"reached"))
        Q_snprintf(route+strlen(route),(int)sizeof(route)-(int)strlen(route),wp.finding?", its points all reached: "
                   "resume walks the FIND again":", from %d or resume walks on from there",
                   wp_number(use_run?rt.point+1:rt.point?rt.point:1));
    Q_snprintf(route+strlen(route),(int)sizeof(route)-(int)strlen(route),"%s",lane_words());
    next=AW_InteractNextLeg(rt.r.points,rt.point,wp_more(),outcome);   /* a failed run, a hold's STOP too: no leg */
    /* DBG-READMAP-ROUTE-77: the last point reached and the file ends with a FIND: on to its person or door */
    find_next=!next && rt.r.points && wp.on && wp.find && !wp.finding && !strcmp(outcome,"reached");
    /* DBG-INTERACT-FIND-LADDER-75: every interact says apart what it saw: ready, used, verified (aw_interact.h "the
     * proof"). Before, a reader of the log had only the done line, whose words tell a change in the game and not that it
     * was the target's own */
    if(ix.use)say("%s: proof: %s: %s (%s, reference %lu): %s",verb(),AW_InteractProofWord(ix.proof),ix.label,
                  kind_word(ix.kind),ix.reference,ix.proof_why[0]?ix.proof_why:"the use key's focus was never it");
    /* ROUTE-SWITCH-PRESS-77: a waypoint walk's USE: its switch used with the use key and its movers set going (the
     * interact's "lever moved", AW_IX_LEVER) is said and waited for (movers_frame), then the walk goes on; anything
     * else ends the walk with its one done line, the point the USE was before named for from N and resume */
    if(use_run==1 && !strcmp(outcome,"lever moved")){
        used=1;
        say("goto: use: done: %s: %s %s %s; at %s; before point %d of %d of %s: waiting for what it set going to stand "
            "still (%.0f s without a move, %.0f s at most)",wp_use_words(),outcome,ix.label,detail,place,
            wp_number(rt.point+1),wp.total,wp_route(),IX_MOVERS_STILL,IX_MOVERS_WAIT);
    }else if(use_run){
        const char *why=!strncmp(outcome,"failed: ",8)?outcome+8:"not its movers";
        if(!wp.use_said)say("goto: use: FAILED: %s: %s %s %s; at %s",wp_use_words(),outcome,ix.label,detail,place);
        say("goto: done: failed: %s: use %s before point %d of %d: %s %s; at %s; %s; route %s",why,wp_use_words(),
            wp_number(rt.point+1),wp.total,ix.label,detail,place,run_kind(),route);
        Q_snprintf(said,sizeof(said),"failed: %s",why);done_said(said);
        Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
        wp_failed.point=wp_number(rt.point+1);wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=0;
    }
    if(use_run)goto ended;   /* a USE has no point's lines: its run ends as every run does, then waits or ends the walk */
    /* DBG-READMAP-ROUTE-77: a point reached: its NOTE lines, each a line of its own; the last point's before the walk's
     * one done line, the others after the point's own line */
    if(rt.r.points && wp.on && !strcmp(outcome,"reached") && rt.point>=1 && rt.point<=AW_IX_ROUTE_POINTS){
        wp.noted=wp.note_at[rt.point-1];wp.noted_point=wp_number(rt.point);
        if(!next && !find_next)wp_notes(wp.noted,wp.noted_point);
    }
    /* DBG-READMAP-ROUTE-77: the FIND's walk ended: what it found, said apart before the walk's one done line */
    if(rt.r.points && wp.on && wp.finding && !wp.find_said){
        wp.find_said=1;
        if(!strcmp(outcome,"reached"))say("%s: find: found: %s, %s %s (reference %lu): %s; at %s",verb(),
                                         wp_find_words(),kind_word(ix.kind),ix.label,ix.reference,ix.usable_found?
                                         "in use reach, the use key's focus on it":"at it, facing it (the use "
                                         "key's focus was not on it)",place);
        else say("%s: find: FAILED: %s: %s %s; at %s",verb(),wp_find_words(),outcome,detail,place);
    }
    if(find_next){
        say("%s: waypoint: point %d of %d reached: %s %s; at %s; %s; route %s; on to its FIND: %s",verb(),
            wp_number(rt.point),wp.total,ix.label,detail,place,run_kind(),route,wp_find_words());
        wp_notes(wp.noted,wp.noted_point);
    }
    else if(next && wp.on){
        say("%s: waypoint: point %d of %d reached: %s %s; at %s; %s; route %s; on to point %d",verb(),
            wp_number(rt.point),wp.total,ix.label,detail,place,run_kind(),route,wp_number(rt.point)+wp.step);
        wp_notes(wp.noted,wp.noted_point);
    }
    else if(next)say("%s: route: point %d of %d reached: %s %s; at %s; %s; route %s; on to point %d",verb(),rt.point,
                rt.r.points,ix.label,detail,place,run_kind(),route,rt.point+1);
    else say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,
             rt.r.points && rt.teleported?"teleport-assisted":run_kind(),route);
    if(!next && !find_next)done_said(outcome);   /* DBG-INTERACT-ROUTES-73: the done line just said, for dbg route play */
    if(!next && !find_next && rt.r.points && wp.on){   /* DBG-READMAP-ROUTE-77: where resume starts */
        if(strcmp(outcome,"reached")){
            Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
            wp_failed.point=wp_number(rt.point?rt.point:1);wp_failed.step=wp.step;wp_failed.last=wp.last;
            wp_failed.find=wp.finding;
        }else if(!Q_strcasecmp(wp_failed.name,wp.name))wp_failed.name[0]=0;
    }
ended:
    ix.stage=IX_OFF;aw_interact_frame=NULL;
    fb_off();   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: no hold outlives its run, nor its hold of the step executor's clocks */
    if(aw_use_gate==use_gate)aw_use_gate=NULL;   /* DBG-INTERACT-FIND-LADDER-75: no send check outlives its run */
    AW_PathfindFree();
    AW_PathfindLeaveOutClear();
    AW_PathfindLocalFree();   /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local route's block */
    rv_reset();   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: its block, and its tries for the point this run owed */
    rd_reset();   /* WALK-STUCK-NEAREST-ROAD-77: and its plan over the roads */
    /* ROUTE-SWITCH-PRESS-77: a USE used: the player stands while what it set going moves (movers_frame), its proof and
     * any teleport of its run said and counted above, never again at the wait's end; a USE that failed ended the walk */
    if(use_run && !used){rt.r.points=0;wp.on=0;wp.use_run=0;}
    else if(use_run){
        ix.use=0;ix.teleported=0;
        wp.use_run=2;wp.use_motion=AW_MoverMotion();wp.use_quiet=wp.use_waited=0;
        stage(IX_MOVERS);ix.watch_last=realtime;
        aw_interact_frame=ix_frame;
    }
    else if(next)route_next();
    else if(find_next)wp_find_go();
    else{rt.r.points=0;wp.on=0;}
}
static int rs_takes(const char *how,const char *why);    /* THE STUCK WALK */
static void fail(const char *reason,const char *fmt,...){
    char detail[640],outcome[64];va_list ap;int stuck=rs_floor || !strcmp(reason,"blocked");
    rs_floor=0;
    va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a walk that ends short says why the place where it stopped did not count
     * (the last refusal since a point last counted), whichever stage ends it */
    if(ix.end_why[0] && (!strcmp(reason,"blocked") || !strcmp(reason,"not reached") || !strcmp(reason,"no route")))
        Q_snprintf(detail+strlen(detail),sizeof(detail)-(int)strlen(detail),"; %s",ix.end_why);
    if(rd_stuck_on && stuck && rs_takes(reason,detail))return;   /* WALK-STUCK-NEAREST-ROAD-77: to a road first */
    Q_snprintf(outcome,sizeof(outcome),"failed: %s",reason);
    finish(outcome,detail);
}
static void stage(int s){
    ix.stage=s;ix.stage_at=realtime;ix.frames=0;Q_snprintf(ix.scene,sizeof(ix.scene),"%s",sv.name);
    ix.prev_ok=0;   /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a move segment is one stage's consecutive frames only */
}

/* ---- the target ---- */
static const char *edict_id(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
static unsigned long edict_ref(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>0?(unsigned long)v->_float:0;
}
static int same_ref(unsigned long a,unsigned long b){
    return a && b && (a==b || a==AW_InteractRefOther(b) || AW_InteractRefOther(a)==b);
}
/* a person or creature of the scene that is alive (aw_actorhealth.c: its fight, else its record) */
static int live_actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    return !AW_ActorIsDead(e);
}
/* the placement in this scene's units: 1 when its scene is the one in play. GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: outdoors
 * the ground in play (aw_pathfind.h AW_PathfindInPlay): the running map's terrain, or a cell whose frame the CHIM
 * window holds. A type 1 crossing streams the next frame in and the running map keeps its name, so up to v0.0.76-dev1
 * (the map's terrain alone) the walk to a point past the map's terrain went on as a walk toward another map, which ends
 * only at a map border it never reached: leg 6 of the main quest's first rung stood on its point and stopped "0 from
 * it, in the way: nothing", four tries, at map vf0930, Exterior, cell -1,-6 (Ascadian Isles Region), local -387 1939
 * 97, global -5647 -45490 389, facing N 000, tilt 0 (vf0930's terrain ends 44 short of the point; cell -1,-6 is the
 * frame vf0931, streamed in by the crossing before it) */
static int here(float *local){
    if(ix.map[0]){
        if(strcmp(ix.map,sv.name))return 0;
        VectorCopy(ix.point,local);return 1;
    }
    return AW_SourceToWorld(sv.name,ix.point,local) && AW_PathfindInPlay(local);
}
/* the being's live edict: the one with its reference, else the nearest with its id within 2048 units of its place */
static edict_t *being_now(const float *near){
    int i;edict_t *e,*best=NULL;float d,bd=0;vec3_t delta;unsigned long other=AW_InteractRefOther(ix.reference),r;
    if(ix.edict>0 && ix.edict<sv.num_edicts){
        e=EDICT_NUM(ix.edict);
        if(live_actor(e) && !Q_strcasecmp((char *)edict_id(e),ix.id))return e;
    }
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!live_actor(e))continue;
        if((r=edict_ref(e))!=0 && (r==ix.reference || r==other)){ix.edict=i;return e;}
        if(Q_strcasecmp((char *)edict_id(e),ix.id))continue;
        VectorSubtract(e->v.origin,near,delta);delta[2]=0;d=DotProduct(delta,delta);
        if(d<2048.0f*2048.0f && (!best || d<bd)){best=e;bd=d;}
    }
    if(best)ix.edict=NUM_FOR_EDICT(best);
    return best;
}
/* where a ray meets the target's drawn shape: PLACED 0 its room's placement box (aw_room_ray, as dbg tp id), 1 the model
 * the placed list draws for it (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: an item its room leaves to that list, as the
 * lighthouse's skill book, the box the use key's focus aims at, aw_inventory.c placed_target); -1 a miss */
static float target_ray(int placed,const float *eye,const float *dir){
    float d;
    if(!placed)return aw_room_ray((unsigned)ix.reference,eye,dir);
    if((d=AW_PlacedRayRef((unsigned)ix.reference,eye,dir))<0 && AW_InteractRefOther(ix.reference)!=ix.reference)
        d=AW_PlacedRayRef((unsigned)AW_InteractRefOther(ix.reference),eye,dir);
    return d;
}
/* an object measured by its drawn shape (target_ray, rays along the axes through POINT): its corners LO and HI */
static int measure_by(int placed,const float *point,float *lo,float *hi){
    static const int axes[3]={2,0,1};
    vec3_t eye,dir,at;float d;int a,k,s;
    VectorCopy(point,at);
    for(a=0;a<3;a++){
        k=axes[a];
        for(s=0;s<2;s++){
            VectorCopy(at,eye);dir[0]=dir[1]=dir[2]=0;
            eye[k]+=s?256:-256;dir[k]=s?-1.0f:1.0f;
            if((d=target_ray(placed,eye,dir))<0)return 0;
            if(s)hi[k]=eye[k]-d;else lo[k]=eye[k]+d;
        }
        if(hi[k]<lo[k])return 0;
        at[k]=(lo[k]+hi[k])*.5f;
    }
    return 1;
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74: an object's box (ix.box_*, ix.lo, ix.hi), in
 * this order: the box the use key's focus itself tests (a named activator's, in a room as outdoors; an exterior
 * container's: aw_inventory.c AW_PlacedBoxRef), its room's placement box, the model the placed list draws for it. 0
 * none: it is aimed at its placed point. Before, nothing outdoors was measured (a stone, a signpost, a stump aimed at
 * its placed point), and a room's mover by the box its room grows round its hinge to hold every pose (chim_room.c), so
 * the bar's flap was aimed at its hinge while the focus meets only the flap's own board. A load door: its door bank
 * row's box, the one the use key tests for it (aw_scene.c AW_SceneLoadDoorBox, door_hit); before, its placed point, and
 * outside Andrano Ancestral Tomb the doorway held the walk 42 from that point (the reach less its margin is 40) while
 * the use key took the door 50 from it, so auto gave way to the teleport. */
enum {IX_BOX_NONE,IX_BOX_FOCUS,IX_BOX_ROOM,IX_BOX_PLACED,IX_BOX_DOOR,IX_BOX_MAP,IX_BOX_LEAF,IX_BOX_KINDS};
static const char *const box_words[IX_BOX_KINDS]={"no box","the use key's own box","its room placement",
                                                  "its drawn model","its load door's use box",
                                                  "its map placement's drawn box","its leaf as it stands now"};
static edict_t *own_box(void);
static int measure(const float *point){
    float lo[3],hi[3];unsigned long other=AW_InteractRefOther(ix.reference);edict_t *brush;int k;
    ix.box_from=IX_BOX_NONE;
    if(!ix.reference)return 0;
    /* DBG-INTERACT-FIND-LADDER-75: the gym's box is a solid brush of the map with no placement and no model of its own.
     * The use key's line meets that brush itself, so its bounds are the use key's own box; the engine links it one unit
     * out on each side (world.c SV_LinkEdict) */
    if(ix.gym && (brush=own_box())!=NULL){
        for(k=0;k<3;k++){lo[k]=brush->v.absmin[k]+1;hi[k]=brush->v.absmax[k]-1;}
        AW_BoxFromBounds(lo,hi,ix.box_centre,ix.box_axis);ix.box_from=IX_BOX_FOCUS;
    }else
    /* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: a hinged door by its leaf as it stands now (aw_hinged_door.c
     * AW_HingedDoorBox), the shape the use key's own trace meets, before its room placement's box: the square round
     * its hinge that holds every pose, on both sides of the doorway */
    if(AW_HingedDoorBox((unsigned)ix.reference,ix.box_centre,ix.box_axis) ||
       (other!=ix.reference && AW_HingedDoorBox((unsigned)other,ix.box_centre,ix.box_axis)))ix.box_from=IX_BOX_LEAF;
    else if(AW_PlacedBoxRef((unsigned)ix.reference,ix.box_centre,ix.box_axis) ||
       (other!=ix.reference && AW_PlacedBoxRef((unsigned)other,ix.box_centre,ix.box_axis)))ix.box_from=IX_BOX_FOCUS;
    else if(AW_SceneLoadDoorBox((unsigned)ix.reference,lo,hi) ||
            (other!=ix.reference && AW_SceneLoadDoorBox((unsigned)other,lo,hi)))ix.box_from=IX_BOX_DOOR;
    else if(ix.map[0] && aw_room_ray && measure_by(0,point,lo,hi))ix.box_from=IX_BOX_ROOM;
    else if(measure_by(1,point,lo,hi))ix.box_from=IX_BOX_PLACED;
    /* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: a placement of the map's own (no row of the id table: a static outdoors),
     * last: its record's drawn box (aw_tpplaces.c AW_TpMapBox) */
    else if(ix.maprow && AW_TpMapBox(ix.reference,lo,hi))ix.box_from=IX_BOX_MAP;
    else return 0;
    if(ix.box_from!=IX_BOX_FOCUS && ix.box_from!=IX_BOX_LEAF)AW_BoxFromBounds(lo,hi,ix.box_centre,ix.box_axis);
    AW_BoxBounds(ix.box_centre,(const float (*)[3])ix.box_axis,ix.lo,ix.hi);   /* the aim tries' upright box */
    AW_BoxExtent((const float (*)[3])ix.box_axis,&ix.box_half,NULL);
    return 1;
}
/* the aim point on the box from the eye now (aw_listbox.h AW_BoxAim: its point nearest the eye, a small object's
 * middle): ix.aim; ix.half the level distance from it back to where the line from the eye enters the box (a small
 * object, aimed at its middle: its half width, as before), ix.inside that line's length inside the box */
static void box_aim(void){
    edict_t *p=player();float eye[3],seg[3],in,length,flat;
    if(!p)return;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);
    in=AW_BoxAim(eye,ix.box_centre,(const float (*)[3])ix.box_axis,ix.aim);
    VectorSubtract(ix.aim,ix.box_centre,seg);
    if(DotProduct(seg,seg)<1e-4f){ix.half=ix.box_half;ix.inside=0;return;}
    VectorSubtract(ix.aim,eye,seg);
    length=(float)sqrt(DotProduct(seg,seg));flat=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]);
    ix.inside=length-in;
    ix.half=length>1e-3f?flat*ix.inside/length:0;
}
/* the aim point now (ix.aim, ix.half): a being's by the one aim rule of the automated aims (aw_aimpoint.c AW_AimPointOf,
 * AIM-LEVEL-WALK-CENTRE-MASS-74: a person's upper chest at three quarters of its drawn height, a creature's drawn body's
 * middle), its half width from its own box for a creature, else its box, else its model's; an object's box's point
 * nearest the eye (box_aim: a small object's middle), else its placed point; 0 when it is not in this scene now */
static int aim_now(void){
    float local[3];
    if(!here(local))return 0;
    if(ix.being){
        edict_t *e=being_now(local);float lo[3],hi[3];int index;
        if(!e)return 0;
        if(!AW_CreatureOwnBox(e,lo,hi)){
            VectorCopy(e->v.mins,lo);VectorCopy(e->v.maxs,hi);
            index=(int)e->v.modelindex;
            if(hi[2]-lo[2]<1 && index>0 && index<MAX_MODELS && sv.models[index]){
                VectorCopy(sv.models[index]->mins,lo);VectorCopy(sv.models[index]->maxs,hi);
            }
        }
        AW_AimPointOf(e,&ix.aimed);VectorCopy(ix.aimed.point,ix.aim);
        if(ix.npc_at)AW_AimPointHeight(&ix.aimed,ix.npc_at,ix.aim);   /* dbg npcaim, as he stands this frame */
        ix.half=hi[0]>hi[1]?hi[0]:hi[1];
        if(ix.half<1)ix.half=AW_PERSON_HALF_X;
        ix.measured=1;
        return 1;
    }
    if(!(ix.aim_scene[0] && !strcmp(ix.aim_scene,sv.name))){   /* its box measured once a scene */
        ix.half=0;ix.inside=0;ix.own_edict=0;
        if(!(ix.measured=measure(local)))VectorCopy(local,ix.aim);
        Q_snprintf(ix.aim_scene,sizeof(ix.aim_scene),"%s",sv.name);
    }
    /* the point nearest the eye as the player moves, until the face moves the crosshair over the box (aim tries) */
    if(ix.measured && !ix.aim_try)box_aim();
    return 1;
}
/* the eye the view is drawn from and the use key's focus looks from: lower while sneaking (aw_move.h AW_MoveEyeDrop) */
static void eye_of(edict_t *p,float *eye){VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);}
/* the use key's own reach for it (aw_interact.h AW_InteractUseReach): a person's or creature's 72, a door's 56, anything
 * else the activate distance (48). LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: up to v0.0.75-dev5 a door's was taken as 48
 * here, while the use key reaches a door from 56 */
static float own_reach(void){return AW_InteractUseReach(ix.being,ix.kind==AW_TPI_DOOR,AW_ActivateDistance());}
/* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: with the player's Telekinesis now, as the use key's focus has it (aw_scene.c
 * AW_SceneUseExtra, focus_kind): the game's own use decides what is in reach, never a shorter reach of the tool's */
static int hinged_target(void);
static float use_reach(void){
    float extra=AW_SceneUseExtra();
    int open_way=extra>0 && ix.kind==AW_TPI_DOOR && !hinged_target() && !AW_DoorFocus((unsigned)ix.reference,NULL) &&
                 !AW_DoorFocus((unsigned)AW_InteractRefOther(ix.reference),NULL);
    return AW_InteractReachNow(ix.being,open_way,own_reach(),extra);
}
static int is_it(unsigned aimed){return aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference));}
/* DBG-TP-DOOR-REACH-MISMATCH-74: how far it is from EYE, the one measure of the walk, the face and their lines, and the
 * one dbg tp id gives (aw_tpplaces.c tpid_aim): a measured object's box where the line from the eye to its point nearest
 * the eye enters it (aw_listbox.h AW_BoxAim), whichever crosshair point the face is trying; else the aim point less its
 * half width (AW_TpReach). Before, the face measured to the crosshair point it tried last: a door 16 from the eye was
 * called 49 away, out of reach. */
static float reach_of(const float *eye){
    float nearest[3],placed[3];
    if(!ix.being && ix.measured)return AW_BoxAim(eye,ix.box_centre,(const float (*)[3])ix.box_axis,nearest);
    /* OPENING-PLAYED-FROM-RESTART-75: a hinged door's crosshair positions (face_frame) are directions of the view, not
     * its place: its distance stays its placed point's */
    return AW_TpReach(eye,!ix.being && ix.hinge_try && here(placed)?placed:ix.aim,ix.half);
}
/* the player knocked down or out, or paralysed (aw_combat.c input_locked): his controls locked, his eye near the floor
 * while down */
static int player_down(void){return aw_combat_input_locked && aw_combat_input_locked();}
static float stop_distance(void){
    float r;
    if(ix.being)return IX_TALK_STOP;
    r=AW_ActivateDistance()-16;
    return r>IX_THING_STOP?IX_THING_STOP:r<24?24:r;
}
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: an object's own collision box, an edict with its reference: the CHIM frame
 * map keeps one with no faces for every reference of aw_activated.h (tools/chim/frame_map.py keep_activated: the
 * courtyard barrel's, its model's box grown by 1). NULL none; looked up once a scene (ix.own_edict: 0 not yet, -1
 * none, else its number) */
static edict_t *own_box(void){
    int i;edict_t *e;
    if(ix.being || !ix.reference || ix.own_edict<0)return NULL;
    if(ix.own_edict>0 && ix.own_edict<sv.num_edicts){
        e=EDICT_NUM(ix.own_edict);
        if(!e->free && is_it((unsigned)edict_ref(e)))return e;
    }
    ix.own_edict=-1;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !e->v.modelindex || !is_it((unsigned)edict_ref(e)))continue;
        ix.own_edict=i;return e;
    }
    return NULL;
}
/* a line's hit E at END is an object's own collision: its own edict, or the map within its own box (as the use key's
 * opening rule judges it, aw_opening.c own_surface) */
static int own_hit(edict_t *e,const float *end){
    edict_t *own;int k;
    if(e && e!=sv.edicts)return is_it((unsigned)edict_ref(e));
    if(!(own=own_box()))return 0;
    for(k=0;k<3;k++)if(end[k]<own->v.absmin[k] || end[k]>own->v.absmax[k])return 0;
    return 1;
}
/* what stands in the line from the eye to the aim point: NULL clear (a hit on the target itself, or within its own
 * box, is the target: aw_interact.h AW_InteractLineBlocks), else the words for it; *SHORT how far short of it */
static const char *line_blocker(edict_t *p,float *short_by){
    vec3_t eye,to;trace_t t;float dist,allow,by;edict_t *e;int own;
    eye_of(p,eye);VectorCopy(ix.aim,to);
    t=SV_Move(eye,vec3_origin,vec3_origin,to,ix.being?MOVE_NORMAL:MOVE_NOMONSTERS,p);
    VectorSubtract(to,eye,to);dist=(float)sqrt(DotProduct(to,to));
    allow=ix.measured?(ix.inside>ix.half?ix.inside:ix.half)+6:12;   /* the aim lies that far inside its box */
    if(ix.being)allow=ix.half+4;
    if(t.fraction>=1)return NULL;
    by=(1-t.fraction)*dist;e=t.ent;
    /* the target's own: a being's edict; an object's own collision box, or the map within it */
    own=by>allow && (ix.being?e && ix.edict>0 && e==EDICT_NUM(ix.edict):own_hit(e,t.endpos));
    if(!AW_InteractLineBlocks(by,allow,own))return NULL;
    *short_by=by;
    if(!e || e==sv.edicts)return "the map (a wall, a floor or a fixed shape)";
    if(e->v.netname && pr_strings[e->v.netname])return pr_strings+e->v.netname;
    return e->v.classname?pr_strings+e->v.classname:"an entity";
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: whether the player may use it from where he stands (aw_interact.h
 * AW_InteractStand): the level distance from the eye to the aim point, its half width and its height over the eye */
static int stand_now(edict_t *p){
    float eye[3],x,y;
    eye_of(p,eye);x=ix.aim[0]-eye[0];y=ix.aim[1]-eye[1];
    return AW_InteractStand((float)sqrt(x*x+y*y),ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance());
}
static void to_teleport(void);
static int magic_on(edict_t *p,int from);
static void unreachable_from(edict_t *p,const float *eye,const char *tried);
/* no place on the player's level to use it from (AW_IX_STAND_OUT): named, or the teleport for auto */
static void no_stand(edict_t *p){
    float eye[3];long by;char band[224];
    eye_of(p,eye);by=(long)(ix.aim[2]-eye[2]);
    /* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the end says why no place on this floor fits (aw_interact.h
     * AW_InteractBandWords): the height past the reach, or the tilt range meeting the reach */
    AW_InteractBandWords(ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance(),band,(int)sizeof(band));
    stop_run_key();
    /* DBG-INTERACT-FIND-LADDER-75: up to 349784d a target up on a ledge ended here with no way of the ladder tried (no
     * face, no jump, read in the source): what the script allows of his own magic comes first, before a teleport too */
    if(magic_on(p,MG_STAND))return;
    if(falls_back()){   /* auto, or the assisted lane (MSQ-ASSISTED-LANE-75) */
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"no place on the player's level is within its use reach");
        say("%s: its aim point is %ld %s the eye, no place on this level is within the use reach %ld of it; "
            "teleport-assisted",verb(),by<0?-by:by,by<0?"below":"above",(long)use_reach());
        to_teleport();return;
    }
    if(ix.use)unreachable_from(p,eye,"no place on this level within the use reach");
    fail("out of reach","its aim point is %ld %s the eye: no place on this level is within the use reach %ld of it with "
         "the view tilted at most %d down or %d up (%s)%s",by<0?-by:by,by<0?"below":"above",(long)use_reach(),
         AW_IX_TILT_DOWN,AW_IX_TILT_UP,band,ix.lr_drop_said);   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the drops' why */
}
/* the box's look ahead at a stall: its move IX_AHEAD units toward TO on the level (walk_blocker, door_next); 0 when TO
 * is overhead or underfoot */
#define IX_AHEAD 24.f
static int box_ahead(edict_t *p,const float *to,vec3_t end,trace_t *t){
    vec3_t d;float len;
    VectorSubtract(to,p->v.origin,d);d[2]=0;len=(float)sqrt(DotProduct(d,d));
    if(len<1)return 0;
    VectorCopy(p->v.origin,end);end[0]+=d[0]/len*IX_AHEAD;end[1]+=d[1]/len*IX_AHEAD;
    *t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    return 1;
}
/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: the hinged door that move meets first, 1 with its row (aw_hinged_door.h). A room's
 * door is a placement of its map with no entity, so the trace meets the world there: each door's own collision is
 * asked, and the door counts when the box meets it no later than the trace stops (aw_interact.h AW_InteractDoorFirst) */
static int door_in_way(edict_t *p,const vec3_t end,const trace_t *t,aw_hinged_way_t *w){
    if(t->fraction>=1 && !t->startsolid)return 0;
    if(!AW_HingedDoorInWay(p->v.origin,p->v.mins,p->v.maxs,end,w))return 0;
    return AW_InteractDoorFirst(w->fraction,t->startsolid?0:t->fraction);
}
static void way_door_words(const aw_hinged_way_t *w,char *out,int size){
    aw_ix_door_t d;
    d.name=w->name;d.key=w->key;d.trap=w->trap;d.reference=w->reference;d.amount=w->amount;d.dir=w->dir;
    d.locked=w->locked;d.level=w->level;d.story_lock=w->story_lock;d.key_carried=w->key_carried;
    AW_InteractDoorWords(&d,out,size);
}
/* what the player's box meets right ahead on the way to TO (the walk's stall): a hinged door by its name, reference,
 * pose and lock (DBG-GOTO-HINGED-DOOR-NAMED-MAP-74), never as the map; else the map or the entity.
 * GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: a box that sweeps ahead clear is stopped by the ground: judged by the player's own
 * step rule (aw_pathfind.c AW_PathfindWayAhead) and named (aw_interact.h AW_InteractGroundWords: a slope too steep to
 * walk, a step too high, a drop, water, the ground not loaded), the map or a shape met a step up by name; only a way
 * that rule walks is "nothing in the box's way" */
static const char *walk_blocker(edict_t *p,const float *to){
    static char door[192],ground[128];vec3_t end;trace_t t;edict_t *e;aw_hinged_way_t w;int kind,blocker;
    const char *words;char name[96];
    if(!box_ahead(p,to,end,&t))return "nothing (it is overhead or underfoot)";
    if(t.fraction>=1){
        kind=AW_PathfindWayAhead(p,to,IX_AHEAD,&blocker);
        if((words=AW_InteractGroundWords(kind))!=NULL)return words;
        if(kind==AW_LR_SOLID){
            AW_PathfindBlockerName(blocker,name,(int)sizeof(name));
            Q_snprintf(ground,sizeof(ground),"%s, met a step up on the ground ahead",name);
            return ground;
        }
        return "nothing in the box's way, and the ground ahead walkable by the player's step rule (the controls held, "
               "or someone moving)";
    }
    if(door_in_way(p,end,&t,&w)){way_door_words(&w,door,(int)sizeof(door));return door;}
    e=t.ent;
    if(!e || e==sv.edicts)return "the map (a wall or a fixed shape)";
    if(e->v.netname && pr_strings[e->v.netname])return pr_strings+e->v.netname;
    return e->v.classname?pr_strings+e->v.classname:"an entity";
}
static int game_has_keys(void){
    return key_dest==key_game && cls.signon==SIGNONS && !AW_SceneStarting() && !strcmp(AW_RemoteScreen(),"game");
}
/* ---- over the map borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
static int outdoors(void){
    long cx=0,cy=0;char cell[64];const char *region=NULL;
    return AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region)==1;
}
/* a target of the open world in this scene's units: the conversion holds past the scene's ground (aw_world.c) */
static int far_point(float *out){return !ix.map[0] && AW_SourceToWorld(sv.name,ix.point,out);}
/* the next map loading or in play while an outdoor run walks: the map border's handoff (aw_scene.c AW_SceneTick, a
 * level change that keeps the player's place, view and speed), or a door, a script, a load: CROSS waits for the scene
 * and tells which (cross_frame). 0 when the run may not cross or the scene is the walk's own */
static int cross_now(void){
    if(!ix.cross || AW_PlayerDead())return 0;
    if(!AW_SceneStarting() && cls.signon==SIGNONS && !strcmp(sv.name,ix.scene))return 0;
    Q_snprintf(ix.cross_from,sizeof(ix.cross_from),"%s",ix.scene);
    stage(IX_CROSS);
    return 1;
}
static void set_view(edict_t *p,int tell_server){
    float eye[3],yaw=cl.viewangles[1],pitch;
    eye_of(p,eye);
    AW_InteractView(eye,ix.aim,&yaw,&pitch);
    ix.yaw=yaw;ix.pitch=pitch;
    V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
    if(tell_server){p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;VectorCopy(p->v.angles,p->v.v_angle);p->v.fixangle=1;}
}

/* DBG-INTERACT-FIND-LADDER-75: whose the window SCREEN over the game is (aw_interact.h "the proof"): the target's own by
 * its live entity or its reference (a being a script or a levelled spawn put here carries its entity's own) */
static int whose_window(int screen){
    edict_t *mine=ix.being && ix.edict>0 && ix.edict<sv.num_edicts?EDICT_NUM(ix.edict):NULL,*e;unsigned long r;
    if(screen==AW_IX_SCREEN_DIALOGUE){
        if(!(e=AW_DialWindowSpeaker()))return AW_IX_WHOSE_UNKNOWN;
        if(e==mine)return AW_IX_WHOSE_IT;
        r=edict_ref(e);
    }else if(screen==AW_IX_SCREEN_CONTAINER)r=AW_CStripReference();
    else if(screen==AW_IX_SCREEN_BOOK)r=AW_ReaderReference();
    else return AW_IX_WHOSE_NONE;
    if(!r)return AW_IX_WHOSE_UNKNOWN;
    if(same_ref(r,ix.reference) || (mine && same_ref(r,edict_ref(mine))))return AW_IX_WHOSE_IT;
    return ix.reference?AW_IX_WHOSE_OTHER:AW_IX_WHOSE_UNKNOWN;
}
/* one look at what a use can change (aw_interact.h aw_ix_seen_t) */
static void look(aw_ix_seen_t *s){
    unsigned long by;
    int carried=ix.kind==AW_TPI_ITEM || ix.kind==AW_TPI_LIGHT;
    s->screen=AW_InteractScreen(AW_RemoteScreen());
    s->scene=AW_InteractHash(sv.name);
    s->loading=AW_SceneStarting() || cls.signon!=SIGNONS;
    s->loaded=0;   /* the watch's own record, written by used_frame (INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75) */
    s->items=carried?(long)AW_StateGet(&aw_state,AW_ITEM,ix.id):-1;   /* the id's key is folded there (aw_state.c) */
    /* DBG-INTERACT-FIND-LADDER-75: a pile of coins is money when taken, counted as gold_001 (as the original does; until
     * GOLD-PILE-TAKEN-AS-ONE-ITEM-75 is fixed it is carried under its own record): either count up is its take */
    if(carried && AW_InteractCoins(ix.id))s->items+=(long)AW_StateGet(&aw_state,AW_ITEM,AW_GOLD_ID);
    s->whose=whose_window(s->screen);
    s->by_it=ix.kind==AW_TPI_DOOR && AW_InteractViaDoor(AW_SceneLoadVia(),&by) && same_ref(by,ix.reference);
    /* the gym's box opens no strip and leaves no placement: its three counts are what a use of it changes */
    {aw_gym_box_now_t g;s->gym=ix.gym && AW_GymBoxNow(&g);
     s->gym_opens=s->gym?g.opens:0;s->gym_tokens=s->gym?g.tokens:0;s->gym_carried=s->gym?g.carried:0;}
    s->gone=carried && (AW_ObjectDisabled((unsigned)ix.reference) ||
                        AW_ObjectDisabled((unsigned)AW_InteractRefOther(ix.reference)));
    s->movers=AW_MoverMoved();
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: where its leaf is, never the open flag its use sets at the press */
    {float amount=0;int dir=0;
     s->door=AW_IX_LEAF_NONE;s->degrees=s->held=0;
     if(ix.kind==AW_TPI_DOOR && AW_HingedDoorPose((unsigned)ix.reference,&amount,&dir,&s->held)){
         s->door=AW_InteractLeaf(amount,dir);s->degrees=(int)amount;
     }}
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: the notice lines shown so far (a script's MessageBox without buttons is a
     * fading notice, not a window: the Stone of Erlendr's gift) and the player's active magic effects (its cast) */
    (void)AW_UINoticeLatest(&s->notices);
    {aw_effect_info_t fx[AW_IX_FX];int i,n=AW_EffectsList(AW_ACTOR_PLAYER_REF,fx,AW_IX_FX);
     s->fx_count=n<0?0:n>AW_IX_FX?AW_IX_FX:n;
     for(i=0;i<s->fx_count;i++){
         /* info_of gives arg -1 for none; a worn item's, a script's or an always-active spell's (kind 1, 2) never
          * ends on the clock: -1 */
         s->fx[i].effect=(short)fx[i].effect;s->fx[i].arg=(short)fx[i].arg;
         s->fx[i].source=fx[i].source;s->fx[i].magnitude=fx[i].magnitude;s->fx[i].left=fx[i].kind?-1.f:fx[i].left;
     }}
}
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the words of the player's magic effect FX for the done line ("Fortify Speed 10
 * for 180 s"): the effect record's name (the actor table's AMGE row) with the attribute or skill it names, by the
 * original's fixed flags of the effect (aw_effects.h AW_EffectFixedFlags), as the stats window names them */
static void effect_words(const aw_ix_fx_t *fx,char *out,int size){
    aw_mgef_t m;const char *arg=NULL;unsigned flags=AW_EffectFixedFlags(fx->effect);
    if(!AW_ActorMagicEffect(fx->effect,&m))m.name[0]=0;
    if(fx->arg>=0 && (flags&AW_EFFECT_FIXED_ATTRIBUTE))arg=AW_StatsAttributeName(fx->arg);
    else if(fx->arg>=0 && (flags&AW_EFFECT_FIXED_SKILL))arg=AW_StatsSkillName(fx->arg);
    AW_InteractEffectWords(fx->effect,m.name,arg,(flags&AW_EFFECT_FIXED_NO_MAGNITUDE)?0.f:fx->magnitude,fx->left,out,
                           size);
}

/* ---- the stages ---- */
static void to_face(edict_t *p,const char *how){
    char place[256],at[192];float eye[3];
    ix.npc_at=ix.npc_tried=0;   /* dbg npcaim: a person's heights from the one aim point again, from this new place */
    if(!aim_now()){
        if(ix.being)fail("missing reference","is not alive in its scene now (dead, disabled or not placed)");
        else fail("not reached","the scene in play is not its scene (%s)",ix.map[0]?ix.map:"outdoors");
        return;
    }
    if(ix.kind==AW_TPI_PERSON && ix.disposition<0)ix.disposition=AW_MwscriptSpeakerDisposition(ix.id,ix.reference,-1);
    if(ix.hinge_try && !ix.measured)here(ix.aim);   /* a hinged door's crosshair positions from the first again */
    ix.aim_try=0;ix.hinge_try=0;ix.backing=0;
    set_view(p,1);
    eye_of(p,eye);
    place_words(p,place,sizeof(place));
    /* a being: the aim rule's words ("the person, 3/4 of its height: ...", "the creature, the middle of its drawn body,
     * ..."); an object: the box it was measured by, a load door's use box among them (IX_BOX_DOOR, the fifth kind, so
     * the index is bounded by IX_BOX_KINDS, never masked) */
    if(ix.being){strcpy(at,"the ");AW_AimPointWords(&ix.aimed,at+4,(int)sizeof(at)-4);}
    else Q_snprintf(at,sizeof(at),"its %s%s%s",!ix.measured?"placed point (no box of it in this scene: not the use "
                    "key's own box, a "
                    "load door's use box, a room placement or a drawn model)":ix.inside>0?
                    "box's point nearest the eye":"measured middle",!ix.measured?"":", the box: ",
                    !ix.measured?"":box_words[ix.box_from<IX_BOX_KINDS?ix.box_from:IX_BOX_NONE]);
    say("%s: reached %s %s: %s; %ld from the eye (use reach %ld), aimed at %s; %s",verb(),kind_word(ix.kind),
        ix.label,how,(long)reach_of(eye),(long)use_reach(),at,place);
    stage(IX_FACE);
}
static void to_teleport(void){
    char line[160];edict_t *p=player();
    if(!fb_sets_out("the teleport"))return;   /* round 3: before its command, never after (PLAYTHROUGH-HEALTH-CHECK-REST-77) */
    stop_run_key();
    /* MSQ-ASSISTED-LANE-75: a point has no record for dbg tp id: dbg tp X Y Z to its own numbers, the original's global
     * units (only an outdoor point falls back, AW_InteractTeleportFallback); tp_frame judges where it lands by the same
     * four checks as the walk (point_tp_frame), never by the command alone */
    if(ix.spot){
        if(ix.map[0] || !p){fail("not reached","a point in a room's own units has no dbg tp form");return;}
        Q_snprintf(line,sizeof(line),"aw_teleport %.1f %.1f %.1f\n",(double)ix.point[0],(double)ix.point[1],
                   (double)ix.point[2]);
        AW_SceneTpRefused(&ix.tp_runs);   /* the count of dbg tp X Y Z runs now: its run is the next one */
        ix.expect_leg=0;ix.prev_ok=0;   /* the place's expectation traced again where he lands, no move carried over */
        Cbuf_AddText(line);
        ix.teleported=1;
        stage(IX_TP);
        return;
    }
    if(ix.gym){fail("not reached","is the stats gym's own and has no dbg tp form");return;}
    if(strchr(ix.id,'"')){fail("not reached","has a quote in its id; the teleport cannot name it");return;}
    /* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the map's own placement has no row for dbg tp id <id> N: by its reference */
    if(ix.maprow)Q_snprintf(line,sizeof(line),"aw_tp_id ref %lu\n",ix.reference);
    else Q_snprintf(line,sizeof(line),"aw_tp_id \"%s\" %ld\n",ix.id,ix.copy);
    AW_TpIdBusy(&ix.tp_runs);   /* the count of dbg tp id runs now: its run is the next one */
    Cbuf_AddText(line);
    ix.teleported=1;
    stage(IX_TP);
}
/* the walk sets out (round 3: asked first, before the run key; 0 the run ended failed, nothing pressed) */
static int start_walk(edict_t *p){
    char place[256];
    if(!fb_sets_out("the walk"))return 0;
    place_words(p,place,sizeof(place));
    AW_InteractWalkStart(&ix.walk,realtime);
    VectorCopy(p->v.origin,ix.last);ix.walked=0;ix.cell_known=0;ix.cell_at=0;ix.walk_began=realtime;
    run_key();
    say("%s: walk%s to %s from %s",verb(),ix.how==AW_IX_RUN?" (running)":"",ix.label,place);
    stage(IX_WALK);
    return 1;
}

/* ---- the path run (DBG-PATHFIND-73) ---- */
/* the way walked so far and the cell it is in, twice a second: a line when the cell changes */
static void track(edict_t *p){
    float d[3];
    VectorSubtract(p->v.origin,ix.last,d);d[2]=0;ix.walked+=(float)sqrt(DotProduct(d,d));VectorCopy(p->v.origin,ix.last);
    /* the global place a map border's handoff keeps (cross_frame checks it) */
    if(ix.cross && AW_WorldToSource(sv.name,p->v.origin,ix.last_global))ix.global_ok=1;
    if(realtime>=ix.cell_at){
        long cx=0,cy=0;char cell[64];const char *region=NULL;
        ix.cell_at=realtime+0.5;
        if(AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region)==1){
            if(ix.cell_known && (cx!=ix.cell[0] || cy!=ix.cell[1]))
                say("%s: cell %ld,%ld to %ld,%ld at local %ld %ld %ld",verb(),ix.cell[0],ix.cell[1],cx,cy,
                    (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
            ix.cell[0]=cx;ix.cell[1]=cy;ix.cell_known=1;
        }
    }
}
static void feet_of(edict_t *p,float *feet){VectorCopy(p->v.origin,feet);feet[2]+=p->v.mins[2];}
static float flat_to(edict_t *p,const float *to){
    float x=to[0]-p->v.origin[0],y=to[1]-p->v.origin[1];
    return (float)sqrt(x*x+y*y);
}
static void face_way(edict_t *p,const float *to){
    cl.viewangles[1]=(float)(Q_atan2(to[1]-p->v.origin[1],to[0]-p->v.origin[0])*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
}
static float walk_speed(void){return cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);}
/* ---- when a point counts (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, aw_pathfind.h AW_RoutePointCredit) ----
 * The four checks: proximity on the level and in height, the body's state, the surface, progress. The flags and the
 * level are read every frame (no trace); the way on is swept as before (one box trace, in the window only); the
 * surface is probed only when everything else passed (aw_pathfind.c AW_PathfindPointSurface), its answer kept for the
 * point until the player moves AW_PF_PROBE_MOVE. A point not counted is walked on to; its stall starts the recovery
 * (round it, a wait, a local route, the route again without that link), and only then the run ends, by name. */
#define IX_MOVE_MAX 128.0f   /* a move longer than this in a frame is a placement, not a step: no segment */
#define IX_SPOT_KEY (-1)     /* the cache key of a goto point (a route point's is its leg + 1) */
/* the feet's place this frame, for the next frame's move segment */
static void move_seen(edict_t *p){VectorCopy(p->v.origin,ix.prev);ix.prev_ok=1;}
static float move_near(edict_t *p,const float *at){
    float d[2];
    if(!ix.prev_ok)return -1;
    d[0]=p->v.origin[0]-ix.prev[0];d[1]=p->v.origin[1]-ix.prev[1];
    if(d[0]*d[0]+d[1]*d[1]>IX_MOVE_MAX*IX_MOVE_MAX)return -1;
    return AW_RouteSegmentNear(ix.prev,p->v.origin,at);
}
/* what a place expects (aw_pathfind.h AW_EXPECT_), kept for KEY: WALKABLE, and ANY_VALID when a box standing there
 * (AT a floor's height; MIDDLE: a box middle's) has its middle in the water (a ford or a point under the surface: the
 * swim takes it; the grid's height there is not the floor's) */
static int place_expect(edict_t *p,const float *at,int middle,int key){
    vec3_t mid;int c;
    if(ix.expect_leg==key && key)return ix.expect;
    VectorCopy(at,mid);if(!middle)mid[2]-=p->v.mins[2];
    c=SV_PointContents(mid);
    ix.expect=c==CONTENTS_WATER || c==CONTENTS_SLIME || c==CONTENTS_LAVA?AW_EXPECT_ANY_VALID:AW_EXPECT_WALKABLE;
    ix.expect_leg=key;
    return ix.expect;
}
/* AWPOINT-FOLLOWGROUND-77: a waypoint walk's point (ix.ground) judged at the player's own height: AT's X Y at his box's
 * middle into OUT (the file's Z a hint, never a target); any other point AT as it is. What it expects: a point whose
 * place lies under the water (ix.swim) is reached swimming at the surface as well; otherwise as place_expect says */
static const float *ground_at(edict_t *p,const float *at,float *out){
    if(!ix.ground)return at;
    out[0]=at[0];out[1]=at[1];out[2]=p->v.origin[2];
    return out;
}
static int ground_expect(edict_t *p,const float *at){
    return ix.ground && ix.swim?AW_EXPECT_ANY_VALID:place_expect(p,at,1,IX_SPOT_KEY);
}
/* the four checks on the place AT for KEY, EXPECT expected: *C the evidence, the verdict returned; NEXT the way on's
 * point (NULL: the last one, or none); *DIAG the reason the state or the height gives when the verdict is ON (the way
 * on not in sight: judged as if it were), else the verdict */
static int point_credit(edict_t *p,const float *at,int middle,const float *next,int key,int expect,float distance,
                        float reach,aw_pf_credit_t *c,int *diag){
    aw_body_t b;float feet[3],d[3];int v;
    memset(c,0,sizeof(*c));
    feet_of(p,feet);
    c->flat=distance;c->reach=reach;c->at=AW_RoutePointAt(p->v.maxs[0]);
    c->near=move_near(p,at);
    c->dz=middle?at[2]-p->v.origin[2]:at[2]-feet[2];
    c->expect=expect;c->state=AW_BodyStateOf(p,&b,0);
    c->next_clear=1;c->surface=AW_PF_SURF_UNPROBED;
    v=*diag=AW_RoutePointCredit(c);
    if(v==AW_PF_CREDIT_OUT)return v;
    if(!(c->flat<=c->at || (c->near>=0 && c->near<=c->at))){   /* in the window, short of it: the way on (a sweep) */
        c->next_clear=!next || AW_PathfindLineClear(p,next);
        v=AW_RoutePointCredit(c);
    }
    if(v!=AW_PF_CREDIT_PROBE)return v;
    /* AWPOINT-FOLLOWGROUND-77: a waypoint walk's point is judged where he stands (ground_at): his own floor */
    if(ix.ground && key==IX_SPOT_KEY){c->surface=AW_PF_SURF_SAME;return *diag=AW_RoutePointCredit(c);}
    VectorSubtract(p->v.origin,ix.probe_at,d);
    if(ix.probe_leg==key && key && DotProduct(d,d)<=AW_PF_PROBE_MOVE*AW_PF_PROBE_MOVE)c->surface=ix.probe_surface;
    else{
        c->surface=ix.probe_surface=AW_PathfindPointSurface(p,at,middle,&ix.probe_floor,&ix.probe_kind);
        ix.probe_leg=key;VectorCopy(p->v.origin,ix.probe_at);ix.probes++;
    }
    v=*diag=AW_RoutePointCredit(c);
    return v;
}
/* the reason in words, for the sanity line (END 0: the walk goes on) and the run's end (END 1: where it stopped) */
static const char *credit_reason(const aw_pf_credit_t *c,int diag,int end){
    switch(diag){
    case AW_PF_CREDIT_STATE:
        if(c->state==AW_BODY_SWIMMING && c->dz>0)return end?"the player swims, the point is above him: "
            "no way out of the water here":"the player swims, the point is above him: not out of the water yet";
        return c->state==AW_BODY_WATER_WALKING?"the water's surface holds the player, "
               "not the point's floor":c->state==AW_BODY_AIRBORNE?"the player is in the air":c->state==AW_BODY_TRANSITION?
               "the player is held by a load or an arrival":"the player is not in the state the point expects";
    case AW_PF_CREDIT_FLOOR:return c->dz>0?"the point is on a floor above the player":"the point is on a floor below "
                                "the player";
    case AW_PF_CREDIT_SURFACE:return c->surface==AW_PF_SURF_OTHER?"the player stands on another floor than the point's":
                                  c->surface==AW_PF_SURF_UNLOADED?"the ground there is not loaded":
                                  "no walk from where the player stands onto the point";
    case AW_PF_CREDIT_WARNING:return "no floor at the point's own height, the player's floor reaching its place";
    default:return "";
    }
}
/* the sanity line: once a point and a reason, never every frame; the evidence with it (its traces then, once).
 * WHAT: the point's words; COUNTED: it counts (a warning) or not (the recovery follows) */
static void sanity_line(edict_t *p,const char *what,const float *at,const aw_pf_credit_t *c,int diag,int counted){
    aw_body_t b;char place[256];long lag;
    AW_BodyStateOf(p,&b,1);
    place_words(p,place,sizeof(place));
    lag=ix.walk.judged?(long)(realtime-ix.walk.best_at):0;
    say("%s: sanity: warning: %s expects %s, the player is %s, in flat reach %s, at its height %s, on its surface %s, "
        "credited %s: %s: %s; the point local %ld %ld %ld, the feet %ld %ld %ld, flat %ld, height %ld, window %ld; on the "
        "ground %s (entity %d), water level %d (type %d), support %s %ld (upright %ld %%), up speed %ld, levitating %s, "
        "water walking %ld%s%s; frame %ld ms, %ld s without progress, %d time%s round, %d wait%s, %d link%s left out; "
        "at %s",
        verb(),what,AW_BodyExpectName(c->expect),AW_BodyStateName(c->state),c->flat<=c->reach ||
        (c->near>=0 && c->near<=c->at)?"yes":"no",diag==AW_PF_CREDIT_FLOOR?"no":"yes",AW_RouteSurfaceName(c->surface),
        counted?"yes":"no",credit_reason(c,diag,0),counted?"counted, the run goes on":"recover or replan",
        (long)at[0],(long)at[1],(long)at[2],(long)b.feet[0],(long)b.feet[1],(long)b.feet[2],(long)c->flat,(long)c->dz,
        (long)c->reach,b.onground?"yes":"no",b.ground,b.waterlevel,b.watertype,b.support_z>0?"at":"none",
        (long)b.support_height,(long)(b.support_z*100),(long)b.vz,b.levitating?"yes":"no",(long)b.water_walk,
        b.state!=c->state?"; traced, it reads ":"",b.state!=c->state?AW_BodyStateName(b.state):"",
        (long)(host_frametime*1000),lag,ix.retries,ix.retries==1?"":"s",
        ix.all_waits,ix.all_waits==1?"":"s",ix.detours,ix.detours==1?"":"s",place);
}
/* a stalled stretch of a path run: forward and to the open side for AW_PF_EVADE_SECONDS (OpenMW obstacle.cpp's
 * evasion, the side the player's box can move to, the right first). INTERACT-WALK-BLOCKED-BY-WANDERER-75: round a
 * person or creature that is not fighting (BEING, its edict, on BEING_SIDE: aw_pathfind.c AW_PathfindBeingAhead) the
 * sides are judged past it, by the walls and fixed shapes, away from it first, else round its far side (aw_pathfind.h
 * AW_RouteEvadeSideRound) */
static int go_round(edict_t *p,const float *to,const char *what,int being,int being_side){
    int right,left;char place[256];
    right=AW_PathfindSideOpen(p,to,1,being);left=AW_PathfindSideOpen(p,to,-1,being);
    ix.evade_side=AW_RouteEvadeSideRound(right,left,being_side);
    place_words(p,place,sizeof(place));
    if(!ix.evade_side){   /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: both sides shut: no side step into a wall */
        ix.retried++;
        say("%s: no nearer for a second and a half, in the way: %s; both sides shut (by the ground followed %ld to each "
            "side); at %s",verb(),what,(long)AW_PF_SIDE_LOOK,place);
        return 0;
    }
    ix.evade_until=realtime+AW_PF_EVADE_SECONDS;ix.retried++;ix.retries++;
    say("%s: no nearer for a second and a half, in the way: %s; %s round it to the %s (right %s, left %s%s%s); at %s",
        verb(),what,ix.retried>1?"again":"once",ix.evade_side>0?"right":"left",right?"open":"shut",left?"open":"shut",
        being_side?
        ", by the walls; it stands on the ":"",being_side>0?"right":being_side<0?"left":"",place);
    return 1;
}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75: a stalled stretch with a person or creature in the way that is not fighting:
 * a step back and a wait for it to step off the way, AW_PF_WAITS times a point at most (aw_pathfind.h
 * AW_RouteStallNext) */
static void wait_for(edict_t *p,const char *what,int being){
    edict_t *e=EDICT_NUM(being);char place[256];
    ix.waits++;ix.all_waits++;ix.wait_ent=being;VectorCopy(e->v.origin,ix.wait_from);
    ix.wait_began=realtime;ix.wait_back_until=realtime+AW_PF_WAIT_BACK_SECONDS;
    ix.wait_until=realtime+AW_PF_WAIT_SECONDS;
    place_words(p,place,sizeof(place));
    say("%s: no nearer for a second and a half, in the way: %s; a step back and a wait of at most %ld s for it to "
        "step off the way (wait %d of %d at this point); at %s",verb(),what,(long)AW_PF_WAIT_SECONDS,ix.waits,
        AW_PF_WAITS,place);
}
/* while waiting: the back key for AW_PF_WAIT_BACK_SECONDS, then no key, the view on the way; it ends when the one
 * waited for is off the way to TO or has moved (aw_pathfind.h AW_RouteWaitOver) or is gone, or at AW_PF_WAIT_SECONDS,
 * and the walk goes on, its stall's count started again */
static int waiting(edict_t *p,const float *to,usercmd_t *cmd){
    edict_t *e;float self[2],dest[2],at[2],from[2],clear,moved[2];int off;char place[256];
    if(!ix.wait_until)return 0;
    face_way(p,to);
    cmd->forwardmove=realtime<ix.wait_back_until?-walk_speed():0;cmd->sidemove=0;cmd->upmove=0;
    if(realtime<ix.wait_back_until)return 1;
    e=ix.wait_ent>0 && ix.wait_ent<sv.num_edicts?EDICT_NUM(ix.wait_ent):NULL;
    off=!e || e->free;
    if(!off){
        self[0]=p->v.origin[0];self[1]=p->v.origin[1];dest[0]=to[0];dest[1]=to[1];
        at[0]=e->v.origin[0];at[1]=e->v.origin[1];from[0]=ix.wait_from[0];from[1]=ix.wait_from[1];
        clear=p->v.maxs[0]+(e->v.maxs[0]>=1?e->v.maxs[0]:AW_PERSON_HALF_X)+AW_PF_GAP;
        off=AW_RouteWaitOver(self,dest,at,from,clear);
    }
    if(!off && realtime<ix.wait_until)return 1;
    moved[0]=e?e->v.origin[0]-ix.wait_from[0]:0;moved[1]=e?e->v.origin[1]-ix.wait_from[1]:0;
    place_words(p,place,sizeof(place));
    say("%s: %s after %ld s (it moved %ld); on; at %s",verb(),off?"it stepped off the way or moved":
        "still in the way",
        (long)(realtime-ix.wait_began),(long)sqrt(moved[0]*moved[0]+moved[1]*moved[1]),place);
    ix.wait_until=0;
    AW_InteractWalkStart(&ix.walk,realtime);
    return 0;
}
/* a stalled stretch of a path run, its next step (aw_pathfind.h AW_RouteStallNext): once round, a wait for a person
 * or creature in the way that is not fighting, again round; 0 when none is left (then it is blocked, by name) or the
 * run walks no path */
static int local_stall(edict_t *p,const float *to,const char *what,int being);
static int stall_next(edict_t *p,const float *to,const char *what){
    int side=0,being;
    if(!ix.path)return 0;
    being=AW_PathfindBeingAhead(p,to,ix.being?ix.edict:0,&side);
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the map or a fixed shape in the way (a tree, a rock, a post and its rope, a
     * slope): a local route round it, that approach remembered as failed (one side step was all there was, judged by
     * a level sweep). A person or creature that is not fighting: round it, a wait (INTERACT-WALK-BLOCKED-BY-WANDERER-75),
     * round again; then a local route round it, its approach failed for a while */
    if(being<=0)return local_stall(p,to,what,0);
    switch(AW_RouteStallNext(being>0,ix.waits,ix.retried)){
    case AW_PF_STALL_ROUND:if(go_round(p,to,what,being,being>0?side:0))return 1;
        if(ix.waits<AW_PF_WAITS){wait_for(p,what,being);return 1;}   /* both sides shut: the wait */
        break;
    case AW_PF_STALL_WAIT:wait_for(p,what,being);return 1;
    }
    return local_stall(p,to,what,being);
}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): the stall's waits and ways round used up, the one still in the way to
 * TO when it is a person or creature that is not fighting (aw_pathfind.c AW_PathfindBeingAhead, the stall's own look),
 * kept for the blocked end; anything else in the way (the map, a shape, a door) clears it. Up to v0.0.76-dev3 the end
 * named the one in the way by its name alone, so a person standing on a room's only link read like a wall: on
 * v0.0.75-dev8 the walk out of the Hall of Wisdom ended "blocked ... in the way: delmene helas" (map vpi008, Interior,
 * local 1297 782 3184, facing S 162), and nothing said she was the one who never gave way, nor where she stood */
static void held_note(edict_t *p,const float *to,const char *what){
    int being=AW_PathfindBeingAhead(p,to,ix.being?ix.edict:0,NULL);edict_t *e;
    if(being<=0){ix.held=0;return;}
    e=EDICT_NUM(being);
    ix.held_waits=ix.held && ix.held_ent==being?ix.held_waits+ix.waits:ix.waits;
    ix.held=1;ix.held_ent=being;ix.held_ref=edict_ref(e);
    ix.held_creature=e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_creature");
    VectorCopy(e->v.origin,ix.held_at);
    Q_snprintf(ix.held_who,sizeof(ix.held_who),"%s",what);
}
/* the blocked end's words of the one who holds the link (aw_interact.h AW_InteractHeldWords), after "; "; "" when none
 * does */
static const char *held_words(void){
    static char out[256];
    out[0]=0;
    if(!ix.held)return out;
    out[0]=';';out[1]=' ';
    AW_InteractHeldWords(ix.held_who,ix.held_creature,ix.held_ref,ix.held_at,ix.held_waits,out+2,(int)sizeof(out)-2);
    return out;
}
/* while going round: the forward and strafe keys, the view on the way; its end starts the stall's count again */
static int going_round(edict_t *p,const float *to,usercmd_t *cmd){
    float speed;
    if(!ix.evade_until)return 0;
    if(realtime>=ix.evade_until){ix.evade_until=0;ix.walk.judged=0;ix.walk.best_at=realtime;return 0;}
    face_way(p,to);
    speed=walk_speed();
    cmd->forwardmove=speed*.7071f;cmd->sidemove=speed*.7071f*(float)ix.evade_side;cmd->upmove=0;
    return 1;
}
/* aside for a person or creature in the way (OpenMW's look ahead, aw_pathfind_rules.c AW_RouteAvoid): the forward and
 * strafe moves turned, the speed kept; a line for each one passed */
static void steer(edict_t *p,const float *to,float goal_distance,usercmd_t *cmd){
    float move[2],speed=cmd->forwardmove;char who[64],place[256];int e;
    e=AW_PathfindAvoid(p,to,goal_distance,ix.being?ix.edict:0,move,who,sizeof(who));
    if(e<0){ix.avoiding=0;return;}
    if(e!=ix.avoiding){
        ix.avoiding=e;ix.sidesteps++;
        place_words(p,place,sizeof(place));
        say("%s: side step to the %s round %s in the way; at %s",verb(),move[0]<0?"left":"right",who,place);
    }
    cmd->forwardmove=speed*move[1];cmd->sidemove=speed*move[0];
}
/* ---- a hinged door in the walk's way (DBG-GOTO-HINGED-DOOR-NAMED-MAP-74) ---- */
/* the view on the door: toward the point the walk was going to, turned and tilted to crosshair position door_k */
static void door_view(edict_t *p){
    float turn=0,tilt=0;
    AW_InteractDoorAim(ix.door_k,&turn,&tilt);
    face_way(p,ix.door_to);V_StopPitchDrift();
    cl.viewangles[1]+=turn;cl.viewangles[0]=tilt;
}
/* a stall at a hinged door, met as a player meets one (aw_interact.h AW_InteractDoorNext): shut or closing and his use
 * gets through it: the crosshair on it, the use key, and the walk on once it stands open (DOOR); opening already: the
 * same watch; locked or trapped: the walk stops there, by name (auto: the stall goes on to its stop and the teleport, as
 * for anything in the way). 0 when no door is in the way, it is the target itself, it stands open, or the use key was
 * tried on it AW_IX_WAYDOOR_USES times (then the stall goes on as before: round it, then blocked, the door named) */
static int door_next(edict_t *p,const float *to){
    vec3_t end;trace_t t;aw_hinged_way_t w;int next,stop;char place[256];
    if(!box_ahead(p,to,end,&t) || !door_in_way(p,end,&t,&w))return 0;
    if((unsigned long)w.reference==ix.reference || (unsigned long)w.reference==AW_InteractRefOther(ix.reference))return 0;
    if((unsigned long)w.reference!=ix.door_ref){ix.door_ref=w.reference;ix.door_uses=0;}
    next=AW_InteractDoorNext(w.amount,w.dir,w.passes,w.trapped,ix.door_uses);
    if(next==AW_IX_WAYDOOR_PASS || next==AW_IX_WAYDOOR_TRIED)return 0;
    stop=next==AW_IX_WAYDOOR_LOCKED || next==AW_IX_WAYDOOR_TRAPPED;
    if(stop && falls_back())return 0;   /* its stall's teleport (auto, or the assisted lane: MSQ-ASSISTED-LANE-75) */
    way_door_words(&w,ix.door_words,(int)sizeof(ix.door_words));
    place_words(p,place,sizeof(place));
    if(stop){
        stop_run_key();
        say("%s: no nearer for a second and a half, in the way: %s; %s: the walk stops here; at %s",verb(),ix.door_words,
            next==AW_IX_WAYDOOR_LOCKED?"locked to the player":"its trap would go off on the player",place);
        fail("blocked","a %s door in the way, %ld short of the walk's next point: %s",next==AW_IX_WAYDOOR_LOCKED?
             "locked":"trapped",(long)flat_to(p,to),ix.door_words);
        return 1;
    }
    say("%s: no nearer for a second and a half, in the way: %s; %s; at %s",verb(),ix.door_words,
        next==AW_IX_WAYDOOR_WAIT?"it is opening: watched till it stands open":"the crosshair on it and the use key",place);
    ix.door_from=ix.stage;VectorCopy(to,ix.door_to);ix.door_k=0;ix.door_backed=0;
    ix.door_phase=next==AW_IX_WAYDOOR_WAIT;
    stage(IX_DOOR);
    ix.door_at=ix.door_began=realtime;
    return 1;
}
/* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: a walk that ends with the player dead says what took his health last (aw_combat.c
 * sets the hook: a blow or a shot and whose, a spell's damage effect, the world's damage, and how long before); NULL in
 * fixtures, "" when nothing hurt him on this map. tools/route_walks.py reads the console for the whole cause. */
const char *(*aw_combat_last_hurt)(float *ago);
static const char *died_words(void){
    static char out[112];float ago=0;const char *w=aw_combat_last_hurt?aw_combat_last_hurt(&ago):"";
    if(!w || !w[0])return "the player died";
    Q_snprintf(out,sizeof(out),"the player died (last hurt %.1f s before: %s)",(double)ago,w);
    return out;
}
/* DOOR: the door in the walk's way opened as a player opens one: the crosshair moved over it till the use key's focus is
 * that door (aw_interact.h AW_InteractDoorAim; the view rests IX_FACE_FRAMES frames at each position), the use key's
 * own command, then watched: the back key while it holds against the player in its swing, and the walk back on once it
 * stands open (its stall's count started again). No turn AW_IX_WAYDOOR_QUIET s after a use (a trap, a script or its
 * lock took it): the key again, AW_IX_WAYDOOR_USES uses at most. Named when the focus is never that door, the uses do
 * not open it, or it does not stand open AW_IX_WAYDOOR_SECONDS after the use */
static void door_frame(edict_t *p,usercmd_t *cmd){
    float amount=0;int dir=0,held=0,focus;unsigned aimed=0;char place[256];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","stopped at the door in the way: %s",AW_PlayerDead()?died_words():
             strcmp(sv.name,ix.scene)?"the scene changed":"a window or the console opened");
        return;
    }
    cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
    if(!AW_HingedDoorPose((unsigned)ix.door_ref,&amount,&dir,&held)){
        fail("blocked","the door in the way, reference %lu, is no longer in this scene",ix.door_ref);
        return;
    }
    if(!ix.door_phase){
        if(ix.door_k>=AW_IX_WAYDOOR_AIMS){
            fail("blocked","the use key's focus was not that door at any of %d crosshair positions from here: %s",
                 AW_IX_WAYDOOR_AIMS,ix.door_words);
            return;
        }
        door_view(p);
        if(++ix.frames<IX_FACE_FRAMES || realtime<ix.door_at+IX_FACE_SECONDS)return;
        focus=AW_SceneFocusKind();
        if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);
        if((unsigned long)aimed!=ix.door_ref){ix.door_k++;ix.frames=0;ix.door_at=realtime;return;}
        place_words(p,place,sizeof(place));
        say("%s: use on the door in the way: the focus is it (a hinged door), crosshair position %d of %d; the use key's "
            "command; at %s",verb(),ix.door_k+1,AW_IX_WAYDOOR_AIMS,place);
        press_use();
        ix.door_uses++;ix.door_phase=1;ix.door_at=realtime;
        return;
    }
    door_view(p);
    if(!dir && amount>=AW_IX_WAYDOOR_OPEN){
        ix.doors++;
        place_words(p,place,sizeof(place));
        say("%s: the door in the way stands open after %.1f s (reference %lu); on; at %s",verb(),realtime-ix.door_began,
            ix.door_ref,place);
        stage(ix.door_from);
        AW_InteractWalkStart(&ix.walk,realtime);ix.evade_until=0;ix.avoiding=0;
        return;
    }
    if(dir>0){
        if(held){
            if(!ix.door_backed){
                ix.door_backed=1;
                place_words(p,place,sizeof(place));
                say("%s: the door in the way holds against the player in its swing: the back key; at %s",verb(),place);
            }
            cmd->forwardmove=-walk_speed();
        }
        if(realtime>ix.door_at+AW_IX_WAYDOOR_SECONDS)
            fail("blocked","the door in the way did not stand open %ld s after the use (%ld of 90 degrees%s): %s",
                 (long)AW_IX_WAYDOOR_SECONDS,(long)amount,held?", held against the player":"",ix.door_words);
        return;
    }
    if(realtime<ix.door_at+AW_IX_WAYDOOR_QUIET)return;
    if(ix.door_uses>=AW_IX_WAYDOOR_USES){
        fail("blocked","the use key on the door in the way %d times did not open it: %s",ix.door_uses,ix.door_words);
        return;
    }
    place_words(p,place,sizeof(place));
    say("%s: the door in the way did not turn %.2f s after the use (a trap, a script or its lock took it): the use key "
        "again; at %s",verb(),AW_IX_WAYDOOR_QUIET,place);
    ix.door_phase=0;ix.frames=0;ix.door_at=realtime;
}
/* ---- the local route (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, aw_localroute.h) ----
 * Every walk of a path run that the path grid does not cover is planned before it is walked: the way to the grid
 * route's first point and from its last one to the target, the target nearer than the grid's points (the straight
 * rule), no grid toward it, and a stalled stretch. The plan is a search on a lattice round the player, each step
 * judged by his own movement (aw_localroute.c); he walks it by his own keys, his view on a point a little ahead along
 * it. A plan that cannot reach the goal walks to its best point, the next plan searched meanwhile from there; a stall
 * on it remembers that approach (where, which way) as failed and plans again from where he stands; with no way on the
 * three lattices: the grid route when there is one, else blocked, by the area searched and what closed it. */
enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};   /* LR_END_RV: the recovery's way to a validated stretch's entry */
/* GOTO-VALIDATED-ROUTE-RECOVERY-77 (below local_frame): a waypoint walk's blocked end offered to the recovery first
 * (END its words, of SIZE: the recovery's own clauses added when it gives up at once; 1 when it took over), a try of
 * it that did not get him on, its entry reached, a map border's handoff during it */
static int rv_blocked(edict_t *p,char *end,int size);
static void rv_retry(edict_t *p,const char *what,const char *why);
static void rv_arrived(edict_t *p);
static int rv_crossed(edict_t *p);
static int detour(edict_t *p,const char *what);
static void next_plan(edict_t *p);
static void lr_walk_again(void){
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
}
/* the plan's line: what it found, its counts, what closed its steps and what was met. GOTO-LOCAL-SEARCH-PROBE-CAP-77
 * (aw_localroute.h THE BUDGET): a plan cut at its probe limit says "search budget spent", and how much of its lattice
 * it expanded; "no way" is a lattice searched to its end; the frames it was searched in */
static void lr_words(const aw_lr_search_t *s,int st,char *out,int size){
    int k;char name[64];
    Q_snprintf(out,size,"%s, %d route point%s, %ld units of it checked",st==AW_LR_FOUND?"found":st==AW_LR_PARTIAL?
               s->spent?"part of the way, its search budget spent":"part of the way":s->spent?
               "search budget spent, no way found":"no way",s->points,s->points==1?"":"s",(long)s->length);
    /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: why it stopped (its probes spent, or no point left to expand), the popped point
     * nearest the goal on the level and whether a step was tried off the lattice's edge */
    if(st==AW_LR_NONE || s->spent)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", stopped %s, nearest %ld, edge %s",
                   s->spent?"at the probe limit":"with its queue empty",(long)(s->closest_flat+.5f),s->edge?"yes":"no");
    if(st==AW_LR_PARTIAL)Q_snprintf(out+strlen(out),size-(int)strlen(out),", %ld left to the goal by estimate",
                                    (long)s->left);
    Q_snprintf(out+strlen(out),size-(int)strlen(out),"; %ld probes in %ld frames",s->traces,s->frames);
    if(s->spent)Q_snprintf(out+strlen(out),size-(int)strlen(out)," (the plan's limit of %ld), %ld of the lattice's %d "
                           "points expanded",s->limit,s->expanded,s->cells);
    else Q_snprintf(out+strlen(out),size-(int)strlen(out),", %ld points expanded",s->expanded);
    Q_snprintf(out+strlen(out),size-(int)strlen(out),", %ld stood on; steps closed:",s->stood);
    for(k=1;k<AW_LR_KINDS;k++)
        if(s->closed[k])Q_snprintf(out+strlen(out),size-(int)strlen(out)," %s %ld",AW_LocalKindName(k),s->closed[k]);
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: its drops */
    if(s->drop_most>0)Q_snprintf(out+strlen(out),size-(int)strlen(out),"; drops of at most %ld: %ld open%s",
                                 (long)s->drop_most,s->drop_steps,s->fall_least>0?"":", none too deep");
    if(s->drop_most>0 && s->fall_least>0)Q_snprintf(out+strlen(out),size-(int)strlen(out),", the shallowest too deep %ld",
                                                    (long)(s->fall_least+.5f));
    /* GOTO-WAYPOINT-BELOW-NO-DROP-77: its slides (aw_localroute.h SLIDES) */
    if(s->drop_most>0 && s->slide_steps)Q_snprintf(out+strlen(out),size-(int)strlen(out),", slides %ld open",
                                                   s->slide_steps);
    /* ROUTE-WALK-SWIM-POINT-NO-WAY-77: its swims (aw_localroute.h SWIMS); ROUTE-WALK-DETOUR-LEAVES-LINE-77: its corridor */
    if(s->swim)Q_snprintf(out+strlen(out),size-(int)strlen(out),"; swims at %ld: %ld steps open, %ld into the water",
                          (long)s->swim_z,s->swim_steps,s->swim_entries);
    if(s->corridor_half>0)Q_snprintf(out+strlen(out),size-(int)strlen(out),"; searched within %ld of the leg's drawn "
                                     "line",(long)s->corridor_half);
    if(s->blocker_n)Q_snprintf(out+strlen(out),size-(int)strlen(out),"; met:");
    for(k=0;k<s->blocker_n;k++){
        AW_PathfindBlockerName(s->blockers[k],name,sizeof(name));
        Q_snprintf(out+strlen(out),size-(int)strlen(out),"%s %s",k?",":"",name);
    }
}
/* the run ends with no way: the grid route when the run has one to fall back on is the caller's; auto: the teleport */
static void lr_blocked(edict_t *p,const char *fmt,...){
    char detail[512];va_list ap;
    va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);
    stop_run_key();
    if(falls_back()){   /* auto, or the assisted lane (MSQ-ASSISTED-LANE-75) */
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"the local route: %s",detail);
        say("%s: %s; teleport-assisted",verb(),detail);to_teleport();return;
    }
    fail("blocked","%s",detail);
}
/* a plan from where he stands, on lattice ix.lr_k: the keys let go while it is searched */
static void lr_plan(edict_t *p){
    if(!AW_PathfindLocalBegin(p,ix.lr_goal,ix.lr_level,ix.lr_reach,ix.lr_k,NULL)){
        lr_blocked(p,"the local route's %lu bytes could not be allocated",AW_PathfindLocalBytes());return;
    }
    ix.lr_searching=1;ix.lr_ahead=0;ix.lr_plans++;ix.lr_used=1;
    ix.bo=0;   /* WALK-WEDGED-BALMORA-CAIUS-77: a plan ends any back-out (one over a map border's handoff too) */
    stage(IX_LOCAL);
}
/* a waypoint point (in the file's units, as drawn) in this scene's: here()'s rule */
static int wp_local(const float *at,float *local){
    if(ix.map[0]){VectorCopy(at,local);return 1;}
    return AW_SourceToWorld(sv.name,at,local);
}
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77, ROUTE-WALK-DETOUR-LEAVES-LINE-77: the plans to GOAL (END: lr_start's) of a waypoint
 * walk on the ground (ix.ground) to its point: they swim (aw_localroute.h SWIMS) when the point lies under the water
 * (ix.swim: GOAL is at the water's surface, route_next) or he is in it (sv_phys.c SV_CheckWater, waterlevel 2: from his
 * own depth); their search is constrained to the band AW_LR_CORRIDOR_HALF either side of the leg's line as drawn, from
 * the point before to this one (aw_localroute.h THE CORRIDOR: the plan's points, not where the walk carries him between
 * them; the walk's first point has none). Every other plan (a grid route's leg, the recovery's, any other run's)
 * neither swims nor has a corridor, as before */
static void lr_shape(edict_t *p,const float *goal,int end){
    float a[3],b[3];int on=end==LR_END_TARGET && ix.spot && ix.ground && wp.on && !wp.finding;
    AW_PathfindLocalSwim(on && (ix.swim || p->v.waterlevel>=2),ix.swim?goal[2]:p->v.origin[2]+AW_LR_SWIM_DEPTH);
    if(on && wp.leg_from_ok && wp.leg_to_ok && wp_local(wp.leg_from,a) && wp_local(wp.leg_to,b))
        AW_PathfindLocalCorridor(a,b,AW_LR_CORRIDOR_HALF);
    else AW_PathfindLocalCorridor(NULL,NULL,0);
}
static void lr_start(edict_t *p,const float *goal,int level,float reach,int end,const char *why){
    /* the stalls are counted per goal: planned again to the same one, its count goes on (no round without end) */
    if(!ix.lr_used || ix.lr_end!=end || fabs(goal[0]-ix.lr_goal[0])+fabs(goal[1]-ix.lr_goal[1])>1)ix.lr_stalls=0;
    VectorCopy(goal,ix.lr_goal);ix.lr_level=level;ix.lr_reach=reach;ix.lr_end=end;ix.lr_k=ix.lr_open=0;
    Q_snprintf(ix.lr_why,sizeof(ix.lr_why),"%s",why);
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: its plans' drops (lr_target), none to a grid point; a fall no landing survives:
     * every drop probed and refused, so the plan's end names the shallowest */
    if(end!=LR_END_TARGET)ix.lr_drop=0;
    ix.lr_drop_route=-1;ix.lr_falling=IX_DROP_NONE;
    AW_PathfindLocalDrops(ix.lr_drop?ix.lr_drop_most>0?ix.lr_drop_most:0.01f:0,AW_LR_FALL_LOOK,ix.lr_land_lo,
                          ix.lr_land_hi);
    lr_shape(p,goal,end);   /* its swims and its corridor */
    lr_plan(p);
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76 (aw_interact.h AW_InteractDropMost): the health a landing from HEIGHT original units
 * costs the player now, by aw_move.c player_fall's own rule (AW_MoveFallLoss from his Acrobatics, the Jump effect and
 * his fatigue: fFallDamageDistanceMin and the Acrobatics rule of OpenMW apps/openmw/mwmechanics/character.cpp) */
static float drop_loss(void *ctx,float height){
    const aw_move_inputs_t *in=(const aw_move_inputs_t *)ctx;
    return AW_MoveFallLoss(height,in->acrobatics,in->jump,in->fatigue,in->fatigue_max,NULL);
}
/* no fall damage in god mode (aw_move.c player_fall) */
static int no_fall_damage(edict_t *p){return ((int)p->v.flags&FL_GODMODE)!=0;}
/* whether the plans to GOAL take drops: a path run's target in this scene (not toward another map, not a window's
 * end) that no place on his floor can use and that lies below (aw_interact.h AW_InteractDropWanted), the floor it is
 * used from in *LO *HI as the box's middle stands on it (AW_InteractDropWindow from the eye's height over it); a point
 * (dbg goto point) once it was reached on the level on another floor (spot_frame), more than a step below, within a
 * step of its height; never past the run's AW_IX_DROPS_MAX. GOTO-WAYPOINT-BELOW-NO-DROP-77: a point on the ground (a
 * waypoint walk, ix.ground: its points' heights are not judged, so spot_frame's other floor never comes) from the
 * first plan to it: the floor under it (the plans' probe, the box dropped there from a step over him down
 * AW_LR_FALL_LOOK) more than a step below him and lower than the steepest walkable slope reaches from his place over
 * the level way to it: within a step of that floor's box height. A floor that a walk down can reach takes no drops:
 * a plan with drops ends at the first place of that height anywhere round him (aw_localroute.h DROPS). Up to
 * v0.0.77-dev3 such a walk never took drops: q017's point 2 in Balmora, 90 under the raised floor he stood on */
static int drop_wanted(edict_t *p,const float *goal,float *lo,float *hi){
    float eye[3],over,eye_lo,eye_hi;
    if(!ix.path || ix.far || ix.window || ix.lr_drops>=AW_IX_DROPS_MAX)return 0;
    if(ix.spot && ix.ground){
        float z,nz,flat=flat_to(p,goal);
        if(AW_PathfindFloorUnder(p,goal[0],goal[1],p->v.origin[2]+AW_LR_STEP_HEIGHT,p->v.origin[2]-AW_LR_FALL_LOOK,
                                 &z,&nz)!=AW_LR_OPEN)return 0;
        if(!(z<p->v.origin[2]-AW_LR_STEP_HEIGHT-flat*AW_LR_SLOPE_RISE))return 0;
        *lo=z-AW_LR_STEP_HEIGHT;*hi=z+AW_LR_STEP_HEIGHT;
        return 1;
    }
    if(ix.spot){
        if(!ix.lr_floor || !(goal[2]<p->v.origin[2]-AW_LR_STEP_HEIGHT))return 0;
        *lo=goal[2]-AW_LR_STEP_HEIGHT;*hi=goal[2]+AW_LR_STEP_HEIGHT;
        return 1;
    }
    eye_of(p,eye);
    if(!AW_InteractDropWanted(ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance()))return 0;
    if(!AW_InteractDropWindow(0,!ix.being && ix.measured?ix.lo[2]:ix.aim[2],!ix.being && ix.measured?ix.hi[2]:ix.aim[2],
                              use_reach(),stop_distance(),&eye_lo,&eye_hi))return 0;
    over=eye[2]-p->v.origin[2];
    *lo=eye_lo-over;*hi=eye_hi-over;
    return 1;
}
/* the drops of the plans to GOAL (drop_wanted): the deepest fall he survives now with his health (AW_IX_DROP_SPARE
 * left; no limit to AW_LR_FALL_LOOK in god mode), said */
static void drop_setup(edict_t *p,const float *goal){
    aw_move_inputs_t in;float lo,hi,eye[3];char band[224];int god=no_fall_damage(p);
    ix.lr_drop=drop_wanted(p,goal,&lo,&hi);
    if(!ix.lr_drop)return;
    AW_MovePlayerInputs(&in);
    ix.lr_land_lo=lo;ix.lr_land_hi=hi;
    ix.lr_drop_most=AW_InteractDropMost(god?NULL:drop_loss,&in,AW_ActorHealth(p),AW_LR_FALL_LOOK/AW_MOVE_UNIT_SCALE)*
                    AW_MOVE_UNIT_SCALE;
    eye_of(p,eye);
    if(ix.spot)Q_snprintf(band,sizeof(band),"the point%s is %ld below him on another floor",ix.ground?"'s floor":"",
                          (long)(p->v.origin[2]-(ix.ground?(lo+hi)*.5f:goal[2])+.5f));
    else AW_InteractBandWords(ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance(),band,(int)sizeof(band));
    say("%s: path: %s: the local route takes drops, stepping off a ledge as the player does, to the floor where the "
        "box's middle stands at %ld to %ld (he stands at %ld); a fall of at most %ld (%ld of the original's): %s",verb(),
        band,(long)lo,(long)hi,(long)p->v.origin[2],(long)ix.lr_drop_most,(long)(ix.lr_drop_most/AW_MOVE_UNIT_SCALE),
        god?"no fall damage in god mode":ix.lr_drop_most>0?"the deepest whose landing leaves him at least 1 health":
        "no landing leaves him 1 health");
    if(!god)say("%s: path: his health %ld, Acrobatics %ld, the Jump effect %ld, fatigue %ld of %ld (the game's fall rule)",
                verb(),(long)AW_ActorHealth(p),(long)in.acrobatics,(long)in.jump,(long)in.fatigue,(long)in.fatigue_max);
}
/* the health a fall of HEIGHT map units costs him now (0 in god mode) */
static float drop_cost(edict_t *p,float height){
    aw_move_inputs_t in;
    if(no_fall_damage(p) || !(height>0))return 0;
    AW_MovePlayerInputs(&in);
    return drop_loss(&in,height/AW_MOVE_UNIT_SCALE);
}
/* WALK-FALLS-OFF-RAMP-EDGE-78: how near a route point or a goto point (on the level) a plan to it ends: the point's own
 * reach, the frame counted at most IX_PLAN_FRAME. The reach a point is judged with grows with the frame (a step past it in
 * one frame), and a plan begun in a slow frame took it for its goal: in Arkngthand's Hall of Centrifuge (map ri0affe0bf72,
 * Interior) a plan to the point -19 616 55 begun in a frame of 95 ms ended 31 from it on the landing 190 over it, where one
 * begun in a fast frame (12) found the ramp down to it; the walk then dropped, for 18 of his 55 health */
#define IX_PLAN_FRAME .02f
static float plan_reach(edict_t *p){
    float dt=(float)host_frametime;
    return AW_RoutePointReach(p->v.maxs[0],walk_speed(),dt<IX_PLAN_FRAME?dt:IX_PLAN_FRAME);
}
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76: how near on the level the local route to the run's target ends. A measured
 * object's box (its goal: a load door's use box's middle, plan_route, else its point nearest the eye): within the use
 * reach less its margin at the height of that point over the eye (aw_interact.h AW_InteractLocalReach, at least the
 * walk's stop), the reach the use itself measures, so within it of the box too; the walk on from there is the WALK
 * stage's (a good place, or stalled within the reach with a clear line, or its focus). A walk within that reach of
 * GOAL already (stalled there: local_stall from the WALK stage) keeps the walk's stop: a way round what is in its
 * line (AW_InteractLocalEnd; the WALK stage alone says nothing: a walk begun near its target plans its first route
 * in it). A person or creature, an unmeasured target: the walk's stop; a point: a route point's reach (plan_reach); toward
 * another map or past a window: twice the least reach. Up to this fix (since 548ca76b9) a measured box's was the stop too: the Lower Waistworks door's use box lies
 * 34.8 behind where its doorway stops the player's box, and no lattice had a place within 32 of it */
static float lr_target_reach(edict_t *p,const float *goal){
    float eye[3];
    if(ix.spot)return plan_reach(p);
    if(ix.far || ix.window)return AW_PF_REACH_MIN*2;
    if(ix.being || !ix.measured)return stop_distance();
    eye_of(p,eye);
    return AW_InteractLocalEnd(ix.stage==IX_WALK,flat_to(p,goal),
                               AW_InteractLocalReach(ix.aim[2]-eye[2],use_reach(),stop_distance()),stop_distance());
}
/* to the run's target: plan_route's goal (a door's use box, a person's feet, a window's end), else the aim point; a
 * point given (dbg goto point) is the box's middle there, as the HUD gives the player's place, and its height counts
 * (another floor above or below is not it); a target's place is on the ground, the box's middle that much higher */
static void lr_target(edict_t *p,const char *why){
    float goal[3];
    if(ix.lr_goal_set){VectorCopy(ix.lr_plan_goal,goal);}
    else{VectorCopy(ix.aim,goal);}
    if(!ix.spot)goal[2]-=p->v.mins[2];
    /* a point's height counts once it was reached on another floor (spot_frame); before that the reach on the level
     * decides, as the walk judges it (a point typed a little off the ground's height is still reached) */
    drop_setup(p,goal);   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76 */
    lr_start(p,goal,ix.spot && ix.lr_floor,lr_target_reach(p,goal),LR_END_TARGET,why);
}
/* to the grid route's point LEG (its way off the grid, or a stalled stretch of it) */
static void lr_leg(edict_t *p,const char *why){
    const aw_pf_step_t *s=AW_PathfindStep(ix.leg);float goal[3];
    if(!s)return;
    VectorCopy(s->at,goal);goal[2]-=p->v.mins[2];
    ix.lr_leg_tried=ix.leg+1;
    lr_start(p,goal,0,plan_reach(p),LR_END_LEG,why);
}
/* the grid route taken (plan_route made it): its first point walked to by a local route when it lies that far off */
static void grid_go(edict_t *p){
    const aw_pf_step_t *s=AW_PathfindStep(ix.leg);
    ix.lr_grid_estimate=0;
    lr_walk_again();
    stage(IX_ROUTE);
    ix.lr_undo_legs=0;   /* taken: nothing to go back to */
    if(ix.path && s && flat_to(p,s->at)>=IX_LR_APPROACH)lr_leg(p,"to the grid route's first point");
}
/* the local route preferred to the grid route and then no way on: the grid route after all (its totals counted again),
 * from its first point not yet walked. 0 when the run has none to go back to */
static int grid_back(edict_t *p){
    if(ix.lr_undo_legs<=0 || !AW_PathfindStep(0))return 0;
    say("%s: path: no way on by the local route: the grid route after all, %d points",verb(),ix.lr_undo_legs);
    ix.route=IX_RK_GRID;ix.legs=ix.lr_undo_legs;ix.grid_used=1;ix.all_legs+=ix.lr_undo_legs;
    ix.all_seams+=ix.lr_undo_seams;
    if(ix.leg>=ix.legs)ix.leg=0;
    grid_go(p);
    return 1;
}
static void lr_planned(edict_t *p,int st);
static void plan_route(edict_t *p);
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: a plan with drops that found none it survives: the shallowest refused and what its
 * landing would cost ("" none refused) */
static const char *drop_refused(edict_t *p,const aw_lr_search_t *s){
    static char out[224];float cost;
    out[0]=0;
    if(!ix.lr_drop || !(s->fall_least>0))return out;
    cost=drop_cost(p,s->fall_least);
    if(no_fall_damage(p))
        Q_snprintf(out,sizeof(out),"; refused: the way down by a drop of %ld, the shallowest found, deeper than the %ld a "
                   "drop's floor is looked for",(long)(s->fall_least+.5f),(long)AW_LR_FALL_LOOK);
    else
        Q_snprintf(out,sizeof(out),"; refused: the way down by a drop of %ld (%ld of the original's), the shallowest "
                   "found: its landing would cost %ld of his %ld health, and a fall of %ld at most leaves him 1",
                   (long)(s->fall_least+.5f),(long)(s->fall_least/AW_MOVE_UNIT_SCALE+.5f),(long)(cost+.5f),
                   (long)AW_ActorHealth(p),(long)ix.lr_drop_most);
    return out;
}
/* what a plan goes to: the grid route's point, or the run's target by its label */
static void lr_goal_name(char *to,int size){
    if(ix.lr_end==LR_END_LEG)Q_snprintf(to,size,"point %d of %d",ix.leg+1,ix.legs);
    else if(ix.lr_end==LR_END_RV && rv && rd.stuck)Q_snprintf(to,size,"the road %s",rv->route);
    else if(ix.lr_end==LR_END_RV && rv)Q_snprintf(to,size,"the entry of validated stretch %d",rv->e.stretch);
    else Q_snprintf(to,size,"%s",ix.label);
}
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77: a plan whose search was constrained to its leg's corridor (aw_localroute.h THE
 * CORRIDOR) and closed steps at its edge: what is in the way at its point nearest the goal FIRST (aw_pathfind.h
 * AW_PathfindLocalWall: the object by its name, reference and model and place, or the kind of ground; a CHIM placement,
 * found by a ray and never by the probe that closed the step, is said a candidate), then where that step ends and the
 * band the search was kept to; "" for any other plan. First, because the read-back keeps a done line's first 200
 * characters (tools/route_walks.py walk_records): up to 30e2c3b714 the corridor's numbers came first, and a name after
 * them was cut off behind a waypoint's point and long coordinates */
static void lr_corridor_words(const aw_lr_search_t *s,char *out,int size){
    float at[3],g[3];char name[128],global[48];const char *ground;int kind,candidate;
    out[0]=0;
    if(!(s->corridor_half>0) || !s->closed[AW_LR_CORRIDOR])return;
    kind=AW_PathfindLocalWall(at,name,sizeof(name),&candidate);
    global[0]=0;
    if(kind!=AW_LR_OPEN && !ix.map[0] && AW_WorldToSource(sv.name,at,g))
        Q_snprintf(global,sizeof(global)," (global %ld %ld %ld)",(long)g[0],(long)g[1],(long)g[2]);
    ground=kind==AW_LR_SOLID || kind==AW_LR_OPEN?NULL:AW_InteractGroundWords(kind);
    if(kind==AW_LR_OPEN)Q_snprintf(out,size,"in the way: none named");
    else Q_snprintf(out,size,"in the way%s: %s, the step closed at local %ld %ld %ld%s",candidate?" (a candidate)":"",
                    kind==AW_LR_SOLID?name:ground?ground:AW_LocalKindName(kind),(long)at[0],(long)at[1],(long)at[2],global);
    Q_snprintf(out+strlen(out),size-(int)strlen(out),"; the local route searched only within %ld of the leg's drawn line "
               "(from local %ld %ld to %ld %ld), %ld steps closed at that edge",(long)s->corridor_half,
               (long)s->corridor_a[0],(long)s->corridor_a[1],(long)s->corridor_b[0],(long)s->corridor_b[1],
               s->closed[AW_LR_CORRIDOR]);
}
/* SHIP-GUARD-FOLLOW-STOPS-BELOW-78: a person or creature walks on while the way to where it stood is walked: where it
 * stands now is planned to, the path grid weighed again (KEYS), once it is further than the walk's own stop from the
 * plan's goal, its height counted; at most IX_PERSON_PLANS times a run (one that never stands still is no round without
 * end). Up to v0.0.78-dev5 the last piece went straight to where it stood by then, and every plan after a stall still to
 * where it had stood: on the prison ship (map prison, Interior, cell "Imperial Prison Ship") the walk came up the stairs
 * to local 2 343 41, the guard had gone on along the upper deck, and the straight walk took the stairs down again and
 * ended under him at local 28 111 -9; its next plans went to the stairs' top, 252 behind him. 1: planned again */
static int person_moved(edict_t *p){
    float at[3],d[3],off;edict_t *e;char place[256];
    if(!ix.being || !ix.path || !ix.lr_goal_set || ix.far || ix.window || ix.person_plans>=IX_PERSON_PLANS)return 0;
    if(!here(at) || !(e=being_now(at)))return 0;
    VectorCopy(e->v.origin,at);at[2]+=e->v.mins[2];   /* its feet, as plan_route takes them */
    VectorSubtract(at,ix.lr_plan_goal,d);
    off=(float)sqrt(DotProduct(d,d));
    if(off<=IX_TALK_STOP)return 0;
    ix.person_plans++;
    place_words(p,place,sizeof(place));
    say("%s: path: %s has walked on, %ld from where the way was planned to: planned again to where it stands now (%d of at "
        "most %d a run); at %s",verb(),ix.label,(long)off,ix.person_plans,IX_PERSON_PLANS,place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
    ix.lr_goal_set=0;ix.lr_undo_legs=0;ix.lr_leg_tried=0;ix.lr_ahead=0;ix.lr_searching=0;ix.lr_grid_estimate=0;
    stage(IX_KEYS);
    return 1;
}
/* WALK-FALLS-OFF-RAMP-EDGE-78: a lattice with no way that says nothing of a pocket: a way led off it (its edge met), its probes
 * were spent, or ground in it was not loaded. Kept for the whole plan (ix.lr_open): the next, wider lattice's points stand
 * twice as far apart, so its own clean end does not make good what a finer one left */
static int lattice_open(const aw_lr_search_t *s){
    return s->edge || s->spent || s->closed[AW_LR_UNLOADED]>0;
}
/* WALK-FALLS-OFF-RAMP-EDGE-78: enclosed (every lattice from the first to S, the widest, searched to its end and none met its
 * edge: lattice_open; the grid route has no way out of there on foot either) with the point more than a step below him: the
 * way down by drops, as the player would step down, once a run. In Arkngthand's Hall of Centrifuge (map ri0affe0bf72,
 * Interior) a fight took him off the ramp's side into a pocket at local 32 692 178, the point -19 616 55 below: every plan
 * "no way", the walk blocked, where one step off its side, 93 down and no harm, leads on to the point */
static int pocket_down(edict_t *p,const aw_lr_search_t *s){
    if(!ix.spot || ix.ground || ix.far || ix.window || ix.lr_floor || ix.lr_end==LR_END_RV || ix.lr_open ||
       lattice_open(s) || !(ix.aim[2]<p->v.origin[2]-AW_LR_STEP_HEIGHT))return 0;
    ix.lr_floor=1;
    ix.lr_grid_estimate=0;ix.lr_undo_legs=0;ix.legs=0;ix.leg=0;ix.route=IX_RK_STRAIGHT;
    VectorCopy(ix.aim,ix.lr_plan_goal);ix.lr_goal_set=1;
    lr_walk_again();
    lr_target(p,"no way out on foot from here, the point below: with drops");
    return 1;
}
/* no way on the widest lattice and no back-out (WALK-WEDGED-BALMORA-CAIUS-77: spent, none from here, or it did not get
 * him out; ix.bo_said says which): the grid route again without that link, the grid route after all, else blocked by
 * the last plan's area and what closed its steps; ROUTE-WALK-DETOUR-LEAVES-LINE-77: a plan whose search was kept to its
 * leg's corridor says first what is in its way, then the corridor (first: lr_blocked keeps 512 characters, the
 * read-back 200, and the lattice's words come after) */
static void lr_no_way(edict_t *p){
    const aw_lr_search_t *s=AW_PathfindLocal();char words[448],to[96],end[640],corr[400];int n,m;
    ix.bo=0;
    if(!s){lr_blocked(p,"the local route's plan was lost");return;}
    if(ix.lr_end!=LR_END_RV && person_moved(p))return;   /* no way to where it stood: to where it stands now */
    if(pocket_down(p,s))return;
    lr_words(s,AW_LR_NONE,words,sizeof(words));
    lr_goal_name(to,sizeof(to));
    /* GOTO-VALIDATED-ROUTE-RECOVERY-77: the recovery's own way to an entry: that try did not get him on */
    if(ix.lr_end==LR_END_RV){
        rv_retry(p,"no way to its entry within the local route's lattices",ix.bo_said[0]?ix.bo_said+2:"");return;
    }
    if(ix.lr_end==LR_END_LEG){
        lr_walk_again();stage(IX_ROUTE);
        if(detour(p,ix.lr_why))return;   /* the grid route again without that link */
    }
    else if(grid_back(p))return;
    lr_corridor_words(s,corr,sizeof(corr));   /* ROUTE-WALK-DETOUR-LEAVES-LINE-77 */
    /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: the widest lattice's plan cut at its probe limit is not a lattice with no way; both
     * ends offered to the recovery the same way (GOTO-VALIDATED-ROUTE-RECOVERY-77) */
    if(s->spent)
        Q_snprintf(end,sizeof(end),"the local route's search budget spent: no way to %s found in %ld probes on its widest "
                   "lattice (%d by %d points %ld apart, %ld units a side, %ld of its %d points expanded) round local %ld %ld "
                   "%ld: %s%s%s",to,s->traces,s->size,s->size,(long)s->step,(long)AW_LocalSearchSpan(s),s->expanded,
                   s->cells,(long)(s->ox+(s->size/2)*s->step),(long)(s->oy+(s->size/2)*s->step),(long)s->z0,words,
                   drop_refused(p,s),ix.bo_said);
    else
        Q_snprintf(end,sizeof(end),"no way to %s within the local route's lattices (the widest %d by %d points %ld apart, "
                   "%ld units a side, searched to its end) round local %ld %ld %ld: %s%s%s",to,s->size,s->size,(long)s->step,
                   (long)AW_LocalSearchSpan(s),(long)(s->ox+(s->size/2)*s->step),(long)(s->oy+(s->size/2)*s->step),
                   (long)s->z0,words,drop_refused(p,s),ix.bo_said);
    /* ROUTE-WALK-DETOUR-LEAVES-LINE-77: the corridor and what is in its way before them, "; " between */
    n=(int)strlen(corr);m=(int)strlen(end);
    if(n){
        if(n+2+m>=(int)sizeof(end))m=(int)sizeof(end)-3-n;
        memmove(end+n+2,end,(size_t)m);end[n+2+m]=0;memcpy(end,corr,(size_t)n);end[n]=';';end[n+1]=' ';
    }
    if(rv_blocked(p,end,sizeof(end)))return;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: a validated stretch first */
    lr_blocked(p,"%s",end);
}
/* WALK-WEDGED-BALMORA-CAIUS-77: no way on the widest lattice from where he stands: out of the pocket along his own
 * trail first (aw_localroute.h THE BACK-OUT), IX_BACKOUTS a run at most. 1 when it began (its pick searched from the
 * next frame, the keys let go), 0 when spent or with no trail here (ix.bo_said then says so) */
static int backout_start(edict_t *p){
    if(!ix.path)return 0;
    if(ix.backouts>=IX_BACKOUTS){
        Q_snprintf(ix.bo_said,sizeof(ix.bo_said),"; the %d back-outs a run along his own trail spent",IX_BACKOUTS);
        return 0;
    }
    if(AW_PathfindBackoutBegin(p)!=AW_LR_RUNNING){
        Q_snprintf(ix.bo_said,sizeof(ix.bo_said),"; no back-out: no trail of his in this scene to back out along");
        return 0;
    }
    ix.backouts++;ix.bo=1;
    return 1;
}
/* the aim point seen by his eye (eye_of: lower while sneaking) with his box's middle at AT: no floor or wall between
 * (never an actor) */
static int seen_from(edict_t *p,const float *at){
    vec3_t eye,to;trace_t t;
    VectorCopy(at,eye);eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);VectorCopy(ix.aim,to);
    t=SV_Move(eye,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,p);
    VectorSubtract(to,eye,to);
    return (1-t.fraction)*(float)sqrt(DotProduct(to,to))<=ix.half+4;   /* as line_blocker's own allowance */
}
/* SHIP-GUARD-FOLLOW-STOPS-BELOW-78: 1 when the found plan S to a person or creature ends where he could not see it and
 * the grid route's own last point is better: it is seen from there, or that point is on its floor (within AW_LR_LEVEL)
 * and S's end is not. Neither: a counter or a low beam in the last line of sight says nothing for the grid, and the
 * checked way is weighed by its length as before. A local route ends within the walk's stop of its target on the level,
 * its height not counted (lr_target), so under someone on the deck above it "reached" the place below him. Up to
 * v0.0.78-dev5 that way, the shorter one, was taken instead of the grid route to his own deck: the opening's walk after
 * the ship's guard (reference 397568, map prison, Interior, cell "Imperial Prison Ship") from the stairs at local 8 306
 * 10, the guard on the upper deck at 9 225 43, went to the deck under him at height -9 and back and forth there until
 * the leg's time was up. A plan whose kept points stop short of its end (past AW_LR_POINTS) is not judged */
static int end_blind(edict_t *p,const aw_lr_search_t *s){
    vec3_t end;const aw_pf_step_t *g;const float *at;float x,y;
    if(!ix.being || ix.far || ix.window || ix.lr_end!=LR_END_TARGET || s->points<1)return 0;
    at=s->route[s->points-1];x=at[0]-ix.lr_goal[0];y=at[1]-ix.lr_goal[1];
    if(sqrt(x*x+y*y)>s->reach+s->step || seen_from(p,at))return 0;
    if(ix.lr_undo_legs<1 || !(g=AW_PathfindStep(ix.lr_undo_legs-1)))return 0;
    VectorCopy(g->at,end);end[2]-=p->v.mins[2];   /* a grid point is a place for his feet */
    if(seen_from(p,end))return 1;
    return fabs(at[2]-ix.lr_goal[2])>AW_LR_LEVEL && fabs(end[2]-ix.lr_goal[2])<=AW_LR_LEVEL;
}
/* WALK-FALLS-OFF-RAMP-EDGE-78: 1 when the found plan S to a point (dbg goto point) ends on another floor over or under it and
 * the grid route's own last point is on its floor. A plan to a point ends within the point's reach on the level, its height
 * not counted at first (lr_target: a point typed a little off the ground is still reached), so from a landing over the point
 * its few units always won over the way down, and the walk's straight last stretch stepped off the landing: Arkngthand, Hall
 * of Centrifuge (map ri0affe0bf72, Interior), from local 28 599 245 to the point -19 616 55: a plan of 19 units against a grid
 * route of 629 down the ramp, then a fall of 190 */
static int ends_elsewhere(const aw_lr_search_t *s){
    const float *at;float x,y,flat;
    if(!ix.spot || ix.ground || ix.far || ix.window || ix.lr_end!=LR_END_TARGET || s->points<1)return 0;
    at=s->route[s->points-1];x=at[0]-ix.lr_goal[0];y=at[1]-ix.lr_goal[1];flat=(float)sqrt(x*x+y*y);
    return flat<=s->reach+s->step && !AW_LocalLevelOk(at[2]-ix.lr_goal[2],flat);
}
static int end_off_floor(edict_t *p,const aw_lr_search_t *s){
    const aw_pf_step_t *g;
    if(!ends_elsewhere(s))return 0;
    if(ix.lr_undo_legs<1 || !(g=AW_PathfindStep(ix.lr_undo_legs-1)))return 0;
    return fabs(g->at[2]-p->v.mins[2]-ix.lr_goal[2])<=AW_LR_LEVEL;   /* a grid point is a place for his feet */
}
/* the same with no grid route waiting to be weighed: far from the point a plan that goes part of the way is taken instead
 * of the grid route, and a later one from nearer then ended on the landing with nothing to lose to (the same hall, from local
 * -105 555 271: 162 units to its edge, then the drop, 18 of his 55 health). 1: the grid route is to be planned again from
 * here and that way weighed against it; at most IX_REGRIDS a run, only where the run had one, never past a map border */
#define IX_REGRIDS 2
static int grid_again(const aw_lr_search_t *s,int st){
    /* A local search can run out of probes several plans after giving up the grid.
     * Compare from here, not from the previous grid start. Keep the ordinary open-country partial. */
    return !ix.lr_drop && !(ix.lr_grid_estimate>0) && ix.lr_undo_legs>0 && !ix.crossings &&
           ix.lr_regrids<IX_REGRIDS && ((st==AW_LR_FOUND && ends_elsewhere(s)) ||
           (st==AW_LR_PARTIAL && s->spent && ix.lr_end==LR_END_TARGET && !ix.far && !ix.window));
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no way on any lattice (or only part of the way to a goal within it, a step closed for a
 * remembered stop), and an earlier walk in this scene stopped somewhere on a local route: what stopped that one may be gone,
 * so its stops are forgotten and the plan made again. Once a run by itself (the run's own stops stay, and it starts with
 * none). In Andrano Ancestral Tomb (map ri8c361151ce, Interior) a walk stopped once in the doorway of the hinged door 332331
 * (local 258 1407 3456); the way through it, the only one down, was closed to every later plan */
static int earlier_stops(edict_t *p){
    int n=AW_PathfindFailsForget();
    if(!n)return 0;
    say("%s: path: no way to the goal found, and an earlier walk here stopped at %d place%s: no longer left out, planned "
        "again",verb(),n,n==1?"":"s");
    ix.lr_open=ix.lr_k=0;ix.lr_replans++;lr_plan(p);
    return 1;
}
/* a plan's end: the grid weighed, the next lattice, the route followed */
static void lr_planned(edict_t *p,int st){
    const aw_lr_search_t *s=AW_PathfindLocal();char words[448],to[96];
    if(!s){lr_blocked(p,"the local route's plan was lost");return;}
    ix.lr_traces+=s->traces;
    lr_words(s,st,words,sizeof(words));
    lr_goal_name(to,sizeof(to));
    say("%s: path: local plan %d (%s), lattice %d by %d points %ld apart round local %ld %ld %ld, toward %s at local "
        "%ld %ld %ld, %ld away within %ld%s: %s",verb(),ix.lr_plans,ix.lr_why,s->size,s->size,(long)s->step,
        (long)(s->ox+(s->size/2)*s->step),(long)(s->oy+(s->size/2)*s->step),(long)s->z0,to,
        (long)ix.lr_goal[0],(long)ix.lr_goal[1],(long)ix.lr_goal[2],(long)s->start_left,(long)s->reach,
        ix.lr_level?", its height counted":"",words);
    if((st==AW_LR_NONE || s->spent) && s->closest>=0){
        /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: where it stopped and how: the nearest popped point and its eight steps (+ open,
         * ? not tried, - closed from the other side, a digit the kind that closed it there: aw_localroute.h AW_LR_*; past 9
         * a letter, a 10: ROUTE-WALK-DETOUR-LEAVES-LINE-77) */
        char steps[9];int d,c=s->closest;
        for(d=0;d<8;d++)steps[d]=(char)((s->open[c]>>d&1)?'+':!(s->tried[c]>>d&1)?'?':!s->why[d]?'-':
                                        s->why[d]<10?'0'+s->why[d]:'a'+s->why[d]-10);
        steps[8]=0;
        say("%s: path: local plan %d stopped %s after %ld probes over %ld frames, the lattice's edge %s; the popped point "
            "nearest the goal at local %ld %ld %ld, %.1f from it (%.1f at the start, within %.1f ends it), its steps E NE "
            "N NW W SW S SE %s",verb(),ix.lr_plans,s->spent?"at the probe limit":"with its queue empty",s->traces,s->frames,
            s->edge?"reached":"not reached",(long)s->closest_at[0],(long)s->closest_at[1],(long)s->closest_at[2],
            s->closest_flat,s->start_left,s->reach,steps);
    }
    if(grid_again(s,st)){
        if(st==AW_LR_PARTIAL)
            say("%s: path: local search budget spent: the grid route planned again from here",verb());
        else say("%s: path: that way ends on another floor than the point, %ld %s it: the grid route planned again from here",
            verb(),(long)(fabs(s->route[s->points-1][2]-ix.lr_goal[2])+.5f),
            s->route[s->points-1][2]>ix.lr_goal[2]?"over":"under");
        ix.lr_regrids++;ix.lr_searching=0;
        ix.lr_regrid=1;plan_route(p);ix.lr_regrid=0;
        return;
    }
    if(ix.lr_grid_estimate>0){
        /* the grid against the checked way, both over the whole way left (aw_localroute.h AW_LocalPreferGrid).
         * GOTO-NO-DROP-TO-LOWER-FLOOR-76: a plan with drops is not weighed: the grid route ends on a floor that cannot
         * use the target either (floor_grid keeps it when its last floor can), so only no way here takes it.
         * SHIP-GUARD-FOLLOW-STOPS-BELOW-78: nor is a way whose end cannot see the person where the grid route's end is
         * better (end_blind). WALK-FALLS-OFF-RAMP-EDGE-78: nor one to a point that ends on another floor (end_off_floor) */
        int blind=st==AW_LR_FOUND && !ix.lr_drop && end_blind(p,s);
        int off_floor=st==AW_LR_FOUND && !ix.lr_drop && end_off_floor(p,s);
        /* nearest_before records end_nearest for the grid being weighed. A spent search has
         * not checked the way left across an obstacle such as Balmora's canal. */
        int spent=st==AW_LR_PARTIAL && s->spent && ix.nearest_before && !ix.lr_drop &&
                  ix.lr_end==LR_END_TARGET && !ix.far && !ix.window && !ix.crossings;
        int grid=st==AW_LR_NONE || blind || off_floor ||
                 (!ix.lr_drop && AW_LocalPreferGrid(s->length,s->left,ix.lr_grid_estimate)) || spent;
        say("%s: path: the grid route, %ld by estimate (to its first point, along it, on to the target), against %s: "
            "the %s",verb(),(long)ix.lr_grid_estimate,st==AW_LR_NONE?"no way found here off it":ix.lr_drop?
            "the checked way down by drops (its last point's floor cannot use it either)":blind?"the checked way, which "
            "ends out of its sight (a floor or a wall between; the grid route's end is better)":off_floor?"the checked way, "
            "which ends on another floor than the point (the grid route's end is on its floor)":spent?
            "a partial way at the probe limit (the grid reaches the nearest point)":"the checked way",
            grid?"grid route":"local route");
        if(grid){ix.lr_searching=0;grid_go(p);return;}
        /* the local route instead: the grid plan's totals taken back */
        ix.lr_grid_estimate=0;ix.route=IX_RK_STRAIGHT;ix.grid_used=ix.lr_undo_used;ix.all_legs-=ix.lr_undo_legs;
        ix.all_seams-=ix.lr_undo_seams;ix.legs=0;
    }
    if(st==AW_LR_NONE){
        if(lattice_open(s))ix.lr_open=1;   /* pocket_down */
        /* the next lattice, wider (GOTO-LOCAL-SEARCH-PROBE-CAP-77: AW_LocalNextLattice, never one that repeats this
         * plan point for point) */
        int next=AW_LocalNextLattice(ix.lr_k,s);
        if(next>=0){
            if(next>ix.lr_k+1)say("%s: path: the %d by %d lattice skipped, it would search the same points again (this "
                                  "plan met no edge of its lattice, the goal inside it); next the %d by %d one, points %ld "
                                  "apart",verb(),AW_LocalSize(ix.lr_k+1),AW_LocalSize(ix.lr_k+1),AW_LocalSize(next),
                                  AW_LocalSize(next),(long)AW_LocalSpacing(next));
            ix.lr_k=next;lr_plan(p);return;
        }
        if(s->closed[AW_LR_UNLOADED]>0 && ix.lr_end==LR_END_TARGET && (ix.far || ix.window || ix.cross)){
            /* toward another map: the ground ahead not loaded yet; straight on until the map border's handoff */
            say("%s: path: the ground ahead is not loaded yet: straight toward it",verb());
            ix.lr_searching=0;lr_walk_again();run_key();
            if(ix.far){stage(IX_FAR);return;}
            ix.window=0;stage(IX_WALK);return;
        }
        ix.lr_searching=0;
        if(earlier_stops(p))return;
        if(backout_start(p))return;   /* WALK-WEDGED-BALMORA-CAIUS-77: out of a pocket along his own trail first */
        lr_no_way(p);
        return;
    }
    if(st==AW_LR_PARTIAL && s->goal_inside && s->closed[AW_LR_FAILED]>0 && earlier_stops(p))return;
    ix.prev_ok=0;   /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: a new route, its move segments from its first frame on */
    AW_PathfindLocalTake();
    ix.lr_searching=0;ix.lr_ahead=0;ix.lr_seg=0;ix.lr_partial=st==AW_LR_PARTIAL;ix.lr_k=0;
    ix.lr_best_along=0;ix.lr_best_at=realtime;
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the route's drop, walked by drop_frame */
    ix.lr_drop_route=AW_PathfindLocalDrop(ix.lr_drop_from,ix.lr_drop_to);ix.lr_falling=IX_DROP_NONE;ix.lr_at_top=0;
    if(ix.lr_drop && ix.lr_drop_route<0){
        const char *why=drop_refused(p,s);
        Q_snprintf(ix.lr_drop_said,sizeof(ix.lr_drop_said),"%s",why[0]?why:
                   "; no drop to the floor it is used from within the local route's lattice from here");
    }
    if(ix.lr_drop_route>=0){
        float down=ix.lr_drop_from[2]-ix.lr_drop_to[2],cost=drop_cost(p,down);
        ix.lr_drop_said[0]=0;
        say("%s: path: the drop: from local %ld %ld %ld to local %ld %ld %ld, %ld down (%ld of the original's), after %d "
            "point%s of the route: its landing costs %s%ld of his %ld health; then planned on from where he lands",verb(),
            (long)ix.lr_drop_from[0],(long)ix.lr_drop_from[1],(long)ix.lr_drop_from[2],(long)ix.lr_drop_to[0],
            (long)ix.lr_drop_to[1],(long)ix.lr_drop_to[2],(long)(down+.5f),(long)(down/AW_MOVE_UNIT_SCALE+.5f),
            ix.lr_drop_route,ix.lr_drop_route==1?"":"s",no_fall_damage(p)?"nothing in god mode, ":"",
            (long)(cost+.5f),(long)AW_ActorHealth(p));
    }
    lr_walk_again();run_key();
}
/* WALK-WEDGED-BALMORA-CAIUS-77 (aw_localroute.h THE BACK-OUT): a back-out that does not get him out: said, and the
 * local route's no way as before (lr_no_way), its line ending with why */
static void backout_failed(edict_t *p,const aw_lr_back_t *b,const char *why){
    char place[256];
    Q_snprintf(ix.bo_said,sizeof(ix.bo_said),"; back-out %d of at most %d a run along his own trail: %s",ix.backouts,
               IX_BACKOUTS,why);
    place_words(p,place,sizeof(place));
    say("%s: path: no way out of the pocket along his own trail (%ld probes, %ld units back): %s; at %s",verb(),
        b->traces,(long)b->length,why,place);
    lr_no_way(p);
}
/* the pick searched: no way back out (why), or its way back walked from the next frame on */
static void backout_picked(edict_t *p,const aw_lr_back_t *b,int st){
    char why[160],name[64],heading[24],place[256];const float *e;
    ix.lr_traces+=b->traces;
    if(st!=AW_LR_FOUND){
        if(b->why==AW_LR_BACK_CLOSED){
            AW_PathfindBlockerName(b->blocker,name,sizeof(name));
            Q_snprintf(why,sizeof(why),"the way back closed %ld units back, at local %ld %ld %ld: %s (%s)",
                       (long)b->length,(long)b->at[0],(long)b->at[1],(long)b->at[2],AW_LocalKindName(b->kind),
                       b->blocker>=0?name:"the ground");
        }
        else if(b->why==AW_LR_BACK_ENDED && b->length<AW_LR_STEP)
            /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: a trail that ends where he stands is none to back out along */
            Q_snprintf(why,sizeof(why),"no trail of his to back out along: its %d point%s within %ld of where he is "
                       "stuck, another way open from none",b->n,b->n==1?"":"s",(long)(b->length+.5f));
        else if(b->why==AW_LR_BACK_ENDED)
            Q_snprintf(why,sizeof(why),"walked back over all %d points of it (%ld units), another way open from none",
                       b->n,(long)b->length);
        else if(b->why==AW_LR_BACK_SPENT)
            Q_snprintf(why,sizeof(why),"its %d probes spent %ld units back",AW_LR_BACK_TRACES,(long)b->length);
        else Q_snprintf(why,sizeof(why),"no trail of his in this scene to back out along");
        backout_failed(p,b,why);
        return;
    }
    e=b->route[b->points-1];
    AW_InteractViewWords((float)(Q_atan2(b->way[1],b->way[0])*180/M_PI),0,heading,sizeof(heading));
    place_words(p,place,sizeof(place));
    say("%s: path: no way on from here: backing out of a pocket along his own trail, %ld units back over %d of its points "
        "to local %ld %ld %ld, where another way is open (heading %s); back-out %d of at most %d a run; at %s",verb(),
        (long)b->length,b->points-1,(long)e[0],(long)e[1],(long)e[2],heading,ix.backouts,IX_BACKOUTS,place);
    ix.prev_ok=0;ix.bo=2;ix.bo_seg=0;ix.bo_best_along=0;ix.lr_best_at=realtime;
    lr_walk_again();
}
/* at the pick: the way into the pocket remembered as failed, said, and a plan again from here to the same goal */
static void backout_done(edict_t *p,const aw_lr_back_t *b){
    char place[256];int fails;float from[3];
    VectorCopy(b->from,from);
    fails=AW_PathfindBackoutTaken();ix.lr_fails+=fails;
    place_words(p,place,sizeof(place));
    say("%s: path: backed out of a pocket: from local %ld %ld %ld, now %ld from there on the level; the way into it remembered "
        "as failed (%d approach%s); back-out %d of at most %d a run; at %s; planned again from here",verb(),(long)from[0],
        (long)from[1],(long)from[2],(long)flat_to(p,from),fails,fails==1?"":"es",ix.backouts,IX_BACKOUTS,place);
    Q_snprintf(ix.lr_why,sizeof(ix.lr_why),"after backing out of a pocket");
    ix.lr_k=0;ix.lr_replans++;
    lr_walk_again();
    lr_plan(p);
}
/* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: a walked route's end passed in one frame's move (a long frame steps over
 * AW_LR_END_NEAR): on its last stretch (LAST), this frame's move from the last one on it within AW_LR_END_NEAR of END
 * (move_near; a placement is no move), and he within AW_LR_OFF_TRACK of it now. Its move segments are this route's own
 * frames only (ix.prev_ok cleared when a route is taken, a back-out picked and an end reached). The route's end only,
 * never a waypoint's credit (point_credit's own move segment is its stage's: stage() clears it) */
static int lr_passed(edict_t *p,const float *end,int last){
    float d=last?move_near(p,end):-1;
    move_seen(p);
    return d>=0 && d<=AW_LR_END_NEAR && flat_to(p,end)<=AW_LR_OFF_TRACK;
}
/* the back-out (LOCAL, ix.bo): its pick searched with the keys let go (AW_LR_FRAME_TRACES probes a frame), then its way
 * back walked by the player's own forward key, the view on a point AW_LR_LOOK on along it (aw_localroute.h
 * AW_LocalFollow), judged by the way made along it; its end only on its last stretch, near its last point (or passed in
 * a frame's move: lr_passed); no way made for AW_IX_STALL_SECONDS, or AW_LR_OFF_TRACK off its line: it did not get him
 * out (backout_failed). Never a teleport, never a forced position */
static void backout_frame(edict_t *p,usercmd_t *cmd){
    const aw_lr_back_t *b=AW_PathfindBackout();int st;float to[3],along=0,off=0;char why[160];
    if(ix.bo==1){
        cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
        ix.lr_frames++;
        if((st=AW_PathfindBackoutRun(p))==AW_LR_RUNNING)return;
        backout_picked(p,b,st);
        return;
    }
    if(AW_LocalFollow(b->route,b->points,p->v.origin,&ix.bo_seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off)==
       AW_LR_FOLLOW_END || lr_passed(p,b->route[b->points-1],ix.bo_seg==b->points-2)){
        backout_done(p,b);
        return;
    }
    if(along>ix.bo_best_along+AW_PF_PASSED){ix.bo_best_along=along;ix.lr_best_at=realtime;}
    if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS || off>AW_LR_OFF_TRACK){
        ix.bo=0;
        Q_snprintf(why,sizeof(why),"the walk back stopped %ld from its end, %s",(long)flat_to(p,b->route[b->points-1]),
                   off>AW_LR_OFF_TRACK?"off its line":"no way made along it for a second and a half");
        backout_failed(p,b,why);
        return;
    }
    AW_PathfindBend(p,b->route,b->points,ix.bo_seg,to);   /* WALK-FALLS-OFF-RAMP-EDGE-78 */
    face_way(p,to);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
}
/* the route's end reached: the next plan (part of the way), the grid route's point, or the target's last stretch */
static void lr_end_reached(edict_t *p){
    const aw_lr_search_t *s=AW_PathfindLocal();char place[256];
    ix.prev_ok=0;   /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: the next route's move segments are its own */
    if(ix.lr_partial){
        /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: the next plan searched while this one was walked begins at its last point;
         * he may stand past it (AW_LR_END_PAST, or a frame's move: lr_passed) or on another floor: that plan dropped
         * (its probes counted) and planned again from where he stands. Its start is its lattice's middle point */
        if(ix.lr_ahead && s){
            float dx=p->v.origin[0]-(s->ox+(s->size/2)*s->step),dy=p->v.origin[1]-(s->oy+(s->size/2)*s->step);
            if(dx*dx+dy*dy>AW_LR_END_NEAR*AW_LR_END_NEAR || fabs(p->v.origin[2]-s->z0)>AW_LR_STEP_HEIGHT){
                ix.lr_traces+=s->traces;ix.lr_ahead=0;
            }
        }
        ix.lr_stalls=0;   /* nearer by a part of the way: the stalls counted afresh */
        if(ix.lr_ahead==2 && s){ix.lr_ahead=0;lr_planned(p,s->state);return;}   /* searched while it was walked */
        if(ix.lr_ahead==1){ix.lr_ahead=0;ix.lr_searching=1;return;}             /* the rest with the keys let go */
        ix.lr_k=0;lr_plan(p);
        return;
    }
    ix.lr_ahead=0;   /* its stalls still counted: a stall on the last stretch plans on with them */
    /* GOTO-VALIDATED-ROUTE-RECOVERY-77: the recovery's way to an entry walked: its Join, never the walk's next point */
    if(ix.lr_end==LR_END_RV){
        if(rv && rvs.state==RV_APPROACH)rv_arrived(p);
        else lr_blocked(p,"the recovery's way to a validated stretch ended without its stretch");
        return;
    }
    place_words(p,place,sizeof(place));
    if(ix.lr_end==LR_END_LEG){
        say("%s: path: local route walked to point %d of %d; at %s",verb(),ix.leg+1,ix.legs,place);
        lr_walk_again();stage(IX_ROUTE);
        return;
    }
    say("%s: path: local route walked toward %s; at %s",verb(),ix.label,place);
    if(ix.far || ix.window){next_plan(p);return;}
    if(person_moved(p))return;
    lr_walk_again();stage(IX_WALK);   /* the last of it judged as the walk judges it (spot_frame, walk_frame) */
}
/* a stalled stretch (stall_next): that approach remembered as failed (a person's or creature's for a while), and a
 * local route round it: on the local route, planned again from here; on the grid route, to its point (once a point:
 * then the detour leaves the link out); else to the target. 0 when the run walks no path or its stalls are spent */
static int local_stall(edict_t *p,const float *to,const char *what,int being){
    float dir[2],len;char place[256],heading[24];
    if(!ix.path || ix.lr_stalls>=AW_LR_REPLANS)return 0;
    if(ix.stage==IX_ROUTE && ix.lr_leg_tried==ix.leg+1)return 0;
    dir[0]=to[0]-p->v.origin[0];dir[1]=to[1]-p->v.origin[1];len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);
    if(len<1)return 0;
    dir[0]/=len;dir[1]/=len;
    AW_PathfindFailAdd(p->v.origin,dir,being>0);ix.lr_fails++;ix.lr_stalls++;
    AW_InteractViewWords((float)(Q_atan2(dir[1],dir[0])*180/M_PI),0,heading,sizeof(heading));
    place_words(p,place,sizeof(place));
    say("%s: no nearer for a second and a half, in the way: %s; this approach (heading %s) remembered as failed%s; a "
        "local route round it (stall %d of %d); at %s",verb(),what,heading,being>0?" for a while":"",ix.lr_stalls,
        AW_LR_REPLANS,place);
    if(person_moved(p))return 1;
    if(ix.stage==IX_LOCAL){ix.lr_replans++;ix.lr_k=0;lr_plan(p);return 1;}
    if(ix.stage==IX_ROUTE){lr_leg(p,"a stalled stretch of the grid route");return 1;}
    lr_target(p,"a stalled walk");
    return 1;
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the route's drop (aw_localroute.h DROPS), walked as the player steps off a ledge, by
 * his forward key and his view only (no teleport, no levitation, nothing but the keys): from the route's way to the
 * drop's top (local_frame follows it no further), the view level on the top, then on the landing past it; off the
 * ground the key held until he is over the landing (IX_DROP_OVER on the level, or past it along the drop), then let go
 * (no air control left: he falls straight down); on the ground again more than a step lower he has landed: said with
 * the height and his health before and after, and the next plan from where he landed (lr_target, its drops weighed
 * again with the health he has now). A step down within a step's height is no drop: the walk to the landing goes on.
 * No nearer to the landing for AW_IX_STALL_SECONDS on the ground: that approach remembered as failed and planned again
 * from here (blocked once the stalls are spent). 1 when it took the frame */
static float drop_side(edict_t *p,const float *at){   /* where he is past AT along the drop (from its top on) */
    float dx=ix.lr_drop_to[0]-ix.lr_drop_from[0],dy=ix.lr_drop_to[1]-ix.lr_drop_from[1],len=(float)sqrt(dx*dx+dy*dy);
    if(len<1e-3f)return 0;
    return ((p->v.origin[0]-at[0])*dx+(p->v.origin[1]-at[1])*dy)/len;
}
static int drop_frame(edict_t *p,usercmd_t *cmd){
    aw_body_t body;float to[3],left,down,after;char place[256];
    if(ix.lr_falling==IX_DROP_NONE)return 0;
    AW_BodyStateOf(p,&body,0);
    cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
    if(ix.lr_falling==IX_DROP_STEP && !body.onground){   /* off the ledge */
        ix.lr_falling=IX_DROP_AIR;
        VectorCopy(p->v.origin,ix.lr_fall_from);ix.lr_fall_health=AW_ActorHealth(p);
        place_words(p,place,sizeof(place));
        say("%s: path: stepped off the ledge %ld from the drop's top on the level, %ld over its landing; at %s",verb(),
            (long)flat_to(p,ix.lr_drop_from),(long)(p->v.origin[2]-ix.lr_drop_to[2]),place);
    }
    if(ix.lr_falling==IX_DROP_AIR){
        if(!body.onground){   /* in the air: on toward the landing until over it */
            ix.lr_best_at=realtime;
            if(flat_to(p,ix.lr_drop_to)>IX_DROP_OVER && drop_side(p,ix.lr_drop_to)<0){
                face_way(p,ix.lr_drop_to);cmd->forwardmove=walk_speed();
            }
            return 1;
        }
        down=ix.lr_fall_from[2]-p->v.origin[2];
        if(down<=AW_LR_STEP_HEIGHT){ix.lr_falling=IX_DROP_STEP;return 1;}   /* a step down, no drop: on to the landing */
        ix.lr_drops++;ix.lr_falling=IX_DROP_NONE;ix.lr_drop_route=-1;
        after=AW_ActorHealth(p);
        place_words(p,place,sizeof(place));
        say("%s: path: landed %ld below where he stepped off (%ld of the original's), %ld from the landing planned on the "
            "level and %ld %s it, health %ld to %ld%s; drop %d of at most %d a run; at %s; planned on from here",verb(),
            (long)(down+.5f),(long)(down/AW_MOVE_UNIT_SCALE+.5f),(long)flat_to(p,ix.lr_drop_to),
            (long)(fabs(p->v.origin[2]-ix.lr_drop_to[2])+.5f),p->v.origin[2]<ix.lr_drop_to[2]?"below":"above",
            (long)ix.lr_fall_health,(long)after,no_fall_damage(p)?" (god mode: no fall damage)":"",ix.lr_drops,
            AW_IX_DROPS_MAX,place);
        lr_walk_again();
        lr_target(p,"from where he landed");
        return 1;
    }
    /* on the ground, walking off: to the top, then over the edge toward the landing */
    if(!ix.lr_at_top && (flat_to(p,ix.lr_drop_from)<=IX_DROP_OVER || drop_side(p,ix.lr_drop_from)>=0))ix.lr_at_top=1;
    {const float *on=ix.lr_at_top?ix.lr_drop_to:ix.lr_drop_from;VectorCopy(on,to);}
    left=flat_to(p,ix.lr_drop_to);
    if(left<ix.lr_drop_best-AW_PF_PASSED){ix.lr_drop_best=left;ix.lr_best_at=realtime;}
    if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS || (ix.lr_at_top && (left<=IX_DROP_OVER ||
                                                                      drop_side(p,ix.lr_drop_to)>=0))){
        /* he does not leave the ground there: what holds him is in the way, or the floor goes on */
        float dir[2];
        place_words(p,place,sizeof(place));
        ix.lr_falling=IX_DROP_NONE;ix.lr_drop_route=-1;ix.lr_best_at=realtime;
        dir[0]=ix.lr_drop_to[0]-p->v.origin[0];dir[1]=ix.lr_drop_to[1]-p->v.origin[1];
        {float len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]);if(len>1e-3f){dir[0]/=len;dir[1]/=len;}}
        if(ix.lr_stalls>=AW_LR_REPLANS){
            lr_blocked(p,"the step off the ledge toward local %ld %ld %ld did not leave the ground (%ld from its landing "
                       "on the level, after %d stall%s); at %s",(long)ix.lr_drop_to[0],(long)ix.lr_drop_to[1],
                       (long)ix.lr_drop_to[2],(long)left,ix.lr_stalls,ix.lr_stalls==1?"":"s",place);
            return 1;
        }
        AW_PathfindFailAdd(p->v.origin,dir,0);ix.lr_fails++;ix.lr_stalls++;ix.lr_replans++;
        say("%s: path: the step off the ledge did not leave the ground, %ld from its landing on the level: this approach "
            "remembered as failed, planned again from here (stall %d of %d); at %s",verb(),(long)left,ix.lr_stalls,
            AW_LR_REPLANS,place);
        lr_walk_again();
        lr_target(p,"the step off the ledge did not leave the ground");
        return 1;
    }
    face_way(p,to);cmd->forwardmove=walk_speed();
    return 1;
}
/* the route followed as far as its drop's top (drop_frame then): its points up to it */
static void drop_begin(edict_t *p){
    char place[256];
    ix.lr_falling=IX_DROP_STEP;ix.lr_at_top=0;ix.lr_drop_best=flat_to(p,ix.lr_drop_to);ix.lr_best_at=realtime;
    place_words(p,place,sizeof(place));
    say("%s: path: at the drop's top, local %ld %ld %ld (%ld from it on the level): walking off the ledge toward its "
        "landing at local %ld %ld %ld; at %s",verb(),(long)ix.lr_drop_from[0],(long)ix.lr_drop_from[1],
        (long)ix.lr_drop_from[2],(long)flat_to(p,ix.lr_drop_from),(long)ix.lr_drop_to[0],(long)ix.lr_drop_to[1],
        (long)ix.lr_drop_to[2],place);
}
/* LOCAL: the plan searched (the keys let go, AW_LR_FRAME_TRACES probes a frame), then its route walked by the player's
 * own forward key, the view on a point AW_LR_LOOK on along it (aw_localroute.h AW_LocalFollow); judged by the way made
 * along the route (a way round, away from the goal first, is progress); aside for people as every walk is; off the
 * route by AW_LR_OFF_TRACK: planned again from here; a stall: a door, a person, then a failed approach and a plan again
 * (local_stall), the stalls spent: blocked by name (auto: the teleport) */
static void local_frame(edict_t *p,usercmd_t *cmd){
    const float (*r)[3];int n,st;float to[3],along=0,off=0;const char *what;char place[256];
    if(cross_now())return;   /* the map border's handoff: CROSS (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) */
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the local route was stopped: %s",AW_PlayerDead()?died_words():
             strcmp(sv.name,ix.scene)?"the scene changed":"a window or the console opened");
        return;
    }
    /* a stuck walk's target may be in another map: its road leads there (THE STUCK WALK) */
    if((ix.far?!far_point(ix.aim):!aim_now()) && !rd.stuck){
        fail("missing reference","left the scene or died during the walk");return;
    }
    track(p);
    if(ix.usable && !ix.far && !rd.stuck && usable_now(p))return;   /* DBG-USE-WHEN-FOCUS-75 */
    if(ix.bo){backout_frame(p,cmd);return;}   /* WALK-WEDGED-BALMORA-CAIUS-77: out of a pocket along his trail */
    if(ix.lr_searching){
        cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
        ix.lr_frames++;
        if((st=AW_PathfindLocalRun())==AW_LR_RUNNING)return;
        lr_planned(p,st);
        return;
    }
    if(drop_frame(p,cmd))return;   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: off the ledge, in the air, the landing */
    r=AW_PathfindLocalRoute(&n);
    if(ix.lr_ahead==1 && AW_PathfindLocalRun()!=AW_LR_RUNNING)ix.lr_ahead=2;   /* the next plan, searched meanwhile */
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: a route with a drop followed to its top, then walked off it (drop_frame) */
    if(ix.lr_drop_route>=0 && ix.lr_drop_route<n)n=ix.lr_drop_route+1;
    /* GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: no route here is none walked (up to v0.0.77-dev2 it read as its end reached);
     * a walked route ends on its last stretch near its last point (aw_localroute.h AW_LocalFollow, or passed in a
     * frame's move: lr_passed), a drop's top by its own rule (AW_LocalFollowDrop within IX_DROP_OVER) */
    if(!r || n<1){lr_blocked(p,"the local route's checked way was lost before its end");return;}
    if(ix.lr_drop_route>=0)
        st=AW_LocalFollowDrop(r,n,p->v.origin,&ix.lr_seg,AW_LR_LOOK,IX_DROP_OVER,to,&along,&off);
    else{
        st=AW_LocalFollow(r,n,p->v.origin,&ix.lr_seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off);
        if(st!=AW_LR_FOLLOW_END && lr_passed(p,r[n-1],ix.lr_seg==n-2))st=AW_LR_FOLLOW_END;
    }
    if(st==AW_LR_FOLLOW_END){
        if(ix.lr_drop_route>=0){drop_begin(p);return;}
        lr_end_reached(p);
        return;
    }
    AW_PathfindBend(p,r,n,ix.lr_seg,to);   /* WALK-FALLS-OFF-RAMP-EDGE-78: a bend not cut over a ledge */
    /* part of the way: the next plan from its end, searched while this one is walked (not past a drop: planned again
     * from where he lands) */
    if(ix.lr_partial && !ix.lr_ahead && !ix.wait_until && !ix.evade_until && ix.lr_drop_route<0 &&
       AW_PathfindLocalBegin(p,ix.lr_goal,ix.lr_level,ix.lr_reach,0,r[n-1])){ix.lr_ahead=1;ix.lr_plans++;}
    if(off>AW_LR_OFF_TRACK && ix.lr_stalls<AW_LR_REPLANS){
        place_words(p,place,sizeof(place));
        say("%s: path: %ld off the local route's line: planned again from here; at %s",verb(),(long)off,place);
        ix.lr_stalls++;ix.lr_replans++;ix.lr_k=0;lr_plan(p);
        return;
    }
    if(along>ix.lr_best_along+AW_PF_PASSED){ix.lr_best_along=along;ix.lr_best_at=realtime;}
    if(waiting(p,to,cmd)){ix.lr_best_at=realtime;return;}
    if(going_round(p,to,cmd)){ix.lr_best_at=realtime;return;}
    if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS){
        ix.lr_best_at=realtime;
        if(door_next(p,to))return;   /* a hinged door in the way */
        what=walk_blocker(p,to);
        if(stall_next(p,to,what))return;
        place_words(p,place,sizeof(place));
        /* GOTO-VALIDATED-ROUTE-RECOVERY-77: the recovery's own way to an entry: that try did not get him on */
        if(ix.lr_end==LR_END_RV){rv_retry(p,"its way to the entry stalled, in the way",what);return;}
        if(ix.lr_end==LR_END_LEG){lr_walk_again();stage(IX_ROUTE);if(detour(p,what))return;}
        else if(grid_back(p))return;
        {
            char end[512];
            Q_snprintf(end,sizeof(end),"the local route stopped %ld from its goal after %d plan%s and %d stall%s, in the "
                       "way: %s; at %s",(long)flat_to(p,ix.lr_goal),ix.lr_plans,ix.lr_plans==1?"":"s",ix.lr_stalls,
                       ix.lr_stalls==1?"":"s",what,place);
            if(rv_blocked(p,end,sizeof(end)))return;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: a validated stretch first */
            lr_blocked(p,"%s",end);
        }
        return;
    }
    face_way(p,to);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    steer(p,to,flat_to(p,ix.lr_goal),cmd);
}

/* ---- THE RECOVERY OVER THE VALIDATED STRETCHES (GOTO-VALIDATED-ROUTE-RECOVERY-77; aw_routenet.h, docs/WAYPOINT_PATHS.md
 * "What a walk does with it") ----
 * A waypoint walk of the honest lane over the path grid, outdoors, that would end blocked (rv_blocked's three callers:
 * no way on the local route's widest lattice, its stalls spent, or the walk to the point stalled with no step left)
 * consults the table id1/route-stretches.lut round the player first: the stretches validated walks walked there. The
 * cheapest entry that leads on is approached by the walk's own local route (its search and budgets, LR_END_RV),
 * joined (AW_VSJoin), followed by the forward key along the stretch's samples to its exit (AW_LocalFollow, as a local
 * route is followed), and the point owed is handed back to the walk's own local route and check (lr_target, then
 * spot_frame): the recovery never counts a point and never moves rt.point. A fight holds it (AW_VSFightHold). A try
 * that does not get him on (no way to the entry, not joined, off the stretch's line, stalled on it, or the walk stalled
 * again after the hand-back) marks its stretch tried and consults again, AW_VS_TRIES a point at most; then, or with no
 * stretch usable, the walk's own blocked end with the tries said. A missing, old, newer or damaged table: one line a
 * session, and the walk ends as it does without one. Never a teleport, a forced position, a skipped point or a looser
 * arrival. Its block (rv_t) is allocated at a Consult and freed when it hands the point back or ends, and with every
 * run's end (finish, a new run, New Game) */
static int rv_wanted(void){
    return wp.on && rt.r.points && ix.spot && ix.path && !ix.map[0] && !ix.far && !wp.interior && !wp.finding &&
           !wp.use_run && !falls_back() && outdoors();
}
/* one clause into rvs.said ("try 1 (stretch 12 of route x): ...; ..."), kept to its buffer */
static void rv_note(const char *fmt,...){
    va_list ap;int n=(int)strlen(rvs.said);
    if(n && n<(int)sizeof(rvs.said)-2){rvs.said[n++]=';';rvs.said[n++]=' ';rvs.said[n]=0;}
    va_start(ap,fmt);vsnprintf(rvs.said+n,sizeof(rvs.said)-n,fmt,ap);va_end(ap);
}
/* the try now, as its lines name it */
static void rv_try_words(char *out,int size){
    if(rd.stuck){Q_snprintf(out,size,"the road %s",rv?rv->route:"ahead");return;}
    if(!rv){Q_snprintf(out,size,"try %d",rvs.tries);return;}
    Q_snprintf(out,size,"try %d (stretch %d of route %s%s, its points %d to %d)",rvs.tries,rv->e.stretch,rv->route,
               rv->own?", this walk's own":"",rv->e.from,rv->e.to);
}
/* a fight: someone fights the player (aw_combat.c AW_PlayerInCombat), or he is down (aw_combat_input_locked) */
static int rv_fighting(void){return AW_PlayerInCombat() || player_down();}
/* the nearest of the player's fighters (aw_combat.c AW_CombatPlayerFighter: the original's units), -1 none */
static float rv_nearest(void){
    float d,most=-1;int n;
    for(n=0;AW_CombatPlayerFighter(n,&d,NULL,NULL);n++)if(most<0 || d<most)most=d;
    return most;
}
/* the places of the player's fighters now (global), kept away from after a fight's hold that ended with them */
static void rv_fighters_keep(void){
    struct edict_s *e[RV_FIGHTERS];int n=AW_CombatFighterEdicts(e,RV_FIGHTERS),k,fights_player;
    rvs.nfighters=0;
    for(k=0;k<n;k++){
        fights_player=0;
        if(!e[k] || e[k]->free || AW_CombatActorState(e[k])!=1)continue;
        if(AW_CombatTargetOf(e[k],&fights_player)!=NULL || !fights_player)continue;
        if(AW_WorldToSource(sv.name,e[k]->v.origin,rvs.fighters[rvs.nfighters]))rvs.nfighters++;
    }
}
/* the recovery given up from inside it: the walk's own end it stands for (a stuck walk's may be "not reached"), its tries said */
static void rv_end(edict_t *p){
    const char *how=rd.stuck?rvs.how:"blocked";
    (void)p;
    rvs.state=RV_DONE;rv_free();stop_run_key();
    if(rd.stuck){rs_over();rd.tries=RS_TRIES;}   /* a stuck walk's fight that does not end: no other road either */
    fail(how,"%s; recovery: %s",rvs.end,rvs.said[0]?rvs.said:"nothing more to try");
}
/* a fight while the recovery would consult or follow: it holds, the keys let go, until the fight is over (AFTER: the
 * state it goes back to) */
static void rv_hold(edict_t *p,int after){
    char place[256];
    rvs.state=RV_HOLD;rvs.after=after;rvs.fight_from=realtime;
    stop_run_key();
    place_words(p,place,sizeof(place));
    say("%s: recovery: a fight: held with the keys let go until it is over (%.0f s at most), then %s; at %s",verb(),
        AW_VS_FIGHT_WAIT,after==RV_FOLLOW?"on along the stretch":"the Consult",place);
    stage(IX_RECOVER);
}
static int rv_consult(edict_t *p);
static void rs_retry(edict_t *p,const char *what,const char *why);
static void rs_followed(edict_t *p);
static void rs_here(void);
static int rs_round(edict_t *p,int k,const char *why);
static int rs_ahead(edict_t *p,const float *to);
static void rv_hold_frame(edict_t *p){
    double held=realtime-rvs.fight_from;float nearest=rv_nearest();char place[256];
    int r=AW_VSFightHold(AW_PlayerInCombat(),player_down(),held,nearest);
    if(r==AW_VS_HOLD_WAIT)return;
    place_words(p,place,sizeof(place));
    if(r==AW_VS_HOLD_STOP){
        say("%s: recovery: the fight still counts after %.0f s, a fighter %ld from him (every one at least %ld away "
            "wanted): the walk's own end; at %s",verb(),held,(long)nearest,(long)AW_VS_FIGHT_CLEAR,place);
        rv_note("a fight held it %.0f s, a fighter still %ld from him",held,(long)nearest);
        rv_end(p);
        return;
    }
    AW_InteractHold(held);   /* the run's clocks moved on by the hold (as a message box's) */
    if(r==AW_VS_HOLD_AVOID){rvs.avoid=1;rv_fighters_keep();}
    say("%s: recovery: the fight %s after %.1f s%s; at %s",verb(),r==AW_VS_HOLD_AVOID?"still counts":"is over",held,
        r==AW_VS_HOLD_AVOID?", every fighter far: they and the places near them are kept away from":"",place);
    rvs.fight_from=0;
    if(rvs.after==RV_FOLLOW && rv){
        rvs.state=RV_FOLLOW;rv->best_at=realtime;ix.prev_ok=0;
        lr_walk_again();stage(IX_RECOVER);run_key();
        return;
    }
    rvs.state=RV_OFF;
    if(!rv_consult(p))rv_end(p);
}
/* no table this session (missing, older, newer, damaged): said once; every stalled walk ends as without one */
static void rv_no_table(int why){
    rvs.table=-1;
    say("%s: recovery: no validated stretches table this session (route-stretches.lut: %s): a stalled waypoint walk "
        "ends as it does without one",verb(),AW_VSWhy(why));
}
/* the approach to the entry taken: the walk's own local route to it (its height counted, no drop); at once the Join
 * when he stands within a route point's reach of it already */
static void rv_approach(edict_t *p){
    float reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    rvs.state=RV_APPROACH;
    ix.lr_grid_estimate=0;ix.lr_ahead=0;ix.lr_searching=0;ix.bo=0;
    lr_walk_again();
    /* a stuck walk as near as its check went: what is open was found open from there */
    if(rd.stuck)reach=AW_LR_END_NEAR;
    if(flat_to(p,rv->w.u.follow[0])<=(rd.stuck?2*AW_LR_END_NEAR:reach)){rv_arrived(p);return;}
    lr_start(p,rv->w.u.follow[0],1,reach,LR_END_RV,rd.stuck?"stuck, to a road":"to a validated stretch's entry");
}
/* CONSULT: the cells round him read (aw_routenet.h AW_VS_READ_MAX bytes at most, his own first), the ladder's rungs
 * until one ranks an entry, the cheapest whose follow reads taken and approached. 1 when it took over (a hold, an
 * approach); 0 with its words in rvs.said (none when there is no table) */
static int rv_consult(edict_t *p){
    FILE *f=NULL;long size,base;int cx[AW_VS_ROUND],cy[AW_VS_ROUND],n,k,i,why,rung=0,m=0,bad=0,over=0;aw_vs_file_t t;
    aw_vs_cell_t c;aw_vs_ask_t a;aw_vs_route_t r;aw_vs_loaded_t *l;float player[3];char place[256],lost[320],
        tried[96];
    if(rvs.table<0)return 0;
    if(!AW_WorldToSource(sv.name,p->v.origin,player)){rv_note("his place could not be put in the open world's units");
                                                      return 0;}
    com_fopen_buffer=AW_VS_FILE_BUFFER;size=COM_FOpenFile("route-stretches.lut",&f);com_fopen_buffer=0;
    if(size<0 || !f){if(f)fclose(f);rv_no_table(AW_VS_MISSING);return 0;}
    base=ftell(f);
    if((why=AW_VSOpen(f,base,size,&t))!=AW_VS_OK){fclose(f);rv_no_table(why);return 0;}
    rvs.table=1;
    /* no Consult in a fight (a table there: without one the walk ends as it does today, never held) */
    if(!rvs.avoid && rv_fighting()){fclose(f);rv_free();rv_hold(p,RV_OFF);return 1;}
    if(!rv && !(rv=(rv_t *)AW_TryMalloc(sizeof(*rv)))){
        fclose(f);rv_note("its %lu bytes could not be allocated",(unsigned long)sizeof(rv_t));return 0;
    }
    memset(rv,0,sizeof(*rv));
    n=AW_VSCellsRound(player,cx,cy);
    for(k=0;k<n;k++){
        if(AW_VSFindCell(f,base,&t,cx[k],cy[k],&c)<0)continue;
        if(rv->w.read+c.bytes>AW_VS_READ_MAX){over++;continue;}
        if(AW_VSCellRead(f,base,&t,&c,rv->w.u.cells+rv->w.read)!=AW_VS_OK){bad++;continue;}
        l=&rv->w.loaded[rv->w.ncells++];
        l->block=rv->w.u.cells+rv->w.read;l->bytes=c.bytes;l->cx=c.cx;l->cy=c.cy;rv->w.read+=c.bytes;
    }
    memset(&a,0,sizeof(a));
    VectorCopy(player,a.player);VectorCopy(ix.point,a.owed);   /* the point owed: the waypoint's own numbers */
    a.tried=rvs.tried;a.ntried=rvs.ntried;
    a.fighters=(const float (*)[3])rvs.fighters;a.nfighters=rvs.nfighters;
    for(rung=0;rung<AW_VS_RUNGS && rv->w.ncells;rung++){
        a.radius=AW_VSRung(rung);
        rv->w.nout=AW_VSConsult(rv->w.loaded,rv->w.ncells,&t,&a,rv->w.s.g,rv->w.out,rv->w.lost,&rv->w.nlost);
        if(rv->w.nout>0)break;
    }
    if(rung>=AW_VS_RUNGS)rung=AW_VS_RUNGS-1;
    /* the cheapest whose samples read through the cells read (in place over the scratch: aw_vs_work_t) */
    for(k=0;k<rv->w.nout;k++){
        rv->e=rv->w.out[k];
        if((m=AW_VSFollowSamples(rv->w.loaded,rv->w.ncells,&t,&rv->e,rv->w.s.g,rv->w.s.global))>=2)break;
        m=0;
    }
    if(m>=2 && AW_VSRouteRow(f,base,&t,rv->e.route,&r)){
        Q_snprintf(rv->route,sizeof(rv->route),"%s",r.name);
        rv->own=r.hash==wp_points_hash && r.bytes==wp_points_bytes;
    }else Q_snprintf(rv->route,sizeof(rv->route),"row %d",rv->e.route);
    fclose(f);
    /* the nearer ones that lost, and why: said with the Consult */
    lost[0]=0;
    for(i=0;i<rv->w.nlost;i++)
        Q_snprintf(lost+strlen(lost),(int)sizeof(lost)-(int)strlen(lost),"%s stretch %d %ld away (%s)",i?",":
                   "; not used:",rv->w.lost[i].stretch,(long)rv->w.lost[i].to_entry,AW_VSLostWords(rv->w.lost[i].lost));
    place_words(p,place,sizeof(place));
    tried[0]=0;
    if(rvs.ntried)Q_snprintf(tried,sizeof(tried),", %d stretch%s tried already",rvs.ntried,rvs.ntried==1?"":"es");
    if(m<2){
        say("%s: recovery: consulted: no validated stretch leads on within %ld of him (the original's units; %d cells "
            "round him read, %ld bytes%s%s%s)%s; at %s",verb(),(long)AW_VSRung(rung),rv->w.ncells,rv->w.read,
            over?", some over the read limit":"",bad?", some damaged and left out":"",tried,lost,place);
        rv_note("no validated stretch leads on within %ld of him%s",(long)AW_VSRung(rung),tried);
        rv_free();
        return 0;
    }
    /* the stretch in this map's units, where the cells were (they are read again at the next Consult) */
    rv->w.ncells=0;
    for(i=0;i<m;i++)if(!AW_SourceToWorld(sv.name,rv->w.s.global[i],rv->w.u.follow[i])){
        rv_note("the stretch's places could not be put in this map's units");rv_free();return 0;
    }
    rv->n=m;
    rvs.tried[rvs.ntried++]=rv->e.stretch;rvs.tries++;
    say("%s: recovery: try %d of %d for %s: validated stretch %d of route %s%s (its points %d to %d%s), its entry %ld "
        "from him, %ld along it to its exit, the exit %ld from the point (the original's units; within %ld, %d ranked%s)"
        "%s; to its entry at local %ld %ld %ld, %d samples to follow; at %s",verb(),rvs.tries,AW_VS_TRIES,ix.label,
        rv->e.stretch,rv->route,rv->own?" (this walk's own)":"",rv->e.from,rv->e.to,rv->e.flags&AW_VS_REVERSE?
        ", walked reversed":"",(long)rv->e.to_entry,(long)rv->e.along,(long)rv->e.from_exit,(long)AW_VSRung(rung),
        rv->w.nout,tried,lost,(long)rv->w.u.follow[0][0],(long)rv->w.u.follow[0][1],(long)rv->w.u.follow[0][2],m,place);
    rv_approach(p);
    return 1;
}
static int rv_blocked(edict_t *p,char *end,int size){
    int n;
    if(rvs.state==RV_DONE || rvs.table<0 || !rv_wanted())return 0;
    Q_snprintf(rvs.end,sizeof(rvs.end),"%s",end);
    if(rvs.state==RV_REJOIN)rv_note("after try %d the walk to the point stopped again",rvs.tries);
    rvs.state=RV_OFF;
    if(rvs.tries>=AW_VS_TRIES)rv_note("its %d tries for this point spent",AW_VS_TRIES);
    else if(rv_consult(p))return 1;
    rvs.state=RV_DONE;rv_free();
    n=(int)strlen(end);
    if(rvs.said[0] && n<size-1)Q_snprintf(end+n,size-n,"; recovery: %s",rvs.said);
    return 0;
}
static void rv_retry(edict_t *p,const char *what,const char *why){
    char words[160],place[256];
    if(rd.stuck){rs_retry(p,what,why);return;}
    rv_try_words(words,sizeof(words));
    rv_note("%s: %s%s%s",words,what,why && why[0]?": ":"",why?why:"");
    place_words(p,place,sizeof(place));
    say("%s: recovery: %s did not get him on: %s%s%s; at %s",verb(),words,what,why && why[0]?": ":"",why?why:"",place);
    rvs.state=RV_OFF;
    lr_walk_again();ix.lr_searching=0;ix.lr_ahead=0;ix.bo=0;
    if(rvs.tries>=AW_VS_TRIES){rv_note("its %d tries for this point spent",AW_VS_TRIES);rv_end(p);return;}
    if(!rv_consult(p))rv_end(p);
}
/* JOIN: at the entry within a route point's reach on the level, on its floor (the Consult's floor rule), standing (in
 * the water only where the stretch was swum), and the first step on along it open (a box trace to its next sample's
 * ground, or a step up onto it) */
static void rv_arrived(edict_t *p){
    aw_body_t b;float *entry,*next,flat,dz,reach,most,g[3];int standing,swimming,open,why;char words[160],place[256];
    if(!rv){lr_blocked(p,"the recovery's stretch was lost before its entry");return;}
    entry=rv->w.u.follow[0];next=rv->w.u.follow[1];
    flat=flat_to(p,entry);dz=entry[2]-p->v.origin[2];
    reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    most=(AW_VS_FLOOR_DZ+AW_VS_FLOOR_SLOPE*flat/AW_MOVE_UNIT_SCALE)*AW_MOVE_UNIT_SCALE;
    if(rd.stuck && rv->n<2){                 /* a place alone, a join from it next */
        if(fabs(dz)<=most)rs_followed(p);else rs_retry(p,"another floor than its place","");
        return;
    }
    AW_BodyStateOf(p,&b,0);
    standing=b.state==AW_BODY_GROUND || b.state==AW_BODY_SLOPE || b.state==AW_BODY_WADING;
    swimming=b.state==AW_BODY_SWIMMING;
    VectorCopy(next,g);g[2]+=p->v.mins[2];   /* the trail's z is the box's middle: the ground under it */
    open=AW_PathfindLineClear(p,g);
    if(!open){g[2]+=AW_LR_STEP_HEIGHT;open=AW_PathfindLineClear(p,g);}
    /* a stuck walk's road was checked as his movement takes the ground, up and down its steps: so its first step */
    if(!open && rd.stuck)open=AW_PathfindWayAhead(p,next,flat_to(p,next),NULL)==AW_LR_OPEN;
    why=AW_VSJoin(flat,dz,reach,most,standing,swimming,(rv->e.flags&AW_VS_SWIM)!=0,open);
    if(!open && rd.stuck && AW_VSJoin(flat,dz,reach,most,standing,swimming,(rv->e.flags&AW_VS_SWIM)!=0,1)==AW_VS_JOIN_OK &&
       rs_round(p,1,"its first step on"))return;
    rv_try_words(words,sizeof(words));
    place_words(p,place,sizeof(place));
    if(why!=AW_VS_JOIN_OK){
        char how[96];
        Q_snprintf(how,sizeof(how),"%s (%ld from it on the level, %ld %s it, %s)",AW_VSJoinWords(why),(long)flat,
                   (long)fabs(dz),dz>0?"below":"above",AW_BodyStateName(b.state));
        rv_retry(p,"not joined at its entry",how);
        return;
    }
    say("%s: recovery: %s: joined at its entry, %ld from it on the level, %ld %s it, %s: following its %d samples to "
        "its exit at local %ld %ld %ld; at %s",verb(),words,(long)flat,(long)fabs(dz),dz>0?"below":"above",
        AW_BodyStateName(b.state),rv->n,(long)rv->w.u.follow[rv->n-1][0],(long)rv->w.u.follow[rv->n-1][1],
        (long)rv->w.u.follow[rv->n-1][2],place);
    rvs.state=RV_FOLLOW;rv->seg=0;rv->best_along=0;rv->best_at=realtime;ix.prev_ok=0;
    lr_walk_again();stage(IX_RECOVER);run_key();
}
/* REJOIN: at the stretch's exit the point is the walk's again: its own local route to it and its own check (the walk
 * stage judges it, spot_frame); the block freed, the tries kept for this point */
static void rv_rejoin(edict_t *p){
    char words[160],place[256];
    if(rd.stuck){rs_followed(p);return;}
    rv_try_words(words,sizeof(words));
    place_words(p,place,sizeof(place));
    say("%s: recovery: %s: followed to its exit, %ld from the point on the level: the walk's own walk and check on from "
        "here; at %s",verb(),words,(long)flat_to(p,ix.aim),place);
    rvs.state=RV_REJOIN;rv_free();
    lr_walk_again();
    lr_target(p,"from a validated stretch's exit");
}
/* FOLLOW (IX_RECOVER): the stretch's samples followed by the player's own forward key, the view on a point AW_LR_LOOK
 * on along them (AW_LocalFollow, as a local route); aside for people as every walk is, a person in the way waited for
 * as the walk waits; off its line by AW_LR_OFF_TRACK or no way made for AW_IX_STALL_SECONDS: that try did not get him
 * on. A fight holds it (rv_hold) */
static void rv_frame(edict_t *p,usercmd_t *cmd){
    float to[3],along=0,off=0,*end;int st,side=0,being;const char *what;char how[64];
    cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;
    if(cross_now())return;   /* the map border's handoff: CROSS, then rv_crossed */
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the recovery was stopped: %s",AW_PlayerDead()?died_words():
             strcmp(sv.name,ix.scene)?"the scene changed":"a window or the console opened");
        return;
    }
    /* a stuck walk's target may be in another map: its road leads there */
    if(!rd.stuck && !aim_now()){fail("missing reference","left the scene or died during the walk");return;}
    if(rvs.state==RV_HOLD){rv_hold_frame(p);return;}
    if(rvs.state!=RV_FOLLOW || !rv){lr_blocked(p,"the recovery's stretch was lost while it was followed");return;}
    track(p);
    if(!rvs.avoid && rv_fighting()){rv_hold(p,RV_FOLLOW);return;}
    end=rv->w.u.follow[rv->n-1];
    st=AW_LocalFollow((const float (*)[3])rv->w.u.follow,rv->n,p->v.origin,&rv->seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,
                      &off);
    if(st!=AW_LR_FOLLOW_END && lr_passed(p,end,rv->seg==rv->n-2))st=AW_LR_FOLLOW_END;
    if(st==AW_LR_FOLLOW_END){rv_rejoin(p);return;}
    AW_PathfindBend(p,(const float (*)[3])rv->w.u.follow,rv->n,rv->seg,to);   /* WALK-FALLS-OFF-RAMP-EDGE-78 */
    if(rd.stuck && rs_ahead(p,to))return;
    if(off>AW_LR_OFF_TRACK){
        Q_snprintf(how,sizeof(how),"%ld off it",(long)off);
        rv_retry(p,"off the stretch's line",how);
        return;
    }
    if(along>rv->best_along+AW_PF_PASSED){rv->best_along=along;rv->best_at=realtime;}
    if(waiting(p,to,cmd)){rv->best_at=realtime;return;}
    if(going_round(p,to,cmd)){rv->best_at=realtime;return;}
    if(realtime-rv->best_at>AW_IX_STALL_SECONDS){
        rv->best_at=realtime;
        what=walk_blocker(p,to);
        being=AW_PathfindBeingAhead(p,to,0,&side);
        if(being>0 && ix.waits<AW_PF_WAITS){wait_for(p,what,being);return;}   /* as the walk waits for one */
        rv_retry(p,"no way made along the stretch for a second and a half, in the way",what);
        return;
    }
    face_way(p,to);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    steer(p,to,flat_to(p,end),cmd);
}
static int rv_crossed(edict_t *p){
    int i;float local[3];char place[256];
    if(rd.stuck && rv && rvs.state==RV_HOLD){   /* over the border in a fight: held again there, if it goes on */
        AW_InteractHold(realtime-rvs.fight_from);
        rvs.fight_from=0;rvs.state=rvs.after;
    }
    if(!rv || (rvs.state!=RV_FOLLOW && rvs.state!=RV_APPROACH)){rs_over();return 0;}
    /* the point owed not in this map, or the stretch not in its units: the walk's own from here (KEYS plans again in
     * this map's, a far walk when the point is in another), the try counted */
    if(!rd.stuck && !here(local)){
        rv_note("try %d: the point owed is not in %s, where the stretch led",rvs.tries,sv.name);
        rvs.state=RV_REJOIN;rv_free();
        return 0;
    }
    for(i=0;i<rv->n;i++)if(!AW_SourceToWorld(sv.name,rv->w.s.global[i],rv->w.u.follow[i])){
        rv_note("try %d: its stretch could not be put in %s's units",rvs.tries,sv.name);
        rvs.state=RV_REJOIN;rv_free();rs_over();
        return 0;
    }
    if(rd.stuck)rs_here();                   /* this map's from now on (rd_scene) */
    place_words(p,place,sizeof(place));
    say("%s: recovery: map border: the stretch's %d places and the point owed in %s's units now, its old plans dropped: "
        "%s on; at %s",verb(),rv->n,sv.name,rvs.state==RV_FOLLOW?"the follow goes":"the way to its entry is planned",
        place);
    if(rvs.state==RV_APPROACH){rv_approach(p);return 1;}
    rv->best_at=realtime;ix.prev_ok=0;
    lr_walk_again();stage(IX_RECOVER);run_key();
    return 1;
}
/* ---- THE ROADS THAT PASSED IN PLAY (WALK-STUCK-NEAREST-ROAD-77; aw_roadplan.h, docs/WAYPOINT_PATHS.md "The roads") ----
 * A path run (dbg goto or dbg interact with the word path) to a target of the open world further off than a local route
 * reaches asks once, at its first plan (plan_route), for a way over the roads that validated walks passed. Not a run
 * whose points were given it (a waypoint file, dbg goto route: they are its way), and not one that takes the teleport
 * where its walk stops (auto, the assisted lane). WHATEVER SAYS NO LEAVES THE RUN AS IT WAS: rd_ask changes nothing of the
 * run's own (ix), plan_route goes on from the same line as without the roads, and that run does not ask again. A table that
 * is missing, older, newer, damaged or made from another stretches table is no table for the whole session, said once */
static int rd_wanted(void){
    return ix.path && !ix.map[0] && !wp.on && !rt.r.points && !ix.lr_regrid && !falls_back() && outdoors();
}
static void rd_no_table(const char *file,const char *why){
    rd.table=-1;
    say("%s: roads: none to plan over this session (%s: %s): a walk plans as it does without them",verb(),file,why);
}
/* the stretches table F of SIZE bytes at BASE, read through by this run already (rd.pair): its header as it was */
static int rd_as_read(FILE *f,long base,long size,aw_vs_file_t *t){
    unsigned char h[AW_VS_HEADER];
    return !fseek(f,base,SEEK_SET) && fread(h,1,AW_VS_HEADER,f)==AW_VS_HEADER && AW_VSHeader(h,size,t)==AW_VS_OK &&
           t->index_hash==rd.pair.index_hash && t->size==rd.pair.size?AW_VS_OK:AW_VS_INDEX;
}
/* both tables open: every index row of the stretches table read and hashed (AW_VSOpen), once a run: a stuck walk closes them
 * while he walks and opens them at the end of every piece, and then its header alone is read; and the roads table's header
 * held against it. The plans and checks that follow each other keep them open (rd_give). Each plan hashes the roads' rows
 * anew as it reads them, and a cell is hashed whenever it is read. 1, or 0 with no table this session, none open */
static int rd_open(void){
    FILE *f=NULL;long size;aw_vs_file_t t;int why;
    if(rd.f && rd.s)return 1;
    com_fopen_buffer=AW_VS_FILE_BUFFER;size=COM_FOpenFile("route-stretches.lut",&f);com_fopen_buffer=0;
    if(size<0 || !f)why=AW_VS_MISSING;
    else{
        rd.s=f;rd.sbase=ftell(f);
        why=rd.pair.size?rd_as_read(f,rd.sbase,size,&t):AW_VSOpen(f,rd.sbase,size,&t);
    }
    if(why!=AW_VS_OK){rd_close();rd_no_table("route-stretches.lut",AW_VSWhy(why));return 0;}
    rd.pair=t;
    f=NULL;
    com_fopen_buffer=AW_VS_FILE_BUFFER;size=COM_FOpenFile("route-roads.lut",&f);com_fopen_buffer=0;
    if(size<0 || !f)why=AW_VR_MISSING;
    else{rd.f=f;rd.base=ftell(f);why=AW_VRLoadBegin(f,rd.base,size,&rd.pair,&rd.roads);}
    if(why!=AW_VR_OK){rd_close();rd_no_table("route-roads.lut",AW_VRWhy(why));return 0;}
    rd.table=1;
    return 1;
}
/* THE BLOCK: one for the whole plan, at most RD_BLOCK_MOST bytes, asked of exec's largest free block and given back before
 * the walk goes on, over the roads or not, and before the ground is checked (its own block, smaller, is taken after it);
 * none free is a no like the others. Today's way is weighed with it: the path
 * grid's route as plan_route would take it (the window's end where the way is long), its memory given back at once. A plan
 * then takes RD_FRAMES frames at most, the player standing with the keys let go, and the run's clocks do not count them */
#define RD_BLOCK_MOST 131072
#define RD_FRAMES 600
#define RD_LOOKS 1800         /* ... and all the ground checks of a run together at most so many */
AW_RESIDENT_GROWS("a plan over the roads that passed in play (WALK-STUCK-NEAREST-ROAD-77)",RD_BLOCK_MOST,1);
typedef char rd_check_fits_the_plans_block[sizeof(rd_check_t)<=RD_BLOCK_MOST?1:-1];
/* a refusal of the way to a road or from it is of the spot it was found from: forgotten once that spot is another */
static void rd_forget(const float *from,const float *to){
    int i,n=0,moved=1,other=1;
    if(rd.nrefused){
        float x=from[0]-rd.from[0],y=from[1]-rd.from[1];
        moved=x*x+y*y>AW_VR_BESIDE*AW_VR_BESIDE;
        x=to[0]-rd.to[0];y=to[1]-rd.to[1];
        other=x*x+y*y>AW_VR_BESIDE*AW_VR_BESIDE;
    }
    for(i=0;i<rd.nrefused;i++){
        if((moved && rd.refused[i].kind==AW_VR_NO_ENTRY) || (other && rd.refused[i].kind==AW_VR_NO_EXIT))continue;
        rd.refused[n++]=rd.refused[i];
    }
    rd.nrefused=n;
    if(moved)VectorCopy(from,rd.from);   /* else measured from where they were found, however he creeps on */
    if(other)VectorCopy(to,rd.to);
}
/* piece A is left out of the next plans in the direction it is gone, of a road its leg from the place row AT */
static void rd_refuse(const aw_vr_piece_t *a,long at){
    rd.refusals++;
    if(rd.nrefused<AW_VR_REFUSED)AW_VRPieceRefused(a,at,&rd.refused[rd.nrefused++]);
}
static void rs_on(edict_t *p);
static const char *rs_spent(void);
static int rd_begin(edict_t *p,const float *goal,const float *from,const float *to){
    float feet[3],stands[3],at[3],g[3],win[3];aw_pf_plan_t grid;const aw_pf_step_t *s;char why[160],about[192];int k;
    unsigned long largest;
    /* today's way: the grid's points, none when it finds no route: then straight there, as the local route goes */
    feet_of(p,feet);
    VectorCopy(goal,at);
    if(!AW_WorldToSource(sv.name,feet,stands) || !AW_WorldToSource(sv.name,goal,g))return 0;
    if(AW_RouteWindowGoal(stands,g,win)){VectorCopy(win,g);AW_SourceToWorld(sv.name,g,at);}
    /* a walk that is stuck has none: today's way is where it is stuck */
    if(!rd.stuck)AW_PathfindPlan(feet,at,g,&grid,why,sizeof(why),about,sizeof(about));
    rd.bytes=AW_VRPlanBlock(&rd.roads.t);
    rd.before=largest=AW_FastLargest();
    if(rd.bytes<=RD_BLOCK_MOST)rd.plan=(aw_vr_plan_t *)AW_TryMalloc((unsigned long)rd.bytes);
    if(!rd.plan){
        AW_PathfindFree();
        say("%s: roads: not planned: %ld bytes wanted%s, the largest free block %lu: it goes as without them",verb(),
            rd.bytes,rd.bytes>RD_BLOCK_MOST?", more than a plan may take":"",largest);
        return 0;
    }
    AW_VRPlanBegin(rd.plan,&rd.roads,from,to,rd.refused,rd.nrefused);
    if(!rd.stuck)AW_VRPlanToday(rd.plan,from);
    for(k=0;!rd.stuck && (s=AW_PathfindStep(k))!=NULL;k++){
        VectorCopy(s->at,at);at[2]-=p->v.mins[2];
        if(AW_WorldToSource(sv.name,at,g))AW_VRPlanToday(rd.plan,g);
    }
    if(!rd.stuck)AW_VRPlanToday(rd.plan,to);
    AW_PathfindFree();
    rd.began=realtime;rd.plans++;if(rd.stuck)rd.rs_plans++;
    rd.way=-1;rd.walked=0;rd.seen=0;
    say("%s: roads: planning over the roads that passed in play: a block of %ld bytes, the largest free one %lu",verb(),
        rd.bytes,largest);
    return 1;
}
static int rd_asks(edict_t *p,const float *goal){
    float at[3],from[3],to[3];
    rd.let_go=0;
    if(rd.plan || rd.check)rd_free();   /* the run plans anew while one was searched: that one is of a place he left */
    if(rd.asked || !rd_wanted() || rd.looked>=RD_LOOKS)return 0;
    rd.asked=1;rd.nruns=rd.open=rd.whole=rd.more=0;
    if(rd.table<0)return 0;
    VectorCopy(goal,at);
    if(!ix.spot)at[2]-=p->v.mins[2];   /* the roads' heights are a player's origin */
    if(!AW_WorldToSource(sv.name,p->v.origin,from) || !AW_WorldToSource(sv.name,at,to) || !AW_VRFar(from,to))return 0;
    if(!rd_open())return 0;
    Q_snprintf(rd.scene,sizeof(rd.scene),"%s",sv.name);rd.loads=AW_MwscriptServerSpawns();rd.stage=ix.stage;
    VectorCopy(at,rd.goal);
    rd.reach=lr_target_reach(p,goal);
    rd.level=ix.spot || ix.being || ix.plan_box?AW_LR_LEVEL:-1;   /* a place, a person, a door: on its floor */
    rd_forget(from,to);
    return rd_begin(p,goal,from,to);
}
/* plan_route's question with its GOAL (this scene's units, the target's feet; a point given is the box's middle there):
 * 1 when the roads take the run over, 0 when it plans as it does without them: no file of theirs is open then */
static int rd_ask(edict_t *p,const float *goal){
    if(rd_asks(p,goal))return 1;
    rd_free();
    return 0;
}
/* what was searched or checked is over: its block given back, the clocks moved on by the time it took, and the run plans
 * from the same line as without the roads: over them again, the tables still open, when it asks again (rd.asked 0), else
 * rd_ask closes them */
static void rd_go_on(edict_t *p){
    double held=realtime-rd.began;unsigned long before=0,least=0,round=0;
    if(rd.check){before=rd.check->before;least=rd.check->least;round=rd.check->round;}
    rd_give();
    if(before)say("%s: roads: the check held %lu bytes and %lu for ways round, given back: the largest free block %lu before, "
                  "%lu at the least, %lu now",verb(),(unsigned long)sizeof(rd_check_t),round,before,least,AW_FastLargest());
    AW_InteractHold(held);
    if(rd.stuck)rs_on(p);else plan_route(p);
}
/* THE GROUND CHECK (aw_roadplan.h THE PIECES): the way over the roads piece by piece in the order it is gone, from the
 * walks' own samples; what of it no walk went in that direction judged on the collision loaded now, from its start to its
 * end (aw_localroute.h A LINE: the player's own box and steps), the player standing with the keys let go,
 * AW_LR_FRAME_TRACES probes a frame (the last step's own past it, aw_localroute.h), a piece of the table a frame,
 * RD_LOOKS frames a run at most. Where the straight line
 * is shut a way round is searched by the local route's own search, on its first lattice (the way to a road or to the target
 * on its second too), and taken when it is no longer than the plan paid for the piece. A search ends within 3/4 of a step of
 * the place, on either side of what is in the way: what is left from there to the place is judged as the rest of the line
 * is, its length counted; shut, the same search goes on to another end. OPEN: the next piece. SHUT: refused in that
 * direction, and planned again without it, RD_PLANS plans a run at most; then the run goes as without the roads. The ground
 * not loaded where a step or a ledge is asked about, a search that could not tell, or the end past what one reaches: the
 * check ends there, and nothing from there on may be walked before it was checked from nearer by (rd.open).
 * FROM NEARER BY (RD_FOLLOW): it goes on once he stands at the end of what is open, with the piece it ended in: a road from
 * the last place before the ground was not loaded, a join or the way to the target from where they begin. A way to a road or
 * to the target further than a search reaches is gone in parts: as far as the straight line is open on the ground loaded,
 * or to where a search on the widest lattice comes nearer to it, or as far on its way as its ledges could be looked for,
 * its steps judged like all others; all parts together no longer than the plan paid for that way. The last part of the way
 * to the target may be longer, from so near that no roads are asked for. A check that ends where he stands already is the
 * last one */
static int rd_check_begin(edict_t *p){
    unsigned long largest=AW_FastLargest();
    rd.check=(rd_check_t *)AW_TryMalloc(sizeof(rd_check_t));
    if(!rd.check){
        say("%s: roads: not checked on the ground: its %lu bytes could not be allocated: it goes as without them",verb(),
            (unsigned long)sizeof(rd_check_t));
        return 0;
    }
    memset(rd.check,0,sizeof(rd_check_t));
    if(rd.more){rd.check->again=1;rd.check->piece=rd.next;rd.check->at=rd.next_at;}
    rd.more=0;
    rd.before=rd.check->before=largest;rd.check->least=AW_FastLargest();
    rd.began=realtime;
    return rd_open();
}
static int rd_on_road(const rd_check_t *c){return c->piece.kind==AW_VR_GO_ALONG || c->piece.kind==AW_VR_GO_BACK;}
static int rd_ends(const rd_check_t *c){return c->piece.kind==AW_VR_GO_ENTRY || c->piece.kind==AW_VR_GO_EXIT;}
/* the way of the piece may be gone in parts, each from where he stands: only where the check goes on from nearer by */
static int rd_parts(const rd_check_t *c){return RD_FOLLOW && c->here && rd_ends(c);}
static void rd_piece_words(const rd_check_t *c,char *out,int size){
    const aw_vr_piece_t *a=&c->piece;
    switch(a->kind){
    case AW_VR_GO_ENTRY:Q_snprintf(out,size,"the way to the road at its place %ld",a->to);break;
    case AW_VR_GO_JOIN:Q_snprintf(out,size,"the join from place %ld to place %ld",a->from,a->to);break;
    case AW_VR_GO_EXIT:Q_snprintf(out,size,"the way from the road at its place %ld to the target",a->from);break;
    case AW_VR_GO_END:Q_snprintf(out,size,"the target");break;
    default:Q_snprintf(out,size,"the road from place %ld to place %ld",a->from,a->to);break;
    }
}
/* the check ends: all of the way open (WHY NULL), or open up to the piece it stands at */
static void rd_checked(edict_t *p,const char *why){
    const rd_check_t *c=rd.check;char piece[96],on[96];float at[3];
    rd_piece_words(c,piece,sizeof(piece));
    rd.whole=!why;on[0]=0;
    if(rd.stuck){                            /* the piece it ends in, and the place row a road is open to */
        rd.next=c->piece;rd.part=-1;
        if(rd_on_road(c)){
            int leg,k=c->line.k<c->legs.n-2?c->line.k:c->legs.n-2;
            rd.part=c->at;
            if(c->line.points){AW_VRLegsGone(&c->legs,k,&leg);rd.part=c->legs.from+(long)leg*c->legs.dir;}
        }
    }
    if(RD_FOLLOW && rd.more && AW_SourceToWorld(sv.name,rd.spot,at))
        Q_snprintf(on,sizeof(on),"; the rest from nearer by, at local %ld %ld %ld",(long)at[0],(long)at[1],(long)at[2]);
    say("%s: roads: checked on the ground, not walked: %s%s%s%s%s, %d piece%s of the way open, %d of them by a way round "
        "(%ld probes, %d frames)%s",verb(),why?"as far as ":"all of it",why?piece:"",why?" (":"",why?why:"",why?")":"",rd.open,
        rd.open==1?"":"s",c->rounds,c->probes,c->frames,on);
    rd_go_on(p);
}
static int rd_there(edict_t *p){
    float at[3],x,y;
    if(!AW_WorldToSource(sv.name,p->v.origin,at))return 0;
    x=at[0]-rd.spot[0];y=at[1]-rd.spot[1];
    return x*x+y*y<=RD_THERE*RD_THERE && fabs(at[2]-rd.spot[2])<=AW_LR_LEVEL/AW_MOVE_UNIT_SCALE;
}
/* the check ends for WHY, and from nearer by there may be more to tell: from TO, a place of this map in the way to a road
 * or to the target, what is open ends there; NULL: from where the piece begins, of a road from the last of its places
 * before the line's end. Not where he stands there already */
static void rd_more(edict_t *p,const char *why,const float *to){
    rd_check_t *c=rd.check;aw_vr_place_t row;long k=c->piece.from;int leg,known=0;
    if(rd_on_road(c)){AW_VRLegsGone(&c->legs,c->line.k,&leg);k=c->legs.from+(long)leg*c->legs.dir;}
    if(to)known=AW_WorldToSource(sv.name,to,rd.spot);
    else if(!c->here)
        known=AW_VRPlaceSpot(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,k,c->u.cells,rd.spot,&row)==AW_VR_OK;
    if(known && !rd_there(p)){
        rd.more=1;rd.next=c->piece;rd.next_at=k;
    }
    rd_checked(p,why);
}
static int rd_looks(void){return rd.stuck?RS_LOOKS:RD_LOOKS;}
/* the way from where a stuck walk stands to the nearest road that leads on: worth whatever length a search finds it at */
static int rd_stuck_in(const rd_check_t *c){return rd.stuck && c->piece.kind==AW_VR_GO_ENTRY;}
/* the longest the way of a piece may be, FLAT apart on the level where it is gone from now: of one gone in parts what is
 * left of all it may be */
static float rd_most(const rd_check_t *c,float flat){
    float most=AW_VRPieceMost(c->piece.kind,flat,rd.roads.t.join);
    if(rd_stuck_in(c))return AW_VR_OFF_MOST;
    if(!rd_ends(c))return most;
    if(!(rd.gone>0))rd.paid=most;
    return rd.paid-rd.gone;
}
static float rd_flat(const float *a,const float *b){
    float x=b[0]-a[0],y=b[1]-a[1];
    return (float)sqrt(x*x+y*y)/AW_MOVE_UNIT_SCALE;
}
/* the line came to ground that is not loaded: straight on from where he stands, a way to a road or to the target is open as
 * far as it came */
static void rd_not_loaded(edict_t *p){
    rd_check_t *c=rd.check;const float *to=NULL;
    if(rd_parts(c) && c->line.stands && !c->closing){
        to=c->line.at;rd_most(c,rd_flat(c->line.from,c->u.way[1]));
        rd.gone+=rd_flat(c->line.from,to);
    }
    rd_more(p,"its ground is not loaded yet",to);
}
/* the piece is shut in the direction it is gone: that said and refused, and planned again without it */
static void rd_shut(edict_t *p,const char *why){
    const rd_check_t *c=rd.check;const float *at=c->line.at;char piece[96];long row=c->piece.from;int again,far;float a[3],b[3];
    if(rd_on_road(c)){
        int leg,how=AW_VRLegsGone(&c->legs,c->line.k,&leg);
        row=c->legs.from+(long)leg*c->legs.dir;
        Q_snprintf(piece,sizeof(piece),"the road from place %ld to place %ld, %s",row,row+c->legs.dir,
                   how&AW_VR_LEG_OFFSET?"between two walks":"against its walk");
    }else rd_piece_words(c,piece,sizeof(piece));
    /* he may have come near the target by then (RD_FOLLOW): no roads are asked for from there */
    far=rd.stuck || (AW_WorldToSource(sv.name,p->v.origin,a) && AW_WorldToSource(sv.name,rd.goal,b) && AW_VRFar(a,b));
    rd_refuse(&c->piece,row);
    again=rd.stuck?!rs_spent():far && rd.nrefused<AW_VR_REFUSED && rd.plans<RD_PLANS && rd.looked<RD_LOOKS;
    rd.shut++;if(c->piece.kind==AW_VR_GO_JOIN)rd.joins++;
    say("%s: roads: %s is shut in that direction at local %ld %ld %ld: %s (%ld probes, %d frames); %s",verb(),piece,
        (long)at[0],(long)at[1],(long)at[2],why,c->probes,c->frames,again?"planned again without it":rd.stuck?
        rs_spent():!far?
        "the target is near: it goes as without them":rd.looked>=RD_LOOKS?
        "as many frames as a run's checks take: it goes as without them":"as many plans as a run makes: it goes as without them");
    rd.nruns=rd.open=0;
    if(again)rd.asked=0;
    rd_go_on(p);
}
/* the straight line from place LINE.K to the next is shut: a way round it on lattice C->LATTICE, to a road or to the target
 * on the second at once where the place lies past the first. Past both: gone in parts, each searched from where he stands,
 * so nothing is searched before he is there */
static void rd_round_begin(edict_t *p){
    rd_check_t *c=rd.check;const float *a=c->line.from,*b=c->u.way[c->line.k+1];
    int last=c->line.k+2>=c->line.points,ends=rd_ends(c);
    c->most=rd_most(c,rd_flat(a,b));
    AW_PathfindLocalDrops(0,0,0,0);
    AW_PathfindLocalSwim((AW_LocalLineMarks(&c->line)&AW_LR_LINE_SWIM)!=0,b[2]+AW_LR_SWIM_DEPTH);
    AW_PathfindLocalCorridor(ends?NULL:a,ends?NULL:b,AW_LR_CORRIDOR_HALF);
    c->closing=0;c->searched=0;
    for(;;){
        c->searching=AW_PathfindLocalBegin(p,b,c->line.level>=0,last && c->line.reach>AW_LR_END_NEAR?c->line.reach:
                                           AW_LR_END_NEAR,c->lattice,a);
        if(!c->searching || !ends || AW_PathfindLocal()->goal_inside ||
           c->lattice>=(rd_stuck_in(c)?RD_THERE_LATTICE:1))break;
        c->lattice=rd_parts(c)?RD_THERE_LATTICE:c->lattice+1;
    }
    if(c->searching){
        unsigned long largest=AW_FastLargest();
        /* a ledge that closed the line may lie between two of its points */
        AW_PathfindLocalLooks(rd_parts(c) || rd_stuck_in(c)?AW_LR_LOOKS_TRACES:AW_LR_LEDGE_TRACES);
        c->round=AW_PathfindLocalBytes();
        if(largest<c->least)c->least=largest;
        if(!AW_PathfindLocal()->goal_inside && !rd_parts(c))rd_more(p,"further than a search reaches from there",NULL);
    }else rd_checked(p,"no memory for a way round");
}
/* a search that found no way and could not tell: its probes were used up first, or it came to its lattice's edge, and a
 * way as long as MOST may lead out there and back. In the middle of a way gone in parts that is back to its start, and all
 * that was paid from there: the parts taken need not have been the right ones */
static int rd_untold(const aw_lr_search_t *s,float most){
    return s->spent || (s->edge && most*AW_MOVE_UNIT_SCALE>(float)(s->size-4)*s->step-s->start_left);
}
/* the lattice to search next after S had no way there; 0: none. From afar the second, where the first ended at its edge;
 * from where he stands (RD_FOLLOW) the widest too, all of it (aw_localroute.h THE BUDGET) */
static int rd_wider(const rd_check_t *c,const aw_lr_search_t *s,int untold){
    int next=AW_LocalNextLattice(c->lattice,s);
    if(!rd_ends(c) || next<0)return 0;
    if(rd_stuck_in(c))return !untold && !s->edge && s->goal_inside?0:next;
    if(!rd_parts(c))return next==1 && !(s->closed[AW_LR_UNLOADED]>0);
    if(!untold && !s->edge && s->goal_inside)return 0;   /* it was everywhere he can go */
    return next<RD_THERE_LATTICE?RD_THERE_LATTICE:next;
}
/* that search ended with ST */
static void rd_round(edict_t *p,int st){
    rd_check_t *c=rd.check;const aw_lr_search_t *s=AW_PathfindLocal();char why[128],by[64];float length=0,most=c->most;
    int ends=rd_ends(c),dark=s->closed[AW_LR_UNLOADED]>0,untold=dark || rd_untold(s,rd.gone>0?rd.gone+rd.paid:c->most),wider,part;
    c->searching=0;c->probes+=s->traces-c->searched;c->searched=s->traces;
    wider=st==AW_LR_FOUND?0:rd_wider(c,s,untold);
    /* nearer to the place and no more known of the rest from here: past the lattice, past the last bend a route keeps
     * (AW_LR_POINTS), its probes used up or its ground not loaded. A part of the way, where he stands at its start */
    part=st==AW_LR_PARTIAL && !wider && (!s->goal_inside || s->end>=0 || untold);
    if(st==AW_LR_FOUND || (part && rd_parts(c))){
        const float *at=s->route[s->points-1],*to=c->u.way[c->line.k+1];float x=to[0]-at[0],y=to[1]-at[1],left;
        left=(float)sqrt(x*x+y*y)-(c->line.k+2>=c->line.points?c->line.reach:0);   /* from its end to the place */
        length=(s->length+(left>0?left:0))/AW_MOVE_UNIT_SCALE;
        /* all of the way to the target from where he stands, and no roads are asked for from so near: there is no other
         * way it could be too long beside */
        if(st==AW_LR_FOUND && rd_parts(c) && c->piece.kind==AW_VR_GO_EXIT && rd_flat(p->v.origin,to)<=AW_VR_FAR)most=length;
        if(length<=most && !s->ledge_kept){
            if(s->unlooked){   /* the ledges looked for as far as the search's share for them went, or its ground is loaded */
                int k;
                at=NULL;
                if(rd_parts(c))for(k=1;k<s->looked;k++){at=s->route[k];rd.gone+=rd_flat(s->route[k-1],at);}
                rd_more(p,"a ledge on its way round could not be looked for",at);
                return;
            }
            if(st==AW_LR_FOUND){c->closing=1;c->passed=c->line.k;AW_LocalLineAt(&c->line,at);return;}
            rd.gone+=s->length/AW_MOVE_UNIT_SCALE;
            rd_more(p,"further than a search reaches, open as far as one comes",at);
            return;
        }
        /* another way of parts may be the shorter one: not shut for the length of these */
        if(part || rd.gone>0){
            rd_checked(p,"what a search finds from there is longer than was paid for, or over a ledge");return;
        }
    }
    if(wider){c->lattice=wider;rd_round_begin(p);return;}
    if(dark){rd_more(p,"its ground is not loaded yet",NULL);return;}
    if(st!=AW_LR_FOUND && untold){
        if(part && ends)rd_more(p,"its search ended before it could tell",NULL);
        else rd_checked(p,"its search ended before it could tell");
        return;
    }
    by[0]=0;
    if(c->line.ledge)Q_snprintf(by,sizeof(by),"a ledge");
    else if(c->line.off!=0)Q_snprintf(by,sizeof(by),"it comes by %ld %s it",(long)fabs(c->line.off),c->line.off>0?"over":
                                      "under");
    else if(c->line.kind==AW_LR_SOLID)AW_PathfindBlockerName(c->line.blocker,by,sizeof(by));
    else Q_snprintf(by,sizeof(by),"%s",AW_LocalKindName(c->line.kind));
    if(st==AW_LR_FOUND && s->ledge_kept)Q_snprintf(why,sizeof(why),"%s, a ledge on the way round",by);
    else if(st==AW_LR_FOUND)Q_snprintf(why,sizeof(why),"%s, the way round %ld long, %ld at most",by,(long)length,
                                       (long)c->most);
    else Q_snprintf(why,sizeof(why),"%s, no way round",by);
    rd_shut(p,why);
}
/* the table is none after all: ST says why; no way over the roads is kept */
static void rd_check_none(edict_t *p,int st){
    rd_no_table("route-roads.lut",AW_VRWhy(st));
    rd.nruns=rd.open=0;
    rd_go_on(p);
}
/* the walk's marks of the way from sample I of the legs read to the next */
static int rd_mark(const aw_vr_legs_t *l,int i){
    int leg,how=AW_VRLegsGone(l,i,&leg);
    return (how&AW_VR_LEG_OFFSET?0:how&AW_VR_LEG_AGAINST?AW_LR_LINE_WALKED:AW_LR_LINE_OPEN)|
           (how&AW_VR_LEG_SWIM?AW_LR_LINE_SWIM:0);
}
/* the next line of the piece, or the next piece: its places in this map's units; none (no points) where a walk went all of
 * it this way */
static void rd_line_begin(edict_t *p){
    rd_check_t *c=rd.check;aw_vr_place_t row;int i,n,st=AW_VR_OK,exits,again=c->again;
    c->line.points=0;c->again=0;
    if(!again && (!rd_on_road(c) || c->at==c->piece.to)){
        if(c->piece.kind!=AW_VR_GO_START)rd.open++;
        st=AW_VRPieceNext(rd.f,rd.base,&rd.roads.t,rd.runs,rd.nruns,&c->piece);
        if(st!=AW_VR_OK){rd_check_none(p,st);return;}
        c->at=c->piece.from;c->lattice=0;rd.gone=0;
    }
    if(c->piece.kind==AW_VR_GO_END){rd_checked(p,NULL);return;}
    if(rd.stuck && c->piece.kind==AW_VR_GO_EXIT){rd_checked(p,"planned from there as every walk is");return;}
    exits=c->piece.kind==AW_VR_GO_EXIT;
    c->here=!rd_on_road(c) && (again || c->piece.kind==AW_VR_GO_ENTRY);
    if(rd_on_road(c)){
        int asks=0;
        st=AW_VRLegs(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,c->at,c->piece.to,c->u.cells,c->w.samples,&c->legs);
        if(st!=AW_VR_OK){rd_check_none(p,st);return;}
        n=c->legs.n;c->at+=(long)c->legs.legs*c->legs.dir;
        for(i=0;i+1<n;i++){
            c->marks[i]=(unsigned char)rd_mark(&c->legs,i);
            asks|=!(c->marks[i]&AW_LR_LINE_OPEN);
        }
        if(!asks)return;
    }else{
        n=2;c->marks[0]=0;
        for(i=0;i<n && st==AW_VR_OK;i++)
            if((i?c->piece.to:c->piece.from)>=0){
                st=AW_VRPlaceSpot(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,i?c->piece.to:c->piece.from,
                                  c->u.cells,c->w.samples[i],&row);
                if(st==AW_VR_OK && (row.flags&AW_VR_SWIM))c->marks[0]=AW_LR_LINE_SWIM;
            }
        if(st!=AW_VR_OK){rd_check_none(p,st);return;}
    }
    for(i=0;i<n;i++){
        if(!i && c->here){VectorCopy(p->v.origin,c->u.way[0]);}
        else if(i && exits){VectorCopy(rd.goal,c->u.way[1]);}
        else if(!AW_SourceToWorld(sv.name,c->w.samples[i],c->u.way[i])){
            if(rd_on_road(c))c->at=c->legs.from;   /* nothing of this line was looked at */
            rd_checked(p,"another map's ground");
            return;
        }
    }
    AW_PathfindLineBegin(p,&c->line,(const float (*)[3])c->u.way,c->marks,n,exits?rd.reach:0,
                         exits?rd.level:AW_LR_STEP_HEIGHT);
}
static void rd_check_on(edict_t *p){
    rd_check_t *c=rd.check;long was;int st;
    if(c->searching){
        if((st=AW_PathfindLocalRun())!=AW_LR_RUNNING)rd_round(p,st);
        return;
    }
    if(c->line.points && c->line.state==AW_LR_RUNNING){
        was=c->line.traces;st=AW_PathfindLineRun(p,&c->line);c->probes+=c->line.traces-was;
        if(c->closing && c->line.k!=c->passed){c->closing=0;c->rounds++;}   /* at the place the way round goes to */
        if(st!=AW_LR_NONE)return;                                    /* on, or this line open: the next one's frame */
        if(c->line.kind==AW_LR_UNLOADED)rd_not_loaded(p);
        else if(c->closing){                                         /* its end is not the place: another end, or none */
            c->closing=0;c->searching=AW_PathfindLocalNotThere();
            if(!c->searching)rd_checked(p,"its way round ends beside it");
        }
        else if(!c->line.stands && c->here){                         /* held in something: no way's fault */
            rd.held_in=1;rd_checked(p,"the player does not stand free");
        }else if(!c->line.stands)rd_shut(p,"no one stands at its start");
        else rd_round_begin(p);
        return;
    }
    rd_line_begin(p);
}
/* dbg goto roads names (aw_roadplan.h THE NAMES): the routes of the way planned, by the names of their files, in the order they are
 * gone, each with its legs' points and the direction their walk went, a part of the way a frame at most: one line, more
 * where it holds no more. Its frames are none of the check's (RD_LOOKS), at most RD_FRAMES of a plan's */
static void rd_names_say(rd_names_t *w,const char *more){
    say("%s: roads: the routes of that way, in order: %s%s (the points of each route's file; the original's units)",verb(),
        w->text,more);
    w->text[0]=0;
}
static void rd_names_frame(edict_t *p){
    rd_check_t *c=rd.check;rd_names_t *w=&c->w.names;aw_vr_part_t a;aw_vs_route_t r;char part[128],name[AW_VS_NAME];int st,n;
    w->frames++;
    st=AW_VRNamesNext(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,rd.runs,rd.nruns,c->u.cells,&w->at,&a);
    if(st==AW_VR_MORE && w->frames<RD_FRAMES)return;
    if(st!=AW_VR_MORE && st!=AW_VR_OK){rd_check_none(p,st);return;}
    if(st==AW_VR_MORE)Q_snprintf(part,sizeof(part),"the rest not read within %d frames",w->frames);
    else if(a.kind==AW_VR_PART_JOIN)Q_snprintf(part,sizeof(part),"a join, %ld long",(long)a.units);
    else if(a.kind==AW_VR_PART_ROAD){
        if(AW_VSRouteRow(rd.s,rd.sbase,&rd.pair,a.route,&r))Q_snprintf(name,sizeof(name),"%s",r.name);
        else Q_snprintf(name,sizeof(name),"row %d",a.route);
        Q_snprintf(part,sizeof(part),"%s %d to %d, %s, %ld long",name,a.from,a.to,a.against?"against its walk":"as walked",
                   (long)a.units);
    }else Q_snprintf(part,sizeof(part),"%ld from there to the target",(long)w->exit);
    n=(int)strlen(w->text);
    if(n+2+(int)strlen(part)>=(int)sizeof(w->text)){rd_names_say(w,"; it goes on");n=0;}
    Q_snprintf(w->text+n,sizeof(w->text)-n,"%s%s",n?"; ":"",part);
    if(st==AW_VR_MORE || a.kind==AW_VR_PART_END){rd_names_say(w,"");c->naming=0;}
}
/* one frame of the check; the run's last one ends it, whatever it was at */
static void rd_check_frame(edict_t *p){
    if(rd.check->naming){rd_names_frame(p);return;}
    rd.check->frames++;rd.looked++;
    rd_check_on(p);
    if(rd.check && rd.looked>=rd_looks())rd_checked(p,"as many frames as a run's checks take");
}
/* the search ended with ST: what it found said, its block given back; a way over the roads is checked on the ground, else
 * the run goes on (rd_go_on) */
static void rd_planned(edict_t *p,int st){
    const aw_vr_plan_t *a=rd.plan;
    if(st==AW_VR_MORE)say("%s: roads: not planned within %d frames: it goes as without them",verb(),a->frames);
    else if(st!=AW_VR_OK)rd_no_table("route-roads.lut",AW_VRWhy(st));
    else{
        rd.way=a->way;rd.length=a->length;rd.unknown=a->unknown;
        rd.today=a->today_length;rd.today_unknown=a->today_unknown;
        if(a->way==AW_VR_WAY_NONE || a->way==AW_VR_WAY_CUT || a->way==AW_VR_WAY_LONG)
            say("%s: roads: %s (%d frames)",verb(),AW_VRWayWords(a->way),a->frames);
        else{
            char back[64];
            back[0]=0;
            /* counted of the way over the roads when that is the one taken, and of no other: said of that one alone */
            if(a->way==AW_VR_WAY_ROAD)
                Q_snprintf(back,sizeof(back),", %ld along roads against their walks",(long)a->against);
            if(rd.stuck)say("%s: roads: stuck: from the nearest road that leads there: %ld long over them, %ld of it where no "
                            "walk passed%s, %d join%s, %ld to the first and %ld from the last (the original's units, %d frames)",
                            verb(),(long)a->length,(long)a->unknown,back,a->joins,a->joins==1?"":"s",(long)a->entry,(long)a->exit,
                            a->frames);
            else say("%s: roads: %s: over them %ld long, %ld of it where no walk passed%s, %d join%s, %ld to the first and %ld "
                "from the last; without them %ld long, %ld of it where no walk passed (the original's units, %d frames)",
                verb(),AW_VRWayWords(a->way),(long)a->length,(long)a->unknown,back,a->joins,a->joins==1?"":"s",
                (long)a->entry,(long)a->exit,(long)a->today_length,(long)a->today_unknown,a->frames);
        }
    }
    if(st==AW_VR_OK && a->way==AW_VR_WAY_ROAD){
        double held=realtime-rd.began;float entry=a->entry,last=a->exit;
        memcpy(rd.runs,a->runs,sizeof(rd.runs));rd.nruns=a->nruns;
        rd_give();                     /* the plan's block before the check's own */
        AW_InteractHold(held);
        rd.began=realtime;
        if(rd_check_begin(p)){
            if(rd_names_on){
                rd_names_t *w=&rd.check->w.names;
                rd.check->naming=1;w->exit=last;
                Q_snprintf(w->text,sizeof(w->text),"%ld to the first road",(long)entry);
            }
            return;
        }
        rd.nruns=0;
    }
    rd_go_on(p);
}
/* he stands at the end of what the last check found open: it goes on from there, its block taken anew. 1 when it does */
static int rd_nearer(edict_t *p){
    if(!rd.more || rd.stuck || rd.looked>=RD_LOOKS || !rd_there(p))return 0;
    if(rd_check_begin(p))return 1;
    rd_free();rd.nruns=rd.open=rd.more=0;   /* once, whatever it lacked */
    return 0;
}
/* the frame while a plan is searched or its way checked (the stage the run plans in stays its stage): 1 when it is this
 * one's. A scene that changes (rd_scene), a window, the console or his death are the stage's own to answer, the plan thrown
 * away first. After a fight, or a load of the same scene while the run was held, it is planned anew */
static int rd_hold(edict_t *p,usercmd_t *cmd){
    int st;
    if(!game_has_keys() || AW_PlayerDead()){
        rd_drop(AW_PlayerDead()?died_words():"a window or the console");
        return 0;
    }
    if(rd.let_go){
        rd.let_go=0;
        if(ix.stage!=rd.stage || strcmp(sv.name,rd.scene)){rs_over();return 0;}   /* the stage answered it: its own plans now */
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        if(rd.stuck)rs_on(p);else plan_route(p);
        return 1;
    }
    if(!rd.plan && !rd.check && !(RD_FOLLOW && rd_nearer(p)))return 0;
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    if(rd.check){rd_check_frame(p);return 1;}
    st=AW_VRPlanStep(rd.f,rd.base,rd.plan);
    if(st==AW_VR_MORE && rd.plan->frames<RD_FRAMES)return 1;
    rd_planned(p,st);
    return 1;
}
/* ---- THE STUCK WALK (WALK-STUCK-NEAREST-ROAD-77, dbg goto roads stuck; docs/WAYPOINT_PATHS.md "A stuck walk") ----
 * A path run (dbg goto or dbg interact with the word path) to a target of the open world that would end blocked, or not reached
 * before a ledge on the straight way to it or on another floor than it (rs_floor), goes to the nearest road that validated walks
 * passed and that leads there, and on over the roads, instead (fail). PLAN: from where he stands, from the nearest place that
 * leads on (aw_roadplan.h AW_VRPlanToday: nearer on the level, so none from right over or under the target).
 * CHECK: what of the way no walk went in that direction, on the ground loaded now, as for every plan over the roads (THE GROUND
 * CHECK); a way to a road that is shut, or
 * of which nothing can be told from here, is left out, and planned again: the next nearest. WALK: what is open, by the
 * recovery's own driver: the local route to the road or over a join (LR_END_RV, rv_arrived), then the walks' samples by the
 * forward key (rv_frame), AW_VS_FOLLOW_MAX of them at a time, over map borders too. At the end of what is open the check goes
 * on from there (rs_check). What stops him on it is left out in that direction, and planned again from there. The last place
 * reached, the way to the target is planned as every walk's is (KEYS): stuck again, it is left out as the roads' end.
 * All of a run together takes RS_TRIES, RS_PLANS, RS_LOOKS and AW_VR_REFUSED at most (rs_spent), however many legs he walks
 * between; then its own end, once, blocked or not reached as that was, with what was tried. The same map loaded anew on the
 * way: planned again from where
 * he stands then (rd_scene). Never a teleport: his own keys. Not a run whose points were given it (a waypoint file has
 * the recovery above), nor one that takes the teleport where it stops */
static int rs_wanted(void){
    return ix.path && !ix.map[0] && !wp.on && !rt.r.points && !falls_back() && rd.table>=0 && rd.tries<RS_TRIES &&
           (ix.stage==IX_KEYS || ix.stage==IX_WALK || ix.stage==IX_ROUTE || ix.stage==IX_FAR || ix.stage==IX_LOCAL ||
            ix.stage==IX_RECOVER) && outdoors();
}
static int rs_road(const aw_vr_piece_t *a){return a->kind==AW_VR_GO_ALONG || a->kind==AW_VR_GO_BACK;}
/* why no other plan is made in this run; NULL: one may be. Asked before a plan or a check takes anything */
static const char *rs_spent(void){
    return rd.looked>=RS_LOOKS?"as many frames of checks as a run takes":rd.rs_plans>=RS_PLANS?"as many plans as a run makes":
           rd.refusals>=AW_VR_REFUSED?"as many pieces left out as a run may":rd.plans-rd.plans_then>=RD_PLANS?
           "as many plans as it makes with no leg walked":NULL;
}
/* its plans and checks are of this scene, in the stage it is in now */
static void rs_here(void){
    Q_snprintf(rd.scene,sizeof(rd.scene),"%s",sv.name);rd.loads=AW_MwscriptServerSpawns();rd.stage=ix.stage;
}
/* no road gets him on: the walk's own end it stood for, blocked or not reached as that was, with why */
static void rs_end(const char *why){
    rd_free();rv_free();rvs.state=RV_OFF;
    rs_over();rd.tries=RS_TRIES;
    stop_run_key();
    fail(rvs.how,"%s; roads: %s",rvs.end,why);
}
/* a plan from where he stands: 1 when one is searched now */
static int rs_ask(edict_t *p){
    float goal[3],from[3],to[3];
    rd.stuck=RS_ASKS;rd.let_go=0;
    rd_give();
    AW_PathfindLocalFree();                  /* the local route he was stuck on: its block before the plan's */
    stop_run_key();                          /* a hold that ends presses it again (fb_release) */
    if(rd.table<0 || rs_spent() || !AW_SourceToWorld(sv.name,ix.point,goal))return 0;
    if(!ix.spot)goal[2]-=p->v.mins[2];   /* the roads' heights are a player's origin */
    if(!AW_WorldToSource(sv.name,p->v.origin,from) || !AW_WorldToSource(sv.name,goal,to) || !rd_open())return 0;
    rd.asked=1;rd.nruns=rd.open=rd.whole=rd.more=rd.nth=rd.moved=rd.held_in=0;rd.part=-1;
    memset(&rd.on,0,sizeof(rd.on));
    rs_here();
    VectorCopy(goal,rd.goal);
    rd_forget(from,to);
    return rd_begin(p,goal,from,to);
}
/* none gets him on: that, and what of a run is used up by then */
static void rs_none(void){
    char why[128];const char *spent=rs_spent();
    Q_snprintf(why,sizeof(why),"none that he can reach leads there%s%s",spent?": ":"",spent?spent:"");
    rs_end(rd.table<0?"none to plan over":why);
}
static void rs_again(edict_t *p){if(!rs_ask(p))rs_none();}
static int rs_takes(const char *how,const char *why){
    edict_t *p=player();char place[256];const char *spent;int i,n;
    if(!p || !rs_wanted())return 0;
    rd.plans_then=rd.plans;
    if(!rd.tries)rd.looked=0;                /* the frames before it was ever stuck: RD_LOOKS of their own */
    if((spent=rs_spent())!=NULL){
        rd.tries=RS_TRIES;
        say("%s: roads: stuck again, and to no other road: %s: the walk's own end",verb(),spent);
        return 0;
    }
    for(i=n=0;i<rd.nrefused;i++)             /* a way to a road too long for the price of a plan is not for him */
        if(rd.refused[i].kind!=AW_VR_NO_ENTRY)rd.refused[n++]=rd.refused[i];
    rd.nrefused=n;
    if(!rd.tries)rd.left=-1;
    else if(rd.left>=0){                     /* the way from there was planned as every walk is, and here it ended */
        aw_vr_piece_t a;
        a.kind=AW_VR_GO_EXIT;a.run=0;a.from=rd.left;a.to=-1;
        rd_refuse(&a,rd.left);rd.left=-1;
    }
    stop_run_key();rv_free();rvs.state=RV_OFF;
    lr_walk_again();ix.lr_searching=0;ix.lr_ahead=0;ix.bo=0;
    Q_snprintf(rvs.end,sizeof(rvs.end),"%s",why);rvs.how=how;
    ix.end_why[0]=0;                         /* said in it already (fail): a point refused from now on is another */
    /* his stalls on the way here shut the steps from where he stands for every plan, the one to a road too, whose ground is
     * checked first: put aside. A stall on the way to a road counts, and leaves that road out */
    AW_PathfindFailsAside(1);
    rd.tries++;ix.roads=rd.tries;
    place_words(p,place,sizeof(place));
    say("%s: roads: stuck (time %d of %d a run): %s: to the nearest road that passed in play and leads to %s; at %s",verb(),
        rd.tries,RS_TRIES,why,ix.label,place);
    if(AW_WorldToSource(sv.name,p->v.origin,rd.stuck_at) && rs_ask(p))return 1;
    rd_free();rs_over();rd.tries=RS_TRIES;
    say("%s: roads: stuck: no plan over the roads from here: the walk's own end",verb());
    return 0;
}
/* the last road's end reached: the target is planned to from there as every walk's is; not from where he was stuck */
static void rs_there(edict_t *p){
    float at[3],x=0,y=0;char place[256];long row=rd.runs[rd.nruns-1].to;
    rd_free();
    if(AW_WorldToSource(sv.name,p->v.origin,at)){x=at[0]-rd.stuck_at[0];y=at[1]-rd.stuck_at[1];}
    if(x*x+y*y<=AW_VR_BESIDE*AW_VR_BESIDE){
        aw_vr_piece_t a;
        a.kind=AW_VR_GO_EXIT;a.run=0;a.from=row;a.to=-1;
        rd_refuse(&a,row);
        say("%s: roads: stuck: the roads end where he was stuck: another end of them",verb());
        rs_again(p);
        return;
    }
    rs_over();rd.left=row;rvs.state=RV_OFF;
    place_words(p,place,sizeof(place));
    say("%s: roads: stuck no more: the last road's end, %ld gone over them so far (the original's units): the way to %s planned "
        "from here; at %s",verb(),(long)ix.roads_gone,ix.label,place);
    /* as over a map border: no goal, grid route or plan of the place he was stuck at; and nearer or not, a plan */
    ix.lr_goal_set=0;ix.lr_undo_legs=0;ix.lr_leg_tried=0;ix.lr_ahead=0;ix.lr_searching=0;ix.bo=0;ix.lr_grid_estimate=0;
    ix.plan_left=1e30f;ix.far=0;
    lr_walk_again();
    stage(IX_KEYS);
}
/* what is open ends here, piece A of the way (a road from its place row AT) next: the check goes on from where he stands, if
 * he came on since the last one. 0: nothing more can be told from here */
static int rs_check(edict_t *p,const aw_vr_piece_t *a,long at){
    rd.next=*a;rd.next_at=at;
    if(!rd.moved)return 0;
    if(rd.looked>=RS_LOOKS){rs_end(rs_spent());return 1;}       /* before its block is taken */
    rd.moved=0;rd.more=1;rd.stuck=RS_ASKS;
    rs_here();
    AW_PathfindLocalFree();                  /* the way he came by: its block before the check's */
    stop_run_key();
    if(!rd_check_begin(p))rs_end("the ground on could not be checked");
    return 1;
}
/* on over what is open: the next samples of the road he is on, or the way to it first. 0: nothing is open from here */
static int rs_walk(edict_t *p){
    aw_vr_piece_t a;aw_vs_route_t r;aw_vr_place_t row;long to;int i,n=0,st=AW_VR_OK;float *g,d[2];char along[128];
    rd.by.kind=AW_VR_GO_START;
    if(!rd_open()){rs_end("its tables could not be read again");return 1;}
    while(rd.on.kind==AW_VR_GO_START || rd.on_at==rd.on.to){   /* that piece is behind him, or its end is where he goes first */
        a=rd.on;
        st=AW_VRPieceNext(rd.f,rd.base,&rd.roads.t,rd.runs,rd.nruns,&a);
        if(st!=AW_VR_OK)break;
        if(rd.by.kind!=AW_VR_GO_START && !rs_road(&a))break;   /* to that place alone: what follows begins there */
        if(a.kind>=AW_VR_GO_EXIT){rs_there(p);return 1;}
        if(rd.nth>=rd.open && !(rs_road(&a) && rd.part>=0 && rd.part!=a.from)){
            if(rd.by.kind!=AW_VR_GO_START)break;
            return rs_check(p,&a,a.from);
        }
        rd.on=a;rd.nth++;rd.on_at=a.from;
        if(!rs_road(&a)){rd.by=a;rd.on_at=a.to;}
    }
    to=rd.nth<=rd.open?rd.on.to:rd.part;
    if(st==AW_VR_OK && rs_road(&rd.on) && rd.by.kind==AW_VR_GO_START && (to<0 || to==rd.on_at))
        return rs_check(p,&rd.on,rd.on_at);
    if(st==AW_VR_OK && !rv && !(rv=(rv_t *)AW_TryMalloc(sizeof(*rv)))){
        rs_end("the walk along it could not be allocated");return 1;
    }
    if(st==AW_VR_OK){
        memset(rv,0,sizeof(*rv));rv->shut=-1;
        if(rs_road(&rd.on) && to>=0 && to!=rd.on_at){
            st=AW_VRLegs(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,rd.on_at,to,rv->w.u.cells,rv->w.s.global,&rv->legs);
            n=rv->legs.n;rv->e.stretch=rv->legs.stretch;rv->e.flags=rv->legs.swim?AW_VS_SWIM:0;
            if(st==AW_VR_OK && AW_VSRouteRow(rd.s,rd.sbase,&rd.pair,rv->legs.route,&r))
                Q_snprintf(rv->route,sizeof(rv->route),"%s",r.name);
        }else{
            st=AW_VRPlaceSpot(rd.f,rd.base,&rd.roads.t,rd.s,rd.sbase,&rd.pair,rd.on_at,rv->w.u.cells,rv->w.s.global[0],&row);
            n=1;rv->e.stretch=row.stretch;
        }
    }
    if(st!=AW_VR_OK){rd_no_table("route-roads.lut",AW_VRWhy(st));rs_end("none to plan over");return 1;}
    rd_close();                              /* no file open while he walks */
    if(!rv->route[0])Q_snprintf(rv->route,sizeof(rv->route),"at place %ld",rd.on_at);
    for(i=0;i<n;i++)if(!AW_SourceToWorld(sv.name,rv->w.s.global[i],rv->w.u.follow[i])){
        rs_end("its places could not be put in this map's units");return 1;
    }
    rv->n=n;rv->e.along=0;
    for(i=1;i<n;i++){g=rv->w.s.global[i];d[0]=g[0]-g[-3];d[1]=g[1]-g[-2];rv->e.along+=(float)sqrt(d[0]*d[0]+d[1]*d[1]);}
    along[0]=0;
    if(n>1)Q_snprintf(along,sizeof(along),", then %ld along it %s",(long)rv->e.along,rv->legs.against?
                      "against its walk (checked on the ground, not walked that way yet)":"as its walk went");
    if(rd.by.kind!=AW_VR_GO_START)
        say("%s: roads: stuck: %s the road %s, %ld from him, at local %ld %ld %ld (the way there checked on the ground, not "
            "walked yet)%s (the original's units)",verb(),rd.by.kind==AW_VR_GO_ENTRY?"to":"over a join to",rv->route,
            (long)(flat_to(p,rv->w.u.follow[0])/AW_MOVE_UNIT_SCALE),(long)rv->w.u.follow[0][0],(long)rv->w.u.follow[0][1],
            (long)rv->w.u.follow[0][2],along);
    else say("%s: roads: stuck: on over the road %s%s (the original's units)",verb(),rv->route,along);
    rd.stuck=RS_WALKS;
    rv_approach(p);
    return 1;
}
/* the marks of the way from his road's sample K to the next: 0 as its walk went, so its ground was not checked */
static int rs_gone(int k){
    int leg;
    return rd.stuck && rv && rv->legs.n>1 && rv->n>1?AW_VRLegsGone(&rv->legs,k,&leg):0;
}
/* ROUND WHAT IS IN THE WAY: a road not gone as its walk went may be open by a way round only (rd_round_begin), and the samples
 * lead straight on, into what its check went round. So its sample K, or the first one further than an arrival from him, is gone
 * to as a road's entry is, by a local route from where he stands, for WHY; the road is followed on from there, and the legs
 * behind it are behind him. Every one leaves fewer samples, RS_ROUNDS in a run. 0: none, nothing changed */
static int rs_round(edict_t *p,int k,const char *why){
    char place[256];
    if(!(rs_gone(k-1)&(AW_VR_LEG_AGAINST|AW_VR_LEG_OFFSET)) || rd.rounds>=RS_ROUNDS)return 0;
    while(k<rv->n-1 && flat_to(p,rv->w.u.follow[k])<=2*AW_LR_END_NEAR)k++;
    rd.rounds++;
    place_words(p,place,sizeof(place));
    say("%s: roads: stuck: the road %s is shut straight on: %s: a way round to its next place at local %ld %ld %ld (%d of %d a "
        "run); at %s",verb(),rv->route,why,(long)rv->w.u.follow[k][0],(long)rv->w.u.follow[k][1],(long)rv->w.u.follow[k][2],
        rd.rounds,RS_ROUNDS,place);
    rv->shut=rv->legs.from+(long)AW_VRLegOf(&rv->legs,k-1)*rv->legs.dir;
    memmove(rv->w.u.follow,rv->w.u.follow+k,(size_t)(rv->n-k)*sizeof(rv->w.u.follow[0]));
    if(k<rv->n-1){AW_VRLegsCut(&rv->legs,rv->w.s.global,k);rd.on_at=rv->legs.from;}
    else memmove(rv->w.s.global,rv->w.s.global+k,sizeof(rv->w.s.global[0]));   /* its end alone is left: rs_followed counts
                                                                                * all its legs */
    rv->n-=k;
    rd.by.kind=AW_VR_GO_START;
    stop_run_key();
    rv_approach(p);
    return 1;
}
/* the next steps toward TO on a leg its walk did not go that way, looked at as he takes them: 1 when they are shut, and a way
 * round is taken. Where he swims, or the ground is not loaded, as before */
static int rs_ahead(edict_t *p,const float *to){
    int how=rs_gone(rv->seg),kind,blocker;char by[64];
    if(!(how&(AW_VR_LEG_AGAINST|AW_VR_LEG_OFFSET)) || (how&AW_VR_LEG_SWIM) || rd.rounds>=RS_ROUNDS)return 0;
    kind=AW_PathfindWayAhead(p,to,IX_AHEAD,&blocker);
    if(kind==AW_LR_OPEN || kind==AW_LR_UNLOADED || kind==AW_LR_WATER)return 0;
    Q_snprintf(by,sizeof(by),"%s",AW_LocalKindName(kind));
    if(kind==AW_LR_SOLID)AW_PathfindBlockerName(blocker,by,sizeof(by));
    return rs_round(p,rv->seg+1,by);
}
/* the samples walked to their end, or the place alone reached */
static void rs_followed(edict_t *p){
    if(rv->legs.n>1){
        rd.on_at+=(long)rv->legs.legs*rv->legs.dir;
        ix.roads_gone+=rv->e.along;
        rd.plans_then=rd.plans;              /* a leg walked: another RD_PLANS, as far as RS_PLANS goes */
    }
    rd.moved=1;
    rv_free();rvs.state=RV_OFF;
    lr_walk_again();
    if(!rs_walk(p))rs_again(p);
}
/* the way to it, or the walk along it, stopped for WHAT and WHY: left out in that direction, planned again from here */
static void rs_retry(edict_t *p,const char *what,const char *why){
    aw_vr_piece_t a=rd.on;long at=rd.on_at;char words[160],place[256];
    if(rv && rvs.state==RV_FOLLOW && rs_round(p,rv->seg+1,what))return;
    rv_try_words(words,sizeof(words));
    if(rvs.state==RV_APPROACH && rd.by.kind!=AW_VR_GO_START)a=rd.by;
    else if(rvs.state==RV_APPROACH && rv && rv->shut>=0)at=rv->shut;   /* the leg he was going round */
    else if(rv && rv->n>1 && rvs.state==RV_FOLLOW)
        at=rv->legs.from+(long)AW_VRLegOf(&rv->legs,rv->seg)*rv->legs.dir;
    place_words(p,place,sizeof(place));
    say("%s: roads: stuck: %s: %s%s%s: left out that way, planned again from here; at %s",verb(),words,what,
        why && why[0]?": ":"",why?why:"",place);
    rd_refuse(&a,at);
    rv_free();rvs.state=RV_OFF;
    lr_walk_again();ix.lr_searching=0;ix.lr_ahead=0;ix.bo=0;
    stop_run_key();
    rs_again(p);
}
/* his map was loaded anew while he was held (rd_scene): he does not stand where he walked, so the way he was on goes before a
 * step or the end of it is taken, and another is planned from where he stands once nothing holds him (rd_hold) */
static void rs_stale(void){
    rv_free();rvs.state=RV_OFF;
    AW_PathfindLocalFree();
    lr_walk_again();ix.lr_searching=0;ix.lr_ahead=0;ix.bo=0;ix.lr_falling=IX_DROP_NONE;
    stop_run_key();
    rd.stuck=RS_ASKS;rd.let_go=1;rd.asked=rd.nruns=rd.open=0;rd.stage=ix.stage;
    say("%s: roads: stuck: the scene was loaded anew: the way he was on is given back, no more of it counted; planned again "
        "from where he stands",verb());
}
/* a plan or a check is over, its block given back (rd_go_on): on over what is open; nothing: that piece left out, and planned
 * again (rd.asked 0: what was shut is left out already) */
static void rs_on(edict_t *p){
    if(rd.table<0)rs_end("none to plan over");
    else if(!rd.asked)rs_again(p);
    else if(!rd.nruns)rs_none();
    else if(rd.held_in && !rd.moved)rs_end("he does not stand free, so no way from here can be checked");
    else if(!rs_walk(p)){
        say("%s: roads: stuck: nothing more of that way can be told from here: planned again without it",verb());
        rd_refuse(&rd.next,rd.next_at);
        rs_again(p);
    }
}
/* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the grid route kept, never weighed against a local route on the player's floor,
 * when no place on his floor can use the target and a place on the floor of the grid route's last point AT (its feet,
 * named LAST) can (aw_interact.h AW_InteractGridToFloor): over there the aim point is the box's point nearest his eye
 * standing on AT (box_aim's measure from that eye), else the aim point now. A target in this scene only (not toward
 * another map, not a window's end), never a point (dbg goto's). 1 when kept: said, and the grid route taken (grid_go).
 * keys_frame's own words say it: "no place on this level: named (a path run first walks its route: the grid may climb
 * to it)"; 548ca76b9 let a local route under the target on this level win against that climb */
static int floor_grid(edict_t *p,const float *at,const char *last){
    float eye[3],end[3],aim[3],seg[3],dz_here,dz_end,half_end,in,length,level,below;char band[224];
    if(ix.far || ix.window || ix.spot || !at)return 0;   /* a point is judged by its own walk (spot_frame) */
    eye_of(p,eye);
    below=eye[2]-(p->v.origin[2]+p->v.mins[2]);   /* the eye over the feet (feet_of) */
    VectorCopy(at,end);end[2]+=below;            /* his eye standing on that point */
    dz_here=ix.aim[2]-eye[2];
    VectorCopy(ix.aim,aim);half_end=ix.half;
    if(!ix.being && ix.measured){
        in=AW_BoxAim(end,ix.box_centre,(const float (*)[3])ix.box_axis,aim);
        VectorSubtract(aim,ix.box_centre,seg);
        if(DotProduct(seg,seg)<1e-4f)half_end=ix.box_half;
        else{
            VectorSubtract(aim,end,seg);
            length=(float)sqrt(DotProduct(seg,seg));level=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]);
            half_end=length>1e-3f?level*(length-in)/length:0;
        }
    }
    dz_end=aim[2]-end[2];
    if(!AW_InteractGridToFloor(ix.half,dz_here,half_end,dz_end,use_reach(),stop_distance()))return 0;
    AW_InteractBandWords(ix.half,dz_here,use_reach(),stop_distance(),band,(int)sizeof(band));
    say("%s: path: %s; from the grid route's last point (%s), %ld %s this floor, its aim point is %ld %s the eye there "
        "and a place on that floor is within the use reach %ld of it with the view tilted at most %d down or %d up: "
        "the grid route to that floor, never a local route on this one",verb(),band,last,(long)(at[2]>eye[2]-below?at[2]-(eye[2]-below)+.5f:
        (eye[2]-below)-at[2]+.5f),at[2]>eye[2]-below?"above":"below",(long)(dz_end<0?-dz_end+.5f:dz_end+.5f),
        dz_end<0?"below":"above",(long)use_reach(),AW_IX_TILT_DOWN,AW_IX_TILT_UP);
    grid_go(p);
    return 1;
}
/* KEYS of a path run: the route over the scene's path grids (aw_pathfind.c); none (no grid in the player's or the
 * target's cell or room) is a named failure, or the teleport for auto; the target nearer than the grid (OpenMW's
 * rule) or no grid toward it outdoors: the local route (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75); a grid route weighed
 * against the local route over the whole way left; the first point left out when the player already stands past
 * it and the way to the second is clear (the same) */
static void plan_route(edict_t *p){
    float feet[3],goal[3],global[3],from[3],win[3],door[3],*goal_global=NULL,left;aw_pf_plan_t plan;
    char about[192],first[48],last[48];
    int kind,cut=0,was_detour=ix.detour;const aw_pf_step_t *a,*b;
    feet_of(p,feet);
    if(ix.far){
        if(!far_point(goal)){fail("not reached","its place cannot be put in the units of %s",sv.name);return;}
    }else{
        if(!here(goal)){fail("missing reference","is not in this scene now");return;}
        if(ix.being){
            edict_t *e=being_now(goal);
            if(e){VectorCopy(e->v.origin,goal);goal[2]+=e->v.mins[2];}
        }else if(AW_InteractPlanGoal(ix.measured && ix.box_from==IX_BOX_DOOR && !strcmp(ix.aim_scene,sv.name),goal,
                                     ix.lo,ix.hi,door)){
            /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a load door by its use box's middle, never its placed point (a yurt's
             * door is placed at the yurt's middle, its flap on its side): the route ends at the grid point nearest
             * the door itself */
            if(!ix.plan_box)
                say("%s: path: planned to its use box's middle, %ld from its placed point: the door the use key takes",
                    verb(),(long)sqrt((door[0]-goal[0])*(door[0]-goal[0])+(door[1]-goal[1])*(door[1]-goal[1])));
            ix.plan_box=1;
            VectorCopy(door,goal);
        }
    }
    if(rd_ask(p,goal))return;   /* WALK-STUCK-NEAREST-ROAD-77: a far target, over the roads; no: on as without them */
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a plan after a window's or a map border's walks on only when the last one
     * brought it nearer (no plan round in a circle); else straight toward it */
    left=(float)sqrt((goal[0]-feet[0])*(goal[0]-feet[0])+(goal[1]-feet[1])*(goal[1]-feet[1]));
    if(ix.plans && !ix.detour && (ix.far || ix.window || ix.crossings) &&
       (left>ix.plan_left-IX_PLAN_GAIN || ix.plans>=IX_PLANS_MAX)){
        say("%s: path: %s (%ld from it, %ld at the last plan); straight toward it",verb(),ix.plans>=IX_PLANS_MAX?
            "as many plans as a run makes":"the last plan brought it no nearer",(long)left,(long)ix.plan_left);
        /* GOTO-TARGET-OLD-MAP-FRAME-77: a stall on the way straight on plans a local route to this goal (lr_target), in
         * this scene's units: the goal of the last plan (another map's, or a window's end given up) and its grid route
         * are not this one's. Up to v0.0.77-dev2 r005's stall after the handoff seyda to vf0930 planned to seyda's local
         * 2247 3819, 5070 away, for waypoint 64 about 134 away */
        VectorCopy(goal,ix.lr_plan_goal);ix.lr_goal_set=1;ix.lr_undo_legs=0;ix.lr_grid_estimate=0;
        ix.window=0;
        if(ix.far)stage(IX_FAR);
        return;
    }
    ix.plan_left=left;ix.plans++;ix.detour=0;
    if(!ix.map[0] && AW_WorldToSource(sv.name,goal,global)){
        goal_global=global;
        /* a long way: this window's end (aw_pathfind.h AW_RouteWindowGoal), the next plan from there */
        if(AW_WorldToSource(sv.name,feet,from) && (cut=AW_RouteWindowGoal(from,global,win))!=0){
            VectorCopy(win,global);AW_SourceToWorld(sv.name,global,goal);
        }
    }
    ix.window=cut;
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local route's goal; no grid route weighed yet */
    VectorCopy(goal,ix.lr_plan_goal);ix.lr_goal_set=1;ix.lr_undo_legs=0;ix.lr_grid_estimate=0;
    kind=AW_PathfindPlan(feet,goal,goal_global,&plan,ix.route_why,sizeof(ix.route_why),about,sizeof(about));
    if(kind==AW_PF_ROUTE_NONE && (ix.far || cut || plan.no_grid)){
        /* toward another map or past the window, or outdoors no grid in any cell from here to the target: no grid
         * route is no end; the walk goes on until the handoff, the target in reach or the walk stops by name.
         * GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: by the local route, each stretch checked by the player's movement (5247ee961
         * walked the straight line, round its first obstacle by one side step); straight on (FAR, or the WALK stage
         * the keys began) only where the ground ahead is not loaded yet */
        say("%s: path: no route in %s toward it (%s); a local route toward it (straight toward it where the ground "
            "ahead is not loaded)",verb(),sv.name,ix.route_why);
        lr_target(p,"no path grid route toward it");
        return;
    }
    if(kind==AW_PF_ROUTE_NONE && ix.lr_regrid){   /* grid_again: none from here: the local route goes on */
        lr_target(p,"no path grid route from here");
        return;
    }
    if(kind==AW_PF_ROUTE_NONE){
        stop_run_key();ix.route=IX_RK_NONE;
        if(falls_back()){say("%s: no route: %s; teleport-assisted",verb(),ix.route_why);to_teleport();return;}
        /* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: no way left without the blocked links: blocked, by the last one */
        if(ix.detours){
            fail("blocked","%s; no other way over the path grid: %s%s",ix.detour_words,ix.route_why,held_words());
            return;
        }
        fail("no route","%s",ix.route_why);return;
    }
    if(kind==AW_PF_ROUTE_STRAIGHT){
        /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the straight rule hands back a line nobody tested (the target nearer than the
         * grid's points): the local route plans it, every stretch checked */
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"the target nearer than the path grid's points");
        say("%s: path: the target is nearer than the path grid's points (%s): a local route to it",verb(),about);
        lr_target(p,"the target nearer than the path grid's points");
        return;
    }
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: a detour's plan that lost the grid point nearest the target (the one before
     * reached it): the only way on is the left-out link, blocked by what is in it, by name (aw_pathfind.h
     * AW_RouteDetourBlocked); never its partial route and a straight walk into the map */
    if(!ix.far && !cut && AW_RouteDetourBlocked(was_detour,ix.nearest_before,plan.end_nearest)){
        stop_run_key();
        if(falls_back()){
            say("%s: %s; the grid point nearest the target is reached only through it; teleport-assisted",verb(),
                ix.detour_words);
            to_teleport();return;
        }
        fail("blocked","%s; no other way over the path grid: the grid point nearest the target is reached only "
             "through it%s",ix.detour_words,held_words());
        return;
    }
    ix.nearest_before=plan.end_nearest;
    ix.lr_undo_used=ix.grid_used;
    ix.route=IX_RK_GRID;ix.legs=plan.count;ix.seams=plan.seams;ix.leg=0;ix.points_walked=0;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a new route's points are judged afresh (the keys are its legs + 1) */
    ix.said_leg=ix.expect_leg=ix.probe_leg=ix.refused_key=0;
    ix.grid_used=1;ix.all_legs+=plan.count;ix.all_seams+=plan.seams;
    a=AW_PathfindStep(0);b=AW_PathfindStep(1);
    /* the first point left out (OpenMW's rule) only while he walks: never from the water or the air (a swimmer's sweep
     * to the second point can be clear while no walk gets there); a point left out is never counted as walked.
     * GOTO-POINT-COUNTED-WHILE-BLOCKED-75: up to v0.0.75-dev12 the bypass read no state (the verdict audit of
     * 5b65ff087, aw_interact.c plan_route and AW_RoutePastFirst): a swimmer under the dock at Wolverine Hall (map
     * vf2380, cell 18,3) past point 82 toward 81 with the sweep clear would have had the dock's first point left out
     * from the water. The warning below says when the walk cannot start from here as planned; that run's plan (the
     * dev11 image, run wolverine_dock_swim_r1) began at point 82 on the dock, over the swimmer, and said nothing of it */
    {   aw_body_t body;int state=AW_BodyStateOf(p,&body,0);
        if(a && b && AW_BodyFits(state,AW_EXPECT_WALKABLE) && AW_RoutePastFirst(feet,a->at,b->at) &&
           AW_PathfindLineClear(p,b->at)){ix.leg=1;ix.bypassed++;}
        /* the plan says first when the walk cannot start from here as planned: from the water, or the first point
         * higher over the feet than a step and what a walkable slope rises to it */
        if(a && (state==AW_BODY_SWIMMING ||
                 a->at[2]-feet[2]>AW_LR_STEP_HEIGHT+flat_to(p,a->at)*AW_LR_SLOPE_RISE)){
            AW_PathfindStepName(0,first,sizeof(first));
            say("%s: sanity: warning: the plan's first point (%s) is %ld above the player's feet, %ld away on the "
                "level, the player is %s: it counts only on its own floor",verb(),first,(long)(a->at[2]-feet[2]),
                (long)flat_to(p,a->at),AW_BodyStateName(state));
        }
    }
    AW_PathfindStepName(0,first,sizeof(first));AW_PathfindStepName(plan.count-1,last,sizeof(last));
    a=AW_PathfindStep(0);b=AW_PathfindStep(plan.count-1);
    say("%s: path: grid route, %d points over %s, %ld units of grid from %s (%ld from the player) to %s (%ld from the "
        "%s)%s%s",verb(),plan.count,about,(long)plan.length,first,(long)flat_to(p,a->at),last,
        (long)sqrt((b->at[0]-goal[0])*(b->at[0]-goal[0])+(b->at[1]-goal[1])*(b->at[1]-goal[1])),
        cut?"end of this window of 4 by 4 cells toward the target":ix.far?"target, on another map":"target",
        ix.leg?"; the first point is behind the player and the second in sight: left out (not counted as walked)":"",
        plan.end_nearest?"":"; the grid point nearest the target is not reached from here: the route ends at the "
        "nearest one it reaches");
    stage(IX_ROUTE);
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: weighed against the local route over the whole way left (never against the
     * straight line: aw_localroute.h AW_LocalPreferGrid); a detour's plan keeps the grid */
    a=AW_PathfindStep(0);b=AW_PathfindStep(plan.count-1);
    ix.lr_undo_legs=plan.count;ix.lr_undo_seams=plan.seams;
    if(was_detour || !a || !b){grid_go(p);return;}
    ix.lr_grid_estimate=flat_to(p,a->at)+plan.length+
        (float)sqrt((b->at[0]-goal[0])*(b->at[0]-goal[0])+(b->at[1]-goal[1])*(b->at[1]-goal[1]));
    if(ix.lr_grid_estimate<1)ix.lr_grid_estimate=1;
    /* OPENING-HATCH-OUT-OF-REACH-DEV1-76: a target no place on this floor can use, which the grid route's last floor
     * can (the prison ship's hatch over the hold, used from the landing up the stairs): the grid route, unweighed */
    if(!cut && floor_grid(p,b->at,last))return;
    lr_target(p,"weighed against the grid route");
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the route of a window or toward another map walked to its end: the next plan from
 * here (the KEYS stage: its map border crossed or not, the target in this scene or not), or straight toward it */
static void next_plan(edict_t *p){
    char place[256];
    place_words(p,place,sizeof(place));
    say("%s: route walked, %d of %d points, %s; on from %s",verb(),ix.points_walked,ix.legs,ix.window?
        "the end of its window":"the end of the grid toward the target's map",place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
    stage(IX_KEYS);
}
/* every point walked: the last stretch straight to the target, by the WALK stage */
static void last_leg(edict_t *p){
    char place[256];
    if(ix.far || ix.window){next_plan(p);return;}   /* toward another map or past the window: plan on from here */
    if(person_moved(p))return;   /* where it stands now, never straight on from where it stood */
    place_words(p,place,sizeof(place));
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: from the grid's last point to the target the line was never tested (leg 5 of
     * the first rung's walk: 912 of its 1945 units, round a rock): a local route when it is that long */
    if(ix.path && ix.lr_goal_set && flat_to(p,ix.lr_plan_goal)>=IX_LR_APPROACH){
        say("%s: route walked, %d of %d points; a local route to %s from %s",verb(),ix.points_walked,ix.legs,ix.label,
            place);
        lr_target(p,"from the grid route's last point to the target");
        return;
    }
    say("%s: route walked, %d of %d points; straight to %s from %s",verb(),ix.points_walked,ix.legs,ix.label,place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
    stage(IX_WALK);
}
/* DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: a link of the route still blocked after going round it once: the route again
 * without that link, that way only (the other way may pass: a wall met from one side), from the link's first point, as
 * a player takes another way; IX_DETOURS_MAX in a run, then blocked by name as before. On v0.0.75-dev2 the walk south
 * from cell -2,-9 point 34 to point 24 in Seyda Neen stopped at
 * map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local -44 99 64, global -11441 -71280 258,
 * facing S 159, tilt 0;
 * the grid's other way, by point 35, goes round it.
 * INTERACT-WALK-BLOCKED-BY-WANDERER-75: the first link, from the player's place to the route's first point, has no grid
 * point behind it to plan from: that point is no start from here, and the route again starts at the nearest other one
 * he walks to straight (aw_pathfind.h AW_RouteStartAfter). On v0.0.75-dev8 the walk to the Hall of Wisdom's north door
 * started three times at the room's point 3, south behind Delmene Helas, and ended blocked with none of its points
 * walked (map vpi008, Interior, local 1297 782 3184, facing S 162, P:0) */
/* Guard, INTERACT-WALK-BLOCKED-BY-WANDERER-75: the first link (leg 0) is detoured too since 275d2e992; held by
 * tests/test_pathfind_route.py::FirstLinkBlocked.test_the_first_link_blocked_starts_at_another_point and
 * tests/aga_pathfind_test.c start_checks; a change here keeps both passing (no walk through a blocked first link had
 * passed before it: the detour of 2ce53d763 left leg 0 out) */
static int detour(edict_t *p,const char *what){
    char from[48],to[48],place[256];
    if(ix.detours>=IX_DETOURS_MAX)return 0;
    if(ix.leg)AW_PathfindStepName(ix.leg-1,from,sizeof(from));
    else Q_snprintf(from,sizeof(from),"the player's place");
    AW_PathfindStepName(ix.leg,to,sizeof(to));
    if(!(ix.leg?AW_PathfindLeaveOut(ix.leg):AW_PathfindLeaveOutStart()))return 0;
    ix.detours++;
    Q_snprintf(ix.detour_words,sizeof(ix.detour_words),"the link from %s to %s is blocked, in the way: %s",from,to,
               what);
    place_words(p,place,sizeof(place));
    if(ix.leg)say("%s: %s, after going round once: the route again without it (that way only), from %s; at %s",verb(),
                  ix.detour_words,from,place);
    else say("%s: %s, after going round once: the route again from the nearest other grid point he walks to straight "
             "(%s no start from here); at %s",verb(),ix.detour_words,to,place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
    ix.detour=1;
    plan_route(p);
    return 1;
}
/* ROUTE: the route's points one by one, each by the player's own forward key with the view turned to it, judged as the
 * walk is (reached within AW_RoutePointReach, stalled, too long): aside for the people in the way, once round a
 * stalled stretch, then blocked by name (auto: the teleport) */
static void route_frame(edict_t *p,usercmd_t *cmd){
    const aw_pf_step_t *s;float distance,reach;int verdict,credit;char name[48],from[48],place[256];
    if(cross_now())return;   /* the map border's handoff: CROSS (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) */
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the route was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    /* the aim point; toward another map, its place in this scene's units (the look ahead's distance) */
    if(ix.far?!far_point(ix.aim):!aim_now()){fail("missing reference","left the scene or died during the walk");return;}
    track(p);
    if(ix.usable && !ix.far && usable_now(p))return;   /* DBG-USE-WHEN-FOCUS-75 */
    if(!(s=AW_PathfindStep(ix.leg))){last_leg(p);return;}
    distance=flat_to(p,s->at);
    reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the point counts by the four checks (aw_pathfind.h AW_RoutePointCredit),
     * never by a hold, a stall or the proximity alone; ROUTE-POINT-REACH-CUTS-CORNER-74 kept: in the window, short of
     * it, only with the way on in sight. What went wrong: up to v0.0.75-dev12 a point in the window counted after 1 s
     * without coming nearer, on the level alone, and the route's last point whenever he was in its window. On the dev11
     * image (run wolverine_dock_swim_r1: put in the water south of Wolverine Hall's dock, map vf2380, Exterior, cell
     * 18,3, Azura's Coast Region, global 148976 26860 -76, dbg goto ref 47977 run path) the walk logged "point 1 of 7
     * (cell 18,3 point 82) at local -644 -428 -12" from the water under the dock's edge, then stopped blocked at the
     * link 82-81 and ended "blocked" with no word of the water. Why: a point counted that he did not reach sends the
     * walk on from the wrong place; refused, the stall below starts the recovery and the end says why (ix.end_why) */
    {
        const aw_pf_step_t *n=AW_PathfindStep(ix.leg+1);
        aw_pf_credit_t c;int diag,said;
        credit=point_credit(p,s->at,0,n?n->at:NULL,ix.leg+1,place_expect(p,s->at,0,ix.leg+1),distance,reach,&c,&diag);
        move_seen(p);
        said=ix.said_leg==ix.leg+1 && ix.said_credit==diag;
        if(credit!=AW_PF_CREDIT_OUT && !AW_PF_COUNTS(credit) && !said){
            ix.said_leg=ix.leg+1;ix.said_credit=diag;
            AW_PathfindStepName(ix.leg,name,sizeof(name));
            if(diag==AW_PF_CREDIT_PROBE || diag==AW_PF_CREDIT_ON){   /* the way on alone: as before */
                place_words(p,place,sizeof(place));
                say("%s: point %d of %d (%s) %ld away, within reach, but the way on to the next point is not in sight "
                    "from here: on to the point itself; at %s",verb(),ix.leg+1,ix.legs,name,(long)distance,place);
            }
            else{
                char what[96];
                Q_snprintf(what,sizeof(what),"point %d of %d (%s)",ix.leg+1,ix.legs,name);
                sanity_line(p,what,s->at,&c,diag,0);
                Q_snprintf(ix.refusal,sizeof(ix.refusal),"not counted at point %d of %d (%s): %s",ix.leg+1,ix.legs,name,
                           credit_reason(&c,diag,1));
                Q_snprintf(ix.end_why,sizeof(ix.end_why),"%s",ix.refusal);
                ix.refusals++;ix.refused_key=ix.leg+1;
            }
        }
        if(AW_PF_COUNTS(credit)){
            AW_PathfindStepName(ix.leg,name,sizeof(name));
            if(credit==AW_PF_CREDIT_WARNING){
                char what[96];
                Q_snprintf(what,sizeof(what),"point %d of %d (%s)",ix.leg+1,ix.legs,name);
                sanity_line(p,what,s->at,&c,diag,1);
                ix.warnings++;
            }
            if(ix.refused_key==ix.leg+1){ix.recovered++;ix.refused_key=0;}
            ix.end_why[0]=0;   /* walked on: an earlier refusal is no reason for a later end */
            ix.held=0;         /* nor the one who held an earlier link (INTERACT-WALK-BLOCKED-BY-WANDERER-75) */
            say("%s: point %d of %d (%s%s) at local %ld %ld %ld",verb(),ix.leg+1,ix.legs,name,
                s->seam?", over the cell border":"",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
            ix.leg++;ix.points_walked++;ix.retried=0;ix.evade_until=0;ix.waits=0;ix.wait_until=0;
            ix.all_points++;
            AW_InteractWalkStart(&ix.walk,realtime);
            if(!AW_PathfindStep(ix.leg))last_leg(p);
            return;
        }
    }
    if(waiting(p,s->at,cmd))return;
    if(going_round(p,s->at,cmd))return;
    /* never ARRIVED here (the point's arrival is the credit's alone): in the window or not, a stall starts the recovery */
    verdict=AW_InteractWalkJudge(&ix.walk,distance,-1,0,realtime);
    if(verdict!=AW_IX_GOING){
        const char *what;
        if(verdict==AW_IX_STALLED && door_next(p,s->at))return;   /* a hinged door in the way */
        what=walk_blocker(p,s->at);
        if(verdict==AW_IX_STALLED && stall_next(p,s->at,what))return;
        if(verdict==AW_IX_STALLED)held_note(p,s->at,what);   /* who holds the link, for a blocked end */
        if(verdict==AW_IX_STALLED && detour(p,what))return;   /* the route again without that link */
        AW_PathfindStepName(ix.leg,name,sizeof(name));
        if(ix.leg)AW_PathfindStepName(ix.leg-1,from,sizeof(from));else Q_snprintf(from,sizeof(from),"the player's place");
        /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the end says why the point refused where he stood did not count (a
         * swimmer: no way out of the water here): fail() adds ix.end_why, also after a new plan */
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: route stopped %ld from point %d of %d (%s) after %ld units in %ld s: %s, in the way: %s; at %s",verb(),
            (long)distance,ix.leg+1,ix.legs,name,(long)ix.walked,(long)(realtime-ix.walk_began),
            verdict==AW_IX_TOO_LONG?"too long":ix.waits?"no nearer after its waits and going round":
            "no nearer after going round once",what,place);
        if(falls_back()){
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the link from %s to %s was blocked by %s",from,name,what);
            say("%s: teleport-assisted from here",verb());to_teleport();return;
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","point %d of %d (%s) still %ld away after %ld s",ix.leg+1,ix.legs,
                                       name,(long)distance,(long)AW_IX_WALK_SECONDS);
        else fail("blocked","the link from %s to %s is blocked, %ld short of it, in the way: %s%s",from,name,
                  (long)distance,what,verdict==AW_IX_STALLED?held_words():"");
        return;
    }
    face_way(p,s->at);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    steer(p,s->at,flat_to(p,ix.aim),cmd);
}
/* ---- over the map borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
/* the target is on another map of the open world: the walk toward it, over the path grid (path) or straight (FAR) */
static void far_start(edict_t *p){
    float at[3],g[3];char place[256];
    if(!fb_sets_out("the walk over the map borders"))return;   /* round 3: before the run key */
    if(!far_point(at)){fail("not reached","its place cannot be put in the units of %s",sv.name);return;}
    place_words(p,place,sizeof(place));
    if(!ix.far){
        say("%s: %s is on another map of the open world (global %ld %ld %ld, %ld from the player); walking over the map "
            "borders%s from %s",verb(),ix.label,(long)ix.point[0],(long)ix.point[1],(long)ix.point[2],(long)flat_to(p,at),
            ix.path?" along the path grid":"",place);
        run_key();
    }
    ix.far=1;
    if(AW_WorldToSource(sv.name,p->v.origin,g)){VectorCopy(g,ix.last_global);ix.global_ok=1;}
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
    VectorCopy(p->v.origin,ix.last);ix.cell_known=0;ix.cell_at=0;ix.walk_began=realtime;
    stage(IX_FAR);
    if(ix.path)plan_route(p);   /* IX_ROUTE over the grid, or FAR straight on */
}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the walk toward another map at its point (dbg goto point) although the scene in play
 * never said it holds it (here()): judged as spot_frame judges a point, by its four checks (aw_pathfind.h
 * AW_RoutePointCredit: its height, his body's state, its floor), and reached when they count (aw_interact.h
 * AW_InteractFarAtPoint), never a stall "0 from it". On another floor: a path run plans the way to its floor (the local
 * route, its height counted, AW_LR_REPLANS plans), then the run stops by name (the assisted lane: the teleport), as
 * spot_frame. 1 when the run ended or a plan began; 0 the walk goes on. A backstop of here(): up to v0.0.76-dev1 such a
 * walk ended only at a map border or with the point in the scene (leg 6 of the main quest's first rung: here()) */
static int far_at_point(edict_t *p,const float *at,float distance){
    float reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime),dz,level[3];int credit,diag,floor_off;
    aw_pf_credit_t c;char how[256];
    if(!ix.spot || distance>reach)return 0;
    credit=point_credit(p,ground_at(p,at,level),1,NULL,IX_SPOT_KEY,ground_expect(p,at),distance,reach,&c,&diag);
    dz=at[2]-p->v.origin[2];
    if(AW_InteractFarAtPoint(ix.spot,distance,reach,AW_PF_COUNTS(credit))){
        stop_run_key();
        if(credit==AW_PF_CREDIT_WARNING){sanity_line(p,"the point",at,&c,diag,1);ix.warnings++;}
        if(ix.refused_key==IX_SPOT_KEY){ix.recovered++;ix.refused_key=0;}
        Q_snprintf(how,sizeof(how),"(walked %ld units in %ld s; %ld from it on the level, within a route point's reach "
                   "%ld, %ld %s it, %s; no map border crossed, %s in play)",(long)ix.walked,
                   (long)(realtime-ix.walk_began),(long)distance,(long)c.reach,(long)fabs(dz),dz>0?"below":"above",
                   AW_BodyStateName(c.state),sv.name);
        finish("reached",how);
        return 1;
    }
    floor_off=!ix.ground && (diag==AW_PF_CREDIT_FLOOR || (diag==AW_PF_CREDIT_SURFACE && c.surface==AW_PF_SURF_OTHER));
    if(!floor_off || !ix.path)return 0;
    if(ix.lr_stalls<AW_LR_REPLANS){ix.lr_stalls++;ix.lr_floor=1;lr_target(p,"its point is on another floor");return 1;}
    stop_run_key();
    if(falls_back()){
        say("%s: teleport-assisted from here",verb());
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"the point is %ld %s him on another floor after %d local routes",
                   (long)fabs(dz),dz>0?"above":"below",ix.lr_stalls);
        to_teleport();return 1;
    }
    rs_floor=1;
    fail("not reached","%ld from it on the level but %ld %s it: another floor",(long)distance,(long)fabs(dz),
         dz>0?"below":"above");
    return 1;
}
/* FAR: straight toward a target on another map by the player's own forward key (no grid route, or its end reached):
 * until the engine's handoff at the map border (CROSS), the target in this scene (KEYS), a point reached where it lies
 * (far_at_point), or the walk stops: once round a stalled stretch on a path run, then blocked or too long by name
 * (auto: the teleport from there) */
static void far_frame(edict_t *p,usercmd_t *cmd){
    float at[3],distance;int verdict;const char *what;char place[256];
    if(cross_now())return;
    if(!game_has_keys() || AW_PlayerDead()){
        fail("interrupted","the walk was stopped: %s",AW_PlayerDead()?died_words():"a window or the console opened");
        return;
    }
    if(here(at)){say("%s: %s is in the scene in play now: on to it",verb(),ix.label);ix.far=0;stage(IX_KEYS);return;}
    if(!far_point(at)){fail("not reached","its place cannot be put in the units of %s",sv.name);return;}
    VectorCopy(at,ix.aim);
    track(p);
    distance=flat_to(p,at);
    if(far_at_point(p,at,distance))return;
    move_seen(p);
    if(waiting(p,at,cmd))return;
    if(going_round(p,at,cmd))return;
    verdict=AW_InteractLongWalkJudge(&ix.walk,distance,-1,1,realtime);   /* a long way: only a stall ends it */
    if(verdict!=AW_IX_GOING){
        if(verdict==AW_IX_STALLED && door_next(p,at))return;   /* a hinged door in the way */
        what=walk_blocker(p,at);
        if(verdict==AW_IX_STALLED && stall_next(p,at,what))return;
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: walk toward its map stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s",verb(),
            (long)distance,ix.label,(long)ix.walked,(long)(realtime-ix.walk_began),verdict==AW_IX_TOO_LONG?"too long":
            "no nearer for a second and a half",what,place);
        if(falls_back()){
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the walk toward its map stopped %ld from it, in the way: %s",
                       (long)distance,what);
            say("%s: teleport-assisted from here",verb());to_teleport();return;
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","%ld from it after %ld s of walking toward its map",(long)distance,
                                       (long)AW_IX_WALK_SECONDS);
        else fail("blocked","the walk toward its map stopped %ld from it, in the way: %s",(long)distance,what);
        return;
    }
    face_way(p,at);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    if(ix.path)steer(p,at,distance,cmd);
}
/* CROSS: the scene changed or loads while an outdoor run walked. Waits for the next map in play and the keys, then
 * tells the map border's handoff (outdoors, the player's global place kept: the walk goes on, KEYS plans again) from a
 * room, a jump, or a handoff that did not happen (the map refused: the same scene), each ending the run by name */
static void cross_frame(edict_t *p,usercmd_t *cmd){
    float g[3]={0,0,0},moved=-1;long cx=0,cy=0;char cell[64],place[256];const char *region=NULL;int where,verdict;
    size_t n;
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    if(AW_PlayerDead()){fail("interrupted","%s at the map border",died_words());return;}
    if(AW_SceneStarting() || cls.signon!=SIGNONS){
        /* the load still pending in the old map: where he stands there is the place to keep */
        if(!strcmp(sv.name,ix.cross_from) && AW_WorldToSource(sv.name,p->v.origin,g)){VectorCopy(g,ix.last_global);
                                                                                     ix.global_ok=1;}
        if(realtime>ix.stage_at+IX_TP_WAIT)fail("interrupted","the next map was not in play %ld s after the map border "
                                                "of %s",(long)IX_TP_WAIT,ix.cross_from);
        return;
    }
    if(!strcmp(sv.name,ix.cross_from)){
        fail("not reached","the map border's handoff from %s did not happen (the next map was refused or not loaded); "
             "the player is still in it",ix.cross_from);
        return;
    }
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys after the map border "
                                                 "(the console or a window stayed open %ld s)",(long)IX_KEYS_WAIT);
        return;
    }
    if(ix.frames++<2)return;   /* the new map's first frames: its own tick places the player */
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(where==1 && ix.global_ok && AW_WorldToSource(sv.name,p->v.origin,g))
        moved=(float)sqrt((g[0]-ix.last_global[0])*(g[0]-ix.last_global[0])+(g[1]-ix.last_global[1])*
                          (g[1]-ix.last_global[1]));
    verdict=AW_InteractCrossVerdict(where==1,moved);
    if(verdict==AW_IX_CROSS_ROOM){
        fail("interrupted","the scene changed from %s to %s, a room (\"%s\"), not the next map of the open world",
             ix.cross_from,sv.name,where==2?cell:"unknown");
        return;
    }
    if(verdict==AW_IX_CROSS_AWAY && moved<0){
        /* GOTO-BORDER-MOVE-UNMEASURED-77: unmeasured is no handoff either, and it says so (not "stands -1 from") */
        fail("interrupted","the scene changed from %s to %s and %s, so the handoff cannot be told from a teleport or a "
             "load",ix.cross_from,sv.name,ix.global_ok?"his place on it cannot be put in the open world's units":
             "his place before the map border was not recorded");
        return;
    }
    if(verdict==AW_IX_CROSS_AWAY){
        fail("interrupted","the scene changed from %s to %s and the player stands %ld from where he stood (the map "
             "border's handoff keeps his place: a teleport or a load)",ix.cross_from,sv.name,(long)moved);
        return;
    }
    /* GOTO-TARGET-OLD-MAP-FRAME-77: the local route's goal, its grid route to fall back on, a leg tried, a plan searched
     * ahead and a back-out are in the old map's units: none of them carried over (KEYS plans again in this one's) */
    ix.lr_goal_set=0;ix.lr_undo_legs=0;ix.lr_leg_tried=0;ix.lr_ahead=0;ix.lr_searching=0;ix.bo=0;
    ix.lr_grid_estimate=0;
    ix.crossings++;
    n=strlen(ix.cross_path);
    if(!n)Q_snprintf(ix.cross_path,sizeof(ix.cross_path),"%s to %s",ix.cross_from,sv.name);
    else if(n+strlen(sv.name)+6<sizeof(ix.cross_path))
        Q_snprintf(ix.cross_path+n,(int)(sizeof(ix.cross_path)-n)," to %s",sv.name);
    place_words(p,place,sizeof(place));
    say("%s: map border: %s to %s by the engine's handoff, the player's place kept (%ld from where he stood); the walk "
        "goes on from %s",verb(),ix.cross_from,sv.name,(long)moved,place);
    VectorCopy(g,ix.last_global);
    /* GOTO-VALIDATED-ROUTE-RECOVERY-77: a recovery's approach or follow goes on, its stretch in this map's units */
    if(rv_crossed(p))return;
    stage(IX_KEYS);
}

/* ---- the flight (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, aw_interact.h "the flight") ----
 * The player's own Levitate movement only: the view turned and tilted to the leg's point (cl.viewangles, as the mouse
 * moves it) and the forward key held (the move's forward part); the flight itself is aw_move.c's (along the view at the
 * effect's fly speed). Nothing here moves him: a wall, a rock or a ceiling stops him as it stops a player. */
/* the player's Levitate as the lines say it ("Levitate 15 for 44 s", each entry; dbg levitate's marked) */
static void levitate_words(char *out,int size){
    aw_effect_info_t fx[AW_IX_FX];aw_ix_fx_t one;char w[64];int i,n,used=0;
    out[0]=0;
    n=AW_EffectsList(AW_ACTOR_PLAYER_REF,fx,AW_IX_FX);
    for(i=0;i<n && used<size-1;i++){
        if(fx[i].effect!=AW_EFFECT_LEVITATE)continue;
        one.effect=(short)fx[i].effect;one.arg=-1;one.source=fx[i].source;one.magnitude=fx[i].magnitude;
        one.left=fx[i].kind?-1.f:fx[i].left;
        effect_words(&one,w,sizeof(w));
        Q_snprintf(out+used,size-used,"%s%s%s",used?", ":"",w,fx[i].source==AW_EFFECT_SOURCE_DEBUG?" (dbg levitate)":"");
        used=(int)strlen(out);
    }
    if(!used)Q_snprintf(out,size,"Levitate from an always-active spell or a worn item");
}
/* the player's box with its eye at EYE: its origin */
static void origin_at(edict_t *p,const float *eye,float *origin){
    float now[3];
    eye_of(p,now);
    origin[0]=eye[0];origin[1]=eye[1];origin[2]=eye[2]-(now[2]-p->v.origin[2]);
}
/* the player's box along the leg FROM -> TO (eye points; the people and creatures left out, they move): NULL open, else
 * what is in the way and *SHORT how far short of TO */
static const char *box_blocker(edict_t *p,const float *from,const float *to,float *short_by){
    vec3_t a,b,d;trace_t t;edict_t *e;float length;
    origin_at(p,from,a);origin_at(p,to,b);
    t=SV_Move(a,p->v.mins,p->v.maxs,b,MOVE_NOMONSTERS,p);
    if(t.fraction>=1 && !t.allsolid)return NULL;
    VectorSubtract(b,a,d);length=(float)sqrt(DotProduct(d,d));
    if(short_by)*short_by=(1-t.fraction)*length;
    e=t.ent;
    if(!e || e==sv.edicts)return "the map (a wall, a floor, a rock or a fixed shape)";
    if(e->v.netname && pr_strings[e->v.netname])return pr_strings+e->v.netname;
    return e->v.classname?pr_strings+e->v.classname:"an entity";
}
/* the flight's end: the aim point, raised so that the player's box over it clears the target's feet (a person on a
 * ledge is aimed at the chest; the box below the eye would meet the ledge) */
static void fly_goal(edict_t *p,float *goal){
    float local[3],feet,stand;edict_t *e;
    VectorCopy(ix.aim,goal);
    feet=ix.aim[2];
    if(ix.being && here(local) && (e=being_now(local))!=NULL)feet=e->v.origin[2]+e->v.mins[2];
    else if(!ix.being && ix.measured)feet=ix.lo[2];
    stand=p->v.view_ofs[2]-p->v.mins[2]+IX_FLY_CLEAR;   /* the eye over the player's own feet */
    if(goal[2]<feet+stand)goal[2]=feet+stand;
}
/* the flight's lines: where and how far, the effect's time left */
static void fly_say(edict_t *p,const char *what){
    char place[256],lev[192];float eye[3],*to=ix.fly_legs[ix.fly_leg];
    eye_of(p,eye);
    place_words(p,place,sizeof(place));levitate_words(lev,sizeof(lev));
    say("%s: %s: leg %d of %d, %ld from its point, %ld above the start, %ld units flown in %ld s, %s, %ld units/s; at %s",
        verb(),what,ix.fly_leg+1,ix.fly_count,(long)sqrt((to[0]-eye[0])*(to[0]-eye[0])+(to[1]-eye[1])*(to[1]-eye[1])+
        (to[2]-eye[2])*(to[2]-eye[2])),(long)(p->v.origin[2]-ix.fly_from_z),(long)ix.fly_flown,
        (long)(realtime-ix.fly_began),lev,(long)ix.fly_speed,place);
    ix.fly_said=realtime;
}
/* KEYS for fly: refused unless the player is levitating; in reach already: the face; else the route is chosen */
static void fly_keys(edict_t *p,int is_here){
    const char *why="";float speed=0,eye[3],short_by=0;char place[256],lev[192];
    if(!is_here){
        fail("not reached","is in another scene (%s), the player in %s; a flight does not go through doors",
             ix.map[0]?ix.map:"outdoors, another map",sv.name);
        return;
    }
    if(!aim_now()){fail("missing reference","is not in this scene now");return;}
    if(!AW_MoveLevitating(&speed,&why)){
        if(!fb_sets_out("the flight"))return;   /* round 3: its Levitate is cast for the flight alone: asked first */
        if(magic_on(p,MG_FLY))return;   /* DBG-INTERACT-FIND-LADDER-75: his own Levitate first, when it is allowed */
        fail("refused","the player is not levitating: %s; fly moves only by his own Levitate (a spell, a potion, a "
             "scroll, an enchantment or a blessing on him first)",why);
        return;
    }
    eye_of(p,eye);
    if(reach_of(eye)<=stop_distance() && !line_blocker(p,&short_by)){to_face(p,"(in reach where he is: no flight)");return;}
    if(!fb_sets_out("the flight"))return;   /* round 3 */
    ix.fly_debug=AW_MoveDebugLevitate();ix.fly_speed=speed;ix.fly_k=0;ix.fly_why[0]=0;
    place_words(p,place,sizeof(place));levitate_words(lev,sizeof(lev));
    say("%s: fly to %s from %s: %s, %ld units/s along the view; the route is chosen",verb(),ix.label,place,lev,
        (long)speed);
    stage(IX_FLYPLAN);
}
/* MSQ-ASSISTED-LANE-75: a flight that stops (no open route, blocked, too long, the Levitate ended in the air) takes, in
 * the assisted lane, the teleport to its record (dbg tp id, to_teleport) with WHY in its route: up to 30faf5331
 * (v0.0.75-dev12) it ended by name in that lane too, so the rungs after a stopped flight (the Ministry of Truth's
 * climb, the Telvanni towers) stayed unchecked in the very pass meant to reach them (the lane's limits, read in its
 * source and reported; no run in play). 1 when it did; the honest lane ends by name, as ever. Not refused (he is not
 * levitating) or a target in another scene: the flight never began */
static int fly_falls_back(const char *why){
    /* DBG-INTERACT-FIND-LADDER-75: a flight the ladder began (magic_fly) ends in the ladder: the face looks from where
     * he is now, and the run's end names every way tried; never "interrupted" for a way it chose itself */
    if(ix.mg_flight && !falls_back()){
        say("%s: own magic: the flight %s; the face looks from here",verb(),why);
        ix.mg_state[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_STOPPED;
        stage(IX_FACE);
        return 1;
    }
    if(!falls_back())return 0;
    say("%s: teleport-assisted from here",verb());
    Q_snprintf(ix.route_why,sizeof(ix.route_why),"the flight %s",why);
    to_teleport();
    return 1;
}
/* FLYPLAN: the routes of AW_InteractFlyRoute in order, a few a frame, the player's box traced along each leg; the first
 * one open and within the tilt is flown; none: named */
static void fly_plan_frame(edict_t *p,usercmd_t *cmd){
    float eye[3],goal[3],legs[AW_IX_FLY_LEGS][3],from[3],end[3],d[3],length,short_by=0,stop;const char *why="",*what;
    int n,i,k,ok;char place[256];
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the flight was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene or died");return;}
    if(!AW_MoveLevitating(&ix.fly_speed,&why)){
        if(ix.mg_flight && fly_falls_back("never began: the Levitate ended"))return;   /* DBG-INTERACT-FIND-LADDER-75 */
        fail("interrupted","the Levitate ended before the flight: %s",why);return;
    }
    eye_of(p,eye);fly_goal(p,goal);stop=stop_distance();
    for(k=0;k<IX_FLY_PLAN_STEP;k++,ix.fly_k++){
        if(!(n=AW_InteractFlyRoute(eye,goal,stop,ix.fly_k,legs))){
            place_words(p,place,sizeof(place));
            if(fly_falls_back("found none of its routes open and within the view's tilt"))return;
            fail("no route","none of the %d flight routes from here is open and within the view's tilt (%d up, %d down); "
                 "the straight line: %s; at %s",AW_IX_FLY_ROUTES,AW_IX_FLY_UP,AW_IX_FLY_DOWN,
                 ix.fly_why[0]?ix.fly_why:"open",place);
            return;
        }
        VectorCopy(eye,from);ok=1;
        for(i=0;i<n && ok;i++){
            if(!AW_InteractFlyTilt(from,legs[i])){
                if(!ix.fly_k)Q_snprintf(ix.fly_why,sizeof(ix.fly_why),"tilts past %d up or %d down",AW_IX_FLY_UP,
                                         AW_IX_FLY_DOWN);
                ok=0;break;
            }
            /* the last leg is traced to the stop distance short of its end (the target's own box is there) */
            VectorCopy(legs[i],end);
            if(i==n-1){
                VectorSubtract(legs[i],from,d);length=(float)sqrt(DotProduct(d,d));
                if(length>stop)VectorMA(legs[i],-stop/length,d,end);else VectorCopy(from,end);
            }
            if((what=box_blocker(p,from,end,&short_by))!=NULL){
                if(!ix.fly_k)Q_snprintf(ix.fly_why,sizeof(ix.fly_why),"blocked %ld short of its end by %s",(long)short_by,
                                         what);
                ok=0;break;
            }
            VectorCopy(legs[i],from);
        }
        if(!ok)continue;
        memcpy(ix.fly_legs,legs,sizeof(legs));ix.fly_count=n;ix.fly_leg=0;
        AW_InteractFlyRouteWordsFrom(ix.fly_k,eye,(const float (*)[3])ix.fly_legs,n,goal,ix.fly_words,
                                     (int)sizeof(ix.fly_words));
        if(n>1 && ix.fly_why[0])
            Q_snprintf(ix.fly_words+strlen(ix.fly_words),(int)(sizeof(ix.fly_words)-strlen(ix.fly_words)),
                       " (the straight line %s)",ix.fly_why);
        ix.fly_flown=0;VectorCopy(eye,ix.fly_last);ix.fly_from_z=p->v.origin[2];ix.fly_began=realtime;
        VectorCopy(p->v.origin,ix.last);ix.walked=0;ix.cell_known=0;ix.cell_at=0;ix.walk_began=realtime;
        AW_InteractWalkStart(&ix.walk,realtime);
        place_words(p,place,sizeof(place));
        say("%s: fly: route %s, %d leg%s, %ld routes tried; at %s",verb(),ix.fly_words,n,n==1?"":"s",(long)ix.fly_k+1,
            place);
        stage(IX_FLY);
        return;
    }
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the flight's view, turned AND tilted to the leg's point, the one place besides
 * the face (set_view) that tilts it: a levitating player climbs and dives by where he looks (aw_move.c), so the flight
 * steers with the pitch; every walk keeps the view level (tests/test_aimpoint.py) */
static void fly_view(float tilt,float yaw){
    V_StopPitchDrift();cl.viewangles[0]=tilt;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
}
/* FLY: each leg flown by the view and the forward key, judged each frame like the walk (reached, stalled, too long);
 * the last leg's end follows the target (a person may move); the Levitate ending in the air ends the run */
static void fly_frame(edict_t *p,usercmd_t *cmd){
    float eye[3],prev[3],*to,d[3],distance,reach,yaw=cl.viewangles[1],pitch,short_by=0;int verdict,last;
    const char *why="",*what;char how[160];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the flight was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene or died during the flight");return;}
    eye_of(p,eye);
    VectorCopy(ix.fly_last,prev);   /* the eye a frame ago: this frame's flight is PREV -> EYE */
    VectorSubtract(eye,ix.fly_last,d);ix.fly_flown+=(float)sqrt(DotProduct(d,d));VectorCopy(eye,ix.fly_last);
    if(AW_MoveDebugLevitate())ix.fly_debug=1;
    if(!AW_MoveLevitating(&ix.fly_speed,&why)){
        Q_snprintf(how,sizeof(how),"ended with the Levitate in the air, leg %d of %d, %ld units flown",ix.fly_leg+1,
                   ix.fly_count,(long)ix.fly_flown);
        if(fly_falls_back(how))return;
        fail("interrupted","the Levitate ended in the air (%s) after %ld s of flight, leg %d of %d, %ld units flown, "
             "%ld from it: he falls",why,(long)(realtime-ix.fly_began),ix.fly_leg+1,ix.fly_count,(long)ix.fly_flown,
             (long)reach_of(eye));
        return;
    }
    track(p);
    last=ix.fly_leg>=ix.fly_count-1;
    if(last)fly_goal(p,ix.fly_legs[ix.fly_leg]);   /* the target's place now */
    to=ix.fly_legs[ix.fly_leg];
    VectorSubtract(to,eye,d);distance=(float)sqrt(DotProduct(d,d));
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the leg's reach counts a frame at most AW_IX_FLY_REACH_FRAME_MAX (up to
     * v0.0.75-dev12 a hitch widened it without a bound: 400 at 200 units/s on a 1 s frame, read in the verdict audit
     * of 5b65ff087); a frame's flight past the point is judged by its own segment PREV -> EYE (aw_interact.h) */
    reach=AW_InteractFlyLegReach(ix.fly_speed,(float)host_frametime);
    if(last && ((reach_of(eye)<=stop_distance() && !line_blocker(p,&short_by)) || distance<=reach ||
                AW_InteractFlySegmentNear(prev,eye,to)<=AW_IX_FLY_REACH_MIN)){
        Q_snprintf(how,sizeof(how),"(flew %ld units in %ld s, %ld above the start)",(long)ix.fly_flown,
                   (long)(realtime-ix.fly_began),(long)(p->v.origin[2]-ix.fly_from_z));
        to_face(p,how);
        return;
    }
    /* FLY-PLANNER-NO-SHAFT-CLIMB-75: a straight up (down) first route's climb (sink) only at its point's height */
    if(!last && AW_InteractFlyLegPassed(ix.fly_k,ix.fly_leg,ix.fly_from_z+(eye[2]-p->v.origin[2]),prev,eye,to,reach)){
        fly_say(p,"leg flown");
        ix.fly_leg++;AW_InteractWalkStart(&ix.walk,realtime);
        return;
    }
    verdict=AW_InteractJudge(&ix.walk,distance,-1,1,realtime,AW_IX_FLY_SECONDS);
    if(verdict!=AW_IX_GOING){
        what=box_blocker(p,eye,to,&short_by);
        fly_say(p,verdict==AW_IX_TOO_LONG?"flight too long":"flight stopped, no nearer for a second and a half");
        Q_snprintf(how,sizeof(how),"%s %ld from leg %d's point of %d, in the way: %s",verdict==AW_IX_TOO_LONG?
                   "took too long,":"stopped",(long)distance,ix.fly_leg+1,ix.fly_count,
                   what?what:"nothing the box meets");
        if(fly_falls_back(how))return;
        if(verdict==AW_IX_TOO_LONG)fail("not reached","leg %d of %d still %ld from its point after %ld s of flight",
                                       ix.fly_leg+1,ix.fly_count,(long)distance,(long)AW_IX_FLY_SECONDS);
        else fail("blocked","the flight stopped %ld from leg %d's point of %d, in the way: %s",(long)distance,
                  ix.fly_leg+1,ix.fly_count,what?what:"nothing the player's box meets (the controls held?)");
        return;
    }
    if(realtime>=ix.fly_said+AW_IX_FLY_SAY_SECONDS)fly_say(p,"flying");
    /* the view turned and tilted to the leg's point (the player's own range), the forward key held */
    AW_InteractView(eye,to,&yaw,&pitch);
    fly_view(pitch,yaw);
    cmd->forwardmove=cl_forwardspeed.value;cmd->sidemove=0;cmd->upmove=0;
}
/* KEYS: the game has the keys and the scene is in play; then the target is checked and the way chosen */
static void keys_frame(edict_t *p){
    float local[3],short_by=0;int is_here,stand,way;
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys (the console or a window "
                                                 "stayed open %ld s)",(long)IX_KEYS_WAIT);
        return;
    }
    is_here=here(local);
    if(is_here && ix.being && !being_now(local)){
        if(realtime<ix.stage_at+IX_JOIN_WAIT)return;   /* the scene's actors join after its load, a few a tick */
        fail("missing reference","is not alive in this scene now (dead, disabled or not placed)");return;
    }
    if(is_here && !ix.being && !ix.spot && (AW_ObjectDisabled((unsigned)ix.reference) ||
                                            AW_ObjectDisabled((unsigned)AW_InteractRefOther(ix.reference)))){
        fail("missing reference","is taken or disabled now");return;
    }
    if(ix.how==AW_IX_TP){to_teleport();return;}
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a target of the open world, the player in it: the walk may cross map borders */
    ix.cross=!ix.map[0] && outdoors();
    /* GOTO-BORDER-MOVE-UNMEASURED-77: the global place the map border's handoff keeps, from the run's first frame on.
     * Each run starts with none (the command's memset); a walking stage calls cross_now() before its track(), and the
     * next map spawns before the next frame's keys (host.c: AW_SceneTick ends the frame, Cbuf_Execute starts the next),
     * so a point started at the border crossed with none kept and cross_frame read it as a jump (r005, point 64) */
    if(ix.cross && AW_WorldToSource(sv.name,p->v.origin,ix.last_global))ix.global_ok=1;
    if(ix.how==AW_IX_FLY){fly_keys(p,is_here);return;}   /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75 */
    if(!is_here){
        /* MSQ-ASSISTED-LANE-75: a walk or run (and an outdoor point's, since 30faf5331) in the assisted lane asks
         * auto's way (over the map borders outdoors; a room's target, or one he must leave a room for: the teleport) */
        way=AW_InteractFarWay(falls_back()?AW_IX_AUTO:ix.how,!ix.map[0],ix.cross);
        if(way==AW_IX_FAR_WALK){far_start(p);return;}
        if(way==AW_IX_FAR_TP){say("%s: %s is not in the scene in play (%s); teleport-assisted",verb(),ix.label,sv.name);
                              Q_snprintf(ix.route_why,sizeof(ix.route_why),"not in the scene in play");
                              to_teleport();return;}
        fail("not reached","is in another scene (%s), the player in %s%s; a walk does not go through doors (tp or auto "
             "teleports)",ix.map[0]?ix.map:"outdoors, another map",sv.name,ix.map[0]?"":", a room");
        return;
    }
    ix.far=0;
    if(!aim_now()){fail("missing reference","is not in this scene now");return;}
    /* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a point has no place to use it from: the walk (spot_frame judges it) */
    if(ix.spot){if(start_walk(p) && ix.path)plan_route(p);return;}
    /* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: already in reach with a clear line and the view within its tilt: no walk
     * (the walk went on to the target's own place: onto a bench to the book under it, over the bar's flap); no place
     * on this level: named (a path run first walks its route: the grid may climb to it) */
    stand=stand_now(p);
    if(stand==AW_IX_STAND_OK && !line_blocker(p,&short_by)){to_face(p,"(in reach where the player stands: no walk)");return;}
    /* DBG-INTERACT-SEARCHES-BEFORE-USE-79: the line to its aim point meets something, or he stands past the walk's own
     * stop, but the use key takes it from here: no walk, and no search of one. A person or creature may walk on, so one
     * is walked to until the stand is good */
    if((stand==AW_IX_STAND_OK || (stand==AW_IX_STAND_NEARER && !ix.being)) && use_from_here(p))return;
    if(stand==AW_IX_STAND_OUT && !ix.path){no_stand(p);return;}
    if(start_walk(p) && ix.path)plan_route(p);
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74, AW_IX_STAND_BACK: the view to it tilts past its limit from here (over it, or
 * right under it): the player's own back key, the view turned to it and level, until the place is good (walk_frame);
 * no gain for a second and a half (a wall behind) or too long: blocked, named (auto: the teleport) */
static void step_back(edict_t *p,const float *eye,usercmd_t *cmd){
    float x=ix.aim[0]-eye[0],y=ix.aim[1]-eye[1],flat=(float)sqrt(x*x+y*y),behind[3];int verdict;long by;
    const char *what;char place[256];
    by=(long)(ix.aim[2]-eye[2]);
    if(ix.backing!=1){
        ix.backing=1;ix.backed=1;AW_InteractWalkStart(&ix.walk,realtime);   /* backed: the ladder's line */
        place_words(p,place,sizeof(place));
        say("%s: a step back from %s: from here the view to it tilts past %d down or %d up (%ld from it on the level, its "
            "aim point %ld %s the eye); at %s",verb(),ix.label,AW_IX_TILT_DOWN,AW_IX_TILT_UP,(long)flat,by<0?-by:by,
            by<0?"below":"above",place);
    }
    verdict=AW_InteractWalkJudge(&ix.walk,-flat,-1e30f,1,realtime);   /* the gain: further from it on the level */
    if(verdict!=AW_IX_GOING){
        behind[0]=2*p->v.origin[0]-ix.aim[0];behind[1]=2*p->v.origin[1]-ix.aim[1];behind[2]=p->v.origin[2];
        what=walk_blocker(p,behind);
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: step back stopped %ld from %s on the level after %ld s: %s, in the way: %s; at %s",verb(),(long)flat,
            ix.label,(long)(realtime-ix.walk.started),verdict==AW_IX_TOO_LONG?"too long":"no further for a second and a "
            "half",what,place);
        if(falls_back()){
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"no room to step back from it, in the way: %s",what);
            say("%s: teleport-assisted from here",verb());to_teleport();return;
        }
        fail("blocked","no room to step back from it to a view within the tilt, %ld from it on the level, in the way: %s",
             (long)flat,what);
        return;
    }
    cl.viewangles[1]=(float)(Q_atan2(y,x)*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
    cmd->forwardmove=-walk_speed();cmd->sidemove=0;cmd->upmove=0;
}
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: the use key's focus from where the player stands, the view along ANGLES, in
 * the use key's own order (cl_input.c IN_AWUseDown): the opening's own object first (aw_opening.c AW_OpeningUse: the
 * courtyard barrel, whose focus row the scene's focus sets aside for it), then the scene's (aw_scene.c
 * AW_SceneFocusFrom, the player's place and view put back). Its kind (the opening's: AW_FOCUS_THING), *R its reference,
 * *ACTOR a being, *OPENING 1 for the opening's */
static int use_focus_from(edict_t *p,const float *angles,unsigned *r,edict_t **actor,int *opening){
    unsigned own=AW_OpeningFocusReference(angles);
    *opening=0;*r=0;*actor=NULL;
    if(own){*r=own;*opening=1;return AW_FOCUS_THING;}
    return AW_SceneFocusFrom(p->v.origin,angles,r,actor);
}
/* one aim point the stall tried (K: 0 its aim point, else the face's aim point K over its box) and the focus the use
 * key took there, for the stall's line when that focus is not the target */
static void focus_tried(int k,int kind,unsigned r,edict_t *actor,int opening,char *out,int size){
    const char *name=actor && actor->v.netname?pr_strings+actor->v.netname:"";char which[96];
    which[0]=0;
    if(r)Q_snprintf(which,sizeof(which)," (reference %u)",r);
    else if(name[0])Q_snprintf(which,sizeof(which)," (%s)",name);
    Q_snprintf(out,size,"%sfrom its %s: %s%s",k?"; ":"",k?AW_InteractAimTryName(k):"aim point",kind<0?
               "none can be read now":opening?"the opening's own object":focus_word(kind),which);
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: a walk stalled DISTANCE from the target (the eye EYE's own measure, reach_of)
 * with WHAT in the way: within the use key's own reach for it (use_reach) the use key's focus is asked from where the
 * player stands, the view turned and tilted to the aim point, then to the face's aim points over its measured box
 * (use_focus_from: the focus the use key takes from there, in its own order). When it is the target (aw_interact.h
 * AW_InteractStallUse), the face takes it from here, as a player presses the use key there, and the done line's route
 * says so: 1. Else 0, and the stall goes on as before (a door in the way, the door's front, round it, blocked by name,
 * auto's teleport). INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: then one line says why: beyond the reach (no focus asked),
 * or the focus from each aim point tried and what the line to its aim point meets. On v0.0.75-dev5 the walk to the
 * Hall of Wisdom's north canton door (reference 117172) stopped 36 from its use box at the east side of its entrance
 * (the Velothi entrance placement, reference 137141), which stood 23 to 31 in front of the box in every line from the
 * eye, so the use key's focus was not the door there (aw_scene.c door_along, DOOR_USE_SLACK 16), and it ended blocked
 * four times, silently, at
 * map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region / Vivec, St. Olms), local 298 -1358 160, global 33963 -97592 643, facing SW 219, tilt 0 */
static int stall_use(edict_t *p,const float *eye,float distance,const char *what,float short_by){
    float at[3],angles[3],reach=use_reach();unsigned r=0;edict_t *actor=NULL;int k,kind,focus=0,opening;
    char how[256],tried[640],place[256],meets[160];size_t n;
    if(distance>reach){   /* beyond the reach no focus is asked */
        place_words(p,place,sizeof(place));
        say("%s: no use from where the walk stopped: %ld from it, beyond the use key's reach %ld for it, so its focus is "
            "not asked; at %s",verb(),(long)distance,(long)reach,place);
        return 0;
    }
    tried[0]=0;
    ix.stall_asked=1;   /* DBG-INTERACT-FIND-LADDER-75: the ladder's line names this try */
    for(k=0;k<AW_IX_AIM_TRIES && !focus;k++){
        if(!k){VectorCopy(ix.aim,at);}
        else if(ix.being || !ix.measured || !AW_InteractAimTry(ix.lo,ix.hi,eye,k,at))break;
        angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(eye,at,&angles[1],&angles[0]);
        kind=use_focus_from(p,angles,&r,&actor,&opening);
        if(ix.being)focus=kind==AW_FOCUS_ACTOR && actor && ix.edict>0 && actor==EDICT_NUM(ix.edict);
        else if(ix.kind==AW_TPI_DOOR)focus=(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED) && is_it(r);
        else focus=kind==AW_FOCUS_THING && is_it(r);
        n=strlen(tried);
        focus_tried(k,kind,r,actor,opening,tried+n,(int)(sizeof(tried)-n));
    }
    if(!AW_InteractStallUse(AW_IX_STALLED,distance,reach,focus)){
        /* what the walk met: the line to its aim point (SHORT_BY over 0, walk_frame's own measure), else the way ahead */
        if(short_by>0)Q_snprintf(meets,sizeof(meets),"; the line to its aim point meets %s %ld short of it",what,
                                 (long)short_by);
        else Q_snprintf(meets,sizeof(meets),"; in the walk's way: %s",what);
        place_words(p,place,sizeof(place));
        say("%s: no use from where the walk stopped: %ld from it within the use key's reach %ld, the use key's focus "
            "from here is not it (%s)%s; at %s",verb(),(long)distance,(long)reach,tried,meets,place);
        return 0;
    }
    stop_run_key();
    ix.stall_used=1;ix.stall_at=distance;ix.stall_reach=reach;
    Q_snprintf(ix.stall_what,sizeof(ix.stall_what),"%s",what);
    Q_snprintf(how,sizeof(how),"(the walk stopped %ld from it after %ld units in %ld s, in the way: %s; within the use "
               "key's reach %ld its focus is it from here)",(long)distance,(long)ix.walked,(long)(realtime-ix.walk_began),
               what,(long)reach);
    to_face(p,how);
    return 1;
}
/* the use key's focus from where the player stands (the eye EYE) is the target, the view turned and tilted to the aim
 * point, then to the face's aim points over its box: use_focus_from, the use key's own order, as the stall above asks
 * it. The view the player has is not moved. */
static int focus_is_it(edict_t *p,const float *eye){
    float at[3],angles[3];unsigned r=0;edict_t *actor=NULL;int k,kind,focus=0,opening;
    for(k=0;k<AW_IX_AIM_TRIES && !focus;k++){
        if(!k){VectorCopy(ix.aim,at);}
        else if(ix.being || !ix.measured || !AW_InteractAimTry(ix.lo,ix.hi,eye,k,at))break;
        angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(eye,at,&angles[1],&angles[0]);
        kind=use_focus_from(p,angles,&r,&actor,&opening);
        if(ix.being)focus=kind==AW_FOCUS_ACTOR && actor && ix.edict>0 && actor==EDICT_NUM(ix.edict);
        else if(ix.kind==AW_TPI_DOOR)focus=(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED) && is_it(r);
        else focus=kind==AW_FOCUS_THING && is_it(r);
    }
    return focus;
}
/* DBG-INTERACT-SEARCHES-BEFORE-USE-79: an interact that starts within the use key's reach of its target: the focus asked
 * once, before any walk; when it is the target the face takes it from here, which reads the focus again before the key.
 * 1 when it did, else 0 and the walk sets out as before. In play the run stood 21 from the load door of the Andrano
 * Ancestral Tomb (reference 148757; map seyda, Exterior, cell -1,-9, Bitter Coast Region, local 2613 1367 185, global
 * -808 -66208 740, facing SW 219, tilt 21), its use reach 56; the doorway's placement meets the line to the use box 25
 * short of it, so the run searched a walk there three times (24344 probes, 1449 frames), walked 0 units and took the
 * door only from the stall's ask, 28 s later: the same focus from the same place. The cost: up to AW_IX_AIM_TRIES focus
 * traces, once a run. */
static int use_from_here(edict_t *p){
    float eye[3],distance,reach=use_reach();char how[160];
    if(!ix.use)return 0;
    eye_of(p,eye);distance=reach_of(eye);
    if(!(distance>=0) || distance>reach || !focus_is_it(p,eye))return 0;
    Q_snprintf(how,sizeof(how),"(in reach where the player stands, %ld from it, and the use key's focus is it from here: no "
               "walk)",(long)distance);
    to_face(p,how);
    return 1;
}
/* DBG-USE-WHEN-FOCUS-75 (aw_interact.h AW_InteractUsableAsk), the word usable: on the walk (straight, the path grid's
 * route, the local route), within the use key's reach, the focus is asked as the stall above asks it (the view turned
 * and tilted to the aim point, then to the face's aim points over its box: use_focus_from, the use key's own order)
 * every AW_IX_USABLE_FRAMES frames; the moment it is the target the walk ends there and the face takes it, which
 * reads the focus again from the view it sets (never forced: a focus the face does not see again goes on to the
 * face's own tries). 1 when the walk ended; 0 it goes on. The view the player walks with is not moved by the ask. */
static int usable_now(edict_t *p){
    float eye[3],distance,reach=use_reach();char how[256];
    eye_of(p,eye);distance=reach_of(eye);
    if(!AW_InteractUsableAsk(distance,reach,(unsigned long)host_framecount,ix.usable_frame))return 0;
    ix.usable_frame=(unsigned long)host_framecount;if(!ix.usable_frame)ix.usable_frame=1;
    ix.usable_asks++;
    if(!focus_is_it(p,eye))return 0;
    stop_run_key();
    ix.usable_found=1;ix.usable_at=distance;ix.usable_walked=ix.walked;
    Q_snprintf(how,sizeof(how),"(usable: the use key's focus was it %ld from the eye, within its reach %ld, after %ld "
               "units walked in %ld s, asked %d time%s on the way)",(long)distance,(long)reach,(long)ix.walked,
               (long)(realtime-ix.walk_began),ix.usable_asks,ix.usable_asks==1?"":"s");
    to_face(p,how);
    return 1;
}
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: a walk to a load door stalled at its side, its focus not the door from there
 * (stall_use): the door's front first, as a player lines up with a doorway before he walks to it (aw_interact.h
 * AW_InteractDoorFront: straight out from the face's middle on the player's side), once a run, before going round. 1
 * when the walk goes there (FRONT); 0 when it is no load door measured by its use box, the box has no face, the player
 * stands in front of it already, or the front was walked to in this run */
static int front_next(edict_t *p,const char *what){
    float from[3],x,y;char place[256];
    if(ix.being || ix.kind!=AW_TPI_DOOR || !ix.measured || ix.box_from!=IX_BOX_DOOR || ix.front!=IX_FRONT_NONE)return 0;
    feet_of(p,from);
    if(!AW_InteractDoorFront(ix.lo,ix.hi,from,ix.front_at))return 0;
    ix.front=IX_FRONT_WALK;
    x=ix.front_at[0]-(ix.lo[0]+ix.hi[0])*.5f;y=ix.front_at[1]-(ix.lo[1]+ix.hi[1])*.5f;
    place_words(p,place,sizeof(place));
    say("%s: no nearer for a second and a half, in the way: %s; beside the door, its focus not the door from here: to "
        "the door's front first, %ld straight out from its use box's middle at local %ld %ld, as a player lines up "
        "with a doorway; at %s",verb(),what,(long)sqrt(x*x+y*y),(long)ix.front_at[0],(long)ix.front_at[1],place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.evade_until=0;ix.avoiding=0;
    return 1;
}
/* FRONT (a part of the WALK stage): the forward key and the view toward the door's front (front_next), there only in
 * front of the door's face or on its front (aw_interact.h AW_InteractFrontReached; never a route point's reach, as wide
 * as the step itself at the game's frame rate: INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75, v0.0.75-dev8); there, or no nearer
 * for a second and a half, the walk to the door goes on from where he stands, its stall's count started again */
static void front_frame(edict_t *p,usercmd_t *cmd){
    float distance=flat_to(p,ix.front_at),feet[3];int verdict;char place[256];
    feet_of(p,feet);
    verdict=AW_InteractWalkJudge(&ix.walk,distance,AW_InteractFrontReached(ix.lo,ix.hi,feet,ix.front_at)?distance:-1,1,
                                 realtime);
    if(verdict!=AW_IX_GOING){
        ix.front=IX_FRONT_DONE;
        place_words(p,place,sizeof(place));
        if(verdict==AW_IX_ARRIVED)say("%s: at the door's front; on to the door from there; at %s",verb(),place);
        else say("%s: no nearer to the door's front, %ld short of it, in the way: %s; on to the door from here; at %s",
                 verb(),(long)distance,walk_blocker(p,ix.front_at),place);
        AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;ix.waits=0;ix.wait_until=0;
        return;
    }
    face_way(p,ix.front_at);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
}
/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75 (a part of the WALK stage): the walk to a point (dbg goto point X Y Z), straight or
 * after its grid route: the forward key and the view toward it, level; there within a route point's reach of it on the
 * level (aw_interact.h AW_InteractPointJudge), and the run ends reached, no face and no use. A stall: a hinged door in
 * the way opened, a path run round it and a wait for a person or creature, then blocked by name. Never a teleport in
 * the honest lane (in the assisted one, dbg lane: dbg tp X Y Z to its numbers, declared teleport-assisted).
 * On v0.0.75-dev8 the walk from Seyda Neen to the Balmora signpost east of it (reference 363600) went straight through
 * cell -1,-9, which has no path grid, into the rocks north of the road and stopped 462 from it, four times, at
 * map seyda, Exterior, cell -1,-9 (Bitter Coast Region), local 1909 599 144, global -3624 -69280 578, facing E 110, tilt 0;
 * the road itself bends south round them: a macro walks it by its points */
static void spot_frame(edict_t *p,usercmd_t *cmd){
    float distance=flat_to(p,ix.aim),reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    float dz,level[3];int verdict,floor_off,credit,diag,landing,ledge;const char *what;char place[256],how[256];
    aw_pf_credit_t c;
    if(waiting(p,ix.aim,cmd))return;
    if(going_round(p,ix.aim,cmd))return;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the point counts by the four checks (aw_pathfind.h AW_RoutePointCredit; its
     * height, the state, its floor), never on the level alone: up to v0.0.75-dev12 a walk without path ended "reached"
     * on another floor (the height said in its line) and in the air over it (a drop's walk, as the macros' walks off a
     * bridge or down a shaft). In the air or held by an arrival: no landing yet, no stall counted (the walk's limit
     * still runs), the forward key let go in the window; landed, judged. Evidence: the verdict audit of 5b65ff087
     * (read in the source, no run in play; aw_interact.c spot_frame, AW_InteractPointJudge on the level, floor_off only
     * with path): the macros whose goto point has no path and ends over a drop or on another floor
     * (tests/macros/quests/main/seg_ministry_ascent.awdbg line 39, from_gothren_dead_to_neloth_vote.awdbg 138,
     * from_neloth_vote_to_telvanni_named.awdbg 165 and 195, from_telvanni_kit_to_gothren_dead.awdbg 172, and
     * tests/macros/mechanics/spell-effects/levitate_ministry_ascent.awdbg 53) could be told "reached" without standing
     * there. Why: "reached" names the place he stands on, landed, never the one he passed over or stands under */
    credit=point_credit(p,ground_at(p,ix.aim,level),1,NULL,IX_SPOT_KEY,ground_expect(p,ix.aim),distance,reach,&c,
                        &diag);
    move_seen(p);
    landing=diag==AW_PF_CREDIT_STATE && (c.state==AW_BODY_AIRBORNE || c.state==AW_BODY_TRANSITION);
    if(landing)ix.walk.best_at=realtime;
    else if(credit!=AW_PF_CREDIT_OUT && !AW_PF_COUNTS(credit) && credit!=AW_PF_CREDIT_ON &&
            !(ix.said_leg==IX_SPOT_KEY && ix.said_credit==diag)){
        ix.said_leg=IX_SPOT_KEY;ix.said_credit=diag;
        sanity_line(p,"the point",ix.aim,&c,diag,0);
        Q_snprintf(ix.refusal,sizeof(ix.refusal),"not counted where the player stood: %s",credit_reason(&c,diag,1));
        Q_snprintf(ix.end_why,sizeof(ix.end_why),"%s",ix.refusal);
        ix.refusals++;ix.refused_key=IX_SPOT_KEY;
    }
    if(!AW_PF_COUNTS(credit))reach=-1;   /* the judge never says ARRIVED for a place not counted */
    verdict=AW_InteractPointJudge(&ix.walk,distance,reach,ix.cross,realtime);
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: over or under it by more than the player's height (and what the slope between
     * gives) is another floor, not there (judged on the level alone before): a path run plans the way to its floor
     * (the local route, its height counted), then stops by name; GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a walk without
     * path walks on to it and, stalled there, stops by name: never "reached" */
    dz=ix.aim[2]-p->v.origin[2];
    floor_off=!ix.ground && (diag==AW_PF_CREDIT_FLOOR || (diag==AW_PF_CREDIT_SURFACE && c.surface==AW_PF_SURF_OTHER));
    /* WALK-FALLS-OFF-RAMP-EDGE-78: the straight last stretch was planned by nobody: a ledge on it (aw_localroute.h LEDGES,
     * within the distance he needs to stop) ends it as another floor does: the way planned with the point's height counted,
     * its drops chosen and said, never stepped off unseen */
    ledge=ix.path && !ix.ground && !landing && verdict==AW_IX_GOING && distance>1 &&
          AW_FightEdgeAhead(p,(ix.aim[0]-p->v.origin[0])/distance,(ix.aim[1]-p->v.origin[1])/distance,distance);
    if((floor_off || ledge) && ix.path){
        if(ix.lr_stalls<AW_LR_REPLANS){
            ix.lr_stalls++;ix.lr_floor=1;
            lr_target(p,floor_off?"its point is on another floor":"a ledge on the straight way to its point");
            return;
        }
        stop_run_key();
        /* MSQ-ASSISTED-LANE-75: the assisted lane's teleport to the point's own numbers (to_teleport) */
        if(falls_back()){
            say("%s: teleport-assisted from here",verb());
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the point is %ld %s him%s after %d local "
                       "routes",(long)fabs(dz),dz>0?"above":"below",floor_off?" on another floor":", a ledge on the straight "
                       "way to it,",ix.lr_stalls);
            to_teleport();return;
        }
        rs_floor=1;
        if(!floor_off){
            fail("not reached","%ld from it on the level, %ld %s it: a ledge on the straight way to it",(long)distance,
                 (long)fabs(dz),dz>0?"below":"above");
            return;
        }
        fail("not reached","%ld from it on the level but %ld %s it: another floor",(long)distance,
             (long)fabs(dz),dz>0?"below":"above");
        return;
    }
    if(verdict==AW_IX_ARRIVED){
        stop_run_key();
        if(credit==AW_PF_CREDIT_WARNING){sanity_line(p,"the point",ix.aim,&c,diag,1);ix.warnings++;}
        if(ix.refused_key==IX_SPOT_KEY){ix.recovered++;ix.refused_key=0;}
        Q_snprintf(how,sizeof(how),"(walked %ld units in %ld s; %ld from it on the level, within a route point's reach "
                   "%ld, %ld %s it, %s",(long)ix.walked,(long)(realtime-ix.walk_began),(long)distance,(long)c.reach,
                   (long)fabs(dz),dz>0?"below":"above",AW_BodyStateName(c.state));
        if(ix.ground)Q_snprintf(how+strlen(how),sizeof(how)-strlen(how),"; followground: its height a hint, judged "
                                "where he stands%s",ix.swim?", swim":"");
        Q_snprintf(how+strlen(how),sizeof(how)-strlen(how),")");
        finish("reached",how);
        return;
    }
    if(verdict!=AW_IX_GOING){
        if(verdict==AW_IX_STALLED && door_next(p,ix.aim))return;   /* a hinged door in the way */
        what=walk_blocker(p,ix.aim);
        if(verdict==AW_IX_STALLED && stall_next(p,ix.aim,what))return;   /* a path run: round it, a wait */
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: walk stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s",verb(),(long)distance,
            ix.label,(long)ix.walked,(long)(realtime-ix.walk_began),verdict==AW_IX_TOO_LONG?"too long":
            "no nearer for a second and a half",what,place);
        /* MSQ-ASSISTED-LANE-75: a road point's walk that stops takes, in the assisted lane, dbg tp X Y Z to the point's
         * own numbers (to_teleport): up to 30faf5331 (v0.0.75-dev12) it ended blocked or not reached in that lane too
         * (a point "never a teleport"), so the rest of the road and the rungs after it stayed unchecked in the very
         * pass meant to reach them (the lane's limits, read in its source and reported; no run in play). The honest
         * lane ends by name below, as ever */
        if(falls_back()){
            say("%s: teleport-assisted from here",verb());
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the walk to the point stopped %ld from it, in the way: %s",
                       (long)distance,what);
            to_teleport();return;
        }
        if(floor_off){
            fail("not reached","%ld from it on the level but %ld %s it: another floor",(long)distance,
                 (long)fabs(dz),dz>0?"below":"above");
            return;
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","%ld from it after %ld s of walking",(long)distance,
                                       (long)AW_IX_WALK_SECONDS);
        else{
            char end[512];
            Q_snprintf(end,sizeof(end),"the walk to the point stopped %ld from it, in the way: %s",(long)distance,what);
            if(rv_blocked(p,end,sizeof(end)))return;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: a validated stretch first */
            fail("blocked","%s",end);
        }
        return;
    }
    face_way(p,ix.aim);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    if(landing && (c.flat<=c.reach || (c.near>=0 && c.near<=c.at))){cmd->forwardmove=0;return;}   /* over it, landing */
    if(ix.path)steer(p,ix.aim,distance,cmd);   /* a path run: aside for a person or creature in the way */
}
/* WALK: the forward key held and the view turned to it, judged each frame */
static int magic_nearer(edict_t *p,usercmd_t *cmd);
static void walk_frame(edict_t *p,usercmd_t *cmd){
    float eye[3],distance,short_by=0;int verdict,stand;const char *blocker;char place[256];
    if(cross_now())return;   /* the map border's handoff: CROSS (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) */
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the walk was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene or died during the walk");return;}
    track(p);
    if(ix.spot){spot_frame(p,cmd);return;}   /* a point: there within a route point's reach (spot_frame) */
    if(ix.front==IX_FRONT_WALK){front_frame(p,cmd);return;}   /* to a load door's front first (front_next) */
    if(ix.usable && usable_now(p))return;   /* DBG-USE-WHEN-FOCUS-75: the focus is it: no further */
    if(waiting(p,ix.aim,cmd))return;
    if(going_round(p,ix.aim,cmd))return;
    eye_of(p,eye);
    distance=reach_of(eye);
    blocker=line_blocker(p,&short_by);
    /* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: there when the place is good (aw_interact.h AW_InteractStand: within the
     * reach, the stop on the level, the view's tilt), never by the eye's distance alone: for a low target that was met
     * only standing on it. Too steep: a step back; no place on this level: named. */
    stand=stand_now(p);
    if(stand==AW_IX_STAND_OUT && ix.mg_walk==1 && magic_nearer(p,cmd))return;   /* DBG-INTERACT-FIND-LADDER-75 */
    if(stand==AW_IX_STAND_OUT){no_stand(p);return;}
    if(stand==AW_IX_STAND_BACK){step_back(p,eye,cmd);return;}
    if(ix.backing==1){ix.backing=2;AW_InteractWalkStart(&ix.walk,realtime);}   /* stepped back: judged afresh */
    if(stand==AW_IX_STAND_OK && (!blocker || ix.backing))verdict=AW_IX_ARRIVED;   /* stepped back: the face decides */
    /* outdoors toward a target of the open world (ix.cross) the way can be long: only a stall ends it */
    else verdict=(ix.cross?AW_InteractLongWalkJudge:AW_InteractWalkJudge)(&ix.walk,distance,-1,blocker==NULL,realtime);
    /* stopped against something (a counter, a table) but within the use reach with a clear line: there */
    if(verdict==AW_IX_STALLED && !blocker && distance<=use_reach()-AW_IX_REACH_MARGIN)verdict=AW_IX_ARRIVED;
    if(verdict==AW_IX_ARRIVED){
        char how[96];
        stop_run_key();
        Q_snprintf(how,sizeof(how),"(walked %ld units in %ld s%s)",(long)ix.walked,(long)(realtime-ix.walk_began),
                   ix.backing?", after a step back":"");
        to_face(p,how);
        return;
    }
    if(verdict!=AW_IX_GOING){
        const char *what;
        /* stopped short with something in the line, within the use key's reach: its focus from here decides */
        if(verdict==AW_IX_STALLED &&
           stall_use(p,eye,distance,blocker?blocker:walk_blocker(p,ix.aim),blocker?short_by:0))return;
        if(verdict==AW_IX_STALLED && door_next(p,ix.aim))return;   /* a hinged door in the way */
        what=walk_blocker(p,ix.aim);
        /* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: beside a load door: its front first, once a run */
        if(verdict==AW_IX_STALLED && front_next(p,what))return;
        /* a path run: round it, a wait for a person or creature in the way, round again (stall_next) */
        if(verdict==AW_IX_STALLED && stall_next(p,ix.aim,what))return;
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: walk stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s",verb(),(long)distance,
            ix.label,(long)ix.walked,(long)(realtime-ix.walk_began),verdict==AW_IX_TOO_LONG?"too long":
            "no nearer for a second and a half",what,place);
        /* DBG-INTERACT-FIND-LADDER-75: a target in sight across a gap or behind a rail ends here, not at the face: the
         * walk stalls out of the use reach. His own magic before the teleport and the end (Telekinesis from here, or a
         * Levitate over what is in the way), and its line, as the face's failures have it */
        if(verdict==AW_IX_STALLED && magic_on(p,MG_STALL))return;
        if(falls_back()){
            say("%s: teleport-assisted from here",verb());
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the walk stopped %ld from it, in the way: %s",(long)distance,what);
            to_teleport();return;
        }
        if(ix.use){
            char tried[96];
            Q_snprintf(tried,sizeof(tried),"the walk, which stopped %ld from it",(long)distance);
            unreachable_from(p,eye,tried);
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","%ld from it after %ld s of walking",(long)distance,
                                       (long)AW_IX_WALK_SECONDS);
        else fail("blocked","the straight walk stopped %ld from it, in the way: %s",(long)distance,what);
        return;
    }
    /* the player's own forward key (and Shift for run, +speed), the view turned to it, level */
    cl.viewangles[1]=(float)(Q_atan2(ix.aim[1]-p->v.origin[1],ix.aim[0]-p->v.origin[0])*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
    cmd->forwardmove=cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);cmd->sidemove=0;cmd->upmove=0;
    if(ix.path)steer(p,ix.aim,distance,cmd);   /* a path run: aside for a person or creature in the way */
}
/* TP: dbg tp id runs (the command is in the buffer), its arrival awaited */
/* MSQ-ASSISTED-LANE-75: a point's dbg tp X Y Z (to_teleport): its own run awaited by the count (AW_SceneTpRefused), a
 * refusal named at once, its load ended and settled; then where he landed is judged by the walk's own four checks (the
 * point's height, his body's state, its floor: point_credit, as spot_frame), never by the command alone: dbg tp lands
 * him on the first surface at or below its height, which can be a floor under the road or the water's bottom */
static void point_tp_frame(edict_t *p){
    float local[3],distance,reach,dz;unsigned long runs=0;int refused=AW_SceneTpRefused(&runs),credit,diag;
    aw_pf_credit_t c;char how[224];
    if(runs==ix.tp_runs){   /* not run yet */
        if(realtime>ix.stage_at+IX_TP_WAIT)fail("not reached","dbg tp to its numbers did not run in %ld s",
                                               (long)IX_TP_WAIT);
        return;
    }
    if(refused){fail("not reached","dbg tp to its numbers was refused: no map on this disk holds the point");return;}
    if(AW_SceneStarting() || cls.signon!=SIGNONS){
        if(realtime>ix.stage_at+IX_TP_WAIT)fail("not reached","the teleport did not end in %ld s",(long)IX_TP_WAIT);
        else ix.frames=0;
        return;
    }
    if(!ix.frames++){ix.first_change=realtime;return;}   /* settle from the first quiet frame */
    if(realtime<ix.first_change+IX_SETTLE)return;
    if(!here(local) || !aim_now()){fail("not reached","the teleport ended in %s, not in its scene",sv.name);return;}
    distance=flat_to(p,ix.aim);reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    credit=point_credit(p,ix.aim,1,NULL,IX_SPOT_KEY,place_expect(p,ix.aim,1,IX_SPOT_KEY),distance,reach,&c,&diag);
    /* still landing (in the air, or held by the arrival): judged when he is held, within the teleport's time */
    if(diag==AW_PF_CREDIT_STATE && (c.state==AW_BODY_AIRBORNE || c.state==AW_BODY_TRANSITION) &&
       realtime<ix.stage_at+IX_TP_WAIT)return;
    dz=ix.aim[2]-p->v.origin[2];
    if(AW_PF_COUNTS(credit) && distance<=reach){
        if(credit==AW_PF_CREDIT_WARNING){sanity_line(p,"the point",ix.aim,&c,diag,1);ix.warnings++;}
        Q_snprintf(how,sizeof(how),"(dbg tp to its numbers; %ld from it on the level, within a route point's reach "
                   "%ld, %ld %s it, %s)",(long)distance,(long)c.reach,(long)fabs(dz),dz>0?"below":"above",
                   AW_BodyStateName(c.state));
        finish("reached",how);
        return;
    }
    fail("not reached","dbg tp to its numbers ended %ld from it on the level, %ld %s it: %s",(long)distance,
         (long)fabs(dz),dz>0?"below":"above",AW_PF_COUNTS(credit)?"outside a route point's reach":
         credit_reason(&c,diag,1));
}
static void tp_frame(edict_t *p){
    float local[3];unsigned long runs=0;int busy=AW_TpIdBusy(&runs);
    if(ix.spot){point_tp_frame(p);return;}   /* MSQ-ASSISTED-LANE-75: a point's dbg tp X Y Z */
    if(runs==ix.tp_runs || busy || AW_SceneStarting() || cls.signon!=SIGNONS){   /* not run yet, or not arrived */
        if(realtime>ix.stage_at+IX_TP_WAIT)fail("not reached","the teleport did not end in %ld s",(long)IX_TP_WAIT);
        else ix.frames=0;
        return;
    }
    if(!ix.frames++){ix.first_change=realtime;return;}   /* settle from the first quiet frame */
    if(realtime<ix.first_change+IX_SETTLE)return;
    if(!here(local)){fail("not reached","the teleport ended in %s, not in its scene",sv.name);return;}
    if(ix.being && !being_now(local)){
        if(realtime<ix.first_change+IX_SETTLE+IX_JOIN_WAIT)return;
        fail("missing reference","is not alive in its scene now (dead, disabled or not placed)");return;
    }
    to_face(p,"(dbg tp id's teleport)");
}
/* the aim points the face tried over its box, and the orbit's end, for a failure's words ("" when only the middle) */
static const char *tried_words(void){
    static char text[256];
    text[0]=0;
    if(ix.aim_try)Q_snprintf(text,sizeof(text),"; %d aim points over its box tried",ix.aim_try+1);
    if(ix.npc_tried)Q_snprintf(text,sizeof(text),"; %d heights of its body tried",ix.npc_tried+1);
    if(ix.hinge_try)Q_snprintf(text+strlen(text),(int)(sizeof(text)-strlen(text)),"; its placed point and %d crosshair "
                               "position%s on the door tried",ix.hinge_try,ix.hinge_try==1?"":"s");
    if(ix.orb && ix.orb_why[0])Q_snprintf(text+strlen(text),(int)(sizeof(text)-strlen(text)),"; the orbit: %s",ix.orb_why);
    return text;
}

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, aw_interact.h) ---- */
/* an object the run goes round when the face's focus is not it: interact's, and goto ... auto's, unless noorbit; one
 * the use key's focus can hold here (aw_inventory.c AW_PlacedFocusHolds: not taken, hidden or an actor's own) */
static int orbit_wanted(void){
    unsigned long other=AW_InteractRefOther(ix.reference);
    if(ix.being || ix.kind==AW_TPI_DOOR || ix.noorbit || !(ix.use || ix.how==AW_IX_AUTO) || !ix.reference)return 0;
    return AW_PlacedFocusHolds((unsigned)ix.reference) || (other!=ix.reference && AW_PlacedFocusHolds((unsigned)other));
}
/* the use key's focus now: 1 when it is the object; else WORDS say what it is and what the line to the aim point meets */
static int focus_now(edict_t *p,char *words,int size){
    int focus=AW_SceneFocusKind();const char *name,*blocker;float short_by=0;
    if(focus==AW_FOCUS_THING && is_it(AW_PlacedAimReference())){Q_snprintf(words,size,"it");return 1;}
    name=AW_SceneTargetName();
    if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();
    Q_snprintf(words,size,"%s%s%s%s",focus_word(focus),name && *name?" (":"",name && *name?name:"",name && *name?")":"");
    if((blocker=line_blocker(p,&short_by))!=NULL)
        Q_snprintf(words+strlen(words),size-(int)strlen(words),", the line meets %s %ld short of it",blocker,
                   (long)short_by);
    return 0;
}
/* one try of the orbit, as its line says it (aw_interact.h AW_InteractTryWords): POSITION the crosshair's (-1 while
 * strafing), FOCUS what the focus was */
static void try_say(int position,const char *focus,aw_ix_try_t *t){
    char words[640];
    t->stand=ix.orbit.stands+(ix.orb==ORB_MOVE);   /* while strafing: the stand walked to */
    t->ring=ix.orbit.ring+1;t->step=ix.orb_step;t->radius=ix.orbit.radius[ix.orbit.ring];
    t->crouched=AW_MoveSneaking();t->position=position;t->yaw=cl.viewangles[1];t->pitch=cl.viewangles[0];t->focus=focus;
    AW_InteractTryWords(t,words,sizeof(words));
    say("%s: %s",verb(),words);
}
/* the focus is it here: the face holds the view and uses it (or finds it is not, and the orbit goes on: orbit_on) */
static void orbit_found(int position){
    aw_ix_try_t t;
    try_say(position,"it",&t);
    Q_snprintf(ix.orb_found,sizeof(ix.orb_found),"stand %d of ring %d, %s, %s",t.stand,t.ring,
               t.crouched?"crouched":"standing",position<0?"strafing round it":AW_InteractSweepName(position));
    stage(IX_FACE);
}
/* the orbit ended without the focus: WHY (NULL every stand tried); the face looks once more from here, then fails with
 * its words and these */
static void orbit_done(const char *why){
    int rings=ix.orbit.ring+1;
    ix.orb_end=why;   /* DBG-INTERACT-FIND-LADDER-75: a fixed text ("its time ran out") or NULL, for the ladder's line */
    Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"%d stand%s on %d ring%s, %d crosshair position%s, %s, none with the focus "
               "on it%s%s",ix.orbit.stands,ix.orbit.stands==1?"":"s",rings,rings==1?"":"s",ix.orb_tries,
               ix.orb_tries==1?"":"s",ix.orb_crouched?"standing and crouched":"standing",why?" (":"",why?why:"");
    if(why)Q_snprintf(ix.orb_why+strlen(ix.orb_why),(int)(sizeof(ix.orb_why)-strlen(ix.orb_why)),")");
    ix.orb=ORB_DONE;ix.orb_found[0]=0;
    VectorCopy(ix.orb_mid,ix.aim);
    stage(IX_FACE);
}
/* the next stand to strafe to: on this ring, else the next ring (from where he stands), else the orbit is done */
static void orbit_next(edict_t *p){
    float from[2];
    while(!AW_InteractOrbitNext(&ix.orbit,&ix.orb_step)){
        from[0]=p->v.origin[0];from[1]=p->v.origin[1];
        if(!AW_InteractOrbitNextRing(&ix.orbit,from)){orbit_done(NULL);return;}
        ix.orb_theta=0;
        say("%s: orbit ring %d of %d, %ld from its middle",verb(),ix.orbit.ring+1,ix.orbit.rings,
            (long)ix.orbit.radius[ix.orbit.ring]);
    }
    ix.orb=ORB_MOVE;ix.frames=0;ix.orb_quiet=0;
    AW_InteractWalkStart(&ix.walk,realtime);
}
/* the crosshair position ix.orb_k from the eye now (aw_interact.h AW_InteractSweepPoint), held a few frames */
static void sweep_aim(edict_t *p){
    float eye[3];
    eye_of(p,eye);
    if(!AW_InteractSweepPoint(ix.orb_lo,ix.orb_hi,eye,ix.orb_k,ix.aim))VectorCopy(ix.orb_mid,ix.aim);
    ix.frames=0;ix.orb_at=realtime;
}
static void sweep_start(edict_t *p){ix.orb=ORB_SWEEP;ix.orb_k=0;sweep_aim(p);}
/* the sneak key for the stance WANT (1 crouched), then AFTER (ORB_SWEEP the positions again, ORB_MOVE the next stand) */
static void stance(int want,int after){
    ix.orb=ORB_STANCE;ix.orb_want=want;ix.orb_after=after;ix.orb_at=realtime;ix.orb_settled=0;
    if(AW_MoveSneaking()!=want && !ix.orb_stuck)sneak_key(want);
}
static void stance_frame(edict_t *p){
    if(AW_MoveSneaking()==ix.orb_want || ix.orb_stuck){
        if(!ix.orb_settled)ix.orb_settled=realtime;
        if(realtime<ix.orb_settled+IX_STANCE_EASE)return;   /* the drawn eye eases down or up */
    }else if(realtime<ix.orb_at+IX_STANCE_WAIT)return;
    else{
        ix.orb_stuck=1;
        say("%s: orbit: the sneak key did not change the stance in %.1f s (sneaking now: %s); the orbit goes on as it "
            "stands",verb(),IX_STANCE_WAIT,AW_MoveSneaking()?"yes":"no");
    }
    if(ix.orb_after==ORB_SWEEP){ix.orb_crouched|=AW_MoveSneaking();sweep_start(p);}
    else orbit_next(p);
}
/* the next crosshair position; after the last: crouched where it lies lower than the standing eye, then up again for
 * the strafe to the next stand */
static void sweep_next(edict_t *p){
    float eye_z=p->v.origin[2]+p->v.view_ofs[2];
    if(++ix.orb_k<AW_IX_SWEEP){sweep_aim(p);return;}
    if(!ix.orb_stuck && !AW_MoveSneaking() && AW_InteractCrouchHelps(ix.orb_mid[2],eye_z)){stance(1,ORB_SWEEP);return;}
    if(!ix.orb_stuck && AW_MoveSneaking()){stance(0,ORB_MOVE);return;}
    orbit_next(p);
}
static void sweep_frame(edict_t *p){
    char focus[384];aw_ix_try_t t;
    set_view(p,0);
    if(++ix.frames<IX_FACE_FRAMES || realtime<ix.orb_at+IX_FACE_SECONDS)return;
    ix.orb_tries++;
    if(focus_now(p,focus,sizeof(focus))){orbit_found(ix.orb_k);return;}
    try_say(ix.orb_k,focus,&t);
    sweep_next(p);
}
/* "where the ring starts" or "30 degrees to the left of where the ring starts" */
static void round_words(int step,char *out,int size){
    if(!step)Q_snprintf(out,size,"where the ring starts");
    else Q_snprintf(out,size,"%d degrees to the %s of where the ring starts",(step<0?-step:step)*AW_IX_ORBIT_STEP,
                    step<0?"left":"right");
}
/* ORBIT: the strafe to the stand (the view held on its middle, the focus read on the way), the positions there, the
 * stance; it ends when the focus is it (the face uses it), every stand was tried, or AW_IX_ORBIT_SECONDS passed */
static void orbit_frame(edict_t *p,usercmd_t *cmd){
    float pos[2],facing[2],fwd=0,side=0,left,remaining,speed,to[3];int verdict;char focus[384],place[256],round[64];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the orbit was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene during the orbit");return;}
    pos[0]=p->v.origin[0];pos[1]=p->v.origin[1];
    ix.orb_theta+=AW_InteractTurned(ix.orb_mid,ix.orb_last,pos);ix.orb_last[0]=pos[0];ix.orb_last[1]=pos[1];
    if(realtime>ix.orb_began+AW_IX_ORBIT_SECONDS){orbit_done("its time ran out");return;}
    if(ix.orb==ORB_STANCE){stance_frame(p);return;}
    if(ix.orb==ORB_SWEEP){sweep_frame(p);return;}
    left=(float)(ix.orb_step*AW_IX_ORBIT_STEP)-ix.orb_theta;
    facing[0]=ix.orb_mid[0]-pos[0];facing[1]=ix.orb_mid[1]-pos[1];
    remaining=AW_InteractOrbitKeys(ix.orb_mid,ix.orbit.radius[ix.orbit.ring],pos,facing,left,&fwd,&side);
    verdict=AW_InteractWalkJudge(&ix.walk,remaining,AW_IX_ORBIT_REACHED,1,realtime);
    if(verdict!=AW_IX_GOING){
        AW_InteractOrbitMoved(&ix.orbit,verdict==AW_IX_ARRIVED);
        round_words(ix.orb_step,round,sizeof(round));
        place_words(p,place,sizeof(place));
        if(verdict==AW_IX_ARRIVED){
            say("%s: orbit stand %d of ring %d (%s, %ld from its middle) reached, at %s",verb(),ix.orbit.stands,
                ix.orbit.ring+1,round,(long)ix.orbit.radius[ix.orbit.ring],place);
            sweep_start(p);return;
        }
        AW_InteractOrbitStandAt(&ix.orbit,ix.orb_step,to);to[2]=p->v.origin[2];
        say("%s: orbit: the strafe to the stand %s of ring %d stopped %ld short of it after %ld s: %s, in the way: %s; that "
            "way round is given up; at %s",verb(),round,ix.orbit.ring+1,(long)remaining,(long)(realtime-ix.walk.started),
            verdict==AW_IX_TOO_LONG?"too long":"no nearer for a second and a half",walk_blocker(p,to),place);
        orbit_next(p);return;
    }
    /* the view held on its middle; the focus as it goes round: on it, the face holds the view there and uses it */
    VectorCopy(ix.orb_mid,ix.aim);set_view(p,0);
    if(++ix.frames>=IX_FACE_FRAMES && realtime>=ix.orb_quiet && focus_now(p,focus,sizeof(focus))){
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;orbit_found(-1);return;
    }
    /* the player's own forward and strafe keys */
    speed=walk_speed();
    cmd->forwardmove=fwd*speed;cmd->sidemove=side*speed;cmd->upmove=0;
}
/* the orbit begins where the face stands (FOCUS, NAME: its focus there): the rings in the use band on this level, the
 * first side by the focus from its two first stands (or the line from their eyes to its middle), standing first.
 * 0 when it cannot (ix.orb_why says why) */
static int orbit_begin(edict_t *p,int focus,const char *name){
    float eye[3],e[3],stand[3],angles[3],least,most,half,flat,x,y,nearest,shorts[2],radius[AW_IX_ORBIT_RINGS],from[2],
          d[3];
    int s,rings,side;unsigned r;trace_t t;char rings_words[64];
    ix.orb=ORB_DONE;ix.orb_found[0]=0;ix.orb_tries=0;ix.orb_crouched=0;ix.orb_stuck=0;ix.sneak_was=AW_MoveSneakOn();
    if(ix.measured){
        VectorCopy(ix.box_centre,ix.orb_mid);VectorCopy(ix.lo,ix.orb_lo);VectorCopy(ix.hi,ix.orb_hi);
        ix.aim_try=AW_IX_AIM_TRIES-1;
    }else{VectorCopy(ix.aim,ix.orb_mid);VectorCopy(ix.aim,ix.orb_lo);VectorCopy(ix.aim,ix.orb_hi);}
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];          /* the standing eye */
    x=ix.orb_mid[0]-p->v.origin[0];y=ix.orb_mid[1]-p->v.origin[1];flat=(float)sqrt(x*x+y*y);
    half=ix.measured?ix.box_half:0;
    nearest=(p->v.maxs[0]>8?p->v.maxs[0]:16)+half+2;               /* the player's box beside its box */
    if(!AW_InteractStandBand(half,ix.orb_mid[2]-eye[2],use_reach(),stop_distance(),&least,&most)){
        Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"it could not begin: no place on this level is within its use reach");
        return 0;
    }
    if(!(rings=AW_InteractOrbitRings(flat,least,most,nearest,radius))){
        Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"it could not begin: on this level its use reach ends %ld from its middle, "
                   "nearer than the player's box beside it allows (%ld)",(long)most,(long)nearest);
        return 0;
    }
    from[0]=p->v.origin[0];from[1]=p->v.origin[1];
    AW_InteractOrbitStart(&ix.orbit,ix.orb_mid,from,radius,rings,1);
    for(s=0;s<2;s++){
        AW_InteractOrbitStandAt(&ix.orbit,s?-1:1,stand);stand[2]=p->v.origin[2];
        VectorCopy(stand,e);e[2]+=p->v.view_ofs[2];
        angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(e,ix.orb_mid,&angles[1],&angles[0]);
        if(AW_SceneFocusFrom(stand,angles,&r,NULL)==AW_FOCUS_THING && is_it(r)){shorts[s]=0;continue;}
        t=SV_Move(e,vec3_origin,vec3_origin,ix.orb_mid,MOVE_NOMONSTERS,p);
        VectorSubtract(ix.orb_mid,e,d);
        shorts[s]=(1-t.fraction)*(float)sqrt(DotProduct(d,d))-half;
        if(shorts[s]<.5f)shorts[s]=.5f;
    }
    side=AW_InteractOrbitFirstSide(shorts[0],shorts[1]);
    AW_InteractOrbitStart(&ix.orbit,ix.orb_mid,from,radius,rings,side);
    Q_snprintf(rings_words,sizeof(rings_words),"%ld",(long)radius[0]);
    for(s=1;s<rings;s++)Q_snprintf(rings_words+strlen(rings_words),(int)(sizeof(rings_words)-strlen(rings_words)),
                                   ", %ld",(long)radius[s]);
    ix.orb_began=realtime;ix.orb_theta=0;ix.orb_last[0]=from[0];ix.orb_last[1]=from[1];
    say("%s: orbit: the focus where the face stands is %s%s%s%s, not it; round it on %d ring%s (%s from its middle; its "
        "use reach on this level %ld to %ld), a stand every %d degrees, the %s first (from its first stand there the "
        "focus is %s), the crosshair on %d positions at each, standing%s",verb(),focus_word(focus),
        name && *name?" (":"",name && *name?name:"",name && *name?")":"",rings,rings==1?"":"s",rings_words,(long)least,
        (long)most,AW_IX_ORBIT_STEP,side>0?"right":"left",shorts[side>0?0:1]<=0?"it":"not it",AW_IX_SWEEP,
        AW_InteractCrouchHelps(ix.orb_mid[2],eye[2])?" and crouched (it lies lower than the eye)":"");
    stage(IX_ORBIT);
    if(AW_MoveSneaking())stance(0,ORB_MOVE);else orbit_next(p);
    return 1;
}
/* after the face's aim points: 1 when the orbit runs (begun now, or on after a position where the face found the focus
 * was not it after all), 0 when it is not for this run, could not begin, or is done */
static int orbit_on(edict_t *p,int focus,const char *name){
    if(ix.orb==ORB_DONE || !orbit_wanted())return 0;
    if(ix.orb==ORB_NONE)return orbit_begin(p,focus,name);
    say("%s: orbit: the focus did not hold there (it is %s); on round it",verb(),focus_word(focus));
    ix.orb_found[0]=0;
    stage(IX_ORBIT);
    if(ix.orb==ORB_SWEEP){sweep_next(p);return 1;}
    ix.orb=ORB_MOVE;ix.frames=0;ix.orb_quiet=realtime+IX_ORBIT_QUIET;AW_InteractWalkStart(&ix.walk,realtime);
    return 1;
}
/* goto's end at the face: faced, MORE after the distance */
static void faced(float distance,const char *more){
    char detail[512];
    if(ix.disposition>=0)Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld), disposition %d%s",
                                    (long)distance,(long)use_reach(),ix.disposition,more);
    else Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld)%s",(long)distance,(long)use_reach(),
                    more);
    finish("reached",detail);
}
/* OPENING-PLAYED-FROM-RESTART-75: the target is a hinged door: its row in the hinged doors' table, by either form of
 * its reference (aw_hinged_door.c AW_HingedDoorRow; a load door has none) */
static int hinged_target(void){
    unsigned long other=AW_InteractRefOther(ix.reference);
    if(ix.kind!=AW_TPI_DOOR || !ix.reference)return 0;
    return AW_HingedDoorRow((unsigned)ix.reference)>=0 || (other!=ix.reference && AW_HingedDoorRow((unsigned)other)>=0);
}
/* the words of the crosshair position on a hinged door the focus was found at (hinged_target) */
static const char *hinge_words(void){
    static char text[64];
    Q_snprintf(text,sizeof(text),"position %d of %d",ix.hinge_try,AW_IX_WAYDOOR_AIMS);
    return text;
}
/* a person's height looked at now (dbg npcaim): "0.83 of its height" */
static const char *height_words(void){
    static char text[32];
    Q_snprintf(text,sizeof(text),"%.2f of its height",(double)AW_AimPointShare(ix.npc_at));
    return text;
}
/* the frame's focus (aw_scene.c focus_kind, from this view) against the target: -1 the target has it; else the focus's
 * kind (AW_FOCUS_*), *NAME its name ("" none), *OPENING the opening's own object's reference (0 none). The face reads
 * it, and the use key's send check reads it again at the instant the key's command runs (use_gate) */
static int focus_on_target(edict_t *p,const char **name_out,unsigned *opening_out){
    int focus;const char *name;edict_t *actor;unsigned aimed,opening;
    /* moved here from face_frame unchanged (DBG-INTERACT-FIND-LADDER-75), so the send check reads the same */
    focus=AW_SceneFocusKind();
    name=AW_SceneTargetName();
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: a placed row's name too (a sign board's), AW_SceneTargetName names none */
    if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();
    /* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: the opening's own object first, as the use key asks it first (cl_input.c
     * IN_AWUseDown: aw_opening.c AW_OpeningUse before the scene's focus): the courtyard barrel's ring is taken there,
     * and the scene's focus never holds the barrel */
    opening=AW_OpeningFocusReference(NULL);
    if(opening){
        focus=is_it(opening)?-1:AW_FOCUS_THING;   /* the use key takes it, whatever the scene's focus is */
        name="the opening's own object";
    }else if(ix.being){
        actor=focus==AW_FOCUS_ACTOR?AW_ActivateActor(p,cl.viewangles):NULL;
        if(actor && ix.edict>0 && actor==EDICT_NUM(ix.edict))focus=-1;   /* the target has it */
    }else if(ix.kind==AW_TPI_DOOR){
        /* that door, by the reference the focus holds (a load door's link, a hinged door's row) */
        aimed=0;
        if(focus==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&aimed,NULL,NULL,0);
        else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);
        if(aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference)))focus=-1;
    }else if(focus==AW_FOCUS_THING){
        aimed=AW_PlacedAimReference();
        if(aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference)))focus=-1;
    }
    *name_out=name;*opening_out=opening;   /* NAME may be NULL, as before */
    return focus;
}
/* DBG-INTERACT-FIND-LADDER-75: the view's tilt from EYE to the aim point, positive down, not held to the view's range
 * (AW_InteractView holds it there, so it cannot tell a tilt past it) */
static float tilt_to_aim(const float *eye){
    float x=ix.aim[0]-eye[0],y=ix.aim[1]-eye[1];
    return -(float)(Q_atan2(ix.aim[2]-eye[2],(float)sqrt(x*x+y*y))*180/M_PI);
}
/* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h "the find ladder"): where the target is from the eye, once a run, when the
 * face first reads the focus: above or below by how much, from the eye against the use reach, in view or not. The
 * maintainer asked for it on 2026-12-21: a run that failed said the focus was another thing, never that its aim point
 * was 60 above the eye */
static void height_line(edict_t *p,const float *eye,float distance){
    float short_by=0;const char *blocker=line_blocker(p,&short_by);char words[384],place[256];
    ix.height_said=1;
    AW_InteractHeightWords(ix.aim[2]-eye[2],distance,use_reach(),AW_InteractTiltOk(tilt_to_aim(eye)),blocker,short_by,
                           words,sizeof(words));
    place_words(p,place,sizeof(place));
    say("%s: at %s: %s; at %s",verb(),ix.label,words,place);
    /* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: an effect that makes the reach is named, so a use from far is never
     * read as one by the hand alone */
    if(use_reach()>own_reach())
        say("%s: the player's Telekinesis is running: the use reach %ld is his own %ld and %ld through it",verb(),
            (long)use_reach(),(long)own_reach(),(long)(use_reach()-own_reach()));
}
/* DBG-INTERACT-FIND-LADDER-75: the run's end when no way it has gives the use key's focus on the target: one line with
 * the target, its height from the eye, every way of the ladder tried and the place, just before the done line (whose
 * outcome words, out of reach, blocked or refused, stay as tools/quest_ladder.py reads them). Never a pass */
static void unreachable(edict_t *p,const float *eye,float distance){
    aw_ix_ladder_t l;float short_by=0;const char *blocker=line_blocker(p,&short_by),*why=NULL;
    char height[384],tried[AW_IX_LADDER_SIZE],place[256];
    static const char begin[]="it could not begin: ";
    memset(&l,0,sizeof(l));
    l.measured=ix.measured && !ix.being;l.aims=l.measured?ix.aim_try+1:1;l.hinges=ix.hinge_try;
    l.being=ix.being?ix.aimed.kind:0;l.heights=ix.npc_tried+1;l.heights_off=!ix.npc_heights;   /* dbg npcaim */
    l.tilt_past=!AW_InteractTiltOk(tilt_to_aim(eye));l.backed=ix.backed;l.stall=ix.stall_asked;
    if(ix.being)l.orbit=AW_IX_LADDER_ORBIT_BEING;
    else if(ix.kind==AW_TPI_DOOR)l.orbit=AW_IX_LADDER_ORBIT_DOOR;
    else if(ix.noorbit)l.orbit=AW_IX_LADDER_ORBIT_NOORBIT;
    else if(!orbit_wanted())l.orbit=AW_IX_LADDER_ORBIT_HELD;
    else if(!strncmp(ix.orb_why,begin,sizeof(begin)-1)){   /* orbit_begin's own words */
        l.orbit=AW_IX_LADDER_ORBIT_BEGIN;why=ix.orb_why+sizeof(begin)-1;
    }else{
        l.orbit=AW_IX_LADDER_ORBIT_RAN;l.rings=ix.orbit.ring+1;l.stands=ix.orbit.stands;l.positions=ix.orb_tries;
        l.crouched=ix.orb_crouched;why=ix.orb_end;
    }
    l.orbit_why=why;
    /* the jump rung: what the jumps did, or the verdict that held them (jump_on sets it just before this line) */
    l.jumps=ix.jumps;l.jump_why=ix.jump_why;l.headroom=ix.jump_room;l.rise=ix.jump_rise;l.fatigue_before=ix.jump_f0;
    l.fatigue_after=ix.jump_f1;l.fatigue_max=ix.jump_fmax;
    l.side_why=ix.side_why;l.side_right=ix.side_right;l.side_left=ix.side_left;l.side_positions=ix.side_tries;
    l.magic=AW_OwnMagicPolicyWord(ix.magic.policy);l.magics=ix.mg_state;
    AW_InteractHeightWords(ix.aim[2]-eye[2],distance,use_reach(),AW_InteractTiltOk(tilt_to_aim(eye)),blocker,short_by,
                           height,sizeof(height));
    AW_InteractLadderWords(&l,tried,sizeof(tried));
    place_words(p,place,sizeof(place));
    say("%s: UNREACHABLE: %s (%s, reference %lu): %s; tried: %s; at %s; never a pass",verb(),ix.label,
        kind_word(ix.kind),ix.reference,height,tried,place);
}
/* the same line for a target no place on his level reaches (no_stand): the face never looked, so none of its ways is
 * named as tried */
static void unreachable_from(edict_t *p,const float *eye,const char *tried){
    float short_by=0;const char *blocker=line_blocker(p,&short_by);char height[384],magic[256],place[256];
    AW_InteractHeightWords(ix.aim[2]-eye[2],reach_of(eye),use_reach(),AW_InteractTiltOk(tilt_to_aim(eye)),blocker,
                           short_by,height,sizeof(height));
    AW_InteractMagicWords(AW_OwnMagicPolicyWord(ix.magic.policy),ix.mg_state,magic,sizeof(magic));
    place_words(p,place,sizeof(place));
    say("%s: UNREACHABLE: %s (%s, reference %lu): %s; tried: %s%s; at %s; never a pass",verb(),ix.label,
        kind_word(ix.kind),ix.reference,height,tried,magic,place);
}
/* DBG-INTERACT-FIND-LADDER-75, the send check (aw_interact.h "the send"): cl_input.c IN_AWUseDown asks this first, once,
 * when the use key's command the face put in the command buffer runs: the run's scene, the game's keys and the focus
 * read again. 0 drops the key (used_frame then ends the run "refused", saying why); 1 lets it go on. The outside
 * review's case (passed on by the maintainer, 2026-12-21): a use queued in the Debug Gym must never be sent into the
 * world the player returns to when the visit ends first; and a person who steps in front between the face's look and
 * the key would be talked to in the target's place */
static int use_gate(void){
    edict_t *p=player();const char *name=NULL;unsigned opening=0;int focus=AW_FOCUS_NONE,verdict,same;
    aw_use_gate=NULL;   /* once: the key's own press */
    if(!ix.send_armed || ix.stage!=IX_USED)return 1;
    ix.send_armed=0;
    same=p && !strcmp(sv.name,ix.scene);
    if(same)focus=focus_on_target(p,&name,&opening);
    verdict=AW_InteractSendVerdict(same,game_has_keys(),same && focus<0);
    if(verdict==AW_IX_SEND_OK)return 1;
    ix.send_refused=verdict;
    if(!name)name="";
    if(!same)Q_snprintf(ix.send_focus,sizeof(ix.send_focus),"in another scene (%s)",sv.name);
    else Q_snprintf(ix.send_focus,sizeof(ix.send_focus),"%s%s%s%s",focus<0?"it":focus_word(focus),name[0]?" (":"",name,
                    name[0]?")":"");
    return 0;
}
/* DBG-INTERACT-FIND-LADDER-75: the gym's box locked or with its trap set is not pressed: a use would spring the trap or
 * be refused by the lock, and neither is the opening the run is sent for. Found it is: the proof says READY. 1: ended */
static int gym_shut(void){
    aw_gym_box_now_t g;char lock[24];
    if(!AW_GymBoxNow(&g)){fail("interrupted","had its gym visit end before the use");return 1;}
    if(g.lock<=0 && !g.armed)return 0;
    lock[0]=0;if(g.lock>0)Q_snprintf(lock,sizeof(lock),"locked (level %d)",g.lock);
    fail("refused","is %s%s%s: the use key was not sent (dbg gym box 0 none opens it)",lock,
         g.lock>0 && g.armed?" and ":"",g.armed?"trapped":"");
    return 1;
}
static int side_on(edict_t *p,const float *eye,float distance);
static int jump_on(edict_t *p,const float *eye);
/* FACE: the view on the aim point; then goto ends, interact uses it */
static void face_frame(edict_t *p){
    float eye[3],placed[3],short_by=0,distance;int focus,orbit;const char *blocker,*name;unsigned opening;
    char more[384];
    if(cls.signon!=SIGNONS || strcmp(sv.name,ix.scene)){fail("interrupted","the scene changed while facing it");return;}
    if(!aim_now()){fail("missing reference","left the scene or died");return;}
    set_view(p,0);
    if(++ix.frames<IX_FACE_FRAMES || realtime<ix.stage_at+IX_FACE_SECONDS)return;
    eye_of(p,eye);distance=reach_of(eye);
    /* goto ends here; goto ... auto on an object the focus can hold first finds the focus on it, as interact does
     * (the orbit, DBG-INTERACT-PLACE-POINT-CROUCH-74) */
    orbit=orbit_wanted();
    if(!ix.use && !orbit){faced(distance,"");return;}
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys for the use");
        return;
    }
    if(!ix.height_said)height_line(p,eye,distance);   /* DBG-INTERACT-FIND-LADDER-75: once a run */
    /* the frame's focus (aw_scene.c focus_kind, from this view) must be the target */
    focus=focus_on_target(p,&name,&opening);
    if(focus>=0){
        /* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the crosshair moved over what shows of it, as a player does (an object's
         * measured box, aw_interact.h AW_InteractAimTry), before the focus is called another's */
        if(!ix.being && ix.measured && ix.aim_try+1<AW_IX_AIM_TRIES &&
           AW_InteractAimTry(ix.lo,ix.hi,eye,ix.aim_try+1,ix.aim)){
            ix.aim_try++;stage(IX_FACE);return;
        }
        /* OPENING-PLAYED-FROM-RESTART-75: a hinged door with no box of its own, aimed at its hinge's foot: the
         * crosshair positions a door in the way is tried at, from a level view toward that point (aw_interact.h
         * AW_InteractHingedTries, AW_InteractHingedAim), the use only once the frame's focus is that door */
        if(!ix.being && ix.hinge_try<AW_InteractHingedTries(ix.kind==AW_TPI_DOOR,ix.measured,hinged_target()) &&
           here(placed) && AW_InteractHingedAim(ix.hinge_try,eye,placed,ix.aim)){
            ix.hinge_try++;stage(IX_FACE);return;
        }
        if(ix.hinge_try && !ix.measured)here(ix.aim);   /* every position tried: the line judged to its placed point */
        /* DBG-INTERACT-FIND-LADDER-75, dbg npcaim (aw_aimpoint.h "the other heights"): a counter or another person before
         * his chest leaves his head in sight, and a player looks up at it; then the rest of the ladder from the one aim
         * point again */
        if(ix.being && ix.npc_heights && ix.npc_tried+1<AW_AIMPOINT_HEIGHTS &&
           AW_AimPointHeight(&ix.aimed,ix.npc_tried+1,ix.aim)){
            ix.npc_at=++ix.npc_tried;stage(IX_FACE);return;
        }
        if(ix.npc_at && !ix.side_found){ix.npc_at=0;VectorCopy(ix.aimed.point,ix.aim);distance=reach_of(eye);}
        /* DBG-INTERACT-PLACE-POINT-CROUCH-74: round it, the crosshair over it, crouched where it lies low (the orbit) */
        if(orbit && orbit_on(p,focus,name))return;
        if(!ix.use){
            Q_snprintf(more,sizeof(more),"; the use key's focus is %s, not it%s",focus_word(focus),tried_words());
            faced(distance,more);return;
        }
        /* DBG-INTERACT-FIND-LADDER-75: a person or a door, which the orbit above never goes round: the half round */
        if(side_on(p,eye,distance))return;
        /* DBG-INTERACT-FIND-LADDER-75: the player's own jump, last of his keys, for a target above (the word jump) */
        if(jump_on(p,eye))return;
        /* ... and what the script allows of his own magic, last (aw_interact.h "the player's own magic") */
        if(magic_on(p,MG_FACE))return;
        unreachable(p,eye,distance);   /* DBG-INTERACT-FIND-LADDER-75: every way tried, before the done line */
        if(distance>use_reach())fail("out of reach","is %ld from the eye, the use reach %ld; the focus is %s%s",
                                     (long)distance,(long)use_reach(),focus_word(focus),tried_words());
        else if((blocker=line_blocker(p,&short_by))!=NULL)
            fail("blocked","the line from the eye meets %s %ld short of it; the focus is %s%s",blocker,(long)short_by,
                 focus_word(focus),tried_words());
        else fail("refused","the use key's focus is %s%s%s%s, not it (%ld from the eye%s)",focus_word(focus),
                  name && *name?" (":"",name && *name?name:"",name && *name?")":"",(long)distance,tried_words());
        return;
    }
    if(!ix.use){
        Q_snprintf(more,sizeof(more),"; the use key's focus is it%s%s",ix.orb_found[0]?", found by the orbit at ":"",
                   ix.orb_found);
        faced(distance,more);return;
    }
    ix.proof=AW_IX_PROOF_READY;   /* DBG-INTERACT-FIND-LADDER-75, the proof: no more than ready until the key went out */
    Q_snprintf(ix.proof_why,sizeof(ix.proof_why),"its focus was the target, and the run ended before the key went out");
    /* round 4 (the review of 0bb5cda68e): a door's use is a way out (a load door moves him into another scene, a hinged
     * one opens the way on): asked first, as the walk is, before its key; refused, the run ended failed, or it holds for
     * a recovery still pending (fb_defer: chosen afresh after it). The other uses where he stands go on (aw_interact.h) */
    if(ix.kind==AW_TPI_DOOR && !fb_sets_out("the door's use"))return;
    if(ix.kind==AW_TPI_DOOR)ix.locked=AW_DoorFocus((unsigned)ix.reference,&ix.lock_level)&1;
    if(ix.gym && gym_shut())return;
    /* what the game looks like before the use, then the activate key's own command, pressed and released */
    look(&ix.before);
    say("%s: use on %s: the focus is it (%s), %ld from the eye%s%s; the use key's command",verb(),ix.label,
        opening?"the opening's own object, which the use key asks first":ix.being?"a person or creature":
        focus_word(AW_SceneFocusKind()),(long)distance,
        ix.jump_found?", found in the air by ":ix.side_found?", found on the half round, ":ix.orb_found[0]?
        ", found by the orbit at ":ix.npc_at?", looked at ":ix.aim_try?", aimed at its ":ix.hinge_try?
        ", the crosshair on the door at ":"",
        ix.jump_found?ix.jump_said:ix.side_found?ix.side_said:ix.orb_found[0]?ix.orb_found:ix.npc_at?height_words():
        ix.aim_try?AW_InteractAimTryName(ix.aim_try):ix.hinge_try?hinge_words():"");
    /* DBG-INTERACT-FIND-LADDER-75, the send check (use_gate): the key's command runs at the next frame's start, so the
     * key's own handler reads the scene, the keys and the focus again there before it takes anything */
    ix.send_armed=1;ix.send_refused=0;ix.send_focus[0]=0;aw_use_gate=use_gate;
    press_use();
    ix.bits=0;ix.first_change=0;ix.used_frame=host_framecount;ix.loaded=0;ix.leaf_at=0;ix.leaf_backed=0;
    ix.notice[0]=0;ix.effects[0]=0;ix.fx_told=0;
    stage(IX_USED);
    ix.watched=0;ix.watch_last=realtime;
}
/* the use key's focus in WORDS; 1 when it is the target (focus_on_target, the face's reading) */
static int target_focus(edict_t *p,char *words,int size){
    const char *name;unsigned opening;int focus=focus_on_target(p,&name,&opening);
    if(focus<0){Q_snprintf(words,size,"it");return 1;}
    Q_snprintf(words,size,"%s%s%s%s",focus_word(focus),name && *name?" (":"",name && *name?name:"",name && *name?")":"");
    return 0;
}
/* ---- the half round of a person or a door (DBG-INTERACT-FIND-LADDER-75, aw_interact.h "the half round"): the
 * maintainer's list of 2026-12-21 names it (a strafe, a pivot), the outside review the cases: a person behind another, a
 * door's handle behind a guard. The orbit goes round objects only (orbit_wanted), so such a target was refused from the
 * one spot the face stood at; a player steps to one side and the other and looks back at it. The orbit's own strafe
 * (AW_InteractOrbitKeys) on one ring, the player's keys only ---- */
/* the middle the half round goes round: a being's aim point (it may walk), a door's box, else its placed point */
static void side_middle(float *c){
    if(!ix.being && ix.measured){c[0]=ix.box_centre[0];c[1]=ix.box_centre[1];}
    else{c[0]=ix.aim[0];c[1]=ix.aim[1];}
}
/* the crosshair positions at a stand: a creature's one aim point, a person's heights (dbg npcaim); over a door's box as the face moves it, or, a hinged door
 * with no box of its own, its placed point and the positions on it */
static int side_positions(void){
    if(ix.being)return ix.npc_heights && ix.aimed.kind==AW_AIMPOINT_PERSON?AW_AIMPOINT_HEIGHTS:1;
    return ix.measured?AW_IX_AIM_TRIES:1+AW_InteractHingedTries(1,0,hinged_target());
}
/* the crosshair on position POS from here (0 the aim point of the strafe) */
static void side_aim(edict_t *p,int pos){
    float eye[3],placed[3];
    ix.aim_try=ix.hinge_try=0;ix.side_pos=pos;ix.frames=0;ix.side_at=realtime;
    ix.npc_at=ix.being?pos:0;      /* dbg npcaim: his height POS */
    if(ix.being)return;            /* its aim point is read every frame (aim_now) */
    eye_of(p,eye);
    if(ix.measured){
        if(!pos)box_aim();
        else if(AW_InteractAimTry(ix.lo,ix.hi,eye,pos,ix.aim))ix.aim_try=pos;
    }else if(here(placed)){
        VectorCopy(placed,ix.aim);
        if(pos && AW_InteractHingedAim(pos-1,eye,placed,ix.aim))ix.hinge_try=pos;
    }
}
/* how far round he stands: "at 60 degrees to the left of where the face stood" */
static void side_where(char *out,int size){
    float turn=ix.side_theta<0?-ix.side_theta:ix.side_theta;
    Q_snprintf(out,size,"%ld degrees to the %s of where the face stood",(long)(turn+.5f),ix.side_theta<0?"left":"right");
}
/* the focus is it here: the face holds the view, settles and uses it, or finds that it is not and the round goes on
 * (side_on): the strafe has not stopped yet when the focus is read on the way */
static void side_find(void){
    char where[80];
    side_where(where,sizeof(where));
    Q_snprintf(ix.side_said,sizeof(ix.side_said),"%s%s%s%s",ix.side_rest?"":"on the way, ",where,ix.npc_at?", at ":"",
               ix.npc_at?height_words():"");
    say("%s: half round: the focus is it, %s",verb(),ix.side_said);
    ix.side_found=1;
    stage(IX_FACE);
}
/* every stand made, or WHY not: the face looks once more from here, then the next way of the ladder */
static void side_done(edict_t *p,const char *why){
    say("%s: half round: %d stand%s to the right and %d to the left, %d crosshair position%s, the focus never it%s%s%s",
        verb(),ix.side_right,ix.side_right==1?"":"s",ix.side_left,ix.side_tries,ix.side_tries==1?"":"s",why?" (":"",
        why?why:"",why?")":"");
    ix.sides=SIDES_DONE;ix.side_found=0;
    side_aim(p,0);
    ix.aim_try=ix.side_aims;ix.hinge_try=ix.side_hinges;   /* the face's tries were made: its words count them */
    stage(IX_FACE);
}
/* on to step K: the strafe there, the crosshair on the aim point again */
static void side_go(edict_t *p,int k){
    ix.side_k=k;ix.side_rest=0;
    side_aim(p,0);
    AW_InteractWalkStart(&ix.walk,realtime);
}
/* after the face's own ways (and the orbit, which serves the others): 1 when the half round runs (begun now, or on after
 * a place where the face found the focus was not it after all), 0 when it is not for this run (ix.side_why, the
 * ladder's words) or is done */
static int side_on(edict_t *p,const float *eye,float distance){
    float middle[2],x,y,flat;char place[256];
    if(ix.sides==SIDES_DONE)return 0;
    if(ix.sides==SIDES_ON){
        say("%s: half round: the focus did not hold there; on round it",verb());
        ix.side_found=0;ix.side_quiet=realtime+IX_ORBIT_QUIET;
        if(ix.side_rest && ix.side_pos+1<side_positions())side_aim(p,ix.side_pos+1);
        else side_go(p,ix.side_rest?AW_InteractSideNext(ix.side_k,0):ix.side_k);
        stage(IX_SIDE);
        return 1;
    }
    side_middle(middle);x=middle[0]-eye[0];y=middle[1]-eye[1];flat=(float)sqrt(x*x+y*y);
    ix.side_why=AW_InteractSideVerdict(ix.being || ix.kind==AW_TPI_DOOR,ix.noorbit,distance,use_reach(),flat);
    if(ix.side_why!=AW_IX_SIDE_RUN)return 0;
    ix.sides=SIDES_ON;ix.side_aims=ix.aim_try;ix.side_hinges=ix.hinge_try;
    ix.side_ring=flat;ix.side_theta=0;ix.side_began=realtime;
    ix.side_last[0]=p->v.origin[0];ix.side_last[1]=p->v.origin[1];
    place_words(p,place,sizeof(place));
    say("%s: half round: the use key's focus is not %s from here; round it at %ld, %d stands %d degrees apart to the right, "
        "then to the left, the view held on it; at %s",verb(),ix.label,(long)flat,AW_IX_SIDE_STEPS,AW_IX_ORBIT_STEP,place);
    side_go(p,0);
    stage(IX_SIDE);
    return 1;
}
/* SIDE: the strafe to the stand (the view held on it, the focus read on the way), the crosshair positions there, the next */
static void side_frame(edict_t *p,usercmd_t *cmd){
    float middle[2],pos[2],facing[2],fwd=0,side=0,remaining,speed,len,to[3];int stand,verdict;
    char words[160],place[256],where[80];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the half round was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene during the half round");return;}
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    pos[0]=p->v.origin[0];pos[1]=p->v.origin[1];
    side_middle(middle);
    if(!ix.side_rest)ix.side_theta+=AW_InteractTurned(middle,ix.side_last,pos);
    ix.side_last[0]=pos[0];ix.side_last[1]=pos[1];
    if(realtime>ix.side_began+AW_IX_SIDE_SECONDS){side_done(p,"its time ran out");return;}
    set_view(p,0);
    if(ix.side_rest){
        if(++ix.frames<IX_FACE_FRAMES || realtime<ix.side_at+IX_FACE_SECONDS)return;   /* the view rests on it */
        ix.side_tries++;
        if(target_focus(p,words,sizeof(words))){side_find();return;}
        if(ix.side_pos+1<side_positions()){side_aim(p,ix.side_pos+1);return;}
        side_where(where,sizeof(where));
        place_words(p,place,sizeof(place));
        say("%s: half round: %s, the focus is %s after %d crosshair position%s; at %s",verb(),where,words,ix.side_pos+1,
            ix.side_pos?"s":"",place);
        side_go(p,AW_InteractSideNext(ix.side_k,0));
        return;
    }
    if(!(stand=AW_InteractSideStand(ix.side_k))){side_done(p,NULL);return;}
    facing[0]=ix.aim[0]-pos[0];facing[1]=ix.aim[1]-pos[1];   /* along the view set above */
    remaining=AW_InteractOrbitKeys(middle,ix.side_ring,pos,facing,(float)(stand*AW_IX_ORBIT_STEP)-ix.side_theta,&fwd,&side);
    verdict=AW_InteractWalkJudge(&ix.walk,remaining,AW_IX_ORBIT_REACHED,1,realtime);
    if(verdict==AW_IX_ARRIVED){
        if(stand>0)ix.side_right++;else ix.side_left++;
        ix.side_rest=1;side_aim(p,0);
        return;
    }
    if(verdict!=AW_IX_GOING){
        /* what is in the box's way along the keys: that side is given up, never counted as a stand reached */
        len=(float)sqrt(facing[0]*facing[0]+facing[1]*facing[1]);if(len<1e-3f)len=1;
        VectorCopy(p->v.origin,to);
        to[0]+=IX_AHEAD*(fwd*facing[0]+side*facing[1])/len;to[1]+=IX_AHEAD*(fwd*facing[1]-side*facing[0])/len;
        side_where(where,sizeof(where));
        place_words(p,place,sizeof(place));
        say("%s: half round: the strafe to the stand %d degrees to the %s stopped %ld short of it, %s: %s, in the way: %s; "
            "that side is given up; at %s",verb(),(stand<0?-stand:stand)*AW_IX_ORBIT_STEP,stand<0?"left":"right",
            (long)remaining,where,verdict==AW_IX_TOO_LONG?"too long":"no nearer for a second and a half",
            walk_blocker(p,to),place);
        side_go(p,AW_InteractSideNext(ix.side_k,1));
        return;
    }
    if(++ix.frames>=IX_FACE_FRAMES && realtime>=ix.side_quiet && target_focus(p,words,sizeof(words))){side_find();return;}
    speed=walk_speed();   /* the player's own forward and strafe keys */
    cmd->forwardmove=fwd*speed;cmd->sidemove=side*speed;
}
/* ---- the jump (DBG-INTERACT-FIND-LADDER-75, aw_interact.h "the jump"): the maintainer's list of 2026-12-21 names it,
 * and the fatigue it costs told: a target above that the tilt and the orbit do not reach is reached at the top of
 * a jump by a player who presses it. Asked by the word only, since a jump costs fatigue and trains Acrobatics; the key
 * is the player's own +jump, never a velocity of ours, so the game's own rules (the load, the fatigue, a Jump effect)
 * make it. Only with the player's own support, stance and room (AW_InteractJumpVerdict) ---- */
/* the jump key as a player taps it: down until the feet leave the ground */
static void jump_key(int down){
    if(down && !ix.jump_down){Cbuf_AddText("+jump\n");ix.jump_down=1;}
    else if(!down && ix.jump_down){Cbuf_AddText("-jump\n");ix.jump_down=0;}
}
/* how far the player's own box can rise from where it stands, AW_IX_JUMP_PROBE at most (anything overhead counts) */
static float headroom(edict_t *p){
    float end[3];trace_t t;
    VectorCopy(p->v.origin,end);end[2]+=AW_IX_JUMP_PROBE;
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    return t.startsolid || t.allsolid?0:t.fraction*AW_IX_JUMP_PROBE;
}
/* the take-off the game's rules give now, 0 when none (the load over its limit): only that is read from it, so the
 * original's own settings serve */
static float jump_now(void){
    aw_move_settings_t s;aw_move_inputs_t in;
    AW_MoveSettingsDefault(&s);AW_MovePlayerInputs(&in);
    return AW_MoveJumpVelocity(&s,&in);
}
/* the player not moved by his own walk now (aw_pathfind.h AW_BODY_UNKNOWN: a debug flight or walk through walls, an
 * arrival's hold), or superspeed (aw_move.c): a jump then is no player's */
static int boosted(const aw_body_t *b){return b->state==AW_BODY_UNKNOWN || Cvar_VariableValue("aw_superspeed")!=0;}
/* the jump's line: the feet's rise, the fatigue before and after, the focus */
static void jump_line(const char *focus){
    float max=0,after=AW_CombatPlayerFatigue(&max),rise=ix.jump_top-ix.jump_z0;char line[256];
    if(max>0)ix.jump_fmax=max;
    ix.jump_f1=after;
    if(rise>ix.jump_rise)ix.jump_rise=rise;
    AW_InteractJumpTryWords(ix.jumps-ix.jump_base,AW_IX_JUMP_TRIES,rise,ix.jump_before,after,ix.jump_fmax,focus,
                            ix.jump_left,line,sizeof(line));
    say("%s: %s",verb(),line);
}
/* after the face's own ways and the orbit: 1 when a jump begins (its frames are jump_frame's), 0 when none can or may be
 * made (ix.jump_why, the ladder's words) */
static int jump_on(edict_t *p,const float *eye){
    aw_body_t b;char place[256];float max=0;
    AW_BodyStateOf(p,&b,0);
    ix.jump_room=ix.jump?headroom(p):0;   /* one box trace, only when asked */
    ix.jump_why=AW_InteractJumpVerdict(ix.jump,ix.jumps-ix.jump_base,ix.aim[2]-eye[2],boosted(&b),
                                       b.onground && !b.levitating,AW_MoveSneaking(),jump_now(),ix.jump_room);
    if(ix.jump_why!=AW_IX_JUMP_OK)return 0;
    ix.jump_before=AW_CombatPlayerFatigue(&max);
    if(max>0)ix.jump_fmax=max;
    if(!ix.jumps)ix.jump_f0=ix.jump_before;
    ix.jumps++;ix.jump_phase=0;ix.jump_left=0;ix.jump_z0=ix.jump_top=p->v.origin[2];ix.jump_focus[0]=0;
    place_words(p,place,sizeof(place));
    say("%s: jump %d of %d: the use key's focus is not %s from here and it is %ld above the eye; the player's own jump "
        "key, the view held on it, %ld clear above the head, fatigue %ld of %ld; at %s",verb(),ix.jumps-ix.jump_base,
        AW_IX_JUMP_TRIES,ix.label,(long)(ix.aim[2]-eye[2]),(long)ix.jump_room,(long)ix.jump_before,(long)ix.jump_fmax,
        place);
    stage(IX_JUMP);
    return 1;
}
/* JUMP: the key down, then up once the feet leave the ground; the view held on the aim point, the focus read every frame
 * in the air: on it, the face uses it at once; landed (or too long in the air) without it, the jump's line and the face
 * again (another jump, or the ladder's end) */
static void jump_frame(edict_t *p,usercmd_t *cmd){
    aw_body_t b;char words[160];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        jump_key(0);
        fail("interrupted","the jump was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){jump_key(0);fail("missing reference","left the scene during the jump");return;}
    set_view(p,0);
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;   /* straight up: no step of the walk */
    AW_BodyStateOf(p,&b,0);
    if(p->v.origin[2]>ix.jump_top)ix.jump_top=p->v.origin[2];
    if(!ix.jump_phase){jump_key(1);ix.jump_phase=1;return;}   /* the key reaches the move at the next frame */
    if(ix.jump_phase==1){
        if(b.onground){
            if(realtime<=ix.stage_at+AW_IX_JUMP_TAKEOFF)return;
            jump_key(0);target_focus(p,words,sizeof(words));jump_line(words);
            stage(IX_FACE);return;   /* never left the ground: the face judges the focus as it is */
        }
        ix.jump_phase=2;ix.jump_left=1;jump_key(0);ix.stage_at=realtime;
    }
    if(target_focus(p,words,sizeof(words))){
        /* on it in the air: the face, its waits passed, uses it this frame (the send check reads the focus again) */
        jump_line("it");
        ix.jump_found=1;
        Q_snprintf(ix.jump_said,sizeof(ix.jump_said),"jump %d of %d%s, the feet %ld up",ix.jumps-ix.jump_base,
                   AW_IX_JUMP_TRIES,ix.jump_base?" with the Jump effect":"",(long)(p->v.origin[2]-ix.jump_z0));
        stage(IX_FACE);ix.frames=IX_FACE_FRAMES;ix.stage_at=realtime-IX_FACE_SECONDS;
        face_frame(p);return;
    }
    if(p->v.origin[2]>=ix.jump_top)Q_snprintf(ix.jump_focus,sizeof(ix.jump_focus),"%s",words);   /* the focus at the top */
    if((b.onground && realtime>ix.stage_at+.1) || realtime>ix.stage_at+AW_IX_JUMP_AIR){
        jump_line(ix.jump_focus);stage(IX_FACE);
    }
}
/* ---- the player's own magic (DBG-INTERACT-FIND-LADDER-75, aw_interact.h "the player's own magic"): the last of
 * the ways the maintainer listed on 2026-12-21. Up to 349784d a target up on a ledge, or in sight across a gap, was
 * UNREACHABLE for a player who carried a scroll for it (read in the source; no run in play).
 * What is used is chosen and used by aw_ownmagic.c, through the game's own windows and keys; here only which effect
 * serves, and what the run does once it is on him ---- */
/* the level distance from the eye to the target's near side */
static float flat_near(const float *eye){
    float x=ix.aim[0]-eye[0],y=ix.aim[1]-eye[1],flat=(float)sqrt(x*x+y*y)-ix.half;
    return flat>0?flat:0;
}
/* Levitate runs on him: the flight of dbg goto ... fly from where he is, whoever cast it (a flight on dbg levitate's
 * own effect stays "debug-assisted" in the done line). 0: it does not carry him (a script holds levitation) */
static int magic_fly(edict_t *p){
    float speed=0;const char *why="";char place[256],lev[192];
    if(!AW_MoveLevitating(&speed,&why)){
        say("%s: own magic: Levitate does not carry him: %s",verb(),why);
        ix.mg_state[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_STOPPED;
        return 0;
    }
    if(!fb_sets_out("the flight"))return 1;   /* round 3: the run ended failed, or (round 4) it holds: taken over */
    stop_run_key();
    ix.mg_flight=1;ix.mg_state[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_RAN;
    if(AW_MoveDebugLevitate())ix.fly_debug=1;
    ix.fly_speed=speed;ix.fly_k=0;ix.fly_why[0]=0;ix.fly_flown=0;
    place_words(p,place,sizeof(place));levitate_words(lev,sizeof(lev));
    say("%s: own magic: he levitates (%s, %ld units/s): the flight to %s from %s",verb(),lev,(long)speed,ix.label,
        place);
    stage(IX_FLYPLAN);
    return 1;
}
/* one effect K for it, asked FROM: 1 when it took the run over (a use, a flight), 0 when it cannot (ix.mg_state says
 * why, for the ladder's words) */
static int magic_try(edict_t *p,const float *eye,int k,int from){
    float need;char why[160];int effect=AW_InteractMagicEffect(k);
    int runs=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,effect,AW_EFFECT_NO_ARG)>0;   /* whoever cast it */
    if(k==AW_IX_MAGIC_LEVITATE && AW_MoveLevitating(NULL,NULL))return magic_fly(p);
    if(ix.magic.policy==AW_OM_ACTIVE){ix.mg_state[k]=runs?AW_IX_MG_RAN:AW_IX_MG_UNASKED;return 0;}
    need=AW_InteractMagicNeed(k,reach_of(eye),own_reach());
    /* round 4 (the review of 0bb5cda68e): his Levitate is cast or drunk for a flight alone, so the flight asks first,
     * before anything of his is used (aw_ownmagic.c drinks the potion or presses the attack key at once): refused, the
     * run ended failed, or it holds for a recovery still pending (fb_defer); taken over either way, nothing used. What
     * he lacks goes on as before (the same pick AW_OwnMagicStart makes, so the ladder's next rung is still asked) */
    if(k==AW_IX_MAGIC_LEVITATE && AW_OwnMagicHas(effect,need,&ix.magic,NULL,0) && !fb_sets_out("his own Levitate"))
        return 1;
    if(!AW_OwnMagicStart(effect,need,&ix.magic,verb(),why,sizeof(why))){
        say("%s: own magic: %s: %s",verb(),AW_InteractMagicName(k),why);
        ix.mg_state[k]=AW_IX_MG_LACKING;return 0;
    }
    stop_run_key();
    say("%s: own magic (%s): %s for %s, %ld from the eye (use reach %ld), %ld above it",verb(),
        AW_OwnMagicPolicyWord(ix.magic.policy),AW_InteractMagicName(k),ix.label,(long)reach_of(eye),(long)use_reach(),
        (long)(ix.aim[2]-eye[2]));
    ix.mg_now=k;ix.mg_from=from;
    stage(IX_MAGIC);
    return 1;
}
/* far away with no place on his level: a player walks nearer before he casts (a Levitate cast from afar runs out over
 * the drop, Telekinesis from afar takes more feet than a spell has). 1 when he walks: only when something he may use
 * would serve from there, judged from straight under or over it, and not while he levitates (he flies as he is) */
static int magic_walk(edict_t *p,const float *eye,const aw_ix_magic_t *m){
    float up=(float)fabs(m->dz),need=AW_InteractMagicNeed(AW_IX_MAGIC_TELEKINESIS,up,own_reach());const char *what=NULL;
    if(ix.mg_walk || ix.magic.policy==AW_OM_ACTIVE || flat_near(eye)<=stop_distance()+AW_IX_LEVEL ||
       AW_MoveLevitating(NULL,NULL))return 0;
    if(!m->being && !m->open_way &&
       AW_OwnMagicHas(AW_InteractMagicEffect(AW_IX_MAGIC_TELEKINESIS),need,&ix.magic,NULL,0))what="Telekinesis";
    else if(m->dz>AW_IX_LEVEL &&
            AW_OwnMagicHas(AW_InteractMagicEffect(AW_IX_MAGIC_LEVITATE),0,&ix.magic,NULL,0))what="Levitate";
    if(!what)return 0;
    ix.mg_walk=1;
    say("%s: own magic: he has %s for it: nearer first, %ld from it on the level",verb(),what,(long)flat_near(eye));
    start_walk(p);   /* or the run ended failed (round 3): taken over either way */
    return 1;
}
/* after every other way of FROM's: 1 when his own magic took the run over, 0 when none serves, is allowed or is left */
static int magic_on(edict_t *p,int from){
    aw_ix_magic_t m;float eye[3],short_by=0;int k;
    if(!ix.use || ix.spot || (ix.how==AW_IX_FLY)!=(from==MG_FLY))return 0;
    eye_of(p,eye);
    memset(&m,0,sizeof(m));
    m.being=ix.being;m.jump=ix.jump;m.jump_why=ix.jump_why;m.tried=ix.mg_tried;
    m.open_way=ix.kind==AW_TPI_DOOR && !hinged_target() && !AW_DoorFocus((unsigned)ix.reference,NULL) &&
               !AW_DoorFocus((unsigned)AW_InteractRefOther(ix.reference),NULL);
    m.dz=ix.aim[2]-eye[2];m.distance=reach_of(eye);m.reach=use_reach();
    m.clear=!line_blocker(p,&short_by);
    m.blocked=from==MG_STALL;
    if(from==MG_STAND && magic_walk(p,eye,&m))return 1;
    if(from==MG_FLY){   /* the flight asked for: his own Levitate for it, once, wherever the target is */
        if(ix.mg_tried&(1u<<AW_IX_MAGIC_LEVITATE) || ix.magic.policy==AW_OM_ACTIVE)return 0;
        ix.mg_tried|=1u<<AW_IX_MAGIC_LEVITATE;
        return magic_try(p,eye,AW_IX_MAGIC_LEVITATE,from);
    }
    while((k=AW_InteractMagicNext(&m))!=AW_IX_MAGIC_NONE){
        ix.mg_tried|=1u<<k;
        if(magic_try(p,eye,k,from))return 1;
        m.tried=ix.mg_tried;
    }
    return 0;
}
/* walk_frame while the walk nearer for his own magic runs (ix.mg_walk 1): straight toward it on the level, by the walk's
 * own keys and stall rule; 0 when he is as near as he gets (no_stand then uses it) */
static int magic_nearer(edict_t *p,usercmd_t *cmd){
    float eye[3];
    eye_of(p,eye);
    if(AW_InteractWalkJudge(&ix.walk,flat_near(eye),stop_distance(),1,realtime)!=AW_IX_GOING){
        ix.mg_walk=2;stop_run_key();
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        return 0;
    }
    cl.viewangles[1]=(float)(Q_atan2(ix.aim[1]-p->v.origin[1],ix.aim[0]-p->v.origin[0])*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
    cmd->forwardmove=cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);cmd->sidemove=0;cmd->upmove=0;
    return 1;
}
/* MAGIC: the view held on it while aw_ownmagic.c casts or drinks (its windows open and close between two frames, so a
 * window seen here is someone else's); then, with the effect on him, what it is for; without it, the ladder goes on */
static void magic_frame(edict_t *p,usercmd_t *cmd){
    float eye[3],short_by=0;int state=AW_OwnMagicState(),k=ix.mg_now,stand;size_t at;
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","his own magic was stopped: %s",AW_PlayerDead()?died_words():strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene while his own magic was used");return;}
    set_view(p,0);
    if(state==AW_OM_RUNS)return;
    at=strlen(ix.mg_said);
    Q_snprintf(ix.mg_said+at,sizeof(ix.mg_said)-at,"%s%s: %s",at?"; ":"",AW_InteractMagicName(k),AW_OwnMagicSaid());
    AW_OwnMagicEnd();
    ix.mg_state[k]=state==AW_OM_LANDED?AW_IX_MG_RAN:AW_IX_MG_FAILED;
    if(ix.mg_from==MG_FLY){stage(IX_KEYS);return;}   /* fly's own start again: it flies, or names why it does not */
    if(state!=AW_OM_LANDED){
        if(ix.mg_from==MG_STAND)no_stand(p);
        else if(ix.mg_from==MG_STALL)start_walk(p);   /* it stalls again: the next effect, or the walk's own end */
        else stage(IX_FACE);
        return;
    }
    if(k==AW_IX_MAGIC_LEVITATE){if(!magic_fly(p))stage(IX_FACE);return;}
    if(k==AW_IX_MAGIC_JUMP)ix.jump_base=ix.jumps;   /* AW_IX_JUMP_TRIES more, now higher ones */
    if(k!=AW_IX_MAGIC_TELEKINESIS){stage(IX_FACE);return;}   /* the face, then the jump again */
    stand=stand_now(p);
    if(stand==AW_IX_STAND_OUT){no_stand(p);return;}
    eye_of(p,eye);
    if(ix.mg_from==MG_FACE || (ix.mg_from==MG_STALL && reach_of(eye)<=use_reach()) ||
       (stand==AW_IX_STAND_OK && !line_blocker(p,&short_by)))
        to_face(p,"(by his own Telekinesis, from where he stands)");
    else start_walk(p);
}
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the quiet changes' words: the notice's text, read in the frame a notice is first
 * seen after the use (the newest notice line then, as aw_ui.c keeps it apart from the box), and the words of the magic
 * effects new on the player since the use (the first three, then how many more), read again while more come */
static void quiet_words(const aw_ix_seen_t *now){
    int which[AW_IX_FX],n,i;size_t at;char one[64];unsigned long count;const char *text;
    if((ix.bits&AW_IX_NOTICE) && !ix.notice[0]){
        text=AW_UINoticeLatest(&count);
        AW_InteractNoticeWords(text,ix.notice,(int)sizeof(ix.notice));
    }
    if(!(ix.bits&AW_IX_EFFECT))return;
    n=AW_InteractNewEffects(&ix.before,now,which,AW_IX_FX);
    if(n<=ix.fx_told)return;
    ix.fx_told=n;ix.effects[0]=0;
    for(i=0;i<n && i<AW_IX_FX;i++){
        at=strlen(ix.effects);
        if(i==3){Q_snprintf(ix.effects+at,(int)(sizeof(ix.effects)-at)," and %d more",n-3);break;}
        effect_words(&now->fx[which[i]],one,(int)sizeof(one));
        Q_snprintf(ix.effects+at,(int)(sizeof(ix.effects)-at),"%s%s",i?", ":"",one);
    }
}
/* the words after a quiet change's outcome: the notice's text, the effects' words ("" for the others) */
static const char *quiet_text(unsigned bit){
    if(bit==AW_IX_NOTICE)return ix.notice;
    if(bit==AW_IX_EFFECT)return ix.effects;
    return "";
}
/* the used door's leaf is part way (aw_interact.h "the leaf"): 1 while the watch goes on for it. Held against the
 * player: his back key, out of its swing, as door_frame steps back from a door in the walk's way; never over an edge
 * behind him, and only while the game has his keys */
static int leaf_wait(edict_t *p,usercmd_t *cmd,const aw_ix_seen_t *now){
    float yaw=cl.viewangles[1]*(float)(M_PI/180);char place[256];
    if(now->door!=AW_IX_LEAF_PART)return 0;
    if(!ix.leaf_at)ix.leaf_at=realtime;
    if(ix.watched>=AW_IX_WAYDOOR_SECONDS || AW_InteractFinal(ix.bits))return 0;
    if(now->held && game_has_keys() && !AW_FightEdgeAhead(p,-Q_CosRad(yaw),-Q_SinRad(yaw),AW_IX_LEAF_REACH)){
        if(!ix.leaf_backed){
            ix.leaf_backed=1;
            place_words(p,place,sizeof(place));
            say("%s: the door holds against the player in its swing: the back key; at %s",verb(),place);
        }
        cmd->forwardmove=-walk_speed();
    }
    return 1;
}
/* USED: what the use changed, read each frame until it is told */
static void used_frame(edict_t *p,usercmd_t *cmd){
    aw_ix_seen_t now;unsigned main,rest;char detail[512],outcome[256];const char *words;int k,done;size_t n;
    /* INTERACT-DOOR-WINDOW-LONG-FRAME-74: each frame's time counted at most AW_IX_FRAME_CAP, the use's own frame
     * included however long its scripts ran; before, the clock's 4 s were spent by one 4.3 s frame and the door
     * whose load started after it was reported as nothing happened */
    ix.watched+=AW_InteractWatchStep(realtime-ix.watch_last);ix.watch_last=realtime;ix.frames++;
    /* DBG-INTERACT-FIND-LADDER-75: the send check dropped the use key (use_gate): nothing was used, so whatever the
     * world did since is not the use's outcome. The outside review's case (passed on by the maintainer, 2026-12-21):
     * the Debug Gym visit ending after the use was queued would have its load read here as "door used" */
    if(ix.send_refused){
        Q_snprintf(ix.proof_why,sizeof(ix.proof_why),"its focus was the target, but the use key was not sent");
        fail("refused","the use key was not sent: %s; the use key's focus then: %s",AW_InteractSendWords(ix.send_refused),
             ix.send_focus[0]?ix.send_focus:"not read");
        return;
    }
    if(host_framecount<ix.used_frame+2)return;          /* the command runs in the next frame's buffer */
    if(ix.proof==AW_IX_PROOF_READY && !ix.send_armed){
        ix.proof=AW_IX_PROOF_USED;Q_snprintf(ix.proof_why,sizeof(ix.proof_why),"the run ended before its result was seen");
    }
    look(&now);
    /* a door's load: the watch starts again once it is in play. INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75: the load is
     * kept (LOADED), so a door into its own map (the same scene name after the load: the St. Olms Haunted Manor's
     * door 182002, map voi010) is the door used; before, its watch saw the same scene and said nothing happened */
    if(now.loading)ix.loaded=1;
    if(now.loading){ix.stage_at=realtime;ix.watched=0;ix.frames=0;return;}
    now.loaded=ix.loaded;
    if(ix.before.gym && !now.gym){fail("interrupted","had its gym visit end in the use's watch");return;}
    ix.bits|=AW_InteractChanges(&ix.before,&now);
    quiet_words(&now);
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: a notice or a magic effect alone starts no settling (AW_IX_QUIET): the watch
     * goes on its whole time, so a window, a load or an item that comes after it is still the outcome */
    if(leaf_wait(p,cmd,&now))return;
    if((ix.bits&~AW_IX_QUIET) && !ix.first_change)ix.first_change=ix.leaf_at?ix.leaf_at:realtime;
    /* a window or another scene ends it at once (the new scene once it has settled a moment), other changes once
     * they have settled, none after the watch's time */
    /* the gym's box has no window to wait at, so its opening settles too: a second one for the same use is counted */
    done=(AW_InteractFinal(ix.bits) && !(ix.bits&AW_IX_DOOR_USED) && !now.gym) ||
         (ix.first_change && realtime>=ix.first_change+AW_IX_SETTLE_SECONDS) ||
         (!ix.first_change && ix.watched>=AW_IX_WATCH_SECONDS);   /* a leaf part way: leaf_wait's longer time is up */
    if(!done)return;
    if(!ix.send_armed)ix.proof=AW_InteractProof(ix.kind,&ix.before,&now,ix.proof_why,sizeof(ix.proof_why));
    main=AW_InteractMain(ix.bits);
    /* DBG-INTERACT-FIND-LADDER-75: another's window in the watch is never this target's outcome. Up to 349784d a person
     * who greeted the player on his own while the watch ran was told as "dialogue opened: TARGET" (read in the source:
     * the look knew a dialogue window, not whose) */
    if(ix.proof!=AW_IX_PROOF_VERIFIED && AW_InteractWrongWindow(ix.kind,&ix.before,&now)){
        edict_t *e=now.screen==AW_IX_SCREEN_DIALOGUE?AW_DialWindowSpeaker():NULL;
        fail("interrupted","had another's window come up in the use's watch: %s of %s (reference %lu), not its own",
             now.screen==AW_IX_SCREEN_DIALOGUE?"the dialogue window":"the strip of things",
             e && e->v.netname?pr_strings+e->v.netname:"another",e?edict_ref(e):(unsigned long)AW_CStripReference());
        return;
    }
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: used, and its leaf stopped part way: neither opened nor "nothing happened" */
    if(!(ix.bits&~AW_IX_QUIET) && now.door==AW_IX_LEAF_PART){
        fail("obstructed","turned to %d of 90 degrees and is held there by %s %ld s after the use: step aside, out of its "
             "swing, and it turns on by itself (another use turns it back)",now.degrees,
             now.held?"the player":"somebody or something",(long)AW_IX_WAYDOOR_SECONDS);
        return;
    }
    /* a locked door that stayed shut is refused, a notice or an effect with it told after "also" */
    if(ix.locked && !(ix.bits&~AW_IX_QUIET))main=0;
    if(!main){
        detail[0]=0;
        for(k=0;k<AW_IX_OUTCOMES;k++){
            if(!(ix.bits&AW_IX_QUIET&(1u<<k)))continue;
            n=strlen(detail);words=quiet_text(1u<<k);
            Q_snprintf(detail+n,(int)(sizeof(detail)-n),"%s%s%s%s",n?", ":"; also ",AW_InteractOutcome(1u<<k),
                       *words?": ":"",words);
        }
        if(ix.locked)fail("refused","is locked (level %d) and stayed shut; nothing else changed in %ld s (the game's "
                          "time: %d frames, each at most %.1f s of it; %.1f s by the clock)%s",ix.lock_level,
                          (long)AW_IX_WATCH_SECONDS,ix.frames,AW_IX_FRAME_CAP,realtime-ix.stage_at,detail);
        else fail("nothing happened","no window, other scene, item, mover, door, notice or magic effect on the player "
                  "changed in %ld s after the use (the game's time: %d frames, each at most %.1f s of it; %.1f s by the "
                  "clock)",
                  (long)AW_IX_WATCH_SECONDS,ix.frames,AW_IX_FRAME_CAP,realtime-ix.stage_at);
        return;
    }
    if(main==AW_IX_DIALOGUE && ix.being && ix.edict>0 && ix.edict<sv.num_edicts){
        edict_t *e=EDICT_NUM(ix.edict);
        int disposition=ix.kind==AW_TPI_PERSON?AW_MwscriptSpeakerDisposition(ix.id,ix.reference,-1):-1;
        Q_snprintf(detail,sizeof(detail),"(with %s, reference %lu",e->v.netname?pr_strings+e->v.netname:"?",ix.reference);
        n=strlen(detail);
        if(disposition>=0)Q_snprintf(detail+n,(int)(sizeof(detail)-n),", disposition %d, was %d)",disposition,
                                     ix.disposition);
        else Q_snprintf(detail+n,(int)(sizeof(detail)-n),")");
    }else if(main==AW_IX_ITEM)
        Q_snprintf(detail,sizeof(detail),"(%s carried %ld, was %ld)",ix.id,now.items,ix.before.items);
    else if(main==AW_IX_LEVER)
        Q_snprintf(detail,sizeof(detail),"(scripted movers away from their start: %d, were %d)",now.movers,ix.before.movers);
    else Q_snprintf(detail,sizeof(detail),"(reference %lu)",ix.reference);
    /* the other changes seen with it; a notice with its text, a magic effect with its words */
    rest=ix.bits&~main;
    for(k=0;k<AW_IX_OUTCOMES;k++){
        if(!(rest&(1u<<k)))continue;
        n=strlen(detail);
        if(n+24>=sizeof(detail))break;
        words=quiet_text(1u<<k);
        Q_snprintf(detail+n,(int)(sizeof(detail)-n),"%s%s%s%s",rest==(ix.bits&~main)?"; also ":", ",
                   AW_InteractOutcome(1u<<k),*words?": ":"",words);
        rest&=~(1u<<k);
    }
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: a notice told is "notice: TEXT", a magic effect "magic effect on the player:
     * WORDS" ("interact: done: notice: You have been granted the gift of Erlendr's speed.: ..."); every other outcome
     * by its words alone, as before */
    words=quiet_text(main);
    Q_snprintf(outcome,sizeof(outcome),"%s%s%s",AW_InteractOutcome(main),*words?": ":"",words);
    finish(outcome,detail);
}
/* ---- PLAYTHROUGH-HEALTH-CHECK-REST-77: attacked on the way (aw_interact.h AW_InteractFightBackDue) ----
 * Seen on the Pi (v0.0.77-dev4): a cliff racer attacked the player during a dbg goto route walk on Molag Amur (cell
 * 0,-2, global 1417 -12689 2196) and the walk went on without fighting back. Now the walk holds, the player fights
 * back as dbg fightallhostiles once fights (aw_fight.c, his own keys: while it runs the walk leaves the move alone), then
 * with dbg autorest on waits for its recovery, then goes on, never hurt after a recovery that cannot heal him (round
 * 2: what a frame does is aw_interact_rules.c AW_InteractFightBackStep). Asked first in every frame of a run (before
 * the knock-down's and the box's holds: a knock-down in a fight is the fight's); one pass over the fight slots a frame */
/* aw_fight.c (aw_fight.h, which wants aw_combat.h before it): the fight back and dbg autorest's recovery */
int AW_AutorestRecovery(unsigned long *request,int *injured,char *why,int size);
void AW_AutorestWalkFailed(void);
int AW_AutorestFailed(void);
int AW_FightBackStart(char *why,int size,unsigned *owned);
void AW_FightBackEnd(unsigned owned);
int AW_FightBackRunning(void);
void AW_FightBackCounts(int *enemies,int *kills,int *fails);
static int fb_walking(void){
    return ix.stage==IX_WALK || ix.stage==IX_ROUTE || ix.stage==IX_FACE || ix.stage==IX_ORBIT || ix.stage==IX_FAR ||
           ix.stage==IX_DOOR || ix.stage==IX_LOCAL || ix.stage==IX_SIDE || ix.stage==IX_RECOVER;
}
/* the run takes him away now: the walk, the route, the way over the map borders, the door in the way, the local route,
 * the recovery, the flight and its plan, the teleport. Round 3 (aw_interact.h): the use where he stands is no travel
 * (the face, its orbit and half round about a target in reach, the jump, his own magic), nor are the use's watch, the
 * movers' wait, the map border's load and the wait for the game; every way out of those asks fb_sets_out first */
static int fb_travels(void){
    return ix.stage==IX_WALK || ix.stage==IX_ROUTE || ix.stage==IX_FAR || ix.stage==IX_DOOR || ix.stage==IX_LOCAL ||
           ix.stage==IX_RECOVER || ix.stage==IX_FLYPLAN || ix.stage==IX_FLY || ix.stage==IX_TP;
}
/* the hold ends, whichever way: the fighter its fight back started ended with its keys (aw_fight.h AW_FightBackEnd:
 * that run only, never one that was going already or was typed since), its state zeroed and the step executor's
 * clocks run again (aw_menudelay.h) */
static void fb_off(void){
    unsigned mine=fb.fighter;
    fb.fighter=0;
    if(mine)AW_FightBackEnd(mine);
    fb.state=FB_OFF;fb.fought=0;fb.at=fb.rest_from=fb.box_from=0;
    AW_ScriptHold(AW_SH_WALK_FIGHT,0);
}
/* the hold begins from the walk: the run key let go, the step executor's clocks held from now as the time passes */
static void fb_begin(void){
    rd_drop("a fight");   /* WALK-STUCK-NEAREST-ROAD-77: no plan's block held through a fight; planned anew after it */
    fb.at=realtime;fb.run_was=ix.run_held;stop_run_key();
    AW_ScriptHold(AW_SH_WALK_FIGHT,1);
}
static int fb_kept(unsigned long r){return AW_InteractFightKept(&fb.w.k,r);}
/* round 4: someone fights him and every fighter at him (as dbg autorest counts a fight: aw_fight.c ar_fighting) is kept */
static int fb_all_kept(edict_t *p){
    float d;int n,water,any=0;unsigned long r;
    for(n=0;AW_CombatPlayerFighter(n,&d,&water,&r)!=NULL;n++){
        if(d>AW_IX_FIGHT_RANGE || (water && p->v.waterlevel<1))continue;
        if(!fb_kept(r))return 0;
        any=1;
    }
    return any;
}
/* the nearest fighter of the player's the walk stops for and fights back now (its name; NULL none); round 4: the hold
 * for a pending recovery before the way is chosen (fb_defer: the KEYS stage, where he stands) fights back as a walk does;
 * round 5: so does a way about to set out (SETTING_OUT: fb_set_out_view), whatever stage asks it */
static const char *fb_attacker(edict_t *p,int setting_out,float *distance,unsigned long *reference){
    const char *name,*best=NULL;float d;int n,water,walking=setting_out || fb_walking() ||
                                        (fb.state==FB_REST && ix.stage==IX_KEYS),
                                        same=!strcmp(sv.name,ix.scene),alive=!AW_PlayerDead(),keys;unsigned long r;
    if(!walking || !same || !alive)return NULL;   /* the cheap tests first */
    keys=game_has_keys();
    for(n=0;(name=AW_CombatPlayerFighter(n,&d,&water,&r))!=NULL;n++){
        if(!AW_InteractFightBackDue(walking,same,alive,keys,d,water,p->v.waterlevel>=1,fb_kept(r)))continue;
        if(!best || d<*distance){best=name;*distance=d;*reference=r;}
    }
    return best;
}
/* round 5: the fighter a way about to set out found at him (fb_set_out_view), for its fight back */
typedef struct {const char *who;float d;unsigned long r;} fb_foe_t;
/* the view of a run about to set out, or of a leg after a point (no hold: the rule as a travelling frame's); *REQUEST the
 * fight its recovery is for (round 4: a pending one is held for, fb_defer). Round 5 (the review of d0b19ef832): who
 * fights him now, read as the walking frame's hold reads it (fb_attacker: an attacker the walk does not keep, *FOE),
 * and whether every fighter at him is a kept one (fb_all_kept): a fresh run starts with no fighter kept, so a fight on
 * when it sets out is fought back, or held for, before anything of the way is sent (AW_InteractFightBackStep) */
static void fb_set_out_view(aw_ix_fb_view_t *v,unsigned long *request,char *why,int size,fb_foe_t *foe){
    unsigned long r=0;edict_t *p=player();fb_foe_t f;
    memset(v,0,sizeof(*v));memset(&f,0,sizeof(f));
    v->hold=AW_IX_FB_OFF;v->travels=v->sets_out=1;v->dead=AW_PlayerDead();
    v->recovery=AW_AutorestRecovery(&r,&v->injured,why,size);
    v->new_request=r && r!=fb.w.owed;
    v->failed=AW_AutorestFailed();
    if(p && !v->dead){
        f.who=fb_attacker(p,1,&f.d,&f.r);
        v->attacker=f.who!=NULL;
        v->fighting_kept=fb_all_kept(p);
    }
    if(request)*request=r;
    if(foe)*foe=f;
}
/* keep fighter WHO (reference R, D units away): 0 the list had no room (round 3): it is named in fb.over, the walk ends */
static int fb_keep_one(const char *who,unsigned long r,float d){
    if(AW_InteractFightKeep(&fb.w.k,r))return 1;
    if(!fb.over.r){
        fb.over.r=r;fb.over.d=d;Q_snprintf(fb.over.who,sizeof(fb.over.who),"%s",who?who:"a fighter");
    }
    return 0;
}
/* the fighters still fighting the player after a fight back: kept, not fought again on this walk; how many new (*FULL
 * 1 when one more than the list holds is still at him: fb.over names it) */
static int fb_keep(int *full){
    float d;unsigned long r;int n,added=0;const char *who;
    for(n=0;(who=AW_CombatPlayerFighter(n,&d,NULL,&r))!=NULL;n++){
        if(d>AW_IX_FIGHT_RANGE || fb_kept(r))continue;
        if(fb_keep_one(who,r,d))added++;else *full=1;
    }
    return added;
}
/* the hold ends: the walk's clocks moved on by it (the step executor's were held as it passed: fb_begin), the stage
 * judged afresh from where he stands (as after a knock-down and a message box), the run key as it was */
static void fb_release(edict_t *p,usercmd_t *cmd,const char *what){
    double held=realtime-fb.at;char place[256];
    fb_off();
    if(held>0)AW_InteractHold(held);
    ix.frames=0;ix.prev_ok=0;   /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: no move segment spans the hold */
    if(ix.stage==IX_DOOR)ix.door_at=realtime;
    AW_InteractWalkStart(&ix.walk,realtime);
    if(ix.stage==IX_ORBIT){ix.orb_at=realtime;ix.orb_settled=0;}
    if(ix.stage==IX_SIDE)ix.side_at=realtime;
    if(ix.stage==IX_LOCAL)ix.lr_best_at=realtime;
    if(ix.stage==IX_RECOVER && rv)rv->best_at=realtime;
    if(ix.stage==IX_KEYS)stage(IX_KEYS);   /* round 4 (fb_defer): its wait for the keys from now, the way chosen afresh */
    if(ix.stage==IX_FACE){   /* the aim points again, from where he stands now */
        if(ix.hinge_try){if(!ix.measured)here(ix.aim);ix.hinge_try=0;}
        ix.npc_at=ix.npc_tried=0;ix.aim_try=0;stage(IX_FACE);
    }
    if(fb.run_was)run_key();
    place_words(p,place,sizeof(place));
    say("%s: walk resumed after %.1f s held (%s): %s goes on from where he stands; at %s",verb(),held,what,
        stage_words[ix.stage],place);
    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
}
/* the walk holds for dbg autorest's recovery (aw_fight.h AW_AutorestRecovery) of fight REQUEST: its keys let go, the
 * rest asked by dbg autorest */
static void fb_rest(edict_t *p,unsigned long request){
    char place[256];
    fb.state=FB_REST;fb.rest_from=realtime;fb.box_from=0;fb.w.owed=request;fb.w.rests++;
    place_words(p,place,sizeof(place));
    /* round 4: never said as travel at full health alone: with every fighter at him a kept one he goes on hurt, away
     * from them (no rest with an enemy near) */
    say("%s: the walk holds for dbg autorest's rest until healed (the rest window's Until Healed; %.0f s at most; it "
        "goes on with the player's health at its maximum or no rest owed, or hurt only away from the fighters it "
        "keeps); at %s",verb(),AW_IX_REST_WAIT,place);
}
static void fb_stop(int why,int was,int e,int k);
/* WHO fights the player D units away (reference R): the fight back starts, the walk holds; or it cannot, said (the
 * fighter kept, not fought again on this walk; a walk that was walking goes on, a hold for the rest goes on holding;
 * round 3: no room to keep it, the walk ends) */
static void fb_fight(edict_t *p,const char *who,float d,unsigned long r,usercmd_t *cmd){
    char place[256],why[160];int was=fb.state;
    if(was==FB_OFF)fb_begin();
    place_words(p,place,sizeof(place));
    say("%s: attacked while %s: %s (reference %lu) fights the player %.0f units away (the original's units): the walk "
        "holds, the player fights back (dbg fightallhostiles once); at %s",verb(),stage_words[ix.stage],who,r,(double)d,
        place);
    if(!AW_FightBackStart(why,sizeof(why),&fb.fighter)){
        int kept=fb_keep_one(who,r,d);
        say("%s: the fight back did not start: %s",verb(),why);
        if(!kept){fb_stop(AW_IX_FB_WHY_KEPT,was,0,0);cmd->forwardmove=cmd->sidemove=cmd->upmove=0;return;}   /* round 3 */
        if(was==FB_OFF)fb_release(p,cmd,"no fight back");
        return;
    }
    fb.state=FB_FIGHT;fb.fought=1;fb.w.fights++;
    AW_FightBackCounts(&fb.e0,&fb.k0,&fb.f0);
}
/* the fight back ended: its counts into the walk's (*E met, *K killed), the fighters still at him kept, its line (none
 * when he died: the stop says it); 1 when one of them found the kept list full (round 3: the walk ends, WHY KEPT) */
static int fb_fight_over(edict_t *p,int dead,int *e,int *k){
    int f=0,kept,full=0;char place[256],left[96];
    AW_FightBackCounts(e,k,&f);
    *e-=fb.e0;*k-=fb.k0;f-=fb.f0;fb.w.kills+=*k;fb.w.fails+=f;
    if(dead)return 0;
    kept=fb_keep(&full);
    place_words(p,place,sizeof(place));
    if(kept)Q_snprintf(left,sizeof(left),"; %d still fighting the player, kept (not fought again on this walk)",kept);
    else left[0]=0;
    say("%s: the fight back is over after %.1f s: %d enem%s met, %d killed, %d failed%s; at %s",verb(),realtime-fb.at,*e,
        *e==1?"y":"ies",*k,f,left,place);
    return full;
}
/* the walk ends failed (aw_interact.h AW_IX_FB_WHY_*): the reason with dbg autorest's own words and the player's
 * numbers, nothing walked after it and no point or leg (fail: the waypoint walk resumes from the point it owed).
 * Round 3: an EXPIRED or HURT stop gives the recovery up (aw_fight.h AW_AutorestWalkFailed): no later walk sets out on
 * it while he is hurt */
static void fb_stop(int why,int was,int e,int k){
    char rec[320];
    if(why==AW_IX_FB_WHY_EXPIRED || why==AW_IX_FB_WHY_HURT)AW_AutorestWalkFailed();
    AW_AutorestRecovery(NULL,NULL,rec,sizeof(rec));
    fb_off();
    switch(why){
    case AW_IX_FB_WHY_KEPT:
        fail("interrupted","%s (reference %lu) still fights the player %.0f units away (the original's units) after the "
             "fight back, and the walk keeps %d fighters already (not fought again on this walk): one more is never "
             "fought again and again; the walk ends here (walk on: resume)",fb.over.who,fb.over.r,(double)fb.over.d,
             AW_IX_FIGHT_KEPT);
        break;
    case AW_IX_FB_WHY_FAILED:
        fail("interrupted","the player is hurt and a walk gave up on dbg autorest's recovery after the fight (%s): no "
             "walk sets out hurt on it; heal him (a potion, a spell, a bed, dbg rest healed) or turn dbg autorest off, "
             "then walk on (resume)",rec);
        break;
    case AW_IX_FB_WHY_DIED:   /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: what hurt him last, as every walk's death says */
        if(was==FB_FIGHT)fail("interrupted","%s in the fight back (%d enem%s met, %d killed) while %s",died_words(),e,
                              e==1?"y":"ies",k,stage_words[ix.stage]);
        else fail("interrupted","%s while the walk held for the rest",died_words());
        break;
    case AW_IX_FB_WHY_BOX:
        fail("interrupted","the level-up box after dbg autorest's rest stayed up %.0f s while %s",AW_IX_BOX_WAIT,
             stage_words[ix.stage]);
        break;
    case AW_IX_FB_WHY_EXPIRED:
        fail("interrupted","the player is hurt and dbg autorest's recovery did not come and pass in %.0f s (%s): the "
             "walk does not go on hurt; heal him (a potion, a spell, a bed, dbg rest healed) or turn dbg autorest off, "
             "then walk on (resume)",AW_IX_REST_WAIT,rec);
        break;
    case AW_IX_FB_WHY_HURT:
        fail("interrupted","the player is hurt again after dbg autorest's recovery had healed him (%s): the walk does "
             "not go on hurt; heal him or turn dbg autorest off, then walk on (resume)",rec);
        break;
    default:
        fail("interrupted","the player is hurt and dbg autorest's recovery after the fight cannot heal him (%s): the "
             "walk does not travel on hurt; heal him (a potion, a spell, a bed, dbg rest healed) or turn dbg autorest "
             "off, then walk on (resume)",rec);
        break;
    }
}
/* every frame of a run, first: the view read, the hold's rule asked (aw_interact_rules.c AW_InteractFightBackStep), its
 * act done; 0 the walk's own frame goes on, 1 the frame is the hold's */
static int fb_hold(usercmd_t *cmd){
    edict_t *p=player();const char *who=NULL;float d=0;unsigned long r=0,request=0;int e=0,k=0,act,why=0,keys,was;
    aw_ix_fb_view_t v;
    if(!p)return 0;
    was=fb.state;
    if(was!=FB_OFF)AW_ScriptHold(AW_SH_WALK_FIGHT,1);   /* renewed every frame it holds (aw_menudelay.h) */
    memset(&v,0,sizeof(v));
    v.hold=was;v.dead=AW_PlayerDead();
    if(was==FB_FIGHT)v.fight_running=AW_FightBackRunning();
    if(!(was==FB_FIGHT && v.fight_running)){
        if(was!=FB_FIGHT && !v.dead)who=fb_attacker(p,0,&d,&r);
        v.attacker=who!=NULL;
        keys=!strcmp(sv.name,ix.scene) && game_has_keys();
        v.walking=keys && fb_walking();
        v.travels=keys && fb_travels();
        v.recovery=AW_AutorestRecovery(&request,&v.injured,NULL,0);
        v.new_request=request && request!=fb.w.owed;
        v.failed=AW_AutorestFailed();   /* round 3 */
        if(was==FB_REST){
            v.fighting_kept=fb_all_kept(p);   /* round 4 */
            v.held=realtime-fb.rest_from;
            v.box=!strcmp(AW_RemoteScreen(),"levelup");   /* the level-up box a full rest opens */
            if(!v.box)fb.box_from=0;
            else{if(!fb.box_from)fb.box_from=realtime;v.box_held=realtime-fb.box_from;}
        }
    }
    act=AW_InteractFightBackStep(&v,&why);
    switch(act){
    case AW_IX_FB_WALK:return 0;
    case AW_IX_FB_FIGHTING:return 1;   /* the fight's own keys and view make the move: the walk leaves it alone */
    case AW_IX_FB_START_FIGHT:fb_fight(p,who,d,r,cmd);break;
    case AW_IX_FB_START_REST:
        if(was==FB_FIGHT && fb_fight_over(p,0,&e,&k)){act=AW_IX_FB_STOP;why=AW_IX_FB_WHY_KEPT;break;}   /* round 3 */
        if(was==FB_OFF)fb_begin();   /* a rest owed for a fight the walk did not fight back (kept, or before it) */
        fb_rest(p,request);
        break;
    case AW_IX_FB_HOLD:break;
    case AW_IX_FB_RELEASE:
        if(was==FB_FIGHT){
            if(fb_fight_over(p,0,&e,&k)){act=AW_IX_FB_STOP;why=AW_IX_FB_WHY_KEPT;break;}   /* round 3 */
            fb_release(p,cmd,"the fight");
        }
        else fb_release(p,cmd,fb.fought?"the fight and the rest":"the rest");
        break;
    default:   /* AW_IX_FB_STOP */
        if(was==FB_FIGHT && fb_fight_over(p,v.dead,&e,&k) && why!=AW_IX_FB_WHY_DIED)why=AW_IX_FB_WHY_KEPT;
        break;
    }
    if(act==AW_IX_FB_STOP){   /* the rule's, or a fighter the kept list had no room for (round 3) */
        fb_stop(why,was,e,k);
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        return 1;
    }
    if(!AW_InteractFightBackMoves(act))cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
    return 1;
}
/* a point reached with a leg after it (finish): none sets out hurt after a recovery that cannot heal, nor on one a walk
 * gave up on (the hold's own rule for a walk that travels); WHY dbg autorest's words and the player's numbers */
static int fb_leg_stops(char *why,int size){
    aw_ix_fb_view_t v;int w=0;
    fb_set_out_view(&v,NULL,why,size,NULL);
    return AW_InteractFightBackStep(&v,&w)==AW_IX_FB_STOP;   /* a pending one: the leg's own run holds for it; round 5:
                                                             * a fight on: its run fights it back first (fb_sets_out) */
}
/* the way is chosen afresh once the hold ends (fb_release: the KEYS stage judged again from where he stands): his own
 * Levitate and the walk nearer for it asked again then, never left as tried */
static void fb_again(void){
    ix.mg_walk=0;ix.mg_tried&=~(1u<<AW_IX_MAGIC_LEVITATE);
    stage(IX_KEYS);
}
/* round 4 (aw_interact.h): WAY about to set out while dbg autorest's recovery of fight REQUEST is still pending: nothing
 * of it is sent; the walk holds for the rest as after a fight back, in the KEYS stage, so that once it settles the way
 * is chosen afresh from where he stands and asks again (fb_sets_out). Round 5: RECOVERY FIGHTING, a fight on that is
 * not the kept fighters' alone with none to fight back now (the keys not in the game, a fight dbg autorest counts that
 * no fighter at him is listed for): held for as the rest is (AW_IX_REST_WAIT at most; fought back once one is due) */
static void fb_defer(edict_t *p,const char *way,unsigned long request,int recovery){
    char place[256];
    place_words(p,place,sizeof(place));
    if(recovery==AW_IX_RECOVERY_FIGHTING)
        say("%s: %s waits: a fight is on that is not the kept fighters' alone, and none of it to fight back now; nothing "
            "of the way is sent while it lasts (%.0f s at most), then the way is chosen again; at %s",verb(),way,
            AW_IX_REST_WAIT,place);
    else say("%s: %s waits: dbg autorest's recovery after the fight is still pending (its settle, its rest asked or "
             "under way); nothing of the way is sent before it settles, then the way is chosen again; at %s",verb(),way,
             place);
    fb_begin();
    fb_rest(p,request);
    fb_again();
}
/* round 5 (aw_interact.h): WAY about to set out while FOE, a fighter the walk does not keep, fights him: nothing of it is
 * sent; the fight back starts as on a walk (fb_fight: dbg fightallhostiles once; a run of it already going, typed or
 * another's, is held for and never ended by the walk), and once it is over the way is chosen afresh from where he
 * stands and asks again: the recovery after it held for, the fighters still at him kept (the one exception: he goes on
 * hurt only while every fighter at him is a kept one) */
static void fb_fight_first(edict_t *p,const char *way,const fb_foe_t *foe){
    usercmd_t none;char place[256];
    memset(&none,0,sizeof(none));   /* no move of the way's this frame: the stage that asked sends nothing after this */
    place_words(p,place,sizeof(place));
    say("%s: %s waits: %s (reference %lu) fights the player %.0f units away (the original's units), not one the walk "
        "keeps; nothing of the way is sent before the fight back, then the way is chosen again; at %s",verb(),way,
        foe->who,foe->r,(double)foe->d,place);
    fb_again();
    fb_fight(p,foe->who,foe->d,foe->r,&none);
}
/* round 3 (aw_interact.h): every way a run sets out asks first, before its key or its command (the teleport, the walk,
 * the way over the map borders, the flight, the Levitate for it, a door's use): 1 it may; 0 nothing of the way was sent:
 * the run ended failed here, as the hold's rule ends a travelling frame, or (round 4) it holds for a recovery still
 * pending (fb_defer; fb.state FB_REST then), or (round 5) it fights back a fighter not kept first (fb_fight_first;
 * FB_FIGHT then), or holds for a fight on it cannot fight back now (fb_defer). A hold's own frames decide for themselves
 * (fb_hold) */
static int fb_sets_out(const char *way){
    aw_ix_fb_view_t v;int why=0,act;unsigned long request=0;edict_t *p=player();fb_foe_t foe;
    if(fb.state!=FB_OFF)return 1;
    fb_set_out_view(&v,&request,NULL,0,&foe);
    act=AW_InteractFightBackStep(&v,&why);
    if(act==AW_IX_FB_START_FIGHT && p && foe.who){fb_fight_first(p,way,&foe);return 0;}
    if(act==AW_IX_FB_START_REST && p){fb_defer(p,way,request,v.recovery);return 0;}
    if(act!=AW_IX_FB_STOP)return 1;
    say("%s: %s does not set out: the player is hurt after dbg autorest's recovery %s",verb(),way,
        why==AW_IX_FB_WHY_FAILED?"a walk gave up on":"that cannot heal him");
    fb_stop(why,FB_OFF,0,0);
    return 0;
}
/* aw_interact.h: the hold for dbg stucktest's watch, and when dbg autorest may ask its rest during a walk */
int AW_InteractFightBack(void){return aw_interact_frame && ix.stage!=IX_OFF && fb.state!=FB_OFF;}
int AW_InteractRestMay(void){return !aw_interact_frame || ix.stage==IX_OFF || fb.state==FB_REST;}
int AW_InteractFightKeeps(unsigned long reference){return AW_InteractFightBack() && fb_kept(reference);}
/* DBG-TP-DOOR-REACH-MISMATCH-74: the player down (player_down) while the run walks, faces or goes round: the stage holds,
 * nothing judged and no aim point tried from the eye near the floor, until he is up (IX_DOWN_WAIT at most); then the
 * stage judges afresh: the walk's and the strafe's stall timers, the face's aim points from the first. 1 while it holds. */
static int down_hold(usercmd_t *cmd){
    double down;
    if(ix.stage!=IX_WALK && ix.stage!=IX_ROUTE && ix.stage!=IX_FACE && ix.stage!=IX_ORBIT && ix.stage!=IX_FAR &&
       ix.stage!=IX_DOOR && ix.stage!=IX_LOCAL && ix.stage!=IX_SIDE && ix.stage!=IX_RECOVER)return 0;
    if(player_down()){
        if(!ix.down_at){
            ix.down_at=realtime;ix.downs++;
            say("%s: the player is down (knocked down or paralysed) while %s: the run waits till he is up",verb(),
                stage_words[ix.stage]);
        }else if(realtime>ix.down_at+IX_DOWN_WAIT){
            fail("interrupted","the player was down (knocked down or paralysed) for %.0f s while %s",IX_DOWN_WAIT,
                 stage_words[ix.stage]);
            return 1;
        }
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        return 1;
    }
    if(!ix.down_at)return 0;
    down=realtime-ix.down_at;ix.down_at=0;
    say("%s: the player is up again after %.1f s: %s afresh",verb(),down,stage_words[ix.stage]);
    /* OPENING-PLAYED-FROM-RESTART-75: a hinged door's crosshair positions from its placed point again */
    if(ix.stage==IX_FACE && ix.hinge_try){if(!ix.measured)here(ix.aim);ix.hinge_try=0;}
    if(ix.stage==IX_FACE)ix.npc_at=ix.npc_tried=0;   /* a person's heights too (dbg npcaim) */
    if(ix.stage==IX_FACE){ix.aim_try=0;stage(IX_FACE);return 1;}   /* the aim points again, from the standing eye */
    ix.stage_at+=down;ix.frames=0;
    if(rd.began!=0)rd.began+=down;   /* WALK-STUCK-NEAREST-ROAD-77: counted here, not again at its plan's end */
    if(ix.stage==IX_DOOR)ix.door_at=realtime;   /* a door in the way: its step judged afresh */
    AW_InteractWalkStart(&ix.walk,realtime);
    if(ix.stage==IX_ORBIT){ix.orb_began+=down;ix.orb_at=realtime;ix.orb_settled=0;}
    if(ix.stage==IX_SIDE){ix.side_began+=down;ix.side_at=realtime;}   /* DBG-INTERACT-FIND-LADDER-75 */
    if(ix.stage==IX_LOCAL)ix.lr_best_at=realtime;   /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: its stall judged afresh */
    if(ix.stage==IX_RECOVER && rv)rv->best_at=realtime;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: the follow's too */
    return 1;
}
/* OPENING-PLAYED-FROM-RESTART-75: a script's message box over the walk (aw_interact.h AW_InteractBoxHold): the stage
 * holds, its keys let go, until the box is answered (AW_IX_BOX_WAIT at most); then every clock of the run moves on by
 * the time held (AW_InteractHold, as for dbg watchpace's turn) and the stage judges afresh. 1 while it holds. */
static int box_hold(usercmd_t *cmd){
    double held;
    int walking=ix.stage==IX_WALK || ix.stage==IX_ROUTE || ix.stage==IX_FAR || ix.stage==IX_DOOR || ix.stage==IX_ORBIT ||
                ix.stage==IX_LOCAL || ix.stage==IX_SIDE || ix.stage==IX_RECOVER;
    if(cls.signon==SIGNONS && !AW_SceneStarting() &&
       AW_InteractBoxHold(walking,AW_InteractScreen(AW_RemoteScreen()),!strcmp(sv.name,ix.scene),!AW_PlayerDead())){
        if(!ix.box_at){
            ix.box_at=realtime;ix.boxes++;
            say("%s: a message box is up while %s: the run waits till it is answered (%.0f s at most), as a player "
                "reads it and presses its button",verb(),stage_words[ix.stage],AW_IX_BOX_WAIT);
        }else if(realtime>ix.box_at+AW_IX_BOX_WAIT){
            fail("interrupted","a message box stayed up %.0f s while %s",AW_IX_BOX_WAIT,stage_words[ix.stage]);
            return 1;
        }
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        return 1;
    }
    if(!ix.box_at)return 0;
    held=realtime-ix.box_at;ix.box_at=0;
    say("%s: the message box was answered after %.1f s: %s goes on",verb(),held,stage_words[ix.stage]);
    AW_InteractHold(held);
    ix.frames=0;
    if(ix.stage==IX_DOOR)ix.door_at=realtime;   /* a door in the way: its step judged afresh */
    AW_InteractWalkStart(&ix.walk,realtime);
    return 1;
}
/* every frame while a run is on (aw_debug.c walkto_move, before the move is sent) */
static void ix_frame(usercmd_t *cmd){
    edict_t *p=player();
    if(!p){if(ix.stage)fail("interrupted","the game ended");return;}
    rd_scene();   /* WALK-STUCK-NEAREST-ROAD-77: before a hold can keep what is of a scene that was left */
    if(fb_hold(cmd))return;   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: attacked: the fight back, then dbg autorest's rest */
    if(down_hold(cmd))return;
    if(box_hold(cmd))return;
    if(rd_hold(p,cmd))return;   /* WALK-STUCK-NEAREST-ROAD-77: a plan over the roads is searched */
    rd_walked(p);
    /* WALK-WEDGED-BALMORA-CAIUS-77: his trail, the places he stood on while the run walked (a back-out's way back);
     * never while a back-out walks it back */
    if(!(ix.bo && ix.stage==IX_LOCAL))AW_PathfindTrailAdd(p);
    switch(ix.stage){
    case IX_KEYS:keys_frame(p);break;
    case IX_WALK:walk_frame(p,cmd);break;
    case IX_TP:tp_frame(p);break;
    case IX_FACE:face_frame(p);break;
    case IX_USED:used_frame(p,cmd);break;
    case IX_ROUTE:route_frame(p,cmd);break;
    case IX_ORBIT:orbit_frame(p,cmd);break;
    case IX_SIDE:side_frame(p,cmd);break;
    case IX_JUMP:jump_frame(p,cmd);break;
    case IX_MAGIC:magic_frame(p,cmd);break;
    case IX_MOVERS:movers_frame(p);break;   /* ROUTE-SWITCH-PRESS-77 */
    case IX_FAR:far_frame(p,cmd);break;
    case IX_DOOR:door_frame(p,cmd);break;
    case IX_LOCAL:local_frame(p,cmd);break;
    case IX_RECOVER:rv_frame(p,cmd);break;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77 */
    case IX_CROSS:cross_frame(p,cmd);break;
    case IX_FLYPLAN:fly_plan_frame(p,cmd);break;
    case IX_FLY:fly_frame(p,cmd);break;
    default:aw_interact_frame=NULL;break;
    }
}

/* ---- the commands ---- */
/* the copy of ID in the scene in play nearest the player, among the first IX_PICK_MAX; 0 none here */
static long pick_here(FILE *f,long base,long size,long first,long count,const char *id,const float *from){
    long k,best=0;aw_tp_place_t r;float local[3],d,bd=0;
    if(count>IX_PICK_MAX)count=IX_PICK_MAX;
    for(k=0;k<count;k++){
        if(!AW_TpIdsPlace(f,base,size,first+k,id,&r))break;
        if(r.map[0]){
            if(strcmp(r.map,sv.name))continue;
            local[0]=(float)r.x;local[1]=(float)r.y;local[2]=(float)r.z;
        }else{
            float g[3];g[0]=(float)r.x;g[1]=(float)r.y;g[2]=(float)r.z;
            if(!AW_SourceToWorld(sv.name,g,local) || !AW_WorldContains(sv.name,local))continue;
        }
        d=(local[0]-from[0])*(local[0]-from[0])+(local[1]-from[1])*(local[1]-from[1])+(local[2]-from[2])*(local[2]-from[2]);
        if(!best || d<bd){best=k+1;bd=d;}
    }
    return best;
}
/* the words name no placement: the run's one done line, with where the player stands */
static void not_found(int use,const char *fmt,...){
    char detail[256],place[256];va_list ap;edict_t *p=player();
    va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    /* DBG-READMAP-ROUTE-77: a waypoint walk's FIND that names nothing here says so as its own line; the walk's one
     * done line follows (wp_find_go) */
    if(wp_find_starting){
        say("goto: find: FAILED: %s: not found: %s; at %s",wp_find_words(),detail,place);
        Q_snprintf(wp_find_why,sizeof(wp_find_why),"not found: %s",detail);wp.find_said=1;
        return;
    }
    if(wp_use_starting){   /* ROUTE-SWITCH-PRESS-77: a USE's the same way (wp_use_go) */
        say("goto: use: FAILED: %s: not found: %s; at %s",wp_use_words(),detail,place);
        Q_snprintf(wp_use_why,sizeof(wp_use_why),"not found: %s",detail);wp.use_said=1;
        return;
    }
    /* MSQ-ASSISTED-LANE-75: this done line names the lane too (the session's: no run started) */
    say("%s: done: failed: not found: %s; at %s%s",use?"interact":"goto",detail,place,
        lane==AW_IX_LANE_ASSISTED?", in the assisted lane (dbg lane)":"");
}
/* DBG-INTERACT-FIND-LADDER-75: the words name a thing of the stats gym's own (AW_GymThing: its box), which no table of
 * placements holds: its row into ROW. 1 it is; 0 it is none of the gym's; -1 it is, and no run starts, said */
static int gym_row(int use,const aw_ix_args_t *a,aw_tp_place_t *row,long *count){
    aw_gym_thing_t g;int k=AW_GymThing(a->reference,a->reference?NULL:a->id,&g);
    if(k==AW_GYM_THING_NONE)return 0;
    if(k==AW_GYM_THING_AWAY){
        not_found(use,"%s is the stats gym's own, there only in a gym visit (dbg gym)",g.id);return -1;
    }
    if(k==AW_GYM_THING_HELD){
        char place[256];edict_t *p=player();
        if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
        say("%s: done: failed: refused: %s: a station of the stats gym runs (dbg gym stop ends it); at %s%s",
            use?"interact":"goto",g.id,place,lane==AW_IX_LANE_ASSISTED?", in the assisted lane (dbg lane)":"");
        return -1;
    }
    if(a->copy>1){not_found(use,"%s has 1 placement, not %ld",g.id,a->copy);return -1;}
    memset(row,0,sizeof(*row));
    Q_snprintf(row->id,sizeof(row->id),"%.31s",g.id);Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);
    row->x=g.at[0];row->y=g.at[1];row->z=g.at[2];
    row->reference=g.reference;row->kind=AW_TPI_CONTAINER;row->layer=IX_LAYER_GYM;*count=1;
    return 1;
}
static void usage(int use){
    say("Usage: dbg %s <record id> [N] [walk|run|tp|auto|fly] [path] [noorbit] [usable]%s | ref <reference> "
        "[walk|run|tp|auto|fly] [path] [noorbit] [usable]%s | stop | status (fly: a levitating player's own flight, no path: straight, up and across "
        "beside the target, rising first beside him, or straight up or down first)",use?"interact":"goto",
        use?" [jump] [magic active|any|NAME]":"",use?" [jump] [magic ...]":"");
    /* DBG-USE-WHEN-FOCUS-75 */
    say("       usable: the walk asks the use key's focus as it goes (within its reach, every %d frames) and ends the "
        "moment it is the target: %s there; never with tp or at a point",AW_IX_USABLE_FRAMES,
        use?"the use":"faced");
    /* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 */
    say("       ref: a placement of tp-ids.lut (any map), else of the map in play's own placements (a static too: a tree, "
        "a rock, a wall; its teleport dbg tp id ref)");
    /* OPENING-HATCH-OUT-OF-REACH-DEV1-76 */
    if(use)say("       the view: turned and tilted onto the target as dbg aim turns it, %d up to %d down (the player's "
               "own range); a target over or under him is used from a floor the use reach and that tilt meet: with path, "
               "the grid route to that floor (up the stairs), never a local route on the floor under it",AW_IX_TILT_UP,
               AW_IX_TILT_DOWN);
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76 */
    say("       drops: with path, a target below that no place on his floor %s (a point: below on another floor): the "
        "local route walks off a ledge to the floor it is %s from, as the player steps off it (no teleport, no "
        "levitation), lands and plans on from there; at most %d a run; a fall whose landing he would not survive (the "
        "game's fall damage from his health, Acrobatics and fatigue; none in god mode) is refused by name",
        use?"can use":"is within reach of",use?"used":"reached",AW_IX_DROPS_MAX);
    /* DBG-INTERACT-FIND-LADDER-75 */
    if(use)say("       jump: when nothing else puts the use key's focus on a target above the eye, up to %d of the player's "
               "own jumps, the focus read in the air (each costs fatigue and trains Acrobatics)",AW_IX_JUMP_TRIES);
    if(use)say("       magic: what he may use of his own when nothing else reaches it (Telekinesis, Levitate; with jump "
               "also Feather, Jump): active (the default) only what runs on him already; any whatever he has, a quarter "
               "of his magicka and the last scroll or potion of a kind kept; NAME only that spell, item, scroll or potion, "
               "again for up to %d",AW_OM_NAMES);
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 */
    say("       attacked on the way: the walk holds and the player fights back as dbg fightallhostiles once fights (a "
        "fighter within %.0f of the original's units); with dbg autorest on, then its rest until healed; then the walk "
        "goes on from where he stands. A fighter still fighting after its fight back is not fought again on that walk",
        (double)AW_IX_FIGHT_RANGE);
    if(!use)say("       dbg goto point X Y Z [walk|run] [path]: a place, no object (outdoors the original's global units, "
                "the debug HUD's global; in a room its local), walked to from where the player stands, never a "
                "teleport; path: over the path grid and the local route round what is in the way");
    if(!use)say("       dbg goto route [walk|run] [path] X Y Z [X Y Z ...]: up to %d points walked one after the other, "
                "each from where the last one ended; one done line, at the last point or the point not reached",
                AW_IX_ROUTE_POINTS);
    /* DBG-READMAP-ROUTE-77 */
    if(!use)say("       dbg goto waypoint FILE [walk|run] [path] [from N] [to M] [reverse] [resume]: the points of "
                "awdbg/waypoints/FILE.awpoint (AWPOINT 1, EXTERIOR or INTERIOR \"MAP\", then X Y Z a line) walked as a "
                "route, %d read from the file at a time, every point by its number in the file; the whole file is "
                "checked first (a bad line: refused by its number, nothing walked); one done line, a failed one names "
                "the point (from N or resume walks on from it); never a teleport",AW_IX_ROUTE_POINTS);
    /* WAYPOINT-LIST-CONSOLE-OVERFLOW-77 */
    if(!use)say("       dbg goto waypoint list [WORD ...] [N]: the route index, %d routes a page, N the page (1 the first); "
                "WORD: only the routes whose title, ends, file's name or places passed hold it, case not counted; the "
                "last line names the next page's command",AW_WAYPOINT_LIST_PAGE);
}
static void status(void){
    if(!ix.stage){say("%s: nothing runs",verb());return;}
    say("%s: %s, %s (%s, reference %lu), %ld s since it started (%s%s%s%s%s)",verb(),stage_words[ix.stage],ix.label,
        ix.spot?"a point":kind_word(ix.kind),ix.reference,(long)(realtime-ix.started),AW_InteractHowName(ix.how),ix.path?", path":"",
        ix.noorbit?", noorbit":"",ix.jump?", jump":"",ix.lane==AW_IX_LANE_ASSISTED?", assisted lane":"");   /* MSQ-ASSISTED-LANE-75 */
    if(ix.jump)say("%s: jump: %d of %d made",verb(),ix.jumps,AW_IX_JUMP_TRIES*(ix.jump_base?2:1));
    if(ix.use)say("%s: own magic: %s%s%s",verb(),AW_OwnMagicPolicyWord(ix.magic.policy),ix.mg_said[0]?", used: ":"",
                  ix.mg_said);
    if(ix.stage==IX_ROUTE)say("%s: route point %d of %d, %d side step%s, %d time%s round",verb(),ix.leg+1,ix.legs,
                              ix.sidesteps,ix.sidesteps==1?"":"s",ix.retries,ix.retries==1?"":"s");
    /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 */
    if(ix.lr_used)say("%s: local route: %d plan%s (%ld probes), %d re-plan%s, %d failed approach%s; %s",verb(),
                      ix.lr_plans,ix.lr_plans==1?"":"s",ix.lr_traces,ix.lr_replans,ix.lr_replans==1?"":"s",ix.lr_fails,
                      ix.lr_fails==1?"":"es",ix.stage==IX_LOCAL?ix.bo==1?"a back-out: its way back searched":
                      ix.bo==2?"a back-out: walking back along his trail":ix.lr_searching?"searching":
                      ix.lr_falling==IX_DROP_AIR?"in the air off a drop":ix.lr_falling==IX_DROP_STEP?
                      "walking off a ledge":"following it":"done");
    if(rd.plan)say("%s: roads: a plan over the roads that passed in play is searched, %d frames so far, %ld bytes",verb(),
                   rd.plan->frames,rd.bytes);   /* WALK-STUCK-NEAREST-ROAD-77 */
    /* GOTO-NO-DROP-TO-LOWER-FLOOR-76 */
    if(ix.lr_drop || ix.lr_drops)say("%s: drops: %d taken (at most %d a run), %s",verb(),ix.lr_drops,AW_IX_DROPS_MAX,
                                     ix.lr_drop_route>=0 && ix.stage==IX_LOCAL?"the route followed has one":ix.lr_drop?
                                     "the plans take them":"the plans take none");
    if(rt.r.points && wp.on){   /* DBG-READMAP-ROUTE-77: the point walked to, the way, and the last one's notes */
        say("%s: dbg goto waypoint, %s: to point %d of %d, walking points %d to %d%s: %d after this one",verb(),
            wp_route(),wp_number(rt.point),wp.total,wp.first,wp.last,wp.step<0?" (reverse)":"",
            (wp.last-wp_number(rt.point))*wp.step);
        say("%s: followground on (%s): each point judged where he stands%s",verb(),ground_words(),
            wp.swim?"; this one under the water: swim, at its surface":"");
        if(wp.find)say("%s: find: %s after its last point%s",verb(),wp_find_words(),wp.finding?": walking to it now":"");
        /* ROUTE-SWITCH-PRESS-77: a USE being used before the point after the last one reached */
        if(wp.use_run)say("%s: use: %s before point %d of %d: %s",verb(),wp_use_words(),wp_number(rt.point+1),wp.total,
                          wp.use_run==2?"used, waiting for what it set going to stand still":"walking to it and using it");
        if(wp.noted)wp_notes(wp.noted,wp.noted_point);
    }
    else if(rt.r.points)say("%s: dbg goto route: point %d of %d",verb(),rt.point,rt.r.points);
    if(ix.plans>1 || ix.crossings || ix.far)
        say("%s: %d plan%s, %d map border%s walked over%s%s%s",verb(),ix.plans,ix.plans==1?"":"s",ix.crossings,
            ix.crossings==1?"":"s",ix.crossings?" (":"",ix.cross_path,ix.crossings?")":"");
    if(ix.stage==IX_ORBIT)say("%s: orbit ring %d of %d, %d stand%s reached, %d crosshair position%s tried, %ld of %ld s",
                              verb(),ix.orbit.ring+1,ix.orbit.rings,ix.orbit.stands,ix.orbit.stands==1?"":"s",ix.orb_tries,
                              ix.orb_tries==1?"":"s",(long)(realtime-ix.orb_began),(long)AW_IX_ORBIT_SECONDS);
    if(ix.stage==IX_SIDE)say("%s: half round: %d to the right and %d to the left reached, %d crosshair position%s tried, "
                             "%ld of %ld s",verb(),ix.side_right,ix.side_left,ix.side_tries,ix.side_tries==1?"":"s",
                             (long)(realtime-ix.side_began),(long)AW_IX_SIDE_SECONDS);
    if(ix.stage==IX_FLY){edict_t *p=player();if(p)fly_say(p,"status");}
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 */
    if(fb.state || fb.w.fights || fb.w.rests)
        say("%s: attacked on the way: %s; %d fight%s fought back (%d killed, %d failed), %d rest%s held for, %d fighter%s "
            "kept",verb(),fb.state==FB_FIGHT?"holding: the player fights back":fb.state==FB_REST?
            "holding for dbg autorest's rest":"walking",fb.w.fights,fb.w.fights==1?"":"s",fb.w.kills,fb.w.fails,
            fb.w.rests,fb.w.rests==1?"":"s",fb.w.k.n,fb.w.k.n==1?"":"s");
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: reference A->reference, which the id table does not hold (WHY, its words), among
 * the map in play's own placements (aw_tpplaces.c AW_TpMapRow: a live person or creature of the scene with it, else the
 * map's CHIM placement: a static, a tree, a rock, a wall, which the table leaves out): its row into ROW, said. 0, said,
 * when the map in play places none either; a placement in another map is reached only through the table. */
static int map_row(int use,aw_ix_args_t *a,aw_tp_place_t *row,long *count,const char *why){
    char words[192];
    if(AW_TpMapRow(a->reference,row,words,sizeof(words))){
        a->copy=1;*count=1;
        say("%s: reference %lu %s: %s",use?"interact":"goto",a->reference,why,words);
        return 1;
    }
    not_found(use,"reference %lu %s, %s",a->reference,why,words);
    return 0;
}
/* the placement the words name in the id table (dbg tp id's), its row into ROW and the id's placements into *COUNT; A's
 * copy set to the one found; a reference the table does not hold, the map in play's own (map_row). 0, said, when there
 * is none */
static int find_row(int use,aw_ix_args_t *a,edict_t *p,aw_tp_place_t *row,long *count){
    char named[AW_TP_ID],why[64];FILE *f=NULL;long size,base,first=-1,n;int k;
    if((k=gym_row(use,a,row,count))!=0){a->copy=1;return k>0;}
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size<AW_TPI_HEADER || !f){
        if(f)fclose(f);
        Q_snprintf(why,sizeof(why),"is in no table (%s is not on this disk)",ids_path);
        if(a->reference)return map_row(use,a,row,count,why);
        not_found(use,"%s is not on this disk",ids_path);return 0;
    }
    base=ftell(f);
    if(a->reference){
        n=AW_InteractRefFind(f,base,size,a->reference,named,&first,count);
        if(n<0 && AW_InteractRefOther(a->reference)!=a->reference)
            n=AW_InteractRefFind(f,base,size,AW_InteractRefOther(a->reference),named,&first,count);
        if(n<0){
            fclose(f);
            Q_snprintf(why,sizeof(why),"is no placement of %s",ids_path);
            return map_row(use,a,row,count,why);
        }
        a->copy=n-first+1;
    }else{
        first=AW_TpIdsFind(f,base,size,a->id,count,named);
        if(first<0){fclose(f);not_found(use,"no placed %s",a->id);return 0;}
        if(a->copy>*count){fclose(f);not_found(use,"%s has %ld placements, not %ld",named,*count,a->copy);return 0;}
        if(!a->copy && *count>1){
            float from[3];VectorCopy(p->v.origin,from);
            if(!(a->copy=pick_here(f,base,size,first,*count,named,from))){
                fclose(f);
                not_found(use,"%s has %ld placements, none in the scene in play; give N (dbg tp id %s lists them)",named,
                          *count,named);
                return 0;
            }
        }
        if(!a->copy)a->copy=1;
    }
    k=AW_TpIdsPlace(f,base,size,first+a->copy-1,named,row);
    fclose(f);
    if(!k){not_found(use,"%s is unreadable",ids_path);return 0;}
    return 1;
}
/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: dbg goto point X Y Z as a row of its own: no id, no reference, no kind (ix.spot).
 * Outdoors (the player in the open world) X Y Z are the original's global units, as dbg goto keeps a target placed
 * outdoors (the debug HUD's "global"); in a room the room's own (the HUD's "local"), its map the scene in play. Then
 * the stages of a walk: KEYS, over the path grid with path, over the map borders outdoors, the WALK stage's spot_frame */
static void point_row(const aw_ix_args_t *a,aw_tp_place_t *row){
    memset(row,0,sizeof(*row));
    row->kind=-1;row->layer=-1;
    row->x=(long)a->at[0];row->y=(long)a->at[1];row->z=(long)a->at[2];
    if(!outdoors())Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);
}
static void route_command(void);
static void waypoint_command(void);
/* WALK-STUCK-NEAREST-ROAD-77: dbg goto roads [names|stuck [on|off|true|false|1|0|status] | status] (THE ROADS, THE STUCK
 * WALK); alone, the settings now, and with no run on both tables opened and held against each other. A run that found none
 * asks no more this session; asked here by hand the answer is a new one, for the runs from now on too. Nothing saves the
 * settings: the game always starts with them off */
static void roads_command(void){
    int n=Cmd_Argc(),stuck=n>2 && !Q_strcasecmp(Cmd_Argv(2),(char *)"stuck"),
        on=n==2 || (n==3 && !Q_strcasecmp(Cmd_Argv(2),(char *)"status"))?2:
        n<5 && (stuck || !Q_strcasecmp(Cmd_Argv(2),(char *)"names"))?(n==3?2:AW_InteractSwitchWord(Cmd_Argv(3))):-1;
    if(on<0){
        say("Usage: dbg goto roads [names|stuck [on|off|true|false|1|0|status] | status]: what a goto or interact walk with the "
            "word path does with the roads that passed in play; alone, the settings now");
        return;
    }
    if(on<2 && stuck)rd_stuck_on=on;
    else if(on<2)rd_names_on=on;
    say("goto: roads: stuck %s: %s; not saved",rd_stuck_on?"on":"off (the default)",rd_stuck_on?"a walk that would end outdoors "
        "blocked, before a ledge or on another floor goes to the nearest road that passed in play and leads to its target, and "
        "on over the roads":
        "a walk that is blocked ends there");
    say("goto: roads: names %s: %s; not saved",rd_names_on?"on":"off (the default)",rd_names_on?"a plan over the roads that "
        "passed in play tells the routes it uses, in order, each with its points and which way its walk went":
        "a plan over the roads that passed in play tells its lengths alone");
    if(n>2 && Q_strcasecmp(Cmd_Argv(2),(char *)"status"))return;
    if(ix.stage){say("goto: roads: the tables are not looked at while a run is on");return;}
    if(rd_open())
        say("goto: roads: the tables belong together: route-roads.lut, %ld places of %ld roads; route-stretches.lut, %ld routes",
            rd.roads.t.places,rd.roads.t.stretches,rd.pair.routes);
    rd_reset();
}
static void command(int use){
    char *words[16];long count=0;int k,next=rt.next;aw_ix_args_t a;
    aw_tp_place_t row;edict_t *p=player();
    rt.next=0;   /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: 1 only for a route's own next point (route_next) */
    if(!use && Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),(char *)"route")){route_command();return;}
    if(!use && Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),(char *)"waypoint")){waypoint_command();return;}
    if(!use && Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),(char *)"roads")){roads_command();return;}
    for(k=0;k+1<Cmd_Argc() && k<16;k++)words[k]=Cmd_Argv(k+1);
    if(!AW_InteractArgs(k,words,&a)){usage(use);return;}
    if(a.verb==AW_IX_STATUS){status();return;}
    if(a.verb==AW_IX_STOP){
        if(ix.stage)fail("interrupted","stopped by dbg %s stop",use?"interact":"goto");
        else say("%s: nothing runs",use?"interact":"goto");
        return;
    }
    if(a.point && use){say("interact: a point has nothing to use; dbg goto point X Y Z walks to it");return;}
    /* DBG-INTERACT-FIND-LADDER-75: a goto ends at the face and uses nothing: the jump's focus would be read for nobody */
    if(a.jump && !use){say("goto: jump is dbg interact's (a goto uses nothing at its end): dbg interact ... jump");return;}
    if(a.magic_said && !use){
        say("goto: magic is dbg interact's (a goto uses nothing at its end): dbg interact ... magic");return;
    }
    if(!p){say("%s: start a game first",use?"interact":"goto");return;}
    if(ix.stage)fail("interrupted","a new dbg %s took its place",use?"interact":"goto");
    if(!next){rt.r.points=0;wp.on=0;}   /* a run of its own: no route goes on after it */
    if(a.point){point_row(&a,&row);count=1;}
    else if(!find_row(use,&a,p,&row,&count))return;
    /* DBG-READMAP-ROUTE-77: a waypoint walk's FIND takes a person (npc) or a door, never another kind of the same id */
    if(next && wp.on && wp.finding && row.kind!=(wp.find==AW_WAYPOINT_FIND_DOOR?AW_TPI_DOOR:AW_TPI_PERSON)){
        char at[256];place_words(p,at,sizeof(at));
        say("goto: find: REFUSED: %s: reference %lu (%s) is a %s, not a %s; nothing walked; at %s",wp_find_words(),
            row.reference,row.id,kind_word(row.kind),wp.find==AW_WAYPOINT_FIND_DOOR?"door":"person",at);
        Q_snprintf(wp_find_why,sizeof(wp_find_why),"refused: reference %lu is a %s",row.reference,kind_word(row.kind));
        wp.find_said=1;
        return;
    }
    /* ROUTE-SWITCH-PRESS-77: a waypoint walk's USE takes an activator (a switch, a lever), never another kind */
    if(next && wp.on && wp.use_run==1 && row.kind!=AW_TPI_ACTIVATOR){
        char at[256];place_words(p,at,sizeof(at));
        say("goto: use: REFUSED: %s: reference %lu (%s) is a %s, not an activator; nothing used; at %s",wp_use_words(),
            row.reference,row.id,kind_word(row.kind),at);
        Q_snprintf(wp_use_why,sizeof(wp_use_why),"refused: reference %lu is a %s",row.reference,kind_word(row.kind));
        wp.use_said=1;
        return;
    }
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: no hold outlives its run; a walk of its own starts its counts and keeps none */
    fb_off();fb.run_was=0;fb.e0=fb.k0=fb.f0=0;
    memset(&fb.over,0,sizeof(fb.over));   /* round 3: the fighter the kept list had no room for is the run's own */
    if(!next)memset(&fb.w,0,sizeof(fb.w));
    memset(&ix,0,sizeof(ix));
    AW_PathfindLeaveOutClear();
    rv_reset();   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: a new run owes a new point: no tries yet */
    if(!next)AW_PathfindFailsAge();   /* a walk of its own; a route's points, its FIND and its USEs are one walk, aged once
                                       * where the route is taken (route_command, waypoint_command) */
    rd_reset();   /* WALK-STUCK-NEAREST-ROAD-77: and it has asked for no roads yet */
    ix.lr_drop_route=-1;AW_PathfindLocalDrops(0,0,0,0);   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: no drop until planned */
    ix.use=use;ix.how=a.how;ix.kind=row.kind;ix.layer=row.layer;ix.reference=row.reference;ix.path=a.path;
    ix.noorbit=a.noorbit;ix.jump=a.jump;ix.magic=a.magic;
    ix.usable=a.usable;   /* DBG-USE-WHEN-FOCUS-75 */
    ix.lane=lane;   /* MSQ-ASSISTED-LANE-75: dbg lane's lane now, kept to the run's end */
    ix.npc_heights=npc_aim;   /* DBG-INTERACT-FIND-LADDER-75: dbg npcaim's setting now, kept the same way */
    ix.gym=!a.point && row.layer==IX_LAYER_GYM;
    ix.maprow=!a.point && (row.flags&AW_TP_MAPROW)!=0;   /* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 */
    /* DBG-INTERACT-FIND-LADDER-75: dbg tp does not know the gym's box, so nothing falls back on it: auto is a walk, and
     * the assisted lane, whose teleport would end the run "not reached" where the walk's own reason belongs, is left */
    if(ix.gym){ix.lane=AW_IX_LANE_HONEST;if(a.how==AW_IX_AUTO)ix.how=AW_IX_WALK;}
    ix.being=row.kind==AW_TPI_PERSON || row.kind==AW_TPI_CREATURE;
    ix.copy=a.copy;ix.copies=count;ix.disposition=-1;
    memcpy(ix.id,row.id,sizeof(ix.id));memcpy(ix.map,row.map,sizeof(ix.map));
    ix.point[0]=(float)row.x;ix.point[1]=(float)row.y;ix.point[2]=(float)row.z;
    ix.spot=a.point;
    if(ix.spot)VectorCopy(a.at,ix.point);   /* its numbers as given, fractions kept */
    /* AWPOINT-FOLLOWGROUND-77: a waypoint walk's point follows the ground: judged at his own height, swum to at the
     * water's surface when its place is under it */
    if(ix.spot && next && wp.on && !wp.finding){ix.ground=1;ix.swim=wp.swim;}
    /* DBG-READMAP-ROUTE-77, found in a v0.0.76 run's log: up to v0.0.77-dev1 the "else" below belonged to the route's
     * test, so a plain dbg goto point X Y Z had its label written over with the record id, empty for a point, and
     * every line of its walk named nothing ("goto: done: reached:  (walked ...") */
    if(ix.spot){
        Q_snprintf(ix.label,sizeof(ix.label),"point %ld %ld %ld",row.x,row.y,row.z);
        if(rt.r.points && wp.on)   /* a waypoint walk: the point's number in its file */
            Q_snprintf(ix.label+strlen(ix.label),sizeof(ix.label)-strlen(ix.label)," (waypoint %d of %d%s)",
                       wp_number(rt.point),wp.total,ix.swim?", swim":"");
        else if(rt.r.points)   /* the done line names the route's point (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75) */
            Q_snprintf(ix.label+strlen(ix.label),sizeof(ix.label)-strlen(ix.label)," (route point %d of %d)",rt.point,
                       rt.r.points);
    }
    else if(count>1)Q_snprintf(ix.label,sizeof(ix.label),"%s (%ld of %ld)",row.id,ix.copy,count);
    else Q_snprintf(ix.label,sizeof(ix.label),"%s",row.id);
    ix.started=realtime;
    /* MSQ-ASSISTED-LANE-75: each start line ends with the lane when it is the assisted one (lane_words) */
    if(ix.spot)say("%s: start: %s, %s%s%s; by %s%s",verb(),ix.label,ix.map[0]?"map ":"Exterior, global units",ix.map,
                   ix.map[0]?" (Interior, its local units)":"",ix.path?ix.how==AW_IX_RUN?"run over the path grid":
                   "walk over the path grid":AW_InteractHowName(ix.how),lane_words());
    else if(ix.map[0])say("%s: start: %s %s, reference %lu, %s, map %s (Interior) at %ld %ld %ld; by %s%s",verb(),
                     kind_word(ix.kind),ix.label,ix.reference,layer_word(ix.layer),ix.map,row.x,row.y,row.z,
                     ix.path?ix.how==AW_IX_RUN?"run over the path grid":ix.how==AW_IX_AUTO?
                     "auto, over the path grid":"walk over the path grid":AW_InteractHowName(ix.how),lane_words());
    else say("%s: start: %s %s, reference %lu, %s, Exterior cell %ld,%ld at global %ld %ld %ld; by %s%s",verb(),
             kind_word(ix.kind),ix.label,ix.reference,layer_word(ix.layer),(long)floor(row.x/8192.0),
             (long)floor(row.y/8192.0),row.x,row.y,row.z,ix.path?ix.how==AW_IX_RUN?"run over the path grid":
             ix.how==AW_IX_AUTO?"auto, over the path grid":"walk over the path grid":AW_InteractHowName(ix.how),
             lane_words());
    /* DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75: a person or creature a script moved (PositionCell: Caius Cosades'
     * orders put Mehra Milo in the Ministry of Truth's Holding Cells) is sought where its change row puts it, never at
     * its placement: in the scene in play, the edict of its reference; anywhere else the run ends, with no walk to its
     * placement and no teleport (aw_interact_rules.c AW_InteractMovedTarget) */
    if(ix.being){
        long room=0;unsigned long other=AW_InteractRefOther(ix.reference);int i,moved,alive;edict_t *e,*found=NULL;
        vec3_t g={0,0,0};
        moved=AW_ActorsMovedPlace((unsigned)ix.reference,&room) ||
              (other!=ix.reference && AW_ActorsMovedPlace((unsigned)other,&room));
        for(i=1;moved && !found && i<sv.num_edicts;i++){
            e=EDICT_NUM(i);
            if(live_actor(e) && (edict_ref(e)==ix.reference || edict_ref(e)==other))found=e;
        }
        alive=found && (room || AW_WorldToSource(sv.name,found->v.origin,g));
        switch(AW_InteractMovedTarget(ix.being,moved,room,AW_ActorsRoom(),alive)){
        case AW_IX_MOVED_HERE:
            if(room){Q_snprintf(ix.map,sizeof(ix.map),"%s",sv.name);VectorCopy(found->v.origin,ix.point);}
            else{ix.map[0]=0;VectorCopy(g,ix.point);}
            ix.edict=NUM_FOR_EDICT(found);
            say("%s: %s was moved by a script: sought where it stands now, in the scene in play (%s) at local %ld %ld "
                "%ld; its placement is not used",verb(),ix.label,sv.name,(long)found->v.origin[0],
                (long)found->v.origin[1],(long)found->v.origin[2]);
            break;
        case AW_IX_MOVED_GONE:
            fail("missing reference","was moved by a script into the scene in play (%s) and is not alive in it now; its "
                 "placement is not used",sv.name);
            return;
        case AW_IX_MOVED_AWAY:
            if(room)fail("not reached","was moved by a script to room %ld, not the scene in play (%s); its placement is "
                         "not used and nothing teleports",room,sv.name);
            else fail("not reached","was moved by a script outdoors, not the scene in play (%s); its placement is not "
                      "used and nothing teleports",sv.name);
            return;
        default:break;
        }
    }
    stage(IX_KEYS);
    aw_interact_frame=ix_frame;
}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: dbg goto route [walk|run] [path] X Y Z [X Y Z ...]: the points kept, the first one
 * walked to as dbg goto point walks it; each one reached starts the next from there (finish), the last one's or the
 * first not reached's line is the run's one done line */
static void route_command(void){
    char *words[AW_IX_ROUTE_WORDS],list[AW_IX_ROUTE_POINTS*40];int k,n=Cmd_Argc()-1;aw_ix_route_t r;
    if(n>AW_IX_ROUTE_WORDS){say("goto: a route of at most %d points on one line",AW_IX_ROUTE_POINTS);usage(0);return;}
    for(k=0;k<n;k++)words[k]=Cmd_Argv(k+1);
    if(!AW_InteractRouteArgs(n,words,&r)){usage(0);return;}
    if(!player()){say("goto: start a game first");return;}
    if(ix.stage)fail("interrupted","a new dbg goto took its place");
    rt.r=r;rt.point=0;rt.teleported=0;wp.on=0;
    AW_PathfindFailsAge();   /* a new walk: the stops so far are an earlier one's; its points age nothing (command) */
    for(list[0]=0,k=0;k<r.points;k++)
        Q_snprintf(list+strlen(list),(int)sizeof(list)-(int)strlen(list),"%s%ld %ld %ld",k?", ":"",(long)r.at[k][0],
                   (long)r.at[k][1],(long)r.at[k][2]);
    say("goto: route: %d point%s by %s%s, each walked from where the last one ended: %s",r.points,
        r.points==1?"":"s",r.how==AW_IX_RUN?"run":"walk",r.path?", path":"",list);
    route_next();
}
/* the route's next point: dbg goto point X Y Z [run] [path], as typed (its numbers kept to three places) */
static int wp_leg(int first,char *why,int size);
/* AWPOINT-FOLLOWGROUND-77: the water's surface where a waypoint walk goes, in its points' units: outdoors 0 (global),
 * in a room with the water flag its level (local); 0 none */
static int waypoint_surface(float *z){
    if(!wp.interior){*z=0;return 1;}
    return AW_MwscriptRoomWaterZ(z);
}
static void route_next(void){
    char line[160],why[200];const float *at;float z,surface;
    /* DBG-READMAP-ROUTE-77: a waypoint walk's next leg, read from its file (checked again as it is read) */
    if(rt.point>=rt.r.points && wp_more() && !wp_leg(wp_number(rt.r.points)+wp.step,why,sizeof(why))){
        say("goto: done: failed: refused: waypoint %s: %s; walked to point %d of %d; nothing more walked; from %d or "
            "resume walks on from there",wp_route(),why,wp_number(rt.r.points),wp.total,wp_number(rt.r.points)+wp.step);
        Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
        wp_failed.point=wp_number(rt.r.points)+wp.step;wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=0;
        done_said("failed: refused");
        rt.r.points=0;wp.on=0;
        return;
    }
    if(rt.point>=rt.r.points){rt.r.points=0;wp.on=0;return;}
    if(wp.on && wp_use_go())return;   /* ROUTE-SWITCH-PRESS-77: the point's USE lines first, one at a time */
    at=rt.r.at[rt.point++];
    if(wp.on){   /* ROUTE-WALK-DETOUR-LEAVES-LINE-77: the leg drawn from the point before to this one */
        VectorCopy(wp.leg_to,wp.leg_from);wp.leg_from_ok=wp.leg_to_ok;VectorCopy(at,wp.leg_to);wp.leg_to_ok=1;
    }
    /* AWPOINT-FOLLOWGROUND-77: a waypoint point drawn under the water is walked to at its surface: outdoors the sea's
     * (the original's level 0, global units: aw_water.h), in a room its own level (its cell's record, as its scripts
     * moved it; the room's local units); the swim holds that depth (sv_user.c SV_WaterMove: no sink when idle) */
    z=at[2];wp.swim=0;
    if(wp.on && waypoint_surface(&surface) && at[2]<surface){z=surface;wp.swim=1;}
    Q_snprintf(line,sizeof(line),"aw_goto point %.3f %.3f %.3f %s%s",at[0],at[1],z,rt.r.how==AW_IX_RUN?"run":"walk",
               rt.r.path?" path":"");
    Cmd_TokenizeString(line);
    rt.next=1;
    command(0);
    if(!ix.stage && rt.r.points){   /* refused before it started (no game, its words): the route's end, by name */
        if(wp.on){
            say("goto: done: failed: not reached: waypoint %d of %d of %s (%s) did not start; from %d or resume walks on "
                "from there",wp_number(rt.point),wp.total,wp_route(),line+8,wp_number(rt.point));
            Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
            wp_failed.point=wp_number(rt.point);wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=0;
        }else say("goto: done: failed: not reached: route point %d of %d (%s) did not start",rt.point,rt.r.points,line+8);
        done_said("failed: not reached");
        rt.r.points=0;wp.on=0;
    }
}
/* DBG-READMAP-ROUTE-77: a waypoint walk's FIND, once its last point is reached: a goto of the person or door by its
 * reference or record id (the copy in the scene in play, as dbg goto picks it), by the walk's way, path when the walk
 * took it, usable (it ends where the use key's focus is it, in use reach). Never a teleport or a forced target. What
 * it found is said apart (goto: find: found / REFUSED / FAILED), then the walk's one done line */
static void wp_find_go(void){
    char line[200],place[256];edict_t *p=player();
    wp.finding=1;wp.find_said=0;wp_find_why[0]=0;
    if(wp.find_ref)Q_snprintf(line,sizeof(line),"aw_goto ref %lu %s%s usable",wp.find_ref,
                              rt.r.how==AW_IX_RUN?"run":"walk",rt.r.path?" path":"");
    else Q_snprintf(line,sizeof(line),"aw_goto \"%s\" %s%s usable",wp.find_id,rt.r.how==AW_IX_RUN?"run":"walk",
                    rt.r.path?" path":"");
    say("goto: find: %s after point %d of %d of %s: %s",wp_find_words(),wp_number(rt.point?rt.point:1),wp.total,
        wp_route(),line+8);
    Cmd_TokenizeString(line);
    rt.next=1;
    wp_find_starting=1;command(0);wp_find_starting=0;
    if(ix.stage || !rt.r.points)return;   /* its walk runs (finish says the rest), or it ended already */
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    if(!wp.find_said)say("goto: find: FAILED: %s: did not start (%s); at %s",wp_find_words(),line+8,place);
    say("goto: done: failed: %s: %s %s; at %s; %s; route waypoint %s, points %d to %d%s, find %s, its points all "
        "reached: resume walks the FIND again%s",strncmp(wp_find_why,"refused",7)?"not found":"refused",
        wp_find_words(),wp_find_why[0]?wp_find_why:"did not start",place,run_kind(),wp_route(),wp.first,wp.last,
        wp.step<0?" (reverse)":"",wp_find_words(),lane_words());
    Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
    wp_failed.point=wp_number(rt.point?rt.point:1);wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=1;
    done_said(strncmp(wp_find_why,"refused",7)?"failed: not found":"failed: refused");
    rt.r.points=0;wp.on=0;
}
/* ROUTE-SWITCH-PRESS-77: the USE lines before the leg's next point (rt.point+1), one a call: the file's next one read
 * from where the last ended (its words checked again as the first read checked them), its activator walked to and used
 * with the player's use key as dbg interact ref N (or "ID") uses it, by the walk's way and path when the walk took it
 * (never the console's Activate, never a teleport). Its end is finish's: used, the wait for what it set going
 * (movers_frame), then route_next again; not, the walk's one done line. 1 a USE started (or the walk ended on it),
 * 0 none is left before that point */
static int wp_use_go(void){
    char line[AW_WAYPOINT_LINE+4],uline[200],place[256],why[200];long xyz[3],pos;aw_waypoint_read_t w;FILE *f;
    int slot=rt.point,said=-1;edict_t *p=player();
    if(slot<0 || slot>=AW_IX_ROUTE_POINTS || !wp.use_n[slot])return 0;
    if(wp.use_slot!=slot){wp.use_slot=slot;wp.use_pos=wp.use_at[slot];}
    /* the next USE line from use_pos: a comment or a blank line passed over, as the first read passed them */
    pos=wp.use_pos;why[0]=0;
    if((f=fopen(wp.path,"rb"))!=NULL){
        if(!fseek(f,pos,SEEK_SET)){
            AW_WaypointReadBegin(&w);w.stage=2;w.points=1;   /* among the points: a USE belongs to the one after it */
            while(fgets(line,sizeof(line),f)){
                pos+=(long)strlen(line);
                if((said=AW_WaypointReadLine(&w,line,xyz,NULL,why,sizeof(why)))!=0)break;
            }
        }
        fclose(f);
    }
    if(said!=3){
        if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
        say("goto: done: failed: refused: waypoint %s: the file changed since it was checked (no USE line where its "
            "point %d's was%s%s); at %s; nothing more walked; from %d or resume walks on from there",wp_route(),
            wp_number(rt.point+1),why[0]?": ":"",why,place,wp_number(rt.point+1));
        Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
        wp_failed.point=wp_number(rt.point+1);wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=0;
        done_said("failed: refused");
        rt.r.points=0;wp.on=0;wp.use_run=0;
        return 1;
    }
    wp.use_pos=pos;wp.use_n[slot]--;
    wp.use_ref=w.use_ref;Q_snprintf(wp.use_id,sizeof(wp.use_id),"%s",w.use_id);
    if(wp.use_ref)Q_snprintf(uline,sizeof(uline),"aw_interact ref %lu %s%s",wp.use_ref,rt.r.how==AW_IX_RUN?"run":"walk",
                             rt.r.path?" path":"");
    else Q_snprintf(uline,sizeof(uline),"aw_interact \"%s\" %s%s",wp.use_id,rt.r.how==AW_IX_RUN?"run":"walk",
                    rt.r.path?" path":"");
    say("goto: use: %s before point %d of %d of %s: %s",wp_use_words(),wp_number(rt.point+1),wp.total,wp_route(),
        uline+12);
    Cmd_TokenizeString(uline);
    rt.next=1;wp.use_run=1;wp.use_said=0;wp_use_why[0]=0;
    wp_use_starting=1;command(1);wp_use_starting=0;
    if(ix.stage || !rt.r.points)return 1;   /* its interact runs (finish says the rest), or the walk ended already */
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    if(!wp.use_said)say("goto: use: FAILED: %s: did not start (%s); at %s",wp_use_words(),uline+12,place);
    say("goto: done: failed: %s: use %s before point %d of %d: %s; at %s; %s; route waypoint %s, points %d to %d%s%s%s, "
        "from %d or resume walks on from there%s",strncmp(wp_use_why,"refused",7)?"not found":"refused",wp_use_words(),
        wp_number(rt.point+1),wp.total,wp_use_why[0]?wp_use_why:"did not start",place,run_kind(),wp_route(),wp.first,
        wp.last,wp.step<0?" (reverse)":"",wp.find?", find ":"",wp.find?wp_find_words():"",wp_number(rt.point+1),
        lane_words());
    Q_snprintf(wp_failed.name,sizeof(wp_failed.name),"%s",wp.name);
    wp_failed.point=wp_number(rt.point+1);wp_failed.step=wp.step;wp_failed.last=wp.last;wp_failed.find=0;
    done_said(strncmp(wp_use_why,"refused",7)?"failed: not found":"failed: refused");
    rt.r.points=0;wp.on=0;wp.use_run=0;
    return 1;
}
/* ROUTE-SWITCH-PRESS-77: a waypoint walk's USE set its switch's movers going (finish): the player stands while they
 * move. Once no scripted mover has moved for IX_MOVERS_STILL s of the game's time (each frame counted at most
 * AW_IX_FRAME_CAP, as the use's watch counts it; a dbg watchpace turn or a message box held apart by ix.watch_last),
 * or after IX_MOVERS_WAIT s all the same, the walk goes on: its next USE or the point. AW_MoverMotion counts every
 * scripted move of a mover in the game, so a mover elsewhere that never stands still makes the wait its whole time */
static void movers_frame(edict_t *p){
    unsigned long m=AW_MoverMotion();double step;char place[256];int still,slot=rt.point;
    step=AW_InteractWatchStep(realtime-ix.watch_last);ix.watch_last=realtime;
    wp.use_waited+=step;
    if(m!=wp.use_motion){wp.use_motion=m;wp.use_quiet=0;}else wp.use_quiet+=step;
    still=wp.use_quiet>=IX_MOVERS_STILL;
    if(!still && wp.use_waited<IX_MOVERS_WAIT)return;
    place_words(p,place,sizeof(place));
    if(still)say("goto: use: still: %s: no scripted mover moved for %.1f s, %.1f s after the use (%d away from their "
                 "start); at %s; on to %s %d of %d",wp_use_words(),wp.use_quiet,wp.use_waited,AW_MoverMoved(),place,
                 slot>=0 && slot<AW_IX_ROUTE_POINTS && wp.use_n[slot]?"the next USE before point":"point",
                 wp_number(rt.point+1),wp.total);
    else say("goto: use: still moving: %s: a scripted mover still moved %.1f s after the use (%d away from their "
             "start); at %s; on to %s %d of %d all the same",wp_use_words(),wp.use_waited,AW_MoverMoved(),place,
             slot>=0 && slot<AW_IX_ROUTE_POINTS && wp.use_n[slot]?"the next USE before point":"point",
             wp_number(rt.point+1),wp.total);
    ix.stage=IX_OFF;aw_interact_frame=NULL;wp.use_run=0;
    route_next();
}
/* ---- DBG-READMAP-ROUTE-77: dbg goto waypoint FILE [walk|run] [path] [from N] [to M] [reverse] [resume] ---- */
/* awdbg/waypoints/STEM.awpoint: the remote folder's first (a session's files, only while the remote console is on:
 * elsewhere that volume does not exist and looking would ask for it), then the game folder's (the image's); 1 found */
static int wp_find(const char *stem,char *path,int size){
    char rel[2][96],sub[112];FILE *f;int i,n=1;
    Q_snprintf(rel[0],sizeof(rel[0]),"waypoints/%s" AW_WAYPOINT_EXT,stem);
    if(AW_ScriptImageName(rel[0],rel[1],sizeof(rel[1])))n=2;   /* the image keeps it as STEM.txt, or h + its hash */
    for(i=0;i<n;i++){
        Q_snprintf(sub,sizeof(sub),"awdbg/%s",rel[i]);
        if(AW_RemoteLogging()){
            AW_RemotePath(path,size,sub);
            if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
        }
        Q_snprintf(path,size,"%s/%s",com_gamedir,sub);
        if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
    }
    return 0;
}
/* DBG-READMAP-ROUTE-77, the route index (aw_route_rules.h THE ROUTE INDEX): awdbg/waypoints/index.txt of the remote
 * folder (WHICH 0: a session's, only while the remote console is on) or of the game folder (1: the image's), open
 * for reading into *F, its first line checked (AW_WAYPOINT_INDEX_HEAD); 1 open, 0 none there, -1 not an index (WHY) */
static int wp_index_open(int which,FILE **f,char *path,int size,char *why,int wsize){
    char line[AW_WAYPOINT_INDEX_LINE+4];int k;
    *f=NULL;
    if(!which){if(!AW_RemoteLogging())return 0;AW_RemotePath(path,size,"awdbg/waypoints/" AW_WAYPOINT_INDEX);}
    else Q_snprintf(path,size,"%s/awdbg/waypoints/" AW_WAYPOINT_INDEX,com_gamedir);
    if(!(*f=fopen(path,"rb")))return 0;
    if(!fgets(line,sizeof(line),*f))line[0]=0;
    k=(int)strlen(line);while(k && (line[k-1]=='\n' || line[k-1]=='\r'))line[--k]=0;
    if(strcmp(line,AW_WAYPOINT_INDEX_HEAD)){
        Q_snprintf(why,wsize,"%s: its first line is not \"" AW_WAYPOINT_INDEX_HEAD "\"",path);
        fclose(*f);*f=NULL;return -1;
    }
    return 1;
}
/* the index F's next route line into LINE, split into FIELD (AW_WaypointIndexFields), comments passed over: its
 * fields, -1 at the end; *CUT 1 when the line was longer than AW_WAYPOINT_INDEX_LINE (its first fields kept, its
 * title not whole: never matched by it) */
static int wp_index_next(FILE *f,char *line,int size,char **field,int *cut){
    int n,c;
    for(;;){
        if(!fgets(line,size,f))return -1;
        *cut=!strchr(line,'\n') && !feof(f);
        if(*cut)while((c=fgetc(f))!=EOF && c!='\n');
        if((n=AW_WaypointIndexFields(line,field))>0)return n;
    }
}
/* DBG-READMAP-ROUTE-77: WORD as dbg goto waypoint takes it, into STEM (its file's name without .awpoint) and SAID
 * (how it was found, "" a file's name): an index id (r001), a file's name (NAME or NAME.awpoint), or a route's title
 * as its index line holds it, case not counted (the newest that no other line replaces, the newest of them when every
 * one is replaced: tools/waypoint_index.py find_title), each index the remote folder's first. 1
 * found; 0 not (WHY: what was looked at) */
static int wp_find(const char *stem,char *path,int size);
static int wp_resolve(const char *word,char *stem,int ssize,char *said,int saidsize,char *why,int wsize){
    char line[AW_WAYPOINT_INDEX_LINE+4],path[MAX_OSPATH+48],file[AW_WAYPOINT_NAME+16],*field[AW_WAYPOINT_INDEX_FIELDS];
    unsigned long id=0,n,cand[16],best=0;int which,open,k,cands=0,gone[16],cut,isid,bad=0;FILE *f;
    said[0]=0;file[0]=0;
    isid=AW_WaypointIndexId(word,&id);
    /* a file's name: it, when no index id is meant by the word or the index has none of that id */
    for(which=0;which<2 && isid && !file[0];which++){
        if((open=wp_index_open(which,&f,path,sizeof(path),why,wsize))<0){bad=1;continue;}
        if(!open)continue;
        while(wp_index_next(f,line,sizeof(line),field,&cut)>=0)
            if(AW_WaypointIndexId(field[AW_WPI_ID],&n) && n==id){
                Q_snprintf(file,sizeof(file),"%s",field[AW_WPI_FILE]);
                Q_snprintf(said,saidsize,"route %s of %s",field[AW_WPI_ID],which?"the game folder's index":
                           "the remote folder's index");
                break;
            }
        fclose(f);
    }
    if(!file[0] && AW_WaypointStem(word,stem,ssize) && wp_find(stem,path,sizeof(path)))return 1;
    /* a title: every line of it, then the lines that replace one of them, then the newest left */
    for(which=0;which<2 && !file[0];which++){
        if((open=wp_index_open(which,&f,path,sizeof(path),why,wsize))<0){bad=1;continue;}
        if(!open)continue;
        cands=0;
        while(wp_index_next(f,line,sizeof(line),field,&cut)>=0)
            if(!cut && !Q_strcasecmp(field[AW_WPI_TITLE],(char *)word) && AW_WaypointIndexId(field[AW_WPI_ID],&n) &&
               cands<16){cand[cands]=n;gone[cands++]=0;}
        if(cands){
            rewind(f);
            while(wp_index_next(f,line,sizeof(line),field,&cut)>=0)
                if(AW_WaypointIndexId(field[AW_WPI_REPLACES],&n))for(k=0;k<cands;k++)if(cand[k]==n)gone[k]=1;
            for(best=0,k=0;k<cands;k++)if(!gone[k] && cand[k]>best)best=cand[k];
            if(!best)for(k=0;k<cands;k++)if(cand[k]>best)best=cand[k];   /* every one replaced: the newest */
            rewind(f);
            while(best && wp_index_next(f,line,sizeof(line),field,&cut)>=0)
                if(AW_WaypointIndexId(field[AW_WPI_ID],&n) && n==best){
                    Q_snprintf(file,sizeof(file),"%s",field[AW_WPI_FILE]);
                    Q_snprintf(said,saidsize,"route %s of %s, by its title",field[AW_WPI_ID],
                               which?"the game folder's index":"the remote folder's index");
                    break;
                }
        }
        fclose(f);
    }
    if(file[0]){
        if(!AW_WaypointStem(file,stem,ssize)){
            Q_snprintf(why,wsize,"%s names the file \"%s\", not a waypoint file's name",said,file);return 0;}
        if(!wp_find(stem,path,sizeof(path))){
            Q_snprintf(why,wsize,"%s names %s, not in awdbg/waypoints/ of the remote folder or the game folder",said,
                       file);return 0;}
        return 1;
    }
    if(!bad)Q_snprintf(why,wsize,"\"%s\": no index id, file or title of that name in awdbg/waypoints/ (its "
                       AW_WAYPOINT_INDEX " and its files, the remote folder's and the game folder's; dbg goto "
                       "waypoint list WORD lists those that hold it)",word);
    return 0;
}
/* dbg goto waypoint list [WORD ...] [N] (WAYPOINT-LIST-CONSOLE-OVERFLOW-77, aw_route_rules.h THE LIST): the routes of
 * the index the words hold, AW_WAYPOINT_LIST_PAGE of them a page, a line each, the remote folder's then the game
 * folder's, counted on across both; then the page's line (which routes of how many, the next page's command). The
 * index is read a line at a time, nothing kept. Before, every route was said at once and the console's buffer kept
 * only the last hundred or so of the library's 239 */
static void wp_list(int n,char **words){
    char line[AW_WAYPOINT_INDEX_LINE+4],path[MAX_OSPATH+48],why[200],*field[AW_WAYPOINT_INDEX_FIELDS];
    char filter[AW_WAYPOINT_LIST_FILTER+1],said[AW_WAYPOINT_LIST_SAID];
    int which,open,cut,routes,all=0,matched=0,page,any=0;FILE *f;
    if(!AW_WaypointListArgs(n,words,filter,&page,why,sizeof(why))){say("goto: waypoint list: refused: %s",why);return;}
    for(which=0;which<2;which++){
        if((open=wp_index_open(which,&f,path,sizeof(path),why,sizeof(why)))<0){say("goto: waypoint list: %s",why);continue;}
        if(!open)continue;
        any=1;routes=0;
        say("goto: waypoint list: %s (%s):",path,which?"the game folder":"the remote folder");
        while(wp_index_next(f,line,sizeof(line),field,&cut)>=0){
            routes++;
            if(AW_WaypointListRoute(field,cut,filter,page,&matched,said,sizeof(said)))say("goto: waypoint list: %s",said);
        }
        fclose(f);
        all+=routes;
        say("goto: waypoint list: %d route%s",routes,routes==1?"":"s");
    }
    if(!any){say("goto: waypoint list: no awdbg/waypoints/" AW_WAYPOINT_INDEX " in the remote folder or the game folder");
             return;}
    AW_WaypointListEnd(all,matched,page,filter,said,sizeof(said));
    say("goto: waypoint list: %s",said);
}
/* the file at PATH read through once, a line at a time (aw_route_rules.c AW_WaypointReadLine), into W; its points
 * numbered LO to HI into rt.r.at in the walk's order (STEP -1: the highest first), and for each of them with NOTE lines
 * where the file goes on after it (wp.note_at); LO 0: none kept. 0 refused (WHY) */
static unsigned long wp_hash;static long wp_bytes;   /* the last file read: its FNV-1a and its bytes */
static int wp_read(const char *path,aw_waypoint_read_t *w,int lo,int hi,int step,char *why,int size){
    char line[AW_WAYPOINT_LINE+4];long at[3],after=0,start;FILE *f;int said=0,k,slot=-1;
    AW_WaypointReadBegin(w);
    if(lo){
        memset(wp.note_at,0,sizeof(wp.note_at));
        /* ROUTE-SWITCH-PRESS-77: and the leg's USE lines, none being used */
        memset(wp.use_at,0,sizeof(wp.use_at));memset(wp.use_n,0,sizeof(wp.use_n));wp.use_slot=-1;
    }
    wp_hash=AW_WAYPOINT_HASH0;wp_bytes=0;
    wp_points_hash=AW_VS_HASH0;wp_points_bytes=0;   /* GOTO-VALIDATED-ROUTE-RECOVERY-77: and its points hash */
    if(!(f=fopen(path,"rb"))){Q_snprintf(why,size,"%s could not be read",path);return 0;}
    while(fgets(line,sizeof(line),f)){
        start=wp_bytes;   /* where this line starts in the file */
        k=(int)strlen(line);wp_hash=AW_WaypointHash(wp_hash,line,k);wp_bytes+=k;
        if((said=AW_WaypointReadLine(w,line,at,NULL,why,size))<0)break;
        if(said==1){
            wp_points_hash=AW_VSPointLine(wp_points_hash,at,&wp_points_bytes);
            slot=-1;
            if(lo && w->points>=lo && w->points<=hi){
                k=step>0?w->points-lo:hi-w->points;
                rt.r.at[k][0]=(float)at[0];rt.r.at[k][1]=(float)at[1];rt.r.at[k][2]=(float)at[2];
                slot=k;after=ftell(f);
            }
        }else if(said==2 && slot>=0 && !wp.note_at[slot])wp.note_at[slot]=after;
        /* ROUTE-SWITCH-PRESS-77: a USE line belongs to the point after it: the first one's offset, and how many */
        else if(said==3 && lo && w->points+1>=lo && w->points+1<=hi){
            k=step>0?w->points+1-lo:hi-w->points-1;
            if(!wp.use_n[k])wp.use_at[k]=start;
            wp.use_n[k]++;
        }
    }
    fclose(f);
    return said>=0 && AW_WaypointReadEnd(w,why,size);
}
/* the NOTE lines of the file's point NUMBER, read from AT (where the file goes on after its line) up to the next point:
 * each its own console line (the trail keeps none; nothing is done on their words) */
static void wp_notes(long at,int number){
    char line[AW_WAYPOINT_LINE+4],note[AW_WAYPOINT_NOTE+1],why[160];long xyz[3];aw_waypoint_read_t w;FILE *f;
    int said,n=0;
    if(!at || !(f=fopen(wp.path,"rb")))return;
    if(fseek(f,at,SEEK_SET)){fclose(f);return;}
    AW_WaypointReadBegin(&w);w.stage=2;w.points=1;   /* among the points: a note belongs to the one before it */
    while(n<AW_WAYPOINT_NOTES && fgets(line,sizeof(line),f) &&
          (said=AW_WaypointReadLine(&w,line,xyz,note,why,sizeof(why)))>=0 && said!=1)
        if(said==2){say("goto: note at point %d of %d: %s",number,wp.total,note);n++;}
    fclose(f);
}
/* the leg that starts at the file's point FIRST into rt.r (at most AW_IX_ROUTE_POINTS, not past wp.last): 0 refused */
static int wp_leg(int first,char *why,int size){
    aw_waypoint_read_t w;int lo,hi,n;
    n=wp.step>0?wp.last-first+1:first-wp.last+1;
    if(n<1){Q_snprintf(why,size,"no point after %d",first);return 0;}
    if(n>AW_IX_ROUTE_POINTS)n=AW_IX_ROUTE_POINTS;
    lo=wp.step>0?first:first-n+1;hi=wp.step>0?first+n-1:first;
    if(!wp_read(wp.path,&w,lo,hi,wp.step,why,size))return 0;
    if(w.points!=wp.total || w.interior!=wp.interior || Q_strcasecmp(w.map,wp.map)){
        Q_snprintf(why,size,"the file changed since it was checked (%d points now, %d then)",w.points,wp.total);return 0;}
    rt.r.points=n;rt.point=0;wp.leg_first=first;
    return 1;
}
/* a waypoint walk refused before it starts: one done line (a macro waiting for "goto: done" is not left waiting) */
static void wp_refused(const char *fmt,...){
    char text[400];va_list ap;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    say("goto: done: failed: refused: waypoint %s; nothing walked",text);
    done_said("failed: refused");
}
static void waypoint_command(void){
    char *words[24],why[200],stem[AW_WAYPOINT_NAME],path[MAX_OSPATH+48],here[256];
    int k,n=Cmd_Argc()-1,first,last,step,resumed=0;aw_ix_waypoint_t a;aw_waypoint_read_t w;edict_t *p;
    if(n>24){usage(0);return;}
    for(k=0;k<n;k++)words[k]=Cmd_Argv(k+1);
    /* the index, nothing walked: list [WORD ...] [N] (WAYPOINT-LIST-CONSOLE-OVERFLOW-77) */
    if(n>=2 && !Q_strcasecmp(words[1],(char *)"list")){wp_list(n-2,words+2);return;}
    if(!AW_InteractWaypointArgs(n,words,&a)){usage(0);return;}
    /* AWPOINT-FOLLOWGROUND-77: the walk follows the ground; off (the fly and dive legs) is a later item */
    if(a.ground==2){wp_refused("%s: followground off: not yet: fly legs come later",a.file);return;}
    if(!(p=player())){say("goto: start a game first");return;}
    /* DBG-READMAP-ROUTE-77: the route by its index id, its file's name or its title (wp_resolve) */
    if(!wp_resolve(a.file,stem,sizeof(stem),here,sizeof(here),why,sizeof(why))){wp_refused("%s",why);return;}
    if(here[0])say("goto: waypoint: \"%s\" is %s: %s" AW_WAYPOINT_EXT,a.file,here,stem);
    if(!wp_find(stem,path,sizeof(path))){
        wp_refused("%s: no file awdbg/waypoints/%s" AW_WAYPOINT_EXT " in the remote folder or the game folder",stem,stem);
        return;
    }
    if(!wp_read(path,&w,0,0,1,why,sizeof(why))){wp_refused("%s" AW_WAYPOINT_EXT ": %s",stem,why);return;}
    /* the file's place, never reached by a teleport: the walk starts where the player stands */
    if(w.interior?outdoors() || Q_strcasecmp(sv.name,w.map):!outdoors()){
        place_words(p,here,sizeof(here));
        wp_refused("%s: its points are in %s%s%s; the player is at %s (walk or travel there first)",stem,
                   w.interior?"room ":"the open world (EXTERIOR)",w.interior?w.map:"",w.interior?" (INTERIOR)":"",here);
        return;
    }
    if(ix.stage)fail("interrupted","a new dbg goto took its place");
    step=a.reverse?-1:1;
    first=a.from?(int)a.from:a.reverse?w.points:1;
    last=a.to?(int)a.to:a.reverse?1:w.points;
    if(a.resume && wp_failed.name[0] && !Q_strcasecmp(wp_failed.name,stem) && wp_failed.step==step){
        first=wp_failed.point;resumed=1;
        if(!a.to)last=wp_failed.last;
        /* DBG-READMAP-ROUTE-77: its points were all reached and only its FIND was not: the FIND alone again */
        if(wp_failed.find && w.find && first==last)resumed=2;
    }
    /* a walk of the file started afresh (no resume) leaves nothing of an earlier one to resume */
    if(!a.resume && !Q_strcasecmp(wp_failed.name,stem))wp_failed.name[0]=0;
    if(first<1 || first>w.points || last<1 || last>w.points || (step>0?first>last:first<last)){
        wp_refused("%s: points %d to %d%s are not in its %d points%s",stem,first,last,a.reverse?" (reverse)":"",w.points,
                   a.reverse?" (reverse: from the higher number down)":"");
        return;
    }
    /* ROUTE-SWITCH-PRESS-77: a switch is used on the way from the side its route comes from, so a file with USE lines is
     * walked the way it was drawn */
    if(step<0 && w.uses_all){
        wp_refused("%s: reverse: a route with USE lines is walked the way it was drawn (its switches are used from the "
                   "side it comes from)",stem);
        return;
    }
    memset(&wp,0,sizeof(wp));
    Q_snprintf(wp.name,sizeof(wp.name),"%s",stem);Q_snprintf(wp.path,sizeof(wp.path),"%s",path);
    Q_snprintf(wp.title,sizeof(wp.title),"%s",w.title);
    wp.total=w.points;wp.first=first;wp.last=last;wp.step=step;wp.interior=w.interior;
    Q_snprintf(wp.map,sizeof(wp.map),"%s",w.map);
    /* AWPOINT-FOLLOWGROUND-77: on, and from where (the command's word wins over the file's line) */
    wp.ground_from=a.ground?2:w.ground?1:0;wp.ground_line=w.ground;
    /* DBG-READMAP-ROUTE-77: the FIND after its last point; a walk that ends before that point (to M) has none */
    if(w.find && last==(step>0?w.points:1)){
        wp.find=w.find;wp.find_ref=w.find_ref;Q_snprintf(wp.find_id,sizeof(wp.find_id),"%s",w.find_id);
    }
    memset(&rt,0,sizeof(rt));
    rt.r.how=a.how;rt.r.path=a.path;
    if(!wp_leg(first,why,sizeof(why))){memset(&wp,0,sizeof(wp));wp_refused("%s" AW_WAYPOINT_EXT ": %s",stem,why);return;}
    wp.on=1;
    AW_PathfindFailsAge();   /* a new walk, as route_command: once, its points, its FIND and its USEs age nothing */
    /* the start line: the route by its title (the file's name without one), the points it walks, from which file */
    Q_snprintf(here,sizeof(here),"%s" AW_WAYPOINT_EXT,stem);
    say("goto: route \"%s\": %d points from waypoints/%s" AW_WAYPOINT_EXT ": points %d to %d of its %d%s%s (%s), by %s%s, "
        "each walked from where the last one ended, %d read at a time; followground on (%s)%s%s; file %ld bytes, "
        "fnv1a %08lx",
        wp.title[0]?wp.title:here,resumed==2?0:(last-first)*step+1,stem,first,last,w.points,a.reverse?", reverse":"",
        resumed==2?", its points all reached by its last walk: its FIND again":resumed?", resumed where its last "
        "walk ended":a.resume?", nothing to resume: from its first":"",
        w.interior?w.map:"the open world",a.how==AW_IX_RUN?"run":"walk",a.path?", path":"",AW_IX_ROUTE_POINTS,
        ground_words(),wp.find?"; then find ":w.find?"; its FIND not walked (the walk ends before its last point)":"",
        wp.find?wp_find_words():"",wp_bytes,wp_hash);
    /* ROUTE-SWITCH-PRESS-77: its USE lines, said apart (the start line above is the one the run's records read) */
    if(w.uses_all)say("goto: use: %d USE line%s in the file: each switch walked to and used with the use key before the "
                      "point after it, then what it set going waited for (%.0f s without a move, %.0f s at most)",
                      w.uses_all,w.uses_all==1?"":"s",IX_MOVERS_STILL,IX_MOVERS_WAIT);
    if(resumed==2){rt.point=rt.r.points=1;wp_find_go();return;}
    route_next();
}
static void goto_command(void){command(0);}
static void use_command(void){command(1);}
/* New Game and dbg restartgame: nothing runs (aw_reset.h) */
static void interact_reset(int new_game){
    (void)new_game;
    if(ix.run_held)Cbuf_AddText("-speed\n");
    if(ix.sneak_held)Cbuf_AddText("-aw_sneak\n");   /* the toggled sneak: New Game's own reset (aw_loadfail.c) */
    if(ix.jump_down)Cbuf_AddText("-jump\n");         /* DBG-INTERACT-FIND-LADDER-75: the jump's key, nor */
    if(aw_use_gate==use_gate)aw_use_gate=NULL;   /* DBG-INTERACT-FIND-LADDER-75: no send check outlives its run */
    AW_OwnMagicReset();             /* DBG-INTERACT-FIND-LADDER-75: and no cast */
    memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;
    AW_PathfindFree();
    AW_PathfindLeaveOutClear();
    AW_PathfindLocalFree();     /* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local route's block */
    ix.lr_drop_route=-1;AW_PathfindLocalDrops(0,0,0,0);   /* GOTO-NO-DROP-TO-LOWER-FLOOR-76: none outlives its run */
    AW_PathfindLocalSwim(0,0);AW_PathfindLocalCorridor(NULL,NULL,0);   /* ROUTE-WALK-SWIM-POINT-NO-WAY-77, ...-DETOUR-... */
    AW_PathfindFailsClear();    /* ... and the failed approaches remembered */
    AW_PathfindTrailClear();    /* WALK-WEDGED-BALMORA-CAIUS-77: ... and his trail */
    rv_reset();                 /* GOTO-VALIDATED-ROUTE-RECOVERY-77: ... and a recovery's block and tries */
    rd_reset();                 /* WALK-STUCK-NEAREST-ROAD-77: ... and a plan over the roads */
    memset(&rt,0,sizeof(rt));   /* ... and no route goes on */
    fb_off();                   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: ... nor the fighter its fight back started, nor its hold
                                 * of the step executor's clocks */
    memset(&fb,0,sizeof(fb));   /* ... nor a fight back's hold, counts or kept */
    memset(&wp,0,sizeof(wp));memset(&wp_failed,0,sizeof(wp_failed));   /* DBG-READMAP-ROUTE-77: nor a waypoint walk */
}
static unsigned long interact_digest(void){return AW_ResetHash(AW_RESET_SEED,&ix.stage,sizeof(ix.stage));}
/* TOOLKIT-LIVE-TEST-VIEW-73, dbg watchpace (aw_watchpace.c): the run waited SECONDS while the view turned at a player's
 * rate (its frame not called): every clock of the run moves on by them, so no stall, wait, settle or timeout runs out
 * because of the turn, and its times said (walked in N s) leave the turn out. A clock not set (0) stays unset.
 * ix.watched is the game's time since the use (the world ran on), never moved. tests/test_watchpace.py keeps the list
 * whole: every double of ix is here or named there as not a clock. */
void AW_InteractHold(double seconds){
    double *const clocks[]={&ix.started,&ix.stage_at,&ix.first_change,&ix.leaf_at,&ix.cell_at,&ix.watch_last,&ix.walk.started,
                            &ix.walk.best_at,&ix.evade_until,&ix.walk_began,&ix.wait_began,&ix.wait_back_until,
                            &ix.wait_until,&ix.down_at,&ix.orb_began,&ix.orb_at,&ix.orb_settled,
                            &ix.orb_quiet,&ix.fly_said,&ix.fly_began,&ix.door_at,&ix.door_began,&ix.box_at,
                            &ix.lr_best_at,&ix.side_began,&ix.side_at,&ix.side_quiet};
    int i;
    if(!ix.stage || seconds<=0)return;
    for(i=0;i<(int)(sizeof(clocks)/sizeof(clocks[0]));i++)if(*clocks[i]!=0)*clocks[i]+=seconds;
    /* GOTO-VALIDATED-ROUTE-RECOVERY-77: the recovery's clocks too (its follow's way made, a fight's hold) */
    if(rv && rv->best_at!=0)rv->best_at+=seconds;
    if(rvs.fight_from!=0)rvs.fight_from+=seconds;
    if(rd.began!=0)rd.began+=seconds;   /* WALK-STUCK-NEAREST-ROAD-77: a plan over the roads, held */
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: a fight back's hold too (its end moves the others by its whole length) */
    if(fb.at!=0)fb.at+=seconds;
    if(fb.rest_from!=0)fb.rest_from+=seconds;
    if(fb.box_from!=0)fb.box_from+=seconds;
}

/* ---- LOOK: what the use key would take now (DBG-INTERACT-FIND-LADDER-75, DBG-USE-WHEN-FOCUS-75) ----
 * Asked for by the maintainer, 2026-12-21: what the crosshair is on, told and aimed at. dbg focus prints it, the batch
 * condition "focus ID" waits on it, and both read it as the use key does (cl_input.c IN_AWUseDown, in its order: the
 * keys, the opening's and a window's hold, knocked down or paralysed, a script's DisablePlayerControls, the opening's
 * own object, the census office's registration, then the scene's one focus, aw_scene.c focus_kind). Before, the only
 * reading was "target NAME", a person's name under the crosshair: no thing, no door, no record id, and a held key
 * counted as a focus. */
typedef struct {
    int kind,opening;           /* AW_FOCUS_*; 1: the opening's own object, which the use key asks first */
    unsigned long reference;    /* its placement (0: none, a person or creature a script placed) */
    const char *id,*name,*held; /* a person's record id ("" for the others: placed_id), its name, what holds the key */
    float distance,reach;       /* along the view to where it is met (below 0 not measured); the use key's reach */
    edict_t *actor;             /* a person or creature: its edict */
    char door[64];              /* a door's name */
} ix_focus_t;
/* two record ids the same, A-Z folded as the id table folds them (AW_TpIdsFind) */
static int same_id(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        int x=*a>='A' && *a<='Z'?*a-'A'+'a':*a,y=*b>='A' && *b<='Z'?*b-'A'+'a':*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
/* what holds the use key back now, in IN_AWUseDown's order, NULL nothing (the opening's own object and the census
 * refusal are the focus's, below) */
static const char *held_back(void){
    if(!game_has_keys())return "the game does not have the keys (a window, the console or a load)";
    if(AW_IntroUse())return "the opening, a character window or death holds the use key";
    if(AW_IntroImpulse(201)!=201)return "knocked down or out, paralysed or dead: no activation";
    if(!AW_ControlAllowed(AW_CONTROL_PLAYER))return "a script's DisablePlayerControls: no activation";
    return NULL;
}
/* the use key's focus now into L: 0 with no player in a world */
static int focus_read(ix_focus_t *l){
    edict_t *p=player();unsigned aimed=0;
    memset(l,0,sizeof(*l));l->distance=-1;l->id="";l->name="";
    if(!p || cls.signon!=SIGNONS)return 0;
    l->held=held_back();
    aimed=AW_OpeningFocusReference(NULL);
    if(aimed){l->opening=1;l->kind=AW_FOCUS_THING;l->reference=aimed;l->name="the opening's own object";}
    else{
        l->kind=AW_SceneFocusKind();
        l->distance=AW_FocusDistance(&aw_focus_last,l->kind);
        if(l->kind==AW_FOCUS_ACTOR && (l->actor=AW_ActivateActor(p,cl.viewangles))!=NULL){
            l->reference=edict_ref(l->actor);l->id=edict_id(l->actor);l->name=pr_strings+l->actor->v.netname;
        }else if(l->kind==AW_FOCUS_THING){
            l->reference=AW_PlacedAimReference();l->name=AW_PlacedAimName();
        }else if(l->kind==AW_FOCUS_DOOR){
            AW_SceneAimedLoadDoor(&aimed,NULL,l->door,sizeof(l->door));l->reference=aimed;l->name=l->door;
        }else if(l->kind==AW_FOCUS_HINGED){
            AW_HingedDoorAimed(&aimed,NULL,l->door,sizeof(l->door),NULL,NULL,NULL);l->reference=aimed;l->name=l->door;
        }
        if(!l->name)l->name="";
        /* the census office's registration reaches people only (cl_input.c, OPENING-REGRESSION-64) */
        if(!l->held && l->kind!=AW_FOCUS_NONE && l->kind!=AW_FOCUS_ACTOR && aw_census_take_refused &&
           aw_census_take_refused())
            l->held="the census office's registration: the use key reaches people only";
    }
    /* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: with the player's Telekinesis, as the focus has it */
    l->reach=AW_InteractReachNow(l->kind==AW_FOCUS_ACTOR,l->kind==AW_FOCUS_DOOR && !AW_DoorFocus((unsigned)l->reference,
                                 NULL),AW_InteractUseReach(l->kind==AW_FOCUS_ACTOR,l->kind==AW_FOCUS_DOOR ||
                                 l->kind==AW_FOCUS_HINGED,AW_ActivateDistance()),AW_SceneUseExtra());
    return 1;
}
/* a placement's record id from the id table into OUT (AW_TP_ID bytes), "" when it has none: one pass over the table,
 * for dbg focus's one line only (the condition matches an id by focus_refs, never this pass a frame) */
static const char *placed_id(unsigned long reference,char *out){
    FILE *f=NULL;long size,base,first,count;
    out[0]=0;
    if(!reference)return out;
    {aw_gym_thing_t g;if(AW_GymThing(reference,NULL,&g)>=AW_GYM_THING_HELD){
        Q_snprintf(out,AW_TP_ID,"%.31s",g.id);return out;}}
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size<AW_TPI_HEADER || !f){if(f)fclose(f);return out;}
    base=ftell(f);
    if(AW_InteractRefFind(f,base,size,reference,out,&first,&count)<0 && AW_InteractRefOther(reference)!=reference)
        AW_InteractRefFind(f,base,size,AW_InteractRefOther(reference),out,&first,&count);
    fclose(f);
    return out;
}
/* the placements of record id ID in the scene in play, read once an id and a scene (a batch condition asks every
 * frame): their count; -1 no id table on this disk; -2 more there than are looked through (IX_FOCUS_REFS in the scene,
 * IX_PICK_MAX in all): such an id is named by ref N, never matched by a part of its placements */
#define IX_FOCUS_REFS 64
static struct {int read,count,over;char id[AW_IX_ID],scene[64];unsigned long refs[IX_FOCUS_REFS];} fc;
static int focus_refs(const char *id){
    FILE *f=NULL;long size,base,first,count,k;aw_tp_place_t r;char named[AW_TP_ID];float local[3],g[3];
    if(fc.read && same_id(fc.id,id) && !strcmp(fc.scene,sv.name))return fc.over?-2:fc.count;
    {aw_gym_thing_t thing;int own=AW_GymThing(0,id,&thing);   /* the gym's box is in no table: there in a visit, else nowhere */
     if(own!=AW_GYM_THING_NONE){
         fc.read=own>=AW_GYM_THING_HELD;fc.over=0;fc.count=fc.read;fc.refs[0]=thing.reference;
         Q_snprintf(fc.id,sizeof(fc.id),"%s",id);Q_snprintf(fc.scene,sizeof(fc.scene),"%s",sv.name);
         return fc.count;
     }}
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size<AW_TPI_HEADER || !f){if(f)fclose(f);return -1;}
    base=ftell(f);
    fc.read=1;fc.count=0;fc.over=0;
    Q_snprintf(fc.id,sizeof(fc.id),"%s",id);Q_snprintf(fc.scene,sizeof(fc.scene),"%s",sv.name);
    first=AW_TpIdsFind(f,base,size,id,&count,named);
    if(first>=0 && count>IX_PICK_MAX){fc.over=1;count=0;}
    for(k=0;first>=0 && k<count && !fc.over;k++){
        if(!AW_TpIdsPlace(f,base,size,first+k,named,&r))break;
        if(r.map[0]){if(strcmp(r.map,sv.name))continue;}   /* pick_here's test of the scene in play */
        else{
            g[0]=(float)r.x;g[1]=(float)r.y;g[2]=(float)r.z;
            if(!AW_SourceToWorld(sv.name,g,local) || !AW_WorldContains(sv.name,local))continue;
        }
        if(fc.count<IX_FOCUS_REFS)fc.refs[fc.count++]=r.reference;
        else fc.over=1;
    }
    fclose(f);
    return fc.over?-2:fc.count;
}
/* 1 when L is what WANT (a reference) or ID (a record id) names; 0 not; below 0 not readable (focus_refs) */
static int focus_names(const ix_focus_t *l,unsigned long want,const char *id){
    int i,n;
    if(l->kind==AW_FOCUS_NONE)return 0;
    if(want)return same_ref(l->reference,want);
    if(l->actor)return same_id(l->id,id);
    if(!l->reference)return 0;
    if((n=focus_refs(id))<0)return n;
    for(i=0;i<n;i++)if(same_ref(fc.refs[i],l->reference))return 1;
    return 0;
}
/* the focus in a few words: "a hinged door Door, reference 123456" */
static void focus_brief(const ix_focus_t *l,char *out,int size){
    if(l->kind==AW_FOCUS_NONE){Q_snprintf(out,size,"nothing");return;}
    Q_snprintf(out,size,"%s%s%.40s",l->opening?"the opening's own object":focus_word(l->kind),
               l->name[0] && !l->opening?" ":"",l->opening?"":l->name);
    if(l->reference)Q_snprintf(out+strlen(out),size-(int)strlen(out),", reference %lu",l->reference);
    else Q_snprintf(out+strlen(out),size-(int)strlen(out),", no placement reference");
}
int AW_InteractFocusIs(const char *words,double *value,char *seen,int size){
    ix_focus_t l;unsigned long want;char id[AW_IX_ID],brief[96];int it;
    *value=0;
    if(!AW_InteractFocusWords(words,&want,id)){Q_snprintf(seen,size,"not a record id or ref N");return 0;}
    if(!focus_read(&l)){Q_snprintf(seen,size,"no player in a world");return 0;}
    it=focus_names(&l,want,id);
    focus_brief(&l,brief,sizeof(brief));
    if(it==-1){Q_snprintf(seen,size,"%s on this disk is unreadable; the focus: %s",ids_path,brief);return 0;}
    if(it<0){
        Q_snprintf(seen,size,"%.32s has more placements here than are looked through: name one by ref N; the focus: %s",
                   id,brief);
        return 0;
    }
    *value=it && !l.held;
    Q_snprintf(seen,size,"focus %s%s%s",brief,it?(l.held?": it, held back: ":": it"):": not it",it && l.held?l.held:"");
    return 1;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_inventory.c): how far EYE is from placement REFERENCE as the use key's focus
 * measures it, -1 when this scene's focus rows hold none. Declared here and by its maker, not in a header a CHIM stage
 * keys. */
float AW_PlacedEyeDistance(unsigned reference,const float eye[3]);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_interact.h AW_InteractUseRange) */
int AW_InteractUseRange(unsigned long reference,const char *what,char *words,int size){
    edict_t *p=player();float eye[3],lo[3],hi[3],centre[3],axis[3][3],aim[3],distance=-1,reach;
    unsigned long other=AW_InteractRefOther(reference);
    if(!p){Q_snprintf(words,size,"no player in a world");return 0;}
    eye_of(p,eye);
    if(reference && reference<=0xFFFFFFul){
        distance=AW_PlacedEyeDistance((unsigned)reference,eye);
        if(distance<0 && other!=reference)distance=AW_PlacedEyeDistance((unsigned)other,eye);
        if(distance<0 && AW_TpMapBox(reference,lo,hi)){
            AW_BoxFromBounds(lo,hi,centre,axis);
            distance=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
        }
    }
    reach=AW_InteractReachNow(0,0,AW_InteractUseReach(0,0,AW_ActivateDistance()),AW_SceneUseExtra());
    return AW_InteractRangeWords(lane==AW_IX_LANE_ASSISTED,distance,reach,what,reference,words,size);
}
/* dbg focus [<record id> | ref <reference>]: the LOOK line (aw_interact.h) */
static void focus_command(void){
    ix_focus_t l;edict_t *p=player();char words[160],id[AW_IX_ID],rid[AW_TP_ID],line[768],place[256],asked[48];
    unsigned long want=0;int i,it;
    words[0]=0;
    for(i=1;i<Cmd_Argc();i++)
        Q_snprintf(words+strlen(words),(int)(sizeof(words)-strlen(words)),"%s%s",i>1?" ":"",Cmd_Argv(i));
    if(Cmd_Argc()>1 && !AW_InteractFocusWords(words,&want,id)){
        say("Usage: dbg focus [<record id> | ref <reference>]: what the use key would take now, in its own order; with a "
            "target, whether it is it");
        return;
    }
    if(!p || !focus_read(&l)){say("focus: no player in a world");return;}
    place_words(p,place,sizeof(place));
    if(l.kind==AW_FOCUS_NONE)Q_snprintf(line,sizeof(line),"focus: nothing: the use key would take nothing");
    else{
        Q_snprintf(line,sizeof(line),"focus: %s%s%s (record id %s, reference %lu), ",
                   l.opening?"the opening's own object, which the use key asks first":focus_word(l.kind),
                   l.name[0] && !l.opening?": ":"",l.opening?"":l.name,
                   l.actor?(l.id[0]?l.id:"none"):(placed_id(l.reference,rid)[0]?rid:"not in the id table"),l.reference);
        if(l.distance>=0)
            Q_snprintf(line+strlen(line),(int)(sizeof(line)-strlen(line)),"%ld along the view, the use reach %ld",
                       (long)(l.distance+.5f),(long)(l.reach+.5f));
        else Q_snprintf(line+strlen(line),(int)(sizeof(line)-strlen(line)),"its distance not measured, the use reach %ld",
                        (long)(l.reach+.5f));
    }
    Q_snprintf(line+strlen(line),(int)(sizeof(line)-strlen(line)),"; %s",
               l.held?l.held:l.kind==AW_FOCUS_NONE?"nothing holds the key":"nothing holds the key: a press takes it");
    if(Cmd_Argc()>1){
        it=focus_names(&l,want,id);
        if(want)Q_snprintf(asked,sizeof(asked),"ref %lu",want);
        else Q_snprintf(asked,sizeof(asked),"record id %.32s",id);
        Q_snprintf(line+strlen(line),(int)(sizeof(line)-strlen(line)),"; %s: %s",asked,
                   it==-1?"not readable (no id table)":it<0?"more placements here than are looked through: name one by "
                   "ref N":it?(l.held?"it, held back":"it"):"not it");
    }
    say("%s; at %s",line,place);
}
/* MSQ-ASSISTED-LANE-75: dbg lane [honest|assisted] (aw_interact.h); alone, the lane now. A run already going keeps the
 * lane it started in. Nothing saves it: the game always starts honest */
static void lane_command(void){
    int l=Cmd_Argc()==2?AW_InteractLaneWord(Cmd_Argv(1)):-1;
    if(Cmd_Argc()==1)l=lane;
    else if(l<0){
        say("Usage: dbg lane [honest|assisted]: the lane of dbg goto and dbg interact; alone, the lane now");
        return;
    }
    lane=l;
    if(l==AW_IX_LANE_ASSISTED)
        say("lane: assisted: a goto or interact walk, run, road point or flight that stops, or a walk found STUCK, "
            "takes the teleport from there (a record: dbg tp id; a point: dbg tp X Y Z); its done line says "
            "teleport-assisted (an intervention, never a played pass); tp and a room's point unchanged; not saved");
    else say("lane: honest: each way ends as it says (walk, run, a point and fly by name where they stop, a STUCK a "
             "failure, auto by its teleport); the default");
    if(Cmd_Argc()==2 && ix.stage && ix.lane!=l)say("lane: the run going now keeps the %s lane to its end",
                                                   AW_InteractLaneName(ix.lane));
}
/* DBG-INTERACT-FIND-LADDER-75: dbg npcaim [on|off|true|false|1|0|status] (aw_aimpoint.h "the other heights"); alone, the
 * setting now. A run already going keeps the one it started with. Nothing saves it: the game always starts with it on */
static void npcaim_command(void){
    int on=Cmd_Argc()==1?2:Cmd_Argc()==2?AW_InteractSwitchWord(Cmd_Argv(1)):-1;
    if(on<0){
        say("Usage: dbg npcaim [on|off|true|false|1|0|status]: where dbg interact looks at a person; alone, the setting now");
        return;
    }
    if(on<2)npc_aim=on;
    if(npc_aim)
        say("npcaim: on: a person the use key's focus is not on is looked at %.2f of its height above its feet, then at "
            "%.2f, %.2f and %.2f of it; the default; not saved",(double)AW_AimPointShare(0),(double)AW_AimPointShare(1),
            (double)AW_AimPointShare(2),(double)AW_AimPointShare(3));
    else say("npcaim: off: a person is looked at %.2f of its height above its feet alone; not saved",
             (double)AW_AimPointShare(0));
    if(on<2 && ix.stage && ix.npc_heights!=on)say("npcaim: the run going now keeps it %s to its end",ix.npc_heights?"on":"off");
}
void AW_InteractInit(void){
    Cmd_AddCommand("aw_goto",goto_command);         /* dbg goto */
    Cmd_AddCommand("aw_goto_use",use_command);      /* dbg interact */
    Cmd_AddCommand("aw_lane",lane_command);         /* dbg lane (MSQ-ASSISTED-LANE-75) */
    Cmd_AddCommand("aw_focus",focus_command);       /* dbg focus (DBG-INTERACT-FIND-LADDER-75) */
    Cmd_AddCommand("aw_npcaim",npcaim_command);     /* dbg npcaim (DBG-INTERACT-FIND-LADDER-75) */
    AW_ResetRegister("dbg goto and interact",interact_reset,interact_digest);
    aw_interact_frame=NULL;
}
