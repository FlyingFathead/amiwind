/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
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
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box (aw_scene.c), drawn instead of the menu while the test says so */
static int travel_box;
/* Controls > Combat style / Dice rolls / Blocking (aw_combat.c's saved options). */
static float combat_miss=1,combat_dice=1,combat_block=0;   /* the shipped defaults (COMBAT-BLOCK-DEFAULT-62: automatic block) */
/* Controls > Weapon sway (aw_fp_sway, FP-WEAPON-SWAY-61: 1 AmiWind groove, the default; 2 Morrowind stiff). */
static float fp_sway=1;
/* Controls > Sneak key (aw_sneak_toggle, PLAYER-SNEAK-NOT-HELD-69: 1 Toggle, the default; 0 Hold). */
static float sneak_toggle=1;
/* Controls > Melee hits (aw_combat_melee, PLAYER-MELEE-MISSES-LOW-CREATURE-73: 0 Exact, the default; 1 Morrowind cone). */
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
/* Prefs > Always use best attack (aw_combat_best_attack, BEST-ATTACK-OPTION-62: on by default, an AmiWind default). */
static float best_attack=1;
/* Prefs > Plant and mushroom picking (aw_plant_pick, PLANT-PICK-DIRECT-DEFAULT-69: 1 AmiWind by default, 0 Original). */
static float plant_pick=1;
/* Prefs > Alchemy window (aw_alchemy_layout, aw_alchemy.c, ALCHEMY-WINDOW-V2-ICONS-74: 0 Text by default, 1 Pictures). */
static float alchemy_layout;
/* Video > Fog distance indoors and Fog in large rooms (aw_fog.c, LARGE-ROOM-FOG-SETTING-64: 300 and on by default). */
static float fog_indoors=300,fog_large_rooms=1;
/* Prefs > Difficulty (aw_difficulty, aw_combat.c, COMBAT-DIFFICULTY-NOT-SCALED-69: -100 to 100, 0 by default). */
static float difficulty;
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
    if(!strcmp(name,"aw_cull")){assert(value==1 || value==3 || value==4 || value==6);far_detail=value;far_sets++;return;}
    if(!strcmp(name,"aw_tree_crowns")){assert(value==0 || value==1 || value==2);tree_crowns=value;return;}
    if(!strcmp(name,"m_pitch")){pitch_value=value;return;}
    if(!strcmp(name,"aw_player_footsteps")){assert(value==0 || value==1);player_steps=value;return;}
    if(!strcmp(name,"aw_menu_click_sound")){assert(value==0 || value==1);click_sound=value;return;}
    if(!strcmp(name,"aw_fp_sway")){assert(value==1 || value==2);fp_sway=value;return;}
    if(!strcmp(name,"aw_fog_distance_interior")){assert(value>=100 && value<=4*1024);fog_indoors=value;return;}
    if(!strcmp(name,"aw_difficulty")){assert(value>=-100 && value<=100 && value==(float)(int)value);difficulty=value;return;}
    assert(value>=0 && value<=1);
    if(!strcmp(name,"aw_fog_large_rooms")){fog_large_rooms=value;return;}
    if(!strcmp(name,"aw_fog_rows")){fog_rows=value;fog_rows_sets++;return;}
    if(!strcmp(name,"aw_cache_peek")){cache_peek=value;cache_peek_sets++;return;}
    if(!strcmp(name,"aw_combat_miss")){combat_miss=value;return;}
    if(!strcmp(name,"aw_autoram")){autoram=value;return;}
    if(!strcmp(name,"aw_combat_dice")){combat_dice=value;return;}
    if(!strcmp(name,"aw_combat_block")){combat_block=value;return;}
    if(!strcmp(name,"aw_sneak_toggle")){sneak_toggle=value;return;}
    if(!strcmp(name,"aw_combat_melee")){combat_melee=value;return;}
    if(!strcmp(name,"aw_combat_best_attack")){best_attack=value;return;}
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
int Cmd_Argc(void){return 1;}
void Con_Printf(char *fmt,...){}
int COM_FOpenFile(char *name,FILE **f){if(missing || (intro_missing && !strcmp(name,"intro/chargenname1.txt"))){*f=NULL;return -1;}*f=tmpfile();return 124;}
/* aw_region.c AW_SceneMapSize: the scene's own map (no CHIM frame maps in this test). */
int AW_SceneMapSize(const char *n,char *p,int s){char b[64];FILE *f=NULL;int k;sprintf(b,"maps/%s.bsp",n);k=COM_FOpenFile(b,&f);if(f)fclose(f);else k=-1;if(p && s>0){strncpy(p,b,s-1);p[s-1]=0;}return k;}
void IN_AWClearButtons(void){clears++;}
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_scene_menu"))picker=fn;else if(!strcmp(name,"aw_main_menu"))front=fn;}
void Cbuf_AddText(char *s){if(!strcmp(s,"quit\n"))quit++;else{strcpy(queued,s);changes++;}}
/* PAUSE-MENU-CONTINUE-CONFIRM-68: every text the menu draws, in order ("|" after each), the logo's draws, the
 * wrapped questions (the box pipeline) and the Paused caption's switch (aw_ui.c aw_menu_paused_caption) */
