/* SPDX-License-Identifier: GPL-2.0-or-later
 * Local menu layout. Original fonts/artwork are private converted inputs.
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_save.h"
#include "aw_maps.h"
#include "aw_region.h"
#include "amiwind_version.h"
#include "aw_miniwind.h"
#include "aw_tryalloc.h"
#include "aw_menudelay.h"
#include "aw_arena_menu.h"
extern qboolean keydown[256];
extern int scr_copyeverything;
extern byte *(*aw_picture_palette)(void);   /* aw_ui.c AW_UIMenuPalette asks it */
extern int AW_DrawDistance(void);
extern char *Key_KeynumToString(int keynum);
extern void AW_SetDrawDistance(int value);
int m_activenet,m_state,m_return_state;
qboolean m_return_onerror;
char m_return_reason[32];
static int frontend,selection,confirming,confirmation_return;
/* DBG-NEWGAME-MAINMENU-ALIASES-77: this menu has the keys (opened by M_Menu_Main_f, gone when play or another window
 * has them), so a script's menurows and menu pick never take the wait window or another key_menu screen for it */
static int menu_up;
static int mouse_x=160,mouse_y=63,mouse_visible;
static int graphics_top,scroll_drag;
static int audio_drag,sens_drag;
/* Options > Video > Fog distance slider (Morrowind style): drag, arrows, or type. */
#define FOG_MIN 100
#define FOG_MAX 1500
#define FOG_INDOORS_MAX (4*1024)	/* the large-room cap (aw_fog.c LARGE_ROOM_MAX) */
#define FOG_X 60
#define FOG_W 200
#define FOG_Y 104
extern cvar_t aw_drawdistance;
static int fog_slider,fog_drag,fog_before,fog_typing;static char fog_typed[6];
static int fog_value(void){int v=(int)aw_drawdistance.value;return v<FOG_MIN?FOG_MIN:v>FOG_MAX?FOG_MAX:v;}
static void fog_pointer(void){fog_typing=0;AW_SetDrawDistance(FOG_MIN+((mouse_x-FOG_X)*(FOG_MAX-FOG_MIN)+FOG_W/2)/FOG_W);}
static void fog_close(int keep){
    if(!keep)AW_SetDrawDistance(fog_before);
    else if(fog_typing && fog_typed[0])AW_SetDrawDistance(atoi(fog_typed));
    fog_slider=fog_drag=fog_typing=0;mouse_visible=0;
}
static void fog_key(int key){
    int n=(int)strlen(fog_typed);
    if(key==K_ESCAPE){fog_close(0);return;}
    if(key==K_ENTER){fog_close(1);return;}
    if(key>='0' && key<='9'){if(!fog_typing){fog_typing=1;n=0;}if(n<4){fog_typed[n]=(char)key;fog_typed[n+1]=0;}return;}
    if(key==K_BACKSPACE){if(fog_typing && n)fog_typed[n-1]=0;return;}
    if(key==K_LEFTARROW || key==K_RIGHTARROW){fog_typing=0;AW_SetDrawDistance(fog_value()+(key==K_LEFTARROW?-1:1)*(keydown[K_SHIFT]?1:10));}
    if(key==K_HOME || key==K_END){fog_typing=0;AW_SetDrawDistance(key==K_HOME?FOG_MIN:FOG_MAX);}
    if(key==K_MOUSE1){
        if(mouse_x>=FOG_X-6 && mouse_x<=FOG_X+FOG_W+6 && mouse_y>=FOG_Y-10 && mouse_y<=FOG_Y+14){fog_drag=1;fog_pointer();}
        else if(mouse_x>=122 && mouse_x<198 && mouse_y>=150 && mouse_y<175)fog_close(1);
    }
}
static int scene_picker,scene_available[AW_MAP_COUNT],scene_top,graphics,intro_available;
static keydest_t picker_return;
static int colours[4],ready;
/* TITLE-MENU-CREDITS-MISSING-76: the original's title menu has Credits between Options and Exit (OpenMW 0.51
 * mainmenu.cpp: the credits button, shown only with no game); it opens the choice of credits (AMIWIND-CREDITS-PAGE-77
 * below), whose Morrowind plays the credits video (aw_movie.c aw_title_credits). The pause menu has none, as OpenMW's.
 * TITLE-MENU-SCROLL-LIST-77: the rows are one table and a list that scrolls inside a box of the v0.0.76 height (four
 * rows, its top where v0.0.76 had it at every UI font size, so it never reaches further up toward the title art), with
 * the menus' scrollbar (aw_ui.c AW_UIScrollbar) on its right edge. A row is one entry here: its label and what it
 * does. Since TITLE-MENU-STYLE-SETTING-77 the box's place, its rows and its bar are the title menu's style (title_layout
 * below): that box at the left is style 2, centred style 3 (the default), every row without the bar style 1.
 * EXTRAS-MENU-54: Extras opens its own pages (EXTRAS_MAIN below), where the Vivec Arena is. A row with no action
 * (FRONT_NONE; none today) is drawn in the disabled ink and never selected by the keys, the wheel, the bar, the
 * pointer or a click, while the scroll still reaches it so it is seen.
 * TITLE-MENU-EXIT-LAST-78 (the maintainer, 29 December 2026): Exit game is the bottom row, Extras the row above it. */
enum{FRONT_NEW,FRONT_LOAD,FRONT_OPTIONS,FRONT_CREDITS,FRONT_EXTRAS,FRONT_EXIT,FRONT_NONE};
typedef struct{const char *name;unsigned char action;} front_row_t;
static const front_row_t front_items[]={
    {"New game",FRONT_NEW},{"Load game",FRONT_LOAD},{"Options",FRONT_OPTIONS},{"Credits",FRONT_CREDITS},
    {"Extras",FRONT_EXTRAS},{"Exit game",FRONT_EXIT}};
#define FRONT_ROWS ((int)(sizeof(front_items)/sizeof(front_items[0])))
#define FRONT_BAR_W 12   /* the scrollbar's 10 columns and a 2 column gap before it */
static int front_scroll;   /* the first row shown */
/* AMIWIND-CREDITS-PAGE-77: Credits opens a choice, "View credits for": Morrowind plays the original game's credits
 * video as before (aw_movie.c aw_title_credits; the choice is there again after it), AmiWind shows AmiWind's own pages.
 * They are the builder's file id1/amiwind-credits.txt (config/amiwind-credits.txt, checked as this reads it by
 * tools/credits_text.py, which writes the documents' credits from it), read once, at the choice's first opening (never
 * in a frame), into one allocation of its length that the session keeps; a missing or refused file shows one line that
 * says so. The format (AWCR1): the magic line, then # comment or empty lines, then "== Title" lines that each start a
 * page whose lines follow, shown as they are; one or two pages, printable ASCII, at most CREDITS_BYTES. */
#define CREDITS_FILE "amiwind-credits.txt"
#define CREDITS_MAGIC "AWCR1"
#define CREDITS_BYTES 8192
#define CREDITS_PAGES 2
#define CREDITS_TITLE 31
static int credits;   /* 0 closed, 1 the choice, 2 the pages */
static int credits_page,credits_top,credits_read,credits_count;
static char *credits_text;   /* the file, its titles and pages cut into strings in place */
static const char *credits_titles[CREDITS_PAGES],*credits_bodies[CREDITS_PAGES];
static const char credits_absent[]="The AmiWind credits are not in this image (" CREDITS_FILE ").";
/* the page from BODY ends before STOP: its line ends and its empty lines at its end become 0; 0 when nothing is left */
static int credits_cut(char *body,char *stop){
    while(stop>body && stop[-1]=='\n')*--stop=0;
    return stop>body;
}
/* the pages of TEXT (N bytes and a 0 after them), cut in place: each title and page one string, a page's lines joined
 * by '\n'; the page count, 0 for a refused file (tools/credits_text.py parse refuses the same files) */
static int credits_parse(char *text,int n){
    char *write=text,*line,*end,*next,*bodies[CREDITS_PAGES];const char *titles[CREDITS_PAGES];int i,count=0;
    for(i=0;i<n;i++){   /* \r\n ends a line as \n does; any other \r, or a character outside 32..126, refuses the file */
        unsigned char c=(unsigned char)text[i];
        if(c=='\r' && i+1<n && text[i+1]=='\n')continue;
        if(c!='\n' && (c<32 || c>126))return 0;
        *write++=(char)c;
    }
    *write=0;
    for(end=text;*end && *end!='\n';end++){}
    if(end-text!=5 || memcmp(text,CREDITS_MAGIC,5))return 0;
    for(line=*end?end+1:end;*line;line=next){
        for(end=line;*end && *end!='\n';end++){}
        next=*end?end+1:end;
        if(end-line>=3 && !memcmp(line,"== ",3)){
            if(count && !credits_cut(bodies[count-1],line))return 0;
            if(count==CREDITS_PAGES || end-line<4 || end-line-3>CREDITS_TITLE)return 0;
            *end=0;titles[count]=line+3;bodies[count]=next;count++;
        }else if(!count && line<end && *line!='#')return 0;
    }
    if(!count || !credits_cut(bodies[count-1],line))return 0;
    for(i=0;i<count;i++){credits_titles[i]=titles[i];credits_bodies[i]=bodies[i];}
    return count;
}
static void credits_load(void){
    FILE *f=NULL;int n,ok;char *text;
    if(credits_read)return;
    credits_read=1;   /* once a session, whatever comes of it */
    n=COM_FOpenFile(CREDITS_FILE,&f);
    if(!f){Con_Printf("Credits: " CREDITS_FILE " is not in this image; the AmiWind page says so.\n");return;}
    if(n<1 || n>CREDITS_BYTES){
        fclose(f);Con_Printf("Credits: " CREDITS_FILE " refused: %ld bytes, at most %ld.\n",(long)n,(long)CREDITS_BYTES);return;
    }
    text=(char *)AW_TryMalloc((unsigned long)n+1);
    if(!text){fclose(f);Con_Printf("Credits: no memory for " CREDITS_FILE " (%ld bytes).\n",(long)n);return;}
    ok=fread(text,1,(size_t)n,f)==(size_t)n;
    fclose(f);
    if(ok){text[n]=0;credits_count=credits_parse(text,n);}
    if(!credits_count){free(text);Con_Printf("Credits: " CREDITS_FILE " refused (tools/credits_text.py says why).\n");return;}
    credits_text=text;
}
static int credits_pages(void){return credits_count?credits_count:1;}
static const char *credits_title(int page){return credits_count?credits_titles[page]:"AmiWind";}
static const char *credits_body(int page){return credits_count?credits_bodies[page]:credits_absent;}
/* MULTIPLAYER-ARENA-DUEL-76, EXTRAS-MENU-54: Extras, from the title menu and from the menu of a running game: three pages
 * of rows in the pause menu's look. Extras: Vivec Arena. Vivec Arena: the practice fight, host or join a cable duel, Setup.
 * Setup: the serial speed (aw_arena_baud, saved when the page is left) and what the link needs. TCP/IP is planned: greyed
 * and never selected. A row gives the console's own command (aw_arenapit, aw_pit host, aw_pit join: aw_arena_menu.h) once
 * AW_ArenaRefusal has no reason against it; else the reason is shown in a box with Back, and the page is there again. The
 * pages never load, start or save a game: without one they say so. The cable warning stays aw_pit's own; its Cancel, and a
 * port that does not open, come back to the page (AW_MenuArenaReturn). Escape and Back go one page up.
 * Host duel and Join duel open the Duel page: the approved picture with its four buttons (aw_arena_page.c), the chosen
 * one lit; Host Duel and Join Duel there start the duel, Setup is the page above. The picture is in memory only while
 * its page is open. Without it (an image without the file, no memory) and while a duel runs, the rows act at once. */
enum{EXTRAS_CLOSED,EXTRAS_MAIN,EXTRAS_ARENA,EXTRAS_SETUP,EXTRAS_DUEL};
enum{EX_ARENA,EX_PRACTICE,EX_HOST,EX_JOIN,EX_TCPIP,EX_SETUP,EX_SPEED,EX_TCPIP_LINK,EX_BACK};
typedef struct{const char *name;unsigned char rows[6],count,top;} extras_page_t;   /* top: the first row's line */
static const extras_page_t extras_pages[5]={{"",{0},0,0},
    {"Extras",{EX_ARENA,EX_BACK},2,54},
    {"Vivec Arena",{EX_PRACTICE,EX_HOST,EX_JOIN,EX_TCPIP,EX_SETUP,EX_BACK},6,54},
    {"Arena setup",{EX_SPEED,EX_TCPIP_LINK,EX_BACK},3,34},
    {"Duel",{EX_HOST,EX_JOIN,EX_SETUP,EX_BACK},4,0}};   /* the picture's buttons, in aw_arena_page.c's order */
static const char *const extras_names[]={"Vivec Arena","Practice fight","Host duel","Join duel","TCP/IP duel (planned)","Setup",
    "Serial speed","TCP/IP (planned)","Back"};
static int extras;                      /* the page open, EXTRAS_CLOSED: none */
static int extras_asked=-1;             /* the row whose command was given, until that command runs (AW_MenuArenaAsked) */
static int extras_last=EX_PRACTICE;     /* and the row its answer comes back to, */
static int extras_from=EXTRAS_ARENA;    /* on the page it was given on */
static int setup_from=EXTRAS_ARENA;     /* the page Setup goes back to */
static int duel_from=EX_HOST;           /* the row that opened the Duel page */
static const char *extras_notice;       /* why a fight cannot start, in its box */
/* PAUSE-MENU-CONTINUE-CONFIRM-68: the menu Escape opens in play is the original's (OpenMW apps/openmw/mwgui/mainmenu.cpp
 * in a running game): Return To Game, New Game, Save Game, Load Game, Options Menu, Exit Game, its labels the game's own
 * settings (sReturnToGame, sNewGame, sSaveGame, sLoadGame, sOptions, sExitGame) and its questions while a game runs the
 * game's own: Exit Game asks sMessage5 (the current game is left for the title menu), New Game sNotifyMessage54, with
 * the game's Yes and No. Extras (EXTRAS-MENU-54) is AmiWind's own row, above Exit Game as on the title
 * menu; the original's six and their order are as they were. Read from view/settings.txt when the menu opens (aw_ui.c
 * AW_UIGameText), the original's
 * English when the image does not carry them. The title menu keeps its own rows and questions. */
static const char *const item_keys[6]={"sReturnToGame","sNewGame","sSaveGame","sLoadGame","sOptions","sExitGame"};
static const char *const item_words[6]={"Return To Game","New Game","Save Game","Load Game","Options Menu","Exit Game"};
static char items[6][32];
enum{TEXT_LEAVE,TEXT_NEW,TEXT_YES,TEXT_NO,TEXTS};
static const char *const text_keys[TEXTS]={"sMessage5","sNotifyMessage54","sYes","sNo"};
static const char *const text_words[TEXTS]={"Do you wish to quit your current game?\nAll unsaved progress will be lost.",
    "Do you want to start a new game and lose your current game?","Yes","No"};
static char texts[TEXTS][96];
void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count);   /* aw_ui.c */
int AW_UIPausedCaption(void);   /* aw_ui.c: the "Paused" caption on the menu opened in play (aw_menu_paused_caption) */
/* read once a session, at the first opening (the boot's title menu): two passes over one small file, never in play */
static int texts_read;
static void menu_texts(void){
    if(texts_read)return;
    texts_read=1;
    AW_UIGameTexts(item_keys,item_words,items[0],(int)sizeof(items[0]),6);
    AW_UIGameTexts(text_keys,text_words,texts[0],(int)sizeof(texts[0]),TEXTS);
}
#define ROW_Y 54
#define ROW_H 19
/* the pause menu's rows: the six texts above with Extras before the last. Seven rows of 17 end at 173, where the help line
 * begins; the largest menu font is 16. */
#define PAUSE_OPTIONS 4
#define PAUSE_EXTRAS 5
#define PAUSE_EXIT 6
#define PAUSE_ROWS 7
#define PAUSE_ROW_H 17
static const char *pause_word(int row){return row==PAUSE_EXTRAS?"Extras":item_words[row==PAUSE_EXIT?5:row];}

/* Options: one full-screen panel (maintainer 2026-10-22: categories like the original
 * game, framed like its menus, edge to edge with nothing of the 3D view behind it).
 * The four pages are the original's own (Morrowind.exe MenuPrefs / MenuAudio /
 * MenuCtrls / MenuVideo; GMSTs sPrefs, sAudio, sControls, sVideo) in the order of
 * OpenMW's settings window:
 *   [ Prefs ][ Audio ][ Controls ][ Video ]    tab row, each tab framed
 *   +--------------------------------------+
 *   | the page's settings, 7 rows, scroll  |   one framed group
 *   +--------------------------------------+
 *   help line                       [ Back ]
 * Focus is on the tab row, the page's rows or Back. Up/Down move between them (the
 * row list stops at its ends: Up from the first row reaches the tabs, Down from the
 * last reaches Back); Left/Right switch pages on the tab row and change values on a
 * row; Enter/click acts; Esc returns to the menu. The world is not drawn behind it
 * (aw_menu_fullscreen, aw_ui.c AW_ModalWorldHidden). */
enum {TAB_PREFS,TAB_AUDIO,TAB_CONTROLS,TAB_VIDEO,TABS};
static const char *const tab_names[TABS]={"Prefs","Audio","Controls","Video"};
enum {FOCUS_TABS,FOCUS_ROWS,FOCUS_BACK};
static int tab,focus,additional;
#define QOL_Y 84
#define TAB_X 8
#define TAB_STEP 76
#define TAB_W 72
#define TAB_Y 6
#define TAB_H 22
#define GROUP_X 8
#define GROUP_Y 30
#define GROUP_W 304
#define GROUP_H 144
#define LIST_X 14
#define LIST_Y 36
#define LIST_W 280
#define VISIBLE 7
#define SCROLL_X 296
#define BACK_X 232
#define BACK_Y 176
#define BACK_W 80
#define BACK_H 20
/* Prefs and Video rows (Prefs: the HUD and gameplay; Video: view, loading, memory). */
enum {ROW_CROSSHAIR,ROW_COLOUR,ROW_SHAPE,ROW_FRAME,ROW_FONT,ROW_VOICE,ROW_DIALOGUE,ROW_AIMED,ROW_NPC,ROW_OBJECTS,
    ROW_AUTOSAVE,ROW_FOG,ROW_FOG_AUTO,ROW_FAR,ROW_PHOTO,ROW_AREA,ROW_METHOD,ROW_BUFFER,ROW_MEMORY,ROW_GRAPHICS,ROW_CURSOR,
    ROW_TOPICS,ROW_LABELS,ROW_BEST,ROW_TEXTBOX,ROW_ROOMFOG,ROW_FOG_INDOORS,ROW_TREES,ROW_PLANTS,ROW_DIFFICULTY,ROW_STREAM,
    ROW_FOG_ROWS,ROW_CACHE_PEEK,ROW_ALCHEMY,ROW_TITLE,ROW_ADDITIONAL};
