/* SPDX-License-Identifier: GPL-2.0-or-later
 * Falling weather, mesh smoke and the Ghostfence's glow, on the shared effect path (aw_magic.h AW_FxParticles /
 * AW_FxSprite: Quake's particle pool, r_part.c, and temporary sprite entities, cl_tent.c), exteriors only.
 *
 * WEATHER-RAIN (the maintainer, 27 October 2026: "we don't have i.e. rain, but we should have it ... maybe we can do it
 * with sprites"): rain, heavy rain, snow, blizzard and the ash of ash and blight storms fall in a small box around
 * the view while the region weather (aw_weather.c AW_WeatherFalling) has them, fading in and out with its
 * transitions. Sizes from Morrowind.ini as it ships ([Weather Rain] Rain Diameter 600, Rain Height Min 200 / Max
 * 700, [Weather] Precip Gravity 575, Snow Gravity Scale 0.1; original units, a quarter of them here); rules from
 * OpenMW file apps/openmw/mwrender/sky.cpp and mwworld/weather.cpp (read, not copied): the drops fall straight, the
 * ash blows outward from Red Mountain. AmiWind's own budget: at most AW_PRECIP_LIVE drops alive (the original's
 * Max Raindrops 450 / 650 are far past a 68040's particle budget), so the box is filled thinly.
 *
 * MESH-PARTICLE-EMITTERS (decided for the project: a plain, simple sprite is enough): every exterior smoke and
 * steam emitter of the placed meshes (world/smoke.aws, tools/particle_emitters.smoke_table: chimneys, campfires,
 * torches, braziers, steam vents) near the view puffs SMOKE_PUFFS sprites of the chimneys' own particle texture
 * (world/smoke.spr) that rise its emitter's rise in its particle lifetime, grow and thin out (the sprite's frames);
 * no particle simulation. At most SMOKE_DRAW emitters, the nearest in front, are drawn; since v0.0.72
 * (SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72) see-through in each emitter's own colour, below "mesh smoke".
 *
 * aw_atmos (saved, dbg atmos): bit 1 the falling weather, bit 2 the smoke; default 3 since v0.0.73 (WEATHER-RAIN-67,
 * RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73: both, once the falling weather was played on the Raspberry Pi 4B at an even frame
 * rate in rain; before, 2: the smoke alone, the falling weather off until its frame cost was known). A configuration
 * saved with the old default gets the falling weather's bit once (aw_fog.c horizon_migrate's defaults level 4,
 * atmos_migrate below); a 2 set after that stays.
 *
 * The storm sprites (v0.0.70, aw_stormfx.c: small sprites flying almost horizontally in ash storms, blight storms and
 * blizzards) are stepped here each frame outdoors, with their own switch (aw_stormfx, dbg stormsprites), and their two
 * lines close dbg atmos status.
 */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_tryalloc.h"
#include "aw_world.h"
#include "aw_sky.h"
#include "aw_weather.h"
#include "aw_magic.h"
#include "aw_curtain.h"
#include "aw_oil.h"
#include "aw_stormfx.h"
#include "aw_efx.h"

static cvar_t aw_atmos={"aw_atmos","3",true};
#define ATMOS_PRECIP 1
#define ATMOS_SMOKE 2

/* ---- falling weather ---- */
#define AW_PRECIP_LIVE 48            /* drops alive at full strength (heavy rain, blizzard: AW_PRECIP_LIVE_HEAVY) */
#define AW_PRECIP_LIVE_HEAVY 64
#define PRECIP_HALF_WIDTH 75.0f      /* Rain Diameter 600 / 2, a quarter */
#define PRECIP_LOW 50.0f             /* Rain Height Min 200 above the view, a quarter */
#define PRECIP_HIGH 175.0f           /* Rain Height Max 700 */
#define PRECIP_FALL 143.75f          /* Precip Gravity 575 a second, a quarter */
#define PRECIP_AHEAD 40.0f           /* the box's centre ahead of the view: most of it in sight */
/* v0.0.68 (SOL-WEATHER-SKY-SNOW-68): snow and blizzards fall in the Snow box ([Weather Snow] Snow Diameter 800, Snow
 * Height Min 400 / Max 700, a quarter of them here); before, rain's box. A blizzard's flakes blow along its wind
 * (aw_weather.h: north), at the drift speed they had (before: a fixed east-north-east drift). */
#define SNOW_HALF_WIDTH 100.0f
#define SNOW_LOW 100.0f
#define SNOW_HIGH 175.0f
#define BLIZZARD_WIND 20.0f
/* The ash of ash and blight storms as the blizzard's falling snow (v0.0.68, BLIGHT-WIND-SPRITES-68, the maintainer's
 * idea: the same effect in ashen grey and brown for the storms on Vvardenfell), a switch to compare, not saved, 0 by
 * default until he has looked: aw_ashfall (dbg ashfall) 0 the ash of before (a thin brown drift at eye height), 1 the
 * blizzard's form (the snow box, as many grains as a blizzard's flakes, falling at the snow's speed, blowing along the
 * storm's wind at the blizzard's drift) in grey for an ash storm and brown for a blight storm, 2 the same blown at the
 * old ash's speed (a harder wind). The colours are our own choice: ash grey, and the blight's red-brown dust. Since
 * v0.0.70, 3 the original's own specks (below, WEATHER-RAIN-67: fast, dark, as short streaks). */
