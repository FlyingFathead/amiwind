/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_state.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_save.h"
#include "aw_jhist.h"
#include "aw_ledger.h"
#include "aw_mapfog.h"
#include "aw_mapmarks.h"
#include "aw_msgbox.h"
#include "aw_questbook.h"
#include "aw_events.h"      /* AW_JournalEntryShown (DBG-AUTODIALOGUE-73) */
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;viddef_t vid;
aw_story_t aw_story;aw_character_t aw_character;
#include "aw_textdef.h"
void AW_TextDefinesPlayer(aw_textdef_values_t *v){memset(v,0,sizeof(*v));v->pc_name=aw_story.name;}
aw_race_t aw_races[16];aw_class_t aw_classes[32];
aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;
keydest_t key_dest=key_game;int scr_copyeverything;
static void (*map_command)(void),(*journal_command)(void),(*teleport_command)(void);
static int missing,corrupt,opens,jumps,jump_available=1,red_pixels,story_restricted;static float destination[3];static char drawn[16384];
static byte pixels[320*200];
static const char title[]="A long quest heading which must wrap completely within one journal page without losing text";
static int heading_rows,marker_x=-1,marker_y=-1,char_width=4,region_calls;
static char footer[80];static int footer_left,footer_right;
static const char *region_override;
static int cyan_pixels,cyan_left,cyan_right,cyan_top,cyan_bottom,button_x,button_y;
/* Model the registered values used by the real panel; do not bypass mode logic. */
/* six since OPENING-TUTORIAL-KEYS-65: the inventory's own key lists (aw_key_inv_use, aw_key_inv_drop) */
/* eight since MAP-MULTI-MARKERS-66: aw_map_markers_max and aw_compass, registered last */
/* nine since INVENTORY-ITEM-INFO-67: the inventory's information key (aw_key_inv_info) */
/* ten since MAP-VERSION-2-DEFAULT-68: aw_map_version, registered last (map_vars[9]) */
static cvar_t *map_vars[10];static int map_var_count,debug_overlays=1;
void Cvar_RegisterVariable(cvar_t *v){assert(map_var_count<10);v->value=atof(v->string);map_vars[map_var_count++]=v;}
void Cvar_SetValue(char *name,float value){int i;for(i=0;i<map_var_count;i++)if(!strcmp(name,map_vars[i]->name)){map_vars[i]->value=value;return;}assert(0);}
int AW_DebugOverlaysEnabled(void){return debug_overlays;}
/* the console's words for the map's commands (MAP-VERSION-2-DEFAULT-68: dbg dbgmap, dbg maptype); 1 word otherwise */
static int test_argc=1;static char *test_argv[3]={"","",""};
int Cmd_Argc(void){return test_argc;}
char *Cmd_Argv(int i){return i>=0 && i<test_argc && i<3?test_argv[i]:"";}
const char *AW_RegionNameAt(const float *p){region_calls++;return region_override?region_override:p[0]<0?"West test region":"East test region";}
int AW_MapTeleport(const float *p){int i;for(i=0;i<3;i++)destination[i]=p[i];if(!jump_available)return 0;jumps++;return 1;}
static void (*map_debug_command)(void),(*map_type_command)(void);
static void (*inv_rows_command)(void);   /* DBG-WINDOW-TARGETS-73: dbg invrows (aga_inventory_ui_test.c) */
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_teleport_map"))teleport_command=fn;else if(!strcmp(name,"aw_worldmap"))map_command=fn;else if(!strcmp(name,"aw_journal"))journal_command=fn;
    else if(!strcmp(name,"aw_map_debug"))map_debug_command=fn;else if(!strcmp(name,"aw_map_type"))map_type_command=fn;
    else if(!strcmp(name,"aw_inv_rows"))inv_rows_command=fn;}
/* MAP-VERSION-2-DEFAULT-68: the player's cell as aw_hud.c answers (1 outdoors at cell_x,cell_y; 2 a room, cell_room) and
 * the cell's original name as aw_world.c answers (cell_name: NULL none) */
static int cell_kind;static long cell_x,cell_y;static const char *cell_room="",*cell_name;static int cell_name_calls;
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    *x=cell_x;*y=cell_y;strncpy(id,cell_room,size-1);id[size-1]=0;*region=NULL;return cell_kind;
}
const char *AW_CellNameAt(const float *p){
    cell_name_calls++;assert((long)floor(p[0]/8192)==cell_x && (long)floor(p[1]/8192)==cell_y);return cell_name;
}
/* the key the player bound to the map's command (aw_textdef.c), its name for the footer: none unless a test binds one */
static const char *bound_map_key;
const char *AW_TextBoundKeyForCommand(const char *command){return command && !strcmp(command,"aw_worldmap")?bound_map_key:NULL;}
void IN_AWClearButtons(void){}
int AW_StoryRestricted(void){return story_restricted;}
/* CHARGEN-INVENTORY-LOCKED-60: the registration's inventory rule (aw_story.c); story_inventory = the papers activated */
static int story_inventory;
int AW_StoryInventoryAllowed(void){return !story_restricted || story_inventory;}
/* MAP-MENU-BLOCKED-COURTYARD-65: the menus the opening's scripts switched on (aw_story.c AW_StoryMenus) */
static int story_menus;
int AW_StoryMenus(void){return story_menus;}
int AW_WorldUIOpenPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void));
int AW_WorldUIOpenMenuPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),int menu);
void AW_WorldUIClose(void);
static void menu_panel_draw(void){}
static int menu_panel_key(int key,int x,int y){(void)key;(void)x;(void)y;return 1;}
/* ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box over a panel (aw_statswin.h AW_WorldUICountBox) */
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count));
int AW_WorldUICountBoxOpen(void);
static int panel_keys,counted=-1,counted_calls;
static int count_panel_key(int key,int x,int y){(void)key;(void)x;(void)y;panel_keys++;return 1;}
static void count_ok(int count){counted=count;counted_calls++;}
int AW_ReaderActive(void){return 0;}
int AW_CharacterActive(void){return 0;}
int AW_GalleryActive(void){return 0;}
int AW_WorldToSource(const char *name,const float *local,float *world){
 int i;if(strcmp(name,"vf0000"))return 0;
 for(i=0;i<3;i++)world[i]=local[i]*4;world[0]+=4096;world[2]+=2048;return 1;
}
static char console_message[256];
/* DBG-WINDOW-TARGETS-73: the printed text as well (console_message keeps the format, as the tests above read it),
 * appended until a test empties it (console_log[0]=0) */
static char console_log[4096];
void Con_Printf(char *s,...){
    va_list a;size_t n=strlen(console_log);
    strncpy(console_message,s,sizeof(console_message)-1);
    if(n<sizeof(console_log)-1){va_start(a,s);vsnprintf(console_log+n,sizeof(console_log)-n,s,a);va_end(a);}
}
int AW_UIColor(int r,int g,int b){return (r+g+b)%256;}
/* aw_ui.c's arrow from gfx/ui.awu (UI-MAP-PLAYER-ARROW-51): a test arrow when arrow_on, else none (the old cross) */
static byte arrow_pixels[16*64];static int arrow_on;
const byte *AW_UIMapArrow(void){return arrow_on?arrow_pixels:NULL;}
/* aw_ui.c's mouse cursor (CURSOR-MW-58): 1 = Morrowind's pointer drawn there, 0 = this window draws AmiWind's own */
static int cursor_calls,cursor_mw,own_cursor;
int AW_UICursor(int x,int y){assert(x>=0 && x<=312 && y>=0 && y<=192);cursor_calls++;return cursor_mw;}
int AW_ConsoleCharWidth(void){return char_width;}
void AW_ConsoleCharacter(int x,int y,int c){int n=strlen(drawn);assert(n<16383);drawn[n]=c;drawn[n+1]=0;
    if(y==188 && x>=96){n=strlen(footer);assert(n<79);if(!n)footer_left=x;footer[n]=c;footer[n+1]=0;footer_right=x+char_width;}
}
/* MAP-ORIGINAL-POI-66: the 5x5 place squares drawn, by centre */
static int squares_n,square_xy[16][2];
/* stage 3: the door markers drawn (3x3 in the door colour), the last one's centre */
static int door_fills,door_x,door_y;
/* MAP-VERSION-2-DEFAULT-68: version 2's footer tabs filled as lit (1 World, 2 Local, 4 Markers) */
static int tabs_lit;
void AW_UIFill(int x,int y,int w,int h,int c){
    if(h==9 && y==174 && c==AW_UIColor(48,39,22))tabs_lit|=x==216?1:x==242?2:x==268?4:8;
    if(w==3 && h==3 && c==AW_UIColor(214,96,64)){door_fills++;door_x=x+1;door_y=y+1;}
    if(w==5 && h==5 && c==AW_UIColor(202,165,96) && squares_n<16){square_xy[squares_n][0]=x+2;square_xy[squares_n][1]=y+2;squares_n++;}
    if(c==AW_UIColor(48,240,240) && w==1 && h==1){
        cyan_pixels++;if(x<cyan_left)cyan_left=x;if(x>cyan_right)cyan_right=x;
        if(y<cyan_top)cyan_top=y;if(y>cyan_bottom)cyan_bottom=y;
        assert(x>=4 && x<316 && y>=19 && y<173);
    }
    if(w==72 && h==15){button_x=x;button_y=y;}
    if(c==AW_UIColor(255,245,190) && w==1 && h==6)own_cursor++;   /* AmiWind's cursor, its light stroke */
if(c==AW_UIColor(255,32,32))red_pixels++;assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);if(w==9 && h==1){marker_x=x+4;marker_y=y;}}
/* the inventory window's reads share one open of the item file (aw_inventory.c; nothing to open here) */
void AW_InventoryBatchBegin(void){}
void AW_InventoryBatchEnd(void){}
/* the inventory's burden bar (ENCUMBRANCE-INCOMPLETE-61): where it is drawn and how full */
static int bar_calls,bar_x,bar_y,bar_w,bar_h,bar_colour;static float bar_fraction;
void AW_UIBar(int x,int y,int w,int h,int colour,float fraction){
    bar_calls++;bar_x=x;bar_y=y;bar_w=w;bar_h=h;bar_colour=colour;bar_fraction=fraction;
}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){}
int AW_UIScrollHit(int mx,int my,int x,int y,int h,int total,int visible,int top){return -1;}
void AW_UIBookBegin(void){}
void AW_UIBookEnd(void){}
int AW_UIWidth(const char *s){return (int)strlen(s)*6;}
void AW_UIText(int x,int y,const char *s,int c){strcat(drawn,s);}
const char *AW_WorldUIName(void);
/* MAP-VERSION-2-DEFAULT-68: map version 2's title as drawn: in the game's font (title_game, centred in the title bar's
 * band) or in the console glyphs (title_console, at title_console_x) */
