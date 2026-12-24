/* SPDX-License-Identifier: GPL-2.0-or-later
 * Residents drawn from parts (NPC-PARTS-RUNTIME-59, docs/MODULAR_NPCS.md "Stage: residents from parts"): the player's
 * assembled body (aw_view.c parts_ready, aw_player_parts.c) generalised to any resident. The builder writes each
 * resident's recipe (AWNP1: race, sex, head, hair, the worn items) into the small table of the place it stands in
 * (view/npc_parts/<key>.awnb, one per exterior cell and per room, held only while that place is loaded: see the
 * tables below); the parts library and the body recipe (progs/parts/, view/parts.txt) are the player's. A resident's
 * parts are assembled once, when it is first drawn (several residents per body recipe read), and kept in a small table by its id; per
 * frame only its entity is copied once per part, every part at the resident's own table frame and placement.
 * The resident's fused model stays its server model (collision, items, animation, the head): only its drawing is
 * replaced, and only when the fused model is on a table of the very frames the parts' table has (the table itself, or
 * a view of it: a woman of the human races is drawn on "progs/humanoid.awsk|f", her parts on progs/humanoid.awsk;
 * AW_BodyTablesShareFrames, v0.0.72). aw_npc_parts 0 = every resident fused, the previous way. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_skel.h"
#include "aw_player_parts.h"
#include "aw_npc_body.h"
#include "aw_npc_face.h"
#include "aw_tryalloc.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define NP_CACHE 96          /* residents' assembled parts kept (by id) */
#define NP_ENTS 384          /* part entities drawn in one frame */
#define NP_PER_FRAME 12      /* assemblies in one frame at most (each reads nothing more: one read per frame) */

typedef struct {
    char id[AW_PARTS_ID];
    int state;               /* 0 unused, 1 parts, -1 none (the fused model draws) */
    int count;
    float weight, height;
    model_t *models[AW_PARTS_MAX];
    char paths[AW_PARTS_MAX][AW_PARTS_PATH];
    const aw_skel_table_t *table;
    unsigned used;
} np_entry_t;

/* off by default (the fused models), not saved; dbg camera npcs on/off (aw_view.c): no cvar or command of its own,
 * the resident registry budget (tests/resident_registry_budget.json) */
static int npc_parts_on=0;
/* ENGINE-STATIC-BUFFER-AUDIT-75: the assembled residents' table is taken when residents from parts are switched on (dbg
 * camera npcs on) and given back when they are switched off; NULL while off. It was a static table, 96 entries of
 * 952 bytes = 91,392 bytes of .bss for the whole game (the m68k build's objects, nm), for a method off by default and
 * not saved. Only the code that runs while it is on reads it (assemble, AW_NpcPartsUpdate past its off test); the
 * rest asks for it. Without the memory the switch says so and the residents stay fused. ents[] stays static: the
 * part entities are drawn from it every frame and other code keeps pointers into it while they are listed. */
static np_entry_t *cache;
static unsigned clock_tick;
static entity_t ents[NP_ENTS];
static entity_t *ent_original[NP_ENTS];   /* the client entity each of ours draws in place of (or beside) */
/* NPC-STRIP-ALL-72: a character-creation person's copy (AW_BODY_NP_FRAMES): its face (np_faces + 1, 0 none) and its
 * composed model's slot (the race's scale) */
static struct {unsigned char face,slot;} ent_face[NP_ENTS];
static struct {entity_t *at;entity_t *original;} swapped[NP_ENTS];
static int ent_count,swap_count,ent_list_start;
/* aw_talkpack.c aw_talk_original (NPC-TALK-MOUTH-STILL-69 under method 2): the client entity a copy of ours is drawn
 * for, so a body drawn from parts speaks with its entity's voice (the speech tracks know the client's numbers only);
 * NULL for any other entity */
static const entity_t *original_of(const entity_t *e)
{
    return e>=ents && e<ents+ent_count?ent_original[e-ents]:NULL;
}
static int last_actors,last_parts,last_fused,last_skipped,built,refused,no_file;
static double last_ms,build_ms;

/* our entities out of the list again (the guard torch does the same: a paused renderer reuses its list) */
static void restore_list(void)
{
    int i,j,n=0;
    for(j=0;j<swap_count;j++)
        for(i=0;i<cl_numvisedicts;i++)
            if(cl_visedicts[i]==swapped[j].at){cl_visedicts[i]=swapped[j].original;break;}
    for(i=0;i<cl_numvisedicts;i++){
        entity_t *e=cl_visedicts[i];
        if(e>=ents && e<ents+NP_ENTS)continue;
        cl_visedicts[n++]=e;
    }
    for(i=0;i<ent_count;i++)ent_face[i].face=0;
    cl_numvisedicts=n;swap_count=ent_count=0;(void)ent_list_start;
}

extern model_t *(*aw_npc_were_model)(int entity);   /* aw_npc_lod.c, set by aw_view.c (NPC-WEREWOLF-NO-MODEL-66) */
static edict_t *resident_of(entity_t *ent)
{
    uintptr_t ptr=(uintptr_t)ent,base=(uintptr_t)cl_entities,offset;int index;edict_t *e;
    if(ptr<base)return NULL;
    offset=ptr-base;
    if(offset%sizeof(entity_t) || offset/sizeof(entity_t)>=MAX_EDICTS)return NULL;
    index=(int)(offset/sizeof(entity_t));if(index<=0 || index>=sv.num_edicts)return NULL;
    e=EDICT_NUM(index);
    /* a person or creature, or a body placed dead at the start (NPC-STRIP-ALL-72: one rule for every body; it draws
     * at its parts' death pose, AW_BodyDrawFrame) */
    if(e->free || !e->v.classname ||
       (strcmp(pr_strings+e->v.classname,"aw_npc") && strcmp(pr_strings+e->v.classname,"aw_corpse")))return NULL;
    /* NPC-WEREWOLF-NO-MODEL-66: a resident a script turned is drawn as the werewolf (aw_view.c), not from its parts */
    if(aw_npc_were_model && aw_npc_were_model(index))return NULL;
    return e;
}

static np_entry_t *find(const char *id)
{
    int i;
    for(i=0;i<NP_CACHE;i++)if(cache[i].state && !Q_strcasecmp(cache[i].id,(char *)id))return &cache[i];
    return NULL;
}

static np_entry_t *slot_for(const char *id)
{
    int i,best=0;
    for(i=0;i<NP_CACHE;i++){
        if(!cache[i].state){best=i;break;}
        if(cache[i].used<cache[best].used)best=i;
    }
    memset(&cache[best],0,sizeof(cache[best]));
    Q_strncpy(cache[best].id,(char *)id,AW_PARTS_ID-1);
    return &cache[best];
}

/* The residents' recipes per place (BUILD-NPC-RECIPES-PER-CELL-59): one small table per exterior cell and per room
 * (binary, searched by id hash: the cells' in one pack, view/npc_parts/cells.awnp, whose index is held once read; a
 * room's in view/npc_parts/<map>.awnb), read with one read when the place's actors arrive (aw_actors.c: a cell's frame joining the streamer's
 * window, when its residents are queued; a room on entering it) and freed when the place goes; nothing island-wide is
 * held. The places in now are known even while residents from parts are off (no read then); turning them on reads
 * the tables of the places in now. A new map lets every table go. */
static aw_npc_tables_t tables;
static struct {char key[AW_PARTS_ID];int cell,cx,cy;} places[AW_NPC_TABLES];
static int n_places;
/* the exterior cells' pack (view/npc_parts/cells.awnp): its index read once and held, the file kept open (one seek and
 * one read per cell); state 0 not tried, 1 open, -1 none in this image */
static int pack_state;
static FILE *pack_file;
static long pack_base,pack_index_bytes;
static unsigned char *pack_index;

static int pack_open(void)
{
    unsigned char head[8];long n;
    if(pack_state)return pack_state>0;
    pack_state=-1;
    COM_FOpenFile("view/npc_parts/cells.awnp",&pack_file);
    if(!pack_file)return 0;
    pack_base=ftell(pack_file);
    if(fread(head,1,8,pack_file)!=8 || (n=AW_NpcPackIndexBytes(head))<8 ||
       !(pack_index=(unsigned char *)AW_TryMalloc((unsigned long)n))){fclose(pack_file);pack_file=NULL;return 0;}
    memcpy(pack_index,head,8);
    if(n>8 && fread(pack_index+8,1,(size_t)(n-8),pack_file)!=(size_t)(n-8)){
        free(pack_index);pack_index=NULL;fclose(pack_file);pack_file=NULL;return 0;}
    pack_index_bytes=n;pack_state=1;
    Con_Printf("Residents from parts: cells pack index in (%ld cells, %ld bytes).\n",(n-8)/12,n);
    return 1;
}
static char tables_map[64];
static unsigned long table_loads,table_frees,table_missing,table_read_bytes;
static double table_ms;

