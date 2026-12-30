/* SPDX-License-Identifier: GPL-2.0-or-later
 * Waiting advances the persistent clock; NPC scheduling/rest recovery and sky
 * rendering are separate systems. The modal uses the existing single-player
 * menu pause, leaving the music service running.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_clock.h"
#include "aw_questbook.h"
#include "aw_state.h"
#include "aw_sky.h"
#include "aw_mappath.h"
#include "aw_rest.h"
#include "aw_roll.h"
#include "aw_levelup.h"
#include "aw_move.h"
#include "aw_pcstanding.h"
#include "aw_interact.h"     /* the player's place on the rest's end line (PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74) */
#include "aw_events.h"       /* the interruption's notice to dbg events box */
static int modal,hours=1,help_page;
static const struct {const char *command,*action;} help_bindings[]={
    {"+forward","Move forward"},{"+back","Move back"},
    {"+moveleft","Move left"},{"+moveright","Move right"},
    {"+left","Turn left"},{"+right","Turn right"},{"+jump","Jump"},{"+speed","Run"},
    {"+movedown","Move down"},{"+attack","Attack"},{"+aw_use","Activate"},
    {"+aw_alt","Block / context action"},{"impulse 202","Ready / lower hands"},
    {"aw_torch","Toggle torch"},{"+aw_pov","POV / hold to orbit"},
    {"aw_view_zoom 1","Camera zoom in"},{"aw_view_zoom -1","Camera zoom out"},
    {"aw_wait","Wait"},{"aw_quicksave","Quicksave"},{"aw_quickload","Quickload"},
    {"toggleconsole","Console"},{"aw_quick_help","Quick help"},{"togglemenu","Pause menu"},
    {"aw_worldmap","World map"},{"aw_journal","Journal"},
    {"aw_music_next","Next music track"},{"aw_music_previous","Previous music track"},
    {"aw_music_mode","Music mode"},{"+aw_sneak","Sneak (fast flight in debug noclip)"},
    {"aw_desktop","Desktop (debug)"}
};
#define HELP_COUNT ((int)(sizeof(help_bindings)/sizeof(help_bindings[0])))
/* keys.c and AW_PhotoKey handle these before ordinary bindings. Console
 * keys stay in the footer on every page. Keep photo-only scope explicit. */
static const struct {const char *key,*action;} help_fixed[]={
    {"Esc","Pause / back"},{"Alt+V","Draw distance"},
    {"Shift+F5","Previous music"},{"Shift+F6","Next music"},
    {"Ctrl+F","Fog (photo mode)"},{"Ctrl+H","Debug HUD (photo mode)"},
    {"Right click","Leave inspect (dbg hud)"}
};
#define HELP_FIXED_COUNT ((int)(sizeof(help_fixed)/sizeof(help_fixed[0])))
#define HELP_TOP 66
typedef struct {int rows,columns,column_width,count,pages;} help_layout_t;
static int help_bound(int key) {
    /* These fixed handlers consume the key even if a stale/custom config
     * assigns another command. Do not advertise an unreachable binding. */
    return key!=K_ESCAPE && key!=K_F10 && key!='`' && keybindings[key] && *keybindings[key];
}
static void help_text(int x,int y,int right,const char *s) {
    int i,w=AW_ConsoleCharWidth(),chars=(right-x)/w,n=(int)strlen(s);
    if(y<0 || y+AW_ConsoleCharHeight()>(int)vid.height-4 || chars<=0)return;
    for(i=0;i<n && i<chars;i++,x+=w)
        AW_ConsoleCharacter(x,y,n>chars && chars>=3 && i>=chars-3?'.':(unsigned char)s[i]);
}
static void help_layout(help_layout_t *layout) {
    int k,capacity,ch=AW_ConsoleCharHeight();
    layout->column_width=(vid.width-36)/2;
    /* Compact text fits two readable columns at 320 pixels. Keep larger
     * glyphs in one column unless the viewport has room for both. */
    layout->columns=layout->column_width>=34*AW_ConsoleCharWidth()?2:1;
    if(layout->columns==1)layout->column_width=vid.width-24;
    layout->rows=(vid.height-45-HELP_TOP+3)/(ch+3);
    if(layout->rows<1)layout->rows=1;
    layout->count=HELP_FIXED_COUNT;
    for(k=0;k<256;k++)if(help_bound(k))layout->count++;
    capacity=layout->rows*layout->columns;
    layout->pages=layout->count?(layout->count+capacity-1)/capacity:1;
    /* Bindings and font size can change while the help modal is open. */
    if(help_page>=layout->pages)help_page=layout->pages-1;
    if(help_page<0)help_page=0;
}
static keydest_t return_dest;
static cvar_t timescale={"aw_timescale","30",true};
static cvar_t daynightcycle={"aw_daynightcycle","1",true};
/* Fraction of one clock millisecond, not a second game-time state. */
static double clock_fraction;
/* dbg daynight off: hold the saved clock at 12:00 through AW_ClockSetTime, the
 * same path as dbg time, so the sky, light tables, lamps, night windows, guard
 * torches, fog and the HUD clock all show midday with no switch of their own.
 * A session setting, not saved state: it is never written to a savegame,
 * survives map changes, loads and new games (every tick puts the clock back
 * to 12:00) and lasts until dbg daynight on or quitting. */
#define DAYNIGHT_HOLD_MS (12*3600000)
static int daynight_hold;
int AW_DayNightFrozen(void){return daynight_hold;}
static void hold_clock(void) {
    if(AW_ClockEnsure() && AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==DAYNIGHT_HOLD_MS)return;
    if(AW_ClockSetTime(12,0))clock_fraction=0;
}
static int held(void) {
    if(daynight_hold)Con_Printf("Day/night is off: clock held at 12:00. dbg daynight on resumes it.\n");
    return daynight_hold;
}
/* A bounded presentation preview, never a second saved world clock. */
static int gallery_active,gallery_step,gallery_here,gallery_night;
static double gallery_elapsed;
static char gallery_map[MAX_QPATH],gallery_world[MAX_QPATH];
static const int gallery_minutes[]={330,390,780,1020,1080,1140,1215,1380};
static const char *gallery_names[]={"Dawn 05:30","Sunrise 06:30","Midday 13:00",
    "Golden hour 17:00","Red sunset 18:00","Dusk 19:00","Blue hour 20:15","Night 23:00"};
/* Source-tested sn045 eye directions. Other maps keep their current eye
 * position and only preview these angles; no map load or player teleport. */
static const float gallery_angles[8][3]={{10,135,0},{-5,348,0},{-65,270,0},
    {-10,180,0},{-20,190,0},{-20,190,0},{-10,180,0},{10,135,0}};
static const float gallery_height[8]={180,180,180,240,180,180,240,180};
static void gallery_stop(void) {
    gallery_active=0;gallery_elapsed=0;
}
/* dbg 24hrcycle [seconds]: steps the real clock one game hour at a time and
 * shows each hour for the given seconds (default 1, so 24 s in all), ending at
 * the same hour the next day. One step per hour keeps the sky and light
 * updates to 24, not one per frame. Esc, a map change or a new game stops it. */
static double cycle_hold,cycle_elapsed;static int cycle_steps;
/* dbg lightgallery: lighting switches at the current spot, listed in a strip
 * below the view. Up/Down: choose, Left/Right: change, Esc: done. Time is a
 * preview through the gallery clock (the saved clock is untouched); the other
 * switches are the normal settings and stay as chosen. */
