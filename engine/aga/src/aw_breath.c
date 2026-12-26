/* SPDX-License-Identifier: GPL-2.0-or-later
 * Breath and drowning under water: the engine side of aw_breath.h (UNDERWATER-BREATH-62). Once a frame, after the
 * lava damage (sv_phys.c): the player's breath left, the drowning damage through the one world-damage check (god mode
 * takes none), the "drown" sound and the breath bar's state. Fixed state only (about 130 bytes), no allocation; the
 * settings are read once from combat/settings.txt.
 * UNDERWATER-SOUND-SILENT-70 (v0.0.73): the "Underwater" loop while the camera is under water (aw_breath.h
 * AW_BreathListenerUnder), on the area sounds' third 2D loop (aw_arealoop.h: never one of the eight entity channels, so
 * it never cuts a voice, a step or the drowning sound) at its record's volume through OpenMW's curve. Its sample
 * (combat/settings.txt "breath underwater PATH VOLUME", tools/prepare_combat.py UNDERWATER_SOUND) is held while the
 * camera is under water and released when it comes up: in memory only while it is heard. 84 bytes more.
 * NEAR-WATER-SOUND-SILENT-70 (v0.0.73): the "Water Layer" loop near water (aw_breath.h AW_BreathNearWaterVolume; OpenMW
 * 0.53 mwsound/watersoundupdater.cpp, soundmanagerimp.cpp updateWaterSound), on the fourth 2D loop at the record's
 * volume times the near-water volume: outdoors the terrain around the player from the CHIM far layer, the one copy of
 * the frame's ground that is always resident (chim/chim_far.c Floor: the layer keeps the water surface, 0, where the
 * ground is under water, and where there is no land); indoors the room's water plane (aw_water.c). Its file, volume and
 * the original's [Water] numbers from combat/settings.txt ("breath nearwater out|in PATH VOLUME", "breath nearrules
 * RADIUS POINTS INDOOR OUTDOOR" in original units; tools/prepare_combat.py near_water_lines). Looked at ten times a
 * second; the sample held while the loop is heard and ten seconds after. 200 bytes more. */
#include "quakedef.h"
#include "aw_breath.h"
#include "aw_arealoop.h"
#include "aw_water.h"
#include "chim/chim.h"
#include "aw_combat.h"
#include "aw_effects.h"
#include "aw_cast.h"
#include "aw_reset.h"
#include "aw_drown.h"
#include "aw_vanish.h"
#include "aw_state.h"      /* aw_state_fact_get / _set: the breath left kept in the saved game (SAVE-STATE-PARITY-73) */

static aw_breath_settings_t settings;
static int settings_state;               /* 0 not read, 1 from the image, 2 the original's values */
static char sound_path[64];static float sound_seconds;
static float left=-1;                    /* the breath left, seconds; -1 full (not under water since the reset) */
static int submerged,breathing;          /* this frame */
static void *breath_map;                 /* a new map (a door): a full breath; a load: the save's (breath_loaded) */
static long breath_fact;                 /* SAVE-STATE-PARITY-73: the fact's value last kept (AW_BREATH_FACT) */
static unsigned long breath_refused,breath_loads;
static double sound_next;
static unsigned long drown_ticks;static float drown_damage;
/* UNDERWATER-SOUND-SILENT-70: the loop's file and record volume byte (-1 none in the image), its held sample while the
 * camera is under water, whether a hold was refused on this dive, the dives heard */
#define UNDER_SLOT 2
static char under_path[64];static int under_volume=-1;static sfx_t *under_sfx;static int under_now,under_refused;
static unsigned long under_starts;
static int listener_under;               /* the camera is under water this frame (the near-water loop asks it too) */
/* NEAR-WATER-SOUND-SILENT-70: the outdoor (0) and indoor (1) record's file and volume byte (-1 none in the image); the
 * original's [Water] numbers (original units; radius 0: no line); the sample held and the place it is for; the volume
 * of the last look (0..1) and when the next look is due; the loops heard */
