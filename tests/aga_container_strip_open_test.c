/* SPDX-License-Identifier: GPL-3.0-only
 * CONTAINER-STRIP-TAKE-STALL-59: the real strip (aw_cstrip.c) over the real focus table, item table and world change
 * list, opened both ways: E on the aimed container (AW_InventoryUse) and the console (aw_placed container REF open,
 * AW_ContainerCommand). Both reach the same open with the same container, owner and contents; takes, a put, Take All
 * and Esc then behave the same. The container's data is read once when the strip opens and never again while it is
 * open (before, every take read focus.awf five more times and could hold the frame for seconds on a busy disk); it is
 * released on close. The whole screen is copied out only for a few frames after a change
 * (CONTAINER-STRIP-REDRAW-COST-59). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_cstrip.h"
#include "aw_icons.h"
#include <assert.h>
#include <stdarg.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world,world2;
char *pr_strings;
static char strings[16];
static byte focus_file[8+12+96+28+60+36],item_file[8+2*512];
static const char hud_text[]="iMaxActivateDist 192\nsWeight Weight\nsValue Value\nsTake Take\n";
#define CHEST 500u
static int notices,focus_opens;
/* CONTAINER-STRIP-OPEN-MANY-KINDS-61: the item table with MANY more kinds (misc_k00.. between the inkwell and the
 * quill, in the file's order), served instead of item_file while many_items is set */
#define MANY 40
static byte many_file[8+(MANY+2)*512];static int many_items,item_search_opens,item_pass_opens;
/* PLANT-PICK-DIRECT-DEFAULT-69: the strip's init also registers the plant pick's setting and sets its hooks (the pick
 * sound, the room's hide); the chest here is no plant, so neither runs */
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
void S_LocalSound(char *name){(void)name;assert(0);}
int ChimRoom_Hide(unsigned reference,int hide){(void)reference;(void)hide;assert(0);return 0;}
/* the engine pieces the strip and the take reach */
keydest_t key_dest;viddef_t vid;refdef_t r_refdef;int scr_copyeverything;
int (*aw_cstrip_mouse)(int dx,int dy);int (*aw_cstrip_key)(int key);void (*aw_cstrip_draw)(void);int (*aw_cstrip_open_now)(void);
static char console[256];
void Con_Printf(char *format,...){va_list a;va_start(a,format);vsnprintf(console,sizeof(console),format,a);va_end(a);}
void Con_DPrintf(char *format,...){(void)format;}
char *va(char *format,...){static char s[64];va_list a;va_start(a,format);vsnprintf(s,sizeof(s),format,a);va_end(a);return s;}
double Sys_FloatTime(void){return 0;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){(void)e;(void)field;return NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
static int serve(const void *data,int size,FILE **file){
    *file=tmpfile();assert(*file);assert(fwrite(data,1,size,*file)==(size_t)size);rewind(*file);return size;
}
/* TRADEHOUSE-LONG-FRAME-59: the binary searches open their file with a small buffer (aw_fopenbuf.c), every other open
 * with the default; the setting never outlives the open */
extern int com_fopen_buffer;
static int focus_small_opens;
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf")){
        assert(com_fopen_buffer==0 || com_fopen_buffer==256);
        focus_small_opens+=com_fopen_buffer==256;
        focus_opens++;return serve(focus_file,sizeof(focus_file),file);
    }
    /* the searches open it small (512); the one pass over it for many kinds (AW_InventoryCarried) with the default */
    if(!strcmp(name,"inventory/items.awi")){
        assert(com_fopen_buffer==512 || com_fopen_buffer==0);
        if(com_fopen_buffer==512)item_search_opens++;else item_pass_opens++;
        return many_items?serve(many_file,sizeof(many_file),file):serve(item_file,sizeof(item_file),file);
    }
    assert(com_fopen_buffer==0);
    if(!strcmp(name,"gfx/hud-settings.txt"))return serve(hud_text,sizeof(hud_text)-1,file);
    return -1;
}
int AW_WorldToSource(const char *name,const float *local,float *out){(void)name;(void)local;(void)out;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_ObjectTake(unsigned reference,int stolen){(void)reference;(void)stolen;assert(0);return 0;}
int AW_ObjectLockLevel(unsigned reference,int original){(void)reference;return original;}
int ChimRoom_Has(unsigned reference){(void)reference;return 0;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;notices++;}
static char subtitle[128],subtitle_speaker[80];   /* the last line said under the view (a refusal), and who says it */
void AW_UISubtitle(const char *speaker,const char *text,double duration){
    (void)duration;snprintf(subtitle,sizeof(subtitle),"%s",text?text:"");
    snprintf(subtitle_speaker,sizeof(subtitle_speaker),"%s",speaker?speaker:"");
}
void AW_CombatEquipmentChanged(void){}
void IN_AWClearButtons(void){}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
/* INVENTORY-BROWSER-ARROWS-66: the fills land in a 320 x 200 picture, so the page arrows are checked by pixels */
static unsigned char picture[200][320];
void AW_UIFill(int x,int y,int w,int h,int c){
    int i,j;
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++)if(i>=0 && i<320 && j>=0 && j<200)picture[j][i]=(unsigned char)c;
}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UIText(int x,int y,const char *s,int c){(void)x;(void)y;(void)s;(void)c;}
/* LOOT-WINDOW-LAYOUT-60: where the Inventory side's name was drawn (the side names' row), and the title beside it */
static int names_box[4],title_box[4];static char title_text[80];
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){
    (void)c;
    if(s && !strcmp(s,"Inventory")){names_box[0]=x;names_box[1]=y;names_box[2]=w;names_box[3]=h;}
    else if(s){title_box[0]=x;title_box[1]=y;title_box[2]=w;title_box[3]=h;snprintf(title_text,sizeof(title_text),"%s",s);}
}
/* about the game's small font (book12: "Inventory" 46 pixels, "Take All" 39, "Dispose of Corpse" 84; its widest letter,
 * the capital W, 11) */
int AW_UIWidth(const char *s){int w=0;for(;*s;s++)w+=*s=='W'?11:5;return w;}
/* LOOT-WINDOW-LAYOUT-60: the name, properties and key lines in the console font; every character drawn inside the
 * screen (and the strip's frame), none past it */
static int console_chars,console_red,console_w=8,console_h=8;
/* CORPSE-DISPOSE-MISSING-65: the key line's characters read back (CAPTURE_Y, from CAPTURE_LEFT) and how far right the
 * name and properties rows (TEXT_ROW) reach */
static int capture_y=-1,capture_left,text_row[2]={-1,-1},right_of_text;static char captured[64];
int AW_ConsoleCharWidth(void){return console_w;}
int AW_ConsoleCharHeight(void){return console_h;}
void AW_ConsoleCharacter(int x,int y,int c){
    assert(x>=0 && x+console_w<=(int)vid.width && y>=0 && y+console_h<=(int)vid.height-4);console_chars++;
    if(y==capture_y && (x-capture_left)/8>=0 && (x-capture_left)/8<(int)sizeof(captured)-1)captured[(x-capture_left)/8]=(char)c;
    if((y==text_row[0] || y==text_row[1]) && x+8>right_of_text)right_of_text=x+8;
}
void AW_ConsoleCharacterRed(int x,int y,int c,int red){AW_ConsoleCharacter(x,y,c);(void)red;console_red++;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 1;}
int AW_IconLoad(aw_icon_t *slot,const char *key){(void)slot;(void)key;return 0;}
void AW_IconDraw(const aw_icon_t *icon,int x,int y){(void)icon;(void)x;(void)y;}
int AW_SceneNameLabelsAmiWind(void){return 1;}
/* CORPSE-DISPOSE-MISSING-65: where the Dispose of Corpse button was drawn; LOOT-WINDOW-LAYOUT-60: every button drawn,
 * its label and rectangle, each inside the screen */
