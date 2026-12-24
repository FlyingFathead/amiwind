/* SPDX-License-Identifier: GPL-2.0-or-later
 * Region weather (SKY-REDMOUNTAIN-BLUE-44, docs/DAY_NIGHT_AND_SKY.md "Region weather"): every
 * exterior region draws the weather its REGN record's chances give it, with the
 * sky and fog colours of that weather (world/region-weather.aww, written by the
 * builder from the game's records and Morrowind.ini). Rules from OpenMW file
 * apps/openmw/mwworld/weather.cpp (read, not copied): a roll 1..100 against the
 * running sum of the chances picks the weather, a chance list that does not
 * reach the roll gives Clear; a region's weather is chosen again every "Hours
 * Between Weather Changes" game hours; walking into another region moves to its
 * weather at that weather's Transition Delta (per real second); arriving by
 * teleport or a load switches at once. AmiWind's own choices: the roll is a
 * hash of the region and the game-hour period, so it needs no save field, and a
 * transition is drawn in AW_WEATHER_STEPS steps so the sky tables are rebuilt
 * at most that often.
 */
#ifndef AW_WEATHER_H
#define AW_WEATHER_H
#define AW_WEATHERS 10
#define AW_WEATHER_CLEAR 0
#define AW_WEATHER_BLIGHT 7
#define AW_WEATHER_REGIONS 256
#define AW_WEATHER_STEPS 16
#define AW_WEATHER_PATH "world/region-weather.aww"
/* Two table versions: AWW1 (sky and fog stops, 32 bytes per weather) and AWW2
 * (WEATHER-AMBIENT-SUN-UNUSED-51: also the Ambient and Sun colour stops of
 * Morrowind.ini, 56 bytes per weather). An AWW1 table lights the land as before. */
#define AW_WEATHER_LOOK_V1 32
#define AW_WEATHER_LOOK_V2 56
typedef struct {
    unsigned char sky[4][3],fog[4][3]; /* day, sunrise, sunset, night (r_sky.c stop order) */
    unsigned char ambient[4][3],sun[4][3]; /* AWW2 only: Ambient / Sun Day, Sunrise, Sunset, Night Color */
    int delta_milli;                   /* Transition Delta x 1000, per real second */
    int glare;                         /* Glare View x 100 */
} aw_weather_look_t;
typedef struct {
    int regions,hours,light;           /* light: the table carries ambient and sun stops (AWW2) */
    aw_weather_look_t look[AW_WEATHERS];
    unsigned char chances[AW_WEATHER_REGIONS][AW_WEATHERS];
} aw_weather_table_t;
/* The blended look the sky tables use: stops, strength 0..AW_WEATHER_STEPS of
 * the non-clear weather (0 = today's clear sky, unchanged) and glare 0..100;
 * the blended ambient and sun stops with the clear weather's beside them, so
 * the land's light can follow the weather relative to the clear look the
 * engine's own day/night light already draws (light 0: no light stops). */
typedef struct {
    unsigned char sky[4][3],fog[4][3];
    unsigned char ambient[4][3],sun[4][3],clear_ambient[4][3],clear_sun[4][3];
    int strength,glare,light;
} aw_weather_blend_t;
/* The land's light under a weather (WEATHER-AMBIENT-SUN-UNUSED-51): rule from
 * OpenMW file apps/openmw/mwworld/weather.cpp (read, not copied): exteriors are
 * lit by the weather's ambient colour plus its sun colour, each blended between
 * the time-of-day stops. The engine's baked light already holds the clear
 * weather, so the land takes the RATIO of the weather's light to the clear
 * weather's: per channel (ambient + sun x AW_WEATHER_SUN_SHARE/256) against the
 * same sum of Clear, in 1/256 (256 = unchanged), clamped. The sun counts at its
 * average share on lit ground (half). */
#define AW_WEATHER_SUN_SHARE 128
#define AW_WEATHER_TONE_MIN 32
#define AW_WEATHER_TONE_MAX 384
void AW_WeatherLightTone(const aw_weather_blend_t *blend,int a,int b,int mix,int *tone);

