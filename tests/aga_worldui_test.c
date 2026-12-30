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
#include "aw_detect.h"      /* the detect marks' kinds (MAP-LOCAL-NORTH) */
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
static char hint[80];   /* JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75: the journal's line under the pages, as drawn */
/* the journal's line under the pages is LINE, whole, and fits the game's console letters (8 pixels, x 8 to 314) */
static int hint_is(const char *line){return !strcmp(hint,line) && strlen(hint)*8<=314-8;}
static const char *region_override;
static int cyan_pixels,cyan_left,cyan_right,cyan_top,cyan_bottom,button_x,button_y;
/* Model the registered values used by the real panel; do not bypass mode logic. */
/* six since OPENING-TUTORIAL-KEYS-65: the inventory's own key lists (aw_key_inv_use, aw_key_inv_drop) */
/* eight since MAP-MULTI-MARKERS-66: aw_map_markers_max and aw_compass, registered last */
/* nine since INVENTORY-ITEM-INFO-67: the inventory's information key (aw_key_inv_info) */
/* ten since MAP-VERSION-2-DEFAULT-68: aw_map_version, registered last (map_vars[9]) */
/* eleven since READING-PAPER-BACKGROUNDS-75 D2b: aw_journal_buttons (map_vars[10]) */
/* twelve since MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): aw_map_picture (map_vars[11]) */
/* fourteen since INVENTORY-ITEM-INFO-STYLE2-66: the inventory's style and its close key (aw_inventory_style,
 * aw_key_inv_close), (map_vars[12], map_vars[13]), followed by aw_stolenhint */
static cvar_t *map_vars[15];static int map_var_count,debug_overlays=1;
void Cvar_RegisterVariable(cvar_t *v){assert(map_var_count<15);v->value=atof(v->string);map_vars[map_var_count++]=v;}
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
static void (*inv_command)(void);        /* INVENTORY-HINT-PER-KIND: aw_inventory keys (aga_inventory_ui_test.c) */
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_teleport_map"))teleport_command=fn;else if(!strcmp(name,"aw_worldmap"))map_command=fn;else if(!strcmp(name,"aw_journal"))journal_command=fn;
    else if(!strcmp(name,"aw_map_debug"))map_debug_command=fn;else if(!strcmp(name,"aw_map_type"))map_type_command=fn;
    else if(!strcmp(name,"aw_inv_rows"))inv_rows_command=fn;else if(!strcmp(name,"aw_inventory"))inv_command=fn;}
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
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76: the panel at the title (aw_statswin.h AW_WorldUIOpenTitlePanel), title_panel_test */
int AW_WorldUIOpenTitlePanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),
                             int return_to);
void AW_WorldUIClose(void);
static void menu_panel_draw(void){}
static int menu_panel_key(int key,int x,int y){(void)key;(void)x;(void)y;return 1;}
/* ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box over a panel (aw_statswin.h AW_WorldUICountBox) */
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count));
int AW_WorldUICountBoxOpen(void);
/* BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the same box with the game's question over the thing's name */
int AW_WorldUICountBoxAsk(const char *label,const char *item,int max,void (*ok)(int count));
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the same box over the loot window (aw_cstrip.c), no window of this file open */
int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count));
int AW_WorldUICountBoxOverKey(int key,int x,int y);
void AW_WorldUICountBoxOverPointer(int x,int y,int held);
int AW_WorldUICountBoxOverDraw(void);
int AW_WorldUICountBoxOverCount(void);
void AW_WorldUICountBoxOverClose(void);
static int panel_keys,counted=-1,counted_calls;
static char small_want[96];static int small_x=-1,small_y=-1;   /* where AW_SmallStringColor drew SMALL_WANT */
static int count_panel_key(int key,int x,int y){(void)key;(void)x;(void)y;panel_keys++;return 1;}
static void count_ok(int count){counted=count;counted_calls++;}
int AW_ReaderActive(void){return 0;}
int AW_CharacterActive(void){return 0;}
#ifdef AW_PIT_LINK
static int gallery,pit_owned,pit_playing,pit_notices,map_notices;
int AW_GalleryActive(void){return gallery;}
int AW_PitOwnsInput(void){return pit_owned;}
int AW_PitPlaying(void){return pit_playing;}
void AW_UIHeldNotice(const char *text,double duration,double hold){
    if(!strcmp(text,"Map is disabled in the Vivec Arena mode.")){
        assert(hold>0 && duration>=hold);map_notices++;return;
    }
    assert(!strcmp(text,"Journal is disabled in the Vivec Arena mode."));
    assert(hold>0 && duration>=hold);pit_notices++;
}
void AW_InventoryOpen(void);
void AW_WorldUIClose(void);
const char *AW_InventoryShutReason(void);
const char *AW_WorldUIMenuShutReason(void);
#else
int AW_GalleryActive(void){return 0;}
#endif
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
    if(y==190 && x>=8){n=strlen(hint);assert(n<79);hint[n]=c;hint[n+1]=0;}   /* the journal's line under the pages */
}
/* MAP-ORIGINAL-POI-66: the 5x5 place squares drawn, by centre */
static int squares_n,square_xy[16][2];
/* stage 3: the door markers drawn (3x3 in the door colour), the last one's centre */
static int door_fills,door_x,door_y;
/* MAP-LOCAL-NORTH: the creature detect marks drawn on the room's map (3x3 in their colour), the last one's centre */
static int detect_fills,detect_x,detect_y;
/* the time the map reads (aga_hook_stubs.c's is always 0): the detect marks are read again only when it moves; a file
 * that includes this one with a clock of its own names it as WORLDUI_TEST_CLOCK (aga_inventory_ui_test.c) */
#ifndef WORLDUI_TEST_CLOCK
static double test_time;
double Sys_FloatTime(void){return test_time;}
#define WORLDUI_TEST_CLOCK test_time
#endif
/* MAP-VERSION-2-DEFAULT-68: version 2's footer tabs filled as lit (1 World, 2 Local, 4 Markers) */
static int tabs_lit;
/* READING-PAPER-BACKGROUNDS-75 v5: the fills of one colour (FILL_WATCH) in the last frame: their pixels, each row's
 * pixels, their left and right */
static int fill_watch=-1,fill_pixels,fill_row[200],fill_left,fill_right;
void AW_UIFill(int x,int y,int w,int h,int c){
    if(c==fill_watch){
        int j;fill_pixels+=w*h;
        for(j=y;j<y+h && j<200;j++)if(j>=0)fill_row[j]+=w;
        if(x<fill_left)fill_left=x;if(x+w-1>fill_right)fill_right=x+w-1;
    }
    if(h==9 && y==174 && c==AW_UIColor(48,39,22))tabs_lit|=x==216?1:x==242?2:x==268?4:8;
    if(w==3 && h==3 && c==AW_UIColor(214,96,64)){door_fills++;door_x=x+1;door_y=y+1;}
    if(w==3 && h==3 && c==AW_UIColor(230,64,40)){detect_fills++;detect_x=x+1;detect_y=y+1;}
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
/* READING-PAPER-BACKGROUNDS-75 D2: the reading paper taken and let go (aw_ui.c; no art here, so the plain pages) */
static int paper_opens,paper_closes;
int AW_UIPaperOpen(void){paper_opens++;return 0;}
void AW_UIPaperClose(void){paper_closes++;}
int AW_UIWidth(const char *s){return (int)strlen(s)*6;}
/* READING-PAPER-BACKGROUNDS-75: where the left page's text starts (aw_worldui.c JOURNAL_LEFT_X): 14, then 18 (D2), now
 * 22, the maintainer's mockup's margin (v5) */
#define LEFT_TEXT_X 22
#define RIGHT_TEXT_X 171   /* the right page's (JOURNAL_RIGHT_X: 1 pixel right of the old 170) */
/* READING-PAPER-BACKGROUNDS-75 v5: a line's baseline row in these stubs (tests/aga_hook_stubs.c AW_UIBaseline): a text
 * whose baseline is at B is drawn from row B - 10 */
#define STUB_BASELINE 10
/* JOURNAL-LOOK-NOT-ORIGINAL-75: the colour the text COLOUR_OF was drawn in last (-1 not drawn) */
static char colour_of[64];static int colour_got=-1;
static void draw(void);
/* JOURNAL-LOOK-NOT-ORIGINAL-75 step 3: where it was drawn (its box: x, y, width, height; a plain text's width 6 a letter) */
static int colour_x,colour_y,colour_w,colour_h;
static void colour_seen(int x,int y,int w,int h,const char *s,int c){
    if(colour_of[0] && !strcmp(s,colour_of)){colour_got=c;colour_x=x;colour_y=y;colour_w=w;colour_h=h;}
}
/* READING-PAPER-BACKGROUNDS-75 v5: each capital drawn alone by AW_UIText in the last frame: its colour and place (-1 not
 * drawn) */
static int letter_colour[26],letter_x[26],letter_y[26];
static const char *const v5_words[4]={"Topics","Quests","Cancel","Back"};static int word_colour[4];
void AW_UIText(int x,int y,const char *s,int c){
    int k;
    strcat(drawn,s);colour_seen(x,y,(int)strlen(s)*6,14,s,c);
    if(s[0]>='A' && s[0]<='Z' && !s[1]){letter_colour[s[0]-'A']=c;letter_x[s[0]-'A']=x;letter_y[s[0]-'A']=y;}
    for(k=0;k<4;k++)if(!strcmp(s,v5_words[k]))word_colour[k]=c;
}
static int drawn_colour(const char *s){snprintf(colour_of,sizeof(colour_of),"%s",s);colour_got=-1;draw();colour_of[0]=0;return colour_got;}
const char *AW_WorldUIName(void);
/* MAP-VERSION-2-DEFAULT-68: map version 2's title as drawn: in the game's font (title_game, centred in the title bar's
 * band) or in the console glyphs (title_console, at title_console_x) */
static char title_game[80],title_console[80];static int title_console_x;
void AW_SmallStringColor(int x,int y,int width,const char *s,int c){
    if(small_want[0] && !strcmp(s,small_want)){small_x=x;small_y=y;}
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
        /* READING-PAPER-BACKGROUNDS-75 D2: the pages' text blocks 18..150 and 171..303, inside the art's pages (13..154
         * and 165..308) */
        assert((x>=10 && x+w<=154) || (x>=166 && x+w<=303));
        /* the right page's letter index starts a row higher (its first box at row 4, its ink from row 5) */
        assert(AW_UIWidth(s)<=w);assert(y>=(x>=166?4:5) && y+h<=188);
    }
    if(x==LEFT_TEXT_X && y>=26 && y<110 && h==14)heading_rows++;
    strcat(drawn,s);colour_seen(x,y,w,h,s,c);
}
/* The window title (UI-INVENTORY-HEADING-CENTRE-42) is centred by painted bounds; same text record. JOURNAL-INDEX-
 * LETTERS-OVERLAP-75: each centred text of a frame is also kept by itself (the index's single letters cannot be found
 * in the joined record), and written to CENTRED_LOG when set (x y w h text, for tests/test_journal_index_font.py,
 * which draws them again through the real renderer with the game's font) */
static char centred[64][24];static int centred_n;static FILE *centred_log;
void AW_UITextCentred(int x,int y,int w,int h,const char *s,int c){
    if(centred_n<64)snprintf(centred[centred_n++],sizeof(centred[0]),"%s",s);
    if(centred_log)fprintf(centred_log,"%d %d %d %d %s\n",x,y,w,h,s);
    AW_UITextBox(x,y,w,h,s,c);
}
/* was S drawn centred in the last frame */
static int centred_shown(const char *s){int i;for(i=0;i<centred_n;i++)if(!strcmp(centred[i],s))return 1;return 0;}
/* the letter index on screen: its first and last letter of each column */
static int index_shown(void){return centred_shown("A") && centred_shown("M") && centred_shown("N") && centred_shown("Z");}
static int line_chars;   /* JOURNAL-LOOK-NOT-ORIGINAL-75 step 3: letters a line when set (more pages), else width/6 */
const char *AW_UILine(const char *p,int width,char *out,int capacity){
    int n=0,most=line_chars?line_chars:width/6;
    while(*p && n<most && n<capacity-1)out[n++]=*p++;
    out[n]=0;return p;
}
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
static void draw(void){
    memset(letter_colour,-1,sizeof(letter_colour));memset(word_colour,-1,sizeof(word_colour));fill_pixels=0;memset(fill_row,0,sizeof(fill_row));fill_left=1000;
    fill_right=-1;title_game[0]=title_console[0]=0;title_console_x=-1;tabs_lit=0;squares_n=0;door_fills=0;door_x=door_y=-1;detect_fills=0;detect_x=detect_y=-1;cyan_pixels=red_pixels=0;cyan_left=cyan_top=1000;cyan_right=cyan_bottom=-1;button_x=button_y=-1;drawn[0]=footer[0]=hint[0]=0;heading_rows=0;marker_x=marker_y=-1;centred_n=0;assert(AW_WorldUIDraw());}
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
    room.type=mod_brush;room.numsurfaces=room.nummodelsurfaces=2;room.surfaces=s;room.surfedges=se;room.edges=e;room.vertexes=v;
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
/* INTERIOR-MAP-SPLIT-INTO-GRID-75: the room's plan without the grid. A room of 1024 x 512 units whose floor the compiler
 * cut in two at x 0 (the two halves share that edge, as the Census and Excise Office's floor is cut every 224 units),
 * its west wall, and a table top of 64 x 32 units kept as a brush part around its own origin and placed at 256, 128
 * turned by 90 degrees (aw_mwhost.c map_part, as the office's 260 func_wall parts). The plan's points on the screen of
 * map version 1: x 14 + (x + 512) * 0.28515625, y 23 + (256 - y) * 0.28515625. */
