/* SPDX-License-Identifier: GPL-2.0-or-later
 * Bounded proportional UI. Converted artwork is private external data.
 * Console font/atlas are independent and remain unchanged.
 */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_quickchar.h"
#include "aw_inventory.h"
#include "aw_story.h"
#include "aw_tryalloc.h"
#include "aw_layout.h"
#include "aw_format.h"
extern byte *draw_chars;
/* UI-NO-SHARED-LAYOUT-67: what is drawn is recorded for the layout check while a check records (aw_layout.h); a
 * button's own frame and label are recorded as the button and its label, not as a box of their own */
static int recording_button;
static void text_bounds(const char *text,int *left,int *top,int *right,int *bottom);
static void record_text(int x,int y,const char *text) {
    char line[128];int n,l,t,r,b;const char *p=text,*end;
    if(!AW_LayoutRecording)return;
    while(*p){
        end=strchr(p,'\n');n=end?(int)(end-p):(int)strlen(p);
        if(n>(int)sizeof(line)-1)n=sizeof(line)-1;
        memcpy(line,p,n);line[n]=0;
        text_bounds(line,&l,&t,&r,&b);
        if(r>l && b>t)AW_LayoutRecord(AW_LAYOUT_TEXT,x+l,y+t,r-l,b-t,line);
        if(!end)break;
        p=end+1;y+=AW_UIHeight();
    }
}
extern int scr_copyeverything;
static byte font_storage[26624],book_font[26624],skin[4104];
static byte *font=font_storage;
static int book_font_bytes,book_font_loaded;
/* Optional paper-only candidate; allocate its actual size once, not a full
 * second static font bank. No allocation on TTF/original builds. */
static byte *paper_font;
static int paper_font_bytes,paper_font_loaded;
static byte background[64776],loading_background[64776];
static int loading_state,loading_next;
static cvar_t loading_style={"aw_loading_style","normal",false};
static cvar_t region_loading={"aw_region_loading","1",true};
static cvar_t region_loading_delay={"aw_region_loading_delay","2",true};
static double next_loading_delay,loading_delay,loading_started;
static int next_loading_region,loading_region;

/* Shared proportional scrollbar for menus and future dialogue/topic panes.
 * Geometry is bounded; drawing and hit testing use the same ten-pixel rail. */
static void scroll_metrics(int height,int total,int visible,int top,int *start,int *thumb) {
    int rail=height-20,range=total-visible;
    if(top<0)top=0;
    if(top>range)top=range;
    *thumb=rail*visible/total;if(*thumb<8)*thumb=8;if(*thumb>rail)*thumb=rail;
    *start=10+(range?(rail-*thumb)*top/range:0);
}
void AW_UIScrollbar(int x,int y,int height,int total,int visible,int top) {
    int start,thumb,i,gold,dark;
    if(total<=visible || visible<1 || height<32)return;
    scroll_metrics(height,total,visible,top,&start,&thumb);
    gold=AW_UIColor(210,184,121);dark=AW_UIColor(54,47,32);
    AW_UIFill(x,y,10,height,dark);AW_UIFill(x,y,1,height,gold);AW_UIFill(x+9,y,1,height,gold);
    for(i=0;i<4;i++){
        AW_UIFill(x+4-i,y+2+i,2+i*2,1,gold);
        AW_UIFill(x+4-i,y+height-3-i,2+i*2,1,gold);
    }
    AW_UIFill(x+2,y+start,6,thumb,gold);
    if(thumb>4)AW_UIFill(x+3,y+start+2,4,thumb-4,dark);
}
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top) {
    int start,thumb,position,range=total-visible,travel;
    if(mx<x || mx>=x+10 || my<y || my>=y+height || range<=0 || visible<1 || height<32)return -1;
    if(my<y+10)return top>0?top-1:0;
    if(my>=y+height-10)return top<range?top+1:range;
    scroll_metrics(height,total,visible,top,&start,&thumb);travel=height-20-thumb;
    position=my-y-10-thumb/2;if(position<0)position=0;if(position>travel)position=travel;
    return travel?(position*range+travel/2)/travel:0;
}
static int next_loading_style=-1,loading_active,loading_blank,loading_frozen;
static int loading_width,loading_height;
static byte loading_black_palette[768];
static byte logo[8008];
static int logo_state;
static int background_state;
static int font_bytes,font_height=8,line_height=10,skin_ready,initialized;
static unsigned font_revision;
static cvar_t ui_readable={"aw_ui_readable","1",true};
static cvar_t ui_font={"aw_ui_font","14",true};
static cvar_t ui_hud={"aw_ui_hud","1",true};
static cvar_t ui_frame={"aw_ui_frame","0",true};
static cvar_t modal_freeze={"aw_modal_freeze","1",true};
static cvar_t modal_black={"aw_modal_black","1",true};
static cvar_t ui_mode={"aw_ui_mode","2",true};
int (*aw_death_prompt_active)(void);
static int death_prompt(void) {return aw_death_prompt_active && aw_death_prompt_active();}
/* A script's MessageBox with buttons (aw_msgbox.c sets it at its first box): the world waits for the choice. */
int (*aw_msgbox_active)(void);
static int message_box(void) {return aw_msgbox_active && aw_msgbox_active() && key_dest==key_game;}

/* Inspect current ownership instead of setting sv.paused: nested menus and an
 * existing explicit pause survive close/cancel/load. The screens that black out
 * the view behind them; subtitles and the sky gallery keep their world context,
 * and the windows drawn over the frozen view are added in window_open() below. */
static int modal_world_active(void) {
    return key_dest==key_menu || AW_CharacterActive() || AW_QuickCharActive() || AW_ReaderActive() ||
        AW_GalleryModal() || death_prompt() || message_box();
}
static int world_ready(void) {
    /* Sign-on and remote/demo traffic must keep progressing. */
    return sv.active && svs.maxclients==1 && cls.state==ca_connected && cls.signon==SIGNONS &&
        !cls.demoplayback && !AW_MovieActive();
}
static int modal_world_ready(void) {return modal_world_active() && world_ready();}
/* LOOT-WINDOW-GAME-NOT-PAUSED-72: ONE rule for what holds the world. The original takes the game out of game mode for
 * every window: OpenMW pauses each GUI mode (files/data/scripts/omw/ui.lua modePause), the console and a box waiting
 * for a choice (mwworld/datetimemanager.cpp updateIsPaused), and a paused frame updates no actor, physics, world or game
 * clock (engine.cpp); read, not copied. Here a window is open when the screens above are, and also the container window
 * (aw_cstrip.c: a container, a body, a companion's share; it keeps key_dest on the game, so nothing held the world
 * behind it: a bystander walked and greeted over a looted body) and the console (Quake's key_game rule stopped the
 * actors and the clock only: the scripts' time, the scene and intro ticks and the client's effects ran on). The
 * blackout stays with the screens above (modal_world_ready): the container window and the console keep the frozen
 * view drawn behind them.
 * SHIP-PROMPTS-WORLD-NOT-HELD-72: the ship's two windows (aw_intro.c) hold the world too, drawn over the frozen view
 * like the container window. The name entry is CharGenNameNPC's EnableNameMenu, a window of its own in the original
 * (OpenMW opens it as the GUI mode GM_Name, which pauses: ui.lua modePause); the guard's movement box is CharGenWalkNPC
 * state 30, MessageBox "..." with its "Ok" button: a box that waits for a choice, which OpenMW pauses as its interactive
 * box (datetimemanager.cpp updateIsPaused); both scripts return while MenuMode is 1 (read in the masters and OpenMW,
 * not copied). Until v0.0.72 they were left out by a v0.0.29 design note, never a decision of the maintainer: the
 * clarification of 5 October on MODAL-WORLD-29 asks that every window holds the world. */
/* GAME-RECORDER-61: the macro recorder holds the world as the open console does, whatever aw_modal_freeze says: while
 * a macro is recorded with the console open (its frames are left out of the recording) and while a macro's run waits
 * between its stretches of play (its console commands run then), so the world stands still in both alike. */
static int window_open(void) {
    return modal_world_active() || key_dest==key_console || (aw_cstrip_open_now && aw_cstrip_open_now()) ||
        AW_RecorderHolds() || AW_IntroPromptActive();
}
int AW_ModalWorldFrozen(void) {
    return (AW_RecorderHolds() || AW_InventoryActive() || modal_freeze.value!=0 ||
            death_prompt() || message_box()) && window_open() && world_ready();
}
/* LOOT-WINDOW-GAME-NOT-PAUSED-72: the world's own clock for what is timed by realtime outside the server's frame (the
 * actors' animation picks at the send and their forced groups, aw_animkit.c): realtime less the time a window held
 * the world, so it stands while one is open and an idle, a turn or a swing goes on where it stood once it closes
 * (OpenMW updates no animation in a paused frame: engine.cpp, mwmechanics/actors.cpp; read, not copied). */
static double world_held_total,world_held_from;
static int world_held;
/* GAME-RECORDER-WORLD-CLOCK-73: while the gameplay recorder records or plays, the clock is the recorder's (the game
 * time of the frames it kept or played, aw_recorder.c AW_RecorderClock) from where this clock stood when it began, so a
 * playback's animation follows the recorded frames on any machine; when it lets go, realtime goes on from there */
static double recorder_base,recorder_last;
static int recorder_clocked;
double AW_WorldClock(void);   /* its prototype here: aw_animkit.c declares it too (quakedef.h keys builder stages) */
double AW_WorldClock(void) {
    int frozen=AW_ModalWorldFrozen();double now,t;
    if(frozen && !world_held){world_held=1;world_held_from=realtime;}
    else if(!frozen && world_held){world_held=0;world_held_total+=realtime-world_held_from;}
    now=(world_held?world_held_from:realtime)-world_held_total;
    if(AW_RecorderClock(&t)){
        if(!recorder_clocked){recorder_clocked=1;recorder_base=now-t;}
        return recorder_last=recorder_base+t;
    }
    if(recorder_clocked){recorder_clocked=0;world_held_total+=now-recorder_last;now=recorder_last;}
    return now;
}
/* Only the explicit legacy value selects V1; invalid values use V2. */
int AW_UIMode(void) {return ui_mode.value==1?1:2;}
int AW_ModalBlackBackground(void) {return modal_black.value!=0;}
/* aw_menu.c: the Options screen covers the whole screen (OPTIONS-CROSSHAIR-STYLE-48). */
int (*aw_menu_fullscreen)(void);
/* aw_listbox.c sets it at its first box: 0 no box, 1 a box over the view to render, 2 over its kept copy. */
int (*aw_listbox_over_world)(void);
/* DIALOGUE-BACKDROP-HUD-60: aw_dialwin.c sets it (NULL in fixtures): 1 while the dialogue window is open. The dialogue
 * screen is drawn over plain black whatever aw_modal_black says (no view render under it), and the status bars and
 * compass are not drawn behind it (aw_hud.c Sbar_Draw). */
int (*aw_ui_dialogue_backdrop)(void);
/* DIALOGUE-MSGBOX-BEHIND-60: screen.c sets it while a world window or the container strip is open and the messages
 * are drawn over it: the notice box then leaves the strip under the view as it is (no black fill beside the box). */
int aw_ui_over_window;
int AW_ModalWorldHidden(void) {
    /* Blackout is independent of simulation pause. An opaque background can
     * skip world drawing without a saved framebuffer; with black disabled,
     * draw the existing background using the selected world-clock policy.
     * The full-screen Options panel hides the world whatever the policy: it is
     * not drawn behind it at all. */
    if(aw_menu_fullscreen && aw_menu_fullscreen() && !cl.intermission && !death_prompt())return 1;
    if(aw_ui_dialogue_backdrop && aw_ui_dialogue_backdrop() && modal_world_ready() && !cl.intermission && !death_prompt())
        return 1;
    /* The console-font list box (aw_listbox.c: dbg tp, later dbg weapon / dbg gear) sits ON TOP of the game, as
     * the console does: the view keeps drawing behind it whatever aw_modal_black says (TP-PICKER-57). */
    if(aw_listbox_over_world && !AW_InventoryActive()){
        int box=aw_listbox_over_world();
        if(box==1)return 0;                    /* render the view once */
        if(box==2)return 1;                    /* its kept copy is put back (screen.c aw_listbox_restore) */
    }
    return (AW_InventoryActive() || AW_ModalBlackBackground()) && modal_world_ready() && !cl.intermission && !death_prompt();
}
void AW_ModalFrame(void) {
    static int was_frozen,was_hidden;
    int frozen=AW_ModalWorldFrozen(),hidden=AW_ModalWorldHidden();
    if(frozen || frozen!=was_frozen)IN_AWClearButtons();
    if(frozen!=was_frozen || hidden!=was_hidden)scr_fullupdate=0;
    was_frozen=frozen;was_hidden=hidden;
    AW_WorldClock();   /* LOOT-WINDOW-GAME-NOT-PAUSED-72: the world's clock sees every frame's window state */
}
static cvar_t dialogue_method={"aw_dialogue_box_display_method","3",true};
static cvar_t dialogue_layout={"aw_dialogue_box_layout","3",true};
static cvar_t voice_names={"aw_show_speaker_name_during_voiceovers","0",true};
static cvar_t voice_style={"aw_voice_dialogue_display_style","2",true};
static int subtitle_voice;
static int subtitle_pickup;
static cvar_t animate_item_pickups={"aw_animate_item_pickups","1",true};
/* SUBTITLE-BOX-HIDES-STATS-63: the text box type. 1 = the strip rises in (about a sixth of a second) and the whole
 * strip under the view is blackened first; 2 (the default) = the same box in the same place, drawn at once (no
 * per-frame slide) and nothing outside its own rectangle drawn, so the stat bars beside it stay visible. The HUD
 * (AW_UIHud) repaints the strip every frame, so the box leaves no pixels behind when it goes. */
static cvar_t text_box_type={"aw_text_box_type","2",true};
/* PAUSE-MENU-CONTINUE-CONFIRM-68 (the maintainer, 22 November 2026: the screen Escape opens in play should say that the
 * game is paused): 1 (the default) writes "Paused" in the game's font where the title menu has the AmiWind logo, on the
 * menu opened in play; 0 draws the logo there as the title menu does (the original game shows no such caption). Saved. */
