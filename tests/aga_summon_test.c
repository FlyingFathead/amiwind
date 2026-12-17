/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_summon_rules.c alone (SUMMONED-CREATURES-62, COMBAT-SUMMON-ALLY-62): whom a summoned creature takes as its foe
 * (OpenMW 0.53 apps/openmw/mwmechanics/actors.cpp engageCombat 618-803), the hit attempt records that decide it
 * (apps/openmw/mwclass/npc.cpp onHit 699-712, actors.cpp 1553-1589) and the player's friendly hits on his own summon
 * (apps/openmw/mwmechanics/combat.cpp friendlyHit 783-804). The player's summon against the one that attacks him and
 * the one he attacks, no foe when there is none, never its summoner or itself, an NPC's summon against the player and
 * against the NPC's foe, then a whole fight as the engine plays it once a second. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_summon.h"

#define PLAYER 0xFFFFFFFFUL   /* the engine's player reference (aw_actors.h AW_ACTOR_PLAYER_REF) */
#define SCAMP 0xE00000UL      /* a summon's reference (aw_actors.h AW_ACTORS_SUMMONED | slot) */
#define SCAMP2 0xE00001UL
#define CRAB 129001UL         /* a hostile creature */
#define RAT 129002UL
#define MAGE 129003UL         /* a conjurer (an NPC summoner) */
#define GUARD 129004UL

static int checks;
#define CHECK(x) do{assert(x);checks++;}while(0)

static aw_summon_view_t view(unsigned long summon,unsigned long summoner,unsigned long hit,unsigned long target){
    aw_summon_view_t v;
    memset(&v,0,sizeof(v));
    v.summon=summon;v.summoner=summoner;v.summon_alive=v.summoner_alive=1;v.hit=hit;v.target=target;
    return v;
}
static int foe_of(const aw_summon_view_t *v,unsigned long *foe){
    *foe=12345;   /* the rule always writes it */
    return AW_SummonFoe(v,foe);
}

/* the player's summon: his attacker and the one he attacks (both are his hit attempt actor), at once */
static void player_summon(void){
    aw_summon_view_t v;unsigned long foe;
    v=view(SCAMP,PLAYER,CRAB,0);                       /* the crab swung at him */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==CRAB);
    v=view(SCAMP,PLAYER,RAT,0);                        /* he struck the rat */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==RAT);
    /* no one: it stays by him */
    v=view(SCAMP,PLAYER,0,0);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    /* the one he struck is the summon itself: never itself; nor ever the summoner */
    v=view(SCAMP,PLAYER,SCAMP,0);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,PLAYER,PLAYER,PLAYER);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    /* the other summon of the same caster struck by him is a foe like any actor (OpenMW has no exception for it) */
    v=view(SCAMP,PLAYER,SCAMP2,0);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==SCAMP2);
    /* nothing while it is dead, its summoner dead or none, under a Calm, or in a fight already (it keeps that one) */
    v=view(SCAMP,PLAYER,CRAB,0);v.summon_alive=0;CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,PLAYER,CRAB,0);v.summoner_alive=0;CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,0,CRAB,0);CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(0,PLAYER,CRAB,0);CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,PLAYER,CRAB,0);v.calm=1;CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,PLAYER,CRAB,0);v.fights=RAT;CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,PLAYER,CRAB,0);v.fights=CRAB;CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
}

/* an NPC's summon: the conjurer's hit attempt actor at once (the player too), the one it fights on sight */
static void npc_summon(void){
    aw_summon_view_t v;unsigned long foe;
    v=view(SCAMP,MAGE,PLAYER,PLAYER);                  /* the player struck the mage, the mage fights him */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==PLAYER);
    v=view(SCAMP,MAGE,0,PLAYER);                       /* the mage fights the player, no blow yet: on sight */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_ON_SIGHT && foe==PLAYER);
    v=view(SCAMP,MAGE,0,GUARD);                        /* the mage fights a guard */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_ON_SIGHT && foe==GUARD);
    v=view(SCAMP,MAGE,GUARD,PLAYER);                   /* the guard struck it first: the hit attempt wins */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==GUARD);
    v=view(SCAMP,MAGE,SCAMP,GUARD);                    /* never itself: the one it fights then */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_ON_SIGHT && foe==GUARD);
    v=view(SCAMP,MAGE,MAGE,MAGE);                      /* never its summoner */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,MAGE,0,0);                            /* the mage fights no one */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    v=view(SCAMP,MAGE,PLAYER,PLAYER);v.summoner_alive=0;   /* the mage is dead */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
}

