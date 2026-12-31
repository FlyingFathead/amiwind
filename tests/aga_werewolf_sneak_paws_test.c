/* SPDX-License-Identifier: GPL-2.0-or-later
 * WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74 (v0.0.74): in werewolf form, sneaking with the claws put away, the first
 * person shows the werewolf's paws on its sneak groups, as the original does (idlesneak standing, a sneak gait moving:
 * its lead-in once, then its loop; the side rule, the rate; tools/werewolf_parts.py SNEAK_STANCES), and nothing when it
 * does not sneak. Run on the real code (tests/test_werewolf_sneak_paws.py cuts the pieces, as
 * tests/test_werewolf_view_switch.py does): the server's hands (aw_hands.c AW_HandsTick and hands_down, which send the
 * arms), the model table of model.c, the part sets of aw_view.c and its sneak hook (hand_were_sneak), the real
 * aw_hand_models.c and r_main.c R_DrawViewModel, whose every alias drawn is recorded, and the sneak rate's rule cut from
 * aw_animpick_rules.inc. Before v0.0.74 the hands put away sent no arms in werewolf form: the sneak drew nothing. */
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
#include "aw_animpick.h"
#include "aw_torch.h"
#include <stdarg.h>

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

client_state_t cl;
client_static_t cls;
server_t sv;
server_static_t svs;
char *pr_strings;
keydest_t key_dest=key_game;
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

/* ---- the player: one edict, its hands' QuakeC fields, the sneak key ---- */
static edict_t player;
static client_t client;
static eval_t f_state,f_goal,f_started,f_torch,f_latched;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){
    if(ed!=&player)return NULL;
    return !strcmp(field,"aw_hand_state")?&f_state:!strcmp(field,"aw_hand_goal")?&f_goal:
           !strcmp(field,"aw_hand_started")?&f_started:!strcmp(field,"aw_torch")?&f_torch:
           !strcmp(field,"aw_attack_latched")?&f_latched:NULL;
}
static int sneaking;
int AW_MoveSneaking(void){return sneaking;}
/* aw_view.c's statics the sneak hook reads that its part-set slice does not hold */
static int owned;
static edict_t *local_player(void){return &player;}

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

/* ---- the four tables: the player's body and arms, the werewolf's body and arms ---- */
static aw_skel_table_t table_1st,table_body,table_w,table_w1;
const aw_skel_table_t *AW_SkelTableFor(const char *name){
    return !strcmp(name,"progs/humanoid_1st.awsk")?&table_1st:!strcmp(name,"progs/humanoid.awsk")?&table_body:
           !strcmp(name,"progs/werewolf.awsk")?&table_w:!strcmp(name,"progs/werewolf_1st.awsk")?&table_w1:NULL;
}
long AW_SkelTableRelease(const char *name,int (*in_use)(const aw_skel_table_t *t)){(void)name;(void)in_use;return 0;}

model_t *Mod_LoadModel(model_t *mod,qboolean crash);
#include "model_table_slice.c"
/* a model read: a part on the table its name names (a werewolf part's file starts 0f; an arm part's ends in 1) */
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
    aw_file_finds+=3;
    return mod;
}

#include "view_parts_slice.c"
#include "view_sneak_slice.c"
#include "sneak_rate_slice.c"

/* ---- the image's files: both recipes with the dark elf man and the werewolf, the hands' clips ---- */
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
static const char clips[]="AWHA1\nclip idle 0 8 2.700000\nclip draw 8 6 0.470000\nclip lower 14 4 0.270000\n"
                          "clip punch 18 10 1.070000\n";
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
    *file=tmpfile();
    if(!*file)return -1;
    if(!strcmp(filename,AW_HAND_TABLE_PATH)){
        fwrite(clips,1,strlen(clips),*file);fseek(*file,0,SEEK_SET);
        return (int)strlen(clips);
    }
    memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=(unsigned char)frames;
    fwrite(header,1,sizeof(header),*file);fseek(*file,0,SEEK_SET);
    return (int)sizeof(header);
}

/* ---- one frame: the server's hands, then the first-person view model as the client draws it ---- */
static char drawn[16][MAX_QPATH];
static int drawn_count;
void R_AliasDrawModel(alight_t *lighting){
    (void)lighting;
    if(drawn_count<16)snprintf(drawn[drawn_count],MAX_QPATH,"%s",currententity && currententity->model?
                                                                  currententity->model->name:"(none)");
    drawn_count++;
}
static model_t *view_model;
static char strings[64];
#define PAWS "progs/parts/0f/0f0f0f0f51.mdl"
#define SNEAK_FIRST (AW_HAND_WERE_SNEAK_STANCE*HAND_PART_FRAMES)
/* one host frame of DT seconds: the server's hands (AW_HandsTick: hands_down sends the arms or not), then the client
 * takes the server's view model and frame (the STAT_WEAPON and weaponframe it is sent) and draws the first person.
 * Returns the table frame drawn from parts, -1 when nothing was drawn. */
