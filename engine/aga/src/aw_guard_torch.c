/* SPDX-License-Identifier: GPL-2.0-or-later
 * Source-classified guard equipment. Render proxies never change server poses,
 * collision, inventory or the player's carried torch. All storage is bounded.
 */
#include "quakedef.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "r_local.h"
#include "aw_sky.h"
#include "aw_clock.h"
#include "aw_state.h"
#include "aw_boolean.h"
#include "aw_torch.h"
#include "aw_items.h"
#include "aw_tryalloc.h"
#include "aw_weather.h"
#include <stdint.h>
#ifdef AMIGA
#include <proto/exec.h>
#include <exec/memory.h>
#endif
extern short *d_pzbuffer;
extern unsigned int d_zwidth;
extern cvar_t r_drawentities;
extern int hunk_size,hunk_low_used,hunk_high_used;
#define GUARD_TYPES AW_GUARD_TORCH_TYPES /* registry records (aw_torch.h; GUARD-TORCH-TYPES-LIMIT-48) */
#define GUARD_VISIBLE 32 /* carried lights drawn in one frame (a guard's torch, any actor's own light), unchanged */
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the carried-light budget, named. Every carried light in view draws its flames
 * (GUARD_VISIBLE); of those, at most aw_carried_lights cast a dynamic light this frame, the nearest within
 * GUARD_LIGHT_RANGE with a clear line from the flame to the eye. The original lights every carried light
 * (npcanimation.cpp addExtraLight); the Amiga's software renderer re-lights each surface a dynamic light reaches in
 * every frame it reaches it, so the count is a frame-time budget. Default 2, the number since v0.0.28 (docs/TORCH.md:
 * chosen, never measured); up to GUARD_LIGHTS (aw_torch.h AW_GUARD_TORCH_LIGHT_COUNT, the light keys held for it).
 * What was cut by it is counted in dbg guardtorch ("untested/budget", "beyond the budget"), never silent. */
#define GUARD_LIGHTS AW_GUARD_TORCH_LIGHT_COUNT
#define GUARD_LIGHT_KEY AW_GUARD_TORCH_LIGHT_KEY
#define GUARD_LIGHT_RANGE (384.0f*384.0f)
#define CARRIED_FLAMES AW_HELD_FLAMES
typedef struct {
    char source[64],base[64],body[64],held[64];
    int frames,automatic;
    vec3_t emitter[21];
    model_t *body_model,*held_model;
    int failed,warned;
    double retry_after;
} guard_asset_t;
typedef struct {
    entity_t body,held;
    entity_t *original;
    edict_t *actor;
    vec3_t flame;              /* its light's place: the first flame (or the light's model place without one) */
    float distance;
    int active,light_test,light_key;
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: an actor's own light (its held file's flames, drawn as a placed flame of that
     * shape); flames 0 with own 0: the torch's own flame at FLAME */
    int own,flames,flicker;
    float reach;               /* its light's reach against the torch's (at most 1) */
    vec3_t at[CARRIED_FLAMES];
    float shape[CARRIED_FLAMES][4];
} guard_visible_t;
static guard_asset_t guard_assets[GUARD_TYPES];
static guard_visible_t guards[GUARD_VISIBLE];
static int guard_count,visible_count,override=-1;
static const byte *flame_pixels;
static int last_aliases,last_eligible,last_frames,last_models,last_evicted;
static int last_lights,last_light_range,last_light_contents,last_light_trace,last_light_untested,last_light_beyond;
static int last_budget=AW_GUARD_TORCH_LIGHT_COUNT<2?AW_GUARD_TORCH_LIGHT_COUNT:2;
static const char *last_gate="not rendered";
/* 1: the original's rule (AW_CarriedLightsOut: the dark hours outdoors in a weather that lets torches out, and the
 * rooms where they are out; GUARD-TORCHES-57, NPC-CARRIED-LIGHTS-ONLY-GUARDS-69); 2: the dark hours outdoors only (the
 * rule before v0.0.57, kept selectable); 0: never automatically */
static cvar_t guards_torch_cycle={"guards_torch_cycle","1",true};
/* the carried-light budget (GUARD_LIGHTS above): dynamic lights of carried lights a frame, 0..GUARD_LIGHTS; a plain
 * setting, not saved and not a cvar (a measurement's value never stays in a player's config, and the resident
 * registry does not grow: tests/resident_registry_budget.json); dbg guardtorch budget N */