static char title_game[80],title_console[80];static int title_console_x;
void AW_SmallStringColor(int x,int y,int width,const char *s,int c){
    if(!strcmp(AW_WorldUIName(),"map")){
        /* map version 2: the title in the title bar's band (6..313 x 6..17), else the footer box's inner rows
         * (8..311 x 174..191), a clear row from its frame */
        assert((int)strlen(s)*4<=width);
        if(y<18){assert(x>=6 && x+width<=314 && y>=6 && y+5<=18);strncpy(title_console,s,79);title_console_x=x;}
        else assert(x>=8 && x+width<=312 && y>=175 && y+5<=191);
        strcat(drawn,s);return;
    }
    /* the list panel, or the burden bar's band above the picture with its one-pixel shadow
     * (INVENTORY-BURDEN-TEXT-UNREADABLE-61: bar 8..122 x 21..30), or the armour rating's band under the picture
     * (INVENTORY-NO-ARMOR-RATING-61: 7..123 x 182..195, inside the picture's box), or the item information box's text
     * area as the layout helper lays it out (INVENTORY-ITEM-INFO-67: within 34..286 x 34..154, aw_iteminfo.h; the box
     * is sized to what it shows and centred in its area, so its text area is that or less) */
    assert((x>=128 && x+width<=316 && y>=20 && y+5<=194) ||
           (x>=8 && x+width<=123 && y>=21 && y+5<=31) ||
           (x>=7 && x+width<=124 && y>=182 && y+5<=195) ||
           (x>=34 && x+width<=286 && y>=34 && y+5<=154));
    assert((int)strlen(s)*4<=width);
    strcat(drawn,s);
}

void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){
    if(AW_InventoryActive()){assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);}
    else if(!strcmp(AW_WorldUIName(),"map")){   /* map version 2's title in the game's font: the title bar's band */
        assert(x==6 && y==6 && w==308 && h==12 && AW_UIWidth(s)<=288);strncpy(title_game,s,79);
    }
    else {
        assert((x>=10 && x+w<=154) || (x>=166 && x+w<=302));
        assert(AW_UIWidth(s)<=w);assert(y>=5 && y+h<=188);
    }
    if(x==14 && y>=26 && y<110 && h==14)heading_rows++;
    strcat(drawn,s);
}
/* The window title (UI-INVENTORY-HEADING-CENTRE-42) is centred by painted bounds; same text record. */
void AW_UITextCentred(int x,int y,int w,int h,const char *s,int c){AW_UITextBox(x,y,w,h,s,c);}
const char *AW_UILine(const char *p,int width,char *out,int capacity){int n=0;while(*p && n<width/6 && n<capacity-1)out[n++]=*p++;out[n]=0;return p;}
static void word(FILE *f,unsigned n){int i;for(i=0;i<4;i++)fputc((n>>(8*i))&255,f);}
/* v2 fixture: 0 = AWM1; 2 = AWM2 with a 4x4-texel square pool and a sub-pixel triangle;
 * 3 = AWM2 with a broken section (point outside its bounds). Terrain avoids the lava index. */
static int map_version;
static int journal_marks;   /* DBG-AUTODIALOGUE-73: the journal index with its status marks (AWJ2), see COM_FOpenFile */
#define LAVA_INDEX 201
/* MAP-WORLD-TAB-BLANK-67: map_island = an AWM1 map of the island's size, as world/map.awm of v0.0.67-dev1: 512 x 443
 * pixels over source x -229376..196608, y -131072..237568 (52 x 45 cells, 832 units a pixel), all land of index
 * ISLAND_LAND (no other fill of the map window uses it) */
static int map_island;
#define ISLAND_LAND 100
static void half(FILE *f,int n){fputc(n&255,f);fputc((n>>8)&255,f);}
static void fixed(FILE *f,const char *s,int n){int i;for(i=0;i<n;i++)fputc(i<(int)strlen(s)?s[i]:0,f);}
static const char body[]="Welcome %PCName. An earned event.\0Another earned event.";
int COM_FOpenFile(char *name,FILE **out){
    FILE *f;int size,i;long base=137;unsigned bits;float value;
    opens++;if(missing){*out=NULL;return -1;}f=tmpfile();assert(f);*out=f;
    for(i=0;i<base;i++)fputc(0,f); /* Exercise packed-member-relative seeks. */
    if(!strcmp(name,"world/map.awm") && map_island){
        fputs("AWM1",f);half(f,512);half(f,443);
        word(f,(unsigned)-229376);word(f,(unsigned)-131072);word(f,196608);word(f,237568);word(f,1);word(f,5);
        fixed(f,"balmora",16);fixed(f,"Balmora",32);word(f,0);word(f,0);value=.25;memcpy(&bits,&value,4);word(f,bits);
        for(i=0;i<512*443;i++)fputc(ISLAND_LAND,f);
    }else if(!strcmp(name,"world/map.awm")){
        fputs(corrupt?"BAD!":map_version?"AWM2":"AWM1",f);fputc(32,f);fputc(0,f);fputc(32,f);fputc(0,f);
        word(f,(unsigned)-8192);word(f,(unsigned)-8192);word(f,8192);word(f,8192);word(f,1);word(f,5);
        fixed(f,"balmora",16);fixed(f,"Balmora",32);word(f,0);word(f,0);value=.25;memcpy(&bits,&value,4);word(f,bits);
        for(i=0;i<1024;i++)fputc(map_version?i%200:i&255,f);
        if(map_version){
            static const int square[8]={1024,1024,3072,1024,3072,3072,1024,3072},tri[6]={-4000,-4000,-3995,-4000,-4000,-3995};
            fputs("LAVA",f);word(f,2);word(f,7);word(f,LAVA_INDEX);
            half(f,0);half(f,0);half(f,4);half(f,0);word(f,1024);word(f,1024);word(f,3072);word(f,map_version==3?3000:3072);
            half(f,-1);half(f,-1);half(f,3);half(f,0);word(f,(unsigned)-4000);word(f,(unsigned)-4000);word(f,(unsigned)-3995);word(f,(unsigned)-3995);
            for(i=0;i<8;i++)word(f,(unsigned)square[i]);
            for(i=0;i<6;i++)word(f,(unsigned)tri[i]);
        }
    }else if(!strcmp(name,"world/quests.awq")){fputs("AWQ1",f);word(f,1);fixed(f,"quest",64);fixed(f,title,96);
    }else if(!strcmp(name,"world/journal.awj")){
        /* DBG-AUTODIALOGUE-73: journal_marks 1 or 2 writes the AWJ2 form with the quest status marks (1 finished,
         * 2 restart): 1, entry 10 finishes the quest; 2, entry 1 finishes it and entry 10 restarts it */
        fputs(journal_marks?"AWJ2":"AWJ1",f);word(f,2);
        fixed(f,"quest",64);word(f,1);word(f,0);word(f,strlen(body)+1);if(journal_marks)word(f,journal_marks==2?1:0);
        fixed(f,"quest",64);word(f,10);word(f,strlen(body)+1);word(f,sizeof(body)-strlen(body)-1);
        if(journal_marks)word(f,journal_marks==2?2:1);
    }else if(!strcmp(name,"world/entries.dat"))fwrite(body,1,sizeof(body),f);
    else if(!strcmp(name,"world/region-names.awn")){
        /* MAP-ORIGINAL-POI-66: one region, four places, four cells (sorted by x, y); the two Vivec cells are one marker.
         * MAP-PLACES-SHOWN-UNVISITED-67: "Balmora" (cell -1,-1) shares the map area's title, so its square is the
         * area's (drawn at the area's own spot), never a place square of its own */
        fputs("ARN2",f);word(f,1);word(f,4);word(f,4);
        fixed(f,"Test Region",64);fixed(f,"Pelagiad",64);fixed(f,"Vivec, Arena",64);fixed(f,"Vivec, Foreign Quarter",64);
        fixed(f,"Balmora",64);
        word(f,(unsigned)-1);word(f,(unsigned)-1);word(f,0);word(f,3);
        word(f,(unsigned)-1);word(f,0);word(f,0);word(f,0);
        word(f,0);word(f,(unsigned)-1);word(f,0);word(f,1);
        word(f,0);word(f,0);word(f,0);word(f,2);
    }
    else assert(0);
    size=ftell(f)-base;fseek(f,base,SEEK_SET);return size;
}
static void draw(void){title_game[0]=title_console[0]=0;title_console_x=-1;tabs_lit=0;squares_n=0;door_fills=0;door_x=door_y=-1;cyan_pixels=red_pixels=0;cyan_left=cyan_top=1000;cyan_right=cyan_bottom=-1;button_x=button_y=-1;drawn[0]=footer[0]=0;heading_rows=0;marker_x=marker_y=-1;assert(AW_WorldUIDraw());}
/* Exercise physical right/middle virtual keys through the real panel.
 * Map-marker movement proves pan state; host pointer transport is separate. */