/* NPC-RECIPES-PER-AREA-59: the same tables on the shared per-area layout (id1/npc-parts.awa, tools/prepare_area_tables.py
 * build_recipes; the layout of areas.awa and npc-ambient.awa, the same area keys). Its index (12 bytes an area) and its
 * resident directory (8 bytes a resident) are held once read, the file kept open; an area's table costs one seek and
 * one read when the place changes (AW_AreaPlaceKeys: the room, or the 3 x 3 exterior cells, as the container and
 * Wander tables) or when a cell's residents arrive (the streamer's window, AW_NpcPartsCell), never in the middle of
 * play: a resident whose table is not in draws fused and waits for the next place change or arrival, where the
 * directory names its one area (a narrow load, counted). aw_npc_tables_areas 1 (the default, id1/default-game.cfg);
 * 0 = the earlier files (view/npc_parts/cells.awnp, <map>.awnb, dir.awnd), kept for the A/B. */
static cvar_t tables_areas_cvar={"aw_npc_tables_areas","1"};
/* NPC-PARTS-RUNTIME-59 (v0.0.72, the design note of 3 December 2026): the body's method, the build switch
 * --npc-body-method (tools/npc_body_recipes.py writes "aw_npc_body_method N" into default-game.cfg for any N but 1;
 * not saved): 2 (the default since v0.0.72-dev2) the fused model until what it wears changes, then its body from parts
 * composed into one model (step S3, bodies_update below); 1 the fused model of each character whatever is taken; 3
 * and 4 are not built (drawn as 1) */
static cvar_t body_method_cvar={"aw_npc_body_method","2"};
int AW_AreaPlaceKeys(unsigned long *keys,int max,unsigned long *generation);   /* aw_inventory.c */
static int awr_state;              /* 0 not tried, 1 open, -1 none in this image */
static FILE *awr_file;
static long awr_base,awr_length;
static unsigned char *awr_index,*awr_dir;
static unsigned long awr_areas,awr_dir_n;
static int areas_on;               /* the method the tables held now were read with */
static unsigned long area_now[9],area_gen;static int area_now_n,area_synced;
#define NP_PENDING 16
static char pending[NP_PENDING][AW_PARTS_ID];static int n_pending;
static unsigned long area_loads,area_misses,area_narrow,area_narrow_none;

static int awr_ready(void)
{
    unsigned char head[AW_NPC_AREA_HEAD];unsigned long dir_at;
    if(awr_state)return awr_state>0;
    awr_state=-1;
    awr_length=COM_FOpenFile("npc-parts.awa",&awr_file);
    if(!awr_file)return 0;
    awr_base=ftell(awr_file);
    if(fread(head,1,sizeof(head),awr_file)!=sizeof(head) ||
       !AW_NpcAreaHead(head,(unsigned long)awr_length,&awr_areas,&dir_at,&awr_dir_n) ||
       !(awr_index=(unsigned char *)AW_TryMalloc(awr_areas*12+1)) ||
       !(awr_dir=(unsigned char *)AW_TryMalloc(awr_dir_n*8+1)) ||
       fread(awr_index,1,awr_areas*12,awr_file)!=awr_areas*12 ||
       fread(awr_dir,1,awr_dir_n*8,awr_file)!=awr_dir_n*8){
        if(awr_index)free(awr_index);
        if(awr_dir)free(awr_dir);
        awr_index=awr_dir=NULL;fclose(awr_file);awr_file=NULL;
        Con_Printf("Residents from parts: npc-parts.awa is not a pack this engine reads; the earlier files answer.\n");
        return 0;
    }
    awr_state=1;
    Con_Printf("Residents from parts: area pack in (%lu areas, %lu residents; index %lu bytes, directory %lu bytes).\n",
        awr_areas,awr_dir_n,awr_areas*12,awr_dir_n*8);
    return 1;
}

/* area AT/SIZE of the pack into fresh memory (NULL: no read) */
static unsigned char *awr_read(unsigned long at,unsigned long size,int *bytes)
{
    unsigned char *text;
    if(size<12 || at+size>(unsigned long)awr_length || size>1024*1024ul)return NULL;
    if(!(text=(unsigned char *)AW_TryMalloc(size)))return NULL;
    if(fseek(awr_file,awr_base+(long)at,SEEK_SET) || fread(text,1,size,awr_file)!=size){free(text);return NULL;}
    *bytes=(int)size;
    return text;
}

static int areas_wanted(void){return tables_areas_cvar.value!=0 && awr_ready();}

/* the recently left places' tables and the narrow-loaded ones (narrow_find): kept while they fit, the oldest let go
 * first; a fixed small budget for now (NP_ASIDE tables, NP_ASIDE_BYTES), not yet sized from free memory */
#define NP_ASIDE 16
#define NP_ASIDE_BYTES 65536L
static aw_npc_tables_t aside;
static unsigned long table_reuses;

static void table_free_all(void)
{
    unsigned char *text;
    while((text=AW_NpcTablesPop(&tables,NULL))!=NULL){free(text);table_frees++;}
    while((text=AW_NpcTablesPop(&aside,NULL))!=NULL){free(text);table_frees++;}
}

static void place_out(const char *key);

/* a new map: every place of the last one goes */
static void tables_map_check(void)
{
    if(!strncmp(tables_map,sv.name,sizeof(tables_map)-1))return;
    Q_strncpy(tables_map,sv.name,sizeof(tables_map)-1);
    /* the keys name places island-wide (cell grid numbers, room map names): the last map's tables join the recently
     * left ones, so stepping out of a room and back in reads nothing */
    while(n_places)place_out(places[n_places-1].key);
    n_places=0;
}

/* forget the residents that found no recipe (their place's table was not in yet): they are looked up again */
static void forget_unfound(void)
{
    int i;
    for(i=0;cache && i<NP_CACHE;i++)if(cache[i].state<0)memset(&cache[i],0,sizeof(cache[i]));
}

/* one place's table into fresh memory (NULL when the place has none): a cell's from the pack with one seek and one
 * read, a room's from its own file with one read */
static unsigned char *table_read(const char *key,int cell,int cx,int cy,int *bytes)
{
    char path[MAX_QPATH];FILE *f=NULL;unsigned char *text;
    if(cell==2){       /* an area of npc-parts.awa ("a" + its key) */
        unsigned long akey,at,size;
        if(!awr_ready() || !AW_NpcAreaKeyOf(key,&akey) || !AW_NpcAreaFind(awr_index,awr_areas,akey,&at,&size,NULL))
            return NULL;
        return awr_read(at,size,bytes);
    }
    if(cell){
        unsigned long at,size;
        if(!pack_open() || !AW_NpcPackFind(pack_index,pack_index_bytes,cx,cy,&at,&size))return NULL;
        *bytes=(int)size;
        text=size>=12?(unsigned char *)AW_TryMalloc(size):NULL;
        if(!text || fseek(pack_file,pack_base+(long)at,SEEK_SET) || fread(text,1,size,pack_file)!=size){
            if(text)free(text);
            return NULL;
        }
        return text;
    }
    sprintf(path,"view/npc_parts/%.40s.awnb",key);
    *bytes=COM_FOpenFile(path,&f);
    if(!f)return NULL;
    text=*bytes>=12?(unsigned char *)AW_TryMalloc((unsigned long)*bytes):NULL;
    if(!text || fread(text,1,(size_t)*bytes,f)!=(size_t)*bytes){fclose(f);if(text)free(text);return NULL;}
    fclose(f);
    return text;
}

static void key_load(const char *key,int cell,int cx,int cy)
{
    int bytes=0,lines;unsigned char *text;double t0=Sys_FloatTime();
    if(AW_NpcTablesHas(&tables,key))return;
    {   /* a place left a moment ago: its table back from the recently left cache, no read */
        long kept;unsigned char *back=AW_NpcTablesDrop(&aside,key,&kept);
        if(back){
            if(AW_NpcTablesAdd(&tables,key,back,kept)!=1)free(back);
            else{table_reuses++;Con_Printf("Residents from parts: table %s in again from the recently left cache (%ld bytes, no read).\n",key,kept);}
            forget_unfound();return;
        }
    }
    /* no table: no resident of this place from parts, they keep their fused models */
    if(!(text=table_read(key,cell,cx,cy,&bytes))){table_missing++;return;}
    if(AW_NpcTablesAdd(&tables,key,text,bytes)!=1){free(text);table_missing++;return;}
    lines=AW_NpcTableCount(text,bytes);
    table_loads++;table_read_bytes+=bytes;if(cell==2)area_loads++;
    {double ms=(Sys_FloatTime()-t0)*1000;table_ms+=ms;
    Con_Printf("Residents from parts: table %s in (%d residents, %d bytes, %.1f ms); held %d tables, %ld bytes.\n",
        key,lines,bytes,ms,tables.count,tables.bytes);}
    forget_unfound();
}

/* A resident outside the places loaded now (a script moved it, it followed the player): the resident directory
 * (view/npc_parts/dir.awnd, id hash -> place, read once on the first such lookup) names its place, and only that
 * place's table is read, into the small cache of recently left places. Nothing
 * else is read or searched. */
static unsigned char *dir_data;
static long dir_bytes;
static int dir_state;
static unsigned long narrow_loads;

