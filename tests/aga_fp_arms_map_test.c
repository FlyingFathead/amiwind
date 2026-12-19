/* SPDX-License-Identifier: GPL-2.0-or-later
 * VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72 (v0.0.72): what the hands show in first person stays the same through every map
 * change: the race's own arms, every worn piece shown on them (here a robe's two sleeves, a gauntlet's hand and wrist and
 * a bracer) and the readied weapon on them (a dagger). Run on the real code, cut out of the engine's files by
 * tests/test_fp_arms_map_change.py: the model table of model.c (its static base of 256 slots, Mod_ClearAll, Mod_FindName
 * giving a new name the first handed-back slot once the table is past its base, Mod_ForName, Mod_Extradata;
 * model_table_slice.c), the first-person arms' set of aw_view.c (hand_parts_ready, hand_parts_apply, hand_part and the
 * rest of the part sets; view_parts_slice.c, as tests/test_werewolf_change.py cuts them), host.c Host_ClearMemory and the
 * clear of sv_main.c SV_SpawnServer (from Host_ClearMemory to the heap audit; host_clear_slice.c, spawn_clear_slice.c),
 * with the real aw_hand_models.c (AW_HandModelsApply, the weapon on the arms) and the real r_main.c R_DrawViewModel, whose
 * every alias drawn is recorded here. The model loader and the cache are the test's own (a model read from disk is
 * counted; Cache_Free frees a pinned block too, as zone.c does).
 * The readied state itself (the hands up with the weapon drawn) is carried through doors by the server
 * (HANDS-STATE-LOST-THROUGH-DOORS-67, tests/test_hands_through_doors.py): each frame here starts from what it keeps, the
 * hands' view model given at a readied frame with the dagger equipped.
 * (a) The first map, then 12 map changes through doors, 240 models of its own on each map (the table past its static base
 * from the second change): every first-person frame after a change draws exactly the six parts of the arms and the
 * dagger, nothing assembled or read again, the pinned bytes as before. A third-person stretch (the view switched, the
 * vanity orbit: no first-person draw) changes nothing.
 * (b) Taking the bracer off and putting it on again assembles the arms anew, each once, and a map change after each
 * keeps the new set.
 * (c) A flush that does not keep them (the load failure's recovery, aw_loadfail.c) and a new map whose models take the
 * arms' slots: the next frame finds its parts gone from their slots by name and assembles them again; the models in those
 * slots are left as they are (not released, not unpinned).
 * Fails on the engine before (15f8132db): the arms kept their slot pointers through the flush and nothing claimed the
 * slots again, so after the second change a map's own models were drawn as the arms (the "pieces of a body" fixed on the
 * screen) with the dagger on them. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_skel.h"
#include "aw_tryalloc.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include "aw_state.h"
#include "aw_hand_models.h"
#include "aw_player_parts.h"
#include "aw_anim.h"
#include "aw_torch.h"
#include <stdarg.h>

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

/* ---- the engine's state and the stand-ins the real pieces ask ---- */
client_state_t cl;
client_static_t cls;
server_t sv;
double host_frametime=.05;
int host_hunklevel;
int com_filesize;
dlight_t cl_dlights[MAX_DLIGHTS];
entity_t *currententity;
vec3_t r_entorigin,modelorg;
aw_character_t aw_character;
aw_race_t aw_races[16];
aw_part_t aw_parts[384];
int aw_race_count,aw_part_count;
unsigned long aw_cache_pinned_bytes,aw_file_finds;
int aw_magic_readied,aw_magic_cast_range=2;
int (*aw_hand_held_light)(float origin[3],float angles[3]);
extern int (*aw_hand_parts_apply)(const char *race,int female,int stance,int frame);   /* aw_hand_models.c */
extern struct model_s *(*aw_view_hand_part)(int i);                                     /* r_main.c */
extern cvar_t r_drawviewmodel;
void R_DrawViewModel(void);
static cvar_t parts_cvar={"aw_player_body_parts","1",true};
static unsigned long said_lost;

