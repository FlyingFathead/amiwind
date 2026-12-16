/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SECURITY_H
#define AW_SECURITY_H
/* Locks, traps and repair with tools (LOCKPICK-OPEN-67, LOCKED-CONTAINERS-NEVER-OPEN-67, TRAPS-WHEN-OPENED-63,
 * REPAIR-WITH-TOOLS-70; docs/GAME_FORMULAS.md "Crime, sneaking, locks and detection"). The original's rules as OpenMW
 * 0.53 reads them (apps/openmw/mwmechanics/security.cpp, spelleffects.cpp Open and Lock, mechanicsmanagerimp.cpp
 * unlockAttempted; read, not copied), written as our own code:
 *   - a lockpick held in the right hand (aw_inventory.h AW_INV_TOOL): the attack on the aimed lock (a hinged door, a
 *     load door or a container) picks it: chance (0.2 Agility + 0.1 Luck + Security) x the pick's quality x the
 *     fatigue term + fPickLockMult x the lock level; a roll 0..99 at or below it unlocks it ("Open Lock", sLockSuccess,
 *     Security trained), else "Open Lock Fail" and sLockFail (sLockImpossible at a chance of 0 or less); one use spent
 *     either way, the pick gone with its last; an unlocked lock is not tried (no use spent). Nothing else is struck
 *     while a pick is held.
 *   - a probe held the same way (TRAPS-WHEN-OPENED-63): the attack on a trapped door or container disarms it: chance
 *     (0.2 Agility + 0.1 Luck + Security + fTrapCostMult x the trap spell's cost) x the probe's quality x the fatigue
 *     term; a roll at or below it disarms the trap for good ("Disarm Trap", sTrapSuccess, Security trained), else
 *     "Disarm Trap Fail" and sTrapFail (sTrapImpossible at 0 or less); a use spent either way; an untrapped object
 *     is not tried. A trap that springs on the one who opens it plays "Disarm Trap Fail", a key that disarms it
 *     "Disarm Trap" (aw_hinged_door.c through aw_trap_sound).
 *   - the Open spell (Touch, on the aimed lock when no actor is in reach; Target, on the lock its bolt reaches,
 *     OPEN-SPELL-TARGET-BOLT-LOCKS-70): its magnitude at or above the lock level unlocks it ("Open Lock",
 *     sMagicOpenSuccess), else "Open Lock Fail"; Lock: a magnitude above the level locks it to the magnitude ("Open
 *     Lock", sMagicLockSuccess).
 *   - picking, or casting Open on, an owned lock that is or ever was locked, or trapped, is trespassing (the crime
 *     rule of aw_crime.c, seen or not as it decides).
 *   - a repair hammer or tongs used from the inventory (REPAIR-WITH-TOOLS-70, mwmechanics/repair.cpp): the repair
 *     list; each try spends a use, then (0.1 Strength + 0.1 Luck + Armorer) x the fatigue term against a roll; a success
 *     adds max(1, fRepairAmountMult x quality x roll) points up to the full condition and trains Armorer.
 * Kept in saved games: a lock's change on the world change list (AW_ObjectLock), a tool's uses as its copy's
 * condition (the item instances), a trap's state as its named fact (aw_hinged_door.c). Nothing per frame: a press, a
 * cast, a use; the settings file (id1/security/settings.txt, tools/prepare_security.py, about 1 KB) read on the first
 * and kept. */

/* ---- the rules (aw_security_rules.c: pure, host tested in tests/aga_security_test.c) ---- */
typedef struct {float pick_lock_mult,trap_cost_mult,repair_amount_mult,fatigue_base,fatigue_mult;} aw_security_settings_t;
/* the masters' values: fPickLockMult -1, fTrapCostMult 0, fRepairAmountMult 3, fFatigueBase 1.25, fFatigueMult 0.5 */
void AW_SecurityDefaults(aw_security_settings_t *s);
/* a "set NAME VALUE" line of the settings file: 1 when NAME is one of them (VALUE taken) */
int AW_SecuritySetting(aw_security_settings_t *s,const char *name,float value);
/* the fatigue term (creaturestats.cpp getFatigueTerm): base - mult x (1 - current / maximum), the ratio never below 0,
 * a maximum of 0 counting as full */
