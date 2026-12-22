/* SPDX-License-Identifier: GPL-2.0-or-later
 * The exterior fog pass by rows (RENDER-FOG-RAY-SKIP-75, engine/aga/src/aw_fog.c AW_FogDraw, aw_fog_rows): the real
 * pass with the real sky and fog tables (r_sky.c, aw_fog.c), run on the same frame with aw_fog_rows 0 (the loop as it
 * was) and 1 (each row's scenery right of its last sky pixel fogged without the sky ray), and the two screens compared
 * byte for byte, the bytes outside the view and the padding of each row included, and every call of the day/night sky
 * pixel compared by its inputs bit for bit (the view ray's floats included; linked with -Wl,--wrap=R_DayNightSkyPixel).
 *
 * Every path of the pass is crossed: colour fog on and off, the skyline fill on and off (with it on, 1 must run the
 * loop of 0: the column marks), the day/night sky on and off (its sky pixels read the ray), the land fill on and off
 * (with day/night off it is the sea path: sky below the horizon, ray z < 0, takes fog level 15), the debug view of
 * aw_cull 7, five view directions (level, looking down, looking up, rolled, turned and down), three times of day, and
 * view windows of odd and even widths (1 to 65 pixels, narrower and wider than high), placed inside a larger screen
 * with a padded row pitch and a depth buffer of its own pitch. Depth masks: all sky, all scenery, a zigzag skyline,
 * scenery at the right end only, sky in the first or the last column only, alternating columns, and random mixes with
 * depths below 0, 0 and up to 32767.
 *
 * The test also checks that 1 takes its path where it can (aw_fog_rows_run counts the pixels it passed without the
 * ray) and the loop of 0 where it must (the fill on, and every run of 0), that the sky and sea paths drew something,
 * and that aw_fog_rows is a saved setting, 1 by default. */
#include "quakedef.h"
#include "aw_sky.h"
#include "aw_state.h"
#include "aw_clock.h"
#include <assert.h>
#include <stdarg.h>
/* r_light.c, d_sprite.c, d_surf.c, view.c, aw_scenery.c and host.c own these in the engine */
int r_daylight=256;unsigned char *r_warm_colormap;const unsigned char *d_nightshade;
unsigned char *r_tint_colormap[AW_TINTS];int r_tint_wanted;
int v_palette_serial;void (*aw_palette_map_begin)(const char *);
void D_FlushCaches(void){}
void R_SetSkyFrame(void);
double realtime;
int AW_DayGalleryClock(int actual_ms){return actual_ms;}
byte *host_basepal,*host_colormap;
unsigned short d_8to16table[256];
server_t sv;
client_state_t cl;
cvar_t sv_gravity={"sv_gravity","800",0,0,800};
float xscaleshrink=1,yscaleshrink=1;
float xcenter,ycenter,xscale,yscale;
void D_StartParticles(void){}void D_EndParticles(void){}void D_DrawParticle(particle_t *p){(void)p;}
viddef_t vid;refdef_t r_refdef;short *d_pzbuffer;unsigned int d_zwidth;
vec3_t vpn={1,0,0},vright={0,-1,0},vup={0,0,1},r_origin;
cvar_t aw_drawdistance={"aw_drawdistance","540",0,0,540};
int AW_Interior(void){return 0;}
static char console[4096];
void Con_Printf(char *fmt,...){va_list a;size_t n=strlen(console);va_start(a,fmt);vsnprintf(console+n,sizeof console-n,fmt,a);va_end(a);}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);exit(1);}
#define MAX_CVARS 192
static cvar_t *cvars[MAX_CVARS];static int ncvars;
static cvar_t *cvar(const char *name){int i;for(i=0;i<ncvars;i++)if(!strcmp(cvars[i]->name,name))return cvars[i];return NULL;}
void Cvar_RegisterVariable(cvar_t *c){assert(ncvars<MAX_CVARS);c->value=atof(c->string);cvars[ncvars++]=c;if(!strcmp(c->name,"aw_drawdistance_auto"))c->value=0;}
void Cvar_SetValue(char *name,float value){cvar_t *c=cvar(name);if(c)c->value=value;else if(!strcmp(name,"aw_drawdistance"))aw_drawdistance.value=value;}
void Cvar_Set(char *name,char *value){cvar_t *c=cvar(name);if(c)c->value=atof(value);}
void Cmd_AddCommand(char *name,void (*fn)(void)){(void)name;(void)fn;}
int Cmd_Argc(void){return 1;}char *Cmd_Argv(int n){(void)n;return "";}
extern int aw_fog_rows_run;
/* Every call of the day/night sky pixel from the pass (linked with --wrap): its colour, the view ray's three floats
 * and the fog flag, bit for bit, hashed per frame, so a ray that differs in its last bit fails even where the sky's
 * byte comes out the same */