static int light_active,light_row,light_time;
static const char *const light_rows[]={"Night","Tint","Lamps","Glow","Headlamp","Veil","Hue","Time"};
#define LIGHT_ROWS 8
static const char *const light_hues[]={"255 210 140","255 170 80","255 235 200","200 220 255"};
static const char *const light_hue_names[]={"warm","lamp","soft","cool"};
#define LIGHT_HUES 4
static const short light_minutes[]={-1,330,390,780,1080,1140,1320,0};
static const char *const light_times[]={"real","05:30","06:30","13:00","18:00","19:00","22:00","00:00"};
#define LIGHT_TIMES 8
static float light_cvar(const char *name){cvar_t *v=Cvar_FindVar((char *)name);return v?v->value:0;}
static void light_value(int row,char *out,int size) {
    switch(row){
    case 0:snprintf(out,size,"%s",light_cvar("aw_night_light")>0?"light":"remap");break;
    case 1:snprintf(out,size,"%ld%%",(long)light_cvar("aw_night_tint"));break;
    case 2:snprintf(out,size,"%s",r_lamps?"on":"off");break;
    case 3:snprintf(out,size,"%s",light_cvar("aw_emissive")?"on":"off");break;
    case 4:snprintf(out,size,"%s",light_cvar("aw_headlamp")?"on":"off");break;
    case 5:snprintf(out,size,"%ld",(long)light_cvar("aw_horizon_veil"));break;
    case 6:{cvar_t *h=Cvar_FindVar("aw_light_hue");int i;const char *name="custom";
        for(i=0;h && i<LIGHT_HUES;i++)if(!strcmp(h->string,light_hues[i]))name=light_hue_names[i];
        snprintf(out,size,"%s",name);break;}
    default:snprintf(out,size,"%s",light_times[light_time]);
    }
}
static void light_change(int step) {
    float tint;
    switch(light_row){
    case 0:Cvar_SetValue("aw_night_light",light_cvar("aw_night_light")>0?0:1);break;
    case 1:tint=light_cvar("aw_night_tint")+step*25;if(tint<0)tint=100;if(tint>100)tint=0;
        Cvar_SetValue("aw_night_tint",tint);break;
    case 2:r_lamps=!r_lamps;D_FlushCaches();break;
    case 3:Cvar_SetValue("aw_emissive",light_cvar("aw_emissive")?0:1);D_FlushCaches();break;
    case 4:Cvar_SetValue("aw_headlamp",light_cvar("aw_headlamp")?0:1);break;
    case 5:tint=light_cvar("aw_horizon_veil")+step*2;if(tint<0)tint=8;if(tint>8)tint=0;
        Cvar_SetValue("aw_horizon_veil",tint);break;
    case 6:{cvar_t *h=Cvar_FindVar("aw_light_hue");int i,at=-1;
        for(i=0;h && i<LIGHT_HUES;i++)if(!strcmp(h->string,light_hues[i]))at=i;
        at=(at+step+LIGHT_HUES)%LIGHT_HUES;Cvar_Set("aw_light_hue",(char *)light_hues[at]);break;}
    default:light_time=(light_time+step+LIGHT_TIMES)%LIGHT_TIMES;
    }
}
int AW_LightGalleryDraw(void) {
    char line[160],value[16];int i,used=0,n;
    if(!light_active || key_dest!=key_game)return 0;
    AW_UIFill(0,vid.height-28,vid.width,28,AW_UIColor(0,0,0));
    line[0]=0;
    for(i=0;i<LIGHT_ROWS && used<(int)sizeof(line)-1;i++){
        light_value(i,value,sizeof value);
        n=snprintf(line+used,sizeof(line)-used,i==light_row?"[%s:%s] ":"%s:%s ",light_rows[i],value);
        if(n<0)break;
        used+=n;
    }
    AW_SmallString(4,vid.height-24,line);
    AW_SmallString(4,vid.height-14,"Up/Down: choose  Left/Right: change  Esc: done");
    return 1;
}
static void light_gallery_command(void) {
    if(Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"off")){
        if(light_active){light_active=0;Con_Printf("Light gallery off; real time shown.\n");}
        return;
    }
    if(Cmd_Argc()>1){Con_Printf("Usage: dbg lightgallery [off]\n");return;}
    if(!sv.active || cls.state!=ca_connected || svs.maxclients!=1 || gallery_active || cycle_steps || modal ||
       AW_IntroUse() || AW_CharacterActive() || AW_ReaderActive()){
        Con_Printf("Start the light gallery in a local game (not during the intro, another gallery or the 24 h cycle).\n");return;
    }
    light_active=1;light_row=0;light_time=0;
    if(key_dest==key_console)Con_ToggleConsole_f();
    IN_AWClearButtons();
}
static void cycle_stop(const char *why) {
    if(!cycle_steps)return;
    cycle_steps=0;if(why)AW_UISubtitle("",why,4);
}
static void cycle_label(void) {
    int y,m,d,h,n;char line[96];AW_ClockDate(&y,&m,&d,&h,&n);
    snprintf(line,sizeof line,"24 h cycle: %02ld:%02ld (%ld/24). Esc: stop.",(long)h,(long)n,(long)(24-cycle_steps));
    AW_UISubtitle("",line,cycle_hold<1?1:(float)cycle_hold);
}
static void cycle_command(void) {
    char *s=Cmd_Argv(1),*end;double hold=1;
    if(Cmd_Argc()>2)goto usage;
    if(Cmd_Argc()==2){
        if(!Q_strcasecmp(s,"off")){
            if(cycle_steps){cycle_stop(NULL);Con_Printf("24 h cycle stopped.\n");}
            else Con_Printf("24 h cycle is not running.\n");
            return;
        }
        hold=Q_strtod(s,&end);if(!*s || *end || !(hold>=.25 && hold<=60))goto usage;
    }
    if(!sv.active || cls.state!=ca_connected || svs.maxclients!=1 || gallery_active || modal ||
       AW_IntroUse() || AW_CharacterActive() || AW_ReaderActive() || !AW_ClockEnsure()){
        Con_Printf("Start the 24 h cycle in a local game (not during the intro or a gallery).\n");return;
    }
    if(held())return;
    cycle_hold=hold;cycle_elapsed=0;cycle_steps=24;clock_fraction=0;
    AW_DebugUse(AW_DEBUG_USE_TIME);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("24 h cycle: each hour shown %ld.%02ld s, %ld s in all. Esc stops.\n",
        (long)hold,(long)(hold*100+.5)%100,(long)(24*hold+.5));
    if(key_dest==key_console)Con_ToggleConsole_f();
    IN_AWClearButtons();cycle_label();return;
usage:
    Con_Printf("Usage: dbg 24hrcycle [off or seconds per hour 0.25..60, default 1]\n");
}
int AW_DayGalleryClock(int actual_ms) {
    if(light_active && light_time>0 && sv.active)return light_minutes[light_time]*60000;
    if(gallery_active && (!sv.active || cls.state!=ca_connected ||
       strcmp(gallery_map,sv.name) || !cl.worldmodel ||
       strcmp(gallery_world,cl.worldmodel->name) || AW_Interior()))gallery_stop();
    return gallery_active?(gallery_night?1380:gallery_minutes[gallery_step])*60000:actual_ms;
}
int AW_DayGalleryView(float *origin,float *angles) {
    int i;float direction[3];double horizontal;
    (void)AW_DayGalleryClock(0);
    if(!gallery_active || gallery_here)return 0;
    if(gallery_night){
        /* Keep the current eye in every map. Never borrow another scene's
         * coordinates or use last frame's cached, possibly daytime moon. */
        if(gallery_step==0)return 0;
        if(gallery_step==3){angles[0]=-85;angles[2]=0;return 1;}
        if(!R_NightMoonOrbit(gallery_step-1,1380*60000,
            AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days"),direction,NULL))return 0;
        horizontal=sqrt((double)direction[0]*direction[0]+(double)direction[1]*direction[1]);
        angles[0]=(float)(-Q_atan2(direction[2],horizontal)*180/M_PI);
        angles[1]=(float)(Q_atan2(direction[1],direction[0])*180/M_PI);
        if(angles[1]<0)angles[1]+=360;
        angles[2]=0;return 1;
    }
    for(i=0;i<3;i++)angles[i]=gallery_angles[gallery_step][i];
    /* Only the exact loaded BSP establishes the known coordinate basis.
     * sv.name may remain "seyda" while the catalogue changes region BSPs. */
    if((!strcmp(sv.name,"seyda") || !strcmp(sv.name,"sn045")) &&
       AW_MapPathIs(gallery_world,"sn045")){
        origin[0]=100+1.0f/32;origin[1]=-180+1.0f/32;
        origin[2]=gallery_height[gallery_step]+cl.viewheight+1.0f/32;
    }
    return 1;
}
static void gallery_label(void) {
    static const char *night_names[]={"Wide view","Masser","Secunda","Overhead stars"};
    char line[128];float direction[3];int hidden=0;
    if(gallery_night){
        if(gallery_step==1 || gallery_step==2)
            hidden=!R_NightMoonOrbit(gallery_step-1,1380*60000,
                AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days"),direction,NULL);
        snprintf(line,sizeof line,"Night %s 23:00: %s%s. Esc: return.",
            gallery_here?"here":"tour",night_names[gallery_step],hidden?" below horizon; current view":"");
    }else snprintf(line,sizeof line,"%s: %s. Esc: return.",gallery_here?"Sky here":"Sky tour",gallery_names[gallery_step]);
    AW_UISubtitle("",line,7.5);
}
static void gallery_command(int night) {
    char *arg=Cmd_Argv(1);int here=Cmd_Argc()==2 && !Q_strcasecmp(arg,"here");
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && !here && Q_strcasecmp(arg,"off"))){
        Con_Printf("Usage: dbg %s [here/off]\n",night?"nightgallery":"daycycle gallery");return;
    }
    if((Cmd_Argc()==2 && !here) || (Cmd_Argc()==1 && gallery_active)){
        gallery_stop();Con_Printf("Sky gallery off; real game time restored.\n");return;
    }
    if(!sv.active || cls.state!=ca_connected || !cl.worldmodel || svs.maxclients!=1 || AW_Interior() ||
       AW_IntroUse() || AW_CharacterActive() || AW_ReaderActive() || modal ||
       (key_dest!=key_console && key_dest!=key_game)){
        Con_Printf("Start the %s gallery in a local outdoor game.\n",night?"night":"daycycle");return;
    }
    gallery_active=1;gallery_step=0;gallery_elapsed=0;gallery_here=here;gallery_night=night;
    snprintf(gallery_map,sizeof gallery_map,"%s",sv.name);
    snprintf(gallery_world,sizeof gallery_world,"%s",cl.worldmodel->name);
    if(key_dest==key_console)Con_ToggleConsole_f();
    IN_AWClearButtons();gallery_label();
}
static void daycycle_gallery(void){gallery_command(0);}
static void night_gallery(void){gallery_command(1);}
extern char *keybindings[256];
extern int scr_copyeverything;
int AW_AmbientEnemiesNearby(edict_t *p,char *first,int size);   /* aw_ambient.c (aw_ambient.h): REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75 */
/* aw_combat.c: the name of the player's Nth fighter (NULL past the last), its distance in original units, whether it is
 * a pure water creature, its reference (REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75; declared here, not in aw_combat.h,
 * which a stage keys) */
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference);
/* The refusal while enemies fight the player: the game's own text (sNotifyMessage2, written to view/settings.txt
 * by the builder), read from disk only when it is shown; an AmiWind line when the image has none. */
static void enemies_notice(void) {
    FILE *f=NULL;char line[200];const char *key="sNotifyMessage2 ";size_t n=strlen(key);
    if(COM_FOpenFile("view/settings.txt",&f)>=0 && f){
        while(fgets(line,sizeof(line),f)){
            line[strcspn(line,"\r\n")]=0;
            if(!strncmp(line,key,n) && line[n]){fclose(f);AW_UISubtitle("",line+n,5);return;}
        }
        fclose(f);
    }
    AW_UISubtitle("","Enemies are nearby: you cannot wait now.",5);
}
/* THE one enemies check of every rest and wait (WAIT-DURING-COMBAT-36's prevention, REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75,
 * REST-REFUSED-AT-ANY-DISTANCE-76):
 * T and the rest or wait window, a bed, dbg rest and dbg wait (AW_RestOpen), the earlier wait-only window of an image
 * without the rest rules (wait_open, its Enter) and dbg levelup rest (aw_levelup.c) ask it and nothing else. OpenMW 0.51:
 * player.cpp enemiesNearby 234-236 is actors.cpp getEnemiesNearby 2297-2318, asked by worldimp.cpp canRest 2303-2304
 * (T and the wait window, waitdialog.cpp setPtr 88-108) and by mechanicsmanagerimp.cpp sleepInBed 935-939 (a bed, after
 * the werewolf's refusal 929-933): one rule for a bed and a wait. An actor counts within the actors processing range,
 * AW_REST_ENEMY_RANGE (7168 original units, 1792 of the engine's: x 0.25), the whole 3D distance, the range itself
 * counted, unless it is dead or a pure water creature, when it fights the player (a fleeing fighter too: its combat
 * package stays) or when it would attack him (isAggressive 623-647: Fight + int(iFightDistanceBase 20 -
 * fFightDistanceMultiplier 0.005 x its distance + (50 - disposition) x fFightDispMult 0.2), with iWerewolfFightMod 100
 * for a person against a werewolf, at 100 or more), never a follower of his by that. Each is read with the rest rule
 * (aw_rest_rules.c AW_RestEnemyNear): the fighters (aw_combat.c AW_CombatPlayerFighter) as fighting him, every other
 * actor near by its Fight term (aw_ambient.c AW_AmbientEnemiesNearby). Before, a rest asked AW_PlayerInCombat() ||
 * AW_CombatHostiles()>0: a fight at any distance refused, a slaughterfish's too. Returns how many; FIRST (when not
 * NULL) gets the nearest fighter, else the nearest actor that would attack. */
