/* SPDX-License-Identifier: GPL-2.0-or-later
 * The weathers' sounds, their rules alone (aw_weather_rules.c, WEATHER-SOUNDS-MISSING-68; OpenMW 0.53
 * mwworld/weather.cpp): the values Morrowind.ini ships, the weather whose sounds play during a transition and their
 * volume at the arriving weather's Rain Threshold (0.5 when it gives none), the thunder's chance past its threshold, a
 * strike's sound and flash, the flash's fall, and about four strikes a minute in a thunderstorm. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "aw_weather.h"

static void near_eq(double a,double b,double tolerance){if(fabs(a-b)>tolerance){printf("%f != %f\n",a,b);assert(0);}}

int main(void){
    double level,flash;int w,i,strikes;unsigned int r;
    /* Morrowind.ini as it ships: Rain Threshold 0.6 for rain and the thunderstorm, none for the others; thunder in the
     * thunderstorm alone (frequency .4, threshold 0.6, flash decrement 4) */
    assert(AW_WeatherRainThresholdMilli(4)==600 && AW_WeatherRainThresholdMilli(5)==600);
    for(w=0;w<AW_WEATHERS;w++)if(w!=4 && w!=5)assert(AW_WeatherRainThresholdMilli(w)==0);
    assert(AW_WeatherRainThresholdMilli(-1)==0 && AW_WeatherRainThresholdMilli(AW_WEATHERS)==0);
    assert(AW_WeatherThunderFrequencyMilli(5)==400 && AW_WeatherThunderThresholdMilli(5)==600 &&
           AW_WeatherFlashDecrementMilli(5)==4000);
    for(w=0;w<AW_WEATHERS;w++)if(w!=5)assert(!AW_WeatherThunderFrequencyMilli(w));

    /* no transition: the weather's own sounds, at full */
    assert(AW_WeatherSoundOf(6,AW_WEATHER_NONE,0,&level)==6);near_eq(level,1,1e-12);
    assert(AW_WeatherSoundOf(9,AW_WEATHER_NONE,.7,&level)==9);near_eq(level,1,1e-12);
    /* clear -> rain (the arriving rain's threshold 0.6): clear's (silent) until 0.6, then rain's rising 0 -> 1 */
    assert(AW_WeatherSoundOf(0,4,0.0,&level)==0);near_eq(level,1,1e-12);
    assert(AW_WeatherSoundOf(0,4,0.3,&level)==0);near_eq(level,.5,1e-12);
    assert(AW_WeatherSoundOf(0,4,0.6,&level)==4);near_eq(level,0,1e-12);
    assert(AW_WeatherSoundOf(0,4,0.8,&level)==4);near_eq(level,.5,1e-12);
    assert(AW_WeatherSoundOf(0,4,1.0,&level)==4);near_eq(level,1,1e-12);
    /* rain -> ash storm (no Rain Threshold of its own: 0.5): the rain to 0 at half way, the storm from there */
    assert(AW_WeatherSoundOf(4,6,0.25,&level)==4);near_eq(level,.5,1e-12);
    assert(AW_WeatherSoundOf(4,6,0.5,&level)==6);near_eq(level,0,1e-12);
    assert(AW_WeatherSoundOf(4,6,0.75,&level)==6);near_eq(level,.5,1e-12);
    /* ash storm -> clear: the storm's loop fades out by half way, then clear's silence */
    assert(AW_WeatherSoundOf(6,0,0.4,&level)==6);near_eq(level,.2,1e-12);
    assert(AW_WeatherSoundOf(6,0,0.9,&level)==0);
    /* rain -> thunderstorm: the light rain down to nothing, then the heavy rain up from nothing: never a jump */
    assert(AW_WeatherSoundOf(4,5,0.599,&level)==4 && level>0 && level<.002);
    assert(AW_WeatherSoundOf(4,5,0.601,&level)==5 && level>0 && level<.003);
    /* the input guarded: a weather past the ten is clear, a progress past 0..1 is clamped, a NaN is 0 */
    assert(AW_WeatherSoundOf(-3,AW_WEATHER_NONE,0.5,&level)==0);near_eq(level,1,1e-12);
    assert(AW_WeatherSoundOf(0,4,7.0,&level)==4);near_eq(level,1,1e-12);
    assert(AW_WeatherSoundOf(0,4,-1.0,&level)==0);near_eq(level,1,1e-12);
    assert(AW_WeatherSoundOf(0,4,sqrt(-1.0),&level)==0);near_eq(level,1,1e-12);

    /* the chance of a strike: frequency x 10 / 60 a second (four a minute at .4), scaled past the threshold */
    near_eq(AW_WeatherThunderChance(5,1.0,1.0),0.4*10/60,1e-12);
    near_eq(AW_WeatherThunderChance(5,0.8,1.0),0.4*10/60*0.5,1e-12);
    near_eq(AW_WeatherThunderChance(5,0.6,1.0),0,1e-12);
    assert(AW_WeatherThunderChance(5,0.59,1.0)==0 && AW_WeatherThunderChance(4,1.0,1.0)==0 &&
           AW_WeatherThunderChance(5,1.0,0)==0);
    /* a strike: its sound number back, the flash up by 1 - 0.25 x it; the flash falls by 4 a second */
    flash=0;assert(AW_WeatherThunderStep(5,1.0,0.1,0.0,0,&flash)==0);near_eq(flash,1,1e-12);
    assert(AW_WeatherThunderStep(5,1.0,0.1,0.99,2,&flash)==-1);near_eq(flash,.6,1e-12);
    assert(AW_WeatherThunderStep(5,1.0,0.05,0.0,3,&flash)==3);near_eq(flash,.6-.2+.25,1e-12);
    assert(AW_WeatherThunderStep(5,1.0,1.0,0.99,1,&flash)==-1);near_eq(flash,0,1e-12);   /* never below 0 */
    /* below the threshold (the first 60 % of a change into the storm): no strike and no flash */
    flash=.7;assert(AW_WeatherThunderStep(5,0.5,0.1,0.0,1,&flash)==-1);near_eq(flash,0,0);
    /* a weather without thunder never strikes */
    flash=.3;assert(AW_WeatherThunderStep(4,1.0,0.1,0.0,1,&flash)==-1 && flash==0);
    /* a sound number past the four is the farthest; no flash to write: nothing */
    flash=0;assert(AW_WeatherThunderStep(5,1.0,0.1,0.0,9,&flash)==3);near_eq(flash,.25,1e-12);
    assert(AW_WeatherThunderStep(5,1.0,0.1,0.0,0,NULL)==-1);
    /* ten minutes of 50 frames a second in a thunderstorm: about forty strikes (a fixed sequence of draws) */
    r=12345u;strikes=0;flash=0;
    for(i=0;i<50*60*10;i++){
        r=r*1103515245u+12345u;
        if(AW_WeatherThunderStep(5,1.0,0.02,(double)(r>>8)/16777216.0,i&3,&flash)>=0)strikes++;
    }
    printf("thunderstorm: %d strikes in ten minutes\n",strikes);
    assert(strikes>=25 && strikes<=55);
    /* half way back out of the storm (its share 0.8): about half as many */
    r=12345u;i=strikes;strikes=0;flash=0;
    {int k;for(k=0;k<50*60*10;k++){
        r=r*1103515245u+12345u;
        if(AW_WeatherThunderStep(5,0.8,0.02,(double)(r>>8)/16777216.0,k&3,&flash)>=0)strikes++;
    }}
    assert(strikes<i && strikes>=8 && strikes<=32);
    /* THUNDER-FLASH-NOT-DRAWN-70: the flash drawn as a palette shift toward white, AW_WEATHER_FLASH_SHIFT of 256 a unit
     * of flash: a nearest strike (1) at 144, the farthest (0.25) at 36, strikes close together capped at 224; nothing for
     * none, below 0 or a NaN; it falls with the flash, to 0 in a quarter of a second after a nearest strike */
    assert(AW_WeatherFlashPercent(0)==0 && AW_WeatherFlashPercent(-1)==0 && AW_WeatherFlashPercent(sqrt(-1.0))==0);
    assert(AW_WeatherFlashPercent(1.0)==144 && AW_WeatherFlashPercent(0.25)==36 && AW_WeatherFlashPercent(0.5)==72);
    assert(AW_WeatherFlashPercent(1.75)==224 && AW_WeatherFlashPercent(9.0)==224);
    flash=0;assert(AW_WeatherThunderStep(5,1.0,0.02,0.0,0,&flash)==0);assert(AW_WeatherFlashPercent(flash)==144);
    {int last=144,k,p;for(k=0;k<13;k++){AW_WeatherThunderStep(5,1.0,0.02,0.99,0,&flash);
        p=AW_WeatherFlashPercent(flash);assert(p<last || p==0);last=p;}
     assert(last==0);}                                     /* 13 frames of 20 ms: 0.26 s */
    puts("weather sounds: ok");
    return 0;
}
