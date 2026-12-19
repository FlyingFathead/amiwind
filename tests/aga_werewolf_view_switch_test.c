/* SPDX-License-Identifier: GPL-2.0-or-later
 * WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73: in werewolf form, the first-person werewolf arms are drawn, and
 * drawn again after a switch to third person and back (Tab and Tab), every time. Run on the real code as
 * tests/aga_fp_arms_map_test.c runs it (tests/test_werewolf_view_switch.py cuts the pieces): the model table of model.c,
 * the part sets of aw_view.c (parts_ready, hand_parts_ready, hand_parts_apply, hand_part, the werewolf's look and its
 * hand_werewolf hook), the real aw_hand_models.c and r_main.c R_DrawViewModel, whose every alias drawn is recorded.
 * A third-person stretch is what the frame asks there: AW_ViewFrame's look check and the assembled body (aw_view.c
 * body_ready -> parts_ready, over the frames its parts load in), no first-person draw.
 * It passes on the engine before v0.0.73-dev6 too (8f9ed24f2): the loss of the paws after a view switch reported in
 * v0.0.73-dev4 is not in these pieces (the part sets, the model table, the hand models and the view model's draw); it
 * keeps them from becoming the cause while the rest of the path is searched (dbg werewolf prints each link). */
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
extern int (*aw_hand_werewolf)(void);                                                  /* aw_hand_models.c */
extern struct model_s *(*aw_view_hand_part)(int i);                                     /* r_main.c */
extern cvar_t r_drawviewmodel;
void R_DrawViewModel(void);
static cvar_t parts_cvar={"aw_player_body_parts","1",true};

void Sys_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Host_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Con_Printf(char *fmt,...){char line[512];va_list a;va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);printf("console: %s",line);}
void Con_DPrintf(char *fmt,...){(void)fmt;}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int mark){(void)mark;}
int Q_strcasecmp(char *a,char *b){
    for(;*a && *b;a++,b++)if((*a|32)!=(*b|32))return -1;
    return *a || *b?-1:0;
}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,(size_t)count);}
static void AW_LoadAudioTick(void){}
void R_ClearEfrags(qboolean release_pages){(void)release_pages;}
void AW_SceneryClear(void){}
void AW_HarvestClear(void){}
void D_FlushCaches(void){}
void AW_NpcLodReset(void){}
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

/* ---- the cache (zone.c's rules that matter here) ---- */
#define MODEL_BYTES 1024
#define BLOCKS 1024
static struct {void *data;int pinned;} blocks[BLOCKS];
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
    free(c->data);blocks[i].data=NULL;blocks[i].pinned=0;c->data=NULL;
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

/* ---- the four tables: the player's body and arms, the werewolf's body and arms ---- */
static aw_skel_table_t table_1st,table_body,table_w,table_w1;
const aw_skel_table_t *AW_SkelTableFor(const char *name){
    return !strcmp(name,"progs/humanoid_1st.awsk")?&table_1st:!strcmp(name,"progs/humanoid.awsk")?&table_body:
           !strcmp(name,"progs/werewolf.awsk")?&table_w:!strcmp(name,"progs/werewolf_1st.awsk")?&table_w1:NULL;
}
static unsigned long tables_released;
long AW_SkelTableRelease(const char *name,int (*in_use)(const aw_skel_table_t *t)){(void)name;(void)in_use;tables_released++;return 0;}

model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"
/* a model read: a part on the table its name names (a werewolf part's file starts 0f; an arm part's ends in 1) */
static unsigned long file_reads;
model_t *Mod_LoadModel(model_t *mod,qboolean crash){
    aliashdr_t *h;int i,were,arm;
    (void)crash;
    if(mod->type==mod_alias && Cache_Check(&mod->cache)){mod->needload=NL_PRESENT;return mod;}
    for(i=0;i<BLOCKS && blocks[i].data;i++);
    if(i==BLOCKS){printf("FAIL the test's cache is full\n");exit(2);}
    h=(aliashdr_t *)(mod->cache.data=blocks[i].data=calloc(1,MODEL_BYTES));
    blocks[i].pinned=0;
    mod->type=mod_alias;mod->needload=NL_PRESENT;
    mod->numframes=!strncmp(mod->name,"progs/hands/",12)?(strstr(mod->name,"_t.mdl")?8:28):
                   !strcmp(mod->name,"progs/v_nord.mdl")?28:1;
    if(!strncmp(mod->name,"progs/parts/",12)){
        were=!strncmp(mod->name,"progs/parts/0f/",15);arm=mod->name[strlen(mod->name)-5]=='1';
        h->aw_skel=1;
        h->aw_skel_table=were?(arm?&table_w1:&table_w):(arm?&table_1st:&table_body);
    }
    file_reads++;aw_file_finds+=3;
    return mod;
}