int aw_carried_lights=2;
static unsigned read16(const byte *p){return ((unsigned)p[0]<<8)|p[1];}
static int32_t readfixed(const byte *p){return (int32_t)(((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3]);}
static int field(char *out,const byte *in,int path)
{
    int i,n=0;while(n<64 && in[n])n++;
    if(!n || n==64)return 0;
    for(i=0;i<n;i++)if(in[i]<32 || in[i]>126)return 0;
    for(i=n;i<64;i++)if(in[i])return 0;
    memcpy(out,in,64);
    if(path && (strncmp(out,"progs/",6) || n<11 || strcmp(out+n-4,".mdl") ||
        strstr(out,"..") || strchr(out,'\\') || strchr(out,':')))return 0;
    return 1;
}
static void clear_lights(void)
{
    int i;for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].key<=GUARD_LIGHT_KEY &&
        cl_dlights[i].key>GUARD_LIGHT_KEY-GUARD_LIGHTS){
        cl_dlights[i].radius=0;cl_dlights[i].die=-1;
    }
}
/* Remove only our prior proxies, even if a paused renderer reuses its list. */
static void restore_list(void)
{
    int i,j,n=0,held;
    for(i=0;i<cl_numvisedicts;i++){
        held=0;
        for(j=0;j<visible_count;j++){
            if(cl_visedicts[i]==&guards[j].held){held=1;break;}
            if(cl_visedicts[i]==&guards[j].body){cl_visedicts[i]=guards[j].original;break;}
        }
        if(!held)cl_visedicts[n++]=cl_visedicts[i];
    }
    cl_numvisedicts=n;visible_count=0;
}
void AW_GuardTorchLoadAssets(const byte *torch)
{
    FILE *file=NULL;byte header[260],p[12];int size,used=8,i,j,k,count,valid=1;
    guard_asset_t *a;
    restore_list();clear_lights();guard_count=0;flame_pixels=(!torch?NULL:torch+204);
    memset(guard_assets,0,sizeof guard_assets);
    size=COM_FOpenFile("gfx/guard-torches.awg",&file);
    if(!file)return;
    if(size<8 || size>8+GUARD_TYPES*(260+21*12) || fread(header,1,8,file)!=8 ||
        memcmp(header,"AWG1",4) || read16(header+6)){fclose(file);goto invalid;}
    count=read16(header+4);if(count>GUARD_TYPES){fclose(file);goto invalid;}
    for(i=0;i<count && valid;i++){
        a=&guard_assets[i];
        if(used+260>size || fread(header,1,260,file)!=260){valid=0;break;}used+=260;
        if(!field(a->source,header,0) || !field(a->base,header+64,1) ||
           !field(a->body,header+128,1) || !field(a->held,header+192,1)){valid=0;break;}
        a->frames=read16(header+256);a->automatic=read16(header+258);
        if((a->frames!=8 && a->frames!=21) || a->automatic>1 ||
            used+a->frames*12>size){valid=0;break;}
        for(j=0;j<i;j++)if(!Q_strcasecmp(a->source,guard_assets[j].source) &&
            !strcmp(a->base,guard_assets[j].base))valid=0;
        for(j=0;j<a->frames && valid;j++){
            if(fread(p,1,12,file)!=12){valid=0;break;}used+=12;
            for(k=0;k<3;k++){
                int32_t value=readfixed(p+k*4);
                if(value < -8388608 || value>8388608)valid=0;
                a->emitter[j][k]=value/65536.0f;
            }
        }
    }
    fclose(file);
    if(!valid || used!=size)goto invalid;
    guard_count=count;return;
invalid:
    Con_Printf("Guard torch registry invalid; guard equipment disabled.\n");
}
void AW_ItemsCarriedCounts(unsigned long counts[9]);   /* aw_items.c: the level's carriers (dbg guardtorch) */
int AW_CarriedLightBudget(float value,int max);
static int torch_room_count;                           /* the torch rooms read (below) */
static void command(void)
{
    int value,i,active=0,lights=0;unsigned long c[9];
    /* the carried-light budget (GUARD_LIGHTS): dbg guardtorch budget N (aw_carried_lights, 0..GUARD_LIGHTS) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"budget")){
        float n=(float)Q_strtod(Cmd_Argv(2),NULL);
        if(!(n>=0 && n<=GUARD_LIGHTS) || n!=(float)(int)n){
            Con_Printf("Usage: dbg guardtorch budget 0..%d (carried lights casting a light a frame; default 2)\n",GUARD_LIGHTS);
            return;
        }
        aw_carried_lights=(int)n;
        Con_Printf("Carried light budget %d of %d: the nearest carried lights in view cast a light.\n",
                   AW_CarriedLightBudget((float)aw_carried_lights,GUARD_LIGHTS),GUARD_LIGHTS);
        return;
    }
    if(Cmd_Argc()==2 && strchr(Cmd_Argv(1),'.')){
        /* A decimal is the guard torch light radius: dbg guardtorch 0.5 (0.1..2). */
        float s=(float)Q_strtod(Cmd_Argv(1),NULL);
        if(!(s>=.1f && s<=2)){Con_Printf("Usage: dbg guardtorch 0.1..2.0 (light radius, player torch 1; default 0.33, the original's reach)\n");return;}
        Cvar_SetValue(aw_guard_torch_radius.name,s);
        Con_Printf("Guard torch light radius %g of the player torch's.\n",aw_guard_torch_radius.value);return;
    }
    if(Cmd_Argc()==2){
        value=!Q_strcasecmp(Cmd_Argv(1),"auto")?-1:AW_ParseBoolean(Cmd_Argv(1));
        if(value<0 && Q_strcasecmp(Cmd_Argv(1),"auto")){
            Con_Printf("Usage: dbg guardtorch on/off/auto (true/false, 1/0), light radius 0.1..2.0 or budget N\n");return;
        }
        override=value;
    }else if(Cmd_Argc()!=1){Con_Printf("Usage: dbg guardtorch [on/off/auto | budget N]\n");return;}
    Con_Printf("Carried lights: %s, %s now; rule %s; %d torch rooms; %d guard registry records.\n",
        override<0?"auto":override?"on":"off",AW_GuardTorchWanted()?"out":"put away",guards_torch_cycle.value>=2?
        "dark hours outdoors only":guards_torch_cycle.value>0?"the original's (dark hours outdoors unless rain, thunder, "
        "blight, snow or a blizzard; the rooms where sleeping is allowed and the light is dim)":"off",
        torch_room_count,guard_count);
    AW_ItemsCarriedCounts(c);
    Con_Printf("Carriers: %lu (%lu their own light, %lu a tag torch, %lu bones from the stick figure), %lu holding it now; "
        "%lu put out in water, %lu put away; light models %lu/%lu.\n",c[0],c[1],c[2],c[3],c[4],c[5],c[6],c[7],c[8]);
    for(i=0;i<visible_count;i++)if(guards[i].active)active++;
    Con_Printf("Last guard frame: %s; aliases %d, eligible %d, admitted %d, frame skips %d, model skips %d, evicted %d.\n",
        last_gate,last_aliases,last_eligible,active,last_frames,last_models,last_evicted);
    for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].key<=GUARD_LIGHT_KEY &&
        cl_dlights[i].key>GUARD_LIGHT_KEY-GUARD_LIGHTS && cl_dlights[i].radius>0 && cl_dlights[i].die>=cl.time)lights++;
    /* the last line (the fixture reads it): the lights cast, of the budget, and what the budget left without one */
    Con_Printf("Guard lights: active %d; last selected %d/%d, outside range %d, contents rejects %d, trace rejects %d, untested/budget %d, beyond the budget %d (dbg guardtorch budget N).\n",
        lights,last_lights,last_budget,last_light_range,last_light_contents,last_light_trace,last_light_untested,
        last_light_beyond);
}
extern cvar_t aw_static_flames,aw_static_flames_nearest,aw_static_flame_pixels;
static int flame_depth_limit(void);
void AW_GuardTorchInit(void)
{
    aw_flame_depth_limit=flame_depth_limit;
    Cvar_RegisterVariable(&aw_static_flames_nearest);Cvar_RegisterVariable(&aw_static_flames);
    Cvar_RegisterVariable(&aw_static_flame_pixels);
    Cvar_RegisterVariable(&guards_torch_cycle);Cmd_AddCommand("aw_guardtorch",command);
}
static int automatic_night(void)
{
    int ms;
    if(guards_torch_cycle.value<=0 || !R_SkyExterior() || !AW_ClockEnsure())return 0;
    ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    return ms>=0 && ms<86400000 && (ms<21600000 || ms>72000000);
}
/* Night as the guard torches see it; the night lamps share it. */
int AW_GuardTorchNight(void){return automatic_night();}
/* ---- When people take their carried lights out (GUARD-TORCHES-57, NPC-CARRIED-LIGHTS-ONLY-GUARDS-69) ----
 * The original's rule (OpenMW, read, not copied; written down with the file and lines in aw_items.c above
 * AW_ItemsLeftHand): apps/openmw/mwworld/worldimp.cpp useTorches 3086-3104 at the player's cell, for every actor
 * (mwmechanics/actors.cpp 1543): outdoors the dark hours (mwworld/weather.cpp 1023-1028: before Weather_Sunrise_Time 6,
 * after the night start, Sunset_Time 18 + Sunset_Duration 2) in a weather that lets torches out (canUseTorches,
 * files/data-mw/scripts/omw/esmfallbacks.lua 318: no rain and no particles, or the ash storm); indoors (a
 * quasi-exterior is indoors) at any hour in a room where sleeping is allowed and the ambient light R + G + B is at
 * most 201. Before (v0.0.57 .. v0.0.69-dev8): outdoors only, and put away in an ash storm too. */
/* The dark hours at MS milliseconds into the day, each bound strict (weather.cpp 1025); 0 outside the day. Declared
 * here and in the fixture (tests/aga_guard_torch_test.c), as the functions below. */
int AW_CarriedLightHours(long ms);
int AW_CarriedLightHours(long ms){return ms>=0 && ms<86400000L && (ms<21600000L || ms>72000000L);}
/* PLACE 1 outdoors, 2 indoors, 0 not known; DARK the hours; WEATHER the weather in effect lets torches out; ROOM the
 * player's room is a torch room; CYCLE guards_torch_cycle (1 this rule, 2 the dark hours outdoors only, 0 never). */
int AW_CarriedLightsOut(int place,int dark,int weather,int room,int cycle);
int AW_CarriedLightsOut(int place,int dark,int weather,int room,int cycle)
{
    if(cycle<=0)return 0;
    if(place==1)return dark && (cycle>=2 || weather);
    if(place==2)return cycle<2 && room;
    return 0;
}
/* A room's key in world/torch-rooms.awt: the 32-bit FNV-1a hash of its cell id, A-Z folded to a-z (tools/
 * night_lighting.py torch_rooms keys it the same way). */