static cvar_t aw_ashfall={"aw_ashfall","0"};
#define ASH_WIND 60.0f
static const int ash_grey[3]={140,132,122},blight_brown[3]={136,86,62};
static double precip_carry,precip_last=-1;

/* WEATHER-RAIN-67 (v0.0.70): the falling weather drawn against the original (its files read: meshes/raindrop.nif,
 * ashcloud.nif, blightcloud.nif, snow.nif, blizzard.nif and their textures).
 *   - Rain: the original's drops are streaks 32.4 units long and 1.6 wide (tx_raindrop_01: white, about a fifth opaque,
 *     unlit), falling at Precip Gravity 575; drawn here as a streak one pixel wide from each drop back along its fall
 *     (d_part.c D_DrawParticleStreak, the drop's own length), each pixel the colour behind it lightened toward white by
 *     RAIN_TINT/256 (a table of the 256 colours: translucent, at no cost beyond the drop's own pixels). aw_rain_look 0
 *     (dbg rainlook 0, not saved) draws the dots of before, to compare.
 *   - Snow matches: small white flakes falling at a tenth of the rain's speed (snow.nif: speed 60, Tx_BM_Snowflakes_01).
 *   - The ash storm's and the blight storm's own grit (ashcloud.nif, blightcloud.nif: Tx_Ash_Flake, small dark specks
 *     emitted downward at 900 units a second and pushed along the wind by a 168.75 pull, dark brown in the ash storm,
 *     darker red-brown in the blight storm, under large brown dust clouds) is a fourth form for the maintainer's choice,
 *     aw_ashfall 3: specks falling at 225 local units a second with a steady drift along the wind, drawn as short
 *     streaks darkened toward the flakes' own lit colour. The dust clouds are the weather's fog and sky colours here.
 *   - The blizzard (BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70): the original's flakes (Bloodmoon's blizzard.nif,
 *     Tx_BM_Snowflakes_01) leave their emitter downward at 210 units a second under a pull along (-0.342, 0, -0.94) of
 *     the mesh, which the game turns toward the storm (OpenMW sky.cpp setWeather: stormParticleRotation (-1, 0, 0) onto
 *     the storm's direction): a fall about 20 degrees off the vertical, along the wind. Here they fall so, at the
 *     emitter's 210 (52.5 local units a second: 49 down, 18 along the wind; the pull's growing speed is not kept, and
 *     the big Tx_BM_Blizzard_01 sheets of its second system are the weather's fog here). Before (aw_blizzard_look 0,
 *     dbg blizzardlook 0, not saved): the snow's fall, 14.4 down, with a drift of 20 along the wind.
 * The tables are built a sixteenth at a time, one part a frame (AW_UIColor searches the palette), the dots drawn until
 * they are ready. Resident: 3 x 256 bytes. */
static cvar_t aw_rain_look={"aw_rain_look","1"};
static cvar_t aw_blizzard_look={"aw_blizzard_look","1"};
#define BLIZZARD_FLAKE_SPEED 52.5f   /* blizzard.nif's emitter speed 210, a quarter */
#define BLIZZARD_FLAKE_ALONG 0.342f  /* its pull's slant: the share along the wind ... */
#define BLIZZARD_FLAKE_DOWN 0.9397f  /* ... and down (cos and sin of 70 degrees) */
#define RAIN_TINT 64                 /* the drop over each colour: 64/256 toward white (the original's about 45/255) */
#define ASH_SPECK_TINT 96            /* the ash speck: 96/256 toward the flake's lit colour */
#define ASH_SPECK_FALL 225.0f        /* 900 units a second, a quarter */
#define ASH_SPECK_DRIFT 40.0f        /* the 168.75 pull along the wind over the speck's life, local units a second */
#define STREAK_RAIN 0
#define STREAK_ASH 1
#define STREAK_BLIGHT 2
#define STREAK_TABLES 3              /* r_part.c AW_STREAK_TABLES */
static const int streak_target[STREAK_TABLES][4]={{255,255,255,RAIN_TINT},{62,38,14,ASH_SPECK_TINT},
                                                  {58,24,14,ASH_SPECK_TINT}};
static byte streak_table[STREAK_TABLES][256];
static const byte *streak_ready[STREAK_TABLES];
static int streak_built;             /* entries built of the three tables (0 .. 3 x 256) */
extern const byte *const *aw_streak_tables;                          /* r_part.c */
extern void (*aw_streak_draw)(particle_t *pparticle,const byte *table);
extern double (*aw_part_clock)(void);
extern double r_part_seconds;extern unsigned long r_part_frames,r_part_drawn;
void D_DrawParticleStreak(particle_t *pparticle,const byte *table);  /* d_part.c */
extern unsigned long d_part_streak_pixels;
static void streak_build_step(void)
{
    int end=streak_built+16,i,t,k,rgb[3];   /* 16 palette searches a frame: the 768 over 48 frames */
    if(!host_basepal)return;
    if(end>STREAK_TABLES*256)end=STREAK_TABLES*256;
    for(;streak_built<end;streak_built++){
        t=streak_built/256;i=streak_built%256;
        for(k=0;k<3;k++)rgb[k]=host_basepal[i*3+k]+(streak_target[t][k]-host_basepal[i*3+k])*streak_target[t][3]/256;
        streak_table[t][i]=(byte)AW_UIColor(rgb[0],rgb[1],rgb[2]);
        if(i==255)streak_ready[t]=streak_table[t];
    }
}
/* COUNT streak drops of table TABLE at AT within SPREAD, moving VEL (+- VEL_RAND), living LIFE (+- a quarter) */
static unsigned long streak_spawned,precip_spawned;
extern particle_t *active_particles,*free_particles;                 /* r_part.c */
/* -1 .. 1, from the drops' own stream: the game's rolls (AW_Roll, the C library's rand) never see the weather */
static unsigned int streak_seed=0x2545F491u;
static float streak_rand(void){
    streak_seed^=streak_seed<<13;streak_seed^=streak_seed>>17;streak_seed^=streak_seed<<5;
    return (float)(streak_seed>>16)/32767.5f-1;
}
static int streak_particles(const float at[3],int count,float spread,const float vel[3],float vel_rand,float life,int table)
{
    int i,k,started=0;
    for(i=0;i<count && free_particles;i++){
        particle_t *p=free_particles;free_particles=p->next;p->next=active_particles;active_particles=p;
        for(k=0;k<3;k++){p->org[k]=at[k]+streak_rand()*spread;p->vel[k]=vel[k]+streak_rand()*vel_rand;}
        p->die=cl.time+life*(1+streak_rand()*.25f);p->ramp=(float)table;p->color=255;p->type=pt_awstreak;
        started++;
    }
    streak_spawned+=(unsigned long)started;
    return started;
}

