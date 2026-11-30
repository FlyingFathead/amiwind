/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stormfx.c: the storm sprites in the game (BLIGHT-WIND-SPRITES-68, v0.0.70; the rules and the looks: aw_stormfx.h,
 * aw_stormfx_rules.c, aw_stormfx_draw.c). Outdoors, while an ash storm, a blight storm or a blizzard blows at the
 * player (aw_weather.c AW_WeatherFalling, AW_WeatherStorm), the motes are stepped each client frame (aw_atmos.c
 * AW_AtmosUpdate) and drawn over the particles with the same view (r_part.c R_DrawParticles, through the hook
 * aw_stormfx_draw). Their count follows the storm's strength, so they come and go with its transition.
 *
 * Settings (not saved): aw_stormfx (dbg stormsprites) 6 each storm its own look (the default since v0.0.70-dev7, the
 * maintainer's choice from the clips: the sprites in ash and blight storms, the streaks in blizzards; aw_stormfx_rules.c
 * AW_StormFxStormLook), 0 off, 1 dots, 2 streaks (the default before), 3 trails, 4 flurry, 5 sprites in every storm;
 * aw_stormfx_count (dbg stormsprites count) 0 each look's own count, else up
 * to AW_STORMFX_MAX. Their own switch, beside aw_atmos (the falling weather and the smoke). The see-through colours are
 * built 16 palette searches a frame (AW_UIColor), the solid ones drawn until they are ready. Resident: the motes
 * (AW_STORMFX_MAX x 28 bytes) and the kind's 1,024 colour entries. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_sky.h"
#include "aw_weather.h"
#include "aw_stormfx.h"

static cvar_t aw_stormfx={"aw_stormfx","6"};
static cvar_t aw_stormfx_count={"aw_stormfx_count","0"};
static aw_stormfx_t storm;
static aw_stormfx_colours_t storm_colours;
static double storm_last=-1;
static int storm_look;                                /* the look of the last step (AW_StormFxLookFor), 0 none */
extern void (*aw_stormfx_draw)(void);                 /* r_part.c: NULL, none */
/* dbg atmos status: since the last status */
static double step_seconds,draw_seconds;
static unsigned long step_frames,draw_frames;
static aw_stormfx_count_t counts;
static int last_want,last_strength;

int AW_StormFxLookSetting(void)
{
    int look=(int)aw_stormfx.value;
    return look<0 || look>AW_STORMFX_BY_STORM?0:look;
}
int AW_StormFxCountSetting(void)
{
    int n=(int)aw_stormfx_count.value;
    return n<0?0:n>AW_STORMFX_MAX?AW_STORMFX_MAX:n;
}

int AW_StormFxColoursStep(aw_stormfx_colours_t *c,int kind,int steps)
{
    int rgb[3],base,shade,level,i,k,mix,e,target[2][3];
    if(kind<0 || kind>=AW_STORMFX_KINDS)return 0;
    AW_StormFxColour(kind,0,target[0]);AW_StormFxColour(kind,1,target[1]);
    if(c->kind!=kind){
        c->kind=kind;c->built=0;
        memset(&c->paint,0,sizeof c->paint);
        for(shade=0;shade<2;shade++)c->paint.solid[shade]=(unsigned char)AW_UIColor(target[shade][0],target[shade][1],target[shade][2]);
        c->paint.sprite=kind==AW_STORMFX_BLIZZARD?aw_stormfx_sprite_flake:aw_stormfx_sprite_grit;
    }
    if(!host_basepal)return 0;
    for(;steps>0 && c->built<AW_STORMFX_TABLE_ENTRIES;steps--){
        e=c->built++;
        shade=e/512;level=(e/256)&1;i=e&255;
        mix=level?AW_STORMFX_LEVEL_33:AW_STORMFX_LEVEL_66;
        for(k=0;k<3;k++){base=host_basepal[i*3+k];rgb[k]=base+(target[shade][k]-base)*mix/256;}
        c->table[shade][level][i]=(unsigned char)AW_UIColor(rgb[0],rgb[1],rgb[2]);
        if(i==255){
            if(level)c->paint.blend33[shade]=c->table[shade][1];
            else c->paint.blend66[shade]=c->table[shade][0];
        }
    }
    return c->built>=AW_STORMFX_TABLE_ENTRIES;
}

