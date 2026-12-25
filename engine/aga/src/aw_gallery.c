/* SPDX-License-Identifier: GPL-2.0-or-later
 * Disk catalogue, one actor per isolated inspection map.
 * Catalogue rows are scanned, not kept resident in the Amiga runtime heap.
 *
 * NPC Gallery v2.0 (NPC-GALLERY-V2, the default since v0.0.54; the maintainer: "so that it basically does NOT bake
 * or render any extra characters that we haven't built already / but uses the existing one's features so that you
 * can look up npc's etc."): gallery/actors.txt (AWG2, tools/gallery_v2.py) lists the actors the image already
 * holds, each with its entity row; the chosen actor is spawned from that row with the engine's own spawn path
 * (ED_ParseEdict and the QuakeC spawn function, as aw_actors.c spawns a joining frame's actors), so the gallery
 * shows the game's own model, skeleton, animation table, carried items and voice. G plays every animation group
 * (dbg animkit cycle), T turns the actor round, E talks as in the game. The baked gallery (gallery/catalog.txt, AWG1,
 * its own model and footprint per record; tools/build_gallery.py) is read when an image has no v2 catalogue
 * (--npc-gallery-method baked: DON'T DELETE ANY METHOD).
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_save.h"
#include "aw_character.h"
#include "aw_region.h"
#include "aw_mappath.h"
#include "aw_tryalloc.h"
#include "aw_hand_models.h"
#include "aw_cycleitems.h"   /* the light test corridor and the item tester (LIGHTTEST-MAP-67, DBG-CYCLEITEMS-67) */
#include "aw_cam.h"          /* dbg cam orbit's speed step and its start on one entity: the 360 turn (R, - and +) */
#include "aw_view.h"         /* the camera move that runs (the turn, a dbg cam pan), its speed and its end */
#include "aw_animkit.h"      /* the actor held in its idle pose for a still (AW_AnimKitHold) */
#include "aw_skel.h"
#include "aw_rigidhead.h"    /* the head bone of a person's table (AW_RigidHeadBone) */
#include "aw_reset.h"        /* the views end with a New Game */
#include "aw_gallery_view.h" /* the views for stills: the part framed, the camera, the projection (NPC-FACE-GALLERY-RANKED-73) */
#include "aw_npc_lod.h"      /* the model the renderer draws an actor with (its near or far model) */
#include "aw_debuguse.h"
typedef struct {
    int number;char kind[8],model[2][24],id[96],name[96];float size[3];
    char race[32],cls[32],cell[64],mdl[64];   /* v2: the race, class, first cell and the game model of the actor */
} gallery_entry_t;
static gallery_entry_t current;
#define GALLERY_ROW 2048    /* a v2 row: tools/gallery_v2.py ROW_LIMIT + 1 */
#define GALLERY_TEXT 1400   /* a v2 row's entity text: tools/gallery_v2.py TEXT_LIMIT */
static char rowbuf[GALLERY_ROW];
static int v2;              /* the catalogue last opened is the v2 one */
static char subject_text[GALLERY_TEXT+1],match_text[GALLERY_TEXT+1];
static edict_t *subject;    /* the v2 actor of the loaded inspection room */
static int turntable;static double turn_last;
/* NPCGALLERY-ORBIT-HOTKEY-70 (the maintainer, 28 November 2026: a 360 turn of the shown being, the HUD off, the turn
 * slower and faster, to see its model and textures from every side): R turns dbg cam orbit's camera round the model on
 * show (SHOWN: the v2 actor or the baked model; aw_cam.c AW_CamOrbitEntity, no second orbit) at TURN_RATE degrees a
 * second, - and + step it as the orbit's own keys do, H hides the HUD and this text (aw_photo.c AW_HudToggle, the
 * Ctrl+Alt+H switch; HUD_HIDDEN_HERE: the gallery hid it, so leaving the gallery shows it again). */
static edict_t *shown;
static float turn_rate=AW_CAM_ORBIT_RATE;
static int hud_hidden_here;
/* MESH-SEAM-METHOD-62 (the A/B gallery of the reduction methods; docs/MODEL_REDUCTION.md section 10): the method
 * number of the v2 actor on show. 1 (the default) is the image's own model; N (2 to 9) is the same actor's model baked
 * with method N, which a test build's --actor-methods writes to methods/N/<the model's path> (tools/actor_methods.py)
 * with its layout and tag files beside it. Keys 1 to 9 in the gallery and dbg npcgallery method N choose it; the
 * inspection map loads again, so one set is loaded at a time. SHOWN_METHOD is the method of the model drawn (1 when
 * the image has no model of method N for this actor), SHOWN_TRIS / SHOWN_VERTS its header's counts. */
#define GALLERY_METHODS 9
static int method=1,shown_method=1,shown_tris,shown_verts,header_tris,header_verts;
static char method_path[MAX_QPATH];
extern void AW_AnimPrep(edict_t *e);extern void AW_ItemsPrep(edict_t *actor);
dfunction_t *ED_FindFunction(char *name);
#define GALLERY_PAGE 8
static int count,selected,body,editing,session,returning,help;
static gallery_entry_t *page;
static int page_indices[GALLERY_PAGE],page_top,page_count,page_total,page_selected,filtering;
static int mouse_x,mouse_y,mouse_visible,scroll_drag;
static char filter[96];
static aw_save_t *back_state;
typedef struct {char sound[96],text[2048];float duration;} gallery_voice_t;
static gallery_voice_t *voice;
static int back_intro,combat,torch_test,torch_actor;
/* LIGHTTEST-MAP-67, DBG-CYCLEITEMS-67: the dark light test corridor (maps/lighttest.bsp, tools/build_lighttest.py):
 * dbg lighttest and dbg cycleitems enter it (aw_cycleitems.c); the item tester leaves it when it ends */
static int light_test;
/* The Vivec Arena minigame (aw_arena.c) uses this session: arena_map is the
 * pit, the gallery floor or the captured scene itself ("here"). */