/* npc.cpp 699-712: the first counting blow is kept; a blow counts when the attacker is the player or fights the victim */
static void hit_records(void){
    unsigned long kept=0;
    CHECK(!AW_SummonHitNote(&kept,CRAB,0) && kept==0);   /* a stray blow of one that does not fight it */
    CHECK(AW_SummonHitNote(&kept,CRAB,1) && kept==CRAB);
    CHECK(!AW_SummonHitNote(&kept,RAT,1) && kept==CRAB); /* the first stays */
    CHECK(!AW_SummonHitNote(&kept,0,1) && kept==CRAB);
    CHECK(!AW_SummonHitNote(NULL,RAT,1));
    /* the player's record: dropped when the one it names is gone, dead, in no fight or out of range (1553-1588) */
    CHECK(AW_SummonHitKept(1,1,0,1,1,1,1,1));            /* the player himself is in no fight: kept */
    CHECK(!AW_SummonHitKept(1,1,0,1,0,1,1,1));
    CHECK(!AW_SummonHitKept(1,1,0,1,1,0,1,1));
    CHECK(!AW_SummonHitKept(1,1,0,1,1,1,0,1));
    CHECK(!AW_SummonHitKept(1,1,0,1,1,1,1,0));
    /* an NPC's own record: dropped when it is dead, in no fight or out of range (1580-1585) */
    CHECK(AW_SummonHitKept(0,1,1,1,1,1,0,0));
    CHECK(!AW_SummonHitKept(0,0,1,1,1,1,1,1));
    CHECK(!AW_SummonHitKept(0,1,0,1,1,1,1,1));
    CHECK(!AW_SummonHitKept(0,1,1,0,1,1,1,1));
    CHECK(!AW_SummonHitKept(0,1,1,1,0,1,1,1));
    CHECK(!AW_SummonHitKept(0,1,1,1,1,0,1,1));
}

/* combat.cpp 783-804: three friendly blows, the fourth turns it; none counts while it fights */
static void friendly_hits(void){
    unsigned char hits=0;
    CHECK(AW_SummonFriendlyHit(1,&hits) && hits==0);
    CHECK(AW_SummonFriendlyHit(0,&hits) && hits==1);
    CHECK(AW_SummonFriendlyHit(0,&hits) && hits==2);
    CHECK(AW_SummonFriendlyHit(0,&hits) && hits==3);
    CHECK(!AW_SummonFriendlyHit(0,&hits) && hits==4);
    CHECK(!AW_SummonFriendlyHit(0,&hits) && hits==5);
    hits=255;CHECK(!AW_SummonFriendlyHit(0,&hits) && hits==255);
}

/* a fight as the engine plays it: the player's scamp, a crab and a rat. The crab's blow on the player is kept, the scamp
 * fights the crab at once; the crab dies, the record goes, the scamp stays; the rat is struck by the player: the scamp
 * fights the rat */
static void a_fight(void){
    unsigned long player_hit=0,foe;aw_summon_view_t v;
    CHECK(AW_SummonHitNote(&player_hit,CRAB,1));          /* the crab fights the player and its blow reaches him */
    v=view(SCAMP,PLAYER,player_hit,0);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==CRAB);
    v.fights=CRAB;                                        /* it fights the crab now */
    CHECK(!AW_SummonHitNote(&player_hit,RAT,1) && player_hit==CRAB);   /* the rat's blow: the crab's record stays */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY);
    if(!AW_SummonHitKept(1,1,0,1,1,0,1,1))player_hit=0;   /* the crab dies */
    CHECK(player_hit==0);
    v=view(SCAMP,PLAYER,player_hit,0);                    /* its fight ended with the crab */
    CHECK(foe_of(&v,&foe)==AW_SUMMON_STAY && foe==0);
    CHECK(AW_SummonHitNote(&player_hit,RAT,1));           /* the player strikes the rat */
    v=view(SCAMP,PLAYER,player_hit,0);
    CHECK(foe_of(&v,&foe)==AW_SUMMON_AT_ONCE && foe==RAT);
}

int main(void){
    player_summon();
    npc_summon();
    hit_records();
    friendly_hits();
    a_fight();
    printf("summon rules: %d checks\n",checks);
    return 0;
}
