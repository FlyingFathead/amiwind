/* SPDX-License-Identifier: GPL-2.0-or-later
 * Palette fog applied to the rendered viewport using the inverse-depth buffer.
 * 4 KiB colour table baked on the host; 32 KiB depth table rebuilt on setting changes.
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_maps.h"
#include "aw_town.h"
#include "aw_sky.h"
#include "aw_horizon.h"
#include "aw_rcount.h"
#include "aw_world.h"
extern short *d_pzbuffer;
extern unsigned int d_zwidth;
extern cvar_t aw_drawdistance;
extern vec3_t modelorg;
extern float xcenter,ycenter,xscale,yscale;
static cvar_t aw_fog={"aw_fog","1",true};
/* Fog in large rooms (LARGE-ROOM-FOG-SETTING-64; INTERIOR-FAR-BLANK-MANOR-56): 1 (default, saved) the rooms of
 * world/large-rooms.txt fade into their fog at the draw distance and draw nothing past it; 0 they draw as small rooms
 * (no fog, the indoor cut of AW_CullBegin). Options > Video > Fog in large rooms; aw_fog 0 turns every fog off as before. */
static cvar_t aw_fog_large_rooms={"aw_fog_large_rooms","1",true};
/* The indoor fog distance (LARGE-ROOM-FOG-SETTING-64), local units 100..4096, saved: where a large room's fog is full
 * and its drawing stops; aw_drawdistance stays the outdoor one. Default 300, the shared value before, until measured.
 * Options > Video > Fog distance indoors. */
static cvar_t aw_fog_distance_interior={"aw_fog_distance_interior","300",true};
/* A large room's floor from the console (HEART-CHAMBER-FPS-NO-FOG-75; dbg fog room floor; saved), to choose the floor in
 * play without a new image: -1 (the default; any value under 0) the floor of world/large-rooms.txt, as before; 0 (or
 * under 100, as the file reads a floor) no floor: the indoor distance alone, as in every other large room; 100..4096
 * that floor in place of the file's, never past the room's cap. Only a room with a floor of its own in the file takes it
 * (today Akulakhan's Chamber); every other large room is untouched. Read at each AW_LargeRoomDistance (AW_CullBegin and
 * the fog pass, once a view each), so a change shows at the next frame; at the default it costs one compare there. */
static cvar_t aw_fog_room_floor={"aw_fog_room_floor","-1",true};
/* A large room's fog ramp (HEART-CHAMBER-FPS-NO-FOG-75; dbg fog room density; saved): 0 (the default) the exterior
 * profile, from 44 % of the room's distance to full at it, as before; 1 the original's rule with the room's own fog
 * density (OpenMW apps/openmw/mwrender/fogmanager.cpp, read, not copied, as the small rooms below): linear from the
 * distance x (255 - density) / 255 to full at the distance. Akulakhan's Chamber (density 255) is then fogged from the
 * eye. A large room without a fog row of its own (the grey) keeps the profile. The fog ends at the distance either
 * way, so the far tests and the draw distance are the same; only the pixels nearer than it change. The depth table is
 * rebuilt when the setting or the room's density changes (its key holds both); at 0 it costs one compare a frame. */
static cvar_t aw_fog_room_density={"aw_fog_room_density","0",true};
/* Land Fill Independence v1: disabling colour fog must not disable an
 * enabled geometric LAND pass. 0 disables LAND fill for a measured A/B. */
static cvar_t aw_land_fill={"aw_land_fill","1",true};
/* Source candidate: retain classic rendering until target cost/visual acceptance. */
static cvar_t aw_terrain_horizon={"aw_terrain_horizon","0",true};
/* Skyline fill: in each column, sky below far scenery (fog level at least
 * SKYLINE_LEVEL) is a hole left by the far cut-off and takes the full fog
 * colour, so a short fog distance leaves a fogged skyline, not cut-outs.
 * Alternative horizon method ("object silhouetting"): experimental and buggy
 * (sprites need their shapes from the alpha channel); tested but subpar
 * results; kept for future improvement. The game config (config/game.cfg)
 * selects 0, the land-outline horizon (HORIZON-FLORA-SPRITES-32). */
static cvar_t aw_skyline_fill={"aw_skyline_fill","1",true};
/* Fog rows (RENDER-FOG-RAY-SKIP-75; the pass's cost: RENDER-FOG-PASS-COST-33, 150-210 ms a frame on a slow 68040):
 * the exterior pass steps a view ray across every pixel (three float adds), but only sky pixels read it. 1: each row's
 * run of scenery at its right end, past the row's last sky pixel, is fogged from its depth and colour alone, with no
 * ray steps; the pixels left of it take the loop of 0 unchanged, so every ray a sky pixel reads is the same sum of the
 * same steps and every pixel the same byte (tests/aga_fog_rows_test.c compares both over every path of the pass). The
 * skyline fill (aw_skyline_fill 1) marks columns from fogged scenery for the rows below, so with it on the loop of 0
 * runs whatever this says. 1 is the default since v0.0.75-dev13 (the same picture side by side in play); 0: the loop as
 * it was. Saved; Options > Video > Fog pass, dbg fog rows.
 * aw_fog_rows_run: the pixels of the last frame passed without the ray. */
static cvar_t aw_fog_rows={"aw_fog_rows","1",true};
int aw_fog_rows_run;
/* Sky haze (FOG-SKY-UNFOGGED-57): with a short draw distance the scenery reaches the full fog colour a few dozen
 * metres away while the sky stayed raw clouds, so fogged buildings stood as flat shapes with clouds between them.
 * OpenMW blends the sky into the fog colour (apps/openmw/mwrender/sky.cpp and the fog shaders: the sky takes the
 * fog towards the horizon, more as the fog comes nearer); here the whole sky takes one fog level of the same colour
 * colour the scenery fogs to, by the draw distance: none at SKY_HAZE_CLEAR and beyond (the HORSTATOR APPROVED
 * horizon as before), rising linearly to SKY_HAZE_FULL at SKY_HAZE_THICK and nearer. NO per-pixel work (the fog
 * pass costs 150-210 ms a frame on a slow 68040, RENDER-FOG-PASS-COST-33): r_sky.c folds the level into the sky's
 * own colour tables once, when the level or the sky phase changes (R_SkyHaze), and the pass reads them as before.
 * Exteriors only; aw_sky_haze 0 = the sky as before (DON'T DELETE ANY METHOD). */
static cvar_t aw_sky_haze={"aw_sky_haze","1",true};
#define SKY_HAZE_CLEAR 540
#define SKY_HAZE_THICK 260   /* 2026-10-30: 200 -> 260, level 9 -> 11 at the default 300: the cloud patch still showed */
#define SKY_HAZE_FULL 13
static int AW_SkyHazeLevel(int distance) {
    if(distance>=SKY_HAZE_CLEAR)return 0;
    if(distance<=SKY_HAZE_THICK)return SKY_HAZE_FULL;
    return (SKY_HAZE_CLEAR-distance)*SKY_HAZE_FULL/(SKY_HAZE_CLEAR-SKY_HAZE_THICK);
}
int AW_DrawDistance(void);
int AW_SkyHazeNow(void);
/* The level for the sky tables now (r_sky.c): 0 indoors, with colour fog or aw_sky_haze off. */
int AW_SkyHazeNow(void) {
    if(!aw_fog.value || aw_sky_haze.value<=0 || !sv.active || AW_Interior())return 0;
    return AW_SkyHazeLevel(AW_DrawDistance());
}
/* Once per saved configuration, after config.cfg (quake.rc), as aw_gallery_migrate:
 * a save from before the land-outline default (v0.0.31, dev builds) still holds
 * aw_skyline_fill 1. Later explicit choices stay effective.
 * aw_horizon_defaults is the saved configuration's defaults level: 1 the land outline (v0.0.31), 2 (v0.0.63,
 * BEST-ATTACK-OPTION-62) "Always use best attack" on (aw_defaults_migrate, aw_combat.c), 3 (v0.0.66, CAST-EGG-SYNC-62)
 * the cast look on: a configuration saved while the look was off by default holds aw_magic_fx 0, which no menu set.
 * 4 (v0.0.73, WEATHER-RAIN-67) the falling weather on (aw_atmos_migrate, aw_atmos.c): a configuration saved while it was
 * off by default holds aw_atmos 2, which no menu set; its smoke bit stays as it was.
 * 5 (v0.0.75, RENDER-FOG-RAY-SKIP-75) the fog pass by rows on: a configuration saved by v0.0.75-dev12 while it was off by
 * default holds aw_fog_rows 0.
 * 6 (v0.0.78, BEST-ATTACK-OPTION-62) "Always use best attack" off, the original's default again (aw_defaults_migrate,
 * aw_combat.c): a configuration saved while it was on by default holds aw_combat_best_attack 1.
 * 7 (v0.0.78, FP-WEAPON-SWAY-61) the first-person hands still, Morrowind stiff (view.c aw_fp_sway 2): a configuration
 * saved while the sway was the default holds aw_fp_sway 1.
 * 8 (v0.0.79, PHOTO-MODE-FOG-ON-79) photo mode keeps the fog (aw_photo.c aw_photomode_nofog 0): a configuration saved
 * while photo mode switched it off holds 1. Each level runs once. */
