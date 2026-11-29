/* SPDX-License-Identifier: GPL-2.0-or-later
 * The regions' random sounds (REGION-AMBIENT-SOUNDS-SILENT-70, aw_regionsnd.c), OpenMW 0.53's rules
 * (regionsoundselector.cpp getNextRandom, soundmanagerimp.cpp updateRegionSound): none in a room or a cell without a
 * region, the first roll at the first frame outdoors, one at a time and no time counted while one plays, a wait
 * between 1 and 5 s after it, the list walked in its order with a roll 0..99 under each chance (a chance of 100 always
 * plays the first, 0 never), silence when none passes, the next sound's sample held before its roll and released in a
 * room, a new region rolled again, the area sounds off as a room; never more than two samples held. The route itself
 * (aw_arealoop.c) is stubbed here: its own test is aga_arealoop_test.c.
 * REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70: the first region of a session is entered while the scripts' file is not loaded
 * yet (the mixer runs during the sign-on, the file comes at the first script tick): its list read then is empty, and is
 * read again once the interpreter's load generation moves (that first load, a New Game's load again), once, never
 * every frame; a region with no list stays silent with one read. */
#include "quakedef.h"
#include "aw_arealoop.h"
#include "aw_regionsnd.h"
#include "aw_weather.h"
#include "aw_weathersnd.h"
#include "aw_mwvm.h"
#include <assert.h>

/* the world: the player's region (-1 a room) and the region lists (RSND): region 3: row 10 at 100, row 11 at 0;
 * region 5: row 20 at 0, row 21 at 50, row 22 (no converted file) at 100; region 7: none */
static int region_now=-1,area_on=1;
static const struct {int region,sound,chance;} rows[]={{3,10,100},{3,11,0},{5,20,0},{5,21,50},{5,-1,100}};
#define NROWS ((int)(sizeof(rows)/sizeof(rows[0])))
/* the interpreter: loaded (its tables answer) or not yet (aw_mwvm.c ON: no list, no row), its load generation, and
 * how often a region's list was read */
static int vm_loaded=1,list_reads;static unsigned long vm_generation=1;
unsigned long AW_MwvmLoadGeneration(void){return vm_generation;}
int AW_WeatherPlayerRegion(void){return region_now;}
int AW_MwvmRegionSounds(int region,int *first){
    int i,n=0,f=-1;
    list_reads++;
    if(first)*first=0;
    if(!vm_loaded)return 0;
    for(i=0;i<NROWS;i++)if(rows[i].region==region){if(f<0)f=i;n++;}
    if(first)*first=f<0?0:f;
    return n;
}
int AW_MwvmRegionSound(int row,int *chance){
    if(!vm_loaded || row<0 || row>=NROWS){if(chance)*chance=0;return -1;}
    if(chance)*chance=rows[row].chance;
    return rows[row].sound;
}
static sfx_t sfx[32];
sfx_t *AW_MwscriptSoundSfx(int sound,float *level){if(level)*level=.5f;return sound>=0 && sound<32?&sfx[sound]:NULL;}
/* the route, stubbed: the held samples, the one-shots started and the one playing */
static int held[32],holds,releases,onces,playing_token,next_token=16;static sfx_t *last_once;static float last_level;
int AW_AreaLoopOn(void){return area_on;}
int AW_AreaLoopHold(sfx_t *s){held[s-sfx]=1;holds++;return 1;}
void AW_AreaLoopRelease(sfx_t *s){assert(held[s-sfx]);held[s-sfx]=0;releases++;}
int AW_AreaLoopOnce(sfx_t *s,float level){
    assert(held[s-sfx]);           /* its sample was held before the roll: never a read in the mixer */
    onces++;last_once=s;last_level=level;next_token+=16;playing_token=next_token|1;return playing_token;
}
int AW_AreaLoopOncePlaying(int token){return token && token==playing_token;}
void (*aw_arealoop_report)(void);
static int printed;void Con_Printf(char *fmt,...){(void)fmt;printed++;}

static int held_count(void){int i,n=0;for(i=0;i<32;i++)n+=held[i];return n;}
static void frames(int n,float dt){int i;for(i=0;i<n;i++){AW_RegionSoundFrame(dt);assert(held_count()<=1);}}
static void end_playing(void){playing_token=0;}