static cvar_t paused_caption={"aw_menu_paused_caption","1",true};
int AW_UIPausedCaption(void);
int AW_UIPausedCaption(void){return paused_caption.value!=0;}
/* UI-CLICK-SOUND-TOGGLE-73 (the maintainer's request of 11 December 2026: the menus' mouse click sound switched on or
 * off from the Audio options and the console, on by default): 1 (the default; an options file without the key reads as
 * on) plays "Menu Click" on a window's button, a dialogue topic or answer, the help window's rows and buttons; 0 plays
 * none of them and changes nothing else. Saved; Options > Audio > Menu click sound, dbg clicksound. */
static cvar_t click_sound={"aw_menu_click_sound","1",true};
int AW_UIClickSound(void);
int AW_UIClickSound(void){return click_sound.value!=0;}
int AW_UITextBoxType(void){return text_box_type.value==1?1:2;}
void AW_UITextBoxTypeSet(int type){Cvar_SetValue(text_box_type.name,type==1?1:2);scr_copyeverything=1;}
static unsigned subtitle_revision;
static int ink[3],black,muted;
static char subtitle[4096],speaker[80];
static double subtitle_until,subtitle_started;
static float panel_position;
static int u16(const byte *p){return p[0]+(p[1]<<8);}
int AW_UIValidateFont(const byte *p,int n) {
    int i,offset,w,h;
    if(n<2056 || memcmp(p,"AWF1",4) || (p[4]!=12 && p[4]!=14 && p[4]!=16) ||
       p[5]!=p[4]+2 || n!=2056+u16(p+6) || n>26624)return 0;
    for(i=0;i<256;i++) {
        const byte *m=p+8+i*8;offset=u16(m);w=m[2];h=m[3];
        if(w>32 || h>32 || m[6]>32 || m[7] || offset+(w*h+3)/4>n-2056 ||
           (signed char)m[4]<-32 || (signed char)m[4]>32 ||
           (signed char)m[5]<-32 || (signed char)m[5]>32)return 0;
    }
    return 1;
}
/* MENU-PALETTE-RED-CAST-68: the scene palette's cool ice and snow ramp (config/scene-palette-ramp.json; tools/prepare_quake.py
 * scene_palette writes it over 16 near-duplicate warm entries) is for the textures. The UI's own colour picks skip it, so
 * the menus, the HUD and the console keep the colours they had before the ramp: white text stays the cream of entry 254
 * (238,221,170), not the ramp's cool white of entry 104. An entry is skipped only while the live palette holds the ramp's
 * colour there; any other palette skips nothing. tests/test_prepare_quake_palette.py keeps this table equal to the
 * config file. The mask is rebuilt only when the bytes it reads change (one small compare a pick).
 * HEART-CHAMBER-COLOURS-TURN-BROWN-72: the dark red ramp written after it (config/scene-palette-red-ramp.json) is
 * skipped the same way, so the interface, the console and the spell effects' colour picks (aw_magic.c) keep the
 * entries they had before it. */
static const byte ice_ramp[16][4]={
    {104,228,230,235},{97,205,208,209},{101,186,189,193},{189,166,172,179},{80,151,156,159},{90,141,142,145},
    {137,119,133,145},{111,128,129,130},{153,116,116,118},{78,104,117,128},{136,104,105,106},{175,89,101,110},
    {172,93,93,95},{107,79,85,92},{108,65,74,82},{154,52,60,67}};
static const byte red_ramp[16][4]={
    {50,224,132,101},{75,163,84,68},{84,124,56,41},{89,89,47,35},{112,92,32,21},{121,72,34,25},
    {129,69,22,15},{139,56,26,20},{141,48,19,15},{142,57,13,10},{149,38,16,14},{161,48,9,8},
    {164,47,3,3},{165,38,7,6},{184,47,1,2},{185,27,6,5}};
#define RAMP_ROWS 32
static const byte *ramp_row(int k){return k<16?ice_ramp[k]:red_ramp[k-16];}
/* DIALOGUE-HOVER-COLOURS-MISSING-73: THE WINDOW INKS. The game palette may hold no entry near a colour a window must
 * show exactly: the dialogue's topic golds (unlit 202,165,96, whose nearest entry is a status-bar salmon 214,154,123;
 * held 243,237,221, whose nearest is the hover cream 238,221,170: measured off the v0.0.73-dev11 stills, where a pick
 * by AW_UIColor drew both). AW_UI_INKS entries of the reserved status-bar bank (tools/ui_palette.py, 225-253) carry
 * such colours instead: a window shows the game palette with its colours written there (AW_UIInkPalette, returned by
 * its palette hook to AW_UIMenuPalette while it is open), and AW_UIColor never picks them (they are skipped as the
 * ramps are), so nothing else drawn on such a screen takes an ink's colour. Measured on the v0.0.73 image: 240 and 253
 * are drawn only in the green and yellow bars' bottom rows (gfx/ui.awu rows 45-47; the bars are not drawn behind a
 * window), 236 by no UI art, the title bar art and the cursor use none of the three, and none of the engine's colour
 * picks (its 78 literal AW_UIColor colours) lands on any of them. Item and effect icons do use 240 and 253, so a
 * screen with icons (the Enchanting window) shows the game palette, not its inks. */
#define AW_UI_INKS 3
static const byte ui_ink[AW_UI_INKS]={240,236,253};
static byte ramp_skip[256],ramp_seen[RAMP_ROWS*3];static const byte *ramp_palette;
static void ramp_refresh(void) {
    byte now[RAMP_ROWS*3];int k;
    if(!host_basepal){ramp_palette=NULL;memset(ramp_skip,0,sizeof(ramp_skip));for(k=0;k<AW_UI_INKS;k++)ramp_skip[ui_ink[k]]=1;return;}
    for(k=0;k<RAMP_ROWS;k++)memcpy(now+k*3,host_basepal+ramp_row(k)[0]*3,3);
    if(ramp_palette==host_basepal && !memcmp(now,ramp_seen,sizeof(now)))return;
    ramp_palette=host_basepal;memcpy(ramp_seen,now,sizeof(now));memset(ramp_skip,0,sizeof(ramp_skip));
    for(k=0;k<RAMP_ROWS;k++)if(!memcmp(now+k*3,ramp_row(k)+1,3))ramp_skip[ramp_row(k)[0]]=1;
    for(k=0;k<AW_UI_INKS;k++)ramp_skip[ui_ink[k]]=1;
}
/* the palette entry of window ink K (0 .. AW_UI_INKS-1), -1 none (declared here and by its callers) */
int AW_UIInk(int k);
int AW_UIInk(int k){return k>=0 && k<AW_UI_INKS?ui_ink[k]:-1;}
/* the game palette with ink k shown as RGB[k] (0xRRGGBB) for k below N (at most AW_UI_INKS): what a window that needs
 * exact colours returns from its palette hook while it is open (rebuilt on every call: 768 bytes copied, once a frame);
 * NULL without a palette */
byte *AW_UIInkPalette(const unsigned long *rgb,int n);
static byte ink_palette[768];
byte *AW_UIInkPalette(const unsigned long *rgb,int n){
    int k;byte *p;
    if(!host_basepal || !rgb)return NULL;
    memcpy(ink_palette,host_basepal,sizeof(ink_palette));
    for(k=0;k<n && k<AW_UI_INKS;k++){
        p=ink_palette+ui_ink[k]*3;p[0]=(byte)(rgb[k]>>16);p[1]=(byte)(rgb[k]>>8);p[2]=(byte)rgb[k];
    }
    return ink_palette;
}
/* 1 when the UI may pick palette entry I (aw_console.c's background colour asks it too; declared here and by its caller,
 * not in a header a CHIM stage keys) */
int AW_UIColorUsable(int i);
int AW_UIColorUsable(int i){ramp_refresh();return i>=0 && i<256 && !ramp_skip[i];}
/* PAUSE-MENU-CONTINUE-CONFIRM-68: the game's own text of the game setting KEY (a GMST of the owned master) as
 * tools/prepare_player_view.py writes it into view/settings.txt ('NAME VALUE' lines, a newline written as \n), read
 * from disk when asked (a menu opening or a confirmation, never a frame); FALLBACK, the original's English, when the
 * image has no such line. Copied into OUT (SIZE bytes, cut there); returns OUT. Declared here and by its callers. */
const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size);
const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size) {
    FILE *f=NULL;char line[256];const char *src=fallback?fallback:"";size_t n=strlen(key);int i=0;
    if(!out || size<=0)return out;
    if(COM_FOpenFile("view/settings.txt",&f)>=0 && f){
        while(fgets(line,sizeof(line),f)){
            line[strcspn(line,"\r\n")]=0;
            if(!strncmp(line,key,n) && line[n]==' ' && line[n+1]){src=line+n+1;break;}
        }
        fclose(f);
    }
    for(;*src && i<size-1;src++){
        if(src[0]=='\\' && src[1]=='n'){out[i++]='\n';src++;}
        else out[i++]=*src;
    }
    out[i]=0;
    return out;
}
/* The same for COUNT keys in ONE pass over the file (a menu's labels and questions: one file open, not one a key):
 * KEYS[k] into OUT + k*STRIDE (STRIDE bytes each), FALLBACKS[k] where the file has no line for it. */
void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count);
static void game_text_copy(char *out,int size,const char *src) {
    int i=0;
    for(;*src && i<size-1;src++){
        if(src[0]=='\\' && src[1]=='n'){out[i++]='\n';src++;}
        else out[i++]=*src;
    }
    out[i]=0;
}
void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count) {
    FILE *f=NULL;char line[256];int k;size_t n;
    if(!out || stride<=0 || count<=0)return;
    for(k=0;k<count;k++)game_text_copy(out+k*stride,stride,fallbacks && fallbacks[k]?fallbacks[k]:"");
    if(COM_FOpenFile("view/settings.txt",&f)<0 || !f)return;
    while(fgets(line,sizeof(line),f)){
        line[strcspn(line,"\r\n")]=0;
        for(k=0;k<count;k++){
            n=strlen(keys[k]);
            if(!strncmp(line,keys[k],n) && line[n]==' ' && line[n+1]){game_text_copy(out+k*stride,stride,line+n+1);break;}
        }
    }
    fclose(f);
}
int AW_UIColor(int r,int g,int b) {
    int i,best=0,distance=2147483647,dr,dg,db,d;
    ramp_refresh();
    for(i=0;i<256;i++){if(ramp_skip[i])continue;dr=host_basepal[i*3]-r;dg=host_basepal[i*3+1]-g;db=host_basepal[i*3+2]-b;
        d=dr*dr+dg*dg+db*db;if(d<distance){distance=d;best=i;}}
    return best;
}
void AW_UIFill(int x,int y,int w,int h,int color) {
    int bottom=y+h,right=x+w;
    if(x<0)x=0;
    if(y<0)y=0;
    if(right>(int)vid.width)right=(int)vid.width;
    if(bottom>(int)vid.height)bottom=(int)vid.height;
    if(right<=x || bottom<=y)return;
    for(;y<bottom;y++)memset(vid.buffer+y*vid.rowbytes+x,color,right-x);
}
static int read_asset(char *path,byte *out,int capacity) {
    FILE *f=NULL;int n=COM_FOpenFile(path,&f);
    if(!f)return 0;
    if(n<=0 || n>capacity || fread(out,1,n,f)!=(size_t)n){fclose(f);return 0;}
    fclose(f);return n;
}
static int select_font(int size) {
    byte candidate[26624];char path[32];int n;
    if(!size){font_bytes=0;font_height=8;line_height=10;return 1;}
    if(size!=12 && size!=14 && size!=16)return 0;
    n=0;
    if(ui_readable.value){sprintf(path,"gfx/magicclear%ld.awf",(long)size);n=read_asset(path,candidate,sizeof(candidate));}
    if(!AW_UIValidateFont(candidate,n)){sprintf(path,"gfx/magic%ld.awf",(long)size);n=read_asset(path,candidate,sizeof(candidate));}
    if(!AW_UIValidateFont(candidate,n))return 0;
    memcpy(font,candidate,n);font_revision++;font_bytes=n;font_height=font[4];line_height=font[5];return 1;
}
int AW_UIBackground(void) {
    int x,y;byte *row;
    if(!background_state){
        background_state=read_asset("gfx/menu.awb",background,sizeof(background))==sizeof(background) &&
            !memcmp(background,"AWB2",4) && u16(background+4)==320 && u16(background+6)==200?1:-1;
    }
    if(background_state<0)return 0;
    for(y=0;y<(int)vid.height;y++){
        row=background+776+(y*200/vid.height)*320;
        for(x=0;x<(int)vid.width;x++)vid.buffer[y*vid.rowbytes+x]=row[x*320/(int)vid.width];
    }
    return 1;
}
void AW_SetNextLoadingStyle(aw_loading_style_t style) {
    next_loading_style=style>=AW_LOADING_NORMAL && style<=AW_LOADING_FROZEN?style:AW_LOADING_NORMAL;
    next_loading_delay=0;next_loading_region=0;
}
void AW_SetNextLoadingDelay(void) {
    double seconds=region_loading_delay.value;
    /* NaN/negative means immediate; positive infinity/large values cap at 60. */
    if(!(seconds>=0))seconds=0;
    if(seconds>60)seconds=60;
    next_loading_delay=seconds;next_loading_region=1;
}
int AW_LoadingDelayed(void){return loading_active && loading_delay>0;}
int AW_LoadingDelayExpired(void) {
    double now;
    if(!AW_LoadingDelayed())return 0;
    now=Sys_FloatTime();
    if(now-loading_started<loading_delay)return 0;
    loading_delay=0;return 1;
}
int AW_RegionLoadingFrozen(void){return region_loading.value!=0;}
void AW_RegionLoadingToggle(void){Cvar_SetValue(region_loading.name,!AW_RegionLoadingFrozen());}
int AW_LoadingFrozen(void){
    return loading_active && loading_frozen && (int)vid.width==loading_width && (int)vid.height==loading_height;
}
/* LOADING-PROGRESS-BAR-73: the loading screen's bar, so that a long load is seen to move and a stopped one names its
 * step. The load's steps (aw_load_phase, set by sv_main.c, cl_parse.c and host_cmd.c; snd_dma.c passes each one here)
 * each own a part of the bar up to their end in loadbar_steps; inside a step the load's own work moves it: a room's
 * models one by one (chim/chim_room.c, AW_LoadBarCount) and every read slice, file call (a lookup, an open, a read, a
 * seek: aw_spike.h aw_load_disk_tick) and parsed entity (the load's ticks, snd_dma.c S_LoadingUpdate), which inch it
 * on, inside the model being read or by a share of what is left of the step.
 * It never goes back. While the plaque is up screen.c SCR_LoadingUpdate draws the loading screen again when the bar has
 * moved, at most every LOADBAR_REDRAW seconds. Each step that ends writes one console line (its name, its count done of
 * its total or its ticks, its time), the load's end one more (the time, the redraws and their cost, the longest time
 * the bar stood still); with dbg hud on the step's name shows under the bar. The state of one load only: begun and
 * ended with the loading style (no game state, nothing for New Game to reset). aw_loading_bar 0 (saved): the box
 * without the bar, no redraws and no lines, the loading screen of before. */
