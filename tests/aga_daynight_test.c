/* SPDX-License-Identifier: GPL-2.0-or-later
 * Synthetic palette/pixels exercise the real composer and viewport fog. */
#include "quakedef.h"
#include "aw_sky.h"
#include "aw_state.h"
#include "aw_clock.h"
#include <assert.h>
/* Light-space night symbols owned by r_light.c / d_sprite.c / d_surf.c. */
int r_daylight=256;unsigned char *r_warm_colormap;const unsigned char *d_nightshade;
unsigned char *r_tint_colormap[AW_TINTS];int r_tint_wanted;
void Cvar_Set(char *name,char *value){(void)name;(void)value;}static int flushes;void D_FlushCaches(void){flushes++;}
extern int r_backgroundsky;
extern float skytime;
void R_SetSkyFrame(void);
void R_GenSkyTile(void *);
void R_GenSkyTile16(void *);
double realtime;
static int gallery_ms=-1;
int AW_DayGalleryClock(int actual_ms){return gallery_ms<0?actual_ms:gallery_ms;}
byte *host_basepal;
unsigned short d_8to16table[256];
static byte palette[768],tile[128*128],night[128*128],baseline_fog[4096];
static unsigned short tile16[128*128];
static int opens,inside,cloud_fixture,particle_seen,night_fixture,night_coverage_fixture;
static cvar_t *night_light,*night_tint,*red_floor;
static cvar_t *land_fill,*enabled,*fog_enabled,*type,*sun_enabled,*clouds_enabled,*cloud_speed,*cloud_type,*night_clouds,*cloud_control,*day_clouds,*stars_enabled,*night_enabled,*night_mode,*star_twinkle;
static int nargs=1;static char *argument="";static void (*type_command)(void),(*speed_command)(void),(*cloud_type_command)(void),(*night_clouds_command)(void),(*cloud_control_command)(void),(*day_clouds_command)(void),(*night_mode_command)(void);
server_t sv;
client_state_t cl;
cvar_t sv_gravity={"sv_gravity","800",0,0,800};
float xscaleshrink=1,yscaleshrink=1;
float xcenter,ycenter,xscale,yscale;
extern particle_t *active_particles,*free_particles;
void R_DrawParticles(void);
void D_StartParticles(void){}void D_EndParticles(void){}
void D_DrawParticle(particle_t *p){particle_seen=(int)p->color;}
viddef_t vid;refdef_t r_refdef;short *d_pzbuffer;unsigned int d_zwidth;
vec3_t vpn={1,0,0},vright={0,-1,0},vup={0,0,1},r_origin;
cvar_t aw_drawdistance={"aw_drawdistance","540",0,0,540};
int AW_Interior(void){return inside;}
void Con_Printf(char *fmt,...){}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_red_tint_floor"))red_floor=c;if(!strcmp(c->name,"aw_land_fill"))land_fill=c;if(!strcmp(c->name,"aw_night_light"))night_light=c;if(!strcmp(c->name,"aw_night_tint"))night_tint=c;if(!strcmp(c->name,"aw_nightsky_mode"))night_mode=c;if(!strcmp(c->name,"aw_starsky"))stars_enabled=c;if(!strcmp(c->name,"aw_star_twinkle"))star_twinkle=c;if(!strcmp(c->name,"aw_nightsky"))night_enabled=c;if(!strcmp(c->name,"aw_daynight"))enabled=c;if(!strcmp(c->name,"aw_fog"))fog_enabled=c;if(!strcmp(c->name,"aw_sky_type"))type=c;if(!strcmp(c->name,"aw_sun"))sun_enabled=c;if(!strcmp(c->name,"aw_clouds"))clouds_enabled=c;if(!strcmp(c->name,"aw_skyspeed"))cloud_speed=c;if(!strcmp(c->name,"aw_cloud_type"))cloud_type=c;if(!strcmp(c->name,"aw_night_clouds"))night_clouds=c;if(!strcmp(c->name,"aw_cloud_control"))cloud_control=c;if(!strcmp(c->name,"aw_day_clouds"))day_clouds=c;if(!strcmp(c->name,"aw_drawdistance_auto"))c->value=0;}
void Cvar_SetValue(char *name,float value){if(!strcmp(name,"aw_nightsky_mode")){night_mode->value=value;return;}if(!strcmp(name,"aw_skyspeed")){cloud_speed->value=value;return;}if(!strcmp(name,"aw_sky_type")){type->value=value;return;}if(!strcmp(name,"aw_cloud_type")){cloud_type->value=value;return;}if(!strcmp(name,"aw_night_clouds")){night_clouds->value=value;return;}if(!strcmp(name,"aw_cloud_control")){cloud_control->value=value;return;}if(!strcmp(name,"aw_day_clouds")){day_clouds->value=value;return;}assert(!strcmp(name,"aw_drawdistance"));aw_drawdistance.value=value;}
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_nightsky_mode_set"))night_mode_command=fn;if(!strcmp(name,"aw_sky_type_set"))type_command=fn;if(!strcmp(name,"aw_skyspeed_set"))speed_command=fn;if(!strcmp(name,"aw_cloud_type_set"))cloud_type_command=fn;if(!strcmp(name,"aw_night_clouds_set"))night_clouds_command=fn;if(!strcmp(name,"aw_cloud_control_set"))cloud_control_command=fn;if(!strcmp(name,"aw_day_clouds_set"))day_clouds_command=fn;}
int Cmd_Argc(void){return nargs;}char *Cmd_Argv(int n){return n?argument:"aw_sky_type_set";}
byte *COM_LoadHunkFile(char *path){assert(!strcmp(path,"gfx/fog.lmp"));return baseline_fog;}
static unsigned int night_hash(const byte *p,int n){unsigned int h=2166136261U;int i;for(i=0;i<n;i++)h=(h^p[i])*16777619U;return h;}
static void night_word(byte *p,unsigned int n){int i;for(i=0;i<4;i++)p[i]=(byte)(n>>(8*i));}
static int night_file(FILE **file){
    byte raw[AW_NIGHT_SKY_BYTES];int i,payload=night_fixture==5?AW_NIGHT_SKY_PAYLOAD:AW_NIGHT_SKY_ART_BYTES;
    *file=NULL;if(!night_fixture)return -1;
    memcpy(raw,night_fixture==5?"AWN2\200\200\030\010":"AWN1\200\200\030\010",8);
    memset(raw+16,200,16384);memset(raw+16+16384,255,AW_NIGHT_SKY_ART_BYTES-16384);
    for(i=0;i<16;i++){raw[16+16384+i*576+12*24+5]=(byte)(i<8?90+i:180+i-8);raw[16+16384+i*576+11*24+5]=(byte)(i<8?90+i:180+i-8);}
    if(night_fixture>=5){
        /* One original-source star at zenith, otherwise black alpha. */
        memset(raw+16,255,16384);memset(raw+16+AW_NIGHT_SKY_ART_BYTES,0,AW_NIGHT_SKY_STAR_MASK_BYTES);
        i=63*128+63;raw[16+i]=200;raw[16+AW_NIGHT_SKY_ART_BYTES+i/8]|=1<<(i&7);
        i=79*128+88;raw[16+i]=200;raw[16+AW_NIGHT_SKY_ART_BYTES+i/8]|=1<<(i&7);
        /* Nonblack owned artwork is a full texel, not a pin-point. */
        raw[16+63*128+68]=64;
    }
    night_word(raw+8,night_hash(palette,768));night_word(raw+12,night_hash(raw+16,payload));
    if(night_fixture==2)raw[20]^=1;
    if(night_fixture==3)raw[8]^=1;
    *file=tmpfile();assert(*file);assert(fwrite(raw,1,16+payload-(night_fixture==4),*file)==16+payload-(night_fixture==4));
    rewind(*file);return 16+payload;
}
/* RED-TINT-FLOOR-ALL-ROOMS-72: world/interior-fog.awf as tools/prepare_world_ui.interior_fog writes it, sorted by map
 * name: AWF2 (24-byte rows: map name, fog RGB, density, flags, 3 reserved) or, for an older world, AWF1 (20-byte rows,
 * no flags; its writer left out the rooms at density 0). "redroom" is a listed room (flag 1) with Akulakhan's Chamber's
 * fog row, "redroomdry" a listed room without fog, "otherroom" a red-tinted room outside the list with the same fog,
 * "laterroom" the same fog with every reserved flag bit and byte set and flag bit 0 clear (a later per-room value, such
 * as a palette set's index: this format writes them 0, and the engine reads flag bit 0 alone).
 * FOG_TABLE_FORMAT 0: no table. */
