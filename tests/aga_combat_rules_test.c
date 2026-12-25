/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_combat_rules.c alone: the settings table, fatigue term, hit chance,
 * weapon and hand-to-hand damage, armour, block, knockdown, knockout,
 * fatigue return and the seeded generator. Values are worked by hand from
 * the formulas cited in aw_combat.h with the original game's settings. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_combat.h"
#include "aw_combat_were.h"

static aw_combat_settings_t s;
static int near(float a,float b){return fabsf(a-b)<.01f;}
/* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69 (aw_combat_rules.c, not in aw_combat.h); weak as below */
float AW_CombatElementalShield(const aw_fighter_t *a,float magnitude,float resistance,float mult,int roll) __attribute__((weak));
/* ARENA-RANGED-NO-AMMO-69 (aw_combat_rules.c, not in aw_combat.h); weak, so this file also builds on the rules before
 * it and fails there by a check */
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist) __attribute__((weak));
/* ACTOR-SHOT-FLIGHT-NUMBERS-69 (aw_combat_rules.c, not in aw_combat.h); weak as above */
float AW_CombatThrowSpeed(float strength) __attribute__((weak));
void AW_CombatShotAimStraight(const float from[3],const float to[3],float dir[3]) __attribute__((weak));
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 (aw_combat_rules.c, not in aw_combat.h); weak as above */
float AW_CombatShotReleaseShare(int from,int release,int to,int frames) __attribute__((weak));
/* COMBAT-DIFFICULTY-NOT-SCALED-69 (aw_combat_rules.c, not in aw_combat.h); weak as above */
float AW_CombatDifficultyFactor(int difficulty,float mult,int attacker_player,int victim_player) __attribute__((weak));
extern float aw_combat_difficulty __attribute__((weak));
/* ARMOUR-PIECE-NO-WEAR-73: the struck piece's wear and the blow's health damage before armour (declared where used) */
int AW_CombatArmorWear(const aw_combat_settings_t *s,float health,float rating) __attribute__((weak));
extern float aw_combat_unarmoured __attribute__((weak));
/* SHOT-UNAWARE-MELEE-CRITICAL-70 (aw_combat_rules.c, not in aw_combat.h); weak as above */
void AW_CombatShotSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,aw_combat_rng_t *r,
                        aw_swing_t *out) __attribute__((weak));
/* ACTOR-LOAD-NOT-COUNTED-66, ACTOR-RANGED-RATING-MELEE-REACH-74, COMBAT-FLEE-RULE-PARTIAL-66 (aw_combat_rules.c, not in
 * aw_combat.h); weak as above */
float AW_CombatAttackFatigue(const aw_combat_settings_t *s,const aw_fighter_t *a,float strength) __attribute__((weak));
float AW_CombatMaxAttackDistance(const aw_combat_settings_t *s,int weapon,float reach,float ammo_speed,int spell,
                                 float spell_speed,int werewolf,float were_mod) __attribute__((weak));
float AW_CombatAntiFleeRatingAmmo(const aw_combat_ai_t *a,const aw_fighter_t *f,int ammo_max,int enemy_swimming,
                                  float range_mult) __attribute__((weak));