static cvar_t loading_bar={"aw_loading_bar","1",true};
/* declared here and by their callers (snd_dma.c through screen.c, chim/chim_room.c through screen.c, screen.c), not in
 * a header a CHIM stage keys */
void AW_LoadBarWork(const char *phase,int work);
void AW_LoadBarCount(long done,long total);
int AW_LoadBarDue(void);
void AW_LoadBarDrawn(double seconds);
void AW_UILoadingBox(int top,int *x,int *y,int *w,int *h);
#define LOADBAR_REDRAW 0.5      /* the most redraws: two a second while it moves */
/* the redraw check asks the clock (a timer call) only while the bar has something new to show or the load has ticked,
 * and on the load's ticks (thousands a second) once LOADBAR_CLOCK_TICKS ticks or LOADBAR_CLOCK_DISK seconds of file work
 * have passed since its last read; a check between ticks (a frame's) reads it. With a read on every tick, Akulakhan's
 * Chamber's first load took 6.10 and 6.16 s with the bar on and 5.65 and 5.60 s with it off (gate 17343's engine, off
 * and on alternated); with these reads (about 600 for its 18,700 ticks) 5.44 and 5.67 s with it on (gate 17344). */
#define LOADBAR_CLOCK_TICKS 32
#define LOADBAR_CLOCK_DISK .02
/* the ticks (4 KiB reads, entities) that move an uncounted step half of what is left of its part: 1024, so a step of a
 * few thousand ticks still moves the bar to its end (the Seyda Neen start: 4367 entity ticks in 2.5 s) */
#define LOADBAR_CREEP 1024
/* the parts follow each step's time on the longest load it was measured in (gate 17342's engine at 32 MB): a room's
 * scenery (5.4 of Akulakhan's Chamber's 6.1 s first load) 50 %; of the Seyda Neen start's 6.7 s the entities (2.4 s)
 * 18 %, the first settle frame (1.0 s) 8 %, the first frame after the local connect (0.7 s) 6 % and the sign-on (1.7 s)
 * 10.5 %; the steps of a few milliseconds a sliver each. An uncounted step's ticks move it by a share of what is left
 * (LOADBAR_CREEP), so a step's last pixel comes before its end: at 2 % (7 pixels) the first settle frame's 3926 ticks
 * gave their last pixel at tick 2327, and the bar stood still 0.58 s, 1.07 s on a busier host, until the next step. */
static const struct {const char *name;float end;} loadbar_steps[]={
    {"plaque",0},{"server: progs",.01f},{"server: world model",.015f},{"server: inline models",.02f},
    {"server: scenery",.52f},{"server: entities",.70f},{"server: settle frame 1",.78f},{"server: settle frame 2",.785f},
    {"server: baseline",.79f},{"after the server spawn",.795f},{"client: connect local",.80f},
    {"after connect local",.86f},{"client: server info",.865f},{"client: models",.87f},{"client: sounds",.88f},
    {"client: new map",.885f},{"client: signon",.99f}};
#define LOADBAR_STEPS ((int)(sizeof(loadbar_steps)/sizeof(loadbar_steps[0])))
static struct {
    int on,step,steps,drawn,drawn_px,drawn_w,drawn_step,moved_step,still_from,still_to;
    const char *seen;           /* the last step name passed: a new pointer is looked up in loadbar_steps */
    float fill,from,creep;      /* the bar (0..1), where the step began, the share of the model being read */
    long done,total,ticks,drawn_done,redraws;
    double began,step_began,drawn_at,moved_at,still,redraw_seconds;
    double step_disk;unsigned long step_finds;     /* the disk wait and the file lookups when the step began */
    /* the load's ticks; at the redraw check before, at its last clock read; the clock reads; the disk wait then */
    unsigned long work,asked_work,clock_work,clock_reads;double clock_disk;
} loadbar;
/* the disk wait (file lookups, opens, reads and seeks) and the file lookups since the start (aw_spike.h, the frames'
 * counters), so each step's line says how much of its time went to file calls and how many files it looked up: a step
 * without ticks is then named as disk or processor work; 0 in the host tests (no frame counters) */
#ifdef AMIGA
static double loadbar_disk(void){return aw_disk_total+aw_wait_time[AW_WAIT_DISK];}
static unsigned long loadbar_finds(void){return aw_file_finds;}
#else
static double loadbar_disk(void){return 0;}
static unsigned long loadbar_finds(void){return 0;}
#endif
static float loadbar_end(void){
    float end=loadbar_steps[loadbar.step].end;
    return end>loadbar.from?end:loadbar.from;
}
static void loadbar_to(float fill){if(fill>loadbar.fill)loadbar.fill=fill<1?fill:1;}
static long loadbar_percent(float fill){return (long)(fill*100+.5f);}
/* the fill of a bar W pixels wide: its frame takes one pixel at each end */
static int loadbar_px(int w){
    int px=(int)(loadbar.fill*(float)(w-2));
    return px<0?0:px>w-2?w-2:px;
}
/* the step that ends: its line, and the bar to its end */
static void loadbar_close(double now){
    float was=loadbar.fill;long ms=(long)((now-loadbar.step_began)*1000+.5);
    long disk=(long)((loadbar_disk()-loadbar.step_disk)*1000+.5),finds=(long)(loadbar_finds()-loadbar.step_finds);
    char count[48];
    loadbar_to(loadbar_end());loadbar.steps++;
    count[0]=0;
    if(loadbar.total>0)Q_snprintf(count,sizeof(count),"%ld of %ld, ",loadbar.done,loadbar.total);
    Con_Printf("Loading step: %s: %s%ld ticks, %ld ms (disk %ld ms, %ld lookups), bar %ld%% to %ld%%\n",
        loadbar_steps[loadbar.step].name,count,loadbar.ticks,ms,disk,finds,loadbar_percent(was),
        loadbar_percent(loadbar.fill));
}
static void loadbar_step_start(double now){
    loadbar.step_began=now;loadbar.step_disk=loadbar_disk();loadbar.step_finds=loadbar_finds();
}
static void loadbar_phase(const char *phase){
    int i;double now;
    loadbar.seen=phase;
    if(!phase)return;
    for(i=0;i<LOADBAR_STEPS && strcmp(phase,loadbar_steps[i].name);i++){}
    if(i==LOADBAR_STEPS || i==loadbar.step)return;     /* not a step of the bar (a frame's part, a command): the same step */
    now=Sys_FloatTime();loadbar_close(now);
    loadbar.step=i;loadbar.from=loadbar.fill;loadbar.creep=0;loadbar.done=loadbar.total=loadbar.ticks=0;
    loadbar_step_start(now);
}
/* snd_dma.c: PHASE is the step now running (aw_load_phase); WORK 1 for a tick of the load (a read slice, an entity),
 * 0 for a step reached (S_LoadingMark) */
void AW_LoadBarWork(const char *phase,int work){
    float end;
    if(!loadbar.on)return;
    if(phase!=loadbar.seen)loadbar_phase(phase);
    if(!work)return;
    loadbar.ticks++;loadbar.work++;end=loadbar_end();
    if(loadbar.total>0){
        if(loadbar.done>=loadbar.total)return;
        loadbar.creep+=(1-loadbar.creep)/8;     /* inside the model being read, never up to the next one's mark */
        loadbar_to(loadbar.from+(end-loadbar.from)*((float)loadbar.done+.9f*loadbar.creep)/(float)loadbar.total);
    }else loadbar_to(loadbar.from+(end-loadbar.from)*(float)loadbar.ticks/(float)(loadbar.ticks+LOADBAR_CREEP));
}
/* chim/chim_room.c: DONE of the room's TOTAL models loaded. A count that starts (a new total, or the room loaded again
 * from its first model) counts from where the bar is: the reads before it (the room's own file) have moved the bar
 * already, and counting from the step's start held it still until the count caught up (1.56 s on Akulakhan's Chamber's
 * first load, the first test clip). */
void AW_LoadBarCount(long done,long total){
    if(!loadbar.on || total<=0)return;
    if(done<0)done=0;
    if(done>total)done=total;
    if(total!=loadbar.total || done<loadbar.done)loadbar.from=loadbar.fill;
    loadbar.done=done;loadbar.total=total;loadbar.creep=0;
    loadbar_to(loadbar.from+(loadbar_end()-loadbar.from)*(float)done/(float)total);
}
/* the bar can be seen: a loading screen with a box is up (not black, not a short crossing's wait, not a movie) */
static int loadbar_visible(void){
    return loadbar.on && loading_active && !(loading_blank && !loading_region) && !AW_LoadingDelayed() &&
        !AW_MovieActive();
}
/* the load still ticks, but its ticks no longer move a pixel: an uncounted step's share of what is left shrinks with
 * every tick, and the last of a step's work can be a few slow file calls (the Seyda Neen start's first settle frame:
 * 3926 ticks, most of them early; its last pixel came half a second before the step ended, 1.19 s before the next move
 * on a busy run). One pixel on, at most half of what is left up to the step's end, or for a counted step up to the next
 * model's mark, so the bar never reaches a mark its work has not. 1 when it moved a pixel. */
static int loadbar_nudge(void){
    float limit=loadbar_end(),target;int w=loadbar.drawn_w-2;
    if(w<=0)return 0;
    if(loadbar.total>0)limit=loadbar.from+(limit-loadbar.from)*(float)(loadbar.done+1)/(float)loadbar.total;
    target=((float)loadbar_px(loadbar.drawn_w)+1.01f)/(float)w;
    if(target>loadbar.fill+(limit-loadbar.fill)/2)return 0;
    loadbar_to(target);
    return loadbar_px(loadbar.drawn_w)!=loadbar.drawn_px;
}
/* screen.c SCR_LoadingUpdate: draw the loading screen again now (the bar moved, or with dbg hud on its step or count
 * changed), at most every LOADBAR_REDRAW seconds; when the load has ticked on and the bar has not moved for
 * LOADBAR_REDRAW seconds, a pixel on (loadbar_nudge) */
int AW_LoadBarDue(void){
    int tick,wanted;double disk,now;
    if(!loadbar_visible())return 0;
    if(!loadbar.drawn)return 1;
    tick=loadbar.work!=loadbar.asked_work;loadbar.asked_work=loadbar.work;
    wanted=loadbar_px(loadbar.drawn_w)!=loadbar.drawn_px ||
        (AW_DebugOverlaysEnabled() && (loadbar.step!=loadbar.drawn_step || loadbar.done!=loadbar.drawn_done));
    if(!wanted && !tick)return 0;
    disk=loadbar_disk();
    if(tick && loadbar.work-loadbar.clock_work<LOADBAR_CLOCK_TICKS && disk-loadbar.clock_disk<LOADBAR_CLOCK_DISK)return 0;
    loadbar.clock_work=loadbar.work;loadbar.clock_disk=disk;loadbar.clock_reads++;
    now=Sys_FloatTime();
    if(now-loadbar.drawn_at<LOADBAR_REDRAW)return 0;
    if(!wanted && tick && now-loadbar.moved_at>=LOADBAR_REDRAW)wanted=loadbar_nudge();
    return wanted;
}
/* screen.c SCR_LoadingUpdate: a redraw the bar asked for, and what it cost (the box, the palette, the copy to the
 * screen) */
void AW_LoadBarDrawn(double seconds){loadbar.redraws++;loadbar.redraw_seconds+=seconds;}
static void loadbar_still(double now){
    if(now-loadbar.moved_at>loadbar.still){
        loadbar.still=now-loadbar.moved_at;loadbar.still_from=loadbar.moved_step;loadbar.still_to=loadbar.step;
    }
}
/* the box drew the bar PX pixels long of W: a move when PX changed */
static void loadbar_mark(int px,int w){
    double now=Sys_FloatTime();
    if(!loadbar.drawn || px!=loadbar.drawn_px || w!=loadbar.drawn_w){
        if(loadbar.drawn)loadbar_still(now);
        loadbar.moved_at=now;loadbar.moved_step=loadbar.step;
    }
    loadbar.drawn=1;loadbar.drawn_at=now;loadbar.drawn_px=px;loadbar.drawn_w=w;
    loadbar.drawn_step=loadbar.step;loadbar.drawn_done=loadbar.done;
}
static void loadbar_begin(void){
    memset(&loadbar,0,sizeof(loadbar));
    loadbar.on=loading_bar.value!=0;
    if(loadbar.on){loadbar.began=Sys_FloatTime();loadbar_step_start(loadbar.began);}
}
static void loadbar_finish(void){
    double now;
    if(!loadbar.on)return;
    now=Sys_FloatTime();loadbar_close(now);
    if(loadbar.drawn){
        loadbar_still(now);
        Con_Printf("Loading bar: %ld ms, %ld steps, %ld redraws (%ld ms), %lu ticks, %lu clock reads, longest without a "
            "move %ld ms (%s to %s)\n",
            (long)((now-loadbar.began)*1000+.5),(long)loadbar.steps,loadbar.redraws,(long)(loadbar.redraw_seconds*1000+.5),
            loadbar.work,loadbar.clock_reads,(long)(loadbar.still*1000+.5),loadbar_steps[loadbar.still_from].name,
            loadbar_steps[loadbar.still_to].name);
    }else Con_Printf("Loading bar: %ld ms, %ld steps, not shown (a black loading screen or a short crossing)\n",
            (long)((now-loadbar.began)*1000+.5),(long)loadbar.steps);
    loadbar.on=0;
}
/* The loading box: TOP the small one over a held or black view (6 pixels from the top, centred), else the one over the
 * loading art (its bottom at 190, where the box always was). With the bar (aw_loading_bar 1, from the load's start) the
 * bar is under the word and, with dbg hud on, the step under the bar; without it the box of before. */
