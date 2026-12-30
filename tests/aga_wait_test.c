/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_story.h"
#include "aw_clock.h"
#include "aw_sky.h"
#include "aw_character.h"
#include "aw_move.h"
#include "aw_rest.h"
#include <assert.h>
#include <stdarg.h>
viddef_t vid;
static int glyph_width=8,glyph_height=8,capture_help;
static char help_glyphs[480][640];
int AW_ConsoleCharWidth(void){return glyph_width;}int AW_ConsoleCharHeight(void){return glyph_height;}
void AW_ConsoleCharacter(int x,int y,int c){
    assert(x>=0 && y>=0 && x+glyph_width<=vid.width && y+glyph_height<=vid.height);
    if(capture_help){assert(x<640 && y<480);help_glyphs[y][x]=(char)c;}
}
char *Key_KeynumToString(int k){static char name[16];snprintf(name,sizeof(name),"KEY%03d",k);return name;}
int AW_UILogo(int x,int y){assert(x>=0 && y>=0 && x+200<=vid.width && y+40<=vid.height);return 1;}
client_state_t cl;refdef_t r_refdef;
static model_t world;static vec3_t seen_origin,seen_angles;
void R_RenderView(void){memcpy(seen_origin,r_refdef.vieworg,sizeof seen_origin);memcpy(seen_angles,r_refdef.viewangles,sizeof seen_angles);}
#ifdef AW_PIT_LINK
static int linked_pit;
static const char *pit_notice;
int AW_PitOwnsInput(void){return linked_pit;}
void AW_UIHeldNotice(const char *text,double duration,double hold){
    assert(duration>=hold && hold>0);pit_notice=text;
}
#endif
static int in_arena;
int AW_ArenaActive(void){return in_arena;}
client_static_t cls;server_t sv;server_static_t svs;keydest_t key_dest=key_game;
double host_frametime=1;char *keybindings[256];int scr_copyeverything;
static void (*open_wait)(void),(*help)(void),(*settime)(void),(*setexact)(void),(*gallery)(void),(*nightgallery)(void),(*hourcycle)(void),(*lightgallery)(void),(*daynight)(void);static edict_t player;static client_t client;
static int restricted,speech,interior,argc=1;static char *arg="";static cvar_t *scale,*cycle;
int AW_Interior(void){return interior;}
void Con_ToggleConsole_f(void){key_dest=key_game;}
int AW_CharacterActive(void){return 0;}int AW_ReaderActive(void){return 0;}int AW_IntroUse(void){return restricted;}
int AW_StoryRestricted(void){return restricted;}double AW_SpeechRemaining(void){return speech;}
static int story_menus;int AW_StoryMenus(void){return story_menus;}   /* EnableRest (v0.0.63): AW_MENU_REST */
static char subtitle[256];
/* WAIT-DURING-COMBAT-36: the refusal text written by the builder; IN_COMBAT and HOSTILES (below) each put a fighter of
 * the player's FIGHTER_DISTANCE original units away (aw_combat.c AW_CombatPlayerFighter), which the rest's one enemies
 * check reads (REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75, aw_wait.c AW_RestEnemiesNear) */
static int in_combat,settings_text;
/* REST-WAIT-59: the rest data (tools/prepare_levelup.py rest_text's form) and the engine around the T window */
static int rest_data;
static const char rest_file[]="AWRS1\nset fRestMagicMult 0.15\nset fEndFatigueMult 0.04\nset fFatigueReturnBase 2.5\n"
    "set fFatigueReturnMult 0.02\nset fSleepRandMod 0.25\nset fSleepRestMod 0.3\nset fEncumbranceStrMult 5\n"
    "text sNotifyMessage1 Test: solid ground.\ntext sNotifyMessage2 Test: enemies.\ntext sNotifyMessage64 Test: not your bed.\n"
    "text sRestIllegal Test: illegal here.\ntext sRestMenu3 Test: rest.\ntext sRest Rest\ntext sWait Wait\n"
    "text sSleepInterrupt Test: interrupted.\nstunted wombburned\nsleepregion ex_test_sleep Test Region\n"
    "nosleep -2 -9\nnosleepi seyda neen, census and excise office\n"
    "bed 100 -2|-|-|draren thiralas\nbed 101 -2|-|rent_test|arrille\nbed 102 2|fighters guild|-|-\n"
    "bed 103 -2|-|Rent_Balmora_Lucky|benunius agrudilius\n";
/* REST-BED-RENT-GLOBAL-NOT-READ-75: the scripts' globals (aw_mwhost.c in the engine): rent_balmora_lucky, the one the
 * publican's answer sets, at SCRIPT_RENT; no other */
static int32_t script_rent;
int AW_MwscriptGlobalNamed(const char *name,int32_t *value){
    if(strcasecmp(name,"rent_balmora_lucky"))return 0;
    *value=script_rent;return 1;
}
static int cell_kind=1;static long cell_x=5,cell_y=5;static const char *cell_region="Quiet Region",*cell_id="";
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    *x=cell_x;*y=cell_y;*region=cell_kind==1?cell_region:NULL;snprintf(id,size,"%s",cell_id);return cell_kind;}
static int hostiles,level_ups,player_rank=-1;static float fatigue=10,effect_seconds;
static float fighter_distance=1000;static int fighter_water;
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference){
    if(n<0 || n>=in_combat+hostiles)return NULL;
    *distance=fighter_distance;*pure_water=fighter_water;*reference=299040;return "an actor";
}
float AW_CombatPlayerFatigue(float *maximum){if(maximum)*maximum=200;return fatigue;}
void AW_MovePlayerInputs(aw_move_inputs_t *in){memset(in,0,sizeof(*in));in->strength=50;in->carried=0;}
int aw_move_werewolf;   /* aw_move.c: the player's werewolf form (WEREWOLF-TRANSFORM-RULES-PARTIAL-68) */
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a stand-in for the werewolf form's refusal (aw_crime.c AW_CrimeWerewolfRefuse) */
static int were_refused;
int AW_CrimeWerewolfRefuse(const char *what){
    if(!aw_move_werewolf)return 0;
    assert(!strcmp(what,"bed"));were_refused++;return 1;
}
int AW_StandingRank(const char *faction){(void)faction;return player_rank;}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): a stand-in for the use key's reach of a bed (aw_interact.c
 * AW_InteractUseRange; its words and verdict are aw_interact_rules.c AW_InteractRangeWords, tests/aga_goto_test.c): bed
 * 999 past it, every other bed within it; the beds asked, counted */
static unsigned long range_asked;static int range_asks;
int AW_InteractUseRange(unsigned long reference,const char *what,char *words,int size){
    assert(!strcmp(what,"bed"));range_asked=reference;range_asks++;
    if(reference==999){
        snprintf(words,size,"the bed 999 is 312.4 from the eye, past the use reach 48.0: walk to it first (dbg goto ref "
                 "999 walk)");
        return 0;
    }
    snprintf(words,size,"the bed %lu is 30.6 from the eye, within the use reach 48.0",reference);return 1;
}
static int level_up_none;   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: a full rest with no level-up due */
int AW_LevelupRested(void){level_ups++;return !level_up_none;}
void AW_MwscriptEffectsAdvance(float seconds){effect_seconds+=seconds;}
aw_character_t aw_character;aw_birth_t aw_births[16];int aw_birth_count;
int COM_FOpenFile(char *path,FILE **file){
    *file=NULL;
    if(!strcmp(path,"levelup/rest.txt")){
        if(!rest_data)return -1;
        *file=tmpfile();assert(*file);fputs(rest_file,*file);rewind(*file);return (int)strlen(rest_file);
    }
    if(strcmp(path,"view/settings.txt") || !settings_text)return -1;
    *file=tmpfile();assert(*file);fputs("AWVS1\nfVanityDelay 30\nsNotifyMessage2 Test: enemies near.\n",*file);rewind(*file);
    return 60;
}
void IN_AWClearButtons(void){}void AW_UISubtitle(const char *a,const char *b,double d){snprintf(subtitle,sizeof subtitle,"%s",b);}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the player's place as the debug HUD words it (aw_interact.c in the engine) and
 * dbg events box's hook (aw_msgbox.c): the rest's interruption notice, recorded */