static void precip_update(void)
{
    int kind,strength,live,n,r,g,b,ashfall,streak=-1;float at[3],vel[3],rand_v,life,dir[2],height,low,high,half,wind;
    double now=realtime,dt;
    kind=AW_WeatherFalling(&strength);
    dt=precip_last<0?0:now-precip_last;precip_last=now;
    if(!kind || strength<=0 || dt<=0 || dt>0.5){precip_carry=0;return;}
    if(streak_built<STREAK_TABLES*256)streak_build_step();   /* a part a frame while it falls (WEATHER-RAIN-67) */
    ashfall=kind==AW_PRECIP_ASH && aw_ashfall.value>=1?(aw_ashfall.value>=3?3:aw_ashfall.value>=2?2:1):0;
    live=(kind==AW_PRECIP_HEAVY_RAIN || kind==AW_PRECIP_BLIZZARD || ashfall?AW_PRECIP_LIVE_HEAVY:AW_PRECIP_LIVE)*
         strength/AW_WEATHER_STEPS;
    low=PRECIP_LOW;high=PRECIP_HIGH;half=PRECIP_HALF_WIDTH;
    if(kind==AW_PRECIP_SNOW || kind==AW_PRECIP_BLIZZARD || (ashfall && ashfall<3)){
        low=SNOW_LOW;high=SNOW_HIGH;half=SNOW_HALF_WIDTH;
    }
    height=high-low;
    vel[0]=vel[1]=0;
    switch(kind){
    case AW_PRECIP_SNOW:case AW_PRECIP_BLIZZARD:
        vel[2]=-PRECIP_FALL*0.1f;rand_v=6;r=g=b=230;     /* Snow Gravity Scale 0.1 */
        if(kind==AW_PRECIP_BLIZZARD){
            if(!AW_WeatherStorm(dir)){dir[0]=0;dir[1]=1;}
            if(aw_blizzard_look.value>0){   /* BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70: the original's fall */
                vel[0]=dir[0]*BLIZZARD_FLAKE_SPEED*BLIZZARD_FLAKE_ALONG;vel[1]=dir[1]*BLIZZARD_FLAKE_SPEED*BLIZZARD_FLAKE_ALONG;
                vel[2]=-BLIZZARD_FLAKE_SPEED*BLIZZARD_FLAKE_DOWN;rand_v=10;
            }else{vel[0]=dir[0]*BLIZZARD_WIND;vel[1]=dir[1]*BLIZZARD_WIND;}
        }
        break;
    case AW_PRECIP_ASH:
        if(!AW_WeatherStorm(dir)){dir[0]=0;dir[1]=1;}
        if(ashfall==3){
            /* WEATHER-RAIN-67: the original's specks (ashcloud.nif, blightcloud.nif), in the rain's box: falling fast,
             * drifting along the wind, short dark streaks (dots, darkened, until the tables are ready) */
            vel[0]=dir[0]*ASH_SPECK_DRIFT;vel[1]=dir[1]*ASH_SPECK_DRIFT;vel[2]=-ASH_SPECK_FALL;rand_v=20;
            r=60;g=36;b=14;
            streak=AW_WeatherCurrent()==AW_WEATHER_BLIGHT?STREAK_BLIGHT:STREAK_ASH;
            break;
        }
        if(ashfall){
            const int *c=AW_WeatherCurrent()==AW_WEATHER_BLIGHT?blight_brown:ash_grey;
            wind=ashfall==2?ASH_WIND:BLIZZARD_WIND;
            vel[0]=dir[0]*wind;vel[1]=dir[1]*wind;vel[2]=-PRECIP_FALL*0.1f;rand_v=6;r=c[0];g=c[1];b=c[2];
            break;
        }
        vel[0]=dir[0]*60;vel[1]=dir[1]*60;vel[2]=-6;rand_v=10;r=120;g=92;b=74;
        break;
    default:
        vel[2]=-PRECIP_FALL;rand_v=8;r=150;g=160;b=176;
        if(aw_rain_look.value>0)streak=STREAK_RAIN;   /* WEATHER-RAIN-67: the original's streaks */
    }
    life=height/(vel[2]<-1?-vel[2]:20);
    if(life>4)life=4;
    precip_carry+=live*dt/life;      /* spawned a second = alive / lifetime */
    n=(int)precip_carry;
    if(n<=0)return;
    if(n>live)n=live;
    precip_carry-=n;
    at[0]=r_refdef.vieworg[0]+vpn[0]*PRECIP_AHEAD;
    at[1]=r_refdef.vieworg[1]+vpn[1]*PRECIP_AHEAD;
    at[2]=r_refdef.vieworg[2]+(low+high)*0.5f;
    if(kind==AW_PRECIP_ASH && !ashfall)at[2]=r_refdef.vieworg[2]+16;   /* the ash drifts through the view */
    precip_spawned+=(unsigned long)n;
    if(streak>=0 && streak_ready[streak])streak_particles(at,n,half,vel,rand_v,life,streak);
    else AW_FxParticles(at,n,half,vel,rand_v,life,r,g,b,0);
}
/* dbg atmos status (WEATHER-RAIN-67): what falls, how much, and its cost since the last status (or the start): the
 * update's time a frame, the particles' drawing time a frame (r_part.c: every particle, the smoke's and the magic's
 * too), the drops drawn and the streak pixels written a frame. For the frame cost A/B: dbg atmos 3 against dbg atmos 2
 * at one pose, 20 s each, a status before and after each. */
