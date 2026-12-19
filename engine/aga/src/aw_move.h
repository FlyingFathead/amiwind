/* SPDX-License-Identifier: GPL-2.0-or-later
 * The player's movement speed by the original's rules (docs/PLAYER_MOVEMENT.md).
 *
 * aw_move_rules.c holds the rules as pure functions (host tested,
 * tests/aga_move_rules_test.c); aw_move.c gathers the inputs from the live
 * character sheet every frame and applies them in sv_user.c.
 *
 * The rules follow the original game as the OpenMW engine implements them
 * (reference: OpenMW 0.51 apps/openmw/mwclass/npc.cpp getMaxSpeed, getWalkSpeed,
 * getRunSpeed, getJump; mwclass/actor.hpp getSwimSpeedImpl; mwclass/actor.cpp
 * getCurrentSpeed, getEncumbrance; mwworld/class.cpp getNormalizedEncumbrance;
 * mwmechanics/character.cpp race weight, strafing, movement fatigue;
 * mwphysics/physicssystem.cpp jump fatigue). Independent code; the numbers come
 * from the game settings in the user's own master file at build time
 * (combat/settings.txt "move" lines, tools/prepare_combat.py).
 *
 * Superspeed (dbg superspeed on, AmiWind extension for debugging) bypasses all
 * of this: movement is then the fixed cl_forwardspeed / cl_movespeedkey path
 * exactly as before.
 */
#ifndef AW_MOVE_H
#define AW_MOVE_H

/* Game settings the movement rules read; names are the master file's GMST names. */
typedef struct {
    float fMinWalkSpeed,fMaxWalkSpeed,fEncumberedMoveEffect,fBaseRunMultiplier,fAthleticsRunBonus;
    float fSwimRunBase,fSwimRunAthleticsMult,fSneakSpeedMultiplier,fEncumbranceStrMult;
    float fMinFlySpeed,fMaxFlySpeed;
    float fJumpAcrobaticsBase,fJumpAcroMultiplier,fJumpEncumbranceBase,fJumpEncumbranceMultiplier;
    float fJumpRunMultiplier,fJumpMoveBase,fJumpMoveMult;
    float fFatigueRunBase,fFatigueRunMult,fFatigueSwimWalkBase,fFatigueSwimWalkMult;
    float fFatigueSwimRunBase,fFatigueSwimRunMult,fFatigueSneakBase,fFatigueSneakMult;
    float fFatigueJumpBase,fFatigueJumpMult,fFatigueBase,fFatigueMult;
    /* fall damage (v0.0.62, SCRIPTED-EVENT-FALLING-MAGE-61; OpenMW 0.51 mwmechanics/character.cpp getFallDamage) */
    float fFallDamageDistanceMin,fFallDistanceBase,fFallDistanceMult,fFallAcroBase,fFallAcroMult;
    /* the werewolf's run (v0.0.63, WEREWOLF-RUN-SPEED-63; OpenMW 0.51 mwclass/npc.cpp getMaxSpeed) */
    float fWerewolfRunMult;
    /* a creature's walk (v0.0.66, ACTOR-MECHANICS-USE-STATS-66; OpenMW 0.51 mwclass/creature.cpp getWalkSpeed) */
    float fMinWalkSpeedCreature,fMaxWalkSpeedCreature;
} aw_move_settings_t;
#define AW_MOVE_SETTING_COUNT 38

/* Everything the speed depends on, gathered in one place so later effects plug
 * in without rewriting the rules. Stats are the MODIFIED values (base +
 * modifiers - damage, plus Fortify/Drain/Damage once magic effects exist), read
 * live every frame, never baked. A zero field means "no effect". */