/* Mouse cursor (CURSOR-MW-58): Morrowind's own pointer or AmiWind's, beside the crosshair's choices.
 * Always use best attack (BEST-ATTACK-OPTION-62): the original's Preferences setting, the same saved value as the
 * console's aw_combat_best_attack and dbg combat bestattack (aw_combat.c); off by default (the original's default; the
 * maintainer, 29 December 2026).
 * Plant and mushroom picking (PLANT-PICK-DIRECT-DEFAULT-69): AmiWind (the default: one press picks a plant, the pick
 * sound, no window) or Original (its container window), the same saved value as the console's aw_plant_pick and dbg
 * plantpick (aw_cstrip.c, aw_inventory.c plant_pick).
 * Difficulty (COMBAT-DIFFICULTY-NOT-SCALED-69): the original's Preferences slider, -100 to 100, 0 the default; arrows
 * 10 (Shift 1), Enter back to 0; the same saved value as the console's aw_difficulty and dbg difficulty (aw_combat.c:
 * the health damage of the hits between the player and another).
 * Title menu (TITLE-MENU-STYLE-SETTING-77), the last row: the title menu's style (title_flags; dbg ui titlemenu): Enter
 * and Right the next one (1, 2, 3, 1), Left the other way; a custom layout reads Custom and goes to 3.
 * Console stream (DEBUG-TEXT-STREAM-SWITCH-73), above it: On (the default), Off or Silent, the same saved value as
 * the console's dbg consolestream (console.c Con_StreamLevel 2/1/0): off, no console text nobody asked for, over the
 * view or in the logs; silent, the replies not shown either, only errors to act on. Enter and Right: the next one
 * down (On, Off, Silent, On); Left: the other way.
 * Alchemy window (ALCHEMY-WINDOW-V2-ICONS-74), after Topic colours: Text (0, the default: the apparatus and the chosen
 * ingredients as lines) or Pictures (1: in boxes with their pictures, as the original's window), the same saved value
 * as the console's aw_alchemy_layout (aw_alchemy.c); any key switches; the window opened next shows it. */
int Con_StreamLevel(void);
void Con_StreamSet(int level);
/* No reading font row (READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75, the maintainer's decision of 2026-12-21): books, scrolls,
 * notes and the journal always draw font option 2, the reading font at 16 coverage levels; the old font (option 1) is
 * the console's only, for one session (aw_reading_font 1, dbg ui readingfont 1; aw_ui.c), never saved. */
static const unsigned char prefs_rows[]={ROW_CROSSHAIR,ROW_COLOUR,ROW_SHAPE,ROW_CURSOR,ROW_FRAME,ROW_FONT,
    ROW_VOICE,ROW_DIALOGUE,ROW_TEXTBOX,ROW_TOPICS,ROW_ALCHEMY,ROW_AIMED,ROW_NPC,ROW_OBJECTS,ROW_LABELS,ROW_BEST,ROW_PLANTS,ROW_AUTOSAVE,
    ROW_DIFFICULTY,ROW_STREAM,ROW_TITLE,ROW_ADDITIONAL};
/* Fog in large rooms and the indoor fog distance (LARGE-ROOM-FOG-SETTING-64): aw_fog_large_rooms (on by default) and
 * aw_fog_distance_interior (arrows 10 units, Shift 1; Enter steps 150, 300, 540, 1000), both saved (aw_fog.c); the
 * Fog distance row above is the outdoor one (aw_drawdistance).
 * Fog distance auto (REGIONAL-DRAW-DISTANCE-68; in the place of the Reset distance row, whose default it now is): on by
 * default, each region's own default (300 most places, aw_fog.c); the outdoor row is greyed and inert while it is on,
 * and its value applies everywhere once it is off. The indoor row has no Auto: interiors have no region.
 * Tree crowns (TREES-DEPTH-56): the same saved value as the console's aw_tree_crowns (chim_world.c): original,
 * fast (star crowns) or sprite crowns, taken at the next map load where the image carries the alternative models.
 * Fog pass (RENDER-FOG-RAY-SKIP-75), beside Far detail: the same saved value as the console's aw_fog_rows and dbg fog
 * rows (aw_fog.c): Rows (1, the default: each row's scenery right of its last sky pixel fogged without the sky ray, the
 * same picture) or Classic (0); any key switches.
 * Model cache (MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75), below Fog pass: the same saved value as the console's
 * aw_cache_peek and dbg cache peek (zone.c Cache_Resident): Drawn first (1, the default: the animation and detail-level
 * passes over every actor only look whether a model is in memory, so what is drawn stays and an unseen actor's model
 * goes first when room is needed) or Classic (0: those passes also keep every actor's model fresh, as before); any key
 * switches. Since v0.0.76 (FIGHT-FRAMES-REOPEN-MODELS-74) Drawn first also covers the held items' poses (aw_items.c
 * bones_table: a fallen fighter's set reads no model) and keeps each frame's models apart from the previous frame's
 * (zone.c Cache_FrameBegin): a frame that needs more than the cache holds reads only the overflow again. */
static const unsigned char video_rows[]={ROW_FOG,ROW_FOG_AUTO,ROW_FOG_INDOORS,ROW_ROOMFOG,ROW_FAR,ROW_FOG_ROWS,ROW_CACHE_PEEK,ROW_PHOTO,ROW_AREA,ROW_METHOD,
    ROW_BUFFER,ROW_MEMORY,ROW_TREES
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    ,ROW_GRAPHICS
#endif
};
#define PREFS_ROWS ((int)sizeof(prefs_rows))
#define VIDEO_ROWS ((int)sizeof(video_rows))
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
static int brightness_options,brightness_drag;
extern int R_BrightnessStep(int outside);
extern void R_BrightnessSetStep(int outside,int value);
#define BRIGHTNESS_X 60
#define BRIGHTNESS_W 200
static int brightness_active(void){return brightness_options;}
static void brightness_reset(void){brightness_options=brightness_drag=0;}
static void brightness_back(void){brightness_reset();tab=TAB_VIDEO;focus=FOCUS_ROWS;selection=VIDEO_ROWS-1;mouse_visible=0;}
static void brightness_pointer(void){R_BrightnessSetStep(brightness_drag-1,10+((mouse_x-BRIGHTNESS_X)*5+BRIGHTNESS_W/2)/BRIGHTNESS_W);}
#else
#define brightness_active() 0
#define brightness_reset() ((void)0)
#endif
/* Options > Audio: four sliders in the page's group (25 lines each since the menu click row, UI-CLICK-SOUND-TOGGLE-73).
 * The group's skin frame is 4 lines (AW_UIFrame), so its inside is GROUP_Y+4 .. GROUP_Y+GROUP_H-4 (34 .. 170): the six
 * rows run from 36 to 36+4*25+2*16 = 168, 2 lines inside the frame at the top and at the bottom. At 26 lines the last
 * row ended at 172 and its highlight covered the frame's lower edge (seen in the gate session, 2026-12-11). */
#define AUDIO_Y 36
#define AUDIO_H 25
#define AUDIO_X 134
#define AUDIO_W 118
static cvar_t *audio_levels[]={&volume,&bgmvolume,&effectsvolume,&dialoguevolume};
static int audio_percent(int row){
    float value=audio_levels[row]->value;
    if(!(value>=0))return 0;
    if(value>=1)return 100;
    return (int)(value*100+.5f);
}
static void audio_set(int row,int percent){
    if(percent<0)percent=0;
    if(percent>100)percent=100;
    if(audio_levels[row]->value!=percent*.01f)Cvar_SetValue(audio_levels[row]->name,percent*.01f);
}
static void audio_pointer(int row){audio_set(row,((mouse_x-AUDIO_X)*100+AUDIO_W/2)/AUDIO_W);}
/* Below the sliders: your own footsteps, on/off (aw_player_footsteps, saved, default off; dbg footsteps;
 * PLAYER-FOOTSTEPS-NONE-58). NPC and creature footsteps are not this setting. */
#define AUDIO_STEPS 4
/* ... and the menus' mouse click sound, on/off (aw_menu_click_sound, aw_ui.c, saved, default on; dbg clicksound;
 * UI-CLICK-SOUND-TOGGLE-73) */
#define AUDIO_CLICK 5
#define AUDIO_ROWS 6
#define AUDIO_STEPS_H 16
static int audio_row_y(int row){return row<=AUDIO_STEPS?AUDIO_Y+row*AUDIO_H:AUDIO_Y+AUDIO_STEPS*AUDIO_H+(row-AUDIO_STEPS)*AUDIO_STEPS_H;}
static int audio_row_h(int row){return row>=AUDIO_STEPS?AUDIO_STEPS_H:AUDIO_H;}
static void steps_toggle(void){Cvar_SetValue("aw_player_footsteps",Cvar_VariableValue("aw_player_footsteps")?0:1);}
static void click_toggle(void){Cvar_SetValue("aw_menu_click_sound",Cvar_VariableValue("aw_menu_click_sound")?0:1);}
/* Options > Controls > Mouse sensitivity: Quake's saved sensitivity (default 3.0, unchanged),
 * 0.5 to 10 in steps of 0.5 (Shift: 0.1); arrows, Home/End, or drag the rail. Invert Y axis:
 * Quake's own invert, the sign of the saved m_pitch (the original's "Invert Y Axis", sMouseFlip). */
#define SENS_X 170
#define SENS_W 76
static int sens_clamp(int t){return t<AW_SENSITIVITY_MENU_MIN?AW_SENSITIVITY_MENU_MIN:t>AW_SENSITIVITY_MENU_MAX?AW_SENSITIVITY_MENU_MAX:t;}
static void sens_step(int direction){
    int t=AW_SensitivityTenths();
    if(keydown[K_SHIFT])t+=direction;
    else t=direction>0?(t/5+1)*5:((t+4)/5-1)*5;
    AW_SensitivitySetTenths(sens_clamp(t));
}
static void sens_pointer(void){
    int range=AW_SENSITIVITY_MENU_MAX-AW_SENSITIVITY_MENU_MIN,t;
    if(mouse_x<=SENS_X)t=AW_SENSITIVITY_MENU_MIN;
    else if(mouse_x>=SENS_X+SENS_W)t=AW_SENSITIVITY_MENU_MAX;
    else t=AW_SENSITIVITY_MENU_MIN+((mouse_x-SENS_X)*range+SENS_W/2)/SENS_W;
    AW_SensitivitySetTenths(sens_clamp((t+2)/5*5));
}
static int invert_on(void){return Cvar_VariableValue("m_pitch")<0;}
static void invert_toggle(void){Cvar_SetValue("m_pitch",-Cvar_VariableValue("m_pitch"));}
/* Options > Controls edits the same bindings as bind/unbind and keymaps.cfg.
 * Each action shows up to two keys; a third key replaces both.
 *
 * Adding or activating an action (e.g. a planned row below):
 *  1. Set its console command here (a "+name" button or a plain command).
 *     A NULL command is a planned action: greyed, skipped by the cursor and
 *     never bound; planned_keys is only display text for the intended keys.
 *  2. Add its default binding to config/keymaps.cfg (new installs and
 *     "Reset to defaults").
 *  3. If existing players should get it too, add an "only if unbound" line to
 *     AW_ControlsMigrate() in keys.c; saved keymaps.cfg files are not rewritten.
 *  4. Update docs/KEYMAPS.md.
 * Keys handled before the menu (F1-F12, the console keys) cannot be captured
 * here; bind those with the console. */
typedef struct {const char *name,*command,*planned_keys;} control_t;
static const control_t controls[]={
    {"Forward","+forward"},{"Back","+back"},{"Strafe left","+moveleft"},{"Strafe right","+moveright"},
    {"Turn left","+left"},{"Turn right","+right"},{"Jump","+jump"},{"Run","+speed"},{"Sneak","+aw_sneak"},
    {"Use","+aw_use"},{"Attack","+attack"},{"Block","+aw_alt"},{"Hands","impulse 202"},{"Torch","aw_torch"},
    {"Map","aw_worldmap"},{"Journal","aw_journal"},{"Wait","aw_wait"},
    {"Quick save","aw_quicksave"},{"Quick load","aw_quickload"},
    {"Inventory","aw_inventory"},{"Stats","aw_stats"},{"Magic","aw_magicmenu"},{"Quick keys",NULL,"1-9"},{"Ready magic",NULL,"R"},{"Cast spell",NULL,NULL}};
#define CONTROL_ACTIONS ((int)(sizeof(controls)/sizeof(controls[0])))
/* The Controls page: the mouse rows, the actions, then the combat options (docs/COMBAT.md;
 * saved with the game config):
 * Combat style: AmiWind (aw_combat_miss 1, AmiWind extension: a failed roll shows
 * the defender's dodge or block) / Original Morrowind (0: the swish);
 * Dice rolls: On (aw_combat_dice 1, the original rolls) / Off (no dice, extension);
 * Blocking: Automatic (aw_combat_block 0, the default: the original) / Hold to block (1, AmiWind
 * extension: the block button raises the shield, the original formula decides each blow). */
#define CONTROL_SENS 0
#define CONTROL_INVERT 1
#define CONTROL_FIRST 2
#define CONTROL_STYLE (CONTROL_FIRST+CONTROL_ACTIONS)
#define CONTROL_DICE (CONTROL_STYLE+1)
#define CONTROL_BLOCK (CONTROL_STYLE+2)
/* Weapon sway (FP-WEAPON-SWAY-61, the maintainer's decisions of 5 November and 31 December 2026): Morrowind stiff
 * (aw_fp_sway 2, the default: the hands stay still, only the attack moves them) / AmiWind groove (1: the held weapon
 * bobs and lags behind the turn) */
#define CONTROL_SWAY (CONTROL_STYLE+3)
/* Sneak key (PLAYER-SNEAK-NOT-HELD-69): Toggle (aw_sneak_toggle 1, the default: one press sneaks, the next stands up;
 * OpenMW 0.53's "toggle sneak") / Hold (0: sneak while the key is held, as the original); the same saved value as the
 * console's aw_sneak_toggle (aw_move.c) */
#define CONTROL_SNEAK (CONTROL_STYLE+4)
/* Melee hits (PLAYER-MELEE-MISSES-LOW-CREATURE-73, the maintainer's decision of 14 December 2026): Exact (aw_combat_melee
 * 0, the default: the actor the crosshair's vertical line is on, low or high within the original's vertical tolerance) /
 * Morrowind cone (1: the original's hit contact, the nearest actor in reach in the cone around the facing) /
 * Larger hitboxes (2: extra aim tolerance for small creatures); the same
 * saved value as the console's dbg combat melee exact/cone/large (aw_combat.c) */
#define CONTROL_MELEE (CONTROL_STYLE+5)
#define CONTROL_RESET (CONTROL_STYLE+6)
#define CONTROL_ROWS (CONTROL_RESET+1)
#define CONTROL_ACTION(row) ((row)>=CONTROL_FIRST && (row)<CONTROL_STYLE)
#define CONTROL_COMBAT(row) ((row)==CONTROL_STYLE || (row)==CONTROL_DICE || (row)==CONTROL_BLOCK || (row)==CONTROL_SWAY || \
                             (row)==CONTROL_SNEAK || (row)==CONTROL_MELEE)
static void combat_toggle(int row,int direction){
    if(row==CONTROL_STYLE)Cvar_SetValue("aw_combat_miss",Cvar_VariableValue("aw_combat_miss")?0:1);
    else if(row==CONTROL_DICE)Cvar_SetValue("aw_combat_dice",Cvar_VariableValue("aw_combat_dice")?0:1);
    else if(row==CONTROL_BLOCK)Cvar_SetValue("aw_combat_block",Cvar_VariableValue("aw_combat_block")?0:1);
    else if(row==CONTROL_SWAY)Cvar_SetValue("aw_fp_sway",Cvar_VariableValue("aw_fp_sway")==2?1:2);
    else if(row==CONTROL_SNEAK)Cvar_SetValue("aw_sneak_toggle",Cvar_VariableValue("aw_sneak_toggle")?0:1);
    else if(row==CONTROL_MELEE){
        float mode=Cvar_VariableValue("aw_combat_melee");
        int index=mode==2?2:mode?1:0;
        Cvar_SetValue("aw_combat_melee",(float)((index+(direction<0?2:1))%3));
    }
}
static void combat_line(int row,char *line){
    if(row==CONTROL_SNEAK)strcpy(line,Cvar_VariableValue("aw_sneak_toggle")?"Sneak key: Toggle":"Sneak key: Hold");
    else if(row==CONTROL_MELEE){
        float mode=Cvar_VariableValue("aw_combat_melee");
        strcpy(line,mode==2?"Melee hits: Larger hitboxes":mode?"Melee hits: Morrowind cone":"Melee hits: Exact");
        if(AW_UIWidth(line)>LIST_W-4)
            strcpy(line,mode==2?"Hits: Larger hitboxes":mode?"Hits: Morrowind cone":"Hits: Exact");
    }
    else if(row==CONTROL_STYLE){
        strcpy(line,Cvar_VariableValue("aw_combat_miss")?"Combat style: AmiWind":"Combat style: Original Morrowind");
        if(AW_UIWidth(line)>LIST_W-4)strcpy(line,Cvar_VariableValue("aw_combat_miss")?"Combat: AmiWind":"Combat: Original Morrowind");
    }else if(row==CONTROL_SWAY){
        strcpy(line,Cvar_VariableValue("aw_fp_sway")==2?"Weapon sway: Morrowind stiff":"Weapon sway: AmiWind groove");
        if(AW_UIWidth(line)>LIST_W-4)strcpy(line,Cvar_VariableValue("aw_fp_sway")==2?"Sway: Morrowind stiff":"Sway: AmiWind groove");
    }else if(row==CONTROL_BLOCK)strcpy(line,Cvar_VariableValue("aw_combat_block")?"Blocking: Hold to block":"Blocking: Automatic");
    else strcpy(line,Cvar_VariableValue("aw_combat_dice")?"Dice rolls: On":"Dice rolls: Off");
}
static int controls_capture;
static int control_ready(int row){return !CONTROL_ACTION(row) || controls[row-CONTROL_FIRST].command!=NULL;}
static int control_keys(int action,int *keys){
    int key,n=0;
    if(!controls[action].command)return 0;
    for(key=0;key<256 && n<2;key++)
        if(keybindings[key] && !strcmp(keybindings[key],controls[action].command))keys[n++]=key;
    return n;
}
static void key_label(int key,char *out){
    const char *name;int i;
    if(key==K_UPARROW)name="Up";else if(key==K_DOWNARROW)name="Down";
    else if(key==K_LEFTARROW)name="Left";else if(key==K_RIGHTARROW)name="Right";
    else name=Key_KeynumToString(key);
    for(i=0;name[i] && i<15;i++){
        out[i]=name[i];
        if(i && out[i]>='A' && out[i]<='Z')out[i]+='a'-'A';
        if(!i && out[i]>='a' && out[i]<='z')out[i]-='a'-'A';
    }
    out[i]=0;
}
static void control_line(int action,char *line){
    int keys[2],n=control_keys(action,keys),i;char name[16];
    sprintf(line,"%s:",controls[action].name);
    if(!controls[action].command){
        if(controls[action].planned_keys){strcat(line," ");strcat(line,controls[action].planned_keys);}
        strcat(line," (planned)");return;
    }
    if(controls_capture && selection==action+CONTROL_FIRST){strcat(line," ?");return;}
    if(!n)strcat(line," -");
    for(i=0;i<n;i++){key_label(keys[i],name);strcat(line,i?", ":" ");strcat(line,name);}
}
static void control_clear(int action){int keys[2],n=control_keys(action,keys),i;for(i=0;i<n;i++)Key_SetBinding(keys[i],"");}
static void control_capture(int key){
    int keys[2],n,action=selection-CONTROL_FIRST;
    controls_capture=0;
    if(key==K_ESCAPE)return;
    if(key==K_BACKSPACE || key==K_DEL){control_clear(action);return;}
    if(key>='A' && key<='Z')key+='a'-'A';
    if(!controls[action].command)return;
    if(keybindings[key] && !strcmp(keybindings[key],controls[action].command))return;
    n=control_keys(action,keys);
    if(n>=2)control_clear(action);
    Key_SetBinding(key,(char *)controls[action].command);
}
/* The brightness panel stops at its ends so the selection never jumps back across it;
 * the Options rows stop the same way (rows_step). This also applies to wheel/W/S input
 * normalized below. */
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
static void option_step(int key,int rows){
    if(key==K_UPARROW){if(selection>0)selection--;}
    else if(selection<rows-1)selection++;
}
#endif
/* Options > Video > Extra RAM: aw_autoram (chim_world.c; saved in config.cfg). Automatic:
 * free Fast RAM beyond a margin becomes CHIM cache at the next start; Off: the
 * standard memory always. Takes effect at the next start. */