#define NEAR_SLOT 3
#define NEAR_SCALE 0.25f                 /* original units -> map units (tools/prepare_quake.py SCALE) */
#define NEAR_POINTS_MAX 16
static char near_path[2][64];static int near_volume[2]={-1,-1};
static float near_radius,near_indoor,near_outdoor;static int near_points;
#define NEAR_KEEP 10.0                   /* seconds the sample stays held once the loop is silent: no read at every step
                                          * along a shore */
static sfx_t *near_sfx;static int near_which=-1,near_refused,near_sea,near_place=-1;
static float near_level;static double near_next,near_silent=-1;static unsigned long near_starts;

static void load_settings(void) {
    FILE *f=NULL;char line[128],name[64],path[64],place[4];float value,seconds,radius,indoor,outdoor;
    int count=0,c,n=0,bytes,volume_byte,points,which;
    if(settings_state)return;
    AW_BreathSettingsDefault(&settings);sound_path[0]=0;sound_seconds=0;under_path[0]=0;under_volume=-1;
    near_path[0][0]=near_path[1][0]=0;near_volume[0]=near_volume[1]=-1;near_radius=0;
    bytes=COM_FOpenFile("combat/settings.txt",&f);
    if(f){
        while(bytes>0){
            c=fgetc(f);bytes--;
            if(c==EOF)break;
            if(c!='\n' && c!='\r'){if(n<(int)sizeof(line)-1)line[n++]=(char)c;if(bytes>0)continue;}
            line[n]=0;n=0;
            if(strncmp(line,"breath ",7))continue;
            if(Q_sscanf(line+7,"sound %63s %f",path,&seconds)==2){
                if(!strstr(path,"..")){strcpy(sound_path,path);sound_seconds=seconds>0 && seconds<30?seconds:1;}
                continue;
            }
            if(Q_sscanf(line+7,"underwater %63s %d",path,&volume_byte)==2){
                if(!strstr(path,"..") && volume_byte>=0 && volume_byte<=255){strcpy(under_path,path);under_volume=volume_byte;}
                continue;
            }
            /* NEAR-WATER-SOUND-SILENT-70: the record outdoors and indoors, then the original's [Water] numbers */
            if(Q_sscanf(line+7,"nearwater %3s %63s %d",place,path,&volume_byte)==3){
                which=!strcmp(place,"out")?0:!strcmp(place,"in")?1:-1;
                if(which>=0 && !strstr(path,"..") && volume_byte>=0 && volume_byte<=255){
                    strcpy(near_path[which],path);near_volume[which]=volume_byte;
                }
                continue;
            }
            if(Q_sscanf(line+7,"nearrules %f %d %f %f",&radius,&points,&indoor,&outdoor)==4){
                if(radius>0 && radius<=8192 && points>=1 && points<=NEAR_POINTS_MAX && indoor>0 && indoor<=8192 &&
                   outdoor>0 && outdoor<=8192){near_radius=radius;near_points=points;near_indoor=indoor;near_outdoor=outdoor;}
                continue;
            }
            if(Q_sscanf(line+7,"%63s %f",name,&value)==2 && AW_BreathSettingSet(&settings,name,value))count++;
        }
        fclose(f);
    }
    settings_state=count==AW_BREATH_SETTING_COUNT?1:2;
    if(settings_state==2)Con_DPrintf("Breath settings: %ld of %ld in this image; the original's values are used.\n",
                                     (long)count,(long)AW_BREATH_SETTING_COUNT);
}
/* Water Breathing on the player: the active effects and the always-active spells of his list (a race's ability),
 * by the combat layer's effect hook (aw_mwhost.c effect_magnitude_of); only asked while the head is under water */