static double precip_seconds;static unsigned long precip_frames,status_part_frames,status_streak_pixels,status_drawn;
static double status_part_seconds;static unsigned long status_spawned,status_streaks,status_precip_frames;
static void smoke_status(void);   /* the smoke's two lines (below) */
static void atmos_status(void)
{
    int strength,kind=AW_WeatherFalling(&strength);
    unsigned long frames=r_part_frames-status_part_frames,uframes=precip_frames-status_precip_frames;
    static const char *const names[]={"nothing","rain","heavy rain","storm ash","snow","blizzard"};
    Con_Printf("Falling weather %s (aw_atmos %d): %s at %d/%d; rain drawn as %s; blizzard falling %s; ash form %d "
               "(aw_ashfall); streak tables %d/%d entries\n",((int)aw_atmos.value&ATMOS_PRECIP)?"on":"off",
               (int)aw_atmos.value,kind>=0 && kind<=5?names[kind]:"?",strength,AW_WEATHER_STEPS,
               aw_rain_look.value>0?"streaks":"dots",aw_blizzard_look.value>0?"as the original's":"as before v0.0.70",
               (int)aw_ashfall.value,streak_built,STREAK_TABLES*256);
    /* BLIGHT-WIND-SPRITES-68: printed every time, 0 frames too (before, nothing when no frame had been drawn since) */
    Con_Printf("Since the last status: %lu frames; the update %ld us a frame; particles drawn %lu a frame in %ld us a "
               "frame (all of them); %lu drops started (%lu as streaks), %lu streak pixels a frame\n",frames,
               uframes?(long)(precip_seconds*1e6/uframes):0L,frames?(r_part_drawn-status_drawn)/frames:0UL,
               frames?(long)((r_part_seconds-status_part_seconds)*1e6/frames):0L,precip_spawned-status_spawned,
               streak_spawned-status_streaks,frames?(d_part_streak_pixels-status_streak_pixels)/frames:0UL);
    AW_StormFxStatus();    /* the storm sprites' two lines (aw_stormfx.c) */
    AW_EfxWorldStatus();   /* the placed effect kinds' lines (aw_efx_world.c, EFFECT-ACTIVATORS-DRAWN-72) */
    smoke_status();        /* the smoke's puffs: their cost (SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72) */
    status_part_frames=r_part_frames;status_part_seconds=r_part_seconds;status_streak_pixels=d_part_streak_pixels;
    status_drawn=r_part_drawn;status_spawned=precip_spawned;status_streaks=streak_spawned;
    status_precip_frames=precip_frames;precip_seconds=0;
}

/* ---- mesh smoke ----
 * SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 (v0.0.72): the puffs are drawn see-through in their emitter's own colour, as the
 * effect kinds' sprites are drawn (aw_efx_draw.c AW_EfxDraw: projected as a particle, hidden pixel by pixel behind the
 * nearer surfaces, the frame's budget of pixels, aw_efx_pixels, to the nearest first). Each texel of a puff's frame
 * tints the colour behind it toward the row's colour (tools/particle_emitters.py smoke_table: the emitter's particle
 * texture's colour through its colour keys, weighted by their alpha over the life): two thirds in the first half of
 * the puff's life, a third in the second, a steam row a third all its life (aw_efx.h AW_EfxPuffLevel), with the effect
 * kinds' see-through tables (aw_efx_world.c AW_EfxSeeThrough); a puff whose colour is still being built is left out
 * (counted). Before, each puff was a temporary sprite entity drawn opaque in the sprite's own grey-blue texels, every
 * row alike. The puffs are placed as before (AW_EfxPuffAge, AW_EfxPuffFrame, the growth and the rise), now while the
 * particles are drawn (r_part.c R_DrawParticles, the hook aw_smoke_draw) instead of in the client frame. Resident:
 * SMOKE_CACHE rows of 32 bytes, the sprite (world/smoke.spr, about 4 KB) and its frames' table, read once.
 * v0.0.76: the puffs' width is the saved setting aw_puff_width (aw_efx.h AW_EfxPuffWidthSet): 1, the default, the row's
 * particle size across as before; 2 twice it, as the original's particle square, and a steam row 112 of 256 in the
 * first half of its life (AW_EfxPuffLevel), for the side-by-side measure of the two on one image. */