void AW_UILoadingBox(int top,int *x,int *y,int *w,int *h){
    int hud=loadbar.on && AW_DebugOverlaysEnabled();
    if(!loadbar.on){
        if(top){*w=AW_UIWidth("Loading...")+20;*h=AW_UIHeight()+8;*x=((int)vid.width-*w)/2;*y=6;}
        else {*x=70;*y=160;*w=180;*h=30;}
        return;
    }
    *w=top?AW_UIWidth("Loading...")+20:180;
    if(*w<(hud?180:120))*w=hud?180:120;
    *h=AW_UIHeight()+20+(hud?14:0);
    *x=top?((int)vid.width-*w)/2:70;*y=top?6:190-*h;
}
static void loading_box(int top){
    int x,y,w,h,label=AW_UIHeight()+2,bar,px;char line[64];
    AW_UILoadingBox(top,&x,&y,&w,&h);
    AW_UIBox(x,y,w,h);
    if(!loadbar.on){
        if(top)AW_UITextBox(x+4,y+4,w-8,h-8,"Loading...",-1);
        else AW_UITextBox(74,164,172,22,"Loading...",-1);
        return;
    }
    AW_UITextBox(x+4,y+4,w-8,label,"Loading...",-1);
    /* the bar in the menus' colours (the scroll bar's gold; colours the loading art keeps, tools/prepare_ui.py): a
     * frame, a dark track and the gold fill with a bright top line */
    bar=w-16;px=loadbar_px(bar);
    AW_UIFill(x+8,y+label+5,bar,8,AW_UIColor(151,131,87));
    AW_UIFill(x+9,y+label+6,bar-2,6,AW_UIColor(22,20,18));
    if(px){AW_UIFill(x+9,y+label+6,px,6,AW_UIColor(210,184,121));AW_UIFill(x+9,y+label+6,px,1,AW_UIColor(223,199,144));}
    if(AW_DebugOverlaysEnabled()){
        if(loadbar.total>0)Q_snprintf(line,sizeof(line),"%s %ld/%ld",loadbar_steps[loadbar.step].name,loadbar.done,loadbar.total);
        else Q_snprintf(line,sizeof(line),"%s",loadbar_steps[loadbar.step].name);
        AW_UISmallBegin();AW_UITextBox(x+4,y+label+14,w-8,14,line,-1);AW_UISmallEnd();
    }
    loadbar_mark(px,bar);
}
void AW_BeginLoadingStyle(void) {
    int row;
    /* Reconnect also begins a plaque: do not consume the one-shot override twice. */
    if(loading_active)return;
    loading_blank=next_loading_style>=0?next_loading_style==AW_LOADING_BLANK:
        !Q_strcasecmp(loading_style.string,"blank");
    loading_frozen=next_loading_style==AW_LOADING_FROZEN;
    if(loading_frozen){
        /* Reuse the artwork pixel bank, outside the map hunk. Copy only on a
         * crossing; the new world may overwrite the framebuffer during signon. */
        if(vid.buffer && vid.width>0 && vid.height>0 && vid.rowbytes>=vid.width &&
           vid.width<=64000/vid.height){
            loading_width=vid.width;loading_height=vid.height;
            for(row=0;row<(int)vid.height;row++)memcpy(loading_background+776+row*(int)vid.width,
                vid.buffer+row*vid.rowbytes,vid.width);
        }else {loading_frozen=0;loading_blank=1;}
    }
    loading_region=next_loading_region;next_loading_region=0;
    loading_delay=next_loading_delay;next_loading_delay=0;
    loading_started=loading_delay>0?Sys_FloatTime():0;
    next_loading_style=-1;loading_active=1;loading_state=0;
    loadbar_begin();
}
void AW_EndLoadingStyle(void) {
    loadbar_finish();
    loading_active=loading_blank=loading_state=loading_frozen=0;
    loading_delay=loading_started=next_loading_delay=0;next_loading_style=-1;
    loading_region=next_loading_region=0;
}
void AW_UILoading(void) {
    int row,n;char path[40];
    if(AW_LoadingDelayed())return;
    if(loading_frozen && !AW_LoadingFrozen()){loading_frozen=0;loading_blank=1;}
    if(loading_frozen){
        for(row=0;row<(int)vid.height;row++)memcpy(vid.buffer+row*vid.rowbytes,
            loading_background+776+row*vid.width,vid.width);
        loading_box(1);
        return;
    }
    if(loading_blank){
        AW_UIFill(0,0,vid.width,vid.height,loading_region?AW_UIColor(0,0,0):0);
        if(loading_region){
            loading_box(1);
        }
        return;
    }
    if(!loading_state){
        sprintf(path,"gfx/loading%02ld.awb",(long)loading_next);
        n=read_asset(path,loading_background,sizeof(loading_background));
        if(!n && loading_next){loading_next=0;n=read_asset("gfx/loading00.awb",loading_background,sizeof(loading_background));}
        loading_state=n==sizeof(loading_background) && !memcmp(loading_background,"AWB2",4) &&
            u16(loading_background+4)==320 && u16(loading_background+6)==200?1:-1;
        loading_next=(loading_next+1)%32;
    }
    if(loading_state==1 && vid.width==320 && vid.height==200){
        for(row=0;row<200;row++)memcpy(vid.buffer+row*vid.rowbytes,loading_background+776+row*320,320);
    }else if(!AW_UIBackground())AW_UIFill(0,0,vid.width,vid.height,AW_UIColor(0,0,0));
    loading_box(0);
}
/* A CHIM room this start's Fast RAM cannot hold (aw_scene.c AW_SceneRoomRefuse, CHIM-ROOM-16MB-REFUSAL-48): the
 * loading art the level change shows (gfx/loading00.awb; the menu art or black without it) and one box in the
 * game's UI style with FIRST wrapped to the box and SECOND under it. Nothing is loading: the art is read into
 * the loading screen's own buffer, which the next level change reads again. */
void AW_UIRoomRefused(const char *first,const char *second) {
    static int art;char line[96];const char *p;int row,rows=0,w=260,h,x,y,i;
    if(!first){art=0;return;}   /* a new refusal: read the art again (a level change may have used the buffer) */
    if(!loading_active && !art){
        art=read_asset("gfx/loading00.awb",loading_background,sizeof(loading_background))==sizeof(loading_background) &&
            !memcmp(loading_background,"AWB2",4) && u16(loading_background+4)==320 && u16(loading_background+6)==200?1:-1;
        loading_state=0;
    }
    if(art==1 && vid.width==320 && vid.height==200)
        for(row=0;row<200;row++)memcpy(vid.buffer+row*vid.rowbytes,loading_background+776+row*320,320);
    else if(!AW_UIBackground())AW_UIFill(0,0,vid.width,vid.height,AW_UIColor(0,0,0));
    for(p=first;*p && rows<6;rows++)p=AW_UILine(p,w-20,line,sizeof(line));
    h=(rows+2)*AW_UIHeight()+16;x=((int)vid.width-w)/2;y=((int)vid.height-h)/2;
    AW_UIBox(x,y,w,h);
    for(p=first,i=0;*p && i<rows;i++){
        p=AW_UILine(p,w-20,line,sizeof(line));
        AW_UITextBox(x+10,y+8+i*AW_UIHeight(),w-20,AW_UIHeight(),line,-1);
    }
    AW_UITextBox(x+10,y+8+(rows+1)*AW_UIHeight(),w-20,AW_UIHeight(),second,-1);
}
/* the dialogue window's palette (aw_dialwin.c sets it at its init; it answers NULL while no conversation shows or the
 * Enchanting window fills the screen; NULL: none, in fixtures without it) */
byte *(*aw_dialogue_palette)(void);
byte *AW_UIMenuPalette(void){
    if(AW_LoadingScreen()){
        if(AW_LoadingFrozen())return NULL;
        if(loading_blank)return loading_region?host_basepal:loading_black_palette;
        if(loading_state==1)return loading_background+8;
        if(background_state==1)return background+8;
    }
    else loading_state=0;
    /* Indexed AGA colour shifts affect UI pixels too. The settled death
     * prompt uses the scene's unshifted palette over its frozen world. */
    if(death_prompt())return host_basepal;
    /* DIALOGUE-HOVER-COLOURS-MISSING-73: the dialogue window's own palette while it is open (aw_dialwin.c: the game
     * palette with the topic golds in the window inks, AW_UIInkPalette) */
    if(aw_dialogue_palette){byte *p=aw_dialogue_palette();if(p)return p;}
    return background_state==1 && AW_MenuFrontEnd()?background+8:NULL;
}
static void initialize(void) {
    if(initialized)return;
    initialized=1;
    black=AW_UIColor(0,0,0);muted=AW_UIColor(115,108,89);
    ink[0]=AW_UIColor(76,67,46);ink[1]=AW_UIColor(151,131,87);ink[2]=AW_UIColor(223,199,144);
    skin_ready=read_asset("gfx/ui.awu",skin,sizeof(skin))==sizeof(skin) &&
        !memcmp(skin,"AWU1",4) && u16(skin+4)==64 && u16(skin+6)==64;
    if(!select_font((int)ui_font.value))Con_Printf("Original UI font unavailable; readable fallback active.\n");
}
static void font_command(void) {
    int size;char *s=Cmd_Argv(1);
    initialize();
    if(Cmd_Argc()!=2){Con_Printf("UI font: %ld; dbg ui font 16/14/12/fallback\n",(long)(font_bytes?font_height:0));return;}
    if(!strcmp(s,"16"))size=16;else if(!strcmp(s,"14"))size=14;
    else if(!strcmp(s,"12"))size=12;else if(!Q_strcasecmp(s,"fallback"))size=0;
    else {Con_Printf("Usage: dbg ui font 16/14/12/fallback\n");return;}
    if(!select_font(size)){Con_Printf("UI font missing or invalid; previous font preserved.\n");return;}
    Cvar_SetValue(ui_font.name,size);scr_copyeverything=1;
}
static void ink_command(void) {
    float old=ui_readable.value;char *s=Cmd_Argv(1);int value;
    if(Cmd_Argc()!=2 || (strcmp(s,"original") && strcmp(s,"readable"))){Con_Printf("dbg ui ink original/readable\n");return;}
    value=!strcmp(s,"readable");initialize();Cvar_SetValue(ui_readable.name,value);
    if(!select_font((int)ui_font.value))Cvar_SetValue(ui_readable.name,old);
    scr_copyeverything=1;
}
/* UI-MAP-PLAYER-ARROW-51: the original game's map arrow (textures/compass.dds, converted by tools/prepare_ui.py
 * into gfx/ui.awu: 16x16 at 0,48, rows 64 bytes apart, index 255 clear), NULL when this image has none (its corner
 * pixel is not clear). aw_worldui.c turns and draws it. */
const byte *AW_UIMapArrow(void) {
    const byte *a;
    initialize();
    a=skin+8+48*64;
    return skin_ready && a[0]==255?a:NULL;
}
/* CURSOR-MW-58: the mouse cursor in every window. Morrowind's own pointer (textures/tx_cursor.dds, converted by
 * tools/prepare_ui.py into gfx/cursor.awc: "AWC1", width, height, the tip's x and y, then width*height palette
 * indices, 255 clear) is the default (aw_cursor_type 2, saved); 1 = AmiWind's drawn cursor, the callers' own. An image
 * without the file (no game data cursor) always gets AmiWind's. Read once, on the first window that draws a cursor. */
