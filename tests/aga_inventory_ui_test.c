/* SPDX-License-Identifier: GPL-3.0-only
 * Actual world UI events + actual inventory transactions; synthetic item data
 * and a recorded placement decision isolate host interaction from native I/O. */
#define COM_FOpenFile __wrap_COM_FOpenFile
#define AW_SmallStringColor legacy_inventory_text
#define AW_UITextBox legacy_inventory_textbox
#define AW_UITextCentred legacy_inventory_centred
#define AW_UIScrollbar legacy_inventory_scrollbar
#define AW_UIScrollHit legacy_inventory_scrollhit
#define main map_journal_regressions
/* this file's clock (Sys_FloatTime below) is the one the map's tests move too (MAP-LOCAL-NORTH's detect marks) */
static double test_clock=100;
#define WORLDUI_TEST_CLOCK test_clock
#include "aga_worldui_test.c"
#undef main
#undef AW_UIScrollbar
#undef AW_UIScrollHit
#undef AW_SmallStringColor
#undef AW_UITextBox
#undef AW_UITextCentred
#undef COM_FOpenFile
#include "aw_inventory.h"
#include "aw_harvest.h"
const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action);   /* aw_inventory.c */
const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it);                /* aw_inventory.c */
const char *AW_InventoryReadySound(const aw_inventory_item_t *it,int up);   /* aw_inventory.c (PICKPROBE-HELD-MODEL-70) */
static aw_harvest_t h;
#include "aga_harvest_fixture.h"
typedef struct {int x,y,width,color;char value[160];} layout_text_t;
static layout_text_t layout_text[128];   /* the window and the information box over it */
static int layout_capture,layout_count,layout_mode,layout_noactions;
/* INVENTORY-HOVER-NO-ITEM-INFO-73: the tip may be drawn anywhere on the screen (beside the pointer), so while TIP_TEXTS
 * is set a text is checked against the screen's bounds only, not against the window's own bands */
static int tip_texts;
/* INVENTORY-EQUIP-HINTS-67: one carried item of every kind the window tells apart (the catalogue rows as
 * tools/prepare_inventory.py writes them), listed by name in this order; INVENTORY-APPARATUS-ALCHEMY-WORD-74: two
 * pieces of apparatus after them (a mortar and pestle, and a skooma pipe, which the game's records type as an alembic of
 * quality 0.15: a Misc row, its type the subtype), carried only where a test adds them */
#define KINDS 9
static int kinds_mode;
static aw_inventory_item_t kinds[KINDS];
static void kinds_fill(void){
    int i;memset(kinds,0,sizeof(kinds));
    for(i=0;i<KINDS;i++)strcpy(kinds[i].model,"progs/inv/fixture.mdl");
    strcpy(kinds[0].id,"a_ring");strcpy(kinds[0].name,"A Ring");kinds[0].category=AW_INV_CLOTHING;
    kinds[0].slots=(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING);kinds[0].flags=AW_INV_EQUIP|AW_INV_DROP|AW_INV_EQUIP_SUPPORTED;
    kinds[1]=kinds[0];strcpy(kinds[1].id,"b_ring");strcpy(kinds[1].name,"B Ring");
    strcpy(kinds[2].id,"c_potion");strcpy(kinds[2].name,"C Potion");kinds[2].category=AW_INV_POTION;
    kinds[2].flags=AW_INV_ALCHEMY|AW_INV_DROP;kinds[2].alchemy_kind=AW_ALCHEMY_POTION;
    /* a Cast Once scroll (BOOK, the enchantment's kind AW_ENCH_ONCE): Use casts it (SCROLL-CAST-64) */
    strcpy(kinds[3].id,"d_scroll");strcpy(kinds[3].name,"D Scroll");kinds[3].category=AW_INV_BOOK;
    kinds[3].flags=AW_INV_DROP;kinds[3].enchant_kind=AW_ENCH_ONCE;strcpy(kinds[3].enchantment,"d_scroll_en");
    strcpy(kinds[4].id,"e_book");strcpy(kinds[4].name,"E Book");kinds[4].category=AW_INV_BOOK;kinds[4].flags=AW_INV_DROP;
    strcpy(kinds[5].id,"f_rock");strcpy(kinds[5].name,"F Rock");kinds[5].category=AW_INV_MISC;kinds[5].flags=AW_INV_DROP;
    strcpy(kinds[6].id,"g_root");strcpy(kinds[6].name,"G Root");kinds[6].category=AW_INV_INGREDIENT;
    kinds[6].flags=AW_INV_ALCHEMY|AW_INV_DROP;kinds[6].alchemy_kind=AW_ALCHEMY_INGREDIENT;
    strcpy(kinds[7].id,"h_mortar");strcpy(kinds[7].name,"H Mortar");kinds[7].category=AW_INV_MISC;
    kinds[7].flags=AW_INV_ALCHEMY|AW_INV_DROP;kinds[7].alchemy_kind=AW_ALCHEMY_APPARATUS;kinds[7].subtype=0;
    kinds[7].apparatus_quality=.5f;
    strcpy(kinds[8].id,"i_pipe");strcpy(kinds[8].name,"I Skooma Pipe");kinds[8].category=AW_INV_MISC;
    kinds[8].flags=AW_INV_ALCHEMY|AW_INV_DROP;kinds[8].alchemy_kind=AW_ALCHEMY_APPARATUS;kinds[8].subtype=1;
    kinds[8].apparatus_quality=.15f;
}
#include "aw_iteminfo.h"
/* INVENTORY-ITEM-INFO-67: a book's text as the reader's hook gives it (a fresh allocation the window frees) */
static int book_calls;
static char *test_book_text(const char *id){
    char *t=(char *)malloc(4000);int k;(void)id;book_calls++;
    if(!t)return NULL;
    strcpy(t,"First words of the book.");
    for(k=0;k<40;k++)strcat(t," And the book goes on for many lines more.");
    return t;
}
static int cast_calls,read_calls;static char cast_id[64],read_id[64];
/* aw_cast.c inventory_cast's answer for dbg inventory use (DBG-INVENTORY-USE-SCROLL-75): its refusal's words, or "" and
 * the scroll used up (cast_takes) */
static const char *cast_refusal,*cast_answer;static int cast_takes;
static int test_cast(const aw_inventory_item_t *it){
    cast_calls++;strcpy(cast_id,it->id);cast_answer=cast_refusal?cast_refusal:"";
    if(cast_takes && !cast_refusal)AW_ItemAdd(&aw_state,it->id,-1);
    return !cast_refusal;
}
static int test_read(const char *id){read_calls++;strcpy(read_id,id);return 1;}
/* SCRIPTED-ITEMS-IN-PLAY-70: the item script's hook as aw_mwhost.c equip_script answers a book's use (1: its
 * PCSkipEquip takes it) */
static int script_calls,script_phase,script_takes;static char script_id[64];
static int test_book_script(const aw_inventory_item_t *it,int phase){
    script_calls++;script_phase=phase;strcpy(script_id,it->id);
    return phase==AW_EQUIP_SCRIPT_BOOK && script_takes;
}
extern int (*aw_worldui_cast)(const aw_inventory_item_t *it);
extern int (*aw_worldui_read)(const char *id);
void AW_InventoryHoverReport(void);   /* aw_worldui.c, DBG-WINDOW-TARGETS-73 (aw_pointer prints it) */
/* SOUND PARITY (DBG-WINDOW-TARGETS-73): the sounds the window asks for, in order, as aw_mwhost.c ui_sound receives them */
static char sound_ids[16][32];static int sound_count,sound_answer=1;
static int test_sound(const char *id){
    assert(id && strlen(id)<sizeof(sound_ids[0]));
    if(sound_count<16)strcpy(sound_ids[sound_count],id);
    sound_count++;return sound_answer;
}
/* the menus' click sound switch (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73), on by default */
static int click_on=1;
int AW_UIClickSound(void);
int AW_UIClickSound(void){return click_on;}
/* how many sounds the window has asked for since the start, from dbg invrows's "Inv sound" line (0: none asked) */
static unsigned long sounds_asked(void){
    const char *p;unsigned long n=0;
    console_log[0]=0;inv_rows_command();
    if(strstr(console_log,"Inv sound: none asked"))return 0;
    p=strstr(console_log,"Inv sound: last ");assert(p);p=strstr(p,", ");assert(p && sscanf(p,", %lu asked",&n)==1);
    return n;
}
/* the rectangle dbg invrows reports for ID's row (DBG-WINDOW-TARGETS-73); 1 when it is in view */
static int rows_rect(const char *id,int *x,int *y,int *w,int *h){
    char want[80];const char *p,*end,*hit;
    snprintf(want,sizeof(want),"id \"%s\"",id);
    console_log[0]=0;inv_rows_command();
    for(p=console_log;(p=strstr(p,"Inv row "))!=NULL;p+=8){
        end=strchr(p,'\n');hit=strstr(p,want);
        if(hit && (!end || hit<end) && sscanf(p,"Inv row %*d: %d %d %d %d",x,y,w,h)==4)return 1;
    }
    return 0;
}
/* Controlled shared-helper results test modal routing, not a duplicate of the
 * scrollbar algorithm. aga_ui_test.c exercises the actual shared helper. */
static int scroll_mode,scroll_target=-1,scroll_calls,scroll_top,scroll_total;
void AW_UIScrollbar(int x,int y,int height,int total,int visible,int top){
    if(scroll_mode){
        assert(x==304 && y==54 && height==96 && visible==6 && total>visible);
        scroll_calls++;scroll_top=top;scroll_total=total;
    }
}
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top){
    (void)top;
    if(!scroll_mode || total<=visible || mx<x || mx>=x+10 || my<y || my>=y+height)return -1;
    assert(x==304 && y==54 && height==96 && visible==6);
    assert(scroll_target>=0 && scroll_target<=total-visible);
    return scroll_target;
}
static char layout_title[160];
void AW_SmallStringColor(int x,int y,int width,const char *value,int color){
    if(!tip_texts)legacy_inventory_text(x,y,width,value,color);
    else{
        assert(x>=0 && y>=0 && x+width<=320 && y+5<=200 && (int)strlen(value)*4<=width);
        if(strlen(drawn)+strlen(value)<sizeof(drawn))strcat(drawn,value);
    }
    if(layout_capture){
        layout_text_t *entry;assert(layout_count<128);entry=&layout_text[layout_count++];
        entry->x=x;entry->y=y;entry->width=width;entry->color=color;
        strncpy(entry->value,value,sizeof(entry->value)-1);entry->value[sizeof(entry->value)-1]=0;
    }
}
void AW_UITextBox(int x,int y,int w,int h,const char *value,int color){
    legacy_inventory_textbox(x,y,w,h,value,color);
    if(layout_capture && x==6 && y==6){
        strncpy(layout_title,value,sizeof(layout_title)-1);layout_title[sizeof(layout_title)-1]=0;
    }
}
/* The window title (UI-INVENTORY-HEADING-CENTRE-42) is centred by painted bounds; same text record. Kept in the world
 * test's record of centred texts too (JOURNAL-INDEX-LETTERS-OVERLAP-75: its journal checks find the index's letters,
 * each drawn alone and centred, there). */
void AW_UITextCentred(int x,int y,int w,int h,const char *s,int c){
    if(centred_n<64)snprintf(centred[centred_n++],sizeof(centred[0]),"%s",s);
    AW_UITextBox(x,y,w,h,s,c);
}
static const layout_text_t *layout_find(const char *value){
    int i;for(i=0;i<layout_count;i++)if(strstr(layout_text[i].value,value))return &layout_text[i];
    return NULL;
}
static void layout_point(int x,int y){AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(x,y);}
static void layout_draw(void){
    int i;layout_count=0;layout_title[0]=0;draw();
    for(i=0;i<layout_count;i++){
        const layout_text_t *entry=&layout_text[i];
        assert(entry->x>=128 && entry->x+entry->width<=316);
        if(entry->y>=152){
            assert(entry->x>=132 && entry->x+entry->width<=312);
            assert(entry->y+5<=189); /* at least3clear pixels before border192 */
        }
    }
}
/* INVENTORY-USE-NO-RESULT-NOTICE-72: a line drawn in the window's notice box (the box at y 94, 16 high, its 5-pixel
 * glyphs centred in it: aw_worldui.c inventory_notice_draw), not in the line above the key line (y 160) */
#define NOTICE_Y (94+(16-5)/2)
static const layout_text_t *layout_notice(const char *value){
    int i;for(i=0;i<layout_count;i++)if(layout_text[i].y==NOTICE_Y && strstr(layout_text[i].value,value))return &layout_text[i];
    return NULL;
}
/* the right button's menu on the list's first row, then its entry WORDS, clicked where it is drawn */
static void menu_choose(const char *words){
    const layout_text_t *t;
    layout_point(160,60);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
    t=layout_find(words);assert(t);
    layout_point(t->x+2,t->y+2);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);
}
static int placement=1,preview_calls,store_calls,changed_calls;
static aw_inventory_item_t fixture_item;
static int sorting;
int AW_InventoryBootstrap(void){aw_state.inventory.initialized=1;return 1;}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    if(kinds_mode){
        int i;for(i=0;i<KINDS;i++)if(!strcmp(id,kinds[i].id)){*out=kinds[i];return 1;}
        return 0;
    }
    if(scroll_mode){
        int i;char key[32];
        for(i=0;i<12;i++){
            sprintf(key,"scroll_%02d",i);
            if(strcmp(id,key))continue;
            *out=fixture_item;strcpy(out->id,id);sprintf(out->name,"Scroll%02d",i);return 1;
        }
        return 0;
    }
    if(layout_mode){
        int i;char key[32];
        for(i=0;i<6;i++){
            sprintf(key,"layout_item_%d",i);
            if(strcmp(id,key))continue;
            *out=fixture_item;strcpy(out->id,id);
            sprintf(out->name,"%c very long original item name that cannot fit its list column",'A'+i);
            if(layout_noactions && i==5)out->flags=0;
            return 1;
        }
        return 0;
    }
    if(sorting){
        *out=fixture_item;strcpy(out->id,id);
        if(!strcmp(id,"sort_z")){strcpy(out->name,"Zulu");out->value=30;out->weight=1;}
        else if(!strcmp(id,"sort_a")){strcpy(out->name,"alpha");out->value=10;out->weight=2;}
        else if(!strcmp(id,"sort_m")){strcpy(out->name,"Middle");out->value=20;out->weight=3;}
        else return 0;
        return 1;
    }
    if(strcmp(id,fixture_item.id))return 0;*out=fixture_item;return 1;
}
int AW_InventoryCanEquip(const aw_inventory_item_t *item){return item && (item->flags&AW_INV_EQUIP_SUPPORTED)!=0;}
int AW_InventoryDropHere(const aw_inventory_item_t *item,int32_t amount){
    float position[3]={20,30,40};
    if(!placement)return 0;
    return AW_InventoryDrop(&aw_state,item,amount,"seyda",position,0)>=0;
}
const char *AW_InventoryDropReason(void){
    return layout_mode?"Cannot place this item on the chosen floor; choose a clear spot. The carried item was kept.":
        "Cannot place item here; kept.";
}
/* DROP-REFUSED-CENSUS-ROOM-67: the refusal's reason only behind the debug HUD (dbg all; aga_worldui_test.c's
 * debug_overlays, on): the long reason below checks the status line's wrapping, then off for the player's plain line */
