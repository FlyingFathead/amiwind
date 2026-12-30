/* SPDX-License-Identifier: GPL-2.0-or-later
 * Melee combat for every NPC (docs/COMBAT.md). aw_combat_rules.c holds the
 * rules as pure functions (host tested); aw_combat.c runs them on edicts;
 * aw_arena.c is the Vivec Arena debug minigame that exercises them.
 *
 * The rules follow the original game's melee rules as the OpenMW engine
 * implements them (reference: OpenMW 0.51 apps/openmw/mwmechanics/combat.cpp,
 * creaturestats.cpp, mwclass/npc.cpp, files/data-mw/scripts/omw/combat/
 * local.lua). Independent code; the numbers come from the game settings in
 * the user's own master file at build time (combat/settings.txt).
 */
#ifndef AW_COMBAT_H
#define AW_COMBAT_H
#include "aw_actorstate.h"

/* Attribute and skill indices of the original data (NPDT order). */
enum {AW_STR,AW_INT,AW_WIL,AW_AGI,AW_SPD,AW_END,AW_PER,AW_LUC};
enum {
    AW_SK_BLOCK=0,AW_SK_ARMORER=1,AW_SK_MEDIUM=2,AW_SK_HEAVY=3,AW_SK_BLUNT=4,AW_SK_LONG=5,
    AW_SK_AXE=6,AW_SK_SPEAR=7,AW_SK_UNARMORED=17,AW_SK_LIGHT=21,AW_SK_SHORT=22,AW_SK_MARKSMAN=23,AW_SK_H2H=26
};
enum {AW_ATTACK_CHOP,AW_ATTACK_SLASH,AW_ATTACK_THRUST};
enum {AW_HIT_MISS,AW_HIT_BLOCKED,AW_HIT_FATIGUE,AW_HIT_HEALTH};
/* Combat voice events (aw_combat_voice): the fight starts (once, on the calm to
 * hostile transition: the aggro line), the NPC swings (a taunt/attack chance),
 * it takes a hit, it flees, it dies. No event but DEATH follows a death. The
 * receiver owns the speech rules: the original odds, a taunt cooldown, no
 * repeat or overlap per actor, DEATH and HIT over taunts, a bound on voices
 * at once (docs/ROADMAP.md, combat speech). */
enum {AW_VOICE_START,AW_VOICE_SWING,AW_VOICE_HIT,AW_VOICE_FLEE,AW_VOICE_DEATH};

/* Game settings the rules read; names are the master file's GMST names. */
typedef struct {
    float fFatigueBase,fFatigueMult,fCombatDistance,fHandToHandReach;
    float fMinHandToHandMult,fMaxHandToHandMult,fHandtoHandHealthPer;
    float fDamageStrengthBase,fDamageStrengthMult,fCombatArmorMinMult,fCombatKODamageMult;
    float fCombatCriticalStrikeMult,fKnockDownMult,iKnockDownOddsBase,iKnockDownOddsMult;
    float fFatigueAttackBase,fFatigueAttackMult,fWeaponFatigueMult;
    float fFatigueReturnBase,fFatigueReturnMult,fUnarmoredBase1,fUnarmoredBase2;
    float iBlockMinChance,iBlockMaxChance,fSwingBlockBase,fSwingBlockMult,fBlockStillBonus;
    float fFatigueBlockBase,fFatigueBlockMult,fWeaponFatigueBlockMult;
    float fCombatBlockLeftAngle,fCombatBlockRightAngle,fCombatDelayNPC;
    float fNPCHealthBarTime,fNPCHealthBarFade,fWeaponDamageMult;
    /* v0.0.63 (HIT-CHANCE-CHECK-62, ENEMY-HEALTH-BAR-62): the hit contact's angle tolerances (OpenMW 0.51 combat.cpp
     * getHitContact: the sine of the tolerance angle times 90) and the defence of Chameleon and Invisibility (getHitChance) */
    float fCombatAngleXY,fCombatAngleZ,fCombatInvisoMult;
} aw_combat_settings_t;
#define AW_COMBAT_SETTING_COUNT 39

/* The aggro and flee ratings' game settings (combat/settings.txt "ai NAME VALUE" lines, tools/prepare_combat.py AI_SETTINGS;
 * the master file's GMST names). Kept apart from the melee settings: an image without them still fights, only the
 * aggro and flee rules are unavailable. */
typedef struct {
    float iFightDistanceBase,fFightDistanceMultiplier,fFightDispMult;
    float fAIFleeHealthMult,fAIFleeFleeMult,fAIMeleeWeaponMult,fAIMeleeArmorMult;
} aw_combat_ai_t;
#define AW_COMBAT_AI_COUNT 7
int AW_CombatAiSet(aw_combat_ai_t *a,const char *name,float value);
const char *AW_CombatAiName(int index);

/* One fighter's sheet: about 150 bytes. Values as the original data holds
 * them (attributes and skills 0..255, dynamic stats as floats). */