typedef struct {
    /* stats (now: the character sheet, aw_character) */
    float speed,athletics,acrobatics,strength;
    /* load (now: the carried items' weights; feather/burden later: magic effects) */
    float carried,feather,burden;
    /* actor scale: reference scale x race weight (now: the race's weight from the master file) */
    float scale;
    /* state */
    int running;        /* now: Shift (+speed) held */
    int sneaking;       /* now: the sneak key held on foot (AW_MoveSneaking, SNEAK-58) */
    int swimming;       /* now: the water movement path */
    int knocked;        /* now: knocked down / knocked out (combat input lock) */
    int paralyzed;      /* later: Paralyze effect */
    int dead;           /* now: health <= 0 */
    int godmode;        /* now: dbg godmode (no fatigue cost, Burden ignored) */
    int werewolf;       /* now: a script's BecomeWerewolf holds (aw_move_werewolf, v0.0.63): 1 the claws put away, 2
                         * readied (v0.0.69: npc.cpp getMaxSpeed runs faster only with nothing drawn; getEncumbrance:
                         * nothing carried weighs while it holds) */
    /* effects (magnitudes, 0 = none; levitate, jump and slowfall from the player's effects since v0.0.72, the others later) */
    float levitate,swift_swim,jump,slowfall,water_walking;
    int levitation_enabled;   /* since v0.0.72: the scripts' EnableLevitation / DisableLevitation (aw_story.h) */
    /* fatigue (now: the character sheet's fatigue; the jump uses its term) */
    float fatigue,fatigue_max;
} aw_move_inputs_t;

int AW_MoveSettingIndex(const char *name);
int AW_MoveSettingSet(aw_move_settings_t *s,const char *name,float value);
const char *AW_MoveSettingName(int index);
/* The original's values (Morrowind.esm), used only when the image carries no
 * move lines (an older image). */
void AW_MoveSettingsDefault(aw_move_settings_t *s);

/* All speeds below are in ORIGINAL units per second, before the actor scale. */
float AW_MoveCapacity(const aw_move_settings_t *s,const aw_move_inputs_t *in);
float AW_MoveEncumbrance(const aw_move_settings_t *s,const aw_move_inputs_t *in);   /* normalized; >1 = over */
float AW_MoveWalkSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in);
float AW_MoveRunSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in);
float AW_MoveSwimSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in);
float AW_MoveMaxSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in);
/* ACTOR-MECHANICS-USE-STATS-66: an NPC's or a creature's own top speed on foot or in the air, original units/s, from
 * its Speed and Athletics (OpenMW 0.51 mwclass/npc.cpp getMaxSpeed / getWalkSpeed / getRunSpeed for an NPC with
 * nothing carried; mwclass/creature.cpp getMaxSpeed / getWalkSpeed / getRunSpeed for a creature: fMinWalkSpeedCreature
 * + Speed / 100 x (fMaxWalkSpeedCreature - fMinWalkSpeedCreature), its run the same as its walk; a flyer by
 * fMinFlySpeed..fMaxFlySpeed on its Speed; a swimmer that speed on foot x (fSwimRunBase + Athletics / 100 x
 * fSwimRunAthleticsMult), mwclass/actor.hpp getSwimSpeedImpl). RUNNING picks an NPC's run; MEDIUM is AW_MEDIUM_*. Pure. */
enum {AW_MEDIUM_GROUND,AW_MEDIUM_AIR,AW_MEDIUM_WATER};
float AW_MoveActorSpeed(const aw_move_settings_t *s,int creature,int medium,float speed,float athletics,int running);
/* ACTOR-MECHANICS-USE-STATS-66 row 23 (OpenMW 0.51 npc.cpp / creature.cpp getMaxSpeed): BASE (AW_MoveActorSpeed) with
 * the actor's normalized LOAD (carried / capacity): 0 over 1; an NPC's speed, and a creature's flight, x (1 -
 * fEncumberedMoveEffect x LOAD); a creature's walk is not slowed below the limit. */