int AW_CombatFleeRunsOn(float trigger,float gap,int sight) __attribute__((weak));
static void settings(void) {
    static const struct {const char *n;float v;} rows[]={
        {"fFatigueBase",1.25f},{"fFatigueMult",.5f},{"fCombatDistance",128},{"fHandToHandReach",1},
        {"fMinHandToHandMult",.1f},{"fMaxHandToHandMult",.5f},{"fHandtoHandHealthPer",.1f},
        {"fDamageStrengthBase",.5f},{"fDamageStrengthMult",.1f},{"fCombatArmorMinMult",.25f},{"fCombatKODamageMult",1.5f},
        {"fCombatCriticalStrikeMult",4},{"fKnockDownMult",.5f},{"iKnockDownOddsBase",50},{"iKnockDownOddsMult",50},
        {"fFatigueAttackBase",2},{"fFatigueAttackMult",0},{"fWeaponFatigueMult",.25f},
        {"fFatigueReturnBase",2.5f},{"fFatigueReturnMult",.02f},{"fUnarmoredBase1",.1f},{"fUnarmoredBase2",.065f},
        {"iBlockMinChance",10},{"iBlockMaxChance",50},{"fSwingBlockBase",1},{"fSwingBlockMult",1},{"fBlockStillBonus",1.25f},
        {"fFatigueBlockBase",4},{"fFatigueBlockMult",0},{"fWeaponFatigueBlockMult",1},
        {"fCombatBlockLeftAngle",-90},{"fCombatBlockRightAngle",30},{"fCombatDelayNPC",.1f},
        {"fNPCHealthBarTime",3},{"fNPCHealthBarFade",.5f},{"fWeaponDamageMult",.1f},
        {"fCombatAngleXY",60},{"fCombatAngleZ",60},{"fCombatInvisoMult",.2f}};
    int i;
    assert(sizeof(aw_combat_settings_t)==AW_COMBAT_SETTING_COUNT*sizeof(float));
    assert(sizeof(rows)/sizeof(*rows)==AW_COMBAT_SETTING_COUNT);
    memset(&s,0,sizeof(s));
    for(i=0;i<AW_COMBAT_SETTING_COUNT;i++){
        assert(AW_CombatSettingSet(&s,rows[i].n,rows[i].v));
        assert(AW_CombatSettingIndex(rows[i].n)==i && !strcmp(AW_CombatSettingName(i),rows[i].n));
    }
    assert(AW_CombatSettingIndex("FFATIGUEBASE")==0);       /* case-insensitive, as GMST names */
    assert(!AW_CombatSettingSet(&s,"fNoSuchSetting",1) && !AW_CombatSettingName(AW_COMBAT_SETTING_COUNT));
    assert(s.fNPCHealthBarFade==.5f && s.fCombatDelayNPC==.1f && s.iBlockMaxChance==50);
}
/* Mevil Molor's sheet (fixed stats; steel mace, chitin shield). */
static aw_fighter_t mevil(void) {
    static const unsigned char a[8]={62,56,36,63,78,47,35,40};
    static const unsigned char k[27]={47,15,15,15,32,37,32,32,52,6,16,6,6,6,11,6,6,38,6,6,38,11,33,11,19,6,38};
    aw_fighter_t f;memset(&f,0,sizeof(f));strcpy(f.id,"mevil molor");strcpy(f.name,"Mevil Molor");f.level=9;
    memcpy(f.attributes,a,8);memcpy(f.skills,k,27);
    f.health=f.health_max=94;f.fatigue=f.fatigue_max=208;f.weapon=4;f.weapon_skill=AW_SK_BLUNT;
    f.damage[0][0]=3;f.damage[0][1]=14;f.damage[1][0]=3;f.damage[1][1]=14;f.damage[2][0]=1;f.damage[2][1]=2;
    f.reach=1;f.speed=1.3f;f.weight=15;f.armor=8.814f;f.shield=1;f.aware=1;
    return f;
}
static aw_fighter_t player(void) {
    aw_fighter_t f;int i;memset(&f,0,sizeof(f));strcpy(f.name,"You");
    for(i=0;i<8;i++)f.attributes[i]=50;
    f.attributes[AW_LUC]=40;
    for(i=0;i<27;i++)f.skills[i]=10;
    f.skills[AW_SK_H2H]=30;
    f.health=f.health_max=60;f.fatigue=f.fatigue_max=200;f.weapon_skill=AW_SK_H2H;f.aware=1;
    f.armor=AW_CombatUnarmoredRating(&s,&f);
    return f;
}
/* A generator whose rolls are all low (hits) or all high (misses). */
static aw_combat_rng_t seeded_for(int low) {
    aw_combat_rng_t r,probe;unsigned long seed;int i,ok;
    for(seed=1;;seed++){
        AW_CombatSeed(&r,seed);probe=r;ok=1;
        for(i=0;i<4 && ok;i++){int v=AW_CombatRoll100(&probe);ok=low?v<5:v>95;}
        if(ok)return r;
    }
}
int main(void) {
    aw_fighter_t m,y;aw_swing_t out;aw_combat_rng_t r,q;int i,seen[100]={0},counts[3]={0};float before;
    settings();m=mevil();y=player();

    /* the generator: same seed, same rolls; range and spread */
    AW_CombatSeed(&r,1234);AW_CombatSeed(&q,1234);
    for(i=0;i<1000;i++){int a=AW_CombatRoll100(&r),b=AW_CombatRoll100(&q);assert(a==b && a>=0 && a<100);seen[a]=1;}
    for(i=0;i<100;i++)assert(seen[i]);
    AW_CombatSeed(&q,1235);assert(AW_CombatRoll100(&r)!=AW_CombatRoll100(&q) || AW_CombatRoll100(&r)!=AW_CombatRoll100(&q));
    AW_CombatSeed(&r,0);assert(r.state);                      /* zero seed remapped */
    for(i=0;i<1000;i++){float v=AW_CombatRoll01(&r);assert(v>=0 && v<=1);}
    assert(sizeof(aw_combat_rng_t)<=8);

    /* fatigue term: 1.25 at full, 0.75 at none, not below at negative */
    assert(near(AW_CombatFatigueTerm(&s,&m),1.25f));
    m.fatigue=104;assert(near(AW_CombatFatigueTerm(&s,&m),1.0f));
    m.fatigue=-20;assert(near(AW_CombatFatigueTerm(&s,&m),.75f));
    m.fatigue_max=0;assert(near(AW_CombatFatigueTerm(&s,&m),1.25f));   /* floor(max) 0: treated as full */
    m=mevil();

    /* hit chance: (32 + 63/5 + 40/10) * 1.25 - (50/5 + 40/10) * 1.25 = 60.75 - 17.5 -> 43 */
    assert(AW_CombatHitChance(&s,&m,&y)==43);
    y.knocked=1;assert(AW_CombatHitChance(&s,&m,&y)==61);y.knocked=0;     /* no evasion while down */
    y.aware=0;assert(AW_CombatHitChance(&s,&m,&y)==61);y.aware=1;
    y.fatigue=-1;assert(AW_CombatHitChance(&s,&m,&y)==61);y.fatigue=200;  /* evasion needs fatigue >= 0 */
    /* the player's punch: (30 + 10 + 4) * 1.25 - (63/5 + 4) * 1.25 = 55 - 20.75 -> 34 */
    assert(AW_CombatHitChance(&s,&y,&m)==34);
    /* HIT-CHANCE-CHECK-62, the effects OpenMW 0.51 getHitChance counts: Fortify Attack 10 less Blind 3 on the attacker:
     * 60.75 + 7 - 17.5 = 50.25 -> 50 */
    m.attack_mod=7;assert(AW_CombatHitChance(&s,&m,&y)==50);m.attack_mod=0;
    /* Sanctuary 20 on the victim is evasion: 60.75 - (17.5 + 20) -> 23; at most 100: 60.75 - 117.5 -> -57; none while down */
    y.sanctuary=20;assert(AW_CombatHitChance(&s,&m,&y)==23);
    y.sanctuary=150;assert(AW_CombatHitChance(&s,&m,&y)==-57);
    y.knocked=1;assert(AW_CombatHitChance(&s,&m,&y)==61);y.knocked=0;y.sanctuary=0;
    /* Chameleon 50 x fCombatInvisoMult 0.2 = 10; Invisibility 1000 x 0.2 capped at 100 */
    assert(AW_CombatUnseen(&s,50,0)==10 && AW_CombatUnseen(&s,50,1000)==110 && AW_CombatUnseen(&s,-5,0)==0);
    y.unseen=AW_CombatUnseen(&s,50,0);
    assert(AW_CombatHitChance(&s,&m,&y)==33);                         /* 60.75 - 27.5 -> 33 */
    y.knocked=1;assert(AW_CombatHitChance(&s,&m,&y)==51);y.knocked=0;  /* down: no evasion, the unseen part stays */
    y.fatigue=-1;assert(AW_CombatHitChance(&s,&m,&y)==61);y.fatigue=200;y.unseen=0;   /* below 0 fatigue: no defence */
    /* the hit contact (OpenMW getHitContact, isInMeleeReach; angles 60 = sine 0.667): in front within reach */
    {float fw[3]={1,0,0},up[3]={.6f,0,.8f},down[3]={.5f,0,-.866f},to[3];
     to[0]=30;to[1]=0;to[2]=0;assert(AW_CombatContact(&s,to,39,33,15,0,32,0,fw));
     assert(AW_CombatContact(&s,to,39,33,15,0,32,0,down));            /* looking down at it: its body is in the cone */
     assert(!AW_CombatContact(&s,to,39,33,40,0,32,0,fw));             /* out of reach */
     assert(!AW_CombatContact(&s,to,39,33,15,40,32,0,fw));            /* feet 40 above: out of reach */
     to[0]=-30;assert(!AW_CombatContact(&s,to,39,33,15,0,32,0,fw));   /* behind */
     to[0]=20;to[1]=25;assert(!AW_CombatContact(&s,to,39,33,15,0,32,0,fw));   /* sine 0.78 to the side */
     to[0]=25;to[1]=15;assert(AW_CombatContact(&s,to,39,33,15,0,32,0,fw));    /* sine 0.51 */
     /* a flyer whose feet are 60 above (the flyer's 64 allowance): struck when looked up at, not when looking level */
     to[0]=20;to[1]=0;to[2]=60;
     assert(!AW_CombatContact(&s,to,39,20,10,60,32,0,up));            /* no allowance: out of reach */
     assert(!AW_CombatContact(&s,to,39,20,10,60,32,64,fw));
     assert(AW_CombatContact(&s,to,39,20,10,60,32,64,up));
     to[0]=0;to[2]=0;assert(AW_CombatContact(&s,to,39,33,0,0,32,0,fw));}   /* right over the feet */

    /* reach in original units */
    assert(near(AW_CombatReach(&s,&m),128) && near(AW_CombatReach(&s,&y),128));
    /* unarmoured: (0.1 x 10) x (0.065 x 10) = 0.65 */
    assert(near(y.armor,.65f));

    /* a weapon hit: chop 3..14 at half swing 8.5, x (0.5 + 62 x 0.1 x 0.1) = 9.52, armour 0.65 -> 8.911 */
    r=seeded_for(1);m.skills[AW_SK_BLUNT]=200;
    before=m.fatigue;
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.outcome==AW_HIT_HEALTH && near(out.raw,9.52f) && near(out.damage,8.911f) && near(y.health,60-8.911f));
    assert(near(before-m.fatigue,2+15*.5f*.25f));             /* fFatigueAttackBase + weight x swing x mult */
    assert(!out.knockdown && !y.knocked);                       /* 50 x 0.5 = 25 > 8.9: no knockdown */
    m=mevil();y=player();

    /* a miss still costs the attacker fatigue; nothing else changes */
    r=seeded_for(0);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,180,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && near(y.fatigue,198) && near(m.health,94) && near(m.fatigue,208));
    /* ACTOR-MECHANICS-USE-STATS-66 (OpenMW 0.51 combat.cpp applyFatigueLoss): the load counts with fFatigueAttackMult
     * (0 in the original masters, so 2 as above; a mod's 3 at a load of 1.5 over capacity: 2 + 4.5, not clamped) */
    m=mevil();y=player();y.encumbrance=1.5f;s.fFatigueAttackMult=3;r=seeded_for(0);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,180,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && near(y.fatigue,200-2-4.5f));
    s.fFatigueAttackMult=0;y.encumbrance=0;
    /* ACTOR-LOAD-NOT-COUNTED-66 (OpenMW 0.53 combat.cpp applyFatigueLoss 532-554): one rule for every attack, the swing
     * that reaches no one and the shot too (aw_combat.c charges them by it): base 2 + load 0.5 x 3 + weight 20 x 0.5 x
     * 0.25 = 6; with no weapon its weight does not count (3.5) */
    assert(AW_CombatAttackFatigue);
    {aw_fighter_t w=player();s.fFatigueAttackMult=3;w.encumbrance=.5f;w.weapon=2;w.weight=20;
     assert(near(AW_CombatAttackFatigue(&s,&w,.5f),6));
     w.weapon=0;assert(near(AW_CombatAttackFatigue(&s,&w,.5f),3.5f));
     s.fFatigueAttackMult=0;assert(near(AW_CombatAttackFatigue(&s,&w,.5f),2) && AW_CombatAttackFatigue(NULL,&w,1)==0);}
    /* ACTOR-RANGED-RATING-MELEE-REACH-74 (aicombataction.cpp getMaxAttackDistance 265-376), fCombatDistance 128: the
     * fists and a weapon of reach 1 at 128; a spear of reach 1.8 at 230.4; a bow or a thrown weapon at fProjectileMaxSpeed
     * (3000) x the round's speed; a drawn spell at 1000 x its effect's speed (a slow one of 0.05 is 50, below 128: 6400);
     * a werewolf's claws at 128 x 1.5 */
    assert(AW_CombatMaxAttackDistance);
    assert(near(AW_CombatMaxAttackDistance(&s,0,0,0,0,0,0,0),128) && near(AW_CombatMaxAttackDistance(&s,2,1,0,0,0,0,0),128));
    assert(near(AW_CombatMaxAttackDistance(&s,7,1.8f,0,0,0,0,0),230.4f));
    assert(near(AW_CombatMaxAttackDistance(&s,10,1,0,0,0,0,0),3000) && near(AW_CombatMaxAttackDistance(&s,10,1,1.5f,0,0,0,0),4500));
    assert(near(AW_CombatMaxAttackDistance(&s,12,1,0,0,0,0,0),3000));
    assert(near(AW_CombatMaxAttackDistance(&s,2,1,0,1,0,0,0),1000) && near(AW_CombatMaxAttackDistance(&s,2,1,0,1,.05f,0,0),6400));
    assert(near(AW_CombatMaxAttackDistance(&s,0,0,0,0,0,1,.5f),192));
    /* COMBAT-FLEE-RULE-PARTIAL-66 (weaponpriority.cpp vanillaRateWeaponAndAmmo 173-209): a bow of chop 10 at Marksman 50
     * with a round of chop 6: (10 + 6) x 0.5 x 5 + the armour 20 x 1 = 60; without a round, or against a swimming enemy,
     * the chop counts 0: 20; a longsword (13, 14, 10) at Long Blade 50: 14 x 0.5 x 2 + 20 = 34, the melee rule's own
     * (AW_CombatAntiFleeRating); no weapon 0 */
    assert(AW_CombatAntiFleeRatingAmmo);
    {aw_combat_ai_t ai;aw_fighter_t b=player();memset(&ai,0,sizeof(ai));ai.fAIMeleeWeaponMult=2;ai.fAIMeleeArmorMult=1;
     b.armor=20;b.armor_magic=0;b.weapon=10;b.weapon_skill=AW_SK_MARKSMAN;b.skills[AW_SK_MARKSMAN]=50;
     memset(b.damage,0,sizeof(b.damage));b.damage[0][0]=1;b.damage[0][1]=10;
     assert(near(AW_CombatAntiFleeRatingAmmo(&ai,&b,6,0,5),60));
     assert(near(AW_CombatAntiFleeRatingAmmo(&ai,&b,-1,0,5),20) && near(AW_CombatAntiFleeRatingAmmo(&ai,&b,6,1,5),20));
     b.weapon=2;b.weapon_skill=AW_SK_LONG;b.skills[AW_SK_LONG]=50;
     b.damage[0][1]=13;b.damage[1][1]=14;b.damage[2][1]=10;
     assert(near(AW_CombatAntiFleeRatingAmmo(&ai,&b,-1,0,5),34) && near(AW_CombatAntiFleeRating(&ai,&b),34));
     b.weapon=0;assert(AW_CombatAntiFleeRatingAmmo(&ai,&b,6,0,5)==0);}
    /* COMBAT-FLEE-RULE-PARTIAL-66 (aicombat.cpp updateFleeing 391-395): a fleeing fighter runs again in sight of its
     * pursuer, always when that one's attack distance is 1000 or more, else within it */
    assert(AW_CombatFleeRunsOn);
    assert(AW_CombatFleeRunsOn(3000,5000,1) && AW_CombatFleeRunsOn(128,100,1) && AW_CombatFleeRunsOn(128,128,1));
    assert(!AW_CombatFleeRunsOn(128,200,1) && !AW_CombatFleeRunsOn(3000,10,0));
    m=mevil();y=player();

    /* the punch: fatigue damage 30 x (0.1 + 0.4 x 0.5) = 9; to health only while down */
    r=seeded_for(1);y.skills[AW_SK_H2H]=200;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,180,1,&r,&out);
    assert(out.outcome==AW_HIT_FATIGUE && near(out.damage,60) && near(m.fatigue,148) && near(m.health,94));
    m.knocked=1;r=seeded_for(1);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,180,1,&r,&out);
    /* 60 x 0.1 = 6, x 1.5 (down) = 9, armour 8.814: 9 x 9/17.814 = 4.547 */
    assert(out.outcome==AW_HIT_HEALTH && near(out.damage,4.547f) && near(m.health,94-4.547f));
    /* ACTOR-MECHANICS-USE-STATS-66 row 4 (OpenMW 0.51 combat.cpp getHandToHandDamage): a paralysed victim takes the punch
     * to health too, without the knockdown's x 1.5: 60 x 0.1 = 6, armour 8.814: 6 x 6/14.814 = 2.430 */
    m=mevil();m.paralyzed=1;r=seeded_for(1);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,180,1,&r,&out);
    assert(out.outcome==AW_HIT_HEALTH && near(out.damage,2.430f) && near(m.health,94-2.430f) && !m.knocked);
    /* no evasion while paralysed (getHitChance) and no block (blockMeleeAttack) */
    m=mevil();y=player();y.paralyzed=1;assert(AW_CombatHitChance(&s,&m,&y)==61);
    y=player();m.paralyzed=1;assert(!AW_CombatCanBlock(&s,&m,0));m.paralyzed=0;assert(AW_CombatCanBlock(&s,&m,0) || !m.shield);
    m=mevil();y=player();

    /* critical strike on an unaware victim: x4 (here then reduced by armour) */
    r=seeded_for(1);y.skills[AW_SK_H2H]=200;m.aware=0;m.shield=0;m.knocked=1;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,1,180,1,&r,&out);
    assert(out.critical && out.outcome==AW_HIT_HEALTH);
    m=mevil();y=player();

    /* blocking: shield, facing (-90..30), not busy; chance clamped 10..50 */
    r=seeded_for(1);y.skills[AW_SK_H2H]=200;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.block_chance==10 && out.outcome==AW_HIT_BLOCKED);  /* a 200-skill attacker: the minimum chance; low rolls still block */
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;
    r=seeded_for(1);y.skills[AW_SK_H2H]=60;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.outcome==AW_HIT_BLOCKED && out.block_chance==50 && near(out.damage,0) && near(m.fatigue,204));
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;
    r=seeded_for(1);y.skills[AW_SK_H2H]=60;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,90,1,&r,&out);      /* from his right side: no block */
    assert(out.blocked_roll<0 && out.outcome==AW_HIT_FATIGUE);
    /* ACTOR-BLOCK-RULES-DIFFER-69: in the middle of his own swing he blocks as standing (OpenMW combat.cpp
     * blockMeleeAttack asks no idle weapon); the code before refused the block of a swinging defender */
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;m.attacking=1;
    r=seeded_for(1);y.skills[AW_SK_H2H]=60;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);       /* swinging: the same block */
    assert(out.outcome==AW_HIT_BLOCKED && out.block_chance==50 && near(m.fatigue,204));
    assert(AW_CombatCanBlock(&s,&m,0));
    m=mevil();y=player();

    /* knockdown: health damage at least agility x 0.5 and a roll at or above the odds */
    {
        aw_fighter_t weak=player();weak.attributes[AW_AGI]=0;      /* odds 50: rolls >= 50 knock down */
        aw_combat_rng_t probe;unsigned long seed;
        m.skills[AW_SK_BLUNT]=200;
        for(seed=1;;seed++){
            AW_CombatSeed(&r,seed);probe=r;
            if(AW_CombatRoll100(&probe)<5 && AW_CombatRoll100(&probe)>=60)break;
        }
        AW_CombatSwing(&s,&m,&weak,AW_ATTACK_CHOP,1,0,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && out.knockdown && weak.knocked==1);
    }
    m=mevil();y=player();
    /* COMBAT-KNOCKDOWN-AFTER-ARMOUR-69 (OpenMW 0.53 files/data-mw/scripts/omw/combat/local.lua onHit 99-123, applyStagger
     * 81-97): the knockdown is weighed on the health damage before armour. The mace's full chop, 14 x 1.12 = 15.68,
     * against agility 20 (x 0.5 = 10) on a heavily armoured victim (armour 100: x 0.25, 3.92 lands): down at a roll of 60
     * (the odds 20 x 0.5 + 50) or more. On the damage after armour (3.92 < 10) it never was. */
    {
        aw_fighter_t tank=player();aw_combat_rng_t probe;unsigned long seed;
        tank.attributes[AW_AGI]=20;tank.armor=100;tank.health=tank.health_max=500;
        m.skills[AW_SK_BLUNT]=200;
        for(seed=1;;seed++){
            AW_CombatSeed(&r,seed);probe=r;
            if(AW_CombatRoll100(&probe)<5 && AW_CombatRoll100(&probe)>=60)break;
        }
        AW_CombatSwing(&s,&m,&tank,AW_ATTACK_CHOP,1,0,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && near(out.damage,3.92f) && near(tank.health,500-3.92f));
        assert(out.knockdown && tank.knocked==1);
        /* the same blow at a roll under the odds stands (the roll is still the knockdown's) */
        tank.knocked=0;tank.health=500;
        for(seed++;;seed++){
            AW_CombatSeed(&r,seed);probe=r;
            if(AW_CombatRoll100(&probe)<5 && AW_CombatRoll100(&probe)<60)break;
        }
        AW_CombatSwing(&s,&m,&tank,AW_ATTACK_CHOP,1,0,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && !out.knockdown && !tank.knocked);
        /* a punch (fatigue damage) never knocks down, however hard */
        tank.knocked=0;y.skills[AW_SK_H2H]=255;r=seeded_for(1);
        AW_CombatSwing(&s,&y,&tank,AW_ATTACK_CHOP,1,180,1,&r,&out);
        assert(out.outcome==AW_HIT_FATIGUE && !out.knockdown && tank.knocked!=1);
    }
    m=mevil();y=player();

    /* death and knockout */
    r=seeded_for(1);m.skills[AW_SK_BLUNT]=200;y.health=1;
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_SLASH,1,0,1,&r,&out);
    assert(y.dead && y.health==0 && !y.knocked);
    r=seeded_for(1);AW_CombatSwing(&s,&m,&y,AW_ATTACK_SLASH,1,0,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && out.roll<0);               /* the dead take no hits */
    m=mevil();y=player();
    r=seeded_for(1);y.skills[AW_SK_H2H]=200;m.fatigue=10;m.shield=0;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,1,180,1,&r,&out);
    assert(m.knocked==2 && m.fatigue<0);
    /* fatigue return: 2.5 + 0.02 x 47 = 3.44 per second; up again above zero */
    before=m.fatigue;
    assert(!AW_CombatRecover(&s,&m,1) || m.fatigue>=0);
    assert(near(m.fatigue-before,3.44f) || m.fatigue>=0);
    for(i=0;i<100 && m.knocked;i++)AW_CombatRecover(&s,&m,1);
    assert(!m.knocked && m.fatigue>=0);
    m.fatigue=m.fatigue_max-1;AW_CombatRecover(&s,&m,10);assert(near(m.fatigue,m.fatigue_max));
    m.dead=1;m.fatigue=0;assert(!AW_CombatRecover(&s,&m,1) && m.fatigue==0);
    m=mevil();

    /* HAND-TO-HAND-NO-HIT-64, the maintainer's fight of 2026-11-30 (v0.0.70-dev7, Ulummusa, fists after dbg stat max):
     * Terenu Uveran as Morrowind.esm has her (level 6, Agility 64, Endurance 33, Luck 40, Unarmored 20, clothes only,
     * health 61, fatigue 180) against Hand-to-hand 100, Agility and Luck 100. Every number of his console is the
     * original's rule as OpenMW 0.51 plays it (read, not copied): combat.cpp getHandToHandDamage 478-514 (skill x (0.1
     * + 0.4 x swing), fatigue unless the victim is down, then x fHandtoHandHealthPer 0.1), npc.cpp hit 659-660 (x
     * fCombatKODamageMult 1.5 on a victim down), data-mw combat/local.lua applyArmor 20-25 with common.lua
     * adjustDamageForArmor 167-171 (x max(d / (d + armour), 0.25), at least 1), actors.cpp calculateRestoration
     * 939-962 (2.5 + 0.02 x Endurance a second) and character.cpp refreshHitRecoilAnims 387-434 (out while fatigue is
     * below 0). A guard: a change that moves any of these numbers fails here. */
    {
        static const unsigned char ta[8]={49,46,34,64,60,33,60,40};
        static const unsigned char tk[27]={20,6,6,6,6,10,6,6,10,6,16,6,20,20,10,6,6,20,13,42,42,48,52,18,15,42,13};
        aw_fighter_t t,p=player();int seconds;
        memset(&t,0,sizeof(t));strcpy(t.id,"terenu uveran");strcpy(t.name,"Terenu Uveran");t.level=6;
        memcpy(t.attributes,ta,8);memcpy(t.skills,tk,27);
        t.health=t.health_max=61;t.fatigue=t.fatigue_max=180;t.weapon_skill=AW_SK_H2H;t.aware=1;
        t.armor=AW_CombatUnarmoredRating(&s,&t);
        assert(near(t.armor,2.6f));                                        /* (0.1 x 20) x (0.065 x 20) */
        for(i=0;i<8;i++)p.attributes[i]=100;
        p.skills[AW_SK_H2H]=100;p.fatigue=p.fatigue_max=400;
        t.fatigue=90;assert(AW_CombatHitChance(&s,&p,&t)==146);t.fatigue=180;   /* 130 x 1.25 - 16.8 x 1.0, she stands */
        /* standing: a tap (swing 7.25 %) takes 100 x (0.1 + 0.4 x 0.0725) = 12.9 fatigue and no health */
        r=seeded_for(1);AW_CombatSwing(&s,&p,&t,AW_ATTACK_CHOP,.0725f,180,1,&r,&out);
        assert(out.outcome==AW_HIT_FATIGUE && near(out.damage,12.9f) && near(t.fatigue,180-12.9f) && t.health==61);
        /* a full swing at about 0 fatigue: 50 fatigue, she is out (fatigue below 0), still no health */
        t.fatigue=5;r=seeded_for(1);AW_CombatSwing(&s,&p,&t,AW_ATTACK_CHOP,1,180,1,&r,&out);
        assert(out.outcome==AW_HIT_FATIGUE && near(out.damage,50) && near(t.fatigue,-45) && t.knocked==2 && t.health==61);
        p.fatigue=p.fatigue_max;assert(AW_CombatHitChance(&s,&p,&t)==163);   /* out: no defence (his 162: fatigue not full) */
        /* out, a tap (11 %): 100 x 0.144 x 0.1 x 1.5 = 2.16, armour 2.6: x 0.454 = 0.98, the 1-point minimum */
        r=seeded_for(1);AW_CombatSwing(&s,&p,&t,AW_ATTACK_CHOP,.11f,180,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && near(out.damage,1) && near(t.health,60) && !out.knockdown);
        /* out, a full swing: 50 x 0.1 x 1.5 = 7.5, armour: 7.5 x 7.5 / 10.1 = 5.569 (his console: 5.5, cut, not rounded) */
        r=seeded_for(1);AW_CombatSwing(&s,&p,&t,AW_ATTACK_CHOP,1,180,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && near(out.damage,5.569f) && near(t.health,60-5.569f));
        assert(!out.knockdown && t.knocked==2);              /* Agility 64 x 0.5 = 32 over 7.5: no knockdown of its own */
        /* swing 77 %: 100 x 0.408 x 0.15 = 6.12, armour: 6.12 x 6.12 / 8.72 = 4.295 (his console: 4.2) */
        r=seeded_for(1);AW_CombatSwing(&s,&p,&t,AW_ATTACK_CHOP,.77f,180,1,&r,&out);
        assert(out.outcome==AW_HIT_HEALTH && near(out.damage,4.295f));
        /* her fatigue returns 2.5 + 0.02 x 33 = 3.16 a second: from -45 she is out for 14.2 s, up in the 15th second */
        for(seconds=0;seconds<60 && t.knocked==2;seconds++){
            float was=t.fatigue;int up=AW_CombatRecover(&s,&t,1);
            assert(near(t.fatigue-was,3.16f) && up==(t.fatigue>=0));
        }
        assert(seconds==15 && !t.knocked && t.fatigue>=0 && t.fatigue<3.16f);
    }
    m=mevil();y=player();

    /* the attack pick weighs average damage: slash 8, chop 8, thrust 1 */
    AW_CombatSeed(&r,99);
    for(i=0;i<1700;i++)counts[AW_CombatBestAttack(&m,&r)]++;
    assert(counts[AW_ATTACK_THRUST]>20 && counts[AW_ATTACK_THRUST]<220);
    assert(counts[AW_ATTACK_CHOP]>600 && counts[AW_ATTACK_SLASH]>600);

    /* --- weapon and shield rules (see docs/COMBAT.md) --- */
    /* fists and two-handed weapons cannot block (OpenMW: hand to hand counts as two-handed) */
    m=mevil();
    assert(AW_CombatCanBlock(&s,&m,0) && !AW_CombatCanBlock(&s,&m,-91) && !AW_CombatCanBlock(&s,&m,31));
    m.weapon=0;assert(!AW_CombatCanBlock(&s,&m,0));                     /* fists */
    m.weapon=3;assert(!AW_CombatCanBlock(&s,&m,0));                     /* long blade two-handed */
    m.weapon=9;assert(!AW_CombatCanBlock(&s,&m,0));                     /* two-handed axe */
    m.weapon=8;assert(AW_CombatCanBlock(&s,&m,0));                      /* one-handed axe */
    m.weapon=4;m.staggered=1;assert(!AW_CombatCanBlock(&s,&m,0));       /* hit recovery */
    m=mevil();
    {   /* RESIST-NORMAL-WEAPONS-61: OpenMW 0.51 combat.cpp resistNormalWeapon / isNormalWeapon */
        int no;aw_fighter_t at=mevil(),gh=mevil();aw_swing_t o;aw_combat_rng_t rr;float full;
        assert(AW_CombatIsNormalWeapon(0,0) && !AW_CombatIsNormalWeapon(AW_WEAPON_SILVER,0) &&
               !AW_CombatIsNormalWeapon(AW_WEAPON_MAGICAL,0) && !AW_CombatIsNormalWeapon(0,1));
        assert(AW_CombatNormalWeaponFactor(1,0,&no)==1 && !no);
        assert(AW_CombatNormalWeaponFactor(1,.5f,&no)==.5f && !no);
        assert(AW_CombatNormalWeaponFactor(1,1,&no)==0 && no);
        assert(AW_CombatNormalWeaponFactor(1,2.5f,&no)==0 && no);          /* min(1, ...) */
        assert(AW_CombatNormalWeaponFactor(1,-.25f,&no)==1.25f && !no);    /* a weakness: stronger */
        assert(AW_CombatNormalWeaponFactor(0,1,&no)==1 && !no);            /* silver, magical, enchanted: untouched */
        /* a swing with dice off: the full blow, then the same blow on a ghost that resists fully and half */
        aw_combat_dice=0;
        at.weapon=2;at.damage[0][0]=at.damage[0][1]=20;at.weapon_health=at.weapon_health_max=100;at.weapon_normal=1;
        gh.armor=0;gh.health=gh.health_max=1000;gh.aware=1;gh.resist_normal=0;
        AW_CombatSeed(&rr,7);AW_CombatSwing(&s,&at,&gh,0,1,0,0,&rr,&o);full=o.damage;assert(full>0 && !o.no_effect);
        gh.health=1000;gh.knocked=0;gh.resist_normal=100;at.weapon_health=100;          /* percent */
        AW_CombatSwing(&s,&at,&gh,0,1,0,0,&rr,&o);assert(o.damage==0 && o.no_effect && gh.health==1000);
        gh.resist_normal=50;gh.knocked=0;at.weapon_health=100;
        AW_CombatSwing(&s,&at,&gh,0,1,0,0,&rr,&o);assert(!o.no_effect && o.damage>0 && o.damage<full);
        at.weapon_normal=0;gh.resist_normal=100;gh.health=1000;gh.knocked=0;at.weapon_health=100;     /* a silver blade */
        AW_CombatSwing(&s,&at,&gh,0,1,0,0,&rr,&o);assert(!o.no_effect && o.damage==full);
        at.weapon=0;at.weapon_normal=0;gh.knocked=0;                                   /* fists: never resisted */
        AW_CombatSwing(&s,&at,&gh,0,1,0,0,&rr,&o);assert(!o.no_effect);
        aw_combat_dice=1;
    }
    {   /* GODMODE-COMBAT-DAMAGE-61: a god-mode player keeps health, fatigue and standing; its own swings are free */
        aw_fighter_t at=mevil(),pl=mevil(),before;aw_swing_t o;aw_combat_rng_t rr;
        aw_combat_dice=0;
        at.weapon=2;at.damage[0][0]=at.damage[0][1]=200;at.weapon_health=at.weapon_health_max=100;
        pl.armor=0;pl.health=pl.health_max=50;pl.aware=1;before=pl;
        AW_CombatSeed(&rr,3);AW_CombatSwing(&s,&at,&pl,0,1,0,0,&rr,&o);
        assert(o.damage>0 && pl.health<50);                                    /* the blow as resolved */
        AW_CombatGodVictim(&pl,&before,&o);
        assert(pl.health==50 && pl.fatigue==before.fatigue && !pl.knocked && !pl.dead && o.damage==0 && !o.knockdown);
        before=at;AW_CombatSwing(&s,&at,&pl,0,1,0,0,&rr,&o);
        assert(at.fatigue<before.fatigue && at.weapon_health<before.weapon_health);
        AW_CombatGodAttacker(&at,&before,&o);
        assert(at.fatigue==before.fatigue && at.weapon_health==before.weapon_health && at.weapon==2 && o.weapon_wear==0);
        aw_combat_dice=1;
    }
    {   /* GODMODE-LAVA-DEATH-62: world damage (lava, falls, drowning) is held back in god mode and counted; a script's
         * or a spell's loss of health never takes a god-mode player below what he had, a heal still lands */
        float held=0;
        assert(!AW_CombatGodWorldDamage(0,20,&held) && held==0);
        assert(AW_CombatGodWorldDamage(1,20,&held) && held==20);
        assert(AW_CombatGodWorldDamage(1,3.5f,&held) && held==23.5f);
        assert(!AW_CombatGodWorldDamage(1,0,&held) && held==23.5f);
        assert(AW_CombatGodWorldDamage(1,1,NULL));
        assert(AW_CombatGodHealth(0,50,0,100)==0);              /* SetHealth 0 without god mode: dead */
        assert(AW_CombatGodHealth(1,50,0,100)==50);             /* with it: kept */
        assert(AW_CombatGodHealth(1,50,-30,100)==50);
        assert(AW_CombatGodHealth(1,50,80,100)==80);            /* a heal lands */
        assert(AW_CombatGodHealth(1,50,40,40)==40);             /* the maximum drained to 40: capped there */
        assert(AW_CombatGodHealth(1,50,0,0.5f)==1);             /* never below 1 */
        /* v0.0.63-dev3: health 100 over an unchanged maximum 40 (the caller passes 0: the maximum did not fall);
         * ModCurrentHealth -50 and -20 are held back */
        assert(AW_CombatGodHealth(1,100,50,0)==100);
        assert(AW_CombatGodHealth(1,99,79,0)==99);
        assert(AW_CombatGodHealth(0,100,50,0)==50);
    }
    /* bow 10 and crossbow 11 are two-handed (weapontype.cpp), thrown 12 is not */
    for(i=1;i<=12;i++)assert(AW_TWO_HANDED(i)==(i==3 || i==5 || i==6 || i==7 || i==9 || i==10 || i==11));
    /* the player's attack type by movement (forward/back beats sideways by 0.2) and best attack */
    assert(AW_CombatMovementAttack(1,0)==AW_ATTACK_THRUST && AW_CombatMovementAttack(-1,0)==AW_ATTACK_THRUST);
    assert(AW_CombatMovementAttack(0,1)==AW_ATTACK_SLASH && AW_CombatMovementAttack(0,-.5f)==AW_ATTACK_SLASH);
    assert(AW_CombatMovementAttack(0,0)==AW_ATTACK_CHOP && AW_CombatMovementAttack(1,1)==AW_ATTACK_CHOP);
    assert(AW_CombatMovementAttack(.5f,.35f)==AW_ATTACK_CHOP && AW_CombatMovementAttack(.6f,.35f)==AW_ATTACK_THRUST);
    /* best attack: steel longsword chop 2-14 (16), slash 1-20 (21), thrust 4-18 (22) -> thrust */
    {aw_fighter_t w=mevil();w.weapon=2;w.damage[0][0]=2;w.damage[0][1]=14;w.damage[1][0]=1;w.damage[1][1]=20;w.damage[2][0]=4;w.damage[2][1]=18;
     assert(AW_CombatBestAttackPlayer(&w)==AW_ATTACK_THRUST);
     w.damage[2][1]=10;assert(AW_CombatBestAttackPlayer(&w)==AW_ATTACK_SLASH);
     w.damage[0][1]=30;assert(AW_CombatBestAttackPlayer(&w)==AW_ATTACK_CHOP);
     w.damage[0][0]=w.damage[1][0]=w.damage[2][0]=1;w.damage[0][1]=w.damage[1][1]=w.damage[2][1]=9;
     assert(AW_CombatBestAttackPlayer(&w)==AW_ATTACK_SLASH);              /* all equal */
     w.weapon=0;assert(AW_CombatBestAttackPlayer(&w)==AW_ATTACK_CHOP);}   /* no best attack for fists */
    /* condition: damage x condition ratio; wear max(1, 0.1 x damage) per hit; a miss in reach wears 1 */
    m=mevil();y=player();m.skills[AW_SK_BLUNT]=200;m.weapon_health=900;m.weapon_health_max=1800;
    r=seeded_for(1);
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(near(out.raw,9.52f*.5f) && near(out.weapon_wear,1) && near(m.weapon_health,899));
    m.weapon_health=m.weapon_health_max=1800;m.damage[0][1]=200;r=seeded_for(1);y=player();
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_CHOP,1,0,1,&r,&out);              /* 200 x 1.12 = 224 -> wear 22 */
    assert(near(out.weapon_wear,22) && near(m.weapon_health,1778));
    m=mevil();y=player();m.weapon_health=m.weapon_health_max=1800;r=seeded_for(0);
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_CHOP,1,0,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && near(m.weapon_health,1799));
    m.weapon_health=1;m.skills[AW_SK_BLUNT]=200;r=seeded_for(1);y=player();
    AW_CombatSwing(&s,&m,&y,AW_ATTACK_CHOP,1,0,1,&r,&out);
    assert(out.weapon_broke && !m.weapon && m.weapon_skill==AW_SK_H2H);     /* broken: unequipped, fists */
    /* shield wear on a block: loses the blocked damage; at 0 it is gone */
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;m.shield_health=m.shield_health_max=5;
    y.weapon=2;y.weapon_skill=AW_SK_LONG;y.skills[AW_SK_LONG]=60;y.damage[0][0]=20;y.damage[0][1]=20;y.weight=20;
    r=seeded_for(1);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,1,0,1,&r,&out);
    assert(out.outcome==AW_HIT_BLOCKED && out.shield_broke && !m.shield && near(m.shield_health,0));
    assert(near(m.fatigue,208-4-20*1*1));                                 /* fFatigueBlockBase + weight x swing x mult */
    /* ACTOR-MECHANICS-USE-STATS-66 (blockMeleeAttack): the blocker's load x fFatigueBlockMult, the load at most 1 */
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;m.encumbrance=1.5f;s.fFatigueBlockMult=2;
    y.weapon=2;y.weapon_skill=AW_SK_LONG;y.skills[AW_SK_LONG]=60;y.damage[0][0]=20;y.damage[0][1]=20;y.weight=20;
    r=seeded_for(1);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,1,0,1,&r,&out);
    assert(out.outcome==AW_HIT_BLOCKED && near(m.fatigue,208-4-2-20));
    s.fFatigueBlockMult=0;
    /* a miss is classified for the AmiWind style: block-like with a usable shield, else dodge */
    m=mevil();y=player();r=seeded_for(0);
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && out.miss_style==2);
    m.shield=0;r=seeded_for(0);AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.outcome==AW_HIT_MISS && out.miss_style==1);
    /* dice off (AmiWind extension): every swing in reach hits, no block, knockdown by threshold only */
    aw_combat_dice=0;
    m=mevil();y=player();m.skills[AW_SK_BLOCK]=100;r=seeded_for(0);       /* rolls that would all miss */
    y.skills[AW_SK_H2H]=1;y.attributes[AW_AGI]=0;
    AW_CombatSwing(&s,&y,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&out);
    assert(out.outcome==AW_HIT_FATIGUE && out.roll==-2 && out.blocked_roll<0);
    {aw_fighter_t weak=player();weak.attributes[AW_AGI]=10;m=mevil();m.skills[AW_SK_BLUNT]=5;r=seeded_for(0);
     AW_CombatSwing(&s,&m,&weak,AW_ATTACK_CHOP,1,0,1,&r,&out);           /* 14 x 1.12 = 15.7 vs 10 x 0.5: down */
     assert(out.outcome==AW_HIT_HEALTH && out.knockdown && weak.knocked==1);}
    aw_combat_dice=1;
    m=mevil();y=player();

    /* aggro and flee (the combat playground): the original settings iFightDistanceBase 20, fFightDistanceMultiplier
     * 0.005, fFightDispMult 0.2, fAIFleeHealthMult 7, fAIFleeFleeMult 0.3, fAIMeleeWeaponMult 2, fAIMeleeArmorMult 1 */
    {
        static const float values[AW_COMBAT_AI_COUNT]={20,.005f,.2f,7,.3f,2,1};
        aw_combat_ai_t a;memset(&a,0,sizeof(a));
        assert(sizeof(a)==AW_COMBAT_AI_COUNT*sizeof(float));
        for(i=0;i<AW_COMBAT_AI_COUNT;i++)assert(AW_CombatAiSet(&a,AW_CombatAiName(i),values[i]));
        assert(!AW_CombatAiSet(&a,"fNoSuchSetting",1) && !AW_CombatAiName(AW_COMBAT_AI_COUNT));
        assert(AW_CombatAiSet(&a,"IFIGHTDISTANCEBASE",20) && a.fAIMeleeArmorMult==1);
        /* Fight + (int)(20 - 0.005 x distance + (50 - disposition) x 0.2); hostile at 100 */
        assert(AW_CombatFightRating(&a,90,50,600)==107);
        assert(AW_CombatFightRating(&a,90,50,2000)==100);
        assert(AW_CombatFightRating(&a,90,50,4000)==90);
        assert(AW_CombatFightRating(&a,90,30,4000)==94);           /* a low disposition raises it */
        assert(AW_CombatFightRating(&a,90,70,2000)==96);           /* a high one lowers it */
        assert(AW_CombatFightRating(&a,30,50,0)==50);              /* a townsperson never attacks on sight */
        /* flee: Mevil (steel mace, Blunt 32, armour 8.814) rates his weapon 14 x 0.32 x 2 + 8.814 = 17.77 */
        m=mevil();
        assert(near(AW_CombatAntiFleeRating(&a,&m),17.774f));
        /* MAGIC-SHIELD-NOT-IN-FLEE-RATING-72 (weaponpriority.cpp 207 reads getArmorRating, which adds the Shield: npc.cpp
         * 1068): under a Shield 10 his armour counts 18.814: 8.96 + 18.814 = 27.774; a value under 0 counts nothing.
         * Fails on the code before: 17.774 with the Shield. */
        m.armor_magic=10;assert(near(AW_CombatAntiFleeRating(&a,&m),27.774f));
        m.armor_magic=-5;assert(near(AW_CombatAntiFleeRating(&a,&m),17.774f));
        m.weapon=0;m.armor_magic=10;assert(AW_CombatAntiFleeRating(&a,&m)==0);   /* hand to hand still rates 0 */
        m=mevil();
        printf("shield in the flee rating ok: Mevil's weapon rates %.3f",(double)AW_CombatAntiFleeRating(&a,&m));
        m.armor_magic=10;printf(", %.3f under a Shield 10\n",(double)AW_CombatAntiFleeRating(&a,&m));
        /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69 (OpenMW 0.53 combat.cpp applyElementalShields 352-413): Mevil strikes
         * a bearer of a shield of 20; his save Destruction 16 + Willpower 36 / 5 + Luck 40 / 10 = 27.2, x 1.25 at full
         * fatigue = 34; fElementalShieldMult 0.1. Roll 10: 24 saved, 0.1 x 20 x 0.76 = 1.52; roll 50: none saved, 2; a
         * resistance of 50: 1; of 100: 0; a weakness of 50: 3; half his fatigue: 17 - 10 = 7, 1.86; no fatigue maximum
         * counts as full; fatigue under 0 saves nothing; no shield, nothing. Fails on the code before: no such rule. */
        if(!AW_CombatElementalShield){printf("FAIL: no elemental shield return\n");return 1;}
        m=mevil();
        assert(near(AW_CombatElementalShield(&m,20,0,.1f,10),1.52f) && near(AW_CombatElementalShield(&m,20,0,.1f,50),2));
        assert(near(AW_CombatElementalShield(&m,20,50,.1f,50),1) && near(AW_CombatElementalShield(&m,20,100,.1f,0),0));
        assert(near(AW_CombatElementalShield(&m,20,-50,.1f,50),3) && AW_CombatElementalShield(&m,0,0,.1f,0)==0);
        m.fatigue=m.fatigue_max/2;assert(near(AW_CombatElementalShield(&m,20,0,.1f,10),1.86f));
        m.fatigue_max=.5f;m.fatigue=0;assert(near(AW_CombatElementalShield(&m,20,0,.1f,10),1.52f));
        m.fatigue_max=208;m.fatigue=-5;assert(near(AW_CombatElementalShield(&m,20,0,.1f,0),2));
        m=mevil();
        printf("elemental shields return ok: a shield of 20 returns %.2f on Mevil at a roll of 10, %.2f at 50\n",
               (double)AW_CombatElementalShield(&m,20,0,.1f,10),(double)AW_CombatElementalShield(&m,20,0,.1f,50));
        m=mevil();
        m.flee=30;m.health=18.8f;                                  /* 20 % health: 0.8 x 7 + 9 + 18 at 400 = 32.6 */
        assert(near(AW_CombatFleeRating(&a,&m,400),32.6f) && !AW_CombatFleeDecision(&a,&m,400));
        m.flee=0;m.health=m.health_max;
        assert(AW_CombatFleeRating(&a,&m,400)==0);                 /* no distance term on a zero rating */
        m.flee=100;assert(AW_CombatFleeRating(&a,&m,400)==100 && AW_CombatFleeDecision(&a,&m,400));
        m.weapon=0;m.armor=0;m.flee=30;m.health=1;                 /* hand to hand rates 0, a low rating counts as 0 */
        assert(AW_CombatAntiFleeRating(&a,&m)==0 && !AW_CombatFleeDecision(&a,&m,400));
        /* ACTOR-MECHANICS-USE-STATS-66 row 16 (vanillaRateFlee): an NPC below iWereWolfLevelToAttack 20 facing a werewolf
         * rates iWereWolfFleeMod 100, + the distance term 18 at 400 = 118, over Mevil's weapon 17.77: he runs */
        m=mevil();m.level=5;m.flee=30;
        assert(AW_CombatWerewolfFleeMod(&m,1,20,100)==100);
        assert(AW_CombatWerewolfFleeMod(&m,0,20,100)<0 && AW_CombatWerewolfFleeMod(&m,1,0,100)<0);   /* no werewolf; no setting */
        m.level=20;assert(AW_CombatWerewolfFleeMod(&m,1,20,100)<0);m.level=5;                     /* at the level: fights */
        m.creature=1;assert(AW_CombatWerewolfFleeMod(&m,1,20,100)<0);m.creature=0;                /* a creature: fights */
        assert(near(AW_CombatFleeRatingVs(&a,&m,400,100),118) && near(AW_CombatFleeRatingVs(&a,&m,400,-1),9+18));
        assert(AW_CombatFleeDecisionVs(&a,&m,400,100,AW_CombatAntiFleeRating(&a,&m)));
        assert(!AW_CombatFleeDecisionVs(&a,&m,400,-1,AW_CombatAntiFleeRating(&a,&m)));
        /* WEREWOLF-FORM-NO-REACTION-71 (combat.cpp isAggressive 632-646): a townsperson (Fight 30), who never attacks on
         * sight (50 at distance 0), attacks a werewolf: + iWerewolfFightMod 100 = 150; 140 at 2,000 units; even one who
         * likes the player (disposition 100) at the edge of the actors' range (7,168) rates 105. A creature gains
         * nothing; the player known as a werewolf (PCKnownWerewolf) counts in his own form too. Fails on the code before:
         * no rating ever added the setting, so nobody attacked a werewolf on sight and nobody was there to flee. */
        assert(AW_CombatWerewolfFightMod(1,1,0,100)==100 && AW_CombatWerewolfFightMod(1,0,1,100)==100);
        assert(AW_CombatWerewolfFightMod(0,1,1,100)==0 && AW_CombatWerewolfFightMod(1,0,0,100)==0);
        assert(AW_CombatFightRating(&a,30,50,0)+AW_CombatWerewolfFightMod(1,1,0,100)==150);
        assert(AW_CombatFightRating(&a,30,50,2000)+AW_CombatWerewolfFightMod(1,1,0,(int)AW_WERE_FIGHT_MOD_DEFAULT)==140);
        assert(AW_CombatFightRating(&a,30,100,7168)+AW_CombatWerewolfFightMod(1,0,1,100)==105);
        assert(AW_CombatFightRating(&a,30,100,7168)+AW_CombatWerewolfFightMod(0,1,1,100)<100);   /* a creature: no */
        /* a spell as the best action (prepareNextAction, vanillaRateSpell): chance 60 x 5 with a Target effect, 0 against
         * a swimmer, x 3 without one; the decision uses it in place of the weapon's */
        assert(near(AW_CombatSpellAntiFlee(60,1<<2,3,5,0),300) && near(AW_CombatSpellAntiFlee(60,(1<<2)|1,3,5,1),0) &&
               near(AW_CombatSpellAntiFlee(60,1,3,5,0),180));
        assert(!AW_CombatFleeDecisionVs(&a,&m,400,100,AW_CombatSpellAntiFlee(60,1<<2,3,5,0)));   /* 118 < 300: casts */
        m=mevil();
        /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72, the Fight and Flee effects (OpenMW 0.53 spelleffects.cpp modifyAiSetting 56-66, applyActorMagicEffect
         * 578-615; combat.cpp getFightTerm, isAggressionCapable; stat.cpp getModified; read, not copied). Fails on the code
         * before: no rule read the effects 49-56 or 101, so a Frenzy, Calm, Demoralize, Rally or Turn Undead changed nothing.
         * Only the actor's own kind counts: Frenzy Humanoid 50 on a person is Fight +50, on a creature nothing; Frenzy
         * Creature the other way round. A townsperson (Fight 30, rating 50 at distance 0) frenzied by 50 rates 100 and
         * attacks on sight; by 49, 99, and does not (the line is 100, equal attacks). Calm Humanoid 20 is Fight -20 and the
         * calm flag; Calm 0 is no calm. Demoralize Humanoid 70 takes Mevil's Flee 30 to 100: he rates 100 and flees over his
         * weapon's 17.77; by 69 his Flee 99 rates 0.3 x 99 + 18 = 47.7, counted as 0: he fights. Rally Humanoid 30 takes
         * Flee 30 to 0. Turn Undead 40 is Flee +40 on an undead creature only (not a person, not another creature).
         * Magnitudes count as whole numbers toward 0 (7.6 counts 7 either way); the actor reads base + change at least 0, a
         * script's GetFight uncapped. */
        {
            float fx[AW_AI_FX_COUNT];int mod[2],k,f;
            memset(fx,0,sizeof(fx));
            assert(AW_CombatAiEffects(fx,1,0,mod)==0 && mod[0]==0 && mod[1]==0);           /* none */
            fx[AW_AI_FX_FRENZY_HUMANOID]=50;
            assert(AW_CombatAiEffects(fx,1,0,mod)==AW_AI_FX_ANY && mod[0]==50 && mod[1]==0);
            assert(AW_CombatAiEffects(fx,0,0,mod)==0 && mod[0]==0);                         /* a creature: not its kind */
            assert(AW_CombatFightRating(&a,AW_CombatAiSetting(30,50,1),50,0)==100);          /* attacks on sight */
            fx[AW_AI_FX_FRENZY_HUMANOID]=49;AW_CombatAiEffects(fx,1,0,mod);
            assert(AW_CombatFightRating(&a,AW_CombatAiSetting(30,mod[0],1),50,0)==99);       /* just under: does not */
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_FRENZY_CREATURE]=50;
            assert(AW_CombatAiEffects(fx,1,0,mod)==0 && AW_CombatAiEffects(fx,0,0,mod)==AW_AI_FX_ANY && mod[0]==50);
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_CALM_HUMANOID]=20;
            assert(AW_CombatAiEffects(fx,1,0,mod)==(AW_AI_FX_ANY|AW_AI_FX_CALM) && mod[0]==-20 && mod[1]==0);
            assert(AW_CombatAiEffects(fx,0,0,mod)==0);                                       /* a creature: no calm */
            fx[AW_AI_FX_CALM_HUMANOID]=0;fx[AW_AI_FX_CALM_CREATURE]=20;
            assert(AW_CombatAiEffects(fx,0,0,mod)==(AW_AI_FX_ANY|AW_AI_FX_CALM) && mod[0]==-20);
            assert(AW_CombatAiEffects(fx,1,0,mod)==0);
            f=AW_CombatAiSetting(10,-20,1);assert(f==0 && AW_CombatAiSetting(10,-20,0)==-10);   /* the actor; a script */
            /* Flee: Demoralize 70 then 69 on Mevil (Flee 30, whole health) at 400 units */
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_DEMORALIZE_HUMANOID]=70;
            assert(AW_CombatAiEffects(fx,1,0,mod)==AW_AI_FX_ANY && mod[1]==70 && mod[0]==0);
            m=mevil();m.flee=30;assert(!AW_CombatFleeDecision(&a,&m,400));
            m.flee=(unsigned char)AW_CombatAiSetting(30,mod[1],1);
            assert(m.flee==100 && AW_CombatFleeRating(&a,&m,400)==100 && AW_CombatFleeDecision(&a,&m,400));
            fx[AW_AI_FX_DEMORALIZE_HUMANOID]=69;AW_CombatAiEffects(fx,1,0,mod);
            m.flee=(unsigned char)AW_CombatAiSetting(30,mod[1],1);
            assert(m.flee==99 && near(AW_CombatFleeRating(&a,&m,400),.3f*99+18) && !AW_CombatFleeDecision(&a,&m,400));
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_RALLY_HUMANOID]=30;
            assert(AW_CombatAiEffects(fx,1,0,mod)==AW_AI_FX_ANY && mod[1]==-30 && AW_CombatAiSetting(30,mod[1],1)==0);
            fx[AW_AI_FX_DEMORALIZE_HUMANOID]=50;AW_CombatAiEffects(fx,1,0,mod);assert(mod[1]==20);   /* both: summed */
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_TURN_UNDEAD]=40;
            assert(AW_CombatAiEffects(fx,0,1,mod)==AW_AI_FX_ANY && mod[1]==40);              /* an undead creature */
            assert(AW_CombatAiEffects(fx,0,0,mod)==0 && mod[1]==0);                         /* another creature */
            assert(AW_CombatAiEffects(fx,1,1,mod)==0 && mod[1]==0);                         /* a person */
            memset(fx,0,sizeof(fx));fx[AW_AI_FX_FRENZY_HUMANOID]=7.6f;fx[AW_AI_FX_CALM_HUMANOID]=.6f;
            k=AW_CombatAiEffects(fx,1,0,mod);
            assert(k==(AW_AI_FX_ANY|AW_AI_FX_CALM) && mod[0]==7);                            /* 7 - 0: a calm all the same */
            printf("fight and flee effects ok: Fight 30 + Frenzy 50 rates %d, + 49 rates %d; Flee 30 + Demoralize 70 = %d "
                   "(flees), + 69 = 99 (rating %.1f, fights); Rally 30 = 0; Turn Undead on undead only\n",
                   AW_CombatFightRating(&a,80,50,0),AW_CombatFightRating(&a,79,50,0),AW_CombatAiSetting(30,70,1),
                   (double)(.3f*99+18));
            m=mevil();
        }
    }

    {   /* the swing's sounds (OpenMW 0.51 character.cpp playSwishSound, combat.cpp blockMeleeAttack and
         * getHandToHandDamage, local.lua pickRandomArmor, applyArmor and onHit) */
        aw_swing_t o;aw_fighter_t v=mevil();int list[4],n;
        static const int bands[][2]={{0,0},{29,0},{30,1},{39,1},{40,2},{50,3},{60,4},{70,5},{80,6},{84,6},{85,7},{89,7},{90,8},{99,8}};
        for(n=0;n<(int)(sizeof(bands)/sizeof(bands[0]));n++)assert(AW_CombatArmorHitSlot(bands[n][0])==bands[n][1]);
        v.hit_classes=1u|(3u<<2)|(2u<<16);                         /* light cuirass, heavy helmet, medium shield; rest empty */
        n=AW_CombatSwingSounds(NULL,NULL,1,0,list);assert(n==1 && list[0]==AW_SND_SWISH);   /* reached nobody */
        memset(&o,0,sizeof(o));o.outcome=AW_HIT_MISS;
        n=AW_CombatSwingSounds(&o,&v,1,0,list);assert(n==2 && list[0]==AW_SND_SWISH && list[1]==AW_SND_MISS);
        n=AW_CombatSwingSounds(&o,&v,0,0,list);assert(n==1);       /* an NPC's miss: the swing only */
        o.outcome=AW_HIT_BLOCKED;v.shield_class=1;
        n=AW_CombatSwingSounds(&o,&v,0,0,list);assert(n==2 && list[1]==AW_SND_MEDIUM);
        o.outcome=AW_HIT_FATIGUE;
        n=AW_CombatSwingSounds(&o,&v,1,0,list);assert(n==2 && list[1]==AW_SND_PUNCH);
        n=AW_CombatSwingSounds(&o,&v,1,128,list);assert(n==2 && list[1]==AW_SND_PUNCH2);
        o.outcome=AW_HIT_HEALTH;
        n=AW_CombatSwingSounds(&o,&v,1,10,list);                   /* roll 10: the cuirass, light */
        assert(n==3 && list[1]==AW_SND_LIGHT && list[2]==AW_SND_HEALTH);
        n=AW_CombatSwingSounds(&o,&v,1,35,list);assert(n==3 && list[1]==AW_SND_HEAVY);   /* the helmet */
        n=AW_CombatSwingSounds(&o,&v,1,55,list);assert(n==2 && list[1]==AW_SND_HEALTH);  /* bare boots: no armour sound */
        o.critical=1;n=AW_CombatSwingSounds(&o,&v,1,95,list);
        assert(n==4 && list[1]==AW_SND_MEDIUM && list[2]==AW_SND_HEALTH && list[3]==AW_SND_CRITICAL);
    }

    {   /* creatures (COMBAT-DAEDROTH-NO-HIT-51; OpenMW mwclass/creature.cpp hit, getSkill, getArmorRating) */
        aw_actor_base_t b;aw_fighter_t c,m=mevil();aw_swing_t o;aw_combat_rng_t r;int i;
        memset(&b,0,sizeof(b));
        b.kind=0;b.health=10;assert(!AW_CombatCreatureSheet(&b,"npc",&c));           /* an NPC row: not here */
        b.kind=1;b.level=16;b.health=180;b.fatigue=400;b.fight=90;
        for(i=0;i<8;i++)b.attributes[i]=300;                                          /* clamped to 255 */
        for(i=0;i<27;i++)b.skills[i]=70;
        b.attack[0]=15;b.attack[1]=35;b.attack[2]=10;b.attack[3]=20;b.attack[4]=300;b.attack[5]=400;
        assert(AW_CombatCreatureSheet(&b,"daedroth",&c) && c.creature==1 && c.attributes[0]==255 && c.armor==0);
        assert(c.damage[0][0]==15 && c.damage[0][1]==35 && c.damage[2][0]==255 && !c.weapon && c.health==180);
        /* its own attack: min + (max - min) x strength as health damage, no strength modifier (dice off: a hit) */
        aw_combat_dice=0;AW_CombatSeed(&r,1);m.armor=0;m.aware=1;
        AW_CombatSwing(&s,&c,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&o);
        assert(o.outcome==AW_HIT_HEALTH && near(o.raw,25));
        m=mevil();
        b.flags=AWR_BIPEDAL;assert(AW_CombatCreatureSheet(&b,"bip",&c) && c.creature==2);
        AW_CombatSwing(&s,&c,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&o);
        assert(o.outcome==AW_HIT_FATIGUE);                                            /* bipedal: hand to hand */
        m=mevil();
        /* NPC-CREATURE-COMBAT-STYLE-STATS-66: an armed skeleton (weapon flag) fights with its axe's damage, health
         * damage like an NPC's weapon blow; since v0.0.66 a bow is held for the shot (ACTOR-RANGED-COMBAT-MISSING-66),
         * an arrow and a non-weapon item never */
        {aw_item_t it;memset(&it,0,sizeof(it));it.kind=AWK_WEAPON;it.type=7;it.health=300;it.reach=1;it.speed=1;
         it.weight=10;it.damage[0]=2;it.damage[1]=10;
         assert(AW_CombatCreatureWeapon(&c,&it) && c.weapon==8 && c.weapon_skill==AW_SK_AXE && c.damage[0][1]==10);
         AW_CombatSwing(&s,&c,&m,AW_ATTACK_CHOP,.5f,0,1,&r,&o);
         assert(o.outcome==AW_HIT_HEALTH);                                            /* a weapon blow, not fists */
         m=mevil();
         it.type=12;assert(!AW_CombatCreatureWeapon(&c,&it) && c.weapon==8);          /* an arrow: unchanged */
         it.type=9;assert(AW_CombatCreatureWeapon(&c,&it) && c.weapon==10 && c.weapon_skill==AW_SK_MARKSMAN);
         assert(AW_CombatCreatureWeapon(&c,&(aw_item_t){.kind=AWK_WEAPON,.type=7,.speed=1}) && c.weapon==8);
         it.kind=AWK_ARMOR;it.type=1;assert(!AW_CombatCreatureWeapon(&c,&it));
         assert(!AW_CombatCreatureWeapon(&c,NULL));}
        /* the creature as the victim: no armour, so the whole blow lands */
        b.flags=0;AW_CombatCreatureSheet(&b,"daedroth",&c);
        AW_CombatSwing(&s,&m,&c,AW_ATTACK_CHOP,1,0,1,&r,&o);
        assert(o.outcome==AW_HIT_HEALTH && near(o.damage,o.raw) && near(c.health,180-o.damage));
        aw_combat_dice=1;m=mevil();
    }
    {   /* CREATURE-HIT-CHANCE-STEALTH-VALUE-69 (OpenMW 0.53 mwclass/creature.cpp evaluateHit 254: getHitChance with
         * mData.mCombat): a creature aims its melee blow with its Combat value, whatever it strikes with. Its sheet holds
         * its skills by specialization (combat 80, magic 40, stealth 10): its own attack and a short blade aim with 80, not
         * with Hand-to-hand or Short Blade (stealth skills, 10); a shot keeps its Marksman (projectileHit: getSkill, its
         * Stealth value). Attributes 50: (80 + 10 + 5) x 1.25 - (10 + 4) x 1.25 = 101.25 -> 101; with 10: 13.75 -> 14 */
        aw_actor_base_t b;aw_fighter_t c,v=player();int i;
        memset(&b,0,sizeof(b));b.kind=1;b.level=5;b.health=50;b.fatigue=100;
        for(i=0;i<8;i++)b.attributes[i]=50;
        for(i=0;i<27;i++)b.skills[i]=i<=8?80:i<=17?40:10;
        b.attack[0]=1;b.attack[1]=5;
        assert(AW_CombatCreatureSheet(&b,"rat",&c) && c.creature==1 && !c.weapon);
        assert(AW_CombatHitChance(&s,&c,&v)==101);
        c.creature=2;assert(AW_CombatHitChance(&s,&c,&v)==101);           /* a two-legged one's fists too */
        c.creature=1;c.weapon=1;c.weapon_skill=AW_SK_SHORT;assert(AW_CombatHitChance(&s,&c,&v)==101);   /* a short blade */
        c.weapon=10;c.weapon_skill=AW_SK_MARKSMAN;assert(AW_CombatHitChance(&s,&c,&v)==14);           /* a shot */
        /* a person is unchanged: its fists aim with its Hand-to-hand */
        c.creature=0;c.weapon=0;c.weapon_skill=AW_SK_H2H;assert(AW_CombatHitChance(&s,&c,&v)==14);
        printf("creature aim ok: its blow by its Combat value (chance 101), its shot by its Marksman (14)\n");
    }

    /* ACTOR-RANGED-COMBAT-MISSING-66: the shot's rules */
    {aw_fighter_t a,o;aw_item_t bow,arrow;unsigned char chop[2]={2,6};float from[3]={0,0,20},to[3]={300,0,20},dir[3],
     pos[3],vel[3],next[3],g=17.15f,speed;int k,steps=0;
     memset(&a,0,sizeof(a));
     /* which weapon needs which round: a bow arrows (13), a crossbow bolts (14), a thrown weapon itself (0) */
     assert(AW_CombatAmmoType(10)==13 && AW_CombatAmmoType(11)==14 && AW_CombatAmmoType(12)==0);
     assert(AW_CombatAmmoType(0)==-1 && AW_CombatAmmoType(4)==-1);
     /* the choice: a ranged weapon, a round left, in range (fProjectileMaxSpeed) and in sight */
     a.weapon=10;
     assert(AW_CombatShootNow(&a,5,1000,1) && AW_CombatShootNow(&a,1,AW_PROJECTILE_MAX_SPEED,1));
     assert(!AW_CombatShootNow(&a,0,1000,1) && !AW_CombatShootNow(&a,5,AW_PROJECTILE_MAX_SPEED+1,1));
     assert(!AW_CombatShootNow(&a,5,1000,0) && !AW_CombatShootNow(NULL,5,1000,1));
     a.weapon=4;assert(!AW_CombatShootNow(&a,5,100,1));          /* a melee weapon never shoots */
     /* the draw: min + (max - min) x strength, clamped */
     assert(near(AW_CombatShotSpeed(0),400) && near(AW_CombatShotSpeed(1),3000) && near(AW_CombatShotSpeed(.5f),1700));
     assert(near(AW_CombatShotSpeed(-1),400) && near(AW_CombatShotSpeed(2),3000));
     /* the flight: aimed above by the drop, it falls back to the target's height at the target's distance */
     speed=AW_CombatShotSpeed(0)*.25f;
     AW_CombatShotAim(from,to,speed,g,dir);
     assert(dir[2]>0 && near(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2],1));
     for(k=0;k<3;k++){pos[k]=from[k];vel[k]=dir[k]*speed;}
     while(pos[0]<to[0] && steps<10000){AW_CombatShotStep(pos,vel,g,.02f,next);for(k=0;k<3;k++)pos[k]=next[k];steps++;}
     assert(steps<10000 && fabsf(pos[2]-to[2])<4);              /* within a body's height step (the hull is 56) */
     /* the damage: the weapon's chop plus the round's, capped */
     a.weapon=10;a.damage[0][0]=1;a.damage[0][1]=25;a.damage[1][1]=9;
     AW_CombatShotSheet(&a,chop,&o);
     assert(o.damage[0][0]==3 && o.damage[0][1]==31 && o.damage[1][1]==9 && o.weapon==10);
     a.damage[0][1]=250;AW_CombatShotSheet(&a,chop,&o);assert(o.damage[0][1]==255);
     /* a creature holds its bow for the shot (Marksman); a round is never its weapon */
     memset(&bow,0,sizeof(bow));bow.kind=AWK_WEAPON;bow.type=9;bow.damage[0]=1;bow.damage[1]=25;bow.speed=1;
     arrow=bow;arrow.type=12;
     memset(&o,0,sizeof(o));
     assert(AW_CombatCreatureWeapon(&o,&bow) && o.weapon==10 && o.weapon_skill==AW_SK_MARKSMAN && o.damage[0][1]==25);
     memset(&o,0,sizeof(o));assert(!AW_CombatCreatureWeapon(&o,&arrow) && o.weapon==0);
     /* ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74: a bow keeps its record's condition and wears by its shot; a thrown weapon
      * (a dart, health 10 in its record) has none: 20 shots wear nothing and its damage stays its full chop (OpenMW 0.53
      * store.cpp 919-920, combat.cpp reduceWeaponCondition 424); before, it took the record's 10 and wore to nothing */
     {aw_fighter_t victim;aw_swing_t sw;aw_item_t dart=bow;int n,wore=0,low=0,was_dice=aw_combat_dice;float first=-1;
      unsigned char dart_chop[2]={2,5};
      bow.health=500;assert(AW_CombatCreatureWeapon(&o,&bow) && o.weapon_health==500 && o.weapon_health_max==500);
      dart.type=11;dart.health=10;dart.damage[0]=2;dart.damage[1]=5;
      memset(&o,0,sizeof(o));o.skills[AW_SK_MARKSMAN]=200;o.attributes[3]=100;o.attributes[7]=100;o.fatigue=o.fatigue_max=300;
      assert(AW_CombatCreatureWeapon(&o,&dart) && o.weapon==12 && o.weapon_skill==AW_SK_MARKSMAN);
      printf("a thrown weapon's condition: %.0f of %.0f (its record's 10)\n",(double)o.weapon_health,(double)o.weapon_health_max);
      fflush(stdout);
      assert(o.weapon_health==0 && o.weapon_health_max==0);
      aw_combat_dice=0;   /* every shot lands with the same damage while the condition holds */
      for(n=0;n<20;n++){
          aw_fighter_t shot;
          victim=mevil();victim.health=victim.health_max=10000;victim.aware=1;victim.armor=0;victim.block_off=1;
          AW_CombatShotSheet(&o,dart_chop,&shot);
          AW_CombatShotSwing(&s,&shot,&victim,1,&r,&sw);
          wore+=sw.weapon_wear>0;if(shot.weapon_health_max>0)o.weapon_health=shot.weapon_health;o.weapon=shot.weapon;
          if(first<0)first=sw.damage;
          low+=sw.outcome!=AW_HIT_HEALTH || !near(sw.damage,first);
      }
      aw_combat_dice=was_dice;
      printf("20 thrown shots: %d wore it, its condition %.0f of %.0f, each %.2f damage (%d otherwise)\n",wore,
             (double)o.weapon_health,(double)o.weapon_health_max,(double)first,low);
      assert(!wore && o.weapon==12 && o.weapon_health_max==0 && !low && first>0);}
     printf("shot rules ok: the flight lands within %.2f units after %d steps\n",(double)fabsf(pos[2]-to[2]),steps);
    }
    /* ACTOR-SHOT-FLIGHT-NUMBERS-69: a thrown weapon flies at fThrownWeaponMinSpeed 300 .. fThrownWeaponMaxSpeed 1000 by
     * the draw (OpenMW 0.53 weaponanimation.cpp releaseArrow 133-135), not at a bow's 400 .. 3000; an actor aims straight
     * at its target (worldimp.cpp aimToTarget, aicombat.cpp 185-193), so a slow shot at a far target falls short of it:
     * the drop over the flight, where the raised aim (the earlier method, kept) lands on it. Before: no thrown speeds,
     * only the raised aim. */
    {float from[3]={0,0,20},to[3]={300,0,20},dir[3],pos[3],vel[3],next[3],g=17.15f,speed;int k,steps=0;
     if(!AW_CombatThrowSpeed || !AW_CombatShotAimStraight){printf("FAIL: no thrown speed or straight aim\n");return 1;}
     assert(near(AW_CombatThrowSpeed(0),300) && near(AW_CombatThrowSpeed(1),1000) && near(AW_CombatThrowSpeed(.5f),650));
     assert(near(AW_CombatThrowSpeed(-1),300) && near(AW_CombatThrowSpeed(2),1000));
     AW_CombatShotAimStraight(from,to,dir);assert(near(dir[0],1) && near(dir[1],0) && near(dir[2],0));
     {float up[3]={300,0,320};AW_CombatShotAimStraight(from,up,dir);assert(near(dir[0],.7071f) && near(dir[2],.7071f));}
     AW_CombatShotAimStraight(from,from,dir);assert(dir[0]==1 && dir[1]==0 && dir[2]==0);   /* no length: ahead */
     /* the slowest throw (300 x 0.25 = 75 game units a second) aimed straight at a body 300 units off falls below it */
     speed=AW_CombatThrowSpeed(0)*.25f;AW_CombatShotAimStraight(from,to,dir);
     for(k=0;k<3;k++){pos[k]=from[k];vel[k]=dir[k]*speed;}
     while(pos[0]<to[0] && steps<10000){AW_CombatShotStep(pos,vel,g,.02f,next);for(k=0;k<3;k++)pos[k]=next[k];steps++;}
     assert(steps<10000 && to[2]-pos[2]>100);                    /* 4 s of flight: about 137 units below */
     printf("thrown flight ok: 300..1000 units a second, straight aim, the slowest throw %.0f units under a body 300 off\n",
            (double)(to[2]-pos[2]));}

    /* NPC-WEREWOLF-FIGHTS-ARMED-68 (v0.0.68, aw_combat_were.h): the werewolf's claws, worked by hand from OpenMW 0.51
     * combat.cpp getHandToHandDamage 478-514 and aicombataction.cpp getMaxAttackDistance 363-375 */
    {aw_fighter_t w,v;aw_swing_t o2;aw_combat_rng_t low=seeded_for(1);
     /* the sheet: Mevil Molor's mace and shield gone, unarmoured (Unarmored 38: 3.8 x 2.47), no load; stats stay */
     w=mevil();w.encumbrance=.5f;w.hit_classes=0x15;
     AW_CombatWerewolfClaws(&s,&w);
     assert(!w.weapon && w.weapon_skill==AW_SK_H2H && !w.shield && !w.damage[0][1] && !w.damage[2][1] && w.reach==0);
     assert(w.speed==1 && w.weight==0 && w.weapon_health_max==0 && w.shield_health_max==0 && !w.hit_classes);
     assert(near(w.armor,9.386f) && w.encumbrance==0 && w.skills[AW_SK_H2H]==38 && w.health==94 && w.attributes[AW_AGI]==63);
     {aw_combat_rng_t t=low;int k2=AW_CombatBestAttack(&w,&t);assert(k2>=0 && k2<3);}   /* hand to hand: a random type */
     /* the blow at full strength on the player (unarmoured 0.65): 38 x 0.5 = 19, x 25 claws x 0.1 = 47.5 health, armour
      * 47.5 / 48.15 -> 46.86; the same fighter without the claws (AW_CombatSwing, or CLAWS below 0): 19 fatigue */
     v=y;q=low;AW_CombatSwingClaws(&s,&w,&v,AW_ATTACK_CHOP,1,0,1,25,&q,&o2);
     assert(o2.outcome==AW_HIT_HEALTH && near(o2.raw,47.5f) && near(o2.damage,46.86f) && near(v.health,60-46.86f));
     assert(v.fatigue==v.fatigue_max);
     v=y;q=low;AW_CombatSwingClaws(&s,&w,&v,AW_ATTACK_CHOP,1,0,1,-1,&q,&o2);
     assert(o2.outcome==AW_HIT_FATIGUE && near(o2.damage,19) && v.health==60);
     v=y;q=low;AW_CombatSwing(&s,&w,&v,AW_ATTACK_CHOP,1,0,1,&q,&o2);
     assert(o2.outcome==AW_HIT_FATIGUE && near(o2.damage,19));
     /* the Dream of Hircine's 35, and a global of 0: health damage of 0 (no fatigue blow) */
     v=y;q=low;AW_CombatSwingClaws(&s,&w,&v,AW_ATTACK_CHOP,1,0,1,35,&q,&o2);
     assert(o2.outcome==AW_HIT_HEALTH && near(o2.raw,66.5f));
     v=y;q=low;AW_CombatSwingClaws(&s,&w,&v,AW_ATTACK_CHOP,1,0,1,0,&q,&o2);
     assert(o2.outcome==AW_HIT_HEALTH && o2.damage==0 && v.health==60 && v.fatigue==v.fatigue_max);
     /* the attack distance (128 units): x 1.3 for a werewolf, as before for anyone else */
     assert(near(AW_CombatWerewolfAttackDistance(&s,1,.3f),166.4f) && near(AW_CombatWerewolfAttackDistance(&s,0,.3f),128));
     printf("werewolf rules ok: claws 47.5 -> %.2f health (no claws: 19 fatigue), attack distance %.1f\n",
            (double)46.86f,(double)AW_CombatWerewolfAttackDistance(&s,1,AW_WERE_DISTANCE_MOD_DEFAULT));}

    /* ARENA-RANGED-NO-AMMO-69: how a fighter rates the weapons it carries for its next action (OpenMW weaponpriority.cpp
     * rateWeapon 22-144, rateAmmo 146-165, combat.cpp adjustWeaponDamage 452-476; the masters' fAIMeleeWeaponMult 2 and
     * fAIRangeMeleeWeaponMult 5). Mevil Molor (Strength 62: x 1.12) against the player; each hit chance is the shipped
     * rule's for that weapon's skill, clamped to 0.01 .. 1 */
    {aw_item_t arrow,bolt,bow,sword,star;aw_fighter_t mm=mevil(),cr,dodger=player();float hl,hm,hc,ra,rb,rs,want;
     if(!AW_CombatRateWeapon){printf("FAIL: no weapon rating (AW_CombatRateWeapon)\n");return 1;}
     memset(&arrow,0,sizeof(arrow));arrow.kind=AWK_WEAPON;arrow.type=12;arrow.damage[0]=2;arrow.damage[1]=6;
     bolt=arrow;bolt.type=13;
     memset(&bow,0,sizeof(bow));bow.kind=AWK_WEAPON;bow.type=9;bow.damage[0]=1;bow.damage[1]=10;bow.speed=1;bow.health=500;
     memset(&sword,0,sizeof(sword));sword.kind=AWK_WEAPON;sword.type=1;sword.speed=1.35f;sword.health=800;
     sword.damage[0]=2;sword.damage[1]=13;sword.damage[2]=3;sword.damage[3]=14;sword.damage[4]=1;sword.damage[5]=10;
     star=arrow;star.type=11;star.damage[0]=2;star.damage[1]=5;star.speed=1;
     mm.weapon=2;mm.weapon_skill=AW_SK_LONG;hl=AW_CombatHitChance(&s,&mm,&y)/100.0f;
     mm.weapon=10;mm.weapon_skill=AW_SK_MARKSMAN;hm=AW_CombatHitChance(&s,&mm,&y)/100.0f;mm=mevil();
     assert(hl>.01f && hl<1 && hm>.01f && hm<1 && hm<hl);
     /* a round: 0 in the weapon pass, only its own type in its pass; the arrow's 4 x 1.12 x hit, no speed, x 5 beyond */
     assert(AW_CombatRateWeapon(&s,&mm,&y,&arrow,-1,0,0,2,5,1,0,1,0)==0);
     assert(AW_CombatRateWeapon(&s,&mm,&y,&bolt,12,0,0,2,5,1,0,1,0)==0);
     ra=AW_CombatRateWeapon(&s,&mm,&y,&arrow,12,0,0,2,5,1,0,1,0);assert(near(ra,4*1.12f*hm*5));
     assert(near(AW_CombatRateWeapon(&s,&mm,&y,&arrow,12,0,0,2,5,0,0,1,0),4*1.12f*hm*2));   /* within reach: x 2 */
     /* a bow: 0 without its round (the archer out of arrows); with one, (5.5 x 1.12 + the round's rating) x hit x speed */
     assert(AW_CombatRateWeapon(&s,&mm,&y,&bow,-1,0,0,2,5,1,0,1,0)==0);
     assert(AW_CombatRateWeapon(&s,&mm,&y,&bow,-1,0,ra,2,5,1,0,1,0)==0);        /* bolts do not feed a bow */
     rb=AW_CombatRateWeapon(&s,&mm,&y,&bow,-1,ra,0,2,5,1,0,1,0);assert(near(rb,(5.5f*1.12f+ra)*hm*1*5));
     assert(AW_CombatRateWeapon(&s,&mm,&y,&bow,-1,ra,0,2,5,1,1,1,0)==0);        /* under water: no ranged weapon */
     /* a longsword: (slash^2 + thrust^2 + chop^2) / (slash + thrust + chop) x 1.12 x hit x speed x 2, beyond or not */
     want=(8.5f*8.5f+5.5f*5.5f+7.5f*7.5f)/21.5f*1.12f*hl*1.35f*2;
     rs=AW_CombatRateWeapon(&s,&mm,&y,&sword,-1,ra,0,2,5,1,0,1,0);assert(near(rs,want));
     assert(near(AW_CombatRateWeapon(&s,&mm,&y,&sword,-1,ra,0,2,5,0,1,1,0),want));   /* under water too */
     assert(near(AW_CombatRateWeapon(&s,&mm,&y,&sword,-1,0,0,2,5,1,0,.5f,0),want*.5f));   /* half its condition */
     assert(AW_CombatRateWeapon(&s,&mm,&y,&sword,-1,0,0,2,5,1,0,0,0)==0);       /* broken */
     assert(near(AW_CombatRateWeapon(&s,&mm,&y,&sword,-1,0,0,2,5,1,0,1,.5f),want*.5f));   /* half resisted */
     {aw_fighter_t no=mm;no.skills[AW_SK_LONG]=0;assert(AW_CombatRateWeapon(&s,&no,&y,&sword,-1,0,0,2,5,1,0,1,0)==0);}
     /* the hit chance's clamp: an enemy it can hardly hit still rates its weapon at 0.01 */
     dodger.attributes[AW_AGI]=dodger.attributes[AW_LUC]=255;
     assert(near(AW_CombatRateWeapon(&s,&mm,&dodger,&sword,-1,0,0,2,5,1,0,1,0),want/hl*.01f));
     /* a thrown weapon is the weapon and the round: twice its chop, 3.5 x 2 x 1.12 x hit x speed x 2 within reach */
     assert(near(AW_CombatRateWeapon(&s,&mm,&y,&star,-1,0,0,2,5,0,0,1,0),7*1.12f*hm*1*2));
     /* the archer out of arrows takes up the longsword: the bow rates 0, the sword above it */
     assert(AW_CombatRateWeapon(&s,&mm,&y,&bow,-1,0,0,2,5,1,0,1,0)<rs);
     /* a creature hits with its Combat value (a combat skill of its sheet), whatever its weapon's skill */
     cr=mm;cr.creature=1;cr.skills[AW_SK_LONG]=60;cr.weapon=2;cr.weapon_skill=AW_SK_LONG;hc=AW_CombatHitChance(&s,&cr,&y)/100.0f;
     assert(near(AW_CombatRateWeapon(&s,&cr,&y,&bow,-1,ra,0,2,5,1,0,1,0),(5.5f*1.12f+ra)*hc*5));
     printf("weapon rating ok: arrow %.2f, bow %.2f (0 without arrows), longsword %.2f\n",(double)ra,(double)rb,(double)rs);}

    /* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the player's shot leaves as the hands show the pose nearest the group's "shoot
     * release" key, the hands playing "shoot start" .. "shoot follow stop" as 10 poses from end to end. The original's
     * keys: the first-person file base_anim.1st.nif at 30 frames a second (bow 58 / 102 / 116, crossbow 4348 / 4358 /
     * 4394, throw 1476 / 1486 / 1502: the release at 0.759, 0.217, 0.385 of the span) and the common table as the engine
     * holds it (base_anim.nif at its 8 frames a second: bow 2472 / 2484 / 2487, crossbow 2450 / 2452 / 2462, throw 394 /
     * 396 / 401) give the same poses, 7, 2 and 3: a share of 0.7, 0.2 and 0.3 of the swing. Every shot left at the
     * punch's hit moment (0.71) before. */
    if(!AW_CombatShotReleaseShare){printf("FAIL: no shot release share\n");assert(!"AW_CombatShotReleaseShare missing");}
    assert(near(AW_CombatShotReleaseShare(58,102,116,10),.7f) && near(AW_CombatShotReleaseShare(2472,2484,2487,10),.7f));
    assert(near(AW_CombatShotReleaseShare(4348,4358,4394,10),.2f) && near(AW_CombatShotReleaseShare(2450,2452,2462,10),.2f));
    assert(near(AW_CombatShotReleaseShare(1476,1486,1502,10),.3f) && near(AW_CombatShotReleaseShare(394,396,401,10),.3f));
    assert(near(AW_CombatShotReleaseShare(0,0,10,10),0) && near(AW_CombatShotReleaseShare(0,9,10,10),.8f));  /* the ends */
    assert(AW_CombatShotReleaseShare(-1,2,5,10)<0 && AW_CombatShotReleaseShare(3,2,5,10)<0 &&
           AW_CombatShotReleaseShare(0,5,5,10)<0 && AW_CombatShotReleaseShare(0,2,5,1)<0);   /* no span: unknown */
    printf("shot release ok: bow 0.7, crossbow 0.2, thrown 0.3 of the swing\n");

    /* SHOT-UNAWARE-MELEE-CRITICAL-70: a shot (a bow 5-20 and an iron arrow 2-6, the weakest draw: 7 x the strength term
     * 0.5 + 62 x 0.01 = 7.84 before armour; dice off, a victim without armour) on a victim that is unaware of the shooter, down,
     * or both takes x fCombatKODamageMult (1.5) once, the critical sound only when it is not down (OpenMW 0.53
     * combat.cpp projectileHit 278-289); a blow on an unaware victim keeps fCombatCriticalStrikeMult (4). The rules
     * before took the blow's for a shot: 4x unaware, 6x unaware and down. */
    if(!AW_CombatShotSwing){printf("FAIL: no shot swing\n");assert(!"AW_CombatShotSwing missing");}
    {aw_fighter_t archer=mevil(),sh,v,v0=mevil();aw_swing_t o;float d[4];int crit[4],k;aw_combat_rng_t rr;
     static const unsigned char round[2]={2,6};
     archer.weapon=10;archer.weapon_skill=AW_SK_MARKSMAN;archer.damage[0][0]=5;archer.damage[0][1]=20;
     archer.weapon_health=archer.weapon_health_max=500;
     v0.armor=0;v0.shield=0;v0.block_off=1;
     AW_CombatSeed(&rr,7);aw_combat_dice=0;
     for(k=0;k<4;k++){
         AW_CombatShotSheet(&archer,round,&sh);v=v0;v.aware=(unsigned char)!(k&1);v.knocked=(unsigned char)(k>>1);
         AW_CombatShotSwing(&s,&sh,&v,0,&rr,&o);
         assert(o.outcome==AW_HIT_HEALTH);d[k]=o.damage;crit[k]=o.critical;
     }
     printf("shot on the unaware: %.2f standing, %.2f unaware, %.2f down, %.2f both (critical %d %d %d %d)\n",(double)d[0],
            (double)d[1],(double)d[2],(double)d[3],crit[0],crit[1],crit[2],crit[3]);
     assert(near(d[0],7*1.12f) && !crit[0]);
     assert(near(d[1],d[0]*1.5f) && crit[1]);                        /* unaware: x 1.5, the critical sound */
     assert(near(d[2],d[0]*1.5f) && !crit[2]);                       /* down: x 1.5, no critical sound */
     assert(near(d[3],d[0]*1.5f) && !crit[3]);                       /* both: once */
     /* the blow keeps its rule: x 4 on the unaware */
     {aw_fighter_t m=mevil(),w=v0;aw_swing_t b0,b1;w.aware=1;
      AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,0,0,1,&rr,&b0);w=v0;w.aware=0;m=mevil();
      AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,0,0,1,&rr,&b1);
      assert(near(b1.damage,b0.damage*4) && b1.critical);}
     aw_combat_dice=1;}

    /* COMBAT-DIFFICULTY-NOT-SCALED-69: the difficulty (-100 to 100) scales the health damage of a hit between the player
     * and another by fDifficultyMult (5), after armour (OpenMW 0.53 combat/common.lua adjustDamageForDifficulty
     * 230-259): at 100 the player struck takes x 6 and his own hits do x 0.8; at -100 he takes x 0.8 and does x 6; at 50
     * x 3.5 and x 0.9; 0 nothing; a hit between two others, or both the player, nothing; past the range clamped. The
     * swing of a sure blow at armour 0 lands its damage x the factor, its knockdown still weighed on the damage before
     * armour and the factor. There was no difficulty before. */
    if(!AW_CombatDifficultyFactor || !&aw_combat_difficulty){printf("FAIL: no difficulty\n");assert(!"difficulty missing");}
    assert(near(AW_CombatDifficultyFactor(100,5,0,1),6) && near(AW_CombatDifficultyFactor(100,5,1,0),.8f));
    assert(near(AW_CombatDifficultyFactor(-100,5,0,1),.8f) && near(AW_CombatDifficultyFactor(-100,5,1,0),6));
    assert(near(AW_CombatDifficultyFactor(50,5,0,1),3.5f) && near(AW_CombatDifficultyFactor(50,5,1,0),.9f));
    assert(near(AW_CombatDifficultyFactor(-50,5,0,1),.9f) && near(AW_CombatDifficultyFactor(-50,5,1,0),3.5f));
    assert(AW_CombatDifficultyFactor(0,5,0,1)==1 && AW_CombatDifficultyFactor(100,5,0,0)==1 &&
           AW_CombatDifficultyFactor(100,5,1,1)==1 && AW_CombatDifficultyFactor(100,0,0,1)==1);
    assert(near(AW_CombatDifficultyFactor(500,5,0,1),6) && near(AW_CombatDifficultyFactor(-500,5,1,0),6));
    {aw_fighter_t m=mevil(),w=mevil();aw_swing_t b0,b1;aw_combat_rng_t rr;
     w.armor=0;w.shield=0;w.aware=1;AW_CombatSeed(&rr,3);aw_combat_dice=0;
     AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b0);
     m=mevil();w=mevil();w.armor=0;w.shield=0;w.aware=1;aw_combat_difficulty=AW_CombatDifficultyFactor(100,5,1,0);
     AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b1);aw_combat_difficulty=1;aw_combat_dice=1;
     printf("difficulty ok: your blow %.2f at 0, %.2f at 100 (x 0.8)\n",(double)b0.damage,(double)b1.damage);
     assert(b0.outcome==AW_HIT_HEALTH && near(b1.damage,b0.damage*.8f) && near(w.health,w.health_max-b1.damage));
     assert(near(b1.raw,b0.raw) && b1.knockdown==b0.knockdown);}

    /* COMBAT-SHIELD-EFFECT-NO-ARMOR-61, COMBAT-ACTOR-EFFECTS-NOT-IN-BLOWS-69: a Shield's magnitude counts in the armour
     * rating a blow is lowered by (OpenMW 0.53 combat/common.lua getArmorRating 114-146: + the Shield magnitude;
     * adjustDamageForArmor 167-171: damage x max(damage / (damage + rating), fCombatArmorMinMult); read, not copied).
     * Mevil Molor's sure chop (dice off, strength 1: 14 x (0.5 + 62 x 0.01) = 15.68 before armour) on a defender unarmoured
     * and without a Shield takes it whole; with Shield 20 it takes 15.68 x 15.68 / 35.68 = 6.89, the same as a worn rating
     * of 20; Shield 20 on a worn rating of 10 is a rating of 30 (15.68 x 15.68 / 45.68 = 5.38); a huge Shield stops at the
     * floor fCombatArmorMinMult (0.25: 3.92); a negative magnitude counts as none. The knockdown is still weighed on the
     * damage before armour. Before, the Shield was read for the inventory window only. */
    {aw_fighter_t m,w0=mevil(),w;aw_swing_t b[6];aw_combat_rng_t rr;int k;
     static const float worn[6]={0,0,20,10,0,0};static const short magic[6]={0,20,0,20,1000,-20};
     w0.shield=0;w0.aware=1;w0.health=w0.health_max=1000;w0.attributes[AW_AGI]=255;   /* no knockdown in the way */
     AW_CombatSeed(&rr,5);aw_combat_dice=0;
     for(k=0;k<6;k++){
         m=mevil();w=w0;w.armor=worn[k];w.armor_magic=magic[k];
         AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b[k]);
         assert(b[k].outcome==AW_HIT_HEALTH && near(b[k].raw,15.68f) && near(w.health,1000-b[k].damage));
     }
     aw_combat_dice=1;
     printf("shield in blows ok: %.2f bare, %.2f Shield 20, %.2f worn 20, %.2f worn 10 + Shield 20, %.2f Shield 1000, "
            "%.2f Shield -20\n",(double)b[0].damage,(double)b[1].damage,(double)b[2].damage,(double)b[3].damage,
            (double)b[4].damage,(double)b[5].damage);
     assert(near(b[0].damage,15.68f));
     assert(near(b[1].damage,15.68f*15.68f/35.68f) && near(b[1].damage,b[2].damage));
     assert(near(b[3].damage,15.68f*15.68f/45.68f));
     assert(near(b[4].damage,15.68f*s.fCombatArmorMinMult));
     assert(near(b[5].damage,b[0].damage));}

    {   /* ARMOUR-PIECE-NO-WEAR-73: the piece a blow lands on loses the damage its armour took off (OpenMW 0.53 local.lua
         * applyArmor 20-35: diff = floor(adjusted - healthDamage), adjusted before its floor of 1; globalcontroller.lua
         * onModifyItemCondition: condition + diff, never below 0). It never wore before: the function was not there. */
        aw_fighter_t m,w,w0;aw_swing_t b;aw_combat_rng_t rr;
        if(!AW_CombatArmorWear || !&aw_combat_unarmoured){printf("FAIL: no armour wear\n");assert(!"armour wear missing");}
        assert(AW_CombatArmorWear(&s,10,0)==0);                 /* no armour: nothing taken off, nothing worn */
        assert(AW_CombatArmorWear(&s,10,10)==5);                /* x = 0.5: 5 off */
        assert(AW_CombatArmorWear(&s,10,5)==4);                 /* 6.67 after: -3.33 floors to -4 */
        assert(AW_CombatArmorWear(&s,10,1000)==8);              /* x under fCombatArmorMinMult (0.25): 2.5 after, -7.5: 8 */
        assert(AW_CombatArmorWear(&s,3,1)==1 && AW_CombatArmorWear(&s,1,1)==1);   /* 2.25 after (-0.75: 1); 0.5 after */
        assert(AW_CombatArmorWear(&s,0,50)==0 && AW_CombatArmorWear(&s,-4,50)==0 && AW_CombatArmorWear(NULL,10,10)==0);
        assert(AW_CombatArmorWear(&s,10,-3)==0);                /* a negative rating counts as none */
        /* every swing sets the health damage before armour: Mevil's full chop (15.68, dice off) on worn armour 20 */
        w0=mevil();w0.shield=0;w0.aware=1;w0.health=w0.health_max=1000;w0.attributes[AW_AGI]=255;
        AW_CombatSeed(&rr,5);aw_combat_dice=0;
        m=mevil();w=w0;w.armor=20;
        AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b);
        assert(b.outcome==AW_HIT_HEALTH && near(aw_combat_unarmoured,15.68f) && near(b.damage,15.68f*15.68f/35.68f));
        assert(AW_CombatArmorWear(&s,aw_combat_unarmoured,w.armor)==9);   /* 15.68 - 6.89 = 8.79 off: floor(-8.79) = -9 */
        /* an unaware victim: the critical multiplier counts before armour (4 x 15.68) */
        m=mevil();w=w0;w.armor=20;w.aware=0;
        AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b);
        assert(b.critical && near(aw_combat_unarmoured,4*15.68f));
        /* a fatigue blow (fists on a standing victim) and a block set none */
        m=player();w=w0;AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b);
        assert(b.outcome==AW_HIT_FATIGUE && aw_combat_unarmoured==0);
        aw_combat_dice=1;
        /* a blocker that is easy to hit (no evasion) and blocks at iBlockMaxChance: a block and a miss set none */
        {int k,blocked=0,missed=0;
         for(k=0;k<80 && !(blocked && missed);k++){
             m=mevil();w=w0;w.shield=1;w.skills[AW_SK_BLOCK]=255;w.attributes[AW_AGI]=0;w.attributes[AW_LUC]=0;
             AW_CombatSwing(&s,&m,&w,AW_ATTACK_CHOP,1,0,1,&rr,&b);
             if(b.outcome==AW_HIT_BLOCKED){blocked=1;assert(aw_combat_unarmoured==0);}
             else if(b.outcome==AW_HIT_MISS){missed=1;assert(aw_combat_unarmoured==0);}
             else assert(b.outcome==AW_HIT_HEALTH && aw_combat_unarmoured>0);}
         assert(blocked && missed);}
        printf("armour wear ok: 10 on 10 -> 5, on 5 -> 4, on 1000 -> 8; Mevil's chop on armour 20 wears %d\n",
               AW_CombatArmorWear(&s,15.68f,20));
    }

    /* a fighter sheet stays small (bytes per actor) */
    assert(sizeof(aw_fighter_t)<=192);   /* +4 since v0.0.63: the hit chance's effect terms (HIT-CHANCE-CHECK-62); +4 since
                                            v0.0.66: the load of the fatigue costs (ACTOR-MECHANICS-USE-STATS-66); +4
                                            since v0.0.66: the paralysed flag (row 4, with its padding); the Shield's
                                            magnitude since v0.0.72 in the same padding (COMBAT-SHIELD-EFFECT-NO-ARMOR-61) */
    printf("combat rules ok: fighter %lu bytes, settings %lu bytes\n",(unsigned long)sizeof(aw_fighter_t),(unsigned long)sizeof(s));
    return 0;
}
