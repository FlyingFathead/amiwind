/* SPDX-License-Identifier: GPL-2.0-or-later
 * Melee rules as pure functions (aw_combat.h, docs/COMBAT.md). No engine
 * state: host tests run them as they are. Each step names the function of
 * the reference implementation it follows (OpenMW 0.51, see aw_combat.h).
 * All rolls come from the encounter's own generator, so a seed replays a
 * fight swing for swing.
 */
#include <string.h>
#include <math.h>
#include "aw_combat.h"
#include "aw_combat_were.h"

static const char *const names[AW_COMBAT_SETTING_COUNT]={
    "fFatigueBase","fFatigueMult","fCombatDistance","fHandToHandReach",
    "fMinHandToHandMult","fMaxHandToHandMult","fHandtoHandHealthPer",
    "fDamageStrengthBase","fDamageStrengthMult","fCombatArmorMinMult","fCombatKODamageMult",
    "fCombatCriticalStrikeMult","fKnockDownMult","iKnockDownOddsBase","iKnockDownOddsMult",
    "fFatigueAttackBase","fFatigueAttackMult","fWeaponFatigueMult",
    "fFatigueReturnBase","fFatigueReturnMult","fUnarmoredBase1","fUnarmoredBase2",
    "iBlockMinChance","iBlockMaxChance","fSwingBlockBase","fSwingBlockMult","fBlockStillBonus",
    "fFatigueBlockBase","fFatigueBlockMult","fWeaponFatigueBlockMult",
    "fCombatBlockLeftAngle","fCombatBlockRightAngle","fCombatDelayNPC",
    "fNPCHealthBarTime","fNPCHealthBarFade","fWeaponDamageMult",
    "fCombatAngleXY","fCombatAngleZ","fCombatInvisoMult"
};
/* The struct holds the floats in the order of names[]. */
const char *AW_CombatSettingName(int index) {
    return index>=0 && index<AW_COMBAT_SETTING_COUNT?names[index]:0;
}
int AW_CombatSettingIndex(const char *name) {
    int i;
    for(i=0;i<AW_COMBAT_SETTING_COUNT;i++){
        const char *a=names[i],*b=name;
        while(*a && (*a|32)==(*b|32)){a++;b++;}
        if(!*a && !*b)return i;
    }
    return -1;
}
int AW_CombatSettingSet(aw_combat_settings_t *s,const char *name,float value) {
    int i=AW_CombatSettingIndex(name);
    if(i<0)return 0;
    ((float *)s)[i]=value;return 1;
}

/* xorshift32: 4 bytes of state, no multiply; a zero seed is remapped. */
void AW_CombatSeed(aw_combat_rng_t *r,unsigned long seed) {
    r->state=(seed&0xffffffffUL)?seed&0xffffffffUL:0x9e3779b9UL;
}
static unsigned long next(aw_combat_rng_t *r) {
    unsigned long x=r->state;
    x^=(x<<13)&0xffffffffUL;x^=x>>17;x^=(x<<5)&0xffffffffUL;
    r->state=x;return x;
}
int AW_CombatRoll100(aw_combat_rng_t *r) {return (int)((next(r)>>8)%100);}
float AW_CombatRoll01(aw_combat_rng_t *r) {return (float)((next(r)>>8)&0xffff)/65535.0f;}

static int rounded(float x) {return x>=0?(int)(x+.5f):-(int)(-x+.5f);}
static float clampf(float x,float lo,float hi) {return x<lo?lo:x>hi?hi:x;}

/* CreatureStats::getFatigueTerm */
float AW_CombatFatigueTerm(const aw_combat_settings_t *s,const aw_fighter_t *f) {
    float normal=1;
    if((int)f->fatigue_max!=0){normal=f->fatigue/f->fatigue_max;if(normal<0)normal=0;}
    return s->fFatigueBase-s->fFatigueMult*(1-normal);
}
static int skill_of(const aw_fighter_t *f) {
    return f->skills[f->weapon?f->weapon_skill:AW_SK_H2H];
}
/* CREATURE-HIT-CHANCE-STEALTH-VALUE-69: the skill a blow is aimed with. A creature aims its melee blow (its own attack,
 * its fists or any weapon it strikes with) with its Combat value (OpenMW 0.53 apps/openmw/mwclass/creature.cpp
 * evaluateHit 254: getHitChance with mData.mCombat; read, not copied), which its sheet holds in every combat skill (the
 * creature's skills by specialization, tools/mwscript/actors.py; the long blade's here, as AW_CombatRateWeapon reads
 * it). It took the attack's own skill as for a person: Hand-to-hand and Short Blade are stealth skills, so a creature
 * hit with its Stealth value. A shot keeps the weapon's skill as the sheet has it (combat.cpp projectileHit: getSkill
 * of Marksman, the creature's Stealth value), and so do the block and the fists' damage (combat.cpp blockMeleeAttack,
 * getHandToHandDamage: getSkill by specialization). */
static int aim_skill_of(const aw_fighter_t *f) {
    if(f->creature && !AW_COMBAT_RANGED(f->weapon))return f->skills[AW_SK_LONG];
    return skill_of(f);
}
/* getHitChance: attack term minus the victim's evasion (none while knocked
 * down or unaware; none at all below zero fatigue). Not clamped.
 * HIT-CHANCE-CHECK-62: with the effects as OpenMW 0.51 counts them: the evasion holds Sanctuary (getEvasion, at most
 * 100), the Chameleon and Invisibility defence counts whenever the victim's fatigue is not below 0, and the attack term
 * gains Fortify Attack and loses Blind after the fatigue factor. */
int AW_CombatHitChance(const aw_combat_settings_t *s,const aw_fighter_t *a,const aw_fighter_t *v) {
    float defense=0,attack;
    if(v->fatigue>=0){
        if(!v->knocked && !v->paralyzed && v->aware)          /* none while down or paralysed (combat.cpp:331) */
            defense=(v->attributes[AW_AGI]/5.0f+v->attributes[AW_LUC]/10.0f)*AW_CombatFatigueTerm(s,v)+
                    (v->sanctuary<100?v->sanctuary:100);
        defense+=v->unseen;
    }
    attack=(aim_skill_of(a)+a->attributes[AW_AGI]/5.0f+a->attributes[AW_LUC]/10.0f)*AW_CombatFatigueTerm(s,a)+a->attack_mod;
    return rounded(attack-defense);
}
unsigned char AW_CombatUnseen(const aw_combat_settings_t *s,float chameleon,float invisibility) {
    float c=s->fCombatInvisoMult*(chameleon>0?chameleon:0),i=s->fCombatInvisoMult*(invisibility>0?invisibility:0);
    if(!(c==c))c=0;
    if(!(i==i))i=0;
    return (unsigned char)rounded((c<100?c:100)+(i<100?i:100));
}
/* getHitContact for the player (one candidate; the caller keeps the nearest): isInMeleeReach, in front, the side
 * angle by the perp dot product's sine, the vertical tolerance at the feet and the head. */