float AW_MoveActorLoaded(const aw_move_settings_t *s,int creature,int medium,float base,float load);
/* getCurrentSpeed x actor scale: factor = input 0..1, strafing (sideways) x 0.75. */
float AW_MoveCurrentSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in,float factor,int strafing);
/* Strafing in first person (character.cpp): |side| > |forward| * 2. */
int AW_MoveStrafing(float forward,float side);
float AW_MoveFatigueTerm(const aw_move_settings_t *s,const aw_move_inputs_t *in);
/* Initial jump velocity, original units/s (getJump); 0 when the actor cannot jump. */
float AW_MoveJumpVelocity(const aw_move_settings_t *s,const aw_move_inputs_t *in);
/* MAGIC-EFFECTS-PARITY-TABLE-72 (v0.0.72): getJump's terms, for the jump readout (dbg jump) and its test: the same sums
 * in the same order as AW_MoveJumpVelocity, which returns this VELOCITY. The terms are filled even when the actor cannot
 * jump (VELOCITY 0). Pure. */
typedef struct {
    float acrobatics;     /* the Acrobatics read (with its Fortify and Drain) */
    float skill_term;     /* fJumpAcrobaticsBase + (min(A, 50) / 15)^fJumpAcroMultiplier + 3 x max(A - 50, 0) x fJumpAcroMultiplier */
    float jump_term;      /* the Jump effect's magnitude x 64 */
    float load;           /* the normalized load (AW_MoveEncumbrance): over 1 = no jump */
    float load_term;      /* fJumpEncumbranceBase + fJumpEncumbranceMultiplier x (1 - load) */
    float run_term;       /* fJumpRunMultiplier while running, else 1 */
    float fatigue_term;   /* AW_MoveFatigueTerm */
    float velocity;       /* ((skill + jump) x load x run x fatigue + GravityUnits) / 3, original units/s; 0 = no jump */
    float air_factor;     /* AW_MoveAirFactor at that Acrobatics */
} aw_move_jump_terms_t;
void AW_MoveJumpTerms(const aw_move_settings_t *s,const aw_move_inputs_t *in,aw_move_jump_terms_t *t);
/* Fatigue lost per second of full movement input (running, swimming, sneaking;
 * plain walking costs nothing); 0 in godmode or above capacity. */
float AW_MoveFatigueRate(const aw_move_settings_t *s,const aw_move_inputs_t *in);
/* Fatigue lost per jump. */
float AW_MoveJumpFatigue(const aw_move_settings_t *s,const aw_move_inputs_t *in);
/* OpenMW DynamicStat::setCurrent: a loss never takes fatigue below 0 unless it already is. */
float AW_MoveFatigueAfter(float fatigue,float loss);
/* STORM-WALK-NOT-SLOWED-68 (v0.0.70): a storm's wind on a move. The rule is the original's as OpenMW 0.53 states it,
 * written independently: apps/openmw/mwphysics/movementsolver.cpp 179-186 multiplies the effective velocity of every
 * actor by 1 + fStromWalkMult x the cosine between the storm's direction and that velocity while the weather is a storm
 * (outdoors: mwworld/worldimp.cpp 2473-2486), so a move with the wind is faster and one into it slower (fStromWalkMult
 * 0.25 in Morrowind.esm: from x 0.75 head on to x 1.25 with it, x 1 across). WIND is the direction the storm blows in
 * the map's x/y (aw_weather.h AW_WeatherStorm: ash and blight away from Red Mountain, files/data-mw/scripts/omw/
 * weather.lua 5-12; a blizzard north), VELOCITY the move (3 values, its up part counts in its length as in OpenMW's
 * vector), MULT fStromWalkMult. 1 for no move. Pure. */
float AW_MoveStormFactor(const float wind[2],const float velocity[3],float mult);
#define AW_MOVE_STORM_WALK_MULT 0.25f    /* fStromWalkMult, Morrowind.esm (data built before v0.0.70 lacks the line) */

