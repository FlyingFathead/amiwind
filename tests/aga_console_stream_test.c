/* SPDX-License-Identifier: GPL-2.0-or-later */
/* DEBUG-TEXT-STREAM-SWITCH-73: the console stream (console.c), dbg consolestream on/off/silent/status/bench (dbg verbose,
 * dbg consoleout and dbg consolelog the same; dbg quietconsole is silent), one archived setting, aw_consolestream 2 on
 * (the default), 1 off, 0 silent. Per level, what reaches the scrollback, DEBUG.TXT (Sys_Printf, the console copy), the
 * remote log and the test mailbox's result file:
 * on: every line everywhere, as before.
 * off: a line nobody asked for nowhere (not even formatted); replies at the open console, replies a script asked for,
 *   a batch step's lines and the mailbox's capture everywhere, never over the view; a line to act on everywhere and
 *   over the view.
 * silent: the replies too reach neither the scrollback nor DEBUG.TXT; a reply asked for goes to the result file and to
 *   the remote log while that is on; only a line to act on (and the switch's own replies) everywhere.
 * Kept across a restart: config.cfg carries the setting. */
#include "quakedef.h"
#include <assert.h>
keydest_t key_dest=key_game;
client_static_t cls;
viddef_t vid;
double realtime=10;
cvar_t developer={"developer","0"};
server_t sv;
char com_gamedir[MAX_OSPATH];
char chat_buffer[32];
int clearnotify,scr_copytop;
qboolean scr_disabled_for_loading;
extern int con_linewidth,con_current,con_vislines;
extern char *con_text;
extern float con_times[];
extern int con_asked_reply,con_must_show;
extern int (*aw_exec_step_running)(void);
extern cvar_t aw_consolestream;
void Con_StreamInit(void);
int Con_StreamLevel(void);
void Con_StreamSet(int level);
void (*aw_scene_error_console)(const char *block);   /* aw_scene.c defines them; console.c sets them */
void (*aw_scene_host_error_line)(const char *why);
static char sys_out[8192];
static int sys_prints,remote_logs,box_prints,draws,capturing,remote_on=1;
static double clock_now;
/* DEBUG.TXT on the Amiga (the console copy): the newest lines are kept */
void Sys_Printf(char *fmt,...){
 char text[4096];va_list a;
 va_start(a,fmt);vsnprintf(text,sizeof text,fmt,a);va_end(a);sys_prints++;
 if(strlen(sys_out)+strlen(text)>=sizeof sys_out)sys_out[0]=0;
 strcat(sys_out,text);
}
static void clear(void){sys_out[0]=0;sys_prints=remote_logs=box_prints=0;}
double Sys_FloatTime(void){return clock_now+=0.001;}
int AW_RemoteLogging(void){return remote_on;}
const char *AW_RemoteConsoleLog(void){return "";}
void AW_RemoteLog(const char *msg){(void)msg;remote_logs++;}
int AW_TestBoxCapturing(void){return capturing;}
void AW_TestBoxPrint(const char *text){(void)text;box_prints++;}   /* the mailbox's result file (it keeps what it captures) */
void SCR_UpdateScreen(void){}
void S_LocalSound(char *s){(void)s;}
int AW_ConsoleCharWidth(void){return 4;}
int AW_ConsoleCharHeight(void){return 6;}
void AW_ConsoleCharacter(int x,int y,int c){(void)x;(void)y;(void)c;draws++;}
int AW_RecorderLineShown(void){return 0;}
void Draw_String(int x,int y,char *s){(void)x;(void)y;(void)s;}
void Draw_Character(int x,int y,int n){(void)x;(void)y;(void)n;}
void AW_PhotoConsoleReminder(void){}
char *va(char *format,...){static char s[1024];va_list a;va_start(a,format);vsnprintf(s,sizeof s,format,a);va_end(a);return s;}
void *Z_Malloc(int size){void *p=calloc(1,(size_t)size);assert(p);return p;}
void Z_Free(void *p){free(p);}
int Q_strcmp(char *a,char *b){return strcmp(a,b);}
int Q_strlen(char *s){return (int)strlen(s);}
void Q_strcpy(char *a,char *b){strcpy(a,b);}
float Q_atof(char *s){return (float)atof(s);}
int Q_atoi(char *s){return atoi(s);}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Q_memset(void *p,int v,int n){memset(p,v,(size_t)n);}
qboolean Cmd_Exists(char *n){(void)n;return false;}
void SV_BroadcastPrintf(char *fmt,...){(void)fmt;}
static xcommand_t stream_command,remote_command;
void Cmd_AddCommand(char *name,xcommand_t f){
 if(!strcmp(name,"aw_consolestream_set"))stream_command=f;
 if(!strcmp(name,"aw_remote_asked"))remote_command=f;
}
static int argc;static char *argv[3];
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?argv[i]:"";}
/* dbg consolestream [a1 [a2]] (the dbg catalogue routes it to aw_consolestream_set) */
static void run(const char *a1,const char *a2){
 argv[0]="aw_consolestream_set";argc=1;
 if(a1){argv[1]=(char *)a1;argc=2;}
 if(a2){argv[2]=(char *)a2;argc=3;}
 stream_command();
}
/* the marks aw_remote.c puts around a command file's lines (aw_remote_asked 1 / 0) */
static void remote(const char *v){argv[0]="aw_remote_asked";argv[1]=(char *)v;argc=2;remote_command();}
static int step_on(void){return 1;}
static int step_off(void){return 0;}
static float newest_time(void){return con_times[con_current%4];}
/* where the last prints went: the scrollback's new lines, DEBUG.TXT, the remote log, the result file */
static void went(int scroll_before,int lines,int debug_txt,int remote,int box){
 assert(con_current-scroll_before==lines && sys_prints==debug_txt && remote_logs==remote && box_prints==box);
}
/* dbg consolestream status's counts: not formatted, to the asker only */
static void counts(unsigned long *not_formatted,unsigned long *asker){
 const char *p;
 clear();run("status",NULL);p=strstr(sys_out,"Since start: ");assert(p);
 assert(sscanf(p,"Since start: %*lu prints shown, %lu not formatted, %lu to the asker only",not_formatted,asker)==2);
}
int main(void){
 static char buffer[16384];char line[256];FILE *f;int found,before;unsigned long nf0,nf1,as0,as1;
 con_text=buffer;con_linewidth=-1;vid.width=320;con_vislines=100;Con_CheckResize();
 con_initialized=true;cls.state=ca_connected;cls.signon=SIGNONS;developer.value=1;
 /* before the setting is registered (the start-up lines) every line prints */
 clear();before=con_current;Con_Printf("early %d\n",1);went(before,1,1,1,1);assert(strstr(sys_out,"early 1"));
 Con_StreamInit();
 assert(Con_StreamLevel()==2 && aw_consolestream.archive && !strcmp(aw_consolestream.string,"2"));   /* on, saved */
 assert(stream_command && remote_command && aw_scene_error_console && aw_scene_host_error_line);
 /* on: every line everywhere, and a notify line over the view, as before */
 clear();before=con_current;Con_Printf("noise %d\n",2);went(before,1,1,1,1);assert(newest_time()==(float)realtime);
 /* Host_Error's own line went out from host.c: not again */
 clear();before=con_current;aw_scene_host_error_line("bad entity");went(before,0,0,0,0);

 /* off (level 1): its reply shows; then nothing nobody asked for */
 clear();run("off",NULL);
 assert(Con_StreamLevel()==1 && aw_consolestream.value==1 && strstr(sys_out,"Console stream off (saved)"));
 assert(strstr(sys_out,"dbg all on") && strstr(sys_out,"before reproducing") && strstr(sys_out,"(dbg bench) are in"));
 counts(&nf0,&as0);
 clear();before=con_current;Con_Printf("noise %d\n",3);Con_DPrintf("dev %d\n",4);Con_SafePrintf("safe %d\n",5);
 went(before,0,0,0,0);   /* not formatted, logged or put in the scrollback */
 /* still everywhere, never over the view: an asked reply, the open console, a batch step, the mailbox */
 con_asked_reply++;Con_Printf("asked\n");con_asked_reply--;
 went(before,1,1,1,1);assert(newest_time()==0 && strstr(sys_out,"asked"));
 key_dest=key_console;Con_Printf("typed\n");Con_DPrintf("dev typed\n");key_dest=key_game;went(before,3,3,3,3);
 aw_exec_step_running=step_on;Con_Printf("step\n");
 aw_exec_step_running=step_off;Con_Printf("not a step\n");aw_exec_step_running=NULL;
 went(before,4,4,4,4);assert(!strstr(sys_out,"not a step"));
 capturing=1;Con_SafePrintf("mailbox\n");capturing=0;went(before,5,5,5,5);assert(newest_time()==0);
 /* a remote command file's lines (between aw_remote.c's marks): asked; after the closing mark, not */
 remote("1");Con_Printf("remote reply\n");remote("0");Con_Printf("noise %d\n",7);went(before,6,6,6,6);
 assert(strstr(sys_out,"remote reply") && !strstr(sys_out,"noise 7"));
 /* a line the player must act on (a load error's block, aw_scene.c): everywhere and over the view */
 clear();before=con_current;aw_scene_error_console("Load failed: seyda\n");
 went(before,1,1,1,1);assert(strstr(sys_out,"Load failed: seyda") && newest_time()==(float)realtime);
 assert(!con_must_show && !con_asked_reply);
 /* Host_Error's own line, which the level dropped (host.c prints it plainly): once again, as a line to act on; at the
  * open console host.c's went out, so not again */
 clear();before=con_current;aw_scene_host_error_line("bad entity");
 went(before,1,1,1,1);assert(strstr(sys_out,"Host_Error: bad entity") && newest_time()==(float)realtime);
 key_dest=key_console;clear();before=con_current;aw_scene_host_error_line("bad entity");went(before,0,0,0,0);
 key_dest=key_game;
 counts(&nf1,&as1);assert(nf1-nf0==5 && as1==as0);   /* noise, dev, safe, not a step, noise 7 */
 assert(strstr(sys_out,"Console stream: off (aw_consolestream 1; saved; Options > Prefs > Console stream)"));
 assert(strstr(sys_out,"Off, you still get") && strstr(sys_out,"Silent, only"));
 assert(strstr(sys_out,"For a bug report: dbg consolestream on before reproducing") && strstr(sys_out,"dbg all on"));

 /* silent (level 0): its reply shows; then the replies reach neither the scrollback nor DEBUG.TXT */
 clear();run("silent",NULL);
 assert(Con_StreamLevel()==0 && aw_consolestream.value==0 && strstr(sys_out,"Console stream silent (saved)"));
 assert(strstr(sys_out,"dbg all on") && strstr(sys_out,"before reproducing"));
 counts(&nf0,&as0);
 clear();before=con_current;Con_Printf("noise %d\n",6);
 key_dest=key_console;Con_Printf("typed\n");Con_DPrintf("dev typed\n");key_dest=key_game;
 aw_exec_step_running=step_off;Con_Printf("not a step\n");aw_exec_step_running=NULL;
 went(before,0,0,0,0);   /* nothing: the typed replies are not shown either */
 /* a reply asked for: its result file and the remote log while that is on, never the screen or DEBUG.TXT */
 con_asked_reply++;Con_Printf("asked\n");Con_DPrintf("dev asked\n");con_asked_reply--;went(before,0,0,2,2);
 remote_on=0;con_asked_reply++;Con_Printf("asked, no remote log\n");con_asked_reply--;remote_on=1;went(before,0,0,2,3);
 aw_exec_step_running=step_on;Con_Printf("step\n");aw_exec_step_running=NULL;went(before,0,0,3,4);
 capturing=1;Con_SafePrintf("mailbox\n");capturing=0;went(before,0,0,4,5);
 remote("1");Con_Printf("remote reply\n");remote("0");went(before,0,0,5,6);   /* the remote log has it */
 /* a line to act on: everywhere and over the view */
 aw_scene_error_console("Load failed: balmora\n");went(before,1,1,6,7);
 assert(strstr(sys_out,"Load failed: balmora") && !strstr(sys_out,"asked") && !strstr(sys_out,"remote reply"));
 assert(newest_time()==(float)realtime);
 aw_scene_host_error_line("bad model");went(before,2,2,7,8);assert(strstr(sys_out,"Host_Error: bad model"));
 key_dest=key_console;aw_scene_host_error_line("typed");key_dest=key_game;   /* silent: at the console too */
 went(before,3,3,8,9);
 counts(&nf1,&as1);assert(nf1-nf0==4 && as1-as0==6);   /* noise, typed, dev typed, not a step; six replies asked for */
 assert(strstr(sys_out,"Console stream: silent (aw_consolestream 0;"));   /* the switch's replies show when silent */

 /* a wrong word, a number or too many words: the usage, nothing changed (shown at every level) */
 clear();run("maybe",NULL);assert(strstr(sys_out,"Usage: dbg consolestream on/off/silent/status/bench [N]") && !Con_StreamLevel());
 clear();run("1",NULL);assert(strstr(sys_out,"Usage") && !Con_StreamLevel());
 clear();run("on","extra");assert(strstr(sys_out,"Usage") && !Con_StreamLevel());
 /* on / true, off / false, silent, any case */
 clear();run("TRUE",NULL);assert(Con_StreamLevel()==2 && strstr(sys_out,"Console stream on (saved)."));
 run("false",NULL);assert(Con_StreamLevel()==1);run("SILENT",NULL);assert(Con_StreamLevel()==0);
 run("Off",NULL);assert(Con_StreamLevel()==1);run("on",NULL);assert(Con_StreamLevel()==2);
 /* dbg all off then dbg all on (aw_hud.c, tests/aga_hud_test.c) set it through Con_StreamSet: off, then on (2) again */
 Con_StreamSet(1);assert(aw_consolestream.value==1 && !strcmp(aw_consolestream.string,"1"));
 Con_StreamSet(2);assert(aw_consolestream.value==2 && !strcmp(aw_consolestream.string,"2") && Con_StreamLevel()==2);
 Con_StreamSet(7);assert(Con_StreamLevel()==2);Con_StreamSet(-3);assert(Con_StreamLevel()==0);Con_StreamSet(2);
 /* kept across a restart: config.cfg (Cvar_WriteVariables) carries the level */
 {static const char *const words[3]={"silent","off","on"};int level;
  for(level=0;level<3;level++){
   char want[40];
   run(words[level],NULL);f=tmpfile();assert(f);Cvar_WriteVariables(f);rewind(f);found=0;
   snprintf(want,sizeof want,"aw_consolestream \"%d\"\n",level);
   while(fgets(line,sizeof line,f))found+=!strcmp(line,want);
   fclose(f);assert(found==1);
  }
 }

 /* bench [N]: a line timed at each level and a reply at silent, the notify lines drawn with four shown and with none;
  * the setting, the console and the counts as they were (N within 10 to 1000); the results show at every level */
 key_dest=key_console;draws=0;counts(&nf0,&as0);
 clear();run("bench","3");
 assert(strstr(sys_out,"Console stream bench, 10 each: a line") && strstr(sys_out,"us off, ") && strstr(sys_out,"us silent (not formatted)"));
 assert(strstr(sys_out,"a reply at silent") && strstr(sys_out,"Notify lines over the view:") && draws>0);
 assert(Con_StreamLevel()==2 && key_dest==key_console && !con_asked_reply && !aw_exec_step_running && !con_must_show);
 run("silent",NULL);clear();run("bench","10");assert(strstr(sys_out,"Console stream bench, 10 each") && !Con_StreamLevel());
 /* from the remote console off and silent are measured (its log gets only what the level lets through) */
 remote("1");clear();run("bench","10");remote("0");assert(strstr(sys_out,"us silent (not formatted)"));
 /* from the test mailbox off and silent are not measurable: it collects every line of its command */
 run("on",NULL);capturing=1;clear();run("bench",NULL);capturing=0;
 assert(strstr(sys_out,"Console stream bench, 200 each") && strstr(sys_out,"off and silent not measured here"));
 counts(&nf1,&as1);assert(nf1==nf0 && as1==as0);   /* the bench's lines are left out */
 return 0;
}