extern int (*aw_worldui_part)(int i,model_t **model,float *origin,float *angles);
static model_t plan_part;
static int plan_part_on;
static int plan_part_at(int i,model_t **model,float *origin,float *angles){
    if(!plan_part_on || i>1)return -1;
    if(i==1)return 0;                                     /* an edict without a brush model */
    *model=&plan_part;origin[0]=256;origin[1]=128;origin[2]=0;angles[0]=0;angles[1]=90;angles[2]=0;return 1;
}
static int plan_x(float x){return 4+(int)floor(10+(x+512)*0.28515625f);}
static int plan_y(float y){return 19+(int)floor(4+(256-y)*0.28515625f);}
/* the fog step of a background pixel of the plan (0 explored .. 4 unexplored), -1 for another colour: the plan's
 * background (15, 20, 23) mixed toward the fog (20, 18, 14) in quarters, as the fixture's AW_UIColor sums them */
static int plan_fog_step(int c){
    static const int step[5][3]={{15,20,23},{16,20,21},{17,19,19},{18,19,17},{20,18,14}};int i;
    for(i=0;i<5;i++)if(c==AW_UIColor(step[i][0],step[i][1],step[i][2]))return i;
    return -1;
}
static void local_plan_test(void){
    static mvertex_t v[12];static medge_t e[15];static int se[16];static msurface_t s[4];static mplane_t pl[3];static model_t room;
    static const float corner[12][3]={{-512,-256,0},{0,-256,0},{0,256,0},{-512,256,0},{512,-256,0},{512,256,0},
                                      {-512,-256,128},{-512,256,128},{0,0,32},{64,0,32},{64,32,32},{0,32,32}};
    static const unsigned short edge[15][2]={{0,0},{0,1},{1,2},{2,3},{3,0},{1,4},{4,5},{5,2},{3,7},{7,6},{6,0},
                                             {8,9},{9,10},{10,11},{11,8}};
    /* the west half, the east half (its edge -2 is the cut), the west wall (-4: shared with the floor, another plane),
     * the table top */
    static const int surfedge[16]={1,2,3,4, 5,6,7,-2, -4,8,9,10, 11,12,13,14};
    edict_t *player=svs.clients[0].edict;int i,x,y,step,last,seen[5],floorc=AW_UIColor(110,92,58),wall=AW_UIColor(232,214,160);
    int background=AW_UIColor(15,20,23);float px,py;
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    for(i=0;i<12;i++)memcpy(v[i].position,corner[i],sizeof corner[i]);
    for(i=0;i<15;i++){e[i].v[0]=edge[i][0];e[i].v[1]=edge[i][1];}
    memcpy(se,surfedge,sizeof se);
    pl[0].normal[2]=1;pl[1].normal[0]=1;pl[2].normal[2]=1;pl[2].dist=32;
    for(i=0;i<4;i++){s[i].plane=&pl[i<2?0:i-1];s[i].firstedge=i*4;s[i].numedges=4;}
    room.type=mod_brush;room.numsurfaces=4;room.firstmodelsurface=0;room.nummodelsurfaces=3;room.surfaces=s;
    room.surfedges=se;room.numsurfedges=16;room.edges=e;room.numedges=15;room.vertexes=v;room.numvertexes=12;
    room.planes=pl;room.numplanes=3;
    room.mins[0]=-512;room.mins[1]=-256;room.maxs[0]=512;room.maxs[1]=256;room.maxs[2]=128;
    plan_part=room;plan_part.firstmodelsurface=3;plan_part.nummodelsurfaces=1;
    plan_part.mins[0]=0;plan_part.mins[1]=0;plan_part.maxs[0]=64;plan_part.maxs[1]=32;
    aw_worldui_part=plan_part_at;plan_part_on=1;
    map_version=0;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);doors_on=0;inside=1;
    strcpy(sv.name,"census");sv.worldmodel=&room;
    /* 1. the whole room explored: the plan's lines as they stand */
    AW_MapFogReset();
    for(py=-250;py<256;py+=16)for(px=-506;px<512;px+=32)AW_MapFogRoomReveal("census",px,py,room.mins,room.maxs);
    player->v.origin[0]=-400;player->v.origin[1]=0;
    console_log[0]=0;map_command();assert(AW_WorldUIActive());draw();
    /* the plan's picture and the cut table: 312 x 154 bytes while the map is open; one cut left out */
    assert(strstr(console_log,"Local map: census, 4 faces (1 parts), ") && strstr(console_log," 1 seams left out, 48048 bytes"));
    assert(pixels[plan_y(0)*320+plan_x(-512)]==wall);                       /* the west wall */
    assert(pixels[plan_y(-256)*320+plan_x(-256)]==floorc);                  /* the floor's south edge */
    assert(pixels[plan_y(-100)*320+plan_x(0)]==background);                 /* no line where the floor was cut */
    assert(pixels[plan_y(160)*320+plan_x(224)]==floorc);                    /* the table's west edge where it stands, */
    assert(pixels[plan_y(192)*320+plan_x(240)]==floorc);                    /* and its north edge: 32 wide, 64 deep */
    assert(pixels[plan_y(144)*320+plan_x(320)]==background);                /* not as it lies unturned */
    assert(pixels[plan_y(16)*320+plan_x(64)]==background);                  /* nor around the room's origin */
    AW_WorldUIKey('m',1);
    /* 2. explored from the west end only: the explored edge fades into the fog step by step, never a hard step */
    AW_MapFogReset();player->v.origin[0]=-400;player->v.origin[1]=0;
    map_command();assert(AW_WorldUIActive() && AW_MapFogRooms()==1);draw();
    for(i=0;i<5;i++)seen[i]=0;
    for(last=-1,x=plan_x(-512)+1;x<plan_x(512);x++){
        if(abs(x-plan_x(-400))<=13)continue;                                /* the player's arrow */
        step=plan_fog_step(pixels[plan_y(-128)*320+x]);assert(step>=0);
        assert(last<0 || (step>=last && step-last<=1));                    /* deeper to the east, a step at a time */
        seen[step]++;last=step;
    }
    for(i=0;i<5;i++)assert(seen[i]>0);                                      /* explored, three steps between, fog */
    for(last=-1,y=plan_y(256)+1;y<plan_y(-256);y++){                       /* and along a column at the edge */
        step=plan_fog_step(pixels[y*320+plan_x(-48)]);
        if(step<0)continue;
        assert(last<0 || abs(step-last)<=1);last=step;
    }
    assert(pixels[plan_y(0)*320+plan_x(-512)]==wall && pixels[plan_y(-128)*320+plan_x(500)]==AW_UIColor(20,18,14));
    AW_WorldUIKey('m',1);
    aw_worldui_part=NULL;plan_part_on=0;
    inside=0;sv.worldmodel=NULL;strcpy(sv.name,"balmora");memset(player->v.origin,0,sizeof player->v.origin);
    AW_MapFogReset();debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
/* MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): the room's picture from above, as OpenMW's local map draws it.
 * The room of local_plan_test (1024 x 512 units, map version 1's plan_x and plan_y) with its faces textured: the floor
 * (texel 37) under a ceiling, a wall, a water face over its south-east corner, a sky face and a see-through face whose
 * texels are all holes; and a table top (texel 90) placed and turned as a CHIM room's placement is: an entity linked
 * into two of the room map's leaves (chim_room.c LinkOne), not an edict. The colour map's row R turns index I into
 * I + R, so a pixel shows which row shaded it: OpenMW's light (-0.3, -0.3, 0.7), ambient 0.3 and diffuse 0.7, puts a
 * face looking up at 0.899 of its colour, row 6. */