void AW_CombatEquipmentStore(void){store_calls++;}
void AW_CombatEquipmentChanged(void){changed_calls++;}
int AW_ViewInventoryBody(model_t **model,int *frame){static model_t body;*model=&body;*frame=7;return 1;}
int AW_InventoryPreviewDraw(model_t *model,int frame,int x,int y,int width,int height,float angle){
    (void)model;(void)angle;assert(frame==7 && x<128 && y==32 && width==116 && height==150);assert(angle>3.14f && angle<3.15f);preview_calls++;return 1;
}
/* INVENTORY-PREVIEW-STALE-61: the assembled body still loading a changed outfit's parts (aw_view.c parts_pending),
 * and the clock the picture's wait is measured by */
static int parts_loading;   /* the clock: test_clock, before the map's tests are included */
static int test_parts_pending(void){return parts_loading;}
extern int (*aw_inventory_preview_pending)(void);
double Sys_FloatTime(void){return test_clock;}
/* ENCUMBRANCE-INCOMPLETE-61: the player's burden as aw_move.c gives it (12.2 of 300) */
static float test_burden(float *capacity){*capacity=300;return 12.2f;}
extern float (*aw_worldui_encumbrance)(float *capacity);
/* INVENTORY-NO-ARMOR-RATING-61: the player's armour rating as aw_combat.c gives it, and how often it is asked */
static float test_armor_value=17.8f;static int armor_calls;
static float test_armor(void){armor_calls++;return test_armor_value;}
extern float (*aw_worldui_armor_rating)(void);
/* INVENTORY-DOUBLECLICK-62: one click (press and release) at the pointer; the potion's use as aw_alchemy.c does it
 * (one taken from the stack), counted */
static void click(void){AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);}
static int uses,use_refused;   /* use_refused: the use says no (aw_alchemy.c: an ingredient without an effect) */
static int test_use(const aw_inventory_item_t *it){if(use_refused)return 0;uses++;return AW_ItemAdd(&aw_state,it->id,-1)?1:0;}
/* DBG-WINDOW-KEYS-75: dbg inventory use and equip's rules (aw_winkeys_rules.c) over this window: what they read is the
 * window's own (aw_worldui.c AW_InventoryWindow*), every key they press goes in through AW_WorldUIKey (the game's
 * aw_winkeys.c presses them through Key_Event, which hands them to it) */
#include "aw_winkeys.h"
static char wk_said[2048],wk_use_name[16];static int wk_use_code,werewolf_form;
static int test_werewolf(void){return werewolf_form;}
static int wk_rows(void *c){(void)c;return AW_InventoryWindowRows();}
static int wk_row(void *c,int r,char *id,int is,char *name,int ns){(void)c;return AW_InventoryWindowRow(r,id,is,name,ns);}
static int wk_selected(void *c){(void)c;return AW_InventoryWindowSelected();}
static int wk_category(void *c){(void)c;return AW_InventoryWindowCategory();}
static int wk_kind(void *c){(void)c;return AW_InventoryWindowKind();}
static const char *wk_box(void *c){(void)c;return AW_InventoryWindowBox();}
static long wk_carried(void *c,const char *id){(void)c;return (long)AW_StateGet(&aw_state,AW_ITEM,id);}
static int wk_worn(void *c,const char *id){(void)c;return AW_InventoryEquipped(&aw_state,id)>0;}
static const char *wk_notice(void *c){(void)c;return AW_InventoryWindowNotice();}
static const char *wk_cast_answer(void *c){const char *a=cast_answer;(void)c;cast_answer=NULL;return a;}
static const char *wk_use_key(void *c){(void)c;return wk_use_name;}
/* the reader as the word asks it: the book test_read last opened (aw_reader.c AW_ReaderOpenId) */
static const char *wk_reading(void *c){(void)c;return read_calls?read_id:NULL;}
static int fighting;static int test_in_combat(void){return fighting;}
static void wk_key(int k){AW_WorldUIKey(k,1);AW_WorldUIKey(k,0);}
static void wk_press(void *c,int which){
    static const int codes[]={0,K_HOME,K_UPARROW,K_DOWNARROW,K_ENTER,K_TAB,0,K_ESCAPE};(void)c;
    if(which==AW_WINKEYS_KEY_USE){if(wk_use_code)wk_key(wk_use_code);}
    else if(which>=AW_WINKEYS_KEY_HOME && which<=AW_WINKEYS_KEY_CLOSE && codes[which])wk_key(codes[which]);
}
static void wk_say(void *c,const char *line){(void)c;if(strlen(wk_said)+strlen(line)<sizeof(wk_said))strcat(wk_said,line);}
static void wk_fill(aw_winkeys_inventory_t *w){
    memset(w,0,sizeof(*w));wk_said[0]=0;
    w->rows=wk_rows;w->row=wk_row;w->selected=wk_selected;w->category=wk_category;w->kind=wk_kind;w->box=wk_box;
    w->carried=wk_carried;w->worn=wk_worn;w->notice=wk_notice;w->use_key=wk_use_key;w->press=wk_press;w->say=wk_say;
    w->cast_answer=wk_cast_answer;w->reading=wk_reading;
    wk_use_code=AW_InventoryWindowUseKey(wk_use_name,sizeof(wk_use_name));
}
/* INVENTORY-APPARATUS-ALCHEMY-WORD-74: the alchemy glue's use as aw_alchemy.c use_item answers it (a carried piece of
 * apparatus: 2, the alchemy window opens and nothing is used up; a potion or an ingredient: one used, 1), and the
 * opening of its window (aw_alchemy.c open_hook), counted */
static int alchemy_opens;
static void test_alchemy_open(void){alchemy_opens++;}
static int test_alchemy_use(const aw_inventory_item_t *it){
    if(it->alchemy_kind==AW_ALCHEMY_APPARATUS)return AW_StateGet(&aw_state,AW_ITEM,it->id)>0?2:0;
    return test_use(it);
}
/* the labels of the buttons drawn since the last reset (the information box's OK and its action), "|"-separated: the
 * shared button (aw_ui.c AW_UIButton; a do-nothing stand-in in tests/aga_hook_stubs.c) as the box draws it */
static char button_labels[512];
void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour){
    size_t n=strlen(button_labels);(void)x;(void)y;(void)w;(void)h;(void)lit;(void)colour;
    if(n+strlen(text)+2<sizeof(button_labels))snprintf(button_labels+n,sizeof(button_labels)-n,"|%s|",text);
}
/* a text drawn whole as VALUE (not a part of a longer one: "Eat" in a menu, not in "E/Enter eat") */
static const layout_text_t *layout_is(const char *value){
    int i;for(i=0;i<layout_count;i++)if(!strcmp(layout_text[i].value,value))return &layout_text[i];
    return NULL;
}
/* INVENTORY-ITEM-INFO-STYLE2-66: the inventory's style (aw_inventory_style), set where it is registered (a build before
 * it has none: its window is style 1's) */
static void inventory_style(int style){
    int i;for(i=0;i<map_var_count;i++)if(!strcmp(map_vars[i]->name,"aw_inventory_style"))map_vars[i]->value=(float)style;
}
/* INVENTORY-HOVER-NO-ITEM-INFO-73: the tip as dbg invrows reports it (its "Inv tip:" line, which a build before it does
 * not print): 1 with its row, lines, lines left out, box, tips made and file reads when one is shown; 0 when none, its
 * reason in WHY (MADE read too) */
#define INV_TIP_MAGIC_MAX (1024+64*8)   /* aw_worldui.c INV_INFO_MAGIC, and the lines' offsets and marks */
#ifndef AW_ITEMINFO_TIP_TEXT            /* a build before the tip has none (its sections fail on the tip's line) */
#define AW_ITEMINFO_TIP_TEXT 512
#endif
static unsigned long tip_bytes_last;
static int tip_seen(int *row,int *lines,int *cut,int box[4],unsigned long *made,unsigned long *reads,char *why,int size){
    const char *p,*end;unsigned long bytes;
    console_log[0]=0;inv_rows_command();
    p=strstr(console_log,"Inv tip: ");assert(p);
    if(!strncmp(p,"Inv tip: none (",15)){
        end=strstr(p,"); ");assert(end && sscanf(end,"); %lu made, %lu file reads",made,reads)==2);
        if(why){snprintf(why,(size_t)size,"%.*s",(int)(end-(p+15)),p+15);}
        return 0;
    }
    assert(sscanf(p,"Inv tip: row %d",row)==1);
    p=strstr(p,"\", ");
    assert(p && sscanf(p,"\", %d lines (%d left out), box %d %d %d %d; %lu made, %lu file reads, %lu bytes",lines,cut,
                       &box[0],&box[1],&box[2],&box[3],made,reads,&bytes)==9);
    /* the box's structure (its picture and icon buffers included), its text and its lines */
    assert(bytes>sizeof(aw_iteminfo_t) && bytes<sizeof(aw_iteminfo_t)+AW_ITEMINFO_TIP_TEXT+INV_TIP_MAGIC_MAX);
    tip_bytes_last=bytes;
    if(why)why[0]=0;
    return 1;
}
/* a frame drawn with its texts recorded (the tip's anywhere on the screen) */
static void tip_frame(void){tip_texts=1;layout_count=0;draw();tip_texts=0;}
/* the pointer at the centre of ID's row as dbg invrows reports it; its centre in PX, PY */
static void tip_point(const char *id,int *px,int *py){
    int x,y,w,h;assert(rows_rect(id,&x,&y,&w,&h));*px=x+w/2;*py=y+h/2;layout_point(*px,*py);
}
/* a potion's effect lines as aw_alchemy.c's hook gives them: ALCHEMY_LINES of them (the effect file read once a call) */
static int alchemy_lines,alchemy_reads;
static int test_alchemy_lines(const aw_inventory_item_t *it,char *out,int size){
    int k,n=0;(void)it;alchemy_reads++;out[0]=0;
    for(k=0;k<alchemy_lines && n+40<size;k++)n+=snprintf(out+n,(size_t)(size-n),"%sRestore Health %d pts for 5 secs",k?"\n":"",k+1);
    return n;
}
extern int (*aw_worldui_alchemy_lines)(const aw_inventory_item_t *it,char *out,int size);
/* INVENTORY-HOVER-NO-ITEM-INFO-73, style 2 (the default): while the pointer rests on a row the item's information is
 * shown beside it, as the original's item tooltip (OpenMW 0.53 mwgui/tooltips.cpp update: an item of a list under the
 * pointer, its tooltip delay 0; position: 32 rows under the pointer at OpenMW's height, 16 at ours, moved left by the
 * pointer's share of the screen's width, on the screen, above the pointer when it does not fit under it): the same lines
 * as the information box, its caption, no buttons; made once for each row the pointer comes to, never per frame; gone
 * when the pointer leaves the list, the item menu opens or a key of the keyboard is pressed (back when the pointer
 * moves); a potion with more effect lines than the screen holds shows those it holds, above the pointer on the last row */
/* The hint follows the ledger total, never an owner string or the sort key. */
static void stolen_section(void){
    int px,py;
    char id[40],name[96];
    const layout_text_t *line;
    kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;
    memset(&aw_state,0,sizeof(aw_state));
    assert(AW_ItemAdd(&aw_state,"a_ring",1) && AW_ItemAdd(&aw_state,"c_potion",10));
    assert(aw_ledger_on && !aw_ledger.stolen_count);
    assert(AW_LedgerStolenAdd(&aw_ledger,"a_ring","testOwner",0,1)==1);
    assert(AW_LedgerStolenAdd(&aw_ledger,"c_potion","guild",1,1)==1);
    inventory_style(2);AW_InventoryOpen();
    tip_point("a_ring",&px,&py);tip_frame();
    line=layout_is("Stolen");assert(line && line->color==AW_UIColor(214,112,102));
    assert(!layout_find("testOwner") && !layout_find("Stolen:"));
    assert(AW_InventoryWindowRow(0,id,sizeof(id),name,sizeof(name)) && !strcmp(id,"a_ring") && !strcmp(name,"A Ring"));
    tip_point("c_potion",&px,&py);tip_frame();
    assert(layout_is("Stolen: 1 of 10") && !layout_find("guild"));
    Cvar_SetValue("aw_stolenhint",0);tip_frame();assert(!layout_find("Stolen"));
    assert(AW_LedgerStolenCount(&aw_ledger,"c_potion",NULL,0)==1);
    Cvar_SetValue("aw_stolenhint",1);tip_frame();assert(layout_is("Stolen: 1 of 10"));
    assert(AW_LedgerStolenAdd(&aw_ledger,"c_potion","other",0,2)==2);
    tip_frame();assert(layout_is("Stolen: 3 of 10"));
    AW_WorldUIKey('i',1);AW_WorldUIKey('i',0);tip_frame();
    line=layout_is("Stolen: 3 of 10");assert(AW_InventoryWindowBox() && line && line->color==AW_UIColor(214,112,102));
    AW_WorldUIKey('q',1);AW_WorldUIKey('q',0);
    assert(AW_LedgerStolenAdd(&aw_ledger,"c_potion","other",0,15)==17);
    tip_point("a_ring",&px,&py);tip_point("c_potion",&px,&py);tip_frame();assert(layout_is("Stolen: 10 of 10"));
    AW_LedgerClear(&aw_ledger);tip_frame();assert(!layout_find("Stolen"));
    AW_WorldUIKey(K_ESCAPE,1);AW_WorldUIKey(K_ESCAPE,0);
    assert(!AW_InventoryActive());kinds_mode=layout_capture=0;
}
static void tip_section(void){
    int i,px,py,row,lines,cut,box[4];unsigned long made,made0,reads,reads0;char why[96];
    kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=520;
    kinds[0].value=120;kinds[2].value=35;
    kinds[5]=kinds[2];strcpy(kinds[5].id,"f_rock");strcpy(kinds[5].name,"F Potion");   /* the sixth row, a potion too */
    memset(&aw_state,0,sizeof(aw_state));
    for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
    inventory_style(2);AW_InventoryOpen();assert(AW_InventoryActive());
    /* on the ring's row: its information, under the pointer and on the screen (before: nothing beside the row) */
    tip_point("a_ring",&px,&py);tip_frame();
    assert(layout_find("Value: 120") && strstr(drawn,"A Ring"));
    assert(tip_seen(&row,&lines,&cut,box,&made0,&reads0,NULL,0) && row==0 && lines==1 && !cut && made0>=1);
    assert(box[1]==py+16 && box[0]==px-px*box[2]/320 && box[0]>=0 && box[0]+box[2]<=320 && box[1]+box[3]<=200);
    assert(box[2]<=200);
    /* made once: five more frames and a pointer move inside the row make no other */
    for(i=0;i<5;i++)tip_frame();
    layout_point(px+3,py+2);tip_frame();assert(layout_find("Value: 120"));
    assert(tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0) && row==0 && made==made0 && box[1]==py+2+16);
    /* the potion's row: its own information, the ring's gone, one more made */
    tip_point("c_potion",&px,&py);tip_frame();
    assert(layout_find("Value: 35") && !layout_find("Value: 120"));
    assert(tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0) && row==2 && made==made0+1);
    /* off the list, below it and on the picture: none; back on the ring: made again */
    layout_point(200,170);tip_frame();assert(!layout_find("Value: 35") && !tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0));
    layout_point(60,100);tip_frame();
    assert(!tip_seen(&row,&lines,&cut,box,&made,&reads,why,sizeof(why)) && !strcmp(why,"no row under the pointer"));
    tip_point("a_ring",&px,&py);tip_frame();assert(layout_find("Value: 120") && tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0));
    assert(made==made0+2);
    /* a key of the keyboard hides it until the pointer moves; the selection moves as before */
    AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_DOWNARROW,0);tip_frame();
    assert(!layout_find("Value: 120") && AW_InventoryWindowSelected()==1);
    assert(!tip_seen(&row,&lines,&cut,box,&made,&reads,why,sizeof(why)) && strstr(why,"a key was pressed"));
    AW_WorldUIMouse(1,0);tip_frame();assert(layout_find("Value: 120"));
    /* the item menu over the window: none (Esc then closes the window, as before) */
    AW_WorldUIKey(K_MOUSE3,1);AW_WorldUIKey(K_MOUSE3,0);tip_frame();
    assert(AW_InventoryWindowBox() && !strcmp(AW_InventoryWindowBox(),"item menu") && !layout_find("Value: 120"));
    assert(!tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0));
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_InventoryActive());
    /* a potion with 8 effect lines, the pointer on the last row in view: the box does not fit under the pointer and is
     * placed above it, whole; its effect lines read once for the row, not per frame */
    aw_worldui_alchemy_lines=test_alchemy_lines;alchemy_lines=8;alchemy_reads=0;
    AW_InventoryOpen();tip_point("f_rock",&px,&py);for(i=0;i<3;i++)tip_frame();
    assert(tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0) && row==5 && !cut && lines>=9 && alchemy_reads==1);
    assert(py+16+box[3]>200 && box[1]+box[3]==py-4 && box[1]>=0 && layout_find("Restore Health 8 pts"));
    /* 40 of them (as many as the window's 1024 bytes for them hold, 29): the lines the screen's height holds, the rest
     * counted, on the screen */
    alchemy_lines=40;layout_point(60,100);tip_frame();tip_point("f_rock",&px,&py);tip_frame();
    assert(tip_seen(&row,&lines,&cut,box,&made,&reads,NULL,0) && row==5 && lines>=15 && cut>0 && lines+cut>=25);
    assert(alchemy_reads==2);
    assert(box[1]>=0 && box[1]+box[3]<=200 && layout_find("Restore Health 1 pts"));
    aw_worldui_alchemy_lines=NULL;alchemy_lines=0;
    /* the window closed with the tip shown: none left (the leak checker of the sanitizer builds sees it) */
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_InventoryActive());
    console_log[0]=0;inv_rows_command();assert(strstr(console_log,"Inv rows: no inventory open") && !strstr(console_log,"Inv tip:"));
    kinds_mode=layout_capture=0;
    printf("inventory item tip: heap while shown %lu bytes (the box structure %lu); the 40-line one cut by %d\n",
           tip_bytes_last,(unsigned long)sizeof(aw_iteminfo_t),cut);
    puts("inventory item tip: shown on the pointed row beside the pointer and on the screen, made once a row, the ring's and the potion's lines, none off the list, under the menu or after a key until the pointer moves, a tall one above the pointer and cut to the screen pass");
}
/* INVENTORY-ITEM-INFO-STYLE2-66, style 2's keys (the maintainer's report, 13 November 2026, as OpenMW plays the
 * original's): the inventory's own key (I, the key bound to aw_inventory) on an item opens its information box: the
 * pointed row's when the pointer was the last input (that row then selected, as a click selects it), else the selected
 * row's; Q (aw_key_inv_close) or Esc closes a box first, then the window back to the game; P opens the box too; the
 * footer names them ("Q/Esc close", "I info"); with nothing carried I closes the window, as before */
