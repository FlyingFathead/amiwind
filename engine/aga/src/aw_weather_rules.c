/* SPDX-License-Identifier: GPL-2.0-or-later
 * Region weather rules as pure functions (aw_weather.h). No engine state: the
 * host test runs them as they are. */
#include <string.h>
#include <math.h>
#include "aw_weather.h"

const char *const aw_weather_names[AW_WEATHERS]={"clear","cloudy","foggy","overcast","rain",
    "thunder","ash","blight","snow","blizzard"};

int AW_WeatherIndex(const char *name)
{
    int i;
    if(!name)return -1;
    for(i=0;i<AW_WEATHERS;i++)if(!strcmp(name,aw_weather_names[i]))return i;
    return -1;
}
/* roll 1..100 against the running sum; a list that never reaches it: Clear. */
int AW_WeatherChoose(const unsigned char *chances,int count,int roll)
{
    int i,sum=0;
    if(!chances || count<=0)return AW_WEATHER_CLEAR;
    if(count>AW_WEATHERS)count=AW_WEATHERS;
    for(i=0;i<count;i++){
        sum+=chances[i];
        if(roll<=sum)return i;
    }
    return AW_WEATHER_CLEAR;
}
/* 1..100, the same for a region and period on every run and machine. */
int AW_WeatherRoll(int region,int period)
{
    unsigned int h=2166136261U^(unsigned int)region;
    h=(h^((unsigned int)period&0xffU))*16777619U;
    h=(h^(((unsigned int)period>>8)&0xffU))*16777619U;
    h=(h^(((unsigned int)period>>16)&0xffU))*16777619U;
    h=(h^((unsigned int)period>>24))*16777619U;
    h^=h>>13;h*=0x5bd1e995U;h^=h>>15;
    return (int)(h%100U)+1;
}
int AW_WeatherPeriod(int days,int milliseconds,int hours)
{
    long hour;
    if(hours<1)hours=1;
    if(days<0)days=0;
    if(milliseconds<0 || milliseconds>=86400000)milliseconds=0;
    hour=(long)days*24+milliseconds/3600000;
    return (int)(hour/hours);
}
static unsigned int word(const unsigned char *p)
{
    return (unsigned int)p[0]|((unsigned int)p[1]<<8)|((unsigned int)p[2]<<16)|((unsigned int)p[3]<<24);
}
/* AWW1 / AWW2 (tools/prepare_world_ui.py region_weather): header, ten 32-byte
 * (AWW1) or 56-byte (AWW2: ambient and sun stops after the fog stops) looks,
 * ten chance bytes per region. Any other shape is refused (clear sky stays). */
