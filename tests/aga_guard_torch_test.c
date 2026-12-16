/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "r_local.h"
#include "aw_state.h"
#include "aw_torch.h"
#include <assert.h>
#include <stdlib.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
entity_t cl_entities[MAX_EDICTS],*cl_visedicts[MAX_VISEDICTS];int cl_numvisedicts;
int (*aw_view_torch_emitter)(vec3_t out);
int (*aw_flame_depth_limit)(void);   /* aw_fog.c */
/* r_light.c: dbg campfires (aw_lamps.c); weak, so a fixture that links r_light.c (the guard light surface
 * test includes this file) takes the engine's */
__attribute__((weak)) int r_campfires=1;
dlight_t cl_dlights[MAX_DLIGHTS];viddef_t vid;refdef_t r_refdef;
vec3_t vpn,vup,vright;float aliasxcenter,aliasycenter,aliasxscale,aliasyscale;
short *d_pzbuffer;unsigned int d_zwidth;aw_state_t aw_state;
cvar_t r_drawentities={"r_drawentities","1",false,false,1};
cvar_t aw_torch_strength={"aw_torch_strength","0.7",true,false,.7f};cvar_t aw_guard_torch_radius={"aw_guard_torch_radius","1",true,false,1};
void Cvar_SetValue(char *n,float v){(void)n;aw_guard_torch_radius.value=v;}
char strings[]="\0aw_npc\0aw_corpse\0guard_a\0guard_b\0ordinary_npc\0";char *pr_strings=strings;
static edict_t actors[40];static eval_t source[40];
/* ACTOR-HEALTH-STATES-74: a guard's death as the engine reads it (aw_actorhealth.c AW_ActorIsDead; an actor's
 * entity carries no deadflag): the guard marked dead here */
static edict_t *dead_guard;
int AW_ActorIsDead(edict_t *e){return e && e==dead_guard;}
static byte registry[8+(AW_GUARD_TORCH_TYPES+1)*(260+21*12)],torch[716],pixels[336*210];static short depths[320*200];
static int registry_size,argc_=1,clock_ms,exterior=1,gallery,liquid,blocked_x=-1;
static const char *argument="";static cvar_t *cycle;static void(*cmd)(void);
static float universal_radius=192;
float AW_TorchLightRadius(void){return universal_radius;}
int AW_TorchFlameCoreColor(void){return -1;}
float AW_LightFlicker(unsigned seed){(void)seed;return 1;}   /* steady here: the radii under test are the torch's */
/* aw_guard_torch.c's own rule and budget (NPC-CARRIED-LIGHTS-ONLY-GUARDS-69), declared where they are used */
int AW_CarriedLightHours(long ms);
int AW_CarriedLightsOut(int place,int dark,int weather,int room,int cycle);
unsigned AW_CarriedLightRoomHash(const char *id);
int AW_CarriedLightRoomFind(const unsigned *keys,int n,unsigned hash);
int AW_CarriedLightBudget(float value,int max);
extern int aw_carried_lights;
/* no skeletal guard carries a torch item here (aw_items.c; the baked registry's guards are under test) */
int AW_ItemsLightEmitter(const struct model_s *item,float out[3]){(void)item;(void)out;return 0;}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: one actor's own carried light (aw_items.c AW_ItemsCarriedLight) at edict
 * carried_edict (0: none), with its flames, reach and flicker; the carriers' counts (dbg guardtorch) */
