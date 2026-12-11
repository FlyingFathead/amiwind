/* SPDX-License-Identifier: GPL-2.0-or-later
 * The soul gem rules (engine/aga/src/aw_soulgem_rules.c; ENCHANTING-61) against numbers worked out from the original's
 * as OpenMW 0.53 reads them (mwmechanics/actors.cpp soulTrap 187-204, mwclass/misc.cpp getValue and isSoulGem,
 * CreatureStats::getFatigueTerm, mwmechanics/recharge.cpp rechargeItem) and the masters' records: the gems' values (petty 10, lesser 20, common 40, greater 60,
 * grand 200, Azura's Star 5000), fSoulgemMult 3, fFatigueBase 1.25, fFatigueMult 0.5, souls (mudcrab 5, scamp 100,
 * golden saint 400). */
#include <assert.h>
#include <stdio.h>
#include "aw_soulgem.h"

static int near(float a,float b){return a-b<0.001f && b-a<0.001f;}

int main(void){
    aw_soulgem_settings_t s;
    aw_soulgem_slot_t gems[4]={{200,1},{10,2},{40,1},{5000,1}};   /* grand, petty x2, common, Azura's Star */
    aw_soulgem_slot_t twins[2]={{40,1},{40,3}};
    AW_SoulGemDefaults(&s);
    assert(s.soulgem_mult==3.0f && s.fatigue_base==1.25f && s.fatigue_mult==0.5f);
    assert(AW_SoulGemSetting(&s,"fsoulgemmult",2.0f) && s.soulgem_mult==2.0f);   /* any case */
    assert(AW_SoulGemSetting(&s,"fFatigueBase",1.5f) && s.fatigue_base==1.5f);
    assert(!AW_SoulGemSetting(&s,"fNothing",1.0f) && !AW_SoulGemSetting(NULL,"fSoulgemMult",1.0f));
    AW_SoulGemDefaults(&s);
    /* a soul gem: the id's prefix, any case (isSoulGem) */
    assert(AW_SoulGemIs("Misc_SoulGem_Petty") && AW_SoulGemIs("misc_soulgem_azura") && AW_SoulGemIs("MISC_SOULGEM_X"));
    assert(!AW_SoulGemIs("misc_soul") && !AW_SoulGemIs("Misc_Com_Bottle_01") && !AW_SoulGemIs("") && !AW_SoulGemIs(NULL));
    /* the smallest gem that holds the soul: capacity value x 3, at least the soul */
    assert(AW_SoulGemPick(gems,4,5,s.soulgem_mult)==1);       /* a mudcrab (5): the petty gem (30) */
    assert(AW_SoulGemPick(gems,4,30,s.soulgem_mult)==1);      /* exactly at the petty gem's capacity: it holds it */
    assert(AW_SoulGemPick(gems,4,31,s.soulgem_mult)==2);      /* one more: the common gem (120) */
    assert(AW_SoulGemPick(gems,4,100,s.soulgem_mult)==2);     /* a scamp (100): the common gem */
    assert(AW_SoulGemPick(gems,4,400,s.soulgem_mult)==0);     /* a golden saint (400): the grand gem (600) */
    assert(AW_SoulGemPick(gems,4,601,s.soulgem_mult)==3);     /* past the grand gem: Azura's Star (15000) */
    assert(AW_SoulGemPick(gems,4,15001,s.soulgem_mult)==-1);  /* none holds it */
    assert(AW_SoulGemPick(gems,4,0,s.soulgem_mult)==-1 && AW_SoulGemPick(gems,4,-3,s.soulgem_mult)==-1);
    gems[1].empty=0;                                          /* the petty gems are filled: the common one */
    assert(AW_SoulGemPick(gems,4,5,s.soulgem_mult)==2);
    assert(AW_SoulGemPick(twins,2,10,s.soulgem_mult)==0);     /* equal capacities: the first */
    assert(AW_SoulGemPick(NULL,0,10,s.soulgem_mult)==-1);
    /* a filled gem's value: the gem's value times the soul; held at the 32-bit limit */
    assert(AW_SoulGemValue(40,5)==200 && AW_SoulGemValue(5000,400)==2000000L && AW_SoulGemValue(40,0)==40);
    assert(AW_SoulGemValue(5000,1000000)==2147483647L);
    /* the fatigue term: 1.25 rested, 0.75 exhausted, 1.0 at half; no maximum: rested */
    assert(AW_SoulGemFatigueTerm(&s,100,100)==1.25f && AW_SoulGemFatigueTerm(&s,0,100)==0.75f);
    assert(AW_SoulGemFatigueTerm(&s,50,100)==1.0f && AW_SoulGemFatigueTerm(&s,0,0)==1.25f);
    assert(AW_SoulGemFatigueTerm(&s,-20,100)==0.75f);
    /* the recharge's chance (recharge.cpp rechargeItem): Enchant 30, Intelligence 50 (term 10), Luck 40 (term 4),
     * rested (1.25): (30 + 10 + 4) x 1.25 = 55 */
    assert(near(AW_SoulGemRechargeChance(30,50,40,1.25f),55));
    assert(near(AW_SoulGemRechargeChance(30,50,100,1),50));     /* Luck 100: term 10, kept */
    assert(near(AW_SoulGemRechargeChance(30,50,150,1),41));     /* Luck 150: 15 is above 10: 1 (as written) */
    assert(near(AW_SoulGemRechargeChance(30,50,5,1),41));       /* Luck 5: 0.5 is below 1: 1 */
    assert(near(AW_SoulGemRechargeChance(30,200,40,1),54));     /* Intelligence 200: term held at 20 */
    assert(near(AW_SoulGemRechargeChance(30,2,40,1),35));       /* Intelligence 2: term held at 1 */
    assert(near(AW_SoulGemRechargeChance(30,50,40,0.75f),33));  /* exhausted */
    /* the charge restored: a soul of 30 against a chance of 55 */
    assert(near(AW_SoulGemRecharged(10,100,30,22,55),22));      /* roll 22: 30 x 22/55 = 12 */
    assert(near(AW_SoulGemRecharged(10,100,30,0,55),10));       /* roll 0 succeeds and restores nothing */
    assert(near(AW_SoulGemRecharged(10,100,30,54,55),10+30.0f*54/55));
    assert(AW_SoulGemRecharged(10,100,30,55,55)==-1);           /* the roll must be below the chance */
    assert(AW_SoulGemRecharged(10,100,30,99,55)==-1);
    assert(near(AW_SoulGemRecharged(90,100,400,50,55),100));    /* held at the maximum */
    assert(AW_SoulGemRecharged(10,100,30,0,0)==-1 && AW_SoulGemRecharged(10,100,30,0,-5)==-1);   /* no chance */
    /* a self-enchant: made when the roll 0..99 is below the chance (enchanting.cpp create: fails when chance <= roll) */
    assert(AW_SoulGemSelfSucceeds(40,39) && !AW_SoulGemSelfSucceeds(40,40) && !AW_SoulGemSelfSucceeds(40,99));
    assert(AW_SoulGemSelfSucceeds(1,0) && !AW_SoulGemSelfSucceeds(0,0) && !AW_SoulGemSelfSucceeds(-12,0));
    assert(AW_SoulGemSelfSucceeds(150,99));                     /* a chance past 100 always makes it */
    printf("soul gem rules: ok\n");
    return 0;
}