/* The weather in effect at the player (SKY-REDMOUNTAIN-BLUE-44, 46): rules from OpenMW file
 * apps/openmw/mwworld/weather.cpp (read, not copied). A new weather (another region walked into, a
 * new period) starts a transition when none runs; while one runs it is queued and starts when the
 * running one ends (addWeatherTransition), never a jump back. A cell without a region keeps the
 * weather it had (updateWeatherRegion ignores an empty region). Only an arrival (the first frame, a
 * jump of over half a cell: travel, a door to elsewhere, a load; or a wait, rest or travel of an hour
 * or more of game time) puts the weather there at once (playerTeleported / advanceTime); a walked
 * crossing into another frame map, however long its load, is not an arrival. */
#define AW_WEATHER_NONE (-1)
#define AW_WEATHER_ARRIVAL_UNITS 4096.0  /* half a cell (8,192 original units) */
#define AW_WEATHER_ARRIVAL_HOURS 1
typedef struct {
    int current,next,queued;   /* next/queued AW_WEATHER_NONE when no transition runs or waits */
    double progress;           /* 0..1 of current -> next */
    int region;                /* the last region with a name, -1 none yet */
} aw_weather_state_t;

/* The scripts' weather (MWSCRIPT-COMPLETE-LANDMARK): rules from OpenMW 0.51 apps/openmw/mwscript/skyextensions.cpp
 * OpChangeWeather / OpModRegion and apps/openmw/mwworld/weather.cpp WeatherManager::changeWeather / modRegion,
 * RegionWeather::setWeather / setChances (read, not copied). ChangeWeather sets a region's weather until the region's
 * next weather change (here: the end of its period); ModRegion replaces the region's chances for the rest of the game
 * (those given, each 0..100, and none for the weathers past them: v0.0.68, MODREGION-KEEPS-UNGIVEN-CHANCES-68), and a
 * weather the new chances still allow stays until that change, else the new chances choose. The player in
 * that region moves to it as to any new weather (a transition, queued behind a running one). One row per changed
 * region, AW_WEATHER_SCRIPT_ROWS at most: a guard above the regions of the three masters (16: nine of Vvardenfell, one
 * of Mournhold, six of Solstheim; was 8, under them, SAVE-STATE-FIXED-CAPS-66), never reached since a region has one
 * row; saved in the scripts' block (AWWR) and emptied by New Game and every save load. */
#define AW_WEATHER_SCRIPT_ROWS 32
typedef struct {
    int count;
    struct {short region;signed char weather;unsigned char has_chances;int period;unsigned char chances[AW_WEATHERS];}
        row[AW_WEATHER_SCRIPT_ROWS];
} aw_weather_script_t;
void AW_WeatherScriptReset(aw_weather_script_t *s);
int AW_WeatherScriptChange(aw_weather_script_t *s,const aw_weather_table_t *t,int region,int weather,int period);
int AW_WeatherScriptModRegion(aw_weather_script_t *s,const aw_weather_table_t *t,int region,const int *chances,int n,
                              int period);
/* the region's weather of the moment with the scripts' changes (AW_WeatherOfRegion without them) */
int AW_WeatherScripted(const aw_weather_script_t *s,const aw_weather_table_t *t,int region,int days,int milliseconds);
/* the region's chances in effect (the scripts' when changed), NULL for a region the table has not */
const unsigned char *AW_WeatherChancesOf(const aw_weather_script_t *s,const aw_weather_table_t *t,int region);
int AW_WeatherScriptExport(const aw_weather_script_t *s,unsigned char *out,int capacity);
int AW_WeatherScriptImport(aw_weather_script_t *s,const unsigned char *p,int bytes);
/* Runtime (aw_weather.c): the calls of ChangeWeather and ModRegion (1 kept), the save block and its reset */
int AW_WeatherChangeByScript(int region,int weather);
int AW_WeatherModRegionByScript(int region,const int *chances,int n);
int AW_WeatherScriptSave(unsigned char *out,int capacity);
int AW_WeatherScriptLoad(const unsigned char *p,int bytes);
void AW_WeatherScriptClear(void);
/* The console's ChangeWeather and ModRegion (v0.0.68, MW-CONSOLE-COMMANDS-62; aw_mwhost.c console_weather): the
 * weather dbg weather forces (-1 none: the region's weather shows); a region's chances in effect (the scripts' when
 * changed), NULL without the table or for a region it has not; the region's id in the compiled scripts' region table
 * (aw_mwhost.c, id1/mwscript.awm RGNS: the catalogue's order), 0 when unknown (no table: an older file) */
