/* SPDX-License-Identifier: GPL-2.0-or-later
 * NEWGAME-STATE-RESET-62 (v0.0.72): after a played game and a New Game the census office draws its own hearth fire and
 * candles again. Run on the real code: the loaded-model table cut out of model.c (model_table_slice.c, written by
 * tests/test_flame_spawn_reset.py as tests/test_fp_arms_map_change.py cuts it: the static base of 256 slots,
 * Mod_ClearAll handing every slot back with its name kept, Mod_FindName giving a new name the last handed-back world's
 * slot once the table is at its base, Mod_ForName), the placed flames of aw_guard_torch.c (AW_StaticFlamesList, the
 * ordinal links, AW_StaticFlamesClear and its digest) and the game-state reset registry of aw_reset.c, the flames
 * registered as aw_loadfail.c registers them. The maps and their entity text are the test's own (synthetic names and
 * rows; the office has one hearth fire and 50 candles: 51 flames, as the sweep counts there). A server spawn follows
 * sv_main.c SV_SpawnServer's order (the flush, the server and the client cleared, the resets, the world, the map's other
 * models); the client's first frame asks the list as the drawing does.
 * (a) A fresh game: the opening's ship, the docks and the office, within the table's base: each draws its own flames.
 * (b) The game played on: a town map with 254 models takes the table to its base; its last two models take the
 *     office's and the docks' handed-back slots.
 * (c) New Game through the registry: before it the flames differ from a fresh boot (the check names them), after it
 *     every state is as at boot.
 * (d) The opening again: the ship in its own slot, the docks in the town's, the office in the docks' (the reported
 *     case). Every first frame draws the map's own flames: the office its 51, none of them with a link of the docks.
 * Fails on the engine before (7d81d92e6; FLAMES_OLD_SOURCE gives the reset and the digest that source lacked as empty
 * stand-ins): the list was read again only when the world's slot changed, so the office drew the docks' 4 flames. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_state.h"
#include "aw_torch.h"
#include "aw_tryalloc.h"
#include "aw_reset.h"
#include <stdarg.h>

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

/* ---- aw_guard_torch.c's world, as tests/aga_window_flames_test.c gives it ---- */
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
entity_t cl_entities[MAX_EDICTS],*cl_visedicts[MAX_VISEDICTS];int cl_numvisedicts;
int (*aw_view_torch_emitter)(vec3_t out);
int (*aw_flame_depth_limit)(void);
__attribute__((weak)) int r_campfires=1;
dlight_t cl_dlights[MAX_DLIGHTS];viddef_t vid;refdef_t r_refdef;
vec3_t vpn,vup,vright;float aliasxcenter,aliasycenter,aliasxscale,aliasyscale;
short *d_pzbuffer;unsigned int d_zwidth;aw_state_t aw_state;double host_frametime;
cvar_t r_drawentities={"r_drawentities","1",false,false,1};
char *pr_strings="";
char com_token[1024];
/* Quake's COM_Parse (common.c), enough of it: quoted strings and the brace tokens */
char *COM_Parse(char *data)
{
    int len=0,c;
    com_token[0]=0;
    if(!data)return NULL;
    for(;;){
        while((c=*data)<=' '){if(!c)return NULL;data++;}
        break;
    }
    if(c=='"'){data++;while((c=*data++)!='"' && c)com_token[len++]=(char)c;com_token[len]=0;return c?data:data-1;}
    if(c=='{' || c=='}'){com_token[0]=(char)c;com_token[1]=0;return data+1;}
    while(c>' ' && c!='{' && c!='}' && c!='"'){com_token[len++]=(char)c;c=*++data;}
    com_token[len]=0;return data;
}

/* ---- what the model table asks ---- */
void Sys_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Host_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);vprintf(fmt,a);va_end(a);}
void *Cache_Check(cache_user_t *c){return c->data;}
void Cache_Free(cache_user_t *c){c->data=NULL;}
/* zone.c Cache_Pinned (model.c Mod_ClearAll frees every alias model not pinned, AREA-CHANGE-MEMORY-64): none is here */
int Cache_Pinned(cache_user_t *c){(void)c;return 0;}
static void AW_LoadAudioTick(void){}

/* ---- the real model table ---- */
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"