static int dir_open(void)
{
    FILE *f=NULL;int bytes;
    if(dir_state)return dir_state>0;
    dir_state=-1;
    bytes=COM_FOpenFile("view/npc_parts/dir.awnd",&f);
    if(!f)return 0;
    dir_data=bytes>=8?(unsigned char *)AW_TryMalloc((unsigned long)bytes):NULL;
    if(!dir_data || fread(dir_data,1,(size_t)bytes,f)!=(size_t)bytes || !AW_NpcDirCount(dir_data,bytes)){
        fclose(f);if(dir_data)free(dir_data);dir_data=NULL;return 0;}
    fclose(f);dir_bytes=bytes;dir_state=1;
    Con_Printf("Residents from parts: resident directory in (%d residents, %d bytes).\n",AW_NpcDirCount(dir_data,bytes),bytes);
    return 1;
}

static int narrow_find(const char *id,aw_parts_npc_t *out)
{
    char key[AW_PARTS_ID];int cell,cx=0,cy=0,bytes=0;unsigned char *text;double t0;
    if(AW_NpcTablesFind(&aside,id,out))return 1;
    if(!dir_open() || !AW_NpcDirFind(dir_data,dir_bytes,id,key,sizeof(key)) || AW_NpcTablesHas(&tables,key))return 0;
    t0=Sys_FloatTime();
    cell=AW_NpcCellOfKey(key,&cx,&cy);
    if(!(text=table_read(key,cell,cx,cy,&bytes)))return 0;
    while(aside.count && (aside.count>=NP_ASIDE || aside.bytes+bytes>NP_ASIDE_BYTES))
        free(AW_NpcTablesDrop(&aside,aside.t[0].key,NULL));
    if(AW_NpcTablesAdd(&aside,key,text,bytes)!=1){free(text);return 0;}
    narrow_loads++;table_read_bytes+=bytes;
    Con_Printf("Residents from parts: %s is outside the loaded places: table %s narrow-loaded (%d bytes, %.1f ms).\n",
        id,key,bytes,(Sys_FloatTime()-t0)*1000);
    return AW_NpcTablesFind(&aside,id,out);
}

/* the table key place P's table is held under by the method in use (*CELL: how table_read reads it); 0 = none: a room
 * under the area method (its table comes with the place, areas_sync) */
static int place_table(int p,char *key,int *cell)
{
    if(areas_on){
        if(!places[p].cell)return 0;
        AW_NpcAreaKeyName(AW_NpcAreaCellKey(places[p].cx,places[p].cy),key,AW_PARTS_ID);*cell=2;return 1;
    }
    Q_strncpy(key,places[p].key,AW_PARTS_ID-1);key[AW_PARTS_ID-1]=0;*cell=places[p].cell;
    return 1;
}

/* 1 while a place in now (an arrival, or under the area method the place's areas) still wants table KEY */
static int key_wanted(const char *key)
{
    char k[AW_PARTS_ID];int i,c;
    for(i=0;i<n_places;i++)if(place_table(i,k,&c) && !strcmp(k,key))return 1;
    if(areas_on)for(i=0;i<area_now_n;i++){AW_NpcAreaKeyName(area_now[i],k,sizeof(k));if(!strcmp(k,key))return 1;}
    return 0;
}

static void key_out(const char *key);

/* the residents that found no table under the area method, resolved by the directory: each its one area read into
 * the recently left cache (a narrow load). Called only at a place change or an arrival, never in play. */
static void pending_resolve(void)
{
    int i,bytes=0;char k[AW_PARTS_ID];unsigned char *text;double t0;
    if(!n_pending)return;
    for(i=0;i<n_pending;i++){
        long a=awr_state>0?AW_NpcAreaDirFind(awr_dir,awr_dir_n,pending[i]):-1;
        const unsigned char *e;unsigned long akey,at,size;
        if(a<0 || (unsigned long)a>=awr_areas){area_narrow_none++;continue;}
        e=awr_index+12*a;akey=(unsigned long)e[0]|(unsigned long)e[1]<<8|(unsigned long)e[2]<<16|(unsigned long)e[3]<<24;
        at=(unsigned long)e[4]|(unsigned long)e[5]<<8|(unsigned long)e[6]<<16|(unsigned long)e[7]<<24;
        size=(unsigned long)e[8]|(unsigned long)e[9]<<8|(unsigned long)e[10]<<16|(unsigned long)e[11]<<24;
        AW_NpcAreaKeyName(akey,k,sizeof(k));
        if(AW_NpcTablesHas(&tables,k) || AW_NpcTablesHas(&aside,k))continue;
        t0=Sys_FloatTime();
        if(!(text=awr_read(at,size,&bytes)))continue;
        while(aside.count && (aside.count>=NP_ASIDE || aside.bytes+bytes>NP_ASIDE_BYTES)){
            free(AW_NpcTablesDrop(&aside,aside.t[0].key,NULL));table_frees++;}
        if(AW_NpcTablesAdd(&aside,k,text,bytes)!=1){free(text);continue;}
        area_narrow++;table_read_bytes+=bytes;
        Con_Printf("Residents from parts: %s is outside the loaded areas: area %s narrow-loaded at the place change "
            "(%d bytes, %.1f ms).\n",pending[i],k,bytes,(Sys_FloatTime()-t0)*1000);
    }
    n_pending=0;
    forget_unfound();
}

/* a resident not in the tables held now under the area method: drawn fused, its area looked up at the next place
 * change or arrival (pending_resolve) */
static void pending_add(const char *id)
{
    int i;
    area_misses++;
    for(i=0;i<n_pending;i++)if(!Q_strcasecmp(pending[i],(char *)id))return;
    if(n_pending<NP_PENDING){Q_strncpy(pending[n_pending],(char *)id,AW_PARTS_ID-1);pending[n_pending][AW_PARTS_ID-1]=0;n_pending++;}
}

/* the place's areas (AW_AreaPlaceKeys: the room, or the 3 x 3 exterior cells) in step with the tables under the area
 * method: those that came in read (one seek and one read each, only areas the pack has), those gone let go unless an
 * arrival still wants them; FORCE: read again even when the place has not moved */
static void areas_sync(int force)
{
    unsigned long keys[9],gen,old[9],at,size;int n,i,j,n_old;char k[AW_PARTS_ID];
    if(!areas_on || !sv.active || (n=AW_AreaPlaceKeys(keys,9,&gen))<0)return;
    if(!force && area_synced && gen==area_gen)return;
    tables_map_check();
    n_old=area_now_n;memcpy(old,area_now,sizeof(old));
    memcpy(area_now,keys,sizeof(unsigned long)*(size_t)n);area_now_n=n;area_gen=gen;area_synced=1;
    if(!npc_parts_on)return;
    for(i=0;i<n_old;i++){
        for(j=0;j<n;j++)if(keys[j]==old[i])break;
        if(j<n)continue;
        AW_NpcAreaKeyName(old[i],k,sizeof(k));
        if(!key_wanted(k))key_out(k);
    }
    for(i=0;i<n;i++)
        if(AW_NpcAreaFind(awr_index,awr_areas,keys[i],&at,&size,NULL)){AW_NpcAreaKeyName(keys[i],k,sizeof(k));key_load(k,2,0,0);}
    pending_resolve();
}

/* every table of the places in now read by the method in use */
static void load_all(void)
{
    int i,c;char k[AW_PARTS_ID];
    for(i=0;i<n_places;i++)if(place_table(i,k,&c))key_load(k,c,places[i].cx,places[i].cy);
    areas_sync(1);
}

/* aw_npc_tables_areas changed (or first seen): the tables held go and the places' tables are read by the other method */
static void method_check(void)
{
    int want=areas_wanted();
    if(want==areas_on)return;
    table_free_all();forget_unfound();
    areas_on=want;area_synced=0;area_now_n=0;n_pending=0;
    Con_Printf("Residents from parts: recipe tables from %s.\n",areas_on?"the area pack (npc-parts.awa)":"the earlier files");
    if(npc_parts_on && sv.active)load_all();
}

static void place_in(const char *key,int cell,int cx,int cy)
{
    int i,c;char k[AW_PARTS_ID];
    if(!sv.active)return;
    tables_map_check();
    for(i=0;i<n_places;i++)if(!strcmp(places[i].key,key))break;
    if(i==n_places){
        if(n_places>=AW_NPC_TABLES)return;
        Q_strncpy(places[i].key,(char *)key,AW_PARTS_ID-1);places[i].cell=cell;places[i].cx=cx;places[i].cy=cy;n_places++;
    }
    if(npc_parts_on && place_table(i,k,&c))key_load(k,c,cx,cy);
    if(npc_parts_on && areas_on)pending_resolve();       /* an arrival: a moment the area method may read */
}

static void place_out(const char *key)
{
    int i,c;char k[AW_PARTS_ID];
    if(!sv.active)return;
    tables_map_check();
    Q_strncpy(k,(char *)key,AW_PARTS_ID-1);k[AW_PARTS_ID-1]=0;
    for(i=0;i<n_places;i++)if(!strcmp(places[i].key,key)){
        if(!place_table(i,k,&c))k[0]=0;
        if(i!=--n_places)places[i]=places[n_places];
        break;
    }
    if(k[0] && !key_wanted(k))key_out(k);
}