static int frame(float dt){
    sv.time+=dt;cl.time=sv.time;
    AW_HandsTick();
    cl.viewent.model=player.v.weaponmodel?view_model:NULL;
    cl.viewent.frame=(int)player.v.weaponframe;cl.stats[STAT_HEALTH]=100;
    drawn_count=0;hparts_shown=0;
    if(!owned)R_DrawViewModel();
    if(!drawn_count)return -1;
    if(drawn_count!=1 || strcmp(drawn[0],PAWS) || !hparts_shown){
        int i;printf("drew %d:",drawn_count);for(i=0;i<drawn_count && i<16;i++)printf(" %s",drawn[i]);printf("\n");
        failures++;return -2;
    }
    return hparts_frame;
}
/* the player's velocity: FWD along the view's heading (yaw 0: +x), SIDE to its right (-y) */
static void move(float fwd,float side){player.v.velocity[0]=fwd;player.v.velocity[1]=-side;player.v.velocity[2]=0;}
static void wear(int slot,const char *id){
    if(id)snprintf(aw_state.inventory.equipped[slot],sizeof(aw_state.inventory.equipped[slot]),"%s",id);
    else memset(aw_state.inventory.equipped[slot],0,sizeof(aw_state.inventory.equipped[slot]));
}

/* the pure rules (aw_hands.c): the movement and the frames of the sneak stances */
static void rules(void){
    aw_were_sneak_t c={-1,0,0};int k,f,seen=0;
    CHECK(AW_HandWereSneakMove(0,0,0)==AW_WERE_SNEAK_STILL);
    CHECK(AW_HandWereSneakMove(.5f,.3f,.6f)==AW_WERE_SNEAK_STILL);              /* under a unit a second: standing */
    CHECK(AW_HandWereSneakMove(40,0,40)==AW_WERE_SNEAK_FORWARD);
    CHECK(AW_HandWereSneakMove(-40,0,40)==AW_WERE_SNEAK_BACK);
    CHECK(AW_HandWereSneakMove(0,40,40)==AW_WERE_SNEAK_RIGHT);
    CHECK(AW_HandWereSneakMove(0,-40,40)==AW_WERE_SNEAK_LEFT);
    /* character.cpp 2088: sideways only when the side movement is over twice the forward one */
    CHECK(AW_HandWereSneakMove(20,40,44.7f)==AW_WERE_SNEAK_FORWARD);           /* exactly twice: still forward */
    CHECK(AW_HandWereSneakMove(19,40,44.3f)==AW_WERE_SNEAK_RIGHT);
    CHECK(AW_HandWereSneakMove(-30,-40,50)==AW_WERE_SNEAK_BACK);              /* a diagonal back: back */
    /* idlesneak: 8 frames over 2 s, looped, from its start */
    CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_STILL,.2f,1)==0);              /* a new group starts at its start */
    for(k=1;k<=40;k++){
        f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_STILL,.1f,1);
        CHECK(f>=0 && f<AW_HAND_WERE_SNEAK_IDLE_FRAMES);
        if(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES-1)seen|=1;
        if(seen&1 && f==0)seen|=2;                                             /* it wraps to its start */
    }
    CHECK(seen==3);
    CHECK(c.idle>=0 && c.idle<AW_HAND_WERE_SNEAK_IDLE_SECONDS);
    /* a gait: its lead-in once (4 frames over 4/3 s at rate 1), then its loop (8 frames) and only its loop */
    f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.1f,1);
    CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES);                                  /* sneakforward's start */
    /* a step is at most a quarter second (a longer one is cut there) */
    f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.34f,1);CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES);
    CHECK(c.gait>.249f && c.gait<.251f);
    f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.25f,1);CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES+1);
    for(k=0;k<3;k++)f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.25f,1);
    CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES+3);                                /* 1.25 s: the lead-in's last frame */
    f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.1f,1);
    CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES+4);                                /* 1.35 s: the loop's start */
    CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,1.0f,1)<AW_HAND_WERE_SNEAK_IDLE_FRAMES+12);
    for(k=0,seen=0;k<60;k++){
        f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_FORWARD,.05f,1);
        CHECK(f>=AW_HAND_WERE_SNEAK_IDLE_FRAMES+4 && f<AW_HAND_WERE_SNEAK_IDLE_FRAMES+12);
        if(f>=AW_HAND_WERE_SNEAK_IDLE_FRAMES+4 && f<AW_HAND_WERE_SNEAK_IDLE_FRAMES+12)
            seen|=1<<(f-AW_HAND_WERE_SNEAK_IDLE_FRAMES-4);
    }
    CHECK(seen==0xff);                                                         /* every loop frame, never the lead-in */
    /* the rate: twice as fast, the lead-in in half the time */
    c.move=-1;AW_HandWereSneakStep(&c,AW_WERE_SNEAK_BACK,0,2);
    AW_HandWereSneakStep(&c,AW_WERE_SNEAK_BACK,.25f,2);
    f=AW_HandWereSneakStep(&c,AW_WERE_SNEAK_BACK,.25f,2);CHECK(f==AW_HAND_WERE_SNEAK_IDLE_FRAMES+12+3);  /* at 1: +1 */
    /* another gait starts at its start; each gait's frames in SNEAK_GAITS' order (forward, back, left, right) */
    CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_LEFT,.2f,1)==AW_HAND_WERE_SNEAK_IDLE_FRAMES+24);
    CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_RIGHT,.2f,1)==AW_HAND_WERE_SNEAK_IDLE_FRAMES+36);
    for(k=0;k<200;k++)CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_RIGHT,.25f,10)<AW_HAND_WERE_SNEAK_FRAMES);
    /* stopping starts idlesneak again from its start */
    CHECK(AW_HandWereSneakStep(&c,AW_WERE_SNEAK_STILL,.2f,1)==0);
    CHECK(AW_HAND_WERE_SNEAK_IDLE_FRAMES+4*(AW_HAND_WERE_SNEAK_LEAD_FRAMES+AW_HAND_WERE_SNEAK_LOOP_FRAMES)==
          AW_HAND_WERE_SNEAK_FRAMES);
    CHECK(AW_HAND_WERE_SNEAK_STANCE+AW_HAND_WERE_SNEAK_STANCES==HAND_PART_STANCES);
}