static char drawn[4096];static int logos,paused_caption=1;
static void note(const char *s){size_t d=strlen(drawn),n=strlen(s);if(d+n+2<sizeof(drawn)){memcpy(drawn+d,s,n);drawn[d+n]='|';drawn[d+n+1]=0;}}
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *s,int most){
 assert(x>=0 && y>=0 && x+w<=320 && y+h<=200 && most>=1);note(s);}
int AW_UIPausedCaption(void){return paused_caption;}
int AW_UIBackground(void){return 1;}int AW_UILogo(int x,int y){assert(x==60 && y==10);logos++;return 1;}
int AW_UIWidth(const char *s){return strlen(s)*7;}
int AW_UIColor(int r,int g,int b){return r;}
void AW_UIFill(int x,int y,int w,int h,int c){if(c==62){highlight_y=y;highlight_w=w;}if(c==210 && w==2 && h==6)own_cursor++;}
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
static char sens_value[16],help[64];static int photo_colour,tabs_drawn,audio_draws,boxes,full_box,preview_x,previews;
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){assert(y>=0 && y+h<=200 && x>=0 && x+w<=320);note(s);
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
 if(!strcmp(s,"Photo mode") || !strcmp(s,"Leave photo mode")){strcpy(photo_label,s);photo_colour=c;}}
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
 if(x==8){title_box_y=y;title_box_w=w;title_box_h=h;}}