static cvar_t aw_puff_width={"aw_puff_width","1",true};
#define SMOKE_ROW 26                 /* tools/particle_emitters.py SMOKE_ROW */
#define SMOKE_CACHE 96               /* the 3 x 3 cells around the view; more are dropped (counted) */
#define SMOKE_DRAW 4
#define SMOKE_PUFFS 3
#define SMOKE_RANGE 640.0f           /* local units */
#define SMOKE_PATH "world/smoke.aws"
#define SMOKE_SPRITE "world/smoke.spr"
#define SMOKE_FRAMES 4               /* tools/particle_emitters.py SMOKE_SPRITE_FRAMES */
#define SMOKE_STEAM 2                /* tools/particle_emitters.py SMOKE_KINDS: 1 smoke, 2 steam */
typedef struct {float origin[3],size,rise,life;unsigned char rgb[3],faint;} smoke_t;
static smoke_t smokes[SMOKE_CACHE];
static int smoke_count,smoke_dropped,smoke_cell_valid,smoke_cell[2];
static model_t *smoke_world;
/* the puff sprite's frames, read once a session (smoke_state 1; -1 none: no puff without the user's particle texture) */
static unsigned char *smoke_spr;static aw_efx_table_t *smoke_table;static int smoke_state;
static aw_efx_sprite_t smoke_sprites[SMOKE_DRAW*SMOKE_PUFFS];
/* dbg atmos status: since the last status */
static aw_efx_count_t smoke_counts;static unsigned long smoke_frames,smoke_waits;static double smoke_seconds;
extern void (*aw_smoke_draw)(void);  /* r_part.c: NULL, none */
static unsigned le32(const byte *p){return (unsigned)p[0]|((unsigned)p[1]<<8)|((unsigned)p[2]<<16)|((unsigned)p[3]<<24);}
static int le16s(const byte *p){return (int)(short)(unsigned short)(p[0]|(p[1]<<8));}
static float lef(const byte *p){unsigned n=le32(p);float f;memcpy(&f,&n,4);return f;}
static void smoke_read_cell(FILE *f,long base,unsigned count,int cx,int cy)
{
    byte row[SMOKE_ROW];int lo=0,hi=(int)count,mid,rx,ry;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+8+(long)mid*SMOKE_ROW,SEEK_SET) || fread(row,1,SMOKE_ROW,f)!=SMOKE_ROW)return;
        rx=le16s(row);ry=le16s(row+2);
        if(rx<cx || (rx==cx && ry<cy))lo=mid+1;else hi=mid;
    }
    if(fseek(f,base+8+(long)lo*SMOKE_ROW,SEEK_SET))return;
    for(;lo<(int)count;lo++){
        smoke_t *s;int k;
        if(fread(row,1,SMOKE_ROW,f)!=SMOKE_ROW || le16s(row)!=cx || le16s(row+2)!=cy)return;
        if(smoke_count>=SMOKE_CACHE){smoke_dropped++;continue;}
        s=&smokes[smoke_count];
        for(k=0;k<3;k++)s->origin[k]=lef(row+4+4*k);
        s->size=(float)(row[16]|(row[17]<<8));s->rise=(float)(row[18]|(row[19]<<8));s->life=row[21]/20.0f;
        if(s->life<0.25f)s->life=0.25f;
        s->rgb[0]=row[22];s->rgb[1]=row[23];s->rgb[2]=row[24];s->faint=row[25]==SMOKE_STEAM;   /* its colour, its kind */
        if(isfinite(s->origin[0]) && isfinite(s->origin[1]) && isfinite(s->origin[2]))smoke_count++;
    }
}
static void smoke_load(int cx,int cy)
{
    FILE *f=NULL;byte head[8];long base;int size,dx,dy;unsigned count;
    smoke_count=smoke_dropped=0;smoke_cell_valid=1;smoke_cell[0]=cx;smoke_cell[1]=cy;
    size=COM_FOpenFile(SMOKE_PATH,&f);
    if(!f)return;
    base=ftell(f);
    if(base>=0 && size>=8 && fread(head,1,8,f)==8 && !memcmp(head,"AWS1",4)){
        count=le32(head+4);
        if(count<=16384 && (long)size==8+(long)count*SMOKE_ROW)
            for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)smoke_read_cell(f,base,count,cx+dx,cy+dy);
    }
    fclose(f);
}
/* the puff sprite's frames (AW_EfxFrames), once a session; 0 without them (no puff is drawn) */
static int smoke_frames_load(void)
{
    FILE *f=NULL;int size;
    if(smoke_state)return smoke_state>0;
    smoke_state=-1;
    size=COM_FOpenFile(SMOKE_SPRITE,&f);     /* no puff without the user's particle texture */
    if(!f)return 0;
    if(size>=AW_EFX_IDSP_HEAD && size<=AW_EFX_BYTES_MAX){
        smoke_spr=AW_TryMalloc((unsigned long)size);smoke_table=AW_TryMalloc(sizeof(aw_efx_table_t));
        if(smoke_spr && smoke_table && fread(smoke_spr,1,(size_t)size,f)==(size_t)size){
            memset(smoke_table,0,sizeof *smoke_table);
            if(AW_EfxFrames(smoke_spr,(unsigned long)size,smoke_table,NULL) && smoke_table->frames>=SMOKE_FRAMES)
                smoke_state=1;
        }
    }
    fclose(f);
    if(smoke_state<0){free(smoke_spr);free(smoke_table);smoke_spr=NULL;smoke_table=NULL;}
    return smoke_state>0;
}
/* r_part.c R_DrawParticles, after the particles: the nearest SMOKE_DRAW emitters in front puff, drawn see-through */
static void smoke_draw(void)
{
    float view[3],global[3],local[3],d,best_d[SMOKE_DRAW],dx,dy,dz,t,scale;
    int best[SMOKE_DRAW],found=0,i,j,p,cx,cy,frame,n=0;double t0;aw_efx_view_t v;
    if(!((int)aw_atmos.value&ATMOS_SMOKE) || cls.state!=ca_connected || !sv.active || !cl.worldmodel || !d_viewbuffer ||
       !R_SkyExterior())return;
    t0=Sys_FloatTime();
    if(cl.worldmodel!=(model_t *)smoke_world){smoke_world=cl.worldmodel;smoke_cell_valid=0;}
    if(!smoke_frames_load())return;
    VectorCopy(r_origin,view);
    if(!AW_WorldToSource(sv.name,view,global))return;
    cx=(int)floor(global[0]/8192.0);cy=(int)floor(global[1]/8192.0);
    if(!smoke_cell_valid || cx!=smoke_cell[0] || cy!=smoke_cell[1])smoke_load(cx,cy);
    for(i=0;i<smoke_count;i++){
        dx=(smokes[i].origin[0]-global[0])*0.25f;dy=(smokes[i].origin[1]-global[1])*0.25f;dz=(smokes[i].origin[2]-global[2])*0.25f;
        if(dx*vpn[0]+dy*vpn[1]+dz*vpn[2]<0)continue;            /* behind the view */
        d=dx*dx+dy*dy+dz*dz;
        if(!(d<SMOKE_RANGE*SMOKE_RANGE))continue;
        for(j=found<SMOKE_DRAW?found++:SMOKE_DRAW;j>0 && best_d[j-1]>d;j--)
            if(j<SMOKE_DRAW){best_d[j]=best_d[j-1];best[j]=best[j-1];}
        if(j<SMOKE_DRAW){best_d[j]=d;best[j]=i;}
    }
    for(j=0;j<found;j++){
        smoke_t *s=&smokes[best[j]];
        if(!AW_SourceToWorld(sv.name,s->origin,local))continue;
        for(p=0;p<SMOKE_PUFFS;p++){
            aw_efx_sprite_t *e=&smoke_sprites[n];
            /* each puff rises the emitter's rise in its lifetime, a third of a life apart, seeded by its place: the
             * puffs' rule shared with the effect kinds (aw_efx_rules.c, v0.0.72; the same numbers as before, checked by
             * tests/aga_efx_test.c against the formula this loop had) */
            t=AW_EfxPuffAge(realtime,s->life,p,SMOKE_PUFFS,best[j]);
            frame=AW_EfxPuffFrame(t,SMOKE_FRAMES);
            scale=1.0f+t*AW_EFX_PUFF_GROW;
            e->blend=AW_EfxSeeThrough(s->rgb,AW_EfxPuffLevel(frame,SMOKE_FRAMES,s->faint));
            if(!e->blend){smoke_waits++;continue;}              /* its colour still being built: left out */
            e->org[0]=local[0];e->org[1]=local[1];e->org[2]=local[2]+t*s->rise*0.25f;
            e->width=s->size*0.25f*scale;e->frame=frame;e->kind=s->faint?AW_EFX_STEAM:AW_EFX_SMOKE;
            if(AW_EfxPuffWidth()==2)e->width*=2.0f;      /* aw_puff_width 2: the original's particle square */
            n++;
        }
    }
    if(n>0){
        memset(&v,0,sizeof v);
        v.buffer=(unsigned char *)d_viewbuffer;v.rowbytes=screenwidth;
        v.zbuffer=d_pzbuffer;v.zwidth=(int)d_zwidth;
        v.left=d_vrectx;v.top=d_vrecty;v.right=r_refdef.vrectright-1;v.bottom=r_refdef.vrectbottom-1;
        VectorCopy(r_origin,v.origin);VectorCopy(r_pright,v.right_axis);VectorCopy(r_pup,v.up_axis);
        VectorCopy(r_ppn,v.forward);
        v.xcenter=xcenter;v.ycenter=ycenter;v.xscale=xscaleshrink;v.yscale=yscaleshrink;v.night=d_nightshade;
        AW_EfxDraw(smoke_table,smoke_sprites,n,&v,AW_EfxWorldPixels(),&smoke_counts);
    }
    smoke_seconds+=Sys_FloatTime()-t0;smoke_frames++;
}
/* dbg atmos status: the smoke's rows here and its cost since the last status (the time a frame covers choosing the
 * emitters, placing the puffs and drawing them; a drawn puff's cost is that time over the puffs drawn a frame) */