static int arena;static char arena_map[32];
extern void AW_ArenaInit(void);extern void AW_ArenaEnd(void);extern void AW_ArenaCommand(int argc,char **argv);
static float back_torch,back_fullbright;
extern cvar_t r_fullbright;
static void hand_field(edict_t *p,const char *name,float value){
    eval_t *v=GetEdictFieldValue(p,(char *)name);if(v)v->_float=value;
}
static void combat_pose(edict_t *p,int state){
    hand_field(p,"aw_hand_goal",state==4?0:1);
    hand_field(p,"aw_torch",0);hand_field(p,"aw_attack_latched",0);
    hand_field(p,"aw_hand_state",state);hand_field(p,"aw_hand_started",sv.time);
}
static void combat_center(edict_t *p){
    p->v.origin[0]=p->v.origin[1]=0;p->v.origin[2]=17;
    VectorCopy(p->v.origin,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
    p->v.angles[0]=p->v.angles[2]=0;p->v.angles[1]=180;
    VectorCopy(p->v.angles,p->v.v_angle);VectorCopy(p->v.angles,cl.viewangles);
    p->v.movetype=MOVETYPE_WALK;p->v.fixangle=1;SV_LinkEdict(p,false);
}
static char query[96],notice[96],back_map[32],model_path[2][64];
static vec3_t back_origin,back_angles;
static float back_move,back_health,back_hand_goal;

int AW_TorchTestActive(void){return torch_test && session && sv.active && !strcmp(sv.name,"torchtest");}
int AW_LightTestActive(void){return light_test && session && sv.active && !strcmp(sv.name,"lighttest");}
static int arena_here(void){return arena && session && sv.active && arena_map[0] && !strcmp(sv.name,arena_map);}
/* Only captured, active diagnostic rooms may ignore the source story's input
 * restrictions. Revoke permission as soon as return begins, before map load. */
int AW_DebugTestInputActive(void){
    return session && !returning && sv.active &&
        ((combat && !strcmp(sv.name,"charplane")) ||
         (torch_test && !strcmp(sv.name,"torchtest")) || (light_test && !strcmp(sv.name,"lighttest")) || arena_here());
}
int AW_GalleryActive(void){return sv.active && ((!arena && !strcmp(sv.name,"charplane")) || AW_TorchTestActive() ||
                                                AW_LightTestActive() || arena_here());}
int AW_GalleryModal(void){return AW_GalleryActive() && key_dest==key_game && (page || help || editing);}
static void normalize(const char *in,char *out) {
    int n=0;unsigned char c;
    while((c=(unsigned char)*in++) && n<95){
        if(c>='A' && c<='Z')c+='a'-'A';
        if((c>='a' && c<='z') || (c>='0' && c<='9'))out[n++]=c;
    }
    out[n]=0;
}
static int model_key(const char *s) {
    int i;if(!strcmp(s,"-"))return 1;
    if(strlen(s)!=17 || s[0]!='m')return 0;
    for(i=1;i<17;i++)if(!((s[i]>='0' && s[i]<='9') || (s[i]>='a' && s[i]<='f')))return 0;
    return 1;
}
static int read_entry(char *line,gallery_entry_t *e) {
    char *fields[9],*s=line,*end;int i;long number;
    for(i=0;i<9;i++){
        fields[i]=s;end=strchr(s,i==8?'\n':'\t');
        if(!end)return 0;
        *end=0;s=end+1;
    }
    number=strtol(fields[0],&end,10);
    if(*end || number<1 || number>100000)return 0;
    if(strcmp(fields[1],"NPC_") && strcmp(fields[1],"CREA"))return 0;
    if(!model_key(fields[2]) || !model_key(fields[3]) || strlen(fields[7])>95 || strlen(fields[8])>95)return 0;
    memset(e,0,sizeof(*e));e->number=(int)number;strcpy(e->kind,fields[1]);
    strcpy(e->model[0],fields[2]);strcpy(e->model[1],fields[3]);strcpy(e->id,fields[7]);strcpy(e->name,fields[8]);
    for(i=0;i<3;i++){
        e->size[i]=(float)Q_strtod(fields[4+i],&end);
        if(*end || !(e->size[i]>=0 && e->size[i]<4096))return 0;
    }
    return 1;
}
/* A v2 row: number, kind, id, name, race, class, cell, model, entity text (tools/gallery_v2.py). *text points into
 * LINE. The model is a game path (no "..", absolute or device part); the text is fields only (no braces). */
static int read_entry2(char *line,gallery_entry_t *e,char **text) {
    static const int limit[8]={0,0,95,95,31,31,63,63};
    char *fields[9],*s=line,*end;int i;long number;
    for(i=0;i<9;i++){
        fields[i]=s;end=strchr(s,i==8?'\n':'\t');
        if(!end)return 0;
        *end=0;s=end+1;
    }
    number=strtol(fields[0],&end,10);
    if(*end || number<1 || number>100000)return 0;
    if(strcmp(fields[1],"NPC_") && strcmp(fields[1],"CREA"))return 0;
    for(i=2;i<8;i++)if((int)strlen(fields[i])>limit[i])return 0;
    if(!fields[2][0] || !fields[7][0] || strstr(fields[7],"..") || fields[7][0]=='/' || strchr(fields[7],':') ||
       strchr(fields[7],'\\') || !fields[8][0] || strlen(fields[8])>GALLERY_TEXT || strchr(fields[8],'{') ||
       strchr(fields[8],'}'))return 0;
    memset(e,0,sizeof(*e));e->number=(int)number;strcpy(e->kind,fields[1]);
    strcpy(e->id,fields[2]);strcpy(e->name,fields[3]);strcpy(e->race,fields[4]);strcpy(e->cls,fields[5]);
    strcpy(e->cell,fields[6]);strcpy(e->mdl,fields[7]);strcpy(e->model[0],"v2");strcpy(e->model[1],"v2");
    *text=fields[8];
    return 1;
}
static int read_row(char *line,gallery_entry_t *e,char **text) {
    *text=NULL;return v2?read_entry2(line,e,text):read_entry(line,e);
}
/* The v2 catalogue first, else the baked one; *total its rows. NULL with *bad 0: neither file; *bad 1: invalid. */
static FILE *open_catalogue(int *total,int *bad) {
    FILE *f=NULL;char extra;
    *bad=0;
    if(COM_FOpenFile("gallery/actors.txt",&f)>=0 && f){
        if(fgets(rowbuf,sizeof(rowbuf),f) && Q_sscanf(rowbuf,"AWG2 %d %c",total,&extra)==1 && *total>=1 && *total<=100000){v2=1;return f;}
        fclose(f);f=NULL;
    }
    v2=0;
    if(COM_FOpenFile("gallery/catalog.txt",&f)<0 || !f)return NULL;
    if(!fgets(rowbuf,sizeof(rowbuf),f) || Q_sscanf(rowbuf,"AWG1 %d %c",total,&extra)!=1 || *total<1 || *total>100000){
        fclose(f);*bad=1;return NULL;
    }
    return f;
}
static void read_voice(void) {
    FILE *f=NULL;char line[2304],*path,*duration,*speech,*end;float seconds;
    if(voice){free(voice);voice=NULL;}
    if(!session || combat || torch_test || light_test || COM_FOpenFile("gallery/voices.txt",&f)<0 || !f)return;
    if(!fgets(line,sizeof(line),f) || strcmp(line,"AWGV1\n")){fclose(f);return;}
    while(fgets(line,sizeof(line),f)){
        path=strchr(line,'\t');if(!path)break;*path++=0;
        duration=strchr(path,'\t');if(!duration)break;*duration++=0;
        speech=strchr(duration,'\t');if(!speech)break;*speech++=0;
        end=strchr(speech,'\n');if(!end)break;*end=0;
        if(Q_strcasecmp(line,current.id))continue;
        seconds=(float)Q_strtod(duration,&end);
        if(*end || !(seconds>0 && seconds<=120) || strlen(path)>95 || strlen(speech)>2047 ||
           strstr(path,"..") || path[0]=='/' || strchr(path,':') || strchr(path,'\\'))break;
        voice=(gallery_voice_t *)AW_TryMalloc(sizeof(*voice));
        if(voice){strcpy(voice->sound,path);strcpy(voice->text,speech);voice->duration=seconds;}
        break;
    }
    fclose(f);
}
static void talk(void) {
    FILE *f=NULL;char path[112];
    if(!voice)return;
    sprintf(path,"sound/%s",voice->sound);
    if(COM_FOpenFile(path,&f)<44 || !f){if(f)fclose(f);strcpy(notice,"Greeting audio unavailable.");return;}
    fclose(f);S_LocalSound(voice->sound);AW_UIVoiceSubtitle(current.name,voice->text,voice->duration);
}
/* A --no-npc-gallery image omits the catalogue and the inspection map and
 * carries the builder's marker file instead (tools/build_gallery.py,
 * omit_gallery). The marker is opened only after a gallery entry finds its own
 * files missing, or while dbg help lists commands, so normal play never looks
 * for it. */
#define NO_GALLERY_TEXT "This build was made without the NPC gallery (quick playtest build).\n" \
    "To include it, build without --no-npc-gallery.\n"
static int omitted;
int AW_GalleryOmitted(void) {
    FILE *f=NULL;
    if(COM_FOpenFile("npc-gallery-disabled.txt",&f)<0 || !f)return 0;
    fclose(f);return 1;
}
static void print_notice(void){if(omitted)Con_Printf(NO_GALLERY_TEXT);else Con_Printf("%s\n",notice);}
/* Prefer an exact source ID. Repeated display names select the first stable ID
 * and explicitly report how many variants share that name. */
static void keep_text(const char *text){if(text)strcpy(match_text,text);else match_text[0]=0;}
static int select_entry(int index,const char *search) {
    FILE *f=NULL;char needle[96],id[96],name[96],*text;int total,i,matches=0,match_index=0,exact=0,bad;
    gallery_entry_t e,match;long number=0;char *end;
    omitted=0;
    if(!(f=open_catalogue(&total,&bad))){
        if(bad)strcpy(notice,"Invalid gallery catalogue or lookup.");
        else if((omitted=AW_GalleryOmitted()))strcpy(notice,"NPC gallery not included in this build.");
        else strcpy(notice,"Gallery catalogue missing; rebuild the image.");
        return 0;
    }
    if(search){normalize(search,needle);if(!needle[0])goto bad;number=strtol(search,&end,10);if(*end)number=0;}
    index=(index%total+total)%total;
    for(i=0;i<total;i++){
        if(!fgets(rowbuf,sizeof(rowbuf),f) || !read_row(rowbuf,&e,&text))goto bad;
        if(!search){if(i==index){match=e;match_index=i;matches=1;keep_text(text);}}
        else{
            normalize(e.id,id);normalize(e.name,name);
            if((number && number==e.number) || (!number && !strcmp(id,needle))){match=e;match_index=i;exact=1;keep_text(text);}
            else if(!number && !strcmp(name,needle)){
                matches++;if(!exact && (matches==1 || e.number<match.number)){match=e;match_index=i;keep_text(text);}
            }
        }
    }
    fclose(f);
    if(search && !exact && !matches){strcpy(notice,"No matching source ID, name or number.");return 0;}
    current=match;selected=match_index;count=total;notice[0]=0;strcpy(subject_text,match_text);
    if(search && !exact && matches>1)sprintf(notice,"%ld matches; first ID shown. Use source ID for variant.",(long)matches);
    return 1;
bad:
    fclose(f);strcpy(notice,"Invalid gallery catalogue or lookup.");return 0;
}
/* Only this small page is allocated while the browser is open. Drawing,
 * ordinary play and typing do not scan the catalogue. Enter applies a filter;
 * paging reads one bounded row at a time from disk. All keywords must match. */
static int keyword_match(const gallery_entry_t *e,const char *search) {
    char id[96],name[96],term[96],token[96],number[16],race[32],klass[32],cell[64];int n;
    normalize(e->id,id);normalize(e->name,name);sprintf(number,"%ld",(long)e->number);
    normalize(e->race,race);normalize(e->cls,klass);normalize(e->cell,cell);   /* v2: browse by race, class or cell */
    while(*search){
        while(*search==' ')search++;
        if(!*search)break;
        n=0;while(*search && *search!=' '){if(n<95)token[n++]=*search;search++;}token[n]=0;
        normalize(token,term);
        if(!term[0] || (!strstr(id,term) && !strstr(name,term) && strcmp(number,term) && !strstr(race,term) &&
                        !strstr(klass,term) && !strstr(cell,term)))return 0;
    }
    return 1;
}
static void close_browser(void){if(page){free(page);page=NULL;}filtering=scroll_drag=mouse_visible=0;}
static int read_page(int top) {
    FILE *f=NULL;char *text;gallery_entry_t e;int total,i,n=0,invalid;
    page_count=page_total=0;
    if(!page || !(f=open_catalogue(&total,&invalid)))goto bad;
    for(i=0;i<total;i++){
        if(!fgets(rowbuf,sizeof(rowbuf),f) || !read_row(rowbuf,&e,&text))goto bad;
        if(!keyword_match(&e,filter))continue;
        if(n>=top && page_count<GALLERY_PAGE){page[page_count]=e;page_indices[page_count++]=i;}n++;
    }
    fclose(f);page_total=n;page_top=top;page_selected=0;notice[0]=0;return 1;
bad:
    if(f)fclose(f);
    page_count=page_total=0;strcpy(notice,"Gallery browser: catalogue unavailable or invalid.");return 0;
}
static void open_browser(void) {
    if(!page)page=(gallery_entry_t *)AW_TryMalloc(sizeof(*page)*GALLERY_PAGE);
    if(!page){strcpy(notice,"Not enough memory for the gallery browser.");return;}
    help=editing=0;filter[0]=0;filtering=1;read_page(0);IN_AWClearButtons();
    mouse_x=vid.width/2;mouse_y=vid.height/2;mouse_visible=1;scroll_drag=0;
}
static int page_rows(void){int n=(vid.height-76)/(2*AW_ConsoleCharHeight()+2);if(n<1)n=1;if(n>GALLERY_PAGE)n=GALLERY_PAGE;return n;}
static int mouse_row(void) {
    int h=AW_ConsoleCharHeight(),top=22+3*h,row;
    if(mouse_x<6 || mouse_x>=(int)vid.width-22 || mouse_y<top)return -1;
    row=(mouse_y-top)/(2*h+2);
    return row<page_count && row<page_rows()?row:-1;
}
static void scroll_mouse(void) {
    int h=AW_ConsoleCharHeight(),top=22+3*h,height=page_rows()*(2*h+2),y=mouse_y,n;
    if(y<top)y=top;
    if(y>=top+height)y=top+height-1;
    n=AW_UIScrollHit(vid.width-14,y,vid.width-18,top,height,page_total,page_rows(),page_top);
    if(n>=0 && n!=page_top)read_page(n);
}
void AW_GalleryMouse(int dx,int dy) {
    int row;
    if(!AW_GalleryModal() || !page || (!dx && !dy))return;
    mouse_visible=1;mouse_x+=dx;mouse_y+=dy;
    if(mouse_x<0)mouse_x=0;
    if(mouse_x>=(int)vid.width)mouse_x=(int)vid.width-1;
    if(mouse_y<0)mouse_y=0;
    if(mouse_y>=(int)vid.height)mouse_y=(int)vid.height-1;
    if(scroll_drag){scroll_mouse();return;}
    row=mouse_row();if(row>=0){page_selected=row;filtering=0;}
}
/* ---- the 360 turn and the HUD key (NPCGALLERY-ORBIT-HOTKEY-70; docs/CHARACTER_MODEL_GALLERY.md "Looking at a model
 * from every side") ---- */
/* Another map loads (the next model, the body, the return): a turn running ends first, so the orbit puts the player
 * back before the map goes (aw_view.c AW_ViewOrbitEnd); SAY: the line that says so. */
static void turn_end(int say) {
    int kind=AW_ViewCameraMove();
    if(kind==AW_VIEW_CAM_NONE)return;
    AW_ViewOrbitEnd(0);
    if(say && kind!=AW_VIEW_CAM_FIXED)Con_Printf("Gallery turn stopped while the model loads (R turns it again).\n");
}
/* R: a camera move running (the turn, a dbg cam pan or track) ends; else the turn starts round the model on show. */
static void turn_toggle(void) {
    if(AW_ViewCameraMove()!=AW_VIEW_CAM_NONE){AW_ViewOrbitEnd(1);return;}
    if(!shown || shown->free || !sv.active){Con_Printf("Gallery turn: no model on show.\n");return;}
    if(AW_CamOrbitEntity(NUM_FOR_EDICT(shown),0,turn_rate))
        Con_Printf("Gallery turn: %s (%s), #%ld; R stops it, - / + slower / faster, H hides the HUD.\n",
                   current.name,current.id,(long)current.number);
}
/* - and +: the orbit's own step; the speed is kept for the next turn while the gallery is open. */
static void turn_speed(int faster) {
    turn_rate=AW_CamOrbitStep(turn_rate,faster);
    if(AW_ViewCameraMove()==AW_VIEW_CAM_ORBIT)AW_ViewOrbitSpeed(turn_rate);
    else Con_Printf("Gallery turn speed: %ld degrees a second (R turns the model).\n",(long)turn_rate);
}
static void hud_toggle(void){AW_HudToggle();hud_hidden_here=aw_hud_hidden;}
static void reload(void);
/* MESH-SEAM-METHOD-62: keys 1 to 9 and dbg npcgallery method N; the model on show loads again with method N. */
static void choose_method(int n) {
    if(n<1 || n>GALLERY_METHODS){Con_Printf("Gallery method: 1 to %ld (1: the image's own models).\n",(long)GALLERY_METHODS);return;}
    method=n;notice[0]=0;
    Con_Printf("Gallery method %ld chosen.\n",(long)method);
    if(AW_GalleryActive() && session && !returning && !arena && !combat && !torch_test && !light_test)reload();
}
/* Out of the gallery (the return, a new game, any other map): the speed back to the orbit's default, the HUD shown
 * again when the gallery's H hid it. */
static void turn_reset(void) {
    shown=NULL;turn_rate=AW_CAM_ORBIT_RATE;method=shown_method=1;
    if(hud_hidden_here && aw_hud_hidden)AW_HudToggle();
    hud_hidden_here=0;
}
/* ---- the views for stills (NPC-FACE-GALLERY-RANKED-73; docs/CHARACTER_MODEL_GALLERY.md "Views for stills") ----
 * dbg npcgallery view body|face|left|right|off [FOV]: a still camera on the model on show, for automated stills. Body:
 * the whole model from its front; face: its head from the front; left and right: its head from its left and its right
 * side (90 degrees round); off: the gallery's own camera again. The view is kept from model to model (next, previous, a
 * name, a method) until off or the gallery is left. In a view the actor stands still on the first frame of its idle group
 * (aw_animkit.c AW_AnimKitHold), turned as it spawned; the HUD, the gallery's text and the crosshair are off (the camera
 * owner's full view); every model in the room has the same light (aw_gallery_view.h AW_GVIEW_AMBIENT); the fov is the
 * view's (VIEW_FOV_HEAD, VIEW_FOV_BODY or FOV), and what it was comes back at off. The part framed is measured on the
 * model as the renderer draws it (aw_gallery_view.c, r_alias.c R_AliasEntityBones): a person's head bone's own vertices
 * (aw_rigidhead.h AW_RigidHeadBone), the top quarter of a model without one (the record says so), every vertex for the
 * body view. Once the view's camera has drawn VIEW_SETTLE frames unchanged, one console line, the view's record
 * (view_record), holds what turns a pixel of the still into a ray in the world and a point on the model.
 * Cost: nothing while no view is set (one test a frame, one a spawn; the light hook is NULL). A view measures its model
 * once with the bone matrices in a 3 KB block taken and given back at once, and keeps a few numbers. */
static const char *const view_names[AW_GVIEW_COUNT]={"off","body","face","left","right"};
enum {VIEW_IDLE,VIEW_WANT,VIEW_SHOWN,VIEW_FAILED};
#define VIEW_SETTLE 2            /* frames drawn unchanged at the view's camera before the record */
#define VIEW_WAIT 15.0           /* seconds the model on show has, once the client is in, to show its held pose */
#define VIEW_FOV_HEAD 20
#define VIEW_FOV_BODY 40
#define VIEW_USAGE "Usage: dbg npcgallery view body|face|left|right|off [fov 10..170]\n"
#define VIEW_REFRAMES 4          /* the drawn model changed under a shown view: framed again at most this often */
static int view,view_step,view_frame,view_idle,view_held,view_drawn,view_part,view_head,view_points,view_skel,view_fov_set;
static int view_lod,view_reframes,view_ambient,view_shade;
static float view_fov,view_fov_back,view_box[6];
static double view_since;
static model_t *view_model;     /* the model measured: the one the renderer draws the actor with */
static aw_gview_actor_t view_actor;
static aw_gview_camera_t view_cam;
extern cvar_t scr_fov;
extern int con_notify_quiet,con_asked_reply;
extern float pixelAspect,xcenter,ycenter,xscale,yscale,verticalFieldOfView;
/* a view's line: printed with the console stream off too (a reply a script waits for), never over the view */
static void view_say(const char *text){con_asked_reply++;con_notify_quiet=1;Con_Printf("%s",text);con_notify_quiet=0;con_asked_reply--;}
static int view_light(void){return view_step!=VIEW_IDLE && AW_GalleryActive();}
/* the camera, the hold and the light given back; the view stays set (the next model takes it up) */
static void view_pause(void){
    if(AW_ViewCameraMove()==AW_VIEW_CAM_FIXED)AW_ViewOrbitEnd(0);
    if(view_held){AW_AnimKitStop();view_held=0;}
    view_step=VIEW_IDLE;view_points=0;aw_gallery_view_light=NULL;
}
/* off: the gallery's camera and the fov the view found */
static void view_reset(void){
    view_pause();view=0;
    if(view_fov_set){Cvar_SetValue("fov",view_fov_back);view_fov_set=0;}
}
static void view_new_game(int new_game){(void)new_game;view_reset();}
static void view_off(void){
    view_say(view?"Gallery view off: the gallery's camera and the fov are back.\n":"Gallery view off.\n");
    view_reset();
}
/* the longest failure line: the longest view name, a record id as long as current.id holds, the widest number and a
 * reason as long as the gallery's notice (the longest WHY; the others are short literals) */
#define VIEW_FAIL_LINE (sizeof("Gallery view right:  #-9223372036854775808 not shown: .\n")+sizeof(current.id)+sizeof(notice))
static void view_fail(const char *why){
    char line[VIEW_FAIL_LINE];
    snprintf(line,sizeof(line),"Gallery view %s: %s #%ld not shown: %s.\n",view_names[view],current.id,(long)current.number,why);
    view_pause();view_step=VIEW_FAILED;
    view_say(line);
}
/* The model on show taken up by the view: a turn or a camera shot ended, the actor held still and turned as it spawned,
 * the view's fov and light; the camera follows in view_frame_step once the client draws the held pose. */
static void view_begin(void){
    int idle=0;
    if(!view || !shown || shown->free)return;
    if(AW_ViewCameraMove()!=AW_VIEW_CAM_NONE && AW_ViewCameraMove()!=AW_VIEW_CAM_FIXED)AW_ViewOrbitEnd(0);
    turntable=0;view_held=0;
    if(shown==subject){
        shown->v.angles[0]=shown->v.angles[2]=0;shown->v.angles[1]=270;SV_LinkEdict(shown,false);
        view_frame=AW_AnimKitHold(shown,&idle);view_held=view_frame>=0;
    }
    if(!view_held){view_frame=(int)shown->v.frame;idle=0;}
    view_idle=idle;
    if(!view_fov_set){view_fov_back=scr_fov.value;view_fov_set=1;}
    if(scr_fov.value!=view_fov)Cvar_SetValue("fov",view_fov);
    view_step=VIEW_WANT;view_since=realtime;view_drawn=view_points=view_reframes=0;view_model=NULL;
    aw_gallery_view_light=view_light;
}
/* The client's entity CE as the renderer draws it (r_main.c R_DrawEntitiesOnList): its near or far NPC model, or a
 * turned NPC's werewolf body at its race's size, for the draw only (aw_npc_lod.c AW_NpcLodModel); view_drawn_end puts
 * the entity's own model and scale back. Shared with dbg facetrack (aw_facetrack.c, DBG-FACETRACK-73). */
typedef aw_gview_own_t view_own_t;
model_t *AW_GalleryDrawnBegin(entity_t *ce,aw_gview_own_t *own){
    own->model=ce->model;own->effects=ce->effects;own->scale=ce->aw_sprite_scale;own->zscale=ce->aw_alias_zscale;
    return ce->model=AW_NpcLodModel(ce);
}
void AW_GalleryDrawnEnd(entity_t *ce,const aw_gview_own_t *own){
    ce->model=own->model;ce->effects=own->effects;ce->aw_sprite_scale=own->scale;ce->aw_alias_zscale=own->zscale;
}
#define view_drawn_begin AW_GalleryDrawnBegin
#define view_drawn_end AW_GalleryDrawnEnd
/* The client's entity CE as the renderer draws it (its drawn model in place: view_drawn_begin), read for a measure, the
 * views' and dbg facetrack's (DBG-FACETRACK-73): A the actor's turn and scale (as R_AliasSetUpTransform); a skeletal
 * model whose drawn pose could be read into BONES (the caller's block of AW_SKEL_MAX_BONES; NULL: none asked): *BLOCK
 * its stored vertices, *HEAD its head bone (-1: none, a creature's own skeleton), 1; else its frame of byte vertices
 * *FRAME (NULL when the drawn frame is a group), 0. *NUMVERTS the model's vertices. */
int AW_GalleryDrawnPose(const entity_t *ce,aw_gview_actor_t *a,float (*bones)[3][4],aw_skel_block_t *block,int *head,
                        const unsigned char **frame,int *numverts){
    aliashdr_t *hdr=(aliashdr_t *)Mod_Extradata(ce->model);mdl_t *m=(mdl_t *)((byte *)hdr+hdr->model);int k;
    memset(a,0,sizeof(*a));
    VectorCopy(ce->origin,a->origin);VectorCopy(ce->angles,a->angles);
    for(k=0;k<3;k++){a->axis_scale[k]=R_AliasAxisScale(ce,k);a->scale[k]=m->scale[k];a->scale_origin[k]=m->scale_origin[k];}
    AW_GViewActorReady(a);
    *head=-1;*frame=NULL;*numverts=m->numverts;
    if(bones && hdr->aw_skel && hdr->aw_skel_table &&
       AW_SkelBlockHead((byte *)hdr+hdr->aw_skel,AW_SKEL_BLOCK_HEAD+(long)m->numverts*AW_SKEL_VERT_BYTES,m->numverts,block) &&
       R_AliasEntityBones(ce,bones)){
        const aw_skel_table_t *t=(const aw_skel_table_t *)hdr->aw_skel_table;
        *head=AW_RigidHeadBone(t->parent,t->bones);
        return 1;
    }
    if(ce->frame>=0 && ce->frame<m->numframes && hdr->frames[ce->frame].type==ALIAS_SINGLE)
        *frame=(const unsigned char *)hdr+hdr->frames[ce->frame].frame;
    return 0;
}
/* The box of the part the view frames, measured once on the client's entity CE as the renderer draws it (CE carries the
 * drawn model and scale, view_drawn_begin; OWN its own model): posed by the bones of its drawn frame (a skeletal model)
 * or from the frame's stored vertices; 0 (and the fail line) without one. */
static int view_measure(const entity_t *ce,const model_t *own){
    aw_skel_block_t block;float (*bones)[3][4];const unsigned char *frame;
    int numverts,part=view==AW_GVIEW_BODY?AW_GVIEW_PART_ALL:AW_GVIEW_PART_HEAD;
    view_model=ce->model;view_lod=ce->model!=own;
    /* the light every model of the room has in a view (r_main.c): the baked gallery's own models keep their room clamp */
    view_ambient=strncmp(ce->model->name,"gallery/",8)?AW_GVIEW_AMBIENT:200;
    view_shade=strncmp(ce->model->name,"gallery/",8)?AW_GVIEW_SHADE:0;
    view_head=-1;view_skel=0;view_points=0;
    if(!(bones=(float (*)[3][4])AW_TryMalloc(sizeof(float)*12*AW_SKEL_MAX_BONES))){view_fail("no memory for its bones");return 0;}
    view_skel=AW_GalleryDrawnPose(ce,&view_actor,bones,&block,&view_head,&frame,&numverts);
    if(view_skel){
        if(part==AW_GVIEW_PART_HEAD && view_head<0)part=AW_GVIEW_PART_TOP;
        view_points=AW_GViewSkelBox(block.data,numverts,block.rest_scale,(const float (*)[3][4])bones,block.pose_origin,
                                    block.pose_step,view_head,part,&view_actor,view_box);
    }
    free(bones);
    if(!view_skel){
        if(part==AW_GVIEW_PART_HEAD)part=AW_GVIEW_PART_TOP;
        if(!frame){view_fail("its frame is a group, not framed");return 0;}
        view_points=AW_GViewFrameBox(frame,numverts,part,&view_actor,view_box);
    }
    view_part=part;
    if(view_points<=0){view_fail("no vertices of the part to frame");return 0;}
    return 1;
}
/* The view's record: one line, everything that turns a pixel of the still into a ray and a point on the model. */
static void view_record(void){
    char line[1200];
    const char *part=view_part==AW_GVIEW_PART_HEAD?"head":view_part==AW_GVIEW_PART_TOP?"top":"whole";
    const vrect_t *r=&r_refdef.vrect;const aw_gview_actor_t *a=&view_actor;const float *b=view_box;
    snprintf(line,sizeof(line),"Gallery view %s: %s #%ld model=%s lod=%ld frame=%ld pose=%s part=%s bone=%ld points=%ld from=%s "
             "aim=%.3f,%.3f,%.3f cam=%.3f,%.3f,%.3f angles=%.3f,%.3f,%.3f dist=%.3f fov=%.3f,%.3f "
             "hfov=%.6f vfov=%.6f vrect=%ld,%ld,%ld,%ld vid=%ld,%ld center=%.3f,%.3f scale=%.4f,%.4f aspect=%.6f "
             "uv=%.3f origin=%.3f,%.3f,%.3f actor_angles=%.3f,%.3f,%.3f axis_scale=%.5f,%.5f,%.5f "
             "mdl_scale=%.6f,%.6f,%.6f mdl_origin=%.4f,%.4f,%.4f box=%.3f,%.3f,%.3f,%.3f,%.3f,%.3f light=%ld,%ld\n",
             view_names[view],current.id,(long)current.number,view_model?view_model->name:"?",(long)view_lod,
             (long)view_frame,view_idle?"idle":"as-spawned",part,(long)view_head,(long)view_points,view_skel?"posed":"frame",
             view_cam.aim[0],view_cam.aim[1],view_cam.aim[2],view_cam.origin[0],view_cam.origin[1],view_cam.origin[2],
             view_cam.angles[0],view_cam.angles[1],view_cam.angles[2],view_cam.distance,r_refdef.fov_x,r_refdef.fov_y,
             r_refdef.horizontalFieldOfView,verticalFieldOfView,(long)r->x,(long)r->y,(long)r->width,(long)r->height,
             (long)vid.width,(long)vid.height,xcenter,ycenter,xscale,yscale,pixelAspect,r_aliasuvscale,
             a->origin[0],a->origin[1],a->origin[2],a->angles[0],a->angles[1],a->angles[2],
             a->axis_scale[0],a->axis_scale[1],a->axis_scale[2],a->scale[0],a->scale[1],a->scale[2],
             a->scale_origin[0],a->scale_origin[1],a->scale_origin[2],b[0],b[1],b[2],b[3],b[4],b[5],
             (long)view_ambient,(long)view_shade);
    view_say(line);
}
/* 1 when two yaws are the same within the network's step (common.c MSG_WriteAngle: 256 steps a turn, the client reads
 * 270 as -90) */
static int view_same_yaw(float a,float b){float d=anglemod(a-b);return d<.75f || d>359.25f;}
/* After each drawn frame (AW_GalleryFrame): the camera framed on the held pose as the client draws it, the record once
 * it has drawn unchanged; a shown view whose camera was ended goes off, one whose pose or turn changed frames again. */
static void view_frame_step(void){
    entity_t *ce;aw_gview_camera_t cam;view_own_t own;model_t *drawn;int n,i,same,ok;
    if(view_step==VIEW_IDLE || view_step==VIEW_FAILED || !AW_GalleryActive() || !shown || shown->free)return;
    n=NUM_FOR_EDICT(shown);
    ce=n>0 && n<MAX_EDICTS?&cl_entities[n]:NULL;
    if(view_step==VIEW_SHOWN){
        char line[160];
        if(AW_ViewCameraMove()==AW_VIEW_CAM_FIXED){
            if(!ce || !ce->model || ce->frame!=view_frame || (shown==subject && shown->v.angles[1]!=270)){
                view_begin();return;    /* G, dbg animkit or T moved the actor: held and framed again */
            }
            drawn=view_drawn_begin(ce,&own);view_drawn_end(ce,&own);
            if(drawn==view_model)return;
            /* the renderer draws another model now (its near or far model): measured and framed again */
            if(++view_reframes>VIEW_REFRAMES){view_fail("its drawn model keeps changing (the near and far NPC models)");return;}
            view_step=VIEW_WANT;view_since=realtime;view_drawn=view_points=0;
            return;
        }
        snprintf(line,sizeof(line),"Gallery view %s off: its camera was ended (Esc, R or a camera command).\n",
                 view_names[view]);
        view_reset();view_say(line);return;
    }
    if(cls.signon!=SIGNONS){view_since=realtime;return;}
    if(realtime-view_since>VIEW_WAIT){view_fail("its held pose did not reach the view in time");return;}
    if(!ce || !ce->model || ce->model!=sv.models[(int)shown->v.modelindex] || ce->frame!=view_frame ||
       !view_same_yaw(ce->angles[YAW],shown->v.angles[YAW])){view_drawn=0;return;}
    drawn=view_drawn_begin(ce,&own);
    if(view_points && drawn!=view_model)view_points=0;     /* the near or far model swapped in: measured again */
    ok=view_points || view_measure(ce,own.model);
    view_drawn_end(ce,&own);
    if(!ok)return;
    AW_GViewCamera(view_box,AW_GViewYaw(view,shown==subject?ce->angles[YAW]+AW_GVIEW_CHARACTER_FRONT:180),
                   r_refdef.horizontalFieldOfView*.5f,verticalFieldOfView*.5f,AW_GVIEW_FILL,AW_GVIEW_NEAR,&cam);
    same=AW_ViewCameraMove()==AW_VIEW_CAM_FIXED && fabs(r_refdef.fov_x-view_fov)<.01f;
    for(i=0;i<3;i++)
        if(cam.origin[i]!=view_cam.origin[i] || cam.angles[i]!=view_cam.angles[i] || r_refdef.vieworg[i]!=cam.origin[i] ||
           r_refdef.viewangles[i]!=cam.angles[i])same=0;
    view_cam=cam;
    if(!same){
        view_drawn=0;
        if(!AW_ViewFixedStart(cam.origin,cam.angles,1))view_fail("no live player to hold the camera");
        return;
    }
    if(++view_drawn<VIEW_SETTLE)return;
    view_step=VIEW_SHOWN;
    Con_ClearNotify();      /* the load's and the commands' lines off the view */
    view_record();
}
static void view_state(void){
    char line[160];
    if(view_step==VIEW_SHOWN){view_record();return;}
    snprintf(line,sizeof(line),"Gallery view %s%s.\n",view_names[view],!view?"":view_step==VIEW_WANT?": framing the model":
             view_step==VIEW_FAILED?": not shown (the line before says why)":": set, for the next model the gallery shows");
    view_say(line);
}
static void view_command(void){
    int argc=Cmd_Argc(),v;float fov=0;char *end,line[160];
    if(argc==2){view_state();return;}
    for(v=0;v<AW_GVIEW_COUNT && Q_strcasecmp(Cmd_Argv(2),(char *)view_names[v]);v++);
    if(v==AW_GVIEW_COUNT || argc>4){Con_Printf(VIEW_USAGE);return;}
    if(argc==4){fov=(float)Q_strtod(Cmd_Argv(3),&end);if(*end || !(fov>=10 && fov<=170)){Con_Printf(VIEW_USAGE);return;}}
    if(combat || torch_test || light_test || arena){
        Con_Printf("Gallery views: only in the NPC gallery (leave the combat, torch or light test or the arena first).\n");return;
    }
    if(v==AW_GVIEW_OFF){view_off();return;}
    view=v;view_fov=fov>0?fov:(float)(v==AW_GVIEW_BODY?VIEW_FOV_BODY:VIEW_FOV_HEAD);
    if(AW_GalleryActive() && session && !returning && shown && !shown->free){
        view_begin();
        snprintf(line,sizeof(line),"Gallery view %s: framing %s (fov %.1f); its record line follows.\n",view_names[v],current.id,view_fov);
    }else snprintf(line,sizeof(line),"Gallery view %s set (fov %.1f): it frames the next model the gallery shows.\n",view_names[v],view_fov);
    view_say(line);
}
static void reload(void) {
    char command[48];
    if(view)view_pause();       /* the view stays set: the next model takes it up once it has spawned */
    turn_end(!arena && !combat && !torch_test && !light_test);
    close_browser();read_voice();editing=help=0;key_dest=key_game;IN_AWClearButtons();
    /* SAVE-ANCESTRY-75: the debug-use mark: the gallery, the tests' scenes and the arena */
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);
    if(arena){
        /* "here": the captured scene's own region is selected again. */
        if(!strcmp(arena_map,back_map) && !AW_RegionSelect(back_map,back_origin,back_intro)){Con_Printf("Arena: scene region unavailable.\n");return;}
        sprintf(command,"map %s\n",arena_map);Cbuf_InsertText(command);return;
    }
    Cbuf_InsertText(torch_test?"map torchtest\n":light_test?"map lighttest\n":"map charplane\n");
}
/* A browser row shown: a v2 row's entity text is read again by its index (the page keeps names only). */
static void choose_row(int n) {
    if(v2){if(select_entry(page_indices[n],NULL))reload();return;}
    current=page[n];selected=page_indices[n];notice[0]=0;reload();
}
static void leave(void) {
    char command[64];
    if(!session || !back_state || returning){Con_Printf("No gallery return is pending.\n");return;}
    /* A missing return scene must leave the temporary snapshot available. */
    if(AW_SceneMapSize(back_map,NULL,0)<124){strcpy(notice,"Return scene unavailable; snapshot retained.");Con_Printf("%s\n",notice);return;}
    if(!AW_RegionSelect(back_map,back_origin,back_intro)){strcpy(notice,"Return region unavailable; snapshot retained.");return;}
    view_reset();   /* a view's camera, hold and fov given back */
    turn_end(0);    /* the orbit's player state back first, then the captured game's */
    AW_SaveSnapshotRestore(back_state);
    close_browser();editing=help=0;returning=1;key_dest=key_game;IN_AWClearButtons();
    sprintf(command,"map %s\n",back_map);Cbuf_InsertText(command);
}
static int capture_game(void) {
    edict_t *p;eval_t *goal;
    if(!session){
        if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict)){
            Con_Printf("Start a local game before entering the gallery.\n");return 0;
        }
        if(strlen(sv.name)>=sizeof(back_map)){Con_Printf("Scene name too long.\n");return 0;}
        back_state=(aw_save_t *)AW_TryMalloc(sizeof(*back_state));
        if(!back_state || !AW_SaveSnapshot(back_state)){
            if(back_state)free(back_state);
            back_state=NULL;
            Con_Printf("Cannot capture the current game for gallery return.\n");return 0;
        }
        strcpy(back_map,sv.name);VectorCopy(p->v.origin,back_origin);
        /* The intro docks: the legacy map or their CHIM frame map. */
        back_intro=AW_MapPathIs(sv.modelname,"intro_docks") || AW_MapPathIs(sv.modelname,"intro_docks-chim");
        VectorCopy(cl.viewangles,back_angles);back_move=p->v.movetype;session=1;body=0;
        back_health=p->v.health;goal=GetEdictFieldValue(p,"aw_hand_goal");back_hand_goal=goal?goal->_float:0;
        goal=GetEdictFieldValue(p,"aw_torch");back_torch=goal?goal->_float:0;
    }
    return 1;
}
static void command(void) {
    char search[96];int i,n=0;
    if(Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"exit")){leave();return;}
    /* dbg npcgallery view body|face|left|right|off [FOV] (NPC-FACE-GALLERY-RANKED-73): the still camera's views */
    if(Cmd_Argc()>=2 && !Q_strcasecmp(Cmd_Argv(1),"view")){view_command();return;}
    /* dbg npcgallery method [N] (MESH-SEAM-METHOD-62): the reduction method of the models on show, kept until the
     * gallery is left; without N the method in use */
    if(Cmd_Argc()>=2 && Cmd_Argc()<=3 && !Q_strcasecmp(Cmd_Argv(1),"method")){
        if(Cmd_Argc()==2)Con_Printf("Gallery method %ld (shown: %ld).\n",(long)method,(long)shown_method);
        else{char *end;long v=strtol(Cmd_Argv(2),&end,10);choose_method(*end?0:(int)v);}
        return;
    }
    if(combat || torch_test || light_test || arena){
        Con_Printf("Exit combat/torch test, the light test or the arena before entering the NPC gallery.\n");return;
    }
    if(AW_GalleryActive() && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"talk")){key_dest=key_game;talk();return;}
    if(AW_GalleryActive() && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"browse")){key_dest=key_game;open_browser();return;}
    if(AW_GalleryActive() && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"help")){key_dest=key_game;close_browser();help=1;return;}
    if(AW_GalleryActive() && Cmd_Argc()==2 && (!strcmp(Cmd_Argv(1),"next") || !strcmp(Cmd_Argv(1),"previous"))){
        if(select_entry(selected+(!strcmp(Cmd_Argv(1),"next")?1:-1),NULL))reload();
        return;
    }
    if(AW_GalleryActive() && Cmd_Argc()==2 && !strcmp(Cmd_Argv(1),"body")){body=!body;reload();return;}
    for(i=1;i<Cmd_Argc();i++){
        if(n+(int)strlen(Cmd_Argv(i))+2>(int)sizeof(search)){Con_Printf("Gallery lookup too long.\n");return;}
        if(n)search[n++]=' ';
        strcpy(search+n,Cmd_Argv(i));n+=strlen(Cmd_Argv(i));
    }
    search[n]=0;
    if(!select_entry(0,n?search:NULL)){print_notice();return;}
    if(!capture_game())return;
    reload();
}
/* dbg combattest: since the arena minigame it enters the Vivec Arena (as
 * dbgmode arenapit); the empty gallery floor test is dbg combattest gallery
 * (or floor), with its idle/draw/lower/punch/center/help/exit actions. */