typedef struct {
    char id[32],name[32];
    short level;
    unsigned char attributes[8],skills[27];
    unsigned char fight,flee,shield;    /* shield: carries one (can block) */
    unsigned char weapon;               /* 0 hand to hand, else 1 + original weapon type */
    unsigned char weapon_skill;         /* skill index the weapon uses */
    unsigned char damage[3][2];         /* chop, slash, thrust: min, max */
    float reach,speed,weight,armor;     /* weapon reach/speed/weight; armour rating */
    float health,health_max,fatigue,fatigue_max,magicka;
    unsigned char knocked;              /* 1 knocked down (hit), 2 knocked out (fatigue) */
    unsigned char dead,aware,moving,attacking;
    unsigned char staggered;            /* hit recovery: cannot block */
    unsigned char shield_class;         /* 0 light, 1 medium, 2 heavy (its block sound) */
    unsigned char block_off;            /* not ready to block (OpenMW isReadyToBlock): the player not
                                           holding the block button with aw_combat_block 1 (AmiWind extension) */
    unsigned char creature;             /* 0 an NPC or the player; 1 a creature striking with its own attacks
                                           (damage = its record's chop/slash/thrust); 2 a bipedal creature (hand to
                                           hand, its combat skill); AW_CombatCreatureSheet */
    /* RESIST-NORMAL-WEAPONS-61 (OpenMW 0.51 combat.cpp resistNormalWeapon, isNormalWeapon), in the padding before
     * hit_classes: as an attacker, 1 when the weapon in its hand is ordinary (not silver, magical or enchanted); as a
     * victim, its Resist Normal Weapons less its Weakness to Normal Weapons in percent (set before each swing at it) */
    unsigned char weapon_normal;
    short resist_normal;
    /* HIT-CHANCE-CHECK-62 (OpenMW 0.51 combat.cpp getHitChance, creaturestats.cpp getEvasion), set from the actor's
     * active effects before each swing (aw_combat.c hit_effects; 0 without an effect list): as an attacker, Fortify
     * Attack less Blind; as a victim, Sanctuary (at most 100, part of the evasion: none while down or unaware) and the
     * Chameleon and Invisibility defence (AW_CombatUnseen, counted while its fatigue is not below 0) */
    short attack_mod;
    unsigned char sanctuary,unseen;     /* 0..100 and 0..200: the 4 bytes keep the sheet at 184 */
    unsigned int hit_classes;          /* the armour a blow can land on, 2 bits per AW_CombatArmorHitSlot slot: 0 none,
                                           1 light, 2 medium, 3 heavy (its hit sound; sheet field 12); AW_HIT_CLASS */
    float weapon_health,weapon_health_max,shield_health,shield_health_max;  /* condition; max 0 = unknown (full) */
    /* ACTOR-MECHANICS-USE-STATS-66 (OpenMW 0.51 combat.cpp applyFatigueLoss and blockMeleeAttack): the load over the
     * capacity (Class::getNormalizedEncumbrance); each swing costs fFatigueAttackMult x it more fatigue, each block
     * fFatigueBlockMult x min(1, it). The player's from the inventory every frame; 0 for an actor whose load is not
     * counted (+4 bytes: the sheet is 188) */
    float encumbrance;
    /* ACTOR-MECHANICS-USE-STATS-66 row 4 (OpenMW 0.51 combat.cpp getHandToHandDamage, getHitChance, blockMeleeAttack):
     * 1 while a Paralyze effect holds it, set before each swing at it (hit_effects): a punch then does health damage,
     * it has no evasion and cannot block, as when knocked down; the knockdown's extra damage (fCombatKODamageMult) is
     * not counted for it (+4 bytes with the padding: the sheet is 192) */
    unsigned char paralyzed;
    /* COMBAT-SHIELD-EFFECT-NO-ARMOR-61, COMBAT-ACTOR-EFFECTS-NOT-IN-BLOWS-69 (OpenMW 0.53 files/data-mw/scripts/omw/combat/
     * common.lua getArmorRating 114-146 and adjustDamageForArmor 167-171, mwclass/npc.cpp and creature.cpp getArmorRating;
     * read, not copied): the magnitude of the Shield effects on it in whole points, set before each swing at it
     * (hit_effects; 0 without an effect list), added to the armour rating a blow on it is lowered by. A creature's rating
     * is this alone (its worn pieces do not count). In the padding: the sheet stays 192 bytes */
    short armor_magic;
} aw_fighter_t;
#define AW_HIT_CLASS(f,slot) ((int)(((f)->hit_classes>>(2*(slot)))&3u))
/* Two-handed weapon types (and hand to hand, which OpenMW's weapon table also marks
 * two-handed): no shield block. weapon = 1 + original type; bows (10) and crossbows (11) are two-handed too
 * (OpenMW weapontype.cpp), thrown weapons (12) are not. */
#define AW_TWO_HANDED(w) ((w)==0 || (w)==3 || (w)==5 || (w)==6 || (w)==7 || (w)==9 || (w)==10 || (w)==11)

/* Deterministic rolls: one xorshift32 per encounter (seeded). */
typedef struct {unsigned long state;} aw_combat_rng_t;
void AW_CombatSeed(aw_combat_rng_t *r,unsigned long seed);
/* the gameplay recorder's seed for the fights (aw_recorder.c frame 0; 0 when it stops): GAME-RECORDER-FIGHT-SEED-61 */
void AW_CombatRecorderSeed(unsigned long seed);
/* the machine's boot seed for the per-encounter seeds (sys_amiga.c, once at boot; 0 = the fixed seeds of before) */
void AW_CombatBootSeed(unsigned long seed);
int AW_CombatRoll100(aw_combat_rng_t *r);           /* 0..99, as roll0to99 */
float AW_CombatRoll01(aw_combat_rng_t *r);          /* 0..1 inclusive, as rollClosedProbability */