unsigned char __real_R_DayNightSkyPixel(unsigned char colour,float x,float y,float z,int fog);
unsigned char __wrap_R_DayNightSkyPixel(unsigned char colour,float x,float y,float z,int fog);
static unsigned long sky_calls,sky_hash;
unsigned char __wrap_R_DayNightSkyPixel(unsigned char colour,float x,float y,float z,int fog){
    unsigned char in[1+3*sizeof(float)+sizeof(int)];int k;
    in[0]=colour;memcpy(in+1,&x,sizeof x);memcpy(in+1+sizeof x,&y,sizeof y);memcpy(in+1+2*sizeof x,&z,sizeof z);
    memcpy(in+1+3*sizeof x,&fog,sizeof fog);
    for(k=0;k<(int)sizeof in;k++)sky_hash=((sky_hash^in[k])*16777619UL)&0xffffffffUL;
    sky_calls++;
    return __real_R_DayNightSkyPixel(colour,x,y,z,fog);
}

/* a palette like the scene's (warm browns, the fog grey, cream, black), its colormap and fog table made as
 * tools/prepare_quake.py makes them */
static byte pal[768],cmap[16384],fog[4096];
static int nearest(int r,int g,int b){
    int k,best=0,d,bd=0x7fffffff;
    for(k=0;k<256;k++){d=(r-pal[3*k])*(r-pal[3*k])+(g-pal[3*k+1])*(g-pal[3*k+1])+(b-pal[3*k+2])*(b-pal[3*k+2]);if(d<bd){bd=d;best=k;}}
    return best;
}
static void make_tables(void){
    int i,row,level;float b,f;
    for(i=0;i<224;i++){int v=12+i;pal[3*i]=(byte)v;pal[3*i+1]=(byte)(v*23/25);pal[3*i+2]=(byte)(v*37/50);}
    for(i=224;i<254;i++){pal[3*i]=102;pal[3*i+1]=119;pal[3*i+2]=136;}
    pal[3*254]=238;pal[3*254+1]=221;pal[3*254+2]=170;pal[3*255]=pal[3*255+1]=pal[3*255+2]=0;
    for(row=0;row<64;row++){b=1-row/63.0f;if(b<.15f)b=.15f;
        for(i=0;i<256;i++)cmap[row*256+i]=(byte)nearest((int)(pal[3*i]*b),(int)(pal[3*i+1]*b),(int)(pal[3*i+2]*b));}
    for(level=0;level<16;level++){f=level/15.0f;
        for(i=0;i<256;i++)fog[level*256+i]=(byte)nearest((int)(pal[3*i]*(1-f)+102*f+.5f),
            (int)(pal[3*i+1]*(1-f)+119*f+.5f),(int)(pal[3*i+2]*(1-f)+136*f+.5f));}
}
static FILE *bytes_file(const byte *data,int size){FILE *f=tmpfile();assert(f && fwrite(data,1,size,f)==(size_t)size);rewind(f);return f;}
int COM_FOpenFile(char *path,FILE **file){
    int i;*file=NULL;
    if(!strcmp(path,"gfx/palette.lmp")){*file=bytes_file(pal,768);return 768;}
    if(!strcmp(path,"gfx/colormap.lmp")){*file=bytes_file(cmap,16384);return 16384;}
    if(!strcmp(path,"gfx/fog.lmp")){*file=bytes_file(fog,4096);return 4096;}
    if(!strncmp(path,"world/",6) || !strncmp(path,"gfx/palset",10) || !strcmp(path,AW_NIGHT_SKY_PATH))return -1;
    if(strcmp(path,AW_SHARED_SKY_PATH)){fprintf(stderr,"unexpected file %s\n",path);exit(1);}
    *file=tmpfile();assert(*file);
    for(i=0;i<AW_SHARED_SKY_BYTES;i++)fputc((i%256)<128?0:200,*file);
    rewind(*file);return AW_SHARED_SKY_BYTES;
}
byte *COM_LoadHunkFile(char *path){assert(!strcmp(path,"gfx/fog.lmp"));return fog;}