int AW_RestEnemiesNear(edict_t *p,char *first,int size);   /* not in aw_rest.h, which host.c reads for its facts */
int AW_RestEnemiesNear(edict_t *p,char *first,int size)
{
    int i,n=0,water;float distance,best=1e30f;unsigned long reference;const char *name;aw_rest_actor_t a;
    if(first && size>0)first[0]=0;
    if(!p)return 0;
    for(i=0;(name=AW_CombatPlayerFighter(i,&distance,&water,&reference))!=NULL;i++){
        memset(&a,0,sizeof(a));a.distance=distance;a.fighting=1;a.pure_water=(unsigned char)(water!=0);
        if(!AW_RestEnemyNear(&a))continue;
        n++;
        if(first && size>0 && distance<best){
            best=distance;
            snprintf(first,(size_t)size,"%s (reference %lu, fighting you at %.0f units)",name,reference,(double)distance);
        }
    }
    return n+AW_AmbientEnemiesNearby(p,n?NULL:first,size);
}
static int allowed(void) {
    edict_t *p;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || cls.state!=ca_connected ||
       AW_StoryRestricted() || AW_CharacterActive() || AW_ReaderActive() ||
       AW_SpeechRemaining()>0)return 0;
    p=svs.clients[0].edict;
    return p && p->v.health>0 && p->v.movetype==MOVETYPE_WALK &&
        ((int)p->v.flags&FL_ONGROUND) && p->v.waterlevel<2 && !sv.paused;
}
static void close_modal(void){modal=0;key_dest=return_dest;IN_AWClearButtons();}
/* The open window for the remote state file (LOAD-STALL-SESSIONS-59): "" when none. */
const char *AW_WaitWindowName(void){return modal==1?"wait":modal==2?"help":modal==3?"rest":"";}
static void open_modal(int kind){return_dest=key_dest;modal=kind;key_dest=key_menu;IN_AWClearButtons();}

/* ---- Resting and waiting (REST-WAIT-59, docs/RESTING.md; rules in aw_rest_rules.c) ----
 * The T window opens in REST mode where sleeping is allowed (no "no sleep" flag on the cell, or a bed the player may use)
 * and in WAIT mode elsewhere; it refuses on water, in the air (a bed lifts that) and with enemies near, with the game's
 * lines. levelup/rest.txt (tools/prepare_levelup.py) is read from disk when the window opens, never in play. Modal 3. */
void (*aw_rest_bed_refused)(unsigned long reference,const char *owner);
int (*aw_rest_bed_crime)(unsigned long reference,const char *owner,int faction);
int AW_MwscriptGlobalNamed(const char *name,int32_t *value);   /* aw_mwhost.c: a script global by its name */
void (*aw_rest_spawn)(const char *sleep_list);
float AW_CombatPlayerFatigue(float *maximum);   /* aw_combat.c */
static aw_rest_settings_t rest_settings;
static int rest_sleeping,rest_bed,rest_until,rest_data;
static char rest_list[64],rest_line[5][160];   /* the window's lines, read once when it opens */
/* levelup/rest.txt read in ONE pass when the window opens (a 32 KB text: never twice, never in play): the settings, the
 * window's lines, whether the player's cell forbids sleeping, the region's sleep list, the bed's ownership and the
 * birthsign's stunted mark. */
static const char *const rest_keys[]={"sNotifyMessage1","sNotifyMessage2","sNotifyMessage64","sRestIllegal","sRestMenu3",
    "sRestMenu2","sRest","sWait","sUntilHealed","sSleepInterrupt","sWerewolfRestMessage"};
#define REST_KEYS ((int)(sizeof(rest_keys)/sizeof(rest_keys[0])))
static struct {
    int kind;long x,y;const char *id,*region,*sign;unsigned long bed;    /* what to look for */
    char text[REST_KEYS][120];int nosleep,stunted,bed_hit,bed_rank;          /* what was found */
    char faction[64],global[64],owner[64];
} rest_read;
static void rest_line_in(char *line)
{
    char name[48],list[64],*field[4],*bar;float v;long x,y;unsigned long ref;int i,n;
    if(!strncmp(line,"set ",4)){if(Q_sscanf(line,"set %47s %f",name,&v)==2)AW_RestSettingSet(&rest_settings,name,v);return;}
    if(!strncmp(line,"text ",5)){
        for(i=0;i<REST_KEYS;i++){n=(int)strlen(rest_keys[i]);
            if(!strncmp(line+5,rest_keys[i],n) && line[5+n]==' '){snprintf(rest_read.text[i],sizeof(rest_read.text[i]),"%s",line+6+n);return;}}
        return;
    }
    if(rest_read.kind==1 && !strncmp(line,"nosleep ",8)){
        if(Q_sscanf(line,"nosleep %ld %ld",&x,&y)==2 && x==rest_read.x && y==rest_read.y){rest_read.nosleep=1;}
        return;
    }
    if(rest_read.kind==2 && !strncmp(line,"nosleepi ",9)){
        if(!Q_strcasecmp(line+9,(char *)rest_read.id)){rest_read.nosleep=1;}
        return;
    }
    if(rest_read.region && !strncmp(line,"sleepregion ",12) && Q_sscanf(line+12,"%63s",list)==1){
        n=(int)strlen(list);
        if(line[12+n]==' ' && !Q_strcasecmp(line+13+n,(char *)rest_read.region))snprintf(rest_list,sizeof(rest_list),"%s",list);
        return;
    }
    if(rest_read.sign && *rest_read.sign && !strncmp(line,"stunted ",8)){
        if(!Q_strcasecmp(line+8,(char *)rest_read.sign)){rest_read.stunted=1;}
        return;
    }
    /* "bed REF RANK|FACTION|GLOBAL|OWNER" (the ids may hold spaces) */
    if(rest_read.bed && !strncmp(line,"bed ",4) && Q_sscanf(line,"bed %lu %d",&ref,&n)==2 && ref==rest_read.bed){
        if(!(field[0]=strchr(line+4,' ')))return;
        for(i=1;i<4;i++){if(!(bar=strchr(field[i-1],'|')))return;*bar=0;field[i]=bar+1;}
        snprintf(rest_read.faction,sizeof(rest_read.faction),"%s",field[1]);
        snprintf(rest_read.global,sizeof(rest_read.global),"%s",field[2]);
        snprintf(rest_read.owner,sizeof(rest_read.owner),"%s",field[3]);rest_read.bed_rank=n;rest_read.bed_hit=1;
    }
}
/* LORE-DATE-FORMAT-62: the month names and sDay of the game data (levelup/rest.txt "text" rows, tools/prepare_levelup.py)
 * into the shared date layout (aw_questbook.c AW_DateText), read once a session at the first date shown (an event: the
 * rest window, the journal, dbg time), never in play; the rest window's own read sets them as well. */
static int date_names_read;
void AW_DateNamesEnsure(void)
{
    FILE *f=NULL;char line[200];
    if(date_names_read)return;
    date_names_read=1;
    if(COM_FOpenFile("levelup/rest.txt",&f)<0 || !f)return;
    if(fgets(line,sizeof(line),f) && !strncmp(line,"AWRS1",5))
        while(fgets(line,sizeof(line),f)){
            char key[40];int n;
            line[strcspn(line,"\r\n")]=0;
            if(strncmp(line,"text s",6))continue;
            n=(int)strcspn(line+5," ");if(n<=0 || n>=(int)sizeof(key) || !line[5+n])continue;
            memcpy(key,line+5,n);key[n]=0;AW_DateNameSet(key,line+6+n);
        }
    fclose(f);
}
static void date_now(int form,char *out,int capacity)
{
    int y,m,d,h,n;
    AW_DateNamesEnsure();AW_ClockDate(&y,&m,&d,&h,&n);
    if(!AW_DateText(form,AW_ClockDays(),h,n,out,capacity) && capacity>0)out[0]=0;
}
static int rest_load(void)
{
    FILE *f=NULL;char line[200];int ok=0;
    memset(&rest_settings,0,sizeof(rest_settings));rest_list[0]=0;
    if(COM_FOpenFile("levelup/rest.txt",&f)<0 || !f)return 0;
    if(fgets(line,sizeof(line),f) && !strncmp(line,"AWRS1",5)){
        ok=1;
        while(fgets(line,sizeof(line),f)){line[strcspn(line,"\r\n")]=0;rest_line_in(line);}
    }
    fclose(f);return ok;
}
static void rest_text(const char *key,const char *fallback,char *out,int size)
{
    int i;
    for(i=0;i<REST_KEYS;i++)if(!strcmp(key,rest_keys[i]) && rest_read.text[i][0]){snprintf(out,size,"%s",rest_read.text[i]);return;}
    snprintf(out,size,"%s",fallback);
}
static float modified(int i){int v=aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i];return (float)(v<0?0:v);}
static void rest_body(aw_rest_body_t *b)
{
    edict_t *p=svs.clients[0].edict;aw_move_inputs_t in;
    memset(b,0,sizeof(*b));
    b->health=p->v.health;b->health_max=aw_character.maximum[0];
    b->magicka=aw_character.current[1];b->magicka_max=aw_character.maximum[1];
    b->fatigue=AW_CombatPlayerFatigue(&b->fatigue_max);
    b->endurance=modified(5);b->intelligence=modified(1);
    AW_MovePlayerInputs(&in);b->strength=in.strength;b->carried=in.carried;
    b->stunted=rest_read.stunted;
}
static void rest_store(const aw_rest_body_t *b)
{
    svs.clients[0].edict->v.health=b->health;aw_character.current[0]=b->health;
    aw_character.current[1]=b->magicka;aw_character.current[2]=b->fatigue;
}
/* GETPCSLEEP-NOT-CARRIED-OUT-67: the hours of a rest or a wait pass over frames, as OpenMW 0.51 passes them
 * (mwgui/timeadvancer.cpp: an hour every 1/60 s of real time, several in one frame when the frame is longer;
 * waitdialog.cpp onWaitingProgressChanged: the clock hour by hour), so the game's scripts run between the hours (host.c
 * runs them every frame while the window is up) and GetPCSleep reads 1 while the hours of a rest pass (waitdialog.hpp
 * getSleeping: the hours running and the player sleeping; not while the window only waits for the choice). Every rest
 * gives the scripts at least one frame asleep: the first hours pass in the frame the rest starts, the end comes in a
 * later frame. WakeUpPC stops it (waitdialog.cpp wakeUp). Before v0.0.67 the hours passed in one call on Enter, so a
 * script never saw the sleep itself (dbAttackScript, Tribunal's Dark Brotherhood attack). */