float AW_SecurityFatigueTerm(const aw_security_settings_t *s,float current,float maximum);
/* Security::pickLock: (0.2 AGILITY + 0.1 LUCK + SECURITY) x QUALITY x FATIGUE_TERM + fPickLockMult x LEVEL */
float AW_SecurityPickChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                            float fatigue_term,int level);
/* Security::probeTrap: (0.2 AGILITY + 0.1 LUCK + SECURITY + fTrapCostMult x the trap spell's COST) x QUALITY x
 * FATIGUE_TERM */
float AW_SecurityProbeChance(const aw_security_settings_t *s,float agility,float luck,float security,float quality,
                             float fatigue_term,int cost);
/* the roll of a pick or a probe: AW_SEC_IMPOSSIBLE when CHANCE is 0 or less (no roll), else AW_SEC_SUCCESS when ROLL
 * (0..99) is at or below it, else AW_SEC_FAIL */
enum {AW_SEC_IMPOSSIBLE,AW_SEC_FAIL,AW_SEC_SUCCESS};
int AW_SecurityRoll(float chance,int roll);
/* the Open effect on a lock of LEVEL (LOCKED 1 while locked) with MAGNITUDE: AW_OPEN_UNLOCKS (at or above the level, and
 * locked), AW_OPEN_NOTHING (at or above it, not locked: no sound, no line), AW_OPEN_FAILS (below the level) */
enum {AW_OPEN_NOTHING,AW_OPEN_UNLOCKS,AW_OPEN_FAILS};
int AW_SecurityOpen(int level,int locked,int magnitude);
/* the Lock effect: 1 when MAGNITUDE is above LEVEL (the lock is set to the magnitude), else 0 (nothing happens) */
int AW_SecurityLock(int level,int magnitude);
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70: a Target spell's bolt that has flown FLOWN map units along its line and moves STEP
 * more this frame (STOPPED 1: the world stops it at the end of the step) reaches a lock DISTANCE along that line: 1
 * when it gets there, or when it stops at most AW_SEC_BOLT_SLACK short of it (the lock's collision stands before the
 * face the line meets: a doorway's frame, a chest's lid); 0 else, and for a distance or step that is not a number */
#define AW_SEC_BOLT_SLACK 12.0f
int AW_SecurityBoltReaches(float flown,float step,int stopped,float distance);
/* unlockAttempted: 1 when the attempt is trespassing: an OWNED lock that has a level now or in the data (ever locked),
 * or a trap */
int AW_SecurityTrespass(int owned,int level,int original,int trapped);
/* a tool's uses: the uses left of a copy whose condition share is SHARE (0..1) of USES (rounded, 0..USES); the share
 * that LEFT uses keep (0 when USES is 0) */
int AW_SecurityUsesLeft(float share,int uses);
float AW_SecurityUsesShare(int left,int uses);
/* REPAIR-WITH-TOOLS-70, Repair::repair (mwmechanics/repair.cpp 37-62): the chance (0.1 STRENGTH + 0.1 LUCK + ARMORER) x
 * FATIGUE_TERM; a ROLL (0..99) at or below it repairs by AW_SecurityRepairAmount: the larger of 1 and the whole part of
 * fRepairAmountMult x QUALITY x ROLL points; AW_SecurityRepaired: the points NOW + that, at most MAX */
float AW_SecurityRepairChance(float strength,float luck,float armorer,float fatigue_term);
int AW_SecurityRepairAmount(const aw_security_settings_t *s,float quality,int roll);
int AW_SecurityRepaired(int now,int amount,int max);
/* GEAR-DURABILITY-REPAIR-PLAY-73, the repair window's line: the chance in percent (the share of the rolls 0..99 at or
 * below CHANCE: its whole part + 1, 0 below 0, 100 from 99 on); the most one success restores (the amount of the
 * highest such roll, 0 when none succeeds); the fatigue share in percent (rounded; a maximum of 0 counts as full) */