static int dispose_button[4],dispose_buttons;
static struct {char label[24];int r[4];} drawn[8];static int drawn_count;
void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour){
    (void)lit;(void)colour;
    assert(x>=0 && y>=0 && x+w<=(int)vid.width && y+h<=(int)vid.height);
    if(drawn_count<8){
        snprintf(drawn[drawn_count].label,sizeof(drawn[0].label),"%s",text?text:"");
        drawn[drawn_count].r[0]=x;drawn[drawn_count].r[1]=y;drawn[drawn_count].r[2]=w;drawn[drawn_count].r[3]=h;drawn_count++;
    }
    if(text && !strcmp(text,"Dispose of Corpse")){
        dispose_button[0]=x;dispose_button[1]=y;dispose_button[2]=w;dispose_button[3]=h;dispose_buttons++;
    }
}
/* the rectangle the button LABEL was drawn at, NULL when it was not */
static const int *drawn_at(const char *label){
    int i;
    for(i=0;i<drawn_count;i++)if(!strcmp(drawn[i].label,label))return drawn[i].r;
    return NULL;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the held keys a click reads (Ctrl one, Shift the stack) */
qboolean keydown[256];
/* the game's words of the count box and of Dispose of Corpse, in one read of levelup/settings.txt (aw_levelup.c);
 * GAME_WORDS 0: an image without them (the strip's own English) */
#define FAIL_WORD "The fixture's body must stay."
static int game_reads,game_words=1;
int AW_LevelupGameRead(const char *const *text_keys,int ntexts,char *texts,int text_size,
                       const char *const *value_names,int nvalues,float *values,unsigned char *found){
    static const char *const known[3][2]={{"sTake","Take"},{"sDisposeofCorpse","Dispose of Corpse"},
                                          {"sDisposeCorpseFail",FAIL_WORD}};
    int i,k,got=0;
    (void)value_names;(void)values;(void)found;assert(nvalues==0);
    game_reads++;
    if(!game_words)return -1;
    for(i=0;i<ntexts;i++){
        texts[i*text_size]=0;
        for(k=0;k<3;k++)if(!strcmp(text_keys[i],known[k][0])){snprintf(texts+i*text_size,(size_t)text_size,"%s",known[k][1]);got++;}
    }
    return got;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the world UI's count box over the strip (aw_worldui.c; its own rules run in
 * tests/aga_worldui_test.c count_box_over): what it was opened with; every key is its own while open, Esc its Cancel;
 * box_ok is its OK with a count (closed first, then the strip's answer, as count_box_ok) */
static struct {int open,max,opens,draws,keys;char label[32],item[64];void (*ok)(int count);} box;
int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count)){
    if(box.open || !ok || max<2 || !item)return 0;
    box.open=1;box.max=max;box.ok=ok;box.opens++;
    snprintf(box.label,sizeof(box.label),"%s",label?label:"");snprintf(box.item,sizeof(box.item),"%s",item);
    return 1;
}
int AW_WorldUICountBoxOverKey(int key,int x,int y){(void)x;(void)y;if(!box.open)return 0;box.keys++;if(key==K_ESCAPE)box.open=0;return 1;}
void AW_WorldUICountBoxOverPointer(int x,int y,int held){(void)x;(void)y;(void)held;}
int AW_WorldUICountBoxOverDraw(void){if(!box.open)return 0;box.draws++;return 1;}
void AW_WorldUICountBoxOverClose(void){box.open=0;}
static void box_ok(int count){void (*ok)(int count)=box.ok;assert(box.open);box.open=0;ok(count);}
/* DIALOGUE-COMPANION-SHARE-MISSING-68: the share's load bar, its small numbers and its closing question's lines */
static int bars,question_lines,bar_box[4];
void AW_UIBar(int x,int y,int w,int h,int color,float fraction){
    bar_box[0]=x;bar_box[1]=y;bar_box[2]=w;bar_box[3]=h;assert(color==1 && fraction>=0);bars++;
}
void AW_SmallStringColor(int x,int y,int w,const char *s,int c){(void)x;(void)y;(void)w;(void)s;(void)c;}
int AW_UIHeight(void){return 8;}
const char *AW_UILine(const char *s,int w,char *out,int size){
    int n=(int)strlen(s),cut=w/6<size-1?w/6:size-1;(void)w;
    if(n<=cut){strcpy(out,s);return s+n;}
    memcpy(out,s,(size_t)cut);out[cut]=0;return s+cut;
}
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *s,int most){(void)x;(void)y;(void)w;(void)h;(void)s;question_lines+=most;}
static int worldui_active;
int AW_WorldUIActive(void){return worldui_active;}
/* the game's words of the share (levelup/settings.txt): none in this fixture, the engine's English is used */
int AW_LevelupGameText(const char *key,char *out,int size){(void)key;if(size>0)out[0]=0;return 0;}
int AW_IconLoadItem(aw_icon_t *slot,const char *id){(void)slot;(void)id;return 0;}
void AW_IconDrawFit(const aw_icon_t *icon,int x,int y,int slot_w,int slot_h,int colour){(void)icon;(void)x;(void)y;(void)slot_w;(void)slot_h;(void)colour;}
void ED_Free(edict_t *e){(void)e;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;assert(0);}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
/* the console's arguments */
static int argc;static char *argv[8];
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?argv[i]:"";}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
/* One room (cell 763), one owned container: "Basket" 20 map units ahead of the eye, owner arrille, holding 3 misc_quill
 * and 2 misc_inkwell; the item table knows both. */
