/* SPDX-License-Identifier: GPL-2.0-or-later
 * Real distant-LAND rasterizer versus an independent ray/plane oracle. */
#include "quakedef.h"
#include "aw_sky.h"
#include "aw_horizon.h"
#include <assert.h>
#include <stdarg.h>
client_state_t cl;
viddef_t vid;refdef_t r_refdef;short *d_pzbuffer;unsigned int d_zwidth;
vec3_t vpn,vright,vup,r_origin;
float xcenter,ycenter,xscale,yscale;
static byte screen[80*60];static short depth[80*60];
static model_t world;static msurface_t surfaces[2];static mplane_t planes[2];
static mvertex_t vertices[8];static medge_t edges[8];static int surfedges[8];
static texture_t texture;static mtexinfo_t texinfo;
static char report[512];
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vsnprintf(report,sizeof report,fmt,ap);va_end(ap);}
#ifdef HORIZON_FOG_TEST
server_t sv;
cvar_t aw_drawdistance={"aw_drawdistance","540",0,0,540};
static cvar_t *horizon_switch,*fog_switch,*skyline_switch,*defaults_switch,*land_fog_switch;
extern void (*aw_chim_far_draw)(byte,int);
static int far_calls,missing_palette;
static void far_probe(byte colour,int distance){assert(colour==173 && distance==540);far_calls++;}
static void (*horizon_migrate)(void);
static float fp_sway;                               /* view.c aw_fp_sway (FP-WEAPON-SWAY-61) */
extern void (*aw_defaults_migrate)(int level);      /* aw_combat.c in the game; here the level it is handed */
static int migrate_level=-1;
static float photo_nofog=1;                         /* aw_photo.c aw_photomode_nofog as an older configuration holds it */
static float magic_fx;                              /* CAST-EGG-SYNC-62: the saved aw_magic_fx (aw_magic.c in the game) */
static void migrate_hook(int level){migrate_level=level;}
extern void (*aw_atmos_migrate)(int level);         /* aw_atmos.c in the game (WEATHER-RAIN-67) */
static int atmos_level=-1;
static void atmos_hook(int level){atmos_level=level;}
static cvar_t *fog_rows_switch;                    /* RENDER-FOG-RAY-SKIP-75: the saved aw_fog_rows */
static byte fog_colours[4096];static int inside;
int AW_Interior(void){return inside;}
void Cvar_RegisterVariable(cvar_t *v){v->value=atof(v->string);if(!strcmp(v->name,"aw_terrain_horizon"))horizon_switch=v;if(!strcmp(v->name,"aw_fog"))fog_switch=v;
    if(!strcmp(v->name,"aw_land_fill"))land_fog_switch=v;
    if(!strcmp(v->name,"aw_fog_rows"))fog_rows_switch=v;
    if(!strcmp(v->name,"aw_skyline_fill"))skyline_switch=v;if(!strcmp(v->name,"aw_horizon_defaults"))defaults_switch=v;
    if(!strcmp(v->name,"aw_drawdistance_auto"))v->value=0;}   /* this fixture draws at its own aw_drawdistance (Auto off) */
