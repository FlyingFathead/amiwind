/* SPDX-License-Identifier: GPL-2.0-or-later
 * Every humanoid animation group hooked up (ANIM-GROUPS-NOT-HOOKED-54, docs/ANIMKIT.md "Every group hooked up").
 *
 * The game logic (combat, the companion, the residents' idle, the walk) drives an actor through the animation kit's
 * engine groups (aw_anim.h: idle, walk, run, swim, hit, knock, death, attack, block, jump). For a skeletal actor (one
 * shared table per skeleton, aw_skel.h) this layer then picks the Morrowind group OpenMW's character controller would
 * play in the same state, by its rules (apps/openmw/mwmechanics/character.cpp, weapontype.cpp, aiwander.cpp; rules
 * read there and written here independently):
 *   moving:   walk/run/sneak/swimwalk/swimrun x forward/back/left/right by the motion against the facing, the
 *             weapon stance's own set (walkforward1h, runleft2c, sneakbackhh ...) with OpenMW's fallbacks
 *             (1s/1b/bow/1t -> 1h, 2b -> 2c, a missing swim group -> its land group, a missing run -> walk);
 *   turning:  turnleft/turnright (+ stance, swimturn*, spellturn* in the spell stance) while it turns on the spot;
 *   standing: idle, idle + stance (idlehh, idle1h, idle2c, idle2w, idlespell, idlecrossbow), idlesneak, idleswim,
 *             the wander idles idle2..idle9 by the package's chances, idlestorm in a storm;
 *   hit:      hit1..hitN at random (swimhit -> hit), knockdown, knockout (looped while out), the swim ones, shield;
 *   death:    death1..deathN at random, deathknockdown, deathknockout, swimdeath, swimdeathknockdown/-knockout;
 *   attack:   the weapon's own group (handtohand, weapononehand, weapontwohand, weapontwowide, bowandarrow,
 *             crossbow, throwweapon) between its "<chop|slash|thrust|shoot> start" and follow keys;
 *   cast:     spellcast between "<self|touch|target> start" and "... stop";
 *   equip:    the weapon's group "equip start" .. "equip stop" when it draws, "unequip ..." when it puts it away;
 *   jump:     jump + stance; pickprobe (a lockpick or probe used), inventory* (the inventory picture).
 * Pure functions (no engine state; aw_animpick_rules.inc, part of aw_animkit_rules.c), host-tested
 * (tests/aga_animpick_test.c). The engine side (the state of each skeletal actor, the frame) is in aw_animkit.c. */
#ifndef AW_ANIMPICK_H
#define AW_ANIMPICK_H

#define AW_PICK_NAME 24
#define AW_PICK_KEY 32

/* The weapon stance: OpenMW's weapon type numbers (ESM::Weapon::Type, the WPDT type of the user's own data):
 * 0 short blade, 1 long blade, 2 long blade two-handed, 3 blunt, 4 blunt two-close, 5 blunt two-wide, 6 spear,
 * 7 axe, 8 axe two-handed, 9 bow, 10 crossbow, 11 thrown; and these. */
enum {AW_PW_PICKPROBE=-4,AW_PW_HANDTOHAND=-3,AW_PW_SPELL=-2,AW_PW_NONE=-1,AW_PW_LAST=11};
/* What happens now: nothing (moving or standing), or a one-shot state. */
enum {AW_PE_NONE,AW_PE_HIT,AW_PE_KNOCKDOWN,AW_PE_KNOCKOUT,AW_PE_BLOCK,AW_PE_DEATH,AW_PE_ATTACK,AW_PE_CAST,
      AW_PE_EQUIP,AW_PE_UNEQUIP,AW_PE_JUMP,AW_PE_USE,AW_PE_INVENTORY,AW_PE_COUNT};
enum {AW_PM_NONE,AW_PM_FORWARD,AW_PM_BACK,AW_PM_LEFT,AW_PM_RIGHT,AW_PM_TURNLEFT,AW_PM_TURNRIGHT,AW_PM_COUNT};
enum {AW_PA_CHOP,AW_PA_SLASH,AW_PA_THRUST};
enum {AW_PR_SELF,AW_PR_TOUCH,AW_PR_TARGET};
enum {AW_PF_SMALL,AW_PF_MEDIUM,AW_PF_LARGE};