static void combat_command(void){
    edict_t *p;FILE *f=NULL;int i,state=-1;char path[AW_MAP_PATH_SIZE];
    const char *arg=Cmd_Argv(1);
    if(Cmd_Argc()==2 && !Q_strcasecmp((char *)arg,"exit")){leave();return;}
    if(arena || (!combat && !session && (!*arg || (Q_strcasecmp((char *)arg,"gallery") && Q_strcasecmp((char *)arg,"floor") &&
       Q_strcasecmp((char *)arg,"help"))))){
        char *argv[16];int argc=Cmd_Argc()>16?16:Cmd_Argc();
        for(i=0;i<argc;i++)argv[i]=Cmd_Argv(i);
        AW_ArenaCommand(argc,argv);return;
    }
    if(!combat && !session && !Q_strcasecmp((char *)arg,"help")){
        Con_Printf("dbg combattest [opponent]: the Vivec Arena (dbgmode arenapit); dbg combattest gallery: the empty floor test.\n");return;
    }
    if(!combat && (!Q_strcasecmp((char *)arg,"gallery") || !Q_strcasecmp((char *)arg,"floor")))arg="";
    if(Cmd_Argc()>2){Con_Printf("Usage: dbg combattest gallery, then dbg combattest [idle/draw/lower/punch/center/help/exit].\n");return;}
    if(combat && AW_GalleryActive() && !returning){
        p=svs.clients[0].edict;
        if(!*arg || !Q_strcasecmp((char *)arg,"center"))combat_center(p);
        else if(!Q_strcasecmp((char *)arg,"help"))help=1;
        else if(!Q_strcasecmp((char *)arg,"idle"))state=2;
        else if(!Q_strcasecmp((char *)arg,"draw"))state=1;
        else if(!Q_strcasecmp((char *)arg,"lower"))state=4;
        else if(!Q_strcasecmp((char *)arg,"punch"))state=3;
        else {Con_Printf("Usage: dbg combattest [idle/draw/lower/punch/center/help/exit] (floor test).\n");return;}
        if(state>=0)combat_pose(p,state);
        key_dest=key_game;IN_AWClearButtons();return;
    }
    if(*arg){Con_Printf("Enter with dbg combattest gallery before choosing an action.\n");return;}
    if(session || AW_GalleryActive()){Con_Printf("Exit the current gallery first.\n");return;}
    if(!sv.active || !sv.edicts || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        Con_Printf("Start a local game before entering combat test.\n");return;
    }
    /* Reuse the authored timing contract from the running game. The gallery
     * BSP has no hand stamp; inventing durations would hide conversion bugs. */
    if(!AW_HandTableReady()){Con_Printf("Combat test needs valid hands in the current game.\n");return;}
    if(COM_FOpenFile(AW_MapPath("charplane",path,sizeof(path)),&f)<124 || !f){
        if(f)fclose(f);
        if(AW_GalleryOmitted()){Con_Printf("Combat test uses the NPC gallery room. " NO_GALLERY_TEXT);return;}
        Con_Printf("Combat test floor missing; rebuild the gallery.\n");return;
    }
    fclose(f);
    if(!capture_game())return;
    combat=1;notice[0]=0;reload();
}
static void torch_center(edict_t *p){combat_center(p);p->v.origin[0]=64;VectorCopy(p->v.origin,p->v.oldorigin);SV_LinkEdict(p,false);}
static void torch_command(void){
    edict_t *p;FILE *f=NULL;int i,n=0,want_actor=0;char search[96],path[AW_MAP_PATH_SIZE];
    gallery_entry_t previous=current;
    const char *arg=Cmd_Argv(1);
    if(Cmd_Argc()==2 && !Q_strcasecmp((char *)arg,"exit")){leave();return;}
    if(session && !torch_test){Con_Printf("Exit the current gallery first.\n");return;}
    if(torch_test && AW_TorchTestActive() && !returning && Cmd_Argc()<=2){
        if(!*arg || !Q_strcasecmp((char *)arg,"center"))torch_center(svs.clients[0].edict);
        else if(!Q_strcasecmp((char *)arg,"help"))help=1;
        else if(!Q_strcasecmp((char *)arg,"empty")){torch_actor=0;reload();return;}
        else goto usage;
        key_dest=key_game;IN_AWClearButtons();return;
    }
    if(*arg){
        if(Q_strcasecmp((char *)arg,"npc") || Cmd_Argc()<3)goto usage;
        for(i=2;i<Cmd_Argc();i++){
            if(n+(int)strlen(Cmd_Argv(i))+2>(int)sizeof(search))goto usage;
            if(n)search[n++]=' ';
            strcpy(search+n,Cmd_Argv(i));n+=strlen(Cmd_Argv(i));
        }
        search[n]=0;
        if(!select_entry(0,search)){print_notice();return;}
        if(strcmp(current.kind,"NPC_") || current.size[0]>96 || current.size[1]>96 || current.size[2]>104){
            current=previous;
            Con_Printf("Torch room needs an NPC no larger than 96 x 96 x 104 units.\n");return;
        }
        want_actor=1;
    }
    if(torch_test && AW_TorchTestActive() && !returning){torch_actor=want_actor;body=0;reload();return;}
    if(session || AW_GalleryActive()){Con_Printf("Exit the current gallery first.\n");return;}
    if(!sv.active || !sv.edicts || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict)){
        Con_Printf("Start a local game before entering torch test.\n");return;
    }
    if(!AW_HandTableReady()){Con_Printf("Torch test needs valid hands in the current game.\n");return;}
    if(COM_FOpenFile(AW_MapPath("torchtest",path,sizeof(path)),&f)<124 || !f){
        if(f)fclose(f);
        Con_Printf("Dark torch test room missing; rebuild the image.\n");return;
    }
    fclose(f);if(!capture_game())return;
    torch_test=1;torch_actor=want_actor;body=0;notice[0]=0;
    back_fullbright=r_fullbright.value;Cvar_Set("r_fullbright","0");reload();return;