#define REST_HOURS_A_SECOND 60.0
static int rest_running,rest_wanted,rest_done,rest_stop,rest_cut;static double rest_due;
int AW_RestSleeping(void){return modal==3 && rest_sleeping && rest_running;}
int AW_RestCanSleep(void){return modal==3 && rest_sleeping;}
static void rest_finish(int woken);
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_rest.h): what ended the rest, kept from its end to its line the frame after
 * (rest_end_line), so a placement the waking script makes after its WakeUpPC in the same run is named on it too. The
 * rest's one cause (END_*), its hours, the script that woke the player, the wilderness roll's list, roll and creature,
 * and the placements of the hours. 560 bytes, written only at a rest's start, its end and a placement during it. */
enum{END_FULL,END_LEVELUP,END_WAKEUP,END_WILDERNESS,END_WINDOW,END_NOCLOCK};
static struct {
    int due,kind,sleeping,placed_count;long done,wanted;
    char waker[96],creature[96],list[64],roll[64],placed[256];
} rest_end;
static char rest_waker[96];   /* AW_RestWakeBy's caller while its WakeUpPC runs; "" none */
static int rest_after;        /* a rest's end line or a dbg rest's report due: the one flag a frame tests while no rest runs */
/* WakeUpPC (MWSCRIPT-SMALL-FUNCTIONS-62; OpenMW 0.51 miscextensions.cpp OpWakeUpPC, waitdialog.cpp wakeUp): the hours
 * stop where they are (what they restored is kept; the planned interruption still comes: its line and its creature;
 * no level-up) and the window closes, as it does when it only waits for the choice; 1 when a rest window was there */
int AW_RestWake(void){
    if(modal!=3)return 0;
    if(rest_running)rest_finish(1);else close_modal();
    return 1;
}
/* WakeUpPC from WHO (aw_mwhost.c: the script instance that called it), named on the rest's end line */
int AW_RestWakeBy(const char *who){
    int woke;
    snprintf(rest_waker,sizeof(rest_waker),"%s",who?who:"");
    woke=AW_RestWake();rest_waker[0]=0;
    return woke;
}
int AW_RestWatching(void){return rest_running || rest_end.due;}
void AW_RestPlaced(const char *what,const char *who,const char *verb){
    size_t n=strlen(rest_end.placed);
    if(!rest_running && !rest_end.due)return;
    if(!who){snprintf(rest_end.creature,sizeof(rest_end.creature),"%s",what?what:"?");return;}   /* the roll's creature */
    if(rest_end.placed_count<4 && n+8<sizeof(rest_end.placed))
        snprintf(rest_end.placed+n,sizeof(rest_end.placed)-n,"%s%s by %s from %s",n?", ":"",what?what:"?",
                 verb?verb:"a placement",who);
    rest_end.placed_count++;
}
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (aw_crime.c): 1 = refused to the player in werewolf form, the game's line shown.
 * Declared here and by its maker, not in a header a stage keys. */
int AW_CrimeWerewolfRefuse(const char *what);
/* DBG-REST-73: why the last AW_RestOpen opened nothing, for dbg rest and dbg wait (the window's own line when it showed
 * one, else what stopped it); "" when it opened */
static char rest_refused[200];
static int rest_refuse(const char *why){snprintf(rest_refused,sizeof(rest_refused),"%s",why);return 0;}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77: what refused it by the window's own rule (AW_REST_WATER, AIR, ENEMIES; 0 another
 * reason), so dbg autorest tells the enemies near, which it waits out, from a refusal it cannot */
static int rest_refused_kind;
/* T or a bed: the refusals, then the window in rest or wait mode. BED_REFERENCE: the bed used (0 for T). */
/* The Arena consumes T as a taunt. Only a separate Wait binding, a bed
 * or an explicit command reaches this refusal. No time or modal state changes. */
#ifdef AW_PIT_LINK
extern int AW_PitOwnsInput(void);
static int pit_refuses_time(const char *line){
    if(!AW_PitOwnsInput())return 0;
    AW_UIHeldNotice(line,2.5,2.0);
    if(key_dest==key_console)Con_Printf("%s\n",line);
    return 1;
}
#endif
int AW_RestOpen(unsigned long bed_reference)
{
    edict_t *p;int refusal;long cx,cy;static char id[64];char line[200],enemy[160];const char *region;aw_rest_body_t b;
    rest_refused[0]=0;rest_refused_kind=0;
#ifdef AW_PIT_LINK
    if(pit_refuses_time("Rest is disabled in the Vivec Arena mode."))return rest_refuse("cannot wait or rest in the Arena");
#endif
    if(AW_ArenaActive())return rest_refuse("cannot wait or rest in the Arena");
    if(modal || gallery_active)return rest_refuse("another window is open");
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || cls.state!=ca_connected ||
       (AW_StoryRestricted() && !(AW_StoryMenus()&AW_MENU_REST)) || AW_CharacterActive() || AW_ReaderActive() ||
       p->v.health<=0)   /* rest not unlocked (a script's EnableRest unlocks it, v0.0.63) */
        return rest_refuse("resting is not allowed now (no game running, the character not made, a reader open, the "
                           "player dead, or rest not unlocked by the story yet)");
    if(!AW_ClockEnsure()){Con_Printf("Clock state unavailable.\n");return rest_refuse("Clock state unavailable.");}
    if(daynight_hold){AW_UISubtitle("","Time is held at 12:00 (dbg daynight on).",4);
                      return rest_refuse("Time is held at 12:00 (dbg daynight on).");}
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a bed refuses a werewolf before anything else, and no window opens (OpenMW
     * 0.51 mwscript/guiextensions.cpp OpShowRestMenu asks mechanicsmanagerimp.cpp sleepInBed 927-933 first: the game's
     * sWerewolfRefusal). T alone still opens the window, which then only waits (sWerewolfRestMessage, below) */
    if(bed_reference && AW_CrimeWerewolfRefuse("bed"))return rest_refuse("the werewolf form refuses a bed (sWerewolfRefusal)");
    memset(&rest_read,0,sizeof(rest_read));
    rest_read.kind=AW_HudPlayerCell(&cx,&cy,id,sizeof(id),&region);rest_read.x=cx;rest_read.y=cy;rest_read.id=id;
    rest_read.region=rest_read.kind==1?region:NULL;rest_read.bed=bed_reference;
    rest_read.sign=aw_character.birth>=0 && aw_character.birth<aw_birth_count?aw_births[aw_character.birth].id:"";
    rest_data=rest_load();
    /* the enemies: the one check (AW_RestEnemiesNear above, REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75): a fighter of the
     * player's or an actor who would attack him, within the original's range: the same refusal and line for T, the wait
     * and a bed (canRest, sleepInBed) */
    enemy[0]=0;
    refusal=AW_RestRefusal(p->v.waterlevel>=1,((int)p->v.flags&FL_ONGROUND)!=0,p->v.movetype!=MOVETYPE_WALK,
        AW_RestEnemiesNear(p,enemy,sizeof(enemy))>0,bed_reference!=0);
    if(refusal){
        line[0]=0;
        if(refusal&(AW_REST_WATER|AW_REST_AIR))rest_text("sNotifyMessage1","You can only rest on solid ground.",line,sizeof(line));
        if(refusal&AW_REST_ENEMIES){
            char more[120];rest_text("sNotifyMessage2","You can't rest here enemies are nearby.",more,sizeof(more));
            if(line[0])strncat(line," ",sizeof(line)-strlen(line)-1);
            strncat(line,more,sizeof(line)-strlen(line)-1);
        }
        AW_UISubtitle("",line,5);
        rest_refused_kind=refusal;   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg autorest asks again for enemies only */
        /* the console names who, on its own line (a session's log reads it beside dbg rest's REFUSED line, which keeps
         * the window's line as it was): the nearest fighter of the player's with its distance, else the nearest actor
         * who would attack him with his Fight term and distance */
        if(refusal&AW_REST_ENEMIES)Con_Printf("Rest refused: enemies near: %s\n",enemy);
        return rest_refuse(line);
    }
    rest_bed=bed_reference!=0;
    if(rest_bed){
        if(rest_read.bed_hit){
            /* REST-BED-RENT-GLOBAL-NOT-READ-75: the rent's global is the scripts' (the publican's answer sets
             * rent_balmora_lucky and the rest to 1 in the script machine), read by its name, else a named value of the
             * game state; any value but 0 frees the bed (OpenMW 0.53 isOwned: getGlobalInt non-zero). Before, only the
             * game state was read, so a rented room's bed stayed its owner's */
            int32_t global=0;int rank;
            if(strcmp(rest_read.global,"-") && !AW_MwscriptGlobalNamed(rest_read.global,&global))
                global=AW_StateGet(&aw_state,AW_GLOBAL,rest_read.global);
            rank=strcmp(rest_read.faction,"-")?AW_StandingRank(rest_read.faction):-1;
            if(!AW_RestBedAllowed(rest_read.owner,rest_read.faction,rest_read.bed_rank,global!=0,rank)){
                int owner=strcmp(rest_read.owner,"-")!=0;
                /* v0.0.62 (CRIME-59): the trespass when someone sees it, and only then the refusal (sleepInBed) */
                if(!aw_rest_bed_crime || aw_rest_bed_crime(bed_reference,owner?rest_read.owner:rest_read.faction,!owner)){
                    rest_text("sNotifyMessage64","You can't sleep in someone else's bed!",line,sizeof(line));
                    AW_UISubtitle("",line,5);
                    if(aw_rest_bed_refused)aw_rest_bed_refused(bed_reference,owner?rest_read.owner:rest_read.faction);
                    return rest_refuse(line);
                }
            }
        }
    }
    /* sleeping: a bed, or a cell without the no-sleep flag; the sleep list counts only outdoors and when sleeping.
     * WEREWOLF-TRANSFORM-RULES-PARTIAL-68 (OpenMW 0.51 worldimp.cpp canRest 2306: no sleep in werewolf form;
     * waitdialog.cpp 110 and 297: the window waits with sWerewolfRestMessage). A bed never gets here in the form: its
     * use is refused above (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69) */
    rest_sleeping=rest_bed || (!rest_read.nosleep && !aw_move_werewolf);
    if(!rest_sleeping || rest_read.kind!=1)rest_list[0]=0;
    rest_body(&b);
    rest_until=rest_sleeping?AW_RestUntilHealed(&rest_settings,&b):0;
    date_now(AW_DATE_REST,rest_line[0],sizeof(rest_line[0]));   /* "18 Last Seed (Day 3) 9 a.m." (LORE-DATE-FORMAT-62) */
    if(rest_sleeping)rest_text("sRestMenu3","Rest",rest_line[1],sizeof(rest_line[1]));
    else if(aw_move_werewolf)rest_text("sWerewolfRestMessage","You cannot rest in werewolf form.",rest_line[1],sizeof(rest_line[1]));
    else rest_text("sRestIllegal","Resting here is illegal. You'll need to find a bed.",rest_line[1],sizeof(rest_line[1]));
    rest_text("sRestMenu2","Hours",rest_line[2],sizeof(rest_line[2]));
    rest_text(rest_sleeping?"sRest":"sWait",rest_sleeping?"Rest":"Wait",rest_line[3],sizeof(rest_line[3]));
    rest_text("sUntilHealed","Until Healed",rest_line[4],sizeof(rest_line[4]));
    if(key_dest==key_console)Con_ToggleConsole_f();
    hours=1;open_modal(3);return 1;
}
/* HOURS in rest or wait mode: the wilderness interruption planned, then the hours pass over the frames (AW_RestTick).
 * REST-CUT-TOO-OFTEN-67: the roll is AW_Roll (aw_roll.h: one draw, its top bits), drawn only when a sleep list can cut
 * the rest, as before; the roll and how many of the hours' values cut go to the console at the end (rest_finish), so a
 * run's cut rate is counted from its log. */