static float water_breathing(edict_t *p) {
    if(aw_combat_effect_magnitude)return aw_combat_effect_magnitude(p,AW_EFFECT_WATER_BREATHING);
    return AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_WATER_BREATHING,AW_EFFECT_NO_ARG);
}
/* the settings as the image gives them (the NPCs' drowning uses the same, aw_drown.c) */
void AW_BreathSettingsGet(aw_breath_settings_t *out) {
    load_settings();
    if(out)*out=settings;
}
const char *AW_BreathSound(float *seconds) {
    load_settings();
    if(seconds)*seconds=sound_seconds;
    return sound_path[0]?sound_path:NULL;
}
static void breath_player(void);
/* UNDERWATER-SOUND-SILENT-70: the "Underwater" loop while the camera is under water: the view of the last frame drawn
 * (r_refdef.vieworg; the third-person camera's own place, as OpenMW asks the camera, not the head); the sample held at
 * the dive and released at the surface; nothing with the area sounds off (aw_area_sounds 0), outside play or when the
 * image has no such line */
static void underwater_loop(void) {
    int under;vec3_t at;
    load_settings();
    listener_under=0;
    if(sv.active && cls.state==ca_connected && cls.signon==SIGNONS && AW_AreaLoopOn()){
        VectorCopy(r_refdef.vieworg,at);
        listener_under=AW_BreathListenerUnder(SV_PointContents(at),AW_Interior(),at[2]);
    }
    under=listener_under && under_path[0];
    if(!under){
        under_refused=0;
        if(under_sfx){AW_AreaLoopFlat(UNDER_SLOT,NULL,0);AW_AreaLoopRelease(under_sfx);under_sfx=NULL;}
        under_now=0;
        return;
    }
    if(!under_sfx && !under_refused){
        /* one try a dive: a full table of held samples leaves this dive silent (dbg breath says so) */
        if((under_sfx=S_PrecacheSound(under_path))!=NULL && !AW_AreaLoopHold(under_sfx))under_sfx=NULL;
        if(under_sfx)under_starts++;else under_refused=1;
    }
    if(under_sfx)AW_AreaLoopFlat(UNDER_SLOT,under_sfx,AW_AreaLoopRecordVolume(under_volume));
    under_now=under_sfx!=NULL;
}
/* NEAR-WATER-SOUND-SILENT-70: the near-water volume at the player now (OpenMW's getVolume, from his feet): 1 with the
 * camera under water; outdoors the grid's terrain points around him whose ground the CHIM far layer has at or below the
 * water level (it keeps 0 there; a point it does not cover counts as dry, so a map that is no CHIM frame hears none);
 * indoors his feet against the room's water plane (a room without one: none) */
static float near_water_volume(const edict_t *p,int inside) {
    float feet=p->v.origin[2]+p->v.mins[2],water_z=0,lowest,surface,radius=near_radius*NEAR_SCALE;
    vec3_t at;int has=1,i,j,sea=0;
    if(listener_under)return 1;
    if(inside)has=AW_WaterPlaneHere(&water_z);
    else if(aw_chim_floor && feet<near_outdoor*NEAR_SCALE && feet>-near_outdoor*NEAR_SCALE){
        at[2]=0;
        for(i=0;i<near_points;i++)for(j=0;j<near_points;j++){
            at[0]=p->v.origin[0]+AW_BreathNearWaterOffset(i,near_points,radius);
            at[1]=p->v.origin[1]+AW_BreathNearWaterOffset(j,near_points,radius);
            if(aw_chim_floor(at,&lowest,&surface) && surface<=0)sea++;
        }
    }
    near_sea=sea;
    return AW_BreathNearWaterVolume(0,inside,has,water_z,feet,sea,near_points,near_indoor*NEAR_SCALE,
                                    near_outdoor*NEAR_SCALE);
}
/* The near-water loop: its volume looked at ten times a second (and at once indoors or out), the record's sound for the
 * place at the record's volume times it; silent outside play, with the area sounds off or without its lines; the sample
 * released NEAR_KEEP seconds after the loop fell silent */