typedef struct {
    signed char weapon;        /* AW_PW_* or 0..AW_PW_LAST: the drawn weapon; AW_PW_NONE: nothing drawn */
    unsigned char event;       /* AW_PE_* */
    unsigned char move;        /* AW_PM_* (no event, or the stance's legs under a one-shot) */
    unsigned char run,sneak,swim,storm;
    unsigned char attack;      /* AW_PA_* (melee) */
    unsigned char follow;      /* AW_PF_*: the swing's follow-through by its strength */
    unsigned char range;       /* AW_PR_*: the spell's first effect's range */
    unsigned char idle;        /* 0, or 2..9: a wander idle (aiwander.cpp sIdleSelectToGroupName) */
    unsigned char knocked;     /* death after: 1 a knockdown, 2 a knockout */
    unsigned char roll;        /* 0..255: the random hit / death variant */
} aw_pick_state_t;

typedef struct {
    char group[AW_PICK_NAME];  /* the group to play (looked up in the actor's table, a view's own groups first) */
    char start[AW_PICK_KEY],stop[AW_PICK_KEY];   /* its text keys, "start" / "stop" for a whole group */
    unsigned char loop;        /* loops while the state holds (else held on its last frame) */
    char loop_start[AW_PICK_KEY],loop_stop[AW_PICK_KEY];  /* a held one-shot's inner loop (knockout), "" none */
    /* a weapon attack's key where the blow lands ("chop hit", "slash hit", "thrust hit") or the shot leaves ("shoot
     * release"), between start and stop; "" for every other pick (a creature's own attackN included) */
    char hit[AW_PICK_KEY];
    const char *rule;          /* the OpenMW rule it follows (the coverage report's "hooked by") */
    /* PLAYER-READY-MOVEMENT-39: the group the upper body holds while GROUP plays on the legs only, "" when GROUP is the
     * whole body. A stance with no moving or jump group of its own (the spell stance; the crossbow, whose one-handed
     * set serves its legs only; a weapon whose table lacks even the long blade's) moves on the plain or one-handed group
     * from the hips down and keeps its standing group (idlespell, idlecrossbow, idlesneak ...) on the torso and arms
     * (OpenMW 0.51 character.cpp fallbackShortWeaponGroup: BlendMask_LowerBody, under refreshIdleAnims; read, not
     * copied) */
    char upper[AW_PICK_NAME];
} aw_pick_t;

/* HAS: 1 when the actor's table has the group NAME (OpenMW Animation::hasAnimation). */
typedef int (*aw_pick_has_t)(void *context,const char *name);
/* The group to play in state S, with OpenMW's fallbacks; 0 when the table has none of them (the caller keeps what
 * plays: OpenMW keeps the previous animation or the idle). */
int AW_AnimPick(const aw_pick_state_t *s,aw_pick_has_t has,void *context,aw_pick_t *out);
/* ACTOR-ATTACK-ONE-CLOCK-69: the clock of a swing or shot played between a picked attack's start key (frame FROM),
 * its hit or release key (HIT) and its stop key (TO) of a table sampled at RATE frames a second, at the weapon's
 * SPEED (1 its own time; above 1 faster): 1 and *seconds (the span's time over SPEED) and *hit_fraction (the share of
 * it at which the hit key lies), so a swing whose frame is FROM + its progress x (TO - FROM) shows the HIT frame at
 * the moment the blow lands; 0 when a key is missing (-1), out of order or the span is empty, or RATE or SPEED is not
 * above 0. The original's rule: the weapon group's own section at its key times scaled by the weapon's speed, the
 * blow at its hit key (OpenMW 0.53 mwmechanics/character.cpp, read, not copied). Pure (tests/aga_attack_clock_test.c). */
int AW_PickAttackClock(int from,int hit,int to,float rate,float speed,float *seconds,float *hit_fraction);
/* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: a melee swing as the original plays it by its STRENGTH (0..1, the roll its damage
 * takes), in three sections of its group (OpenMW 0.53 mwmechanics/character.cpp updateWeaponState 1703-1810, a fighter's
 * hold in aicombat.cpp updateAttack 706-715; read, not copied): the wind-up from "<type> start" through "min attack"
 * to the point the strength reaches between "min attack" and "max attack" (calculateWindUp); the release from "max
 * attack", a weaker blow skipping more of its pre-hit part (1 - strength of the way to "min hit"), to "hit", where the
 * blow lands; the follow-through of the strength's size ("small" under 0.33, "medium" under 0.66, else "large":
 * AW_PickFollow) from its "follow start" to its "follow stop". KEYS: the frames of "<type> start", "min attack",
 * "max attack", "min hit" (-1: none, then the release skips by the whole pre-hit part), "hit", and the chosen size's
 * "follow start" and "follow stop". PLAN: the three sections' first and last frames (wind-up 0-1, release 2-3, follow
 * 4-5; fractions of a frame). 0 when a key is missing or out of order (the caller keeps the one span). Pure
 * (tests/aga_attack_clock_test.c, on the real keys of base_anim.nif). */
