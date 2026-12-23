/* SPDX-License-Identifier: GPL-3.0-only
 * A save written by the v0.0.71 release's codec loads in this build, whole, and saves again to the very same bytes
 * (SAVE-STATE-FIXED-CAPS-66; the save contract's rule 7, old saves keep loading; tests/test_save_old_build.py).
 * One synthetic game, built the same way in both modes, holding every section a long game's save has: the character
 * and story, 40 kinds of item and one instance (features 2, 512, 16384), 300 packed actor rows (8192), 300 change
 * entries (8), an actor block (16), the world change list with object rows, moved objects, drops, container deltas,
 * stolen pairs, ranks, values, facts, locals, global scripts, actors, their records, refill stamps, idents and the
 * content files (32), the dated journal (128) and the explored map (4096).
 *   write FILE   the game's save; run once against the v0.0.71 release tree's sources (0978884, the commit of the
 *                release image); its bytes are kept as hex text in tests/saves/v0.0.71-codec.json, whose SHA-256 the
 *                Python test pins
 *   check FILE   this tree's codec reads FILE: every part is as built; the loaded game encoded again gives FILE's
 *                bytes; and this tree's writer gives them too for the same game (no form changed for it)
 * Synthetic data only (no game data).
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "aw_story.h"
#include "aw_save.h"
#include "aw_maps.h"
#include "aw_ledger.h"
#include "aw_jhist.h"
#include "aw_mapfog.h"
aw_race_t aw_races[16];aw_class_t aw_classes[32];aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;
static aw_save_t save,loaded;
static aw_changes_t changes,back,again;
static aw_ledger_t list,got;
static aw_jhist_t hist,hist_back;
static unsigned char one[AW_SAVE_MAX_BYTES],two[AW_SAVE_MAX_BYTES],file[AW_SAVE_MAX_BYTES];
static unsigned char block[4000];

#define ROWS 300
#define ENTRIES 300
#define OBJECTS 400
#define DROPS 50
#define ACTORS 100
#define RECORD_BYTES 182
#define JOURNAL 200

/* the change entries: a list of v0.0.72 grows from the heap (SAVE-CHANGE-ENTRIES-FIXED-TABLES-72), the v0.0.71 list
 * was a fixed table */