static int rest_roll=-1,rest_roll_hours;
static void rest_end_line(void);
static void rest_run(int wanted)
{
    if(rest_running || wanted<1)return;
    rest_roll=rest_sleeping && rest_list[0] && rest_data?AW_Roll(wanted):-1;rest_roll_hours=wanted;
    rest_stop=rest_roll>=0?AW_RestInterruptAt(&rest_settings,wanted,rest_roll):0;
    rest_wanted=wanted;rest_done=0;rest_cut=0;rest_due=0;rest_running=1;
    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the last rest's line first, should it still be due */
    if(rest_end.due)rest_end_line();
    memset(&rest_end,0,sizeof(rest_end));rest_end.sleeping=rest_sleeping;
}
/* "roll R of 0..W-1, a cut below C": C = how many of the W values cut (3 of 12 at fSleepRandMod 0.25) */
static void rest_roll_line(char *out,int size)
{
    int value,cuts=0;
    for(value=0;value<rest_roll_hours;value++)if(AW_RestInterruptAt(&rest_settings,rest_roll_hours,value))cuts++;
    snprintf(out,size,"roll %d of 0..%d, a cut below %d",rest_roll,rest_roll_hours-1,cuts);
}
/* DBG-DBATTACK-67: the open rest window's Enter from code (dbg dbattack): HOURS of rest or wait; 1 when they started */
int AW_RestStart(int count)
{
    if(modal!=3 || rest_running || count<1 || count>24)return 0;
    rest_run(count);
    return rest_running;
}
/* --- dbg rest HOURS / healed [bed REF] and dbg wait HOURS (DBG-REST-73): the rest window's own path, without the window ---
 * T's window opened from code (AW_RestOpen: the same refusals with the window's lines: water or the air, enemies near,
 * someone else's bed, rest not unlocked yet), then its Enter (rest_run: the wilderness interruption's roll; the hours
 * over the frames with GetPCSleep 1 while resting; rest_finish: the restoration by the rules, health and magicka only
 * while sleeping, fatigue in both, the interruption's line and creature, the level-up after a full rest). OpenMW 0.51
 * mwgui/waitdialog.cpp setCanRest: the window rests where the player may sleep and only waits elsewhere, so dbg rest
 * where it offers only Wait (a no-sleep cell, the werewolf form) is refused with the window's own line (sRestIllegal,
 * sWerewolfRestMessage) and changes nothing; dbg wait where it offers Rest waits (fatigue only, no roll, no level-up):
 * a debug intervention the window does not offer, said so in its result. HOURS 1 to 24, the window's own range, or
 * healed: the window's Until Healed, its H key's hours (PLAYTHROUGH-HEALTH-CHECK-REST-77; none with health and magicka
 * full: OK, nothing passed). The
 * numbers before and after, the hours, the frames that saw the sleep, how it ended and the sleep scripts' outcome
 * (aw_rest_debug_scripts, set by aw_mwhost.c) go to the console log one frame after the end, once the scripts a wake
 * ran have finished; the last line says OK or REFUSED, so a scripted run reads it (a refusal stops the run). Nothing is
 * saved: a load or New Game during the hours ends the rest as it ends the window's. */
void (*aw_rest_debug_scripts)(int phase);   /* 0 the rest starts, 1 its report, 2 ended unreported (aw_mwhost.c); NULL none */
static int debug_rest,debug_due,debug_frames,debug_asleep,debug_intervention,debug_level_up;
static int debug_healed;   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: the rest under way is an Until Healed one (dbg rest
                            * healed, dbg autorest): its report says whether the health came to its maximum */
static char debug_end[96];
static void debug_body(char *out,int size)
{
    aw_rest_body_t b;rest_body(&b);
    snprintf(out,size,"health %.0f/%.0f, magicka %.0f/%.0f, fatigue %.0f/%.0f",b.health,b.health_max,b.magicka,
             b.magicka_max,b.fatigue,b.fatigue_max);
}
static int debug_hours(const char *s)
{
    int v=0;
    if(!*s)return -1;
    for(;*s;s++){if(*s<'0' || *s>'9' || v>24)return -1;v=v*10+*s-'0';}
    return v>=1 && v<=24?v:-1;
}
static void debug_start(int sleeping)
{
    const char *name=sleeping?"dbg rest":"dbg wait";int count=0,args=Cmd_Argc(),healed;unsigned long bed=0;
    char before[160],date[80];FILE *f=NULL;int have;
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg rest healed [bed REF], the window's Until Healed (its H key) for HOURS */
    healed=sleeping && args>=2 && !Q_strcasecmp(Cmd_Argv(1),"healed");
    if(!(args==2 || (sleeping && args==4 && !Q_strcasecmp(Cmd_Argv(2),"bed"))) ||
       (!healed && (count=debug_hours(Cmd_Argv(1)))<0)){
        Con_Printf("%s: REFUSED: usage: %s\n",name,sleeping?"dbg rest HOURS (1 to 24) / healed [bed REFERENCE]":
                   "dbg wait HOURS (1 to 24)");
        return;
    }
    if(args==4){
        const char *s=Cmd_Argv(3);
        for(;*s>='0' && *s<='9';s++)bed=bed*10+(unsigned long)(*s-'0');
        if(*s || !bed){Con_Printf("%s: REFUSED: bed %s: a bed's reference number\n",name,Cmd_Argv(3));return;}
    }
    if(debug_rest || rest_running || modal){Con_Printf("%s: REFUSED: a rest, a wait or a window is already up\n",name);return;}
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        Con_Printf("%s: REFUSED: start or load a game first\n",name);return;}
    have=COM_FOpenFile("levelup/rest.txt",&f)>=0 && f;if(f)fclose(f);
    if(!have){Con_Printf("%s: REFUSED: this image has no rest rules (levelup/rest.txt)\n",name);return;}
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): a bed is used as the player uses it, from within the use key's
     * reach (aw_interact.c AW_InteractUseRange; the assisted lane makes no check and says so). Before, from anywhere */
    if(bed){
        char reach[224];
        if(!AW_InteractUseRange(bed,"bed",reach,sizeof(reach))){Con_Printf("%s: REFUSED: %s\n",name,reach);return;}
        Con_Printf("%s reach: %s\n",name,reach);
    }
    debug_body(before,sizeof(before));
    if(!AW_RestOpen(bed)){
        Con_Printf("%s: REFUSED: %s\n",name,rest_refused[0]?rest_refused:"the rest window does not open here");return;}
    if(sleeping && !rest_sleeping){
        char why[160];snprintf(why,sizeof(why),"%s",rest_line[1]);
        close_modal();
        Con_Printf("%s: REFUSED: %s (the window offers only Wait here: dbg wait waits)\n",name,why);return;
    }
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: Until Healed's hours are the window's own (rest_until, AW_RestUntilHealed, which
     * its H key rests); with health and magicka full the window offers no Until Healed, so nothing passes */
    if(healed){
        if(rest_until<1){
            close_modal();
            Con_Printf("%s: OK: nothing to heal: health and magicka are full (the window offers no Until Healed), no hours "
                       "passed; %s\n",name,before);
            return;
        }
        count=rest_until;
    }
    debug_intervention=!sleeping && rest_sleeping;
    if(debug_intervention){   /* a wait: no sleep, so no roll and no level-up; the window's button reads Wait */
        rest_sleeping=0;rest_list[0]=0;rest_text("sWait","Wait",rest_line[3],sizeof(rest_line[3]));
    }
    hours=count;   /* the window's own hour count, as its arrows set it before Enter */
    rest_run(count);
    if(!rest_running){close_modal();Con_Printf("%s: REFUSED: the hours did not start\n",name);return;}
    debug_rest=sleeping?1:2;debug_due=debug_frames=debug_asleep=debug_level_up=0;debug_end[0]=0;rest_after=1;
    debug_healed=healed;   /* its report says whether it healed (the live health), never the hours alone */
    date_now(AW_DATE_REST,date,sizeof(date));
    if(healed)Con_Printf("%s healed: resting %d hour%s until healed (the window's Until Healed)%s from %s; before: %s\n",
                         name,count,count==1?"":"s",bed?" in the bed":"",date,before);
    else Con_Printf("%s %d: %s %d hour%s%s from %s; before: %s\n",name,count,sleeping?"resting":"waiting",count,
                    count==1?"":"s",bed?" in the bed":"",date,before);
    if(aw_rest_debug_scripts)aw_rest_debug_scripts(0);
}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 (aw_rest.h AW_RestHealedBegin): dbg autorest's rest after a fight, the player's own
 * T and its Until Healed: the window opened from code with its refusals and their lines (AW_RestOpen: the water or the
 * air, enemies near, rest not unlocked yet), the H key's hours (rest_until, AW_RestUntilHealed) begun as the H key
 * begins them (rest_run: the wilderness roll planned), then reported as dbg rest reports (debug_report, the frame after
 * the end) under dbg autorest's name. Where the window offers only Wait (a no-sleep cell, the werewolf form) it closes
 * again and nothing passes: no wait stands in for the rest. Nothing is restored here: the hours pass over the frames and
 * rest_finish restores by the rules (AW_RestRestore), as for the window's own Rest. */
/* the last such rest passed all its hours (no cut, no WakeUpPC, not closed by other code). Only the hours: whether it
 * healed is the live health against its maximum, judged by its caller (aw_fight.c; round 2, the review of ec750c5199:
 * an hour at a modified Endurance of 0 restores no health, so all the hours passing proves nothing) */