static void key_out(const char *key)
{
    long bytes=0;unsigned char *text;
    if((text=AW_NpcTablesDrop(&tables,key,&bytes))!=NULL){
        /* KEEP WHAT YOU CAN AFFORD: the left place's table goes into the small cache of recently left places (and of
         * narrow loads), the oldest let go first; coming back reads nothing */
        while(aside.count && (aside.count>=NP_ASIDE || aside.bytes+bytes>NP_ASIDE_BYTES)){
            free(AW_NpcTablesDrop(&aside,aside.t[0].key,NULL));table_frees++;}
        if(AW_NpcTablesAdd(&aside,key,text,bytes)!=1){free(text);table_frees++;}
        Con_Printf("Residents from parts: table %s out (%ld bytes, kept among %d recently left, %ld bytes); held %d "
            "tables, %ld bytes.\n",key,bytes,aside.count,aside.bytes,tables.count,tables.bytes);
    }
}

/* aw_actors.c: an exterior cell's actors arrive (IN 1) or go (IN 0) */
void AW_NpcPartsCell(int cx,int cy,int in)
{
    char key[AW_PARTS_ID];
    AW_NpcTableCellKey(cx,cy,key,sizeof(key));
    if(in)place_in(key,1,cx,cy);else place_out(key);
}

/* aw_actors.c: a room entered (its map name; the room's table goes with the map) */
void AW_NpcPartsRoom(const char *map)
{
    place_in(map,0,0,0);
}

/* the parts of the residents in NEEDS (ids), from the tables held now and one read of the body recipe */
static void assemble(const char *const *needs,int n)
{
    int mark=Hunk_LowMark(),i,j,size_body=0;byte *body_text;double t0=Sys_FloatTime();
    body_text=COM_LoadHunkFile("view/parts.txt");size_body=com_filesize;
    if(!body_text)no_file=1;
    for(i=0;i<n;i++){
        np_entry_t *e=slot_for(needs[i]);aw_parts_npc_t npc;aw_parts_body_t body;const char *items[AW_PARTS_ITEMS];
        e->state=-1;e->used=clock_tick;
        if(!body_text)continue;
        if(!AW_NpcTablesFind(&tables,needs[i],&npc)){
            /* the area method reads nothing here, in play: the cache, else the next place change or arrival */
            if(areas_on){if(!AW_NpcTablesFind(&aside,needs[i],&npc)){pending_add(needs[i]);continue;}}
            else if(!narrow_find(needs[i],&npc))continue;
        }
        for(j=0;j<npc.count;j++)items[j]=npc.items[j];
        if(!AW_PartsAssemble((const char *)body_text,size_body,npc.race,npc.female,npc.head,npc.hair,items,npc.count,&body) ||
           !(e->table=AW_SkelTableFor(body.table))){refused++;continue;}
        for(j=0;j<body.count;j++)strcpy(e->paths[j],body.model[j]);
        e->count=body.count;e->weight=body.weight;e->height=body.height;e->state=1;built++;
    }
    Hunk_FreeToLowMark(mark);
    build_ms+=(Sys_FloatTime()-t0)*1000;
}

/* the entry's part models loaded and in the cache (a reload here, outside the renderer, when the cache let one go) */
static int models_ready(np_entry_t *e)
{
    int i;
    for(i=0;i<e->count;i++){
        model_t *m=e->models[i];aliashdr_t *h;
        if(m && !strcmp(m->name,e->paths[i]) && !m->needload && Cache_Check(&m->cache))continue;
        m=Mod_ForName(e->paths[i],false);
        h=m && m->type==mod_alias?(aliashdr_t *)Mod_Extradata(m):NULL;
        if(!h || !h->aw_skel || !AW_BodyTablesShareFrames((const aw_skel_table_t *)h->aw_skel_table,e->table)){
            Con_Printf("Resident %s from parts: part %s not drawn (%s); the fused model draws.\n",e->id,e->paths[i],
                !m?"not in this image":!h?"not a model":"not on the parts' table");
            e->state=-1;refused++;return 0;
        }
        e->models[i]=m;
    }
    return 1;
}

/* ---- NPC-PARTS-RUNTIME-59 step S3 (v0.0.72): method 2 of the body (aw_npc_body.h) ----
 * aw_npc_body_method 2 (the build switch --npc-body-method 2, or a character's own line in id1/npc-body-methods.txt):
 * every character draws its fused model until its record loses an item its fused model wears (aw_actorstate.c
 * AW_ActorItemsTaken: a take from its body, a theft, a script's RemoveItem). Then its recipe (the area pack's table of
 * its area, one narrow read) gives race, sex, the record's own head and hair and the worn items; those still carried
 * are assembled from the player's parts (AW_PartsAssemble) and composed into one model (AW_BodyCompose), which draws in
 * place of the fused one at the same table frame (the fused model stays the server's: collision, animation, the held
 * items, the head). The parts are read a few a frame (NB_BUDGET_MS); the body draws fused until its model is in. Equal
 * bodies share one composed model; the old one goes when no body draws it. The composed model lives in the model cache
 * under its own path (AW_BODY_NAME_PREFIX), made again by the composer when the cache let it go (model.c
 * aw_alias_compose). Nothing is read or held while nothing is taken: one look at the record's change list when an actor
 * first shows (and again when its record changes), no table, no part. */
/* called by aw_mwhost.c and sv_main.c, which declare them themselves (no header a CHIM stage keys) */
int AW_NpcBodyWatching(void);
void AW_NpcBodyRecordChanged(edict_t *e);
void AW_NpcBodyServerReset(void);
unsigned long (*aw_npc_body_ref)(edict_t *e);          /* aw_mwhost.c: the actor's placed reference, 0 none */
int (*aw_npc_body_taken)(edict_t *e,const char *const *ids,int n,unsigned long *gone);  /* AW_ActorItemsTaken */
extern void *(*aw_alias_compose)(const char *name,int *bytes);   /* model.c */
extern const entity_t *(*aw_talk_original)(const entity_t *e);   /* aw_talkpack.c */
extern const aw_face_source_t *(*aw_talk_face_of)(const entity_t *e,float actor[3]);   /* aw_talkpack.c */
void *AW_AliasFileImage(const char *name,int *bytes);              /* model.c */
int AW_CombatSlotState(edict_t *e,float *health);   /* aw_combat.c: 0 not fighting, 1 fighting, 2 dead (a body placed dead too) */
/* the parts' table's final death pose (AW_BodyDrawFrame): its "death1" "stop" key, else that group's last frame; -1 none */
static int death_frame(const aw_skel_table_t *t)
{
    int g=t?AW_SkelGroup(t,"death1"):-1,f;aw_skel_group_t at;
    if(g<0)return -1;
    if((f=AW_SkelKeyFrame(t,g,"stop"))>=0)return f;
    AW_SkelGroupAt(t,g,&at);
    return (int)at.last;
}
#define NB_MODELS 16            /* composed bodies kept (each its model in the cache) */
#define NB_BUDGET_MS 40.0        /* part reads a frame */
#define NB_CHECKS 2              /* bodies assembled a frame */
typedef struct {
    unsigned long key;           /* 0: a free slot */
    char name[AW_BODY_NAME];     /* its composed model, or the first of a split body's two */
    char name2[AW_BODY_NAME];    /* NPC-STRIP-ALL-72: a body over the face cap, its second model (AW_BodySplit); "" none */
    int count,failed;
    int split;                   /* the parts of the first model, 0 one model (known once the parts are read) */
    char paths[AW_PARTS_MAX][AW_PARTS_PATH];
    float weight,height;
    const aw_skel_table_t *table;
    model_t *model,*model2;
    long bytes,bytes2;           /* its composed files (the loader's copy in the cache is the same size within a header) */
    unsigned used;
} nb_model_t;
static aw_body_set_t bodies;
static unsigned long seen_ref[MAX_EDICTS];   /* the reference each edict was last looked at with (0: look again) */
static nb_model_t composed[NB_MODELS];
static struct {int slot,next;unsigned char *image[AW_PARTS_MAX];int bytes[AW_PARTS_MAX];} job={-1,0,{0},{0}};
static unsigned long nb_checks,nb_taken,nb_made,nb_remade,nb_refused,nb_no_recipe,nb_released,nb_reads,nb_read_bytes,
                     nb_resets,nb_full,nb_unseen,nb_split;
static double nb_read_ms,nb_compose_ms,nb_compose_max,nb_load_ms;
static aw_body_compose_t nb_last;
static long nb_parts_bytes_last;
static int nb_drawn_last,nb_fused_last,nb_waiting_last,nb_split_last;
static const char *nb_refusal="none";
static int ov_state;static char *ov_text;static long ov_size;

