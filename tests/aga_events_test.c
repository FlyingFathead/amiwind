/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg events' hooks in the pure modules (DBG-GAME-EVENT-LINES-73; engine/aga/src/aw_events.h): the player's item
 * counts (aw_state.c item_set, the one place every count change passes) and the standing (aw_pcstanding.c). Each hook
 * is NULL by default and the game is the same with it or without it; while bound it is told every real change once,
 * with the right id, before and after, and nothing that is no change: the same count again, a refused remove, a copy of
 * the state, the save decoder's raw rows, the standing's import. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_state.h"
#include "aw_pcstanding.h"
#include "aw_save.h"
aw_race_t aw_races[16];aw_class_t aw_classes[32];aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;

static int item_calls;static char item_id[64];static int32_t item_before,item_after;
static void on_item(const char *id,int32_t before,int32_t after){
    item_calls++;strncpy(item_id,id,sizeof(item_id)-1);item_id[sizeof(item_id)-1]=0;item_before=before;item_after=after;
}
static int st_calls,st_what,st_before,st_after;static char st_faction[40];
static void on_standing(int what,const char *faction,int before,int after){
    st_calls++;st_what=what;st_before=before;st_after=after;strcpy(st_faction,faction?faction:"-");
}
#define ITEM(n,id,b,a) do{assert(item_calls==(n));assert(!strcmp(item_id,(id)));assert(item_before==(b));assert(item_after==(a));}while(0)
#define STANDING(n,w,f,b,a) do{assert(st_calls==(n));assert(st_what==(w));assert(!strcmp(st_faction,(f)));\
    assert(st_before==(b));assert(st_after==(a));}while(0)

static void items(void){
    static aw_state_t other;
    AW_StateReset();
    /* off (the default): nothing told, the counts as always */
    assert(aw_item_count_changed==NULL);
    assert(AW_ItemAdd(&aw_state,"Ring_Keley",1) && AW_StateGet(&aw_state,AW_ITEM,"ring_keley")==1);
    assert(item_calls==0);
    aw_item_count_changed=on_item;
    /* a new kind, more of it, less of it, the last one gone: the folded id, the count before and after */
    assert(AW_ItemAdd(&aw_state,"Gold_001",25));ITEM(1,"gold_001",0,25);
    assert(AW_ItemAdd(&aw_state,"gold_001",10));ITEM(2,"gold_001",25,35);
    assert(AW_ItemAdd(&aw_state,"gold_001",-5));ITEM(3,"gold_001",35,30);
    assert(AW_ItemAdd(&aw_state,"ring_keley",-1));ITEM(4,"ring_keley",1,0);
    assert(AW_StateGet(&aw_state,AW_ITEM,"ring_keley")==0);
    /* the same count again, a refused remove, a raw row of the save decoder, another state: no line */
    assert(AW_StateSet(&aw_state,AW_ITEM,"gold_001",30));assert(item_calls==4);
    assert(!AW_ItemAdd(&aw_state,"gold_001",-100));assert(item_calls==4);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==30);
    assert(AW_ItemAppend(&aw_state,"misc_skooma",3));assert(item_calls==4);
    memset(&other,0,sizeof(other));
    assert(AW_ItemAdd(&other,"iron_dagger",2));assert(item_calls==4);
    AW_ItemsFree(&other);
    /* a set straight to a count (the scripts' AddItem / RemoveItem through AW_StateSet) */
    assert(AW_StateSet(&aw_state,AW_ITEM,"Iron_Dagger",2));ITEM(5,"iron_dagger",0,2);
    /* unbound again: told nothing more, the counts unchanged by the hook */
    aw_item_count_changed=NULL;
    assert(AW_ItemAdd(&aw_state,"iron_dagger",1) && AW_StateGet(&aw_state,AW_ITEM,"iron_dagger")==3);
    assert(item_calls==5);
    AW_StateReset();
}
static void standing(void){
    unsigned char block[2048];int n;
    AW_StandingReset();
    assert(aw_standing_changed==NULL);
    AW_StandingSetCrime(10);assert(st_calls==0 && AW_StandingCrime()==10);
    aw_standing_changed=on_standing;
    AW_StandingSetCrime(40);STANDING(1,AW_STANDING_BOUNTY,"-",10,40);
    AW_StandingSetCrime(40);assert(st_calls==1);
    AW_StandingModCrime(-100);STANDING(2,AW_STANDING_BOUNTY,"-",40,0);
    AW_StandingModCrime(-5);assert(st_calls==2);
    AW_StandingSetReputation(300);STANDING(3,AW_STANDING_REPUTATION,"-",0,255);
    AW_StandingJoin("Fighters Guild");STANDING(4,AW_STANDING_RANK,"Fighters Guild",-1,0);
    AW_StandingJoin("fighters guild");assert(st_calls==4);
    AW_StandingRaise("fighters guild");STANDING(5,AW_STANDING_RANK,"Fighters Guild",0,1);
    AW_StandingSetFactionReputation("FIGHTERS GUILD",5);STANDING(6,AW_STANDING_FACTION_REPUTATION,"Fighters Guild",0,5);
    AW_StandingSetFactionReputation("Fighters Guild",5);assert(st_calls==6);
    AW_StandingSetExpelled("Fighters Guild",1);STANDING(7,AW_STANDING_EXPELLED,"Fighters Guild",0,1);
    AW_StandingLower("Fighters Guild");STANDING(8,AW_STANDING_RANK,"Fighters Guild",1,0);
    /* below rank 0: the member leaves and the expelled mark goes, two lines */
    AW_StandingLower("Fighters Guild");STANDING(10,AW_STANDING_EXPELLED,"Fighters Guild",1,0);
    assert(AW_StandingRank("Fighters Guild")==-1 && !AW_StandingExpelled("Fighters Guild"));
    AW_StandingLower("Fighters Guild");assert(st_calls==10);           /* not a member: nothing */
    AW_StandingRaise("Mages Guild");STANDING(11,AW_STANDING_RANK,"Mages Guild",-1,0);
    /* the save's import and the reset change the standing without a line */
    n=AW_StandingExport(block,sizeof(block));assert(n>0);
    AW_StandingReset();assert(st_calls==11);
    assert(AW_StandingImport(block,n));assert(st_calls==11);
    assert(AW_StandingRank("mages guild")==0 && AW_StandingReputation()==255);
    aw_standing_changed=NULL;
    AW_StandingSetCrime(5);assert(st_calls==11 && AW_StandingCrime()==5);
    AW_StandingReset();
}
int main(void){
    items();
    standing();
    printf("aga_events_test: item and standing hooks ok\n");
    return 0;
}