static void memory_toggle(void){Cvar_SetValue("aw_autoram",Cvar_VariableValue("aw_autoram")?0:1);}
/* Options > Video > Far detail: the far test (aw_cull, aw_fog.c; saved in config.cfg).
 * Full draws everything to the fog; the others leave out distant models
 * (docs/performance/FAR-TEST.md). Other aw_cull values (console) read Custom. */
static const int far_values[4]={1,3,4,6};
static const char *const far_names[4]={"Full","Light","Strong","Strong + small faces"};
/* The far test is aw_cull's low bits; the fog rule and whole-structure switches
 * above them (quakedef.h AW_CULL_*) stay as they are. */
static int far_index(void){int i,v=(int)Cvar_VariableValue("aw_cull")&AW_CULL_TEST;for(i=0;i<4;i++)if(far_values[i]==v)return i;return -1;}
static void far_step(int direction){int i=far_index();i=i<0?0:(i+direction+4)%4;Cvar_SetValue("aw_cull",far_values[i]|((int)Cvar_VariableValue("aw_cull")&~AW_CULL_TEST));}
static int front_height(void){int size=AW_UIFontSize();return size>=16?18:16;}
/* the rows' width (the box is wider by the bar): the widest label and 8 columns at each side, at least 96. With the bar
 * a label is centred on the box's centre (MENU-TEXT-LEFT-OF-TRIANGLE-77, title_layout), 6 columns right of the rows'
 * own centre, so the rows take 4 more for the widest label to end 2 columns before the bar, as the rows do; at every UI
 * font size of today the widest label is far under 96 - 20 and the box is the same. */
static int front_width(int bar){
    int i,w=96,n;
    for(i=0;i<FRONT_ROWS;i++){n=AW_UIWidth(front_items[i].name)+16+(bar?4:0);if(n>w)w=n;}
    return w;
}
/* TITLE-MENU-STYLE-SETTING-77: the title menu's parts are saved flags (config.cfg), and a style is a preset of them
 * (dbg ui titlemenu 1/2/3, aw_title_menu; Options > Prefs > Title menu). 1 is the box of every row with no scrollbar,
 * as before the list scrolled; 2 the scrolling box of four rows at the left (TITLE-MENU-SCROLL-LIST-77); 3, the
 * default, the same box centred and the version line in the console glyphs on a smaller dark rectangle. A flag set by
 * hand is a custom layout (dbg ui titlemenu says so). The drawing, the pointer, the wheel, the bar, the keys, dbg
 * menurows and dbg menu pick read one layout (title_layout), clamped so that no part leaves the screen or covers
 * another: the MiniWind header (when there is one), the box and the version line. */
cvar_t aw_title_box_place={"aw_title_box_place","1",true,false,1};          /* 0 left, 1 centre, 2 right */
cvar_t aw_title_box_bottom={"aw_title_box_bottom","192",true,false,192};    /* the rows' bottom line */
cvar_t aw_title_box_rows={"aw_title_box_rows","4",true,false,4};            /* the rows shown, 0 every row */
cvar_t aw_title_box_bar={"aw_title_box_bar","1",true,false,1};              /* 1 the scrollbar while rows are hidden */
cvar_t aw_title_version_place={"aw_title_version_place","0",true,false,0};  /* 0 lower right, 1 lower left, 2 upper right, 3 upper left */
cvar_t aw_title_version_font={"aw_title_version_font","1",true,false,1};    /* 0 the menus' font, 1 the console glyphs */
cvar_t aw_title_version_shown={"aw_title_version_shown","1",true,false,1};  /* 1 shown, 0 hidden */
#define TITLE_FLAGS 7
static cvar_t *const title_flags[TITLE_FLAGS]={&aw_title_box_place,&aw_title_box_bottom,&aw_title_box_rows,&aw_title_box_bar,
    &aw_title_version_place,&aw_title_version_font,&aw_title_version_shown};
static const short title_presets[3][TITLE_FLAGS]={
    {0,192,0,0,0,0,1},   /* 1: every row at the left, no scrollbar; the version line in the menus' font */
    {0,192,4,1,0,0,1},   /* 2: four rows at the left with the scrollbar */
    {1,192,4,1,0,1,1}};  /* 3, the default: the same box centred; the version line in the console glyphs */
static const short title_most[TITLE_FLAGS]={2,196,FRONT_ROWS,1,3,1,1};   /* each flag is read within 0 and this */
static int title_flag(int i){int v=(int)title_flags[i]->value;return v<0?0:v>title_most[i]?title_most[i]:v;}
/* the style whose preset the flags are, 0 when one was set by hand to another value (custom) */
static int title_style(void){
    int s,i;
    for(s=0;s<3;s++){for(i=0;i<TITLE_FLAGS && title_flags[i]->value==(float)title_presets[s][i];i++){}if(i==TITLE_FLAGS)return s+1;}
    return 0;
}
static void title_style_set(int style){int i;for(i=0;i<TITLE_FLAGS;i++)Cvar_SetValue(title_flags[i]->name,title_presets[style-1][i]);}
/* the MiniWind header's bottom line (header() below draws it), 0 when there is none */
static int header_lines(char lines[2][AW_MINIWIND_HEADER],int *h){
    *h=AW_UIFontSize();if(*h<10)*h=10;
    if(!AW_MiniwindActive() || !AW_Miniwind()->header[0])return -1;
    return AW_MenuHeaderLines(AW_Miniwind()->header,300,lines);
}
static int header_bottom(void){char lines[2][AW_MINIWIND_HEADER];int h,n=header_lines(lines,&h);return n<0?0:2+n*(h+4)+6;}
#define CONSOLE_ADVANCE 4   /* a console glyph's advance: 3 columns and a clear one, 5 rows (aw_console_glyphs.c) */
static const char title_version[]="AmiWind v" AMIWIND_VERSION;
/* MENU-TEXT-LEFT-OF-TRIANGLE-77: a label is centred in text_x, text_w, the inside of the box's frame, so on the box's
 * centre (style 3: the screen's, under the title art's triangle) whether the bar takes the right of the box or not.
 * Centred in the rows' own width it sat 6 columns left of the box's centre with the bar (the rows are 12 narrower than
 * the box: the bar's 10 columns and its 2 column gap). The rows' rectangle (the lit fill, the pointer, a click, dbg
 * menurows) and the bar are where they were. */
typedef struct{
    int x,y,w,h;                                    /* the box's frame */
    int rows_x,rows_y,rows_w,row_h,shown,bar,bar_x; /* the rows shown and the bar (bar 0: none drawn) */
    int text_x,text_w;                              /* the column each label is centred in */
    int ver_x,ver_y,ver_w,ver_h,ver_font,ver_shown; /* the version line's dark rectangle */
} title_layout_t;
static void title_layout(title_layout_t *l){
    int screen_w=(int)vid.width,screen_h=(int)vid.height;
    int top=header_bottom(),bottom=screen_h,rows,line,corner=title_flag(4),place=title_flag(0),width;
    l->ver_font=title_flag(5);l->ver_shown=title_flag(6);
    if(l->ver_font){l->ver_w=CONSOLE_ADVANCE*(int)strlen(title_version)-1+6;l->ver_h=9;}
    else{l->ver_w=AW_UIWidth(title_version)+8;l->ver_h=20;}   /* as the line was drawn before v0.0.77 */
    l->ver_x=corner&1?2:screen_w-l->ver_w-2;
    l->ver_y=corner&2?top+(l->ver_font?2:0):screen_h-l->ver_h-(l->ver_font?2:0);
    l->row_h=front_height();
    rows=title_flag(2);if(!rows)rows=FRONT_ROWS;
    l->bar=rows<FRONT_ROWS && title_flag(3);
    width=front_width(l->bar);
    l->w=width+(l->bar?FRONT_BAR_W:0);
    l->x=place==0?8:place==2?screen_w-8-l->w:(screen_w-l->w)/2;
    /* the version line in the box's columns: the box keeps below it (an upper corner) or above it (a lower one) */
    if(l->ver_shown && l->ver_x<l->x+l->w && l->x<l->ver_x+l->ver_w){
        if(corner&2)top=l->ver_y+l->ver_h;else bottom=l->ver_y;
    }
    line=title_flag(1);   /* the frame ends 4 lines below the rows, its top 4 above them */
    if(line+4>bottom)line=bottom-4;
    if(line-rows*l->row_h-4<top){
        line=top+4+rows*l->row_h;
        if(line+4>bottom){line=bottom-4;rows=(line-4-top)/l->row_h;if(rows<1)rows=1;}   /* (never on 320 by 200) */
    }
    l->shown=rows;l->rows_x=l->x+4;l->rows_y=line-rows*l->row_h;l->rows_w=width-8;
    l->y=l->rows_y-4;l->h=rows*l->row_h+8;l->bar_x=l->x+width-2;   /* the bar right of the rows, 4 inside the frame */
    l->text_x=l->x+4;l->text_w=l->w-8;   /* the frame's inside: a label on the box's centre (rows_x, rows_w with no bar) */
}
static int front_shown(void){title_layout_t l;title_layout(&l);return l.shown;}
/* dbg ui titlemenu [1/2/3] (aw_title_menu): sets a style's flags; with no argument, the style, every flag and where
 * the parts are drawn at the UI font of the moment */
static void title_menu_command(void){
    static const char *const styles[3]={"1, every row at the left, no scrollbar","2, four rows at the left with the scrollbar",
        "3, four rows centred, the version line in the console font (the default)"};
    static const char *const meaning[TITLE_FLAGS]={"0 left, 1 centre, 2 right","the rows' bottom line, 0 to 196",
        "the rows shown, 0 every row","1 the scrollbar while rows are hidden, 0 none",
        "0 lower right, 1 lower left, 2 upper right, 3 upper left","0 the menus' font, 1 the console font","1 shown, 0 hidden"};
    title_layout_t l;int i,style;const char *a;
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && ((a=Cmd_Argv(1))[0]<'1' || a[0]>'3' || a[1]))){
        Con_Printf("dbg ui titlemenu 1, 2 or 3; no argument: the style and its flags\n");return;
    }
    if(Cmd_Argc()==2)title_style_set(Cmd_Argv(1)[0]-'0');
    style=title_style();title_layout(&l);
    if(style)Con_Printf("Title menu: style %s\n",styles[style-1]);
    else Con_Printf("Title menu: custom (a flag set by hand; dbg ui titlemenu 3 sets the default)\n");
    for(i=0;i<TITLE_FLAGS;i++)Con_Printf("  %s %d (%s; style 3: %d)\n",title_flags[i]->name,(int)title_flags[i]->value,meaning[i],title_presets[2][i]);
    Con_Printf("  drawn: the box %d %d %d %d with %d of %d rows%s; the version line %s\n",l.x,l.y,l.w,l.h,l.shown,FRONT_ROWS,
               l.bar?" and the scrollbar":"",l.ver_shown?"shown":"hidden");
}
/* a row that can be selected and picked: one with an action, New game only with the game's data */
static int front_ready(int row){
    return front_items[row].action!=FRONT_NONE && (front_items[row].action!=FRONT_NEW || intro_available);
}
static int front_row_of(int action){int i;for(i=0;i<FRONT_ROWS;i++)if(front_items[i].action==action)return i;return 0;}
/* the window keeps the selected row in view (the keys, Options closed) */
static void front_view(void){
    int shown=front_shown();
    if(front_scroll>FRONT_ROWS-shown)front_scroll=FRONT_ROWS-shown;
    if(front_scroll<0)front_scroll=0;
    if(selection<front_scroll)front_scroll=selection;
    if(selection>=front_scroll+shown)front_scroll=selection-shown+1;
}
static void font_step(int direction){
    int sizes[4]={0,12,14,16},i,current=AW_UIFontSize();
    for(i=0;i<4;i++)if(sizes[i]==current)break;
    AW_UISetFontSize(sizes[(i+direction+4)%4]);
}
static int inside(int x,int y,int w,int h){return mouse_x>=x && mouse_x<x+w && mouse_y>=y && mouse_y<y+h;}
/* Only the linked duel owns the controls. The local debug Arena keeps the player's preference. */
static int pit_menu(void){
#ifdef AW_PIT_LINK
    extern int AW_PitOwnsInput(void);
    return AW_PitOwnsInput();
#else
    return 0;
#endif
}
/* A match can finish with the menu up. Keep Leave Arena tied to the captured session until it returns. */
#define CONFIRM_LEAVE_PIT 4
static const char *pit_notice;
static int pit_playing(void){
#ifdef AW_PIT_LINK
    extern int AW_PitPlaying(void);
    return AW_PitPlaying();
#else
    return 0;
#endif
}
static const char *pit_blocked(int row){
    if(!pit_menu())return NULL;
    switch(row){
    case 1:return "Starting a new game is disabled in the Vivec Arena mode.";
    case 2:return "Saving is disabled in the Vivec Arena mode.";
    case 3:return "Loading is disabled in the Vivec Arena mode.";
    default:return NULL;
    }
}
static int enabled(int row){if(pit_blocked(row))return 0;return row==3 || (row==2 && AW_SaveAllowed()) || row==0 || (row==1 && intro_available) || (row>=PAUSE_OPTIONS && row<PAUSE_ROWS);}
/* MENU-PALETTE-RED-CAST-68: the title menu is the menu with no game behind it (as game_menu below), so the screens of a
 * running game (the inventory, the map, the journal, stats, magic, wait: aw_worldui.c and aw_wait.c open them as key_menu
 * modals without game_menu) are never the title. While this read only the flag, a game started from the title by a console
 * command (dbg aw hors 0, a typed map) kept it until Escape, and aw_ui.c AW_UIMenuPalette showed those screens through the
 * title art's own palette (gfx/menu.awb): only the UI's own entries are shared with the game palette, so the icons, the
 * paper doll and the map took the art's orange-brown colours. */
int AW_MenuFrontEnd(void){return frontend && !sv.active && !graphics && !confirming && !credits && !extras && key_dest==key_menu;}
/* Photo mode is offered from the pause menu's Options, not the title screen. */
static int photo_ready(void){return !frontend && !pit_menu() && AW_PhotoModeAvailable();}

/* ---- Options pages ---- */
static void close_menu(void);
static int tab_rows(int t){return t==TAB_PREFS?(additional?1:PREFS_ROWS):t==TAB_AUDIO?AUDIO_ROWS:t==TAB_CONTROLS?CONTROL_ROWS:VIDEO_ROWS;}
static int row_id(int row){return tab==TAB_PREFS?prefs_rows[row]:video_rows[row];}
static int row_active(int row){
    if(tab==TAB_PREFS && row_id(row)==ROW_BEST)return !pit_menu();
    if(tab==TAB_CONTROLS)return control_ready(row);
    if(tab==TAB_VIDEO && row_id(row)==ROW_BUFFER)return AW_CellChangeMethod()==2;
    if(tab==TAB_VIDEO && row_id(row)==ROW_PHOTO)return photo_ready();
    if(tab==TAB_VIDEO && row_id(row)==ROW_FOG)return !AW_DrawDistanceAuto();   /* by hand only with Auto off */
    return 1;
}
static void keep_visible(void){
    if(selection<graphics_top)graphics_top=selection;
    if(selection>=graphics_top+VISIBLE)graphics_top=selection-VISIBLE+1;
}
static void set_tab(int t){
    additional=0;tab=(t+TABS)%TABS;selection=graphics_top=0;audio_drag=sens_drag=controls_capture=0;
}
/* OPTIONS-SAVED-ON-CLOSE-73: config.cfg was written only at Quit (Host_Shutdown, host.c), so a reset or a closed
 * emulator lost every Options change of the session. The window takes a fingerprint of what config.cfg saves (every
 * archived cvar's value and text, every key binding) when it opens, and writes the configuration when it closes with a
 * different one: one write per close that changed something, none otherwise. Not in photo mode: its own settings
 * (crosshair, fog, HUD) stand in until it ends and are put back before a write (AW_PhotoConfigRestore). */