/* the map marker boxes' labels in the console font (aw_worldui.c mm_measure) */
static int menu_label_width(const char *t){return (int)strlen(t)*AW_ConsoleCharWidth();}
static void drag_test_require(int good,const char *reason)
{
    if(!good){fprintf(stderr,"FAIL %s\n",reason);exit(1);}
}
static void drag_test_point(int x,int y)
{
    AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(x,y);
}
static void drag_test_start(int teleport)
{
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    key_dest=key_game;Cvar_SetValue("aw_map_mode",0);
    jumps=0;jump_available=1;
    if(teleport)teleport_command();else map_command();
    drag_test_require(AW_WorldUIActive(),"panel failed to open");
    AW_WorldUIKey(K_HOME,1);drag_test_point(160,100);draw();
    drag_test_require(marker_x>20 && marker_y>20,"synthetic player marker missing");
}
static void drag_test_assert_shift(int x,int y,int dx,int dy,const char *reason)
{
    draw();drag_test_require(abs(marker_x-x-dx)<=1 && abs(marker_y-y-dy)<=1,reason);
}
static void drag_test_secondary(int button)
{
    int x,y;
    drag_test_start(1);x=marker_x;y=marker_y;
    AW_WorldUIKey(button,1);AW_WorldUIMouse(12,-6);
    drag_test_assert_shift(x,y,12,-6,button==K_MOUSE3?"RIGHT_DRAG_NOT_STARTED":"MIDDLE_DRAG_NOT_STARTED");
    x=marker_x;y=marker_y;AW_WorldUIKey(button,0);AW_WorldUIMouse(-5,3);
    drag_test_assert_shift(x,y,0,0,"secondary release left drag active");
    AW_WorldUIKey(K_ENTER,1);drag_test_require(jumps==0 && AW_WorldUIActive(),"secondary drag selected or confirmed teleport");
}
static void drag_test_normal(void)
{
    int x,y;
    drag_test_start(0);x=marker_x;y=marker_y;
    AW_WorldUIKey(K_MOUSE3,1);AW_WorldUIMouse(7,-3);AW_WorldUIKey(K_MOUSE3,0);
    drag_test_assert_shift(x,y,0,0,"ordinary right button acquired drag");
    AW_WorldUIKey(K_MOUSE2,1);AW_WorldUIMouse(-7,3);AW_WorldUIKey(K_MOUSE2,0);
    drag_test_assert_shift(x,y,0,0,"ordinary middle button acquired drag");
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIMouse(12,-6);
    drag_test_assert_shift(x,y,12,-6,"ordinary left drag regressed");
    x=marker_x;y=marker_y;AW_WorldUIKey(K_MOUSE3,0);AW_WorldUIMouse(5,2);
    drag_test_assert_shift(x,y,5,2,"unrelated right release interrupted ordinary left drag");
    x=marker_x;y=marker_y;AW_WorldUIKey(K_MOUSE1,0);AW_WorldUIMouse(-5,-2);
    drag_test_assert_shift(x,y,0,0,"ordinary left release failed");
    AW_WorldUIKey('m',1);drag_test_require(!AW_WorldUIActive(),"ordinary M close regressed");
}
static void drag_test_selection(void)
{
    int x,y,i;
    drag_test_start(1);x=marker_x;y=marker_y;
    /* Two complete left clicks select; neither is an implicit confirmation. */
    for(i=0;i<2;i++){AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);}
    drag_test_require(jumps==0 && AW_WorldUIActive(),"double click teleported without confirmation");
    AW_WorldUIMouse(6,-3);drag_test_assert_shift(x,y,0,0,"teleport left click started panning");
    red_pixels=0;draw();drag_test_require(red_pixels==22,"left selection crosshair missing");
    AW_WorldUIKey(K_ENTER,1);drag_test_require(jumps==1 && !AW_WorldUIActive(),"explicit confirmation regressed");
}
static void drag_test_boundaries(void)
{
    int x,y;
    drag_test_start(1);x=marker_x;y=marker_y;drag_test_point(30,8);
    AW_WorldUIKey(K_MOUSE3,1);AW_WorldUIMouse(0,45);AW_WorldUIKey(K_MOUSE3,0);
    drag_test_assert_shift(x,y,0,0,"right press above map acquired drag");
    drag_test_point(280,190);AW_WorldUIKey(K_MOUSE3,1);AW_WorldUIMouse(-10,-25);AW_WorldUIKey(K_MOUSE3,0);
    drag_test_assert_shift(x,y,0,0,"right press in footer acquired drag");
    drag_test_require(AW_WorldUIActive() && jumps==0,"right footer press confirmed or closed");
}
static void drag_test_cancel(void)
{
    int x,y;
    drag_test_start(1);AW_WorldUIKey(K_MOUSE3,1);AW_WorldUIMouse(10,4);
    AW_WorldUIKey(K_ESCAPE,1);drag_test_require(!AW_WorldUIActive() && jumps==0,"Escape failed to cancel drag");
    /* Open normally without issuing the old mouse release. Closing must reset drag. */
    map_command();AW_WorldUIKey(K_HOME,1);draw();x=marker_x;y=marker_y;
    AW_WorldUIMouse(8,-3);drag_test_assert_shift(x,y,0,0,"drag leaked across close/reopen");
    drag_test_require(!AW_WorldUIKey(K_F10,1) && !AW_WorldUIActive(),"F10 route regressed");
}

/* v2 lava layer: painted pixels are exactly the pool's covered pixel centres plus one
 * dot for the sub-pixel pool, in both views; the setting hides it; aw_map_format 1 draws
 * the v2 file as v1; v1 files and broken sections behave as before. */
static byte lava_before[320*200];
static int lava_diff(int *left,int *right,int *top,int *bottom,int *dot){
    int i,n=0;*left=*top=1000;*right=*bottom=-1;*dot=0;
    for(i=0;i<320*200;i++)if(pixels[i]!=lava_before[i]){
        int x=i%320,y=i/320;assert(pixels[i]==LAVA_INDEX && x>=4 && x<316 && y>=19 && y<173);
        if(x==123 && y==132){*dot=1;continue;}
        n++;if(x<*left)*left=x;if(x>*right)*right=x;if(y<*top)*top=y;if(y>*bottom)*bottom=y;
    }
    return n;
}
static void lava_layer_test(void){
    int l,r,t,b,dot,mode;
    for(mode=0;mode<2;mode++){
        map_version=2;Cvar_SetValue("aw_map_mode",mode);Cvar_SetValue("aw_map_lava",0);
        /* the in-game view hides unexplored land, lava too: both pools walked past first (MAP-ORIGINAL-POI-66) */
        AW_MapFogReset();if(mode){AW_MapFogReveal(2048,2048);AW_MapFogReveal(-4000,-4000);}
        map_command();assert(AW_WorldUIActive());AW_WorldUIKey(K_HOME,1);
        draw();assert(!strstr(drawn,"LAVA"));memcpy(lava_before,pixels,sizeof pixels);
        Cvar_SetValue("aw_map_lava",1);draw();assert(strstr(drawn,"LAVA"));
        /* Square 1024..3072 at 512 units a texel: screen x 169.4-188.1, y 67.9-86.6. */
        assert(lava_diff(&l,&r,&t,&b,&dot)==19*19 && l==169 && r==187 && t==68 && b==86 && dot);
        Cvar_SetValue("aw_map_format",1);draw();assert(!strstr(drawn,"LAVA") && !memcmp(pixels,lava_before,sizeof pixels));
        Cvar_SetValue("aw_map_format",2);AW_WorldUIKey('m',1);
    }
    /* unexplored: in play the pools stay under the fog */
    map_version=2;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);AW_MapFogReset();map_command();assert(AW_WorldUIActive());AW_WorldUIKey(K_HOME,1);
    Cvar_SetValue("aw_map_lava",0);draw();memcpy(lava_before,pixels,sizeof pixels);
    Cvar_SetValue("aw_map_lava",1);draw();assert(lava_diff(&l,&r,&t,&b,&dot)==0 && !dot);
    AW_WorldUIKey('m',1);debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
    map_version=3;map_command();assert(!AW_WorldUIActive());
    map_version=0;map_command();assert(AW_WorldUIActive());draw();assert(!strstr(drawn,"LAVA"));AW_WorldUIKey('m',1);
}
static void map_click(int button){AW_WorldUIKey(button,1);AW_WorldUIKey(button,0);}
static int32_t marked(const char *suffix){char id[64];sprintf(id,"amiwind:map:marker:%s",suffix);return AW_StateGet(&aw_state,AW_GLOBAL,id);}
static void marker_save_roundtrip(void)
{
    static aw_save_t saved,decoded;static unsigned char bytes[AW_SAVE_BYTES];int length;
    memset(&saved,0,sizeof(saved));saved.sequence=1;saved.profile=1;
    strcpy(saved.scene,"balmora");strcpy(saved.story.name,"Synthetic");
    saved.story.stage=AW_STAGE_RELEASED;saved.story.ship_disabled=1;saved.story.captain=-1;
    saved.character.level=1;saved.character.hair=1;
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"chargenstate",-1));saved.state=aw_state;
    length=AW_SaveEncode(bytes,sizeof(bytes),&saved);assert(length>0 && !memcmp(bytes,"AWS4",4));
    assert(AW_SaveDecode(bytes,length,&decoded));AW_StateReset();aw_state=decoded.state;
    assert(!memcmp(&aw_state,&saved.state,sizeof(aw_state)));
}
/* MAP-MULTI-MARKERS-66: the named markers on the map (the middle button in this debug view with teleport; the
 * right one picks the teleport target here), their box, the Markers menu, the hot marker and the saved block */
