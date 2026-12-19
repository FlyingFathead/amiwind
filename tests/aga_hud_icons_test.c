/* SPDX-License-Identifier: GPL-3.0-only
 * The UI icon table and the HUD weapon/magic boxes (aw_icons.c), with synthetic
 * pictures only: lookup, one load per key change, composition and bars, and the
 * original window title bar (UI-WINDOW-TITLE-BAR-42). */
#include "quakedef.h"
#include "aw_icons.h"
#include "aw_inventory.h"
#include "aw_story.h"
#include <assert.h>
viddef_t vid;
aw_state_t aw_state;
int (*aw_hud_item_boxes)(int y,int channels);
int (*aw_title_bar)(int x,int y,int w,const char *title);
int (*aw_title_plaque)(int x,int y,int w,int *plaque_x,int *plaque_w);
const char *(*aw_hand_to_hand_name)(void);
int (*aw_inventory_row_icon)(int slot,const char *id,int equipped,int x,int y);
static byte screen[200][320];
static int opens,placeholders,armed,selected;
static const char *armed_id="steel longsword";
static float condition=.5f,charge=5;
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's hand-to-hand picture (hud:werewolf, colour 25); built with
 * -DAW_TEST_NO_WERE_ROW the table has none, as an image without Bloodmoon or built before v0.0.74
 * (tests/test_werewolf_first_person_view.py) */
/* HUD-WEAPON-BOX-FIST-WITH-PICK-75: a lockpick's inventory picture (inv:pick_apprentice_01, colour 26) and a probe's
 * HUD picture (item:probe_journeyman_01, colour 27) */
#ifndef AW_TEST_NO_WERE_ROW
static const char *keys[]={"hud:bar","hud:box","hud:sneak","hud:track:magic","hud:track:weapon","hud:werewolf","inv:iron claymore","inv:pick_apprentice_01","inv:steel longsword","inv:steel longsword:equip","item:probe_journeyman_01","item:steel longsword","item:test_ring","skill:26","ui:head:block","ui:head:left","ui:head:right"};
static const int sizes[][3]={{20,4,11},{20,20,12},{18,18,23},{18,2,13},{18,2,14},{18,18,25},{16,16,24},{16,16,26},{16,16,21},{16,16,22},{18,18,27},{18,18,15},{18,18,16},{18,18,17},{154,12,18},{1,12,19},{1,12,20}};
#define ROWS 17
#else
static const char *keys[]={"hud:bar","hud:box","hud:sneak","hud:track:magic","hud:track:weapon","inv:iron claymore","inv:pick_apprentice_01","inv:steel longsword","inv:steel longsword:equip","item:probe_journeyman_01","item:steel longsword","item:test_ring","skill:26","ui:head:block","ui:head:left","ui:head:right"};
static const int sizes[][3]={{20,4,11},{20,20,12},{18,18,23},{18,2,13},{18,2,14},{16,16,24},{16,16,26},{16,16,21},{16,16,22},{18,18,27},{18,18,15},{18,18,16},{18,18,17},{154,12,18},{1,12,19},{1,12,20}};
#define ROWS 16
#endif
static int sneaking;
int AW_MoveSneaking(void){return sneaking;}
int aw_move_werewolf;   /* aw_move.c: the player's werewolf form */
/* AREA-TABLES-59: no area tables in this test (aw_inventory.c is not linked): every picture comes from the table */
int AW_AreaIcon(const char *key,int *w,int *h,unsigned char *pixels,int maxw,int maxh){
    (void)key;(void)w;(void)h;(void)pixels;(void)maxw;(void)maxh;return 0;}