/* One resolved swing, for the readout and the HUD. */
typedef struct {
    int chance,roll,outcome,critical,knockdown,blocked_roll,block_chance;
    int miss_style;                     /* a miss: 1 dodge, 2 block-like (AmiWind extension presentation) */
    int weapon_broke,shield_broke;
    float strength,damage,raw,weapon_wear;
    int no_effect;                      /* RESIST-NORMAL-WEAPONS-61: an ordinary weapon on a full resistance (the
                                           game setting sMagicTargetResistsWeapons is shown to the player) */
} aw_swing_t;
/* RESIST-NORMAL-WEAPONS-61: the damage factor of an ordinary weapon (NORMAL) on a victim with Resist minus Weakness
 * to Normal Weapons RESIST (a fraction): 1 - min(1, RESIST), and *NO_EFFECT 1 at a full resistance (OpenMW 0.51
 * combat.cpp resistNormalWeapon); 1 for a weapon that is not ordinary. Pure. */
float AW_CombatNormalWeaponFactor(int normal,float resist,int *no_effect);
/* OpenMW isNormalWeapon: WPDT FLAGS (1 magical, 2 silver) and the enchantment (an enchanted weapon is magical: the
 * setting "enchanted weapons are magical", true by default). Pure. */
int AW_CombatIsNormalWeapon(int flags,int enchanted);
/* GODMODE-COMBAT-DAMAGE-61 (OpenMW 0.51 npc.cpp, combat.cpp): after a resolved swing, a god-mode player as the VICTIM
 * gets back its health, fatigue, standing and life (BEFORE: the sheet before the swing; the swing's damage and knockdown
 * zeroed), and as the ATTACKER its fatigue and its weapon's condition (no wear, no break). Pure. */
void AW_CombatGodVictim(aw_fighter_t *v,const aw_fighter_t *before,aw_swing_t *out);
void AW_CombatGodAttacker(aw_fighter_t *a,const aw_fighter_t *before,aw_swing_t *out);
/* GODMODE-LAVA-DEATH-62 (aw_combat_rules.c): world damage held back in god mode (1, added to *HELD), and the health a
 * script or a spell effect leaves a god-mode player (never below what it had; a heal lands) */
int AW_CombatGodWorldDamage(int god,float damage,float *held);
float AW_CombatGodHealth(int god,float before,float after,float maximum);
#define AW_WEAPON_MAGICAL 1
#define AW_WEAPON_SILVER 2
#define AW_EFFECT_WEAKNESS_NORMAL_WEAPONS 36
#define AW_EFFECT_RESIST_NORMAL_WEAPONS 98
/* HIT-CHANCE-CHECK-62: the effects of the hit chance (the ESM numbers; Chameleon 40 and Invisibility 39 are aw_effects.h's) */
#define AW_EFFECT_SANCTUARY 42
#define AW_EFFECT_BLIND 47
#define AW_EFFECT_FORTIFY_ATTACK 117
/* The Chameleon and Invisibility defence of a victim (OpenMW 0.51 combat.cpp getHitChance): min(100, fCombatInvisoMult x
 * Chameleon) + min(100, fCombatInvisoMult x Invisibility), rounded. Pure. */
unsigned char AW_CombatUnseen(const aw_combat_settings_t *s,float chameleon,float invisibility);
/* The player's melee contact (OpenMW 0.51 combat.cpp getHitContact with isInMeleeReach), pure: TO is the vector from
 * the attacker's position (its feet) to the target's in game units, EYE the attacker's eye height over its feet,
 * HEIGHT the target's own height, GAP the distance between their bounds, DZ the height difference of their feet,
 * REACH the weapon's reach, FORWARD the attacker's view direction (unit vector, its z the sine of looking up). 1 when
 * the target is in reach (gap and |dz| under REACH, DZ_EXTRA added to the height allowance for a flyer, as the flyer's
 * own strike allows), in front, within asin(fCombatAngleXY / 90) to the side, and its body within fCombatAngleZ / 90
 * of the view's sine up or down. */
int AW_CombatContact(const aw_combat_settings_t *s,const float to[3],float eye,float height,float gap,float dz,
                     float reach,float dz_extra,const float forward[3]);
/* aw_combat_dice: 1 (default) the original rolls; 0 (AmiWind extension) no dice:
 * every swing in reach hits, nothing is blocked, knockdown by the damage threshold
 * alone, NPC swing strength the mean. docs/COMBAT.md. */
extern int aw_combat_dice;
int AW_CombatCanBlock(const aw_combat_settings_t *s,const aw_fighter_t *v,float angle);
int AW_CombatBestAttackPlayer(const aw_fighter_t *f);
int AW_CombatMovementAttack(float forward,float side);

int AW_CombatSettingIndex(const char *name);
int AW_CombatSettingSet(aw_combat_settings_t *s,const char *name,float value);
const char *AW_CombatSettingName(int index);
float AW_CombatFatigueTerm(const aw_combat_settings_t *s,const aw_fighter_t *f);
/* Hit chance in percent, not clamped (roll 0..99 below it hits). */
int AW_CombatHitChance(const aw_combat_settings_t *s,const aw_fighter_t *attacker,const aw_fighter_t *victim);
int AW_CombatBestAttack(const aw_fighter_t *f,aw_combat_rng_t *r);
float AW_CombatReach(const aw_combat_settings_t *s,const aw_fighter_t *f);  /* original units */
float AW_CombatUnarmoredRating(const aw_combat_settings_t *s,const aw_fighter_t *f);
/* The whole melee hit: roll, damage, block, armour, knockdown, fatigue loss
 * of the attacker; applies the result to both sheets. angle: attacker's
 * bearing from the victim's facing in degrees (-180..180; for blocking);
 * still: the victim is not walking (block bonus). */
