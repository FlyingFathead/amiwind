/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_links.h"
#include "amiwind_version.h"
#include "aw_world.h"
#include "aw_maps.h"
#include "aw_clock.h"
#include "aw_npc_lod.h"
#include "aw_inspect.h"
#include "aw_vanish.h"
#include "aw_interact.h"   /* dbg lane's mark (MSQ-ASSISTED-LANE-75) */
int sb_lines;
/* aw_inspect.c: the hint and the pinned snapshot, drawn here underneath the stat bars. */
const char *(*aw_inspect_hint)(void);
int (*aw_inspect_strip)(char lines[][AW_INSPECT_LINE],int max,int width);
extern int (*aw_ui_hud_lift)(void);   /* aw_ui.c: moves the bars and boxes up by the same lift */
/* The coordinate rows start right of the weapon and magic boxes (aw_icons.c 85..127,
 * the placeholders aw_ui.c 88..140): no fill or text over them (HUD-DEBUG-STRIP-OVER-BOXES-42). */
#define HUD_RIGHT_X 144
/* Rows of the strip under the view, from the bottom: LOCAL, GLOBAL, then one more
 * coordinate row (the cell when it fits nowhere else); the full-width line above the
 * stat bars carries the title. While inspect is on, everything here moves up by
 * AW_InspectHudLift() and the inspect hint and pin lines go underneath the bars. */
#define HUD_ROW_EXTRA 24
#define HUD_LINE_BOTTOM 35
#define HUD_LINE_STEP 9
/* Set by Chim_Init: original coordinates on an active CHIM frame. */
int (*aw_chim_source)(const float *local,float *world);
/* GLOBAL position for the debug readouts: the world directory's transform,
 * else the active CHIM frame's (a disk without the world directory). */
static int view_source(const float *local,float *world) {
    if(sv.active && AW_WorldToSource(sv.name,local,world))return 1;
    return sv.active && aw_chim_source && aw_chim_source(local,world);
}
/* dbg screenshot's place line (aw_shotlog.c): the GLOBAL the HUD shows, 0 when it shows none (a room) */
int AW_HudViewSource(const float *local,float *world);
int AW_HudViewSource(const float *local,float *world) {return view_source(local,world);}
static cvar_t coords = {"_aw_debug_coords", "0", true};
static cvar_t overlays = {"_aw_debug_all", "0", true};
static cvar_t fps = {"_aw_debug_fps", "0", true};
/* The maintainer, 2026-10-29: "we need that FPS COUNTER ON BY DEFAULT IN THE dbg hud on view but so that it can also
 * be disabled separately": the counter comes with the debug HUD (1, the default) unless dbg fps off turned it off. */
static cvar_t fps_hud = {"_aw_debug_fps_hud", "1", true};
static cvar_t show_compass = {"aw_compass", "0", true};
static cvar_t hud_type = {"_aw_debug_hud_type", "2", true};
extern int AW_FpsTenths(void);
/* Exterior water at source Z=0; visibility only, not water physics. */
static cvar_t sealevel = {"_aw_debug_sealevel", "1", true};
extern cvar_t scr_showram;
extern int scr_copyeverything;
int AW_DebugOverlaysEnabled(void) {return overlays.value != 0;}
int AW_DebugCoordsEnabled(void) {return overlays.value != 0 && coords.value != 0;}
/* INSPECT-OVER-VIEWPORT-42 (the maintainer: "underneath the player stats HUD"): the bottom
 * AW_INSPECT_BOTTOM_LINES lines of the screen hold the inspect hint and pin while inspect is on
 * and screen.c has grown the strip for them; photo mode keeps its full-screen view. */