static void smoke_status(void)
{
    unsigned long f=smoke_frames?smoke_frames:1;
    Con_Printf("Smoke puffs (aw_atmos bit 2 %s): %d rows here, %d past %d left out; the sprite %s; see-through, in each "
               "row's colour\n",((int)aw_atmos.value&ATMOS_SMOKE)?"on":"off",smoke_count,smoke_dropped,SMOKE_CACHE,
               smoke_state>0?"read":smoke_state<0?"missing or refused (no puff drawn)":"not needed yet");
    Con_Printf("Smoke puffs since the last status: %lu frames in %ld us a frame; %lu puffs, %lu drawn (%lu thinned), %lu "
               "left out and %lu hidden, %lu waiting for their colour; %lu pixels visited and %lu written a frame\n",
               smoke_frames,smoke_frames?(long)(smoke_seconds*1e6/smoke_frames):0L,smoke_counts.sprites/f,
               smoke_counts.drawn/f,smoke_counts.thinned/f,smoke_counts.over/f,smoke_counts.hidden/f,smoke_waits,
               smoke_counts.visited/f,smoke_counts.pixels/f);
    smoke_seconds=0;smoke_frames=smoke_waits=0;memset(&smoke_counts,0,sizeof smoke_counts);
}

/* ---- the glow (GHOSTFENCE-PARTICLES-NOT-DRAWN-68) ----
 * The Ghostfence pylons' plumes and the blight cloud's (tools/ghostfence_effects.py: world/glow.awg, GLOW_ROW rows by
 * cell, each emitter placement's plume centre and size in the original's units, its frames and its reference;
 * world/glow.spr, each plume baked from its emitter's own particle system). The rows of the 3 x 3 cells around the view
 * are read when the view enters a cell (as the smoke's); each frame the nearest aw_glow_draw in front within
 * aw_glow_range local units that no script disabled (AW_ObjectDisabled: the pylons' GhostfenceScript once the Heart is
 * destroyed, EndGame the blight cloud; the world change list keeps it over saves) are drawn, one sprite each cycling
 * its frames. Not saved: aw_glow (dbg glow on|off) 0 until its frame cost is measured on the 68040 and the Pi,
 * aw_glow_draw (dbg glow draw, 0..GLOW_DRAW_MAX, default 8), aw_glow_range (dbg glow range, 256..8192, default 2048);
 * the image's default-game.cfg states them. Resident: GLOW_CACHE rows of 28 bytes and the sprite. */
