/* SPDX-License-Identifier: GPL-3.0-only
 * ALCHEMY-WINDOW-V2-ICONS-74: the alchemy window's two layouts (aw_alchemy.c), drawn over the item catalogue and
 * alchemy/settings.txt that tools/prepare_inventory.py writes from a synthetic master (tests/test_alchemy.py
 * AlchemyNativeTests; folder in argv[1]): Test Root (3 carried) and Test Leaf (5) sharing Restore Fatigue, the Test
 * Mortar (quality 1) and the Test Calcinator (1.2). The checks:
 * - the text layout (aw_alchemy_layout 0, the default) as before: the apparatus and the slots as lines, no box, no
 *   picture of its own, no picture slot held;
 * - the picture layout (1), the original's (OpenMW 0.51 openmw_alchemy_window.layout): four apparatus boxes and four
 *   slot boxes, 34 x 34 frames in a row 3 apart inside the left box, apart from one another and from the labels; in each
 *   the item's own picture a pixel inside the frame, in a slot of the window's own (one per box, read once), the id the
 *   apparatus' (the best of its type) or the ingredient's; an empty box drawn empty (its frame, no picture); the
 *   apparatus' quality and the ingredient's count in the box's corner inside the frame; the effects below the boxes;
 *   the ingredient list, the name box and the hint line the same as in the text layout;
 * - a click on a slot's box takes the ingredient out, a click between boxes or on an apparatus box nothing;
 * - a made potion's picture is its base item's (MADE-ITEM-NO-PICTURE-62: aw_worldui_icon_id);
 * - the memory: the picture slots allocated with the window in the picture layout only, freed when it closes (the
 *   sanitizer's leak check), also when the layout is switched while the window is open.
 * On the engine before ALCHEMY-WINDOW-V2-ICONS-74 the window has one layout and no aw_alchemy_layout: this does not
 * build there. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_alchemy.h"
#include "aw_cast.h"
#include "aw_character.h"
#include "aw_statswin.h"
#include "aw_ledger.h"
#include "aw_spelllist.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static edict_t entities[8];
char *pr_strings;
edict_t *sv_player;
aw_character_t aw_character;
cmd_source_t cmd_source;
static const char *folder;
extern cvar_t aw_alchemy_layout;
int Chim_Active(void){return 0;}
int AW_SceneryCount(void){return 0;}
int AW_StoryRestricted(void){return 0;}
static char console[16384];
void Con_Printf(char *format,...){
    va_list a;char line[1024];
    va_start(a,format);vsnprintf(line,sizeof(line),format,a);va_end(a);
    if(strlen(console)+strlen(line)>=sizeof(console))console[0]=0;
    strcat(console,line);
}
int COM_FOpenFile(char *name,FILE **file){
    char path[512];long size;
    *file=NULL;
    if(strcmp(name,"inventory/items.awi") && strcmp(name,"alchemy/settings.txt"))return -1;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*file=fopen(path,"rb")))return -1;
    fseek(*file,0,SEEK_END);size=ftell(*file);rewind(*file);
    return (int)size;
}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
int (*aw_combat_potion_effects)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max);
int (*aw_combat_potion_drink)(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n);
int AW_ActorItemId(int item,char *out,int capacity){(void)item;(void)out;(void)capacity;assert(0);return 0;}
int NUM_FOR_EDICT(edict_t *e){assert(e>=entities && e<entities+8);return (int)(e-entities);}
sfx_t *S_PrecacheSound(char *sample){(void)sample;assert(0);return NULL;}
void S_StartSound(int entnum,int entchannel,sfx_t *sfx,vec3_t origin,float fvol,float attenuation){
    (void)entnum;(void)entchannel;(void)sfx;(void)origin;(void)fvol;(void)attenuation;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
void ED_Free(edict_t *e){(void)e;assert(0);}
char *ED_NewString(char *name){(void)name;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *cache){(void)cache;assert(0);return NULL;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_CombatEquipmentStore(void){}
void AW_CombatEquipmentChanged(void){}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
double Sys_FloatTime(void){return 0;}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,(size_t)count);}
int Q_atoi(char *str){return atoi(str);}
static int roll=0;
int rand(void){return (int)(((unsigned long long)roll*((unsigned long long)RAND_MAX+1ULL)+99ULL)/100ULL);}
int shift_down,keyshift[256];
aw_actor_t *AW_MwscriptPlayerRecord(void){return NULL;}
float AW_ActorStat(const aw_actor_t *a,int stat){(void)a;(void)stat;return 0;}
int AW_StatsSheet(aw_stats_sheet_t *out){
    memset(out,0,sizeof(*out));out->skills[16]=100;out->attributes[1]=50;out->attributes[7]=50;return 1;
}
const char *AW_StatsAttributeName(int i){static const char *const n[8]={"Strength","Intelligence","Willpower",
    "Agility","Speed","Endurance","Personality","Luck"};return i>=0 && i<8?n[i]:"?";}
const char *AW_StatsSkillName(int i){return i==16?"Alchemy":"Skill";}
float AW_CombatPlayerFatigue(float *maximum){*maximum=100;return 100;}
float AW_CastFatigueTerm(float base,float mult,float current,float maximum){(void)base;(void)mult;(void)current;(void)maximum;return 1;}
int AW_EffectHarmful(int effect){(void)effect;return 0;}
void AW_LevelupUse(int skill,int use,float times){(void)skill;(void)use;(void)times;}
int AW_MwscriptLand(struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    (void)target;(void)e;(void)m;(void)range;(void)source;return n;
}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){
    memset(out,0,sizeof(*out));out->base_cost=1;
    if(index==77)strcpy(out->name,"Restore Fatigue");
    else if(index==17)strcpy(out->name,"Drain Attribute");
    else if(index==1)strcpy(out->name,"Water Walking");
    else return 0;
    return 1;
}
int AW_SpellEffectText(const aw_sl_effect_t *e,int flags,char *out,int size){(void)e;(void)flags;snprintf(out,size,"effect");return 1;}
static aw_made_item_t made[8];static int made_count;
int AW_MadeItemCount(void){return made_count;}
const aw_made_item_t *AW_MadeItemAt(int i){return i>=0 && i<made_count?&made[i]:NULL;}
int AW_MadeItemAdd(const aw_made_item_t *m){
    if(made_count>=8)return -1;
    made[made_count]=*m;made[made_count].name[sizeof(m->name)-1]=0;
    return made_count++;
}

/* ---- the screen: every box, text, list picture, frame and box picture drawn, with its place ---- */
typedef struct {int x,y,w,h;char value[64];const void *slot;} drawn_t;
static drawn_t texts[128],boxes[16],frames[16],pictures[16],rows[8];
static int ntexts,nboxes,nframes,npictures,nrows,loads;
static void put(drawn_t *list,int *n,int max,int x,int y,int w,int h,const char *value,const void *slot){
    assert(*n<max);
    list[*n].x=x;list[*n].y=y;list[*n].w=w;list[*n].h=h;list[*n].slot=slot;
    snprintf(list[*n].value,sizeof(list[0].value),"%s",value?value:"");(*n)++;
}
void AW_SmallStringColor(int x,int y,int width,const char *s,int c){
    (void)c;assert((int)strlen(s)*4<=width);
    if(s[0])put(texts,&ntexts,128,x,y,4*(int)strlen(s)-1,5,s,NULL);   /* the ink, as aw_console_glyphs.c records it */
}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void AW_UIBox(int x,int y,int w,int h){put(boxes,&nboxes,16,x,y,w,h,NULL,NULL);}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UITextCentred(int x,int y,int w,int h,const char *s,int c){(void)x;(void)y;(void)w;(void)h;(void)s;(void)c;}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){(void)x;(void)y;(void)h;(void)total;(void)visible;(void)top;}
int AW_UIScrollHit(int mx,int my,int x,int y,int h,int total,int visible,int top){
    (void)mx;(void)my;(void)x;(void)y;(void)h;(void)total;(void)visible;(void)top;return -1;
}
void AW_UISubtitle(const char *who,const char *line,double seconds){(void)who;(void)line;(void)seconds;}
void S_LocalSound(char *name){(void)name;}
int (*aw_title_bar)(int x,int y,int w,const char *title);
int AW_WorldUIRowPicture(int slot,const char *id,int x,int y){put(rows,&nrows,8,x,y,16,16,id,NULL);(void)slot;return 1;}
/* the engine's two picture parts (aw_debug.c sets them: aw_ui.c AW_UIThinBox, aw_icons.c AW_IconItemSlot): recorded,
 * the slot read only when it does not hold the item yet (AW_IconHoldsItem), as the engine's */