int AW_InspectHudLift(void) {
    return AW_InspectEnabled() && !AW_PhotoModeActive() && sb_lines>=AW_INSPECT_SB_LINES?AW_INSPECT_LIFT:0;
}
int AW_SeaLevelEnabled(void) {return sealevel.value != 0;}
static int debug_toggle(cvar_t *setting,char *name) {
    char *value;
    /* DBG-SUPERSPEED-62: typed bare it turns the other way (it printed the state only before), then says which */
    if(Cmd_Argc()==1) {
        Cvar_SetValue(setting->name,setting->value==0);vid.recalc_refdef=true;
        Con_Printf("%s %s\n", name,setting->value?"on":"off");return 1;
    }
    value=Cmd_Argv(1);
    if(Cmd_Argc()!=2 || (Q_strcasecmp(value,"true") && Q_strcasecmp(value,"false") &&
       Q_strcasecmp(value,"on") && Q_strcasecmp(value,"off") && strcmp(value,"1") && strcmp(value,"0"))) {
        Con_Printf("Usage: %s on/off, true/false, or 1/0\n",name);return 0;
    }
    Cvar_SetValue(setting->name, !Q_strcasecmp(value,"true") || !Q_strcasecmp(value,"on") || !strcmp(value,"1"));
    vid.recalc_refdef=true;
    return 1;
}
static void debug_coords(void) {debug_toggle(&coords,"amiwind_debug_coords");}
static void debug_all(void) {
    if(debug_toggle(&overlays,"amiwind_show_debug"))
        Cvar_SetValue(coords.name,overlays.value!=0);
}
/* DEBUG-TEXT-STREAM-SWITCH-73: dbg all and dbg status. dbg all off turns every debug display off at once: the console
 * stream (console.c), the debug HUD (aw_inspect.c), the overlays and coordinates, the FPS counter, the RAM icon and the
 * reports the engine pushes by itself (the settings below; the commands below where the build has them). The console
 * stream goes to off (level 1), or stays silent when it is (never louder). dbg all on is dbg overlay on (the overlays
 * and coordinates) with the console stream back on; the debug HUD and the pushed reports have their own commands.
 * Bare: the other way, by the overlays. The map compass (aw_compass) is a player's setting and stays as it is. */
int Con_StreamLevel(void);   /* console.c: 2 on, 1 off, 0 silent */
void Con_StreamSet(int level);
static const char *const stream_names[3]={"silent","off","on"};
void AW_InspectOff(void);
extern int con_asked_reply;
static const char *const pushed[][2]={{"aw_rcount","rcount"},{"aw_fpucount","fpucount"},{"aw_input_trace","input trace"},
    {"aw_loadtrace","loadtrace"},{"aw_combat_readout","combat readout"}};
static const char *const pushed_off[][2]={{"aw_npclod","aw_npclod show off\n"},{"aw_events","aw_events off\n"},
    {"aw_playstate","aw_playstate off\n"}};
static int switch_word(const char *s) {
    return !Q_strcasecmp((char *)s,"on") || !Q_strcasecmp((char *)s,"true") || !strcmp(s,"1")?1:
           !Q_strcasecmp((char *)s,"off") || !Q_strcasecmp((char *)s,"false") || !strcmp(s,"0")?0:-1;
}
static void debug_displays(void) {
    int on=Cmd_Argc()==1?overlays.value==0:switch_word(Cmd_Argv(1)),i;
    if(Cmd_Argc()>2 || on<0){Con_Printf("Usage: dbg all on/off\n");return;}
    if(on){
        Cvar_SetValue(overlays.name,1);Cvar_SetValue(coords.name,1);Con_StreamSet(2);vid.recalc_refdef=true;
        Con_Printf("dbg all on: the overlays, coordinates and console stream on (dbg hud and the pushed reports by their own commands)\n");
        return;
    }
    /* said first: with the console stream off the reply would not print */
    Con_Printf("dbg all off: the console stream, debug HUD, overlays, coordinates, FPS counter, RAM icon and pushed reports off\n");
    AW_InspectOff();
    Cvar_SetValue(overlays.name,0);Cvar_SetValue(coords.name,0);Cvar_SetValue(fps.name,0);Cvar_SetValue(scr_showram.name,0);
    for(i=0;i<(int)(sizeof(pushed)/sizeof(pushed[0]));i++)if(Cvar_FindVar((char *)pushed[i][0]))Cvar_SetValue((char *)pushed[i][0],0);
    for(i=0;i<(int)(sizeof(pushed_off)/sizeof(pushed_off[0]));i++)
        if(Cmd_Exists((char *)pushed_off[i][0]))Cbuf_InsertText((char *)pushed_off[i][1]);
    if(Con_StreamLevel()>1)Con_StreamSet(1);
    vid.recalc_refdef=true;scr_copyeverything=1;
}
/* dbg status: what of the debug displays is on, one short block (an asked reply: printed with the console stream off;
 * silent, to the asker's result file and the remote log only) */