int AW_WeatherParse(const unsigned char *raw,long size,aw_weather_table_t *out)
{
    unsigned int weathers,regions,hours;int w,s,k,look,light;const unsigned char *row;
    if(!raw || !out || size<20)return 0;
    if(!memcmp(raw,"AWW1",4)){look=AW_WEATHER_LOOK_V1;light=0;}
    else if(!memcmp(raw,"AWW2",4)){look=AW_WEATHER_LOOK_V2;light=1;}
    else return 0;
    weathers=word(raw+4);regions=word(raw+8);hours=word(raw+12);
    if(weathers!=AW_WEATHERS || regions>AW_WEATHER_REGIONS || hours<1 || hours>240)return 0;
    if(size!=20+(long)look*(long)weathers+10L*(long)regions)return 0;
    memset(out,0,sizeof *out);
    out->regions=(int)regions;out->hours=(int)hours;out->light=light;
    for(w=0;w<AW_WEATHERS;w++){
        row=raw+20+look*w;
        for(s=0;s<4;s++)for(k=0;k<3;k++){
            out->look[w].sky[s][k]=row[3*s+k];
            out->look[w].fog[s][k]=row[12+3*s+k];
            if(light){
                out->look[w].ambient[s][k]=row[24+3*s+k];
                out->look[w].sun[s][k]=row[36+3*s+k];
            }
        }
        row+=light?48:24;
        out->look[w].delta_milli=row[0]|(row[1]<<8);
        out->look[w].glare=row[2]>100?100:row[2];
        if(out->look[w].delta_milli<1)out->look[w].delta_milli=1;
    }
    memcpy(out->chances,raw+20+look*AW_WEATHERS,10*regions);
    return 1;
}
int AW_WeatherOfRegion(const aw_weather_table_t *table,int region,int days,int milliseconds)
{
    if(!table || region<0 || region>=table->regions)return AW_WEATHER_CLEAR;
    return AW_WeatherChoose(table->chances[region],AW_WEATHERS,
        AW_WeatherRoll(region,AW_WeatherPeriod(days,milliseconds,table->hours)));
}
/* The scripts' weather (aw_weather.h AW_WeatherScript*; rules from OpenMW 0.51 weather.cpp, read, not copied). */
static int script_find(const aw_weather_script_t *s,int region)
{
    int i;
    for(i=0;s && i<s->count && i<AW_WEATHER_SCRIPT_ROWS;i++)if(s->row[i].region==region)return i;
    return -1;
}
void AW_WeatherScriptReset(aw_weather_script_t *s)
{
    if(s)memset(s,0,sizeof *s);
}
const unsigned char *AW_WeatherChancesOf(const aw_weather_script_t *s,const aw_weather_table_t *t,int region)
{
    int i=script_find(s,region);
    if(!t || region<0 || region>=t->regions)return NULL;
    return i>=0 && s->row[i].has_chances?s->row[i].chances:t->chances[region];
}
static int weather_in_period(const aw_weather_script_t *s,const aw_weather_table_t *t,int region,int period)
{
    int i=script_find(s,region);const unsigned char *chances=AW_WeatherChancesOf(s,t,region);
    if(!chances)return AW_WEATHER_CLEAR;
    if(i>=0 && s->row[i].weather>=0 && s->row[i].period==period)return s->row[i].weather;
    return AW_WeatherChoose(chances,AW_WEATHERS,AW_WeatherRoll(region,period));
}
int AW_WeatherScripted(const aw_weather_script_t *s,const aw_weather_table_t *t,int region,int days,int milliseconds)
{
    if(!t || region<0 || region>=t->regions)return AW_WEATHER_CLEAR;
    return weather_in_period(s,t,region,AW_WeatherPeriod(days,milliseconds,t->hours));
}
/* the region's row, made when missing (a new row keeps the table's chances and no weather); -1 when full */
static int script_row(aw_weather_script_t *s,const aw_weather_table_t *t,int region)
{
    int i=script_find(s,region);
    if(i>=0)return i;
    if(s->count>=AW_WEATHER_SCRIPT_ROWS)return -1;
    i=s->count++;
    memset(&s->row[i],0,sizeof s->row[i]);
    s->row[i].region=(short)region;s->row[i].weather=-1;
    memcpy(s->row[i].chances,t->chances[region],AW_WEATHERS);
    return i;
}
int AW_WeatherScriptChange(aw_weather_script_t *s,const aw_weather_table_t *t,int region,int weather,int period)
{
    int i;
    /* OpenMW changeWeather: a weather number past the list or a region it does not have changes nothing */
    if(!s || !t || region<0 || region>=t->regions || weather<0 || weather>=AW_WEATHERS)return 0;
    if((i=script_row(s,t,region))<0)return 0;
    s->row[i].weather=(signed char)weather;s->row[i].period=period;
    return 1;
}
int AW_WeatherScriptModRegion(aw_weather_script_t *s,const aw_weather_table_t *t,int region,const int *chances,int n,
                              int period)
{
    int i,k,before;
    if(!s || !t || region<0 || region>=t->regions || n<0)return 0;
    before=weather_in_period(s,t,region,period);
    if((i=script_row(s,t,region))<0)return 0;
    /* v0.0.68 (MODREGION-KEEPS-UNGIVEN-CHANCES-68): RegionWeather::setChances (OpenMW apps/openmw/mwworld/weather.cpp
     * 270-279) takes the whole list OpModRegion builds (apps/openmw/mwscript/skyextensions.cpp 98-127): the chances
     * given, each clamped to 0..100, and none for every weather past them. Before, the weathers past the given ones kept
     * the region's own chances (a Solstheim region's snow and blizzard after an eight-number line) and a chance was
     * clamped to 255 */
    for(k=0;k<AW_WEATHERS;k++){
        int v=k<n?chances[k]:0;
        s->row[i].chances[k]=(unsigned char)(v<0?0:v>100?100:v);
    }
    s->row[i].has_chances=1;
    /* a weather the new chances still allow stays until the region's next change; else the new chances choose */
    if(s->row[i].chances[before]){s->row[i].weather=(signed char)before;s->row[i].period=period;}
    else s->row[i].weather=-1;
    return 1;
}
/* saved: "AWWR" u8 rows, each u8 region, s8 weather (-1 none), u8 has chances, u32 period (big-endian), ten chances */
#define SCRIPT_ROW_BYTES 17
int AW_WeatherScriptExport(const aw_weather_script_t *s,unsigned char *out,int capacity)
{
    int i,n=s?s->count:0,at=5;   /* every row: the table refuses a row past AW_WEATHER_SCRIPT_ROWS when it is set */
    if(!out || 5+n*SCRIPT_ROW_BYTES>capacity)return -1;
    memcpy(out,"AWWR",4);out[4]=(unsigned char)n;
    for(i=0;i<n;i++){
        unsigned int p=(unsigned int)s->row[i].period;
        out[at]=(unsigned char)s->row[i].region;out[at+1]=(unsigned char)s->row[i].weather;
        out[at+2]=s->row[i].has_chances;
        out[at+3]=(unsigned char)(p>>24);out[at+4]=(unsigned char)(p>>16);out[at+5]=(unsigned char)(p>>8);
        out[at+6]=(unsigned char)p;
        memcpy(out+at+7,s->row[i].chances,AW_WEATHERS);at+=SCRIPT_ROW_BYTES;
    }
    return at;
}
int AW_WeatherScriptImport(aw_weather_script_t *s,const unsigned char *p,int bytes)
{
    int i,n,at=5;
    if(!s)return -1;
    AW_WeatherScriptReset(s);
    if(!p || bytes<5 || memcmp(p,"AWWR",4))return -1;
    n=p[4];
    if(n>AW_WEATHER_SCRIPT_ROWS || 5+n*SCRIPT_ROW_BYTES>bytes)return -1;
    for(i=0;i<n;i++){
        signed char w=(signed char)p[at+1];
        if(w<-1 || w>=AW_WEATHERS || p[at+2]>1){AW_WeatherScriptReset(s);return -1;}
        s->row[i].region=p[at];s->row[i].weather=w;s->row[i].has_chances=p[at+2];
        s->row[i].period=(int)(((unsigned int)p[at+3]<<24)|((unsigned int)p[at+4]<<16)|((unsigned int)p[at+5]<<8)|p[at+6]);
        memcpy(s->row[i].chances,p+at+7,AW_WEATHERS);at+=SCRIPT_ROW_BYTES;
    }
    s->count=n;
    return at;
}
/* Transitions (aw_weather.h; rules from OpenMW mwworld/weather.cpp forceWeather,
 * addWeatherTransition, updateWeatherTransitions, updateWeatherRegion, playerTeleported). */