int AW_PickFollow(float strength);
int AW_PickSwingPlan(const int keys[7],float strength,float plan[6]);
/* the plan's time at RATE and SPEED and the share of it at which the blow lands (the end of the release); 0 when empty */
int AW_PickSwingClock(const float plan[6],float rate,float speed,float *seconds,float *hit_fraction);
/* the frame on screen at PROGRESS (0..1) through the plan's time: each section at the table's own pace, in turn */
float AW_PickSwingFrame(const float plan[6],float progress);
/* OpenMW CharacterController::getWeaponShortGroup / getWeaponAnimation (long group), "" for none. */
const char *AW_PickShortGroup(int weapon);
const char *AW_PickLongGroup(int weapon);
/* The wander idle by the package's eight chances (Idle2..Idle9) (aiwander.cpp getRandomIdle): ROLL_GATE 0..100
 * against fIdleChanceMultiplier x 100 (MULTIPLIER100), then one roll 0..100 per idle; the highest roll at or under
 * its own chance picks it. 0 = none (the plain idle). */
int AW_PickWanderIdle(const unsigned char chances[8],int multiplier100,int roll_gate,const unsigned char rolls[8]);

/* The player's assembled body in third person with a weapon (WEAPONS-57): the pick state from the first-person hand
 * state machine (aw_hand_models.h: HAND 1 drawing, 2 drawn, 3 swinging, 4 putting away; GOAL 1 = wants it drawn), the
 * drawn weapon's type (0..AW_PW_LAST; < 0 none), the legs' motion (AW_PM_*, RUN), the swing's attack (AW_PA_*) and
 * whether the player is in the air. 1 and *out filled when the weapon's stance plays; 0 when the body keeps its own
 * layout (nothing drawn, bare hands, swimming: SWIM). OpenMW 0.51 character.cpp updateWeaponState and
 * refreshMovementAnims: drawing plays "equip", putting away "unequip", a swing the weapon's chop/slash/thrust, else the
 * stance's idle, walk, run and jump groups (rules read there, written here). */
int AW_PickPlayerState(int weapon,int hand,int goal,int move,int run,int attack,int air,int swim,aw_pick_state_t *out);
/* PLAYER-ANIM-GROUPS-NOT-PLAYED-66 (v0.0.66): the player body's whole state, the stance above plus the groups the body
 * did not play: SNEAK (the sneak key or a script's ForceSneak) the sneak idle and gaits; TURN (AW_PM_TURNLEFT /
 * AW_PM_TURNRIGHT, 0 none) turning on the spot while standing, never while sneaking; REACT (AW_PE_HIT, AW_PE_KNOCKDOWN,
 * AW_PE_KNOCKOUT, 0 none) the hit recovery hit1..hitN by ROLL, the knockdown and the knockout, over any stance
 * (OpenMW 0.51 character.cpp refreshHitRecoilAnims, refreshMovementAnims: turning only standing, not sneaking).
 * With nothing drawn and none of these, 0: the body keeps its own layout; with fists drawing, swinging or putting away
 * too (the hand layer). */
typedef struct {int weapon,hand,goal,move,run,attack,air,swim,sneak,turn,react,roll;} aw_pick_player_t;
/* PLAYER-READY-MOVEMENT-39 (v0.0.71): every state of the assembled body goes through the one mapping, not only a drawn
 * weapon's: nothing drawn (the plain set: idle, walk/run/sneak x forward/back/left/right, turn, jump), the fists up with
 * nothing in the hand (WEAPON AW_PW_HANDTOHAND at HAND 2 too: idlehh, walkbackhh, runlefthh, sneakrighthh, turnlefthh,
 * jumphh) and swimming (swimwalk x the four directions, swimturn, idleswim; no stance in water, as the original). Before,
 * those states kept the body's own layout, which has the forward groups only: walking back or to the side played the
 * walk forward. Always 1 now (death is the caller's); a draw, swing or put-away in water shows the swim set. */