unsigned AW_CarriedLightRoomHash(const char *id);
unsigned AW_CarriedLightRoomHash(const char *id)
{
    unsigned h=2166136261u;int c;
    if(!id)return 0;
    while((c=(unsigned char)*id++)!=0)h=(h^(unsigned)(c>='A' && c<='Z'?c+32:c))*16777619u;
    return h;
}
/* 1 when HASH is among N ascending KEYS. */
int AW_CarriedLightRoomFind(const unsigned *keys,int n,unsigned hash);
int AW_CarriedLightRoomFind(const unsigned *keys,int n,unsigned hash)
{
    int lo=0,hi=n-1,mid;
    if(!keys)return 0;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(keys[mid]==hash)return 1;
        if(keys[mid]<hash)lo=mid+1;else hi=mid-1;
    }
    return 0;
}
/* The budget (GUARD_LIGHTS above) from the cvar's VALUE, 0..MAX; 2 (capped by MAX) when it is not a number. */
int AW_CarriedLightBudget(float value,int max);
int AW_CarriedLightBudget(float value,int max)
{
    if(!(value==value))return max<2?max:2;
    if(value<0)return 0;
    if(value>(float)max)return max;
    return (int)value;
}
/* The torch rooms (world/torch-rooms.awt, the image's night lighting tables, tools/night_lighting.py): "AWTR", u32
 * count (little-endian), then count ascending u32 keys (AW_CarriedLightRoomHash of the room's cell id): every
 * interior of the masters where sleeping is allowed and the ambient light is at most 201. Read once a session at the
 * first question indoors (4 bytes a room, about 3 KB; one file open, one read); an image without it lights no room. */