static void tables(void){
    byte *row=focus_file+8+12,*t,*it;
    memset(focus_file,0,sizeof(focus_file));memset(item_file,0,sizeof(item_file));
    memcpy(focus_file,"AWF3",4);put32(focus_file+4,1);
    put32(focus_file+8,763);put32(focus_file+12,0);put32(focus_file+16,1);
    row[0]='C';row[1]=1;row[2]=1|4;row[3]=0;put32(row+4,CHEST);
    put32(row+8,80);put32(row+12,0);put32(row+16,116);memcpy(row+28,"Basket",6);
    t=row+96;memcpy(t,"AWO1",4);put32(t+4,1);put32(t+8,CHEST);put32(t+16,8);memcpy(t+20,"arrille",8);
    t+=28;memcpy(t,"AWC1",4);put32(t+4,1);put32(t+8,CHEST);put32(t+12,0);t[16]=2;t[17]=0;t[18]=t[19]=0;
    put32(t+20,2);memcpy(t+24,"misc_inkwell",12);put32(t+24+32,2);memcpy(t+60,"misc_quill",10);put32(t+60+32,3);
    memcpy(item_file,"AWI2",4);put32(item_file+4,2);
    it=item_file+8;memcpy(it,"misc_inkwell",12);memcpy(it+64,"Inkwell",7);put32(it+160,AW_INV_MISC);put32(it+168,1);
    it+=512;memcpy(it,"misc_quill",10);memcpy(it+64,"Quill Pen",9);put32(it+160,AW_INV_MISC);put32(it+168,1);
}
static void level(void){
    static model_t *next;
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(entities,0,sizeof(entities));
    pr_strings=strings;sv.active=1;sv.num_edicts=2;strcpy(sv.name,"seyda_arrille");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;entities[1].v.origin[2]=16;entities[1].v.view_ofs[2]=13;
    next=next==&world?&world2:&world;
    world.entities=world2.entities="{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"763\"\n}\n";
    sv.worldmodel=next;cls.state=ca_connected;key_dest=key_game;notices=0;
}
static void console_open(void){
    static char a0[]="aw_placed",a1[]="container",a2[]="500",a3[]="open";
    argc=4;argv[0]=a0;argv[1]=a1;argv[2]=a2;argv[3]=a3;
    AW_ContainerCommand();
}
/* One run: open (E or the console), take 2 quills, put 1 back, Take All, Esc. Returns the ledger's stolen quills. */
static void run(int by_console){
    unsigned long reads;int frames;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    assert(!AW_CStripActive());
    if(by_console)console_open();else assert(AW_InventoryUse());
    assert(AW_CStripActive());
    assert(aw_cstrip_open_now && aw_cstrip_open_now());
    reads=AW_ContainerFileReads();
    /* LOOT-WINDOW-LAYOUT-60 / -ITEM-PROPERTIES-60: the owned basket's selected entry in red, its properties and the
     * key help in the console font, all inside the screen (the stubs check every character) */
    console_chars=console_red=0;aw_cstrip_draw();assert(console_red>0 && console_chars>console_red);
    /* a take: the selected entry is the first (misc_inkwell); move to the quill, take one, then one more */
    assert(aw_cstrip_key('d') && aw_cstrip_key('e') && aw_cstrip_key('e'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2 && AW_ContainerCount(CHEST,"misc_quill")==1);
    assert(AW_LedgerStolenCount(&aw_ledger,"misc_quill","arrille",0)==2 && notices==2);
    /* the other side, put one back: no stolen pair added */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('e'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1 && AW_ContainerCount(CHEST,"misc_quill")==2);
    /* back, Take All: both kinds */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('t'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==3 && AW_StateGet(&aw_state,AW_ITEM,"misc_inkwell")==2);
    assert(AW_ContainerCount(CHEST,"misc_quill")==0 && AW_LedgerStolenCount(&aw_ledger,"misc_inkwell","arrille",0)==2);
    /* none of that read the container's data again */
    assert(AW_ContainerFileReads()==reads);
    /* redraw: a few frames copy the whole screen after a change, then only the view */
    console_chars=console_red=0;
    for(frames=0;frames<10;frames++){scr_copyeverything=0;aw_cstrip_draw();if(!scr_copyeverything)break;}
    assert(console_chars>0);   /* the emptied side's line and the key help, in the console font */
    assert(frames>0 && frames<=3 && !AW_CStripDirty());
    scr_copyeverything=0;aw_cstrip_draw();assert(!scr_copyeverything);
    assert(aw_cstrip_key('a') && AW_CStripDirty());
    /* Esc closes and releases the held data: a count now reads the file again */
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    reads=AW_ContainerFileReads();
    assert(AW_ContainerCount(CHEST,"misc_quill")==0 && AW_ContainerFileReads()==reads+1);
    /* the contents stay on the world change list: a new map reads the data again with the deltas */
    level();assert(AW_ContainerCount(CHEST,"misc_quill")==0 && AW_ContainerCount(CHEST,"misc_inkwell")==0);
}
/* INVENTORY-BROWSER-ARROWS-66: the page arrows are the race page's triangles, read back from the picture. At 320 x 200
 * the strip's cells start at y 122 (8 in view from x 12), so the 7 x 13 arrow boxes sit at (4,132) and (300,132):
 * the tip column of a left arrow is x 4, its base x 10; the stub colours are (r+g+b)&255: gold 54, greyed 221 and the
 * race page's highlight 133, the line above the box. Shown: the inventory side, MANY entries, the last one selected. */
#define AX_LEFT 4
#define AX_RIGHT 300
#define AY 132
enum {GOLD=(223+199+144)&255,GREYED=(84+76+61)&255,LIT=(54+47+32)&255};
static int arrow_colour(int x){return picture[AY+6][x+3];}   /* the middle line, half way from tip to base */
static int arrow_lit(int x){return picture[AY-1][x]==LIT && picture[AY+13][x+6]==LIT;}
static void draw_picture(void){memset(picture,0,sizeof(picture));aw_cstrip_draw();}
static void pointer_to(int x,int y){static int at_x=160,at_y=160;aw_cstrip_mouse(x-at_x,y-at_y);at_x=x;at_y=y;}
static void page_arrows(void){
    const aw_cstrip_list_t *l=AW_CStripList();int i;
    /* the last page (the first draw sets the cells in view): right greyed (no more that way, although 'd' was the last
     * key), left gold and not lit */
    draw_picture();
    assert(l->side==AW_CSTRIP_INVENTORY && l->selected[1]==MANY-1 && l->first[1]==MANY-8 && l->columns==8);
    assert(arrow_colour(AX_RIGHT)==GREYED && arrow_colour(AX_LEFT)==GOLD && !arrow_lit(AX_LEFT) && !arrow_lit(AX_RIGHT));
    /* the triangle's shape: the left one's tip a single pixel at x 4, its base 13 lines at x 10 */
    assert(picture[AY+6][AX_LEFT]==GOLD && picture[AY+5][AX_LEFT]!=GOLD && picture[AY+7][AX_LEFT]!=GOLD);
    for(i=0;i<13;i++)assert(picture[AY+i][AX_LEFT+6]==GOLD);
    assert(picture[AY+6][AX_RIGHT+6]==GREYED && picture[AY][AX_RIGHT]==GREYED);   /* right: tip at 306, base at 300 */
    /* the pointer on the left arrow lights it */
    pointer_to(AX_LEFT+3,AY+6);draw_picture();
    assert(arrow_lit(AX_LEFT) && arrow_colour(AX_LEFT)==GOLD && arrow_colour(AX_RIGHT)==GREYED);
    /* a click pages back by the cells in view; both arrows usable then */
    assert(aw_cstrip_key(K_MOUSE1) && l->selected[1]==MANY-9 && l->first[1]==MANY-9);
    draw_picture();assert(arrow_colour(AX_LEFT)==GOLD && arrow_colour(AX_RIGHT)==GOLD && arrow_lit(AX_LEFT));
    /* back to the first page: left greyed, and a click on it does nothing */
    for(i=0;i<8;i++)assert(aw_cstrip_key(K_PGUP));
    assert(l->first[1]==0 && l->selected[1]==0);
    draw_picture();assert(arrow_colour(AX_LEFT)==GREYED && !arrow_lit(AX_LEFT) && arrow_colour(AX_RIGHT)==GOLD);
    assert(aw_cstrip_key(K_MOUSE1) && l->first[1]==0 && l->selected[1]==0);
    /* a key that moves right lights the right arrow for a moment (the stub's clock stands still) */
    pointer_to(160,160);assert(aw_cstrip_key('d') && l->selected[1]==1);
    draw_picture();assert(arrow_lit(AX_RIGHT) && arrow_colour(AX_RIGHT)==GOLD && !arrow_lit(AX_LEFT));
    /* the pointer on the right arrow and a click: the next page */
    pointer_to(AX_RIGHT+3,AY+6);assert(aw_cstrip_key(K_MOUSE1) && l->selected[1]==9 && l->first[1]==2);
    pointer_to(160,160);
}
/* CONTAINER-STRIP-OPEN-MANY-KINDS-61: with MANY kinds carried the strip names its inventory side from one pass over the
 * item file (as the inventory window does), never one search per kind (415 kinds held a body's open 10.3 s on FS-UAE);
 * a take then names both sides from the open list without any read. The kinds keep the item table's order. */
static void many_kinds(void){
    byte *it;int i,searches,passes;char id[16],name[16];
    memset(many_file,0,sizeof(many_file));memcpy(many_file,"AWI2",4);put32(many_file+4,MANY+2);
    it=many_file+8;memcpy(it,"misc_inkwell",12);memcpy(it+64,"Inkwell",7);put32(it+160,AW_INV_MISC);put32(it+168,1);
    for(i=0;i<MANY;i++){
        it+=512;snprintf(id,sizeof(id),"misc_k%02d",i);snprintf(name,sizeof(name),"Kind %02d",i);
        memcpy(it,id,strlen(id));memcpy(it+64,name,strlen(name));put32(it+160,AW_INV_MISC);put32(it+168,1);
    }
    it+=512;memcpy(it,"misc_quill",10);memcpy(it+64,"Quill Pen",9);put32(it+160,AW_INV_MISC);put32(it+168,1);
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();many_items=1;
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    /* carried in the reverse of the file's order, so the pass meets them sorted, the strip lists them as carried */
    for(i=MANY-1;i>=0;i--){snprintf(id,sizeof(id),"misc_k%02d",i);assert(AW_ItemAdd(&aw_state,id,i+1));}
    assert(AW_ItemAdd(&aw_state,"misc_ghost",1));   /* no catalogue row: left out of the strip, as before */
    searches=item_search_opens;passes=item_pass_opens;
    assert(AW_InventoryUse() && AW_CStripActive());
    assert(item_pass_opens==passes+1);        /* the one pass */
    assert(item_search_opens<=searches+1);    /* at most one small open, for the kinds the pass did not name */
    assert(aw_cstrip_key(K_TAB));
    for(i=0;i<MANY;i++){
        const aw_cstrip_entry_t *e=AW_CStripSelected(AW_CStripList());
        snprintf(id,sizeof(id),"misc_k%02d",MANY-1-i);snprintf(name,sizeof(name),"Kind %02d",MANY-1-i);
        assert(e && !strcmp(e->id,id) && !strcmp(e->name,name) && e->count==MANY-i);
        assert(aw_cstrip_key('d') || i==MANY-1);
    }
    assert(AW_CStripList()->count[AW_CSTRIP_INVENTORY]==MANY);
    page_arrows();
    /* a take from the basket: both sides named again from the open list, no second pass (the take's own record read
     * and the uncatalogued kind may search) */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('e'));
    assert(AW_CStripList()->count[AW_CSTRIP_INVENTORY]==MANY+1);
    assert(item_pass_opens==passes+1);
    {const aw_cstrip_list_t *l=AW_CStripList();assert(!strcmp(l->row[AW_CSTRIP_INVENTORY][MANY].name,"Inkwell"));
     assert(!strcmp(l->row[AW_CSTRIP_INVENTORY][0].name,"Kind 39"));}
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    many_items=0;AW_LedgerClear(&aw_ledger);
}
/* ROOM-OBJECTS-MISSING-62: an ash urn (urn_ash00, 7.1 map units half-height about its reference point) whose point is
 * 7 units under the crosshair line: the reference point test alone refuses it; aimed at its top half, the view ray
 * meets its placement box (the room's drawn box, chim_room.c ChimRoom_RayRef) and E opens it. */
