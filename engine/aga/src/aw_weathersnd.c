/* SPDX-License-Identifier: GPL-2.0-or-later
 * The weathers' sounds (WEATHER-SOUNDS-MISSING-68, v0.0.70). The rules are aw_weather.h's (AW_WeatherSoundOf,
 * AW_WeatherThunderStep: OpenMW 0.53 apps/openmw/mwworld/weather.cpp, read, not copied), the sound rows the builder's
 * (id1/mwscript.awm WSND, tools/mwscript/weathersound.py: Morrowind.ini's sound ids as the game ships them), the route
 * aw_arealoop.c's 2D sources: the weather's ambient loop and its rain loop on the two 2D loops, a strike's thunder a
 * one-shot, all on the one budget of the area sounds (the six loudest different sounds at the player), never on one of
 * the eight entity channels, so never a voice, a footstep or a door cut. Once a frame from the mixer's frame
 * (aw_arealoop_before), before the choice of what is mixed:
 *   - outdoors with a weather (aw_weather.c AW_WeatherSoundState): the weather in effect and its level; a new sound
 *     (the arriving weather past its Rain Threshold, an arrival) is held, its sample read then, and the old one released,
 *     freed once its channel has faded out; the level follows the transition every frame;
 *   - the thunder of each weather in effect that has thunder, at its share: the next strike's sound (one of the four) is
 *     rolled ahead, so only its sample is in memory; a strike plays it once and rolls the next; no strike while the game
 *     is paused (a menu, the console, a modal window: OpenMW's isPaused);
 *   - in a room, with the region weather off, aw_weather_sounds 0 or the area sounds off: no weather sound and its
 *     samples released (OpenMW WeatherManager::update: stopSounds indoors).
 * Memory, from the samples as the build converts them (8-bit, 11,025 Hz; v0.0.70-dev3's media catalogue): Rain 74,570
 * bytes, rain heavy 52,046, Ashstorm 48,334, Blight 53,198, BM Blizzard 48,946; the four thunders 35,178 to 60,284. At
 * most one weather's loop and, in a thunderstorm, its rain loop plus one thunder sample (and the one playing out): about
 * 170 KB at the most, only while it is heard; none in a room. Resident here: 120 bytes. No game state: nothing is saved
 * and nothing needs the New Game reset (the weather itself is aw_weather.c's).
 * Setting: aw_weather_sounds (default 1, saved; dbg weather sounds on|off); dbg weather prints what plays.
 * THUNDER-FLASH-NOT-DRAWN-70 (v0.0.70): the strike's flash is drawn too, as a palette shift toward white (aw_weather.h
 * AW_WeatherFlashPercent) that view.c V_CalcPowerupCshift takes through aw_view_flash when no magic shell tints the view
 * (the script's fade stays the last shift over it), set every frame from the flash brightness; none in a room, while
 * the game is paused and with aw_weather_flash 0 (saved, default 1; dbg weather flash on|off). The strikes are rolled
 * with the weather's sounds off too (OpenMW strikes whatever the volume): then only the flash shows. 4 bytes resident,
 * no game state. */
#include "quakedef.h"
#include "aw_weather.h"
#include "aw_arealoop.h"
#include "aw_weathersnd.h"
#include "aw_regionsnd.h"
#include "aw_mwvm.h"

static cvar_t weather_sounds={"aw_weather_sounds","1",true};
static cvar_t weather_flash={"aw_weather_flash","1",true};
/* a WSND row resolved: the SNDS row, its sample (held while set) and its record's volume through OpenMW's curve */
typedef struct {int row;sfx_t *sfx;float record;} wsound_t;
/* the ambient loop (2D loop 0), the rain loop (1); the third 2D loop is the camera's underwater loop (aw_breath.c) */
static wsound_t loops[2]={{-1,NULL,0},{-1,NULL,0}};
static wsound_t thunder={-1,NULL,0};                                /* the next strike's sound */
static int next_distance=-1;                                        /* its number 0..3, -1 not rolled */
static int playing_weather=-1;static float playing_level;           /* what plays now (dbg weather) */
static double flash[AW_WEATHERS];
static unsigned long strikes,strikes_unheard;
static unsigned int rng=0x9E3779B9u;
static unsigned int next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static double next_roll(void){return (double)(next_random()>>8)/16777216.0;}   /* 0 <= roll < 1 */