#define TORCH_ROOMS_MAX 8192
static unsigned *torch_rooms;
static int torch_rooms_read;
static void torch_rooms_load(void)
{
    FILE *file=NULL;byte head[8];int size,n,i,valid=1;
    torch_rooms_read=1;
    size=COM_FOpenFile("world/torch-rooms.awt",&file);
    if(!file)return;
    if(size<8 || fread(head,1,8,file)!=8 || memcmp(head,"AWTR",4))valid=0;
    n=valid?(int)((unsigned)head[4]|((unsigned)head[5]<<8)|((unsigned)head[6]<<16)|((unsigned)head[7]<<24)):0;
    if(!valid || n<0 || n>TORCH_ROOMS_MAX || size!=8+4*n || (n && !(torch_rooms=(unsigned *)AW_TryMalloc(4*(size_t)n)))){
        fclose(file);
        if(!valid || n<0 || n>TORCH_ROOMS_MAX || size!=8+4*n)Con_Printf("Torch rooms table invalid; no room lights people's lights.\n");
        return;
    }
    for(i=0;i<n && valid;i++){
        byte p[4];
        if(fread(p,1,4,file)!=4){valid=0;break;}
        torch_rooms[i]=(unsigned)p[0]|((unsigned)p[1]<<8)|((unsigned)p[2]<<16)|((unsigned)p[3]<<24);
        if(i && torch_rooms[i]<=torch_rooms[i-1])valid=0;
    }
    fclose(file);
    if(!valid){free(torch_rooms);torch_rooms=NULL;Con_Printf("Torch rooms table invalid; no room lights people's lights.\n");return;}
    torch_room_count=n;
}
/* 1 when the player's room is a torch room (its cell id, aw_hud.c AW_HudPlayerCell) */
static int torch_room_now(void)
{
    long x,y;char id[64];const char *region;
    if(AW_HudPlayerCell(&x,&y,id,sizeof(id),&region)!=2)return 0;
    if(!torch_rooms_read)torch_rooms_load();      /* at the first question indoors */
    return torch_room_count && AW_CarriedLightRoomFind(torch_rooms,torch_room_count,AW_CarriedLightRoomHash(id));
}
/* The rule now at the player's place. The clock is read for an exterior only. */
static int automatic_torch(void)
{
    int place,dark=0,ms;
    if(guards_torch_cycle.value<=0)return 0;
    if(R_SkyExterior()){
        place=1;
        if(AW_ClockEnsure()){ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");dark=AW_CarriedLightHours(ms);}
    }else place=2;
    return AW_CarriedLightsOut(place,dark,place==1 && AW_WeatherTorchesNow(),place==2 && torch_room_now(),
                               guards_torch_cycle.value>=2?2:1);
}
int AW_GuardTorchWanted(void){return override>0 || (override<0 && automatic_torch());}
static guard_asset_t *asset(entity_t *ent,edict_t **actor,int automatic)
{
    uintptr_t ptr=(uintptr_t)ent,base=(uintptr_t)cl_entities,offset;int index,i;
    edict_t *e;eval_t *source;
    if(ptr<base)return NULL;
    offset=ptr-base;
    if(offset%sizeof(entity_t) || offset/sizeof(entity_t)>=MAX_EDICTS)return NULL;
    index=(int)(offset/sizeof(entity_t));if(index<=0 || index>=sv.num_edicts)return NULL;
    e=EDICT_NUM(index);
    if(e->free || !e->v.classname || strcmp(pr_strings+e->v.classname,"aw_npc") ||
        AW_ActorIsDead(e) || e->v.waterlevel>=2 || (automatic && e->v.enemy))return NULL;
    /* Static scene actors do not run the stock swimming physics update. */
    {vec3_t torso;VectorCopy(e->v.origin,torso);torso[2]+=16;
     if(SV_PointContents(torso)<=CONTENTS_WATER)return NULL;}
    source=GetEdictFieldValue(e,"aw_source_id");if(!source || !source->string)return NULL;
    /* TES record IDs are case-insensitive; model paths remain byte-exact. */
    for(i=0;i<guard_count;i++)if(!Q_strcasecmp(guard_assets[i].source,pr_strings+source->string) &&
        !strcmp(guard_assets[i].base,ent->model->name)){
        if(automatic && !guard_assets[i].automatic)return NULL;
        *actor=e;return &guard_assets[i];
    }
    return NULL;
}
/* Registry pointers outlive map loads; model table slots do not. Verify
 * identity before checking cache, and retain warm companions in the current
 * map via Mod_ForName's allocation-free cached-alias path. Otherwise an
 * unreferenced slot can become an unrelated actor with a plausible frame count. */
static int cached_model(model_t **model,char *name)
{
    if(!*model || strcmp((*model)->name,name)){*model=NULL;return 0;}
    if(!Cache_Check(&(*model)->cache))return 0;
    if((*model)->needload)*model=Mod_ForName(name,false);
    return *model && Cache_Check(&(*model)->cache);
}
static int models(guard_asset_t *a)
{
    void *probe;int body_ready,held_ready;
    if(a->failed)return 0;
    body_ready=cached_model(&a->body_model,a->body);
    held_ready=cached_model(&a->held_model,a->held);
    if(body_ready && held_ready)goto validate;
    if(cl.time<a->retry_after && cl.time>=a->retry_after-3)return 0;
    /* The owned conversion ledger bounds each complete pair below 1 MiB.
     * Keep 2 MiB of hunk clearance for cache/staging and probe 1 MiB of
     * external Fast RAM on the target before the ordinary alias loader is entered.
     * This is optional equipment admission, not a general OOM guarantee. */
    probe=NULL;
    if(hunk_size-hunk_low_used-hunk_high_used>=2*1024*1024){
#ifdef AMIGA
        /* The SDK malloc failure path can trap before returning NULL. */
        probe=AllocMem(1024*1024,MEMF_FAST|MEMF_PUBLIC);
#else
        probe=AW_TryMalloc(1024*1024);
#endif
    }
    if(!probe){
        a->retry_after=cl.time+3;
        if(!a->warned){Con_Printf("Guard torch deferred: low memory; original pose retained.\n");a->warned=1;}
        return 0;
    }
#ifdef AMIGA
    FreeMem(probe,1024*1024);
#else
    free(probe);
#endif
    if(!body_ready)a->body_model=Mod_ForName(a->body,false);
    if(!held_ready)a->held_model=Mod_ForName(a->held,false);
validate:
    if(!a->body_model || !a->held_model || strcmp(a->body_model->name,a->body) ||
        strcmp(a->held_model->name,a->held) || a->body_model->type!=mod_alias ||
        a->held_model->type!=mod_alias || a->body_model->numframes!=a->frames ||
        a->held_model->numframes!=a->frames){
        a->failed=1;Con_Printf("Guard torch model mismatch: %s; retaining original pose.\n",a->source);return 0;
    }
    return Cache_Check(&a->body_model->cache) && Cache_Check(&a->held_model->cache);
}
/* Do not let an optional proxy trigger an unbudgeted lazy cache reload from
 * inside the renderer after a later actor/model load has evicted its pair. */
entity_t *AW_GuardTorchEntity(entity_t *entity)
{
    int i;guard_visible_t *g;
    for(i=0;i<visible_count;i++){
        g=&guards[i];
        if(entity!=&g->body && entity!=&g->held)continue;
        if(!g->active || !Cache_Check(&g->body.model->cache) || !Cache_Check(&g->held.model->cache)){
            int light;
            if(g->active)last_evicted++;
            g->active=0;
            /* A later alias load may evict only this pair. Other admitted
             * guards and the player's independent light remain valid. */
            if(g->light_key)for(light=0;light<MAX_DLIGHTS;light++)
                if(cl_dlights[light].key==g->light_key){
                    cl_dlights[light].radius=0;cl_dlights[light].die=-1;
                }
            g->light_key=0;
            return entity==&g->body?g->original:NULL;
        }
        return entity;
    }
    return entity;
}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 (aw_items.c): a carried light by its edict number: its flames, their count, its
 * reach against the torch's and whether it flickers; 0 when that entity is no carried light */
int AW_ItemsCarriedLight(int edict,float flames[AW_HELD_FLAMES][7],int *count,float *scale,int *flicker);
/* a client entity's edict number (the local server's entity of the same number), 0 for none */
static int entity_edict(const entity_t *ent)
{
    uintptr_t ptr=(uintptr_t)ent,base=(uintptr_t)cl_entities,offset;
    if(ptr<base)return 0;
    offset=ptr-base;
    if(offset%sizeof(entity_t) || offset/sizeof(entity_t)>=MAX_EDICTS)return 0;
    return (int)(offset/sizeof(entity_t))<sv.num_edicts?(int)(offset/sizeof(entity_t)):0;
}
void AW_GuardTorchUpdate(void)
{
    int i,j,initial,night,frame,best,budget,index;
    float distance;vec3_t forward,right,up,delta;guard_visible_t *g;guard_asset_t *a;
    edict_t *actor;entity_t *ent;trace_t trace;dlight_t *light;
    restore_list();clear_lights();
    last_aliases=last_eligible=last_frames=last_models=last_evicted=0;
    last_lights=last_light_range=last_light_contents=last_light_trace=last_light_untested=last_light_beyond=0;
    last_gate="inactive";
    if(!flame_pixels || override==0 || !r_drawentities.value || !sv.active ||
        cls.state!=ca_connected || svs.maxclients!=1 || cl.intermission || AW_GalleryActive())return;
    night=override>0 || automatic_torch();       /* the rule is read only when it decides */
    last_gate="automatic daytime/weather/disabled";if(override<0 && !night)return;
    last_gate=override>0?"forced on":"automatic night";
    initial=cl_numvisedicts;
    for(i=0;i<initial && visible_count<GUARD_VISIBLE && cl_numvisedicts<MAX_VISEDICTS;i++){
        ent=cl_visedicts[i];if(!ent || !ent->model || ent->model->type!=mod_alias)continue;
        last_aliases++;
        {   /* a carried light of any actor (aw_items.c AW_ItemsCarriedUpdate; SKEL-ITEM-TAGS-52, every carrier since
             * NPC-CARRIED-LIGHTS-ONLY-GUARDS-69): its flames are in its own model's space; the item entity carries
             * minus its true pitch (aw_items.c AW_ItemsPose), so the axes are the entity's with the pitch turned back.
             * Asked by the light's edict, never by its model: an own light's model is also the world's and the
             * player's (a lantern on a table has no flame of its own here). No proxy models. */
            float fl[CARRIED_FLAMES][7],reach;int count,flicker,k;vec3_t turned;
            if((index=entity_edict(ent))>0 && AW_ItemsCarriedLight(index,fl,&count,&reach,&flicker)){
                last_eligible++;
                g=&guards[visible_count++];g->original=ent;g->actor=EDICT_NUM(index);g->active=1;g->light_test=0;
                g->light_key=0;g->body=*ent;g->held=*ent;
                /* the tag's torch: one flame row of size 0 (the torch's own flame); anything else is an own light, its
                 * flames as they are (none: a light without one) */
                g->own=!(count==1 && !(fl[0][3]>0));g->flames=0;g->reach=reach;g->flicker=flicker;
                VectorCopy(ent->angles,turned);turned[0]=-turned[0];
                AngleVectors(turned,forward,right,up);
                VectorCopy(ent->origin,g->flame);    /* a light without a flame: lit from its model's place */
                for(k=0;k<count && k<CARRIED_FLAMES;k++){
                    for(j=0;j<3;j++)g->at[k][j]=ent->origin[j]+fl[k][0]*forward[j]-fl[k][1]*right[j]+fl[k][2]*up[j];
                    for(j=0;j<4;j++)g->shape[k][j]=fl[k][3+j];
                    g->flames++;
                }
                if(g->flames)VectorCopy(g->at[0],g->flame);
                VectorSubtract(g->flame,r_refdef.vieworg,delta);g->distance=DotProduct(delta,delta);
                continue;
            }
        }
        if(!guard_count)continue;
        a=asset(ent,&actor,override<0);if(!a)continue;
        last_eligible++;
        if(ent->frame<0 || ent->frame>=a->frames){last_frames++;continue;}
        if(!models(a)){last_models++;continue;}
        g=&guards[visible_count++];g->original=ent;g->actor=actor;g->active=1;g->light_test=0;g->light_key=0;
        g->own=g->flames=0;g->reach=1;g->flicker=1;
        g->body=*ent;g->body.model=a->body_model;g->held=*ent;g->held.model=a->held_model;
        frame=ent->frame;AngleVectors(ent->angles,forward,right,up);
        for(j=0;j<3;j++)g->flame[j]=ent->origin[j]+a->emitter[frame][0]*forward[j]-
            a->emitter[frame][1]*right[j]+a->emitter[frame][2]*up[j];
        VectorSubtract(g->flame,r_refdef.vieworg,delta);g->distance=DotProduct(delta,delta);
        cl_visedicts[i]=&g->body;cl_visedicts[cl_numvisedicts++]=&g->held;
    }
    /* The budget (GUARD_LIGHTS, aw_carried_lights): the nearest carried lights within range whose flame is in the
     * clear with a clear line to the eye; each flame is tested once a frame. */
    last_budget=budget=AW_CarriedLightBudget((float)aw_carried_lights,GUARD_LIGHTS);
    for(j=0;j<budget;j++){
        best=-1;distance=GUARD_LIGHT_RANGE;
        for(i=0;i<visible_count;i++){
            g=&guards[i];
            if(g->light_key || g->distance>=distance || g->light_test==1 || g->light_test==2)continue;
            if(!g->light_test){
                if(SV_PointContents(g->flame)!=CONTENTS_EMPTY){g->light_test=1;continue;}
                trace=SV_Move(g->flame,vec3_origin,vec3_origin,r_refdef.vieworg,MOVE_NOMONSTERS,g->actor);
                if(trace.startsolid || trace.allsolid || trace.fraction<1){g->light_test=2;continue;}
                g->light_test=3;
            }
            best=i;distance=g->distance;
        }
        if(best<0)break;
        g=&guards[best];light=CL_AllocDlight(GUARD_LIGHT_KEY-j);
        g->light_key=GUARD_LIGHT_KEY-j;
        VectorCopy(g->flame,light->origin);light->radius=AW_TorchLightRadius()*(aw_guard_torch_radius.value>=.1f?(aw_guard_torch_radius.value>2?2:aw_guard_torch_radius.value):.1f);light->minlight=16;
        /* an own light reaches as far as its record says against the torch's (never past it) */
        light->radius*=g->reach>0 && g->reach<1?g->reach:1;
        if(g->flicker)light->radius*=AW_LightFlicker((unsigned)best*13u+5u);   /* a flame's light flickers (aw_torch.h) */
        light->die=cl.time+.1;light->decay=0;
        last_lights++;
    }
    for(i=0;i<visible_count;i++){
        g=&guards[i];
        if(g->distance>=GUARD_LIGHT_RANGE)last_light_range++;
        else if(g->light_test==1)last_light_contents++;
        else if(g->light_test==2)last_light_trace++;
        else if(!g->light_test)last_light_untested++;
        else if(!g->light_key)last_light_beyond++;            /* in the clear, left without a light by the budget */
    }
}
/* One rising flame particle: projected, depth-tested, ordered-dither alpha.
 * Shared by guard torches and static fires; scale 1 is the guard size. */
/* rise: vertical travel scale; opacity: alpha multiplier; solid > 0 replaces the
 * ordered dither with a fixed alpha cut-off (large static flames). Guards: 1, 1, 0. */
/* Hearth colour table: when set, flame texels are recoloured by brightness
 * into a hot ramp (deep red, orange, yellow, near-white core). The torch flame
 * texture is reused for fires and turns brown in the converted palette. */
static const byte *flame_lut;
static byte hearth_lut[256];
static int hearth_lut_ready;
int AW_UIColor(int r,int g,int b);
static void hearth_lut_build(void)
{
    static const int ramp[5][3]={{130,30,8},{220,80,15},{255,150,30},{255,215,90},{255,248,200}};
    int i,lum,seg;float t,f;
    for(i=0;i<256;i++){
        lum=(host_basepal[i*3]*3+host_basepal[i*3+1]*6+host_basepal[i*3+2])/10;
        t=lum*1.6f/255.0f;if(t>1)t=1;t*=4;seg=(int)t;if(seg>3)seg=3;f=t-seg;
        hearth_lut[i]=(byte)AW_UIColor((int)(ramp[seg][0]+(ramp[seg+1][0]-ramp[seg][0])*f),
                                      (int)(ramp[seg][1]+(ramp[seg+1][1]-ramp[seg][1])*f),
                                      (int)(ramp[seg][2]+(ramp[seg+1][2]-ramp[seg][2])*f));
    }
    hearth_lut_ready=1;
}
/* 1 while a first-person held light's flame is drawn (AW_HeldFlameDraw): over the view model, as the torch's own
 * first-person flame (aw_torch.c AW_TorchDraw), no depth test and nothing written to the depth buffer */
static int flame_view;
/* HELD-LIGHT-OWN-MODEL-61 (aw_torch.h): the third-person held light's flames (aw_view.c) and the held light now
 * (aw_torch.c AW_HeldLight); NULL in fixtures without them */
int (*aw_view_held_flames)(vec3_t out[AW_HELD_FLAMES]);
const aw_held_light_t *(*aw_held_light_now)(void);
static void flame_particle(const vec3_t origin,int k,float scale,int core,int max_pixels,float rise,float opacity,int solid)
{
    static const int threshold[16]={0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5};
    int n,x,y,xx,yy,px,py,j,alpha,z;float age,depth,cx,cy,size;vec3_t delta;
    age=(float)fmod(cl.time*.833333+k/3.0,1.0);if(!isfinite(age) || age<0)age=0;
    VectorSubtract(origin,r_refdef.vieworg,delta);delta[2]+=age*2.7f*rise;
    depth=DotProduct(delta,vpn);if(!(depth>1))return;
    cx=aliasxcenter+DotProduct(delta,vright)*aliasxscale/depth;
    cy=aliasycenter-DotProduct(delta,vup)*aliasyscale/depth;
    size=aliasyscale/depth*1.5f*scale*(1-age*.3f);
    if(!isfinite(cx) || !isfinite(cy) || !isfinite(size) || size<1 ||
        cx<r_refdef.vrect.x-16 || cx>r_refdef.vrect.x+r_refdef.vrect.width+16 ||
        cy<r_refdef.vrect.y-16 || cy>r_refdef.vrect.y+r_refdef.vrect.height+16)return;
    n=size>=max_pixels?max_pixels:(int)size;if(n<2)n=2;x=(int)cx-n/2;y=(int)cy-n/2;z=(int)(32768/depth);
    for(yy=0;yy<n;yy++)for(xx=0;xx<n;xx++){
        px=x+xx;py=y+yy;
        if(px<0 || py<0 || px>=(int)vid.width || py>=(int)vid.height || px<r_refdef.vrect.x ||
            py<r_refdef.vrect.y || px>=r_refdef.vrect.x+r_refdef.vrect.width ||
            py>=r_refdef.vrect.y+r_refdef.vrect.height)continue;
        j=((yy*16/n)*16+xx*16/n)*2;alpha=(int)(flame_pixels[j+1]*(1-age*.6f)*opacity);
        if(alpha>(solid?solid:threshold[(py&3)*4+(px&3)]*16+7) && (flame_view || d_pzbuffer[py*d_zwidth+px]<=z)){
            byte c=AW_TorchFlameColor(flame_pixels[j],j,age,core);
            vid.buffer[py*vid.rowbytes+px]=flame_lut?flame_lut[c]:c;
            if(!flame_view)d_pzbuffer[py*d_zwidth+px]=z;
        }
    }
}

void AW_GuardTorchDraw(void)
{
    int i,k,core;
    vec3_t player_flame;
    if(!flame_pixels || !vid.buffer || !d_pzbuffer || d_zwidth<vid.width)return;
    core=AW_TorchFlameCoreColor();
    /* The player's held alias uses the same original flame pixels, world
     * projection and depth test. Its light keeps the existing player key. */
    if(aw_view_torch_emitter && aw_view_torch_emitter(player_flame)){
        for(k=0;k<3;k++)flame_particle(player_flame,k,1,core,16,1,1,0);
        if((rand()&1023)<(int)(host_frametime*6*1024))AW_EmberSpawn(player_flame,.8f,18);
    }
    /* a held candle, candlestick or lantern in third person: the flames its placed copy has (HELD-LIGHT-OWN-MODEL-61) */
    {
        vec3_t at[AW_HELD_FLAMES];const aw_held_light_t *own=aw_view_held_flames && aw_held_light_now?aw_held_light_now():NULL;
        int n=own?aw_view_held_flames(at):0;
        for(i=0;i<n && i<own->flames;i++){
            float shape[4];
            shape[0]=own->flame[i][3];shape[1]=own->flame[i][4];shape[2]=own->flame[i][5];shape[3]=own->flame[i][6];
            AW_HeldFlameDraw(at[i],shape,0);
        }
    }
    for(i=0;i<visible_count;i++){
        if(!guards[i].active)continue;
        if(guards[i].own){
            /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: an actor's own light: the flames its placed copy has, as the player's
             * own held light draws them (HELD-LIGHT-OWN-MODEL-61) */
            for(k=0;k<guards[i].flames;k++)AW_HeldFlameDraw(guards[i].at[k],guards[i].shape[k],0);
            continue;
        }
        for(k=0;k<3;k++)flame_particle(guards[i].flame,k,1,core,16,1,1,0);
        /* Torch embers (Quake particles): about three per second. */
        if((rand()&1023)<(int)(host_frametime*6*1024))AW_EmberSpawn(guards[i].flame,.8f,18);
    }
}

/* Static fires: flames for placed fires, candles, lanterns and braziers.
 * The scene converter writes an "aw_flame" entity (origin, aw_flame_size) for
 * each placed mesh with a particle emitter; their light is already baked into
 * the lightmaps, so only the visible flame is drawn here. The entity text is
 * read once per map load into a fixed table (forgotten at every server spawn
 * and every game reset: AW_StaticFlamesClear, NEWGAME-STATE-RESET-62);
 * at most STATIC_FLAME_DRAW within range are drawn each frame
 * (AW_StaticFlamesPick). aw_static_flames 0 turns them off. */
#define STATIC_FLAME_MAX 128
#define STATIC_FLAME_DRAW 12
#define STATIC_FLAME_RANGE (640.0f*640.0f)
#define STATIC_FLAME_PARTS 6
cvar_t aw_static_flames={"aw_static_flames","1",true};
/* dbg campfires off (aw_campfires 0, aw_lamps.c; r_campfires 0): no static flame outdoors. Interiors keep theirs. */
/* Which STATIC_FLAME_DRAW flames get the budget (FLAME-RANGE-NEAREST-32).
 * 0, the default: flames on screen, largest on screen first (size over
 * distance), so a hearth across the room is not crowded out by candles behind
 * the camera. 1: the earlier rule, the nearest within range in any direction. */
cvar_t aw_static_flames_nearest={"aw_static_flames_nearest","0",true};
/* The largest side, in pixels, of one particle of a placed flame (HEART-CHAMBER-FPS-NO-FOG-75; dbg flame pixels N;
 * saved): 64, the default, as before, the small three-particle flames keeping their own 48 under it; 8..63 lower it
 * for every placed flame, for the A/B on the target machines: a near hearth's six particles of 64 by 64 pixels are
 * 24,576 pixel steps a frame, at 32 a quarter of that. Out of range or not a number: the nearest end (64 for not a
 * number). A held light (AW_HeldFlameDraw) keeps its own sizes. Read once a frame, in AW_StaticFlamesDraw. */
cvar_t aw_static_flame_pixels={"aw_static_flame_pixels","64",true};
static int static_flame_cap(void)
{
    float v=aw_static_flame_pixels.value;
    if(!(v<64))return 64;           /* the default, above it, or not a number */
    if(!(v>=8))return 8;
    return (int)v;
}
/* Emitter particle k sits at angle k*2.39996 rad (golden angle) and radius
 * 0.45+0.55*frac(k*0.618034) of the authored spread (0 for the core). The
 * angles never change, so the cosine/sine products are constants, computed
 * once (anorms.h style) instead of every frame (ENGINE-FPU-UNIMPL-31).
 * tests/aga_static_flame_offsets_test.c checks them against the formula. */
const float aw_static_flame_offsets[STATIC_FLAME_PARTS][2]={
    {0.0f,0.0f},
    {-0.582459748f,0.533584237f},
    {0.0506890193f,-0.577617526f},
    {0.559622347f,0.729913831f},
    {-0.698827982f,-0.123603635f},
    {0.421530217f,-0.268152744f}};
/* HELD-LIGHT-OWN-MODEL-61: a held light's flame drawn as AW_StaticFlamesDraw draws a placed one of the same shape
 * (SIZE, PARTICLE, RISE, SPREAD: the aw_flame row's aw_flame_size and aw_flame_shape) */
void AW_HeldFlameDraw(const vec3_t origin,const float shape[4],int view)
{
    int k,core;vec3_t at;float scale=shape[0];
    if(!flame_pixels || !vid.buffer || (!view && (!d_pzbuffer || d_zwidth<vid.width)))return;
    core=AW_TorchFlameCoreColor();flame_view=view!=0;
    if(shape[1]>0){
        for(k=0;k<STATIC_FLAME_PARTS;k++){
            VectorCopy(origin,at);
            at[0]+=shape[3]*aw_static_flame_offsets[k][0];at[1]+=shape[3]*aw_static_flame_offsets[k][1];
            flame_particle(at,k,(shape[1]>scale*1.5f?shape[1]:scale*1.5f)/1.5f,core,64,shape[2]/2.7f,2,96);
        }
    }else for(k=0;k<3;k++)flame_particle(origin,k,scale,core,48,scale<2.5f?scale:2.5f,2,96);
    flame_view=0;
}
static aw_static_flame_t static_flames[STATIC_FLAME_MAX];
static int static_flame_count;
static model_t *static_flame_world;
/* TAKEN-LIGHT-FLAME-STAYS-60: a taken or disabled placement's flames go with it (aw_mwhost.c sets this to
 * AW_ObjectDisabled; the world change list keeps the state across saves and room re-entry, so a load hides them too). */
int (*aw_static_flame_gone)(unsigned int reference);
/* TAKEN-LIGHT-FLAME-61: an exterior frame map's flames name no placement (the CHIM frames are not re-keyed); the
 * area records' effect links do (aw_inventory.c AW_AreaEffectsApply): the reference of the map's aw_flame row ORDINAL
 * (its order among the map's aw_flame entities). Kept for the map they came with, whether the flames are read yet
 * or not. */
static unsigned flame_link[STATIC_FLAME_MAX];static model_t *flame_link_world;
static int window_on;static void window_rebuild(void);   /* FIREPIT-FLAMES-62, below */
void AW_StaticFlameLink(model_t *world,int ordinal,unsigned reference)
{
    int i;
    if(!world || ordinal<0 || ordinal>=STATIC_FLAME_MAX)return;
    if(flame_link_world!=world){memset(flame_link,0,sizeof(flame_link));flame_link_world=world;}
    flame_link[ordinal]=reference;
    if(static_flame_world==world){
        for(i=0;i<static_flame_count;i++)if(static_flames[i].ordinal==ordinal && !static_flames[i].named)
            static_flames[i].reference=reference;
        if(window_on)window_rebuild();   /* FIREPIT-FLAMES-62: the window's copy takes the link too */
    }
}
/* The aw_flame rows of an entity text into OUT (at most MAX; LINKS: the ordinal links of that map, or NULL).
 * Returns the rows kept; *dropped counts the rows past MAX. */
static int flames_parse(char *data,aw_static_flame_t *out,int max,const unsigned *links,int *dropped)
{
    char key[64];int flame,ordinal=0,count=0;vec3_t origin;float scale,shape[3];unsigned long reference;
    if(dropped)*dropped=0;
    while(data && (data=COM_Parse(data))!=NULL && com_token[0]=='{'){
        flame=0;origin[0]=origin[1]=origin[2]=0;scale=1;shape[0]=shape[1]=shape[2]=0;reference=0;
        while((data=COM_Parse(data))!=NULL && com_token[0]!='}'){
            strncpy(key,com_token,sizeof(key)-1);key[sizeof(key)-1]=0;
            if(!(data=COM_Parse(data)))break;
            if(!strcmp(key,"classname"))flame=!strcmp(com_token,"aw_flame");
            else if(!strcmp(key,"aw_ref")){double r=Q_strtod(com_token,NULL);reference=r>0 && r<=16777215.0?(unsigned long)r:0;}
            else if(!strcmp(key,"origin"))Q_sscanf(com_token,"%f %f %f",&origin[0],&origin[1],&origin[2]);
            else if(!strcmp(key,"aw_flame_size"))scale=(float)Q_strtod(com_token,NULL);
            else if(!strcmp(key,"aw_flame_shape") &&
                Q_sscanf(com_token,"%f %f %f",&shape[0],&shape[1],&shape[2])!=3)shape[0]=shape[1]=shape[2]=0;
        }
        if(flame && isfinite(scale) && scale>0 && scale<=16){
            if(count>=max){if(dropped)(*dropped)++;}
            else{
            aw_static_flame_t *f=&out[count++];
            VectorCopy(origin,f->origin);
            f->shape[0]=isfinite(shape[0]) && shape[0]>0 && shape[0]<64?shape[0]:0;
            f->shape[1]=isfinite(shape[1]) && shape[1]>=0 && shape[1]<128?shape[1]:0;
            f->shape[2]=isfinite(shape[2]) && shape[2]>=0 && shape[2]<64?shape[2]:0;
            f->named=reference!=0;
            f->ordinal=ordinal;
            f->reference=reference?(unsigned)reference:links && ordinal<STATIC_FLAME_MAX?links[ordinal]:0;
            f->scale=scale;
            }
        }
        if(flame)ordinal++;
        if(!data)break;
    }
    return count;
}
static void static_flames_load(model_t *world)
{
    static_flame_count=0;static_flame_world=world;
    if(flame_link_world!=world){memset(flame_link,0,sizeof(flame_link));flame_link_world=world;}
    if(!world || !world->entities)return;
    static_flame_count=flames_parse(world->entities,static_flames,STATIC_FLAME_MAX,flame_link,NULL);
}
/* ---- FIREPIT-FLAMES-62: the flames of every frame of a CHIM window ----
 * A CHIM region map is a window of up to four frames (chim_window.c); its map's entity text holds only its own
 * frame's aw_flame rows, so a frame entered by a streamed crossing showed none of its fires (the Ghostgate fire
 * pits). Each window slot keeps its frame's rows here, frame-local: the map's own frame from the loaded map (its
 * ordinal links kept), every other frame read once from its frame map's entity lump when it joins the window (one
 * file open and one read of that lump, at a crossing, never per frame). The drawn list is all slots' rows at their
 * slot's offset (frame-local -> session), rebuilt only when a slot or an offset changes. Without a window (rooms,
 * legacy maps) nothing changes. Cost: 4 x 64 x 44 + 384 x 44 bytes (28 KB) resident; per crossing one entity lump
 * read (a region frame map's: a few KB). The builder's frames carry at most 49 rows (v0.0.62 world). */
#define WINDOW_SLOTS 4
#define SLOT_FLAMES 64            /* tests/test_window_flames.py keeps it at or above the busiest frame's rows */
#define WINDOW_FLAMES (STATIC_FLAME_MAX+WINDOW_SLOTS*SLOT_FLAMES)
/* set by aw_debug.c at start-up (NULL in the host tests): chim_world.c Chim_WindowSlot (0: slot not used, no
 * window), Chim_MapFrame (a frame map's own frame), and aw_debug.c's frame map entity reader (the entity lump of
 * cell (cx, cy)'s frame map as a NUL-terminated malloc'd text, NULL when it cannot be read) */
int (*aw_chim_window_slot)(int slot,int *cx,int *cy,float *offset);
int (*aw_chim_map_frame)(const char *entities,int *cx,int *cy);
char *(*aw_frame_map_entities)(int cx,int cy);
static struct {int used,own,cx,cy,count;float offset[2];aw_static_flame_t f[SLOT_FLAMES];} flame_slot[WINDOW_SLOTS];
static aw_static_flame_t window_flames[WINDOW_FLAMES];
static int window_count,own_cx,own_cy,own_known;static model_t *own_world;
static unsigned long window_reads,window_rows,window_dropped,window_failed;
/* the aw_flame rows of frame (cx, cy) from its frame map's entity lump; -1 when it cannot be read */
static int frame_flames_read(int cx,int cy,aw_static_flame_t *out,int max)
{
    char *text;int n,dropped=0;
    if(!aw_frame_map_entities || !(text=aw_frame_map_entities(cx,cy)))return -1;
    n=flames_parse(text,out,max,NULL,&dropped);
    free(text);
    window_reads++;window_rows+=n;window_dropped+=dropped;
    return n;
}
static void window_rebuild(void)
{
    int i,k,n;const aw_static_flame_t *src;
    window_count=0;
    for(i=0;i<WINDOW_SLOTS;i++){
        if(!flame_slot[i].used)continue;
        src=flame_slot[i].own?static_flames:flame_slot[i].f;n=flame_slot[i].own?static_flame_count:flame_slot[i].count;
        for(k=0;k<n && window_count<WINDOW_FLAMES;k++){
            window_flames[window_count]=src[k];
            window_flames[window_count].origin[0]+=flame_slot[i].offset[0];
            window_flames[window_count++].origin[1]+=flame_slot[i].offset[1];
        }
    }
}
/* once a drawn frame: the window's slots against the kept ones (a few comparisons); reads a joined frame's rows */
static void window_update(void)
{
    int i,cx,cy,used,changed=0;float offset[2];
    window_on=0;
    if(!aw_chim_window_slot || !cl.worldmodel)return;
    if(own_world!=cl.worldmodel){
        own_world=cl.worldmodel;memset(flame_slot,0,sizeof(flame_slot));changed=1;
        own_known=aw_chim_map_frame && cl.worldmodel->entities && aw_chim_map_frame(cl.worldmodel->entities,&own_cx,&own_cy);
    }
    if(!own_known)return;
    for(i=0;i<WINDOW_SLOTS;i++){
        used=aw_chim_window_slot(i,&cx,&cy,offset);
        if(!used){if(flame_slot[i].used){flame_slot[i].used=0;changed=1;}continue;}
        if(!flame_slot[i].used || flame_slot[i].cx!=cx || flame_slot[i].cy!=cy){
            flame_slot[i].used=1;flame_slot[i].cx=cx;flame_slot[i].cy=cy;changed=1;
            flame_slot[i].own=cx==own_cx && cy==own_cy;
            flame_slot[i].count=0;
            if(!flame_slot[i].own){
                int n=frame_flames_read(cx,cy,flame_slot[i].f,SLOT_FLAMES);
                if(n<0){window_failed++;n=0;}
                flame_slot[i].count=n;
            }
            flame_slot[i].offset[0]=offset[0];flame_slot[i].offset[1]=offset[1];
        }else if(flame_slot[i].offset[0]!=offset[0] || flame_slot[i].offset[1]!=offset[1]){
            flame_slot[i].offset[0]=offset[0];flame_slot[i].offset[1]=offset[1];changed=1;
        }
        window_on=1;
    }
    if(changed)window_rebuild();
}
/* the flames to draw: the window's when the map runs one, else the loaded map's */
static const aw_static_flame_t *flame_list(int *count)
{
    if(window_on){*count=window_count;return window_flames;}
    *count=static_flame_count;return static_flames;
}
/* The flames a frame draws from (the loaded map's, read when it changes, or the window's): AW_StaticFlamesDraw's
 * first step, the host test's way in. */
const aw_static_flame_t *AW_StaticFlamesList(int *count)
{
    if(cl.worldmodel!=static_flame_world)static_flames_load(cl.worldmodel);
    window_update();
    return flame_list(count);
}
/* the window's flame counters, for the host test and a later report: reads, rows kept, rows past SLOT_FLAMES,
 * frames that could not be read, rows drawn from, window on */
void AW_StaticFlamesWindowCounts(unsigned long *counts)
{
    counts[0]=window_reads;counts[1]=window_rows;counts[2]=window_dropped;counts[3]=window_failed;
    counts[4]=(unsigned long)window_count;counts[5]=(unsigned long)window_on;
}
/* NEWGAME-STATE-RESET-62: the flame list, its ordinal links and the CHIM window's slots name the map they were read
 * from by its world model's slot alone, and a slot does not tell a new map: once the session has loaded as many models
 * as the model table's static base (model.c Mod_FindName, ENGINE-MODEL-TABLE-58), a world of another name takes an
 * unreferenced slot, often the one the last world had (ROOM-AIM-ROWS-OUTDOORS-AFTER-COURTYARD-68). After a played game
 * and a New Game the census office got the docks' slot on the way through the opening: the list was never read again,
 * the office drew the docks' outdoor flames (none in reach) and its hearth fire and candles were not drawn. Every server
 * spawn (sv_main.c SV_SpawnServer, before the new map's first frame links a flame) and every game reset (the reset
 * registry, aw_loadfail.c) forgets them, so the next frame reads the loaded map's own: as at boot, nothing read. Cost:
 * a few stores per map load; the read itself is the one there was. Declared here and at the callers, not in a header
 * the CHIM stages key. */
void AW_StaticFlamesClear(void);
unsigned long AW_StaticFlamesDigest(void);
void AW_StaticFlamesClear(void)
{
    static_flame_world=NULL;static_flame_count=0;
    flame_link_world=NULL;memset(flame_link,0,sizeof(flame_link));
    own_world=NULL;own_known=0;memset(flame_slot,0,sizeof(flame_slot));window_count=0;window_on=0;
}
/* the reset registry's digest of the above (aw_loadfail.c): 0 when nothing is read, as at boot */
unsigned long AW_StaticFlamesDigest(void)
{
    return (static_flame_world?1UL:0)|(flame_link_world?2UL:0)|(own_world?4UL:0)|(window_on?8UL:0)|
           ((unsigned long)(static_flame_count+window_count)<<4);
}
/* Drawn particle size of a flame in map units: the authored size or
 * flame_particle's 1.5*scale, whichever is larger. */
static float flame_size(const aw_static_flame_t *f)
{
    return f->shape[0]>f->scale*1.5f?f->shape[0]:f->scale*1.5f;
}
/* How far a particle of this flame can land from its origin. */
static float flame_reach(const aw_static_flame_t *f)
{
    return flame_size(f)+f->shape[2]+(f->shape[0]>0?f->shape[1]:2.7f*(f->scale<2.5f?f->scale:2.5f));
}
/* Could any particle within reach of this origin land in the view rectangle?
 * Same projection as flame_particle; flames behind the camera never can. */
static int flame_reach_on_screen(const vec3_t delta,float reach)
{
    float depth=DotProduct(delta,vpn),x,y,margin;
    if(depth<=-reach)return 0;
    if(depth<=1)return 1; /* the flame straddles the camera plane: flame_particle decides */
    x=DotProduct(delta,vright)*aliasxscale/depth;y=DotProduct(delta,vup)*aliasyscale/depth;
    margin=16+reach*(aliasxscale>aliasyscale?aliasxscale:aliasyscale)/depth;
    return aliasxcenter+x>=r_refdef.vrect.x-margin && aliasxcenter+x<=r_refdef.vrect.x+r_refdef.vrect.width+margin &&
           aliasycenter-y>=r_refdef.vrect.y-margin && aliasycenter-y<=r_refdef.vrect.y+r_refdef.vrect.height+margin;
}
static int flame_on_screen(const aw_static_flame_t *f,const vec3_t delta)
{
    return flame_reach_on_screen(delta,flame_reach(f));
}
/* Choose at most STATIC_FLAME_DRAW flames within STATIC_FLAME_RANGE into
 * chosen[], best first; returns the count. nearest: the earlier rule (nearest
 * first, in any direction). Otherwise only flames on screen, ranked by drawn
 * size over distance (distance squared over size squared, smallest first). */
int AW_StaticFlamesPick(const aw_static_flame_t *flames,int count,int nearest,int *chosen)
{
    int i,j,n=0;float key[STATIC_FLAME_DRAW],d,k,size;vec3_t delta;
    for(i=0;i<count;i++){
        VectorSubtract(flames[i].origin,r_refdef.vieworg,delta);d=DotProduct(delta,delta);
        if(d>STATIC_FLAME_RANGE)continue;
        /* the placement it burns on was taken: no flame (one sorted-list lookup, flames in range only) */
        if(flames[i].reference && aw_static_flame_gone && aw_static_flame_gone(flames[i].reference))continue;
        if(nearest)k=d;
        else {
            if(!flame_on_screen(&flames[i],delta))continue;
            size=flame_size(&flames[i]);k=d/(size*size);
        }
        /* keep the STATIC_FLAME_DRAW best, sorted by key */
        if(n<STATIC_FLAME_DRAW)j=n++;
        else if(k>=key[STATIC_FLAME_DRAW-1])continue;
        else j=STATIC_FLAME_DRAW-1;
        for(;j>0 && key[j-1]>k;j--){key[j]=key[j-1];chosen[j]=chosen[j-1];}
        key[j]=k;chosen[j]=i;
    }
    return n;
}
/* aw_fog.c fog-exact far test (aw_cull 2 and up): the smallest z-buffer value
 * (32768/depth, as flame_particle writes it) any flame particle drawn after
 * the fog pass can have this frame. Geometry whose values are at most this
 * hides no flame, so leaving it out cannot reveal one. Every flame that could
 * be drawn counts (all static fires in range, every listed guard torch, the
 * player's torch), each at its origin's depth plus the farthest a particle
 * travels from it (flame_on_screen's reach). 32767 when none can be drawn. */
static int flame_limit(const vec3_t origin,float reach,int limit)
{
    vec3_t delta;float depth;int z;
    VectorSubtract(origin,r_refdef.vieworg,delta);
    if(!flame_reach_on_screen(delta,reach))return limit;
    depth=DotProduct(delta,vpn)+reach+1;
    if(!(depth>1))return limit;
    z=(int)(32768/depth);
    return z<limit?z:limit;
}
static int flame_depth_limit(void)
{
    int i,limit=32767;vec3_t delta,player;const aw_static_flame_t *f;
    if(!flame_pixels)return limit;
    if(aw_view_torch_emitter && aw_view_torch_emitter(player))limit=flame_limit(player,4.2f,limit);
    {vec3_t at[AW_HELD_FLAMES];int n=aw_view_held_flames && aw_held_light_now && aw_held_light_now()?aw_view_held_flames(at):0;
     for(i=0;i<n;i++)limit=flame_limit(at[i],4.2f,limit);}
    for(i=0;i<visible_count;i++)if(guards[i].active){
        int k;
        if(!guards[i].own){limit=flame_limit(guards[i].flame,4.2f,limit);continue;}
        /* an own light's flames (AW_HeldFlameDraw): each reaches its particle, rise and spread past the torch's */
        for(k=0;k<guards[i].flames;k++)
            limit=flame_limit(guards[i].at[k],4.2f+guards[i].shape[k][1]+guards[i].shape[k][2]+guards[i].shape[k][3],limit);
    }
    if(aw_static_flames.value && cl.worldmodel && (r_campfires || !R_SkyExterior())){
        /* Not read yet for this map (AW_StaticFlamesDraw reads it): unknown
         * flames, so nothing may be left out this frame. */
        int n;const aw_static_flame_t *list;
        if(cl.worldmodel!=static_flame_world)return 0;
        list=flame_list(&n);
        for(i=0;i<n;i++){
            f=&list[i];
            VectorSubtract(f->origin,r_refdef.vieworg,delta);
            if(DotProduct(delta,delta)>STATIC_FLAME_RANGE)continue;
            limit=flame_limit(f->origin,flame_reach(f),limit);
        }
    }
    return limit;
}
void AW_StaticFlamesDraw(void)
{
    int i,k,count,core,chosen[STATIC_FLAME_DRAW],listed,cap,small;aw_static_flame_t *list;
    if(!aw_static_flames.value || !cl.worldmodel)return;
    if(!r_campfires && R_SkyExterior())return;      /* dbg campfires off: no fire outdoors */
    list=(aw_static_flame_t *)AW_StaticFlamesList(&listed);              /* FIREPIT-FLAMES-62: every frame's of the window */
    if(!listed || !flame_pixels || !vid.buffer || !d_pzbuffer || d_zwidth<vid.width)return;
    count=AW_StaticFlamesPick(list,listed,aw_static_flames_nearest.value!=0,chosen);
    core=AW_TorchFlameCoreColor();
    cap=static_flame_cap();small=cap<48?cap:48;     /* a particle's largest side (aw_static_flame_pixels) */
    for(i=0;i<count;i++){
        float scale=list[chosen[i]].scale,*shape=list[chosen[i]].shape;
        if(shape[0]>0){
            /* Emitter shape from the original mesh: STATIC_FLAME_PARTS particles
             * of the authored size, spread over the authored cone and lifted by
             * the authored rise (flame_particle lifts by age*2.7*rise). */
            vec3_t at;
            if(shape[0]>=4){if(!hearth_lut_ready)hearth_lut_build();flame_lut=hearth_lut;}
            for(k=0;k<STATIC_FLAME_PARTS;k++){
                VectorCopy(list[chosen[i]].origin,at);
                at[0]+=shape[2]*aw_static_flame_offsets[k][0];at[1]+=shape[2]*aw_static_flame_offsets[k][1];
                flame_particle(at,k,(shape[0]>scale*1.5f?shape[0]:scale*1.5f)/1.5f,core,cap,shape[1]/2.7f,2,96);
            }
            flame_lut=NULL;
            /* Hearth embers (Quake particles): about 8 per second per fire. */
            if(shape[0]>=4 && (rand()&1023)<(int)(host_frametime*8*1024))
                AW_EmberSpawn(list[chosen[i]].origin,shape[2]+shape[0]*0.5f,shape[1]*1.2f);
            continue;
        }
        for(k=0;k<3;k++)
            flame_particle(list[chosen[i]].origin,k,scale,core,small,scale<2.5f?scale:2.5f,2,96);
    }
}