void AW_WeatherForce(aw_weather_state_t *s,int weather)
{
    s->current=weather;s->next=s->queued=AW_WEATHER_NONE;s->progress=0.0;
}
void AW_WeatherAddTransition(aw_weather_state_t *s,int weather)
{
    if(s->next==AW_WEATHER_NONE){
        if(weather!=s->current){s->next=weather;s->progress=0.0;}
    }else if(weather!=s->next)s->queued=weather;
    /* SKY-REDMOUNTAIN-BLUE-44 (v0.0.76): back to the weather already coming in, the one queued meanwhile (the weather
     * of the region just left) is dropped. Kept, it followed once the running change ended and then stayed, since the
     * region's weather did not change again: stepping into Red Mountain, back over the border and in again left the
     * Ashlands' clear or cloudy sky over the mountain. OpenMW keeps it (addWeatherTransition); here the newest wins. */
    else s->queued=AW_WEATHER_NONE;
}
/* seconds of real time at the delta (Transition Delta, per real second) of the weather being moved to;
 * time left over when one ends goes to the queued one at its own delta. */
void AW_WeatherAdvance(aw_weather_state_t *s,const aw_weather_table_t *table,double seconds)
{
    double delta,left;
    while(s->next!=AW_WEATHER_NONE && seconds>0.0){
        delta=table->look[s->next].delta_milli/1000.0;
        if(delta<=0.0)delta=0.001;
        s->progress+=seconds*delta;
        if(s->progress<1.0)return;
        left=(s->progress-1.0)/delta;
        s->current=s->next;s->next=s->queued;s->queued=AW_WEATHER_NONE;s->progress=0.0;
        seconds=left;
    }
}
/* The region to use: a named region is remembered; none (-1) keeps the last named one. */
int AW_WeatherRegionKeep(aw_weather_state_t *s,int region)
{
    if(region>=0)s->region=region;
    return s->region;
}
/* SKY-REDMOUNTAIN-BLUE-44 (v0.0.76): the whole hours of game time between two clock readings, counted in minutes;
 * -1 when the clock ran back. Before, the hours of the two readings were subtracted, so the clock passing a full
 * hour in ordinary play (08:59 to 09:00) counted as an hour and switched the weather at once, every game hour. */