/* Falls (v0.0.62, SCRIPTED-EVENT-FALLING-MAGE-61), for the player and every actor. Rules from OpenMW 0.51, written
 * independently:
 * - mwphysics/physicssystem.cpp: Slowfall's factor is 1 - magnitude x 0.005, clamped to 0..1;
 * - mwphysics/movementsolver.cpp: each physics step (OpenMW's 1/60 s) the vertical speed loses gravity x step and,
 *   while falling, is multiplied by that factor;
 * - mwphysics/mtphysics.cpp: the fall height grows by every drop while in the air, and starts again at 0 on the
 *   ground, under water, while flying or while any Slowfall is on (so a Slowfall landing never hurts);
 * - mwmechanics/character.cpp getFallDamage and the landing: below fFallDamageDistanceMin nothing; above it the
 *   height less the minimum less 1.5 x Acrobatics and the Jump magnitude (never below 0), times fFallDistanceMult plus
 *   fFallDistanceBase, times fFallAcroBase + fFallAcroMult x (100 - Acrobatics); the health lost is that times
 *   (1 - 0.25 x the fatigue term), and the actor is knocked down when the damage is more than Acrobatics x the
 *   fatigue term. No damage landing in water, none in god mode. */
/* GravityUnits, original units/s^2: 9.8 x 64 units a yard (OpenMW 0.53 components/misc/constants.hpp; 0.51 had 8.96 m/s^2
 * x 69.99125 units a metre = 627.1152, 0.014 % less). In AmiWind units a quarter of it, 156.8: Quake's sv_gravity (800)
 * pulls 5.1 times as hard (PHYSICS-GRAVITY-SCALE-36), which the player's jump rules below replace. */
#define AW_MOVE_GRAVITY 627.2f
#define AW_MOVE_PHYSICS_STEP (1.0f/60.0f)
float AW_MoveSlowFallFactor(float magnitude);
/* one physics step of STEP seconds: the new vertical speed (original units/s, up positive) */
float AW_MoveFallStep(float vz,float step,float gravity,float slowfall);
float AW_MoveFallDamage(const aw_move_settings_t *s,float height,float acrobatics,float jump);
float AW_MoveFallHealthLoss(float damage,float fatigue_term);
int AW_MoveFallKnockdown(float damage,float acrobatics,float fatigue_term);
/* aw_move.c: the same with the image's settings (the player's and the actors' falls); *KNOCKDOWN may be NULL */
float AW_MoveFallLoss(float height,float acrobatics,float jump,float fatigue,float fatigue_max,int *knockdown);
/* aw_fall.c: the actors held on an object a script removes, and their falls (the HELD rows of the compiled scripts) */
void AW_FallInit(void);
void AW_FallTick(float dt);
extern int (*aw_fall_far_event)(int edict);   /* a live far event's actor: drawn past the draw distance (r_main.c) */
void AW_FallStatus(void);

/* Original units -> AmiWind units (tools/prepare_quake.py SCALE, the converter's world scale). */
#define AW_MOVE_UNIT_SCALE 0.25f

/* The jump, the air and Levitate (v0.0.72, JUMP-LEVITATE-ICARIAN-PHYSICS-72). The rules are the original's as OpenMW 0.53
 * computes them, written independently:
 * - mwmechanics/character.cpp 2198-2239: no jump while sneaking, swimming, flying or when getJump is 0; standing, the
 *   jump is straight up at getJump; moving, it goes along the move's direction and up, each part getJump x 0.707; in the
 *   air the move is the move on the ground x min(1, fJumpMoveBase + fJumpMoveMult x Acrobatics / 100), nothing upward;
 * - mwphysics/movementsolver.cpp 162-177 and 430-443: the jump's velocity becomes the actor's inertia; in the air the
 *   velocity is that move plus the inertia; each physics step (1/60 s) the inertia's up part loses GravityUnits x step,
 *   is multiplied by the Slowfall factor while falling and never falls faster than MaxFallSpeed, and its level part is
 *   multiplied by the Slowfall factor; on the ground, under water and while flying the inertia is 0; a collision does
 *   not change it (a ceiling holds a rising actor until its up part is spent; the ground is looked for only while that
 *   part is 0 or less, 381);
 * - flying (Levitate over 0 while the scripts allow levitation, mwworld/worldimp.cpp isFlying) moves along the view,
 *   pitch and yaw, at the fly speed (AW_MoveMaxSpeed), with no gravity and no inertia (movementsolver.cpp 162-167);
 * - mwmechanics/spelleffects.cpp 965-977: while the scripts disable levitation every Levitate effect is removed and the
 *   player told sLevitateDisabled. */