typedef struct{texture_t t;byte texels[16*16+8*8+4*4+2*2];}pic_tex_t;
static void pic_texture(pic_tex_t *x,const char *name,int texel){
    memset(x,0,sizeof *x);strncpy(x->t.name,name,sizeof x->t.name-1);x->t.width=x->t.height=16;
    x->t.offsets[0]=sizeof(texture_t);x->t.offsets[1]=x->t.offsets[0]+256;x->t.offsets[2]=x->t.offsets[1]+64;
    x->t.offsets[3]=x->t.offsets[2]+16;memset(x->texels,texel,sizeof x->texels);
}
/* the room of local_picture_test (and local_north_test), made again at each call; the client's map is this room */
static model_t *picture_room(void){
    enum{FACES=8};
    static mvertex_t v[FACES*4];static medge_t e[FACES*4+1];static int se[FACES*4];static msurface_t s[FACES];
    static mplane_t pl[3];static mtexinfo_t ti[5];static pic_tex_t tex[5];static model_t room,table;
    static byte colormap[256*VID_GRADES];static mleaf_t leafs[3];static efrag_t links[2];static entity_t placed;
    /* the faces: x0 y0 x1 y1 z (the wall: y0 .. y1 at x0, z 0 .. 128), plane, texture, flags */
    static const struct{float x0,y0,x1,y1,z;int plane,texture,flags;}face[FACES]={
        {-512,-256,0,256,0,0,0,0},{0,-256,512,256,0,0,0,0},           /* the floor's two halves */
        {-512,-256,-512,256,0,2,0,0},                                 /* the west wall */
        {256,-256,512,-128,16,0,2,SURF_DRAWTURB},                     /* water over the floor's south-east corner */
        {-512,-256,0,256,128,1,0,0},                                  /* a ceiling over the west half */
        {-256,0,-128,128,64,0,3,SURF_DRAWSKY},                        /* sky */
        {-128,0,-64,128,48,0,4,0},                                    /* see-through, every texel a hole */
        {0,0,64,32,32,0,1,0}};                                        /* the table top, around its own origin */
    int i,k;
    for(i=0;i<256*VID_GRADES;i++)colormap[i]=(byte)((i&255)+i/256);
    pic_texture(&tex[0],"floor",37);pic_texture(&tex[1],"table",90);pic_texture(&tex[2],"*water",120);
    pic_texture(&tex[3],"sky1",200);pic_texture(&tex[4],"{grate",255);
    for(i=0;i<5;i++){ti[i].vecs[0][0]=1;ti[i].vecs[1][1]=1;ti[i].texture=&tex[i].t;}
    pl[0].normal[2]=1;pl[1].normal[2]=-1;pl[1].dist=-128;pl[2].normal[0]=1;pl[2].dist=-512;   /* up, down, west */
    for(i=0;i<FACES;i++){
        for(k=0;k<4;k++){
            float *p=v[i*4+k].position;
            if(face[i].plane==2){p[0]=face[i].x0;p[1]=k==0||k==3?face[i].y0:face[i].y1;p[2]=k<2?0:128;}
            else{p[0]=k==0||k==3?face[i].x0:face[i].x1;p[1]=k<2?face[i].y0:face[i].y1;p[2]=face[i].z;}
            e[i*4+k+1].v[0]=(unsigned short)(i*4+k);e[i*4+k+1].v[1]=(unsigned short)(i*4+(k+1)%4);se[i*4+k]=i*4+k+1;
        }
        s[i].plane=&pl[face[i].plane];s[i].firstedge=i*4;s[i].numedges=4;
        s[i].texinfo=&ti[face[i].texture];s[i].flags=face[i].flags;
    }
    room.type=mod_brush;room.numsurfaces=FACES;room.firstmodelsurface=0;room.nummodelsurfaces=FACES-1;room.surfaces=s;
    room.surfedges=se;room.numsurfedges=FACES*4;room.edges=e;room.numedges=FACES*4+1;room.vertexes=v;
    room.numvertexes=FACES*4;room.planes=pl;room.numplanes=3;
    room.mins[0]=-512;room.mins[1]=-256;room.maxs[0]=512;room.maxs[1]=256;room.maxs[2]=128;
    table=room;table.firstmodelsurface=FACES-1;table.nummodelsurfaces=1;
    /* the placement: linked into leaves 1 and 2, its own efrag the first */
    placed.model=&table;placed.origin[0]=256;placed.origin[1]=128;placed.angles[1]=90;placed.efrag=&links[0];
    links[0].entity=links[1].entity=&placed;links[0].entnext=&links[1];links[0].leaf=&leafs[1];links[1].leaf=&leafs[2];
    leafs[1].efrags=&links[0];leafs[2].efrags=&links[1];room.leafs=leafs;room.numleafs=2;
    vid.colormap=colormap;cl.worldmodel=&room;
    return &room;
}
static void local_picture_test(void){
    edict_t *player=svs.clients[0].edict;int i,x,last,seen[5],steps[5]={43,59,75,91,0};float px,py;model_t *room;
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    room=picture_room();
    map_version=0;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);doors_on=0;inside=1;
    strcpy(sv.name,"census");sv.worldmodel=room;
    /* 1. explored: the picture */
    AW_MapFogReset();
    for(py=-250;py<256;py+=16)for(px=-506;px<512;px+=32)AW_MapFogRoomReveal("census",px,py,room->mins,room->maxs);
    player->v.origin[0]=-400;player->v.origin[1]=0;
    console_log[0]=0;map_command();assert(AW_WorldUIActive());draw();
    assert(pixels[plan_y(-128)*320+plan_x(-384)]==37+6);                    /* the floor, shaded; no ceiling over it */
    /* five faces looking up drawn (the floor's halves, the water, the see-through face, the table), the placement once
     * for its two links; the picture and its fogged copy 312 x 154 bytes each and the fog steps' table (5 x 256) while
     * the map is open, the picture and a height a pixel while it is made */
    assert(strstr(console_log,"Local map: census, a picture of 5 faces (1 parts), ") &&
           strstr(console_log," 97376 bytes (144144 while made)"));
    assert(pixels[plan_y(160)*320+plan_x(240)]==90+6);                      /* the table where it stands, turned */
    assert(pixels[plan_y(144)*320+plan_x(288)]==37+6);                      /* not as it lies unturned */
    assert(pixels[plan_y(-192)*320+plan_x(384)]==37+6+16);                  /* the floor through the water, darker */
    assert(pixels[plan_y(64)*320+plan_x(-192)]==37+6);                      /* no sky drawn */
    assert(pixels[plan_y(64)*320+plan_x(-96)]==37+6);                       /* the see-through face's holes */
    assert(pixels[plan_y(0)*320+plan_x(-511)]==37+6);                       /* the wall is seen edge on: not drawn */
    AW_WorldUIKey('m',1);
    /* 2. explored from the west end only: the picture fades into the fog a quarter darker a step (the colour map's
     * rows 16, 32 and 48), then the fog's colour */
    AW_MapFogReset();player->v.origin[0]=-400;player->v.origin[1]=0;
    map_command();assert(AW_WorldUIActive());draw();
    steps[4]=AW_UIColor(20,18,14);
    for(i=0;i<5;i++)seen[i]=0;
    for(last=-1,x=plan_x(-512)+1;x<plan_x(512);x++){
        int c=pixels[plan_y(64)*320+x],step;
        if(abs(x-plan_x(-400))<=13)continue;                                /* the player's arrow */
        for(step=0;step<5 && steps[step]!=c;step++){}
        assert(step<5);assert(last<0 || (step>=last && step-last<=1));seen[step]++;last=step;
    }
    for(i=0;i<5;i++)assert(seen[i]>0);
    AW_WorldUIKey('m',1);
    /* 3. aw_map_picture 0, and no colour map: the outline plan, as before */
    Cvar_SetValue("aw_map_picture",0);console_log[0]=0;map_command();draw();
    assert(strstr(console_log,"Local map: census, 7 faces (1 parts), ") && strstr(console_log," 48048 bytes"));
    assert(pixels[plan_y(-128)*320+plan_x(-384)]==AW_UIColor(15,20,23));
    AW_WorldUIKey('m',1);Cvar_SetValue("aw_map_picture",1);
    vid.colormap=NULL;console_log[0]=0;map_command();draw();
    assert(strstr(console_log,"Local map: census, 7 faces (1 parts), "));AW_WorldUIKey('m',1);
    cl.worldmodel=NULL;inside=0;sv.worldmodel=NULL;strcpy(sv.name,"balmora");memset(player->v.origin,0,sizeof player->v.origin);
    AW_MapFogReset();debug_overlays=1;Cvar_SetValue("aw_map_mode",0);
}
/* MAP-LOCAL-NORTH (INTERIOR-MAP-SPLIT-INTO-GRID-75): a room's map turned by its north marker, as OpenMW turns its local
 * map (apps/openmw/mwrender/localmap.cpp: every map position turned counter-clockwise by the marker's rotation about z,
 * about the room's centre, 99-104 and 441; the player's arrow by the same, 495-496), the angle read from the room map's
 * worldspawn (_aw_north, degrees, written by tools/cell_numbers.py). The room of local_picture_test with the door of
 * local_map_test (-450, 100) and the player at its west end (-400, 0) facing east, an arrow drawn only on its pointing
 * half. Turned 180 degrees (Vivec, Hlaalu Underworks turns 180.482): the table, the door, the player and the explored
 * west end lie mirrored through the room's centre and the arrow points west. Turned 90 degrees: the room stands upright
 * (146 / 1024 of a pixel a unit, centred) with the table where a counter-clockwise turn puts it, the arrow pointing up.
 * "0" or no key: north up, as before. Before: every room north up. */
#define NORTH_ARROW 77   /* the test arrow's colour (no other drawing of the room's map uses it) */
extern int (*aw_worldui_detected)(float (*out)[3],unsigned char *kind,int max);
/* a creature the player's Detect Animal found at 300, -150 */
static int north_detected(float (*out)[3],unsigned char *kind,int max){
    if(max<1)return 0;
    out[0][0]=300;out[0][1]=-150;out[0][2]=0;kind[0]=AW_DETECT_ANIMAL;return 1;
}
static int north90_x(float x,float y){(void)x;return 4+(int)floor(119.5f+(-y+256)*0.142578125f);}
static int north90_y(float x,float y){(void)y;return 19+(int)floor(4+(512-x)*0.142578125f);}
/* the arrow's pixels around CX, CY: left of, right of, above and below its centre */
static void north_arrow_sides(int cx,int cy,int *left,int *right,int *above,int *below){
    int x,y;*left=*right=*above=*below=0;
    for(y=cy-12;y<=cy+12;y++)for(x=cx-12;x<=cx+12;x++){
        if(x<0 || x>=320 || y<0 || y>=200 || pixels[y*320+x]!=NORTH_ARROW)continue;
        if(x<cx-1)(*left)++;if(x>cx+1)(*right)++;if(y<cy-1)(*above)++;if(y>cy+1)(*below)++;
    }
}
static void local_north_test(void){
    edict_t *player=svs.clients[0].edict;int i,left,right,above,below,fogc=AW_UIColor(20,18,14);float px,py;model_t *room;
    double clock_was=WORLDUI_TEST_CLOCK;
    if(AW_WorldUIActive())AW_WorldUIKey(K_ESCAPE,1);
    room=picture_room();
    memset(arrow_pixels,255,sizeof arrow_pixels);
    for(i=0;i<6*64;i++)if(i%64<16)arrow_pixels[i]=NORTH_ARROW;   /* the arrow's top six rows: it points up */
    arrow_on=1;cl.viewangles[YAW]=0;aw_worldui_detected=north_detected;
    WORLDUI_TEST_CLOCK=clock_was+1000;   /* the marks read anew */
    map_version=0;debug_overlays=0;Cvar_SetValue("aw_map_mode",1);doors_on=1;inside=1;
    strcpy(sv.name,"census");sv.worldmodel=room;player->v.origin[0]=-400;player->v.origin[1]=0;
    /* 1. turned 180 degrees, the whole room explored */
    room->entities=(char *)"{\n\"classname\" \"worldspawn\"\n\"_aw_north\" \"180\"\n\"_aw_cell_id\" \"census\"\n}\n"
                           "{\n\"_aw_north\" \"90\"\n}\n";
    AW_MapFogReset();
    for(py=-250;py<256;py+=16)for(px=-506;px<512;px+=32)AW_MapFogRoomReveal("census",px,py,room->mins,room->maxs);
    console_log[0]=0;map_command();assert(AW_WorldUIActive());draw();
    assert(pixels[plan_y(-160)*320+plan_x(-240)]==90+6);                    /* the table, mirrored through the centre */
    assert(strstr(console_log,"Local map: census turned 180.0 degrees by its north marker."));
    assert(pixels[plan_y(160)*320+plan_x(240)]==37+6);                      /* the floor where it stands north up */
    assert(pixels[plan_y(192)*320+plan_x(-384)]==37+6+16);                  /* the water's corner, mirrored */
    assert(door_fills==1 && abs(door_x-plan_x(450))<=1 && abs(door_y-plan_y(-100))<=1);   /* the door, mirrored */
    assert(detect_fills==1 && abs(detect_x-plan_x(-300))<=1 && abs(detect_y-plan_y(150))<=1);   /* the detect mark */
    north_arrow_sides(plan_x(400),plan_y(0),&left,&right,&above,&below);
    assert(left>10 && !right);                                              /* the player at the east end, facing west */
    AW_WorldUIKey('m',1);
    /* 2. turned 180 degrees, explored from the player's end only: the explored end is the picture's east end */
    AW_MapFogReset();
    map_command();assert(AW_WorldUIActive());draw();
    assert(pixels[plan_y(200)*320+plan_x(450)]==37+6);                      /* the room's -450, -200: explored */
    assert(pixels[plan_y(-200)*320+plan_x(-450)]==fogc);                    /* the room's 450, 200: unexplored */
    assert(door_fills==1);                                                  /* the explored door still shown */
    AW_WorldUIKey('m',1);
    /* 3. turned 90 degrees: upright, the table where a counter-clockwise turn puts it, explored from the player's end */
    room->entities=(char *)"{\n\"classname\" \"worldspawn\"\n\"_aw_north\" \"90\"\n}\n";
    AW_MapFogReset();
    for(py=-250;py<256;py+=16)for(px=-506;px<512;px+=32)AW_MapFogRoomReveal("census",px,py,room->mins,room->maxs);
    console_log[0]=0;map_command();draw();
    assert(strstr(console_log,"Local map: census turned 90.0 degrees by its north marker."));
    assert(pixels[north90_y(240,160)*320+north90_x(240,160)]==90+6);        /* the table: up and left of the centre */
    assert(pixels[north90_y(-240,-160)*320+north90_x(-240,-160)]==37+6);    /* not where a clockwise turn puts it */
    assert(pixels[96*320+100]==fogc && pixels[96*320+160]==37+6);           /* upright: outside the room left of it */
    assert(pixels[160*320+175]==37+6);                                      /* and the room's west end at the bottom */
    assert(door_fills==1 && abs(door_x-north90_x(-450,100))<=1 && abs(door_y-north90_y(-450,100))<=1);
    assert(detect_fills==1 && abs(detect_x-north90_x(300,-150))<=1 && abs(detect_y-north90_y(300,-150))<=1);
    north_arrow_sides(north90_x(-400,0),north90_y(-400,0),&left,&right,&above,&below);
    assert(above>10 && !below);                                             /* facing east: up on the turned picture */
    AW_WorldUIKey('m',1);
    AW_MapFogReset();map_command();draw();
    assert(pixels[north90_y(-450,-200)*320+north90_x(-450,-200)]==37+6);    /* explored */
    assert(pixels[north90_y(450,200)*320+north90_x(450,200)]==fogc);        /* unexplored */
    AW_WorldUIKey('m',1);
    /* 4. the builder's text as the engine reads it: 180.482 (Vivec, Hlaalu Underworks); "0", "abc" and no key: north up,
     * the door where it stands, no turn on the console */
    room->entities=(char *)"{\n\"_aw_north\" \"180.482\"\n}\n";
    console_log[0]=0;map_command();draw();
    assert(strstr(console_log,"Local map: census turned 180.5 degrees by its north marker."));
    AW_WorldUIKey('m',1);
    for(i=0;i<3;i++){
        static const char *const flat[3]={"{\n\"_aw_north\" \"0\"\n}\n","{\n\"_aw_north\" \"abc\"\n}\n",
                                          "{\n\"classname\" \"worldspawn\"\n}\n{\n\"_aw_north\" \"180\"\n}\n"};
        room->entities=(char *)flat[i];
        for(py=-250;py<256;py+=16)for(px=-506;px<512;px+=32)AW_MapFogRoomReveal("census",px,py,room->mins,room->maxs);
        console_log[0]=0;map_command();draw();
        assert(!strstr(console_log,"turned") && pixels[plan_y(160)*320+plan_x(240)]==90+6);
        assert(door_fills==1 && abs(door_x-plan_x(-450))<=1 && abs(door_y-plan_y(100))<=1);
        assert(detect_fills==1 && abs(detect_x-plan_x(300))<=1 && abs(detect_y-plan_y(-150))<=1);
        north_arrow_sides(plan_x(-400),plan_y(0),&left,&right,&above,&below);
        assert(right>10 && !left);                                          /* facing east: right, as before */
        AW_WorldUIKey('m',1);
    }
    room->entities=NULL;arrow_on=0;memset(arrow_pixels,0,sizeof arrow_pixels);doors_on=0;
    aw_worldui_detected=NULL;WORLDUI_TEST_CLOCK=clock_was;   /* the next room drawn reads no marks (the clock went back) */
    cl.worldmodel=NULL;inside=0;sv.worldmodel=NULL;strcpy(sv.name,"balmora");memset(player->v.origin,0,sizeof player->v.origin);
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
/* JOURNAL-LOOK-NOT-ORIGINAL-75 (JOURNAL-HYPERLINKS-QUEST-ENTRIES-67): two topics whose names are in the dated entries'
 * texts ("Welcome Hors. An earned event.", "Another earned event."), in any case */
static const char *const linked_topics[]={"welcome","Earned Event"};
static int linked_count(void){return 2;}
static int linked_at(int i,int *entry,int *topic,const char **speaker){*entry=i;*topic=i;*speaker="Caius";return 1;}
static int linked_topic_name(int topic,char *out,int capacity){
    if(topic<0 || topic>1)return 0;
    snprintf(out,capacity,"%s",linked_topics[topic]);return 1;
}
static int linked_entry_text(int entry,char *out,int capacity){snprintf(out,capacity,"About %s.",linked_topics[entry]);return 1;}
/* the pointer to X, Y in the panel (the moves are relative and clamped to it) */
static void pointer_to(int x,int y){AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(x,y);}
/* The dated journal's links: the journal's topic names in the entries, drawn in the link colour (the window ink 236
 * here), under the pointer in the over colour (253), held down in the pressed colour; a click (press, then let go over
 * it) opens the topic's page; a press let go elsewhere opens nothing. A quest's entry has its links too. Fails on the
 * engine before v0.0.75-dev13: the dated entries and the quest entries drew every word in black, no link boxes. */
static void journal_links_test(void){
    extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
    extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);
    const int link=236,over=253,pressed=AW_UIColor(112,126,207),black=AW_UIColor(0,0,0);
    key_dest=key_game;
    assert(AW_JournalAdd(&aw_state,"quest",1) && AW_JournalAdd(&aw_state,"quest",10));
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    aw_journal_heard_count=linked_count;aw_journal_heard_at=linked_at;aw_journal_topic_name=linked_topic_name;
    aw_journal_entry_text=linked_entry_text;
    journal_command();assert(AW_WorldUIActive());draw();
    assert(strstr(drawn,"16 Last Seed (Day 1)") && strstr(drawn,"Welcome") && hint_is("Page 1/1  Q quests T topics J close"));
    /* the test's wrap cuts at 21 letters (marks counted; the pages' 128 pixels since READING-PAPER-BACKGROUNDS-75 v5,
     * 22 at 132 before): "\2Welcome\3 Hors. An \2e" / "arned event\3." / ...: the link "earned event" runs over the
     * line break and keeps its colour */
    assert(drawn_colour("Welcome")==link && drawn_colour(" Hors. An ")==black);
    assert(drawn_colour("e")==link && drawn_colour("arned event")==link && drawn_colour(".")==black);
    assert(drawn_colour("Another ")==black);
    /* the pointer over "Welcome" (x 22, y 30: the line under the heading, its baseline at 40): over colour from the next
     * frame */
    pointer_to(LEFT_TEXT_X+6,30);draw();
    assert(drawn_colour("Welcome")==over && drawn_colour("e")==link);
    /* the pointer over the second piece of "earned event": both pieces in the over colour */
    pointer_to(LEFT_TEXT_X+6,44);draw();
    assert(drawn_colour("arned event")==over && drawn_colour("e")==over && drawn_colour("Welcome")==link);
    /* held down: pressed; let go off it: nothing opens, the link at rest again */
    AW_WorldUIKey(K_MOUSE1,1);assert(drawn_colour("arned event")==pressed && drawn_colour("e")==pressed);
    pointer_to(300,150);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(strstr(drawn,"16 Last Seed (Day 1)") && drawn_colour("arned event")==link);
    /* pressed and let go over it: the topic's page, "Earned Event" (its name in the header red, ink 240 here) */
    pointer_to(LEFT_TEXT_X+6,44);draw();AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(strstr(drawn,"Caius: About Earned Event.") && !strstr(drawn,"16 Last Seed (Day 1)"));
    assert(drawn_colour("Earned Event")==240 && hint_is("Topic 1/1 Tab list Q journal J close"));
    /* Q: the dated journal; Tab: the quest list; Enter: the quest's newest entry, its topic name a link too */
    AW_WorldUIKey('q',1);draw();assert(strstr(drawn,"16 Last Seed (Day 1)"));
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_ENTER,1);draw();
    assert(strstr(drawn,"Another earned event.") && hint_is("2/2  Tab list Q journal J close"));
    assert(drawn_colour("earned event")==link && drawn_colour("Another ")==black);
    {int x=LEFT_TEXT_X+(int)strlen("Another ")*6+3,y;
     /* its text's first line under the quest's name (y 44 and the name's extra rows) */
     for(y=44;y<44+5*14;y+=14){pointer_to(x,y+2);draw();if(drawn_colour("earned event")==over)break;}
     assert(y<44+5*14);
     AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
     assert(strstr(drawn,"Caius: About Earned Event."));}
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;
    key_dest=key_game;
}
/* JOURNAL-LOOK-NOT-ORIGINAL-75 step 5: paging back and on. Page Up and Page Down turn a spread of the dated journal
 * (they did before: a session that sent Page Up without the emulator's key for it showed nothing turning), and Up and
 * Down do as well, as in OpenMW 0.53's journal (journalwindow.cpp notifyKeyPress: ArrowUp the previous pages, ArrowDown
 * the next); in a quest's entries Up and Down step an entry like Left and Right. Fails on the engine before
 * v0.0.75-dev13: Up and Down did nothing in the journal's pages. */
