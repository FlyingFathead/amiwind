/* SPDX-License-Identifier: GPL-2.0-or-later
 * The Duel page goes with the map (MULTIPLAYER-ARENA-DUEL-76). The real menu (aw_menu.c) and page (aw_arena_page.c) stand
 * in the menu test's surroundings (aga_menu_test.c, its main left out), and the engine's own map commands run over them,
 * cut from the sources by tests/test_arena_page.py into arena_map_slice.inc: host_cmd.c Host_Map_f, Host_Changelevel_f,
 * Host_Restart_f and Host_Reconnect_f, sv_main.c SV_SpawnServer down to the clearing of the old map, screen.c
 * SCR_BeginLoadingPlaque and SCR_EndLoadingPlaque, cl_main.c CL_Disconnect with aw_pit_game.inc AW_PitDisconnect.
 *
 * A map command that comes through the command buffer finds the picture open, in its page, with a reason's box over it or
 * behind the console, and no frame of the menu is drawn on the way. From the first thing the load does the picture's
 * memory must be free: before the loading style, before the old map is cleared, before the new one allocates. When the
 * play or the menu is back, its first frame is in the game's palette and no Duel page is left. A map that is refused, and
 * the console opened over the page, change nothing. Fails on the code before (d6e75eafe3): the memory is held through
 * changelevel, restart and map, and the page is still open after the first two. */
#define main menu_test_main
#include "aga_menu_test.c"
#undef main
#include "aw_spike.h"

client_static_t cls;client_state_t cl;server_static_t svs;cmd_source_t cmd_source=src_command;double realtime;
cvar_t hostname={"hostname","A"},skill={"skill","1"},coop={"coop","0"};int current_skill;
qboolean aw_loading_music,scr_disabled_for_loading,scr_drawloading,scr_initialized=true,con_initialized=true;
int scr_fullupdate;float scr_centertime_off,scr_con_current;double scr_disabled_time;
cvar_t aw_load_fail_test={"aw_load_fail_test","0"};

static int loads,clears_seen,draws,refuse,spawns;static char now_on[64];
/* the first thing that takes memory, and each one after it */
static void fresh(const char *what){
 if(AW_ArenaPageHeld())fprintf(stderr,"%s: the Duel page's memory is still held\n",what);
 assert(!AW_ArenaPageHeld());
}
void S_LoadingBegin(void);void S_LoadingUpdate(void);void S_LoadingReport(void);
void S_LoadingBegin(void){fresh("the loading begins");}
void S_LoadingUpdate(void){}
void S_LoadingReport(void){}
void S_StopAllSounds(qboolean clear){(void)clear;}
void S_CancelSceneVoice(void){}
void AW_BeginLoadingStyle(void){fresh("the loading screen");}
void AW_EndLoadingStyle(void){}
int AW_LoadingDelayed(void){return 0;}
void D_EnableBackBufferAccess(void){}
void D_DisableBackBufferAccess(void){}
void Con_ClearNotify(void){}
void Sbar_Changed(void){}
void SCR_UpdateScreen(void){assert(scr_drawloading);fresh("the loading screen's frame");draws++;}   /* it returns before M_Draw */
void AW_HeapAuditPhase(const char *scene,const char *phase){(void)scene;(void)phase;}
void Host_ClearMemory(void){fresh("the old map cleared");clears_seen++;cls.signon=0;memset(&sv,0,sizeof(sv));memset(&cl,0,sizeof(cl));}
static void spawn_rest(const char *name){   /* the rest of SV_SpawnServer: everything of the new map is allocated here */
 fresh("the new map");strcpy(sv.name,name);strcpy(now_on,name);sv.active=true;spawns++;
}
void Cvar_Set(char *name,char *value){(void)name;(void)value;}
static void map_cvar(char *name,float value){(void)name;(void)value;}
int AW_SceneMapRefuse(const char *name){(void)name;return refuse;}
void AW_SceneMapBegin(const char *name){(void)name;loads++;}
void AW_SceneLoadFailed(const char *why){(void)why;assert(0);}
void AW_LoadFailSpawn(const char *name){(void)name;assert(0);}
int AW_LoadFailTestArm(void){return 1;}
int AW_LoadFailTestHang(void){return 0;}
void Host_Error(char *error,...){(void)error;assert(0);abort();}
void SV_SaveSpawnparms(void);void SV_SaveSpawnparms(void){}
void Host_ShutdownServer(qboolean crash){(void)crash;fresh("the server shut down");sv.active=false;}
qboolean COM_FormatPath(char *dest,int size,const char *format,...){
 va_list a;int n;va_start(a,format);n=vsnprintf(dest,(size_t)size,format,a);va_end(a);return n>=0 && n<size;}