static void near_water_loop(void) {
    edict_t *p;int inside=AW_Interior()!=0,which=inside?1:0;float level=0;
    load_settings();
    if(sv.active && cls.state==ca_connected && cls.signon==SIGNONS && near_radius>0 && near_path[which][0] &&
       AW_AreaLoopOn() && svs.clients && (p=svs.clients[0].edict)!=NULL){
        if(realtime>=near_next || inside!=near_place){
            near_next=realtime+0.1;near_place=inside;near_level=near_water_volume(p,inside);
        }
        level=near_level;
    } else near_level=0;
    if(!(level>0)){
        near_refused=0;
        if(!near_sfx)return;
        AW_AreaLoopFlat(NEAR_SLOT,NULL,0);
        if(near_silent<0)near_silent=realtime;
        else if(realtime-near_silent>=NEAR_KEEP){AW_AreaLoopRelease(near_sfx);near_sfx=NULL;near_silent=-1;}
        return;
    }
    near_silent=-1;
    if(near_sfx && near_which!=which && Q_strcasecmp(near_path[near_which],near_path[which])){
        AW_AreaLoopFlat(NEAR_SLOT,NULL,0);AW_AreaLoopRelease(near_sfx);near_sfx=NULL;near_refused=0;
    }
    if(!near_sfx && !near_refused){
        if((near_sfx=S_PrecacheSound(near_path[which]))!=NULL && !AW_AreaLoopHold(near_sfx))near_sfx=NULL;
        if(near_sfx)near_starts++;else near_refused=1;
    }
    near_which=which;
    if(near_sfx)AW_AreaLoopFlat(NEAR_SLOT,near_sfx,level*AW_AreaLoopRecordVolume(near_volume[which]));
}
/* the camera's underwater loop, the near-water loop, the player's breath, then the NPCs' (ACTOR-DROWNING-NOT-CARRIED-67,
 * aw_drown.c) */
/* SAVE-STATE-PARITY-73: the breath left into its named fact when its tenth of a second changes (a full breath: no
 * fact); the world change list saves it with the game */