#define AW_MOVE_MAX_FALL_SPEED (-4005.5f)  /* MaxFallSpeed, original units/s (components/misc/constants.hpp) */
#define AW_MOVE_JUMP_SHARE 0.707f           /* a moving jump's share along and up (character.cpp) */
/* the air move's factor on the move: min(1, fJumpMoveBase + fJumpMoveMult x ACROBATICS / 100), not below 0 */
float AW_MoveAirFactor(const aw_move_settings_t *s,float acrobatics);
/* the jump's velocity from getJump V (any unit/s): (DX, DY) the move's direction on the map (any length; 0 0 standing);
 * OUT x, y, up */
void AW_MoveJumpVector(float v,float dx,float dy,float out[3]);
/* SECONDS of flight from the vertical speed *VZ (units/s, up positive) by OpenMW's physics steps of AW_MOVE_PHYSICS_STEP
 * (the last one shorter): each step the height moves by the speed at the step's start (OpenMW moves the actor, then
 * changes the inertia), then *VZ loses GRAVITY x step, is multiplied by SLOWFALL while below 0 and is kept at CAP (a
 * speed below 0) or above; XY (NULL: none) is multiplied by SLOWFALL each step while SLOWFALL is under 1. Returns the
 * height moved. Units: any, the same for all (the engine passes AmiWind units). At most 60 steps (a second). */
float AW_MoveFlightSteps(float *vz,float xy[2],float seconds,float gravity,float slowfall,float cap);

/* A script's angles and moves of an object (MWSCRIPT-SMALL-FUNCTIONS-62; OpenMW 0.51 transformationextensions.cpp
 * OpGetAngle, OpSetAngle, OpMove, worldimp.cpp rotateObject; written independently). The converter places an object
 * turned by the original's z rotation R (radians) at Quake yaw -R in degrees (tools/import_town.py, prepare_area.py),
 * so the original's z angle is minus the yaw; x is Quake's pitch and y its roll, as Rotate turns them. OpenMW keeps an
 * actor's z (and y) angle within -180..180 once it turns (rotateObject normalizeAngle) and its x within -90..90; an
 * object keeps the angle it was given. AXIS 'x', 'y' or 'z' ('u', 'v', 'w' the same axes); anything else reads 0 and
 * sets nothing (-1). Pure. */
float AW_MoveScriptAngle(const float quake[3],int axis,int actor);
/* the Quake angle index (0 pitch, 1 yaw, 2 roll) SetAngle writes, and the Quake degrees in *OUT; -1 an unknown axis */
int AW_MoveScriptAngleSet(int axis,float degrees,int actor,float *out);
/* Move AXIS by AMOUNT (AmiWind units): along the object's own axes (OpenMW: its attitude x the axis), the original's
 * x being Quake's forward, y its left and z its up, from AngleVectors' FORWARD, RIGHT and UP; 0 for an unknown axis */