#define DEFAULTS_LEVEL 8
static cvar_t aw_horizon_defaults={"aw_horizon_defaults","0",true};
void (*aw_defaults_migrate)(int level);
void (*aw_atmos_migrate)(int level);
static void horizon_migrate(void) {
    int level=(int)aw_horizon_defaults.value;
    /* The Auto box (REGIONAL-DRAW-DISTANCE-68): a config.cfg saved before it keeps the player's own value when that was
     * not the old default 300 (Auto off with it); one at 300, and a fresh install, start on Auto. */
    if((int)aw_drawdistance.value!=300 && AW_DrawDistanceAuto() && AW_ConfigWithout("aw_drawdistance_auto"))
        AW_SetDrawDistance((int)aw_drawdistance.value);
    if(level>=DEFAULTS_LEVEL)return;
    if(level<1)Cvar_SetValue("aw_skyline_fill",0);
    if(level<3)Cvar_SetValue("aw_magic_fx",1);
    if(aw_defaults_migrate)aw_defaults_migrate(level);
    if(level<4 && aw_atmos_migrate)aw_atmos_migrate(level);   /* WEATHER-RAIN-67: the falling weather on */
    if(level<5)Cvar_SetValue("aw_fog_rows",1);                /* RENDER-FOG-RAY-SKIP-75: the fog pass by rows */
    if(level<7)Cvar_SetValue("aw_fp_sway",2);                 /* FP-WEAPON-SWAY-61: the hands still */
    if(level<8)Cvar_SetValue("aw_photomode_nofog",0);         /* PHOTO-MODE-FOG-ON-79: photo mode keeps the fog */
    Cvar_SetValue("aw_horizon_defaults",DEFAULTS_LEVEL);
}
#define SKYLINE_LEVEL 12
#define SKYLINE_MAX 1600
static byte skyline[SKYLINE_MAX];
static byte *colours;
static byte depths[32768];
static int old_distance;
static cvar_t aw_cull;
/* Location fog (aw_fog_location.c) shortens the distance in listed places;
 * NULL until that module is initialised. */
int (*aw_fog_location_hook)(int);
/* CHIM (chim_world.c): on a CHIM map, the farthest its world's visibility
 * data reaches (the builder's draw distance + hysteresis); 0 or NULL on any
 * other map. */
int (*aw_chim_view_reach)(void);
/* CHIM (chim/chim_far.c): the frame's far terrain beyond the fog plane, in the
 * full fog colour, after the fog pass; NULL on legacy data. */
void (*aw_chim_far_draw)(byte colour,int distance);
/* What the watch compares of the location fog (aw_fog_location.c): its switch and, while a place is matched, the
 * daylight its day/night blend follows; NULL until that module is initialised. */
int (*aw_fog_location_key)(void);
/* The draw distance (REGIONAL-DRAW-DISTANCE-68): ONE owner and ONE number, because two values written from several
 * places race each other (the maintainer, 2026-11-22). `effective` is written only by draw_update(); the renderer, the
 * CHIM ring, the sky haze and the menu read it through AW_DrawDistance(), which does no work:
 *   requested = aw_drawdistance_auto ? the region's default (world/region-draw.txt; the universal 300 elsewhere)
 *                                    : the player's own value aw_drawdistance (100..4096)
 *   effective = the location fog (aw_fog_location.c: it only shortens) of min(requested, the map's limit)
 * a pure function of the inputs at that moment, so the order of the events cannot change the result. It runs only on
 * events: a map arrival (AW_DrawDistanceArrive, aw_scene.c: New Game, a load, a door, a crossing; before the CHIM
 * ring is primed), a setting (AW_SetDrawDistance: the player's value and Auto off, from the menu, dbg fog distance N,
 * the view-distance cycle and a camera mark; AW_SetDrawDistanceAuto) and the watch (AW_DrawDistanceWatch, once per
 * rendered view), which only compares the view's cell, the map, the settings and the location fog's key: no rule, no
 * table walk and no file read per frame (tests/aga_drawdist_test.c counts). Nothing new is saved with the game: the
 * result follows from the position (in the save) and the settings (config.cfg). A walk across a region border eases
 * the region's default over about a second; an arrival or a jump applies it at once (a load).
 * Auto (Options > Video > Fog distance auto, saved, on by default): each region's own default, 300 most places. */
static cvar_t aw_drawdistance_auto={"aw_drawdistance_auto","1",true};
/* The table's "trial" rows (config/region-draw-distance.json: Solstheim's 540 until the maintainer's yes on the Pi
 * numbers) apply only with this on (saved, off by default; dbg fog region trial). */
static cvar_t aw_fog_region_trial={"aw_fog_region_trial","0",true};
#define DRAW_UNIVERSAL 300       /* the universal default: tools/build_aga.py DEFAULT_FOG_DISTANCE, the table's universal */
#define REGION_ROWS 16
#define REGION_DRAW_PATH "world/region-draw.txt"
#define EASE_STEPS 10
#define EASE_SECONDS 1.0
#define NO_CELL 0x7fffffff
typedef struct {short index,distance;char trial;} region_draw_t;
static region_draw_t region_rows[REGION_ROWS];
static int region_count=-1;      /* -1: not read yet (read once, at the first cell with a region) */
static int effective=DRAW_UNIVERSAL,asked=DRAW_UNIVERSAL,eased=DRAW_UNIVERSAL,ease_to=DRAW_UNIVERSAL,ease_step,rearm;
static double ease_next;
static struct {int x,y,active,key;float manual,automatic,trial;char map[MAX_QPATH];} seen;
/* Why the effective distance differs from the requested one, for the command. */
static const char *limit_reason;
/* "index distance state id" rows in the image's region catalogue order (tools/region_draw.py); # comments and the
 * universal line are skipped (the universal is DRAW_UNIVERSAL). */
static void region_table_read(void) {
    FILE *f=NULL;char line[96];const char *p;int index,distance;
    region_count=0;
    if(COM_FOpenFile(REGION_DRAW_PATH,&f)<0 || !f)return;
    while(fgets(line,sizeof line,f) && region_count<REGION_ROWS){
        if(line[0]<'0' || line[0]>'9')continue;
        index=atoi(line);if(!(p=strchr(line,' ')))continue;
        distance=atoi(++p);if(!(p=strchr(p,' ')))continue;
        if(index>1023 || distance<100 || distance>4096)continue;
        region_rows[region_count].index=(short)index;region_rows[region_count].distance=(short)distance;
        region_rows[region_count++].trial=p[1]=='t';
    }
    fclose(f);
}
/* The region's default: its row (a trial row only with aw_fog_region_trial on), else the universal one; a cell without
 * a region takes the universal one too (never "the last region": that would depend on the way taken). */
