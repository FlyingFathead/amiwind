/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stormfx_rules.c: the storm sprites' rules (BLIGHT-WIND-SPRITES-68, v0.0.70; aw_stormfx.h): which storms have them,
 * their colours, their flight along the wind and their box round the view. No engine state: the game (aw_atmos.c) and
 * DemoWind (aw_demowind.c) step the same motes; tests/aga_stormfx_test.c runs it natively. */
#include <string.h>
#include "aw_weather.h"
#include "aw_stormfx.h"

/* the colours: the original's dust (Tx_Ash_Cloud: alpha-weighted mean 106, 82, 60; Tx_Blight_Cloud 105, 69, 60) made
 * much lighter and, for the blight, redder, so a mote reads against the storm's own brown and red fog and sky; the
 * blizzard's white flakes (Tx_BM_Snowflakes_01, Tx_BM_Blizzard_01: white) and a pale blue beside them. The two shades
 * of a kind mix, the lighter the more. */
static const int colours[AW_STORMFX_KINDS][2][3]={
    {{196,178,150},{146,124,100}},   /* ash storm: a light grey-brown, a mid grey-brown */
    {{214,104,64},{164,70,44}},      /* blight storm: a light red-brown, a deeper red-brown */
    {{250,252,255},{168,198,244}}    /* blizzard: white, pale blue */
};
static const int look_counts[AW_STORMFX_LOOKS+1]={0,160,128,80,128,48};
static const char *const look_names[AW_STORMFX_LOOKS+1]={"off","dots (Quake)","streaks","trails (Quake II)",
    "flurry (Quake III)","sprites (temporary entities)"};
static const char *const kind_names[AW_STORMFX_KINDS]={"ash storm","blight storm","blizzard"};
/* each storm's own look (AW_STORMFX_BY_STORM, the default): the maintainer's choice from the clips of the five looks
 * (29 November 2026): the big square sprites in the ash and the blight, the streaks in the blizzard */
static const int storm_looks[AW_STORMFX_KINDS]={AW_STORMFX_SPRITES,AW_STORMFX_SPRITES,AW_STORMFX_STREAKS};
const signed char aw_stormfx_wobble[32]={0,25,49,71,90,106,117,125,127,125,117,106,90,71,49,25,
                                         0,-25,-49,-71,-90,-106,-117,-125,-127,-125,-117,-106,-90,-71,-49,-25};

int AW_StormFxKind(int precip,int weather)
{
    if(precip==AW_PRECIP_ASH)return weather==AW_WEATHER_BLIGHT?AW_STORMFX_BLIGHT:AW_STORMFX_ASH;
    if(precip==AW_PRECIP_BLIZZARD)return AW_STORMFX_BLIZZARD;
    return AW_STORMFX_NONE;
}
void AW_StormFxColour(int kind,int shade,int rgb[3])
{
    int k;
    if(kind<0 || kind>=AW_STORMFX_KINDS)kind=AW_STORMFX_ASH;
    shade=shade?1:0;
    for(k=0;k<3;k++)rgb[k]=colours[kind][shade][k];
}
int AW_StormFxLookCount(int look) {return look>=1 && look<=AW_STORMFX_LOOKS?look_counts[look]:0;}
const char *AW_StormFxLookName(int look)
{
    if(look==AW_STORMFX_BY_STORM)return "by storm (ash and blight: sprites; blizzard: streaks)";
    return look>=0 && look<=AW_STORMFX_LOOKS?look_names[look]:"?";
}
const char *AW_StormFxKindName(int kind) {return kind>=0 && kind<AW_STORMFX_KINDS?kind_names[kind]:"none";}
int AW_StormFxStormLook(int kind) {return kind>=0 && kind<AW_STORMFX_KINDS?storm_looks[kind]:AW_STORMFX_OFF;}
int AW_StormFxLookFor(int setting,int kind)
{
    if(setting==AW_STORMFX_BY_STORM)return AW_StormFxStormLook(kind);
    return setting>=AW_STORMFX_OFF && setting<=AW_STORMFX_LOOKS?setting:AW_STORMFX_OFF;
}
int AW_StormFxBudget(int look,int asked,int strength,int steps)
{
    int n;
    if(look<1 || look>AW_STORMFX_LOOKS || strength<=0 || steps<=0)return 0;
    n=asked>0?asked:look_counts[look];
    if(n>AW_STORMFX_MAX)n=AW_STORMFX_MAX;
    if(strength<steps)n=n*strength/steps;
    return n;
}
void AW_StormFxVelocity(int kind,const float wind[2],float r_speed,float r_side,float vel[3])
{
    float speed=kind==AW_STORMFX_BLIZZARD?AW_STORMFX_BLIZZARD_SPEED:AW_STORMFX_ASH_SPEED;
    float down=kind==AW_STORMFX_BLIZZARD?AW_STORMFX_BLIZZARD_DOWN:AW_STORMFX_ASH_DOWN,side;
    if(r_speed<-1)r_speed=-1;
    if(r_speed>1)r_speed=1;
    if(r_side<-1)r_side=-1;
    if(r_side>1)r_side=1;
    speed*=1+AW_STORMFX_SPEED_RANDOM*r_speed;
    side=speed*AW_STORMFX_SIDE*r_side;
    /* along the wind, a little across it (the axis a quarter turn to its left), a little down */
    vel[0]=wind[0]*speed-wind[1]*side;
    vel[1]=wind[1]*speed+wind[0]*side;
    vel[2]=-speed*down;
}