static void type_text(const char *s){for(;*s;s++)AW_WorldUIKey(*s,1);}
static void marker_save_block_roundtrip(void)
{
    static aw_save_t saved,decoded;static unsigned char bytes[AW_SAVE_BYTES+16384];static aw_changes_t c;int length,n=AW_MapMarksCount();
    memset(&saved,0,sizeof(saved));saved.sequence=1;saved.profile=1;
    strcpy(saved.scene,"balmora");strcpy(saved.story.name,"Synthetic");
    saved.story.stage=AW_STAGE_RELEASED;saved.story.ship_disabled=1;saved.story.captain=-1;
    saved.character.level=1;saved.character.hair=1;
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"chargenstate",-1));saved.state=aw_state;memset(&c,0,sizeof(c));c.markers=1;
    length=AW_SaveEncodeChanges(bytes,sizeof(bytes),&saved,&c);assert(length>0);
    AW_MapMarksClear();
    assert(AW_SaveDecodeChanges(bytes,length,&decoded,&c));aw_save_markers_loaded();AW_SaveRelease(&decoded);
    assert(AW_MapMarksCount()==n);
    /* without a hook the block is not read: a save that has it is refused, never half-read */
    {int (*keep)(const unsigned char *,int,int)=aw_save_markers_decode;aw_save_markers_decode=NULL;
     assert(!n || !AW_SaveDecodeChanges(bytes,length,&decoded,&c));aw_save_markers_decode=keep;}
}
static void custom_marker_test(void)
{
    int x,y,i;float sx,sy;
    AW_StateReset();AW_MapMarksReset();debug_overlays=1;drag_test_start(0);
    /* One source-world marker: a click never invokes the teleport path. */
    drag_test_point(120,80);map_click(K_MOUSE2);draw();
    assert(AW_MapMarksCount()==1 && AW_MapMark(0)->x==-4369 && AW_MapMark(0)->y==1748 && !strcmp(AW_MapMark(0)->name,"West test region"));
    assert(cyan_pixels==17 && red_pixels==0 && jumps==0 && key_dest==key_menu && strstr(drawn,"West test region"));
    assert(abs((cyan_left+cyan_right)/2-120)<=1 && abs((cyan_top+cyan_bottom)/2-80)<=1);
    sx=AW_MapMark(0)->x;sy=AW_MapMark(0)->y;
    AW_WorldUIKey(K_MWHEELUP,1);draw();x=(cyan_left+cyan_right)/2;y=(cyan_top+cyan_bottom)/2;
    assert(abs(x-80)<=1 && abs(y-64)<=1);
    AW_WorldUIKey(K_RIGHTARROW,1);draw();assert(abs((cyan_left+cyan_right)/2-x+24)<=1);
    AW_WorldUIKey(K_LEFTARROW,1);AW_WorldUIKey(K_MWHEELDOWN,1);draw();
    assert(abs((cyan_left+cyan_right)/2-120)<=1 && abs((cyan_top+cyan_bottom)/2-80)<=1);
    /* Inverse pick uses the same source transform after zoom AND pan. */
    AW_WorldUIKey(K_MWHEELUP,1);AW_WorldUIKey(K_RIGHTARROW,1);
    drag_test_point(100,80);map_click(K_MOUSE2);assert(AW_MapMarksCount()==2 && AW_MapMark(1)->x==-1966 && AW_MapMark(1)->y==874);
    AW_MapMarkDelete(1);AW_WorldUIKey(K_HOME,1);
    /* a left click and drag pans and never places a marker */
    drag_test_point(150,90);x=marker_x;y=marker_y;AW_WorldUIKey(K_MOUSE1,1);
    AW_WorldUIMouse(2,1);drag_test_assert_shift(x,y,0,0,"click jitter panned map");
    AW_WorldUIMouse(10,-7);drag_test_assert_shift(x,y,12,-6,"threshold lost initial pan delta");
    AW_WorldUIKey(K_MOUSE1,0);assert(AW_MapMarksCount()==1);
    AW_WorldUIKey(K_HOME,1);drag_test_point(150,90);map_click(K_MOUSE1);assert(AW_MapMarksCount()==1);
    drag_test_point(4,96);map_click(K_MOUSE2);draw();assert(AW_MapMarksCount()==1 && strstr(drawn,"Outside map bounds"));
    /* Letterbox edge is invalid; first and last source pixels remain bounded. */
    drag_test_point(86,22);map_click(K_MOUSE2);draw();
    assert(AW_MapMark(1)->x>=-8192 && AW_MapMark(1)->x<-8000 && AW_MapMark(1)->y<=8192 && cyan_left>=4);
    drag_test_point(234,170);map_click(K_MOUSE2);
    assert(AW_MapMark(2)->x<8192 && AW_MapMark(2)->y>-8192);
    AW_MapMarkDelete(2);AW_MapMarkDelete(1);
    /* left click on the marker: its box; a typed name, OK; Escape cancels; Delete removes */
    drag_test_point(120,80);map_click(K_MOUSE1);draw();assert(strstr(drawn,"Marker name:") && strstr(drawn,"Cancel"));
    for(i=0;i<40;i++)AW_WorldUIKey(K_BACKSPACE,1);
    type_text("Fort");AW_WorldUIKey(K_ENTER,1);assert(!strcmp(AW_MapMark(0)->name,"Fort") && AW_WorldUIActive());
    map_click(K_MOUSE1);type_text("xx");AW_WorldUIKey(K_ESCAPE,1);assert(!strcmp(AW_MapMark(0)->name,"Fort") && AW_WorldUIActive());
    /* the hot marker: H at the pointer, its own colour, never in the list; H on it clears it */
    drag_test_point(200,120);AW_WorldUIKey('h',1);draw();assert(AW_MapHotGet(&sx,&sy) && AW_MapMarksCount()==1 && strstr(drawn,"Hot marker"));
    AW_WorldUIKey('h',1);assert(!AW_MapHotGet(NULL,NULL));
    /* the Markers menu (K): the list, the Find line, Tab sorts, Enter centres, Delete removes, Remove all asks */
    region_override="Zed region";drag_test_point(150,90);map_click(K_MOUSE2);region_override=NULL;
    assert(AW_MapMarksCount()==2 && !strcmp(AW_MapMark(1)->name,"Zed region"));
    drag_test_point(300,30);   /* the pointer off both markers: no hover box under the menu */
    AW_WorldUIKey('k',1);draw();assert(strstr(drawn,"MARKERS 2/256") && strstr(drawn,"Fort") && strstr(drawn,"Zed region"));
    type_text("fo");draw();assert(strstr(drawn,"Find: fo_") && strstr(drawn,"Fort") && !strstr(drawn,"Zed region"));
    AW_WorldUIKey(K_BACKSPACE,1);AW_WorldUIKey(K_BACKSPACE,1);AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"Sort: region"));
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_DEL,1);assert(AW_MapMarksCount()==1 && !strcmp(AW_MapMark(0)->name,"Fort"));
    AW_WorldUIKey(K_ENTER,1);draw();assert(!strstr(drawn,"MARKERS 1/256") && AW_WorldUIActive());   /* centred, menu shut */
    AW_WorldUIKey('k',1);AW_WorldUIKey(K_ESCAPE,1);assert(AW_WorldUIActive());
    /* save and load keep the markers (feature 2048), then the old single marker becomes marker 2 once */
    marker_save_block_roundtrip();
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:x",-300) && AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:y",400));
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready",1));
    aw_save_markers_loaded();assert(AW_MapMarksCount()==2 && AW_MapMark(1)->x==-300 && !marked("ready"));
    aw_save_markers_loaded();assert(AW_MapMarksCount()==2);
    /* Remove all behind its Yes/No box: No keeps them, Yes removes them */
    {   /* the Remove all button is the fifth of the menu's six, laid out by the box pipeline */
        static const char *const labels[6]={"Centre","Rename","Follow","Delete","Remove all","Close"};
        aw_msgbox_plan_t plan;const int *r;
        AW_MsgBoxPlan(&plan,6,labels,menu_label_width,10,300-12-16,12,320,200);r=plan.rect[4];
        assert(plan.rows==2 && plan.per_row==3);   /* two rows of three, as before the plan */
        AW_WorldUIKey('k',1);drag_test_point(r[0]+r[2]/2,r[1]+r[3]/2);map_click(K_MOUSE1);draw();
        assert(strstr(drawn,"Remove all 2 markers?"));
        AW_WorldUIKey('n',1);assert(AW_MapMarksCount()==2);
        map_click(K_MOUSE1);AW_WorldUIKey(K_ENTER,1);assert(AW_MapMarksCount()==0);
        AW_WorldUIKey(K_ESCAPE,1);assert(AW_WorldUIActive());
    }
    /* New Game: no marker */
    aw_save_markers_reset();assert(AW_MapMarksCount()==0 && !AW_MapHotGet(NULL,NULL));
    AW_WorldUIKey(K_ESCAPE,1);AW_StateReset();
}
static void normal_debug_teleport_test(void)
{
    int x,y;float expected_x,expected_y;static aw_state_t before;
    debug_overlays=1;drag_test_start(0);AW_WorldUIKey(K_ESCAPE,1);
    Cvar_SetValue("aw_map_mode",1);map_command();AW_WorldUIKey(K_HOME,1);draw();
    assert(strstr(drawn,"DEBUG MAP") && map_vars[0]->value==0);
    /* Right click selects and draws the same destination cross as the explicit command. */
    drag_test_point(120,80);map_click(K_MOUSE3);draw();
    assert(red_pixels==22 && jumps==0 && button_x==244 && button_y==156 && key_dest==key_menu);
    x=marker_x;y=marker_y;map_click(K_MOUSE3);drag_test_assert_shift(x,y,0,0,"right click moved map");
    assert(jumps==0);expected_x=-4369.0667f;expected_y=1747.6267f;
    /* A normal marker may coexist; red selection remains independent. */
    AW_MapMarksReset();drag_test_point(190,90);map_click(K_MOUSE2);draw();assert(cyan_pixels==17 && red_pixels==22 && jumps==0);
    before=aw_state;AW_WorldUIKey(K_MWHEELUP,1);AW_WorldUIKey(K_RIGHTARROW,1);draw();
    drag_test_point(button_x+4,button_y+5);map_click(K_MOUSE3);assert(jumps==0);
    jump_available=0;map_click(K_MOUSE1);draw();
    assert(jumps==0 && AW_WorldUIActive() && strstr(drawn,"Destination unavailable"));
    assert(fabs(destination[0]-expected_x)<.02 && fabs(destination[1]-expected_y)<.02);
    assert(!memcmp(&before,&aw_state,sizeof(before)));jump_available=1;map_click(K_MOUSE1);
    assert(jumps==1 && !AW_WorldUIActive() && key_dest==key_game);
    map_command();AW_WorldUIKey(K_HOME,1);draw();assert(red_pixels==0 && button_x==-1);
    drag_test_point(4,96);map_click(K_MOUSE3);draw();assert(red_pixels==0 && button_x==-1);
    AW_WorldUIKey(K_ENTER,1);assert(jumps==1);
    /* Tab changes invalidate pending debug selection; HUD-off M opens regular view. */
    drag_test_point(120,80);map_click(K_MOUSE3);drag_test_point(280,8);map_click(K_MOUSE1);draw();
    assert(strstr(drawn,"IN-GAME MAP PROTOTYPE") && red_pixels==0 && button_x==-1);
    AW_WorldUIKey(K_ENTER,1);assert(jumps==1);AW_WorldUIKey(K_ESCAPE,1);
    debug_overlays=0;Cvar_SetValue("aw_map_mode",0);map_command();AW_WorldUIKey(K_HOME,1);draw();
    assert(strstr(drawn,"IN-GAME MAP PROTOTYPE") && map_vars[0]->value==1);
    drag_test_point(120,80);map_click(K_MOUSE3);AW_WorldUIKey(K_ENTER,1);draw();assert(red_pixels==0 && jumps==1);
    drag_test_point(20,8);map_click(K_MOUSE1);drag_test_point(120,80);map_click(K_MOUSE3);draw();
    assert(strstr(drawn,"DEBUG MAP") && red_pixels==0 && button_x==-1);
    AW_WorldUIKey(K_ESCAPE,1);key_dest=key_console;teleport_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(120,80);map_click(K_MOUSE1);draw();assert(red_pixels==22 && button_y==184);
    AW_WorldUIKey(K_ESCAPE,1);debug_overlays=1;AW_StateReset();AW_MapMarksReset();
}

/* MAP-ORIGINAL-POI-66: the places known on the map (aw_actorstate.c's list: ShowMap and the cells entered) */
static const char *revealed_list[4];static int revealed_n;
int AW_RevealedCount(void){return revealed_n;}
const char *AW_RevealedAt(int i){return i>=0 && i<revealed_n?revealed_list[i]:NULL;}
/* The place squares and their names on mouse-over: Vivec (cells 0,0 and 0,-1: source 4096,0) at screen 197,96 and
 * Pelagiad (cell -1,0: -4096,4096) at 122,58 on the fitted 32x32 test map. The debug view shows every place; the
 * in-game view only the known ones (a ShowMap text held by the cell's name, any case). */
static int square_near(int x,int y){   /* a place square drawn centred within 1 pixel of x,y */
    int i;
    for(i=0;i<squares_n;i++)if(abs(square_xy[i][0]-x)<=1 && abs(square_xy[i][1]-y)<=1)return 1;
    return 0;
}
/* MAP-PLACES-SHOWN-UNVISITED-67: ShowMap reveals the cells whose name STARTS with its text, in any case (OpenMW
 * guiextensions.cpp OpShowMap, ciStartsWith): a text inside a name ("agiad", "Arena") reveals nothing (before, a name
 * holding the text anywhere: ShowMap Vos revealed Tel Vos); "PELAGIAD" and "vivec" reveal Pelagiad and Vivec's cells */
static void showmap_starts_test(void){
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    map_version=0;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);AW_MapFogReset();
    revealed_list[0]="agiad";revealed_list[1]="Arena";revealed_n=2;map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(!square_near(122,58) && !square_near(197,96));
    AW_WorldUIKey('m',1);
    revealed_list[0]="PELAGIAD";revealed_list[1]="vivec";map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(square_near(122,58) && square_near(197,96) && !square_near(160,96));
    AW_WorldUIKey('m',1);
    /* a settlement (the map's Balmora area at 0,0: screen 160,96) a ShowMap reveals shows on unexplored land too, at
     * its own spot (before: only once explored, so Sellus Gravius's ShowMap Balmora showed nothing) */
    revealed_list[0]="balmora";revealed_n=1;map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(square_near(160,96) && !square_near(122,58));
    drag_test_point(160,96);draw();assert(strstr(drawn,"Balmora"));
    AW_WorldUIKey('m',1);revealed_n=0;debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