int AW_WeatherForced(void);
const unsigned char *AW_WeatherRegionChances(int region);
int AW_MwscriptRegionId(int region,char *out,int capacity);

/* Pure rules (aw_weather_rules.c, host-tested). */
void AW_WeatherForce(aw_weather_state_t *s,int weather);
void AW_WeatherAddTransition(aw_weather_state_t *s,int weather);
void AW_WeatherAdvance(aw_weather_state_t *s,const aw_weather_table_t *table,double seconds);
int AW_WeatherRegionKeep(aw_weather_state_t *s,int region);
int AW_WeatherIsArrival(int have_last,double dx,double dy,long hours_passed);
/* the whole hours of game time from one clock reading (days, milliseconds of the day) to the next, -1 back */
long AW_WeatherHoursPassed(int days_then,int ms_then,int days_now,int ms_now);
int AW_WeatherChoose(const unsigned char *chances,int count,int roll);
int AW_WeatherRoll(int region,int period);
int AW_WeatherPeriod(int days,int milliseconds,int hours);
int AW_WeatherParse(const unsigned char *raw,long size,aw_weather_table_t *out);
int AW_WeatherOfRegion(const aw_weather_table_t *table,int region,int days,int milliseconds);
void AW_WeatherBlend(const aw_weather_table_t *table,int from,int to,int step,aw_weather_blend_t *out);
int AW_WeatherIndex(const char *name);
/* Storms (ACTOR-STORM-POSE-51): rules from OpenMW files apps/openmw/mwworld/weather.cpp and
 * apps/openmw/mwmechanics/character.cpp (read, not copied). An ash or blight storm blows outward from Red Mountain
 * (original units 25000, 70000) at the player's position; during a transition the weather being left counts until
 * half way, then the one arriving. An actor shields its eyes (idlestorm, torso and right arm) when it faces into the
 * wind: its forward direction against the storm's below -0.5.
 * v0.0.68 (SOL-WEATHER-SKY-SNOW-68): the blizzard is a storm too. OpenMW files/data-mw/scripts/omw/esmfallbacks.lua
 * makes a weather a storm when its Wind Speed passes the game setting fStromWindSpeed (0.7 in Morrowind.esm): Ashstorm,
 * Blight and Blizzard (.9 as Morrowind.ini ships it); scripts/omw/weather.lua turns only Ashstorm and Blight outward
 * from Red Mountain, so a blizzard blows along the weather's own direction, Weather::defaultDirection (0, 1): north.
 * Before, ash and blight only (no eye pose and no wind in a Solstheim blizzard). */
#define AW_WEATHER_ASH 6
#define AW_WEATHER_SNOW 8
#define AW_WEATHER_BLIZZARD 9
#define AW_WEATHER_RED_MOUNTAIN_X 25000.0f
#define AW_WEATHER_RED_MOUNTAIN_Y 70000.0f
int AW_WeatherIsStorm(int current,int next,double progress);
/* the storm weather in effect (as AW_WeatherIsStorm), AW_WEATHER_NONE when none */
int AW_WeatherStormOf(int current,int next,double progress);
/* the wind of storm WEATHER at an original-world position: ash and blight outward from Red Mountain
 * (AW_WeatherStormDirection), any other storm north (0, 1); 0 when there is none (no storm, at Red Mountain itself) */