static void debug_status(void) {
    char pushes[96];int i;cvar_t *v;
    pushes[0]=0;
    for(i=0;i<(int)(sizeof(pushed)/sizeof(pushed[0]));i++)if((v=Cvar_FindVar((char *)pushed[i][0]))!=NULL && v->value){
        if(pushes[0])strcat(pushes,", ");
        strcat(pushes,pushed[i][1]);
    }
    con_asked_reply++;
    Con_Printf("Debug displays (dbg all on/off):\n text: console stream %s (dbg consolestream)\n HUD: debug HUD %s (dbg hud)\n",
               stream_names[Con_StreamLevel()<0?0:Con_StreamLevel()>2?2:Con_StreamLevel()],AW_InspectEnabled()?"on":"off");
    Con_Printf(" overlays: %s, coordinates %s, FPS counter %s, RAM icon %s\n pushes: %s\n",overlays.value?"on":"off",
               coords.value?"on":"off",fps.value?"on":fps_hud.value?"with the overlays":"off",scr_showram.value?"on":"off",
               pushes[0]?pushes:"none");
    con_asked_reply--;
}
static void debug_compass(void) {
    if(debug_toggle(&show_compass,"dbg compass"))scr_copyeverything=1;
}
/* dbg fps on: always shown; dbg fps off: never, not even with the debug HUD. */
static void debug_fps(void) {if(debug_toggle(&fps,"amiwind_debug_fps"))Cvar_SetValue(fps_hud.name,fps.value!=0);}
static void debug_showfps(void) {debug_fps();}   /* DBG-SUPERSPEED-62: bare turns it the other way, as dbg fps */
static void debug_ram(void) {debug_toggle(&scr_showram,"amiwind_debug_showram");}
static void debug_sea(void) {debug_toggle(&sealevel,"amiwind_debug_sealevel");}
static void debug_hud_type(void) {
    if(Cmd_Argc()==1){Con_Printf("Debug HUD type %ld\n",(long)hud_type.value);return;}
    if(Cmd_Argc()!=2 || (strcmp(Cmd_Argv(1),"1") && strcmp(Cmd_Argv(1),"2"))){
        Con_Printf("Usage: dbg hud type 1/2\n");return;
    }
    Cvar_SetValue(hud_type.name,atoi(Cmd_Argv(1)));scr_copyeverything=1;
}
/* Original Morrowind cell for the debug HUD. Exteriors: the grid
 * cell of the GLOBAL position (8192 original units per cell, floor). Interiors:
 * the builder's stable number and the full cell ID from worldspawn keys
 * _aw_cell_int / _aw_cell_id, read once per loaded map. */
static const model_t *cell_model;
static char cell_map[64];
static long cell_number;
static char cell_id[64];
/* REST-CENSUS-NO-CELL-ID-61: a value longer than the token (a room's light grid rows, _aw_lightgrid0.., about 980
 * bytes) is read to its end and kept cut, so the keys after it are still found; the reading used to stop there, and
 * the compiled rooms (the Census and Excise Office, the prison ship), whose cell keys come after the light grid,
 * had no cell: the rest window offered Rest where the game data says no sleeping. */