int AW_CombatContact(const aw_combat_settings_t *s,const float to[3],float eye,float height,float gap,float dz,
                     float reach,float dz_extra,const float forward[3]) {
    float xy=(float)sqrt(to[0]*to[0]+to[1]*to[1]),fxy=(float)sqrt(forward[0]*forward[0]+forward[1]*forward[1]);
    float ux,uy,fx,fy,feet[3],head[3],n,angle_z=s->fCombatAngleZ/90.0f;
    if(!(gap<reach) || !(dz<reach+dz_extra && dz>-reach-dz_extra))return 0;
    if(xy<.001f)return 1;                                  /* right over the attacker's feet: in front of it */
    if(fxy<.001f)return 0;
    ux=to[0]/xy;uy=to[1]/xy;fx=forward[0]/fxy;fy=forward[1]/fxy;
    if(ux*fx+uy*fy<=0)return 0;                            /* behind */
    n=ux*fy-uy*fx;if((n<0?-n:n)>s->fCombatAngleXY/90.0f)return 0;
    feet[0]=head[0]=to[0];feet[1]=head[1]=to[1];feet[2]=to[2]-eye;head[2]=feet[2]+height;
    n=(float)sqrt(feet[0]*feet[0]+feet[1]*feet[1]+feet[2]*feet[2]);if(n>0)feet[2]/=n;
    n=(float)sqrt(head[0]*head[0]+head[1]*head[1]+head[2]*head[2]);if(n>0)head[2]/=n;
    if(forward[2]-head[2]>angle_z || forward[2]-feet[2]<-angle_z)return 0;
    return 1;
}
/* AiCombat chooseBestAttack: a damage-weighted pick of slash/thrust/chop. */
int AW_CombatBestAttack(const aw_fighter_t *f,aw_combat_rng_t *r) {
    int chop,slash,thrust;float roll;
    if(!f->weapon)return AW_CombatRoll100(r)%3;
    chop=(f->damage[0][0]+f->damage[0][1])/2;slash=(f->damage[1][0]+f->damage[1][1])/2;
    thrust=(f->damage[2][0]+f->damage[2][1])/2;
    roll=AW_CombatRoll01(r)*(float)(slash+chop+thrust);
    if(roll<=slash)return AW_ATTACK_SLASH;
    if(roll<=slash+thrust)return AW_ATTACK_THRUST;
    return AW_ATTACK_CHOP;
}
/* getMeleeWeaponReach */
float AW_CombatReach(const aw_combat_settings_t *s,const aw_fighter_t *f) {
    return s->fCombatDistance*(f->weapon?f->reach:s->fHandToHandReach);
}
/* Npc::getArmorRating with nothing worn: every slot unarmoured; the slot
 * weights (0.3 + 6 x 0.1 + 2 x 0.05) add up to one. */
float AW_CombatUnarmoredRating(const aw_combat_settings_t *s,const aw_fighter_t *f) {
    float u=f->skills[AW_SK_UNARMORED];
    return (s->fUnarmoredBase1*u)*(s->fUnarmoredBase2*u);
}
int aw_combat_dice=1;
/* Player attack type (character.cpp getMovementBasedAttackType): forward/back
 * beats sideways by 0.2 = thrust, sideways = slash, else chop. Inputs -1..1. */
int AW_CombatMovementAttack(float forward,float side) {
    float f=forward<0?-forward:forward,sd=side<0?-side:side;
    if(f>sd+.2f)return AW_ATTACK_THRUST;
    if(sd>f+.2f)return AW_ATTACK_SLASH;
    return AW_ATTACK_CHOP;
}
/* "Always use best attack" (character.cpp getBestAttack): the highest min+max;
 * all equal = slash; thrust wins ties with the others, then slash. */
int AW_CombatBestAttackPlayer(const aw_fighter_t *f) {
    int slash=f->damage[1][0]+f->damage[1][1],chop=f->damage[0][0]+f->damage[0][1],thrust=f->damage[2][0]+f->damage[2][1];
    if(!f->weapon)return AW_ATTACK_CHOP;               /* no best attack for hand to hand */
    if(slash==chop && slash==thrust)return AW_ATTACK_SLASH;
    if(thrust>=chop && thrust>=slash)return AW_ATTACK_THRUST;
    if(slash>=chop && slash>=thrust)return AW_ATTACK_SLASH;
    return AW_ATTACK_CHOP;
}
/* Can the victim block at all: a shield with a one-handed weapon (fists and
 * two-handed weapons hide it), ready to block (block_off: the player not guarding
 * under the AmiWind held block), facing the attacker, not down, staggered or dead
 * (combat.cpp blockMeleeAttack, npcanimation.cpp). ACTOR-BLOCK-RULES-DIFFER-69: a
 * victim in the middle of its own swing blocks too: blockMeleeAttack (OpenMW 0.53
 * combat.cpp 71-89) asks for no idle weapon, and the original's block is automatic
 * whenever a shield faces the blow (read, not copied); it was refused here. */
int AW_CombatCanBlock(const aw_combat_settings_t *s,const aw_fighter_t *v,float angle) {
    if(!v->shield || v->block_off || AW_TWO_HANDED(v->weapon) || v->knocked || v->paralyzed || v->staggered || v->dead)return 0;
    return angle>=s->fCombatBlockLeftAngle && angle<=s->fCombatBlockRightAngle;
}
static float ratio(float now,float most) {return most>0?(now>0?now/most:0):1;}
/* blockMeleeAttack: the chance, the roll, the blocker's fatigue, the shield's wear. */
static int blocks(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,float angle,
                  int still,float damage,aw_combat_rng_t *r,aw_swing_t *out) {
    float blocker,attacker;int x;
    if(!AW_CombatCanBlock(s,v,angle))return 0;
    blocker=(v->skills[AW_SK_BLOCK]+.2f*v->attributes[AW_AGI]+.1f*v->attributes[AW_LUC])*
        (strength*s->fSwingBlockMult+s->fSwingBlockBase);
    if(still)blocker*=s->fBlockStillBonus;
    blocker*=AW_CombatFatigueTerm(s,v);
    attacker=(skill_of(a)+.2f*a->attributes[AW_AGI]+.1f*a->attributes[AW_LUC])*AW_CombatFatigueTerm(s,a);
    x=(int)(blocker-attacker);
    if(x<(int)s->iBlockMinChance)x=(int)s->iBlockMinChance;
    if(x>(int)s->iBlockMaxChance)x=(int)s->iBlockMaxChance;
    out->block_chance=x;out->blocked_roll=AW_CombatRoll100(r);
    if(out->blocked_roll>=x)return 0;
    v->fatigue-=s->fFatigueBlockBase+(v->encumbrance<1?v->encumbrance:1)*s->fFatigueBlockMult+
                (a->weapon?a->weight*strength*s->fWeaponFatigueBlockMult:0);
    if(v->shield_health_max>0){
        v->shield_health-=v->shield_health<(int)damage?v->shield_health:(int)damage;
        if(v->shield_health<=0){v->shield_health=0;v->shield=0;out->shield_broke=1;}  /* unequipped */
    }
    return 1;
}
/* reduceWeaponCondition: max(1, fWeaponDamageMult x damage); a miss in reach costs 1. */
static void wear(const aw_combat_settings_t *s,aw_fighter_t *a,float damage,aw_swing_t *out) {
    float x;
    if(!a->weapon || a->weapon_health_max<=0)return;
    x=s->fWeaponDamageMult*damage;if(x<1)x=1;
    x=(float)(int)x;
    if(x>a->weapon_health)x=a->weapon_health;
    a->weapon_health-=x;out->weapon_wear=x;
    if(a->weapon_health<=0){a->weapon_health=0;a->weapon=0;a->weapon_skill=AW_SK_H2H;out->weapon_broke=1;}
}
/* GODMODE-COMBAT-DAMAGE-61 (OpenMW 0.51 npc.cpp hit/onHit, combat.cpp applyFatigueLoss and reduceWeaponCondition): a
 * god-mode player takes no damage and is not knocked down by a blow, and the player's own swings cost no fatigue and
 * wear no weapon. The swing was resolved on the sheets as usual; these put back what god mode keeps. */
void AW_CombatGodVictim(aw_fighter_t *v,const aw_fighter_t *before,aw_swing_t *out) {
    v->health=before->health;v->fatigue=before->fatigue;v->knocked=before->knocked;v->dead=before->dead;
    if(out){out->damage=0;out->knockdown=0;}
}
void AW_CombatGodAttacker(aw_fighter_t *a,const aw_fighter_t *before,aw_swing_t *out) {
    a->fatigue=before->fatigue;a->weapon_health=before->weapon_health;
    a->weapon=before->weapon;a->weapon_skill=before->weapon_skill;
    if(out){out->weapon_wear=0;out->weapon_broke=0;}
}
/* GODMODE-LAVA-DEATH-62: world damage (lava, a fall, drowning) to a god-mode player is held back (1, and added to
 * *HELD); 0: it lands. */
