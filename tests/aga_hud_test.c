/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include <assert.h>
#include "aw_inspect.h"
#include "aw_interact.h"
static int hud_draws,label_draws;
/* MSQ-ASSISTED-LANE-75: dbg lane (aw_interact.c's; here the test's switch) */
static int lane_on;int AW_InteractLaneAssisted(void){return lane_on;}
void AW_UIHud(void){hud_draws++;}
void AW_NpcLodDrawLabels(void){label_draws++;}
/* DIALOGUE-BACKDROP-HUD-60: aw_ui.c's hook, set by aw_dialwin.c while the dialogue window is open */
int (*aw_ui_dialogue_backdrop)(void);
static int talking;static int dialogue_open(void){return talking;}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: aw_scene.c's travel box, up while the test says so */
static int travel_up;int AW_TravelBoxUp(void){return travel_up;}
static int photo_mode;int AW_PhotoModeActive(void){return photo_mode;}
static int fill_x=-1,fill_w=-1,hint_draws;
/* aw_inspect.c / aw_ui.c (INSPECT-OVER-VIEWPORT-42). */
static int inspect_on;int AW_InspectEnabled(void){return inspect_on;}
int (*aw_ui_hud_lift)(void);
int AW_Interior(void){return 0;}
int AW_FpsTenths(void){return 123;}
static int clock_ok=1,clock_hour=23,clock_minute=59;
int AW_ClockEnsure(void){return clock_ok;}
void AW_ClockDate(int *y,int *m,int *d,int *h,int *n){
 *y=427;*m=8;*d=16;*h=clock_hour;*n=clock_minute;
}
int fps_draws;
float anglemod(float v){return v-floorf(v/360)*360;}
int AW_GalleryActive(void){return 0;}
/* The CHIM Balmora frame: centre -20480 -12288 (aw_hud.c owns the hook). */
extern int (*aw_chim_source)(const float *,float *);
static int chim_source(const float *p,float *world){world[0]=p[0]*4-20480;world[1]=p[1]*4-12288;world[2]=p[2]*4;return 1;}
int AW_WorldToSource(const char *name,const float *p,float *world){
 int i;if(strcmp(name,"seyda"))return 0;
 for(i=0;i<3;i++)world[i]=p[i]*4;world[0]-=11264;world[1]-=71680;return 1;
}
const char *AW_RegionNameAt(const float *p){return "Bitter Coast Region";}
keydest_t key_dest;
viddef_t vid;
int scr_copyeverything;
client_state_t cl;
client_static_t cls;
server_t sv;
server_static_t svs;
entity_t cl_entities[MAX_EDICTS];
cvar_t scr_showram={"showram","0"};
cvar_t *settings[8];int settings_count;
void (*cell_command)(void),(*command)(void),(*master)(void),(*ram)(void),(*sea)(void),(*fps)(void),(*hud_type)(void),(*compass_command)(void);
void (*displays)(void),(*status_command)(void);   /* dbg all, dbg status (DEBUG-TEXT-STREAM-SWITCH-73) */
int argc=2,fill_y=-1,text_y=-1,text_x=-1;
char *arg="on",last[128],title[128];
int Cmd_Argc(void) {return argc;}
char *Cmd_Argv(int n) {return arg;}
static char printed[256];
/* DEBUG-TEXT-STREAM-SWITCH-73: console.c's stream switch and asked replies, aw_inspect.c's off, the pushed reports'
 * settings (two of them here) and the commands of a build that has them (dbg events here) */
int con_asked_reply;static int last_asked,stream=2,inspect_offs;static char all_printed[1024],queued_text[256];
int Con_StreamLevel(void){return stream;}   /* 2 on, 1 off, 0 silent */
void Con_StreamSet(int level){assert(level>=0 && level<=2);stream=level;}
void AW_InspectOff(void){inspect_offs++;inspect_on=0;}
static cvar_t rcount={"aw_rcount","0"},readout={"aw_combat_readout","1"};
cvar_t *Cvar_FindVar(char *n){return !strcmp(n,rcount.name)?&rcount:!strcmp(n,readout.name)?&readout:NULL;}
qboolean Cmd_Exists(char *n){return !strcmp(n,"aw_events") || !strcmp(n,"aw_playstate");}
void Cbuf_InsertText(char *t){assert(strlen(queued_text)+strlen(t)<sizeof queued_text);strcat(queued_text,t);}
void Con_Printf(char *fmt,...) {
 va_list v;va_start(v,fmt);vsnprintf(printed,sizeof printed,fmt,v);va_end(v);last_asked=con_asked_reply;
 if(strlen(all_printed)+strlen(printed)<sizeof all_printed)strcat(all_printed,printed);
}
static int light_gallery,light_draws;
int AW_LightGalleryDraw(void){if(!light_gallery)return 0;light_draws++;return 1;}
int Q_strcasecmp(char *a,char *b) {return strcasecmp(a,b);}
void Cvar_RegisterVariable(cvar_t *p) {settings[settings_count++]=p;p->value=atof(p->string);}
void Cvar_SetValue(char *name,float v) {int i;if(!strcmp(name,"showram")){scr_showram.value=v;return;}
 if(Cvar_FindVar(name)){Cvar_FindVar(name)->value=v;return;}for(i=0;i<settings_count;i++)if(!strcmp(name,settings[i]->name)){settings[i]->value=v;return;}assert(0);}