#include "view_parts_slice.c"
#include "view_were_hook_slice.c"
#include "host_clear_slice.c"
#include "spawn_clear_slice.c"

/* ---- the image's files: both recipes with the dark elf man and the werewolf ---- */
static const char body_recipe[]=
    "AWPP1\nT h progs/humanoid.awsk 59 60\nT w progs/werewolf.awsk 33 34\nA h 0 progs/parts/hm.anm\n"
    "A w 0 view/parts_wm.txt\nA w 1 view/parts_wm.txt\nR dark|elf 0 h 0.9500 1.0200\nS dark|elf 0 3 aaaaaaaaaaa3\n"
    "S dark|elf 0 4 aaaaaaaaaaa4\nS dark|elf 0 26 aaaaaaaaa026\n"
    "R werewolf 0 w 1.0000 1.0000\nR werewolf 1 w 1.0000 1.0000\n"
    "S werewolf 0 3 0f0f0f0f0f03\nS werewolf 1 3 0f0f0f0f0f03\nI werewolfrobe 24 3=-/-,-/-\n";
static const char arms_recipe[]=
    "AWPP1\nT h progs/humanoid_1st.awsk 1 2\nT w progs/werewolf_1st.awsk 1 2\nA h 0 -\nA w 0 -\nA w 1 -\n"
    "R dark|elf 0 h 1.0000 1.0000\nS dark|elf 0 5 aaaaaaaa0051\nS dark|elf 0 6 aaaaaaaa0061\n"
    "R werewolf 0 w 1.0000 1.0000\nR werewolf 1 w 1.0000 1.0000\nS werewolf 0 5 0f0f0f0f0f51\nS werewolf 1 5 0f0f0f0f0f51\n";
static char file_text[1024];
byte *COM_LoadHunkFile(char *path){
    const char *text=!strcmp(path,"view/parts.txt")?body_recipe:!strcmp(path,"view/parts_1st.txt")?arms_recipe:
                     strstr(path,".anm") || strstr(path,"parts_wm")?"AWAN1\n":NULL;
    if(!text)return NULL;
    com_filesize=(int)strlen(text);memcpy(file_text,text,(size_t)com_filesize+1);
    return (byte *)file_text;
}
int COM_FOpenFile(char *filename,FILE **file){
    unsigned char header[84];
    int frames=!strncmp(filename,"progs/hands/",12)?(strstr(filename,"_t.mdl")?8:28):1;
    memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=(unsigned char)frames;
    *file=tmpfile();
    if(!*file)return -1;
    fwrite(header,1,sizeof(header),*file);fseek(*file,0,SEEK_SET);
    return (int)sizeof(header);
}

/* ---- one first-person frame (the hands up: the server's hands' view model), as the renderer draws it ---- */
static char drawn[16][MAX_QPATH];
static int drawn_count;
void R_AliasDrawModel(alight_t *lighting){
    (void)lighting;
    if(drawn_count<16)snprintf(drawn[drawn_count],MAX_QPATH,"%s",currententity && currententity->model?
                                                                  currententity->model->name:"(none)");
    drawn_count++;
}
static model_t *view_model;
#define PAWS "progs/parts/0f/0f0f0f0f51.mdl"
/* AW_ViewFrame, every frame of play in either view: the look check, then the body asked (AW_ViewIdle's vanity check
 * calls body_ready -> parts_ready whatever the view) */