static int healed_all_hours;
int AW_RestHealedBegin(char *why,int size)
{
    char before[160],date[80],none[2];FILE *f=NULL;int have;
    if(!why || size<1){why=none;size=(int)sizeof(none);}
    why[0]=0;
    if(debug_rest || rest_running || modal){snprintf(why,(size_t)size,"a rest, a wait or a window is already up");
                                            return AW_REST_HEALED_REFUSED;}
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        snprintf(why,(size_t)size,"no game");return AW_REST_HEALED_REFUSED;}
    have=COM_FOpenFile("levelup/rest.txt",&f)>=0 && f;if(f)fclose(f);
    if(!have){snprintf(why,(size_t)size,"this image has no rest rules (levelup/rest.txt)");return AW_REST_HEALED_REFUSED;}
    debug_body(before,sizeof(before));
    if(!AW_RestOpen(0)){
        snprintf(why,(size_t)size,"%s",rest_refused[0]?rest_refused:"the rest window does not open here");
        return rest_refused_kind&AW_REST_ENEMIES?AW_REST_HEALED_ENEMIES:AW_REST_HEALED_REFUSED;
    }
    if(!rest_sleeping){snprintf(why,(size_t)size,"%s",rest_line[1]);close_modal();return AW_REST_HEALED_WAIT_ONLY;}
    if(rest_until<1){
        close_modal();
        snprintf(why,(size_t)size,"health and magicka are full (the window offers no Until Healed)");
        return AW_REST_HEALED_FULL;
    }
    hours=rest_until;   /* the window's own hour count, as its H key sets it */
    rest_run(rest_until);
    if(!rest_running){close_modal();snprintf(why,(size_t)size,"the hours did not start");return AW_REST_HEALED_REFUSED;}
    debug_rest=3;debug_due=debug_frames=debug_asleep=debug_level_up=debug_intervention=0;debug_end[0]=0;rest_after=1;
    healed_all_hours=0;debug_healed=1;
    date_now(AW_DATE_REST,date,sizeof(date));
    Con_Printf("dbg autorest: resting %d hour%s until healed (the rest window's Until Healed) from %s; before: %s\n",
               rest_wanted,rest_wanted==1?"":"s",date,before);
    if(aw_rest_debug_scripts)aw_rest_debug_scripts(0);
    return AW_REST_HEALED_STARTED;
}
int AW_RestHealedBusy(void){return debug_rest==3;}
int AW_RestHealedAllHours(void){return healed_all_hours;}
static void debug_report(void)
{
    static const char *const names[4]={"dbg rest","dbg rest","dbg wait","dbg autorest"};
    const char *name=names[debug_rest>0 && debug_rest<4?debug_rest:0];char after[160],date[80],healed[96];
    aw_rest_body_t b;
    debug_due=0;
    if(!sv.active || !svs.clients || !svs.clients[0].edict){
        if(aw_rest_debug_scripts)aw_rest_debug_scripts(2);
        debug_rest=0;debug_healed=0;return;
    }
    debug_body(after,sizeof(after));date_now(AW_DATE_REST,date,sizeof(date));
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2: an Until Healed rest says whether it healed, by the live health against
     * its maximum, never by its hours */
    healed[0]=0;
    if(debug_healed){
        rest_body(&b);
        /* round 4 (the review of 39d1b79b52): with the level-up box a full rest opened, this line is written before the
         * box's choices, which can raise the maximum: health at its maximum then gives the numbers and no verdict (below
         * it stays NOT healed: a higher maximum leaves him no nearer it). The verdict is dbg autorest's own line once the
         * game has the keys again (aw_fight.c autorest_frame: "dbg autorest: healed: ...", or the rest asked again);
         * after dbg rest healed, the health as it stands once the box is closed */
        if(b.health<b.health_max)
            snprintf(healed,sizeof(healed),"; NOT healed: health %.0f/%.0f, below its maximum",b.health,b.health_max);
        else if(debug_level_up)snprintf(healed,sizeof(healed),"; health %.0f/%.0f before the level-up box's choices: "
                                        "not judged here",b.health,b.health_max);
        else snprintf(healed,sizeof(healed),"; healed: health at its maximum");
    }
    debug_healed=0;
    Con_Printf("%s: after: %s; %s; now %s; %d frame%s, %d of them asleep (GetPCSleep 1)%s%s\n",name,after,debug_end,date,
               debug_frames,debug_frames==1?"":"s",debug_asleep,debug_level_up?"; the level-up box opened":"",healed);
    if(aw_rest_debug_scripts)aw_rest_debug_scripts(1);
    Con_Printf("%s: OK (kind: %s)\n",name,debug_intervention?"debug intervention: a wait where the window offers Rest":
               debug_rest==3?"full gameplay: the rest window's own code and its Until Healed, its clicks skipped":
               "full gameplay: the rest window's own code, its clicks skipped");
    debug_rest=0;
}
/* a dbg rest ended without its report (the game ended or was left during the hours): the sleep scripts' watch ends */
static void debug_abandon(void){
    if(debug_rest && aw_rest_debug_scripts)aw_rest_debug_scripts(2);
    debug_rest=debug_due=debug_healed=0;
}
static void debug_rest_command(void){debug_start(1);}
static void debug_wait_command(void){debug_start(0);}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the rest's one end line (aw_rest.h), the frame after its end, every rest (the
 * window's, dbg rest's, dbg dbattack's): its one cause, what was placed during the hours, the player's place (aw_interact.c
 * AW_InteractPlaceWords, the debug HUD's words). Printed in parts, one console line. */
static void rest_end_line(void)
{
    char place[256];long done=rest_end.done,wanted=rest_end.wanted;const char *s=wanted==1?"":"s";
    rest_end.due=0;
    switch(rest_end.kind){
    case END_WAKEUP:
        Con_Printf("rest: ended: woken by a WakeUpPC from %s after %ld of %ld hour%s",rest_end.waker,done,wanted,s);
        if(rest_end.list[0])Con_Printf("; the planned wilderness interruption came with it: sleep list %s, %s; creature: %s",
                                       rest_end.list,rest_end.roll,rest_end.creature[0]?rest_end.creature:"none placed");
        break;
    case END_WILDERNESS:
        Con_Printf("rest: ended: the wilderness roll after %ld of %ld hour%s: sleep list %s, %s; creature: %s",done,wanted,s,
                   rest_end.list,rest_end.roll,rest_end.creature[0]?rest_end.creature:"none placed");
        break;
    case END_WINDOW:
        Con_Printf("rest: ended: the window closed by other code after %ld of %ld hour%s, not a WakeUpPC",done,wanted,s);
        break;
    case END_LEVELUP:Con_Printf("rest: ended: the level-up box after a full rest of %ld hour%s",wanted,s);break;
    case END_FULL:
        if(rest_end.sleeping)Con_Printf("rest: ended: a full rest of %ld hour%s, no level-up box",wanted,s);
        else Con_Printf("rest: ended: a full wait of %ld hour%s",wanted,s);
        break;
    default:Con_Printf("rest: ended: no clock after %ld of %ld hour%s",done,wanted,s);break;
    }
    if(rest_end.placed_count)
        Con_Printf("; placed during the rest: %s%s",rest_end.placed,rest_end.placed_count>4?" and more":"");
    AW_InteractPlaceWords(place,sizeof(place));
    Con_Printf("; at %s\n",place);
}
/* the game ended or was left while the hours passed: the rest ends there, said at once (no place: no game); a line still
 * due from a rest that ended the frame before is said first */
static void rest_lost(void)
{
    if(rest_end.due)rest_end_line();
    if(rest_running)Con_Printf("rest: ended: the game ended or was left after %ld of %ld hour%s; at no game\n",(long)rest_done,
                               (long)rest_wanted,rest_wanted==1?"":"s");
    rest_running=0;rest_end.due=0;
}
/* the frame after a rest's end: its line, then a dbg rest's report (or its end without one) */
static void rest_after_frame(void)
{
    if(rest_end.due)rest_end_line();
    if(debug_rest){if(debug_due)debug_report();else debug_abandon();}
    rest_after=0;
}
/* Every frame, the world held or not (host.c): the hours this frame's real time is worth, at least one (the clock,
 * recharge and spell effects hour by hour), or, once they are all done, the end. */
void AW_RestTick(void)
{
    int end,n;
    /* DBG-REST-73 (DEBUG-ZERO-COST-DEFAULT-73): while no rest runs, one flag test (rest_after); the rest's end line and
     * a dbg rest's report the frame after the end, or its end without one */
    if(!rest_running){if(rest_after)rest_after_frame();return;}
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        rest_lost();
        if(debug_rest)debug_abandon();
        return;
    }
    if(modal!=3){rest_stop=0;rest_finish(2);return;}   /* the window closed by other code: the hours done count */
    end=rest_stop?rest_stop:rest_wanted;
    if(rest_done>=end){rest_finish(0);return;}
    if(host_frametime>0 && host_frametime<1)rest_due+=host_frametime*REST_HOURS_A_SECOND;
    n=(int)rest_due;
    if(n<1)n=1;
    rest_due-=n;if(rest_due<0)rest_due=0;
    while(n-->0 && rest_done<end){
        if(!AW_ClockAdvance(3600000)){rest_cut=1;rest_stop=0;rest_wanted=rest_done;break;}   /* no clock: it ends here */
        if(timescale.value>0){
            if(aw_magic_frame)aw_magic_frame(3600.0f/timescale.value);
            AW_MwscriptEffectsAdvance(3600.0f/timescale.value);
        }
        rest_done++;
    }
    /* DBG-REST-73: this frame's scripts run with the hours passing; asleep when GetPCSleep reads 1 for them */
    if(debug_rest){debug_frames++;if(AW_RestSleeping())debug_asleep++;}
}
/* The hours done: the stats by the rules, the window closed, then the interruption (planned, or WOKEN with one
 * planned: OpenMW wakeUp runs onWaitingInterrupted), else the line, and the level-up when a full rest ends with it due.
 * WOKEN: 0 the hours done (or no clock), 1 a script's WakeUpPC (AW_RestWake), 2 the window closed by other code */
