/* SPDX-License-Identifier: GPL-2.0-or-later
 * Palette sets per area (PALETTE-PER-AREA-72, engine/aga/src/aw_palset.c): the real switch, the real sky and fog
 * tables (r_sky.c, aw_fog.c) and the real fog pass over a frame.
 *
 * The shared set is a palette like the scene's (warm browns, the fog grey, cream, black) with its colormap and fog table
 * made as tools/prepare_quake.py makes them. Set 1 is a whole set equal to it (Solstheim's today: the shared palette with
 * the ice ramp, which the shared palette holds); set 2 a set of light tables only (Akulakhan's Chamber's kind: the
 * texels stay on the shared palette, the shown palette carries 16 dark reds where the shared one has browns, its
 * colormap maps the shared colours into it, flag 1 the red tint's floor); set 4 a whole set with set 2's palette. Checked:
 *  - a switch to a set equal to the shared one, and switching off, change no byte of the frame (the sky tile, the fog
 *    pass's pixels, the sky's fog table, the warm and tint light tables, the interior fog ramp, the three tables) and
 *    rebuild nothing;
 *  - a set with another palette rebuilds every table, and coming back gives the boot frame byte for byte;
 *  - a set of light tables only takes the texels' colours from the shared palette (its warm table differs from set 4's
 *    only at the 16 entries the palettes do not share), its fog ramp from the shown one, and its flag keeps the red
 *    tint's floor where the room's own flag does not; switched off, the chamber draws as a plain room;
 *  - the room's set is byte 21 of its AWF2 row (an AWF1 table: none), the exterior's the worldspawn's "_chim_palette";
 *  - a set file that is missing, of another index, of another format, short or with an unknown flag shows the shared
 *    set, read once per map;
 *  - aw_palette_sets is saved, default 1; the status line names the set, its kind and the bytes read. */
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
void AW_PaletteSetInit(void);
extern const unsigned char *r_texel_palette;extern int r_palette_flags;
static int flushes;void D_FlushCaches(void){flushes++;}
void R_SetSkyFrame(void);
void R_GenSkyTile(void *);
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
static int inside;
int AW_Interior(void){return sv.active && inside;}
static char console[4096];
void Con_Printf(char *fmt,...){va_list a;size_t n=strlen(console);va_start(a,fmt);vsnprintf(console+n,sizeof console-n,fmt,a);va_end(a);}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);exit(1);}
#define MAX_CVARS 192
static cvar_t *cvars[MAX_CVARS];static int ncvars;
static cvar_t *cvar(const char *name){int i;for(i=0;i<ncvars;i++)if(!strcmp(cvars[i]->name,name))return cvars[i];return NULL;}
void Cvar_RegisterVariable(cvar_t *c){assert(ncvars<MAX_CVARS);c->value=atof(c->string);cvars[ncvars++]=c;if(!strcmp(c->name,"aw_drawdistance_auto"))c->value=0;}
void Cvar_SetValue(char *name,float value){cvar_t *c=cvar(name);if(c)c->value=value;else if(!strcmp(name,"aw_drawdistance"))aw_drawdistance.value=value;}
void Cvar_Set(char *name,char *value){cvar_t *c=cvar(name);if(c)c->value=atof(value);}
static void (*status_command)(void);
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_palette_set_status"))status_command=fn;}
int Cmd_Argc(void){return 1;}char *Cmd_Argv(int n){(void)n;return "";}

/* the shared set and the sets of the image */
#define SET_BYTES (16+768+16384+4096)
static byte shared_pal[768],shared_cmap[16384],shared_fog[4096],red_pal[768],red_cmap[16384],red_fog[4096],
    own_cmap[16384],own_fog[4096];