int AW_WeatherStormDirectionOf(int weather,const float *source,float dir[2]);
/* The weather's fog depth and cloud speed (v0.0.68, SOL-WEATHER-SKY-SNOW-68): Morrowind.ini as it ships ([Weather NAME]
 * Land Fog Day Depth / Land Fog Night Depth, Cloud Speed). Rule from OpenMW file apps/openmw/mwrender/fogmanager.cpp
 * (read, not copied): the land fog runs from the view distance x (1 - depth) to the view distance, the depth blended
 * through the day (sunrise, day and sunset take the day depth, night the night depth) and through a transition
 * (mwworld/weather.cpp calculateTransitionResult); a blizzard (2.8) fogs the land from the eye. The engine's own fog
 * already draws Clear (aw_fog.c AW_FogDepths, 44 % to 100 % of the draw distance), so the weather scales that fog's span
 * by its depth against Clear's (.69), in 1/256 (256 = Clear, the table of before); the clouds run at the weather's Cloud
 * Speed against Clear's (1.25), in percent. Ashstorm and Blight keep Clear's fog (no shipped value at hand) and the
 * Red Mountain pull keeps its own cloud speed where it reaches (REDMOUNTAIN-SKY-55). aw_weather_look 0 (dbg weather
 * look off): one fog and one cloud speed for every weather, as before. */
#define AW_WEATHER_FOG_CLEAR 256
int AW_WeatherFogDepthOf(int weather,int stop);          /* the depth x 100 at time stop 0..3 (r_sky.c order) */
int AW_WeatherFogScale(int current,int next,int step,int a,int b,int mix);   /* stops a, b mixed by mix/32 */
int AW_WeatherCloudPercentOf(int weather);
int AW_WeatherCloudPercent(int current,int next,int step);
/* Runtime (aw_weather.c): this frame's fog scale at stops a, b, mix (AW_WEATHER_FOG_CLEAR without a weather drawn or
 * with aw_weather_look 0) and cloud percent (100 then) */
int AW_WeatherFogScaleAt(int a,int b,int mix);
int AW_WeatherCloudPercentNow(void);
/* The Red Mountain sky (REDMOUNTAIN-SKY-55, the DemoWind effect in the game; SKY-REDMOUNTAIN-BLUE-44): nearer the
 * mountain (the storm origin above) the sky, fog and land light are pulled toward the Blight weather's own colours,
 * before the Red Mountain region's border is reached, and the clouds speed up toward Blight's. The pull 0..
 * AW_WEATHER_STEPS: 0 from AW_WEATHER_MOUNTAIN_REACH units away (Ald'ruhn, about 40,800, keeps its region weather:
 * the maintainer, 2026-10-29, on the shots: "ald'ruhn is good with the region weather"),
 * rising linearly with the closeness (about 2 outside the Ghostfence at 35,000, 9 inside it at 23,000), full within
 * AW_WEATHER_MOUNTAIN_CRATER (the crater), where the sky also darkens by AW_WEATHER_MOUNTAIN_DARK/256. Our own choice, not the original's (the
 * original switches the sky at the region border); aw_redmountain 0 keeps the region weather alone. Cloud Speed as
 * Morrowind.ini ships it: Clear 1.25, Blight 9 (the ratio x100 below). */
#define AW_WEATHER_MOUNTAIN_REACH 38000.0f
#define AW_WEATHER_MOUNTAIN_CRATER 12000.0f
#define AW_WEATHER_MOUNTAIN_DARK 192
#define AW_WEATHER_MOUNTAIN_CLOUDS 720
#define AW_WEATHER_MOUNTAIN_FOG 128    /* the fog follows at half the pull (the far land takes the fog colour flat) */
int AW_WeatherMountainPull(const float *source);
void AW_WeatherMountainBlend(const aw_weather_table_t *table,int pull,aw_weather_blend_t *out);
/* Falling weather (WEATHER-RAIN): what falls in a weather (AW_PRECIP_*) and how strongly 0..AW_WEATHER_STEPS
 * during a transition: the leaving weather's fades out over the first half, the arriving weather's comes in over
 * the second (OpenMW mwworld/weather.cpp starts the rain once a transition passes its Rain Threshold, 0.6 as
 * Morrowind.ini ships it; read, not copied). */