void Host_WriteConfiguration(void);   /* host.c */
static unsigned settings_seen;
static unsigned settings_text(unsigned h,const char *s){while(s && *s)h=h*33u^(unsigned char)*s++;return h*33u+1u;}
static unsigned settings_print(void){
    unsigned h=5381u,bits;cvar_t *v;int k;
    for(v=cvar_vars;v;v=v->next)if(v->archive){memcpy(&bits,&v->value,sizeof bits);h=settings_text(h^bits,v->string);}
    for(k=0;k<256;k++)h=settings_text(h^(unsigned)k,keybindings[k]);
    return h;
}
/* changed since settings_seen was taken: written now */
static void settings_save(void){
    if(!AW_PhotoModeActive() && settings_print()!=settings_seen){
        Host_WriteConfiguration();Con_DPrintf("Menu: changed settings saved to config.cfg\n");
    }
}
static void options_open(void){
    additional=0;graphics=1;focus=FOCUS_TABS;selection=graphics_top=0;mouse_x=160;mouse_y=100;settings_seen=settings_print();
}
static void options_close(void){
    brightness_reset();
    graphics=fog_slider=audio_drag=sens_drag=controls_capture=scroll_drag=0;mouse_visible=0;
    if(frontend){selection=front_row_of(FRONT_OPTIONS);front_view();}else selection=PAUSE_OPTIONS;
    settings_save();
}
/* The extra page stays inside Options. Only the outer Back saves a changed config. */
static void options_back(void){
    if(!additional){options_close();return;}
    additional=0;focus=FOCUS_ROWS;selection=PREFS_ROWS-1;keep_visible();
}
static int duel_page(void){return extras==EXTRAS_DUEL && !extras_notice;}   /* the picture is what the menu shows */
static int fullscreen(void){return key_dest==key_menu && (graphics || duel_page()) && !AW_SaveMenuActive();}
/* Up/Down on the page's rows: planned controls are skipped; past the ends the
 * focus moves to the tab row (up) or Back (down) and stays there. */
static void rows_step(int key){
    int row=selection,n=tab_rows(tab);
    if(key==K_UPARROW){
        do row--;while(row>=0 && !control_ready(row) && tab==TAB_CONTROLS);
        if(row<0){focus=FOCUS_TABS;return;}
    }else{
        do row++;while(row<n && !control_ready(row) && tab==TAB_CONTROLS);
        if(row>=n){focus=FOCUS_BACK;return;}
    }
    selection=row;keep_visible();
}
static void prefs_video_change(int id,int direction,int enter){
    int photo;
    switch(id){
    case ROW_CROSSHAIR:AW_CrosshairSet(!AW_CrosshairShown());break;
    case ROW_COLOUR:AW_CrosshairStyleSet(0,AW_CrosshairStyle(0)+direction);break;
    case ROW_SHAPE:AW_CrosshairStyleSet(1,AW_CrosshairStyle(1)+direction);break;
    case ROW_CURSOR:AW_UICursorTypeSet(3-AW_UICursorType());break;
    case ROW_FRAME:AW_UIFrameToggle();break;
    case ROW_FONT:font_step(direction);break;
    case ROW_VOICE:AW_UIVoiceNamesToggle();break;
    case ROW_DIALOGUE:AW_UIDialogueCycle(direction);break;
    case ROW_TEXTBOX:AW_UITextBoxTypeSet(3-AW_UITextBoxType());break;   /* SUBTITLE-BOX-HIDES-STATS-63 */
    case ROW_TOPICS:AW_DialTopicColoursToggle();break;
    case ROW_AIMED:AW_SceneUIOption(0,direction);break;
    case ROW_NPC:AW_SceneUIOption(1,direction);break;
    case ROW_OBJECTS:AW_SceneUIOption(2,direction);break;
    case ROW_LABELS:AW_SceneUIOption(3,1);break;   /* two settings: any key switches (INFO-BOX-TEXT-CUT-62) */
    case ROW_BEST:
        if(!pit_menu())Cvar_SetValue("aw_combat_best_attack",Cvar_VariableValue("aw_combat_best_attack")?0:1);
        break;
    case ROW_PLANTS:Cvar_SetValue("aw_plant_pick",Cvar_VariableValue("aw_plant_pick")?0:1);break;
    case ROW_ALCHEMY:Cvar_SetValue("aw_alchemy_layout",Cvar_VariableValue("aw_alchemy_layout")?0:1);break;
    case ROW_AUTOSAVE:if(enter)AW_SetAutosaveCount((AW_AutosaveCount()+1)%17);else AW_SetAutosaveCount(AW_AutosaveCount()+direction);break;
    case ROW_DIFFICULTY:{
        int d=(int)Cvar_VariableValue("aw_difficulty");
        d=enter?0:d+direction*(keydown[K_SHIFT]?1:10);
        Cvar_SetValue("aw_difficulty",(float)(d<-100?-100:d>100?100:d));
        break;}
    case ROW_STREAM:{int l=Con_StreamLevel()-direction;Con_StreamSet(l<0?2:l>2?0:l);break;}
    case ROW_TITLE:{int s=title_style();title_style_set(s?(s-1+direction+3)%3+1:3);break;}   /* a custom layout: 3 */
    case ROW_FOG:
        if(AW_DrawDistanceAuto())break;   /* greyed: the region's own default while Auto is on */
        if(enter){fog_slider=1;fog_drag=fog_typing=0;fog_typed[0]=0;fog_before=fog_value();}
        else AW_SetDrawDistance(AW_DrawDistance()+direction*(keydown[K_SHIFT]?1:10));
        break;
    case ROW_FOG_AUTO:AW_SetDrawDistanceAuto(!AW_DrawDistanceAuto());break;
    case ROW_ROOMFOG:Cvar_SetValue("aw_fog_large_rooms",Cvar_VariableValue("aw_fog_large_rooms")?0:1);break;
    case ROW_FOG_INDOORS:{
        int d=(int)Cvar_VariableValue("aw_fog_distance_interior");
        if(enter)d=d<150?150:d<300?300:d<540?540:d<1000?1000:150;
        else d+=direction*(keydown[K_SHIFT]?1:10);
        Cvar_SetValue("aw_fog_distance_interior",(float)(d<FOG_MIN?FOG_MIN:d>FOG_INDOORS_MAX?FOG_INDOORS_MAX:d));
        break;}
    case ROW_FAR:far_step(direction);break;
    case ROW_FOG_ROWS:Cvar_SetValue("aw_fog_rows",Cvar_VariableValue("aw_fog_rows")?0:1);break;
    case ROW_CACHE_PEEK:Cvar_SetValue("aw_cache_peek",Cvar_VariableValue("aw_cache_peek")?0:1);break;
    case ROW_TREES:Cvar_SetValue("aw_tree_crowns",(float)(((int)Cvar_VariableValue("aw_tree_crowns")+(direction<0?2:1))%3));break;
    /* Photo mode needs the running game; the menu closes first so the
     * notice and then the clean frames follow at once. */
    case ROW_PHOTO:if(enter && photo_ready()){photo=!AW_PhotoModeActive();options_close();close_menu();AW_PhotoModeSet(photo);}break;
    case ROW_AREA:AW_RegionLoadingToggle();break;
    case ROW_METHOD:AW_StreamOption(0,1);break;
    case ROW_BUFFER:if(AW_CellChangeMethod()==2)AW_StreamOption(1,direction);break;
    case ROW_ADDITIONAL:
        if(enter || direction>0){additional=1;selection=graphics_top=scroll_drag=0;focus=FOCUS_ROWS;}
        break;
    case ROW_MEMORY:memory_toggle();break;
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    case ROW_GRAPHICS:brightness_options=1;brightness_drag=0;selection=0;break;
#endif
    }
}
static void row_key(int key){
    int direction=key==K_LEFTARROW?-1:key==K_RIGHTARROW?1:0,enter=key==K_ENTER || key==K_MOUSE1;
    if(additional){
        if(direction || enter)Cvar_SetValue("aw_stolenhint",!Cvar_VariableValue("aw_stolenhint"));
        return;
    }
    if(tab==TAB_AUDIO){
        if(selection==AUDIO_STEPS){if(direction || enter)steps_toggle();return;}
        if(selection==AUDIO_CLICK){if(direction || enter)click_toggle();return;}
        if(direction)audio_set(selection,audio_percent(selection)+direction*(keydown[K_SHIFT]?1:5));
        if(key==K_HOME || key==K_END)audio_set(selection,key==K_HOME?0:100);
        if(key==K_MOUSE1 && mouse_x>=AUDIO_X-4 && mouse_x<=AUDIO_X+AUDIO_W+4){audio_drag=selection+1;audio_pointer(selection);}
        return;
    }
    if(tab==TAB_CONTROLS){
        if(selection==CONTROL_SENS){
            if(direction)sens_step(direction);
            if(key==K_HOME || key==K_END)AW_SensitivitySetTenths(key==K_HOME?AW_SENSITIVITY_MENU_MIN:AW_SENSITIVITY_MENU_MAX);
            if(key==K_MOUSE1 && mouse_x>=SENS_X-4 && mouse_x<=SENS_X+SENS_W+4){sens_drag=1;sens_pointer();}
        }else if(selection==CONTROL_INVERT){if(direction || enter)invert_toggle();}
        else if(CONTROL_ACTION(selection)){
            if(key==K_BACKSPACE || key==K_DEL)control_clear(selection-CONTROL_FIRST);
            else if(enter && control_ready(selection)){controls_capture=1;mouse_visible=0;}
        }else if(CONTROL_COMBAT(selection)){if(direction || enter)combat_toggle(selection,direction);}
        else if(selection==CONTROL_RESET && enter)Cbuf_AddText("exec keymaps-default.cfg\n");
        return;
    }
    if(direction || enter)prefs_video_change(row_id(selection),direction?direction:1,enter);
}
/* What the pointer is over on the Options page: 0 nothing, 1 a tab, 2 a row, 3 Back. */
static int options_hit(int *index){
    int i,n=tab_rows(tab);
    for(i=0;i<TABS;i++)if(inside(TAB_X+i*TAB_STEP,TAB_Y,TAB_W,TAB_H)){*index=i;return 1;}
    if(inside(BACK_X,BACK_Y,BACK_W,BACK_H))return 3;
    if(additional){*index=0;return inside(LIST_X,QOL_Y,LIST_W,ROW_H)?2:0;}
    if(tab==TAB_AUDIO){for(i=0;i<AUDIO_ROWS;i++)if(inside(LIST_X,audio_row_y(i),LIST_W,audio_row_h(i))){*index=i;return 2;}return 0;}
    for(i=0;i<VISIBLE && graphics_top+i<n;i++)if(inside(LIST_X,LIST_Y+i*ROW_H,LIST_W,ROW_H)){*index=graphics_top+i;return 2;}
    return 0;
}
static void options_key(int key){
    int index=0,hit,row;
    if(key==K_ESCAPE){options_back();return;}
    if(key==K_MOUSE1){
        if(!additional && tab!=TAB_AUDIO){
            row=AW_UIScrollHit(mouse_x,mouse_y,SCROLL_X,LIST_Y,VISIBLE*ROW_H,tab_rows(tab),VISIBLE,graphics_top);
            if(row>=0){graphics_top=row;selection=row;focus=FOCUS_ROWS;scroll_drag=mouse_y>=LIST_Y+10 && mouse_y<LIST_Y+VISIBLE*ROW_H-10;return;}
        }
        hit=options_hit(&index);
        if(hit==1){if(index!=tab || additional)set_tab(index);focus=FOCUS_TABS;return;}
        if(hit==3){options_back();return;}
        if(hit!=2)return;
        focus=FOCUS_ROWS;selection=index;
    }else mouse_visible=0;
    if(focus==FOCUS_TABS){
        if(key==K_LEFTARROW || key==K_RIGHTARROW)set_tab(tab+(key==K_LEFTARROW?-1:1));
        else if(key==K_DOWNARROW || key==K_TAB || key==K_ENTER){focus=FOCUS_ROWS;selection=graphics_top=0;}
        return;
    }
    if(focus==FOCUS_BACK){
        if(key==K_UPARROW){
            focus=FOCUS_ROWS;selection=tab_rows(tab)-1;
            while(selection>0 && !control_ready(selection) && tab==TAB_CONTROLS)selection--;
            keep_visible();
        }else if(key==K_ENTER)options_back();
        return;
    }
    if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){audio_drag=sens_drag=0;rows_step(key==K_UPARROW?K_UPARROW:K_DOWNARROW);return;}
    row_key(key);
}
/* the pages gone, a speed changed on Setup saved (also when the menu is closed over the page) */
static void extras_end(void){
    if(extras==EXTRAS_SETUP)settings_save();
    extras=EXTRAS_CLOSED;extras_notice=NULL;AW_ArenaPageClose();
}
static void close_menu(void){
    if(frontend)return;
    pit_notice=NULL;extras_end();
    brightness_reset();
    confirming=credits=scene_picker=graphics=fog_slider=audio_drag=sens_drag=controls_capture=menu_up=0;key_dest=key_game;
    IN_AWClearButtons();
}
void M_Menu_Main_f(void){
    FILE *f=NULL;pit_notice=NULL;extras_end();intro_available=COM_FOpenFile("intro/chargenname1.txt",&f)>0 && f!=NULL;if(f)fclose(f);
    brightness_reset();
    IN_AWClearButtons();key_dest=key_menu;selection=confirming=credits=scene_picker=graphics=fog_slider=audio_drag=sens_drag=controls_capture=mouse_visible=graphics_top=scroll_drag=front_scroll=0;
    mouse_x=160;mouse_y=ROW_Y+ROW_H/2;menu_up=1;
    menu_texts();   /* the game's own labels and questions (read at the first opening only, never in a frame) */
}
/* MENU-TITLE-AFTER-CONSOLE-START-68: the title menu (frontend) is the menu with no game behind it; only its own New Game
 * and Load cleared the flag, so a game started from it by a console command (dbg aw hors 0, a typed map, the quick
 * start) kept it, and Escape in play opened the title menu over the running game, which Escape could not close. Opened
 * from play (Escape, togglemenu, menu_main) while a game runs, the menu is the in-game one. */
static void game_menu(void){if(sv.active)frontend=0;M_Menu_Main_f();}
void M_ToggleMenu_f(void){if(key_dest==key_menu)close_menu();else game_menu();}
static void confirm(int action){
    confirmation_return=selection;confirming=action;selection=action==3;
    mouse_visible=0;mouse_x=selection?219:100;mouse_y=144;
}
static void cancel_confirmation(void){confirming=0;selection=confirmation_return;mouse_visible=0;}
void M_Menu_Quit_f(void){M_Menu_Main_f();confirm(1);}
static void main_menu(void){if(pit_menu()){game_menu();return;}frontend=1;M_Menu_Main_f();AW_MusicTitleAfter(.5);}
static void scene_menu(void){
    int i,size;char path[48];
    if(!sv.active || Cmd_Argc()!=1){Con_Printf("Use dbg scene change during play.\n");return;}
    for(i=0;i<AW_MAP_COUNT;i++){size=AW_SceneMapSize(AW_MapName(i),path,sizeof(path));scene_available[i]=size>=124;}
    brightness_reset();extras_end();
    picker_return=key_dest;IN_AWClearButtons();key_dest=key_menu;
    scene_picker=1;graphics=fog_slider=audio_drag=sens_drag=controls_capture=confirming=mouse_visible=0;selection=AW_MAP_COUNT;scene_top=0;
    for(i=0;i<AW_MAP_COUNT;i++)if(scene_available[i]){selection=i;break;}
    mouse_x=160;mouse_y=65+selection*24+12;
}
static void menu_script_given(int tag);
void M_Init(void){
    Cmd_AddCommand("aw_main_menu",main_menu);Cmd_AddCommand("togglemenu",M_ToggleMenu_f);
    Cmd_AddCommand("menu_main",game_menu);Cmd_AddCommand("menu_quit",M_Menu_Quit_f);
    Cmd_AddCommand("aw_scene_menu",scene_menu);
    /* TITLE-MENU-STYLE-SETTING-77: the title menu's flags (title_flags) */
    Cvar_RegisterVariable(&aw_title_box_place);Cvar_RegisterVariable(&aw_title_box_bottom);Cvar_RegisterVariable(&aw_title_box_rows);
    Cvar_RegisterVariable(&aw_title_box_bar);Cvar_RegisterVariable(&aw_title_version_place);
    Cvar_RegisterVariable(&aw_title_version_font);Cvar_RegisterVariable(&aw_title_version_shown);
    Cmd_AddCommand("aw_title_menu",title_menu_command);
    aw_menu_fullscreen=fullscreen;aw_picture_palette=AW_ArenaPagePalette;
    AW_ScriptOnDone(AW_SI_MENU,menu_script_given);   /* dbg menu pick and dbg exitmenu at dbg menudelay's pace */
}
/* the line a page's row is drawn at: one under another, but Setup's text stands between the speed and the last two */
static int extras_row_y(int row){return extras_pages[extras].top+row*ROW_H+(extras==EXTRAS_SETUP && row?75:0);}
static void extras_place(int row,int *x,int *y,int *w,int *h){
    if(extras==EXTRAS_DUEL){AW_ArenaPageButton(row,x,y,w,h);return;}
    *x=44;*y=extras_row_y(row);*w=232;*h=ROW_H;
}
static int mouse_row(void){
    int i;
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    if(brightness_options){if(inside(36,34,248,55))return 0;if(inside(36,91,248,55))return 1;if(inside(222,165,86,25))return 2;return -1;}
#endif
    if(extras==EXTRAS_DUEL)return AW_ArenaPageHit(mouse_x,mouse_y);
    if(extras){
        for(i=0;i<extras_pages[extras].count;i++)if(inside(44,extras_row_y(i),232,ROW_H))return i;
        return -1;
    }
    if(confirming || credits==1){if(inside(48,132,106,25))return 0;if(inside(166,132,106,25))return 1;return -1;}
    if(scene_picker){for(i=0;i<6 && scene_top+i<=AW_MAP_COUNT;i++)if(inside(44,55+i*19,230,19))return scene_top+i;return -1;}
    if(frontend){
        title_layout_t l;title_layout(&l);
        for(i=0;i<l.shown;i++)if(inside(l.rows_x,l.rows_y+i*l.row_h,l.rows_w,l.row_h))return front_scroll+i;
        return -1;
    }
    for(i=0;i<PAUSE_ROWS;i++)if(inside(44,ROW_Y+i*PAUSE_ROW_H,232,PAUSE_ROW_H))return i;
    return -1;
}
/* TITLE-MENU-SCROLL-LIST-77: the title menu's list takes the wheel and its scrollbar (not under Options, a question or
 * the scene picker) */