/* the per-character methods (id1/npc-body-methods.txt, AWBM1), read once; 1 when the image has any */
static int overrides(void)
{
    FILE *f=NULL;int bytes;
    if(ov_state)return ov_state>0;
    ov_state=-1;
    bytes=COM_FOpenFile("npc-body-methods.txt",&f);
    if(!f)return 0;
    ov_text=bytes>5?(char *)AW_TryMalloc((unsigned long)bytes):NULL;
    if(!ov_text || fread(ov_text,1,(size_t)bytes,f)!=(size_t)bytes || memcmp(ov_text,"AWBM1",5)){
        fclose(f);if(ov_text)free(ov_text);ov_text=NULL;return 0;}
    fclose(f);ov_size=bytes;ov_state=1;
    Con_Printf("Bodies: the per-character methods in (%d bytes).\n",bytes);
    return 1;
}
/* the method of resident A drawn by ENT: its own line, else aw_npc_body_method; 2 or 1 (3 and 4 are not built) */
static int method_of(edict_t *a,entity_t *ent)
{
    int m=(int)body_method_cvar.value,own;eval_t *source;
    if(overrides()){
        source=GetEdictFieldValue(a,"aw_source_id");
        own=AW_BodyOverride(ov_text,ov_size,source && source->string?pr_strings+source->string:NULL,
                            ent && ent->model?ent->model->name:NULL);
        if(own)m=own;
    }
    return m==2?2:1;
}
/* 1 while any body may be drawn by method 2 (aw_mwhost.c asks it before telling a record's change) */
int AW_NpcBodyWatching(void){return body_method_cvar.value==2 || overrides();}

static void job_drop(void)
{
    int i;
    for(i=0;i<AW_PARTS_MAX;i++)if(job.image[i]){free(job.image[i]);job.image[i]=NULL;}
    job.slot=-1;job.next=0;
}
static void slot_release(int s)
{
    nb_model_t *c=&composed[s];
    if(job.slot==s)job_drop();
    if(c->model && !strcmp(c->model->name,c->name)){Mod_ReleaseAlias(c->model);nb_released++;}
    if(c->model2 && c->name2[0] && !strcmp(c->model2->name,c->name2)){Mod_ReleaseAlias(c->model2);nb_released++;}
    memset(c,0,sizeof(*c));
}
static void body_model_drop(aw_body_t *b)
{
    int old=b->model;
    b->model=-1;b->key=0;
    if(old>=0 && !AW_BodySetUsers(&bodies,old))slot_release(old);
}
static int slot_of_key(unsigned long key)
{
    int s;
    for(s=0;s<NB_MODELS;s++)if(composed[s].key==key)return s;
    return -1;
}
static int slot_new(unsigned long key,const aw_parts_body_t *body,const aw_skel_table_t *table)
{
    int i,s=-1;
    for(i=0;i<NB_MODELS && s<0;i++)if(!composed[i].key)s=i;
    for(i=0;i<NB_MODELS;i++)
        if(s<0 || composed[s].key)
            if(composed[i].key && !AW_BodySetUsers(&bodies,i) && (s<0 || composed[i].used<composed[s].used))s=i;
    if(s<0){nb_full++;return -1;}          /* every slot draws a body: this one stays fused */
    slot_release(s);
    composed[s].key=key;AW_BodyName(key,composed[s].name,AW_BODY_NAME);
    composed[s].count=body->count;
    for(i=0;i<body->count;i++)strcpy(composed[s].paths[i],body->model[i]);
    composed[s].weight=body->weight;composed[s].height=body->height;composed[s].table=table;
    composed[s].used=bodies.clock;
    return s;
}

/* resident ID's recipe: the tables held, else its area's table from the area pack (its directory names the one area:
 * one seek and one read, kept with the recently left ones), else the earlier files' narrow load */
static int body_recipe(const char *id,aw_parts_npc_t *npc)
{
    long a;
    if(AW_NpcTablesFind(&tables,id,npc) || AW_NpcTablesFind(&aside,id,npc))return 1;
    if(awr_ready() && (a=AW_NpcAreaDirFind(awr_dir,awr_dir_n,id))>=0 && (unsigned long)a<awr_areas){
        const unsigned char *e=awr_index+12*a;char k[AW_PARTS_ID];int bytes=0;unsigned char *text;
        unsigned long akey=(unsigned long)e[0]|(unsigned long)e[1]<<8|(unsigned long)e[2]<<16|(unsigned long)e[3]<<24;
        unsigned long at=(unsigned long)e[4]|(unsigned long)e[5]<<8|(unsigned long)e[6]<<16|(unsigned long)e[7]<<24;
        unsigned long size=(unsigned long)e[8]|(unsigned long)e[9]<<8|(unsigned long)e[10]<<16|(unsigned long)e[11]<<24;
        AW_NpcAreaKeyName(akey,k,sizeof(k));
        if(!AW_NpcTablesHas(&tables,k) && !AW_NpcTablesHas(&aside,k) && (text=awr_read(at,size,&bytes))!=NULL){
            while(aside.count && (aside.count>=NP_ASIDE || aside.bytes+bytes>NP_ASIDE_BYTES)){
                free(AW_NpcTablesDrop(&aside,aside.t[0].key,NULL));table_frees++;}
            if(AW_NpcTablesAdd(&aside,k,text,bytes)!=1)free(text);
            else{area_narrow++;table_read_bytes+=bytes;}
        }
        return AW_NpcTablesFind(&aside,id,npc);
    }
    return narrow_find(id,npc);
}

/* NPC-STRIP-ALL-72, A CHARACTER-CREATION PERSON ALIVE (AW_BODY_NP_FRAMES, aw_npc_face.h): the frames of the parts'
 * table its own frames stand for (the bake's samples, tools/npc_faces.py actor_samples: the idle group from its start
 * to its stop, the walk's loop; a woman's "f:" groups first, as her "|f" view looks them up), its parts' death pose
 * (killed later), and its own model's face (NB_FACES kept by model, AW_TryMalloc when first needed; 9,632 bytes
 * each). Another model a part puts on it (a fight's mover, n_<key>.mdl) is looked at once a model: its own frame when
 * its table poses the parts' frames. */
#define NB_FACES 4
typedef struct {int idle0,idle1,walk0,walk1,death,face;const void *other;int other_shared;} nb_np_t;
static nb_np_t np_of[AW_BODY_SET];
static struct {char name[MAX_QPATH];aw_face_source_t *src;unsigned used;} np_faces[NB_FACES];
static unsigned np_face_clock;
static unsigned long np_face_ids,nb_np;
static int nb_np_last;
static int np_model(const model_t *m){return m && m->numframes==AW_FACE_NP_FRAMES && !strncmp(m->name,"progs/np_",9);}
static void np_group(const aw_skel_table_t *t,const char *name,int female,const char *from,const char *to,int *first,
                     int *last)
{
    char f[AW_SKEL_NAME+2];int g=-1,a,z;aw_skel_group_t at;
    *first=*last=-1;
    if(female && strlen(name)+3<=sizeof(f)){sprintf(f,"f:%s",name);g=AW_SkelGroup(t,f);}
    if(g<0 && (g=AW_SkelGroup(t,name))<0)return;
    AW_SkelGroupAt(t,g,&at);
    a=AW_SkelKeyFrame(t,g,from);z=AW_SkelKeyFrame(t,g,to);
    if(a<0 || z<=a){a=(int)at.first;z=(int)at.last;}
    *first=a;*last=z;
}
/* model M's face (its frames 8..12, header H): its index in np_faces, -1 none */
static int np_face(const model_t *m,aliashdr_t *h)
{
    const mdl_t *md=(const mdl_t *)((byte *)h+h->model);const unsigned char *frames[1+AW_FACE_LEVELS];int i,k,s=0;
    for(i=0;i<NB_FACES;i++){
        if(np_faces[i].src && !strcmp(np_faces[i].name,m->name)){
            np_faces[i].used=++np_face_clock;return np_faces[i].src->n>0?i:-1;}
        if(np_faces[i].used<np_faces[s].used)s=i;
    }
    for(k=0;k<=AW_FACE_LEVELS;k++){
        if(h->frames[AW_FACE_SHUT+k].type!=ALIAS_SINGLE)return -1;
        frames[k]=(const unsigned char *)h+h->frames[AW_FACE_SHUT+k].frame;
    }
    if(!np_faces[s].src && !(np_faces[s].src=(aw_face_source_t *)AW_TryMalloc(sizeof(aw_face_source_t))))return -1;
    AW_FaceSource(frames,md->numverts,md->scale,md->scale_origin,np_faces[s].src);
    np_faces[s].src->id=++np_face_ids;
    Q_strncpy(np_faces[s].name,(char *)m->name,MAX_QPATH-1);np_faces[s].name[MAX_QPATH-1]=0;
    np_faces[s].used=++np_face_clock;
    return np_faces[s].src->n>0?s:-1;
}
/* body B, alive, its fused model M (header H) an np_ model: 1 and its frames, 0 when the parts' table has no idle */
static int np_assemble(aw_body_t *b,const model_t *m,aliashdr_t *h,const aw_skel_table_t *table,int female)
{
    nb_np_t *np=&np_of[b-bodies.b];
    if(!h || !np_model(m))return 0;
    np_group(table,"idle",female,"start","stop",&np->idle0,&np->idle1);
    if(np->idle0<0)return 0;
    np_group(table,"walkforward",female,"loop start","loop stop",&np->walk0,&np->walk1);
    np->death=death_frame(table);
    np->face=np_face(m,h);
    np->other=NULL;np->other_shared=0;
    nb_np++;
    return 1;
}
/* the frame of the parts' table body B (AW_BODY_NP_FRAMES) of A, drawn by ENT, is drawn at now (-1: its fused model
 * draws); *FACE its face (np_faces + 1) while its own model draws it alive; *LIE when it lies at its death pose */
