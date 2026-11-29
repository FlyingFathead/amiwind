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
    /* effects (later: magic effects; magnitudes, 0 = none) */
    float levitate,swift_swim,jump,slowfall,water_walking;
    int levitation_enabled;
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
#define AW_MOVE_GRAVITY 627.1152f        /* 8.96 m/s^2 x 69.99125 units a metre (components/misc/constants.hpp) */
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
#endif