int main(void){
    int i,k,plays;
    AW_RegionSoundInit();
    assert(aw_arealoop_report==AW_RegionSoundPrint);
    assert(AW_REGIONSND_MIN==1.0f && AW_REGIONSND_MAX==5.0f);
    /* a room: nothing rolled, nothing held, no time counted */
    region_now=-1;frames(100,.1f);
    assert(onces==0 && holds==0);
    /* outdoors in region 3: the first roll at the first frame (OpenMW starts with no wait); chance 100: row 10 */
    region_now=3;AW_RegionSoundFrame(.05f);
    assert(onces==1 && last_once==&sfx[10] && last_level==.5f);
    /* one at a time: while it plays no other, however long */
    frames(200,.1f);assert(onces==1);
    /* it ends: the next comes after a wait of 1 to 5 s, never before 1 s */
    end_playing();
    frames(9,.1f);assert(onces==1);
    frames(41,.1f);assert(onces==2 && last_once==&sfx[10]);
    /* the waits: 300 rolls, each between 1 and 5 s, about 3 on average */
    {double total=0;int n;
     for(n=0;n<300;n++){
         int steps=0;end_playing();k=onces;
         while(onces==k){AW_RegionSoundFrame(.01f);steps++;assert(steps<=501);}
         assert(steps>=100);total+=steps*.01;
     }
     assert(total/300>2.6 && total/300<3.4);}
    /* region 5: row 20 never (chance 0), row 21 half the rolls, else row 22 always passes: silence (no file). So a
     * sound every other roll: about 6 s from one to the next (two rolls of 3 s on average), always row 21's */
    region_now=5;end_playing();
    {double total=0;
     for(plays=0;plays<200;plays++){
         int steps=0;end_playing();k=onces;
         while(onces==k){AW_RegionSoundFrame(.01f);assert(held_count()<=1);steps++;assert(steps<=20000);}
         assert(last_once==&sfx[21]);total+=steps*.01;
     }
     assert(total/200>5.0 && total/200<7.0);}
    /* a room: the held sample released, no new sound */
    region_now=3;end_playing();AW_RegionSoundFrame(.01f);assert(held_count()==1);
    i=releases;region_now=-1;frames(50,.1f);
    assert(held_count()==0 && releases==i+1);
    k=onces;frames(100,.1f);assert(onces==k);
    /* region 7 has no list: silence, nothing held */
    region_now=7;frames(100,.1f);assert(onces==k && held_count()==0);
    /* the area sounds off: as a room */
    region_now=3;AW_RegionSoundFrame(.05f);assert(held_count()==1);
    area_on=0;frames(50,.1f);assert(held_count()==0);
    k=onces;frames(100,.1f);assert(onces==k);
    area_on=1;end_playing();frames(60,.1f);assert(onces>k && last_once==&sfx[10]);
    /* REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70: the session's first region entered before the scripts' file is loaded (the
     * mixer runs during the sign-on, the file comes at the first script tick): its list reads as none, once, and
     * nothing plays however long; no read every frame */
    region_now=-1;frames(10,.1f);end_playing();
    vm_loaded=0;region_now=3;i=list_reads;k=onces;
    frames(300,.1f);
    assert(onces==k && held_count()==0 && list_reads==i+1);
    /* the file loads (its load generation moves): the list is read again, once, and the region's sound plays at the
     * next roll, within the longest wait */
    vm_loaded=1;vm_generation++;
    frames(60,.1f);
    assert(list_reads==i+2 && onces==k+1 && last_once==&sfx[10]);
    /* a New Game loads the file again in the same region: the list read again once, the sound playing plays on (one
     * at a time), the next one after it ends */
    i=list_reads;k=onces;vm_generation++;
    frames(100,.1f);
    assert(list_reads==i+1 && onces==k && held_count()==1);
    end_playing();frames(60,.1f);
    assert(list_reads==i+1 && onces==k+1 && last_once==&sfx[10]);
    /* a region that has no list stays silent with its one read */
    end_playing();region_now=7;i=list_reads;k=onces;
    frames(300,.1f);
    assert(list_reads==i+1 && onces==k && held_count()==0);
    /* the status line */
    printed=0;AW_RegionSoundPrint();assert(printed>=2);
    puts("region sounds: ok");
    return 0;
}