/* -1 .. 1, from the motes' own stream: the game's rolls (AW_Roll, the C library's rand) never see the storm */
static float roll(aw_stormfx_t *s)
{
    unsigned int x=s->seed?s->seed:0x9E3779B9u;
    x^=x<<13;x^=x>>17;x^=x<<5;s->seed=x;
    return (float)(x>>16)/32767.5f-1;
}
static void place(aw_stormfx_t *s,aw_stormfx_mote_t *m,int axis_kept)
{
    static const float half[3]={AW_STORMFX_HALF,AW_STORMFX_HALF,AW_STORMFX_HALF_Z};
    int k;
    for(k=0;k<3;k++)if(k!=axis_kept)m->org[k]=s->centre[k]+roll(s)*half[k];
}
static void launch(aw_stormfx_t *s,aw_stormfx_mote_t *m)
{
    float r_speed=roll(s),r_side=roll(s);
    AW_StormFxVelocity(s->kind,s->wind,r_speed,r_side,m->vel);
    m->shade=roll(s)<0.2f?0:1;         /* 60 % the first (lighter) shade */
    m->big=roll(s)>0.8f;               /* one in ten (Quake III's flurry: the large faint flake) */
    m->phase=(unsigned char)((s->seed>>3)&31);
}
void AW_StormFxStep(aw_stormfx_t *s,int kind,int look,const float wind[2],const float eye[3],const float forward[3],
                    int want,float seconds)
{
    static const float half[3]={AW_STORMFX_HALF,AW_STORMFX_HALF,AW_STORMFX_HALF_Z};
    float turned,d,side[2],old_clock,w;
    int i,k,tries,step_old,step_new;
    if(kind<0 || kind>=AW_STORMFX_KINDS || want<=0){s->alive=0;s->kind=kind<0 || kind>=AW_STORMFX_KINDS?AW_STORMFX_NONE:kind;return;}
    if(want>AW_STORMFX_MAX)want=AW_STORMFX_MAX;
    if(!(seconds>0))seconds=0;
    if(seconds>0.25f)seconds=0.25f;
    if(kind!=s->kind){s->alive=0;s->kind=kind;}
    turned=wind[0]*s->wind[0]+wind[1]*s->wind[1];
    s->wind[0]=wind[0];s->wind[1]=wind[1];
    s->centre[0]=eye[0]+forward[0]*AW_STORMFX_AHEAD;
    s->centre[1]=eye[1]+forward[1]*AW_STORMFX_AHEAD;
    s->centre[2]=eye[2]+AW_STORMFX_MID_Z;
    if(s->alive>want)s->alive=want;
    /* the wind turned more than about 18 degrees (a teleport, Red Mountain passed): every mote takes the new one */
    if(!(turned>0.95f))for(i=0;i<s->alive;i++)launch(s,&s->mote[i]);
    while(s->alive<want){
        aw_stormfx_mote_t *m=&s->mote[s->alive++];
        place(s,m,-1);launch(s,m);s->spawned++;
    }
    old_clock=s->wobble_clock;
    s->wobble_clock+=seconds*AW_STORMFX_WOBBLE_RATE;
    while(s->wobble_clock>=32)s->wobble_clock-=32;
    side[0]=-s->wind[1];side[1]=s->wind[0];
    for(i=0;i<s->alive;i++){
        aw_stormfx_mote_t *m=&s->mote[i];
        for(k=0;k<3;k++)m->org[k]+=m->vel[k]*seconds;
        if(look==AW_STORMFX_FLURRY){
            /* the turbulence across the wind: the wobble's change since the last step, so it never adds up */
            step_old=(m->phase+(int)old_clock)&31;step_new=(m->phase+(int)s->wobble_clock)&31;
            w=AW_STORMFX_WOBBLE*(float)(aw_stormfx_wobble[step_new]-aw_stormfx_wobble[step_old])/127.0f;
            m->org[0]+=side[0]*w;m->org[1]+=side[1]*w;
        }
        for(k=0;k<3;k++){
            d=m->org[k]-s->centre[k];
            if(!(d>-half[k] && d<half[k])){
                /* out of the box on this side: back in on the other, at a new place across, a new flight */
                for(tries=0;tries<3 && !(d>-half[k] && d<half[k]);tries++){
                    m->org[k]+=d>0?-2*half[k]:2*half[k];
                    d=m->org[k]-s->centre[k];
                }
                if(!(d>-half[k] && d<half[k]))place(s,m,-1);   /* far away (a teleport, a NaN): anywhere in it */
                else place(s,m,k);
                launch(s,m);s->wrapped++;
                break;
            }
        }
    }
}