void Cvar_SetValue(char *name,float value){
    if(!strcmp(name,"aw_skyline_fill"))skyline_switch->value=value;
    else if(!strcmp(name,"aw_horizon_defaults"))defaults_switch->value=value;
    else if(!strcmp(name,"aw_fp_sway"))fp_sway=value;
    else if(!strcmp(name,"aw_magic_fx"))magic_fx=value;
    else if(!strcmp(name,"aw_photomode_nofog"))photo_nofog=value;
    else if(!strcmp(name,"aw_fog_rows"))fog_rows_switch->value=value;
    else aw_drawdistance.value=value;
}
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_horizon_migrate"))horizon_migrate=fn;}
int Cmd_Argc(void){return 1;}char *Cmd_Argv(int n){return "";}
byte *COM_LoadHunkFile(char *name){return missing_palette?NULL:fog_colours;}
int COM_FOpenFile(char *name,FILE **file){*file=NULL;return -1;}  /* no interior fog table: the cell's own fog stays off */
const byte *R_DayNightFogColours(void){return NULL;}
byte R_DayNightSkyPixel(byte c,float x,float y,float z,int fog){return c;}
#endif
typedef struct {float xmin,xmax,ymin,ymax,a,b,c;} patch_t;
static patch_t patches[2];static int count;
static void scene(const patch_t *p,int n) {
    int i,j;float len;memset(&world,0,sizeof world);memset(surfaces,0,sizeof surfaces);
    memset(&texture,0,sizeof texture);strcpy(texture.name,"g94");texinfo.texture=&texture;
    for(i=0;i<n;i++){
        patches[i]=p[i];planes[i].normal[0]=-p[i].a;planes[i].normal[1]=-p[i].b;planes[i].normal[2]=1;
        len=(float)sqrt(p[i].a*p[i].a+p[i].b*p[i].b+1);
        for(j=0;j<3;j++)planes[i].normal[j]/=len;planes[i].dist=p[i].c/len;
        surfaces[i].plane=&planes[i];surfaces[i].texinfo=&texinfo;
        surfaces[i].firstedge=i*4;surfaces[i].numedges=4;
        for(j=0;j<4;j++){
            float *v=vertices[i*4+j].position;v[0]=(j==0||j==3)?p[i].xmin:p[i].xmax;
            v[1]=j<2?p[i].ymin:p[i].ymax;v[2]=p[i].a*v[0]+p[i].b*v[1]+p[i].c;
            edges[i*4+j].v[0]=i*4+j;edges[i*4+j].v[1]=i*4+(j+1)%4;surfedges[i*4+j]=i*4+j;
        }
    }
    world.type=mod_brush;world.surfaces=surfaces;world.vertexes=vertices;world.edges=edges;world.surfedges=surfedges;
    world.nummodelsurfaces=world.numsurfaces=n;world.numvertexes=world.numedges=world.numsurfedges=n*4;
    cl.worldmodel=&world;count=n;
}
static void reset(void){int i;for(i=0;i<80*60;i++){screen[i]=77;depth[i]=AW_SKY_BACKGROUND_DEPTH;}}
static double reference(int x,int y,int distance) {
    double ray[3],u=(x-xcenter)/xscale,v=(ycenter-y)/yscale,t,denom,best=1e30,wx,wy;int i,j;
    for(j=0;j<3;j++)ray[j]=vpn[j]+u*vright[j]+v*vup[j];
    for(i=0;i<count;i++){
        patch_t *p=&patches[i];denom=ray[2]-p->a*ray[0]-p->b*ray[1];
        if(denom>=-1e-8)continue;
        t=(p->a*r_origin[0]+p->b*r_origin[1]+p->c-r_origin[2])/denom;
        if(t<distance)continue;
        wx=r_origin[0]+ray[0]*t;wy=r_origin[1]+ray[1]*t;
        if(wx>=p->xmin && wx<p->xmax && wy>=p->ymin && wy<p->ymax && t<best)best=t;
    }
    return best;
}
static int compare(int distance) {
    int x,y,index,seen=0,expected;double t;
    reset();AW_HorizonDraw(201,distance);
    for(y=0;y<60;y++)for(x=0;x<80;x++){
        index=y*80+x;
        t=(x>=3&&x<67&&y>=5&&y<53)?reference(x,y,distance):1e30;
        expected=t<1e29;
        if((screen[index]==201)!=expected){fprintf(stderr,"coverage mismatch %d,%d expected%d got%d t%g\n",x,y,expected,screen[index],t);abort();}
        if(expected){seen++;assert(abs(depth[index]-(int)(32768.0/t))<=1);}
        else assert(depth[index]==AW_SKY_BACKGROUND_DEPTH);
    }
    return seen;
}
#ifdef HORIZON_FOG_TEST
/* VIVEC-ARENA-WATER-FALL-32: without the day/night sky (this stub returns
 * NULL), the fog pass paints sky whose ray points below the horizon in the
 * static fog's level 15 (aw_land_fill 1); the sky above stays as it was.
 * The ray as AW_FogDraw steps it: vid centre, step 2 / the longer side. */