static int frame_start(void){were_look_frame();return parts_ready("dark elf",0);}
static void draw_arms(void){
    cl.viewent.model=view_model;cl.viewent.frame=3;cl.stats[STAT_HEALTH]=100;
    drawn_count=0;
    R_DrawViewModel();
}
static int first_person(void){
    frame_start();
    draw_arms();
    if(drawn_count!=1 || strcmp(drawn[0],PAWS)){
        int i;printf("drew %d:",drawn_count);for(i=0;i<drawn_count && i<16;i++)printf(" %s",drawn[i]);printf("\n");
        return 0;
    }
    return 1;
}
/* one third-person frame: the look check and the assembled body (aw_view.c body_ready); no first-person draw */
static int third_person(void){return frame_start();}
/* a map's load (the client's precache): the hands' view model, then MODELS of the map's own */
static void map_load(int map,int models){
    char name[MAX_QPATH];int i;
    view_model=Mod_ForName("progs/v_nord.mdl",true);
    for(i=0;i<models;i++){snprintf(name,sizeof(name),"progs/map%02d/%03d.mdl",map,i);CHECK(Mod_ForName(name,true)!=NULL);}
}
static void wear(int slot,const char *id){
    if(id)snprintf(aw_state.inventory.equipped[slot],sizeof(aw_state.inventory.equipped[slot]),"%s",id);
    else memset(aw_state.inventory.equipped[slot],0,sizeof(aw_state.inventory.equipped[slot]));
}

int main(void){
    static unsigned char hands[8+196];
    int round,k,body;
    memcpy(hands,"AWH1",4);hands[5]=1;hands[7]=196;
    strcpy((char *)hands+8,"dark elf");
    strcpy((char *)hands+8+68,"progs/hands/darkelf_m.mdl");
    strcpy((char *)hands+8+132,"progs/hands/darkelf_m_t.mdl");
    CHECK(AW_HandModelsDecode(hands,sizeof(hands)));
    r_drawviewmodel.value=1;
    parts_cvar.value=player_cache_cvar.value=hand_parts_cvar.value=1;
    table_1st.frames=table_w1.frames=HAND_PART_FRAMES*HAND_PART_STANCES;table_1st.bones=table_w1.bones=40;
    table_body.frames=table_w.frames=1000;table_body.bones=61;table_w.bones=40;
    strcpy(aw_races[0].id,"dark elf");aw_race_count=1;
    aw_character.valid=1;aw_character.race=0;aw_character.female=0;aw_character.head=aw_character.hair=-1;
    aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;aw_hand_werewolf=hand_werewolf;
    map_load(0,10);
    /* the player's own form first, in both views, the fists up: his own body and arms assembled; then two doors to maps
     * of 240 models of their own: the model table past its static base, so a released slot is the next new name's */
    for(k=0;k<8;k++){frame_start();draw_arms();}
    for(round=1;round<=2;round++){spawn_clear();map_load(round,240);for(k=0;k<8;k++){frame_start();draw_arms();}}
    CHECK(mod_numknown>=256);
    CHECK(!hparts_were && hparts.count==2 && drawn_count==2);
    for(k=0;k<8;k++)third_person();
    for(k=0;k<3;k++){frame_start();draw_arms();}
    /* the change of form (aw_were_rules.c: every item off, the werewolf robe worn), the claws up in first person: the
     * player's own sets released at once, their slots the next names' */
    wear(AW_SLOT_ROBE,AW_PARTS_WEREWOLF_ROBE);
    for(k=0;k<8;k++)frame_start();
    CHECK(first_person());
    CHECK(hparts_were && !strcmp(hparts.table,"progs/werewolf_1st.awsk"));
    /* Tab: third person, the werewolf's body assembled over its frames; Tab: first person again; ten times */
    for(round=0;round<10;round++){
        for(k=0,body=0;k<8;k++)if(third_person()>0)body=1;
        CHECK(body && parts_were && !strcmp(parts.table,"progs/werewolf.awsk"));
        CHECK(first_person());
        for(k=0;k<5;k++)CHECK(first_person());
    }
    CHECK(!legacy_draws);
    if(failures){printf("%d checks failed\n",failures);return 1;}
    printf("the werewolf's first-person arms drawn before and after 10 switches to third person and back\n");
    return 0;
}