usage:
    Con_Printf("Usage: dbg torchtest [npc ID/name | empty/center/help/exit].\n");
}
/* LIGHTTEST-MAP-67: the light test corridor, entered as the torch test room is (the game captured, its map loaded);
 * dbg lighttest 1 and the item tester start when the player arrives (AW_GallerySpawn: AW_LightTestReady) */
int AW_GalleryLightTestEnter(void){
    FILE *f=NULL;char path[AW_MAP_PATH_SIZE];
    if(session || AW_GalleryActive()){Con_Printf("Exit the current gallery or test room first.\n");return 0;}
    if(!sv.active || !sv.edicts || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        Con_Printf("Start a local game before the light test.\n");return 0;
    }
    if(COM_FOpenFile(AW_MapPath("lighttest",path,sizeof(path)),&f)<124 || !f){
        if(f)fclose(f);
        Con_Printf("The light test corridor is not in this image; rebuild the image.\n");return 0;
    }
    fclose(f);if(!capture_game())return 0;
    light_test=1;body=0;notice[0]=0;reload();return 1;
}
void AW_GalleryLightTestLeave(void){if(light_test && session && !returning)leave();}
/* back to the corridor's west end, facing along it (tools/build_lighttest.py START) */
static void light_center(edict_t *p){
    combat_center(p);p->v.origin[0]=AW_LIGHTTEST_START_X;p->v.angles[1]=0;
    VectorCopy(p->v.origin,p->v.oldorigin);VectorCopy(p->v.angles,p->v.v_angle);VectorCopy(p->v.angles,cl.viewangles);
    SV_LinkEdict(p,false);
}
void AW_GalleryLightTestCenter(void){if(AW_LightTestActive() && !returning)light_center(svs.clients[0].edict);}
void AW_GalleryInit(void){Cmd_AddCommand("aw_charplane",command);Cmd_AddCommand("aw_combattest",combat_command);Cmd_AddCommand("aw_torchtest",torch_command);AW_ArenaInit();
                          AW_ResetRegister("gallery views (dbg npcgallery view)",view_new_game,NULL);}
