/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_menudelay.h"
#include "amiwind_version.h"
#include "aw_miniwind.h"
#include "aw_arena_menu.h"
#include <assert.h>
keydest_t key_dest;qboolean keydown[256];viddef_t vid;server_t sv;int scr_copyeverything;
char *keybindings[256];
int (*aw_menu_fullscreen)(void);
void Key_SetBinding(int keynum,char *binding){keybindings[keynum]=binding;}
/* OPTIONS-SAVED-ON-CLOSE-73: the saved settings the window fingerprints (a test links its cvars here) and the write */
cvar_t *cvar_vars;static int config_writes;
void Host_WriteConfiguration(void){config_writes++;}
void Con_DPrintf(char *fmt,...){(void)fmt;}
char *Key_KeynumToString(int keynum){static char s[2];s[0]=(char)keynum;s[1]=0;return s;}
byte pixels[320*200];int clears,quit,changes,missing,intro_missing;
static int distance=540,gold_frame,frozen_loading=1;
int AW_RegionLoadingFrozen(void){return frozen_loading;}
void AW_RegionLoadingToggle(void){frozen_loading=!frozen_loading;}
static void (*picker)(void),(*front)(void);static char queued[64];
static int mx=160,my=63;
cvar_t volume={"volume","0.7",true,false,.7f},bgmvolume={"bgmvolume","1",true,false,1};
cvar_t effectsvolume={"effectsvolume","0.75",true,false,.75f},dialoguevolume={"dialoguevolume","1",true,false,1};
static int audio_sets;
static int highlight_y,highlight_w,scroll_top,scroll_total;
/* TITLE-MENU-SCROLL-LIST-77: the last scrollbar drawn (where, how high, how many rows shown), the scrollbars drawn, the
 * title box (the box drawn at x 8), the UI font size (aw_ui.c aw_ui_font: 14 by default; 0 the fallback font), the
 * saved-game browser opened */
static int scroll_x,scroll_y,scroll_h,scroll_visible,scroll_draws,title_box_y,title_box_w,title_box_h,ui_font_size=14,save_opens;
static int own_cursor;   /* the menu's own (AmiWind) cursor strokes drawn: AW_UICursor below said no */
/* TITLE-MENU-STYLE-SETTING-77: the last box drawn (at any place), the last black fill (the version line's rectangle,
 * drawn after the MiniWind header's), the version line's text as drawn (in the menus' font or the console glyphs), the
 * title flags title_registered (linked into cvar_vars as the engine's registry links them), the command aw_title_menu, the
 * console's argument words for it, and the MiniWind header (its lines; 0: no MiniWind) */
static int box_x,box_y,box_w,box_h,black_x,black_y,black_w,black_h,version_x,version_y,version_w,version_h,version_small,title_registered;
static void (*title_cmd)(void);static int test_argc=1;static const char *test_argv[3]={"","",""};static int miniwind_lines;
static char title_label[64];
/* MENU-TEXT-LEFT-OF-TRIANGLE-77: where the labels of the title menu (the first 6) and of the pause menu (the last 6) were
 * last drawn: their text box's x and width (-1: not drawn since the test cleared it) */
#define WATCHED 12   /* (the pause menu's own Extras has the title row's name: check_extras) */
static const char *const watched_names[WATCHED]={"New game","Load game","Options","Credits","Exit game","Extras",
    "Return To Game","New Game","Save Game","Load Game","Options Menu","Exit Game"};
static int watched_x[WATCHED],watched_w[WATCHED];
extern cvar_t aw_title_box_place,aw_title_box_bottom,aw_title_box_rows,aw_title_box_bar,aw_title_version_place,
    aw_title_version_font,aw_title_version_shown;
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box (aw_scene.c), drawn instead of the menu while the test says so */
static int travel_box;
/* Controls > Combat style / Dice rolls / Blocking (aw_combat.c's saved options). */
static float combat_miss=1,combat_dice=1,combat_block=0;   /* the shipped defaults (COMBAT-BLOCK-DEFAULT-62: automatic block) */
/* Controls > Weapon sway (aw_fp_sway, FP-WEAPON-SWAY-61: 2 Morrowind stiff, the default; 1 AmiWind groove). */
static float fp_sway=2;
/* Controls > Sneak key (aw_sneak_toggle, PLAYER-SNEAK-NOT-HELD-69: 1 Toggle, the default; 0 Hold). */
static float sneak_toggle=1;
/* Controls > Melee hits (aw_combat_melee, PLAYER-MELEE-MISSES-LOW-CREATURE-73: 0 Exact, the default; 1 Morrowind cone; 2 Larger hitboxes). */
static float combat_melee;static char melee_label[48];
/* Video > Far detail (aw_cull, aw_fog.c; the engine default 4 = Strong). */
static float far_detail=4;static int far_sets;
/* Video > Fog pass (aw_fog_rows, aw_fog.c, RENDER-FOG-RAY-SKIP-75: 1 Rows, the default; 0 Classic). */
static float fog_rows=1;static int fog_rows_sets;static char fog_rows_label[48];
/* Video > Model cache (aw_cache_peek, zone.c, MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: 1 Drawn first, the default;
 * 0 Classic). */
static float cache_peek=1;static int cache_peek_sets;static char cache_peek_label[48];
/* Video > Tree crowns (aw_tree_crowns, chim_world.c; default 0 = original). */
static float tree_crowns;
/* Video > Extra RAM (aw_autoram, chim_world.c; default 1 = automatic). */
static float autoram=1;
/* Controls > Invert Y axis: the sign of Quake's m_pitch (default 0.022). */
static float pitch_value=.022f;
/* Audio > Your footsteps (aw_player_footsteps, default off). */
static float player_steps;
/* Audio > Menu click sound (aw_menu_click_sound, aw_ui.c, UI-CLICK-SOUND-TOGGLE-73: default on). */
static float click_sound=1;
/* Prefs > Always use best attack (aw_combat_best_attack, BEST-ATTACK-OPTION-62: off by default, the original's). */
static float best_attack=0;
static int best_writes;
/* Extras > Vivec Arena (MULTIPLAYER-ARENA-DUEL-76): the Arena's reasons as aw_arena.c words them (no game, a duel open,
 * or the one the test gives), how often it was asked and for what */
static const char *arena_why;static int arena_asks,arena_duel;
static const char arena_no_game[]="The Arena needs a game in progress. Start or load one first, then open Extras from the menu in play.";
#ifdef AW_PIT_LINK
/* the saved serial speed (aw_pit_game.inc) */
static cvar_t arena_baud={AW_PIT_BAUD_NAME,"38400",true,false,38400};
int AW_PitBaud(void){int v=(int)arena_baud.value;return v==19200 || v==9600?v:38400;}
static int pit_owns,best_y,reason_y;
int AW_PitOwnsInput(void){return pit_owns;}
static int pit_playing,pit_left;
int AW_PitPlaying(void){return pit_playing;}
void AW_GalleryArenaLeave(void){assert(key_dest==key_game && pit_owns);pit_left++;pit_owns=pit_playing=0;}
#endif
const char *AW_ArenaRefusal(int duel){
    arena_asks++;arena_duel=duel;
    if(!sv.active)return arena_no_game;
#ifdef AW_PIT_LINK
    if(pit_owns)return "A cable duel is already open. Leave it first.";
#endif
    return arena_why;
}
/* Prefs > Plant and mushroom picking (aw_plant_pick, PLANT-PICK-DIRECT-DEFAULT-69: 1 AmiWind by default, 0 Original). */
static float plant_pick=1;
/* Prefs > Alchemy window (aw_alchemy_layout, aw_alchemy.c, ALCHEMY-WINDOW-V2-ICONS-74: 0 Text by default, 1 Pictures). */
static float alchemy_layout;
/* Video > Fog distance indoors and Fog in large rooms (aw_fog.c, LARGE-ROOM-FOG-SETTING-64: 300 and on by default). */
static float fog_indoors=300,fog_large_rooms=1;
/* Prefs > Difficulty (aw_difficulty, aw_combat.c, COMBAT-DIFFICULTY-NOT-SCALED-69: -100 to 100, 0 by default). */
static float difficulty;
static cvar_t stolenhint={"aw_stolenhint","1",true,false,1,NULL};
/* No Prefs > Reading font row (READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75): the old reading font is the console's only, so the
 * menu draws no "Reading font" label and reads or sets no reading font value (Cvar_VariableValue and Cvar_SetValue
 * below refuse any name they do not know). */
static int reading_labels;
/* Prefs > Console stream (console.c, DEBUG-TEXT-STREAM-SWITCH-73: 2 on (the default), 1 off, 0 silent, the console's
 * dbg consolestream). */
static int console_stream=2,stream_sets;
int Con_StreamLevel(void){return console_stream;}
void Con_StreamSet(int level){assert(level>=0 && level<=2);console_stream=level;stream_sets++;}
float Cvar_VariableValue(char *name){
    if(!strcmp(name,"aw_stolenhint"))return stolenhint.value;
    if(!strcmp(name,"aw_difficulty"))return difficulty;
    if(!strcmp(name,"aw_fog_distance_interior"))return fog_indoors;
    if(!strcmp(name,"aw_fog_large_rooms"))return fog_large_rooms;
    if(!strcmp(name,"aw_combat_best_attack"))return best_attack;
    if(!strcmp(name,"aw_plant_pick"))return plant_pick;
    if(!strcmp(name,"aw_alchemy_layout"))return alchemy_layout;
    if(!strcmp(name,"aw_cull"))return far_detail;
    if(!strcmp(name,"aw_fog_rows"))return fog_rows;
    if(!strcmp(name,"aw_cache_peek"))return cache_peek;
    if(!strcmp(name,"aw_autoram"))return autoram;
    if(!strcmp(name,"aw_combat_miss"))return combat_miss;
    if(!strcmp(name,"aw_combat_dice"))return combat_dice;
    if(!strcmp(name,"aw_combat_block"))return combat_block;
    if(!strcmp(name,"aw_fp_sway"))return fp_sway;
    if(!strcmp(name,"aw_sneak_toggle"))return sneak_toggle;
    if(!strcmp(name,"aw_combat_melee"))return combat_melee;
    if(!strcmp(name,"m_pitch"))return pitch_value;
    if(!strcmp(name,"aw_player_footsteps"))return player_steps;
    if(!strcmp(name,"aw_menu_click_sound"))return click_sound;
    if(!strcmp(name,"aw_tree_crowns"))return tree_crowns;
    assert(0);return 0;
}
void Cvar_SetValue(char *name,float value){cvar_t *rows[]={&volume,&bgmvolume,&effectsvolume,&dialoguevolume};int i;
    if(!strncmp(name,"aw_title_",9)){cvar_t *v;for(v=cvar_vars;v && strcmp(v->name,name);v=v->next){}assert(v);v->value=value;return;}
    if(!strcmp(name,"aw_stolenhint")){assert(value==0 || value==1);stolenhint.value=value;return;}
#ifdef AW_PIT_LINK
    if(!strcmp(name,AW_PIT_BAUD_NAME)){assert(value==19200 || value==38400);arena_baud.value=value;return;}
#endif
    if(!strcmp(name,"aw_cull")){assert(value==1 || value==3 || value==4 || value==6);far_detail=value;far_sets++;return;}
    if(!strcmp(name,"aw_tree_crowns")){assert(value==0 || value==1 || value==2);tree_crowns=value;return;}
    if(!strcmp(name,"m_pitch")){pitch_value=value;return;}
    if(!strcmp(name,"aw_player_footsteps")){assert(value==0 || value==1);player_steps=value;return;}
    if(!strcmp(name,"aw_menu_click_sound")){assert(value==0 || value==1);click_sound=value;return;}
    if(!strcmp(name,"aw_fp_sway")){assert(value==1 || value==2);fp_sway=value;return;}
    if(!strcmp(name,"aw_fog_distance_interior")){assert(value>=100 && value<=4*1024);fog_indoors=value;return;}
    if(!strcmp(name,"aw_difficulty")){assert(value>=-100 && value<=100 && value==(float)(int)value);difficulty=value;return;}
    if(!strcmp(name,"aw_combat_melee")){assert(value==0 || value==1 || value==2);combat_melee=value;return;}
    assert(value>=0 && value<=1);
    if(!strcmp(name,"aw_fog_large_rooms")){fog_large_rooms=value;return;}
    if(!strcmp(name,"aw_fog_rows")){fog_rows=value;fog_rows_sets++;return;}
    if(!strcmp(name,"aw_cache_peek")){cache_peek=value;cache_peek_sets++;return;}
    if(!strcmp(name,"aw_combat_miss")){combat_miss=value;return;}
    if(!strcmp(name,"aw_autoram")){autoram=value;return;}
    if(!strcmp(name,"aw_combat_dice")){combat_dice=value;return;}
    if(!strcmp(name,"aw_combat_block")){combat_block=value;return;}
    if(!strcmp(name,"aw_sneak_toggle")){sneak_toggle=value;return;}
    if(!strcmp(name,"aw_combat_best_attack")){best_attack=value;best_writes++;return;}
    if(!strcmp(name,"aw_plant_pick")){plant_pick=value;return;}
    if(!strcmp(name,"aw_alchemy_layout")){alchemy_layout=value;return;}
    for(i=0;i<4;i++)if(!strcmp(rows[i]->name,name)){rows[i]->value=value;audio_sets++;return;}assert(0);}
void AW_UISmallBegin(void){}void AW_UISmallEnd(void){}
int AW_UIFrameEnabled(void){return gold_frame;}
void AW_UIFrameToggle(void){gold_frame=!gold_frame;}
/* aw_fog.c's one owner (REGIONAL-DRAW-DISTANCE-68): the player's own value turns Auto off; Auto on by default */
static int fog_auto=1;
int AW_DrawDistance(void){return distance;}
void AW_SetDrawDistance(int n){if(n<100)n=100;if(n>1500)n=1500;distance=n;fog_auto=0;}
int AW_DrawDistanceAuto(void){return fog_auto;}
void AW_SetDrawDistanceAuto(int on){fog_auto=on;}
int Cmd_Argc(void){return test_argc;}
char *Cmd_Argv(int arg){return (char *)(arg>=0 && arg<test_argc?test_argv[arg]:"");}
void Cvar_RegisterVariable(cvar_t *v){assert(!strncmp(v->name,"aw_title_",9) && v->archive);v->next=cvar_vars;cvar_vars=v;title_registered++;}
/* DBG-NEWGAME-MAINMENU-ALIASES-77: the console's lines since the test last cleared them (the menu's script words) */
static char printed[8192];static int printed_n;
void Con_Printf(char *fmt,...){
 va_list a;char line[1024];int n;
 va_start(a,fmt);vsprintf(line,fmt,a);va_end(a);
 n=(int)strlen(line);
 if(printed_n+n<(int)sizeof(printed)){memcpy(printed+printed_n,line,(size_t)n+1);printed_n+=n;}
}
/* AMIWIND-CREDITS-PAGE-77: the credits file is the one the run names (argv), opened as the engine opens a game file;
 * every opening counted (the engine reads it once a session) */
static const char *credits_path;static int credits_opens;
/* MULTIPLAYER-ARENA-DUEL-76: the Duel page's picture, the file config/arena-duel.awb while picture_path names it and an
 * image without it while it is NULL (every check but check_duel_page's); the interface's palette hook, its black palette
 * and the pointer drawn through the picture's colours (aw_ui.c) */
static const char *picture_path;static int picture_opens;
int host_framecount;byte *host_basepal;byte *(*aw_picture_palette)(void);static byte black_colours[768];
byte *AW_UIBlackPalette(void);byte *AW_UIBlackPalette(void){return black_colours;}
int AW_UICursorColours(byte *used);int AW_UICursorColours(byte *used){used[7]=1;return 1;}
int COM_FOpenFile(char *name,FILE **f){
 if(!strcmp(name,"arena-duel.awb")){
  long n;picture_opens++;*f=picture_path?fopen(picture_path,"rb"):NULL;
  if(!*f)return -1;
  fseek(*f,0,SEEK_END);n=ftell(*f);fseek(*f,0,SEEK_SET);return (int)n;
 }
 if(!strcmp(name,"amiwind-credits.txt")){
  long n;credits_opens++;*f=credits_path?fopen(credits_path,"rb"):NULL;
  if(!*f)return -1;
  fseek(*f,0,SEEK_END);n=ftell(*f);fseek(*f,0,SEEK_SET);return (int)n;
 }
 if(missing || (intro_missing && !strcmp(name,"intro/chargenname1.txt"))){*f=NULL;return -1;}*f=tmpfile();return 124;}
/* aw_region.c AW_SceneMapSize: the scene's own map (no CHIM frame maps in this test). */
int AW_SceneMapSize(const char *n,char *p,int s){char b[64];FILE *f=NULL;int k;sprintf(b,"maps/%s.bsp",n);k=COM_FOpenFile(b,&f);if(f)fclose(f);else k=-1;if(p && s>0){strncpy(p,b,s-1);p[s-1]=0;}return k;}
void IN_AWClearButtons(void){clears++;}
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_scene_menu"))picker=fn;else if(!strcmp(name,"aw_main_menu"))front=fn;
 else if(!strcmp(name,"aw_title_menu"))title_cmd=fn;}
/* the console's dbg ui titlemenu [ARG] (aw_title_menu), its lines left in printed */
static void title_set(const char *arg){
 test_argv[0]="aw_title_menu";test_argv[1]=arg?arg:"";test_argc=arg?2:1;printed_n=0;printed[0]=0;title_cmd();test_argc=1;}
/* the MiniWind header (aw_miniwind.c): MINIWIND_LINES lines of it, or none */
int AW_MiniwindActive(void){return miniwind_lines>0;}
const aw_miniwind_t *AW_Miniwind(void){static aw_miniwind_t m;strcpy(m.header,"MiniWind");return &m;}
int AW_MenuHeaderLines(const char *text,int width,char lines[2][AW_MINIWIND_HEADER]){
 (void)width;strcpy(lines[0],text);strcpy(lines[1],text);return miniwind_lines;}
void Cbuf_AddText(char *s){if(!strcmp(s,"quit\n"))quit++;else{strcpy(queued,s);changes++;}}
/* PAUSE-MENU-CONTINUE-CONFIRM-68: every text the menu draws, in order ("|" after each), the logo's draws, the
 * wrapped questions (the box pipeline) and the Paused caption's switch (aw_ui.c aw_menu_paused_caption) */
static char drawn[4096];static int logos,paused_caption=1;
static void note(const char *s){size_t d=strlen(drawn),n=strlen(s);if(d+n+2<sizeof(drawn)){memcpy(drawn+d,s,n);drawn[d+n]='|';drawn[d+n+1]=0;}}
static int lines_fit;   /* the Extras checks: a text's lines are counted as aw_ui.c wraps them */
int AW_UIWidth(const char *s);
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *s,int most){
 assert(x>=0 && y>=0 && x+w<=320 && y+h<=200 && most>=1);note(s);
 if(lines_fit){
  char line[256];const char *p=s;int n=0;
  while(*p){p=AW_UILine(p,w-16,line,sizeof(line));assert(AW_UIWidth(line)<=w-16);n++;}
  assert(n<=most && n*(ui_font_size?ui_font_size+2:10)<=h);
 }
}
int AW_UIPausedCaption(void){return paused_caption;}
int AW_UIBackground(void){return 1;}int AW_UILogo(int x,int y){assert(x==60 && y==10);logos++;return 1;}
/* AMIWIND-CREDITS-PAGE-77: the UI font's advance at each size, one width for every letter (14 px: 7, as every other
 * check of this file assumes; 12: 6; 16 and the fallback font: 8), and aw_ui.c AW_UILine as it is, on those widths */