void Sys_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Host_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Con_Printf(char *fmt,...){
    char line[512];va_list a;
    va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);
    if(strstr(line,"no longer in its model slot"))said_lost++;
    printf("console: %s",line);
}
void Con_DPrintf(char *fmt,...){(void)fmt;}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int mark){(void)mark;}
int Q_strcasecmp(char *a,char *b){
    for(;*a && *b;a++,b++)if((*a|32)!=(*b|32))return -1;
    return *a || *b?-1:0;
}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,(size_t)count);}
static void AW_LoadAudioTick(void){}
/* host.c Host_ClearMemory's other calls: the efrags, the scenery and harvest tables, the surface cache, the NPC models */
void R_ClearEfrags(qboolean release_pages){(void)release_pages;}
void AW_SceneryClear(void){}
void AW_HarvestClear(void){}
void D_FlushCaches(void){}
void AW_NpcLodReset(void){}
/* aw_hand_models.c's neighbours: no guard, no torch, no held light, no modal window */
int AW_CombatGuarding(void){return 0;}
float AW_CombatBlockShown(void){return 0;}
int AW_TorchEquipped(void){return 0;}
const aw_held_light_t *AW_HeldLightShown(void){return NULL;}
void AW_TorchUseHandAssets(int enabled){(void)enabled;}
void AW_TorchReleaseLegacyCache(void){}
int AW_ModalWorldFrozen(void){return 0;}
int AW_TorchFrame(void){return 0;}
cvar_t aw_torch_strength={"aw_torch_strength","0.7",true,false,.7f};
cvar_t aw_guard_torch_radius={"aw_guard_torch_radius","1",true,false,1};
static int legacy_draws;
void AW_TorchViewModel(void){legacy_draws++;}
int R_ActorLight(entity_t *e,int centre){(void)e;(void)centre;return 72;}
int AW_AnimParse(aw_anim_t *a,const char *layout,int numframes){(void)layout;(void)numframes;memset(a,0,sizeof(*a));return 1;}

/* ---- the cache (zone.c's rules that matter here: Cache_Free frees a block pinned or not) ---- */
#define MODEL_BYTES 1024
#define BLOCKS 1024
static struct {void *data;int pinned;} blocks[BLOCKS];
static unsigned long cache_bytes;
static int block_of(const void *data){
    int i;
    for(i=0;i<BLOCKS;i++)if(blocks[i].data==data)return i;
    printf("FAIL no cache block for %p\n",data);exit(2);
}
void *Cache_Check(cache_user_t *c){return c->data;}
void Cache_Free(cache_user_t *c){
    int i;
    if(!c->data)return;
    i=block_of(c->data);
    if(blocks[i].pinned)aw_cache_pinned_bytes-=MODEL_BYTES;
    free(c->data);blocks[i].data=NULL;blocks[i].pinned=0;
    cache_bytes-=MODEL_BYTES;c->data=NULL;
}
void Cache_Pin(cache_user_t *c,int on){
    int i;
    if(!c->data)return;
    i=block_of(c->data);
    if(on && !blocks[i].pinned)aw_cache_pinned_bytes+=MODEL_BYTES;
    if(!on && blocks[i].pinned)aw_cache_pinned_bytes-=MODEL_BYTES;
    blocks[i].pinned=on!=0;
}
/* zone.c Cache_Pinned: model.c Mod_ClearAll frees every alias model whose block is not pinned (AREA-CHANGE-MEMORY-64) */
int Cache_Pinned(cache_user_t *c){return c->data && blocks[block_of(c->data)].pinned;}
static int pinned(const model_t *m){return m->cache.data && blocks[block_of(m->cache.data)].pinned;}

/* ---- the animation tables: the first-person one (the arms' parts end in 1) and the body's ---- */
static aw_skel_table_t table_1st,table_body;
const aw_skel_table_t *AW_SkelTableFor(const char *name){
    return !strcmp(name,"progs/humanoid_1st.awsk")?&table_1st:!strcmp(name,"progs/humanoid.awsk")?&table_body:NULL;
}
long AW_SkelTableRelease(const char *name,int (*in_use)(const aw_skel_table_t *t)){(void)name;(void)in_use;return 0;}

/* ---- the real model table ---- */
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"

/* a model read from disk (model.c Mod_LoadModel's rule for an alias model: in the cache = present, no read); every
 * model here is an alias model: the hands' view model and the baked hands (28 frames, the torch arms 8), an item (1),
 * a player part on the table its name names (aw_skel), a map's own */