int AW_PickPlayerBody(const aw_pick_player_t *in,aw_pick_state_t *out);
/* PLAYER-READY-MOVEMENT-39: a draw, a put-away or a swing (S's event AW_PE_EQUIP, AW_PE_UNEQUIP, AW_PE_ATTACK) while the
 * legs have a group of their own (IN: moving, turning, sneaking or in the air) plays on the upper body only, the legs
 * going on with that group (OpenMW 0.51 character.cpp: the weapon groups at Priority_WeaponLowerBody under
 * Priority_Movement, Priority_Jump and Priority_SneakIdleLowerBody; read, not copied). 1 and *LEGS the legs' state
 * (the same stance, its move, turn, sneak or jump); 0 when the event poses the whole body (standing) or S is no such
 * event. Before, the swing posed the whole body: the legs stopped while the body went on. */
int AW_PickPlayerLegs(const aw_pick_player_t *in,const aw_pick_state_t *s,aw_pick_state_t *legs);
/* PLAYER-READY-MOVEMENT-39: the clock of a group a body plays round (a gait, a turn, a standing group), one per group
 * NAME: asked with the group it shows now, it goes on where that group was; another group starts from its "start". The
 * first round plays FROM to LTO ("start" to "loop stop"), then LFROM to LTO ("loop start" .. "loop stop", whose pose is
 * the loop start's again), as the original plays a looping group (OpenMW 0.51 mwrender/animation.cpp Animation::play and
 * handleTextKey: the loop keys met on the way; character.cpp refreshMovementAnims: "start it from the point it ended";
 * read, not copied); a group without loop keys (LFROM or LTO < 0) goes round from FROM to the frame before TO (its
 * "stop" is its "start"'s pose again, as the layout's loops: tools/npc_anim.py table_groups). FPS: the table's frames a
 * second; DT: seconds of the group's own time (the real time times its play rate). Returns the frame.
 * Before, the clock was the body's one pick clock and every change of the picked group set it back: an ended hit picked
 * again every frame (above) and its stance after it set it back twice a frame, so every gait showed its first frame. */
typedef struct {char group[AW_PICK_NAME];float t;unsigned char inner;} aw_pick_clock_t;
int AW_PickLoopStep(aw_pick_clock_t *c,const char *group,int from,int lfrom,int lto,int to,float fps,float dt);
/* PLAYER-READY-MOVEMENT-39: the frame of a jump group (FROM "start", LFROM "loop start", LSTOP "loop stop", TO "stop")
 * at PROGRESS (0..1) through the takeoff ("start" to "loop start", held there in the air) or, LANDING, the landing
 * ("loop stop" to "stop"), as the original plays it (OpenMW 0.51 character.cpp refreshJumpAnims). The stance's jump held
 * its loop start only: no takeoff, no landing. */
int AW_PickJumpFrame(int from,int lfrom,int lstop,int to,int landing,float progress);
/* PLAYER-SNEAK-NOT-HELD-69: a sneak gait's play rate (1 = the group's own time): the actor's SPEED (AmiWind units/s)
 * over the sneak animation's own speed, as OpenMW 0.53 character.cpp refreshMovementAnims plays a movement group at
 * the speed over that group's velocity (getVelocity of the current movement group); the original's third-person sneak
 * gait moves 33.5452 original units/s (character.cpp:745-747, beside walk 154.064 and run 222.857), 8.3863 AmiWind
 * units at the world's 0.25 scale. At least .25, at most 10 (the original's cap, maxSpeedMult; as aw_anim.c's walk).
 * The player body played its sneak gaits at the speed over the WALK's own speed (38.52), 4.6 times too slowly at a
 * sneak's pace: the legs barely moved while the body went on (it glided). */
#define AW_PICK_SNEAK_SPEED 8.3863f
float AW_PickSneakRate(float speed);

/* The coverage catalogue: every group of the humanoid animation files (base_anim, base_animkna, base_anim_female
 * and an NPC's own file), how the game logic reaches it. tools/anim_coverage.py reads this table from the source. */
typedef struct {const char *group;const char *hook;} aw_pick_catalogue_t;
extern const aw_pick_catalogue_t aw_pick_catalogue[];
extern const int aw_pick_catalogue_count;

/* ANIM-ALL-CHARACTERS-57: every animation mode a character has in the original, one state each, with the group the
 * original plays in it (the mode list config/anim-modes.json holds, tools/anim_modes.py checks the tables against).
 * KIND AW_PK_HUMANOID: the groups of the base game's humanoid file (base_anim.nif, 139 groups; an NPC, the player in
 * third person, a two-legged creature on the humanoid skeleton), each group's attacks, casts, draws and put-aways
 * apart; AW_PK_CREATURE: the states OpenMW plays a creature that is not two-legged in (its own files' groups only).
 * FAMILY AW_PFAM_*; VARIANT the key prefix of a section inside the group ("chop": "chop start"), "" the whole group;
 * FLAGS AW_PMF_*. VISIT is called once per mode in a fixed order; returns the count. Pure: no table, no memory. */