static int np_frame(edict_t *a,entity_t *ent,aw_body_t *b,const aw_skel_table_t *table,int *face,int *lie)
{
    nb_np_t *np=&np_of[b-bodies.b];aliashdr_t *h;
    *face=*lie=0;
    if((const void *)ent->model==b->fused){
        /* killed (its own model again once the fight's death has played): its parts' final death pose, lying as it is */
        if(AW_CombatSlotState(a,NULL)==2){*lie=1;return np->death;}
        *face=np->face+1;
        return AW_FaceTableFrame(ent->frame,np->idle0,np->idle1,np->walk0,np->walk1);
    }
    if((const void *)ent->model!=np->other){
        np->other=ent->model;
        h=(aliashdr_t *)Mod_Extradata(ent->model);
        np->other_shared=h && h->aw_skel && AW_BodyTablesShareFrames((const aw_skel_table_t *)h->aw_skel_table,table);
    }
    return np->other_shared?ent->frame:-1;
}
/* aw_talkpack.c aw_talk_face_of: the face of the person copy E is drawn for, and the copy's scale against its model */
static const aw_face_source_t *face_of(const entity_t *e,float actor[3])
{
    int i=e>=ents && e<ents+ent_count?(int)(e-ents):-1,k;const entity_t *o;const nb_model_t *c;
    if(i<0 || !(k=ent_face[i].face) || k>NB_FACES || !np_faces[k-1].src || !(o=ent_original[i]) || !o->model ||
       strcmp(np_faces[k-1].name,o->model->name))return NULL;
    c=&composed[ent_face[i].slot];
    actor[0]=actor[1]=c->weight;actor[2]=c->height;
    return np_faces[k-1].src;
}

/* body B of resident A (drawn by ENT): what its record took of what it wears, assembled and given its composed model's
 * slot; its new state */
static int body_assemble(edict_t *a,entity_t *ent,aw_body_t *b)
{
    eval_t *source=GetEdictFieldValue(a,"aw_source_id");aw_parts_npc_t npc;aw_parts_body_t body;aliashdr_t *h;
    const char *items[AW_PARTS_ITEMS],*left[AW_PARTS_ITEMS];const aw_skel_table_t *table=NULL;byte *text;
    int i,n,n_left,mark,size,ok,s,old;unsigned long gone=0,key;
    nb_checks++;
    if(!source || !source->string || !pr_strings[source->string] || !body_recipe(pr_strings+source->string,&npc)){
        nb_no_recipe++;body_model_drop(b);return AW_BODY_FUSED;}
    for(i=0;i<npc.count;i++)items[i]=npc.items[i];
    n=aw_npc_body_taken?aw_npc_body_taken(a,items,npc.count,&gone):0;
    if(n<=0){body_model_drop(b);return AW_BODY_FUSED;}      /* nothing it wears was taken: its fused model */
    nb_taken++;
    n_left=AW_BodyWornLeft(items,npc.count,gone,left);
    mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");size=com_filesize;
    ok=text && AW_PartsAssemble((const char *)text,size,npc.race,npc.female,npc.head,npc.hair,left,n_left,&body) &&
       (table=AW_SkelTableFor(body.table))!=NULL;
    if(ok){
        /* what was taken shows no part (a ring, an amulet, a belt under a robe): the same parts as dressed, so the
         * fused model it has stays */
        aw_parts_body_t dressed;
        if(AW_PartsAssemble((const char *)text,size,npc.race,npc.female,npc.head,npc.hair,items,npc.count,&dressed) &&
           dressed.count==body.count){
            for(i=0;i<body.count && !strcmp(dressed.model[i],body.model[i]);i++);
            if(i==body.count){Hunk_FreeToLowMark(mark);nb_unseen++;body_model_drop(b);return AW_BODY_FUSED;}
        }
    }
    Hunk_FreeToLowMark(mark);
    /* the frame the composed model draws at (AW_BodyDrawFrame, NPC-STRIP-ALL-72): the fused model's own table frame on a
     * table of the same frames (the table, or a view of it: a woman's "|f", AW_BodyTablesShareFrames); a dead body
     * whose fused model poses other frames (a body placed dead, baked in one pose; a character-creation person's own
     * frames) at its parts' final death pose. Looked at once here: the frames after only compare the entity's model
     * with this one, so the fused model is free to leave the cache */
    h=ok?(aliashdr_t *)Mod_Extradata(ent->model):NULL;
    b->pose=!h?-1:AW_BodyDrawFrame(h->aw_skel && AW_BodyTablesShareFrames((const aw_skel_table_t *)h->aw_skel_table,table),
                                   AW_CombatSlotState(a,NULL)==2,death_frame(table),table->frames);
    /* a character-creation person alive: drawn composed by its own frames (np_assemble, aw_npc_face.h) */
    if(b->pose==-1 && ok && np_assemble(b,ent->model,h,table,npc.female))b->pose=AW_BODY_NP_FRAMES;
    if(b->pose==-1){
        nb_refused++;nb_refusal=!ok?"no assembly from the part recipe":"the fused model is on another table";
        body_model_drop(b);return AW_BODY_FUSED;}
    b->fused=ent->model;
    key=AW_BodyKey(npc.race,npc.female,npc.head,npc.hair,left,n_left);
    if((s=slot_of_key(key))<0 && (s=slot_new(key,&body,table))<0){body_model_drop(b);return AW_BODY_FUSED;}
    old=b->model;b->model=s;b->key=key;
    /* the old composed model goes at once when no other body draws it */
    if(old>=0 && old!=s && !AW_BodySetUsers(&bodies,old))slot_release(old);
    return composed[s].failed?AW_BODY_FUSED:AW_BODY_DRAWN;
}

/* the composed model of slot S into the cache (the composer called by the loader), and a split body's second one: NULL
 * when either was refused */
static int body_loaded(model_t *m){return m && m->type==mod_alias && Cache_Check(&m->cache)!=NULL;}
static model_t *body_load(int s)
{
    nb_model_t *c=&composed[s];double t0=Sys_FloatTime(),before=nb_compose_ms;model_t *m,*m2=NULL;
    m=Mod_ForName(c->name,false);
    if(body_loaded(m) && c->name2[0])m2=Mod_ForName(c->name2,false);
    /* the first is looked at again after the second: its load may have let the first go */
    if(!body_loaded(m) || (c->name2[0] && !body_loaded(m2))){c->failed=1;c->model=c->model2=NULL;return NULL;}
    c->model=m;c->model2=m2;
    nb_load_ms+=(Sys_FloatTime()-t0)*1000-(nb_compose_ms-before);
    return m;
}

/* the parts of the next body waiting for its model, read a few a frame; when all are in, composed and loaded */
static void job_step(void)
{
    double t0=Sys_FloatTime();nb_model_t *c;int s;
    if(job.slot<0){
        for(s=0;s<NB_MODELS;s++)
            if(composed[s].key && !composed[s].failed && !composed[s].model && AW_BodySetUsers(&bodies,s))break;
        if(s==NB_MODELS)return;
        job.slot=s;job.next=0;
    }
    c=&composed[job.slot];
    while(job.next<c->count && (Sys_FloatTime()-t0)*1000<NB_BUDGET_MS){
        double r0=Sys_FloatTime();
        job.image[job.next]=(unsigned char *)AW_AliasFileImage(c->paths[job.next],&job.bytes[job.next]);
        nb_read_ms+=(Sys_FloatTime()-r0)*1000;
        if(!job.image[job.next]){
            Con_Printf("Body %s: part %s not read; its fused model draws.\n",c->name,c->paths[job.next]);
            c->failed=1;nb_refused++;nb_refusal="a part not read";job_drop();return;}
        nb_reads++;nb_read_bytes+=job.bytes[job.next];job.next++;
    }
    if(job.next<c->count)return;           /* the rest next frame */
    {   /* NPC-STRIP-ALL-72: a body over the face cap is composed as two models (AW_BodySplit) */
        long sizes[AW_PARTS_MAX];int i,k;
        for(i=0;i<c->count;i++)sizes[i]=job.bytes[i];
        k=AW_BodySplit((const unsigned char *const *)job.image,sizes,c->count,AW_BODY_FACES);
        if(k<0){
            Con_Printf("Body %s: a part alone is over the face cap; its fused model draws.\n",c->name);
            c->failed=1;nb_refused++;nb_refusal="a part alone over the face cap";job_drop();return;}
        c->split=k;
        if(k){AW_BodyHalfName(c->key,c->name2,AW_BODY_NAME);nb_split++;}
    }
    body_load(job.slot);
    job_drop();
}

/* model.c aw_alias_compose: the file of composed body NAME (a split body's first or second model: its parts before or
 * from the boundary), from the parts the job read or, when the cache let the model go, from the parts read now */