/* ---- the maps: their placed flames at x = BASE + i (a row tells its map), between other entities ---- */
#define SHIP 1000
#define DOCKS 2000
#define OFFICE 3000
#define TOWN 4000
#define OFFICE_FLAMES 51        /* one hearth fire and 50 candles: what the sweep counts in the office */
#define DOCKS_TAKEN 4242u       /* a lantern on the docks taken: its flame's link (the map's effect records) */
static struct {const char *name;int base,flames;char text[16384];} maps[]={
    {"maps/ship.bsp",SHIP,2},{"maps/docks-chim.chim",DOCKS,4},{"maps/census.bsp",OFFICE,OFFICE_FLAMES},
    {"maps/town-chim.chim",TOWN,3}};
#define MAPS ((int)(sizeof(maps)/sizeof(maps[0])))
static int map_of(const char *name)
{
    int m;
    for(m=0;m<MAPS;m++)if(!strcmp(maps[m].name,name))return m;
    printf("FAIL no map %s\n",name);exit(2);
}
static char *map_text(const char *name)
{
    int m=map_of(name),i,n;char *t=maps[m].text;
    n=sprintf(t,"{ \"classname\" \"worldspawn\" \"message\" \"%s\" }",name);
    for(i=0;i<maps[m].flames;i++)
        n+=sprintf(t+n,"{ \"classname\" \"light\" \"origin\" \"%d 0 0\" }{ \"classname\" \"aw_flame\" \"origin\" "
                   "\"%d %d 64\" \"aw_flame_size\" \"%s\" }",maps[m].base+i,maps[m].base+i,i,i?"1":"8");
    return t;
}
/* a model read from disk (model.c Mod_LoadModel): a map's world with its entity text, or an alias model */
model_t *Mod_LoadModel(model_t *mod,qboolean crash)
{
    (void)crash;
    if(!strncmp(mod->name,"maps/",5)){mod->type=mod_brush;mod->entities=map_text(mod->name);}
    else{mod->type=mod_alias;mod->entities=NULL;}
    mod->needload=NL_PRESENT;
    return mod;
}

/* ---- the flames in the reset registry, as aw_loadfail.c registers them ---- */
#ifdef FLAMES_OLD_SOURCE
/* the source before: nothing forgot the flames, and they had no digest */
void AW_StaticFlamesClear(void){}
unsigned long AW_StaticFlamesDigest(void){return 0;}
#else
void AW_StaticFlamesClear(void);
unsigned long AW_StaticFlamesDigest(void);
#endif
static void reset_flames(int new_game){(void)new_game;AW_StaticFlamesClear();}
static unsigned long digest_flames(void){return AW_StaticFlamesDigest();}

/* sv_main.c SV_SpawnServer's order: the flush (host.c Host_ClearMemory: every model slot handed back with its name, the
 * server and the client cleared), the resets (the flames among them), the world, the map's other models; then the
 * client's server info names the same world */
static model_t *spawn(const char *name,int models)
{
    int i;char path[64];model_t *world;
    Mod_ClearAll();
    memset(&sv,0,sizeof(sv));memset(&cl,0,sizeof(cl));
    AW_StaticFlamesClear();
    world=sv.worldmodel=Mod_ForName((char *)name,true);
    for(i=0;i<models;i++){sprintf(path,"progs/m%03d.mdl",i);Mod_ForName(path,true);}
    cl.worldmodel=world;
    return world;
}
/* the map's first client frames: the flames the drawing reads from (AW_StaticFlamesDraw's first step); TAKEN_HERE: how
 * many of them carry the docks' taken lantern */
static void first_frame(const char *what,const char *map,int taken_here)
{
    int m=map_of(map),n,i,k,own=0,taken=0;const aw_static_flame_t *f;
    AW_StaticFlamesList(&n);
    f=AW_StaticFlamesList(&n);   /* the next frame: the same list */
    for(i=0;i<n;i++){
        if(f[i].origin[0]>=maps[m].base && f[i].origin[0]<maps[m].base+maps[m].flames)own++;
        if(f[i].reference==DOCKS_TAKEN)taken++;
    }
    if(n!=maps[m].flames || own!=n){
        for(k=0;n>0 && k<MAPS && !(f[0].origin[0]>=maps[k].base && f[0].origin[0]<maps[k].base+maps[k].flames);k++);
        printf("FAIL %s: %d flames drawn from, %d of them its own (%d expected)%s%s\n",what,n,own,maps[m].flames,
               n>0 && k<MAPS?"; the first is of ":"",n>0 && k<MAPS?maps[k].name:"");
        failures++;
    }else if(taken!=taken_here){
        printf("FAIL %s: %d of its flames carry the docks' taken lantern (%d expected)\n",what,taken,taken_here);
        failures++;
    }else printf("ok %s: its own %d flames\n",what,n);
}