static unsigned long file_reads,arm_reads;
model_t *Mod_LoadModel(model_t *mod,qboolean crash){
    aliashdr_t *h;int i;
    (void)crash;
    if(mod->type==mod_alias && Cache_Check(&mod->cache)){mod->needload=NL_PRESENT;return mod;}
    for(i=0;i<BLOCKS && blocks[i].data;i++);
    if(i==BLOCKS){printf("FAIL the test's cache is full\n");exit(2);}
    h=(aliashdr_t *)(mod->cache.data=blocks[i].data=calloc(1,MODEL_BYTES));
    blocks[i].pinned=0;cache_bytes+=MODEL_BYTES;
    mod->type=mod_alias;mod->needload=NL_PRESENT;
    mod->numframes=!strncmp(mod->name,"progs/hands/",12)?(strstr(mod->name,"_t.mdl")?8:28):
                   !strcmp(mod->name,"progs/v_nord.mdl")?28:1;
    if(!strncmp(mod->name,"progs/parts/",12)){
        h->aw_skel=1;
        h->aw_skel_table=mod->name[strlen(mod->name)-5]=='1'?&table_1st:&table_body;
        arm_reads+=h->aw_skel_table==&table_1st;
    }
    file_reads++;aw_file_finds+=3;
    return mod;
}

/* ---- the real first-person arms ---- */
#include "view_parts_slice.c"

/* ---- the real map change: host.c Host_ClearMemory, and SV_SpawnServer's clear (spawn_clear) ---- */
#include "host_clear_slice.c"
#include "spawn_clear_slice.c"

/* ---- the image's files ---- */
/* the first-person recipe (view/parts_1st.txt, tools/prepare_player_fp_parts.py): the dark elf man's arms (upper arm,
 * hand, both sides), a robe's sleeves over the upper arms, a right gauntlet's hand and wrist, a left bracer */
static const char arms_recipe[]=
    "AWPP1\nT h progs/humanoid_1st.awsk 1 2\nA h 0 -\nR dark|elf 0 h 1.0000 1.0000\n"
    "S dark|elf 0 5 aaaaaaaa0051\nS dark|elf 0 6 aaaaaaaa0061\nS dark|elf 0 8 aaaaaaaa0081\nS dark|elf 0 9 aaaaaaaa0091\n"
    "I common_robe_01 5 5=cccccccc0051/-,-/- 8=cccccccc0081/-,-/-\n"
    "I iron_gauntlet_right 10 6=bbbbbbbb0061/-,-/- 7=bbbbbbbb0071/-,-/-\n"
    "I iron_bracer_left 10 10=dddddddd0101/-,-/-\n";
static unsigned char weapon_tags[8+AW_HAND_WEAPON_FRAMES*24];   /* gfx/hand-weapons.aww: one stance, its 28 tags */
static char file_text[sizeof(arms_recipe)];
byte *COM_LoadHunkFile(char *path){
    if(!strcmp(path,"view/parts_1st.txt")){
        memcpy(file_text,arms_recipe,sizeof(arms_recipe));com_filesize=(int)strlen(arms_recipe);return (byte *)file_text;
    }
    if(!strcmp(path,"gfx/hand-weapons.aww")){com_filesize=(int)sizeof(weapon_tags);return weapon_tags;}
    return NULL;
}
/* the headers the hands probe (aw_hand_models.c probe_frames): an alias model of its frames */
int COM_FOpenFile(char *filename,FILE **file){
    unsigned char header[84];
    int frames=!strncmp(filename,"progs/hands/",12)?(strstr(filename,"_t.mdl")?8:28):1;
    memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=(unsigned char)frames;
    *file=tmpfile();
    if(!*file)return -1;
    fwrite(header,1,sizeof(header),*file);fseek(*file,0,SEEK_SET);
    return (int)sizeof(header);
}
/* the inventory's right hand (aw_hand_weapon_item): the iron dagger, a short blade (one-handed stance) */
#define DAGGER "progs/items/iron_dagger.mdl"
static int dagger(int *weapon,char model[64]){*weapon=1;strcpy(model,DAGGER);return 1;}

/* ---- one first-person frame, as the renderer draws it ---- */
static char drawn[16][MAX_QPATH];
static int drawn_count;
void R_AliasDrawModel(alight_t *lighting){
    (void)lighting;
    if(drawn_count<16)snprintf(drawn[drawn_count],MAX_QPATH,"%s",currententity && currententity->model?
                                                                  currententity->model->name:"(none)");
    drawn_count++;
}
static model_t *view_model;    /* the hands' view model the client precached for this map */
/* the client's view entity for the hands up with the weapon readied (view.c V_CalcRefdef: the server's weapon model at
 * the hands' frame), then r_main.c R_DrawViewModel */
static void first_person(void){
    cl.viewent.model=view_model;cl.viewent.frame=3;cl.stats[STAT_HEALTH]=100;
    drawn_count=0;
    R_DrawViewModel();
}
static const char *const dressed[]={
    "progs/parts/cc/cccccc0051.mdl",   /* the robe's right sleeve */
    "progs/parts/bb/bbbbbb0061.mdl",   /* the gauntlet's hand */
    "progs/parts/bb/bbbbbb0071.mdl",   /* the gauntlet's wrist */
    "progs/parts/cc/cccccc0081.mdl",   /* the robe's left sleeve */
    "progs/parts/aa/aaaaaa0091.mdl",   /* the race's own left hand */
    "progs/parts/dd/dddddd0101.mdl",   /* the bracer */
    DAGGER};