/* r_part.c R_DrawParticles, after the particles: the 3D view as the particles had it */
static void storm_draw(void)
{
    aw_stormfx_view_t v;double t0;int look=storm_look;     /* the look the motes were stepped in */
    if(!storm.alive || !look || !d_viewbuffer)return;
    t0=Sys_FloatTime();
    v.buffer=(unsigned char *)d_viewbuffer;v.rowbytes=screenwidth;
    v.zbuffer=d_pzbuffer;v.zwidth=(int)d_zwidth;
    v.left=d_vrectx;v.top=d_vrecty;v.right=r_refdef.vrectright-1;v.bottom=r_refdef.vrectbottom-1;
    VectorCopy(r_origin,v.origin);VectorCopy(r_pright,v.right_axis);VectorCopy(r_pup,v.up_axis);VectorCopy(r_ppn,v.forward);
    v.xcenter=xcenter;v.ycenter=ycenter;v.scale=xscaleshrink;
    v.pix_shift=d_pix_shift;v.pix_min=d_pix_min;v.pix_max=d_pix_max;v.night=d_nightshade;
    AW_StormFxDraw(&storm,look,&v,&storm_colours.paint,AW_STORMFX_PIXELS,&counts);
    draw_seconds+=Sys_FloatTime()-t0;draw_frames++;
}

void AW_StormFxIndoors(void) {storm.alive=0;storm_last=-1;storm_look=0;}

void AW_StormFxUpdate(void)
{
    int look,strength=0,kind;float dir[2],seconds;double t0,now=cl.time;
    kind=AW_StormFxKind(AW_WeatherFalling(&strength),AW_WeatherCurrent());
    look=AW_StormFxLookFor(AW_StormFxLookSetting(),kind);      /* by storm (the default) or one look everywhere */
    seconds=storm_last<0 || now<storm_last?0:(float)(now-storm_last);   /* the game's clock: paused, they hold */
    storm_last=now;
    if(!look || kind<0 || strength<=0){storm.alive=0;storm_look=0;last_want=0;last_strength=strength;return;}
    storm_look=look;
    t0=Sys_FloatTime();
    if(!AW_WeatherStorm(dir)){dir[0]=0;dir[1]=1;}      /* no direction given: north, the blizzard's (aw_weather.h) */
    if(storm_colours.built<AW_STORMFX_TABLE_ENTRIES || storm_colours.kind!=kind)AW_StormFxColoursStep(&storm_colours,kind,16);
    last_want=AW_StormFxBudget(look,AW_StormFxCountSetting(),strength,AW_WEATHER_STEPS);last_strength=strength;
    AW_StormFxStep(&storm,kind,look,dir,r_refdef.vieworg,vpn,last_want,seconds);
    step_seconds+=Sys_FloatTime()-t0;step_frames++;
}

void AW_StormFxStatus(void)
{
    int setting=AW_StormFxLookSetting();
    unsigned long d=draw_frames?draw_frames:1;
    Con_Printf("Storm sprites (aw_stormfx %d: %s; aw_stormfx_count %d): %s drawn as %s, %d flying of %d (strength %d/%d), "
               "wind %d %d /100; colours %d/%d ready\n",setting,AW_StormFxLookName(setting),AW_StormFxCountSetting(),
               storm.alive?AW_StormFxKindName(storm.kind):"no storm here",storm.alive?AW_StormFxLookName(storm_look):"-",
               storm.alive,last_want,last_strength,AW_WEATHER_STEPS,(int)(storm.wind[0]*100),(int)(storm.wind[1]*100),
               storm_colours.built,AW_STORMFX_TABLE_ENTRIES);
    Con_Printf("Storm sprites since the last status: %lu steps in %ld us a step; %lu frames drawn in %ld us a frame, %lu "
               "drawn and %lu pixels a frame (budget %d), %lu left out past it, %lu hidden\n",step_frames,
               step_frames?(long)(step_seconds*1e6/step_frames):0L,draw_frames,
               draw_frames?(long)(draw_seconds*1e6/draw_frames):0L,counts.drawn/d,counts.pixels/d,AW_STORMFX_PIXELS,
               counts.over,counts.hidden);
    step_seconds=draw_seconds=0;step_frames=draw_frames=0;memset(&counts,0,sizeof counts);
}

void AW_StormFxInit(void)
{
    Cvar_RegisterVariable(&aw_stormfx);
    Cvar_RegisterVariable(&aw_stormfx_count);
    storm.kind=AW_STORMFX_NONE;storm_colours.kind=AW_STORMFX_NONE;
    aw_stormfx_draw=storm_draw;
}