static int ui_advance(void){return ui_font_size==12?6:ui_font_size==14?7:ui_font_size==20?10:8;}   /* 20: see check_title_centred */
int AW_UIWidth(const char *s){return (int)strlen(s)*ui_advance();}
const char *AW_UILine(const char *text,int width,char *out,int capacity){
 const char *p=text,*space=NULL;int used=0,pixels=0,word_used=0,a;
 if(capacity<2)return text;
 while(*p && *p!='\n' && used<capacity-1){
  a=ui_advance();
  if(pixels+a>width && used)break;
  if(*p==' '){space=p;word_used=used;}
  out[used++]=*p++;pixels+=a;
 }
 if(*p && *p!='\n' && space && word_used>0){used=word_used;p=space+1;}
 out[used]=0;
 if(*p=='\n')p++;else while(*p==' ')p++;
 return p;
}
int AW_UIColor(int r,int g,int b){return r;}
/* the lit fills (the menus' dark gold, 62 here) of a draw: the last one's place, and every one's x and y */
static int highlight_x,lit_x[32],lit_y[32],lits;
void AW_UIFill(int x,int y,int w,int h,int c){
 if(c==62){highlight_x=x;highlight_y=y;highlight_w=w;if(lits<32){lit_x[lits]=x;lit_y[lits]=y;lits++;}}
 if(!c){assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);black_x=x;black_y=y;black_w=w;black_h=h;}
 if(c==210 && w==2 && h==6)own_cursor++;}
/* a label drawn in the console glyphs (aw_ui.c AW_UIButtonSmall: 4 pixels a letter, aw_layout.c console_char), fitting
 * its button; the last lit one's x */
static int small_lit=-1;
void AW_UIButtonSmall(int x,int y,int w,int h,const char *s,int lit,int c){
 assert(x>=0 && y>=0 && x+w<=320 && y+h<=200 && (int)strlen(s)*4<=w-2);note(s);if(lit)small_lit=x;(void)c;}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){assert(x>=0 && x+10<=320 && y+h<=200);assert(top>=0 && top+visible<=total);scroll_top=top;scroll_total=total;
 scroll_x=x;scroll_y=y;scroll_h=h;scroll_visible=visible;scroll_draws++;}
/* aw_ui.c's scroll_metrics and AW_UIScrollHit as they are (the arrows 10 lines at each end, the thumb on the rail
 * between them): the title menu's bar is clicked and dragged through them (TITLE-MENU-SCROLL-LIST-77); the other
 * lists' bars are never clicked in this file. */
static void scroll_metrics(int height,int total,int visible,int top,int *start,int *thumb){
 int rail=height-20,range=total-visible;
 if(top<0)top=0;
 if(top>range)top=range;
 *thumb=rail*visible/total;if(*thumb<8)*thumb=8;if(*thumb>rail)*thumb=rail;
 *start=10+(range?(rail-*thumb)*top/range:0);
}
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top){
 int start,thumb,position,range=total-visible,travel;
 if(mx<x || mx>=x+10 || my<y || my>=y+height || range<=0 || visible<1 || height<32)return -1;
 if(my<y+10)return top>0?top-1:0;
 if(my>=y+height-10)return top<range?top+1:range;
 scroll_metrics(height,total,visible,top,&start,&thumb);travel=height-20-thumb;
 position=my-y-10-thumb/2;if(position<0)position=0;if(position>travel)position=travel;
 return travel?(position*range+travel/2)/travel:0;
}
/* What the Options page drew: labels by their start, every tab and box. */
static char crosshair_label[64],photo_label[64],far_label[64],colour_label[64],shape_label[64],invert_label[64],cursor_label[64],
            best_label[64],plants_label[64],room_fog_label[64],indoor_label[64],outdoor_label[64],fog_auto_label[64],
            difficulty_label[64],stream_label[64],alchemy_label[64];