static int below_horizon(int i) {
    int x=i%80,y=i/80;float step=2.0f/64;
    if(x<3 || x>=67 || y<5 || y>=53)return 0;
    return vpn[2]+(x-40)*step*vright[2]+(30-y)*step*vup[2]<0;
}
static int sky_kept(int i){return depth[i]==AW_SKY_BACKGROUND_DEPTH && screen[i]==(below_horizon(i)?173:77);}
#endif
int main(void) {
    patch_t plane={210,1200,-780,810,0,0,-81};
    patch_t valley[2]={{210,1200,-810,-73,0,0,-81},{210,1200,93,810,0,0,-81}};
    vec3_t angles={0,0,0};int i,j,n,index,seen;double t;
    vid.width=80;vid.height=60;vid.rowbytes=80;vid.buffer=screen;d_pzbuffer=depth;d_zwidth=80;
    r_refdef.vrect.x=3;r_refdef.vrect.y=5;r_refdef.vrect.width=64;r_refdef.vrect.height=48;
    xcenter=34.5f;ycenter=28.5f;xscale=yscale=32;
    for(i=0;i<5;i++){
        angles[0]=(i-2)*9;angles[1]=(i-2)*7;angles[2]=(i-2)*5;AngleVectors(angles,vpn,vright,vup);
        xscale=32+i*3;yscale=30+i*2;r_origin[0]=19;r_origin[1]=-11;r_origin[2]=7;
        scene(&plane,1);compare(128);compare(540);
        plane.a=.12f;plane.b=-.035f;scene(&plane,1);compare(128);compare(540);plane.a=plane.b=0;
        scene(valley,2);compare(128);compare(540);
    }
    angles[0]=angles[1]=angles[2]=0;AngleVectors(angles,vpn,vright,vup);xscale=yscale=32;
    scene(&plane,1);seen=compare(540);assert(seen>0);
    /* Existing foreground, including water and opaque scenery, must win. */
    for(i=0;i<80*60;i++)if(screen[i]==201){screen[i]=33;depth[i]=300;}
    AW_HorizonDraw(202,540);for(i=0;i<80*60;i++)assert(screen[i]!=202);
    /* Nearer horizon polygons win regardless of submission order. */
    valley[0]=plane;valley[1]=plane;valley[1].c=-89;scene(valley,2);compare(540);
    /* A shared-edge triangle pair must match the unsplit convex polygon. */
    scene(&plane,1);compare(540);
    surfaces[1]=surfaces[0];surfaces[0].numedges=surfaces[1].numedges=3;
    surfaces[1].firstedge=3;world.nummodelsurfaces=world.numsurfaces=2;
    world.numedges=world.numsurfedges=6;
    {const int ids[6]={0,1,2,0,2,3};for(i=0;i<6;i++){
        edges[i].v[0]=ids[i];edges[i].v[1]=ids[(i/3)*3+(i+1)%3];surfedges[i]=i;
    }}
    compare(540);
    /* Material, closure, budget and malformed-geometry gates fail closed. */
    scene(&plane,1);strcpy(texture.name,"*water");reset();AW_HorizonDraw(201,540);
    for(i=0;i<80*60;i++)assert(screen[i]==77);
    strcpy(texture.name,"g94roof");AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    strcpy(texture.name,"g94");planes[0].normal[2]=-1;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);surfaces[0].numedges=65;AW_HorizonDraw(201,540);AW_HorizonReport();assert(strstr(report,"rejected 1"));
    scene(&plane,1);surfedges[0]=-2147483647-1;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);vertices[0].position[0]=NAN;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);world.numedges=-2147483647-1;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);world.numsurfedges=-2147483647-1;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);world.numsurfaces=-2147483647-1;AW_HorizonDraw(201,540);for(i=0;i<80*60;i++)assert(screen[i]==77);
    scene(&plane,1);world.nummodelsurfaces=world.numsurfaces=8193;AW_HorizonDraw(201,540);AW_HorizonReport();assert(strstr(report,"limit 1"));