static int fog_table_format,fog_table_opens;
static int fog_table(FILE **file){
    static const struct{const char *map;byte rgb[3],density,flags,spare;}rows[4]={
        {"laterroom",{47,1,2},255,0xFE,0xFF},
        {"otherroom",{47,1,2},255,0,0},{"redroom",{47,1,2},255,1,0},{"redroomdry",{0,0,0},0,1,0}};
    byte raw[8+4*24];int i,n=0,stride=fog_table_format==2?24:20,size;
    *file=NULL;if(!fog_table_format)return -1;
    fog_table_opens++;
    memset(raw,0,sizeof raw);memcpy(raw,fog_table_format==2?"AWF2":"AWF1",4);
    for(i=0;i<4;i++){
        byte *row;
        if(fog_table_format==1 && !rows[i].density)continue;
        row=raw+8+n*stride;n++;
        strcpy((char *)row,rows[i].map);memcpy(row+16,rows[i].rgb,3);row[19]=rows[i].density;
        if(stride==24){row[20]=rows[i].flags;memset(row+21,rows[i].spare,3);}
    }
    raw[4]=(byte)n;size=8+n*stride;
    *file=tmpfile();assert(*file);assert(fwrite(raw,1,size,*file)==(size_t)size);rewind(*file);return size;
}
int COM_FOpenFile(char *path,FILE **file){
    int i;if(!strcmp(path,AW_NIGHT_SKY_PATH))return night_file(file);
    if(!strcmp(path,"world/interior-fog.awf"))return fog_table(file);
    if(!strncmp(path,"world/",6)){*file=NULL;return -1;}                /* the other room tables: none here */
    assert(!strcmp(path,AW_SHARED_SKY_PATH));opens++;
    *file=tmpfile();assert(*file);
    for(i=0;i<AW_SHARED_SKY_BYTES;i++){
        int c=(i%256)<128?0:200;
        if(night_coverage_fixture){
            int x=i%256,y=i/256;
            if(x<128)c=((x+y)%5==0)?254:((x+y)%5==1)?64:0;
            else {int q=x-128;c=((q+y)%11==0)?2:((q+y)%11==1)?4:((q+y)%11==2)?5:224;}
        }else if(cloud_fixture)c=(i%256)>=128?224:(i%4)==0?0:(i%4)==1?64:200;
        if(cloud_fixture==3 && i==1)c=224;
        if(cloud_fixture==4 && i==1)c=95;
        if(cloud_fixture==5 && i%256>=128 && i%8==4)c=2;
        if(cloud_fixture==13 && i%256>=128 && i%8==4)c=2;
        fputc(c,*file);
    }
    rewind(*file);return AW_SHARED_SKY_BYTES;
}
static void capture(int hour,int minute){assert(AW_ClockSetTime(hour,minute));R_SetSkyFrame();R_GenSkyTile(tile);}
static void uniform(int index){int i;for(i=0;i<sizeof(tile);i++)assert(tile[i]==index);}
static void cloud_speed_control(void){
    static char *valid[]={"0","0.001","0.00333333333","0.01","0.0333333333","1","100"};
    static char *invalid[]={"-1","100.1","nan","NaN","inf","-inf","1oops","","1e309"};
    static float raw_invalid[]={-1,101,INFINITY,NAN};
    aw_state_t saved;float sun[3],value;double seconds;int i;
    assert(cloud_speed && cloud_speed->archive && fabs(cloud_speed->value-1.0f/300)<.00000001f && speed_command);
    capture(12,0);saved=aw_state;memcpy(sun,R_DayNightSunDirection(),sizeof sun);
    seconds=(double)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days")*86400+43200;
    nargs=2;
    for(i=0;i<7;i++){
        argument=valid[i];speed_command();value=atof(valid[i]);assert(cloud_speed->value==value);
        R_SetSkyFrame();assert(fabs(skytime-fmod(seconds*value,512))<.0001);
        assert(!memcmp(&saved,&aw_state,sizeof saved));
        assert(!memcmp(sun,R_DayNightSunDirection(),sizeof sun));
    }
    value=cloud_speed->value;
    for(i=0;i<9;i++){argument=invalid[i];speed_command();assert(cloud_speed->value==value);}
    nargs=3;argument="0";speed_command();assert(cloud_speed->value==value);
    nargs=1;speed_command();assert(cloud_speed->value==value);nargs=2;
    argument="0";speed_command();R_SetSkyFrame();assert(skytime==0);
    assert(AW_ClockAdvance(30000));R_SetSkyFrame();assert(skytime==0);
    assert(memcmp(sun,R_DayNightSunDirection(),sizeof sun)); /* only clouds freeze */
    aw_state=saved;
    for(i=0;i<4;i++){
        cloud_speed->value=raw_invalid[i];R_SetSkyFrame();
        assert(fabs(skytime-fmod(seconds/300.0,512))<.0001);
    }
    argument="0.00333333333";speed_command();nargs=1;R_SetSkyFrame();
}
static void cloud_scroll(void){
    model_t m;aw_state_t saved=aw_state;float start;double old_realtime=realtime;
    extern float skyspeed;
    /* Thirty game seconds represent one real second at the shipped scale.
     * This catches the prior 240-texel/sec travel without changing the clock. */
    assert(AW_ClockSetTime(12,0));R_SetSkyFrame();start=skytime;
    assert(AW_ClockAdvance(30000));R_SetSkyFrame();
    assert(fabs((skytime-start)*skyspeed-.8f)<.001f);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==43230000);
    start=skytime;realtime+=10000;cl.time=0;R_SetSkyFrame();
    assert(skytime==start); /* frozen clock ignores elapsed host/map time */
    gallery_ms=18*3600000;R_SetSkyFrame();assert(skytime==start);
    assert(R_DayNightSunDirection() && R_DayNightSunDirection()[0]<-.8f);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==43230000);
    gallery_ms=-1;R_SetSkyFrame();assert(skytime==start);
    assert(R_DayNightSunDirection() && R_DayNightSunDirection()[2]>.9f);
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(&m);R_SetSkyFrame();assert(skytime==start);
    m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";
    R_SetSkyBackground(&m);R_SetSkyFrame();assert(skytime==start);
    assert(AW_ClockSetTime(23,59));R_SetSkyFrame();start=skytime;
    assert(AW_ClockAdvance(60000));R_SetSkyFrame();
    assert(fabs(skytime-start-.2f)<.0001f); /* no midnight seam */
    cloud_speed->value=.001f;
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",5);
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",79999000);
    R_SetSkyFrame();assert(fabs(skytime-511.999f)<.0001f);
    assert(AW_ClockAdvance(2000));R_SetSkyFrame();assert(fabs(skytime-.001f)<.0001f);
    /* Restore the same saved globals rather than starting another timebase. */
    cloud_speed->value=.00333333333f;
    aw_state=saved;realtime=old_realtime;R_SetSkyFrame();
    start=skytime;assert(AW_ClockAdvance(3600000));R_SetSkyFrame();
    assert(fabs(fmod(skytime-start+512,512)-12)<.0002f);
    aw_state=saved;R_SetSkyFrame();assert(skytime==start);
}
static void fog_projection(void){
    byte storage[19],*pixels=storage+2;short depths[15];int i;byte sky,far;
    const byte *fog;
    vpn[0]=0;vpn[1]=1;vright[0]=-1;vright[1]=0;
    capture(6,0);sky=tile[0];fog=R_DayNightFogColours();assert(fog);far=fog[15*256];
    assert(palette[3*far]>palette[3*far+1]);
    for(i=0;i<256;i++){assert(fog[i]==i);assert(fog[15*256+i]==far);}
    memset(storage,77,sizeof storage);memset(pixels,sky,15);
    for(i=0;i<15;i++)depths[i]=AW_SKY_BACKGROUND_DEPTH;
    vid.buffer=pixels;vid.rowbytes=vid.width=5;vid.height=3;d_pzbuffer=depths;d_zwidth=5;
    r_refdef.vrect.width=5;r_refdef.vrect.height=3;
    pixels[5]=7;depths[5]=32767;pixels[6]=8;depths[6]=0;pixels[8]=9;depths[8]=-1;
    AW_FogDraw();
    assert(storage[0]==77 && storage[1]==77 && storage[17]==77 && storage[18]==77);
    assert(pixels[0]==sky && pixels[5]==7);
    assert(pixels[6]==far && pixels[7]==far && pixels[8]==far && pixels[12]==far);
    for(i=0;i<15;i++)depths[i]=AW_SKY_BACKGROUND_DEPTH;
    memset(pixels,sky,15);vpn[1]=.8660254f;vpn[2]=.5f;vup[1]=-.5f;vup[2]=.8660254f;
    AW_FogDraw();assert(pixels[7]==sky); /* pitch moves the horizon */
    vpn[1]=1;vpn[2]=0;vup[0]=-1;vup[1]=0;vup[2]=0;vright[0]=0;vright[2]=1;
    memset(pixels,sky,15);AW_FogDraw();assert(pixels[5]==far && pixels[9]==sky); /* roll */
    vup[0]=0;vup[2]=1;vright[0]=-1;vright[2]=0;
    memset(pixels,7,15);inside=1;AW_FogDraw();for(i=0;i<15;i++)assert(pixels[i]==7);inside=0;
    fog_enabled->value=0;AW_FogDraw();for(i=0;i<15;i++)assert(pixels[i]==7);fog_enabled->value=1;
    /* VIVEC-ARENA-WATER-FALL-32: with the day/night sky off (aw_daynight 0),
     * sky below the horizon takes the static fog's level 15, so the fogged sea
     * meets the horizon; the horizon row and the sky above stay raw;
     * aw_land_fill 0 keeps the previous picture. */
    {
        byte saved_row[256],before[15],mark=99;const byte *again;
        while(mark==far || mark==sky)mark++;
        memcpy(saved_row,baseline_fog+15*256,256);memset(baseline_fog+15*256,mark,256);
        assert(land_fill && land_fill->value==1);
        enabled->value=0;assert(!R_DayNightFogColours());
        for(i=0;i<15;i++)depths[i]=AW_SKY_BACKGROUND_DEPTH;
        memset(storage,77,sizeof storage);memset(pixels,sky,15);
        AW_FogDraw();
        assert(storage[0]==77 && storage[1]==77 && storage[17]==77 && storage[18]==77);
        for(i=0;i<10;i++)assert(pixels[i]==sky);         /* above and at the horizon: raw sky */
        for(i=10;i<15;i++)assert(pixels[i]==mark);         /* below: the static fog's level 15 */
        pixels[11]=5;depths[11]=32767;pixels[12]=sky;AW_FogDraw();
        assert(pixels[11]==baseline_fog[5]);              /* geometry: the fog table as before */
        land_fill->value=0;memset(pixels,sky,15);
        for(i=0;i<15;i++)depths[i]=AW_SKY_BACKGROUND_DEPTH;
        AW_FogDraw();for(i=0;i<15;i++)assert(pixels[i]==sky);land_fill->value=1;
        fog_enabled->value=0;AW_FogDraw();for(i=0;i<15;i++)assert(pixels[i]==sky);fog_enabled->value=1;
        /* Day/night on: the new branch is never reached; same pixels as the
         * day/night sky pass gives them. */
        enabled->value=1;capture(6,0);again=R_DayNightFogColours();assert(again);
        memset(pixels,sky,15);AW_FogDraw();memcpy(before,pixels,15);
        assert(before[0]==sky);for(i=10;i<15;i++)assert(before[i]==again[15*256] && before[i]!=mark);
        memcpy(baseline_fog+15*256,saved_row,256);
    }
    capture(0,0);fog=R_DayNightFogColours();assert(fog[15*256]!=far);
}
static byte sample(int index,float x,float y,float z){return R_DayNightSkyPixel(index,x,y,z,1);}
static int red(byte i){return palette[3*i];}
static int green(byte i){return palette[3*i+1];}
static int blue(byte i){return palette[3*i+2];}
static void type2_and_sun(void){
    const float *sun;float frozen[3],rise[3];byte upper,middle,horizon,cool,hot,gold,low_sun,old[16];
    byte pixels[3];short z[3];int i,band,minute,changed;aw_state_t saved;
    nargs=2;argument="2";type_command();assert(type->value==2);
    argument="V1";type_command();assert(type->value==1);argument="v2";type_command();assert(type->value==2);
    argument="V3";type_command();assert(type->value==3);argument="2";type_command();assert(type->value==2);
    for(i=0;i<4;i++){argument=i==0?"0":i==1?"4":i==2?"NaN":"1.5";type_command();assert(type->value==2);}
    nargs=3;argument="1";type_command();assert(type->value==2);nargs=1;type_command();nargs=1;
    /* No clock resets or new resources when switching palette profiles. */
    capture(18,0);saved=aw_state;uniform(200);
    type->value=1;R_SetSkyFrame();assert(!memcmp(&saved,&aw_state,sizeof saved));
    type->value=2;R_SetSkyFrame();assert(!memcmp(&saved,&aw_state,sizeof saved));
    upper=sample(0,0,1,1);middle=sample(255,0,1,.14f);horizon=sample(255,0,1,0);
    assert(blue(upper)>green(upper));assert(red(middle)>green(middle)+70 && red(middle)>blue(middle));
    assert(horizon==R_DayNightFogColours()[15*256]);
    assert(sample(0,0,1,.14f)!=middle); /* source cloud contrast retained */
    /* An already bright red cloud can quantize to the same entry. Across the
     * source ramp, the sun-facing sector must still be a distinct mapping. */
    changed=0;for(i=0;i<256;i++)if(sample(i,-1,0,.07f)!=sample(i,1,0,.07f))changed++;
    assert(changed>0); /* warm west-facing haze, not a global flat wash */
    hot=middle;capture(20,0);cool=sample(255,0,1,.14f);assert(blue(cool)>red(cool) && red(cool)<red(hot));
    capture(4,30);assert(sample(255,0,1,.14f)==cool);
    capture(6,0);assert(sample(255,0,1,.14f)==hot);assert(!R_DayNightSunDirection());
    capture(7,0);gold=sample(255,0,1,.14f);assert(green(gold)>green(hot));
    capture(17,0);assert(sample(255,0,1,.14f)==gold);
    capture(19,45);assert(sample(255,0,1,.14f)==cool);
    capture(20,30);assert(sample(255,0,1,.14f)==cool);
    cool=R_DayNightFogColours()[255];assert(blue(cool)>red(cool));
    capture(23,0);cool=R_DayNightFogColours()[255];assert(red(cool)<255 && green(cool)<255 && blue(cool)>red(cool));
    type->value=1;R_SetSkyFrame();assert(R_DayNightFogColours()[255]==255);
    type->value=2;capture(12,0);for(i=0;i<256;i++)assert(R_DayNightFogColours()[i]==i);
    assert(sample(200,0,1,-1000)==sample(200,0,1,-1));
    assert(sample(200,0,1,1000)==sample(200,0,1,1));
    assert(sample(200,0,1,NAN)==200);
    /* Stable noon/night RGB and Type1 fallback survive repeated switching. */
    for(i=0;i<2;i++){
        type->value=1;capture(i?23:12,0);
        for(band=0;band<16;band++)old[band]=sample(tile[0],0,1,band*.35f/15);
        type->value=2;R_SetSkyFrame();R_GenSkyTile(tile);uniform(200);
        for(band=0;band<16;band++)assert(sample(tile[0],0,1,band*.35f/15)==old[band]);
    }
    type->value=2;
    /* Exact key points and intervening samples are bounded, not a hue toggle. */
    for(minute=0;minute<1440;minute+=15){
        capture(minute/60,minute%60);
        for(band=0;band<16;band++)(void)sample(band*17,0,1,band*.35f/15);
    }
    capture(6,30);sun=R_DayNightSunDirection();assert(sun && sun[0]>.9f && sun[1]<0 && sun[2]>0);memcpy(rise,sun,sizeof rise);
    low_sun=sample(0,sun[0],sun[1],sun[2]);assert(red(low_sun)>green(low_sun)+50);
    capture(13,0);sun=R_DayNightSunDirection();assert(sun && fabs(sun[0])<.0001f && sun[1]<0 && sun[2]>.98f);
    assert(green(sample(0,sun[0],sun[1],sun[2]))>green(low_sun));
    memcpy(frozen,sun,sizeof frozen);saved=aw_state;R_SetSkyFrame();assert(!memcmp(frozen,R_DayNightSunDirection(),sizeof frozen));assert(!memcmp(&saved,&aw_state,sizeof saved));
    assert(AW_ClockAdvance(3600000));R_SetSkyFrame();sun=R_DayNightSunDirection();assert(sun && sun[0]<0 && sun[2]<frozen[2]);
    capture(19,30);sun=R_DayNightSunDirection();assert(sun && sun[0]<-.9f && fabs(sun[2]-rise[2])<.0001f);
    capture(20,0);assert(!R_DayNightSunDirection());capture(5,59);assert(!R_DayNightSunDirection());
    /* The actual fog pass accepts only the semantic sky depth. Geometry at the
     * same screen point is untouched near the camera, including sprite writes. */
    capture(13,0);sun=R_DayNightSunDirection();for(i=0;i<3;i++)vpn[i]=sun[i];
    vright[0]=1;vright[1]=vright[2]=0;vup[0]=0;vup[1]=1;vup[2]=0;
    vid.buffer=pixels;vid.rowbytes=vid.width=3;vid.height=1;d_pzbuffer=z;d_zwidth=3;
    r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=3;r_refdef.vrect.height=1;
    for(i=0;i<3;i++){pixels[i]=200;z[i]=AW_SKY_BACKGROUND_DEPTH;}
    z[0]=32767;AW_FogDraw();assert(pixels[0]==200);assert(pixels[1]==sample(200,sun[0],sun[1],sun[2]));
    assert(pixels[1]!=sample(200,-sun[0],-sun[1],-sun[2]));
    z[1]=32767;pixels[1]=77;AW_FogDraw();assert(pixels[1]==77);
    fog_enabled->value=0;z[1]=AW_SKY_BACKGROUND_DEPTH;pixels[1]=200;AW_FogDraw();assert(pixels[1]==sample(200,sun[0],sun[1],sun[2]));fog_enabled->value=1;
    enabled->value=0;R_SetSkyFrame();assert(!R_DayNightSunDirection());assert(sample(200,1,0,0)==200);enabled->value=1;
    type->value=1;capture(18,0);
}

