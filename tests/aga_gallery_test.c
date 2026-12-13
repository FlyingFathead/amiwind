/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include <assert.h>
#include "aw_save.h"
#include "aw_story.h"
#include "aw_view.h"     /* the camera move kinds (the 360 turn) */
#include "aw_cam.h"      /* dbg cam orbit's default speed and its start on one entity */
#include "aw_skel.h"
#include "aw_reset.h"
#include "aw_gallery_view.h" /* the views for stills (NPC-FACE-GALLERY-RANKED-73) */
server_t sv;server_static_t svs;client_state_t cl;viddef_t vid;
vec3_t vec3_origin;
int scr_copyeverything;
int mouseX,mouseY;
qboolean mouse_has_moved,noclip_anglehack;
kbutton_t in_strafe,in_mlook;
cvar_t sensitivity={"sensitivity","1",false,1},lookstrafe,m_side,m_pitch,m_yaw,m_forward;
cvar_t r_fullbright={"r_fullbright","0",false,false,0};
/* NPC-FACE-GALLERY-RANKED-73: the views set the fov (screen.c scr_fov) and give it back */
cvar_t scr_fov={"fov","90",false,false,90};static int fov_sets;
void Cvar_Set(char *name,char *value){assert(!strcmp(name,"r_fullbright"));r_fullbright.value=atof(value);}
void Cvar_SetValue(char *name,float value){
    if(!strcmp(name,"fov")){scr_fov.value=value;fov_sets++;return;}
    assert(!strcmp(name,"r_fullbright"));r_fullbright.value=value;
}
void V_StopPitchDrift(void){}
qboolean V_ExplicitPitchCentering(void){return false;}
void AW_MenuMouse(int x,int y){}
int AW_WorldUIActive(void){return 0;}
void AW_WorldUIMouse(int x,int y){}
int AW_WorldUIKey(int key,int down){return 0;}
int AW_ReaderActive(void){return 0;}
void AW_ReaderMouse(int x,int y){}
static int opening_locked,character_modal;
int AW_OpeningLocked(void){return opening_locked;}
void AW_OpeningDockStatus(void){}
int AW_OpeningDockRouteArg(const char *word){return 0;}   /* PIER-GUARD-POST-STUCK-67 */
int AW_CharacterActive(void){return character_modal;}
void AW_CharacterMouse(int x,int y){}
static void (*command)(void),(*combat_command)(void),(*torch_command)(void);static int argc=1,bad,captures,region_selected;static char *args[4];
static char queued[64],drawn[8192];
static int opens,restores,missing_return,many,missing_catalog,disabled;
static char printed[2048];   /* a view's record line is about 900 characters */
/* Exact console text of a --no-npc-gallery build (regression: friendly notice, not a failure). */
static const char *no_gallery="This build was made without the NPC gallery (quick playtest build).\n"
    "To include it, build without --no-npc-gallery.\n";
static aw_character_t character;
/* The Vivec Arena (aw_arena.c) is its own fixture (aga_arena checks in
 * test_combat.py); here only that dbg combattest without an argument now
 * enters it, while dbg combattest gallery keeps the empty floor test. */
static int arena_commands,arena_inits;
void AW_ArenaInit(void){arena_inits++;}
void AW_ArenaEnd(void){}
void AW_ArenaCommand(int c,char **v){(void)c;(void)v;arena_commands++;}
void AW_ArenaEntities(void){assert(0);}
void AW_ArenaSpawn(edict_t *p){(void)p;assert(0);}
int AW_ArenaKey(int key,int down){(void)key;(void)down;assert(0);return 0;}
void AW_ArenaDraw(void){assert(0);}
void Cmd_AddCommand(char *s,void (*f)(void)){if(!strcmp(s,"aw_charplane"))command=f;else if(!strcmp(s,"aw_combattest"))combat_command=f;else if(!strcmp(s,"aw_torchtest"))torch_command=f;else assert(0);}
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?args[i]:"";}
void IN_AWClearButtons(void){}
void Cbuf_InsertText(char *s){strcpy(queued,s);}
void Con_Printf(char *s,...){va_list ap;va_start(ap,s);vsnprintf(printed,sizeof(printed),s,ap);va_end(ap);}
int AW_SaveSnapshot(aw_save_t *out){captures++;out->character=character;return 1;}
void AW_SaveSnapshotRestore(const aw_save_t *out){restores++;character=out->character;}
void AW_SaveRelease(aw_save_t *save){if(save)AW_ItemsFree(&save->state);}   /* the snapshot's item table */
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void AW_UIFill(int x,int y,int w,int h,int color){}
int AW_UIColor(int r,int g,int b){return 0;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 0;}   /* aw_ui.c (CURSOR-MW-58): AmiWind's own cursor here */
void AW_UIBox(int x,int y,int w,int h){}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){}
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top){
 if(mx<x || mx>=x+10 || my<y || my>=y+height || total<=visible)return -1;
 return my>=y+height-10?total-visible:0;
}
void S_LocalSound(char *s){}
void AW_UIVoiceSubtitle(const char *name,const char *text,double duration){}
static eval_t timings[4],hands[5];
static int hand_table_ok;
int AW_HandTableReady(void){return hand_table_ok;}
static const char *timing_names[]={"aw_hand_idle","aw_hand_draw","aw_hand_lower","aw_hand_punch"};
static const char *hand_names[]={"aw_hand_goal","aw_hand_state","aw_torch","aw_hand_started","aw_attack_latched"};
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    int i;if(e==sv.edicts){for(i=0;i<4;i++)if(!strcmp(name,timing_names[i]))return timings+i;}
    else for(i=0;i<5;i++)if(!strcmp(name,hand_names[i]))return hands+i;
    return NULL;
}
static char stringstore[128];char *pr_strings=stringstore;
static edict_t actor;static model_t actor_model;static int allocations,model_loads,budget_ok=1;
edict_t *ED_Alloc(void){allocations++;memset(&actor,0,sizeof(actor));return &actor;}
/* The 360 turn (NPCGALLERY-ORBIT-HOTKEY-70): dbg cam orbit's camera (aw_view.c, aw_cam.c AW_CamOrbitEntity) and the
 * HUD switch of Ctrl+Alt+H (aw_photo.c AW_HudToggle), as the gallery sees them. The step is the real one
 * (aw_cam_rules.c AW_CamOrbitStep). */
static int cam_move,orbit_starts,orbit_ends,orbit_number,orbit_photo=-1,hud_toggles;static float orbit_rate=-1;
int aw_hud_hidden;
int AW_ViewCameraMove(void){return cam_move;}
void AW_ViewOrbitEnd(int say){(void)say;if(cam_move)orbit_ends++;cam_move=AW_VIEW_CAM_NONE;}
void AW_ViewOrbitSpeed(float rate){assert(cam_move==AW_VIEW_CAM_ORBIT);orbit_rate=rate;}
int AW_CamOrbitEntity(int number,int photo,float rate){
    assert(!cam_move);orbit_starts++;orbit_number=number;orbit_photo=photo;orbit_rate=rate;cam_move=AW_VIEW_CAM_ORBIT;return 1;
}
void AW_HudToggle(void){aw_hud_hidden=!aw_hud_hidden;hud_toggles++;}
/* NPC-FACE-GALLERY-RANKED-73, the views for stills: the camera owner's still camera (aw_view.c AW_ViewFixedStart), the
 * actor held in its idle pose (aw_animkit.c AW_AnimKitHold), the client's entity, the renderer's projection numbers,
 * and the model as the renderer holds it (an alias header, its mdl and a skeletal block on a table of the humanoid
 * stick's 29 parents; the bones of the drawn frame: r_alias.c R_AliasEntityBones, here each bone moved by its own
 * offset). AngleVectors is the C library's here; the engine's own is mathlib.c's (tests/aga_gallery_view_test.c). */