void AW_CombatSwing(const aw_combat_settings_t *s,aw_fighter_t *attacker,aw_fighter_t *victim,
                    int attack,float strength,float angle,int still,aw_combat_rng_t *r,aw_swing_t *out);
/* The sounds of one melee swing (docs/COMBAT.md "Sounds"): combat/settings.txt "sound KEY PATH" keys in this order. */
enum {AW_SND_HEALTH,AW_SND_MISS,AW_SND_PUNCH,AW_SND_LIGHT,AW_SND_MEDIUM,AW_SND_HEAVY,AW_SND_SWISH,AW_SND_CRITICAL,
      AW_SND_FALL,AW_SND_PUNCH2,AW_SND_COUNT};
#define AW_ARMOR_HIT_SLOTS 9
/* The armour slot a blow lands on for a roll 0..99 (OpenMW 0.51 files/data-mw/scripts/omw/combat/local.lua
 * pickRandomArmor): cuirass under 30, then helmet, greaves, boots, left and right pauldron (10 each), left and right
 * gauntlet (5 each), the shield from 90. */
int AW_CombatArmorHitSlot(int roll100);
/* The sounds of a resolved swing into SOUNDS (at most 4), returns how many (OpenMW 0.51): every melee swing its swing
 * sound (mwmechanics/character.cpp prepareHit, playSwishSound "Weapon Swish"); a block the shield's armour hit sound
 * (combat.cpp blockMeleeAttack); a miss "miss" only for the player's swing (combat/local.lua onHit); hand to hand
 * without health damage "Hand To Hand Hit" or "Hand To Hand Hit 2" (combat.cpp getHandToHandDamage); health damage
 * the armour hit sound of the piece the blow lands on (none for an empty slot; local.lua applyArmor), "Health
 * Damage" (local.lua onHit) and "critical damage" on a critical strike (mwclass/npc.cpp hit). ROLL picks the slot
 * and the punch sound; out NULL = a swing that reached nobody. */
int AW_CombatSwingSounds(const aw_swing_t *out,const aw_fighter_t *victim,int by_player,unsigned long roll,int *sounds);
/* A creature's fighter sheet from its actor record row (kind 1; docs/ACTOR_STATE.md), OpenMW 0.51 mwclass/creature.cpp:
 * the record's level, attributes, health, fatigue and magicka, Fight and Flee; every combat skill its combat value
 * (getSkill by specialization, as the actor record stores it); no armour (getArmorRating: equipment ignored, only the
 * Shield effect); its attacks as the chop, slash and thrust damage (hit: min + (max - min) x strength, health damage,
 * no strength modifier and no condition), a bipedal one punching by hand to hand instead. Carried weapons are not
 * read yet: a creature with one fights with its own attacks. 0 when ROW is not a creature. ID names the sheet. */
int AW_CombatCreatureSheet(const aw_actor_base_t *row,const char *id,aw_fighter_t *out);
/* NPC-CREATURE-COMBAT-STYLE-STATS-66: the melee weapon IT (the creature's equipped AITM item) onto sheet OUT: weapon,
 * its skill, damage, reach, speed, weight and condition. 0 (nothing changed) for no item or a ranged weapon. */
int AW_CombatCreatureWeapon(aw_fighter_t *out,const aw_item_t *it);
/* ACTOR-RANGED-COMBAT-MISSING-66, the shot (rules from OpenMW 0.51 aicombataction.cpp, weapontype.cpp,
 * projectilemanager.cpp, combat.cpp projectileHit; our own code). A sheet's weapon 10 bow, 11 crossbow, 12 thrown. */
#define AW_COMBAT_RANGED(w) ((w)==10 || (w)==11 || (w)==12)
/* the original's game settings fProjectileMinSpeed and fProjectileMaxSpeed (units a second; the ranged weapon's
 * combat range is the maximum speed, ActionWeapon::getCombatRange) and the projectile pool */
#define AW_PROJECTILE_MIN_SPEED 400.0f
#define AW_PROJECTILE_MAX_SPEED 3000.0f
#define AW_PROJECTILES 16
/* The ammunition type a ranged sheet weapon needs (13 arrow, 14 bolt as 1 + WPDT type), 0 for a thrown weapon (its
 * own), -1 not ranged. Pure. */
int AW_CombatAmmoType(int weapon);
/* 1 when F shoots now at a target GAP original units away: a ranged weapon, AMMO rounds left (a thrown weapon: its own
 * count), the target within the combat range and in sight (SIGHT). Pure. */
int AW_CombatShootNow(const aw_fighter_t *f,int ammo,float gap,int sight);
/* The flight speed of a shot drawn with STRENGTH 0..1 (OpenMW: min + (max - min) x attack strength). Pure. */
float AW_CombatShotSpeed(float strength);
/* The aim of a shot from FROM at TO (game units) at SPEED with GRAVITY (both game units a second): the unit DIR,
 * raised by the drop over the flight time (g t^2 / 2) so it lands at TO. Pure. */