static int region_default(int region) {
    int i;
    if(region<0)return DRAW_UNIVERSAL;
    if(region_count<0)region_table_read();
    for(i=0;i<region_count;i++)
        if(region_rows[i].index==region && (!region_rows[i].trial || aw_fog_region_trial.value>0))return region_rows[i].distance;
    return DRAW_UNIVERSAL;
}
/* The original-world cell of POINT (map coordinates) and, when REGION is given, its region's catalogue index. */
static void cell_at(const float *point,int *x,int *y,int *region) {
    float source[3];
    *x=*y=NO_CELL;if(region)*region=-1;
    if(!sv.active || !point || !AW_WorldToSource(sv.name,point,source))return;
    *x=(int)floor(source[0]/8192.0);*y=(int)floor(source[1]/8192.0);
    if(region)*region=AW_RegionIndexAt(source);
}
/* The rule, the only writer of `effective`. SNAP: the region's default applies at once (an arrival, a jump, a
 * setting); otherwise a changed default eases there in EASE_STEPS steps (AW_DrawDistanceWatch). */
static void draw_update(const float *point,int snap) {
    int d,x,y,region,target,reach=aw_chim_view_reach?aw_chim_view_reach():0,town=sv.active?AW_TownFind(sv.name):-1;
    int limit=reach>0?reach:town>=0?AW_Town(town)->draw_distance:540;float want;
    cell_at(point,&x,&y,&region);
    target=region_default(region);
    if(snap){eased=ease_to=target;ease_step=0;}
    else if(target!=ease_to){         /* the first step at once, the rest from the watch */
        ease_to=target;ease_step=(target-eased+(target>eased?EASE_STEPS-1:1-EASE_STEPS))/EASE_STEPS;   /* <= 10 steps */
        eased+=ease_step;if(ease_step>0?eased>ease_to:eased<ease_to)eased=ease_to;
        ease_next=cl.time+EASE_SECONDS/EASE_STEPS;
    }
    want=aw_drawdistance_auto.value?(float)eased:aw_drawdistance.value;
    /* A legacy exterior's converted overlap is certified for its town table
     * range (540 for every converted town and the open world): its region
     * maps hold their neighbours that far. A CHIM map has no such cap: the
     * chunk ring follows the view distance, and the only limit is how far
     * its world's visibility data reaches. Other scenes keep the requested
     * distance up to Quake's coordinate range. */
    limit_reason=NULL;
    asked=!(want>=100)?100:want>4096?4096:(int)want;
    if(sv.active && (reach>0 || town>=0 || AW_TerrainId(sv.name)>=0) && want>limit){
        d=limit;
        limit_reason=reach>0?"this CHIM world's visibility data (the draw distance + hysteresis it was built with)":
            "this exterior's region maps (the town table's range)";
    }
    else if(!(want>=100))d=100;
    else if(want>4096){d=4096;limit_reason="Quake's coordinate range";}
    else d=(int)want;
    effective=aw_fog_location_hook?aw_fog_location_hook(d):d;
    seen.x=x;seen.y=y;seen.active=sv.active;seen.key=aw_fog_location_key?aw_fog_location_key():0;
    seen.manual=aw_drawdistance.value;seen.automatic=aw_drawdistance_auto.value;seen.trial=aw_fog_region_trial.value;
    Q_strcpy_bounded(seen.map,sv.name,sizeof seen.map);
}
int AW_DrawDistance(void) {return effective;}
/* Once per rendered view (AW_CullBegin): compares only; the rule runs when something it reads has changed, or for the
 * next step of an ease. */
void AW_DrawDistanceWatch(void) {
    int x,y,key=aw_fog_location_key?aw_fog_location_key():0,step=0;
    if(rearm){rearm=0;draw_update(r_refdef.vieworg,1);return;}   /* the first view after an arrival: from the view itself */
    cell_at(r_refdef.vieworg,&x,&y,NULL);
    if(eased!=ease_to && (cl.time>=ease_next || ease_next-cl.time>EASE_SECONDS)){
        eased+=ease_step;if(ease_step>0?eased>ease_to:eased<ease_to)eased=ease_to;
        ease_next=cl.time+EASE_SECONDS/EASE_STEPS;step=1;
    }
    if(!step && x==seen.x && y==seen.y && key==seen.key && (int)sv.active==seen.active && aw_drawdistance.value==seen.manual &&
       aw_drawdistance_auto.value==seen.automatic && aw_fog_region_trial.value==seen.trial && !strncmp(seen.map,sv.name,sizeof seen.map-1))return;
    /* a step to the next cell eases; a map change, a jump or a cell off the world applies at once */
    draw_update(r_refdef.vieworg,!!strncmp(seen.map,sv.name,sizeof seen.map-1) || x==NO_CELL || seen.x==NO_CELL ||
                x-seen.x>1 || seen.x-x>1 || y-seen.y>1 || seen.y-y>1);
}
/* A map arrival (aw_scene.c AW_SceneSpawn: New Game, a load, a door, a crossing), with the arrival point, before the
 * CHIM ring is primed at it; the first rendered view then reads its own place once more (the view is stale here). */
void AW_DrawDistanceArrive(const float *origin) {
    draw_update(origin?origin:r_refdef.vieworg,1);rearm=1;
}
/* The player's own value (Options slider, dbg fog distance N, the view-distance cycle, a camera mark): it applies
 * everywhere, so Auto goes off. */
void AW_SetDrawDistance(int value) {
    if(value<100)value=100;
    if(value>4096)value=4096;
    if(aw_drawdistance_auto.value)Cvar_SetValue("aw_drawdistance_auto",0);
    Cvar_SetValue("aw_drawdistance",value);
    draw_update(r_refdef.vieworg,1);
}
int AW_DrawDistanceAuto(void) {return aw_drawdistance_auto.value!=0;}
/* The Auto box. Unchecking starts the player's value at the region's default here, so nothing jumps. */
void AW_SetDrawDistanceAuto(int on) {
    if(!on && aw_drawdistance_auto.value)Cvar_SetValue("aw_drawdistance",(float)ease_to);
    if(!on != !aw_drawdistance_auto.value)Cvar_SetValue("aw_drawdistance_auto",on?1:0);
    draw_update(r_refdef.vieworg,1);
}
/* Said, never silent: what limits the distance here when it is not the
 * requested one. */
static void distance_report(void) {
    if(effective!=asked)
        Con_Printf("Here: %ld local units, limited by %s.\n",(long)effective,limit_reason?limit_reason:"location fog");
}
static void distance_command(void) {
    char *s;int value=0;
    if(Cmd_Argc()==2 && !strcmp(Cmd_Argv(1),"auto"))AW_SetDrawDistanceAuto(1);
    else if(Cmd_Argc()!=1)goto set;
    if(aw_drawdistance_auto.value)
        Con_Printf("Fog/draw distance: auto, %ld local units for this region%s (your own value %ld; default 300).\n",
                   (long)asked,aw_fog_region_trial.value>0?", trial rows on":"",(long)aw_drawdistance.value);
    else Con_Printf("Fog/draw distance: %ld local units (default 300).\n",(long)aw_drawdistance.value);
    distance_report();return;
set:
    if(Cmd_Argc()!=2)goto invalid;
    s=Cmd_Argv(1);if(!*s)goto invalid;
    while(*s){if(*s<'0'||*s>'9')goto invalid;value=value*10+*s++-'0';if(value>4096)goto invalid;}
    if(value<100)goto invalid;
    AW_SetDrawDistance(value);
    Con_Printf("Fog/draw distance: %ld local units = %ld source units.\n",(long)value,(long)value*4);
    distance_report();
    if(AW_Interior())Con_Printf("Exterior setting; indoor visibility is unchanged.\n");
    return;
invalid:
    Con_Printf("Usage: dbg fog distance 100..4096 or auto (default auto)\n");
}
static void cycle_distance(void) {
    int value=aw_drawdistance.value<300?300:aw_drawdistance.value<540?540:aw_drawdistance.value<1000?1000:300;
    AW_SetDrawDistance(value);
    Con_Printf("View distance: %ld (effective %ld).\n",(long)value,(long)AW_DrawDistance());
}
void AW_FogInit(void) { Cvar_RegisterVariable(&aw_land_fill);Cvar_RegisterVariable(&aw_terrain_horizon);Cvar_RegisterVariable(&aw_skyline_fill);Cvar_RegisterVariable(&aw_sky_haze);Cvar_RegisterVariable(&aw_horizon_defaults);Cmd_AddCommand("aw_horizon_migrate",horizon_migrate);Cmd_AddCommand("aw_horizon_stats",AW_HorizonReport);Cvar_RegisterVariable(&aw_fog);Cvar_RegisterVariable(&aw_fog_large_rooms);Cvar_RegisterVariable(&aw_fog_distance_interior);Cvar_RegisterVariable(&aw_fog_room_floor);Cvar_RegisterVariable(&aw_fog_room_density);Cvar_RegisterVariable(&aw_cull);Cmd_AddCommand("aw_fog_distance",distance_command);Cmd_AddCommand("aw_viewdistance_cycle",cycle_distance);colours=COM_LoadHunkFile("gfx/fog.lmp");
    Cvar_RegisterVariable(&aw_drawdistance_auto);Cvar_RegisterVariable(&aw_fog_region_trial);Cvar_RegisterVariable(&aw_fog_rows);
    draw_update(NULL,1); }