long AW_WeatherHoursPassed(int days_then,int ms_then,int days_now,int ms_now)
{
    long minutes=((long)days_now-(long)days_then)*1440L+((long)ms_now/60000L-(long)ms_then/60000L);
    return minutes<0?-1L:minutes/60L;
}
int AW_WeatherIsArrival(int have_last,double dx,double dy,long hours_passed)
{
    if(!have_last)return 1;
    if(dx*dx+dy*dy>AW_WEATHER_ARRIVAL_UNITS*AW_WEATHER_ARRIVAL_UNITS)return 1;
    return hours_passed>=AW_WEATHER_ARRIVAL_HOURS || hours_passed<0;
}
/* step 0 = all from, AW_WEATHER_STEPS = all to. */
void AW_WeatherBlend(const aw_weather_table_t *table,int from,int to,int step,aw_weather_blend_t *out)
{
    const aw_weather_look_t *a,*b;int s,k,sa,sb;
    if(from<0 || from>=AW_WEATHERS)from=AW_WEATHER_CLEAR;
    if(to<0 || to>=AW_WEATHERS)to=AW_WEATHER_CLEAR;
    if(step<0)step=0;
    if(step>AW_WEATHER_STEPS)step=AW_WEATHER_STEPS;
    a=&table->look[from];b=&table->look[to];
#define MIX(field) (unsigned char)((a->field[s][k]*(AW_WEATHER_STEPS-step)+b->field[s][k]*step+AW_WEATHER_STEPS/2)/AW_WEATHER_STEPS)
    for(s=0;s<4;s++)for(k=0;k<3;k++){
        out->sky[s][k]=MIX(sky);
        out->fog[s][k]=MIX(fog);
        out->ambient[s][k]=MIX(ambient);
        out->sun[s][k]=MIX(sun);
        out->clear_ambient[s][k]=table->look[AW_WEATHER_CLEAR].ambient[s][k];
        out->clear_sun[s][k]=table->look[AW_WEATHER_CLEAR].sun[s][k];
    }
#undef MIX
    out->light=table->light;
    sa=from==AW_WEATHER_CLEAR?0:AW_WEATHER_STEPS;sb=to==AW_WEATHER_CLEAR?0:AW_WEATHER_STEPS;
    out->strength=(sa*(AW_WEATHER_STEPS-step)+sb*step)/AW_WEATHER_STEPS;
    out->glare=(a->glare*(AW_WEATHER_STEPS-step)+b->glare*step)/AW_WEATHER_STEPS;
}
int AW_WeatherMountainPull(const float *source)
{
    double dx,dy,d,t;int pull;
    if(!source)return 0;
    dx=source[0]-AW_WEATHER_RED_MOUNTAIN_X;dy=source[1]-AW_WEATHER_RED_MOUNTAIN_Y;d=sqrt(dx*dx+dy*dy);
    if(!(d<AW_WEATHER_MOUNTAIN_REACH))return 0;   /* also a NaN position */
    if(d<=AW_WEATHER_MOUNTAIN_CRATER)return AW_WEATHER_STEPS;
    t=(AW_WEATHER_MOUNTAIN_REACH-d)/(AW_WEATHER_MOUNTAIN_REACH-AW_WEATHER_MOUNTAIN_CRATER);
    pull=(int)(t*AW_WEATHER_STEPS+0.5);
    return pull<0?0:pull>AW_WEATHER_STEPS?AW_WEATHER_STEPS:pull;
}
void AW_WeatherMountainBlend(const aw_weather_table_t *table,int pull,aw_weather_blend_t *out)
{
    const aw_weather_look_t *b;int s,k,strength;
    if(!table || !out || pull<=0)return;
    if(pull>AW_WEATHER_STEPS)pull=AW_WEATHER_STEPS;
    b=&table->look[AW_WEATHER_BLIGHT];
#define PULL(field,w) out->field[s][k]=(unsigned char)((out->field[s][k]*(AW_WEATHER_STEPS-(w))+b->field[s][k]*(w)+AW_WEATHER_STEPS/2)/AW_WEATHER_STEPS)
    for(s=0;s<4;s++)for(k=0;k<3;k++){
        /* the fog at AW_WEATHER_MOUNTAIN_FOG/256 of the pull: the far land, fully fogged, takes the fog colour flat,
         * and Blight's own fog (128 19 19) at full turned distant rock into flat orange-red shapes (shots of
         * 2026-10-29 outside the Ghostfence); the red belongs in the sky, as in DemoWind */
        PULL(sky,pull);PULL(fog,pull*AW_WEATHER_MOUNTAIN_FOG/256);
        if(table->light){PULL(ambient,pull);PULL(sun,pull);}
        if(pull==AW_WEATHER_STEPS)out->sky[s][k]=(unsigned char)(out->sky[s][k]*AW_WEATHER_MOUNTAIN_DARK/256);
    }
#undef PULL
    strength=out->strength>pull?out->strength:pull;
    out->strength=strength;
    out->glare=(out->glare*(AW_WEATHER_STEPS-pull)+b->glare*pull)/AW_WEATHER_STEPS;
}
/* v0.0.68 (SOL-WEATHER-SKY-SNOW-68): Wind Speed past fStromWindSpeed: Ashstorm, Blight and Blizzard (aw_weather.h) */
int AW_WeatherStormOf(int current,int next,double progress)
{
    int w=next!=AW_WEATHER_NONE && progress>=0.5?next:current;
    return w==AW_WEATHER_ASH || w==AW_WEATHER_BLIGHT || w==AW_WEATHER_BLIZZARD?w:AW_WEATHER_NONE;
}
int AW_WeatherIsStorm(int current,int next,double progress)
{
    return AW_WeatherStormOf(current,next,progress)!=AW_WEATHER_NONE;
}
int AW_WeatherStormDirectionOf(int weather,const float *source,float dir[2])
{
    if(weather==AW_WEATHER_ASH || weather==AW_WEATHER_BLIGHT)return AW_WeatherStormDirection(source,dir);
    dir[0]=0;dir[1]=1;
    return weather==AW_WEATHER_BLIZZARD;
}
/* Land Fog Day Depth, Land Fog Night Depth x 100 and Cloud Speed x 100, Morrowind.ini as it ships; 0: no shipped value
 * at hand (Ashstorm, Blight), Clear's is used (aw_weather.h) */