void AW_CombatShotAim(const float from[3],const float to[3],float speed,float gravity,float dir[3]);
/* One step of a shot: NEXT = POS + VEL x DT, then VEL's z less GRAVITY x DT. Pure. */
void AW_CombatShotStep(const float pos[3],float vel[3],float gravity,float dt,float next[3]);
/* The sheet a shot hits with (OUT from A): the weapon's chop plus the ammunition's AMMO_CHOP (min, max), capped at 255;
 * a thrown weapon passes its own chop (OpenMW: the weapon and the ammunition both count). Pure. */
void AW_CombatShotSheet(const aw_fighter_t *a,const unsigned char ammo_chop[2],aw_fighter_t *out);
/* Fatigue return per second of game time; knocked-out fighters stand when
 * fatigue is back above zero. Returns 1 when the fighter got up. */
int AW_CombatRecover(const aw_combat_settings_t *s,aw_fighter_t *f,float seconds);

/* Aggro: the effective Fight of an actor toward the player (OpenMW 0.51 mechanicsmanagerimp.cpp isAggressive with
 * combat.cpp getFightDistanceBias and getFightDispositionBias): Fight + (int)(iFightDistanceBase -
 * fFightDistanceMultiplier x distance + (50 - disposition) x fFightDispMult); hostile at 100 or more. distance in
 * original units; disposition 50 for a creature (and, until the actor record carries it, for an NPC). */
int AW_CombatFightRating(const aw_combat_ai_t *a,int fight,int disposition,float distance);
/* Flee (OpenMW aicombataction.cpp vanillaRateFlee and makeFleeDecision): Flee >= 100 rates Flee itself; else
 * (1 - health / maximum) x fAIFleeHealthMult + Flee x fAIFleeFleeMult, plus the distance bias when not zero; a
 * rating under 100 counts as 0. The fighter flees when it beats the rating of its best action: hand to hand 0, a
 * melee weapon armour rating x fAIMeleeArmorMult + its best maximum damage x skill / 100 x fAIMeleeWeaponMult
 * (weaponpriority.cpp vanillaRateWeaponAndAmmo). */
float AW_CombatFleeRating(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance);
float AW_CombatAntiFleeRating(const aw_combat_ai_t *a,const aw_fighter_t *f);
int AW_CombatFleeDecision(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance);
/* ACTOR-MECHANICS-USE-STATS-66 row 16, the rest of vanillaRateFlee and prepareNextAction: the werewolf case
 * (AW_CombatWerewolfFleeMod: iWereWolfFleeMod for an NPC below iWereWolfLevelToAttack against a werewolf, else -1), the
 * rating with it (WERE_MOD >= 0 replaces the health and Flee terms), and the decision against ANTI, the anti-flee
 * rating of the best action: the weapon's (AW_CombatAntiFleeRating) or, when a spell is the best action, that spell's
 * (AW_CombatSpellAntiFlee, spellpriority.cpp vanillaRateSpell: success chance x fAIRangeMagicSpellMult with a Target
 * effect, 0 against a swimming enemy, else x fAIMagicSpellMult; RANGES = AW_CastRanges bits). */
float AW_CombatWerewolfFleeMod(const aw_fighter_t *f,int enemy_werewolf,float level_to_attack,float flee_mod);
float AW_CombatFleeRatingVs(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance,float were_mod);
int AW_CombatFleeDecisionVs(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance,float were_mod,float anti);
float AW_CombatSpellAntiFlee(float chance,int ranges,float spell_mult,float range_spell_mult,int enemy_swimming);
/* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72, the Fight and Flee effects (OpenMW 0.53 spelleffects.cpp modifyAiSetting 56-66,
 * applyActorMagicEffect 578-615, removeMagicEffect 1024-1057; read, not copied). M: the summed magnitudes on one actor,
 * AW_AI_FX_* order (the effects 49 to 56, then 101). Only the actor's own kind counts: a humanoid effect on a person, a
 * creature effect on a creature; Turn Undead on an undead creature only; the player never (the caller asks for none).
 * MOD[0] the Fight change, Frenzy - Calm; MOD[1] the Flee change, Demoralize + Turn Undead - Rally; each kind's sum as a
 * whole number toward 0 (setModifier static_cast<int>). Returns AW_AI_FX_ANY when one counts, with AW_AI_FX_CALM when
 * the actor's own Calm is above 0: its fight stops at every update (activespells.cpp 357-363, the classic calm, on by
 * default) and it never starts one (combat.cpp isAggressionCapable 614-618, actors.cpp engageCombat 646-648 and
 * 757-759). AW_CombatAiSetting: Stat<int>::getModified (stat.cpp 23-28), BASE + MOD, at least 0 when CAPPED (the actor's
 * own reading; a script's GetFight and GetFlee read it uncapped, aiextensions.cpp 270). Pure. */
enum {AW_AI_FX_CALM_HUMANOID,AW_AI_FX_CALM_CREATURE,AW_AI_FX_FRENZY_HUMANOID,AW_AI_FX_FRENZY_CREATURE,
      AW_AI_FX_DEMORALIZE_HUMANOID,AW_AI_FX_DEMORALIZE_CREATURE,AW_AI_FX_RALLY_HUMANOID,AW_AI_FX_RALLY_CREATURE,
      AW_AI_FX_TURN_UNDEAD,AW_AI_FX_COUNT};
#define AW_AI_FX_ANY 1
#define AW_AI_FX_CALM 2
int AW_CombatAiEffects(const float m[AW_AI_FX_COUNT],int npc,int undead,int mod[2]);
int AW_CombatAiSetting(int base,int mod,int capped);