#define CURSOR_MAX 32
static cvar_t cursor_type={"aw_cursor_type","2",true};
static byte cursor_art[8+CURSOR_MAX*CURSOR_MAX];
static int cursor_state;   /* 0 not read yet, 1 ready, -1 none in this image */
static int cursor_valid(const byte *p,int n) {
    int i,w,h;
    if(n<9 || memcmp(p,"AWC1",4))return 0;
    w=p[4];h=p[5];
    if(w<1 || h<1 || w>CURSOR_MAX || h>CURSOR_MAX || p[6]>=w || p[7]>=h || n!=8+w*h)return 0;
    for(i=0;i<w*h;i++)if(p[8+i]!=255)return 1;
    return 0;
}
int AW_UICursorAvailable(void) {
    if(!cursor_state)cursor_state=cursor_valid(cursor_art,read_asset("gfx/cursor.awc",cursor_art,sizeof(cursor_art)))?1:-1;
    return cursor_state>0;
}
int AW_UICursorType(void){return cursor_type.value==1?1:2;}
void AW_UICursorTypeSet(int type){Cvar_SetValue(cursor_type.name,type==1?1:2);scr_copyeverything=1;}
int AW_UICursor(int x,int y) {
    int w,h,xx,yy,sx,sy;const byte *src;byte c;
    if(AW_UICursorType()!=2 || !AW_UICursorAvailable() || !vid.buffer)return 0;
    w=cursor_art[4];h=cursor_art[5];x-=cursor_art[6];y-=cursor_art[7];src=cursor_art+8;
    for(yy=0;yy<h;yy++){
        sy=y+yy;if(sy<0 || sy>=(int)vid.height)continue;
        for(xx=0;xx<w;xx++){
            sx=x+xx;c=src[yy*w+xx];
            if(c!=255 && sx>=0 && sx<(int)vid.width)vid.buffer[sy*vid.rowbytes+sx]=c;
        }
    }
    return 1;
}
int AW_UIFontSize(void){initialize();return font_bytes?font_height:0;}
int AW_UISetFontSize(int size){
    initialize();
    if(!select_font(size))return 0;
    Cvar_SetValue(ui_font.name,size);scr_copyeverything=1;return 1;
}
int AW_UIHeight(void){initialize();return line_height;}
int AW_UIDialogueMethod(void){int n=(int)dialogue_method.value;return n>=1 && n<=4?n:3;}
int AW_UIVoiceStyle(void){return voice_style.value==1?1:2;}
int AW_UIVoiceNames(void){return AW_UIVoiceStyle()==1 && voice_names.value!=0;}
int AW_UIVoiceAimOnly(void){return AW_UIVoiceStyle()==2 && subtitle_voice && subtitle[0] && subtitle_until>realtime;}
void AW_UIVoiceNamesToggle(void){
    if(AW_UIVoiceStyle()==2){Cvar_SetValue(voice_style.name,1);Cvar_SetValue(voice_names.name,1);}
    else if(voice_names.value)Cvar_SetValue(voice_names.name,0);
    else Cvar_SetValue(voice_style.name,2);
}
void AW_UIDialogueCycle(int step){Cvar_SetValue(dialogue_method.name,(AW_UIDialogueMethod()-1+step+4)%4+1);}
int AW_UISpeakerAtRight(void){return AW_UIDialogueMethod()==4 && subtitle_until>realtime && subtitle[0] && speaker[0] && (!subtitle_voice || AW_UIVoiceNames()) && !AW_IntroPromptActive();}
static void dialogue_command(void) {
    char *s=Cmd_Argv(1);
    if(Cmd_Argc()==2 && strlen(s)==1 && s[0]>='1' && s[0]<='4')
        Cvar_SetValue(dialogue_method.name,s[0]-'0');
    else Con_Printf("dbg ui dialogue 1 classic / 2 above / 3 target only / 4 speaker upper right\n");
}
static void layout_command(void) {
    char *s=Cmd_Argv(1);
    if(Cmd_Argc()==2 && (!strcmp(s,"1") || !strcmp(s,"2") || !strcmp(s,"3")))
        Cvar_SetValue(dialogue_layout.name,s[0]-'0');
    else Con_Printf("dbg ui layout 1 legacy / 2 full width centered / 3 padded content (default)\n");
}
static void text_box_command(void) {
    char *s=Cmd_Argv(1);
    if(Cmd_Argc()==2 && (!strcmp(s,"1") || !strcmp(s,"2")))AW_UITextBoxTypeSet(s[0]-'0');
    else if(Cmd_Argc()!=1)Con_Printf("dbg ui textbox 1 rising strip / 2 box only, no animation (default)\n");
    Con_Printf("Text box: type %ld\n",(long)AW_UITextBoxType());
}
/* chars 2 and 3 are the dialogue's link marks (AW_DIAL_LINK_OPEN/CLOSE): no width, never drawn */
static int advance(int c){return c==2 || c==3?0:(font_bytes?font[8+c*8+6]:8);}
int AW_UIWidth(const char *text) {
    int width=0,best=0;initialize();
    while(*text){if(*text=='\n'){if(width>best)best=width;width=0;text++;}else width+=advance((unsigned char)*text++);}
    return width>best?width:best;
}
void AW_UIText(int x,int y,const char *text,int color) {
    int start=x,c,xx,yy,w,h,ox,oy,k,shade;const byte *m,*pixels;byte *dst;
    initialize();
    if(AW_LayoutRecording)record_text(x,y,text);
    while(*text) {
        c=(unsigned char)*text++;
        if(c=='\n'){x=start;y+=line_height;continue;}
        if(c==2 || c==3)continue;
        if(font_bytes){m=font+8+c*8;w=m[2];h=m[3];ox=x+(signed char)m[4];oy=y+(signed char)m[5];pixels=font+2056+u16(m);}
        else {w=h=8;ox=x;oy=y;pixels=draw_chars+(c>>4)*1024+(c&15)*8;}
        for(yy=0;yy<h;yy++)if(oy+yy>=0 && oy+yy<(int)vid.height) {
            dst=vid.buffer+(oy+yy)*vid.rowbytes;
            for(xx=0;xx<w;xx++)if(ox+xx>=0 && ox+xx<(int)vid.width) {
                k=yy*w+xx;shade=font_bytes?((pixels[k>>2]>>(6-2*(k&3)))&3):(pixels[yy*128+xx]?3:0);
                if(shade)dst[ox+xx]=color<0?ink[shade-1]:(shade==3?color:(shade==2?ink[1]:ink[0]));
            }
        }
        x+=advance(c);
    }
}
/* Centre the visible glyph bounds, not the font's top bearing. Drawing and
 * mouse hit rectangles can now share exactly the same row geometry. */
void AW_UITextBox(int x,int y,int w,int h,const char *text,int color) {
    const unsigned char *p=(const unsigned char *)text;int top=32,bottom=-32,t,b;
    initialize();
    while(*p){
        if(font_bytes){t=(signed char)font[8+*p*8+5];b=t+font[8+*p*8+3];}
        else {t=0;b=8;}
        if(t<top)top=t;
        if(b>bottom)bottom=b;
        p++;
    }
    if(bottom<top)return;
    AW_UIText(x+(w-AW_UIWidth(text))/2,y+(h-bottom+top)/2-top,text,color);
}
int AW_UILogo(int x,int y) {
    int row;
    if(!logo_state)logo_state=read_asset("gfx/amiwind.awi",logo,sizeof(logo))==sizeof(logo) &&
        !memcmp(logo,"AWI1",4) && u16(logo+4)==200 && u16(logo+6)==40?1:-1;
    if(logo_state<0 || x<0 || y<0 || x+200>(int)vid.width || y+40>(int)vid.height)return 0;
    for(row=0;row<40;row++)memcpy(vid.buffer+(y+row)*vid.rowbytes+x,logo+8+row*200,200);
    return 1;
}
/* Reading uses its own pre-rasterized font without altering the menu setting. */
static int saved_font_bytes,saved_font_height,saved_line_height;
static int saved_book_ink[3];
static void small_font_begin(void) {
    initialize();
    if(!book_font_loaded){
        book_font_loaded=1;
        book_font_bytes=read_asset("gfx/book12.awf",book_font,sizeof(book_font));
        if(!AW_UIValidateFont(book_font,book_font_bytes)){
            book_font_bytes=read_asset("gfx/magic12.awf",book_font,sizeof(book_font));
            if(!AW_UIValidateFont(book_font,book_font_bytes))book_font_bytes=0;
        }
    }
    saved_font_bytes=font_bytes;saved_font_height=font_height;saved_line_height=line_height;
    memcpy(saved_book_ink,ink,sizeof(saved_book_ink));
    if(book_font_bytes){font=book_font;font_bytes=book_font_bytes;font_height=12;line_height=14;}
}
static void load_paper_font(void) {
    FILE *f=NULL;byte *candidate;int n,ok;
    if(paper_font_loaded)return;
    paper_font_loaded=1;
    n=COM_FOpenFile("gfx/paper12.awf",&f);
    if(!f)return; /* Normal TTF/original builds intentionally omit this asset. */
    if(n<2056 || n>(int)sizeof(book_font)){
        fclose(f);Con_Printf("Paper font invalid; original reading font retained.\n");return;
    }
    candidate=(byte *)AW_TryMalloc(n);
    if(!candidate){
        fclose(f);Con_Printf("Paper font allocation failed; original reading font retained.\n");return;
    }
    ok=fread(candidate,1,n,f)==(size_t)n;
    fclose(f);
    if(!ok || !AW_UIValidateFont(candidate,n) || candidate[4]!=12){
        free(candidate);Con_Printf("Paper font invalid; original reading font retained.\n");return;
    }
    paper_font=candidate;paper_font_bytes=n;
}
void AW_UIBookBegin(void) {
    small_font_begin();
    /* Antialiased book glyphs need gray edges on white, not menu gold. */
    ink[0]=AW_UIColor(170,170,170);ink[1]=AW_UIColor(85,85,85);ink[2]=AW_UIColor(0,0,0);
    load_paper_font();
    if(paper_font_bytes){font=paper_font;font_bytes=paper_font_bytes;font_height=12;line_height=14;}
}
void AW_UIBookEnd(void) {
    font=font_storage;font_bytes=saved_font_bytes;font_height=saved_font_height;line_height=saved_line_height;
    memcpy(ink,saved_book_ink,sizeof(saved_book_ink));
}
void AW_UISmallBegin(void) {
    /* Small character/menu text must not inherit paper-only coverage. */
    small_font_begin();
}
void AW_UISmallEnd(void) {AW_UIBookEnd();}
/* Returns the unconsumed text. Always consumes at least a byte for a narrow
 * box, and never splits a buffer or writes outside it. Long words are split. */
const char *AW_UILine(const char *text,int width,char *out,int capacity) {
    const char *p=text,*space=NULL;int used=0,pixels=0,word_used=0,a;
    if(capacity<2)return text;
    while(*p && *p!='\n' && used<capacity-1) {
        a=advance((unsigned char)*p);
        if(pixels+a>width && used)break;
        if(*p==' '){space=p;word_used=used;}
        out[used++]=*p++;pixels+=a;
    }
    if(*p && *p!='\n' && space && word_used>0){used=word_used;p=space+1;}
    out[used]=0;
    if(*p=='\n')p++;else while(*p==' ')p++;
    return p;
}
static void tile(int x,int y,int w,int h,int sx,int sy,int tw,int th) {
    int xx,yy;byte *dst;
    for(yy=0;yy<h;yy++)if(y+yy>=0 && y+yy<(int)vid.height) {
        dst=vid.buffer+(y+yy)*vid.rowbytes;
        for(xx=0;xx<w;xx++)if(x+xx>=0 && x+xx<(int)vid.width)
            dst[x+xx]=skin[8+(sy+yy%th)*64+sx+xx%tw];
    }
}
void AW_UIFrame(int x,int y,int w,int h) {
    initialize();if(w<8 || h<8)return;
    if(!skin_ready){AW_UIFill(x,y,w,1,ink[1]);AW_UIFill(x,y+h-1,w,1,ink[1]);AW_UIFill(x,y,1,h,ink[1]);AW_UIFill(x+w-1,y,1,h,ink[1]);return;}
    tile(x,y,4,4,0,0,4,4);tile(x+w-4,y,4,4,20,0,4,4);
    tile(x,y+h-4,4,4,0,20,4,4);tile(x+w-4,y+h-4,4,4,20,20,4,4);
    tile(x+4,y,w-8,4,4,0,16,4);tile(x+4,y+h-4,w-8,4,4,20,16,4);
    tile(x,y+4,4,h-8,0,4,4,16);tile(x+w-4,y+4,4,h-8,20,4,4,16);
}
void AW_UIBox(int x,int y,int w,int h) {
    initialize();if(w<8 || h<8)return;
    if(!recording_button)AW_LayoutRecord(AW_LAYOUT_BOX,x,y,w,h,NULL);
    AW_UIFill(x,y,w,h,black);AW_UIFrame(x,y,w,h);
}
/* THE HOUSE STYLE of every small button and box (UI-THIN-BUTTON-62, decided by the maintainer 7 November 2026): a black
 * face inside a 1 pixel line (AW_UI_THIN_LINE) in the frame's muted gold; lit (hovered or selected) the line is the bright
 * gold. The skin frame (AW_UIBox, 4 pixel edges) leaves a 14 pixel button only 6 pixels for its text; this leaves h - 2.
 * AW_UIThinInner gives the text box inside the line, AW_UIButton draws the box with its text centred in all of it. */
void AW_UIThinInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih) {
    if(ix)*ix=x+AW_UI_THIN_LINE;
    if(iy)*iy=y+AW_UI_THIN_LINE;
    if(iw)*iw=w-2*AW_UI_THIN_LINE;
    if(ih)*ih=h-2*AW_UI_THIN_LINE;
}
void AW_UIThinBox(int x,int y,int w,int h,int lit) {
    int line;
    initialize();if(w<2*AW_UI_THIN_LINE+1 || h<2*AW_UI_THIN_LINE+1)return;
    if(!recording_button)AW_LayoutRecord(AW_LAYOUT_THIN_BOX,x,y,w,h,NULL);
    line=lit?AW_UIColor(223,199,144):AW_UIColor(120,109,87);
    AW_UIFill(x,y,w,h,black);
    AW_UIFill(x,y,w,AW_UI_THIN_LINE,line);AW_UIFill(x,y+h-AW_UI_THIN_LINE,w,AW_UI_THIN_LINE,line);
    AW_UIFill(x,y,AW_UI_THIN_LINE,h,line);AW_UIFill(x+w-AW_UI_THIN_LINE,y,AW_UI_THIN_LINE,h,line);
}
/* UI-OK-BUTTON-THIN-FRAME-67 (the maintainer, 17 November 2026: the regular thick frame is better, the thin outline
 * kept as a setting): aw_ui_button_frame 1 (the default) draws every button in the regular skin frame (AW_UIBox), 0 the
 * thin outline of UI-THIN-BUTTON-62. Saved. */
static cvar_t button_frame={"aw_ui_button_frame","1",true};
int AW_UIButtonThick(void){return button_frame.value!=0;}
/* the edge a button's frame shows: the skin's, or its one-pixel stand-in when the image has no skin */
static int thick_edge(void){return skin_ready?AW_UI_FRAME_EDGE:1;}
/* The text area inside a button's frame, whichever frame is set (the label is centred in it) */
void AW_UIButtonInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih) {
    int e;
    initialize();
    if(!AW_UIButtonThick()){AW_UIThinInner(x,y,w,h,ix,iy,iw,ih);return;}
    e=thick_edge();
    if(ix)*ix=x+e;
    if(iy)*iy=y+e;
    if(iw)*iw=w-2*e;
    if(ih)*ih=h-2*e;
}
static void button(int x,int y,int w,int h,const char *text,int lit,int fill,int colour) {
    int ix,iy,iw,ih;
    initialize();
    AW_LayoutRecord(AW_LAYOUT_BUTTON,x,y,w,h,text);
    recording_button=1;
    if(AW_UIButtonThick())AW_UIBox(x,y,w,h);else AW_UIThinBox(x,y,w,h,lit);
    recording_button=0;
    AW_UIButtonInner(x,y,w,h,&ix,&iy,&iw,&ih);
    /* lit or focused: the thick frame has no lit line, so it shows the menus' dark gold bar under the label */
    if(fill || (lit && AW_UIButtonThick()))AW_UIFill(ix,iy,iw,ih,AW_UIColor(54,47,32));
    AW_UITextBox(ix,iy,iw,ih,text,colour);
}
void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour) {button(x,y,w,h,text,lit,0,colour);}
/* RACE-MENU-OK-HIGHLIGHT-65: a button that has the keyboard focus shows it as the menus' rows do (the dark gold bar
 * under the text, aw_character.c AW_UI_FOCUS_FILL) besides its lit line; the lit line alone was hardly seen. */