static const float urn_mins[3]={13,-7,14.9f},urn_maxs[3]={27,7,29.1f};
static float fake_room_ray(unsigned reference,const float *eye,const float *dir){
    float lo=0,hi=1e30f,a,b,t;int j;
    if(reference!=CHEST)return -1;
    for(j=0;j<3;j++){
        if(dir[j]>-1e-5f && dir[j]<1e-5f){if(eye[j]<urn_mins[j] || eye[j]>urn_maxs[j])return -1;continue;}
        a=(urn_mins[j]-eye[j])/dir[j];b=(urn_maxs[j]-eye[j])/dir[j];if(a>b){t=a;a=b;b=t;}
        if(a>lo)lo=a;if(b<hi)hi=b;if(lo>hi)return -1;
    }
    return lo;
}
static void urn_aim(void){
    byte *row=focus_file+8+12;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();
    put32(row+16,88);           /* the urn's point at map z 22, the eye at 29 */
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    level();aw_room_ray=NULL;
    assert(!AW_InventoryUse() && !AW_CStripActive());     /* the point test alone: 7 units off the line, refused */
    level();aw_room_ray=fake_room_ray;
    assert(AW_InventoryUse() && AW_CStripActive());       /* the box: its top half is under the crosshair */
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    aw_room_ray=NULL;AW_LedgerClear(&aw_ledger);
}
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): the real strip as Companion Share over a companion's side given by
 * its hooks (aw_mwhost.c in the game: the actor record and the minimumprofit local; here a fake Calvus Horatius with
 * his contract's 250 gold, profit 0). Asked for from the talk window it opens on the next frame in play (not while a
 * world window is up); a take and a give move between his side and the player's inventory and keep the profit as
 * companionitemmodel.cpp does; the load bar stands where Take All does (a click there takes nothing); Escape with the
 * profit below 0 asks the game's question first: Escape or the second button go back, the first closes; with the profit
 * at 0 or more, or without a profit kept (the pack rat), Escape closes at once; his going (killed, gone) closes it; a
 * new map drops a share still asked for. Before v0.0.70 there was no share (none of this existed). */