void CL_StopPlayback(void){}
void CL_Stop_f(void){}
void SZ_Clear(sizebuf_t *b){(void)b;}
void MSG_WriteByte(sizebuf_t *b,int c){(void)b;(void)c;}
int NET_SendUnreliableMessage(struct qsocket_s *s,sizebuf_t *b){(void)s;(void)b;return 1;}
void NET_Close(struct qsocket_s *s){(void)s;}
void AW_MsgBoxAskClose(void);void AW_MsgBoxAskClose(void){}
/* aw_arena.c's, as AW_PitDisconnect sees them: no duel open, no warning shown */
static int pit_ask_menu,pit_ask_host=-1;static struct{int opened;} *trial;
static void pit_error(const char *why){(void)why;assert(0);}
void Host_Reconnect_f(void);
void SV_SendReconnect(void);void SV_SendReconnect(void){if(cls.state!=ca_dedicated)Host_Reconnect_f();}   /* sv_main.c: at once */
void Cmd_ExecuteString(char *text,cmd_source_t from){assert(!strcmp(text,"connect local") && from==src_command);cls.state=ca_connected;}

#define Cvar_SetValue map_cvar
#include "arena_map_slice.inc"
#undef Cvar_SetValue

static void type(void (*command)(void),const char *name,const char *arg){
 test_argv[0]=name;test_argv[1]=arg?arg:"";test_argc=arg?2:1;command();test_argc=1;
}
static void in_play(void){   /* a running game, no menu, the game's palette */
 sv.active=true;cls.state=ca_connected;cls.signon=SIGNONS;strcpy(sv.name,"here");key_dest=key_game;one_frame();one_frame();
 assert(!one_frame() && !AW_ArenaPageHeld());
}
/* the load is done: the FIRST frame drawn is in the game's palette, with no Duel page and nothing of it on the screen */
static void back(const char *map){
 cls.signon=SIGNONS;SCR_EndLoadingPlaque();host_framecount+=3;   /* the sign-on's frames: none reaches M_Draw */
 assert(!strcmp(now_on,map) && !strcmp(sv.name,map) && !AW_ArenaPageHeld());
 assert(!one_frame() && !aw_menu_fullscreen() && !picture_cursors);
}
static void open_page(int how){   /* 0: the page, 1: a reason's box over it, 2: the console over it */
 to_duel(1,0);
 if(how==1){arena_why="Leave the Arena you are in first.";press(K_ENTER);arena_why=NULL;
  assert(one_frame()==black_colours && !one_frame() && strstr(drawn,"Leave the Arena"));}
 if(how==2){key_dest=key_console;assert(one_frame()==black_colours && !one_frame());}
 assert(AW_ArenaPageHeld());
}
/* the menu that kept the keys is the game's own, on the row the pages were opened from; from play, or from the console
 * closed again (which gives play the keys), Escape opens it. Escape is play, and the page opens again as at first */