void AW_UIButtonFocus(int x,int y,int w,int h,const char *text,int focused,int colour) {button(x,y,w,h,text,focused,focused,colour);}
/* UI-TEXT-FIT-ALL-BOXES-73 (the maintainer, 11 December 2026: if all else fails, the text in the console font so it
 * fits; never cut, never over the edge): the house button with its label in the console glyphs, for a row that
 * aw_layout.c AW_LayoutBoxFit laid out from the labels' console widths (its SMALL). Centred; a label wider than the
 * button even so goes on in the next rows, broken at its spaces (a word longer than a row splits). */
void AW_UIButtonSmall(int x,int y,int w,int h,const char *text,int lit,int colour) {
    int ix,iy,iw,ih,per,rows=0,len,cut,i,top;const char *p;int from[8],count[8];char row[64];
    initialize();
    AW_LayoutRecord(AW_LAYOUT_BUTTON,x,y,w,h,text);
    recording_button=1;
    if(AW_UIButtonThick())AW_UIBox(x,y,w,h);else AW_UIThinBox(x,y,w,h,lit);
    recording_button=0;
    AW_UIButtonInner(x,y,w,h,&ix,&iy,&iw,&ih);
    if(lit && AW_UIButtonThick())AW_UIFill(ix,iy,iw,ih,AW_UIColor(54,47,32));
    if(!text || !*text)return;
    per=(iw-2)/aw_layout_metrics.console_char;   /* a clear pixel either side */
    if(per<1)per=1;
    if(per>(int)sizeof(row)-1)per=(int)sizeof(row)-1;
    for(p=text;*p && rows<8;rows++){
        len=(int)strlen(p);
        if(len>per){
            for(cut=per;cut>0 && p[cut]!=' ';cut--){}
            len=cut>0?cut:per;
        }
        from[rows]=(int)(p-text);count[rows]=len;
        p+=len;while(*p==' ')p++;
    }
    top=iy+(ih-(rows*6-1))/2;   /* a glyph's 5 rows and a clear one between the rows */
    for(i=0;i<rows;i++){
        memcpy(row,text+from[i],(size_t)count[i]);row[count[i]]=0;
        AW_SmallStringColor(ix+(iw-(count[i]*aw_layout_metrics.console_char-1))/2,top+6*i,
                            count[i]*aw_layout_metrics.console_char,row,colour);
    }
}
void AW_UIOuterFrame(void) {
    if(ui_frame.value && key_dest==key_game && cls.state==ca_connected)
        AW_UIFrame(0,0,vid.width,vid.height);
}
int AW_UIFrameEnabled(void){return ui_frame.value!=0;}
void AW_UIFrameToggle(void){Cvar_SetValue(ui_frame.name,!ui_frame.value);scr_copyeverything=1;}
/* SKILL-RAISE-NOT-SEEN-62: a held notice (the skill-raise line, AW_UIHeldNotice) is not replaced by the next line for
 * its first seconds: in a fight the hit voice and armour lines came in the same frame and the raise was never seen.
 * The one line that comes meanwhile waits here and shows when the hold ends (a newer one replaces it). */
static double subtitle_hold_until;
static char pending_text[sizeof(subtitle)],pending_speaker[sizeof(speaker)];
static double pending_duration;
static int pending_voice,pending_pickup,pending,subtitle_held;
static void subtitle_set(const char *name,const char *text,double duration);
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: every notice line asked for (no speaker: a script's MessageBox without buttons,
 * a pick-up, a key used, a skill raised), counted, and the newest one's text kept apart from the box, so a line that
 * waits for a held notice, or a spoken line after it, does not hide it; dbg interact reads both after a use
 * (aw_interact.c look). A count and 256 bytes; nothing else reads them. */
static unsigned long notice_count;
static char notice_latest[256];
static void notice_note(const char *name,const char *text) {
    if((name && *name) || !text || !*text)return;
    notice_count++;
    strncpy(notice_latest,text,sizeof(notice_latest)-1);notice_latest[sizeof(notice_latest)-1]=0;
}
const char *AW_UINoticeLatest(unsigned long *count);
const char *AW_UINoticeLatest(unsigned long *count) {if(count)*count=notice_count;return notice_latest;}
void AW_UISubtitle(const char *name,const char *text,double duration) {
    notice_note(name,text);
    if(realtime<subtitle_hold_until){
        strncpy(pending_speaker,name,sizeof(pending_speaker)-1);pending_speaker[sizeof(pending_speaker)-1]=0;
        strncpy(pending_text,text,sizeof(pending_text)-1);pending_text[sizeof(pending_text)-1]=0;
        pending_duration=duration;pending_voice=pending_pickup=0;pending=1;return;
    }
    pending=0;subtitle_set(name,text,duration);
}
void AW_UIHeldNotice(const char *text,double duration,double hold) {
    notice_note("",text);
    subtitle_hold_until=0;pending=0;
    subtitle_set("",text,duration);subtitle_held=1;
    subtitle_hold_until=realtime+(hold<duration?hold:duration);
}
/* the line that waited for a held notice, once the hold is over (AW_UIDraw) */
static void pending_show(void) {
    if(!pending || realtime<subtitle_hold_until)return;
    pending=0;subtitle_set(pending_speaker,pending_text,pending_duration);
    subtitle_voice=pending_voice;subtitle_pickup=pending_pickup;
}
static void subtitle_set(const char *name,const char *text,double duration) {
    subtitle_voice=subtitle_pickup=subtitle_held=0;subtitle_revision++;
    strncpy(speaker,name,sizeof(speaker)-1);speaker[sizeof(speaker)-1]=0;
    strncpy(subtitle,text,sizeof(subtitle)-1);subtitle[sizeof(subtitle)-1]=0;
    if(duration<0)duration=0;
    if(duration>120)duration=120;
    subtitle_started=realtime;subtitle_until=realtime+duration;
}
/* Photo mode asks whether its own notice (no speaker) is the current message. */
int AW_UISubtitleIs(const char *text){return !speaker[0] && !strcmp(subtitle,text);}
void AW_UIPickupNotice(const char *text,double duration) {
    AW_UISubtitle("",text,duration);
    if(pending)pending_pickup=1;else subtitle_pickup=1;
}
/* PICKUP-NAME-ONLY-BOX-67 (the maintainer, 17 November 2026): a pick-up says what happened, "Picked up NAME." or
 * "Picked up COUNT NAME." (the plants' harvest line already reads so, aw_harvest_runtime.c); the original shows no
 * message on a pick-up, only the sound (OpenMW ActionTake): aw_pickup_message 0, saved. 1 (the default) says it. */
static cvar_t pickup_message={"aw_pickup_message","1",true};
void AW_UIPickupTaken(const char *name,int count,double duration) {
    char line[160];
    if(!name || !*name || !pickup_message.value)return;
    if(count>1)Q_snprintf(line,sizeof(line),"Picked up %ld %s.",(long)count,name);
    else Q_snprintf(line,sizeof(line),"Picked up %s.",name);
    AW_UIPickupNotice(line,duration);
}
void AW_UIVoiceSubtitle(const char *name,const char *text,double duration) {
    AW_UISubtitle(name,text,duration);
    if(pending)pending_voice=1;else subtitle_voice=1;
}
void AW_UICenterMessage(const char *text) {
    char name[80];const char *p=strchr(text,'\n');int n;double duration=AW_SpeechRemaining();int voiced=duration>0;
    if(duration<=0)duration=8;
    if(p && (n=(int)(p-text))<80){memcpy(name,text,n);name[n]=0;AW_UISubtitle(name,p+1,duration);}
    else AW_UISubtitle("",text,duration);
    if(pending)pending_voice=voiced;else subtitle_voice=voiced;
}
/* color: 0 red (health), 1 blue (magicka), 2 green (fatigue), 3 yellow (the
 * enemy's health: the atlas's fourth bar, tools/prepare_ui.py). */
static int bar_fallback(int color) {
    return color==3?AW_UIColor(255,186,0):AW_UIColor(color==0?170:35,color==2?160:35,color==1?170:35);
}
void AW_UIBar(int x,int y,int w,int h,int color,float fraction) {
    int fill,row;
    initialize();if(!(fraction>0))fraction=0;if(fraction>1)fraction=1;fill=(int)((w-4)*fraction);
    AW_UIFill(x,y,w,h,ink[1]);AW_UIFill(x+1,y+1,w-2,h-2,black);
    if(fill>0){if(skin_ready){for(row=0;row<h-4;row++)tile(x+2,y+2+row,fill,1,color*16,32+(row*12/(h-4))+3,16,1);}
        else AW_UIFill(x+2,y+2,fill,h-4,bar_fallback(color));}
}
/* The enemy's health bar (OpenMW 0.51 openmw_hud.layout "EnemyHealth": the
 * yellow energy bar the size of the health bar, just above it). The fade
 * over its last fNPCHealthBarFade seconds becomes a stipple on the 8-bit
 * screen: every other row, then gone. */
/* INSPECT-OVER-VIEWPORT-42: set by aw_hud.c; the pixels the bars, the boxes, the enemy bar and
 * the guard word move up while the inspect lines are drawn underneath them (0 otherwise). */
int (*aw_ui_hud_lift)(void);
static int hud_lift(void) {return aw_ui_hud_lift?aw_ui_hud_lift():0;}
void AW_UIEnemyBar(float fraction,float alpha) {
    int x=8,y=vid.height-26-9-hud_lift(),w=75,h=7,row,fill;
    initialize();if(alpha<=.25f || !ui_hud.value)return;
    if(alpha>.75f){AW_UIBar(x,y,w,h,3,fraction);return;}
    if(!(fraction>0))fraction=0;
    if(fraction>1)fraction=1;
    fill=(int)((w-4)*fraction);
    for(row=0;row<h;row+=2){
        AW_UIFill(x,y+row,w,1,ink[1]);
        if(row>=2 && row<h-2)AW_UIFill(x+1,y+row,w-2,1,black);
        if(row>=2 && row<h-2 && fill>0)AW_UIFill(x+2,y+row,fill,1,bar_fallback(3));
    }
}
/* The interim authored marks (v0.0.40-dev1, HUD-STATS-29): a fist or a generic
 * weapon mark and an empty-magic dash. Kept selectable: aw_hud_icons 0. */
void AW_UIHudPlaceholders(int y,int boxes) {
    static const byte fist[8]={0x38,0x7c,0x7c,0x3e,0x3e,0x1c,0x18,0x18};
    static const byte weapon[8]={0x03,0x06,0x0c,0x58,0x30,0x78,0x84,0x00};
    aw_inventory_item_t item;
    const byte *shape=fist;int xx,yy,color;
    if((int)vid.width<140 || y<0 || y+24>(int)vid.height)return;
    color=AW_UIColor(210,184,121);
    if(boxes&AW_HUD_WEAPON){
        if(AW_InventoryEquippedItem(AW_SLOT_RIGHT,&item) && item.category==AW_INV_WEAPON)
            shape=weapon;
        AW_UIBox(88,y,24,24);AW_UIFill(91,y+3,18,18,black);
        for(yy=0;yy<8;yy++)for(xx=0;xx<8;xx++)
            if(shape[yy]&(128>>xx))AW_UIFill(92+xx*2,y+4+yy*2,2,2,color);
    }
    if(boxes&AW_HUD_MAGIC){
        AW_UIBox(116,y,24,24);AW_UIFill(119,y+3,18,18,black);
        AW_UIFill(124,y+11,8,2,color);
    }
}
/* The original weapon/magic boxes live with the icon table (aw_icons.c, which
 * sets this hook); it returns 0 when they are switched off (aw_hud_icons 0). */
int (*aw_hud_item_boxes)(int y,int channels);
static void hud_equipment_boxes(int y,int boxes) {
    if(aw_hud_item_boxes && aw_hud_item_boxes(y,boxes))return;
    AW_UIHudPlaceholders(y,boxes);
}
int (*aw_combat_enemy_bar)(float *fraction,float *alpha);   /* aw_combat.c */
int (*aw_breath_bar)(float *fraction,int *flashing);        /* aw_breath.c (UNDERWATER-BREATH-62) */
int (*aw_combat_guard_marker)(void);   /* aw_combat.c: the player guards (hold to block) */
/* HUD-ACTIVE-EFFECTS-ROW-64 (aw_fxrow.c): the active effects' icons right of the boxes, under the view */
void (*aw_hud_effects_draw)(void);
/* NAV-HOT-MARKER-COMPASS-66 (aw_worldui.c, aw_compass): the compass strip at the top of the view */
void (*aw_hud_compass_draw)(void);
/* DBG-VANISH-72 (aw_vanish.c): the VANISH mark while dbg vanish is on, at the bottom right of the strip under the view
 * (the view ends at VIEW_BOTTOM), left of the guard mark (GUARD_W wide, 0 when it is not shown), LIFT up as the bars */
