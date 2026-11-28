/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_weather_rules.c alone (NPC-CARRIED-LIGHTS-ONLY-GUARDS-69): which weathers let people take their carried lights
 * out at night. The original's (OpenMW files/data-mw/scripts/omw/esmfallbacks.lua 201-211, 318 canUseTorches, read by
 * mwworld/weather.cpp useTorches 1023-1028; read, not copied): no rain (Using_Precip: rain, thunderstorm) and no
 * particle effect (blight, snow, blizzard), or the ash storm, which the game does not count as falling weather.
 * BEFORE (GUARD-TORCHES-57 .. v0.0.69-dev8): anything falling put them away, the ash storm too. */
#include <assert.h>
#include <stdio.h>
#include "aw_weather.h"

int main(void)
{
    /* the original's order: clear, cloudy, foggy, overcast, rain, thunder, ash, blight, snow, blizzard */
    static const int out[AW_WEATHERS]={1,1,1,1,0,0,1,0,0,0};
    int w;
    assert(AW_WEATHERS==10 && AW_WEATHER_ASH==6 && AW_WEATHER_BLIGHT==7 && AW_WEATHER_BLIZZARD==9);
    for(w=0;w<AW_WEATHERS;w++)assert(AW_WeatherTorchesOf(w)==out[w]);
    assert(AW_WeatherPrecipOf(AW_WEATHER_ASH)!=AW_PRECIP_NONE && AW_WeatherTorchesOf(AW_WEATHER_ASH));  /* BEFORE: 0 */
    assert(!AW_WeatherTorchesOf(-1) && !AW_WeatherTorchesOf(AW_WEATHERS) && !AW_WeatherTorchesOf(AW_WEATHER_NONE));
    /* a transition: the leaving weather's until half way, then the arriving one's (as the falling weather) */
    assert(AW_WeatherTorches(0,AW_WEATHER_NONE,0.9)==1 && AW_WeatherTorches(4,AW_WEATHER_NONE,0.1)==0);
    assert(AW_WeatherTorches(0,4,0.49)==1 && AW_WeatherTorches(0,4,0.5)==0);
    assert(AW_WeatherTorches(4,6,0.2)==0 && AW_WeatherTorches(4,6,0.7)==1);
    assert(AW_WeatherTorches(6,7,0.4)==1 && AW_WeatherTorches(6,7,0.6)==0);         /* the ash storm to blight */
    puts("carried lights by weather: clear, cloudy, foggy, overcast and the ash storm; not rain, thunder, blight, snow or a blizzard");
    return 0;
}