static byte live_pal[768],live_cmap[16384],live_fog[4096];
static int ramp_entry(int i){return i>=40 && i<56;}
static void make_palettes(void){
    int i,k;
    for(i=0;i<224;i++){int v=12+i;shared_pal[3*i]=(byte)v;shared_pal[3*i+1]=(byte)(v*23/25);shared_pal[3*i+2]=(byte)(v*37/50);}
    for(i=224;i<254;i++){shared_pal[3*i]=102;shared_pal[3*i+1]=119;shared_pal[3*i+2]=136;}
    shared_pal[3*254]=238;shared_pal[3*254+1]=221;shared_pal[3*254+2]=170;shared_pal[3*255]=shared_pal[3*255+1]=shared_pal[3*255+2]=0;
    shared_pal[3*10]=shared_pal[3*10+1]=shared_pal[3*10+2]=100;               /* the grey texel */
    memcpy(red_pal,shared_pal,768);
    for(k=0;k<16;k++){red_pal[3*(40+k)]=(byte)(24+10*k);red_pal[3*(40+k)+1]=(byte)(2+k/4);red_pal[3*(40+k)+2]=(byte)(3+k/4);}
}
static int nearest(const byte *pal,int r,int g,int b){
    int k,best=0,d,bd=0x7fffffff;
    for(k=0;k<256;k++){d=(r-pal[3*k])*(r-pal[3*k])+(g-pal[3*k+1])*(g-pal[3*k+1])+(b-pal[3*k+2])*(b-pal[3*k+2]);if(d<bd){bd=d;best=k;}}
    return best;
}
/* tools/prepare_quake.py colormap_bytes, with the texel's colour from TEXEL and the nearest entry of SHOWN */
static void make_colormap(const byte *texel,const byte *shown,byte *out){
    int row,i;float b;
    for(row=0;row<64;row++){b=1-row/63.0f;if(b<.15f)b=.15f;
        for(i=0;i<256;i++)out[row*256+i]=(byte)nearest(shown,(int)(texel[3*i]*b),(int)(texel[3*i+1]*b),(int)(texel[3*i+2]*b));}
}
/* tools/prepare_quake.py's fog table: each shown colour toward the fog grey in 16 levels, the nearest shown entry */
static void make_fog(const byte *shown,byte *out){
    int level,i;float f;
    for(level=0;level<16;level++){f=level/15.0f;
        for(i=0;i<256;i++)out[level*256+i]=(byte)nearest(shown,(int)(shown[3*i]*(1-f)+102*f+.5f),
            (int)(shown[3*i+1]*(1-f)+119*f+.5f),(int)(shown[3*i+2]*(1-f)+136*f+.5f));}
}
static int set_opens[10],shared_opens;
static FILE *bytes_file(const byte *data,int size){FILE *f=tmpfile();assert(f && fwrite(data,1,size,f)==(size_t)size);rewind(f);return f;}
/* gfx/palsetNNN.aps: "APS1", the index, the kind, the flags, 9 bytes 0; the palette, the colormap, the fog table */
static int set_file(int index,FILE **file){
    static byte raw[SET_BYTES];const byte *pal=shared_pal,*cmap=shared_cmap,*fog=shared_fog;int size=SET_BYTES,kind=1,flags=0;
    *file=NULL;
    if(index<1 || index>8 || index==6)return -1;                       /* not in the image */
    set_opens[index]++;
    if(index==2){pal=red_pal;cmap=red_cmap;fog=red_fog;kind=2;flags=1;}
    if(index==4){pal=red_pal;cmap=own_cmap;fog=own_fog;}
    memset(raw,0,16);memcpy(raw,"APS1",4);raw[4]=(byte)index;raw[5]=(byte)kind;raw[6]=(byte)flags;
    if(index==3)raw[3]='X';                                            /* not a set */
    if(index==5)raw[4]=6;                                              /* another set's file */
    if(index==7)size--;                                                /* short */
    if(index==8)raw[6]=2;                                              /* a flag this engine does not know */
    memcpy(raw+16,pal,768);memcpy(raw+16+768,cmap,16384);memcpy(raw+16+768+16384,fog,4096);
    *file=bytes_file(raw,size);return size;
}
/* world/interior-fog.awf as tools/prepare_world_ui.interior_fog writes it, sorted by map name: AWF2 rows with byte 21
 * the room's set (the chamber's own flag byte 0: its floor comes from its set), or an older world's AWF1 rows */