/* The fog table in use (gfx/fog.lmp, 16 x 256): a palette set (aw_palset.c, PALETTE-PER-AREA-72) reads its own into
 * this same buffer, so the fog pass and every ramp built from it follow the set without a second table. */
unsigned char *AW_FogColourTable(void);
unsigned char *AW_FogColourTable(void) { return colours; }
/* Fill inverse-depth bands with 15 integer divisions, not 32767 floating-point
 * divisions on each live adjustment. Same 40%-to-100% linear fog profile. */
void AW_FogDepths(byte *table,int distance) {
    int level,first=1,last;
    if(distance<100)distance=100;
    if(distance>4096)distance=4096;
    memset(table,0,32768);table[0]=15;
    for(level=15;level>=1;level--){
        last=819200/(distance*(10+level));if(last>32767)last=32767;
        if(last>=first){memset(table+first,level,last-first+1);first=last+1;}
    }
}
/* The weather's fog depth (v0.0.68, SOL-WEATHER-SKY-SNOW-68; aw_weather.h AW_WeatherFogScale): the same profile with its
 * span (56 % of the distance at Clear, AW_FogDepths) scaled by SCALE/256, still ending at the distance; a span past the
 * distance starts the fog before the eye, so the nearest ground is already fogged (a blizzard: about level 8 of 15).
 * SCALE 256 is AW_FogDepths itself, byte for byte. */
void AW_FogDepthsScaled(byte *table,int distance,int scale) {
    int level,first=1,last;long span,start,t;
    if(scale==256 || scale<=0){AW_FogDepths(table,distance);return;}
    if(scale>2048)scale=2048;
    if(distance<100)distance=100;
    if(distance>4096)distance=4096;
    span=(long)distance*14*scale/(25L*256);if(span<16)span=16;
    start=distance-span;
    memset(table,0,32768);table[0]=15;
    for(level=15;level>=1;level--){
        t=start+span*(level-1)/14;                 /* level LEVEL from this depth on (AW_FogDepths: distance*(10+level)/25) */
        if(t<=1){memset(table+first,level,32768-first);break;}   /* nearer than the eye: this level to the end */
        last=(int)(32768L/t);if(last>32767)last=32767;
        if(last>=first){memset(table+first,level,last-first+1);first=last+1;}
    }
}
/* Interior fog (INTERIOR-FOG-UNUSED-51): every interior cell's AMBI fog colour
 * and density (world/interior-fog.awf, tools/prepare_world_ui.interior_fog,
 * one 20-byte row per foggy room, sorted by map name). Rule from OpenMW file
 * apps/openmw/mwrender/fogmanager.cpp (read, not copied; its default, distant
 * fog off): linear fog from the viewing distance x (1 - density) to the viewing
 * distance, none at density 0; the viewing distance is OpenMW's default 7,168
 * original units (1,792 local). The row is read once per room from disk (no
 * table in memory); the colour ramp (r_sky.c) and the depth table are rebuilt
 * only when the room's fog differs. aw_fog 1 (default): exterior and interior
 * fog; 2: exterior fog only (interiors as before); 0: none.
 * AWF2 (v0.0.72, RED-TINT-FLOOR-ALL-ROOMS-72): 24-byte rows, the AWF1 row and
 * the room's own record: byte 20 the room's flags, byte 21 the room's palette
 * set, bytes 22-23 reserved. Flag 1 (bit 0) = the red placement tint keeps its
 * floor in this room (AW_RoomRedTintFloor; the rooms are listed in
 * config/red-tint-floor-rooms.json, never named here). Byte 21
 * (PALETTE-PER-AREA-72) = the palette set this room shows, 0 the shared one
 * (AW_RoomPaletteSet, aw_palset.c; the sets are config/palette-sets.json,
 * written by tools/palette_sets.py at the image stage). Flag bits 1-7 and
 * bytes 22-23 are reserved and written 0 in this format (the builder's reader
 * refuses anything else). The engine reads bit 0 and byte 21 only. A flagged
 * room or one with a set has a row at density 0 too (no fog). An AWF1 table (an
 * older world) still reads, flags 0, set 0. */
#define INTERIOR_FOG_PATH "world/interior-fog.awf"
#define INTERIOR_FOG_ROW 20
#define INTERIOR_FOG_ROW2 24
#define INTERIOR_FLAG_RED_FLOOR 1
#define INTERIOR_FOG_VIEW 1792
static char interior_fog_map[16];
static int interior_fog_loaded,interior_fog_found,interior_fog_rgb[3],interior_fog_density,interior_fog_flags,
    interior_fog_set,interior_depth_key=-1;
static void interior_fog_load(void) {
    FILE *f=NULL;unsigned char row[INTERIOR_FOG_ROW2],head[8];long count,i;int size,stride;
    if(interior_fog_loaded && !strncmp(interior_fog_map,sv.name,sizeof interior_fog_map))return;
    Q_strcpy_bounded(interior_fog_map,sv.name,sizeof interior_fog_map);
    interior_fog_loaded=1;interior_fog_found=0;interior_fog_flags=0;interior_fog_set=0;
    size=COM_FOpenFile(INTERIOR_FOG_PATH,&f);
    if(!f)return;
    if(size<8 || fread(head,1,8,f)!=8){fclose(f);return;}
    stride=!memcmp(head,"AWF2",4)?INTERIOR_FOG_ROW2:!memcmp(head,"AWF1",4)?INTERIOR_FOG_ROW:0;
    count=(long)head[4]|((long)head[5]<<8)|((long)head[6]<<16)|((long)head[7]<<24);
    if(!stride || count<0 || count>8192 || 8+count*stride!=size){fclose(f);return;}
    for(i=0;i<count;i++){
        if(fread(row,1,stride,f)!=(size_t)stride)break;
        row[15]=0;
        if(!strcmp((const char *)row,interior_fog_map)){
            interior_fog_rgb[0]=row[16];interior_fog_rgb[1]=row[17];interior_fog_rgb[2]=row[18];
            interior_fog_density=row[19];interior_fog_found=interior_fog_density>0;
            interior_fog_flags=stride==INTERIOR_FOG_ROW2?row[20]:0;
            interior_fog_set=stride==INTERIOR_FOG_ROW2?row[21]:0;
            break;
        }
    }
    fclose(f);
}
/* The room's palette set (PALETTE-PER-AREA-72): byte 21 of its AWF2 row in an interior, else 0 (the shared set).
 * Read with the room's fog row, once per room; aw_palset.c asks every frame (a name compare while the room stays). */
int AW_RoomPaletteSet(void);
int AW_RoomPaletteSet(void) {
    if(!sv.active || !AW_Interior())return 0;
    interior_fog_load();
    return interior_fog_set;
}
/* The red tint floor's room flag (RED-TINT-FLOOR-ALL-ROOMS-72): 1 in an interior whose fog row carries flag 1, else
 * 0. Read with the room's fog row, once per room, whatever aw_fog is; r_sky.c R_RedTintFloor asks every frame (a name
 * compare while the room stays the same). */