void Cmd_AddCommand(char *name,void (*fn)(void)) {if(!strcmp(name,"aw_cell"))cell_command=fn;else if(!strcmp(name,"amiwind_debug_compass"))compass_command=fn;else if(!strcmp(name,"amiwind_debug_coords"))command=fn;else if(!strcmp(name,"amiwind_show_debug"))master=fn;else if(!strcmp(name,"amiwind_debug_showram"))ram=fn;else if(!strcmp(name,"amiwind_debug_sealevel"))sea=fn;else if(!strcmp(name,"amiwind_debug_fps"))fps=fn;else if(!strcmp(name,"aw_debug_hud_type"))hud_type=fn;
 else if(!strcmp(name,"aw_debug_displays"))displays=fn;else if(!strcmp(name,"aw_debug_status"))status_command=fn;}
/* HUD-FPS-NEEDS-DBG-HUD-56: the FPS box sits in the bottom-left corner of the whole screen, on black (255). */
static int fps_box(int x,int y,int w,int h,int c) {return x==0 && y==(int)vid.height-8 && w==(int)strlen("FPS:12.3")*4+4 && h==8 && c==255;}
void Draw_Fill(int x,int y,int w,int h,int c) {int lift=AW_InspectHudLift();if(fps_box(x,y,w,h,c))return;fill_y=y;fill_x=x;fill_w=w;if(y+h==vid.height-lift)assert(photo_mode?x==0 && w==vid.width:x==144 && w==vid.width-144);assert(y+h==vid.height-lift);}
void Draw_String(int x,int y,char *s) {text_x=x;text_y=y;strcpy(last,s);assert(strncmp(s,"FPS",3));}
static int small_draws,compass_draws,strip_draws,top_draws;static char global_line[80],local_line[80],bearing[96],extra_line[80],strip_line[4][AW_INSPECT_LINE],inspect_line[AW_INSPECT_LINE];
/* HUD-DEBUG-STRIP-OVER-BOXES-42 / HUD-NOTIFY-OVERLAP-31: with a strip (sb_lines) nothing is drawn
 * inside the view, and right-column text never reaches the weapon/magic boxes (x < 144).
 * INSPECT-OVER-VIEWPORT-42: while inspect is on, the stat bars (aw_ui.c) and everything here move
 * up by the lift; the inspect lines are the only text in the bottom lift pixels, under the bars. */