#define AW_PRECIP_NONE 0
#define AW_PRECIP_RAIN 1
#define AW_PRECIP_HEAVY_RAIN 2
#define AW_PRECIP_ASH 3
#define AW_PRECIP_SNOW 4
#define AW_PRECIP_BLIZZARD 5
int AW_WeatherPrecipOf(int weather);
int AW_WeatherPrecip(int current,int next,double progress,int *strength);
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: 1 when WEATHER lets people take their carried lights out at night (OpenMW
 * files/data-mw/scripts/omw/esmfallbacks.lua 201-211, 318 canUseTorches, read by mwworld/weather.cpp useTorches
 * 1023-1028): clear, cloudy, foggy, overcast and the ash storm; not rain, thunder, blight, snow or a blizzard. Through
 * a transition the leaving weather's until half way, then the arriving one's (as AW_WeatherPrecip). */
int AW_WeatherTorchesOf(int weather);
int AW_WeatherTorches(int current,int next,double progress);
/* The weathers' sounds (WEATHER-SOUNDS-MISSING-68, v0.0.70; played by aw_weathersnd.c): rules from OpenMW 0.53
 * apps/openmw/mwworld/weather.cpp (read, not copied), the values Morrowind.ini ships ([Weather NAME] Rain Threshold,
 * Thunder Threshold, Thunder Frequency, Flash Decrement); the sound ids are the builder's (the WSND section of
 * id1/mwscript.awm, tools/mwscript/weathersound.py). calculateTransitionResult: the sounds are those of the weather in
 * effect, the one being left until the arriving one's Rain Threshold T (0.6 for rain and the thunderstorm; 0.5 for a
 * weather that gives none), the arriving one's from it; their volume is 1 - f/T before it and (f - T)/(1 - T) after (f the
 * transition's progress), 1 without a transition; update plays the weather's ambient loop and its rain loop at that
 * volume, with no place (2D), and none indoors (stopSounds). Weather::calculateThunder: a weather in effect by the share
 * R (1 alone, 1 - f the one being left, f the arriving one) at or past its Thunder Threshold strikes with the chance
 * Thunder Frequency x 10 / 60 x the frame's seconds x (R - threshold) / (1 - threshold); below it nothing strikes and its
 * flash is 0. A strike picks one of its four thunder sounds (0 the nearest .. 3 the farthest), plays it once with no
 * place at the record's volume, and adds 1 - 0.25 x that number to the flash, which falls by the Flash Decrement a
 * second; paused, nothing changes. As the game ships, only the thunderstorm has thunder (frequency 0.4: about four strikes
 * a minute; threshold 0.6; decrement 4). */
#define AW_WEATHER_THUNDERS 4
#define AW_WEATHER_SOUND_AMBIENT 0   /* the WSND row's six columns: the ambient loop, the rain loop, the four thunders */
#define AW_WEATHER_SOUND_RAIN 1
#define AW_WEATHER_SOUND_THUNDER 2
#define AW_WEATHER_SOUND_COLUMNS 6
int AW_WeatherRainThresholdMilli(int weather);       /* x 1000; 0: none given (OpenMW then takes 0.5) */
int AW_WeatherThunderFrequencyMilli(int weather);    /* x 1000; 0: no thunder */
int AW_WeatherThunderThresholdMilli(int weather);    /* x 1000 */
int AW_WeatherFlashDecrementMilli(int weather);      /* x 1000, a second */
/* the weather whose sounds play during CURRENT -> NEXT at PROGRESS 0..1 (NEXT AW_WEATHER_NONE: no transition), and
 * their LEVEL 0..1 */