int AW_RoomRedTintFloor(void);
int AW_RoomRedTintFloor(void) {
    if(!sv.active || !AW_Interior())return 0;
    interior_fog_load();
    return (interior_fog_flags&INTERIOR_FLAG_RED_FLOOR)!=0;
}
/* Large rooms (FOG-300-DEFAULT-57, INTERIOR-FAR-BLANK-MANOR-56): rooms listed
 * in world/large-rooms.txt ("map [cap]", # comments; config/large-rooms.txt,
 * chosen from their converted size by tools/large_rooms.py) fade into their
 * cell's fog colour, dark grey when the record has none, at the player's draw
 * distance (at most the cap, local units) like an exterior, and draw nothing
 * past it (AW_CullBegin). Read once per room, as the fog row. */
#define LARGE_ROOMS_PATH "world/large-rooms.txt"
#define LARGE_ROOM_GREY 40
#define LARGE_ROOM_MAX 4096            /* the view distance cap, as the fog distance's */
static char large_room_map[16];
/* The room's floor (CHAMBER-FOG-HIDES-AKULAKHAN-72): "map cap floor", the distance this room draws to at least,
 * whatever the player's indoor setting, never past its cap (a floor needs the cap written; LARGE_ROOM_MAX = no cap
 * of its own). The player's setting above the floor still wins: the floor is a minimum. A line without it (every
 * other room) reads floor 0, and the room behaves as before. Akulakhan's Chamber: its giant stands 450 to 900 units
 * from the ledge, past the default 300; its floor is 900, measured. */
static int large_room_loaded,large_room_cap,large_room_floor;
/* The floor this view (aw_fog_room_floor, above): the file's, or the console's in its place for a room with one. */
static int large_room_least(void) {
    float want=aw_fog_room_floor.value;
    if(!large_room_floor || !(want>=0))return large_room_floor;     /* -1, any value under 0: the file's */
    if(want<100)return 0;                                           /* 0: no floor, as the file reads under 100 */
    return want>large_room_cap?large_room_cap:(int)want;            /* never past the room's cap */
}
static void large_room_load(void) {
    FILE *f=NULL;char line[96],*p;int cap,least,n;
    if(large_room_loaded && !strncmp(large_room_map,sv.name,sizeof large_room_map))return;
    Q_strcpy_bounded(large_room_map,sv.name,sizeof large_room_map);
    large_room_loaded=1;large_room_cap=0;large_room_floor=0;
    if(COM_FOpenFile(LARGE_ROOMS_PATH,&f)<0 || !f)return;
    n=(int)strlen(large_room_map);
    while(n && fgets(line,sizeof line,f)){
        if(line[0]=='#' || strncmp(line,large_room_map,n))continue;
        p=line+n;
        if(*p!=' ' && *p!='\t' && *p!='\n' && *p!='\r' && *p)continue;
        while(*p==' ' || *p=='\t')p++;
        cap=0;while(*p>='0' && *p<='9' && cap<100000)cap=cap*10+*p++-'0';
        while(*p>='0' && *p<='9')p++;                  /* an overlong cap's rest is not read as the floor */
        while(*p==' ' || *p=='\t')p++;
        least=0;while(*p>='0' && *p<='9' && least<100000)least=least*10+*p++-'0';
        if(!cap || cap>LARGE_ROOM_MAX)cap=LARGE_ROOM_MAX;
        large_room_cap=cap<100?100:cap;
        large_room_floor=least<100?0:least>large_room_cap?large_room_cap:least;   /* never past the cap */
        break;
    }
    fclose(f);
}
/* The large room's fog and draw distance here, 0 when this is not one (or fog is off): the player's indoor distance,
 * at least the room's floor (the file's, or aw_fog_room_floor's), at most its cap. */
