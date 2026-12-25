/* SPDX-License-Identifier: GPL-2.0-or-later
 * CENSUS-COURTYARD-REENTRY-CRASH-68: the census office loaded a second time, back in from its courtyard, draws the first
 * person's arms; it never ends the game with "Mod_Extradata: caching failed". Run on the real code, cut out of the
 * engine's files by tests/test_census_reentry_crash.py: the model table of model.c (its static base of 256 slots,
 * Mod_ClearAll, Mod_FindName handing a new name a slot given back once the table is past its base, Mod_ForName,
 * Mod_Extradata; model_table_slice.c), Mod_LoadModel with the head of Mod_ReadModel (a model in memory or present is not
 * read again; load_rule_slice.c), the submodel loop of a map's load (AW_BrushFinish: every "*N" of the map takes its slot
 * by Mod_FindName and becomes a copy of the map's brush, present; submodel_slice.c), the first-person arms' set of
 * aw_view.c, host.c Host_ClearMemory and the clear of sv_main.c SV_SpawnServer (with the arms' keep, when the engine has
 * it), with the real aw_hand_models.c and r_main.c R_DrawViewModel. Every alias the renderer draws goes through
 * Mod_Extradata as r_alias.c R_AliasDrawModel does. The model reads and the cache are the test's own (a map's file loads
 * as a brush present from the start, as model.c AW_TryStreamBrush; Cache_Free frees a pinned block too, as zone.c does).
 *
 * The route has the numbers of the run that failed (v0.0.68-dev1, its console log): 134 slots known before the census
 * office; 256 known there (the table's first time past its static base) and 226 in use, 21 of them player parts; 61 in
 * use in the courtyard; then the office again. Those runs did not count the arms' slots (nothing claimed them after a
 * flush); the engine now does, so each count here is compared less the arms' slots in use. The arms have six parts (the
 * race's arms, a robe's sleeves, a gauntlet, a bracer; the run's had eight), the dagger readied.
 * THE SLOT ORDER IS CONSTRUCTED, NOT READ FROM THAT RUN (its log prints no slot numbers). Constructed: (1) the arms are
 * assembled on the first map right after its world, the hands' view model and the dagger, so their slots are the table's
 * first alias slots (3-8); in the run they were assembled with 92 models already known, so this is the one point that
 * does not match it; (2) the maps' submodel counts are chosen: Seyda Neen 79, the office 36, the courtyard 1, and the maps'
 * own model counts (24, 166, 36) then give the run's numbers. What the order matches beside the numbers: on the engine
 * before 14b14a57 the arms are drawn right at the office's first visit and in the courtyard (as the run's own stills of
 * those two places show) and the office's second load ends the game with the run's message. How: the office's first load
 * fills its new names into Seyda Neen's handed-back brush slots (Mod_FindName takes the last non-alias slot first); the
 * courtyard's own models take the office's brush slots; the office's second load then finds too few brush slots for its
 * world and submodels and gives the rest the first handed-back alias slots: the view model's, the dagger's and, on that
 * engine, the arms', whose holder still drew them, so the first frame asked Mod_Extradata for a present brush. Now the
 * arms claim their slots again right after every flush (aw_view.c AW_ViewPartsKeep), so no new name is given them, and
 * every frame asks each by name (hparts_hold).
 * Checks: (a) the numbers of each map: slots known and in use, the player parts among them; (b) the second load of the
 * office gives at least one of its submodels a slot an alias model had (the old run's condition is met); (c) every
 * first-person frame of the five maps draws exactly the arms' six parts and the dagger, each through Mod_Extradata, and
 * no arm part is lost or read again after it was assembled; (d) the arms' pinned bytes stay as assembled. */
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
static const char *stage="the start";

void Sys_Error(char *error,...){
    va_list a;
    printf("Sys_Error at %s: ",stage);va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);
}
void Host_Error(char *error,...){
    va_list a;
    printf("Host_Error at %s: ",stage);va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);
}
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

/* ---- the animation tables: the first-person one (the arms' parts end in 1) and the body's ---- */
static aw_skel_table_t table_1st,table_body;
const aw_skel_table_t *AW_SkelTableFor(const char *name){
    return !strcmp(name,"progs/humanoid_1st.awsk")?&table_1st:!strcmp(name,"progs/humanoid.awsk")?&table_body:NULL;
}
long AW_SkelTableRelease(const char *name,int (*in_use)(const aw_skel_table_t *t)){(void)name;(void)in_use;return 0;}

/* ---- the real model table, its load rule and a map's submodels ---- */
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"
static model_t *test_read(model_t *mod,qboolean crash);
unsigned long aw_alias_reads;   /* model.c: counted by Mod_LoadModel */
#include "load_rule_slice.c"
model_t *loadmodel;             /* model.c: the model being loaded (the submodel loop moves it) */
static float RadiusFromBounds(vec3_t mins,vec3_t maxs){
    int i;vec3_t corner;
    for(i=0;i<3;i++)corner[i]=fabs(mins[i])>fabs(maxs[i])?fabs(mins[i]):fabs(maxs[i]);
    return (float)sqrt(corner[0]*corner[0]+corner[1]*corner[1]+corner[2]*corner[2]);
}
#include "submodel_slice.c"