static void *body_file(const char *name,int *bytes)
{
    int s,i,got=0,own,half=0,from,to;nb_model_t *c=NULL;unsigned char *images[AW_PARTS_MAX],*out=NULL;
    long sizes[AW_PARTS_MAX],out_bytes=0,parts_bytes=0;double t0,ms=0;
    for(s=0;s<NB_MODELS;s++){
        if(!composed[s].key)continue;
        if(!strcmp(composed[s].name,name)){c=&composed[s];break;}
        if(composed[s].name2[0] && !strcmp(composed[s].name2,name)){c=&composed[s];half=1;break;}
    }
    if(!c)return NULL;
    from=half?c->split:0;to=!half && c->split?c->split:c->count;
    own=job.slot==s && job.next==c->count;
    for(i=from;i<to;i++,got++){
        if(own){images[got]=job.image[i];sizes[got]=job.bytes[i];}
        else{
            int b=0;double r0=Sys_FloatTime();
            images[got]=(unsigned char *)AW_AliasFileImage(c->paths[i],&b);sizes[got]=b;
            nb_read_ms+=(Sys_FloatTime()-r0)*1000;
            if(!images[got])break;
            nb_reads++;nb_read_bytes+=b;
        }
        parts_bytes+=sizes[got];
    }
    if(got==to-from){
        t0=Sys_FloatTime();
        if(!AW_BodyCompose((const unsigned char *const *)images,sizes,got,&out,&out_bytes,&nb_last))
            nb_refusal=AW_BodyRefusal(nb_last.refused);
        ms=(Sys_FloatTime()-t0)*1000;nb_compose_ms+=ms;if(ms>nb_compose_max)nb_compose_max=ms;
    }else nb_refusal="a part not read";
    if(!own)for(i=0;i<got;i++)free(images[i]);
    else nb_parts_bytes_last=parts_bytes;
    if(!own)nb_remade++;
    if(!out){
        Con_Printf("Body %s: not composed (%s); its fused model draws.\n",name,nb_refusal);
        nb_refused++;return NULL;}
    nb_made++;nb_parts_bytes_last=parts_bytes;
    if(half)c->bytes2=out_bytes;else c->bytes=out_bytes;
    Con_Printf("Body %s composed from %d parts%s: %d faces, %d tiles (%d shared), skin %d x %d, %ld bytes (parts %ld), "
        "%.1f ms.\n",name,got,!c->split?"":half?" (the second of two: over the face cap)":" (the first of two: over "
        "the face cap)",nb_last.faces,nb_last.tiles,nb_last.tiles_shared,nb_last.skin_width,nb_last.skin_rows,
        out_bytes,parts_bytes,ms);
    *bytes=(int)out_bytes;
    return out;
}

/* aw_mwhost.c: resident E's record changed what it carries; it is looked at again when next drawn */
void AW_NpcBodyRecordChanged(edict_t *e)
{
    int n;
    if(!e)return;
    n=NUM_FOR_EDICT(e);
    if(n<=0 || n>=MAX_EDICTS)return;
    seen_ref[n]=0;
    AW_BodySetChanged(&bodies,n);
}

/* sv_main.c SV_SpawnServer: a new map or a new game: every body goes (the new map's actors take the edicts) and every
 * edict is looked at again; the composed models stay in the cache for the bodies met again (their slots are reused) */
void AW_NpcBodyServerReset(void)
{
    if(AW_BodySetReset(&bodies))nb_resets++;
    memset(seen_ref,0,sizeof(seen_ref));
    job_drop();
}

/* every frame with method 2 in use: the bodies in view looked at, assembled, read and drawn composed */
static void bodies_update(void)
{
    static int method_seen=2;
    int i,initial=cl_numvisedicts,watching=AW_NpcBodyWatching(),checks=0;aw_body_t dropped;
    nb_drawn_last=nb_fused_last=nb_waiting_last=nb_split_last=nb_np_last=0;
    if((int)body_method_cvar.value!=method_seen){
        /* the method changed in play (the A/B): every actor in view is looked at again under the new one */
        method_seen=(int)body_method_cvar.value;memset(seen_ref,0,sizeof(seen_ref));}
    if(!watching){nb_fused_last=bodies.count;return;}  /* method 1 now: every body draws its fused model */
    job_step();
    for(i=0;i<initial;i++){
        entity_t *ent=cl_visedicts[i];edict_t *a;aw_body_t *b;unsigned long ref;int n,frame,face,lie;nb_model_t *c;float s;
        if(!ent || !ent->model || ent->model->type!=mod_alias || !(a=resident_of(ent)))continue;
        n=NUM_FOR_EDICT(a);
        if(n<=0 || n>=MAX_EDICTS || !aw_npc_body_ref || !(ref=aw_npc_body_ref(a)))continue;
        if(seen_ref[n]!=ref){
            /* first seen (or its record or the method changed): one look at its record's changes */
            seen_ref[n]=ref;
            if(method_of(a,ent)!=2){
                if((b=AW_BodySetFind(&bodies,n,(uint32_t)ref))!=NULL){body_model_drop(b);b->state=AW_BODY_FUSED;}
            }else if(aw_npc_body_taken && aw_npc_body_taken(a,NULL,0,NULL)>0 &&
                     (b=AW_BodySetAdd(&bodies,n,(uint32_t)ref,&dropped))!=NULL){
                if(b->state==AW_BODY_FUSED)b->state=AW_BODY_CHECK;
                if(dropped.edict){
                    seen_ref[dropped.edict]=0;
                    if(dropped.model>=0 && !AW_BodySetUsers(&bodies,dropped.model))slot_release(dropped.model);
                }
            }
        }
        if(!(b=AW_BodySetFind(&bodies,n,(uint32_t)ref)))continue;
        if(b->state==AW_BODY_CHECK){
            if(checks>=NB_CHECKS)continue;
            checks++;b->state=body_assemble(a,ent,b);
        }
        if(b->state!=AW_BODY_DRAWN || b->model<0 || composed[b->model].failed){nb_fused_last++;continue;}
        c=&composed[b->model];
        if(!c->model){nb_waiting_last++;continue;}       /* its parts are being read */
        if(strcmp(c->model->name,c->name) || c->model->needload || !Cache_Check(&c->model->cache) ||
           (c->name2[0] && (!c->model2 || strcmp(c->model2->name,c->name2) || c->model2->needload ||
                            !Cache_Check(&c->model2->cache)))){
            /* the cache let it go (or its slot went to another model): made again now */
            c->model=c->model2=NULL;
            if(!body_load(b->model)){nb_fused_last++;continue;}
        }
        /* the fused model its table was checked on (another model drawn now: a far model, a turn into a werewolf), at its
         * own frame or the body's pose (AW_BodyDrawFrame); a character-creation person at the frame its own stands for */
        face=lie=0;
        if(b->pose==AW_BODY_NP_FRAMES)frame=np_frame(a,ent,b,c->table,&face,&lie);
        else frame=b->pose==AW_BODY_OWN_FRAME?ent->frame:b->pose;
        if((b->pose!=AW_BODY_NP_FRAMES && (const void *)ent->model!=b->fused) || frame<0 || frame>=c->table->frames ||
           ent_count+(c->model2?2:1)>NP_ENTS || (c->model2 && cl_numvisedicts>=MAX_VISEDICTS)){
            nb_fused_last++;continue;}
        {
            entity_t *p=&ents[ent_count++];
            s=ent->effects&AW_EF_ALIAS_SCALE?ent->aw_sprite_scale:1;
            *p=*ent;p->model=c->model;p->frame=frame;
            p->effects|=AW_EF_ALIAS_SCALE;p->aw_sprite_scale=s*c->weight;p->aw_alias_zscale=s*c->height;
            /* its death pose lies by itself: a stand-in's roll (aw_combat.c, a fighter without death frames: 90) is not
             * its; a body laid along a slope keeps its own roll (CORPSE-SINKS-INTO-GROUND-70, aw_corpse_rest.c lay: at
             * most the walkable slope, 46 degrees) */
            if(lie && p->angles[ROLL]>60 && p->angles[ROLL]<120)p->angles[ROLL]=0;
            ent_original[p-ents]=ent;ent_face[p-ents].face=(unsigned char)face;ent_face[p-ents].slot=(unsigned char)b->model;
            swapped[swap_count].at=p;swapped[swap_count++].original=ent;cl_visedicts[i]=p;
            if(c->model2){
                /* NPC-STRIP-ALL-72: a split body's second model, one more entity at the same frame and placement */
                entity_t *q=&ents[ent_count++];
                *q=*p;q->model=c->model2;ent_original[q-ents]=ent;ent_face[q-ents]=ent_face[p-ents];
                cl_visedicts[cl_numvisedicts++]=q;nb_split_last++;
            }
            if(b->pose==AW_BODY_NP_FRAMES)nb_np_last++;
        }
        b->used=++bodies.clock;c->used=bodies.clock;nb_drawn_last++;
    }
}