static unsigned long seed=12345;
static int next(int n){seed=seed*1103515245UL+12345UL;return (int)((seed>>16)%(unsigned long)n);}

/* the screen and the depth buffer, both larger than the view, with their own row pitches */
#define SW 80
#define SH 24
#define SCREEN_PITCH (SW+7)
#define ZPITCH (SW+3)
static byte screen[SCREEN_PITCH*SH],start[SCREEN_PITCH*SH],old_pass[SCREEN_PITCH*SH];static short depth[ZPITCH*SH];
enum {ALL_SKY,ALL_SCENERY,SKYLINE,RIGHT_END,FIRST_SKY,LAST_SKY,ALTERNATE,RANDOM,MASKS};
static short scenery(void){int r=next(10);return (short)(r==0?-next(300)-1:r==1?0:1+next(32767));}
static void make_mask(int kind,int x0,int y0,int w,int h){
    int x,y;
    for(y=0;y<SH;y++)for(x=0;x<SW;x++)depth[y*ZPITCH+x]=(short)(1+next(32767));   /* outside the view: never read */
    for(y=y0;y<y0+h;y++)for(x=x0;x<x0+w;x++){
        int lx=x-x0,ly=y-y0,sky;
        switch(kind){
        case ALL_SKY:sky=1;break;
        case ALL_SCENERY:sky=0;break;
        case SKYLINE:sky=ly<((lx*7)%5)+(lx&8?h/2:1);break;          /* a zigzag horizon: sky above, scenery below */
        case RIGHT_END:sky=lx<w/2;break;
        case FIRST_SKY:sky=lx==0;break;
        case LAST_SKY:sky=lx==w-1;break;
        case ALTERNATE:sky=(lx+ly)&1;break;
        default:sky=next(3)==0;break;
        }
        depth[y*ZPITCH+x]=sky?(short)AW_SKY_BACKGROUND_DEPTH:scenery();
    }
}
static const struct{int w,h,x,y,width,height;}views[]={
    {32,4,0,0,32,4},{31,9,3,2,40,12},{1,5,0,0,1,5},{3,3,5,7,20,14},{65,7,8,1,SW,SH},{17,20,2,3,24,SH},{2,1,0,0,2,1},
    {80,24,0,0,SW,SH}};
static const float angles[][3]={{0,0,0},{30,15,0},{-20,200,0},{10,90,15},{45,-60,-10}};
static const int hours[][2]={{18,40},{12,0},{23,30}};
static int frames,rows_frames,rows_pixels,old_loop_frames,sky_drawn_daynight,sea_drawn;static unsigned long sky_pixel_calls;