/* ---- the Vivec Arena's session (aw_arena.c) ---- */
int AW_GalleryArenaEnter(const char *map) {
    edict_t *p;
    if(session){Con_Printf("Exit the current gallery or test room first.\n");return 0;}
    if(!sv.active || !sv.edicts || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict)){
        Con_Printf("Start a local game before entering the arena.\n");return 0;
    }
    if(p->v.health<=0){Con_Printf("You are dead.\n");return 0;}
    if(!AW_HandTableReady()){Con_Printf("The arena needs valid hands in the current game.\n");return 0;}
    if(strlen(map)>=sizeof(arena_map) || strlen(sv.name)>=sizeof(arena_map)){Con_Printf("Scene name too long.\n");return 0;}
    if(!capture_game())return 0;
    arena=1;notice[0]=0;strcpy(arena_map,*map?map:sv.name);reload();return 1;
}
void AW_GalleryArenaReload(void){if(arena && session && !returning)reload();}
void AW_GalleryArenaLeave(void){leave();}
int AW_GalleryArenaBack(vec3_t origin,vec3_t angles){
    if(!arena || !session)return 0;
    VectorCopy(back_origin,origin);VectorCopy(back_angles,angles);return 1;
}
void AW_GalleryHandsDrawn(edict_t *p){combat_pose(p,1);}
/* A gallery NPC for the arena: by search (number, ID or name) or by index.
 * The gallery's own selection is left as it was. */