static void frame(int x,int y,int w,int h,int lit){assert(!lit);put(frames,&nframes,16,x,y,w,h,NULL,NULL);}
static int picture(aw_icon_t *slot,const char *id,int x,int y,int w,int h){
    assert(slot && id && id[0]);
    if(strcmp(slot->key,id)){snprintf(slot->key,sizeof(slot->key),"%s",id);slot->ok=1;slot->w=slot->h=32;loads++;}
    put(pictures,&npictures,16,x,y,w,h,id,slot);
    return 1;
}

/* ---- the panel and the count box (aw_worldui.c) ---- */
static void (*panel_draw)(void);static int (*panel_key)(int key,int mouse_x,int mouse_y);static void (*panel_closed)(void);
int AW_WorldUIOpenPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void)){
    panel_draw=draw;panel_key=key;panel_closed=closed;return 1;
}
void AW_WorldUIClose(void){void (*c)(void)=panel_closed;panel_draw=NULL;panel_key=NULL;panel_closed=NULL;if(c)c();}
static void (*box_ok)(int count);
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count)){
    (void)question;if(!panel_draw || max<2 || !ok)return 0;box_ok=ok;return 1;
}
int AW_WorldUICountBoxOpen(void){return box_ok!=NULL;}
int (*aw_worldui_use)(const aw_inventory_item_t *it);
void (*aw_worldui_alchemy_open)(void);
const char *(*aw_worldui_icon_id)(const char *id);
static xcommand_t commands[4];static int ncommands;
void Cmd_AddCommand(char *name,xcommand_t f){(void)name;if(ncommands<4)commands[ncommands++]=f;}
static char *args[8];static int nargs;
int Cmd_Argc(void){return nargs;}
char *Cmd_Argv(int i){return i>=0 && i<nargs?args[i]:"";}
static void run(const char *a1,const char *a2,const char *a3){
    static char w0[]="aw_inventory",w1[64],w2[64],w3[64];
    args[0]=w0;nargs=1;
    if(a1){snprintf(w1,64,"%s",a1);args[nargs++]=w1;}
    if(a2){snprintf(w2,64,"%s",a2);args[nargs++]=w2;}
    if(a3){snprintf(w3,64,"%s",a3);args[nargs++]=w3;}
    console[0]=0;assert(aw_inventory_command && aw_inventory_command());
}
static void draw(void){ntexts=nboxes=nframes=npictures=nrows=0;assert(panel_draw);panel_draw();}
static void key(int k){assert(panel_key);panel_key(k,0,0);}
static void click(int x,int y){assert(panel_key);panel_key(K_MOUSE1,x,y);}
static const drawn_t *find(const drawn_t *list,int n,const char *value){
    int i;for(i=0;i<n;i++)if(!strcmp(list[i].value,value))return &list[i];
    return NULL;
}
static const drawn_t *shown(const char *value){return find(texts,ntexts,value);}
static const drawn_t *frame_at(int x,int y){
    int i;for(i=0;i<nframes;i++)if(frames[i].x==x && frames[i].y==y)return &frames[i];
    return NULL;
}
static const drawn_t *picture_at(int x,int y){
    int i;for(i=0;i<npictures;i++)if(pictures[i].x==x && pictures[i].y==y)return &pictures[i];
    return NULL;
}
static int meets(const drawn_t *a,const drawn_t *b){
    return a->x<b->x+b->w && b->x<a->x+a->w && a->y<b->y+b->h && b->y<a->y+a->h;
}
/* inside F with a clear pixel from its 1-pixel line (aw_layout.c AW_LayoutCheck's rule for a thin box) */
static int inside(const drawn_t *t,const drawn_t *f){
    return t->x>=f->x+2 && t->y>=f->y+2 && t->x+t->w<=f->x+f->w-2 && t->y+t->h<=f->y+f->h-2;
}
static unsigned long open_bytes(void){
    unsigned long b=0;const char *p=strstr(console,"apparatus carried; ");
    assert(p && sscanf(p+19,"%lu",&b)==1 && b>0);return b;
}
static int status_has(const char *line){run("alchemy","status",NULL);return strstr(console,line)!=NULL;}
static void open_window(void){
    aw_inventory_item_t it;
    assert(AW_InventoryRead("apparatus_test_mortar",&it) && aw_worldui_use(&it)==2);
    console[0]=0;aw_worldui_alchemy_open();assert(panel_draw && AW_AlchemyActive());
}
/* the picture layout's left column: the eight frames in their rows, inside the left box, apart; every text there inside
 * the left box, on no frame's line and on no other text */