static void cloud_roles(void){
    static const byte indices[7]={222,133,95,156,140,83,221};
    static const byte safe[7]={223,113,94,158,138,82,223};
    byte clear,dark,bright;int i,nclear=0,ndark=0,nbright=0,ms;particle_t p,before;
    const float *sun;fixed16_t s,t;float initial_sun[3];
    extern float skyspeed;
    void D_Sky_uv_To_st(int,int,fixed16_t *,fixed16_t *);
    type->value=2;capture(18,0);
    for(i=0;i<sizeof tile;i++){
        nclear+=tile[i]==224;ndark+=tile[i]==64;nbright+=tile[i]==200;
    }
    assert(nclear && ndark && nbright); /* masked holes retain the opaque base */
    clear=sample(224,0,1,.14f);dark=sample(64,0,1,.14f);bright=sample(200,0,1,.14f);
    if(cloud_fixture==1 || cloud_fixture==5){
        assert(blue(clear)>red(clear) && blue(clear)>green(clear));
        assert(red(dark)>green(dark)+50 && red(dark)>blue(dark));
        assert(red(bright)>red(dark) && green(bright)>green(dark));
        assert(sample(64,0,1,0)==sample(224,0,1,0)); /* same fog horizon */
        type->value=1;capture(12,0);assert(tile[0]!=224);
    }else{
        /* Missing marker preserves V1; overlapping/output indices reject role decoding. */
        type->value=1;capture(12,0);
        for(i=0;i<sizeof tile;i++)assert(tile[i]==224 || tile[i]==64 || tile[i]==200 || tile[i]==95);
    }
    /* The real sampler changes scale only with validated source roles. */
    vid.width=r_refdef.vrect.width=320;vid.height=r_refdef.vrect.height=200;
    vpn[0]=1;vpn[1]=vpn[2]=0;vright[0]=vright[2]=0;vright[1]=1;
    vup[0]=vup[1]=0;vup[2]=1;
    D_Sky_uv_To_st(160,100,&s,&t);
    assert(r_sky_texture_scale==((cloud_fixture==3 || cloud_fixture==4 || night_coverage_fixture)?378:128));
    /* Engine normalisation intentionally uses approximate inverse sqrt. */
    assert(fabs(s/65536.0-skytime*skyspeed-r_sky_texture_scale)<1);
    /* Cloud removal retains atmosphere and sun, then restores both source
     * layers without requiring time or scroll to change. V1 also invalidates. */
    for(i=1;i<=3;i++){
        type->value=i;capture(18,0);memcpy(night,tile,sizeof tile);
        clouds_enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);uniform(tile[0]);
        if(i>=2)uniform(224);
        assert(R_DayNightSunDirection());
        clouds_enabled->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(night,tile,sizeof tile));
    }
    if(cloud_fixture==5){
        type->value=2;capture(18,0);bright=sample(2,0,1,.07f);
        type->value=3;R_SetSkyFrame();dark=sample(2,0,1,.07f);
        assert(red(dark)+green(dark)+blue(dark)<(red(bright)+green(bright)+blue(bright))/2);
        assert(red(sample(200,0,1,.14f))>green(sample(200,0,1,.14f)));
    }
    type->value=2;capture(20,0);
    if(cloud_fixture==1 || cloud_fixture==5){
        assert(sample(224,0,1,.14f)==133);
        assert(R_DayNightFogColours()[15*256]==133);
    }
    capture(18,0);sun=R_DayNightSunDirection();assert(sun);memcpy(initial_sun,sun,sizeof initial_sun);
    if(cloud_fixture==1 || cloud_fixture==5){
        bright=sample(224,sun[0],sun[1],sun[2]);assert(green(bright)>=200);
    }
    ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");sun_enabled->value=0;
    assert(AW_ClockAdvance(3600000));R_SetSkyFrame();assert(!R_DayNightSunDirection());
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")==ms+3600000);
    sun_enabled->value=1;R_SetSkyFrame();sun=R_DayNightSunDirection();assert(sun && memcmp(initial_sun,sun,sizeof initial_sun));
    for(i=0;i<7;i++){
        assert(R_SkyLegacyColour(indices[i])==(cloud_fixture==2?indices[i]:safe[i]));
        memset(&p,0,sizeof p);p.color=indices[i];p.die=1;p.type=pt_static;before=p;
        active_particles=&p;free_particles=NULL;particle_seen=-1;R_DrawParticles();
        assert(particle_seen==(cloud_fixture==2?indices[i]:safe[i]));
        assert(!memcmp(&p,&before,sizeof p)); /* draw does not poison later ramp updates */
    }
    assert(R_SkyLegacyColour(254)==254 && R_SkyLegacyColour(224)==224);
}