static const short fog_depth[AW_WEATHERS][2]={{69,69},{72,72},{100,190},{70,70},{80,80},{100,115},{0,0},{0,0},
                                               {100,120},{280,300}};
static const short cloud_speed[AW_WEATHERS]={125,200,125,150,200,300,0,900,150,750};
int AW_WeatherFogDepthOf(int weather,int stop)
{
    int d;
    if(weather<0 || weather>=AW_WEATHERS)weather=AW_WEATHER_CLEAR;
    d=fog_depth[weather][stop==3];
    return d?d:fog_depth[AW_WEATHER_CLEAR][stop==3];
}
int AW_WeatherFogScale(int current,int next,int step,int a,int b,int mix)
{
    long from,to,depth,clear;
    if(next<0 || next>=AW_WEATHERS)next=current,step=0;
    if(step<0)step=0;
    if(step>AW_WEATHER_STEPS)step=AW_WEATHER_STEPS;
    if(mix<0)mix=0;
    if(mix>32)mix=32;
    from=(long)AW_WeatherFogDepthOf(current,a)*(32-mix)+(long)AW_WeatherFogDepthOf(current,b)*mix;
    to=(long)AW_WeatherFogDepthOf(next,a)*(32-mix)+(long)AW_WeatherFogDepthOf(next,b)*mix;
    depth=(from*(AW_WEATHER_STEPS-step)+to*step)/AW_WEATHER_STEPS;
    clear=(long)AW_WeatherFogDepthOf(AW_WEATHER_CLEAR,a)*(32-mix)+(long)AW_WeatherFogDepthOf(AW_WEATHER_CLEAR,b)*mix;
    return clear>0?(int)((depth*AW_WEATHER_FOG_CLEAR+clear/2)/clear):AW_WEATHER_FOG_CLEAR;
}
int AW_WeatherCloudPercentOf(int weather)
{
    if(weather<0 || weather>=AW_WEATHERS || !cloud_speed[weather])return 100;
    return (cloud_speed[weather]*100+cloud_speed[AW_WEATHER_CLEAR]/2)/cloud_speed[AW_WEATHER_CLEAR];
}
int AW_WeatherCloudPercent(int current,int next,int step)
{
    int a=AW_WeatherCloudPercentOf(current),b;
    if(next<0 || next>=AW_WEATHERS)return a;
    b=AW_WeatherCloudPercentOf(next);
    if(step<0)step=0;
    if(step>AW_WEATHER_STEPS)step=AW_WEATHER_STEPS;
    return (a*(AW_WEATHER_STEPS-step)+b*step)/AW_WEATHER_STEPS;
}
int AW_WeatherPrecipOf(int weather)
{
    switch(weather){
    case 4:return AW_PRECIP_RAIN;
    case 5:return AW_PRECIP_HEAVY_RAIN;
    case AW_WEATHER_ASH:case AW_WEATHER_BLIGHT:return AW_PRECIP_ASH;
    case 8:return AW_PRECIP_SNOW;
    case 9:return AW_PRECIP_BLIZZARD;
    default:return AW_PRECIP_NONE;
    }
}
int AW_WeatherPrecip(int current,int next,double progress,int *strength)
{
    int a=AW_WeatherPrecipOf(current),b=next==AW_WEATHER_NONE?a:AW_WeatherPrecipOf(next),s;
    if(next==AW_WEATHER_NONE || a==b){if(strength)*strength=a?AW_WEATHER_STEPS:0;return a;}
    if(progress<0.5){
        s=(int)((0.5-progress)*2*AW_WEATHER_STEPS+0.5);
        if(strength)*strength=a?s:0;
        return a;
    }
    s=(int)((progress-0.5)*2*AW_WEATHER_STEPS+0.5);
    if(s>AW_WEATHER_STEPS)s=AW_WEATHER_STEPS;
    if(strength)*strength=b?s:0;
    return b;
}
int AW_WeatherTorchesOf(int weather)
{
    /* esmfallbacks.lua 318: no rain (Using_Precip: rain, thunder) and no particles (blight, snow, blizzard), or the ash
     * storm, which the game does not count as falling weather */
    return weather==AW_WEATHER_ASH || (weather>=0 && weather<AW_WEATHERS && AW_WeatherPrecipOf(weather)==AW_PRECIP_NONE);
}
int AW_WeatherTorches(int current,int next,double progress)
{
    /* the weather in effect during a transition switches where the falling weather does (AW_WeatherPrecip: half way,
     * OpenMW weather.cpp calculateTransitionResult 1405-1419, the Rain Threshold) */
    if(next==AW_WEATHER_NONE || progress<0.5)return AW_WeatherTorchesOf(current);
    return AW_WeatherTorchesOf(next);
}
/* The weathers' sounds (aw_weather.h; WEATHER-SOUNDS-MISSING-68). Morrowind.ini as it ships, x 1000: the Rain Threshold
 * of rain and the thunderstorm ([Weather Rain], [Weather Thunderstorm] Rain Threshold=0.6; no other weather gives one),
 * the thunderstorm's Thunder Frequency .4, Thunder Threshold 0.6 and Flash Decrement 4 (no other weather has thunder). */