/* One encounter's totals (the arena's result screen). */
typedef struct {
    unsigned long seed;
    double started,ended,player_down_until;
    int won;
    int player_swings,player_hits,player_misses,npc_swings,npc_hits,npc_misses,npc_flees;
    int player_contacts;                 /* the player's swings that found their fighter by the hit cone (AW_RULE_CONTACT) */
    float dealt_health,dealt_fatigue,taken_health,taken_fatigue;
    unsigned long player_blocks,npc_blocks,guards;   /* blocked blows (the player's, the NPCs'), block button presses with a shield */
    unsigned long npc_casts,npc_cast_fails,npc_spell_choices;   /* NPC-NO-SPELLCASTING-65: casts that left, failed rolls,
                                                                 * decisions that chose a spell over the weapon */
    unsigned long npc_spell_reads;       /* the actor table reads of the fighters' spells (once per fight, at the start) */
} aw_combat_stats_t;

/* aw_combat.c: the engine side. */
extern aw_combat_settings_t aw_combat_settings;
extern aw_combat_ai_t aw_combat_ai;
int AW_CombatSettingsLoad(void);
int AW_CombatAiLoaded(void);            /* every "ai" line was in combat/settings.txt */
/* The combat layer's rule switches (dbg combat flee|sounds on/off; plain switches, not console variables: the
 * resident registry budget). AW_RULE_FLEE: flee by the Flee rating (OpenMW aicombataction.cpp makeFleeDecision);
 * AW_RULE_SOUNDS: the swing's sounds by AW_CombatSwingSounds. Flee ON by default since v0.0.66 (ACTOR-MECHANICS-USE-
 * STATS-66 row 16; off before, for an A/B); sounds ON by default since
 * v0.0.58 (COMBAT-SOUNDS-RULE-OFF-58; the player's own footsteps are their own setting, off). The combat playground
 * switches both on for its session. ON < 0 only reads; returns the value before the call.
 * AW_RULE_CONTACT (v0.0.63, ENEMY-HEALTH-BAR-62; dbg combat contact on/off, ON by default): when the crosshair's ray
 * finds nobody, the player's swing takes the nearest fighter in the original's hit cone (AW_CombatContact; OpenMW
 * getHitContact), so a flyer or a small creature is struck as in the original; off = the ray alone (the earlier rule).
 * AW_RULE_SPELLS (v0.0.66, NPC-NO-SPELLCASTING-65; dbg combat spells on/off, ON by default): a fighter that knows
 * spells weighs them against its weapon each second (AW_SpellAiRateSpell / AW_SpellAiRateWeapon, OpenMW
 * prepareNextAction) and casts the best one from its range, its spellcast group playing and the spell leaving on the
 * release key (AW_CastActorRelease); off = weapons and fists only (the earlier rule). */
enum {AW_RULE_FLEE,AW_RULE_SOUNDS,AW_RULE_CONTACT,AW_RULE_SPELLS,AW_RULE_COUNT};
int AW_CombatRule(int rule,int on);
/* Combat sound KEY (AW_SND_*): its file (sound/ relative, "" when the image has none) and playing it locally. */
const char *AW_CombatSoundPath(int key);
int AW_CombatSoundPlay(int key);
struct edict_s;
/* Aggro on sight (the combat playground; the world's residents follow when the actor record carries Fight): the
 * effective Fight of E toward the player at their distance, and when it reaches 100 and E sees the player
 * (OpenMW Actors::engageCombat: getLOS, awarenessCheck; a player who is not sneaking is always noticed) E starts
 * fighting with SHEET and LAYOUT (AW_CombatEngage). Returns 1 when E fights (now or already), 0 when it stays
 * calm, -1 when the rule cannot run (no player, no ai settings). *rating and *distance (original units) get the
 * numbers; either may be NULL. */
int AW_CombatAggro(struct edict_s *e,const aw_fighter_t *sheet,const char *layout,int disposition,int *rating,float *distance);
/* A fighting actor that runs from the player (its Flee rating or no route to the player). */
int AW_CombatActorFleeing(struct edict_s *e);
/* The measured cost of the fighters' thinks: thinks per second since the encounter began, the mean and the
 * longest think in milliseconds, the fighters now in slots. */
void AW_CombatCost(float *per_second,float *ms_mean,float *ms_max,int *fighters);
int AW_CombatActorLoad(const char *id,aw_fighter_t *out);
/* ACTOR-STATS-ALL-61: set by the host: a loaded sheet's level, attributes, skills, health, magicka, fatigue, Fight and
 * Flee from the being's stat block (docs/ACTOR_STATS.md); NULL: the sheet's own */
extern void (*aw_combat_sheet_stats)(const char *id,aw_fighter_t *out);
/* ESSENTIAL-DEATH-60: 1 when the actor record of ID is known (ESSENTIAL set from its essential flag) */
int AW_CombatEssentialRecord(const char *id,int *essential);
/* ESSENTIAL-DEATH-MESSAGE-66: an essential actor (reference REF, NAME or NULL) died outside a fight (its actor record's
 * death): the game's sKilledEssential box, once per death (a fight's own report of the same death is not repeated) */
void AW_CombatEssentialKilled(unsigned long ref,const char *name);
void AW_CombatPlayerSheet(aw_fighter_t *out);
/* INVENTORY-NO-ARMOR-RATING-61: the player's armour rating as the inventory window shows it (the sheet's, with an
 * active Shield effect's magnitude; OpenMW npc.cpp getArmorRating); -1 without the game's settings */