static int front_list(void){return frontend && !graphics && !confirming && !scene_picker && !credits && !extras;}
/* the wheel and the bar move the window, never past its ends (no wrap); the selection is the row now under a shown
 * pointer, else the nearest row in view; never a row that cannot be picked (Extras, New game without the game's data):
 * then the nearest one in view that can, or the selection stays where it was */
static void front_scroll_to(int first){
    int row,i,shown=front_shown();
    if(first>FRONT_ROWS-shown)first=FRONT_ROWS-shown;
    if(first<0)first=0;
    front_scroll=first;
    if(mouse_visible && (row=mouse_row())>=0 && front_ready(row)){selection=row;return;}
    row=selection<first?first:selection>=first+shown?first+shown-1:selection;
    for(i=0;i<shown;i++){
        if(row-i>=first && front_ready(row-i)){selection=row-i;return;}
        if(row+i<first+shown && front_ready(row+i)){selection=row+i;return;}
    }
}
/* the bar's arrow, rail or thumb under X Y (-1: none, or no bar drawn) */
static int front_bar_hit(int x,int y){
    title_layout_t l;title_layout(&l);
    if(!l.bar)return -1;
    return AW_UIScrollHit(x,y,l.bar_x,l.rows_y,l.shown*l.row_h,FRONT_ROWS,l.shown,front_scroll);
}
/* AMIWIND-CREDITS-PAGE-77: the choice is drawn as the title's questions are (its two buttons where theirs are); the pages
 * as Options is, edge to edge: a tab per page, one framed group with the page's rows and the menus' scrollbar, the help
 * line and Back. A page line is wrapped at its spaces to the group's width in the menu font of the moment (aw_ui.c
 * AW_UILine: a longer word splits, nothing is cut), each row centred, an empty line an empty row; the rows are worked out
 * from the text each time (a font change applies at once), never kept. */
#define CREDITS_TAB_W 150
#define CREDITS_TAB_STEP 154
#define CREDITS_TEXT_X (LIST_X+2)
#define CREDITS_TEXT_W (LIST_W-4)
#define CREDITS_ROW 128   /* one wrapped row's bytes */
static int credits_row_h(void){return front_height();}
static int credits_shown(void){return (GROUP_H-12)/credits_row_h();}
static int credits_bar_h(void){return credits_shown()*credits_row_h();}
static int credits_rows(int page){
    const char *p=credits_body(page);char row[CREDITS_ROW];int n=0;
    while(*p){p=AW_UILine(p,CREDITS_TEXT_W,row,sizeof(row));n++;}
    return n;
}
static void credits_scroll(int top){
    int last=credits_rows(credits_page)-credits_shown();
    if(top>last)top=last;
    if(top<0)top=0;
    credits_top=top;
}
static void credits_open(void){credits_load();credits=1;selection=0;scroll_drag=0;mouse_visible=0;mouse_x=100;mouse_y=144;}
/* back from the pages: the choice, AmiWind lit and the pointer on it */
static void credits_choice(void){credits=1;selection=1;scroll_drag=0;mouse_visible=0;mouse_x=219;mouse_y=144;}
/* Escape on the choice: the title menu, Credits selected and in view */
static void credits_close(void){credits=scroll_drag=0;mouse_visible=0;selection=front_row_of(FRONT_CREDITS);front_view();}
static void credits_show(int page){credits=2;credits_page=page;credits_top=0;scroll_drag=0;}
static int credits_tab_hit(void){
    int i;
    for(i=0;i<credits_pages();i++)if(inside(TAB_X+i*CREDITS_TAB_STEP,TAB_Y,CREDITS_TAB_W,TAB_H))return i;
    return -1;
}
static int credits_bar_hit(int x,int y){
    return AW_UIScrollHit(x,y,SCROLL_X,LIST_Y,credits_bar_h(),credits_rows(credits_page),credits_shown(),credits_top);
}
/* the choice: Left/Right/Tab between the buttons, Enter or a click picks, Escape goes back to the title menu. The pages:
 * Up/Down (and the wheel) a row, PgUp/PgDn a page, Home/End the ends, Left/Right/Tab the other page, the bar's arrows,
 * rail and thumb as everywhere, a tab picks its page; Escape, Enter or Back the choice. Never past an end. */
static void credits_key(int key){
    int row;
    if(credits==1){
        if(key!=K_MOUSE1)mouse_visible=0;
        if(key==K_ESCAPE || key==K_BACKSPACE){credits_close();return;}
        if(key==K_LEFTARROW || key==K_RIGHTARROW || key==K_TAB)selection=1-selection;
        if(key==K_MOUSE1){if((row=mouse_row())<0)return;selection=row;}
        if(key==K_ENTER || key==K_MOUSE1){
            if(selection){credits_show(0);return;}
            IN_AWClearButtons();Cbuf_AddText("aw_title_credits\n");   /* the video; the choice is there again after it */
        }
        return;
    }
    if(key==K_MOUSE1){
        if((row=credits_bar_hit(mouse_x,mouse_y))>=0){
            credits_scroll(row);scroll_drag=mouse_y>=LIST_Y+10 && mouse_y<LIST_Y+credits_bar_h()-10;return;
        }
        if((row=credits_tab_hit())>=0){credits_show(row);return;}
        if(inside(BACK_X,BACK_Y,BACK_W,BACK_H))credits_choice();
        return;
    }
    mouse_visible=0;
    if(key==K_ESCAPE || key==K_BACKSPACE || key==K_ENTER)credits_choice();
    else if(key==K_UPARROW || key==K_DOWNARROW)credits_scroll(credits_top+(key==K_UPARROW?-1:1));
    else if(key==K_PGUP || key==K_PGDN)credits_scroll(credits_top+(key==K_PGUP?1-credits_shown():credits_shown()-1));
    else if(key==K_HOME || key==K_END)credits_scroll(key==K_HOME?0:credits_rows(credits_page));
    else if(key==K_LEFTARROW || key==K_RIGHTARROW || key==K_TAB)
        credits_show((credits_page+(key==K_LEFTARROW?credits_pages()-1:1))%credits_pages());
}
/* the serial speed (aw_arena_baud): the two for play, one step either way; 9600, typed for debugging, steps to 38400 */
static int extras_speed(void){
#ifdef AW_PIT_LINK
    return AW_PitBaud();
#else
    return 38400;
#endif
}
static void extras_speed_step(void){
#ifdef AW_PIT_LINK
    Cvar_SetValue(AW_PIT_BAUD_NAME,extras_speed()==38400?19200:38400);
#endif
}
/* a row the keys and the pointer can take: not TCP/IP, and not the speed while a duel owns the port */
static int extras_ready(int row){
    int id=extras_pages[extras].rows[row];
    return id!=EX_TCPIP && id!=EX_TCPIP_LINK && (id!=EX_SPEED || !pit_menu());
}
static int extras_next(int row,int down){
    int n=extras_pages[extras].count;
    do{row=(row+(down?1:n-1))%n;}while(!extras_ready(row));
    return row;
}
/* PAGE with the row ID selected (the next one below it when that cannot be), the pointer on it and hidden. The Duel page
 * without its picture is the page before it. */
static void extras_show(int page,int id){
    int i,x,y,w,h;
    if(page!=EXTRAS_DUEL)AW_ArenaPageClose();
    else if(!AW_ArenaPageOpen())page=EXTRAS_ARENA;
    if(extras==EXTRAS_SETUP && page!=EXTRAS_SETUP)settings_save();
    if(page==EXTRAS_SETUP && extras!=EXTRAS_SETUP)settings_seen=settings_print();
    extras=page;extras_notice=NULL;selection=0;
    for(i=0;i<extras_pages[page].count;i++)if(extras_pages[page].rows[i]==id)selection=i;
    if(!extras_ready(selection))selection=extras_next(selection,1);
    extras_place(selection,&x,&y,&w,&h);
    mouse_visible=scroll_drag=0;mouse_x=x+w/2;mouse_y=y+h/2;
}
static void extras_leave(void){   /* the pages gone: the menu they were opened from, Extras selected */
    extras_end();mouse_visible=0;
    if(frontend){selection=front_row_of(FRONT_EXTRAS);front_view();}else selection=PAUSE_EXTRAS;
}
static void extras_up(void){
    if(extras==EXTRAS_SETUP){extras_show(setup_from,EX_SETUP);return;}
    if(extras==EXTRAS_DUEL){extras_show(EXTRAS_ARENA,duel_from);return;}
    if(extras==EXTRAS_ARENA){extras_show(EXTRAS_MAIN,EX_ARENA);return;}
    extras_leave();
}
/* A map change that runs through the command buffer (changelevel, restart, a load) leaves the keys with the menu, and no
 * frame of the menu is drawn until the new map stands: the Duel page's memory would be held through the load. */
void AW_MenuArenaLeave(int loading){
    if(extras==EXTRAS_DUEL)extras_leave();
    extras_notice=NULL;   /* a reason of the game that goes */
    if(loading)AW_ArenaPageCovered();
}
static void extras_pick(int id){
    switch(id){
    case EX_ARENA:extras_show(EXTRAS_ARENA,EX_PRACTICE);break;
    case EX_SETUP:setup_from=extras;extras_show(EXTRAS_SETUP,EX_SPEED);break;
    case EX_SPEED:extras_speed_step();break;
    case EX_BACK:extras_up();break;
    case EX_PRACTICE:case EX_HOST:case EX_JOIN:
        IN_AWClearButtons();
        if(id!=EX_PRACTICE && extras==EXTRAS_ARENA && !pit_menu() && AW_ArenaPageOpen()){
            duel_from=id;extras_show(EXTRAS_DUEL,id);break;
        }
        if((extras_notice=AW_ArenaRefusal(id!=EX_PRACTICE))!=NULL)return;
        extras_asked=extras_last=id;extras_from=extras;frontend=0;close_menu();   /* the warning's box and the fight need play's keys */
        Cbuf_AddText(id==EX_PRACTICE?"aw_arenapit\n":id==EX_HOST?"aw_pit host\n":"aw_pit join\n");
        break;
    }
}
/* Up, Down and Tab move (the wheel too), past the greyed rows and round the ends; Left, Right and Enter change the speed;
 * Enter or a click picks; Escape is Back */
static void extras_key(int key){
    int row;
    if(extras_notice){
        if(key==K_ESCAPE || key==K_ENTER || key==K_BACKSPACE || (key==K_MOUSE1 && inside(120,132,80,24))){
            extras_notice=NULL;mouse_visible=0;IN_AWClearButtons();
        }
        return;
    }
    if(key==K_MOUSE1){
        if((row=mouse_row())<0 || !extras_ready(row))return;   /* a greyed row: nothing */
        selection=row;
    }else mouse_visible=0;
    if(!extras_ready(selection))selection=extras_next(selection,1);   /* a duel began under Setup's speed row */
    row=extras_pages[extras].rows[selection];
    if(key==K_ESCAPE || key==K_BACKSPACE)extras_up();
    else if(extras==EXTRAS_DUEL && (key==K_UPARROW || key==K_DOWNARROW || key==K_LEFTARROW || key==K_RIGHTARROW || key==K_TAB))
        selection=AW_ArenaPageMove(selection,key);
    else if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB)selection=extras_next(selection,key!=K_UPARROW);
    else if((key==K_LEFTARROW || key==K_RIGHTARROW) && row==EX_SPEED)extras_speed_step();
    else if(key==K_ENTER || key==K_MOUSE1)extras_pick(row);
}
int AW_MenuArenaAsked(void){int asked=extras_asked>=0;extras_asked=-1;return asked;}
void AW_MenuArenaReturn(const char *why){
    if(!sv.active || key_dest!=key_game)return;   /* something else has the keys: the console has its line */
    game_menu();extras_show(extras_from,extras_last);extras_notice=why;
}
static void front_pick(int row){
    switch(front_items[row].action){
    case FRONT_NEW:if(intro_available)confirm(3);break;
    case FRONT_LOAD:AW_SaveMenuOpen(1);break;
    case FRONT_OPTIONS:options_open();break;
    case FRONT_CREDITS:credits_open();break;
    case FRONT_EXTRAS:extras_show(EXTRAS_MAIN,EX_ARENA);break;
    case FRONT_EXIT:confirm(1);break;
    }
}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box (aw_scene.c) has the menus' pointer, this one, never one of its own:
 * where it is (1 when shown since its last move), and where the box's opening puts it (the conversation's pointer) */
int AW_TravelBoxUp(void);   /* aw_scene.c: the travel box is drawn */
int AW_MenuPointer(int *x,int *y);
int AW_MenuPointer(int *x,int *y){*x=mouse_x;*y=mouse_y;return mouse_visible;}
void AW_MenuPointerPlace(int x,int y);
void AW_MenuPointerPlace(int x,int y){mouse_x=x<0?0:x>319?319:x;mouse_y=y<0?0:y>199?199:y;}
void AW_MenuMouse(int dx,int dy){
    int row,index=0;if(key_dest!=key_menu || (!dx && !dy))return;
    mouse_visible=1;mouse_x+=dx;mouse_y+=dy;
    if(mouse_x<0)mouse_x=0;
    if(mouse_x>319)mouse_x=319;
    if(mouse_y<0)mouse_y=0;
    if(mouse_y>199)mouse_y=199;
    /* over the travel box the move is the box's pointer alone (its rows light up under it, aw_scene.c travel_hover):
     * the menu under the box, not drawn, keeps its row */
    if(AW_TravelBoxUp() || pit_notice)return;
    if(extras_notice)return;
    if(!keydown[K_MOUSE1])scroll_drag=audio_drag=sens_drag=fog_drag=0;
    if(fog_slider){if(fog_drag)fog_pointer();return;}
    /* the credits pages: the thumb held follows the pointer, kept on the rail (as the title menu's) */
    if(credits==2){
        if(scroll_drag){
            int first=LIST_Y+10,last=LIST_Y+credits_bar_h()-11;
            row=credits_bar_hit(SCROLL_X,mouse_y<first?first:mouse_y>last?last:mouse_y);
            if(row>=0)credits_scroll(row);
        }
        return;
    }
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    if(!keydown[K_MOUSE1])brightness_drag=0;
    if(brightness_options && brightness_drag){brightness_pointer();return;}
    if(brightness_options){row=mouse_row();if(row>=0)selection=row;return;}
#endif
    if(graphics){
        if(audio_drag){audio_pointer(audio_drag-1);return;}
        if(sens_drag){sens_pointer();return;}
        if(controls_capture)return;
        if(scroll_drag && tab!=TAB_AUDIO){
            row=AW_UIScrollHit(SCROLL_X,mouse_y<LIST_Y+1?LIST_Y+1:mouse_y>=LIST_Y+VISIBLE*ROW_H?LIST_Y-1+VISIBLE*ROW_H:mouse_y,
                SCROLL_X,LIST_Y,VISIBLE*ROW_H,tab_rows(tab),VISIBLE,graphics_top);
            if(row>=0){graphics_top=row;selection=row;focus=FOCUS_ROWS;}return;
        }
        row=options_hit(&index);
        if(row==2){focus=FOCUS_ROWS;selection=index;}
        else if(row==3)focus=FOCUS_BACK;
        return;
    }
    if(scroll_drag && scene_picker){
        row=AW_UIScrollHit(280,mouse_y<55?55:mouse_y>=54+6*19?53+6*19:mouse_y,276,54,6*19,AW_MAP_COUNT+1,6,scene_top);
        if(row>=0){scene_top=row;selection=row;}return;
    }
    /* the title menu's thumb follows the pointer held on it, past the bar's ends too (kept on the rail between them) */
    if(scroll_drag && front_list()){
        title_layout_t l;int first,last;
        title_layout(&l);first=l.rows_y+10;last=l.rows_y+l.shown*l.row_h-11;
        row=front_bar_hit(l.bar_x,mouse_y<first?first:mouse_y>last?last:mouse_y);
        if(row>=0)front_scroll_to(row);
        return;
    }
    /* the title menu's and the Extras pages' pointer never lights a row that cannot be picked (EXTRAS-MENU-54) */
    row=mouse_row();if(row>=0 && (!front_list() || front_ready(row)) && (!extras || extras_ready(row)))selection=row;
}
void M_Keydown(int key){
    int direction,row;char command[48];
    if(pit_notice){
        if(key==K_ESCAPE || key==K_ENTER || (key==K_MOUSE1 && inside(120,122,80,24))){
            pit_notice=NULL;IN_AWClearButtons();selection=0;
        }
        return;
    }
    if(AW_SaveMenuKey(key)){if(key_dest==key_game){frontend=0;graphics=0;}return;}
    /* Capture the raw key before W/A/S/D and wheel are normalized below. */
    if(graphics && tab==TAB_CONTROLS && controls_capture){control_capture(key);return;}
    /* TITLE-MENU-SCROLL-LIST-77: on the title menu the wheel scrolls the list (below it is Up and Down) */
    if(front_list() && (key==K_MWHEELUP || key==K_MWHEELDOWN)){front_scroll_to(front_scroll+(key==K_MWHEELUP?-1:1));return;}
    if(credits==2 && (key==K_MWHEELUP || key==K_MWHEELDOWN)){credits_scroll(credits_top+(key==K_MWHEELUP?-1:1));return;}
    if(key=='a' || key=='A')key=K_LEFTARROW;
    if(key=='d' || key=='D')key=K_RIGHTARROW;
    if(key=='w' || key=='W')key=K_UPARROW;
    if(key=='s' || key=='S')key=K_DOWNARROW;
    if(key==K_MWHEELUP)key=K_UPARROW;
    if(key==K_MWHEELDOWN)key=K_DOWNARROW;
    if(fog_slider){fog_key(key);return;}
    if(graphics && !brightness_active()){options_key(key);return;}
    if(credits){credits_key(key);return;}
    if(extras){extras_key(key);return;}
    if(key==K_MOUSE1){
        if(scene_picker){
            row=AW_UIScrollHit(mouse_x,mouse_y,276,54,114,AW_MAP_COUNT+1,6,scene_top);
            if(row>=0){scene_top=row;selection=row;scroll_drag=mouse_y>=64 && mouse_y<54+114-10;return;}
        }
        /* the title menu's bar: an arrow steps one row, the rail puts the thumb there, a press on the rail drags it */
        if(front_list() && (row=front_bar_hit(mouse_x,mouse_y))>=0){
            title_layout_t l;title_layout(&l);
            front_scroll_to(row);
            scroll_drag=mouse_y>=l.rows_y+10 && mouse_y<l.rows_y+l.shown*l.row_h-10;return;
        }
        row=mouse_row();if(row<0 || (front_list() && !front_ready(row)))return;   /* a greyed title row: nothing */
        selection=row;
    }
    else mouse_visible=0;
    if(confirming){
        if(key==K_ESCAPE || key=='n'){cancel_confirmation();return;}
        if(key==K_LEFTARROW || key==K_RIGHTARROW || key==K_TAB)selection=1-selection;
        if(key==K_ENTER || key==K_MOUSE1 || key=='y'){
            if(!selection && key!='y'){cancel_confirmation();return;}
            direction=confirming;confirming=0;IN_AWClearButtons();
            if(direction==CONFIRM_LEAVE_PIT){
                close_menu();
#ifdef AW_PIT_LINK
                if(pit_menu())AW_GalleryArenaLeave();
#endif
                return;
            }
            if(direction==3){frontend=0;close_menu();Cbuf_AddText("aw_new_game\n");}
            else if(direction==2){key_dest=key_game;Cbuf_AddText("disconnect\naw_main_menu\n");}
            else {key_dest=key_console;Cbuf_AddText("quit\n");}
        }
        return;
    }
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    if(brightness_options){
        if(key==K_ESCAPE){brightness_back();return;}
        if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){brightness_drag=0;option_step(key,3);}
        if(selection<2){
            if(key==K_LEFTARROW || key==K_RIGHTARROW)R_BrightnessSetStep(selection,R_BrightnessStep(selection)+(key==K_LEFTARROW?-1:1));
            if(key==K_HOME || key==K_END)R_BrightnessSetStep(selection,key==K_HOME?10:15);
            if(key==K_MOUSE1){brightness_drag=selection+1;brightness_pointer();}
        }else if(key==K_ENTER || key==K_MOUSE1)brightness_back();
        return;
    }