/* W plays the SNDS row ROW: a new row releases the old sample (freed once its channel fades out) and holds the new */
static void set_row(wsound_t *w,int row){
    if(row==w->row)return;
    if(w->sfx)AW_AreaLoopRelease(w->sfx);
    w->row=row;w->sfx=NULL;w->record=0;
    if(row>=0 && (w->sfx=AW_MwscriptSoundSfx(row,&w->record))!=NULL && !AW_AreaLoopHold(w->sfx))w->sfx=NULL;
}
static int thunder_possible(int weather,double share){
    return weather>=0 && weather<AW_WEATHERS && AW_WeatherThunderFrequencyMilli(weather)>0 &&
           share>=AW_WeatherThunderThresholdMilli(weather)/1000.0;
}
/* one frame of WEATHER's thunder at SHARE: the next strike's sound held first, so a strike never reads from disk; with
 * the sounds off (SOUNDS 0) the strike still comes and flashes, silent, and no sample is held */
static void thunder_frame(int weather,double share,float dt,int sounds){
    int struck;
    if(weather<0 || weather>=AW_WEATHERS)return;
    if(thunder_possible(weather,share)){
        if(next_distance<0)next_distance=(int)(next_random()%AW_WEATHER_THUNDERS);
        set_row(&thunder,sounds?AW_MwvmWeatherSound(weather,AW_WEATHER_SOUND_THUNDER+next_distance):-1);
    }
    struck=AW_WeatherThunderStep(weather,share,dt,next_roll(),next_distance<0?0:next_distance,&flash[weather]);
    if(struck<0)return;
    strikes++;
    if(sounds && (!thunder.sfx || !AW_AreaLoopOnce(thunder.sfx,thunder.record)))strikes_unheard++;
    /* the next strike's sound: rolled now and held (the one just struck is released: freed once it has played) */
    next_distance=(int)(next_random()%AW_WEATHER_THUNDERS);
    set_row(&thunder,sounds?AW_MwvmWeatherSound(weather,AW_WEATHER_SOUND_THUNDER+next_distance):-1);
}
/* THUNDER-FLASH-NOT-DRAWN-70: the flash's palette shift of this frame, 0..AW_WEATHER_FLASH_MAX (view.c takes it through
 * aw_view_flash; V_UpdatePalette reloads the palette only while it changes: a strike's quarter of a second) */
static int flash_percent;
static void flash_shift(void){
    flash_percent=weather_flash.value>0?AW_WeatherFlashPercent(AW_WeatherFlash()):0;
}
/* the game is paused (a menu, the console, a modal window: OpenMW's isPaused): no strike, and the area route's timed
 * one-shots (an animated object's sound keys, aw_arealoop.h) stand still as OpenMW's animations do */