float AW_CombatPlayerArmorRating(void);
extern void (*aw_combat_equipment)(aw_fighter_t *sheet);
extern void (*aw_combat_equipment_store)(const aw_fighter_t *sheet);
void AW_CombatEquipmentStore(void);
/* The movement rules' view of the player (aw_move.c): knocked down/out, the one fatigue value
 * (and its maximum), and a fatigue loss (never below 0 unless already there). */
int AW_CombatPlayerKnocked(void);
/* PLAYER-ANIM-GROUPS-NOT-PLAYED-66: the player's reaction to the last blow for the body's groups: 3 knocked out, 2
 * knocked down (*AGE seconds since it went down), 1 a blow that landed and did damage, not in god mode (OpenMW
 * combat/local.lua applyStagger: the hit recovery when it did not knock down; *AGE since it, *ROLL its random
 * hit group), 0 none. The caller ends a hit by its group's length. */
int AW_CombatPlayerReaction(float *age,int *roll);
float AW_CombatPlayerFatigue(float *maximum);
void AW_CombatPlayerFatigueLoss(float loss);
/* DBG-SUPERSPEED-62: the player's fatigue to its maximum (the fight sheet and the character sheet) */
void AW_CombatPlayerFatigueFill(void);
void AW_CombatEquipmentChanged(void);
int AW_CombatLoadout(const char *loadout,aw_fighter_t *out,char *chosen);
extern int (*aw_combat_input_locked)(void);
/* The held block (AmiWind extension, aw_combat_block 1, docs/COMBAT.md "Blocking"): 1 while the player
 * guards with a usable shield; the third-person body plays its block group meanwhile (aw_view.c). */
int AW_CombatGuarding(void);
/* The body's block clip after a blow was blocked: seconds left, 0 = none. */
float AW_CombatBlockShown(void);
extern const aw_fighter_t *aw_combat_player_preset;
void AW_CombatInit(void);
/* A saved configuration's defaults level (aw_fog.c aw_horizon_defaults) before the current one: the combat options whose
 * default changed since take the new default (BEST-ATTACK-OPTION-62: best attack on from level 2, off again from
 * level 6, the original's default). */
void AW_CombatDefaultsMigrate(int level);
void AW_CombatPhysics(void);
int AW_CombatHurtPlayer(float damage,const char *cause);  /* world damage (lava, falls, drowning); 1 = died now; none in god mode */
/* GODMODE-LAVA-DEATH-62: how many world damages god mode held back, and their sum in *DAMAGE (may be NULL) */
unsigned long AW_CombatWorldGodHeld(float *damage);
void AW_CombatSceneSpawn(void);
int AW_CombatEnemyBar(float *fraction,float *alpha);
int AW_CombatHostiles(void);
/* Someone fights the player and the player is alive: the battle music and the wait refusal ask this one check. */
int AW_PlayerInCombat(void);
/* COMBAT-ACTOR-VS-ACTOR-62 (v0.0.63): E (sheet A) and V (sheet B, NULL when V fights already) fight each other (a
 * script's or an answer's StartCombat on another actor); an actor already fighting the player keeps the player. 1 when
 * E fights V. TargetOf: the actor E fights, NULL for the player or no fight (*fights_player 1 for the player). */
int AW_CombatEngageAgainst(struct edict_s *e,const aw_fighter_t *a,struct edict_s *v,const aw_fighter_t *b);
struct edict_s *AW_CombatTargetOf(struct edict_s *e,int *fights_player);
/* The frames a fighter's group NAME plays (idle run attack hit knock death block dodgel dodger cast): 1 with *base
 * and *count, 0 when E fights in no slot or NAME is none (DAGOTH-UR-NO-ANIMATIONS-65). */
int AW_CombatGroupFrames(struct edict_s *e,const char *name,int *base,int *count);
struct edict_s;
int AW_CombatEngage(struct edict_s *e,const aw_fighter_t *fighter,const char *layout);
/* THE hand-off between combat and the other actor layers (ambient wander/idles, MWScript): one check, one end, one
 * notice. AW_CombatActorState: 0 = not in combat (the other layers own the actor), 1 = fighting (combat owns its
 * movement, frame and think; others yield), 2 = died in combat (nobody resumes it). AW_CombatActorEnd: ends this
 * actor's fight (StopCombat): its own think comes back, its carried items go; 1 when it was in combat.
 * aw_combat_actor_released (NULL = none): called once whenever an actor leaves combat alive (calm, end, the slot
 * given back), so a yielding layer resumes it there and nowhere else. */
int AW_CombatActorState(struct edict_s *e);
int AW_CombatActorEnd(struct edict_s *e);
extern void (*aw_combat_actor_released)(struct edict_s *e);
/* aw_combat_actor_died (NULL = none): called when a fallen fighter's slot is taken for a new fighter (more hostiles
 * than slots), so the owner records the death before the slot forgets it (aw_actors.c: the change list). */
extern void (*aw_combat_actor_died)(struct edict_s *e);
const aw_fighter_t *AW_CombatFighter(struct edict_s *e);
/* the edicts holding a fight slot now, up to MAX (MWSCRIPT-TICK-SHARE-66: a fighter list, not an edict scan) */
#define AW_COMBAT_FIGHTERS_MAX 16
int AW_CombatFighterEdicts(struct edict_s **out,int max);
/* PLAYER-CASTING-59: a spell set an actor's health to HEALTH; HARMFUL 1 makes it an attack (the actor joins the fight
 * with the player); at 0 it dies as by a blow. 1 when the actor has a fight slot. */