static void journal_paging_test(void){
    int pages=0,last;char expect[48];
    key_dest=key_game;
    assert(AW_JournalAdd(&aw_state,"quest",1) && AW_JournalAdd(&aw_state,"quest",10));
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    line_chars=3;journal_command();assert(AW_WorldUIActive());line_chars=0;   /* three pages or more (journal_index) */
    AW_WorldUIKey(K_HOME,1);draw();assert(sscanf(hint,"Page 1/%d",&pages)==1 && pages>=3);
    sprintf(expect,"Page 3/%d  Q quests T topics J close",pages);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(hint_is(expect));
    AW_WorldUIKey(K_UPARROW,1);draw();assert(!strncmp(hint,"Page 1/",7));
    AW_WorldUIKey(K_PGDN,1);draw();assert(hint_is(expect));
    AW_WorldUIKey(K_PGUP,1);draw();assert(!strncmp(hint,"Page 1/",7));
    AW_WorldUIKey(K_UPARROW,1);draw();assert(!strncmp(hint,"Page 1/",7));   /* the first spread: no further back */
    last=(pages-1)/2*2+1;
    AW_WorldUIKey(K_END,1);AW_WorldUIKey(K_DOWNARROW,1);draw();
    sprintf(expect,"Page %d/%d  Q quests T topics J close",last,pages);assert(hint_is(expect));   /* the last: no further */
    /* a quest's entries: Up the previous entry, Down the next, as Left and Right */
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_ENTER,1);draw();assert(hint_is("2/2  Tab list Q journal J close"));
    AW_WorldUIKey(K_UPARROW,1);draw();assert(hint_is("1/2  Tab list Q journal J close"));
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(hint_is("2/2  Tab list Q journal J close"));
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    key_dest=key_game;
}
/* JOURNAL-LOOK-NOT-ORIGINAL-75 step 3: the index as the original's (OpenMW 0.53 journalwindow.cpp setOptionsMode: the
 * options over the right page, the left page as it was; journalbooks.cpp createLatinJournalIndex: two columns, A to M
 * and N to Z; notifyCancel: from a letter's topics back to the letters, from the letters back to the book at its page).
 * The dated journal's left page stays on the left with its page number and its live links; the letters in two columns
 * on the right page, Topics and Quests under them and Cancel under those, centred; the letter the keys are on in the
 * header red (the window ink 240 here), the one under the pointer in the over blue (253), the others black; a letter's
 * topics take the same place. Fails on the engine before v0.0.75-dev13: the index filled both pages (A to M on the
 * left), the letters were gold with a band behind the focused one, and Back went to the newest spread. */