void (*aw_hud_vanish_draw)(int view_bottom,int lift,int guard_w);
void AW_UIHud(void) {
    float current[3]={100,100,100},maximum[3]={100,100,100};
    int i,boxes,y=vid.height-26-hud_lift();
    initialize();if(cls.state!=ca_connected)return;
    if(r_refdef.vrect.y+r_refdef.vrect.height<(int)vid.height)
        AW_UIFill(0,r_refdef.vrect.y+r_refdef.vrect.height,vid.width,vid.height,black);
    if(!ui_hud.value)return;
    /* Each stat owns its current/max values. In particular, 55/55 is full.
     * Read live single-player health without healing or rewriting save state. */
    if(aw_character.valid)for(i=0;i<3;i++){
        current[i]=aw_character.current[i];maximum[i]=aw_character.maximum[i];
    }
    if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict)
        current[0]=svs.clients[0].edict->v.health;
    boxes=AW_DebugTestInputActive()?AW_HUD_ALL:AW_StoryHudChannels();
    if(boxes&AW_HUD_STATS)
        for(i=0;i<3;i++)AW_UIBar(8,y+i*8,75,7,i,maximum[i]>0?current[i]/maximum[i]:0);
    hud_equipment_boxes(y,boxes);
    if(aw_hud_effects_draw && (boxes&AW_HUD_STATS))aw_hud_effects_draw();
    if(aw_hud_compass_draw && (boxes&AW_HUD_STATS))aw_hud_compass_draw();
    {float fraction,alpha;if(aw_combat_enemy_bar && aw_combat_enemy_bar(&fraction,&alpha))AW_UIEnemyBar(fraction,alpha);}
    /* UNDERWATER-BREATH-62: the breath bar while the head is under water without Water Breathing (OpenMW 0.51
     * openmw_hud.layout "DrowningFrame": a red bar at the top of the view, in the middle; it flashes once the breath is
     * gone, mwgui/hud.cpp) */
    {float fraction;int flashing,w=100;
     if(aw_breath_bar && aw_breath_bar(&fraction,&flashing) && !flashing && (int)vid.width>w+16)
        AW_UIBar(((int)vid.width-w)/2,r_refdef.vrect.y+8,w,7,0,fraction);}
    /* The guard marker (COMBAT-BLOCKING-36; dropped in v0.0.41-dev1, restored): first person shows no shield yet,
     * so the word "Guard" at the lower right, on the bottom line of the strip under the viewport (object names use
     * its top line), or inside the viewport's lower right corner when there is no strip. */
    if(aw_combat_guard_marker && aw_combat_guard_marker()){
        int bottom=r_refdef.vrect.y+r_refdef.vrect.height,gy;
        gy=(int)vid.height-bottom>=24?(int)vid.height-hud_lift()-AW_UIHeight()-2:bottom-AW_UIHeight()-4;
        AW_UIText(vid.width-6-AW_UIWidth("Guard"),gy,"Guard",-1);
    }
    /* DBG-VANISH-72: hidden with the HUD (aw_ui_hud 0: photo mode, dbg killhud, Ctrl+Alt+H) by the return above */
    if(aw_hud_vanish_draw)aw_hud_vanish_draw(r_refdef.vrect.y+r_refdef.vrect.height,hud_lift(),
                                             aw_combat_guard_marker && aw_combat_guard_marker()?AW_UIWidth("Guard"):0);
    scr_copyeverything=1;
}
/* Names are bounded text over the world, with no panel/background fill. */
static void name_label(const char *name,int x,int y,int right) {
    char label[80];int n,w;
    strncpy(label,name,sizeof(label)-1);label[sizeof(label)-1]=0;
    for(n=strlen(label);n && AW_UIWidth(label)>(int)vid.width-24;n--)label[n-1]=0;
    w=AW_UIWidth(label);
    AW_UITextBox(right?x-w:x,y,w,line_height,label,-1);
}
void AW_UITargetName(const char *name) {
    if(!name || !*name)return;
    initialize();name_label(name,vid.width-10,6,1);scr_copyeverything=1;
}
void AW_UIObjectName(const char *name,int style) {
    int y=r_refdef.vrect.y+r_refdef.vrect.height;
    if(!name || !*name)return;
    if(style==2){AW_UITargetName(name);return;}
    if(vid.height-y<24)return;
    AW_UISmallBegin();
    name_label(name,style==3?8:vid.width-6,y+3,style!=3);
    AW_UISmallEnd();scr_copyeverything=1;
}
/* The focus box (FOCUS-BOX-58): the original's framed box under the crosshair, the name on the first line and an
 * item's weight and value below it; the name in red when taking the item would be theft (owned 1). */
/* INFO-BOX-TEXT-CUT-62: the box is sized from the measured width of its text in the font it is drawn with (the small
 * font), plus the padding, and a line wider than the screen wraps (AW_UILine) instead of being cut. The caller has the
 * small font selected. Rows: the name's wrapped rows first (the first one red when owned), then the two detail lines. */
static int focus_layout(const char *name,const char *line2,const char *line3,int max_width,char rows[][AW_FOCUS_ROW_CHARS],
                        int *name_rows,int *box_w) {
    const char *rest,*lines[2];int n=0,i,w=0,lw,pad=5,k;
    rest=name;
    while(*rest && n<AW_FOCUS_ROWS-2){rest=AW_UILine(rest,max_width-2*pad,rows[n],AW_FOCUS_ROW_CHARS);n++;}
    if(name_rows)*name_rows=n;
    k=0;if(line2 && *line2)lines[k++]=line2;if(line3 && *line3)lines[k++]=line3;
    for(i=0;i<k && n<AW_FOCUS_ROWS;i++){
        rest=lines[i];AW_UILine(rest,max_width-2*pad,rows[n],AW_FOCUS_ROW_CHARS);n++;
    }
    for(i=0;i<n;i++){lw=AW_UIWidth(rows[i]);if(lw>w)w=lw;}
    if(box_w)*box_w=w+2*pad;
    return n;
}
int AW_UIFocusLayout(const char *name,const char *line2,const char *line3,int max_width,char rows[][AW_FOCUS_ROW_CHARS],int *box_w) {
    int n;
    if(!name || !*name)return 0;
    initialize();AW_UISmallBegin();
    n=focus_layout(name,line2,line3,max_width,rows,NULL,box_w);
    AW_UISmallEnd();
    return n;
}
void AW_UIFocusBox(const char *name,const char *line2,const char *line3,int owned) {
    static int red=-1;char rows[AW_FOCUS_ROWS][AW_FOCUS_ROW_CHARS];int n,nr,i,w,h,x,y,bottom,pad=5;
    if(!name || !*name)return;
    initialize();
    if(red<0)red=AW_UIColor(220,40,40);
    AW_UISmallBegin();
    n=focus_layout(name,line2,line3,(int)vid.width-8,rows,&nr,&w);
    h=n*line_height+2*pad;
    bottom=r_refdef.vrect.y+r_refdef.vrect.height;
    x=((int)vid.width-w)/2;y=r_refdef.vrect.y+r_refdef.vrect.height/2+10;
    if(y+h>bottom)y=bottom-h;
    if(y<0)y=0;
    AW_UIBox(x,y,w,h);
    for(i=0;i<n;i++)AW_UITextBox(x,y+pad+i*line_height,w,line_height,rows[i],i<nr && owned?red:-1);
    AW_UISmallEnd();scr_copyeverything=1;
}
/* Cache painted extents for each font selection, including sparse bitmap masks.
 * A bounding rectangle may contain transparent rows after host quantization. */
static byte *bounds_font;
static int bounds_bytes=-1,bounds_height;
static unsigned bounds_revision;
static signed char glyph_bounds[256][4];
static void prepare_bounds(void) {
    int c,x,y,k,w,h,left,top,right,bottom;const byte *m,*pixels;
    if(bounds_font==font && bounds_bytes==font_bytes && bounds_height==font_height && bounds_revision==font_revision)return;
    bounds_font=font;bounds_bytes=font_bytes;bounds_height=font_height;bounds_revision=font_revision;
    for(c=0;c<256;c++){
        left=top=32;right=bottom=0;
        if(font_bytes){
            m=font+8+c*8;w=m[2];h=m[3];pixels=font+2056+u16(m);
            for(y=0;y<h;y++)for(x=0;x<w;x++){
                k=y*w+x;if(!((pixels[k>>2]>>(6-2*(k&3)))&3))continue;
                if(x<left)left=x;
                if(y<top)top=y;
                if(x+1>right)right=x+1;
                if(y+1>bottom)bottom=y+1;
            }
            if(right){left+=(signed char)m[4];right+=(signed char)m[4];
                top+=(signed char)m[5];bottom+=(signed char)m[5];}
        }else if(c!=' '){left=top=0;right=bottom=8;}
        if(!right && !bottom)left=top=0;
        glyph_bounds[c][0]=left;glyph_bounds[c][1]=top;
        glyph_bounds[c][2]=right;glyph_bounds[c][3]=bottom;
    }
}
/* Visible bounds share a baseline; blank glyphs must not skew centering. */
static void text_bounds(const char *text,int *left,int *top,int *right,int *bottom) {
    const unsigned char *p=(const unsigned char *)text;int x=0,l,t,w,h;
    *left=*top=32767;*right=*bottom=-32767;
    prepare_bounds();
    while(*p){
        l=x+glyph_bounds[*p][0];t=glyph_bounds[*p][1];
        w=glyph_bounds[*p][2]-glyph_bounds[*p][0];h=glyph_bounds[*p][3]-t;
        if(w && h){
            if(l<*left)*left=l;
            if(t<*top)*top=t;
            if(l+w>*right)*right=l+w;
            if(t+h>*bottom)*bottom=t+h;
        }
        x+=advance(*p++);
    }
    if(*right<*left){*left=*right=*top=*bottom=0;}
}
/* One line centred in a box by its painted pixels (not the glyph boxes), so the
 * space above and below the letters is equal (UI-INVENTORY-HEADING-CENTRE-42). */
void AW_UITextCentred(int x,int y,int w,int h,const char *text,int color) {
    int l,t,r,b;
    initialize();if(!text || !*text)return;
    text_bounds(text,&l,&t,&r,&b);if(r<=l || b<=t)return;
    AW_UIText(x+(w-(r-l))/2-l,y+(h-(b-t))/2-t,text,color);
}
/* Shared fixed-panel centering for instructional text and ordinary dialogue. */
void AW_UICenteredLines(int x,int y,int w,int h,const char *text) {AW_UICenteredLinesUpTo(x,y,w,h,text,3);}
/* The same with up to MOST lines (CRIME-RELEASE-LINE-CUT-62: a message box draws every line it has room for): the
 * lines are wrapped twice, once to measure the block and once to draw it, so no line store is needed. */
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *text,int most) {
    const char *p;char line[256];int n=0,i,l,t,r,b,top=32767,bottom=-32767,row;
    initialize();
    if(!text)return;
    for(p=text;*p && n<most;n++){
        p=AW_UILine(p,w-16,line,sizeof(line));
        text_bounds(line,&l,&t,&r,&b);
        if(t+n*line_height<top)top=t+n*line_height;
        if(b+n*line_height>bottom)bottom=b+n*line_height;
    }
    if(!n)return;
    row=y+(h-(bottom-top))/2-top;
    for(p=text,i=0;i<n;i++){
        char *tab;
        p=AW_UILine(p,w-16,line,sizeof(line));
        /* OPENING-TUTORIAL-KEYS-65: a tab splits a line into a key column: the part before it at the left inner margin,
         * the part after it (the bound key, "[I]") right-aligned at the right inner margin; lines without one centred */
        if((tab=strchr(line,'\t'))!=NULL){
            *tab=0;
            AW_UIText(x+8,row+i*line_height,line,-1);
            AW_UIText(x+w-8-AW_UIWidth(tab+1),row+i*line_height,tab+1,-1);
            continue;
        }
        text_bounds(line,&l,&t,&r,&b);
        AW_UIText(x+(w-(r-l))/2-l,row+i*line_height,line,-1);
    }
}
/* UI-TEXT-BOX-CLEARANCE-64: the ink height of the first MOST lines of TEXT wrapped as AW_UICenteredLinesUpTo wraps
 * them in a text area W wide (0: no text). */
int AW_UICenteredLinesInk(int w,const char *text,int most) {
    const char *p;char line[256];int n=0,l,t,r,b,top=32767,bottom=-32767;
    initialize();
    if(!text)return 0;
    for(p=text;*p && n<most;n++){
        p=AW_UILine(p,w-16,line,sizeof(line));
        text_bounds(line,&l,&t,&r,&b);
        if(r<=l)continue;
        if(t+n*line_height<top)top=t+n*line_height;
        if(b+n*line_height>bottom)bottom=b+n*line_height;
    }
    return bottom>top?bottom-top:0;
}
/* The height a framed box needs for INK rows of text: the frame's edge and AW_UI_TEXT_CLEAR clear rows above and below
 * the ink (the same clearance the text keeps from the sides: the 8-pixel inset less the 4-pixel edge). */
int AW_UITextBoxNeeds(int ink_rows){return ink_rows+2*(AW_UI_FRAME_EDGE+AW_UI_TEXT_CLEAR);}
/* A framed text panel standing on BOTTOM, at least MIN_H tall and taller (rising over what is above it) when its text
 * needs the room; the lines centred in it by their ink. Returns the panel's top. Every strip-sized text box under the
 * view goes through this (the opening's hints, UI-TEXT-BOX-CLEARANCE-64). */
int AW_UITextPanel(int x,int bottom,int w,int min_h,const char *text,int most) {
    int ink_rows=AW_UICenteredLinesInk(w,text,most),h=AW_UITextBoxNeeds(ink_rows),y;
    if(h<min_h)h=min_h;
    y=bottom-h;if(y<0){y=0;h=bottom;}
    AW_UIBox(x,y,w,h);
    AW_UICenteredLinesUpTo(x,y+AW_UI_FRAME_EDGE,w,h-2*AW_UI_FRAME_EDGE,text,most);
    return y;
}
/* DIALOGUE-GOODBYE-BLOCKED-HINT-67: a hint box without buttons (a notice over a window: "Continue the conversation
 * first."), centred in the area X Y W H, as wide as its text needs (at most W) and as tall as its wrapped lines' ink
 * (at most MOST lines). The frame and its padding come from the shared layout (aw_layout.c AW_LayoutBox,
 * AW_LayoutBoxHeight), the lines are centred by their ink (the box pipeline). Returns the box's height (0: nothing
 * drawn). tests/aga_ui_layout_test.c measures what it draws. */