#endif
    if(scene_picker){
        if(key==K_ESCAPE){scene_picker=0;key_dest=picker_return;IN_AWClearButtons();return;}
        if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){
            direction=key==K_UPARROW?-1:1;do{selection=(selection+direction+AW_MAP_COUNT+1)%(AW_MAP_COUNT+1);}
            while(selection<AW_MAP_COUNT && !scene_available[selection]);
            if(selection<scene_top)scene_top=selection;
            if(selection>=scene_top+6)scene_top=selection-5;
        }
        if(key==K_ENTER || key==K_MOUSE1){
            if(selection==AW_MAP_COUNT){scene_picker=0;key_dest=picker_return;IN_AWClearButtons();}
            else if(scene_available[selection]){direction=selection;close_menu();sprintf(command,"aw_scene %s\n",direction==0?"ship":direction==1?"town":AW_MapName(direction));Cbuf_AddText(command);}
        }
        return;
    }
    if(frontend){
        /* the selection wraps from the last row to the first and back; the window scrolls to keep it in view */
        if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){
            do{selection=(selection+(key==K_UPARROW?FRONT_ROWS-1:1))%FRONT_ROWS;}while(!front_ready(selection));
            front_view();
        }
        if(key==K_ENTER || key==K_MOUSE1)front_pick(selection);
        return;
    }
    if(key==K_ESCAPE){close_menu();return;}
    if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){direction=key==K_UPARROW?-1:1;do{selection=(selection+direction+PAUSE_ROWS)%PAUSE_ROWS;}while(!enabled(selection));}
    if(key==K_ENTER || key==K_MOUSE1){
        if((pit_notice=pit_blocked(selection))!=NULL){IN_AWClearButtons();return;}
        if(selection==0)close_menu();
        else if(selection==1 && intro_available)confirm(3);
        else if(selection==2)AW_SaveMenuOpen(0);
        else if(selection==3)AW_SaveMenuOpen(1);
        else if(selection==PAUSE_OPTIONS)options_open();
        else if(selection==PAUSE_EXTRAS)extras_show(EXTRAS_MAIN,EX_ARENA);
        else if(selection==PAUSE_EXIT)confirm(pit_menu()?CONFIRM_LEAVE_PIT:2);
    }
}
/* ---- DBG-NEWGAME-MAINMENU-ALIASES-77: dbg menurows, dbg menu pick LABEL and dbg exitmenu ----
 * aw_winkeys.c routes the words here (AW_MenuScriptWords). menurows reads what this menu draws: the screen open (the
 * title menu, the pause menu, a question, the credits, Options, the save or load window, a video), each row's, tab's or
 * button's label with its rectangle on the 320 x 200 screen, enabled or greyed and the selected one, and the title
 * list's scroll and bar. pick and exitmenu press this menu's own keys (Up and Down to a row, the list scrolling with them
 * as a player's keys scroll it; Left and Right between a question's buttons and the credits pages; Enter; Escape)
 * through the scripted input (aw_menudelay.h AW_ScriptKey, at dbg menudelay's pace), one key at a time, each checked to
 * have changed what the menu shows; nothing is set directly. Each ends with one line a script waits for: done:,
 * REFUSED: (a greyed row, a row the menu does not have, nothing to close on the title menu) or FAILED: (the console has
 * the keys, a key that changed nothing, too many keys).
 * COST: nothing a frame and nothing allocated; the goal's 52 bytes and the menu-is-up flag. */
extern int con_asked_reply;   /* console.c: > 0 while a reply a script asked for prints */
enum{MS_NONE,MS_VIDEO,MS_TITLE,MS_PAUSE,MS_QUESTION,MS_CREDITS_CHOICE,MS_CREDITS_PAGES,MS_OPTIONS,MS_SAVELOAD,MS_PICKER,MS_PIT_NOTICE,
     MS_EXTRAS,MS_EXTRAS_NOTICE};
#define MENU_DRIVE_KEYS 16   /* the most keys one pick or exitmenu presses (a pick's longest way: 3 rows and Enter) */
enum{DRIVE_NONE,DRIVE_PICK,DRIVE_EXIT};
static struct{unsigned char what,keys,pressed,entered,screen,question,target,key;unsigned before;char label[40];} drive;
static int menu_screen(void){
    if(AW_MovieActive())return MS_VIDEO;
    if(!menu_up || (key_dest!=key_menu && key_dest!=key_console) || AW_WorldUIActive() || AW_TravelBoxUp())return MS_NONE;
    if(pit_notice)return MS_PIT_NOTICE;
    if(AW_SaveMenuActive())return MS_SAVELOAD;
    if(graphics)return MS_OPTIONS;
    if(extras)return extras_notice?MS_EXTRAS_NOTICE:MS_EXTRAS;
    if(scene_picker)return MS_PICKER;
    if(confirming)return MS_QUESTION;
    if(credits)return credits==1?MS_CREDITS_CHOICE:MS_CREDITS_PAGES;
    return frontend?MS_TITLE:MS_PAUSE;
}
/* everything a key of this menu can change, in one number: a key that leaves it as it was changed nothing */
static unsigned menu_signature(void){
    int v[18],i;unsigned h=(unsigned)key_dest;
    v[0]=menu_screen();v[1]=selection;v[2]=front_scroll;v[3]=confirming;v[4]=credits;v[5]=credits_page;v[6]=graphics;
    v[7]=AW_SaveMenuActive();v[8]=AW_WorldUIActive();v[9]=AW_MovieActive();v[10]=frontend;v[11]=menu_up;v[12]=tab;
    v[13]=AW_TravelBoxUp();v[14]=scene_picker;v[15]=fog_slider;v[16]=extras;v[17]=extras_speed();
    for(i=0;i<18;i++)h=h*31u+(unsigned)v[i];
    return h;
}
/* a label as the menu draws it, without case, '_' for a space */
static int menu_same(const char *a,const char *b){
    int x,y;
    for(;;){
        x=(unsigned char)*a++;y=(unsigned char)*b++;
        if(x=='_')x=' ';
        if(y=='_')y=' ';
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
        if(!x)return 1;
    }
}
static void first_line(const char *s,char *out,int size){int n=0;while(s[n] && s[n]!='\n' && n<size-1){out[n]=s[n];n++;}out[n]=0;}
static const char *pause_label(int row){
    int text=row==PAUSE_EXIT?5:row;
    if(row==PAUSE_EXIT && pit_menu())return "Leave Arena";
    return row==PAUSE_EXTRAS || !items[text][0]?pause_word(row):items[text];
}
/* a page's row as it is drawn (at most 40 bytes): the speed with its value, and its arrows while it can be changed */
static const char *extras_label(int row,char *line){
    int id=extras_pages[extras].rows[row],speed;
    if(id!=EX_SPEED)return extras_names[id];
    speed=extras_speed();
    sprintf(line,extras_ready(row)?"%s: < %ld%s >":"%s: %ld%s",extras_names[id],(long)speed,speed==9600?" debug":" baud");
    return line;
}
static const char *game_text(int which){return texts[which][0]?texts[which]:text_words[which];}
/* the two buttons of a question or of the credits choice, as M_Draw draws them */
static const char *button_label(int i){
    if(confirming==CONFIRM_LEAVE_PIT)return i?"Leave":"Cancel";
    if(credits==1)return i?"AmiWind":"Morrowind";
    if(sv.active && (confirming==2 || confirming==3))return game_text(i?TEXT_YES:TEXT_NO);
    return i?(confirming==3?"New game":confirming==2?"Leave":"Exit"):"Cancel";
}
static const char *question_text(void){
    if(confirming==CONFIRM_LEAVE_PIT)return "Leave Vivec Arena?";
    if(credits==1)return "View credits for";
    if(sv.active && (confirming==2 || confirming==3))return game_text(confirming==2?TEXT_LEAVE:TEXT_NEW);
    return confirming==3?"Start a new game?":confirming==2?"Return to main menu?":"Exit the game?";
}
/* what is open now, in words (at most 150 bytes) */
static void menu_now(char *out){
    char text[64],yes[24],no[24];
    switch(menu_screen()){
    case MS_VIDEO:strcpy(out,"a video plays");return;
    case MS_TITLE:strcpy(out,"the title menu");return;
    case MS_PIT_NOTICE:strcpy(out,pit_notice);return;
    case MS_EXTRAS_NOTICE:first_line(extras_notice,out,150);return;
    case MS_EXTRAS:sprintf(out,"the %s page",extras_pages[extras].name);return;
    case MS_PAUSE:strcpy(out,pit_menu()?"the Arena menu":"the pause menu");return;
    case MS_QUESTION:case MS_CREDITS_CHOICE:
        first_line(question_text(),text,(int)sizeof(text));first_line(button_label(0),no,(int)sizeof(no));
        first_line(button_label(1),yes,(int)sizeof(yes));
        sprintf(out,"the %s \"%s\" (%s / %s)",credits?"credits choice":"question",text,no,yes);return;
    case MS_CREDITS_PAGES:first_line(credits_title(credits_page),text,32);sprintf(out,"the credits page \"%s\"",text);return;
    case MS_OPTIONS:sprintf(out,"Options (%s)",additional?"Quality of Life":tab_names[tab]);return;
    case MS_SAVELOAD:strcpy(out,"the save or load window");return;
    case MS_PICKER:strcpy(out,"the scene picker");return;
    }
    if(key_dest==key_game)strcpy(out,"play has the keys");
    else if(key_dest==key_console)strcpy(out,"the console has the keys");
    else if(AW_TravelBoxUp())strcpy(out,"the travel menu");
    else if(AW_WorldUIActive()){
        first_line(AW_WorldUIName(),text,24);
        if(strcmp(text,"window"))sprintf(out,"the %s window",text);else strcpy(out,"a window of the game");
    }else strcpy(out,"another window");
}
static void menu_say(const char *line){con_asked_reply++;Con_Printf("%s\n",line);con_asked_reply--;}
static void menu_row(const char *kind,int n,int x,int y,int w,int h,int on,int lit,const char *name){
    char line[128],text[48];
    first_line(name,text,(int)sizeof(text));
    if(w>0)sprintf(line,"Menu %s %d: %d %d %d %d %s%s \"%s\"",kind,n,x,y,w,h,on?"enabled":"greyed",lit?" selected":"",text);
    else sprintf(line,"Menu %s %d: not shown %s%s \"%s\"",kind,n,on?"enabled":"greyed",lit?" selected":"",text);
    menu_say(line);
}
static void menu_rows(void){
    char line[224],now[160];int i,screen=menu_screen(),rows,shown;
    menu_now(now);
    sprintf(line,"Menu rows: %s, keys %s",now,key_dest==key_game?"game":key_dest==key_console?"console":key_dest==key_menu?"menu":"other");
    menu_say(line);
    if(screen==MS_TITLE){
        title_layout_t l;int style=title_style();
        title_layout(&l);
        for(i=0;i<FRONT_ROWS;i++){
            if(i>=front_scroll && i<front_scroll+l.shown)
                menu_row("row",i+1,l.rows_x,l.rows_y+(i-front_scroll)*l.row_h,l.rows_w,l.row_h,front_ready(i),i==selection,front_items[i].name);
            else menu_row("row",i+1,0,0,0,0,front_ready(i),i==selection,front_items[i].name);
        }
        if(FRONT_ROWS>l.shown){
            sprintf(line,"Menu scroll: rows %d to %d of %d shown, ",front_scroll+1,front_scroll+l.shown,FRONT_ROWS);
            if(l.bar)sprintf(line+strlen(line),"bar %d %d 10 %d",l.bar_x,l.rows_y,l.shown*l.row_h);else strcat(line,"no bar");
            menu_say(line);
        }
        /* TITLE-MENU-STYLE-SETTING-77: the box and the version line as drawn, and the style (dbg ui titlemenu) */
        if(style)sprintf(line,"Menu box: %d %d %d %d, style %d",l.x,l.y,l.w,l.h,style);
        else sprintf(line,"Menu box: %d %d %d %d, custom (dbg ui titlemenu)",l.x,l.y,l.w,l.h);
        menu_say(line);
        if(l.ver_shown)sprintf(line,"Menu version: %d %d %d %d %s \"%s\"",l.ver_x,l.ver_y,l.ver_w,l.ver_h,
                               l.ver_font?"console font":"menu font",title_version);
        else strcpy(line,"Menu version: hidden");
        menu_say(line);
    }else if(screen==MS_PIT_NOTICE){
        menu_row("button",1,120,122,80,24,1,1,"OK");
    }else if(screen==MS_EXTRAS_NOTICE){
        menu_row("button",1,120,132,80,24,1,1,"Back");
    }else if(screen==MS_EXTRAS){
        for(i=0;i<extras_pages[extras].count;i++){
            int x,y,w,h;
            extras_place(i,&x,&y,&w,&h);
            menu_row(extras==EXTRAS_DUEL?"button":"row",i+1,x,y,w,h,extras_ready(i),i==selection,extras_label(i,line));
        }
        if(extras==EXTRAS_DUEL)menu_row("button",i+1,127,180,61,14,0,0,extras_names[EX_TCPIP]);   /* in the picture */
    }else if(screen==MS_PAUSE){
        for(i=0;i<PAUSE_ROWS;i++)menu_row("row",i+1,44,ROW_Y+i*PAUSE_ROW_H,232,PAUSE_ROW_H,enabled(i),i==selection,pause_label(i));
    }else if(screen==MS_QUESTION || screen==MS_CREDITS_CHOICE){
        for(i=0;i<2;i++)menu_row("button",i+1,i?166:48,132,106,25,1,i==selection,button_label(i));
    }else if(screen==MS_CREDITS_PAGES){
        for(i=0;i<credits_pages();i++)
            menu_row("tab",i+1,TAB_X+i*CREDITS_TAB_STEP,TAB_Y,CREDITS_TAB_W,TAB_H,1,i==credits_page,credits_title(i));
        menu_row("button",1,BACK_X,BACK_Y,BACK_W,BACK_H,1,0,"Back");
        rows=credits_rows(credits_page);shown=credits_shown();
        if(rows>shown)sprintf(line,"Menu scroll: rows %d to %d of %d shown, bar %d %d 10 %d",credits_top+1,credits_top+shown,rows,
                              SCROLL_X,LIST_Y,credits_bar_h());
        else sprintf(line,"Menu scroll: rows 1 to %d of %d shown, no bar",rows,rows);
        menu_say(line);
    }else if(screen==MS_OPTIONS){
        for(i=0;i<TABS;i++)menu_row("tab",i+1,TAB_X+i*TAB_STEP,TAB_Y,TAB_W,TAB_H,1,i==tab,tab_names[i]);
        menu_row("button",1,BACK_X,BACK_Y,BACK_W,BACK_H,1,focus==FOCUS_BACK,"Back");
    }
}
/* the title row or pause row one Down (DOWN 1) or Up press makes the selection, as M_Keydown moves it */
static int title_next(int row,int down){do{row=(row+(down?1:FRONT_ROWS-1))%FRONT_ROWS;}while(!front_ready(row));return row;}
static int pause_next(int row,int down){do{row=(row+(down?1:PAUSE_ROWS-1))%PAUSE_ROWS;}while(!enabled(row));return row;}
static int presses(int from,int to,int down,int screen){
    int n=0;
    while(from!=to && n<FRONT_ROWS+PAUSE_ROWS){
        from=screen==MS_TITLE?title_next(from,down):screen==MS_EXTRAS?extras_next(from,down):pause_next(from,down);n++;
    }
    return n;
}
static const char *key_word(int k){
    return k==K_UPARROW?"Up":k==K_DOWNARROW?"Down":k==K_LEFTARROW?"Left":k==K_RIGHTARROW?"Right":k==K_ENTER?"Enter":
           k==K_TAB?"Tab":"Escape";
}
/* the row TARGET from the selection: the arrow of the shorter way (Down on a tie), Enter on it */
static int drive_row_key(int target,int screen){
    if(selection==target){drive.entered=1;return K_ENTER;}
    if(screen==MS_EXTRAS && extras==EXTRAS_DUEL)return K_TAB;   /* its buttons in turn */
    return presses(selection,target,1,screen)<=presses(selection,target,0,screen)?K_DOWNARROW:K_UPARROW;
}
/* dbg menu pick: the next key, or 0 with the closing line in LINE */
static int pick_key(char *line){
    char now[160];const char *name=drive.label;int screen=menu_screen(),i,t=-1;
    menu_now(now);
    if(key_dest==key_console){sprintf(line,"menu pick: FAILED: %s: the console has the keys (no key reaches the menu)",name);return 0;}
    if(drive.entered){
        if(drive.question && drive.target)
            sprintf(line,"menu pick: done: %s: %s (%s)",name,now,drive.question==3?"the new game starts":drive.question==2?
                    "the game ends for the title menu":"the game quits");
        else sprintf(line,"menu pick: done: %s: %s",name,now);
        return 0;
    }
    if(drive.keys && screen!=drive.screen){sprintf(line,"menu pick: FAILED: %s: the menu changed before Enter: %s",name,now);return 0;}
    switch(screen){
    case MS_TITLE:
        for(i=0;i<FRONT_ROWS;i++)if(menu_same(drive.label,front_items[i].name))t=i;
        if(t<0)break;
        first_line(front_items[t].name,drive.label,(int)sizeof(drive.label));
        if(front_items[t].action==FRONT_NONE){sprintf(line,"menu pick: REFUSED: %s: not available yet",name);return 0;}
        if(!front_ready(t)){sprintf(line,"menu pick: REFUSED: %s: greyed (this image has no opening for a new game)",name);return 0;}
        return drive_row_key(t,screen);
    case MS_PAUSE:
        for(i=0;i<PAUSE_ROWS;i++)if(menu_same(drive.label,pause_label(i)) || menu_same(drive.label,pause_word(i)))t=i;
        if(t<0)break;
        first_line(pause_label(t),drive.label,(int)sizeof(drive.label));
        if(pit_blocked(t)){sprintf(line,"menu pick: REFUSED: %s",pit_blocked(t));return 0;}
        if(!enabled(t)){sprintf(line,"menu pick: REFUSED: %s: greyed (%s)",name,t==2?"saving is not allowed now":
                                "this image has no opening for a new game");return 0;}
        return drive_row_key(t,screen);
    case MS_EXTRAS_NOTICE:
        if(!menu_same(drive.label,"Back"))break;
        strcpy(drive.label,"Back");drive.entered=1;return K_ENTER;
    case MS_EXTRAS:
        for(i=0;i<extras_pages[extras].count;i++)if(menu_same(drive.label,extras_names[extras_pages[extras].rows[i]]))t=i;
        if(t<0 && extras==EXTRAS_DUEL && menu_same(drive.label,extras_names[EX_TCPIP])){
            sprintf(line,"menu pick: REFUSED: %s: greyed (not available yet)",name);return 0;
        }
        if(t<0)break;
        strcpy(drive.label,extras_names[extras_pages[extras].rows[t]]);
        if(!extras_ready(t)){sprintf(line,"menu pick: REFUSED: %s: greyed (%s)",name,extras_pages[extras].rows[t]==EX_SPEED?
                                     "the speed cannot change during a duel":"not available yet");return 0;}
        return drive_row_key(t,screen);
    case MS_QUESTION:case MS_CREDITS_CHOICE:
        for(i=0;i<2;i++)if(menu_same(drive.label,button_label(i)))t=i;
        if(t<0 && screen==MS_QUESTION)t=menu_same(drive.label,"yes")?1:menu_same(drive.label,"no")?0:-1;
        if(t<0)break;
        first_line(button_label(t),drive.label,(int)sizeof(drive.label));
        if(selection==t){drive.entered=1;drive.question=(unsigned char)confirming;drive.target=(unsigned char)t;return K_ENTER;}
        return K_RIGHTARROW;
    case MS_CREDITS_PAGES:
        if(menu_same(drive.label,"Back")){strcpy(drive.label,"Back");drive.entered=1;return K_ENTER;}
        for(i=0;i<credits_pages();i++)if(menu_same(drive.label,credits_title(i)))t=i;
        if(t<0)break;
        first_line(credits_title(t),drive.label,(int)sizeof(drive.label));
        if(credits_page==t){sprintf(line,"menu pick: done: %s: %s",name,now);return 0;}
        return K_RIGHTARROW;
    case MS_VIDEO:sprintf(line,"menu pick: REFUSED: %s: a video plays (dbg exitmenu skips it)",name);return 0;
    case MS_NONE:sprintf(line,"menu pick: REFUSED: %s: no menu is open (%s)",name,now);return 0;
    default:sprintf(line,"menu pick: REFUSED: %s: %s is open: pick works the title and pause menus, their questions, "
                    "Extras and the credits (dbg exitmenu closes it)",name,now);return 0;
    }
    sprintf(line,"menu pick: REFUSED: %s: no such row on %s (dbg menurows names them)",name,now);
    return 0;
}
/* dbg exitmenu: the next key (Escape, as a player closes the menu or window open, or skips a video), or 0 with the
 * closing line in LINE; never pressed while play has the keys (Escape would open the pause menu) */