static int fixed_starts,holds,hold_stops,clears,bone_calls,con_lines;static float fixed_origin[3],fixed_angles[3];
int AW_ViewFixedStart(const float *origin,const float *angles,int photo){
    assert(photo==1 && (cam_move==AW_VIEW_CAM_NONE || cam_move==AW_VIEW_CAM_FIXED));
    memcpy(fixed_origin,origin,sizeof(fixed_origin));memcpy(fixed_angles,angles,sizeof(fixed_angles));
    cam_move=AW_VIEW_CAM_FIXED;fixed_starts++;return 1;
}
int AW_AnimKitHold(edict_t *e,int *idle){assert(e==&actor);holds++;e->v.frame=40;*idle=1;return 40;}
void AW_AnimKitStop(void){hold_stops++;}
void Con_ClearNotify(void){clears++;}
int con_notify_quiet,con_asked_reply;
client_static_t cls;
entity_t cl_entities[MAX_EDICTS];
float pixelAspect=1,xcenter=159.5f,ycenter=99.5f,xscale,yscale,verticalFieldOfView,r_aliasuvscale=1;
int (*aw_gallery_view_light)(void);
void AngleVectors(vec3_t angles,vec3_t forward,vec3_t right,vec3_t up){
    double y=angles[YAW]*M_PI/180,p=angles[PITCH]*M_PI/180,r=angles[ROLL]*M_PI/180;
    double sy=sin(y),cy=cos(y),sp=sin(p),cp=cos(p),sr=sin(r),cr=cos(r);
    forward[0]=cp*cy;forward[1]=cp*sy;forward[2]=-sp;
    right[0]=-sr*sp*cy+cr*sy;right[1]=-sr*sp*sy-cr*cy;right[2]=-sr*cp;
    up[0]=cr*sp*cy+sr*sy;up[1]=cr*sp*sy-sr*cy;up[2]=cr*cp;
}
static unsigned char view_bank[4096];static aw_skel_table_t view_table;static float bone_lift[AW_SKEL_MAX_BONES][3];
static int view_nv,lod_on;static model_t lod_model;
void *Mod_Extradata(model_t *m){assert(m==&actor_model || m==&lod_model);return view_bank;}
/* aw_npc_lod.c: the render-only swap to an NPC's near model (here the same vertices under another name) */
model_t *AW_NpcLodModel(entity_t *e){assert(e==&cl_entities[5]);return lod_on?&lod_model:e->model;}
float R_AliasAxisScale(const entity_t *e,int axis){(void)axis;assert(e==&cl_entities[5]);return 1;}
int R_AliasEntityBones(const entity_t *e,float world[][3][4]){
    int b,i,j;assert(e==&cl_entities[5]);bone_calls++;
    for(b=0;b<AW_SKEL_MAX_BONES;b++)for(i=0;i<3;i++){for(j=0;j<3;j++)world[b][i][j]=i==j;world[b][i][3]=bone_lift[b][i];}
    return 1;
}
static void be16(unsigned char *p,int v){p[0]=(unsigned char)(v>>8);p[1]=(unsigned char)v;}
static void be32(unsigned char *p,unsigned long v){p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;}
static void bef(unsigned char *p,float f){union{unsigned int u;float f;}x;x.f=f;be32(p,x.u);}
/* a vertex on BONE (BONE2 weighted W, -1: none) at X Y Z in the model's units (rest scale 1/16, every bone's rest at the
 * origin, so the posed point is the rest point moved by its bone's offset) */
static void view_vert(unsigned char *block,int bone,int bone2,int w,float x,float y,float z){
    unsigned char *v=block+AW_SKEL_BLOCK_HEAD+view_nv++*AW_SKEL_VERT_BYTES;
    v[0]=(unsigned char)bone;v[1]=(unsigned char)(bone2<0?AW_SKEL_NONE:bone2);v[2]=(unsigned char)w;v[3]=0;
    be16(v+4,(int)(x*16));be16(v+6,(int)(y*16));be16(v+8,(int)(z*16));
    be16(v+10,(int)(x*16));be16(v+12,(int)(y*16));be16(v+14,(int)(z*16));
}
/* A person (STICK: the humanoid stick's parents, head bone 4) or a creature (another table, no head bone): a body on
 * bone 1, a head of 7 points on bone 4 alone (one of them with a second bone weighted 0) around (2,1,60), a nape shared
 * by the head and the neck, and a raised hand on bone 17 above the head, which tops the whole model's box. As drawn the
 * head bone is 2 up and the hand bone 4 up. */
static void view_model(int stick){
    static const short parents[29]={-1,0,1,2,3,3,5,6,7,8,8,10,8,12,3,14,15,16,17,17,19,17,21,1,23,24,1,26,27};
    aliashdr_t *h=(aliashdr_t *)view_bank;mdl_t *m;unsigned char *block;int at,i,k;
    memset(view_bank,0,sizeof(view_bank));memset(&view_table,0,sizeof(view_table));memset(bone_lift,0,sizeof(bone_lift));
    view_nv=0;view_table.bones=29;
    for(i=0;i<29;i++)view_table.parent[i]=parents[i];
    if(!stick)view_table.parent[5]=2;
    bone_lift[4][2]=2;bone_lift[17][2]=4;
    at=(int)((sizeof(aliashdr_t)+15)&~15);h->model=at;m=(mdl_t *)(view_bank+at);at+=(int)((sizeof(mdl_t)+15)&~15);
    for(k=0;k<3;k++){m->scale[k]=.5f;m->scale_origin[k]=-64;}
    h->frames[0].type=ALIAS_SINGLE;h->aw_skel=at;block=view_bank+at;
    memcpy(block,"AWSB",4);be16(block+4,1);strcpy((char *)block+8,"progs/humanoid.awsk");bef(block+40,1/16.f);
    view_vert(block,1,-1,0,-10,-5,0);view_vert(block,1,-1,0,10,5,0);view_vert(block,1,-1,0,-10,5,50);view_vert(block,1,-1,0,10,-5,50);
    view_vert(block,4,-1,0,-2,1,60);view_vert(block,4,-1,0,6,1,60);view_vert(block,4,-1,0,2,-3,60);view_vert(block,4,-1,0,2,5,60);
    view_vert(block,4,-1,0,2,1,56);view_vert(block,4,-1,0,2,1,64);
    view_vert(block,4,3,0,2,1,62);          /* a second bone weighted 0: on the head alone */
    view_vert(block,4,3,128,2,-4,56);       /* the nape: head and neck */
    view_vert(block,17,-1,0,12,0,80);       /* the raised hand, above the head */
    be32(block+44,(unsigned long)view_nv);be32(block+48,1);
    for(k=0;k<3;k++){bef(block+52+4*k,-64);bef(block+64+4*k,.5f);}
    m->numverts=view_nv;m->numframes=1;
    h->aw_skel_table=&view_table;
}
/* N drawn frames: the client's entity follows the server's actor, the renderer draws from the camera owner's view at the
 * fov in effect (r_main.c R_ViewChanged on a 320 x 200 view), then the gallery's frame step */
static void view_frames(int n){
    int i;
    for(i=0;i<n;i++){
        entity_t *ce=&cl_entities[5];int k;
        ce->model=sv.models[(int)actor.v.modelindex];ce->frame=(int)actor.v.frame;
        memcpy(ce->origin,actor.v.origin,sizeof(ce->origin));
        /* the angles as the client reads them (common.c MSG_WriteAngle, MSG_ReadAngle: 270 arrives as -90) */
        for(k=0;k<3;k++)ce->angles[k]=(signed char)(((int)actor.v.angles[k]*256/360)&255)*(360.0f/256);
        if(cam_move==AW_VIEW_CAM_FIXED){memcpy(r_refdef.vieworg,fixed_origin,12);memcpy(r_refdef.viewangles,fixed_angles,12);}
        r_refdef.fov_x=scr_fov.value;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
        r_refdef.horizontalFieldOfView=(float)(2*tan(scr_fov.value*M_PI/360));verticalFieldOfView=r_refdef.horizontalFieldOfView*200/320;
        xscale=yscale=320/r_refdef.horizontalFieldOfView;
        realtime+=.05;AW_GalleryFrame();
    }
}
static float field(const char *name,int index){
    const char *p=strstr(printed,name);float v[6];
    assert(p);p+=strlen(name);
    assert(sscanf(p,"%f,%f,%f,%f,%f,%f",&v[0],&v[1],&v[2],&v[3],&v[4],&v[5])>index);
    return v[index];
}
#define NEAR(a,b) (fabs((a)-(b))<1e-3)
/* aw_reset.c: the views end with a New Game */
static aw_reset_fn view_reset_fn;static int resets_registered;
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){
    assert(strstr(name,"gallery view") && reset && !digest);view_reset_fn=reset;resets_registered++;return 1;
}
/* The camera of a view framing BOX (aim at its middle, YAW, pitch 0) as the fit's own arithmetic, written again here:
 * the distance at which the box's every corner is inside FILL of the fov's tangents, never nearer than NEAR. */