int AW_UIHintBox(int x,int y,int w,int h,const char *text,int most) {
    aw_layout_t l;int in=aw_layout_metrics.edge+aw_layout_metrics.pad,bw,bh;
    initialize();
    if(!text || !*text || w<=2*in || h<=2*in)return 0;
    bw=AW_UIWidth(text)+2*in+2;      /* the text, the inner margins and a clear pixel at each side: one line if it fits */
    if(bw>w)bw=w;
    bh=AW_LayoutBoxHeight(AW_UICenteredLinesInk(bw,text,most),0,0,0);
    if(bh>h)bh=h;
    AW_LayoutBox(&l,x+(w-bw)/2,y+(h-bh)/2,bw,bh,0,0,NULL,0);
    AW_UIBox(l.box[0],l.box[1],l.box[2],l.box[3]);
    AW_UICenteredLinesUpTo(l.box[0],l.content[1],l.box[2],l.content[3],text,most);
    return bh;
}
/* Sentence-aware paging without a regex engine or per-frame allocation.
 * End punctuation can be followed by quotes; decimal points and common
 * abbreviations do not end a sentence. Oversized sentences word-wrap. */
static const char *sentence_end(const char *start) {
    const char *p=start,*q,*word;char token[12];int n;
    for(;*p;p++){
        if(*p!='.' && *p!='?' && *p!='!')continue;
        if(*p=='.' && p>start && p[-1]>='0' && p[-1]<='9' && p[1]>='0' && p[1]<='9')continue;
        q=p+1;while(*q=='.' || *q=='?' || *q=='!' || *q=='"' || *q=='\'' || *q==')')q++;
        if(*q && *q!=' ' && *q!='\n' && *q!='\t')continue;
        if(*p=='.'){
            word=p;while(word>start && ((word[-1]>='A' && word[-1]<='Z') || (word[-1]>='a' && word[-1]<='z')))word--;
            n=p-word;
            if(n==1 && *word>='A' && *word<='Z')continue;
            if(n>0 && n<11){memcpy(token,word,n);token[n]=0;
                if(!Q_strcasecmp(token,"Mr") || !Q_strcasecmp(token,"Mrs") || !Q_strcasecmp(token,"Ms") ||
                   !Q_strcasecmp(token,"Dr") || !Q_strcasecmp(token,"St"))continue;}
        }
        while(*q==' ' || *q=='\n' || *q=='\t')q++;
        return q;
    }
    return p;
}
static int wrapped_count(const char *text,int width,int limit) {
    char line[256];int n=0;
    while(*text && n<=limit){text=AW_UILine(text,width,line,sizeof(line));n++;}
    return n;
}
/* UI-JOURNAL-HINT-EMPTY-BOX-67: blank rows ("\n\n", the box pipeline's empty row) at a page's edge are the gap between
 * two pages, never a page of their own: before, the journal hint's "Open it\t(J)\n\n" left its last newline as a page
 * with no text, and a one-row strip got one between its sentence and its key line, each drawn as an empty box */
static int blank(int c){return c=='\n' || c==' ' || c=='\t' || c=='\r';}
const char *AW_UIPage(const char *text,int width,int rows,char *out,int capacity) {
    const char *p,*end,*accepted,*next;char candidate[2048],line[256];int len,n=0,used=0,k;
    initialize();if(capacity<2 || rows<1)return text;
    while(blank((unsigned char)*text))text++;
    p=accepted=text;
    /* Pack complete sentences while the whole page still fits. */
    while(*p){
        end=sentence_end(p);len=end-text;if(len>=(int)sizeof(candidate))break;
        memcpy(candidate,text,len);while(len && (candidate[len-1]==' ' || candidate[len-1]=='\n' || candidate[len-1]=='\t'))len--;
        candidate[len]=0;if(wrapped_count(candidate,width,rows)>rows)break;
        accepted=end;p=end;
    }
    p=text;
    while(*p && n<rows && (accepted==text || p<accepted)){
        if(accepted>text){len=accepted-p;if(len>=(int)sizeof(candidate))len=sizeof(candidate)-1;
            memcpy(candidate,p,len);candidate[len]=0;next=AW_UILine(candidate,width,line,sizeof(line));next=p+(next-candidate);
        }else next=AW_UILine(p,width,line,sizeof(line));
        k=strlen(line);while(k && (line[k-1]==' ' || line[k-1]=='\t'))line[--k]=0;
        if(used+k+2>capacity)break;
        if(n)out[used++]='\n';
        memcpy(out+used,line,k);used+=k;p=next;n++;
    }
    out[used]=0;
    while(blank((unsigned char)*p))p++;
    return p;
}
void AW_UIDraw(void) {
    const char *p;char line[256],visible[3][256];
    int h,y,row,maxlines,page,pages,legacy,show_name,centered,n=0,i;
    char page_text[768];const char *next;int weight=0;
    static unsigned cached_revision=~0u;
    static int cached_width,cached_rows,cached_size,cached_pages,total;
    static unsigned short page_offsets[512],page_weights[512];
    int l,t,r,b,top=32767,bottom=-32767,boxwidth=vid.width,boxx=0,wide=0;
    float target,step;double elapsed,duration;
    initialize();
    pending_show();
    if(key_dest==key_console)return;
    /* Input prompts own the strip; an expired speaker must not linger above it. */
    if(AW_IntroPromptActive()){panel_position=0;return;}
    h=vid.height-(r_refdef.vrect.y+r_refdef.vrect.height);
    /* Photo mode's full-screen view has no strip below it: its notice box
     * rises over the bottom of the view, with room for three rows. */
    if(AW_PhotoModeActive() && h<72)h=72;
    /* DIALOGUE-MSGBOX-BEHIND-60: over a window the view may be the full screen (the idle camera's full view under the
     * dialogue window): the notice box rises over the bottom of the screen the same way */
    if(aw_ui_over_window && h<72)h=72;
    /* SKILL-RAISE-NOT-SEEN-62: a full view with no strip under it (the third-person and idle cameras) shows no
     * line, except a held notice (the skill raise): it rises over the bottom of the view, as in photo mode */
    if(h<24 && subtitle_held)h=72;
    if(h<24)return;
    legacy=AW_UIDialogueMethod()==1;centered=!legacy && dialogue_layout.value!=1;
    show_name=speaker[0] && (!subtitle_voice || AW_UIVoiceNames());
    maxlines=legacy?(h-12-(show_name?line_height:0))/line_height:
        (h-8+line_height-font_height)/line_height;
    if(maxlines<1)maxlines=1;
    if(!legacy && maxlines>3)maxlines=3;

    target=subtitle_until>realtime && subtitle[0]?1:0;step=host_frametime*6;
    if((subtitle_pickup && !animate_item_pickups.value) || AW_UITextBoxType()==2)panel_position=target;
    if(panel_position<target){panel_position+=step;if(panel_position>target)panel_position=target;}
    if(panel_position>target){panel_position-=step;if(panel_position<target)panel_position=target;}
    if(panel_position<=0)return;
    /* Weights include a small per-page reading pause; long pages get longer.
     * The sum remains exactly the supplied speech duration. */
    if(cached_revision!=subtitle_revision || cached_width!=(int)vid.width ||
       cached_rows!=maxlines || cached_size!=font_height){
        cached_revision=subtitle_revision;cached_width=vid.width;
        cached_rows=maxlines;cached_size=font_height;
        p=subtitle;cached_pages=0;total=0;
        while(*p && cached_pages<512){
            while(blank((unsigned char)*p))p++;   /* blank rows alone are no page (UI-JOURNAL-HINT-EMPTY-BOX-67) */
            if(!*p)break;
            next=AW_UIPage(p,vid.width-24,maxlines,page_text,sizeof(page_text));
            if(next==p)break;
            page_offsets[cached_pages]=p-subtitle;total+=(int)(next-p)+16;
            page_weights[cached_pages++]=total;p=next;
        }
    }
    pages=cached_pages;
    elapsed=realtime-subtitle_started;duration=subtitle_until-subtitle_started;
    if(elapsed<0)elapsed=0;
    weight=duration>0?(int)(elapsed*total/duration):0;
    page=0;while(page<pages-1 && weight>=page_weights[page])page++;
    page_text[0]=0;
    if(pages)AW_UIPage(subtitle+page_offsets[page],vid.width-24,maxlines,page_text,sizeof(page_text));
    /* UI-JOURNAL-HINT-EMPTY-BOX-67: the box is drawn only while it has text to show */
    if(!page_text[0])return;
    p=page_text;
    if(centered){
        while(*p && n<maxlines){
            p=AW_UILine(p,vid.width-24,visible[n],sizeof(visible[n]));
            text_bounds(visible[n],&l,&t,&r,&b);
            if(r-l>wide)wide=r-l;
            if(t+n*line_height<top)top=t+n*line_height;
            if(b+n*line_height>bottom)bottom=b+n*line_height;
            n++;
        }
        /* Layout 3 adds equal padding to actual glyph bounds. Layout 2
         * retains full width and a shorter single-line strip. */
        if(dialogue_layout.value!=2 && n){
            boxwidth=wide+16;
            if(boxwidth>(int)vid.width)boxwidth=(int)vid.width;
            boxx=(vid.width-boxwidth)/2;h=bottom-top+16;
        }else if(n==1 && h>font_height+16)h=font_height+16;
    }
    /* The old full-width panel covered bars and action hints. Clear their
     * strip before a compact box too, so partial labels cannot leak beside it. */
    if(centered && !aw_ui_over_window && AW_UITextBoxType()==1)AW_UIFill(0,r_refdef.vrect.y+r_refdef.vrect.height,vid.width,vid.height,black);
    y=vid.height-(int)(h*panel_position);AW_UIBox(boxx,y,boxwidth,h);
    row=y+(legacy?6:4);
    if(show_name){
        if(legacy){AW_UIText(10,row,speaker,-1);row+=line_height;}
        else if(target && AW_UIDialogueMethod()==2)name_label(speaker,centered?boxx+8:10,y-line_height-2,0);
        else if(target && AW_UIDialogueMethod()==4)name_label(speaker,vid.width-10,6,1);
    }
    if(centered){
        if(n)row=y+(h-bottom+top)/2-top;
        for(i=0;i<n;i++){
            text_bounds(visible[i],&l,&t,&r,&b);
            AW_UIText((vid.width-r+l)/2-l,row+i*line_height,visible[i],-1);
        }
    }else while(*p && maxlines--){
        p=AW_UILine(p,vid.width-24,line,sizeof(line));
        if(legacy)AW_UIText(10,row,line,-1);
        else AW_UITextBox(10,row,AW_UIWidth(line),font_height,line,-1);
        row+=line_height;
    }
    scr_copyeverything=1;
}

static void preview(void){AW_UISubtitle("AmiWind","Proportional text, original borders and three ink shades. The console keeps its own font.",12);}
/* MENU-PALETTE-RED-CAST-68: aw_ui_palette (dbg ui palette), the palette the screen is drawn through now, as
 * AW_UIMenuPalette picks it for view.c V_UpdatePalette: the game's (with its colour shifts), the game's unshifted (the
 * death prompt, a region's loading), the title art's own (gfx/menu.awb: the title menu only), a loading art's own, or
 * black (a blank loading); and the screen it is read on (the open window as the remote state file names it, else menu,
 * game or console). The look book's MENU-COLOURS-GAME-PALETTE page reads it with each menu of a game open. */
static void palette_command(void){
    byte *p=AW_UIMenuPalette(),*dialogue=aw_dialogue_palette?aw_dialogue_palette():NULL;
    Con_Printf("UI palette: %s; screen: %s\n",!p?"game palette":p==host_basepal?"game palette (unshifted)":
        p==dialogue?"game palette (unshifted) with the dialogue's three golds (window inks 240, 236 and 253)":
        p==background+8?"title art palette (gfx/menu.awb)":p==loading_background+8?"loading art palette":"black palette (blank loading)",
        AW_WorldUIActive()?AW_WorldUIName():key_dest==key_menu?"menu":key_dest==key_game?"game":"console");
}
void AW_UIInit(void) {
    Cvar_RegisterVariable(&ui_readable);Cvar_RegisterVariable(&ui_font);Cvar_RegisterVariable(&ui_hud);Cvar_RegisterVariable(&ui_frame);
    Cvar_RegisterVariable(&modal_freeze);Cvar_RegisterVariable(&modal_black);Cvar_RegisterVariable(&ui_mode);
    Cvar_RegisterVariable(&loading_style);
    Cvar_RegisterVariable(&region_loading);
    Cvar_RegisterVariable(&region_loading_delay);
    Cvar_RegisterVariable(&loading_bar);   /* LOADING-PROGRESS-BAR-73 */
    Cvar_RegisterVariable(&dialogue_method);Cvar_RegisterVariable(&dialogue_layout);
    Cvar_RegisterVariable(&voice_names);
    Cvar_RegisterVariable(&voice_style);
    Cvar_RegisterVariable(&animate_item_pickups);
    Cvar_RegisterVariable(&text_box_type);
    Cvar_RegisterVariable(&paused_caption);   /* PAUSE-MENU-CONTINUE-CONFIRM-68 */
    Cvar_RegisterVariable(&click_sound);   /* UI-CLICK-SOUND-TOGGLE-73 */
    Cvar_RegisterVariable(&button_frame);   /* UI-OK-BUTTON-THIN-FRAME-67 */
    Cvar_RegisterVariable(&pickup_message);   /* PICKUP-NAME-ONLY-BOX-67 */
    Cmd_AddCommand("aw_text_box",text_box_command);
    Cvar_RegisterVariable(&cursor_type);
    Cmd_AddCommand("aw_dialogue_method",dialogue_command);Cmd_AddCommand("aw_dialogue_layout",layout_command);
    Cmd_AddCommand("aw_ui_ink",ink_command);Cmd_AddCommand("aw_ui_select",font_command);Cmd_AddCommand("aw_ui_preview",preview);
    Cmd_AddCommand("aw_ui_palette",palette_command);   /* MENU-PALETTE-RED-CAST-68 */
}
/* DBG-SCREEN-REPORT-73 (aw_screen.c, aw_screen.h): the notice line (a notice, a spoken line) while its box shows, its
 * speaker in *SPEAKER ("" none); NULL when none shows. Read only when a screen report is made. */
const char *AW_UINoticeText(const char **who);
const char *AW_UINoticeText(const char **who) {
    if(panel_position<=0 || !subtitle[0])return NULL;
    if(who)*who=speaker;
    return subtitle;
}
/* ... and its change mark for the screen report's push: a new line, or the box shown or gone */
unsigned long AW_UINoticeMark(void);
unsigned long AW_UINoticeMark(void) {return ((unsigned long)subtitle_revision<<1)|(panel_position>0 && subtitle[0]?1u:0u);}