int AW_CombatGodWorldDamage(int god,float damage,float *held) {
    if(!god || !(damage>0))return 0;
    if(held)*held+=damage;
    return 1;
}
/* GODMODE-LAVA-DEATH-62: the player's health after a change of a script or a spell effect (SetHealth, ModCurrentHealth,
 * Damage Health, poison, the elements): in god mode it never falls below BEFORE (a heal still lands); MAXIMUM caps
 * what is kept when the maximum itself fell (never below 1); MAXIMUM 0: the maximum did not fall, nothing is capped.
 * Not in god mode: AFTER as it is. */
float AW_CombatGodHealth(int god,float before,float after,float maximum) {
    if(!god || !(after<before))return after;
    if(maximum>0 && before>maximum)before=maximum<1?1:maximum;
    return after>before?after:before;
}
int AW_CombatIsNormalWeapon(int flags,int enchanted) {
    return !(flags&(AW_WEAPON_MAGICAL|AW_WEAPON_SILVER)) && !enchanted;
}
float AW_CombatNormalWeaponFactor(int normal,float resist,int *no_effect) {
    if(no_effect)*no_effect=0;
    if(!normal || !(resist==resist))return 1;
    if(resist>=1){if(no_effect)*no_effect=1;return 0;}
    return 1-resist;                    /* a weakness (resist < 0) makes the blow stronger */
}
/* COMBAT-DIFFICULTY-NOT-SCALED-69: the game's difficulty (the Options > Prefs setting, -100 to 100, 0 the default) scales
 * the health damage of a hit between the player and another, after armour: the player struck takes x (1 + d x
 * fDifficultyMult) above 0 and x (1 + d / fDifficultyMult) below, the player's own hits do x (1 - d / fDifficultyMult)
 * above 0 and x (1 - d x fDifficultyMult) below, d the difficulty / 100; a hit between two others, or of the player on
 * himself, as it is (OpenMW 0.53 files/data-mw/scripts/omw/combat/common.lua adjustDamageForDifficulty 230-259 and
 * apps/openmw/mwmechanics/difficultyscaling.cpp scaleDamage, which also scales the damage an elemental shield returns;
 * read, not copied). MULT the game's fDifficultyMult (the masters' 5). The factor; 1 at difficulty 0. Pure. Declared
 * where it is used (aw_combat.c), not in aw_combat.h (a build stage keys it). Before, there was no difficulty. */
float AW_CombatDifficultyFactor(int difficulty,float mult,int attacker_player,int victim_player);
float AW_CombatDifficultyFactor(int difficulty,float mult,int attacker_player,int victim_player) {
    float t,x=0;
    if(!attacker_player==!victim_player || !(mult>0))return 1;
    if(difficulty<-100)difficulty=-100;
    if(difficulty>100)difficulty=100;
    t=difficulty*.01f;
    if(victim_player)x=t>0?t*mult:t/mult;
    else x=t>0?-t/mult:-t*mult;
    return 1+x;
}
/* the factor of the swing being resolved (AW_CombatDifficultyFactor; aw_combat.c sets it around a swing between the
 * player and another and puts it back to 1 after); 1: none. Declared there, not in aw_combat.h. */
float aw_combat_difficulty=1;
/* ARMOUR-PIECE-NO-WEAR-73: the health damage of the swing just resolved before the victim's armour (after the critical
 * and downed multipliers, before the difficulty), 0 when no health damage landed (a miss, a block, a fatigue blow, a
 * blow an ordinary weapon does nothing with): what the struck armour piece's wear is weighed on (AW_CombatArmorWear;
 * OpenMW local.lua applyArmor's healthDamage). Set by every swing. Declared where it is used (aw_combat.c), not in
 * aw_combat.h. */
float aw_combat_unarmoured;
/* ACTOR-LOAD-NOT-COUNTED-66: the fatigue one attack of A costs at the draw STRENGTH (OpenMW 0.53 combat.cpp
 * applyFatigueLoss 532-554, read, not copied): fFatigueAttackBase + the load over the capacity x fFatigueAttackMult
 * + with a weapon its weight x STRENGTH x fWeaponFatigueMult. Every attack pays it, a blow that meets no one or is out
 * of reach (npc.cpp hit 582, before the victim is looked at) and a shot at its release (weaponanimation.cpp releaseArrow
 * 119) alike; the swings of aw_combat.c that reached no one and the shots charged it without the load term (and the
 * player's swing in the air the base alone). Pure. Declared where it is used (aw_combat.c), not in aw_combat.h (a
 * build stage keys it). */
float AW_CombatAttackFatigue(const aw_combat_settings_t *s,const aw_fighter_t *a,float strength);
float AW_CombatAttackFatigue(const aw_combat_settings_t *s,const aw_fighter_t *a,float strength) {
    if(!s || !a)return 0;
    return s->fFatigueAttackBase+a->encumbrance*s->fFatigueAttackMult+(a->weapon?a->weight*strength*s->fWeaponFatigueMult:0);
}
/* the swing; CLAWS below 0: no werewolf, else the werewolf's claws (aw_combat_were.h AW_CombatSwingClaws); SHOT 1: a
 * shot's (AW_CombatShotSwing) */