/* the maps of the route: each world's file and its submodels with the world as submodel 0 (the counts are the
 * constructed part of the order, see the header: Seyda Neen 79 "*N", the census office 36, the courtyard 1) */
#define WORLDS 4
static const struct {const char *name;int subs;} worlds[WORLDS]={
    {"maps/prison.bsp",1},{"maps/seyda-chim.chim",80},{"maps/census.bsp",37},{"maps/sncourt-chim.chim",2}};
static dmodel_t submodels[WORLDS][96];
static unsigned long file_reads,arm_reads,brush_reads;
/* what model.c's readers do with a file: a map loads as a brush, present from the start (AW_TryStreamBrush), and its
 * submodels take their slots (AW_BrushFinish); an alias model is read into the cache: the hands' view model and the baked
 * hands (28 frames, the torch arms 8), an item or a map's own model (1), a player part on the table its name names */
static model_t *test_read(model_t *mod,qboolean crash){
    aliashdr_t *h;int i;
    for(i=0;i<WORLDS;i++)if(!strcmp(mod->name,worlds[i].name)){
        loadmodel=mod;mod->needload=NL_PRESENT;mod->type=mod_brush;mod->cache.data=NULL;
        memset(submodels[i],0,sizeof(submodels[i]));
        mod->submodels=submodels[i];mod->numsubmodels=worlds[i].subs;mod->numclipnodes=1;
        mod->numframes=2;mod->flags=0;
        brush_submodels(mod);
        brush_reads++;
        return mod;
    }
    if(strncmp(mod->name,"progs/",6)){
        if(crash)Host_Error("Model %s not found",mod->name);
        return NULL;
    }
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

/* ---- one first-person frame, as the renderer draws it: every alias through Mod_Extradata (r_alias.c) ---- */
static char drawn[16][MAX_QPATH];
static int drawn_count;
void R_AliasDrawModel(alight_t *lighting){
    (void)lighting;
    /* r_alias.c R_AliasDrawModel's first step: the model's data, read from its file when it is not in memory */
    (void)Mod_Extradata(currententity->model);
    if(drawn_count<16)snprintf(drawn[drawn_count],MAX_QPATH,"%s",currententity->model->name);
    drawn_count++;
}
static model_t *view_model;    /* the hands' view model the client precached for this map */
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
/* the frame drew exactly the arms' six parts and the dagger; else what it drew, said */
static int drew_arms(const char *when){
    int i,same=drawn_count==7;
    for(i=0;same && i<7;i++)same=!strcmp(drawn[i],dressed[i]);
    if(!same){
        printf("%s: drew %d:",when,drawn_count);
        for(i=0;i<drawn_count && i<16;i++)printf(" %s",drawn[i]);
        printf("\n");
    }
    return same;
}
static int slots_in_use(int *parts){
    int i,used=0,n=0;
    for(i=0;i<mod_numknown;i++){
        model_t *m=Mod_Known(i);
        if(m->needload==NL_UNREFERENCED)continue;
        used++;if(!strncmp(m->name,"progs/parts/",12))n++;
    }
    if(parts)*parts=n;
    return used;
}
static int slot_of(const char *name){
    int i;
    for(i=0;i<mod_numknown;i++)if(!strcmp(Mod_Known(i)->name,name))return i;
    return -1;
}
/* a map's load in SV_SpawnServer's order: the clear (its real lines), the world and its submodels, the hands' view
 * model, then OWN models of the map's own (PREFIX: names no other map has) */
static void map_load(int world,int own,const char *prefix){
    char name[MAX_QPATH];int i;
    spawn_clear();
    CHECK(Mod_ForName((char *)worlds[world].name,true)!=NULL);
    for(i=1;i<worlds[world].subs;i++){
        snprintf(name,sizeof(name),"*%d",i);
        CHECK(Mod_ForName(name,true)!=NULL);
    }
    view_model=Mod_ForName("progs/v_nord.mdl",true);
    for(i=0;i<own;i++){
        snprintf(name,sizeof(name),"progs/%s/%03d.mdl",prefix,i);
        CHECK(Mod_ForName(name,true)!=NULL);
    }
}
/* the body's 21 parts (the third person's, the inventory's), looked up by name after the first frame */
#define BODY_PARTS 21
static void look_up_body(void){
    char part[MAX_QPATH];int k;
    for(k=0;k<BODY_PARTS;k++){
        snprintf(part,sizeof(part),"progs/parts/ee/eeeeee%04d.mdl",k*2);
        CHECK(Mod_ForName(part,true)!=NULL);
    }
}
static void wear(int slot,const char *id){
    snprintf(aw_state.inventory.equipped[slot],sizeof(aw_state.inventory.equipped[slot]),"%s",id);
}

/* the arms' parts in use in their slots (claimed again after a flush): the run's counts did not include them */
static int arms_in_use(void){
    int i,n=0;
    for(i=0;i<mod_numknown;i++){
        model_t *m=Mod_Known(i);
        if(m->needload!=NL_UNREFERENCED && !strncmp(m->name,"progs/parts/",12) && strncmp(m->name,"progs/parts/ee/",15))n++;
    }
    return n;
}

/* the maps' own model counts (with the submodel counts above: the run's 134 known before the office, 256 known and 226
 * in use there, 61 in use in the courtyard) */
#define SEYDA_OWN 24
#define CENSUS_OWN 166
#define COURT_OWN 36

int main(void){
    static unsigned char hands[8+196];
    static char was_alias[2048];
    int built,i,parts,taken=0,arm_slot[6];unsigned long pinned_arms,reads;char when[96];
    const char *const visit[5]={"the opening ship","Seyda Neen","the census office","the courtyard",
                                "the census office again"};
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
    aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;aw_hand_weapon_item=dagger;
    wear(AW_SLOT_ROBE,"common_robe_01");wear(AW_SLOT_RGAUNTLET,"iron_gauntlet_right");wear(AW_SLOT_LGAUNTLET,"iron_bracer_left");

    /* the opening ship: its world and the hands' view model; the arms assembled at its first frame (the table's first
     * alias slots after the view model: the constructed order) */
    stage=visit[0];
    CHECK(Mod_ForName((char *)worlds[0].name,true)!=NULL);
    view_model=Mod_ForName("progs/v_nord.mdl",true);
    first_person();
    CHECK(drew_arms(visit[0]));
    CHECK(hparts.count==6 && arm_reads==6 && !legacy_draws);
    for(i=0;i<6;i++)arm_slot[i]=slot_of(dressed[i]);
    for(i=0;i<6;i++)CHECK(arm_slot[i]>=3 && arm_slot[i]<=8);   /* after the world, the view model and the dagger */
    look_up_body();
    built=hparts_built;pinned_arms=aw_cache_pinned_bytes;reads=arm_reads;
    CHECK(pinned_arms==6*MODEL_BYTES);
    printf("%s %s: model table %d slots in use of %d known; the arms' parts in slots %d-%d, %lu KB pinned\n",
           failures?"FAILED":"ok",visit[0],slots_in_use(NULL),mod_numknown,arm_slot[0],arm_slot[5],pinned_arms/1024);

    /* Seyda Neen, the census office, the courtyard by the captain's door, the census office again by the courtyard's */
    for(i=1;i<5;i++){
        int world=i==4?2:i,before=failures,k;
        stage=visit[i];
        if(i==4)for(k=0;k<mod_numknown && k<(int)sizeof(was_alias);k++)
            was_alias[k]=Mod_Known(k)->type==mod_alias && Mod_Known(k)->needload!=NL_UNREFERENCED;
        if(i==2)CHECK(mod_numknown==134);                     /* (a) the log's table before the census office */
        map_load(world,i==1?SEYDA_OWN:i==3?COURT_OWN:CENSUS_OWN,i==1?"seyda":i==3?"sncourt":"census");
        if(i==4){
            /* (b) the old run's condition: a submodel of the office given a slot an alias model had */
            char name[16];
            for(k=1;k<worlds[2].subs;k++){
                int at;snprintf(name,sizeof(name),"*%d",k);at=slot_of(name);
                if(at>=0 && at<(int)sizeof(was_alias) && was_alias[at])taken++;
            }
            CHECK(taken>0);
        }
        snprintf(when,sizeof(when),"%s, its first first-person frame",visit[i]);
        stage=when;
        first_person();                                        /* (c) */
        CHECK(drew_arms(when));
        CHECK(hparts_built==built && arm_reads==reads && !legacy_draws);
        for(k=0;k<6;k++)CHECK(slot_of(dressed[k])==arm_slot[k]);
        CHECK(aw_cache_pinned_bytes==pinned_arms);             /* (d) */
        look_up_body();
        {   int used=slots_in_use(&parts),arms=arms_in_use();
            /* (a) the run's counts, which did not include the arms' slots */
            if(i==2)CHECK(used-arms==226 && mod_numknown==256 && parts-arms==BODY_PARTS);
            if(i==3)CHECK(used-arms==61 && mod_numknown==256 && parts-arms==BODY_PARTS);
            if(i==4)CHECK(used-arms==226 && mod_numknown==256 && parts-arms==BODY_PARTS);
            printf("%s %s: model table %d slots in use of %d known, %d of them player parts (the arms' %d among "
                   "them); %lu KB pinned\n",failures==before?"ok":"FAILED",visit[i],used,mod_numknown,parts,arms,
                   aw_cache_pinned_bytes/1024);
        }
        if(i==4)printf("%s the census office again: %d of its %d submodels took slots alias models had held; the arms "
                       "kept slots %d-%d\n",taken>0?"ok":"FAILED",taken,worlds[2].subs-1,arm_slot[0],arm_slot[5]);
    }
    CHECK(!said_lost);
    if(failures){printf("%d checks failed\n",failures);return 1;}
    printf("the census office loaded again from its courtyard: the first-person arms drawn, all checks passed\n");
    return 0;
}