static float expect_distance(const float box[6],float yaw,float tan_x,float tan_y){
    double y=yaw*M_PI/180,dx=box[3]-box[0],dy=box[4]-box[1];
    double depth=.5*(fabs(cos(y)*dx)+fabs(sin(y)*dy)),side=.5*(fabs(sin(y)*dx)+fabs(cos(y)*dy)),up=.5*(box[5]-box[2]);
    double d=AW_GVIEW_NEAR+depth;   /* the nearest corner the near side away */
    if(side/(AW_GVIEW_FILL*tan_x)+depth>d)d=side/(AW_GVIEW_FILL*tan_x)+depth;
    if(up/(AW_GVIEW_FILL*tan_y)+depth>d)d=up/(AW_GVIEW_FILL*tan_y)+depth;
    return (float)d;
}
/* the record's camera for a view of BOX at YAW: aimed at the box's middle, back along the view by the distance */
static void check_view(const char *view,float yaw,const float box[6]){
    char head[64];float aim[3],d,y=(float)(yaw*M_PI/180),hfov=(float)(2*tan(scr_fov.value*M_PI/360));int k;
    snprintf(head,sizeof(head),"Gallery view %s: ",view);assert(strstr(printed,head)==printed);
    for(k=0;k<3;k++){aim[k]=.5f*(box[k]+box[k+3]);assert(NEAR(field(" aim=",k),aim[k]));assert(NEAR(field(" box=",k),box[k]) && NEAR(field(" box=",k+3),box[k+3]));}
    d=expect_distance(box,yaw,hfov*.5f,hfov*200/320*.5f);
    assert(fabs(field(" dist=",0)-d)<1e-2);
    assert(fabs(field(" cam=",0)-(aim[0]-d*cos(y)))<1e-2 && fabs(field(" cam=",1)-(aim[1]-d*sin(y)))<1e-2 && NEAR(field(" cam=",2),aim[2]));
    assert(NEAR(field(" angles=",0),0) && NEAR(field(" angles=",1),yaw) && NEAR(field(" angles=",2),0));
    /* the camera the record names is the one the still was drawn from */
    for(k=0;k<3;k++)assert(fabs(field(" cam=",k)-fixed_origin[k])<1e-2 && NEAR(field(" angles=",k),fixed_angles[k]));
}
int NUM_FOR_EDICT(edict_t *e){assert(e==&actor);return 5;}
char *ED_NewString(char *s){strcpy(stringstore+1,s);return stringstore+1;}
/* MESH-SEAM-METHOD-62: the method-5 copy of the mudcrab (methods/5/<its path>), 2 triangles on 6 vertices */
static model_t method_model;static int method_loads,anim_preps,item_preps,model_named,method1_copy;
void AW_AnimPrep(edict_t *e){assert(e==&actor);anim_preps++;}
void AW_ItemsPrep(edict_t *e){assert(e==&actor);item_preps++;}
model_t *Mod_ForName(char *s,qboolean crash){
    assert(!crash);
    if(!strcmp(s,"methods/5/progs/c_mudcrab.mdl") || (method1_copy && !strcmp(s,"methods/1/progs/c_mudcrab.mdl"))){
        method_loads++;return &method_model;
    }
    assert(!strcmp(s,"gallery/m0000000000000003.mdl"));model_loads++;return &actor_model;
}
int AW_AliasBudgetAllows(int vertices,int triangles){assert((vertices==3 && triangles==1) || (vertices==6 && triangles==2));return budget_ok;}
int AW_RegionSelect(const char *name,const float *point,int intro){region_selected++;assert(!strcmp(name,"balmora"));assert(point[0]==800);return 1;}
void SV_LinkEdict(edict_t *e,qboolean touch){}
int AW_ConsoleCharWidth(void){return 8;}
int AW_ConsoleCharHeight(void){return 8;}
void AW_ConsoleCharacter(int x,int y,int c){int n=strlen(drawn);assert(n<8191);drawn[n]=(char)c;drawn[n+1]=0;}
/* NPC Gallery v2.0 (NPC-GALLERY-V2): gallery/actors.txt and the engine's own spawn path. */
static int v2cat,executed;static char parsed[1600];
double realtime;
float anglemod(float a){while(a>=360)a-=360;while(a<0)a+=360;return a;}
static globalvars_t globals;globalvars_t *pr_global_struct=&globals;
static dfunction_t spawn_function;dfunction_t *pr_functions=&spawn_function;
char *ED_ParseEdict(char *data,edict_t *ent){
    snprintf(parsed,sizeof(parsed),"%s",data);assert(strchr(parsed,'}'));
    strcpy(stringstore+64,"aw_npc");ent->v.classname=64;return data+strlen(data);
}
dfunction_t *ED_FindFunction(char *name){assert(!strcmp(name,"aw_npc"));return &spawn_function;}
void PR_ExecuteProgram(func_t f){
    assert(f==0);executed++;actor.v.modelindex=1;sv.models[1]=&actor_model;
    /* the spawn function's setmodel names the model (only where a test reads it: MODEL_NAMED) */
    if(model_named){strcpy(stringstore+96,strstr(parsed,"c_mudcrab")?"progs/c_mudcrab.mdl":"progs/a_000000000001.mdl");actor.v.model=96;}
}
void ED_Free(edict_t *e){e->free=true;}
int COM_FOpenFile(char *s,FILE **f){
    const char *catalog="AWG1 3\n7\tCREA\tm0000000000000001\tm0000000000000001\t100\t40\t150\tdagoth_ur_1\tDagoth Ur\n"
        "12\tCREA\tm0000000000000002\tm0000000000000002\t90\t40\t145\tdagoth_ur_2\tDagoth Ur\n"
        "3\tNPC_\tm0000000000000003\tm0000000000000004\t10\t8\t35\tclagius clanler\tClagius Clanler\n";
    opens++;
    if(!strcmp(s,"gallery/actors.txt")){
        if(!v2cat){*f=NULL;return -1;}
        *f=tmpfile();assert(*f);
        fputs("AWG2 2\n5\tNPC_\tfargoth\tFargoth\tWood Elf\tCommoner\tSeyda Neen\tprogs/a_000000000001.mdl\t"
              "\"classname\" \"aw_npc\" \"model\" \"progs/a_000000000001.mdl\" \"netname\" \"Fargoth\"\n"
              "9\tCREA\tmudcrab\tMudcrab\t\t\tBitter Coast Region (-2, -9)\tprogs/c_mudcrab.mdl\t"
              "\"classname\" \"aw_npc\" \"model\" \"progs/c_mudcrab.mdl\" \"netname\" \"Mudcrab\"\n",*f);
        rewind(*f);return 1;
    }
    if(!strcmp(s,"gallery/poses.txt")){*f=tmpfile();assert(*f);fputs("AWGP1\n",*f);rewind(*f);return 6;}
    if(!strcmp(s,"gallery/m0000000000000003.mdl") || !strcmp(s,"progs/a_000000000001.mdl") || !strcmp(s,"progs/c_mudcrab.mdl") ||
       !strcmp(s,"methods/5/progs/c_mudcrab.mdl") || (method1_copy && !strcmp(s,"methods/1/progs/c_mudcrab.mdl"))){
        byte header[72];int method_copy=!strncmp(s,"methods/",8);
        memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[60]=method_copy?6:3;header[64]=method_copy?2:1;
        *f=tmpfile();assert(*f);assert(fwrite(header,1,sizeof(header),*f)==sizeof(header));rewind(*f);return sizeof(header);
    }
    if(!strcmp(s,"gallery/catalog.txt") && missing_catalog){*f=NULL;return -1;}
    if(!strcmp(s,"npc-gallery-disabled.txt")){
        if(!disabled){*f=NULL;return -1;}
        *f=tmpfile();assert(*f);return 1;
    }
    if(!strncmp(s,"maps/",5)){
        if(missing_return){*f=NULL;return -1;}
        *f=tmpfile();assert(*f);return 124;
    }
    *f=tmpfile();assert(*f);
    if(many){int i;fputs("AWG1 20\n",*f);for(i=1;i<=20;i++)fprintf(*f,"%d\tNPC_\tm0000000000000003\tm0000000000000004\t10\t8\t35\tresident%d\tResident %d\n",i,i,i);}
    else fputs(bad?"AWG1 1\n1\tCREA\t../../bad\t-\t1\t2\t3\tx\tBad\n":catalog,*f);
    rewind(*f);return 1;
}
static void draw(void){drawn[0]=0;AW_GalleryDraw();}
/* aw_region.c AW_SceneMapSize: the scene's own map (no CHIM frame maps in this test). */
int AW_SceneMapSize(const char *n,char *p,int s){char b[64];FILE *f=NULL;int k;sprintf(b,"maps/%s.bsp",n);k=COM_FOpenFile(b,&f);if(f)fclose(f);else k=-1;if(p && s>0){strncpy(p,b,s-1);p[s-1]=0;}return k;}
int main(void){
    edict_t player,world;client_t client;memset(&player,0,sizeof(player));memset(&client,0,sizeof(client));
    memset(&world,0,sizeof(world));sv.edicts=&world;sv.time=10;
    sv.active=true;strcpy(sv.name,"balmora");svs.maxclients=1;svs.clients=&client;client.edict=&player;
    player.v.origin[0]=800;player.v.origin[2]=57;player.v.movetype=MOVETYPE_WALK;cl.viewangles[1]=91;vid.width=320;vid.height=200;player.v.health=73;character.level=12;
    AW_StoryReset(1);
    args[0]="aw_charplane";AW_GalleryInit();assert(command);
    missing_catalog=1;command();assert(!captures && !queued[0] && strstr(printed,"catalogue missing"));
    disabled=1;command();assert(!captures && !queued[0] && !strcmp(printed,no_gallery));
    /* Every console way in (aliases dbg gallery/npcgallery/modelgallery share
     * aw_charplane), with a lookup or a gallery verb, gets the same notice. */
    argc=2;args[1]="next";printed[0]=0;command();assert(!captures && !queued[0] && !strcmp(printed,no_gallery));
    args[1]="Dagoth";printed[0]=0;command();assert(!captures && !queued[0] && !strcmp(printed,no_gallery));argc=1;
    /* A normal build missing its catalogue keeps the repair message. */
    disabled=0;command();assert(!captures && !queued[0] && strstr(printed,"catalogue missing") && !strstr(printed,"quick playtest"));
    missing_catalog=disabled=0;command();assert(captures==1 && !strcmp(queued,"map charplane\n"));
    strcpy(sv.name,"charplane");AW_GallerySpawn(&player);draw();assert(strstr(drawn,"#7 Dagoth Ur"));
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202)); /* ordinary gallery stays restricted */
    AW_GalleryKey('N',1,1,0);draw();assert(strstr(drawn,"#12 Dagoth Ur"));
    AW_GalleryKey('N',1,1,0);draw();assert(strstr(drawn,"Clagius Clanler"));
    assert(AW_GalleryKey(K_MWHEELUP,1,0,0));draw();assert(strstr(drawn,"#12 Dagoth Ur"));
    assert(AW_GalleryKey(K_MWHEELUP,0,0,0));draw();assert(strstr(drawn,"#12 Dagoth Ur"));
    AW_GalleryKey(K_MWHEELDOWN,1,0,0);draw();assert(strstr(drawn,"Clagius Clanler"));
    AW_GalleryKey(K_MOUSE2,1,0,0);assert(AW_GalleryModal());
    AW_GalleryKey(K_MOUSE2,0,0,0);assert(AW_GalleryModal());
    AW_GalleryKey(K_MOUSE2,1,0,0);assert(!AW_GalleryModal());
    AW_GalleryKey('B',1,1,0);draw();assert(strstr(drawn,"Base body"));
    argc=2;args[1]="DAGOTHUR";command();draw();assert(strstr(drawn,"#7 Dagoth Ur") && strstr(drawn,"2 matches"));
    args[1]="dagoth_ur_2";command();draw();assert(strstr(drawn,"#12 Dagoth Ur"));
    args[1]="3";command();draw();assert(strstr(drawn,"Clagius Clanler"));
    AW_GalleryKey(K_ENTER,1,0,0);AW_GalleryKey('7',1,0,0);AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"#7 Dagoth Ur"));
    bad=1;queued[0]=0;command();assert(!queued[0]);draw();assert(strstr(drawn,"Invalid gallery"));bad=0;
    /* Help only intercepts F1 inside the gallery. Ordinary drawing never opens
     * the disk catalogue. Modal text entry cannot leak walking commands. */
    {int before=opens;draw();draw();assert(opens==before);}
    AW_GalleryKey(K_F1,1,0,0);draw();assert(strstr(drawn,"Ctrl+X") && strstr(drawn,"dbg gallery exit"));
    AW_GalleryKey(K_F1,1,0,0);
    AW_GalleryKey(K_TAB,1,0,0);draw();assert(strstr(drawn,"Gallery browser") && strstr(drawn,"3 matches"));
    {int before=opens;AW_GalleryKey('C',1,0,0);AW_GalleryKey('L',1,0,0);AW_GalleryKey('A',1,0,0);assert(opens==before);}
    AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"1 matches") && strstr(drawn,"Clagius Clanler"));
    AW_GalleryKey(K_ENTER,1,0,0);draw();assert(!strstr(drawn,"Gallery browser") && strstr(drawn,"#3 Clagius Clanler"));
    AW_GalleryKey('b',1,0,0);AW_GalleryKey('U',1,0,0);AW_GalleryKey('R',1,0,0);
    AW_GalleryKey(' ',1,0,0);AW_GalleryKey('D',1,0,0);AW_GalleryKey('A',1,0,0);
    AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"2 matches"));
    AW_GalleryKey(K_DOWNARROW,1,0,0);AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"#12 Dagoth Ur"));
    many=1;AW_GalleryKey(K_TAB,1,0,0);assert(AW_GalleryModal());
    {usercmd_t move;memset(&move,0,sizeof(move));cl.viewangles[0]=12;cl.viewangles[1]=91;
     IN_AWMouseEvent(25,10);IN_Move(&move);
     assert(cl.viewangles[0]==12 && cl.viewangles[1]==91 && !mouse_has_moved);
     assert(!move.forwardmove && !move.sidemove && !move.upmove);}
    assert(Key_AmigaRaw(0x68)==K_PGUP && Key_AmigaRaw(0xe9)==K_PGDN);
    AW_GalleryKey(Key_AmigaRaw(0x49),1,0,0);draw();assert(strstr(drawn,"Resident 7"));
    AW_GalleryKey(Key_AmigaRaw(0xc8),1,0,0);draw();assert(strstr(drawn,"Resident 1"));
    AW_GalleryKey(K_DOWNARROW,1,1,0);draw();assert(strstr(drawn,"Resident 7"));
    AW_GalleryKey(K_END,1,0,0);draw();assert(strstr(drawn,"Resident 19") && strstr(drawn,"Resident 20"));
    AW_GalleryKey(K_HOME,1,0,0);
    AW_GalleryKey(K_MWHEELDOWN,1,0,0);AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"#2 Resident 2"));
    AW_GalleryKey(K_TAB,1,0,0);AW_GalleryMouse(-150,-52); // first row, second line
    AW_GalleryKey(K_MOUSE1,1,0,0);draw();assert(!AW_GalleryModal() && strstr(drawn,"#1 Resident 1"));
    AW_GalleryKey(K_TAB,1,0,0);AW_GalleryMouse(145,50); // scrollbar bottom
    AW_GalleryKey(K_MOUSE1,1,0,0);AW_GalleryKey(K_MOUSE1,0,0,0);draw();assert(strstr(drawn,"Resident 15"));
    AW_GalleryKey(K_ESCAPE,1,0,0);assert(!AW_GalleryModal());many=0;
    character.level=99;player.v.health=1;missing_return=1;queued[0]=0;
    AW_GalleryKey('x',1,0,1);assert(!queued[0] && !restores);
    missing_return=0;AW_GalleryKey('x',1,0,1);
    assert(region_selected==1 && !strcmp(queued,"map balmora\n"));
    strcpy(sv.name,"balmora");AW_GallerySpawn(&player);assert(player.v.origin[0]==800 && player.v.origin[2]==57 && cl.viewangles[1]==91 && player.v.health==73 && character.level==12);
    assert(!AW_GalleryKey(K_F1,1,0,0) && !AW_GalleryKey(K_TAB,1,0,0));
    /* Empty combat mode reuses the map but needs no NPC catalogue, footprint,
     * actor allocation or all-appearance model load. Invalid inputs retain the
     * live game. Hands run the usual action state machine and attack binding. */
    assert(arena_inits==1);
    /* dbg combattest alone enters the Vivec Arena; the floor test is "gallery". */
    argc=1;assert(combat_command);queued[0]=0;
    {int before=captures;combat_command();assert(captures==before && !queued[0] && arena_commands==1);}
    argc=2;args[1]="help";combat_command();assert(arena_commands==1 && strstr(printed,"dbg combattest gallery"));
    argc=2;args[1]="gallery";queued[0]=0;missing_catalog=1;
    {int before=captures;combat_command();assert(captures==before && !queued[0]);}
    hand_table_ok=1;   /* the image's hand clips (aw_hands.c), no longer the maps' fields */
    missing_return=1;
    {int before=captures;combat_command();assert(captures==before && !queued[0] && strstr(printed,"floor missing"));}
    /* The combat floor is the gallery's room: a gallery-less build explains why. */
    disabled=1;
    {int before=captures;combat_command();assert(captures==before && !queued[0]);
     assert(!strncmp(printed,"Combat test uses the NPC gallery room. ",39) && !strcmp(printed+39,no_gallery));}
    disabled=0;
    args[1]="floor";
    missing_return=0;hands[0]._float=1;hands[2]._float=1;
    aw_story.stage=AW_STAGE_RACE;opening_locked=1;
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));
    combat_command();assert(!strcmp(queued,"map charplane\n"));
    /* SV_SpawnServer invokes this real hook after ED_LoadFromFile, before
     * sv.active=true. Missing authored test-map timing fields start at zero. */
    strcpy(sv.name,"charplane");sv.active=false;memset(timings,0,sizeof(timings));
    assert(!AW_GalleryActive() && !AW_TorchTestActive());
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));
    {int before=opens;AW_GalleryEntities();assert(opens==before);}
    /* no clip fields are injected any more: the hands read the image's table (FIRST-PERSON-HANDS-IN-C-54) */
    assert(timings[0]._float==0 && timings[3]._float==0);
    sv.active=true;
    AW_GallerySpawn(&player);assert(player.v.origin[0]==0 && player.v.origin[2]==17);
    assert(hands[0]._float==1 && hands[1]._float==1 && hands[2]._float==0);
    assert(AW_IntroButtons(3)==3 && AW_IntroImpulse(202)==202);
    {usercmd_t move;memset(&move,0,sizeof(move));move.forwardmove=42;AW_IntroMove(&move);assert(move.forwardmove==42);}
    character_modal=1;assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));character_modal=0;
    assert(!AW_GalleryKey(K_MOUSE1,1,0,0) && !AW_GalleryKey('f',1,0,0));
    assert(!AW_GalleryKey(K_TAB,1,0,0) && !AW_GalleryModal());
    draw();assert(strstr(drawn,"Combat test") && !strstr(drawn,"Dagoth"));
    {int before=opens;draw();draw();assert(opens==before);}
    argc=2;args[1]="punch";combat_command();assert(hands[1]._float==3 && hands[3]._float==10 && hands[4]._float==0);
    args[1]="lower";combat_command();assert(hands[1]._float==4 && hands[0]._float==0);
    args[1]="idle";combat_command();assert(hands[1]._float==2 && hands[0]._float==1);
    args[1]="draw";combat_command();assert(hands[1]._float==1);
    player.v.origin[0]=999;args[1]="center";combat_command();assert(player.v.origin[0]==0);
    AW_GalleryKey(K_F1,1,0,0);draw();assert(AW_GalleryModal() && strstr(drawn,"dbg combattest"));
    assert(AW_GalleryKey(K_MOUSE1,1,0,0));AW_GalleryKey(K_ESCAPE,1,0,0);assert(!AW_GalleryModal());
    queued[0]=0;command();assert(!queued[0] && strstr(printed,"Exit combat"));
    args[1]="exit";combat_command();assert(!strcmp(queued,"map balmora\n"));
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202) && aw_story.stage==AW_STAGE_RACE);
    strcpy(sv.name,"balmora");AW_GallerySpawn(&player);
    assert(player.v.origin[0]==800 && player.v.health==73 && character.level==12);
    assert(hands[0]._float==1 && hands[2]._float==1);
    /* Separate dark room: no catalogue required, real common capture/return,
     * valid source timing, scoped fullbright reset and ordinary V binding. */
    assert(torch_command);argc=1;queued[0]=0;r_fullbright.value=1;
    hand_table_ok=0;
    {int before=captures;torch_command();assert(captures==before && !queued[0] && r_fullbright.value==1);}
    hand_table_ok=1;missing_return=1;
    {int before=captures;torch_command();assert(captures==before && !queued[0] && r_fullbright.value==1);}
    missing_return=0;torch_command();assert(!strcmp(queued,"map torchtest\n") && r_fullbright.value==0);
    /* A pending test session must not inject fields into another loading map. */
    sv.active=false;strcpy(sv.name,"balmora");memset(timings,0,sizeof(timings));
    {int before=opens;AW_GalleryEntities();assert(opens==before && !allocations && !model_loads);}
    assert(timings[0]._float==0 && timings[1]._float==0 && timings[2]._float==0 && timings[3]._float==0);
    strcpy(sv.name,"torchtest");assert(!AW_TorchTestActive() && !AW_GalleryActive());
    memset(timings,0,sizeof(timings));
    {int before=opens;AW_GalleryEntities();assert(opens==before && !allocations && !model_loads);}
    assert(timings[0]._float==0 && timings[3]._float==0);
    sv.active=true;assert(AW_TorchTestActive() && AW_GalleryActive());
    AW_GallerySpawn(&player);assert(player.v.origin[0]==64 && player.v.origin[2]==17 && hands[0]._float==1 && hands[2]._float==0);
    assert(!AW_GalleryKey('v',1,0,0) && !AW_GalleryKey(K_TAB,1,0,0));
    assert(AW_IntroButtons(3)==3 && AW_IntroImpulse(202)==202);
    draw();assert(strstr(drawn,"Torch test") && strstr(drawn,"Empty room"));
    {int before=opens;draw();draw();assert(opens==before);}
    AW_GalleryKey(K_F1,1,0,0);draw();assert(strstr(drawn,"dbg torchtest") && AW_GalleryModal());
    AW_GalleryKey(K_ESCAPE,1,0,0);assert(!AW_GalleryModal());
    player.v.origin[0]=99;argc=2;args[1]="center";torch_command();assert(player.v.origin[0]==64);
    queued[0]=0;argc=1;combat_command();assert(!queued[0]);
    /* Optional NPC: missing/rejected records keep the room. Only one fitting
     * model is loaded, and no footprint/all-catalogue model batch is requested. */
    argc=3;args[1]="npc";args[2]="clagius";torch_command();assert(!queued[0] && strstr(printed,"catalogue missing"));
    disabled=1;printed[0]=0;torch_command();assert(!queued[0] && !strcmp(printed,no_gallery));disabled=0;
    missing_catalog=0;args[2]="7";torch_command();assert(!queued[0] && strstr(printed,"needs an NPC"));
    argc=4;args[2]="Clagius";args[3]="Clanler";torch_command();assert(!strcmp(queued,"map torchtest\n"));
    actor_model.mins[0]=-20;actor_model.mins[1]=-10;actor_model.mins[2]=-5;
    actor_model.maxs[0]=20;actor_model.maxs[1]=10;actor_model.maxs[2]=35;
    sv.active=false;AW_GalleryEntities();assert(allocations==1 && model_loads==1 && actor.v.solid==SOLID_NOT);
    assert(!AW_TorchTestActive() && !AW_GalleryActive());sv.active=true;
    assert(actor.v.origin[0]==-40 && actor.v.origin[2]==5.25f);draw();assert(strstr(drawn,"Clagius Clanler"));
    actor_model.maxs[0]=200;AW_GalleryEntities();assert(allocations==1);draw();assert(strstr(drawn,"does not fit"));
    actor_model.maxs[0]=20;budget_ok=0;AW_GalleryEntities();assert(allocations==1);budget_ok=1;
    argc=2;args[1]="empty";torch_command();
    {int before=opens;AW_GalleryEntities();assert(opens==before && allocations==1);}
    args[1]="exit";missing_return=1;queued[0]=0;torch_command();assert(!queued[0] && AW_TorchTestActive() && r_fullbright.value==0);
    assert(AW_IntroButtons(3)==3 && AW_IntroImpulse(202)==202);
    missing_return=0;torch_command();assert(!strcmp(queued,"map balmora\n"));
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));
    strcpy(sv.name,"balmora");AW_GallerySpawn(&player);
    assert(!AW_TorchTestActive() && !AW_GalleryActive() && r_fullbright.value==1);
    assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202) && aw_story.stage==AW_STAGE_RACE);
    {usercmd_t move;memset(&move,0,sizeof(move));move.forwardmove=42;AW_IntroMove(&move);assert(!move.forwardmove);}
    strcpy(sv.name,"charplane");assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));
    strcpy(sv.name,"torchtest");assert(!AW_IntroButtons(3) && !AW_IntroImpulse(202));
    assert(player.v.origin[0]==800 && player.v.health==73 && character.level==12 && hands[0]._float==1 && hands[2]._float==1);
    /* NPC Gallery v2.0: the actor the image holds is spawned from its row by the engine's spawn path (no gallery
     * model, no footprint, no baked copy); browse by race/class/cell; G plays the groups, E is the game's own talk. */
    v2cat=1;strcpy(sv.name,"balmora");sv.active=true;argc=1;queued[0]=0;
    command();assert(!strcmp(queued,"map charplane\n"));
    actor_model.mins[0]=-20;actor_model.mins[1]=-10;actor_model.mins[2]=-5;
    actor_model.maxs[0]=20;actor_model.maxs[1]=10;actor_model.maxs[2]=35;
    strcpy(sv.name,"charplane");sv.active=false;
    {int before=allocations,loads=model_loads;AW_GalleryEntities();
     assert(allocations==before+1 && executed==1 && model_loads==loads);}
    assert(strstr(parsed,"\"netname\" \"Fargoth\"") && actor.v.angles[1]==270 && actor.v.origin[0]==0);
    sv.active=true;AW_GallerySpawn(&player);assert(player.v.origin[0]==72 && player.v.angles[0]>0);
    draw();assert(strstr(drawn,"NPC Gallery v2.0") && strstr(drawn,"Wood Elf, Commoner") && strstr(drawn,"Seyda Neen"));
    assert(!AW_GalleryKey('e',1,0,0));                     /* the game's own talk binding */
    queued[0]=0;assert(AW_GalleryKey('g',1,0,0) && !strcmp(queued,"aw_animkit_cmd cycle\n"));
    /* T, the turntable, turns every frame whether the gallery's text is drawn or not (screen.c AW_GalleryFrame): with
     * the HUD hidden (H, Ctrl+Alt+H) or in photo mode the text is not drawn, and the turn stepped only inside the draw
     * until NPCGALLERY-ORBIT-HOTKEY-70 */
    assert(AW_GalleryKey('t',1,0,0));realtime=1;AW_GalleryFrame();realtime=1.5;AW_GalleryFrame();assert(actor.v.angles[1]>270);
    {float before=actor.v.angles[1];realtime=1.75;draw();assert(actor.v.angles[1]==before);   /* the draw turns nothing */
     realtime=2;AW_GalleryFrame();assert(actor.v.angles[1]>before);}
    assert(AW_GalleryKey('t',1,0,0));
    AW_GalleryKey(K_TAB,1,0,0);AW_GalleryKey('W',1,0,0);AW_GalleryKey('O',1,0,0);AW_GalleryKey('O',1,0,0);
    AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"1 matches") && strstr(drawn,"#5 fargoth - Wood Elf"));
    AW_GalleryKey(K_ESCAPE,1,0,0);
    AW_GalleryKey(K_TAB,1,0,0);AW_GalleryKey('C',1,0,0);AW_GalleryKey('O',1,0,0);AW_GalleryKey('A',1,0,0);
    AW_GalleryKey('S',1,0,0);AW_GalleryKey('T',1,0,0);AW_GalleryKey(K_ENTER,1,0,0);draw();assert(strstr(drawn,"1 matches"));
    queued[0]=0;AW_GalleryKey(K_ENTER,1,0,0);assert(!strcmp(queued,"map charplane\n"));
    AW_GalleryEntities();assert(executed==2 && strstr(parsed,"c_mudcrab"));
    draw();assert(strstr(drawn,"Mudcrab") && strstr(drawn,"Creature"));
    {char id[96],name[96],model[64];int total=0;
     assert(AW_GalleryFind("fargoth",0,id,name,model,&total) && total==2 && !strcmp(model,"progs/a_000000000001.mdl"));
     draw();assert(strstr(drawn,"Mudcrab"));}            /* the arena's lookup leaves the shown actor as it was */
    /* MESH-SEAM-METHOD-62, the A/B gallery of the reduction methods: method 1 is the image's own model; N (a key 1 to 9
     * or dbg npcgallery method N) loads the map again and the actor wears methods/N/<its model> when the image has it,
     * with its layout and tags read again; the panel and the console name the method drawn and its counts. A method
     * the image has no model of shows method 1 and says so; the method is kept from model to model until the gallery
     * is left. */
    draw();assert(strstr(drawn,"Method 1: 1 tris, 3 verts (1-9)"));
    model_named=1;queued[0]=0;argc=3;args[1]="method";args[2]="5";command();
    assert(!strcmp(queued,"map charplane\n") && strstr(printed,"Gallery method 5 chosen"));
    sv.active=false;AW_GalleryEntities();sv.active=true;
    assert(method_loads==1 && anim_preps==1 && item_preps==1 && sv.models[(int)actor.v.modelindex]==&method_model);
    assert(!strcmp(pr_strings+actor.v.model,"methods/5/progs/c_mudcrab.mdl"));
    assert(strstr(printed,"Gallery method 5: methods/5/progs/c_mudcrab.mdl, 2 triangles, 6 vertices"));
    draw();assert(strstr(drawn,"Method 5: 2 tris, 6 verts (1-9)") && strstr(drawn,"Mudcrab"));
    argc=2;printed[0]=0;command();assert(strstr(printed,"Gallery method 5 (shown: 5)"));
    /* a method this image has no model of: the image's own model, said on the panel */
    queued[0]=0;assert(AW_GalleryKey('6',1,0,0) && AW_GalleryKey('6',0,0,0) && !strcmp(queued,"map charplane\n"));
    sv.active=false;AW_GalleryEntities();sv.active=true;
    assert(method_loads==1 && anim_preps==1 && !strcmp(pr_strings+actor.v.model,"progs/c_mudcrab.mdl"));
    assert(strstr(printed,"Gallery method 1: progs/c_mudcrab.mdl, 1 triangles, 3 vertices"));
    draw();assert(strstr(drawn,"Method 6: not baked; method 1 shown.") && strstr(drawn,"Method 1: 1 tris"));
    /* out of range or not a number: refused, the method kept */
    argc=3;args[2]="12";queued[0]=0;command();assert(!queued[0] && strstr(printed,"1 to 9"));
    args[2]="5x";command();assert(!queued[0] && strstr(printed,"1 to 9"));
    argc=2;command();assert(strstr(printed,"Gallery method 6 (shown: 1)"));
    /* Shift+digit and Ctrl+digit are not the method keys */
    queued[0]=0;assert(!AW_GalleryKey('5',1,1,0) && !queued[0]);
    argc=3;args[2]="1";command();sv.active=false;AW_GalleryEntities();sv.active=true;
    assert(strstr(printed,"Gallery method 1: progs/c_mudcrab.mdl"));
    draw();assert(!strstr(drawn,"not baked") && strstr(drawn,"Method 1: 1 tris"));
    /* where the test build's own method-1 bake differs from the image's model, method 1 wears that copy */
    method1_copy=1;printed[0]=0;command();sv.active=false;AW_GalleryEntities();sv.active=true;
    assert(method_loads==2 && !strcmp(pr_strings+actor.v.model,"methods/1/progs/c_mudcrab.mdl"));
    assert(strstr(printed,"Gallery method 1: methods/1/progs/c_mudcrab.mdl, 2 triangles, 6 vertices"));
    draw();assert(!strstr(drawn,"not baked") && strstr(drawn,"Method 1: 2 tris, 6 verts (1-9)"));
    method1_copy=0;model_named=0;argc=1;
    /* NPCGALLERY-ORBIT-HOTKEY-70: the 360 turn of the creature on show. R starts dbg cam orbit's camera round it (no
     * second orbit, no photo flag: H is the HUD's key) at the orbit's default speed; the console line names its game
     * name and its id. The panel and the F1 help name the keys. */
    draw();assert(strstr(drawn,"R 360 turn  -/+ speed  H HUD"));
    AW_GalleryKey(K_F1,1,0,0);draw();
    assert(strstr(drawn,"R: 360 turn round the model on/off") && strstr(drawn,"- / +: turn slower / faster"));
    assert(strstr(drawn,"H: hide / show the HUD and the text") && strstr(drawn,"F1 / Esc: close this help"));
    assert(AW_GalleryKey('r',1,0,0) && !orbit_starts);   /* the help box takes the keys while it is open */
    AW_GalleryKey(K_F1,1,0,0);
    printed[0]=0;assert(AW_GalleryKey('r',1,0,0) && AW_GalleryKey('r',0,0,0));
    assert(orbit_starts==1 && orbit_number==5 && orbit_photo==0 && orbit_rate==36 && cam_move==AW_VIEW_CAM_ORBIT);
    assert(strstr(printed,"Gallery turn: Mudcrab (mudcrab), #9"));
    /* - and + (= and Shift+= alike, the keypad's too): the orbit's own step, on the running turn */
    assert(AW_GalleryKey('=',1,0,0) && orbit_rate==42 && AW_GalleryKey('+',1,1,0) && orbit_rate==48);
    assert(AW_GalleryKey('-',1,0,0) && AW_GalleryKey('-',1,0,0) && AW_GalleryKey('_',1,1,0) && orbit_rate==30);
    /* while it turns the wheel is the orbit's (closer or further), not the next model */
    queued[0]=0;assert(!AW_GalleryKey(K_MWHEELDOWN,1,0,0) && !AW_GalleryKey(K_MWHEELDOWN,0,0,0) && !queued[0]);
    /* H: the HUD and the gallery's text hidden (the Ctrl+Alt+H switch); the turn goes on. Ctrl+H and Ctrl+R are not
     * the gallery's keys */
    assert(AW_GalleryKey('H',1,1,0) && AW_GalleryKey('H',0,1,0) && aw_hud_hidden && hud_toggles==1 && cam_move==AW_VIEW_CAM_ORBIT);
    assert(!AW_GalleryKey('h',1,0,1) && !AW_GalleryKey('r',1,0,1) && aw_hud_hidden && hud_toggles==1 && cam_move);
    /* R again ends it; not turning, - and + set the speed the next turn starts with */
    assert(AW_GalleryKey('r',1,0,0) && orbit_ends==1 && !cam_move);
    printed[0]=0;assert(AW_GalleryKey('=',1,0,0) && strstr(printed,"36 degrees a second") && orbit_rate==30);
    assert(AW_GalleryKey('r',1,0,0) && orbit_starts==2 && orbit_rate==36);
    /* the previous model while it turns: the turn ends before the map goes (the orbit puts the player back first), the
     * HUD stays hidden for the next one */
    queued[0]=0;AW_GalleryKey('P',1,1,0);
    assert(!strcmp(queued,"map charplane\n") && orbit_ends==2 && !cam_move && aw_hud_hidden && strstr(printed,"Gallery turn stopped"));
    printed[0]=0;assert(AW_GalleryKey('=',1,0,0) && strstr(printed,"42 degrees a second"));
    queued[0]=0;AW_GalleryKey('x',1,0,1);assert(!strcmp(queued,"map balmora\n"));
    /* out of the gallery: the HUD its H hid shows again, the speed is the orbit's default again */
    strcpy(sv.name,"balmora");AW_GallerySpawn(&player);assert(!AW_GalleryActive() && !aw_hud_hidden && hud_toggles==2);
    /* the baked gallery's model (AWG1) too: the equipped model, not its footprint, is the one the turn circles; leaving
     * while it turns ends the turn before the return map */
    v2cat=0;argc=2;args[1]="3";queued[0]=0;command();assert(!strcmp(queued,"map charplane\n"));
    strcpy(sv.name,"charplane");sv.active=false;AW_GalleryEntities();sv.active=true;AW_GallerySpawn(&player);
    draw();assert(strstr(drawn,"Clagius Clanler") && strstr(drawn,"R 360 turn  -/+ speed  H HUD"));
    AW_GalleryKey(K_F1,1,0,0);draw();
    assert(strstr(drawn,"R: 360 turn round the model on/off") && strstr(drawn,"F1 / Esc: close this help"));
    AW_GalleryKey(K_F1,1,0,0);
    printed[0]=0;assert(AW_GalleryKey('r',1,0,0) && orbit_starts==3 && orbit_rate==36);
    assert(strstr(printed,"Gallery turn: Clagius Clanler (clagius clanler), #3"));
    assert(AW_GalleryKey('h',1,0,0) && aw_hud_hidden);
    queued[0]=0;AW_GalleryKey('x',1,0,1);assert(!strcmp(queued,"map balmora\n") && orbit_ends==3 && !cam_move);
    strcpy(sv.name,"balmora");AW_GallerySpawn(&player);assert(!AW_GalleryActive() && !aw_hud_hidden);
    /* a HUD hidden outside the gallery (Ctrl+Alt+H) is not the gallery's to show again */
    aw_hud_hidden=1;AW_GallerySpawn(&player);assert(aw_hud_hidden);aw_hud_hidden=0;
    /* out of the gallery R and H are the game's again (R readies magic: keys.c AW_ControlsMigrate) */
    argc=1;assert(!AW_GalleryKey('r',1,0,0) && !AW_GalleryKey('h',1,0,0) && orbit_starts==3 && hud_toggles==4);
    /* NPC-FACE-GALLERY-RANKED-73, the views for stills: dbg npcgallery view body|face|left|right|off [FOV]. The actor
     * held still on its idle frame, turned as it spawned; a still camera framing the part measured on the model as it
     * is drawn (a person: its head bone's own vertices, never the box or a share of it; a model without a head bone: its
     * top quarter, said so); the record line once the camera has drawn; kept from model to model; off gives the
     * gallery's camera and the fov back. */
    {
        float ox,oy,oz,head[6],whole[6],top[6];int ends,stops;
        assert(resets_registered==1 && !aw_gallery_view_light);
        view_model(1);cls.signon=SIGNONS;model_named=1;v2cat=1;
        /* a view asked for outside the gallery is kept for the next model shown */
        argc=3;args[1]="view";args[2]="face";printed[0]=0;command();
        assert(strstr(printed,"Gallery view face set (fov 20.0)") && !fov_sets && scr_fov.value==90 && !holds);
        args[2]="sideways";printed[0]=0;command();assert(strstr(printed,"Usage: dbg npcgallery view"));
        args[2]="face";argc=4;args[3]="5";printed[0]=0;command();assert(strstr(printed,"Usage: dbg npcgallery view"));
        argc=2;args[1]="fargoth";queued[0]=0;strcpy(sv.name,"balmora");command();assert(!strcmp(queued,"map charplane\n"));
        strcpy(actor_model.name,"progs/a_000000000001.mdl");strcpy(lod_model.name,"progs/l0/a_000000000001.mdl");
        strcpy(sv.name,"charplane");sv.active=false;AW_GalleryEntities();sv.active=true;AW_GallerySpawn(&player);
        assert(holds==1 && actor.v.frame==40 && actor.v.angles[1]==270 && scr_fov.value==20 && fov_sets==1);
        assert(aw_gallery_view_light && aw_gallery_view_light() && !fixed_starts && cam_move==AW_VIEW_CAM_NONE);
        /* the client not in yet: nothing measured, no camera */
        cls.signon=0;printed[0]=0;view_frames(3);assert(!bone_calls && !fixed_starts && !printed[0]);cls.signon=SIGNONS;
        /* the first frame with the held pose drawn: measured once, the camera placed; the record waits for its frames */
        view_frames(1);assert(bone_calls==1 && fixed_starts==1 && cam_move==AW_VIEW_CAM_FIXED && !strstr(printed,"Gallery view face: fargoth"));
        view_frames(1);assert(!strstr(printed,"Gallery view face: fargoth"));
        view_frames(1);
        assert(strstr(printed,"Gallery view face: fargoth #5 model=progs/a_000000000001.mdl lod=0 frame=40 pose=idle part=head bone=4 points=7 from=posed"));
        assert(strstr(printed," fov=20.000,") && strstr(printed," vrect=0,0,320,200 vid=320,200 center=159.500,99.500")
               && strstr(printed," aspect=1.000000 uv=1.000") && strstr(printed," light=128,64\n"));
        assert(clears==1 && bone_calls==1 && fixed_starts==1);
        /* the actor's angles as the client draws them: 270 arrives as -90 */
        assert(NEAR(field(" actor_angles=",1),-90) && NEAR(field(" axis_scale=",0),1) && NEAR(field(" mdl_scale=",2),.5f) && NEAR(field(" mdl_origin=",1),-64));
        ox=field(" origin=",0);oy=field(" origin=",1);oz=field(" origin=",2);
        /* the head: bone 4's own vertices (the nape it shares with the neck left out), as drawn 2 up, turned with the
         * actor (its local +Y to world +X): x -3..5, y -6..2, z 58..66 from its origin; the hand above it is not in */
        head[0]=ox-3;head[1]=oy-6;head[2]=oz+58;head[3]=ox+5;head[4]=oy+2;head[5]=oz+66;
        check_view("face",180,head);
        /* drawn again unchanged: no second record */
        printed[0]=0;view_frames(5);assert(!printed[0] && fixed_starts==1 && bone_calls==1);
        /* asked without a view: the record again */
        argc=2;args[1]="view";command();check_view("face",180,head);argc=3;
        /* the renderer swaps in the NPC's near model (aw_npc_lod.c): the view measures and records the model drawn */
        lod_on=1;printed[0]=0;view_frames(1);assert(!printed[0] && bone_calls==1);
        view_frames(3);assert(bone_calls==2 && strstr(printed,"Gallery view face: fargoth #5 model=progs/l0/a_000000000001.mdl lod=1 frame=40"));
        check_view("face",180,head);
        lod_on=0;view_frames(4);assert(bone_calls==3 && strstr(printed,"model=progs/a_000000000001.mdl lod=0 frame=40"));
        /* left and right: the same head from 90 degrees round, on the model's left (+Y) and right (-Y) */
        argc=3;args[2]="left";printed[0]=0;command();assert(strstr(printed,"Gallery view left: framing fargoth (fov 20.0)") && holds==2);
        view_frames(4);check_view("left",270,head);assert(bone_calls==4);
        args[2]="right";command();view_frames(4);check_view("right",90,head);
        /* body: every vertex, the raised hand's top included, at the body's fov */
        args[2]="body";command();assert(scr_fov.value==40);view_frames(4);
        assert(strstr(printed,"Gallery view body: fargoth #5") && strstr(printed,"part=whole bone=4 points=13"));
        whole[0]=ox-5;whole[1]=oy-12;whole[2]=oz;whole[3]=ox+5;whole[4]=oy+10;whole[5]=oz+84;
        check_view("body",180,whole);
        /* a fov of the script's own */
        args[2]="face";argc=4;args[3]="12";command();assert(scr_fov.value==12);view_frames(4);
        assert(strstr(printed," fov=12.000,"));check_view("face",180,head);argc=3;
        /* the view kept from model to model: next, the creature on show (no head bone: its top quarter, said so) */
        view_model(0);ends=orbit_ends;stops=hold_stops;
        argc=2;args[1]="next";queued[0]=0;command();
        assert(!strcmp(queued,"map charplane\n") && orbit_ends==ends+1 && hold_stops==stops+1 && cam_move==AW_VIEW_CAM_NONE);
        strcpy(actor_model.name,"progs/c_mudcrab.mdl");
        sv.active=false;AW_GalleryEntities();sv.active=true;AW_GallerySpawn(&player);
        assert(strstr(parsed,"c_mudcrab") && holds==6 && scr_fov.value==12);
        view_frames(4);
        assert(strstr(printed,"Gallery view face: mudcrab #9 model=progs/c_mudcrab.mdl lod=0 frame=40 pose=idle part=top bone=-1 points=3"));
        /* the top quarter of 0..84 up: the head's top two points and the hand */
        top[0]=ox+0;top[1]=oy-12;top[2]=oz+64;top[3]=ox+1;top[4]=oy-2;top[5]=oz+84;
        check_view("face",180,top);
        /* Esc (aw_view.c orbit_key) or a camera command ends the still camera: the view goes off, the fov back */
        printed[0]=0;cam_move=AW_VIEW_CAM_NONE;view_frames(1);
        assert(strstr(printed,"Gallery view face off: its camera was ended") && scr_fov.value==90 && !aw_gallery_view_light);
        printed[0]=0;view_frames(3);assert(!printed[0] && !cam_move);
        argc=2;args[1]="view";command();assert(strstr(printed,"Gallery view off."));
        /* R turns a view off (its release starts no turn); the browser's, help's and the prompt's keys turn it off first,
         * then open what they open (none of them is drawn over the view's full view) */
        argc=3;args[1]="view";args[2]="face";command();view_frames(4);assert(cam_move==AW_VIEW_CAM_FIXED && scr_fov.value==20);
        printed[0]=0;assert(AW_GalleryKey('r',1,0,0) && AW_GalleryKey('r',0,0,0));
        assert(strstr(printed,"Gallery view off: the gallery's camera and the fov are back") && !cam_move && scr_fov.value==90);
        view_frames(2);assert(!cam_move && !aw_gallery_view_light);
        args[2]="body";command();view_frames(4);assert(cam_move==AW_VIEW_CAM_FIXED);
        printed[0]=0;assert(AW_GalleryKey(K_TAB,1,0,0));
        assert(strstr(printed,"Gallery view off: the gallery's camera") && AW_GalleryModal() && !cam_move && scr_fov.value==90);
        AW_GalleryKey(K_TAB,1,0,0);assert(!AW_GalleryModal());
        /* Shift+B is not a browser key: the view stays */
        args[2]="face";command();view_frames(4);printed[0]=0;assert(AW_GalleryKey('B',1,1,0) && cam_move==AW_VIEW_CAM_FIXED && !printed[0]);
        args[2]="off";command();assert(!cam_move);argc=2;
        /* off, asked: the camera, the hold and the fov given back */
        argc=3;args[2]="right";command();view_frames(4);assert(strstr(printed,"Gallery view right: mudcrab #9"));
        ends=orbit_ends;stops=hold_stops;args[2]="off";command();
        assert(strstr(printed,"Gallery view off: the gallery's camera and the fov are back") && orbit_ends==ends+1 && hold_stops==stops+1);
        assert(!cam_move && scr_fov.value==90 && !aw_gallery_view_light);
        /* a New Game ends a view; so does leaving the gallery */
        args[2]="face";command();assert(scr_fov.value==20 && aw_gallery_view_light);
        view_reset_fn(1);assert(scr_fov.value==90 && !aw_gallery_view_light);
        args[2]="left";command();view_frames(4);assert(cam_move==AW_VIEW_CAM_FIXED && scr_fov.value==20);
        queued[0]=0;AW_GalleryKey('x',1,0,1);assert(!strcmp(queued,"map balmora\n") && !cam_move && scr_fov.value==90);
        strcpy(sv.name,"balmora");AW_GallerySpawn(&player);assert(!AW_GalleryActive());
        argc=2;printed[0]=0;command();assert(strstr(printed,"Gallery view off."));
        assert(holds==12 && hold_stops==stops+3);
        model_named=0;argc=1;actor_model.name[0]=0;
    }
    return 0;
}
