/* SPDX-License-Identifier: GPL-2.0-or-later
 * AREA-CHANGE-MEMORY-64 (the area change rule: every area change frees the old area; nothing is kept across it but the
 * player's kept parts). Run on the real code: the hunk and the LRU cache of zone.c (included whole), the loaded-model
 * table of model.c (its static base, Mod_ClearAll, Mod_FindName, Mod_ForName, Mod_Extradata; model_table_slice.c) and
 * host.c Host_ClearMemory (host_clear_slice.c), both cut by tests/test_area_change_cache.py as
 * tests/test_fp_arms_map_change.py cuts them. The model loader is the test's own (model.c Mod_LoadModel's rule for an
 * alias model: in the cache = present, no read): a model read from its file is a cache block of its size filled with
 * its own bytes, and every read is counted by name. Each area is a world on the low hunk (the map's BSP) and the alias
 * models it precaches, drawn every frame (Mod_Extradata, as the alias drawer fetches them). The player's two kept parts
 * (the arms, aw_view.c part_pin) are pinned at the start and claimed again after every flush by name, as sv_main.c
 * SV_SpawnServer does (AW_ViewPartsKeep). Synthetic names and sizes only.
 * (a) A town (8 models of 40,000 bytes), then a door into a room (4 people of 90,000 bytes): right after the area
 *     change no block of the town's models is in the cache (it holds the kept parts and nothing else), the room's
 *     people are each read once over 30 frames, and the kept parts are untouched (pinned, in the same place, their bytes
 *     whole, never read again).
 * (b) 12 door cycles, town, room, town, room: at every visit the cache's bytes, its blocks, its largest free piece and
 *     the hunk's marks are those of the first visit to that area, and every visit reads each of its models once.
 * Fails on the engine before: Mod_ClearAll kept every alias model's block (only the gallery's were freed), so after the
 * door the town's models were still in the cache beside the room's, and the next visit found the other area's
 * leftovers (and read its own models from what was left of them). */
#include <assert.h>
#include "../engine/aga/src/zone.c"
/* Diagnostic logs (aw_log.c); without a bound switch they are written live. */
#include "../engine/aga/src/aw_log.c"
#include "aw_tryalloc.h"

#define HEAP_BYTES	(2*1024*1024)
#define STARTUP_BYTES	65536
#define PART_BYTES	20000
#define TOWN_BYTES	40000
#define PERSON_BYTES	90000
#define TOWN_WORLD	500000
#define ROOM_WORLD	300000
#define FRAMES		30
#define CYCLES		12

static union {long double align;byte bytes[HEAP_BYTES];} arena;

/* ---- the engine's state and the stand-ins the real pieces ask ---- */
client_state_t cl;
client_static_t cls;
server_t sv;
int host_hunklevel;
void Q_memset(void *p,int c,int n){memset(p,c,n);}
void Q_memcpy(void *d,void *s,int n){memcpy(d,s,n);}
void Q_strncpy(char *d,char *s,int n){strncpy(d,s,n);}
void Q_strcpy(char *d,char *s){strcpy(d,s);}
void Con_Printf(char *fmt,...){(void)fmt;}
void Con_DPrintf(char *fmt,...){(void)fmt;}
void Cmd_AddCommand(char *name,xcommand_t fn){(void)name;(void)fn;}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);assert(0 && "Sys_Error");}
void Host_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);assert(0 && "Host_Error");}
static void AW_LoadAudioTick(void){}
/* host.c Host_ClearMemory's other calls: the efrags, the scenery and harvest tables, the surface cache, the hands' and
 * the NPCs' level models (each frees only what it holds; none holds a block here) */
void R_ClearEfrags(qboolean release_pages){(void)release_pages;}
void AW_SceneryClear(void){}
void AW_HarvestClear(void){}
void D_FlushCaches(void){}
void AW_HandModelsReset(void){}
void AW_NpcLodReset(void){}

/* ---- the reads, by name ---- */
#define NAMES 32
static char read_name[NAMES][MAX_QPATH];
static int read_count[NAMES],read_names,reads_total;
static int *reads_of(const char *name){
    int i;
    for(i=0;i<read_names;i++)if(!strcmp(read_name[i],name))return &read_count[i];
    assert(read_names<NAMES);
    strcpy(read_name[read_names],name);read_count[read_names]=0;
    return &read_count[read_names++];
}
static int model_size(const char *name){
    return !strncmp(name,"progs/parts/",12)?PART_BYTES:!strncmp(name,"progs/town/",11)?TOWN_BYTES:PERSON_BYTES;
}
static int seed_of(const char *name){
    unsigned s=0;
    for(;*name;name++)s=s*31u+(unsigned char)*name;
    return (int)(s&255u);
}