#define CALVUS 900u
static int fake_gold,fake_quills,fake_profit,fake_has_profit,fake_here,fake_moves;
static int fake_items(unsigned reference,aw_cstrip_entry_t *out,int max){
    int n=0;
    if(reference!=CALVUS)return -1;
    if(fake_gold>0 && n<max){strcpy(out[n].id,"gold_001");out[n].name[0]=0;out[n].count=fake_gold;n++;}
    if(fake_quills>0 && n<max){strcpy(out[n].id,"misc_quill");out[n].name[0]=0;out[n].count=fake_quills;n++;}
    return n;
}
static int fake_move(unsigned reference,const char *id,int count,int put,const char **why){
    int *have=!strcmp(id,"gold_001")?&fake_gold:!strcmp(id,"misc_quill")?&fake_quills:NULL;
    assert(reference==CALVUS);fake_moves++;
    if(!have){*why="item";return 0;}
    if(put){
        if(AW_StateGet(&aw_state,AW_ITEM,id)<count){*why="carry";return 0;}
        AW_ItemAdd(&aw_state,id,-count);*have+=count;
    }else{
        if(count>*have)count=*have;
        if(count<1){*why="none";return 0;}
        if(!AW_ItemAdd(&aw_state,id,count)){*why="capacity";return 0;}
        *have-=count;
    }
    if(fake_has_profit)fake_profit=AW_CStripProfitAfter(fake_profit,1,count,put);   /* gold and quills: value 1 */
    return count;
}
static int fake_profit_of(unsigned reference,int *value){(void)reference;*value=fake_profit;return fake_has_profit;}
static float fake_load(unsigned reference,float *capacity){(void)reference;*capacity=250;return (float)fake_quills*.5f;}
static int fake_here_of(unsigned reference){return reference==CALVUS && fake_here;}
static void share(void){
    const aw_cstrip_list_t *l;int moves;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    aw_cstrip_share.items=fake_items;aw_cstrip_share.move=fake_move;aw_cstrip_share.profit=fake_profit_of;
    aw_cstrip_share.load=fake_load;aw_cstrip_share.here=fake_here_of;
    fake_gold=250;fake_quills=0;fake_profit=0;fake_has_profit=1;fake_here=1;
    assert(AW_ItemAdd(&aw_state,"misc_quill",2));
    /* asked for by the talk window: not while a world window has the screen, then on the next frame in play */
    AW_CStripShareLater(CALVUS,"Calvus Horatius");
    worldui_active=1;aw_cstrip_draw();assert(!AW_CStripActive());
    worldui_active=0;bars=0;aw_cstrip_draw();assert(AW_CStripActive() && AW_CStripShareActive());
    l=AW_CStripList();
    assert(l->count[AW_CSTRIP_CONTAINER]==1 && !strcmp(l->row[0][0].id,"gold_001") && l->row[0][0].count==250);
    assert(l->count[AW_CSTRIP_INVENTORY]==1 && !strcmp(l->row[1][0].id,"misc_quill"));
    aw_cstrip_draw();assert(bars>0);                          /* his load on the burden bar */
    /* take one gold: his side and the player's change, the profit is -1; no theft (nothing stolen on the list) */
    assert(aw_cstrip_key('e') && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==1 && fake_gold==249 && fake_profit==-1);
    assert(!AW_LedgerStolenCount(&aw_ledger,"gold_001","Calvus Horatius",0));
    /* the other side, give a quill: the profit back to 0 */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('e'));
    assert(fake_quills==1 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1 && fake_profit==0);
    /* back, the gold's stack: the profit -249; Take All's place is the bar: a click there moves nothing */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('q') && fake_gold==0 && fake_profit==-249);
    moves=fake_moves;
    {aw_cstrip_layout_t o;AW_CStripLayout(320,200,200,8,8,&o);pointer_to(320-8-2*56-4+10,o.title_y+4);}
    assert(aw_cstrip_key(K_MOUSE1) && fake_moves==moves && AW_CStripActive());
    /* Escape asks first (the strip stays, the question has the keys); Escape again goes back; the question's default
     * is going back, so Enter keeps the share; Left then Enter (the first button) closes it */
    assert(aw_cstrip_key(K_ESCAPE) && AW_CStripActive());
    question_lines=0;aw_cstrip_draw();assert(question_lines>0);
    assert(aw_cstrip_key('q') && fake_moves==moves && AW_CStripActive());   /* a key the question does not use: nothing */
    question_lines=0;aw_cstrip_draw();assert(question_lines>0);            /* still asking */
    assert(aw_cstrip_key(K_ESCAPE) && AW_CStripActive());
    question_lines=0;aw_cstrip_draw();assert(question_lines==0);   /* gone: back to the share */
    assert(aw_cstrip_key(K_ESCAPE) && aw_cstrip_key(K_ENTER) && AW_CStripActive());
    assert(aw_cstrip_key(K_ESCAPE) && aw_cstrip_key(K_LEFTARROW) && aw_cstrip_key(K_ENTER) && !AW_CStripActive());
    /* with the profit at 0 Escape closes at once; without a profit kept (the pack rat) too, whatever it reads */
    fake_profit=0;assert(AW_CStripShareOpen(CALVUS,"Calvus Horatius") && aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    fake_has_profit=0;fake_profit=-5;
    assert(AW_CStripShareOpen(CALVUS,"Pack Rat") && aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    /* gone (killed, left): refused, and an open share closes at the next frame */
    fake_here=0;assert(!AW_CStripShareOpen(CALVUS,"Calvus Horatius"));
    fake_here=1;assert(AW_CStripShareOpen(CALVUS,"Calvus Horatius"));fake_here=0;aw_cstrip_draw();assert(!AW_CStripActive());
    /* a share still asked for is dropped by a new map */
    fake_here=1;AW_CStripShareLater(CALVUS,"Calvus Horatius");level();aw_cstrip_draw();assert(!AW_CStripActive());
    aw_cstrip_draw();assert(!AW_CStripActive());
    memset(&aw_cstrip_share,0,sizeof(aw_cstrip_share));
    assert(!AW_CStripShareOpen(CALVUS,"Calvus Horatius"));     /* no hooks (a build without the script host): none */
    AW_LedgerClear(&aw_ledger);
}
static void screen(void){vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;}
/* the strip drawn once with its key line, name and properties rows read back */
static void draw_rows(const aw_cstrip_layout_t *o){
    memset(captured,' ',sizeof(captured)-1);captured[sizeof(captured)-1]=0;
    capture_y=o->keys_y;capture_left=o->left;text_row[0]=o->name_y;text_row[1]=o->props_y;right_of_text=0;dispose_buttons=0;
    drawn_count=0;memset(names_box,0,sizeof(names_box));
    aw_cstrip_draw();
    capture_y=text_row[0]=text_row[1]=-1;
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: a bound quill (its refusal line), for the count box's refusal below */
extern const char *(*aw_inventory_bound_refusal)(const char *id);   /* aw_inventory.c */
static const char *bound_quill(const char *id){return !strcmp(id,"misc_quill")?"A bound quill stays.":NULL;}
/* the entry ID selected on the side shown, by the strip's own keys */
static void select_id(const aw_cstrip_list_t *l,const char *id){
    int i;
    for(i=0;i<l->count[l->side] && strcmp(l->row[l->side][i].id,id);i++);
    assert(i<l->count[l->side]);
    while(l->selected[l->side]<i)assert(aw_cstrip_key('d'));
    while(l->selected[l->side]>i)assert(aw_cstrip_key('a'));
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76 (v0.0.76): a stack taken or put asks how many, as the original's count dialog
 * (OpenMW 0.51 mwgui/container.cpp onItemSelected 86-109, inventorywindow.cpp 337-349, countdialog.cpp: "#{sTake}" over
 * the name, the slider at the whole stack; Ctrl one, Shift the whole stack without it). Enter or a click on the selected
 * cell over a stack opens the count box (the game's sTake over the thing's name, 1 to the stack); the box has every key
 * until its OK or Cancel; OK with N moves N (a take from an owned basket is theft of N, a put none); Cancel nothing; one
 * thing moves at once; a bound thing is refused before any box; E, Q and T keep one, the stack and everything; the
 * strip's close closes the box. The game's words are read once an open. Before: Enter and the click moved one, always. */
static void stacks(void){
    const aw_cstrip_list_t *l;const aw_cstrip_entry_t *e;int reads;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();screen();
    memset(&box,0,sizeof(box));
    assert(AW_InventoryUse() && AW_CStripActive());
    l=AW_CStripList();reads=game_reads;
    /* the inkwells (2, the first entry): Enter asks, nothing moved yet; drawn over the strip; its keys are its own */
    assert(aw_cstrip_key(K_ENTER) && box.open && box.max==2 && !strcmp(box.label,"Take") && !strcmp(box.item,"Inkwell"));
    assert(game_reads==reads+1 && AW_ContainerCount(CHEST,"misc_inkwell")==2 && !AW_StateGet(&aw_state,AW_ITEM,"misc_inkwell"));
    box.draws=0;aw_cstrip_draw();assert(box.draws==1);
    assert(aw_cstrip_key('t') && aw_cstrip_key('e') && AW_ContainerCount(CHEST,"misc_quill")==3 && box.keys==2);
    assert(!AW_StateGet(&aw_state,AW_ITEM,"misc_inkwell"));
    /* Esc: its Cancel, nothing moved, the strip stays */
    assert(aw_cstrip_key(K_ESCAPE) && !box.open && AW_CStripActive() && AW_ContainerCount(CHEST,"misc_inkwell")==2);
    /* the quills (3): OK at 2 takes 2, theft of 2 from the owned basket; the words were read once this open */
    assert(aw_cstrip_key('d') && aw_cstrip_key(K_ENTER) && box.open && box.max==3 && !strcmp(box.item,"Quill Pen"));
    assert(game_reads==reads+1);
    box_ok(2);
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2 && AW_ContainerCount(CHEST,"misc_quill")==1);
    assert(AW_LedgerStolenCount(&aw_ledger,"misc_quill","arrille",0)==2 && AW_CStripActive());
    /* one left: Enter takes it at once, no box */
    assert(aw_cstrip_key(K_ENTER) && !box.open && box.opens==2 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==3);
    /* the mouse on the selected cell (the inkwells again, the first cell: the cells start at 12, 122 at 320 x 200):
     * a click asks as Enter does; Shift takes the whole stack without the box */
    assert(l->selected[AW_CSTRIP_CONTAINER]==0 && !strcmp(AW_CStripSelected(l)->id,"misc_inkwell"));
    pointer_to(12+10,122+10);
    assert(aw_cstrip_key(K_MOUSE1) && box.open && box.max==2 && box.opens==3);
    assert(aw_cstrip_key(K_ESCAPE) && !box.open && AW_ContainerCount(CHEST,"misc_inkwell")==2);
    keydown[K_SHIFT]=1;assert(aw_cstrip_key(K_MOUSE1));keydown[K_SHIFT]=0;
    assert(!box.open && box.opens==3 && AW_StateGet(&aw_state,AW_ITEM,"misc_inkwell")==2 && !AW_ContainerCount(CHEST,"misc_inkwell"));
    /* the other way: the quills (3) put back; a bound quill is refused before any box */
    assert(aw_cstrip_key(K_TAB) && l->side==AW_CSTRIP_INVENTORY);
    select_id(l,"misc_quill");
    e=AW_CStripSelected(l);assert(!strcmp(e->id,"misc_quill") && e->count==3);
    aw_inventory_bound_refusal=bound_quill;subtitle[0]=0;
    assert(aw_cstrip_key(K_ENTER) && !box.open && !strcmp(subtitle,"A bound quill stays.") && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==3);
    aw_inventory_bound_refusal=NULL;
    assert(aw_cstrip_key(K_ENTER) && box.open && box.max==3 && !strcmp(box.label,"Take") && !strcmp(box.item,"Quill Pen"));
    box_ok(2);
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1 && AW_ContainerCount(CHEST,"misc_quill")==2);
    assert(AW_LedgerStolenCount(&aw_ledger,"misc_quill","arrille",0)==3);   /* a put adds no theft */
    /* Ctrl on the selected cell puts one without the box (the selected cell from the list's first in view) */
    select_id(l,"misc_inkwell");
    pointer_to(12+(l->selected[AW_CSTRIP_INVENTORY]-l->first[AW_CSTRIP_INVENTORY])*36+10,122+10);
    keydown[K_CTRL]=1;assert(aw_cstrip_key(K_MOUSE1));keydown[K_CTRL]=0;
    assert(!box.open && AW_StateGet(&aw_state,AW_ITEM,"misc_inkwell")==1 && AW_ContainerCount(CHEST,"misc_inkwell")==1);
    /* the strip closing (a new map) with the box open closes the box; no answer comes */
    assert(aw_cstrip_key(K_TAB) && l->side==AW_CSTRIP_CONTAINER);select_id(l,"misc_quill");
    assert(aw_cstrip_key(K_ENTER) && box.open && box.max==2);   /* the quills in the basket (2) */
    pointer_to(160,160);   /* back where the next part expects it (the strip moves its pointer only while open) */
    level();aw_cstrip_draw();assert(!AW_CStripActive() && !box.open);
    AW_LedgerClear(&aw_ledger);
}
/* CORPSE-DISPOSE-MISSING-65 (v0.0.76): Dispose of Corpse in a dead actor's loot window, as the original's (OpenMW 0.51
 * mwgui/container.cpp onDisposeCorpseButtonClicked 280-342: Take All first, then the body deleted; a Persistent body
 * has no button and is refused with sDisposeCorpseFail). Here a fake body's record (the script host's hooks: its things,
 * their move, whether it may go and its going; aw_mwhost.c in the game, where the actors' list keeps it dead and gone,
 * tests/aga_actors_test.c dispose). The button stands at the name and properties rows' right end, the lines cut before
 * it; the key line names its key (X); a click or the key takes everything as Take All (no theft), closes the window and
 * disposes of the body; a body that must stay shows no button and no key, and the key says the game's refusal with the
 * body and its things left as they were; the host refusing at the dispose says it after the take; a take the player
 * cannot carry keeps the window and the body; a chest is no body (no button, X does nothing); without the hook (a build
 * without the script host) none. Before: no button and no key (the strip had Take All and Close only). */
#define BODY 950u
#define BODY_THINGS 3
#define LONG_ID "misc_a_very_long_name_for_a_test"
static struct {const char *id;int have;} body_things[BODY_THINGS];
static int body_persistent,body_refuses,body_full,body_gone,dispose_calls;
static void body_fill(void){
    body_things[0].id=LONG_ID;body_things[0].have=1;body_things[1].id="gold_001";body_things[1].have=25;
    body_things[2].id="misc_quill";body_things[2].have=3;body_persistent=body_refuses=body_full=body_gone=dispose_calls=0;
}
static int body_items(unsigned reference,aw_cstrip_entry_t *out,int max){
    int n=0,i;
    if(reference!=BODY || body_gone)return -1;
    for(i=0;i<BODY_THINGS && n<max;i++)if(body_things[i].have>0){
        snprintf(out[n].id,sizeof(out[n].id),"%s",body_things[i].id);out[n].name[0]=0;out[n].count=body_things[i].have;n++;
    }
    return n;
}
static int body_move(unsigned reference,const char *id,int count,int put,const char **why){
    int i;
    assert(reference==BODY);
    for(i=0;i<BODY_THINGS && strcmp(body_things[i].id,id);i++);
    if(i==BODY_THINGS){*why="item";return 0;}
    if(put){
        if(AW_StateGet(&aw_state,AW_ITEM,id)<count){*why="carry";return 0;}
        AW_ItemAdd(&aw_state,id,-count);body_things[i].have+=count;return count;
    }
    if(count>body_things[i].have)count=body_things[i].have;
    if(count<1){*why="none";return 0;}
    if((body_full && !strcmp(id,"misc_quill")) || !AW_ItemAdd(&aw_state,id,count)){*why="capacity";return 0;}
    body_things[i].have-=count;return count;
}
static int body_disposable(unsigned reference){return reference==BODY && !body_persistent;}
static int body_dispose(unsigned reference){
    assert(reference==BODY && !AW_CStripActive());   /* the window closed first */
    dispose_calls++;
    if(body_persistent || body_refuses)return -1;
    body_gone=1;return 1;
}
static void body_open_now(void){level();screen();assert(aw_body_open(BODY,"Dead Trader") && AW_CStripActive());}
/* LOOT-WINDOW-LAYOUT-60: the strip's layout at 320 x 200 from the labels' widths, as aw_cstrip.c layout() asks for it
 * (Close, Take All, Dispose of Corpse when WITH_DISPOSE; the side names end after "Inventory") */
static void strip_layout(aw_cstrip_layout_t *o,int with_dispose){
    int label[AW_CSTRIP_BUTTONS];
    label[AW_CSTRIP_CLOSE]=AW_UIWidth("Close");label[AW_CSTRIP_TAKE_ALL]=AW_UIWidth("Take All");
    label[AW_CSTRIP_DISPOSE]=with_dispose?AW_UIWidth("Dispose of Corpse"):0;
    AW_CStripLayoutButtons(320,200,200,8,8,AW_CSTRIP_FRAME+8+AW_CSTRIP_INVENTORY_X+AW_UIWidth("Inventory"),label,o);
}
/* the buttons drawn are the layout's, each label at its own rectangle; the side names in the layout's names row */
static void drawn_as(const aw_cstrip_layout_t *o){
    static const char *const labels[AW_CSTRIP_BUTTONS]={"Close","Take All","Dispose of Corpse"};
    int b,shown=0;const int *r;
    for(b=0;b<AW_CSTRIP_BUTTONS;b++){
        r=drawn_at(labels[b]);
        if(!o->button[b][2]){assert(!r);continue;}
        assert(r && !memcmp(r,o->button[b],sizeof(o->button[b])));shown++;
    }
    assert(drawn_count==shown && names_box[1]==o->names_y && names_box[3]==o->names_h);
}
static void dispose_body(void){
    aw_cstrip_layout_t o,chest,body;int reads,right=320-AW_CSTRIP_FRAME-4;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();screen();
    AW_CStripLayout(320,200,200,8,8,&o);strip_layout(&chest,0);strip_layout(&body,1);
    memset(&aw_cstrip_share,0,sizeof(aw_cstrip_share));memset(&box,0,sizeof(box));
    aw_cstrip_share.items=body_items;aw_cstrip_share.move=body_move;
    aw_cstrip_share.disposable=body_disposable;aw_cstrip_share.dispose=body_dispose;
    body_fill();game_words=1;
    /* a chest is no body: no button, no key; X does nothing; Take All and Close beside the side names, as before */
    reads=game_reads;
    assert(AW_InventoryUse() && AW_CStripActive());
    draw_rows(&o);assert(!dispose_buttons && !strstr(captured,"dispose") && strstr(captured,"Tab: put") && game_reads==reads);
    assert(!chest.button_row && !memcmp(chest.button,o.button,sizeof(o.button)) && chest.title_y==o.title_y);
    drawn_as(&chest);
    assert(aw_cstrip_key('x') && AW_CStripActive() && !dispose_calls && AW_ContainerCount(CHEST,"misc_quill")==3);
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    /* the body: its words read once with the open; LOOT-WINDOW-LAYOUT-60: the three buttons laid out together as the
     * original's window has them (Dispose of Corpse, Take All, Close in one row, AW_CSTRIP_TITLE high, a gap apart, the
     * row ending at the frame's right); on 320 wide they reach the side names, so they have the top row and the names
     * stand under it; the name rows run to the right end (before, the button stood at their end and cut the name); the
     * key line names its key (the put key's words go where the line is full) */
    assert(aw_body_open(BODY,"Dead Trader") && AW_CStripActive() && game_reads==reads+1);
    assert(!strcmp(AW_CStripSelected(AW_CStripList())->id,LONG_ID));
    draw_rows(&o);
    assert(dispose_buttons==1 && body.button_row);
    drawn_as(&body);
    assert(body.button[AW_CSTRIP_CLOSE][0]+body.button[AW_CSTRIP_CLOSE][2]==right);
    assert(body.button[AW_CSTRIP_TAKE_ALL][0]+body.button[AW_CSTRIP_TAKE_ALL][2]+AW_CSTRIP_GAP==body.button[AW_CSTRIP_CLOSE][0]);
    assert(dispose_button[0]+dispose_button[2]+AW_CSTRIP_GAP==body.button[AW_CSTRIP_TAKE_ALL][0]);
    assert(dispose_button[1]==body.title_y && dispose_button[3]==AW_CSTRIP_TITLE);
    assert(dispose_button[2]==AW_UIWidth("Dispose of Corpse")+2*AW_CSTRIP_BUTTON_PAD);
    assert(names_box[1]>=dispose_button[1]+dispose_button[3]+AW_CSTRIP_GAP && body.cells_y>=names_box[1]+names_box[3]+AW_CSTRIP_GAP);
    assert(body.top>=0 && body.top<o.top && body.keys_y==o.keys_y);   /* the strip rose by the names' row */
    assert(right_of_text>right-AW_CSTRIP_BUTTON_W);
    assert(strstr(captured,"E: Take  Q: stack  T: all  X: dispose") && !strstr(captured,"Tab: put"));
    assert(game_reads==reads+1);
    /* a click on it: everything taken as Take All takes it (no theft), the window closed, the body disposed of */
    pointer_to(dispose_button[0]+dispose_button[2]/2,dispose_button[1]+dispose_button[3]/2);
    assert(aw_cstrip_key(K_MOUSE1) && !AW_CStripActive() && dispose_calls==1 && body_gone);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==25 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==3);
    assert(AW_StateGet(&aw_state,AW_ITEM,LONG_ID)==1 && !body_things[0].have && !body_things[1].have && !body_things[2].have);
    assert(!AW_LedgerStolenCount(&aw_ledger,"gold_001","Dead Trader",0));
    /* the key, from the inventory side too (the container side shown first); X in capitals the same */
    AW_StateReset();body_fill();body_open_now();
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('X') && !AW_CStripActive() && dispose_calls==1 && body_gone);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==25);
    /* a body that must stay (Persistent): no button, no key in the line; X says the game's refusal, nothing moves */
    AW_StateReset();body_fill();body_persistent=1;body_open_now();
    draw_rows(&o);assert(!dispose_buttons && !strstr(captured,"dispose") && strstr(captured,"Tab: put"));
    drawn_as(&chest);   /* Take All and Close beside the side names again */
    subtitle[0]=0;
    assert(aw_cstrip_key('x') && AW_CStripActive() && !dispose_calls && !strcmp(subtitle,FAIL_WORD));
    assert(body_things[1].have==25 && !AW_StateGet(&aw_state,AW_ITEM,"gold_001"));
    pointer_to(dispose_button[0]+dispose_button[2]/2,dispose_button[1]+dispose_button[3]/2);
    assert(aw_cstrip_key(K_MOUSE1) && AW_CStripActive() && !dispose_calls && body_things[1].have==25);   /* no button */
    pointer_to(160,160);   /* back where the next part expects it (the strip moves its pointer only while open) */
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    /* an image without the game's words: the strip's own refusal line */
    game_words=0;assert(aw_body_open(BODY,"Dead Trader"));subtitle[0]=0;
    assert(aw_cstrip_key('x') && !strcmp(subtitle,"This body cannot be disposed of.") && aw_cstrip_key(K_ESCAPE));
    game_words=1;
    /* the host refusing at the dispose itself: the things are taken, the refusal said, the body stays */
    AW_StateReset();body_fill();body_refuses=1;body_open_now();subtitle[0]=0;
    assert(aw_cstrip_key('x') && !AW_CStripActive() && dispose_calls==1 && !body_gone && !strcmp(subtitle,FAIL_WORD));
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==25);
    /* LOOT-WINDOW-LAYOUT-60: that refusal is said by the whole name of the body, kept past the window's close, as long
     * as the window holds one (63 letters); it was cut after 39 */
    {static const int letters[]={11,39,40,46,63};char name[64];int i;
     for(i=0;i<(int)(sizeof(letters)/sizeof(letters[0]));i++){
        memset(name,'n',sizeof(name));name[0]='N';name[letters[i]]=0;
        AW_StateReset();body_fill();body_refuses=1;level();screen();
        assert(aw_body_open(BODY,name) && AW_CStripActive());subtitle[0]=subtitle_speaker[0]=0;
        assert(aw_cstrip_key('x') && !AW_CStripActive() && dispose_calls==1 && !strcmp(subtitle,FAIL_WORD));
        assert(!strcmp(subtitle_speaker,name));
     }}
    /* a take the player cannot carry: the window and the body stay, nothing disposed of */
    AW_StateReset();body_fill();body_full=1;body_open_now();
    assert(aw_cstrip_key('x') && AW_CStripActive() && !dispose_calls && !body_gone && body_things[2].have==3);
    assert(aw_cstrip_key(K_ESCAPE));
    /* without the hook (a build without the script host): no button, X does nothing */
    AW_StateReset();body_fill();aw_cstrip_share.dispose=NULL;body_open_now();
    draw_rows(&o);assert(!dispose_buttons && !strstr(captured,"dispose"));
    assert(aw_cstrip_key('x') && AW_CStripActive() && !dispose_calls && aw_cstrip_key(K_ESCAPE));
    memset(&aw_cstrip_share,0,sizeof(aw_cstrip_share));
    AW_LedgerClear(&aw_ledger);
}
#ifdef AGA_SCREEN_PART
/* DBG-SCREEN-REPORT-73: the strip's part of the screen report (aw_cstrip.c AW_CStripScreen) read through the report's
 * own rules (aw_screen_rules.c, linked for this part: tests/test_screen_report.py): its frame, and targets whose
 * rectangles are the ones its clicks test, so a click at a target's centre does what the target names: a cell is
 * selected, a side's name shows that side, a greyed arrow does nothing, Close closes. Before, the strip gave no target
 * (only its window's name). */