static int outdoor_colour;
/* The mouse cursor (aw_ui.c, CURSOR-MW-58): aw_cursor_type 2 = Morrowind's pointer (drawn when the image has it), 1 = AmiWind's. */
static int cursor_kind=2,cursor_calls,cursor_art=1;
int AW_UICursorType(void){return cursor_kind;}
void AW_UICursorTypeSet(int type){assert(type==1 || type==2);cursor_kind=type;}
static int cursor_x,cursor_y;   /* where the pointer was last drawn */
int AW_UICursor(int x,int y){assert(x>=0 && x<320 && y>=0 && y<200);cursor_calls++;cursor_x=x;cursor_y=y;return cursor_kind==2 && cursor_art;}
static int picture_cursors;   /* ... and in the Duel page's colours */
int AW_UICursorMapped(int x,int y,const byte *colours);
int AW_UICursorMapped(int x,int y,const byte *colours){assert(colours);picture_cursors++;cursor_x=x;cursor_y=y;return 1;}
static char sens_value[16],help[64];static int photo_colour,tabs_drawn,audio_draws,boxes,full_box,preview_x,previews;
static int extras_colour=-1;   /* EXTRAS-MENU-54: the ink of the Extras row's label as drawn */
/* the rows of the pause menu and of the Extras pages as drawn (x 44, 232 wide), and the caption's lines above them */
static struct{char text[64];int y,h,c;} menu_drawn[16];static int menu_drawn_n;
/* AMIWIND-CREDITS-PAGE-77: the credits pages' rows drawn (at x 16, 276 wide: the group's text column), each fitting */
static struct{char text[128];int y,h;} credit_rows[64];static int credit_count;
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){assert(y>=0 && y+h<=200 && x>=0 && x+w<=320);note(s);
 {int i;for(i=0;i<WATCHED;i++)if(!strcmp(s,watched_names[i])){watched_x[i]=x;watched_w[i]=w;}}
 /* (kept from the last reset: draw_credits and seen() reset it before the draw they read, at most 8 rows a draw) */
 if(x==16 && w==276){assert(AW_UIWidth(s)<=w && strlen(s)<128);
  if(credit_count<64){strcpy(credit_rows[credit_count].text,s);credit_rows[credit_count].y=y;credit_rows[credit_count].h=h;credit_count++;}}
 if(x==44 && w==232){assert(AW_UIWidth(s)<=w-4);
  if(menu_drawn_n<16){strcpy(menu_drawn[menu_drawn_n].text,s);menu_drawn[menu_drawn_n].y=y;menu_drawn[menu_drawn_n].h=h;
   menu_drawn[menu_drawn_n].c=c;menu_drawn_n++;}}
 if(!strcmp(s,"Prefs") || !strcmp(s,"Controls") || !strcmp(s,"Video"))tabs_drawn++;
 if(!strcmp(s,"Audio")){tabs_drawn++;audio_draws++;}
 if(!strncmp(s,"Show crosshairs",15))strcpy(crosshair_label,s);
 if(!strncmp(s,"Crosshair colour",16))strcpy(colour_label,s);
 if(!strncmp(s,"Crosshair shape",15))strcpy(shape_label,s);
 if(!strncmp(s,"Mouse cursor",12))strcpy(cursor_label,s);
 if(!strncmp(s,"Always use best attack",22)){strcpy(best_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Plant and mushroom picking",26)){strcpy(plants_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Difficulty",10)){strcpy(difficulty_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Alchemy window",14)){strcpy(alchemy_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Console stream",14)){strcpy(stream_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Reading font",12))reading_labels++;
 if(!strncmp(s,"Invert Y axis",13))strcpy(invert_label,s);
 if(!strncmp(s,"Melee hits",10) || !strncmp(s,"Hits: ",6)){strcpy(melee_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(x==252)strcpy(sens_value,s); /* the value beside the sensitivity rail */
 if(x==10 && y==176)strcpy(help,s);
 if(!strncmp(s,"Far detail",10)){strcpy(far_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Fog pass",8)){strcpy(fog_rows_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Model cache",11)){strcpy(cache_peek_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strncmp(s,"Fog ",4)){if(s[4]=='i')strcpy(room_fog_label,s);else if(!strncmp(s,"Fog distance indoors",20))strcpy(indoor_label,s);
  else if(!strncmp(s,"Fog distance outdoors",21)){strcpy(outdoor_label,s);outdoor_colour=c;}
  else if(!strncmp(s,"Fog distance auto",17))strcpy(fog_auto_label,s);}
 if(!strcmp(s,"Photo mode") || !strcmp(s,"Leave photo mode")){strcpy(photo_label,s);photo_colour=c;}
 if(!strcmp(s,"Extras"))extras_colour=c;
 if(!strncmp(s,"Title menu",10)){strcpy(title_label,s);assert(AW_UIWidth(s)<=w-4);}
 if(!strcmp(s,"AmiWind v" AMIWIND_VERSION)){version_x=x;version_y=y;version_w=w;version_h=h;version_small=0;assert(AW_UIWidth(s)<=w);}}
/* the version line in the console glyphs (aw_console_glyphs.c: 4 a letter, 5 rows), all of it inside WIDTH */
void AW_SmallStringColor(int x,int y,int width,const char *s,int c){
 assert(x>=0 && y>=0 && x+width<=320 && y+5<=200 && (int)strlen(s)*4<=width);(void)c;note(s);
#ifdef AW_PIT_LINK
 if(!strcmp(s,"Always use best attack: Off")){
  assert(c==AW_UIColor(114,114,114) && 2*x+width==2*14+280);best_y=y;
 }
 if(!strcmp(s,"Can't be enabled in Vivec Arena mode")){
  assert(2*x+width==2*14+280 && width==4*(int)strlen(s));reason_y=y;
 }
#endif
 if(!strcmp(s,"AmiWind v" AMIWIND_VERSION)){version_x=x;version_y=y;version_w=width;version_h=5;version_small=1;}}
/* Photo mode and the crosshair preference (aw_photo.c). */
static int crosshair_on=1,photo_on,photo_available=1,photo_sets,crosshair_style[2];
int AW_CrosshairShown(void){return crosshair_on;}
void AW_CrosshairSet(int on){crosshair_on=on;}
int AW_CrosshairStyleCount(int shape){return shape?4:4;}
int AW_CrosshairStyle(int shape){return crosshair_style[shape];}
const char *AW_CrosshairStyleName(int shape,int value){
 static const char *colours_[]={"Warm white","Yellow","Green","Blue"},*shapes[]={"Cross","Open cross","Small cross","Dot"};
 return shape?shapes[value]:colours_[value];}
void AW_CrosshairStyleSet(int shape,int value){int n=AW_CrosshairStyleCount(shape);crosshair_style[shape]=((value%n)+n)%n;}
void AW_CrosshairDraw(int x,int y){preview_x=x;previews++;assert(y>=36 && y+8<=36+7*19);}
/* Quake's sensitivity in tenths (aw_photo.c); the shipped default is 3. */
static int sens_tenths=30;
int AW_SensitivityTenths(void){return sens_tenths;}
void AW_SensitivitySetTenths(int t){assert(t>=1 && t<=200);sens_tenths=t;}
int AW_PhotoModeActive(void){return photo_on;}
int AW_PhotoModeAvailable(void){return photo_available;}
int AW_PhotoModeSet(int on){assert(key_dest==key_game);photo_on=on;photo_sets++;return 1;}
void AW_UIBox(int x,int y,int w,int h){assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);boxes++;if(!x && !y && w==320 && h==200)full_box++;
 if(x==8){title_box_y=y;title_box_w=w;title_box_h=h;}
 box_x=x;box_y=y;box_w=w;box_h=h;}
void AW_MusicTitle(void){}
void AW_MusicTitleAfter(double seconds){(void)seconds;}
void AW_MenuMouse(int,int);
#define PAUSE_H 17   /* the pause menu's rows (seven since Extras: EXTRAS-MENU-54) */
static void open_pause(void){M_Menu_Main_f();mx=160;my=63;}
static void click(int x,int y){AW_MenuMouse(x-mx,y-my);mx=x;my=y;M_Keydown(K_MOUSE1);}
/* Options opens on the tab row of the page last shown; a click picks a page. */
static void open_options(void){open_pause();click(100,54+4*PAUSE_H+PAUSE_H-1);mx=160;my=100;M_Draw();}
static void page(int n){click(8+n*76+10,6+5);M_Draw();assert(highlight_y==9 && highlight_w==66);}   /* the tab is highlighted */
static void wiggle(void){AW_MenuMouse(1,0);mx++;}
static void down(int n){while(n--)M_Keydown(K_DOWNARROW);M_Draw();}
static void up(int n){while(n--)M_Keydown(K_UPARROW);M_Draw();}
/* The panel: edge to edge, four framed tabs, one framed group, Back; the world is not drawn. */
static void check_layout(void){
 open_options();assert(aw_menu_fullscreen && aw_menu_fullscreen());
 boxes=full_box=tabs_drawn=0;M_Draw();
 assert(full_box==1 && tabs_drawn==4 && boxes==1+4+1+1);
 assert(!strcmp(help,"Left/Right: page   Down: settings"));
 M_Keydown(K_ESCAPE);assert(!aw_menu_fullscreen() && key_dest==key_menu);
 M_Draw();highlight_y=0;M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen()); /* Options stays selected */
 M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);assert(key_dest==key_game && !aw_menu_fullscreen());
}
/* Prefs: Show crosshairs, crosshair colour and shape (with a preview), then the HUD and
 * interface rows that used to be top level or under Interface... */
static void check_prefs(void){
 int i;
 open_options();page(0);
 down(1);assert(!strcmp(crosshair_label,"Show crosshairs: On") && highlight_y==36 && highlight_w==280);
 M_Keydown(K_ENTER);assert(!crosshair_on);M_Draw();assert(!strcmp(crosshair_label,"Show crosshairs: Off"));
 M_Keydown(K_RIGHTARROW);assert(crosshair_on);M_Keydown(K_LEFTARROW);assert(!crosshair_on);M_Keydown(K_ENTER);assert(crosshair_on);
 previews=0;down(1);assert(!strcmp(colour_label,"Crosshair colour: Warm white") && highlight_y==55);
 assert(previews==2 && preview_x==14+280-16);
 M_Keydown(K_RIGHTARROW);M_Draw();assert(!strcmp(colour_label,"Crosshair colour: Yellow"));
 M_Keydown(K_LEFTARROW);M_Keydown(K_LEFTARROW);M_Draw();assert(!strcmp(colour_label,"Crosshair colour: Blue"));
 M_Keydown(K_ENTER);M_Draw();assert(!strcmp(colour_label,"Crosshair colour: Warm white"));
 down(1);M_Keydown(K_RIGHTARROW);M_Draw();assert(!strcmp(shape_label,"Crosshair shape: Open cross") && highlight_y==74);
 M_Keydown(K_LEFTARROW);
 /* Mouse cursor (CURSOR-MW-58), under the crosshair's rows: Morrowind's by default; Enter and the arrows switch
  * between Morrowind and AmiWind (aw_cursor_type 2 / 1). Morrowind's is drawn by aw_ui.c; with AmiWind's, or when
  * the image has no Morrowind cursor, the menu draws its own. */
 down(1);assert(!strcmp(cursor_label,"Mouse cursor: Morrowind") && highlight_y==93);
 /* A key hides the pointer; a small move over the tab row shows it again without changing the selected row. */
 cursor_calls=own_cursor=0;M_Draw();assert(!cursor_calls && !own_cursor);
 wiggle();M_Draw();assert(cursor_calls==1 && !own_cursor && highlight_y==93);
 M_Keydown(K_ENTER);wiggle();M_Draw();assert(cursor_kind==1 && !strcmp(cursor_label,"Mouse cursor: AmiWind") && own_cursor==1);
 M_Keydown(K_RIGHTARROW);wiggle();M_Draw();assert(cursor_kind==2 && !strcmp(cursor_label,"Mouse cursor: Morrowind") && own_cursor==1);
 M_Keydown(K_LEFTARROW);assert(cursor_kind==1);M_Keydown(K_LEFTARROW);assert(cursor_kind==2);
 cursor_art=0;wiggle();M_Draw();assert(own_cursor==2 && !strcmp(cursor_label,"Mouse cursor: Morrowind"));cursor_art=1;
 assert(highlight_y==93);
 down(1);M_Keydown(K_ENTER);assert(gold_frame);M_Keydown(K_ENTER);assert(!gold_frame);
 down(1); /* UI font */
 /* READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75: no Reading font row under the UI font (it was there, Option 1 / Option 2,
  * from READING-FONT-STYLE-2-AA-75 until the maintainer's decision of 2026-12-21): the voice row follows it */
 down(1);assert(scroll_top==0 && highlight_y==150);M_Keydown(K_ENTER);assert(AW_UIVoiceNames());
 down(1);M_Keydown(K_RIGHTARROW);assert(AW_UIDialogueMethod()==3);
 /* Text box: type 2 by default (SUBTITLE-BOX-HIDES-STATS-63); Enter or an arrow switches the one saved value */
 down(1);assert(AW_UITextBoxType()==2);M_Keydown(K_ENTER);assert(AW_UITextBoxType()==1);
 M_Keydown(K_RIGHTARROW);assert(AW_UITextBoxType()==2);
 /* Topic colours (TOPIC-COLOURS-62): on by default, Enter switches them */
 down(1);assert(AW_DialTopicColours());M_Keydown(K_ENTER);assert(!AW_DialTopicColours());M_Keydown(K_ENTER);assert(AW_DialTopicColours());
 /* Alchemy window (ALCHEMY-WINDOW-V2-ICONS-74), under Topic colours: Text by default; Enter or an arrow switches the one
  * saved value (aw_alchemy_layout) to Pictures and back; a console change shows at once */
 down(1);assert(!strcmp(alchemy_label,"Alchemy window: Text") && alchemy_layout==0 && scroll_top==4 && highlight_y==150);
 M_Keydown(K_ENTER);M_Draw();assert(alchemy_layout==1 && !strcmp(alchemy_label,"Alchemy window: Pictures"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(alchemy_layout==0 && !strcmp(alchemy_label,"Alchemy window: Text"));
 M_Keydown(K_LEFTARROW);M_Draw();assert(alchemy_layout==1);
 alchemy_layout=0;M_Draw();assert(!strcmp(alchemy_label,"Alchemy window: Text"));
 down(1);M_Keydown(K_ENTER);assert(!AW_SceneUIOption(0,0));
 down(1);assert(scroll_top==6 && highlight_y==36+6*19);M_Keydown(K_RIGHTARROW);assert(AW_SceneUIOption(1,0)==3);
 down(1);M_Keydown(K_RIGHTARROW);assert(AW_SceneUIOption(2,0)==2);
 /* Name labels (INFO-BOX-TEXT-CUT-62): AmiWind by default, Enter or an arrow switches to Morrowind and back */
 down(1);assert(AW_SceneUIOption(3,0)==1);M_Keydown(K_ENTER);assert(AW_SceneUIOption(3,0)==0);M_Keydown(K_RIGHTARROW);assert(AW_SceneUIOption(3,0)==1);
 /* Always use best attack (BEST-ATTACK-OPTION-62): off by default; Enter or an arrow switches the one saved value */
 down(1);assert(!strcmp(best_label,"Always use best attack: Off") && best_attack==0);
 M_Keydown(K_ENTER);M_Draw();assert(best_attack==1 && !strcmp(best_label,"Always use best attack: On"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(best_attack==0 && !strcmp(best_label,"Always use best attack: Off"));
 best_attack=1;M_Draw();assert(!strcmp(best_label,"Always use best attack: On"));best_attack=0;   /* a console change shows at once */
#ifdef AW_PIT_LINK
 /* A linked match locks the row for either saved value. The label and note fit even at the last visible row. */
 {
  int writes=best_writes;
  for(i=0;i<2;i++){
   best_attack=i;pit_owns=1;best_y=reason_y=0;drawn[0]=0;M_Draw();
   assert(best_y>=150 && reason_y>best_y+5 && reason_y+5<=169);
   assert(!strstr(drawn,"Always use best attack: On") && !strcmp(help,"Up/Down: settings   Esc: back"));
   M_Keydown(K_ENTER);M_Keydown(K_RIGHTARROW);M_Keydown(K_LEFTARROW);click(100,154);click(100,163);
   assert(best_writes==writes && best_attack==i);
   pit_owns=0;reason_y=0;M_Draw();
   assert(!reason_y && !strcmp(best_label,i?"Always use best attack: On":"Always use best attack: Off"));
   M_Keydown(K_ENTER);assert(best_attack!=i);M_Keydown(K_ENTER);assert(best_attack==i);writes+=2;
  }
  best_attack=0;
 }
#endif
 /* Plant and mushroom picking (PLANT-PICK-DIRECT-DEFAULT-69): AmiWind by default; Enter or an arrow switches the one
  * saved value to Original and back; a console change (aw_plant_pick, dbg plantpick) shows at once */
 down(1);assert(!strcmp(plants_label,"Plant and mushroom picking: AmiWind") && plant_pick==1 && scroll_top==10 && highlight_y==150);
 M_Keydown(K_ENTER);M_Draw();assert(plant_pick==0 && !strcmp(plants_label,"Plant and mushroom picking: Original"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(plant_pick==1 && !strcmp(plants_label,"Plant and mushroom picking: AmiWind"));
 plant_pick=0;M_Draw();assert(!strcmp(plants_label,"Plant and mushroom picking: Original"));plant_pick=1;
 down(1);assert(scroll_total==22 && scroll_top==11 && highlight_y==150); /* Autosave history (22 rows: topic colours, alchemy window, name labels, best attack, plant picking, text box, difficulty, console stream, title menu, additional settings; no reading font) */
 /* Difficulty (COMBAT-DIFFICULTY-NOT-SCALED-69): 0 by default; Right / Left step 10 (Shift 1) within
  * -100 to 100, Enter back to 0; a console change (aw_difficulty, dbg difficulty) shows at once */
 down(1);assert(!strcmp(difficulty_label,"Difficulty: 0") && difficulty==0 && scroll_top==12 && highlight_y==150);
 M_Keydown(K_RIGHTARROW);M_Draw();assert(difficulty==10 && !strcmp(difficulty_label,"Difficulty: 10"));
 for(i=0;i<12;i++)M_Keydown(K_RIGHTARROW);
 M_Draw();assert(difficulty==100 && !strcmp(difficulty_label,"Difficulty: 100"));
 for(i=0;i<25;i++)M_Keydown(K_LEFTARROW);
 M_Draw();assert(difficulty==-100 && !strcmp(difficulty_label,"Difficulty: -100"));
 M_Keydown(K_ENTER);M_Draw();assert(difficulty==0 && !strcmp(difficulty_label,"Difficulty: 0"));
 difficulty=-30;M_Draw();assert(!strcmp(difficulty_label,"Difficulty: -30"));difficulty=0;
 /* Console stream (DEBUG-TEXT-STREAM-SWITCH-73), above the title style: On by default; Enter or Right steps the one saved value
  * (dbg consolestream) down, On, Off, Silent, On again; Left the other way; a console change shows at once */
 down(1);assert(!strcmp(stream_label,"Console stream: On") && scroll_top==13 && highlight_y==150);
 M_Keydown(K_ENTER);M_Draw();assert(console_stream==1 && stream_sets==1 && !strcmp(stream_label,"Console stream: Off"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(console_stream==0 && !strcmp(stream_label,"Console stream: Silent"));
 M_Keydown(K_ENTER);M_Draw();assert(console_stream==2 && !strcmp(stream_label,"Console stream: On"));
 M_Keydown(K_LEFTARROW);assert(console_stream==0);M_Keydown(K_LEFTARROW);assert(console_stream==1);
 M_Keydown(K_LEFTARROW);assert(console_stream==2 && stream_sets==6);
 console_stream=1;M_Draw();assert(!strcmp(stream_label,"Console stream: Off"));console_stream=2;
 /* Title menu (TITLE-MENU-STYLE-SETTING-77): the title menu's style (2 here, set by main); Enter and Right
  * the next style (1, 2, 3, 1), Left the other way, each setting every flag of its preset; a flag set by hand reads
  * Custom, whose Enter is 3, the default */
 {
  int writes=config_writes;
  down(1);assert(!strcmp(title_label,"Title menu: 2, at the left") && scroll_top==14 && highlight_y==150);
  M_Keydown(K_ENTER);M_Draw();assert(!strcmp(title_label,"Title menu: 3, centred") && aw_title_box_place.value==1 && aw_title_version_font.value==1);
  M_Keydown(K_RIGHTARROW);M_Draw();assert(!strcmp(title_label,"Title menu: 1, every row") && !aw_title_box_rows.value && !aw_title_box_bar.value);
  M_Keydown(K_LEFTARROW);M_Keydown(K_LEFTARROW);M_Draw();assert(!strcmp(title_label,"Title menu: 2, at the left") && !aw_title_box_place.value);
  Cvar_SetValue("aw_title_box_bottom",150);M_Draw();assert(!strcmp(title_label,"Title menu: Custom"));
  M_Keydown(K_ENTER);M_Draw();assert(!strcmp(title_label,"Title menu: 3, centred") && aw_title_box_bottom.value==192);
  title_set("2");M_Draw();assert(!strcmp(title_label,"Title menu: 2, at the left") && config_writes==writes);
 }
 /* Additional settings lives at the end of Prefs. The hint follows the archived console value. */
 drawn[0]=0;down(1);assert(strstr(drawn,"Additional AmiWind settings|") && scroll_top==15);
 drawn[0]=0;M_Keydown(K_ENTER);M_Draw();
 assert(strstr(drawn,"Quality of Life|") && strstr(drawn,"Mark stolen items: On|") && highlight_y==84);
 assert(strstr(drawn,"Item details show how many were stolen.|"));
 drawn[0]=0;M_Keydown(K_ENTER);M_Draw();assert(!stolenhint.value && strstr(drawn,"Mark stolen items: Off|"));
 M_Keydown(K_LEFTARROW);assert(stolenhint.value);M_Keydown(K_RIGHTARROW);assert(!stolenhint.value);
 click(100,116);assert(!stolenhint.value);click(100,87);assert(stolenhint.value);
 stolenhint.value=0;drawn[0]=0;M_Draw();assert(strstr(drawn,"Mark stolen items: Off|"));stolenhint.value=1;
 M_Keydown(K_ESCAPE);M_Draw();assert(aw_menu_fullscreen() && scroll_top==15 && highlight_y==150);
 click(100,155);down(1);assert(!strcmp(help,"Enter: back to Prefs"));
 M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen() && highlight_y==150);
 /* Past the last row: Back, which holds; Up returns to the last row, Up past the first to the tabs. */
 down(3);assert(highlight_y==179 && highlight_w==74 && !strcmp(help,"Enter: back to the menu"));
 up(1);assert(highlight_y==150 && highlight_w==280);
 for(i=0;i<24;i++)M_Keydown(K_MWHEELUP);
 M_Draw();assert(scroll_top==0 && highlight_y==9 && highlight_w==66);
 M_Keydown(K_ENTER);M_Draw();assert(highlight_y==36); /* Enter on the tabs: the first row */
 assert(!reading_labels);   /* every Prefs row drawn above, none of them a reading font row */
 click(240,180);assert(key_dest==key_menu && !aw_menu_fullscreen()); /* Back */
 M_Keydown(K_ESCAPE);
 {
  int writes=config_writes;
  stolenhint.next=cvar_vars;cvar_vars=&stolenhint;
  open_options();page(0);down(22);M_Keydown(K_ENTER);M_Keydown(K_ENTER);assert(!stolenhint.value);
  click(240,180);assert(aw_menu_fullscreen() && config_writes==writes);
  M_Keydown(K_ESCAPE);assert(!aw_menu_fullscreen() && config_writes==writes+1);
  cvar_vars=stolenhint.next;stolenhint.value=1;M_Keydown(K_ESCAPE);
 }
}
/* Controls: Mouse sensitivity (default 3.0, 0.5 steps, Shift 0.1, 0.5..10, drag), Invert Y axis,
 * the key bindings: the raw key is captured (W is not turned into Up), a third key replaces both,
 * Escape cancels, Delete clears and the cursor skips planned rows; the combat options. */
static void check_controls(void){
 int i;
 keybindings['w']="+forward";keybindings[K_UPARROW]="+forward";keybindings[K_F9]="aw_quickload";
 open_options();page(2);
 down(1);assert(highlight_y==36 && !strcmp(sens_value,"3.0") && sens_tenths==30);
 assert(!strcmp(help,"Arrows / drag   Shift: fine"));
 M_Keydown(K_RIGHTARROW);assert(sens_tenths==35);M_Keydown(K_LEFTARROW);M_Keydown(K_LEFTARROW);assert(sens_tenths==25);
 keydown[K_SHIFT]=true;M_Keydown(K_RIGHTARROW);keydown[K_SHIFT]=false;assert(sens_tenths==26);
 M_Keydown(K_LEFTARROW);assert(sens_tenths==25);M_Keydown(K_RIGHTARROW);M_Keydown(K_RIGHTARROW);assert(sens_tenths==35);
 M_Keydown(K_HOME);assert(sens_tenths==5);M_Keydown(K_LEFTARROW);assert(sens_tenths==5);
 M_Keydown(K_END);assert(sens_tenths==100);M_Keydown(K_RIGHTARROW);assert(sens_tenths==100);M_Draw();assert(!strcmp(sens_value,"10.0"));
 /* A console value outside the menu's range shows as is; a step brings it back in. */
 sens_tenths=2;M_Draw();assert(!strcmp(sens_value,"0.2"));M_Keydown(K_RIGHTARROW);assert(sens_tenths==5);
 /* The rail: a click sets the nearest 0.5, a drag follows outside the rail, release stops. */
 click(170+38,36+9);assert(sens_tenths==55);keydown[K_MOUSE1]=true;
 AW_MenuMouse(1000,0);mx=319;assert(sens_tenths==100);AW_MenuMouse(-1000,0);mx=0;assert(sens_tenths==5);
 keydown[K_MOUSE1]=false;AW_MenuMouse(100,0);mx=100;assert(sens_tenths==5);
 sens_tenths=30;
 down(1);assert(!strcmp(invert_label,"Invert Y axis: Off"));M_Keydown(K_ENTER);assert(pitch_value<0);M_Draw();
 assert(!strcmp(invert_label,"Invert Y axis: On"));M_Keydown(K_RIGHTARROW);assert(pitch_value>0);
 down(1);assert(highlight_y==74 && !strcmp(help,"Enter: set   Del: clear")); /* Forward */
 M_Keydown(K_ENTER);M_Draw();assert(!strcmp(help,"Press a key   Esc: cancel"));M_Keydown('k');
 assert(!strcmp(keybindings['k'],"+forward") && !*keybindings['w'] && !*keybindings[K_UPARROW]);
 M_Keydown(K_ENTER);M_Keydown(K_ESCAPE);assert(key_dest==key_menu && aw_menu_fullscreen() && !strcmp(keybindings['k'],"+forward"));
 M_Keydown(K_ENTER);M_Keydown('W');assert(!strcmp(keybindings['w'],"+forward") && !strcmp(keybindings['k'],"+forward"));
 M_Keydown(K_DEL);assert(!*keybindings['w'] && !*keybindings['k']);
 for(i=0;i<40;i++)M_Keydown(K_DOWNARROW);
 up(1);assert(highlight_y==150 && scroll_total==34 && scroll_top==27); /* Reset to defaults is the last row (Stats, Magic and Sneak rows, the Sneak key and Melee hits options included) */
 M_Keydown(K_ENTER);assert(!strcmp(queued,"exec keymaps-default.cfg\n"));changes--;
 /* Melee hits above it (PLAYER-MELEE-MISSES-LOW-CREATURE-73): Exact by default; Enter and the arrows switch Exact /
  * Morrowind cone / Larger hitboxes, the one saved value of dbg combat melee */
 M_Keydown(K_UPARROW);M_Draw();assert(combat_melee==0 && !strcmp(melee_label,"Melee hits: Exact"));
 M_Keydown(K_ENTER);M_Draw();assert(combat_melee==1 && !strcmp(melee_label,"Melee hits: Morrowind cone"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(combat_melee==2 && !strcmp(melee_label,"Melee hits: Larger hitboxes"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(combat_melee==0 && !strcmp(melee_label,"Melee hits: Exact"));
 M_Keydown(K_LEFTARROW);M_Draw();assert(combat_melee==2 && !strcmp(melee_label,"Melee hits: Larger hitboxes"));
 M_Keydown(K_ENTER);M_Draw();assert(combat_melee==0);
 /* Sneak key above it (PLAYER-SNEAK-NOT-HELD-69): Toggle by default; Enter and the arrows switch Toggle / Hold */
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(sneak_toggle==0);M_Draw();M_Keydown(K_RIGHTARROW);assert(sneak_toggle==1);
 /* Weapon sway above it (FP-WEAPON-SWAY-61): Enter and the arrows switch Morrowind stiff / AmiWind groove */
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(fp_sway==1);M_Draw();M_Keydown(K_RIGHTARROW);assert(fp_sway==2);
 /* Blocking, Dice rolls, Combat style above it: Enter and the arrows switch the three options */
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(combat_block==1 && combat_dice==1 && combat_miss==1);
 M_Keydown(K_RIGHTARROW);assert(combat_block==0);
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(combat_dice==0 && combat_miss==1);
 M_Keydown(K_RIGHTARROW);assert(combat_dice==1);
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(combat_miss==0);M_Draw();M_Keydown(K_LEFTARROW);assert(combat_miss==1);
 M_Keydown(K_UPARROW);M_Draw(); /* the planned rows are skipped: Magic (the placeholder window, O) and Stats (P) are bindable like the inventory */
 M_Keydown(K_ENTER);M_Keydown('o');assert(!strcmp(keybindings['o'],"aw_magicmenu"));
 M_Keydown(K_UPARROW);M_Draw();
 M_Keydown(K_ENTER);M_Keydown('p');assert(!strcmp(keybindings['p'],"aw_stats"));
 M_Keydown(K_UPARROW);M_Draw(); /* Inventory */
 M_Keydown(K_ENTER);M_Keydown('i');assert(!strcmp(keybindings['i'],"aw_inventory"));
 M_Keydown(K_UPARROW);M_Draw(); /* Quick load remains independently bindable. */
 M_Keydown(K_ENTER);M_Keydown('q');assert(!strcmp(keybindings['q'],"aw_quickload"));
 M_Keydown(K_ESCAPE);M_Draw();M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);assert(key_dest==key_game);
 for(i=0;i<256;i++)keybindings[i]=NULL;
}
/* Video: fog, reset, far detail, photo mode (closes the menu first, greyed and inert on the title
 * screen or without a running game), area loading, load method, read-ahead buffer, extra RAM. */
static void check_video(void){
 open_options();page(3);
 /* Fog distance auto (REGIONAL-DRAW-DISTANCE-68), on by default: the outdoor row shows the region's distance, greyed
  * and inert (arrows and Enter change nothing, no slider) until Auto is off; then it is set by hand */
 down(1);M_Draw();assert(fog_auto && !strcmp(outdoor_label,"Fog distance outdoors: 540") && outdoor_colour==114);
 M_Keydown('a');M_Keydown(K_ENTER);M_Draw();assert(distance==540 && fog_auto && !strcmp(outdoor_label,"Fog distance outdoors: 540"));
 M_Keydown('s');M_Draw();assert(!strcmp(fog_auto_label,"Fog distance auto: On") && highlight_y==36+19);
 M_Keydown(K_ENTER);M_Draw();assert(!fog_auto && !strcmp(fog_auto_label,"Fog distance auto: Off"));
 M_Keydown('w');M_Draw();assert(outdoor_colour==210);
 M_Keydown('a');assert(distance==530);keydown[K_SHIFT]=true;M_Keydown('D');assert(distance==531);keydown[K_SHIFT]=false;
 M_Keydown('s');M_Keydown(K_ENTER);assert(fog_auto && distance==531);   /* Auto again = the default (each region's own) */
 /* Fog distance indoors (aw_fog_distance_interior, its own value; 300 by default): arrows 10, Enter steps */
 down(1);M_Draw();assert(!strcmp(indoor_label,"Fog distance indoors: 300") && highlight_y==36+2*19);
 M_Keydown(K_RIGHTARROW);assert(fog_indoors==310 && distance==531 && fog_auto);M_Keydown(K_ENTER);assert(fog_indoors==540);
 M_Keydown(K_ENTER);M_Keydown(K_ENTER);assert(fog_indoors==150);M_Keydown(K_ENTER);assert(fog_indoors==300);
 /* Fog in large rooms (aw_fog_large_rooms): on by default, Enter or an arrow switches */
 down(1);M_Draw();assert(!strcmp(room_fog_label,"Fog in large rooms: On"));
 M_Keydown(K_ENTER);M_Draw();assert(fog_large_rooms==0 && !strcmp(room_fog_label,"Fog in large rooms: Off"));
 M_Keydown(K_RIGHTARROW);assert(fog_large_rooms==1);
 /* Far detail: plain names, Enter and the arrows step Full, Light, Strong,
  * Strong + small faces (aw_cull 1, 3, 4, 6); a console-only value reads Custom. */
 down(1);assert(!strcmp(far_label,"Far detail: Strong") && highlight_y==36+4*19);
 M_Keydown(K_ENTER);M_Draw();assert(far_detail==6 && !strcmp(far_label,"Far detail: Strong + small faces"));
 M_Keydown(K_ENTER);M_Draw();assert(far_detail==1 && !strcmp(far_label,"Far detail: Full"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(far_detail==3 && !strcmp(far_label,"Far detail: Light"));
 M_Keydown(K_LEFTARROW);M_Keydown(K_LEFTARROW);assert(far_detail==6);
 far_detail=2;M_Draw();assert(!strcmp(far_label,"Far detail: Custom"));
 M_Keydown(K_RIGHTARROW);assert(far_detail==1);M_Keydown(K_RIGHTARROW);M_Keydown(K_RIGHTARROW);assert(far_detail==4 && far_sets==8);
 /* Fog pass, beside Far detail (aw_fog_rows, RENDER-FOG-RAY-SKIP-75): Rows (1) by default; Enter and either arrow
  * switch it, each a write of the saved setting, and the label follows */
 down(1);assert(!strcmp(fog_rows_label,"Fog pass: Rows") && highlight_y==36+5*19 && !fog_rows_sets);
 M_Keydown(K_ENTER);M_Draw();assert(fog_rows==0 && !strcmp(fog_rows_label,"Fog pass: Classic"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(fog_rows==1 && !strcmp(fog_rows_label,"Fog pass: Rows"));
 M_Keydown(K_LEFTARROW);assert(fog_rows==0);M_Keydown(K_LEFTARROW);assert(fog_rows==1 && fog_rows_sets==4);
 fog_rows=0;M_Draw();assert(!strcmp(fog_rows_label,"Fog pass: Classic"));   /* the console's value is read back */
 fog_rows=1;M_Draw();
 /* Model cache, below Fog pass (aw_cache_peek, MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75): Drawn first (1) by
  * default; Enter and either arrow switch it, each a write of the saved setting, and the label follows */
 down(1);assert(!strcmp(cache_peek_label,"Model cache: Drawn first") && highlight_y==36+6*19 && !cache_peek_sets);
 M_Keydown(K_ENTER);M_Draw();assert(cache_peek==0 && !strcmp(cache_peek_label,"Model cache: Classic"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(cache_peek==1 && !strcmp(cache_peek_label,"Model cache: Drawn first"));
 M_Keydown(K_LEFTARROW);assert(cache_peek==0);M_Keydown(K_LEFTARROW);assert(cache_peek==1 && cache_peek_sets==4);
 cache_peek=0;M_Draw();assert(!strcmp(cache_peek_label,"Model cache: Classic"));   /* the console's value is read back */
 cache_peek=1;M_Draw();
 down(1);photo_available=0;M_Draw();assert(!strcmp(photo_label,"Photo mode") && photo_colour==114);
 M_Keydown(K_ENTER);assert(key_dest==key_menu && !photo_sets);
 photo_available=1;M_Draw();assert(photo_colour==210 && highlight_y==36+6*19);   /* the list scrolled by one */
 M_Keydown(K_ENTER);assert(key_dest==key_game && photo_on && photo_sets==1 && !aw_menu_fullscreen());
 open_options();down(8);assert(!strcmp(photo_label,"Leave photo mode")); /* the page is kept */
 M_Keydown(K_ENTER);assert(key_dest==key_game && !photo_on && photo_sets==2);
 open_options();down(9);M_Keydown(K_ENTER);assert(!frozen_loading); /* Area loading */
 M_Keydown(K_LEFTARROW);assert(frozen_loading);M_Keydown(K_RIGHTARROW);assert(!frozen_loading);
 click(100,36+6*19+18);assert(frozen_loading); /* final pixel of the loading row (the list scrolled by two) */
 down(1);M_Keydown(K_ENTER);M_Draw();assert(AW_CellChangeMethod()==2);
 down(1);M_Keydown(K_ENTER);assert(AW_StreamOption(1,0)==256);
 M_Keydown(K_RIGHTARROW);assert(AW_StreamOption(1,0)==512);
 down(1);M_Keydown(K_ENTER);M_Draw();assert(autoram==0 && scroll_total==13 && scroll_top==5); /* Extra RAM: Off (13 rows: the indoor fog rows, Fog pass, Model cache and Tree crowns) */
 M_Keydown(K_RIGHTARROW);assert(autoram==1);M_Keydown(K_LEFTARROW);assert(autoram==0);M_Keydown(K_ENTER);assert(autoram==1);
 /* Tree crowns, the last row (TREES-DEPTH-56): original (0, the default), fast (1), sprite (2), round again */
 down(1);assert(tree_crowns==0);M_Keydown(K_ENTER);assert(tree_crowns==1);M_Keydown(K_RIGHTARROW);assert(tree_crowns==2);
 M_Keydown(K_RIGHTARROW);assert(tree_crowns==0);M_Keydown(K_LEFTARROW);assert(tree_crowns==2);M_Keydown(K_ENTER);
 assert(tree_crowns==0);
 M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);
}
/* The title screen: the same panel; Photo mode greyed and inert. */
static void check_title_options(void){
 front();M_Keydown(K_DOWNARROW);M_Keydown(K_DOWNARROW);M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen());
 /* the Video page is kept, the focus on its tab: the 8th row down is Photo mode (the list scrolled by one to show it;
  * a greyed row has no highlight of its own), greyed, and Enter does nothing */
 photo_colour=0;down(8);assert(scroll_top==1 && photo_colour==114);M_Keydown(K_ENTER);assert(photo_sets==2 && key_dest==key_menu);
 M_Keydown(K_ESCAPE);M_Draw();assert(!aw_menu_fullscreen() && key_dest==key_menu);
 M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen()); /* Options stays selected on the title */
 AW_MenuMouse(10000,10000);M_Draw();AW_MenuMouse(-10000,-10000);M_Draw(); /* the pointer stays on the screen */
 M_Keydown(K_ESCAPE);
}
/* TITLE-MENU-SCROLL-LIST-77: the title menu keeps the v0.0.76 box at every UI font size (the fallback font, 12, 14 the
 * default, 16): four rows 16 lines high (18 at 16 px) ending at 192, the box 4 lines around them, its top where
 * v0.0.76 had it (192-4*16-4 = 124, 116 at 16 px). Its six rows scroll inside it with the menus' scrollbar on the
 * box's right edge. The keys move the selection, wrapping, and the window follows it; the wheel and the bar (its
 * arrows, its rail, its thumb held and dragged) move the window and never wrap, the selection kept in view (the row
 * under a shown pointer); a click on a row picks the row shown there; Options closed comes back to Options in view.
 * Fails on the code before (44aeb136ad): a box of five rows, 16 or 18 lines taller, its top at 108 or 98, no bar.
 * EXTRAS-MENU-54: the fifth row of six, Extras, is a row like the others since it opens the Vivec Arena's pages
 * (MULTIPLAYER-ARENA-DUEL-76): the keys, the wheel, the bar, the pointer and a click reach it. Fails on the code before
 * (e5f6f2aeae): greyed, never selected. */
static void check_title_scroll(void){
 static const int sizes[]={0,12,14,16};
 int s,h,top,bar,before,opens,row;
 sv.active=false;
 for(s=0;s<4;s++){
  ui_font_size=sizes[s];h=sizes[s]>=16?18:16;top=192-4*h;   /* v0.0.76: front_top() = 192-4*front_height() */
  bar=96+6;   /* front_width() is 96 (the widest label, 9 letters of 7, + 16 is less); the bar right of the rows */
  front();mx=160;my=63;drawn[0]=0;scroll_draws=0;title_box_y=title_box_h=-1;M_Draw();
  assert(title_box_y==top-4 && title_box_h==4*h+8 && title_box_y+title_box_h==196);   /* the v0.0.76 box, no taller */
  assert(strstr(drawn,"New game|Load game|Options|Credits|") && !strstr(drawn,"Exit game"));   /* four rows shown */
  assert(scroll_draws==1 && scroll_x==bar && scroll_y==top && scroll_h==4*h && scroll_total==6 && scroll_visible==4);
  assert(scroll_top==0 && scroll_x+10+4==8+title_box_w);   /* inside the frame: 4 lines from its right, as the rows from its left */
  assert(highlight_y==top);   /* New game */
  /* the keys: Down to Credits, the window stays; Down to Extras, the window follows it; Down to Exit game, the bottom
   * row (TITLE-MENU-EXIT-LAST-78), the window scrolls to the last; Down wraps to New game and the window with it; Up
   * wraps back to Exit game; Tab moves as Down */
  down(3);assert(highlight_y==top+3*h && scroll_top==0);
  extras_colour=-1;down(1);assert(highlight_y==top+3*h && scroll_top==1 && extras_colour==210);
  drawn[0]=0;down(1);assert(highlight_y==top+3*h && scroll_top==2);
  assert(strstr(drawn,"Options|Credits|Extras|Exit game|") && !strstr(drawn,"Load game"));
  down(1);assert(highlight_y==top && scroll_top==0);
  up(1);assert(highlight_y==top+3*h && scroll_top==2);
  M_Keydown(K_TAB);M_Draw();assert(highlight_y==top && scroll_top==0);
  /* the wheel, the pointer hidden (a key hides it): one row at a time, the selection kept in view, no wrap */
  up(1);
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==1 && highlight_y==top+3*h);   /* Extras: Exit game left the view */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top+3*h);   /* Credits: so did Extras */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top+3*h);   /* the first window: no wrap */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1 && highlight_y==top+2*h);   /* Credits stays selected */
  drawn[0]=0;extras_colour=-1;
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==2 && highlight_y==top+h);   /* Credits still */
  assert(strstr(drawn,"Options|Credits|Extras|Exit game|") && extras_colour==210);   /* Extras seen, in the active ink */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==2 && highlight_y==top+h);   /* the last window: no wrap */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==1 && highlight_y==top+2*h);
  /* the pointer shown over the first row shown: after the wheel the row under it is the selected one */
  AW_MenuMouse(40-mx,top+h/2-my);mx=40;my=top+h/2;M_Draw();assert(highlight_y==top && scroll_top==1);   /* Load game */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top);   /* New game under it now */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1 && highlight_y==top);   /* Load game again */
  /* the bar: its upper arrow steps up one row, its lower arrow down one; the rail below the thumb puts the thumb there
   * (the last window: New game left the view, its first row, Options, is the nearest) */
  click(bar+5,top+4);M_Draw();assert(scroll_top==0);
  click(bar+5,top+4*h-4);M_Draw();assert(scroll_top==1);
  click(bar+5,top+4);M_Draw();assert(scroll_top==0);
  row=AW_UIScrollHit(bar+5,top+4*h-12,bar,top,4*h,6,4,0);assert(row==2);
  click(bar+5,top+4*h-12);M_Draw();assert(scroll_top==2 && highlight_y==top);
  click(bar+5,top+4);M_Draw();assert(scroll_top==1);
  /* the thumb held (a press on it does not move it) and dragged up past the bar's top: the first window; down past its
   * bottom: the last; released, a move scrolls nothing */
  click(bar+5,top+2*h);M_Draw();assert(scroll_top==1);
  keydown[K_MOUSE1]=true;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==0);
  AW_MenuMouse(0,400);my=199;M_Draw();assert(scroll_top==2 && highlight_y==top);   /* Options, in view all along */
  keydown[K_MOUSE1]=false;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==2);
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==1);
  /* a click on a row picks the row shown there (the window at 1): the first, Load game, its browser; the third,
   * Credits, the choice of credits (AMIWIND-CREDITS-PAGE-77), which Escape leaves for Credits still in view; the last,
   * Extras, its page, which Escape leaves for Extras still in view; the second, Options, whose Escape comes back to
   * Options in view. Exit game, the bottom row (TITLE-MENU-EXIT-LAST-78), is clicked in the last window below */
  before=save_opens;click(40,top+1);assert(save_opens==before+1 && AW_MenuFrontEnd());
  before=changes;click(40,top+2*h+h/2);mx=100;my=144;   /* the choice puts the pointer on Morrowind */
  drawn[0]=0;M_Draw();assert(changes==before && strstr(drawn,"View credits for|") && !AW_MenuFrontEnd());
  M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && scroll_top==1 && highlight_y==top+2*h);
  before=changes;opens=save_opens;click(40,top+4*h-1);mx=160;my=54+9;drawn[0]=0;M_Draw();   /* its page: the pointer on its row */
  assert(changes==before && save_opens==opens && !strncmp(drawn,"Extras|Vivec Arena|Back|",24) && !AW_MenuFrontEnd());
  M_Keydown(K_ESCAPE);highlight_y=-1;M_Draw();
  assert(AW_MenuFrontEnd() && scroll_top==1 && highlight_y==top+3*h);   /* Extras lit */
  click(40,top+h+2);assert(aw_menu_fullscreen());mx=160;my=100;   /* Options puts the pointer at 160,100 */
  M_Keydown(K_ESCAPE);M_Draw();assert(!aw_menu_fullscreen() && AW_MenuFrontEnd() && scroll_top==1 && highlight_y==top+h);
  /* EXTRAS-MENU-54: the wheel to the last window, Options kept; the pointer over Extras lights it and a click opens its
   * page; the wheel under the pointer selects the row that comes under it; Exit game, the bottom row, clicked: its
   * question, which Escape leaves for Exit game still in view; the keys from there wrap both ways */
  drawn[0]=0;extras_colour=-1;M_Keydown(K_MWHEELDOWN);M_Draw();
  assert(scroll_top==2 && highlight_y==top && strstr(drawn,"Options|Credits|Extras|Exit game|") && extras_colour==210);
  AW_MenuMouse(40-mx,top+2*h+h/2-my);mx=40;my=top+2*h+h/2;highlight_y=-1;M_Draw();   /* over Extras */
  assert(highlight_y==top+2*h && extras_colour==210);
  before=changes;opens=save_opens;M_Keydown(K_MOUSE1);mx=160;my=54+9;drawn[0]=0;M_Draw();
  assert(changes==before && save_opens==opens && !AW_MenuFrontEnd() && !strncmp(drawn,"Extras|",7));
  M_Keydown(K_ESCAPE);highlight_y=-1;M_Draw();assert(AW_MenuFrontEnd() && scroll_top==2 && highlight_y==top+2*h);
  AW_MenuMouse(40-mx,top+2*h+h/2-my);mx=40;my=top+2*h+h/2;
  M_Keydown(K_MWHEELUP);highlight_y=-1;M_Draw();assert(scroll_top==1 && highlight_y==top+2*h);   /* Credits under it */
  M_Keydown(K_MWHEELDOWN);highlight_y=-1;M_Draw();assert(scroll_top==2 && highlight_y==top+2*h);   /* Extras again */
  click(40,top+3*h+h/2);mx=100;my=144;   /* Exit game; the question puts the pointer on its Cancel */
  drawn[0]=0;M_Draw();assert(strstr(drawn,"Exit the game?") && !AW_MenuFrontEnd());
  M_Keydown(K_ESCAPE);highlight_y=-1;M_Draw();assert(AW_MenuFrontEnd() && scroll_top==2 && highlight_y==top+3*h);
  /* the pointer on Exit game: the wheel up puts Extras under it, the wheel down Exit game again */
  AW_MenuMouse(40-mx,top+3*h+h/2-my);mx=40;my=top+3*h+h/2;
  M_Keydown(K_MWHEELUP);highlight_y=-1;M_Draw();assert(scroll_top==1 && highlight_y==top+3*h);   /* Extras under it */
  M_Keydown(K_MWHEELDOWN);highlight_y=-1;M_Draw();assert(scroll_top==2 && highlight_y==top+3*h);   /* Exit game under it */
  highlight_y=-1;down(1);assert(scroll_top==0 && highlight_y==top);   /* New game */
  highlight_y=-1;up(1);assert(scroll_top==2 && highlight_y==top+3*h);   /* Exit game */
  /* no game data for New game (greyed, skipped by the keys): Up from Load game wraps past it to Exit game */
  intro_missing=1;front();M_Keydown(K_DOWNARROW);M_Keydown(K_UPARROW);M_Draw();assert(scroll_top==2 && highlight_y==top+3*h);
  intro_missing=0;
 }
 ui_font_size=14;
 /* the pause menu is not this list: its seven rows and no bar; the wheel there moves the selection as Down */
 key_dest=key_game;sv.active=true;M_ToggleMenu_f();scroll_draws=0;M_Draw();assert(!AW_MenuFrontEnd() && !scroll_draws);
 assert(highlight_y==54);M_Keydown(K_MWHEELDOWN);M_Draw();assert(highlight_y==54+PAUSE_H && !scroll_draws);
 M_Keydown(K_ESCAPE);assert(key_dest==key_game);sv.active=false;
}
/* AMIWIND-CREDITS-PAGE-77: the pages of the credits file as this test reads it on its own (its "== Title" lines and the
 * lines after each, the empty ones at a page's end dropped) */
static char page_title[2][40],page_lines[2][64][208];static int page_count,page_n[2];
static void read_pages(const char *path){
 FILE *f=fopen(path,"rb");char line[256];int page=-1;size_t n;
 assert(f);
 while(fgets(line,sizeof(line),f)){
  n=strlen(line);while(n && (line[n-1]=='\n' || line[n-1]=='\r'))line[--n]=0;
  if(!strncmp(line,"== ",3)){page++;assert(page<2 && n<40);strcpy(page_title[page],line+3);page_n[page]=0;continue;}
  if(page<0)continue;
  assert(page_n[page]<64 && n<208);strcpy(page_lines[page][page_n[page]++],line);
 }
 fclose(f);page_count=page+1;
 for(page=0;page<page_count;page++)while(page_n[page] && !page_lines[page][page_n[page]-1][0])page_n[page]--;
}
/* the rows a page should show at this size: each line wrapped to the 276 pixels of the text column, an empty line an
 * empty row; and each line is its rows joined by a space again (whole words, nothing cut or lost) */
static char want_rows[128][128],seen_rows[128][128];
static int want(int page){
 int i,first,n=0;const char *s;char joined[256];
 for(i=0;i<page_n[page];i++){
  s=page_lines[page][i];
  if(!*s){assert(n<128);want_rows[n++][0]=0;continue;}
  first=n;
  while(*s){assert(n<128);s=AW_UILine(s,276,want_rows[n],128);n++;}
  joined[0]=0;
  for(;first<n;first++){if(joined[0])strcat(joined," ");strcat(joined,want_rows[first]);}
  assert(!strcmp(joined,page_lines[page][i]));
 }
 return n;
}
/* every row of the open page, read off the screen while it is scrolled to its end a row at a time (Down); the count */
static int seen(int h){
 int i,r,top,last=-1,total=0;
 for(i=0;i<128;i++)seen_rows[i][0]=0;
 M_Keydown(K_HOME);
 for(;;){
  credit_count=0;scroll_draws=0;M_Draw();
  top=scroll_draws?scroll_top:0;total=scroll_draws?scroll_total:credit_count;
  for(i=0;i<credit_count;i++){
   assert(credit_rows[i].h==h && credit_rows[i].y>=36 && (credit_rows[i].y-36)%h==0);
   assert(credit_rows[i].y+h<=36+(132/h)*h);   /* inside the list, above the group box's bottom (174) */
   r=top+(credit_rows[i].y-36)/h;assert(r<128);strcpy(seen_rows[r],credit_rows[i].text);
  }
  if(top==last)break;
  last=top;M_Keydown(K_DOWNARROW);
 }
 return total;
}
static int lit_at(int x,int y){int i;for(i=0;i<lits;i++)if(lit_x[i]==x && lit_y[i]==y)return 1;return 0;}
/* the open page's tab is lit: its fill (a framed button), or the console-glyph button lit */
static int tab_lit(int page){return lit_at(8+page*154+3,6+3) || small_lit==8+page*154;}
static void draw_credits(void){drawn[0]=0;lits=0;small_lit=-1;credit_count=0;scroll_draws=0;full_box=0;help[0]=0;M_Draw();}
/* AMIWIND-CREDITS-PAGE-77: Credits opens a choice, "View credits for": Morrowind (lit at the opening) queues the credits
 * video and the choice stays; AmiWind opens the pages: page 1 the file's first page, page 2 its second, every row the
 * file's line wrapped at its spaces, read off the screen to the end; the keys, the wheel, the bar's arrows, a rail click
 * and the thumb dragged scroll it, never past an end; Left/Right, Tab and a tab click switch pages; Back, Escape, Enter
 * and Backspace go back to the choice, AmiWind lit; Escape there is the title menu, Credits selected and in view. At
 * every UI font size (the fallback, 12, 14, 16) everything is on the 320x200 screen, no row wider than its column, the
 * help line inside its room, a page title too wide for its tab in the console glyphs. The file is read once. Fails on
 * the code before: Credits queued the video at once, no choice, no pages. */
static void check_credits(void){
 static const int sizes[]={0,12,14,16};
 int s,h,top,shown,bar_h,n,i,last,before,row,thumb;
 read_pages(credits_path);assert(page_count==2 && !strcmp(page_title[0],"AmiWind") && page_n[0]==16);
 sv.active=false;
 for(s=0;s<4;s++){
  ui_font_size=sizes[s];h=sizes[s]>=16?18:16;top=192-4*h;shown=132/h;bar_h=shown*h;
  front();mx=160;my=63;
  down(3);before=changes;M_Keydown(K_ENTER);draw_credits();
  assert(strstr(drawn,"View credits for|Morrowind|AmiWind|") && !AW_MenuFrontEnd() && changes==before);
  assert(lit_at(51,135) && !lit_at(169,135) && credits_opens==1);   /* Morrowind lit; the file read at the first opening */
  mx=100;my=144;
  M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && highlight_y==top+3*h && scroll_top==0);
  /* by a click on the row this time; Morrowind: the video queued, the choice still there */
  click(40,top+3*h+h/2);mx=100;my=144;draw_credits();assert(strstr(drawn,"View credits for|") && changes==before);
  M_Keydown(K_ENTER);assert(changes==before+1 && !strcmp(queued,"aw_title_credits\n"));
  draw_credits();assert(strstr(drawn,"View credits for|") && lit_at(51,135) && !AW_MenuFrontEnd());
  /* Right: AmiWind lit; Enter: page 1, edge to edge, both tabs, the first lit, Back */
  M_Keydown(K_RIGHTARROW);draw_credits();assert(lit_at(169,135) && !lit_at(51,135));
  M_Keydown(K_ENTER);draw_credits();
  assert(full_box==1 && changes==before+1 && !AW_MenuFrontEnd() && strstr(drawn,"AmiWind|Based on and thanks|"));
  assert(strstr(drawn,"|Back|") && tab_lit(0) && !tab_lit(1) && help[0] && AW_UIWidth(help)<=232-16);
  assert(scroll_draws==1 && scroll_x==296 && scroll_y==36 && scroll_h==bar_h && scroll_visible==shown && scroll_top==0);
  /* page 1: every row the file's, in order, to its end */
  n=want(0);assert(seen(h)==n && n>shown);
  for(i=0;i<n;i++)assert(!strcmp(seen_rows[i],want_rows[i]));
  last=n-shown;assert(scroll_top==last);
  M_Keydown(K_DOWNARROW);M_Draw();assert(scroll_top==last);   /* the end: no further */
  M_Keydown(K_HOME);M_Draw();assert(scroll_top==0);
  M_Keydown(K_UPARROW);M_Draw();assert(scroll_top==0);   /* the top: no further */
  M_Keydown(K_PGDN);M_Draw();assert(scroll_top==(shown-1<last?shown-1:last));
  M_Keydown(K_END);M_Draw();assert(scroll_top==last);
  M_Keydown(K_PGUP);M_Draw();assert(scroll_top==(last-shown+1>0?last-shown+1:0));
  M_Keydown(K_HOME);M_Draw();
  /* the wheel, a row at a time, the ends kept */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1);
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0);
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0);
  /* the bar: the lower arrow a row down, the upper one up, a rail click puts the thumb there */
  click(301,36+bar_h-4);M_Draw();assert(scroll_top==1);
  click(301,36+4);M_Draw();assert(scroll_top==0);
  row=AW_UIScrollHit(301,36+bar_h-12,296,36,bar_h,n,shown,0);assert(row>0);
  click(301,36+bar_h-12);M_Draw();assert(scroll_top==row);
  /* the thumb held (a press on its middle leaves it there) and dragged past the bar's top: the first row; past its
   * bottom: the last window; released, a move scrolls nothing */
  {int start,length,rail=bar_h-20,range=n-shown;length=rail*shown/n;if(length<8)length=8;if(length>rail)length=rail;
   start=10+(range?(rail-length)*row/range:0);thumb=36+start+length/2;}
  i=AW_UIScrollHit(301,thumb,296,36,bar_h,n,shown,row);assert(i==row || i==row-1 || i==row+1);
  click(301,thumb);M_Draw();assert(scroll_top==i);
  keydown[K_MOUSE1]=true;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==0);
  AW_MenuMouse(0,400);my=199;M_Draw();assert(scroll_top==last);
  keydown[K_MOUSE1]=false;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==last);
  /* Right: page 2 from its top, its tab lit; its rows the file's second page, the thanks among them */
  M_Keydown(K_RIGHTARROW);draw_credits();assert(tab_lit(1) && !tab_lit(0) && scroll_top==0);
  n=want(1);assert(seen(h)==n && n>shown);
  for(i=0;i<n;i++)assert(!strcmp(seen_rows[i],want_rows[i]));
  for(i=0;i<n && strcmp(seen_rows[i],"Thanks");i++){}
  assert(i+2<n && !strncmp(seen_rows[i+2],"ChaosWhisperer and the SAKU",27));
  for(i=0;i<n && strcmp(seen_rows[i],"The beta testers");i++){}
  assert(i<n);
  /* Tab and Left go round the two pages; a click on a tab picks its page */
  M_Keydown(K_TAB);draw_credits();assert(tab_lit(0));
  M_Keydown(K_LEFTARROW);draw_credits();assert(tab_lit(1));
  click(8+10,6+5);draw_credits();assert(tab_lit(0) && scroll_top==0);
  /* Back: the choice, AmiWind lit; Enter: the pages; Escape, Enter and Backspace: the choice again */
  click(232+10,176+5);mx=219;my=144;draw_credits();assert(strstr(drawn,"View credits for|") && lit_at(169,135));
  M_Keydown(K_ENTER);draw_credits();assert(full_box==1);
  M_Keydown(K_ESCAPE);draw_credits();assert(strstr(drawn,"View credits for|") && lit_at(169,135));
  M_Keydown(K_ENTER);M_Keydown(K_ENTER);draw_credits();assert(strstr(drawn,"View credits for|"));
  M_Keydown(K_ENTER);M_Keydown(K_BACKSPACE);draw_credits();assert(strstr(drawn,"View credits for|"));
  /* Escape on the choice: the title menu, Credits selected and in view */
  M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && highlight_y==top+3*h && scroll_top==0);
  assert(changes==before+1);   /* no other command queued */
 }
 assert(credits_opens==1);   /* read once a session, at the choice's first opening */
 ui_font_size=14;
}
/* the credits file missing or refused (ROWS the start of the first row, TITLES the tabs drawn): the choice still opens;
 * AmiWind shows its pages, or one page, AmiWind, saying the file is not there */