static void journal_index_test(void){
    extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
    extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);
    const int black=AW_UIColor(0,0,0),red=240,over=253,link=236;
    int j,w=0,h=0,col[2]={0,0},row[13],tx,ty,tw,qx,qy,qw,cx,cy,cw,ch,pages=0;char letter[8],expect[48];
    key_dest=key_game;
    assert(AW_JournalAdd(&aw_state,"quest",1) && AW_JournalAdd(&aw_state,"quest",10));
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    aw_journal_heard_count=linked_count;aw_journal_heard_at=linked_at;aw_journal_topic_name=linked_topic_name;
    aw_journal_entry_text=linked_entry_text;
    /* three letters a line (marks counted): the day's heading 7 lines, "\2We" "lco" "me\3" ... 12, the second entry 8:
     * three pages of 11 lines */
    line_chars=3;
    journal_command();assert(AW_WorldUIActive());
    line_chars=0;   /* the dated pages are laid out at opening; the other views as before */
    AW_WorldUIKey(K_HOME,1);draw();assert(sscanf(hint,"Page 1/%d",&pages)==1 && pages>=3);
    AW_WorldUIKey('t',1);draw();assert(hint_is("T/Tab journal  Q quests  J close"));
    /* the left page: the dated journal's first page, its day heading in red at the left page's margin, its number "1"
     * centred under it. READING-PAPER-BACKGROUNDS-75 v5 margins, the mockup's: the heading's baseline at 21 (its top at
     * 12 before), the number centred on x 85 with its baseline at 180 in the brown 92,53,30 (centred in 18..150 at
     * row 176 in black before) */
    assert(drawn_colour("16 ")==red && colour_x==LEFT_TEXT_X && colour_y==21-STUB_BASELINE);
    assert(drawn_colour("1")==AW_UIColor(92,53,30) && colour_x==85-3 && colour_w==6 && colour_y==180-STUB_BASELINE);
    /* the letters alone (JOURNAL-INDEX-LETTERS-OVERLAP-75: no "( A )"), in two columns on the right page, A to M and
     * N to Z, row by row, in OpenMW 0.53's columns on the bookmark moved 2 pixels right so the bookmark's paper has 7
     * on each side (READING-PAPER-BACKGROUNDS-75 D2; centred at x 205 and 267, 52 wide) at a 12-pixel
     * pitch from row 4, the last row's box ending at the buttons' row 160; A has the keys, in red. Whether the game's
     * font fits these boxes without overlap: tests/test_journal_index_font.py */
    draw();assert(index_shown());
    for(j=0;j<26;j++){
        sprintf(letter,"( %c )",'A'+j);assert(drawn_colour(letter)<0);
        sprintf(letter,"%c",'A'+j);
        assert(drawn_colour(letter)==(j?black:red));
        if(!j){w=colour_w;h=colour_h;}
        if(j%13==0)col[j/13]=colour_x;
        if(j<13)row[j]=colour_y;
        assert(colour_x==col[j/13] && colour_y==row[j%13] && colour_w==w && colour_h==h);
        assert(colour_x>=166 && colour_x+colour_w<=302 && colour_y>=4);
        if(j%13)assert(row[j%13]==row[j%13-1]+h);
    }
    /* READING-PAPER-BACKGROUNDS-75 D2b: each letter's box 24 wide, centred where the 52-wide column centred it (x 205
     * and 267) */
    assert(col[0]==193 && col[1]==255 && w==24 && h==12 && row[0]==4 && row[12]+h==160);
    /* the buttons in the four layouts (aw_journal_buttons, D2b), every box on the right page and above the keys' line,
     * none meeting a letter's box: v3 (the default before v5, set in main) Topics over Quests at the top between the columns and Cancel on
     * the bookmark's tip under them, all three on one centre line */
    assert(drawn_colour("Topics")>=0);tx=colour_x;ty=colour_y;tw=colour_w;
    assert(drawn_colour("Quests")>=0);qx=colour_x;qy=colour_y;qw=colour_w;
    assert(drawn_colour("Cancel")>=0);cx=colour_x;cy=colour_y;cw=colour_w;ch=colour_h;
    assert(tx==218 && ty==9 && qx==218 && qy==24 && cx==218 && cy==149 && tw==36 && qw==36 && cw==36);
    for(j=1;j<=4;j++){
        int b[3][4],k,m;static const char *const words[3]={"Topics","Quests","Cancel"};
        Cvar_SetValue("aw_journal_buttons",j);draw();
        for(k=0;k<3;k++){
            assert(drawn_colour(words[k])>=0);b[k][0]=colour_x;b[k][1]=colour_y;b[k][2]=colour_w;b[k][3]=colour_h;
            assert(b[k][0]>=166 && b[k][0]+b[k][2]<=308 && b[k][1]>=5 && b[k][1]+b[k][3]<=188);
            for(m=0;m<26;m++){   /* no letter's box met: one free column or row between */
                int lx=col[m/13],ly=row[m%13];
                assert(b[k][0]+b[k][2]<lx || lx+w<b[k][0] || b[k][1]+b[k][3]<ly || ly+h<b[k][1]);
            }
        }
        if(j==1)assert(b[0][1]==b[1][1] && b[0][1]>=row[12]+h && b[0][0]<b[2][0] && b[2][0]<b[1][0]);   /* v1: level */
        else assert(b[0][0]==b[1][0] && b[1][0]==b[2][0] && b[0][1]+b[0][3]<=b[1][1] && b[1][1]+b[1][3]<=b[2][1]);
        if(j>=3)assert(b[1][1]+b[1][3]<=row[3] && b[2][1]==cy);   /* v3, v4: Topics and Quests in the A to C rows */
    }
    Cvar_SetValue("aw_journal_buttons",3);draw();
    /* under the pointer: over blue; the keys' letter stays red */
    pointer_to(col[0]+5,row[2]+3);draw();assert(drawn_colour("C")==over && drawn_colour("A")==red);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(drawn_colour("B")==red && drawn_colour("A")==black);
    /* a click on ( E ): its topics on the right page, the one with the keys in red; the left page unchanged */
    pointer_to(col[0]+5,row[4]+3);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(drawn_colour("Topics: E")==black && colour_x>=166 && colour_y==40 && !index_shown());   /* v3: under Quests */
    assert(drawn_colour("Earned Event")==red && colour_x>=166 && colour_x+colour_w<=302);
    assert(drawn_colour("16 ")==red && colour_x==LEFT_TEXT_X && hint_is("Tab letters  T journal  J close"));
    assert(drawn_colour("Cancel")>=0 && colour_x==cx && colour_y==cy);
    /* Cancel: back to the letters; Cancel again: the dated journal at the spread it was left at (its first) */
    pointer_to(cx+5,cy+3);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();assert(index_shown());
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    sprintf(expect,"Page 1/%d  Q quests T topics J close",pages);assert(hint_is(expect));
    /* Quests: the quests */
    AW_WorldUIKey('t',1);pointer_to(qx+5,qy+3);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(strstr(drawn,"By subject") && hint_is("Q/Tab journal  T topics  J close"));
    assert(drawn_colour("By subject")>=0 && colour_x==RIGHT_TEXT_X && drawn_colour("Quests")>=0 && colour_x==LEFT_TEXT_X);
    /* the last spread: the index's left page is its left page, numbered; T returns to it */
    AW_WorldUIKey('q',1);AW_WorldUIKey(K_END,1);AW_WorldUIKey('t',1);draw();
    sprintf(letter,"%d",(pages-1)/2*2+1);
    assert(drawn_colour(letter)==AW_UIColor(92,53,30) && colour_x==85-3*(int)strlen(letter) && colour_y==180-STUB_BASELINE);
    AW_WorldUIKey('t',1);draw();
    sprintf(expect,"Page %d/%d  Q quests T topics J close",(pages-1)/2*2+1,pages);assert(hint_is(expect));
    /* a link on the index's left page opens its topic, as in the dated journal */
    AW_WorldUIKey(K_HOME,1);AW_WorldUIKey('t',1);draw();
    assert(drawn_colour("We")==link && colour_x==LEFT_TEXT_X);
    pointer_to(LEFT_TEXT_X+1,colour_y+3);draw();assert(drawn_colour("We")==over && drawn_colour("lco")==over);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(!strncmp(hint,"Topic ",6) && strstr(hint," Tab list Q journal J close") && !index_shown());
    /* Following the link changed only the view. Q returns to this spread with the full count. */
    AW_WorldUIKey('q',1);draw();
    sprintf(expect,"Page 1/%d  Q quests T topics J close",pages);assert(hint_is(expect));
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    line_chars=0;
    aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;
    key_dest=key_game;
}
/* READING-PAPER-BACKGROUNDS-75 v5: a topic under every letter, five under A (for the grid's boxes and a letter's rows) */
static char many_names[30][16];static int many_n;
static void many_make(void){
    int k;many_n=0;
    for(k=0;k<26;k++)snprintf(many_names[many_n++],sizeof(many_names[0]),"%c topic",'A'+k);
    for(k=0;k<4;k++)snprintf(many_names[many_n++],sizeof(many_names[0]),"A%c more",'a'+k);
}
static int many_count(void){return many_n;}
static int many_at(int i,int *entry,int *topic,const char **speaker){*entry=i;*topic=i;*speaker="Caius";return 1;}
static int many_topic_name(int topic,char *out,int capacity){
    if(topic<0 || topic>=many_n)return 0;
    snprintf(out,capacity,"%s",many_names[topic]);return 1;
}
static int many_entry_text(int entry,char *out,int capacity){snprintf(out,capacity,"About %s.",many_names[entry]);return 1;}
/* the letter whose v5 cell holds X, Y (rows of 7, 6, 7 and 6 centred on x 235, 18 x 24 cells, row centres 51 + 24 r),
 * -1 none: the mockup's numbers, worked out here apart from aw_worldui.c */
static int v5_cell(int x,int y){
    static const int first[4]={0,7,13,20},count[4]={7,6,7,6};
    int r,i,left;
    if(y<51-12 || y>=123+12)return -1;
    r=(y-39)/24;left=235-count[r]*9;
    if(x<left || x>=left+count[r]*18)return -1;
    i=(x-left)/18;
    return first[r]+i;
}
/* READING-PAPER-BACKGROUNDS-75 v5 (aw_journal_buttons 5, the default): the index as the maintainer's mockup draws it.
 * The left page as in every layout (the heading on the 22 margin, baseline 21; the page number centred on 85, baseline
 * 180, brown). On the right page: Topics and Quests centred on x 204 and 266 (baseline 24), Topics in the tab red with
 * its underline 6 under the baseline, its word's width; two rules (rows 36 and 138: 47 pixels of rule ink each side of
 * the centre 235 from 8 out, an end pixel at 56, dots at 4 and 6, a 5-row diamond with a light heart); the letters in
 * rows of 7, 6, 7 and 6 (centres 18 apart on x 235, rows 51, 75, 99, 123, baselines 5 under), in ink when a topic is
 * under them, faded and not clickable otherwise, the one under the pointer in the hover red; each letter's box its whole
 * 18 x 24 cell: every pixel of the grid's band is in one cell's box at most, the cells touch, and neither the tabs' nor
 * Cancel's box meets one; Cancel centred on 235 (baseline 159). A letter's page: the letter in red (baseline 57), its
 * topics centred under it 17 apart from 73, four in view, moved by the arrows, the wheel and the page keys; a row's box
 * 118 wide from x 176; Back in Cancel's place. The arrows step no letter (no focus). Fails on the engine before
 * v0.0.75-dev13 (no v5: the letters in two columns of 12-pixel rows, JOURNAL-INDEX-LETTERS-OVERLAP-75). */