static void left_column_checks(void){
    int i,j,k;const drawn_t *left=NULL;
    for(i=0;i<nboxes;i++)if(boxes[i].x==4 && boxes[i].y==18)left=&boxes[i];
    assert(left && left->w==156 && left->h==152 && nframes==8);
    for(k=0;k<4;k++){
        assert(frame_at(9+37*k,30) && frame_at(9+37*k,30)->w==34 && frame_at(9+37*k,30)->h==34);
        assert(frame_at(9+37*k,73) && frame_at(9+37*k,73)->w==34 && frame_at(9+37*k,73)->h==34);
    }
    for(i=0;i<nframes;i++){
        assert(frames[i].x>=left->x+4 && frames[i].y>=left->y+4 && frames[i].x+frames[i].w<=left->x+left->w-4 &&
               frames[i].y+frames[i].h<=left->y+left->h-4);
        for(j=i+1;j<nframes;j++)assert(!meets(&frames[i],&frames[j]));
    }
    for(i=0;i<npictures;i++){
        const drawn_t *f=frame_at(pictures[i].x-1,pictures[i].y-1);
        assert(f && pictures[i].w==32 && pictures[i].h==32);
        for(j=i+1;j<npictures;j++)assert(pictures[i].slot!=pictures[j].slot);   /* one slot of its own per box */
    }
    for(i=0;i<ntexts;i++){
        const drawn_t *t=&texts[i];int in=-1;
        if(t->x>=160 || t->y>=170)continue;   /* the list column and the name box: the text layout's */
        assert(t->x>=left->x+5 && t->y>=left->y+5 && t->x+t->w<=left->x+left->w-5 && t->y+t->h<=left->y+left->h-5);
        for(j=0;j<nframes;j++)if(meets(t,&frames[j])){assert(in<0 && inside(t,&frames[j]));in=j;}
        for(j=i+1;j<ntexts;j++)if(texts[j].x<160 && texts[j].y<170)assert(!meets(t,&texts[j]));
    }
}
/* the corner text VALUE in the box at frame X, Y, inside it */
static void corner_shown(const char *value,int x,int y){
    int i,found=0;
    for(i=0;i<ntexts;i++)if(!strcmp(texts[i].value,value) && frame_at(x,y) && inside(&texts[i],frame_at(x,y)))found=1;
    assert(found);
}
/* the list, the name box and the hint as the text layout draws them */
static void shared_checks(void){
    assert(nrows==2 && !strcmp(rows[0].value,"ingred_test_02") && rows[0].x==164 && rows[0].y==30);
    assert(!strcmp(rows[1].value,"ingred_test_01") && rows[1].x==164 && rows[1].y==46);
    assert(shown("Test Leaf (5)") || shown("* Test Leaf (5)"));
    assert(shown("Name:") && shown("Name:")->x==8 && shown("Name:")->y==174);
}