static int carried_edict,carried_flames=2;static float carried_reach=.5f;
int AW_ItemsCarriedLight(int edict,float flames[AW_HELD_FLAMES][7],int *count,float *scale,int *flicker)
{
    int k;
    *count=0;*scale=1;*flicker=1;
    if(!carried_edict || edict!=carried_edict)return 0;
    for(k=0;k<carried_flames;k++){
        memset(flames[k],0,sizeof(flames[k]));flames[k][2]=4+k;
        flames[k][3]=.8f;flames[k][4]=1.5f;flames[k][5]=2.7f;flames[k][6]=.5f;   /* a candle's emitter shape */
    }
    *count=carried_flames;*scale=carried_reach;*flicker=0;return 1;
}
void AW_ItemsCarriedCounts(unsigned long counts[9]){int k;for(k=0;k<9;k++)counts[k]=0;counts[8]=8;}
/* the player's cell (aw_hud.c): KIND 1 outdoors, 2 indoors (CELL_NAME its id), 0 not known */
static int cell_kind;static const char *cell_name="";
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region)
{
    (void)x;(void)y;*region=NULL;
    if(size>0){strncpy(id,cell_name,(size_t)size-1);id[size-1]=0;}
    return cell_kind;
}
/* the torch rooms table the image carries (world/torch-rooms.awt), ROOMS_SIZE bytes; 0: the image has none */
static byte rooms[8+4*4];static int rooms_size;
static void room_table(const unsigned *keys,int n)
{
    int i;memcpy(rooms,"AWTR",4);rooms[4]=(byte)n;rooms[5]=rooms[6]=rooms[7]=0;
    for(i=0;i<n;i++){rooms[8+4*i]=(byte)keys[i];rooms[9+4*i]=(byte)(keys[i]>>8);rooms[10+4*i]=(byte)(keys[i]>>16);rooms[11+4*i]=(byte)(keys[i]>>24);}
    rooms_size=8+4*n;
}
/* the weather in effect lets torches out (aw_weather.c AW_WeatherTorchesNow) */
static int torches=1;int AW_WeatherTorchesNow(void){return torches;}
byte AW_TorchFlameColor(byte original,int texel,float age,int core){return original;}
double host_frametime;void AW_EmberSpawn(const vec3_t org,float spread,float rise){(void)org;(void)spread;(void)rise;}
static model_t base,body,held,body_b,held_b;static int model_loads,broken_model;
int hunk_size=8*1024*1024,hunk_low_used,hunk_high_used;
void *Cache_Check(cache_user_t *c){return c->data;}
static void put16(byte*p,unsigned n){p[0]=n>>8;p[1]=n;}
static void put32(byte*p,int n){unsigned v=(unsigned)n;p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static int add_record(int at,const char *id,int automatic,int frames)
{
    int i;byte*p=registry+at;memset(p,0,260+frames*12);
    strcpy((char*)p,id);strcpy((char*)p+64,"progs/original.mdl");strcpy((char*)p+128,"progs/heldbody.mdl");
    strcpy((char*)p+192,"progs/heldtorch.mdl");put16(p+256,frames);put16(p+258,automatic);
    if(!strcmp(id,"guard_b")){strcpy((char*)p+128,"progs/heldbody_b.mdl");strcpy((char*)p+192,"progs/heldtorch_b.mdl");}
    for(i=0;i<frames;i++){put32(p+260+i*12+8,25*65536);}
    put32(p+260+7*12,2*65536);put32(p+260+7*12+4,3*65536);
    return at+260+frames*12;
}
static void make_registry(int frames)
{
    memset(registry,0,sizeof registry);memcpy(registry,"AWG1",4);put16(registry+4,2);
    registry_size=add_record(8,"guard_a",1,frames);registry_size=add_record(registry_size,"guard_b",0,frames);
}
int COM_FOpenFile(char *name,FILE **file)
{
    if(!strcmp(name,"world/torch-rooms.awt")){   /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 */
        if(!rooms_size){*file=NULL;return -1;}
        *file=tmpfile();assert(*file);assert(fwrite(rooms,1,rooms_size,*file)==(size_t)rooms_size);rewind(*file);
        return rooms_size;
    }
    assert(!strcmp(name,"gfx/guard-torches.awg"));*file=tmpfile();assert(*file);assert(fwrite(registry,1,registry_size,*file)==(size_t)registry_size);rewind(*file);return registry_size;
}
/* each cvar takes its default, as Cvar_RegisterVariable does; the cycle's is kept for the test */
void Cvar_RegisterVariable(cvar_t *v){if(!strcmp(v->name,"guards_torch_cycle"))cycle=v;v->value=(float)strtod(v->string,NULL);}
void Cmd_AddCommand(char*n,void(*f)(void)){assert(!strcmp(n,"aw_guardtorch"));cmd=f;}
int Cmd_Argc(void){return argc_;}char *Cmd_Argv(int n){assert(n==1);return (char*)argument;}
void Con_Printf(char*f,...){}
int Q_strcasecmp(char*a,char*b){while(*a && *b){int x=*a++,y=*b++;if(x>='A'&&x<='Z')x+=32;if(y>='A'&&y<='Z')y+=32;if(x!=y)return x-y;}return *a-*b;}
int AW_ClockEnsure(void){return 1;}
/* GUARD-TORCHES-57: what falls at the player (aw_weather.c); torches go away in rain, snow and storms */
static int falling;int AW_WeatherFalling(int *s){if(s)*s=falling?4:0;return falling;}
int32_t AW_StateGet(const aw_state_t*s,int kind,const char*id){assert(kind==AW_GLOBAL && !strcmp(id,"amiwind:clock:ms"));return clock_ms;}
int R_SkyExterior(void){return exterior;}int AW_GalleryActive(void){return gallery;}
edict_t *EDICT_NUM(int n){assert(n>=0 && n<40);return &actors[n];}
eval_t *GetEdictFieldValue(edict_t*e,char*n){assert(!strcmp(n,"aw_source_id"));return &source[e-actors];}
int SV_PointContents(vec3_t p){return liquid?CONTENTS_WATER:CONTENTS_EMPTY;}
trace_t SV_Move(vec3_t a,vec3_t lo,vec3_t hi,vec3_t b,int type,edict_t*skip){trace_t t;assert(type==MOVE_NOMONSTERS);assert(skip>=actors && skip<actors+40);memset(&t,0,sizeof t);t.fraction=(int)a[0]==blocked_x?0:1;return t;}
model_t *Mod_ForName(char*name,qboolean crash){model_t *m;assert(!crash);model_loads++;if(!strcmp(name,"progs/heldbody.mdl")){if(broken_model)return NULL;m=&body;}else if(!strcmp(name,"progs/heldbody_b.mdl"))m=&body_b;else if(!strcmp(name,"progs/heldtorch_b.mdl"))m=&held_b;else{assert(!strcmp(name,"progs/heldtorch.mdl"));m=&held;}strcpy(m->name,name);m->cache.data=m;m->needload=false;return m;}
dlight_t *CL_AllocDlight(int key){int i;for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].key==key)break;if(i==MAX_DLIGHTS){for(i=0;i<MAX_DLIGHTS;i++)if(!cl_dlights[i].radius)break;}assert(i<MAX_DLIGHTS);memset(&cl_dlights[i],0,sizeof cl_dlights[i]);cl_dlights[i].key=key;return &cl_dlights[i];}
static int lights(void){int i,n=0;for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].radius>0 && cl_dlights[i].key<0)n++;return n;}
static int light_x(int x){int i;for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].radius>0 && (int)cl_dlights[i].origin[0]==x)return 1;return 0;}
static void set_command(const char *s){argc_=2;argument=s;cmd();argc_=1;}
static void scene(int count){int i;cl_numvisedicts=count;for(i=1;i<=count;i++){cl_visedicts[i-1]=&cl_entities[i];}}
static void npc(int i,int id,int x){entity_t*e=&cl_entities[i];memset(e,0,sizeof *e);e->model=&base;e->origin[0]=x;actors[i].v.classname=1;source[i].string=id;actors[i].v.origin[0]=x;}
static int changed(void){int i,n=0;for(i=0;i<320*200;i++)if(pixels[(i/320)*336+i%320])n++;return n;}
int main(void)
{
    int i,oldloads;
    strcpy(base.name,"progs/original.mdl");base.type=body.type=held.type=body_b.type=held_b.type=mod_alias;base.numframes=body.numframes=held.numframes=body_b.numframes=held_b.numframes=8;
    sv.active=1;sv.num_edicts=40;svs.maxclients=1;cls.state=ca_connected;cl.time=1;
    make_registry(8);for(i=204;i<716;i+=2){torch[i]=220;torch[i+1]=255;}
    AW_GuardTorchInit();assert(aw_flame_depth_limit);assert(cycle && cycle->archive && cycle->value==1 && cmd);
    AW_GuardTorchLoadAssets(torch);npc(1,18,100);npc(2,18,80);npc(3,18,120);npc(4,26,140);
    /* Actual string offsets are bound, never inferred from display names. */
    source[1].string=source[2].string=source[3].string=(int)(strstr(strings+18,"guard_a")-strings);
    source[4].string=(int)(strstr(strings+26,"guard_b")-strings);
    assert(source[1].string>0 && source[4].string>0);
    /* Mixed casing applies to every guard type, both auto and forced equipment. */
    strings[source[1].string]='G';strings[source[4].string]='G';
    scene(4);clock_ms=72000000;AW_GuardTorchUpdate();assert(!lights() && cl_numvisedicts==4);
    clock_ms++;AW_GuardTorchUpdate();assert(lights()==2 && cl_numvisedicts==7);
    assert(light_x(80)&&light_x(100)&&!light_x(120));assert(cl_visedicts[0]->model==&body);
    assert(cl_entities[1].model==&base && actors[1].v.frame==0); /* No server/base mutation. */
    assert(cl_visedicts[0]->origin[0]==100 && cl_visedicts[4]->model==&held);
    oldloads=model_loads;AW_GuardTorchUpdate();assert(model_loads==oldloads && cl_numvisedicts==7);
    /* Mod_ClearAll leaves cached aliases in unreferenced table slots. A
     * reused body slot can contain another valid 8-frame actor: cache and
     * frame counts alone must never admit it as guard equipment. */
    strcpy(body.name,"progs/unrelated_actor.mdl");body.needload=true;
    strcpy(held.name,"progs/unrelated_prop.mdl");held.needload=true;
    AW_GuardTorchUpdate();
    assert(!strcmp(cl_visedicts[0]->model->name,"progs/heldbody.mdl"));
    assert(!strcmp(cl_visedicts[4]->model->name,"progs/heldtorch.mdl"));
    /* Even without slot reuse, visiting another map marks the surviving
     * cache entries unreferenced. Optional companions must retain their
     * model table slots before unrelated models are loaded this frame. */
    body.needload=held.needload=(qboolean)2;oldloads=model_loads;
    AW_GuardTorchUpdate();assert(!body.needload && !held.needload);
    assert(model_loads==oldloads+2);
    oldloads=model_loads;AW_GuardTorchUpdate();assert(model_loads==oldloads);
    blocked_x=80;AW_GuardTorchUpdate();assert(lights()==2 && !light_x(80)&&light_x(100)&&light_x(120));blocked_x=-1;
    clock_ms=21600000;AW_GuardTorchUpdate();assert(!lights() && cl_numvisedicts==4);
    clock_ms--;AW_GuardTorchUpdate();assert(lights()==2);
    /* GUARD-TORCHES-57, NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 (OpenMW useTorches, canUseTorches): dark in a weather that
     * puts torches away (rain, thunder, blight, snow, a blizzard; aw_weather_rules.c AW_WeatherTorchesOf, which lets
     * the ash storm keep them out): put away; forced on stays on */
    assert(AW_GuardTorchNight() && AW_GuardTorchWanted());
    torches=0;AW_GuardTorchUpdate();assert(!lights() && cl_numvisedicts==4 && AW_GuardTorchNight() && !AW_GuardTorchWanted());
    cycle->value=2;AW_GuardTorchUpdate();assert(lights()==2);cycle->value=1;   /* the earlier rule, dark hours only */
    set_command("on");AW_GuardTorchUpdate();assert(lights()==2 && AW_GuardTorchWanted());set_command("auto");
    torches=1;AW_GuardTorchUpdate();assert(lights()==2);
    cycle->value=0;AW_GuardTorchUpdate();assert(!lights());
    set_command("on");AW_GuardTorchUpdate();assert(cl_numvisedicts==8 && lights()==2);
    set_command("garbage");AW_GuardTorchUpdate();assert(cl_numvisedicts==8);
    set_command("off");AW_GuardTorchUpdate();assert(!lights() && cl_numvisedicts==4);
    for(i=0;i<3;i++){const char *on[]={"1","true","ON"};const char*off[]={"0","false","OFF"};set_command(on[i]);AW_GuardTorchUpdate();assert(lights()==2);set_command(off[i]);AW_GuardTorchUpdate();assert(!lights());}
    cycle->value=1;set_command("auto");exterior=0;AW_GuardTorchUpdate();assert(!lights());
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: indoors (a quasi-exterior too) lights are out at any hour in a torch room
     * (sleeping allowed, ambient at most 201: the image's world/torch-rooms.awt, read at the first question indoors),
     * never in another room, never with the earlier rule, never where the place is not known. BEFORE: never indoors. */
    {
        unsigned keys[2]={0x11111111u,0xeb7103fau};int was=clock_ms;
        assert(AW_CarriedLightRoomHash("test cave")==0xeb7103fau && AW_CarriedLightRoomHash("Test CAVE")==0xeb7103fau);
        assert(AW_CarriedLightRoomHash("bright hall")==0xaf8208d4u && AW_CarriedLightRoomHash(NULL)==0);
        assert(AW_CarriedLightRoomFind(keys,2,0xeb7103fau) && AW_CarriedLightRoomFind(keys,2,0x11111111u));
        assert(!AW_CarriedLightRoomFind(keys,2,0xaf8208d4u) && !AW_CarriedLightRoomFind(keys,0,0xeb7103fau));
        assert(!AW_CarriedLightRoomFind(NULL,2,0xeb7103fau));
        room_table(keys,2);cell_kind=2;clock_ms=43200000;              /* noon: indoors the hour does not matter */
        cell_name="Test Cave";AW_GuardTorchUpdate();assert(lights()==2 && AW_GuardTorchWanted());
        cell_name="Bright Hall";AW_GuardTorchUpdate();assert(!lights() && !AW_GuardTorchWanted());
        cell_name="Test Cave";cycle->value=2;AW_GuardTorchUpdate();assert(!lights());cycle->value=1;
        cycle->value=0;AW_GuardTorchUpdate();assert(!lights());cycle->value=1;
        cell_kind=0;AW_GuardTorchUpdate();assert(!lights());
        /* outdoors the room never counts: noon is day */
        exterior=1;cell_kind=2;AW_GuardTorchUpdate();assert(!lights());exterior=0;cell_kind=0;clock_ms=was;
        /* the rule's own cases (OpenMW worldimp.cpp useTorches, weather.cpp useTorches) */
        assert(AW_CarriedLightHours(0) && AW_CarriedLightHours(21599999) && !AW_CarriedLightHours(21600000));
        assert(!AW_CarriedLightHours(72000000) && AW_CarriedLightHours(72000001) && AW_CarriedLightHours(86399999));
        assert(!AW_CarriedLightHours(-1) && !AW_CarriedLightHours(86400000) && !AW_CarriedLightHours(43200000));
        assert(AW_CarriedLightsOut(1,1,1,0,1) && !AW_CarriedLightsOut(1,1,0,0,1) && !AW_CarriedLightsOut(1,0,1,1,1));
        assert(AW_CarriedLightsOut(1,1,0,0,2) && !AW_CarriedLightsOut(1,1,1,1,0));
        assert(AW_CarriedLightsOut(2,0,0,1,1) && !AW_CarriedLightsOut(2,1,1,0,1) && !AW_CarriedLightsOut(2,1,1,1,2));
        assert(!AW_CarriedLightsOut(0,1,1,1,1));
        assert(AW_CarriedLightBudget(2,AW_GUARD_TORCH_LIGHT_COUNT)==2 && AW_CarriedLightBudget(-1,5)==0);
        assert(AW_CarriedLightBudget(99,5)==5 && AW_CarriedLightBudget(3.7f,5)==3 && AW_CarriedLightBudget(0,5)==0);
        {float nan=(float)strtod("nan",NULL);assert(AW_CarriedLightBudget(nan,5)==2 && AW_CarriedLightBudget(nan,1)==1);}
        /* the carried lights' keys end above the night lamps' (aw_torch.h) */
        assert(AW_GUARD_TORCH_LIGHT_KEY-AW_GUARD_TORCH_LIGHT_COUNT+1>AW_LAMP_LIGHT_KEY && AW_GUARD_TORCH_LIGHT_COUNT>=4);
    }
    set_command("on");AW_GuardTorchUpdate();assert(lights()==2);exterior=1;
    liquid=1;AW_GuardTorchUpdate();assert(!lights()&&cl_numvisedicts==4);liquid=0;
    dead_guard=&actors[1];actors[2].v.classname=8;actors[3].v.waterlevel=2;
    AW_GuardTorchUpdate();assert(cl_numvisedicts==5);dead_guard=NULL;actors[2].v.classname=1;actors[3].v.waterlevel=0;
    set_command("auto");actors[1].v.enemy=1;AW_GuardTorchUpdate();assert(cl_numvisedicts==6);actors[1].v.enemy=0;
    gallery=1;AW_GuardTorchUpdate();assert(!lights());gallery=0;
    /* Original actor frame remains the paired companion/equipment frame. */
    cl_entities[1].frame=7;cl_entities[1].angles[1]=90;AW_GuardTorchUpdate();assert(cl_visedicts[0]->frame==7 && cl_visedicts[4]->frame==7);
    assert(light_x(97));cl_entities[1].angles[1]=0;
    cl_entities[1].frame=8;AW_GuardTorchUpdate();assert(cl_visedicts[0]==&cl_entities[1]);cl_entities[1].frame=0;
    /* The original flame is visible only where real scene depth permits it. */
    scene(1);AW_GuardTorchUpdate();vid.width=320;vid.height=200;vid.rowbytes=336;vid.buffer=pixels;
    r_refdef.vrect.x=8;r_refdef.vrect.y=5;r_refdef.vrect.width=304;r_refdef.vrect.height=190;
    d_pzbuffer=depths;d_zwidth=320;vpn[0]=1;vright[1]=1;vup[2]=1;
    aliasxcenter=160;aliasycenter=100;aliasxscale=aliasyscale=160;
    memset(pixels,0,sizeof pixels);memset(depths,0,sizeof depths);AW_GuardTorchDraw();assert(changed()>0);
    memset(pixels,0,sizeof pixels);for(i=0;i<320*200;i++)depths[i]=32767;AW_GuardTorchDraw();assert(!changed());
    for(i=0;i<200;i++)assert(!pixels[i*336+320]);
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: any actor's own carried light (aw_items.c AW_ItemsCarriedLight, asked by its
     * edict, never by its model): its flames drawn as a placed flame of its shape where the depth lets them, its one
     * light at its first flame, its reach against the torch's, steady when its record does not flicker; no registry
     * proxy. BEFORE: only a model whose tag named the torch was asked, by its model. */
    {
        int found=-1;
        scene(1);carried_edict=1;set_command("auto");clock_ms=82800000;torches=1;exterior=1;
        AW_GuardTorchUpdate();
        assert(lights()==1 && cl_numvisedicts==1);
        for(i=0;i<MAX_DLIGHTS;i++)if(cl_dlights[i].radius>0 && cl_dlights[i].key==AW_GUARD_TORCH_LIGHT_KEY)found=i;
        assert(found>=0 && cl_dlights[found].radius==universal_radius*aw_guard_torch_radius.value*carried_reach);
        assert((int)cl_dlights[found].origin[2]==4 && (int)cl_dlights[found].origin[0]==(int)cl_entities[1].origin[0]);
        memset(pixels,0,sizeof pixels);memset(depths,0,sizeof depths);AW_GuardTorchDraw();assert(changed()>0);
        memset(pixels,0,sizeof pixels);for(i=0;i<320*200;i++)depths[i]=32767;AW_GuardTorchDraw();assert(!changed());
        carried_flames=0;AW_GuardTorchUpdate();assert(lights()==1);   /* a light without a flame: lit from its place */
        carried_flames=2;carried_edict=0;
    }
    /* Visibility capacity and unrelated dynamic lights remain bounded. */
    cl_dlights[MAX_DLIGHTS-1].key=700;cl_dlights[MAX_DLIGHTS-1].radius=30;
    for(i=1;i<=33;i++)npc(i,18,80+i);scene(33);AW_GuardTorchUpdate();
    assert(cl_numvisedicts==65 && lights()==2 && cl_dlights[MAX_DLIGHTS-1].radius==30);
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the carried-light budget (aw_carried_lights, at most the keys held for it):
     * every carried light keeps its flame (the proxies stay), only the nearest so many cast a light */
    assert(aw_carried_lights==2);
    aw_carried_lights=4;AW_GuardTorchUpdate();assert(cl_numvisedicts==65 && lights()==4);
    assert(light_x(81) && light_x(82) && light_x(83) && light_x(84) && !light_x(85));        /* the nearest four */
    aw_carried_lights=0;AW_GuardTorchUpdate();assert(cl_numvisedicts==65 && !lights());
    aw_carried_lights=99;AW_GuardTorchUpdate();assert(lights()==AW_GUARD_TORCH_LIGHT_COUNT);
    aw_carried_lights=2;AW_GuardTorchUpdate();assert(lights()==2 && cl_dlights[MAX_DLIGHTS-1].radius==30);
    r_drawentities.value=0;AW_GuardTorchUpdate();assert(cl_numvisedicts==33 && !lights());r_drawentities.value=1;
    scene(1);clock_ms=-1;AW_GuardTorchUpdate();assert(!lights());clock_ms=86400000;AW_GuardTorchUpdate();assert(!lights());clock_ms=82800000;
    /* Full21frame companions support gait/talk without an idle-only switch. */
    make_registry(21);body.numframes=held.numframes=21;AW_GuardTorchLoadAssets(torch);
    cl_entities[1].frame=20;AW_GuardTorchUpdate();assert(cl_visedicts[0]->model==&body && cl_visedicts[0]->frame==20);
    /* Eviction falls back before the renderer can lazily reload a proxy. */
    body.cache.data=NULL;
    assert(AW_GuardTorchEntity(cl_visedicts[0])==&cl_entities[1]);
    assert(!AW_GuardTorchEntity(cl_visedicts[1]));assert(!lights());
    /* Low hunk clearance never enters Mod_ForName; the base actor survives. */
    hunk_size=1024*1024;oldloads=model_loads;AW_GuardTorchUpdate();
    assert(cl_numvisedicts==1 && model_loads==oldloads && !lights());
    hunk_size=8*1024*1024;cl.time+=4;AW_GuardTorchUpdate();assert(cl_numvisedicts==2);
    /* Evict one independently cached guard pair after lights were selected.
     * Only its assigned light is invalid; a second guard and player survive. */
    make_registry(8);body.numframes=held.numframes=8;AW_GuardTorchLoadAssets(torch);
    npc(1,18,80);npc(2,26,100);scene(2);set_command("on");AW_GuardTorchUpdate();
    assert(lights()==2 && light_x(80) && light_x(100) && cl_numvisedicts==4);
    assert(cl_visedicts[1]->model==&body_b && cl_visedicts[3]->model==&held_b);
    body.cache.data=NULL;
    assert(AW_GuardTorchEntity(cl_visedicts[0])==&cl_entities[1]);
    assert(lights()==1 && !light_x(80) && light_x(100));
    assert(!AW_GuardTorchEntity(cl_visedicts[2]));
    assert(AW_GuardTorchEntity(cl_visedicts[1])==cl_visedicts[1]);
    assert(AW_GuardTorchEntity(cl_visedicts[3])==cl_visedicts[3]);
    assert(cl_dlights[MAX_DLIGHTS-1].key==700 && cl_dlights[MAX_DLIGHTS-1].radius==30);
    held_b.cache.data=NULL;
    assert(!AW_GuardTorchEntity(cl_visedicts[3]) && !lights());
    assert(AW_GuardTorchEntity(cl_visedicts[1])==&cl_entities[2]);
    assert(cl_dlights[MAX_DLIGHTS-1].radius==30);
    /* Restore the one-actor fixture for subsequent invalid-data checks. */
    scene(1);set_command("auto");AW_GuardTorchUpdate();
    /* Malformed registry/model, truncation and extra bytes all fail closed. */
    registry_size--;AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1&&!lights());
    make_registry(8);registry_size++;AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);registry[8+64+6]='.';registry[8+64+7]='.';AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);put32(registry+8+260,129*65536);AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);put16(registry+8+256,22);AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);put16(registry+8+258,2);AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);strcpy((char*)registry+8+356,"guard_a");AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);strcpy((char*)registry+8+356,"GuArD_A");AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);registry[8+63]=1;AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);put16(registry+4,33);AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    make_registry(8);broken_model=1;AW_GuardTorchLoadAssets(torch);cl_entities[1].frame=0;AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    broken_model=0;body.numframes=held.numframes=8;AW_GuardTorchLoadAssets(NULL);AW_GuardTorchUpdate();assert(cl_numvisedicts==1);
    /* GUARD-TORCH-TYPES-LIMIT-48: a full table of AW_GUARD_TORCH_TYPES records loads and its last record
     * equips its guard (dev2 try12 staged 51, over the old 32); one record more fails closed. */
    assert(AW_GUARD_TORCH_TYPES>=2*51);
    for(i=0;i<2;i++){
        int n=AW_GUARD_TORCH_TYPES+i,r;char id[24];
        memset(registry,0,sizeof registry);memcpy(registry,"AWG1",4);put16(registry+4,n);registry_size=8;
        for(r=0;r<n-1;r++){snprintf(id,sizeof id,"filler_%d",r);registry_size=add_record(registry_size,id,1,8);}
        registry_size=add_record(registry_size,"guard_a",1,8);
        assert(registry_size<=(int)sizeof registry);
        AW_GuardTorchLoadAssets(torch);AW_GuardTorchUpdate();
        assert(cl_numvisedicts==(i?1:2));
        if(!i)assert(cl_visedicts[0]->model==&body && cl_visedicts[1]->model==&held);
    }
    puts("guard torch registry, clock, pose, eligibility, bounded lights and scene depth passed");return 0;
}