int AW_MoveScriptLocal(const float forward[3],const float right[3],const float up[3],int axis,float amount,float out[3]);
/* MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): the angles of a placed OBJECT (scenery a script turns: a bar counter flap, a
 * Dwemer crank), not an actor's. OpenMW 0.53 turns an object by its three angles x first, about its own x axis, then y,
 * then z (mwworld/scene.cpp makeInversedOrderObjectOsgQuat, the order World::rotateObject takes by default,
 * worldimp.cpp; OpRotate adds to one angle, transformationextensions.cpp 628-651), each clockwise (Quat(angle, -axis)).
 * A placement's Quake angles turn it roll first about the model's x, then pitch about its y, then yaw about z
 * (r_bsp.c R_BuildBmodelRotation, chim_placed_clip.c ChimPlaced_AnglesMatrix): so the original's x is minus the roll,
 * y minus the pitch and z minus the yaw. AW_MoveScriptObjectTurn: the turn of DEGREES about AXIS into OUT (pitch,
 * yaw, roll), 0 for an axis that is not x, y or z (OpenMW turns nothing then). AW_MoveScriptObjectAngle: the
 * original's angle on AXIS of Quake angles QUAKE (0 for another axis). AW_MoveScriptObjectAngleSet: the Quake angle
 * index SetAngle writes and its value in *OUT, -1 for another axis. Pure. */
int AW_MoveScriptObjectTurn(int axis,float degrees,float out[3]);
float AW_MoveScriptObjectAngle(const float quake[3],int axis);
int AW_MoveScriptObjectAngleSet(int axis,float degrees,float *out);

/* aw_move.c: the engine side. AW_MoveInit registers aw_superspeed and the
 * superspeed command and sets sv_user.c's hooks: the ground/air move and the
 * water move get the original's speed (AmiWind units/s) unless superspeed is
 * on; after each move, the fatigue cost of running/swimming and of a jump. */
void AW_MoveInit(void);
int AW_MoveSuperspeed(void);
/* DBG-SUPERSPEED-62: while superspeed is on, the movement rules read Speed, Athletics and Acrobatics as this (the
 * game's maximum for a skill and an unfortified attribute) and the player's fatigue is filled every move
 * (aw_combat.c AW_CombatPlayerFatigueFill): endless stamina. The character sheet is never written. */
#define AW_MOVE_SUPERSPEED_STAT 100.0f
/* SNEAK-58: 1 while the player sneaks (the sneak key, on foot, not swimming, not in noclip). */
int AW_MoveSneaking(void);
/* DBG-INTERACT-PLACE-POINT-CROUCH-74: how far the eye the view is drawn from lies under the server's standing eye
 * (origin + view_ofs) while the player P sneaks: AW_MOVE_SNEAK_EYE_DROP of the eye's height over his feet (view.c
 * SNEAK_DROP, the drop the view eases to; aw_combat.c SNEAK_EYE_DROP, the melee's); 0 standing, and for any edict but
 * the player's. The use key's focus looks from there (aw_scene.c, aw_inventory.c, aw_hinged_door.c), as the original's
 * looks from its camera, which the sneak stance lowers (OpenMW 0.51 mwworld/player.cpp: the sneak offset
 * i1stPersonSneakDelta; mwworld/worldimp.cpp getFocusObject: the ray from the camera). The magnitude is ours, an
 * approximation (view.c); the original's GMST i1stPersonSneakDelta is 10 of its units, 2.5 of ours. */
#define AW_MOVE_SNEAK_EYE_DROP .25f
struct edict_s;
float AW_MoveEyeDrop(const struct edict_s *p);
/* PLAYER-SNEAK-NOT-HELD-69: the sneak key's press, in play with the player's controls allowed (cl_input.c IN_SneakDown):
 * with aw_sneak_toggle 1 (the default) it turns the sneak on or off; with 0 the key is held. AW_MoveSneakOn / Set: the
 * toggled state (New Game clears it, aw_loadfail.c). */
