/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_demowind.c: DemoWind, the effects test kit (docs/DEMOWIND.md; the maintainer, desktop chat 2026-10-28: a
 * fullscreen AGA set of cheap effects, no world, browsed one after another, each with its cost on screen).
 *
 * dbg demowind [on / off / next / prev / effect 1-14 / dist 0-7 / storm 0-2 / efx 1-5 / status]: while on, the world
 * is not drawn; the whole screen is
 * the effect. Keys: Right / N next effect, Left / P previous, Up / Down the distance step, Esc leaves.
 *
 * Effects (both are Quake's own two-layer scrolling sky: a solid back layer and a holed cloud layer at another speed,
 * composed into one 128x128 tile per frame, then one lookup per screen pixel, as r_sky.c R_MakeSky + d_sky.c do):
 *   1 the plain sky: the game's Clear weather colours and cloud speed (Morrowind.ini [Weather Clear]);
 *   2 the Red Mountain sky: a dark blood-red back layer and fast blight/ash clouds, with a palette shift by the
 *     distance to the mountain in eight steps (0 Seyda Neen .. 7 the crater): the colours and cloud speeds of the
 *     game's own data, read from Morrowind.esm and Morrowind.ini in a container on 2026-10-28: the Red Mountain
 *     region's weather is Blight 100 % (REGN WEAT), the Ashlands' Ashstorm 30 %; [Weather Blight] Sky Day 90,35,35,
 *     Sky Night 44,14,14, Fog Day 128,19,19, Sun Day 224,84,84, Cloud Speed 9; [Weather Ashstorm] Sky Day 124,73,58;
 *     [Weather Clear] Sky Day 95,135,203, Fog Day 206,227,255, Sun Day 255,252,238, Cloud Speed 1.25.
 * The textures are our own, made here from seeded value noise (no picture from any game). A step change bakes the
 * palette shift into the two index tiles (32,768 table lookups, once), so the per-frame work of the two effects is
 * the same: the cost shown is measured, never estimated. Nothing is resident until dbg demowind on; off frees it.
 *
 * Effects 3 and 4 (GHOSTFENCE-PARTICLES-NOT-DRAWN-68): the Ghostfence curtain filling the whole screen, the worst case
 * of the curtain in view, each pixel through the world's own span loop for it (d_scan.c D_DrawTurbulent8Span, on a
 * wall facing the view, the 64 x 64 texture once every DW_CURTAIN_REPEAT pixels): 3 the rippling of today (Quake's
 * turbulence, the curtain's composed layers held at time 0 as its texture), 4 the original's three layers composed
 * every frame (aw_curtain_rules.c AW_CurtainCompose and AW_CurtainBlock, as aw_curtain 1 draws them) and drawn
 * straight (the still table). Their difference is the compose; both need the image's id1/world/curtain.awc.
 *
 * Effects 5 to 9 (BLIGHT-WIND-SPRITES-68, v0.0.70): the storm sprites' five looks (aw_stormfx.h: 5 Quake's dots, 6
 * the streaks, 7 Quake II's trails, 8 Quake III's flurry, 9 temporary sprite entities), flying almost horizontally
 * across the view from left to right along a wind blowing a little away from the eye, in front of a storm backdrop
 * of our own (a gradient and the back layer's noise, drifting with the wind; not timed). Up / Down picks the storm:
 * 0 the ash storm (grey-brown), 1 the blight storm (red-brown), 2 the blizzard (white and pale blue). The motes, the
 * looks and the colours are the game's own code (aw_stormfx_rules.c, aw_stormfx_draw.c, aw_stormfx.c), seen through
 * a 90-degree view from an eye at the origin with no depth buffer; the count is the game's setting (dbg stormsprites
 * count, 0 each look's own). The cost shown is the step and the drawing, measured; the bake is the storm's 1,024
 * see-through colours, built once a storm.
 *
 * Effects 10 to 14 (EFFECT-ACTIVATORS-DRAWN-72, v0.0.72): the original's effect activators, one effect per kind, each as
 * the game draws it (aw_efx.h: the rules and the drawing of aw_efx_rules.c and aw_efx_draw.c, the designs the builder
 * made from the kind's own model, the image's id1/world/efx.dat and efx.spr): 10 the waterfall mist, 11 the water
 * spray, 12 steam, 13 smoke, 14 bubbles. A row of the kind's emitters (as many as the game draws at most) stands across the view at the
 * distance step (Up / Down: 0 at 24 units, arm's length, .. 7 at 560 units), over a backdrop of our own (a gradient and
 * the noise, still; not timed). The cost shown is the emitters' step and the drawing, measured, with the pixels visited
 * and written a frame against the budget (AW_EFX_PIXELS), and the sprites thinned or left out past it; the bytes are the
 * designs as loaded. Without the table (an image older than v0.0.72) they say so. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_tryalloc.h"
#include "aw_curtain.h"
#include "aw_stormfx.h"
#include "aw_efx.h"

byte R_SkyNearest(int r,int g,int b);	/* r_sky.c */

#define DW_SIZE 128
#define DW_TILE (DW_SIZE*DW_SIZE)
#define DW_STEPS 8
#define DW_AVG 32
#define DW_EFFECTS 14
#define DW_EFX_KINDS 5			/* effects 10 .. 14: the effect kinds 1 .. 5 (aw_efx.h; the sparkle, 6, is a room's alone) */
#define DW_CURTAIN_RIPPLE 2		/* effect 3 */
#define DW_CURTAIN_LAYERS 3		/* effect 4 */
#define DW_STORM 4			/* effects 5 .. 9: the storm sprites' looks 1 .. 5 */
#define DW_EFX 9			/* effects 10 .. 14: the effect kinds 1 .. 5 (aw_efx.h) */
#define DW_CURTAIN_REPEAT 80
#define DW_CURTAIN_BYTES (AW_CURTAIN_SIZE*AW_CURTAIN_SIZE+AW_CURTAIN_DRAWN*AW_CURTAIN_DRAWN)
#define DW_STORM_BYTES (sizeof(aw_stormfx_t)+AW_STORMFX_KINDS*sizeof(aw_stormfx_colours_t))

typedef struct {
    byte *noise_back,*noise_cloud;	/* our own texture sources, 0..255 */
    byte *back,*cloud,*tile;		/* palette-index tiles: back layer, cloud layer (0 = hole), the composed sky */
    byte *curtain;			/* the composed curtain and the 64 x 64 block drawn from it */
    aw_stormfx_t *storm;		/* the storm sprites' motes and their three storms' colours */
    aw_stormfx_colours_t *storm_colours;
    byte lut_back[64],lut_cloud[64],storm_ramp[32];
    int on,effect,step,baked_effect,baked_step,frames;
    double start,sum,avg[DW_EFFECTS],bake_ms,storm_last;
    int avg_frames[DW_EFFECTS],logged[DW_EFFECTS][DW_STEPS];
    float speed,coverage;
    /* the storm sprites: the averages by look and storm, and this window's step, drawing and pixels */
    double storm_avg[AW_STORMFX_LOOKS][AW_STORMFX_KINDS],step_sum,draw_sum;
    unsigned long storm_pixels[AW_STORMFX_LOOKS][AW_STORMFX_KINDS],pixel_sum;
    int storm_alive;
    /* the effect kinds (effects 10 to 14): the image's designs as loaded, the sprites of a frame, and the averages by
     * kind and distance step (milliseconds and pixels visited a frame) */
    unsigned char *efx_raw;
    aw_efx_table_t *efx;
    aw_efx_sprite_t *efx_sprites;
    int efx_state,efx_count;			/* 1 loaded, -1 none or refused, 0 not tried; the sprites of a frame */
    unsigned long efx_size;			/* the file's bytes */
    const char *efx_why;
    double efx_load_ms,efx_avg[AW_EFX_KINDS][DW_STEPS];
    unsigned long efx_visited[AW_EFX_KINDS][DW_STEPS],efx_written_sum,efx_thinned_sum,efx_over_sum,efx_sprite_sum;
} dw_t;
static dw_t dw;
static const char *dw_names[DW_EFFECTS]={"PLAIN SKY (CLEAR WEATHER)","RED MOUNTAIN SKY (BLIGHT)",
    "GHOSTFENCE CURTAIN (RIPPLE, AS BEFORE)","GHOSTFENCE CURTAIN (THE ORIGINAL'S LAYERS)",
    "STORM SPRITES: DOTS (QUAKE)","STORM SPRITES: STREAKS","STORM SPRITES: TRAILS (QUAKE II)",
    "STORM SPRITES: FLURRY (QUAKE III)","STORM SPRITES: SPRITES (TEMP ENTITIES)",
    "EFFECT: WATERFALL MIST","EFFECT: WATER SPRAY","EFFECT: STEAM","EFFECT: SMOKE","EFFECT: BUBBLES"};
/* the effect kinds' scenes: the distance of the row of emitters by step (local units), how many (the most the game
 * draws of the kind), and the backdrops (our own: a wet rock wall, a plaza at dusk, the Red Mountain's ground, a dusk
 * sky, deep water) */
static const float dw_efx_dist[DW_STEPS]={24,40,64,96,144,224,352,560};
static const int dw_efx_emitters[DW_EFX_KINDS]={6,6,4,4,4};
static const int dw_efx_dark[DW_EFX_KINDS][3]={{14,22,26},{44,50,72},{38,22,18},{40,40,58},{6,18,28}};
static const int dw_efx_light[DW_EFX_KINDS][3]={{64,80,84},{136,126,116},{112,74,56},{128,110,104},{28,66,78}};
static const char *const dw_efx_tags[DW_EFX_KINDS]={"MST","SPR","STM","SMK","BUB"};
static const char *dw_storms[AW_STORMFX_KINDS]={"ASH STORM: GREY-BROWN","BLIGHT STORM: RED-BROWN",
    "BLIZZARD: WHITE AND BLUE"};
/* the storm backdrops (our own): the ramp from dark to light the gradient and the noise are drawn in */
static const int dw_storm_dark[AW_STORMFX_KINDS][3]={{58,44,34},{52,16,14},{66,74,86}};
static const int dw_storm_light[AW_STORMFX_KINDS][3]={{150,122,98},{150,62,50},{198,206,216}};
/* the wind across the view: to the right (the view's right is -y), a little away from the eye */
static const float dw_wind[2]={0.34f,-0.94f};
static const char *dw_places[DW_STEPS]={"Seyda Neen","Ascadian Isles","Ashlands edge","Ald'ruhn",
    "Ghostfence outside","Ghostfence","inner slopes","the crater"};

/* ---- our own textures: tileable value noise ---- */
static unsigned dw_hash(int x,int y,int seed)
{
    unsigned h=(unsigned)(x*374761393+y*668265263+seed*1442695041);
    h=(h^(h>>13))*1274126177u;
    return (h^(h>>16))&255;
}
static int dw_value(int x,int y,int period,int seed)
{
    int cell=DW_SIZE/period,x0=x/cell,y0=y/cell,fx=(x%cell)*256/cell,fy=(y%cell)*256/cell;
    int x1=(x0+1)%period,y1=(y0+1)%period,a,b,c,d,top,bottom;
    fx=fx*fx*(768-2*fx)/65536;fy=fy*fy*(768-2*fy)/65536;	/* smoothstep */
    a=dw_hash(x0,y0,seed);b=dw_hash(x1,y0,seed);c=dw_hash(x0,y1,seed);d=dw_hash(x1,y1,seed);
    top=a*256+(b-a)*fx;bottom=c*256+(d-c)*fx;
    return (top*256+(bottom-top)*fy)>>16;
}
static void dw_make_noise(void)
{
    int x,y,v;
    for(y=0;y<DW_SIZE;y++)for(x=0;x<DW_SIZE;x++){
        v=(dw_value(x,y,4,7)*2+dw_value(x,y,8,11))/3;
        dw.noise_back[y*DW_SIZE+x]=(byte)v;
        /* billowing ash: four octaves, the fine ones weaker */
        v=(dw_value(x,y,4,3)*8+dw_value(x,y,8,5)*4+dw_value(x,y,16,9)*2+dw_value(x,y,32,13))/15;
        dw.noise_cloud[y*DW_SIZE+x]=(byte)v;
    }
}

/* ---- colours: the game's weather data, mixed by the distance step ---- */
static void dw_mix(const int *a,const int *b,int m,int out[3]) {int k;for(k=0;k<3;k++)out[k]=(a[k]*(256-m)+b[k]*m)/256;}
static void dw_ramp(byte *lut,const int lo[3],const int hi[3],int bands)
{
    int i,k,f,rgb[3];
    for(i=0;i<64;i++){
        f=bands?((i*bands/64)*63/(bands-1>0?bands-1:1)):i;	/* bands: hard-edged steps, the steep contrast */
        if(f>63)f=63;
        for(k=0;k<3;k++)rgb[k]=lo[k]+(hi[k]-lo[k])*f/63;
        lut[i]=R_SkyNearest(rgb[0],rgb[1],rgb[2]);
    }
}
static void dw_bake(void)
{
    static const int clear_sky[3]={95,135,203},clear_fog[3]={206,227,255},clear_sun[3]={255,252,238};
    static const int blight_sky[3]={90,35,35},blight_night[3]={44,14,14},blight_fog[3]={128,19,19};
    static const int blight_sun[3]={224,84,84},ash_sky[3]={124,73,58};
    int back_lo[3],back_hi[3],cloud_lo[3],cloud_hi[3],tmp[3],tmp2[3],m,i,v,thr,k;double t0=Sys_FloatTime();
    if(dw.effect>=DW_EFX){
        /* the effect kinds: the backdrop's ramp (the designs were loaded on start) */
        int kind=dw.effect-DW_EFX,rgb[3];
        for(i=0;i<32;i++){
            for(k=0;k<3;k++)rgb[k]=dw_efx_dark[kind][k]+(dw_efx_light[kind][k]-dw_efx_dark[kind][k])*i/31;
            dw.storm_ramp[i]=R_SkyNearest(rgb[0],rgb[1],rgb[2]);
        }
        dw.baked_effect=dw.effect;dw.baked_step=dw.step;
        dw.bake_ms=(Sys_FloatTime()-t0)*1000.0;
        return;
    }
    if(dw.effect>=DW_STORM){
        /* the storm sprites: the storm's 1,024 see-through colours (once a storm) and the backdrop's ramp */
        int kind=dw.step,rgb[3];
        AW_StormFxColoursStep(&dw.storm_colours[kind],kind,AW_STORMFX_TABLE_ENTRIES);
        for(i=0;i<32;i++){
            for(k=0;k<3;k++)rgb[k]=dw_storm_dark[kind][k]+(dw_storm_light[kind][k]-dw_storm_dark[kind][k])*i/31;
            dw.storm_ramp[i]=R_SkyNearest(rgb[0],rgb[1],rgb[2]);
        }
        dw.baked_effect=dw.effect;dw.baked_step=dw.step;
        dw.bake_ms=(Sys_FloatTime()-t0)*1000.0;
        return;
    }
    m=dw.effect==1?dw.step*256/(DW_STEPS-1):0;
    for(k=0;k<3;k++)tmp[k]=clear_sky[k]*3/4;
    dw_mix(tmp,blight_night,m,back_lo);
    if(dw.effect==1 && dw.step==DW_STEPS-1)for(k=0;k<3;k++)back_lo[k]/=2;	/* the crater: darker still */
    dw_mix(clear_sky,blight_sky,m,back_hi);
    for(k=0;k<3;k++)tmp[k]=clear_fog[k]*3/4,tmp2[k]=ash_sky[k]/2;
    dw_mix(tmp,tmp2,m,cloud_lo);
    dw_mix(clear_sun,m>128?blight_sun:blight_fog,m,cloud_hi);
    dw_ramp(dw.lut_back,back_lo,back_hi,0);
    dw_ramp(dw.lut_cloud,cloud_lo,cloud_hi,dw.effect==1?5:0);
    dw.speed=(float)(1.25+(9.0-1.25)*m/256.0);		/* Cloud Speed, Clear 1.25 .. Blight 9 */
    dw.coverage=(float)(0.55-0.25*m/256.0);			/* more of the sky under ash nearer the mountain */
    thr=(int)(dw.coverage*255);
    for(i=0;i<DW_TILE;i++){
        dw.back[i]=dw.lut_back[dw.noise_back[i]>>2];
        v=dw.noise_cloud[i];
        if(v<thr)dw.cloud[i]=0;
        else{v=(v-thr)*63*3/(255-thr);if(v>63)v=63;dw.cloud[i]=dw.lut_cloud[v];if(!dw.cloud[i])dw.cloud[i]=dw.lut_cloud[63];}
    }
    if(dw.effect==DW_CURTAIN_RIPPLE && dw.curtain && AW_CurtainTable()){
        /* the rippling curtain's texture: the composed layers held at time 0 */
        AW_CurtainCompose(AW_CurtainTable(),0,dw.curtain);
        AW_CurtainBlock(dw.curtain,AW_CURTAIN_SIZE,dw.curtain+AW_CURTAIN_SIZE*AW_CURTAIN_SIZE);
    }
    dw.baked_effect=dw.effect;dw.baked_step=dw.step;
    dw.bake_ms=(Sys_FloatTime()-t0)*1000.0;
}

/* ---- the frame: Quake's two-layer compose, then one lookup per pixel ---- */
static void dw_compose(double time)
{
    int x,y,fx=(int)(time*dw.speed*4),bx=(int)(time*dw.speed),row,brow;byte c;
    for(y=0;y<DW_SIZE;y++){
        row=((y+fx)&(DW_SIZE-1))*DW_SIZE;brow=((y+bx)&(DW_SIZE-1))*DW_SIZE;
        for(x=0;x<DW_SIZE;x++){
            c=dw.cloud[row+((x+fx)&(DW_SIZE-1))];
            dw.tile[y*DW_SIZE+x]=c?c:dw.back[brow+((x+bx)&(DW_SIZE-1))];
        }
    }
}
static void dw_st(float u,float v,const vec3_t f,const vec3_t r,const vec3_t up,int *s,int *t)
{
    vec3_t e;float scale=(float)(vid.width>vid.height?vid.width:vid.height);
    float wu=8192.0f*(u-vid.width*.5f)/scale,wv=8192.0f*(vid.height*.5f-v)/scale;
    e[0]=4096*f[0]+wu*r[0]+wv*up[0];e[1]=4096*f[1]+wu*r[1]+wv*up[1];e[2]=(4096*f[2]+wu*r[2]+wv*up[2])*3;
    VectorNormalize(e);
    *s=(int)(200.0f*e[0]*65536.0f);*t=(int)(200.0f*e[1]*65536.0f);
}
static void dw_draw_sky(double time)
{
    vec3_t angles,f,r,up;int x,y,n,s,t,s2,t2,ss,ts;byte *dest;
    angles[0]=-25;angles[1]=(float)(time*6.0);angles[2]=0;	/* looking up 25 degrees, a slow 6 deg/s pan */
    AngleVectors(angles,f,r,up);
    for(y=0;y<(int)vid.height;y++){
        dest=vid.buffer+y*vid.rowbytes;
        for(x=0;x<(int)vid.width;x+=16){
            n=(int)vid.width-x;if(n>16)n=16;
            dw_st((float)x,(float)y,f,r,up,&s,&t);dw_st((float)(x+n),(float)y,f,r,up,&s2,&t2);
            ss=(s2-s)/n;ts=(t2-t)/n;
            while(n--){*dest++=dw.tile[((t>>16)&(DW_SIZE-1))*DW_SIZE+((s>>16)&(DW_SIZE-1))];s+=ss;t+=ts;}
        }
    }
}

/* effects 3 and 4: the curtain over the whole screen, each pixel as d_scan.c D_DrawTurbulent8Span draws it; 0 without
 * the image's curtain table */
static int dw_curtain(double time)
{
    const aw_curtain_t *c=AW_CurtainTable();
    byte *composed=dw.curtain,*block=dw.curtain+AW_CURTAIN_SIZE*AW_CURTAIN_SIZE,*dest;
    int x,y,s,t,step=(AW_CURTAIN_DRAWN<<16)/DW_CURTAIN_REPEAT,sturb,tturb,*turb;
    if(!c)return 0;
    if(dw.effect==DW_CURTAIN_LAYERS){
        AW_CurtainCompose(c,(unsigned long)(time*1000.0),composed);
        AW_CurtainBlock(composed,AW_CURTAIN_SIZE,block);
        turb=stillturbtable;
    }else turb=sintable+((int)(time*SPEED)&(CYCLE-1));
    for(y=0;y<(int)vid.height;y++){
        dest=vid.buffer+y*vid.rowbytes;s=0;t=y*step;
        for(x=0;x<(int)vid.width;x++){
            sturb=((s+turb[(t>>16)&(CYCLE-1)])>>16)&63;
            tturb=((t+turb[(s>>16)&(CYCLE-1)])>>16)&63;
            *dest++=block[(tturb<<6)+sturb];
            s+=step;
        }
    }
    return 1;
}

/* effects 5 to 9: the storm backdrop (not timed), then the motes stepped and drawn (timed: the step and the drawing) */
static void dw_storm_backdrop(double time)
{
    int x,y,h=(int)vid.height,w=(int)vid.width,horizon=h*3/5,base,i,sx=(int)(time*24.0),sy=(int)(time*6.0);byte *dest;
    const byte *noise;
    for(y=0;y<h;y++){
        dest=vid.buffer+y*vid.rowbytes;
        base=y<horizon?6+20*y/(horizon>0?horizon:1):26-14*(y-horizon)/(h-horizon>0?h-horizon:1);
        noise=dw.noise_back+((y-sy)&(DW_SIZE-1))*DW_SIZE;
        for(x=0;x<w;x++){
            i=base+(noise[(x-sx)&(DW_SIZE-1)]>>4)-8;      /* the back layer's noise drifting with the wind */
            if(i<0)i=0;
            if(i>31)i=31;
            *dest++=dw.storm_ramp[i];
        }
    }
}
static void dw_storm(double now,double *step_ms,double *draw_ms,unsigned long *pixels)
{
    static const float eye[3]={0,0,0},forward[3]={1,0,0};
    aw_stormfx_view_t v;int look=dw.effect-DW_STORM+1,kind=dw.step,want;double t0,t1;float seconds;
    float scale=(float)((int)vid.width-6)/2.0f;      /* a 90-degree view, as Quake's xscaleshrink */
    seconds=dw.storm_last<0?0:(float)(now-dw.storm_last);dw.storm_last=now;
    dw_storm_backdrop(now-dw.start);
    memset(&v,0,sizeof v);
    v.buffer=vid.buffer;v.rowbytes=(int)vid.rowbytes;v.zbuffer=NULL;
    v.left=0;v.top=0;v.right=(int)vid.width-1;v.bottom=(int)vid.height-1;
    v.forward[0]=1;v.right_axis[1]=-scale;v.up_axis[2]=scale;
    v.xcenter=(float)vid.width*0.5f;v.ycenter=(float)vid.height*0.5f;v.scale=scale;
    v.pix_shift=8-(int)((float)vid.width/320.0f+0.5f);
    v.pix_min=(int)vid.width/320;if(v.pix_min<1)v.pix_min=1;
    v.pix_max=(int)((float)vid.width/80.0f+0.5f);
    t0=Sys_FloatTime();
    want=AW_StormFxBudget(look,AW_StormFxCountSetting(),1,1);
    AW_StormFxStep(dw.storm,kind,look,dw_wind,eye,forward,want,seconds);
    t1=Sys_FloatTime();
    *pixels=AW_StormFxDraw(dw.storm,look,&v,&dw.storm_colours[kind].paint,AW_STORMFX_PIXELS,NULL);
    *step_ms=(t1-t0)*1000.0;*draw_ms=(Sys_FloatTime()-t1)*1000.0;
    dw.storm_alive=dw.storm->alive;
}

/* the effect kinds' table as loaded: the file, the parsed designs and frames, and a frame's sprites */
static unsigned long dw_efx_bytes(void)
{
    return dw.efx_state==1?dw.efx_size+(unsigned long)sizeof(aw_efx_table_t)+
                           (unsigned long)(AW_EFX_SPRITES_MAX*sizeof(aw_efx_sprite_t)):0;
}
static unsigned long dw_bytes(void)
{
    return 5UL*DW_TILE+DW_CURTAIN_BYTES+sizeof dw.lut_back+sizeof dw.lut_cloud+(unsigned long)DW_STORM_BYTES+dw_efx_bytes();
}
static void dw_efx_drop(void)
{
    free(dw.efx_raw);free(dw.efx);free(dw.efx_sprites);
    dw.efx_raw=NULL;dw.efx=NULL;dw.efx_sprites=NULL;dw.efx_size=0;
}
static void dw_free(void)
{
    free(dw.noise_back);free(dw.noise_cloud);free(dw.back);free(dw.cloud);free(dw.tile);free(dw.curtain);
    free(dw.storm);free(dw.storm_colours);
    dw.noise_back=dw.noise_cloud=dw.back=dw.cloud=dw.tile=dw.curtain=NULL;dw.storm=NULL;dw.storm_colours=NULL;dw.on=0;
    dw_efx_drop();dw.efx_state=0;
}
/* effects 10 to 14: the image's designs (id1/world/efx.dat) and their frames (id1/world/efx.spr), read once on start
 * into one block, kept while DemoWind is on; without them (an image older than v0.0.72, or a table the parser refuses)
 * the effects say why */
static void dw_efx_load(void)
{
    FILE *f=NULL,*g=NULL;int size,spr;double t0=Sys_FloatTime();
    dw.efx_state=-1;dw.efx_why="NO id1/world/efx.dat AND efx.spr IN THIS IMAGE";dw.efx_size=0;
    size=COM_FOpenFile(AW_EFX_PATH,&f);
    if(!f)return;
    spr=COM_FOpenFile(AW_EFX_FRAMES_PATH,&g);
    if(!g){fclose(f);return;}
    if(size<AW_EFX_HEAD || spr<AW_EFX_IDSP_HEAD || size>AW_EFX_BYTES_MAX || spr>AW_EFX_BYTES_MAX-size){
        fclose(f);fclose(g);dw.efx_why="THE EFFECT TABLE PAST ITS BOUNDS";return;
    }
    dw.efx_raw=AW_TryMalloc((unsigned long)size+(unsigned long)spr);
    dw.efx=AW_TryMalloc(sizeof(aw_efx_table_t));
    dw.efx_sprites=AW_TryMalloc(AW_EFX_SPRITES_MAX*sizeof(aw_efx_sprite_t));
    if(!dw.efx_raw || !dw.efx || !dw.efx_sprites){
        fclose(f);fclose(g);dw_efx_drop();dw.efx_why="NOT ENOUGH MEMORY FOR THE EFFECT TABLE";return;
    }
    if(fread(dw.efx_raw,1,(size_t)size,f)!=(size_t)size || fread(dw.efx_raw+size,1,(size_t)spr,g)!=(size_t)spr){
        fclose(f);fclose(g);dw_efx_drop();dw.efx_why="THE EFFECT TABLE NOT READ";return;
    }
    fclose(f);fclose(g);
    if(!AW_EfxParse(dw.efx_raw,(unsigned long)size,dw.efx_raw+size,(unsigned long)spr,dw.efx,&dw.efx_why)){
        dw_efx_drop();return;
    }
    dw.efx_size=(unsigned long)size+(unsigned long)spr;dw.efx_state=1;dw.efx_why=NULL;
    dw.efx_load_ms=(Sys_FloatTime()-t0)*1000.0;
}
static int dw_start(void)
{
    if(dw.on)return 1;
    dw.noise_back=AW_TryMalloc(DW_TILE);dw.noise_cloud=AW_TryMalloc(DW_TILE);
    dw.back=AW_TryMalloc(DW_TILE);dw.cloud=AW_TryMalloc(DW_TILE);dw.tile=AW_TryMalloc(DW_TILE);
    dw.curtain=AW_TryMalloc(DW_CURTAIN_BYTES);
    dw.storm=AW_TryMalloc(sizeof(aw_stormfx_t));
    dw.storm_colours=AW_TryMalloc(AW_STORMFX_KINDS*sizeof(aw_stormfx_colours_t));
    if(!dw.noise_back || !dw.noise_cloud || !dw.back || !dw.cloud || !dw.tile || !dw.curtain || !dw.storm || !dw.storm_colours){
        dw_free();Con_Printf("DemoWind: not enough memory for %lu bytes.\n",dw_bytes());return 0;
    }
    dw_make_noise();
    {int k;
     memset(dw.storm,0,sizeof(aw_stormfx_t));dw.storm->kind=AW_STORMFX_NONE;
     memset(dw.storm_colours,0,AW_STORMFX_KINDS*sizeof(aw_stormfx_colours_t));
     for(k=0;k<AW_STORMFX_KINDS;k++)dw.storm_colours[k].kind=AW_STORMFX_NONE;}
    dw_efx_load();
    dw.on=1;dw.baked_effect=dw.baked_step=-1;dw.start=Sys_FloatTime();dw.frames=0;dw.sum=0;dw.storm_last=-1;
    memset(dw.logged,0,sizeof dw.logged);
    Con_Printf("DemoWind on: %lu bytes (5 tiles of 128x128, the curtain's 32x32 and 64x64, 2 colour tables of 64, the storm sprites' %d motes and 3 storms' colours, the effect kinds' table). Keys: Left/Right effect, Up/Down distance or storm, Esc off.\n",
               dw_bytes(),AW_STORMFX_MAX);
    if(dw.efx_state==1)
        Con_Printf("DemoWind effect kinds: %d designs, %d frames, %lu bytes of %s and %s read in %.2f ms (%lu bytes as "
                   "loaded).\n",dw.efx->designs,dw.efx->frames,dw.efx_size,AW_EFX_PATH,AW_EFX_FRAMES_PATH,
                   dw.efx_load_ms,dw_efx_bytes());
    else Con_Printf("DemoWind effect kinds: %s.\n",dw.efx_why);
    return 1;
}
static void dw_select(int effect,int step)
{
    dw.effect=(effect+DW_EFFECTS)%DW_EFFECTS;
    if(step<0)step=0;
    if(step>DW_STEPS-1)step=DW_STEPS-1;
    /* the storm sprites: 0..2 the storm (the effect kinds: 0..7 the distance, as the skies) */
    if(dw.effect>=DW_STORM && dw.effect<DW_EFX && step>AW_STORMFX_KINDS-1)step=AW_STORMFX_KINDS-1;
    dw.step=step;dw.frames=0;dw.sum=0;dw.step_sum=dw.draw_sum=0;dw.pixel_sum=0;
    dw.efx_written_sum=dw.efx_thinned_sum=dw.efx_over_sum=dw.efx_sprite_sum=0;
}

int AW_DemoWindActive(void) {return dw.on;}

/* effects 5 to 9: one frame of the storm sprites, its cost averaged over DW_AVG frames by look and storm */
static void dw_storm_frame(void)
{
    char line[96];double step_ms,draw_ms;unsigned long pixels;int look=dw.effect-DW_STORM+1,kind=dw.step,y=4,l;
    dw_storm(Sys_FloatTime(),&step_ms,&draw_ms,&pixels);
    dw.step_sum+=step_ms;dw.draw_sum+=draw_ms;dw.pixel_sum+=pixels;dw.frames++;
    if(dw.frames==DW_AVG){
        dw.storm_avg[look-1][kind]=(dw.step_sum+dw.draw_sum)/DW_AVG;dw.storm_pixels[look-1][kind]=dw.pixel_sum/DW_AVG;
        dw.avg[dw.effect]=dw.storm_avg[look-1][kind];dw.avg_frames[dw.effect]=DW_AVG;
        if(!dw.logged[dw.effect][kind]){
            dw.logged[dw.effect][kind]=1;
            Con_Printf("DEMOWIND COST effect %d %s storm %d (%s): %.2f ms/frame (the step %.3f ms, the drawing %.3f ms) "
                       "over %d frames, %d sprites, %lu pixels a frame (budget %d), %lu bytes, bake %.2f ms, %dx%d\n",
                       dw.effect+1,dw_names[dw.effect],kind,AW_StormFxKindName(kind),dw.storm_avg[look-1][kind],
                       dw.step_sum/DW_AVG,dw.draw_sum/DW_AVG,DW_AVG,dw.storm_alive,dw.storm_pixels[look-1][kind],
                       AW_STORMFX_PIXELS,dw_bytes(),dw.bake_ms,vid.width,vid.height);
        }
        dw.frames=0;dw.step_sum=dw.draw_sum=0;dw.pixel_sum=0;
    }
    sprintf(line,"DEMOWIND %d/%d: STORM SPRITES %d/%d",dw.effect+1,DW_EFFECTS,look,AW_STORMFX_LOOKS);
    Draw_String(4,y,line);y+=10;
    Draw_String(4,y,(char *)dw_names[dw.effect]+15);y+=10;   /* the look's name after "STORM SPRITES: " */
    Draw_String(4,y,(char *)dw_storms[kind]);y+=10;
    sprintf(line,"%.2f MS  %d SPRITES  %lu PX",dw.avg_frames[dw.effect]?dw.storm_avg[look-1][kind]:step_ms+draw_ms,
            dw.storm_alive,dw.avg_frames[dw.effect]?dw.storm_pixels[look-1][kind]:pixels);
    Draw_String(4,y,line);y+=10;
    /* every look measured so far in this storm, milliseconds a frame */
    line[0]=0;
    for(l=0;l<AW_STORMFX_LOOKS;l++){
        static const char *const tag[AW_STORMFX_LOOKS]={"DOT","STR","TRL","FLU","SPR"};
        if(dw.storm_avg[l][kind]>0)sprintf(line+strlen(line),"%s %.2f ",tag[l],dw.storm_avg[l][kind]);
        if(l==2 && line[0]){Draw_String(4,y,line);y+=10;line[0]=0;}
    }
    if(line[0]){Draw_String(4,y,line);y+=10;}
    sprintf(line,"%lu BYTES  BAKE %.2f MS",dw_bytes(),dw.bake_ms);Draw_String(4,y,line);
    Draw_String(4,vid.height-34,"<- -> EFFECT  UP/DOWN STORM  ESC OFF");
    scr_copyeverything=1;
}

/* effects 10 to 14: one frame of an effect kind, a row of its emitters across a 90-degree view from an eye at the origin
 * (no depth buffer) at the distance step, over the backdrop (not timed); the emitters' step and the drawing timed, the
 * cost averaged over DW_AVG frames by kind and step */
static void dw_efx_frame(void)
{
    char line[112];int kind=dw.effect-DW_EFX+1,step=dw.step,design=-1,n=0,i,emitters,y=4,k;
    double now=Sys_FloatTime(),t0,t1,emit_ms,draw_ms;aw_efx_view_t v;aw_efx_count_t c;
    float scale=(float)((int)vid.width-6)/2.0f,spacing,lift,at[3];      /* a 90-degree view, as Quake's xscaleshrink */
    const aw_efx_design_t *d;
    dw_storm_backdrop(0);
    sprintf(line,"DEMOWIND %d/%d: %s",dw.effect+1,DW_EFFECTS,dw_names[dw.effect]);Draw_String(4,y,line);y+=10;
    if(dw.efx_state==1)design=AW_EfxDesignOfKind(dw.efx,kind);
    if(design<0){
        Draw_String(4,y,(char *)(dw.efx_state!=1 && dw.efx_why?dw.efx_why:"NO DESIGN OF THIS KIND IN id1/world/efx.dat"));
        Draw_String(4,vid.height-34,"<- -> EFFECT  UP/DOWN DISTANCE  ESC OFF");
        scr_copyeverything=1;
        return;
    }
    d=&dw.efx->design[design];
    emitters=dw_efx_emitters[kind-1];
    /* the row: side by side, the plumes centred on the view's level, the puffs and the bubbles rising through it */
    if(d->look==AW_EFX_PLUME){spacing=d->width*AW_EFX_LOCAL*0.6f;lift=0;}
    else if(d->look==AW_EFX_PUFFS){spacing=d->rise*AW_EFX_LOCAL*0.5f;lift=-d->rise*AW_EFX_LOCAL*0.4f;}
    else{spacing=16.0f;lift=-d->rise*AW_EFX_LOCAL*0.5f;}
    memset(&v,0,sizeof v);memset(&c,0,sizeof c);
    v.buffer=vid.buffer;v.rowbytes=(int)vid.rowbytes;v.zbuffer=NULL;
    v.left=0;v.top=0;v.right=(int)vid.width-1;v.bottom=(int)vid.height-1;
    v.forward[0]=1;v.right_axis[1]=-scale;v.up_axis[2]=scale;
    v.xcenter=(float)vid.width*0.5f;v.ycenter=(float)vid.height*0.5f;v.xscale=v.yscale=scale;
    t0=Sys_FloatTime();
    for(i=0;i<emitters && n<AW_EFX_SPRITES_MAX;i++){
        at[0]=dw_efx_dist[step];at[1]=((float)i-(float)(emitters-1)*0.5f)*spacing;at[2]=lift;
        n+=AW_EfxEmit(dw.efx,design,at,NULL,1.0f,now-dw.start,i*3+1,dw.efx_sprites+n,AW_EFX_SPRITES_MAX-n);
    }
    t1=Sys_FloatTime();
    /* the game's budget rule (aw_efx_world.c aw_efx_rule: 1 each kind its own budget, spread over its sprites; 0 the
     * frame's budget to the nearest first, as DemoWind's sessions s4 and s6 measured it) */
    if(AW_EfxWorldRule())AW_EfxDrawKinds(dw.efx,dw.efx_sprites,n,&v,NULL,AW_EfxWorldPixels(),&c);
    else AW_EfxDraw(dw.efx,dw.efx_sprites,n,&v,AW_EFX_PIXELS,&c);
    emit_ms=(t1-t0)*1000.0;draw_ms=(Sys_FloatTime()-t1)*1000.0;
    dw.step_sum+=emit_ms;dw.draw_sum+=draw_ms;dw.pixel_sum+=c.visited;dw.efx_written_sum+=c.pixels;
    dw.efx_thinned_sum+=c.thinned;dw.efx_over_sum+=c.over;dw.efx_sprite_sum+=(unsigned long)n;dw.efx_count=n;dw.frames++;
    if(dw.frames==DW_AVG){
        dw.efx_avg[kind-1][step]=(dw.step_sum+dw.draw_sum)/DW_AVG;dw.efx_visited[kind-1][step]=dw.pixel_sum/DW_AVG;
        dw.avg[dw.effect]=dw.efx_avg[kind-1][step];dw.avg_frames[dw.effect]=DW_AVG;
        if(!dw.logged[dw.effect][step]){
            dw.logged[dw.effect][step]=1;
            Con_Printf("DEMOWIND COST effect %d %s step %d (%d units): %.2f ms/frame (the emitters %.3f ms, the drawing "
                       "%.3f ms) over %d frames, %d emitters (%s), %lu sprites, %lu pixels visited and %lu written a frame "
                       "(budget %d), %.1f thinned and %.1f left out a frame, %lu bytes (the designs %lu, load %.2f ms), "
                       "%dx%d\n",
                       dw.effect+1,dw_names[dw.effect],step,(int)dw_efx_dist[step],dw.efx_avg[kind-1][step],
                       dw.step_sum/DW_AVG,dw.draw_sum/DW_AVG,DW_AVG,emitters,AW_EfxLookName(d->look),
                       dw.efx_sprite_sum/DW_AVG,dw.efx_visited[kind-1][step],dw.efx_written_sum/DW_AVG,AW_EFX_PIXELS,
                       (double)dw.efx_thinned_sum/DW_AVG,(double)dw.efx_over_sum/DW_AVG,dw_bytes(),dw_efx_bytes(),
                       dw.efx_load_ms,vid.width,vid.height);
        }
        dw.frames=0;dw.step_sum=dw.draw_sum=0;dw.pixel_sum=0;
        dw.efx_written_sum=dw.efx_thinned_sum=dw.efx_over_sum=dw.efx_sprite_sum=0;
    }
    sprintf(line,"DISTANCE %d/%d: %d UNITS  %d EMITTERS (%s)",step,DW_STEPS-1,(int)dw_efx_dist[step],emitters,
            AW_EfxLookName(d->look));
    Draw_String(4,y,line);y+=10;
    sprintf(line,"%.2f MS  %d SPRITES  %lu/%d PX",dw.avg_frames[dw.effect]?dw.efx_avg[kind-1][step]:emit_ms+draw_ms,
            dw.efx_count,dw.avg_frames[dw.effect]?dw.efx_visited[kind-1][step]:c.visited,AW_EFX_PIXELS);
    Draw_String(4,y,line);y+=10;
    sprintf(line,"THINNED %lu  LEFT OUT %lu  WRITTEN %lu PX",c.thinned,c.over,c.pixels);Draw_String(4,y,line);y+=10;
    /* every kind measured so far at this distance, milliseconds a frame */
    line[0]=0;
    for(k=0;k<DW_EFX_KINDS;k++)
        if(dw.efx_avg[k][step]>0)sprintf(line+strlen(line),"%s %.2f ",dw_efx_tags[k],dw.efx_avg[k][step]);
    if(line[0]){Draw_String(4,y,line);y+=10;}
    sprintf(line,"%lu BYTES  DESIGNS %lu  LOAD %.2f MS",dw_bytes(),dw_efx_bytes(),dw.efx_load_ms);Draw_String(4,y,line);
    Draw_String(4,vid.height-34,"<- -> EFFECT  UP/DOWN DISTANCE  ESC OFF");
    scr_copyeverything=1;
}

void AW_DemoWindDraw(void)
{
    char line[96];double t0,ms;int e,y=4;
    if(!dw.on || !vid.buffer)return;
    if(dw.baked_effect!=dw.effect || dw.baked_step!=dw.step)dw_bake();
    if(dw.effect>=DW_EFX){dw_efx_frame();return;}
    if(dw.effect>=DW_STORM){dw_storm_frame();return;}
    t0=Sys_FloatTime();
    if(dw.effect>=DW_CURTAIN_RIPPLE){
        if(!dw_curtain(t0-dw.start)){
            memset(vid.buffer,0,vid.rowbytes*vid.height);
            Draw_String(4,44,"NO id1/world/curtain.awc IN THIS IMAGE");
        }
    }else{
        dw_compose(t0-dw.start);
        dw_draw_sky(t0-dw.start);
    }
    ms=(Sys_FloatTime()-t0)*1000.0;
    dw.sum+=ms;dw.frames++;
    if(dw.frames==DW_AVG){
        e=dw.effect;dw.avg[e]=dw.sum/DW_AVG;dw.avg_frames[e]=DW_AVG;dw.frames=0;dw.sum=0;
        if(!dw.logged[e][dw.step]){
            dw.logged[e][dw.step]=1;
            Con_Printf("DEMOWIND COST effect %d %s step %d (%s): %.2f ms/frame over %d frames, %lu bytes, bake %.2f ms, %dx%d\n",
                       e+1,dw_names[e],dw.step,dw_places[dw.step],dw.avg[e],DW_AVG,dw_bytes(),dw.bake_ms,vid.width,vid.height);
        }
    }
    sprintf(line,"DEMOWIND %d/%d: %s",dw.effect+1,DW_EFFECTS,dw_names[dw.effect]);Draw_String(4,y,line);y+=10;
    if(dw.effect==1)sprintf(line,"DISTANCE %d/%d: %s",dw.step,DW_STEPS-1,dw_places[dw.step]);
    else strcpy(line,dw.effect>=DW_CURTAIN_RIPPLE?"DISTANCE: none (the curtain fills the screen)":"DISTANCE: none (the plain sky)");
    Draw_String(4,y,line);y+=10;
    sprintf(line,"%.2f MS/FRAME  CLOUD SPEED %.2f",dw.avg_frames[dw.effect]?dw.avg[dw.effect]:ms,dw.speed);Draw_String(4,y,line);y+=10;
    if(dw.avg_frames[0] && dw.avg_frames[1]){sprintf(line,"PLAIN %.2f MS  RED %.2f MS",dw.avg[0],dw.avg[1]);Draw_String(4,y,line);y+=10;}
    if(dw.avg_frames[2] && dw.avg_frames[3]){sprintf(line,"CURTAIN RIPPLE %.2f MS  LAYERS %.2f MS",dw.avg[2],dw.avg[3]);Draw_String(4,y,line);y+=10;}
    sprintf(line,"%lu BYTES  BAKE %.2f MS",dw_bytes(),dw.bake_ms);Draw_String(4,y,line);y+=10;
    Draw_String(4,vid.height-34,"<- -> EFFECT  UP/DOWN DISTANCE  ESC OFF");
    scr_copyeverything=1;
}

int AW_DemoWindKey(int key,int down)
{
    if(!dw.on || key_dest!=key_game)return 0;
    switch(key){
    case K_RIGHTARROW:case 'n':if(down)dw_select(dw.effect+1,dw.step);return 1;
    case K_LEFTARROW:case 'p':if(down)dw_select(dw.effect-1,dw.step);return 1;
    case K_UPARROW:if(down)dw_select(dw.effect,dw.step+1);return 1;
    case K_DOWNARROW:if(down)dw_select(dw.effect,dw.step-1);return 1;
    case K_ESCAPE:if(down){dw_free();Con_Printf("DemoWind off.\n");}return 1;
    default:return 0;
    }
}

static void dw_command(void)
{
    const char *a=Cmd_Argc()>1?Cmd_Argv(1):"on";
    if(!Q_strcasecmp((char *)a,"on") || !Q_strcasecmp((char *)a,"start")){if(dw_start())dw_select(dw.effect,dw.step);return;}
    if(!Q_strcasecmp((char *)a,"off") || !Q_strcasecmp((char *)a,"stop")){dw_free();Con_Printf("DemoWind off.\n");return;}
    if(!Q_strcasecmp((char *)a,"status")){
        int k;
        Con_Printf("DemoWind %s: effect %d (%s), distance step %d (%s); plain %.2f ms, red %.2f ms, curtain ripple %.2f ms, "
                   "curtain layers %.2f ms (averages of %d frames); %lu bytes; bake %.2f ms\n",
                   dw.on?"on":"off",dw.effect+1,dw_names[dw.effect],dw.step,
                   dw.effect>=DW_EFX?"the effect kinds' distance":dw.effect>=DW_STORM?AW_StormFxKindName(dw.step):
                   dw_places[dw.step],dw.avg[0],dw.avg[1],dw.avg[2],dw.avg[3],DW_AVG,dw_bytes(),dw.bake_ms);
        /* the storm sprites (effects 5 to 9): each look's milliseconds and pixels a frame in each storm measured */
        for(k=0;k<AW_STORMFX_KINDS;k++)
            Con_Printf("DemoWind storm sprites, %s: dots %.2f ms %lu px, streaks %.2f ms %lu px, trails %.2f ms %lu px, "
                       "flurry %.2f ms %lu px, sprites %.2f ms %lu px (0: not shown yet; count %d, 0 each look's own)\n",
                       AW_StormFxKindName(k),dw.storm_avg[0][k],dw.storm_pixels[0][k],dw.storm_avg[1][k],
                       dw.storm_pixels[1][k],dw.storm_avg[2][k],dw.storm_pixels[2][k],dw.storm_avg[3][k],
                       dw.storm_pixels[3][k],dw.storm_avg[4][k],dw.storm_pixels[4][k],AW_StormFxCountSetting());
        /* the effect kinds (effects 10 to 14): the table, then each kind's milliseconds and pixels visited a frame at
         * each distance measured */
        if(dw.efx_state==1)
            Con_Printf("DemoWind effect kinds: %d designs, %d frames, %lu bytes of %s and %s, %lu bytes as loaded, read "
                       "in %.2f ms\n",dw.efx->designs,dw.efx->frames,dw.efx_size,AW_EFX_PATH,AW_EFX_FRAMES_PATH,
                       dw_efx_bytes(),dw.efx_load_ms);
        else Con_Printf("DemoWind effect kinds: %s\n",dw.efx_why?dw.efx_why:"not loaded (dbg demowind on loads them)");
        for(k=0;k<DW_STEPS;k++)
            Con_Printf("DemoWind effect kinds at step %d (%d units): mist %.2f ms %lu px, water spray %.2f ms %lu px, "
                       "steam %.2f ms %lu px, smoke %.2f ms %lu px, bubbles %.2f ms %lu px (0: not shown yet; budget %d px)\n",
                       k,(int)dw_efx_dist[k],dw.efx_avg[0][k],dw.efx_visited[0][k],dw.efx_avg[1][k],dw.efx_visited[1][k],
                       dw.efx_avg[2][k],dw.efx_visited[2][k],dw.efx_avg[3][k],dw.efx_visited[3][k],dw.efx_avg[4][k],
                       dw.efx_visited[4][k],AW_EFX_PIXELS);
        return;
    }
    if(!dw.on && !dw_start())return;
    if(!Q_strcasecmp((char *)a,"next"))dw_select(dw.effect+1,dw.step);
    else if(!Q_strcasecmp((char *)a,"prev"))dw_select(dw.effect-1,dw.step);
    else if(!Q_strcasecmp((char *)a,"effect") && Cmd_Argc()==3)dw_select(atoi(Cmd_Argv(2))-1,dw.step);
    else if(!Q_strcasecmp((char *)a,"dist") && Cmd_Argc()==3)dw_select(dw.effect,atoi(Cmd_Argv(2)));
    /* dbg demowind storm [0-2]: the storm sprites (effect 5, or the look shown), in that storm (0 ash, 1 blight,
     * 2 blizzard) */
    else if(!Q_strcasecmp((char *)a,"storm") && Cmd_Argc()<=3)
        dw_select(dw.effect>=DW_STORM && dw.effect<DW_EFX?dw.effect:DW_STORM,Cmd_Argc()==3?atoi(Cmd_Argv(2)):dw.step);
    /* dbg demowind efx [1-5]: the effect kinds (effect 10, the kind shown, or the kind given: 1 the waterfall mist,
     * 2 the water spray, 3 steam, 4 smoke, 5 bubbles), at the distance step shown */
    else if(!Q_strcasecmp((char *)a,"efx") && Cmd_Argc()<=3){
        int kind=Cmd_Argc()==3?atoi(Cmd_Argv(2)):dw.effect>=DW_EFX?dw.effect-DW_EFX+1:1;
        if(kind<1)kind=1;
        if(kind>DW_EFX_KINDS)kind=DW_EFX_KINDS;
        dw_select(DW_EFX+kind-1,dw.step);
    }
    else Con_Printf("Usage: dbg demowind [on / off / next / prev / effect 1-%d / dist 0-%d / storm 0-2 / efx 1-%d / status]\n",
                    DW_EFFECTS,DW_STEPS-1,DW_EFX_KINDS);
}

void AW_DemoWindInit(void) {Cmd_AddCommand("aw_demowind",dw_command);}