#define WEATHER_THUNDERSTORM 5
static const short rain_threshold[AW_WEATHERS]={0,0,0,0,600,600,0,0,0,0};
int AW_WeatherRainThresholdMilli(int weather){return weather>=0 && weather<AW_WEATHERS?rain_threshold[weather]:0;}
int AW_WeatherThunderFrequencyMilli(int weather){return weather==WEATHER_THUNDERSTORM?400:0;}
int AW_WeatherThunderThresholdMilli(int weather){return weather==WEATHER_THUNDERSTORM?600:0;}
int AW_WeatherFlashDecrementMilli(int weather){return weather==WEATHER_THUNDERSTORM?4000:0;}
/* calculateTransitionResult 1405-1422: the arriving weather's Rain Threshold, 0.5 when it gives none */
int AW_WeatherSoundOf(int current,int next,double progress,double *level)
{
    double t,l;
    if(current<0 || current>=AW_WEATHERS)current=AW_WEATHER_CLEAR;
    if(next<0 || next>=AW_WEATHERS){if(level)*level=1;return current;}
    if(!(progress>0))progress=0;   /* a NaN too */
    if(progress>1)progress=1;
    t=AW_WeatherRainThresholdMilli(next)/1000.0;
    if(t<=0)t=0.5;
    if(progress<t){
        if(level)*level=1-progress/t;
        return current;
    }
    l=t<1?(progress-t)/(1-t):1;
    if(level)*level=l;
    return next;
}
/* Weather::thunderChance 187-195 (the observed ten strikes a minute at a frequency of 1, linear in it, scaled past the
 * threshold during a transition) */