static void check_credits_absent(const char *rows_start,const char *titles){
 front();mx=160;my=63;down(3);M_Keydown(K_ENTER);M_Keydown(K_RIGHTARROW);M_Keydown(K_ENTER);draw_credits();
 assert(full_box==1 && strstr(drawn,titles) && credit_count>=1 && !strncmp(credit_rows[0].text,rows_start,strlen(rows_start)));
 M_Keydown(K_RIGHTARROW);M_Keydown(K_LEFTARROW);draw_credits();assert(strstr(drawn,titles));
 M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && credits_opens==1);
}
/* DBG-NEWGAME-MAINMENU-ALIASES-77: the keys as keys.c gives them (a video takes Escape first and ends; an open world
 * window takes its keys, Escape closing it unless it holds it; the menu has them as key_menu; in play Escape opens the
 * menu), and the scripted input (aw_menudelay.c AW_ScriptKey) given at once, or held until the test gives it (dbg
 * menudelay), its done function called then as the frame that gives it calls it */
static int movie_on,world_open,world_holds,key_presses,hold_keys,held_key;
static void (*menu_given)(int tag);
void Key_Event(int key,qboolean down){
 if(!down)return;
 key_presses++;
 if(movie_on){if(key==K_ESCAPE)movie_on=0;return;}
 if(world_open){if(key==K_ESCAPE && !world_holds){world_open=0;key_dest=key_game;}return;}
 if(key_dest==key_menu){M_Keydown(key);return;}
 if(key_dest==key_game && key==K_ESCAPE)M_ToggleMenu_f();
}
int AW_ScriptKey(int key,int shift,int tag){
 assert(tag==AW_SI_MENU && !shift);
 if(hold_keys){assert(!held_key);held_key=key;return 0;}
 Key_Event(key,true);Key_Event(key,false);return 1;
}
void AW_ScriptOnDone(int tag,void (*fn)(int tag)){if(tag==AW_SI_MENU)menu_given=fn;}
int AW_ScriptBusy(void){return held_key!=0;}
int AW_MovieActive(void){return movie_on;}
int AW_WorldUIActive(void){return world_open;}
const char *AW_WorldUIName(void){return world_open?"inventory":"";}
static int give_held(void){int k=held_key;if(!k)return 0;held_key=0;Key_Event(k,true);Key_Event(k,false);menu_given(AW_SI_MENU);return 1;}
static void words(const char *what,const char *label){printed_n=0;printed[0]=0;key_presses=0;AW_MenuScriptWords(what,label);}
static int said(const char *s){return strstr(printed,s)!=NULL;}
static int lines_said(void){int n=0;const char *p;for(p=printed;*p;p++)n+=*p=='\n';return n;}
/* the rectangle menurows gave a row, tab or button (KIND N) */
static int said_rect(const char *kind,int n,int r[4]){
 char key[32];const char *p;
 sprintf(key,"Menu %s %d: ",kind,n);p=strstr(printed,key);
 return p && sscanf(p+strlen(key),"%d %d %d %d",&r[0],&r[1],&r[2],&r[3])==4;
}
/* DBG-NEWGAME-MAINMENU-ALIASES-77: dbg menurows names the open screen and each row, tab or button with the rectangle it
 * is drawn in (the pointer over each shown title row lights that row at that rectangle, at every UI font size; the bar
 * where it is drawn), enabled or greyed and the selected one. dbg menu pick LABEL presses the menu's own keys, the
 * shorter way round to the row (the wrap as the keys go), then Enter, and says what is open
 * then; a greyed row, a row the screen does not have, Options and a video are refused with nothing pressed;
 * the console with the keys fails. dbg exitmenu presses Escape until play has the keys (a video skipped, Options, the
 * pause menu, a world window closed), stops on the title menu with no game (refused when there was nothing to close),
 * and fails when Escape changes nothing. Held keys (dbg menudelay) go on from the done function, one at a time; a second
 * word meanwhile is refused; a goal whose key was dropped is replaced. Fails on the code before: no such words. */