void AW_MoveSneakPress(void);
int AW_MoveSneakOn(void);
void AW_MoveSneakSet(int on);
/* MWSCRIPT-GAP-FUNCTIONS-62: 1 while a script's ForceSneak holds the player in the sneak stance (aw_mwhost.c). */
extern int aw_move_force_sneak;
/* MWSCRIPT-GAPS-63: 1 while a script's ForceRun makes the player run (aw_mwhost.c). */
extern int aw_move_force_run;
extern int aw_move_force_jump,aw_move_force_move_jump;   /* v0.0.63: ForceJump / ForceMoveJump (aw_mwhost.c) */
int AW_MovePlayerRunning(void);   /* v0.0.63: GetPCRunning: the last move ran (not sneaking, not swimming) */
/* WEREWOLF-RUN-SPEED-63: 1 while the player is in werewolf form (aw_mwhost.c sets it with the form). */
extern int aw_move_werewolf;
/* WEREWOLF-PLAYER-NO-ATTACK-73 (v0.0.74): the player's WolfRun, the werewolf's panting loop. OpenMW 0.51
 * mwmechanics/character.cpp 2516-2544 (read, not copied): the player only, while he moves (MOVING), with no weapon type
 * (the claws put away: IN's werewolf 1; or being put away, the hands' goal already 0), in the form, alive, not knocked
 * down (the hit state none), running, not sneaking, not swimming. 1: it plays (looped), 0: it stops. Pure. */
int AW_MoveWolfRunSound(const aw_move_inputs_t *in,int moving);
/* The rule for the player's last move (aw_move.c, the move's after step); the script host plays the loop (aw_mwhost.c
 * wolf_run_tick). 0 out of the form. */
int AW_MoveWolfRun(void);
/* The player's inputs as the rules see them this frame (live character sheet). */
void AW_MovePlayerInputs(aw_move_inputs_t *in);
/* ENCUMBRANCE-INCOMPLETE-61 (INVENTORY-ORIGINAL-LIMITS-61): the magnitudes of the Burden and Feather effects on the
 * player now (0 = none), set by the spell effects whenever they change (v061-magic, SPELL-EFFECTS-57); kept until set
 * again, not saved (the effects themselves are). AW_PlayerEncumbrance: OpenMW Actor::getEncumbrance (carried + Burden,
 * Burden not in godmode, - Feather, never below 0), with the capacity (Strength x fEncumbranceStrMult) in *CAPACITY. */
#define AW_ENCUMBRANCE_EFFECTS 1
void AW_EncumbranceSetEffects(float burden,float feather);
float AW_PlayerEncumbrance(float *capacity);
/* DBG-NOBURDEN-62: dbg noburden / unburdened / noweight, a debug mode (not saved, off at New Game): while on, the
 * encumbrance is 0 in every rule (AW_MoveNoBurden: the load, Burden and Feather taken as 0, so no slower walk, run,
 * swim or jump, no load in the fatigue costs or the rest, never over-encumbered), and the inventory's burden bar shows
 * the real load over AW_MOVE_NOBURDEN_SHOWN. That number: the bar's text field holds 28 characters of the 4-pixel font
 * (114 pixels) for "load/capacity", and OpenMW 0.51 shows the capacity as a whole number (inventorywindow.cpp
 * updateEncumbranceBar); six nines leave the load as many digits as the capacity. The original's real capacity is
 * Strength x fEncumbranceStrMult (5), 500 at Strength 100. */
#define AW_MOVE_NOBURDEN_SHOWN 999999.0f
void AW_MoveNoBurden(aw_move_inputs_t *in);
int AW_MoveNoBurdenOn(void);
void AW_MoveNoBurdenSet(int on);
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72 (v0.0.72): aw_jump_rules 1 (the default, also in id1/default-game.cfg) = the player's
 * jump, air move, fall and Levitate by the rules above (aw_move.c: the jump in its after-move step, the air move and the
 * flight in sv_user.c SV_AirMove through aw_move_air, the gravity in aw_walk.c AW_WalkPlayer through aw_walk_fall and
 * aw_walk_levitating); 0 = the method before: the game logic's fixed jump (world.qc PlayerPreThink, 150 units/s), Quake's
 * air acceleration and sv_gravity. Superspeed, noclip and dbg vanish keep the method before. Not saved. The player's air
 * inertia (AW_MoveAirInertia, AmiWind units/s, x and y) is game state: New Game sets it to 0 (aw_loadfail.c). */
