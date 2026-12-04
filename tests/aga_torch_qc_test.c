/* SPDX-License-Identifier: GPL-2.0-or-later
 * The compiled QC's player fields, the engine's hand state machine (aw_hands.c; was world.qc aw_hands_update,
 * FIRST-PERSON-HANDS-IN-C-54) and the real carried-torch lifecycle in one fixture. The clips come from the image's
 * table (gfx/hand-anims.txt), set here by set_table. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_hand_state.h"
#include "aw_hand_models.h"
#include "aw_torch.h"
#include <assert.h>
#include <stddef.h>
#include <stdarg.h>
server_t sv;
server_static_t svs;
client_static_t cls;
client_state_t cl;
dlight_t cl_dlights[MAX_DLIGHTS];
refdef_t r_refdef;
keydest_t key_dest = key_game;
dprograms_t *progs;dfunction_t *pr_functions;char *pr_strings;
ddef_t *pr_globaldefs,*pr_fielddefs;dstatement_t *pr_statements;
globalvars_t *pr_global_struct;float *pr_globals;int pr_edict_size;
int com_filesize;
/* Indices come from the engine's actual builtin table in the Python runner. */
static builtin_t builtins[TEST_FLOOR_BUILTIN_INDEX+1];
builtin_t *pr_builtins=builtins;int pr_numbuiltins=sizeof(builtins)/sizeof(builtins[0]);
static byte assets[716];
static model_t torch_model_fixture,arrival_torch_model;
static model_t *active_torch_model=&torch_model_fixture;
static void (*toggle_torch)(void);
static int metadata_warnings;
static cvar_t *radius_setting,*flame_setting;
static int setting_argc=1;static char *setting_value="";
static void (*set_radius)(void),(*set_flame)(void);
int Cmd_Argc(void){return setting_argc;}
char *Cmd_Argv(int n){return n==1?setting_value:"";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_torch_radius"))radius_setting=c;else if(!strcmp(c->name,"aw_torch_flame_style"))flame_setting=c;}
void Cvar_SetValue(char *name,float value){if(!strcmp(name,"aw_torch_radius"))radius_setting->value=value;else flame_setting->value=value;}
int AW_UIColor(int r,int g,int b){assert(r==255 && g==244 && b==214);return 254;}

void Con_Printf(char *fmt,...){if(!strncmp(fmt,"Hands unavailable:",18))metadata_warnings++;}
int AW_ModalWorldFrozen(void){return 0;}
/* the image's hand clip table: none (NULL) or this text */
static char table_text[256];static int table_present;
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    assert(!strcmp(name,"gfx/hand-anims.txt"));
    if(!table_present)return -1;
    *file=fmemopen(table_text,strlen(table_text),"rb");assert(*file);
    return (int)strlen(table_text);
}
static void set_table(float draw,float idle,float lower,float punch){
    snprintf(table_text,sizeof(table_text),"AWHA1\nclip idle 0 8 %.9f\nclip draw 8 6 %.9f\nclip lower 14 4 %.9f\nclip punch 18 10 %.9f\n",
             idle,draw,lower,punch);
    table_present=1;AW_HandTableReset();
}
void Host_Error(char *fmt,...){assert(0);abort();}
void Sys_Error(char *fmt,...){assert(0);abort();}
void ED_Print(edict_t *e){assert(0);}
char *PR_GlobalString(int offset){return "test";}
char *PR_GlobalStringNoContents(int offset){return "test";}
int AW_GalleryActive(void){return 0;}
int AW_TorchTestActive(void){return 0;}
int AW_IntroImpulse(int impulse){return impulse;}
void AW_GuardTorchLoadAssets(const byte *data){assert(data==assets);}
void AW_GuardTorchInit(void){}
void AW_GuardTorchUpdate(void){}
void AW_NpcPartsReset(void){}
void AW_NpcPartsUpdate(void){}
void AW_LampInit(void){}void AW_LampUpdate(void){}
/* aw_guard_torch.c's half of the held light (HELD-LIGHT-OWN-MODEL-61) */
void AW_HeldFlameDraw(const vec3_t origin,const float shape[4],int view){(void)origin;(void)shape;(void)view;}
const aw_held_light_t *(*aw_held_light_now)(void);
void Cmd_AddCommand(char *name,void (*fn)(void)){
    if(!strcmp(name,"aw_torch_radius_set"))set_radius=fn;
    else if(!strcmp(name,"aw_torch_flame_set"))set_flame=fn;
    else if(!strcmp(name,"aw_torch_strength_set")){}
    else if(!strcmp(name,"aw_headlamp_set")){}
    else {assert(!strcmp(name,"aw_torch"));toggle_torch=fn;}
}
byte *COM_LoadHunkFile(char *name){
    assert(!strcmp(name,"gfx/torch.awt"));com_filesize=sizeof(assets);return assets;
}
model_t *Mod_ForName(char *name,qboolean crash){
    assert(!strcmp(name,"progs/v_torch.mdl"));return active_torch_model;
}
dlight_t *CL_AllocDlight(int key){cl_dlights[0].key=key;return &cl_dlights[0];}
static void rint_builtin(void){
    float value=G_FLOAT(OFS_PARM0);
    G_FLOAT(OFS_RETURN)=value>0?(int)(value+.5f):(int)(value-.5f);
}
static void floor_builtin(void){G_FLOAT(OFS_RETURN)=floor(G_FLOAT(OFS_PARM0));}
static void sprint_builtin(void){
    assert(!strcmp(G_STRING(OFS_PARM1),"Hands unavailable: invalid animation timings; rebuild converted maps.\n"));
    metadata_warnings++;
}
static float *field(edict_t *e,const char *name)
{
    int i;
    for(i=0;i<progs->numfielddefs;i++)if(!strcmp(pr_strings+pr_fielddefs[i].s_name,name))
        return (float *)&e->v+pr_fielddefs[i].ofs;
    assert(0);return NULL;
}
eval_t *GetEdictFieldValue(edict_t *e,char *name){return (eval_t *)field(e,name);}
static void hands_model(edict_t *p){
    assert(!strcmp(pr_strings+p->v.weaponmodel,"progs/v_nord.mdl"));
}
/* ED_NewString binds copied model identity into the destination VM strings. */
char *ED_NewString(char *text){
    int i;for(i=0;i<progs->numstrings;i++)if(!strcmp(pr_strings+i,text))return pr_strings+i;
    assert(0);return NULL;
}
/* Quarter-frame samples catch rounding into a different sequence before
 * its timer expires; all four authored sequences retain their exact bounds. */