int AW_LargeRoomDistance(void) {
    int d,least;
    if(!sv.active || !AW_Interior() || !aw_fog.value || aw_fog.value>=2 || !aw_fog_large_rooms.value)return 0;
    large_room_load();
    if(!large_room_cap)return 0;
    d=aw_fog_distance_interior.value>=100?(int)aw_fog_distance_interior.value:100;   /* indoors: its own distance */
    if(d>LARGE_ROOM_MAX)d=LARGE_ROOM_MAX;
    least=large_room_least();
    if(d<least)d=least;
    return d<large_room_cap?d:large_room_cap;
}
/* Fog levels 1..15 linear from start to end (local units); nearer than start: none. */
static void AW_FogDepthRange(byte *table,int start,int end) {
    int level,first=1,last;long depth;
    if(end<16)end=16;
    if(start<0)start=0;
    if(start>end)start=end;
    memset(table,0,32768);
    for(level=15;level>=1;level--){
        depth=start+(long)(end-start)*level/15;if(depth<1)depth=1;
        last=(int)(32768L/depth);if(last>32767)last=32767;
        if(last>=first){memset(table+first,level,last-first+1);first=last+1;}
    }
}
static void interior_fog_draw(void) {
    int i,x,y,w,h,start,key,large;byte *pixels;short *z;const byte *ramp;
    if(!aw_fog.value || aw_fog.value>=2 || !sv.active)return;
    interior_fog_load();
    large=AW_LargeRoomDistance();
    if(large){
        /* The exterior profile (AW_FogDepths: 44 % to 100 % of the distance), or with aw_fog_room_density the room's
         * own density, linear from the distance x (255 - density) / 255 (above); the background past the geometry
         * (z below 1) takes the full fog colour. The table's keys: the profile -2 - distance (-102..-4098), a density D
         * -2 - distance - 4097 D (each density's band below the last), a small room's start 0..1792, none -1. */
        ramp=interior_fog_found?R_InteriorFogColours(interior_fog_rgb[0],interior_fog_rgb[1],interior_fog_rgb[2]):
            R_InteriorFogColours(LARGE_ROOM_GREY,LARGE_ROOM_GREY,LARGE_ROOM_GREY);
        if(!ramp)return;
        if(aw_fog_room_density.value && interior_fog_found){
            start=large-large*interior_fog_density/255;
            key=-2-large-4097*interior_fog_density;
            if(key!=interior_depth_key){interior_depth_key=key;old_distance=-1;AW_FogDepthRange(depths,start,large);}
        }else{
            key=-2-large;
            if(key!=interior_depth_key){interior_depth_key=key;old_distance=-1;AW_FogDepths(depths,large);}
        }
        w=r_refdef.vrect.width;h=r_refdef.vrect.height;
        for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+h;y++){
            pixels=vid.buffer+y*vid.rowbytes+r_refdef.vrect.x;
            z=d_pzbuffer+y*d_zwidth+r_refdef.vrect.x;
            for(x=0;x<w;x++){
                i=z[x];
                if(i<=0)pixels[x]=ramp[(15<<8)+pixels[x]];
                else if(depths[i])pixels[x]=ramp[(depths[i]<<8)+pixels[x]];
            }
        }
        return;
    }
    if(!interior_fog_found)return;
    ramp=R_InteriorFogColours(interior_fog_rgb[0],interior_fog_rgb[1],interior_fog_rgb[2]);
    if(!ramp)return;
    start=INTERIOR_FOG_VIEW-INTERIOR_FOG_VIEW*interior_fog_density/255;
    key=start;
    if(key!=interior_depth_key){interior_depth_key=key;old_distance=-1;AW_FogDepthRange(depths,start,INTERIOR_FOG_VIEW);}
    w=r_refdef.vrect.width;h=r_refdef.vrect.height;
    for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+h;y++){
        pixels=vid.buffer+y*vid.rowbytes+r_refdef.vrect.x;
        z=d_pzbuffer+y*d_zwidth+r_refdef.vrect.x;
        for(x=0;x<w;x++){
            i=z[x];
            if(i>0 && depths[i])pixels[x]=ramp[(depths[i]<<8)+pixels[x]];
        }
    }
}
void AW_FogDraw(void) {
    int distance,i,x,y,w,h,level,fog,fill,sea;byte *pixels;short *z;
    const byte *environment,*ramp;
    float extent,u,v,step,ray[3],delta[3];int k;
    aw_fog_rows_run=0;
    if(AW_Interior()){interior_fog_draw();return;}
    interior_depth_key=-1;
    environment=R_DayNightFogColours();ramp=environment?environment:colours;
    fog=colours && aw_fog.value;
    if(!ramp || (!fog && !environment && !aw_land_fill.value))return;
    distance=AW_DrawDistance();
    /* the weather's fog depth (SOL-WEATHER-SKY-SNOW-68): the table is rebuilt only when the distance or the scale moves */
    {static int old_scale=256;int scale=R_SkyWeatherFogScale();
     if(fog && (distance!=old_distance || scale!=old_scale)){old_distance=distance;old_scale=scale;
         AW_FogDepthsScaled(depths,distance,scale);}}
    w=r_refdef.vrect.width;h=r_refdef.vrect.height;extent=w>h?w:h;
    if(extent<=0)return;
    step=2.0f/extent;for(k=0;k<3;k++)delta[k]=vright[k]*step;
    fill=fog && aw_skyline_fill.value>0 && w<=SKYLINE_MAX;
    /* Sea to the horizon without the day/night sky (aw_daynight 0): the
     * day/night pass maps sky below the horizon (ray z < 0) to the full fog
     * colour, which joins the fogged sea and the far layer. With the pass off
     * that sky stayed raw clouds below the horizon (VIVEC-ARENA-WATER-FALL-32);
     * it takes the static fog's level 15 instead. aw_land_fill 0 keeps the
     * previous picture. One comparison per sky pixel, only on this path. */
    sea=fog && !environment && aw_land_fill.value>0;
    if(fill)memset(skyline,0,w);
    /* aw_fog_rows 1 (RENDER-FOG-RAY-SKIP-75): first the row's run of scenery at its right end, right to left, then the
     * loop below over the pixels left of it (the skyline fill off, so no column mark is read or written). */
    if((fog || environment) && aw_fog_rows.value>0 && !fill){
        int end,run=0;
        for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+h;y++){
            pixels=vid.buffer+y*vid.rowbytes+r_refdef.vrect.x;
            z=d_pzbuffer+y*d_zwidth+r_refdef.vrect.x;
            end=w;
            if(fog)for(;end>0 && (i=z[end-1])!=AW_SKY_BACKGROUND_DEPTH;end--){
                if(i<0)i=0;
                pixels[end-1]=ramp[(depths[i]<<8)+pixels[end-1]];
            }
            else while(end>0 && z[end-1]!=AW_SKY_BACKGROUND_DEPTH)end--;   /* fog off: scenery is left as drawn */
            run+=w-end;
            if(!end)continue;
            u=(r_refdef.vrect.x-((int)vid.width>>1))*step;
            v=(((int)vid.height>>1)-y)*step;
            for(k=0;k<3;k++)ray[k]=vpn[k]+u*vright[k]+v*vup[k];
            for(x=0;x<end;x++){
                i=z[x];
                if(i==AW_SKY_BACKGROUND_DEPTH){
                    if(environment)pixels[x]=R_DayNightSkyPixel(pixels[x],ray[0],ray[1],ray[2],fog);
                    else if(sea && ray[2]<0)pixels[x]=ramp[(15<<8)+pixels[x]];
                }else if(fog){
                    if(i<0)i=0;
                    pixels[x]=ramp[(depths[i]<<8)+pixels[x]];
                }
                for(k=0;k<3;k++)ray[k]+=delta[k];
            }
        }
        aw_fog_rows_run=run;
    }
    else if(fog || environment)for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+h;y++){
        pixels=vid.buffer+y*vid.rowbytes+r_refdef.vrect.x;
        z=d_pzbuffer+y*d_zwidth+r_refdef.vrect.x;
        u=(r_refdef.vrect.x-((int)vid.width>>1))*step;
        v=(((int)vid.height>>1)-y)*step;
        for(k=0;k<3;k++)ray[k]=vpn[k]+u*vright[k]+v*vup[k];
        for(x=0;x<w;x++){
            i=z[x];
            if(i==AW_SKY_BACKGROUND_DEPTH){
                if(fill && skyline[x])pixels[x]=ramp[(15<<8)+pixels[x]];
                else if(environment)pixels[x]=R_DayNightSkyPixel(pixels[x],ray[0],ray[1],ray[2],fog);
                else if(sea && ray[2]<0)pixels[x]=ramp[(15<<8)+pixels[x]];
            }else if(fog){
                if(i<0)i=0;
                level=depths[i];pixels[x]=ramp[(level<<8)+pixels[x]];
                if(fill && level>=SKYLINE_LEVEL)skyline[x]=1;
            }
            for(k=0;k<3;k++)ray[k]+=delta[k];
        }
    }
    /* aw_cull 7 (debug): mark where the sky ray crosses the horizon. */
    if(((int)aw_cull.value&AW_CULL_TEST)==7)for(x=0;x<w;x++)for(y=r_refdef.vrect.y+1;y<r_refdef.vrect.y+h;y++){
        u=(r_refdef.vrect.x+x-((int)vid.width>>1))*step;v=(((int)vid.height>>1)-y)*step;
        if(vpn[2]+u*vright[2]+v*vup[2]<0 && vpn[2]+u*vright[2]+(v+step)*vup[2]>=0)
            vid.buffer[y*vid.rowbytes+r_refdef.vrect.x+x]^=0x80;
    }
    if(aw_land_fill.value){
        if(aw_terrain_horizon.value==1)AW_HorizonDraw(ramp[15<<8],distance);
        if(aw_chim_far_draw)aw_chim_far_draw(ramp[15<<8],distance);
    }
}

/* Far clipping uses the same forward depth as palette fog. Radial/cubic
 * cutoffs removed visible edge-of-screen ground before it reached the fog.
 * aw_cull (dbg cull, Options > Video > Far detail; saved in config.cfg): 0 no far
 * test; 1 the far plane alone (the method from v0.0.31 to v0.0.41, "Full"
 * in the menu); 2: 1 plus the fog-exact test below (the same picture, fewer
 * faces; measured 2026-10-17 at the five Balmora benchmark cameras: -3.2 %
 * view time at one, +0.4..+0.8 % at the others; docs/performance/FAR-TEST.md);
 * 3 and 4 add a size-scaled cut-off ("Light", "Strong"), 5 a far detail
 * step, 6 both 4 and 5 ("Strong + small faces"). 4 is the default from
 * v0.0.42 (owner decision 2026-10-17: -17..-27 % view time); a config.cfg
 * saved before aw_cull was saved keeps 1 (AW_FarDetailSavedBefore). 7 is a
 * debug view: the fog-exact test without its colour checks (works with fog
 * off, to see what it leaves out) and the sky ray's horizon marked. */
static cvar_t aw_cull={"aw_cull","4",true};
/* aw_cull carries two switches above its far test (bits, so they cost no
 * registry entry of their own: tests/resident_registry_budget.json):
 * value = test 0..7 + AW_CULL_FOG_RULE + AW_CULL_GROUPS; dbg fog rule and dbg
 * cut groups set the bits (aw_console.c), Options > Video > Far detail keeps them.
 *
 * The fog rule (AW_CULL_FOG_RULE, dbg fog rule; saved; CHIM-BRIDGE-POP-PIECES-44): no distance cut
 * nearer than the fog's full-opacity depth. The fog table (AW_FogDepths) ramps
 * from level 1 at 44 % of the distance to level 15 (every colour one) at the
 * distance itself, so the size-scaled cut-off (aw_cull 3, 4, 6: 40-85 % of
 * the distance by size) and the far detail step (aw_cull 5, 6: from 50 %)
 * left out pieces the fog had not yet hidden: walkway pieces, wall sections
 * and hillside rocks popping in, a bridge losing its middle. 1: every share
 * is at least the whole distance (the cut then lies where the fog is opaque;
 * the picture of aw_cull 1/2 for those presets). 0: the cuts as before
 * (the method up to v0.0.45), the default until the maintainer's in-game A/B.
 *
 * Whole-structure cuts (AW_CULL_GROUPS, dbg cut groups; saved): placements the CHIM builder
 * found to form one long structure (tools/chim/cuts.py: same mesh family,
 * touching boxes; Vivec's walkways and cantons, town walls, bridges, the
 * Ghostfence, hillside rocks) share one cut made on the structure's box
 * (chim_cuts.c, the frame map's .cut sidecar): drawn, fogged and left out as
 * one piece. 0: each placement on its own sphere (the method up to v0.0.45),
 * the default until the maintainer's in-game A/B. */