static void journal_index_v5_test(void){
    extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
    extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);
    const int ink=AW_UIColor(49,27,14),faded=AW_UIColor(164,139,98),hot=AW_UIColor(170,32,18),
        tab_red=AW_UIColor(145,31,21),brown=AW_UIColor(92,53,30),rule=AW_UIColor(146,99,54),
        sep=AW_UIColor(135,87,50),gleam=AW_UIColor(234,211,153);
    static const int first[4]={0,7,13,20},count[4]={7,6,7,6};
    int k,r,i,x,y,hits,which,shown,missing=-1,was;
    key_dest=key_game;
    Cvar_SetValue("aw_journal_buttons",5);
    assert(AW_JournalAdd(&aw_state,"quest",1) && AW_JournalAdd(&aw_state,"quest",10));
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    aw_journal_heard_count=linked_count;aw_journal_heard_at=linked_at;aw_journal_topic_name=linked_topic_name;
    aw_journal_entry_text=linked_entry_text;
    journal_command();assert(AW_WorldUIActive());
    AW_WorldUIKey('t',1);pointer_to(10,190);draw();assert(hint_is("A-Z Arrows Enter  Q quests  Esc back"));
    /* the left page */
    assert(drawn_colour("16 Last Seed (Day 1)")==240 && colour_x==LEFT_TEXT_X && colour_y==21-STUB_BASELINE);
    assert(drawn_colour("1")==brown && colour_x==85-3 && colour_y==180-STUB_BASELINE);
    /* the tabs and Cancel (drawn at 12 by AW_UIText: the stubs' letters are 6 wide) */
    assert(drawn_colour("Topics")==tab_red && colour_x==204-18 && colour_y==24-STUB_BASELINE);
    assert(drawn_colour("Quests")==brown && colour_x==266-18 && colour_y==24-STUB_BASELINE);
    assert(drawn_colour("Cancel")==brown && colour_x==235-18 && colour_y==159-STUB_BASELINE);
    fill_watch=tab_red;draw();
    assert(fill_pixels==36 && fill_row[30]==36 && fill_left==186 && fill_right==221);   /* the underline: row 24 + 6 */
    fill_watch=rule;draw();
    assert(fill_pixels==4*47 && fill_row[36]==94 && fill_row[138]==94 && fill_left==181 && fill_right==289);
    fill_watch=sep;draw();   /* the end pixels and the diamonds */
    assert(fill_pixels==2*(2+1+3+5+3+1) && fill_row[36]==2+5 && fill_row[35]==3 && fill_row[34]==1 && fill_row[38]==1 &&
           fill_row[138]==2+5 && fill_left==235-56 && fill_right==235+56);
    fill_watch=brown;draw();assert(fill_pixels==8 && fill_row[36]==4 && fill_row[138]==4 && fill_left==229 && fill_right==241);
    fill_watch=gleam;draw();assert(fill_pixels==2 && fill_row[36]==1 && fill_row[138]==1 && fill_left==235 && fill_right==235);
    fill_watch=-1;
    /* the letters: each at its cell's centre (its baseline 5 under), E and W (the topics) in ink, the others faded */
    draw();
    for(r=0;r<4;r++)for(i=0;i<count[r];i++){
        k=first[r]+i;x=235+(2*i-(count[r]-1))*9;y=51+24*r;
        assert(letter_x[k]==x-3 && letter_y[k]==y+5-STUB_BASELINE);
        assert(letter_colour[k]==(k=='E'-'A' || k=='W'-'A'?ink:faded));
    }
    assert(letter_x[0]+3==181 && letter_x[6]+3==289 && letter_x[7]+3==190 && letter_x[12]+3==280 && letter_x[25]+3==280);
    /* a faded letter refuses the pointer, the click and its typed letter (the keys: journal_index_v5_keys_test) */
    pointer_to(181,51);draw();assert(letter_colour[0]==faded);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();assert(letter_colour[0]==faded && letter_colour[4]==ink);
    AW_WorldUIKey('a',1);AW_WorldUIKey('x',1);draw();
    for(k=0;k<26;k++)assert(letter_colour[k]==(k=='E'-'A' || k=='W'-'A'?ink:faded));
    /* E: under the pointer the hover red; clicked, its page: E in red, its topic centred under it, Back */
    pointer_to(253-9,51-12);draw();assert(letter_colour[4]==hot);
    pointer_to(253+8,51+11);draw();assert(letter_colour[4]==hot);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);pointer_to(10,190);draw();
    assert(letter_colour[4]==tab_red && letter_x[4]==235-3 && letter_y[4]==57-STUB_BASELINE && letter_colour[0]<0);
    assert(hint_is("Arrows Enter A-Z  Esc letters  J close"));
    assert(drawn_colour("Earned Event")==ink && colour_x==235-36 && colour_y==73+4-STUB_BASELINE);
    assert(word_colour[3]==brown && word_colour[2]<0 && drawn_colour("Back")==brown && colour_x==235-12);
    pointer_to(176,65);draw();assert(drawn_colour("Earned Event")==hot);
    pointer_to(293,79);draw();assert(drawn_colour("Earned Event")==hot);
    pointer_to(175,65);draw();assert(drawn_colour("Earned Event")==ink);
    pointer_to(176,80);draw();assert(drawn_colour("Earned Event")==ink);
    /* Back: the letters; clicked again, the topic's page */
    pointer_to(235,150);draw();assert(word_colour[3]==hot);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();assert(letter_colour[0]==faded && word_colour[2]>=0);
    pointer_to(253,51);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);
    pointer_to(235,70);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();
    assert(strstr(drawn,"Caius: About Earned Event."));
    /* Quests: the quests */
    AW_WorldUIKey('q',1);AW_WorldUIKey('t',1);draw();assert(letter_colour[4]==ink);
    pointer_to(266,20);draw();assert(word_colour[1]==hot && word_colour[0]==tab_red);
    AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);draw();assert(strstr(drawn,"By subject"));
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    /* a topic under every letter: every pixel of the band from the tabs to Cancel in one box at most, each letter's
     * box its whole cell, and no letter's box meeting the tabs' or Cancel's */
    many_make();
    aw_journal_heard_count=many_count;aw_journal_heard_at=many_at;aw_journal_topic_name=many_topic_name;
    aw_journal_entry_text=many_entry_text;
    key_dest=key_game;journal_command();assert(AW_WorldUIActive());AW_WorldUIKey('t',1);
    for(y=8;y<=166;y++)for(x=168;x<=302;x++){
        int tabs;
        pointer_to(x,y);draw();
        for(hits=0,which=-1,k=0;k<26;k++){assert(letter_colour[k]==ink || letter_colour[k]==hot);if(letter_colour[k]==hot){hits++;which=k;}}
        k=v5_cell(x,y);
        assert(k<0?!hits:hits==1 && which==k);
        tabs=(word_colour[0]==hot)+(word_colour[1]==hot)+(word_colour[2]==hot);
        assert(tabs+hits<=1);
        assert((word_colour[0]==hot)==(x>=176 && x<232 && y>=9 && y<32));
        assert((word_colour[1]==hot)==(x>=238 && x<294 && y>=9 && y<32));
        assert((word_colour[2]==hot)==(x>=204 && x<266 && y>=145 && y<165));
    }
    /* A: five topics, four in view; the wheel shows the fifth, no further; Page Up the first four again (the arrows
     * move the keys' highlight: journal_index_v5_keys_test) */
    pointer_to(181,51);AW_WorldUIKey(K_MOUSE1,1);AW_WorldUIKey(K_MOUSE1,0);pointer_to(10,190);draw();
    for(shown=k=0;k<5;k++)if(strstr(drawn,many_names[k?25+k:0]))shown++;else missing=k;
    assert(shown==4 && missing>=0);
    was=missing;
    AW_WorldUIKey(K_MWHEELDOWN,1);draw();
    for(shown=k=0,missing=-1;k<5;k++)if(strstr(drawn,many_names[k?25+k:0]))shown++;else missing=k;
    assert(shown==4 && missing!=was);
    AW_WorldUIKey(K_MWHEELDOWN,1);AW_WorldUIKey(K_MWHEELDOWN,1);draw();
    for(shown=k=0,i=-1;k<5;k++)if(strstr(drawn,many_names[k?25+k:0]))shown++;else i=k;
    assert(shown==4 && i==missing);
    AW_WorldUIKey(K_PGUP,1);draw();
    for(shown=k=0,i=-1;k<5;k++)if(strstr(drawn,many_names[k?25+k:0]))shown++;else i=k;
    assert(shown==4 && i==was);
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;
    Cvar_SetValue("aw_journal_buttons",3);key_dest=key_game;
}
/* the one of A's five topics (many_names) drawn in COLOUR, -1 none or more than one; *MISSING the one not drawn */
static int many_row_in(int colour,int *missing){
    int k,c,which=-1,n=0;
    *missing=-1;
    for(k=0;k<5;k++){
        c=drawn_colour(many_names[k?25+k:0]);
        if(c<0)*missing=k;
        else if(c==colour){which=k;n++;}
    }
    return n==1?which:-1;
}
/* JOURNAL-INDEX-LETTERS-OVERLAP-75 (v5 keys): v5's index takes the keys of the maintainer's mockup: the arrows move a
 * highlight (the hover red) from box to box (its step: the nearest that way within its cone), Enter or Space acts on
 * it as a click, a typed letter with topics opens its page (from a letter's page too), Escape backs out one step; the
 * pointer moving takes the highlight back; T, Tab and Q as before; past the four rows in view the arrows move the rows;
 * v3's Escape still closes. On the engine of the first v5 (8188054d2) the arrows, Enter and the typed letters did
 * nothing on v5's index and Escape closed the journal from it. */
static void journal_index_v5_keys_test(void){
    extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
    extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);
    static const char *const grid="A-Z Arrows Enter  Q quests  Esc back",*const page="Arrows Enter A-Z  Esc letters  J close";
    const int ink=AW_UIColor(49,27,14),hot=AW_UIColor(170,32,18),tab_red=AW_UIColor(145,31,21),brown=AW_UIColor(92,53,30);
    int k,row,missing,was;
    key_dest=key_game;
    Cvar_SetValue("aw_journal_buttons",5);
    assert(AW_JournalAdd(&aw_state,"quest",1) && AW_JournalAdd(&aw_state,"quest",10));
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    aw_journal_heard_count=linked_count;aw_journal_heard_at=linked_at;aw_journal_topic_name=linked_topic_name;
    aw_journal_entry_text=linked_entry_text;
    journal_command();assert(AW_WorldUIActive());
    AW_WorldUIKey('t',1);pointer_to(10,190);draw();
    assert(hint_is(grid) && letter_colour[4]==ink && letter_colour[22]==ink);   /* E and W have topics; none highlighted */
    /* the first arrow: the first letter with topics; nothing lies right of E (F and G have no topics) */
    AW_WorldUIKey(K_RIGHTARROW,1);draw();assert(letter_colour[4]==hot && letter_colour[22]==ink);
    AW_WorldUIKey(K_RIGHTARROW,1);draw();assert(letter_colour[4]==hot);
    /* down: W, then Cancel; up: W, E, then Quests (Topics lies outside the cone above E); left: Topics */
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(letter_colour[22]==hot && letter_colour[4]==ink);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(word_colour[2]==hot && letter_colour[22]==ink);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(letter_colour[22]==hot && word_colour[2]==brown);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(letter_colour[4]==hot && letter_colour[22]==ink);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(word_colour[1]==hot && letter_colour[4]==ink);
    AW_WorldUIKey(K_LEFTARROW,1);draw();assert(word_colour[0]==hot && word_colour[1]==brown);
    /* Enter on Topics: the letters stay, nothing highlighted; the pointer moving takes the highlight back */
    AW_WorldUIKey(K_ENTER,1);draw();assert(hint_is(grid) && word_colour[0]==tab_red && letter_colour[4]==ink);
    AW_WorldUIKey(K_RIGHTARROW,1);draw();assert(letter_colour[4]==hot);
    pointer_to(11,190);draw();assert(letter_colour[4]==ink);
    /* Enter on a letter: its page, its row highlighted by Down, then Back, then the row again; Enter opens its topic */
    AW_WorldUIKey(K_RIGHTARROW,1);AW_WorldUIKey(K_ENTER,1);draw();assert(hint_is(page) && letter_colour[4]==tab_red);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(drawn_colour("Earned Event")==hot && word_colour[3]==brown);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(drawn_colour("Earned Event")==ink && word_colour[3]==hot);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(drawn_colour("Earned Event")==hot && word_colour[3]==brown);
    AW_WorldUIKey(K_SPACE,1);draw();
    assert(strstr(drawn,"Caius: About Earned Event.") && hint_is("Topic 1/1 Tab list Q journal J close"));
    /* Escape: the topic's page to E's page (its row highlighted), the letters, the dated journal, then closed */
    AW_WorldUIKey(K_ESCAPE,1);draw();assert(hint_is(page) && drawn_colour("Earned Event")==hot && AW_WorldUIActive());
    AW_WorldUIKey(K_ESCAPE,1);draw();assert(hint_is(grid) && letter_colour[4]==ink && AW_WorldUIActive());
    AW_WorldUIKey(K_ESCAPE,1);draw();assert(strstr(hint,"Q quests T topics J close") && AW_WorldUIActive());
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());
    /* typed letters: none without topics; W's page, then E's from it (either case); T, Tab and Q as before */
    key_dest=key_game;journal_command();assert(AW_WorldUIActive());AW_WorldUIKey('t',1);pointer_to(10,190);
    AW_WorldUIKey('x',1);draw();assert(hint_is(grid));
    AW_WorldUIKey('w',1);draw();assert(hint_is(page) && letter_colour[22]==tab_red);
    AW_WorldUIKey('E',1);draw();assert(hint_is(page) && letter_colour[4]==tab_red && letter_colour[22]<0);
    AW_WorldUIKey(K_TAB,1);draw();assert(hint_is(grid));
    AW_WorldUIKey('q',1);draw();assert(hint_is("Q/Tab journal  T topics  J close"));
    /* a quest's entry: Escape to the quests, then the dated journal; T on the letters: the dated journal */
    AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(hint,"Tab list Q journal J close"));
    AW_WorldUIKey(K_ESCAPE,1);draw();assert(hint_is("Q/Tab journal  T topics  J close"));
    AW_WorldUIKey(K_ESCAPE,1);draw();assert(strstr(hint,"Q quests T topics J close") && AW_WorldUIActive());
    AW_WorldUIKey('t',1);draw();assert(hint_is(grid));AW_WorldUIKey('t',1);draw();assert(strstr(hint,"Q quests T topics"));
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    /* A's five topics, four in view: Down to the fourth row in view keeps them; Down once more moves them by one, the
     * fifth highlighted; then Back; Up the fifth again; Up to the first in view, then once more moves them back */
    many_make();
    aw_journal_heard_count=many_count;aw_journal_heard_at=many_at;aw_journal_topic_name=many_topic_name;
    aw_journal_entry_text=many_entry_text;
    key_dest=key_game;journal_command();assert(AW_WorldUIActive());AW_WorldUIKey('t',1);pointer_to(10,190);
    AW_WorldUIKey('a',1);draw();assert(hint_is(page) && many_row_in(hot,&missing)<0 && missing>=0);
    was=missing;
    for(k=0;k<4;k++)AW_WorldUIKey(K_DOWNARROW,1);
    draw();row=many_row_in(hot,&missing);assert(row>=0 && row!=was && missing==was);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(many_row_in(hot,&missing)==was && missing>=0 && missing!=was);
    AW_WorldUIKey(K_DOWNARROW,1);draw();assert(many_row_in(hot,&missing)<0 && word_colour[3]==hot);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(many_row_in(hot,&missing)==was && word_colour[3]==brown);
    for(k=0;k<3;k++)AW_WorldUIKey(K_UPARROW,1);
    draw();row=many_row_in(hot,&missing);assert(row>=0 && missing!=was);
    AW_WorldUIKey(K_UPARROW,1);draw();assert(many_row_in(hot,&missing)>=0 && missing==was);
    AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(hint,"Tab list Q journal J close"));
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    /* v3 (the layout before): Escape on its index closes the journal, as before */
    Cvar_SetValue("aw_journal_buttons",3);
    key_dest=key_game;journal_command();assert(AW_WorldUIActive());AW_WorldUIKey('t',1);
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());
    aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;
    key_dest=key_game;
}
/* JOURNAL-INDEX-LETTERS-OVERLAP-75: the letter index's centred texts as the journal draws them (x y w h text a line,
 * to OUT), for tests/test_journal_index_font.py to draw again through the real renderer with the game's font */