/* ---- the real model table ---- */
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"
/* a model read from its file (model.c Mod_LoadModel's rule for an alias model: in the cache = present, no read) */
model_t *Mod_LoadModel(model_t *mod,qboolean crash){
    byte *p;int i,n,seed;
    (void)crash;
    if(mod->type==mod_alias && Cache_Check(&mod->cache)){mod->needload=NL_PRESENT;return mod;}
    n=model_size(mod->name);seed=seed_of(mod->name);
    p=Cache_Alloc(&mod->cache,n,mod->name);
    assert(p);
    for(i=0;i<n;i++)p[i]=(byte)(seed+i*7);
    mod->type=mod_alias;mod->needload=NL_PRESENT;
    (*reads_of(mod->name))++;reads_total++;
    return mod;
}
static int whole(model_t *m){
    const byte *p=m->cache.data;int i,n=model_size(m->name),seed=seed_of(m->name);
    if(!p)return 0;
    for(i=0;i<n;i++)if(p[i]!=(byte)(seed+i*7))return 0;
    return 1;
}

/* ---- the real flush ---- */
#include "host_clear_slice.c"

/* ---- the areas ---- */
static char *town_models[8]={"progs/town/guard.mdl","progs/town/trader.mdl","progs/town/fisher.mdl","progs/town/crab.mdl",
                             "progs/town/rat.mdl","progs/town/pilgrim.mdl","progs/town/scout.mdl","progs/town/smith.mdl"};
static char *room_people[4]={"progs/room/arrille.mdl","progs/room/elone.mdl","progs/room/guard.mdl","progs/room/drunk.mdl"};
static char *part_names[2]={"progs/parts/arm_l.mdl","progs/parts/arm_r.mdl"};
static model_t *parts[2];
static void *part_at[2];
static unsigned long pinned_start;

/* a model's block is pinned (read off its header, as zone.c Cache_Pinned does) */
static int is_pinned(const model_t *m){return m->cache.data && CACHE_PINNED((cache_system_t *)m->cache.data-1);}
/* the cache's blocks in all, and those pinned */
static int blocks(int pinned_only){
    cache_system_t *cs;int n=0;
    for(cs=cache_head.next;cs!=&cache_head;cs=cs->next)if(!pinned_only || CACHE_PINNED(cs))n++;
    return n;
}
static void reset(void){
    memset(arena.bytes,0,sizeof arena.bytes);hunk_base=arena.bytes;hunk_size=HEAP_BYTES;
    hunk_low_used=hunk_high_used=0;hunk_tempactive=false;hunk_tempmark=0;mainzone=NULL;
    memset(&cache_head,0,sizeof cache_head);Cache_Init();
    aw_cache_bytes=aw_cache_peak=0;aw_cache_pinned_bytes=0;aw_cache_preserve_free=0;AW_HeapAuditBegin();
    mod_numknown=0;memset(mod_known,0,sizeof(mod_known));read_names=reads_total=0;
    /* what the start-up keeps on the low hunk; every map is freed back to it (host.c host_hunklevel) */
    Hunk_AllocName(STARTUP_BYTES,"startup");host_hunklevel=Hunk_LowMark();
    /* the player's arms, assembled before the first map and kept (aw_view.c part_pin) */
    parts[0]=Mod_ForName(part_names[0],true);Cache_Pin(&parts[0]->cache,1);
    parts[1]=Mod_ForName(part_names[1],true);Cache_Pin(&parts[1]->cache,1);
    part_at[0]=parts[0]->cache.data;part_at[1]=parts[1]->cache.data;
    pinned_start=aw_cache_pinned_bytes;
    assert(pinned_start>=2*PART_BYTES && blocks(1)==2);
}
/* sv_main.c SV_SpawnServer's first steps: the flush, then the kept arms claim their slots by name (AW_ViewPartsKeep) */
static void area_change(void){
    int i;
    Host_ClearMemory();
    for(i=0;i<2;i++){parts[i]=Mod_ForName(part_names[i],false);assert(parts[i] && Mod_Extradata(parts[i]));
                     Cache_Pin(&parts[i]->cache,1);}
}
static void parts_untouched(void){
    int i;
    for(i=0;i<2;i++){
        assert(is_pinned(parts[i]) && parts[i]->cache.data==part_at[i] && whole(parts[i]));
        assert(*reads_of(part_names[i])==1);   /* read once, at the start */
    }
    assert(aw_cache_pinned_bytes==pinned_start && blocks(1)==2);
}
/* one visit: the world on the low hunk, its models precached, then FRAMES frames that draw each of them */
static void visit(int room,model_t **models){
    char **names=room?room_people:town_models;int i,n=room?4:8,frame;
    Hunk_AllocName(room?ROOM_WORLD:TOWN_WORLD,room?"tradehouse":"seyda");
    for(i=0;i<n;i++)models[i]=Mod_ForName(names[i],true);
    for(frame=0;frame<FRAMES;frame++){
        for(i=0;i<n;i++){
            assert(Mod_Extradata(models[i]) && whole(models[i]));
        }
        assert(Mod_Extradata(parts[0]) && Mod_Extradata(parts[1]));   /* the arms drawn too */
    }
}