static const char *const no_bracer[]={
    "progs/parts/cc/cccccc0051.mdl","progs/parts/bb/bbbbbb0061.mdl","progs/parts/bb/bbbbbb0071.mdl",
    "progs/parts/cc/cccccc0081.mdl","progs/parts/aa/aaaaaa0091.mdl",DAGGER};
/* the frame drew exactly WANT (N aliases: the arms' parts in order, the dagger last); else what it drew, said */
static int drew(const char *const *want,int n,const char *when){
    int i,same=drawn_count==n;
    for(i=0;same && i<n;i++)same=!strcmp(drawn[i],want[i]);
    if(!same){
        printf("%s: drew %d:",when,drawn_count);
        for(i=0;i<drawn_count && i<16;i++)printf(" %s",drawn[i]);
        printf("\n");
    }
    return same;
}
/* a map's load (cl_parse.c's precache, Mod_ForName in the server's order): the hands' view model, then MODELS of the
 * map's own, names no earlier map had */
static void map_load(int map,int models){
    char name[MAX_QPATH];int i;
    view_model=Mod_ForName("progs/v_nord.mdl",true);
    for(i=0;i<models;i++){
        snprintf(name,sizeof(name),"progs/map%02d/%03d.mdl",map,i);
        CHECK(Mod_ForName(name,true)!=NULL);
    }
}
#define MAPS 12
#define MAP_MODELS 240
/* a door to another map: SV_SpawnServer's clear (the real lines), then the new map's load */
static void map_change(int map){spawn_clear();map_load(map,MAP_MODELS);}
static void wear(int slot,const char *id){
    if(id)snprintf(aw_state.inventory.equipped[slot],sizeof(aw_state.inventory.equipped[slot]),"%s",id);
    else memset(aw_state.inventory.equipped[slot],0,sizeof(aw_state.inventory.equipped[slot]));
}
static model_t *find(const char *name){
    int i;
    for(i=0;i<mod_numknown;i++)if(!strcmp(Mod_Known(i)->name,name))return Mod_Known(i);
    return NULL;
}

