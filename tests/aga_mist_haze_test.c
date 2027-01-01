/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The mist statics of tombs and caves as the game draws them (MIST-STATIC-WHITE-SCREEN-79): the real aw_efx_world.c,
 * aw_efx_rules.c, aw_efx_draw.c and r_light.c over a room of one light, in a 320 x 152 view with a grey palette (a
 * colour's index is its brightness). The room is a CHIM room as the game ships every one with a mist static: no light
 * grid and no lightmaps, its light the level of each placement (ChimRoom_RefLight). Prints what a frame shows, a line
 * a case; tests/test_mist_haze.py judges it, so the same file measures any engine source. The frames are the builder's
 * kind (tools/effect_kinds.py plume_picture): a cover dithered with the 4 x 4 ordered matrix in the particles' colour,
 * the sizes those of the two models' own bakes. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_efx.h"
#include <assert.h>
#include <stdarg.h>

/* ---- the engine round the two modules ---- */
client_state_t cl;client_static_t cls;server_t sv;
lightstyle_t cl_lightstyle[MAX_LIGHTSTYLES];dlight_t cl_dlights[MAX_DLIGHTS];entity_t cl_entities[MAX_EDICTS],*currententity;
refdef_t r_refdef;int r_framecount=10,d_lightstylevalue[256],host_framecount;double realtime;
char com_token[1024];byte *host_basepal;const byte *d_nightshade;
vec3_t r_origin,vpn,r_pright,r_pup,r_ppn;float xcenter,ycenter,xscaleshrink,yscaleshrink;
pixel_t *d_viewbuffer;int screenwidth,d_vrectx,d_vrecty;short *d_pzbuffer;unsigned int d_zwidth;
void (*aw_efx_draw)(void);
cvar_t aw_torch_strength={"aw_torch_strength","1",true,false,1};
cvar_t aw_guard_torch_radius={"aw_guard_torch_radius","1",true,false,1};
extern cvar_t aw_actor_light_grid;
int R_SkyExterior(void){return 0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_SourceToWorld(const char *map,const float *in,float *out){(void)map;VectorCopy(in,out);return 1;}
int AW_WorldToSource(const char *map,const float *in,float *out){(void)map;VectorCopy(in,out);return 1;}
int AW_UIColor(int r,int g,int b){return (r*30+g*59+b*11+50)/100;}            /* the grey palette's nearest */
void *AW_TryMalloc(size_t n){return malloc(n);}
static int levels[8];static unsigned long lookups;    /* a placement's light level by its reference, 100 and up */
int ChimRoom_RefLight(unsigned reference);
int ChimRoom_RefLight(unsigned reference)
{
    lookups++;
    return reference>=100 && reference<108?levels[reference-100]:0;
}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
double Sys_FloatTime(void){return 0;}
void Con_DPrintf(char *format,...){}
void Sys_Error(char *format,...){fprintf(stderr,"Unexpected engine error: %s\n",format);abort();}
static unsigned long visited,written;
void Con_Printf(char *format,...)
{
    char text[1024];const char *at;va_list a;
    va_start(a,format);vsnprintf(text,sizeof text,format,a);va_end(a);
    at=strstr(text," hidden, ");
    if(at && sscanf(at," hidden, %lu pixels visited and %lu written a frame",&visited,&written)!=2)assert(0);
}
static byte hunk[8192];static int hunk_used;
void *Hunk_AllocName(int size,char *name)
{
    void *p=hunk+hunk_used;(void)name;assert(hunk_used+size<=(int)sizeof hunk);memset(p,0,size);hunk_used+=(size+7)&~7;
    return p;
}
char *COM_Parse(char *data)
{
    int len=0,c;com_token[0]=0;if(!data)return NULL;
    while((c=*data)<=' '){if(!c)return NULL;data++;}
    if(c=='"'){data++;for(;;){c=*data++;if(c=='"'||!c){com_token[len]=0;return data;}com_token[len++]=c;}}
    if(c=='{'||c=='}'){com_token[0]=c;com_token[1]=0;return data+1;}
    do{com_token[len++]=c;data++;c=*data;}while(c>32 && c!='{' && c!='}');
    com_token[len]=0;return data;
}

/* ---- the designs: a row each, 4 frames a plume ---- */
#define GREY 198
typedef struct {int kind,look,variant,w,h,width,height,centre,frames;} row_t;
static const row_t rows[]={
    {AW_EFX_MIST,AW_EFX_PLUME,0,48,40,300,250,60,4},          /* a waterfall's mist */
    {AW_EFX_MIST,AW_EFX_PLUME,1,53,33,391,246,103,4},         /* furn_mist256 */
    {AW_EFX_MIST,AW_EFX_PLUME,2,57,19,742,252,103,4},         /* furn_mist512 */
    {AW_EFX_SPRAY,AW_EFX_PLUME,0,40,48,120,144,60,4},         /* a fountain's spray */
    {AW_EFX_SPRAY,AW_EFX_PLUME,1,24,32,60,80,30,4},           /* a censer */
    {AW_EFX_STEAM,AW_EFX_PUFFS,0,16,16,60,60,0,4},
    {AW_EFX_SMOKE,AW_EFX_PUFFS,0,16,16,80,80,0,4},
    {AW_EFX_BUBBLES,AW_EFX_RISING,0,6,6,8,8,0,1},
    {AW_EFX_SPARKLE,AW_EFX_PLUME,0,10,48,30,144,70,4}};
#define ROWS ((int)(sizeof rows/sizeof rows[0]))
static unsigned char dat[AW_EFX_HEAD+ROWS*AW_EFX_DESIGN],spr[65536];static long spr_size;
static void put16(unsigned char *p,int v){p[0]=(unsigned char)(v&255);p[1]=(unsigned char)((v>>8)&255);}
static void put32(unsigned char *p,long v){put16(p,(int)(v&65535));put16(p+2,(int)((v>>16)&65535));}
static void designs(void)
{
    static const int bayer[4][4]={{0,8,2,10},{12,4,14,6},{3,11,1,9},{15,7,13,5}};
    int i,f,x,y,frames=0;unsigned char *r,*p;
    memset(dat,0,sizeof dat);memset(spr,0,sizeof spr);spr_size=AW_EFX_IDSP_HEAD;
    for(i=0;i<ROWS;i++){
        const row_t *d=&rows[i];
        r=dat+AW_EFX_HEAD+i*AW_EFX_DESIGN;
        r[0]=(unsigned char)d->kind;r[1]=(unsigned char)d->look;r[2]=(unsigned char)frames;r[3]=(unsigned char)d->frames;
        r[4]=5;r[5]=(unsigned char)(d->look==AW_EFX_RISING?10:d->look==AW_EFX_PUFFS?3:1);r[6]=r[7]=r[8]=GREY;
        put16(r+10,d->width);put16(r+12,d->height);put16(r+18,d->centre);put16(r+20,200);put16(r+22,2000);
        r[28]=127;r[29]=(unsigned char)d->variant;put16(r+30,50);
        for(f=0;f<d->frames;f++){
            p=spr+spr_size;put32(p+12,d->w);put32(p+16,d->h);p+=AW_EFX_IDSP_FRAME;
            for(y=0;y<d->h;y++)for(x=0;x<d->w;x++){
                /* the cover: full in the middle, a third at the sides' middles, some of it moving from frame to frame */
                float u=(2*x+1.0f)/d->w-1,v=(2*y+1.0f)/d->h-1,cover=0.72f*(1-0.6f*u*u)*(1-0.6f*v*v);
                cover+=0.08f*(((x/8+y/8+f)&3)-1.5f);
                p[y*d->w+x]=(unsigned char)(cover>(bayer[y&3][x&3]+0.5f)/16?GREY:AW_EFX_HOLE);
            }
            spr_size+=AW_EFX_IDSP_FRAME+d->w*d->h;frames++;
        }
    }
    memcpy(dat,AW_EFX_MAGIC,4);put16(dat+4,AW_EFX_VERSION);put16(dat+6,ROWS);put16(dat+8,frames);put32(dat+12,spr_size);
    memcpy(spr,"IDSP",4);put32(spr+4,1);put32(spr+24,frames);
}
int COM_FOpenFile(char *name,FILE **f)
{
    const void *data=!strcmp(name,AW_EFX_PATH)?dat:!strcmp(name,AW_EFX_FRAMES_PATH)?spr:NULL;
    long size=data==dat?(long)sizeof dat:spr_size;
    if(!data || !(*f=tmpfile())){*f=NULL;return -1;}
    fwrite(data,1,(size_t)size,*f);rewind(*f);
    return (int)size;
}

/* ---- the room and the view ---- */
#define W 320
#define H 152
static byte pixels[W*H],before[W*H],palette[768],changed[W*H];static short depth[W*H];
static char text[4096];static model_t room[2];static int rooms;
/* a CHIM room of the placement levels LEVELS, its rows the lines EFFECTS */
static void chim_room(const char *effects)
{
    model_t *m=&room[rooms++&1];
    sprintf(text,"{\n\"classname\" \"worldspawn\"\n\"_chim_room\" \"mist\"\n}\n%s",effects);
    memset(m,0,sizeof *m);m->entities=text;cl.worldmodel=m;hunk_used=0;R_LightGridNewMap();
}
/* a compiled room whose grid's light is LOW at x 0 to 64 and HIGH past x 128 */
static void grid_room(int low,int high,const char *effects)
{
    model_t *m=&room[rooms++&1];
    sprintf(text,"{\n\"classname\" \"worldspawn\"\n\"_aw_lightgrid\" \"64 3 2 2 0 -2048 -2048\"\n\"_aw_lightgrid0\" "
            "\"%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x\"\n}\n%s",low,low,high,low,low,high,low,low,high,low,low,high,
            effects);
    memset(m,0,sizeof *m);m->entities=text;cl.worldmodel=m;hunk_used=0;R_LightGridNewMap();
}
static char *effect(char *at,int kind,int variant,int reference,float x,float y,float z)
{
    return at+sprintf(at,"{\n\"classname\" \"aw_efx\"\n\"aw_ref\" \"%d\"\n\"origin\" \"%g %g %g\"\n\"_aw_efx\" \"%d 1 0 1 %d\"\n}\n",
                      reference,x,y,z,kind,variant);
}
/* one frame over a floor of BACK; the pixels it changed */
static long frame(int back)
{
    long n=0;int i;
    memset(pixels,back,sizeof pixels);memcpy(before,pixels,sizeof before);
    aw_efx_draw();
    for(i=0;i<W*H;i++){changed[i]=pixels[i]!=before[i];n+=changed[i];}
    host_framecount++;realtime+=1.0/30;
    return n;
}
/* the frames until every see-through colour is built */
static int settle(int back)
{
    int i,first=-1;
    for(i=0;i<100;i++)if(frame(back) && first<0)first=i;
    AW_EfxWorldStatus();
    return first;
}
/* the share of set pixels in the box X0..X1, Y0..Y1 (exclusive) */
static double share(int x0,int y0,int x1,int y1)
{
    long n=0;int x,y;
    for(y=y0;y<y1;y++)for(x=x0;x<x1;x++)n+=changed[y*W+x];
    return (double)n/((double)(x1-x0)*(y1-y0));
}
/* one mist static Z ahead in the light LIGHT: what a frame of it shows, over the plume's 40 cycles */
static void mist(const char *name,int variant,float z,int light,int wall)
{
    char effects[512];const row_t *d=&rows[variant];
    int back,first,i,x,y,x0,x1,y0,y1,mx,my,high=0,blocks=0,pairs=0,diagonal=0,stays=0,both=0;long n=0,dots=0;
    double bright=0,inner=0,outer=0,all=0;static byte last[W*H];
    float hw=d->width*0.25f*160/z/2,hh=hw*d->h/d->w;
    /* the floor: a wall texture's mean brightness 80 in the room's light, the darkest row 0.15 */
    back=80*(light<38?38:light)/255;
    effect(effects,AW_EFX_MIST,variant,100,z,0,-d->centre*0.25f);levels[0]=light;chim_room(effects);
    for(i=0;i<W*H;i++)depth[i]=(short)(wall?0x7fff:0);
    first=settle(back);
    x0=(int)(W/2-hw);x1=(int)(W/2+hw+.5f);y0=(int)(H/2-hh);y1=(int)(H/2+hh+.5f);
    if(x0<0)x0=0;
    if(x1>W)x1=W;
    if(y0<0)y0=0;
    if(y1>H)y1=H;
    mx=(x1-x0)/8;my=(y1-y0)/8;
    for(i=0;i<40;i++){
        n+=frame(back);
        for(y=y0;y<y1;y++)for(x=x0;x<x1;x++)if(changed[y*W+x]){
            dots++;bright+=pixels[y*W+x];if(pixels[y*W+x]>high)high=pixels[y*W+x];
            if(x+1<x1 && y+1<y1){pairs++;diagonal+=changed[(y+1)*W+x+1];blocks+=changed[(y+1)*W+x] && changed[y*W+x+1];}
        }
        for(y=0;y<W*H;y++)if(last[y] && i){both++;stays+=changed[y];}
        memcpy(last,changed,sizeof last);
        all+=share(x0,y0,x1,y1);inner+=share(x0+3*mx,y0+3*my,x1-3*mx,y1-3*my);
        outer+=(share(x0,y0,x0+mx,y1)+share(x1-mx,y0,x1,y1)+share(x0,y0,x1,y0+my)+share(x0,y1-my,x1,y1))/4;
    }
    AW_EfxWorldStatus();
    assert(!n || dots==n);                                  /* nothing outside the plume's square */
    printf("%s light=%d back=%d first=%d area=%d visited=%lu written=%lu mean=%.1f high=%d share=%.4f inner=%.4f outer=%.4f "
           "diagonal=%.4f blocks=%.4f stays=%.4f\n",name,light,back,first,(x1-x0)*(y1-y0),visited,written,
           dots?bright/dots:0.0,high,all/40,inner/40,outer/40,pairs?(double)diagonal/pairs:0.0,
           pairs?(double)blocks/pairs:0.0,both?(double)stays/both:0.0);
}
static unsigned long fnv;
static void hash(const byte *p,int n){while(n--)fnv=((fnv^*p++)*16777619UL)&0xffffffffUL;}
/* a design that is no haze: every pixel of 120 frames at three depths, as a checksum */
static void control(int kind,int variant)
{
    static const float at[3]={120,300,900};char effects[512];int i,k,x;long n=0;
    fnv=2166136261UL;
    for(k=0;k<3;k++){
        effect(effects,kind,variant,0,at[k],12,-20);chim_room(effects);realtime=3+k;
        for(i=0;i<120;i++){
            memset(depth,0,sizeof depth);
            for(x=0;x<W;x+=3)depth[(i%H)*W+x]=0x7fff;           /* a near surface over some of it */
            n+=frame(12+k*30);hash(pixels,W*H);
        }
    }
    printf("control %s %d %08lx %ld\n",AW_EfxKindName(kind),variant,fnv,n);
}
/* a dark and a lit mist side by side in one room, each in its own light: in a CHIM room by their placements' levels
 * (GRID 0), in a compiled one by its grid at their places (GRID 1); the view looks along +y, the grid runs along x */
static void two_places(const char *name,int grid)
{
    char effects[1024],*p=effects;int i,x,y;double sum[2]={0,0};long n[2]={0,0};
    p=effect(p,AW_EFX_MIST,1,grid?0:101,40,180,-25);effect(p,AW_EFX_MIST,1,grid?0:102,190,180,-25);
    memset(depth,0,sizeof depth);levels[1]=20;levels[2]=220;
    if(grid)grid_room(20,220,effects);else chim_room(effects);
    r_origin[0]=115;vpn[0]=r_ppn[0]=0;vpn[1]=r_ppn[1]=1;r_pright[0]=160;r_pright[1]=0;
    settle(12);lookups=0;
    for(i=0;i<40;i++){
        frame(12);
        for(y=0;y<H;y++)for(x=0;x<W;x++)if(changed[y*W+x]){sum[x>=W/2]+=pixels[y*W+x];n[x>=W/2]++;}
    }
    r_origin[0]=0;vpn[0]=r_ppn[0]=1;vpn[1]=r_ppn[1]=0;r_pright[0]=0;r_pright[1]=-160;
    printf("%s dark=%.1f lit=%.1f lookups=%lu\n",name,n[0]?sum[0]/n[0]:0.0,n[1]?sum[1]/n[1]:0.0,lookups);
}
int main(void)
{
    int i;
    for(i=0;i<256;i++)palette[3*i]=palette[3*i+1]=palette[3*i+2]=(byte)i;
    host_basepal=palette;cls.state=ca_connected;aw_actor_light_grid.value=1;
    d_viewbuffer=(pixel_t *)pixels;screenwidth=W;d_pzbuffer=depth;d_zwidth=W;
    r_refdef.vrectright=W;r_refdef.vrectbottom=H;
    vpn[0]=r_ppn[0]=1;r_pright[1]=-160;r_pup[2]=160;xcenter=W/2;ycenter=H/2;xscaleshrink=yscaleshrink=160;
    designs();AW_EfxWorldInit();
    mist("near256",1,130,20,0);mist("mid256",1,300,20,0);mist("far256",1,900,20,0);
    mist("near512",2,200,20,0);mist("far512",2,900,20,0);
    mist("lit256",1,130,220,0);mist("lit512",2,200,220,0);
    mist("huge256",1,40,20,0);
    mist("wall256",1,130,20,1);
    two_places("places",0);two_places("grid",1);
    for(i=0;i<ROWS;i++)if(rows[i].kind!=AW_EFX_MIST || !rows[i].variant)control(rows[i].kind,rows[i].variant);
    puts("mist haze: measured");
    return 0;
}