void AW_MusicTitle(void){}
void AW_MusicTitleAfter(double seconds){(void)seconds;}
void AW_MenuMouse(int,int);
static void open_pause(void){M_Menu_Main_f();mx=160;my=63;}
static void click(int x,int y){AW_MenuMouse(x-mx,y-my);mx=x;my=y;M_Keydown(K_MOUSE1);}
/* Options opens on the tab row of the page last shown; a click picks a page. */
static void open_options(void){open_pause();click(100,54+4*19+18);mx=160;my=100;M_Draw();}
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
 /* Always use best attack (BEST-ATTACK-OPTION-62): on by default; Enter or an arrow switches the one saved value */
 down(1);assert(!strcmp(best_label,"Always use best attack: On") && best_attack==1);
 M_Keydown(K_ENTER);M_Draw();assert(best_attack==0 && !strcmp(best_label,"Always use best attack: Off"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(best_attack==1 && !strcmp(best_label,"Always use best attack: On"));
 best_attack=0;M_Draw();assert(!strcmp(best_label,"Always use best attack: Off"));best_attack=1;   /* a console change shows at once */
 /* Plant and mushroom picking (PLANT-PICK-DIRECT-DEFAULT-69): AmiWind by default; Enter or an arrow switches the one
  * saved value to Original and back; a console change (aw_plant_pick, dbg plantpick) shows at once */
 down(1);assert(!strcmp(plants_label,"Plant and mushroom picking: AmiWind") && plant_pick==1 && scroll_top==10 && highlight_y==150);
 M_Keydown(K_ENTER);M_Draw();assert(plant_pick==0 && !strcmp(plants_label,"Plant and mushroom picking: Original"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(plant_pick==1 && !strcmp(plants_label,"Plant and mushroom picking: AmiWind"));
 plant_pick=0;M_Draw();assert(!strcmp(plants_label,"Plant and mushroom picking: Original"));plant_pick=1;
 down(1);assert(scroll_total==20 && scroll_top==11 && highlight_y==150); /* Autosave history (20 rows: topic colours, alchemy window, name labels, best attack, plant picking, text box, difficulty, console stream; no reading font) */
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
 /* Console stream (DEBUG-TEXT-STREAM-SWITCH-73), the last row: On by default; Enter or Right steps the one saved value
  * (dbg consolestream) down, On, Off, Silent, On again; Left the other way; a console change shows at once */
 down(1);assert(!strcmp(stream_label,"Console stream: On") && scroll_top==13 && highlight_y==150);
 M_Keydown(K_ENTER);M_Draw();assert(console_stream==1 && stream_sets==1 && !strcmp(stream_label,"Console stream: Off"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(console_stream==0 && !strcmp(stream_label,"Console stream: Silent"));
 M_Keydown(K_ENTER);M_Draw();assert(console_stream==2 && !strcmp(stream_label,"Console stream: On"));
 M_Keydown(K_LEFTARROW);assert(console_stream==0);M_Keydown(K_LEFTARROW);assert(console_stream==1);
 M_Keydown(K_LEFTARROW);assert(console_stream==2 && stream_sets==6);
 console_stream=1;M_Draw();assert(!strcmp(stream_label,"Console stream: Off"));console_stream=2;
 /* Past the last row: Back, which holds; Up returns to the last row, Up past the first to the tabs. */
 down(3);assert(highlight_y==179 && highlight_w==74 && !strcmp(help,"Enter: back to the menu"));
 up(1);assert(highlight_y==150 && highlight_w==280);
 for(i=0;i<24;i++)M_Keydown(K_MWHEELUP);
 M_Draw();assert(scroll_top==0 && highlight_y==9 && highlight_w==66);
 M_Keydown(K_ENTER);M_Draw();assert(highlight_y==36); /* Enter on the tabs: the first row */
 assert(!reading_labels);   /* every Prefs row drawn above, none of them a reading font row */
 click(240,180);assert(key_dest==key_menu && !aw_menu_fullscreen()); /* Back */
 M_Keydown(K_ESCAPE);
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
  * Morrowind cone, the one saved value of dbg combat melee */
 M_Keydown(K_UPARROW);M_Draw();assert(combat_melee==0 && !strcmp(melee_label,"Melee hits: Exact"));
 M_Keydown(K_ENTER);M_Draw();assert(combat_melee==1 && !strcmp(melee_label,"Melee hits: Morrowind cone"));
 M_Keydown(K_RIGHTARROW);M_Draw();assert(combat_melee==0 && !strcmp(melee_label,"Melee hits: Exact"));
 /* Sneak key above it (PLAYER-SNEAK-NOT-HELD-69): Toggle by default; Enter and the arrows switch Toggle / Hold */
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(sneak_toggle==0);M_Draw();M_Keydown(K_RIGHTARROW);assert(sneak_toggle==1);
 /* Weapon sway above it (FP-WEAPON-SWAY-61): Enter and the arrows switch AmiWind groove / Morrowind stiff */
 M_Keydown(K_UPARROW);M_Keydown(K_ENTER);assert(fp_sway==2);M_Draw();M_Keydown(K_RIGHTARROW);assert(fp_sway==1);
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
 * v0.0.76 had it (192-4*16-4 = 124, 116 at 16 px). Its five rows scroll inside it with the menus' scrollbar on the
 * box's right edge. The keys move the selection, wrapping, and the window follows it; the wheel and the bar (its
 * arrows, its rail, its thumb held and dragged) move the window and never wrap, the selection kept in view (the row
 * under a shown pointer); a click on a row picks the row shown there; Options closed comes back to Options in view.
 * Fails on the code before (44aeb136ad): a box of five rows, 16 or 18 lines taller, its top at 108 or 98, no bar. */
static void check_title_scroll(void){
 static const int sizes[]={0,12,14,16};
 int s,h,top,bar,before;
 sv.active=false;
 for(s=0;s<4;s++){
  ui_font_size=sizes[s];h=sizes[s]>=16?18:16;top=192-4*h;   /* v0.0.76: front_top() = 192-4*front_height() */
  bar=96+6;   /* front_width() is 96 (the widest label, 9 letters of 7, + 16 is less); the bar right of the rows */
  front();mx=160;my=63;drawn[0]=0;scroll_draws=0;title_box_y=title_box_h=-1;M_Draw();
  assert(title_box_y==top-4 && title_box_h==4*h+8 && title_box_y+title_box_h==196);   /* the v0.0.76 box, no taller */
  assert(strstr(drawn,"New game|Load game|Options|Credits|") && !strstr(drawn,"Exit game"));   /* four rows shown */
  assert(scroll_draws==1 && scroll_x==bar && scroll_y==top && scroll_h==4*h && scroll_total==5 && scroll_visible==4);
  assert(scroll_top==0 && scroll_x+10+4==8+title_box_w);   /* inside the frame: 4 lines from its right, as the rows from its left */
  assert(highlight_y==top);   /* New game */
  /* the keys: Down to Credits, the window stays; Down to Exit game, it scrolls by one; Down wraps to New game and the
   * window with it; Up wraps back to Exit game; Tab moves as Down */
  down(3);assert(highlight_y==top+3*h && scroll_top==0);
  drawn[0]=0;down(1);assert(highlight_y==top+3*h && scroll_top==1);
  assert(strstr(drawn,"Load game|Options|Credits|Exit game|") && !strstr(drawn,"New game"));
  down(1);assert(highlight_y==top && scroll_top==0);
  up(1);assert(highlight_y==top+3*h && scroll_top==1);
  M_Keydown(K_TAB);M_Draw();assert(highlight_y==top && scroll_top==0);
  /* the wheel, the pointer hidden (a key hides it): one row at a time, the selection kept in view, no wrap */
  up(1);
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top+3*h);   /* Credits: Exit game left the view */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top+3*h);   /* the first window: no wrap */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1 && highlight_y==top+2*h);   /* Credits stays selected */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1 && highlight_y==top+2*h);   /* the last window: no wrap */
  /* the pointer shown over the first row shown: after the wheel the row under it is the selected one */
  AW_MenuMouse(40-mx,top+h/2-my);mx=40;my=top+h/2;M_Draw();assert(highlight_y==top && scroll_top==1);   /* Load game */
  M_Keydown(K_MWHEELUP);M_Draw();assert(scroll_top==0 && highlight_y==top);   /* New game under it now */
  M_Keydown(K_MWHEELDOWN);M_Draw();assert(scroll_top==1 && highlight_y==top);   /* Load game again */
  /* the bar: its upper arrow steps up one row, its lower arrow down one; the rail below the thumb puts the thumb there */
  click(bar+5,top+4);M_Draw();assert(scroll_top==0);
  click(bar+5,top+4*h-4);M_Draw();assert(scroll_top==1);
  click(bar+5,top+4);M_Draw();assert(scroll_top==0);
  click(bar+5,top+4*h-12);M_Draw();assert(scroll_top==1);
  /* the thumb held (a press on it does not move it) and dragged up past the bar's top: the first window; down past its
   * bottom: the last; released, a move scrolls nothing */
  click(bar+5,top+2*h);M_Draw();assert(scroll_top==1);
  keydown[K_MOUSE1]=true;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==0);
  AW_MenuMouse(0,400);my=199;M_Draw();assert(scroll_top==1);
  keydown[K_MOUSE1]=false;
  AW_MenuMouse(0,-400);my=0;M_Draw();assert(scroll_top==1);
  /* a click on a row picks the row shown there (the window at 1): the first, Load game, its browser; the third,
   * Credits, the credits; the last, Exit game, its question, which Escape leaves for Exit game still in view; the
   * second, Options, whose Escape comes back to Options in view */
  before=save_opens;click(40,top+1);assert(save_opens==before+1 && AW_MenuFrontEnd());
  before=changes;click(40,top+2*h+h/2);assert(changes==before+1 && !strcmp(queued,"aw_title_credits\n") && AW_MenuFrontEnd());
  click(40,top+4*h-1);mx=100;my=144;   /* the question puts the pointer on its Cancel */
  drawn[0]=0;M_Draw();assert(strstr(drawn,"Exit the game?") && !AW_MenuFrontEnd());
  M_Keydown(K_ESCAPE);M_Draw();assert(AW_MenuFrontEnd() && scroll_top==1 && highlight_y==top+3*h);
  click(40,top+h+2);assert(aw_menu_fullscreen());mx=160;my=100;   /* Options puts the pointer at 160,100 */
  M_Keydown(K_ESCAPE);M_Draw();assert(!aw_menu_fullscreen() && AW_MenuFrontEnd() && scroll_top==1 && highlight_y==top+h);
  /* no game data for New game (greyed, skipped by the keys): Up from Load game wraps past it to Exit game */
  intro_missing=1;front();M_Keydown(K_DOWNARROW);M_Keydown(K_UPARROW);M_Draw();assert(scroll_top==1 && highlight_y==top+3*h);
  intro_missing=0;
 }
 ui_font_size=14;
 /* the pause menu is not this list: its six rows and no bar; the wheel there moves the selection as Down */
 key_dest=key_game;sv.active=true;M_ToggleMenu_f();scroll_draws=0;M_Draw();assert(!AW_MenuFrontEnd() && !scroll_draws);
 assert(highlight_y==54);M_Keydown(K_MWHEELDOWN);M_Draw();assert(highlight_y==54+19 && !scroll_draws);
 M_Keydown(K_ESCAPE);assert(key_dest==key_game);sv.active=false;
}
cvar_t aw_drawdistance={"aw_drawdistance","540",true,false,540};
int main(void){
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;sv.active=true;
 M_Init();assert(picker && front && aw_menu_fullscreen && !aw_menu_fullscreen());
 key_dest=key_game;open_pause();M_Draw();assert(scr_copyeverything && !aw_menu_fullscreen());M_Keydown(K_ESCAPE);assert(key_dest==key_game);
 /* Exact row boundaries are also the click boundaries; unavailable rows do nothing. */
 open_pause();click(100,54+2*19+18);assert(key_dest==key_menu && !changes);
 click(100,54+3*19);assert(key_dest==key_menu && !changes);
 click(100,54+1*19);M_Draw();assert(!changes && key_dest==key_menu);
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
         strstr(drawn,"|Load Game|") && strstr(drawn,"|Options Menu|") && strstr(drawn,"|Exit Game|"));
  assert(!strstr(drawn,"Main menu") && !strstr(drawn,"Return to game"));
  paused_caption=0;drawn[0]=0;M_Draw();assert(!strstr(drawn,"Paused") && logos==1);paused_caption=1;
  before=changes;
  down(4);M_Keydown(K_ENTER);                       /* Return To Game, New Game, (Save Game greyed), Load Game, Options Menu, Exit Game */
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
   * New game, Load game, Options, Credits, Exit game. Enter on Credits, or a click on it, queues the credits video
   * (aw_movie.c aw_title_credits) and the title menu stays under it, its row still lit; the pause menu above has no
   * Credits (OpenMW shows the button only with no game). Fails on the code before: four rows, no Credits */
  front();mx=160;my=63;drawn[0]=0;M_Draw();   /* the title menu's pointer where its opening puts it */
  assert(strstr(drawn,"New game|Load game|Options|Credits|") && !strstr(drawn,"Exit game"));   /* four of five shown */
  before=changes;down(3);assert(highlight_y==128+3*16);   /* the fourth row, the last one shown, 16 high from 128 */
  M_Keydown(K_ENTER);assert(changes==before+1 && !strcmp(queued,"aw_title_credits\n"));
  assert(key_dest==key_menu && AW_MenuFrontEnd());
  M_Draw();assert(highlight_y==128+3*16);
  drawn[0]=0;down(1);assert(highlight_y==128+3*16 && scroll_top==1);   /* Exit game, the last row: the list scrolled */
  assert(strstr(drawn,"Load game|Options|Credits|Exit game|") && !strstr(drawn,"New game"));
  click(40,128+2*16+8);assert(changes==before+2 && !strcmp(queued,"aw_title_credits\n") && AW_MenuFrontEnd());   /* now the third row shown */
  key_dest=key_game;sv.active=true;M_ToggleMenu_f();drawn[0]=0;M_Draw();
  assert(!AW_MenuFrontEnd() && !strstr(drawn,"Credits"));
  M_Keydown(K_ESCAPE);sv.active=false;
 }
 check_title_scroll();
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