static int fog_table_format=2;
static int fog_table(FILE **file){
    static const struct{const char *map;int set;}rows[]={{"badroom",3},{"chamber",2},{"flagroom",8},{"lostroom",9},
        {"mismatch",5},{"plainroom",0},{"set4room",4},{"shortroom",7}};
    byte raw[8+8*24];int i,n=(int)(sizeof rows/sizeof rows[0]),stride=fog_table_format==2?24:20,size=8+n*stride;
    memset(raw,0,sizeof raw);memcpy(raw,fog_table_format==2?"AWF2":"AWF1",4);raw[4]=(byte)n;
    for(i=0;i<n;i++){
        byte *row=raw+8+i*stride;
        strcpy((char *)row,rows[i].map);row[16]=47;row[17]=1;row[18]=2;row[19]=255;
        if(stride==24)row[21]=(byte)rows[i].set;
    }
    *file=bytes_file(raw,size);return size;
}
int COM_FOpenFile(char *path,FILE **file){
    int i;*file=NULL;
    if(!strncmp(path,"gfx/palset",10) && strlen(path)==17 && !strcmp(path+13,".aps"))return set_file(atoi(path+10),file);
    if(!strcmp(path,"gfx/palette.lmp")){shared_opens++;*file=bytes_file(shared_pal,768);return 768;}
    if(!strcmp(path,"gfx/colormap.lmp")){shared_opens++;*file=bytes_file(shared_cmap,16384);return 16384;}
    if(!strcmp(path,"gfx/fog.lmp")){shared_opens++;*file=bytes_file(shared_fog,4096);return 4096;}
    if(!strcmp(path,"world/interior-fog.awf"))return fog_table(file);
    if(!strncmp(path,"world/",6) || !strcmp(path,AW_NIGHT_SKY_PATH))return -1;
    if(strcmp(path,AW_SHARED_SKY_PATH)){fprintf(stderr,"unexpected file %s\n",path);exit(1);}
    *file=tmpfile();assert(*file);
    for(i=0;i<AW_SHARED_SKY_BYTES;i++)fputc((i%256)<128?0:200,*file);
    rewind(*file);return AW_SHARED_SKY_BYTES;
}
byte *COM_LoadHunkFile(char *path){assert(!strcmp(path,"gfx/fog.lmp"));return live_fog;}

/* one frame: the sky setup (the set's check first), the sky tile, the fog pass over a screen, every table drawn with */
#define W 32
#define H 4
static byte screen[W*H],tile[128*128];static short depth[W*H];
typedef struct{byte pal[768],cmap[16384],fog[4096],warm[16384],red[16384],cool[16384],ramp[4096],skyfog[4096],
    tile[128*128],pixels[W*H];}shot_t;
static shot_t boot,room,chamber,set4,now;
static void frame(shot_t *out){
    int i;const unsigned char *t;
    R_SetSkyFrame();R_GenSkyTile(tile);
    for(i=0;i<W*H;i++){screen[i]=(byte)(i*37+11);depth[i]=(short)(i<W?AW_SKY_BACKGROUND_DEPTH:(i%W)*900+1);}
    vid.buffer=screen;vid.rowbytes=W;vid.width=W;vid.height=H;r_refdef.vrect.x=r_refdef.vrect.y=0;
    r_refdef.vrect.width=W;r_refdef.vrect.height=H;d_pzbuffer=depth;d_zwidth=W;AW_FogDraw();
    memset(out,0,sizeof *out);
    memcpy(out->pal,host_basepal,768);memcpy(out->cmap,host_colormap,16384);memcpy(out->fog,live_fog,4096);
    assert(r_warm_colormap && r_tint_colormap[2] && r_tint_colormap[6]);
    memcpy(out->warm,r_warm_colormap,16384);memcpy(out->red,r_tint_colormap[2],16384);memcpy(out->cool,r_tint_colormap[6],16384);
    t=R_InteriorFogColours(47,1,2);assert(t);memcpy(out->ramp,t,4096);
    if((t=R_DayNightFogColours()))memcpy(out->skyfog,t,4096);
    memcpy(out->tile,tile,sizeof tile);memcpy(out->pixels,screen,sizeof screen);
}
static int same(const shot_t *a,const shot_t *b){return !memcmp(a,b,sizeof *a);}
static void map(const char *name,const char *entities){strcpy(sv.name,name);aw_palette_map_begin(entities);}
static const char *status(void){console[0]=0;status_command();return console;}
#define WORLD "{\"classname\" \"worldspawn\" \"_chim_world\" \"chim\"}"
#define KEYED(n) "{\"classname\" \"worldspawn\" \"_chim_world\" \"chimsol\" \"_chim_palette\" \"" n "\"}"