static char *cell_token(char *data,char *token,int capacity) {
    int n=0;
    if(!data)return NULL;
    while(*data && (unsigned char)*data<=32)data++;
    if(!*data)return NULL;
    if(*data=='{' || *data=='}'){token[0]=*data++;token[1]=0;return data;}
    if(*data!='"')return NULL;
    data++;
    while(*data && *data!='"'){if(n<capacity-1)token[n++]=*data;data++;}
    if(*data!='"')return NULL;
    token[n]=0;return data+1;
}
static void cell_load(void) {
    char *data,key[64],value[128];int pairs=0;long n;
    /* Model slots are reused across maps: the name decides, not the pointer. */
    if(cell_model==cl.worldmodel && (!cl.worldmodel || !strncmp(cell_map,cl.worldmodel->name,sizeof(cell_map)-1)))return;
    cell_model=cl.worldmodel;cell_number=0;cell_id[0]=0;cell_map[0]=0;
    if(!cl.worldmodel || !(data=cl.worldmodel->entities))return;
    strncpy(cell_map,cl.worldmodel->name,sizeof(cell_map)-1);cell_map[sizeof(cell_map)-1]=0;
    data=cell_token(data,key,sizeof key);if(!data || strcmp(key,"{"))return;
    while((data=cell_token(data,key,sizeof key))!=NULL && strcmp(key,"}") && ++pairs<=256){
        if(!(data=cell_token(data,value,sizeof value)))break;
        if(!strcmp(key,"_aw_cell_int")){n=atol(value);cell_number=n>0 && n<100000?n:0;}
        else if(!strcmp(key,"_aw_cell_id")){strncpy(cell_id,value,sizeof(cell_id)-1);cell_id[sizeof(cell_id)-1]=0;}
    }
    if(!cell_number)cell_id[0]=0;
}
/* Exterior grid cell of a local position on this map; 0 when there is none. */
static int exterior_cell(const float *p,long *x,long *y,float *global) {
    if(!view_source(p,global))return 0;
    if(fabs(global[0])>2000000 || fabs(global[1])>2000000)return 0;
    *x=(long)floor(global[0]/8192.0);*y=(long)floor(global[1]/8192.0);return 1;
}
/* "CELL -3,-2" / "INT 412" (compact: "C -3,-2" / "I 412"); empty if unknown. */
static void cell_text(const float *p,int compact,char *out,int size) {
    long x,y;vec3_t global;
    out[0]=0;
    if(exterior_cell(p,&x,&y,global))snprintf(out,size,compact?"C %ld,%ld":"CELL %ld,%ld",x,y);
    else {cell_load();if(cell_number)snprintf(out,size,compact?"I %ld":"INT %ld",cell_number);}
}
/* Append the cell to the shorter row that still fits; full prefix first, then
 * the compact one, then the other row. Never adds a row or cuts a coordinate. */
/* extra: the third row (NULL when there is none); it takes the text only when neither
 * coordinate row has room (an empty extra row without the leading space). */
static int place_extra(char *extra,int size,const char *text,int limit) {
    int n;
    if(!extra || !text[0])return 0;
    n=(int)strlen(extra)+(extra[0]?1:0)+(int)strlen(text);
    if(n>limit || n>=size)return 0;
    if(extra[0])strcat(extra," ");
    strcat(extra,text);return 1;
}
static void place_cell(char *a,char *b,char *extra,int size,const float *p,int limit) {
    char text[24];char *rows[2];int compact,i;
    rows[0]=strlen(a)<=strlen(b)?a:b;rows[1]=rows[0]==a?b:a;
    for(compact=0;compact<2;compact++){
        cell_text(p,compact,text,sizeof text);if(!text[0])return;
        for(i=0;i<2;i++)if((int)(strlen(rows[i])+1+strlen(text))<=limit &&
                           (int)(strlen(rows[i])+1+strlen(text))<size){
            strcat(rows[i]," ");strcat(rows[i],text);return;
        }
    }
    cell_text(p,0,text,sizeof text);
    if(!place_extra(extra,size,text,limit)){cell_text(p,1,text,sizeof text);place_extra(extra,size,text,limit);}
}
/* "NOCLIP: ON" / "FLY: ON", "GOD: ON" and "VANISH: ON" while the local player has that cheat
 * (compact: "NOCLIP" / "FLY" / "GOD" / "VANISH"); empty otherwise. Each mark shows its own switch: vanish (DBG-VANISH-72)
 * adds its word and never shows as god or noclip. */