static void style2_keys_section(void){
    int i,px,py;
    kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=540;
    kinds[0].value=120;kinds[2].value=35;
    memset(&aw_state,0,sizeof(aw_state));
    for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
    inventory_style(2);AW_InventoryOpen();
    /* I on the pointed potion: its box, the potion selected (before: I closed the window) */
    tip_point("c_potion",&px,&py);tip_frame();
    AW_WorldUIKey('i',1);AW_WorldUIKey('i',0);
    assert(AW_InventoryActive() && AW_InventoryWindowBox() && !strcmp(AW_InventoryWindowBox(),"information box"));
    assert(AW_InventoryWindowSelected()==2);
    tip_frame();assert(layout_find("Value: 35"));
    /* Q in the box: back to the window, which stays */
    AW_WorldUIKey('q',1);AW_WorldUIKey('q',0);assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    /* I after a key of the keyboard: the selected row's box (the pointer still on the potion) */
    AW_WorldUIKey(K_UPARROW,1);AW_WorldUIKey(K_UPARROW,0);assert(AW_InventoryWindowSelected()==1);
    AW_WorldUIKey('I',1);assert(AW_InventoryWindowBox() && !strcmp(AW_InventoryWindowBox(),"information box"));
    assert(AW_InventoryWindowSelected()==1);tip_frame();assert(strstr(drawn,"B Ring") && !layout_find("Value: 35"));
    /* Esc: the box first, then the window */
    AW_WorldUIKey(K_ESCAPE,1);assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_InventoryActive() && key_dest==key_game);
    /* the footer names them; Q closes the window; P still opens the box, and Q closes that */
    AW_InventoryOpen();assert(AW_InventoryActive());layout_point(60,100);tip_frame();
    assert(layout_is("Q/Esc close") && layout_is("I info") && !layout_find("P info") && !layout_find("I/Esc close"));
    AW_WorldUIKey('p',1);assert(AW_InventoryWindowBox() && !strcmp(AW_InventoryWindowBox(),"information box"));
    AW_WorldUIKey('Q',1);assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    AW_WorldUIKey('q',1);assert(!AW_InventoryActive() && key_dest==key_game);
    /* nothing carried: I closes the window */
    memset(&aw_state,0,sizeof(aw_state));
    AW_InventoryOpen();assert(AW_InventoryActive());AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
    kinds_mode=layout_capture=0;
    puts("inventory style 2 keys: I opens the pointed row's information (else the selected row's), Q and Esc close the box first then the window, P opens it too, the footer names Q/Esc close and I info, I with nothing carried closes pass");
}
/* INVENTORY-ITEM-INFO-STYLE2-66: style 1 (aw_inventory_style 1) keeps the window of before: no tip, I or Esc closes
 * the window, Q does nothing, P opens the box, the footer "I/Esc close" and "P info" */
static void style1_kept_section(void){
    int i,px,py;
    kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=560;
    kinds[0].value=120;
    memset(&aw_state,0,sizeof(aw_state));
    for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
    inventory_style(1);AW_InventoryOpen();tip_point("a_ring",&px,&py);layout_draw();
    assert(!layout_find("Value: 120") && layout_is("I/Esc close") && layout_is("P info") && !layout_find("Q/Esc close"));
    AW_WorldUIKey('q',1);assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    AW_WorldUIKey('p',1);assert(AW_InventoryWindowBox() && !strcmp(AW_InventoryWindowBox(),"information box"));
    AW_WorldUIKey('i',1);assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
    kinds_mode=layout_capture=0;
    puts("inventory style 1 kept: no tip, I and Esc close the window, Q does nothing, P opens the box pass");
}
/* INVENTORY-HINT-PER-KIND (the look book's page; EQUIP-ACTION-REGRESSION-62, INVENTORY-EQUIPPED-LABEL-67): aw_inventory
 * keys as the console prints it (a build before it has none: the section fails on its line), and the line it reads back */
static const char *keys_read(void){
    const char *p;
    console_log[0]=0;test_argc=2;test_argv[1]="keys";assert(inv_command);inv_command();test_argc=1;test_argv[1]="";
    p=strstr(console_log,"Inv keys: ");assert(p);return p;
}
static void keys_line(const char *p,char *line,int size){
    const char *a=strstr(p,"; line \""),*b;
    assert(a);a+=8;b=strstr(a,"\"; top \"");assert(b);
    snprintf(line,(size_t)size,"%.*s",(int)(b-a),a);
}
/* the key line read back per kind, in style 2 (the default): equip for what is put on, unequip once it is worn, drink
 * for a potion, use for a Cast Once scroll, read for a book, eat for an ingredient, alchemy for an apparatus, none for a
 * plain misc item; equip never on what cannot be put on; the line reported is the line drawn, and style 1 draws the same
 * second row (only the first row's close and information keys differ); an empty tab reports no item; a shut window
 * says so */
