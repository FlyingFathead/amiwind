/* SPDX-License-Identifier: GPL-2.0-or-later
 * Exercise the real load path against the supplied character and spell tables.
 * The map server and renderer are the save-file harness's stand-ins. */
#define main save_file_main
#define AW_HORS_TEST 1
#include "aga_save_file_test.c"
#undef main
#include "aw_actorstate.h"
#include "aw_mappath.h"
#include "aw_pcstanding.h"
static unsigned char *table_data;
static long table_size;
static int table_read(void *ctx,uint32_t from,void *out,uint32_t n){
    if(from>(uint32_t)table_size || n>(uint32_t)table_size-from)return 1;
    memcpy(out,table_data+from,n);return 0;
}
static int spell_row(const char *name){
    int i;char id[64];
    for(i=0;i<AW_ActorSpellCount();i++)
        if(AW_ActorSpellId(i,id,sizeof(id)) && !strcasecmp(id,name))return i;
    return -1;
}
static int accept_book=1;
static int gear_spells(const unsigned char *block,int n){
    return AW_ActorPresetSpells(block,accept_book?n:n-1,spell_row);
}
static unsigned be16(const unsigned char *p){return (p[0]<<8)|p[1];}
static void full_actors(const unsigned char *block,int n){
    int prefix=10+4*be16(block+8),made,at;
    assert(prefix<n && AW_ActorStateImport(block,prefix));
    assert(AW_ActorDeadCount(AW_ActorFind("dagoth_ur_1"))==1);
    assert(AW_ActorDeadCount(AW_ActorFind("dagoth_ur_2"))==1);
    assert(AW_ActorDeadCount(AW_ActorFind("heart_akulakhan"))==1);
    at=prefix+12+38*block[prefix+5]+(block[prefix+4]==2?8:0);
    assert(AW_StandingImport(block+prefix,at-prefix));
    assert(AW_StandingRank("Blades")==5 && AW_StandingRank("Thieves Guild")==3);
    assert(!memcmp(block+at,"AWKT",4));
    at+=6+(be16(block+at+4)+7)/8;
    made=AW_MadeImport(block+at,n-at);assert(made>0);at+=made;
    assert(AW_ActorPlayerSpellsImport(block+at,AW_ActorPlayerSpellsBytes(block+at,n-at)));
}
static void sheet(void){
    static const short attributes[]={100,75,85,81,88,100,56,41};
    static const short skills[]={60,54,100,83,85,100,100,28,81,19,41,54,20,8,48,12,42,42,45,48,100,49,54,6,52,52,13};
    int i,count=0;
    assert(aw_character.level==40 && !memcmp(aw_character.attributes,attributes,sizeof(attributes)));
    assert(!memcmp(aw_character.skills,skills,sizeof(skills)));
    assert(aw_character.current[0]==429.299957275390625f && aw_character.maximum[0]==aw_character.current[0]);
    assert(aw_character.current[1]==75 && aw_character.maximum[1]==75);
    assert(aw_character.current[2]==239.72503662109375f && aw_character.maximum[2]==366);
    assert(AW_ItemCount(&aw_state)==214 && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==10427);
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(aw_state.inventory.equipped[i][0])count++;
    assert(count==15 && !strcmp(aw_state.inventory.equipped[16],"longsword_umbra_unique"));
    assert(!strcmp(aw_state.inventory.equipped[6],"wraithguard"));
    /* the Ring of Azura is carried (the worn rings are the Hortator's and a thief's) */
    assert(AW_StateGet(&aw_state,AW_ITEM,"ring of azura")==1);
    for(i=0;i<AW_INVENTORY_SLOTS;i++)assert(strcmp(aw_state.inventory.equipped[i],"ring of azura"));
    assert(aw_character.level_progress==7);
    i=AW_ItemIndex(&aw_state,"wraithguard");
    assert(i>=0 && fabs(AW_ITEM_ROW(&aw_state,i)->condition-.7825)<.00001);
    assert(AW_MadeSpellCount()==14 && AW_ActorPlayer()->nspells==61);
    assert(AW_ActorHasSpell(AW_ActorPlayer(),spell_row("almsivi intervention")));
}
static unsigned char *read_all(const char *path,long *size){
    FILE *f=fopen(path,"rb");unsigned char *p;
    assert(f && !fseek(f,0,SEEK_END));*size=ftell(f);rewind(f);
    p=malloc(*size);assert(p && fread(p,1,*size,f)==(size_t)*size && !fclose(f));return p;
}
int main(int argc,char **argv){
    long n;int i;int32_t value;unsigned char *catalog;FILE *f;
    aw_actorstate_io_t io={table_read,NULL};
    setvbuf(stdout,NULL,_IONBF,0);assert(argc==6);setup();aw_chim_world=1;hors_path=argv[1];hors_id1=argv[5];
    catalog=read_all(argv[2],&n);aw_race_count=0;assert(AW_CharacterDecode(catalog,n));free(catalog);
    table_data=read_all(argv[3],&table_size);assert(AW_ActorStateOpen(table_data,table_size,&io));
    f=fopen(argv[4],"rb");assert(f && fread(content_id,1,32,f)==32 && !fclose(f));
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    aw_preset_spells=gear_spells;aw_save_actors_import=full_actors;
    VectorSet(player.v.origin,42,50,60);
    assert(AW_LedgerValueSet(&aw_ledger,AW_LEDGER_QUESTS,AW_LedgerNameHash("sample"),30));
    accept_book=0;assert(!AW_SaveHorsPreset(1));
    assert(aw_character.level==1 && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
    accept_book=1;
    for(i=0;i<2;i++){
        assert(AW_SaveHorsPreset(1));sheet();
        assert(!loading && world.profile==2 && !strcmp(aw_story.name,"Synthetic"));
        assert(!strcmp(sv.name,"balmora") && player.v.origin[0]==42 && player.v.origin[1]==50 && player.v.origin[2]==60);
        assert(AW_LedgerValue(&aw_ledger,AW_LEDGER_QUESTS,AW_LedgerNameHash("sample"),&value) && value==30);
        assert(!AW_LedgerValue(&aw_ledger,AW_LEDGER_GLOBALS,AW_LedgerNameHash("HeartDestroyed"),&value));
        assert(AW_StandingRank("Blades")==-1);
        assert(!AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ready"));
        assert(!AW_ActorDeadCount(AW_ActorFind("dagoth_ur_1")));
    }
    /* HORS-SUPER-OVER-ENCUMBERED-78: the running game already holds the outfit fact; the full preset's mark goes into
     * the waiting load's own table and never there (aga_save_file_test.c live_get / live_set) */
    aw_state_fact_get=live_get;aw_state_fact_set=live_set;live_has_outfit=1;live_outfit_value=0;live_outfit_sets=0;
    assert(AW_SaveHorsPreset(0)==1 && loading && !strcmp(command,"map bmtyravel\n"));
    assert(inline_global(&pending.state,"amiwind:inventory:outfit")==1 && !live_outfit_sets && live_outfit_value==0);
    assert(!AW_SaveHorsPreset(1));strcpy(sv.name,"bmtyravel");AW_SaveSpawn();
    assert(!loading && !world.profile && !strcmp(aw_story.name,"Hors"));sheet();
    /* after the spawn: the mark is the game's own, so the spawn's bootstrap adds no second shirt, pants and shoes
     * (the item count stays the save's, checked in sheet()); the old fact was never written */
    assert(inline_global(&aw_state,"amiwind:inventory:outfit")==1 && !live_outfit_sets && live_outfit_value==0);
    aw_state_fact_get=NULL;aw_state_fact_set=NULL;
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:inventory:outfit")==1);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days")==471);
    assert(AW_DebugUseWord() & (1U<<AW_DEBUG_USE_TELEPORT));
    assert(player.v.origin[0]==29.2281036376953125f && player.v.origin[1]==205.958465576171875f);
    assert(player.v.origin[2]==18.375f && fabs(cl.viewangles[1]-283.1145)<.001);
    assert(AW_LedgerValue(&aw_ledger,AW_LEDGER_GLOBALS,AW_LedgerNameHash("HeartDestroyed"),&value) && value==1);
    assert(AW_LedgerValue(&aw_ledger,AW_LEDGER_QUESTS,AW_LedgerNameHash("c3_destroydagoth"),&value) && value==50);
    assert(AW_LedgerActor(&aw_ledger,197602,0)->dead);
    assert(AW_LedgerActor(&aw_ledger,258093,0)->cleared && AW_LedgerActor(&aw_ledger,262014,0)->cleared);
    printf("Hors super / supergear ok. Yaw %.6f\n",cl.viewangles[1]);return 0;
}