static void rest_finish(int woken)
{
    int done=rest_done,interrupted=rest_stop && (woken || done==rest_stop),full=!woken && !rest_cut && done==rest_wanted;
    aw_rest_body_t b;char line[160],verb[16];
    rest_running=0;
    clock_fraction=0;
    rest_body(&b);AW_RestRestore(&rest_settings,&b,(float)done,rest_sleeping);rest_store(&b);
    if(modal==3)close_modal();
    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the one cause, its line the next frame (rest_end_line) */
    rest_end.due=1;rest_after=1;rest_end.done=done;rest_end.wanted=rest_wanted;
    rest_end.kind=woken==1?END_WAKEUP:woken?END_WINDOW:interrupted?END_WILDERNESS:full?END_FULL:END_NOCLOCK;
    if(woken==1)snprintf(rest_end.waker,sizeof(rest_end.waker),"%s",rest_waker[0]?rest_waker:"an unnamed caller");
    if(debug_rest){   /* DBG-REST-73: how it ended, reported the next frame */
        debug_due=1;
        if(debug_rest==3)healed_all_hours=full;   /* PLAYTHROUGH-HEALTH-CHECK-REST-77: its hours, not its healing */
        snprintf(debug_end,sizeof(debug_end),woken==1?"woken after %ld of %ld hours (a script's WakeUpPC)":
                 woken?"stopped after %ld of %ld hours (the window closed by other code)":
                 interrupted?"interrupted after %ld of %ld hours (the wilderness roll)":
                 full?"%ld of %ld hours passed":"stopped after %ld of %ld hours (no clock)",(long)done,(long)rest_wanted);
    }
    if(interrupted){
        /* REST-CUT-NO-CREATURE-67: the game's line on screen and in the log, then the region's creature (OpenMW
         * onWaitingInterrupted: messageBox sSleepInterrupt, spawnRandomCreature; aw_mwhost.c rest_creature) */
        char roll[64];
        rest_text("sSleepInterrupt","Your rest has been interrupted.",line,sizeof(line));AW_UISubtitle("",line,5);
        /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the notice to dbg events box, once (NULL while that kind is off) */
        if(aw_event_box)aw_event_box("the engine's rest interruption",line,NULL,0);
        Con_Printf("rest: %s (after %ld of %ld h, sleep list %s)\n",line,(long)done,(long)rest_wanted,
                   rest_list[0]?rest_list:"-");
        rest_roll_line(roll,sizeof(roll));Con_Printf("rest: %s\n",roll);   /* REST-CUT-TOO-OFTEN-67: the roll */
        snprintf(rest_end.list,sizeof(rest_end.list),"%s",rest_list[0]?rest_list:"-");
        snprintf(rest_end.roll,sizeof(rest_end.roll),"%s",roll);
        if(aw_rest_spawn && rest_list[0])aw_rest_spawn(rest_list);
        return;
    }
    if(rest_roll>=0){              /* a rest a sleep list could have cut, and did not: its roll in the log too */
        char roll[64];rest_roll_line(roll,sizeof(roll));
        Con_Printf("rest: %s (%ld of %ld h, sleep list %s; %s)\n",woken?"woken, no cut planned":"not interrupted",
                   (long)done,(long)rest_roll_hours,rest_list,roll);
    }
    if(woken)return;               /* stopWaiting: the script that woke the player says why */
    {char date[80];
    date_now(AW_DATE_REST,date,sizeof(date));
    rest_text(rest_sleeping?"sRest":"sWait",rest_sleeping?"Rest":"Wait",verb,sizeof(verb));
    snprintf(line,sizeof(line),"%s: %ld h. %s",verb,(long)done,date);}
    AW_UISubtitle("",line,5);
    /* only a full rest opens a due level-up (OpenMW WaitDialog::onWaitingFinished) */
    if(rest_sleeping && full){int up=AW_LevelupRested();if(debug_rest)debug_level_up=up;if(up)rest_end.kind=END_LEVELUP;}
}
/* CRIME-59: the jail's days as a rest (OpenMW jailscreen.cpp onJailFinished: rest(days x 24, true) and the time) */
void AW_RestPass(int many,int sleeping)
{
    int done;aw_rest_body_t b;
    if(many<=0 || !sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict || !AW_ClockEnsure())return;
    memset(&rest_read,0,sizeof(rest_read));
    rest_read.sign=aw_character.birth>=0 && aw_character.birth<aw_birth_count?aw_births[aw_character.birth].id:"";
    rest_data=rest_load();
    for(done=0;done<many;done++){
        if(!AW_ClockAdvance(3600000))break;
        if(timescale.value>0){
            if(aw_magic_frame)aw_magic_frame(3600.0f/timescale.value);
            AW_MwscriptEffectsAdvance(3600.0f/timescale.value);
        }
    }
    clock_fraction=0;
    if(rest_data){rest_body(&b);AW_RestRestore(&rest_settings,&b,(float)done,sleeping);rest_store(&b);}
}
static void wait_open(void) {
#ifdef AW_PIT_LINK
    if(pit_refuses_time("Waiting is disabled in the Vivec Arena mode."))return;
#endif
    if(modal || gallery_active || key_dest!=key_game || AW_ArenaActive())return;
    /* a script's DisablePlayerControls: the T key does nothing (OpenMW ActionManager::rest); a bed's ShowRestMenu
     * from a script is not this key and still opens */
    if(!AW_ControlAllowed(AW_CONTROL_PLAYER))return;
    /* the rest and wait rules when the image has their data (REST-WAIT-59); else the earlier wait-only window below */
    {FILE *f=NULL;int have=COM_FOpenFile("levelup/rest.txt",&f)>=0 && f;if(f)fclose(f);if(have){AW_RestOpen(0);return;}}
    /* WAIT-DURING-COMBAT-36, REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: no waiting with enemies near, the one check */
    if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){enemies_notice();return;}
    if(!allowed()){AW_UISubtitle("","Wait after registration, on dry ground, when no one is speaking.",5);return;}
    if(!AW_ClockEnsure()){Con_Printf("Clock state unavailable.\n");return;}
    if(daynight_hold){AW_UISubtitle("","Time is held at 12:00 (dbg daynight on).",4);return;}
    hours=1;open_modal(1);
}
static void quick_help(void){if(!modal && key_dest==key_game){help_page=0;open_modal(2);}}
static int named_minutes(char *s) {
    static const char *names[]={"morning","night","midday","day","evening","sunset","sunrise","dusk","dawn"};
    /* Convenient distinct snapshots, not nine original game rules. Sunrise/sunset
     * are source anchors; dawn is the sky pre-sunrise start (05:30). */
    static const int values[]={540,0,720,840,1020,1080,360,1140,330};
    int i;for(i=0;i<9;i++)if(!Q_strcasecmp(s,(char *)names[i]))return values[i];
    return -1;
}
static void report_time(void) {
    int y,m,d,h,n;char lore[80],number[24];AW_ClockDate(&y,&m,&d,&h,&n);
    date_now(AW_DATE_LORE,lore,sizeof(lore));date_now(AW_DATE_NUMERIC,number,sizeof(number));
    Con_Printf("Time %02ld:%02ld, %s (%s, day/month/year)\n",(long)h,(long)n,lore,number);
    if(daynight_hold)Con_Printf("Day/night off: held at 12:00 (dbg daynight on resumes).\n");
}
/* Exact debug input: four decimal digits, HH 00..23 and MM 00..59.
 * Invalid input never touches state; legacy evening/sunset hour aliases stay compatible. */
static void set_time(void) {
    char *s=Cmd_Argv(1);int hour,minute=0,i,named;
    if(!sv.active){Con_Printf("Start the local game first.\n");return;}
    if(Cmd_Argc()==1){report_time();return;} /* dbg time: what time is it */
    /* dbg date (LORE-DATE-FORMAT-62): the date in every form of the shared layout and the time */
    if(Cmd_Argc()==2 && !Q_strcasecmp(s,"date")){
        char text[80];int form;static const char *const names[]={"journal","rest/wait","saved game","lore","day/month/year"};
        report_time();
        for(form=AW_DATE_JOURNAL;form<=AW_DATE_NUMERIC;form++){date_now(form,text,sizeof(text));Con_Printf("  %-15s %s\n",names[form],text);}
        return;
    }
    if(Cmd_Argc()!=2)goto invalid;
    if(held())return;
    named=named_minutes(s);
    if(named>=0){hour=named/60;minute=named%60;}
    else{
        if(strlen(s)!=4)goto invalid;
        for(i=0;i<4;i++)if(s[i]<'0' || s[i]>'9')goto invalid;
        hour=(s[0]-'0')*10+s[1]-'0';minute=(s[2]-'0')*10+s[3]-'0';
        if(hour>23 || minute>59)goto invalid;
    }
    if(!AW_ClockSetTime(hour,minute)){Con_Printf("Clock state unavailable.\n");return;}
    clock_fraction=0;AW_DebugUse(AW_DEBUG_USE_TIME);report_time();return;   /* SAVE-ANCESTRY-75: the debug-use mark */
invalid:
    Con_Printf("Usage: dbg time [HHMM 0000..2359 or a named time]\n");
}
static void timeofday(void) {
    char *s=Cmd_Argv(1),*end;double hour;
    if(!sv.active){Con_Printf("Start the local game first.\n");return;}
    if(Cmd_Argc()==2){
        if(held())return;
        hour=named_minutes(s)/60.0;
        if(!Q_strcasecmp(s,"evening"))hour=18; /* legacy debug aliases */
        else if(!Q_strcasecmp(s,"sunset"))hour=19;
        else if(hour<0){hour=Q_strtod(s,&end);if(!*s || *end)hour=-1;}
        if(!AW_ClockSetHour(hour)){Con_Printf("dbg timeofday 0..23.999 / morning night midday day evening sunset sunrise dusk dawn\n");return;}
        clock_fraction=0;AW_DebugUse(AW_DEBUG_USE_TIME);   /* SAVE-ANCESTRY-75: the debug-use mark */
    }else if(Cmd_Argc()!=1){Con_Printf("Usage: dbg timeofday [hour or named time]\n");return;}
    report_time();
}
/* dbg daynight [on/off]: off holds 12:00 (see hold_clock), on resumes the
 * normal cycle from the current time, no argument reports the state. */