static void draw(int rows){
    cvar("aw_fog_rows")->value=(float)rows;
    memcpy(screen,start,sizeof screen);
    R_SetSkyFrame();aw_fog_rows_run=-1;sky_calls=0;sky_hash=2166136261UL;AW_FogDraw();
}
static void one_frame(int view,int angle,int mask,int fogon,int fill,int daynight,int land,int cull){
    int i,x,y,w=views[view].w,h=views[view].h,x0=views[view].x,y0=views[view].y;vec3_t a;unsigned long calls,hash;
    a[0]=angles[angle][0];a[1]=angles[angle][1];a[2]=angles[angle][2];AngleVectors(a,vpn,vright,vup);
    vid.buffer=screen;vid.rowbytes=SCREEN_PITCH;vid.width=views[view].width;vid.height=views[view].height;
    r_refdef.vrect.x=x0;r_refdef.vrect.y=y0;r_refdef.vrect.width=w;r_refdef.vrect.height=h;
    d_pzbuffer=depth;d_zwidth=ZPITCH;
    cvar("aw_fog")->value=(float)fogon;cvar("aw_skyline_fill")->value=(float)fill;cvar("aw_daynight")->value=(float)daynight;
    cvar("aw_land_fill")->value=(float)land;cvar("aw_cull")->value=(float)cull;
    make_mask(mask,x0,y0,w,h);
    for(i=0;i<(int)sizeof start;i++)start[i]=(byte)next(256);
    draw(0);
    assert(aw_fog_rows_run==0);
    memcpy(old_pass,screen,sizeof screen);calls=sky_calls;hash=sky_hash;sky_pixel_calls+=calls;
    draw(1);
    if(sky_calls!=calls || sky_hash!=hash){
        fprintf(stderr,"fog rows: the sky pixel's inputs differ: view %d angle %d mask %d fog %d fill %d daynight %d land %d "
            "cull %d: %lu calls (hash %08lx) against %lu (%08lx)\n",view,angle,mask,fogon,fill,daynight,land,cull,sky_calls,
            sky_hash,calls,hash);
        exit(1);
    }
    if(memcmp(screen,old_pass,sizeof screen)){
        for(i=0;i<(int)sizeof screen && screen[i]==old_pass[i];i++);
        fprintf(stderr,"fog rows differ: view %d angle %d mask %d fog %d fill %d daynight %d land %d cull %d: byte %d "
            "(x %d, y %d): %d against %d\n",view,angle,mask,fogon,fill,daynight,land,cull,i,i%SCREEN_PITCH,i/SCREEN_PITCH,
            screen[i],old_pass[i]);
        exit(1);
    }
    frames++;
    if(fill && fogon)assert(aw_fog_rows_run==0);  /* the skyline fill (with colour fog): the loop of 0 */
    if(aw_fog_rows_run>0){rows_frames++;rows_pixels+=aw_fog_rows_run;}
    if(aw_fog_rows_run==0)old_loop_frames++;
    /* the sky's pixels that the pass changed: the day/night sky, or the sea below the horizon */
    for(y=y0;y<y0+h;y++)for(x=x0;x<x0+w;x++)if(depth[y*ZPITCH+x]==AW_SKY_BACKGROUND_DEPTH &&
        old_pass[y*SCREEN_PITCH+x]!=start[y*SCREEN_PITCH+x]){if(R_DayNightFogColours())sky_drawn_daynight++;else sea_drawn++;}
}

int main(void){
    model_t m;cvar_t *rows;int view,angle,mask,setting,hour,cull,expected_rows=0;
    make_tables();
    host_basepal=pal;host_colormap=cmap;vid.colormap=cmap;
    AW_StateReset();AW_FogInit();R_InitDayNight();
    rows=cvar("aw_fog_rows");
    assert(rows && rows->archive && rows->value==1 && !strcmp(rows->string,"1"));
    assert(cvar("aw_fog") && cvar("aw_skyline_fill") && cvar("aw_daynight") && cvar("aw_land_fill") && cvar("aw_cull"));
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(&m);
    sv.active=1;strcpy(sv.name,"vv0001");
    for(hour=0;hour<3;hour++){
        assert(AW_ClockSetTime(hours[hour][0],hours[hour][1]));
        for(view=0;view<(int)(sizeof views/sizeof views[0]);view++)
            for(angle=0;angle<(int)(sizeof angles/sizeof angles[0]);angle++)
                for(mask=0;mask<MASKS;mask++)
                    for(setting=0;setting<16;setting++){
                        int fogon=setting&1,fill=(setting>>1)&1,daynight=(setting>>2)&1,land=(setting>>3)&1;
                        cull=(view+angle+mask)%7==0?7:4;
                        one_frame(view,angle,mask,fogon,fill,daynight,land,cull);
                        if(!(fill && fogon) && (fogon || daynight) && (mask==ALL_SCENERY || mask==RIGHT_END))expected_rows++;
                    }
    }
    /* 1 took its own path in at least every frame whose rows all end in scenery (all scenery, scenery right of the
     * middle) with the fill off and fog or the day/night sky on, and the loop of 0 in others; the sky's two paths drew */
    assert(rows_frames>=expected_rows && rows_pixels>0 && old_loop_frames>0);
    assert(sky_drawn_daynight>0 && sea_drawn>0 && sky_pixel_calls>0);
    printf("fog rows: %d frames the same byte for byte with aw_fog_rows 0 and 1 (%d by rows, %d pixels passed without "
           "the ray; %d by the loop of 0); day/night sky pixels drawn %d, sea pixels %d; %lu sky pixel calls with the "
           "same inputs bit for bit\n",
           frames,rows_frames,rows_pixels,old_loop_frames,sky_drawn_daynight,sea_drawn,sky_pixel_calls);
    return 0;
}
