/* SPDX-License-Identifier: GPL-2.0-or-later
 * The regions' random sounds (REGION-AMBIENT-SOUNDS-SILENT-70, v0.0.70): the winds, howls, rocks and rumbles of
 * Vvardenfell's regions, the wilderness calls of Solstheim's. Rules from OpenMW 0.53, read, not copied
 * (apps/openmw/mwsound/regionsoundselector.cpp getNextRandom, soundmanagerimp.cpp updateRegionSound):
 *   - outdoors only (an exterior cell, or a district the game treats as outdoors), the region of the player's cell
 *     (aw_weather.c AW_WeatherPlayerRegion); a cell without a region and a room play none;
 *   - while a region sound plays no other starts and the time does not run (one at a time); then, once the time since
 *     the last roll reaches the wait, a new wait is drawn between AW_REGIONSND_MIN and AW_REGIONSND_MAX seconds and the
 *     region's list is walked in its record's order: the first sound whose roll 0..99 is under its chance plays, once,
 *     with no place, at its record's volume through OpenMW's curve; none passing: silence until the next roll. The
 *     first roll comes at the first frame outdoors (OpenMW starts with no wait). A room does not stop one playing.
 * The lists are the builder's (id1/mwscript.awm RSND, tools/mwscript/regionsound.py), the route the area sounds' 2D
 * one-shots (aw_arealoop.h): the six-sound budget, never one of the eight entity channels, so never a voice, a
 * footstep or a door cut.
 * Memory: the next roll's sound is rolled at the roll before and its sample held from then (AW_AreaLoopHold: read then,
 * in the frame of that roll, never in the mixer), so at most two region samples are in memory, the one playing and the
 * next: about 100 KB in Vvardenfell (the largest 58,698 bytes, a howl), up to 266 KB on Solstheim (BM Wilderness is 12 s,
 * 132,928 bytes); none in a room. Resident: 64 bytes (the 68040 object's data and bss, with the load generation the
 * list was read at). A region change rolls the next sound again for the new region; so does a load of the scripts'
 * file in the same region (REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70, read_list below).
 * No game state: nothing is saved and nothing needs the New Game reset (OpenMW keeps it in the sound manager too).
 * The setting: the area sounds' own (aw_area_sounds; off: no region sound, the samples released); dbg areasounds
 * status prints the region's line. */
#include "quakedef.h"
#include "aw_arealoop.h"
#include "aw_regionsnd.h"
#include "aw_weather.h"
#include "aw_weathersnd.h"
#include "aw_mwvm.h"

static int region=-1,first,count;       /* the region heard now (-1 none) and its rows of RSND */
static unsigned long list_generation;   /* the interpreter's load generation its rows were read at */
static float waited,wait;               /* OpenMW mTimePassed and mTimeToNextEnvSound (0: a roll at once) */
static int token;                       /* the region sound playing (OpenMW mCurrentRegionSound), 0 none */
static int next_rolled,next_row=-1;     /* the next roll's sound: rolled (1), its SNDS row (-1: silence) */
static sfx_t *next_sfx;static float next_level;
static unsigned long played,silent,unheard,entered;
static unsigned int rng=0x2F6B9A3Du;
static unsigned int next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}

static void release_next(void){
    if(next_sfx)AW_AreaLoopRelease(next_sfx);
    next_sfx=NULL;next_level=0;next_row=-1;next_rolled=0;
}
/* REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70: the region's rows, noted with the load generation they were read at (aw_mwvm.h
 * AW_MwvmLoadGeneration). A session's first region is entered before the scripts' file is loaded: the mixer runs
 * during the sign-on, the file comes at the first script tick (aw_mwhost.c AW_MwscriptTick), so the rows read then are
 * none. Read again once the generation moves (that load, a New Game's load again), never every frame: a region with no
 * list stays silent with one read, one compare a frame. The next roll's sample goes with the old rows. */
static void read_list(void){
    list_generation=AW_MwvmLoadGeneration();
    count=AW_MwvmRegionSounds(region,&first);
    release_next();
}
/* getNextRandom's walk of the region's list: the first row whose roll 0..99 is under its chance; -1 none (a row
 * whose sound has no converted file passes as the original's would, and is silence) */
static int pick(void){
    int i,chance,row;
    for(i=0;i<count;i++){
        row=AW_MwvmRegionSound(first+i,&chance);
        if((int)(next_random()%100u)<chance)return row;
    }
    return -1;
}
/* the next roll's sound, rolled now, its sample held from now on: the roll itself never reads from disk */
static void roll_ahead(void){
    int row=pick();
    if(next_rolled && row==next_row)return;   /* the same sound: its sample stays held */
    if(next_sfx)AW_AreaLoopRelease(next_sfx);
    next_sfx=NULL;next_level=0;next_row=row;next_rolled=1;
    if(row>=0 && (next_sfx=AW_MwscriptSoundSfx(row,&next_level))!=NULL && !AW_AreaLoopHold(next_sfx))next_sfx=NULL;
}
void AW_RegionSoundFrame(float dt){
    int r=AW_AreaLoopOn()?AW_WeatherPlayerRegion():-1;
    if(!(dt>0))dt=0;   /* a NaN too */
    if(r<0){
        /* a room, a cell without a region, the area sounds off: no new region sound, its sample released; the time
         * does not run (OpenMW returns before the selector); one playing plays out */
        if(region>=0 || next_rolled)release_next();
        region=-1;return;
    }
    if(r!=region){region=r;read_list();entered++;}
    else if(list_generation!=AW_MwvmLoadGeneration())read_list();   /* the same region: not entered again */
    if(!next_rolled)roll_ahead();
    if(token && AW_AreaLoopOncePlaying(token))return;   /* one at a time, its time not counted */
    token=0;
    waited+=dt;
    if(waited<wait)return;
    waited=0;
    wait=AW_REGIONSND_MIN+(AW_REGIONSND_MAX-AW_REGIONSND_MIN)*(float)((double)(next_random()>>8)/16777215.0);
    if(next_row>=0 && next_sfx){
        if((token=AW_AreaLoopOnce(next_sfx,next_level))!=0)played++;
        else unheard++;   /* six louder sounds have the channels, or every one-shot slot plays */
    }else silent++;
    roll_ahead();
}
void AW_RegionSoundPrint(void){
    Con_Printf("region sounds %s: ",AW_AreaLoopOn()?"on":"off (aw_area_sounds)");
    if(region<0)Con_Printf("no region here (a room, or a cell without one)");
    else Con_Printf("region %d (%d sounds), next roll in %.1f s, %s",region,count,(double)(wait>waited?wait-waited:0),
                    token && AW_AreaLoopOncePlaying(token)?"one playing":next_row>=0?"the next sound held":"silence next");
    Con_Printf("; session: %lu played, %lu rolls silent, %lu not heard (louder sounds), %lu regions entered\n",played,
               silent,unheard,entered);
}
void AW_RegionSoundInit(void){
    aw_arealoop_report=AW_RegionSoundPrint;
}
