/* SPDX-License-Identifier: GPL-2.0-or-later
 * Wear, the Shield effect, the repair rule and the smith's price worked by hand (ARMOUR-PIECE-NO-WEAR-73,
 * COMBAT-SHIELD-EFFECT-NO-ARMOR-61, REPAIR-AMOUNT-EXTENDED-PRECISION-75; docs/GAME_FORMULAS.md rows 80 and 81), on the
 * unmodified rule functions with synthetic fighters and a synthetic smith. An outside review's fixture, kept as written.
 *   A 30-point chop from a full-condition weapon against armour rating 20 (OpenMW 0.53 omw/combat/local.lua
 *   adjustDamageForArmor and applyArmor: the blow times max(fCombatArmorMinMult, damage / (damage + rating)), the
 *   struck piece losing what its armour took off): 18 health and 12 condition. The Shield effect adds its magnitude to
 *   the rating (AW_CombatPlayerArmorRating): Shield 25 gives 12 health and 18 condition, Shield 30 11.25 and 19. Shield
 *   spares health and costs the armour more. A half-worn weapon strikes for half (15): 6.43 health, 9 condition, one
 *   point of the weapon's own (combat.cpp reduceWeaponCondition: max(1, fWeaponDamageMult x damage), cut). A miss
 *   with one point left spends it and the weapon breaks and leaves the hand.
 *   The repair chance at Strength 60, Luck 40, Armorer 20 (mwmechanics/repair.cpp 37-50): 38 % rested, 23 % at no
 *   fatigue; every tool quality's amount over the rolls 0..99 is max(1, 3 x quality x roll) cut (repair.cpp 56), up to full.
 *   The smith's price (mwgui/merchantrepair.cpp 70-83: fRepairMult, then the barter offer): value 200, condition 600/1000, equal
 *   stats at disposition 50: 80; disposition 70 or the buyer's Mercantile 20 higher: 70; one point missing: 1. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "aw_combat.h"
#include "aw_dial.h"
#include "aw_security.h"
extern float aw_combat_unarmoured;
int AW_CombatArmorWear(const aw_combat_settings_t *,float,float);
static void store(unsigned char *p,int i,float f){
    uint32_t u;
    memcpy(&u,&f,4);
    p[4*i]=u>>24;p[4*i+1]=u>>16;p[4*i+2]=u>>8;p[4*i+3]=u;
}
static void smith(void){
    aw_dial_t d={0};aw_dial_person_t buyer={0},smith={0};
    unsigned char settings[4*AW_DIAL_SETTINGS]={0};
    store(settings,AW_DIAL_SET_REPAIR_MULT,1);
    store(settings,AW_DIAL_SET_FATIGUE_BASE,1.25f);
    store(settings,AW_DIAL_SET_FATIGUE_MULT,.5f);
    d.settings=d.data=settings;
    buyer.fatigue=smith.fatigue=1;
    buyer.mercantile=smith.mercantile=35;
    buyer.personality=smith.personality=50;
    buyer.luck=smith.luck=40;
    /* Durability 600/1000, base value 200. r=5, service before barter=80. */
    assert(AW_DialRepairPrice(&d,200,1000,600,&buyer,&smith,50)==80);
    assert(AW_DialRepairPrice(&d,200,1000,600,&buyer,&smith,70)==70);
    buyer.mercantile+=20;
    assert(AW_DialRepairPrice(&d,200,1000,600,&buyer,&smith,50)==70);
    assert(AW_DialRepairPrice(&d,200,1000,999,&buyer,&smith,50)==1);
    puts("Smith, equal stats at disposition 50 = 80. Disposition +20 or buyer Mercantile +20 = 70. Minimum = 1.");
}
static void hit(int magic,int condition,int miss,float expected,int wear,int weapon_wear){
    aw_combat_settings_t s={0};aw_fighter_t a={0},v={0};aw_swing_t out;
    aw_combat_rng_t rng;int cost;
    s.fCombatArmorMinMult=.25f;s.fDamageStrengthBase=.5f;s.fDamageStrengthMult=.1f;
    s.fWeaponDamageMult=.1f;s.fFatigueBase=1.25f;s.fFatigueMult=.5f;
    a.weapon=1;a.weapon_skill=6;a.skills[6]=100;a.attributes[AW_STR]=50;
    a.damage[AW_ATTACK_CHOP][0]=a.damage[AW_ATTACK_CHOP][1]=30;
    a.weapon_health=condition;a.weapon_health_max=100;
    a.fatigue=a.fatigue_max=v.fatigue=v.fatigue_max=100;
    a.health=a.health_max=v.health=v.health_max=100;
    v.aware=1;v.armor=20;v.armor_magic=magic;
    if(miss)a.attack_mod=-200;
    AW_CombatSeed(&rng,73);
    AW_CombatSwing(&s,&a,&v,AW_ATTACK_CHOP,1,0,1,&rng,&out);
    assert(out.weapon_wear==weapon_wear && a.weapon_health==condition-weapon_wear);
    assert(fabsf(100-v.health-expected)<.001f);
    if(miss){assert(out.outcome==AW_HIT_MISS && out.weapon_broke && !a.weapon);puts("Miss consumed final weapon point and unequipped weapon.");return;}
    assert(out.outcome==AW_HIT_HEALTH && fabsf(out.raw-30.f*condition/100)<.001f);
    cost=AW_CombatArmorWear(&s,aw_combat_unarmoured,v.armor+v.armor_magic);
    assert(cost==wear);
    printf("Weapon %d/100. Raw %.2f. AR 20 + Shield %d. HP loss %.2f. Armour wear %d. Weapon wear %d.\n",
        condition,(double)out.raw,magic,(double)out.damage,cost,weapon_wear);
}
int main(void){
    aw_security_settings_t s;int q,r,x,y;
    const float qualities[]={.5f,.8f,1,1.3f,1.7f,2};
    AW_SecurityDefaults(&s);
    assert(AW_SecurityRepairPercent(AW_SecurityRepairChance(60,40,20,AW_SecurityFatigueTerm(&s,100,100)))==38);
    assert(AW_SecurityRepairPercent(AW_SecurityRepairChance(60,40,20,AW_SecurityFatigueTerm(&s,0,100)))==23);
    for(q=0;q<6;q++)for(r=0;r<100;r++){
        x=(int)(3.f*qualities[q]*r);if(x<1)x=1;y=AW_SecurityRepairAmount(&s,qualities[q],r);
        assert(x==y && AW_SecurityRepaired(17,y,100)==(17+x<100?17+x:100));
    }
    puts("Six tool qualities x 100 rolls passed. Threshold fixture gives 38% rested and 23% depleted.");
    hit(0,100,0,18,12,3);hit(25,100,0,12,18,3);hit(30,100,0,11.25f,19,3);
    hit(0,50,0,225.f/35,9,1);hit(0,1,1,0,0,1);smith();return 0;
}