static void journal_index_centred(const char *out,const char *layout){
    key_dest=key_game;
    if(layout)Cvar_SetValue("aw_journal_buttons",atoi(layout));   /* D2b: the buttons' layout, 1 to 4 */
    assert(AW_JournalAdd(&aw_state,"quest",1));
    journal_command();assert(AW_WorldUIActive());
    AW_WorldUIKey('t',1);
    centred_log=fopen(out,"w");assert(centred_log);
    draw();   /* no check of its own: the old "( A )" layout is logged as drawn, for the test to judge */
    assert(!fclose(centred_log));centred_log=NULL;
    AW_WorldUIKey('j',1);assert(!AW_WorldUIActive());
    key_dest=key_game;
}
/* ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box over a panel (the alchemy window's how many): it opens only over
 * an open panel, with a callback, for two or more; drawn over the panel with its question, "How many? 1 to N", the
 * number and "of N"; it holds the panel's keys (the arrows, the digits, the first replacing the 1, held at the most),
 * the slider follows the held button, Esc is its Cancel (the panel stays), Enter and OK call the callback with the
 * count after it closed; closing the panel closes it. On the engine before v0.0.74-dev8 there is no such box. */
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76: a panel at the title (the script browser typed in the title's console): refused in
 * play and over another window; with no game it opens on the world windows' keys; Esc gives the keys back to the
 * console, or to the title menu; it closes when a game starts; the next panel in play keeps the in-play rule */
static int title_closes;
static void title_closed(void){title_closes++;}
static void title_panel_test(void){
    char was[sizeof sv.name];int active=sv.active;
    memcpy(was,sv.name,sizeof was);
    key_dest=key_game;
    assert(!AW_WorldUIOpenTitlePanel(menu_panel_draw,menu_panel_key,title_closed,key_console));   /* a game in play */
    sv.active=0;key_dest=key_console;
    assert(AW_WorldUIOpenTitlePanel(menu_panel_draw,menu_panel_key,title_closed,key_console) && AW_WorldUIActive());
    assert(key_dest==key_menu && AW_WorldUIDraw() && AW_WorldUIActive());
    assert(!AW_WorldUIOpenTitlePanel(menu_panel_draw,menu_panel_key,title_closed,key_console));    /* one at a time */
    AW_WorldUIKey(K_ESCAPE,1);
    assert(!AW_WorldUIActive() && title_closes==1 && key_dest==key_console);
    key_dest=key_menu;
    assert(AW_WorldUIOpenTitlePanel(menu_panel_draw,menu_panel_key,title_closed,key_menu));
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive() && title_closes==2 && key_dest==key_menu);
    key_dest=key_console;
    assert(AW_WorldUIOpenTitlePanel(menu_panel_draw,menu_panel_key,title_closed,key_console));
    sv.active=1;assert(!AW_WorldUIDraw() && !AW_WorldUIActive() && title_closes==3);              /* a game starts */
    /* the next panel in play is an ordinary one again: a scene change closes it, its keys go back to the game */
    key_dest=key_game;assert(AW_WorldUIOpenPanel(menu_panel_draw,menu_panel_key,NULL));
    strcpy(sv.name,"elsewhere");assert(!AW_WorldUIDraw() && !AW_WorldUIActive() && key_dest==key_game);
    memcpy(sv.name,was,sizeof was);sv.active=active;key_dest=key_game;
}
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
/* BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the count box as the original's count dialog lays it out (OpenMW 0.53
 * files/data/mygui/openmw_count_window.layout: the question centred on top, the thing's name under it, then the number,
 * the slider and the buttons): the game's question (the Barter window's sQuanityMenuMessage02 or 01) centred on the
 * box's first line, the thing's name on the second in place of "How many? 1 to N", the number and "of N" as before;
 * none without a question, a panel or a choice; the plain box after it keeps its own lines. On the engine before it
 * there is no such box (does not build), and the Barter window's box showed the name alone. */
static void count_box_ask_test(void){
    const char *ask="Buy how many?";int w=(int)strlen(ask)*4;   /* the 3 x 5 glyphs' advance */
    key_dest=key_game;story_restricted=0;story_menus=0;
    assert(!AW_WorldUICountBoxAsk(ask,"Iron Dagger",3,count_ok) && !AW_WorldUICountBoxOpen());   /* no panel */
    assert(AW_WorldUIOpenPanel(menu_panel_draw,count_panel_key,NULL) && AW_WorldUIActive());
    assert(!AW_WorldUICountBoxAsk("","Iron Dagger",3,count_ok) && !AW_WorldUICountBoxOpen());   /* no question */
    assert(!AW_WorldUICountBoxAsk(NULL,"Iron Dagger",3,count_ok) && !AW_WorldUICountBoxOpen());
    assert(!AW_WorldUICountBoxAsk(ask,"Iron Dagger",1,count_ok) && !AW_WorldUICountBoxOpen());  /* one: nothing to ask */
    assert(AW_WorldUICountBoxAsk(ask,"Iron Dagger",3,count_ok) && AW_WorldUICountBoxOpen());
    strcpy(small_want,ask);small_x=small_y=-1;draw();
    assert(strstr(drawn,ask) && strstr(drawn,"Iron Dagger") && strstr(drawn,"1_") && strstr(drawn,"of 3"));
    assert(!strstr(drawn,"How many? 1 to 3"));
    /* the box is 140, 62, 168 x 82 (aw_worldui.c INV_CONFIRM_*): the question centred on its first line (y + 6) */
    assert(small_x==140+(168-w)/2 && small_y==62+6+(8-5)/2);
    strcpy(small_want,"Iron Dagger");small_x=small_y=-1;draw();
    assert(small_x==140+6 && small_y==62+16+(8-5)/2);   /* the name on the second line, from the box's text column */
    counted=-1;counted_calls=0;panel_keys=0;
    AW_WorldUIKey('2',1);AW_WorldUIKey(K_ENTER,1);   /* it answers as the plain box */
    assert(!AW_WorldUICountBoxOpen() && counted==2 && counted_calls==1 && panel_keys==0 && AW_WorldUIActive());
    /* the plain box after it: its own question and "How many? 1 to N", nothing of the last question left */
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok));
    small_want[0]=0;draw();
    assert(strstr(drawn,"Create Tonic?") && strstr(drawn,"How many? 1 to 3") && !strstr(drawn,ask));
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUICountBoxOpen() && AW_WorldUIActive());
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());key_dest=key_game;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the same box over the loot window, which is no window of this file (the original's
 * count dialog over the container window: OpenMW 0.51 mwgui/container.cpp onItemSelected and countdialog.cpp
 * openCountDialog). It opens only while no window of this file is up, for two or more, with a callback and a name; the
 * game's word (sTake) centred on top, the thing's name under it; the count starts at the whole stack; it takes the keys
 * the strip hands it (the arrows, Home, End, a typed number replacing the first), Esc is its Cancel, Enter and OK call
 * the callback with the count after it closed, Cancel calls nothing; the slider follows the pointer while the button is
 * held after a press on its rail; the strip's close closes it; a window's own box after it is not over the strip. On the
 * engine before v0.0.76 there is no such box (does not build). */
static void count_box_over_test(void){
    key_dest=key_game;story_restricted=0;story_menus=0;counted=-1;counted_calls=0;
    assert(!AW_WorldUICountBoxOver("Take","Quill Pen",1,count_ok) && !AW_WorldUICountBoxOverDraw());   /* one: no ask */
    assert(!AW_WorldUICountBoxOver("Take","Quill Pen",3,NULL) && !AW_WorldUICountBoxOver("Take",NULL,3,count_ok));
    assert(!AW_WorldUICountBoxOverKey(K_ENTER,0,0) && !AW_WorldUICountBoxOverCount());   /* none: the strip's keys */
    /* a window of this file up: none over the strip */
    assert(AW_WorldUIOpenPanel(menu_panel_draw,count_panel_key,NULL) && AW_WorldUIActive());
    assert(!AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok) && !AW_WorldUICountBoxOpen());
    AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());key_dest=key_game;
    /* open: at the whole stack, the word over the name, the number and "of N" */
    assert(AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok) && AW_WorldUICountBoxOverCount()==3);
    drawn[0]=0;assert(AW_WorldUICountBoxOverDraw());
    assert(strstr(drawn,"Take") && strstr(drawn,"Quill Pen") && strstr(drawn,"3_") && strstr(drawn,"of 3"));
    assert(!strstr(drawn,"How many?"));
    /* its keys */
    assert(AW_WorldUICountBoxOverKey(K_LEFTARROW,0,0) && AW_WorldUICountBoxOverCount()==2);
    assert(AW_WorldUICountBoxOverKey(K_HOME,0,0) && AW_WorldUICountBoxOverCount()==1);
    assert(AW_WorldUICountBoxOverKey(K_END,0,0) && AW_WorldUICountBoxOverCount()==3);
    assert(AW_WorldUICountBoxOverKey('t',0,0) && AW_WorldUICountBoxOverCount()==3);   /* the strip's Take All: held */
    /* Esc: Cancel, nothing called, the strip's keys again */
    assert(AW_WorldUICountBoxOverKey(K_ESCAPE,0,0) && !AW_WorldUICountBoxOverDraw() && counted_calls==0);
    assert(!AW_WorldUICountBoxOverKey('e',0,0));
    /* a typed number replaces the whole stack's; Enter: OK with it */
    assert(AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok));
    assert(AW_WorldUICountBoxOverKey('2',0,0) && AW_WorldUICountBoxOverCount()==2);
    assert(AW_WorldUICountBoxOverKey(K_ENTER,0,0) && counted==2 && counted_calls==1 && !AW_WorldUICountBoxOverCount());
    /* the mouse: pressed on the rail's left end (1), dragged right with the button held (3), released (stays), moved
     * held without a new press (stays); OK clicked (the box is 140, 62, 168 x 82: OK at 160, 124) */
    assert(AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok));
    assert(AW_WorldUICountBoxOverKey(K_MOUSE1,150,102) && AW_WorldUICountBoxOverCount()==1);
    AW_WorldUICountBoxOverPointer(300,102,1);assert(AW_WorldUICountBoxOverCount()==3);
    AW_WorldUICountBoxOverPointer(150,102,0);assert(AW_WorldUICountBoxOverCount()==3);
    AW_WorldUICountBoxOverPointer(150,102,1);assert(AW_WorldUICountBoxOverCount()==3);
    assert(AW_WorldUICountBoxOverKey(K_MOUSE1,170,128) && counted==3 && counted_calls==2 && !AW_WorldUICountBoxOverDraw());
    /* Cancel clicked (at 236, 124): nothing */
    assert(AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok));
    assert(AW_WorldUICountBoxOverKey(K_MOUSE1,240,128) && counted_calls==2 && !AW_WorldUICountBoxOverDraw());
    /* the strip closing closes it; a panel's own box after it is the panel's, not over the strip */
    assert(AW_WorldUICountBoxOver("Take","Quill Pen",3,count_ok));
    AW_WorldUICountBoxOverClose();assert(!AW_WorldUICountBoxOverDraw() && !AW_WorldUICountBoxOpen() && counted_calls==2);
    assert(AW_WorldUIOpenPanel(menu_panel_draw,count_panel_key,NULL));
    assert(AW_WorldUICountBox("Create Tonic?",3,count_ok) && AW_WorldUICountBoxOpen() && !AW_WorldUICountBoxOverCount());
    AW_WorldUICountBoxOverClose();assert(AW_WorldUICountBoxOpen());   /* the strip's close leaves the panel's box */
    AW_WorldUIKey(K_ESCAPE,1);AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());key_dest=key_game;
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
    /* READING-PAPER-BACKGROUNDS-75 D2b: aw_journal_buttons, registered after it, saved; 5 by default since v5 (3 before);
     * the journal tests below are v3's, the layout before it, kept as it was; journal_index_v5_test checks v5 */
    assert(map_var_count==15 && !strcmp(map_vars[10]->name,"aw_journal_buttons") && !strcmp(map_vars[10]->string,"5") &&
           map_vars[10]->archive);
    /* MAP-LOCAL-PICTURE: aw_map_picture, the room's picture on the local map by default, saved */
    assert(!strcmp(map_vars[11]->name,"aw_map_picture") && !strcmp(map_vars[11]->string,"1") && map_vars[11]->archive);
    /* INVENTORY-ITEM-INFO-STYLE2-66: the inventory's style 2 by default and its close key Q, both saved; the inventory
     * tests (aga_inventory_ui_test.c) set style 1 for the window of before and check style 2 apart */
    assert(!strcmp(map_vars[12]->name,"aw_inventory_style") && !strcmp(map_vars[12]->string,"2") && map_vars[12]->archive);
    assert(!strcmp(map_vars[13]->name,"aw_key_inv_close") && !strcmp(map_vars[13]->string,"Q") && map_vars[13]->archive);
    assert(!strcmp(map_vars[14]->name,"aw_stolenhint") && map_vars[14]->value==1 && map_vars[14]->archive);
    Cvar_SetValue("aw_journal_buttons",3);
    assert(!strcmp(map_vars[9]->name,"aw_map_version") && !strcmp(map_vars[9]->string,"2") &&
           map_vars[9]->value==2);
    Cvar_SetValue("aw_map_version",1);
    /* one part alone (test_aga_native_source.py runs these apart too, so each fails on its own on a broken engine) */
    if(argc>1){
        if(!strcmp(argv[1],"world_first_view"))world_first_view_test();
        else if(!strcmp(argv[1],"showmap_starts"))showmap_starts_test();
        else if(!strcmp(argv[1],"map_v2"))map_v2_test();
        else if(!strcmp(argv[1],"local_plan"))local_plan_test();
        else if(!strcmp(argv[1],"local_picture"))local_picture_test();
        else if(!strcmp(argv[1],"local_north"))local_north_test();
        else if(!strcmp(argv[1],"count_box"))count_box_panel_test();
        else if(!strcmp(argv[1],"count_box_ask"))count_box_ask_test();
        else if(!strcmp(argv[1],"count_box_over"))count_box_over_test();
        else if(!strcmp(argv[1],"journal_links"))journal_links_test();
        else if(!strcmp(argv[1],"journal_index"))journal_index_test();
        else if(!strcmp(argv[1],"journal_index_v5"))journal_index_v5_test();
        else if(!strcmp(argv[1],"journal_index_v5_keys"))journal_index_v5_keys_test();
        else if(!strcmp(argv[1],"journal_index_centred") && (argc==3 || argc==4))
            journal_index_centred(argv[2],argc==4?argv[3]:NULL);
        else if(!strcmp(argv[1],"journal_paging"))journal_paging_test();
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
#ifdef AW_PIT_LINK
    {int before=paper_opens;float hp=player.v.health;
     gallery=pit_owned=1;player.v.health=100;
     journal_command();assert(pit_notices==1 && !AW_WorldUIActive() && key_dest==key_game);
     AW_InventoryOpen();assert(!AW_WorldUIActive());   /* before the first live tick */
     pit_playing=1;
     journal_command();assert(pit_notices==2 && !AW_WorldUIActive() && key_dest==key_game);
     key_dest=key_console;journal_command();assert(pit_notices==3 && !AW_WorldUIActive() && key_dest==key_console);
     key_dest=key_game;map_command();assert(map_notices==1 && !AW_WorldUIActive() && key_dest==key_game);
     assert(!AW_WorldUIOpenPanel(menu_panel_draw,menu_panel_key,NULL));
     AW_InventoryOpen();assert(AW_WorldUIActive() && !AW_InventoryShutReason() && key_dest==key_menu);
     journal_command();assert(pit_notices==4 && !AW_InventoryShutReason() && key_dest==key_menu);
     AW_WorldUIClose();assert(key_dest==key_game);
     assert(AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_STATS));
     assert(!AW_WorldUIMenuShutReason());AW_WorldUIClose();
     assert(AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_MAGIC));
     assert(!AW_WorldUIMenuShutReason());AW_WorldUIClose();
     pit_playing=pit_owned=0;   /* debug gallery keeps its usual rules */
     journal_command();assert(!AW_WorldUIActive() && pit_notices==4 && paper_opens==before);
     AW_InventoryOpen();assert(!AW_WorldUIActive() && !strcmp(AW_InventoryShutReason(),"the gallery is open"));
     assert(!AW_WorldUIOpenMenuPanel(menu_panel_draw,menu_panel_key,NULL,AW_MENU_MAGIC));
     gallery=0;player.v.health=hp;}