static void swing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,int attack,float strength,
                  float angle,int still,float claws,int shot,aw_combat_rng_t *r,aw_swing_t *out) {
    float d,agility,unarmoured;int health;
    memset(out,0,sizeof(*out));out->strength=strength=clampf(strength,0,1);out->blocked_roll=-1;
    aw_combat_unarmoured=0;
    /* applyFatigueLoss: every swing, hit or miss, with the load (ACTOR-MECHANICS-USE-STATS-66; not clamped there) */
    a->fatigue-=AW_CombatAttackFatigue(s,a,strength);
    if(v->dead){out->outcome=AW_HIT_MISS;out->roll=-1;return;}
    out->chance=AW_CombatHitChance(s,a,v);
    out->roll=aw_combat_dice?AW_CombatRoll100(r):-2;      /* dice off: every swing in reach hits */
    if(aw_combat_dice && out->roll>=out->chance){
        out->outcome=AW_HIT_MISS;wear(s,a,0,out);
        /* OpenMW npc.cpp hit: a miss also passes resistNormalWeapon, so the full resistance is told on a miss too */
        (void)AW_CombatNormalWeaponFactor(a->weapon && a->weapon_normal,v->resist_normal*.01f,&out->no_effect);
        out->miss_style=AW_CombatCanBlock(s,v,angle)?2:1;
        return;
    }
    if(a->weapon){
        /* Npc::hit + adjustWeaponDamage: condition ratio, strength modifier */
        int lo=a->damage[attack][0],hi=a->damage[attack][1];
        d=(lo+(hi-lo)*strength)*ratio(a->weapon_health,a->weapon_health_max)*
            (s->fDamageStrengthBase+a->attributes[AW_STR]*s->fDamageStrengthMult*.1f);
        /* Npc::hit: resistNormalWeapon right after the weapon damage (RESIST-NORMAL-WEAPONS-61); the wear stays the
         * full blow's, as OpenMW wears the weapon before that step */
        wear(s,a,d,out);
        d*=AW_CombatNormalWeaponFactor(a->weapon_normal,v->resist_normal*.01f,&out->no_effect);
        if(out->no_effect)d=0;
        health=1;
    }else if(a->creature==1){
        /* Creature::hit without a weapon: its own attack, min + (max - min) x strength, health damage */
        int lo=a->damage[attack][0],hi=a->damage[attack][1];
        d=lo+(hi-lo)*strength;
        health=1;
    }else{
        /* getHandToHandDamage: fatigue damage unless the victim is down or paralysed (ACTOR-MECHANICS-USE-STATS-66
         * row 4; strength does not count: the original rule, OpenMW's default) */
        d=a->skills[AW_SK_H2H]*(s->fMinHandToHandMult+(s->fMaxHandToHandMult-s->fMinHandToHandMult)*strength);
        health=v->knocked!=0 || v->paralyzed;
        /* NPC-WEREWOLF-FIGHTS-ARMED-68 (combat.cpp getHandToHandDamage 503-508): a werewolf's claws are health damage,
         * times the global WerewolfClawMult (strength still does not count: the setting's default ignores werewolves) */
        if(claws>=0){health=1;d*=claws;}
        if(health)d*=s->fHandtoHandHealthPer;
    }
    out->raw=d;
    if(shot){
        /* SHOT-UNAWARE-MELEE-CRITICAL-70: a shot on a victim that is down or does not notice the shooter takes
         * fCombatKODamageMult once, the critical sound only when it is not down, and never the blow's
         * fCombatCriticalStrikeMult (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp projectileHit 278-289; read, not
         * copied). A sneak shot did four times the damage here, six on a victim that was down too. */
        if(v->knocked || !v->aware){d*=s->fCombatKODamageMult;if(!v->knocked)out->critical=1;}
    }else{
        if(!v->aware){d*=s->fCombatCriticalStrikeMult;out->critical=1;}
        if(v->knocked)d*=s->fCombatKODamageMult;
    }
    if(aw_combat_dice && blocks(s,a,v,strength,angle,still,d,r,out)){out->outcome=AW_HIT_BLOCKED;out->damage=0;return;}
    /* COMBAT-KNOCKDOWN-AFTER-ARMOUR-69: the health damage the knockdown is weighed against is the blow's before armour,
     * after the critical and downed multipliers (OpenMW 0.53 files/data-mw/scripts/omw/combat/local.lua onHit 99-123
     * keeps it as rawHealthDamage before applyArmor, applyStagger 81-97 compares agility x fKnockDownMult with it; read,
     * not copied). It was the damage left after armour, so a well armoured defender was knocked down less often. */
    unarmoured=health?d:0;
    if(health && d>0)aw_combat_unarmoured=d;   /* ARMOUR-PIECE-NO-WEAR-73: the struck piece's wear is weighed on it */
    if(health && d>0){
        /* combat/local.lua adjustDamageForArmor, at least 1; the rating counts an active Shield (combat/common.lua
         * getArmorRating: + its magnitude; COMBAT-SHIELD-EFFECT-NO-ARMOR-61) */
        float x=d/(d+v->armor+(v->armor_magic>0?v->armor_magic:0));
        d*=x>s->fCombatArmorMinMult?x:s->fCombatArmorMinMult;
        if(d<1)d=1;
    }
    /* COMBAT-DIFFICULTY-NOT-SCALED-69: the difficulty's factor on the health damage after armour (combat/local.lua
     * onHit 105-107, adjustDamageForDifficulty; aw_combat_difficulty below) */
    if(health && d>0 && aw_combat_difficulty!=1 && aw_combat_difficulty>0)d*=aw_combat_difficulty;
    out->damage=d;out->outcome=health?AW_HIT_HEALTH:AW_HIT_FATIGUE;
    if(health)v->health-=d;else v->fatigue-=d;
    /* Npc::onHit knockdown check (health damage only): a blow that does damage (hasDamage, after armour), weighed on the
     * health damage before armour */
    if(d>=.001f){
        agility=v->attributes[AW_AGI];
        if(health && unarmoured>0 && agility*s->fKnockDownMult<=unarmoured &&
           (!aw_combat_dice || agility*s->iKnockDownOddsMult*.01f+s->iKnockDownOddsBase<=AW_CombatRoll100(r))){
            if(!v->knocked)v->knocked=1;
            out->knockdown=1;
        }
    }
    /* under 1 health is death (OpenMW 0.51 creaturestats.cpp setDynamic; MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66) */
    if(AW_ACTOR_HEALTH_DEAD(v->health)){v->health=0;v->dead=1;v->knocked=0;}
    else if(v->fatigue<0)v->knocked=2;
}
void AW_CombatSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,int attack,float strength,
                    float angle,int still,aw_combat_rng_t *r,aw_swing_t *out) {
    swing(s,a,v,attack,strength,angle,still,-1,0,r,out);
}
/* SHOT-UNAWARE-MELEE-CRITICAL-70: a shot of the sheet A (AW_CombatShotSheet: the weapon's and the round's chop) on V at
 * the draw STRENGTH: the swing above with a shot's multiplier (no block: the caller sets V's block_off). Declared where
 * it is used (aw_combat.c), not in aw_combat.h (a build stage keys it). */
void AW_CombatShotSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,aw_combat_rng_t *r,
                        aw_swing_t *out);
void AW_CombatShotSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,aw_combat_rng_t *r,
                        aw_swing_t *out) {
    swing(s,a,v,0,strength,0,1,-1,1,r,out);
}
/* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: the health an attacker of sheet A loses when its blow or shot lands (a hit or a
 * block) on a bearer of a Fire, Lightning or Frost Shield of MAGNITUDE (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp
 * applyElementalShields 352-413; read, not copied): the attacker's save, its Destruction + Willpower / 5 + Luck / 10
 * times 1.25 x its share of fatigue left (1 with no maximum, at least 0), less ROLL (0..99) and at least 0, + its
 * RESISTANCE to the element (spellresistance.cpp getEffectResistanceAttribute: its resist, + its own shield of that
 * element, less its weakness), at most 100; the loss MULT (the masters' fElementalShieldMult) x MAGNITUDE x (1 - that /
 * 100), before the difficulty (the caller's). 0 with no shield. A weakness may make it more than MULT x MAGNITUDE.
 * Declared where it is used (aw_combat.c), not in aw_combat.h (a build stage keys it). */
#define DESTRUCTION_SKILL 10
float AW_CombatElementalShield(const aw_fighter_t *a,float magnitude,float resistance,float mult,int roll);
float AW_CombatElementalShield(const aw_fighter_t *a,float magnitude,float resistance,float mult,int roll) {
    float save,share,x;
    if(!(magnitude!=0) || !(magnitude==magnitude))return 0;   /* "if (!magnitude) continue" */
    save=(float)a->skills[DESTRUCTION_SKILL]+.2f*(float)a->attributes[AW_WIL]+.1f*(float)a->attributes[AW_LUC];
    if((float)floor(a->fatigue_max)==0)share=1;
    else{share=a->fatigue/a->fatigue_max;if(share<0)share=0;}
    save*=1.25f*share;
    x=save-(float)roll;if(x<0)x=0;
    x+=resistance;if(x>100)x=100;
    return mult*magnitude*(1.0f-.01f*x);
}
/* ---- the werewolf's fight (aw_combat_were.h, NPC-WEREWOLF-FIGHTS-ARMED-68) ---- */
void AW_CombatSwingClaws(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,int attack,float strength,
                         float angle,int still,float claws,aw_combat_rng_t *r,aw_swing_t *out) {
    swing(s,a,v,attack,strength,angle,still,claws<0?-1:claws,0,r,out);
}
/* setWerewolf 1898-1903 (every item off, the robe worn), getEncumbrance (no load) */
void AW_CombatWerewolfClaws(const aw_combat_settings_t *s,aw_fighter_t *f) {
    f->weapon=0;f->weapon_skill=AW_SK_H2H;memset(f->damage,0,sizeof(f->damage));
    f->reach=0;f->speed=1;f->weight=0;f->weapon_health=f->weapon_health_max=0;f->weapon_normal=0;
    f->shield=0;f->shield_class=0;f->shield_health=f->shield_health_max=0;
    f->hit_classes=0;f->armor=AW_CombatUnarmoredRating(s,f);
    f->encumbrance=0;
}
/* WEREWOLF-PLAYER-NO-ATTACK-73: playSwishSound 3068-3087 (every swing: WolfSwing), getHandToHandDamage 516-523 (a blow
 * the roll let through, blocked or not: WolfHit; a miss or a swing at nothing: none) */