void AW_AreaIconFallback(const char *key){(void)key;}
int (*aw_area_picture_read)(const char *key,int *w,int *h,unsigned char *pixels,int maxw,int maxh);
static FILE *memory(const byte *p,int n,FILE **out){FILE *f=tmpfile();assert(f);assert(fwrite(p,1,n,f)==(size_t)n);fseek(f,0,SEEK_SET);*out=f;return f;}
/* pack_mode 1: the AWL2 table into one pack (gfx/icons.awp), as the builder writes it. */
static int pack_mode;
static void put_u32(byte *p,unsigned n){p[0]=n;p[1]=n>>8;p[2]=n>>16;p[3]=n>>24;}
int COM_FOpenFile(char *path,FILE **out){
    static byte buf[8+ROWS*160],pic[8+320*16],pack[8+ROWS*(8+320*16)];int i,at,n;
    opens++;*out=NULL;
    if(!strcmp(path,"gfx/icons.awl")){
        memset(buf,0,sizeof(buf));memcpy(buf,pack_mode?"AWL2":"AWL1",4);buf[4]=ROWS;
        for(i=0,at=8;i<ROWS;i++){
            strcpy((char *)buf+8+i*160,keys[i]);memset(buf+8+i*160+128,sizes[i][2],32);
            if(pack_mode){n=8+sizes[i][0]*sizes[i][1];put_u32(buf+8+i*160+120,at);put_u32(buf+8+i*160+124,n);at+=n;}
        }
        memory(buf,sizeof(buf),out);return sizeof(buf);
    }
    if(pack_mode && !strcmp(path,"gfx/icons.awp")){
        memcpy(pack,"AWP1",4);put_u32(pack+4,ROWS);
        for(i=0,at=8;i<ROWS;i++){
            n=sizes[i][0]*sizes[i][1];memcpy(pack+at,"AWI1",4);pack[at+4]=sizes[i][0];pack[at+5]=0;pack[at+6]=sizes[i][1];pack[at+7]=0;
            memset(pack+at+8,sizes[i][2],n);at+=8+n;
        }
        memory(pack,at,out);return at;
    }
    if(pack_mode)return -1;
    for(i=0;i<ROWS;i++){
        char want[40];sprintf(want,"gfx/icon/%02x%02x%02x%02x%02x%02x%02x%02x.awi",sizes[i][2],sizes[i][2],sizes[i][2],
            sizes[i][2],sizes[i][2],sizes[i][2],sizes[i][2],sizes[i][2]);
        if(!strcmp(path,want)){
            int n=sizes[i][0]*sizes[i][1];memcpy(pic,"AWI1",4);pic[4]=sizes[i][0];pic[5]=0;pic[6]=sizes[i][1];pic[7]=0;
            memset(pic+8,sizes[i][2],n);memory(pic,8+n,out);return 8+n;
        }
    }
    return -1;
}
double Sys_FloatTime(void){static double t;return t+=.001;}
static cvar_t *icons_cvar;
void Cvar_RegisterVariable(cvar_t *v){v->value=atof(v->string);if(!strcmp(v->name,"aw_hud_icons"))icons_cvar=v;}
static void (*magic_cmd)(void);
void Cmd_AddCommand(char *name,xcommand_t f){if(!strcmp(name,"aw_magic"))magic_cmd=f;}
void Con_Printf(char *fmt,...){(void)fmt;}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
cmd_source_t cmd_source=src_command;server_t sv;server_static_t svs;
static int argc_value;static char *argv_value[4];
int Cmd_Argc(void){return argc_value;}
char *Cmd_Argv(int i){return i<argc_value?argv_value[i]:"";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float Q_atof(char *s){return (float)atof(s);}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){(void)id;(void)out;return 0;}
int AW_MagicSelect(aw_state_t *s,const aw_inventory_item_t *i){(void)s;(void)i;return 0;}
void AW_MagicClear(aw_state_t *s){(void)s;}
int AW_MagicSetCharge(aw_state_t *s,const aw_inventory_item_t *i,float v){(void)s;(void)i;(void)v;return 0;}
void AW_UIHudPlaceholders(int y,int channels){(void)y;(void)channels;placeholders++;}
int AW_UIWidth(const char *text){return 8*(int)strlen(text);}
static int text_x=-1,text_y,text_w,text_h;
void AW_UITextCentred(int x,int y,int w,int h,const char *text,int c){(void)text;(void)c;text_x=x;text_y=y;text_w=w;text_h=h;}
void AW_UIFill(int x,int y,int w,int h,int c){int i,j;for(j=y;j<y+h;j++)for(i=x;i<x+w;i++)screen[j][i]=(byte)c;}
/* HUD-WEAPON-BOX-FIST-WITH-PICK-75: TOOL the right hand's item is a lockpick (1) or a probe (2), its copy's uses share
 * SLOT_SHARE (the right slot's condition, aw_inventory.c AW_InventorySlotCondition) */