void AW_SmallString(int x,int y,const char *s){
 int lift=AW_InspectHudLift();
 if(!strncmp(s,"FPS:",4)){assert(!strcmp(s,"FPS:12.3") && x==2 && y==(int)vid.height-7);fps_draws++;return;}
 if(sb_lines)assert(y>=vid.height-sb_lines);
 if(y==8){assert(x==8 && !sb_lines);strcpy(title,s);small_draws++;top_draws++;return;}
 if(lift && y>=vid.height-lift){ /* underneath the bars: the hint, then the pin lines */
  assert(x==8 && y+7<=vid.height && (int)strlen(s)*4<=vid.width-16);
  if(y==vid.height-lift+1)strcpy(inspect_line,s);
  else{assert((y-(vid.height-lift+1))%AW_INSPECT_LINE_STEP==0);strcpy(strip_line[strip_draws++&3],s);}
  return;
 }
 if(x==8 && y<vid.height-26-lift){ /* the full-width line above the stat bars */
  assert(sb_lines>=48 && y+7<vid.height-26-lift && (int)strlen(s)*4<=vid.width-16);
  assert(!strncmp(s,"AmiWind v",9));strcpy(title,s);small_draws++;
  return;
 }
 if(!strcmp(s,"WASD / F10 console")){assert(x>=144);hint_draws++;return;}
 assert(x>=(photo_mode?8:144) && x+(int)strlen(s)*4<=vid.width-8);
 y+=lift;
 if(y==174){strcpy(bearing,s);compass_draws++;}
 else if(y==176)strcpy(extra_line,s);
 else if(y==184)strcpy(global_line,s);
 else if(y==192)strcpy(local_line,s);
 else assert(0);
}
static const char *inspect_hint;static int inspect_rows;
static const char *hint_hook(void){return inspect_hint;}
static int strip_hook(char lines[][AW_INSPECT_LINE],int max,int width){
 int i;assert(max==AW_INSPECT_BOTTOM_LINES-1 && width==(vid.width-16)/4);
 for(i=0;i<inspect_rows && i<max;i++)snprintf(lines[i],AW_INSPECT_LINE,"PIN ROW %d",i);
 return i;
}
int main(void) {
 client_t local;edict_t player;
 Sbar_Init();assert(!AW_DebugCoordsEnabled() && !AW_DebugOverlaysEnabled());
 assert(aw_ui_hud_lift==AW_InspectHudLift && !AW_InspectHudLift());
 assert(compass_command && settings_count==7 && !strcmp(settings[5]->name,"aw_compass"));
 assert(!strcmp(settings[6]->name,"_aw_debug_fps_hud") && settings[6]->value==1); /* the FPS comes with dbg hud */
 assert(settings[5]->archive && settings[5]->value==0);
 vid.width=376;vid.height=200;cls.state=ca_connected;key_dest=key_game;
 Sbar_Draw();assert(compass_draws==0); /* Default is hidden, even in gameplay. */
 arg="on";master();Sbar_Draw();assert(compass_draws==0); /* Independent switch. */
 small_draws=0;arg="on";compass_command();
 arg="on";master();assert(AW_DebugOverlaysEnabled() && AW_DebugCoordsEnabled());
 assert(AW_SeaLevelEnabled());arg="off";sea();assert(!AW_SeaLevelEnabled());arg="on";sea();
 command();assert(AW_DebugCoordsEnabled() && vid.recalc_refdef);
 vid.width=376;vid.height=200;cls.state=ca_connected;cl.viewentity=1;
 cl_entities[1].origin[0]=-12;cl_entities[1].origin[1]=42;cl_entities[1].origin[2]=66;
 Sbar_Draw();assert(fill_y==182 && !strcmp(bearing,"E 090 / REGION: unavailable"));
 assert(small_draws==1);arg="1";hud_type();Sbar_Draw();assert(small_draws==1);arg="2";hud_type();Sbar_Draw();assert(small_draws==2);
 assert(!strcmp(local_line,"LOCAL XYZ: -12 42 66 E 090 P:0") && scr_copyeverything);
 assert(strstr(global_line,"GLOBAL XYZ: N/A (interior)"));
 memset(&local,0,sizeof(local));memset(&player,0,sizeof(player));
 sv.active=true;strcpy(sv.name,"seyda");svs.maxclients=1;svs.clients=&local;local.edict=&player;
 player.v.movetype=MOVETYPE_NONE;player.v.flags=0;
 player.v.origin[0]=540;player.v.origin[1]=-200;player.v.origin[2]=65;
 Sbar_Draw();assert(!strcmp(local_line,"LOCAL XYZ: 540 -200 65 E 090 P:0 CELL -2,-9"));
 assert(!strcmp(global_line,"GLOBAL XYZ: -9104 -72480 260 TIME 23:59"));
 assert(strstr(title," Vvardenfell / Bitter Coast Region") && !strncmp(title,"AmiWind v",9));
 player.v.origin[0]=497;Sbar_Draw();assert(!strcmp(local_line,"LOCAL XYZ: 497 -200 65 E 090 P:0 CELL -2,-9"));
 /* noclip / god mode on the same rows while active, gone when off. */
 player.v.movetype=MOVETYPE_NOCLIP;Sbar_Draw();
 assert(strstr(global_line,"NOCLIP: ON") || strstr(local_line,"NOCLIP: ON"));
 player.v.flags=FL_GODMODE;Sbar_Draw();
 assert(strstr(local_line,"NOCLIP GOD") || strstr(global_line,"NOCLIP GOD") ||
        strstr(local_line,"NOCLIP: ON GOD: ON") || strstr(global_line,"NOCLIP: ON GOD: ON"));
 player.v.movetype=MOVETYPE_NONE;player.v.flags=0;Sbar_Draw();
 assert(!strstr(global_line,"NOCLIP") && !strstr(local_line,"NOCLIP") && !strstr(local_line,"GOD") && !strstr(global_line,"GOD"));
 /* MSQ-ASSISTED-LANE-75: the assisted lane marked on the same rows, "LANE: ASSISTED" where it fits whole; with noclip
  * and god on too, all three still shown (one text with the cheats' would fit neither row: "NOCLIP GOD ASSISTED"
  * beside the 39 characters of the global row is 59 of the strip's 56); the honest lane, no mark */
 assert(strlen(global_line)==39 && strlen(local_line)==43);
 lane_on=1;Sbar_Draw();
 assert(strstr(global_line," LANE: ASSISTED") && !strstr(local_line,"ASSISTED"));
 player.v.movetype=MOVETYPE_NOCLIP;player.v.flags=FL_GODMODE;Sbar_Draw();
 assert(strstr(global_line," NOCLIP GOD") && strstr(local_line," ASSISTED") && !strstr(local_line,"LANE:"));
 lane_on=0;Sbar_Draw();
 assert(strstr(global_line," NOCLIP GOD") && !strstr(global_line,"ASSISTED") && !strstr(local_line,"ASSISTED"));
 player.v.movetype=MOVETYPE_NONE;player.v.flags=0;Sbar_Draw();
 assert(!strstr(global_line,"ASSISTED") && !strstr(local_line,"ASSISTED") && !strstr(global_line,"NOCLIP"));
 /* V2 carries the clock and all eight compass headings even if the separate
  * compass is disabled; V1 retains its legacy raw engine yaw and no clock. */
 {
  int i;const char *expected[]={"N 000","NE 045","E 090","SE 135","S 180","SW 225","W 270","NW 315"};
  arg="off";compass_command();
  for(i=0;i<8;i++){cl.viewangles[YAW]=90-i*45;Sbar_Draw();assert(strstr(local_line,expected[i]));}
  clock_hour=0;clock_minute=0;Sbar_Draw();assert(strstr(global_line,"TIME 00:00"));
  clock_hour=9;clock_minute=7;Sbar_Draw();assert(strstr(global_line,"TIME 09:07"));
  clock_ok=0;Sbar_Draw();assert(strstr(global_line,"TIME --:--"));clock_ok=1;
  cl.viewangles[YAW]=0;arg="1";hud_type();Sbar_Draw();
  assert(!strcmp(local_line,"LOCAL XYZ: 497 -200 65 DEG:0 P:0"));assert(!strstr(global_line,"TIME"));
  /* V1: the GLOBAL row is now the shorter one, so the cell goes there. */
  assert(!strcmp(global_line,"GLOBAL XYZ: -9276 -72480 260 CELL -2,-9"));
  arg="2";hud_type();Sbar_Draw();assert(strstr(local_line,"E 090"));
  player.v.origin[0]=10000000;player.v.origin[1]=-10000000;Sbar_Draw();
  assert(strlen(global_line)<=54 && strlen(local_line)<=54);
  assert(!strstr(global_line,"CELL") && !strstr(local_line,"CELL")); /* outside the world: no cell */
  player.v.origin[0]=497;player.v.origin[1]=-200;arg="on";compass_command();
 }

 /* A disk without the world directory (MiniWind): the active CHIM frame
  * gives the GLOBAL row and the cell; no frame, no transform. */
 {
  strcpy(sv.name,"balmora");player.v.origin[0]=1023.75f;player.v.origin[1]=-200;
  Sbar_Draw();assert(strstr(global_line,"N/A (interior)") && !strstr(local_line,"CELL"));
  aw_chim_source=chim_source;Sbar_Draw();
  assert(!strncmp(global_line,"GLOBAL XYZ: -16385 -13088 260",29) && !strcmp(local_line+strlen(local_line)-11," CELL -3,-2"));
  player.v.origin[0]=1024;Sbar_Draw();assert(!strcmp(local_line+strlen(local_line)-11," CELL -2,-2"));
  aw_chim_source=NULL;strcpy(sv.name,"seyda");player.v.origin[0]=497;
 }
 /* Original cell readout: the exterior grid cell (floor of global/8192) on both sides
  * of zero and exactly on the cell edges, the compact form when the full one
  * does not fit, and the interior number from worldspawn keys. */
 {
  int i;const struct {float x,y;const char *cell;} edge[]={
   {768,-200,"CELL -1,-9"},      /* global x -8192: first unit of cell -1 */
   {767.75f,-200,"CELL -2,-9"},  /* global x -8193 */
   {2816,-200,"CELL 0,-9"},      /* global x 0 */
   {2815.75f,-200,"CELL -1,-9"}, /* global x -1 */
   {4863.75f,-200,"CELL 0,-9"},  /* global x 8191 */
   {4864,-200,"CELL 1,-9"},      /* global x 8192 */
   {497,-512,"CELL -2,-9"},      /* global y -73728: first unit of cell -9 */
   {497,-512.25f,"CELL -2,-10"}, /* global y -73729 */
   {497,17920,"CELL -2,0"},      /* global y 0 */
   {497,17919.75f,"CELL -2,-1"}};/* global y -1 */
  char want[64];
  for(i=0;i<(int)(sizeof edge/sizeof edge[0]);i++){
   player.v.origin[0]=edge[i].x;player.v.origin[1]=edge[i].y;Sbar_Draw();
   snprintf(want,sizeof want," %s",edge[i].cell);
   assert(strlen(local_line)>=strlen(want) && !strcmp(local_line+strlen(local_line)-strlen(want),want));
   assert(!strstr(global_line,"CELL"));
  }
  /* A narrow screen: the full form no longer fits the shorter row, the compact one does. */
  player.v.origin[0]=497;player.v.origin[1]=-200;vid.width=320;Sbar_Draw();
  assert(!strcmp(local_line,"LOCAL XYZ: 497 -200 65 E 090 P:0 C -2,-9") && !strstr(global_line,"C -2"));
  vid.width=256;Sbar_Draw();assert(!strstr(local_line,"-2,-9") && !strstr(global_line,"-2,-9")); /* no room: omitted */
  vid.width=376;
  argc=1;cell_command();assert(strstr(printed,"Cell: CELL -2,-9 (exterior grid; global -9276 -72480)"));
  assert(strstr(printed,"Bitter Coast Region") && strstr(printed,"scene seyda"));argc=2;
  /* Interior: no exterior transform; number and full ID from worldspawn. */
  {
   static model_t room,other;
   /* REST-CENSUS-NO-CELL-ID-61: the compiled room's light grid rows (about 980 bytes each) come before its cell keys,
    * as in the shipped census.bsp; the keys after them are still read */
   static char entities[4096],grid[990];
   static char plain[]="{\n\"classname\" \"worldspawn\"\n}\n";
   memset(grid,'4',sizeof(grid)-1);grid[sizeof(grid)-1]=0;
   snprintf(entities,sizeof(entities),"{\n\"classname\" \"worldspawn\"\n\"message\" \"Census and Excise Office\"\n"
    "\"_aw_lightgrid0\" \"%s\"\n\"_aw_lightgrid1\" \"%s\"\n"
    "\"_aw_cell_int\" \"763\"\n\"_aw_cell_id\" \"Seyda Neen, Census and Excise Office\"\n}\n"
    "{\n\"classname\" \"info_player_start\"\n\"_aw_cell_int\" \"9\"\n}\n",grid,grid);
   strcpy(sv.name,"census");strcpy(room.name,"maps/census.bsp");room.entities=entities;cl.worldmodel=&room;
   Sbar_Draw();assert(!strcmp(local_line+strlen(local_line)-8," INT 763"));
   /* HUD-INTERIOR-CLOCK-CUT-54: the short interior text, so the clock fits */
   assert(strstr(global_line,"GLOBAL XYZ: N/A (interior)") && !strstr(global_line,"unavailable") && !strstr(global_line,"INT"));
   argc=1;cell_command();assert(!strcmp(printed,"Cell: INT 763 = \"Seyda Neen, Census and Excise Office\" / map census\n"));argc=2;
   vid.width=304;Sbar_Draw();assert(!strcmp(local_line+strlen(local_line)-6," I 763"));vid.width=376;
   /* The same model slot reused for another map re-reads its keys. */
   strcpy(room.name,"maps/plain.bsp");room.entities=plain;Sbar_Draw();assert(!strstr(local_line,"INT"));
   argc=1;cell_command();assert(strstr(printed,"Cell: unknown for map census"));argc=2;
   strcpy(other.name,"maps/bad.bsp");other.entities="{\n\"_aw_cell_int\" \"-4\"\n}\n";cl.worldmodel=&other;
   Sbar_Draw();assert(!strstr(local_line,"INT"));
   cl.worldmodel=NULL;strcpy(sv.name,"seyda");
  }
  player.v.origin[0]=497;player.v.origin[1]=-200;
 }
 {static byte screen[4];vid.buffer=screen;}
 /* HUD-FPS-NEEDS-DBG-HUD-56 (the maintainer: "it's only showing the dbg fps on whenever you have
  * already dbg hud on"): dbg fps draws from screen.c (AW_FpsDraw), never from the HUD, so it shows with
  * the debug HUD off and in the vanity orbit (which skips Sbar_Draw); not over the console. */
 /* the maintainer: "FPS COUNTER ON BY DEFAULT IN THE dbg hud on view but so that it can also be disabled
  * separately": master is on here, so the counter shows by default; dbg fps off hides it even with the HUD */
 assert(AW_DebugOverlaysEnabled());AW_FpsDraw();assert(fps_draws==1);fps_draws=0;
 arg="off";fps();AW_FpsDraw();assert(!fps_draws);  /* off, even with dbg hud */
 arg="on";fps();Sbar_Draw();assert(!fps_draws);AW_FpsDraw();assert(fps_draws==1);
 arg="off";ram();assert(!scr_showram.value);
 arg="0";master();assert(!AW_DebugOverlaysEnabled() && !AW_DebugCoordsEnabled());
 assert(settings[0]->value==0);
 assert(AW_SeaLevelEnabled());
 fill_y=-1;Sbar_Draw();assert(fill_y==-1);AW_FpsDraw();assert(fps_draws==2); /* the debug HUD off */
 key_dest=key_console;AW_FpsDraw();assert(fps_draws==2);key_dest=key_game;
 photo_mode=1;AW_FpsDraw();assert(fps_draws==2);                             /* photo mode hides it */
 arg="on";master();AW_FpsDraw();assert(fps_draws==3);arg="0";master();photo_mode=0; /* unless Ctrl+H */
 arg="off";fps();AW_FpsDraw();assert(fps_draws==3);
 {int i,n=compass_draws;const char *expected[]={"N 000","W 270","S 180","E 090","NE 045"};
  float yaw[]={90,180,270,360,45};
  for(i=0;i<5;i++){cl.viewangles[YAW]=yaw[i];Sbar_Draw();assert(!strncmp(bearing,expected[i],strlen(expected[i])));assert(strstr(bearing," / REGION: Bitter Coast Region"));}
  assert(compass_draws==n+5);key_dest=key_menu;Sbar_Draw();assert(compass_draws==n+5);key_dest=key_game;
 }
 /* PHOTO-DEBUG-STRIP-33: Ctrl+H in photo mode (dbg hud over a full-screen view)
  * blacks out the coordinate strip across the whole width, not from x=88;
  * the input hint never draws over the photo-mode view. */
 {int n=hint_draws;
  arg="on";master();photo_mode=1;Sbar_Draw();assert(fill_y==182 && fill_x==0 && fill_w==376);
  photo_mode=0;Sbar_Draw();assert(fill_x==144 && fill_w==232);
  arg="off";command();photo_mode=1;Sbar_Draw();assert(hint_draws==n);
  photo_mode=0;Sbar_Draw();assert(hint_draws==n+1);
  arg="0";master();
 }
 /* The light gallery strip: shown normally (it replaces the bottom HUD), hidden in
  * photo mode, back with Ctrl+H (dbg hud), shown again after photo mode. */
 {int n=small_draws;
  light_gallery=1;light_draws=0;
  Sbar_Draw();assert(light_draws==1 && small_draws==n);
  photo_mode=1;Sbar_Draw();assert(light_draws==1);
  arg="on";master();Sbar_Draw();assert(light_draws==2 && small_draws==n); /* Ctrl+H: strip, as with dbg hud normally */
  arg="0";master();Sbar_Draw();assert(light_draws==2);
  photo_mode=0;Sbar_Draw();assert(light_draws==3);
  light_gallery=0;
 }
 strcpy(sv.name,"census");strcpy(cl.levelname,"Census and Excise Office");
 arg="1";master();assert(AW_DebugCoordsEnabled() && !scr_showram.value);
 Sbar_Draw();assert(strstr(title," / Census and Excise Office") && !strstr(title,"Bitter Coast"));
 arg="on";ram();assert(scr_showram.value);
 arg="false";command();assert(!AW_DebugCoordsEnabled());
 arg="TrUe";command();assert(AW_DebugCoordsEnabled());
 arg="nonsense";command();assert(AW_DebugCoordsEnabled());
 /* DBG-SUPERSPEED-62: no argument turns it the other way, and back */
 argc=1;command();assert(!AW_DebugCoordsEnabled());command();assert(AW_DebugCoordsEnabled());
 argc=3;arg="off";command();assert(AW_DebugCoordsEnabled());
 argc=2;command();assert(!AW_DebugCoordsEnabled());
 /* Queries and rejected values preserve an explicit coordinate override. */
 argc=1;master();assert(!AW_DebugCoordsEnabled());
 argc=2;arg="nonsense";master();assert(!AW_DebugCoordsEnabled());
 argc=3;arg="on";master();assert(!AW_DebugCoordsEnabled());
 /* Every explicit enable restores coordinates, including when already on. */
 argc=2;arg="TrUe";master();assert(AW_DebugCoordsEnabled());
 arg="off";command();master();assert(!AW_DebugOverlaysEnabled());
 arg="1";master();assert(AW_DebugOverlaysEnabled() && AW_DebugCoordsEnabled());
 {int i,n;char *values[]={"on","off","1","0","TrUe","FaLsE"};
  for(i=0;i<6;i++){
   argc=2;arg=values[i];scr_copyeverything=0;compass_command();assert(scr_copyeverything);
   n=compass_draws;Sbar_Draw();assert(compass_draws==n+(i%2==0));
  }
  n=compass_draws;argc=1;compass_command();Sbar_Draw();assert(compass_draws==n+1);   /* bare: on (it was off) */
  n=compass_draws;compass_command();Sbar_Draw();assert(compass_draws==n);              /* bare again: off */
  argc=2;arg="invalid";compass_command();Sbar_Draw();assert(compass_draws==n);
  argc=3;arg="on";compass_command();Sbar_Draw();assert(compass_draws==n);
 }
/* The 320-pixel screen with the HUD strip under the view (sb_lines 48), as in the maintainer's
  * v0.0.42-dev1 frames: the title goes under the view (no line over the view or the notify lines),
  * the coordinate rows stay right of the weapon/magic boxes, and the cell that fits neither row
  * goes on the row above them (HUD-NOTIFY-OVERLAP-31, HUD-DEBUG-STRIP-OVER-BOXES-42). */
 {int tops=top_draws;
  argc=2;strcpy(sv.name,"seyda");cl.worldmodel=NULL;arg="on";master();
  vid.width=320;sb_lines=48;
  player.v.origin[0]=-4353;player.v.origin[1]=3015;player.v.origin[2]=146;cl.viewangles[YAW]=0;
  title[0]=0;extra_line[0]=0;Sbar_Draw();
  assert(top_draws==tops && strstr(title,"Vvardenfell / Bitter Coast Region"));
  assert(!strcmp(extra_line,"CELL -4,-8") && !strstr(local_line,"-4,-8") && !strstr(global_line,"-4,-8"));
  assert(fill_x==144 && fill_y==174);
  /* INSPECT-OVER-VIEWPORT-42 (the maintainer: "underneath the player stats HUD"): the hint and the
   * pin lines go under the stat bars, at the bottom of the screen; the bars, the boxes, the title and
   * the coordinate rows move up by the lift; nothing over the view. Inspect off: no lift, no lines. */
  aw_inspect_hint=hint_hook;aw_inspect_strip=strip_hook;inspect_hint="INSPECT: click pin / right exit";
  inspect_line[0]=0;strip_draws=0;inspect_rows=2;Sbar_Draw();
  assert(!inspect_line[0] && !strip_draws && !strcmp(extra_line,"CELL -4,-8") && fill_y==174);
  inspect_on=1;Sbar_Draw();assert(!AW_InspectHudLift() && !inspect_line[0]); /* the strip has not grown yet */
  sb_lines=AW_INSPECT_SB_LINES;assert(AW_InspectHudLift()==AW_INSPECT_LIFT && aw_ui_hud_lift()==AW_INSPECT_LIFT);
  strip_draws=0;title[0]=0;extra_line[0]=0;Sbar_Draw();
  assert(!strcmp(inspect_line,"INSPECT: click pin / right exit") && strip_draws==2);
  assert(!strcmp(strip_line[0],"PIN ROW 0") && !strcmp(strip_line[1],"PIN ROW 1"));
  assert(title[0] && !strcmp(extra_line,"CELL -4,-8") && fill_y==174-AW_INSPECT_LIFT);
  inspect_rows=9;strip_draws=0;Sbar_Draw();assert(strip_draws==3); /* three pin lines under the hint */
  inspect_rows=0;strip_draws=0;Sbar_Draw();assert(!strip_draws && title[0]);
  photo_mode=1;assert(!AW_InspectHudLift());photo_mode=0;
  inspect_on=0;sb_lines=48;assert(!AW_InspectHudLift());
  /* The compass owns the row above the coordinates: no hint or cell under it. */
  arg="on";compass_command();extra_line[0]=0;Sbar_Draw();assert(!extra_line[0] && strstr(bearing,"REGION"));
  arg="off";compass_command();
  /* No strip (full view): the title keeps its place at the top, as before. */
  sb_lines=0;Sbar_Draw();assert(top_draws==tops+1);
  aw_inspect_hint=NULL;aw_inspect_strip=NULL;inspect_hint=NULL;vid.width=376;
  player.v.origin[0]=497;player.v.origin[1]=-200;player.v.origin[2]=65;
 }
 /* DIALOGUE-BACKDROP-HUD-60: while the dialogue window is open no status bars, compass or names are drawn behind it;
  * without the hook (or with the window shut) they are, as before */
 {int h=hud_draws,l=label_draws,c=compass_draws;
  arg="on";compass_command();
  Sbar_Draw();assert(hud_draws==h+1 && label_draws==l+1 && compass_draws==c+1);
  aw_ui_dialogue_backdrop=dialogue_open;Sbar_Draw();assert(hud_draws==h+2 && compass_draws==c+2);
  talking=1;Sbar_Draw();assert(hud_draws==h+2 && label_draws==l+2 && compass_draws==c+2);
  talking=0;Sbar_Draw();assert(hud_draws==h+3 && compass_draws==c+3);
  aw_ui_dialogue_backdrop=NULL;arg="off";compass_command();}
 /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: under the travel box the strip is still painted (AW_UIHud: nothing drawn on it
  * there, aga_ui_test.c) but no names are drawn behind the box; with the box gone they are again */
 {int h=hud_draws,l=label_draws;
  travel_up=1;Sbar_Draw();assert(hud_draws==h+1 && label_draws==l);
  travel_up=0;Sbar_Draw();assert(hud_draws==h+2 && label_draws==l+1);}
 /* DEBUG-TEXT-STREAM-SWITCH-73: dbg all off turns every debug display off at once: the console stream, the debug HUD,
  * the overlays and coordinates, the FPS counter, the RAM icon and the pushed reports (their settings, and the commands
  * a build has); the map compass is a player's setting and stays. dbg all on brings the overlays, coordinates and the
  * console stream back, not the HUD or the reports; bare turns it the other way by the overlays; dbg status says so. */
 {
  assert(displays && status_command);
  argc=2;arg="on";master();fps();ram();compass_command();inspect_on=1;rcount.value=1;
  all_printed[0]=queued_text[0]=0;arg="off";displays();
  assert(strstr(all_printed,"dbg all off: the console stream") && stream==1 && inspect_offs==1 && !inspect_on);   /* off, level 1 */
  assert(!AW_DebugOverlaysEnabled() && !AW_DebugCoordsEnabled() && !scr_showram.value && !rcount.value && !readout.value);
  /* the events lines and the play readout asked to stop; the compass stays */
  assert(!strcmp(queued_text,"aw_events off\naw_playstate off\n") && settings[5]->value==1);
  fps_draws=0;AW_FpsDraw();assert(!fps_draws);                           /* no FPS counter */
  arg="on";displays();   /* off then on: the console stream is on again (aw_consolestream 2, on) */
  assert(stream==2 && AW_DebugOverlaysEnabled() && AW_DebugCoordsEnabled() && !inspect_on && !rcount.value && !readout.value);
  argc=1;displays();assert(stream==1 && !AW_DebugOverlaysEnabled());displays();assert(stream==2 && AW_DebugOverlaysEnabled());
  argc=2;arg="maybe";displays();assert(strstr(printed,"Usage: dbg all on/off") && stream==2 && AW_DebugOverlaysEnabled());
  argc=3;arg="off";displays();assert(stream==2 && AW_DebugOverlaysEnabled());
  /* silent stays silent: dbg all off never makes the console louder; dbg all on brings it on */
  stream=0;argc=2;arg="off";displays();assert(stream==0);arg="on";displays();assert(stream==2);
  /* dbg status: one short block, an asked reply (printed with the console stream off too) */
  argc=1;rcount.value=2;readout.value=1;stream=1;all_printed[0]=0;status_command();
  assert(last_asked>0 && !con_asked_reply && strstr(all_printed,"text: console stream off") && strstr(all_printed,"HUD: debug HUD off"));
  assert(strstr(all_printed,"overlays: on, coordinates on") && strstr(all_printed,"pushes: rcount, combat readout"));
  stream=0;all_printed[0]=0;status_command();assert(strstr(all_printed,"text: console stream silent"));
  rcount.value=readout.value=0;stream=2;all_printed[0]=0;status_command();
  assert(strstr(all_printed,"pushes: none") && strstr(all_printed,"text: console stream on"));
  argc=2;arg="off";compass_command();
 }
 return 0;
}