int main(int argc,char **argv){
    int i,before;unsigned long text_bytes,picture_bytes;const drawn_t *t;
    assert(argc==2);folder=argv[1];aw_ledger_on=0;
    for(i=0;i<256;i++)keyshift[i]=i>='a' && i<='z'?i-'a'+'A':i;
    sv.active=1;svs.maxclients=1;cmd_source=src_command;
    memset(&aw_state,0,sizeof(aw_state));
    aw_inventory_made_item=AW_MadeItemAt;
    AW_AlchemyInit();
    aw_alchemy_item_picture=picture;aw_alchemy_frame=frame;   /* as aw_debug.c sets them */
    assert(aw_alchemy_layout.name && !strcmp(aw_alchemy_layout.name,"aw_alchemy_layout") &&
           !strcmp(aw_alchemy_layout.string,"0") && aw_alchemy_layout.archive);   /* text by default, saved */
    assert(AW_ItemAdd(&aw_state,"ingred_test_01",3) && AW_ItemAdd(&aw_state,"ingred_test_02",5));
    assert(AW_ItemAdd(&aw_state,"apparatus_test_mortar",1) && AW_ItemAdd(&aw_state,"apparatus_test_calc",1));

    /* THE TEXT LAYOUT, the default: lines as before, no box of its own, no picture slot */
    aw_alchemy_layout.value=0;
    open_window();text_bytes=open_bytes();
    assert(strstr(console,"bytes while open (the pictures in the inventory's row slots)"));
    draw();
    assert(!nframes && !npictures && nboxes==3);
    assert((t=shown("Test Mortar (1.0)")) && t->x==12 && t->y==30);
    assert((t=shown("Test Calcinator (1.2)")) && t->x==12 && t->y==46);
    assert((t=shown("1  -")) && t->x==12 && t->y==70);
    shared_checks();
    assert(status_has("  layout: text\n"));
    AW_WorldUIClose();assert(!AW_AlchemyActive());

    /* THE PICTURE LAYOUT: the boxes, the apparatus' pictures (the mortar, the calcinator), the empty ones empty */
    aw_alchemy_layout.value=1;loads=0;
    open_window();picture_bytes=open_bytes();
    assert(strstr(console,"the picture layout (the list's pictures in the inventory's row slots, the 8 boxes' in "));
    assert(picture_bytes>=text_bytes+8*sizeof(aw_icon_t));
    draw();
    left_column_checks();shared_checks();
    assert(npictures==2 && loads==2);
    assert((t=picture_at(10,31)) && !strcmp(t->value,"apparatus_test_mortar"));
    assert(!picture_at(47,31) && !picture_at(121,31));                     /* no alembic, no retort: empty */
    assert((t=picture_at(84,31)) && !strcmp(t->value,"apparatus_test_calc"));
    for(i=0;i<4;i++)assert(!picture_at(10+37*i,74));                       /* the slots empty */
    corner_shown("1",9,30);corner_shown("1.2",83,30);                     /* the qualities */
    assert((t=shown("Apparatus")) && t->x==9 && t->y==23);
    assert((t=shown("Ingredients")) && t->x==9 && t->y==66);
    assert(!shown("Test Mortar (1.0)") && !shown("1  -"));
    assert(status_has("  layout: pictures, the boxes apparatus_test_mortar - apparatus_test_calc -; - - - -\n"));

    /* two ingredients by the list's keys: their pictures and counts in the first two slots */
    key(K_ENTER);key('s');key('e');
    draw();
    left_column_checks();
    assert(npictures==4 && loads==4);
    assert((t=picture_at(10,74)) && !strcmp(t->value,"ingred_test_02"));
    assert((t=picture_at(47,74)) && !strcmp(t->value,"ingred_test_01"));
    assert(!picture_at(84,74) && !picture_at(121,74));
    corner_shown("5",9,73);corner_shown("3",46,73);
    {int effects=0;for(i=0;i<ntexts;i++)if(!strncmp(texts[i].value,"Restore Fatigue ",16)){
        assert(texts[i].x==13 && texts[i].y>=117 && texts[i].y+texts[i].h<=165);effects++;}
     assert(effects==1 && shown("Effects") && shown("Effects")->y==109);}
    assert(status_has("; ingred_test_02 ingred_test_01 - -\n"));
    /* drawn again: the same slots, nothing read again */
    before=loads;draw();assert(loads==before && npictures==4);

    /* the mouse: a click between two boxes or on an apparatus box changes nothing; on a slot's box it takes it out */
    click(44,90);click(26,46);
    assert(status_has("  slot 1: Test Leaf\n") && status_has("  slot 2: Test Root\n"));
    click(9+37+17,73+17);
    assert(status_has("  slot 1: Test Leaf\n") && status_has("  slot 2: -\n"));
    draw();assert(!picture_at(47,74) && picture_at(10,74));
    click(9+17,73+17);assert(status_has("  slot 1: -\n"));

    /* Create in the picture layout: the counts follow; the made potion's picture is its bottle's */
    run("alchemy","add","ingred_test_01");run("alchemy","add","ingred_test_02");
    run("alchemy","name","Tonic");roll=0;run("alchemy","create","1");
    assert(strstr(console,"DIAGNOSTIC alchemy made 1.") && made_count==1);
    draw();corner_shown("2",9,73);corner_shown("4",46,73);
    assert((t=picture_at(10,74)) && !strcmp(t->value,"ingred_test_01"));
    assert(aw_worldui_icon_id && !strcmp(aw_worldui_icon_id("aw_made_0"),made[0].base));
    assert(!strcmp(made[0].base,"p_test_b") || !strcmp(made[0].base,"p_test_s"));
    assert(!strcmp(aw_worldui_icon_id("ingred_test_01"),"ingred_test_01"));

    /* switched while open: the text layout's lines at once, the boxes back with their slots kept */
    aw_alchemy_layout.value=0;draw();assert(!nframes && !npictures && shown("1  Test Root"));
    aw_alchemy_layout.value=1;before=loads;draw();assert(nframes==8 && npictures==4 && loads==before);
    AW_WorldUIClose();assert(!AW_AlchemyActive());

    /* opened in the text layout and switched to the pictures while open: the slots then, the apparatus' found */
    aw_alchemy_layout.value=0;open_window();assert(open_bytes()==text_bytes);
    aw_alchemy_layout.value=1;draw();
    assert(nframes==8 && (t=picture_at(10,31)) && !strcmp(t->value,"apparatus_test_mortar"));
    AW_WorldUIClose();assert(!AW_AlchemyActive());

    /* without the engine's picture part (an image without it): the boxes empty, no slot held */
    aw_alchemy_item_picture=NULL;open_window();assert(open_bytes()==text_bytes);
    draw();assert(nframes==8 && !npictures);
    assert(status_has("  layout: pictures, no picture slots; the boxes - - - -; - - - -\n"));
    AW_WorldUIClose();assert(!AW_AlchemyActive());

    printf("aga_alchemy_layout_test: text layout %lu bytes while open, picture layout %lu (+%lu: %d picture slots of "
           "%lu bytes and the apparatus' rows; this host)\n",text_bytes,picture_bytes,picture_bytes-text_bytes,8,
           (unsigned long)sizeof(aw_icon_t));
    return 0;
}