static void cloud_veil(void){
    byte classic[128*128],clear;int i,classic_clear=0,veil_clear=0;float saved_type;aw_state_t saved;
    assert(cloud_type && cloud_type->archive && cloud_type->value==1 && cloud_type_command);
    type->value=1;cloud_type->value=2;clouds_enabled->value=0;capture(12,0);
    for(i=1;i<sizeof tile;i++)assert(tile[i]==tile[0]);
    clouds_enabled->value=1;cloud_type->value=1;capture(12,0);memcpy(classic,tile,sizeof classic);
    clear=classic[0];for(i=0;i<sizeof classic;i++)classic_clear+=classic[i]==clear;
    nargs=2;argument="veil";cloud_type_command();assert(cloud_type->value==2);
    R_SetSkyFrame();R_GenSkyTile(tile);
    for(i=0;i<sizeof tile;i++)veil_clear+=tile[i]==clear;
    assert(veil_clear>classic_clear);
    /* Cvar changes invalidate the tile cache in both directions. */
    argument="classic";cloud_type_command();assert(cloud_type->value==1);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(classic,tile,sizeof classic));
    saved_type=type->value;saved=aw_state;
    for(i=1;i<=3;i++){
        type->value=(float)i;cloud_type->value=2;R_SetSkyFrame();R_GenSkyTile(tile);
        assert(!memcmp(&aw_state,&saved,sizeof saved));
        cloud_type->value=1;R_SetSkyFrame();R_GenSkyTile(tile);type->value=saved_type;
    }
    aw_state=saved;R_SetSkyFrame();
    argument="bad";cloud_type_command();assert(cloud_type->value==1);
    nargs=1;cloud_type_command();nargs=1;
}
static int composed_cloud_pixels(void){
    int i,n=0;byte clear;clouds_enabled->value=0;R_GenSkyTile(tile);clear=tile[0];
    clouds_enabled->value=1;R_GenSkyTile(tile);
    for(i=0;i<sizeof tile;i++)if(tile[i]!=clear)n++;return n;
}
static void night_mode_checks(model_t *model){
    static byte baseline[128*128];
    static const int checks[]={0,1,59,60,119,120,179,180};
    static const float invalid[]={-1,2,INFINITY,NAN};
    byte pixels[6],star,base;float saved_speed=cloud_speed->value,moon[3];
    aw_state_t saved=aw_state;int profile,control,kind,minute,i,j,prior,count;
    assert(night_mode->value==1); /* This path exercises the actual registered default. */
    cloud_speed->value=0;clouds_enabled->value=1;day_clouds->value=100;
    night_clouds->value=3;cloud_control->value=1;fog_enabled->value=0;
    for(control=1;control<=2;control++)for(profile=1;profile<=3;profile++)for(kind=1;kind<=2;kind++){
        cloud_control->value=(float)control;type->value=(float)profile;cloud_type->value=(float)kind;
        /* Every day is clear, even the old automatic overcast day. */
        for(i=0;i<8;i++){
            AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",i);
            for(j=0;j<(int)(sizeof checks/sizeof checks[0]);j++){
                minute=checks[j];capture(minute/60,minute%60);
                assert(composed_cloud_pixels()==0);
                R_GenSkyTile(tile);for(count=0;count<sizeof tile;count++)assert(tile[count]==224);
            }
        }
    }
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);
    cloud_control->value=1;type->value=3;cloud_type->value=1;capture(0,0);
    assert(R_DayNightMoonDirection(0));memcpy(moon,R_DayNightMoonDirection(0),sizeof moon);
    star=sample(224,0,0,1);stars_enabled->value=0;base=sample(224,0,0,1);
    assert(star!=base);stars_enabled->value=1;
    base=sample(254,0,0,1);stars_enabled->value=0;assert(sample(254,0,0,1)==base);stars_enabled->value=1;
    /* The role remains opaque if a cloud texel is passed directly; density
     * clears the actual composer rather than bypassing celestial occlusion. */
    night_enabled->value=0;R_SetSkyFrame();assert(!R_DayNightMoonDirection(0));
    assert(sample(224,0,0,1)!=star);assert(night_mode->value==1);
    night_enabled->value=1;R_SetSkyFrame();assert(sample(224,0,0,1)==star);
    assert(!memcmp(moon,R_DayNightMoonDirection(0),sizeof moon));
    assert(sample(224,NAN,0,1)==224 && sample(224,0,INFINITY,1)==224);
    /* Finite or non-finite invalid raw settings fall back to default clear. */
    for(i=0;i<(int)(sizeof invalid/sizeof invalid[0]);i++){
        night_mode->value=invalid[i];R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    }
    night_mode->value=1;
    nargs=2;argument="legacy";night_mode_command();assert(night_mode->value==0);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()>0);memcpy(baseline,tile,sizeof baseline);
    argument="clear";night_mode_command();assert(night_mode->value==1);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    argument="0";night_mode_command();R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
    argument="1";night_mode_command();assert(night_mode->value==1);
    argument="nan";night_mode_command();assert(night_mode->value==1);
    argument="2";night_mode_command();assert(night_mode->value==1);
    nargs=3;argument="legacy";night_mode_command();assert(night_mode->value==1);
    nargs=1;night_mode_command();assert(night_mode->value==1);
    nargs=2;argument="legacy";cloud_control_command();assert(cloud_control->value==1 && night_mode->value==0);
    argument="clear";night_mode_command();assert(night_mode->value==1 && cloud_control->value==1);
    argument="1";cloud_control_command();assert(night_mode->value==0);
    argument="clear";night_mode_command();nargs=1;
    /* Full-minute protected identity: all styles, both cloud render types
     * and both old controllers, including both sunrise/sunset transitions. */
    for(control=1;control<=2;control++)for(profile=1;profile<=3;profile++)for(kind=1;kind<=2;kind++){
        cloud_control->value=(float)control;type->value=(float)profile;cloud_type->value=(float)kind;
        for(minute=240;minute<=1380;minute++){
            night_mode->value=0;capture(minute/60,minute%60);memcpy(baseline,tile,sizeof baseline);
            pixels[0]=sample(224,0,0,1);pixels[1]=sample(64,0,0,1);pixels[2]=sample(254,0,0,1);
            pixels[3]=sample(224,1,0,.1f);pixels[4]=sample(64,-1,0,.1f);pixels[5]=sample(2,1,0,.35f);
            night_mode->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
            assert(pixels[0]==sample(224,0,0,1) && pixels[1]==sample(64,0,0,1) && pixels[2]==sample(254,0,0,1));
            assert(pixels[3]==sample(224,1,0,.1f) && pixels[4]==sample(64,-1,0,.1f) && pixels[5]==sample(2,1,0,.35f));
        }
    }
    /* Real composed coverage fades monotonically at every minute boundary. */
    cloud_control->value=1;type->value=3;cloud_type->value=1;capture(23,0);prior=composed_cloud_pixels();assert(prior>0);
    for(minute=1381;minute<1440;minute++){
        capture(minute/60,minute%60);count=composed_cloud_pixels();assert(count<=prior);prior=count;
    }
    capture(0,0);assert(composed_cloud_pixels()==0);
    prior=0;for(minute=180;minute<=240;minute++){
        capture(minute/60,minute%60);count=composed_cloud_pixels();assert(count>=prior);prior=count;
    }
    assert(prior>0);capture(0,0);night_mode->value=0;R_SetSkyFrame();R_GenSkyTile(tile);memcpy(baseline,tile,sizeof baseline);
    enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);memcpy(baseline,tile,sizeof baseline);
    night_mode->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
    assert(!R_DayNightMoonDirection(0));enabled->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    clouds_enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);for(i=0;i<sizeof tile;i++)assert(tile[i]==224);clouds_enabled->value=1;
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();R_GenSkyTile(tile);memcpy(baseline,tile,sizeof baseline);
    night_mode->value=0;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));assert(!R_DayNightMoonDirection(0));
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(model);
    night_mode->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    /* A corrupt saved clock must retain the unavailable-clock baseline. */
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",-1);
    night_mode->value=0;R_SetSkyFrame();R_GenSkyTile(tile);memcpy(baseline,tile,sizeof baseline);
    night_mode->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
    assert(!R_DayNightMoonDirection(0));
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",86400000);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",0);
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",-1);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(baseline,tile,sizeof baseline));
    aw_state=saved;cloud_speed->value=saved_speed;cloud_control->value=1;night_clouds->value=0;
    day_clouds->value=100;night_mode->value=0;type->value=1;cloud_type->value=1;fog_enabled->value=1;nargs=1;
}