static void place_markers_test(void){
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    map_version=0;debug_overlays=1;revealed_n=0;Cvar_SetValue("aw_map_mode",0);
    map_command();assert(AW_WorldUIActive());AW_WorldUIKey(K_HOME,1);
    drag_test_point(197,96);draw();
    assert(strstr(drawn,"Vivec") && !strstr(drawn,"Arena") && !strstr(drawn,"Pelagiad"));
    drag_test_point(122,58);draw();assert(strstr(drawn,"Pelagiad") && !strstr(drawn,"Vivec"));
    drag_test_point(150,140);draw();assert(!strstr(drawn,"Pelagiad") && !strstr(drawn,"Vivec"));
    assert(square_near(197,96) && square_near(122,58));
    AW_WorldUIKey('m',1);
    debug_overlays=0;Cvar_SetValue("aw_map_mode",1);map_command();AW_WorldUIKey(K_HOME,1);   /* M without the debug HUD: the in-game view */
    drag_test_point(122,58);draw();assert(strstr(drawn,"IN-GAME MAP") && !strstr(drawn,"Pelagiad"));
    drag_test_point(150,140);draw();assert(!square_near(122,58) && !square_near(197,96));
    AW_WorldUIKey('m',1);
    revealed_list[0]="pelagiad";revealed_n=1;map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(122,58);draw();assert(strstr(drawn,"Pelagiad"));
    drag_test_point(150,140);draw();assert(square_near(122,58) && !square_near(197,96));
    drag_test_point(197,96);draw();assert(!strstr(drawn,"Vivec"));
    AW_WorldUIKey('m',1);
    revealed_list[1]="Vivec";revealed_n=2;map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(197,96);draw();assert(strstr(drawn,"Vivec"));
    AW_WorldUIKey('m',1);revealed_n=0;
    showmap_starts_test();debug_overlays=0;Cvar_SetValue("aw_map_mode",1);
    /* stage 2: the explored land. Nothing walked: the in-game map is all fog, no square, no name */
    AW_MapFogReset();map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(!square_near(122,58) && !square_near(197,96) && !square_near(160,96));
    AW_WorldUIKey('m',1);
    /* walked around Pelagiad's spot (-4096,4096): its square shows and is named on hover; Vivec still hidden;
     * Balmora (the area at 0,0) once walked there, a square named only on hover */
    AW_MapFogReveal(-4096,4096);map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(square_near(122,58) && !square_near(197,96));
    drag_test_point(122,58);draw();assert(strstr(drawn,"Pelagiad"));
    AW_WorldUIKey('m',1);
    AW_MapFogReveal(0,0);map_command();AW_WorldUIKey(K_HOME,1);
    drag_test_point(150,140);draw();assert(square_near(160,96) && !strstr(drawn,"Balmora"));
    drag_test_point(160,96);draw();assert(strstr(drawn,"Balmora"));
    AW_WorldUIKey('m',1);
    /* persistent: saved, cleared (New Game or a load), read back: the same land is open */
    {static unsigned char saved[4096];int n=AW_MapFogExport(saved,sizeof saved);assert(n>6);
     AW_MapFogReset();map_command();AW_WorldUIKey(K_HOME,1);drag_test_point(150,140);draw();assert(!square_near(122,58));
     AW_WorldUIKey('m',1);assert(AW_MapFogImport(saved,n)==n);
     map_command();AW_WorldUIKey(K_HOME,1);drag_test_point(150,140);draw();assert(square_near(122,58) && square_near(160,96));
     AW_WorldUIKey('m',1);}
    AW_MapFogReset();debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
/* MAP-WORLD-TAB-BLANK-67: the in-game World view the first time it shows the player in a game, on the island-sized map
 * after a short walk at Seyda Neen (source -11264,-71680, 13 reveals a fog square apart going north: about 3 x 15
 * squares explored). Before, it opened at the whole-island fit: the explored land drew a few pixels wide under the
 * player's arrow (at most a dozen land pixels) and the tab looked empty. Now: centred on the player at the closest zoom
 * holding the explored land, by every route (open outdoors, the debug view switched to in-game); the player's own zoom
 * kept on later opens and centred on the player; New Game and a load place it again. */
static int land_pixels(void){int x,y,n=0;for(y=19;y<173;y++)for(x=4;x<316;x++)n+=pixels[y*320+x]==ISLAND_LAND;return n;}
static int player_centred(void){   /* the test arrow (main's arrow_pixels, yaw 90: its 254 column just above the player)
                                     * over the view's centre 160,96 (AW_UIFill draws nothing in this fixture) */
    int x,y;
    for(y=91;y<=93;y++)for(x=159;x<=161;x++)if(pixels[y*320+x]==254)return 1;
    return 0;
}
static void world_first_view_test(void){
    edict_t *player=svs.clients[0].edict;int k;
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    memset(arrow_pixels,255,sizeof(arrow_pixels));for(k=0;k<8;k++)arrow_pixels[k*64+7]=arrow_pixels[k*64+8]=254;
    map_version=0;map_island=1;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);arrow_on=1;cl.viewangles[YAW]=90;
    strcpy(sv.name,"vf0000");player->v.origin[0]=(-11264-4096)/4.0f;player->v.origin[1]=-71680/4.0f;player->v.origin[2]=0;
    player->v.angles[1]=0;
    aw_save_markers_reset();                                   /* New Game */
    AW_MapFogReset();for(k=0;k<13;k++)AW_MapFogReveal(-11264,-71680+k*1024.0f);
    map_command();assert(AW_WorldUIActive());draw();
    assert(land_pixels()>=150 && player_centred() && strstr(drawn,"WORLD"));
    /* the player zooms out to the whole island: kept on the next open, centred on the player */
    for(k=0;k<6;k++)AW_WorldUIKey('-',1);
    draw();assert(land_pixels()<20);AW_WorldUIKey('m',1);
    map_command();draw();assert(land_pixels()<20 && player_centred());AW_WorldUIKey('m',1);
    /* a load places it again; so does New Game */
    aw_save_markers_loaded();map_command();draw();assert(land_pixels()>=150 && player_centred());AW_WorldUIKey('m',1);
    map_command();for(k=0;k<6;k++)AW_WorldUIKey('-',1);AW_WorldUIKey('m',1);   /* the whole-island zoom again */
    aw_save_markers_reset();
    /* the session's route: M with the debug HUD opens the debug view (no placement there), then the in-game view */
    debug_overlays=1;map_command();draw();assert(strstr(drawn,"DEBUG MAP") && land_pixels()>1000);
    Cvar_SetValue("aw_map_mode",1);draw();assert(land_pixels()>=150 && player_centred());AW_WorldUIKey('m',1);
    /* nothing explored yet (a New Game at once): the Local view's zoom on the player, all fog */
    aw_save_markers_reset();AW_MapFogReset();debug_overlays=0;
    map_command();draw();assert(land_pixels()==0 && player_centred());AW_WorldUIKey('m',1);
    map_island=0;arrow_on=0;cl.viewangles[YAW]=0;strcpy(sv.name,"balmora");memset(player->v.origin,0,sizeof player->v.origin);
    AW_MapFogReset();debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
/* stage 3: the local map. The scene's doors (aw_scene.c AW_SceneMapDoor) and the interior test (aw_scene.c AW_Interior)
 * as the fixture sets them; a room of a floor and its west wall (1024 x 512 units around 0,0) as the loaded map. */
static int inside,doors_on;
int AW_Interior(void){return inside;}
int AW_SceneMapDoor(int i,float *p,const char **name){
    if(!doors_on || i>1)return -1;
    if(i==1)return 0;                                     /* a row of another scene */
    p[0]=inside?-450:100;p[1]=inside?100:0;p[2]=0;*name=inside?"Seyda Neen":"Balmora";return 1;
}
static void local_map_test(void){
    static mvertex_t v[8];static medge_t e[8];static int se[8];static msurface_t s[2];static mplane_t pl[2];static model_t room;
    static const float corner[8][3]={{-512,-256,0},{512,-256,0},{512,256,0},{-512,256,0},
                                     {-512,-256,0},{-512,256,0},{-512,256,128},{-512,-256,128}};
    edict_t *player=svs.clients[0].edict;int i,wall=AW_UIColor(232,214,160),fog=AW_UIColor(20,18,14);
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    for(i=0;i<8;i++){memcpy(v[i].position,corner[i],sizeof corner[i]);e[i].v[0]=(unsigned short)i;e[i].v[1]=(unsigned short)(i%4==3?i-3:i+1);se[i]=i;}
    pl[0].normal[2]=1;pl[1].normal[0]=1;
    s[0].plane=&pl[0];s[0].firstedge=0;s[0].numedges=4;s[1].plane=&pl[1];s[1].firstedge=4;s[1].numedges=4;
    room.type=mod_brush;room.numsurfaces=2;room.surfaces=s;room.surfedges=se;room.edges=e;room.vertexes=v;
    room.mins[0]=-512;room.mins[1]=-256;room.maxs[0]=512;room.maxs[1]=256;room.maxs[2]=128;
    map_version=0;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);AW_MapFogReset();doors_on=1;
    /* outdoors: World first; Tab = Local, the doors of the scene on explored land, named on hover; Tab back */
    strcpy(sv.name,"vf0000");memset(player->v.origin,0,sizeof player->v.origin);AW_MapFogReveal(4096,0);
    map_command();assert(AW_WorldUIActive());draw();assert(!door_fills && strstr(drawn,"WORLD") && strstr(drawn,"LOCAL"));
    AW_WorldUIKey(K_TAB,1);draw();assert(door_fills==1);
    drag_test_point(door_x,door_y);draw();assert(strstr(drawn,"Balmora"));
    AW_WorldUIKey(K_TAB,1);draw();assert(!door_fills);
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey('m',1);
    map_command();draw();assert(door_fills==1);   /* outdoors the last choice is kept */
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey('m',1);
    /* inside: always the room's plan, its fog and doors; no marker by a click */
    inside=1;strcpy(sv.name,"census");sv.worldmodel=&room;player->v.origin[0]=-400;
    AW_MapFogReset();map_command();assert(AW_WorldUIActive() && AW_MapFogRooms()==1);
    drag_test_point(160,180);draw();
    assert(abs(marker_x-45)<=1 && marker_y==96);                         /* the player, on the plan */
    assert(pixels[96*320+14]==wall && pixels[96*320+306]==fog);           /* the west wall seen, the east end fogged */
    assert(door_fills==1 && abs(door_x-31)<=1 && abs(door_y-67)<=1);
    drag_test_point(door_x,door_y);draw();assert(strstr(drawn,"Seyda Neen"));
    {int before=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready");
     AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready")==before);}
    AW_WorldUIKey(K_TAB,1);draw();assert(!door_fills && pixels[96*320+14]!=wall);   /* the world map */
    AW_WorldUIKey(K_TAB,1);draw();assert(door_fills==1);
    AW_WorldUIKey('m',1);
    map_command();draw();assert(door_fills==1);AW_WorldUIKey('m',1);   /* inside it always opens on the room */
    inside=doors_on=0;sv.worldmodel=NULL;strcpy(sv.name,"balmora");memset(player->v.origin,0,sizeof player->v.origin);
    AW_MapFogReset();debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
/* MAP-VERSION-2-DEFAULT-68: map version 2, the default. The original's map in the frame of the attributes, inventory
 * and magic views: no DEBUG or IN-GAME button and no lava colour or legend (even with the debug HUD on and lava on the
 * explored land), the picture inside the map's box only, the place's name in the title (the game's font, else the
 * console glyphs, else cut), the footer's tabs; dbg dbgmap and dbg maptype bring version 1 back and forth. */
static int lava_pixels(void){int i,n=0;for(i=0;i<320*200;i++)n+=pixels[i]==LAVA_INDEX;return n;}
static void map_command_words(void (*command)(void),const char *word){
    test_argv[1]=(char *)word;test_argc=word?2:1;command();test_argc=1;
}
static void map_reopen(void){if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);key_dest=key_game;map_command();assert(AW_WorldUIActive());}
static void map_v2_test(void){
    edict_t *player=svs.clients[0].edict;int x,y,outside=0,inside=0;
    static const char forty_eight[]="A place name of exactly forty-eight characters!!";
    static const char fifty[]="A place name of fifty characters, too wide to fit.";
    static const char eighty[]="A place name of eighty characters that the console glyphs cannot hold wholly ...";
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    assert(strlen(forty_eight)==48 && strlen(fifty)==50 && strlen(eighty)==80);
    Cvar_SetValue("aw_map_version",2);map_version=2;debug_overlays=1;Cvar_SetValue("aw_map_mode",0);Cvar_SetValue("aw_map_lava",1);
    strcpy(sv.name,"vf0000");memset(player->v.origin,0,sizeof player->v.origin);
    AW_MapFogReset();AW_MapFogReveal(2048,2048);AW_MapFogReveal(0,0);
    cell_kind=1;cell_x=0;cell_y=0;cell_name="Bitter Coast Region";
    /* the default: no button, no lava, the in-game view (the debug HUD on and aw_map_mode Debug make no difference) */
    map_reopen();AW_WorldUIKey(K_HOME,1);memset(pixels,250,sizeof pixels);draw();
    assert(!strstr(drawn,"DEBUG") && !strstr(drawn,"IN-GAME") && !strstr(drawn,"LAVA") && !strstr(drawn,"PROTOTYPE"));
    assert(!strstr(drawn,"WORLD") && !strstr(drawn,"MARKERS") && !strstr(drawn,"REGION"));
    assert(lava_pixels()==0);
    assert(!strcmp(title_game,"Bitter Coast Region") && !title_console[0]);
    assert(strstr(drawn,"Esc close") && !strstr(drawn,"M/Esc") && strstr(drawn,"World") && strstr(drawn,"Local") &&
           strstr(drawn,"K markers"));                                   /* no key bound to the map: Esc alone */
    assert(tabs_lit==1);                                                        /* World lit */
    /* the picture only inside the map's box: 304 x 142 at 8,22 (version 1's 312 x 154 at 4,19 untouched around it) */
    for(y=19;y<173;y++)for(x=4;x<316;x++){
        int in=x>=8 && x<312 && y>=22 && y<164;
        if(in)inside+=pixels[y*320+x]!=250;else outside+=pixels[y*320+x]!=250;
    }
    assert(inside==304*142 && outside==0);
    /* the footer's second line: the zoom and pan keys (the maintainer, 22 November 2026: the zoom keys said) */
    assert(strstr(drawn,"+/- wheel zoom") && strstr(drawn,"drag/arrows/WASD pan") && strstr(drawn,"Home fit"));
    /* and they work as in version 1: + and the wheel zoom in, - and the wheel out (the picture changes, then is back) */
    memcpy(lava_before,pixels,sizeof pixels);AW_WorldUIKey('+',1);draw();assert(memcmp(pixels,lava_before,sizeof pixels));
    AW_WorldUIKey('-',1);draw();assert(!memcmp(pixels,lava_before,sizeof pixels));
    AW_WorldUIKey(K_MWHEELUP,1);draw();assert(memcmp(pixels,lava_before,sizeof pixels));
    AW_WorldUIKey(K_MWHEELDOWN,1);draw();assert(!memcmp(pixels,lava_before,sizeof pixels));
    /* G (version 1's grid) does nothing; the debug HUD's right click sets a marker, never a teleport target */
    AW_MapMarksReset();drag_test_point(160,96);map_click(K_MOUSE3);draw();
    assert(AW_MapMarksCount()==1 && red_pixels==0 && cyan_pixels>0 && cyan_left>=8 && cyan_right<312);
    drag_test_point(6,96);map_click(K_MOUSE2);assert(AW_MapMarksCount()==1);   /* outside version 2's picture */
    AW_MapMarksReset();
    /* the footer's tabs: Local, World, Markers; the close key's words close */
    drag_test_point(250,185);map_click(K_MOUSE1);draw();assert(tabs_lit==2);
    drag_test_point(220,185);map_click(K_MOUSE1);draw();assert(tabs_lit==1);
    drag_test_point(280,185);map_click(K_MOUSE1);draw();assert((tabs_lit&4) && strstr(drawn,"MARKERS"));
    AW_WorldUIKey(K_ESCAPE,1);assert(AW_WorldUIActive());draw();assert(!(tabs_lit&4));
    drag_test_point(20,185);map_click(K_MOUSE1);assert(!AW_WorldUIActive());
    /* the key the player bound to the map is named in the footer and closes the map (never a fixed letter) */
    bound_map_key="N";keybindings['n']="aw_worldmap";map_reopen();draw();assert(strstr(drawn,"N/Esc close"));
    AW_WorldUIKey('n',1);assert(!AW_WorldUIActive());bound_map_key=NULL;keybindings['n']=NULL;
    /* the title: the cell's own name; a room's name; an outdoor cell without one (the GMST sDefaultCellname) */
    cell_name="Seyda Neen";map_reopen();draw();assert(!strcmp(title_game,"Seyda Neen"));
    cell_kind=2;cell_room="Seyda Neen, Census and Excise Office";x=cell_name_calls;map_reopen();draw();
    assert(!strcmp(title_game,"Seyda Neen, Census and Excise Office") && cell_name_calls==x);
    cell_kind=1;cell_name=NULL;map_reopen();draw();assert(!strcmp(title_game,"Wilderness"));
    cell_kind=0;map_reopen();draw();assert(!strcmp(title_game,"Map"));
    /* its font: the game's while it fits the 288 pixels (6 a character here: 48), else the console glyphs centred in the
     * plaque (no title bar art here: the bar's whole 308), else 72 glyphs ending in "..." */
    cell_kind=1;cell_name=forty_eight;map_reopen();draw();assert(!strcmp(title_game,forty_eight) && !title_console[0]);
    cell_name=fifty;map_reopen();draw();assert(!title_game[0] && !strcmp(title_console,fifty) && title_console_x==6+(308-199)/2);
    /* a name past the original's 63 characters (the game data's limit) is held to 63: in the console glyphs, whole
     * (the cut with "..." is the layout helper's, tests/aga_ui_layout_test.c) */
    cell_name=eighty;map_reopen();draw();
    assert(!title_game[0] && strlen(title_console)==63 && !strncmp(title_console,eighty,63));
    /* dbg dbgmap on: version 1 again, its buttons and lava legend; off: version 2; true/false, 1/0; bare: the other way */
    cell_name="Bitter Coast Region";AW_WorldUIKey(K_ESCAPE,1);
    map_command_words(map_debug_command,"on");assert(map_vars[9]->value==1);
    debug_overlays=0;map_reopen();AW_WorldUIKey(K_HOME,1);draw();
    assert(strstr(drawn,"IN-GAME MAP PROTOTYPE") && strstr(drawn,"LAVA") && strstr(drawn,"DEBUG") && lava_pixels()>0 && !title_game[0]);
    debug_overlays=1;map_reopen();draw();assert(strstr(drawn,"DEBUG MAP"));
    AW_WorldUIKey(K_ESCAPE,1);
    map_command_words(map_debug_command,"off");assert(map_vars[9]->value==2);
    map_reopen();draw();assert(!strstr(drawn,"DEBUG") && !strstr(drawn,"LAVA") && !strcmp(title_game,"Bitter Coast Region"));
    AW_WorldUIKey(K_ESCAPE,1);
    map_command_words(map_debug_command,"TRUE");assert(map_vars[9]->value==1);
    map_command_words(map_debug_command,"0");assert(map_vars[9]->value==2);
    map_command_words(map_debug_command,"1");assert(map_vars[9]->value==1);
    map_command_words(map_debug_command,"false");assert(map_vars[9]->value==2);
    map_command_words(map_debug_command,NULL);assert(map_vars[9]->value==1);   /* bare: the other way */
    map_command_words(map_debug_command,NULL);assert(map_vars[9]->value==2);
    map_command_words(map_debug_command,"maybe");assert(map_vars[9]->value==2 && strstr(console_message,"Usage: dbg dbgmap"));
    /* dbg maptype 1 / 2; anything else is refused */
    map_command_words(map_type_command,"1");assert(map_vars[9]->value==1);
    map_reopen();draw();assert(strstr(drawn,"DEBUG MAP"));AW_WorldUIKey(K_ESCAPE,1);
    map_command_words(map_type_command,"2");assert(map_vars[9]->value==2);
    map_command_words(map_type_command,"3");assert(map_vars[9]->value==2 && strstr(console_message,"Usage: dbg maptype"));
    map_command_words(map_type_command,NULL);assert(map_vars[9]->value==2);
    /* the debug teleport map stays the version 1 screen */
    key_dest=key_console;teleport_command();assert(AW_WorldUIActive());draw();assert(strstr(drawn,"DEBUG TELEPORT"));
    AW_WorldUIKey(K_ESCAPE,1);
    Cvar_SetValue("aw_map_version",1);map_version=0;debug_overlays=1;Cvar_SetValue("aw_map_mode",0);AW_MapFogReset();
    cell_kind=0;cell_name=NULL;strcpy(sv.name,"balmora");key_dest=key_game;
}
/* JOURNAL-TOPIC-LETTER-INDEX-68: the dialogue's journal pages as aw_dial.c gives them in the engine: three topics heard,
 * one entry each, two under B (one of them in lower case) and one under V */
static const char *const heard_topics[]={"Balmora","bed","Vivec"};
static int heard_count(void){return 3;}
static int heard_at(int i,int *entry,int *topic,const char **speaker){*entry=i;*topic=i;*speaker="Caius";return 1;}
static int heard_topic_name(int topic,char *out,int capacity){
    if(topic<0 || topic>2)return 0;
    snprintf(out,capacity,"%s",heard_topics[topic]);return 1;
}
static int heard_entry_text(int entry,char *out,int capacity){snprintf(out,capacity,"About %s.",heard_topics[entry]);return 1;}
/* ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box over a panel (the alchemy window's how many): it opens only over
 * an open panel, with a callback, for two or more; drawn over the panel with its question, "How many? 1 to N", the
 * number and "of N"; it holds the panel's keys (the arrows, the digits, the first replacing the 1, held at the most),
 * the slider follows the held button, Esc is its Cancel (the panel stays), Enter and OK call the callback with the
 * count after it closed; closing the panel closes it. On the engine before v0.0.74-dev8 there is no such box. */
static void count_box_panel_test(void){
    key_dest=key_game;story_restricted=0;story_menus=0;
    assert(!AW_WorldUICountBox("Create Tonic?",3,count_ok) && !AW_WorldUICountBoxOpen());   /* no panel */
    assert(AW_WorldUIOpenPanel(menu_panel_draw,count_panel_key,NULL) && AW_WorldUIActive());
    assert(!AW_WorldUICountBox("Create Tonic?",1,count_ok) && !AW_WorldUICountBoxOpen());   /* one: nothing to ask */
    assert(!AW_WorldUICountBox("Create Tonic?",3,NULL) && !AW_WorldUICountBoxOpen());
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok) && AW_WorldUICountBoxOpen());
    draw();
    assert(strstr(drawn,"Create Tonic?") && strstr(drawn,"How many? 1 to 3") && strstr(drawn,"1_") && strstr(drawn,"of 3"));
    panel_keys=0;counted=-1;counted_calls=0;
    AW_WorldUIKey('w',1);AW_WorldUIKey(K_UPARROW,1);assert(panel_keys==0);   /* the box takes the panel's keys */
    draw();assert(strstr(drawn,"2_"));
    AW_WorldUIKey(K_ESCAPE,1);
    assert(!AW_WorldUICountBoxOpen() && AW_WorldUIActive() && counted_calls==0);   /* Esc: Cancel; the window stays */
    AW_WorldUIKey('w',1);assert(panel_keys==1);                                   /* the panel's keys again */
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok));
    AW_WorldUIKey('2',1);AW_WorldUIKey(K_ENTER,1);                                 /* the first digit replaces the 1 */
    assert(!AW_WorldUICountBoxOpen() && counted==2 && counted_calls==1 && panel_keys==1 && AW_WorldUIActive());
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok));
    AW_WorldUIKey('9',1);draw();assert(strstr(drawn,"3_"));                         /* held at the most */
    /* the slider: pressed at the rail's left end (1), dragged to its right end (3), then OK clicked */
    drag_test_point(150,102);AW_WorldUIKey(K_MOUSE1,1);draw();assert(strstr(drawn,"1_"));
    AW_WorldUIMouse(200,0);draw();assert(strstr(drawn,"3_"));AW_WorldUIKey(K_MOUSE1,0);assert(panel_keys==1);
    drag_test_point(185,125);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);
    assert(!AW_WorldUICountBoxOpen() && counted==3 && counted_calls==2 && panel_keys==1);
    /* closing the window closes its box; the next window opens without it */
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok));
    AW_WorldUIClose();assert(!AW_WorldUIActive() && !AW_WorldUICountBoxOpen() && counted_calls==2);
    key_dest=key_game;
    assert(AW_WorldUIOpenPanel(menu_panel_draw,count_panel_key,NULL) && !AW_WorldUICountBoxOpen());
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());key_dest=key_game;
}
int main(int argc,char **argv){
    edict_t player;client_t client;int before;
    memset(&player,0,sizeof(player));memset(&client,0,sizeof(client));
    sv.active=1;svs.maxclients=1;svs.clients=&client;client.edict=&player;cls.state=ca_connected;
    strcpy(sv.name,"balmora");strcpy(aw_story.name,"Hors");
    vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;
    AW_WorldUIInit();assert(map_command && journal_command && map_debug_command && map_type_command);
    /* MAP-VERSION-2-DEFAULT-68: map version 2 is the default (aw_map_version, registered last); the map tests below are
     * version 1's, the map before it, kept as it was (aw_map_version 1); map_v2_test checks version 2 */
    assert(map_var_count==10 && !strcmp(map_vars[9]->name,"aw_map_version") && !strcmp(map_vars[9]->string,"2") &&
           map_vars[9]->value==2);
    Cvar_SetValue("aw_map_version",1);
    /* one part alone (test_aga_native_source.py runs these apart too, so each fails on its own on a broken engine) */
    if(argc>1){
        if(!strcmp(argv[1],"world_first_view"))world_first_view_test();
        else if(!strcmp(argv[1],"showmap_starts"))showmap_starts_test();
        else if(!strcmp(argv[1],"map_v2"))map_v2_test();
        else if(!strcmp(argv[1],"count_box"))count_box_panel_test();
        else assert(!"unknown part");
        return 0;
    }
    missing=1;map_command();assert(!AW_WorldUIActive() && key_dest==key_game);missing=0;
    corrupt=1;map_command();assert(!AW_WorldUIActive() && key_dest==key_game);corrupt=0;
    map_command();assert(AW_WorldUIActive() && key_dest==key_menu);
    before=opens;draw();assert(strstr(drawn,"Cell 0,0"));
    assert(!strcmp(footer,"REGION: East test region") && footer_right==315);
    AW_WorldUIKey(K_LEFTARROW,1);draw();assert(!strcmp(footer,"REGION: East test region"));
    player.v.origin[0]=-16;draw();assert(!strcmp(footer,"REGION: West test region"));player.v.origin[0]=0;
    char_width=8;region_override="A deliberately long region name from a synthetic game record";draw();
    assert(footer_left>=96 && footer_right==315 && strstr(footer,"..."));char_width=4;region_override=NULL;
    AW_WorldUIKey('=',1);AW_WorldUIKey('p',1);AW_WorldUIKey('g',1);draw();
    assert(opens==before);AW_WorldUIKey('m',1);assert(!AW_WorldUIActive() && key_dest==key_game);
    /* Keep zoom/pan on reopen, update the live position without disk reads,
     * and preserve global position across a terrain XYZ rebase. */
    map_command();draw();
    {int x=marker_x,y=marker_y;
     assert(x>=0 && y>=0);before=opens;player.v.origin[0]=128;player.v.origin[1]=64;draw();
     assert(marker_x>x && marker_y<y && opens==before);
     x=marker_x;y=marker_y;AW_WorldUIKey('m',1);map_command();draw();
     assert(marker_x==x && marker_y==y);AW_WorldUIKey('m',1);
     strcpy(sv.name,"vf0000");player.v.origin[0]-=1024;player.v.origin[2]-=512;
     map_command();draw();assert(marker_x==x && marker_y==y && strstr(drawn,"XYZ 512 256 0"));
     /* UI-MAP-PLAYER-ARROW-51: with the original arrow in the image it replaces the cross and turns with the view:
      * north (yaw 90) points up the map, east (yaw 0) right; its clear pixels (255) leave the map as it was */
     {int i;memset(arrow_pixels,255,sizeof(arrow_pixels));for(i=0;i<8;i++)arrow_pixels[i*64+7]=arrow_pixels[i*64+8]=254;
      arrow_on=1;cl.viewangles[YAW]=90;draw();
      assert(marker_x<0 && pixels[(y-6)*320+x]==254 && pixels[y*320+x+6]!=254 && pixels[(y+6)*320+x]!=254);
      cl.viewangles[YAW]=0;draw();
      assert(marker_x<0 && pixels[y*320+x+6]==254 && pixels[(y-6)*320+x]!=254 && pixels[y*320+x-6]!=254);
      cl.viewangles[YAW]=0;arrow_on=0;draw();assert(marker_x==x && marker_y==y);}
     AW_WorldUIKey('m',1);strcpy(sv.name,"balmora");player.v.origin[0]=player.v.origin[1]=player.v.origin[2]=0;
    }
    journal_command();draw();assert(strstr(drawn,"No entries yet."));AW_WorldUIKey('j',1);
    assert(AW_JournalAdd(&aw_state,"quest",1));assert(AW_JournalAdd(&aw_state,"quest",10));
    /* the book reads the dated history on the world change list (aw_jhist.h), as the engine's Journal writes it */
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    /* JOURNAL-ORIGINAL-VIEW-59: J opens the original dated journal, both entries under the first day's heading in the
     * original form, the Topics and Quests buttons in its row; the quest index is the view by subject (Q / Tab) */
    journal_command();draw();
    assert(strstr(drawn,"16 Last Seed (Day 1)") && strstr(drawn,"Welcome Hors.") && strstr(drawn,"Another earned event."));
    assert(strstr(drawn,"Topics") && strstr(drawn,"Quests") && strstr(drawn,"Close") && strstr(drawn,"Page 1/1") && !strstr(drawn,title));
    before=opens;draw();assert(opens==before); /* Drawing never fetches text. */
    AW_WorldUIKey('t',1);draw();assert(strstr(drawn,"Topics") && strstr(drawn,"Back"));
    AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"16 Last Seed (Day 1)"));
    AW_WorldUIKey('q',1);draw();assert(strstr(drawn,"By subject") && strstr(drawn,title));
    AW_WorldUIKey('q',1);draw();assert(strstr(drawn,"Page 1/1"));   /* Q again: back to the dated journal */
    /* JOURNAL-TOPIC-LETTER-INDEX-68 (OpenMW 0.53 journalbooks.cpp 232-265 createLatinJournalIndex, journalwindow.cpp
     * 518-560): Topics opens the original's A to Z index, A to M on the left page and N to Z on the right, not the list
     * of every topic; a letter lists its topics (first letters in any case), a topic opens its page; Tab steps back to
     * the letter's list, then to the index; T or Back from the index to the dated journal. Fails on v0.0.69: T listed
     * every topic at once. */
    {extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
     extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);int k;
     aw_journal_heard_count=heard_count;aw_journal_heard_at=heard_at;aw_journal_topic_name=heard_topic_name;
     aw_journal_entry_text=heard_entry_text;
     AW_WorldUIKey('t',1);draw();
     assert(strstr(drawn,"( A )") && strstr(drawn,"( M )") && strstr(drawn,"( N )") && strstr(drawn,"( Z )"));
     assert(strstr(drawn,"Topics") && strstr(drawn,"Back") && !strstr(drawn,"Balmora") && !strstr(drawn,"Vivec"));
     AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_ENTER,1);draw();            /* ( B ) */
     assert(strstr(drawn,"Topics: B") && strstr(drawn,"Balmora") && strstr(drawn,"bed") && !strstr(drawn,"Vivec"));
     AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_ENTER,1);draw();            /* bed's page */
     assert(strstr(drawn,"Caius: About bed.") && !strstr(drawn,"( A )"));
     AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"Topics: B") && strstr(drawn,"bed"));   /* back to its letter */
     AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(drawn,"About bed."));     /* bed still selected */
     AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"( A )"));   /* the index again */
     AW_WorldUIKey(K_RIGHTARROW,1);for(k=0;k<7;k++)AW_WorldUIKey(K_DOWNARROW,1);   /* ( B ) -> ( O ) -> ( V ) */
     AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(drawn,"Topics: V") && strstr(drawn,"Vivec") && !strstr(drawn,"bed"));
     AW_WorldUIKey(K_TAB,1);
     /* the mouse: ( Z ), the right page's last row; a letter without topics lists none */
     AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(200,30+12*11+3);AW_WorldUIKey(K_MOUSE1,1);draw();
     assert(strstr(drawn,"Topics: Z") && strstr(drawn,"No topics here."));
     AW_WorldUIKey(K_TAB,1);AW_WorldUIKey('t',1);draw();assert(strstr(drawn,"Page 1/1"));   /* T: the dated journal */
     aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;}
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_ENTER,1);draw();
    assert(strstr(drawn,"Another earned event.") && strstr(drawn,"16 Last Seed (Day 1)"));
    assert(strstr(drawn,title) && heading_rows>1);
    /* CURSOR-MW-58: every window asks aw_ui.c for Morrowind's pointer first; only without it (aw_cursor_type 1, or no
     * gfx/cursor.awc in the image) does it draw AmiWind's own cursor. */
    cursor_calls=own_cursor=0;cursor_mw=1;draw();assert(cursor_calls==1 && !own_cursor);
    cursor_mw=0;draw();assert(cursor_calls==2 && own_cursor==1);
    before=opens;AW_WorldUIMouse(40,-70);AW_WorldUIKey(K_MOUSE1,1);assert(opens==before); /* Right-page heading is not a quest link. */
    AW_WorldUIMouse(-150,0);AW_WorldUIKey(K_MOUSE1,1);assert(opens>before); /* Left heading follows the quest. */
    AW_WorldUIKey(K_LEFTARROW,1);draw();assert(strstr(drawn,"Welcome Hors."));
    before=opens;draw();assert(opens==before); /* Drawing never fetches text. */
    AW_WorldUIKey(K_BACKSPACE,1);draw();assert(strstr(drawn,"Page 1/1") && strstr(drawn,"16 Last Seed (Day 1)"));
    assert(!AW_WorldUIKey(K_F10,1));assert(!AW_WorldUIActive() && key_dest==key_game);
    assert(aw_state.journal_count==2 && AW_StateGet(&aw_state,AW_JOURNAL,"quest")==10);
    /* DBG-AUTODIALOGUE-73, the journal chain's lines (dbg events): the entry as its page reads it (the text defines
     * filled, as drawn above), cut to a short buffer; none for an index without an entry; the quest list's row, its
     * name and its state from the marks replayed in the order earned (the quests "quest" 1 then 10, dated above) */
    {char text[64],name[AW_QB_TITLE];int finished=-1;
     assert(AW_JournalEntryShown("Quest",1,text,sizeof(text),name,sizeof(name),&finished)==1);
     assert(!strcmp(text,"Welcome Hors. An earned event.") && !strcmp(name,title) && finished==0);
     assert(AW_JournalEntryShown("quest",10,text,sizeof(text),NULL,0,NULL)==1 && !strcmp(text,"Another earned event."));
     assert(AW_JournalEntryShown("quest",5,text,sizeof(text),name,sizeof(name),&finished)==0 && !text[0]);
     assert(!strcmp(name,title) && finished==0);
     assert(AW_JournalEntryShown("quest",1,text,12,NULL,0,NULL)==2 && strlen(text)<12 && !strncmp(text,"Welcome",7));
     journal_marks=1;   /* entry 10 finishes the quest */
     assert(AW_JournalEntryShown("quest",10,text,sizeof(text),name,sizeof(name),&finished)==1 && finished==1);
     journal_marks=2;   /* entry 1 finishes it, entry 10 (earned after) restarts it: active */
     assert(AW_JournalEntryShown("quest",10,text,sizeof(text),name,sizeof(name),&finished)==1 && finished==0);
     journal_marks=0;
     /* a dated quest the catalogue lacks: listed by its id with spaces, as the book lists it; no entry of its own */
     assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("side_quest"),5,0,9)==2);
     assert(AW_JournalEntryShown("Side_Quest",5,text,sizeof(text),name,sizeof(name),&finished)==0);
     assert(!strcmp(name,"Side Quest") && finished==0);
     before=opens;assert(AW_JournalEntryShown("quest",1,text,sizeof(text),NULL,0,NULL)==1 && opens==before+2);}
    map_command();key_dest=key_game;assert(!AW_WorldUIDraw() && !AW_WorldUIActive());
    journal_command();assert(AW_WorldUIActive());AW_WorldUIKey('j',1);
    strcpy(sv.name,"census");map_command();before=region_calls;draw();assert(strstr(drawn,"no exterior position"));
    assert(!strcmp(footer,"REGION: unavailable") && region_calls==before);
    strcpy(sv.name,"seyda");assert(!AW_WorldUIDraw() && !AW_WorldUIActive());
    /* Debug mode: exact title/instruction, red selected crosshair, explicit
     * confirmation button, source coordinates stable across zoom and panning. */
    assert(teleport_command);key_dest=key_console;teleport_command();
    assert(AW_WorldUIActive() && key_dest==key_menu);AW_WorldUIKey(K_HOME,1);draw();
    assert(strstr(drawn,"DEBUG TELEPORT") && strstr(drawn,"CLICK ON TARGET TO TELEPORT"));
    assert(!strstr(drawn,"Esc closeTELEPORT") && jumps==0);
    AW_WorldUIKey(K_ENTER,1);assert(jumps==0);
    /* Initial pointer is 160,100. A click selects without moving the player. */
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);red_pixels=0;draw();
    assert(red_pixels==22 && strstr(drawn,"TELEPORT") && strstr(drawn,"test region") && jumps==0);
    AW_WorldUIKey('=',1);AW_WorldUIKey(K_RIGHTARROW,1);draw();
    AW_WorldUIMouse(120,90); /* confirmation button: 280,190 */
    jump_available=0;AW_WorldUIKey(K_MOUSE1,1);draw();
    assert(jumps==0 && AW_WorldUIActive() && strstr(drawn,"Destination unavailable"));
    assert(fabs(destination[0])<.01 && fabs(destination[1]+436.9067)<.02);
    jump_available=1;AW_WorldUIKey(K_MOUSE1,1);
    assert(jumps==1 && !AW_WorldUIActive() && key_dest==key_game);
    /* Reopening must discard the old destination. Escape cancels. */
    teleport_command();AW_WorldUIKey(K_ENTER,1);assert(jumps==1);
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());
    map_command();draw();assert(!strstr(drawn,"DEBUG TELEPORT"));AW_WorldUIKey('m',1);
    /* The default hidden HUD must not disable map tabs or explicit commands.
     * Keep the independent debug-map availability setting authoritative. */
    strcpy(sv.name,"balmora");debug_overlays=0;Cvar_SetValue("aw_map_mode",1);map_command();AW_WorldUIKey(K_HOME,1);draw();
    assert(strstr(drawn,"IN-GAME MAP PROTOTYPE") && !strstr(drawn,"Balmora"));   /* in play: names on mouse-over only */
    AW_WorldUIKey('m',1);debug_overlays=0;
    map_command();
    AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(20,8);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(map_vars[0]->value==0 && strstr(drawn,"DEBUG MAP"));
    assert(strstr(drawn,"Balmora") && marker_x>=0);
    AW_WorldUIMouse(260,0);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(map_vars[0]->value==1 && strstr(drawn,"IN-GAME MAP PROTOTYPE"));
    AW_WorldUIKey('m',1);key_dest=key_console;teleport_command();
    assert(AW_WorldUIActive() && key_dest==key_menu);draw();
    assert(strstr(drawn,"DEBUG TELEPORT"));AW_WorldUIKey(K_ESCAPE,1);
    /* Availability is distinct from HUD visibility and reports refusal. */
    Cvar_SetValue("aw_map_mode",0);Cvar_SetValue("aw_map_debug_available",0);
    map_command();draw();assert(map_vars[0]->value==1);
    AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(20,8);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);
    assert(map_vars[0]->value==1);AW_WorldUIKey('m',1);
    key_dest=key_console;teleport_command();
    assert(!AW_WorldUIActive() && key_dest==key_console);
    assert(strstr(console_message,"aw_map_debug_available"));
    Cvar_SetValue("aw_map_debug_available",1);story_restricted=1;
    teleport_command();assert(!AW_WorldUIActive() && key_dest==key_console);
    assert(strstr(console_message,"active single-player gameplay"));
    story_restricted=0;teleport_command();assert(AW_WorldUIActive());
    AW_WorldUIKey(K_ESCAPE,1);
    /* MAP-MENU-BLOCKED-COURTYARD-65: in the restricted opening M stays shut until the courtyard barrel's EnableMapMenu;
     * then it opens; the debug teleport map keeps the full rule; the journal stays shut */
    story_restricted=1;story_menus=0;
    map_command();assert(!AW_WorldUIActive());
    story_menus=AW_MENU_MAP;map_command();assert(AW_WorldUIActive());AW_WorldUIKey(K_ESCAPE,1);
    assert(!AW_WorldUIActive());
    key_dest=key_game;teleport_command();assert(!AW_WorldUIActive());key_dest=key_game;
    journal_command();assert(!AW_WorldUIActive());
    story_menus=AW_MENU_STATS|AW_MENU_MAGIC;map_command();assert(!AW_WorldUIActive());   /* only its own switch opens it */
    /* the Stats and Magic windows the same way (EnableStatsMenu, EnableMagicMenu): a panel of their menu opens */
    story_menus=0;assert(!AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_STATS));
    story_menus=AW_MENU_STATS;assert(AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_STATS));
    AW_WorldUIClose();assert(!AW_WorldUIActive());key_dest=key_game;
    assert(!AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_MAGIC));
    story_menus=AW_MENU_MAGIC;assert(AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_MAGIC));
    AW_WorldUIClose();key_dest=key_game;
    assert(!AW_WorldUIOpenPanel(menu_panel_draw,menu_panel_key,NULL));            /* any other panel: the full rule */
    story_restricted=0;story_menus=0;key_dest=key_game;
    count_box_panel_test();
    debug_overlays=1;
    strcpy(sv.name,"balmora");memset(player.v.origin,0,sizeof player.v.origin);
    drag_test_secondary(K_MOUSE3);drag_test_secondary(K_MOUSE2);
    drag_test_normal();drag_test_selection();drag_test_boundaries();drag_test_cancel();
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    custom_marker_test();normal_debug_teleport_test();
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    lava_layer_test();
    place_markers_test();
    local_map_test();
    map_v2_test();
    world_first_view_test();
    return 0;
}