static void cheat_text(int compact,char *out,int size) {
    edict_t *e;const char *move=NULL;
    out[0]=0;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return;
    e=svs.clients[0].edict;
    if(e->v.movetype==MOVETYPE_NOCLIP)move="NOCLIP";
    else if(e->v.movetype==MOVETYPE_FLY)move="FLY";
    if(move)snprintf(out,size,compact?"%s":"%s: ON",move);
    if((int)e->v.flags & FL_GODMODE)
        snprintf(out+strlen(out),size-(int)strlen(out),compact?"%sGOD":"%sGOD: ON",out[0]?" ":"");
    if(AW_Vanished(e))
        snprintf(out+strlen(out),size-(int)strlen(out),compact?"%sVANISH":"%sVANISH: ON",out[0]?" ":"");
}
/* Same rule as the cell: the shorter row that still fits, full text first. */
static void place_cheats(char *a,char *b,char *extra,int size,int limit) {
    char text[32];char *rows[2];int compact,i;
    rows[0]=strlen(a)<=strlen(b)?a:b;rows[1]=rows[0]==a?b:a;
    for(compact=0;compact<2;compact++){
        cheat_text(compact,text,sizeof text);if(!text[0])return;
        for(i=0;i<2;i++)if((int)(strlen(rows[i])+1+strlen(text))<=limit &&
                           (int)(strlen(rows[i])+1+strlen(text))<size){
            strcat(rows[i]," ");strcat(rows[i],text);return;
        }
    }
    cheat_text(0,text,sizeof text);
    if(!place_extra(extra,size,text,limit)){cheat_text(1,text,sizeof text);place_extra(extra,size,text,limit);}
}
/* MSQ-ASSISTED-LANE-75: "LANE: ASSISTED" (compact "ASSISTED") while dbg lane is assisted (aw_interact.h): its walks
 * that stop are teleported, which stands in for the player as plainly as god or noclip, so a still of such a run shows
 * it. Placed after the cheats by the same rule, as a text of its own: joined to theirs, "NOCLIP GOD ASSISTED" beside
 * a global row of 39 characters is 59 of a 376-pixel strip's 56 (no third row), and noclip and god would be left out
 * with it (tests/aga_hud_test.c) */
static void place_lane(char *a,char *b,char *extra,int size,int limit) {
    static const char *const words[2]={"LANE: ASSISTED","ASSISTED"};
    char *rows[2];int compact,i,n;
    if(!AW_INTERACT_LANE_ASSISTED())return;
    rows[0]=strlen(a)<=strlen(b)?a:b;rows[1]=rows[0]==a?b:a;
    for(compact=0;compact<2;compact++)
        for(i=0;i<2;i++){
            n=(int)strlen(rows[i])+1+(int)strlen(words[compact]);
            if(n<=limit && n<size){strcat(rows[i]," ");strcat(rows[i],words[compact]);return;}
        }
    if(!place_extra(extra,size,words[0],limit))place_extra(extra,size,words[1],limit);
}
/* REST-WAIT-59 (aw_wait.c): the player's original cell: 1 an exterior grid cell (X, Y and its region's name, NULL when
 * unknown), 2 an interior (its cell ID into ID), 0 unknown. */
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region) {
    vec3_t global;
    *region=NULL;if(size>0)id[0]=0;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return 0;
    if(exterior_cell(svs.clients[0].edict->v.origin,x,y,global)){*region=AW_RegionNameAt(global);return 1;}
    cell_load();
    if(!cell_number || size<1)return 0;
    strncpy(id,cell_id,size-1);id[size-1]=0;return 2;
}
/* DIVINE-ALMSIVI-INTERVENTION-74 (aw_spellmark.c): the loaded room's stable interior number, the one the debug HUD
 * shows as INT N (_aw_cell_int, tools/cell_numbers.py); 0 when the map has none */
/* DIVINE-ALMSIVI-INTERVENTION-74 (aw_spellmark.c): the loaded room's stable interior number (_aw_cell_int), 0 when
 * none. Declared here and by its caller, not in quakedef.h, which CHIM world stages key. */