static void breath_keep(void) {
    long v=AW_BreathFactValue(left,settings.hold);int32_t old;
    if(v==breath_fact || !aw_state_fact_get || !aw_state_fact_set)return;
    if((aw_state_fact_get(AW_BREATH_FACT,&old) || v) && !aw_state_fact_set(AW_BREATH_FACT,(int32_t)v)){breath_refused++;return;}
    breath_fact=v;
}
/* aw_save.c's load (aw_save_breath_loaded): the loaded game's breath, kept on its map (not a door's full breath) */
static void breath_loaded(void) {
    int32_t v=0;
    load_settings();
    if(!aw_state_fact_get || !aw_state_fact_get(AW_BREATH_FACT,&v))v=0;
    left=AW_BreathFromFact((long)v,settings.hold);breath_fact=(long)v;
    breath_map=sv.active?(void *)sv.worldmodel:NULL;
    breath_loads++;
}
void AW_BreathPhysics(void) {
    underwater_loop();
    near_water_loop();
    breath_player();
    breath_keep();
    AW_DrownPhysics();
}
static void breath_player(void) {
    edict_t *p;float dt=(float)host_frametime,loss;
    submerged=breathing=0;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict)){left=-1;return;}
    if(breath_map!=(void *)sv.worldmodel){breath_map=(void *)sv.worldmodel;left=-1;}
    /* dbg vanish breathes as noclip does (aw_vanish.h, DBG-VANISH-72) */
    if(p->v.health<=0 || AW_VanishMovetype(p)==MOVETYPE_NOCLIP){left=-1;return;}
    load_settings();
    submerged=AW_BreathSubmerged((int)p->v.watertype,(int)p->v.waterlevel);
    breathing=submerged && water_breathing(p)>0;
    left=AW_BreathStep(left,settings.hold,submerged,breathing,dt);
    loss=AW_BreathDamage(left,settings.suffocation,dt);
    if(!(loss>0))return;
    drown_ticks++;drown_damage+=loss;
    AW_CombatHurtPlayer(loss,"drowning");
    /* the "drown" sound, again whenever it has ended (OpenMW plays it while it is not playing) */
    if(sound_path[0] && realtime>=sound_next && p->v.health>0){S_LocalSoundBeside(sound_path);sound_next=realtime+sound_seconds;}
}
static int bar(float *fraction,int *flashing) {
    if(!AW_BreathBarShown(left,settings.hold))return 0;
    *fraction=AW_BreathFraction(left,settings.hold);
    *flashing=left<=0 && ((int)(realtime*4)&1);
    return 1;
}
/* dbg breath: the state by number */
static void breath_command(void) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;float world_held=0;unsigned long held;
    load_settings();
    held=AW_CombatWorldGodHeld(&world_held);
    Con_Printf("Breath: %.1f of %.1f s left%s; head under water %s; Water Breathing %.0f\n",
               left<0?settings.hold:left,settings.hold,left<0?" (full)":"",submerged?"yes":"no",
               p?water_breathing(p):0.0f);
    /* SAVE-STATE-PARITY-73 */
    Con_Printf(" kept in the save: %s%.1f s; %lu loads took it back, %lu facts refused\n",breath_fact>0?"":"full, ",
               breath_fact>0?AW_BreathFromFact(breath_fact,settings.hold):settings.hold,breath_loads,breath_refused);
    Con_Printf(" drowning: %.0f health a second once it is gone; taken %.1f in %lu frames; sound %s\n",
               settings.suffocation,drown_damage,drown_ticks,sound_path[0]?sound_path:"none in this image");
    /* UNDERWATER-SOUND-SILENT-70 */
    if(!under_path[0])Con_Printf(" underwater loop: none in this image\n");
    else Con_Printf(" underwater loop: %s at volume %ld of 255; %s; %lu dives heard%s\n",under_path,(long)under_volume,
                    under_now?"playing (the camera is under water)":"off",under_starts,
                    under_refused?"; this dive not heard: no room to hold its sample":"");
    /* NEAR-WATER-SOUND-SILENT-70 */
    if(!(near_radius>0) || (!near_path[0][0] && !near_path[1][0]))Con_Printf(" near-water loop: none in this image\n");
    else{
        Con_Printf(" near-water loop: %s outdoors, %s indoors, volume %ld and %ld of 255; radius %.0f, %ld x %ld points\n",
                   near_path[0][0]?near_path[0]:"none",near_path[1][0]?near_path[1]:"none",(long)near_volume[0],
                   (long)near_volume[1],near_radius,(long)near_points,(long)near_points);
        Con_Printf("  now %.2f of its volume (%s; %ld terrain points under water); %s; %lu times started%s\n",near_level,
                   listener_under?"the camera under water":near_place==1?"indoors":"outdoors",(long)near_sea,
                   near_sfx && near_level>0?"playing":"off",near_starts,
                   near_refused?"; not heard now: no room to hold its sample":"");
    }
    Con_Printf(" settings %s; god mode held back %lu world damages (%.1f health) and %lu script or spell losses\n",
               settings_state==1?"from the image":"the original's values",held,world_held,AW_MwscriptGodHealthHeld());
    AW_DrownStatus();
}
/* New Game: a full breath, nothing taken (aw_reset.h) */
static void reset_breath(int new_game) {(void)new_game;left=-1;submerged=breathing=0;drown_ticks=0;drown_damage=0;sound_next=0;breath_fact=0;}
static unsigned long digest_breath(void) {return AW_ResetHash(AW_RESET_SEED,&left,sizeof(left));}
void AW_BreathInit(void) {
    aw_breath_bar=bar;
    Cmd_AddCommand("aw_breath",breath_command);
    AW_ResetRegister("breath (drowning)",reset_breath,digest_breath);
    {extern void (*aw_save_breath_loaded)(void);aw_save_breath_loaded=breath_loaded;}   /* SAVE-STATE-PARITY-73 */
    AW_DrownInit();
}