#define GLOW_ROW 28                  /* tools/ghostfence_effects.py GLOW_ROW */
#define GLOW_CACHE 64                /* the 3 x 3 cells around the view; more are dropped (counted) */
#define GLOW_DRAW_MAX 16
#define GLOW_FPS 5
#define GLOW_PATH "world/glow.awg"
#define GLOW_SPRITE "world/glow.spr"
static cvar_t aw_glow={"aw_glow","0"};
static cvar_t aw_glow_draw={"aw_glow_draw","8"};
static cvar_t aw_glow_range={"aw_glow_range","2048"};
typedef struct {float origin[3],width;unsigned reference;unsigned char frame0,frames,phase;} glow_t;
static glow_t glows[GLOW_CACHE];
static int glow_count,glow_dropped,glow_cell_valid,glow_cell[2],glow_sprite_tried;
static model_t *glow_model,*glow_world;
static void glow_read_cell(FILE *f,long base,unsigned count,int cx,int cy)
{
    byte row[GLOW_ROW];int lo=0,hi=(int)count,mid,rx,ry;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+8+(long)mid*GLOW_ROW,SEEK_SET) || fread(row,1,GLOW_ROW,f)!=GLOW_ROW)return;
        rx=le16s(row);ry=le16s(row+2);
        if(rx<cx || (rx==cx && ry<cy))lo=mid+1;else hi=mid;
    }
    if(fseek(f,base+8+(long)lo*GLOW_ROW,SEEK_SET))return;
    for(;lo<(int)count;lo++){
        glow_t *g;int k;
        if(fread(row,1,GLOW_ROW,f)!=GLOW_ROW || le16s(row)!=cx || le16s(row+2)!=cy)return;
        if(glow_count>=GLOW_CACHE){glow_dropped++;continue;}
        g=&glows[glow_count];
        for(k=0;k<3;k++)g->origin[k]=lef(row+4+4*k);
        g->width=(float)(row[16]|(row[17]<<8));
        g->frame0=row[21];g->frames=row[22];g->phase=row[23];g->reference=le32(row+24);
        if(isfinite(g->origin[0]) && isfinite(g->origin[1]) && isfinite(g->origin[2]) && g->width>0 && g->frames)glow_count++;
    }
}
static void glow_load(int cx,int cy)
{
    FILE *f=NULL;byte head[8];long base;int size,dx,dy;unsigned count;
    glow_count=glow_dropped=0;glow_cell_valid=1;glow_cell[0]=cx;glow_cell[1]=cy;
    size=COM_FOpenFile(GLOW_PATH,&f);
    if(!f)return;
    base=ftell(f);
    if(base>=0 && size>=8 && fread(head,1,8,f)==8 && !memcmp(head,"AWG1",4)){
        count=le32(head+4);
        if(count<=1024 && (long)size==8+(long)count*GLOW_ROW)
            for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)glow_read_cell(f,base,count,cx+dx,cy+dy);
    }
    fclose(f);
}
static void glow_update(void)
{
    float view[3],global[3],local[3],d,best_d[GLOW_DRAW_MAX],dx,dy,dz,range,half;
    int best[GLOW_DRAW_MAX],found=0,i,j,most,cx,cy,frame;
    if(cl.worldmodel!=(model_t *)glow_world){glow_world=cl.worldmodel;glow_model=NULL;glow_sprite_tried=0;glow_cell_valid=0;}
    if(!glow_sprite_tried){
        FILE *f=NULL;
        glow_sprite_tried=1;
        COM_FOpenFile(GLOW_SPRITE,&f);      /* no plume without the baked sprite */
        if(f){fclose(f);glow_model=Mod_ForName(GLOW_SPRITE,false);}
    }
    if(!glow_model)return;
    most=(int)aw_glow_draw.value;if(most>GLOW_DRAW_MAX)most=GLOW_DRAW_MAX;
    if(most<=0)return;
    range=aw_glow_range.value;if(!(range>=256))range=256;if(range>8192)range=8192;
    VectorCopy(r_refdef.vieworg,view);
    if(!AW_WorldToSource(sv.name,view,global))return;
    cx=(int)floor(global[0]/8192.0);cy=(int)floor(global[1]/8192.0);
    if(!glow_cell_valid || cx!=glow_cell[0] || cy!=glow_cell[1])glow_load(cx,cy);
    for(i=0;i<glow_count;i++){
        dx=(glows[i].origin[0]-global[0])*0.25f;dy=(glows[i].origin[1]-global[1])*0.25f;dz=(glows[i].origin[2]-global[2])*0.25f;
        half=glows[i].width*0.125f;                              /* half the plume's width, local units */
        if(dx*vpn[0]+dy*vpn[1]+dz*vpn[2]<-half)continue;          /* wholly behind the view */
        d=dx*dx+dy*dy+dz*dz;
        if(!(d<range*range))continue;
        if(AW_ObjectDisabled(glows[i].reference))continue;      /* its emitter was disabled (or never placed) */
        for(j=found<most?found++:most;j>0 && best_d[j-1]>d;j--)
            if(j<most){best_d[j]=best_d[j-1];best[j]=best[j-1];}
        if(j<most){best_d[j]=d;best[j]=i;}
    }
    for(j=0;j<found;j++){
        glow_t *g=&glows[best[j]];
        if(!AW_SourceToWorld(sv.name,g->origin,local))continue;
        {double u=realtime*GLOW_FPS;frame=g->frame0+(int)(((long)u+g->phase)%g->frames);}
        if(!AW_FxSprite(glow_model,local,g->width*0.25f,frame))return;   /* the frame's entities used up */
    }
}