static int exit_key(char *line){
    char now[160];int screen=menu_screen();
    menu_now(now);
    if(key_dest==key_console){strcpy(line,"exitmenu: FAILED: the console has the keys (no key reaches the menu)");return 0;}
    if(screen==MS_TITLE){
        if(!drive.keys){strcpy(line,"exitmenu: REFUSED: the title menu: no game: use dbg newgame");return 0;}
        sprintf(line,"exitmenu: done: the title menu, no game: dbg newgame starts one (Escape pressed %d time%s)",drive.keys,
                drive.keys==1?"":"s");
        return 0;
    }
    if(screen==MS_VIDEO)return K_ESCAPE;
    if(key_dest==key_game){
        if(!drive.keys)sprintf(line,"exitmenu: done: %s (nothing was open: no key pressed)",now);
        else sprintf(line,"exitmenu: done: %s (Escape pressed %d time%s)",now,drive.keys,drive.keys==1?"":"s");
        return 0;
    }
    return K_ESCAPE;
}
static void menu_drive(void){
    char line[384],now[160];int key,r;
    while(drive.what){
        if(drive.pressed){
            drive.pressed=0;
            if(menu_signature()==drive.before){
                menu_now(now);
                if(drive.what==DRIVE_PICK)sprintf(line,"menu pick: FAILED: %s: the %s key changed nothing (%s)",drive.label,
                                                   key_word(drive.key),now);
                else sprintf(line,"exitmenu: FAILED: Escape changed nothing (%s keeps the keys)",now);
                drive.what=DRIVE_NONE;menu_say(line);return;
            }
        }
        key=drive.what==DRIVE_PICK?pick_key(line):exit_key(line);
        if(!key){drive.what=DRIVE_NONE;menu_say(line);return;}
        if(drive.keys>=MENU_DRIVE_KEYS){
            menu_now(now);
            sprintf(line,"%s: FAILED: %d keys pressed without getting there (%s)",drive.what==DRIVE_PICK?"menu pick":"exitmenu",
                    drive.keys,now);
            drive.what=DRIVE_NONE;menu_say(line);return;
        }
        drive.keys++;drive.key=(unsigned char)key;drive.before=menu_signature();drive.pressed=1;
        r=AW_ScriptKey(key,0,AW_SI_MENU);
        if(!r)return;   /* waits for dbg menudelay: menu_script_given goes on from the frame that gives it */
        if(r<0){
            sprintf(line,"%s: FAILED: the scripted input is full",drive.what==DRIVE_PICK?"menu pick":"exitmenu");
            drive.what=DRIVE_NONE;menu_say(line);return;
        }
    }
}
static void menu_script_given(int tag){(void)tag;if(drive.what)menu_drive();}
void AW_MenuScriptWords(const char *what,const char *label){
    int pick=!strcmp(what,"pick");
    if(!strcmp(what,"menurows")){menu_rows();return;}
    if(!pick && strcmp(what,"exitmenu"))return;
    /* a goal whose key still waits is under way; one whose key was dropped (a load or New Game empties the scripted
     * input) is over, and a new one replaces it */
    if(drive.what && AW_ScriptBusy()){menu_say(pick?"menu pick: REFUSED: a menu pick or exitmenu is under way":
                                               "exitmenu: REFUSED: a menu pick or exitmenu is under way");return;}
    memset(&drive,0,sizeof(drive));
    if(pick){
        if(!label || !*label){menu_say("menu pick: REFUSED: no label: dbg menu pick LABEL (dbg menurows names the rows)");return;}
        if(strlen(label)>=sizeof(drive.label)){menu_say("menu pick: REFUSED: the label is too long (dbg menurows names the rows)");return;}
        strcpy(drive.label,label);
    }
    drive.what=(unsigned char)(pick?DRIVE_PICK:DRIVE_EXIT);drive.screen=(unsigned char)menu_screen();
    menu_drive();
}
static void label(int x,int y,int w,int h,const char *s,int active,int selected){
    if(active && selected)AW_UIFill(x,y,w,h,colours[3]);
    AW_UITextBox(x,y,w,h,s,active?colours[1]:colours[2]);
}
/* Match the framed action controls used by character confirmation. */
static void button(int x,int y,int w,int h,const char *s,int active,int selected){
    AW_UIBox(x,y,w,h);
    if(active && selected)AW_UIFill(x+3,y+3,w-6,h-6,colours[3]);
    AW_UITextBox(x,y,w,h,s,active?colours[1]:colours[2]);
}
static void header(void){
    char lines[2][AW_MINIWIND_HEADER];int n,i,h;
    if((n=header_lines(lines,&h))<0)return;   /* the title layout keeps clear of it (header_bottom) */
    AW_UIFill(4,2,312,n*(h+4)+6,AW_UIColor(0,0,0));
    for(i=0;i<n;i++)AW_UITextBox(10,5+i*(h+4),300,h+4,lines[i],colours[1]);
}
/* the pointer itself: Morrowind's own when the image has it (CURSOR-MW-58), else AmiWind's strokes */
static void cursor_here(void){
    if(AW_UICursor(mouse_x,mouse_y))return;
    AW_UIFill(mouse_x,mouse_y,2,6,colours[1]);AW_UIFill(mouse_x,mouse_y,6,2,colours[1]);
}
static void cursor(void){if(mouse_visible)cursor_here();}
static void rail(int x,int y,int w,int filled){
    AW_UIFill(x,y,w+1,3,colours[2]);AW_UIFill(x,y,filled,3,colours[1]);
    AW_UIFill(x+filled-3,y-5,7,13,colours[1]);AW_UIFill(x+filled-1,y-3,3,9,colours[0]);
}
static void prefs_video_line(int id,char *line){
    static const char *places[]={"Below right","Top right","Above bars"};int value;
    switch(id){
    case ROW_CROSSHAIR:strcpy(line,AW_CrosshairShown()?"Show crosshairs: On":"Show crosshairs: Off");break;
    case ROW_COLOUR:sprintf(line,"Crosshair colour: %s",AW_CrosshairStyleName(0,AW_CrosshairStyle(0)));break;
    case ROW_SHAPE:sprintf(line,"Crosshair shape: %s",AW_CrosshairStyleName(1,AW_CrosshairStyle(1)));break;
    case ROW_CURSOR:strcpy(line,AW_UICursorType()==2?"Mouse cursor: Morrowind":"Mouse cursor: AmiWind");break;
    case ROW_FRAME:strcpy(line,AW_UIFrameEnabled()?"Gold frame: On":"Gold frame: Off");break;
    case ROW_FONT:value=AW_UIFontSize();if(value)sprintf(line,"UI font: %ld px",(long)value);else strcpy(line,"UI font: fallback");break;
    case ROW_VOICE:strcpy(line,AW_UIVoiceStyle()==2?"Voice identity: Aim only":AW_UIVoiceNames()?"Voice speaker names: On":"Voice speaker names: Off");break;
    case ROW_DIALOGUE:sprintf(line,"Dialogue style: %ld",(long)AW_UIDialogueMethod());break;
    case ROW_TEXTBOX:sprintf(line,"Text box: type %ld",(long)AW_UITextBoxType());break;
    case ROW_TOPICS:strcpy(line,AW_DialTopicColours()?"Topic colours: On":"Topic colours: Off");break;
    case ROW_ALCHEMY:strcpy(line,Cvar_VariableValue("aw_alchemy_layout")?"Alchemy window: Pictures":"Alchemy window: Text");break;
    case ROW_AIMED:strcpy(line,AW_SceneUIOption(0,0)?"Aimed NPC names: On":"Aimed NPC names: Off");break;
    case ROW_NPC:sprintf(line,"NPC: %s",places[AW_SceneUIOption(1,0)-1]);break;
    case ROW_OBJECTS:sprintf(line,"Objects: %s",places[AW_SceneUIOption(2,0)-1]);break;
    case ROW_LABELS:strcpy(line,AW_SceneUIOption(3,0)?"Name labels: AmiWind":"Name labels: Morrowind");break;
    case ROW_AUTOSAVE:sprintf(line,"Autosave history: %ld",(long)AW_AutosaveCount());break;
    case ROW_DIFFICULTY:sprintf(line,"Difficulty: %ld",(long)Cvar_VariableValue("aw_difficulty"));break;
    case ROW_STREAM:{static const char *const levels[3]={"Console stream: Silent","Console stream: Off","Console stream: On"};
        int l=Con_StreamLevel();strcpy(line,levels[l<0?0:l>2?2:l]);break;}
    case ROW_TITLE:{static const char *const styles[4]={"Title menu: Custom","Title menu: 1, every row",
        "Title menu: 2, at the left","Title menu: 3, centred"};
        strcpy(line,styles[title_style()]);break;}
    case ROW_BEST:{
        int on=Cvar_VariableValue("aw_combat_best_attack")!=0;
        strcpy(line,on?"Always use best attack: On":"Always use best attack: Off");
        if(AW_UIWidth(line)>LIST_W-4){strcpy(line,on?"Best attack: On":"Best attack: Off");}
        break;
    }
    case ROW_PLANTS:{
        int ami=Cvar_VariableValue("aw_plant_pick")!=0;
        strcpy(line,ami?"Plant and mushroom picking: AmiWind":"Plant and mushroom picking: Original");
        if(AW_UIWidth(line)>LIST_W-4){strcpy(line,ami?"Plant picking: AmiWind":"Plant picking: Original");}
        break;
    }
    case ROW_FOG:sprintf(line,"Fog distance outdoors: %ld",(long)AW_DrawDistance());break;
    case ROW_FOG_INDOORS:sprintf(line,"Fog distance indoors: %ld",(long)Cvar_VariableValue("aw_fog_distance_interior"));break;
    case ROW_FOG_AUTO:strcpy(line,AW_DrawDistanceAuto()?"Fog distance auto: On":"Fog distance auto: Off");break;
    case ROW_ROOMFOG:strcpy(line,Cvar_VariableValue("aw_fog_large_rooms")?"Fog in large rooms: On":"Fog in large rooms: Off");break;
    case ROW_FAR:if(far_index()<0)strcpy(line,"Far detail: Custom");else sprintf(line,"Far detail: %s",far_names[far_index()]);break;
    case ROW_FOG_ROWS:strcpy(line,Cvar_VariableValue("aw_fog_rows")?"Fog pass: Rows":"Fog pass: Classic");break;
    case ROW_CACHE_PEEK:strcpy(line,Cvar_VariableValue("aw_cache_peek")?"Model cache: Drawn first":"Model cache: Classic");break;
    case ROW_TREES:{
        static const char *const crowns[3]={"original","fast","sprite"};
        int v=(int)Cvar_VariableValue("aw_tree_crowns");
        sprintf(line,"Tree crowns: %s",crowns[v>=0 && v<3?v:0]);
        break;
    }
    case ROW_PHOTO:strcpy(line,AW_PhotoModeActive()?"Leave photo mode":"Photo mode");break;
    case ROW_AREA:strcpy(line,AW_RegionLoadingFrozen()?"Area loading: Freeze frame":"Area loading: Black screen");break;
    case ROW_METHOD:strcpy(line,AW_CellChangeMethod()==1?"Load method: Current":"Load method: Read-ahead (test)");break;
    case ROW_BUFFER:sprintf(line,"Read-ahead buffer: %ld KiB",(long)AW_StreamOption(1,0));break;
    case ROW_ADDITIONAL:strcpy(line,"Additional AmiWind settings");break;
    case ROW_MEMORY:strcpy(line,Cvar_VariableValue("aw_autoram")?"Extra RAM: Automatic":"Extra RAM: Off");break;
    default:strcpy(line,"Graphics...");break;
    }
}
static void additional_help(int y,const char *text){
    int width=CONSOLE_ADVANCE*(int)strlen(text);
    AW_SmallStringColor((320-width)/2,y,width,text,colours[1]);
}
/* Both console lines stay inside the same 19-pixel row even at the largest menu font.
 * The grey label and its explanation share the centre of the list, clear of the scrollbar. */