static void menu_is_the_pause_menu(void){
 if(key_dest!=key_menu){key_dest=key_game;M_ToggleMenu_f();press(K_UPARROW);press(K_UPARROW);}
 show_extras();assert(!strncmp(drawn,"Paused|",7) && strstr(drawn,"Exit Game|"));
 press(K_ENTER);on_page("Extras",54,"Vivec Arena");press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);
 to_duel(1,1);press(K_ESCAPE);off_duel();press(K_ESCAPE);press(K_ESCAPE);press(K_ESCAPE);assert(key_dest==key_game);
}
int main(int argc,char **argv){
 static byte colours_now[768];static char longest[128];int how,k,opened,before;FILE *f;
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;
 assert(argc==2);picture_path=argv[1];f=fopen(picture_path,"rb");assert(f && fread(picture_file,1,sizeof(picture_file),f)==sizeof(picture_file));fclose(f);
 M_Init();host_basepal=colours_now;arena_why=NULL;svs.maxclients=1;memset(longest,'m',sizeof(longest)-1);
 for(how=0;how<3;how++){
  /* another map, and the same map again */
  in_play();open_page(how);before=clears_seen;type(Host_Changelevel_f,"changelevel","there");
  assert(clears_seen==before+1);back("there");menu_is_the_pause_menu();
  in_play();open_page(how);before=clears_seen;type(Host_Restart_f,"restart",NULL);
  assert(clears_seen==before+1);back("here");menu_is_the_pause_menu();
  /* a map command takes the keys itself: play, and no menu */
  for(k=0;k<2;k++){
   in_play();open_page(how);type(Host_Map_f,"map",k?"here":"there");assert(key_dest==key_game);back(k?"here":"there");
   menu_is_the_pause_menu();
  }
  /* the server's own word to the client, and the game's end without a map */
  in_play();open_page(how);type(Host_Reconnect_f,"reconnect",NULL);assert(!AW_ArenaPageHeld());SCR_EndLoadingPlaque();
  assert(!one_frame());menu_is_the_pause_menu();
  in_play();open_page(how);CL_Disconnect();assert(!AW_ArenaPageHeld() && !sv.active);key_dest=key_menu;
  one_frame();assert(!one_frame() && !aw_menu_fullscreen() && !strstr(drawn,"Leave the Arena"));
 }
 /* from the title menu, a map typed over the page */
 sv.active=false;cls.state=ca_disconnected;to_duel(0,1);type(Host_Map_f,"map","there");assert(key_dest==key_game);back("there");
 menu_is_the_pause_menu();
 /* refused: nothing goes, the page stands as it was, its memory not even taken again */
 in_play();to_duel(1,1);opened=picture_opens;before=draws;
 type(Host_Changelevel_f,"changelevel",longest);on_duel(1,0,0);type(Host_Map_f,"map",longest);on_duel(1,0,0);
 type(Host_Changelevel_f,"changelevel",NULL);on_duel(1,0,0);
 refuse=1;type(Host_Changelevel_f,"changelevel","there");on_duel(1,0,0);type(Host_Map_f,"map","there");on_duel(1,0,0);refuse=0;
 cls.demoplayback=true;type(Host_Restart_f,"restart",NULL);cls.demoplayback=false;on_duel(1,0,0);
 cmd_source=src_client;type(Host_Restart_f,"restart",NULL);type(Host_Map_f,"map","there");cmd_source=src_command;on_duel(1,0,0);
 assert(picture_opens==opened && draws==before && !strcmp(sv.name,"here"));
 /* the console over it hides it and keeps it */
 key_dest=key_console;assert(one_frame()==black_colours && !one_frame() && AW_ArenaPageHeld());key_dest=key_menu;on_duel(1,1,0);
 /* the row pages hold no memory: they stay, without a reason of the game that went */
 press(K_ESCAPE);off_duel();arena_why="Leave the Arena you are in first.";press(K_UPARROW);press(K_UPARROW);press(K_ENTER);arena_why=NULL;
 show_extras();assert(strstr(drawn,"Leave the Arena"));type(Host_Changelevel_f,"changelevel","there");back("there");
 on_page("Vivec Arena",54,"Practice fight");assert(!strstr(drawn,"Leave the Arena"));
 assert(loads && draws && spawns);
 return 0;
}
