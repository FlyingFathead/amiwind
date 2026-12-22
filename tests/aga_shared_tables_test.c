/* SPDX-License-Identifier: GPL-2.0-or-later
 * ENGINE-STATIC-BUFFER-AUDIT-75: the maps' names, titles and save IDs and the towns' rows, which the engine keeps in one
 * unit (aw_maps.c, AW_SHARED_TABLES), against the same functions with their tables in the asking unit, as they were
 * (tests/aga_shared_tables_own.c): every number from below the first to past the last of each list, every save ID and the
 * gaps between the ranges, every name back to its ID, names that are none, every field of every town. */
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include "aw_maps.h"
#include "aw_town.h"
#include "aga_shared_tables_test.h"
static const tables_t shared_tables={TABLES};

static long compared;
static void name_the_same(const char *name){
    int k;
    for(k=0;k<3;k++)assert(own_tables.of_name[k](name)==shared_tables.of_name[k](name));
    for(k=0;k<2;k++)assert(own_tables.town_of[k](name)==shared_tables.town_of[k](name));
    compared+=5;
}
static void number_the_same(int n){
    int k;
    for(k=0;k<13;k++){
        const char *own=own_tables.by_number[k](n),*shared=shared_tables.by_number[k](n);
        assert(own && shared && !strcmp(own,shared));
        assert(own!=shared || !own[0]);   /* two tables indeed: the comparison is none otherwise */
    }
    assert(own_tables.number_of(n)==shared_tables.number_of(n));
    compared+=14;
}
int main(void){
    static const char *const none[]={"","ri","ri0123456789","ri012345678","rizzzzzzzzzz","RI5B8154939F","seyda ","Seyda","se","prison1",
        "vf4096","vf0000","vf4095","vf000","vf00000","vf00a0","sl3839","sl3840","sl0000","mh0255","mh0256","bm000","bm063","bm064",
        "va000","xx000","mi5b8154939f7ac","mi5b8154939f7aa","start","vivec_arena","vivec_arena2","Vivec, Arena"};
    static const int far[]={INT_MIN,INT_MIN+1,-70000,-1,INT_MAX,INT_MAX-1,1<<20};
    char kept[64];int id,i,named=0,rooms=0;
    /* the numbers of the lists and the save IDs are asked alike: each list's own range lies inside this one */
    for(id=-20;id<AW_LAYER_ROOM_END+20;id++){
        number_the_same(id);
        strcpy(kept,AW_MapName(id));   /* an open-world map's name stands until the next call */
        name_the_same(kept);
        if(kept[0] && AW_MapId(kept)==id)named++;
    }
    for(i=0;i<(int)(sizeof(far)/sizeof(far[0]));i++)number_the_same(far[i]);
    for(i=0;i<(int)(sizeof(none)/sizeof(none[0]));i++)name_the_same(none[i]);
    /* a name of every list leads back to its save ID */
    assert(AW_MapId("prison")==0 && AW_MapId("seyda")==1 && AW_MapId("vf0000")==AW_MAP_COUNT);
    assert(AW_MapId(AW_InteriorMapName(1))==AW_INTERIOR_MAP_BASE+1 && AW_MapId(AW_TownExtraName(0))==AW_TOWN_MAP_BASE);
    assert(AW_MapId(AW_TownInteriorName(AW_TOWN_INTERIOR_COUNT-1))==AW_TOWN_INTERIOR_BASE+AW_TOWN_INTERIOR_COUNT-1);
    for(i=0;i<AW_ROOM_BATCH_COUNT;i++)rooms+=AW_RoomBatchName(i)[0]!=0;
    for(i=0;i<AW_TRIBUNAL_ROOM_COUNT;i++)rooms+=AW_TribunalRoomName(i)[0]!=0;
    for(i=0;i<AW_BLOODMOON_ROOM_COUNT;i++)rooms+=AW_BloodmoonRoomName(i)[0]!=0;
    for(i=AW_ROOM_BATCH_COUNT-1;i>=0 && !AW_RoomBatchName(i)[0];)i--;         /* an empty slot: no name, no way back */
    assert(i>0 && AW_MapId(AW_RoomBatchName(i))==AW_ROOM_BATCH_BASE+i);
    for(i=AW_TRIBUNAL_ROOM_COUNT-1;i>=0 && !AW_TribunalRoomName(i)[0];)i--;
    assert(i<0 || AW_MapId(AW_TribunalRoomName(i))==AW_TRIBUNAL_ROOM_BASE+i);
    for(i=AW_BLOODMOON_ROOM_COUNT-1;i>=0 && !AW_BloodmoonRoomName(i)[0];)i--;
    assert(i<0 || AW_MapId(AW_BloodmoonRoomName(i))==AW_BLOODMOON_ROOM_BASE+i);
    assert(named==AW_MAP_COUNT+8192+AW_INTERIOR_MAP_COUNT+AW_TOWN_EXTRA_COUNT+AW_TOWN_INTERIOR_COUNT+rooms);
    for(i=-2;i<AW_TOWN_COUNT+2;i++){
        const aw_town_t *own=own_tables.town(i),*shared=shared_tables.town(i);
        assert(!own==!shared && !own==(i<0 || i>=AW_TOWN_COUNT));
        if(!own)continue;
        assert(own!=shared);
        assert(!strcmp(own->name,shared->name) && !strcmp(own->title,shared->title) && !strcmp(own->prefix,shared->prefix));
        assert(!strcmp(own->regions,shared->regions) && !strcmp(own->travel_npc,shared->travel_npc));
        assert(!strcmp(own->travel_target,shared->travel_target));
        assert(own->region_cap==shared->region_cap && own->draw_distance==shared->draw_distance);
        assert(own->world_slot==shared->world_slot && own->flags==shared->flags);
        assert(own->travel_return==shared->travel_return && own->handoff==shared->handoff);
        assert(!memcmp(own->origin,shared->origin,sizeof(own->origin)) && !memcmp(own->core,shared->core,sizeof(own->core)));
        name_the_same(own->name);
        for(id=0;id<1000;id++){sprintf(kept,"%.2s%03d",own->prefix,id);name_the_same(kept);}
        assert(AW_TownFind(shared->name)==i);
    }
    printf("%ld answers the same, %d names lead back to their save ID\n",compared,named);
    return 0;
}