long AW_HudRoomNumber(void);
long AW_HudRoomNumber(void) {
    cell_load();
    return cell_number;
}
static void debug_cell(void) {
    long x,y;vec3_t global;vec_t *p;
    if(cls.state!=ca_connected){Con_Printf("Cell: no scene loaded.\n");return;}
    p=cl_entities[cl.viewentity].origin;
    if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict)p=svs.clients[0].edict->v.origin;
    if(exterior_cell(p,&x,&y,global)){
        const char *region=AW_RegionNameAt(global);
        Con_Printf("Cell: CELL %ld,%ld (exterior grid; global %ld %ld) / %s / scene %s\n",x,y,
                   (long)global[0],(long)global[1],region?region:"region unavailable",sv.active?sv.name:"?");
        return;
    }
    cell_load();
    if(cell_number)Con_Printf("Cell: INT %ld = \"%s\" / map %s\n",cell_number,cell_id,sv.active?sv.name:"?");
    else Con_Printf("Cell: unknown for map %s (no exterior transform, no cell number).\n",sv.active?sv.name:"?");
}
void Sbar_Init(void) {
    Cvar_RegisterVariable(&coords);Cvar_RegisterVariable(&overlays);
    Cvar_RegisterVariable(&sealevel);
    Cvar_RegisterVariable(&fps);
    Cvar_RegisterVariable(&hud_type);
    Cvar_RegisterVariable(&show_compass);
    Cvar_RegisterVariable(&fps_hud);
    Cmd_AddCommand("amiwind_debug_compass",debug_compass);
    Cmd_AddCommand("aw_debug_hud_type",debug_hud_type);
    Cmd_AddCommand("amiwind_debug_coords",debug_coords);Cmd_AddCommand("amiwind_debug_all",debug_all);
    Cmd_AddCommand("amiwind_show_debug",debug_all);
    Cmd_AddCommand("amiwind_debug_showram",debug_ram);
    Cmd_AddCommand("amiwind_debug_sealevel",debug_sea);
    Cmd_AddCommand("amiwind_debug_fps",debug_fps);Cmd_AddCommand("amiwind_debug_showfps",debug_showfps);
    Cmd_AddCommand("aw_cell",debug_cell);
    Cmd_AddCommand("aw_debug_displays",debug_displays);Cmd_AddCommand("aw_debug_status",debug_status);   /* dbg all, dbg status */
    aw_ui_hud_lift=AW_InspectHudLift;
}
void Sbar_Changed(void) {}
static int current_region(const char **region) {
    vec3_t source;*region=NULL;
    if(cls.state!=ca_connected || !sv.active || svs.maxclients!=1 ||
       !svs.clients || !svs.clients[0].edict ||
       !AW_WorldToSource(sv.name,svs.clients[0].edict->v.origin,source))return 0;
    *region=AW_RegionNameAt(source);return 1;
}
static const char *directions[]={"N","NE","E","SE","S","SW","W","NW"};
static int compass_heading(void) {
    /* Runtime +Y is source north; engine yaw zero points east. */
    return (int)anglemod(90-cl.viewangles[YAW]+360);
}
/* Characters a right-aligned row may hold: from the right margin to the column start. */
static int column_limit(void) {
    int left=AW_PhotoModeActive()?8:HUD_RIGHT_X,limit=(vid.width-8-left)/4;
    return limit>0?limit:0;
}
static void coordinate_line(char *line,int y) {
    int limit=column_limit();
    if(limit<=0 || !line[0])return;
    if((int)strlen(line)>limit){line[limit]=0;if(limit>=3)memcpy(line+limit-3,"...",3);}
    AW_SmallString(vid.width-8-(int)strlen(line)*4,y,line);
}
static int compass_visible(void) {
    return show_compass.value && cls.state==ca_connected && key_dest==key_game && !AW_GalleryActive();
}
static void compass(void) {
    char line[96];int heading,limit;const char *region=NULL;
    if(!compass_visible())return;
    heading=compass_heading();
    current_region(&region);
    snprintf(line,sizeof(line),"%s %03ld / REGION: %s",directions[((heading+22)/45)&7],
             (long)heading,region?region:"unavailable");
    limit=column_limit();if(limit>95)limit=95;
    if((int)strlen(line)>limit){line[limit]=0;if(limit>=3)memcpy(line+limit-3,"...",3);}
    AW_SmallString(vid.width-8-(int)strlen(line)*4,vid.height-26-AW_InspectHudLift(),line);
    scr_copyeverything=1;
}
/* Full-width lines above the stat bars (the strip under the view) for the title. The
 * strip's top line stays free for object names. 0 when the strip has no room for them
 * (full-screen views keep the title at the top, as before). */
static int strip_slots(int lift) {
    int n=0,y;
    if(AW_PhotoModeActive() || sb_lines<48)return 0;
    for(y=(int)vid.height-HUD_LINE_BOTTOM-lift;y>=(int)vid.height-sb_lines+12;y-=HUD_LINE_STEP)n++;
    return n;
}
/* INSPECT-OVER-VIEWPORT-42: the hint on the first line under the bars, then up to three
 * lines of the packed pin, down to the bottom of the screen, in the console font. */
