/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fight.h: the debug fight controller and autoheal (DBG-NPC-ATTACK-LOOT-73, DBG-FIGHTALLHOSTILES-73, DBG-AUTOHEAL-73;
 * docs/COMBAT.md "Automated fights"). One controller plays the player in a real fight through the player's own input
 * paths, never a damage or kill shortcut:
 *   dbg npcattack <ID / REF> [take ITEM ... / noloot] [limit SECONDS]   one named target, then its body searched
 *   dbg npcloot <ID / REF> [ITEM / count N ITEM ...] [dispose]            a dead one's body searched (and disposed of)
 *   dbg fightallhostiles [once / on] [RADIUS] [LIMIT] / off / status       every actor in combat with the player
 *   dbg autoheal <PERCENT> [potion / spell / any] / off / status            a carried potion or a known spell
 *   dbg ready weapon / fists / magic / none / status / log on|off            the hands readied (DBG-READY-STANCE-73)
 *   dbg readycombat on / off, dbg readymagic on / off                        the weapon or the magic readied, or none
 * Its inputs are the commands the keys are bound to (aw_menu.c's controls): +forward, +back, +moveleft, +moveright,
 * +attack (a swing held to its hit, as the button), +aw_alt (Block), impulse 202 (Hands, F), aw_magicfx ready (R),
 * +aw_use (the use key), and the view turned toward the target as the mouse turns it (the client's view angles, at a
 * capped rate). The body is searched through its own container window (aw_cstrip.c: T Take All, Q a stack, Enter and
 * the count box for a count, X Dispose of Corpse, Esc). A
 * swing lands, misses or is blocked by the combat layer's rules (aw_combat.c), the enemy's blows land on the player as
 * in play (diseases, armour wear, death), and a fight the player loses says so.
 *
 * COST: nothing while every command is off (the executor's frame tests one pointer, aw_exec.c); on, one pass a frame
 * over the fight slots (16 at most) and the player's numbers. Under a kilobyte of static state, nothing allocated
 * (docs/performance/DEBUG_COST.md).
 *
 * The pure rules below (aw_fight_rules.c) are native-tested (tests/aga_fight_test.c); the glue is aw_fight.c. */
#ifndef AW_FIGHT_H
#define AW_FIGHT_H

/* the commands */
enum {AW_FIGHT_CMD_NONE,AW_FIGHT_CMD_ATTACK,AW_FIGHT_CMD_LOOT,AW_FIGHT_CMD_ALL};
/* fightallhostiles' forms */
enum {AW_FIGHT_ALL_ONCE,AW_FIGHT_ALL_ON,AW_FIGHT_ALL_OFF,AW_FIGHT_ALL_STATUS};
/* what is taken from the body */
enum {AW_FIGHT_LOOT_NONE,AW_FIGHT_LOOT_ALL,AW_FIGHT_LOOT_NAMED};
#define AW_FIGHT_ID 40            /* a record id with its NUL (the game's ids are at most 32 bytes) */
#define AW_FIGHT_ITEMS 4          /* named items at most */
#define AW_FIGHT_LIMIT_ATTACK 120 /* seconds: npcattack's default limit */
#define AW_FIGHT_LIMIT_LOOT 60    /* seconds: npcloot's (the walk to the body and its window) */
#define AW_FIGHT_LIMIT_ALL 300    /* seconds: fightallhostiles once (on: no limit unless given) */
#define AW_FIGHT_RADIUS 2048      /* map units: fightallhostiles' default radius */
typedef struct {
    int command,mode;                        /* AW_FIGHT_CMD_*; fightallhostiles: AW_FIGHT_ALL_* */
    char id[AW_FIGHT_ID];                    /* npcattack / npcloot: the record id ("" with a reference) */
    unsigned long reference;                 /* npcattack / npcloot: the reference (0: by the id) */
    int loot,items;                          /* AW_FIGHT_LOOT_*; how many named items */
    char item[AW_FIGHT_ITEMS][AW_FIGHT_ID];
    float limit,radius;                      /* seconds (0: none); map units */
    /* npcloot (LOOT-STACK-TAKEN-ONE-BY-ONE-76, CORPSE-DISPOSE-MISSING-65): each named item's count (0: its whole stack
     * with Q; N: Enter, N typed into the count box, Enter), and dispose: the body's Dispose of Corpse key last (X, which
     * takes what is left as Take All does) in place of Esc */
    long count[AW_FIGHT_ITEMS];
    int dispose;
} aw_fight_args_t;
#define AW_FIGHT_COUNT_MAX 999999L   /* count N: at most six digits typed */
/* The words after the command (ARGC of them) for COMMAND into OUT: 1 read; 0 refused with the reason in WHY. A word of
 * digits alone is a reference (1..16777215), any other word a record id. npcloot's words after it: ITEM (its stack),
 * count N ITEM (N of it through the count box) and dispose. */
int AW_FightArgs(int command,int argc,char **argv,aw_fight_args_t *out,char *why,int size);

/* dbg autoheal's words: AW_HEAL_CMD_SET with *PERCENT (1..100) and *HOW, OFF, STATUS (no word too); -1 refused (WHY) */
enum {AW_HEAL_CMD_SET,AW_HEAL_CMD_OFF,AW_HEAL_CMD_STATUS};
enum {AW_HEAL_POTION=1,AW_HEAL_SPELL=2,AW_HEAL_ANY=3};
int AW_FightHealArgs(int argc,char **argv,int *percent,int *how,char *why,int size);
const char *AW_FightHealHowWord(int how);
/* The game's Restore Health (MGEF index 75; OpenMW ESM::MagicEffect::RestoreHealth) */
#define AW_FIGHT_RESTORE_HEALTH 75
/* What one source restores: the middle of its magnitude times its seconds (an effect without a duration lasts 1 s,
 * as the cast's AW_CastDuration says). */
float AW_FightHealTotal(int magnitude_min,int magnitude_max,int duration);
/* The pick among N sources restoring TOTAL[i] for MISSING health: the weakest that restores all of it, else the
 * strongest (so a large potion is kept for a large wound); -1 when N is 0. */
int AW_FightHealPick(const float *total,int n,float missing);
/* 1 when a heal is due: health above 0 and at or below PERCENT of MAXIMUM, at least GAP seconds (SINCE) after the last
 * use, and no restore running unless health is still FALLING with it. */
#define AW_FIGHT_HEAL_GAP 1.0f
int AW_FightHealDue(float health,float maximum,int percent,int restore_running,int falling,float since);

/* The controller's view of one frame and its answer. Distances in map units; angles in degrees. */
typedef struct {
    float gap,reach;                /* the flat distance between the two bodies' sides, or how far its head is under
                                       the player's feet when that is more (not in reach there); the weapon's reach */
    float yaw_error,pitch_error;    /* what the view still has to turn to face the target's middle */
    int hands;                      /* aw_hand_state: 0 down, 1 drawing, 2 ready, 3 swinging, 4 lowering */
    int hands_up;                   /* aw_hand_goal: the weapon stance is wanted (1) or the hands go down (0) */
    int magic_ready;                /* the spell stance is up (the attack button casts) */
    int attack_held;                /* the attack button was held in the last frame */
    int enemy_winding;              /* the target's swing is winding up toward its hit */
    int shield;                     /* the Block button raises a shield against this blow (aw_combat.c
                                       AW_CombatGuardReady): aw_combat_block 1, a shield worn and a one-handed weapon in the
                                       right hand. With the automatic block, the default, the button does nothing and the
                                       shield blocks by itself (FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79); fists and two-handed
                                       weapons block nothing (FIGHT-WAITS-BLOCK-WITH-FISTS-79) */
    int swings;                     /* swings started on this target */
    float since_swing;              /* seconds since the last swing ended (large before the first) */
    float stalled;                  /* seconds the approach has not closed in */
    float off_target;               /* seconds of real time the line to the target has been blocked (aw_fight_line_t,
                                       AW_FightLineStep below): the crosshair's pick (the inspect HUD's, aw_inspect.c
                                       AW_InspectTargetPast) or the blow's rule held something else; 0 the line clear */
    int line_way;                   /* while it is blocked, the way the walk round the target goes (aw_fight_line_t,
                                       AW_FightArcStep): -1 left, 1 right (0: right) */
    /* the player knocked down or paralysed (the combat layer's input lock,
     * aw_combat_input_locked): nothing is pressed or held until he is up, and the attack presses are not counted. On the
     * v0.0.75-dev2 image (Ilunibi, Marowak's Spine, map rif29f92c26d) the fight pressed the attack button while the
     * player lay knocked down, counted 36 presses without a swing in 2 s and gave the foe up ("the attack button gave no
     * swing ... the player is knocked down or paralysed"); 31 of the 64 blows that hit him there knocked him down. */
    int down;
    int from_afar;                  /* the target's next action works from afar (aw_combat.c AW_CombatActorFromAfar) */
} aw_fight_view_t;
enum {AW_FIGHT_PHASE_READY,AW_FIGHT_PHASE_TURN,AW_FIGHT_PHASE_APPROACH,AW_FIGHT_PHASE_UNSTICK,AW_FIGHT_PHASE_BACK,
      AW_FIGHT_PHASE_BLOCK,AW_FIGHT_PHASE_STRIKE,AW_FIGHT_PHASE_SWING,AW_FIGHT_PHASE_WAIT,AW_FIGHT_PHASE_AIM,
      AW_FIGHT_PHASE_ROUND,AW_FIGHT_PHASE_DOWN,AW_FIGHT_PHASE_EDGE,AW_FIGHT_PHASES};
typedef struct {
    signed char forward,side;       /* -1, 0, 1: +back / +forward, +moveleft / +moveright */
    unsigned char attack,block,ready,phase;   /* the attack and Block buttons held; READY: press Hands (impulse 202) */
    unsigned char run;              /* the player's run key (+speed) held with forward */
} aw_fight_move_t;
/* FIGHT-WALKS-AT-ARCHER-79: the walk straight at a target whose next action works from afar is a run, the player's
 * own run key held, until the gap is within AW_FIGHT_RUN_STOP of the reach; every other approach stays a walk (a foe
 * with a blade comes by itself, and running costs the fatigue the blows need). On the v0.0.79-dev1 trial image
 * (Andrano Ancestral Tomb, map ri8c361151ce, local 229 1568 3465, facing W 259, tilt 0) the player walked at the
 * skeleton archer, reference 441380: 174 map units away at the start, 75 still to go when its arrow knocked him
 * down 2.8 s later, and he died without a swing. */
#define AW_FIGHT_RUN_STOP 16.0f
#define AW_FIGHT_FACE_STRIKE 12.0f  /* degrees: a swing starts only this near the aim point (yaw; twice it in pitch),
                                       and only with the crosshair's pick on the target (off_target 0) */
#define AW_FIGHT_FACE_MOVE 45.0f    /* degrees: the walk toward it starts this near */
#define AW_FIGHT_IN_REACH .85f      /* the share of the reach inside which a swing starts */
#define AW_FIGHT_STALL 2.0f         /* seconds without closing in before the walk sidesteps */
#define AW_FIGHT_STEP_BACK .5f      /* seconds stepped back out of reach after every third swing */
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the walk round the target while the line to it stays blocked keeps the gap between
 * these shares of the reach: it walks in beyond AW_FIGHT_ROUND_FAR (the line is read only within AW_FIGHT_IN_REACH)
 * and steps back under AW_FIGHT_ROUND_NEAR (room to walk round it; pressed against it, a step aside meets its body) */
#define AW_FIGHT_ROUND_NEAR .35f
#define AW_FIGHT_ROUND_FAR .7f
void AW_FightDecide(const aw_fight_view_t *v,aw_fight_move_t *m);
const char *AW_FightPhaseWord(int phase);
/* The same words in OUT; while the swing waits for a clear line (aiming, walking round it) they name who holds it: BY
 * his edict and NAME, or BY -1 the blow finding no one; BY 0 the words as they stand */
const char *AW_FightPhaseText(char *out,int size,int phase,int by,const char *name);
/* DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78: the fight's walk never leaves the floor it stands on. It goes straight at
 * the target, and on the v0.0.78-dev5 and v0.0.78-dev6 images (Arkngthand, Hall of Centrifuge, map ri0affe0bf72,
 * foes on the floor under the landing) it stepped off the landing in the three fights of three that began on it,
 * about 180 map units down, which cost more of the player's 55 health than the foes' blows. Before a step is held,
 * the floor that way is looked at by the walks' own rule of a ledge (aw_localroute.h LEDGES, aw_pathfind.h
 * AW_PathfindLedge), from the next step to the distance the player still needs to stop, AW_LR_LEDGE_RUN apart,
 * AW_FIGHT_EDGE_PLACES places at most and the next step's own (one probe each on a floor he can stand on; a strip 3
 * wide right before him lay between the two places looked at first). EDGE(CONTEXT, FORWARD, SIDE): 1 when a ledge is there (no floor
 * within 64 under him, or one too steep to stand on with none beside it); a wall, a step up, a slope he can stand
 * on or that ends on a floor, water and ground not loaded are none. Both presses over an edge: the walk forward
 * alone, else the step aside alone, else neither; a step aside because he is stuck (AW_FIGHT_PHASE_UNSTICK) with the
 * edge right before him: neither (it walked him along the edge and down the steep side of the same hall's ramp, local
 * 33 645 217 and 55 690 210: once off it, once into a pocket with no way out). A floor he comes down to and not back up
 * from (aw_localroute.h AW_LocalOneWay) is an edge too, unless the target's feet are below his by more than a step and at
 * most AW_LR_LEDGE_DROP (it is down there): straight at a foe 130 below, the fight walked down the same ramp's side into that
 * pocket, 16 down at once at local 46 693, and the walk then found no way. Returns the presses taken away (0:
 * none); a walk toward the target with neither left is AW_FIGHT_PHASE_EDGE: it waits there for the target to come,
 * AW_FIGHT_EDGE_WAIT seconds without it coming nearer, then "not reached", and a dbg goto walk, which knows the way
 * down, goes on. The button, the block and the hands stay as decided. Not asked in the air, in water or in flight. */
#define AW_FIGHT_EDGE_NEAR 10.0f   /* the least and the most looked ahead */
#define AW_FIGHT_EDGE_FAR 48.0f
#define AW_FIGHT_EDGE_SLOW 400.0f   /* map units/s each second: sv_stopspeed 100 x sv_friction 4 (sv_user.c SV_UserFriction) */
#define AW_FIGHT_EDGE_WAIT 3.0f
#define AW_FIGHT_EDGE_PLACES 8
enum {AW_FIGHT_KEPT_FORWARD=1,AW_FIGHT_KEPT_SIDE=2};
typedef int (*aw_fight_edge_t)(void *context,int forward,int side);
int AW_FightKeepOff(aw_fight_move_t *m,aw_fight_edge_t edge,void *context);
/* how far ahead to look at SPEED (map units/s, flat) with frames of DT seconds: two frames of it (the press let go is
 * felt in the next frame) and the way to a stop */
float AW_FightEdgeLook(float speed,float dt);
/* how far ahead place K of that look lies: 1 to N evenly spread; 0 the way this frame makes, STEP (at least 1), where it
 * ends before place 1 (at many frames a second the first of 8 lay past the very next step), else 0: none of its own */
float AW_FightEdgePlace(float look,float step,int k,int n);
/* the same look for any walk of the player's, a floor below him none: a ledge that way (X Y a level unit vector) within the distance he still
 * needs to stop, at most MOST (aw_fight.c; aw_interact.c's straight last stretch to a point). 0 in the air and in water */
struct edict_s;
int AW_FightEdgeAhead(struct edict_s *p,float x,float y,float most);
/* The movement a swing starts with, so the three attacks of the original's player rule (OpenMW character.cpp
 * getMovementBasedAttackType: forward or back beats sideways by 0.2 = thrust, sideways = slash, else chop) all come in
 * turn: SWINGS mod 3 = 0 standing (chop), 1 strafing (slash; left and right in turn), 2 forward (thrust). Returns the
 * attack it gives (0 chop, 1 slash, 2 thrust: aw_combat.h AW_ATTACK_*). With "always use best attack" on, the
 * combat layer takes the best attack whatever the movement. */
int AW_FightSwingMove(int swings,signed char *forward,signed char *side);
/* A - B in degrees, -180..180 */
float AW_FightAngleError(float a,float b);
/* CURRENT turned toward WANTED by at most STEP degrees, the short way; 0..360 */
float AW_FightTurn(float current,float wanted,float step);
#define AW_FIGHT_TURN_RATE 360.0f   /* degrees a second: the view's turn, as a quick mouse */
/* The height the fight aims at on a living target when only its box is known (DBG-NPCATTACK-NO-SWINGS-73; the
 * maintainer: aim at the enemy, tilting the view to it, the chest of an NPC). The fight itself takes the whole rule
 * every frame (aw_fight.c aim_point: aw_aimpoint.c AW_AimPointOf, the race's height and the reference's scale too);
 * this is the same rule (aw_aimpoint_rules.c, AIM-LEVEL-WALK-CENTRE-MASS-74) with its box alone: an NPC at three
 * quarters of a person's height above its feet (FEET origin + mins; race height 1, scale 1: 24.9 over them), a
 * creature's body middle: the middle of its drawn frame (BODY_MIDDLE, when BODY_KNOWN), else of its box (FEET..TOP). */
float AW_FightAimHeight(int creature,float feet,float top,int body_known,float body_middle);
/* No swing from the attack button: PRESSES presses of it toward a swing over SECONDS without the hands going into the
 * punch (1 = the run ends with the reason). Something takes the button before the hands: before the fix it was the
 * inspect HUD's pin. */
#define AW_FIGHT_NO_SWING_PRESSES 3
#define AW_FIGHT_NO_SWING_TIME 2.0f
int AW_FightNoSwing(int presses,float seconds);
/* The player knocked down or paralysed (aw_fight_view_t down): the fight waits with nothing pressed, and its presses
 * without a swing are not counted. 1 = the wait has lasted SECONDS of real time without a break, at least
 * AW_FIGHT_DOWN_LIMIT: the run ends, AW_FIGHT_HELD_DOWN, with a line that says how long. A knockdown lasts a few
 * seconds; the bound is ours, long enough for a knockdown in a row and short of the 300 s limit. */
#define AW_FIGHT_DOWN_LIMIT 30.0f
int AW_FightDownTooLong(float seconds);
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: an actor the fight never strikes (a companion, a bystander: alive, not the target, not
 * fighting the player) near the blow's way. The game decides the blow when it lands (the hit key, about 0.7 of the
 * swing), so one who steps into the crosshair's column after a swing started takes it: on the v0.0.75-dev2 image the
 * companion Huleeya, beside the column at a gap of 2, took a blow meant for Ethys Savil (Vivec, Black Shalk Cornerclub,
 * map vqi005, the fighter at local 109 -92 0, facing N 340, tilt 12). The rule here, for the fight only (the game's
 * hit, the hands and their clip are as they are):
 * AW_FightAllyNear: 1 when she could be in the blow's way at its hit: TO her centre from the player's (flat), FORWARD
 * the view's heading (flat, unit), RADIUS her half width, HALF the player's, REACH the weapon's, MARGIN how far she can
 * move before the hit (her speed times the time to the hit key). Near = her gap (between the two bodies' sides) within
 * REACH + MARGIN, not behind the player by more than RADIUS + MARGIN, and her side off the crosshair's column within
 * AW_FIGHT_COLUMN_SLACK + MARGIN. A swing starts only when no such actor is near (the time to the hit key whole); during
 * a swing, one who comes near after all (the time left) gets the view turned off her before the hit key: */
#define AW_FIGHT_COLUMN_SLACK 8.0f
#define AW_FIGHT_ALLY_MARGIN 64.0f  /* the most MARGIN counts: a run of about 100 units a second for the swing's 0.64 s */
int AW_FightAllyNear(const float to[2],const float forward[2],float radius,float half,float reach,float margin);
/* FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79: one of them who stands behind the actor the blow takes does not hold the swing.
 * The blow takes the nearest body in its way, so it cannot meet him unless he comes nearer than that actor before the
 * hit. AW_FightBehindFoe: 1 when he cannot: his GAP less his MARGIN (how far he can move, as above) is over the gap of
 * the actor the blow takes (FOE_GAP) and the way that actor can fall back (FOE_MARGIN), by AW_FIGHT_BEHIND_SLACK, which
 * keeps two bodies side by side as they were: he holds the swing. On the v0.0.79-dev2 image (Vivec, Black Shalk
 * Cornerclub, map vqi005, the fighter at local 126 -71, facing W) Felvos Droryn, a guest, stood at a gap of 31 behind
 * Favel Gobor (gap 15.6 to 18.3) and then behind Urven Davor (11 to 12.6), the reach 32: no swing for 14 and for 30
 * seconds, the crosshair on the target all the while. */
#define AW_FIGHT_BEHIND_SLACK 8.0f
int AW_FightBehindFoe(float gap,float margin,float foe_gap,float foe_margin);
/* AW_FightTurnOff: the heading (degrees) that puts her outside the hit cone the blow falls back on (CONE_DEG, the
 * game's asin(fCombatAngleXY / 90)) with her half width at her distance and 5 degrees spare, turned away from her side
 * of the view from YAW. The blow may then find no one: a miss into the air, never the companion. */
float AW_FightTurnOff(const float to[2],float yaw,float radius,float cone_deg);
/* AW_FightAsinDeg: the arcsine of S in degrees (S clamped to -1..1), through atan2 and sqrt: the libm asin reaches
 * instructions the 68040 does not implement (the engine build's FPU check). */
float AW_FightAsinDeg(float s);
/* The line to the target blocked: from AW_FIGHT_STALL seconds of real time the fight walks round the target
 * (AW_FightArcStep below) until the line clears; the run ends (something stays in the way) when that walk has used its
 * tries, or at AW_FIGHT_OFF_TARGET seconds of real time blocked in all since the target was last hurt, however long the
 * frames take */
#define AW_FIGHT_OFF_TARGET 60.0f
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the line to the target, kept across frames. Its clock runs in real time (the host's
 * realtime; the frame time, which the host caps at 0.1 s a frame, made a count of 10 s last 35 to 90 s at frames of
 * 0.35 to 0.9 s). A stretch starts at the first frame the line is read blocked and runs until the line is read clear
 * or the target itself has moved more than the reach from where it stood when the stretch began. A frame in which it
 * is not read (the walk round took the view off the aim point or the target out of the strike's share of the reach)
 * neither stops nor restarts it. Its WAY is first the one away from what is in the way; the walk round the target turns
 * it back (AW_FightArcStep).
 * FIGHTALL-ALLY-IN-LINE-STALL-74: the stretches add up, and the walk round keeps its way and its tries from one stretch to the
 * next, until the target is hurt (AW_FightLineHurt): a line that clears for a frame now and then (an actor's drawn
 * frame swaying in and out of it, a swing that misses) or a target that steps about no longer starts it all again. On
 * the v0.0.75-dev2 image (Vivec, Black Shalk Cornerclub, map vqi005) each of those set the clock and the walk back to
 * nothing, and a fight stood 300 s, its end never reached. */
typedef struct {
    int on,way;                     /* blocked; the walk round's way, -1 left, 1 right */
    double since,at;                /* the real time of this stretch's first blocked read, and of its last step */
    float held;                     /* the seconds of real time blocked in all, every stretch since the target was hurt */
    float spot[2];                  /* where the target stood when this stretch began (x, y) */
    /* the walk round the target (AW_FightArcStep): going (1; 2 resumed in a new stretch: its bearing taken afresh); the
     * times it turned back; the fighter's bearing from the target at the last step (degrees); the degrees walked round
     * this way and the most of them so far; the seconds of play this way without getting further round, and walking
     * round in all */
    int round,turns;
    float bearing,walked,best,still,played;
} aw_fight_line_t;
/* One frame at NOW (seconds of real time). READ: the crosshair's pick and the blow's rule were read this frame (within
 * the strike's share of the reach, turned to the aim point); BLOCKED: one of them held something other than the target;
 * AWAY: the way that steps from what is in the way (-1, 1; 0 not known: right); TARGET: its x, y; REACH: the weapon's.
 * Returns, while the line is blocked, the seconds it has been blocked in all since the target was last hurt (at least
 * .001), 0 while it is clear. */
float AW_FightLineStep(aw_fight_line_t *l,double now,int read,int blocked,int away,const float *target,float reach);
/* The target was hurt (its health went down since the last frame, by the player's blow or anyone's): the fight gets
 * on, and the line's totals and the walk round's tries start again */
void AW_FightLineHurt(aw_fight_line_t *l);
/* FIGHTALL-ALLY-IN-LINE-STALL-74: what the crosshair's pick and the blow's rule hold, and the line's verdict. On the
 * v0.0.75-dev2 image (Vivec, Black Shalk Cornerclub, map vqi005, the fighter at local 127 -66 0, facing W 286, tilt 11)
 * dbg fightallhostiles stood 300 s walking round its target while another thug who fought the player, pressed against
 * him, held the line: an enemy in the line was handled as an ally is. The player's own blow takes the nearest living
 * actor in its reach and angle, whoever it is (OpenMW 0.53 mwmechanics/combat.cpp getHitContact); an enemy of the
 * player in front of the target is fought, an ally or a bystander never struck. */
enum {AW_FIGHT_HOLDS_NONE,          /* nothing: the world, no actor within the reach, not read */
      AW_FIGHT_HOLDS_TARGET,
      AW_FIGHT_HOLDS_FOE,           /* another living actor that fights the player (the combat layer's own state) */
      AW_FIGHT_HOLDS_OTHER};        /* another actor: an ally, a bystander, anything else */
enum {AW_FIGHT_LINE_CLEAR,          /* a strike may go: the blow takes the target */
      AW_FIGHT_LINE_BLOCKED,        /* no swing; the walk round the target */
      AW_FIGHT_LINE_FOE};           /* the blow takes an enemy of the player first: fought (dbg fightallhostiles takes it
                                       as its target, dbg npcattack strikes it on the way to its own) */
/* PICK, BLOW: what each holds (AW_FIGHT_HOLDS_...). Clear when both hold the target; FOE when one holds an enemy of the
 * player and the other that enemy or the target; anything else blocked. */
int AW_FightLineVerdict(int pick,int blow);
/* The way that steps from what is in the way: FROM the fighter's x, y, TO the target's, IN_WAY what holds the line
 * (NULL not known: 0): -1 left when it stands to the right of the line from FROM to TO, else 1 right */
int AW_FightLineAway(const float *from,const float *to,const float *in_way);
/* FIGHTALL-ALLY-IN-LINE-STALL-74 (come back in v0.0.75-dev1: one step aside does not clear the line of a follower that
 * moves with the player, and a way that is closed left the fighter pressing into it for 10 s). While the line stays
 * blocked the fight walks round the TARGET at its striking reach, as a player walks round a companion who stands in
 * front: the view on the target and a step to one side (the circle a player walks when he strafes with the view held on
 * someone), the gap kept between AW_FIGHT_ROUND_NEAR and AW_FIGHT_ROUND_FAR of the reach, the line read every frame and
 * a strike the moment it is clear. One way first (L->way, away from what is in the way); the walk turns back when a
 * way gets no further round for AW_FIGHT_ROUND_STUCK seconds of play (a wall, a table, the companion's own body) or has
 * gone AW_FIGHT_ROUND_SPAN degrees round with the line still blocked (a follower that keeps walking into the line);
 * after AW_FIGHT_ROUND_TURNS turns or AW_FIGHT_ROUND_TIME seconds of play walking round, it has used its tries (since
 * the target was last hurt: a line read clear for a moment ends a stretch, not the walk's count).
 * One step a frame while the line has been blocked AW_FIGHT_STALL: FIGHTER and TARGET their x, y; DT the frame's time
 * of play (the movement's own time: a long frame moves no further than 0.1 s); WALKING the fighter held a step to the
 * side through the frame (a frame spent swinging, turning or stepping back is not judged). Returns the way to walk now
 * (-1 left, 1 right; L->way), 0 when its tries are used (the run ends). Nothing of the follower is moved or asked. */
#define AW_FIGHT_ROUND_STUCK .6f
#define AW_FIGHT_ROUND_SPAN 150.0f
#define AW_FIGHT_ROUND_GAIN 3.0f    /* degrees further round that count as getting on */
#define AW_FIGHT_ROUND_TURNS 3
#define AW_FIGHT_ROUND_TIME 15.0f
int AW_FightArcStep(aw_fight_line_t *l,const float *fighter,const float *target,float dt,int walking);

/* ---- the body's search (DBG-NPCLOOT-BODY-NOT-OPENED-76) ----
 * dbg npcloot, and dbg npcattack after its kill, search a body as the player does: the view turned and tilted to the
 * middle of the body's use box (the box the use key's ray meets a lying body in: its drawn frame's box with the top
 * lowered to AW_BODY_TOP over its floor, aw_scene.c AW_SceneActorAimMiddle), the walk toward it, and the use key
 * pressed only when the frame's one focus (the use key's own, the one the "Search" prompt shows: aw_scene.c focus_kind)
 * is that body, with the view settled on it. The use key's reach for a person or creature is 72 units from the eye
 * (aw_scene.c USE_ACTOR_REACH), so a body is searched from wherever the focus holds it, as a player searches it.
 * On the v0.0.76-dev3 image (Vivec, Black Shalk Cornerclub, map vqi005, the player at local 81 -79 0, facing E 105,
 * tilt 23; Ethys Savil's body, reference 217853, at 133 -92 -15) the walk held forward for 58 s into what stood in its
 * straight line (between the counter and a pillar), never read the use key's focus (the walk stopped only within 41
 * units of the eye), had no stall check and no walk round, would have pressed the use key "anyway" after 4 s whatever
 * the focus held, and ended at the limit with no reason.
 * AW_FightBodyStep: one frame, V what this frame shows (FOCUS what the frame's one focus holds, AW_FIGHT_FOCUS_*). The
 * walk in: forward while the player stands farther than AW_FIGHT_BODY_OVER from the aim point (flat); a walk that has
 * not come AW_FIGHT_BODY_GAIN nearer in AW_FIGHT_STALL seconds of play begins the walk round the body (AW_FightArcStep:
 * the view held on it, a step to one side, first away from what is in the way; turned back when a way gets no further
 * round or goes too far round), walking in while the eye is farther than AW_FIGHT_BODY_ROUND_FAR of the reach. Standing
 * over it with the focus elsewhere (an item lying on it, someone over it) for AW_FIGHT_BODY_AIM_WAIT seconds of play:
 * the walk round too. Its tries used, the run ends: AW_FIGHT_BODY_UNREACHED with the eye still out of the reach, else
 * AW_FIGHT_BODY_UNAIMED (in reach, the focus never on the body). The use key is never pressed while the focus holds
 * anything else. */
enum {AW_FIGHT_FOCUS_NONE,          /* nothing within its reach: the world, a ray that misses the box */
      AW_FIGHT_FOCUS_BODY,          /* this body: the use key searches it */
      AW_FIGHT_FOCUS_ACTOR,         /* another person or creature (alive, or another body) */
      AW_FIGHT_FOCUS_THING,         /* an item, plant, container or named activator */
      AW_FIGHT_FOCUS_DOOR,          /* a load door or a hinged door */
      AW_FIGHT_FOCUSES};
const char *AW_FightBodyFocusWord(int focus);   /* "nothing within its reach", "the body", ...; "unknown" */
typedef struct {
    float dist;                     /* the eye to the aim point, map units */
    float flat;                     /* the player's origin to the aim point, flat */
    float reach;                    /* the use key's reach for a person or creature, from the eye */
    float yaw_error,pitch_error;    /* degrees left to turn to the aim point (after this frame's turn) */
    int focus;                      /* AW_FIGHT_FOCUS_* */
    float dt;                       /* the frame's time of play (the movement's own: a long frame moves no further) */
    int walked;                     /* a walk (forward or to a side) was held through the frame */
    float fighter[2],body[2];       /* the player's and the aim point's x, y (the walk round's bearing) */
    int away;                       /* the way that steps away from what is in the way (AW_FightLineAway), 0 not known */
} aw_fight_body_view_t;
typedef struct {
    int on;                         /* 0 before the first frame of this walk */
    float best;                     /* the nearest flat distance of the walk in */
    float stalled;                  /* seconds of play walking without coming AW_FIGHT_BODY_GAIN nearer */
    float aimed;                    /* seconds of play standing over it with the focus elsewhere */
    aw_fight_line_t round;          /* the walk round the body (round.on: going) */
    int rounds;                     /* walk rounds begun (one a body: its tries used, the run ends) */
} aw_fight_body_t;
enum {AW_FIGHT_BODY_TURN,           /* turning to it (nothing held) */
      AW_FIGHT_BODY_WALK,           /* walking in */
      AW_FIGHT_BODY_ROUND,          /* walking round it */
      AW_FIGHT_BODY_SETTLE,         /* standing, the view settling (on the body, or over it with the focus elsewhere) */
      AW_FIGHT_BODY_USE,            /* the focus on it, the view settled: the use key */
      AW_FIGHT_BODY_UNREACHED,      /* ended: the walk round's tries used with the eye out of the use key's reach */
      AW_FIGHT_BODY_UNAIMED,        /* ended: the walk round's tries used in reach, the focus never on the body */
      AW_FIGHT_BODY_PHASES};
const char *AW_FightBodyWord(int phase);        /* "turning to it", "walking to it", ...; "unknown" */
#define AW_FIGHT_BODY_FACE 4.0f      /* degrees: the use key only this near the aim point, yaw and pitch */
#define AW_FIGHT_BODY_OVER 16.0f     /* flat map units: standing over the body, the walk in goes no further */
#define AW_FIGHT_BODY_GAIN 4.0f      /* map units nearer that count as closing in */
#define AW_FIGHT_BODY_AIM_WAIT 2.0f  /* seconds of play over it with the focus elsewhere: then the walk round */
#define AW_FIGHT_BODY_ROUND_FAR .7f  /* the walk round walks in while the eye is farther than this share of the reach */
#define AW_FIGHT_BODY_REACH 72.0f    /* aw_scene.c USE_ACTOR_REACH: the use key's reach for a person or creature */
/* Returns the phase (AW_FIGHT_BODY_*); M the controls to hold (forward, side; never the attack or Block). */
int AW_FightBodyStep(aw_fight_body_t *b,const aw_fight_body_view_t *v,aw_fight_move_t *m);
/* The body step's reason for its end, said before the result line: WHO the body (name, reference), the reason in
 * words (the caller's: what held the focus, what stood in the way), and the place: "dbg npcloot: WHO (reference N):
 * REASON; the player at PLACE; the aim point (the middle of the body's use box) X Y Z, D units from the eye (F flat),
 * the use key's reach R; ROUND". PLACE is the walk's own place words (aw_interact.c AW_InteractPlaceWords: "map M,
 * Interior, cell \"C\", local x y z, facing ..."), ROUND AW_FightRoundWords. */
typedef struct {
    const char *command,*who,*reason,*place;
    unsigned long reference;
    float aim[3],dist,flat,reach;
    const aw_fight_line_t *round;   /* the walk round (NULL or round.round 0: not started) */
} aw_fight_body_why_t;
int AW_FightBodyWhyLine(char *out,int size,const aw_fight_body_why_t *w);
/* A walk round in words, for the fight's blocked line and the body's reason line alike: "the walk round it went left
 * last, turned back N times, S s of play", or "the walk round it had not started" (L NULL or not going). */
int AW_FightRoundWords(char *out,int size,const aw_fight_line_t *l);

/* One trace line a second while a fight runs (DBG-NPCATTACK-NO-SWINGS-73), on the console while the combat readout is
 * on (aw_combat_readout, on by default): the phase, the gap and the reach, the target's live position and the aim
 * point, the view's yaw and pitch errors, what the crosshair holds, the hands, the held controls and the swings. */
typedef struct {
    float target[3],aim[3];         /* the target's origin and the point aimed at, map units */
    const char *aim_kind;           /* the aim's words (aw_aimpoint.h AW_AimPointWords): "person, 3/4 of its height: ...",
                                       "creature, the middle of its drawn body, ..." */
    int pick,target_edict;          /* the crosshair's pick: -1 not read, 0 nothing but the world, else an edict */
    const char *held;               /* the held controls ("attack forward", "none") */
    int presses;                    /* attack presses since the last swing */
    int blow;                       /* the blow's own rule (aw_combat.c AW_CombatBlowTarget): 0 it takes the target,
                                       else the edict it takes instead, -1 no one */
    int by;const char *by_name;     /* who holds the swing (AW_FightPhaseText) */
} aw_fight_trace_t;
int AW_FightTraceLine(char *out,int size,const char *command,float seconds,int phase,const aw_fight_view_t *v,
                      const aw_fight_trace_t *t);
const char *AW_FightHandsWord(int hands);   /* "down", "drawing", "ready", "swinging", "lowering" */

/* ---- the stance (DBG-READY-STANCE-73): one function readies the player's hands as the player readies them ----
 * It reaches a named stance through the player's own paths: Hands (F, impulse 202), Magic (R, aw_magicfx ready) and the
 * inventory window's equip (E) for the right hand's weapon, never by writing the hands' fields. It presses only when
 * the hands are still (down, or up and ready), never while they draw, swing or lower; it gives each press
 * AW_STANCE_PRESS_GAP to show, confirms the stance once the hands are still in it, and gives up with the reason after
 * AW_STANCE_GIVE_UP seconds of play or AW_STANCE_PRESSES presses. Its engine side: aw_fight.c (stance_ask, stance_frame;
 * dbg ready, dbg readycombat, dbg readymagic, and dbg npcattack, dbg fightallhostiles and dbg autoheal use it). */
enum {AW_STANCE_NONE,AW_STANCE_WEAPON,AW_STANCE_FISTS,AW_STANCE_MAGIC,AW_STANCE_MOVING,AW_STANCES};
const char *AW_StanceWord(int stance);     /* "none", "weapon", "fists", "magic", "moving"; "unknown" */
/* The stance the hands show: STATE aw_hand_state, GOAL aw_hand_goal, MAGIC the spell stance, WEAPON a weapon in the
 * right hand: NONE (down, not wanted), WEAPON or FISTS (up and ready, no magic; with a weapon in the right hand or
 * none), MAGIC (up and ready with the magic), else MOVING. */
int AW_StanceOf(int state,int goal,int magic,int weapon);
typedef struct {
    int want;                       /* AW_STANCE_NONE, WEAPON, FISTS or MAGIC */
    int state,goal,magic,weapon;    /* the hands now (as AW_StanceOf) */
    int kept;                       /* the weapon a FISTS request took off is carried (WEAPON puts it back on); or the
                                     * weapon a fight chose (AW_FightArmLine) */
    int presses;                    /* presses and equips made for this request */
    float since_press;              /* seconds since the last of them (large before the first) */
    float waited;                   /* seconds of play since the request */
    /* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the weapon to put on is a fight's choice (CHOSEN), its words (PUT_ON), and why
     * the inventory window's equip refused it (REFUSED; NULL: not refused): a refusal fails the request at once */
    int chosen;
    const char *put_on,*refused;
    /* ARENA-LOADOUT-WEAPON-LOST-78: a practice loadout's weapon is in the hand (LOADOUT). It is not the character's, so
     * no step takes off or puts on anything: the fists are refused, and a weapon kept for later stays in the bag */
    int loadout;
} aw_stance_view_t;
enum {AW_STANCE_WAIT,AW_STANCE_PRESS_F,AW_STANCE_PRESS_R,AW_STANCE_TAKE_OFF,AW_STANCE_PUT_ON,AW_STANCE_DONE,
      AW_STANCE_FAILED};
#define AW_STANCE_PRESS_GAP .5f
#define AW_STANCE_PRESSES 4
#define AW_STANCE_GIVE_UP 5.0f
/* The next step toward V->want: AW_STANCE_WAIT, a press (F or R), the weapon taken off or put back on, DONE, or FAILED
 * with the reason in WHY. */
int AW_StanceStep(const aw_stance_view_t *v,char *why,int size);
/* The words of dbg ready (AW_STANCE_CMD_READY: weapon / fists / magic / none / status / log on|off), dbg readycombat
 * (on = weapon, off = none, status) and dbg readymagic (on = magic, off = none, status): AW_STANCE_ARG_ASK with *WANT,
 * STATUS (no word too), LOG_ON, LOG_OFF; -1 refused (WHY). */
enum {AW_STANCE_CMD_READY,AW_STANCE_CMD_COMBAT,AW_STANCE_CMD_MAGIC};
enum {AW_STANCE_ARG_ASK,AW_STANCE_ARG_STATUS,AW_STANCE_ARG_LOG_ON,AW_STANCE_ARG_LOG_OFF};
int AW_StanceArgs(int command,int argc,char **argv,int *want,char *why,int size);

/* ---- the weapon a fight readies (DBG-FIGHT-FISTS-WEAPON-CARRIED-76) ----
 * dbg npcattack and dbg fightallhostiles with nothing in the right hand ready the best melee weapon the player carries,
 * as a player does: it is equipped with the inventory window's own equip (the stance function's put on: E, its sound and
 * its script around it), then readied with Hands (F). A weapon in the right hand is kept. Up to v0.0.76-dev4 the weapon
 * stance with nothing in hand was the fists whatever was carried: on the v0.0.76-dev3 image (map vf0930, Exterior, cell
 * -1,-6, Ascadian Isles Region, road leg 6 of the opening_seyda_to_caius chain) the player carried the character
 * creation's dagger, fought the Rat (reference 374310) bare-handed (25 swings, 3 hits, no health dealt) and died after
 * 63.5 s.
 * "Best" is the rule by which OpenMW 0.53 rates an actor's weapons for a fight (apps/openmw/mwmechanics/weaponpriority.cpp
 * rateWeapon 22-144, the choice aicombataction.cpp 210-228: the highest rating above 0, the first of a tie; read, not
 * copied), in the combat layer's own form (aw_combat_rules.c AW_CombatRateWeapon), on the player's skills, attributes
 * and fatigue: the weapon's mean damages, the condition of the copy an equip takes, his hit chance with its skill, its
 * speed. Weighed against no enemy in particular (no evasion, no resistance), as the actors' opening choice is
 * (aw_combat.c), and without rateWeapon's constant fAIMeleeWeaponMult (the same for every melee weapon). Melee weapons
 * only: the fight strikes in melee reach (a ranged weapon readied ends it, AW_FIGHT_RANGED). No weapon carried, or none
 * rated above 0 (broken, no skill in it): the fists, the original's hand to hand. The weapons are rated in one pass
 * when the run begins; nothing of them is kept. */
typedef struct {
    int weapon;             /* 1 + the original's type: 1..9 melee, 10..14 bow, crossbow, thrown, ammunition */
    int damage[6];          /* chop, slash, thrust: min, max */
    float speed;            /* the record's */
    float condition;        /* the copy an equip would take: its condition over its maximum (1 when nothing tells) */
} aw_fight_arm_t;
#ifdef AW_COMBAT_H
/* W's rating for a fight (0: not taken): S the game settings, PLAYER his combat sheet. Declared for the units that
 * include aw_combat.h first (the sheets are its types). */
float AW_FightArmRating(const aw_combat_settings_t *s,const aw_fighter_t *player,const aw_fight_arm_t *w);
#endif
typedef struct {
    int carried;            /* weapons carried (kinds), melee or not */
    int rated;              /* of them, rated above 0 */
    float best,next;        /* the best rating and the next one (0: none) */
} aw_fight_pick_t;
/* One carried weapon's RATING into K (zeroed before the first): 1 when it is the best so far (the earlier best is now
 * the next), 2 the next, 0 neither. */
int AW_FightArmPick(aw_fight_pick_t *k,float rating);
/* The weapon line, said before the hands are readied: "dbg COMMAND: weapon: nothing in the right hand; BEST, the best of
 * N weapons carried by the original's rating (R, SKILL VALUE; the next NEXT at R): equipped from the inventory, then
 * readied"; or the fists, with no weapon carried or none rated above 0. 1 when BEST is to be equipped. */
int AW_FightArmLine(char *out,int size,const char *command,const aw_fight_pick_t *k,const char *best,const char *skill,
                    int value,const char *next);

/* How a run ended */
enum {AW_FIGHT_GOING,AW_FIGHT_KILLED,AW_FIGHT_LOOTED,AW_FIGHT_DONE,AW_FIGHT_NOT_HERE,AW_FIGHT_NOT_DEAD,
      AW_FIGHT_NOT_REACHED,AW_FIGHT_FLED,AW_FIGHT_PLAYER_DIED,AW_FIGHT_LIMIT,AW_FIGHT_STOPPED,AW_FIGHT_PLACE_CHANGED,
      AW_FIGHT_NO_KEYS,AW_FIGHT_NOT_OPENED,AW_FIGHT_ITEM_NOT_ON,AW_FIGHT_GONE,AW_FIGHT_RANGED,AW_FIGHT_NO_SWING,
      AW_FIGHT_NO_STANCE,AW_FIGHT_OFF_TARGET_END,AW_FIGHT_HELD_DOWN,AW_FIGHT_DISPOSED,AW_FIGHT_DISPOSE_REFUSED,
      AW_FIGHT_BODY_NOT_REACHED,AW_FIGHT_BODY_NO_AIM,    /* DBG-NPCLOOT-BODY-NOT-OPENED-76: the body step's ends */
      AW_FIGHT_NOT_ARMED,       /* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the best carried weapon could not be equipped */
      AW_FIGHT_ENDS};
const char *AW_FightEndWords(int end);
int AW_FightEndOk(int end);        /* 1 for KILLED, LOOTED, DONE and DISPOSED */
/* a fight's numbers (the combat layer's per-encounter totals, added up across its encounters) */
typedef struct {
    int swings,hits,misses,blocks,heals;
    float dealt,taken;
} aw_fight_counts_t;
/* The counts of one frame: NOW the combat layer's totals, LAST the ones seen the frame before; a total below LAST (a
 * new encounter began and the totals started again) counts from 0. Adds the change to SUM and keeps NOW in LAST. */
void AW_FightCountsAdd(aw_fight_counts_t *sum,aw_fight_counts_t *last,const aw_fight_counts_t *now);
/* The result line: "dbg npcattack: OK: mudcrab (reference 1234) looted after 12.3 s: ..." or "... FAILED: ...". LOOTED
 * and KINDS: what the window gave (-1: no search); MODE: "normal play" or "assisted: ..." */
int AW_FightResultLine(char *out,int size,const char *command,const char *who,unsigned long reference,int end,
                       float seconds,const aw_fight_counts_t *c,int looted,int kinds,const char *mode);
/* fightallhostiles' last line: "dbg fightallhostiles: OK: done after 40.2 s: 3 enemies, 3 killed, 0 failed: ..." */
int AW_FightSummaryLine(char *out,int size,int end,float seconds,int enemies,int kills,int fails,
                        const aw_fight_counts_t *c,const char *mode);
/* A view as the debug HUD's LOCAL XYZ row writes it (+Y north, yaw 0 east, the tilt P positive looking down):
 * "W 270 P:19" */
void AW_FightViewWords(const float *angles,char *out,int size);

/* ---- dbg smite (ROUTE-WALK-DEBUG-ASSIST-77): debug help for a route walk, never play ----
 * dbg smite on [RADIUS] / off / status: while on, every actor that fights the player within RADIUS map units (the flat
 * distance between the two bodies' sides, as fightallhostiles measures it) dies at once by the game's own death, as by
 * the player's killing blow (aw_combat.c AW_CombatSpellHit: its body with what it carries, the fall and the death voice,
 * OnDeath and the dead count, the crime rules for the player's kill, the fight's end). It stands in for the fight: a
 * step that turns it on is the kill-hostiles shortcut (tools/macro_library.py), and a route walk run with it verifies
 * the path, never the play (docs/WAYPOINT_PATHS.md). The engine side is aw_smite.c. */
enum {AW_SMITE_ON,AW_SMITE_OFF,AW_SMITE_STATUS};
#define AW_SMITE_RADIUS AW_FIGHT_RADIUS   /* map units: the default radius, fightallhostiles' */
/* The words after dbg smite (ARGC of them): AW_SMITE_ON with *RADIUS (the one given, 64 to 16384, or the default),
 * AW_SMITE_OFF, AW_SMITE_STATUS (no word too); -1 refused, the reason in WHY. */
int AW_SmiteArgs(int argc,char **argv,float *radius,char *why,int size);
/* 1 when one fight slot dies now: STATE its slot's (aw_actors.h AW_CombatSlotState: 1 fighting), FIGHTS 1 while it
 * fights the player (aw_combat.h AW_CombatTargetOf), GAP the flat distance between the two bodies' sides, RADIUS
 * smite's (a gap equal to it is within) */
int AW_SmiteDue(int state,int fights,float gap,float radius);
/* the engine side (aw_smite.c): the command; AW_SmiteOn 1 while it is on (a fight's result says "assisted: smite") */
void AW_SmiteInit(void);
int AW_SmiteOn(void);
/* the executor's frame calls it before the fight's (aw_exec.c AW_ExecFrame); NULL while smite is off */
extern void (*aw_smite_frame)(void);

/* ---- dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77; docs/RESTING.md "Resting after a fight") ----
 * dbg autorest on / off / status: while on, every fight of the player's that ends is followed by a rest until healed
 * by the rest window's own rules, as the player presses T and its Until Healed (aw_rest.h AW_RestHealedBegin): the
 * window's refusals kept with their lines (enemies near: said, and asked again once none is near; the water, the air, a
 * cell where only Wait is offered: no rest), its wilderness interruption kept (a cut rest is asked again, up to
 * AW_AUTOREST_TRIES after one fight; a creature it brings is a new fight). Nothing sets a health, a magicka or a
 * fatigue: the hours restore them by the rules. HEALED IS THE LIVE HEALTH AGAINST ITS CURRENT MAXIMUM, read after the
 * rest's report and once the game has the keys again (after a level-up box and its new maximum), never the hours
 * passed: a rest whose every hour passed and restored no health (a modified Endurance of 0 restores none an hour) ends
 * "no progress", never "healed" (round 2, the review of ec750c5199). How a fight's recovery ended is kept apart from
 * its number (AW_AutorestRecovery), so a walk tells a recovery still under way from one that cannot heal him
 * (aw_interact.h: it never travels on hurt after that). A fight is the combat layer's own (aw_combat.c AW_PlayerInCombat: an
 * actor alive fights the player within the actors processing range) or the fight controller fighting (npcattack,
 * npcloot, fightallhostiles with an enemy); it is over after AW_AUTOREST_SETTLE seconds without one. While a dbg goto
 * or interact walk runs, the rest is asked only while the walk holds for it (aw_interact.h AW_InteractRestMay). A
 * session switch, off by default, ended by New Game; play, never debug help (the rest is the window's). */
enum {AW_AUTOREST_CMD_ON,AW_AUTOREST_CMD_OFF,AW_AUTOREST_CMD_STATUS};
/* The words after dbg autorest (ARGC of them): ON, OFF, STATUS (no word too); -1 refused, the reason in WHY. */
int AW_AutorestArgs(int argc,char **argv,char *why,int size);
/* Its states: IDLE (no fight since the last rest), FIGHT (a fight runs, or ended less than the settle ago), DUE (over:
 * the rest asked once the game has the keys), RESTING (its hours run, till its report), WAITING (refused for enemies
 * near: asked again once none is near, AW_AUTOREST_WAIT seconds at most) */
enum {AW_AUTOREST_IDLE,AW_AUTOREST_FIGHT,AW_AUTOREST_DUE,AW_AUTOREST_RESTING,AW_AUTOREST_WAITING};
/* What a frame does: NONE; FOUGHT a fight began (its line); OVER the fight is over (its line; the rest due); ASK ask
 * the rest now (AW_RestHealedBegin); AGAIN its rest ended with him still hurt (cut, woken, or a new maximum): asked
 * again; HEALED his live health is at its maximum after the rest; GIVE_UP the tries or the wait spent; DIED the player
 * died; NO_PROGRESS every hour of the rest passed and his health did not rise: no rest again for this fight;
 * RECOVERED a recovery that could not heal him (refused, given up) and he is healed now by his own means */
enum {AW_AUTOREST_NONE,AW_AUTOREST_FOUGHT,AW_AUTOREST_OVER,AW_AUTOREST_ASK,AW_AUTOREST_AGAIN,AW_AUTOREST_HEALED,
      AW_AUTOREST_GIVE_UP,AW_AUTOREST_DIED,AW_AUTOREST_NO_PROGRESS,AW_AUTOREST_RECOVERED};
/* How the last fight's recovery ended, kept apart from its number: NONE no fight since it was turned on; OPEN its rest
 * owed, asked, under way or waited for; HEALED his health at its maximum (by the rest, or nothing to heal); BLOCKED no
 * rest will heal him (refused, given up, no progress, the player died) */
enum {AW_AUTOREST_END_NONE,AW_AUTOREST_END_OPEN,AW_AUTOREST_END_HEALED,AW_AUTOREST_END_BLOCKED};
#define AW_AUTOREST_SETTLE 1.0f    /* seconds without a fight before it is over (a gap between two foes is no end) */
#define AW_AUTOREST_TRIES 3        /* rests asked after one fight at most */
#define AW_AUTOREST_WAIT 300.0f    /* seconds in all a fight's rest waits for enemies near to go */
typedef struct {
    int fighting;     /* a fight now (above) */
    int keys;         /* the game has the keys: no window (the level-up box after a rest included), not paused */
    int ready;        /* KEYS, and no autoheal cast, no walk that does not hold: the rest may be asked */
    int resting;      /* its rest's hours run, or their report is not out yet (aw_rest.h AW_RestHealedBusy) */
    int full;         /* the rest that ended passed every hour of its Until Healed (aw_rest.h AW_RestHealedAllHours) */
    int near;         /* the rest window's enemies-near test now (read in WAITING only) */
    int dead;         /* the player is dead */
    int tries;        /* rests asked since the fight */
    int injured;      /* his live health below its current maximum now */
    int end;          /* AW_AUTOREST_END_*: how the last recovery ended */
    float health_now;     /* his live health now */
    float health_at_ask;   /* ... when the last rest was asked */
    float quiet;      /* seconds since the last frame with a fight */
    float waited;     /* seconds in WAITING since the fight's first refusal for enemies near */
} aw_autorest_view_t;
/* The next state from STATE and the frame's view V; *ACT what to do now (AW_AUTOREST_NONE ...). Pure. */
int AW_AutorestStep(int state,const aw_autorest_view_t *v,int *act);
/* how the recovery ended after the frame's ACT (FOUGHT opens a new one; HEALED and RECOVERED healed; GIVE_UP,
 * NO_PROGRESS and DIED blocked), END otherwise. Pure. */
int AW_AutorestEnd(int end,int act);
/* what the rest asked gave (aw_rest.h AW_REST_HEALED_*): the next state, and *END: STARTED and ENEMIES (asked again
 * once none is near) open; FULL (nothing to heal) healed; WAIT_ONLY and every other refusal blocked. Pure. */
int AW_AutorestAsked(int result,int *end);
/* the recovery as a walk reads it (aw_interact.h AW_IX_RECOVERY_*, the same numbers): NONE off or no fight since it was
 * on; FIGHTING a fight runs now; PENDING the rest owed, asked, under way or waited for; HEALED; BLOCKED. Pure. */
enum {AW_AUTOREST_RECOVERY_NONE,AW_AUTOREST_RECOVERY_FIGHTING,AW_AUTOREST_RECOVERY_PENDING,AW_AUTOREST_RECOVERY_HEALED,
      AW_AUTOREST_RECOVERY_BLOCKED};
int AW_AutorestOutcome(int on,int state,int fighting,int end);
const char *AW_AutorestStateWord(int state);   /* "idle", "fighting", "rest due", "resting", "waiting for enemies to go" */
const char *AW_AutorestRecoveryWord(int recovery);   /* "none", "a fight on", "under way", "healed", "blocked" */
/* ROUND 3 (the review of 3a3bbe3544): a recovery a walk gave up on (FAILED: aw_interact.h WHY EXPIRED or HURT) stays
 * given up while he is hurt; it is let go once his live health is at its maximum (a potion, a spell, a bed, a rest of
 * his own), at a new fight (a new recovery), when the player dies, and with dbg autorest off (its state zeroed). The
 * frame's rule: FAILED after the frame's ACT and INJURED. Pure. */
int AW_AutorestFailedKept(int failed,int act,int injured);
/* the engine side (aw_fight.c), for the walks (aw_interact.c):
 * AW_AutorestWalkFailed: a walk gave up on the recovery now (round 3, above); AW_AutorestFailed: 1 while it stays given
 *   up (dbg autorest on; every walk then stops before it sets out, aw_interact.h WHY FAILED). */
void AW_AutorestWalkFailed(void);
int AW_AutorestFailed(void);
/* the engine side (aw_fight.c), for the walks (aw_interact.c):
 * AW_AutorestRecovery: the recovery now (AW_AutorestOutcome); *REQUEST the number of the fight it is for (one a fight
 *   since it was turned on; 0 off); *INJURED his live health below its current maximum; WHY how it ended or stands,
 *   with his numbers. A walk holds once for each number while the recovery is PENDING, and never travels on hurt
 *   while it is BLOCKED.
 * AW_FightBackStart: dbg fightallhostiles once from code, as typed (an "on" run going keeps going); 1 when it fights
 *   now, 0 not started (WHY). *OWNED the walk's own fighter: the number of the run it started, 0 when a run already
 *   going takes the foe (that one is never the walk's to end).
 * AW_FightBackEnd: the walk that started run OWNED ended (dbg goto stop, dbg interact stop, a failed or finished
 *   walk): that run ends with its keys let go; another run (one already going, or one typed since, which replaced it)
 *   is left alone. A run the walk started also ends by itself at its next frame once no walk holds for it
 *   (aw_interact.h AW_InteractFightBack), so no fighter the walk started outlives the walk.
 * AW_FightBackRunning: 1 while that fight goes on (on: while it has an enemy or one to take within its radius).
 * AW_FightBackCounts: the run's enemies met, killed and failed so far (a new run starts from 0). */
int AW_AutorestRecovery(unsigned long *request,int *injured,char *why,int size);
#define AW_FIGHT_BACK_OWNED 1   /* the walk's own fighter is told apart (tests/aga_fightback_glue_test.c) */
int AW_FightBackStart(char *why,int size,unsigned *owned);
void AW_FightBackEnd(unsigned owned);
int AW_FightBackRunning(void);
void AW_FightBackCounts(int *enemies,int *kills,int *fails);

/* the engine side (aw_fight.c) */
void AW_FightInit(void);
/* the stance function for other callers (the gameplay recorder, RECORDER-HELD-STATE-73): ask for STANCE (NONE, WEAPON,
 * FISTS or MAGIC) on behalf of WHO (a string that stays valid; it names the change in the stance lines); its result
 * line says when it is reached or why not. AW_FightStanceNow: the stance the hands show now (AW_STANCE_*). */
void AW_FightStanceAsk(int stance,const char *who);
int AW_FightStanceNow(void);
/* the executor's frame calls it before the frame's commands, a window open or not (aw_exec.c AW_ExecFrame); NULL
 * while no fight, no autoheal and no autorest is on */
extern void (*aw_fight_frame)(void);
#endif