int main(void)
{
    model_t *ship,*docks,*office,*town,*again;char differ[256];int n;
    /* start-up: the flames registered as aw_loadfail.c registers them; the boot digests marked as it marks them
     * (AW_ResetBootMark) */
    CHECK(AW_ResetRegister("placed flames read from the map",reset_flames,digest_flames));
    AW_ResetMarkBootInterleaved(1);AW_ResetAll(0);
    CHECK(AW_ResetCompareBoot(differ,sizeof(differ))==0);
    /* (a) a fresh game's opening, within the table's base: each map in a slot of its own */
    ship=spawn("maps/ship.bsp",10);first_frame("a fresh game: the ship","maps/ship.bsp",0);
    docks=spawn("maps/docks-chim.chim",10);first_frame("a fresh game: the docks","maps/docks-chim.chim",0);
    office=spawn("maps/census.bsp",20);first_frame("a fresh game: the census office","maps/census.bsp",0);
    if(mod_numknown!=23 || ship==docks || docks==office || ship==office){
        printf("FAIL setup: the fresh game's maps in slots of their own expected (%d models known)\n",mod_numknown);
        return 1;
    }
    /* (b) the game played on: the town's 254 models take the table to its base; its last two take the office's and the
     * docks' handed-back slots (Mod_FindName: the last handed-back world's slot) */
    town=spawn("maps/town-chim.chim",254);first_frame("the game played on: the town","maps/town-chim.chim",0);
    if(mod_numknown!=256 || strcmp(office->name,"progs/m252.mdl") || strcmp(docks->name,"progs/m253.mdl") ||
       strcmp(ship->name,"maps/ship.bsp")){
        printf("FAIL setup: the table at its base (%d models known), the office's and the docks' slots taken, the "
               "ship's kept expected\n",mod_numknown);
        return 1;
    }
    /* (c) New Game: every registered reset; the check after it (aw_loadfail.c game_reset) */
    n=AW_ResetCompareBoot(differ,sizeof(differ));
    if(n!=1 || !strstr(differ,"placed flames read from the map")){
        printf("FAIL before New Game: the flames read in play are not named as differing from a fresh boot (%d: %s)\n",
               n,n?differ:"none");
        failures++;
    }else printf("ok before New Game: the check names the flames read in play\n");
    AW_ResetAll(1);
    n=AW_ResetCompareBoot(differ,sizeof(differ));
    if(n){printf("FAIL New Game: %d states differ from a fresh boot: %s\n",n,differ);failures++;}
    else printf("ok New Game: every state as at a fresh boot\n");
    /* (d) the opening again, past the table's base */
    if(spawn("maps/ship.bsp",248)!=ship){printf("FAIL setup: the ship's own slot expected\n");return 1;}
    first_frame("after New Game: the ship (248 models)","maps/ship.bsp",0);
    docks=spawn("maps/docks-chim.chim",10);
    if(docks!=town){printf("FAIL setup: the docks in the town's slot expected\n");return 1;}
    AW_StaticFlameLink(sv.worldmodel,0,DOCKS_TAKEN);   /* the server's first frame: the map's effect records */
    first_frame("after New Game: the docks, in the town's model slot","maps/docks-chim.chim",1);
    office=spawn("maps/census.bsp",20);
    if(office!=docks){printf("FAIL setup: the office in the docks' slot expected\n");return 1;}
    printf("the census office's world in model slot %d, the docks' was in slot %d\n",(int)(office-mod_known),
           (int)(docks-mod_known));
    first_frame("after New Game: the census office, in the docks' model slot","maps/census.bsp",0);
    /* a save loaded in the office: the same map again, in the same slot */
    again=spawn("maps/census.bsp",20);
    CHECK(again==office);
    first_frame("a save loaded in the census office","maps/census.bsp",0);
    if(failures){printf("FAIL: %d checks\n",failures);return 1;}
    puts("PASS: every map draws its own placed flames after a played game and a New Game, whatever its model slot");
    return 0;
}