int AW_CombatWerewolfSwingSounds(const aw_swing_t *out) {
    return AW_WOLF_SWING|(out && out->outcome!=AW_HIT_MISS?AW_WOLF_HIT:0);
}
/* getMaxAttackDistance 363-375: hand to hand (dist 1) times the combat distance, the werewolf's by 1 + the mod */
float AW_CombatWerewolfAttackDistance(const aw_combat_settings_t *s,int werewolf,float mod) {
    return s->fCombatDistance*(werewolf?mod+1.0f:1.0f);
}
/* isAggressive 632-646 (WEREWOLF-FORM-NO-REACTION-71): an NPC against an NPC target in werewolf form, or against the
 * player known as one, rates iWerewolfFightMod more */
int AW_CombatWerewolfFightMod(int attacker_npc,int target_werewolf,int target_known,int mod) {
    return attacker_npc && (target_werewolf || target_known)?mod:0;
}
/* ---- the aggro and flee ratings (aw_combat.h) ---- */
static const char *const ai_names[AW_COMBAT_AI_COUNT]={
    "iFightDistanceBase","fFightDistanceMultiplier","fFightDispMult",
    "fAIFleeHealthMult","fAIFleeFleeMult","fAIMeleeWeaponMult","fAIMeleeArmorMult"
};
const char *AW_CombatAiName(int index) {return index>=0 && index<AW_COMBAT_AI_COUNT?ai_names[index]:0;}
int AW_CombatAiSet(aw_combat_ai_t *a,const char *name,float value) {
    int i;
    for(i=0;i<AW_COMBAT_AI_COUNT;i++){
        const char *x=ai_names[i],*y=name;
        while(*x && (*x|32)==(*y|32)){x++;y++;}
        if(!*x && !*y){((float *)a)[i]=value;return 1;}
    }
    return 0;
}
/* combat.cpp getFightDistanceBias */
static float distance_bias(const aw_combat_ai_t *a,float distance) {
    return a->iFightDistanceBase-a->fFightDistanceMultiplier*distance;
}
/* mechanicsmanagerimp.cpp isAggressive: Fight + static_cast<int>(distance bias + disposition bias) */
int AW_CombatFightRating(const aw_combat_ai_t *a,int fight,int disposition,float distance) {
    return fight+(int)(distance_bias(a,distance)+(50.0f-(float)disposition)*a->fFightDispMult);
}
/* GYM-MENU-SPAR-PICKER-75: the line of that rating (isAggressive: getFightTerm >= 100): 1 when an actor of RATING attacks
 * the player on sight. The one test of it: aw_combat.c AW_CombatAggro starts a fight on sight by it, and dbg spawn's
 * Hostile / Not hostile buttons show a record's stance by it (aw_dbgspawn.c AW_SpawnStance). Declared by its callers:
 * aw_combat.h is keyed by the CHIM world stage. */
int AW_CombatAttacksOnSight(int rating);
int AW_CombatAttacksOnSight(int rating) {return rating>=100;}
/* ACTOR-MECHANICS-USE-STATS-66 row 16 (vanillaRateFlee): the werewolf case: an NPC (not a creature) below
 * iWereWolfLevelToAttack facing an enemy in werewolf form rates iWereWolfFleeMod; -1 when the case does not apply
 * (LEVEL_TO_ATTACK 0: the settings are not in the image, they come from the expansions' masters) */
float AW_CombatWerewolfFleeMod(const aw_fighter_t *f,int enemy_werewolf,float level_to_attack,float flee_mod) {
    return enemy_werewolf && !f->creature && level_to_attack>0 && f->level<level_to_attack?flee_mod:-1;
}
/* aicombataction.cpp vanillaRateFlee; WERE_MOD >= 0 replaces the rating (AW_CombatWerewolfFleeMod) */
float AW_CombatFleeRatingVs(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance,float were_mod) {
    float ratio,rating;
    if(f->flee>=100)return (float)f->flee;
    ratio=f->health_max!=0?f->health/f->health_max:1;
    rating=(1.0f-ratio)*a->fAIFleeHealthMult+f->flee*a->fAIFleeFleeMult;
    if(were_mod>=0)rating=were_mod;
    if(rating!=0)rating+=distance_bias(a,distance);
    return rating;
}
float AW_CombatFleeRating(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance) {
    return AW_CombatFleeRatingVs(a,f,distance,-1);
}
/* spellpriority.cpp vanillaRateSpell: the anti-flee rating of a spell that is the best action: its success chance x
 * fAIRangeMagicSpellMult when one effect is on Target (0 against a swimming enemy), else x fAIMagicSpellMult */
float AW_CombatSpellAntiFlee(float chance,int ranges,float spell_mult,float range_spell_mult,int enemy_swimming) {
    float mult=spell_mult;
    if(ranges&(1<<2))mult=enemy_swimming?0:range_spell_mult;
    return chance*mult;
}
/* weaponpriority.cpp vanillaRateWeaponAndAmmo (melee); hand to hand: the empty weapon rates 0. The fighter's own armour
 * rating counts an active Shield (MAGIC-SHIELD-NOT-IN-FLEE-RATING-72: OpenMW 0.53 weaponpriority.cpp 207 reads
 * getArmorRating, npc.cpp 1068 and creature.cpp 568 add the Shield magnitude; it counted only in the blows taken) */
float AW_CombatAntiFleeRating(const aw_combat_ai_t *a,const aw_fighter_t *f) {
    float skill,best=0;int i;
    if(!f->weapon)return 0;
    skill=f->skills[f->weapon_skill<27?f->weapon_skill:AW_SK_H2H]*.01f;
    for(i=0;i<3;i++)if(f->damage[i][1]*skill*a->fAIMeleeWeaponMult>best)best=f->damage[i][1]*skill*a->fAIMeleeWeaponMult;
    return (f->armor+(f->armor_magic>0?f->armor_magic:0))*a->fAIMeleeArmorMult+best;
}
/* aicombataction.cpp makeFleeDecision */
int AW_CombatFleeDecisionVs(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance,float were_mod,float anti) {
    float rating=AW_CombatFleeRatingVs(a,f,distance,were_mod);
    if(rating<100.0f)rating=0;
    return rating>anti;
}
int AW_CombatFleeDecision(const aw_combat_ai_t *a,const aw_fighter_t *f,float distance) {
    return AW_CombatFleeDecisionVs(a,f,distance,-1,AW_CombatAntiFleeRating(a,f));
}
/* ACTOR-RANGED-RATING-MELEE-REACH-74, COMBAT-FLEE-RULE-PARTIAL-66: the greatest distance an actor attacks from, in game
 * units, by what it holds now (OpenMW 0.53 aicombataction.cpp getMaxAttackDistance 265-376, read, not copied):
 * WEAPON its sheet's (0 hand to hand, else 1 + the weapon type), REACH that weapon's reach, AMMO_SPEED its round's speed
 * (0: none known, counted 1), SPELL 1 while its magic is the drawn action (SPELL_SPEED the Target effect's speed, 0
 * counted 1, x 1000: fTargetSpellMaxSpeed of the masters, never below 1000, 341-342), WEREWOLF 1 in that form
 * (fCombatDistance x (1 + WERE_MOD), 369-370). A bow, crossbow or thrown weapon: fProjectileMaxSpeed x the round's
 * speed (347-355); a melee weapon of reach above 1 its reach (357-360); else 1; a distance below the combat distance is
 * multiplied by it (372-373). The weighing of a fighter's weapons asks it of the ENEMY (rateWeapon 55: a ranged weapon
 * rates with fAIRangeMeleeWeaponMult only beyond it) and a fleeing fighter of its PURSUER (updateFleeing 393). Pure.
 * Declared where it is used (aw_combat.c), not in aw_combat.h (a build stage keys it). */