#include "aw_screen.h"
static aw_screen_t report;
static void report_make(void){aw_screen_sink_t k;AW_ScreenReset(&report);AW_ScreenSink(&k,&report);AW_CStripScreen(&k);}
static const aw_screen_target_t *report_target(const char *id){
    int i;
    for(i=0;i<report.targets;i++)if(!strcmp(report.target[i].id,id))return &report.target[i];
    return NULL;
}
static void click_centre(const aw_screen_target_t *t){
    assert(t);pointer_to(t->rect[0]+t->rect[2]/2,t->rect[1]+t->rect[3]/2);assert(aw_cstrip_key(K_MOUSE1));
}
static void screen_part(void){
    const aw_cstrip_list_t *l;const aw_screen_target_t *t;int i,cells=0,first;char id[40];
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    assert(AW_InventoryUse() && AW_CStripActive());
    l=AW_CStripList();
    draw_picture();pointer_to(160,160);report_make();
    /* the frame: the strip's own window, modal (it takes every key and click), across the screen */
    assert(report.windows==1 && !strcmp(report.window[0].name,"container") && report.window[0].modal);
    assert(report.window[0].rect[0]==0 && report.window[0].rect[2]==320 && report.window[0].rect[3]>0);
    assert(report.pointer && report.px==160 && report.py==160);
    /* the buttons with their keys */
    t=report_target("button:close");assert(t && t->on && !strcmp(t->key,"Esc"));
    t=report_target("button:take all");assert(t && t->on);
    /* the cells in view: one a thing of the side shown, its record id, the selected one marked */
    first=l->first[l->side];
    for(i=0;i<report.targets;i++){
        t=&report.target[i];
        if(strcmp(t->kind,"cell"))continue;
        snprintf(id,sizeof(id),"item:%s",l->row[l->side][first+cells].id);
        assert(!strcmp(t->id,id) && !strcmp(t->rec,l->row[l->side][first+cells].id) && t->on);
        assert(t->sel==(first+cells==l->selected[l->side]) && !t->hover);
        cells++;
    }
    assert(cells==2 && l->count[l->side]==2 && l->selected[l->side]==0);
    /* the pointer at the second cell's centre: a click selects it; the report then has the pointer on it alone */
    snprintf(id,sizeof(id),"item:%s",l->row[l->side][1].id);
    click_centre(report_target(id));assert(l->selected[l->side]==1);
    report_make();
    t=report_target(id);assert(t && t->hover && t->sel);
    snprintf(id,sizeof(id),"item:%s",l->row[l->side][0].id);
    t=report_target(id);assert(t && !t->hover && !t->sel);
    /* the side names: a click on one shows that side */
    t=report_target("side:inventory");assert(t && !t->sel && !strcmp(t->key,"2"));
    click_centre(t);assert(l->side==AW_CSTRIP_INVENTORY);
    report_make();assert(report_target("side:inventory")->sel && !report_target("side:container")->sel);
    click_centre(report_target("side:container"));assert(l->side==AW_CSTRIP_CONTAINER);
    /* the arrows: greyed with nothing more either way (on false), and a click on one changes nothing */
    report_make();
    t=report_target("arrow:left");assert(t && !t->on);
    t=report_target("arrow:right");assert(t && !t->on);
    click_centre(t);assert(l->selected[l->side]==1 && l->first[l->side]==0 && l->side==AW_CSTRIP_CONTAINER);
    /* Close: its centre's click closes the strip; closed, no window */
    report_make();click_centre(report_target("button:close"));assert(!AW_CStripActive());
    report_make();assert(report.windows==0 && report.targets==0);
    AW_LedgerClear(&aw_ledger);
}
#endif
/* LOOT-WINDOW-LAYOUT-60: the title and the second side's name on the real strip, for a container (Take All and Close), a
 * body (Dispose of Corpse too) and a share (the load bar and Close), on 320 x 200 and 320 x 256 in both console fonts: the
 * longest names of the game's containers and people, short ones, and names of 1 to 48 of the widest letter. Neither
 * name over the other, a button or the bar; the title whole, or its first letters and "..." only when the whole name would
 * not fit on a row of its own; a click anywhere on a name shows its side; a short name's second name where it always
 * was. Before, the second name stood at a fixed place, and a longer name ran into it (Mages' Guild Supply Chest). */