static void check_menu_script(void){
 static const int sizes[]={0,12,14,16};
 int s,h,top,i,r[4],before;
 assert(menu_given);
 /* the title menu at every UI font size: the rows where they are drawn */
 sv.active=false;intro_missing=0;
 for(s=0;s<4;s++){
  ui_font_size=sizes[s];h=sizes[s]>=16?18:16;top=192-4*h;
  front();mx=160;my=63;M_Draw();words("menurows","");
  assert(said("Menu rows: the title menu, keys menu\n") && lines_said()==10 && !key_presses);
  sprintf(drawn,"Menu box: 8 %d 108 %d, style 2\n",top-4,4*h+8);assert(said(drawn));   /* (main sets style 2) */
  assert(said("menu font \"AmiWind v" AMIWIND_VERSION "\"\n"));
  assert(said("\"New game\"\n") && strstr(printed,"Menu row 1: 12 ") && said("enabled selected \"New game\"\n"));
  assert(said("Menu row 5: not shown enabled \"Extras\"\n") && said("Menu row 6: not shown enabled \"Exit game\"\n"));
  for(i=1;i<=4;i++){
   assert(said_rect("row",i,r) && r[0]==12 && r[1]==top+(i-1)*h && r[2]==88 && r[3]==h);
   AW_MenuMouse(r[0]+r[2]/2-mx,r[1]+r[3]/2-my);mx=r[0]+r[2]/2;my=r[1]+r[3]/2;highlight_y=-1;M_Draw();
   assert(highlight_x==r[0] && highlight_y==r[1] && highlight_w==r[2]);
  }
  sprintf(drawn,"Menu scroll: rows 1 to 4 of 6 shown, bar 102 %d 10 %d\n",top,4*h);assert(said(drawn));
  scroll_draws=0;M_Draw();assert(scroll_draws==1 && scroll_x==102 && scroll_y==top && scroll_h==4*h);
  drawn[0]=0;
 }
 ui_font_size=14;h=16;top=128;
 /* refused on the title, nothing pressed: a row it does not have, exitmenu with nothing to close */
 front();mx=160;my=63;
 words("pick","Nothing");assert(said("menu pick: REFUSED: Nothing: no such row on the title menu (dbg menurows names them)\n") && !key_presses);
 words("exitmenu","");assert(said("exitmenu: REFUSED: the title menu: no game: use dbg newgame\n") && !key_presses);
 intro_missing=1;front();
 words("pick","New game");assert(said("menu pick: REFUSED: New game: greyed (this image has no opening for a new game)\n") && !key_presses);
 intro_missing=0;front();
 /* Exit game, the bottom row, from New game: Up (the wrap is the shorter way), Enter; its question; Cancel by its label */
 words("pick","exit_GAME");
 assert(key_presses==2 && said("menu pick: done: Exit game: the question \"Exit the game?\" (Cancel / Exit)\n") && lines_said()==1);
 words("menurows","");assert(said("Menu rows: the question \"Exit the game?\" (Cancel / Exit), keys menu\n"));
 assert(said("Menu button 1: 48 132 106 25 enabled selected \"Cancel\"\n") && said("Menu button 2: 166 132 106 25 enabled \"Exit\"\n"));
 before=quit;words("pick","Cancel");assert(key_presses==1 && said("menu pick: done: Cancel: the title menu\n") && quit==before);
 words("menurows","");assert(said("Menu row 6: 12 176 88 16 enabled selected \"Exit game\"\n") && said("rows 3 to 6 of 6"));
 /* Options from Exit game: three rows either way, so Down (New game, Load game, Options), Enter; Options refuses a
  * pick; exitmenu: Escape, the title menu */
 words("pick","Options");assert(key_presses==4 && said("menu pick: done: Options: Options (") && aw_menu_fullscreen());
 words("menurows","");assert(said("Menu rows: Options (") && said("Menu tab 1: 8 6 72 22 enabled") && said("\"Prefs\"\n"));
 assert(said("Menu tab 4: 236 6 72 22 enabled") && said("Menu button 1: 232 176 80 20 enabled"));
 words("pick","Back");assert(said("menu pick: REFUSED: Back: Options (") && said("dbg exitmenu closes it") && !key_presses);
 words("exitmenu","");
 assert(key_presses==1 && said("exitmenu: done: the title menu, no game: dbg newgame starts one (Escape pressed 1 time)\n"));
 assert(!aw_menu_fullscreen() && AW_MenuFrontEnd());
 /* the credits: the choice, AmiWind, its pages by their titles, Back, exitmenu to the title menu */
 words("pick","Credits");assert(key_presses==2 && said("menu pick: done: Credits: the credits choice \"View credits for\" (Morrowind / AmiWind)\n"));
 words("pick","AmiWind");assert(key_presses==2 && said("menu pick: done: AmiWind: the credits page \"AmiWind\"\n"));
 words("menurows","");
 assert(said("Menu tab 1: 8 6 150 22 enabled selected \"AmiWind\"\n") && said("Menu tab 2: 162 6 150 22 enabled \"Based on and thanks\"\n"));
 assert(said("Menu button 1: 232 176 80 20 enabled \"Back\"\n") && said("Menu scroll: rows 1 to 8 of ") && said(", bar 296 36 10 128\n"));
 words("pick","based on and thanks");assert(key_presses==1 && said("menu pick: done: Based on and thanks: the credits page \"Based on and thanks\"\n"));
 words("pick","Based on and thanks");assert(!key_presses && said("menu pick: done: Based on and thanks: the credits page"));
 words("pick","back");assert(key_presses==1 && said("menu pick: done: Back: the credits choice"));
 words("exitmenu","");assert(key_presses==1 && said("exitmenu: done: the title menu, no game") && AW_MenuFrontEnd());
 /* New game: Enter, its question (New game lit), Enter: the new game queued, play has the keys */
 front();before=changes;
 words("pick","New game");assert(key_presses==1 && said("menu pick: done: New game: the question \"Start a new game?\" (Cancel / New game)\n"));
 words("menurows","");assert(said("Menu button 2: 166 132 106 25 enabled selected \"New game\"\n"));
 words("pick","New game");
 assert(key_presses==1 && said("menu pick: done: New game: play has the keys (the new game starts)\n"));
 assert(changes==before+1 && !strcmp(queued,"aw_new_game\n") && key_dest==key_game);
 /* its intro video: menurows says so, a pick is refused, exitmenu presses Escape (the key a player skips it with) */
 movie_on=1;
 words("menurows","");assert(said("Menu rows: a video plays, keys game\n"));
 words("pick","Options");assert(said("menu pick: REFUSED: Options: a video plays (dbg exitmenu skips it)\n") && !key_presses);
 words("exitmenu","");assert(key_presses==1 && !movie_on && said("exitmenu: done: play has the keys (Escape pressed 1 time)\n"));
 /* in play: nothing to close, nothing pressed (Escape would open the menu); no menu for a pick */
 sv.active=true;
 words("exitmenu","");assert(!key_presses && said("exitmenu: done: play has the keys (nothing was open: no key pressed)\n"));
 words("pick","Options");assert(!key_presses && said("menu pick: REFUSED: Options: no menu is open (play has the keys)\n"));
 /* the pause menu: its rows, Save Game greyed (refused), Options Menu three rows either way (Save Game skipped), so
  * Down, exitmenu through Options and the pause menu to play */
 M_ToggleMenu_f();words("menurows","");
 assert(said("Menu rows: the pause menu, keys menu\n") && said("Menu row 1: 44 54 232 17 enabled selected \"Return To Game\"\n"));
 assert(said("Menu row 3: 44 88 232 17 greyed \"Save Game\"\n") && said("Menu row 6: 44 139 232 17 enabled \"Extras\"\n") &&
        said("Menu row 7: 44 156 232 17 enabled \"Exit Game\"\n"));
 words("pick","Save Game");assert(!key_presses && said("menu pick: REFUSED: Save Game: greyed (saving is not allowed now)\n"));
 words("pick","options menu");assert(key_presses==4 && said("menu pick: done: Options Menu: Options ("));
 words("exitmenu","");assert(key_presses==2 && key_dest==key_game && said("exitmenu: done: play has the keys (Escape pressed 2 times)\n"));
 /* the pause menu's New Game: Down, Enter; the game's question; Yes by the word */
 M_ToggleMenu_f();before=changes;
 words("pick","New Game");
 assert(key_presses==2 && said("menu pick: done: New Game: the question \"Do you want to start a new game and lose your current game?\" (No / Yes)\n"));
 words("pick","yes");assert(key_presses==1 && said("menu pick: done: Yes: play has the keys (the new game starts)\n"));
 assert(changes==before+1 && !strcmp(queued,"aw_new_game\n") && key_dest==key_game);
 /* a world window: exitmenu closes it with Escape; one that holds Escape fails, Escape pressed once */
 key_dest=key_menu;world_open=1;words("menurows","");assert(said("Menu rows: the inventory window, keys menu\n"));
 words("exitmenu","");assert(key_presses==1 && !world_open && said("exitmenu: done: play has the keys (Escape pressed 1 time)\n"));
 key_dest=key_menu;world_open=world_holds=1;
 words("exitmenu","");assert(key_presses==1 && said("exitmenu: FAILED: Escape changed nothing (the inventory window keeps the keys)\n"));
 world_open=world_holds=0;key_dest=key_game;
 /* another key_menu screen opened in play (the wait window), not this menu, which play's frame put away */
 sv.active=false;front();key_dest=key_game;sv.active=true;M_Draw();key_dest=key_menu;
 words("menurows","");assert(said("Menu rows: another window, keys menu\n"));
 words("pick","New game");assert(!key_presses && said("menu pick: REFUSED: New game: no menu is open (another window)\n"));
 key_dest=key_game;
 /* the console over the title menu: no key reaches it */
 sv.active=false;front();key_dest=key_console;
 words("menurows","");assert(said("Menu rows: the title menu, keys console\n"));
 words("pick","Options");assert(!key_presses && said("menu pick: FAILED: Options: the console has the keys (no key reaches the menu)\n"));
 words("exitmenu","");assert(!key_presses && said("exitmenu: FAILED: the console has the keys (no key reaches the menu)\n"));
 key_dest=key_menu;
 /* dbg menudelay: each key waits; the pick goes on from the done function, one key at a time; a word meanwhile is
  * refused; its line once, at the end */
 front();hold_keys=1;
 words("pick","Options");assert(!printed[0] && held_key==K_DOWNARROW && AW_ScriptBusy());
 words("exitmenu","");assert(said("exitmenu: REFUSED: a menu pick or exitmenu is under way\n") && held_key==K_DOWNARROW);
 printed_n=0;printed[0]=0;
 assert(give_held() && held_key==K_DOWNARROW && !printed[0]);
 assert(give_held() && held_key==K_ENTER && !printed[0]);
 assert(give_held() && !held_key && said("menu pick: done: Options: Options (") && lines_said()==1 && aw_menu_fullscreen());
 assert(!give_held());
 /* a goal whose key was dropped (a load or New Game empties the scripted input) is replaced by the next word */
 front();words("pick","Credits");assert(held_key==K_DOWNARROW);   /* three rows either way since Extras is one: Down */
 held_key=0;hold_keys=0;
 words("pick","Credits");assert(key_presses==4 && said("menu pick: done: Credits: the credits choice"));
 words("exitmenu","");assert(said("exitmenu: done: the title menu, no game") && AW_MenuFrontEnd());
 /* the words' own refusals */
 words("pick","");assert(said("menu pick: REFUSED: no label: dbg menu pick LABEL (dbg menurows names the rows)\n"));
 words("pick","a label longer than forty letters of the alphabet");assert(said("menu pick: REFUSED: the label is too long"));
}
cvar_t aw_drawdistance={"aw_drawdistance","540",true,false,540};
/* TITLE-MENU-STYLE-SETTING-77: the title menu's styles. dbg ui titlemenu N sets exactly the flags of N's preset (the
 * table below, as docs/KEYMAPS.md lists them; tests/test_title_menu_style.py holds the document, this table and the
 * engine's presets to each other) and says the style; with no argument it lists every flag; a flag set by hand is
 * custom. In each style at each UI font size: the box inside the screen where dbg menurows says it is drawn (style 3
 * centred, 1 and 2 at the left, the rows ending at 192), each shown row lit by the pointer at the rectangle menurows
 * gives it, the bar only in a style that has one, 4 lines inside the box's right edge, the version line's
 * dark rectangle inside the screen and clear of the box, its text inside it in the style's font (style 3's rectangle the
 * smaller); dbg menu pick, the keys and a click reaching Extras, whose page Escape and Back leave for its row, Exit game
 * and Options, dbg exitmenu leaving Options, the wheel and the bar scrolling to Extras. Custom flags, out of range or against each other, are clamped: the box keeps
 * clear of the version line and of the MiniWind header in every corner and place, rows never past six, the bottom
 * line never past 196; a hidden version line draws nothing; with the bar off the wheel still scrolls. The Prefs row's
 * change is saved when Options closes. Fails on the code before (b4394e7): no flags, no styles, no aw_title_menu. */
static const int documented[3][7]={{0,192,0,0,0,0,1},{0,192,4,1,0,0,1},{1,192,4,1,0,1,1}};
static cvar_t *const flag_vars[7]={&aw_title_box_place,&aw_title_box_bottom,&aw_title_box_rows,&aw_title_box_bar,
    &aw_title_version_place,&aw_title_version_font,&aw_title_version_shown};