static void night_coverage_checks(model_t *model){
    static byte screen[320*200];static short screen_depth[320*200];
    static const int protected_minutes[]={240,270,300,360,420,480,539,540,600,840,899,900,960,1020,1080,1140,1185,1230,1260,1319,1320};
    int day,i,minute,clear,partial,overcast,n,point,bright;byte protected_tile[128*128],star,cloud,moon_pixel,moon_background;float speed,moon_direction[3];const float *moon;aw_state_t saved;
    assert(night_clouds && night_clouds->archive && night_clouds->value==0 && night_clouds_command);
    assert(cloud_control && cloud_control->archive && cloud_control->value==1 && cloud_control_command);
    assert(day_clouds && day_clouds->archive && day_clouds->value==100 && day_clouds_command);
    assert(stars_enabled && stars_enabled->value==1 && night_enabled && night_enabled->value==1);
    clouds_enabled->value=1;type->value=1;cloud_type->value=1;fog_enabled->value=0;
    /* New controls are inert under legacy version 1 and restore the same
     * baseline after switching back from V2 at the identical clock state. */
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);memcpy(protected_tile,tile,sizeof protected_tile);
    night_clouds->value=1;day_clouds->value=0;cloud_control->value=2;R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    cloud_control->value=1;R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    nargs=2;argument="new";cloud_control_command();assert(cloud_control->value==2);
    argument="legacy";cloud_control_command();assert(cloud_control->value==1);
    nargs=1;cloud_control_command();nargs=1;cloud_control->value=2;night_clouds->value=0;day_clouds->value=100;
    nargs=2;argument="auto";night_clouds_command();assert(night_clouds->value==0);
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    assert(R_DayNightMoonDirection(0));clear=composed_cloud_pixels();assert(clear==0);
    star=sample(224,0,0,1);assert(red(star)>100); /* AWN2 star appears through a fully clear sky */
    R_GenSkyTile(tile);for(i=0;i<sizeof tile;i++)assert(tile[i]==tile[0]);
    vpn[0]=vpn[1]=0;vpn[2]=1;vright[0]=1;vright[1]=vright[2]=0;vup[1]=1;vup[0]=vup[2]=0;
    vid.buffer=screen;vid.width=vid.rowbytes=320;vid.height=200;d_pzbuffer=screen_depth;d_zwidth=320;
    r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=320;r_refdef.vrect.height=200;point=100*320+160;
    memset(screen,tile[0],sizeof screen);for(i=0;i<320*200;i++)screen_depth[i]=AW_SKY_BACKGROUND_DEPTH;
    AW_FogDraw();bright=0;for(i=0;i<320*200;i++)if(red(screen[i])>100 && green(screen[i])>100 && blue(screen[i])>100)bright++;
    assert(bright==1 && red(screen[point])>100); /* actual clear sky raster exposes the atlas star */
    screen_depth[point]=32767;screen[point]=77;AW_FogDraw();assert(screen[point]==77); /* world depth still wins */
    cloud=sample(64,0,0,1);stars_enabled->value=0;assert(sample(64,0,0,1)==cloud);stars_enabled->value=1; /* Cloud remains opaque to stars. */
    if(night_coverage_fixture){byte no_cloud_star;stars_enabled->value=0;no_cloud_star=sample(254,0,0,1);stars_enabled->value=1;assert(sample(254,0,0,1)==no_cloud_star);}
    assert(R_DayNightMoonDirection(0) && R_DayNightMoonDirection(1));
    memcpy(moon_direction,R_DayNightMoonDirection(0),sizeof moon_direction);
    cloud=sample(64,moon_direction[0],moon_direction[1],moon_direction[2]);
    stars_enabled->value=0;assert(sample(64,moon_direction[0],moon_direction[1],moon_direction[2])==cloud);stars_enabled->value=1;
    moon_pixel=sample(224,moon_direction[0],moon_direction[1],moon_direction[2]);
    night_enabled->value=0;R_SetSkyFrame();moon_background=sample(224,moon_direction[0],moon_direction[1],moon_direction[2]);
    night_enabled->value=1;R_SetSkyFrame();assert(moon_pixel!=moon_background); /* Clear gaps reveal the moon. */
    moon=R_DayNightMoonDirection(0);VectorCopy(moon,vpn);
    {float h=(float)sqrt(moon[0]*moon[0]+moon[1]*moon[1]);vright[0]=-moon[1]/h;vright[1]=moon[0]/h;vright[2]=0;
     vup[0]=-moon[0]*moon[2]/h;vup[1]=-moon[1]*moon[2]/h;vup[2]=h;}
    memset(screen,tile[0],sizeof screen);for(i=0;i<320*200;i++)screen_depth[i]=AW_SKY_BACKGROUND_DEPTH;
    AW_FogDraw();assert(screen[point]==moon_pixel); /* the actual raster places a moon in the clear sky */
    stars_enabled->value=0;assert(sample(224,0,0,1)!=star);stars_enabled->value=1;
    assert(stars_enabled->value==1 && night_enabled->value==1); /* Selector does not enable either layer. */

    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",2);night_clouds->value=0;capture(23,0);memcpy(protected_tile,tile,sizeof protected_tile);
    night_clouds->value=2;capture(23,0);assert(!memcmp(protected_tile,tile,sizeof protected_tile));partial=composed_cloud_pixels();
    saved=aw_state;speed=cloud_speed->value;R_SetSkyFrame();R_GenSkyTile(tile);
    assert(!memcmp(&aw_state,&saved,sizeof saved) && cloud_speed->value==speed);
    n=composed_cloud_pixels();R_GenSkyTile(tile);assert(composed_cloud_pixels()==n); /* Stable in-day selection. */
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",6);night_clouds->value=0;capture(23,0);memcpy(protected_tile,tile,sizeof protected_tile);
    night_clouds->value=3;capture(23,0);assert(!memcmp(protected_tile,tile,sizeof protected_tile));overcast=composed_cloud_pixels();
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",2);cloud_speed->value=0;night_clouds->value=0;
    capture(23,59);partial=composed_cloud_pixels();assert(AW_ClockAdvance(60000));R_SetSkyFrame();R_GenSkyTile(tile);
    assert(composed_cloud_pixels()==partial); /* Freeze cloud scroll to test weather continuity at midnight. */
    cloud_speed->value=speed;

    /* Explicit modes update the same cached tile and leave master/night toggles independent. */
    nargs=2;argument="overcast";night_clouds_command();assert(night_clouds->value==3);
    capture(23,0);overcast=composed_cloud_pixels();
    argument="partial";night_clouds_command();assert(night_clouds->value==2);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()<overcast);
    argument="clear";night_clouds_command();assert(night_clouds->value==1);
    R_SetSkyFrame();R_GenSkyTile(tile);assert(composed_cloud_pixels()==0);
    argument="bad";night_clouds_command();assert(night_clouds->value==1);
    nargs=1;night_clouds_command();nargs=1;
    clouds_enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);for(i=1;i<sizeof tile;i++)assert(tile[i]==tile[0]);
    clouds_enabled->value=1;night_clouds->value=0;

    /* Invalid clock/day state fails closed to the deterministic overcast baseline. */
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",-1);R_SetSkyFrame();R_GenSkyTile(tile);
    assert(composed_cloud_pixels()>0);
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",2);

    /* The maintainer-approved protected interval stays byte-identical across sky
     * profiles even when forced clear versus overcast. */
    cloud_type->value=1;
    for(day=1;day<=3;day++){
        type->value=(float)day;
        for(i=0;i<sizeof(protected_minutes)/sizeof(protected_minutes[0]);i++){
            minute=protected_minutes[i];
            night_clouds->value=1;capture(minute/60,minute%60);memcpy(protected_tile,tile,sizeof protected_tile);
            night_clouds->value=3;R_SetSkyFrame();R_GenSkyTile(tile);
            assert(!memcmp(protected_tile,tile,sizeof protected_tile));
        }
    }
    type->value=1;night_clouds->value=0;cloud_type->value=1;
    /* Day control is opt-in through V2 and limited to 09:00..15:00,
     * with full authored sunrise/sunset ramps outside that interval. */
    for(day=1;day<=3;day++){
        type->value=(float)day;
        for(i=0;i<sizeof(protected_minutes)/sizeof(protected_minutes[0]);i++){
            minute=protected_minutes[i];if(minute>=600 && minute<=840)continue;
            day_clouds->value=0;capture(minute/60,minute%60);memcpy(protected_tile,tile,sizeof protected_tile);
            day_clouds->value=100;R_SetSkyFrame();R_GenSkyTile(tile);
            assert(!memcmp(protected_tile,tile,sizeof protected_tile));
        }
    }
    type->value=1;day_clouds->value=100;capture(12,0);overcast=composed_cloud_pixels();
    nargs=2;argument="50";day_clouds_command();assert(day_clouds->value==50);
    capture(12,0);partial=composed_cloud_pixels();assert(partial>0 && partial<overcast);
    argument="0";day_clouds_command();assert(day_clouds->value==0);
    capture(12,0);assert(composed_cloud_pixels()==0);
    argument="bad";day_clouds_command();assert(day_clouds->value==0);
    nargs=1;day_clouds_command();nargs=1;
    day_clouds->value=100;capture(9,30);overcast=composed_cloud_pixels();
    day_clouds->value=50;capture(9,30);partial=composed_cloud_pixels();assert(partial>0 && partial<overcast);
    day_clouds->value=0;capture(9,30);clear=composed_cloud_pixels();assert(clear>0 && clear<partial);
    capture(10,0);assert(composed_cloud_pixels()==0);capture(14,0);assert(composed_cloud_pixels()==0);
    day_clouds->value=100;capture(14,30);overcast=composed_cloud_pixels();
    day_clouds->value=50;capture(14,30);partial=composed_cloud_pixels();assert(partial>0 && partial<overcast);
    day_clouds->value=0;capture(14,30);clear=composed_cloud_pixels();assert(clear>0 && clear<partial);
    day_clouds->value=100;capture(15,0);memcpy(protected_tile,tile,sizeof protected_tile);
    day_clouds->value=0;capture(15,0);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    day_clouds->value=100;
    /* Auto night endpoints match explicit targets at the same clock state. */
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",2);night_clouds->value=0;
    capture(22,0);memcpy(protected_tile,tile,sizeof protected_tile);night_clouds->value=3;capture(22,0);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    night_clouds->value=0;capture(22,15);memcpy(protected_tile,tile,sizeof protected_tile);night_clouds->value=2;capture(22,15);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",3);night_clouds->value=0;capture(3,45);memcpy(protected_tile,tile,sizeof protected_tile);
    night_clouds->value=2;capture(3,45);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    night_clouds->value=0;capture(4,0);memcpy(protected_tile,tile,sizeof protected_tile);night_clouds->value=3;capture(4,0);assert(!memcmp(protected_tile,tile,sizeof protected_tile));
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",2);night_clouds->value=0;
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();R_GenSkyTile(tile);assert(!R_DayNightMoonDirection(0));
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();assert(opens==1);
}
static void point_star_checks(model_t *model){
    static byte pixels[640*400];static short depth[640*400];
    const float *moon;int i,j,w,h,n,count,cx,cy,point,art,other;byte no_stars;
    type->value=3;AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    clouds_enabled->value=0;fog_enabled->value=0;
    vpn[0]=vpn[1]=0;vpn[2]=1;vright[0]=1;vright[1]=vright[2]=0;vup[1]=1;vup[0]=vup[2]=0;
    for(j=1;j<=2;j++){
        w=320*j;h=200*j;n=w*h;cx=w/2;cy=h/2;point=cy*w+cx;
        vid.buffer=pixels;vid.width=vid.rowbytes=w;vid.height=h;d_pzbuffer=depth;d_zwidth=w;
        r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=w;r_refdef.vrect.height=h;
        memset(pixels,224,n);for(i=0;i<n;i++)depth[i]=AW_SKY_BACKGROUND_DEPTH;
        AW_FogDraw();count=0;for(i=0;i<n;i++)if(red(pixels[i])>100 && green(pixels[i])>100 && blue(pixels[i])>100)count++;
        assert(count==1 && red(pixels[point])>100); /* exactly one native pixel at both resolutions */
        art=0;for(i=0;i<n;i++)if(pixels[i]==64)art++;assert(art>1); /* nebula/art extent retained */
        stars_enabled->value=0;no_stars=sample(224,0,0,1);stars_enabled->value=1;
        assert(sample(224,.006f,0,1)==no_stars); /* same coarse cell, outside point */
        clouds_enabled->value=1;assert(red(sample(64,0,0,1))<150);clouds_enabled->value=0;
        memset(pixels,224,n);pixels[point]=77;depth[point]=32767;AW_FogDraw();assert(pixels[point]==77);
        memset(pixels,224,n);pixels[point]=78;depth[point]=123;AW_FogDraw();assert(pixels[point]==78);
        /* A masked foliage hole has semantic sky depth and reveals the point. */
        depth[point]=AW_SKY_BACKGROUND_DEPTH;pixels[point]=224;AW_FogDraw();assert(red(pixels[point])>100);
    }
    /* SKY-STAR-TWINKLE-LATE-42: the zenith star is a twinkle texel ((63*17+63*13)%5==0).
     * aw_star_twinkle 1 (default, saved): its shown colour changes over the sixteen
     * 30 s world-clock steps; 0: one steady colour at every step. */
    {
        cvar_t *twinkle=star_twinkle;int k,changes,on[16];byte steady;
        assert(twinkle && twinkle->archive && twinkle->value==1);
        for(k=0;k<16;k++){
            AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",23*3600000+k*30000);R_SetSkyFrame();
            memset(pixels,224,n);for(i=0;i<n;i++)depth[i]=AW_SKY_BACKGROUND_DEPTH;AW_FogDraw();
            on[k]=pixels[point];assert(on[k]!=224); /* the star is there at every step */
        }
        for(changes=0,k=1;k<16;k++)if(on[k]!=on[k-1])changes++;
        assert(changes>=2); /* it pulses (down and back up at least once) */
        twinkle->value=0;
        for(k=0;k<16;k++){
            AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",23*3600000+k*30000);R_SetSkyFrame();
            memset(pixels,224,n);for(i=0;i<n;i++)depth[i]=AW_SKY_BACKGROUND_DEPTH;AW_FogDraw();
            if(!k)steady=pixels[point];
            assert(pixels[point]==steady && red(steady)>100); /* static, still a bright star */
        }
        twinkle->value=1;AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:ms",23*3600000);R_SetSkyFrame();
    }
    /* Every dark/unlit moon interior restores pre-star background. Legacy
     * and AWN2 use the same opaque complete disc test. */
    for(j=0;j<2;j++){
        moon=R_DayNightMoonDirection(j);assert(moon);
        stars_enabled->value=0;no_stars=sample(224,moon[0],moon[1],moon[2]);stars_enabled->value=1;
        assert(sample(224,moon[0],moon[1],moon[2])==no_stars);
    }
    /* A known marked point behind Masser's dark centre is really suppressed,
     * then becomes visible at the identical sky coordinate after its orbit moves. */
    {
        float star[3]={25.0f/63,-16.0f/63,22.0f/63};
        float horizontal;
        VectorCopy(star,vpn);VectorNormalize(vpn);
        horizontal=(float)sqrt(vpn[0]*vpn[0]+vpn[1]*vpn[1]);
        vright[0]=-vpn[1]/horizontal;vright[1]=vpn[0]/horizontal;vright[2]=0;
        vup[0]=-vpn[0]*vpn[2]/horizontal;vup[1]=-vpn[1]*vpn[2]/horizontal;vup[2]=horizontal;
        assert(red(sample(224,star[0],star[1],star[2]))<100);
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",6);R_SetSkyFrame();
        assert(red(sample(224,star[0],star[1],star[2]))>100);
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);R_SetSkyFrame();
    }
    night_enabled->value=0;R_SetSkyFrame();assert(sample(224,0,0,1)==no_stars || red(sample(224,0,0,1))<150);
    night_enabled->value=1;R_SetSkyFrame();
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();assert(sample(224,0,0,1)==224);
}
static void orbit_preview_checks(void){
    static const int minutes[]={0,1,59,240,1380,1439};
    int day,t,m,i,phase,visible,below=0;float direction[3],negative[3];const float *rendered;
    aw_state_t saved=aw_state,at_preview;
    /* The helper must work before any sky frame at the requested time, not
     * read cached directions from the previous daytime frame. */
    capture(12,0);assert(!R_DayNightMoonDirection(0));
    for(day=0;day<48;day++)for(t=0;t<sizeof(minutes)/sizeof(minutes[0]);t++){
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",day);
        gallery_ms=minutes[t]*60000;at_preview=aw_state;
        for(m=0;m<2;m++){
            visible=R_NightMoonOrbit(m,gallery_ms,day,direction,&phase);
            assert(phase>=0 && phase<8 && !memcmp(&aw_state,&at_preview,sizeof aw_state));
            if(visible){double norm=0;for(i=0;i<3;i++)norm+=(double)direction[i]*direction[i];assert(fabs(norm-1)<.000001);}
            else{below++;assert(direction[2]<=0);}
            R_SetSkyFrame();rendered=R_DayNightMoonDirection(m);
            assert((rendered!=NULL)==visible);
            if(visible)assert(!memcmp(direction,rendered,sizeof direction));
        }
        assert(!memcmp(&aw_state,&at_preview,sizeof aw_state));
    }
    assert(below>0);gallery_ms=-1;
    assert(R_NightMoonOrbit(0,23*3600000,0,direction,&phase) && phase==0);
    assert(fabs(direction[0]-.68255314f)<.000001 && fabs(direction[1]+.41919028795f)<.000001 && fabs(direction[2]-.59866577418f)<.000001);
    assert(R_NightMoonOrbit(0,23*3600000,-1,negative,NULL) && !memcmp(direction,negative,sizeof direction));
    assert(!R_NightMoonOrbit(-1,0,0,direction,&phase) && direction[2]==-1 && phase==0);
    assert(!R_NightMoonOrbit(2,0,0,direction,NULL));
    assert(!R_NightMoonOrbit(0,-1,0,direction,NULL));
    assert(!R_NightMoonOrbit(0,86400000,0,direction,NULL));
    aw_state=saved;R_SetSkyFrame();
}
static void night_checks(model_t *model){
    const float *moon;float direction[3];byte clear,cloud,disc;int m,i,changed=0;aw_state_t saved;
    type->value=3;AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    if(night_fixture>1){assert(!R_DayNightMoonDirection(0) && !R_DayNightMoonDirection(1));return;}
    orbit_preview_checks();
    assert(stars_enabled && night_enabled && stars_enabled->archive && night_enabled->archive && stars_enabled->value==1 && night_enabled->value==1);
    assert(R_DayNightMoonDirection(0) && R_DayNightMoonDirection(1));
    clear=sample(224,0,1,1);cloud=sample(64,0,1,1);assert(clear!=cloud);
    clouds_enabled->value=0;assert(sample(64,0,1,1)==clear);clouds_enabled->value=1;
    for(m=0;m<2;m++){
        moon=R_DayNightMoonDirection(m);memcpy(direction,moon,sizeof direction);
        disc=sample(224,moon[0],moon[1],moon[2]);assert(disc!=200);
        /* All phase centres in this fixture are transparent: the full disc
         * must still occlude the bright star field behind its unlit portion. */
        assert(red(disc)<100 && green(disc)<100 && blue(disc)<100);
        assert(sample(64,moon[0],moon[1],moon[2])!=200);
    }
    /* Read an actual lit atlas texel through each billboard projection.
     * The isolated left-of-centre texel identifies both moon and phase. */
    for(i=0;i<2;i++){
        float horizontal,rightx,righty,radius;byte expected;
        if(i)AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",3);
        capture(23,0);moon=R_DayNightMoonDirection(0);assert(moon);
        horizontal=(float)sqrt(moon[0]*moon[0]+moon[1]*moon[1]);
        rightx=-moon[1]/horizontal;righty=moon[0]/horizontal;radius=.11f;
        expected=(byte)(90+i);
        assert(sample(224,moon[0]-.54f*radius*rightx,moon[1]-.54f*radius*righty,moon[2])==expected);
    }
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    moon=R_DayNightMoonDirection(1);assert(moon);
    {
        float horizontal=(float)sqrt(moon[0]*moon[0]+moon[1]*moon[1]);
        assert(sample(224,moon[0]+.54f*.04680851f*moon[1]/horizontal,
            moon[1]-.54f*.04680851f*moon[0]/horizontal,moon[2])==180);
    }
    stars_enabled->value=0;clear=sample(224,0,1,1);assert(clear!=200);
    assert(R_DayNightMoonDirection(0));stars_enabled->value=1;
    night_enabled->value=0;R_SetSkyFrame();assert(!R_DayNightMoonDirection(0));
    assert(sample(224,0,1,1)==clear);night_enabled->value=1;R_SetSkyFrame();
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",12);capture(23,0);
    moon=R_DayNightMoonDirection(0);assert(moon);
    disc=sample(224,moon[0],moon[1],moon[2]);assert(red(disc)<100 && green(disc)<100 && blue(disc)<100);
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    assert(!R_DayNightMoonDirection(-1) && !R_DayNightMoonDirection(2));
    saved=aw_state;clear=sample(224,.15f,.8f,.6f);R_SetSkyFrame();assert(clear==sample(224,.15f,.8f,.6f));
    for(i=0;i<64;i++){
        byte before;float x=(i-32)/40.0f;
        aw_state=saved;R_SetSkyFrame();before=sample(224,x,1,1);
        assert(AW_ClockAdvance(240000));R_SetSkyFrame();changed+=before!=sample(224,x,1,1);
    }
    assert(changed>0 && changed<64);aw_state=saved;R_SetSkyFrame();
    assert(clear==sample(224,.15f,.8f,.6f));
    capture(23,59);moon=R_DayNightMoonDirection(0);assert(moon);memcpy(direction,moon,sizeof direction);
    assert(AW_ClockAdvance(60000));R_SetSkyFrame();moon=R_DayNightMoonDirection(0);assert(moon);
    for(i=0;i<3;i++)assert(fabs(moon[i]-direction[i])<.004f); /* no midnight orbit reset */
    type->value=1;capture(19,0);assert(!R_DayNightMoonDirection(0));
    capture(23,0);assert(R_DayNightMoonDirection(0));night_enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);
    assert(!R_DayNightMoonDirection(0));night_enabled->value=1;R_SetSkyFrame();R_GenSkyTile(tile);
    assert(R_DayNightMoonDirection(0));type->value=3;
    AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);capture(23,0);
    /* Looking below the true world horizon has no celestial overlay. */
    assert(sample(224,0,1,-.5f)==R_DayNightFogColours()[15*256]);
    capture(12,0);assert(!R_DayNightMoonDirection(0));
    assert(sample(224,0,1,1)!=200); /* no original night field in daylight */
    capture(23,0);model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();assert(!R_DayNightMoonDirection(0));assert(sample(224,0,1,1)==224);
    model->entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";
    R_SetSkyBackground(model);R_SetSkyFrame();assert(opens==1 && R_DayNightMoonDirection(0));
    /* Opaque world/sprite depth survives even when a moon is behind it. */
    {
        byte pixels[3]={77,224,224};short depth[3]={32767,AW_SKY_BACKGROUND_DEPTH,AW_SKY_BACKGROUND_DEPTH};
        moon=R_DayNightMoonDirection(0);for(i=0;i<3;i++)vpn[i]=moon[i];
        vid.buffer=pixels;vid.rowbytes=vid.width=3;vid.height=1;d_pzbuffer=depth;d_zwidth=3;
        r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=3;r_refdef.vrect.height=1;
        fog_enabled->value=0;AW_FogDraw();assert(pixels[0]==77);
    }
}