int AW_WeatherSoundOf(int current,int next,double progress,double *level);
/* this frame's chance of a strike of WEATHER in effect by the share RATIO over SECONDS; 0 none */
double AW_WeatherThunderChance(int weather,double ratio,double seconds);
/* one frame of WEATHER's thunder at the share RATIO over SECONDS: ROLL 0..1 the frame's draw, DISTANCE 0..3 the sound of
 * the next strike (rolled ahead), FLASH its flash brightness (updated); DISTANCE when it strikes, else -1 */
int AW_WeatherThunderStep(int weather,double ratio,double seconds,double roll,int distance,double *flash);
/* The strike's flash drawn (THUNDER-FLASH-NOT-DRAWN-70, v0.0.70). OpenMW 0.53 mwworld/weather.cpp calculateWeatherResult
 * 1272-1292 (read, not copied) adds the flash brightness to the fog, ambient and sun colours, so the sky and the lit land
 * flare up and fall back with the Flash Decrement (4 a second: a nearest strike's 1 is gone in a quarter of a second).
 * AmiWind's own way to draw it, at no cost per pixel: a palette shift (view.c V_CalcPowerupCshift's slot when no magic
 * shell tints the view, under a script's fade; V_UpdatePalette moves the picture's 256 colours, as the damage flash
 * does) toward white by AW_WEATHER_FLASH_SHIFT / 256 a unit of flash, at most AW_WEATHER_FLASH_MAX / 256 (strikes close
 * together); the sky tables are never rebuilt for it. aw_weather_flash 0 (dbg weather flash off) leaves it undrawn. */
#define AW_WEATHER_FLASH_SHIFT 144
#define AW_WEATHER_FLASH_MAX 224
/* the shift 0..AW_WEATHER_FLASH_MAX (of 256) of a flash brightness FLASH (AW_WeatherThunderStep's; 0 none) */
int AW_WeatherFlashPercent(double flash);
/* the storm's direction at an original-world position (unit, x y); 0 at Red Mountain itself */
int AW_WeatherStormDirection(const float *source,float dir[2]);
/* 1 when an actor at yaw degrees (Quake: 0 = +x, 90 = +y; the original world's axes) faces into the storm. A converted
 * character faces its local +Y: its facing is its entity's yaw + 90 (aw_ambient.h), and that is the yaw to give here
 * (ACTOR-STORM-POSE-51, v0.0.70: the drawn entity's yaw was given, so the pose came side-on to the wind). */
int AW_WeatherFacesStorm(float yaw,const float dir[2]);
/* The storm pose's clock (ACTOR-STORM-POSE-51, v0.0.70). Rule from OpenMW 0.53 apps/openmw/mwmechanics/character.cpp
 * updateIdleStormState 1180-1220 and its playBlendedAnimation("idlestorm", Priority_Storm, Torso | RightArm, ...,
 * "start", "stop", loops, loopfallback) (read, not copied): an actor free of upper-body work and out of the water that
 * faces into the storm plays its idlestorm group from the start key (the hand comes up), then loops between its loop
 * keys (the hand held over the eyes) while it still faces into the storm; once it no longer does (the storm ends, it
 * turns away) the loop it is in plays to its end and the group on to its stop key (the hand comes down), unless it
 * faces into the storm again before that loop ends; an upper-body action or the water stops it at once (disable). An
 * actor without the group skips it. WANT each step: AW_STORM_POSE_PLAY (faces into it), AW_STORM_POSE_END (does not),
 * AW_STORM_POSE_CUT (busy or swimming). The game's humanoid tables (8 frames a second): start 0, loop start +2 (the
 * hand up in a quarter of a second), loop stop +23, stop +24; the loop is the hand held still. One clock per actor. */