int AW_GalleryFind(const char *search,int index,char *id,char *name,char *model,int *total){
    gallery_entry_t keep=current;int keep_selected=selected,keep_count=count,ok;
    static char kept[GALLERY_TEXT+1];
    strcpy(kept,subject_text);
    ok=select_entry(index,search);
    if(ok){
        *total=count;
        ok=!strcmp(current.kind,"NPC_") && strcmp(current.model[0],"-");
        /* v2: the game's own model of the actor (its .anm layout and skeleton table beside it) */
        if(ok){strcpy(id,current.id);strcpy(name,current.name);
               if(v2)sprintf(model,"%.63s",current.mdl);else sprintf(model,"gallery/%s.mdl",current.model[0]);}
    }
    current=keep;selected=keep_selected;count=keep_count;strcpy(subject_text,kept);
    return ok;
}
static int gallery_budget(const char *path);
/* The v2 actor: spawned from its catalogue row by the engine's own path (aw_actors.c SpawnOne: ED_ParseEdict and the
 * QuakeC spawn function, while the map loads and precaching is legal), standing at X facing +X (a converted character
 * faces its local +Y; Quake's yaw 0 is +X: world.qc aw_npc_idle). NULL with a notice when it cannot be shown. */
static edict_t *spawn_subject(float x) {
    static char text[GALLERY_TEXT+4];edict_t *e;dfunction_t *func;model_t *m;int i;
    FILE *f=NULL;int bytes;
    if(!subject_text[0]){strcpy(notice,"Actor row unavailable; rebuild the image.");return NULL;}
    bytes=COM_FOpenFile(current.mdl,&f);if(f)fclose(f);
    if(bytes<72){strcpy(notice,"Actor model missing from this image.");return NULL;}
    if(!gallery_budget(current.mdl)){if(!notice[0])strcpy(notice,"Actor model is invalid.");return NULL;}
    sprintf(text,"%s }",subject_text);
    e=ED_Alloc();
    if(!ED_ParseEdict(text,e) || !e->v.classname || !(func=ED_FindFunction(pr_strings+e->v.classname))){
        ED_Free(e);strcpy(notice,"Actor row could not be spawned.");return NULL;
    }
    e->v.origin[0]=x;e->v.origin[1]=0;e->v.origin[2]=1;
    e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=270;
    pr_global_struct->self=EDICT_TO_PROG(e);
    PR_ExecuteProgram(func-pr_functions);
    i=(int)e->v.modelindex;
    if(e->free || i<=0 || i>=MAX_MODELS || !(m=sv.models[i])){strcpy(notice,"Actor model unavailable.");return NULL;}
    for(i=0;i<3;i++)current.size[i]=m->maxs[i]-m->mins[i];
    shown_method=1;shown_tris=header_tris;shown_verts=header_verts;
    return e;
}
/* MESH-SEAM-METHOD-62: the actor E (spawned with the image's own model) wears its method-N model when the image has
 * one (methods/N/<its path>), with that model's layout and tags read again (as the spawn's aw_animprep reads them);
 * the console line says which model is drawn, its method and its counts. Method 1 has a copy only where the test
 * build's own method-1 bake differs from the image's model (tools/actor_methods.py): without one the image's own
 * model is method 1. */