int main(void){
    static unsigned char hands[8+196];
    int k,f,lead,loop,stance0;
    rules();
    memcpy(hands,"AWH1",4);hands[5]=1;hands[7]=196;
    strcpy((char *)hands+8,"dark elf");
    strcpy((char *)hands+8+68,"progs/hands/darkelf_m.mdl");
    strcpy((char *)hands+8+132,"progs/hands/darkelf_m_t.mdl");
    CHECK(AW_HandModelsDecode(hands,sizeof(hands)));
    aw_fp_stiff=1; /* The normal ready idle is still. Sneak paws must keep animating. */
    r_drawviewmodel.value=1;
    parts_cvar.value=player_cache_cvar.value=hand_parts_cvar.value=1;
    table_1st.frames=HAND_PART_FRAMES*12;table_w1.frames=HAND_PART_FRAMES*HAND_PART_STANCES;
    table_1st.bones=table_w1.bones=40;
    table_body.frames=table_w.frames=1000;table_body.bones=61;table_w.bones=40;
    strcpy(aw_races[0].id,"dark elf");aw_race_count=1;
    aw_character.valid=1;aw_character.race=0;aw_character.female=0;aw_character.head=aw_character.hair=-1;
    aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;aw_hand_werewolf=hand_werewolf;
    aw_hand_were_sneak=hand_were_sneak;
    /* the server: one player, the hands' view model precached */
    strcpy(strings+1,"progs/v_nord.mdl");pr_strings=strings;sv.model_precache[1]=strings+1;
    sv.active=1;sv.time=1;svs.maxclients=1;svs.clients=&client;client.edict=&player;player.v.health=100;
    cls.state=ca_connected;cls.signon=SIGNONS;
    view_model=Mod_ForName("progs/v_nord.mdl",true);
    /* the player's own form, the hands put away, sneaking: nothing in first person (as before, and as the original) */
    sneaking=1;
    for(k=0;k<5;k++)CHECK(frame(.05f)==-1);
    /* the change of form (the werewolf robe worn), the claws put away, not sneaking: no paws (its idle holds them below
     * the view) */
    wear(AW_SLOT_ROBE,AW_PARTS_WEREWOLF_ROBE);sneaking=0;
    for(k=0;k<5;k++)CHECK(frame(.05f)==-1);
    CHECK(player.v.weaponmodel==0);
    /* sneaking, standing: the paws on idlesneak, its 8 frames over 2 s from its start, looped */
    sneaking=1;move(0,0);
    f=frame(.05f);
    CHECK(f==SNEAK_FIRST);
    CHECK(player.v.weaponmodel!=0);                                            /* the server sends the arms */
    CHECK(hparts_were && !strcmp(hparts.table,"progs/werewolf_1st.awsk"));
    for(k=0,lead=0;k<60;k++){
        f=frame(.05f);
        CHECK(f>=SNEAK_FIRST && f<SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES);
        if(f==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES-1)lead=1;
    }
    CHECK(lead);
    /* sneaking forward at 40 units a second (the rate 40 / AW_PICK_SNEAK_SPEED): sneakforward from its start, its
     * lead-in, then its loop */
    move(40,0);
    f=frame(.05f);CHECK(f==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES);
    for(k=0,lead=loop=0;k<80;k++){
        f=frame(.05f)-SNEAK_FIRST-AW_HAND_WERE_SNEAK_IDLE_FRAMES;
        CHECK(f>=0 && f<AW_HAND_WERE_SNEAK_LEAD_FRAMES+AW_HAND_WERE_SNEAK_LOOP_FRAMES);
        if(f<AW_HAND_WERE_SNEAK_LEAD_FRAMES){CHECK(!loop);lead++;}else loop++;
    }
    CHECK(lead>0 && loop>0);
    /* strafing right (over twice the forward movement): sneakright from its start, in the second sneak stance */
    move(5,40);
    f=frame(.05f);CHECK(f==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES+36);
    CHECK(f/HAND_PART_FRAMES==AW_HAND_WERE_SNEAK_STANCE+1);
    /* a diagonal (the side under twice the forward): sneakforward again, from its start */
    move(30,40);
    CHECK(frame(.05f)==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES);
    /* back, left */
    move(-40,0);CHECK(frame(.05f)==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES+12);
    move(0,-40);CHECK(frame(.05f)==SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES+24);
    /* standing again: idlesneak from its start */
    move(0,0);CHECK(frame(.05f)==SNEAK_FIRST);
    /* no longer sneaking: no paws, the server sends nothing */
    sneaking=0;
    for(k=0;k<3;k++)CHECK(frame(.05f)==-1);
    CHECK(player.v.weaponmodel==0);
    /* the claws readied while sneaking (F): the hand-to-hand stance, as before (its draw, then its idle) */
    sneaking=1;player.v.impulse=202;
    for(k=0,stance0=1;k<20;k++){f=frame(.05f);if(f<0 || f>=HAND_PART_FRAMES)stance0=0;}
    CHECK(stance0 && (int)f_state._float==2);
    for(k=0;k<20;k++){frame(.05f);CHECK(player.v.weaponframe==0);}
    aw_fp_stiff=0;
    for(k=0,lead=0;k<20;k++){frame(.05f);if(player.v.weaponframe>0)lead=1;}
    CHECK(lead);
    aw_fp_stiff=1;
    /* put away again (F), still sneaking: once lowered, the sneak paws from idlesneak's start */
    player.v.impulse=202;
    for(k=0;k<20 && (int)f_state._float!=0;k++)frame(.05f);
    CHECK((int)f_state._float==0);
    f=frame(.05f);CHECK(f>=SNEAK_FIRST && f<SNEAK_FIRST+AW_HAND_WERE_SNEAK_IDLE_FRAMES);
    /* third person: the server sends no arms */
    owned=1;
    for(k=0;k<3;k++)CHECK(frame(.05f)==-1);
    CHECK(player.v.weaponmodel==0);
    owned=0;CHECK(frame(.05f)==SNEAK_FIRST);
    /* an older image (the werewolf's arms' table without the sneak stances): nothing while sneaking, as before, and
     * never the baked or legacy hands */
    table_w1.frames=HAND_PART_FRAMES*12;
    for(k=0;k<3;k++)CHECK(frame(.05f)==-1);
    CHECK(player.v.weaponmodel==0);
    table_w1.frames=HAND_PART_FRAMES*HAND_PART_STANCES;
    /* the change back (the robe off) while sneaking: the player's own form, nothing with the hands put away */
    wear(AW_SLOT_ROBE,NULL);
    for(k=0;k<3;k++)CHECK(frame(.05f)==-1);
    CHECK(!legacy_draws);
    if(failures){printf("%d checks failed\n",failures);return 1;}
    printf("the werewolf's sneak paws: idlesneak, each gait's lead-in and loop, the side rule, and none otherwise\n");
    return 0;
}