float AW_CombatMaxAttackDistance(const aw_combat_settings_t *s,int weapon,float reach,float ammo_speed,int spell,
                                 float spell_speed,int werewolf,float were_mod);
float AW_CombatMaxAttackDistance(const aw_combat_settings_t *s,int weapon,float reach,float ammo_speed,int spell,
                                 float spell_speed,int werewolf,float were_mod) {
    float dist=1,combat;
    if(!s)return 0;
    if(spell)dist=(spell_speed>0?spell_speed:1)*1000.0f;
    else if(AW_COMBAT_RANGED(weapon))dist=AW_PROJECTILE_MAX_SPEED*(ammo_speed>0?ammo_speed:1);
    else if(weapon && reach>1)dist=reach;
    if(!(dist>0))dist=1;
    combat=s->fCombatDistance;
    if(werewolf)combat*=were_mod+1;
    if(dist<combat)dist*=combat;
    return dist;
}
/* COMBAT-FLEE-RULE-PARTIAL-66 (MECHANICS_PARITY row 16): the rating a fighter's weapon weighs against fleeing, a ranged
 * one with its round (OpenMW 0.53 weaponpriority.cpp vanillaRateWeaponAndAmmo 173-209, read, not copied): the skill of
 * the weapon / 100 x (the chop's maximum x fAIMeleeWeaponMult; for a bow, crossbow or thrown weapon the chop with the
 * round's chop maximum AMMO_MAX (below 0: no round) x RANGE_MULT, fAIRangeMeleeWeaponMult, or 0 without a round or
 * against an ENEMY_SWIMMING; 192-201), the slash's and the thrust's maximum x fAIMeleeWeaponMult; the best of the three
 * + the armour rating (its Shield included) x fAIMeleeArmorMult; 0 with no weapon. A thrown weapon has no round in that
 * rule (its chop counts 0). AW_CombatAntiFleeRating is the melee case; it rated a bow's chop alone at the melee
 * multiplier. Pure. Declared where it is used (aw_combat.c), not in aw_combat.h (a build stage keys it). */
float AW_CombatAntiFleeRatingAmmo(const aw_combat_ai_t *a,const aw_fighter_t *f,int ammo_max,int enemy_swimming,
                                  float range_mult);
float AW_CombatAntiFleeRatingAmmo(const aw_combat_ai_t *a,const aw_fighter_t *f,int ammo_max,int enemy_swimming,
                                  float range_mult) {
    float skill,chop_mult,bonus=0,chop,slash,thrust,best;
    if(!a || !f || !f->weapon)return 0;
    skill=f->skills[f->weapon_skill<27?f->weapon_skill:AW_SK_H2H]*.01f;
    chop_mult=a->fAIMeleeWeaponMult;
    if(AW_COMBAT_RANGED(f->weapon)){
        if(ammo_max>=0 && !enemy_swimming){bonus=(float)ammo_max;chop_mult=range_mult;}
        else chop_mult=0;
    }
    chop=(f->damage[0][1]+bonus)*skill*chop_mult;
    slash=f->damage[1][1]*skill*a->fAIMeleeWeaponMult;thrust=f->damage[2][1]*skill*a->fAIMeleeWeaponMult;
    best=chop>slash?chop:slash;if(thrust>best)best=thrust;
    return (f->armor+(f->armor_magic>0?f->armor_magic:0))*a->fAIMeleeArmorMult+best;
}
/* COMBAT-FLEE-RULE-PARTIAL-66: a fleeing fighter that stood still runs again (OpenMW 0.53 aicombat.cpp updateFleeing,
 * FleeState_Idle 391-395: in sight of its pursuer, and the pursuer's greatest attack distance TRIGGER (game units,
 * AW_CombatMaxAttackDistance) is 1000 or more or the gap GAP is within it). 1: it runs. Pure. Declared where it is used
 * (aw_combat.c), not in aw_combat.h (a build stage keys it). */
int AW_CombatFleeRunsOn(float trigger,float gap,int sight);
int AW_CombatFleeRunsOn(float trigger,float gap,int sight) {
    return sight && (trigger>=1000.0f || gap<=trigger);
}
/* the Fight and Flee effects (aw_combat.h): the own kind's slot is the humanoid one (even) for a person, the creature one
 * (odd) for a creature */
int AW_CombatAiEffects(const float m[AW_AI_FX_COUNT],int npc,int undead,int mod[2]) {
    int own=npc?0:1;
    float calm=m[AW_AI_FX_CALM_HUMANOID+own],frenzy=m[AW_AI_FX_FRENZY_HUMANOID+own];
    float demoralize=m[AW_AI_FX_DEMORALIZE_HUMANOID+own],rally=m[AW_AI_FX_RALLY_HUMANOID+own];
    float turn=!npc && undead?m[AW_AI_FX_TURN_UNDEAD]:0;
    mod[0]=(int)frenzy-(int)calm;
    mod[1]=(int)demoralize+(int)turn-(int)rally;
    if(calm==0 && frenzy==0 && demoralize==0 && rally==0 && turn==0)return 0;
    return AW_AI_FX_ANY|(calm>0?AW_AI_FX_CALM:0);
}
int AW_CombatAiSetting(int base,int mod,int capped) {
    return capped && base+mod<0?0:base+mod;
}

/* Actors::calculateRestoration (fatigue only) */
int AW_CombatRecover(const aw_combat_settings_t *s,aw_fighter_t *f,float seconds) {
    if(f->dead || seconds<=0)return 0;
    if(f->fatigue<f->fatigue_max){
        f->fatigue+=seconds*(s->fFatigueReturnBase+s->fFatigueReturnMult*f->attributes[AW_END]);
        if(f->fatigue>f->fatigue_max)f->fatigue=f->fatigue_max;
    }
    if(f->knocked==2 && f->fatigue>=0){f->knocked=0;return 1;}
    return 0;
}

/* aw_combat.h AW_CombatCreatureSheet (OpenMW mwclass/creature.cpp hit, getSkill, getArmorRating). */
int AW_CombatCreatureSheet(const aw_actor_base_t *b,const char *id,aw_fighter_t *o) {
    int i;
    memset(o,0,sizeof(*o));
    if(!b || b->kind!=1 || !b->health || !id || !*id || strlen(id)>=sizeof(o->id))return 0;
    strcpy(o->id,id);strcpy(o->name,id);
    o->level=b->level;
    for(i=0;i<8;i++)o->attributes[i]=(unsigned char)(b->attributes[i]>255?255:b->attributes[i]);
    for(i=0;i<27;i++)o->skills[i]=b->skills[i];
    o->health=o->health_max=b->health;o->fatigue=o->fatigue_max=b->fatigue;o->magicka=b->magicka;
    o->fight=b->fight;o->flee=b->flee;
    o->weapon=0;o->weapon_skill=AW_SK_H2H;
    for(i=0;i<6;i++)o->damage[i/2][i%2]=(unsigned char)(b->attack[i]>255?255:b->attack[i]);
    o->creature=(unsigned char)(b->flags&AWR_BIPEDAL?2:1);
    o->armor=0;o->aware=1;
    return 1;
}
/* aw_combat.h AW_CombatCreatureWeapon (NPC-CREATURE-COMBAT-STYLE-STATS-66): the melee weapon a creature with the
 * "weapon and shield" flag holds (its actor row's weapon entry, the builder's choice as for an NPC) on its sheet:
 * OpenMW 0.51 mwclass/creature.cpp hit takes the weapon's damage for the attack, adjusted as an NPC's (condition,
 * strength); the skill stays the creature's combat value (getSkill). A bow, crossbow or thrown weapon (types 9-11,
 * ACTOR-RANGED-COMBAT-MISSING-66) is held for the shot (Marksman); ammunition (12, 13) is never the weapon.
 * ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74: a thrown weapon has no condition (OpenMW 0.53 mwworld/store.cpp 919-920: the
 * thrown type's flags hold no HasHealth; mwclass/weapon.cpp hasItemHealth 67; combat.cpp reduceWeaponCondition 424 and
 * adjustWeaponDamage skip it; read, not copied), so its condition is 0 of 0 here: its shots never wear it (wear) and its
 * damage is never scaled down (ratio). It took the record's health, so an actor's darts wore down shot by shot. */