static void method_swap(edict_t *e) {
    FILE *f=NULL;int i,bytes,tris=shown_tris,verts=shown_verts;model_t *m;const char *own;
    if(!e || e->free || !e->v.model)return;
    own=pr_strings+e->v.model;
    if(method>=1){
        if(strlen(own)+12>=sizeof(method_path) || strstr(own,"..")){
            sprintf(notice,"Method %ld: path too long to copy.",(long)method);goto done;
        }
        sprintf(method_path,"methods/%ld/",(long)method);strcat(method_path,own);
        bytes=COM_FOpenFile(method_path,&f);if(f)fclose(f);
        if(bytes<72){if(method>1)sprintf(notice,"Method %ld: not baked; method 1 shown.",(long)method);goto done;}
        if(!gallery_budget(method_path)){if(!notice[0])sprintf(notice,"Method %ld: model invalid.",(long)method);goto done;}
        for(i=1;i<MAX_MODELS && sv.model_precache[i];i++);
        if(i==MAX_MODELS){strcpy(notice,"Gallery model table full.");goto done;}
        if(!(m=Mod_ForName(method_path,false))){sprintf(notice,"Method %ld: model unavailable.",(long)method);goto done;}
        sv.model_precache[i]=method_path;sv.models[i]=m;
        e->v.model=ED_NewString(method_path)-pr_strings;e->v.modelindex=i;
        AW_AnimPrep(e);AW_ItemsPrep(e);SV_LinkEdict(e,false);
        shown_method=method;shown_tris=tris=header_tris;shown_verts=verts=header_verts;own=method_path;
    }
done:
    Con_Printf("Gallery method %ld: %s, %ld triangles, %ld vertices\n",(long)shown_method,own,(long)tris,(long)verts);
}
static int gallery_budget(const char *path) {
    FILE *f=NULL;unsigned char head[72];int vertices,triangles;
    if(COM_FOpenFile((char *)path,&f)<72 || !f){if(f)fclose(f);return 0;}
    if(fread(head,1,sizeof(head),f)!=sizeof(head)){fclose(f);return 0;}fclose(f);
    if(memcmp(head,"IDPO",4))return 0;
    vertices=head[60]+(head[61]<<8)+(head[62]<<16);triangles=head[64]+(head[65]<<8)+(head[66]<<16);
    if(head[63] || head[67])return 0;
    header_tris=triangles;header_verts=vertices;
    if(!AW_AliasBudgetAllows(vertices,triangles)){
        sprintf(notice,"%ld triangles: needs aw_allow_poly_budget_over true and sufficient cap.",(long)triangles);return 0;
    }
    return 1;
}
/* Called before server baseline creation, while precaching is still legal. */
static float model_lift(void) {
    FILE *f=NULL;char line[96],*tab,*end;float lift=0,value;
    if(COM_FOpenFile("gallery/poses.txt",&f)<0 || !f)return 0;
    if(fgets(line,sizeof(line),f) && !strcmp(line,"AWGP1\n"))while(fgets(line,sizeof(line),f)){
        tab=strchr(line,'\t');if(!tab)break;*tab++=0;
        value=(float)Q_strtod(tab,&end);
        if((*end!='\n' && *end) || !(value>=0 && value<=1024))break;
        if(!strcmp(line,current.model[body])){lift=value;break;}
    }
    fclose(f);return lift;
}
void AW_GalleryEntities(void) {
    int i,j;edict_t *e;model_t *m;float lift;
    /* SV_SpawnServer calls this before setting sv.active. Runtime predicates
     * must stay inactive then, but this captured session's map needs its
     * timings and actors before physics/baselines and client spawn. */
    subject=shown=NULL;
    if(!session || strcmp(sv.name,arena?arena_map:torch_test?"torchtest":light_test?"lighttest":"charplane"))return;
    if(arena){
        AW_ArenaEntities();return;
    }
    if(light_test)return;     /* the light test corridor: the player and what the hands hold, nothing else */
    if(combat || torch_test){
        if(!torch_test || !torch_actor)return; /* Empty tests need no catalogue. */
    }
    if(!strcmp(current.model[0],"v2")){
        /* v2: the game's own actor; in the dark torch room only when it fits there */
        if(!(subject=spawn_subject(torch_test?-40:0)) || !torch_test){
            if(subject){shown=subject;Con_Printf("NPC Gallery v2.0 #%ld %s: %s (%s)\n",(long)current.number,current.id,current.name,current.mdl);
                        method_swap(subject);}
            return;
        }
        if(current.size[0]>96 || current.size[1]>96 || current.size[2]>104){
            ED_Free(subject);subject=NULL;strcpy(notice,"NPC model does not fit the dark room.");
        }
        return;
    }
    if(!strcmp(current.model[body],"-")){strcpy(notice,"Conversion failed; see the private gallery audit.");return;}
    sprintf(model_path[0],"gallery/%s.mdl",current.model[body]);
    sprintf(model_path[1],"gallery/f%s.mdl",current.model[body]+1);
    lift=model_lift();
    for(j=0;j<(torch_test?1:2);j++){
        if(!gallery_budget(model_path[j])){if(!notice[0])strcpy(notice,"Selected model is missing or invalid.");continue;}
        m=Mod_ForName(model_path[j],false);
        if(!m){strcpy(notice,"Model unavailable: check its budget exception, cap and files.");continue;}
        if(torch_test && (!(m->maxs[0]>=m->mins[0]) || !(m->maxs[1]>=m->mins[1]) || !(m->maxs[2]>=m->mins[2]))){
            strcpy(notice,"NPC model bounds are invalid.");return;
        }
        if(torch_test && (!(m->maxs[0]-m->mins[0]<=96) || !(m->maxs[1]-m->mins[1]<=96) ||
           !(m->maxs[2]-m->mins[2]+lift<=104))){strcpy(notice,"NPC model does not fit the dark room.");return;}
        for(i=1;i<MAX_MODELS && sv.model_precache[i];i++);
        if(i==MAX_MODELS){strcpy(notice,"Gallery model table full.");return;}
        sv.model_precache[i]=model_path[j];sv.models[i]=m;
        e=ED_Alloc();e->v.model=ED_NewString(model_path[j])-pr_strings;e->v.modelindex=i;
        e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;
        if(!j)for(i=0;i<3;i++)current.size[i]=m->maxs[i]-m->mins[i];
        e->v.origin[2]=j?0.35f:0.25f-m->mins[2]+lift;
        if(torch_test){e->v.origin[0]=-40-(m->mins[0]+m->maxs[0])*.5f;e->v.origin[1]=-(m->mins[1]+m->maxs[1])*.5f;}
        else if(!j)shown=e;     /* the model the 360 turn circles (the second is its footprint) */
        SV_LinkEdict(e,false);
    }
    Con_Printf("Gallery #%ld %s: %s (%s)\n",(long)current.number,current.id,current.name,body?"base body":"equipped");
}
void AW_GallerySpawn(edict_t *p) {
    float distance;eval_t *goal;
    if(returning || !AW_GalleryActive()){subject=NULL;turntable=0;turn_reset();if(view || view_fov_set)view_reset();}
    if(returning){
        if(strcmp(sv.name,back_map)){returning=0;strcpy(notice,"Return scene did not load; snapshot retained.");return;}
        AW_SaveSnapshotRestore(back_state);AW_SaveRelease(back_state);free(back_state);back_state=NULL;
        if(voice){free(voice);voice=NULL;}
        if(torch_test)Cvar_SetValue("r_fullbright",back_fullbright);
        AW_ArenaEnd();arena=0;
        returning=session=combat=torch_test=torch_actor=light_test=0;VectorCopy(back_origin,p->v.origin);VectorCopy(back_origin,p->v.oldorigin);
        VectorCopy(vec3_origin,p->v.velocity);VectorCopy(back_angles,p->v.angles);VectorCopy(back_angles,p->v.v_angle);
        VectorCopy(back_angles,cl.viewangles);p->v.movetype=back_move;p->v.health=back_health;
        goal=GetEdictFieldValue(p,"aw_hand_goal");if(goal)goal->_float=back_hand_goal;
        hand_field(p,"aw_torch",back_torch);
        p->v.fixangle=1;SV_LinkEdict(p,false);return;
    }
    if(!AW_GalleryActive()){
        if(torch_test)Cvar_SetValue("r_fullbright",back_fullbright);
        AW_ArenaEnd();arena=0;
        close_browser();editing=help=session=combat=torch_test=torch_actor=light_test=0;
        if(back_state){AW_SaveRelease(back_state);free(back_state);back_state=NULL;}
        if(voice){free(voice);voice=NULL;}return;
    }
    if(!session)return;
    if(arena){AW_ArenaSpawn(p);return;}
    if(torch_test){torch_center(p);combat_pose(p,1);return;}
    /* the light test corridor: the player at its west end, the hands raised, then a waiting walk or item tester
     * starts (aw_cycleitems.c) */
    if(light_test){light_center(p);combat_pose(p,1);AW_LightTestReady();return;}
    if(combat){combat_center(p);combat_pose(p,1);return;}
    distance=current.size[0]>current.size[1]?current.size[0]:current.size[1];
    if(distance<current.size[2])distance=current.size[2];
    distance*=1.5f;if(distance<72)distance=72;if(distance>400)distance=400;
    p->v.origin[0]=distance;p->v.origin[1]=0;p->v.origin[2]=17;
    VectorCopy(vec3_origin,p->v.velocity);p->v.movetype=MOVETYPE_WALK;
    p->v.angles[0]=0;p->v.angles[1]=180;p->v.angles[2]=0;p->v.fixangle=1;
    /* v2: the crosshair on the actor's middle, so the game's own actor commands (E talk, dbg animkit) find it */
    if(subject){float eye=17+(p->v.view_ofs[2]>0?p->v.view_ofs[2]:22);p->v.angles[0]=atan2(eye-current.size[2]*.5f,distance)*(180/M_PI);}
    VectorCopy(p->v.angles,cl.viewangles);SV_LinkEdict(p,false);
    /* a view set (NPC-FACE-GALLERY-RANKED-73) takes up the model now on show, from the player's place just set */
    if(view && shown)view_begin();
    else if(view)view_fail(notice[0]?notice:"no model on show");
}
int AW_GalleryKey(int key,int down,int shift,int control) {
    int n,rows;
    if(!AW_GalleryActive() || key_dest!=key_game)return 0;
    if(control && (key=='x' || key=='X')){if(down)leave();return 1;}
    if(arena)return AW_ArenaKey(key,down);
    /* NPC-FACE-GALLERY-RANKED-73: a view's still camera draws no browser, help or name prompt (the camera's full view):
     * their keys (F1, Enter, Tab, the middle button, b) turn the view off first and then open them; R turns it off */
    if(view && (view_step==VIEW_WANT || view_step==VIEW_SHOWN) && !combat && !torch_test && !light_test &&
       (key==K_F1 || key==K_ENTER || key==K_TAB || key==K_MOUSE2 || ((key=='b' || key=='B') && !shift) || key=='r' || key=='R')){
        if(!down)return 1;
        view_off();
        if(key=='r' || key=='R')return 1;
    }
    if(key==K_F1){if(down){close_browser();editing=0;help=!help;IN_AWClearButtons();}return 1;}
    if(help){if(down && key==K_ESCAPE)help=0;return 1;}
    if(combat || torch_test || light_test)return 0; /* Normal movement, hands and torch bindings. */
    if(page){
        if(key==K_MOUSE1 && !down){scroll_drag=0;return 1;}
        if(!down)return 1;
        if(key==K_ESCAPE || key==K_TAB || key==K_MOUSE2){close_browser();IN_AWClearButtons();return 1;}
        rows=page_rows();
        if(key==K_MOUSE1){
            int h=AW_ConsoleCharHeight(),top=22+3*h,height=rows*(2*h+2);
            n=AW_UIScrollHit(mouse_x,mouse_y,vid.width-18,top,height,page_total,rows,page_top);
            if(n>=0){filtering=0;scroll_drag=mouse_y>=top+10 && mouse_y<top+height-10;if(n!=page_top)read_page(n);return 1;}
            n=mouse_row();
            if(n>=0)choose_row(n);
            else if(mouse_y>=10+h && mouse_y<14+2*h)filtering=1;
            return 1;
        }
        if(shift && key==K_UPARROW)key=K_PGUP;
        if(shift && key==K_DOWNARROW)key=K_PGDN;
        if(key==K_ENTER){
            if(filtering){read_page(0);filtering=0;}
            else if(page_count)choose_row(page_selected);
            return 1;
        }
        if(key==K_DOWNARROW || key==K_MWHEELDOWN){
            if(filtering)filtering=0;
            if(page_top+page_selected+1<page_total){
                if(page_selected+1<rows && page_selected+1<page_count)page_selected++;
                else read_page(page_top+rows);
            }return 1;
        }
        if(key==K_UPARROW || key==K_MWHEELUP){
            filtering=0;
            if(page_selected)page_selected--;
            else if(page_top){read_page(page_top>rows?page_top-rows:0);page_selected=rows-1;if(page_selected>=page_count)page_selected=page_count-1;}
            return 1;
        }
        if(key==K_PGDN || key==K_PGUP){
            filtering=0;n=page_top+(key==K_PGDN?rows:-rows);if(n<0)n=0;
            if(n<page_total)read_page(n);
            return 1;
        }
        if(key==K_HOME){filtering=0;read_page(0);return 1;}
        if(key==K_END){filtering=0;read_page(page_total?((page_total-1)/rows)*rows:0);return 1;}
        n=strlen(filter);
        if(key==K_BACKSPACE){filtering=1;if(n)filter[n-1]=0;return 1;}
        if(key>=32 && key<127 && n<95){filtering=1;filter[n]=(char)key;filter[n+1]=0;}return 1;
    }
    if(editing){
        if(!down)return 1;
        if(key==K_ESCAPE){editing=0;IN_AWClearButtons();return 1;}
        n=strlen(query);
        if(key==K_ENTER){if(select_entry(0,query))reload();return 1;}
        if(key==K_BACKSPACE){if(n)query[n-1]=0;return 1;}
        if(key>=32 && key<127 && n<95){query[n]=(char)key;query[n+1]=0;}return 1;
    }
    if(key==K_ENTER){if(down){editing=1;query[0]=notice[0]=0;IN_AWClearButtons();}return 1;}
    if(key>='A' && key<='Z')key+='a'-'A';
    /* NPCGALLERY-ORBIT-HOTKEY-70, every model the gallery shows: R the 360 turn, - and + its speed (= and the keypad's
     * + and - too: keys.c Key_AmigaRaw), H the HUD and this text. While the turn runs, the wheel (closer or further),
     * 0 (hold) and Esc (end) are the orbit's own (aw_view.c orbit_key); Shift+N / Shift+P still change the model. */
    if(!control){
        /* MESH-SEAM-METHOD-62: 1 to 9 choose the reduction method of the model on show (v2 actors) */
        if(subject && !shift && key>='1' && key<='9'){if(down)choose_method(key-'0');return 1;}
        if(key=='r'){if(down)turn_toggle();return 1;}
        if(key=='h'){if(down)hud_toggle();return 1;}
        if(key=='-' || key=='_' || key=='=' || key=='+'){if(down)turn_speed(key=='=' || key=='+');return 1;}
    }
    if((key==K_MWHEELUP || key==K_MWHEELDOWN) && AW_ViewCameraMove()==AW_VIEW_CAM_ORBIT)return 0;
    if(subject){
        /* v2: E is the game's own talk binding (the actor's greeting, or its record's hello from the voice table) */
        if(key=='e')return 0;
        if(key=='g'){if(down)Cbuf_InsertText("aw_animkit_cmd cycle\n");return 1;}
        if(key=='t'){if(down){turntable=!turntable;turn_last=realtime;}return 1;}
        if(shift && key=='b')return 1;   /* the game's actor is as it is placed: no base-body variant */
    }
    if(key=='e'){if(down)talk();return 1;}
    /* Amiga's middle button is K_MOUSE2; the right button is K_MOUSE3. */
    if(key==K_TAB || key==K_MOUSE2 || (key=='b' && !shift)){if(down)open_browser();return 1;}
    if(key==K_MWHEELUP || key==K_MWHEELDOWN){
        if(down && select_entry(selected+(key==K_MWHEELDOWN?1:-1),NULL))reload();
        return 1;
    }
    if(shift && (key=='n' || key=='p' || key=='b')){
        if(!down)return 1;
        if(key=='b')body=!body;
        else if(!select_entry(selected+(key=='n'?1:-1),NULL))return 1;
        reload();return 1;
    }
    return 0;
}
/* Every frame, drawn or not (screen.c, before the gallery's text: H, Ctrl+Alt+H and photo mode hide the text, never
 * the turn): the v2 turntable (T), a quarter turn every two seconds; the console open, a load or a stall stands it
 * still. Until NPCGALLERY-ORBIT-HOTKEY-70 it stepped inside AW_GalleryDraw, so it stood still with the HUD hidden. */