/* Large rooms (INTERIOR-FAR-BLANK-HEART-64): a placed model's faces wholly past the room's fog end draw only the full
 * fog colour, so they are left out like an exterior's fog-exact faces (no sky horizon indoors: the background is the
 * fog colour too), and a tile past it is left out whole. Without it Akulakhan's Chamber overflowed the edge list
 * (tens of thousands of edges short a frame) and the dropped surfaces showed the clear colour. On by default;
 * aw_cull + AW_CULL_ROOM_FOG_OFF (32) turns it off, the method before. */
static int room_fog;
#define CULL_MODE ((int)aw_cull.value&AW_CULL_TEST)
static float far_normal[3],far_distance;
static int fog_rule;                /* the fog rule this frame (exteriors) */
static const float *pass_group;     /* the structure box of the current brush pass, NULL: its own */
/* Brush polygons revisit the same world nodes many times in a frame.
 * Cache only the far-plane decision; PVS and brush sort keys remain untouched. */
typedef struct {short *bounds;unsigned frame;int visible;} aw_far_cache_t;
static aw_far_cache_t far_cache[2048];
static unsigned far_frame;
/* Fog-exact far test (aw_cull 2 and up; render speed plan E1). A brush model,
 * or one of its faces, is left out only where drawing it changes no pixel:
 * - every pixel it would cover takes the full fog colour: its z-buffer value
 *   (32768/depth, D_DrawZSpans) is at most the last value the fog table maps
 *   to level 15, and level 15 of the colour table maps every colour to one;
 * - whatever it would hide takes that colour too: anything behind it is
 *   deeper (level 15 as well); sky behind it lies strictly below the horizon
 *   of the fog pass's sky ray (ray z < 0), where the sky pass maps every
 *   colour to that same colour (checked each frame for all 256 colours: no
 *   sun, moon, stars or glow there); the distant land layers draw it as well;
 * - it hides no flame drawn after the fog pass (static fires, guard and
 *   player torches, aw_guard_torch.c): its z-buffer value is at most the
 *   smallest any flame particle can have this frame.
 * Both conditions are half-spaces in view space (1/z and the sky ray's z are
 * affine in screen position on a plane, and every covered pixel sample lies
 * in the projected polygon), so a polygon passes when all its vertices do and
 * a box when all its corners do. The object-silhouetting horizon
 * (aw_skyline_fill 1) marks columns from fogged scenery: no test then. */
#define FOG_HORIZON_MARGIN 1e-3f    /* sky ray z the fog pass's float stepping cannot reach from below 0 */
int (*aw_flame_depth_limit)(void);
static int fog_exact;               /* the test applies this frame */
static float fog_exact_depth;       /* view depth from which a point is full fog and hides no flame */
static float fog_down_k[3];         /* below-horizon form: k0*vpn + kx*vright + ky*vup */
static float fog_down[3];
static int size_cut;                /* aw_cull 3/4: size-scaled cut-off preset */
static int detail_step;             /* aw_cull 5/6: far detail step */
static float cut_distance;
/* r_bsp.c face tests of the current pass, in model space (x, y, z, dist):
 * aw_far_faces bit 0 = fog-exact test, bit 1 = detail step. */
float aw_far_depth[4],aw_far_down[4],aw_far_view[4];
int aw_far_faces;
/* The last z-buffer value the fog table maps to level 15 (AW_FogDepths). */
int AW_FogFullDepthValue(int distance) {
    int last;
    if(distance<100)distance=100;
    if(distance>4096)distance=4096;
    last=819200/(distance*25);
    return last>32767?32767:last;
}
/* Why the test is off this frame (dbg rcount "ft" third figure): 1 no fog or no
 * day/night tables, 2 the skyline fill, 3 level 15 not one colour, 4 the sky
 * below the horizon not that colour, 5 a flame nearer than the full fog
 * depth behind which nothing can be proved (z-buffer limit under 1). */
static int fog_exact_begin(int distance) {
    const byte *environment=R_DayNightFogColours();
    int i,w=r_refdef.vrect.width,h=r_refdef.vrect.height,extent=w>h?w:h,limit,flames;byte full;float step;
    if(CULL_MODE==7 && extent>0)goto geometry; /* debug view: the colour checks skipped */
    if(!colours || !aw_fog.value || !environment || extent<=0){AW_RC_ADD(RC_FAR_FOG_WHY,1);return 0;}
    if(aw_skyline_fill.value>0 && w<=SKYLINE_MAX){AW_RC_ADD(RC_FAR_FOG_WHY,2);return 0;}
    full=environment[15<<8];
    for(i=0;i<256;i++){
        if(environment[(15<<8)+i]!=full){AW_RC_ADD(RC_FAR_FOG_WHY,3);return 0;}
        if(R_DayNightSkyPixel((unsigned char)i,0,0,-1,1)!=full){AW_RC_ADD(RC_FAR_FOG_WHY,4);return 0;}
    }
geometry:
    limit=AW_FogFullDepthValue(distance);
    if(aw_flame_depth_limit && (flames=aw_flame_depth_limit())<limit)limit=flames;
    if(limit<1){AW_RC_ADD(RC_FAR_FOG_WHY,5);return 0;}
    fog_exact_depth=32768.0f/(limit+.5f);
    /* The fog pass's sky ray at screen (col,row) has z = vpn.z + (col-W/2)*step*vright.z
     * + (H/2-row)*step*vup.z; with col = xcenter + xscale*x/z and row = ycenter - yscale*y/z
     * (R_EmitEdge) that times the view depth z is k0*z + kx*x + ky*y. */
    step=2.0f/extent;
    fog_down_k[0]=vpn[2]+(xcenter-(float)((int)vid.width>>1))*step*vright[2]+
        ((float)((int)vid.height>>1)-ycenter)*step*vup[2]+FOG_HORIZON_MARGIN;
    fog_down_k[1]=xscale*step*vright[2];
    fog_down_k[2]=yscale*step*vup[2];
    for(i=0;i<3;i++)fog_down[i]=fog_down_k[0]*vpn[i]+fog_down_k[1]*vright[i]+fog_down_k[2]*vup[i];
    AW_RC_ADD(RC_FAR_FOG_ON,100);AW_RC_ADD(RC_FAR_FOG_DEPTH,(long)fog_exact_depth);
    return 1;
}
void AW_CullBegin(void) {
    int large;float distance;int mode=CULL_MODE;
    AW_DrawDistanceWatch();            /* the draw distance's events (compares only; REGIONAL-DRAW-DISTANCE-68) */
    large=AW_LargeRoomDistance();
    distance=AW_Interior()?4096:AW_DrawDistance();
    if(large)distance=large;           /* a large room draws nothing past its fog (FOG-300-DEFAULT-57) */
    if(!++far_frame){memset(far_cache,0,sizeof(far_cache));far_frame=1;}
    VectorCopy(vpn,far_normal);
    far_distance=DotProduct(r_origin,far_normal)+distance+16;
    fog_exact=mode>=2 && !AW_Interior() && fog_exact_begin((int)distance);
    room_fog=large && mode && !((int)aw_cull.value&AW_CULL_ROOM_FOG_OFF);
    if(room_fog){
        int i;
        fog_exact=1;fog_exact_depth=(float)large+16;
        for(i=0;i<3;i++)fog_down_k[i]=fog_down[i]=0;
    }
    /* Indoors too (30 October 2026, docs/chim/MESH_METHODS.md): a large hall's props
     * past the share of its distance (the indoor distance above, or a large room's fog) are
     * left out the same way; a small room is nearer than every share. */
    size_cut=mode==3?1:mode==4 || mode==6?2:0;
    detail_step=!AW_Interior() && (mode==5 || mode==6);
    cut_distance=distance;
    fog_rule=!AW_Interior() && ((int)aw_cull.value&AW_CULL_FOG_RULE);
    pass_group=NULL;
}
/* The share of the distance past which aw_cull's size cut-off leaves out a
 * placement of this radius this frame: the preset's, at least 1 under the
 * fog rule. */