void AW_NpcPartsUpdate(void)
{
    const char *needs[NP_PER_FRAME];int i,k,initial,n_needs=0;double t0;
    restore_list();
    last_actors=last_parts=last_fused=last_skipped=0;
    if(!sv.active || cls.state!=ca_connected || svs.maxclients!=1)return;
    if(!npc_parts_on){bodies_update();return;}      /* every resident from parts (dbg camera npcs) wins over method 2 */
    if(no_file)return;
    t0=Sys_FloatTime();clock_tick++;
    method_check();areas_sync(0);      /* NPC-RECIPES-PER-AREA-59: one generation compare a frame; reads only on a place change */
    initial=cl_numvisedicts;
    /* first the residents not met yet: their parts assembled together (one read of each recipe) */
    for(i=0;i<initial && n_needs<NP_PER_FRAME;i++){
        entity_t *ent=cl_visedicts[i];edict_t *a;eval_t *source;
        if(!ent || !ent->model || ent->model->type!=mod_alias || !(a=resident_of(ent)))continue;
        source=GetEdictFieldValue(a,"aw_source_id");
        if(!source || !source->string || !pr_strings[source->string] || find(pr_strings+source->string))continue;
        for(k=0;k<n_needs;k++)if(!Q_strcasecmp((char *)needs[k],pr_strings+source->string))break;
        if(k==n_needs)needs[n_needs++]=pr_strings+source->string;
    }
    if(n_needs)assemble(needs,n_needs);
    for(i=0;i<initial;i++){
        entity_t *ent=cl_visedicts[i];edict_t *a;eval_t *source;np_entry_t *e;aliashdr_t *h;float s;
        if(!ent || !ent->model || ent->model->type!=mod_alias || !(a=resident_of(ent)))continue;
        source=GetEdictFieldValue(a,"aw_source_id");
        if(!source || !source->string || !(e=find(pr_strings+source->string)) || e->state!=1){last_fused++;continue;}
        e->used=clock_tick;
        h=(aliashdr_t *)Mod_Extradata(ent->model);
        /* the fused model's frame is a frame of its table: only a table of the same frames (the table or a view of it,
         * AW_BodyTablesShareFrames) may draw the parts at it */
        if(!h || !h->aw_skel || !AW_BodyTablesShareFrames((const aw_skel_table_t *)h->aw_skel_table,e->table) ||
           ent->frame<0 || ent->frame>=e->table->frames){last_fused++;continue;}
        if(ent_count+e->count>NP_ENTS || cl_numvisedicts+e->count-1>MAX_VISEDICTS || !models_ready(e)){last_skipped++;continue;}
        s=ent->effects&AW_EF_ALIAS_SCALE?ent->aw_sprite_scale:1;
        for(k=0;k<e->count;k++){
            entity_t *p=&ents[ent_count++];
            *p=*ent;p->model=e->models[k];ent_original[p-ents]=ent;
            p->effects|=AW_EF_ALIAS_SCALE;p->aw_sprite_scale=s*e->weight;p->aw_alias_zscale=s*e->height;
            if(!k){swapped[swap_count].at=p;swapped[swap_count++].original=ent;cl_visedicts[i]=p;}
            else cl_visedicts[cl_numvisedicts++]=p;
        }
        last_actors++;last_parts+=e->count;
    }
    last_ms=(Sys_FloatTime()-t0)*1000;
}

/* dbg camera npcs: the counters */
void AW_NpcPartsStatus(void)
{
    int i,kept=0,none=0;
    for(i=0;cache && i<NP_CACHE;i++){if(cache[i].state==1)kept++;else if(cache[i].state<0)none++;}
    Con_Printf("Body method (aw_npc_body_method): %d (1 fused, 2 fused until what is worn changes).\n",
        (int)body_method_cvar.value);
    Con_Printf("Residents from parts: %s; last frame %d residents from %d parts, %d fused, %d skipped (%.2f ms).\n",
        npc_parts_on?"on":"off (fused models)",last_actors,last_parts,last_fused,last_skipped,last_ms);
    Con_Printf("Assembled %d, refused %d, kept %d with parts and %d fused; assembly %.1f ms in all%s.\n",
        built,refused,kept,none,build_ms,no_file?"; no view/parts.txt in this image":"");
    Con_Printf("Recipe tables: %d places in, %d tables held (%ld bytes); %lu read (%lu bytes, %.1f ms), %lu freed, "
        "%lu places without one; cells pack index %ld bytes.\n",n_places,tables.count,tables.bytes,table_loads,
        table_read_bytes,table_ms,table_frees,table_missing,pack_index_bytes);
    Con_Printf("Recently left and narrow-loaded tables kept: %d (%ld bytes); back without a read %lu; narrow loads %lu; "
        "resident directory %ld bytes.\n",aside.count,aside.bytes,table_reuses,narrow_loads,dir_bytes);
    Con_Printf("Area method (aw_npc_tables_areas %d): %s; pack %lu areas, index %lu bytes, directory %lu bytes; %d place "
        "areas; %lu area reads; not in the held tables %lu (waiting %d); narrow loads at a place change %lu, none in "
        "the directory %lu.\n",(int)tables_areas_cvar.value,areas_on?"on":"off (the earlier files)",awr_areas,
        awr_areas*12,awr_dir_n*8,area_now_n,area_loads,area_misses,n_pending,area_narrow,area_narrow_none);
    {   /* NPC-PARTS-RUNTIME-59 step S3: method 2's bodies */
        int s,held=0;long bytes=0;
        for(s=0;s<NB_MODELS;s++){
            if(composed[s].model && !strcmp(composed[s].model->name,composed[s].name) &&
               Cache_Check(&composed[s].model->cache)){held++;bytes+=composed[s].bytes;}
            if(composed[s].model2 && composed[s].name2[0] && !strcmp(composed[s].model2->name,composed[s].name2) &&
               Cache_Check(&composed[s].model2->cache)){held++;bytes+=composed[s].bytes2;}
        }
        Con_Printf("Bodies whose worn items were taken (method 2%s): %d looked after; last frame %d drawn composed (%d of "
            "them in two models: over the face cap; %d character-creation people by their own frames), %d fused, %d "
            "waiting for their parts; checks %lu, taken %lu (no part of it shown %lu), no recipe %lu; character-creation "
            "people assembled %lu, faces read %lu.\n",ov_state>0?", and the per-character methods":"",bodies.count,
            nb_drawn_last,nb_split_last,nb_np_last,nb_fused_last,nb_waiting_last,nb_checks,nb_taken,nb_unseen,
            nb_no_recipe,nb_np,np_face_ids);
        Con_Printf("Composed models: %d in the cache (%ld bytes); composed %lu (%lu again after the cache let one go; "
            "%lu bodies split in two), refused %lu (last: %s), slots full %lu, released %lu, server resets %lu.\n",held,
            bytes,nb_made,nb_remade,nb_split,nb_refused,nb_refusal,nb_full,nb_released,nb_resets);
        Con_Printf("Part reads %lu (%lu bytes, %.1f ms); compose %.1f ms in all, longest %.1f ms; load %.1f ms; last body "
            "%d faces, %d vertices, %d tiles (%d shared), skin rows %d, file %ld bytes from %ld bytes of parts.\n",
            nb_reads,nb_read_bytes,nb_read_ms,nb_compose_ms,nb_compose_max,nb_load_ms,nb_last.faces,nb_last.verts,
            nb_last.tiles,nb_last.tiles_shared,nb_last.skin_rows,nb_last.bytes,nb_parts_bytes_last);
    }
}

/* the console variable (aw_debug.c, with the other modules' settings, before the game config is read) */
void AW_NpcPartsInit(void)
{
    Cvar_RegisterVariable(&tables_areas_cvar);      /* NPC-RECIPES-PER-AREA-59 */
    Cvar_RegisterVariable(&body_method_cvar);       /* NPC-PARTS-RUNTIME-59 (v0.0.72) */
    aw_alias_compose=body_file;                     /* method 2's composed bodies (model.c) */
    aw_talk_original=original_of;                   /* their mouths: the talk pack (aw_talkpack.c) */
    aw_talk_face_of=face_of;                        /* a character-creation person's face (aw_npc_face.h) */
}

/* a new map or dbg camera npcs: the assembled residents go (the recipe tables follow their places) */
void AW_NpcPartsReset(void)
{
    restore_list();if(cache)memset(cache,0,NP_CACHE*sizeof(*cache));no_file=0;
}

/* dbg camera npcs on/off: on reads the tables of the places in now, off lets them go (and the assembled table) */
void AW_NpcPartsSet(int on)
{
    int i;
    AW_NpcPartsReset();npc_parts_on=on!=0;
    if(npc_parts_on && !cache && !(cache=(np_entry_t *)AW_TryCalloc(NP_CACHE,sizeof(*cache)))){
        Con_Printf("Residents from parts: no memory for the table of %d residents (%ld bytes); they stay fused.\n",
            NP_CACHE,(long)(NP_CACHE*sizeof(*cache)));
        npc_parts_on=0;
    }
    if(!npc_parts_on && cache){free(cache);cache=NULL;}
    if(!sv.active)return;
    tables_map_check();
    if(!npc_parts_on){table_free_all();return;}
    (void)i;
    if(areas_wanted()!=areas_on){table_free_all();areas_on=!areas_on;}
    area_synced=0;n_pending=0;
    load_all();
}