#ifdef HORIZON_FOG_TEST
    scene(&plane,1);memset(fog_colours,173,sizeof fog_colours);AW_FogInit();assert(horizon_switch && horizon_switch->value==0);
    reset();AW_FogDraw();n=0;for(i=0;i<80*60;i++){assert(sky_kept(i));n+=below_horizon(i);}assert(n>0);
    horizon_switch->value=1;AW_FogDraw();seen=0;for(i=0;i<80*60;i++)if(screen[i]==173 && depth[i]!=AW_SKY_BACKGROUND_DEPTH)seen++;assert(seen>0);
    reset();inside=1;AW_FogDraw();for(i=0;i<80*60;i++)assert(screen[i]==77 && depth[i]==AW_SKY_BACKGROUND_DEPTH);inside=0;
    assert(land_fog_switch && land_fog_switch->value==1 && land_fog_switch->archive);
    fog_switch->value=0;AW_FogDraw();seen=0;for(i=0;i<80*60;i++)if(screen[i]==173 && depth[i]!=AW_SKY_BACKGROUND_DEPTH)seen++;assert(seen>0);
    reset();land_fog_switch->value=0;AW_FogDraw();for(i=0;i<80*60;i++)assert(screen[i]==77 && depth[i]==AW_SKY_BACKGROUND_DEPTH);
    land_fog_switch->value=1;horizon_switch->value=0;aw_chim_far_draw=far_probe;AW_FogDraw();assert(far_calls==1);
    inside=1;AW_FogDraw();assert(far_calls==1);inside=0;
    land_fog_switch->value=0;AW_FogDraw();assert(far_calls==1);
    fog_switch->value=1;AW_FogDraw();assert(far_calls==1);
    land_fog_switch->value=1;AW_FogDraw();assert(far_calls==2);
    missing_palette=1;AW_FogInit();AW_FogDraw();assert(far_calls==2);
    missing_palette=0;AW_FogInit();aw_chim_far_draw=NULL;
    fog_switch->value=1;horizon_switch->value=0;reset();AW_FogDraw();for(i=0;i<80*60;i++)assert(sky_kept(i));
    puts("fog integration: enabled LAND persists with fog off; rollback, missing palette and interiors are guarded");
    /* Horizon draw methods (HORIZON-FLORA-SPRITES-32). One far scenery pixel
     * (fog level 15) above open sky in column 10. Object silhouetting
     * (aw_skyline_fill 1, tested but subpar results, kept) paints the sky below
     * it in the fog colour; the land-outline default (0) leaves the sky (below
     * the horizon it takes the fog colour without the day/night sky). */
    assert(skyline_switch && skyline_switch->value==1 && defaults_switch && defaults_switch->value==0 && horizon_migrate);
    horizon_switch->value=0;
    reset();depth[10*80+10]=30;AW_FogDraw();
    assert(screen[10*80+10]==173);for(j=11;j<53;j++)assert(screen[j*80+10]==173);
    for(j=5;j<53;j++)assert(sky_kept(j*80+11));
    skyline_switch->value=0;reset();depth[10*80+10]=30;AW_FogDraw();
    assert(screen[10*80+10]==173);for(j=11;j<53;j++)assert(sky_kept(j*80+10));
    /* Migration: a saved 1 becomes 0 once; a later explicit 1 is kept. */
    skyline_switch->value=1;magic_fx=0;horizon_migrate();assert(skyline_switch->value==0 && defaults_switch->value==8 && magic_fx==1);
    skyline_switch->value=1;horizon_migrate();assert(skyline_switch->value==1);
    /* BEST-ATTACK-OPTION-62: the defaults level 2 hands a level-1 configuration to the combat options once */
    aw_defaults_migrate=migrate_hook;defaults_switch->value=1;skyline_switch->value=1;horizon_migrate();
    assert(skyline_switch->value==1 && defaults_switch->value==8 && migrate_level==1);
    migrate_level=-1;horizon_migrate();assert(migrate_level==-1);aw_defaults_migrate=NULL;
    /* CAST-EGG-SYNC-62: a level-2 configuration saved with the cast look off gets it on once; a later 0 stays */
    defaults_switch->value=2;magic_fx=0;skyline_switch->value=1;horizon_migrate();
    assert(magic_fx==1 && defaults_switch->value==8 && skyline_switch->value==1);
    magic_fx=0;horizon_migrate();assert(magic_fx==0);
    /* WEATHER-RAIN-67: a level-3 configuration (the falling weather off by default when it was saved) is handed to the
     * falling weather once (aw_atmos.c turns it on); the levels before 3 keep their own steps untouched */
    aw_atmos_migrate=atmos_hook;defaults_switch->value=3;magic_fx=0;atmos_level=-1;horizon_migrate();
    assert(atmos_level==3 && defaults_switch->value==8 && magic_fx==0);
    atmos_level=-1;horizon_migrate();assert(atmos_level==-1);
    /* RENDER-FOG-RAY-SKIP-75: a level-4 configuration (the fog pass by rows off by default when v0.0.75-dev12 saved it)
     * gets it on once, and nothing else of the earlier levels runs again; a later 0 stays */
    assert(fog_rows_switch && !strcmp(fog_rows_switch->string,"1"));
    defaults_switch->value=4;fog_rows_switch->value=0;magic_fx=0;skyline_switch->value=1;horizon_migrate();
    assert(fog_rows_switch->value==1 && defaults_switch->value==8 && magic_fx==0 && skyline_switch->value==1 && atmos_level==-1);
    fog_rows_switch->value=0;horizon_migrate();assert(fog_rows_switch->value==0);
    fog_rows_switch->value=1;aw_atmos_migrate=NULL;
    /* BEST-ATTACK-OPTION-62 (level 6, v0.0.78): a level-5 configuration is handed to the combat options once (best
     * attack off again) and nothing of the earlier levels runs again */
    aw_defaults_migrate=migrate_hook;defaults_switch->value=5;migrate_level=-1;magic_fx=0;fog_rows_switch->value=0;
    horizon_migrate();assert(migrate_level==5 && defaults_switch->value==8 && magic_fx==0 && fog_rows_switch->value==0);
    migrate_level=-1;horizon_migrate();assert(migrate_level==-1);
    fog_rows_switch->value=1;aw_defaults_migrate=NULL;
    /* level 7 (FP-WEAPON-SWAY-61): a configuration saved while the sway was the default takes the still hands once, the
     * other settings as they were; a sway chosen after that stays */
    defaults_switch->value=6;fp_sway=1;magic_fx=0;skyline_switch->value=1;fog_rows_switch->value=0;horizon_migrate();
    assert(fp_sway==2 && defaults_switch->value==8 && magic_fx==0 && skyline_switch->value==1 && fog_rows_switch->value==0);
    fp_sway=1;horizon_migrate();assert(fp_sway==1);
    fog_rows_switch->value=1;
    /* PHOTO-MODE-FOG-ON-79 (level 8): a level-7 configuration, saved while photo mode switched the fog off, keeps the fog
     * from now on, its sway and the rest as they were; the old way chosen after that stays */
    defaults_switch->value=7;photo_nofog=1;fp_sway=1;magic_fx=0;skyline_switch->value=1;fog_rows_switch->value=0;horizon_migrate();
    assert(photo_nofog==0 && defaults_switch->value==8 && fp_sway==1 && magic_fx==0 && skyline_switch->value==1 && fog_rows_switch->value==0);
    photo_nofog=1;horizon_migrate();assert(photo_nofog==1 && defaults_switch->value==8);
    fog_rows_switch->value=1;
    puts("horizon methods: land outline (default) keeps the sky; object silhouetting still fills below far scenery; migration once");
#endif
    puts("resident LAND: 30 independent ray/plane camera cases; valleys, depth, water/material, closure and bounds gates passed");
    return 0;
}