double AW_WeatherThunderChance(int weather,double ratio,double seconds)
{
    double f=AW_WeatherThunderFrequencyMilli(weather)/1000.0,t=AW_WeatherThunderThresholdMilli(weather)/1000.0,scale;
    if(!(f>0) || !(seconds>0) || !(ratio>=t))return 0;
    if(ratio>1)ratio=1;
    scale=t<1?(ratio-t)/(1-t):1;
    return f*10.0/60.0*seconds*scale;
}
/* Weather::calculateThunder 154-177, flashDecrement 179-185, lightningAndThunder 197-208 */
int AW_WeatherThunderStep(int weather,double ratio,double seconds,double roll,int distance,double *flash)
{
    double t=AW_WeatherThunderThresholdMilli(weather)/1000.0,d,chance;
    if(!flash)return -1;
    if(!(AW_WeatherThunderFrequencyMilli(weather)>0) || !(ratio>=t)){*flash=0;return -1;}
    if(!(seconds>0))seconds=0;
    d=AW_WeatherFlashDecrementMilli(weather)/1000.0*seconds;
    *flash=d>*flash?0:*flash-d;
    chance=AW_WeatherThunderChance(weather,ratio,seconds);
    if(!(chance>0) || !(roll<=chance))return -1;
    if(distance<0)distance=0;
    if(distance>=AW_WEATHER_THUNDERS)distance=AW_WEATHER_THUNDERS-1;
    *flash+=1-distance*0.25;   /* additive: strikes close together take longer to fade */
    return distance;
}
/* THUNDER-FLASH-NOT-DRAWN-70 (aw_weather.h): the flash as a palette shift toward white, rounded, capped */
int AW_WeatherFlashPercent(double flash)
{
    double p;
    if(!(flash>0))return 0;   /* none, below 0, a NaN */
    p=flash*AW_WEATHER_FLASH_SHIFT+0.5;
    return p>=AW_WEATHER_FLASH_MAX?AW_WEATHER_FLASH_MAX:(int)p;
}
int AW_WeatherStormDirection(const float *source,float dir[2])
{
    float x,y,length;
    dir[0]=0;dir[1]=1;
    if(!source)return 0;
    x=source[0]-AW_WEATHER_RED_MOUNTAIN_X;y=source[1]-AW_WEATHER_RED_MOUNTAIN_Y;
    length=(float)sqrt((double)(x*x+y*y));
    if(!(length>1.0f))return 0;
    dir[0]=x/length;dir[1]=y/length;
    return 1;
}
/* sine of an angle in degrees by Bhaskara's rational form (error under 0.002): no library sin or cos, whose argument
 * reduction reaches instructions the 68040 does not implement (the gate's engine check) */