static int apart(const int a[4],const int b[4]){return a[0]+a[2]<=b[0] || b[0]+b[2]<=a[0] || a[1]+a[3]<=b[1] || b[1]+b[3]<=a[1];}
static int on_screen(const int a[4]){return a[0]>=0 && a[1]>=0 && a[2]>0 && a[3]>0 && a[0]+a[2]<=320 && a[1]+a[3]<=200;}
/* the title menu drawn and read: ROWS rows shown, BAR a bar drawn, SMALL the version line in the console glyphs (0 the
 * menus' font, -1 hidden); its rectangle into V */
static void title_drawn(int rows,int bar,int small,int v[4]){
 int b[4],r[4],head[4],i,n=0,bars,line_h=ui_font_size>=16?18:16;const char *p;
 front();mx=160;my=63;box_w=black_w=version_w=-1;scroll_draws=0;M_Draw();bars=scroll_draws;
 words("menurows","");
 assert((p=strstr(printed,"Menu box: ")) && sscanf(p+10,"%d %d %d %d",&b[0],&b[1],&b[2],&b[3])==4);
 assert(b[0]==box_x && b[1]==box_y && b[2]==box_w && b[3]==box_h && on_screen(b));   /* as drawn */
 head[0]=4;head[1]=2;head[2]=312;head[3]=miniwind_lines*((ui_font_size<10?10:ui_font_size)+4)+6;
 if(miniwind_lines)assert(apart(b,head));
 if(bar){
  assert(bars==1 && scroll_x+10+4==b[0]+b[2] && scroll_y==b[1]+4 && scroll_h==rows*line_h && scroll_visible==rows);
  assert(strstr(printed,"Menu scroll: rows ") && strstr(printed,", bar "));
 }else{assert(!bars);assert(rows==6?!strstr(printed,"Menu scroll:"):said(" shown, no bar\n"));}
 if(small<0){assert(said("Menu version: hidden\n") && version_w==-1 && (miniwind_lines || black_w==-1));v[0]=v[1]=v[2]=v[3]=0;}
 else{
  assert((p=strstr(printed,"Menu version: ")) && sscanf(p+14,"%d %d %d %d",&v[0],&v[1],&v[2],&v[3])==4);
  assert(on_screen(v) && apart(v,b) && (!miniwind_lines || apart(v,head)));
  assert(black_x==v[0] && black_y==v[1] && black_w==v[2] && black_h==v[3]);   /* the dark rectangle as drawn */
  assert(version_small==small && strstr(p,small?" console font \"":" menu font \""));
  assert(version_x>=v[0] && version_y>=v[1] && version_x+version_w<=v[0]+v[2] && version_y+version_h<=v[1]+v[3]);
 }
 for(i=1;i<=6;i++){
  if(!said_rect("row",i,r))continue;   /* a row scrolled out of the box has no rectangle */
  n++;
  assert(r[0]==b[0]+4 && r[1]>=b[1]+4 && r[1]+r[3]<=b[1]+b[3]-4 && r[0]+r[2]<=b[0]+b[2]-4 && r[3]==line_h);
  highlight_y=-1;AW_MenuMouse(r[0]+r[2]/2-mx,r[1]+r[3]/2-my);mx=r[0]+r[2]/2;my=r[1]+r[3]/2;M_Draw();
  assert(highlight_x==r[0] && highlight_y==r[1] && highlight_w==r[2]);
 }
 assert(n==rows);
}
static void check_title_styles(void){
 static const int sizes[]={0,12,14,16};
 int s,f,i,v[4],extras[4],area[3]={0,0,0},writes,top;char arg[2]={0,0};
 sv.active=false;intro_missing=0;miniwind_lines=0;
 /* the presets: exactly the documented flags, the style said; no argument lists every flag */
 for(s=1;s<=3;s++){
  arg[0]=(char)('0'+s);title_set(arg);
  for(i=0;i<7;i++)assert(flag_vars[i]->value==(float)documented[s-1][i]);
  sprintf(drawn,"Title menu: style %d, ",s);assert(!strncmp(printed,drawn,strlen(drawn)) && lines_said()==9);
  for(i=0;i<7;i++){sprintf(drawn,"  %s %d (",flag_vars[i]->name,documented[s-1][i]);assert(said(drawn));}
  assert(said("  drawn: the box "));
 }
 title_set("4");assert(said("dbg ui titlemenu 1, 2 or 3; no argument: the style and its flags\n") && lines_said()==1);
 title_set("33");assert(lines_said()==1 && aw_title_box_place.value==1);   /* refused, style 3 kept */
 /* every style at every UI font size */
 for(s=1;s<=3;s++)for(f=0;f<4;f++){
  arg[0]=(char)('0'+s);title_set(arg);ui_font_size=sizes[f];
  title_drawn(s==1?6:4,s!=1,s==3,v);
  if(sizes[f]==14)area[s-1]=v[2]*v[3];
  assert(s==3?box_x==(320-box_w)/2 && box_w==108:box_x==8 && box_w==(s==1?96:108));
  assert(box_y+box_h==196);   /* the rows end at 192 */
  sprintf(drawn,"Menu box: %d %d %d %d, style %d\n",box_x,box_y,box_w,box_h,s);assert(said(drawn));
  /* Extras: by the script's pick, by the keys (Up twice from New game) and by a click, back by Escape and by Back */
  words("pick","Extras");assert(said("menu pick: done: Extras: the Extras page\n") && !AW_MenuFrontEnd());
  words("exitmenu","");assert(said("exitmenu: done: the title menu, no game") && AW_MenuFrontEnd());
  front();mx=160;my=63;up(2);highlight_y=-1;M_Draw();words("menurows","");
  assert(said("enabled selected \"Extras\"\n") && said_rect("row",5,extras) && highlight_y==extras[1] && highlight_x==extras[0]);
  M_Keydown(K_ENTER);drawn[0]=0;M_Draw();assert(!strncmp(drawn,"Extras|Vivec Arena|Back|",24));
  down(1);M_Keydown(K_ENTER);highlight_y=-1;M_Draw();assert(AW_MenuFrontEnd() && highlight_y==extras[1]);
  mx=160;my=54+9;click(extras[0]+3,extras[1]+3);mx=160;my=54+9;assert(!AW_MenuFrontEnd());
  click(50,54+19+3);highlight_y=-1;M_Draw();assert(AW_MenuFrontEnd() && highlight_y==extras[1]);
  words("pick","Exit game");assert(said("menu pick: done: Exit game: the question \"Exit the game?\" (Cancel / Exit)\n"));
  words("pick","Cancel");assert(said("menu pick: done: Cancel: the title menu\n"));
  words("pick","Options");assert(said("menu pick: done: Options: Options (") && aw_menu_fullscreen());
  words("exitmenu","");assert(said("exitmenu: done: the title menu, no game") && AW_MenuFrontEnd() && !aw_menu_fullscreen());
 }
 assert(area[2]<area[1] && area[1]==area[0]);   /* style 3's dark rectangle fits the console glyphs */
 /* style 3: the wheel and the bar's lower arrow scroll it to Extras */
 title_set("3");ui_font_size=14;title_drawn(4,1,1,v);
 M_Keydown(K_MWHEELDOWN);M_Draw();words("menurows","");assert(said("Menu scroll: rows 2 to 5 of 6 shown, bar "));
 click(scroll_x+5,scroll_y+scroll_h-4);extras_colour=-1;M_Draw();words("menurows","");
 assert(said("Menu scroll: rows 3 to 6 of 6 shown, bar ") && said("Menu row 6: ") && extras_colour==210);
 /* custom: the box at the right meets the version line's columns and keeps above it, in either font */
 title_set("3");Cvar_SetValue("aw_title_box_place",2);
 for(f=0;f<4;f++){
  ui_font_size=sizes[f];title_drawn(4,1,1,v);
  assert(box_x+box_w==312 && box_y+box_h==v[1] && said(", custom (dbg ui titlemenu)\n"));
 }
 title_set(NULL);assert(said("Title menu: custom (a flag set by hand; dbg ui titlemenu 3 sets the default)\n"));
 Cvar_SetValue("aw_title_version_font",0);
 for(f=0;f<4;f++){ui_font_size=sizes[f];title_drawn(4,1,0,v);assert(box_y+box_h==v[1] && v[1]==180);}
 /* the version line in the upper left over the box's columns, under a MiniWind header of two lines: the line below the
  * header, the box below both; a bottom line too high moved down, one past the screen kept at 196 */
 title_set("1");Cvar_SetValue("aw_title_version_place",3);Cvar_SetValue("aw_title_box_bottom",0);miniwind_lines=2;
 for(f=0;f<4;f++){
  ui_font_size=sizes[f];top=2+2*((sizes[f]<10?10:sizes[f])+4)+6;
  title_drawn(6,0,0,v);assert(v[0]==2 && v[1]==top && box_y==v[1]+v[3]);
 }
 Cvar_SetValue("aw_title_box_bottom",400);title_drawn(6,0,0,v);assert(box_y+box_h==200);
 Cvar_SetValue("aw_title_box_rows",9);title_drawn(6,0,0,v);
 Cvar_SetValue("aw_title_box_rows",-3);title_drawn(6,0,0,v);
 /* every corner, place and font, every row, at 16 (the tallest rows), under the header: all apart, all on the screen */
 ui_font_size=16;
 for(i=0;i<24;i++){
  title_set("1");Cvar_SetValue("aw_title_version_place",(float)(i%4));Cvar_SetValue("aw_title_box_place",(float)(i/4%3));
  Cvar_SetValue("aw_title_version_font",(float)(i/12));title_drawn(6,0,i/12,v);
 }
 miniwind_lines=0;ui_font_size=14;
 /* a hidden version line draws nothing; with the bar off the box is narrower and the wheel still scrolls */
 title_set("3");Cvar_SetValue("aw_title_version_shown",0);title_drawn(4,1,-1,v);
 title_set("2");Cvar_SetValue("aw_title_box_bar",0);title_drawn(4,0,0,v);assert(box_w==96);
 M_Keydown(K_MWHEELDOWN);M_Draw();words("menurows","");assert(said("Menu scroll: rows 2 to 5 of 6 shown, no bar\n"));
 /* the Prefs row changes the style, and Options closed writes the configuration */
 title_set("3");writes=config_writes;
 front();mx=160;my=63;words("pick","Options");assert(aw_menu_fullscreen());mx=160;my=100;   /* Options puts the pointer there */
 page(0);for(i=0;i<21;i++)M_Keydown(K_DOWNARROW);
 M_Draw();assert(!strcmp(title_label,"Title menu: 3, centred"));
 M_Keydown(K_ENTER);M_Draw();assert(!strcmp(title_label,"Title menu: 1, every row") && !aw_title_box_rows.value);
 M_Keydown(K_ESCAPE);assert(!aw_menu_fullscreen() && config_writes==writes+1);
 title_set("3");
}
/* MENU-TEXT-LEFT-OF-TRIANGLE-77: every label of the title menu is centred on its box's centre, within one column, in every
 * style, at every UI font size (the fallback font, 12, 14 the default, 16) and in every window of the scrolling list.
 * With the bar that is the box's centre, not the rows' (the rows are 12 columns narrower than the box: the bar's 10 and
 * its gap of 2); in style 3, the default, the box's centre is the screen's, under the title art's triangle. A label
 * starts inside the frame and, with the bar, ends at least 2 columns before the bar, never under it. The box, the lit
 * row (4 inside the frame, as wide as before) and the bar (4 inside the frame's right edge) are where they were. A label
 * 90 columns wide (size 20 here: a font of 10 columns a letter, wider than any UI font of today) widens the rows by 4
 * more, so it too ends 2 columns before the bar. The pause menu has no bar and no such offset: its labels are on its
 * box's centre. Fails on the code before (a9fe671239): with the bar each label 6 columns left of the box's centre (the
 * dev3 route walk's still of the title menu: the labels at 497 of 1024, the frame at 511, the triangle at 515). */
static int off_centre(int x,int w,const char *s,int centre2){   /* twice the label's centre less CENTRE2 (twice a centre) */
 int tw=AW_UIWidth(s),tx=x+(w-tw)/2;   /* its first column, as aw_ui.c AW_UITextBox draws it */
 return 2*tx+tw-centre2;
}
static void check_title_centred(void){
 static const int sizes[]={0,12,14,16,20};
 int s,f,k,i,d,tw,tx,shown,lit,box2,checked=0;char arg[2]={0,0};
 sv.active=false;intro_missing=0;miniwind_lines=0;
 for(s=1;s<=3;s++)for(f=0;f<5;f++){
  arg[0]=(char)('0'+s);title_set(arg);ui_font_size=sizes[f];
  front();mx=160;my=63;
  for(k=0;k<(s==1?1:3);k++){   /* style 1 shows every row; 2 and 3 scroll through three windows of four */
   if(k)M_Keydown(K_MWHEELDOWN);
   for(i=0;i<WATCHED;i++)watched_x[i]=-1;
   box_w=-1;scroll_draws=0;highlight_w=-1;M_Draw();
   /* (the rows end at 192; at size 20 the version line in the menus' font is wide enough to reach the box's columns,
    * and the box keeps above it: title_layout) */
   assert(box_w>0 && (f==4 || box_y+box_h==196) && scroll_draws==(s!=1));
   assert(box_w==(f==4?(s==1?106:122):(s==1?96:108)));   /* the box of today at every UI font size */
   box2=2*box_x+box_w;
   if(s==3)assert(box2==320);   /* style 3: the box on the screen's centre, under the triangle */
   if(s!=1)assert(scroll_x+10+4==box_x+box_w);   /* the bar where it was */
   lit=highlight_w>=0;
   if(lit)assert(highlight_x==box_x+4 && highlight_w==box_w-8-(s==1?0:12));   /* the lit row where it was */
   for(i=shown=0;i<6;i++){
    if(watched_x[i]<0)continue;
    shown++;tw=AW_UIWidth(watched_names[i]);tx=watched_x[i]+(watched_w[i]-tw)/2;
    d=off_centre(watched_x[i],watched_w[i],watched_names[i],box2);
    if(d<-2 || d>2){
     fprintf(stderr,"MENU-TEXT-LEFT-OF-TRIANGLE-77: style %d, UI font %d, window %d: \"%s\" centred at %d.%d, the box at %d.%d\n",
            s,sizes[f],k,watched_names[i],(2*tx+tw)/2,(2*tx+tw)%2*5,box2/2,box2%2*5);
     assert(!"a title label off the box's centre by more than one column");
    }
    assert(tx>=box_x+4 && tx+tw<=box_x+box_w-4);   /* inside the frame */
    if(s!=1)assert(tx+tw<=scroll_x-2);   /* 2 columns before the bar, never under it */
    checked++;
   }
   assert(shown==(s==1?6:4));
  }
 }
 assert(checked==5*6+2*5*3*4);
 /* the pause menu: six labels on its box's centre (the box drawn at 28, 264 wide: 160) */
 ui_font_size=14;title_set("3");
 key_dest=key_game;sv.active=true;M_ToggleMenu_f();
 for(i=0;i<WATCHED;i++)watched_x[i]=-1;
 box_w=-1;M_Draw();assert(!AW_MenuFrontEnd() && box_x==28 && box_w==264);
 for(i=6;i<WATCHED;i++){
  assert(watched_x[i]>=0);d=off_centre(watched_x[i],watched_w[i],watched_names[i],2*box_x+box_w);assert(d>=-2 && d<=2);
 }
 M_Keydown(K_ESCAPE);assert(key_dest==key_game);sv.active=false;
}
/* EXTRAS-MENU-54, MULTIPLAYER-ARENA-DUEL-76: Extras > Vivec Arena > Setup, from the title menu and from a running game's
 * menu, at every UI font size. Each row by the keys and by the pointer, down each page and back up with the row that
 * opened the page selected; TCP/IP greyed and never taken by the keys, the wheel, the pointer or a click; every text and
 * note inside its place. A row gives exactly the console's command and only when the Arena has no reason against it;
 * else the reason, whose Back is the page again. With no game nothing is started, loaded or saved. The speed is one of
 * two, written to the configuration once when Setup is left, however it is left, and not when nothing changed; it cannot
 * be changed in a duel. Fails on the code before (e5f6f2aeae): Extras greyed, no pages. */