int AW_MoveJumpRules(void);
void AW_MoveAirInertia(float xy[2]);
void AW_MoveAirReset(void);
/* what the rules did (tests/aga_jump_test.c, the status line): jumps made, the last jump's getJump (original units/s),
 * the last landing's fall height (original units), Levitate effects taken off while levitation was disabled; any NULL */
void AW_MoveJumpStatus(unsigned long *jumps,float *last_jump,float *landed_height,unsigned long *levitate_removed);
/* MAGIC-EFFECTS-PARITY-TABLE-72 (v0.0.72): the last jump the rules made, as dbg jump prints it (aw_jump_status), so a
 * jump's length in play can be set against getJump's inputs: the terms at the take-off, the race's weight, the load and
 * the fatigue, the take-off velocity, and the flight measured from where it left the ground to where it ended. */
typedef struct {
    aw_move_jump_terms_t terms;   /* getJump's terms at the take-off */
    float scale;                  /* the race's weight (x the reference scale): the scale of the level part */
    float carried,burden,feather,capacity,fatigue,fatigue_max;
    int running,moving;           /* the run key held; a moving jump (along the last move), else straight up */
    float velocity[3];            /* the take-off velocity, AmiWind units/s */
    float from[3],to[3];          /* the origin at the take-off and where the flight ended, AmiWind units */
    float peak;                   /* the highest origin z in the flight, AmiWind units */
    float air;                    /* seconds from the take-off to the end (0 while still in the air) */
    int end;                      /* 0 still in the air, 1 on the ground, 2 in deep water, 3 flying (Levitate) */
} aw_move_jump_record_t;
#define AW_MOVE_JUMP_END_AIR 0
#define AW_MOVE_JUMP_END_GROUND 1
#define AW_MOVE_JUMP_END_WATER 2
#define AW_MOVE_JUMP_END_FLYING 3
/* 0 when the rules made no jump since the start (R untouched) */
int AW_MoveJumpLast(aw_move_jump_record_t *r);
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75 (aw_move.c; dbg goto ... fly, aw_interact.c): 1 while the player flies (a
 * Levitate magnitude over 0 while the scripts allow levitation and nothing paralyses him, under the rules: the test the
 * move itself makes), with his fly speed in AmiWind units/s in *SPEED (may be NULL); 0 with why not in *WHY (may be
 * NULL): "no game", "the jump rules are off, or superspeed, noclip or dbg vanish is on", "no Levitate effect on him",
 * "the scripts disable levitation here (DisableLevitation)" or "he is paralysed". */
int AW_MoveLevitating(float *speed,const char **why);
/* 1 while dbg levitate's own Levitate is on the player (DBG-LEVITATE-73): a flight then is no proof of the game's */
int AW_MoveDebugLevitate(void);
/* DBG-NOCLIP-USE-PROMPT-HIDDEN-75: the noclip command's word (host_cmd.c Host_Noclip_f; tests/aga_move_rules_test.c).
 * ARG NULL or empty: noclip the other way from NOW (1 while it is on); on, true or 1: on; off, false or 0: off (any
 * case); -1 any other word, refused. */
int AW_NoclipWanted(const char *arg,int now);
/* the use line (the aimed thing's name and its action line, aw_scene.c AW_SceneDraw): drawn while WALKING; in NOCLIP
 * only with NOCLIP_USE (dbg noclip use on, aw_noclip_use; default off, the debug flight's own look); never in another
 * movement (fly). Inline here: aw_scene.c calls it, and the scene's native tests build aw_scene.c without
 * aw_move_rules.c */
static inline int AW_UseLineShown(int walking,int noclip,int noclip_use) {return walking || (noclip && noclip_use);}
#endif