static void inspect_lines(int lift) {
    char pins[AW_INSPECT_BOTTOM_LINES-1][AW_INSPECT_LINE];const char *hint;int i,n=0,y=vid.height-lift+1;
    if(!lift)return;
    hint=aw_inspect_hint?aw_inspect_hint():NULL;
    if(hint)AW_SmallString(8,y,hint);
    if(aw_inspect_strip)n=aw_inspect_strip(pins,AW_INSPECT_BOTTOM_LINES-1,(vid.width-16)/4);
    if(n>AW_INSPECT_BOTTOM_LINES-1)n=AW_INSPECT_BOTTOM_LINES-1;
    for(i=0;i<n;i++)AW_SmallString(8,y+(i+1)*AW_INSPECT_LINE_STEP,pins[i]);
    scr_copyeverything=1;
}
static void strip_text(int x,int y,char *s,int font) {
    if(font==8)Draw_String(x,y,s);else AW_SmallString(x,y,s);
}
/* HUD-FPS-NEEDS-DBG-HUD-56 (the maintainer: "it's only showing the dbg fps on whenever you have already
 * dbg hud on" / "also be on during the vanity camera shoots" / "only appear on the top left or bottom left
 * corner of the entire available screen"): small, in the bottom-left corner of the whole screen, on the
 * HUD's black (255: palette 0 drew the Halloween bench's box white on Amiberry, no number readable).
 * The Halloween bench draws the same corner. */
void AW_FpsCorner(void) {
    char line[32];int n=AW_FpsTenths();
    if(!vid.buffer)return;
    sprintf(line,"FPS:%ld.%ld",(long)(n/10),(long)(n%10));
    Draw_Fill(0,vid.height-8,(int)strlen(line)*4+4,8,255);
    AW_SmallString(2,vid.height-7,line);
    scr_copyeverything=1;
}
/* screen.c, after everything else but the console: dbg fps is its own switch, in every view (the vanity
 * orbit too, without dbg hud); photo mode hides it unless Ctrl+H brings the HUD back. */