int main(void){
    static unsigned char hands[8+196];
    int map,built,k,before;unsigned long pinned_arms,reads;char when[80];
    /* the image's hands catalogue (gfx/hand-models.awh): the race's baked hands and torch arms (probed, never drawn) */
    memcpy(hands,"AWH1",4);hands[5]=1;hands[7]=196;
    strcpy((char *)hands+8,"dark elf");
    strcpy((char *)hands+8+68,"progs/hands/darkelf_m.mdl");
    strcpy((char *)hands+8+132,"progs/hands/darkelf_m_t.mdl");
    CHECK(AW_HandModelsDecode(hands,sizeof(hands)));
    memcpy(weapon_tags,"AWW1",4);weapon_tags[5]=1;weapon_tags[7]=AW_HAND_WEAPON_FRAMES;
    r_drawviewmodel.value=1;
    parts_cvar.value=player_cache_cvar.value=hand_parts_cvar.value=1;
    table_1st.frames=HAND_PART_FRAMES*HAND_PART_STANCES;table_1st.bones=40;
    table_body.frames=1000;table_body.bones=61;
    strcpy(aw_races[0].id,"dark elf");aw_race_count=1;
    aw_character.valid=1;aw_character.race=0;aw_character.female=0;aw_character.head=aw_character.hair=-1;
    /* aw_view.c's own hooks (its init installs them), the inventory's right hand */
    aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;aw_hand_weapon_item=dagger;

    /* the first map: the robe, the right gauntlet and the left bracer worn, the dagger readied */
    wear(AW_SLOT_ROBE,"common_robe_01");wear(AW_SLOT_RGAUNTLET,"iron_gauntlet_right");wear(AW_SLOT_LGAUNTLET,"iron_bracer_left");
    map_load(0,10);
    first_person();
    CHECK(drew(dressed,7,"the first map"));
    CHECK(hparts.count==6 && arm_reads==6 && !legacy_draws);
    built=hparts_built;pinned_arms=aw_cache_pinned_bytes;
    CHECK(pinned_arms==6*MODEL_BYTES);
    printf("%s the first map: model table %d slots, %lu KB pinned\n",failures?"FAILED":"ok",mod_numknown,pinned_arms/1024);

    /* (a) 12 map changes through doors, each map 240 models of its own; a third-person stretch after each */
    before=failures;
    for(map=1;map<=MAPS;map++){
        map_change(map);
        snprintf(when,sizeof(when),"after map change %d (model table %d slots)",map,mod_numknown);
        first_person();
        CHECK(drew(dressed,7,when));
        /* F: third person, then the vanity orbit: no first-person draw; the body's own parts looked up again by name
         * (aw_view.c parts_ready after AW_ViewSceneSpawn forgot them), as the orbit draws the body */
        for(k=0;k<5;k++){
            char part[MAX_QPATH];
            snprintf(part,sizeof(part),"progs/parts/ee/eeeeee%04d.mdl",k*2);
            CHECK(Mod_ForName(part,true)!=NULL);
        }
        first_person();                                  /* F again: first person */
        CHECK(drew(dressed,7,when));
        CHECK(hparts_built==built && arm_reads==6 && aw_cache_pinned_bytes==pinned_arms && !legacy_draws);
    }
    CHECK(mod_numknown>=256);                             /* past the static base: a new name takes a handed-back slot */
    printf("%s (a) %d map changes of %d models each, every frame to draw the arms' 6 parts and the dagger: the arms "
           "assembled %d time(s), %lu arm part reads, model table %d slots, %lu KB pinned\n",failures==before?"ok":"FAILED",
           MAPS,MAP_MODELS,hparts_built,arm_reads,mod_numknown,aw_cache_pinned_bytes/1024);

    /* (b) the bracer taken off and put on again: assembled anew once each, kept through the map change after it */
    before=failures;
    wear(AW_SLOT_LGAUNTLET,NULL);
    first_person();
    CHECK(drew(no_bracer,6,"the bracer taken off"));
    CHECK(hparts_built==built+1 && aw_cache_pinned_bytes==5*MODEL_BYTES);
    {model_t *gone=find("progs/parts/dd/dddddd0101.mdl");
     CHECK(!gone || (gone->needload==NL_UNREFERENCED && !gone->cache.data));}   /* released at once */
    map_change(MAPS+1);
    first_person();
    CHECK(drew(no_bracer,6,"a map change without the bracer"));
    CHECK(hparts_built==built+1);
    wear(AW_SLOT_LGAUNTLET,"iron_bracer_left");
    first_person();
    CHECK(drew(dressed,7,"the bracer put on again"));
    CHECK(hparts_built==built+2 && arm_reads==7 && aw_cache_pinned_bytes==pinned_arms);
    map_change(MAPS+2);
    first_person();
    CHECK(drew(dressed,7,"a map change with the bracer on again"));
    CHECK(hparts_built==built+2 && arm_reads==7);
    printf("%s (b) the bracer off and on, each to assemble the arms anew once and keep them through the next map change: "
           "%d assemblies in all\n",failures==before?"ok":"FAILED",hparts_built);
    before=failures;

    /* (c) a flush that does not keep the arms (the load failure's recovery: Host_ClearMemory alone), then a map whose
     * models take their slots: the next frame assembles them again by name; the models in those slots are left alone */
    {
        model_t *held[AW_PARTS_MAX];int taken=0,i;
        unsigned long said=said_lost;
        for(i=0;i<hparts.count;i++)held[i]=hpart_models[i];
        reads=arm_reads;
        Host_ClearMemory();
        map_load(MAPS+3,MAP_MODELS);
        for(i=0;i<6;i++)if(strcmp(held[i]->name,dressed[i])){
            taken++;
            CHECK(held[i]->needload==NL_PRESENT && held[i]->cache.data && !pinned(held[i]));
        }
        CHECK(taken>0);
        first_person();
        CHECK(drew(dressed,7,"after a flush that kept nothing"));
        for(i=0;i<6;i++)if(strcmp(held[i]->name,dressed[i]))
            CHECK(held[i]->needload==NL_PRESENT && held[i]->cache.data && !pinned(held[i]));   /* untouched */
        CHECK(arm_reads==reads+(unsigned long)taken && aw_cache_pinned_bytes==pinned_arms && said_lost>said);
        printf("%s (c) a flush that kept nothing: %d of the arms' slots taken by the new map's models, %lu arm parts read "
               "again by name\n",failures==before?"ok":"FAILED",taken,arm_reads-reads);
    }
    if(failures){printf("%d checks failed\n",failures);return 1;}
    printf("first-person arms through every map change: all checks passed\n");
    return 0;
}