#define PLACE_WORDS "map ex_test, Exterior, cell 5,5 (Test Region), local 1 2 3, global 4 5 6, facing N 000 P:0"
int AW_InteractPlaceWords(char *out,int size){
    if(!sv.active){snprintf(out,size,"no game");return 0;}
    snprintf(out,size,"%s",PLACE_WORDS);return 1;
}
void (*aw_event_box)(const char *who,const char *text,const char *const *buttons,int count);
static int box_notices;static char box_who[96],box_text[96];
static void box_seen(const char *who,const char *text,const char *const *buttons,int count){
    assert(!buttons && !count);box_notices++;
    snprintf(box_who,sizeof(box_who),"%s",who);snprintf(box_text,sizeof(box_text),"%s",text);
}
/* the console's lines since con_clear (DBG-REST-73 reads its result lines); a full buffer starts again */
static char con_log[8192];static size_t con_len;
static void con_clear(void){con_len=0;con_log[0]=0;}
void Con_Printf(char *s,...){
    char line[512];va_list a;size_t n;
    va_start(a,s);vsnprintf(line,sizeof line,s,a);va_end(a);
    n=strlen(line);if(con_len+n>=sizeof con_log)con_clear();
    memcpy(con_log+con_len,line,n+1);con_len+=n;
}void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_timescale"))scale=c;else if(!strcmp(c->name,"aw_daynightcycle"))cycle=c;else assert(0);}
static void (*rest_hours)(void),(*wait_hours)(void);   /* dbg rest, dbg wait (DBG-REST-73) */
void Cmd_AddCommand(char *n,void(*f)(void)){if(!strcmp(n,"aw_rest_hours"))rest_hours=f;else if(!strcmp(n,"aw_wait_hours"))wait_hours=f;else if(!strcmp(n,"aw_wait"))open_wait=f;else if(!strcmp(n,"aw_quick_help"))help=f;else if(!strcmp(n,"aw_timeofday"))settime=f;else if(!strcmp(n,"aw_set_time"))setexact=f;else if(!strcmp(n,"aw_daycycle_gallery"))gallery=f;else if(!strcmp(n,"aw_nightgallery"))nightgallery=f;else if(!strcmp(n,"aw_24hrcycle"))hourcycle=f;else if(!strcmp(n,"aw_lightgallery"))lightgallery=f;else if(!strcmp(n,"aw_daynight_set"))daynight=f;}
/* Light gallery controls (aw_wait.c): renderer switches and cvars by name. */
int r_lamps=1;static int cache_flushes;void D_FlushCaches(void){cache_flushes++;}
static cvar_t night_light_var={"aw_night_light","0"},emissive_var={"aw_emissive","1"};
cvar_t *Cvar_FindVar(char *n){if(!strcmp(n,"aw_night_light"))return &night_light_var;if(!strcmp(n,"aw_emissive"))return &emissive_var;return NULL;}
void Cvar_SetValue(char *n,float v){cvar_t *c=Cvar_FindVar(n);if(c)c->value=v;}
void Cvar_Set(char *n,char *v){(void)n;(void)v;}
static const char *argv_words[8];   /* a word per place when set (DBG-REST-73), else arg for every place */
int Cmd_Argc(void){return argc;}char *Cmd_Argv(int i){return i>0 && i<8 && argv_words[i]?(char *)argv_words[i]:arg;}int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void AW_UIBox(int x,int y,int w,int h){assert(x>=0 && y>=0 && x+w<=vid.width && y+h<=vid.height);}
void AW_UISmallBegin(void){}void AW_UISmallEnd(void){}
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){assert(x>=0 && y>=0 && x+w<=vid.width && y+h<=vid.height);}
static void date(int year,int month,int day,int hour,int minute){int y,m,d,h,n;AW_ClockDate(&y,&m,&d,&h,&n);assert(y==year && m==month && d==day && h==hour && n==minute);}
static void help_draw(void){
    memset(help_glyphs,0,sizeof help_glyphs);capture_help=1;
    assert(AW_WaitDraw());capture_help=0;
}
static const char *help_line(int x,int y){
    static char text[161];int n=0;
    while(x<vid.width && n<160 && help_glyphs[y][x]){text[n++]=help_glyphs[y][x];x+=glyph_width;}
    text[n]=0;return text;
}
static void help_paging(void){
    aw_state_t before=aw_state;int i,x,y;char long_command[120];
    memset(keybindings,0,sizeof keybindings);
    for(i=32;i<67;i++)keybindings[i]="+jump";
    keybindings[32]="+aw_pov";
    help();assert(key_dest==key_menu);help_draw();
    /* Normal glyphs: eight rows, all 35 bindings and six fixed shortcuts. */
    assert(!strcmp(help_line(12,48),"Current keys - page 1/6"));
    assert(!strcmp(help_line(12,66),"KEY032: POV / hold to orbit"));
    assert(!strcmp(help_line(12,143),"KEY039: Jump"));
    assert(AW_WaitKey(K_LEFTARROW));help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 6/6"));
    assert(!strcmp(help_line(12,66),"Ctrl+H: Debug HUD (photo mode)"));
    /* A font change reduces page count; drawing clamps the old last page. */
    glyph_width=4;glyph_height=6;help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 3/3"));
    assert(!strcmp(help_line(12,66),"Ctrl+H: Debug HUD (photo mode)"));
    assert(AW_WaitKey(K_TAB));help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 1/3"));
    assert(!strcmp(help_line(12,147),"KEY041: Jump"));
    assert(!strcmp(help_line(166,66),"KEY042: Jump"));
    assert(!strcmp(help_line(166,147),"KEY051: Jump"));
    assert(!strcmp(help_line(12,165),"F10 / `: console (Shift: full)"));
    /* Unknown custom commands remain visible, bounded to their own column. */
    memset(long_command,'x',sizeof long_command-1);long_command[sizeof long_command-1]=0;
    keybindings[32]=long_command;help_draw();
    assert(strlen(help_line(12,66))==35 && !strcmp(help_line(12,66)+32,"..."));
    for(y=66;y<155;y++)for(x=154;x<166;x++)assert(!help_glyphs[y][x]);
    assert(!strcmp(help_line(166,66),"KEY042: Jump"));
    assert(AW_WaitKey(K_PGDN));
    help_draw();
    assert(!strcmp(help_line(12,66),"KEY052: Jump"));
    assert(!strcmp(help_line(166,102),"KEY066: Jump"));
    assert(!strcmp(help_line(166,111),"Esc: Pause / back"));
    assert(!strcmp(help_line(166,147),"Ctrl+F: Fog (photo mode)"));
    memset(keybindings,0,sizeof keybindings);keybindings[250]="aw_torch";keybindings[251]="custom_command";
    help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 1/1"));
    assert(!strcmp(help_line(12,66),"KEY250: Toggle torch"));
    assert(!strcmp(help_line(12,75),"KEY251: custom_command"));
    memset(keybindings,0,sizeof keybindings);
    /* Unbindall cannot remove fixed controls; contradictory saved bindings
     * must not advertise actions that the input handlers never execute. */
    keybindings[K_ESCAPE]="unreachable";keybindings[K_F10]="unreachable";keybindings['`']="unreachable";
    help_draw();
    assert(!strcmp(help_line(12,66),"Esc: Pause / back"));
    assert(!strcmp(help_line(12,75),"Alt+V: Draw distance"));
    assert(!strcmp(help_line(12,84),"Shift+F5: Previous music"));
    assert(!strcmp(help_line(12,93),"Shift+F6: Next music"));
    assert(!strcmp(help_line(12,102),"Ctrl+F: Fog (photo mode)"));
    assert(!strcmp(help_line(12,111),"Ctrl+H: Debug HUD (photo mode)"));
    assert(AW_WaitKey(K_PGUP) && AW_WaitKey(K_PGDN));help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 1/1"));
    /* Navigation also clamps after a binding change, before the next draw. */
    memset(keybindings,0,sizeof keybindings);
    for(i=32;i<67;i++)keybindings[i]="+jump";
    assert(AW_WaitKey(K_PGDN));
    memset(keybindings,0,sizeof keybindings);keybindings[32]="+jump";
    assert(AW_WaitKey(K_PGUP));help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 1/1"));
    /* Wider viewports can retain two columns with the normal glyphs. */
    for(i=32;i<67;i++)keybindings[i]="+jump";
    vid.width=640;vid.height=200;glyph_width=8;glyph_height=8;help_draw();
    assert(!strcmp(help_line(12,48),"Current keys - page 1/3"));
    assert(!strcmp(help_line(326,66),"KEY040: Jump"));
    assert(AW_WaitKey(K_ENTER) && key_dest==key_game && !AW_WaitDraw());
    assert(!memcmp(&before,&aw_state,sizeof before));
    memset(keybindings,0,sizeof keybindings);vid.width=320;vid.height=200;
}
static void tour_camera(void){
    static const float expected[8][3]={{10,135,0},{-5,348,0},{-65,270,0},
        {-10,180,0},{-20,190,0},{-20,190,0},{-10,180,0},{10,135,0}};
    client_state_t original_client;edict_t original_player;aw_state_t original_state;
    refdef_t original_view;int step,i;
    strcpy(sv.name,"seyda");strcpy(world.name,"maps/sn045.bsp");cl.worldmodel=&world;cl.viewheight=17.5f;
    for(i=0;i<3;i++){r_refdef.vieworg[i]=11+i;r_refdef.viewangles[i]=21+i;cl.viewangles[i]=31+i;player.v.origin[i]=41+i;}
    original_client=cl;original_player=player;original_state=aw_state;original_view=r_refdef;
    argc=1;key_dest=key_console;host_frametime=.25;gallery();assert(key_dest==key_game);
    for(step=0;step<8;step++){
        V_RenderCameraView();
        assert(seen_origin[0]==100+1.0f/32 && seen_origin[1]==-180+1.0f/32);
        assert(seen_origin[2]==((step==3 || step==6)?240:180)+cl.viewheight+1.0f/32);
        assert(!memcmp(seen_angles,expected[step],sizeof seen_angles));
        assert(!memcmp(&original_view,&r_refdef,sizeof r_refdef));
        assert(!memcmp(&original_client,&cl,sizeof cl) && !memcmp(&original_player,&player,sizeof player));
        assert(!memcmp(&original_state,&aw_state,sizeof aw_state));
        for(i=0;i<32;i++)AW_WaitTick();
    }
    V_RenderCameraView();assert(!memcmp(seen_origin,original_view.vieworg,sizeof seen_origin) && !memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
    /* Here mode keeps the exact current camera while previewing sky time. */
    argc=2;arg="here";gallery();V_RenderCameraView();
    assert(AW_DayGalleryClock(99)==330*60000 && !memcmp(seen_origin,original_view.vieworg,sizeof seen_origin) && !memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
    assert(AW_WaitKey(K_ESCAPE));V_RenderCameraView();assert(!memcmp(&original_view,&r_refdef,sizeof r_refdef));
    /* The same catalogue scene name can switch its actual region BSP. */
    argc=1;gallery();strcpy(world.name,"maps/sn029.bsp");V_RenderCameraView();
    assert(AW_DayGalleryClock(99)==99 && !memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
    gallery();V_RenderCameraView(); /* another BSP: angles only, no borrowed coordinates */
    assert(!memcmp(seen_origin,original_view.vieworg,sizeof seen_origin));
    assert(!memcmp(seen_angles,expected[0],sizeof seen_angles));
    assert(AW_WaitKey(K_ESCAPE));V_RenderCameraView();
    assert(!memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
    assert(!memcmp(&original_state,&aw_state,sizeof aw_state));
    strcpy(world.name,"maps/sn045.bsp");strcpy(sv.name,"sn045");
}
static void night_tour_camera(void){
    client_state_t original_client;edict_t original_player;aw_state_t original_state;
    refdef_t original_view;float direction[3],forward[3],pitch,yaw;int day,step,i,visible,hidden=0;
    float original_scale=scale->value,original_cycle=cycle->value;
    assert(nightgallery);strcpy(sv.name,"seyda");strcpy(world.name,"maps/sn045.bsp");
    cl.worldmodel=&world;host_frametime=.25;key_dest=key_game;
    for(i=0;i<3;i++){r_refdef.vieworg[i]=41+i;r_refdef.viewangles[i]=11+i;cl.viewangles[i]=21+i;player.v.origin[i]=31+i;}
    original_client=cl;original_player=player;original_view=r_refdef;
    /* Every source phase/day, including moons below the horizon, without
     * changing eye position even on the day tour's special Seyda map. */
    for(day=0;day<24;day++){
        assert(AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",day));original_state=aw_state;
        argc=1;key_dest=key_console;nightgallery();assert(key_dest==key_game);
        for(step=0;step<4;step++){
            assert(AW_DayGalleryClock(99)==1380*60000);V_RenderCameraView();
            assert(!memcmp(seen_origin,original_view.vieworg,sizeof seen_origin));
            if(step==0)assert(!memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
            else if(step==3)assert(seen_angles[0]==-85 && seen_angles[1]==original_view.viewangles[1] && seen_angles[2]==0);
            else{
                visible=R_NightMoonOrbit(step-1,1380*60000,day,direction,NULL);
                assert(strstr(subtitle,step==1?"Masser":"Secunda"));
                if(!visible){hidden++;assert(strstr(subtitle,"below horizon"));assert(!memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));}
                else{
                    assert(!strstr(subtitle,"below horizon"));pitch=seen_angles[0]*(M_PI/180);yaw=seen_angles[1]*(M_PI/180);
                    forward[0]=cos(pitch)*cos(yaw);forward[1]=cos(pitch)*sin(yaw);forward[2]=-sin(pitch);
                    for(i=0;i<3;i++)assert(fabs(forward[i]-direction[i])<.000001);
                }
            }
            assert(!memcmp(&original_view,&r_refdef,sizeof r_refdef));
            assert(!memcmp(&original_client,&cl,sizeof cl) && !memcmp(&original_player,&player,sizeof player));
            assert(!memcmp(&original_state,&aw_state,sizeof aw_state));
            for(i=0;i<32;i++)AW_WaitTick();
        }
        assert(AW_DayGalleryClock(99)==99);V_RenderCameraView();
        assert(!memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
    }
    assert(hidden>0 && scale->value==original_scale && cycle->value==original_cycle);
    argc=2;arg="HeRe";nightgallery();
    for(step=0;step<4;step++){
        V_RenderCameraView();assert(!memcmp(seen_origin,original_view.vieworg,sizeof seen_origin) && !memcmp(seen_angles,original_view.viewangles,sizeof seen_angles));
        assert(AW_DayGalleryClock(99)==1380*60000);for(i=0;i<32;i++)AW_WaitTick();
    }
    assert(AW_DayGalleryClock(99)==99);
    argc=1;nightgallery();key_dest=key_console;for(i=0;i<128;i++)AW_WaitTick();
    key_dest=key_game;assert(AW_DayGalleryClock(99)==1380*60000 && strstr(subtitle,"Wide view"));
    assert(AW_WaitKey(K_ESCAPE) && AW_DayGalleryClock(99)==99);
    nightgallery();nightgallery();assert(AW_DayGalleryClock(99)==99);
    nightgallery();argc=2;arg="off";nightgallery();assert(AW_DayGalleryClock(99)==99);
    arg="bad";nightgallery();argc=3;nightgallery();assert(AW_DayGalleryClock(99)==99);
    argc=1;nightgallery();strcpy(world.name,"maps/sn029.bsp");assert(AW_DayGalleryClock(99)==99);
    nightgallery();cls.state=ca_disconnected;assert(AW_DayGalleryClock(99)==99);cls.state=ca_connected;
    interior=1;nightgallery();assert(AW_DayGalleryClock(99)==99);interior=0;
    nightgallery();sv.active=0;AW_WaitTick();sv.active=1;assert(AW_DayGalleryClock(99)==99);
    assert(!memcmp(&original_state,&aw_state,sizeof aw_state));
}
/* dbg daynight off: the saved clock goes to 12:00 through the
 * dbg time path and stays there over frames, waits, explicit times, the 24 h
 * cycle, a map change, a loaded save and a new game; the date is kept; bad
 * input changes nothing; it stops a running 24 h cycle and a sky preview; on
 * resumes the normal cycle from 12:00. */
static int clock_ms(void){return AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");}
static void daynight_hold(void){
    aw_state_t loaded;int i;
    assert(daynight);AW_StateReset();assert(AW_ClockEnsure());
    cycle->value=1;scale->value=30;host_frametime=1;key_dest=key_game;
    strcpy(sv.name,"sn045");strcpy(world.name,"maps/sn045.bsp");cl.worldmodel=&world;
    argc=2;arg="2215";setexact();date(427,8,16,22,15);loaded=aw_state; /* a save made at 22:15 */
    /* DBG-SUPERSPEED-62: no argument turns it the other way: held at 12:00, then running again */
    argc=1;daynight();assert(AW_DayNightFrozen() && clock_ms()==12*3600000);
    daynight();assert(!AW_DayNightFrozen());
    argc=2;arg="2215";setexact();date(427,8,16,22,15);
    argc=2;arg="off";daynight();assert(AW_DayNightFrozen() && clock_ms()==12*3600000);date(427,8,16,12,0);
    for(i=0;i<2000;i++)AW_WaitTick();assert(clock_ms()==12*3600000);date(427,8,16,12,0);
    arg="1830";setexact();arg="dusk";setexact();arg="23.5";settime();arg="night";settime();date(427,8,16,12,0);
    argc=1;setexact();settime();date(427,8,16,12,0); /* queries still answer */
    subtitle[0]=0;open_wait();assert(key_dest==key_game && strstr(subtitle,"12:00"));date(427,8,16,12,0);
    argc=1;key_dest=key_game;hourcycle();
    sv.active=0;AW_WaitTick();sv.active=1;assert(AW_DayNightFrozen()); /* map change */
    AW_WaitTick();date(427,8,16,12,0);
    aw_state=loaded;AW_WaitTick();assert(clock_ms()==12*3600000);date(427,8,16,12,0); /* loaded save */
    AW_StateReset();AW_WaitTick();assert(clock_ms()==12*3600000);date(427,8,16,12,0); /* new game */
    argc=2;arg="maybe";daynight();assert(AW_DayNightFrozen());
    argc=3;arg="on";daynight();assert(AW_DayNightFrozen());
    argc=2;arg="0";daynight();assert(AW_DayNightFrozen());date(427,8,16,12,0);
    /* on resumes from 12:00; the refused 24 h cycle above never started. */
    arg="ON";daynight();assert(!AW_DayNightFrozen() && clock_ms()==12*3600000);
    AW_WaitTick();assert(clock_ms()==12*3600000+30000);
    cycle->value=0;host_frametime=.25;for(i=0;i<16;i++)AW_WaitTick();assert(clock_ms()==12*3600000+30000);
    arg="1830";setexact();date(427,8,16,18,30);
    /* off stops a running 24 h cycle: with automatic time off nothing moves after on. */
    argc=1;key_dest=key_console;hourcycle();assert(key_dest==key_game);
    for(i=0;i<4;i++)AW_WaitTick();date(427,8,16,19,30);
    argc=2;arg="off";daynight();date(427,8,16,12,0);arg="on";daynight();
    for(i=0;i<16;i++)AW_WaitTick();date(427,8,16,12,0);
    /* off also ends a sky preview, so the screen shows midday at once. */
    argc=1;gallery();assert(AW_DayGalleryClock(77)==330*60000);
    argc=2;arg="off";daynight();assert(AW_DayGalleryClock(77)==77);
    arg="true";daynight();assert(!AW_DayNightFrozen());
    cycle->value=1;host_frametime=1;argc=1;
}
/* REST-WAIT-59: T opens Rest in the wilderness and Wait in a no-sleep cell; the refusals with the game's lines; the
 * restoration by mode; Until Healed; the level-up only after a full rest; beds: owned refused, rented and a guild bed
 * at rank allowed, Rest even in a no-sleep cell. */
/* the creature of a rest cut short (aw_mwhost.c rest_creature in the engine): the calls and the list handed over */
static int spawn_calls;static char spawn_list[64];
static void rest_spawn_seen(const char *list){
    spawn_calls++;snprintf(spawn_list,sizeof(spawn_list),"%s",list);
    AW_RestPlaced("ex_test_creature (reference 77)",NULL,NULL);   /* the creature rest_creature placed, for the end line */
}
static const char *con_last(void);   /* the console's last line (below) */
/* the frames of a started rest (host.c: AW_RestTick, then the scripts): how many frames' scripts saw GetPCSleep 1 */
static int rest_frames(void){
    int asleep=0,n;
    for(n=0;n<50 && *AW_WaitWindowName();n++){AW_RestTick();if(AW_RestSleeping())asleep++;}
    assert(!*AW_WaitWindowName());
    return asleep;
}
static void rest_and_wait(void){
    int clock;
    AW_StateReset();assert(AW_ClockEnsure());rest_data=1;
    aw_character.valid=1;aw_character.attributes[5]=50;aw_character.attributes[1]=40;
    aw_character.maximum[0]=100;aw_character.maximum[1]=80;aw_character.current[1]=20;
    player.v.health=40;player.v.flags=FL_ONGROUND;player.v.movetype=MOVETYPE_WALK;player.v.waterlevel=0;
    /* the refusals: water, air, enemies (both lines together) */
    player.v.waterlevel=1;subtitle[0]=0;open_wait();assert(key_dest==key_game && !strcmp(subtitle,"Test: solid ground."));
    player.v.waterlevel=0;player.v.flags=0;hostiles=1;subtitle[0]=0;open_wait();
    assert(key_dest==key_game && !strcmp(subtitle,"Test: solid ground. Test: enemies."));
    player.v.flags=FL_ONGROUND;hostiles=0;
    /* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the one enemies check takes a fighter of the player's within the actors
     * processing range only (7168 original units, the range counted) and never a pure water creature's fight; the
     * console names the nearest fighter with its distance */
    hostiles=1;fighter_distance=7168;subtitle[0]=0;con_clear();open_wait();
    assert(key_dest==key_game && !strcmp(subtitle,"Test: enemies.") &&
           strstr(con_log,"Rest refused: enemies near: an actor (reference 299040, fighting you at 7168 units)\n"));
    fighter_distance=7169;in_arena=1;open_wait();
#ifdef AW_PIT_LINK
    assert(!pit_notice);linked_pit=1;
    open_wait();assert(key_dest==key_game && pit_notice && !strcmp(pit_notice,"Waiting is disabled in the Vivec Arena mode."));
    assert(!AW_RestOpen(999) && key_dest==key_game && !strcmp(pit_notice,"Rest is disabled in the Vivec Arena mode."));
    linked_pit=0;
#endif
    assert(key_dest==key_game && !AW_RestOpen(0) && !AW_RestOpen(999));
    in_arena=0;open_wait();assert(key_dest==key_menu && AW_RestWake() && key_dest==key_game);
    assert(AW_RestOpen(999) && AW_RestWake());       /* a bed the same (999: no owner listed) */
    fighter_distance=1000;fighter_water=1;open_wait();assert(key_dest==key_menu && AW_RestWake());
    fighter_water=0;assert(!AW_RestOpen(999));
    hostiles=0;
    /* the wilderness: Rest, 8 hours: health 0.1 x 50 x 8, magicka 0.15 x 40 x 8, fatigue full; the level-up after it */
    clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    /* GETPCSLEEP-NOT-CARRIED-OUT-67 (OpenMW 0.51 waitdialog.hpp getSleeping, timeadvancer.cpp): the open window only
     * offers the rest (GetPCSleep 0 before the choice; before v0.0.67 it read 1 here and the hours then passed in one
     * call, so no script frame ever saw the sleep); after Enter the hours pass over the frames (AW_RestTick, an hour per
     * 1/60 s, at least one a frame) with GetPCSleep 1 in at least one frame of scripts, and no key stops them */
    open_wait();assert(key_dest==key_menu && AW_RestCanSleep() && !AW_RestSleeping() && AW_WaitDraw());
    {int i;for(i=0;i<7;i++)AW_WaitKey(K_RIGHTARROW);}AW_WaitKey(K_ENTER);
    assert(key_dest==key_menu && AW_RestSleeping() && AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock);
    AW_WaitKey(K_ESCAPE);assert(key_dest==key_menu && AW_RestSleeping());
    assert(rest_frames()>=1);
    assert(key_dest==key_game && player.v.health==80 && aw_character.current[1]==68 && aw_character.current[2]==200);
    assert(level_ups==1 && effect_seconds==8*3600/30.0f && !AW_RestSleeping());
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+8*3600000)%86400000);
    /* WakeUpPC (waitdialog.cpp wakeUp) after 3 of 8 hours at an hour a frame: the window closes, the 3 hours count
     * (health 80 + 3 x 5, magicka 68 + 3 x 6 up to 80), no level-up; then nothing is asleep and a second wake does nothing */
    host_frametime=1.0/60;clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    open_wait();{int i;for(i=0;i<7;i++)AW_WaitKey(K_RIGHTARROW);}AW_WaitKey(K_ENTER);
    AW_RestTick();AW_RestTick();AW_RestTick();assert(AW_RestSleeping());
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+3*3600000)%86400000);
    assert(AW_RestWake() && key_dest==key_game && !AW_RestSleeping() && !AW_RestWake());
    assert(player.v.health==95 && aw_character.current[1]==80 && level_ups==1);
    AW_RestTick();assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+3*3600000)%86400000);
    host_frametime=1;
    /* Until Healed: health 95 of 100 at 5 an hour = 1 hour; magicka full */
    open_wait();AW_WaitKey('h');assert(rest_frames()>=1);
    assert(player.v.health==100 && aw_character.current[1]==80 && level_ups==2);
    /* a no-sleep town cell: Wait; fatigue only, no level-up; its hours pass over frames too, never asleep */
    cell_x=-2;cell_y=-9;player.v.health=50;aw_character.current[2]=10;
    open_wait();assert(key_dest==key_menu && !AW_RestCanSleep() && !AW_RestSleeping());AW_WaitKey(K_ENTER);
    assert(!AW_RestSleeping() && *AW_WaitWindowName());
    {int i;for(i=0;i<10 && *AW_WaitWindowName();i++){AW_RestTick();assert(!AW_RestSleeping());}}
    assert(key_dest==key_game && player.v.health==50 && aw_character.current[2]==200 && level_ups==2);
    /* the same in a no-sleep interior by its cell ID */
    cell_kind=2;cell_id="Seyda Neen, Census and Excise Office";open_wait();assert(!AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    /* beds: an owned bed refuses with its line and opens nothing; rented (its global set) and a guild bed at the asked
     * rank give Rest even here; a bed lifts the air rule but not water */
    subtitle[0]=0;assert(!AW_RestOpen(100) && key_dest==key_game && !strcmp(subtitle,"Test: not your bed."));
    assert(!AW_RestOpen(101));AW_StateSet(&aw_state,AW_GLOBAL,"rent_test",1);
    assert(AW_RestOpen(101) && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    /* REST-BED-RENT-GLOBAL-NOT-READ-75 (OpenMW 0.53 isOwned: getGlobalInt non-zero frees it): the rent is a script
     * global (Balmora, Lucky Lockup's bed 42153, its global Rent_Balmora_Lucky, set by the publican's answer in the
     * script machine): refused while it is 0, the player's bed while it is 1, and so for any value but 0 (a game state
     * value too). Fails on the code before: the script global was never read (refused at 1) and a negative value was
     * no rent */
    script_rent=0;subtitle[0]=0;assert(!AW_RestOpen(103) && key_dest==key_game && !strcmp(subtitle,"Test: not your bed."));
    script_rent=1;
    if(!AW_RestOpen(103)){printf("rented bed 103: refused while its script global is 1\n");assert(0);}
    assert(AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    script_rent=-1;assert(AW_RestOpen(103) && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    script_rent=0;assert(!AW_RestOpen(103));
    AW_StateSet(&aw_state,AW_GLOBAL,"rent_test",-1);assert(AW_RestOpen(101) && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    AW_StateSet(&aw_state,AW_GLOBAL,"rent_test",1);
    player_rank=1;assert(!AW_RestOpen(102));player_rank=2;assert(AW_RestOpen(102) && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    player.v.flags=0;assert(AW_RestOpen(999) && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    player.v.waterlevel=1;assert(!AW_RestOpen(999));player.v.waterlevel=0;player.v.flags=FL_ONGROUND;
    /* WEREWOLF-TRANSFORM-RULES-PARTIAL-68 (OpenMW 0.51 worldimp.cpp canRest 2306, waitdialog.cpp 110): in werewolf form
     * only Wait where a man may sleep. Fails on the v0.0.68 window: it offered Rest.
     * WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (v0.0.71; OpenMW 0.51 guiextensions.cpp OpShowRestMenu, mechanicsmanagerimp.cpp
     * sleepInBed 927-933): a bed refuses a werewolf with the game's refusal line and opens no window, even where an owned
     * bed or water would refuse otherwise. Fails on the v0.0.69 to v0.0.71-dev5 rule: the bed let him sleep */
    cell_kind=1;cell_x=5;cell_y=5;open_wait();assert(key_dest==key_menu && AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    aw_move_werewolf=1;open_wait();assert(key_dest==key_menu && !AW_RestCanSleep());AW_WaitKey(K_ESCAPE);
    assert(!AW_RestOpen(999) && key_dest==key_game && were_refused==1);
    subtitle[0]=0;assert(!AW_RestOpen(100) && key_dest==key_game && were_refused==2 && !subtitle[0]);
    aw_move_werewolf=0;assert(AW_RestOpen(999) && AW_RestCanSleep() && were_refused==2);AW_WaitKey(K_ESCAPE);
    cell_kind=2;cell_x=-2;cell_y=-9;
    /* REST-CUT-NO-CREATURE-67 (OpenMW waitdialog.cpp startWaiting, onWaitingInterrupted): outdoors in a region with a
     * sleep list a 12-hour rest is cut one time in four (a roll of the hours below fSleepRandMod 0.25 x 12) after
     * 12 - int(0.3 x 12) = 9 hours, with the game's line and the region's sleep list handed to the creature's spawn
     * (aw_mwhost.c rest_creature); an undisturbed one runs its 12 hours and spawns nothing */
    cell_kind=1;cell_x=cell_y=5;cell_region="Test Region";aw_rest_spawn=rest_spawn_seen;
    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the end line the frame after names the roll and its creature (or the level-up
     * box after a whole night), and dbg events box is told the interruption's notice once */
    aw_event_box=box_seen;box_notices=0;
    {int tries,cut=0,whole=0;
     for(tries=0;tries<200 && (!cut || !whole);tries++){
         int before=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms"),calls=spawn_calls,notices=box_notices,i;
         subtitle[0]=0;open_wait();assert(AW_RestCanSleep());
         for(i=0;i<11;i++)AW_WaitKey(K_RIGHTARROW);
         AW_WaitKey(K_ENTER);assert(rest_frames()>=1);
         assert(!strstr(con_last(),"rest: ended:"));AW_RestTick();
         if(spawn_calls>calls){
             assert(spawn_calls==calls+1 && !strcmp(spawn_list,"ex_test_sleep") && !strcmp(subtitle,"Test: interrupted."));
             assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(before+9*3600000)%86400000);
             {static const char cut_line[]="rest: ended: the wilderness roll after 9 of 12 hours: sleep list ex_test_sleep, "
                  "roll ";
              assert(!strncmp(con_last(),cut_line,sizeof(cut_line)-1));}
             assert(strstr(con_last()," of 0..11, a cut below 3; creature: ex_test_creature (reference 77); at "
                           PLACE_WORDS "\n"));
             assert(box_notices==notices+1 && !strcmp(box_who,"the engine's rest interruption") &&
                    !strcmp(box_text,"Test: interrupted."));
             cut++;
         }else{
             assert(!strncmp(subtitle,"Rest: 12 h.",11));
             assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(before+12*3600000)%86400000);
             assert(!strcmp(con_last(),"rest: ended: the level-up box after a full rest of 12 hours; at " PLACE_WORDS "\n"));
             assert(box_notices==notices);
             whole++;
         }
     }
     assert(cut && whole);}
    aw_rest_spawn=NULL;aw_event_box=NULL;cell_region="Quiet Region";
    cell_kind=1;cell_x=cell_y=5;rest_data=0;aw_character.valid=0;
}
/* DBG-REST-73: dbg rest and dbg wait are the T window's own path without its clicks: its refusals with its lines, the
 * same restoration as the window's Rest of the same hours (rest_and_wait above: 8 h, health 40 -> 80, magicka 20 -> 68),
 * the level-up after a full rest, a wake by a script; dbg wait fatigue only; where the window offers only Wait dbg rest is
 * refused and changes nothing; the report and the sleep scripts' hook one frame after the end; the last line OK or
 * REFUSED. Fails on a dbg rest that skips the window's code (no refusal, a different restoration, no level-up) or that
 * sleeps where the window only waits */
extern void (*aw_rest_debug_scripts)(int phase);   /* aw_wait.c; set by aw_mwhost.c in the engine */
static int debug_phases[3];
static void debug_scripts_seen(int phase){assert(phase>=0 && phase<=2);debug_phases[phase]++;}
static void debug_command(void (*f)(void),int n,const char *a1,const char *a2,const char *a3){
    argc=n;argv_words[1]=a1;argv_words[2]=a2;argv_words[3]=a3;con_clear();f();
    argv_words[1]=argv_words[2]=argv_words[3]=NULL;argc=1;
}
static const char *con_last(void){   /* the console's last line */
    size_t i=con_len;
    if(i && con_log[i-1]=='\n')i--;
    while(i && con_log[i-1]!='\n')i--;
    return con_log+i;
}
static void debug_body_set(void){
    aw_character.valid=1;aw_character.attributes[5]=50;aw_character.attributes[1]=40;
    aw_character.maximum[0]=100;aw_character.maximum[1]=80;aw_character.current[1]=20;aw_character.current[2]=10;
    player.v.health=40;player.v.flags=FL_ONGROUND;player.v.movetype=MOVETYPE_WALK;player.v.waterlevel=0;
}
static void debug_rest_and_wait(void){
    int clock,ups,i;
    assert(rest_hours && wait_hours);
    AW_StateReset();assert(AW_ClockEnsure());
    cell_kind=1;cell_x=cell_y=5;cell_region="Quiet Region";host_frametime=1;key_dest=key_game;
    aw_rest_debug_scripts=debug_scripts_seen;memset(debug_phases,0,sizeof debug_phases);range_asks=0;
    debug_body_set();clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    /* the words: HOURS 1..24, a bed's reference after "bed"; and the image's rest rules */
    debug_command(rest_hours,1,NULL,NULL,NULL);assert(!strncmp(con_last(),"dbg rest: REFUSED: usage",24));
    debug_command(rest_hours,2,"0",NULL,NULL);assert(!strncmp(con_last(),"dbg rest: REFUSED: usage",24));
    debug_command(rest_hours,2,"25",NULL,NULL);assert(!strncmp(con_last(),"dbg rest: REFUSED: usage",24));
    debug_command(rest_hours,2,"8h",NULL,NULL);assert(!strncmp(con_last(),"dbg rest: REFUSED: usage",24));
    debug_command(wait_hours,4,"8","bed","100");assert(!strncmp(con_last(),"dbg wait: REFUSED: usage",24));
    debug_command(rest_hours,4,"8","bed","x");assert(strstr(con_last(),"REFUSED: bed x"));
    rest_data=0;debug_command(rest_hours,2,"8",NULL,NULL);assert(strstr(con_last(),"REFUSED: this image has no rest rules"));
    rest_data=1;
    /* the window's refusals, its lines on screen and in the result, nothing changed */
    player.v.waterlevel=1;subtitle[0]=0;debug_command(rest_hours,2,"8",NULL,NULL);
    assert(!strcmp(subtitle,"Test: solid ground.") && !strcmp(con_last(),"dbg rest: REFUSED: Test: solid ground.\n"));
    player.v.waterlevel=0;hostiles=1;subtitle[0]=0;debug_command(rest_hours,2,"8",NULL,NULL);
    assert(!strcmp(subtitle,"Test: enemies.") && !strcmp(con_last(),"dbg rest: REFUSED: Test: enemies.\n"));
    debug_command(wait_hours,2,"8",NULL,NULL);assert(!strcmp(con_last(),"dbg wait: REFUSED: Test: enemies.\n"));
    hostiles=0;
    assert(key_dest==key_game && player.v.health==40 && aw_character.current[1]==20);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock && !*AW_WaitWindowName() && !debug_phases[0]);
    /* a window already open */
    open_wait();debug_command(rest_hours,2,"8",NULL,NULL);assert(strstr(con_last(),"REFUSED: a rest, a wait or a window"));
    AW_WaitKey(K_ESCAPE);
    /* 8 hours of rest: the window's own numbers, asleep for the scripts, the level-up; the report the frame after */
    ups=level_ups;
    debug_command(rest_hours,2,"8",NULL,NULL);
    assert(strstr(con_log,"dbg rest 8: resting 8 hours from ") && strstr(con_log,"before: health 40/100, magicka 20/80"));
    assert(AW_RestSleeping() && debug_phases[0]==1);
    assert(rest_frames()>=1);
    assert(key_dest==key_game && player.v.health==80 && aw_character.current[1]==68 && aw_character.current[2]==200);
    assert(level_ups==ups+1 && AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+8*3600000)%86400000);
    assert(!debug_phases[1] && !strstr(con_log,"dbg rest: OK"));
    assert(!range_asks && !strstr(con_log,"dbg rest reach: "));   /* T's rest: no bed, so no reach asked */
    AW_RestTick();
    /* (the fatigue on the line is the fight sheet's reading, a fixed stand-in here) */
    assert(debug_phases[1]==1 && strstr(con_log,"dbg rest: after: health 80/100, magicka 68/80, fatigue "));
    assert(strstr(con_log,"; 8 of 8 hours passed; now "));
    assert(strstr(con_log,"the level-up box opened") && !strstr(con_log,", 0 of them asleep"));
    assert(!strcmp(con_last(),"dbg rest: OK (kind: full gameplay: the rest window's own code, its clicks skipped)\n"));
    AW_RestTick();assert(debug_phases[1]==1);
    /* a script's WakeUpPC after 3 of 8 hours: those hours count, no level-up, the report says so */
    debug_body_set();host_frametime=1.0/60;clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");ups=level_ups;
    debug_command(rest_hours,2,"8",NULL,NULL);
    AW_RestTick();AW_RestTick();AW_RestTick();assert(AW_RestSleeping() && AW_RestWake());
    assert(player.v.health==55 && level_ups==ups);
    AW_RestTick();assert(strstr(con_log,"woken after 3 of 8 hours") && !strncmp(con_last(),"dbg rest: OK",12));
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+3*3600000)%86400000);
    host_frametime=1;
    /* dbg wait where the window offers Rest: a wait (fatigue only, never asleep, no level-up), said to be a debug
     * intervention */
    debug_body_set();ups=level_ups;
    debug_command(wait_hours,2,"4",NULL,NULL);assert(*AW_WaitWindowName() && !AW_RestSleeping());
    for(i=0;i<10 && *AW_WaitWindowName();i++){AW_RestTick();assert(!AW_RestSleeping());}
    assert(player.v.health==40 && aw_character.current[1]==20 && aw_character.current[2]==200 && level_ups==ups);
    AW_RestTick();assert(strstr(con_log,"4 of 4 hours passed; ") && strstr(con_log,", 0 of them asleep"));
    assert(!strcmp(con_last(),"dbg wait: OK (kind: debug intervention: a wait where the window offers Rest)\n"));
    /* a no-sleep cell: the window offers only Wait, so dbg rest is refused with its line and changes nothing; dbg wait
     * there is the window's own Wait */
    cell_x=-2;cell_y=-9;debug_body_set();clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");ups=level_ups;
    debug_command(rest_hours,2,"8",NULL,NULL);
    assert(!strcmp(con_last(),"dbg rest: REFUSED: Test: illegal here. (the window offers only Wait here: dbg wait waits)\n"));
    assert(key_dest==key_game && !*AW_WaitWindowName() && AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock);
    debug_command(wait_hours,2,"2",NULL,NULL);assert(rest_frames()==0);AW_RestTick();
    assert(player.v.health==40 && level_ups==ups && strstr(con_log,"2 of 2 hours passed"));
    assert(!strcmp(con_last(),"dbg wait: OK (kind: full gameplay: the rest window's own code, its clicks skipped)\n"));
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a bed past the use key's reach is refused with its distance before the window
     * is asked, nothing changed; within it the line says how near, then the window's own rules */
    subtitle[0]=0;clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    debug_command(rest_hours,4,"8","bed","999");
    assert(range_asked==999 && !strcmp(con_last(),"dbg rest: REFUSED: the bed 999 is 312.4 from the eye, past the use "
                                       "reach 48.0: walk to it first (dbg goto ref 999 walk)\n"));
    assert(!subtitle[0] && key_dest==key_game && !*AW_WaitWindowName() && rest_frames()==0);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock && player.v.health==40);
    /* beds: someone else's refused with the game's line; a rented one rests even here */
    subtitle[0]=0;debug_command(rest_hours,4,"8","bed","100");
    assert(range_asked==100 && strstr(con_log,"dbg rest reach: the bed 100 is 30.6 from the eye, within the use reach 48.0\n"));
    assert(!strcmp(subtitle,"Test: not your bed.") && !strcmp(con_last(),"dbg rest: REFUSED: Test: not your bed.\n"));
    AW_StateSet(&aw_state,AW_GLOBAL,"rent_test",1);debug_body_set();
    debug_command(rest_hours,4,"1","bed","101");assert(strstr(con_log,"resting 1 hour in the bed"));
    assert(rest_frames()>=1);AW_RestTick();assert(!strncmp(con_last(),"dbg rest: OK",12) && player.v.health==45);
    /* the game ends during the hours: no report, the sleep scripts' watch ended */
    cell_x=cell_y=5;i=debug_phases[1];
    debug_command(rest_hours,2,"8",NULL,NULL);host_frametime=1.0/60;AW_RestTick();
    sv.active=0;AW_WaitTick();assert(debug_phases[2]==1);sv.active=1;key_dest=key_game;host_frametime=1;
    AW_RestTick();assert(debug_phases[1]==i && !*AW_WaitWindowName());
    aw_rest_debug_scripts=NULL;cell_kind=1;cell_x=cell_y=5;rest_data=0;aw_character.valid=0;
    puts("dbg rest / dbg wait: the window's refusals, the same 8 h restoration, level-up, wake, wait, beds, report");
}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg rest healed and dbg autorest's rest (aw_rest.h AW_RestHealedBegin) are the
 * window's Until Healed without its click: its hours (AW_RestUntilHealed: health 40 of 100 at 5 an hour and magicka 20
 * of 80 at 6 an hour = 12 hours), the same refusals with their lines (enemies near: ENEMIES, so dbg autorest asks again
 * once none is near), nothing where health and magicka are full, no wait in its place where the window offers only Wait,
 * the restoration by the hours over the frames (never a stat set), the level-up after it, the report the frame after
 * under its own name, and whether all the hours passed (AW_RestHealedAllHours: a WakeUpPC's cut is not). Fails on the
 * v0.0.77-dev4 code: there was no Until Healed outside the window's H key, no dbg rest healed and no AW_RestHealedBegin.
 * Round 2 (the review of ec750c5199): the report says healed or NOT healed by the live health against its maximum, never
 * by the hours: at a modified Endurance of 0, health 60 of 100 and magicka full, Until Healed is 1 hour, every hour
 * passes and restores no health, and the report says NOT healed with all its hours passed. Fails on ec750c5199, whose
 * AW_RestHealedFull alone counted that rest as healed */
static void rest_healed(void){
    int clock,ups,r;char why[160];
    AW_StateReset();assert(AW_ClockEnsure());
    cell_kind=1;cell_x=cell_y=5;cell_region="Quiet Region";host_frametime=1;key_dest=key_game;rest_data=1;hostiles=0;
    /* the words: healed alone or with a bed; not for dbg wait */
    debug_command(rest_hours,3,"healed","x",NULL);assert(!strncmp(con_last(),"dbg rest: REFUSED: usage",24));
    assert(strstr(con_last(),"healed [bed REFERENCE]"));
    debug_command(wait_hours,2,"healed",NULL,NULL);assert(!strncmp(con_last(),"dbg wait: REFUSED: usage",24));
    /* health and magicka full: the window offers no Until Healed, so no hours pass, said OK */
    debug_body_set();player.v.health=100;aw_character.current[1]=80;clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    debug_command(rest_hours,2,"healed",NULL,NULL);
    {static const char full_line[]="dbg rest: OK: nothing to heal: health and magicka are full (the window offers no "
         "Until Healed), no hours passed; health 100/100, magicka 80/80";
     assert(!strncmp(con_last(),full_line,sizeof(full_line)-1));}
    assert(key_dest==key_game && !*AW_WaitWindowName() && AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock);
    /* dbg rest healed: the 12 hours of Until Healed, asleep, health and magicka full by the hours, the level-up */
    debug_body_set();ups=level_ups;
    debug_command(rest_hours,2,"healed",NULL,NULL);
    if(!strstr(con_log,"dbg rest healed: resting 12 hours until healed (the window's Until Healed) from ")){
        printf("dbg rest healed: %s",con_log);assert(0);}
    assert(AW_RestSleeping() && player.v.health==40 && aw_character.current[1]==20);   /* nothing restored at the start */
    assert(rest_frames()>=1 && player.v.health==100 && aw_character.current[1]==80 && level_ups==ups+1);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==(clock+12*3600000)%86400000);
    AW_RestTick();assert(strstr(con_log,"dbg rest: after: health 100/100, magicka 80/80") && strstr(con_log,"12 of 12 hours"));
    /* round 4 (the review of 39d1b79b52): the level-up box this full rest opened is up when the line is written, before
     * its choices (which can raise the maximum): the numbers, no verdict. Up to 0bb5cda68e it said healed here */
    assert(strstr(con_log,"; the level-up box opened; health 100/100 before the level-up box's choices: not judged "
                  "here\n") && !strstr(con_log,"healed: health at its maximum") && !strstr(con_log,"NOT healed"));
    assert(!strcmp(con_last(),"dbg rest: OK (kind: full gameplay: the rest window's own code, its clicks skipped)\n"));
    /* AW_RestHealedBegin: no rest rules, enemies near (ENEMIES with the window's line), nothing to heal, a no-sleep cell
     * (WAIT_ONLY: nothing passes, no wait instead), a window already up; nothing changed by any of them */
    debug_body_set();clock=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    rest_data=0;assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_REFUSED && strstr(why,"no rest rules"));
    rest_data=1;hostiles=1;subtitle[0]=0;
    r=AW_RestHealedBegin(why,sizeof(why));
    assert(r==AW_REST_HEALED_ENEMIES && !strcmp(why,"Test: enemies.") && !strcmp(subtitle,"Test: enemies."));
    hostiles=0;
    player.v.waterlevel=1;assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_REFUSED && !strcmp(why,"Test: solid ground."));
    player.v.waterlevel=0;
    cell_x=-2;cell_y=-9;
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_WAIT_ONLY && !strcmp(why,"Test: illegal here."));
    cell_x=cell_y=5;
    open_wait();assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_REFUSED && strstr(why,"already up"));
    AW_WaitKey(K_ESCAPE);
    assert(key_dest==key_game && !*AW_WaitWindowName() && !AW_RestHealedBusy() && player.v.health==40);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==clock && aw_character.current[1]==20);
    player.v.health=100;aw_character.current[1]=80;
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_FULL && strstr(why,"full") && !*AW_WaitWindowName());
    assert(AW_RestHealedBegin(NULL,0)==AW_REST_HEALED_FULL);   /* WHY may be NULL */
    /* started: its line, busy until its report the frame after its end, all the hours passed */
    debug_body_set();ups=level_ups;con_clear();
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_STARTED && !why[0] && AW_RestHealedBusy());
    assert(strstr(con_log,"dbg autorest: resting 12 hours until healed (the rest window's Until Healed) from "));
    assert(strstr(con_log,"before: health 40/100, magicka 20/80"));
    assert(AW_RestSleeping() && rest_frames()>=1 && AW_RestHealedBusy());
    assert(player.v.health==100 && aw_character.current[1]==80 && level_ups==ups+1);
    AW_RestTick();
    assert(strstr(con_log,"dbg autorest: after: health 100/100, magicka 80/80") && !AW_RestHealedBusy() &&
           AW_RestHealedAllHours());
    /* round 4: the level-up box up, so no verdict (dbg autorest's own line once the keys are back is the verdict) */
    assert(strstr(con_log,"; health 100/100 before the level-up box's choices: not judged here\n") &&
           !strstr(con_log,"healed: health at its maximum"));
    if(*AW_WaitWindowName())AW_WaitKey(K_ESCAPE);
    /* ... and with no level-up due, the verdict of the live health against its maximum, as before */
    level_up_none=1;debug_body_set();ups=level_ups;con_clear();
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_STARTED);
    assert(rest_frames()>=1 && player.v.health==100);
    AW_RestTick();
    if(!strstr(con_log,"; healed: health at its maximum\n") || strstr(con_log,"before the level-up box's choices")){
        fprintf(stderr,"no level-up: %s",con_log);assert(0);}
    level_up_none=0;
    assert(!strcmp(con_last(),"dbg autorest: OK (kind: full gameplay: the rest window's own code and its Until Healed, its "
                   "clicks skipped)\n"));
    /* a script's WakeUpPC after 3 of its 12 hours: those hours count, not all passed (dbg autorest rests again) */
    debug_body_set();host_frametime=1.0/60;ups=level_ups;con_clear();
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_STARTED);
    AW_RestTick();AW_RestTick();AW_RestTick();assert(AW_RestSleeping() && AW_RestWake());
    assert(player.v.health==55 && level_ups==ups && AW_RestHealedBusy());
    AW_RestTick();assert(!AW_RestHealedBusy() && !AW_RestHealedAllHours() && strstr(con_log,"woken after 3 of 12 hours"));
    assert(strstr(con_log,"; NOT healed: health 55/100, below its maximum\n"));
    /* round 2: a modified Endurance of 0, health 60 of 100, magicka full: Until Healed is 1 hour (getHoursToRest's least),
     * the hour passes whole and restores no health (0.1 x Endurance an hour): all its hours passed, and NOT healed */
    debug_body_set();aw_character.attributes[5]=0;player.v.health=60;aw_character.current[1]=80;con_clear();
    host_frametime=1;
    assert(AW_RestHealedBegin(why,sizeof(why))==AW_REST_HEALED_STARTED);
    assert(strstr(con_log,"dbg autorest: resting 1 hour until healed (the rest window's Until Healed) from "));
    assert(rest_frames()>=1 && player.v.health==60);
    AW_RestTick();
    if(!strstr(con_log,"; NOT healed: health 60/100, below its maximum\n")){printf("endurance 0: %s",con_log);assert(0);}
    assert(!AW_RestHealedBusy() && AW_RestHealedAllHours() && player.v.health==60);   /* the hours whole, no health back */
    assert(!strstr(con_log,"healed: health at its maximum"));
    if(*AW_WaitWindowName())AW_WaitKey(K_ESCAPE);   /* the level-up box a full rest may open */
    host_frametime=1;cell_kind=1;cell_x=cell_y=5;rest_data=0;aw_character.valid=0;
    puts("dbg rest healed / dbg autorest's rest: the window's Until Healed, its refusals, nothing full, no wait for it; "
         "healed by the live health, never by the hours (Endurance 0: NOT healed)");
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, one console line a rest with the player's place, said the
 * frame after the end: a script's WakeUpPC with the script named and what it placed during the hours (and after its
 * wake in the same run), four placements named and the rest counted; a wake nobody named; the level-up box after a
 * whole night; a whole night without it; a whole wait; the game left during the hours (said at once) or just after the
 * end (the line still said); a new rest before the frame after (the last one's line first). Never a second line for
 * one rest, nothing joins a rest's line after it is said. (The wilderness roll's line: rest_and_wait above.) Fails on
 * the v0.0.74-dev7 code: there was no such line, and a script's wake and a window closed by other code read the same */