static void keys_section(void){
    static const char *const want[KINDS]={"equip","equip","drink","use","read",NULL,"eat","alchemy","alchemy"};
    const layout_text_t *t;const char *p;int i;char line[128],head[96];
    kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=580;
    memset(&aw_state,0,sizeof(aw_state));
    for(i=0;i<KINDS;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
    aw_worldui_use=test_use;aw_worldui_read=test_read;aw_worldui_cast=test_cast;uses=cast_calls=read_calls=0;
    inventory_style(2);
    assert(strstr(keys_read(),"Inv keys: none (the inventory is not open)"));
    AW_InventoryOpen();assert(AW_InventoryActive());layout_point(60,100);   /* the pointer off the list: no tip */
    for(i=0;i<KINDS;i++){
        if(i)AW_WorldUIKey(K_DOWNARROW,1);
        layout_draw();t=layout_find("Up/Down select");assert(t);
        p=keys_read();keys_line(p,line,sizeof(line));
        assert(!strcmp(line,t->value));                                          /* the line as it is drawn */
        snprintf(head,sizeof(head),"Inv keys: row %d id \"%s\" (All), action %s;",i,kinds[i].id,want[i]?want[i]:"none");
        assert(!strncmp(p,head,strlen(head)));
        if(!want[i] || strcmp(want[i],"equip"))assert(!strstr(line,"equip"));   /* never equip on what is not put on */
        assert(strstr(p,"top \"Q/Esc close   Tab category   O sort   I info\""));
        inventory_style(1);layout_draw();t=layout_find("Up/Down select");         /* style 1: the same second row */
        assert(t && !strcmp(line,t->value) && strstr(keys_read(),"top \"I/Esc close   Tab category   O sort   P info\""));
        inventory_style(2);
    }
    /* worn: unequip */
    AW_WorldUIKey(K_HOME,1);AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,"a_ring")==1);
    snprintf(head,sizeof(head),"Inv keys: row 0 id \"a_ring\" (All, worn), action unequip;");
    p=keys_read();assert(!strncmp(p,head,strlen(head)));
    layout_draw();t=layout_find("Up/Down select");keys_line(p,line,sizeof(line));
    assert(t && !strcmp(line,t->value) && strstr(line,"E/Enter unequip"));
    /* an empty tab (Weapons): no item, the list keys alone */
    AW_WorldUIKey(K_TAB,1);
    p=keys_read();assert(strstr(p,"Inv keys: no item (the Weapons list is empty), action none; line \"Up/Down select"));
    assert(strstr(p,"top \"Q/Esc close   Tab category   O sort\"") && !strstr(p,"info"));
    AW_WorldUIKey('q',1);assert(!AW_InventoryActive());
    aw_worldui_use=NULL;aw_worldui_read=NULL;aw_worldui_cast=NULL;kinds_mode=layout_capture=0;
    puts("inventory key line read back per kind: equip, unequip when worn, drink, use, read, none, eat, alchemy; never equip on what is not put on; the same second row in style 1; an empty tab pass");
}
int main(void){
    static client_t client;static edict_t actor;aw_state_t before;int calls;
    {   /* the world UI test whole (its main takes an optional part name since MAP-WORLD-TAB-BLANK-67: none here) */
        static char name[]="aga_worldui_test",*argv[]={name,NULL};
        assert(!map_journal_regressions(1,argv));
    }
    /* INVENTORY-ITEM-INFO-STYLE2-66: the window's checks below are style 1's, the window as it was (aw_inventory_style
     * 1); tip_section, style2_keys_section and style1_kept_section check the styles apart */
    inventory_style(1);
    key_dest=key_game;cls.state=ca_connected;sv.active=1;svs.maxclients=1;svs.clients=&client;client.edict=&actor;
    actor.v.health=100;strcpy(sv.name,"seyda");memset(&aw_state,0,sizeof(aw_state));
    /* AW_INV_SECTION=tip|style2|style1: that section alone (each run so against an earlier build's sources shows which
     * of them that build fails) */
    {
        const char *only=getenv("AW_INV_SECTION");
        if(only && *only){
            if(!strcmp(only,"tip"))tip_section();
            else if(!strcmp(only,"style2"))style2_keys_section();
            else if(!strcmp(only,"style1"))style1_kept_section();
            else if(!strcmp(only,"keys"))keys_section();
            else assert(!"AW_INV_SECTION: tip, style2, style1 or keys");
            return 0;
        }
    }
    memset(&fixture_item,0,sizeof(fixture_item));strcpy(fixture_item.id,"fixture_ring");strcpy(fixture_item.name,"Fixture Ring");
    strcpy(fixture_item.model,"progs/inv/fixture.mdl");fixture_item.category=AW_INV_CLOTHING;
    fixture_item.slots=(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING);fixture_item.flags=7;
    assert(AW_ItemAdd(&aw_state,fixture_item.id,2));
    /* CHARGEN-INVENTORY-LOCKED-60: during the registration the inventory key opens the window once the papers are
     * activated (story_inventory), the map and journal stay closed until the registration ends */
    story_restricted=1;AW_InventoryOpen();assert(!AW_InventoryActive() && key_dest==key_game);
    story_inventory=1;map_command();assert(!AW_WorldUIActive());journal_command();assert(!AW_WorldUIActive());
    AW_InventoryOpen();assert(AW_InventoryActive() && key_dest==key_menu);
    AW_WorldUIKey('i',1);assert(!AW_InventoryActive() && key_dest==key_game);
    story_restricted=story_inventory=0;preview_calls=0;
    AW_InventoryOpen();assert(AW_InventoryActive() && key_dest==key_menu);draw();assert(preview_calls==1);
    assert(strstr(drawn,"Fixture Ring") && strstr(drawn,"Name") && strstr(drawn,"Value") && strstr(drawn,"Weight") && strstr(drawn,"Count"));
    /* the burden bar above the picture (OpenMW inventorywindow.cpp: ceil(encumbrance) / capacity on the blue bar) */
    assert(!bar_calls);aw_worldui_encumbrance=test_burden;draw();
    assert(bar_calls==1 && bar_colour==1 && bar_x==8 && bar_y==21 && bar_w==114 && bar_h==9 && bar_y+bar_h<=32);
    assert(bar_fraction>13/300.0f-1e-4f && bar_fraction<13/300.0f+1e-4f && strstr(drawn,"13/300"));
    aw_worldui_encumbrance=NULL;
    /* UI-INVENTORY-PREVIEW-STILL-42: a still picture: one render, then the same pose and the
     * front angle frame after frame (the stub asserts the angle); turning keys do nothing. */
    {int i;for(i=0;i<8;i++)draw();}
    assert(preview_calls==1);
    /* The footer offers turning only with the live preview (it is off here). */
    assert(strstr(drawn,"Up/Down select") && !strstr(drawn,"Left/Right turn"));
    AW_WorldUIKey(K_LEFTARROW,1);AW_WorldUIKey(K_RIGHTARROW,1);AW_WorldUIKey(K_RIGHTARROW,1);draw();
    assert(preview_calls==1);
    AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,fixture_item.id)==1);assert(store_calls && changed_calls);
    draw();draw();assert(preview_calls==2);   /* the equipment changed: one new picture */
    /* INVENTORY-PREVIEW-STALE-61: while the new outfit's parts load, the picture waits (the kept one shown) and is
     * rendered once they are all in, never of the previous outfit; a load that never ends waits 5 s at most */
    aw_inventory_preview_pending=test_parts_pending;
    AW_WorldUIKey('e',1);parts_loading=1;draw();draw();draw();assert(preview_calls==2);
    parts_loading=0;draw();draw();assert(preview_calls==3);
    AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,fixture_item.id)==1);
    parts_loading=1;draw();test_clock+=4.9;draw();assert(preview_calls==3);
    test_clock+=.2;draw();assert(preview_calls==4);draw();assert(preview_calls==4);
    parts_loading=0;aw_inventory_preview_pending=NULL;
    /* INVENTORY-NO-ARMOR-RATING-61: "Armor: N" under the picture (OpenMW inventorywindow.cpp updateArmorRating: the
     * whole number), asked once and again only after an action, not every frame */
    aw_worldui_armor_rating=test_armor;armor_calls=0;layout_capture=1;layout_count=0;draw();
    assert(strstr(drawn,"Armor: 17") && armor_calls==1);
    {const layout_text_t *a=NULL;int k,shadow=0;
     for(k=0;k<layout_count;k++)if(strstr(layout_text[k].value,"Armor: 17")){
         if(layout_text[k].y==186)a=&layout_text[k];else if(layout_text[k].y==187)shadow++;
     }
     assert(a && shadow==1);                                                              /* the burden bar's shadow */
     assert(a->x>=7 && a->x+a->width<=123 && a->y+5<=195 && a->y>=32+150);               /* under the picture */
     assert(abs((a->x+a->width/2)-(7+116/2))<=2);}                                       /* centred under it */
    layout_capture=0;draw();draw();assert(armor_calls==1);
    test_armor_value=25.6f;
    AW_WorldUIKey('e',1);assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));
    draw();assert(strstr(drawn,"Armor: 25") && armor_calls==2);
    test_armor_value=-1;AW_WorldUIKey('e',1);draw();assert(!strstr(drawn,"Armor") && armor_calls==3);   /* unavailable */
    draw();assert(armor_calls==3);
    AW_WorldUIKey('e',1);assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));
    aw_worldui_armor_rating=NULL;test_armor_value=17.8f;
    /* INVENTORY-OPEN-WINDOW-NO-REFRESH-61: worn, taken off or given from outside the window while it is open (the
     * console, a script): the picture, the armour rating, the row mark and the list follow at the next frame, without
     * reopening (OpenMW inventorywindow.cpp updateItemView + dirtyPreview on every store change); frames with no
     * change render nothing again */
    /* INVENTORY-EQUIPPED-LABEL-67: the worn row's mark is the word "Equipped" (in the highlight colour), not a "* " */
    draw();calls=preview_calls;draw();draw();assert(preview_calls==calls && !strstr(drawn,"Equipped"));
    aw_worldui_armor_rating=test_armor;armor_calls=0;draw();assert(armor_calls==1);
    assert(AW_InventoryEquip(&aw_state,&fixture_item));
    draw();assert(preview_calls==calls+1 && armor_calls==2 && strstr(drawn,"Equipped") && !strstr(drawn,"* Fixture"));
    draw();draw();assert(preview_calls==calls+1 && armor_calls==2);
    assert(AW_InventoryUnequip(&aw_state,fixture_item.id));
    draw();assert(preview_calls==calls+2 && armor_calls==3 && !strstr(drawn,"Equipped"));
    aw_worldui_armor_rating=NULL;
    assert(!strstr(drawn,"fixture_robe"));
    assert(AW_ItemAdd(&aw_state,"fixture_robe",1));draw();assert(strstr(drawn,"fixture_robe"));
    assert(preview_calls==calls+2);                          /* a new kind alone: the list, not the picture */
    assert(AW_ItemAdd(&aw_state,"fixture_robe",-1));draw();assert(!strstr(drawn,"fixture_robe"));
    /* the window's own Equip renders once, not again for the change it made itself */
    AW_WorldUIKey('e',1);draw();draw();assert(preview_calls==calls+3);
    AW_WorldUIKey('e',1);draw();assert(preview_calls==calls+4 && !AW_InventoryEquipped(&aw_state,fixture_item.id));
    /* Right click selects the actual row; Enter-equivalent action is real. */
    AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(160,60);AW_WorldUIKey(K_MOUSE3,1);draw();assert(strstr(drawn,"Equip"));
    AW_WorldUIKey(K_MOUSE1,1);assert(AW_InventoryEquipped(&aw_state,fixture_item.id)==1);
    placement=0;before=aw_state;AW_WorldUIKey('d',1);assert(!memcmp(&before,&aw_state,sizeof(before)));
    draw();assert(strstr(drawn,"kept"));placement=1;AW_WorldUIKey('d',1);
    assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==1 && aw_state.inventory.dropped[0].count==1);
    AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"No carried items"));
    AW_WorldUIKey('i',1);assert(!AW_InventoryActive() && key_dest==key_game);
    fixture_item.flags=0;AW_InventoryOpen();AW_WorldUIKey(K_MOUSE3,1);draw();
    assert(!strstr(drawn,"Unequip") && !strstr(drawn,"Drop one"));
    calls=changed_calls;before=aw_state;AW_WorldUIKey('e',1);AW_WorldUIKey('d',1);
    assert(!memcmp(&before,&aw_state,sizeof(before)) && changed_calls==calls);
    assert(!AW_WorldUIKey(K_F10,1));assert(!AW_InventoryActive() && key_dest==key_game);
    /* Insertion order deliberately opposes name order; exercise the rendered
     * modal and real sort keys, not just the comparator in isolation. */
    memset(&aw_state,0,sizeof(aw_state));sorting=1;
    assert(AW_ItemAdd(&aw_state,"sort_z",1));assert(AW_ItemAdd(&aw_state,"sort_a",3));assert(AW_ItemAdd(&aw_state,"sort_m",2));
    AW_InventoryOpen();draw();
    assert(strstr(drawn,"alpha") && strstr(drawn,"Middle") && strstr(drawn,"Zulu"));
    assert(strstr(drawn,"alpha")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"Zulu"));
    AW_WorldUIKey('o',1);draw();
    assert(strstr(drawn,"Zulu")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"alpha"));
    AW_WorldUIKey('o',1);draw();
    assert(strstr(drawn,"Middle")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Zulu"));
    /* INVENTORY-SORT-CHOOSER-78. No overlay. A repeated press or the arrow
     * reverses. Selection follows the item when the stack changes. */
    AW_WorldUIKey('o',1);draw();
    assert(strstr(drawn,"alpha")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"Zulu"));
    assert(AW_InventoryWindowSelected()==0);
    assert(AW_ItemAdd(&aw_state,"sort_z",5));draw();
    assert(strstr(drawn,"Zulu")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Middle"));
    assert(AW_InventoryWindowSelected()==1);
    layout_point(253,44);click();draw();
    assert(!AW_InventoryWindowBox() && strstr(drawn,"Middle")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Zulu"));
    layout_point(313,53);click();draw();
    assert(strstr(drawn,"Zulu")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Middle"));
    layout_point(130,44);click();draw();
    assert(strstr(drawn,"alpha")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"Zulu"));
    layout_point(165,53);click();draw();
    assert(strstr(drawn,"Zulu")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"alpha"));
    assert(AW_InventoryWindowSelected()==2);
    layout_point(166,48);click();draw();    /* gap */
    assert(AW_InventoryWindowSelected()==2);
    layout_point(207,48);click();layout_point(252,48);click();layout_point(294,48);click();layout_point(314,48);click();
    console_log[0]=0;inv_rows_command();assert(strstr(console_log,"sort name") && strstr(console_log,"Inv sort: descending"));
    layout_point(167,49);click();layout_capture=1;layout_draw();
    assert(layout_find("30") && layout_find("30")->y==57 && layout_find("Count 3"));
    layout_capture=0;
    console_log[0]=0;inv_rows_command();assert(strstr(console_log,"sort value") && strstr(console_log,"Inv sort: descending"));
    assert(strstr(drawn,"Zulu")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"alpha"));
    layout_point(206,49);click();draw();
    assert(strstr(drawn,"alpha")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"Zulu"));
    layout_point(208,49);click();layout_capture=1;layout_draw();
    assert(layout_find("3") && layout_find("3")->y==57 && layout_find("Count 3"));
    layout_capture=0;
    assert(strstr(drawn,"Middle")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Zulu"));
    layout_point(251,49);click();draw();
    assert(strstr(drawn,"Zulu")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Middle"));
    layout_point(293,49);click();draw();
    assert(AW_InventoryActive() && !AW_InventoryWindowBox());
    console_log[0]=0;inv_rows_command();assert(strstr(console_log,"sort count") && strstr(console_log,"Inv sort: descending"));
    layout_point(295,49);click();draw();
    assert(strstr(drawn,"Middle")<strstr(drawn,"alpha") && strstr(drawn,"alpha")<strstr(drawn,"Zulu"));
    AW_WorldUIKey('o',1);draw();
    assert(strstr(drawn,"alpha")<strstr(drawn,"Middle") && strstr(drawn,"Middle")<strstr(drawn,"Zulu"));
    AW_WorldUIKey('i',1);
    /* An earned harvest award must reach the actual panel, not a second UI
     * inventory. Opening/closing discards panel caches, never ownership. */
    sorting=0;memset(&aw_state,0,sizeof(aw_state));
    memset(&fixture_item,0,sizeof(fixture_item));
    strcpy(fixture_item.id,"fixture_mushroom_ingredient");
    strcpy(fixture_item.name,"Picked Mushroom");fixture_item.category=AW_INV_INGREDIENT;
    AW_InventoryOpen();draw();assert(strstr(drawn,"No carried items"));
    AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
    AW_HarvestInitData(&h);harvest_fixture_storage();h.nodes=h.edges=h.plants=1;
    strcpy(HSTR(h.node[0].id),fixture_item.id);
    strcpy(HSTR(h.node[0].label),fixture_item.name);
    h.edge[0].node=0;h.edge[0].level=1;h.edge[0].count=1;
    strcpy(HSTR(h.plant[0].key),"aw:h:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
    strcpy(HSTR(h.plant[0].label),"Synthetic harvest plant");strcpy(HSTR(h.plant[0].model),"*1");
    h.plant[0].reference=42;h.plant[0].flags=11;h.plant[0].first=0;h.plant[0].count=1;
    assert(AW_HarvestValidate(&h));
    assert(AW_HarvestTake(&h,0,&aw_state,1,123)==1);
    assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==1 && AW_HarvestPickedCount(&aw_state)==1);
    before=aw_state;
    for(calls=0;calls<3;calls++){
        AW_InventoryOpen();assert(AW_InventoryActive());draw();
        assert(strstr(drawn,"Picked Mushroom1")); /* rendered name then quantity column */
        assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==1);
        AW_WorldUIKey(calls==1?K_ESCAPE:'i',1);
        assert(!AW_InventoryActive() && key_dest==key_game);
        assert(!memcmp(&before,&aw_state,sizeof(before)));
    }
    assert(AW_HarvestTake(&h,0,&aw_state,1,999)==0);
    assert(!memcmp(&before,&aw_state,sizeof(before))); /* no duplicate award on repeat use */
    AW_HarvestRelease(&h);
    /* Bounded footer/status geometry and actual displayed-action hitboxes.
     * Long names retain the unchanged glyph size and explicit ellipsis. */
    {
        const layout_text_t *label;char id[32];int i,at,x,y;
        sorting=0;layout_mode=layout_noactions=1;layout_capture=1;
        memset(&aw_state,0,sizeof(aw_state));
        memset(&fixture_item,0,sizeof(fixture_item));strcpy(fixture_item.model,"progs/inv/fixture.mdl");
        fixture_item.category=AW_INV_CLOTHING;fixture_item.slots=1U<<AW_SLOT_LRING;fixture_item.flags=7;
        strcpy(aw_story.name,"A deliberately long player name");
        for(i=0;i<6;i++){sprintf(id,"layout_item_%d",i);assert(AW_ItemAdd(&aw_state,id,1));}
        AW_InventoryOpen();layout_draw();
        /* Old footer ends at192 and fails layout_draw's inset assertion. */
        assert(!strcmp(layout_title,"Inventory"));
        label=layout_find("A very long");assert(label && strstr(label->value,"..."));
        assert(label->width==137); /* no smaller font or wider hidden field */
        assert(layout_find("Tab category")->y==176);
        assert(layout_find("Up/Down select")->y==184);
        assert(preview_calls); /* exact 116 x 150 preview bounds under the burden bar checked by its stub */
        layout_point(160,135);AW_WorldUIKey(K_MOUSE1,1);layout_draw();
        label=layout_find("Actions unavailable");assert(label && label->y>=160 && label->y+5<=173);
        layout_point(160,55);AW_WorldUIKey(K_MOUSE1,1);
        placement=0;before=aw_state;AW_WorldUIKey('d',1);layout_draw();
        assert(!memcmp(&before,&aw_state,sizeof(before)));
        label=layout_find("Cannot place");assert(label && label->y==160);
        label=layout_find("choose a clear spot");assert(label && label->y==168 && strstr(label->value,"...")); /* 91-byte synthetic status exceeds two45-column lines; bounded ellipsis is explicit. */
        /* DROP-REFUSED-CENSUS-ROOM-67: without the debug HUD the player reads the plain line, not the check's reason */
        debug_overlays=0;before=aw_state;AW_WorldUIKey('d',1);layout_draw();
        assert(!memcmp(&before,&aw_state,sizeof(before)));
        assert(layout_find("This item cannot be dropped here.") && !layout_find("Cannot place") && !layout_find("kept"));
        debug_overlays=1;
        AW_WorldUIKey('i',1);layout_noactions=0;placement=1;
        AW_InventoryOpen();layout_point(300,149);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
        label=layout_find("Equip");assert(label);x=label->x;y=label->y;
        assert(y>=124 && y+5<172);   /* INVENTORY-ITEM-INFO-67: three rows now (Equip, Drop one, Info) */
        label=layout_find("Info");assert(label && label->y+5<172);
        layout_point(x+2,y+2);AW_WorldUIKey(K_MOUSE1,1);
        assert(AW_InventoryEquipped(&aw_state,"layout_item_5"));
        for(i=0;i<5;i++){sprintf(id,"layout_item_%d",i);assert(!AW_InventoryEquipped(&aw_state,id));}
        layout_point(300,149);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
        assert(layout_find("Unequip"));label=layout_find("Drop one");assert(label && label->y+5<172);
        x=label->x;y=label->y;layout_point(x+2,y+2);AW_WorldUIKey(K_MOUSE1,1);
        assert(!AW_StateGet(&aw_state,AW_ITEM,"layout_item_5"));
        for(i=0;i<5;i++){sprintf(id,"layout_item_%d",i);assert(AW_StateGet(&aw_state,AW_ITEM,id)==1);}
        layout_draw();layout_point(200,188);AW_WorldUIKey(K_MOUSE1,1);
        assert(AW_InventoryActive()); /* navigation row is not a close hitbox */
        layout_draw();label=layout_find("I/Esc close");assert(label);
        x=label->x;y=label->y;layout_point(x+2,y+2);AW_WorldUIKey(K_MOUSE1,1);
        assert(!AW_InventoryActive() && key_dest==key_game);
        layout_capture=layout_mode=0;
        printf("inventory bounds: rows54..149 details153..157 status160..172 controls176..188 context<=171 burden21..29 preview32..181 armour186..191; drawn action clicks equip/drop/close pass\n");
        (void)at;
    }
    /* More than one page: arrows/rail/drag route through the shared helper;
     * selection remains visible, and actual equip affects that selected ID. */
    {
        char id[32];int i,c;
        scroll_mode=layout_capture=1;layout_mode=0;
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<12;i++){sprintf(id,"scroll_%02d",i);assert(AW_ItemAdd(&aw_state,id,1));}
        AW_InventoryOpen();before=aw_state;layout_draw();
        assert(scroll_calls==1 && scroll_top==0 && scroll_total==12);
        assert(strstr(drawn,"Scroll00") && strstr(drawn,"Scroll05") && !strstr(drawn,"Scroll06"));
        assert(layout_find("Scroll00")->width==127); /* quantity also leaves rail clear */
        for(i=0;i<layout_count;i++)if(layout_text[i].y>=54 && layout_text[i].y<150)
            assert(layout_text[i].x+layout_text[i].width<=302);
        scroll_target=1;layout_point(306,145);AW_WorldUIKey(K_MOUSE1,1);layout_draw();
        assert(scroll_top==1 && strstr(drawn,"Scroll01") && strstr(drawn,"Scroll06"));
        scroll_target=6;AW_WorldUIMouse(0,-30);layout_draw();assert(scroll_top==1); /* arrow did not start drag */
        AW_WorldUIKey(K_MOUSE1,1);layout_draw();assert(scroll_top==6 && strstr(drawn,"Scroll11"));
        scroll_target=2;AW_WorldUIMouse(-200,-20);layout_draw();assert(scroll_top==2); /* captured outside rail */
        AW_WorldUIKey(K_MOUSE1,0);scroll_target=4;AW_WorldUIMouse(20,2);layout_draw();assert(scroll_top==2);
        assert(!memcmp(&before,&aw_state,sizeof(before))); /* scrolling is not a transaction */
        AW_WorldUIKey(K_HOME,1);layout_draw();assert(scroll_top==0);
        scroll_target=6;layout_point(306,110);AW_WorldUIKey(K_MOUSE1,1);layout_draw();assert(scroll_top==6);
        AW_WorldUICancelDrag();scroll_target=1;AW_WorldUIMouse(0,-20);layout_draw();assert(scroll_top==6);
        AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,"scroll_06"));
        for(i=0;i<12;i++){sprintf(id,"scroll_%02d",i);if(i!=6)assert(!AW_InventoryEquipped(&aw_state,id));}
        AW_WorldUIKey(K_END,1);AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,"scroll_11"));
        AW_WorldUIKey(K_HOME,1);AW_WorldUIKey(K_PGDN,1);AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,"scroll_06"));
        AW_WorldUIKey(K_HOME,1);
        scroll_target=3;layout_point(306,110);AW_WorldUIKey(K_MOUSE1,1);
        AW_WorldUIKey(K_TAB,1);c=scroll_calls;layout_draw();assert(strstr(drawn,"No carried items") && scroll_calls==c);
        scroll_target=0;AW_WorldUIMouse(0,10);AW_WorldUIKey(K_MOUSE1,1);layout_draw();assert(scroll_calls==c);
        /* Tab reset and pointer movement after a cancelled drag cannot scroll
         * the repopulated category. */
        for(i=0;i<7;i++)AW_WorldUIKey(K_TAB,1);
        scroll_target=6;AW_WorldUIMouse(0,2);layout_draw();assert(scroll_top==0);
        layout_point(306,110);AW_WorldUIKey(K_MOUSE3,1);layout_draw();assert(!strstr(drawn,"Drop one"));
        AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_HOME,1);AW_WorldUIMouse(0,2);layout_draw();assert(scroll_top==0);
        AW_WorldUIKey('i',1);AW_InventoryOpen();AW_WorldUIMouse(0,5);layout_draw();assert(scroll_top==0);
        AW_WorldUIKey('i',1);memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<6;i++){sprintf(id,"scroll_%02d",i);assert(AW_ItemAdd(&aw_state,id,1));}
        AW_InventoryOpen();before=aw_state;c=scroll_calls;layout_draw();
        assert(scroll_calls==c && layout_find("Scroll00")->width==137);
        layout_point(306,110);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIMouse(0,20);layout_draw();
        assert(scroll_calls==c && !memcmp(&before,&aw_state,sizeof(before)));
        AW_WorldUIKey('i',1);scroll_mode=layout_capture=0;
        puts("inventory scrollbar: visible rows, bounded layout, mouse release/focus/category/keyboard/close cancellation and real equip identity pass");
    }
    /* INVENTORY-DOUBLECLICK-62 and INVENTORY-USE-NO-RESULT-NOTICE-72: a double-click (two clicks on one row within 0.5 s)
     * does the use key's action on that row at once, E and Enter the same, and the notice box over the list says what was
     * done for 3 s: "Equipped <name>" / "Unequipped <name>" (never the old "Equipment updated." in the line above the key
     * line), a potion "Drank <name>" (one: the count box does not open), an ingredient "Ate <name>", a refusal its own
     * line; the right button's "Drink..." / "Eat..." opens the count box for a stack: OK and Cancel, Esc and I cancel and
     * keep the window, the count by keys, digits, Backspace, the slider (click and drag); one use per count, and its OK
     * says "Drank 3 <name>". On 1c33f3abe E on a potion drank it with nothing said, the double-click opened the count box,
     * E's equip said "Equipment updated." and a refusal went to the line above the key line. */
    {
        const layout_text_t *t;int left;char want[64];
        layout_capture=1;layout_mode=sorting=scroll_mode=kinds_mode=0;
        memset(&aw_state,0,sizeof(aw_state));
        memset(&fixture_item,0,sizeof(fixture_item));strcpy(fixture_item.id,"fixture_ring");strcpy(fixture_item.name,"Fixture Ring");
        strcpy(fixture_item.model,"progs/inv/fixture.mdl");fixture_item.category=AW_INV_CLOTHING;
        fixture_item.slots=(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING);fixture_item.flags=7;
        assert(AW_ItemAdd(&aw_state,fixture_item.id,1));
        AW_InventoryOpen();layout_draw();layout_point(160,60);
        test_clock=200;click();assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));          /* one click selects */
        test_clock=200.6;click();assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));        /* too slow: a first click */
        test_clock=200.9;click();assert(AW_InventoryEquipped(&aw_state,fixture_item.id)==1);
        layout_draw();assert(layout_notice("Equipped Fixture Ring"));
        test_clock=203.85;layout_draw();assert(layout_notice("Equipped Fixture Ring"));
        test_clock=203.95;layout_draw();assert(!layout_notice("Equipped Fixture Ring"));          /* gone after 3 s */
        test_clock=205;click();test_clock=205.3;click();assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));
        layout_draw();assert(layout_notice("Unequipped Fixture Ring"));
        test_clock=205.5;click();assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));       /* a third click starts again */
        /* the use key: the same box, the same words */
        test_clock=206;AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,fixture_item.id)==1);
        layout_draw();assert(layout_notice("Equipped Fixture Ring") && !layout_find("Equipment updated.") && layout_find("RMB actions"));
        AW_WorldUIKey(K_ENTER,1);assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));
        layout_draw();assert(layout_notice("Unequipped Fixture Ring") && !layout_find("Equipment updated."));
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        /* a refused equip (not wearable now): its own line in the same box, nothing worn */
        fixture_item.flags=AW_INV_EQUIP|AW_INV_DROP;AW_InventoryOpen();
        AW_WorldUIKey('e',1);assert(!AW_InventoryEquipped(&aw_state,fixture_item.id));
        layout_draw();t=layout_find("This item cannot be equipped now.");assert(t && t->y==NOTICE_Y);
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());fixture_item.flags=7;
        /* a potion: the double-click and E drink one at once and say so */
        memset(&aw_state,0,sizeof(aw_state));
        memset(&fixture_item,0,sizeof(fixture_item));strcpy(fixture_item.id,"fixture_potion");strcpy(fixture_item.name,"Fixture Potion");
        strcpy(fixture_item.model,"progs/inv/fixture.mdl");
        fixture_item.category=AW_INV_POTION;fixture_item.flags=AW_INV_ALCHEMY|AW_INV_DROP;fixture_item.alchemy_kind=AW_ALCHEMY_POTION;
        aw_worldui_use=test_use;uses=use_refused=0;
        assert(AW_ItemAdd(&aw_state,fixture_item.id,14));
        AW_InventoryOpen();layout_point(160,60);
        test_clock=300;click();test_clock=300.1;click();assert(uses==1 && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==13);
        layout_draw();assert(layout_notice("Drank Fixture Potion") && !strstr(drawn,"Drink Fixture Potion?") && !strstr(drawn,"How many"));
        test_clock=301;AW_WorldUIKey('e',1);
        assert(uses==2 && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==12 && AW_InventoryActive());
        layout_draw();assert(layout_notice("Drank Fixture Potion") && layout_find("RMB actions"));
        test_clock=304.05;layout_draw();assert(!layout_notice("Drank"));                          /* gone after 3 s */
        /* the right button's "Drink...": the count box; Esc cancels and keeps the window */
        menu_choose("Drink...");layout_draw();
        assert(strstr(drawn,"Drink Fixture Potion?") && strstr(drawn,"How many? 1 to 12") && strstr(drawn,"1_") &&
               strstr(drawn,"of 12") && strstr(drawn,"OK") && strstr(drawn,"Cancel") && uses==2);
        AW_WorldUIKey(K_ESCAPE,1);assert(AW_InventoryActive() && uses==2);layout_draw();assert(!strstr(drawn,"Drink Fixture"));
        menu_choose("Drink...");
        AW_WorldUIKey(K_RIGHTARROW,1);AW_WorldUIKey(K_RIGHTARROW,1);layout_draw();assert(strstr(drawn,"3_"));
        AW_WorldUIKey(K_END,1);layout_draw();assert(strstr(drawn,"12_"));AW_WorldUIKey(K_PGDN,1);layout_draw();assert(strstr(drawn,"2_"));
        AW_WorldUIKey('i',1);assert(AW_InventoryActive() && uses==2);                                /* I cancels too */
        menu_choose("Drink...");
        AW_WorldUIKey('7',1);layout_draw();assert(strstr(drawn,"7_"));                               /* a digit replaces */
        AW_WorldUIKey('0',1);layout_draw();assert(strstr(drawn,"12_"));                              /* 70: the stack */
        AW_WorldUIKey(K_BACKSPACE,1);AW_WorldUIKey(K_BACKSPACE,1);AW_WorldUIKey('3',1);
        AW_WorldUIKey(K_ENTER,1);assert(uses==5 && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==9 && AW_InventoryActive());
        layout_draw();assert(layout_notice("Drank 3 Fixture Potion") && !strstr(drawn,"drunk"));
        menu_choose("Drink...");
        layout_point(140+10+148-1,62+40);AW_WorldUIKey(K_MOUSE1,1);layout_draw();assert(strstr(drawn,"9_"));   /* the rail's end */
        AW_WorldUIMouse(-200,0);layout_draw();assert(strstr(drawn,"1_"));                                   /* dragged to 1 */
        AW_WorldUIMouse(79,0);layout_draw();left=AW_InventorySliderCount(97+79,150,148,9);assert(left>1 && left<9);
        AW_WorldUIKey(K_MOUSE1,0);AW_WorldUIMouse(40,0);layout_draw();
        sprintf(want,"%d_",left);assert(strstr(drawn,want));                                         /* let go: it stays */
        layout_point(160+5,62+82-20+5);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);         /* OK */
        assert(uses==5+left && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==9-left);
        sprintf(want,"Drank %d Fixture Potion",left);layout_draw();assert(layout_notice(want));
        menu_choose("Drink...");layout_draw();assert(strstr(drawn,"Drink Fixture Potion?"));
        layout_point(140+168-20-52+5,62+82-20+5);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);  /* Cancel */
        assert(uses==5+left && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==9-left && AW_InventoryActive());
        layout_draw();assert(!strstr(drawn,"Drink Fixture"));
        menu_choose("Drink");                                                                        /* the menu's one */
        assert(uses==6+left && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==8-left);
        layout_draw();assert(layout_notice("Drank Fixture Potion"));
        /* one left: the menu has no count to ask; the double-click drinks the last one */
        assert(AW_StateSet(&aw_state,AW_ITEM,fixture_item.id,1));
        layout_point(160,60);AW_WorldUIKey(K_MOUSE3,1);layout_draw();assert(layout_find("Drink") && !layout_find("Drink..."));
        layout_point(250,150);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);             /* off the menu: it closes */
        layout_point(160,60);test_clock=306;click();test_clock=306.1;click();
        assert(uses==7+left && !AW_StateGet(&aw_state,AW_ITEM,fixture_item.id));
        layout_draw();assert(layout_notice("Drank Fixture Potion") && strstr(drawn,"No carried items"));
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        /* a refused use (aw_alchemy.c: an ingredient without an effect): its line in the box, not in the line above the
         * key line; nothing taken, by E and by the count box's OK */
        assert(AW_StateSet(&aw_state,AW_ITEM,fixture_item.id,2));use_refused=1;
        AW_InventoryOpen();test_clock=307;AW_WorldUIKey('e',1);
        assert(uses==7+left && AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==2);
        layout_draw();t=layout_find("Cannot use this item now.");assert(t && t->y==NOTICE_Y);
        menu_choose("Drink...");AW_WorldUIKey(K_ENTER,1);assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==2);
        layout_draw();t=layout_find("Cannot use this item now.");assert(t && t->y==NOTICE_Y && !strstr(drawn,"Drink Fixture"));
        use_refused=0;AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        /* an ingredient: "Ate <name>" by E and by the double-click, "Ate 3 <name>" from the right button's "Eat..." */
        memset(&aw_state,0,sizeof(aw_state));
        strcpy(fixture_item.id,"fixture_root");strcpy(fixture_item.name,"Fixture Root");fixture_item.category=AW_INV_INGREDIENT;
        fixture_item.alchemy_kind=AW_ALCHEMY_INGREDIENT;
        assert(AW_ItemAdd(&aw_state,fixture_item.id,5));
        AW_InventoryOpen();layout_point(160,60);
        test_clock=310;AW_WorldUIKey('e',1);assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==4);
        layout_draw();assert(layout_notice("Ate Fixture Root"));
        test_clock=314;click();test_clock=314.2;click();assert(AW_StateGet(&aw_state,AW_ITEM,fixture_item.id)==3);
        layout_draw();assert(layout_notice("Ate Fixture Root") && !strstr(drawn,"Eat Fixture Root?"));
        menu_choose("Eat...");layout_draw();assert(strstr(drawn,"Eat Fixture Root?") && strstr(drawn,"How many? 1 to 3"));
        AW_WorldUIKey('3',1);AW_WorldUIKey(K_ENTER,1);assert(!AW_StateGet(&aw_state,AW_ITEM,fixture_item.id));
        layout_draw();assert(layout_notice("Ate 3 Fixture Root"));
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());aw_worldui_use=NULL;layout_capture=0;
        /* the rules: the window, the slider ends and the middle, the number field */
        assert(AW_InventoryDoubleClick(3,10,3,10.5) && !AW_InventoryDoubleClick(3,10,3,10.51) && !AW_InventoryDoubleClick(3,10,4,10.1));
        assert(!AW_InventoryDoubleClick(-1,10,-1,10.1) && !AW_InventoryDoubleClick(3,10,3,9.9));
        assert(AW_InventorySliderCount(0,10,101,51)==1 && AW_InventorySliderCount(110,10,101,51)==51 && AW_InventorySliderCount(60,10,101,51)==26);
        assert(AW_InventorySliderX(26,10,101,51)==60 && AW_InventorySliderX(1,10,101,51)==10 && AW_InventorySliderX(99,10,101,51)==110);
        assert(AW_InventoryCountType(1,1,'5',9)==5 && AW_InventoryCountType(5,0,'2',99)==52 && AW_InventoryCountType(5,0,'2',30)==30);
        assert(AW_InventoryCountType(52,0,'\b',99)==5 && AW_InventoryCountType(7,1,'\b',99)==0 && AW_InventoryCountType(7,0,'x',99)==7);
        puts("inventory item action: the double-click, E and Enter alike with the notice box (Equipped, Unequipped, Drank, Ate, a refusal's line); the menu's Drink.../Eat... count box (OK, Cancel, Esc, I, keys, digits, slider) and Drank 3 pass");
    }
    /* INVENTORY-EQUIP-HINTS-67 (EQUIP-ACTION-REGRESSION-62 seen again on v0.0.67-dev2, INVENTORY-EQUIPPED-LABEL-67) and
     * SCROLL-CAST-64: every kind's action in the key line ("E/Enter equip", "E/Enter unequip", "E/Enter use", "E/Enter
     * read", none for a plain misc item) with the drop key; a worn row says "Equipped" in the highlight colour; an
     * action's result line belongs to its row for a few seconds and never hides another row's hint (after one Equip
     * every other item lost its hint on dev2); Use on a Cast Once scroll closes the window and casts it; Read stays in
     * the right button's menu beside it. INVENTORY-APPARATUS-ALCHEMY-WORD-74: a potion's says "E/Enter drink" and an
     * ingredient's "E/Enter eat" (both said "E/Enter use" before) */
    {
        const layout_text_t *t;int i,gold=AW_UIColor(223,199,144),high=AW_UIColor(150,220,120);
        static const char *const want[7]={"E/Enter equip","E/Enter equip","E/Enter drink","E/Enter use","E/Enter read",NULL,"E/Enter eat"};
        kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=400;
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
        aw_worldui_use=test_use;aw_worldui_read=test_read;aw_worldui_cast=test_cast;uses=cast_calls=read_calls=0;
        /* the pure rule over the same rows */
        assert(AW_InventoryItemAction(&kinds[0],0)==AW_INV_ACT_EQUIP && AW_InventoryItemAction(&kinds[0],1)==AW_INV_ACT_UNEQUIP);
        assert(AW_InventoryItemAction(&kinds[2],0)==AW_INV_ACT_USE && AW_InventoryItemAction(&kinds[3],0)==AW_INV_ACT_CAST);
        assert(AW_InventoryItemAction(&kinds[4],0)==AW_INV_ACT_READ && AW_InventoryItemAction(&kinds[5],0)==AW_INV_ACT_NONE);
        assert(AW_InventoryItemAction(&kinds[6],0)==AW_INV_ACT_USE && AW_InventoryItemAction(NULL,0)==AW_INV_ACT_NONE);
        assert(!strcmp(AW_InventoryActionWord(AW_INV_ACT_EQUIP),"Equip") && !strcmp(AW_InventoryActionWord(AW_INV_ACT_UNEQUIP),"Unequip"));
        assert(!strcmp(AW_InventoryActionWord(AW_INV_ACT_CAST),"Use") && !AW_InventoryActionWord(AW_INV_ACT_NONE));
        /* GEAR-DURABILITY-REPAIR-PLAY-73: a repair tool's Use and a lockpick's and a probe's Equip are named for what they
         * do; a held tool's Unequip and every other item keep the plain words; each fits the key line after its keys
         * (45 characters with "Up/Down select" first; a longer token would be left out) */
        {aw_inventory_item_t tool;int k;
         static const struct {int kind,flags,action;const char *word;} tools[4]={
             {AW_TOOL_REPAIR,AW_INV_TOOL,AW_INV_ACT_USE,"Use to repair items"},
             {AW_TOOL_PICK,AW_INV_TOOL|AW_INV_EQUIP,AW_INV_ACT_EQUIP,"Equip to pick locks"},
             {AW_TOOL_PROBE,AW_INV_TOOL|AW_INV_EQUIP,AW_INV_ACT_EQUIP,"Equip to disarm"},
             {AW_TOOL_PICK,AW_INV_TOOL|AW_INV_EQUIP,AW_INV_ACT_UNEQUIP,"Unequip"}};
         for(k=0;k<4;k++){
             memset(&tool,0,sizeof(tool));tool.flags=tools[k].flags;tool.tool_kind=tools[k].kind;
             assert(AW_InventoryItemAction(&tool,tools[k].action==AW_INV_ACT_UNEQUIP)==tools[k].action);
             assert(!strcmp(AW_InventoryItemActionWord(&tool,tools[k].action),tools[k].word));
             assert(strlen("Up/Down select")+3+strlen("E/Enter ")+strlen(tools[k].word)<=45);
         }
         /* INVENTORY-APPARATUS-ALCHEMY-WORD-74: an alchemy row's Use is named for what it does (the potion's Drink, the
          * root's Eat, the apparatus's Alchemy); every other kind keeps the plain word */
         for(i=0;i<KINDS;i++){
             int act=AW_InventoryItemAction(&kinds[i],0);const char *word=AW_InventoryItemActionWord(&kinds[i],act);
             if(!(kinds[i].flags&AW_INV_ALCHEMY)){assert(word==AW_InventoryActionWord(act));continue;}
             assert(act==AW_INV_ACT_USE && word);
             assert(!strcmp(word,kinds[i].alchemy_kind==AW_ALCHEMY_POTION?"Drink":
                                 kinds[i].alchemy_kind==AW_ALCHEMY_INGREDIENT?"Eat":"Alchemy"));
             assert(strlen("Up/Down select")+3+strlen("E/Enter ")+strlen(word)+3+strlen("D drop")<=45);   /* all three */
         }
         /* the word for the action alone, and no word for an alchemy row's other actions or a row's that is none */
         assert(!AW_InventoryItemActionWord(NULL,AW_INV_ACT_NONE) && !AW_InventoryItemActionWord(&kinds[7],AW_INV_ACT_NONE));
         assert(!strcmp(AW_InventoryItemActionWord(NULL,AW_INV_ACT_USE),"Use"));
         /* the notice's word for what was done (the window's "Drank <name>", "Ate <name>"; any other use "Used") */
         assert(!strcmp(AW_InventoryItemDoneWord(&kinds[2]),"Drank") && !strcmp(AW_InventoryItemDoneWord(&kinds[6]),"Ate"));
         assert(!strcmp(AW_InventoryItemDoneWord(&kinds[7]),"Used") && !strcmp(AW_InventoryItemDoneWord(NULL),"Used"));}
        AW_InventoryOpen();
        for(i=0;i<7;i++){   /* each row in turn: its own action, the drop key, no other row's action */
            if(i)AW_WorldUIKey(K_DOWNARROW,1);
            layout_draw();t=layout_find("Up/Down select");assert(t && t->y==184 && t->color==gold);
            if(want[i])assert(strstr(t->value,want[i]));else assert(!strstr(t->value,"E/Enter"));
            assert(strstr(t->value,"D drop"));
        }
        AW_WorldUIKey(K_HOME,1);
        AW_WorldUIKey('e',1);assert(AW_InventoryEquipped(&aw_state,"a_ring")==1);
        layout_draw();t=layout_find("Up/Down select");assert(t && strstr(t->value,"E/Enter unequip"));
        t=layout_find("Equipped");assert(t && t->color==high && t->x+t->width<=312-24 && t->y==57);   /* row 0 */
        assert(layout_find("A Ring")->x+layout_find("A Ring")->width<=t->x);         /* the name gives it room */
        /* INVENTORY-USE-NO-RESULT-NOTICE-72: the equip's result in the notice box, the line above the key line free */
        assert(layout_notice("Equipped A Ring") && layout_find("RMB actions") && !layout_find("Equipment updated."));
        /* a drop's result stays in the line above the key line, for its row (a refused drop, the player's plain line) */
        placement=0;debug_overlays=0;AW_WorldUIKey('d',1);placement=1;debug_overlays=1;
        layout_draw();t=layout_find("This item cannot be dropped here.");assert(t && t->y==160);
        AW_WorldUIKey(K_DOWNARROW,1);layout_draw();                                   /* the next ring: its own hint */
        t=layout_find("Up/Down select");assert(t && strstr(t->value,"E/Enter equip") && !strstr(t->value,"unequip"));
        assert(!layout_find("cannot be dropped") && layout_find("RMB actions"));
        AW_WorldUIKey(K_UPARROW,1);layout_draw();assert(layout_find("This item cannot be dropped here."));   /* its row, in time */
        test_clock+=4.1;layout_draw();
        assert(!layout_find("cannot be dropped") && layout_find("RMB actions") && !layout_notice("Equipped A Ring"));
        /* the scroll: the right button offers Use (its cast) and Read; E casts it and the window closes */
        for(i=0;i<3;i++)AW_WorldUIKey(K_DOWNARROW,1);
        layout_point(160,54+3*16+4);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
        assert(layout_find("Use") && layout_find("Read") && layout_find("Drop one"));
        AW_WorldUIKey('e',1);
        assert(cast_calls==1 && !strcmp(cast_id,"d_scroll") && !read_calls && !AW_InventoryActive() && key_dest==key_game);
        /* without casting in the build (no hook), a scroll is not cast and E does nothing; Read stays */
        aw_worldui_cast=NULL;AW_InventoryOpen();for(i=0;i<3;i++)AW_WorldUIKey(K_DOWNARROW,1);
        layout_draw();t=layout_find("Up/Down select");assert(t && !strstr(t->value,"E/Enter"));
        AW_WorldUIKey('e',1);assert(AW_InventoryActive() && cast_calls==1 && !read_calls);
        aw_worldui_cast=test_cast;
        AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey('e',1);
        assert(read_calls==1 && !strcmp(read_id,"e_book") && !AW_InventoryActive());
        AW_InventoryOpen();for(i=0;i<6;i++)AW_WorldUIKey(K_DOWNARROW,1);
        AW_WorldUIKey('e',1);assert(uses==1 && AW_InventoryActive());                 /* the root is used */
        layout_draw();assert(layout_notice("Ate G Root"));                           /* and the box says so */
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        aw_worldui_use=NULL;aw_worldui_read=NULL;aw_worldui_cast=NULL;kinds_mode=layout_capture=0;
        puts("inventory hints: equip, unequip with Equipped, use, a scroll's cast, read, none; the equip's and the root's notice; a drop's line keeps to its row and time pass");
    }
    /* DBG-WINDOW-KEYS-75: dbg inventory use and dbg inventory equip work this window with its own keys (the rules of
     * aw_winkeys_rules.c over the window's code): a potion drunk twice from another tab (Tab back to All), a ring put on
     * by its name and then refused as worn, a root eaten, a scroll cast by its hook (DBG-INVENTORY-USE-SCROLL-75: refused by
     * its script with the window kept, refused by the cast, cast and used up), the window's own refusal,
     * a thing not carried; the window closed after each. And the reason a shut window gives, the opening's own checks */
    {
        aw_winkeys_inventory_t w;int i;char id[40],name[64],key[16];unsigned long asks;
        kinds_fill();kinds_mode=1;layout_capture=0;layout_mode=sorting=scroll_mode=0;test_clock=600;
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,i==2?3:i==6?2:1));
        aw_worldui_use=test_use;aw_worldui_read=test_read;aw_worldui_cast=test_cast;uses=use_refused=cast_calls=read_calls=0;
        story_restricted=1;AW_InventoryOpen();
        assert(!AW_InventoryActive() && AW_InventoryWindowRows()==-1 && !strcmp(AW_InventoryShutReason(),"the story keeps the inventory shut"));
        story_restricted=0;aw_worldui_werewolf=test_werewolf;werewolf_form=1;AW_InventoryOpen();
        assert(!AW_InventoryActive() && !strcmp(AW_InventoryShutReason(),"the player is a werewolf (the inventory stays shut)"));
        werewolf_form=0;svs.clients[0].edict->v.health=0;AW_InventoryOpen();
        assert(!AW_InventoryActive() && !strcmp(AW_InventoryShutReason(),"the player is dead (health at or below 0)"));
        svs.clients[0].edict->v.health=100;key_dest=key_console;AW_InventoryOpen();
        assert(!AW_InventoryActive() && !strcmp(AW_InventoryShutReason(),"the console or a menu has the keys"));
        key_dest=key_game;asks=AW_InventoryOpenAsks();AW_InventoryOpen();
        assert(AW_InventoryActive() && AW_InventoryOpenAsks()==asks+1 && !AW_InventoryShutReason());
        assert(AW_InventoryWindowRows()==7 && AW_InventoryWindowCategory()==0 && AW_InventoryWindowSelected()==0);
        assert(AW_InventoryWindowRow(2,id,sizeof(id),name,sizeof(name)) && !strcmp(id,"c_potion") && !strcmp(name,"C Potion"));
        assert(!AW_InventoryWindowRow(7,id,sizeof(id),name,sizeof(name)) && !AW_InventoryWindowBox());
        assert(AW_InventoryWindowKind()==AW_WINKEYS_KIND_EQUIP && AW_InventoryWindowUseKey(key,sizeof(key))=='e' && !strcmp(key,"E"));
        AW_WorldUIKey(K_TAB,1);assert(AW_InventoryWindowCategory()==1);   /* another tab: the word goes back to All */
        wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"c_potion",2)==AW_WINKEYS_DONE);
        assert(uses==2 && AW_StateGet(&aw_state,AW_ITEM,"c_potion")==1 && !AW_InventoryActive() && key_dest==key_game);
        assert(!strcmp(wk_said,"inventory: use: done: 2 c_potion (\"C Potion\") with the inventory window's own keys (row 3 of 7, "
                               "All; E), carried 3 -> 1; the window said \"Drank C Potion\"; the inventory window closed\n"));
        AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"b ring",1)==AW_WINKEYS_DONE && AW_InventoryEquipped(&aw_state,"b_ring")==1);
        assert(!strcmp(wk_said,"inventory: equip: done: 1 b_ring (\"B Ring\") with the inventory window's own keys (row 2 of 7, "
                               "All; E), worn 0 -> 1; the window said \"Equipped B Ring\"; the inventory window closed\n"));
        AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"b_ring",1)==AW_WINKEYS_REFUSED && AW_InventoryEquipped(&aw_state,"b_ring")==1);
        assert(strstr(wk_said,"inventory: equip: REFUSED: already worn: b_ring") && !AW_InventoryActive());
        AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"G Root",1)==AW_WINKEYS_DONE && AW_StateGet(&aw_state,AW_ITEM,"g_root")==1);
        assert(strstr(wk_said,"carried 2 -> 1; the window said \"Ate G Root\""));
        AW_InventoryOpen();wk_fill(&w);
        aw_worldui_equip_script=test_book_script;script_takes=1;
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"d_scroll",1)==AW_WINKEYS_REFUSED && !cast_calls && !AW_InventoryActive());
        assert(strstr(wk_said,"the window refused: d_scroll (\"D Scroll\"): \"no line\" (the use key E): the inventory window "
                              "stayed open, the scroll was not cast"));
        script_takes=0;aw_worldui_equip_script=NULL;cast_refusal="the player is paralysed";AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"d_scroll",1)==AW_WINKEYS_REFUSED && cast_calls==1 && !AW_InventoryActive());
        assert(!strcmp(wk_said,"inventory: use: REFUSED: not cast: d_scroll (\"D Scroll\"): the player is paralysed (the use key "
                               "E), carried 1 -> 1; the inventory window closed\n"));
        cast_refusal=NULL;cast_takes=1;AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"d_scroll",1)==AW_WINKEYS_DONE && cast_calls==2 && !strcmp(cast_id,"d_scroll"));
        assert(!strcmp(wk_said,"inventory: use: done: 1 d_scroll (\"D Scroll\") with the inventory window's own keys (row 4 of 7, "
                               "All; E), carried 1 -> 0; the scroll was cast; the inventory window closed\n"));
        assert(!AW_InventoryActive() && key_dest==key_game);cast_takes=0;
        AW_InventoryOpen();wk_fill(&w);use_refused=1;
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"c_potion",1)==AW_WINKEYS_REFUSED && AW_StateGet(&aw_state,AW_ITEM,"c_potion")==1);
        assert(strstr(wk_said,"the window refused: c_potion (\"C Potion\"): \"Cannot use this item now.\" (the use key E)"));
        use_refused=0;AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"misc_skooma",1)==AW_WINKEYS_REFUSED && strstr(wk_said,"not carried: misc_skooma"));
        assert(!AW_InventoryActive() && key_dest==key_game);
        /* BOOK-PICTURE-MARKER-SHOWN-67: a book read with the window's own use key: in a fight the window's line and the
         * window kept (refused, then closed), else its reading closes the window and the reader opens it (test_read) */
        aw_worldui_in_combat=test_in_combat;fighting=1;read_calls=0;AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"E Book",1)==AW_WINKEYS_REFUSED && !read_calls && !AW_InventoryActive());
        assert(strstr(wk_said,"inventory: use: REFUSED: the window refused: e_book (\"E Book\"): \"You cannot read during "
                              "battle.\" (the use key E): the inventory window stayed open, nothing was opened in the reader"));
        fighting=0;AW_InventoryOpen();wk_fill(&w);
        assert(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"E Book",1)==AW_WINKEYS_DONE && read_calls==1 && !strcmp(read_id,"e_book"));
        assert(!strcmp(wk_said,"inventory: use: done: 1 e_book (\"E Book\") with the inventory window's own keys (row 4 of 6, "
                               "All; E), carried 1 -> 1; the reader opened it; the inventory window closed\n"));
        assert(!AW_InventoryActive() && key_dest==key_game && AW_StateGet(&aw_state,AW_ITEM,"e_book")==1);
        aw_worldui_in_combat=NULL;
        aw_worldui_use=NULL;aw_worldui_read=NULL;aw_worldui_cast=NULL;aw_worldui_werewolf=NULL;kinds_mode=0;
        puts("dbg inventory use and equip over the window's own code: drunk, put on, eaten, a scroll cast, a book read, refused by kind; the shut window's reasons");
    }
    /* INVENTORY-APPARATUS-ALCHEMY-WORD-74: the inventory says what an alchemy row's Use does, from the one word table
     * (aw_inventory.c AW_InventoryItemActionWord): a potion "Drink", an ingredient "Eat", a piece of apparatus "Alchemy",
     * the same in the key line ("E/Enter drink", "E/Enter eat", "E/Enter alchemy"), the right button's menu and the
     * information box's action button; and every piece of apparatus (a mortar and pestle; a skooma pipe, an alembic in
     * the game's records) opens the alchemy window by every route: the use key E, Enter, the double-click on its row, the
     * menu's Alchemy, the use key in the information box and the box's action button; the inventory closes first and the
     * apparatus stays carried. Before, the key line and the box said "Use" for all three and the menu "Use" for the
     * apparatus. */
    {
        static const struct {int kind;const char *key,*word;} rows[4]={{2,"E/Enter drink","Drink"},{6,"E/Enter eat","Eat"},
            {7,"E/Enter alchemy","Alchemy"},{8,"E/Enter alchemy","Alchemy"}};   /* listed by name: rows 0 to 3 */
        const layout_text_t *t;aw_iteminfo_t *mirror;aw_iteminfo_extra_t mx;aw_layout_t l;
        int i,k,route,opens,x,y,w,h,box[4],visible;
        kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=460;
        memset(&aw_state,0,sizeof(aw_state));
        for(k=0;k<4;k++)assert(AW_ItemAdd(&aw_state,kinds[rows[k].kind].id,1));
        aw_worldui_use=test_alchemy_use;aw_worldui_alchemy_open=test_alchemy_open;uses=use_refused=alchemy_opens=0;
        for(k=0;k<4;k++){
            /* the key line, the menu and the information box say the row's one word; never "Use" */
            AW_InventoryOpen();for(i=0;i<k;i++)AW_WorldUIKey(K_DOWNARROW,1);
            layout_draw();t=layout_find("Up/Down select");
            assert(t && strstr(t->value,rows[k].key) && !strstr(t->value,"E/Enter use") && strstr(t->value,"D drop"));
            layout_point(160,54+k*16+4);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
            assert(layout_is(rows[k].word) && !layout_is("Use") && layout_is("Drop one") && layout_is("Info"));
            layout_point(20,100);click();                                    /* a click beside it shuts the menu */
            layout_draw();assert(!layout_is(rows[k].word));
            button_labels[0]=0;AW_WorldUIKey('p',1);layout_count=0;draw();
            {char want[32];snprintf(want,sizeof(want),"|%s|",rows[k].word);assert(strstr(button_labels,want));}
            assert(!strstr(button_labels,"|Use|"));
            AW_WorldUIKey(K_ESCAPE,1);assert(AW_InventoryActive());
            AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        }
        assert(!uses && !alchemy_opens);   /* looking used nothing */
        /* each piece of apparatus, by each route: the window opens once, the inventory is closed, the piece kept */
        for(k=2;k<4;k++)for(route=0;route<6;route++){
            const char *id=kinds[rows[k].kind].id;
            opens=alchemy_opens;test_clock+=1;
            AW_InventoryOpen();for(i=0;i<k;i++)AW_WorldUIKey(K_DOWNARROW,1);
            switch(route){
            case 0:AW_WorldUIKey('e',1);break;                               /* the use key */
            case 1:AW_WorldUIKey(K_ENTER,1);break;                           /* its other key */
            case 2:assert(rows_rect(id,&x,&y,&w,&h));layout_point(x+w/2,y+h/2);click();click();break;   /* double-click */
            case 3:   /* the right button's menu: Alchemy */
                layout_point(160,54+k*16+4);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
                t=layout_is("Alchemy");assert(t);layout_point(t->x+2,t->y+2);click();break;
            case 4:AW_WorldUIKey('p',1);AW_WorldUIKey('e',1);break;          /* the use key in the information box */
            case 5:   /* the information box's action button, where the box lays it out for this item */
                memset(&mx,0,sizeof(mx));mx.count=1;
                mirror=AW_ItemInfoOpen(&kinds[rows[k].kind],&mx,"Alchemy");assert(mirror && !strcmp(mirror->action,"Alchemy"));
                AW_ItemInfoLayout(mirror,&l,box,&visible);AW_ItemInfoClose(mirror);assert(l.buttons==2);
                AW_WorldUIKey('p',1);layout_point(l.button[1][0]+4,l.button[1][1]+4);click();break;
            }
            assert(alchemy_opens==opens+1 && !AW_InventoryActive() && key_dest==key_game);
            assert(AW_StateGet(&aw_state,AW_ITEM,id)==1 && !uses);
        }
        aw_worldui_use=NULL;aw_worldui_alchemy_open=NULL;kinds_mode=layout_capture=0;
        puts("inventory alchemy words: drink, eat, alchemy in the key line, the menu and the box; a mortar and a skooma pipe open the alchemy window by E, Enter, the double-click, the menu, the box's key and its button pass");
    }
    /* INVENTORY-ITEM-INFO-67: P (the information key, named in the key line) opens the selected item's box over the
     * window; Esc, I and OK close it and keep the window; the use key in it does the item's action (Equip) and closes
     * it; the right button's Info opens it; a book's box shows its text (the reader's hook, read once) and scrolls
     * without moving the list */
    {
        aw_iteminfo_t *mirror;aw_iteminfo_extra_t mx;aw_layout_t l;int i,t[4],visible;
        kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=500;
        kinds[0].value=120;   /* the ring's one line: a value (a weight or a value of 0 is left out, as the original) */
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
        aw_worldui_read=test_read;aw_worldui_book_text=test_book_text;book_calls=read_calls=0;
        AW_InventoryOpen();layout_draw();assert(layout_find("P info") && layout_find("P info")->y==176);
        AW_WorldUIKey('p',1);layout_count=0;draw();assert(layout_find("Value: 120") && AW_InventoryActive());
        AW_WorldUIKey(K_ESCAPE,1);assert(AW_InventoryActive());layout_count=0;draw();assert(!layout_find("Value: 120"));
        AW_WorldUIKey('p',1);AW_WorldUIKey('i',1);assert(AW_InventoryActive());   /* I in the box: back to the window */
        layout_count=0;draw();assert(!layout_find("Value: 120"));
        AW_WorldUIKey('p',1);AW_WorldUIKey('e',1);                                /* the box's action: Equip */
        assert(AW_InventoryEquipped(&aw_state,"a_ring")==1 && AW_InventoryActive());
        layout_count=0;draw();assert(!layout_find("Value: 120"));
        assert(layout_notice("Equipped A Ring"));   /* INVENTORY-USE-NO-RESULT-NOTICE-72: the box's action says so too */
        /* ITEM-VIEW-ENTER-UNEQUIPS-67, the whole window: P on the worn ring, then Enter (one of the window's use keys)
         * closes the box and leaves the ring worn and the window open; before 054bdc006 it unequipped the ring */
        AW_WorldUIKey('p',1);layout_count=0;draw();assert(layout_find("Value: 120"));
        AW_WorldUIKey(K_ENTER,1);
        assert(AW_InventoryActive() && AW_InventoryEquipped(&aw_state,"a_ring")==1);
        layout_count=0;draw();assert(!layout_find("Value: 120"));
        /* OK, clicked where the helper lays out the window's box for the worn ring (sized to what it shows: the same
         * item and extras give the same box) */
        memset(&mx,0,sizeof(mx));mx.count=1;
        mirror=AW_ItemInfoOpen(&kinds[0],&mx,"Unequip");assert(mirror && !strcmp(mirror->text,"Value: 120"));
        assert(mirror->box[2]<AW_ITEMINFO_W && mirror->box[3]<AW_ITEMINFO_H);   /* sized to its line, not the whole area */
        AW_ItemInfoLayout(mirror,&l,t,&visible);AW_ItemInfoClose(mirror);
        AW_WorldUIKey('p',1);layout_point(l.button[0][0]+4,l.button[0][1]+4);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);
        assert(AW_InventoryActive() && AW_InventoryEquipped(&aw_state,"a_ring")==1);
        layout_count=0;draw();assert(!layout_find("Value: 120"));
        /* the book: its text in the box, read once; End scrolls the box, not the list */
        for(i=0;i<4;i++)AW_WorldUIKey(K_DOWNARROW,1);
        AW_WorldUIKey('p',1);assert(book_calls==1);layout_count=0;draw();assert(layout_find("First words of the book."));
        AW_WorldUIKey(K_END,1);layout_count=0;draw();assert(!layout_find("First words of the book."));
        AW_WorldUIKey(K_ESCAPE,1);AW_WorldUIKey('e',1);assert(read_calls==1 && !strcmp(read_id,"e_book"));   /* E: Read */
        /* the right button's menu ends in Info */
        AW_InventoryOpen();layout_point(160,54+4);AW_WorldUIKey(K_MOUSE3,1);layout_draw();
        {const layout_text_t *info=layout_find("Info");assert(info);
         layout_point(info->x+2,info->y+2);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);}
        layout_count=0;draw();assert(layout_find("Value: 120"));
        AW_WorldUIKey(K_ESCAPE,1);AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        aw_worldui_read=NULL;aw_worldui_book_text=NULL;kinds_mode=layout_capture=0;
        puts("inventory information box: P, Esc, I, Enter keeps the worn ring, OK, the use key's action, the right button's Info, a book's text and its scroll pass");
    }
    /* INVENTORY-HOVER-NO-ITEM-INFO-73 / INVENTORY-ITEM-INFO-STYLE2-66: style 2's tip and keys, style 1 kept */
    stolen_section();tip_section();style2_keys_section();style1_kept_section();keys_section();inventory_style(1);
    /* SCRIPTED-ITEMS-IN-PLAY-70 (BOOK-USE-SKIPS-SCRIPT-70): a book's Read and a Cast Once scroll's Use ask the item's
     * script first (OpenMW 0.53 mwgui/inventorywindow.cpp useItem): when it takes the use (its PCSkipEquip, the hook's
     * phase AW_EQUIP_SCRIPT_BOOK answering 1) nothing is read or cast and the window stays; else the book is read and
     * the scroll cast, each after its script was asked once. Before, the window read and cast with no word to it. */
    {
        int i;
        kinds_fill();kinds_mode=1;layout_capture=0;layout_mode=sorting=scroll_mode=0;test_clock=600;
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
        aw_worldui_read=test_read;aw_worldui_cast=test_cast;aw_worldui_equip_script=test_book_script;
        read_calls=cast_calls=script_calls=0;script_takes=1;
        AW_InventoryOpen();for(i=0;i<4;i++)AW_WorldUIKey(K_DOWNARROW,1);   /* E Book */
        AW_WorldUIKey('e',1);
        assert(script_calls==1 && script_phase==AW_EQUIP_SCRIPT_BOOK && !strcmp(script_id,"e_book"));
        assert(!read_calls && AW_InventoryActive());                          /* taken by its script: not read */
        script_takes=0;AW_WorldUIKey('e',1);
        assert(script_calls==2 && read_calls==1 && !strcmp(read_id,"e_book") && !AW_InventoryActive());
        script_takes=1;AW_InventoryOpen();for(i=0;i<3;i++)AW_WorldUIKey(K_DOWNARROW,1);   /* D Scroll */
        AW_WorldUIKey('e',1);
        assert(script_calls==3 && !strcmp(script_id,"d_scroll") && !cast_calls && AW_InventoryActive());
        script_takes=0;AW_WorldUIKey('e',1);
        assert(script_calls==4 && cast_calls==1 && !strcmp(cast_id,"d_scroll") && !AW_InventoryActive());
        aw_worldui_read=NULL;aw_worldui_cast=NULL;aw_worldui_equip_script=NULL;kinds_mode=0;
        puts("inventory book use: the item's script asked before Read and a scroll's Use; its PCSkipEquip keeps the window, else read or cast pass");
    }
    /* INVENTORY-ROW-NO-HOVER-73: the row under the pointer has its name drawn in the original's over colour for text
     * (Morrowind.ini color_normal_over; OpenMW's text lists' highlighted state), in the pressed colour
     * (color_normal_pressed) while the left button went down on it and is held there, and in the plain gold elsewhere;
     * nothing is lit beside the list or under the right button's menu. DBG-WINDOW-TARGETS-73 (dbg invrows): the rows'
     * rectangles, ids, counts and the lit row; the layout generation moves with the sort; a double-click at the centre
     * of the rectangle it reports equips that row's item. */
    {
        const layout_text_t *t;const char *p;int i,x,y,w,h;unsigned long gen0,gen1,asked0;
        int gold=AW_UIColor(223,199,144),over=AW_UIColor(223,201,159),pressed=AW_UIColor(243,237,221);
        assert(gold!=over && over!=pressed && inv_rows_command);   /* the fixture's palette tells the three apart */
        kinds_fill();kinds_mode=1;layout_capture=1;layout_mode=sorting=scroll_mode=0;test_clock=700;
        kinds[0].subtype=kinds[1].subtype=8;                           /* the rings are rings (clothing type 8) */
        aw_worldui_sound=test_sound;sound_count=0;sound_answer=1;
        asked0=sounds_asked();                    /* the window's count runs from the start: the blocks above asked too */
        memset(&aw_state,0,sizeof(aw_state));
        for(i=0;i<7;i++)assert(AW_ItemAdd(&aw_state,kinds[i].id,1));
        AW_InventoryOpen();
        layout_point(200,54+16+8);layout_draw();                       /* the middle of row 1, B Ring */
        t=layout_find("B Ring");assert(t && t->color==over);
        t=layout_find("A Ring");assert(t && t->color==gold);t=layout_find("C Potion");assert(t && t->color==gold);
        console_log[0]=0;inv_rows_command();
        assert(strstr(console_log,"Inv rows: generation ") && strstr(console_log,"category 0 All, sort name, 7 items, top 0, selection 0"));
        assert(strstr(console_log,"Inv row 0: 130 54 172 16 count 1 worn 0 id \"a_ring\" name \"A Ring\""));
        assert(strstr(console_log,"Inv row 5: 130 134 172 16 count 1 worn 0 id \"f_rock\" name \"F Rock\""));
        assert(!strstr(console_log,"Inv row 6:"));                    /* six rows in view */
        assert(strstr(console_log,"Inv hover: row 1 id \"b_ring\" (over)"));
        AW_WorldUIKey(K_MOUSE1,1);layout_draw();                       /* the button down on it: pressed */
        assert(layout_find("B Ring")->color==pressed && layout_find("A Ring")->color==gold);
        console_log[0]=0;inv_rows_command();
        assert(strstr(console_log,"selection 1") && strstr(console_log,"Inv hover: row 1 id \"b_ring\" (pressed)"));
        AW_WorldUIKey(K_MOUSE1,0);layout_draw();assert(layout_find("B Ring")->color==over);   /* released: over */
        test_clock+=1;
        layout_point(60,78);layout_draw();                             /* beside the list (the picture): none */
        for(i=0;i<6;i++)assert(layout_find(kinds[i].name)->color==gold);
        console_log[0]=0;AW_InventoryHoverReport();assert(strstr(console_log,"Inv hover: none (off the list)"));
        layout_point(200,54+8);AW_WorldUIKey(K_MOUSE1,1);              /* down on row 0, held, moved to row 2 */
        layout_point(200,54+32+8);layout_draw();
        assert(layout_find("C Potion")->color==over && layout_find("A Ring")->color==gold);
        AW_WorldUIKey(K_MOUSE1,0);test_clock+=1;
        layout_point(200,54+8);AW_WorldUIKey(K_MOUSE3,1);layout_draw();  /* the right button's menu over the list */
        assert(layout_find("A Ring")->color==gold && layout_find("Equip"));
        console_log[0]=0;AW_InventoryHoverReport();assert(strstr(console_log,"Inv hover: none (menu open)"));
        AW_WorldUIKey(K_ESCAPE,1);assert(!AW_InventoryActive());
        console_log[0]=0;inv_rows_command();assert(strstr(console_log,"Inv rows: no inventory open"));
        /* the generation: the sort moves it (the rows stand elsewhere), a draw alone does not */
        AW_InventoryOpen();layout_draw();
        console_log[0]=0;inv_rows_command();p=strstr(console_log,"generation ");assert(p && sscanf(p,"generation %lu",&gen0)==1);
        layout_draw();console_log[0]=0;inv_rows_command();p=strstr(console_log,"generation ");
        assert(p && sscanf(p,"generation %lu",&gen1)==1 && gen1==gen0);
        AW_WorldUIKey('o',1);console_log[0]=0;inv_rows_command();p=strstr(console_log,"generation ");
        assert(p && sscanf(p,"generation %lu",&gen1)==1 && gen1!=gen0 && strstr(console_log,"sort value"));
        AW_WorldUIKey('o',1);AW_WorldUIKey('o',1);AW_WorldUIKey('o',1);test_clock+=1;
        /* the scripted click: a double-click at the centre of the rectangle reported for row 1 equips B Ring */
        console_log[0]=0;inv_rows_command();p=strstr(console_log,"Inv row 1: ");
        assert(p && sscanf(p,"Inv row 1: %d %d %d %d",&x,&y,&w,&h)==4 && strstr(p,"id \"b_ring\""));
        layout_point(x+w/2,y+h/2);click();click();
        assert(AW_InventoryEquipped(&aw_state,"b_ring")==1 && AW_InventoryActive());
        layout_draw();assert(layout_notice("Equipped B Ring"));
        console_log[0]=0;inv_rows_command();assert(strstr(console_log,"worn 1 id \"b_ring\""));
        /* SOUND PARITY: the hover, the presses and the select clicks above asked for no sound (a click on a row selects
         * it; the original's picks the item up, which this window does not do: INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73);
         * the equip asked for the ring's up sound (OpenMW clothing.cpp 233-235, getUpSoundId 118-128) */
        assert(sound_count==1 && !strcmp(sound_ids[0],"Item Ring Up"));
        assert(strstr(console_log,"Inv sound: last \"Item Ring Up\" played, ") && sounds_asked()==asked0+1);
        /* taken off by the same double-click: its down sound (inventorywindow.cpp equipItem 467-484) */
        test_clock+=1;assert(rows_rect("b_ring",&x,&y,&w,&h));layout_point(x+w/2,y+h/2);click();click();
        assert(!AW_InventoryEquipped(&aw_state,"b_ring") && sound_count==2 && !strcmp(sound_ids[1],"Item Ring Down"));
        /* the player's table without the row: asked, not played, and the report says so */
        sound_answer=0;test_clock+=1;assert(rows_rect("a_ring",&x,&y,&w,&h));layout_point(x+w/2,y+h/2);click();click();
        assert(AW_InventoryEquipped(&aw_state,"a_ring")==1 && sound_count==3 && !strcmp(sound_ids[2],"Item Ring Up"));
        console_log[0]=0;inv_rows_command();
        assert(strstr(console_log,"Inv sound: last \"Item Ring Up\" not played (not in this build's sound table"));
        sound_answer=1;
        /* a category tab is a button: Menu Click (mousemanager.cpp 178-185); the Tab key's switch too (OpenMW's pad
         * switches its filter with Menu Click, inventorywindow.cpp 1059-1086) */
        layout_point(140,26);click();assert(sound_count==4 && !strcmp(sound_ids[3],"Menu Click"));
        AW_WorldUIKey(K_TAB,1);assert(sound_count==5 && !strcmp(sound_ids[4],"Menu Click"));
        for(i=0;i<7;i++)AW_WorldUIKey(K_TAB,1);                        /* round to All again */
        assert(sound_count==12 && !strcmp(sound_ids[11],"Menu Click"));
        /* the click sound switched off (UI-CLICK-SOUND-TOGGLE-73): a tab's click and the Tab key switch the filter as
         * before and ask for Menu Click, which is not played; the report says why; on again, it plays */
        {
            unsigned long before=sounds_asked();
            click_on=0;layout_point(140,26);click();AW_WorldUIKey(K_TAB,1);assert(sound_count==12);
            assert(sounds_asked()==before+2);
            assert(strstr(console_log,"Inv sound: last \"Menu Click\" not played (the menu click sound is off"));
            for(i=0;i<6;i++)AW_WorldUIKey(K_TAB,1);                    /* silent; the next Tab is back on All */
            click_on=1;AW_WorldUIKey(K_TAB,1);assert(sound_count==13 && !strcmp(sound_ids[12],"Menu Click"));
            assert(sounds_asked()==before+9);
            sound_count=12;asked0+=9;      /* the checks below count without this block's asks (8 silent, 1 played) */
        }
        /* the right button's menu: Menu Click on the entry, then its action's sound (none for Info) */
        test_clock+=1;menu_choose("Info");assert(sound_count==13 && !strcmp(sound_ids[12],"Menu Click"));
        AW_WorldUIKey(K_ESCAPE,1);assert(AW_InventoryActive());
        /* DROP-PLAYS-USE-SOUND-78: a drop plays the item's down sound once, the put-down; never the pick's up sound
         * before it (before: Item Misc Up then Item Misc Down; a potion's pair read as drinking it); a refused drop none */
        test_clock+=1;assert(rows_rect("f_rock",&x,&y,&w,&h));layout_point(x+w/2,y+h/2);click();
        placement=0;AW_WorldUIKey('d',1);assert(sound_count==13 && AW_StateGet(&aw_state,AW_ITEM,"f_rock")==1);
        placement=1;AW_WorldUIKey('d',1);assert(AW_StateGet(&aw_state,AW_ITEM,"f_rock")==0);
        assert(sound_count==14 && !strcmp(sound_ids[13],"Item Misc Down"));
        for(i=0;i<sound_count;i++)assert(!strstr(sound_ids[i]," Up") || i<13);
        console_log[0]=0;inv_rows_command();assert(strstr(console_log,"Inv sound: last \"Item Misc Down\" played, "));
        assert(sounds_asked()==asked0+14);
        /* A potion and an ingredient each leave the inventory with no use
         * or handling cue. The rock above proves the sound hook is active. */
        for(i=2;i<=6;i+=4){
            test_clock+=1;assert(rows_rect(kinds[i].id,&x,&y,&w,&h));
            layout_point(x+w/2,y+h/2);click();
            assert(AW_StateGet(&aw_state,AW_ITEM,kinds[i].id)==1);
            AW_WorldUIKey('d',1);
            assert(AW_StateGet(&aw_state,AW_ITEM,kinds[i].id)==0);
            assert(sound_count==14 && sounds_asked()==asked0+14);
        }
        AW_WorldUIKey('i',1);assert(!AW_InventoryActive());
        console_log[0]=0;inv_rows_command();
        assert(strstr(console_log,"Inv rows: no inventory open") && strstr(console_log,"Inv sound: last \"Item Misc Down\""));
        aw_worldui_sound=NULL;kinds_mode=layout_capture=0;
        puts("inventory row under the pointer: over, pressed while held, none beside the list or under the menu; dbg invrows rectangles, ids, generation and a double-click at a reported row's centre pass");
        puts("inventory sounds: equip up, unequip down, a rock down once, potion and ingredient drops silent, Menu Click on a tab and a menu entry, none on a select click or a refusal; dbg invrows names the last pass");
    }
    /* SOUND PARITY (DBG-WINDOW-TARGETS-73): every kind's up and down sound, the ids OpenMW 0.51 names (aw_inventory.c) */
    {
        aw_inventory_item_t it;
        static const struct {int weapon;const char *up;} weapons[]={{1,"Item Weapon Shortblade Up"},
            {2,"Item Weapon Longblade Up"},{3,"Item Weapon Longblade Up"},{4,"Item Weapon Blunt Up"},{6,"Item Weapon Blunt Up"},
            {7,"Item Weapon Spear Up"},{8,"Item Weapon Blunt Up"},{9,"Item Weapon Blunt Up"},{10,"Item Weapon Bow Up"},
            {11,"Item Weapon Crossbow Up"},{12,"Item Weapon Blunt Up"},{13,"Item Ammo Up"},{14,"Item Ammo Up"}};
        size_t k;
        assert(!AW_InventoryItemSound(NULL,1));
        memset(&it,0,sizeof(it));it.category=AW_INV_WEAPON;
        assert(!AW_InventoryItemSound(&it,1));                         /* a weapon row without its type */
        for(k=0;k<sizeof(weapons)/sizeof(weapons[0]);k++){it.weapon=weapons[k].weapon;assert(!strcmp(AW_InventoryItemSound(&it,1),weapons[k].up));}
        it.weapon=1;assert(!strcmp(AW_InventoryItemSound(&it,0),"Item Weapon Shortblade Down"));
        memset(&it,0,sizeof(it));it.category=AW_INV_ARMOUR;
        it.shield_class=0;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Armor Light Up"));
        it.shield_class=1;assert(!strcmp(AW_InventoryItemSound(&it,0),"Item Armor Medium Down"));
        it.shield_class=2;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Armor Heavy Up"));
        memset(&it,0,sizeof(it));it.category=AW_INV_CLOTHING;it.subtype=2;
        assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Clothes Up") && !strcmp(AW_InventoryItemSound(&it,0),"Item Clothes Down"));
        it.subtype=8;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Ring Up"));
        it.subtype=9;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Clothes Up"));   /* an amulet: the clothes' */
        memset(&it,0,sizeof(it));it.category=AW_INV_MISC;strcpy(it.id,"misc_rock");
        assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Misc Up"));
        strcpy(it.id,"Gold_025");assert(!strcmp(AW_InventoryItemSound(&it,0),"Item Gold Down"));
        strcpy(it.id,"gold_dae_cursed_001");assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Misc Up"));   /* misc.cpp isGold */
        strcpy(it.id,"torch");it.flags=AW_INV_LIGHT;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Misc Up"));
        it.flags=AW_INV_TOOL;it.tool_kind=AW_TOOL_PICK;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Lockpick Up"));
        it.tool_kind=AW_TOOL_PROBE;assert(!strcmp(AW_InventoryItemSound(&it,0),"Item Probe Down"));
        it.tool_kind=AW_TOOL_REPAIR;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Repair Up"));
        it.flags=AW_INV_ALCHEMY;it.tool_kind=AW_TOOL_NONE;it.alchemy_kind=AW_ALCHEMY_APPARATUS;
        assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Apparatus Up"));
        memset(&it,0,sizeof(it));it.category=AW_INV_BOOK;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Book Up"));
        it.category=AW_INV_POTION;assert(!strcmp(AW_InventoryItemSound(&it,0),"Item Potion Down"));
        it.category=AW_INV_INGREDIENT;assert(!strcmp(AW_InventoryItemSound(&it,1),"Item Ingredient Up"));
        it.category=AW_INV_ALL;assert(!AW_InventoryItemSound(&it,1));
        /* PICKPROBE-HELD-MODEL-70: readied or put away in the right hand: a weapon's and a lockpick's or probe's sound
         * only (OpenMW 0.51 character.cpp updateWeaponState, isWeaponOrToolType) */
        assert(!AW_InventoryReadySound(NULL,1));
        memset(&it,0,sizeof(it));it.category=AW_INV_WEAPON;it.weapon=2;
        assert(!strcmp(AW_InventoryReadySound(&it,1),"Item Weapon Longblade Up"));
        assert(!strcmp(AW_InventoryReadySound(&it,0),"Item Weapon Longblade Down"));
        it.weapon=12;assert(!strcmp(AW_InventoryReadySound(&it,1),"Item Weapon Blunt Up"));   /* thrown */
        it.weapon=13;assert(!AW_InventoryReadySound(&it,1));it.weapon=14;assert(!AW_InventoryReadySound(&it,0));
        it.weapon=0;assert(!AW_InventoryReadySound(&it,1));
        memset(&it,0,sizeof(it));it.category=AW_INV_MISC;it.flags=AW_INV_TOOL;it.tool_kind=AW_TOOL_PICK;
        assert(!strcmp(AW_InventoryReadySound(&it,1),"Item Lockpick Up") && !strcmp(AW_InventoryReadySound(&it,0),"Item Lockpick Down"));
        it.tool_kind=AW_TOOL_PROBE;
        assert(!strcmp(AW_InventoryReadySound(&it,1),"Item Probe Up") && !strcmp(AW_InventoryReadySound(&it,0),"Item Probe Down"));
        it.tool_kind=AW_TOOL_REPAIR;assert(!AW_InventoryReadySound(&it,1));             /* never readied */
        it.flags=AW_INV_LIGHT;it.tool_kind=AW_TOOL_NONE;assert(!AW_InventoryReadySound(&it,1));
        memset(&it,0,sizeof(it));it.category=AW_INV_ARMOUR;it.subtype=8;assert(!AW_InventoryReadySound(&it,1));
        memset(&it,0,sizeof(it));it.category=AW_INV_POTION;assert(!AW_InventoryReadySound(&it,0));
        puts("inventory item sounds: every kind's up and down id as OpenMW names it passes");
    }
    return 0;
}