int main(void){
    model_t m;cvar_t *sets,*floor;int serial,flushed,opened,i,k,differs;
    static const struct{const char *entities;int wanted;}keys[]={
        {KEYED("1"),1},{KEYED("0"),0},{KEYED("256"),0},{KEYED("1x"),0},{KEYED(""),0},{KEYED("255"),255},
        {"{\"_chim_palette\" \"7\" \"classname\" \"worldspawn\"}",7},
        {"{\"classname\" \"worldspawn\"}\n{\"classname\" \"info_null\" \"_chim_palette\" \"1\"}",0},{WORLD,0}};
    static const struct{const char *room;int set;}bad[]={{"badroom",3},{"mismatch",5},{"shortroom",7},{"flagroom",8},
        {"lostroom",9}};
    make_palettes();
    make_colormap(shared_pal,shared_pal,shared_cmap);make_fog(shared_pal,shared_fog);
    make_colormap(shared_pal,red_pal,red_cmap);make_fog(red_pal,red_fog);
    make_colormap(red_pal,red_pal,own_cmap);make_fog(red_pal,own_fog);
    memcpy(live_pal,shared_pal,768);memcpy(live_cmap,shared_cmap,16384);memcpy(live_fog,shared_fog,4096);
    host_basepal=live_pal;host_colormap=live_cmap;vid.colormap=live_cmap;
    AW_StateReset();AW_FogInit();R_InitDayNight();AW_PaletteSetInit();
    sets=cvar("aw_palette_sets");floor=cvar("aw_red_tint_floor");
    assert(sets && sets->archive && sets->value==1 && !strcmp(sets->string,"1") && status_command && aw_palette_map_begin);
    assert(floor && floor->value==70 && cvar("aw_fog") && cvar("aw_fog")->value==1 && cvar("aw_land_fill"));
    cvar("aw_land_fill")->value=0;

    /* Vvardenfell at dusk: the boot frame, the same on the next frame */
    memset(&m,0,sizeof m);m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(&m);
    assert(AW_ClockSetTime(18,40));sv.active=1;inside=0;map("vv0001",WORLD);
    r_tint_wanted=(1<<2)|(1<<6);frame(&boot);frame(&now);assert(same(&now,&boot) && R_DayNightFogColours());
    assert(strstr(status(),"Palette set: 0 (the shared set), asked for 0, switching on") && !r_texel_palette);

    /* a whole set equal to the shared one (Solstheim's today): read once, nothing rebuilt, every byte the same */
    serial=v_palette_serial;flushed=flushes;opened=set_opens[1];
    map("sl0001",KEYED("1"));frame(&now);frame(&now);
    assert(same(&now,&boot) && v_palette_serial==serial && flushes==flushed && set_opens[1]==opened+1);
    assert(strstr(status(),"Palette set: 1 (a whole set), asked for 1") && strstr(console,"21264 bytes read"));
    /* switched off (aw_palette_sets 0): the shared set, read again, the same bytes; on again: the set, read again */
    opened=shared_opens;sets->value=0;frame(&now);
    assert(same(&now,&boot) && shared_opens==opened+3 && flushes==flushed && v_palette_serial==serial);
    assert(strstr(status(),"Palette set: 0 (the shared set), asked for 0, switching off") && strstr(console,"21248 bytes read"));
    opened=set_opens[1];sets->value=1;frame(&now);
    assert(same(&now,&boot) && set_opens[1]==opened+1 && flushes==flushed && strstr(status(),"Palette set: 1 "));

    /* a whole set with another palette: every table rebuilt from it; back on Vvardenfell, the boot frame byte for byte */
    map("sl0002",KEYED("4"));frame(&now);
    assert(!same(&now,&boot) && !memcmp(live_pal,red_pal,768) && !memcmp(live_cmap,own_cmap,16384) &&
           !memcmp(live_fog,own_fog,4096) && v_palette_serial==serial+1 && flushes>flushed && !r_texel_palette);
    assert(memcmp(now.warm,boot.warm,16384) && memcmp(now.skyfog,boot.skyfog,4096));
    map("vv0001",WORLD);frame(&now);
    assert(same(&now,&boot) && v_palette_serial==serial+2 && strstr(status(),"Palette set: 0 (the shared set)"));

    /* the worldspawn key: 1..255 only, in the worldspawn only, for the map that named it */
    for(i=0;i<(int)(sizeof keys/sizeof keys[0]);i++){
        char want[32];map("sl0003",keys[i].entities);frame(&now);snprintf(want,sizeof want,"asked for %d,",keys[i].wanted);
        if(!strstr(status(),want)){fprintf(stderr,"key case %d: %s",i,console);return 1;}
    }
    map("sl0003",KEYED("1"));frame(&now);assert(strstr(status(),"asked for 1,"));
    strcpy(sv.name,"vv0002");frame(&now);assert(strstr(status(),"asked for 0,") && same(&now,&boot));   /* no map begin */

    /* a room without a set: its frame, the same on the next frame */
    inside=1;m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"interior\"}";R_SetSkyBackground(&m);
    map("plainroom",WORLD);frame(&room);frame(&now);assert(same(&now,&room) && !memcmp(room.pal,shared_pal,768));

    /* Akulakhan's Chamber's kind: light tables only. The set's palette shows, its colormap maps the shared texels into it,
     * the texels' colours stay the shared ones (held while it shows), its fog ramp is built in the shown palette */
    serial=v_palette_serial;map("chamber",WORLD);frame(&chamber);
    assert(!memcmp(live_pal,red_pal,768) && !memcmp(live_cmap,red_cmap,16384) && !memcmp(live_fog,red_fog,4096));
    assert(r_texel_palette && !memcmp(r_texel_palette,shared_pal,768) && r_palette_flags==1 && v_palette_serial==serial+1);
    assert(strstr(status(),"Palette set: 2 (light tables only), asked for 2") && strstr(console,"Flags 1") &&
           strstr(console,"texel palette held (768 bytes)") && strstr(console,"22032 bytes read"));
    /* the floor from the set's flag (the room's own flag is 0): aw_red_tint_floor 0 gives another red table */
    floor->value=0;frame(&now);assert(memcmp(now.red,chamber.red,16384));
    floor->value=70;frame(&now);assert(same(&now,&chamber));
    /* set 4 shows the same palette with its own texels: no floor (no flag), the same fog table and fog ramp, and a warm
     * table that differs from the chamber's only at the 16 entries the two palettes do not share */
    map("set4room",WORLD);frame(&set4);
    assert(!memcmp(live_pal,red_pal,768) && !memcmp(live_cmap,own_cmap,16384) && !r_texel_palette && r_palette_flags==0);
    assert(!memcmp(set4.ramp,chamber.ramp,4096) && !memcmp(set4.fog,chamber.fog,4096));
    floor->value=0;frame(&now);assert(!memcmp(now.red,set4.red,16384));floor->value=70;frame(&now);assert(same(&now,&set4));
    for(differs=0,k=0;k<64*256;k++)if(set4.warm[k]!=chamber.warm[k]){assert(ramp_entry(k&255));differs++;}
    assert(differs>0);
    /* back to a plain room: the shared set, the room's frame byte for byte, no texel palette held */
    map("plainroom",WORLD);frame(&now);assert(same(&now,&room) && !r_texel_palette && r_palette_flags==0);
    /* switched off in the chamber: the shared set, drawn as the plain room (no floor, the shared tables); on again: the
     * chamber's frame byte for byte */
    sets->value=0;map("chamber",WORLD);frame(&now);assert(same(&now,&room) && !r_texel_palette);
    sets->value=1;frame(&now);assert(same(&now,&chamber) && r_texel_palette && strstr(status(),"Palette set: 2 "));

    /* sets that cannot show: the shared set, the file read once per map, read again after the next map begins */
    for(i=0;i<(int)(sizeof bad/sizeof bad[0]);i++){
        int set=bad[i].set,tried=set==9?0:1;char line[64];
        opened=set_opens[set];map(bad[i].room,WORLD);frame(&now);frame(&now);frame(&now);
        assert(same(&now,&room) && !r_texel_palette && r_palette_flags==0 && set_opens[set]==opened+tried);
        snprintf(line,sizeof line,"Set %d could not be read",set);
        if(!strstr(status(),line)){fprintf(stderr,"bad set %d: %s",set,console);return 1;}
        map(bad[i].room,WORLD);frame(&now);assert(set_opens[set]==opened+2*tried && same(&now,&room));
    }

    /* an older world's AWF1 table: no room has a set */
    fog_table_format=1;map("plainroom",WORLD);frame(&now);map("chamber",WORLD);frame(&now);
    assert(same(&now,&room) && strstr(status(),"asked for 0,"));fog_table_format=2;

    /* outdoors again: the boot frame */
    inside=0;m.entities="{\"classname\" \"worldspawn\" \"_aw_sky_mode\" \"exterior\"}";R_SetSkyBackground(&m);
    map("vv0001",WORLD);frame(&now);assert(same(&now,&boot));
    printf("palette sets: an equal set and switching off change no byte; another palette and back restore every byte; "
           "light tables only keep the shared texels, the shown fog ramp and the set's floor (%d warm entries differ); "
           "unreadable sets show the shared set\n",differs);
    return 0;
}