static void apart(const int a[4],const int b[4],int room){
    assert(a[0]+a[2]+room<=b[0] || b[0]+b[2]+room<=a[0] || a[1]+a[3]+room<=b[1] || b[1]+b[3]+room<=a[1]);
}
static void name_clicks(const int box_now[4],int side){
    int i,x[3],y[2];
    x[0]=box_now[0];x[1]=box_now[0]+box_now[2]/2;x[2]=box_now[0]+box_now[2]-1;y[0]=box_now[1];y[1]=box_now[1]+box_now[3]-1;
    for(i=0;i<6;i++){
        assert(aw_cstrip_key(side==AW_CSTRIP_CONTAINER?'2':'1') && AW_CStripList()->side!=side);
        pointer_to(x[i%3],y[i/3]);assert(aw_cstrip_key(K_MOUSE1) && AW_CStripActive() && AW_CStripList()->side==side);
    }
}
static void named(const char *name,int kind){
    int width=(int)vid.width,w=AW_UIWidth(name),room=width-8-12-8-AW_UIWidth("Inventory"),b,n;
    level();
    if(kind==0)assert(aw_container_open(CHEST,name,0));
    else if(kind==1)assert(aw_body_open(BODY,name));
    else assert(AW_CStripShareOpen(CALVUS,name));
    assert(AW_CStripActive());
    drawn_count=bars=0;memset(names_box,0,sizeof(names_box));memset(title_box,0,sizeof(title_box));title_text[0]=0;
    aw_cstrip_draw();
    assert(drawn_count==(kind==1?3:kind==0?2:1) && bars==(kind==2));
    /* the title: whole when it fits on a row of its own, else its first letters and "...", none that would fit left out */
    n=(int)strlen(title_text);
    if(w<=room)assert(!strcmp(title_text,name));
    else{
        assert(n>3 && !strcmp(title_text+n-3,"...") && !memcmp(title_text,name,(size_t)n-3) && AW_UIWidth(title_text)<=room);
        assert(AW_UIWidth(title_text)+AW_UIWidth("W")>room);
    }
    assert(title_box[2]==AW_UIWidth(title_text) && names_box[2]==AW_UIWidth("Inventory"));
    assert(title_box[1]==names_box[1] && title_box[3]==names_box[3]);
    /* clear of each other, the second behind the first, both inside the frame; clear of every button and the bar */
    assert(title_box[0]==12 && title_box[0]+title_box[2]+8<=names_box[0] && names_box[0]+names_box[2]<=width-8);
    if(w<=116)assert(names_box[0]==12+AW_CSTRIP_INVENTORY_X);
    for(b=0;b<drawn_count;b++){apart(title_box,drawn[b].r,AW_CSTRIP_GAP);apart(names_box,drawn[b].r,AW_CSTRIP_GAP);}
    if(kind==2){apart(title_box,bar_box,AW_CSTRIP_GAP);apart(names_box,bar_box,AW_CSTRIP_GAP);}
    name_clicks(title_box,AW_CSTRIP_CONTAINER);name_clicks(names_box,AW_CSTRIP_INVENTORY);
#ifdef AGA_SCREEN_PART
    {   /* the screen report's two targets: each holds its name as drawn, side by side, so a click in either is its side */
        const aw_screen_target_t *one,*two;
        report_make();one=report_target("side:container");two=report_target("side:inventory");assert(one && two);
        assert(one->rect[0]==title_box[0] && one->rect[0]+one->rect[2]>=title_box[0]+title_box[2]);
        assert(two->rect[0]==one->rect[0]+one->rect[2] && two->rect[0]<=names_box[0]);
        assert(two->rect[0]+two->rect[2]==names_box[0]+names_box[2] && one->rect[1]==names_box[1] && two->rect[3]==names_box[3]);
    }
#endif
    pointer_to(160,160);assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
}
static void names(void){
    static const char *const real[]={"Basket","Chest","Dead Trader","Corpse of a fallen warrior","Antonius Nuncius' Closet",
        "Mages' Guild Supply Chest","Divayth's Chest of Drawers","Chest of Books for General Sale",
        "Fighters' Guild Equipment Chest","Ghost of Ulfgar the Unending","Morning-Star-Steals-Away-Clouds"};
    static const int screens[2][2]={{320,200},{320,256}},fonts[2][2]={{8,8},{4,6}};
    char wide[49];int s,f,kind,i;
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables();body_fill();
    fake_gold=250;fake_quills=0;fake_profit=0;fake_has_profit=1;fake_here=1;
    for(s=0;s<2;s++)for(f=0;f<2;f++)for(kind=0;kind<3;kind++){
        vid.width=r_refdef.vrect.width=screens[s][0];vid.height=r_refdef.vrect.height=screens[s][1];
        console_w=fonts[f][0];console_h=fonts[f][1];
        memset(&aw_cstrip_share,0,sizeof(aw_cstrip_share));
        if(kind==1){
            aw_cstrip_share.items=body_items;aw_cstrip_share.move=body_move;
            aw_cstrip_share.disposable=body_disposable;aw_cstrip_share.dispose=body_dispose;
        }else if(kind==2){
            aw_cstrip_share.items=fake_items;aw_cstrip_share.move=fake_move;aw_cstrip_share.profit=fake_profit_of;
            aw_cstrip_share.load=fake_load;aw_cstrip_share.here=fake_here_of;
        }
        for(i=0;i<(int)(sizeof(real)/sizeof(real[0]));i++)named(real[i],kind);
        for(i=1;i<=48;i++){memset(wide,'W',(size_t)i);wide[i]=0;named(wide,kind);}
    }
    console_w=console_h=8;screen();memset(&aw_cstrip_share,0,sizeof(aw_cstrip_share));AW_LedgerClear(&aw_ledger);
}
int main(int argc,char **argv){
    aw_ledger_on=1;
    AW_CStripInit();
    /* one part alone (tests/test_loot_window.py runs these apart, so each fails on its own) */
    if(argc>1){
        if(!strcmp(argv[1],"stack"))stacks();
        else if(!strcmp(argv[1],"dispose"))dispose_body();
        else if(!strcmp(argv[1],"names"))names();
#ifdef AGA_SCREEN_PART
        else if(!strcmp(argv[1],"screen"))screen_part();
#endif
        else assert(!"unknown part");
        printf("aga_container_strip_open_test %s ok\n",argv[1]);
        return 0;
    }
    share();
    urn_aim();  /* first of the aims at a moved urn (the focus table is read again only for a new map) */
    run(0);     /* E on the aimed basket */
    run(1);     /* aw_placed container 500 open */
    many_kinds();
    stacks();
    dispose_body();
    names();
    /* TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61: the 'F' effect links name the frame map file's stem with the builder's
     * hash (tools/prepare_area_tables.py name_hash: 0x60c9ec7e for "vivec_city-chim"); the town's server name
     * ("vivec_city", 0x9ae85e08) is another map and must not match */
    assert(AW_AreaMapHash("maps/vivec_city-chim.chim")==0x60c9ec7eUL);
    assert(AW_AreaMapHash("maps/Vivec_City-CHIM.chim")==0x60c9ec7eUL && AW_AreaMapHash("vivec_city-chim")==0x60c9ec7eUL);
    assert(AW_AreaMapHash("maps/seyda-chim.chim")==0x57049ac7UL && AW_AreaMapHash("maps/vivec_city-chim.chim")!=0x9ae85e08UL);
    assert(!AW_AreaMapHash("") && !AW_AreaMapHash(NULL));
    /* the console's open with a strip already open: refused, the open one kept */
    tables();level();assert(AW_InventoryUse() && AW_CStripActive());
    console_open();assert(strstr(console,"does not open here") && AW_CStripActive());
    /* a strip open across a new map is closed by the next frame's draw (its held data released with the place) */
    level();sv.active=0;aw_cstrip_draw();assert(!AW_CStripActive());
    /* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: a debug teleport left the Hall of Wails chest's window open in the
     * Temple's basement (the game kept running: sv.active stayed set), and E there took the chest's coin. Now a new map
     * closes it at the next frame with the game running, and so does a teleport on the same map (the player past
     * AW_CSTRIP_PLACE_MOVE from where it opened: the next key finds it closed and is not taken); a step keeps it. */
    {
        float here[3]={0,0,16},step[3]={20,0,16},far_away[3]={200,0,16};int a,b;
        assert(!AW_CStripPlaceChanged(&a,&a,here,step) && AW_CStripPlaceChanged(&a,&a,here,far_away));
        assert(AW_CStripPlaceChanged(&a,&b,here,here) && !AW_CStripPlaceChanged(&a,&a,here,NULL));
    }
    tables();level();assert(AW_InventoryUse() && AW_CStripActive());
    level();assert(sv.active && cls.state==ca_connected);aw_cstrip_draw();assert(!AW_CStripActive());
    tables();level();assert(AW_InventoryUse() && AW_CStripActive());
    entities[1].v.origin[0]+=20;aw_cstrip_draw();assert(AW_CStripActive());
    entities[1].v.origin[0]+=200;assert(!aw_cstrip_key('d') && !AW_CStripActive());
    AW_LedgerClear(&aw_ledger);
    assert(focus_small_opens>=2 && com_fopen_buffer==0);   /* the held contents and owner were searched small */
    puts("aga_container_strip_open_test ok");
    return 0;
}