#endif
    journal_command();draw();assert(strstr(drawn,"No entries yet."));AW_WorldUIKey('j',1);
    assert(AW_JournalAdd(&aw_state,"quest",1));assert(AW_JournalAdd(&aw_state,"quest",10));
    /* the book reads the dated history on the world change list (aw_jhist.h), as the engine's Journal writes it */
    assert(AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),1,0,0)==2 && AW_JHistAdd(&aw_jhist,AW_LedgerNameHash("quest"),10,0,5)==2);
    /* JOURNAL-ORIGINAL-VIEW-59: J opens the original dated journal, both entries under the first day's heading in the
     * original form, the Topics and Quests buttons in its row; the quest index is the view by subject (Q / Tab) */
    journal_command();draw();
    assert(strstr(drawn,"16 Last Seed (Day 1)") && strstr(drawn,"Welcome Hors.") && strstr(drawn,"Another earned event."));
    assert(strstr(drawn,"Topics") && strstr(drawn,"Quests") && strstr(drawn,"Close") && strstr(drawn,"Page 1/1") && !strstr(drawn,title));
    /* JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75: every view's line under the pages, whole, within the game's 38 letters */
    assert(hint_is("Page 1/1  Q quests T topics J close"));
    before=opens;draw();assert(opens==before); /* Drawing never fetches text. */
    AW_WorldUIKey('t',1);draw();assert(strstr(drawn,"Topics") && strstr(drawn,"Quests") && strstr(drawn,"Cancel"));
    assert(hint_is("T/Tab journal  Q quests  J close"));
    AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"16 Last Seed (Day 1)"));
    AW_WorldUIKey('q',1);draw();assert(strstr(drawn,"By subject") && strstr(drawn,title));
    assert(hint_is("Q/Tab journal  T topics  J close"));
    AW_WorldUIKey('q',1);draw();assert(strstr(drawn,"Page 1/1"));   /* Q again: back to the dated journal */
    /* JOURNAL-TOPIC-LETTER-INDEX-68 (OpenMW 0.53 journalbooks.cpp 232-265 createLatinJournalIndex, journalwindow.cpp
     * 518-560): Topics opens the original's A to Z index, A to M on the left page and N to Z on the right, not the list
     * of every topic; a letter lists its topics (first letters in any case), a topic opens its page; Tab steps back to
     * the letter's list, then to the index; T or Cancel from the index to the dated journal. Fails on v0.0.69: T listed
     * every topic at once. Since v0.0.75 (JOURNAL-LOOK-NOT-ORIGINAL-75 step 3) both columns are on the right page. */
    {extern int (*aw_journal_heard_count)(void);extern int (*aw_journal_heard_at)(int,int *,int *,const char **);
     extern int (*aw_journal_topic_name)(int,char *,int);extern int (*aw_journal_entry_text)(int,char *,int);int k;
     aw_journal_heard_count=heard_count;aw_journal_heard_at=heard_at;aw_journal_topic_name=heard_topic_name;
     aw_journal_entry_text=heard_entry_text;
     AW_WorldUIKey('t',1);draw();
     assert(index_shown() && !strstr(drawn,"( A )"));
     assert(strstr(drawn,"Topics") && strstr(drawn,"Cancel") && !strstr(drawn,"Balmora") && !strstr(drawn,"Vivec"));
     AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_ENTER,1);draw();            /* ( B ) */
     assert(strstr(drawn,"Topics: B") && strstr(drawn,"Balmora") && strstr(drawn,"bed") && !strstr(drawn,"Vivec"));
     assert(hint_is("Tab letters  T journal  J close"));
     AW_WorldUIKey(K_DOWNARROW,1);AW_WorldUIKey(K_ENTER,1);draw();            /* bed's page */
     assert(strstr(drawn,"Caius: About bed.") && !index_shown());
     /* a topic page: its page of its pages and its keys (it read "-1/2  Tab list ..." on the engine before v0.0.75-dev13,
      * a quest entry's line); Home and End keep to its pages (they loaded a quest entry over it) */
     assert(hint_is("Topic 1/1 Tab list Q journal J close"));
     AW_WorldUIKey(K_HOME,1);draw();assert(strstr(drawn,"Caius: About bed.") && hint_is("Topic 1/1 Tab list Q journal J close"));
     AW_WorldUIKey(K_END,1);draw();assert(strstr(drawn,"Caius: About bed.") && !strstr(drawn,"Welcome Hors."));
     AW_WorldUIKey(K_TAB,1);draw();assert(strstr(drawn,"Topics: B") && strstr(drawn,"bed"));   /* back to its letter */
     AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(drawn,"About bed."));     /* bed still selected */
     AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_TAB,1);draw();assert(index_shown());   /* the index again */
     AW_WorldUIKey(K_RIGHTARROW,1);for(k=0;k<7;k++)AW_WorldUIKey(K_DOWNARROW,1);   /* B -> O -> V */
     AW_WorldUIKey(K_ENTER,1);draw();assert(strstr(drawn,"Topics: V") && strstr(drawn,"Vivec") && !strstr(drawn,"bed"));
     AW_WorldUIKey(K_TAB,1);
     /* the mouse: Z, the second column's last row (its box 239..290 x 148..159); a letter without topics lists none */
     AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(260,4+12*12+3);AW_WorldUIKey(K_MOUSE1,1);draw();
     assert(strstr(drawn,"Topics: Z") && strstr(drawn,"No topics here."));
     AW_WorldUIKey(K_TAB,1);AW_WorldUIKey('t',1);draw();assert(strstr(drawn,"Page 1/1"));   /* T: the dated journal */
     aw_journal_heard_count=NULL;aw_journal_heard_at=NULL;aw_journal_topic_name=NULL;aw_journal_entry_text=NULL;}
    AW_WorldUIKey(K_TAB,1);AW_WorldUIKey(K_ENTER,1);draw();
    assert(strstr(drawn,"Another earned event.") && strstr(drawn,"16 Last Seed (Day 1)"));
    assert(hint_is("2/2  Tab list Q journal J close"));   /* a quest's entry: the entry of the entries */
    assert(strstr(drawn,title) && heading_rows>1);
    /* CURSOR-MW-58: every window asks aw_ui.c for Morrowind's pointer first; only without it (aw_cursor_type 1, or no
     * gfx/cursor.awc in the image) does it draw AmiWind's own cursor. */
    cursor_calls=own_cursor=0;cursor_mw=1;draw();assert(cursor_calls==1 && !own_cursor);
    cursor_mw=0;draw();assert(cursor_calls==2 && own_cursor==1);
    /* at (240,65) and (90,65), placed from the panel's corner (the index's clicks above leave the pointer elsewhere) */
    before=opens;AW_WorldUIMouse(-1000,-1000);AW_WorldUIMouse(240,65);AW_WorldUIKey(K_MOUSE1,1);assert(opens==before); /* Right-page heading is not a quest link. */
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
    /* READING-PAPER-BACKGROUNDS-75 D2: the journal takes the reading paper when it opens and lets it go however it
     * closes (J, Escape, a load or crossing, the console); the map never takes or lets go of it */
    {char scene[64];int opens0=paper_opens,closes0=paper_closes;
     strcpy(scene,sv.name);
     journal_command();assert(paper_opens==opens0+1 && paper_closes==closes0);
     AW_WorldUIKey('j',1);assert(!AW_WorldUIActive() && paper_closes==closes0+1);
     journal_command();AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive() && paper_closes==closes0+2);key_dest=key_game;
     journal_command();strcpy(sv.name,"elsewhere");assert(!AW_WorldUIDraw() && paper_closes==closes0+3);
     strcpy(sv.name,scene);key_dest=key_game;
     journal_command();key_dest=key_console;assert(!AW_WorldUIDraw() && paper_closes==closes0+4);key_dest=key_game;
     map_command();assert(AW_WorldUIActive());AW_WorldUIKey(K_ESCAPE,1);assert(!AW_WorldUIActive());key_dest=key_game;
     assert(paper_opens==opens0+4 && paper_closes==closes0+4);
     /* the buttons act when let go over them, as the original's: Close held keeps the journal open, let go elsewhere
      * it does nothing, pressed and let go on it it closes the journal */
     journal_command();pointer_to(200,180);AW_WorldUIKey(K_MOUSE1,1);assert(AW_WorldUIActive());
     pointer_to(100,100);AW_WorldUIKey(K_MOUSE1,0);assert(AW_WorldUIActive());
     /* let go over another button (Topics): neither acts */
     pointer_to(200,180);AW_WorldUIKey(K_MOUSE1,1);pointer_to(70,180);AW_WorldUIKey(K_MOUSE1,0);draw();
     assert(AW_WorldUIActive() && !index_shown());
     pointer_to(200,180);AW_WorldUIKey(K_MOUSE1,1);assert(AW_WorldUIActive());
     AW_WorldUIKey(K_MOUSE1,0);assert(!AW_WorldUIActive() && paper_closes==closes0+5);key_dest=key_game;}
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
    title_panel_test();
    count_box_panel_test();
    count_box_ask_test();
    count_box_over_test();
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
    local_plan_test();
    local_picture_test();
    local_north_test();
    map_v2_test();
    world_first_view_test();
    return 0;
}