int AW_CombatSpellHit(struct edict_s *e,float health,int harmful);
/* An engaged NPC's current swing: 0 chop, 1 slash, 2 thrust; -1 when it is not fighting (aw_animkit.c picks the
 * attack's keys by it, ANIM-GROUPS-NOT-HOOKED-54). */
int AW_CombatAttackType(struct edict_s *e);
/* The player's swing (0 chop, 1 slash, 2 thrust) as player_strike chooses it: for the third-person body's attack keys. */
int AW_CombatPlayerAttackType(void);
/* 1 while the player holds a ranged weapon (aw_inventory.c): its swing strikes nobody until ranged combat exists. */
extern int (*aw_combat_player_ranged)(void);
/* RESIST-NORMAL-WEAPONS-61: the summed magnitude of magic effect EFFECT (the ESM index: 98 Resist Normal Weapons, 36
 * Weakness to Normal Weapons) active on ACTOR now, abilities included; 0 none. Filled by the script host's effect list
 * (v061-magic, aw_mwhost.c effect_magnitude_of); NULL = no effects known (every resistance 0). Asked once per landed
 * swing with an ordinary weapon, never per frame. */
#define AW_COMBAT_EFFECT_MAGNITUDE 1
extern float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);
/* The player's right-hand weapon is ordinary (aw_inventory.c: its catalogue flags and enchantment); NULL: ordinary. */
extern int (*aw_combat_player_weapon_normal)(void);
/* WEAPON-STRIKE-ENCHANT-NOT-CAST-61 (aw_cast.c sets it; NULL: none): a weapon blow of ATTACKER reached VICTIM (it hit,
 * or was blocked; OpenMW npc.cpp hit: applyOnStrikeEnchantment on every successful hit, before the block): a Cast When
 * Strikes enchantment on the weapon is cast on the victim with its charge. Called after the blow is applied (a victim
 * the blow killed: the charge is spent, the effects find a corpse). */
extern void (*aw_combat_strike_enchant)(struct edict_s *attacker,struct edict_s *victim);
/* MWSCRIPT-INVENTORY-HITONME-62 (aw_mwhost.c sets it; NULL: none): a weapon blow of ATTACKER landed on VICTIM (it hit or
 * was blocked: OpenMW Npc::hit calls onHit with success, and Creature/Npc::onHit keeps the weapon's id as the victim's
 * last hit object, CreatureStats::setLastHitObject), at the same two points as aw_combat_strike_enchant. */
extern void (*aw_combat_weapon_hit)(struct edict_s *attacker,struct edict_s *victim);
/* The last weapon that landed on each victim (HitOnMe; OpenMW getLastHitObject / clearLastHitObject): VICTIM is the
 * actor's reference, WEAPON the FNV-1a hash of the weapon's record id in lower case. AW_COMBAT_LAST_HITS rows of 8 bytes
 * (64 bytes resident): a victim keeps one row, a new victim takes the oldest row. Take reads 1 when VICTIM's last weapon
 * is WEAPON and then clears it (OpHitOnMe), else 0; Reset empties the rows (New Game, a save load). */
#define AW_COMBAT_LAST_HITS 8
void AW_CombatLastHitSet(unsigned long victim,unsigned long weapon);
int AW_CombatLastHitTake(unsigned long victim,unsigned long weapon);
void AW_CombatLastHitReset(void);
int AW_CombatLastHitCount(void);
/* CRIME-59 (aw_crime.c; OpenMW actorAttacked, actorKilled): the player's swing at a resident not fighting yet (before
 * its fight starts: the assault, when it is one), and the player's killing blow (the murder, when it is one). NULL in
 * fixtures. */
extern void (*aw_combat_assault)(struct edict_s *victim);
/* GetAttacked (v0.0.63, MWSCRIPT-GAPS-63; OpenMW mechanicsmanagerimp.cpp actorAttacked setAttacked): the player's first
 * swing or harmful spell at an actor not fighting yet (aw_mwhost.c keeps the victims; NULL in fixtures) */
extern void (*aw_combat_attacked)(struct edict_s *victim);
/* GetWerewolfKills (v0.0.63; OpenMW actors.cpp: a kill by the player in werewolf form adds a werewolf kill): the
 * player's blow or spell killed VICTIM (aw_mwhost.c counts it; NULL in fixtures) */
extern void (*aw_combat_player_kill)(struct edict_s *victim);
extern void (*aw_combat_killed)(struct edict_s *victim);
/* The text the player is shown when an ordinary weapon has no effect (combat/settings.txt "text
 * sMagicTargetResistsWeapons ..."); "" when the image has none. */
const char *AW_CombatResistText(void);
void AW_CombatClear(void);
const aw_combat_stats_t *AW_CombatStats(void);
const aw_fighter_t *AW_CombatPlayer(void);
unsigned long AW_CombatSeedUsed(void);
extern void (*aw_combat_result)(int won);
extern void (*aw_combat_voice)(struct edict_s *e,int event);
/* An engaged NPC's health in percent (its fighter sheet), or -1 when it is not fighting (aw_anim.c voices). */
int AW_CombatHealthPercent(struct edict_s *e);
/* The death scene (aw_view.c): the quick retry of a lost fight (an AmiWind extension) and whether the
 * fight's own death music plays. */
int AW_CombatRetryAvailable(void);
int AW_CombatRetry(void);
int AW_CombatDeathMusicPlayed(void);
#endif