static int tool;static float slot_share=.4f;
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){
    if(!armed || slot!=AW_SLOT_RIGHT)return 0;
    memset(out,0,sizeof(*out));strcpy(out->id,armed_id);out->category=AW_INV_WEAPON;out->health=900;
    if(tool){
        strcpy(out->id,tool==1?"pick_apprentice_01":"probe_journeyman_01");out->category=AW_INV_MISC;
        out->flags=AW_INV_TOOL|AW_INV_EQUIP;out->tool_kind=tool==1?AW_TOOL_PICK:AW_TOOL_PROBE;out->health=25;
    }
    return 1;
}
float AW_InventoryCondition(const char *id){(void)id;assert(!tool);return condition;}
float AW_InventorySlotCondition(const aw_state_t *s,int slot){assert(s==&aw_state && slot==AW_SLOT_RIGHT && tool);return slot_share;}
int AW_MagicSelectedItem(aw_inventory_item_t *out){
    if(!selected)return 0;
    memset(out,0,sizeof(*out));strcpy(out->id,"test_ring");out->enchant_kind=AW_ENCH_USED;out->charge_max=20;return 1;
}
float AW_MagicCharge(const aw_state_t *s,const aw_inventory_item_t *item){(void)s;(void)item;return charge;}
static int count(int x,int y,int w,int h,int c){int n=0,i,j;for(j=y;j<y+h;j++)for(i=x;i<x+w;i++)n+=screen[j][i]==c;return n;}
/* MAP-VERSION-2-DEFAULT-68: one title bar drawn on a grey screen, hashed with the box its text was centred in (FNV-1a) */
static unsigned long title_hash(const char *title){
    unsigned long h=2166136261UL;int k;const byte *p=&screen[0][0];int box[4];
    memset(screen,7,sizeof(screen));text_x=text_y=text_w=text_h=-1;
    assert(aw_title_bar(6,6,308,title));
    box[0]=text_x;box[1]=text_y;box[2]=text_w;box[3]=text_h;
    for(k=0;k<320*200;k++){h^=p[k];h=(h*16777619UL)&0xffffffffUL;}
    for(k=0;k<4;k++){h^=(unsigned long)(box[k]&0xffff);h=(h*16777619UL)&0xffffffffUL;}
    return h;
}
int main(void){
    int y=174,i,reads;
    vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=&screen[0][0];
    AW_IconsInit();assert(aw_hud_item_boxes && magic_cmd);AW_IconStats();
    /* Unarmed, nothing selected: box + bar frames, the hand-to-hand icon, empty bars. */
    assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(85,y,20,20,12)==20*20-18*18 && count(86,y+1,18,18,17)==18*18);
    assert(count(85,y+20,20,4,11)==20*4 && count(86,y+21,18,2,14)==0);
    assert(count(107,y,20,20,12)==20*20 && count(107,y+20,20,4,11)==20*4);
    assert(!placeholders);
    /* Armed: the record's icon and condition 0.5 of the 18-pixel track. */
    memset(screen,0,sizeof(screen));armed=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,15)==18*18 && count(86,y+21,18,2,14)==9*2);
    /* Selected magic item: its icon and charge 5/20 (round(4.5) = 5 pixels). */
    memset(screen,0,sizeof(screen));selected=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(108,y+1,18,18,16)==18*18 && count(108,y+21,18,2,13)==5*2);
    /* Same state for 32 frames: no further table or picture reads. */
    reads=opens;for(i=0;i<32;i++)assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(opens==reads && aw_icon_stats.misses==0);
    /* A channel the story has not opened is not drawn. */
    memset(screen,0,sizeof(screen));assert(aw_hud_item_boxes(y,AW_HUD_WEAPON));assert(count(107,y,20,24,0)==20*24);
    /* Full charge fills the track; zero leaves it empty. */
    memset(screen,0,sizeof(screen));charge=20;assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(count(108,y+21,18,2,13)==36);
    memset(screen,0,sizeof(screen));charge=0;assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(count(108,y+21,18,2,13)==0);
    /* SNEAK-58: the sneak indicator beside the boxes only while sneaking */
    memset(screen,0,sizeof(screen));assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(count(130,y+1,18,18,23)==0);
    sneaking=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(count(130,y+1,18,18,23)==18*18);sneaking=0;
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (OpenMW 0.51 hud.cpp unsetSelectedWeapon): unarmed in werewolf form the box
     * shows the werewolf's hand, looked up once; out of the form the player's own again; armed, the weapon (the change
     * of form takes every item off, so only a script's Equip can arm it); a table without the werewolf's row: the
     * player's own, its miss looked up once */
    assert(AW_IconsWerewolfHand()==-1);
    memset(screen,0,sizeof(screen));armed=0;aw_move_werewolf=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
#ifndef AW_TEST_NO_WERE_ROW
    assert(count(86,y+1,18,18,25)==18*18 && AW_IconsWerewolfHand()==1);
#else
    assert(count(86,y+1,18,18,17)==18*18 && AW_IconsWerewolfHand()==0);
#endif
    assert(count(86,y+21,18,2,14)==0);   /* no condition bar for the claws */
    reads=opens;for(i=0;i<8;i++)assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(opens==reads);
    memset(screen,0,sizeof(screen));aw_move_werewolf=0;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,17)==18*18);
    memset(screen,0,sizeof(screen));aw_move_werewolf=1;armed=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,15)==18*18);aw_move_werewolf=0;
    /* HUD-WEAPON-BOX-EMPTY-59: a weapon without its own HUD picture shows its 16 x 16 inventory picture, centred in
     * the 18 x 18 interior; read once, not every frame. */
    memset(screen,0,sizeof(screen));armed_id="iron claymore";assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(87,y+2,16,16,24)==16*16 && count(86,y+1,18,18,24)==16*16);
    reads=opens;for(i=0;i<8;i++)assert(aw_hud_item_boxes(y,AW_HUD_ALL));assert(opens==reads);
    armed_id="no such weapon";memset(screen,0,sizeof(screen));assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,12)==18*18);armed_id="steel longsword";
    /* HUD-WEAPON-BOX-FIST-WITH-PICK-75: a lockpick in the right hand: its picture (its 16 x 16 inventory one, centred,
     * as a weapon without a HUD picture) and its uses left as the bar, 10 of 25 (0.4 of 18 = 7 pixels); a probe with
     * its own HUD picture, its uses full (18). As the original's box (OpenMW 0.53 setSelectedWeapon: the item and its
     * normalized health). Fails on the code before: the box showed the fist (skill:26) and no bar. */
    memset(screen,0,sizeof(screen));tool=1;slot_share=.4f;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(87,y+2,16,16,26)==16*16 && count(86,y+1,18,18,17)==0 && count(86,y+21,18,2,14)==7*2);
    memset(screen,0,sizeof(screen));tool=2;slot_share=1;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,27)==18*18 && count(86,y+21,18,2,14)==18*2);
    /* its last use spent (the share 0): the picture stays, the bar empty */
    memset(screen,0,sizeof(screen));slot_share=0;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,27)==18*18 && count(86,y+21,18,2,14)==0);
    /* the hand empty again: the fist */
    memset(screen,0,sizeof(screen));tool=0;armed=0;assert(aw_hud_item_boxes(y,AW_HUD_ALL));
    assert(count(86,y+1,18,18,17)==18*18);armed=1;
    /* An unknown key fails once and is not looked up again every frame. */
    {aw_icon_t slot;memset(&slot,0,sizeof(slot));assert(!AW_IconLoad(&slot,"item:none"));reads=opens;
     assert(!AW_IconLoad(&slot,"item:none"));assert(opens==reads);}
    /* aw_magic stats reaches the counters; single-player only. */
    argc_value=2;argv_value[0]="aw_magic";argv_value[1]="stats";sv.active=1;svs.maxclients=1;magic_cmd();
    /* The title bar: head blocks of the imported art either side, the title centred on
     * black between them, the gap = title width + 14 ("Inventory": 72 + 14 = 86). */
    memset(screen,7,sizeof(screen));assert(aw_title_bar && aw_title_bar(6,6,308,"Inventory"));
    assert(screen[6][6]==19 && screen[17][6]==19 && screen[6][7]==18 && screen[17][115]==18 && screen[6][116]==20);
    assert(count(117,6,86,12,0)==86*12 && text_x==117 && text_y==6 && text_w==86 && text_h==12);
    assert(screen[6][203]==19 && screen[6][204]==18 && screen[6][313]==20 && screen[6][314]==7 && screen[5][6]==7 && screen[18][6]==7);
    assert(count(6,6,111,12,18)==109*12 && count(203,6,111,12,18)==109*12);
    reads=opens;assert(aw_title_bar(6,6,308,"Inventory"));assert(opens==reads);   /* loaded once */
    /* MAP-VERSION-2-DEFAULT-68: the title bar split into its plaque and its text (aw_icons.c title_plaque, the map's
     * console-font title) draws the stats, inventory and magic titles exactly as before: each screen and its text's box,
     * hashed, equals what the title bar drew before the split (pinned from aw_icons.c of v0.0.68-dev7, 24d3fb04d): a
     * player's name (the stats title), a weapon's name (the inventory title), "Magic", and a title wider than the bar
     * (its plaque capped six pixels short of the bar) */
    {
        static const char *const titles[4]={"Hors","Steel Longsword","Magic","A title much wider than the window's own title bar"};
        static const unsigned long before[4]={1645306132UL,2136987904UL,542246456UL,1870307476UL};
        for(i=0;i<4;i++){unsigned long h=title_hash(titles[i]);if(h!=before[i])printf("TITLE_HASH %d %lu\n",i,h);assert(h==before[i]);}
        /* the plaque alone: centred, its left edge given back, the blocks either side, capped six pixels short */
        {int left=-1,w=100;memset(screen,7,sizeof(screen));assert(aw_title_plaque && aw_title_plaque(6,6,308,&left,&w));
         assert(left==110 && w==100 && count(110,6,100,12,0)==100*12 && screen[6][109]==20 && screen[6][210]==19);
         w=400;assert(aw_title_plaque(6,6,308,&left,&w) && w==302 && left==9);}
    }
    /* Inventory rows (UI-ICONS-INVENTORY-42): the item's 16 x 16 icon, the equipped variant when
     * equipped, the plain one when no equipped variant exists; unknown items fall back. */
    memset(screen,0,sizeof(screen));assert(aw_inventory_row_icon && aw_inventory_row_icon(0,"steel longsword",0,132,54));
    assert(count(132,54,16,16,21)==256);
    assert(aw_inventory_row_icon(0,"steel longsword",1,132,54) && count(132,54,16,16,22)==256);
    assert(!aw_inventory_row_icon(1,"no such item",0,132,70) && count(132,70,16,16,0)==256);
    /* ITEM-ICONS-MISSING-62: the shared slot fit, by number. A picture takes the largest whole scale that fits and sits
     * centred with the same margin on both sides; a slot too small for it gets none. Slots: the container cell (34),
     * the inventory row (16), the HUD box interior (18); pictures: 32 and 16 (the table's), 18, 12, 1 and odd sizes. */
    {
        static const int cases[][7]={   /* picture w, h, slot w, h, scale, ox, oy */
            {32,32,34,34,1,1,1},{16,16,34,34,2,1,1},{18,18,34,34,1,8,8},{12,12,34,34,2,5,5},{17,17,34,34,2,0,0},
            {11,11,34,34,3,0,0},{1,1,34,34,34,0,0},{16,16,16,16,1,0,0},{12,12,16,16,1,2,2},{32,32,36,36,1,2,2},
            {32,16,34,34,1,1,9},{16,32,34,34,1,9,1},{8,16,34,34,2,9,1},{16,16,18,18,1,1,1},{16,16,15,15,0,0,0},
            {0,16,34,34,0,0,0},{16,16,0,34,0,0,0}};
        int n,ox,oy,k;
        for(n=0;n<(int)(sizeof(cases)/sizeof(cases[0]));n++){
            ox=oy=-1;k=AW_IconFit(cases[n][0],cases[n][1],cases[n][2],cases[n][3],&ox,&oy);
            assert(k==cases[n][4]);
            if(k){assert(ox==cases[n][5] && oy==cases[n][6]);
                  assert(ox==cases[n][2]-cases[n][0]*k-ox || ox==cases[n][2]-cases[n][0]*k-ox-1);   /* even margin */
                  assert(oy==cases[n][3]-cases[n][1]*k-oy || oy==cases[n][3]-cases[n][1]*k-oy-1);}
        }
        /* drawn: an item with only an inventory picture (the table has "inv:steel longsword", 16 x 16, colour 21) fills a
         * 34 x 34 cell at 2x, the 32 x 32 block centred (1 pixel each side), black around it; a second draw reads nothing */
        {
            aw_icon_t slot;memset(&slot,0,sizeof(slot));memset(screen,9,sizeof(screen));
            assert(AW_IconLoadItem(&slot,"steel longsword") && slot.w==16 && slot.h==16);
            reads=opens;AW_IconDrawFit(&slot,40,40,34,34,0);
            assert(count(41,41,32,32,21)==32*32 && count(40,40,34,34,0)==34*34-32*32 && screen[39][40]==9 && screen[40][74]==9);
            assert(AW_IconLoadItem(&slot,"steel longsword") && opens==reads);       /* remembered, not looked up again */
            assert(!AW_IconLoadItem(&slot,"no such item") && !AW_IconLoadItem(&slot,"no such item"));   /* none: false, no text claim */
            memset(screen,9,sizeof(screen));AW_IconDrawFit(&slot,40,40,34,34,0);
            assert(count(40,40,34,34,0)==34*34);                                     /* a missing picture: the black slot only */
        }
    }
    /* The pack layout (AWL2 + gfx/icons.awp) reads the same pictures. */
    pack_mode=1;{aw_icon_t slot;memset(&slot,0,sizeof(slot));
     assert(AW_IconLoad(&slot,"skill:26") && slot.w==18 && slot.h==18 && slot.pixels[0]==17 && slot.pixels[18*18-1]==17);
     assert(AW_IconLoad(&slot,"hud:bar") && slot.w==20 && slot.h==4 && slot.pixels[79]==11);}
    pack_mode=0;
    /* aw_hud_icons 0: the interim marks (the old method stays selectable). */
    assert(icons_cvar && icons_cvar->value==1);icons_cvar->value=0;
    assert(aw_hud_item_boxes(y,AW_HUD_ALL) && placeholders==1);
    assert(!aw_title_bar(6,6,308,"Inventory"));   /* and the plain centred title */
    return 0;
}