enum {AW_PK_HUMANOID,AW_PK_CREATURE,AW_PK_COUNT};
enum {AW_PFAM_IDLE,AW_PFAM_MOVE,AW_PFAM_SNEAK,AW_PFAM_TURN,AW_PFAM_SWIM,AW_PFAM_JUMP,AW_PFAM_DRAW,AW_PFAM_ATTACK,
      AW_PFAM_CAST,AW_PFAM_HIT,AW_PFAM_KNOCK,AW_PFAM_DEATH,AW_PFAM_BLOCK,AW_PFAM_USE,AW_PFAM_INVENTORY,AW_PFAM_CARRY,
      AW_PFAM_COUNT};
#define AW_PMF_FP 1        /* the original's first-person file (base_anim.1st.nif) has the group too */
#define AW_PMF_NAMED 2     /* no state of AW_AnimPick names it (the held light's torch group): checked by its name */
typedef struct {
    unsigned char kind,family,flags;
    char group[AW_PICK_NAME];
    const char *variant;
    aw_pick_state_t state;
} aw_pick_mode_t;
typedef void (*aw_pick_visit_t)(const aw_pick_mode_t *m,void *context);
int AW_PickModes(int kind,aw_pick_visit_t visit,void *context);
const char *AW_PickFamilyName(int family);
/* The verdict on mode M for a table: AW_PV_PRESENT the state plays M's group (and, with a variant, the group has its
 * "<variant> start" key); AW_PV_FALLBACK the state plays another group of the table, named in PLAYED (the rules'
 * fallback: runforward -> walkforward, swimhit1 -> hit1); AW_PV_NO_KEY M's group is there without the variant's key;
 * AW_PV_MISSING the state plays nothing. HAS the table's group lookup, KEY its key lookup (NULL: keys not checked). */
enum {AW_PV_PRESENT,AW_PV_FALLBACK,AW_PV_NO_KEY,AW_PV_MISSING,AW_PV_COUNT};
typedef int (*aw_pick_key_t)(void *context,const char *group,const char *key);
int AW_PickModeVerdict(const aw_pick_mode_t *m,aw_pick_has_t has,aw_pick_key_t key,void *context,char played[AW_PICK_NAME]);
/* The first-person hands' pose for mode M (the 28-frame stance contract of tools/prepare_hands.py and
 * tools/prepare_player_fp_parts.py: idle, draw, lower, one swing): 1 with STANCE the hands table's group ("1h", "sps",
 * "light") and *PART 0 idle, 1 draw, 2 lower, 3 the swing; 0 when the hands have no pose for it (a gait, a turn, a jump,
 * a hit, a slash or thrust: the swing is the chop's span). */
#define AW_PICK_STANCE 8
int AW_PickHandsPose(const aw_pick_mode_t *m,char stance[AW_PICK_STANCE],int *part);

/* Engine part (aw_animkit.c; dbg animkit pick). */
struct edict_s;
void AW_AnimPickInit(void);
/* sv_main.c SV_SendClientMessages: the picked frames in before the send, the drivers' frames back after it. */
void AW_AnimPickPreSend(void);
void AW_AnimPickPostSend(void);
/* An actor starts a cast (RANGE AW_PR_*: the spell's first effect): spellcast between its range's keys, over the rest
 * (the spell effects work's entry point). */
void AW_AnimPickCast(struct edict_s *e,int range);
/* Sneaking on or off (MWScript ForceSneak / ClearForceSneak): the sneak gaits and idlesneak. */
void AW_AnimPickSneak(struct edict_s *e,int on);
/* MWScript PlayGroup GROUP (COUNT 0) / LoopGroup GROUP COUNT: the group over what plays, once plus COUNT more; 1 played. */
int AW_AnimPickScripted(struct edict_s *e,const char *group,int count);
/* The actor's wander package idle chances Idle2..Idle9 (AI_W, AIWander): the wander idles while it stands. */
void AW_AnimPickIdleChances(struct edict_s *e,const unsigned char chances[8]);
/* The group the actor shows now (1), for dbg and tests. */
int AW_AnimPickGroup(struct edict_s *e,char *out,int size);
/* aw_mwhost.c: the type of the weapon an actor's record holds (OpenMW's weapon type 0..11), -1 none or no record. */
int AW_MwscriptWeaponType(struct edict_s *e);
#endif