static double sin_degrees(double x)
{
    double s=1.0,p;
    if(!(x>-1e6 && x<1e6))return 0.0;
    x-=(double)(long)(x/360.0)*360.0;   /* no fmod either */
    if(x<0)x+=360.0;
    if(x>180.0){x-=180.0;s=-1.0;}
    p=x*(180.0-x);
    return s*4.0*p/(40500.0-p);
}
int AW_WeatherFacesStorm(float yaw,const float dir[2])
{
    return sin_degrees((double)yaw+90.0)*dir[0]+sin_degrees((double)yaw)*dir[1]<-0.5;
}
/* ACTOR-STORM-POSE-51 (aw_weather.h): the storm pose's clock; p->t counts frames since the start key */
int AW_WeatherStormPoseStep(aw_storm_pose_t *p,int want,float seconds,int start,int loop_start,int loop_stop,int stop,
                            float rate)
{
    float f,len;
    if(!p)return -1;
    if(want==AW_STORM_POSE_CUT || !(rate>0) || start<0 || loop_start<start || loop_stop<loop_start || stop<loop_stop){
        p->on=p->tail=0;p->t=0;return -1;
    }
    if(!p->on){
        if(want!=AW_STORM_POSE_PLAY)return -1;
        p->on=1;p->tail=0;p->t=0;seconds=0;   /* from the start key */
    }
    if(!(seconds>0))seconds=0;                /* a NaN too */
    if(seconds>1)seconds=1;
    p->t+=seconds*rate;
    f=(float)start+p->t;
    len=(float)(loop_stop-loop_start);
    if(!p->tail && f>=(float)loop_stop){
        if(want==AW_STORM_POSE_PLAY && len>0)
            while(f>=(float)loop_stop){f-=len;p->t-=len;}   /* back to the loop start: no fmod (68040) */
        else p->tail=1;                                     /* the loop ended: on to the stop key */
    }
    if(p->tail && f>=(float)stop){p->on=p->tail=0;p->t=0;return -1;}   /* the stop key: the pose has ended */
    /* the hold between the loop keys is nearly still in the original (the hand within about a unit, the lean within
     * 1.5 degrees over its 21 frames): posed every AW_STORM_POSE_LOOP_STEP frames, so an actor's poses there are few
     * (the renderer's pose cache keeps them; AmiWind's own saving) */
    if(!p->tail && f>=(float)loop_start && f<(float)loop_stop)
        return loop_start+((int)f-loop_start)/AW_STORM_POSE_LOOP_STEP*AW_STORM_POSE_LOOP_STEP;
    return (int)f;
}
/* stops a and b (0..3, r_sky.c order) mixed by mix/32; tone in 1/256 per channel (aw_weather.h). */
void AW_WeatherLightTone(const aw_weather_blend_t *blend,int a,int b,int mix,int *tone)
{
    int k;long weather,clear;
    if(a<0 || a>3)a=0;
    if(b<0 || b>3)b=0;
    if(mix<0)mix=0;
    if(mix>32)mix=32;
    for(k=0;k<3;k++){
        tone[k]=256;
        if(!blend || !blend->light)continue;
        weather=((long)blend->ambient[a][k]*256+(long)blend->sun[a][k]*AW_WEATHER_SUN_SHARE)*(32-mix)+
                ((long)blend->ambient[b][k]*256+(long)blend->sun[b][k]*AW_WEATHER_SUN_SHARE)*mix;
        clear=((long)blend->clear_ambient[a][k]*256+(long)blend->clear_sun[a][k]*AW_WEATHER_SUN_SHARE)*(32-mix)+
              ((long)blend->clear_ambient[b][k]*256+(long)blend->clear_sun[b][k]*AW_WEATHER_SUN_SHARE)*mix;
        if(clear<=0)continue;
        /* weather*256 stays below 2^31: at most (255*256+255*128)*32*256, about 8.0e8 */
        tone[k]=(int)(weather*256/clear);
        if(tone[k]<AW_WEATHER_TONE_MIN)tone[k]=AW_WEATHER_TONE_MIN;
        if(tone[k]>AW_WEATHER_TONE_MAX)tone[k]=AW_WEATHER_TONE_MAX;
    }
}