byte R_SkyNearest(int r,int g,int b);
/* NIGHT-RUST-31: a rust entry is nearest the grid point (17,0,0) while a
 * near-black grey is nearest the colour itself; the grey must win, and a
 * bright colour must keep the grid answer. */
static int night_rust_checks(void){
    int i;
    for(i=0;i<256;i++){palette[3*i]=((i>>5)&7)*255/7;palette[3*i+1]=((i>>2)&7)*255/7;palette[3*i+2]=(i&3)*85;}
    palette[3*5]=23;palette[3*5+1]=7;palette[3*5+2]=3;
    palette[3*6]=9;palette[3*6+1]=9;palette[3*6+2]=6;
    host_basepal=palette;AW_StateReset();AW_FogInit();R_InitDayNight();
    assert(R_SkyNearest(17,0,0)==5);
    assert(R_SkyNearest(9,8,8)==6);
    assert(R_SkyNearest(255,255,255)==255 && R_SkyNearest(300,-0,0)==R_SkyNearest(255,0,0));
    /* NIGHT-RUST-31 reopened (v0.0.51): the shipped palette's dark rust entry (20,11,4) beside a dark grey-brown
     * (17,13,12); a dark warm grey (12,12,8) must take the grey-brown (the grid of before took the rust: its spread
     * 16 passed the +12 guard), negative channels count as 0 */
    palette[3*7]=20;palette[3*7+1]=11;palette[3*7+2]=4;
    palette[3*8]=17;palette[3*8+1]=13;palette[3*8+2]=12;
    AW_FogInit();R_InitDayNight();
    assert(R_SkyNearest(12,12,8)==8);
    assert(R_SkyNearest(17,0,0)==5 && R_SkyNearest(9,8,8)==6);
    assert(R_SkyNearest(-5,-5,-5)==R_SkyNearest(0,0,0));
    puts("night tint: dark near-greys keep their hue; grid answers elsewhere unchanged");
    return 0;
}
/* Light-space night: off by default (legacy look untouched); on, deep night
 * moves brightness into r_daylight, keeps only hue in the table (white stays
 * bright), dims unlit sprites/particles through d_nightshade; full daylight at
 * noon and whenever the mode is off. */
