/* SPDX-License-Identifier: GPL-2.0-or-later
 * On-demand island map and dated, earned journal entries. Closed panels retain
 * no map pixels/text cache. The single-player menu pause captures all input.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_state.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include "aw_combat.h"
#include "aw_maps.h"
#include "aw_world.h"
#include "aw_statswin.h"
#include "aw_tryalloc.h"
#include "aw_textdef.h"
#include "aw_questbook.h"
#include "aw_events.h"      /* AW_JournalEntryFlags (dbg events, DBG-GAME-EVENT-LINES-73) */
#include "aw_jhist.h"
#include "aw_save.h"
#include "aw_listnav.h"
#include "aw_actorstate.h"
#include "aw_mapfog.h"
#include "aw_links.h"
#include "aw_mapmarks.h"
#include "aw_listbox.h"
#include "aw_msgbox.h"
#include "aw_iteminfo.h"
#include "aw_ledger.h"
#include "aw_layout.h"
#include "aw_detect.h"
#include "aw_winkeys.h"     /* the window's side of dbg inventory use and equip (DBG-WINDOW-KEYS-75) */
#include <stdint.h>
#include <ctype.h>
static void mm_close_all(void);   /* the map markers' boxes and menu (MAP-MULTI-MARKERS-66) */
static void mm_max(void);
static void mm_migrate(void);
/* AWM1: header, areas, pixels. AWM2 adds the LAVA section (docs/WORLD_MAP_AND_JOURNAL.md "Map file formats"). */
#define LAVA_POOLS_MAX 2048
#define LAVA_POINTS 16
#define MAP_MAX (512*512+32+8*60+16+LAVA_POOLS_MAX*(24+LAVA_POINTS*8))
#define BOOK_PAGES 256
#define BOOK_LINES 9
#define BOOK_WIDTH 128
/* READING-PAPER-BACKGROUNDS-75 (D2): the journal's text on its two pages, balanced inside the paper of the original's
 * open book (reading/spread.awi): on the v0.0.75-dev11 palette the left page's paper runs from x 13 to 153 and the
 * right page's from 165 to 307 (rows 12 to 174, the first and last column at least halfway from the book's edge to
 * the page's brightness). It was at x 14 and 170, then (D2) 18 and 171 with 132 wide lines.
 * READING-PAPER-BACKGROUNDS-75 (v5 margins): the maintainer's mockup's pages, the left page's text from x 22 to 149
 * (127 wide), the right page's from 171 to 300 (129 wide); one wrap width for both pages (the dated view wraps every
 * paragraph once, before its lines are paged): 128, the left page's lines ending by x 149 or one pixel after, the right
 * page's one pixel before its 300. The rows: dated_spacing. */
#define JOURNAL_LEFT_X 22
#define JOURNAL_RIGHT_X 171
#define JOURNAL_LEFT_CENTRE 85   /* the left page's centre (the page number) */
#define JOURNAL_NUMBER_BASE 180  /* the page number's baseline */
static int modal,mouse_x=160,mouse_y=100,drag,grid,zoom;
static int marker_click;
static float marker_drag_x,marker_drag_y;
static const char *marker_message;
/* The old single marker (MAP-MARKER-29): read once into the marker list (aw_mapmarks.c, mm_migrate), then cleared. */
static const char *const marker_keys[3]={"amiwind:map:marker:x","amiwind:map:marker:y","amiwind:map:marker:ready"};
#define TELEPORT_X 244
#define TELEPORT_W 72
#define TELEPORT_H 15
#define CLEAR_X 244
#define CLEAR_Y 174
#define CLEAR_W 72
#define CLEAR_H 10
#define INV_VISIBLE 6
#define INV_LIST_Y 54
#define INV_ROW_H 16
#define INV_SCROLL_X 304
#define INV_SCROLL_H (INV_VISIBLE*INV_ROW_H)
#define INV_DETAILS_Y 152
#define INV_STATUS_Y 160
#define INV_CONTROLS_Y 176
#define INV_CLOSE_X 132
#define INV_CLOSE_W 44
#define INV_SORT_KEY 'o'      /* the window's own sort key; the line names it by this code (PROMPT-KEYS-BOUND-75) */
#define INV_SORT_Y 44
#define INV_SORT_MODES 4
#define INV_SORT_DIR INV_SORT_MODES
#define INV_PREVIEW_X 7
/* the picture starts under the burden bar (ENCUMBRANCE-INCOMPLETE-61: OpenMW openmw_inventory_window.layout puts the
 * EncumbranceBar above the Avatar) */
#define INV_PREVIEW_Y 32
#define INV_PREVIEW_W 116
/* the armour rating's line under the picture (INVENTORY-NO-ARMOR-RATING-61: OpenMW openmw_inventory_window.layout puts
 * ArmorRating at the bottom of the Avatar box, under the AvatarImage) */
#define INV_PREVIEW_H 150
#define INV_ARMOR_Y 186
#define INV_BURDEN_Y 21
#define INV_BURDEN_H 9
/* INVENTORY-ORIGINAL-LIMITS-61: the window lists every kind carried (no fixed limit) and keeps little per kind: a
 * sort key for each (its item row, value, weight, category and the first 23 letters of its name, read when the
 * window opens or the list changes); the whole record (about 520 bytes) only for the rows in view and one page either
 * side (INV_PAGE), read again when the view leaves them. */
#define INV_PAGE (3*INV_VISIBLE)
typedef struct {int state_row,value,file_row;int32_t count;float weight;unsigned char category,known;char name[24];} inv_key_t;
typedef struct {
    inv_key_t *keys;int nkeys;                 /* every kind carried (heap) */
    int *rows;                                 /* list row -> key (the category's, sorted; heap) */
    aw_inventory_item_t page[INV_PAGE];unsigned char page_known[INV_PAGE];int page_first;   /* -1: none read */
    aw_inventory_item_t one;int one_row;       /* a row outside the page (the selection out of view) */
    int count,selected,top,category,sort,sort_reverse,context,context_x,context_y;
    int icon_row[INV_VISIBLE],icon_ok[INV_VISIBLE];
    byte icons[INV_VISIBLE][1024];
    char message[96];float angle;
    /* The still character picture (UI-INVENTORY-PREVIEW-STILL-42): rendered once when the
     * window opens and after each equipment change, then only copied. 0 = render next frame,
     * 1 = picture ready, -1 = unavailable. */
    int preview_state,preview_renders;
    /* INVENTORY-PREVIEW-STALE-61: preview_have = the kept picture is valid (shown while a new outfit's parts load);
     * preview_wait = when the wait for those parts began (while preview_waiting) */
    int preview_have,preview_waiting;double preview_wait;
    unsigned preview_frames;double preview_seconds,preview_render_seconds;
    /* INVENTORY-NO-ARMOR-RATING-61: the armour rating shown, worked out when the window opens and after each action
     * (armor_state 0 = work it out at the next draw, 1 = armor holds it, -1 = unavailable) */
    int armor_state,armor;
    /* INVENTORY-OPEN-WINDOW-NO-REFRESH-61: what the window last showed of the worn set and the carried kinds; a change
     * made outside the window (the console, a script, a trade, a pick-up) redraws it at the next frame */
    char seen_worn[AW_INVENTORY_SLOTS][64];
    uint32_t seen_kinds,seen_kinds_sum;
    /* INVENTORY-DOUBLECLICK-62: the last click on a row (for the double-click), the item of the count box's potion or
     * ingredient (copied when the box opens; the box itself is count_box below, ALCHEMY-NAME-AND-REPEAT-74), and the
     * short notice box until notice_until: what an item's action did, "Drank <name>", "Equipped <name>"
     * (INVENTORY-USE-NO-RESULT-NOTICE-72; room for "Unequipped " and the longest name) */
    int click_row;double click_time;
    aw_inventory_item_t confirm_item;
    char notice[128];double notice_until;
    /* INVENTORY-EQUIP-HINTS-67: MESSAGE (an action's result) is shown for the row it was said for (message_row; -1 any
     * row) until message_until; then the row's own hint is back. Before, the message stayed for every row until the
     * next action, so after one Equip no other item showed its key hint. */
    double message_until;int message_row;
    /* INVENTORY-ITEM-INFO-67: the item information box over the window (aw_iteminfo.c), NULL while closed */
    aw_iteminfo_t *info;
    /* INVENTORY-ROW-NO-HOVER-73: the list row the left button went down on (-1 none), for its pressed colour while the
     * button is held and the pointer stays on it */
    int held_row;
    /* INVENTORY-HOVER-NO-ITEM-INFO-73 (inventory style 2): the tip of the row under the pointer (aw_iteminfo.c
     * AW_ItemTipOpen; NULL none), made for list row TIP_ROW holding the item whose id hashes to TIP_HASH, TIP_COUNT of
     * it carried (it is made again when any of them changes, never per frame); TIP_KEYS 1 after a key of the keyboard,
     * until the pointer moves (the keys' selection is then what the window is about, as the barter window's info box) */
    aw_iteminfo_t *tip;
    int tip_row,tip_keys,tip_stolen;long tip_count;unsigned long tip_hash;
    byte preview[INV_PREVIEW_W*INV_PREVIEW_H];
} inventory_panel_t;
#define INV_CONFIRM_X 140
#define INV_CONFIRM_Y 62
#define INV_CONFIRM_W 168
#define INV_CONFIRM_H 82
#define INV_CONFIRM_RAIL_X (INV_CONFIRM_X+10)
#define INV_CONFIRM_RAIL_W (INV_CONFIRM_W-20)
#define INV_CONFIRM_RAIL_Y (INV_CONFIRM_Y+40)
#define INV_CONFIRM_BUTTON_Y (INV_CONFIRM_Y+INV_CONFIRM_H-20)
#define INV_CONFIRM_BUTTON_W 52
#define INV_CONFIRM_OK_X (INV_CONFIRM_X+20)
#define INV_CONFIRM_CANCEL_X (INV_CONFIRM_X+INV_CONFIRM_W-20-INV_CONFIRM_BUTTON_W)
/* THE COUNT BOX (INVENTORY-DOUBLECLICK-62, INVENTORY-USE-NO-RESULT-NOTICE-72): how many, 1 to MAX: its question, "How
 * many? 1 to MAX", the number (typed, fresh until the first digit), the slider (held: DRAG), OK and Cancel; while OPEN
 * it holds its window's keys and clicks. ONE box for every window (ALCHEMY-NAME-AND-REPEAT-74): the inventory's
 * "Drink..." / "Eat..." and, over a panel, the alchemy window's potions (AW_WorldUICountBox). OK closes it, then calls
 * OK with the count. Closed with its window (close_panel). */
/* LABEL (BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75): the game's question over the thing's name, "" for the plain box */
typedef struct {int open,count,max,fresh,drag;char question[96],label[96];void (*ok)(int count);} count_box_t;
static count_box_t count_box;
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: 1 while the box open is the loot window's (AW_WorldUICountBoxOver), over no window */
static int count_over;
#define INV_NOTICE_SECONDS 3.0
/* INVENTORY-EQUIPPED-LABEL-67: the "Equipped" mark at the end of a worn item's row (8 glyphs and a gap), in the
 * highlight colour */
#define INV_EQUIPPED_W 36
#define INV_EQUIPPED_COLOUR AW_UIColor(150,220,120)
static inventory_panel_t *inventory;
int AW_InventoryActive(void){return modal==3;}
static const char *const inventory_categories[]={"All","Weapons","Armour","Clothing","Potions","Ingredients","Books","Misc"};
static void inventory_refresh(void);
static void inventory_filter(void);
static void inventory_key(int key);
static void inventory_draw(void);
static byte *map_data,*map_pixels;
static int map_w,map_h,map_bounds[4],area_count,marker,map_ocean;
static float map_x,map_y,player_x,player_y,player_z,map_step;
static int map_view_ready,teleport_mode,teleport_selected;
/* MAP-WORLD-TAB-BLANK-67: 1 once the in-game World view has been placed on the player in this game (map_world_place);
 * 0 again on New Game and after a load (mm_reset, mm_loaded) */
static int map_world_placed;
static cvar_t aw_map_mode={"aw_map_mode","0",true}; /* 0=Debug, 1=In-Game */
static cvar_t aw_map_debug_available={"aw_map_debug_available","1",true};
/* MAP-VERSION-2-DEFAULT-68 (the maintainer, 20 November 2026: map version 2 is the default, the map before it stays as
 * version 1 with dbg dbgmap and dbg maptype): aw_map_version 2 (the default, saved) is the original's map in the frame
 * of the attributes, inventory and magic views, the place's name in its title, no debug buttons, no lava colour; 1 is
 * the map before it (its Debug and In-Game views, buttons and lava legend). Read when the map opens (map_v2); the
 * debug teleport map (dbg tp map) is always the version 1 screen. VIEW_*: the map picture on the screen for the version
 * open (version 1: 4,19 312 x 154, as before). */
static cvar_t aw_map_version={"aw_map_version","2",true};
static int map_v2,teleport_opening,view_x=4,view_y=19,view_w=312,view_h=154;
#define VIEW_MAX_W 312
/* version 2's layout, the shared menu layout's places (aw_statswin.c window_frame, aw_worldui.c inventory_draw): the
 * window box and its title bar, the map's box (its picture 304 x 142 inside the 4-pixel frame) and the footer's box
 * (two lines of console glyphs: the close keys, a hint and the World / Local / Markers tabs in the inventory's tab
 * style; then the zoom and pan keys) */
#define MAPV2_MAP_BOX_Y 18
#define MAPV2_MAP_BOX_H 150
#define MAPV2_FOOT_BOX_Y 170
#define MAPV2_FOOT_BOX_H 26
#define MAPV2_FOOT_Y 176      /* the footer's first line: the close keys, a hint or message, the tabs */
#define MAPV2_FOOT_Y2 184     /* its second: zoom and pan (the maintainer, 22 November 2026: the zoom keys said) */
#define MAPV2_CLOSE_X 10
#define MAPV2_HINT_END 212
/* the close key's words as drawn ("M/Esc close": the key bound to the map's command, else "Esc close"), their width */
static int mapv2_close_w=36;
static const struct {const char *label;int x,w;} mapv2_tabs[3]={{"World",216,24},{"Local",242,24},{"K markers",268,40}};
/* the title: the original's name of the cell the player is in, worked out when the map opens, and its font */
static char map_name[64];static aw_layout_title_t map_name_fit;
/* v2 map layers: lava pools on by default; aw_map_format 1 draws a v2 file as v1. */
static cvar_t aw_map_lava={"aw_map_lava","1",true};
static cvar_t aw_map_format={"aw_map_format","2",true};
/* MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): a room's local map is its picture from above (1, the default,
 * saved) or the outline plan before it (0, also what shows when the picture cannot be made); read when the map opens */
static cvar_t aw_map_picture={"aw_map_picture","1",true};
static const byte *lava_pools,*lava_points;
static int lava_count,lava_colour,lava_painted;
static float teleport_point[3];
static const char *teleport_message;
static char teleport_region[64];
/* MAP-ORIGINAL-POI-66: the original's place markers (OpenMW MapWindow: a square per named exterior cell, its cells
 * grouped by the name before the first comma, placed at their average, named on mouse-over). Read from
 * world/region-names.awn (the cells' original names) when the map opens, freed when it closes; known = entered by
 * the player or revealed by ShowMap (aw_actorstate.c, saved); the debug view shows them all. */
#define MAP_PLACES_MAX 128
typedef struct {char name[32];float x,y;int cells,known;} map_place_t;
static map_place_t *map_places;static int map_place_count,map_place_hover=-1;
/* Stage 2: the explored land (aw_mapfog.c) as one bit per fog square (1024 source units) over the map's bounds, built
 * when the map opens from the explored cells' rows and freed on close; the in-game view hides the rest. */
static byte *fog_mask;static int fog_gx0,fog_gy0,fog_w,fog_h;
/* MAP-WORLD-TAB-BLANK-67: the explored squares' bounds in the mask (fog_x1 < fog_x0: nothing explored) */
static int fog_x0,fog_y0,fog_x1=-1,fog_y1=-1;
static const char *map_hover_name;
/* Stage 3, the local map (local_build): local_room = the plan of the loaded room is in local_pixels */
static int map_local,map_local_choice,local_room;
static byte *local_pixels;static float local_min[2],local_max[2],local_scale,local_ox,local_oy;
static char local_name[16];
/* MAP-LOCAL-NORTH (INTERIOR-MAP-SPLIT-INTO-GRID-75): the room's map turned by its north marker, as OpenMW turns it
 * (apps/openmw/mwrender/localmap.cpp: the angle is the NorthMarker's rotation about z, 321; every map position is turned
 * that much counter-clockwise about the room's centre, rotatePoint 99 and worldToInteriorMapPosition 441; the player's
 * arrow by the same, updatePlayer 495). The builder carries the angle as the room map's worldspawn key _aw_north
 * (degrees, tools/cell_numbers.py); no key: north up, as before. local_min and local_max stay the room's own box (its
 * explored squares, aw_mapfog.c, are kept over it), local_vmin and local_vmax are the box the turned room fills on the
 * picture (the same box when it is not turned). */
static float local_vmin[2],local_vmax[2],local_centre[2],local_cos=1,local_sin,local_north;static int local_turned;
/* INTERIOR-MAP-SPLIT-INTO-GRID-75: the explored squares the plan's fog depths were made from (local_fog_make), and
 * whether they were made (0: make them at the next draw) */
static unsigned char local_fog_bits[AW_MAPFOG_ROOM_GRID*AW_MAPFOG_ROOM_GRID/8];static int local_fog_made;
/* MAP-LOCAL-PICTURE: with the room's picture, local_pixels holds its palette indices and local_shown the same under the
 * fog, as drawn (NULL: the outline plan, whose local_pixels holds what and how deep in the fog) */
static byte *local_shown;
static void local_free(void){
    free(local_pixels);local_pixels=NULL;free(local_shown);local_shown=NULL;local_room=0;local_fog_made=0;local_turned=0;local_north=0;}
#define BOOK_TOPICS 256       /* the topics the reader lists (sorted by name) */
#define BOOK_LINKS 512        /* the links one topic page holds (its text is 16 KB; the spans are a few per entry) */
#define BOOK_HITS 96          /* the link pieces drawn on one spread */
static char opened_scene[64];
static struct {char id[16],title[32];float x,y,scale;} areas[8];
/* The quest pages (JOURNAL-BOOK-32-QUESTS-59, aw_questbook.h): every started quest, from the stages kept on the world
 * change list, built when the book opens and freed when it closes (the catalogue rows of the started quests only).
 * filter: a name's row in qb (-1 all entries); entry: a row of qb.entry; selection and index_*: rows of shown. */
typedef struct {
    char raw[8192],text[16384];unsigned short pages[BOOK_PAGES];
    int count,spread,entry,filter,index_mode,index_top,selection,title_rows,index_end;
    aw_questbook_t qb;aw_qb_quest_t *quests;int nquests;
    int *shown,nshown,all;              /* the names listed (rows of qb.group); all: "Show all" (finished ones too) */
    int *index_x,*index_y,*index_rows;  /* per row of shown */
    /* the topic pages (OpenMW's journal Topics): the topics heard, by name; the one being read */
    int topics,topic_top,topic_sel,topic_open;short topic_id[BOOK_TOPICS];char topic_name[BOOK_TOPICS][40];
    /* JOURNAL-TOPIC-LETTER-INDEX-68: the Topics view's A to Z index first (letter 0, letter_sel 0..25 the highlighted
     * one), then the topics of the chosen letter (letter 'a'..'z'): rows of topic_name in letter_row; topic_sel and
     * topic_top count in letter_row */
    int letter,letter_sel,letter_rows;short letter_row[BOOK_TOPICS];
    /* JOURNAL-INDEX-LETTERS-OVERLAP-75 (v5 keys, v5_keys): 1 + the box the arrows highlight on v5's index (0 none), and
     * where the pointer was when they did: a pointer that moves takes the highlight back */
    int v5_key,v5_mx,v5_my;
    /* the page's links (OpenMW JournalWindow): the topic of the n-th link mark in text, and where the drawn ones are */
    int links,hits;unsigned short link_topic[BOOK_LINKS];
    struct {short x,y,w;short link;} hit[BOOK_HITS];
    /* JOURNAL-LOOK-NOT-ORIGINAL-75: link_row[n] the topic list's row the n-th link mark of text stands for (-1 none:
     * its words drawn plain); the dated journal's own rows, per link mark of jv.text, in dated_row; the link under the
     * pointer and the one held down (mark numbers of the view drawn, -1 none); the view the hits were drawn for */
    short link_row[BOOK_LINKS];short *dated_row;int dated_links,dated_cap;
    int link_hover,link_pressed,hit_entry,hit_spread,hit_mode,hit_dated;   /* hit_dated: the boxes are jv's */
    int dated_left;   /* the dated journal's left page last shown: the index's left page (step 3) */
    /* READING-PAPER-BACKGROUNDS-75 (D2): the button the left button went down on (journal_buttons' K+1, an index
     * button's JB_COUNT+1+K-INDEX_TOPICS; 0 none), drawn pressed while it is held over it */
    int button_held;
    /* the dated journal (JOURNAL-ORIGINAL-VIEW-59): the first view, every entry under its day; shown while entry is
     * BOOK_DATED, spread = its left page */
    aw_journalview_t jv;
} book_t;
#define BOOK_DATED (-3)
/* READING-PAPER-BACKGROUNDS-75 (v5 margins): the dated pages' baselines, the mockup's: a day's heading at 21, the text
 * from 40, 14 apart, 9 more between paragraphs; a page that starts with text at 26 (a line above 40, so both pages keep
 * one grid); the last line at 166 at most: 11 lines, as the rows from y 12 held before (baselines 22 to 162) */
static const aw_jv_spacing_t dated_spacing={21,26,166,14,19,9};
static book_t *book;
extern int scr_copyeverything;

static uint32_t u32(const byte *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static float f32(const byte *p){uint32_t n=u32(p);float value;memcpy(&value,&n,4);return value;}
static int minmax(int v,int lo,int hi){return v<lo?lo:v>hi?hi:v;}
static void text(int x,int y,const char *s,int right){
    int w=AW_ConsoleCharWidth();
    for(;*s && x+w<=right;s++,x+=w)AW_ConsoleCharacter(x,y,(unsigned char)*s);
}
static void cursor(void){
    int x=minmax(mouse_x,0,312),y=minmax(mouse_y,0,192),c,dark;
    if(AW_UICursor(x,y))return;   /* Morrowind's own pointer (CURSOR-MW-58); else AmiWind's below */
    c=AW_UIColor(255,245,190);dark=AW_UIColor(0,0,0);
    AW_UIFill(x,y,3,8,dark);AW_UIFill(x,y,8,3,dark);
    AW_UIFill(x+1,y+1,1,6,c);AW_UIFill(x+1,y+1,6,1,c);
}
/* Modal 4: a window drawn by another file (aw_statswin.c: Stats on P, the Magic placeholder on O)
 * with the inventory's input handling: the pause, Escape, F10/console, closing on a scene change. */
static void (*panel_draw)(void);
static int (*panel_key)(int key,int mouse_x,int mouse_y);
static void (*panel_closed)(void);
void AW_UIInksShown(const unsigned long *rgb,int n);   /* aw_ui.c: the colours the window inks are shown in */
static byte *journal_palette(void);                    /* the journal's screen palette (by journal_draw) */
extern byte *(*aw_journal_palette)(void);              /* aw_ui.c AW_UIMenuPalette asks it */
static int journal_mark(const char *text,char *out,int capacity,short *rows,int max);   /* the journal's links */
/* READING-PAPER-BACKGROUNDS-75 (D2): the original's art and word pictures (aw_ui.c "THE READING SCREENS' PAPER") */
int AW_UIPaperOpen(void);
void AW_UIPaperClose(void);
int AW_UIPaperArt(const char *name,int x,int y);
int AW_UIPaperButton(const char *name,int state,int x,int y,int *w,int *h);
byte *AW_UIPaperPaletteInto(byte *out,const unsigned long *rgb,int n);
/* READING-FONT-SIZES-75: the reading letters at 13 to 15 (aw_ui.c; 0 when not drawn: the caller draws at 12); a
 * line's baseline row (READING-PAPER-BACKGROUNDS-75 v5) */
int AW_UIReadingMeasure(int size,const char *text,int *ink_left,int *ink_width);
int AW_UIReadingText(int size,int x,int base,const char *text,int color);
int AW_UIBaseline(void);
static void book_free(void){
    AW_UIInksShown(NULL,0);   /* JOURNAL-LOOK-NOT-ORIGINAL-75: the journal's inks go with it */
    if(book)AW_UIPaperClose();   /* READING-PAPER-BACKGROUNDS-75: its paper too (every way the journal closes) */
    if(book){AW_QuestBookFree(&book->qb);AW_JournalViewFree(&book->jv);free(book->quests);free(book->shown);free(book->index_x);free(book->index_y);free(book->index_rows);free(book->dated_row);}
    free(book);book=NULL;
}
int aw_worldui_panel_text;   /* a text panel handles the console keys itself (a draft can be unsaved) */
int aw_worldui_panel_holds_escape;   /* set by the panel's opener after AW_WorldUIOpenPanel; cleared on every close */
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76 (aw_statswin.h AW_WorldUIOpenTitlePanel): the panel is open at the title; its close
 * gives the keys to title_return */
static int title_panel;static keydest_t title_return;
void (*aw_worldui_panel_drag)(int mouse_x,int mouse_y);   /* set by the opener; called while the left button is held */
static void close_panel(void){
    aw_worldui_panel_text=0;aw_worldui_panel_holds_escape=0;aw_worldui_panel_drag=NULL;
    memset(&count_box,0,sizeof(count_box));   /* the count box goes with its window */
    if(modal==4 && panel_closed)panel_closed();
    panel_draw=NULL;panel_key=NULL;panel_closed=NULL;
    if(inventory && inventory->preview_frames)
        Con_Printf("Inventory preview (%s): %d renders, last %d ms; %u frames, %d us per frame; picture %d bytes kept, pose model freed after each render.\n",
            AW_ViewInventoryLive()?"live":"still",inventory->preview_renders,(int)(inventory->preview_render_seconds*1000),
            inventory->preview_frames,(int)(inventory->preview_seconds*1e6/inventory->preview_frames),INV_PREVIEW_W*INV_PREVIEW_H);
    if(inventory){free(inventory->keys);free(inventory->rows);AW_ItemInfoClose(inventory->info);AW_ItemInfoClose(inventory->tip);}
    free(inventory);inventory=NULL;AW_InventoryPreviewClear();
    free(map_data);map_data=map_pixels=NULL;lava_pools=lava_points=NULL;lava_count=0;
    free(map_places);map_places=NULL;map_place_count=0;map_place_hover=-1;
    free(fog_mask);fog_mask=NULL;local_free();map_local=0;mm_close_all();
    book_free();
    if(modal && key_dest==key_menu)key_dest=title_panel?title_return:key_game;
    title_panel=0;
    modal=drag=marker_click=teleport_mode=teleport_selected=0;teleport_message=marker_message=NULL;IN_AWClearButtons();
}
int AW_WorldUIActive(void){return modal!=0;}
/* ALCHEMY-61: the open window closed from a command (aw_inventory alchemy close), as Esc closes it */
void AW_WorldUIClose(void){if(modal)close_panel();}
/* The open window for the remote state file (LOAD-STALL-SESSIONS-59): a panel of another file
 * (stats, the container strip, ...) is a generic "window". */
const char *AW_WorldUIName(void){
    static const char *const names[]={"","map","journal","inventory","window"};
    return modal>=0 && modal<=4?names[modal]:"window";
}/* A button released outside the window must not leave a modal drag held. */
void AW_WorldUICancelDrag(void){drag=marker_click=0;}
/* The live Pit shares the gallery. Only its player's inventory (including equipment),
 * Stats and Magic may open there. Keep map, dialogue, debug gallery and other panels shut. */
#ifdef AW_PIT_LINK
extern int AW_PitOwnsInput(void);
extern int AW_PitPlaying(void);
#endif
static int gallery_blocks(int player_panel){
    if(!AW_GalleryActive())return 0;
#ifdef AW_PIT_LINK
    if(player_panel && AW_PitPlaying())return 0;
#else
    (void)player_panel;
#endif
    return 1;
}
static int player_menu(int menu){return menu==AW_MENU_STATS || menu==AW_MENU_MAGIC;}
static int allowed_in_play(int player_panel){
    return !modal && key_dest==key_game && sv.active && svs.maxclients==1 && svs.clients &&
        svs.clients[0].edict && cls.state==ca_connected &&
        !AW_ReaderActive() && !AW_CharacterActive() && !gallery_blocks(player_panel);
}
static int allowed(void){return allowed_in_play(0) && !AW_StoryRestricted();}
/* MAP-MENU-BLOCKED-COURTYARD-65: a window the opening's scripts switched on (EnableMapMenu, EnableStatsMenu,
 * EnableMagicMenu: CharGenFatigueBarrel, the census office) opens while the opening still restricts the rest, as the
 * inventory does (aw_story.c AW_StoryInventoryAllowed); before, M stayed shut after "You now have a map menu". */
/* WEREWOLF-BODY-63 (v0.0.68, aw_inventory.h): the player is a werewolf: the inventory and magic windows stay shut */
int (*aw_worldui_werewolf)(void);
static int werewolf_now(void){return aw_worldui_werewolf && aw_worldui_werewolf();}
static int menu_allowed(int menu){
    if(menu==AW_MENU_MAGIC && werewolf_now())return 0;
    return allowed_in_play(player_menu(menu)) && (!AW_StoryRestricted() || (AW_StoryMenus()&menu));
}
/* DBG-WINDOW-KEYS-75 (aw_winkeys.h): what the last ask of the inventory, and of a window the opening's scripts can switch
 * on (the Stats and Magic windows), met: the asks counted, and the first of the opening's checks that kept it shut, in
 * the order the opening asks them (NULL when it opened). dbg inventory use and dbg magic select name it when the
 * window's own key opened nothing. One count and one pointer each, written per ask (an event), nothing a frame. */
static unsigned long inventory_asks,menu_asks;static const char *inventory_shut,*menu_shut;
static const char *play_shut(int player_panel){
    if(modal)return "another window is open";
    if(key_dest!=key_game)return "the console or a menu has the keys";
    if(AW_ReaderActive())return "a book or scroll is open";
    if(AW_CharacterActive())return "the character screen is open";
    if(gallery_blocks(player_panel))return "the gallery is open";
    return "no game is in play";
}
/* the inventory's checks other than the health (AW_InventoryOpen below asks the health between the controls and the
 * werewolf form): the first that fails, NULL when none does (a refusal then is the health's) */
static const char *inventory_shut_check(void){
    if(!allowed_in_play(1))return play_shut(1);
    if(!AW_StoryInventoryAllowed())return "the story keeps the inventory shut";
    if(!AW_ControlAllowed(AW_CONTROL_PLAYER))return "the player's controls are off";
    if(werewolf_now())return "the player is a werewolf (the inventory stays shut)";
    return NULL;
}
/* menu_allowed's checks in its order: the first that fails, NULL when none does */
static const char *menu_shut_check(int menu){
    if(menu==AW_MENU_MAGIC && werewolf_now())return "the player is a werewolf (the Magic window stays shut)";
    if(!allowed_in_play(player_menu(menu)))return play_shut(player_menu(menu));
    if(AW_StoryRestricted() && !(AW_StoryMenus()&menu))return "the story keeps this window shut";
    return NULL;
}
unsigned long AW_InventoryOpenAsks(void){return inventory_asks;}
/* NULL while the inventory is open; else the last ask's reason (read only after an ask: before any it is the health's) */
const char *AW_InventoryShutReason(void){
    if(modal==3 && inventory)return NULL;
    return inventory_shut?inventory_shut:"the player is dead (health at or below 0)";
}
unsigned long AW_WorldUIMenuAsks(void){return menu_asks;}
const char *AW_WorldUIMenuShutReason(void){
    if(modal==4)return NULL;
    return menu_shut?menu_shut:"the window could not be made";
}
static void opened(int kind){
    strncpy(opened_scene,sv.name,sizeof(opened_scene)-1);opened_scene[sizeof(opened_scene)-1]=0;
    modal=kind;key_dest=key_menu;IN_AWClearButtons();
}
int AW_WorldUIOpenPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void)){
    if(!draw || !key || !allowed())return 0;
    panel_draw=draw;panel_key=key;panel_closed=closed;opened(4);return 1;
}
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76 (aw_statswin.h): the same panel at the title */
int AW_WorldUIOpenTitlePanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),
                             int return_to){
    if(!draw || !key || modal || sv.active)return 0;
    panel_draw=draw;panel_key=key;panel_closed=closed;opened(4);
    title_panel=1;title_return=return_to==key_menu?key_menu:key_console;return 1;
}
/* RC2-SELLUS-NO-TALK-65: the dialogue window (OpenMW: the use key on a person is ActionTalk, GM_Dialogue) is never one
 * of the menus the opening keeps shut until a script switches it on; it opens whenever the game is in play, so Sellus
 * Gravius, the clerk and the door guard talk in it during the registration, as in the original. Before, it went through
 * AW_WorldUIOpenPanel, whose AW_StoryRestricted refused every window until the registration ended, silently. */
int AW_WorldUIOpenDialoguePanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void)){
    /* the order of the registration (the maintainer, 12 November 2026: the character sheet FIRST, and the talk unlocked
     * the same way as taking things from the tables): the census office's one rule, aw_census_take_refused
     * (aw_opening.c AW_OpeningTakeRefused: census type amiwind, before the papers' stage), shuts the window as it shuts
     * the takes; from the papers on the table the clerk, the hall guard and Sellus Gravius talk in it, and Sellus takes
     * the papers in it */
    if(!draw || !key || !allowed_in_play(0) || (aw_census_take_refused && aw_census_take_refused()))return 0;
    panel_draw=draw;panel_key=key;panel_closed=closed;opened(4);return 1;
}
/* the same for a window a script can switch on in the opening (MENU: AW_MENU_STATS, AW_MENU_MAGIC) */
int AW_WorldUIOpenMenuPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),int menu){
    menu_asks++;menu_shut=menu_shut_check(menu);   /* DBG-WINDOW-KEYS-75: the reason a refusal below gives */
    if(!draw || !key || !menu_allowed(menu))return 0;
    panel_draw=draw;panel_key=key;panel_closed=closed;opened(4);return 1;
}
void AW_InventoryOpen(void){
    int i;
    inventory_asks++;inventory_shut=inventory_shut_check();   /* DBG-WINDOW-KEYS-75: the reason a refusal below gives */
    /* the inventory opens during the registration from the papers on, as in the original (aw_story.c
     * AW_StoryInventoryAllowed, CHARGEN-INVENTORY-LOCKED-60); the map and journal keep the released-game rule */
    if(!allowed_in_play(1) || !AW_StoryInventoryAllowed() || !AW_ControlAllowed(AW_CONTROL_PLAYER) ||
       svs.clients[0].edict->v.health<=0 || werewolf_now())return;
    inventory=(inventory_panel_t *)AW_TryCalloc(1,sizeof(*inventory));
    if(!inventory){inventory_shut="not enough memory for the window";Con_Printf("Inventory: not enough memory.\n");return;}
    for(i=0;i<INV_VISIBLE;i++)inventory->icon_row[i]=-1;
    inventory->click_row=-1;   /* INVENTORY-DOUBLECLICK-62: no click yet */
    inventory->held_row=-1;    /* INVENTORY-ROW-NO-HOVER-73: no button held */
    inventory->tip_row=-1;     /* INVENTORY-HOVER-NO-ITEM-INFO-73: no tip made yet */
    inventory->angle=(float)M_PI;opened(3);
    inventory->message_row=-1;inventory->message_until=1e30;   /* the window's own faults stay said */
    if(!AW_InventoryBootstrap())strcpy(inventory->message,"Initial item catalogue unavailable.");
    inventory_refresh();
}
/* a kind's record, or its id as the name (category Misc) when the catalogue has no row for it */
static int inventory_read(int state_row,aw_inventory_item_t *out){
    char id[64];
    strcpy(id,AW_ITEM_ID(&aw_state,state_row));memset(out,0,sizeof(*out));
    if(AW_InventoryRead(id,out))return 1;
    memset(out,0,sizeof(*out));strcpy(out->id,id);Q_strcpy_bounded(out->name,id,sizeof(out->name));
    out->category=AW_INV_MISC;return 0;
}
/* a key's record: by its row in the item file when the pass gave one (one read, no search), else by its id */
static int inventory_read_key(const inv_key_t *k,aw_inventory_item_t *out){
    if(k->file_row>=0 && aw_inventory_read_row && aw_inventory_read_row(k->file_row,out))return 1;
    return inventory_read(k->state_row,out);
}
static const char *const inv_sort_names[INV_SORT_MODES]={"Name","Value","Weight","Count"};
/* The same half-open rectangles serve drawing, clicks and the screen reader. */
static const struct {int x,width;const char *id;} inv_sort_buttons[INV_SORT_MODES+1]={
    {130,36,"sort-name"},{167,40,"sort-value"},{208,44,"sort-weight"},{253,41,"sort-count"},{295,19,"sort-reverse"}
};
static int inventory_sort_up(void){return (inventory->sort==0)!=inventory->sort_reverse;}
static int inventory_sort_mode;
static int inventory_sort_stamp(void){
    return inventory->sort+INV_SORT_MODES*inventory->sort_reverse;
}
static int inventory_order(const void *a,const void *b){
    const inv_key_t *x=&inventory->keys[*(const int *)a],*y=&inventory->keys[*(const int *)b];int cmp;
    if(inventory_sort_mode==1)cmp=x->value<y->value?1:x->value>y->value?-1:0;
    else if(inventory_sort_mode==2)cmp=x->weight<y->weight?1:x->weight>y->weight?-1:0;
    else if(inventory_sort_mode==3)cmp=x->count<y->count?1:x->count>y->count?-1:0;
    else cmp=AW_InventoryCompare(x->name,y->name);
    if(inventory->sort_reverse && cmp)cmp=cmp<0?1:-1;
    return cmp?cmp:x->state_row-y->state_row;   /* the same order every time */
}
/* one carried kind's sort key from its record (NULL: the id as the name, Misc) */
static void inventory_key_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    inv_key_t *k=&inventory->keys[inventory->nkeys++];aw_inventory_item_t item;(void)ctx;
    k->file_row=file_row;
    if(it){item=*it;k->known=1;}
    else{memset(&item,0,sizeof(item));Q_strcpy_bounded(item.name,AW_ITEM_ID(&aw_state,state_row),sizeof(item.name));
         item.category=AW_INV_MISC;k->known=0;}
    k->state_row=state_row;k->value=item.value;k->weight=item.weight;
    k->category=(unsigned char)item.category;Q_strcpy_bounded(k->name,item.name,sizeof(k->name));
}
/* INVENTORY-OPEN-WINDOW-NO-REFRESH-61: the carried kinds in two numbers (how many rows have a count, and the sum of
 * their id hashes): one pass over the item rows, no record read */
static void inventory_kinds(uint32_t *kinds,uint32_t *sum){
    int i,n=AW_ItemCount(&aw_state);const aw_item_row_t *r;
    *kinds=0;*sum=0;
    for(i=0;i<n;i++){r=AW_ITEM_ROW(&aw_state,i);if(r->value>0){(*kinds)++;*sum+=r->hash*2654435761U+1U;}}
}
static void inventory_seen(void){
    memcpy(inventory->seen_worn,aw_state.inventory.equipped,sizeof(inventory->seen_worn));
    inventory_kinds(&inventory->seen_kinds,&inventory->seen_kinds_sum);
}
static int inventory_focus(void){
    return inventory->count?inventory->keys[inventory->rows[inventory->selected]].state_row:-1;
}
/* AW_ITEM rows keep their identity when a stack changes. Keep the selection
 * and its position in the visible page whenever the item is still listed. */
static void inventory_restore(int state_row,int offset){
    int i;
    for(i=0;i<inventory->count && state_row>=0;i++)
        if(inventory->keys[inventory->rows[i]].state_row==state_row){
            inventory->selected=i;
            inventory->top=minmax(i-offset,0,inventory->count>INV_VISIBLE?inventory->count-INV_VISIBLE:0);
            break;
        }
}
static void inventory_resort(void){
    int keep=inventory_focus(),offset=inventory->selected-inventory->top;
    inventory_filter();
    inventory_restore(keep,offset);
    inventory->held_row=-1;
    if(inventory->message_row>=0)inventory->message[0]=0;
}
/* every frame the window is open: a worn set changed elsewhere renders the picture and the armour rating again (the
 * list's marks are read at each draw), a carried kind gained or lost elsewhere reads the list again. OpenMW redraws
 * its preview and list on any change of the container store (mwgui/inventorywindow.cpp updateItemView and
 * dirtyPreview, called by the InventoryStore listener); the original's window follows the same. */
static void inventory_watch(void){
    uint32_t kinds,sum;
    if(memcmp(inventory->seen_worn,aw_state.inventory.equipped,sizeof(inventory->seen_worn))){
        memcpy(inventory->seen_worn,aw_state.inventory.equipped,sizeof(inventory->seen_worn));
        inventory->preview_state=0;inventory->armor_state=0;
    }
    inventory_kinds(&kinds,&sum);
    if(kinds!=inventory->seen_kinds || sum!=inventory->seen_kinds_sum)inventory_refresh();
    else if(inventory->sort==3){
        int i,total=AW_ItemCount(&aw_state);
        for(i=0;i<inventory->nkeys;i++){
            const inv_key_t *k=&inventory->keys[i];
            if(k->state_row>=total){inventory_refresh();break;}
            if(k->count!=AW_ITEM_ROW(&aw_state,k->state_row)->value){inventory_resort();break;}
        }
    }
}
static void inventory_refresh(void){
    int i,keep,offset,kinds=AW_ItemCount(&aw_state);aw_inventory_item_t item;
    if(!inventory)return;
    keep=inventory_focus();offset=inventory->selected-inventory->top;
    free(inventory->keys);free(inventory->rows);inventory->keys=NULL;inventory->rows=NULL;inventory->nkeys=0;
    inventory->count=0;inventory->page_first=-1;inventory->one_row=-1;
    if(kinds>0){
        inventory->keys=(inv_key_t *)AW_TryMalloc(sizeof(inv_key_t)*kinds);
        inventory->rows=(int *)AW_TryMalloc(sizeof(int)*kinds);
        if(!inventory->keys || !inventory->rows){
            free(inventory->keys);free(inventory->rows);inventory->keys=NULL;inventory->rows=NULL;
            strcpy(inventory->message,"Inventory: not enough memory for the list.");kinds=0;
            inventory->message_row=-1;inventory->message_until=1e30;
        }
    }
    /* the engine: every kind's record at once (one pass over the item file for more than 8 kinds, keeping each
     * kind's file row for the page reads; one search per kind opened the window with 400 kinds in 7 to 13 s); the
     * fixtures: one read per kind */
    if(kinds>0 && aw_inventory_carried && aw_inventory_carried(inventory_key_row,NULL)>=0){}
    else{
        inventory->nkeys=0;
        AW_InventoryBatchBegin();   /* the reads below share one open of the item file */
        for(i=0;i<kinds;i++){
            if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
            inventory_key_row(NULL,i,inventory_read(i,&item)?&item:NULL,-1);
        }
        AW_InventoryBatchEnd();
    }
    inventory_filter();
    inventory_restore(keep,offset);
    inventory_seen();
}
/* DBG-WINDOW-TARGETS-73: the list's layout generation, for a scripted click (dbg invrows): it moves whenever what row
 * stands where may have changed (a read or filter of the list, a scroll, the category, the sort), so a click aimed at
 * rows read before it is refused and the rows read again. Never reset: a read from before a close and reopen shows too.
 * DEBUG COSTS NOTHING BY DEFAULT (DEBUG-ZERO-COST-DEFAULT-73): worked out only when dbg invrows reads it (against what
 * the last read saw), never in the frame; play pays one counter step per filter of the list (an event, not a frame). */
static unsigned long inv_gen,inv_filters,inv_seen_filters;
static int inv_seen_top=-1,inv_seen_count=-1,inv_seen_category=-1,inv_seen_sort=-1;
static void inventory_layout(void){
    if(inventory->top==inv_seen_top && inventory->count==inv_seen_count && inventory->category==inv_seen_category &&
       inventory_sort_stamp()==inv_seen_sort && inv_filters==inv_seen_filters)return;
    inv_gen++;inv_seen_top=inventory->top;inv_seen_count=inventory->count;inv_seen_category=inventory->category;
    inv_seen_sort=inventory_sort_stamp();inv_seen_filters=inv_filters;
}
/* the category's rows of the keys, sorted (Tab, the sort key and the category tabs: no record read again) */
static void inventory_filter(void){
    int i,n;
    if(!inventory)return;
    inv_filters++;   /* DBG-WINDOW-TARGETS-73: the rows may stand elsewhere now */
    inventory->page_first=-1;inventory->one_row=-1;
    for(i=n=0;i<inventory->nkeys;i++)
        if(!inventory->category || inventory->keys[i].category==inventory->category)inventory->rows[n++]=i;
    inventory_sort_mode=inventory->sort;
    if(inventory_sort_mode==3){
        int total=AW_ItemCount(&aw_state);
        for(i=0;i<inventory->nkeys;i++){
            inv_key_t *k=&inventory->keys[i];
            k->count=k->state_row<total?AW_ITEM_ROW(&aw_state,k->state_row)->value:0;
        }
    }
    if(n>1)qsort(inventory->rows,n,sizeof(int),inventory_order);
    inventory->count=n;
    inventory->selected=minmax(inventory->selected,0,n?n-1:0);
    inventory->top=minmax(inventory->top,0,n>INV_VISIBLE?n-INV_VISIBLE:0);
    for(i=0;i<INV_VISIBLE;i++)inventory->icon_row[i]=-1;
    inventory->click_row=-1;   /* INVENTORY-DOUBLECLICK-62: the rows may have moved: a new click starts again */
}
/* the record of list row ROW: from the page (the rows in view and a page either side, read again when the view has
 * left it), else read into the one spare */
static aw_inventory_item_t *inventory_item(int row,int *known){
    int i,first;
    if(!inventory || row<0 || row>=inventory->count)return NULL;
    first=inventory->top-INV_VISIBLE;if(first<0)first=0;
    if(inventory->page_first<0 || inventory->top<inventory->page_first ||
       inventory->top+INV_VISIBLE>inventory->page_first+INV_PAGE){   /* the view left the page */
        AW_InventoryBatchBegin();
        for(i=0;i<INV_PAGE && first+i<inventory->count;i++)
            inventory->page_known[i]=(unsigned char)inventory_read_key(&inventory->keys[inventory->rows[first+i]],&inventory->page[i]);
        AW_InventoryBatchEnd();
        inventory->page_first=first;
    }
    if(row>=inventory->page_first && row<inventory->page_first+INV_PAGE){
        if(known)*known=inventory->page_known[row-inventory->page_first];
        return &inventory->page[row-inventory->page_first];
    }
    if(inventory->one_row!=row){inventory_read_key(&inventory->keys[inventory->rows[row]],&inventory->one);inventory->one_row=row;}
    if(known)*known=inventory->keys[inventory->rows[row]].known;
    return &inventory->one;
}
static aw_inventory_item_t *inventory_selected(void){
    return inventory && inventory->count?inventory_item(inventory->selected,NULL):NULL;
}
/* EQUIP-ACTION-REGRESSION-62: the actions come from the item's class, read from its record (the catalogue's flag 1:
 * weapons, armour, clothing, rings and amulets, carried lights), as in the original: such an item always offers Equip
 * (Unequip when worn). Whether it can be put on now (one of it, its condition, the hands free) is decided when the
 * action is taken, with a message, never by hiding the action (the census dagger showed no action at all). */
static int inventory_equippable(const aw_inventory_item_t *item){
    return item && (item->flags&AW_INV_EQUIP)!=0;
}
/* ALCHEMY-61 (aw_inventory.h; aw_alchemy.c sets them, NULL in the fixtures): a potion drunk, an ingredient eaten, an
 * apparatus opening the alchemy window */
int (*aw_worldui_use)(const aw_inventory_item_t *it);
void (*aw_worldui_alchemy_open)(void);
/* MWSCRIPT-GAP-FUNCTIONS-62 (aw_mwhost.c sets it, NULL in the fixtures): the item's script around its equipping:
 * phase 0 before (1: its PCSkipEquip takes it, nothing is worn), phase 1 after it was worn (OnPCEquip set) */
int (*aw_worldui_equip_script)(const aw_inventory_item_t *it,int phase);
static int inventory_usable(const aw_inventory_item_t *item){return item && aw_worldui_use && AW_INV_USABLE_KIND(item);}
/* EQUIP-ACTION-REGRESSION-62 (item classes): a book or scroll offers Read (OpenMW mwclass/book.cpp: ActionRead) */
int (*aw_worldui_read)(const char *id);
int (*aw_worldui_in_combat)(void);   /* BOOK-READ-IN-COMBAT-70 (aw_inventory.h) */
/* SOUND PARITY (DBG-WINDOW-TARGETS-73, aw_inventory.h): the window's sounds by their SOUN id. The last one asked, what
 * became of it and how many were asked, for dbg invrows (a scripted check reads that the action asked for its sound).
 * DEBUG COSTS NOTHING BY DEFAULT: three stores per sound asked (an action, never a frame), the id kept as its pointer
 * (every id is a constant: aw_inventory.c's table or a literal here): a pointer, an int and a counter, 12 bytes on
 * the Amiga. */
int (*aw_worldui_sound)(const char *id);
static const char *inv_sound_last;static int inv_sound_played=-1;static unsigned long inv_sounds_asked;
/* the menus' click sound switch (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73): off, "Menu Click" is asked
 * and not played (the report says so); every other sound plays as before */
int AW_UIClickSound(void);
static void inventory_sound(const char *id){
    if(!id)return;
    inv_sound_last=id;inv_sounds_asked++;
    if(!strcmp(id,"Menu Click") && !AW_UIClickSound()){inv_sound_played=-2;return;}
    inv_sound_played=aw_worldui_sound?aw_worldui_sound(id):-1;
}
/* the game's own lines by key (aw_levelup.c AW_LevelupGameText; NULL in the fixtures) */
int (*aw_worldui_game_text)(const char *key,char *out,int size);
static int inventory_readable(const aw_inventory_item_t *item){return item && aw_worldui_read && item->category==AW_INV_BOOK;}
static int inventory_droppable(const aw_inventory_item_t *item){
    return item && (item->flags&AW_INV_DROP) &&
        (!AW_InventoryEquipped(&aw_state,item->id) || inventory_equippable(item));
}
/* SCROLL-CAST-64 (aw_inventory.h): a Cast Once item's Use (aw_cast.c sets it; NULL in the fixtures) */
int (*aw_worldui_cast)(const aw_inventory_item_t *it);
/* INVENTORY-EQUIP-HINTS-67: the item's one action (aw_inventory.c AW_InventoryItemAction, by its kind), and the
 * inventory_action code that does it here (0 when this window cannot do it: no reader, no alchemy, no casting) */
static int inventory_act(const aw_inventory_item_t *item){
    return item?AW_InventoryItemAction(item,AW_InventoryEquipped(&aw_state,item->id)>0):AW_INV_ACT_NONE;
}
/* GEAR-DURABILITY-REPAIR-PLAY-73 (aw_inventory.c): the action's words for this item ("Use to repair items");
 * INVENTORY-APPARATUS-ALCHEMY-WORD-74: an alchemy row's ("Drink", "Eat", "Alchemy") and the word of what its use did
 * ("Drank", "Ate"), the window's one word table */
const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action);
const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it);
static int inventory_castable(const aw_inventory_item_t *item){
    return aw_worldui_cast && inventory_act(item)==AW_INV_ACT_CAST;
}
static int inventory_primary(const aw_inventory_item_t *item){
    switch(inventory_act(item)){
    case AW_INV_ACT_EQUIP:case AW_INV_ACT_UNEQUIP:return 1;
    case AW_INV_ACT_USE:return inventory_usable(item)?3:0;
    case AW_INV_ACT_CAST:return inventory_castable(item)?5:0;
    case AW_INV_ACT_READ:return inventory_readable(item)?4:0;
    }
    return 0;
}
#define INV_MESSAGE_SECONDS 4.0
/* an action's result line: for the selected row, a few seconds (the row's hint comes back after it) */
static void inventory_said(void){
    inventory->message_row=inventory->selected;inventory->message_until=Sys_FloatTime()+INV_MESSAGE_SECONDS;
}
static const char *inventory_message(void){
    if(!inventory->message[0] || Sys_FloatTime()>=inventory->message_until ||
       (inventory->message_row>=0 && inventory->message_row!=inventory->selected))return NULL;
    return inventory->message;
}
/* INVENTORY-ITEM-INFO-67 (aw_iteminfo.h): the sources of what the box shows beyond the catalogue row (NULL in the
 * fixtures) and the information key, bindable and saved like the use and drop keys (OPENING-TUTORIAL-KEYS-65): P, in
 * both styles (in style 1 I closes the window; in style 2 I opens the box too, below) */
int (*aw_worldui_condition)(const char *id,float *condition);
int (*aw_worldui_enchant_lines)(const aw_inventory_item_t *it,char *out,int size,short *effects,int max);
int (*aw_worldui_effect_icons)(const short *effects,int n,unsigned char (*out)[AW_ITEMINFO_FX_PIXELS],unsigned char *ok);
int (*aw_worldui_alchemy_lines)(const aw_inventory_item_t *it,char *out,int size);
int (*aw_worldui_soul_lines)(const aw_inventory_item_t *it,char *out,int size);   /* ENCHANTING-61 */
char *(*aw_worldui_book_text)(const char *id);
int (*aw_worldui_item_picture)(const char *id,int *w,int *h,unsigned char *pixels,int max);
int (*aw_worldui_player_skill)(int which);
cvar_t aw_key_inv_info={"aw_key_inv_info","P",true};
/* INVENTORY-ITEM-INFO-STYLE2-66: the inventory's style, saved (dbg ui invstyle): 2, the default, the window as the
 * maintainer asked for it (13 November 2026) and as OpenMW plays the original's: the item's information shown while the
 * pointer rests on its row (the tip, INVENTORY-HOVER-NO-ITEM-INFO-73), the inventory's own key (I, or the key bound to
 * aw_inventory) on an item opens its information box, and Q (aw_key_inv_close, bindable and saved like the window's
 * other keys) or Esc goes back to the game; 1, the window as before: no tip, I or Esc closes it. P opens the box in
 * both. Cost: two console variables; the tip only while it is shown (aw_iteminfo.h THE TIP). */
cvar_t aw_inventory_style={"aw_inventory_style","2",true};
cvar_t aw_key_inv_close={"aw_key_inv_close","Q",true};
/* Only the display changes. A theft can outlast the stack in hand. */
static cvar_t aw_stolenhint={"aw_stolenhint","1",true};
static int inventory_stolen(const char *id,long carried){
    int n;
    if(!aw_stolenhint.value || !aw_ledger_on || !aw_ledger.stolen_count || carried<=0)return 0;
    n=AW_LedgerStolenCount(&aw_ledger,id,NULL,0);
    return n>carried?(int)carried:n;
}
static int inventory_style2(void){return (int)aw_inventory_style.value!=1;}
#define INV_INFO_MAGIC 1024
/* what the box and the tip show beyond the catalogue row, read once when either is made: how many are carried, the
 * condition and charge now, the player's skill of an armour piece's class, the effect lines and an enchantment's
 * effect icons (ITEM-INFO-PICTURE-ENCHANT-ICONS-72), and for the box (BOX 1) the picture (a made item's base item's, as
 * its row) and a book's text; inventory_extras_free frees it all once the box or the tip has copied what it shows.
 * INV_EXTRA_READS counts the reads of the game's files among them (the effect lines, the icons, the picture, the text;
 * the condition and the skill are in memory): the tip's cost per row, printed by dbg invrows. */
typedef struct {
    aw_iteminfo_extra_t x;char *magic,*body;unsigned char *picture,*icons;
    unsigned char icon_ok[AW_ITEMINFO_EFFECTS];short effect[AW_ITEMINFO_EFFECTS];
} inv_extras_t;
static unsigned long inv_extra_reads;
static void inventory_extras(const aw_inventory_item_t *item,inv_extras_t *e,int box){
    aw_iteminfo_extra_t *x=&e->x;
    memset(e,0,sizeof(*e));
    x->count=(int)AW_StateGet(&aw_state,AW_ITEM,item->id);
    x->stolen=inventory_stolen(item->id,x->count);
    if(aw_worldui_condition)x->condition_known=aw_worldui_condition(item->id,&x->condition);
    if(item->category==AW_INV_ARMOUR && item->shield_class>=0 && item->shield_class<=2 && aw_worldui_player_skill){
        static const int class_skill[3]={AW_SK_LIGHT,AW_SK_MEDIUM,AW_SK_HEAVY};
        x->skill=aw_worldui_player_skill(class_skill[item->shield_class]);x->skill_known=x->skill>=0;
    }
    if(box && aw_worldui_item_picture &&
       (e->picture=(unsigned char *)AW_TryMalloc(AW_ITEMINFO_PICTURE*AW_ITEMINFO_PICTURE))!=NULL){
        inv_extra_reads++;
        if(aw_worldui_item_picture(aw_worldui_icon_id?aw_worldui_icon_id(item->id):item->id,&x->picture_w,&x->picture_h,
                                   e->picture,AW_ITEMINFO_PICTURE))x->picture=e->picture;
    }
    if(item->enchant_kind!=AW_ENCH_NONE && item->charge_max>0){x->charge_known=1;x->charge=AW_MagicCharge(&aw_state,item);}
    if((aw_worldui_enchant_lines || aw_worldui_alchemy_lines || aw_worldui_soul_lines) &&
       (e->magic=(char *)AW_TryMalloc(INV_INFO_MAGIC))!=NULL){
        e->magic[0]=0;
        if(item->enchant_kind!=AW_ENCH_NONE && aw_worldui_enchant_lines){
            inv_extra_reads++;x->effects=aw_worldui_enchant_lines(item,e->magic,INV_INFO_MAGIC,e->effect,AW_ITEMINFO_EFFECTS);}
        else if((item->flags&AW_INV_ALCHEMY) && aw_worldui_alchemy_lines){
            inv_extra_reads++;aw_worldui_alchemy_lines(item,e->magic,INV_INFO_MAGIC);}
        else if(aw_worldui_soul_lines){inv_extra_reads++;aw_worldui_soul_lines(item,e->magic,INV_INFO_MAGIC);}   /* a soul gem's souls */
        x->magic=e->magic;
    }
    /* the effects' icons, the character windows' own, in one read of the effect file */
    if(x->effects>AW_ITEMINFO_EFFECTS)x->effects=AW_ITEMINFO_EFFECTS;
    if(x->effects>0 && aw_worldui_effect_icons &&
       (e->icons=(unsigned char *)AW_TryMalloc((unsigned long)x->effects*AW_ITEMINFO_FX_PIXELS))!=NULL){
        inv_extra_reads++;
        aw_worldui_effect_icons(e->effect,x->effects,(unsigned char (*)[AW_ITEMINFO_FX_PIXELS])e->icons,e->icon_ok);
        x->effect_icon=e->icons;x->effect_ok=e->icon_ok;
    }
    if(box && item->category==AW_INV_BOOK && aw_worldui_book_text){inv_extra_reads++;x->body=e->body=aw_worldui_book_text(item->id);}
}
static void inventory_extras_free(inv_extras_t *e){free(e->magic);free(e->body);free(e->picture);free(e->icons);}
/* the box for the selected item: what inventory_extras reads, and its action's word; the box copies what it shows */
static void inventory_info_open(void){
    aw_inventory_item_t *item=inventory_selected();inv_extras_t e;
    const char *word;int act;
    if(!item || inventory->info)return;
    inventory_extras(item,&e,1);
    act=inventory_act(item);word=inventory_primary(item)?AW_InventoryItemActionWord(item,act):NULL;
    inventory->info=AW_ItemInfoOpen(item,&e.x,word);
    inventory_extras_free(&e);
    if(!inventory->info){strcpy(inventory->message,"Not enough memory for the item's information.");inventory_said();}
    inventory->context=0;
}
static void inventory_info_close(void){AW_ItemInfoClose(inventory->info);inventory->info=NULL;drag=0;}
/* INVENTORY-USE-NO-RESULT-NOTICE-72: ONE RULE FOR AN ITEM'S ACTION, however it is started (the use key E or Enter as
 * bound, the double-click on a row, the right button's menu, the information box's button): inventory_action does it
 * at once on one item, and what it did is said in the short notice box over the list for 3 s, the box the double-click's
 * equip had since INVENTORY-DOUBLECLICK-62: "Drank <name>", "Ate <name>", "Equipped <name>", "Unequipped <name>", or a
 * refusal's own line ("Cannot use this item now.", the equip refusal's line, the game's line for a book in a fight).
 * Before, E on a potion drank it with nothing on screen, the double-click asked first in the count box, and E's equip
 * said only "Equipment updated." in the line above the key line. Several of a stack: the right button's "Drink..." /
 * "Eat..." opens the count box, whose OK says "Drank 3 <name>". The game data has no line of its own for drinking or
 * eating (OpenMW defaultgmsts.cpp: sUse only; mwgui/inventorywindow.cpp useItem shows nothing); a drop still says its
 * result in the line above the key line. */
static void inventory_text(int x,int y,int width,int height,const char *value,int color);
/* PROMPT-KEYS-BOUND-75: a window's close words, "<the key bound to COMMAND>/Esc close" as the controls menu names the
 * key ("I/Esc close"; "Esc close" with none bound), into OUT; the window takes that key too (AW_TextKeyIs) */
static const char *close_words(const char *command,char *out,int size){
    char key[16];
    if(AW_TextKeyLabel(command,key,sizeof(key)))Q_snprintf(out,(size_t)size,"%s/Esc close",key);
    else Q_snprintf(out,(size_t)size,"Esc close");
    return out;
}
static int inventory_consumable(const aw_inventory_item_t *item){
    /* a potion or an ingredient (an apparatus and, REPAIR-WITH-TOOLS-70, a repair tool open their window instead) */
    return inventory_usable(item) && (item->alchemy_kind==AW_ALCHEMY_POTION || item->alchemy_kind==AW_ALCHEMY_INGREDIENT);
}
static void inventory_notice(const char *text){
    Q_strcpy_bounded(inventory->notice,text,sizeof(inventory->notice));
    inventory->notice_until=Sys_FloatTime()+INV_NOTICE_SECONDS;
}
/* the one result path: LINE in the notice box; a row's older line above the key line gives way (the window's own
 * faults, row -1, stay) */
static void inventory_result(const char *line){
    if(inventory->message_row>=0)inventory->message[0]=0;
    inventory_notice(line);
}
/* "Drank <name>", "Drank 3 <name>" */
static void inventory_did(const char *verb,int count,const char *name){
    char line[sizeof(inventory->notice)];
    if(count>1)Q_snprintf(line,sizeof(line),"%s %d %s",verb,count,name);
    else Q_snprintf(line,sizeof(line),"%s %s",verb,name);
    inventory_result(line);
}
/* the count box's question ("Drink", "Eat") and the result's word ("Drank", "Ate"), from the window's one word table
 * (aw_inventory.c AW_InventoryItemActionWord, AW_InventoryItemDoneWord; INVENTORY-APPARATUS-ALCHEMY-WORD-74: this
 * function had a table of its own) */
static const char *inventory_use_verb(const aw_inventory_item_t *it,int past){
    return past?AW_InventoryItemDoneWord(it):AW_InventoryItemActionWord(it,AW_INV_ACT_USE);
}
static void count_box_close(void){count_box.open=count_box.drag=0;}
static void count_box_open(const char *question,int max,void (*ok)(int count)){
    memset(&count_box,0,sizeof(count_box));count_over=0;
    Q_strcpy_bounded(count_box.question,question,sizeof(count_box.question));
    count_box.open=1;count_box.max=max<1?1:max;count_box.count=1;count_box.fresh=1;count_box.ok=ok;
}
static void inventory_confirm_ok(int count);
static void inventory_confirm_open(const aw_inventory_item_t *item){
    int have=AW_StateGet(&aw_state,AW_ITEM,item->id);char question[96];
    if(have<1)return;
    inventory->confirm_item=*item;
    Q_snprintf(question,sizeof(question),"%s %s?",inventory_use_verb(item,0),item->name[0]?item->name:item->id);
    count_box_open(question,have,inventory_confirm_ok);
    inventory->context=0;inventory->notice_until=0;
}
/* ALCHEMY-NAME-AND-REPEAT-74 (aw_statswin.h): the count box over the open panel: QUESTION, 1 to MAX; OK calls OK with
 * the count. 0 (nothing opens) without a panel, a callback or a choice to make (MAX below 2). */
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count)){
    if(modal!=4 || !panel_draw || !ok || max<2 || !question)return 0;
    count_box_open(question,max,ok);
    return 1;
}
/* BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the same box laid out as the original's count dialog (OpenMW 0.53
 * files/data/mygui/openmw_count_window.layout and mwgui/countdialog.cpp openCountDialog): LABEL, the game's question,
 * centred on the first line; ITEM, the thing's name, on the second, where the plain box says "How many? 1 to N"; then
 * the number, the slider and the buttons as before */
int AW_WorldUICountBoxAsk(const char *label,const char *item,int max,void (*ok)(int count)){
    if(!label || !label[0] || !AW_WorldUICountBox(item,max,ok))return 0;
    Q_strcpy_bounded(count_box.label,label,sizeof(count_box.label));
    return 1;
}
int AW_WorldUICountBoxOpen(void){return count_box.open;}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76 (aw_statswin.h): the same box over the loot window (aw_cstrip.c), which is no window of
 * this file: it opens only while none of them is (MODAL 0), so a window's own box and this one never meet. The strip
 * hands it its keys and its pointer (the box reads this file's pointer: it is lent for the call and given back, so an
 * open window's pointer never moves) and draws it last. The count starts at the whole stack, as the original's count
 * dialog does (OpenMW 0.51 mwgui/countdialog.cpp openCountDialog: the slider at its maximum); OK, Cancel, the slider,
 * the arrows, the page keys, Home, End and the typed number are the box's own (count_box_key). */
static void count_box_key(int key);
static void count_box_draw(int gold,int muted);
static void count_over_call(int key,int x,int y,int held,int keyed){
    int was_x=mouse_x,was_y=mouse_y,was_drag=drag;
    mouse_x=minmax(x,0,319);mouse_y=minmax(y,0,199);
    if(keyed){if(key==K_ESCAPE)count_box_close();else count_box_key(key);}
    else if(!held)count_box.drag=0;
    else if(count_box.drag)count_box.count=AW_InventorySliderCount(mouse_x,INV_CONFIRM_RAIL_X,INV_CONFIRM_RAIL_W,count_box.max);
    mouse_x=was_x;mouse_y=was_y;drag=was_drag;   /* the box's slider hold is its own (count_box.drag) */
    if(!count_box.open)count_over=0;
}
static int count_over_open(void){return count_over && count_box.open && !modal;}
int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count)){
    if(modal || !ok || max<2 || !item)return 0;
    count_box_open(item,max,ok);
    if(label && label[0])Q_strcpy_bounded(count_box.label,label,sizeof(count_box.label));
    count_box.count=max;count_over=1;
    return 1;
}
int AW_WorldUICountBoxOverKey(int key,int x,int y){
    if(!count_over_open())return 0;
    count_over_call(key,x,y,0,1);
    return 1;
}
void AW_WorldUICountBoxOverPointer(int x,int y,int held){
    if(count_over_open())count_over_call(0,x,y,held,0);
}
int AW_WorldUICountBoxOverDraw(void){
    if(!count_over_open())return 0;
    count_box_draw(AW_UIColor(223,199,144),AW_UIColor(150,135,104));
    return 1;
}
int AW_WorldUICountBoxOverCount(void){return count_over_open()?count_box.count:0;}
void AW_WorldUICountBoxOverClose(void){if(count_over){count_over=0;if(!modal)count_box_close();}}
const char *AW_InventoryBoundLine(const char *id);   /* aw_inventory.c: a bound item's refusal line, NULL else */
static void inventory_action(int action){
    aw_inventory_item_t *item=inventory_selected();int ok=0;const char *bound;
    char name[sizeof(item->name)],line[sizeof(inventory->message)];
    if(!item)return;
    Q_strcpy_bounded(name,item->name[0]?item->name:item->id,sizeof(name));   /* the list may be read again below */
    if(action==5 && inventory_castable(item)){
        /* SCROLL-CAST-64: E/Use casts a Cast Once item (the maintainer's decision of 18 November 2026; the original
         * casts it from the magic menu, which stays: Magic Items). The window closes first so the spell is seen; the
         * cast says its own refusal. */
        aw_inventory_item_t cast=*item;
        /* SCRIPTED-ITEMS-IN-PLAY-70: its script first, as a book's Read below (the Scroll of the Wolf Ender's cure) */
        if(aw_worldui_equip_script && aw_worldui_equip_script(item,AW_EQUIP_SCRIPT_BOOK)){
            inventory->message[0]=0;inventory->context=0;inventory_refresh();return;}
        close_panel();
        aw_worldui_cast(&cast);
        return;
    }
    if(action==6){inventory_info_open();return;}   /* INVENTORY-ITEM-INFO-67: the right button's Info */
    /* INVENTORY-USE-NO-RESULT-NOTICE-72: the right button's "Drink..." / "Eat...": how many, in the count box */
    if(action==7){if(inventory_consumable(item))inventory_confirm_open(item);return;}
    inventory->preview_state=0;   /* equipment may change: one new still picture */
    inventory->armor_state=0;     /* and the armour rating again */
    if(action==1 && inventory_equippable(item)){
        /* SOUND PARITY (DBG-WINDOW-TARGETS-73): put on, the item's up sound (OpenMW 0.51 ActionEquip with
         * setSound(getUpSoundId): mwclass/weapon.cpp 311-313, armor.cpp 402-404, clothing.cpp 233-235, light.cpp
         * 196-198, lockpick.cpp 130-132, probe.cpp 129-131); taken off, its down sound (mwgui/inventorywindow.cpp
         * equipItem 467-484, the one-step use of a worn item: the drop back into the list, draganddrop.cpp 100-105).
         * None on a refusal or when its script takes the equipping (useItem 610-622, 679: no sound without the equip). */
        int worn=AW_InventoryEquipped(&aw_state,item->id);const char *sound=AW_InventoryItemSound(item,!worn);
        if(!worn && !AW_InventoryCanEquip(item)){
            /* the original's own line when it has one (a beast race: sNotifyMessage13/14/15) */
            const char *key=AW_InventoryEquipRefusal();
            if(!key || !aw_worldui_game_text || !aw_worldui_game_text(key,line,sizeof(line)))
                strcpy(line,"This item cannot be equipped now.");
            inventory->context=0;inventory_refresh();inventory_result(line);return;
        }
        AW_CombatEquipmentStore();
        if(worn){
            ok=AW_InventoryUnequip(&aw_state,item->id);
            if(ok && aw_worldui_equip_script)aw_worldui_equip_script(item,2);   /* taken off: OnPCEquip 0 */
        }else if(aw_worldui_equip_script && aw_worldui_equip_script(item,0)){
            /* its script took the equipping (PCSkipEquip): nothing is worn, the script says what happens */
            inventory->message[0]=0;inventory->context=0;inventory_refresh();return;
        }else{
            ok=AW_InventoryEquip(&aw_state,item);
            if(ok && aw_worldui_equip_script)aw_worldui_equip_script(item,1);
        }
        if(ok){AW_CombatEquipmentChanged();inventory_sound(sound);inventory_did(worn?"Unequipped":"Equipped",1,name);}
        else inventory_result(worn?"Cannot unequip this item.":"Cannot equip this item.");
    }else if(action==3 && inventory_usable(item)){
        /* ALCHEMY-61: a potion drunk, an ingredient eaten (aw_alchemy.c), an apparatus opens the alchemy window once
         * this window has closed (OpenMW mwclass/apparatus.cpp use: ActionAlchemy) */
        const char *verb=inventory_use_verb(item,1);
        ok=aw_worldui_use(item);
        if(ok==2){close_panel();if(aw_worldui_alchemy_open)aw_worldui_alchemy_open();return;}
        if(!ok)inventory_result("Cannot use this item now.");
        else inventory_did(verb,1,name);
    }else if(action==4 && inventory_readable(item)){
        char id[sizeof(item->id)];strcpy(id,item->id);
        /* SCRIPTED-ITEMS-IN-PLAY-70: the book's script first (OpenMW 0.53 mwgui/inventorywindow.cpp useItem): its
         * PCSkipEquip takes the use and the window stays (the sealed papers ask about their seal); else it is read,
         * its OnPCEquip 0 and its PCSkipEquip 1 (the 3E 426 books, Sovngarde) */
        if(aw_worldui_equip_script && aw_worldui_equip_script(item,AW_EQUIP_SCRIPT_BOOK)){
            inventory->message[0]=0;inventory->context=0;inventory_refresh();return;}
        /* BOOK-READ-IN-COMBAT-70 (OpenMW 0.53 mwworld/actionread.cpp 30-38, reached after the item's script as
         * mwgui/inventorywindow.cpp useItem 610-679): a carried book is not read in a fight; the game's line, nothing
         * opens, the window stays */
        if(aw_worldui_in_combat && aw_worldui_in_combat()){
            if(!aw_worldui_game_text || !aw_worldui_game_text("sInventoryMessage4",line,sizeof(line)))
                strcpy(line,"You cannot read during battle.");
            inventory->context=0;inventory_refresh();inventory_result(line);return;
        }
        close_panel();
        if(!aw_worldui_read(id))Con_Printf("%s cannot be read.\n",id);
        return;
    }else if(action==2 && inventory_droppable(item)){
        /* DROP-PLAYS-USE-SOUND-78: the bottle noise can read as drinking
         * even on its own. A potion or ingredient leaves the inventory
         * silently on a world drop. Keep the put-down cue for other items.
         * Read the category before placement can move the selected item.
         * A refused placement keeps the item and makes no item sound.
         * The button click and actual use sounds stay separate. */
        const char *down=(item->category==AW_INV_POTION || item->category==AW_INV_INGREDIENT)
                         ?NULL:AW_InventoryItemSound(item,0);
        ok=AW_InventoryDropHere(item,1);
        if(ok)inventory_sound(down);
        /* DROP-REFUSED-CENSUS-ROOM-67: the refusal's reason (which check, "kept.") only with the debug HUD on (dbg all);
         * the player reads a plain line (the console's aw_inventory drop always prints the reason); a bound item's
         * refusal is the original's own line (MAGIC-BOUND-ITEMS-NOT-GIVEN-72: sBarterDialog12) */
        if(!ok && (bound=AW_InventoryBoundLine(item->id))!=NULL)
            Q_strcpy_bounded(inventory->message,bound,sizeof(inventory->message));
        else if(ok)Q_snprintf(inventory->message,sizeof(inventory->message),"Dropped %s.",name);   /* DROP-NAME-ONLY-BOX-78 */
        else strcpy(inventory->message,AW_DebugOverlaysEnabled()?AW_InventoryDropReason():
                    "This item cannot be dropped here.");
    }
    inventory->context=0;inventory_refresh();inventory_said();
}
/* INVENTORY-USE-NO-RESULT-NOTICE-72: the selected item's one action (its kind's, aw_inventory.c AW_InventoryItemAction),
 * the one call for the use key, the double-click and the information box's button */
static void inventory_use_selected(void){
    int a=inventory_primary(inventory_selected());
    if(a)inventory_action(a);
}
/* OK: the count, one use after the other (OpenMW drinks a dragged stack one potion per use), stopping at the first
 * refusal; the notice says how many ("Drank 3 <name>", "Drank <name>" for one); the list and the picture follow */
static void inventory_confirm_ok(int count){
    aw_inventory_item_t item;int n=count<1?1:count,used=0;char name[sizeof(item.name)];
    if(!inventory)return;
    item=inventory->confirm_item;
    inventory->preview_state=0;inventory->armor_state=0;
    Q_strcpy_bounded(name,item.name[0]?item.name:item.id,sizeof(name));
    while(used<n && AW_StateGet(&aw_state,AW_ITEM,item.id)>0 && aw_worldui_use && aw_worldui_use(&item)==1)used++;
    if(!used)inventory_result("Cannot use this item now.");
    else inventory_did(inventory_use_verb(&item,1),used,name);
    inventory_refresh();inventory_said();
}
/* the count box's OK: closed first, then its window's call with the count */
static void count_box_ok(void){
    void (*ok)(int count)=count_box.ok;int n=count_box.count<1?1:count_box.count;
    count_box_close();
    if(ok)ok(n);
}
static void count_box_key(int key){
    int max=count_box.max,count=count_box.count,stack=max>1;
    if(key==K_ENTER){count_box_ok();return;}
    if(key==K_MOUSE1){
        /* OK and Cancel are buttons: Menu Click on the press (OpenMW 0.51 mwinput/mousemanager.cpp 178-185) */
        if(mouse_y>=INV_CONFIRM_BUTTON_Y && mouse_y<INV_CONFIRM_BUTTON_Y+12){
            if(mouse_x>=INV_CONFIRM_OK_X && mouse_x<INV_CONFIRM_OK_X+INV_CONFIRM_BUTTON_W){
                inventory_sound("Menu Click");count_box_ok();return;}
            if(mouse_x>=INV_CONFIRM_CANCEL_X && mouse_x<INV_CONFIRM_CANCEL_X+INV_CONFIRM_BUTTON_W){
                inventory_sound("Menu Click");count_box_close();return;}
        }
        if(stack && mouse_y>=INV_CONFIRM_RAIL_Y-4 && mouse_y<INV_CONFIRM_RAIL_Y+8 &&
           mouse_x>=INV_CONFIRM_RAIL_X-2 && mouse_x<INV_CONFIRM_RAIL_X+INV_CONFIRM_RAIL_W+2){
            count_box.count=AW_InventorySliderCount(mouse_x,INV_CONFIRM_RAIL_X,INV_CONFIRM_RAIL_W,max);
            count_box.fresh=0;count_box.drag=1;drag=K_MOUSE1;
        }
        return;                                   /* the box holds the window until OK or Cancel */
    }
    if(!stack)return;
    if(key==K_RIGHTARROW || key==K_UPARROW || key==K_MWHEELUP)count++;
    else if(key==K_LEFTARROW || key==K_DOWNARROW || key==K_MWHEELDOWN)count--;
    else if(key==K_PGUP)count+=10;
    else if(key==K_PGDN)count-=10;
    else if(key==K_HOME)count=1;
    else if(key==K_END)count=max;
    else if((key>='0' && key<='9') || key==K_BACKSPACE){
        count_box.count=AW_InventoryCountType(count,count_box.fresh,key==K_BACKSPACE?'\b':key,max);
        count_box.fresh=0;return;
    }else return;
    count_box.count=minmax(count,1,max);count_box.fresh=0;
}
/* INVENTORY-DOUBLECLICK-62 (aw_inventory.h): a double-click on a row does what dropping the item on the character
 * picture does in the original and OpenMW 0.51 (inventorywindow.cpp onAvatarClicked, useItem). Since
 * INVENTORY-USE-NO-RESULT-NOTICE-72 it is the use key's action on that row, the same call: what can be worn goes on or
 * comes off, a potion is drunk and an ingredient eaten (one, at once: the count box no longer opens here), a book is
 * read, a Cast Once scroll cast, an apparatus or a repair tool opens its window; the notice box says what was done. */
static void inventory_double(int row){
    if(!inventory_item(row,NULL))return;
    inventory->selected=row;
    inventory_use_selected();
}
/* The right button's menu (INVENTORY-EQUIP-HINTS-67), one list for its drawing and its clicks: the item's action (a
 * potion's Drink, an ingredient's Eat, a piece of apparatus's Alchemy: the window's one word table,
 * INVENTORY-APPARATUS-ALCHEMY-WORD-74), for a stack of potions or ingredients "Drink..." / "Eat..." (the count box,
 * INVENTORY-USE-NO-RESULT-NOTICE-72), Read for any book or scroll (the original's ActionRead, kept beside a scroll's
 * cast), Drop one, Info. WHAT: the inventory_action codes, WORDS: the labels (the count entry's in a buffer of its own,
 * good until the next call); the number of entries. */
#define INV_MENU 5
static int inventory_menu(const aw_inventory_item_t *item,int what[INV_MENU],const char *words[INV_MENU]){
    static char count_word[32];
    int n=0,act=inventory_act(item),primary=inventory_primary(item);
    if(primary==3){what[n]=3;words[n++]=AW_InventoryItemActionWord(item,act);
                   if(inventory_consumable(item) && AW_StateGet(&aw_state,AW_ITEM,item->id)>1){
                       Q_snprintf(count_word,sizeof(count_word),"%s...",AW_InventoryItemActionWord(item,act));
                       what[n]=7;words[n++]=count_word;}}
    else if(primary==1 || primary==5){what[n]=primary;words[n++]=AW_InventoryItemActionWord(item,act);}
    if(inventory_readable(item)){what[n]=4;words[n++]="Read";}
    if(inventory_droppable(item)){what[n]=2;words[n++]="Drop one";}
    what[n]=6;words[n++]="Info";   /* INVENTORY-ITEM-INFO-67: the item information box (the original's sInfo) */
    return n;
}
static void count_box_draw(int gold,int muted){
    char line[128];int max=count_box.max,x,y=INV_CONFIRM_Y;
    AW_UIFill(INV_CONFIRM_X,y,INV_CONFIRM_W,INV_CONFIRM_H,AW_UIColor(10,9,7));AW_UIBox(INV_CONFIRM_X,y,INV_CONFIRM_W,INV_CONFIRM_H);
    if(count_box.label[0]){   /* BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the game's question centred, the name under it */
        int w=(int)strlen(count_box.label)*4;   /* the 3 x 5 glyphs' advance (inventory_text) */
        if(w>INV_CONFIRM_W-12)w=INV_CONFIRM_W-12;
        inventory_text(INV_CONFIRM_X+(INV_CONFIRM_W-w)/2,y+6,w,8,count_box.label,gold);
        inventory_text(INV_CONFIRM_X+6,y+16,INV_CONFIRM_W-12,8,count_box.question,gold);
    }else inventory_text(INV_CONFIRM_X+6,y+6,INV_CONFIRM_W-12,8,count_box.question,gold);
    if(max>1){
        if(!count_box.label[0]){
            Q_snprintf(line,sizeof(line),"How many? 1 to %d",max);
            inventory_text(INV_CONFIRM_X+6,y+16,INV_CONFIRM_W-12,8,line,muted);
        }
        AW_UIFill(INV_CONFIRM_X+6,y+26,48,10,AW_UIColor(29,23,17));
        if(count_box.count>0)Q_snprintf(line,sizeof(line),"%d_",count_box.count);else strcpy(line,"_");
        inventory_text(INV_CONFIRM_X+8,y+26,44,10,line,gold);
        Q_snprintf(line,sizeof(line),"of %d",max);inventory_text(INV_CONFIRM_X+58,y+26,60,10,line,muted);
        AW_UIFill(INV_CONFIRM_RAIL_X,INV_CONFIRM_RAIL_Y+1,INV_CONFIRM_RAIL_W,2,muted);
        x=AW_InventorySliderX(count_box.count<1?1:count_box.count,INV_CONFIRM_RAIL_X,INV_CONFIRM_RAIL_W,max);
        AW_UIFill(x-1,INV_CONFIRM_RAIL_Y-2,3,8,gold);
    }else inventory_text(INV_CONFIRM_X+6,y+20,INV_CONFIRM_W-12,8,"The last one.",muted);
    AW_UIFill(INV_CONFIRM_OK_X,INV_CONFIRM_BUTTON_Y,INV_CONFIRM_BUTTON_W,12,AW_UIColor(44,36,20));
    AW_UIFill(INV_CONFIRM_CANCEL_X,INV_CONFIRM_BUTTON_Y,INV_CONFIRM_BUTTON_W,12,AW_UIColor(44,36,20));
    inventory_text(INV_CONFIRM_OK_X+(INV_CONFIRM_BUTTON_W-8)/2,INV_CONFIRM_BUTTON_Y,12,12,"OK",gold);
    inventory_text(INV_CONFIRM_CANCEL_X+(INV_CONFIRM_BUTTON_W-24)/2,INV_CONFIRM_BUTTON_Y,28,12,"Cancel",gold);
}
static void inventory_notice_draw(int gold){
    int w;
    if(count_box.open || !inventory->notice[0] || Sys_FloatTime()>=inventory->notice_until)return;
    w=(int)strlen(inventory->notice)*4+12;if(w>164)w=164;if(w<60)w=60;
    AW_UIFill(224-w/2,94,w,16,AW_UIColor(10,9,7));AW_UIBox(224-w/2,94,w,16);
    inventory_text(224-w/2+6,94,w-12,16,inventory->notice,gold);
}
/* Use the same bounded scrollbar as the journal. Keep a visible selection so
 * Equip/Drop still act on a displayed row; scrolling never changes ownership. */
static int inventory_list_right(void){
    return inventory->count>INV_VISIBLE?INV_SCROLL_X-2:312;
}
/* INVENTORY-ROW-NO-HOVER-73: the list row under the pointer, found with the SAME test a left click on a row makes
 * (inventory_key K_MOUSE1), so the row that lights up is the row a click picks; -1 when none. WHY says why none: off
 * the list (beside it, above, below, past the last row) or a box over the window that takes the click first (the count
 * box, the information box, the right button's menu). */
static int inventory_hover(const char **why){
    const char *none=NULL;int row=-1;
    if(modal!=3 || !inventory)none="no inventory open";
    else if(count_box.open)none="count box open";
    else if(inventory->info)none="information box open";
    else if(inventory->context)none="menu open";
    else if(mouse_x<128 || mouse_x>=inventory_list_right() || mouse_y<INV_LIST_Y || mouse_y>=INV_LIST_Y+INV_VISIBLE*INV_ROW_H)
        none="off the list";
    else if((row=inventory->top+(mouse_y-INV_LIST_Y)/INV_ROW_H)>=inventory->count){none="past the last row";row=-1;}
    if(why)*why=none;
    return row;
}
/* The original's hover and pressed colours for text (Morrowind.ini [FontColor] color_normal_over 223,201,159 and
 * color_normal_pressed 243,237,221; OpenMW 0.51 openmw_text.skin.xml SandTextButton, the skin of its text lists:
 * highlighted = normal_over, pushed = normal_pressed). The game palette may hold no entry near them (DIALOGUE-HOVER-
 * COLOURS-MISSING-73, measured off the stills): each is stepped toward white until it is a different entry from the
 * colour under it (the row's own gold -> over -> pressed), so every state shows on the screen. */
static int inventory_lit(int below,int r,int g,int b){
    int t,c=AW_UIColor(r,g,b);
    for(t=1;c==below && t<=4;t++)c=AW_UIColor(r+(255-r)*t/4,g+(255-g)*t/4,b+(255-b)*t/4);
    return c;
}
static void inventory_scroll(int top){
    inventory->top=minmax(top,0,inventory->count>INV_VISIBLE?inventory->count-INV_VISIBLE:0);
    inventory->selected=minmax(inventory->selected,inventory->top,
        minmax(inventory->top+INV_VISIBLE-1,0,inventory->count?inventory->count-1:0));
    inventory->context=0;
}
/* OPENING-TUTORIAL-KEYS-65: the inventory window's own action keys, bindable and saved (the maintainer: the window's
 * keys too, so a hint names what the player bound): a list of key names, a letter or ENTER, TAB, SPACE, BACKSPACE, DEL.
 * The defaults are the keys of before (use/equip E and Enter, drop D). The hints read the same lists (aw_textdef.c
 * {key:winkey:...}). Sort (O) and the category (Tab) keep their fixed keys for now (listed for v0.0.66). */
cvar_t aw_key_inv_use={"aw_key_inv_use","E ENTER",true};
cvar_t aw_key_inv_drop={"aw_key_inv_drop","D",true};
static int win_key(const char *list,int key){
    static const struct {const char *name;int key;} named[]={{"ENTER",K_ENTER},{"TAB",K_TAB},{"SPACE",K_SPACE},
        {"BACKSPACE",K_BACKSPACE},{"DEL",K_DEL}};
    const char *p=list;int n,i,c;
    while(p && *p){
        while(*p==' ')p++;
        for(n=0;p[n] && p[n]!=' ';n++);
        if(n==1){c=(unsigned char)p[0];if(c>='A' && c<='Z')c+='a'-'A';if(c==key)return 1;}
        else if(n>1)for(i=0;i<(int)(sizeof(named)/sizeof(named[0]));i++){
            int j;
            if((int)strlen(named[i].name)!=n || named[i].key!=key)continue;
            for(j=0;j<n;j++){c=(unsigned char)p[j];if(c>='a' && c<='z')c-='a'-'A';if(c!=named[i].name[j])break;}
            if(j==n)return 1;
        }
        p+=n;
    }
    return 0;
}
/* a key list as the footer shows it: "E ENTER" -> "E/Enter" */
static void win_key_words(const char *list,char *out,int capacity){
    const char *p=list;int n,k=0,i,c;
    if(capacity<1)return;
    while(p && *p){
        while(*p==' ')p++;
        for(n=0;p[n] && p[n]!=' ';n++);
        if(!n)break;
        if(k && k<capacity-1)out[k++]='/';
        for(i=0;i<n && k<capacity-1;i++){c=(unsigned char)p[i];
            if(i==0 && c>='a' && c<='z')c-='a'-'A';else if(i>0 && n>1 && c>='A' && c<='Z')c+='a'-'A';out[k++]=(char)c;}
        p+=n;
    }
    out[k]=0;
}
/* INVENTORY-ITEM-INFO-STYLE2-66: style 2's close key (Q, aw_key_inv_close; a letter in either case) */
static int inventory_close_key(int key){
    if(key>='A' && key<='Z')key+='a'-'A';
    return inventory_style2() && win_key(aw_key_inv_close.string,key);
}
/* the window's close words as drawn and as the screen report names them: style 1 "<the key bound to aw_inventory>/Esc
 * close" (PROMPT-KEYS-BOUND-75), style 2 "<the close keys>/Esc close" ("Q/Esc close"); "Esc close" with none */
static const char *inventory_close_words(char *out,int size){
    char keys[32];
    if(!inventory_style2())return close_words("aw_inventory",out,size);
    win_key_words(aw_key_inv_close.string,keys,sizeof(keys));
    if(keys[0])Q_snprintf(out,(size_t)size,"%s/Esc close",keys);else Q_snprintf(out,(size_t)size,"Esc close");
    return out;
}
/* style 2: the inventory's own key (I, or the key bound to aw_inventory) opens the information box of the row under
 * the pointer (ROW, selected first as a click selects it) when the pointer was the last input, else of the selected
 * row; with nothing listed it closes the window, as before */
static void inventory_info_here(int row){
    if(!inventory->count){close_panel();return;}
    if(row>=0 && row<inventory->count)inventory->selected=row;
    inventory_info_open();
}
/* INVENTORY-HOVER-NO-ITEM-INFO-73 (style 2): the tip of the row under the pointer, the original's item tooltip (OpenMW
 * 0.53 mwgui/tooltips.cpp update 150-201: shown while the pointer rests on an item of a list, at once by default, its
 * tooltip delay 0.0 in files/settings-default.cfg); made once for each row the pointer comes to (again only when that
 * row's item or its count changes), never per frame; gone when the pointer leaves the row, a box or the item menu
 * opens (inventory_hover), a key of the keyboard is pressed (until the pointer moves again), in style 1, or when the
 * window closes (close_panel). INV_TIPS_MADE counts the tips made, INV_TIP_BYTES the last one's heap (the box, its text
 * and its lines): both printed by dbg invrows. */
static unsigned long inv_tips_made,inv_tip_bytes;
static unsigned long inventory_tip_hash(const char *s){
    unsigned long h=2166136261UL;
    while(*s)h=((h^(unsigned char)*s++)*16777619UL)&0xffffffffUL;
    return h;
}
static void inventory_tip_close(void){
    if(!inventory)return;
    AW_ItemInfoClose(inventory->tip);inventory->tip=NULL;inventory->tip_row=-1;
}
static void inventory_tip_update(void){
    aw_inventory_item_t *item;inv_extras_t e;int row,stolen;long count;unsigned long hash,magic;
    if(!inventory)return;
    row=inventory_style2() && !inventory->tip_keys?inventory_hover(NULL):-1;
    if(row<0 || !(item=inventory_item(row,NULL))){if(inventory->tip_row>=0)inventory_tip_close();return;}
    count=(long)AW_StateGet(&aw_state,AW_ITEM,item->id);hash=inventory_tip_hash(item->id);
    stolen=inventory_stolen(item->id,count);
    if(inventory->tip_row!=row || inventory->tip_hash!=hash || inventory->tip_count!=count || inventory->tip_stolen!=stolen){
        inventory_tip_close();
        inventory_extras(item,&e,0);
        inventory->tip=AW_ItemTipOpen(item,&e.x);
        magic=e.x.magic?(unsigned long)strlen(e.x.magic):0UL;
        inventory_extras_free(&e);
        /* kept for the row even when there was no memory, so that it is not asked again each frame */
        inventory->tip_row=row;inventory->tip_hash=hash;inventory->tip_count=count;inventory->tip_stolen=stolen;
        if(inventory->tip){
            inv_tips_made++;
            inv_tip_bytes=(unsigned long)sizeof(aw_iteminfo_t)+(unsigned long)AW_ITEMINFO_TIP_TEXT+magic+
                (unsigned long)(inventory->tip->lines+inventory->tip->cut)*(unsigned long)(sizeof(int)+2);
        }
    }
    AW_ItemTipPlace(inventory->tip,mouse_x,mouse_y);
}
/* INVENTORY-SORT-CHOOSER-78. The current button and the arrow both reverse
 * direction. A new button starts A-Z or largest first. O cycles all four. */
static int inventory_sort_hit(void){
    int i;
    if(mouse_y>=INV_SORT_Y && mouse_y<INV_LIST_Y)
        for(i=0;i<=INV_SORT_DIR;i++)
            if(mouse_x>=inv_sort_buttons[i].x && mouse_x<inv_sort_buttons[i].x+inv_sort_buttons[i].width)return i;
    return -1;
}
static void inventory_sort_choose(int mode,int click){
    if(mode==INV_SORT_DIR)mode=inventory->sort;
    inventory_watch();
    inventory->sort_reverse=mode==inventory->sort && !inventory->sort_reverse;
    inventory->sort=mode;
    inventory_resort();
    inventory_tip_close();
    if(click)inventory_sound("Menu Click");
}
static void inventory_key(int key){
    int i,x,y,row,top;aw_inventory_item_t *item=inventory_selected();
    if(!inventory)return;
    drag=0;
    if(count_box.open){count_box_key(key);return;}   /* INVENTORY-DOUBLECLICK-62: the box answers first */
    if(inventory->info){   /* INVENTORY-ITEM-INFO-67: the information box answers first; its action is the window's */
        int r=AW_ItemInfoKey(inventory->info,key,mouse_x,mouse_y,win_key(aw_key_inv_use.string,key),
                             win_key(aw_key_inv_info.string,key));
        if(r==AW_ITEMINFO_CLOSE)inventory_info_close();
        else if(r==AW_ITEMINFO_ACTION){inventory_info_close();inventory_use_selected();}
        else if(inventory->info->drag)drag=K_MOUSE1;
        return;
    }
    /* The original picture does not turn; turning is the live preview's (aw_inventory_preview_live 1). */
    if(key==K_LEFTARROW){if(AW_ViewInventoryLive())inventory->angle-=.25f;return;}
    if(key==K_RIGHTARROW){if(AW_ViewInventoryLive())inventory->angle+=.25f;return;}
    /* the one list rule (aw_listnav.h, INVENTORY-ARROWS-SCROLL-62): Up/Down, pages, ends; the list follows */
    if(AW_ListNavKey(key,&inventory->selected,&inventory->top,inventory->count,INV_VISIBLE)){inventory->context=0;return;}
    /* the next category without the mouse: Menu Click, as OpenMW's pad switches its filter (mwgui/inventorywindow.cpp
     * 1059-1086, the shoulder buttons) */
    if(key==K_TAB){
        inventory_sound("Menu Click");
        inventory->category=(inventory->category+1)%8;inventory->selected=inventory->top=0;inventory_filter();
    }
    if(key==INV_SORT_KEY){
        if(!inventory->context)inventory_sort_choose((inventory->sort+1)%INV_SORT_MODES,0);
        return;
    }
    /* INVENTORY-EQUIP-HINTS-67: the use key does the item's one action (Equip, Unequip, Use, a scroll's cast, Read), the
     * double-click's call (INVENTORY-USE-NO-RESULT-NOTICE-72) */
    if(win_key(aw_key_inv_use.string,key)){inventory_use_selected();return;}
    if(win_key(aw_key_inv_drop.string,key)){inventory_action(2);return;}
    if(win_key(aw_key_inv_info.string,key)){inventory_info_open();return;}   /* INVENTORY-ITEM-INFO-67 */
    if(key==K_MOUSE3 || key==K_MOUSE2){
        int what[INV_MENU];const char *words[INV_MENU];
        if(mouse_x<128 || mouse_x>=inventory_list_right() || mouse_y<INV_LIST_Y || mouse_y>=INV_LIST_Y+INV_VISIBLE*INV_ROW_H)return;
        row=inventory->top+(mouse_y-INV_LIST_Y)/INV_ROW_H;if(row>=inventory->count)return;
        inventory->selected=row;
        inventory->context=inventory->count!=0;
        /* room for its entries above the footer (inventory_menu: up to INV_MENU) */
        item=inventory_item(row,NULL);
        inventory->context_x=minmax(mouse_x,128,206);
        inventory->context_y=minmax(mouse_y,50,INV_CONTROLS_Y-(item?inventory_menu(item,what,words):0)*16-4);
        return;
    }
    if(key==K_MOUSE1){
        if(inventory->context){
            int what[INV_MENU],n;const char *words[INV_MENU];
            x=inventory->context_x;y=inventory->context_y;
            n=item?inventory_menu(item,what,words):0;
            /* SOUND PARITY (DBG-WINDOW-TARGETS-73): an entry is a button: Menu Click on its press (OpenMW 0.51
             * mwinput/mousemanager.cpp 178-185, a left press on an enabled button), then the action's own sound */
            for(row=0;row<n;row++)
                if(mouse_x>=x && mouse_x<x+110 && mouse_y>=y+row*16 && mouse_y<y+(row+1)*16){
                    inventory_sound("Menu Click");inventory_action(what[row]);return;}
            inventory->context=0;return;
        }
        i=inventory_sort_hit();
        if(i>=0){inventory_sort_choose(i,1);return;}
        top=AW_UIScrollHit(mouse_x,mouse_y,INV_SCROLL_X,INV_LIST_Y,
            INV_SCROLL_H,inventory->count,INV_VISIBLE,inventory->top);
        if(top>=0){
            inventory_scroll(top);
            /* Arrow clicks step once; only the inner rail starts a drag. */
            if(mouse_y>=INV_LIST_Y+10 && mouse_y<INV_LIST_Y+INV_SCROLL_H-10)drag=K_MOUSE1;
            return;
        }
        if(mouse_y>=20 && mouse_y<44 && mouse_x>=128){
            row=(mouse_y-20)/12;x=130;
            for(i=row*4;i<row*4+4;i++){
                int width=i==0?28:i==1?48:i==2?48:i==3?60:i==4?44:i==5?66:i==6?40:30;
                /* a category tab is a button (OpenMW's filter buttons, inventorywindow.cpp): Menu Click on its press
                 * (mousemanager.cpp 178-185); the Tab key plays it too (above) */
                if(mouse_x>=x && mouse_x<x+width){
                    inventory_sound("Menu Click");
                    inventory->category=i;inventory->selected=inventory->top=0;inventory_filter();return;}
                x+=width;
            }
        }
        if(mouse_x>=128 && mouse_x<inventory_list_right() && mouse_y>=INV_LIST_Y && mouse_y<INV_LIST_Y+INV_VISIBLE*INV_ROW_H){
            row=inventory->top+(mouse_y-INV_LIST_Y)/INV_ROW_H;
            if(row<inventory->count){
                /* INVENTORY-DOUBLECLICK-62: the second click on the same row within half a second */
                double now=Sys_FloatTime();
                if(AW_InventoryDoubleClick(inventory->click_row,inventory->click_time,row,now)){
                    inventory->click_row=-1;inventory_double(row);return;
                }
                inventory->click_row=row;inventory->click_time=now;
                inventory->selected=row;
            }
        }
        /* Close only over its displayed hint; the lower navigation row is
         * no longer an invisible full-width close target. */
        if(mouse_x>=INV_CLOSE_X && mouse_x<INV_CLOSE_X+INV_CLOSE_W &&
           mouse_y>=INV_CONTROLS_Y && mouse_y<INV_CONTROLS_Y+8){close_panel();return;}
    }
    inventory->selected=minmax(inventory->selected,0,inventory->count?inventory->count-1:0);
    if(inventory->selected<inventory->top)inventory->top=inventory->selected;
    if(inventory->selected>=inventory->top+INV_VISIBLE)inventory->top=inventory->selected-INV_VISIBLE+1;
}
/* DBG-WINDOW-KEYS-75 (aw_winkeys.h): the open window as dbg inventory use and equip read it between the keys they press
 * (aw_winkeys.c presses them through Key_Event, the tests through AW_WorldUIKey); nothing here changes the window.
 * DEBUG COSTS NOTHING BY DEFAULT: read only while such a word runs. */
int AW_InventoryWindowRows(void){return modal==3 && inventory?inventory->count:-1;}
/* row R's record id and name: the list's own key (its name kept to 23 characters for the sort; a name that long is read
 * whole from its record, as the row's drawing reads it) */
int AW_InventoryWindowRow(int r,char *id,int idsize,char *name,int namesize){
    const inv_key_t *k;const aw_inventory_item_t *it;
    if(modal!=3 || !inventory || r<0 || r>=inventory->count)return 0;
    k=&inventory->keys[inventory->rows[r]];
    if(id && idsize>0)Q_strcpy_bounded(id,AW_ITEM_ID(&aw_state,k->state_row),idsize);
    if(name && namesize>0){
        Q_strcpy_bounded(name,k->name,namesize);
        if(strlen(k->name)>=sizeof(k->name)-1 && (it=inventory_item(r,NULL))!=NULL && it->name[0])
            Q_strcpy_bounded(name,it->name,namesize);
    }
    return 1;
}
int AW_InventoryWindowSelected(void){return modal==3 && inventory?inventory->selected:-1;}
int AW_InventoryWindowCategory(void){return modal==3 && inventory?inventory->category:-1;}
/* the selected row's action, as the use key does it (inventory_use_selected: inventory_primary) */
int AW_InventoryWindowKind(void){
    aw_inventory_item_t *it;
    if(modal!=3 || !inventory || !(it=inventory_selected()))return AW_WINKEYS_KIND_NONE;
    switch(inventory_primary(it)){
    case 1:return AW_InventoryEquipped(&aw_state,it->id)>0?AW_WINKEYS_KIND_WORN:AW_WINKEYS_KIND_EQUIP;
    case 3:return inventory_consumable(it)?AW_WINKEYS_KIND_CONSUME:AW_WINKEYS_KIND_USE;
    case 4:return AW_WINKEYS_KIND_READ;
    case 5:return AW_WINKEYS_KIND_CAST;
    }
    return AW_WINKEYS_KIND_NONE;
}
/* a box over the list that answers the keys first (inventory_key: the count box, the information box, the item menu) */
const char *AW_InventoryWindowBox(void){
    if(modal!=3 || !inventory)return NULL;
    return count_box.open?"count box":inventory->info?"information box":inventory->context?"item menu":NULL;
}
/* the notice box's line while it is shown ("Drank <name>", "Equipped <name>", a refusal's line), "" none */
const char *AW_InventoryWindowNotice(void){
    if(modal!=3 || !inventory || !inventory->notice[0] || Sys_FloatTime()>=inventory->notice_until)return "";
    return inventory->notice;
}
/* the use key: aw_key_inv_use's first key (the key number win_key matches it with) and its name as the footer gives it
 * ("E"); 0 when the list names none */
int AW_InventoryWindowUseKey(char *name,int size){
    char first[24];const char *p=aw_key_inv_use.string;int n,k;
    while(p && *p==' ')p++;
    for(n=0;p && p[n] && p[n]!=' ' && n<(int)sizeof(first)-1;n++)first[n]=p[n];
    first[n]=0;
    if(name && size>0)name[0]=0;
    if(!n)return 0;
    for(k=1;k<256;k++)if(win_key(first,k)){if(name && size>0)win_key_words(first,name,size);return k;}
    return 0;
}
/* aw_icons.c: the original 16 x 16 inventory icon (UI-ICONS-INVENTORY-42); 0 = draw the old way. */
int (*aw_inventory_row_icon)(int slot,const char *id,int equipped,int x,int y);
/* the id whose picture a row shows (aw_alchemy.c: a made item's base; NULL in the fixtures: the row's own) */
const char *(*aw_worldui_icon_id)(const char *id);
/* A list row's picture from the picture table (aw_icons.c, its row slot SLOT; 16 x 16 at X, Y), on the equipped
 * backdrop when EQUIPPED; 0 when the table has none. MADE-ITEM-NO-PICTURE-62: a made item (aw_made_N: a made potion,
 * an enchanted item) shows its base item's picture. The inventory's rows and, ALCHEMY-NAME-AND-REPEAT-74, the alchemy
 * window's ingredient list (AW_WorldUIRowPicture) draw through it. */
static int row_picture(int slot,const char *id,int equipped,int x,int y){
    return aw_inventory_row_icon && aw_inventory_row_icon(slot,aw_worldui_icon_id?aw_worldui_icon_id(id):id,equipped,x,y);
}
/* aw_statswin.h: a list row's picture for another window (the inventory is shut then, so it shares the row slots):
 * the table's picture, else the inventory's empty frame; 1 when a picture was drawn */
int AW_WorldUIRowPicture(int slot,const char *id,int x,int y){
    if(id && row_picture(slot,id,0,x,y))return 1;
    AW_UIBox(x,y,16,16);
    return 0;
}
/* INDEX: the list row */
static void inventory_icon(int slot,int index,int x,int y){
    FILE *f=NULL;int size,xx,yy;byte raw[1028];const aw_inventory_item_t *it=inventory_item(index,NULL);
    if(!it)return;
    if(row_picture(slot,it->id,AW_InventoryEquipped(&aw_state,it->id)>0,x,y))return;
    if(inventory->icon_row[slot]!=index){
        inventory->icon_row[slot]=index;inventory->icon_ok[slot]=0;
        if(it->icon[0]){
            size=COM_FOpenFile((char *)it->icon,&f);
            if(f){if(size==1028 && fread(raw,1,sizeof(raw),f)==sizeof(raw) && !memcmp(raw,"AWIC",4)){
                memcpy(inventory->icons[slot],raw+4,1024);inventory->icon_ok[slot]=1;
            }fclose(f);}
        }
    }
    AW_UIBox(x,y,16,16);
    if(inventory->icon_ok[slot])for(yy=0;yy<14;yy++)for(xx=0;xx<14;xx++)
        vid.buffer[(y+1+yy)*vid.rowbytes+x+1+xx]=inventory->icons[slot][(yy*32/14)*32+xx*32/14];
}
/* Fixed console-derived glyphs fit the 320x200 fields. Menu TextBox centres
 * but does not clip: using it for long item names painted across other panels. */
static void inventory_text(int x,int y,int width,int height,const char *value,int color){
    char clipped[160];int n=(int)strlen(value),limit=width/4;
    if(limit<1)return;
    if(limit>(int)sizeof(clipped)-1)limit=sizeof(clipped)-1;
    if(n>limit)n=limit;
    memcpy(clipped,value,n);clipped[n]=0;
    if(value[n] && n>=3)memcpy(clipped+n-3,"...",3);
    AW_SmallStringColor(x,y+(height-5)/2,width,clipped,color);
}
/* Two fixed-size status lines share the existing 3x5 glyph helper. Prefer a
 * word boundary, with the second line retaining the helper's bounded ellipsis. */
static void inventory_status(const char *value,int color){
    char first[46];int n=(int)strlen(value),split,i;
    if(n<=45){inventory_text(132,INV_STATUS_Y,180,5,value,color);return;}
    split=45;
    for(i=44;i>0;i--)if(value[i]==' '){split=i;break;}
    memcpy(first,value,split);first[split]=0;
    inventory_text(132,INV_STATUS_Y,180,5,first,color);
    value+=split;while(*value==' ')value++;
    inventory_text(132,INV_STATUS_Y+8,180,5,value,color);
}
/* The character picture (UI-INVENTORY-PREVIEW-STILL-42). The original shows a still picture of
 * the character in the inventory pose of the equipped weapon type, facing the viewer; OpenMW
 * renders it once into a texture (mwrender/characterpreview.cpp: DrawOnceCallback,
 * CharacterPreview::redraw; InventoryPreview::update picks the pose) and redraws it only when the
 * equipment changes (mwgui/inventorywindow.cpp dirtyPreview). Here: one render into the window,
 * copied into a 116 x 168 picture, the pose model and depth buffer freed at once; every later
 * frame only copies the picture back. aw_inventory_preview_live 1: the old live, turnable preview.
 * INVENTORY-PREVIEW-STALE-61: a changed outfit's parts load over several frames (aw_view.c parts_ready,
 * ARRIVAL-LONG-FRAME-DEV6-59) and the body keeps the previous outfit until they are all in; a picture rendered then
 * showed the previous outfit and was kept. Now the picture waits for them (OpenMW redraws the preview once the new
 * parts are attached, characterpreview.cpp rebuild + redraw), the kept picture shown meanwhile, at most
 * INV_PREVIEW_WAIT seconds. aw_inventory_preview_pending (aw_view.c): 1 while such an assembly is under way. */
int (*aw_inventory_preview_pending)(void);
#define INV_PREVIEW_WAIT 5.0
static void inventory_preview_copy(void){
    int y;
    for(y=0;y<INV_PREVIEW_H;y++)
        memcpy(vid.buffer+(INV_PREVIEW_Y+y)*vid.rowbytes+INV_PREVIEW_X,inventory->preview+y*INV_PREVIEW_W,INV_PREVIEW_W);
}
static void inventory_preview(int muted){
    model_t *model=NULL;int frame,y,ok;double t0=Sys_FloatTime(),t1;
    if(AW_ViewInventoryLive()){
        if(!AW_ViewInventoryBody(&model,&frame) || !AW_InventoryPreviewDraw(model,frame,INV_PREVIEW_X,INV_PREVIEW_Y,
                                                                            INV_PREVIEW_W,INV_PREVIEW_H,inventory->angle))
            inventory_text(10,80,108,40,"Character preview unavailable",muted);
    }else{
        if(!inventory->preview_state){
            ok=AW_ViewInventoryBody(&model,&frame);     /* also loads the next of a new outfit's parts */
            if(aw_inventory_preview_pending && aw_inventory_preview_pending()){
                if(!inventory->preview_waiting){inventory->preview_waiting=1;inventory->preview_wait=t0;}
                if(t0-inventory->preview_wait<INV_PREVIEW_WAIT){
                    if(inventory->preview_have)inventory_preview_copy();
                    inventory->preview_seconds+=Sys_FloatTime()-t0;inventory->preview_frames++;
                    return;
                }
            }
            inventory->preview_waiting=0;
            ok=ok &&AW_InventoryPreviewDraw(model,frame,INV_PREVIEW_X,INV_PREVIEW_Y,INV_PREVIEW_W,INV_PREVIEW_H,(float)M_PI);
            if(ok)for(y=0;y<INV_PREVIEW_H;y++)
                memcpy(inventory->preview+y*INV_PREVIEW_W,vid.buffer+(INV_PREVIEW_Y+y)*vid.rowbytes+INV_PREVIEW_X,INV_PREVIEW_W);
            AW_InventoryPreviewClear();      /* pose model and depth buffer are not kept */
            inventory->preview_state=ok?1:-1;inventory->preview_have=ok;inventory->preview_renders++;
            t1=Sys_FloatTime();inventory->preview_render_seconds=t1-t0;t0=t1;
        }else if(inventory->preview_state>0)inventory_preview_copy();
        if(inventory->preview_state<0)inventory_text(10,80,108,40,"Character preview unavailable",muted);
    }
    inventory->preview_seconds+=Sys_FloatTime()-t0;inventory->preview_frames++;
}
/* The original window title bar (UI-WINDOW-TITLE-BAR-42), drawn by aw_icons.c from the
 * imported art; without it the title is centred alone in the same band. */
int (*aw_title_bar)(int x,int y,int w,const char *title);
int (*aw_title_plaque)(int x,int y,int w,int *plaque_x,int *plaque_w);   /* MAP-VERSION-2-DEFAULT-68 (aw_icons.c) */
const char *(*aw_hand_to_hand_name)(void);
/* The original inventory window's title is the equipped weapon's name, or the hand-to-hand skill's
 * name when unarmed (OpenMW mwgui/windowmanagerimp.cpp setSelectedWeapon / hud.cpp
 * unsetSelectedWeapon set the inventory window title). */
static const char *inventory_title(void){
    static aw_inventory_item_t item;const char *name;
    if(AW_InventoryEquippedItem(AW_SLOT_RIGHT,&item) && item.category==AW_INV_WEAPON && item.name[0])return item.name;
    name=aw_hand_to_hand_name?aw_hand_to_hand_name():NULL;
    return name && *name?name:"Inventory";
}
static void window_title(int x,int y,int w,const char *title,int color){
    if(!aw_title_bar || !aw_title_bar(x,y,w,title))AW_UITextCentred(x,y,w,12,title,color);
}
/* The burden bar (ENCUMBRANCE-INCOMPLETE-61): OpenMW mwgui/inventorywindow.cpp updateEncumbranceBar, every frame the
 * window is open: ceil(encumbrance) over the capacity, as "N/M" on the blue bar (MW_ChargeBar_Blue; here the original
 * bar art of the magicka bar, AW_UIBar colour 1). The encumbrance is the running total (aw_move.h), nothing summed.
 * The numbers are the console-derived glyphs of the item list (4 px a character, 5 rows), centred, with a black
 * shadow one pixel down and right: the ornate menu font over the blue fill could not be read at any fill
 * (INVENTORY-BURDEN-TEXT-UNREADABLE-61). */
float (*aw_worldui_encumbrance)(float *capacity);
static void inventory_burden(void){
    char line[32];float capacity=0,load;int shown,max,w,x,y;
    if(!aw_worldui_encumbrance)return;
    load=aw_worldui_encumbrance(&capacity);
    shown=(int)load;if((float)shown<load)shown++;     /* std::ceil */
    max=(int)capacity;
    AW_UIBar(8,INV_BURDEN_Y,114,INV_BURDEN_H,1,max>0?(float)shown/(float)max:shown>0?1.0f:0.0f);
    sprintf(line,"%d/%d",shown,max);
    w=(int)strlen(line)*4;if(w>114)w=114;
    x=8+(114-w)/2;y=INV_BURDEN_Y+(INV_BURDEN_H-5)/2;
    AW_SmallStringColor(x+1,y+1,w,line,AW_UIColor(0,0,0));
    AW_SmallStringColor(x,y,w,line,AW_UIColor(255,255,255));
}
/* The armour rating under the picture (INVENTORY-NO-ARMOR-RATING-61): OpenMW mwgui/inventorywindow.cpp
 * updateArmorRating, "#{sArmor}: N" (the game's sArmor, "Armor"), N the whole number of the player's rating
 * (aw_combat.c AW_CombatPlayerArmorRating: the worn pieces, the skills, the unarmored skill, a Shield effect), worked
 * out when the window opens and after each action, not every frame (it reads the worn pieces' records). In the burden
 * bar's console-derived glyphs, centred under the picture, with the same shadow. */
float (*aw_worldui_armor_rating)(void);
static void inventory_armor(void){
    char line[32];int w,x;float rating;
    if(!aw_worldui_armor_rating)return;
    if(!inventory->armor_state){
        rating=aw_worldui_armor_rating();
        inventory->armor_state=rating>=0 && rating<100000?1:-1;inventory->armor=inventory->armor_state>0?(int)rating:0;
    }
    if(inventory->armor_state<0)return;
    sprintf(line,"Armor: %d",inventory->armor);
    w=(int)strlen(line)*4;if(w>INV_PREVIEW_W)w=INV_PREVIEW_W;
    x=INV_PREVIEW_X+(INV_PREVIEW_W-w)/2;
    AW_SmallStringColor(x+1,INV_ARMOR_Y+1,w,line,AW_UIColor(0,0,0));
    AW_SmallStringColor(x,INV_ARMOR_Y,w,line,AW_UIColor(255,255,255));
}
/* INVENTORY-EQUIP-HINTS-67: the key line's second row: the list keys, then the selected item's action with the use key
 * as it is bound now ("E/Enter equip", "E/Enter unequip", "E/Enter use", "E/Enter read"; the maintainer, 18 November
 * 2026: the action in the key line when there is one; INVENTORY-APPARATUS-ALCHEMY-WORD-74: "E/Enter drink", "E/Enter
 * eat", "E/Enter alchemy" for a potion, an ingredient, a piece of apparatus) and the drop key. The live preview's turning goes on the first
 * row after the category key. A token that would not fit its row is left out, never cut. */
#define INV_KEYLINE_CHARS 45
static int keyline_add(char *row,int size,const char *token){
    int n=(int)strlen(row),t=(int)strlen(token);
    if(!t || n+(n?3:0)+t>INV_KEYLINE_CHARS || n+3+t>=size)return 0;
    if(n)strcat(row,"   ");
    strcat(row,token);
    return 1;
}
/* the second row as it is drawn (ROW, SIZE at least 96), and the action word it shows for ITEM (lower case, as drawn;
 * empty when the item has none or its token did not fit) into ACTION: the draw and aw_inventory keys share it */
static void inventory_keyline_row(const aw_inventory_item_t *item,char *row,int size,char *action,int action_size){
    char keys[32],token[64];int a=item?inventory_primary(item):0,i;const char *word;
    row[0]=0;keyline_add(row,size,"Up/Down select");
    if(action_size>0)action[0]=0;
    if(a && (word=AW_InventoryItemActionWord(item,inventory_act(item)))!=NULL){
        win_key_words(aw_key_inv_use.string,keys,sizeof(keys));
        Q_snprintf(token,sizeof(token),"%s %s",keys,word);
        for(i=(int)strlen(keys)+1;token[i];i++)if(token[i]>='A' && token[i]<='Z')token[i]+='a'-'A';
        if(keyline_add(row,size,token) && action_size>0)Q_snprintf(action,action_size,"%s",token+strlen(keys)+1);
    }
    if(item && inventory_droppable(item)){
        win_key_words(aw_key_inv_drop.string,keys,sizeof(keys));
        Q_snprintf(token,sizeof(token),"%s drop",keys);keyline_add(row,size,token);
    }
    /* Turning belongs to the old live preview only (UI-INVENTORY-PREVIEW-STILL-42). */
    if(AW_ViewInventoryLive())keyline_add(row,size,"Left/Right turn");
}
/* INVENTORY-ITEM-INFO-67: the information key's words on the first row; in style 2 the inventory's own key that opens it
 * (INVENTORY-ITEM-INFO-STYLE2-66: "I info") */
static void inventory_info_words(char *out,int size){
    char keys[32];
    if(!inventory_style2() || !AW_TextKeyLabel("aw_inventory",keys,sizeof(keys)))
        win_key_words(aw_key_inv_info.string,keys,sizeof(keys));
    Q_snprintf(out,size,"%s info",keys);
}
static void inventory_keyline(const aw_inventory_item_t *item,int gold){
    char row[96],token[64];
    inventory_keyline_row(item,row,sizeof(row),NULL,0);
    inventory_text(132,INV_CONTROLS_Y+8,180,5,row,gold);
    /* the information key on the first row, after the category key, while an item is chosen */
    if(item){inventory_info_words(token,sizeof(token));inventory_text(252,INV_CONTROLS_Y,60,5,token,gold);}
}
/* Original AmiWind inventory artwork. The high 11 bits give coverage.
 * Each pair of shade bits from the low end selects one of four gold tones. */
static void inventory_sort_icon(int mode,int x,const int brush[4]){
    static const uint16_t masks[INV_SORT_MODES][10]={
        {0x0000,0x0000,0x40e0,0xa020,0xee40,0xa080,0xa0e0,0x0000,0x0000,0x0000} /* Name */,
        {0x0000,0x0000,0x3f80,0xffe0,0xffe0,0xffe0,0xffe0,0x3f80,0x0000,0x0000} /* Value */,
        {0x0e00,0x1100,0x1100,0x0e00,0x3f80,0x7fc0,0x7fc0,0x7fc0,0x3f80,0x1f00} /* Weight */,
        {0x2a80,0x2ac0,0x2a80,0x2b80,0x2a80,0x2e80,0x2a80,0x3a80,0x6a80,0x2a80} /* Count */
    };
    static const uint32_t tones[INV_SORT_MODES][10]={
        {0x000000UL,0x000000UL,0x050004UL,0x000001UL,0x000100UL,0x000020UL,0x200022UL,0x000000UL,0x000000UL,0x000000UL} /* Name */,
        {0x000000UL,0x000000UL,0x000550UL,0x200005UL,0x380009UL,0x33aab1UL,0x333331UL,0x03bbb0UL,0x000000UL,0x000000UL} /* Value */,
        {0x000100UL,0x008040UL,0x008000UL,0x002000UL,0x020050UL,0x080014UL,0x0a0004UL,0x0a8000UL,0x03a000UL,0x00ea00UL} /* Weight */,
        {0x011110UL,0x040000UL,0x010000UL,0x024000UL,0x021000UL,0x002400UL,0x002100UL,0x000240UL,0x000210UL,0x022220UL} /* Count */
    };
    int i,j,start;
    for(i=0;i<10;i++){
        uint32_t shade=tones[mode][i];
        for(j=0;j<11;){
            unsigned int tone;
            if(!(masks[mode][i]&(0x8000u>>j))){j++;continue;}
            start=j;
            tone=(unsigned int)((shade>>(2*j))&3u);
            j++;
            while(j<11 && (masks[mode][i]&(0x8000u>>j)) && ((shade>>(2*j))&3u)==tone)j++;
            AW_UIFill(x+start,INV_SORT_Y+i,j-start,1,brush[tone]);
        }
    }
}
static void inventory_sort_arrow(int x,int y,int ink){
    int i,up=inventory_sort_up();
    if(!up)y+=2;
    for(i=0;i<3;i++)AW_UIFill(x+2-i,y+(up?i:2-i),1+2*i,1,ink);
    AW_UIFill(x+2,y+(up?3:-2),1,2,ink);
}
static void inventory_sort_draw(int gold,int muted){
    int i,x,w,selected,hover,brush[4],lit=AW_UIColor(243,237,221);
    int normal=AW_UIColor(39,30,18),active=AW_UIColor(89,67,35),over=AW_UIColor(67,51,30);
    int hit=(inventory->context || count_box.open || inventory->info)?-1:inventory_sort_hit();
    brush[0]=AW_UIColor(232,197,131);brush[1]=AW_UIColor(255,240,172);
    brush[2]=AW_UIColor(188,136,55);brush[3]=AW_UIColor(137,83,29);
    for(i=0;i<INV_SORT_MODES;i++){
        x=inv_sort_buttons[i].x;w=inv_sort_buttons[i].width;
        selected=i==inventory->sort;hover=i==hit;
        AW_UIFill(x,INV_SORT_Y,w,10,selected?active:hover?over:normal);
        if(selected || hover){
            int edge=selected?AW_UIColor(255,224,154):muted;
            AW_UIFill(x,INV_SORT_Y,1,10,edge);AW_UIFill(x+w-1,INV_SORT_Y,1,10,edge);
            AW_UIFill(x+15,INV_LIST_Y-1,w-16,1,selected?AW_UIColor(255,223,152):muted);
        }
        inventory_sort_icon(i,x+2,brush);
        inventory_text(x+16,INV_SORT_Y,w-16,10,inv_sort_names[i],selected?lit:gold);
    }
    x=inv_sort_buttons[INV_SORT_DIR].x;
    AW_UIFill(x,INV_SORT_Y,inv_sort_buttons[INV_SORT_DIR].width,10,AW_UIColor(81,67,40));
    inventory_sort_arrow(x+7,INV_SORT_Y+2,lit);
}
/* Match the last column to the selected order. The details still give exact
 * unit prices and weights. Use the usual quantity column for Name and Count. */
static void inventory_amount(const aw_inventory_item_t *item,char *line,int size){
    if(inventory->sort==2){
        float weight=item->weight;
        if(weight>=10000.0f)Q_strcpy_bounded(line,"9999+",size);
        else if(weight>0.0f && weight<0.01f)Q_strcpy_bounded(line,"<0.01",size);
        else{
            char *end;
            Q_snprintf(line,size,weight>=99.995f?"%.0f":"%.2f",weight);
            if(strchr(line,'.')){
                end=line+strlen(line);
                while(end>line && end[-1]=='0')*--end=0;
                if(end>line && end[-1]=='.')*--end=0;
            }
        }
    }else AW_InventoryCountText(inventory->sort==1?(long)item->value:
                            (long)AW_StateGet(&aw_state,AW_ITEM,item->id),line,size);
}
static void inventory_draw(void){
    int i,j,x,row,index,right=inventory_list_right();aw_inventory_item_t *item;char line[160];
    int gold=AW_UIColor(223,199,144),muted=AW_UIColor(150,135,104),hover,over,lit;
    inventory_watch();
    right=inventory_list_right();   /* the list may have changed its length */
    /* INVENTORY-ROW-NO-HOVER-73: the row under the pointer in the over colour, pressed while the button held on it */
    hover=inventory_hover(NULL);over=inventory_lit(gold,223,201,159);
    lit=hover>=0 && hover==inventory->held_row?inventory_lit(over,243,237,221):over;
    AW_UIFill(0,0,320,200,AW_UIColor(0,0,0));AW_UIBox(2,2,316,196);
    AW_UIBox(4,18,122,178);AW_UIBox(128,18,188,178);
    AW_UISmallBegin();
    window_title(6,6,308,inventory_title(),gold);
    AW_UISmallEnd();
    inventory_preview(muted);
    inventory_burden();
    inventory_armor();
    for(row=0;row<2;row++){
        x=130;
        for(i=row*4;i<row*4+4;i++){
            int width=i==0?28:i==1?48:i==2?48:i==3?60:i==4?44:i==5?66:i==6?40:30;
            if(i==inventory->category)AW_UIFill(x,20+row*12,width,11,AW_UIColor(48,39,22));
            inventory_text(x+1,20+row*12,width-2,11,inventory_categories[i],gold);x+=width;
        }
    }
    inventory_sort_draw(gold,muted);
    if(!inventory->count)inventory_text(134,73,174,38,"No carried items in this category.",muted);
    for(i=0;i<INV_VISIBLE && (row=inventory->top+i)<inventory->count;i++){
        int worn;
        item=inventory_item(row,NULL);if(!item)break;
        worn=AW_InventoryEquipped(&aw_state,item->id)>0;
        if(row==inventory->selected)AW_UIFill(130,INV_LIST_Y+i*INV_ROW_H,right-130,INV_ROW_H,AW_UIColor(44,36,20));
        inventory_icon(i,row,132,INV_LIST_Y+i*INV_ROW_H);
        /* INVENTORY-EQUIPPED-LABEL-67: a worn or held item says "Equipped" in the highlight colour at the end of its
         * name's column (the name gives it the room; it was a "* " before the name) */
        inventory_text(151,INV_LIST_Y+i*INV_ROW_H,right-24-151-(worn?INV_EQUIPPED_W:0),11,item->name,
                       aw_stolenhint.value && aw_ledger_on && aw_ledger.stolen_count &&
                       AW_LedgerStolenCount(&aw_ledger,item->id,NULL,0)>0?
                       (row==hover?AW_UIColor(255,166,152):AW_UIColor(214,112,102)):(row==hover?lit:gold));
        if(worn)inventory_text(right-24-INV_EQUIPPED_W+4,INV_LIST_Y+i*INV_ROW_H,INV_EQUIPPED_W-4,11,"Equipped",
                               INV_EQUIPPED_COLOUR);
        /* DBG-GIVE-MONEY-62: four characters at most (1000000 gold: "1m"), the column holds five */
        inventory_amount(item,line,sizeof(line));
        inventory_text(right-22,INV_LIST_Y+i*INV_ROW_H,22,11,line,row==hover?lit:gold);
    }
    if(inventory->count>INV_VISIBLE)
        AW_UIScrollbar(INV_SCROLL_X,INV_LIST_Y,INV_SCROLL_H,inventory->count,INV_VISIBLE,inventory->top);
    index=0;item=inventory->count?inventory_item(inventory->selected,&index):NULL;
    if(item){
        if(index && (inventory->sort==1 || inventory->sort==2))
            Q_snprintf(line,sizeof(line),"Weight %.2f  Value %ld  Count %ld",item->weight,(long)item->value,
                       (long)AW_StateGet(&aw_state,AW_ITEM,item->id));
        else if(index)sprintf(line,"Weight %.2f  Value %ld",item->weight,(long)item->value);
        else strcpy(line,"Item details unavailable");
        inventory_text(132,INV_DETAILS_Y,180,8,line,muted);
        {   /* the status line: an action's result for a few seconds (INVENTORY-EQUIP-HINTS-67), else whether the right
             * button has anything to offer; the action itself is in the key line below */
            int what[INV_MENU];const char *words[INV_MENU],*said=inventory_message();
            inventory_status(said?said:inventory_menu(item,what,words)>1?"RMB actions":"Actions unavailable for this item",muted);
        }
    }else if(inventory_message())inventory_status(inventory_message(),muted);
    if(inventory->context && item){
        int what[INV_MENU],n;const char *words[INV_MENU];
        n=inventory_menu(item,what,words);
        x=inventory->context_x;j=inventory->context_y;
        if(n){
            AW_UIFill(x,j,110,n*16,AW_UIColor(10,9,7));AW_UIBox(x,j,110,n*16);
            for(row=0;row<n;row++)inventory_text(x+4,j+row*16+2,102,13,words[row],gold);
        }else inventory->context=0;
    }
    /* Frame bottom pixels are 192..195: all footer glyphs finish by188. */
    AW_UIFill(132,INV_CONTROLS_Y-2,180,1,muted);
    inventory_text(INV_CLOSE_X,INV_CONTROLS_Y,INV_CLOSE_W,5,inventory_close_words(line,sizeof(line)),gold);
    inventory_text(178,INV_CONTROLS_Y,48,5,"Tab category",gold);
    {   char o[16];
        Q_snprintf(line,sizeof(line),"%s sort",AW_TextKeyName(INV_SORT_KEY,o,sizeof(o)));
        inventory_text(227,INV_CONTROLS_Y,24,5,line,gold);
    }
    inventory_keyline(item,gold);
    /* INVENTORY-DOUBLECLICK-62: the count box over the list, else the short notice of what an action did
     * (INVENTORY-USE-NO-RESULT-NOTICE-72) */
    if(count_box.open)count_box_draw(gold,muted);else inventory_notice_draw(gold);
    if(inventory->info)AW_ItemInfoDraw(inventory->info,mouse_x,mouse_y);   /* INVENTORY-ITEM-INFO-67: over it all */
    /* INVENTORY-HOVER-NO-ITEM-INFO-73: the tip of the row under the pointer, over it all (none while a box is open) */
    inventory_tip_update();
    if(inventory->tip)AW_ItemInfoDraw(inventory->tip,-1,-1);
}
static void map_fit(void){
    float sx=(float)map_w/(view_w-2),sy=(float)map_h/(view_h-4);   /* version 1: 310 x 150 */
    map_step=(sx>sy?sx:sy)/(1<<zoom);
}
static void map_home(void){zoom=0;map_x=map_w*.5f;map_y=map_h*.5f;map_fit();}
static void update_player(void){
    int i;float world[3];edict_t *e;
    marker=0;
    if(!sv.active || !svs.clients || !(e=svs.clients[0].edict))return;
    if(AW_WorldToSource(sv.name,e->v.origin,world)){
        player_x=world[0];player_y=world[1];player_z=world[2];marker=1;return;
    }
    /* Legacy converted payloads predate AWR2. Their AWM1 transform is explicit. */
    for(i=0;i<area_count;i++)if(!strcmp(sv.name,areas[i].id)){
        player_x=e->v.origin[0]/areas[i].scale+areas[i].x;
        player_y=e->v.origin[1]/areas[i].scale+areas[i].y;
        player_z=e->v.origin[2]/areas[i].scale;marker=1;return;
    }
}
static void map_player(void){
    if(!marker)return;
    update_player();
    map_x=(player_x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);
    map_y=(map_bounds[3]-player_y)*map_h/(map_bounds[3]-map_bounds[1]);
}
/* Hiding the HUD diagnostics must not disable explicit map commands/tabs. */
static int map_debug_enabled(void){return aw_map_debug_available.value!=0;}
static int map_in_game(void){
    if(map_v2)return 1;   /* MAP-VERSION-2-DEFAULT-68: version 2 is the in-game view only; aw_map_mode is version 1's */
    if(aw_map_mode.value<0 || aw_map_mode.value>1)Cvar_SetValue(aw_map_mode.name,0);
    if(!map_debug_enabled() && aw_map_mode.value<1)Cvar_SetValue(aw_map_mode.name,1);
    return aw_map_mode.value>=1;
}
/* LAVA section: "LAVA", pools, points, colour; per pool <hhHH4i> cell, point count, 0,
 * bounds; then <ii> points. Source units, the same transform as the AWM1 pixels. */
static int lava_section(const byte *p,int size){
    int pools,points,i,j,n,total=0;const byte *q,*pt;int32_t b[4],x,y;
    lava_count=0;lava_pools=lava_points=NULL;
    if(size<16 || memcmp(p,"LAVA",4))return 0;
    pools=(int)u32(p+4);points=(int)u32(p+8);lava_colour=(int)u32(p+12);
    if(pools<0 || pools>LAVA_POOLS_MAX || points<0 || points>pools*LAVA_POINTS || lava_colour<0 || lava_colour>255)return 0;
    if(size!=16+pools*24+points*8)return 0;
    pt=p+16+pools*24;
    for(i=0;i<pools;i++){
        q=p+16+i*24;n=q[4]|(q[5]<<8);
        if(n<1 || n>LAVA_POINTS || q[6] || q[7] || total+n>points)return 0;
        for(j=0;j<4;j++){b[j]=(int32_t)u32(q+8+j*4);if(b[j]<-2000000 || b[j]>2000000)return 0;}
        if(b[2]<b[0] || b[3]<b[1])return 0;
        for(j=0;j<n;j++){
            x=(int32_t)u32(pt+(total+j)*8);y=(int32_t)u32(pt+(total+j)*8+4);
            if(x<b[0] || x>b[2] || y<b[1] || y>b[3])return 0;
        }
        total+=n;
    }
    if(total!=points)return 0;
    lava_pools=p+16;lava_points=pt;lava_count=pools;return 1;
}
/* case-insensitive: does the cell name TEXT start with PART (ShowMap's rule: OpenMW guiextensions.cpp OpShowMap,
 * Misc::StringUtils::ciStartsWith; "Vivec" reveals "Vivec" and "Vivec, Arena"). MAP-PLACES-SHOWN-UNVISITED-67: it used to
 * match a name that holds PART anywhere, so ShowMap Vos revealed Tel Vos as well (the one such case in Morrowind.esm). */
static int ci_starts(const char *text,const char *part){
    int j;
    if(!*part)return 0;
    for(j=0;part[j] && text[j] && tolower((unsigned char)text[j])==tolower((unsigned char)part[j]);j++){}
    return !part[j];
}
/* The place markers from world/region-names.awn (ARN2: names, places, cells; 64-byte labels; rows <iiII> x, y,
 * region, place). Bounded: 128 groups; a missing or bad file leaves the map without markers. */
/* MAP-PLACE-HIDDEN-IN-ITS-OWN-CELL-68: a place is known on the map as soon as any one of its own cells holds explored
 * land, as the original shows a place once the player has been in it; before, only the explored state of the place's
 * averaged marker spot counted, so a place whose cells spread (Raven Rock) stayed hidden while the player stood in it.
 * The explored mask is built before the places when the map opens (below), so the cells are tested as they are read. */
static int fog_open(int gx,int gy);
static int place_cell_explored(int32_t cx,int32_t cy){
    int gx0,gy0,gx,gy;
    if(!fog_mask)return 0;
    gx0=(int)cx*AW_MAPFOG_GRID-fog_gx0;gy0=(int)cy*AW_MAPFOG_GRID-fog_gy0;
    for(gy=0;gy<AW_MAPFOG_GRID;gy++)for(gx=0;gx<AW_MAPFOG_GRID;gx++)if(fog_open(gx0+gx,gy0+gy))return 1;
    return 0;
}
static void map_places_load(void){
    FILE *f=NULL;byte head[16],row[16];char *labels=NULL;short *group=NULL;long base;
    int size,i,j,k,n;unsigned names,places,cells,where;const char *cut;map_place_t *m;
    free(map_places);map_places=NULL;map_place_count=0;map_place_hover=-1;
    size=COM_FOpenFile("world/region-names.awn",&f);
    if(!f)return;
    base=ftell(f);
    if(base<0 || size<16 || fread(head,1,16,f)!=16 || memcmp(head,"ARN2",4))goto done;
    names=u32(head+4);places=u32(head+8);cells=u32(head+12);
    if(names>1024 || places<1 || places>1024 || cells>65536 || size!=16+(long)(names+places)*64+(long)cells*16)goto done;
    labels=(char *)AW_TryMalloc((unsigned long)places*64);group=(short *)AW_TryMalloc((unsigned long)places*sizeof(short));
    map_places=(map_place_t *)AW_TryMalloc(sizeof(map_place_t)*MAP_PLACES_MAX);
    if(!labels || !group || !map_places)goto fail;
    memset(map_places,0,sizeof(map_place_t)*MAP_PLACES_MAX);
    if(fseek(f,base+16+(long)names*64,SEEK_SET) || fread(labels,64,places,f)!=places)goto fail;
    for(i=0;i<(int)places;i++){
        char *label=labels+i*64;
        if(!memchr(label,0,64))goto fail;
        cut=strchr(label,',');n=cut?(int)(cut-label):(int)strlen(label);
        while(n>0 && label[n-1]==' ')n--;
        if(n>31)n=31;
        group[i]=-1;if(n<1)continue;
        for(j=0;j<map_place_count;j++)if(!strncmp(map_places[j].name,label,(size_t)n) && !map_places[j].name[n])break;
        if(j==map_place_count){
            if(map_place_count>=MAP_PLACES_MAX)continue;   /* past the bound: that place has no marker */
            memcpy(map_places[j].name,label,(size_t)n);map_places[j].name[n]=0;map_place_count++;
        }
        group[i]=(short)j;
        for(k=0;k<AW_RevealedCount();k++){const char *r=AW_RevealedAt(k);if(r && ci_starts(label,r)){map_places[j].known=1;break;}}
    }
    for(i=0;i<(int)cells;i++){
        if(fread(row,1,16,f)!=16)goto fail;
        where=u32(row+12);if(where==0xFFFFFFFFu)continue;
        if(where>=places)goto fail;
        if(group[where]<0)continue;
        m=&map_places[group[where]];
        m->x+=((int32_t)u32(row)+.5f)*8192.0f;m->y+=((int32_t)u32(row+4)+.5f)*8192.0f;m->cells++;
        if(!m->known && place_cell_explored((int32_t)u32(row),(int32_t)u32(row+4)))m->known=1;
    }
    for(i=j=0;i<map_place_count;i++){
        if(!map_places[i].cells)continue;
        map_places[j]=map_places[i];map_places[j].x/=map_places[j].cells;map_places[j].y/=map_places[j].cells;j++;
    }
    map_place_count=j;
    goto done;
 fail:
    free(map_places);map_places=NULL;map_place_count=0;
 done:
    free(labels);free(group);
    fclose(f);
}
static void map_fog_build(void){
    const float square=AW_MAPFOG_CELL/AW_MAPFOG_GRID;int i,j,k,x,y,gx,gy,gx1,gy1;const unsigned char *bits;
    free(fog_mask);fog_mask=NULL;fog_x0=fog_y0=0;fog_x1=fog_y1=-1;
    fog_gx0=(int)floor(map_bounds[0]/square);gx1=(int)floor((map_bounds[2]-1)/square);
    fog_gy0=(int)floor(map_bounds[1]/square);gy1=(int)floor((map_bounds[3]-1)/square);
    fog_w=gx1-fog_gx0+1;fog_h=gy1-fog_gy0+1;
    if(fog_w<1 || fog_h<1 || fog_w>2048 || fog_h>2048)return;
    if(!(fog_mask=(byte *)AW_TryMalloc((unsigned long)(fog_w*fog_h+7)/8)))return;   /* no mask: nothing explored */
    memset(fog_mask,0,(size_t)(fog_w*fog_h+7)/8);
    for(i=0;AW_MapFogRow(i,&x,&y,&bits);i++)
        for(j=0;j<AW_MAPFOG_GRID;j++)for(k=0;k<AW_MAPFOG_GRID;k++){
            int bit=j*AW_MAPFOG_GRID+k;
            if(!((bits[bit>>3]>>(bit&7))&1))continue;
            gx=x*AW_MAPFOG_GRID+k-fog_gx0;gy=y*AW_MAPFOG_GRID+j-fog_gy0;
            if(gx<0 || gy<0 || gx>=fog_w || gy>=fog_h)continue;
            bit=gy*fog_w+gx;fog_mask[bit>>3]|=(byte)(1<<(bit&7));
            if(fog_x1<fog_x0){fog_x0=fog_x1=gx;fog_y0=fog_y1=gy;}
            else{if(gx<fog_x0)fog_x0=gx;if(gx>fog_x1)fog_x1=gx;if(gy<fog_y0)fog_y0=gy;if(gy>fog_y1)fog_y1=gy;}
        }
}
/* 1 when the fog square (mask column GX, row GY) is explored */
static int fog_open(int gx,int gy){
    int bit;
    if(!fog_mask || gx<0 || gy<0 || gx>=fog_w || gy>=fog_h)return 0;
    bit=gy*fog_w+gx;return (fog_mask[bit>>3]>>(bit&7))&1;
}
static int fog_open_at(float x,float y){
    const float square=AW_MAPFOG_CELL/AW_MAPFOG_GRID;
    return fog_open((int)floor(x/square)-fog_gx0,(int)floor(y/square)-fog_gy0);
}
/* MAP-ORIGINAL-POI-66 stage 3: the local map (OpenMW's map window: a Local and a World view; inside, the local view is
 * the room's own map). Outdoors the local view is the world map at the zoom where about the 3 x 3 cells around the
 * player fill the window, with the doors of the loaded scene. Inside, the room's top-down plan is drawn once when the
 * map opens from the loaded map's own faces (walls bright, floors dim, ceilings left out) into a 312 x 154 picture
 * (48,048 bytes, freed on close; no file read), under the room's own fog (aw_mapfog.c AW_MapFogRoom*), with the
 * room's doors named on mouse-over after where they lead (docs/WORLD_MAP_AND_JOURNAL.md "Local map").
 * INTERIOR-MAP-SPLIT-INTO-GRID-75: the faces' outlines without the cuts between faces of one plane, a classic room's
 * brush parts where they stand, and the fog's edge soft (local_fog_make). Since MAP-LOCAL-PICTURE the room is drawn as
 * its picture from above (local_picture); the outline plan stays as the fallback (aw_map_picture 0). */
/* MAP-VERSION-2-DEFAULT-68: the plan is the map picture's size of the version open (version 1 312 x 154, version 2
 * 304 x 148), set when it is built */
static int local_w=312,local_h=154;
#define LOCAL_W local_w
#define LOCAL_H local_h
#define LOCALBTN_WORLD_X 168
#define LOCALBTN_LOCAL_X 208
#define LOCALBTN_W 38
/* INTERIOR-MAP-SPLIT-INTO-GRID-75: the plan's picture holds in each pixel WHAT is drawn there (the low two bits: 0 nothing,
 * LOCAL_WALL, LOCAL_FLOOR) and HOW DEEP in the fog it lies (from LOCAL_FOG_SHIFT: 0 explored to LOCAL_FOG_STEPS
 * unexplored, local_fog_make); local_lut, made with the plan, turns the two into the colour shown: the thing's colour
 * mixed toward the fog's in steps of a quarter. Before, the picture held the colours and the fog was the room's 16 x 16
 * squares copied as hard blocks. */
#define LOCAL_WALL 1
#define LOCAL_FLOOR 2
#define LOCAL_WHAT 3
#define LOCAL_FOG_SHIFT 2
#define LOCAL_FOG_STEPS 4
static byte local_lut[LOCAL_WHAT+1+(LOCAL_FOG_STEPS<<LOCAL_FOG_SHIFT)];
static void local_line(int x0,int y0,int x1,int y1,int what){
    int dx=abs(x1-x0),sx=x0<x1?1:-1,dy=-abs(y1-y0),sy=y0<y1?1:-1,error=dx+dy,e2,n=0;
    for(;n<2048;n++){
        if(x0>=0 && x0<LOCAL_W && y0>=0 && y0<LOCAL_H){
            byte *p=local_pixels+y0*LOCAL_W+x0;
            if(what==LOCAL_WALL || !*p)*p=(byte)what;   /* a wall is never covered by a floor's outline */
        }
        if(x0==x1 && y0==y1)break;
        e2=2*error;if(e2>=dy){error+=dy;x0+=sx;}if(e2<=dx){error+=dx;y0+=sy;}
    }
}
/* MAP-LOCAL-NORTH: the room's point *X, *Y (engine units) turned by the room's north about its centre, as OpenMW's
 * rotatePoint (counter-clockwise); unchanged in a room that is not turned. Every place drawn on the room's map goes
 * through it: the picture's and the plan's corners, the doors, the detect marks and the player. */
static void local_turn(float *x,float *y){
    float dx,dy;
    if(!local_turned)return;
    dx=*x-local_centre[0];dy=*y-local_centre[1];
    *x=local_centre[0]+local_cos*dx-local_sin*dy;*y=local_centre[1]+local_sin*dx+local_cos*dy;
}
/* the room's degrees (its worldspawn's _aw_north, the first entity only; 0 none or unreadable) within 0 .. 360 */
static float local_north_of(const char *p){
    const char *key,*end;float v=0,scale=1;int negative=0,digits=0;
    if(!p)return 0;
    key=strstr(p,"\"_aw_north\"");end=strchr(p,'}');
    if(!key || !end || key>end)return 0;
    key+=11;
    while(*key==' ' || *key=='\t')key++;
    if(*key++!='"')return 0;
    if(*key=='-'){negative=1;key++;}
    for(;*key>='0' && *key<='9' && digits<6;key++,digits++)v=v*10+(*key-'0');
    if(*key=='.')for(key++;*key>='0' && *key<='9';key++)if(scale>1e-4f){scale*=.1f;v+=(*key-'0')*scale;}
    if(*key!='"' || !digits)return 0;
    if(negative)v=-v;
    v-=360.0f*(float)(int)(v/360.0f);if(v<0)v+=360;
    return v>=360?0:v;
}
/* the room's point X, Y (engine units) on the screen */
static void local_to_screen(float x,float y,int *mx,int *my){
    local_turn(&x,&y);
    *mx=view_x+(int)floor(local_ox+(x-local_vmin[0])*local_scale);*my=view_y+(int)floor(local_oy+(local_vmax[1]-y)*local_scale);
}
/* INTERIOR-MAP-SPLIT-INTO-GRID-75: a classic room (the Census and Excise Office, the prison ship) keeps its walls and
 * furniture as brush entities, each model's faces around its own origin, placed by the entity's origin and angles; the
 * world model itself is only the room's backing box. Part I: its brush model, origin and angles; 1 a part, 0 an entity
 * without one (or hidden), -1 past the last (aw_mwhost.c map_part; NULL in fixtures without parts). Before, the plan
 * drew every face of the file where it lies in its own model, so all the parts piled up around the room's origin. */
int (*aw_worldui_part)(int i,model_t **model,float *origin,float *angles);
/* the faces FIRST .. FIRST+COUNT-1 of M on the plan, placed by ORIGIN and ANGLES (NULL: where they lie). SEAM, when
 * given, holds -1 for every edge that two faces of one plane share: the compiler cuts a big face into 224-unit pieces
 * and a mesh's quad into triangles, and those cuts are not drawn (before, they drew the room's floor as a grid) */
static void local_faces(model_t *m,int first,int count,const float *origin,const float *angles,const int *seam,
                        int *faces,int *edges){
    vec3_t forward,right,up,turn;int i,j;
    if(origin){VectorCopy(angles,turn);AngleVectors(turn,forward,right,up);}
    for(i=first;i<first+count && i<m->numsurfaces;i++){
        msurface_t *s=&m->surfaces[i];int what,x0=0,y0=0,last=-1,e=0;float nz;
        if(!s->plane || s->numedges<2)continue;
        nz=s->plane->normal[2];
        if(origin)nz=forward[2]*s->plane->normal[0]-right[2]*s->plane->normal[1]+up[2]*s->plane->normal[2];
        if(s->flags&SURF_PLANEBACK)nz=-nz;
        if(nz<-.7f)continue;                                  /* a ceiling: not on a plan */
        what=nz>-.3f && nz<.3f?LOCAL_WALL:LOCAL_FLOOR;
        (*faces)++;
        for(j=0;j<=s->numedges;j++){
            int se=m->surfedges[s->firstedge+(j<s->numedges?j:0)],x,y;const float *v;float p[3],tx,ty;
            e=se<0?-se:se;
            v=m->vertexes[m->edges[e].v[se<0?1:0]].position;
            if(origin){   /* as the renderer turns a brush model (r_bsp.c R_RotateBmodel), back into the room */
                p[0]=origin[0]+forward[0]*v[0]-right[0]*v[1]+up[0]*v[2];
                p[1]=origin[1]+forward[1]*v[0]-right[1]*v[1]+up[1]*v[2];
                v=p;
            }
            tx=v[0];ty=v[1];local_turn(&tx,&ty);   /* MAP-LOCAL-NORTH */
            x=(int)floor(local_ox+(tx-local_vmin[0])*local_scale);y=(int)floor(local_oy+(local_vmax[1]-ty)*local_scale);
            /* step J draws the face's edge J-1 (the last step closes it at the first corner); an edge two faces of one
             * plane share is a cut, not drawn */
            if(j && (!seam || last>=m->numedges || seam[last]>=0)){local_line(x0,y0,x,y,what);(*edges)++;}
            x0=x;y0=y;last=e;
        }
    }
}
/* MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): the room's parts in turn, for the picture and the plan alike: first the parts hook's
 * (aw_worldui_part: a classic room's brush edicts, aw_mwhost.c map_part), then the brush models linked into the loaded
 * map's leaves as the renderer draws them (a CHIM room's placements, chim_room.c LinkOne, a taken or disabled one
 * unlinked; the static brush entities), each entity once at its own first link, and only while the client's map is
 * the room's (a single game). Before, a CHIM room's placements were drawn nowhere on the map, so 1,032 of the 1,321
 * rooms showed no plan at all (MAP-LOCAL-ROOM-PLAN-CHIM-ROOMS-68). 1: *PART, ORIGIN and ANGLES hold the next part, 0:
 * no more. */
typedef struct{int hook,leaf;efrag_t *link;}local_walk_t;
static int local_part_next(model_t *m,local_walk_t *walk,model_t **part,float *origin,float *angles){
    int j;entity_t *e;
    while(aw_worldui_part && walk->hook>=0){
        j=aw_worldui_part(walk->hook++,part,origin,angles);
        if(j<0){walk->hook=-1;break;}
        if(j && *part && *part!=m && (*part)->type==mod_brush)return 1;
    }
    if(cl.worldmodel!=m || !m->leafs)return 0;
    for(;;){
        if(walk->link)walk->link=walk->link->leafnext;
        while(!walk->link){
            if(++walk->leaf>m->numleafs)return 0;
            walk->link=m->leafs[walk->leaf].efrags;
        }
        e=walk->link->entity;
        if(e && e->efrag==walk->link && e->model && e->model!=m && e->model->type==mod_brush){
            *part=e->model;VectorCopy(e->origin,origin);VectorCopy(e->angles,angles);return 1;}
    }
}
/* MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): the room's picture from above, the way the original's and OpenMW's
 * local map is made (OpenMW apps/openmw/mwrender/localmap.cpp: an orthographic camera straight down over the room's
 * box; the room's own surfaces textured, no actors; a fixed light from (-0.3, -0.3, 0.7), diffuse 0.7 and ambient 0.3;
 * a face turned away from the camera is not drawn). Made when the map opens from the faces the room draws: the world
 * model's and the room's parts (local_part_next). Every face that looks up is filled with its texture at the mip level
 * of the picture's scale, shaded through the colour map's row for that light on its slope; the highest surface wins (a
 * 16-bit height a pixel while the picture is made, freed after). Sky faces are left out, and a see-through texture's
 * holes (index 255) stay open. */
#define LOCAL_PAINT_CORNERS 64
static unsigned short *local_z;        /* the heights while the picture is made */
static float local_zbase,local_zscale;
#define LOCAL_FADE_BYTES ((LOCAL_FOG_STEPS+1)*256)
static byte *local_fade;   /* a palette index under each fog step (local_fog_make), after local_shown in its block */
static int local_waters;                           /* water faces met in the solid pass */
/* the whole numbers above and below V, and V in 16.16 or 1/256ths, without a maths library call (on the A1200 floor and
 * ceil go to the system's maths library: tens of thousands of calls a picture); V within +-1,000,000,000 */
static int local_ceil(float v){int i=(int)v;return (float)i<v?i+1:i;}
static int local_floor(float v){int i=(int)v;return (float)i>v?i-1:i;}
static long local_fix(float v){return v>1e9f?1000000000L:v<-1e9f?-1000000000L:(long)v;}
/* the faces FIRST .. FIRST+COUNT-1 of M on the picture, placed by ORIGIN and ANGLES (NULL: where they lie); adds the
 * faces drawn and the pixels written. WATER 0 draws the solid faces, 1 (after every solid face) the water's: what lies
 * under a water face shows through it a quarter darker, and where nothing lies under it the water's own colour shows
 * (OpenMW draws its water over the map see-through: the walkways under a channel's water show) */
static void local_paint(model_t *m,int first,int count,const float *origin,const float *angles,int water,int *faces,
                        long *written){
    static const float sun[3]={-.36650f,-.36650f,.85518f};   /* OpenMW's map light (-0.3, -0.3, 0.7), unit length */
    float px[LOCAL_PAINT_CORNERS],py[LOCAL_PAINT_CORNERS],pz[LOCAL_PAINT_CORNERS],ps[LOCAL_PAINT_CORNERS],
          pt[LOCAL_PAINT_CORNERS];const float *pv[LOCAL_PAINT_CORNERS];
    vec3_t forward,right,up,turn;int i,j,c;
    if(origin){VectorCopy(angles,turn);AngleVectors(turn,forward,right,up);}
    for(i=first;i<first+count && i<m->numsurfaces;i++){
        msurface_t *s=&m->surfaces[i];mtexinfo_t *ti=s->texinfo;texture_t *tex;const byte *data,*cmap;
        float n[3],light,area=0,det,x1,y1,x2,y2,dsx,dsy,dtx,dty,dzx,dzy,tpp,top=1e9f,bottom=-1e9f,leftmost=1e9f,
              rightmost=-1e9f,shrink,inv_w,inv_h,sign;const float *pn;
        int k=1,mip,w,h,pow2,fence,y,ya,yb,row;long ds16,dt16,dz8;
        if(!water && (s->flags&SURF_DRAWTURB))local_waters++;   /* the water pass runs only when there is water */
        if(!s->plane || s->numedges<3 || s->numedges>LOCAL_PAINT_CORNERS || !ti || !(tex=ti->texture) ||
           (s->flags&SURF_DRAWSKY) || !(s->flags&SURF_DRAWTURB)!=!water || tex->width<1 || tex->height<1)continue;
        /* the face's height only, to know whether it looks up (the whole normal is for the faces drawn) */
        sign=s->flags&SURF_PLANEBACK?-1.0f:1.0f;pn=s->plane->normal;
        if((origin?forward[2]*pn[0]-right[2]*pn[1]+up[2]*pn[2]:pn[2])*sign<.02f)
            continue;                                      /* a wall seen edge on, or a face looking down */
        /* the corners on the picture first: most faces that look up reach no pixel centre, and their texture and
         * height are never needed */
        for(j=0;j<s->numedges;j++){
            int se=m->surfedges[s->firstedge+j],e=se<0?-se:se;const float *v;float x,yy;
            pv[j]=v=m->vertexes[m->edges[e].v[se<0?1:0]].position;
            if(origin){x=origin[0]+forward[0]*v[0]-right[0]*v[1]+up[0]*v[2];yy=origin[1]+forward[1]*v[0]-right[1]*v[1]+up[1]*v[2];}
            else{x=v[0];yy=v[1];}
            local_turn(&x,&yy);   /* MAP-LOCAL-NORTH: the texture's place on the face stays the unturned corner's (pv) */
            px[j]=local_ox+(x-local_vmin[0])*local_scale;py[j]=local_oy+(local_vmax[1]-yy)*local_scale;
            if(py[j]<top)top=py[j];
            if(py[j]>bottom)bottom=py[j];
            if(px[j]<leftmost)leftmost=px[j];
            if(px[j]>rightmost)rightmost=px[j];
        }
        /* off the picture, or between the pixel centres (most of a room's small parts): nothing to draw, found before
         * the slopes' divisions (a range outside +-1,000,000 pixels, or not a number, is no face) */
        if(!(top>=-1e6f && bottom<=1e6f && leftmost>=-1e6f && rightmost<=1e6f) || rightmost<.5f ||
           leftmost>LOCAL_W-.5f)continue;
        ya=local_ceil(top-.5f);                            /* the first pixel row (column) whose centre is in the face's */
        if(!((float)ya+.5f<bottom) || !((float)local_ceil(leftmost-.5f)+.5f<rightmost))continue;   /* extent: none */
        yb=local_ceil(bottom-.5f)-1;
        if(ya<0)ya=0;
        if(yb>LOCAL_H-1)yb=LOCAL_H-1;
        if(ya>yb)continue;
        for(j=0;j<s->numedges;j++){
            const float *v=pv[j];
            ps[j]=DotProduct(v,ti->vecs[0])+ti->vecs[0][3];pt[j]=DotProduct(v,ti->vecs[1])+ti->vecs[1][3];
            pz[j]=((origin?origin[2]+forward[2]*v[0]-right[2]*v[1]+up[2]*v[2]:v[2])-local_zbase)*local_zscale;
        }
        if(origin)for(c=0;c<3;c++)n[c]=(forward[c]*pn[0]-right[c]*pn[1]+up[c]*pn[2])*sign;
        else for(c=0;c<3;c++)n[c]=pn[c]*sign;
        /* MAP-LOCAL-NORTH: OpenMW gives its map light in the map camera's own frame (components/sceneutil/
         * lightmanager.cpp 63 sets sun.position as it is, where the scene's sun is turned into the view first, 287;
         * the map camera's up is the room's north, localmap.cpp 413), so in a turned room a slope is lit as the picture
         * shows it: the face's normal turned with the picture */
        if(local_turned){float nx=n[0];n[0]=local_cos*nx-local_sin*n[1];n[1]=local_sin*nx+local_cos*n[1];}
        /* the texture, height and picture are each a plane over the face: their slopes from its largest corner
         * triangle on the picture */
        for(j=1;j+1<s->numedges;j++){
            det=(px[j]-px[0])*(py[j+1]-py[0])-(px[j+1]-px[0])*(py[j]-py[0]);
            if(fabs(det)>fabs(area)){area=det;k=j;}
        }
        if(fabs(area)<1e-4f)continue;                      /* under a hundredth of a pixel across */
        x1=px[k]-px[0];y1=py[k]-py[0];x2=px[k+1]-px[0];y2=py[k+1]-py[0];det=area;
        dsx=((ps[k]-ps[0])*y2-(ps[k+1]-ps[0])*y1)/det;dsy=(x1*(ps[k+1]-ps[0])-x2*(ps[k]-ps[0]))/det;
        dtx=((pt[k]-pt[0])*y2-(pt[k+1]-pt[0])*y1)/det;dty=(x1*(pt[k+1]-pt[0])-x2*(pt[k]-pt[0]))/det;
        dzx=((pz[k]-pz[0])*y2-(pz[k+1]-pz[0])*y1)/det;dzy=(x1*(pz[k+1]-pz[0])-x2*(pz[k]-pz[0]))/det;
        /* the mip level: the smallest whose texels are no finer than about a pixel */
        tpp=dsx*dsx+dtx*dtx;if(dsy*dsy+dty*dty>tpp)tpp=dsy*dsy+dty*dty;
        for(mip=0;mip<MIPLEVELS-1 && tpp>1.5f*(float)(1<<(2*mip));mip++){}
        while(mip>0 && (!tex->offsets[mip] || (tex->width>>mip)<1 || (tex->height>>mip)<1))mip--;
        w=tex->width>>mip;h=tex->height>>mip;data=(const byte *)tex+tex->offsets[mip];
        pow2=!(w&(w-1)) && !(h&(h-1));fence=tex->name[0]=='{';shrink=1.0f/(float)(1<<mip);
        inv_w=1.0f/(float)w;inv_h=1.0f/(float)h;
        light=DotProduct(n,sun);light=.3f+.7f*(light>0?light:0);
        row=(int)((1-light)*60+.5f);if(row<0)row=0;else if(row>VID_GRADES-1)row=VID_GRADES-1;
        cmap=vid.colormap+row*256;
        ds16=local_fix(dsx*shrink*65536.0f);dt16=local_fix(dtx*shrink*65536.0f);dz8=local_fix(dzx*256.0f);
        (*faces)++;
        for(y=ya;y<=yb;y++){
            float yc=y+.5f,left=1e9f,rightx=-1e9f,su,tv;int xa,xb,x;long s16,t16,z8;
            byte *pic=local_pixels+y*LOCAL_W;unsigned short *zrow=local_z+y*LOCAL_W;
            for(j=0;j<s->numedges;j++){
                int b=j+1<s->numedges?j+1:0;
                if((py[j]<=yc && yc<py[b]) || (py[b]<=yc && yc<py[j])){
                    float cross=px[j]+(yc-py[j])*(px[b]-px[j])/(py[b]-py[j]);
                    if(cross<left)left=cross;
                    if(cross>rightx)rightx=cross;
                }
            }
            if(left>rightx)continue;
            xa=local_ceil(left-.5f);xb=local_ceil(rightx-.5f)-1;
            if(xa<0)xa=0;
            if(xb>LOCAL_W-1)xb=LOCAL_W-1;
            if(xa>xb)continue;
            /* at the first pixel's centre, in texels of the mip level (brought into the texture's first tile so the
             * 16.16 steps cannot overflow), and the height in 1/256ths */
            su=(ps[0]+(xa+.5f-px[0])*dsx+(yc-py[0])*dsy)*shrink;
            tv=(pt[0]+(xa+.5f-px[0])*dtx+(yc-py[0])*dty)*shrink;
            if(!(su>-1e8f && su<1e8f))su=0;
            if(!(tv>-1e8f && tv<1e8f))tv=0;
            su-=(float)local_floor(su*inv_w)*w;tv-=(float)local_floor(tv*inv_h)*h;
            s16=local_fix(su*65536.0f);t16=local_fix(tv*65536.0f);
            z8=local_fix((pz[0]+(xa+.5f-px[0])*dzx+(yc-py[0])*dzy)*256.0f);
            for(x=xa;x<=xb;x++,s16+=ds16,t16+=dt16,z8+=dz8){
                long z=z8>>8;int u=(int)(s16>>16),v=(int)(t16>>16);byte texel;
                if(z<1)z=1;else if(z>65535)z=65535;
                if(z<zrow[x] || (water && z==zrow[x]))continue;
                if(pow2)texel=data[(v&(h-1))*w+(u&(w-1))];
                else{u%=w;v%=h;if(u<0)u+=w;if(v<0)v+=h;texel=data[v*w+u];}
                if(fence && texel==255)continue;
                if(water && zrow[x])pic[x]=vid.colormap[(VID_GRADES/4)*256+pic[x]];   /* seen through */
                else pic[x]=cmap[texel];
                zrow[x]=(unsigned short)z;(*written)++;
            }
        }
    }
}
/* the room's picture into local_pixels and local_shown, made from the world model M and the room's parts: 1 made, 0
 * not (aw_map_picture 0, no colour map, no memory, or no face with a texture: the outline plan is made instead).
 * FACES, PARTS and WRITTEN count what it drew */
static int local_picture(model_t *m,int *faces,int *parts,long *written){
    int i,j,water,background=local_lut[0];model_t *part=NULL;float origin[3],angles[3],height;
    if(aw_map_picture.value==0 || !vid.colormap)return 0;
    if(!(local_z=(unsigned short *)AW_TryCalloc((unsigned long)(LOCAL_W*LOCAL_H),sizeof(*local_z))))return 0;
    /* the room's heights from 256 units under its box into 1 .. 65,535 (at most 16 steps a unit) */
    height=m->maxs[2]-m->mins[2];if(!(height>=0 && height<1e6f))height=0;
    local_zbase=m->mins[2]-256;local_zscale=60000.0f/(height+512);if(local_zscale>16)local_zscale=16;
    memset(local_pixels,background,LOCAL_W*LOCAL_H);local_waters=0;
    for(water=0;water<2 && (!water || local_waters);water++){   /* the solid faces, then the water's over them */
        local_walk_t walk={0,0,NULL};
        local_paint(m,m->firstmodelsurface,m->nummodelsurfaces,NULL,NULL,water,faces,written);
        while(local_part_next(m,&walk,&part,origin,angles)){
            local_paint(part,part->firstmodelsurface,part->nummodelsurfaces,origin,angles,water,faces,written);
            if(!water)(*parts)++;
        }
    }
    free(local_z);local_z=NULL;
    if(!*written || !(local_shown=(byte *)AW_TryMalloc(LOCAL_W*LOCAL_H+LOCAL_FADE_BYTES))){
        memset(local_pixels,0,LOCAL_W*LOCAL_H);*faces=*parts=0;*written=0;return 0;}
    /* the fog's steps: the colour map's rows a quarter darker each, unexplored the fog's colour; the room's empty
     * background as the plan's (local_lut) */
    local_fade=local_shown+LOCAL_W*LOCAL_H;
    for(j=0;j<=LOCAL_FOG_STEPS;j++)for(i=0;i<256;i++)
        local_fade[j*256+i]=!j?(byte)i:j==LOCAL_FOG_STEPS?local_lut[LOCAL_FOG_STEPS<<LOCAL_FOG_SHIFT]:
            vid.colormap[(j*VID_GRADES/LOCAL_FOG_STEPS)*256+i];
    for(j=0;j<=LOCAL_FOG_STEPS;j++)local_fade[j*256+background]=local_lut[j<<LOCAL_FOG_SHIFT];
    memcpy(local_shown,local_pixels,LOCAL_W*LOCAL_H);
    return 1;
}
/* MAP-LOCAL-NORTH: the turn on the console, in tenths of a degree, when the room has one */
static void local_north_said(void){
    long tenths=(long)(local_north*10+.5f);
    if(local_turned)Con_Printf("Local map: %s turned %ld.%ld degrees by its north marker.\n",sv.name,tenths/10,tenths%10);
}
static void local_build(void){
    model_t *m=sv.worldmodel,*part=NULL;int i,j,edges=0,faces=0,parts=0,seams=0,*seam=NULL;long written=0;
    float w,h,origin[3],angles[3];double t0=Sys_FloatTime();
    static const unsigned char rgb[LOCAL_WHAT][3]={{15,20,23},{232,214,160},{110,92,58}},fog[3]={20,18,14};
    local_free();
    local_w=view_w;local_h=view_h;   /* MAP-VERSION-2-DEFAULT-68: the picture of the version open */
    /* MAP-LOCAL-PICTURE: a room whose world model has no face of its own (a CHIM room's shell) is still drawn from its
     * placements; a room with nothing to draw shows no plan, as before */
    if(!sv.active || !m || m->type!=mod_brush || !AW_Interior())return;
    local_min[0]=m->mins[0];local_min[1]=m->mins[1];local_max[0]=m->maxs[0];local_max[1]=m->maxs[1];
    w=local_max[0]-local_min[0];h=local_max[1]-local_min[1];
    if(!(w>=1 && h>=1 && w<1e6f && h<1e6f))return;
    /* MAP-LOCAL-NORTH: the room's turn, and the box the turned room fills (OpenMW grows its map's box by the turned
     * corners, localmap.cpp 323-335; this picture is fitted to the turned box alone) */
    local_centre[0]=(local_min[0]+local_max[0])*.5f;local_centre[1]=(local_min[1]+local_max[1])*.5f;
    local_north=local_north_of(m->entities);local_turned=local_north!=0;local_cos=1;local_sin=0;
    local_vmin[0]=local_min[0];local_vmin[1]=local_min[1];local_vmax[0]=local_max[0];local_vmax[1]=local_max[1];
    if(local_turned){
        float ex,ey;
        Q_SinCosDeg(local_north,&local_sin,&local_cos);
        ex=(fabs(local_cos)*w+fabs(local_sin)*h)*.5f;ey=(fabs(local_sin)*w+fabs(local_cos)*h)*.5f;
        local_vmin[0]=local_centre[0]-ex;local_vmax[0]=local_centre[0]+ex;
        local_vmin[1]=local_centre[1]-ey;local_vmax[1]=local_centre[1]+ey;
        w=2*ex;h=2*ey;
    }
    if(!(local_pixels=(byte *)AW_TryMalloc(LOCAL_W*LOCAL_H)))return;
    memset(local_pixels,0,LOCAL_W*LOCAL_H);
    for(i=0;i<LOCAL_WHAT;i++)for(j=0;j<=LOCAL_FOG_STEPS;j++)
        local_lut[i|(j<<LOCAL_FOG_SHIFT)]=(byte)AW_UIColor(rgb[i][0]+(fog[0]-rgb[i][0])*j/LOCAL_FOG_STEPS,
            rgb[i][1]+(fog[1]-rgb[i][1])*j/LOCAL_FOG_STEPS,rgb[i][2]+(fog[2]-rgb[i][2])*j/LOCAL_FOG_STEPS);
    local_scale=(LOCAL_W-8)/w<(LOCAL_H-8)/h?(LOCAL_W-8)/w:(LOCAL_H-8)/h;
    local_ox=(LOCAL_W-w*local_scale)*.5f;local_oy=(LOCAL_H-h*local_scale)*.5f;
    if(local_picture(m,&faces,&parts,&written)){
        local_room=1;strncpy(local_name,sv.name,sizeof(local_name)-1);local_name[sizeof(local_name)-1]=0;
        Con_Printf("Local map: %s, a picture of %d faces (%d parts), %ld pixels written, %d bytes (%d while made), %d ms.\n",
            sv.name,faces,parts,written,2*LOCAL_W*LOCAL_H+LOCAL_FADE_BYTES,3*LOCAL_W*LOCAL_H,
            (int)((Sys_FloatTime()-t0)*1000));
        local_north_said();
        return;
    }
    /* the seams: every face of the file once (a part placed twice is still one model); an int an edge while the plan is
     * made (the Census office: 24,547 edges, 98,188 bytes), freed before the map shows; without the memory every edge is
     * drawn, as before */
    if(m->numedges>0 && (seam=(int *)AW_TryCalloc((unsigned long)m->numedges,sizeof(int)))!=NULL){
        for(i=0;i<m->numsurfaces;i++){
            msurface_t *s=&m->surfaces[i];int key;
            if(!s->plane || s->numedges<2 || !m->planes)continue;
            key=(int)(s->plane-m->planes)*2+(s->flags&SURF_PLANEBACK?1:0)+1;
            for(j=0;j<s->numedges;j++){
                int se=m->surfedges[s->firstedge+j],e=se<0?-se:se;
                if(e>=m->numedges)continue;
                if(!seam[e])seam[e]=key;
                else if(seam[e]==key){seam[e]=-1;seams++;}
            }
        }
    }
    local_faces(m,m->firstmodelsurface,m->nummodelsurfaces,NULL,NULL,seam,&faces,&edges);
    {
        local_walk_t walk={0,0,NULL};
        while(local_part_next(m,&walk,&part,origin,angles)){
            /* a part of this file shares its faces' tables; one of another file is drawn without the seam table */
            local_faces(part,part->firstmodelsurface,part->nummodelsurfaces,origin,angles,
                        part->surfedges==m->surfedges && part->edges==m->edges?seam:NULL,&faces,&edges);
            parts++;
        }
    }
    free(seam);
    if(m->numsurfaces<1 && !parts){local_free();return;}
    local_room=1;strncpy(local_name,sv.name,sizeof(local_name)-1);local_name[sizeof(local_name)-1]=0;
    Con_Printf("Local map: %s, %d faces (%d parts), %d edges, %d seams left out, %d bytes, %d ms.\n",sv.name,faces,parts,
        edges,seams,LOCAL_W*LOCAL_H,(int)((Sys_FloatTime()-t0)*1000));
    local_north_said();
}
/* outdoors: the zoom where about 3 x 3 cells fill the window, centred on the player */
static void local_zoom(void){
    float cells=map_w*(3*AW_MAPFOG_CELL)/(float)(map_bounds[2]-map_bounds[0]),want=cells/(view_w-2),base;int z;
    zoom=0;map_fit();base=map_step;
    for(z=0;z<5 && base/(1<<(z+1))>=want*.75f;z++){}
    zoom=z;map_fit();map_player();
}
/* MAP-WORLD-TAB-BLANK-67: the in-game World view, the first time it shows the player in a game, is centred on the player
 * (OpenMW centres its world map on the player: mapwindow.cpp MapWindow::centerView) at the closest zoom, at most the
 * Local view's, that still holds all the explored land around the player. It used to open at the whole-island fit
 * (zoom 0: about 3 pixels a cell), where a new game's explored land is a few pixels wide and lies under the player's
 * 16-pixel arrow: the World tab looked empty until the Local view had changed the zoom (v0.0.66-dev2 to v0.0.67-dev1,
 * since the explored land hides the rest). Later showings keep the player's zoom and only centre on the player. */
static void map_explored_view(void){
    const float square=AW_MAPFOG_CELL/AW_MAPFOG_GRID;float kx,ky,rx,ry,base;int z,top;
    local_zoom();top=zoom;                     /* about 3 x 3 cells, on the player: nothing explored yet stays here */
    if(fog_x1<fog_x0)return;
    kx=map_w/(float)(map_bounds[2]-map_bounds[0]);ky=map_h/(float)(map_bounds[3]-map_bounds[1]);
    /* map pixels from the player to the farthest explored edge, across and up or down */
    rx=player_x-(fog_gx0+fog_x0)*square;if((fog_gx0+fog_x1+1)*square-player_x>rx)rx=(fog_gx0+fog_x1+1)*square-player_x;
    ry=player_y-(fog_gy0+fog_y0)*square;if((fog_gy0+fog_y1+1)*square-player_y>ry)ry=(fog_gy0+fog_y1+1)*square-player_y;
    rx*=kx;ry*=ky;
    zoom=0;map_fit();base=map_step;
    /* half the view less a margin (version 1: 156 x 77 pixels, so 150 x 74) */
    for(z=top;z>0;z--)if(rx*(1<<z)<=(view_w/2-6)*base && ry*(1<<z)<=(view_h/2-3)*base)break;
    zoom=z;map_fit();map_player();
}
/* the in-game World view placed on the player once a game (open_map, the World tab, the IN-GAME button all lead here:
 * AW_WorldUIDraw calls it before the view is drawn); afterwards centred on the player at each open (open_map) */
static void map_world_place(void){
    if(map_world_placed || teleport_mode || !marker || map_local || !map_in_game())return;
    map_explored_view();map_world_placed=1;
}
static void map_set_local(int local){
    map_local=local && !teleport_mode;
    if(!AW_Interior())map_local_choice=map_local;
    if(map_local && !local_room && !AW_Interior() && marker)local_zoom();
    else if(!map_local && !marker)map_home();
}
/* MAP-VERSION-2-DEFAULT-68: the version this opening shows and its picture's rectangle */
static void map_view_set(void){
    map_v2=aw_map_version.value!=1 && !teleport_opening;
    if(map_v2){
        view_x=4+AW_UI_FRAME_EDGE;view_y=MAPV2_MAP_BOX_Y+AW_UI_FRAME_EDGE;
        view_w=312-2*AW_UI_FRAME_EDGE;view_h=MAPV2_MAP_BOX_H-2*AW_UI_FRAME_EDGE;
    }else{view_x=4;view_y=19;view_w=312;view_h=154;}
}
/* MAP-VERSION-2-DEFAULT-68: the title, as the original names the cell the player is in (OpenMW mwworld/worldimp.cpp
 * World::getCellName, the map window's caption through mwgui/windowmanagerimp.cpp changeCell): a room's own name (its
 * map's _aw_cell_id, aw_hud.c AW_HudPlayerCell), outdoors the cell's own name, else its region's name exactly as the
 * game data has it (aw_world.c AW_CellNameAt: no expansion tag), else the GMST sDefaultCellname's value, "Wilderness";
 * "Map" (the GMST sMap) when neither the room nor an outdoor position is known. Then its font: the game's own (the
 * inventory title's) when it fits the plaque, else the console glyphs (aw_layout.c AW_LayoutTitle). Once an opening. */
static void map_title_set(void){
    long x=0,y=0;char id[64];const char *region,*name;float p[3];int game_w;
    switch(AW_HudPlayerCell(&x,&y,id,sizeof(id),&region)){
    case 2:name=id;break;
    case 1:p[0]=(x+.5f)*8192.0f;p[1]=(y+.5f)*8192.0f;p[2]=0;name=AW_CellNameAt(p);if(!name || !*name)name="Wilderness";break;
    default:name="Map";
    }
    strncpy(map_name,name,sizeof(map_name)-1);map_name[sizeof(map_name)-1]=0;
    AW_UISmallBegin();game_w=AW_UIWidth(map_name);AW_UISmallEnd();
    AW_LayoutTitle(&map_name_fit,308,game_w,(int)strlen(map_name));
}
static void open_map(void){
    FILE *f=NULL;int size,i,off,version;byte *p;
    if(!menu_allowed(AW_MENU_MAP))return;   /* the teleport map checked the full rule before calling */
    map_view_set();
    map_in_game();
    size=COM_FOpenFile("world/map.awm",&f);
    if(!f || size<32 || size>MAP_MAX)goto bad;
    map_data=(byte *)AW_TryMalloc(size);if(!map_data)goto bad;
    if(fread(map_data,1,size,f)!=(size_t)size)goto bad;
    fclose(f);f=NULL;p=map_data;
    if(!memcmp(p,"AWM1",4))version=1;else if(!memcmp(p,"AWM2",4))version=2;else goto bad;
    lava_count=0;lava_pools=lava_points=NULL;
    map_w=p[4]+(p[5]<<8);map_h=p[6]+(p[7]<<8);area_count=(int)u32(p+24);
    if(map_w<1 || map_w>512 || map_h<1 || map_h>512 || area_count<0 || area_count>8)goto bad;
    off=32+area_count*60;map_ocean=(int)u32(p+28);if(map_ocean<0 || map_ocean>255)goto bad;
    if(version==1?size!=off+map_w*map_h:
       (size<off+map_w*map_h || !lava_section(map_data+off+map_w*map_h,size-off-map_w*map_h)))goto bad;
    for(i=0;i<4;i++){map_bounds[i]=(int32_t)u32(p+8+i*4);if(map_bounds[i]<-2000000 || map_bounds[i]>2000000)goto bad;}
    if(map_bounds[2]<=map_bounds[0] || map_bounds[3]<=map_bounds[1])goto bad;
    marker=0;
    for(i=0;i<area_count;i++){
        p=map_data+32+i*60;if(!memchr(p,0,16) || !memchr(p+16,0,32))goto bad;
        memcpy(areas[i].id,p,16);memcpy(areas[i].title,p+16,32);areas[i].x=f32(p+48);areas[i].y=f32(p+52);areas[i].scale=f32(p+56);
        if(!(areas[i].scale>=.0009765625f && areas[i].scale<=100 && areas[i].x>=-2000000 && areas[i].x<=2000000 &&
             areas[i].y>=-2000000 && areas[i].y<=2000000))goto bad;
    }
    update_player();map_pixels=map_data+off;
    map_fog_build();map_places_load();local_build();   /* the mask first: the places test their cells against it */
    if(!map_view_ready){map_home();map_view_ready=1;}else map_fit();
    /* stage 3: inside, always the room's own map; outdoors the view last chosen there */
    if(local_room){
        map_local=1;
        AW_MapFogRoomReveal(sv.name,svs.clients[0].edict->v.origin[0],svs.clients[0].edict->v.origin[1],local_min,local_max);
    }else{map_local=0;if(map_local_choice && marker)map_set_local(1);}
    /* MAP-WORLD-TAB-BLANK-67: the World view, once placed in this game, opens centred on the player at the zoom kept
     * (OpenMW MapWindow::centerView); its first placement waits for the first draw (map_world_place) */
    if(map_world_placed && !map_local && marker && map_in_game())map_player();
    if(map_v2)map_title_set();
    mm_close_all();mm_max();mm_migrate();
    opened(1);
    if(marker)Con_Printf("World map position: %ld %ld %ld (%s).\n",(long)player_x,(long)player_y,(long)player_z,sv.name);
    Con_Printf("World map: %ld bytes on demand; %s position.\n",(long)size,marker?"exterior":"no exterior");
    if(version==2)Con_Printf("World map v2: %d lava pools.\n",lava_count);
    return;
 bad:
    if(f)fclose(f);
    free(map_data);map_data=map_pixels=NULL;lava_pools=lava_points=NULL;lava_count=0;
    Con_Printf("World map missing, invalid, or not enough memory.\n");
}
#ifdef AW_PIT_LINK
/* Rebound keys reach the same commands. The game-font box can be seen
 * in a full view and never takes focus from the ongoing match. */
static int pit_window_refused(const char *line){
    if(!AW_PitOwnsInput())return 0;
    AW_UIHeldNotice(line,2.5,2.0);
    if(key_dest==key_console)Con_Printf("%s\n",line);
    return 1;
}
#endif
/* M follows the current HUD preference; explicit teleport remains independent. */
static void open_normal_map(void){
#ifdef AW_PIT_LINK
    if(pit_window_refused("Map is disabled in the Vivec Arena mode."))return;
#endif
    /* a script's DisablePlayerControls keeps the player's own windows shut (OpenMW playercontrols.lua uiAllowed) */
    if(!menu_allowed(AW_MENU_MAP) || !AW_ControlAllowed(AW_CONTROL_PLAYER))return;
    Cvar_SetValue(aw_map_mode.name,AW_DebugOverlaysEnabled() && map_debug_enabled()?0:1);
    open_map();
}
static int normal_teleport_enabled(void){
    return !teleport_mode && map_debug_enabled() && !map_in_game() && AW_DebugOverlaysEnabled();
}
static int teleport_button_y(void){return teleport_mode?184:156;}
static int teleport_button_hit(void){
    int y=teleport_button_y();
    return teleport_selected && (teleport_mode || normal_teleport_enabled()) &&
        mouse_x>=TELEPORT_X && mouse_x<TELEPORT_X+TELEPORT_W && mouse_y>=y && mouse_y<y+TELEPORT_H;
}
static int clear_button_hit(void){   /* version 1's MARKERS button (version 2: its footer tab) */
    return !map_v2 && mouse_x>=CLEAR_X && mouse_x<CLEAR_X+CLEAR_W && mouse_y>=CLEAR_Y && mouse_y<CLEAR_Y+CLEAR_H;
}
/* the pointer over the map picture (MAP-VERSION-2-DEFAULT-68: the version open's rectangle) */
static int in_view(void){return mouse_x>=view_x && mouse_x<view_x+view_w && mouse_y>=view_y && mouse_y<view_y+view_h;}
/* Both picks use the exact AWM1 texture-to-original-source transform. */
static int map_source_at(float point[3]){
    float px=map_x-(view_w/2)*map_step+(mouse_x-view_x)*map_step;
    float py=map_y-(view_h/2)*map_step+(mouse_y-view_y)*map_step;
    if(!in_view() || px<0 || px>=map_w || py<0 || py>=map_h)return 0;
    point[0]=map_bounds[0]+px*(map_bounds[2]-map_bounds[0])/map_w;
    point[1]=map_bounds[3]-py*(map_bounds[3]-map_bounds[1])/map_h;
    point[2]=0;return 1;
}
/* MAP-MULTI-MARKERS-66 and NAV-HOT-MARKER-COMPASS-66: the player's named markers (up to aw_map_markers_max, 256 by
 * default) and the one hot marker, kept by aw_mapmarks.c and saved in their own block (AWMK). On the map: right click
 * on the map sets a named marker at once (named after the region, else the nearest place); left click on a marker
 * opens its box (the name, OK / Cancel / Delete); left drag pans; H sets the hot marker at the pointer (H on it
 * clears it); K (or the MARKERS button) opens the Markers menu. The old single marker (globals
 * amiwind:map:marker:x/y/ready) becomes marker 1 once. Every box is laid out by the box pipeline (AW_MsgBoxPlan). */
static cvar_t aw_map_markers_max={"aw_map_markers_max","256",true};
static cvar_t aw_compass={"aw_compass","0",true};
#define MM_ROWS 10
static int mm_edit=-1,mm_edit_len,mm_menu,mm_sort,mm_confirm;
static char mm_text[AW_MAPMARK_NAME+1];
static aw_listbox_t mm_box;
/* while the menu is open (one block of 3 KB, taken when it opens, freed when it closes): the rows' sorted order, the
 * rows the Find line keeps, and the region names looked up when it opens or changes */
static int *mm_order,*mm_shown;
static const char **mm_regions;
static void *mm_block;
static const char *const mm_edit_buttons[3]={"OK","Cancel","Delete"};
static const char *const mm_menu_buttons[6]={"Centre","Rename","Follow","Delete","Remove all","Close"};
static const char *const mm_yes_no[2]={"Yes","No"};
static void mm_max(void){AW_MapMarksSetMax((int)aw_map_markers_max.value);}
static void source_to_screen(float x,float y,int *mx,int *my){
    float left=map_x-(view_w/2)*map_step,top=map_y-(view_h/2)*map_step;
    float px=(x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]),py=(map_bounds[3]-y)*map_h/(map_bounds[3]-map_bounds[1]);
    *mx=view_x+(int)((px-left)/map_step);*my=view_y+(int)((py-top)/map_step);
}
static int map_point_inside(float x,float y){
    return x>=map_bounds[0] && x<map_bounds[2] && y>map_bounds[1] && y<=map_bounds[3];
}
/* the default name: the region at the point, else the nearest known place of the open map, else "Marker N" */
static const char *mm_default_name(const float *point){
    const char *r=AW_RegionNameAt(point);int i,best=-1;float bd=0,d;
    if(r && *r)return r;
    for(i=0;i<map_place_count;i++){
        d=(map_places[i].x-point[0])*(map_places[i].x-point[0])+(map_places[i].y-point[1])*(map_places[i].y-point[1]);
        if(best<0 || d<bd){best=i;bd=d;}
    }
    return best>=0?map_places[best].name:NULL;
}
/* the old single marker (MAP-MARKER-29, globals) carried into the list once */
static void mm_migrate(void){
    float p[3];
    if(AW_StateGet(&aw_state,AW_GLOBAL,marker_keys[2])!=1)return;
    p[0]=(float)AW_StateGet(&aw_state,AW_GLOBAL,marker_keys[0]);p[1]=(float)AW_StateGet(&aw_state,AW_GLOBAL,marker_keys[1]);p[2]=0;
    if(AW_MapMarkAdd(p[0],p[1],mm_default_name(p))>=0){
        AW_StateSet(&aw_state,AW_GLOBAL,marker_keys[2],0);Con_Printf("Map marker: the old marker is marker %d now.\n",AW_MapMarksCount());
    }
}
/* MAP-WORLD-TAB-BLANK-67: a loaded or a new game places the in-game World view on the player again (map_world_place) */
static void mm_loaded(void){AW_MapMarksLoaded();mm_max();mm_migrate();map_world_placed=0;}
static void mm_reset(void){mm_close_all();AW_MapMarksReset();map_world_placed=0;}
static int mm_at_pointer(void){
    int i,mx,my,d,best=17,hit=-1;const aw_mapmark_t *m;
    for(i=0;(m=AW_MapMark(i))!=NULL;i++){
        if(!map_point_inside(m->x,m->y))continue;
        source_to_screen(m->x,m->y,&mx,&my);d=(mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y);
        if(d<best){best=d;hit=i;}
    }
    return hit;
}
static int mm_hot_at_pointer(void){
    float x,y;int mx,my;
    if(!AW_MapHotGet(&x,&y))return 0;
    source_to_screen(x,y,&mx,&my);return (mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y)<17;
}
static void place_marker(void){
    float point[3];int i;
    mm_max();
    if(!map_source_at(point)){marker_message="Outside map bounds";return;}
    point[0]=(float)minmax((int)floor(point[0]+.5f),map_bounds[0],map_bounds[2]-1);
    point[1]=(float)minmax((int)floor(point[1]+.5f),map_bounds[1]+1,map_bounds[3]);
    i=AW_MapMarkAdd(point[0],point[1],mm_default_name(point));
    if(i==-1){marker_message="Markers full (aw_map_markers_max)";return;}
    if(i<0){marker_message="Marker not set: not enough memory";return;}
    marker_message=NULL;
    Con_Printf("Map marker %d: %s at %ld %ld.\n",i+1,AW_MapMark(i)->name,(long)point[0],(long)point[1]);
}
static void mm_hot_key(void){
    float point[3];
    if(mm_hot_at_pointer()){AW_MapHotOff();marker_message="Hot marker cleared";return;}
    if(!map_source_at(point)){marker_message="Outside map bounds";return;}
    AW_MapHotSet((float)floor(point[0]+.5f),(float)floor(point[1]+.5f));marker_message="Hot marker set";
}
static void mm_centre(int i){
    const aw_mapmark_t *m=AW_MapMark(i);
    if(!m)return;
    if(map_local)map_set_local(0);
    map_x=(m->x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);
    map_y=(map_bounds[3]-m->y)*map_h/(map_bounds[3]-map_bounds[1]);
}
/* the Markers menu's rows: sorted by name or by region; the Find line filters on both (aw_listbox_rules.c) */
static int mm_casecmp(const char *a,const char *b){
    for(;*a || *b;a++,b++){int x=tolower((unsigned char)*a),y=tolower((unsigned char)*b);if(x!=y)return x-y;}
    return 0;
}
static const char *mm_region(int i){return mm_regions && mm_regions[i]?mm_regions[i]:"";}
static int mm_cmp(const void *a,const void *b){
    int i=*(const int *)a,j=*(const int *)b,c=0;
    if(mm_sort)c=mm_casecmp(mm_region(i),mm_region(j));
    if(!c)c=mm_casecmp(AW_MapMark(i)->name,AW_MapMark(j)->name);
    return c?c:i-j;
}
static const char *mm_label(void *ctx,int row){
    static char s[AW_MAPMARK_NAME+80];const aw_mapmark_t *m=AW_MapMark(mm_order[row]);
    (void)ctx;
    if(!m)return "";
    snprintf(s,sizeof(s),"%s %s",m->name,mm_region(mm_order[row]));return s;
}
static void mm_refresh(void){
    int i,n=AW_MapMarksCount(),keep=AW_ListBoxSelected(&mm_box);char search[AW_LISTBOX_SEARCH+1];
    float p[3];
    strcpy(search,mm_box.search);
    for(i=0;i<n;i++){
        mm_order[i]=i;
        if(mm_regions){p[0]=AW_MapMark(i)->x;p[1]=AW_MapMark(i)->y;p[2]=0;mm_regions[i]=AW_RegionNameAt(p);}
    }
    qsort(mm_order,(size_t)n,sizeof(int),mm_cmp);
    AW_ListBoxReset(&mm_box,n,mm_label,NULL,mm_shown,MM_ROWS);
    strcpy(mm_box.search,search);AW_ListBoxFilter(&mm_box);
    if(keep>=0 && keep<mm_box.shown_count)mm_box.selection=keep;
}
static void mm_menu_open(void){
    /* the tables hold the allowance (3 KB at the default 256), or the markers now when a lowered allowance left more */
    int room=AW_MapMarksMax()>AW_MapMarksCount()?AW_MapMarksMax():AW_MapMarksCount();
    if(mm_menu)return;
    if(room<1)room=1;
    mm_block=AW_TryMalloc((unsigned long)room*(2*sizeof(int)+sizeof(*mm_regions)));
    if(!mm_block){marker_message="Markers menu: not enough memory";return;}
    mm_regions=(const char **)mm_block;mm_order=(int *)(mm_regions+room);mm_shown=mm_order+room;
    mm_menu=1;mm_confirm=0;mm_edit=-1;drag=marker_click=0;mm_box.search[0]=0;mm_box.selection=0;
    AW_ListBoxReset(&mm_box,0,mm_label,NULL,mm_shown,MM_ROWS);mm_refresh();
}
static void mm_menu_close(void){free(mm_block);mm_block=NULL;mm_regions=NULL;mm_order=mm_shown=NULL;mm_menu=mm_confirm=0;}
static void mm_close_all(void){mm_menu_close();mm_edit=-1;}
static int mm_selected(void){int r=AW_ListBoxSelected(&mm_box);return r>=0?mm_order[r]:-1;}
static void mm_edit_open(int i){
    const aw_mapmark_t *m=AW_MapMark(i);
    if(!m)return;
    mm_edit=i;strcpy(mm_text,m->name);mm_edit_len=(int)strlen(mm_text);drag=marker_click=0;
}
static void mm_edit_close(int button){   /* 0 OK, 1 Cancel, 2 Delete */
    if(button==0)AW_MapMarkRename(mm_edit,mm_text);
    else if(button==2)AW_MapMarkDelete(mm_edit);
    mm_edit=-1;
    if(mm_menu)mm_refresh();
}
static void mm_delete(int i){if(AW_MapMarkDelete(i) && mm_menu)mm_refresh();}
/* the box pipeline (aw_msgbox_rules.c AW_MsgBoxPlan, SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72): a box of COUNT buttons in the
 * console font over LINES console lines of its own rows, which use the box's whole text width */
static int mm_measure(const char *label){return (int)strlen(label)*AW_ConsoleCharWidth();}
static void mm_frame(const char *const *labels,int count,int lines,aw_msgbox_plan_t *p){
    AW_MsgBoxPlan(p,count,labels,mm_measure,10,300-12-16,lines,320,200);
}
static int mm_button_at(const char *const *labels,int count,int lines){
    aw_msgbox_plan_t plan;
    mm_frame(labels,count,lines,&plan);return AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y);
}
static void mm_box_draw(const char *const *labels,int count,int lines,int frame[4]){
    int i,edge=AW_UIColor(202,165,96);aw_msgbox_plan_t plan;
    mm_frame(labels,count,lines,&plan);memcpy(frame,plan.frame,sizeof(plan.frame));
    AW_UIFill(frame[0],frame[1],frame[2],frame[3],edge);AW_UIFill(frame[0]+1,frame[1]+1,frame[2]-2,frame[3]-2,AW_UIColor(15,20,23));
    for(i=0;i<count;i++){
        const int *r=plan.rect[i];
        AW_UIFill(r[0],r[1]+5,r[2],12,AW_UIColor(44,36,20));
        text(r[0]+(r[2]-mm_measure(labels[i]))/2,r[1]+7,labels[i],r[0]+r[2]-1);
    }
}
static void mm_draw(void){
    int frame[4],i,y,cw=AW_ConsoleCharWidth();char line[AW_MAPMARK_NAME+80];
    if(mm_menu){
        mm_box_draw(mm_menu_buttons,6,MM_ROWS+2,frame);
        snprintf(line,sizeof(line),"MARKERS %d/%d  Sort: %s (Tab)",AW_MapMarksCount(),AW_MapMarksMax(),mm_sort?"region":"name");
        text(frame[0]+8,frame[1]+8,line,frame[0]+frame[2]-8);
        snprintf(line,sizeof(line),"Find: %s_",mm_box.search);text(frame[0]+8,frame[1]+18,line,frame[0]+frame[2]-8);
        for(i=0;i<MM_ROWS && mm_box.top+i<mm_box.shown_count;i++){
            int k=mm_order[mm_shown[mm_box.top+i]],right=frame[0]+frame[2]-8,rw;const char *reg=mm_region(k);
            y=frame[1]+28+i*10;
            if(mm_box.top+i==mm_box.selection)AW_UIFill(frame[0]+6,y-1,frame[2]-12,10,AW_UIColor(44,36,20));
            text(right-3*cw,y,"Del",right);
            rw=(int)strlen(reg)*cw;if(rw>(frame[2]-16)/2)rw=(frame[2]-16)/2;
            text(right-4*cw-rw,y,reg,right-4*cw);
            text(frame[0]+8,y,AW_MapMark(k)->name,right-5*cw-rw);
        }
        if(!mm_box.shown_count)text(frame[0]+8,frame[1]+28,AW_MapMarksCount()?"No marker matches":"No markers: right click on the map",frame[0]+frame[2]-8);
    }
    if(mm_confirm){
        mm_box_draw(mm_yes_no,2,1,frame);
        snprintf(line,sizeof(line),"Remove all %d markers?",AW_MapMarksCount());text(frame[0]+8,frame[1]+8,line,frame[0]+frame[2]-8);
    }
    if(mm_edit>=0){
        mm_box_draw(mm_edit_buttons,3,2,frame);
        text(frame[0]+8,frame[1]+8,"Marker name:",frame[0]+frame[2]-8);
        snprintf(line,sizeof(line),"%s_",mm_text);text(frame[0]+8,frame[1]+18,line,frame[0]+frame[2]-8);
    }
}
static void mm_remove_all(void){AW_MapMarksClear();mm_confirm=0;if(mm_menu)mm_refresh();marker_message="Markers removed";}
/* a key while a marker box or the menu is up: 1 when it took the key (every key, so the map under it rests) */
static int mm_key(int key){
    int b,frame[4];
    if(mm_edit>=0){
        if(key==K_ENTER)mm_edit_close(0);
        else if(key==K_ESCAPE)mm_edit_close(1);
        else if(key==K_BACKSPACE){if(mm_edit_len)mm_text[--mm_edit_len]=0;}
        else if(key==K_MOUSE1){if((b=mm_button_at(mm_edit_buttons,3,2))>=0)mm_edit_close(b);}
        else if(key>=32 && key<127 && mm_edit_len<AW_MAPMARK_NAME){mm_text[mm_edit_len++]=(char)key;mm_text[mm_edit_len]=0;}
        return 1;
    }
    if(mm_confirm){
        if(key==K_ENTER || key=='y' || key=='Y')mm_remove_all();
        else if(key==K_ESCAPE || key=='n' || key=='N')mm_confirm=0;
        else if(key==K_MOUSE1 && (b=mm_button_at(mm_yes_no,2,1))>=0){if(b==0)mm_remove_all();else mm_confirm=0;}
        return 1;
    }
    if(!mm_menu)return 0;
    if(key==K_ESCAPE){mm_menu_close();return 1;}
    if(key==K_TAB){mm_sort=!mm_sort;mm_refresh();return 1;}
    if(key==K_ENTER){if((b=mm_selected())>=0){mm_centre(b);mm_menu_close();}return 1;}
    if(key==K_DEL || (key==K_BACKSPACE && !mm_box.search[0])){if((b=mm_selected())>=0)mm_delete(b);return 1;}
    if(key==K_UPARROW)AW_ListBoxKey(&mm_box,AW_LBKEY_UP);
    else if(key==K_DOWNARROW)AW_ListBoxKey(&mm_box,AW_LBKEY_DOWN);
    else if(key==K_PGUP || key==K_MWHEELUP)AW_ListBoxKey(&mm_box,AW_LBKEY_PAGEUP);
    else if(key==K_PGDN || key==K_MWHEELDOWN)AW_ListBoxKey(&mm_box,AW_LBKEY_PAGEDOWN);
    else if(key==K_HOME)AW_ListBoxKey(&mm_box,AW_LBKEY_HOME);
    else if(key==K_END)AW_ListBoxKey(&mm_box,AW_LBKEY_END);
    else if(key==K_BACKSPACE)AW_ListBoxKey(&mm_box,AW_LBKEY_BACKSPACE);
    else if(key==K_MOUSE1){
        {aw_msgbox_plan_t plan;mm_frame(mm_menu_buttons,6,MM_ROWS+2,&plan);memcpy(frame,plan.frame,sizeof(frame));}
        if((b=mm_button_at(mm_menu_buttons,6,MM_ROWS+2))>=0){
            int i=mm_selected();
            if(b==5)mm_menu_close();
            else if(b==4){if(AW_MapMarksCount())mm_confirm=1;}
            else if(i>=0){
                if(b==0){mm_centre(i);mm_menu_close();}
                else if(b==1)mm_edit_open(i);
                else if(b==2){AW_MapHotSet(AW_MapMark(i)->x,AW_MapMark(i)->y);marker_message="Hot marker follows the marker";}
                else mm_delete(i);
            }
        }else if(mouse_y>=frame[1]+6 && mouse_y<frame[1]+16){mm_sort=!mm_sort;mm_refresh();}
        else if(mouse_y>=frame[1]+27 && mouse_y<frame[1]+27+MM_ROWS*10){
            int line=(mouse_y-frame[1]-27)/10,right=frame[0]+frame[2]-8;
            if(AW_ListBoxClick(&mm_box,line)==AW_LB_CHOSEN && mouse_x>=right-3*AW_ConsoleCharWidth()-2)mm_delete(mm_selected());
        }
    }else if(key>=32 && key<127)AW_ListBoxType(&mm_box,key);
    return 1;
}
static void open_teleport_map(void){
    keydest_t previous=key_dest;
    if(Cmd_Argc()!=1){Con_Printf("Usage: dbg tp map / dbg map tp\n");return;}
    if(!map_debug_enabled()){
        Con_Printf("Debug map disabled by aw_map_debug_available.\n");return;
    }
    if(modal || (key_dest!=key_game && key_dest!=key_console)){
        Con_Printf("Close the current panel before opening the teleport map.\n");return;
    }
    key_dest=key_game;
    if(!allowed()){
        key_dest=previous;
        Con_Printf("Teleport map requires active single-player gameplay outside story/reader/gallery panels.\n");return;
    }
    teleport_opening=1;open_map();teleport_opening=0;   /* MAP-VERSION-2-DEFAULT-68: the version 1 screen */
    if(modal!=1){key_dest=previous;return;}
    teleport_mode=1;teleport_selected=0;teleport_message=NULL;map_local=0;
    mouse_x=160;mouse_y=100;
}
static void select_teleport_point(void){
    const char *region;
    teleport_selected=0;marker_message=NULL;
    if(!map_source_at(teleport_point)){teleport_message="Outside map bounds";return;}
    region=AW_RegionNameAt(teleport_point);
    strncpy(teleport_region,region?region:"Region unavailable",sizeof(teleport_region)-1);
    teleport_region[sizeof(teleport_region)-1]=0;
    teleport_selected=1;teleport_message=NULL;
}
static void confirm_teleport(void){
    if(!teleport_selected)return;
    /* SAVE-ANCESTRY-75: the debug-use mark */
    if(AW_MapTeleport(teleport_point)){AW_DebugUse(AW_DEBUG_USE_TELEPORT);close_panel();}
    else teleport_message="Destination unavailable";
}
/* Sorted fixed records permit bounded disk lookups. Offset includes a possible
 * pak member start; no assumption that COM_FOpenFile starts at byte zero. */
/* The index row of (ID, STAGE): 1 and its text's place and its quest status flags (AWJ2: 1 finished, 2 restart,
 * 4 name; AWJ1 rows have none). JOURNAL-BOOK-32-QUESTS-59. */
static int journal_row(const char *id,int stage,uint32_t *offset,uint32_t *length,uint32_t *flags){
    FILE *f=NULL;byte header[8],row[80];int size,count,lo,hi,mid,cmp,found=0,width;long base;
    size=COM_FOpenFile("world/journal.awj",&f);if(!f)return 0;
    base=ftell(f);
    if(size<8 || fread(header,1,8,f)!=8)goto end_index;
    if(!memcmp(header,"AWJ2",4))width=80;else if(!memcmp(header,"AWJ1",4))width=76;else goto end_index;
    count=(int)u32(header+4);if(count<0 || count>10000 || size!=8+count*width)goto end_index;
    lo=0;hi=count;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+8+(long)mid*width,SEEK_SET) || fread(row,1,width,f)!=(size_t)width || !memchr(row,0,64))break;
        cmp=strcmp(id,(char *)row);
        if(!cmp){int value=(int32_t)u32(row+64);cmp=stage<value?-1:stage>value?1:0;}
        if(!cmp){*offset=u32(row+68);*length=u32(row+72);*flags=width==80?u32(row+76):0;found=1;break;}
        if(cmp<0)hi=mid;else lo=mid+1;
    }
 end_index:
    fclose(f);
    return found;
}
static int entry_text(const char *id,int stage,char *out,int capacity){
    FILE *f=NULL;int size,found;uint32_t offset=0,length=0,flags;long base;
    found=journal_row(id,stage,&offset,&length,&flags);
    if(!found || length<1 || length>(uint32_t)capacity)return 0;
    size=COM_FOpenFile("world/entries.dat",&f);if(!f)return 0;base=ftell(f);
    found=size>0 && offset<=(uint32_t)size && length<=(uint32_t)size-offset &&
        !fseek(f,base+offset,SEEK_SET) && fread(out,1,length,f)==length;
    fclose(f);
    return found && !out[length-1] && !memchr(out,0,length-1);
}
/* The entry's text defines through the one getter table (aw_textdef.c, BOOK-TEXT-MACROS-58); 0 when the filled
 * text would not fit (as before: the entry is not shown cut). */
static int expand_entry(void){
    aw_textdef_values_t v;int n;
    AW_TextDefinesPlayer(&v);
    n=AW_TextDefines(book->text,(int)sizeof(book->text),book->raw,&v);
    return n<(int)sizeof(book->text)-1;
}
static int eligible(int i){return i>=0 && i<book->qb.entries && (book->filter<0 || book->qb.entry[i].group==book->filter);}
static int next_entry(int i,int step){for(i+=step;i>=0 && i<book->qb.entries;i+=step)if(eligible(i))return i;return -1;}
/* An entry's quest id: its catalogue row's, else the dated entry's own (a quest the catalogue lacks). */
static const char *entry_id(int i){
    const aw_qb_entry_t *e=&book->qb.entry[i];
    return e->quest>=0?book->quests[e->quest].id:"";
}
/* An entry's heading: its quest's name, else its id with spaces (as the book did before names were read) */
static const char *entry_title(int i){
    static char derived[AW_QB_TITLE];const aw_qb_entry_t *e=&book->qb.entry[i];int j;
    if(e->quest>=0 && book->quests[e->quest].title[0])return book->quests[e->quest].title;
    snprintf(derived,sizeof(derived),"%s",entry_id(i));
    for(j=0;derived[j];j++)if(derived[j]=='_')derived[j]=' ';
    return derived;
}
static const char *shown_title(int row){return book->quests[book->qb.group[book->shown[row]].quest].title;}
/* Centre only already-wrapped lines: AW_UITextBox does not clip. */
static int title_rows(const char *p){
    char line[160];int rows=0;
    do {p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));rows++;}while(*p);
    return rows;
}
static int page_lines(int page){return BOOK_LINES-((page&1)?0:book->title_rows-1);}
static void index_layout(void){
    int i,col=0,row=0,lines;
    for(i=book->index_top;i<book->nshown;i++){
        lines=title_rows(shown_title(i));
        if(row+lines>BOOK_LINES){col++;row=0;}
        if(col>=2)break;
        book->index_x[i]=col?JOURNAL_RIGHT_X:JOURNAL_LEFT_X;book->index_y[i]=40+row*14;book->index_rows[i]=lines;
        row+=lines+1;
    }
    book->index_end=i;
}
static void load_entry(int index){
    int i,got;const char *p,*before;char line[160];
    book->entry=index;book->spread=0;book->count=0;book->links=0;book->hits=0;
    if(index<0){strcpy(book->text,"No dated journal entries have been recorded yet. Entries appear here as you earn them during play.");}
    else {
        if(!entry_text(entry_id(index),book->qb.entry[index].stage,book->raw,sizeof(book->raw)))
            strcpy(book->text,"This earned entry has no matching text in the installed journal catalogue. Its quest stage and date remain saved.");
        else if(!expand_entry())strcpy(book->text,"This entry exceeds the reader's text capacity. Its saved history remains intact.");
        /* JOURNAL-LOOK-NOT-ORIGINAL-75: the journal's topic names in it as links, as in the dated journal */
        else if(book->topics && (got=journal_mark(book->text,book->raw,(int)sizeof(book->raw),book->link_row,BOOK_LINKS))>0){
            memcpy(book->text,book->raw,strlen(book->raw)+1);book->links=got;
        }
    }
    AW_UIBookBegin();book->title_rows=1;
    if(index>=0){
        book->title_rows=title_rows(entry_title(index));
    }
    p=book->text;
    while(*p && book->count<BOOK_PAGES){
        book->pages[book->count++]=(unsigned short)(p-book->text);before=p;
        for(i=0;i<page_lines(book->count-1) && *p;i++){before=p;p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));if(p==before)break;}
        if(page_lines(book->count-1)>0 && p==before && *p)break;
    }
    AW_UIBookEnd();
    if(*p){strcpy(book->text,"This entry exceeds the reader's page capacity. Its saved history remains intact.");book->count=1;book->pages[0]=0;}
    if(!book->count){book->count=1;book->pages[0]=0;}
}
/* the dialogue's journal pages (aw_dialwin.c sets these at start; none in the tools' native tests) */
int (*aw_journal_heard_count)(void);
int (*aw_journal_heard_at)(int i,int *entry,int *topic,const char **speaker);
int (*aw_journal_topic_name)(int topic,char *out,int capacity);
int (*aw_journal_entry_text)(int entry,char *out,int capacity);
int (*aw_journal_entry_marked)(int entry,char *out,int capacity,unsigned short *topics,int max);
const char *(*aw_journal_entry_how)(int entry);
/* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: dbg journal topic NAME: the topic page NAME (any case) as its reader reads it,
 * one line an entry in the order heard: the speaker, the entry's INFO entry, how it reads (as said, and whether the
 * values of now would read otherwise; or with the values of now) and its text (the first 400 characters, the link marks
 * left out), then the count. The same reader the page shows (aw_journal_entry_marked), so a scripted check reads the
 * page's text without the book open. */
static void topic_page_report(void){
    static char said[1100];char name[64],got[64];unsigned short links[BOOK_LINKS];
    int i,k,n=0,entry,topic,used=0;const char *speaker,*how;
    name[0]=0;
    for(i=2;i<Cmd_Argc();i++){
        const char *w=Cmd_Argv(i);int len=(int)strlen(w);
        if(used+len+2>(int)sizeof(name))break;
        if(used)name[used++]=' ';
        memcpy(name+used,w,(size_t)len);used+=len;name[used]=0;
    }
    if(!name[0] || !aw_journal_heard_count || !aw_journal_heard_at || !aw_journal_topic_name){
        Con_Printf("Usage: dbg journal topic NAME (the topic pages read the dialogue table)\n");return;}
    for(i=0;i<aw_journal_heard_count();i++){
        aw_journal_heard_at(i,&entry,&topic,&speaker);
        if(!aw_journal_topic_name(topic,got,sizeof(got)) || Q_strcasecmp(got,name))continue;
        if(aw_journal_entry_marked){if(aw_journal_entry_marked(entry,said,sizeof(said),links,BOOK_LINKS)<0)continue;}
        else if(!aw_journal_entry_text || !aw_journal_entry_text(entry,said,sizeof(said)))continue;
        for(k=0,used=0;said[k];k++){   /* one line: a line break a space, the link marks out */
            unsigned char c=(unsigned char)said[k];
            if(c=='\n' || c=='\r')said[used++]=' ';else if(c>=32)said[used++]=(char)c;
        }
        said[used]=0;
        how=aw_journal_entry_how?aw_journal_entry_how(entry):"read";
        Con_Printf("Journal topic %s, entry %d: %s, INFO entry %d, %s: %.400s\n",name,++n,speaker,entry,how,said);
    }
    Con_Printf("Journal topic %s: %d entries\n",name,n);
}
/* the topics the journal's pages hold (aw_dial.c AW_DialHeard*), by name (any case), each once */
static void topic_list(void){
    int i,j,entry,topic;const char *speaker;
    book->topics=0;
    if(!aw_journal_heard_count || !aw_journal_heard_at || !aw_journal_topic_name)return;
    for(i=0;i<aw_journal_heard_count() && book->topics<BOOK_TOPICS;i++){
        aw_journal_heard_at(i,&entry,&topic,&speaker);
        for(j=0;j<book->topics && book->topic_id[j]!=topic;j++);
        if(j<book->topics)continue;
        if(!aw_journal_topic_name(topic,book->topic_name[book->topics],sizeof(book->topic_name[0])))
            sprintf(book->topic_name[book->topics],"Topic %d",topic);
        for(j=book->topics;j>0 && Q_strcasecmp(book->topic_name[j-1],book->topic_name[book->topics])>0;j--);
        if(j<book->topics){   /* insert sorted */
            char name[40];strcpy(name,book->topic_name[book->topics]);
            memmove(book->topic_name+j+1,book->topic_name+j,sizeof(book->topic_name[0])*(size_t)(book->topics-j));
            memmove(book->topic_id+j+1,book->topic_id+j,sizeof(book->topic_id[0])*(size_t)(book->topics-j));
            strcpy(book->topic_name[j],name);
        }
        book->topic_id[j]=(short)topic;book->topics++;
    }
}
/* JOURNAL-TOPIC-LETTER-INDEX-68 (v0.0.70): the Topics view as the original's. The rule as OpenMW 0.53 states it,
 * written independently: mwgui/journalbooks.cpp 232-265 createLatinJournalIndex lays out the 26 letters "( A )" to
 * "( Z )", A to M in the left column and N to Z in the right, each a link; mwgui/journalwindow.cpp 518-544
 * notifyIndexLinkClicked lists the topics whose name starts with the chosen letter (journalviewmodel.cpp 259-274
 * visitTopicNamesStartingWith, first letters compared in lower case), and a topic opens its page; 546-560 notifyTopics
 * shows the index again. Every letter is shown, one without topics lists none. */
/* JOURNAL-LOOK-NOT-ORIGINAL-75 step 3: the index as the original's, over the RIGHT page only (OpenMW 0.53
 * openmw_journal.layout: the options overlay over the right page, the left page of the dated journal kept; the two
 * columns of the index, journalbooks.cpp createLatinJournalIndex, A to M and N to Z; under them Topics and Quests
 * side by side and Cancel centred under those). The letter's list and the buttons take the same place. One table of
 * boxes for the draw and the clicks (index_box). */
/* JOURNAL-INDEX-LETTERS-OVERLAP-75 (step 6): the letters alone, without the "( A )" parentheses, in OpenMW 0.53's two
 * columns on the bookmark (openmw_journal.layout: LeftTopicIndex at x 20 and RightTopicIndex at x 130 of the
 * OptionsOverlay at 293, each 92 wide; the window's 565 x 390 on our 320 x 200 as the book's art is: the columns 177 to
 * 229 and 239 to 291, centred at 203 and 265). OpenMW's rows (13 in its 260-high page from y 10: a 10.26 pitch from row
 * 5 here) do not fit the game's reading font at 12 pixels: its capitals are 10 to 13 rows of ink (option 2; 9 to 13
 * option 1), so neighbours overlapped by up to 2 rows. The same font at a 12-pixel pitch from row 4 keeps every
 * letter's ink on the page and above row 160 (ink rows 5 to 159) with no two letters overlapping; option 2 has room
 * for no empty row between B and C, Q and R, R and S, T and U, Y and Z. The buttons' row is one pixel lower than
 * before (161): "Topics" is 14 rows of ink centred in a 12-row box, so at 160 its top row was M's last (159); from 161
 * its ink starts at row 160, Cancel's ends at 186, above the line of keys at 188 (measured on the game's own font:
 * tests/test_journal_index_font.py).
 * READING-PAPER-BACKGROUNDS-75 (D2): with the bookmark's art drawn (reading/index.awi), whose paper runs from x 172 to
 * 299 (rows 8 to 130, as JOURNAL_LEFT_X measures the pages), the columns, the letter's list and the buttons are 2
 * pixels to the right of OpenMW's places (177 and 168): 7 pixels of paper to either side of the two columns.
 * READING-PAPER-BACKGROUNDS-75 (D2b): the buttons in one of four layouts the maintainer drew on the index, a saved
 * setting (aw_journal_buttons, 3 by default), each placed on the game's art (reading/index.awi at the converter's
 * default) and the game's reading font, measured: the letters' ink is at x 200 to 208 (M) and 263 to 269 (Z), so the
 * buttons' centre line is x 235.5, the middle of the 52 pixels between the columns' ink; each button's box is 36 wide on
 * it and its picture centred in the box. A letter's box is 24 wide, centred in its column (the letters drawn where they
 * were): no button's box meets a letter's.
 *   1 (v1): Topics at the bottom left and Quests at the bottom right of the index page, on the page's paper under the
 *     bookmark, level (their pictures 8 pixels from the page's edges, 165 and 308: x 173 and 300; from row 171, the
 *     keys' line at 188), Cancel on the bookmark's tip between M and Z (row 149, M's and Z's rows).
 *   2 (v2): Topics, Quests and Cancel under each other on the bookmark between the columns, rows 114 to 153 (from the
 *     J and W row to the M and Z row).
 *   3 (v3, the default): Topics and Quests under each other at the top of the bookmark between the columns (rows 9 to
 *     35, the A to C rows), Cancel on the tip as in v1.
 *   4 (v4): v3 with a line of the text ink between Topics and Quests (row 23), as wide as the narrower of the two and
 *     centred on the same line; drawn, never clicked.
 *   5 (v5, the default since READING-PAPER-BACKGROUNDS-75 v5). What went wrong: on v0.0.75-dev12 the index's 26
 *     letters sat in two tall columns of 12-pixel rows with the buttons pressed against them (JOURNAL-INDEX-LETTERS-
 *     OVERLAP-75: letters touching the buttons, most of the page unused), after v1 to v4 moved only the buttons. The
 *     geometry below is taken number for number from the maintainer's mockup of the index (an HTML page of the
 *     journal at 320 x 200, December 2026: its label, rule, charAt and write calls), never fitted by eye; the tests
 *     pin each number (tests/aga_worldui_test.c journal_index_v5_test). Our bookmark art and reading font draw it:
 *     Topics and Quests as tabs across the top (centred at x 204 and 266, baseline 24,
 *     Topics underlined in red as the tab in use), a thin rule with a diamond at rows 36 and 138, the letters in four
 *     rows of 7, 6, 7 and 6 centred on x 235 (18 apart, row centres 51, 75, 99, 123, the reading capitals at 15
 *     with their baselines 5 under the centres and their ink centred), each letter's box its whole 18 x 24 cell (the
 *     cells touch, none overlap); a letter without topics faded and not clickable; Cancel centred under the lower rule
 *     (baseline 159), "Back" while a letter is open. The mockup's sizes (READING-FONT-SIZES-75, aw_ui.c
 *     AW_UIReadingText, the maintainer's decisions of December 2026): the tabs at 14, Cancel and Back at 13, the
 *     letters at 15, a word centred by its width at its size; each at 12 where the image has no file for it (the
 *     places and boxes the same); the topics and the rest at the body's 12. A letter's page: the letter at 15 in red
 *     (baseline 57), its topics
 *     centred under it (rows 17 apart from 73, four in view, the wheel and the arrows move them), each row's box 118
 *     wide. No boxes or lines drawn round anything. Inks: the available letters and the rows 49,27,14, the faded
 *     164,139,98, the one under the pointer 170,32,18, the tab in use 145,31,21, the other tab and Cancel 92,53,30, the
 *     rules 146,99,54 with 135,87,50 ends and diamond (index_v5_draw); the two reds exact on the paper (V5_HOVER_RGB).
 * In v1 to v4 the journal moves between the buttons by keys only through their letters (T, Tab, Q), not by a focus. v5
 * takes the mockup's keys too (v5_keys): the arrows move a highlight from box to box, Enter acts on it, a typed letter
 * opens its page and Escape backs out one step. A chosen letter's list keeps clear of each layout's buttons
 * (index_list_y, index_list_rows). */
#define TOPIC_LETTER_Y 4       /* the index: the first row's top, 13 rows a column */
#define TOPIC_LETTER_ROW 12
#define INDEX_COLUMN_X 179     /* the first column's box; the second one INDEX_COLUMN_STEP to the right */
#define INDEX_COLUMN_STEP 62
#define INDEX_COLUMN_W 52      /* a column: its letters centred in it */
#define INDEX_LETTER_W 24      /* (D2b) a letter's box, centred in its column */
#define INDEX_LIST_X 170       /* the letter's list: its title, then LIST_ROWS names of LIST_ROW pixels */
#define INDEX_ART_X 165        /* the bookmark's picture, reading/index.awi (tools/prepare_reading.py INDEX_PATCH) */
#define INDEX_ART_Y 0
#define INDEX_LIST_Y index_list_y()
#define INDEX_LIST_ROWS index_list_rows()
#define INDEX_LIST_ROW 12
#define INDEX_RULE_Y 23        /* v4: the line between Topics and Quests, one row */
enum {INDEX_TOPICS=26,INDEX_QUESTS,INDEX_CANCEL,INDEX_BOXES};
static cvar_t aw_journal_buttons={"aw_journal_buttons","5",true};   /* D2b: the index buttons' layout, 1 to 5 */
/* v5's places (the mockup's numbers) */
#define V5_X 235               /* the index's centre line */
#define V5_TAB_BASE 24         /* the tabs' baseline; Topics and Quests centred at V5_TOPICS_X and V5_QUESTS_X */
#define V5_TOPICS_X 204
#define V5_QUESTS_X 266
#define V5_RULE_TOP 36
#define V5_RULE_BOTTOM 138
#define V5_RULE_HALF 56
#define V5_ROW_Y 51            /* the first letter row's centre, V5_PITCH_Y below each; letters V5_PITCH_X apart */
#define V5_PITCH_X 18
#define V5_PITCH_Y 24
#define V5_LETTER_BASE 5       /* a capital's baseline under its row's centre */
#define V5_CANCEL_BASE 159
#define V5_HEAD_BASE 57        /* a letter's page: the letter's baseline; its topics' rows from V5_LIST_Y */
#define V5_LIST_Y 73
#define V5_LIST_ROW 17
#define V5_LIST_ROWS 4
#define V5_LIST_X 176          /* a topic row's box: V5_LIST_W x 15 from 8 above its centre; its text's baseline 4 under */
#define V5_LIST_W 118
#define V5_TAB_SIZE 14         /* the mockup's sizes: the tabs, Cancel / Back, the capitals (tools/reading_font_aa.py */
#define V5_CANCEL_SIZE 13      /* READING_SETS makes exactly these letters at these sizes) */
#define V5_LETTER_SIZE 15
/* the buttons' boxes (x, y, w, h) in each layout: Topics, Quests, Cancel */
static const short index_buttons[4][3][4]={
    {{172,171,36,14},{267,171,36,14},{218,149,36,12}},
    {{218,114,36,14},{218,129,36,12},{218,142,36,12}},
    {{218,9,36,14},{218,24,36,12},{218,149,36,12}},
    {{218,8,36,14},{218,25,36,12},{218,149,36,12}}};
static int journal_buttons_layout(void){int v=(int)aw_journal_buttons.value;return v>=1 && v<=5?v:5;}
/* v5: letter K's (0..25) centre: rows of 7, 6, 7 and 6 centred on V5_X */
static void v5_letter(int k,int *cx,int *cy){
    int r=k<7?0:k<13?1:k<20?2:3,first=r==0?0:r==1?7:r==2?13:20,n=r&1?6:7;
    *cx=V5_X+(2*(k-first)-(n-1))*V5_PITCH_X/2;*cy=V5_ROW_Y+r*V5_PITCH_Y;
}
static int topic_letter(const char *name);
/* the topics that start with letter K (0..25) */
static int letter_topics(int k){
    int j,n=0;
    for(j=0;j<book->topics;j++)if(topic_letter(book->topic_name[j])=='a'+k)n++;
    return n;
}
/* the chosen letter's list clear of the buttons: v1 10 rows from row 26 (Cancel from 149), v2 7 (the buttons from
 * 114), v3 and v4 7 rows from row 54 under Topics and Quests (the title from 40; Cancel from 149); 11 from 26 before */
static int index_list_y(void){return journal_buttons_layout()>=3?54:26;}
static int index_list_rows(void){return journal_buttons_layout()==1?10:7;}
/* index box K: the letters 0..25 (A..Z), then the buttons Topics, Quests and Cancel */
static void index_box(int k,int *x,int *y,int *w,int *h){
    const short *b;
    if(journal_buttons_layout()==5){
        static const short buttons[3][4]={{V5_TOPICS_X-28,V5_TAB_BASE-4-11,56,23},{V5_QUESTS_X-28,V5_TAB_BASE-4-11,56,23},
                                          {V5_X-31,V5_CANCEL_BASE-4-10,62,20}};   /* the mockup's: label() */
        if(k<26){v5_letter(k,x,y);*x-=V5_PITCH_X/2;*y-=V5_PITCH_Y/2;*w=V5_PITCH_X;*h=V5_PITCH_Y;return;}
        b=buttons[k-INDEX_TOPICS];*x=b[0];*y=b[1];*w=b[2];*h=b[3];
        return;
    }
    if(k<26){
        *x=INDEX_COLUMN_X+(k>=13?INDEX_COLUMN_STEP:0)+(INDEX_COLUMN_W-INDEX_LETTER_W)/2;
        *y=TOPIC_LETTER_Y+(k%13)*TOPIC_LETTER_ROW;*w=INDEX_LETTER_W;*h=TOPIC_LETTER_ROW;
        return;
    }
    b=index_buttons[journal_buttons_layout()-1][k-INDEX_TOPICS];
    *x=b[0];*y=b[1];*w=b[2];*h=b[3];
}
/* READING-PAPER-BACKGROUNDS-75 (D2): index button K's word picture (the original's topics, quests and cancel), centred
 * on its box; 0 when it has none (its text is drawn, centred in the box) */
static const char *index_word(int k){return k==INDEX_TOPICS?"topics":k==INDEX_QUESTS?"quests":k==INDEX_CANCEL?"cancel":NULL;}
static int index_picture(int k,int *x,int *y,int *w,int *h){
    int bx,by,bw,bh;
    if(journal_buttons_layout()==5 || !index_word(k) || !AW_UIPaperButton(index_word(k),-1,0,0,w,h))return 0;   /* v5: words */
    index_box(k,&bx,&by,&bw,&bh);*x=bx+(bw-*w)/2;*y=by+(bh-*h)/2;
    return 1;
}
/* v4's line between Topics and Quests (x, y, w; one row): as wide as the narrower of the two (their pictures, else their
 * words), centred on Cancel's box; 0 in the other layouts */
static int index_rule(int *x,int *y,int *w){
    int k,bx,by,bw,bh,word[2];
    if(journal_buttons_layout()!=4)return 0;
    for(k=0;k<2;k++)if(!index_picture(INDEX_TOPICS+k,&bx,&by,&word[k],&bh))word[k]=AW_UIWidth(k?"Quests":"Topics");
    index_box(INDEX_CANCEL,&bx,&by,&bw,&bh);
    *w=word[0]<word[1]?word[0]:word[1];*x=bx+(bw-*w)/2;*y=INDEX_RULE_Y;
    return 1;
}
/* the box a click on index box K takes: its box, grown to its picture where that reaches past it (none in the four
 * layouts: each picture fits its box) */
static void index_hit(int k,int *x,int *y,int *w,int *h){
    int px,py,pw,ph,r,b;
    index_box(k,x,y,w,h);
    if(!index_picture(k,&px,&py,&pw,&ph))return;
    r=*x+*w>px+pw?*x+*w:px+pw;b=*y+*h>py+ph?*y+*h:py+ph;
    if(px<*x)*x=px;
    if(py<*y)*y=py;
    *w=r-*x;*h=b-*y;
}
/* the index box under the pointer (FROM the first one looked at: 0 the letters and buttons, INDEX_TOPICS the buttons
 * only), -1 none; v5: never a letter without topics (faded, not clickable) */
static int index_at(int from){
    int k,x,y,w,h;
    for(k=from;k<INDEX_BOXES;k++){
        if(k<26 && journal_buttons_layout()==5 && !letter_topics(k))continue;
        index_hit(k,&x,&y,&w,&h);if(mouse_x>=x && mouse_x<x+w && mouse_y>=y && mouse_y<y+h)return k;
    }
    return -1;
}
/* the letter's list row under the pointer (a row of letter_row), -1 none */
static int index_list_at(void){
    int j;
    if(journal_buttons_layout()==5){
        if(mouse_x<V5_LIST_X || mouse_x>=V5_LIST_X+V5_LIST_W)return -1;
        for(j=0;j<V5_LIST_ROWS && book->topic_top+j<book->letter_rows;j++){
            int top=V5_LIST_Y+j*V5_LIST_ROW-8;
            if(mouse_y>=top && mouse_y<top+15)return book->topic_top+j;
        }
        return -1;
    }
    if(mouse_x<INDEX_LIST_X || mouse_x>=INDEX_LIST_X+BOOK_WIDTH || mouse_y<INDEX_LIST_Y)return -1;
    j=(mouse_y-INDEX_LIST_Y)/INDEX_LIST_ROW;
    return j<INDEX_LIST_ROWS && book->topic_top+j<book->letter_rows?book->topic_top+j:-1;
}
static int topic_letter(const char *name){
    int c=(unsigned char)name[0];
    return c>='A' && c<='Z'?c-'A'+'a':c;
}
/* the topics starting with LETTER ('a'..'z'), in the list's order; the selection at its first */
static void topic_letter_rows(int letter){
    int j;
    book->letter=letter;book->letter_rows=0;book->topic_sel=book->topic_top=0;book->v5_key=0;
    for(j=0;j<book->topics;j++)if(topic_letter(book->topic_name[j])==letter)book->letter_row[book->letter_rows++]=(short)j;
}
/* the Topics view opens on the index */
static void topics_open(void){
    book->index_mode=2;topic_list();book->letter=0;book->letter_sel=0;book->letter_rows=0;
    book->topic_sel=book->topic_top=0;book->v5_key=0;
}
/* the topic list's row of TOPIC, -1 when the journal has no page for it (then its name is not a link) */
static int topic_row(int topic){
    int j;
    for(j=0;j<book->topics;j++)if(book->topic_id[j]==topic)return j;
    return -1;
}
/* JOURNAL-LOOK-NOT-ORIGINAL-75: the original journal's colours. OpenMW 0.53 mwgui/journalbooks.cpp draws the day
 * headings, a topic's name and a quest's name in journalHeaderColour (journalbooks.hpp: 0.60 0 0, 153,0,0) and the text
 * in black; the game's Morrowind.ini [FontColor] gives the links color_journal_link 37,49,112, _over 58,77,175 and
 * _pressed 112,126,207. The game palette holds no red near 153,0,0 (its nearest is 134,57,29) and no blue near the
 * links (a grey, 66,65,61): the red, the link and the link under the pointer are shown exactly through the UI's window
 * inks (aw_ui.c AW_UIInk 0, 1, 2) while the journal is open (journal_palette, AW_UIMenuPalette); the pressed blue is
 * shown exactly by the reading paper's bank (READING-PAPER-BACKGROUNDS-75: tools/prepare_reading.py PAPER_FIXED, entry
 * 252, which AW_UIColor picks while the bank is shown), else drawn on the palette's nearest entry (144,170,206 on the
 * v0.0.75-dev11 palette: an image without the paper). */
#define JOURNAL_HEADER_RGB 0x990000UL      /* 153,0,0 */
#define JOURNAL_LINK_RGB 0x253170UL        /* 37,49,112 */
#define JOURNAL_LINK_OVER_RGB 0x3a4dafUL   /* 58,77,175 */
enum {JOURNAL_INK_HEADER,JOURNAL_INK_LINK,JOURNAL_INK_OVER,JOURNAL_INKS};
/* JOURNAL-LOOK-NOT-ORIGINAL-75 step 4: both pages one paper, as the original's open book. The left page was
 * 223,207,166, whose nearest game palette entry is a grey (219,211,179 on the v0.0.75-dev11 palette), beside the right
 * page's 232,217,180 (a warm 238,221,170): the left page looked greyer. Both pages take the right page's colour where
 * the original's page art is not drawn (READING-PAPER-BACKGROUNDS-75: an image without it, a file missing or bad, no
 * memory for it). */
#define JOURNAL_PAGE_R 232
#define JOURNAL_PAGE_G 217
#define JOURNAL_PAGE_B 180
static const unsigned long journal_inks[JOURNAL_INKS]={JOURNAL_HEADER_RGB,JOURNAL_LINK_RGB,JOURNAL_LINK_OVER_RGB};
int AW_UIInk(int k);                                                  /* aw_ui.c, the window inks */
byte *AW_UIInkPaletteInto(byte *out,const unsigned long *rgb,int n);
/* link M's colour: held down, under the pointer, or at rest (the game's color_journal_link, _over, _pressed) */
static int link_colour(int m){
    return m==book->link_pressed?AW_UIColor(112,126,207):m==book->link_hover?AW_UIInk(JOURNAL_INK_OVER):AW_UIInk(JOURNAL_INK_LINK);
}
/* READING-PAPER-BACKGROUNDS-75 (D2): the buttons under the pages as the original's word pictures (tools/prepare_reading.py reading/btn_WORD.awi: OpenMW
 * 0.53 openmw_journal.layout's PrevPageBTN, NextPageBTN, CloseBTN, the options overlay's TopicsBTN, QuestsBTN,
 * CancelBTN, ShowAllBTN and ShowActiveBTN): each centred in its click box with its top at the box's top, idle, under
 * the pointer, or held down (the left button went down on it and is still over it, as an ImageButton's pushed
 * picture). A word without a picture (an image made before the paper, the file missing or bad, no memory for it) is
 * its text where the text always was; "All entries" has no picture in the original and stays text. One table for the
 * draw and the clicks (AW_WorldUIKey's journal branches): the click boxes are the text buttons' own. */
enum {JB_PREV,JB_TOPICS,JB_QUESTS,JB_CLOSE,JB_NEXT,   /* the dated journal */
      JB_BACK,JB_SHOW,JB_ALL,                         /* the quests: Back, Show all (Show active), All entries */
      JB_ENTRY_PREV,JB_ENTRY_NEXT,JB_ENTRY_QUESTS,     /* a quest's entry or a topic's page */
      JB_COUNT};
static const struct {short x,y,w,h;const char *word,*text;short tx,ty,tw,th;} journal_buttons[JB_COUNT]={
    {14,174,36,16,"prev","Prev",14,176,0,0},{60,174,40,16,"topics","Topics",60,176,0,0},
    {104,174,42,16,"quests","Quests",104,176,0,0},{196,174,36,16,"close","Close",196,176,0,0},
    {270,174,32,16,"next","Next",270,176,0,0},
    {0,174,60,26,"cancel","Back",14,176,0,0},{84,176,76,24,"quests_all","Show all",84,176,0,0},
    {170,174,150,26,NULL,"All entries",170,176,BOOK_WIDTH,12},
    {14,174,76,14,"prev","< Previous",14,176,0,0},{230,174,72,14,"next","Next >",239,176,0,0},
    {102,174,44,14,"quests","Quests",102,174,44,14}
};
/* button K's word picture and text (Show all reads Show active while the finished quests are listed) */
static const char *journal_button_word(int k,const char **text){
    *text=journal_buttons[k].text;
    if(k==JB_SHOW && book->all){*text="Show active";return "quests_active";}
    return journal_buttons[k].word;
}
static int journal_button_at(int k){
    return mouse_x>=journal_buttons[k].x && mouse_x<journal_buttons[k].x+journal_buttons[k].w &&
           mouse_y>=journal_buttons[k].y && mouse_y<journal_buttons[k].y+journal_buttons[k].h;
}
/* button K's picture: its top left and size, 0 when it has none (then its text is drawn) */
static int journal_button_picture(int k,int *x,int *y,int *w,int *h){
    const char *text,*word=journal_button_word(k,&text);
    if(!word || !AW_UIPaperButton(word,-1,0,0,w,h))return 0;
    *x=journal_buttons[k].x+(journal_buttons[k].w-*w)/2;*y=journal_buttons[k].y;
    return 1;
}
/* set while the click of a button let go over is passed on as its press (AW_WorldUIKey) */
static int journal_click;
/* the picture's state for a button under the pointer (UNDER) whose press code is HELD (book->button_held) */
static int journal_button_state(int under,int held){return !under?0:book->button_held==held?2:1;}
/* the press code of the button under the pointer in the view shown, 0 none */
static int journal_button_pressed(void){
    int k,first,last;
    if(book->index_mode==2){k=index_at(INDEX_TOPICS);return k>=INDEX_TOPICS?JB_COUNT+1+k-INDEX_TOPICS:0;}
    if(book->index_mode){first=JB_BACK;last=JB_ALL;}
    else if(book->entry==BOOK_DATED){first=JB_PREV;last=JB_NEXT;}
    else {first=JB_ENTRY_PREV;last=JB_ENTRY_QUESTS;}
    for(k=first;k<=last;k++)if(journal_button_at(k))return k+1;
    return 0;
}
/* draws button K: its picture, else its text in COLOUR */
static void journal_button(int k,int colour){
    const char *text,*word=journal_button_word(k,&text);int x,y,w,h;
    if(journal_button_picture(k,&x,&y,&w,&h))AW_UIPaperButton(word,journal_button_state(journal_button_at(k),k+1),x,y,NULL,NULL);
    else if(journal_buttons[k].tw)AW_UITextBox(journal_buttons[k].tx,journal_buttons[k].ty,journal_buttons[k].tw,journal_buttons[k].th,text,colour);
    else AW_UIText(journal_buttons[k].tx,journal_buttons[k].ty,text,colour);
}
/* One line of a journal page with its links (a topic's page, a quest's entry, the dated journal): a link's words in
 * the link colour (link_colour) and kept as a hit box, the rest in INK. The marks give the link's number in the view:
 * *OPENS counts the marks before, *INSIDE says a link runs on from the line before; ROWS (N) the topic list's row each
 * mark stands for, -1 none (then its words are plain). The text is drawn in runs of one colour. */
static void linked_line(int x,int y,const char *line,int *opens,int *inside,int ink,const short *rows,int n){
    char run[160];int used=0,start=x,c,m,row;
    for(;;line++){
        c=(unsigned char)*line;
        m=*opens-1;row=*inside && m>=0 && m<n?rows[m]:-1;
        if(c && c!=AW_JV_LINK_OPEN && c!=AW_JV_LINK_CLOSE){if(used<(int)sizeof(run)-1)run[used++]=(char)c;continue;}
        if(used){run[used]=0;AW_UIText(x,y,run,row>=0?link_colour(m):ink);x+=AW_UIWidth(run);used=0;}
        if(c!=AW_JV_LINK_OPEN && row>=0 && x>start && book->hits<BOOK_HITS){   /* the piece of the link that ends here */
            book->hit[book->hits].x=(short)start;book->hit[book->hits].y=(short)y;book->hit[book->hits].w=(short)(x-start);
            book->hit[book->hits].link=(short)m;book->hits++;
        }
        if(!c)break;
        if(c==AW_JV_LINK_OPEN){*inside=1;(*opens)++;}else *inside=0;
        start=x;
    }
}
/* the link drawn under the pointer (a mark number of the view drawn), -1 none (or the boxes are another view's) */
static int link_at_pointer(void){
    int h;
    if(book->hit_entry!=book->entry || book->hit_spread!=book->spread || book->hit_mode!=book->index_mode)return -1;
    for(h=0;h<book->hits;h++)
        if(mouse_x>=book->hit[h].x && mouse_x<book->hit[h].x+book->hit[h].w && mouse_y>=book->hit[h].y && mouse_y<book->hit[h].y+14)
            return book->hit[h].link;
    return -1;
}
/* the topic list's row of the view's link M (the dated journal's own table, else the page's), -1 none */
static int link_row_of(int m){
    if(book->hit_dated)return m>=0 && m<book->dated_links?book->dated_row[m]:-1;
    return m>=0 && m<book->links?book->link_row[m]:-1;
}
/* the journal's topic names marked in TEXT into OUT (aw_questbook.h AW_JournalLinksMark), the rows into ROWS (MAX);
 * the links marked, -1 when OUT cannot hold them (the text then stays as it is) */
static int journal_mark(const char *text,char *out,int capacity,short *rows,int max){
    static const char *names[BOOK_TOPICS];int k;
    for(k=0;k<book->topics;k++)names[k]=book->topic_name[k];
    return AW_JournalLinksMark(text,names,book->topics,out,capacity,rows,max);
}
/* a topic's page: every entry heard, "Speaker: text", in the order heard (the defines filled as they read now) */
static void load_topic(int k){
    int i,n=0,entry,topic;const char *speaker,*p,*before;char line[160],said[1024],filled[1100];
    book->topic_open=k;book->entry=-2;book->spread=0;book->count=0;book->text[0]=0;book->links=0;book->hits=0;
    for(i=0;aw_journal_heard_count && aw_journal_entry_text && i<aw_journal_heard_count();i++){
        aw_journal_heard_at(i,&entry,&topic,&speaker);
        if(topic!=book->topic_id[k])continue;
        if(aw_journal_entry_marked){   /* the text with its links marked, their topics kept in mark order */
            int got=aw_journal_entry_marked(entry,said,sizeof(said),book->link_topic+book->links,BOOK_LINKS-book->links);
            if(got<0)continue;
            if(book->links+got<=BOOK_LINKS)book->links+=got;
        }else if(!aw_journal_entry_text(entry,said,sizeof(said)))continue;
        Q_snprintf(filled,sizeof(filled),"%s",said);   /* the readers give the text with its %-values filled */
        n+=Q_snprintf(book->text+n,sizeof(book->text)-(size_t)n,"%s%s: %s",n?"\n\n":"",speaker,filled);
        if(n>=(int)sizeof(book->text)-1)break;
    }
    for(i=0;i<book->links;i++)book->link_row[i]=(short)topic_row(book->link_topic[i]);   /* -1: not in the journal */
    AW_UIBookBegin();book->title_rows=1;
    p=book->text;
    while(*p && book->count<BOOK_PAGES){
        book->pages[book->count++]=(unsigned short)(p-book->text);before=p;
        for(i=0;i<page_lines(book->count-1) && *p;i++){before=p;p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));if(p==before)break;}
        if(page_lines(book->count-1)>0 && p==before && *p)break;
    }
    AW_UIBookEnd();
    if(!book->count){book->count=1;book->pages[0]=0;}
}
/* ---- the quest pages (JOURNAL-BOOK-32-QUESTS-59, aw_questbook.h) ----
 * Built when the book opens: the world change list is brought up to the scripts' live stages first (the same export
 * a save runs, aw_save.h aw_save_script_export), then world/quests.awq is read once and only the rows of started
 * quests are kept (a stage on the list, or a dated entry), with their names. A quest finished at its kept stage is
 * read from the journal index's flags (AWJ2). Freed with the book. */
static int dated_quest(const char *id){return AW_JHistHasQuest(&aw_jhist,AW_LedgerNameHash(id));}
/* the entry's quest status marks (AWJ2 1 finished, 2 restart: aw_questbook.h AW_QB_FINISHED / AW_QB_RESTART) */
static int quest_status(const char *id,int32_t stage,void *ctx){
    uint32_t offset,length,flags=0;(void)ctx;
    return journal_row(id,stage,&offset,&length,&flags)?(int)(flags&(AW_QB_FINISHED|AW_QB_RESTART)):0;
}
static int book_quests(void){
    FILE *f=NULL;byte header[8],row[160];int i,j,count=0,size,kept=0,ok;aw_qb_dated_t *dated=NULL;
    if(aw_save_script_export)(void)aw_save_script_export(&aw_ledger);   /* the book reads the tables only */
    size=COM_FOpenFile("world/quests.awq",&f);
    if(f && (size<8 || fread(header,1,8,f)!=8 || memcmp(header,"AWQ1",4) ||
             (count=(int)u32(header+4))<0 || count>AW_QB_QUESTS || size!=8+count*160))count=0;
    book->quests=(aw_qb_quest_t *)AW_TryMalloc((unsigned long)(count+aw_jhist.count+1)*sizeof(aw_qb_quest_t));
    dated=(aw_qb_dated_t *)AW_TryMalloc((unsigned long)(aw_jhist.count+1)*sizeof(aw_qb_dated_t));
    if(!book->quests || !dated){if(f)fclose(f);free(dated);return 0;}
    for(i=0;f && i<count;i++){
        if(fread(row,1,160,f)!=160 || !memchr(row,0,64) || !memchr(row+64,0,96))break;
        if(!AW_QuestBookStage(&aw_ledger,(char *)row) && !dated_quest((char *)row))continue;
        memcpy(book->quests[kept].id,row,64);memcpy(book->quests[kept].title,row+64,96);kept++;
    }
    if(f)fclose(f);
    /* the dated history (aw_jhist.h) by its quests' name hashes: the catalogue's id, else (no world/quests.awq, an
     * older image) the id the 32-slot table holds, named as before */
    {uint32_t *hash=(uint32_t *)AW_TryMalloc((unsigned long)(kept+1)*sizeof(uint32_t));int catalogued=kept;
    if(!hash){free(dated);return 0;}
    for(i=0;i<catalogued;i++)hash[i]=AW_LedgerNameHash(book->quests[i].id);
    for(j=0;j<aw_jhist.count;j++){
        const aw_jhist_entry_t *h=&aw_jhist.entry[j];int q;
        dated[j].id=NULL;
        for(i=0;i<catalogued && !dated[j].id;i++)if(hash[i]==h->quest)dated[j].id=book->quests[i].id;
        for(q=0;q<aw_state.count[AW_JOURNAL] && !dated[j].id;q++)
            if(AW_LedgerNameHash(aw_state.values[AW_JOURNAL][q].id)==h->quest)dated[j].id=aw_state.values[AW_JOURNAL][q].id;
        dated[j].stage=h->stage;dated[j].days=h->days;dated[j].milliseconds=h->milliseconds;
        if(!dated[j].id || (dated[j].id>=book->quests[0].id && dated[j].id<book->quests[catalogued].id))continue;
        for(i=catalogued;i<kept && Q_strcasecmp(book->quests[i].id,(char *)dated[j].id);i++);
        if(i<kept){dated[j].id=book->quests[i].id;continue;}
        snprintf(book->quests[kept].id,sizeof(book->quests[kept].id),"%s",dated[j].id);
        strcpy(book->quests[kept].title,book->quests[kept].id);
        for(i=0;book->quests[kept].title[i];i++)if(book->quests[kept].title[i]=='_')book->quests[kept].title[i]=' ';
        kept++;
    }
    free(hash);}
    book->nquests=kept;
    ok=AW_QuestBookBuild(&book->qb,book->quests,kept,&aw_ledger,dated,aw_jhist.count,quest_status,NULL);
    free(dated);
    return ok;
}
/* the names listed: the active ones, or all of them ("Show all", OpenMW's journal window) */
static void book_shown(void){
    book->nshown=AW_QuestBookShown(&book->qb,book->all,book->shown,book->qb.groups);
    book->index_top=book->selection=0;
}
/* The dated journal (JOURNAL-ORIGINAL-VIEW-59): every entry's text read once here, the kept stages without a date
 * first (an older save's, no heading), then the dated ones as earned, each day under its heading; laid out with the
 * book's font. 0 out of memory. */
static int book_dated(void){
    int pass,i,ok=1,got;const char *t;
    topic_list();   /* JOURNAL-LOOK-NOT-ORIGINAL-75: the journal's topics, whose names are its links */
    book->dated_links=0;
    for(pass=0;pass<2 && ok;pass++)
        for(i=0;i<book->qb.entries && ok;i++){
            const aw_qb_entry_t *e=&book->qb.entry[i];
            if((e->dated==AW_QB_UNDATED)!=(pass==0))continue;
            if(!entry_text(entry_id(i),e->stage,book->raw,sizeof(book->raw)))
                t="This earned entry has no matching text in the installed journal catalogue. Its quest stage and date remain saved.";
            else if(!book->raw[0])continue;   /* an empty entry (JOURNAL-NOTICE-EMPTY-ENTRY-67): its mark only, as OpenMW */
            else if(!expand_entry())t="This entry exceeds the reader's text capacity. Its saved history remains intact.";
            else {
                /* the topic names in it marked as links (into raw, free once the text is filled), their rows kept in
                 * the order of the marks of the dated journal's text */
                t=book->text;
                if(book->topics && (got=journal_mark(book->text,book->raw,(int)sizeof(book->raw),book->link_row,BOOK_LINKS))>0){
                    if(book->dated_links+got>book->dated_cap){
                        int cap=book->dated_cap?book->dated_cap:64;short *rows;
                        while(cap<book->dated_links+got)cap*=2;
                        rows=(short *)AW_TryMalloc((unsigned long)cap*sizeof(short));
                        if(!rows){ok=0;break;}
                        if(book->dated_links)memcpy(rows,book->dated_row,(size_t)book->dated_links*sizeof(short));
                        free(book->dated_row);book->dated_row=rows;book->dated_cap=cap;
                    }
                    memcpy(book->dated_row+book->dated_links,book->link_row,(size_t)got*sizeof(short));
                    book->dated_links+=got;t=book->raw;
                }
            }
            ok=AW_JournalViewAdd(&book->jv,e->dated==AW_QB_UNDATED?-1:e->days,t);
        }
    AW_UIBookBegin();
    if(ok)ok=AW_JournalViewLayoutSpaced(&book->jv,AW_UILine,BOOK_WIDTH,&dated_spacing);
    AW_UIBookEnd();
    return ok;
}
/* back to the dated journal, at the spread it was left at (the book opens at its newest) */
static void show_dated(void){
    book->index_mode=0;book->filter=-1;book->entry=BOOK_DATED;book->hits=0;book->link_pressed=-1;
    book->spread=book->dated_left;   /* JOURNAL-LOOK-NOT-ORIGINAL-75: the spread it was left at (the newest at opening) */
}
static void open_journal(void){
    int n;
    /* aw_journal topic NAME (dbg journal topic): a topic page's entries printed, the book left shut */
    if(Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),"topic")){topic_page_report();return;}
#ifdef AW_PIT_LINK
    if(pit_window_refused("Journal is disabled in the Vivec Arena mode."))return;
#endif
    if(!allowed() || !AW_ControlAllowed(AW_CONTROL_PLAYER))return;
    book=(book_t *)AW_TryCalloc(1,sizeof(*book));if(!book){Con_Printf("Journal reader: not enough memory.\n");return;}
    book->link_hover=book->link_pressed=-1;
    n=0;
    if(book_quests()){
        n=book->qb.groups?book->qb.groups:1;
        book->shown=(int *)AW_TryMalloc((unsigned long)n*sizeof(int));
        book->index_x=(int *)AW_TryMalloc((unsigned long)n*sizeof(int));
        book->index_y=(int *)AW_TryMalloc((unsigned long)n*sizeof(int));
        book->index_rows=(int *)AW_TryMalloc((unsigned long)n*sizeof(int));
    }
    if(!n || !book->shown || !book->index_x || !book->index_y || !book->index_rows || !book_dated()){
        Con_Printf("Journal reader: not enough memory.\n");
        book_free();return;
    }
    book->dated_left=AW_JournalViewNewest(&book->jv);book_shown();show_dated();
    AW_UIPaperOpen();   /* READING-PAPER-BACKGROUNDS-75 (D2): the original's book; closed by book_free */
    opened(2);
    Con_Printf("Journal: %ld entries (%ld dated), %ld quests started, %ld names listed; %ld pages, %ld links; reader %ld bytes.\n",
        (long)book->qb.entries,(long)aw_jhist.count,(long)book->qb.started,(long)book->nshown,(long)book->jv.pages,
        (long)book->dated_links,
        (long)(sizeof(*book)+book->jv.cap+(unsigned long)book->jv.line_cap*sizeof(aw_jv_line_t)+(unsigned long)book->nquests*sizeof(aw_qb_quest_t)+
               (unsigned long)book->dated_cap*sizeof(short)+(unsigned long)(book->jv.pages+1)*sizeof(aw_jv_links_t)+
               (unsigned long)book->qb.entries*sizeof(aw_qb_entry_t)+(unsigned long)n*(4*sizeof(int)+sizeof(aw_qb_group_t))));
}
/* INVENTORY-HINT-PER-KIND (the look book's page; EQUIP-ACTION-REGRESSION-62, INVENTORY-EQUIPPED-LABEL-67): aw_inventory
 * keys reads back the key line as the next frame draws it for the selected row: the row, its id, its tab and whether
 * it is worn, the action the line names (its word as drawn: equip, unequip, use, drink, eat, read, alchemy...; none
 * when the item has none or its token does not fit) and both rows. Composed by the draw's own functions only when
 * asked: nothing kept, nothing per frame. */
static void inventory_keys_report(void){
    char row[96],action[48],close[24],info[40],o[16];aw_inventory_item_t *item;
    if(modal!=3 || !inventory){Con_Printf("Inv keys: none (the inventory is not open)\n");return;}
    item=inventory_selected();
    inventory_keyline_row(item,row,sizeof(row),action,sizeof(action));
    inventory_close_words(close,sizeof(close));
    if(!item){
        Con_Printf("Inv keys: no item (the %s list is empty), action none; line \"%s\"; top \"%s   Tab category   %s sort\"\n",
                   inventory_categories[inventory->category],row,close,AW_TextKeyName(INV_SORT_KEY,o,sizeof(o)));
        return;
    }
    inventory_info_words(info,sizeof(info));
    Con_Printf("Inv keys: row %d id \"%s\" (%s%s), action %s; line \"%s\"; top \"%s   Tab category   %s sort   %s\"\n",
               inventory->selected,item->id,inventory_categories[inventory->category],
               AW_InventoryEquipped(&aw_state,item->id)?", worn":"",action[0]?action:"none",row,close,AW_TextKeyName(INV_SORT_KEY,o,sizeof(o)),info);
}
static void inventory_command(void){
    if(Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"keys")){inventory_keys_report();return;}
    if(Cmd_Argc()==1)AW_InventoryOpen();else AW_InventoryGrantCommand();
}
/* DBG-WINDOW-TARGETS-73 / INVENTORY-ROW-NO-HOVER-73: what lights up under the pointer in the inventory, found as the
 * draw and a click find it (aw_dialwin.c aw_pointer prints it after each move while the inventory is open) */
void AW_InventoryHoverReport(void);
/* INVENTORY-HOVER-NO-ITEM-INFO-73: the tip as the next frame draws it: its row, caption, lines (and those left out),
 * box (x y w h), and the cost so far: tips made, the game files' reads they and the boxes made, the last tip's bytes */
static void inventory_tip_report(void){
    const aw_iteminfo_t *t;
    if(modal!=3 || !inventory)return;
    inventory_tip_update();
    if((t=inventory->tip)!=NULL)
        Con_Printf("Inv tip: row %d \"%s\", %d lines (%d left out), box %d %d %d %d; %lu made, %lu file reads, %lu bytes\n",
                   inventory->tip_row,t->title,t->lines,t->cut,t->box[0],t->box[1],t->box[2],t->box[3],inv_tips_made,
                   inv_extra_reads,inv_tip_bytes);
    else Con_Printf("Inv tip: none (%s); %lu made, %lu file reads\n",!inventory_style2()?"style 1":
                    inventory->tip_keys?"a key was pressed; it is back when the pointer moves":
                    inventory->tip_row>=0?"not enough memory":"no row under the pointer",inv_tips_made,inv_extra_reads);
}
void AW_InventoryHoverReport(void){
    const char *why;int row=inventory_hover(&why);aw_inventory_item_t *it;
    if(row<0)Con_Printf("Inv hover: none (%s)\n",why?why:"off the list");
    else{
        it=inventory_item(row,NULL);
        Con_Printf("Inv hover: row %d id \"%s\" (%s)\n",row,it?it->id:"",row==inventory->held_row?"pressed":"over");
    }
    inventory_tip_report();
}
/* DBG-WINDOW-TARGETS-73 (dbg invrows): the inventory reports what it draws for a click, as the dialogue window's
 * aw_dial_rows: the layout generation, the category, sort, count, top and selection, then each visible row with its
 * screen rectangle (x y w h: the band the selected row's fill covers; a left click in it picks the row, a second one on
 * the same row within half a second does the item's action), its item's count, worn mark, record id and name, then
 * what lights up under the pointer, and the last sound the window asked for (SOUND PARITY: its SOUN id; played, or not:
 * no such row in this build's sound table, no converted file or the scripts not loaded). Reads only; nothing in the game
 * changes. */
static void inventory_sound_report(void){
    if(!inv_sounds_asked){Con_Printf("Inv sound: none asked\n");return;}
    Con_Printf("Inv sound: last \"%s\" %s, %lu asked\n",inv_sound_last,inv_sound_played>0?"played":inv_sound_played==0?
               "not played (not in this build's sound table, no converted file or the scripts not loaded)":
               inv_sound_played==-2?"not played (the menu click sound is off: Options > Audio or dbg clicksound)":
               "no sound player",inv_sounds_asked);
}
static void inventory_rows_command(void){
    static const char *const sorts[]={"name","value","weight","count"};
    int i,row,right;aw_inventory_item_t *it;
    if(modal!=3 || !inventory){Con_Printf("Inv rows: no inventory open\n");inventory_sound_report();return;}
    inventory_watch();inventory_layout();right=inventory_list_right();
    Con_Printf("Inv rows: generation %lu, category %d %s, sort %s, %d items, top %d, selection %d\n",inv_gen,
               inventory->category,inventory_categories[inventory->category&7],sorts[inventory->sort>=0 && inventory->sort<INV_SORT_MODES?inventory->sort:0],
               inventory->count,inventory->top,inventory->count?inventory->selected:-1);
    Con_Printf("Inv sort: %s\n",inventory_sort_up()?"ascending":"descending");
    for(i=0;i<INV_VISIBLE && (row=inventory->top+i)<inventory->count;i++){
        if(!(it=inventory_item(row,NULL)))break;
        Con_Printf("Inv row %d: %d %d %d %d count %ld worn %d id \"%s\" name \"%s\"\n",row,130,INV_LIST_Y+i*INV_ROW_H,
                   right-130,INV_ROW_H,(long)AW_StateGet(&aw_state,AW_ITEM,it->id),AW_InventoryEquipped(&aw_state,it->id)>0,
                   it->id,it->name);
    }
    AW_InventoryHoverReport();
    inventory_sound_report();
}
/* aw_dial.h aw_journal_entry_exists: the journal table has (ID, INDEX) (JOURNAL-LOWER-INDEX-ENTRY-64) */
static int journal_entry_exists(const char *id,int32_t index){
    uint32_t offset,length,flags;char low[AW_QB_ID];int i;
    for(i=0;i<AW_QB_ID-1 && id[i];i++)low[i]=(char)(id[i]>='A' && id[i]<='Z'?id[i]-'A'+'a':id[i]);
    low[i]=0;
    /* JOURNAL-NOTICE-EMPTY-ENTRY-67: 2 for a row whose text is empty (its terminating zero alone, prepare_world_ui.py
     * journal_assets): dated for its mark, no notice (aw_jhist.h AW_JH_SILENT) */
    if(!journal_row(low,(int)index,&offset,&length,&flags))return 0;
    return length<=1?2:1;
}
/* aw_events.h (DBG-GAME-EVENT-LINES-73): the table's marks of (ID, INDEX), as the book reads them (quest_status) */
int AW_JournalEntryFlags(const char *id,int32_t index){
    char low[AW_QB_ID];int i;
    if(!id)return 0;
    for(i=0;i<AW_QB_ID-1 && id[i];i++)low[i]=(char)(id[i]>='A' && id[i]<='Z'?id[i]-'A'+'a':id[i]);
    low[i]=0;
    return quest_status(low,index,NULL);
}
/* DBG-AUTODIALOGUE-73, the journal chain (aw_events.h AW_JournalEntryShown): quest ID (lower case) finished by its
 * dated entries, their status marks replayed in the order earned (aw_questbook.c, OpenMW quest.cpp addEntry); a
 * Journal command that gives the notice always dates its entry, so the kept stage without a date is not asked */
static int dated_finished(const char *id){
    uint32_t hash=AW_LedgerNameHash(id);int i,s,finished=0;
    for(i=0;i<aw_jhist.count;i++){
        if(aw_jhist.entry[i].quest!=hash || aw_jhist.entry[i].stage<=0)continue;
        s=quest_status(id,aw_jhist.entry[i].stage,NULL);
        if(s&AW_QB_FINISHED)finished=1;
        else if(s&AW_QB_RESTART)finished=0;
    }
    return finished;
}
/* ... the quest list's row of ID, as book_quests and AW_QuestBookBuild make it: the catalogue's name (world/quests.awq),
 * "" for a catalogued quest without one (the list leaves it out), the id with spaces for a quest the catalogue lacks;
 * the row finished when any quest of that name is (names compared without case) */
static void quest_row_shown(const char *id,const char *low,char *name,int capacity,int *finished){
    FILE *f=NULL;byte header[8],row[160];char title[AW_QB_TITLE];int i,count=0,size,pass,found=0;long base;
    title[0]=0;*finished=0;
    size=COM_FOpenFile("world/quests.awq",&f);
    if(f && size>=8 && fread(header,1,8,f)==8 && !memcmp(header,"AWQ1",4) && (count=(int)u32(header+4))>=0 &&
       count<=AW_QB_QUESTS && size==8+count*160){
        base=ftell(f);
        for(pass=0;pass<2 && (!pass || (found && title[0] && !fseek(f,base,SEEK_SET)));pass++)
            for(i=0;i<count;i++){
                if(fread(row,1,160,f)!=160 || !memchr(row,0,64) || !memchr(row+64,0,96))break;
                if(!pass && !strcmp((char *)row,low)){memcpy(title,row+64,sizeof(title));found=1;break;}
                if(pass && !Q_strcasecmp((char *)row+64,title) && dated_finished((char *)row))*finished=1;
            }
    }
    if(f)fclose(f);
    if(!found){
        snprintf(title,sizeof(title),"%s",id);
        for(i=0;title[i];i++)if(title[i]=='_')title[i]=' ';
        *finished=dated_finished(low);
    }
    if(name)snprintf(name,capacity,"%s",title);
}
int AW_JournalEntryShown(const char *id,int32_t index,char *text,int capacity,char *name,int name_capacity,int *finished){
    char low[AW_QB_ID],*raw;int i,found,done=0;aw_textdef_values_t v;
    if(text && capacity>0)text[0]=0;
    if(name && name_capacity>0)name[0]=0;
    if(finished)*finished=0;
    if(!id || !text || capacity<2)return 0;
    for(i=0;i<AW_QB_ID-1 && id[i];i++)low[i]=(char)(id[i]>='A' && id[i]<='Z'?id[i]-'A'+'a':id[i]);
    low[i]=0;
    if((name && name_capacity>0) || finished)quest_row_shown(id,low,name_capacity>0?name:NULL,name_capacity,finished?finished:&done);
    /* the page's text: entry_text and expand_entry, into buffers of this call (the book may be closed) */
    if(!(raw=(char *)AW_TryMalloc(sizeof(book->raw))))return 0;
    found=entry_text(low,(int)index,raw,(int)sizeof(book->raw));
    if(found){AW_TextDefinesPlayer(&v);found=AW_TextDefines(text,capacity,raw,&v)<capacity-1?1:2;}
    else text[0]=0;
    free(raw);
    return found;
}
/* the console's marker commands (MAP-MULTI-MARKERS-66), in the style of dbg tp and dbg item's searches */
static int mm_player_point(float *point){
    edict_t *e;
    if(!sv.active || !svs.clients || !(e=svs.clients[0].edict))return 0;
    return AW_WorldToSource(sv.name,e->v.origin,point);
}
static int mm_open_map(void){
    keydest_t previous=key_dest;
    if(modal==1)return 1;
    if(modal){Con_Printf("Close the current panel first.\n");return 0;}
    key_dest=key_game;open_normal_map();
    if(modal!=1){key_dest=previous;Con_Printf("The map cannot open now.\n");return 0;}
    return 1;
}
static void mm_command(void){
    const char *sub=Cmd_Argc()>1?Cmd_Argv(1):"";char arg[96];int i,k,n=0;float p[3];const aw_mapmark_t *m;
    arg[0]=0;
    for(i=2;i<Cmd_Argc();i++){
        if(arg[0] && strlen(arg)+1<sizeof(arg))strcat(arg," ");
        strncat(arg,Cmd_Argv(i),sizeof(arg)-strlen(arg)-1);
    }
    mm_max();mm_migrate();
    if(!*sub || !strcmp(sub,"find") || !strcmp(sub,"list")){
        for(k=0;(k=AW_MapMarkFind(arg,k))>=0;k++){
            m=AW_MapMark(k);p[0]=m->x;p[1]=m->y;p[2]=0;
            Con_Printf("%3d %s (%s) %ld %ld\n",k+1,m->name,AW_RegionNameAt(p)?AW_RegionNameAt(p):"no region",(long)m->x,(long)m->y);n++;
        }
        Con_Printf("%d of %d markers (at most %d)%s%s.\n",n,AW_MapMarksCount(),AW_MapMarksMax(),arg[0]?" match ":"",arg);
        if(!*sub)Con_Printf("Usage: marker find|show|add|del|clear|hot [text]\n");
    }else if(!strcmp(sub,"show")){
        if((i=AW_MapMarkLookup(arg))<0){Con_Printf("No marker %s.\n",arg);return;}
        if(mm_open_map())mm_centre(i);
    }else if(!strcmp(sub,"add")){
        if(!mm_player_point(p)){Con_Printf("Marker not set: no outdoor position here.\n");return;}
        i=AW_MapMarkAdd(p[0],p[1],arg[0]?arg:mm_default_name(p));
        if(i==-1)Con_Printf("Markers full: %d (aw_map_markers_max).\n",AW_MapMarksMax());
        else if(i<0)Con_Printf("Marker not set: not enough memory.\n");
        else Con_Printf("Map marker %d: %s at %ld %ld.\n",i+1,AW_MapMark(i)->name,(long)p[0],(long)p[1]);
    }else if(!strcmp(sub,"del")){
        if((i=AW_MapMarkLookup(arg))<0){Con_Printf("No marker %s.\n",arg);return;}
        Con_Printf("Map marker %d (%s) removed.\n",i+1,AW_MapMark(i)->name);mm_delete(i);
    }else if(!strcmp(sub,"clear")){
        if(!AW_MapMarksCount()){Con_Printf("No markers.\n");return;}
        if(mm_open_map()){mm_menu_open();mm_confirm=1;}   /* the Yes/No box on the map */
    }else if(!strcmp(sub,"hot")){
        if(!strcmp(arg,"off")){AW_MapHotOff();Con_Printf("Hot marker off.\n");return;}
        if(arg[0]){
            if((i=AW_MapMarkLookup(arg))<0){Con_Printf("No marker %s.\n",arg);return;}
            AW_MapHotSet(AW_MapMark(i)->x,AW_MapMark(i)->y);Con_Printf("Hot marker follows %s.\n",AW_MapMark(i)->name);return;
        }
        if(!mm_player_point(p)){Con_Printf("Hot marker not set: no outdoor position here.\n");return;}
        AW_MapHotSet((float)floor(p[0]+.5f),(float)floor(p[1]+.5f));Con_Printf("Hot marker at %ld %ld.\n",(long)p[0],(long)p[1]);
    }else Con_Printf("Usage: marker find|show|add|del|clear|hot [text]\n");
}
/* NAV-HOT-MARKER-COMPASS-66: a thin strip at the top of the view (aw_compass 1, off by default): north (N) and the
 * hot marker (an orange mark; at the strip's end when behind), with its distance in rough steps. 120 x 7 pixels. */
static void compass_draw(void){
    float here[3],hx,hy,yaw=cl.viewangles[YAW],rel,dist;int w=120,x0,y,cx,x;edict_t *e;const char *how;
    if(!aw_compass.value || modal || !sv.active || !svs.clients || !(e=svs.clients[0].edict))return;
    cx=r_refdef.vrect.x+r_refdef.vrect.width/2;x0=cx-w/2;y=r_refdef.vrect.y+1;
    if(x0<0)return;
    AW_UIFill(x0,y,w,7,AW_UIColor(15,20,23));AW_UIFill(x0,y+7,w,1,AW_UIColor(202,165,96));
    AW_UIFill(cx,y,1,2,AW_UIColor(202,165,96));
    /* a bearing B (degrees, 90 = north as the map shows it) left of the view is left on the strip; 90 degrees a side */
    rel=90-yaw;while(rel>180)rel-=360;while(rel<-180)rel+=360;
    if(rel>=-90 && rel<=90)AW_UIText(cx-(int)(rel*(w/2-4)/90)-2,y,"N",-1);
    if(!AW_MapHotGet(&hx,&hy) || !AW_WorldToSource(sv.name,e->v.origin,here))return;
    rel=(float)(atan2(hy-here[1],hx-here[0])*180/M_PI)-yaw;while(rel>180)rel-=360;while(rel<-180)rel+=360;
    x=cx-(int)((rel<-90?-90:rel>90?90:rel)*(w/2-4)/90);
    AW_UIFill(x-1,y+1,3,5,AW_UIColor(255,140,0));
    dist=(float)sqrt((hx-here[0])*(hx-here[0])+(hy-here[1])*(hy-here[1]));
    how=dist<AW_MAPFOG_CELL/16?"here":dist<AW_MAPFOG_CELL*2?"near":"far";
    AW_UIText(x0+w+3,y,how,-1);
}
/* MAP-VERSION-2-DEFAULT-68: dbg dbgmap on/off (true/false, 1/0; bare: the other way) shows map version 1, the debug map,
 * or version 2; dbg maptype 1/2 sets the version (bare: prints it). One saved value, aw_map_version, read when the map
 * opens (the console closes the map, so the next opening shows it). */
static void map_version_said(void){
    Con_Printf("Map version %d%s, from the next opening of the map.\n",aw_map_version.value==1?1:2,
               aw_map_version.value==1?" (the debug map)":" (the default)");
}
static void map_debug_command(void){
    const char *s=Cmd_Argv(1);int on;
    if(Cmd_Argc()<2)on=aw_map_version.value!=1;
    else if(Cmd_Argc()==2 && (!Q_strcasecmp((char *)s,"on") || !Q_strcasecmp((char *)s,"true") || !strcmp(s,"1")))on=1;
    else if(Cmd_Argc()==2 && (!Q_strcasecmp((char *)s,"off") || !Q_strcasecmp((char *)s,"false") || !strcmp(s,"0")))on=0;
    else{Con_Printf("Usage: dbg dbgmap on/off, true/false or 1/0 (no argument toggles)\n");return;}
    Cvar_SetValue(aw_map_version.name,on?1:2);map_version_said();
}
static void map_type_command(void){
    const char *s=Cmd_Argv(1);
    if(Cmd_Argc()<2){map_version_said();return;}
    if(Cmd_Argc()!=2 || (strcmp(s,"1") && strcmp(s,"2"))){Con_Printf("Usage: dbg maptype 1/2 (1 the debug map, 2 the default)\n");return;}
    Cvar_SetValue(aw_map_version.name,s[0]=='1'?1:2);map_version_said();
}
void AW_WorldUIInit(void){aw_journal_entry_exists=journal_entry_exists;AW_InventoryInit();Cvar_RegisterVariable(&aw_map_mode);
    Cmd_AddCommand("marker",mm_command);
    aw_save_markers_encode=AW_MapMarksEncode;aw_save_markers_decode=AW_MapMarksDecode;
    aw_save_markers_loaded=mm_loaded;aw_save_markers_reset=mm_reset;aw_hud_compass_draw=compass_draw;
    aw_journal_palette=journal_palette;   /* JOURNAL-LOOK-NOT-ORIGINAL-75 */
    Cvar_RegisterVariable(&aw_map_debug_available);
    Cvar_RegisterVariable(&aw_map_lava);Cvar_RegisterVariable(&aw_map_format);
    Cvar_RegisterVariable(&aw_key_inv_use);Cvar_RegisterVariable(&aw_key_inv_drop);   /* OPENING-TUTORIAL-KEYS-65 */
    Cvar_RegisterVariable(&aw_key_inv_info);   /* INVENTORY-ITEM-INFO-67 */
    Cvar_RegisterVariable(&aw_map_markers_max);Cvar_RegisterVariable(&aw_compass);    /* MAP-MULTI-MARKERS-66 */
    Cvar_RegisterVariable(&aw_map_version);   /* MAP-VERSION-2-DEFAULT-68 */
    Cvar_RegisterVariable(&aw_journal_buttons);   /* READING-PAPER-BACKGROUNDS-75 D2b */
    Cvar_RegisterVariable(&aw_map_picture);   /* MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75) */
    Cvar_RegisterVariable(&aw_inventory_style);Cvar_RegisterVariable(&aw_key_inv_close);   /* INVENTORY-ITEM-INFO-STYLE2-66 */
    Cvar_RegisterVariable(&aw_stolenhint);
    Cmd_AddCommand("aw_map_debug",map_debug_command);Cmd_AddCommand("aw_map_type",map_type_command);
    Cmd_AddCommand("aw_teleport_map",open_teleport_map);Cmd_AddCommand("aw_worldmap",open_normal_map);Cmd_AddCommand("aw_journal",open_journal);Cmd_AddCommand("aw_inventory",inventory_command);
    Cmd_AddCommand("aw_inv_rows",inventory_rows_command);}   /* DBG-WINDOW-TARGETS-73 */
/* DBG-AUTODIALOGUE-73: where the open window's pointer is (in_amiga.c aw_pointer reports it and moves it by deltas) */
void AW_WorldUIPointer(int *x,int *y);
void AW_WorldUIPointer(int *x,int *y){*x=mouse_x;*y=mouse_y;}
void AW_WorldUIMouse(int dx,int dy){
    int top;
    if(!modal || key_dest!=key_menu)return;
    if(modal==3 && inventory && (dx || dy))inventory->tip_keys=0;   /* INVENTORY-HOVER-NO-ITEM-INFO-73: the pointer again */
    if(modal==1 && drag){
        map_world_placed=1;   /* MAP-WORLD-TAB-BLANK-67: a pan the player makes is kept */
        if(marker_click){
            marker_drag_x+=dx;marker_drag_y+=dy;
            if(marker_drag_x*marker_drag_x+marker_drag_y*marker_drag_y>9){
                map_x-=marker_drag_x*map_step;map_y-=marker_drag_y*map_step;marker_click=0;
            }
        }else{map_x-=dx*map_step;map_y-=dy*map_step;}
    }
    mouse_x=minmax(mouse_x+dx,0,319);mouse_y=minmax(mouse_y+dy,0,199);
    /* INVENTORY-DOUBLECLICK-62: the count slider held (the inventory's box or, ALCHEMY-NAME-AND-REPEAT-74, a panel's) */
    if((modal==3 || modal==4) && count_box.open){
        if(drag==K_MOUSE1 && count_box.drag)
            count_box.count=AW_InventorySliderCount(mouse_x,INV_CONFIRM_RAIL_X,INV_CONFIRM_RAIL_W,count_box.max);
    }else if(modal==4 && drag==K_MOUSE1 && aw_worldui_panel_drag)aw_worldui_panel_drag(mouse_x,mouse_y);   /* a scroll bar */
    else if(modal==3 && inventory && inventory->info){      /* INVENTORY-ITEM-INFO-67: the box's scroll bar held */
        if(drag==K_MOUSE1)AW_ItemInfoDrag(inventory->info,mouse_y);
    }else if(modal==3 && inventory && drag==K_MOUSE1){
        top=AW_UIScrollHit(INV_SCROLL_X+2,minmax(mouse_y,INV_LIST_Y+10,INV_LIST_Y+INV_SCROLL_H-11),
            INV_SCROLL_X,INV_LIST_Y,INV_SCROLL_H,inventory->count,INV_VISIBLE,inventory->top);
        if(top>=0)inventory_scroll(top);
    }
    if(modal==2 && book->index_mode && drag){
        top=AW_UIScrollHit(306,minmax(mouse_y,40,165),304,40,126,book->nshown,(book->index_end-book->index_top),book->index_top);
        if(top>=0){book->index_top=top;book->selection=top;AW_UIBookBegin();index_layout();AW_UIBookEnd();}
    }
}
/* MAP-VERSION-2-DEFAULT-68: the key the player bound to the map's command closes it too (as the stats window's own key),
 * and version 2's footer names that key (aw_textdef.c AW_TextBoundKeyForCommand), never a fixed letter */
static int map_own_key(int key){return key>=0 && key<256 && keybindings[key] && !Q_strcasecmp(keybindings[key],"aw_worldmap");}
static void flip(int direction){
    int entry;
    if(direction>0 && book->spread+2<book->count){book->spread+=2;return;}
    if(direction<0 && book->spread>0){book->spread-=2;return;}
    entry=next_entry(book->entry,direction);
    if(entry>=0){load_entry(entry);if(direction<0)book->spread=((book->count-1)/2)*2;}
}
/* JOURNAL-INDEX-LETTERS-OVERLAP-75 (v5 keys): v5's index answers the keys as the maintainer's mockup does (its step,
 * choose and back, December 2026): the arrows move a highlight from box to box, Enter or Space acts on the highlighted
 * box as its click does, a typed letter with topics opens its page, and Escape backs out one step (AW_WorldUIKey). T,
 * Tab and Q keep their meanings, so they are not typed letters, and J closes the journal as before. The first v5
 * (8188054d2) took no arrows and no typed letters on its index. A letter's page's row I (of letter_row) is the box
 * V5_ROW_FOCUS + I. */
#define V5_ROW_FOCUS 100
#define V5_BOXES 32
/* the boxes that act now, in the mockup's order (the tabs, the letters with topics or the rows in view, Cancel or
 * Back): their ids into ID, their boxes (x, y, w, h) into B; their count */
static int v5_boxes(int *id,int (*b)[4]){
    int k,j,n=0;
    for(k=INDEX_TOPICS;k<=INDEX_QUESTS;k++){id[n]=k;index_hit(k,&b[n][0],&b[n][1],&b[n][2],&b[n][3]);n++;}
    if(!book->letter){
        for(k=0;k<26;k++)if(letter_topics(k)){id[n]=k;index_hit(k,&b[n][0],&b[n][1],&b[n][2],&b[n][3]);n++;}
    }else for(j=0;j<V5_LIST_ROWS && book->topic_top+j<book->letter_rows;j++){   /* index_list_at's boxes */
        id[n]=V5_ROW_FOCUS+book->topic_top+j;
        b[n][0]=V5_LIST_X;b[n][1]=V5_LIST_Y+j*V5_LIST_ROW-8;b[n][2]=V5_LIST_W;b[n][3]=15;n++;
    }
    id[n]=INDEX_CANCEL;index_hit(INDEX_CANCEL,&b[n][0],&b[n][1],&b[n][2],&b[n][3]);n++;
    return n;
}
/* the highlighted box's id, -1 none: only while the pointer stays where it was when the key moved the highlight (a
 * pointer that moves takes it, as the mockup's) and while the box acts on the page shown */
static int v5_focus(void){
    int id[V5_BOXES],b[V5_BOXES][4],n,i,f=book->v5_key-1;
    if(f<0)return -1;
    if(mouse_x!=book->v5_mx || mouse_y!=book->v5_my){book->v5_key=0;return -1;}
    for(n=v5_boxes(id,b),i=0;i<n;i++)if(id[i]==f)return f;
    return -1;
}
static void v5_set_focus(int f){book->v5_key=f+1;book->v5_mx=mouse_x;book->v5_my=mouse_y;}
/* an arrow (SX, SY: one of them 1 or -1): the mockup's step, from the highlighted box to the box whose centre lies that
 * way, within the cone where it is sideways less than 1.4 times as far plus 6 pixels, the one with the least distance
 * plus twice the sideways offset (the first of equals); nothing highlighted: the first letter with topics or the first
 * row in view, else Topics. The mockup lists all of a letter's rows; this page has room for four, so an arrow past the
 * rows in view moves them by one. */
static void v5_step(int sx,int sy){
    int id[V5_BOXES],b[V5_BOXES][4],n=v5_boxes(id,b),i,a=-1,best=-1,cost=0x7fffffff,dx,dy,dist,err,f=v5_focus();
    for(i=0;i<n;i++)if(id[i]==f)a=i;
    if(a<0){v5_set_focus(n>3?id[2]:INDEX_TOPICS);return;}
    if(f>=V5_ROW_FOCUS && !sx){
        int row=f-V5_ROW_FOCUS;
        if(sy>0 && row==book->topic_top+V5_LIST_ROWS-1 && row+1<book->letter_rows){book->topic_top++;v5_set_focus(f+1);return;}
        if(sy<0 && row==book->topic_top && row>0){book->topic_top--;v5_set_focus(f-1);return;}
    }
    for(i=0;i<n;i++){
        if(i==a)continue;
        dx=2*b[i][0]+b[i][2]-2*b[a][0]-b[a][2];   /* twice the centres' offsets, so no halves */
        dy=2*b[i][1]+b[i][3]-2*b[a][1]-b[a][3];
        dist=sx*dx+sy*dy;err=abs(sx*dy-sy*dx);
        if(dist>0 && err*10<dist*14+120 && dist+2*err<cost){best=i;cost=dist+2*err;}
    }
    if(best>=0)v5_set_focus(id[best]);
}
/* Enter or Space: the highlighted box acts as its click does */
static void v5_pick(void){
    int f=v5_focus();
    book->v5_key=0;
    if(f<0)return;
    if(f<26)topic_letter_rows('a'+f);
    else if(f>=V5_ROW_FOCUS){book->index_mode=0;load_topic(book->letter_row[f-V5_ROW_FOCUS]);}
    else if(f==INDEX_QUESTS){book->index_mode=1;book->selection=book->index_top=0;}
    else if(f==INDEX_CANCEL && !book->letter)show_dated();
    else book->letter=0;   /* Topics, or Back on a letter's page: the letters */
}
/* v5's keys on its index, on both pages (after T, Tab and Q); 1 when taken */
static int v5_keys(int key){
    int c=key>='A' && key<='Z'?key-'A'+'a':key;
    if(key==K_UPARROW || key==K_DOWNARROW){v5_step(0,key==K_UPARROW?-1:1);return 1;}
    if(key==K_LEFTARROW || key==K_RIGHTARROW){v5_step(key==K_LEFTARROW?-1:1,0);return 1;}
    if(key==K_ENTER || key==K_SPACE){v5_pick();return 1;}
    if(c>='a' && c<='z'){if(letter_topics(c-'a'))topic_letter_rows(c);return 1;}
    return 0;
}
int AW_WorldUIKey(int key,int down){
    int n,pointed=-1;
    if(!modal)return 0;
    if(key_dest!=key_menu){close_panel();return 0;}
    if(!down){
        /* a left click without a drag no longer places a marker (the right button does, MAP-MULTI-MARKERS-66) */
        if(modal==1 && key==K_MOUSE1 && marker_click)marker_click=0;
        if((modal==1 && key==drag) || (modal==4 && key==K_MOUSE1) || (modal==2 && (key==K_MOUSE1 || key==K_MOUSE2)) || (modal==3 && key==K_MOUSE1))drag=0;
        if(modal==3 && key==K_MOUSE1 && inventory && inventory->info)inventory->info->drag=0;
        if(modal==3 && key==K_MOUSE1 && inventory)inventory->held_row=-1;   /* INVENTORY-ROW-NO-HOVER-73 */
        /* JOURNAL-LOOK-NOT-ORIGINAL-75: a journal link opens its topic's page when the button is let go over it (the
         * pressed colour while held, as the original's book pages) */
        /* READING-PAPER-BACKGROUNDS-75 (D2): a journal button acts when the left button is let go over it */
        if(modal==2 && key==K_MOUSE1 && book && book->button_held){
            int held=book->button_held;
            book->button_held=0;
            if(journal_button_pressed()==held){journal_click=1;AW_WorldUIKey(K_MOUSE1,1);journal_click=0;}
            return 1;
        }
        if(modal==2 && key==K_MOUSE1 && book && book->link_pressed>=0){
            int m=book->link_pressed,row;
            book->link_pressed=-1;
            if(link_at_pointer()==m && (row=link_row_of(m))>=0){book->index_mode=0;load_topic(row);}
        }
        return 1;
    }
    if(modal==4 && aw_worldui_panel_text){if(!panel_key(key,mouse_x,mouse_y))close_panel();return 1;}
    if(key==K_F10 || key=='`'){close_panel();return 0;}
    if(modal==1 && mm_key(key))return 1;   /* a marker's box, the Yes/No box or the Markers menu takes every key */
    /* ALCHEMY-NAME-AND-REPEAT-74: the count box over a panel holds its keys: Esc is its Cancel, the window stays */
    if(modal==4 && count_box.open){if(key==K_ESCAPE)count_box_close();else count_box_key(key);return 1;}
    /* a panel that must be finished (the level-up box, LEVEL-UP-58: the original's box has no cancel) takes Esc itself */
    if(key==K_ESCAPE && modal==4 && aw_worldui_panel_holds_escape){if(!panel_key(key,mouse_x,mouse_y))close_panel();return 1;}
    /* INVENTORY-HOVER-NO-ITEM-INFO-73: the row under the pointer when the pointer was the last input (POINTED, for
     * style 2's I below), then a key of the keyboard hides the tip until the pointer moves; the buttons, the wheel and
     * Shift, Ctrl and Alt alone keep it (the pointer is still what the window is about) */
    if(modal==3 && inventory){
        pointed=inventory->tip_keys?-1:inventory_hover(NULL);
        if(!((key>=K_MOUSE1 && key<=K_MOUSE3) || key==K_MWHEELUP || key==K_MWHEELDOWN || key==K_SHIFT || key==K_CTRL ||
             key==K_ALT)){inventory->tip_keys=1;inventory_tip_close();}
    }
    /* INVENTORY-DOUBLECLICK-62: Esc (or I; in style 2 Q too) in the consumable's box is its Cancel, the window stays */
    if(modal==3 && inventory && count_box.open && (key==K_ESCAPE || key=='i' || key=='I' || AW_TextKeyIs(key,"aw_inventory") ||
                                                   inventory_close_key(key))){count_box_close();return 1;}
    /* INVENTORY-ITEM-INFO-67: Esc (or I; in style 2 Q too) in the information box is its OK: back to the window */
    if(modal==3 && inventory && inventory->info && (key==K_ESCAPE || key=='i' || key=='I' || AW_TextKeyIs(key,"aw_inventory") ||
                                                    inventory_close_key(key))){inventory_info_close();return 1;}
    /* INVENTORY-ITEM-INFO-STYLE2-66, style 2: Q (aw_key_inv_close) goes back to the game; the inventory's own key (I, or
     * the key bound to aw_inventory) on an item opens its information box (Esc still closes the window, below) */
    if(modal==3 && inventory && inventory_style2()){
        if(inventory_close_key(key)){close_panel();return 1;}
        if(key=='i' || key=='I' || AW_TextKeyIs(key,"aw_inventory")){inventory_info_here(pointed);return 1;}
    }
    /* JOURNAL-INDEX-LETTERS-OVERLAP-75 (v5 keys): with v5, Escape backs out one step, as the mockup's back(): a topic's
     * or a quest's page as Tab does (to its letter's page, or the quests), a letter's page to the letters, the letters
     * or the quests to the dated journal; only the dated journal closes on it (J closes the journal from anywhere) */
    if(modal==2 && key==K_ESCAPE && book && journal_buttons_layout()==5 && (book->index_mode || book->entry!=BOOK_DATED)){
        if(!book->index_mode)key=K_TAB;
        else{
            if(book->index_mode==2 && book->letter){book->letter=0;book->v5_key=0;}
            else show_dated();
            return 1;
        }
    }
    /* PROMPT-KEYS-BOUND-75: the key bound to the window's command closes it too (its close line names that key) */
    if(key==K_ESCAPE || (modal==1 && (key=='m' || key=='M' || map_own_key(key))) || (modal==2 && (key=='j' || key=='J')) ||
       (modal==3 && (key=='i' || key=='I' || AW_TextKeyIs(key,"aw_inventory")))){close_panel();return 1;}
    /* INVENTORY-ROW-NO-HOVER-73: the row the button goes down on, before the click acts (it may scroll or read the list) */
    if(modal==3){
        if(key==K_MOUSE1 && inventory){inventory->held_row=inventory_hover(NULL);}
        inventory_key(key);return 1;
    }
    if(modal==4){if(key==K_MOUSE1)drag=K_MOUSE1;if(!panel_key(key,mouse_x,mouse_y))close_panel();return 1;}
    /* READING-PAPER-BACKGROUNDS-75 (D2): a journal button the left button goes down on is drawn pressed while held and
     * acts when let go over it (above), as the original's buttons (and the journal's links) do; let go elsewhere, it
     * does nothing. A press anywhere else acts at once, as before. */
    if(modal==2 && book && key==K_MOUSE1 && !journal_click){
        int held=journal_button_pressed();
        if(held){book->button_held=held;return 1;}
    }
    if(modal==1){
        if(key!=K_MOUSE1 && key!=K_MOUSE2 && key!=K_MOUSE3)marker_click=0;
        /* MAP-VERSION-2-DEFAULT-68: version 2's footer: the close key's words close, the tabs switch the view or open
         * the Markers menu (the footer box's inner rows) */
        if(key==K_MOUSE1 && map_v2 && mouse_y>=MAPV2_FOOT_BOX_Y+AW_UI_FRAME_EDGE &&
           mouse_y<MAPV2_FOOT_BOX_Y+MAPV2_FOOT_BOX_H-AW_UI_FRAME_EDGE){
            marker_click=drag=0;
            if(mouse_x>=MAPV2_CLOSE_X-2 && mouse_x<MAPV2_CLOSE_X+mapv2_close_w)close_panel();
            else if(mouse_x>=mapv2_tabs[0].x && mouse_x<mapv2_tabs[0].x+mapv2_tabs[0].w)map_set_local(0);
            else if(mouse_x>=mapv2_tabs[1].x && mouse_x<mapv2_tabs[1].x+mapv2_tabs[1].w && (marker || local_room))map_set_local(1);
            else if(mouse_x>=mapv2_tabs[2].x && mouse_x<mapv2_tabs[2].x+mapv2_tabs[2].w)mm_menu_open();
            return 1;
        }
        if(key==K_MOUSE1 && !teleport_mode && !map_v2 && mouse_y>=1 && mouse_y<16){
            marker_click=drag=teleport_selected=0;teleport_message=NULL;
            if(mouse_x>=4 && mouse_x<66 && map_debug_enabled())Cvar_SetValue(aw_map_mode.name,0);
            else if(mouse_x>=250 && mouse_x<316)Cvar_SetValue(aw_map_mode.name,1);
            else if(map_in_game() && mouse_x>=LOCALBTN_WORLD_X && mouse_x<LOCALBTN_WORLD_X+LOCALBTN_W)map_set_local(0);
            else if(map_in_game() && mouse_x>=LOCALBTN_LOCAL_X && mouse_x<LOCALBTN_LOCAL_X+LOCALBTN_W && (marker || local_room))map_set_local(1);
            return 1;
        }
        if(key==K_TAB && !teleport_mode && (map_local || marker || local_room)){map_set_local(!map_local);return 1;}
        /* the room's plan has no pan, zoom or marker: the pointer only names doors */
        if(map_local && local_room && key==K_MOUSE1 && in_view())return 1;
        /* MAP-WORLD-TAB-BLANK-67: a view the player sets (zoom, pan, Home, P) is kept: no first placement over it */
        if(key==K_MWHEELUP || key==K_MWHEELDOWN || key=='+' || key=='=' || key=='-' || key==K_HOME || key=='p' ||
           key==K_LEFTARROW || key==K_RIGHTARROW || key==K_UPARROW || key==K_DOWNARROW ||
           key=='a' || key=='d' || key=='w' || key=='s')map_world_placed=1;
        if(key==K_MWHEELUP || key=='+' || key=='='){zoom=minmax(zoom+1,0,5);map_fit();}
        if(key==K_MWHEELDOWN || key=='-'){zoom=minmax(zoom-1,0,5);map_fit();}
        if(key==K_LEFTARROW || key=='a')map_x-=24*map_step;
        if(key==K_RIGHTARROW || key=='d')map_x+=24*map_step;
        if(key==K_UPARROW || key=='w')map_y-=24*map_step;
        if(key==K_DOWNARROW || key=='s')map_y+=24*map_step;
        if(key==K_HOME)map_home();
        if(key=='p')map_player();
        if(key=='g' && !map_in_game())grid=!grid;
        if(teleport_mode){
            /* Amiga sends right as MOUSE3 and middle as MOUSE2. Keep both
             * secondary buttons usable here without changing global bindings. */
            if((key==K_MOUSE2 || key==K_MOUSE3) && in_view())drag=key;
            if(key==K_ENTER)confirm_teleport();
            if(key==K_MOUSE1){
                if(in_view())select_teleport_point();
                else if(teleport_button_hit())confirm_teleport();
            }
        }else{
            int on_map=in_view() && !(map_local && local_room);
            if(key=='k' || key=='K'){mm_menu_open();return 1;}
            if((key=='h' || key=='H') && !(map_local && local_room))mm_hot_key();
            if(normal_teleport_enabled()){
                if(key==K_MOUSE3 && !drag && !teleport_button_hit())select_teleport_point();
                if(key==K_ENTER)confirm_teleport();
            }
            /* MAP-MULTI-MARKERS-66: the right button sets a named marker (in the debug view with teleport, the middle
             * button; the right one picks the teleport target there) */
            if(on_map && !drag && (key==K_MOUSE2 || (key==K_MOUSE3 && !normal_teleport_enabled())))place_marker();
            if(key==K_MOUSE1){
                int hit;
                marker_click=drag=0;
                if(teleport_button_hit())confirm_teleport();
                else if(clear_button_hit())mm_menu_open();
                else if(on_map && (hit=mm_at_pointer())>=0)mm_edit_open(hit);
                else if(in_view()){
                    drag=K_MOUSE1;marker_click=1;marker_drag_x=marker_drag_y=0;
                }else if(!map_v2 && mouse_y>=184)close_panel();
            }
        }
    }else if(book->index_mode==2 && !book->letter){
        /* JOURNAL-TOPIC-LETTER-INDEX-68: the A to Z index on the right page; Cancel (Tab, T) returns to the dated
         * journal, Quests (Q) to the quests; a link on the left page opens its topic as in the dated journal */
        int m,box=key==K_MOUSE1?index_at(0):-1;
        if(key==K_MOUSE1 && (m=link_at_pointer())>=0 && link_row_of(m)>=0){book->link_pressed=m;return 1;}
        if(key==K_TAB || key=='t' || key=='T' || box==INDEX_CANCEL){show_dated();return 1;}
        if(key=='q' || key=='Q' || box==INDEX_QUESTS){book->index_mode=1;book->selection=book->index_top=0;return 1;}
        if(journal_buttons_layout()==5){   /* v5: the pointer picks a letter, and the mockup's keys (v5_keys) */
            if(v5_keys(key))return 1;
            if(box>=0 && box<26)topic_letter_rows('a'+box);
            return 1;
        }
        if(key==K_UPARROW || key==K_MWHEELUP)book->letter_sel--;
        if(key==K_DOWNARROW || key==K_MWHEELDOWN)book->letter_sel++;
        if(key==K_LEFTARROW && book->letter_sel>=13)book->letter_sel-=13;
        if(key==K_RIGHTARROW && book->letter_sel<13)book->letter_sel+=13;
        if(key==K_HOME)book->letter_sel=0;
        if(key==K_END)book->letter_sel=25;
        if(box>=0 && box<26){book->letter_sel=box;key=K_ENTER;}
        book->letter_sel=minmax(book->letter_sel,0,25);
        if(key==K_ENTER)topic_letter_rows('a'+book->letter_sel);
        return 1;
    }else if(book->index_mode==2){
        /* the chosen letter's topics on the right page: Cancel (Tab) or Topics returns to the index, T to the dated
         * journal, Quests (Q) to the quests */
        int m,box=key==K_MOUSE1?index_at(INDEX_TOPICS):-1;
        if(key==K_MOUSE1 && (m=link_at_pointer())>=0 && link_row_of(m)>=0){book->link_pressed=m;return 1;}
        if(key==K_TAB || box==INDEX_CANCEL || box==INDEX_TOPICS){book->letter=0;return 1;}
        if(key=='t' || key=='T'){show_dated();return 1;}
        if(key=='q' || key=='Q' || box==INDEX_QUESTS){book->index_mode=1;book->selection=book->index_top=0;return 1;}
        if(journal_buttons_layout()==5){   /* v5: the mockup's keys (v5_keys); the wheel moves the rows; the pointer opens one */
            int most=book->letter_rows>V5_LIST_ROWS?book->letter_rows-V5_LIST_ROWS:0;
            if(v5_keys(key))return 1;
            if(key==K_MWHEELUP)book->topic_top--;
            if(key==K_MWHEELDOWN)book->topic_top++;
            if(key==K_PGUP)book->topic_top-=V5_LIST_ROWS;
            if(key==K_PGDN)book->topic_top+=V5_LIST_ROWS;
            book->topic_top=minmax(book->topic_top,0,most);
            if(key==K_MOUSE1 && (m=index_list_at())>=0){book->index_mode=0;load_topic(book->letter_row[m]);}
            return 1;
        }
        if(key==K_UPARROW || key==K_MWHEELUP)book->topic_sel--;
        if(key==K_DOWNARROW || key==K_MWHEELDOWN)book->topic_sel++;
        if(key==K_PGUP)book->topic_sel-=INDEX_LIST_ROWS;
        if(key==K_PGDN)book->topic_sel+=INDEX_LIST_ROWS;
        if(key==K_MOUSE1 && (m=index_list_at())>=0){book->topic_sel=m;key=K_ENTER;}
        book->topic_sel=minmax(book->topic_sel,0,book->letter_rows?book->letter_rows-1:0);
        if(book->topic_sel<book->topic_top)book->topic_top=book->topic_sel;
        if(book->topic_sel>=book->topic_top+INDEX_LIST_ROWS)book->topic_top=book->topic_sel-INDEX_LIST_ROWS+1;
        if(key==K_ENTER && book->letter_rows){book->index_mode=0;load_topic(book->letter_row[book->topic_sel]);}
        return 1;
    }else if(book->index_mode){
        n=book->nshown;
        AW_UIBookBegin();index_layout();AW_UIBookEnd();
        /* the view by subject: Back (Tab, Q) returns to the dated journal, T the topics */
        if(key==K_TAB || key=='q' || key=='Q' || (key==K_MOUSE1 && journal_button_at(JB_BACK))){show_dated();return 1;}
        if(key=='t' || key=='T'){topics_open();return 1;}
        /* "Show all" / "Show active" (OpenMW's journal window: the finished quests listed too, or not) */
        if(key=='a' || key=='A' || (key==K_MOUSE1 && journal_button_at(JB_SHOW))){
            book->all=!book->all;book_shown();AW_UIBookBegin();index_layout();AW_UIBookEnd();return 1;
        }
        if(key==K_UPARROW || key==K_MWHEELUP)book->selection--;
        if(key==K_DOWNARROW || key==K_MWHEELDOWN)book->selection++;
        if(key==K_PGUP)book->selection-=(book->index_end-book->index_top);
        if(key==K_PGDN)book->selection+=(book->index_end-book->index_top);
        if(key==K_HOME)book->selection=0;
        if(key==K_END)book->selection=n-1;
        if(key==K_MOUSE1 && mouse_x>=304 && mouse_y>=40 && mouse_y<166){
            drag=1;AW_WorldUIMouse(0,0);return 1;
        }
        if(key==K_MOUSE1 && mouse_y>=40 && mouse_y<166){
            if(!((mouse_x>=JOURNAL_LEFT_X && mouse_x<JOURNAL_LEFT_X+BOOK_WIDTH) ||
                 (mouse_x>=JOURNAL_RIGHT_X && mouse_x<JOURNAL_RIGHT_X+BOOK_WIDTH)))return 1;
            for(n=book->index_top;n<book->index_end;n++)
                if(mouse_x>=book->index_x[n] && mouse_x<book->index_x[n]+BOOK_WIDTH &&
                   mouse_y>=book->index_y[n] && mouse_y<book->index_y[n]+book->index_rows[n]*14)break;
            if(n==book->index_end)return 1;
            book->selection=n;n=book->nshown;key=K_ENTER;
        }
        book->selection=minmax(book->selection,0,n?n-1:0);
        if(book->selection<book->index_top)book->index_top=book->selection;
        AW_UIBookBegin();index_layout();
        while(book->selection>=book->index_end && book->index_top<book->selection){book->index_top++;index_layout();}
        AW_UIBookEnd();
        if(key==K_ENTER && n){book->filter=book->shown[book->selection];book->index_mode=0;load_entry(next_entry(book->qb.entries,-1));}
        if(key==K_MOUSE1 && journal_button_at(JB_ALL)){book->index_mode=0;book->filter=-1;load_entry(book->qb.entries-1);}
    }else if(book->entry==BOOK_DATED){
        int m;
        /* a link pressed: drawn pressed, opened when the button is let go over it */
        if(key==K_MOUSE1 && (m=link_at_pointer())>=0 && link_row_of(m)>=0){book->link_pressed=m;return 1;}
        /* the original journal: Prev / Topics / Quests (the view by subject) / Close / Next */
        if(key==K_MOUSE1){
            if(journal_button_at(JB_PREV))key=K_LEFTARROW;
            else if(journal_button_at(JB_TOPICS))key='t';
            else if(journal_button_at(JB_QUESTS))key='q';
            else if(journal_button_at(JB_CLOSE)){close_panel();return 1;}
            else if(journal_button_at(JB_NEXT))key=K_RIGHTARROW;
        }
        if(key=='q' || key=='Q' || key==K_TAB){book->index_mode=1;book->selection=book->index_top=0;return 1;}
        if(key=='t' || key=='T'){topics_open();return 1;}
        /* JOURNAL-LOOK-NOT-ORIGINAL-75 step 5: Up and Down turn the pages too, as OpenMW 0.53's journal (journalwindow.cpp
         * notifyKeyPress: ArrowUp the previous pages, ArrowDown the next) */
        if((key==K_LEFTARROW || key==K_PGUP || key==K_MWHEELUP || key==K_UPARROW) && book->spread>=2)book->spread-=2;
        if((key==K_RIGHTARROW || key==K_PGDN || key==K_MWHEELDOWN || key==K_SPACE || key==K_DOWNARROW) &&
           book->spread+2<book->jv.pages)book->spread+=2;
        if(key==K_HOME)book->spread=0;
        if(key==K_END)book->spread=AW_JournalViewNewest(&book->jv);
        book->dated_left=book->spread;   /* the index's left page; the dated journal comes back to it */
    }else{
        if(key==K_TAB){
            if(book->entry==-2){   /* a topic page: back to the topics of its letter, the topic selected */
                int k=book->topic_open,j;
                book->index_mode=2;
                if(k>=0 && k<book->topics){
                    topic_letter_rows(topic_letter(book->topic_name[k]));
                    for(j=0;j<book->letter_rows;j++)if(book->letter_row[j]==k){book->topic_sel=j;break;}
                    if(book->topic_sel>=INDEX_LIST_ROWS)book->topic_top=book->topic_sel-INDEX_LIST_ROWS+1;
                    if(journal_buttons_layout()==5){   /* v5: its four rows, the topic in view and highlighted */
                        book->topic_top=book->topic_sel>=V5_LIST_ROWS?book->topic_sel-V5_LIST_ROWS+1:0;
                        v5_set_focus(V5_ROW_FOCUS+book->topic_sel);
                    }
                }
                return 1;
            }
            book->index_mode=1;book->selection=book->index_top=0;return 1;
        }
        if(key==K_BACKSPACE || key=='q' || key=='Q'){show_dated();return 1;}
        if(key==K_MOUSE1){   /* a link on a topic page or a quest's entry: pressed now, opened when let go over it */
            int m=link_at_pointer();
            if(m>=0 && link_row_of(m)>=0){book->link_pressed=m;return 1;}
        }
        if(key==K_MOUSE1){
            if(mouse_y>=26 && mouse_y<26+book->title_rows*14 && mouse_x>=JOURNAL_LEFT_X &&
               mouse_x<JOURNAL_LEFT_X+BOOK_WIDTH && book->entry>=0 &&
               book->qb.entry[book->entry].group>=0){
                book->filter=book->qb.entry[book->entry].group;load_entry(next_entry(book->qb.entries,-1));return 1;
            }
            if(journal_button_at(JB_ENTRY_PREV))key=K_LEFTARROW;
            else if(journal_button_at(JB_ENTRY_NEXT))key=K_RIGHTARROW;
            else if(journal_button_at(JB_ENTRY_QUESTS)){book->index_mode=1;return 1;}
        }
        if(key==K_LEFTARROW || key==K_PGUP || key==K_MWHEELUP || key==K_UPARROW)flip(-1);   /* Up/Down: step 5 */
        if(key==K_RIGHTARROW || key==K_PGDN || key==K_MWHEELDOWN || key==K_SPACE || key==K_DOWNARROW)flip(1);
        /* Home / End: a topic page's first or last pages (they loaded a quest entry over it before); a quest's first or
         * last entry */
        if(key==K_HOME){if(book->entry==-2)book->spread=0;else load_entry(next_entry(-1,1));}
        if(key==K_END){if(book->entry==-2)book->spread=((book->count-1)/2)*2;else load_entry(next_entry(book->qb.entries,-1));}
    }
    return 1;
}
static void map_line(int x0,int y0,int x1,int y1,int color){
    int dx=abs(x1-x0),sx=x0<x1?1:-1,dy=-abs(y1-y0),sy=y0<y1?1:-1,error=dx+dy,e2;
    for(;;){AW_UIFill(x0,y0,1,1,color);if(x0==x1 && y0==y1)break;e2=2*error;if(e2>=dy){error+=dy;x0+=sx;}if(e2<=dx){error+=dx;y0+=sy;}}
}
static void map_mode_button(int x,int width,const char *label,int active,int enabled){
    int fill=active?AW_UIColor(248,225,136):(enabled?AW_UIColor(35,43,47):AW_UIColor(24,28,30));
    AW_UIFill(x,1,width,14,fill);
    /* Keep light console glyphs on a dark interior; highlight with a border. */
    if(active)AW_UIFill(x+1,2,width-2,12,AW_UIColor(35,43,47));
    text(x+3,4,label,x+width-2);
}
static void teleport_button_draw(int gold){
    int y=teleport_button_y();
    AW_UIFill(TELEPORT_X,y,TELEPORT_W,TELEPORT_H,gold);
    AW_UIFill(TELEPORT_X+1,y+1,TELEPORT_W-2,TELEPORT_H-2,AW_UIColor(29,23,17));
    text(TELEPORT_X+(TELEPORT_W-8*AW_ConsoleCharWidth())/2,y+4,"TELEPORT",TELEPORT_X+TELEPORT_W-1);
}
/* v2 lava layer: each pool's outline (at most 16 points, inside the pool) is filled
 * where a pixel centre lies inside it; a pool too small to cover a pixel centre marks
 * the one pixel holding its centre. Rejected by its bounds first; drawn only while the
 * map is open, straight into the frame like the terrain pixels. */
/* MAP-VERSION-2-DEFAULT-68: version 2 marks no lava (the original's map has no lava colour); version 1 as before */
static int lava_visible(void){return !map_v2 && lava_count>0 && aw_map_lava.value!=0 && aw_map_format.value>=2;}
static void lava_draw(float left,float top){
    int i,j,n,k,r,r0,r1,c,c0,c1,painted,mx,my,x1v=view_x+view_w,y1v=view_y+view_h;const byte *q,*pt=lava_points;byte *dst;
    float kx=map_w/((float)(map_bounds[2]-map_bounds[0])*map_step),ky=map_h/((float)(map_bounds[3]-map_bounds[1])*map_step);
    float ox=view_x-left/map_step-map_bounds[0]*kx,oy=view_y-top/map_step+map_bounds[3]*ky;
    float sx[LAVA_POINTS],sy[LAVA_POINTS],x0,x1,y0,y1,yc,xl,xr,xi,ax,ay,bx,by,cx,cy;
    lava_painted=0;
    for(i=0;i<lava_count;i++,pt+=n*8){
        q=lava_pools+i*24;n=q[4]|(q[5]<<8);
        x0=(int32_t)u32(q+8)*kx+ox;x1=(int32_t)u32(q+16)*kx+ox;
        y0=oy-(int32_t)u32(q+20)*ky;y1=oy-(int32_t)u32(q+12)*ky;
        if(x1<view_x || x0>=x1v || y1<view_y || y0>=y1v)continue;
        cx=cy=0;
        for(j=0;j<n;j++){sx[j]=(int32_t)u32(pt+j*8)*kx+ox;sy[j]=oy-(int32_t)u32(pt+j*8+4)*ky;cx+=sx[j];cy+=sy[j];}
        painted=0;
        if(n>=3){
            r0=(int)ceil(y0-.5f);r1=(int)floor(y1-.5f);if(r0<view_y)r0=view_y;if(r1>y1v-1)r1=y1v-1;
            for(r=r0;r<=r1;r++){
                yc=r+.5f;xl=1e9f;xr=-1e9f;
                for(j=0,k=n-1;j<n;k=j++){
                    ax=sx[k];ay=sy[k];bx=sx[j];by=sy[j];
                    if((ay<=yc && yc<by) || (by<=yc && yc<ay)){
                        xi=ax+(yc-ay)*(bx-ax)/(by-ay);if(xi<xl)xl=xi;if(xi>xr)xr=xi;
                    }
                }
                if(xl>xr)continue;
                c0=(int)ceil(xl-.5f);c1=(int)floor(xr-.5f);if(c0<view_x)c0=view_x;if(c1>x1v-1)c1=x1v-1;
                if(c0>c1)continue;
                dst=vid.buffer+r*vid.rowbytes;for(c=c0;c<=c1;c++)dst[c]=(byte)lava_colour;
                painted+=c1-c0+1;
            }
        }
        if(!painted){
            mx=(int)floor(cx/n);my=(int)floor(cy/n);
            if(mx>=view_x && mx<x1v && my>=view_y && my<y1v){vid.buffer[my*vid.rowbytes+mx]=(byte)lava_colour;painted=1;}
        }
        lava_painted+=painted;
    }
}
/* UI-MAP-PLAYER-ARROW-51 (the maintainer, 25 October 2026: the map's player marker as the original's arrow that
 * turns with the player, "USE THE ARROW BITMAP AS A SOURCE FROM THE ORIGINAL MORROWIND FILES"): the arrow of
 * textures/compass.dds (aw_ui.c AW_UIMapArrow, 16x16, 255 clear) centred at CX,CY, pointing along YAW (Quake degrees:
 * 0 east, 90 north = up on the map), turned by the nearest source pixel (no new colours), clipped to the map view
 * (x 4..315, y 19..172). 0 when the image has no arrow: the old marker is drawn. */
static int map_arrow(int cx,int cy,float yaw){
    const byte *a=AW_UIMapArrow();int x,y,sx,sy;float c,s,u,v,turn;byte p;
    if(!a)return 0;
    turn=(90.0f-yaw)*(3.14159265f/180.0f);   /* clockwise from up */
    c=Q_CosRad(turn);s=Q_SinRad(turn);
    for(y=-12;y<=12;y++){
        if(cy+y<view_y || cy+y>=view_y+view_h)continue;
        for(x=-12;x<=12;x++){
            if(cx+x<view_x || cx+x>=view_x+view_w)continue;
            /* the screen pixel turned back onto the arrow (y down: a clockwise turn) */
            u=x*c+y*s;v=y*c-x*s;
            sx=(int)floor(u+8.0f);sy=(int)floor(v+8.0f);
            if(sx<0 || sy<0 || sx>=16 || sy>=16 || (p=a[sy*64+sx])==255)continue;
            vid.buffer[(cy+y)*vid.rowbytes+cx+x]=p;
        }
    }
    return 1;
}
/* a door marker (3 x 3, OpenMW draws a door icon) at MX, MY; the nearest within 4 pixels of the pointer is named */
static void door_marker(int mx,int my,const char *name,int *best){
    int d;
    if(mx<view_x+1 || mx>=view_x+view_w-1 || my<view_y+1 || my>=view_y+view_h-1)return;
    AW_UIFill(mx-1,my-1,3,3,AW_UIColor(214,96,64));
    d=(mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y);
    if(d<*best){*best=d;map_hover_name=name;}
}
/* NIGHT-EYE-DETECT-NO-EFFECT-71: the player's Detect Animal, Detect Key and Detect Enchantment marks on the local maps,
 * room and outdoors, in engine units with each one's kind (aw_detect.c AW_DetectMarks; aw_mwhost.c sets it, NULL in the
 * fixtures: none), made again every 0.25 s while a map is drawn (OpenMW 0.53 mwgui/mapwindow.cpp 592-598) and drawn
 * above the fog (addDetectionMarkers 575). 128 marks: 1,664 bytes (a magic shop's enchanted goods are many) */
int (*aw_worldui_detected)(float (*out)[3],unsigned char *kind,int max);
#define DETECT_MARKS 128
static float detect_at[DETECT_MARKS][3];static unsigned char detect_kind[DETECT_MARKS];static int detect_count;
static double detect_made=-1;
static void detect_refresh(void){
    double now=Sys_FloatTime();
    if(detect_made>=0 && now>=detect_made && now-detect_made<.25)return;
    detect_made=now;
    detect_count=aw_worldui_detected?aw_worldui_detected(detect_at,detect_kind,DETECT_MARKS):0;
    if(detect_count<0)detect_count=0;
    if(detect_count>DETECT_MARKS)detect_count=DETECT_MARKS;
}
/* a mark at MX, MY of KIND (aw_detect.h AW_DETECT_*; OpenMW draws the game's 8 x 8 detect_animal_icon.dds,
 * detect_key_icon.dds and detect_enchantment_icon.dds there): a 3 x 3 square with a dark edge, red for a creature,
 * yellow for a key, blue for an enchantment */
static void detect_mark(int mx,int my,int kind){
    if(mx<view_x+2 || mx>=view_x+view_w-2 || my<view_y+2 || my>=view_y+view_h-2)return;
    AW_UIFill(mx-2,my-2,5,5,AW_UIColor(40,12,10));
    AW_UIFill(mx-1,my-1,3,3,kind==AW_DETECT_KEY?AW_UIColor(240,208,64):kind==AW_DETECT_ENCHANTMENT?AW_UIColor(96,128,255):
                            AW_UIColor(230,64,40));
}
/* INTERIOR-MAP-SPLIT-INTO-GRID-75: the fog's depth in every pixel of the plan from the room's explored squares BITS, as
 * OpenMW filters its fog picture: each pixel lies between the centres of four squares, and their seen or not is mixed by
 * how near it lies to each (0 unexplored .. 256 explored), in LOCAL_FOG_STEPS steps. Made again only when the squares
 * changed; the draw is then one table lookup a pixel. Before, a pixel took its one square's seen or not, so the explored
 * edge was the squares' hard steps and an unexplored room showed the 16 x 16 squares as blocks. */
/* how far inside the room's box a place T squares from its edge lies, 16 inside, fading to 0 half a square outside it */
static int local_fog_inside(float t){
    int k=t<0?(int)(-t*32):t>AW_MAPFOG_ROOM_GRID?(int)((t-AW_MAPFOG_ROOM_GRID)*32):0;
    return k>16?0:16-k;
}
static void local_fog_make(const unsigned char *bits){
    int x,y,gx,gy,fx,fy,v,top,bottom,inside_y,last=AW_MAPFOG_ROOM_GRID-1;
    short cx[VIEW_MAX_W],cf[VIEW_MAX_W],ci[VIEW_MAX_W];
    float w=(local_max[0]-local_min[0])/AW_MAPFOG_ROOM_GRID,h=(local_max[1]-local_min[1])/AW_MAPFOG_ROOM_GRID,t;
#define LOCAL_SEEN(gx,gy) ((bits[((gy)*AW_MAPFOG_ROOM_GRID+(gx))>>3]>>(((gy)*AW_MAPFOG_ROOM_GRID+(gx))&7))&1)
    if(local_turned){
        /* MAP-LOCAL-NORTH: in a turned room a pixel's place in the room's squares changes along the row and down the
         * column alike: each pixel turned back into the room's box (16.16 squares, a step a pixel), then the same mix
         * of its four squares and the same closing in outside the box as below */
        const long gridf=(long)AW_MAPFOG_ROOM_GRID<<16,lastf=(long)last<<16;
        float ex=local_centre[0]-local_vmin[0],ey=local_vmax[1]-local_centre[1],dx,dy,
              hw=(local_max[0]-local_min[0])*.5f,hh=(local_max[1]-local_min[1])*.5f;
        long stx=local_fix(local_cos/(local_scale*w)*65536.0f),sty=local_fix(-local_sin/(local_scale*h)*65536.0f);
        for(y=0;y<LOCAL_H;y++){
            byte *p=local_pixels+y*LOCAL_W,*shown=local_shown?local_shown+y*LOCAL_W:NULL;long tx,ty,ux,uy;
            /* the row's first pixel centre in the turned box, from its centre; turned back (clockwise) into the room's */
            dx=-ex+(.5f-local_ox)/local_scale;dy=ey-(y+.5f-local_oy)/local_scale;
            tx=local_fix((hw+local_cos*dx+local_sin*dy)/w*65536.0f);ty=local_fix((hh-local_sin*dx+local_cos*dy)/h*65536.0f);
            for(x=0;x<LOCAL_W;x++,tx+=stx,ty+=sty){
                int kx=tx<0?(int)((-tx)>>11):tx>gridf?(int)((tx-gridf)>>11):0,
                    ky=ty<0?(int)((-ty)>>11):ty>gridf?(int)((ty-gridf)>>11):0;
                v=0;
                if(kx<16 && ky<16){
                    ux=tx-32768;ux=ux<0?0:ux>lastf?lastf:ux;uy=ty-32768;uy=uy<0?0:uy>lastf?lastf:uy;
                    gx=(int)(ux>>16);if(gx>last-1)gx=last-1;
                    gy=(int)(uy>>16);if(gy>last-1)gy=last-1;
                    fx=(int)((ux-((long)gx<<16)+2048)>>12);fy=(int)((uy-((long)gy<<16)+2048)>>12);
                    top=LOCAL_SEEN(gx,gy)*(16-fx)+LOCAL_SEEN(gx+1,gy)*fx;
                    bottom=LOCAL_SEEN(gx,gy+1)*(16-fx)+LOCAL_SEEN(gx+1,gy+1)*fx;
                    v=((top*(16-fy)+bottom*fy)*(16-kx)*(16-ky))>>8;
                }
                v=((256-v)*LOCAL_FOG_STEPS+128)>>8;
                if(shown)shown[x]=local_fade[(v<<8)+p[x]];
                else p[x]=(byte)((p[x]&LOCAL_WHAT)|(v<<LOCAL_FOG_SHIFT));
            }
        }
        return;
    }
    /* in squares from the first square's centre; between the outer centres and the box's edge the edge square holds,
     * and outside the box the fog closes in over half a square (the margin around the room is unexplored) */
    for(x=0;x<LOCAL_W;x++){
        t=((x+.5f-local_ox)/local_scale)/w;ci[x]=(short)local_fog_inside(t);
        t-=.5f;t=t<0?0:t>last?last:t;
        gx=(int)t;if(gx>last-1)gx=last-1;
        cx[x]=(short)gx;cf[x]=(short)((t-gx)*16+.5f);
    }
    for(y=0;y<LOCAL_H;y++){
        byte *p=local_pixels+y*LOCAL_W,*shown=local_shown?local_shown+y*LOCAL_W:NULL;
        t=(local_max[1]-local_min[1]-(y+.5f-local_oy)/local_scale)/h;inside_y=local_fog_inside(t);
        t-=.5f;t=t<0?0:t>last?last:t;
        gy=(int)t;if(gy>last-1)gy=last-1;
        fy=(int)((t-gy)*16+.5f);
        for(x=0;x<LOCAL_W;x++){
            gx=cx[x];fx=cf[x];
            top=LOCAL_SEEN(gx,gy)*(16-fx)+LOCAL_SEEN(gx+1,gy)*fx;
            bottom=LOCAL_SEEN(gx,gy+1)*(16-fx)+LOCAL_SEEN(gx+1,gy+1)*fx;
            v=((top*(16-fy)+bottom*fy)*ci[x]*inside_y)>>8;   /* 0 unexplored .. 256 explored */
            v=((256-v)*LOCAL_FOG_STEPS+128)>>8;
            if(shown)shown[x]=local_fade[(v<<8)+p[x]];   /* MAP-LOCAL-PICTURE: the picture keeps its colours */
            else p[x]=(byte)((p[x]&LOCAL_WHAT)|(v<<LOCAL_FOG_SHIFT));
        }
    }
#undef LOCAL_SEEN
}
/* the room's plan under its fog, its doors and the player (stage 3, inside) */
static void local_draw(int in_game,int *best){
    int x,y,i,mx,my;byte *dst;unsigned char want[sizeof local_fog_bits];
    float point[3];const char *name;
    /* MAP-EXPLORED-ROOMS-CAP-66: the room's bits looked up once a frame (was 256 searches by name) */
    const unsigned char *bits=in_game?AW_MapFogRoomBits(local_name):NULL;
    if(!in_game)memset(want,255,sizeof want);                 /* the debug view: the whole plan */
    else if(bits)memcpy(want,bits,sizeof want);
    else memset(want,0,sizeof want);
    if(!local_fog_made || memcmp(want,local_fog_bits,sizeof want)){
        memcpy(local_fog_bits,want,sizeof want);local_fog_make(want);local_fog_made=1;}
    for(y=0;y<LOCAL_H;y++){
        const byte *row=local_pixels+y*LOCAL_W;
        dst=vid.buffer+(y+view_y)*vid.rowbytes+view_x;
        if(local_shown)memcpy(dst,local_shown+y*LOCAL_W,LOCAL_W);   /* MAP-LOCAL-PICTURE: already under its fog */
        else for(x=0;x<LOCAL_W;x++)dst[x]=local_lut[row[x]];
    }
    for(i=0;(x=AW_SceneMapDoor(i,point,&name))>=0;i++){
        if(!x || (in_game && !AW_MapFogRoomSeen(local_name,point[0],point[1],local_min,local_max)))continue;
        local_to_screen(point[0],point[1],&mx,&my);door_marker(mx,my,name,best);
    }
    if(in_game){   /* what the player's Detect effects found, fog or not */
        detect_refresh();
        for(i=0;i<detect_count;i++){
            local_to_screen(detect_at[i][0],detect_at[i][1],&mx,&my);detect_mark(mx,my,detect_kind[i]);}
    }
    if(svs.clients && svs.clients[0].edict){
        edict_t *e=svs.clients[0].edict;
        local_to_screen(e->v.origin[0],e->v.origin[1],&mx,&my);
        /* MAP-LOCAL-NORTH: the arrow turned with the room's picture (OpenMW localmap.cpp 495-496) */
        if(mx>=view_x+5 && mx<view_x+view_w-5 && my>=view_y+5 && my<view_y+view_h-5 &&
           !map_arrow(mx,my,cl.viewangles[YAW]+local_north)){
            AW_UIFill(mx-4,my,9,1,AW_UIColor(255,255,255));AW_UIFill(mx,my-4,1,9,AW_UIColor(255,255,255));
        }
    }
}
/* MAP-VERSION-2-DEFAULT-68: version 2 in the shared menu layout, the same calls at the same places as the attributes,
 * inventory and magic views (aw_statswin.c window_frame, inventory_draw above): black, the window's box (its title bar
 * comes with the chrome), then the map's box and the footer's box inside it */
static void mapv2_frame(void){
    AW_UIFill(0,0,320,200,AW_UIColor(0,0,0));AW_UIBox(2,2,316,196);
    AW_UIBox(4,MAPV2_MAP_BOX_Y,312,MAPV2_MAP_BOX_H);AW_UIBox(4,MAPV2_FOOT_BOX_Y,312,MAPV2_FOOT_BOX_H);
}
/* a line of console glyphs in WIDTH pixels, ending in "..." when cut (as aw_statswin.c small) */
static void mapv2_small(int x,int y,int width,const char *value,int color){
    char clipped[96];int n=(int)strlen(value),limit=width/4;
    if(limit<1)return;
    if(limit>(int)sizeof(clipped)-1)limit=sizeof(clipped)-1;
    if(n>limit)n=limit;
    memcpy(clipped,value,n);clipped[n]=0;
    if(value[n] && n>=3)memcpy(clipped+n-3,"...",3);
    if(n>0)AW_SmallStringColor(x,y,n*4,clipped,color);
}
/* the title (the place's name in the title bar's plaque: the game's font, as the inventory's title, when it fits, else
 * the console glyphs in the same plaque, aw_layout.c AW_LayoutTitle) and the footer (the close key, a hint or the
 * markers' message, the World / Local / Markers tabs; the one lit is filled as the inventory's chosen category) */
static void mapv2_chrome(void){
    int gold=AW_UIColor(223,199,144),muted=AW_UIColor(150,135,104),tab=AW_UIColor(48,39,22),i,on,lit;
    if(map_name_fit.font==AW_TITLE_GAME_FONT){AW_UISmallBegin();window_title(6,6,308,map_name,gold);AW_UISmallEnd();}
    else{
        char cut[80];int n=map_name_fit.chars,left=6,plaque=map_name_fit.plaque;
        if(n>(int)sizeof(cut)-1)n=sizeof(cut)-1;
        memcpy(cut,map_name,(size_t)n);cut[n]=0;
        if(map_name_fit.font==AW_TITLE_CONSOLE_CUT && n>=3)memcpy(cut+n-3,"...",3);
        if(!aw_title_plaque || !aw_title_plaque(6,6,308,&left,&plaque)){left=6;plaque=308;}
        if(n>0)AW_SmallStringColor(left+(plaque-(n*4-1))/2,9,n*4,cut,gold);
    }
    {   char close[40];const char *key=AW_TextBoundKeyForCommand("aw_worldmap");int hint_x;
        if(key && *key && strlen(key)<16)snprintf(close,sizeof(close),"%s/Esc close",key);else strcpy(close,"Esc close");
        mapv2_close_w=(int)strlen(close)*4;
        mapv2_small(MAPV2_CLOSE_X,MAPV2_FOOT_Y,mapv2_close_w,close,gold);
        hint_x=MAPV2_CLOSE_X+mapv2_close_w+8;
        mapv2_small(hint_x,MAPV2_FOOT_Y,MAPV2_HINT_END-hint_x,marker_message?marker_message:
                    map_local && local_room?"Tab view":"Tab view  R-click mark  H hot",muted);
    }
    /* the view's own keys (AW_WorldUIKey): zoom 0..5 by +/- or the wheel, pan by a drag, the arrows or WASD, Home fits the
     * island, P centres the player; a room's plan has none of them */
    if(!(map_local && local_room))
        mapv2_small(MAPV2_CLOSE_X,MAPV2_FOOT_Y2,300,"+/- wheel zoom  drag/arrows/WASD pan  Home fit  P player",muted);
    for(i=0;i<3;i++){
        on=i==0?!map_local:i==1?map_local:mm_menu;
        lit=i==1?(marker || local_room):1;
        if(on)AW_UIFill(mapv2_tabs[i].x,MAPV2_FOOT_Y-2,mapv2_tabs[i].w,9,tab);
        mapv2_small(mapv2_tabs[i].x+2,MAPV2_FOOT_Y,mapv2_tabs[i].w-4,mapv2_tabs[i].label,lit?gold:muted);
    }
}
static void map_draw(void){
    int x,y,sx,sy,cols[VIEW_MAX_W],fog_cols[VIEW_MAX_W],ocean=map_ocean,gold=AW_UIColor(248,225,136),i,mx,my,in_game=map_in_game();
    int fog=AW_UIColor(20,18,14),best=17,edge=AW_UIColor(202,165,96),inner=AW_UIColor(15,20,23),d;
    float left=map_x-(view_w/2)*map_step,top=map_y-(view_h/2)*map_step,px,py,angle,dx,dy;byte *dst;char line[96];
    const char *region;float source[3];int width,limit,vx1=view_x+view_w,vy1=view_y+view_h;
    update_player();map_hover_name=NULL;
    if(map_v2)mapv2_frame();   /* MAP-VERSION-2-DEFAULT-68: the menus' frame, the map's and the footer's boxes */
    else AW_UIFill(0,0,320,200,AW_UIColor(15,20,23));
    if(map_local && local_pixels){
        local_draw(in_game,&best);snprintf(line,sizeof(line),"Local map: %s",local_name);goto chrome;
    }
    for(x=0;x<view_w;x++)cols[x]=(int)floor(left+x*map_step);
    if(in_game){   /* MAP-ORIGINAL-POI-66 stage 2: the fog square of each column, once per frame */
        const float square=AW_MAPFOG_CELL/AW_MAPFOG_GRID;
        for(x=0;x<view_w;x++)fog_cols[x]=(int)floor((map_bounds[0]+(cols[x]+.5f)*(map_bounds[2]-map_bounds[0])/map_w)/square)-fog_gx0;
    }
    for(y=0;y<view_h;y++){
        sy=(int)floor(top+y*map_step);dst=vid.buffer+(y+view_y)*vid.rowbytes+view_x;
        for(x=0;x<view_w;x++){sx=cols[x];dst[x]=(sx>=0 && sx<map_w && sy>=0 && sy<map_h)?map_pixels[sy*map_w+sx]:ocean;}
    }
    if(lava_visible())lava_draw(left,top);
    if(in_game)for(y=0;y<view_h;y++){   /* the unexplored land, sea and lava in the fog colour */
        int gy;
        sy=(int)floor(top+y*map_step);dst=vid.buffer+(y+view_y)*vid.rowbytes+view_x;
        gy=(int)floor((map_bounds[3]-(sy+.5f)*(map_bounds[3]-map_bounds[1])/map_h)/(AW_MAPFOG_CELL/AW_MAPFOG_GRID))-fog_gy0;
        for(x=0;x<view_w;x++)if(!fog_open(fog_cols[x],gy))dst[x]=(byte)fog;
    }
    if(grid && !in_game){
        for(i=map_bounds[0]/8192;i<=map_bounds[2]/8192;i++){
            px=(i*8192.0f-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);mx=4+(int)((px-left)/map_step);
            if(mx>=4 && mx<316)for(y=19;y<173;y+=4)AW_UIFill(mx,y,1,1,gold);
        }
        for(i=map_bounds[1]/8192;i<=map_bounds[3]/8192;i++){
            py=(map_bounds[3]-i*8192.0f)*map_h/(map_bounds[3]-map_bounds[1]);my=19+(int)((py-top)/map_step);
            if(my>=19 && my<173)for(x=4;x<316;x+=4)AW_UIFill(x,my,1,1,gold);
        }
    }
    if(lava_visible()){
        /* Legend in the map's lower left corner, in both views. */
        width=AW_ConsoleCharWidth();
        AW_UIFill(5,161,15+4*width,11,AW_UIColor(15,20,23));AW_UIFill(7,163,7,7,lava_colour);text(16,163,"LAVA",17+4*width);
    }
    /* Settlement landmarks are shared by both views; only diagnostics differ. */
    for(i=0;i<area_count;i++){
        int known=0,k;
        px=(areas[i].x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);py=(map_bounds[3]-areas[i].y)*map_h/(map_bounds[3]-map_bounds[1]);
        mx=view_x+(int)((px-left)/map_step);my=view_y+(int)((py-top)/map_step);
        /* MAP-PLACES-SHOWN-UNVISITED-67: a settlement a script's ShowMap revealed shows like any other place (the
         * opening's Sellus Gravius reveals Balmora with Pelagiad and Moonmoth Legion Fort; it stayed hidden before) */
        for(k=0;k<map_place_count;k++)if(!strcmp(map_places[k].name,areas[i].title)){known=map_places[k].known;break;}
        if(!in_game){if(mx>=6 && mx<313 && my>=22 && my<161){AW_UIFill(mx-1,my-1,3,3,gold);text(mx+4,my,areas[i].title,314);}}
        else if(mx>=view_x+2 && mx<vx1-2 && my>=view_y+2 && my<vy1-2 && (known || fog_open_at(areas[i].x,areas[i].y))){
            /* in play a settlement is a place square like the others, named only on mouse-over */
            AW_UIFill(mx-2,my-2,5,5,edge);AW_UIFill(mx-1,my-1,3,3,inner);
            d=(mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y);
            if(d<best){best=d;map_hover_name=areas[i].title;}
        }
    }
    /* MAP-ORIGINAL-POI-66: the known places as small squares (all of them in the debug view); the one nearest the
     * pointer (within 4 pixels) is named in a box after the player's marker is drawn */
    {   int k;
        for(i=0;i<map_place_count;i++){
            if(in_game && !map_places[i].known && !fog_open_at(map_places[i].x,map_places[i].y))continue;
            for(k=0;k<area_count && strcmp(areas[k].title,map_places[i].name);k++){}
            if(k<area_count)continue;                      /* a settlement already drawn above */
            px=(map_places[i].x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);
            py=(map_bounds[3]-map_places[i].y)*map_h/(map_bounds[3]-map_bounds[1]);
            mx=view_x+(int)((px-left)/map_step);my=view_y+(int)((py-top)/map_step);
            if(mx<view_x+2 || mx>=vx1-2 || my<view_y+2 || my>=vy1-2)continue;
            AW_UIFill(mx-2,my-2,5,5,edge);AW_UIFill(mx-1,my-1,3,3,inner);
            d=(mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y);
            if(d<best){best=d;map_hover_name=map_places[i].name;}
        }
    }
    if(map_local){   /* stage 3, outdoors: the doors of the loaded scene, on explored land */
        float point[3],world[3];const char *name;int n;
        for(i=0;(n=AW_SceneMapDoor(i,point,&name))>=0;i++){
            if(!n || !AW_WorldToSource(sv.name,point,world) || (in_game && !fog_open_at(world[0],world[1])))continue;
            px=(world[0]-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);py=(map_bounds[3]-world[1])*map_h/(map_bounds[3]-map_bounds[1]);
            door_marker(view_x+(int)((px-left)/map_step),view_y+(int)((py-top)/map_step),name,&best);
        }
        if(in_game)detect_refresh();   /* what the player's Detect effects found, fog or not */
        for(i=0;in_game && i<detect_count;i++){
            if(!AW_WorldToSource(sv.name,detect_at[i],world))continue;
            px=(world[0]-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);py=(map_bounds[3]-world[1])*map_h/(map_bounds[3]-map_bounds[1]);
            detect_mark(view_x+(int)((px-left)/map_step),view_y+(int)((py-top)/map_step),detect_kind[i]);
        }
    }
    if(marker){
        px=(player_x-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);py=(map_bounds[3]-player_y)*map_h/(map_bounds[3]-map_bounds[1]);
        mx=view_x+(int)((px-left)/map_step);my=view_y+(int)((py-top)/map_step);
        if(mx>=view_x+5 && mx<vx1-5 && my>=view_y+5 && my<vy1-5){
            /* UI-MAP-PLAYER-ARROW-51: the original game's arrow, turned with the view, in both maps */
            if(map_arrow(mx,my,cl.viewangles[YAW])){}
            else if(in_game){edict_t *e=svs.clients[0].edict;angle=e->v.angles[1]*(3.14159265f/180.0f);dx=Q_CosRad(angle);dy=-Q_SinRad(angle);
                map_line(mx,my,mx+(int)(dx*7),my+(int)(dy*7),AW_UIColor(255,255,255));
                map_line(mx+(int)(dx*7),my+(int)(dy*7),mx+(int)(dx*4-dy*2),my+(int)(dy*4+dx*2),AW_UIColor(255,255,255));
                map_line(mx+(int)(dx*7),my+(int)(dy*7),mx+(int)(dx*4+dy*2),my+(int)(dy*4-dx*2),AW_UIColor(255,255,255));
            }else{AW_UIFill(mx-4,my,9,1,AW_UIColor(255,255,255));AW_UIFill(mx,my-4,1,9,AW_UIColor(255,255,255));}
        }
        if(in_game)strcpy(line,"Terrain overview prototype");
        else sprintf(line,"Cell %ld,%ld XYZ %ld %ld %ld",(long)floor(player_x/8192),(long)floor(player_y/8192),
            (long)player_x,(long)player_y,(long)player_z);
    }else strcpy(line,in_game?"No exterior position fix":"Interior: no exterior position fix");
    {   /* MAP-MULTI-MARKERS-66: the player's named markers (cyan diamonds) and the hot marker (an orange diamond with
         * a centre square), above the fog; the hovered one is named */
        int cyan=AW_UIColor(48,240,240),orange=AW_UIColor(255,140,0),ox,oy,k,r;const aw_mapmark_t *m;float hx,hy;
        for(k=-1;k<AW_MapMarksCount();k++){
            if(k<0){if(!AW_MapHotGet(&hx,&hy))continue;source[0]=hx;source[1]=hy;}
            else{m=AW_MapMark(k);source[0]=m->x;source[1]=m->y;}
            if(!map_point_inside(source[0],source[1]))continue;
            source_to_screen(source[0],source[1],&mx,&my);
            r=k<0?5:4;
            /* A clipped diamond remains distinct from the red teleport cross. */
            for(oy=-r;oy<=r;oy++)for(ox=-r;ox<=r;ox++)if(abs(ox)+abs(oy)==r || (!ox && !oy) || (k<0 && abs(ox)<=1 && abs(oy)<=1))
                if(mx+ox>=view_x && mx+ox<vx1 && my+oy>=view_y && my+oy<vy1)AW_UIFill(mx+ox,my+oy,1,1,k<0?orange:cyan);
            d=(mx-mouse_x)*(mx-mouse_x)+(my-mouse_y)*(my-mouse_y);
            if(d<=best){best=d;map_hover_name=k<0?"Hot marker":AW_MapMark(k)->name;}
        }
    }
    if(teleport_selected && (teleport_mode || normal_teleport_enabled())){
        px=(teleport_point[0]-map_bounds[0])*map_w/(map_bounds[2]-map_bounds[0]);
        py=(map_bounds[3]-teleport_point[1])*map_h/(map_bounds[3]-map_bounds[1]);
        mx=view_x+(int)((px-left)/map_step);my=view_y+(int)((py-top)/map_step);
        for(i=-5;i<=5;i++){
            if(mx+i>=view_x && mx+i<vx1 && my>=view_y && my<vy1)AW_UIFill(mx+i,my,1,1,AW_UIColor(255,32,32));
            if(mx>=view_x && mx<vx1 && my+i>=view_y && my+i<vy1)AW_UIFill(mx,my+i,1,1,AW_UIColor(255,32,32));
        }
    }
 chrome:
    if(map_hover_name){   /* the hovered place's name, in a box beside the pointer, kept inside the map view */
        const char *name=map_hover_name;
        int bw=(int)strlen(name)*AW_ConsoleCharWidth()+6,bx=mouse_x+10,by=mouse_y-14;
        if(bw>view_w)bw=view_w;
        if(bx+bw>vx1)bx=mouse_x-10-bw;
        if(bx<view_x)bx=view_x;
        if(by<view_y)by=mouse_y+12;
        if(by+11>vy1)by=vy1-11;
        AW_UIFill(bx,by,bw,11,AW_UIColor(202,165,96));AW_UIFill(bx+1,by+1,bw-2,9,AW_UIColor(15,20,23));
        text(bx+3,by+2,name,bx+bw-2);
    }
    if(map_v2){mapv2_chrome();mm_draw();return;}   /* MAP-VERSION-2-DEFAULT-68: the title and the footer */
    if(teleport_mode){
        text(8,1,"DEBUG TELEPORT",315);
        text(8,10,"CLICK ON TARGET TO TELEPORT",315);
        if(teleport_selected){
            sprintf(line,"XY %ld %ld / %s",(long)teleport_point[0],(long)teleport_point[1],teleport_region);
            text(8,176,teleport_message?teleport_message:line,315);
            teleport_button_draw(gold);
        }else if(teleport_message)text(8,176,teleport_message,315);
        text(8,188,"R-drag/arrows pan +/- zoom Esc close",240);
    }else{
        if(in_game){char keys[48],close[24];text(77,5,"IN-GAME MAP PROTOTYPE",LOCALBTN_WORLD_X-2);
            /* PROMPT-KEYS-BOUND-75: the key bound to the map's command, never a fixed letter */
            Q_snprintf(keys,sizeof(keys),"Pan/zoom  P player  %s",close_words("aw_worldmap",close,sizeof(close)));
            text(8,188,keys,315);}
        else{text(77,5,"DEBUG MAP",315);text(116,5,line,315);}
        map_mode_button(4,62,"DEBUG",!in_game,map_debug_enabled());
        map_mode_button(250,66,"IN-GAME",in_game,1);
        if(in_game){   /* stage 3: the World / Local switch (Tab), as OpenMW's map window has it */
            map_mode_button(LOCALBTN_WORLD_X,LOCALBTN_W,"WORLD",!map_local,1);
            map_mode_button(LOCALBTN_LOCAL_X,LOCALBTN_W,"LOCAL",map_local,marker || local_room);
        }
        if(!in_game){
            width=AW_ConsoleCharWidth();
            {char keys[40],close[24];   /* PROMPT-KEYS-BOUND-75: the map's bound key */
             Q_snprintf(keys,sizeof(keys),"Home fit %s",close_words("aw_worldmap",close,sizeof(close)));
             text(8,188,width<=4?keys:"P/G/Home",88);}
            /* The player's original CELL determines the region, never map pan or
             * the pointer. Interiors have no exterior coordinate fix. */
            source[0]=player_x;source[1]=player_y;source[2]=player_z;
            region=marker?AW_RegionNameAt(source):NULL;
            snprintf(line,sizeof(line),"REGION: %s",region?region:"unavailable");
            limit=(315-96)/width;
            if((int)strlen(line)>limit){line[limit]=0;memcpy(line+limit-3,"...",3);}
            text(315-(int)strlen(line)*width,188,line,315);
        }
        text(8,176,marker_message?marker_message:
            (normal_teleport_enabled() && teleport_message?teleport_message:
             AW_ConsoleCharWidth()<=4?(normal_teleport_enabled()?"Mid-click mark / R-click target / click edit / H hot":"R-click mark / click edit / H hot / drag pan"):
             (normal_teleport_enabled()?"Mid mark / R target / H hot":"R-click mark / H hot")),240);
        AW_UIFill(CLEAR_X,CLEAR_Y,CLEAR_W,CLEAR_H,AW_UIColor(35,43,47));
        text(CLEAR_X+4,CLEAR_Y+1,"K MARKERS",CLEAR_X+CLEAR_W-1);
        if(normal_teleport_enabled() && teleport_selected)teleport_button_draw(gold);
    }
    mm_draw();
}
static byte journal_palette_bytes[768];
/* the journal's screen palette (aw_ui.c AW_UIMenuPalette, view.c V_UpdatePalette): the game's with the journal's inks
 * and (READING-PAPER-BACKGROUNDS-75 D2) the reading paper's bank when the image has it, while the journal is open with
 * the keys in the scene it opened in; NULL otherwise, so the game's palette is back from the first frame of a load, a
 * region crossing, the console or a menu, before AW_WorldUIDraw closes the journal (host_basepal is never written) */
static byte *journal_palette(void){
    byte *p;
    if(modal!=2 || !book || key_dest!=key_menu || !sv.active || strcmp(opened_scene,sv.name))return NULL;
    p=AW_UIPaperPaletteInto(journal_palette_bytes,journal_inks,JOURNAL_INKS);
    return p?p:AW_UIInkPaletteInto(journal_palette_bytes,journal_inks,JOURNAL_INKS);
}
/* The line under the pages, in the console's letters: where the view stands and the keys it takes (AW_WorldUIKey's
 * journal branches), at most 38 letters (the console's 8-pixel letters from x 8 to 314). JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75:
 * a topic page (entry -2) has its own line, its page of its pages; it fell to a quest entry's line before, "-1/71". */
static void journal_hint(char *line,size_t size){
    if(!book->index_mode && book->entry==BOOK_DATED)
        snprintf(line,size,book->jv.pages<100?"Page %ld/%ld  Q quests T topics J close":
                 book->jv.pages<1000?"Page %ld/%ld Q quests T topics J close":"Page %ld/%ld Q T J close",
                 (long)(book->jv.pages?book->spread+1:0),(long)book->jv.pages);
    else if(book->index_mode==2 && journal_buttons_layout()==5)   /* v5's keys (v5_keys) */
        snprintf(line,size,book->letter?"Arrows Enter A-Z  Esc letters  J close":"A-Z Arrows Enter  Q quests  Esc back");
    else if(book->index_mode==2 && !book->letter)snprintf(line,size,"T/Tab journal  Q quests  J close");
    else if(book->index_mode==2)snprintf(line,size,"Tab letters  T journal  J close");
    else if(book->index_mode)snprintf(line,size,"Q/Tab journal  T topics  J close");
    else if(book->entry==-2)
        /* Only this topic's pages. Q restores the saved journal spread. */
        snprintf(line,size,book->count<100?"Topic %ld/%ld Tab list Q journal J close":
                 "Topic %ld/%ld Tab list Q back J close",(long)(book->spread+1),(long)book->count);
    else snprintf(line,size,"%ld/%ld  Tab list Q journal J close",(long)(book->entry+1),(long)book->qb.entries);
}
/* one page of the dated journal at X: the day headings in the header red, the journal's topic names in the entries as
 * links (JOURNAL-LOOK-NOT-ORIGINAL-75; a link split over lines or pages keeps its colour: the page starts with the links
 * before it, aw_questbook.h page_links) */
static void dated_page(int page,int x,int ink,int header){
    const aw_journalview_t *v=&book->jv;int i,y=0,first,last,opens,inside,base=AW_UIBaseline();char line[160];
    if(page<0 || page>=v->pages)return;
    first=v->page[page];last=page+1<v->pages?v->page[page+1]:v->lines;
    opens=v->page_links?(int)v->page_links[page].opens:0;inside=v->page_links?v->page_links[page].inside:0;
    for(i=first;i<last;i++){   /* each line at its baseline (dated_spacing), its top BASE rows above it */
        int n=v->line[i].len<(int)sizeof(line)-1?v->line[i].len:(int)sizeof(line)-1;
        y=AW_JournalViewLineY(&dated_spacing,i>first?&v->line[i-1]:NULL,y,&v->line[i]);
        if(y>dated_spacing.last)break;   /* the blank lines a page's end keeps */
        if(v->line[i].blank || !n)continue;
        memcpy(line,v->text+v->line[i].start,(size_t)n);line[n]=0;
        if(v->line[i].heading)AW_UIText(x,y-base,line,header);
        else linked_line(x,y-base,line,&opens,&inside,ink,book->dated_row,book->dated_links);
    }
}
/* TEXT centred on X as the mockup centres it (its left edge X less half its width, rounded down) with its baseline at
 * BASE; its left edge */
static int text_on_base(const char *text,int x,int base,int colour){
    int left=x-AW_UIWidth(text)/2;
    AW_UIText(left,base-AW_UIBaseline(),text,colour);
    return left;
}
/* TEXT at SIZE (the reading letters, aw_ui.c AW_UIReadingText) centred on X as text_on_base centres it, its baseline at
 * BASE; else the whole text at the body's 12 (text_on_base). Its left edge into *LEFT and its width into *WIDTH. */
static void sized_on_base(int size,const char *text,int x,int base,int colour,int *left,int *width){
    int w=AW_UIReadingMeasure(size,text,NULL,NULL);
    if(w && AW_UIReadingText(size,x-w/2,base,text,colour)){*left=x-w/2;*width=w;return;}
    *left=text_on_base(text,x,base,colour);*width=AW_UIWidth(text);
}
/* capital C with its ink centred on X (the mockup's charAt) and its baseline at BASE: the reading capital at 15, else
 * the body's letter at 12 */
static void capital_on_base(int c,int x,int base,int colour){
    char s[2];int l,w;
    s[0]=(char)c;s[1]=0;
    if(AW_UIReadingMeasure(V5_LETTER_SIZE,s,&l,&w) && AW_UIReadingText(V5_LETTER_SIZE,x-w/2-l,base,s,colour))return;
    text_on_base(s,x,base,colour);
}
static int rgb_ink(unsigned long rgb){return AW_UIColor((int)(rgb>>16)&255,(int)(rgb>>8)&255,(int)rgb&255);}
/* JOURNAL-INDEX-LETTERS-OVERLAP-75: v5's two reds, the hover (and the keys' highlight) and the tab in use (and a letter's
 * page head). The game palette's reds are entries of the reading paper's bank, which AW_UIColor skips while the paper
 * is shown, so both were drawn as the nearest other entry, a brown (96,67,36, 84 and 63 away, on the v0.0.75-dev11
 * palette) next to the other tab's 92,53,30: the hover and the tab in use did not show red. They are fixed entries of
 * the bank (tools/prepare_reading.py PAPER_FIXED, 251 and 250), so AW_UIColor gives them exactly while the paper is
 * shown; without the paper the palette's nearest (150,53,43 and 134,57,29). tests/test_reading_paper.py reads these. */
#define V5_HOVER_RGB 0xaa2012UL
#define V5_TAB_RGB 0x911f15UL
/* v5's rule at row Y (the mockup's rule(235, y)): a line each side from 8 to 54 pixels off the centre, its end pixel at
 * 56, two dots at 4 and 6, a five-row diamond in the middle with a light pixel at its heart */
static void v5_rule(int y,int line,int end,int dot,int gleam){
    int d,r,x=V5_X,w=V5_RULE_HALF;
    for(d=-1;d<=1;d+=2){
        AW_UIFill(d>0?x+8:x-w+2,y,w-9,1,line);AW_UIFill(x+d*w,y,1,1,end);
        AW_UIFill(x+d*6,y,1,1,dot);AW_UIFill(x+d*4,y,1,1,dot);
    }
    for(r=-2;r<=2;r++)AW_UIFill(x-(2-abs(r)),y+r,5-2*abs(r),1,end);
    AW_UIFill(x,y,1,1,gleam);
}
/* v5 (aw_journal_buttons 5): the index's right page as the maintainer's mockup draws it (see "5 (v5" above) */
static void index_v5_draw(void){
    int ink=rgb_ink(0x311b0eUL),faded=rgb_ink(0xa48b62UL),hot=rgb_ink(V5_HOVER_RGB),red=rgb_ink(V5_TAB_RGB),
        brown=rgb_ink(0x5c351eUL),sep=rgb_ink(0x875732UL),rule=rgb_ink(0x926336UL),gleam=rgb_ink(0xead399UL),
        hover,j,k,x,y,left,width,focus=v5_focus();
    hover=book->letter?-1:index_at(0);
    k=index_at(INDEX_TOPICS);if(k>=INDEX_TOPICS)hover=k;
    if(focus>=0)hover=focus<V5_ROW_FOCUS?focus:-1;   /* the keys' highlight (v5_keys), while the pointer stays still */
    /* the tabs at 14: Topics in use (red, underlined as wide as the word), Quests the other one */
    sized_on_base(V5_TAB_SIZE,"Topics",V5_TOPICS_X,V5_TAB_BASE,hover==INDEX_TOPICS?hot:red,&left,&width);
    AW_UIFill(left,V5_TAB_BASE+6,width,1,red);
    sized_on_base(V5_TAB_SIZE,"Quests",V5_QUESTS_X,V5_TAB_BASE,hover==INDEX_QUESTS?hot:brown,&left,&width);
    v5_rule(V5_RULE_TOP,rule,sep,brown,gleam);
    v5_rule(V5_RULE_BOTTOM,rule,sep,brown,gleam);
    if(!book->letter){
        for(k=0;k<26;k++){   /* the capitals, each centred in its cell */
            v5_letter(k,&x,&y);
            capital_on_base('A'+k,x,y+V5_LETTER_BASE,k==hover?hot:letter_topics(k)?ink:faded);
        }
    }else{
        capital_on_base(book->letter>='a' && book->letter<='z'?book->letter-'a'+'A':'?',V5_X,V5_HEAD_BASE,red);
        k=focus<0?index_list_at():focus>=V5_ROW_FOCUS?focus-V5_ROW_FOCUS:-1;
        for(j=0;j<V5_LIST_ROWS && book->topic_top+j<book->letter_rows;j++){
            int i=book->topic_top+j;
            text_on_base(book->topic_name[book->letter_row[i]],V5_X,V5_LIST_Y+j*V5_LIST_ROW+4,i==k?hot:ink);
        }
        if(!book->letter_rows)text_on_base(book->topics?"No topics here.":"No topics yet.",V5_X,V5_LIST_Y+4,ink);
    }
    sized_on_base(V5_CANCEL_SIZE,book->letter?"Back":"Cancel",V5_X,V5_CANCEL_BASE,hover==INDEX_CANCEL?hot:brown,
        &left,&width);
}
static void journal_draw(void){
    int i,j,x,y,entry=book->entry,page,ink,gold=AW_UIColor(103,65,27),header,over;
    char line[160];const char *p;const aw_qb_entry_t *e;
    AW_UIInksShown(journal_inks,JOURNAL_INKS);   /* before any letter: the reading font's tables mix toward them */
    ink=AW_UIColor(0,0,0);header=AW_UIInk(JOURNAL_INK_HEADER);over=AW_UIInk(JOURNAL_INK_OVER);
    /* READING-PAPER-BACKGROUNDS-75 (D2): the original's open book (reading/spread.awi, and in the index its bookmark over
     * the right page, reading/index.awi), else the plain pages */
    if(!AW_UIPaperArt("spread",0,0)){
        AW_UIFill(0,0,320,200,AW_UIColor(29,23,17));
        {int paper=AW_UIColor(JOURNAL_PAGE_R,JOURNAL_PAGE_G,JOURNAL_PAGE_B);   /* both pages one paper (step 4) */
         AW_UIFill(5,5,153,190,paper);AW_UIFill(162,5,153,190,paper);}
        AW_UIFill(158,5,4,190,AW_UIColor(92,70,43));
    }
    if(book->index_mode==2)AW_UIPaperArt("index",INDEX_ART_X,INDEX_ART_Y);
    /* the links: the one under the pointer from the boxes drawn last (this view's only), then this frame's boxes; the
     * dated journal's links are the dated view's and the index's (its left page) */
    book->link_hover=link_at_pointer();
    book->hits=0;book->hit_entry=book->entry;book->hit_spread=book->spread;book->hit_mode=book->index_mode;
    book->hit_dated=book->index_mode==2 || (!book->index_mode && entry==BOOK_DATED);
    AW_UIBookBegin();
    if(!book->index_mode && entry==BOOK_DATED){
        /* the original journal: two facing pages of dated entries */
        const aw_journalview_t *v=&book->jv;
        for(j=0;j<2;j++)dated_page(book->spread+j,j?JOURNAL_RIGHT_X:JOURNAL_LEFT_X,ink,header);
        if(!v->lines)AW_UITextBox(JOURNAL_LEFT_X,26,BOOK_WIDTH,14,"No entries yet.",ink);
        if(book->spread>0)journal_button(JB_PREV,gold);
        journal_button(JB_TOPICS,gold);journal_button(JB_QUESTS,gold);journal_button(JB_CLOSE,gold);
        if(book->spread+2<v->pages)journal_button(JB_NEXT,gold);
    }else if(book->index_mode==2){
        /* JOURNAL-LOOK-NOT-ORIGINAL-75 step 3, the index as the original's (OpenMW 0.53 journalwindow.cpp
         * setOptionsMode: the options over the right page, the left page as it was): the dated journal's left page with
         * its page number under it, its links live; on the right the A to Z index in two columns (JOURNAL-TOPIC-LETTER-
         * INDEX-68), or the chosen letter's topics; Topics and Quests under them, Cancel under those. The letter or
         * topic the keys are on in the header red, the one under the pointer in the over blue, the others black
         * (Morrowind.ini journal_topic 0,0,0, journal_topic_over 58,77,175). */
        int hover,k,bx,by,bw,bh,under;
        dated_page(book->dated_left,JOURNAL_LEFT_X,ink,header);
        if(book->jv.pages){   /* the page number centred under the left page (v5 margins: the mockup's place and ink) */
            sprintf(line,"%ld",(long)book->dated_left+1);
            text_on_base(line,JOURNAL_LEFT_CENTRE,JOURNAL_NUMBER_BASE,rgb_ink(0x5c351eUL));
        }else AW_UITextBox(JOURNAL_LEFT_X,26,BOOK_WIDTH,14,"No entries yet.",ink);
        if(journal_buttons_layout()==5)index_v5_draw();
        else if(!book->letter){
            hover=index_at(0);
            for(j=0;j<26;j++){
                index_box(j,&bx,&by,&bw,&bh);line[0]=(char)('A'+j);line[1]=0;
                AW_UITextCentred(bx,by,bw,bh,line,j==book->letter_sel?header:j==hover?over:ink);
            }
        }else{
            hover=index_list_at();
            sprintf(line,"Topics: %c",book->letter>='a' && book->letter<='z'?book->letter-'a'+'A':'?');
            AW_UITextBox(INDEX_LIST_X,INDEX_LIST_Y-14,BOOK_WIDTH,14,line,ink);   /* row 12, or 40 in v3 and v4 */
            for(j=0;j<INDEX_LIST_ROWS && book->topic_top+j<book->letter_rows;j++){
                i=book->topic_top+j;
                AW_UITextBox(INDEX_LIST_X,INDEX_LIST_Y+j*INDEX_LIST_ROW,BOOK_WIDTH,INDEX_LIST_ROW,
                    book->topic_name[book->letter_row[i]],i==book->topic_sel?header:i==hover?over:ink);
            }
            if(!book->letter_rows)
                AW_UITextBox(INDEX_LIST_X,INDEX_LIST_Y,BOOK_WIDTH,14,book->topics?"No topics here.":"No topics yet.",ink);
        }
        /* the buttons: the original's word pictures (D2), else their text (v5 draws its own) */
        under=index_at(INDEX_TOPICS);
        for(k=INDEX_TOPICS;k<INDEX_BOXES && journal_buttons_layout()!=5;k++){
            if(index_picture(k,&bx,&by,&bw,&bh)){
                AW_UIPaperButton(index_word(k),journal_button_state(under==k,JB_COUNT+1+k-INDEX_TOPICS),bx,by,NULL,NULL);
                continue;
            }
            index_box(k,&bx,&by,&bw,&bh);
            AW_UITextCentred(bx,by,bw,bh,k==INDEX_TOPICS?"Topics":k==INDEX_QUESTS?"Quests":"Cancel",gold);
        }
        if(index_rule(&bx,&by,&bw))AW_UIFill(bx,by,bw,1,ink);   /* v4: the line between Topics and Quests */
    }else if(book->index_mode){
        AW_UITextBox(JOURNAL_LEFT_X,12,BOOK_WIDTH,14,"Quests",ink);
        AW_UITextBox(JOURNAL_RIGHT_X,12,BOOK_WIDTH,14,"By subject",ink);
        index_layout();
        for(j=book->index_top;j<book->index_end;j++){
            x=book->index_x[j];y=book->index_y[j];
            if(j==book->selection)AW_UIFill(x-4,y,BOOK_WIDTH+8,book->index_rows[j]*14,AW_UIColor(203,186,145));
            p=shown_title(j);
            for(i=0;i<book->index_rows[j];i++){
                p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));
                AW_UITextBox(x,y+i*14,BOOK_WIDTH,14,line,book->qb.group[book->shown[j]].finished?ink:gold);
            }
        }
        AW_UIScrollbar(304,40,126,book->nshown,(book->index_end-book->index_top),book->index_top);
        if(!book->nshown)AW_UITextBox(JOURNAL_LEFT_X,42,BOOK_WIDTH,14,book->qb.groups?"No active quests.":"No quests yet.",ink);
        journal_button(JB_BACK,gold);journal_button(JB_SHOW,gold);journal_button(JB_ALL,gold);
    }else{
        if(entry>=0){
            e=&book->qb.entry[entry];
            /* a kept stage without a date shows none; the date in the original's form (AW_JournalDate) */
            if(e->dated>=0 && AW_JournalDate(e->days,line,sizeof(line)))AW_UIText(JOURNAL_LEFT_X,10,line,ink);
            AW_UITextBox(JOURNAL_RIGHT_X,10,BOOK_WIDTH,14,"Journal",ink);
            p=entry_title(entry);
            for(i=0;i<book->title_rows;i++){   /* the quest's name in the header red (OpenMW createQuestBook) */
                p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));
                AW_UITextBox(JOURNAL_LEFT_X,26+i*14,BOOK_WIDTH,14,line,header);
            }
        }else if(entry==-2 && book->topic_open>=0 && book->topic_open<book->topics){
            /* OpenMW createTopicBook: the header style */
            AW_UIText(JOURNAL_LEFT_X,12,book->topic_name[book->topic_open],header);
        }else AW_UIText(JOURNAL_LEFT_X,12,"Journal",ink);
        for(j=0;j<2;j++){
            /* a topic page or a quest's entry: its links (the marks before this page say where the count stands) */
            int opens=0,inside=0;const char *q;
            page=book->spread+j;if(page>=book->count)continue;p=book->text+book->pages[page];
            y=44+(j?0:(book->title_rows-1)*14);
            for(q=book->text;q<p;q++){if(*q==AW_JV_LINK_OPEN){opens++;inside=1;}else if(*q==AW_JV_LINK_CLOSE)inside=0;}
            for(i=0;i<page_lines(page) && *p;i++){
                p=AW_UILine(p,BOOK_WIDTH,line,sizeof(line));
                linked_line(j?JOURNAL_RIGHT_X:JOURNAL_LEFT_X,y+i*14,line,&opens,&inside,ink,book->link_row,book->links);
            }
        }
        journal_button(JB_ENTRY_PREV,gold);journal_button(JB_ENTRY_NEXT,gold);journal_button(JB_ENTRY_QUESTS,gold);
    }
    AW_UIBookEnd();
    journal_hint(line,sizeof(line));
    AW_UIFill(5,188,310,12,AW_UIColor(29,23,17));
    text(8,190,line,314);
}
int AW_WorldUIDraw(void){
    if(!modal)return 0;
    /* a panel in play closes when the game ends or its scene changes; a title panel when a game starts */
    if((title_panel?sv.active!=0:(!sv.active || strcmp(opened_scene,sv.name))) || key_dest!=key_menu){close_panel();return 0;}
    if(modal==1){
        map_world_place();   /* MAP-WORLD-TAB-BLANK-67: the in-game World view's first placement in a game */
        /* Bounded ocean margin also keeps float-to-pixel casts in range. */
        if(map_x<-map_w)map_x=-map_w;
        if(map_x>2*map_w)map_x=2*map_w;
        if(map_y<-map_h)map_y=-map_h;
        if(map_y>2*map_h)map_y=2*map_h;
        map_draw();
    }else if(modal==3)inventory_draw();
    else if(modal==4){
        panel_draw();
        /* ALCHEMY-NAME-AND-REPEAT-74: the count box over the panel, the inventory's own */
        if(count_box.open)count_box_draw(AW_UIColor(223,199,144),AW_UIColor(150,135,104));
    }else journal_draw();
    cursor();scr_copyeverything=1;return 1;
}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the inventory window in the screen report, kept apart
 * from the window's own code (it reads it, never changes it): the window, its pointer, and its targets with the
 * rectangles inventory_key's left click takes, in the order that handler tests them: the count box holds the window
 * (OK, Cancel, the slider); the right button's menu takes the click (anywhere else closes it); then the scroll bar, the
 * category tabs, the item rows (inventory_hover's band: x from 128, as the click) and Close over its hint. While the
 * item information box is open it takes the clicks: its controls are not reported yet. The texts come from what the
 * frame drew. Read only when a report is made; nothing in the game changes. */
#include "aw_screen.h"
static int inv_screen_on(const int r[4]){return mouse_x>=r[0] && mouse_x<r[0]+r[2] && mouse_y>=r[1] && mouse_y<r[1]+r[3];}
static void inv_screen_rect(int r[4],int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
void AW_InventoryScreen(const aw_screen_sink_t *k){
    static const int frame[4]={2,2,316,196},tab_width[8]={28,48,48,60,44,66,40,30};
    int i,r[4],row,right,hover,what[INV_MENU],n,x;const char *words[INV_MENU];aw_inventory_item_t *it;char count[16];
    if(modal!=3 || !inventory || k->window(k->report,"inventory",inventory_title(),1,frame)<0)return;
    k->pointer(k->report,"inventory",mouse_x,mouse_y,0);
    if(inventory->info)return;
    if(count_box.open){
        inv_screen_rect(r,INV_CONFIRM_OK_X,INV_CONFIRM_BUTTON_Y,INV_CONFIRM_BUTTON_W,12);
        k->target(k->report,"inventory","button","button","ok",r,"OK",NULL,1,inv_screen_on(r),0,"Enter");
        inv_screen_rect(r,INV_CONFIRM_CANCEL_X,INV_CONFIRM_BUTTON_Y,INV_CONFIRM_BUTTON_W,12);
        k->target(k->report,"inventory","button","button","cancel",r,"Cancel",NULL,1,inv_screen_on(r),0,NULL);
        if(count_box.max>1){
            inv_screen_rect(r,INV_CONFIRM_RAIL_X-2,INV_CONFIRM_RAIL_Y-4,INV_CONFIRM_RAIL_W+4,12);
            Q_snprintf(count,sizeof(count),"%d",count_box.count);
            k->target(k->report,"inventory","slider","slider","count",r,count,NULL,1,inv_screen_on(r),0,NULL);
        }
        return;
    }
    it=inventory->count?inventory_item(inventory->selected,NULL):NULL;
    if(inventory->context && it){
        n=inventory_menu(it,what,words);
        for(i=0;i<n;i++){
            inv_screen_rect(r,inventory->context_x,inventory->context_y+i*16,110,16);
            k->target(k->report,"inventory","menu","menu",words[i],r,words[i],NULL,1,inv_screen_on(r),0,NULL);
        }
        return;
    }
    if(inventory->count>INV_VISIBLE){
        inv_screen_rect(r,INV_SCROLL_X,INV_LIST_Y,10,INV_SCROLL_H);
        k->target(k->report,"inventory","bar","bar","list",r,"",NULL,1,inv_screen_on(r),0,NULL);
    }
    for(row=0;row<2;row++)
        for(x=130,i=row*4;i<row*4+4;x+=tab_width[i],i++){
            inv_screen_rect(r,x,20+row*12,tab_width[i],12);
            k->target(k->report,"inventory","tab","tab",inventory_categories[i],r,inventory_categories[i],NULL,1,
                      inv_screen_on(r),i==inventory->category,NULL);
        }
    for(i=0;i<=INV_SORT_DIR;i++){
        inv_screen_rect(r,inv_sort_buttons[i].x,INV_SORT_Y,inv_sort_buttons[i].width,INV_LIST_Y-INV_SORT_Y);
        k->target(k->report,"inventory","button","button",inv_sort_buttons[i].id,r,
                  i==INV_SORT_DIR?(inventory_sort_up()?"Ascending":"Descending"):inv_sort_names[i],
                  NULL,1,inv_screen_on(r),i==inventory->sort,NULL);
    }
    right=inventory_list_right();hover=inventory_hover(NULL);
    for(i=0;i<INV_VISIBLE && (row=inventory->top+i)<inventory->count;i++){
        if(!(it=inventory_item(row,NULL)))break;
        inv_screen_rect(r,128,INV_LIST_Y+i*INV_ROW_H,right-128,INV_ROW_H);
        k->target(k->report,"inventory","row","item",it->id,r,it->name[0]?it->name:it->id,it->id,1,row==hover,
                  row==inventory->selected,NULL);
    }
    inv_screen_rect(r,INV_CLOSE_X,INV_CONTROLS_Y,INV_CLOSE_W,8);
    {char close[24];   /* the words as drawn (PROMPT-KEYS-BOUND-75) */
     k->target(k->report,"inventory","button","button","close",r,inventory_close_words(close,sizeof(close)),NULL,1,
               inv_screen_on(r),0,"Esc");}
}
/* its change mark for the push: what moves the window's texts or targets (never the pointer alone; the tip's row is a
 * text change: INVENTORY-HOVER-NO-ITEM-INFO-73) */
unsigned long AW_InventoryScreenMark(void){
    unsigned long m=2166136261UL;const char *s;int i;
    int v[14];
    if(modal!=3 || !inventory)return 0;
    v[0]=(int)inv_filters;v[1]=inventory->count;v[2]=inventory->top;v[3]=inventory->category;v[4]=inventory_sort_stamp();
    v[5]=inventory->selected;v[6]=inventory->context;v[7]=inventory->context_x;v[8]=inventory->context_y;
    v[9]=count_box.open;v[10]=count_box.count;v[11]=inventory->info!=NULL;
    v[12]=!count_box.open && inventory->notice[0] && Sys_FloatTime()<inventory->notice_until;
    v[13]=inventory->tip?inventory->tip_row+1:0;
    for(i=0;i<14;i++)m=(m^(unsigned long)v[i])*16777619UL;
    for(s=inventory_message();s && *s;s++)m=(m^(unsigned char)*s)*16777619UL;
    if(v[12])for(s=inventory->notice;*s;s++)m=(m^(unsigned char)*s)*16777619UL;
    return m|1UL;
}
