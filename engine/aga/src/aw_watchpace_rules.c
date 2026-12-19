/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_watchpace_rules.c: the watchable pace's turn and reading pause (aw_watchpace.h, TOOLKIT-LIVE-TEST-VIEW-73). No
 * engine dependencies: host-tested by tests/aga_watchpace_test.c. */
#include <math.h>
#include "aw_watchpace.h"

float AW_WpRate(float rate,float key)
{
    if(key>0 && key<rate)rate=key;
    if(rate<AW_WP_TURN_MIN)rate=AW_WP_TURN_MIN;
    return rate;
}

float AW_WpAngle(float want,float from)
{
    double d=fmod((double)want-(double)from,360.0);
    if(d>180)d-=360;
    if(d<-180)d+=360;
    return (float)d;
}

/* one angle's part of a frame: the step at most RATE*DT; 1 when it reached WANT */
static int turn_one(float *a,float want,float rate,double dt,int circular)
{
    float e=circular?AW_WpAngle(want,*a):want-*a,step=(float)(rate*dt);
    if(rate<=0 || (e<=step && e>=-step)){*a=want;return 1;}
    *a+=e>0?step:-step;
    if(circular){
        double r=fmod((double)*a,360.0);
        if(r<0)r+=360;
        *a=(float)r;
    }
    return 0;
}

int AW_WpTurn(float view[2],const float want[2],float pitch_rate,float yaw_rate,double dt)
{
    int pitch_done,yaw_done;
    if(dt<0)dt=0;
    pitch_done=turn_one(&view[0],want[0],pitch_rate,dt,0);
    yaw_done=turn_one(&view[1],want[1],yaw_rate,dt,1);
    return pitch_done && yaw_done;
}

int AW_WpBeyond(const float from[2],const float to[2],float pitch_rate,float yaw_rate,double dt)
{
    float dp=to[0]-from[0],dy=AW_WpAngle(to[1],from[1]),sp=(float)(pitch_rate*dt),sy=(float)(yaw_rate*dt);
    if(dt<0)return 0;
    if(dp<0)dp=-dp;
    if(dy<0)dy=-dy;
    return (pitch_rate>0 && dp>sp+1e-3f) || (yaw_rate>0 && dy>sy+1e-3f);
}

int AW_WpWords(const char *text,int n)
{
    int words=0,in=0,i;
    if(!text)return 0;
    for(i=0;n<0?text[i]!=0:i<n;i++){
        if((unsigned char)text[i]>' '){if(!in)words++;in=1;}
        else in=0;
    }
    return words;
}

int AW_WpReadMs(int words)
{
    long ms;
    if(words<=0)return 0;
    if(words>AW_WP_READ_MAX_MS)words=AW_WP_READ_MAX_MS;   /* past the cap anyway; no overflow */
    ms=(long)words*1000L/AW_WP_WORDS_PER_SECOND;
    if(ms<AW_WP_READ_MIN_MS)ms=AW_WP_READ_MIN_MS;
    if(ms>AW_WP_READ_MAX_MS)ms=AW_WP_READ_MAX_MS;
    return (int)ms;
}