#define AW_STORM_POSE_CUT (-1)
#define AW_STORM_POSE_END 0
#define AW_STORM_POSE_PLAY 1
#define AW_STORM_POSE_LOOP_STEP 7   /* the hold posed every 7th frame: 3 poses for the 21 of the humanoid loop */
typedef struct {float t;unsigned char on,tail;} aw_storm_pose_t;
/* one step of SECONDS (a stall counts at most a second) of clock P with WANT over the group's keys START <= LOOP_START
 * <= LOOP_STOP <= STOP (table frames) at RATE frames a second: the whole frame to pose, or -1 when the pose is off */
int AW_WeatherStormPoseStep(aw_storm_pose_t *p,int want,float seconds,int start,int loop_start,int loop_stop,int stop,
                            float rate);
extern const char *const aw_weather_names[AW_WEATHERS];

/* Runtime (aw_weather.c). */
void AW_WeatherInit(void);
/* The look for this frame at the player's exterior position; returns a key that
 * changes whenever the look changes (0 = clear, nothing to blend). */
int AW_WeatherFrame(int days,int milliseconds,aw_weather_blend_t *out);
/* 1 when the weather lights the land too (aw_weather 1, the default); 0 for aw_weather 2 (sky and fog only). */
int AW_WeatherLightOn(void);
/* The Red Mountain pull of this frame (0..AW_WEATHER_STEPS; REDMOUNTAIN-SKY-55): the clouds speed up with it. */
int AW_WeatherMountainLevel(void);
/* 1 with the storm's direction while an ash or blight storm blows at the player this frame (exteriors, region
 * weather on; set by AW_WeatherFrame, so it follows the sky). */
int AW_WeatherStorm(float dir[2]);
/* What falls at the player this frame (AW_PRECIP_*, strength 0..AW_WEATHER_STEPS); AW_PRECIP_NONE indoors. */
int AW_WeatherFalling(int *strength);
/* 1 when the weather at the player this frame lets people take their carried lights out (AW_WeatherTorches; 1 without
 * a weather drawn: the clear sky's) */
int AW_WeatherTorchesNow(void);
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70): the sun's visibility through the weather in effect, 0..1, for a
 * vampire's Sun Damage (OpenMW 0.53 mwworld/weather.cpp getSunVisibility 1041-1055: the weather's Glare View, toward
 * the next weather's during a transition; here blended by the transition's progress, as the sky is). Clear's 1 without
 * the weather table or with the clear sky drawn everywhere (aw_weather 0). Read while it lasts, indoors too (the
 * caller gives no sun indoors). */
float AW_WeatherSunVisibility(void);
/* GetCurrentWeather (OpenMW 0.51 skyextensions.cpp OpGetCurrentWeather, weather.cpp: the weather in effect, the one
 * being left while a transition runs; kept indoors): its number in aw_weather_names' order, the original's (0 clear
 * .. 9 blizzard). MWSCRIPT-SMALL-FUNCTIONS-62. */
int AW_WeatherCurrent(void);
/* The weathers' sounds (aw_weathersnd.c, WEATHER-SOUNDS-MISSING-68): 1 with the weather in effect (current, the next
 * one or AW_WEATHER_NONE, the transition's progress) while the player is outdoors with the region weather on and its
 * table read; 0 in a room (OpenMW weather.cpp update: the weather's sounds stop indoors), with aw_weather 0 or without
 * the table. The weather as the last exterior frame left it (the sky's AW_WeatherFrame moves it on). */
int AW_WeatherSoundState(int *current,int *next,double *progress);
/* The regions' random sounds (aw_regionsnd.c, REGION-AMBIENT-SOUNDS-SILENT-70): the region catalogue index of the
 * player's cell outdoors (a district the game treats as outdoors included), -1 in a room or a cell without a region */
int AW_WeatherPlayerRegion(void);
/* aw_atmos.c: the falling weather and the mesh smoke (WEATHER-RAIN, MESH-PARTICLE-EMITTERS); the update runs each
 * client frame after CL_UpdateTEnts (cl_main.c), the init with the weather's (r_sky.c). */
void AW_AtmosInit(void);
void AW_AtmosUpdate(void);
#endif