static void show_extras(void){drawn[0]=0;menu_drawn_n=0;highlight_y=-1;lines_fit=1;M_Draw();lines_fit=0;}
/* the page NAME is shown, its row at Y lit (-1: none) and TEXT drawn on it in the active ink */
static void on_page(const char *name,int y,const char *text){
 int i,found=0;
 show_extras();
 if(!menu_drawn_n || strcmp(menu_drawn[0].text,name) || highlight_y!=y)
  fprintf(stderr,"%s: row at %d expected, at %d drawn; font %d, drawn %s\n",name,y,highlight_y,ui_font_size,drawn);
 assert(menu_drawn_n && !strcmp(menu_drawn[0].text,name) && highlight_y==y);
 for(i=1;i<menu_drawn_n;i++)if(menu_drawn[i].y==y && !strcmp(menu_drawn[i].text,text) && menu_drawn[i].c==210)found++;
 assert(found==1);
}
static int greyed(const char *text){int i;for(i=1;i<menu_drawn_n;i++)if(!strcmp(menu_drawn[i].text,text))return menu_drawn[i].c==114;return 0;}
static void press(int key){M_Keydown(key);}
static void point(int x,int y){AW_MenuPointerPlace(x,y);AW_MenuMouse(0,1);mx=x;my=y+1;}
static void click_at(int y){point(100,y);M_Keydown(K_MOUSE1);}
static void to_extras(int game){
 if(game){sv.active=true;key_dest=key_game;M_ToggleMenu_f();press(K_UPARROW);press(K_UPARROW);}   /* past Exit Game */
 else{sv.active=false;front();press(K_UPARROW);press(K_UPARROW);}                                   /* past Exit game */
 press(K_ENTER);
}
static void check_extras(void){
 static const int sizes[]={0,12,14,16};
 static const char *const arena_rows[]={"Practice fight","Host duel","Join duel","TCP/IP duel (planned)","Setup","Back"};
 static const char *const orders[]={"aw_arenapit\n","aw_pit host\n","aw_pit join\n"};
 static const char reason[]="The serial port could not be opened (serial.device, unit 0). The duel needs it. Your game is unchanged.";
 int s,game,i,x,y,before,writes,asked,opens=save_opens;
 for(s=0;s<4;s++)for(game=0;game<2;game++){
  ui_font_size=sizes[s];to_extras(game);assert(key_dest==key_menu && !AW_MenuFrontEnd() && !aw_menu_fullscreen());
  on_page("Extras",54,"Vivec Arena");
  /* the page's two rows: the keys round both ways; Back by Enter, by a click and by Escape is the menu it came from */
  press(K_DOWNARROW);on_page("Extras",73,"Back");press(K_TAB);on_page("Extras",54,"Vivec Arena");press(K_MWHEELUP);on_page("Extras",73,"Back");
  for(i=0;i<3;i++){
   if(i==0)press(K_ENTER);else if(i==1)click_at(75);else press(K_ESCAPE);
   show_extras();
   if(game){assert(!strncmp(drawn,"Paused|",7) && highlight_y==54+5*PAUSE_H);AW_MenuPointer(&x,&y);}
   else assert(AW_MenuFrontEnd() && scroll_top==2 && highlight_y>=0);
   mx=160;my=100;AW_MenuPointerPlace(320,0);press(K_UPARROW);press(K_DOWNARROW);press(K_ENTER);   /* Extras still the row */
   on_page("Extras",54,"Vivec Arena");
  }
  click_at(60);on_page("Vivec Arena",54,"Practice fight");
  assert(strstr(drawn,game?"Vivec Arena|Cable duels are experimental|":"Vivec Arena|Needs a game in progress|"));
  /* every row in order by the keys, TCP/IP passed both ways, by the wheel too */
  for(i=0;i<12;i++){
   int row=i%5;row+=row>=3;
   on_page("Vivec Arena",54+19*row,arena_rows[row]);assert(greyed("TCP/IP duel (planned)"));press(i&1?K_DOWNARROW:K_MWHEELDOWN);
  }
  for(i=11;i>=0;i--){
   int row;press(i&1?K_UPARROW:K_MWHEELUP);row=i%5;row+=row>=3;on_page("Vivec Arena",54+19*row,arena_rows[row]);
  }
  /* the pointer lights each row but TCP/IP, where the row before stays; a click there does nothing */
  for(i=0;i<6;i++){
   point(100,54+19*i+4);on_page("Vivec Arena",54+19*(i==3?2:i),arena_rows[i==3?2:i]);
  }
  point(100,54+19*2+4);before=changes;asked=arena_asks;click_at(54+19*3+4);
  on_page("Vivec Arena",54+19*2,"Join duel");assert(changes==before && arena_asks==asked);
  point(20,80);press(K_MOUSE1);on_page("Vivec Arena",54+19*2,"Join duel");   /* beside the rows: nothing */
  assert(changes==before && arena_asks==asked);
  /* the three that start something. No game: the reason, in its box, nothing given; Back, Escape or a click on Back is
   * the page on the same row. In a game: exactly the console's command, the menu closed */
  for(i=0;i<3;i++){
   while(show_extras(),highlight_y!=54+19*i)press(K_DOWNARROW);
   before=changes;press(K_ENTER);assert(arena_duel==(i>0));
   if(!game){
    show_extras();assert(changes==before && strstr(drawn,arena_no_game) && strstr(drawn,"Back|") && !menu_drawn_n);
    press(K_DOWNARROW);press('x');click_at(60);show_extras();assert(strstr(drawn,arena_no_game));   /* only Back closes it */
    if(i==0)press(K_ENTER);else if(i==1)press(K_ESCAPE);else{point(150,140);press(K_MOUSE1);}
    on_page("Vivec Arena",54+19*i,arena_rows[i]);assert(!sv.active && key_dest==key_menu && !AW_MenuArenaAsked());
    continue;
   }
   assert(changes==before+1 && !strcmp(queued,orders[i]) && key_dest==key_game && !AW_MenuFrontEnd());
   assert(AW_MenuArenaAsked()==1 && !AW_MenuArenaAsked());   /* once: the next one typed is the console's */
   /* the warning's Cancel: the page again on that row; a port that does not open: the page with the reason over it */
   AW_MenuArenaReturn(NULL);on_page("Vivec Arena",54+19*i,arena_rows[i]);
   press(K_ENTER);assert(changes==before+2 && AW_MenuArenaAsked());AW_MenuArenaReturn(reason);
   show_extras();assert(strstr(drawn,reason) && !menu_drawn_n);press(K_ENTER);on_page("Vivec Arena",54+19*i,arena_rows[i]);
   /* another reason of the Arena's: the same box, nothing given */
   arena_why="You are dead. Load a game first.";before=changes;press(K_ENTER);show_extras();
   assert(changes==before && strstr(drawn,arena_why));press(K_BACKSPACE);arena_why=NULL;on_page("Vivec Arena",54+19*i,arena_rows[i]);
  }
  /* the answer never opens a menu over something else */
  if(game){
   press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);
   key_dest=key_console;AW_MenuArenaReturn(reason);assert(key_dest==key_console);key_dest=key_game;
   to_extras(1);press(K_ENTER);
  }
  /* Setup and back: its row selected */
  click_at(54+19*4+3);assert(!greyed("Setup"));show_extras();
  assert(!strcmp(menu_drawn[0].text,"Arena setup") && greyed("TCP/IP (planned)"));
  assert(strstr(drawn,"8 data bits, no parity, 1 stop bit|") && strstr(drawn,"Both players must select the same speed.|"));
  press(K_ESCAPE);on_page("Vivec Arena",54+19*4,"Setup");
  press(K_ESCAPE);on_page("Extras",54,"Vivec Arena");press(K_ESCAPE);
  if(game){press(K_ESCAPE);assert(key_dest==key_game);}else assert(AW_MenuFrontEnd());
 }
 ui_font_size=14;assert(save_opens==opens);
#ifdef AW_PIT_LINK
 /* the speed: 38400 at first; Left, Right and Enter step between the two; greyed TCP/IP passed; Back */
 arena_baud.next=cvar_vars;cvar_vars=&arena_baud;arena_baud.value=38400;
 for(game=0;game<2;game++){
  writes=config_writes;to_extras(game);press(K_ENTER);press(K_UPARROW);press(K_UPARROW);press(K_ENTER);
  on_page("Arena setup",34,"Serial speed: < 38400 baud >");assert(strstr(drawn,"Left/Right: speed|"));
  press(K_LEFTARROW);on_page("Arena setup",34,"Serial speed: < 19200 baud >");assert(arena_baud.value==19200);
  press(K_RIGHTARROW);assert(arena_baud.value==38400);press(K_ENTER);assert(arena_baud.value==19200);
  click_at(40);assert(arena_baud.value==38400);
  press(K_DOWNARROW);on_page("Arena setup",147,"Back");press(K_LEFTARROW);assert(arena_baud.value==38400);   /* only on its row */
  press(K_DOWNARROW);on_page("Arena setup",34,"Serial speed: < 38400 baud >");
  point(100,130);on_page("Arena setup",34,"Serial speed: < 38400 baud >");press(K_MOUSE1);   /* TCP/IP */
  on_page("Arena setup",34,"Serial speed: < 38400 baud >");
  press(K_ESCAPE);assert(config_writes==writes);                                     /* changed and changed back */
  press(K_ENTER);press(K_LEFTARROW);assert(config_writes==writes);press(K_ESCAPE);assert(config_writes==writes+1);   /* once, on leaving */
  press(K_ENTER);press(K_ESCAPE);assert(config_writes==writes+1);
  press(K_ENTER);press(K_LEFTARROW);press(K_UPARROW);press(K_ENTER);on_page("Vivec Arena",54+19*4,"Setup");   /* by its Back */
  assert(config_writes==writes+2 && arena_baud.value==38400);
  press(K_ESCAPE);press(K_ESCAPE);if(game){press(K_ESCAPE);assert(key_dest==key_game);}
 }
 /* the menu closed over Setup by something else (a new menu opened): saved as well */
 to_extras(1);press(K_ENTER);press(K_UPARROW);press(K_UPARROW);press(K_ENTER);press(K_LEFTARROW);writes=config_writes;
 M_Menu_Main_f();assert(config_writes==writes+1);show_extras();assert(!strncmp(drawn,"Paused|",7));press(K_ESCAPE);
 /* 9600, typed in the console for debugging: shown as such, and a step goes to a speed for play */
 arena_baud.value=9600;to_extras(1);press(K_ENTER);press(K_UPARROW);press(K_UPARROW);press(K_ENTER);
 on_page("Arena setup",34,"Serial speed: < 9600 debug >");press(K_LEFTARROW);on_page("Arena setup",34,"Serial speed: < 38400 baud >");
 press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);
 /* in a duel, waiting or paired: the page says so, the speed is shown greyed and no key, click or pointer changes it;
  * nothing is started from the page */
 pit_owns=pit_playing=1;arena_baud.value=19200;writes=config_writes;before=changes;
 to_extras(1);press(K_ENTER);on_page("Vivec Arena",54,"Practice fight");assert(strstr(drawn,"Vivec Arena|A cable duel is open|"));
 for(i=0;i<3;i++){
  press(K_ENTER);show_extras();assert(changes==before && strstr(drawn,"A cable duel is already open. Leave it first.|"));
  press(K_ESCAPE);press(K_DOWNARROW);
 }
 press(K_ENTER);on_page("Arena setup",147,"Back");assert(greyed("Serial speed: 19200 baud") && greyed("TCP/IP (planned)"));
 assert(strstr(drawn,"The speed cannot change while a duel is open.|") && !strstr(drawn,"Left/Right"));
 press(K_LEFTARROW);press(K_RIGHTARROW);press(K_UPARROW);on_page("Arena setup",147,"Back");click_at(40);
 assert(arena_baud.value==19200);press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);
 assert(key_dest==key_game && config_writes==writes && changes==before && !pit_left);pit_owns=pit_playing=0;
 cvar_vars=arena_baud.next;arena_baud.value=38400;
#endif
 /* the script's words: each page's rows where they are drawn, a pick by the menu's own keys, a greyed row refused, the
  * reason's box, exitmenu back to play */
 sv.active=true;key_dest=key_game;M_ToggleMenu_f();
 words("pick","Extras");assert(key_presses==3 && said("menu pick: done: Extras: the Extras page\n"));
 words("pick","Vivec Arena");assert(key_presses==1 && said("menu pick: done: Vivec Arena: the Vivec Arena page\n"));
 words("menurows","");
 assert(said("Menu rows: the Vivec Arena page, keys menu\n") && said("Menu row 1: 44 54 232 19 enabled selected \"Practice fight\"\n") &&
        said("Menu row 4: 44 111 232 19 greyed \"TCP/IP duel (planned)\"\n") && said("Menu row 6: 44 149 232 19 enabled \"Back\"\n"));
 words("pick","TCP/IP duel (planned)");assert(!key_presses && said("menu pick: REFUSED: TCP/IP duel (planned): greyed (not available yet)\n"));
 words("pick","Setup");assert(key_presses==3 && said("menu pick: done: Setup: the Arena setup page\n"));
 words("menurows","");assert(said("Menu row 1: 44 34 232 19 enabled selected \"Serial speed: < 38400 baud >\"\n") &&
        said("Menu row 2: 44 128 232 19 greyed \"TCP/IP (planned)\"\n") && said("Menu row 3: 44 147 232 19 enabled \"Back\"\n"));
#ifdef AW_PIT_LINK
 words("pick","Serial speed");assert(key_presses==1 && said("menu pick: done: Serial speed: the Arena setup page\n") && arena_baud.value==19200);
 words("pick","Serial speed");assert(arena_baud.value==38400);
#endif
 words("pick","Back");assert(key_presses==2 && said("menu pick: done: Back: the Vivec Arena page\n"));
 arena_why=reason;words("pick","Host duel");assert(said("menu pick: done: Host duel: The serial port could not be opened"));
 words("menurows","");assert(said("Menu button 1: 120 132 80 24 enabled selected \"Back\"\n"));
 words("pick","Back");assert(key_presses==1 && said("menu pick: done: Back: the Vivec Arena page\n"));arena_why=NULL;
 before=changes;words("pick","Practice fight");assert(changes==before+1 && key_dest==key_game && AW_MenuArenaAsked());
 AW_MenuArenaReturn(NULL);words("exitmenu","");
 assert(key_presses==3 && key_dest==key_game && said("exitmenu: done: play has the keys (Escape pressed 3 times)\n"));
}
/* The Duel page (MULTIPLAYER-ARENA-DUEL-76): Host duel and Join duel on the Vivec Arena page open the approved picture with
 * that button lit, and only the picture is drawn: no text, box or row of the menu, in the picture's own palette, over the
 * whole screen. Its buttons by the keys, the wheel, the pointer and clicks; the grey TCP/IP never. Host Duel and Join
 * Duel do there what the rows do without the picture; a refusal's Back, the warning's Cancel and Setup's Back come back
 * to the picture, on the same button; its Back is the row that opened it. On every way out the game's palette is back
 * after one black frame and the picture's memory is given back. An image without the picture has the rows alone (that is
 * all of check_extras). tests/test_arena_page.py compares the four screens with the approved module's. Fails on the
 * slice before it (ace0fe531f): no picture, the rows act at once. */
static byte picture_file[64776];
static byte *one_frame(void){   /* the menu drawn, then the palette asked, as screen.c does */
 host_framecount++;memset(pixels,0xee,sizeof(pixels));drawn[0]=0;menu_drawn_n=0;highlight_y=-1;picture_cursors=0;
 lines_fit=1;M_Draw();lines_fit=0;return aw_picture_palette();
}
/* the picture is shown with BUTTON lit; CAME: this is the frame that brought it; POINTER: the pointer is drawn */
static void on_duel(int button,int came,int pointer){
 static byte want[64000];byte *p;int fill=boxes,calls=cursor_calls;
 assert(key_dest==key_menu && aw_menu_fullscreen() && AW_ArenaPageHeld() && !AW_MenuFrontEnd());
 if(came)assert(one_frame()==black_colours);
 p=one_frame();assert(p && !memcmp(p,picture_file+8,768));
 assert(!drawn[0] && !menu_drawn_n && highlight_y==-1 && boxes==fill && cursor_calls==calls && picture_cursors==pointer);
 vid.buffer=want;AW_ArenaPageDraw(button);vid.buffer=pixels;
 assert(!memcmp(want,pixels,64000) && !memcmp(want,picture_file+776,64000)==(button==0));
}
/* the picture is gone: its memory at once, its palette after one black frame */
static void off_duel(void){
 assert(!AW_ArenaPageHeld() && one_frame()==black_colours && !one_frame() && !aw_menu_fullscreen());
}
static void to_duel(int game,int join){   /* by the rows, from the title menu or from play */
 to_extras(game);press(K_ENTER);press(K_DOWNARROW);if(join)press(K_DOWNARROW);press(K_ENTER);on_duel(join,1,0);
}
static void check_duel_page(const char *file){
 static const char *const orders[]={"aw_pit host\n","aw_pit join\n"},*const rows[]={"Host duel","Join duel"};
 static const char reason[]="The serial port could not be opened (serial.device, unit 0). The duel needs it. Your game is unchanged.";
 static const short middle[5][2]={{80,163},{240,163},{229,187},{288,187},{157,187}};   /* the four buttons, TCP/IP */
 static byte colours_now[768];int game,i,k,before,asked,opened,writes;FILE *f=fopen(file,"rb");
 assert(f && fread(picture_file,1,sizeof(picture_file),f)==sizeof(picture_file));fclose(f);
 host_basepal=colours_now;picture_path=file;ui_font_size=14;arena_why=NULL;
 key_dest=key_game;one_frame();assert(!one_frame());
 for(game=0;game<2;game++)for(i=0;i<2;i++){
  opened=picture_opens;to_duel(game,i);assert(picture_opens==opened+1);before=changes;asked=arena_asks;
  /* the keys: Tab in turn, Left and Right on a line, Up, Down and the wheel to the other line and back */
  for(k=1;k<=4;k++){press(K_TAB);on_duel((i+k)%4,0,0);}
  press(K_DOWNARROW);on_duel(2,0,0);press(K_RIGHTARROW);on_duel(3,0,0);press('w');on_duel(i,0,0);
  press(K_MWHEELDOWN);on_duel(2,0,0);press(K_MWHEELUP);on_duel(i,0,0);press('d');on_duel(1-i,0,0);press(K_LEFTARROW);on_duel(i,0,0);
  press('x');press(K_SPACE);on_duel(i,0,0);
  /* the pointer lights the button under it, drawn in the picture's colours; over TCP/IP and beside the buttons the last
   * one stays and a click is nothing */
  for(k=0;k<4;k++){
   point(middle[k][0],middle[k][1]);on_duel(k,0,1);assert(cursor_x==middle[k][0]);
   point(middle[4][0],middle[4][1]);press(K_MOUSE1);on_duel(k,0,1);point(160,100);press(K_MOUSE1);on_duel(k,0,1);
  }
  assert(picture_opens==opened+1 && changes==before && arena_asks==asked);
  /* Back by its button, by a click and by Escape: the row that opened it */
  for(k=0;k<3;k++){
   if(k==0){while(one_frame(),AW_ArenaPageHeld() && AW_ArenaPageHit(mx,my)!=3){point(middle[3][0],middle[3][1]);my--;}press(K_ENTER);}
   else if(k==1){point(middle[3][0],middle[3][1]);press(K_MOUSE1);}else press(K_ESCAPE);
   off_duel();on_page("Vivec Arena",54+19*(1+i),rows[i]);
   if(k==1)click_at(54+19*(1+i)+4);else press(K_ENTER);   /* and again */
   on_duel(i,1,0);
  }
  /* Setup: its page, the picture's memory given back meanwhile; back to the picture, on Setup */
  press(K_DOWNARROW);press(K_ENTER);off_duel();show_extras();assert(!strcmp(menu_drawn[0].text,"Arena setup"));
  press(K_ESCAPE);on_duel(2,1,0);press(K_UPARROW);on_duel(i,0,0);
  /* the other upper button and this one */
  for(k=0;k<2;k++){
   int b=k?i:1-i;
   press(K_LEFTARROW);on_duel(b,0,0);before=changes;press(K_ENTER);assert(arena_duel==1);
   if(!game){   /* no game: the reason in its box over the menu's own ground, then the picture again; nothing given */
    assert(!aw_menu_fullscreen() && one_frame()==black_colours && !one_frame() && strstr(drawn,arena_no_game) && !AW_MenuArenaAsked());
    press(K_DOWNARROW);press(K_TAB);assert(!one_frame() && strstr(drawn,arena_no_game));
    press(k?K_ESCAPE:K_ENTER);on_duel(b,1,0);assert(changes==before && !sv.active);continue;
   }
   assert(changes==before+1 && !strcmp(queued,orders[b]) && key_dest==key_game && !AW_ArenaPageHeld() && AW_MenuArenaAsked());
   assert(one_frame()==black_colours && !one_frame());   /* the warning and the duel in the game's palette */
   AW_MenuArenaReturn(NULL);on_duel(b,1,0);              /* the warning's Cancel */
   press(K_ENTER);assert(changes==before+2 && AW_MenuArenaAsked());one_frame();one_frame();AW_MenuArenaReturn(reason);
   assert(!one_frame() && strstr(drawn,reason));press(K_ENTER);on_duel(b,1,0);
   press(K_ESCAPE);off_duel();on_page("Vivec Arena",54+19*(1+i),rows[i]);press(K_ENTER);on_duel(i,1,0);   /* the row it came from */
   if(b!=i){press(K_LEFTARROW);on_duel(b,0,0);}
  }
  press(K_ESCAPE);off_duel();press(K_ESCAPE);press(K_ESCAPE);
  if(game){press(K_ESCAPE);assert(key_dest==key_game);}else assert(AW_MenuFrontEnd());
 }
 /* every other way out of it: the menu's key, the menu opened anew, the quit question, the scene list, the keys taken by
  * play; the console over it shows the game's palette and leaves the page */
 for(k=0;k<5;k++){
  to_duel(1,0);
  if(k==0){M_ToggleMenu_f();assert(key_dest==key_game);}
  else if(k==1){M_Menu_Main_f();show_extras();assert(!strncmp(drawn,"Paused|",7));}
  else if(k==2)M_Menu_Quit_f();
  else if(k==3)picker();
  else{key_dest=key_game;assert(one_frame()==black_colours && !AW_ArenaPageHeld() && !one_frame());continue;}
  assert(!AW_ArenaPageHeld() && !aw_menu_fullscreen());one_frame();assert(!one_frame());
  if(key_dest==key_menu)press(K_ESCAPE);
  key_dest=key_game;one_frame();
 }
 to_duel(1,1);key_dest=key_console;assert(one_frame()==black_colours && !one_frame());key_dest=key_menu;on_duel(1,1,0);
 /* the picture lost while Setup is open (no memory for it, or a disk error): Setup's Back is the Vivec Arena page, whose
  * rows start the duel at once */
 press(K_DOWNARROW);press(K_ENTER);picture_path=NULL;press(K_ESCAPE);on_page("Vivec Arena",54+19*4,"Setup");
 press(K_UPARROW);before=changes;opened=picture_opens;press(K_ENTER);
 assert(changes==before+1 && !strcmp(queued,orders[1]) && picture_opens==opened+1 && AW_MenuArenaAsked() && key_dest==key_game);
 picture_path=file;AW_MenuArenaReturn(NULL);on_page("Vivec Arena",54+19*2,"Join duel");   /* where the order was given */
 press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);