void AW_GalleryFrame(void) {
    float dt;
    if(subject && (subject->free || !sv.active))subject=NULL;
    if(view)view_frame_step();      /* NPC-FACE-GALLERY-RANKED-73: a view's camera and record */
    dt=(float)(realtime-turn_last);turn_last=realtime;
    if(!subject || !turntable || view_step!=VIEW_IDLE || !AW_GalleryActive() || key_dest!=key_game || arena || combat || torch_test ||
       light_test)return;
    if(dt>0 && dt<1)subject->v.angles[1]=anglemod(subject->v.angles[1]+45*dt);
}
/* The 360 turn's keys (NPCGALLERY-ORBIT-HOTKEY-70): the info panel's line and the F1 help's three lines. */
#define TURN_LINE "R 360 turn  -/+ speed  H HUD"
#define TURN_HELP "R: 360 turn round the model on/off","- / +: turn slower / faster","H: hide / show the HUD and the text"
static void text_at(int x,int y,const char *s,int limit) {
    int w=AW_ConsoleCharWidth();
    if(y<0 || y+AW_ConsoleCharHeight()>(int)vid.height)return;
    for(;*s && limit-- && x+w<=(int)vid.width;s++,x+=w)if(x>=0)AW_ConsoleCharacter(x,y,(unsigned char)*s);
}
static void line(int row,const char *s){text_at(4,4+row*AW_ConsoleCharHeight(),s,160);}
static void right_line(int y,const char *s){
    int n=strlen(s),w=AW_ConsoleCharWidth(),limit=(vid.width-12)/w;if(n>limit)n=limit;
    text_at(vid.width-6-n*w,y,s,n);
}
void AW_GalleryDraw(void) {
    char text[160];int y,h=AW_ConsoleCharHeight(),w=AW_ConsoleCharWidth(),i,rows;
    extern int scr_copyeverything;
    static const char *guide[]={"Character Model Gallery","Tab / B: browse friendly names","Type keywords; Enter: apply filter",
        "Arrows / wheel / PgUp/PgDn: browse","Shift+Up/Down: page on Amiga keys","Enter / click: show character","Shift+N / Shift+P: next / previous",
        "Shift+B: equipped / base body","Enter (in gallery): exact ID/name/#","WASD + mouse: inspect at true scale",
        "E: converted greeting, when available",TURN_HELP,
        "Ctrl+X: return to the captured game","F10: console; dbg gallery exit","F1 / Esc: close this help"};
    static const char *guide2[]={"NPC Gallery v2.0: the game's own actors","Tab / B: browse; keywords match name,",
        "  ID, race, class or cell; Enter: filter","Arrows / wheel / PgUp/PgDn: browse","Enter / click: show actor",
        "Shift+N / Shift+P: next / previous","Enter (in gallery): exact ID/name/#","WASD + mouse: inspect at true scale",
        "E: talk, as in the game","G: play every animation group","T: turntable on/off  1-9: method",TURN_HELP,
        "F10: dbg animkit groups / play <group>","Ctrl+X: return to the captured game","F1 / Esc: close this help"};
    int v2row=!strcmp(current.model[0],"v2");
    if(!AW_GalleryActive() || key_dest!=key_game)return;
    if(arena){AW_ArenaDraw();return;}
    if(light_test)return;     /* the light test draws only its own line (aw_cycleitems.c AW_CycleItemsDraw) */
    if(torch_test){
        line(0,"Torch test - dark enclosed room");
        line(1,torch_actor?current.name:"Empty room");line(2,"V: torch  F: hands  F1: help  Ctrl+X: return");
        if(notice[0])line(4,notice);
        if(help){
            AW_UIBox(2,2,vid.width-4,vid.height-4);
            line(1,"Torch test: no baked or ambient room light");
            line(3,"WASD + mouse: move; V: torch on/off");
            line(4,"F: hands; weapon retains minimum visibility");
            line(6,"dbg torch strength 0..1 / radius 32..288");
            line(7,"dbg torchtest npc ID/name (one fitting NPC)");
            line(8,"dbg torchtest empty / center");
            line(10,"Ctrl+X or dbg torchtest exit: return");line(11,"F1 / Esc: close help");
        }
        scr_copyeverything=1;return;
    }
    if(combat){
        edict_t *p=svs.clients[0].edict;eval_t *state=GetEdictFieldValue(p,"aw_hand_state");
        line(0,"Combat test - empty gallery floor");
        sprintf(text,"Hands state %ld / frame %ld",state?(long)state->_float:0L,(long)p->v.weaponframe);line(1,text);
        line(2,"Attack: punch  F: draw/lower  F1: help");
        if(help){
            AW_UIBox(2,2,vid.width-4,vid.height-4);
            line(1,"Combat test: current race/sex hands");
            line(3,"WASD + mouse: move and inspect");
            line(4,"Attack: punch; release for next punch");
            line(5,"F: draw/lower using normal animation");
            line(7,"F10: dbg combattest idle/draw/lower");
            line(8,"dbg combattest punch / center");
            line(10,"Ctrl+X or dbg combattest exit: return");
            line(11,"F1 / Esc: close help");
        }
        scr_copyeverything=1;return;
    }
    if(v2row){
        /* NPC Gallery v2.0: the info panel of the game's own actor (its turntable turns in AW_GalleryFrame) */
        sprintf(text,"NPC Gallery v2.0  %ld/%ld #%ld %s",(long)(selected+1),(long)count,(long)current.number,current.name);line(0,text);
        line(1,current.id);
        if(!strcmp(current.kind,"NPC_"))sprintf(text,"%s, %s",current.race[0]?current.race:"?",current.cls[0]?current.cls:"?");
        else strcpy(text,"Creature");
        line(2,text);
        line(3,current.cell[0]?current.cell:"(placed by no cell)");
        sprintf(text,"%ld x %ld x %ld units  %s",(long)current.size[0],(long)current.size[1],(long)current.size[2],current.mdl);line(4,text);
        line(5,"Shift+N/P next/prev  G groups  T turn  F1 help");
        line(6,TURN_LINE);
        /* MESH-SEAM-METHOD-62: the reduction method of the model drawn and its counts (the A/B gallery) */
        sprintf(text,"Method %ld: %ld tris, %ld verts (1-9)",(long)shown_method,(long)shown_tris,(long)shown_verts);
        line(7,text);
        if(editing){sprintf(text,"> %s_",query);line(8,text);}if(notice[0])line(9,notice);
    }else{
    sprintf(text,"%ld/%ld #%ld %s",(long)(selected+1),(long)count,(long)current.number,current.name);line(0,text);
    line(1,current.id);
    sprintf(text,"%s: %ld x %ld x %ld units",body?"Base body":"Equipped",(long)current.size[0],(long)current.size[1],(long)current.size[2]);line(2,text);
    line(3,"Wheel / Shift+N/P: next/prev  F1: help");
    line(4,TURN_LINE);
    if(editing){sprintf(text,"> %s_",query);line(5,text);}if(notice[0])line(6,notice);
    }
    /* The reserved strip remains readable independently of target aim and HUD.
     * Paint after normal subtitles: the identity and browse controls persist. */
    y=vid.height-2*h-6;
    AW_UIFill(0,vid.height-28,vid.width,28,AW_UIColor(0,0,0));
    right_line(y,current.name);right_line(y+h,voice || v2row?"(Talk: E / Browse: Tab)  F1: help":"(Browse: Tab / B)  F1: help");
    if(help){
        AW_UIBox(2,2,vid.width-4,vid.height-4);
        if(v2row)for(i=0;i<(int)(sizeof(guide2)/sizeof(*guide2));i++)text_at(8,8+i*(h+3),guide2[i],(vid.width-16)/w);
        else for(i=0;i<(int)(sizeof(guide)/sizeof(*guide));i++)text_at(8,8+i*(h+3),guide[i],(vid.width-16)/w);
    }else if(page){
        rows=page_rows();AW_UIBox(2,2,vid.width-4,vid.height-4);
        text_at(8,8,"Gallery browser - Tab/Esc: close",(vid.width-16)/w);
        sprintf(text,"Find: %s%s",filter,filtering?"_":"");text_at(8,10+h,text,(vid.width-16)/w);
        sprintf(text,"%ld matches - Enter: %s",(long)page_total,filtering?"filter":"show");text_at(8,14+2*h,text,(vid.width-16)/w);
        for(i=0;i<page_count && i<rows;i++){
            y=22+3*h+i*(2*h+2);
            if(i==page_selected && !filtering)AW_UIFill(6,y-1,vid.width-26,2*h+2,AW_UIColor(50,43,28));
            /* Amiga's small formatter consumes a word for %c. Construct the
             * prefix directly so an int-sized vararg cannot insert a NUL. */
            text[0]=i==page_selected?'>':' ';text[1]=' ';strcpy(text+2,page[i].name);
            text_at(8,y,text,(vid.width-34)/w);
            if(v2 && page[i].race[0])sprintf(text,"  #%ld %s - %s",(long)page[i].number,page[i].id,page[i].race);
            else sprintf(text,"  #%ld %s",(long)page[i].number,page[i].id);
            text_at(8,y+h,text,(vid.width-34)/w);
        }
        AW_UIScrollbar(vid.width-18,22+3*h,rows*(2*h+2),page_total,rows,page_top);
        if(notice[0])text_at(8,vid.height-h-5,notice,(vid.width-16)/w);
        else text_at(8,vid.height-h-5,"Wheel/page keys; click to show",(vid.width-16)/w);
        if(mouse_visible && !AW_UICursor(mouse_x,mouse_y)){
            int ink=AW_UIColor(255,230,160),dark=AW_UIColor(0,0,0);
            AW_UIFill(mouse_x,mouse_y,2,9,dark);AW_UIFill(mouse_x,mouse_y,7,2,dark);
            AW_UIFill(mouse_x+1,mouse_y+1,1,7,ink);AW_UIFill(mouse_x+1,mouse_y+1,5,1,ink);
            AW_UIFill(mouse_x+2,mouse_y+2,3,3,ink);
        }
    }
    scr_copyeverything=1;
}