static void animation_boundaries(edict_t *p,edict_t *world,int fn)
{
    static const int first[]={8,0,18,14},count[]={6,8,10,4};
    static const float duration[]={.4f,2.666667938232422f,.5f,.3f};
    int state,sample,tick;
    (void)world;set_table(duration[0],duration[1],duration[3],duration[2]);
    for(state=0;state<4;state++)for(sample=0;sample<count[state]*4;sample++){
        memset(&p->v,0,progs->entityfields*4);p->v.health=100;
        *field(p,"aw_hand_state")=state+1;*field(p,"aw_hand_goal")=state!=3;
        *field(p,"aw_hand_started")=32;
        sv.time=32+duration[state]*(sample+.25f)/(count[state]*4);
        AW_HandsTick();hands_model(p);
        if(p->v.weaponframe!=first[state]+sample/4){
            fprintf(stderr,"Hand sequence %d sample %d: frame %.9g expected %d\n",
                state+1,sample,p->v.weaponframe,first[state]+sample/4);
            assert(0);
        }
    }
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;
    *field(p,"aw_hand_state")=2;*field(p,"aw_hand_goal")=1;
    for(tick=0;tick<2000;tick++){
        sv.time=tick*.02f;AW_HandsTick();hands_model(p);
        assert(p->v.weaponframe>=0 && p->v.weaponframe<8);
        assert(*field(p,"aw_hand_state")==2);
    }
}
/* Holding LMB while F is still raising the hands must reach one attack.
 * A released click, a carried torch or lowering must not synthesize attacks. */