static int luma(byte i){return (red(i)*299+green(i)*587+blue(i)*114)/1000;}
static int night_light_checks(void){
    model_t m;int i,legacy_white;
    for(i=0;i<256;i++){palette[3*i]=((i>>5)&7)*255/7;palette[3*i+1]=((i>>2)&7)*255/7;palette[3*i+2]=(i&3)*85;}
    host_basepal=palette;AW_StateReset();AW_FogInit();R_InitDayNight();
    assert(night_light && night_tint && night_light->archive && night_tint->archive);
    assert(night_light->value==1 && night_tint->value==100);night_light->value=0;
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";
    R_SetSkyBackground(&m);type->value=3;
    assert(AW_ClockSetTime(23,0));R_SetSkyFrame();
    assert(r_daylight==256 && !d_nightshade && R_DayNightFogColours());
    legacy_white=luma(R_DayNightFogColours()[255]);
    night_light->value=1;R_SetSkyFrame();
    assert(r_daylight>=8 && r_daylight<256 && !(r_daylight&7) && d_nightshade);
    assert(luma(R_DayNightFogColours()[255])>legacy_white+60);
    assert(luma(d_nightshade[255])<luma(255)*r_daylight/256+40 && luma(d_nightshade[255])>luma(255)*r_daylight/256-40);
    night_tint->value=0;R_SetSkyFrame();
    assert(R_DayNightFogColours()[255]==255 || luma(R_DayNightFogColours()[255])>=240);
    assert(AW_ClockSetTime(12,0));R_SetSkyFrame();assert(r_daylight==256 && !d_nightshade);
    assert(AW_ClockSetTime(23,0));night_light->value=0;night_tint->value=100;R_SetSkyFrame();
    assert(r_daylight==256 && !d_nightshade && luma(R_DayNightFogColours()[255])==legacy_white);
    puts("night light: legacy by default; light-space night dims light, keeps hue, shades unlit pixels");
    return 0;
}
/* HEART-CHAMBER-COLOURS-TURN-BROWN-72: Akulakhan's Chamber's fog (47 1 2) and its red-lit surfaces drew brown: the scene
 * palette had no dark red, and the red placement tint's table took the colour map's brown on its dim rows. A palette
 * like the scene's (warm browns and greys, the fog grey, cream, black) with the dark red ramp of
 * config/scene-palette-red-ramp.json written over it (the entries are the arguments, INDEX:R,G,B, from the config): the
 * fog ramp reaches a red entry at every distance, and with the red tint floor (aw_red_tint_floor, default 70) a grey
 * texel lit red at row 35 draws red; the torch's 16 brighter rows draw it brighter and still red. Today's tables (no
 * ramp, no floor) draw both brown, and the ramp alone leaves the dim grey brown: both checked, so the fixture shows
 * the fault it guards. */