static int said(const char *what){
    int n=0;const char *p=con_log;
    while((p=strstr(p,what))){n++;p+=strlen(what);}
    return n;
}
static void rest_start(int hours){   /* the T window's Rest of HOURS (from 1) */
    int i;
    open_wait();assert(key_dest==key_menu && AW_RestCanSleep());
    for(i=1;i<hours;i++)AW_WaitKey(K_RIGHTARROW);
    AW_WaitKey(K_ENTER);assert(AW_RestSleeping());
}
static void rest_end_lines(void){
    AW_StateReset();assert(AW_ClockEnsure());rest_data=1;
    cell_kind=1;cell_x=cell_y=5;cell_region="Quiet Region";host_frametime=1;key_dest=key_game;
    assert(!AW_RestWatching());
    /* a whole night with the level-up box: no line until the frame after, then one */
    debug_body_set();con_clear();rest_start(8);assert(rest_frames()>=1 && !said("rest: ended:"));
    AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: the level-up box after a full rest of 8 hours; at " PLACE_WORDS "\n"));
    AW_RestTick();AW_RestTick();assert(said("rest: ended:")==1 && !AW_RestWatching());
    /* the same night with no level-up due */
    level_up_none=1;debug_body_set();con_clear();rest_start(8);rest_frames();AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: a full rest of 8 hours, no level-up box; at " PLACE_WORDS "\n"));
    level_up_none=0;
    /* a script's WakeUpPC after 3 of 8 hours (an hour a frame), the script named; what it placed during the hours and
     * after its wake in the same run named with it; nothing joins once the line is said */
    host_frametime=1.0/60;debug_body_set();con_clear();rest_start(8);
    assert(AW_RestWatching());
    AW_RestTick();AW_RestTick();
    AW_RestPlaced("ex_test_ghost (reference 900)","global script ex_dream","PlaceAtPC");
    AW_RestTick();
    assert(AW_RestWakeBy("global script ex_dream") && key_dest==key_game && !AW_RestSleeping());
    assert(AW_RestWatching() && !said("rest: ended:"));
    AW_RestPlaced("ex_test_lord (reference 901)","script ex_bed on reference 57329","PlaceAtMe");
    AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: woken by a WakeUpPC from global script ex_dream after 3 of 8 hours; placed "
                   "during the rest: ex_test_ghost (reference 900) by PlaceAtPC from global script ex_dream, ex_test_lord "
                   "(reference 901) by PlaceAtMe from script ex_bed on reference 57329; at " PLACE_WORDS "\n"));
    assert(!AW_RestWatching());
    AW_RestPlaced("ex_late (reference 902)","global script ex_dream","PlaceAtPC");AW_RestTick();
    assert(said("rest: ended:")==1 && !strstr(con_log,"ex_late"));
    /* five placements: four named, the fifth counted; a second wake wakes nothing and names nobody */
    debug_body_set();con_clear();rest_start(8);AW_RestTick();
    AW_RestPlaced("ex_a (reference 1)","global script ex_many","PlaceAtPC");
    AW_RestPlaced("ex_b (reference 2)","global script ex_many","PlaceAtPC");
    AW_RestPlaced("ex_c (reference 3)","global script ex_many","PlaceAtPC");
    AW_RestPlaced("ex_d (reference 4)","global script ex_many","PlaceAtPC");
    AW_RestPlaced("ex_e (reference 5)","global script ex_many","PlaceAtPC");
    assert(AW_RestWakeBy("global script ex_many") && !AW_RestWakeBy("global script ex_other"));
    AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: woken by a WakeUpPC from global script ex_many after 1 of 8 hours; placed "
                   "during the rest: ex_a (reference 1) by PlaceAtPC from global script ex_many, ex_b (reference 2) by "
                   "PlaceAtPC from global script ex_many, ex_c (reference 3) by PlaceAtPC from global script ex_many, ex_d "
                   "(reference 4) by PlaceAtPC from global script ex_many and more; at " PLACE_WORDS "\n"));
    assert(!strstr(con_log,"ex_other"));
    /* a wake whose caller gave no name (the engine's own AW_RestWake) */
    debug_body_set();con_clear();rest_start(8);AW_RestTick();AW_RestTick();
    assert(AW_RestWake());AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: woken by a WakeUpPC from an unnamed caller after 2 of 8 hours; at "
                   PLACE_WORDS "\n"));
    /* a new rest before the frame after: the last rest's line first, once */
    debug_body_set();con_clear();rest_start(8);AW_RestTick();assert(AW_RestWakeBy("global script ex_dream"));
    rest_start(8);
    assert(said("rest: ended: woken by a WakeUpPC from global script ex_dream after 1 of 8 hours; at ")==1);
    AW_RestTick();AW_RestTick();assert(said("rest: ended:")==1);
    /* the game left during the hours: said at once, no place; and just after a wake: the line still said */
    sv.active=0;AW_WaitTick();
    assert(!strcmp(con_last(),"rest: ended: the game ended or was left after 2 of 8 hours; at no game\n"));
    sv.active=1;key_dest=key_game;AW_RestTick();assert(said("rest: ended:")==2);
    debug_body_set();con_clear();rest_start(8);AW_RestTick();assert(AW_RestWakeBy("global script ex_dream"));
    sv.active=0;AW_WaitTick();
    assert(!strcmp(con_last(),"rest: ended: woken by a WakeUpPC from global script ex_dream after 1 of 8 hours; at no "
                   "game\n"));
    sv.active=1;key_dest=key_game;AW_RestTick();assert(said("rest: ended:")==1);
    /* a whole wait where the window offers only Wait: one hour */
    host_frametime=1;cell_x=-2;cell_y=-9;debug_body_set();con_clear();
    open_wait();assert(!AW_RestCanSleep());AW_WaitKey(K_ENTER);rest_frames();AW_RestTick();
    assert(!strcmp(con_last(),"rest: ended: a full wait of 1 hour; at " PLACE_WORDS "\n"));
    cell_x=cell_y=5;rest_data=0;aw_character.valid=0;
    puts("rest end lines: the level-up box, a whole night, a named wake with its placements, an unnamed wake, a new rest, "
         "the game left, a whole wait");
}
int main(void){
    aw_state_t saved;int i;char exact[5];
    const char *bad[]={"","1","630","00000","2400","2360","0060","-100","+100","12.0","NaN","12:30","0630x"," 630","0630 ","0x10","tomorrow"};
    strcpy(world.name,"maps/sn045.bsp");cl.worldmodel=&world;
    vid.width=320;vid.height=200;sv.active=1;svs.maxclients=1;svs.clients=&client;client.edict=&player;cls.state=ca_connected;
    player.v.health=100;player.v.movetype=MOVETYPE_WALK;player.v.flags=FL_ONGROUND;
    AW_StateReset();AW_WaitInit();assert(open_wait && help && settime && setexact);date(427,8,16,9,0);
    assert(cycle && cycle->value==1 && cycle->archive && scale->value==30 && scale->archive);
    AW_WaitTick();AW_WaitTick();date(427,8,16,9,1);
    cycle->value=0;saved=aw_state;AW_WaitTick();assert(!memcmp(&saved,&aw_state,sizeof saved));
    restricted=1;open_wait();assert(key_dest==key_game);restricted=0;
    speech=1;open_wait();assert(key_dest==key_game);speech=0;
    player.v.waterlevel=2;open_wait();assert(key_dest==key_game);player.v.waterlevel=0;
    /* in a fight: refused with the game's own text (view/settings.txt), else an AmiWind line; calm: allowed */
    in_combat=1;subtitle[0]=0;open_wait();assert(key_dest==key_game && strstr(subtitle,"Enemies are nearby"));
    settings_text=1;subtitle[0]=0;open_wait();assert(key_dest==key_game && !strcmp(subtitle,"Test: enemies near."));
    settings_text=0;in_combat=0;
    open_wait();assert(key_dest==key_menu);in_combat=1;AW_WaitKey(K_ENTER);assert(key_dest==key_game);in_combat=0;
    /* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: a fight beyond the actors processing range does not refuse this window */
    in_combat=1;fighter_distance=7169;open_wait();assert(key_dest==key_menu);AW_WaitKey(K_ESCAPE);assert(key_dest==key_game);
    in_combat=0;fighter_distance=1000;
    open_wait();assert(key_dest==key_menu && AW_WaitDraw());saved=aw_state;
    AW_WaitTick();AW_WaitKey(K_RIGHTARROW);AW_WaitKey(K_ESCAPE);assert(key_dest==key_game && !memcmp(&saved,&aw_state,sizeof(saved)));
    open_wait();for(i=0;i<30;i++)AW_WaitKey(K_RIGHTARROW);AW_WaitKey(K_ENTER);date(427,8,17,9,1);
    open_wait();for(i=0;i<30;i++)AW_WaitKey(K_LEFTARROW);AW_WaitKey(K_ENTER);date(427,8,17,10,1);
    argc=2;arg="sunset";settime();date(427,8,17,19,0);arg="23.5";settime();date(427,8,17,23,30);
    arg="NaN";settime();date(427,8,17,23,30);arg="24";settime();date(427,8,17,23,30);
    assert(AW_ClockAdvance(3600000));date(427,8,18,0,30);
    /* Exact command covers every minute, preserving date and resetting seconds. */
    for(i=0;i<1440;i++){sprintf(exact,"%02d%02d",i/60,i%60);arg=exact;setexact();date(427,8,18,i/60,i%60);assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==i*60000);}
    saved=aw_state;for(i=0;i<sizeof(bad)/sizeof(bad[0]);i++){arg=(char *)bad[i];setexact();assert(!memcmp(&saved,&aw_state,sizeof saved));}
    arg="0630";argc=1;setexact();argc=3;setexact();argc=2;sv.active=0;setexact();sv.active=1;assert(!memcmp(&saved,&aw_state,sizeof saved));
    arg="DaWn";setexact();date(427,8,18,5,30);arg="dusk";setexact();date(427,8,18,19,0);
    arg="sunset";setexact();date(427,8,18,18,0);arg="night";setexact();date(427,8,18,0,0);
    arg="evening";setexact();date(427,8,18,17,0);arg="morning";setexact();date(427,8,18,9,0);
    arg="midday";setexact();date(427,8,18,12,0);arg="day";setexact();date(427,8,18,14,0);arg="sunrise";setexact();date(427,8,18,6,0);
    arg="dawn";settime();date(427,8,18,5,30);arg="dusk";settime();date(427,8,18,19,0);
    arg="evening";settime();date(427,8,18,18,0);
    saved=aw_state;assert(!AW_ClockSetTime(24,0) && !AW_ClockSetTime(0,60) && !AW_ClockSetTime(-1,0) && !AW_ClockSetTime(0,-1));assert(!memcmp(&saved,&aw_state,sizeof saved));
    /* Explicit set and both 1/24-hour waits above worked while automatic time was off. */
    scale->value=0;cycle->value=1;AW_WaitTick();assert(!memcmp(&saved,&aw_state,sizeof saved));scale->value=30;AW_WaitTick();assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==64830000);
    arg="0630";setexact();scale->value=1;host_frametime=.00025;
    for(i=0;i<3;i++)AW_WaitTick();assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==23400000);
    cycle->value=0;host_frametime=60;AW_WaitTick();date(427,8,18,6,30);
    cycle->value=1;host_frametime=.00025;AW_WaitTick();assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==23400001);
    for(i=0;i<3996;i++)AW_WaitTick();assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==23401000);
    saved=aw_state;sv.active=0;AW_WaitTick();sv.active=1;assert(!memcmp(&saved,&aw_state,sizeof saved) && cycle->value==1);
    host_frametime=1;scale->value=30;
    AW_StateReset();assert(AW_ClockEnsure());for(i=0;i<138;i++)assert(AW_ClockAdvance(86400000));date(428,1,1,9,0);
    assert(!AW_ClockAdvance(-1) && !AW_ClockAdvance(86400001));
    saved=aw_state;keybindings[K_F1]="aw_quick_help";assert(AW_WaitKey(K_F1));assert(AW_WaitDraw());
    AW_WaitTick();AW_WaitKey(K_ESCAPE);assert(!memcmp(&saved,&aw_state,sizeof(saved)));
    keybindings[K_F1]="other";assert(!AW_WaitKey(K_F1));
    help_paging();
    /* Preview clock is presentation-only: every phase, cancel, invalid input,
     * console pause, map change and disconnection preserve persistent state. */
    saved=aw_state;assert(gallery);strcpy(sv.name,"sn045");argc=1;host_frametime=.25;
    gallery();assert(AW_DayGalleryClock(1234)==330*60000);
    open_wait();assert(key_dest==key_game);
    for(i=0;i<31;i++)AW_WaitTick();assert(AW_DayGalleryClock(1234)==330*60000);
    AW_WaitTick();assert(AW_DayGalleryClock(1234)==390*60000);
    key_dest=key_console;for(i=0;i<64;i++)AW_WaitTick();key_dest=key_game;
    assert(AW_DayGalleryClock(1234)==390*60000);
    for(i=0;i<6*32;i++)AW_WaitTick();assert(AW_DayGalleryClock(1234)==1380*60000);
    for(i=0;i<32;i++)AW_WaitTick();assert(AW_DayGalleryClock(1234)==1234);
    assert(!memcmp(&saved,&aw_state,sizeof saved) && cycle->value==1 && scale->value==30);
    key_dest=key_console;gallery();assert(key_dest==key_game && AW_DayGalleryClock(77)==330*60000);
    assert(AW_WaitKey(K_ESCAPE) && AW_DayGalleryClock(77)==77);
    argc=2;arg="garbage";gallery();assert(AW_DayGalleryClock(77)==77);
    argc=3;gallery();assert(AW_DayGalleryClock(77)==77);
    argc=1;gallery();argc=2;arg="off";gallery();assert(AW_DayGalleryClock(77)==77);
    argc=1;gallery();gallery();assert(AW_DayGalleryClock(77)==77);
    gallery();strcpy(sv.name,"sn012");assert(AW_DayGalleryClock(77)==77);
    gallery();cls.state=ca_disconnected;assert(AW_DayGalleryClock(77)==77);cls.state=ca_connected;
    interior=1;gallery();assert(AW_DayGalleryClock(77)==77);interior=0;
    cycle->value=0;gallery();AW_WaitTick();assert(AW_WaitKey(K_ESCAPE) && cycle->value==0);
    gallery();sv.active=0;AW_WaitTick();sv.active=1;assert(AW_DayGalleryClock(77)==77);
    assert(!memcmp(&saved,&aw_state,sizeof saved));
    /* dbg 24hrcycle: one clock hour per step, each shown for the given seconds;
     * 24 steps end at the same hour the next day. Esc, off, a stopped game and
     * bad input stop or refuse it. Automatic time is off to isolate the steps. */
    assert(hourcycle);AW_StateReset();assert(AW_ClockEnsure());date(427,8,16,9,0);
    cycle->value=0;host_frametime=.25;argc=1;key_dest=key_console;hourcycle();assert(key_dest==key_game);
    for(i=0;i<3;i++)AW_WaitTick();date(427,8,16,9,0);
    AW_WaitTick();date(427,8,16,10,0);
    for(i=0;i<23*4;i++)AW_WaitTick();date(427,8,17,9,0);
    for(i=0;i<8;i++)AW_WaitTick();date(427,8,17,9,0);
    argc=2;arg="2";hourcycle();for(i=0;i<7;i++)AW_WaitTick();date(427,8,17,9,0);
    AW_WaitTick();date(427,8,17,10,0);
    key_dest=key_console;for(i=0;i<16;i++)AW_WaitTick();key_dest=key_game;date(427,8,17,10,0);
    assert(AW_WaitKey(K_ESCAPE));for(i=0;i<16;i++)AW_WaitTick();date(427,8,17,10,0);
    saved=aw_state;arg="0.1";hourcycle();arg="61";hourcycle();arg="x";hourcycle();argc=3;hourcycle();
    for(i=0;i<16;i++)AW_WaitTick();assert(!memcmp(&saved,&aw_state,sizeof saved));
    argc=2;arg="1";hourcycle();arg="off";hourcycle();for(i=0;i<16;i++)AW_WaitTick();
    assert(!memcmp(&saved,&aw_state,sizeof saved));
    arg="1";hourcycle();sv.active=0;AW_WaitTick();sv.active=1;for(i=0;i<16;i++)AW_WaitTick();
    assert(!memcmp(&saved,&aw_state,sizeof saved));
    restricted=1;argc=1;hourcycle();for(i=0;i<16;i++)AW_WaitTick();restricted=0;
    assert(!memcmp(&saved,&aw_state,sizeof saved));
    /* dbg lightgallery: Up/Down choose a row, Left/Right change it, Esc closes.
     * Time is a preview only (the saved clock is untouched); lamps and glow
     * rebuild the surface cache; refused during the intro. */
    emissive_var.value=1; /* the game default; the stub cvar is not registered */
    assert(lightgallery);saved=aw_state;argc=1;key_dest=key_console;lightgallery();assert(key_dest==key_game);
    assert(AW_DayGalleryClock(77)==77);
    assert(AW_WaitKey(K_RIGHTARROW) && night_light_var.value==1);
    for(i=0;i<7;i++)assert(AW_WaitKey(K_DOWNARROW)); /* Time is row 7 (after Hue) */
    assert(AW_WaitKey(K_RIGHTARROW) && AW_DayGalleryClock(77)==330*60000);
    assert(AW_WaitKey(K_LEFTARROW) && AW_DayGalleryClock(77)==77);
    assert(AW_WaitKey(K_LEFTARROW) && AW_DayGalleryClock(77)==0);
    for(i=0;i<5;i++)assert(AW_WaitKey(K_UPARROW)); /* back to Lamps */
    i=cache_flushes;assert(AW_WaitKey(K_RIGHTARROW) && r_lamps==0 && cache_flushes==i+1);
    assert(AW_WaitKey(K_DOWNARROW) && AW_WaitKey(K_RIGHTARROW) && emissive_var.value==0 && cache_flushes==i+2);
    assert(AW_WaitKey(K_ESCAPE) && AW_DayGalleryClock(77)==77 && !AW_WaitKey(K_UPARROW));
    assert(!memcmp(&saved,&aw_state,sizeof saved));
    r_lamps=1;emissive_var.value=1;night_light_var.value=0;
    restricted=1;lightgallery();assert(AW_DayGalleryClock(77)==77 && !AW_WaitKey(K_UPARROW));restricted=0;
    argc=2;arg="off";lightgallery();argc=1;
    cycle->value=1;host_frametime=1;
    rest_and_wait();
    debug_rest_and_wait();
    rest_healed();
    rest_end_lines();
    tour_camera();night_tour_camera();daynight_hold();
    AW_StateReset();for(i=0;i<31;i++){char name[32];sprintf(name,"full%ld",(long)i);AW_StateSet(&aw_state,AW_GLOBAL,name,i);}
    saved=aw_state;assert(!AW_ClockEnsure() && !memcmp(&saved,&aw_state,sizeof(saved)));
    /* A full state cannot take the clock; the hold leaves it untouched. */
    argc=2;arg="off";daynight();AW_WaitTick();assert(AW_DayNightFrozen() && !memcmp(&saved,&aw_state,sizeof(saved)));
    return 0;
}
