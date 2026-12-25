/* SPDX-License-Identifier: GPL-2.0-or-later
 * A summoned creature's side in a fight: whom it takes as its foe, the hit attempt records that decide it and the
 * player's friendly hits on it (aw_summon.h, SUMMONED-CREATURES-62, COMBAT-SUMMON-ALLY-62). Rules from OpenMW 0.53
 * apps/openmw/mwmechanics/actors.cpp 618-803 and 1553-1589, apps/openmw/mwclass/npc.cpp 699-712 and
 * apps/openmw/mwmechanics/combat.cpp 783-804 (read, not copied). No engine dependencies: host-tested
 * (tests/aga_summon_test.c). */
#include "aw_summon.h"

/* a foe it may take: someone, never the summon itself or its summoner */
static int takeable(const aw_summon_view_t *v,unsigned long who){
    return who && who!=v->summon && who!=v->summoner;
}
int AW_SummonFoe(const aw_summon_view_t *v,unsigned long *foe){
    *foe=0;
    /* dead, its summoner dead or gone, or calmed: nothing (actors.cpp 622-627, 648, 657-658) */
    if(!v->summon || !v->summoner || !v->summon_alive || !v->summoner_alive || v->calm)return AW_SUMMON_STAY;
    /* in a fight already: it keeps it (OpenMW would add the new one and fight the nearest) */
    if(v->fights)return AW_SUMMON_STAY;
    /* the summoner's hit attempt actor, at once (652-668) */
    if(takeable(v,v->hit)){*foe=v->hit;return AW_SUMMON_AT_ONCE;}
    /* one the summoner fights, on sight (670-673, 794-802) */
    if(takeable(v,v->target)){*foe=v->target;return AW_SUMMON_ON_SIGHT;}
    return AW_SUMMON_STAY;
}
int AW_SummonHitNote(unsigned long *kept,unsigned long other,int counts){
    if(!kept || *kept || !other || !counts)return 0;   /* the first one stays until it is dropped */
    *kept=other;
    return 1;
}
int AW_SummonHitKept(int owner_is_player,int owner_alive,int owner_fights,int owner_in_range,int other_here,
                     int other_alive,int other_fights,int other_in_range){
    if(!other_here || !other_alive)return 0;
    if(owner_is_player)return other_fights && other_in_range;      /* 1553-1561, 1586-1588 */
    return owner_alive && owner_fights && owner_in_range;         /* 1580-1585 */
}
int AW_SummonFriendlyHit(int summon_fights,unsigned char *hits){
    if(summon_fights)return 1;                                    /* 795-796: in a fight, every hit is friendly */
    if(*hits<255)(*hits)++;
    return *hits<AW_SUMMON_FRIENDLY_HITS;                         /* 797-799 */
}
/* GUARDS-FIGHT-EACH-OTHER-65 (aw_summon.h): the followers' rows */
int AW_SummonFollowerHit(aw_summon_follower_t *kept,int n,unsigned long ref,int num,int fights,int *count){
    aw_summon_follower_t *row=0;int i,friendly;
    if(count)*count=0;
    if(fights)return 1;                                           /* combat.cpp 795-796: friendly, not counted */
    if(!kept || n<=0 || !ref)return 0;
    for(i=0;i<n && !row;i++)if(kept[i].ref==ref)row=&kept[i];
    for(i=0;i<n && !row;i++)if(!kept[i].ref)row=&kept[i];
    if(!row){row=&kept[0];for(i=1;i<n;i++)if(kept[i].hits<row->hits)row=&kept[i];}
    if(row->ref!=ref){row->ref=ref;row->hits=0;row->fought=0;}
    row->num=(short)num;
    friendly=AW_SummonFriendlyHit(0,&row->hits);                  /* creaturestats.cpp 287-290, combat.cpp 797-799 */
    if(count)*count=row->hits;
    return friendly;
}
void AW_SummonFollowerLook(aw_summon_follower_t *row,int fights){
    if(!row || !row->ref)return;
    if(!fights && row->fought)row->hits=0;                        /* aisequence.cpp 86-89, 258-262 */
    row->fought=(unsigned char)(fights!=0);
    if(!row->hits && !row->fought){row->ref=0;row->num=0;}
}