static void daynight_command(void) {
    char *s=Cmd_Argv(1);int on=-1;
    if(Cmd_Argc()==2){
        if(!Q_strcasecmp(s,"on") || !Q_strcasecmp(s,"true") || !strcmp(s,"1"))on=1;
        else if(!Q_strcasecmp(s,"off") || !Q_strcasecmp(s,"false") || !strcmp(s,"0"))on=0;
    }
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && on<0)){
        Con_Printf("Usage: dbg daynight [on/off] (off holds the clock at 12:00, on resumes)\n");return;
    }
    if(Cmd_Argc()==1)on=daynight_hold?1:0;   /* DBG-SUPERSPEED-62: bare turns it the other way */
    if(on==0){
        /* Everything shows midday at once: stop the hour stepper and the
         * previews that would otherwise still show another time. */
        daynight_hold=1;cycle_steps=0;gallery_stop();light_time=0;
        AW_DebugUse(AW_DEBUG_USE_TIME);   /* SAVE-ANCESTRY-75: the debug-use mark: the clock held */
        if(sv.active)hold_clock();
    }else if(on==1 && daynight_hold){daynight_hold=0;clock_fraction=0;}
    if(daynight_hold)Con_Printf("Day/night off: clock held at 12:00%s.\n",sv.active?"":" once a game runs");
    else Con_Printf("Day/night on: %s.\n",daynightcycle.value>0?"the clock runs from the current time":
        "the clock is stopped by dbg daynightcycle off");
}
void AW_WaitInit(void){
    Cvar_RegisterVariable(&timescale);Cvar_RegisterVariable(&daynightcycle);Cmd_AddCommand("aw_wait",wait_open);
    Cmd_AddCommand("aw_quick_help",quick_help);Cmd_AddCommand("aw_timeofday",timeofday);
    Cmd_AddCommand("aw_set_time",set_time);
    Cmd_AddCommand("aw_daycycle_gallery",daycycle_gallery);
    Cmd_AddCommand("aw_nightgallery",night_gallery);
    Cmd_AddCommand("aw_24hrcycle",cycle_command);
    Cmd_AddCommand("aw_lightgallery",light_gallery_command);
    Cmd_AddCommand("aw_daynight_set",daynight_command);
    Cmd_AddCommand("aw_rest_hours",debug_rest_command);   /* dbg rest (DBG-REST-73) */
    Cmd_AddCommand("aw_wait_hours",debug_wait_command);   /* dbg wait */
}
void AW_WaitTick(void) {
    double delta;int whole;
    /* daynight_hold is kept here on purpose: it outlives the map change. */
    if(!sv.active){
        rest_lost();modal=0;clock_fraction=0;gallery_stop();cycle_steps=0;light_active=0;
        if(debug_rest)debug_abandon();   /* DBG-REST-73: a dbg rest's report dies with its game */
        return;
    }
    if(!date_names_read)AW_DateNamesEnsure();   /* once a session, the first game's arrival: the journal's month names */
    if(daynight_hold)hold_clock();
    (void)AW_DayGalleryClock(0);
    if(cycle_steps){
        if(cls.state!=ca_connected || AW_IntroUse()){cycle_stop(NULL);return;}
        if(modal || sv.paused || key_dest!=key_game)return;
        if(host_frametime>0 && host_frametime<1)cycle_elapsed+=host_frametime;
        if(cycle_elapsed>=cycle_hold){
            cycle_elapsed-=cycle_hold;
            if(!AW_ClockAdvance(3600000)){cycle_stop("24 h cycle stopped: clock unavailable.");return;}
            if(--cycle_steps)cycle_label();
            else {cycle_steps=1;cycle_stop("24 h cycle finished.");}
        }
        return;
    }
    if(gallery_active){
        if(sv.paused || key_dest!=key_game || modal)return;
        if(host_frametime>0 && host_frametime<1)gallery_elapsed+=host_frametime;
        if(gallery_elapsed>=8){
            gallery_elapsed-=8;
            if(++gallery_step>=(gallery_night?4:8)){gallery_stop();AW_UISubtitle("","Sky gallery finished; real game time restored.",4);}
            else gallery_label();
        }
        return;
    }
    if(modal || sv.paused || key_dest!=key_game || cls.state!=ca_connected ||
       AW_IntroUse() || AW_ReaderActive() || !(daynightcycle.value>0) || daynight_hold)return;
    delta=host_frametime*timescale.value*1000;
    if(delta>0 && delta<=86400000){
        delta+=clock_fraction;whole=(int)delta;
        if(AW_ClockAdvance(whole))clock_fraction=delta-whole;
    }
}
int AW_WaitKey(int key) {
    char line[96];
    if(cycle_steps && key_dest==key_game && key==K_ESCAPE){cycle_stop("24 h cycle stopped.");return 1;}
    if(light_active && key_dest==key_game){
        if(key==K_ESCAPE){light_active=0;AW_UISubtitle("","Light gallery closed; real time shown.",3);return 1;}
        if(key==K_UPARROW){light_row=(light_row+LIGHT_ROWS-1)%LIGHT_ROWS;return 1;}
        if(key==K_DOWNARROW){light_row=(light_row+1)%LIGHT_ROWS;return 1;}
        if(key==K_LEFTARROW || key==K_RIGHTARROW){light_change(key==K_RIGHTARROW?1:-1);return 1;}
    }
    if(gallery_active && key_dest==key_game && key==K_ESCAPE){
        gallery_stop();AW_UISubtitle("","Sky gallery off; real game time restored.",4);return 1;
    }
    if(!modal){
        /* Help remains reachable during text entry without stealing printable
         * name characters or hard-wiring a key that the player has rebound. */
        if(key_dest==key_game && key>=128 && key<256 && keybindings[key] &&
           !strcmp(keybindings[key],"aw_quick_help")){quick_help();return 1;}
        return 0;
    }
    if(modal==3 && rest_running)return 1;   /* the hours are passing: no key stops them (OpenMW WaitDialog::exit) */
    if(key_dest!=key_menu){modal=0;return 0;}
    if(key==K_ESCAPE || (modal==2 && (key==K_ENTER || key==K_F1))){close_modal();return 1;}
    if(modal==3){   /* rest or wait: 1 to 24 hours, Until Healed in rest mode */
        if(key==K_LEFTARROW || key==K_DOWNARROW || key=='a' || key=='s'){if(hours>1)hours--;}
        if(key==K_RIGHTARROW || key==K_UPARROW || key=='d' || key=='w'){if(hours<24)hours++;}
        if((key=='h' || key=='H') && rest_until>0){rest_run(rest_until);return 1;}
        if(key==K_ENTER)rest_run(hours);
        return 1;
    }
    if(modal==2){
        help_layout_t layout;help_layout(&layout);
        if(key==K_LEFTARROW || key==K_RIGHTARROW || key==K_PGDN || key==K_PGUP || key==K_TAB)help_page=(help_page+(key==K_LEFTARROW || key==K_PGUP?-1:1)+layout.pages)%layout.pages;
        return 1;
    }
    if(key==K_LEFTARROW || key==K_DOWNARROW || key=='a' || key=='s'){if(hours>1)hours--;}
    if(key==K_RIGHTARROW || key==K_UPARROW || key=='d' || key=='w'){if(hours<24)hours++;}
    if(key==K_ENTER){
        if(!allowed() || daynight_hold || AW_RestEnemiesNear(svs.clients[0].edict,NULL,0)>0){close_modal();return 1;}
        if(!AW_ClockAdvance(hours*3600000)){close_modal();AW_UISubtitle("","Could not advance the clock.",4);return 1;}
        /* Waiting recharges enchanted items by the game hours over the time scale
         * (OpenMW World::advanceTime, not incremental). */
        if(timescale.value>0 && aw_magic_frame)aw_magic_frame(hours*3600.0f/timescale.value);
        clock_fraction=0;
        {char date[80];date_now(AW_DATE_REST,date,sizeof(date));close_modal();
        snprintf(line,sizeof(line),"Waited %ld hour%s. %.60s",(long)hours,hours==1?"":"s",date);}
        AW_UISubtitle("",line,5);
    }
    return 1;
}
int AW_WaitDraw(void) {
    char line[96];
    if(!modal || key_dest!=key_menu)return 0;
    if(modal==3){
        AW_UIBox(18,24,284,152);AW_UISmallBegin();
        AW_UITextBox(26,32,268,20,rest_line[1],-1);
        AW_UITextBox(26,57,268,20,rest_line[0],-1);
        if(rest_running)snprintf(line,sizeof(line),"%ld / %ld %.40s",(long)rest_done,(long)rest_wanted,
                                 rest_line[2]);   /* the hours passing (OpenMW's progress bar) */
        else snprintf(line,sizeof(line),"%ld %.40s",(long)hours,rest_line[2]);
        AW_UITextBox(26,85,268,22,line,-1);
        AW_UITextBox(26,116,268,20,"Arrows / A D: 1 to 24 hours",-1);
        if(rest_until>0)snprintf(line,sizeof(line),"Enter: %.15s  H: %.31s  Esc",rest_line[3],rest_line[4]);
        else snprintf(line,sizeof(line),"Enter: %.15s   Esc: cancel",rest_line[3]);
        AW_UITextBox(26,143,268,20,line,-1);
        AW_UISmallEnd();scr_copyeverything=1;return 1;
    }
    if(modal==1){
        AW_UIBox(18,24,284,152);AW_UISmallBegin();
        AW_UITextBox(26,32,268,20,"Wait",-1);
        date_now(AW_DATE_REST,line,sizeof(line));
        AW_UITextBox(26,57,268,20,line,-1);
        sprintf(line,"Wait for %ld hour%s",(long)hours,hours==1?"":"s");AW_UITextBox(26,85,268,22,line,-1);
        AW_UITextBox(26,116,268,20,"Arrows / A D: 1 to 24 hours",-1);
        AW_UITextBox(26,143,268,20,"Enter: wait   Esc: cancel",-1);
    }else{
        int i,k,x,row=0,skip,ch=AW_ConsoleCharHeight();const char *action,*keyname;
        help_layout_t layout;help_layout(&layout);skip=help_page*layout.rows*layout.columns;
        AW_UIBox(2,2,vid.width-4,vid.height-4);
        if(!AW_UILogo((vid.width-200)/2,6))AW_UITextBox(10,6,vid.width-20,36,"AmiWind",-1);
        sprintf(line,"Current keys - page %ld/%ld",(long)help_page+1,(long)layout.pages);help_text(12,48,vid.width-12,line);
        for(k=0;k<256+HELP_FIXED_COUNT && row<layout.rows*layout.columns;k++){
            if(k<256 && !help_bound(k))continue;
            if(skip){skip--;continue;}
            if(k<256){
                keyname=Key_KeynumToString(k);action=keybindings[k];
                for(i=0;i<HELP_COUNT;i++)if(!strcmp(action,help_bindings[i].command)){action=help_bindings[i].action;break;}
            }else{keyname=help_fixed[k-256].key;action=help_fixed[k-256].action;}
            snprintf(line,sizeof(line),"%s: %s",keyname,action);
            x=12+(row/layout.rows)*(layout.column_width+12);
            help_text(x,HELP_TOP+(row%layout.rows)*(ch+3),x+layout.column_width,line);row++;
        }
        help_text(12,vid.height-35,vid.width-12,"F10 / `: console (Shift: full)");
        help_text(12,vid.height-20,vid.width-12,"Arrows: page  Enter/Esc: return");
        scr_copyeverything=1;return 1;
    }
    AW_UISmallEnd();scr_copyeverything=1;return 1;
}