#ifdef AW_SAVE_CHANGES_MAX
static aw_change_t *entry_add(aw_changes_t *c,uint32_t key){return AW_SaveChangeAdd(c,key);}
#else
static aw_change_t *entry_add(aw_changes_t *c,uint32_t key)
{
    aw_change_t *e=&c->entry[c->count++];memset(e,0,sizeof(*e));e->key=key;return e;
}
#endif
static int32_t cell(int x,int y){return (int32_t)(((uint32_t)(x&0xffff)<<16)|(uint32_t)(y&0xffff));}
static void game(void)
{
    int i,k;char id[48];
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    memset(&save,0,sizeof(save));
    save.sequence=7;save.profile=0x1234;strcpy(save.scene,"seyda");strcpy(save.story.name,"Player");
    save.story.stage=AW_STAGE_RELEASED;save.story.ship_disabled=1;save.story.captain=-1;
    save.character.valid=1;save.character.level=12;save.character.hair=1;
    save.position[0]=100;save.position[1]=-200;save.position[2]=30;save.angles[1]=90;
    assert(AW_StateSet(&save.state,AW_GLOBAL,"CharGenState",-1));
    /* 40 kinds of item (feature 512), a damaged sword among three (an instance, feature 16384) */
    for(i=0;i<40;i++){sprintf(id,"item_%02d",i);assert(AW_ItemAdd(&save.state,id,i%5+1));}
    assert(AW_ItemAdd(&save.state,"iron_sword",3));
    save.state.inventory.initialized=1;
    assert(AW_ItemInstMake(&save.state,AW_ItemIndex(&save.state,"iron_sword"),1,AW_ITEM_CONDITION,0.25f,0,0)>=0);
    /* 300 packed actor rows, greetings only (feature 8192) */
    assert(AW_SaveActorsReserve(&save,ROWS));memset(save.actors,0,sizeof(aw_saved_actor_t)*ROWS);
    for(i=0;i<ROWS;i++){
        aw_saved_actor_t *a=&save.actors[save.actor_count++];
        a->reference=2000+(uint32_t)i;a->scene=(unsigned short)AW_MapLogicalId("seyda");a->fields=AW_ROW_GREET;
        a->hello_count=1+i%3;a->hello_done=i&1;a->manual_count=i%4;
    }
    /* 300 change entries in key order: actors alive at the save (feature 8) */
    memset(&changes,0,sizeof(changes));
    for(i=0;i<ENTRIES;i++){
        aw_change_t *e=entry_add(&changes,(uint32_t)(5000+i*3));assert(e);
        e->flags=AW_CHANGE_MOVED|(i%5==0?AW_CHANGE_DEAD:0)|(i%7==0?AW_CHANGE_FIGHT:0);
        e->where=cell(i%9-4,i%11-5);e->position[0]=(float)i;e->position[1]=-(float)i;e->position[2]=16;
        e->yaw=(float)(i%360);e->health=(float)(10+i%90);e->hours=(float)(100+i);
    }
    /* the actor block's bytes (feature 16; the codec carries them as they are) */
    for(i=0;i<(int)sizeof(block);i++)block[i]=(unsigned char)(i*31+7);
    changes.actors=block;changes.actor_bytes=changes.actor_capacity=(int)sizeof(block);
    /* the world change list (feature 32) */
    AW_LedgerClear(&list);
    for(i=0;i<OBJECTS-DROPS;i++){
        uint32_t key=(uint32_t)(10000+i*37);aw_ledger_row_t *r=AW_LedgerPut(&list,key);assert(r);
        r->fields=(uint8_t)(i%5==0?AW_LEDGER_MOVED:i%5==1?AW_LEDGER_TAKEN:i%5==2?AW_LEDGER_DISABLED:i%5==3?AW_LEDGER_LOCK:AW_LEDGER_OPEN);
        if(r->fields&AW_LEDGER_LOCK){r->lock=(uint8_t)(i%101);r->last_lock=r->lock;}
        if(i%7==0 && (r->fields&AW_LEDGER_TAKEN))r->fields|=AW_LEDGER_STOLEN;
        AW_LedgerSetPlace(&list,r,i%3?AW_AT_CELL:AW_AT_ROOM,i%3?cell(i%20-10,(i/20)%20-10):(int32_t)(i%50+1));
        if(r->fields&AW_LEDGER_MOVED){aw_ledger_extra_t *x=AW_LedgerExtra(&list,r);assert(x);
            x->position[0]=(float)i;x->position[1]=-(float)i;x->position[2]=100;x->yaw=(float)(i%360);}
        assert(AW_LedgerIdentSet(&list,key,(uint32_t)(0x9e3779b9U*(key+1))|1U));
    }
    for(i=0;i<DROPS;i++){
        uint32_t key=AW_LEDGER_PLAYER|(uint32_t)(i+1);aw_ledger_row_t *r=AW_LedgerPut(&list,key);aw_ledger_extra_t *x;assert(r);
        r->fields=(uint8_t)(AW_LEDGER_DROPPED|(i%3?0:AW_LEDGER_CONDITION));
        AW_LedgerSetPlace(&list,r,AW_AT_CELL,cell(i%20-10,(i/20)%20-10));
        x=AW_LedgerExtra(&list,r);assert(x);x->position[0]=(float)i;x->position[2]=50;x->count=(int32_t)(i%5+1);
        sprintf(x->item,"misc_drop_%03d",i);if(r->fields&AW_LEDGER_CONDITION)x->condition=0.5f;
    }
    for(i=0;i<10;i++){sprintf(id,"stolen_item_%02d",i);assert(AW_LedgerStolenAdd(&list,id,i%2?"owner_npc":"owner_faction",i%2?0:1,i%3+1)>0);}
    for(i=0;i<20;i++)for(k=0;k<3;k++){
        sprintf(id,"ingred_%02d",k);assert(AW_LedgerContentAdd(&list,(uint32_t)(500000+i*11),id,k==0?-2:k==1?3:-1)!=0);}
    for(i=0;i<5;i++)assert(AW_LedgerRankSet(&list,(uint32_t)(700000+i*13),i%10));
    for(i=0;i<143;i++){sprintf(id,"global_%03d",i);assert(AW_LedgerValueSet(&list,AW_LEDGER_GLOBALS,AW_LedgerNameHash(id),i*7+1));}
    for(i=0;i<50;i++){sprintf(id,"quest_%03d",i);assert(AW_LedgerValueSet(&list,AW_LEDGER_QUESTS,AW_LedgerNameHash(id),(i%10+1)*10));}
    for(i=0;i<100;i++){sprintf(id,"topic_%04d",i);assert(AW_LedgerValueSet(&list,AW_LEDGER_TOPICS,AW_LedgerNameHash(id),1));}
    for(i=0;i<20;i++)assert(AW_LedgerValueSet(&list,AW_LEDGER_DISPOSITIONS,(uint32_t)(800000+i*3),i%100));
    for(i=0;i<5;i++){sprintf(id,"amiwind:fact:%02d",i);assert(AW_LedgerFactSet(&list,id,i+1));}
    for(i=0;i<200;i++)assert(AW_LedgerLocalSet(&list,0,(uint32_t)(10000+i*37),(uint32_t)(0x1000+i%30),i%30,i%4,i+1));
    for(i=0;i<10;i++){
        assert(AW_LedgerScriptSet(&list,(uint32_t)(0x5000+i),i,i%2));
        assert(AW_LedgerLocalSet(&list,1,(uint32_t)(0x5000+i),(uint32_t)(0x5000+i),i,0,i+100));
    }
    for(i=0;i<ACTORS;i++){
        uint32_t key=(uint32_t)(300000+i*5);aw_ledger_actor_t *a=AW_LedgerActor(&list,key,1);assert(a);
        if(i%3==0){a->dead=1;a->died=100.0f+(float)i;if(i%6==0)a->cleared=1;}
        else{a->moved=1;a->origin[0]=(float)i;a->origin[1]=1;a->origin[2]=2;a->angles[1]=(float)(i%360);
             a->health=30+(float)(i%40);a->hours=200.0f+(float)i;a->room=i%2?0:(int32_t)(i%500+1);}
        if(i%4==1)a->fight=1;
        if(i%50==2)a->pick=(uint16_t)(2+i%100);
        assert(AW_LedgerIdentSet(&list,key,(uint32_t)(0x85ebca6bU*(key+1))|1U));
    }
    {static unsigned char records[12+ACTORS*RECORD_BYTES];
     memset(records,0,sizeof(records));memcpy(records,"AWAR",4);records[4]=1;records[11]=(unsigned char)ACTORS;
     for(i=12;i<(int)sizeof(records);i++)records[i]=(unsigned char)(i*13);
     assert(AW_LedgerRecordsSet(&list,records,(int)sizeof(records)));}
    for(i=0;i<50;i++)assert(AW_LedgerRespawnPlace(&list,i%2?AW_AT_CELL:AW_AT_ROOM,i%2?cell(i%40-20,(i/40)%40-20):(int32_t)(i+1),3000.0f,4)==1);
    {static aw_ledger_file_t files[3];
     memset(files,0,sizeof(files));
     for(i=0;i<3;i++){files[i].index=(uint8_t)i;files[i].references=100000U*(uint32_t)(i+1);memset(files[i].digest,0x11*(i+1),8);
         strcpy(files[i].name,i==0?"Morrowind.esm":i==1?"Tribunal.esm":"Bloodmoon.esm");}
     AW_LedgerFilesSet(&list,files,3);}
    assert(list.refused==0);
    changes.ledger=&list;
    /* the dated journal (feature 128) */
    AW_JHistClear(&hist);
    for(i=0;i<JOURNAL;i++)assert(AW_JHistAdd(&hist,(uint32_t)(0x7000+i/4),(i%4+1)*10,i/25,1000*(i%86))==2);
    changes.journal=&hist;
    /* the explored map (feature 4096): 120 land cells walked over, 12 rooms. MAP-LOCAL-NORTH: each room explored from its
     * centre and from four places 48 units off it, the same squares (the 52 within 384 units of the centre) whether a
     * reveal reaches 384 units (v0.0.71's reach, which wrote the fixture from the centre alone) or 348.16 (OpenMW's, since
     * v0.0.76): the four reach the 20 squares between the two and none beyond 384 */
    AW_MapFogReset();
    {int cx,cy,gx,gy,k;char name[16];static const float mins[2]={0,0},maxs[2]={1600,1600},
     at[5][2]={{800,800},{848,800},{752,800},{800,848},{800,752}};
     for(cy=0;cy<10;cy++)for(cx=0;cx<12;cx++)for(gy=0;gy<8;gy+=3)for(gx=0;gx<8;gx+=3)
         AW_MapFogReveal(cx*8192.0f+gx*1024+512,cy*8192.0f+gy*1024+512);
     for(i=0;i<12;i++){sprintf(name,"ri%010d",i);for(k=0;k<5;k++)AW_MapFogRoomReveal(name,at[k][0],at[k][1],mins,maxs);}}
    changes.explored=1;
}
int main(int argc,char **argv)
{
    int n,m,i,size;FILE *f;
    assert(argc==3);
    aw_save_rows_form=0;
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    aw_save_journal_encode=AW_JHistEncode;aw_save_journal_decode=AW_JHistDecode;
    aw_save_explored_encode=AW_MapFogExport;
    game();
    n=AW_SaveEncodeChanges(one,sizeof(one),&save,&changes);assert(n>0);
    if(!strcmp(argv[1],"write")){
        assert((f=fopen(argv[2],"wb")) && fwrite(one,1,(size_t)n,f)==(size_t)n && !fclose(f));
        printf("written %d bytes\n",n);
        return 0;
    }
    assert(!strcmp(argv[1],"check"));
#ifndef AW_SAVE_CHANGES_MAX
    (void)m;(void)i;(void)size;(void)file;(void)two;(void)again;(void)got;(void)hist_back;(void)loaded;(void)back;
    assert(!"the check runs in a tree of v0.0.72 or later");
    return 1;
#else
    assert((f=fopen(argv[2],"rb")));size=(int)fread(file,1,sizeof(file),f);fclose(f);
    assert(size>12 && !memcmp(file,"AWS4",4));
    /* this tree's writer: the same bytes for the same game (no form of these parts changed) */
    assert(n==size && !memcmp(one,file,(size_t)n));
    /* this tree's reader: every part back */
    memset(&back,0,sizeof(back));back.take=1;back.explored=1;back.ledger=&got;back.journal=&hist_back;
    AW_LedgerClear(&got);AW_JHistClear(&hist_back);
    assert(AW_SaveDecodeChanges(file,size,&loaded,&back));
    assert(loaded.sequence==7 && loaded.profile==0x1234 && !strcmp(loaded.scene,"seyda") && loaded.character.level==12);
    assert(AW_ItemCount(&loaded.state)==41 && AW_StateGet(&loaded.state,AW_ITEM,"iron_sword")==3);
    for(i=0;i<40;i++){char id[16];sprintf(id,"item_%02d",i);assert(AW_StateGet(&loaded.state,AW_ITEM,id)==i%5+1);}
    assert(AW_ItemInstCount(&loaded.state)==1 && AW_ItemInst(&loaded.state,0)->condition==0.25f);
    assert(loaded.actor_count==ROWS);
    for(i=0;i<ROWS;i++)assert(loaded.actors[i].reference==2000+(uint32_t)i && loaded.actors[i].hello_count==1+i%3 &&
                              loaded.actors[i].manual_count==i%4 && loaded.actors[i].hello_done==(i&1));
    assert(back.count==ENTRIES);
    for(i=0;i<ENTRIES;i++)assert(!memcmp(&back.entry[i],&changes.entry[i],sizeof(aw_change_t)));
    assert(back.actor_bytes==(int)sizeof(block) && !memcmp(back.actors,block,sizeof(block)));
    assert(got.count==list.count && got.actor_count==list.actor_count && got.local_count==list.local_count &&
           got.script_count==list.script_count && got.content_count==list.content_count && got.stolen_count==list.stolen_count &&
           got.stamp_count==list.stamp_count && got.ident_count==list.ident_count && got.records_bytes==list.records_bytes &&
           got.file_count==3 && got.extras==list.extras);
    for(i=0;i<AW_LEDGER_TABLES;i++)assert(got.value_count[i]==list.value_count[i]);
    assert(hist_back.count==JOURNAL && !memcmp(hist_back.entry,hist.entry,sizeof(hist.entry[0])*JOURNAL));
    m=AW_MapFogExport(two,sizeof(two));assert(m>0 && back.explored_bytes==m && !memcmp(back.explored_data,two,(size_t)m));
    /* the loaded game saved again by this tree: the very same bytes */
    AW_MapFogReset();assert(AW_MapFogImport(back.explored_data,back.explored_bytes)==back.explored_bytes);
    memset(&again,0,sizeof(again));
    again.entry=back.entry;again.count=back.count;again.capacity=back.capacity;
    again.actors=back.actors;again.actor_bytes=again.actor_capacity=back.actor_bytes;
    again.ledger=&got;again.journal=&hist_back;again.explored=1;
    m=AW_SaveEncodeChanges(two,sizeof(two),&loaded,&again);
    assert(m==size && !memcmp(two,file,(size_t)size));
    printf("v0.0.71 save: %d bytes, every part back, saved again to the same bytes (rows %d, entries %d, list rows %d, "
           "actors %d, locals %d, journal %d, explored %d bytes)\n",size,loaded.actor_count,back.count,got.count,
           got.actor_count,got.local_count,hist_back.count,back.explored_bytes);
    AW_SaveChangesFree(&back);AW_SaveRelease(&loaded);AW_SaveActorsFree(&save);AW_ItemsFree(&save.state);
    AW_SaveChangesClear(&changes);
    AW_LedgerClear(&list);AW_LedgerClear(&got);AW_JHistClear(&hist);AW_JHistClear(&hist_back);AW_MapFogReset();
    return 0;
#endif
}