static void held_attack_during_draw(edict_t *p,edict_t *world,int fn)
{
    int mode,tick;
    (void)world;set_table(.4f,2,.3f,.5f);
    for(mode=0;mode<4;mode++){
        memset(&p->v,0,progs->entityfields*4);p->v.health=100;
        *field(p,"aw_hand_goal")=1;*field(p,"aw_hand_state")=1;
        *field(p,"aw_hand_started")=40;
        *field(p,"aw_torch")=mode==2;p->v.button0=1;
        sv.time=40.1f;AW_HandsTick();
        assert(*field(p,"aw_hand_state")==1);
        if(mode==1)p->v.button0=0; /* released before hands are ready */
        if(mode==3)*field(p,"aw_hand_goal")=0; /* cancelled draw */
        sv.time=40.45f;AW_HandsTick();
        sv.time=40.47f;AW_HandsTick();
        /* mode 2, a lit torch: the fists still strike (TORCH-HAND-TO-HAND-64; before, the torch took the punch's place) */
        if(!mode || mode==2){
            assert(*field(p,"aw_hand_state")==3);
            assert(*field(p,"aw_attack_latched")==1);
            for(tick=0;tick<100;tick++){
                sv.time=41+tick*.02f;AW_HandsTick();
                assert(*field(p,"aw_hand_state")==2); /* no held autofire */
            }
            p->v.button0=0;AW_HandsTick();
            p->v.button0=1;AW_HandsTick();
            assert(*field(p,"aw_hand_state")==3); /* next real press */
        }else assert(*field(p,"aw_hand_state")!=3);
    }
}
static void transition_states(edict_t *p,int fn)
{
    static const int states[6]={0,1,2,2,3,4};
    static const int goals[6]={0,1,1,1,1,0};
    static const int torches[6]={0,1,1,0,0,0};
    int i,frame,expected,torch_frame;float radius;double torch_time;
    aw_hand_snapshot_t saved;
    sv.model_precache[1]="progs/v_nord.mdl";arrival_torch_model.type=mod_alias;
    for(i=0;i<6;i++){
        memset(&p->v,0,progs->entityfields*4);p->v.health=100;p->v.button0=1;
        *field(p,"aw_hand_state")=states[i];*field(p,"aw_hand_goal")=goals[i];
        *field(p,"aw_torch")=torches[i];*field(p,"aw_attack_latched")=1;
        *field(p,"aw_hand_started")=99.89f;sv.time=100;
        AW_HandsTick();frame=p->v.weaponframe;
        active_torch_model=&torch_model_fixture;AW_TorchResetAnimation();cl.time=123.456;torch_time=AW_TorchAnimationTime();
        torch_frame=AW_TorchFrame();AW_TorchUpdate();AW_TorchViewModel();radius=cl_dlights[0].radius;
        assert(AW_HandSnapshotCapture(&saved,p,100));
        sv.time=100.03125f;AW_HandsTick();expected=p->v.weaponframe;
        /* Host_Spawn_f really zeroes all QC fields, including model and timer. */
        memset(&p->v,0,progs->entityfields*4);p->v.health=100;
        memset(&cl.viewent,0,sizeof(cl.viewent));memset(cl_dlights,0,sizeof(cl_dlights));
        active_torch_model=&arrival_torch_model;cl.time=2;sv.time=2;
        assert(AW_HandSnapshotRestore(&saved,p,2));AW_TorchRestoreAnimation(torch_time);
        assert(*field(p,"aw_hand_state")==states[i] && *field(p,"aw_hand_goal")==goals[i]);
        assert(*field(p,"aw_torch")==torches[i] && *field(p,"aw_attack_latched")==1);
        assert(p->v.weaponframe==frame);
        if(states[i])hands_model(p);else assert(!p->v.weaponmodel);
        assert(AW_TorchEquipped()==(states[i]==2 && torches[i]));
        AW_TorchUpdate();assert(cl_dlights[0].radius==radius);
        assert(AW_TorchFrame()==torch_frame);
        if(AW_TorchEquipped()){
            AW_TorchViewModel();assert(cl.viewent.model==&arrival_torch_model);
            assert(cl.viewent.frame==torch_frame); /* Before the first QC tick. */
        }
        p->v.button0=1;AW_HandsTick();
        assert(*field(p,"aw_hand_state")==states[i] && p->v.weaponframe==frame);
        sv.time=2.03125f;AW_HandsTick();assert(p->v.weaponframe==expected);
        /* Repeated crossings rebase the same phase without restarting it. */
        assert(AW_HandSnapshotCapture(&saved,p,2.03125));
        assert(AW_HandSnapshotRestore(&saved,p,7));
        sv.time=7;AW_HandsTick();assert(p->v.weaponframe==expected);
    }
    /* Long-held ready state must not lose equipment at the handoff, even
     * when its last QC idle timestamp predates a long simulation pause. */
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;p->v.button0=1;
    *field(p,"aw_hand_goal")=1;*field(p,"aw_hand_state")=2;*field(p,"aw_torch")=1;
    *field(p,"aw_attack_latched")=1;*field(p,"aw_hand_started")=.25f;
    p->v.weaponmodel=ED_NewString("progs/v_nord.mdl")-pr_strings;p->v.weaponframe=3;
    assert(AW_HandSnapshotCapture(&saved,p,121));assert(saved.age==120.75);
    sv.time=121;AW_HandsTick();expected=p->v.weaponframe;
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;
    assert(AW_HandSnapshotRestore(&saved,p,2));
    assert(p->v.weaponframe==3 && *field(p,"aw_hand_started")== -118.75f);
    assert(AW_TorchEquipped());AW_TorchUpdate();assert(cl_dlights[0].radius>0);
    p->v.button0=1;sv.time=2;AW_HandsTick();
    assert(*field(p,"aw_hand_state")==2 && p->v.weaponframe==expected && AW_TorchEquipped());
    /* Equipment intent is independent at the capture boundary. QC decides
     * when lowering/death consumes it; the transfer must not erase the bit. */
    *field(p,"aw_hand_goal")=0;*field(p,"aw_hand_state")=4;*field(p,"aw_torch")=1;
    *field(p,"aw_hand_started")=7;
    assert(AW_HandSnapshotCapture(&saved,p,7));*field(p,"aw_torch")=0;
    assert(AW_HandSnapshotRestore(&saved,p,2));assert(*field(p,"aw_torch")==1);
    /* Invalid source state and destination model identity fail closed. */
    *field(p,"aw_hand_state")=9;assert(!AW_HandSnapshotCapture(&saved,p,2));
    assert(!AW_HandSnapshotRestore(&saved,p,2));
    *field(p,"aw_hand_state")=2;*field(p,"aw_hand_started")=1.9f;
    assert(AW_HandSnapshotCapture(&saved,p,2));sv.model_precache[1]=NULL;
    assert(!AW_HandSnapshotRestore(&saved,p,2));sv.model_precache[1]="progs/v_nord.mdl";
    active_torch_model=&torch_model_fixture;
    AW_TorchResetAnimation();assert(AW_TorchAnimationTime()==cl.time);
}
/* TORCH-HAND-TO-HAND-64, the maintainer's path with a torch (the debug torch) equipped in the inventory: F raises the
 * fists and they stay up (the torch is not lit again by raising), V lights it, V puts it out and it stays out, V lights
 * it again, and the fists strike with the torch lit, which stays lit through the punch. */