int AW_CombatCreatureWeapon(aw_fighter_t *o,const aw_item_t *it) {
    static const unsigned char skill[12]={AW_SK_SHORT,AW_SK_LONG,AW_SK_LONG,AW_SK_BLUNT,AW_SK_BLUNT,AW_SK_BLUNT,
                                          AW_SK_SPEAR,AW_SK_AXE,AW_SK_AXE,AW_SK_MARKSMAN,AW_SK_MARKSMAN,AW_SK_MARKSMAN};
    int i;
    if(!o || !it || it->kind!=AWK_WEAPON || it->type>11)return 0;
    o->weapon=(unsigned char)(1+it->type);o->weapon_skill=skill[it->type];
    for(i=0;i<6;i++)o->damage[i/2][i%2]=it->damage[i];
    o->reach=it->reach;o->speed=it->speed>0?it->speed:1;o->weight=it->weight;
    o->weapon_health=o->weapon_health_max=it->type==11?0:(float)it->health;   /* a thrown one: none */
    return 1;
}
/* local.lua pickRandomArmor: the band each slot ends at (cuirass, helmet, greaves, boots, left and right pauldron,
 * left and right gauntlet, shield). */
int AW_CombatArmorHitSlot(int roll100) {
    static const unsigned char ends[AW_ARMOR_HIT_SLOTS]={30,40,50,60,70,80,85,90,100};
    int i;
    for(i=0;i<AW_ARMOR_HIT_SLOTS-1;i++)if(roll100<ends[i])return i;
    return AW_ARMOR_HIT_SLOTS-1;
}
/* ARMOUR-PIECE-NO-WEAR-73: the condition points the armour piece a blow lands on loses (OpenMW 0.53 files/data-mw/scripts/
 * omw/combat/local.lua applyArmor 20-35 with common.lua adjustDamageForArmor 167-171 and data/scripts/omw/mechanics/
 * globalcontroller.lua onModifyItemCondition 25-33; read, not copied): HEALTH the blow's health damage before armour (after
 * the critical and downed multipliers, before the difficulty), RATING the victim's armour rating with its Shield effect;
 * the damage after armour HEALTH x max(HEALTH / (HEALTH + RATING), fCombatArmorMinMult), before its floor of 1, and the
 * piece loses the whole part of the difference rounded away from zero, -floor(after - HEALTH) (the condition is a whole
 * number there). 0 with no health damage. In double, as the script reckons. Pure. Declared where it is used (aw_combat.c),
 * not in aw_combat.h (a build stage keys it). */
int AW_CombatArmorWear(const aw_combat_settings_t *s,float health,float rating);
int AW_CombatArmorWear(const aw_combat_settings_t *s,float health,float rating) {
    double d=health,r=rating>0?rating:0,x,after;
    if(!s || !(health>0))return 0;
    x=d/(d+r);
    if(x<(double)s->fCombatArmorMinMult)x=(double)s->fCombatArmorMinMult;
    after=d*x;
    return (int)-floor(after-d);
}
/* The swing's sounds (aw_combat.h): character.cpp playSwishSound, combat.cpp blockMeleeAttack and
 * getHandToHandDamage, local.lua applyArmor and onHit, npc.cpp hit. The roll is a cosmetic one (not the fight's
 * generator), so a seed still replays a fight. */
int AW_CombatSwingSounds(const aw_swing_t *out,const aw_fighter_t *victim,int by_player,unsigned long roll,int *sounds) {
    int n=0,c;
    sounds[n++]=AW_SND_SWISH;
    if(!out)return n;
    if(out->outcome==AW_HIT_BLOCKED){
        c=victim?victim->shield_class:0;sounds[n++]=AW_SND_LIGHT+(c<=2?c:0);
    }else if(out->outcome==AW_HIT_MISS){
        if(by_player)sounds[n++]=AW_SND_MISS;
    }else if(out->outcome==AW_HIT_FATIGUE){
        sounds[n++]=(roll>>7)&1?AW_SND_PUNCH2:AW_SND_PUNCH;
    }else{
        c=victim?AW_HIT_CLASS(victim,AW_CombatArmorHitSlot((int)(roll%100))):0;
        if(c>=1 && c<=3)sounds[n++]=AW_SND_LIGHT+c-1;
        sounds[n++]=AW_SND_HEALTH;
        if(out->critical)sounds[n++]=AW_SND_CRITICAL;
    }
    return n;
}
/* ---- the shot (aw_combat.h, ACTOR-RANGED-COMBAT-MISSING-66) ---- */
int AW_CombatAmmoType(int weapon) {
    return weapon==10?13:weapon==11?14:weapon==12?0:-1;
}
int AW_CombatShootNow(const aw_fighter_t *f,int ammo,float gap,int sight) {
    return f && AW_COMBAT_RANGED(f->weapon) && ammo>0 && sight && gap<=AW_PROJECTILE_MAX_SPEED;
}
float AW_CombatShotSpeed(float strength) {
    if(strength<0)strength=0;
    if(strength>1)strength=1;
    return AW_PROJECTILE_MIN_SPEED+(AW_PROJECTILE_MAX_SPEED-AW_PROJECTILE_MIN_SPEED)*strength;
}
/* ACTOR-SHOT-FLIGHT-NUMBERS-69: a thrown weapon flies at fThrownWeaponMinSpeed + (fThrownWeaponMaxSpeed -
 * fThrownWeaponMinSpeed) x the draw, the masters' 300 and 1,000 units a second (OpenMW 0.53 apps/openmw/mwrender/
 * weaponanimation.cpp releaseArrow 133-135; the values the editor's default settings list, apps/opencs/model/world/
 * defaultgmsts.cpp; read, not copied); it flew at a bow's 400 to 3,000. Declared where it is used (aw_combat.c), not
 * in aw_combat.h (a build stage keys it). */
#define THROWN_MIN_SPEED 300.0f
#define THROWN_MAX_SPEED 1000.0f
float AW_CombatThrowSpeed(float strength);
float AW_CombatThrowSpeed(float strength) {
    if(!(strength>0))strength=0;
    if(strength>1)strength=1;
    return THROWN_MIN_SPEED+(THROWN_MAX_SPEED-THROWN_MIN_SPEED)*strength;
}
/* ACTOR-SHOT-FLIGHT-NUMBERS-69: the original aims an actor's shot straight at its target, from the shooter's weapon
 * height to the target's middle, with no allowance for the drop (OpenMW 0.53 apps/openmw/mwworld/worldimp.cpp
 * aimToTarget, mwmechanics/aicombat.cpp 185-193 turning the actor to that direction, weaponanimation.cpp releaseArrow
 * 111-114: the shot leaves along the actor's facing; read, not copied); a slow shot falls short of a far target. DIR the
 * unit direction from FROM to TO. AW_CombatShotAim (above the target by the drop) stays as the earlier method. */