static int world_paused(void){
    return sv.paused || cl.paused || AW_ModalWorldFrozen() || (svs.maxclients==1 && key_dest!=key_game);
}
static void silence(void){
    int w;
    set_row(&loops[0],-1);set_row(&loops[1],-1);set_row(&thunder,-1);next_distance=-1;
    AW_AreaLoopFlat(0,NULL,0);AW_AreaLoopFlat(1,NULL,0);
    playing_weather=-1;playing_level=0;
    for(w=0;w<AW_WEATHERS;w++)flash[w]=0;
    flash_shift();   /* THUNDER-FLASH-NOT-DRAWN-70: no flash in a room */
}
static void weather_sound_frame(float dt){
    int current,next,w,sounds,paused;double progress,level=0,share;
    if(!AW_WeatherSoundState(&current,&next,&progress)){silence();return;}   /* a room, no weather: no sound, no flash */
    sounds=weather_sounds.value>0 && AW_AreaLoopOn();
    if(sounds){
        /* the loops of the weather in effect at its level (calculateTransitionResult, WeatherManager::update) */
        w=AW_WeatherSoundOf(current,next,progress,&level);
        set_row(&loops[0],AW_MwvmWeatherSound(w,AW_WEATHER_SOUND_AMBIENT));
        set_row(&loops[1],AW_MwvmWeatherSound(w,AW_WEATHER_SOUND_RAIN));
        AW_AreaLoopFlat(0,loops[0].sfx,(float)level*loops[0].record);
        AW_AreaLoopFlat(1,loops[1].sfx,(float)level*loops[1].record);
        playing_weather=w;playing_level=(float)level;
    }else{
        /* the sounds off: the loops silent and their samples given back; the thunder below still strikes and flashes */
        set_row(&loops[0],-1);set_row(&loops[1],-1);
        AW_AreaLoopFlat(0,NULL,0);AW_AreaLoopFlat(1,NULL,0);
        playing_weather=-1;playing_level=0;
    }
    /* the thunder (calculateWeatherResult 1276-1287): the weather being left by 1 - f, the arriving one by f */
    share=next==AW_WEATHER_NONE?1.0:1.0-progress;
    for(w=0;w<AW_WEATHERS;w++)if(w!=current && w!=next)flash[w]=0;
    if(!thunder_possible(current,share) && !(next!=AW_WEATHER_NONE && thunder_possible(next,progress))){
        set_row(&thunder,-1);next_distance=-1;
        if(current>=0 && current<AW_WEATHERS)flash[current]=0;
        if(next>=0 && next<AW_WEATHERS)flash[next]=0;
        flash_shift();
        return;
    }
    paused=world_paused();   /* OpenMW isPaused: no new strike, the flash as it is */
    if(!paused){
        thunder_frame(current,share,dt,sounds);
        if(next!=AW_WEATHER_NONE)thunder_frame(next,progress,dt,sounds);
    }
    flash_shift();
}
/* the outdoor 2D sounds' frame on the area route: the regions' random sounds (aw_regionsnd.c,
 * REGION-AMBIENT-SOUNDS-SILENT-70), then the weather's */
static void outdoor_frame(float dt){
    AW_RegionSoundFrame(dt);
    weather_sound_frame(dt);
}
double AW_WeatherFlash(void){
    double f=0;int w;
    for(w=0;w<AW_WEATHERS;w++)f+=flash[w];
    return f;
}
/* view.c aw_view_flash (THUNDER-FLASH-NOT-DRAWN-70): white at the flash's share while one shows; none while the game is
 * paused (a window, the console: the picture's shifts colour the windows too, and a held flash would stay lit under
 * them; the flash itself is kept, as OpenMW keeps it, and shows again when play goes on) */
static int flash_tint(int rgb[3],int *percent){
    if(flash_percent<=0 || world_paused())return 0;
    rgb[0]=rgb[1]=rgb[2]=255;*percent=flash_percent;
    return 1;
}
void AW_WeatherSoundPrint(void){
    Con_Printf("; sounds %s",weather_sounds.value>0?"on":"off");
    if(playing_weather>=0 && (loops[0].sfx || loops[1].sfx))
        Con_Printf(": %s's%s%s at %ld%%",aw_weather_names[playing_weather],loops[0].sfx?" ambient loop":"",
                   loops[1].sfx?" rain loop":"",(long)(playing_level*100+0.5f));
    if(strikes || thunder.sfx)Con_Printf(", thunder %lu strikes (%lu not heard), flash %ld/100",strikes,strikes_unheard,
                                         (long)(AW_WeatherFlash()*100+0.5));
    /* THUNDER-FLASH-NOT-DRAWN-70: the flash's palette shift now, of 256 */
    Con_Printf("; flash %s, shift %ld/256",weather_flash.value>0?"drawn":"off",(long)flash_percent);
}
extern int (*aw_view_flash)(int rgb[3],int *percent);   /* view.c */
void AW_WeatherSoundInit(void){
    Cvar_RegisterVariable(&weather_sounds);
    Cvar_RegisterVariable(&weather_flash);
    aw_view_flash=flash_tint;          /* the strike's flash on the picture (THUNDER-FLASH-NOT-DRAWN-70) */
    aw_arealoop_before=outdoor_frame;
    aw_arealoop_paused=world_paused;   /* ACTIVATOR-OWN-SOUND-SILENT-70: the timed one-shots' clocks */
    AW_RegionSoundInit();
}