void AW_AtmosUpdate(void)
{
    int bits=(int)aw_atmos.value;
    AW_EfxPuffWidthSet((int)aw_puff_width.value);   /* the puffs' width, indoors too (the rooms' effect rows) */
    if(cls.state!=ca_connected || !sv.active || !cl.worldmodel || !R_SkyExterior()){precip_last=-1;AW_StormFxIndoors();return;}
    AW_StormFxUpdate();    /* BLIGHT-WIND-SPRITES-68: the storm sprites, their own switch (aw_stormfx.c) */
    if(bits&ATMOS_PRECIP){
        double t0=Sys_FloatTime();
        precip_update();
        precip_seconds+=Sys_FloatTime()-t0;precip_frames++;   /* dbg atmos status (WEATHER-RAIN-67) */
    }else{
        /* RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73 (the maintainer: the way to turn the rain on is said when it rains): with the
         * falling weather switched off, the first rain of the session prints, once, how to turn its drops on */
        static int rain_hint_said;int s=0,k;
        precip_last=-1;
        if(!rain_hint_said){
            k=AW_WeatherFalling(&s);
            if((k==AW_PRECIP_RAIN || k==AW_PRECIP_HEAVY_RAIN) && s>0){
                rain_hint_said=1;
                Con_Printf("It is raining, and the falling rain is switched off: dbg atmos 3 turns it on (saved).\n");
            }
        }
    }
    /* the smoke (bit 2) is drawn while the particles are (smoke_draw, the hook aw_smoke_draw) */
    if(aw_glow.value)glow_update();
}
/* aw_fog.c horizon_migrate (WEATHER-RAIN-67): a configuration of defaults level LEVEL (below 4) saved while the falling
 * weather was off by default gets it on, once; the smoke's bit as it was */
extern void (*aw_atmos_migrate)(int level);
static void atmos_migrate(int level)
{
    if(level<4)Cvar_SetValue(aw_atmos.name,(float)((int)aw_atmos.value|ATMOS_PRECIP));
}
void AW_AtmosInit(void)
{
    Cvar_RegisterVariable(&aw_atmos);
    Cvar_RegisterVariable(&aw_ashfall);
    Cvar_RegisterVariable(&aw_rain_look);           /* WEATHER-RAIN-67: the rain's streaks, and their cost line */
    Cvar_RegisterVariable(&aw_blizzard_look);       /* BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70: the original's fall */
    Cmd_AddCommand("aw_atmos_status",atmos_status);
    aw_streak_tables=streak_ready;aw_streak_draw=D_DrawParticleStreak;aw_part_clock=Sys_FloatTime;
    aw_smoke_draw=smoke_draw;   /* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the smoke's puffs, drawn with the particles' view */
    Cvar_RegisterVariable(&aw_puff_width);          /* and their width (saved, default 1) */
    AW_StormFxInit();      /* BLIGHT-WIND-SPRITES-68: aw_stormfx, aw_stormfx_count and their hook in R_DrawParticles */
    aw_atmos_migrate=atmos_migrate;   /* the falling weather on for a configuration saved before (defaults level 4) */
    Cvar_RegisterVariable(&aw_glow);
    Cvar_RegisterVariable(&aw_glow_draw);
    Cvar_RegisterVariable(&aw_glow_range);
    AW_EfxWorldInit();     /* the placed effect kinds: their settings and their hook in R_DrawParticles (aw_efx_world.c) */
    AW_CurtainInit();      /* the Ghostfence curtain's own scroll (aw_curtain.c) */
    AW_OilInit();          /* Sotha Sil's hot oil pools' own drift (aw_oil.c) */
}