static byte red_colormap[64*256];
static int redish(byte i){return red(i)>=24 && red(i)*10>green(i)*17 && red(i)*10>blue(i)*17;}
static void red_room_palette(int count,char **entries,int with_ramp){
    int i,k,row,best,d,bd,c[3];float b;
    for(i=0;i<224;i++){int v=12+i;palette[3*i]=(byte)v;palette[3*i+1]=(byte)(v*23/25);palette[3*i+2]=(byte)(v*37/50);}
    for(i=224;i<254;i++){palette[3*i]=102;palette[3*i+1]=119;palette[3*i+2]=136;}
    palette[3*254]=238;palette[3*254+1]=221;palette[3*254+2]=170;palette[3*255]=palette[3*255+1]=palette[3*255+2]=0;
    palette[3*10]=palette[3*10+1]=palette[3*10+2]=100;                  /* the grey texel */
    for(k=0;with_ramp && k<count;k++){
        int index,r,g,bl;
        assert(sscanf(entries[k],"%d:%d,%d,%d",&index,&r,&g,&bl)==4 && index>0 && index<224 && index!=10);
        palette[3*index]=(byte)r;palette[3*index+1]=(byte)g;palette[3*index+2]=(byte)bl;
    }
    /* the colour map: each entry at the row's light, the nearest entry (tools/prepare_quake.py colormap_bytes) */
    for(row=0;row<64;row++){
        b=1-row/63.0f;if(b<.15f)b=.15f;
        for(i=0;i<256;i++){
            for(k=0;k<3;k++)c[k]=(int)(palette[3*i+k]*b);
            best=0;bd=0x7fffffff;
            for(k=0;k<256;k++){
                d=(c[0]-palette[3*k])*(c[0]-palette[3*k])+(c[1]-palette[3*k+1])*(c[1]-palette[3*k+1])+(c[2]-palette[3*k+2])*(c[2]-palette[3*k+2]);
                if(d<bd){bd=d;best=k;}
            }
            red_colormap[row*256+i]=(byte)best;
        }
    }
    vid.colormap=red_colormap;host_basepal=palette;AW_StateReset();AW_FogInit();R_InitDayNight();
}
/* a fresh red table, the way a room with a red placement asks for it (r_surf.c R_SurfaceTable, r_tint_wanted) */
static void red_table_build(void){
    if(r_tint_colormap[2]){free(r_tint_colormap[2]);r_tint_colormap[2]=NULL;}
    r_tint_wanted=1<<2;R_SetSkyFrame();assert(r_tint_colormap[2] && !r_tint_wanted);
}
/* the interior fog pass over four pixels of the grey texel: no depth, the farthest, a far one, the nearest */
static byte fog_pixels[4];static short fog_depth[4]={0,1,20,30000};
static void fog_draw(byte *out){
    memset(fog_pixels,10,sizeof fog_pixels);
    vid.buffer=fog_pixels;vid.rowbytes=4;r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=4;r_refdef.vrect.height=1;
    d_pzbuffer=fog_depth;d_zwidth=4;AW_FogDraw();memcpy(out,fog_pixels,sizeof fog_pixels);
}
static byte plain_red[64*256];
static int red_room_checks(int count,char **entries){
    model_t m;const unsigned char *fog;int i,k,level,flushed,opened,dim,torch;byte awf2[4],awf1[4],dry[4];
    assert(count==16);
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    /* today's tables: no ramp, no floor */
    red_room_palette(count,entries,0);R_SetSkyBackground(&m);
    assert(red_floor && red_floor->archive && red_floor->value==70);
    red_floor->value=0;red_table_build();
    fog=R_InteriorFogColours(47,1,2);assert(fog);
    assert(!redish(fog[15*256+10]));                                    /* the far fog: brown */
    assert(!redish(r_tint_colormap[2][35*256+10]));                     /* the dim red-lit grey: brown */
    /* the ramp alone: the far fog is red, the dim red-lit grey still brown (the plain table's rows below 38) */
    red_room_palette(count,entries,1);R_SetSkyBackground(&m);red_floor->value=0;red_table_build();
    assert(R_InteriorFogColours(0,0,0));                                /* the one cached ramp: built again */
    fog=R_InteriorFogColours(47,1,2);assert(fog);
    for(i=0;i<256;i++)assert(redish(fog[15*256+i]));                    /* every colour, fully fogged: red */
    for(k=0;k<count;k++){                                               /* a dark red texel: red at every distance */
        int index,r,g,bl;assert(sscanf(entries[k],"%d:%d,%d,%d",&index,&r,&g,&bl)==4);
        if(r>=64 || !redish((byte)index))continue;
        for(level=0;level<16;level++)assert(redish(fog[level*256+index]));
    }
    assert(!redish(r_tint_colormap[2][35*256+10]));
    memcpy(plain_red,r_tint_colormap[2],sizeof plain_red);              /* the ramp's plain red table */
    /* RED-TINT-FLOOR-ALL-ROOMS-72: the floor (the default 70) only in a room whose fog row is flagged (the rooms of
     * config/red-tint-floor-rooms.json). Before, every room with a red-tinted placement had it, and 54 of them drew worse
     * than with the ramp alone. */
    red_floor->value=70;sv.active=1;inside=1;fog_table_format=2;
    /* a red-tinted room outside the list, and a room with no fog row: the plain rows, nothing rebuilt */
    strcpy(sv.name,"otherroom");flushed=flushes;opened=fog_table_opens;
    for(i=0;i<3;i++)R_SetSkyFrame();
    assert(flushes==flushed && fog_table_opens==opened+1 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    strcpy(sv.name,"bareroom");R_SetSkyFrame();
    assert(flushes==flushed && fog_table_opens==opened+2 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    /* the listed room: the dim red-lit grey draws red, the torch brighter and still red; the red table is built once
     * on entering and its row read once, then nothing while the room stays */
    strcpy(sv.name,"redroom");R_SetSkyFrame();
    assert(flushes==flushed+1 && fog_table_opens==opened+3);           /* the red table follows in place */
    dim=r_tint_colormap[2][35*256+10];torch=r_tint_colormap[2][(35-16)*256+10];
    assert(redish((byte)dim) && redish((byte)torch) && luma((byte)torch)>luma((byte)dim));
    for(i=0;i<5;i++)R_SetSkyFrame();
    assert(flushes==flushed+1 && fog_table_opens==opened+3);           /* unchanged: no rebuild, no read */
    /* aw_red_tint_floor 0 in the listed room: the plain table; 70 again: the floor */
    red_floor->value=0;R_SetSkyFrame();assert(!memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    red_floor->value=70;R_SetSkyFrame();assert(r_tint_colormap[2][35*256+10]==dim);
    /* outdoors: the plain rows, rebuilt once; a listed room without fog: the floor, rebuilt once */
    inside=0;flushed=flushes;R_SetSkyFrame();R_SetSkyFrame();
    assert(flushes==flushed+1 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    inside=1;strcpy(sv.name,"redroomdry");R_SetSkyFrame();R_SetSkyFrame();
    assert(flushes==flushed+2 && r_tint_colormap[2][35*256+10]==dim);
    /* the fog comes from the same row: the listed room without fog draws none, the chamber's row fogs red */
    fog_draw(dry);for(i=0;i<4;i++)assert(dry[i]==10);
    strcpy(sv.name,"redroom");fog_draw(awf2);
    assert(awf2[0]==10 && awf2[3]==10 && awf2[1]!=10 && redish(awf2[1]));
    /* the row's reserved flag bits and bytes set, flag bit 0 clear: no floor (the engine reads bit 0 alone), the same
     * fog as the chamber's row; back in the listed room: the floor again */
    strcpy(sv.name,"laterroom");flushed=flushes;R_SetSkyFrame();R_SetSkyFrame();
    assert(flushes==flushed+1 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    fog_draw(dry);assert(!memcmp(dry,awf2,sizeof dry));
    strcpy(sv.name,"redroom");R_SetSkyFrame();assert(flushes==flushed+2 && r_tint_colormap[2][35*256+10]==dim);
    /* an older world's AWF1 table still reads: the same fog in the room, and no room has the floor */
    fog_table_format=1;strcpy(sv.name,"otherroom");flushed=flushes;R_SetSkyFrame();
    assert(flushes==flushed+1 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    strcpy(sv.name,"redroom");opened=fog_table_opens;R_SetSkyFrame();fog_draw(awf1);
    assert(fog_table_opens==opened+1 && flushes==flushed+1 && !memcmp(r_tint_colormap[2],plain_red,sizeof plain_red));
    assert(!memcmp(awf1,awf2,sizeof awf1));
    printf("red room: fog %d (%d %d %d), dim red-lit grey %d (%d %d %d), with the torch %d (%d %d %d); the floor in the "
        "listed room only, its fog row read once\n",
        fog[15*256],red(fog[15*256]),green(fog[15*256]),blue(fog[15*256]),dim,red((byte)dim),green((byte)dim),blue((byte)dim),
        torch,red((byte)torch),green((byte)torch),blue((byte)torch));
    return 0;
}
int main(int argc,char **argv){
    model_t m;int i,warm,dark;float phase;aw_state_t saved;
    int parity_mode=argc==2 && !strcmp(argv[1],"--protected-parity");
    if(argc==2 && !strcmp(argv[1],"--night-rust"))return night_rust_checks();
    if(argc==2 && !strcmp(argv[1],"--night-light"))return night_light_checks();
    if(argc>=2 && !strcmp(argv[1],"--red-room"))return red_room_checks(argc-2,argv+2);
    for(i=0;i<256;i++){
        palette[3*i]=((i>>5)&7)*255/7;palette[3*i+1]=((i>>2)&7)*255/7;palette[3*i+2]=(i&3)*85;
        d_8to16table[i]=i*7;
    }
    if(argc==2 && !parity_mode){
        static const byte indices[7]={222,133,95,156,140,83,221};
        static const byte rgb[7][3]={{100,69,138},{52,73,110},{210,50,34},{250,104,45},{255,174,66},{255,232,160},{153,38,79}};
        cloud_fixture=atoi(argv[1]);assert(cloud_fixture>=1 && cloud_fixture<=14);
        if(cloud_fixture==14){night_fixture=5;night_coverage_fixture=1;cloud_fixture=1;}
        else if(cloud_fixture>=6 && cloud_fixture<=11){night_fixture=cloud_fixture-5;cloud_fixture=1;}
        for(i=0;i<7;i++)memcpy(palette+3*indices[i],rgb[i],3);
        palette[3*224]=102;palette[3*224+1]=119;palette[3*224+2]=136;
        for(i=0;i<3;i++){palette[3*64+i]=30;palette[3*200+i]=240;}
        if(cloud_fixture==2)palette[3*indices[0]]++; /* fail exact marker */
    }
    if(parity_mode){
        static const byte indices[7]={222,133,95,156,140,83,221};
        static const byte rgb[7][3]={{100,69,138},{52,73,110},{210,50,34},{250,104,45},{255,174,66},{255,232,160},{153,38,79}};
        cloud_fixture=1;night_fixture=5;night_coverage_fixture=1;
        for(i=0;i<7;i++)memcpy(palette+3*indices[i],rgb[i],3);
        palette[3*224]=102;palette[3*224+1]=119;palette[3*224+2]=136;
        for(i=0;i<3;i++){palette[3*64+i]=30;palette[3*200+i]=240;}
    }
    host_basepal=palette;AW_StateReset();AW_FogInit();R_InitDayNight();
    assert(enabled && enabled->value==1 && enabled->archive);
    assert(sun_enabled && sun_enabled->value==1 && sun_enabled->archive);
    assert(clouds_enabled && clouds_enabled->value==1 && clouds_enabled->archive);
    assert(cloud_type && cloud_type->value==1 && cloud_type->archive && cloud_type_command);
    assert(night_clouds && night_clouds->value==0 && night_clouds->archive && night_clouds_command);
    assert(type && type->value==3 && type->archive && type_command);type->value=1;
    assert(night_mode && night_mode->archive && night_mode->value==1 && night_mode_command);
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";
    R_SetSkyBackground(&m);assert(r_backgroundsky && opens==1);
    if(night_coverage_fixture && !parity_mode)night_mode_checks(&m);
    night_mode->value=0; /* Historical fixtures explicitly select retained coverage. */
    if(night_light)night_light->value=0; /* ... and the whole-frame night remap they were written for. */
    if(parity_mode){
        static const int minutes[]={240,300,360,539,900,930,960,1080,1140,1230,1260,1319};
        int j,minute,profile,control;unsigned int hash;
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);
        for(control=1;control<=2;control++){cloud_control->value=(float)control;night_clouds->value=1;day_clouds->value=0;
          for(profile=1;profile<=3;profile++){type->value=(float)profile;
            for(j=0;j<(int)(sizeof minutes/sizeof minutes[0]);j++){minute=minutes[j];capture(minute/60,minute%60);hash=night_hash(tile,sizeof tile);
              printf("ctl%dt%02d\t%04d\t%08x\t%u\t%u\n",control,profile,minute,hash,(unsigned)sample(224,0,0,1),(unsigned)sample(64,0,0,1));}}}
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",-1);R_SetSkyFrame();R_GenSkyTile(tile);printf("invalid_clock\t%08x\t%u\t%u\n",night_hash(tile,sizeof tile),(unsigned)sample(224,0,0,1),(unsigned)sample(64,0,0,1));
        AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:clock:days",0);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";R_SetSkyBackground(&m);R_SetSkyFrame();R_GenSkyTile(tile);assert(!R_DayNightMoonDirection(0));printf("interior\t%08x\t%u\n",night_hash(tile,sizeof tile),(unsigned)sample(224,0,0,1));
        m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(&m);capture(23,0);assert(R_DayNightMoonDirection(0));printf("room_reset_ok\n");
        return 0;
    }
    if(night_coverage_fixture){night_coverage_checks(&m);return 0;}
    if(night_fixture>=5){point_star_checks(&m);return 0;}
    if(night_fixture){night_checks(&m);return 0;}
    cloud_speed_control();cloud_scroll();
    if(cloud_fixture==12 || cloud_fixture==13){cloud_veil();return 0;}
    if(cloud_fixture){cloud_roles();return 0;}
    for(i=0;i<256;i++)assert(R_SkyLegacyColour(i)==i);
    capture(12,0);uniform(200);phase=skytime;
    capture(22,40);dark=tile[0];uniform(dark);assert(dark!=200 && skytime!=phase);
    memcpy(night,tile,sizeof tile);saved=aw_state;
    R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(night,tile,sizeof tile) && !memcmp(&saved,&aw_state,sizeof saved));
    enabled->value=0;R_SetSkyFrame();R_GenSkyTile(tile);uniform(200);assert(!R_DayNightFogColours() && !memcmp(&saved,&aw_state,sizeof saved));
    enabled->value=1;R_SetSkyFrame();R_GenSkyTile(tile);uniform(dark);
    capture(6,0);warm=tile[0];uniform(warm);assert(warm!=dark);
    /* Intermediate phases map uniform source uniformly: old Bayer fails. */
    for(i=300;i<=1200;i+=3){capture(i/60,i%60);uniform(tile[0]);}
    capture(19,0);R_GenSkyTile16(tile16);for(i=0;i<sizeof tile;i++)assert(tile16[i]==d_8to16table[tile[i]]);
    capture(23,59);memcpy(night,tile,sizeof tile);assert(AW_ClockAdvance(60000));R_SetSkyFrame();R_GenSkyTile(tile);assert(!memcmp(night,tile,sizeof tile));
    saved=aw_state;m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";
    R_SetSkyBackground(&m);assert(!r_backgroundsky && !R_DayNightFogColours());R_SetSkyFrame();R_GenSkyTile(tile);uniform(200);
    m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(&m);R_SetSkyFrame();R_GenSkyTile(tile);uniform(dark);
    assert(opens==1 && !memcmp(&saved,&aw_state,sizeof saved));
    fog_projection();type2_and_sun();
    m.entities="{\"classname\" \"worldspawn\"}";R_SetSkyBackground(&m);R_SetSkyFrame();R_GenSkyTile(tile);uniform(200);assert(!R_DayNightFogColours());
    return 0;
}