#ifdef AW_PIT_LINK
 /* a speed changed on Setup under the picture is saved once, as from the rows */
 arena_baud.next=cvar_vars;cvar_vars=&arena_baud;arena_baud.value=38400;writes=config_writes;
 to_duel(1,0);press(K_DOWNARROW);press(K_ENTER);off_duel();press(K_LEFTARROW);assert(arena_baud.value==19200 && config_writes==writes);
 press(K_ESCAPE);assert(config_writes==writes+1);on_duel(2,1,0);press(K_ENTER);off_duel();press(K_LEFTARROW);press(K_ESCAPE);
 assert(config_writes==writes+2 && arena_baud.value==38400);on_duel(2,1,0);M_ToggleMenu_f();off_duel();cvar_vars=arena_baud.next;
 /* while a duel is open the picture is not: the rows say why at once */
 pit_owns=pit_playing=1;opened=picture_opens;before=changes;to_extras(1);press(K_ENTER);press(K_DOWNARROW);press(K_ENTER);
 assert(!one_frame() && strstr(drawn,"A cable duel is already open. Leave it first.|") && picture_opens==opened && changes==before);
 press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);pit_owns=pit_playing=0;
#else
 (void)writes;
#endif
 /* the script's words: the four buttons where the picture has them and the greyed one, a pick by Tab and Enter */
 to_extras(1);words("pick","Vivec Arena");words("pick","Join duel");
 assert(key_presses==3 && said("menu pick: done: Join duel: the Duel page\n"));on_duel(1,1,0);
 words("menurows","");
 assert(said("Menu rows: the Duel page, keys menu\n") && said("Menu button 1: 4 152 155 22 enabled \"Host duel\"\n") &&
        said("Menu button 2: 161 152 155 22 enabled selected \"Join duel\"\n") && said("Menu button 3: 203 179 53 16 enabled \"Setup\"\n") &&
        said("Menu button 4: 261 179 54 16 enabled \"Back\"\n") && said("Menu button 5: 127 180 61 14 greyed \"TCP/IP duel (planned)\"\n"));
 words("pick","TCP/IP duel (planned)");assert(!key_presses && said("menu pick: REFUSED: TCP/IP duel (planned): greyed (not available yet)\n"));
 words("pick","Setup");assert(key_presses==2 && said("menu pick: done: Setup: the Arena setup page\n"));
 words("pick","Back");assert(said("menu pick: done: Back: the Duel page\n"));
 words("pick","Back");assert(key_presses==2 && said("menu pick: done: Back: the Vivec Arena page\n"));
 words("pick","Host duel");before=changes;words("pick","Host duel");
 assert(key_presses==1 && changes==before+1 && !strcmp(queued,orders[0]) && AW_MenuArenaAsked());
 assert(one_frame()==black_colours && !one_frame());AW_MenuArenaReturn(NULL);on_duel(0,1,0);words("exitmenu","");
 assert(key_presses==4 && key_dest==key_game && said("exitmenu: done: play has the keys (Escape pressed 4 times)\n"));
 one_frame();assert(!one_frame() && !AW_ArenaPageHeld());picture_path=NULL;
}
int main(int argc,char **argv){
 const char *picture=NULL;
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;
 M_Init();assert(picker && front && aw_menu_fullscreen && !aw_menu_fullscreen());
 /* TITLE-MENU-STYLE-SETTING-77: seven saved flags, at style 3's preset by default; the checks below that were written
  * for the box at the left (TITLE-MENU-SCROLL-LIST-77, the menu's script words) run in style 2, check_title_styles
  * runs every style */
 assert(title_registered==7 && title_cmd);
 title_set(NULL);assert(said("Title menu: style 3, four rows centred, the version line in the console font (the default)\n"));
 title_set("2");assert(said("Title menu: style 2, four rows at the left with the scrollbar\n"));
 /* AMIWIND-CREDITS-PAGE-77: "missing": no credits file; "case FILE refuse" or "case FILE accept TITLES ROW": the engine's
  * reader on one case of tests/test_credits_text.py CASES (the verdict tools/credits_text.py gives it); otherwise
  * argv[1] is config/amiwind-credits.txt, argv[2] config/arena-duel.awb, and the whole menu runs */
 if(argc==2 && !strcmp(argv[1],"missing")){check_credits_absent("The AmiWind credits are","AmiWind|");return 0;}
 if(argc>=4 && !strcmp(argv[1],"case")){
  credits_path=argv[2];
  if(!strcmp(argv[3],"refuse"))check_credits_absent("The AmiWind credits are","AmiWind|");
  else{assert(argc==6 && !strcmp(argv[3],"accept"));check_credits_absent(argv[5],argv[4]);}
  return 0;
 }
 assert(argc==3);credits_path=argv[1];picture=argv[2];sv.active=true;
 key_dest=key_game;open_pause();M_Draw();assert(scr_copyeverything && !aw_menu_fullscreen());M_Keydown(K_ESCAPE);assert(key_dest==key_game);
 /* Exact row boundaries are also the click boundaries; unavailable rows do nothing. */
 open_pause();click(100,54+2*PAUSE_H+PAUSE_H-1);assert(key_dest==key_menu && !changes);
 click(100,54+3*PAUSE_H);assert(key_dest==key_menu && !changes);
 click(100,54+1*PAUSE_H);M_Draw();assert(!changes && key_dest==key_menu);
 /* New Game defaults to acceptance; Esc and explicit Cancel still return. */
 M_Keydown(K_ESCAPE);assert(!changes);M_Keydown(K_ENTER);M_Keydown(K_LEFTARROW);M_Keydown(K_ENTER);assert(!changes);
 M_Keydown(K_ENTER);M_Keydown(K_ENTER);
 assert(changes==1 && !strcmp(queued,"aw_new_game\n") && key_dest==key_game);
 check_layout();
 check_prefs();
 check_controls();
 check_video();
 /* Main menu from the pause menu, the front end, the scene picker, quit. */
 open_pause();M_Keydown(K_UPARROW);M_Keydown(K_ENTER);M_Draw();M_Keydown(K_ENTER);
 M_Keydown(K_ENTER);M_Keydown(K_RIGHTARROW);M_Keydown(K_ENTER);
 assert(changes==2 && !strcmp(queued,"disconnect\naw_main_menu\n"));
 front();mx=160;my=63;M_Draw();M_Keydown(K_ESCAPE);assert(key_dest==key_menu);
 /* the title's rows end at 192 in the v0.0.76 box, four shown of five (TITLE-MENU-SCROLL-LIST-77): 16 high from 128 */
 click(80,148);assert(changes==2); /* Load opens its own browser */
 click(80,132);assert(changes==2);M_Draw(); /* confirm New Game */
 M_Keydown(K_ESCAPE);M_Keydown(K_ENTER);M_Keydown(K_ENTER);
 assert(changes==3 && !strcmp(queued,"aw_new_game\n") && key_dest==key_game);
 key_dest=key_console;picker();M_Draw();M_Keydown(K_ESCAPE);assert(key_dest==key_console);
 picker();M_Keydown(K_DOWNARROW);M_Keydown(K_ENTER);assert(changes==4 && !strcmp(queued,"aw_scene town\n"));
 missing=1;picker();M_Draw();M_Keydown(K_ENTER);assert(changes==4 && key_dest==key_game);missing=0;
 M_Menu_Quit_f();M_Draw();M_Keydown(K_ENTER);assert(!quit);M_Menu_Quit_f();M_Keydown(K_RIGHTARROW);M_Keydown(K_ENTER);assert(quit==1);
 check_title_options();
 open_pause();AW_MenuMouse(10000,10000);M_Draw();AW_MenuMouse(-10000,-10000);M_Draw();
 /* MENU-TITLE-AFTER-CONSOLE-START-68: a game started from the title menu by a console command (dbg aw hors 0 or a typed
  * map: the menu goes, a game runs, the menu's own New Game and Load were not used). Escape in play (togglemenu) opens
  * the in-game menu, which Escape closes; before the fix it opened the title menu, which Escape could not close. With
  * no game running the title menu stays the title menu. */
 sv.active=false;front();assert(AW_MenuFrontEnd() && key_dest==key_menu);
 key_dest=key_game;sv.active=true;
 M_ToggleMenu_f();M_Draw();assert(key_dest==key_menu && !AW_MenuFrontEnd());
 M_Keydown(K_ESCAPE);assert(key_dest==key_game);
 sv.active=false;front();key_dest=key_game;M_ToggleMenu_f();assert(AW_MenuFrontEnd());
 M_Keydown(K_ESCAPE);assert(key_dest==key_menu && AW_MenuFrontEnd());
 /* MENU-PALETTE-RED-CAST-68: the same console start, and before any Escape a screen of the running game opens as a
  * key_menu modal of its own (aw_worldui.c: the inventory, the map, the journal; aw_wait.c: wait), not through game_menu.
  * It is not the title, so aw_ui.c AW_UIMenuPalette keeps the game palette for it (the title art's own palette only while
  * AW_MenuFrontEnd()). Before the fix the title flag alone answered here: those screens showed the art's colours. */
 sv.active=false;front();assert(AW_MenuFrontEnd() && key_dest==key_menu);
 key_dest=key_game;sv.active=true;               /* the console start: the map runs; the title's New Game and Load unused */
 key_dest=key_menu;assert(!AW_MenuFrontEnd());   /* the inventory (or the map, the journal, wait) opens */
 key_dest=key_game;assert(!AW_MenuFrontEnd());   /* and closes: play */
 sv.active=false;front();assert(AW_MenuFrontEnd()); /* the game ended (disconnect, aw_main_menu): the title again */
 /* PAUSE-MENU-CONTINUE-CONFIRM-68: Escape in play opens the original's in-game menu: the caption says the game is paused
  * where the title has the logo (aw_menu_paused_caption 0: the logo), the rows are the original's (sReturnToGame ...
  * sExitGame; the original's English here, no view/settings.txt line in this fixture). Exit Game asks the original's
  * sMessage5 with No (the default) and Yes, and leaves for the title menu only on Yes; New Game asks sNotifyMessage54;
  * the title menu keeps its own rows and questions. */
 {
  int before;
  key_dest=key_game;sv.active=true;M_ToggleMenu_f();assert(key_dest==key_menu && !AW_MenuFrontEnd());
  drawn[0]=0;logos=0;M_Draw();
  assert(!strncmp(drawn,"Paused|",7) && !logos);   /* the first text drawn, in the logo's band */
  assert(strstr(drawn,"Return To Game|") && strstr(drawn,"|New Game|") && strstr(drawn,"|Save Game|") &&
         strstr(drawn,"|Load Game|") && strstr(drawn,"|Options Menu|Extras|Exit Game|"));
  assert(!strstr(drawn,"Main menu") && !strstr(drawn,"Return to game"));
  paused_caption=0;drawn[0]=0;M_Draw();assert(!strstr(drawn,"Paused") && logos==1);paused_caption=1;
  before=changes;
  down(5);M_Keydown(K_ENTER);                       /* Return To Game, New Game, (Save Game greyed), Load Game, Options Menu, Extras, Exit Game */
  drawn[0]=0;M_Draw();
  assert(strstr(drawn,"Do you wish to quit your current game?\nAll unsaved progress will be lost.|") &&
         strstr(drawn,"|No|") && strstr(drawn,"|Yes|") && !strstr(drawn,"Return to main menu?"));
  M_Keydown(K_ENTER);assert(changes==before && key_dest==key_menu);   /* Enter on No, the default: the game stays */
  M_Keydown(K_ENTER);M_Keydown(K_ESCAPE);assert(changes==before && key_dest==key_menu);   /* Escape: the same */
  M_Keydown(K_ENTER);M_Keydown(K_RIGHTARROW);M_Keydown(K_ENTER);   /* Yes: the game is left for the title menu */
  assert(changes==before+1 && !strcmp(queued,"disconnect\naw_main_menu\n") && key_dest==key_game);
  M_ToggleMenu_f();down(1);M_Keydown(K_ENTER);drawn[0]=0;M_Draw();
  assert(strstr(drawn,"Do you want to start a new game and lose your current game?|") && strstr(drawn,"|Yes|"));
  M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);assert(key_dest==key_game && changes==before+1);
  sv.active=false;front();drawn[0]=0;logos=0;M_Draw();   /* the title menu: its own rows, no caption */
  assert(strstr(drawn,"New game|Load game|") && !strstr(drawn,"Paused") && !strstr(drawn,"Return To Game"));   /* four of its rows shown */
  M_Keydown(K_UPARROW);M_Keydown(K_ENTER);drawn[0]=0;M_Draw();   /* Exit game on the title: its own question */
  assert(strstr(drawn,"Exit the game?") && strstr(drawn,"|Cancel|") && !strstr(drawn,"unsaved"));
  M_Keydown(K_ESCAPE);
  /* TITLE-MENU-CREDITS-MISSING-76: the title menu's rows are the original's (OpenMW 0.51 mainmenu.cpp with no game):
   * New game, Load game, Options, Credits, Exit game. Enter on Credits, or a click on it, opens the choice of credits
   * (AMIWIND-CREDITS-PAGE-77), whose Morrowind (lit at its opening) queues the credits video (aw_movie.c
   * aw_title_credits) with the choice staying under it; Escape there is the title menu again, Credits lit. The pause
   * menu above has no Credits (OpenMW shows the button only with no game). Fails on the code before: four rows, no
   * Credits */
  front();mx=160;my=63;drawn[0]=0;M_Draw();   /* the title menu's pointer where its opening puts it */
  assert(strstr(drawn,"New game|Load game|Options|Credits|") && !strstr(drawn,"Exit game"));   /* four of five shown */
  before=changes;down(3);assert(highlight_y==128+3*16);   /* the fourth row, the last one shown, 16 high from 128 */
  M_Keydown(K_ENTER);mx=100;my=144;   /* the choice puts the pointer on Morrowind */
  M_Keydown(K_ENTER);assert(changes==before+1 && !strcmp(queued,"aw_title_credits\n"));
  assert(key_dest==key_menu && !AW_MenuFrontEnd());   /* the choice, under the video */
  M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && highlight_y==128+3*16);
  drawn[0]=0;down(2);assert(highlight_y==128+3*16 && scroll_top==2);   /* past Extras, Exit game, the bottom row: scrolled */
  assert(strstr(drawn,"Options|Credits|Extras|Exit game|") && !strstr(drawn,"Load game"));
  click(40,128+16+8);mx=100;my=144;M_Keydown(K_ENTER);   /* now the second row shown, then Morrowind */
  assert(changes==before+2 && !strcmp(queued,"aw_title_credits\n") && !AW_MenuFrontEnd());
  M_Keydown(K_ESCAPE);assert(AW_MenuFrontEnd());
  key_dest=key_game;sv.active=true;M_ToggleMenu_f();drawn[0]=0;M_Draw();
  assert(!AW_MenuFrontEnd() && !strstr(drawn,"Credits"));
  M_Keydown(K_ESCAPE);sv.active=false;
 }
 check_title_scroll();
 check_credits();
 /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: over the travel box (drawn instead of the menu) the menus' pointer is drawn after
  * the box from its first frame, before any move (as a world window shows its own), where the box's opening put it
  * (AW_MenuPointerPlace); a move moves it alone, never the row of the menu under the box (here the pause menu, opened
  * first); once the box is gone the menu is as it was. Fails on the code before: no pointer over the box, and a move
  * over it changed the hidden menu's row. */
 {
  int before,x,y;
  key_dest=key_game;sv.active=true;M_ToggleMenu_f();assert(key_dest==key_menu && !AW_MenuFrontEnd());
  highlight_y=-1;M_Draw();before=highlight_y;assert(before>=0);
  travel_box=1;cursor_calls=0;M_Draw();assert(cursor_calls==1);
  AW_MenuPointerPlace(100,90);cursor_calls=0;M_Draw();assert(cursor_calls==1 && cursor_x==100 && cursor_y==90);
  AW_MenuMouse(10,54+3*19+5-90);assert(AW_MenuPointer(&x,&y) && x==110 && y==54+3*19+5);
  highlight_y=-1;M_Draw();assert(cursor_x==110 && cursor_y==54+3*19+5 && highlight_y==-1);   /* only the box and it */
  AW_MenuPointerPlace(-5,400);AW_MenuPointer(&x,&y);assert(x==0 && y==199);   /* kept on the screen */
  travel_box=0;highlight_y=-1;M_Draw();assert(highlight_y==before);   /* the menu's row as it was */
  M_Keydown(K_ESCAPE);assert(key_dest==key_game);
 }
 check_menu_script();
 check_title_styles();
 check_title_centred();
 check_extras();
 assert(picture_opens>0 && !AW_ArenaPageHeld());check_duel_page(picture);
#ifdef AW_PIT_LINK
 {
  static const char *const blocked[]={"Starting a new game","Saving","Loading"};
  int i,writes=config_writes,opens=save_opens,old_changes=changes,old_clears=clears;
  char msg[96];
  pit_owns=pit_playing=1;sv.active=true;key_dest=key_game;M_ToggleMenu_f();mx=160;my=63;
  drawn[0]=0;M_Draw();
  assert(key_dest==key_menu && clears>old_clears && !strstr(drawn,"Paused|"));
  assert(strstr(drawn,"Duel continues|") && strstr(drawn,"Leave Arena|"));
  for(i=0;i<3;i++){
   click(100,54+(i+1)*PAUSE_H+3);drawn[0]=0;M_Draw();
   sprintf(msg,"%s is disabled in the Vivec Arena mode.",blocked[i]);
   assert(strstr(drawn,msg) && strstr(drawn,"OK|"));
   click(90,54+4*PAUSE_H+2);drawn[0]=0;M_Draw();assert(strstr(drawn,msg) && !aw_menu_fullscreen());
   if(!i)click(145,129);else M_Keydown(i==1?K_ESCAPE:K_ENTER);
   drawn[0]=0;M_Draw();assert(!strstr(drawn,msg) && save_opens==opens && changes==old_changes);
  }
  M_Keydown(K_DOWNARROW);M_Keydown(K_ENTER);assert(aw_menu_fullscreen());
  mx=160;my=100;page(0);down(16);assert(strstr(help,"settings"));
  M_Keydown(K_ESCAPE);assert(!aw_menu_fullscreen() && config_writes==writes);
  M_Keydown(K_DOWNARROW);M_Keydown(K_DOWNARROW);M_Keydown(K_ENTER);drawn[0]=0;M_Draw();assert(strstr(drawn,"Leave Vivec Arena?|"));
  M_Keydown(K_ENTER);assert(!pit_left && key_dest==key_menu);
  M_Keydown(K_ENTER);pit_playing=0;drawn[0]=0;M_Draw();assert(!strstr(drawn,"Paused|"));
  old_clears=clears;M_Keydown(K_RIGHTARROW);M_Keydown(K_ENTER);
  assert(pit_left==1 && changes==old_changes && key_dest==key_game && clears>old_clears);
 }
#endif
 return 0;
}

int AW_UIFontSize(void){return ui_font_size;}
int AW_UISetFontSize(int n){return 1;}
int AW_SaveAllowed(void){return 0;}
int AW_SaveMenuOpen(int n){save_opens++;return 1;}
int AW_SaveMenuKey(int key){return 0;}
int AW_SaveMenuActive(void){return 0;}
void AW_SaveMenuDraw(void){}
int AW_AutosaveCount(void){return 3;}
void AW_SetAutosaveCount(int n){}

int AW_TravelDraw(void){return travel_box;}
int AW_TravelBoxUp(void){return travel_box;}
int AW_WaitDraw(void){return 0;}
static int load_method=1,buffer_index;
int AW_CellChangeMethod(void){return load_method;}
int AW_StreamOption(int option,int step){static const int sizes[]={128,256,512};if(!option){if(step)load_method=3-load_method;return load_method;}if(step)buffer_index=(buffer_index+(step>0?1:2))%3;return sizes[buffer_index];}

static int voices,dialogue=2,scene_options[]={1,2,1,1};
int AW_UIVoiceStyle(void){return 1;}
int AW_UIVoiceNames(void){return voices;}void AW_UIVoiceNamesToggle(void){voices=!voices;}
int AW_UIDialogueMethod(void){return dialogue;}void AW_UIDialogueCycle(int step){dialogue=(dialogue-1+step+4)%4+1;}
static int text_box=2;int AW_UITextBoxType(void){return text_box;}void AW_UITextBoxTypeSet(int type){text_box=type==1?1:2;}
static int topic_colours=1;int AW_DialTopicColours(void){return topic_colours;}void AW_DialTopicColoursToggle(void){topic_colours=!topic_colours;}
int AW_SceneUIOption(int n,int change){if(change)scene_options[n]=n && n!=3?(scene_options[n]-1+change+3)%3+1:!scene_options[n];return scene_options[n];}

int AW_WorldUIDraw(void){return 0;}