float AW_SizeCutDepthShare(float radius) {
    float share=AW_SizeCutShare(size_cut,radius);
    return fog_rule && share<1?1:share;
}
/* r_main.c, before each brush model's passes: the structure box its
 * placement shares (entity_t aw_cut_box, chim_cuts.c), or NULL. Used only
 * with whole-structure cuts on (AW_CULL_GROUPS) on an exterior. */
void AW_FarGroup(const float *box) {
    pass_group=box && ((int)aw_cull.value&AW_CULL_GROUPS) && !AW_Interior()?box:NULL;
}
/* The structure box's view depth range along the far plane's normal. */
static float group_nearest(const float *box) {
    float nearest=0;int i;
    for(i=0;i<3;i++)nearest+=far_normal[i]*box[i+(far_normal[i]<0?3:0)];
    return nearest;
}
static float group_radius(const float *box) {
    float d[3];int i;
    for(i=0;i<3;i++)d[i]=box[i+3]-box[i];
    return .5f*(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
}
/* A brush pass's far plane test: its structure's box with a structure
 * (AW_FarGroup), else the placement's own sphere (AW_ModelVisible). */
int AW_PassVisible(vec3_t origin,float radius) {
    if(!CULL_MODE)return 1;
    if(pass_group)return group_nearest(pass_group)<=far_distance;
    return AW_ModelVisible(origin,radius);
}
/* R_Init, before AW_FogInit: a config.cfg saved before aw_cull was saved (up to
 * v0.0.41) holds the picture that player had: Full (1). A fresh install has no
 * config.cfg and starts at the default, Strong (4); every later save keeps the
 * player's choice. */
void AW_FarDetailSavedBefore(int config_without_setting) {
    if(config_without_setting)aw_cull.string="1";
}
/* 1 when a saved config.cfg exists and never sets the named variable
 * (a configuration saved before that variable was saved). */
int AW_ConfigWithout (const char *name)
{
	FILE	*f = NULL;
	int		size, c, n, at_line = 1, length = (int)strlen (name);

	size = COM_FOpenFile ("config.cfg", &f);
	if (size < 0 || !f)
		return 0;
	for (n = -1; size-- > 0 && (c = fgetc (f)) != EOF; )
	{
		if (n < 0 && at_line && c == name[0])
			n = 1;
		else if (n > 0 && n < length && c == name[n])
			n++;
		else if (n == length && (c == ' ' || c == '\t' || c == '"'))
		{
			fclose (f);
			return 0;
		}
		else
			n = -1;
		at_line = c == '\n';
	}
	fclose (f);
	return 1;
}

int AW_FogExactActive(void) {return fog_exact;}
float AW_FogExactDepth(void) {return fog_exact_depth;}
/* Size-scaled cut-off presets (aw_cull 3, 4): a placement whose near side
 * (centre depth less its radius) lies past this share of the draw distance is
 * left out; the size classes are those of dbg rcount 3 (radius under 32,
 * 32-128, 128-512, 512 and over). */
static const float size_cut_share[2][4]={{.50f,.75f,1,1},{.40f,.60f,.85f,1}};
float AW_SizeCutShare(int preset,float radius) {
    int k=radius<32?0:radius<128?1:radius<512?2:3;
    return preset<1 || preset>2?1:size_cut_share[preset-1][k];
}
/* A brush model pass with world box minmaxs (the box R_DrawBEntitiesOnList
 * gives the frustum test; a rotated model's is the cube of its radius):
 * AW_FAR_DRAW, AW_FAR_SKIP (nothing of it drawn) or AW_FAR_FACES plus the
 * face tests (<<4) to give AW_FarPassBegin after R_RotateBmodel. */
int AW_BrushPassFar(vec3_t origin,float radius,const float *minmaxs) {
    float eye,depth,nearest=0,farthest=0,down=0,top=0;int i,faces=0;
    if(!CULL_MODE)return AW_FAR_DRAW;
    eye=DotProduct(r_origin,far_normal);
    depth=DotProduct(origin,far_normal)-eye;
    /* A structure's pieces are cut together: the size test on the
     * structure's box (its nearest depth, its size class). */
    if(size_cut && pass_group){
        if(group_nearest(pass_group)-eye>cut_distance*AW_SizeCutDepthShare(group_radius(pass_group)))return AW_FAR_SIZE;
    }else if(size_cut && depth-radius>cut_distance*AW_SizeCutDepthShare(radius))return AW_FAR_SIZE;
    if(fog_exact){
        for(i=0;i<3;i++){
            nearest+=far_normal[i]*minmaxs[i+(far_normal[i]<0?3:0)];
            farthest+=far_normal[i]*minmaxs[i+(far_normal[i]<0?0:3)];
            top+=fog_down[i]*minmaxs[i+(fog_down[i]<0?0:3)];
            down+=fog_down[i]*minmaxs[i+(fog_down[i]<0?3:0)];
        }
        nearest-=eye;farthest-=eye;
        top-=DotProduct(r_origin,fog_down);down-=DotProduct(r_origin,fog_down);
        if(room_fog)top=down=-1;        /* indoors no sky above the fog: only the depth decides */
        if(nearest>=fog_exact_depth && top<0)return AW_FAR_SKIP;
        if(farthest>=fog_exact_depth && down<0)faces|=1;
    }
    /* Under the fog rule the face drop starts once the whole model lies past
     * the fog end (its near side), not from half the distance. */
    if(detail_step && radius>=32 && (fog_rule?depth-radius>cut_distance:depth>cut_distance*.5f))faces|=2;
    return faces?AW_FAR_FACES|faces<<4:AW_FAR_DRAW;
}
/* After R_RotateBmodel (vpn, vright, vup and modelorg in model space): the
 * model-space planes of the face tests AW_BrushPassFar asked for. */
void AW_FarPassBegin(int result) {
    int i;float d[3];
    aw_far_faces=result>>4;
    for(i=0;i<3;i++){
        aw_far_depth[i]=aw_far_view[i]=vpn[i];
        d[i]=aw_far_down[i]=fog_down_k[0]*vpn[i]+fog_down_k[1]*vright[i]+fog_down_k[2]*vup[i];
    }
    aw_far_view[3]=DotProduct(modelorg,vpn);
    aw_far_depth[3]=aw_far_view[3]+fog_exact_depth;
    aw_far_down[3]=room_fog?1e30f:DotProduct(modelorg,d);   /* a large room: every vertex counts as below */
}
/* r_bsp.c, aw_cull 5/6: a front face of a far model (AW_BrushPassFar) whose
 * largest model-space extent covers fewer than this many pixels at its
 * nearest vertex is left out. */
float aw_far_detail_pixels=2;
int AW_NodeVisible(short *bounds) {
    float nearest=0;int i;aw_far_cache_t *cached;
    if(!CULL_MODE)return 1;
    cached=&far_cache[((size_t)bounds>>4)&2047];
    if(cached->bounds==bounds && cached->frame==far_frame)return cached->visible;
    for(i=0;i<3;i++)nearest+=far_normal[i]*bounds[i+(far_normal[i]<0?3:0)];
    cached->bounds=bounds;cached->frame=far_frame;
    return cached->visible=nearest<=far_distance;
}
int AW_ModelVisible(vec3_t origin,float radius) {
    return !CULL_MODE || DotProduct(origin,far_normal)-radius<=far_distance;
}