int AW_SecurityRepairPercent(float chance);
int AW_SecurityRepairMost(const aw_security_settings_t *s,float quality,float chance);
int AW_SecurityFatiguePercent(float current,float maximum);

/* ---- the engine (aw_security.c) ---- */
void AW_SecurityInit(void);           /* AW_HingedDoorInit calls it */
/* the console words (aw_hinged_door's command: dbg door security / pick): FIRST the argument of the word */
void AW_SecurityCommand(int first);

/* What the other parts give it (their files define them; declared here, not in their headers, which the CHIM world's
 * stage keys read). */
/* aw_hinged_door.c: the hinged door of this frame's focus (its reference, its hinge, its name, its lock now and the
 * data's, 1 when the opening's story holds its lock); a door's lock now and the data's (a hinged door's D row, a load
 * door's K row); a locked or trapped door's owner (the O rows: an NPC, or a faction when *FACTION) */
int AW_HingedDoorAimed(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *story);
/* aw_hinged_door.c defines it, AW_SecurityInit sets it (NULL: silent): a trap sprung on the one who opened REFERENCE
 * (SPRUNG 1) or disarmed by its key (0) */
extern void (*aw_trap_sound)(unsigned reference,int sprung);
int AW_DoorLockLevel(unsigned reference,int *original);
int AW_DoorOwner(unsigned reference,char *owner,int size,int *faction);
/* aw_scene.c: the load door of this frame's focus */
int AW_SceneAimedLoadDoor(unsigned *reference,float origin[3],char *name,int size);
/* aw_scene.c: the use box of a load door of this map, by its reference (dbg goto and dbg interact measure it) */
int AW_SceneLoadDoorBox(unsigned reference,float lo[3],float hi[3]);
/* aw_inventory.c: the aimed container and its owner */
int AW_InventoryAimedContainer(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *owned);
int AW_InventoryContainerOwner(unsigned reference,char *owner,int *faction);
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70: the same three asked along the line of the view within REACH (a Target spell's
 * bolt flies along it from the eye: the whole of its flight), each by its own ray test as the crosshair's, *DISTANCE
 * where the line meets it (map units from the eye); 0 when none of that kind is in the line */
int AW_HingedDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,int *level,
                        int *original,int *story);
int AW_SceneLoadDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size);
int AW_InventoryContainerInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,
                                int *level,int *original,int *owned);
/* STATS-GYM-73 (docs/STATS_GYM.md): one pick or probe try as aw_security.c made it, told before its lock, sound, line
 * and skill use: the tool (its id, quality, uses before the try and its full uses), the lock (reference, level, trap
 * spell or NULL), the chance's inputs (agility, luck, Security, the fatigue term, the trap's cost), the chance, the
 * roll (0..99) and the result (AW_SEC_*). aw_gym.c sets aw_security_try (NULL elsewhere: one pointer test a try).
 * GYM-PICK-COPY-SWITCH-UNCHECKED-74: COPY names the copy in the hand: its instance's serial, 0 for the kind's only copy
 * (aw_state.h equipped_serial), so a log follows each copy's uses (a copy put away keeps them, OpenMW 0.53
 * mwworld/containerstore.cpp 397-400: a partly used item never stacks again). */
typedef struct {
    int probe;const char *tool;float quality;int uses_before,uses;unsigned long copy;
    unsigned reference;int level;const char *trap;
    float agility,luck,security,fatigue_term,chance;int roll,result,cost;
} aw_security_try_t;
extern void (*aw_security_try)(const aw_security_try_t *x);
/* the strike key's work with a pick or probe in the right hand on the lock of the frame's focus (the attack's own path,
 * aw_combat.c player_strike): 1 taken (a pick or probe in hand), 0 not */
int AW_SecurityStrike(void);

#endif