static void best_locked_draw(int y){
    static const char title[]="Always use best attack: Off";
    static const char why[]="Can't be enabled in Vivec Arena mode";
    int w=CONSOLE_ADVANCE*((int)sizeof(title)-1);
    AW_SmallStringColor(LIST_X+(LIST_W-w)/2,y+3,w,title,colours[2]);
    w=CONSOLE_ADVANCE*((int)sizeof(why)-1);
    AW_SmallStringColor(LIST_X+(LIST_W-w)/2,y+11,w,why,colours[1]);
}
static void options_draw(void){
    int i,yy,value,n=tab_rows(tab),selected;char line[64];const char *help;
    AW_UIBox(0,0,vid.width,vid.height);
    for(i=0;i<TABS;i++)button(TAB_X+i*TAB_STEP,TAB_Y,TAB_W,TAB_H,tab_names[i],1,tab==i);
    AW_UIBox(GROUP_X,GROUP_Y,GROUP_W,GROUP_H);
    if(additional){
        AW_UITextBox(14,36,292,ROW_H,"Additional AmiWind settings",colours[1]);
        AW_UITextBox(14,58,292,ROW_H,"Quality of Life",colours[1]);
        label(LIST_X,QOL_Y,LIST_W,ROW_H,Cvar_VariableValue("aw_stolenhint")?
              "Mark stolen items: On":"Mark stolen items: Off",1,focus==FOCUS_ROWS);
        additional_help(116,"Show stolen items in red in your inventory.");
        additional_help(128,"Item details show how many were stolen.");
        additional_help(140,"This does not change what guards take.");
    }else if(tab==TAB_AUDIO){
        static const char *names[]={"Master","Music","Effects","Dialogue"};
        for(i=0;i<4;i++){
            yy=AUDIO_Y+i*AUDIO_H;value=audio_percent(i);
            if(focus==FOCUS_ROWS && selection==i)AW_UIFill(LIST_X,yy,LIST_W,AUDIO_H,colours[3]);
            AW_UITextBox(18,yy,110,AUDIO_H,names[i],colours[1]);
            rail(AUDIO_X,yy+AUDIO_H/2,AUDIO_W,value*AUDIO_W/100);
            sprintf(line,"%ld%%",(long)value);AW_UITextBox(256,yy,38,AUDIO_H,line,colours[1]);
        }
        label(LIST_X,audio_row_y(AUDIO_STEPS),LIST_W,AUDIO_STEPS_H,
              Cvar_VariableValue("aw_player_footsteps")?"Your footsteps: On":"Your footsteps: Off",1,
              focus==FOCUS_ROWS && selection==AUDIO_STEPS);
        label(LIST_X,audio_row_y(AUDIO_CLICK),LIST_W,AUDIO_STEPS_H,
              Cvar_VariableValue("aw_menu_click_sound")?"Menu click sound: On":"Menu click sound: Off",1,
              focus==FOCUS_ROWS && selection==AUDIO_CLICK);
    }else{
        for(i=graphics_top;i<graphics_top+VISIBLE && i<n;i++){
            yy=LIST_Y+(i-graphics_top)*ROW_H;selected=focus==FOCUS_ROWS && selection==i;
            if(tab==TAB_PREFS && row_id(i)==ROW_BEST && !row_active(i)){
                best_locked_draw(yy);continue;
            }
            if(tab==TAB_CONTROLS && i==CONTROL_SENS){
                value=AW_SensitivityTenths();
                if(selected)AW_UIFill(LIST_X,yy,LIST_W,ROW_H,colours[3]);
                strcpy(line,"Mouse sensitivity");if(AW_UIWidth(line)>SENS_X-LIST_X-8)strcpy(line,"Sensitivity");
                AW_UITextBox(LIST_X+2,yy,SENS_X-LIST_X-8,ROW_H,line,colours[1]);
                rail(SENS_X,yy+8,SENS_W,(sens_clamp(value)-AW_SENSITIVITY_MENU_MIN)*SENS_W/(AW_SENSITIVITY_MENU_MAX-AW_SENSITIVITY_MENU_MIN));
                sprintf(line,"%ld.%ld",(long)(value/10),(long)(value%10));AW_UITextBox(SENS_X+SENS_W+6,yy,LIST_W-(SENS_X-LIST_X)-SENS_W-6,ROW_H,line,colours[1]);
                continue;
            }
            if(tab==TAB_CONTROLS){
                if(i==CONTROL_INVERT)strcpy(line,invert_on()?"Invert Y axis: On":"Invert Y axis: Off");
                else if(CONTROL_ACTION(i))control_line(i-CONTROL_FIRST,line);
                else if(CONTROL_COMBAT(i))combat_line(i,line);
                else strcpy(line,"Reset to defaults");
            }else prefs_video_line(row_id(i),line);
            label(LIST_X,yy,LIST_W,ROW_H,line,row_active(i),selected);
            /* A live preview of the chosen crosshair beside its colour and shape. */
            if(tab==TAB_PREFS && (row_id(i)==ROW_COLOUR || row_id(i)==ROW_SHAPE))AW_CrosshairDraw(LIST_X+LIST_W-16,yy+6);
        }
        AW_UIScrollbar(SCROLL_X,LIST_Y,VISIBLE*ROW_H,n,VISIBLE,graphics_top);
    }
    if(focus==FOCUS_TABS)help="Left/Right: page   Down: settings";
    else if(focus==FOCUS_BACK)help=additional?"Enter: back to Prefs":"Enter: back to the menu";
    else if(tab==TAB_PREFS && !additional && row_id(selection)==ROW_BEST && pit_menu())help="Up/Down: settings   Esc: back";
    else if(tab==TAB_PREFS && !additional && row_id(selection)==ROW_ADDITIONAL)help="Enter: open   Esc: back";
    else if(tab==TAB_AUDIO)help=selection>=AUDIO_STEPS?"Left/Right: change   Esc: back":"Arrows / drag: volume";
    else if(tab==TAB_CONTROLS && controls_capture)help="Press a key   Esc: cancel";
    else if(tab==TAB_CONTROLS && CONTROL_ACTION(selection))help="Enter: set   Del: clear";
    else if(tab==TAB_CONTROLS && selection==CONTROL_SENS)help="Arrows / drag   Shift: fine";
    else help="Left/Right: change   Esc: back";
    AW_UISmallBegin();AW_UITextBox(10,BACK_Y,BACK_X-16,BACK_H,help,colours[1]);AW_UISmallEnd();
    button(BACK_X,BACK_Y,BACK_W,BACK_H,"Back",1,focus==FOCUS_BACK);
}
/* AMIWIND-CREDITS-PAGE-77: the credits pages (see credits_key); a title wider than its tab is drawn in the console
 * glyphs (AW_UIButtonSmall), the help line in the small font, shortened when it would not fit */
static void credits_draw(void){
    int i,n,h=credits_row_h(),shown=credits_shown(),rows;const char *p,*help;char row[CREDITS_ROW];
    credits_scroll(credits_top);   /* the window kept inside the page when the font changed */
    rows=credits_rows(credits_page);
    AW_UIBox(0,0,vid.width,vid.height);
    for(i=0;i<credits_pages();i++){
        p=credits_title(i);
        if(AW_UIWidth(p)<=CREDITS_TAB_W-8)button(TAB_X+i*CREDITS_TAB_STEP,TAB_Y,CREDITS_TAB_W,TAB_H,p,1,credits_page==i);
        else AW_UIButtonSmall(TAB_X+i*CREDITS_TAB_STEP,TAB_Y,CREDITS_TAB_W,TAB_H,p,credits_page==i,colours[1]);
    }
    AW_UIBox(GROUP_X,GROUP_Y,GROUP_W,GROUP_H);
    for(p=credits_body(credits_page),n=0;*p && n<credits_top+shown;n++){
        p=AW_UILine(p,CREDITS_TEXT_W,row,sizeof(row));
        if(n>=credits_top && row[0])AW_UITextBox(CREDITS_TEXT_X,LIST_Y+(n-credits_top)*h,CREDITS_TEXT_W,h,row,colours[1]);
    }
    if(rows>shown)AW_UIScrollbar(SCROLL_X,LIST_Y,shown*h,rows,shown,credits_top);   /* a page that fits has no bar */
    help=credits_pages()>1?"Up/Down: scroll   Left/Right: page":"Up/Down: scroll   Esc: back";
    AW_UISmallBegin();
    if(AW_UIWidth(help)>BACK_X-16)help="Arrows: scroll, page";
    AW_UITextBox(10,BACK_Y,BACK_X-16,BACK_H,help,colours[1]);
    AW_UISmallEnd();
    button(BACK_X,BACK_Y,BACK_W,BACK_H,"Back",1,1);
}
/* EXTRAS-MENU-54: a page in the menu's frame: its name and one line on what it needs, its rows, on Setup what the link
 * needs between them (two lines of the menu font each, so they fit at every size), the help line; or the reason a fight
 * cannot start, in its box with Back */
static void extras_draw(void){
    char line[48];const char *note;int i;
    if(extras_notice){
        AW_UIBox(18,34,284,132);
        AW_UICenteredLinesUpTo(26,40,268,90,extras_notice,5);
        button(120,132,80,24,"Back",1,1);return;
    }
    if(extras==EXTRAS_SETUP){
        AW_UITextBox(44,12,232,20,extras_pages[extras].name,colours[1]);
        AW_UICenteredLinesUpTo(32,54,256,37,pit_menu()?"The speed cannot change while a duel is open.":
                               "Both players must select the same speed.",2);
        AW_UICenteredLinesUpTo(32,91,256,37,"8 data bits, no parity, 1 stop bit",2);
    }else{
        note=extras!=EXTRAS_ARENA?NULL:!sv.active?"Needs a game in progress":pit_menu()?"A cable duel is open":
             "Cable duels are experimental";
        AW_UITextBox(44,note?10:16,232,20,extras_pages[extras].name,colours[1]);
        if(note)AW_UITextBox(44,31,232,20,note,colours[2]);
    }
    for(i=0;i<extras_pages[extras].count;i++)
        label(44,extras_row_y(i),232,ROW_H,extras_label(i,line),extras_ready(i),selection==i);
    AW_UITextBox(36,174,248,17,extras_pages[extras].rows[selection]==EX_SPEED?"Left/Right: speed":"Enter / click   Esc: back",
                 colours[1]);
}
void M_Draw(void){
    int i,xx,yy,row,picture;char line[64];
    /* A queued console/menu command may have changed destination without a
     * key event. Let the on-demand panels release their state in that case. */
    picture=key_dest==key_menu && duel_page() && menu_screen()==MS_EXTRAS;
    AW_ArenaPageFrame(picture);
    if(AW_WorldUIDraw())return;
    if(key_dest!=key_menu){
        if(key_dest!=key_console){   /* play has the keys: the menu is gone, and the Duel page's memory with it */
            menu_up=0;if(extras==EXTRAS_DUEL)extras=EXTRAS_ARENA;
            AW_ArenaPageClose();
        }
        return;
    }
    scr_copyeverything=1;
    if(!ready){colours[0]=AW_UIColor(22,20,18);colours[1]=AW_UIColor(210,184,121);colours[2]=AW_UIColor(114,114,114);colours[3]=AW_UIColor(62,53,36);ready=1;}
    /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: over the travel box, the menus' pointer, from the box's first frame (as a world
     * window shows its own; not on the refused room's screen, which takes no click) */
    if(AW_TravelDraw()){if(AW_TravelBoxUp())cursor_here();return;}
    if(AW_WaitDraw())return;
    if(AW_SaveMenuActive()){AW_SaveMenuDraw();return;}
    if(picture && AW_ArenaPageHeld()){
        AW_ArenaPageDraw(selection);
        if(mouse_visible)AW_ArenaPageCursor(mouse_x,mouse_y);
        return;
    }
    if(AW_MenuFrontEnd()){
        title_layout_t l;
        if(!AW_UIBackground())AW_UIFill(0,0,vid.width,vid.height,AW_UIColor(0,0,0));
        header();
        /* TITLE-MENU-SCROLL-LIST-77: the box of the rows shown, wider by the bar; TITLE-MENU-STYLE-SETTING-77: where and
         * how its parts are drawn is the title menu's style (title_layout) */
        front_view();title_layout(&l);
        AW_UIBox(l.x,l.y,l.w,l.h);
        for(i=0;i<l.shown;i++){   /* the lit fill over the row, its label on the box's centre (MENU-TEXT-LEFT-OF-TRIANGLE-77) */
            int on;
            row=front_scroll+i;yy=l.rows_y+i*l.row_h;on=front_ready(row);
            if(on && row==selection)AW_UIFill(l.rows_x,yy,l.rows_w,l.row_h,colours[3]);
            AW_UITextBox(l.text_x,yy,l.text_w,l.row_h,front_items[row].name,on?colours[1]:colours[2]);
        }
        if(l.bar)AW_UIScrollbar(l.bar_x,l.rows_y,l.shown*l.row_h,FRONT_ROWS,l.shown,front_scroll);
        if(l.ver_shown){
            AW_UIFill(l.ver_x,l.ver_y,l.ver_w,l.ver_h,AW_UIColor(0,0,0));
            if(l.ver_font)AW_SmallStringColor(l.ver_x+3,l.ver_y+2,CONSOLE_ADVANCE*(int)strlen(title_version),title_version,colours[1]);
            else AW_UITextBox(l.ver_x+4,l.ver_y,l.ver_w-8,l.ver_h,title_version,colours[1]);
        }
        cursor();return;
    }
#if defined(AMIWIND_DEBUG_LUMA) && AMIWIND_DEBUG_LUMA
    if(brightness_options){
        int value,knob;
        AW_UIBox(0,0,vid.width,vid.height);AW_UITextBox(10,8,300,20,"Graphics",colours[1]);
        for(i=0;i<2;i++){
            yy=34+i*57;value=R_BrightnessStep(i);
            if(selection==i)AW_UIFill(36,yy,248,55,colours[3]);
            sprintf(line,"%s brightness: %ld.%ldx",i?"Exterior":"Interior",(long)(value/10),(long)(value%10));
            AW_UITextBox(14,yy,292,22,line,colours[1]);
            AW_UIFill(BRIGHTNESS_X,yy+32,BRIGHTNESS_W+1,3,colours[2]);
            AW_UIFill(BRIGHTNESS_X,yy+32,(value-10)*BRIGHTNESS_W/5,3,colours[1]);
            for(xx=0;xx<6;xx++)AW_UIFill(BRIGHTNESS_X+xx*BRIGHTNESS_W/5,yy+34,1,5,colours[2]);
            knob=BRIGHTNESS_X+(value-10)*BRIGHTNESS_W/5;
            AW_UIFill(knob-3,yy+26,7,13,colours[1]);AW_UIFill(knob-1,yy+28,3,9,colours[0]);
            AW_UISmallBegin();AW_UITextBox(44,yy+40,40,14,"1.0",colours[1]);AW_UITextBox(244,yy+40,40,14,"1.5",colours[1]);AW_UISmallEnd();
        }
        AW_UISmallBegin();AW_UITextBox(12,166,204,24,"Arrows / drag: brightness",colours[1]);AW_UISmallEnd();
        AW_UIBox(222,165,86,25);label(225,168,80,19,"Back",1,selection==2);cursor();return;
    }
#endif
    if(graphics && fog_slider){
        int fog_knob=FOG_X+(fog_value()-FOG_MIN)*FOG_W/(FOG_MAX-FOG_MIN);
        AW_UIBox(0,0,vid.width,vid.height);
        AW_UITextBox(40,56,240,20,"Fog distance",colours[1]);
        if(fog_typing)sprintf(line,"%s_",fog_typed);else sprintf(line,"%ld",(long)fog_value());
        AW_UIFill(130,76,60,20,colours[3]);AW_UITextBox(130,76,60,20,line,colours[1]);
        AW_UIFill(FOG_X,FOG_Y,FOG_W+1,3,colours[2]);
        AW_UIFill(FOG_X,FOG_Y,fog_knob-FOG_X,3,colours[1]);
        AW_UIFill(fog_knob-3,FOG_Y-5,7,13,colours[1]);AW_UIFill(fog_knob-1,FOG_Y-3,3,9,colours[0]);
        AW_UISmallBegin();
        sprintf(line,"%ld",(long)FOG_MIN);AW_UITextBox(FOG_X-30,FOG_Y-8,28,17,line,colours[1]);
        sprintf(line,"%ld",(long)FOG_MAX);AW_UITextBox(FOG_X+FOG_W+4,FOG_Y-8,30,17,line,colours[1]);
        if(AW_DrawDistance()!=fog_value()){sprintf(line,"This area draws up to %ld",(long)AW_DrawDistance());AW_UITextBox(40,116,240,17,line,colours[2]);}
        AW_UITextBox(30,132,260,17,"Drag / arrows / type a number   Esc: cancel",colours[1]);
        AW_UISmallEnd();
        AW_UIBox(120,150,80,25);label(122,153,76,19,"OK",1,1);cursor();return;
    }
    if(graphics){options_draw();cursor();return;}
    if(credits==2){credits_draw();cursor();return;}
    if(frontend)AW_UIFill(0,0,vid.width,vid.height,AW_UIColor(0,0,0));
    else for(yy=0;yy<(int)vid.height;yy++)for(xx=0;xx<(int)vid.width;xx++)
        if((xx&3)!=((yy&1)<<1))vid.buffer[yy*vid.rowbytes+xx]=colours[0];
    AW_UIBox(28,6,264,188);
    /* PAUSE-MENU-CONTINUE-CONFIRM-68: on the menu opened in play the logo's band says that the game is paused, in the
     * game's font (aw_menu_paused_caption 1, the default; 0 the logo as on the title menu; the original has no caption) */
    if(pit_notice){
        AW_UIBox(18,44,284,112);
        AW_UICenteredLinesUpTo(26,50,268,68,pit_notice,3);
        button(120,122,80,24,"OK",1,1);cursor();return;
    }
    if(extras){extras_draw();cursor();return;}
    if(!frontend && sv.active && !scene_picker && pit_menu())
        AW_UITextBox(44,10,232,40,pit_playing()?"Duel continues":"Vivec Arena",colours[1]);
    else if(!frontend && sv.active && !scene_picker && AW_UIPausedCaption())AW_UITextBox(44,10,232,40,"Paused",colours[1]);
    else if(!AW_UILogo(60,10))AW_UITextBox(44,10,232,40,"AmiWind",colours[1]);
    if(scene_picker){
        for(i=scene_top;i<=AW_MAP_COUNT && i<scene_top+6;i++)
            label(44,55+(i-scene_top)*19,230,19,AW_MapTitle(i),i==AW_MAP_COUNT || scene_available[i],selection==i);
        AW_UIScrollbar(276,54,114,AW_MAP_COUNT+1,6,scene_top);
    }else if(confirming==CONFIRM_LEAVE_PIT){
        AW_UICenteredLinesUpTo(36,58,248,68,question_text(),4);
        button(48,132,106,25,button_label(0),1,selection==0);
        button(166,132,106,25,button_label(1),1,selection==1);
    }else if(confirming && sv.active && (confirming==2 || confirming==3)){
        /* PAUSE-MENU-CONTINUE-CONFIRM-68: the original's own question while a game runs (Exit Game: sMessage5, the game
         * is left for the title menu; New Game: sNotifyMessage54), wrapped by the box pipeline, and the game's No / Yes */
        int which=confirming==2?TEXT_LEAVE:TEXT_NEW;
        AW_UICenteredLinesUpTo(36,58,248,68,texts[which][0]?texts[which]:text_words[which],4);
        button(48,132,106,25,texts[TEXT_NO][0]?texts[TEXT_NO]:text_words[TEXT_NO],1,selection==0);
        button(166,132,106,25,texts[TEXT_YES][0]?texts[TEXT_YES]:text_words[TEXT_YES],1,selection==1);
    }else if(confirming){
        AW_UITextBox(40,69,240,26,confirming==3?"Start a new game?":confirming==2?"Return to main menu?":"Exit the game?",colours[1]);
        if(sv.active)AW_UITextBox(40,97,240,24,"Current progress will be lost.",colours[2]);
        button(48,132,106,25,"Cancel",1,selection==0);
        button(166,132,106,25,confirming==3?"New game":confirming==2?"Leave":"Exit",1,selection==1);
    }else if(credits){
        AW_UITextBox(40,69,240,26,"View credits for",colours[1]);
        button(48,132,106,25,"Morrowind",1,selection==0);
        button(166,132,106,25,"AmiWind",1,selection==1);
    }else for(i=0;i<PAUSE_ROWS;i++)label(44,ROW_Y+i*PAUSE_ROW_H,232,PAUSE_ROW_H,pause_label(i),enabled(i),selection==i);
    AW_UITextBox(36,174,248,17,"Enter / click   Esc: back",colours[1]);
    cursor();
}