extern int (*aw_torch_item_lit)(void);
static int item_equipped;
static int item_lit_fixture(void){return item_equipped;}
static void torch_hand_to_hand(edict_t *p)
{
    int i;
    set_table(.4f,2,.3f,.5f);
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;
    aw_torch_item_lit=item_lit_fixture;item_equipped=1;sv.time=50;
    /* equipped with the hands down: V's flag not set (the light itself is held and lit: HELD-LIGHT-NOT-IN-HAND-65) */
    AW_TorchUpdate();assert(!*field(p,"aw_torch"));
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    sv.time=50.5;AW_HandsTick();AW_TorchUpdate();
    assert(*field(p,"aw_hand_state")==2 && *field(p,"aw_hand_goal")==1);
    for(i=0;i<10;i++){sv.time=50.5+i*.02;AW_HandsTick();AW_TorchUpdate();}
    /* F: the fists stay up, and (LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67, decided for the project 2026-11-20) the light
     * beside them is lit by default; V puts it out */
    assert(*field(p,"aw_torch")==1 && AW_TorchEquipped());
    hands_model(p);
    toggle_torch();AW_TorchUpdate();assert(!AW_TorchEquipped() && cl_dlights[0].radius==0);  /* V: off */
    toggle_torch();AW_TorchUpdate();assert(AW_TorchEquipped() && cl_dlights[0].radius>0);   /* V: on */
    toggle_torch();
    for(i=0;i<10;i++){sv.time=51+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(!*field(p,"aw_torch") && !AW_TorchEquipped() && cl_dlights[0].radius==0);       /* V: off, and stays off */
    toggle_torch();AW_TorchUpdate();assert(AW_TorchEquipped());                             /* V: on again */
    p->v.button0=1;sv.time=52;AW_HandsTick();AW_TorchUpdate();
    assert(*field(p,"aw_hand_state")==3 && AW_TorchEquipped());   /* the fists strike, the torch stays lit */
    p->v.button0=0;
    for(i=0;i<40;i++){sv.time=52+i*.02;AW_HandsTick();AW_TorchUpdate();assert(AW_TorchEquipped());}
    assert(*field(p,"aw_hand_state")==2);
    /* TORCH-INVENTORY-PICTURE-64: unequipped in the inventory, the torch is gone at once, before any update runs (the
     * inventory's picture re-renders in that moment) */
    item_equipped=0;assert(!AW_TorchEquipped());
    AW_TorchUpdate();assert(!*field(p,"aw_torch") && !AW_TorchEquipped() && cl_dlights[0].radius==0);
    item_equipped=1;AW_TorchUpdate();assert(AW_TorchEquipped());   /* equipped again with the hands up: lit */
    aw_torch_item_lit=NULL;
}
/* READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66): readied magic puts the carried torch away, as the original (the spell is a
 * two-handed draw, which hides the carried-left item): with the torch lit, R (the magic key; the hands stay up) leaves no
 * torch and no light, its lit flag kept, and V changes nothing; F (the weapon stance) brings the torch back lit. In the
 * game the hook is aw_view.c's left_put_away. v0.0.66-dev1 kept the torch lit, and its arms took the place of the open
 * hands. */
extern int (*aw_torch_put_away)(void);
static int magic_put_away(void){return aw_magic_readied;}
static void torch_magic_ready(edict_t *p)
{
    int i,g;
    set_table(.4f,2,.3f,.5f);
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;
    aw_torch_item_lit=item_lit_fixture;item_equipped=1;aw_torch_put_away=magic_put_away;aw_magic_readied=0;sv.time=60;
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    for(i=0;i<30;i++){sv.time=60.02+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(*field(p,"aw_hand_state")==2 && !aw_magic_readied);
    toggle_torch();AW_TorchUpdate();assert(AW_TorchEquipped() && cl_dlights[0].radius>0);      /* V: the torch lit */
    /* R, as aw_cast.c ready_command presses it */
    g=*field(p,"aw_hand_goal")!=0;AW_HandReadyPress(AW_READY_MAGIC_KEY,&g,&aw_magic_readied);*field(p,"aw_hand_goal")=(float)g;
    for(i=0;i<10;i++){sv.time=61+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(aw_magic_readied && *field(p,"aw_hand_state")==2);
    assert(!AW_TorchEquipped() && !AW_HeldLight() && cl_dlights[0].radius==0);   /* put away: no torch, no light */
    assert(*field(p,"aw_torch")==1);                                              /* its lit flag kept */
    toggle_torch();assert(*field(p,"aw_torch")==1 && !AW_TorchEquipped());        /* V changes nothing */
    /* F: the weapon stance; the magic goes, the hands stay up, the torch is back lit */
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    assert(!aw_magic_readied && *field(p,"aw_hand_goal")==1 && AW_TorchEquipped() && cl_dlights[0].radius>0);
    aw_torch_put_away=NULL;aw_torch_item_lit=NULL;
}
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67 (decided for the project 2026-11-20): a light equipped beside the weapon or the
 * fists is lit by default: F raises the hands and lights it; V after F puts out only the light and lights it again,
 * each with its notice; a punch never lights it again (TORCH-HAND-TO-HAND-64); lowering puts it out and F lights it
 * again. Since TORCH-HAND-TO-HAND-64 (06e9c4a7, v0.0.65) F left it out: the weapon or the fists came up without the
 * light, and V then lit it in the weapon's place. This phase FAILS on that code (after F: aw_torch 0). The notice
 * hook is weak here so the phase also links against a torch without it (the old code). */
__attribute__((weak)) void (*aw_torch_notice)(int lit);
static int notices[2];
static void notice_fixture(int lit){notices[lit!=0]++;}
static void light_lit_by_default(edict_t *p)
{
    int i;
    set_table(.4f,2,.3f,.5f);
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;
    aw_torch_item_lit=item_lit_fixture;item_equipped=1;aw_torch_notice=notice_fixture;notices[0]=notices[1]=0;sv.time=70;
    /* equipped, nothing readied: V's flag out, the light held and lit in the left hand (HELD-LIGHT-NOT-IN-HAND-65; out
     * until v0.0.72-dev1) */
    AW_TorchUpdate();assert(!*field(p,"aw_torch") && AW_TorchEquipped() && cl_dlights[0].radius>0);
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    for(i=0;i<30;i++){sv.time=70.02+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(*field(p,"aw_hand_state")==2 && *field(p,"aw_hand_goal")==1);
    assert(*field(p,"aw_torch")==1 && AW_TorchEquipped() && cl_dlights[0].radius>0);   /* F: up and lit */
    toggle_torch();AW_TorchUpdate();
    assert(!*field(p,"aw_torch") && !AW_TorchEquipped() && cl_dlights[0].radius==0);   /* V: out ... */
    assert(notices[0]==1 && notices[1]==0);                                             /* ... and said so */
    p->v.button0=1;sv.time=71;AW_HandsTick();AW_TorchUpdate();assert(*field(p,"aw_hand_state")==3);
    p->v.button0=0;
    for(i=0;i<40;i++){sv.time=71+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(*field(p,"aw_hand_state")==2 && !*field(p,"aw_torch"));      /* a punch never lights it again */
    toggle_torch();AW_TorchUpdate();
    assert(*field(p,"aw_torch")==1 && AW_TorchEquipped() && notices[1]==1);            /* V: lit again, said so */
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    for(i=0;i<30;i++){sv.time=72+i*.02;AW_HandsTick();AW_TorchUpdate();}
    /* F: down, V's flag out; the light still held and lit with nothing readied (HELD-LIGHT-NOT-IN-HAND-65) */
    assert(!*field(p,"aw_hand_state") && !*field(p,"aw_hand_goal") && !*field(p,"aw_torch") && AW_TorchEquipped());
    toggle_torch();assert(!*field(p,"aw_torch") && notices[0]==1 && notices[1]==1);    /* V with the hands down: nothing */
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    for(i=0;i<30;i++){sv.time=73+i*.02;AW_HandsTick();AW_TorchUpdate();}
    assert(*field(p,"aw_hand_state")==2 && *field(p,"aw_torch")==1 && AW_TorchEquipped());   /* F again: lit again */
    aw_torch_item_lit=NULL;aw_torch_notice=NULL;
}
/* HELD-LIGHT-NOT-IN-HAND-65: an equipped light is held in the left hand, lit, with NOTHING readied, as the original
 * (OpenMW 0.51, read not copied: mwmechanics/character.cpp updateWeaponState plays the "torch" group on the left arm
 * while the carried-left light is visible; mwrender/npcanimation.cpp updateCarriedLeftVisible hides it only for a
 * two-handed draw, and with nothing drawn the weapon type has no flags). The server shows the arms for it at the draw's
 * first frame (aw_hands.c hands_down); F raises the fists beside it and the light stays lit through the draw and the
 * lowering; put away (a two-handed weapon drawn, magic ready), unequipped or dead: nothing held, no arms. Until
 * v0.0.72-dev1 the light was held and lit only with the hands up: this phase FAILS on that code (nothing readied:
 * AW_TorchEquipped 0, no light, no arms). */
static int put_away_now;
static int put_away_fixture(void){return put_away_now;}
static void light_held_with_nothing_readied(edict_t *p)
{
    int i;
    set_table(.4f,2,.3f,.5f);
    memset(&p->v,0,progs->entityfields*4);p->v.health=100;sv.time=80;
    aw_torch_item_lit=item_lit_fixture;item_equipped=1;aw_torch_put_away=put_away_fixture;put_away_now=0;
    AW_HandsTick();AW_TorchUpdate();
    assert(!*field(p,"aw_hand_state") && !*field(p,"aw_hand_goal") && !*field(p,"aw_torch"));
    assert(AW_HeldLightDown() && AW_TorchEquipped() && cl_dlights[0].radius>0);   /* nothing readied: held and lit */
    hands_model(p);assert(p->v.weaponframe==8);                    /* the arms at the draw's first frame, for the light */
    toggle_torch();AW_TorchUpdate();assert(!*field(p,"aw_torch") && AW_TorchEquipped());   /* V, hands down: nothing */
    /* F: the fists come up beside it, the light lit all the way through the draw */
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    assert(*field(p,"aw_hand_state")==1 && !AW_HeldLightDown() && AW_TorchEquipped() && cl_dlights[0].radius>0);
    for(i=0;i<30;i++){sv.time=80.02+i*.02;AW_HandsTick();AW_TorchUpdate();assert(AW_TorchEquipped() && cl_dlights[0].radius>0);}
    assert(*field(p,"aw_hand_state")==2 && *field(p,"aw_torch")==1);
    /* F again: the fists go down, the light lit all the way through the lowering and after it */
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();assert(*field(p,"aw_hand_state")==4 && !AW_HeldLightDown());
    for(i=0;i<30;i++){sv.time=81+i*.02;AW_HandsTick();AW_TorchUpdate();assert(AW_TorchEquipped() && cl_dlights[0].radius>0);}
    assert(!*field(p,"aw_hand_state") && AW_HeldLightDown());hands_model(p);assert(p->v.weaponframe==8);
    /* put away (a drawn two-handed weapon, readied magic: aw_view.c left_put_away): not held, no light, no arms */
    put_away_now=1;AW_HandsTick();AW_TorchUpdate();
    assert(!AW_HeldLightDown() && !AW_TorchEquipped() && !AW_HeldLight() && cl_dlights[0].radius==0 && !p->v.weaponmodel);
    put_away_now=0;AW_HandsTick();AW_TorchUpdate();assert(AW_HeldLightDown() && AW_TorchEquipped());
    /* unequipped: nothing held, no arms; equipped again: held */
    item_equipped=0;AW_HandsTick();AW_TorchUpdate();
    assert(!AW_HeldLightDown() && !AW_TorchEquipped() && cl_dlights[0].radius==0 && !p->v.weaponmodel);
    item_equipped=1;AW_HandsTick();AW_TorchUpdate();assert(AW_HeldLightDown() && AW_TorchEquipped());
    /* dead: nothing held, no arms */
    p->v.health=0;AW_HandsTick();AW_TorchUpdate();
    assert(!AW_HeldLightDown() && !AW_TorchEquipped() && cl_dlights[0].radius==0 && !p->v.weaponmodel);
    p->v.health=100;aw_torch_item_lit=NULL;aw_torch_put_away=NULL;
    /* no light equipped from the inventory (no hook): the hands down show nothing, as before */
    AW_HandsTick();AW_TorchUpdate();assert(!AW_HeldLightDown() && !AW_TorchEquipped() && !p->v.weaponmodel);
}
int main(int argc,char **argv)
{
    FILE *f;byte *raw;long size;int fn,i,before,baseline;edict_t *p,*world;
    client_t client;
    assert(argc==2 || argc==3);baseline=argc==3 && !strcmp(argv[2],"baseline");
    f=fopen(argv[1],"rb");assert(f);fseek(f,0,SEEK_END);size=ftell(f);rewind(f);
    assert(size>sizeof(dprograms_t) && size<1048576);raw=malloc(size);assert(raw);
    assert(fread(raw,1,size,f)==size);fclose(f);progs=(dprograms_t *)raw;
    assert(progs->version==6);
    pr_functions=(dfunction_t *)(raw+progs->ofs_functions);pr_strings=(char *)(raw+progs->ofs_strings);
    pr_fielddefs=(ddef_t *)(raw+progs->ofs_fielddefs);pr_statements=(dstatement_t *)(raw+progs->ofs_statements);
    pr_globals=(float *)(raw+progs->ofs_globals);pr_global_struct=(globalvars_t *)pr_globals;
    pr_edict_size=(offsetof(edict_t,v)+progs->entityfields*4+7)&~7;
    sv.edicts=calloc(2,pr_edict_size);assert(sv.edicts);world=sv.edicts;p=NEXT_EDICT(world);
    pr_global_struct->self=EDICT_TO_PROG(p);builtins[TEST_RINT_BUILTIN_INDEX]=rint_builtin;builtins[TEST_FLOOR_BUILTIN_INDEX]=floor_builtin;builtins[24]=sprint_builtin;
    /* the hands left the QuakeC: no aw_hands_update, no clip fields in it (FIRST-PERSON-HANDS-IN-C-54) */
    fn=0;for(i=1;i<progs->numfunctions;i++)if(!strcmp(pr_strings+pr_functions[i].s_name,"aw_hands_update"))fn=i;
    assert(!fn);
    for(i=0;i<progs->numfielddefs;i++)assert(strcmp(pr_strings+pr_fielddefs[i].s_name,"aw_hand_idle") &&
                                             strcmp(pr_strings+pr_fielddefs[i].s_name,"aw_hand_punch"));
    p->v.health=100;sv.model_precache[1]="progs/v_nord.mdl";
    memset(&client,0,sizeof(client));client.edict=p;svs.clients=&client;svs.maxclients=1;
    sv.active=true;cls.state=ca_connected;
    memcpy(assets,"AWT1",4);assets[5]=8;assets[7]=16;assets[10]=3;assets[11]=232;
    torch_model_fixture.type=mod_alias;AW_TorchInit();AW_TorchLoadAssets();assert(toggle_torch);

    /* An image without the hand clip table: refused at once, said once. */
    (void)baseline;table_present=0;AW_HandTableReset();
    p->v.impulse=202;AW_HandsTick();
    assert(!*field(p,"aw_hand_goal") && !*field(p,"aw_hand_state") && !*field(p,"aw_torch"));
    assert(!pr_strings[p->v.weaponmodel] && metadata_warnings==1);
    AW_HandsTick();assert(metadata_warnings==1); /* no per-frame warning flood */
    toggle_torch();assert(!AW_TorchEquipped() && !*field(p,"aw_torch"));

    set_table(.4f,2,.3f,.5f);
    p->v.impulse=202;AW_HandsTick();
    assert(*field(p,"aw_hand_goal")==1 && *field(p,"aw_hand_state")==1);hands_model(p);
    toggle_torch();assert(*field(p,"aw_torch")==1 && !AW_TorchEquipped());
    sv.time=.6;AW_HandsTick();assert(*field(p,"aw_hand_state")==2);hands_model(p);
    assert(AW_TorchEquipped());AW_TorchUpdate();
    assert(cl_dlights[0].radius>=189 && cl_dlights[0].radius<=196);
    AW_TorchViewModel();assert(cl.viewent.model==&torch_model_fixture);
    /* TORCH-HAND-TO-HAND-64: the fists strike with the torch lit, and it stays lit through the punch */
    p->v.button0=1;AW_HandsTick();
    assert(*field(p,"aw_hand_state")==3 && *field(p,"aw_torch")==1 && AW_TorchEquipped());
    p->v.button0=0;sv.time=1.2;AW_HandsTick();assert(*field(p,"aw_hand_state")==2 && AW_TorchEquipped());
    toggle_torch();AW_TorchUpdate();assert(!AW_TorchEquipped() && cl_dlights[0].radius==0);
    toggle_torch();AW_TorchUpdate();assert(AW_TorchEquipped() && cl_dlights[0].radius>0);
    p->v.impulse=202;AW_HandsTick();AW_TorchUpdate();
    assert(!*field(p,"aw_hand_goal") && !*field(p,"aw_torch") && *field(p,"aw_hand_state")==4);
    assert(cl_dlights[0].radius==0);
    sv.time=1.6;AW_HandsTick();
    assert(!*field(p,"aw_hand_state") && !pr_strings[p->v.weaponmodel]);
    p->v.button0=0;p->v.impulse=202;AW_HandsTick();sv.time=2.1;AW_HandsTick();
    p->v.button0=1;AW_HandsTick();assert(*field(p,"aw_hand_state")==3);
    *field(p,"aw_torch")=1;p->v.health=0;AW_HandsTick();assert(!*field(p,"aw_torch"));
    animation_boundaries(p,world,fn);
    transition_states(p,fn);
    held_attack_during_draw(p,world,fn);
    /* A resumed/transitioned state with a missing idle stamp must be rejected
     * before raise completion can divide by an invalid next-state duration. */
    p->v.health=100;*field(p,"aw_hand_goal")=1;*field(p,"aw_hand_state")=1;
    *field(p,"aw_torch")=1;set_table(.4f,0,.3f,.5f);   /* an idle of 0 s: the table is refused */
    before=metadata_warnings;AW_HandsTick();AW_TorchUpdate();
    assert(!*field(p,"aw_hand_state") && !*field(p,"aw_torch") && !pr_strings[p->v.weaponmodel]);
    assert(cl_dlights[0].radius==0 && metadata_warnings==before+1);
    torch_hand_to_hand(p);
    torch_magic_ready(p);
    light_lit_by_default(p);
    light_held_with_nothing_readied(p);
    puts("QC/torch lifecycle passed: missing metadata, raise, V toggle, viewmodel, light, lower, punch, death, zeroed-VM handoff, readied-magic, lit-by-default and held-with-nothing-readied phases.");
    free(sv.edicts);free(raw);return 0;
}