/* (a) town, then a door into a room */
static void town_to_room(void){
    model_t *town[8],*room[4];int i;
    reset();
    area_change();visit(0,town);
    assert(blocks(0)==10 && blocks(1)==2);
    /* the door: the area change, before the room loads a byte */
    area_change();
    printf("town to room: after the area change %d cache blocks (%d pinned), %lu bytes (%lu pinned)\n",
           blocks(0),blocks(1),(unsigned long)aw_cache_bytes,aw_cache_pinned_bytes);
    for(i=0;i<8;i++)assert(!town[i]->cache.data);   /* no block of the town's models remains */
    assert(blocks(0)==2 && blocks(1)==2 && aw_cache_bytes==aw_cache_pinned_bytes);
    parts_untouched();
    visit(1,room);
    for(i=0;i<4;i++)assert(*reads_of(room_people[i])==1);   /* the room's people read once over FRAMES frames */
    parts_untouched();
    printf("town to room: the room's people read once each over %d frames; kept parts untouched\n",FRAMES);
}

/* (b) door cycles: every visit is the first visit again */
typedef struct {unsigned long cache_bytes,pinned;int blocks,largest,low,high,reads;} visit_state_t;
static int same(const visit_state_t *a,const visit_state_t *b){
    return a->cache_bytes==b->cache_bytes && a->pinned==b->pinned && a->blocks==b->blocks && a->largest==b->largest &&
           a->low==b->low && a->high==b->high && a->reads==b->reads;
}
static void door_cycles(void){
    model_t *models[8];visit_state_t first[2],now;int cycle,area,before;
    reset();
    for(cycle=0;cycle<CYCLES;cycle++){
        for(area=0;area<2;area++){
            area_change();
            before=reads_total;
            visit(area,models);
            now.cache_bytes=aw_cache_bytes;now.pinned=aw_cache_pinned_bytes;now.blocks=blocks(0);
            now.largest=Cache_LargestFree();now.low=Hunk_LowMark();now.high=Hunk_HighMark();
            now.reads=reads_total-before;
            if(!cycle){
                first[area]=now;
                printf("door cycles: %s visit: %lu cache bytes (%lu pinned) in %d blocks, largest free %d, hunk low %d "
                       "high %d, %d reads\n",area?"room":"town",now.cache_bytes,now.pinned,now.blocks,now.largest,now.low,
                       now.high,now.reads);
            }
            else if(!same(&now,&first[area])){
                printf("door cycles: cycle %d %s: %lu cache bytes in %d blocks, largest free %d, hunk low %d high %d, "
                       "%d reads; the first visit: %lu bytes in %d blocks, largest free %d, low %d high %d, %d reads\n",
                       cycle,area?"room":"town",now.cache_bytes,now.blocks,now.largest,now.low,now.high,now.reads,
                       first[area].cache_bytes,first[area].blocks,first[area].largest,first[area].low,first[area].high,
                       first[area].reads);
                assert(!"a visit differs from the first visit to its area");
            }
            assert(now.reads==(area?4:8));   /* each of its models read once, every visit */
            parts_untouched();
        }
    }
    printf("door cycles: %d cycles, every visit as the first; the kept parts untouched\n",CYCLES);
}

/* no argument: both; "a" or "b": that one alone (to see each fail on the engine before) */
int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);
    memset(&cl,0,sizeof(cl));memset(&cls,0,sizeof(cls));memset(&sv,0,sizeof(sv));
    if(argc<2 || !strcmp(argv[1],"a"))town_to_room();
    if(argc<2 || !strcmp(argv[1],"b"))door_cycles();
    printf("area-change-cache: the previous area's models freed at the area change; counts back to the start at every visit\n");
    return 0;
}