void AW_CombatShotAimStraight(const float from[3],const float to[3],float dir[3]);
void AW_CombatShotAimStraight(const float from[3],const float to[3],float dir[3]) {
    float d[3],len;int k;
    for(k=0;k<3;k++)d[k]=to[k]-from[k];
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
    if(len<1e-4f){dir[0]=1;dir[1]=dir[2]=0;return;}
    for(k=0;k<3;k++)dir[k]=d[k]/len;
}
void AW_CombatShotAim(const float from[3],const float to[3],float speed,float gravity,float dir[3]) {
    float d[3],len,flat,t,horizontal=speed,dz;int k,pass;
    for(k=0;k<3;k++)d[k]=to[k]-from[k];
    dz=d[2];flat=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    /* aim above by the drop over the flight; the flight time by the horizontal speed of the last aim (three passes) */
    for(pass=0;pass<3;pass++){
        t=horizontal>0?flat/horizontal:0;
        d[2]=dz+gravity*t*t*.5f;
        len=(float)sqrt(flat*flat+d[2]*d[2]);
        horizontal=len>1e-4f?speed*flat/len:speed;
    }
    len=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
    if(len<1e-4f){dir[0]=1;dir[1]=dir[2]=0;return;}
    for(k=0;k<3;k++)dir[k]=d[k]/len;
}
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the share of the player's first-person swing at which his shot leaves. The hands
 * play a ranged weapon's group from "shoot start" to "shoot follow stop" as FRAMES poses sampled evenly from the one key
 * to the other, both ends included (tools/prepare_hands.py stance_clips and sample_clips: the punch's 10), pose i shown
 * over the i-th FRAMES-th of the swing (aw_hand_models.c AW_HandClipFrame). The original looses the round at the group's
 * "shoot release" key (OpenMW 0.53 apps/openmw/mwmechanics/character.cpp handleTextKey 1150-1157; read, not copied), so
 * the shot leaves as the pose nearest that key is shown. FROM, RELEASE, TO: the three keys' frames in a table of the
 * group (any rate). The original's first-person file puts the release at 0.759 of the bow's span, 0.217 of the
 * crossbow's and 0.385 of a throw's (base_anim.1st.nif; the third-person base_anim.nif the same): the poses 7, 2 and 3 of
 * 10, a share of 0.7, 0.2 and 0.3, where every shot left at the punch's hit moment (0.71). Declared where it is used
 * (aw_animkit.c), not in aw_combat.h (a build stage keys it). -1 when the keys make no span. Pure. */
float AW_CombatShotReleaseShare(int from,int release,int to,int frames);
float AW_CombatShotReleaseShare(int from,int release,int to,int frames) {
    int k;
    if(frames<2 || from<0 || release<from || to<=release)return -1;
    k=(int)((float)(release-from)*(float)(frames-1)/(float)(to-from)+.5f);
    if(k>frames-1)k=frames-1;
    return (float)k/(float)frames;
}
void AW_CombatShotStep(const float pos[3],float vel[3],float gravity,float dt,float next[3]) {
    int k;
    for(k=0;k<3;k++)next[k]=pos[k]+vel[k]*dt;
    vel[2]-=gravity*dt;
}
void AW_CombatShotSheet(const aw_fighter_t *a,const unsigned char ammo_chop[2],aw_fighter_t *out) {
    int i,v;
    *out=*a;
    for(i=0;i<2;i++){v=a->damage[0][i]+(ammo_chop?ammo_chop[i]:0);out->damage[0][i]=(unsigned char)(v>255?255:v);}
}
/* ARENA-RANGED-NO-AMMO-69: how a fighter rates a weapon it carries for its next action (rule from OpenMW
 * apps/openmw/mwmechanics/weaponpriority.cpp rateWeapon 22-144 and rateAmmo 146-165, combat.cpp adjustWeaponDamage
 * 452-476, the weapon classes and their condition of mwworld/store.cpp 887-927; read, not copied; the builder's opening
 * choice is the same rule without the enemy, tools/prepare_combat.py combat_rating). IT the item, carried by ACTOR, its
 * enemy ENEMY. AMMO -1 is the weapon pass (a round rates 0), 12 or 13 the pass for the rounds of that type (only that
 * type rates). ARROW and BOLT: the best round's rating of each type (a bow or crossbow rates 0 without one, with one
 * that rating is added). MELEE_MULT and RANGE_MULT: the game's fAIMeleeWeaponMult and fAIRangeMeleeWeaponMult, the
 * second for a ranged weapon, a thrown one or a round while ACTOR stands beyond ENEMY's reach (BEYOND 1). WET 1:
 * either is under water (no ranged weapon or round rates). CONDITION: the weapon's condition over its maximum (melee
 * weapons, bows and crossbows have one; 0 rates 0). RESIST: the enemy's resistance to ordinary weapons as a fraction
 * as IT meets it: the caller passes 0 for a silver, magical or enchanted weapon or round (aw_combat.c weigh_resist,
 * ACTOR-WEAPON-ALWAYS-ORDINARY-69; rateWeapon 82-86), a bow or crossbow never meets it. Not weighed: a Cast When Strikes
 * enchantment (rateEffects) and the werewolf's silver multiplier. A creature's hit chance takes its Combat value (a
 * combat skill of its sheet), its weapon skill only decides whether it uses the weapon at all. Pure. */
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist);
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist) {
    static const unsigned char skill[14]={AW_SK_SHORT,AW_SK_LONG,AW_SK_LONG,AW_SK_BLUNT,AW_SK_BLUNT,AW_SK_BLUNT,
                                          AW_SK_SPEAR,AW_SK_AXE,AW_SK_AXE,AW_SK_MARKSMAN,AW_SK_MARKSMAN,AW_SK_MARKSMAN,
                                          AW_SK_MARKSMAN,AW_SK_MARKSMAN};
    int type,melee,ranged,rnd;float chop,slash,thrust,sum,r,mult=melee_mult;aw_fighter_t a;
    if(!s || !actor || !enemy || !it || it->kind!=AWK_WEAPON || it->type>13)return 0;
    type=it->type;melee=type<=8;ranged=type==9 || type==10;rnd=type>=12;
    if((melee || ranged) && !(condition>0))return 0;              /* a broken weapon (hasItemHealth, health 0) */
    if(ammo>=0?type!=ammo:rnd)return 0;
    if(!melee){
        if(wet)return 0;                                            /* no ranged fight under water */
        if(beyond)mult=range_mult;
    }
    chop=(it->damage[0]+it->damage[1])*.5f;
    if(type==11)r=chop*2;                    /* a thrown weapon is the weapon and the round of its hit */
    else if(!melee)r=chop;
    else{
        slash=(it->damage[2]+it->damage[3])*.5f;thrust=(it->damage[4]+it->damage[5])*.5f;sum=chop+slash+thrust;
        r=sum>0?(slash*slash+thrust*thrust+chop*chop)/sum:0;
    }
    if(melee || ranged)r*=condition<1?condition:1;
    r*=s->fDamageStrengthBase+actor->attributes[AW_STR]*s->fDamageStrengthMult*.1f;
    if(!ranged)r*=AW_CombatNormalWeaponFactor(1,resist,NULL);
    else if(type==9)r=arrow>0?r+arrow:0;
    else r=bolt>0?r+bolt:0;
    if(actor->skills[skill[type]]<=0)return 0;                      /* no skill in it: its fists */
    a=*actor;a.weapon=(unsigned char)(1+type);a.weapon_skill=actor->creature?AW_SK_LONG:skill[type];
    r*=clampf(AW_CombatHitChance(s,&a,enemy)/100.0f,.01f,1);
    if(!rnd)r*=it->speed;
    return r*mult;
}
