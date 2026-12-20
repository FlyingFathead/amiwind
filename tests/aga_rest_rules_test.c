/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rest and wait rules (aw_rest_rules.c, REST-WAIT-59) against OpenMW 0.51's: restoration by mode and rate, the
 * fortified fatigue left alone, the load on fatigue, stunted magicka, Until Healed, the wilderness interruption's
 * arithmetic, the refusals and a bed's ownership. The settings are the shipped game's values, as a fixture.
 * REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the enemies near (AW_RestEnemyNear) with the real Fight rating
 * (aw_combat_rules.c AW_CombatFightRating) and the game's aggro settings. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_rest.h"
#include "aw_combat.h"
#include "aw_combat_were.h"

static int near(float a,float b){float d=a-b;return d<.01f && d>-.01f;}
int main(void)
{
    aw_rest_settings_t s;aw_rest_body_t b,c;int h;
    memset(&s,0,sizeof(s));
    assert(AW_RestSettingSet(&s,"fRestMagicMult",.15f) && AW_RestSettingSet(&s,"fEndFatigueMult",.04f));
    assert(AW_RestSettingSet(&s,"fFatigueReturnBase",2.5f) && AW_RestSettingSet(&s,"fFatigueReturnMult",.02f));
    assert(AW_RestSettingSet(&s,"fsleeprandmod",.25f) && AW_RestSettingSet(&s,"fSleepRestMod",.3f));
    assert(AW_RestSettingSet(&s,"fEncumbranceStrMult",5) && !AW_RestSettingSet(&s,"fNoSuch",1));
    memset(&b,0,sizeof(b));
    b.health=10;b.health_max=100;b.magicka=0;b.magicka_max=100;b.fatigue=0;b.fatigue_max=1000000;
    b.endurance=50;b.intelligence=40;b.strength=50;b.carried=0;
    /* rest, 2 hours: health 0.1 x 50 x 2, magicka 0.15 x 40 x 2, fatigue (2.5 + 0.02) x 0.04 x 50 x 3600 x 2 */
    c=b;AW_RestRestore(&s,&c,2,1);
    assert(near(c.health,20) && near(c.magicka,12) && near(c.fatigue,2.52f*2*3600*2));
    /* wait: fatigue only */
    c=b;AW_RestRestore(&s,&c,2,0);assert(c.health==10 && c.magicka==0 && near(c.fatigue,2.52f*2*3600*2));
    /* fully loaded: the 0.02 term is gone; over the capacity counts as full */
    c=b;c.carried=1000;AW_RestRestore(&s,&c,1,0);assert(near(c.fatigue,2.5f*2*3600));
    /* fortified fatigue stays; everything stops at its maximum */
    c=b;c.fatigue=c.fatigue_max+5;AW_RestRestore(&s,&c,1,0);assert(c.fatigue==c.fatigue_max+5);
    c=b;c.fatigue_max=100;AW_RestRestore(&s,&c,24,1);assert(c.health==100 && c.magicka==100 && c.fatigue==100);
    /* stunted magicka (the Atronach): no magicka, health and fatigue still */
    c=b;c.stunted=1;AW_RestRestore(&s,&c,2,1);assert(c.magicka==0 && near(c.health,20));
    /* Until Healed: health 90 short at 5 an hour = 18; magicka 100 at 6 = 16.7: 18; full: 0; stunted ignores magicka */
    assert(AW_RestUntilHealed(&s,&b)==18);
    c=b;c.health=100;assert(AW_RestUntilHealed(&s,&c)==17);
    c.stunted=1;assert(AW_RestUntilHealed(&s,&c)==1);
    c.magicka=100;c.stunted=0;assert(AW_RestUntilHealed(&s,&c)==0);
    /* the interruption: 8 hours, rolls 0 and 1 (under 2.0) stop after hour 6; 2..7 do not; 3 hours never */
    assert(AW_RestInterruptAt(&s,8,0)==6 && AW_RestInterruptAt(&s,8,1)==6 && !AW_RestInterruptAt(&s,8,2));
    assert(AW_RestInterruptAt(&s,24,5)==17 && !AW_RestInterruptAt(&s,24,6));
    for(h=1;h<=3;h++)assert(!AW_RestInterruptAt(&s,h,0));
    assert(!AW_RestInterruptAt(&s,8,8) && !AW_RestInterruptAt(&s,8,-1));
    /* refusals: water always; air unless a bed; enemies always */
    assert(AW_RestRefusal(1,1,0,0,1)==AW_REST_WATER && AW_RestRefusal(0,0,0,0,0)==AW_REST_AIR);
    assert(AW_RestRefusal(0,1,1,0,0)==AW_REST_AIR && !AW_RestRefusal(0,0,1,0,1));
    assert(AW_RestRefusal(0,0,0,1,0)==(AW_REST_AIR|AW_REST_ENEMIES) && !AW_RestRefusal(0,1,0,0,0));
    /* beds: an owner's refuses, the player's and an unowned one allow, a rented one allows, a faction's at rank */
    assert(!AW_RestBedAllowed("arrille","-",-2,0,-1) && AW_RestBedAllowed("player","-",-2,0,-1));
    assert(AW_RestBedAllowed("-","-",-2,0,-1) && AW_RestBedAllowed("arrille","-",-2,1,-1));
    assert(!AW_RestBedAllowed("-","fighters guild",2,0,-1) && !AW_RestBedAllowed("-","fighters guild",2,0,1));
    assert(AW_RestBedAllowed("-","fighters guild",2,0,2) && AW_RestBedAllowed("","",0,0,-1));
    /* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: enemies near are not only a fight with the player (OpenMW 0.53
     * actors.cpp getEnemiesNearby 2297-2318, combat.cpp isAggressive 623-647). The game's settings iFightDistanceBase
     * 20, fFightDistanceMultiplier 0.005, fFightDispMult 0.2 (Morrowind.esm). */
    {
        static const float values[AW_COMBAT_AI_COUNT]={20,.005f,.2f,7,.3f,2,1};
        aw_combat_ai_t ai;aw_rest_actor_t e,f;int i;
        memset(&ai,0,sizeof(ai));
        for(i=0;i<AW_COMBAT_AI_COUNT;i++)assert(AW_CombatAiSet(&ai,AW_CombatAiName(i),values[i]));
        /* Ald Daedroth's golden saint (Antechamber, reference 299040, Fight 90, a creature: disposition 50), unaware and
         * behind a wall (no sight is asked): it keeps the player from resting at 1999 and 2000 units, not at 2001 (90 +
         * int(20 - 0.005 x 2000) = 100; at 2001 int(9.995) = 9: 99), and the window shows the enemies' line */
        memset(&e,0,sizeof(e));
        e.distance=1999;e.rating=AW_CombatFightRating(&ai,90,50,e.distance);assert(e.rating==100 && AW_RestEnemyNear(&e));
        e.distance=2000;e.rating=AW_CombatFightRating(&ai,90,50,e.distance);assert(e.rating==100 && AW_RestEnemyNear(&e));
        assert(AW_RestRefusal(0,1,0,AW_RestEnemyNear(&e),0)==AW_REST_ENEMIES);
        e.distance=2001;e.rating=AW_CombatFightRating(&ai,90,50,e.distance);assert(e.rating==99 && !AW_RestEnemyNear(&e));
        assert(!AW_RestRefusal(0,1,0,AW_RestEnemyNear(&e),0));
        /* the blighted rat beside her (reference 299039, Fight 85): 1000 units; a person of Fight 90 at disposition 30
         * reaches farther (each point under 50 adds 0.2: 2800 units), at 70 less (1200) */
        e.distance=1000;e.rating=AW_CombatFightRating(&ai,85,50,e.distance);assert(AW_RestEnemyNear(&e));
        e.distance=1001;e.rating=AW_CombatFightRating(&ai,85,50,e.distance);assert(!AW_RestEnemyNear(&e));
        e.distance=2800;e.rating=AW_CombatFightRating(&ai,90,30,e.distance);assert(AW_RestEnemyNear(&e));
        e.distance=1201;e.rating=AW_CombatFightRating(&ai,90,70,e.distance);assert(!AW_RestEnemyNear(&e));
        /* the actors processing range, 7168: a Fight 116 actor rates 101 at 7168 and 7169 (116 + int(-15.84)), but only
         * the one within the range counts; a Fight 100 one reaches 4199 units, not 4300 */
        e.distance=7168;e.rating=AW_CombatFightRating(&ai,116,50,e.distance);assert(e.rating==101 && AW_RestEnemyNear(&e));
        e.distance=7169;e.rating=AW_CombatFightRating(&ai,116,50,e.distance);assert(e.rating==101 && !AW_RestEnemyNear(&e));
        e.distance=4199;e.rating=AW_CombatFightRating(&ai,100,50,e.distance);assert(AW_RestEnemyNear(&e));
        e.distance=4300;e.rating=AW_CombatFightRating(&ai,100,50,e.distance);assert(!AW_RestEnemyNear(&e));
        /* the player invisible or hidden by Chameleon: no input of the rule (none in the original's): still refused */
        e.distance=1500;e.rating=AW_CombatFightRating(&ai,90,50,e.distance);assert(AW_RestEnemyNear(&e));
        /* a follower of the player never by its Fight; a pure water creature never, a fight with the player included;
         * dead never; one that cannot attack (immobile, or its own Calm) not by its Fight, but a fight with the player
         * counts for every living one in range but a pure water creature, a follower too */
        f=e;f.follower=1;assert(!AW_RestEnemyNear(&f));f.fighting=1;assert(AW_RestEnemyNear(&f));
        f=e;f.pure_water=1;assert(!AW_RestEnemyNear(&f));f.fighting=1;assert(!AW_RestEnemyNear(&f));
        f=e;f.dead=1;f.fighting=1;assert(!AW_RestEnemyNear(&f));
        f=e;f.passive=1;assert(!AW_RestEnemyNear(&f));f.fighting=1;assert(AW_RestEnemyNear(&f));
        f=e;f.rating=AW_CombatFightRating(&ai,30,50,0);f.distance=0;assert(f.rating==50 && !AW_RestEnemyNear(&f));
        f.fighting=1;assert(AW_RestEnemyNear(&f));f.distance=7200;assert(!AW_RestEnemyNear(&f));
        /* a townsperson (Fight 30, disposition 50) against a player in werewolf form: iWerewolfFightMod 100 makes him an
         * enemy anywhere in range (30 + int(20 - 35.0) + 100 = 115 at 7000) */
        f=e;f.distance=7000;f.rating=AW_CombatFightRating(&ai,30,50,f.distance)+AW_CombatWerewolfFightMod(1,1,0,100);
        assert(f.rating==115 && AW_RestEnemyNear(&f));
        f.rating=AW_CombatFightRating(&ai,30,50,f.distance)+AW_CombatWerewolfFightMod(0,1,0,100);   /* a creature: no */
        assert(!AW_RestEnemyNear(&f) && !AW_RestEnemyNear(NULL));
    }
    puts("rest rules ok: restoration, load, stunted, until healed, interruption, refusals, beds, enemies near");
    return 0;
}