void AW_FpsDraw(void) {
    if(key_dest==key_console)return;
    if(!fps.value && !(fps_hud.value && AW_DebugOverlaysEnabled()))return;
    if(AW_PhotoModeActive() && !AW_DebugOverlaysEnabled())return;
    AW_FpsCorner();
}
int AW_TravelBoxUp(void);   /* aw_scene.c: the travel box is drawn (TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73) */
void Sbar_Draw(void) {
    char title[128];const char *region;int limit,width=hud_type.value==1?8:4,slots,lift;
    if(key_dest==key_console)return;
    /* DIALOGUE-BACKDROP-HUD-60: the dialogue screen stands on plain black: no status bars, compass or names behind it
     * (the debug lines below stay for checks) */
    /* (the light test corridor draws no status bar at all: screen.c SCR_AWFullView, LIGHTTEST-MAP-67) */
    if(!(aw_ui_dialogue_backdrop && aw_ui_dialogue_backdrop())){
        AW_UIHud();
        compass();
        /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: no names behind the travel box either (AW_UIHud paints only the strip there;
         * the compass is off in the menu) */
        if(!AW_TravelBoxUp())AW_NpcLodDrawLabels();
    }
    /* Its strip replaces the bottom HUD. Photo mode hides it like everything
     * else over the view; Ctrl+H (dbg hud) brings it back with the debug HUD.
     * Its keys keep working while hidden (AW_WaitKey). */
    if((!AW_PhotoModeActive() || AW_DebugOverlaysEnabled()) && AW_LightGalleryDraw())return;
    if(!AW_DebugOverlaysEnabled())return;
    if(current_region(&region))
    {
        /* the land the map lies on (aw_maps.h AW_IslandOf), then the region in it without the land's name again
         * (AW_RegionInLand: "Solstheim / Brodir Grove Region") */
        const char *land=AW_IslandOf(sv.name);region=AW_RegionInLand(land,region);
        snprintf(title,sizeof(title),"AmiWind v" AMIWIND_VERSION "%s %s / %s",AW_RecorderSuffix(),land,
                 region?region:"Region unavailable");
    }
    else
        snprintf(title,sizeof(title),"AmiWind v" AMIWIND_VERSION "%s / %s",AW_RecorderSuffix(),cl.levelname[0]?cl.levelname:"Location unavailable");
    limit=(vid.width-16)/width;if(limit<0)limit=0;if(limit>127)limit=127;
    if((int)strlen(title)>limit){title[limit]=0;if(limit>=3)memcpy(title+limit-3,"...",3);}
    /* HUD-NOTIFY-OVERLAP-31: the title sits under the view (never over it or over
     * the console's notify lines at the top), above the stat bars. */
    lift=AW_InspectHudLift();
    slots=strip_slots(lift);
    if(slots){strip_text(8,vid.height-HUD_LINE_BOTTOM-lift,title,width);scr_copyeverything=1;}
    else strip_text(8,8+AW_RecorderLineShown(),title,width);   /* below the recorder's line (GAME-RECORDER-61) */
    inspect_lines(lift);
    if(AW_DebugCoordsEnabled() && cls.state==ca_connected && cl.viewentity>0 && cl.viewentity<MAX_EDICTS) {
        char line[80],second[80],extra[80],clock[16];vec_t *p=cl_entities[cl.viewentity].origin;vec3_t global;
        int year,month,day,hour,minute,heading,rows3;
        /* Report the simulated player in local play, before view interpolation. */
        if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict)
            p=svs.clients[0].edict->v.origin;
        /* A third row above GLOBAL/LOCAL when the strip has room and the compass
         * (the same place) is off: the cell when it fits nowhere else. */
        rows3=!AW_PhotoModeActive() && sb_lines>=HUD_ROW_EXTRA+8 && !compass_visible();
        extra[0]=0;
        /* Compact console-font rows right of the weapon/magic boxes, never over them.
         * Photo mode has no bars and a full-screen view: the strip spans the
         * whole width (PHOTO-DEBUG-STRIP-33). */
        if(AW_PhotoModeActive())Draw_Fill(0,vid.height-18,vid.width,18,255);
        else Draw_Fill(HUD_RIGHT_X,vid.height-lift-(rows3?HUD_ROW_EXTRA+2:18),vid.width-HUD_RIGHT_X,rows3?HUD_ROW_EXTRA+2:18,255);
        if(view_source(p,global))
            snprintf(line,sizeof(line),"GLOBAL XYZ: %ld %ld %ld",(long)global[0],(long)global[1],(long)global[2]);
        else strcpy(line,"GLOBAL XYZ: N/A (interior)");  /* short, so the clock fits (HUD-INTERIOR-CLOCK-CUT-54) */
        if(hud_type.value!=1){
            strcpy(clock," TIME --:--");
            if(AW_ClockEnsure()){
                AW_ClockDate(&year,&month,&day,&hour,&minute);
                snprintf(clock,sizeof(clock)," TIME %02d:%02d",hour,minute);
            }
            strncat(line,clock,sizeof(line)-strlen(line)-1);
        }
        if(hud_type.value==1)
            snprintf(second,sizeof(second),"LOCAL XYZ: %ld %ld %ld DEG:%ld P:%ld",(long)p[0],(long)p[1],(long)p[2],
                (long)anglemod(cl.viewangles[YAW]),(long)cl.viewangles[PITCH]);
        else {
            heading=compass_heading();
            snprintf(second,sizeof(second),"LOCAL XYZ: %ld %ld %ld %s %03ld P:%ld",(long)p[0],(long)p[1],(long)p[2],
                directions[((heading+22)/45)&7],(long)heading,(long)cl.viewangles[PITCH]);
        }
        /* The original cell goes on the end of the shorter row, else on the third row. */
        place_cell(line,second,rows3?extra:NULL,sizeof(line),p,column_limit());
        /* Noclip, fly and god mode while active (owner request). */
        place_cheats(line,second,rows3?extra:NULL,sizeof(line),column_limit());
        place_lane(line,second,rows3?extra:NULL,sizeof(line),column_limit());   /* MSQ-ASSISTED-LANE-75 */
        if(rows3)coordinate_line(extra,vid.height-lift-HUD_ROW_EXTRA);
        coordinate_line(line,vid.height-lift-16);
        coordinate_line(second,vid.height-lift-8);
        /* This strip is outside scr_vrect; the normal viewport-only update
         * would leave its old pixels on the Amiga screen. */
        scr_copyeverything=1;
    } else if(!AW_PhotoModeActive())AW_SmallString(HUD_RIGHT_X,vid.height-lift-8,"WASD / F10 console");
}
void Sbar_IntermissionOverlay(void) {}
void Sbar_FinaleOverlay(void) {}
void Sbar_DeathmatchOverlay(void) {}
