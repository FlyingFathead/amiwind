/* SPDX-License-Identifier: GPL-2.0-or-later
 * Remote console: off by default; when on, a command file reaches the command
 * buffer once and is deleted, and the state file is rewritten every period. */
#include "../src/quakedef.h"
#include "../src/aw_remote.h"
#include <assert.h>
client_static_t cls;client_state_t cl;server_t sv;refdef_t r_refdef;keydest_t key_dest;
double realtime,host_frametime=.02;int r_daylight=200;
static char buffer[8192];static cvar_t *vars[4];static int nvars;
void Cbuf_AddText(char *t){strcat(buffer,t);}
void Cbuf_InsertText(char *t){char was[8192];strcpy(was,buffer);strcpy(buffer,t);strcat(buffer,was);}
void Cvar_RegisterVariable(cvar_t *v){vars[nvars++]=v;v->value=(float)atof(v->string);}
void Cvar_Set(char *n,char *v){int i;for(i=0;i<nvars;i++)if(!strcmp(vars[i]->name,n)){vars[i]->string=v;vars[i]->value=(float)atof(v);}}
#ifndef AW_FRAME_MAP
int AW_WorldToSource(const char *n,const float *l,float *g){(void)n;g[0]=l[0]*4;g[1]=l[1]*4;g[2]=l[2]*4;return 1;}
#else
/* CHIM-FRAME-SOURCE-CONVERSION-59: the state file's GLOBAL line on a CHIM frame map, through the real shared
 * conversion (aw_world.c) on a disk without the region table; a stand-in for chim_world.c's frame hook: map seyda,
 * centre 1000 -2000. */
extern int (*aw_world_chim_source)(const char *,const float *,float *);
static int frame_source(const char *n,const float *l,float *w){
    if(strcmp(n,"seyda"))return 0;w[0]=l[0]*4+1000;w[1]=l[1]*4-2000;w[2]=l[2]*4;return 1;}
int COM_FOpenFile(char *name,FILE **out){(void)name;*out=NULL;return -1;}   /* no region table, no region names */
int AW_SceneMapSize(const char *n,char *p,int s){(void)n;if(p && s>0)p[0]=0;return -1;}
#endif
/* the console: the last line printed and how many */
static char said[256];static int nsaid;
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vsnprintf(said,sizeof said,fmt,ap);va_end(ap);nsaid++;}
/* the C library's malloc and free as the fixture sees them (linked with --wrap=malloc,--wrap=free): the blocks of
 * 4 KiB or more taken and given back, and a switch that refuses every request (ENGINE-STATIC-BUFFER-AUDIT-75) */
void *__real_malloc(size_t n);void __real_free(void *p);
static void *big[8];static size_t big_size;static int big_live,big_asked,refusing;
void *__wrap_malloc(size_t n){
    void *p;int i;
    if(n>=4096)big_asked++;
    if(refusing)return NULL;
    p=__real_malloc(n);
    if(p && n>=4096)for(i=0;i<8;i++)if(!big[i]){big[i]=p;big_live++;big_size=n;break;}
    return p;
}
void __wrap_free(void *p){int i;for(i=0;p && i<8;i++)if(big[i]==p){big[i]=NULL;big_live--;}__real_free(p);}
const char *AW_SceneName(void){return "vf0573";}   /* aw_scene.c: the scene the player stands in (type 1 crossings) */
int AW_ClockEnsure(void){return 1;}
void AW_ClockDate(int *y,int *mo,int *d,int *h,int *mi){*y=427;*mo=8;*d=16;*h=1;*mi=19;}
int AW_LampLitCount(void){return 2;}
int R_SkyExterior(void){return 1;}
int AW_GuardTorchNight(void){return 1;}
int aw_efrags_bad=3;   /* r_efrag.c: the efrag safety net's count (CHIM-FRAME-EDGE-EFRAG-CRASH-36) */
/* aw_scene.c, sv_main.c, cl_parse.c (AW-RECOVER): the errors the recovery chain took, the forced ones, the drops */
int aw_scene_errors=1,aw_scene_errors_forced=4,aw_net_dropped=2,cl_parse_dropped=3;
static int held;int AW_DayNightFrozen(void){return held;}
/* the windows' own state (aw_worldui.c, aw_wait.c, aw_dialwin.c, ...): LOAD-STALL-SESSIONS-59 */
static const char *the_window="";static int dialogue;
int AW_WorldUIActive(void){return *the_window!=0;}
const char *AW_WorldUIName(void){return the_window;}
const char *AW_WaitWindowName(void){return "";}
int AW_DialWindowActive(void){return dialogue;}
int AW_LevelupBoxActive(void){return 0;}int AW_MsgBoxActive(void){return 0;}int AW_ListBoxActive(void){return 0;}
int AW_QuickCharActive(void){return 0;}int AW_CharacterActive(void){return 0;}int AW_SaveMenuActive(void){return 0;}
int AW_ReaderActive(void){return 0;}
/* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the container window (aw_scene.c holds the hook, aw_cstrip.c sets it) */
int (*aw_cstrip_open_now)(void);static int strip_open;static int strip_now(void){return strip_open;}
static int exists(const char *p){FILE *f=fopen(p,"rb");if(f)fclose(f);return f!=NULL;}
/* aw_loadtrace.c stand-in (CHIM-SEYDA-BALMORA-LOAD-HANG-43): the console log append's four calls are traced by name,
 * op 1 open, 3 seek, 5 write, 4 close; recorded here */
int aw_loadtrace_on;static int lt_ops[16],lt_n,lt_ended;static char lt_name[64];static long lt_bytes;
unsigned long AW_LoadTraceBegin(int op,const void *f,const char *n,long b){(void)f;if(lt_n<16)lt_ops[lt_n]=op;lt_n++;
    if(n)strncpy(lt_name,n,sizeof lt_name-1);if(op==5)lt_bytes=b;return (unsigned long)lt_n;}
void AW_LoadTraceEnd(unsigned long s,long r,const void *f){(void)s;(void)r;(void)f;lt_ended++;}
int main(void){
    char dir[256],cmd[300],state[300],text[2048];FILE *f;size_t n;
    snprintf(dir,sizeof dir,"/tmp/aw-remote-%ld/",(long)getpid());
    snprintf(text,sizeof text,"mkdir -p %s",dir);assert(!system(text));
    snprintf(cmd,sizeof cmd,"%scmd.txt",dir);snprintf(state,sizeof state,"%sstate.txt",dir);
    AW_RemoteInit();assert(nvars==4 && !AW_RemoteLogging());
    Cvar_Set("aw_remote_dir",dir);
    f=fopen(cmd,"w");fputs("dbg time 0119",f);fclose(f);
    realtime=1;AW_RemotePoll();assert(!buffer[0] && exists(cmd) && !exists(state)); /* off by default */
    Cvar_Set("aw_remote","1");assert(AW_RemoteLogging());
    /* the file's lines between console.c's two marks: their replies are asked for (DEBUG-TEXT-STREAM-SWITCH-73) */
    AW_RemotePoll();assert(!strcmp(buffer,"aw_remote_asked 1\ndbg time 0119\naw_remote_asked 0\n") && !exists(cmd) && exists(state));
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
    assert(strstr(text,"commands 1\n") && strstr(text,"time 01:19\n") && strstr(text,"lamps_lit 2\n") && strstr(text,"daylight 200\n") && strstr(text,"guard_night 1\n") && strstr(text,"efrags_bad 3\n") && strstr(text,"screen game\n") && strstr(text,"world_leafs 0\n") && strstr(text,"end\n"));
    assert(strstr(text,"daynight on\n") && !strstr(text,"daynight off\n"));
    assert(strstr(text,"errors 1\nerrors_forced 4\nnet_dropped 5\n"));   /* AW-RECOVER: what the engine smoke fails on */
    assert(strstr(text,"scene vf0573\n"));   /* the scene the player stands in (type 1 crossings) */
    assert(strstr(text,"poll_ms 500\n"));    /* the look's period: the default half second (CONSOLE-HOST-CHANNEL-FAST-73) */
    f=fopen(cmd,"w");fputs("aw_aim 113 -3\n",f);fclose(f);
    realtime=1.2;AW_RemotePoll();assert(exists(cmd)); /* within the period: not yet */
    buffer[0]=0;   /* the game ran the first file's lines */
    realtime=1.6;AW_RemotePoll();assert(!exists(cmd) && !strcmp(buffer,"aw_remote_asked 1\naw_aim 113 -3\naw_remote_asked 0\n"));
    /* dbg daynight off is visible to the remote harness. A poll without a command file adds no marks. */
    n=strlen(buffer);held=1;realtime=2.2;AW_RemotePoll();assert(strlen(buffer)==n);
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"daynight off\n"));
    assert(strstr(AW_RemoteConsoleLog(),"console.log"));
    /* LOAD-STALL-SESSIONS-59: a window names itself; long work inside one frame (realtime standing)
     * still rewrites the file with ticks advancing; the format keeps "end" last. */
    assert(strstr(text,"ticks 5\n"));   /* five host frames polled so far (the first with aw_remote off) */
    the_window="inventory";key_dest=key_menu;
    AW_RemoteBusy(100.0);
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
    assert(strstr(text,"screen inventory\n") && strstr(text,"realtime 2.20\n") && strstr(text,"ticks 6\n"));
    assert(!strcmp(text+n-4,"end\n"));
    AW_RemoteBusy(100.2);   /* within the period: ticks only */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"ticks 6\n"));
    the_window="";AW_RemoteBusy(100.6);   /* no window: key_dest names the screen as before */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
    assert(strstr(text,"screen menu\n") && strstr(text,"ticks 8\n"));
    key_dest=key_console;the_window="journal";AW_RemoteBusy(101.2);   /* the console is on top of a window */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen console\n"));
    key_dest=key_menu;the_window="window";dialogue=1;AW_RemoteBusy(101.8);   /* the dialogue window is a panel */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen dialogue\n"));
    dialogue=0;AW_RemoteBusy(102.4);   /* another panel (the stats): a generic window */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen window\n"));
    the_window="";key_dest=key_game;
#ifdef AW_FRAME_MAP
    aw_world_chim_source=frame_source;sv.active=1;strcpy(sv.name,"seyda");
    r_refdef.vieworg[0]=10;r_refdef.vieworg[1]=20;r_refdef.vieworg[2]=30;
    realtime=3.0;AW_RemotePoll();
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"global 1040 -1920 120\n"));
    strcpy(sv.name,"vf0001");realtime=4.0;AW_RemotePoll();   /* not the loaded frame map: no GLOBAL line */
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(!strstr(text,"global "));
    sv.active=0;aw_world_chim_source=NULL;
    puts("remote console on a CHIM frame map: the GLOBAL line through the shared conversion");
#endif
    /* SESSION-STALL-AFTER-LONG-FRAME-62: the console copy collects in memory and reaches console.log in one
     * append at the poll, on the heartbeat, when the buffer is full and at exit: never one file call per print */
    {
        char logp[300];static char big[9000];int i;long size;double t0=realtime;
        snprintf(logp,sizeof logp,"%sconsole.log",dir);remove(logp);
        for(i=0;i<300;i++)AW_RemoteLog(i%2?" ":"x");   /* an edict listing's padding, one space a print */
        AW_RemoteLog("end of listing\n");AW_RemoteLog("");AW_RemoteLog(NULL);
        assert(!exists(logp));                           /* 302 prints, no file call yet */
        realtime=t0+.2;AW_RemotePoll();assert(!exists(logp));   /* within the period: still collected */
        aw_loadtrace_on=1;realtime=t0+.6;AW_RemotePoll();aw_loadtrace_on=0;
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
        assert(n==315 && text[0]=='x' && text[1]==' ' && !strcmp(text+300,"end of listing\n"));
        /* the append's open, seek, write and close were traced by the log's name, the write with its byte count */
        assert(lt_n==4 && lt_ended==4 && lt_ops[0]==1 && lt_ops[1]==3 && lt_ops[2]==5 && lt_ops[3]==4 && lt_bytes==315 && strstr(lt_name,"console.log"));
        AW_RemoteLog("busy line\n");AW_RemoteBusy(103.0);   /* the long-work heartbeat sends it too, appended */
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
        assert(n==325 && !strcmp(text+300,"end of listing\nbusy line\n"));
        memset(big,'a',8000);big[8000]=0;AW_RemoteLog(big);
        f=fopen(logp,"rb");fseek(f,0,SEEK_END);size=ftell(f);fclose(f);assert(size==325);   /* fits: kept */
        memset(big,'b',500);big[500]=0;AW_RemoteLog(big);   /* does not fit: the 8000 go first */
        f=fopen(logp,"rb");fseek(f,0,SEEK_END);size=ftell(f);fclose(f);assert(size==8325);
        memset(big,'c',8999);big[8999]=0;AW_RemoteLog(big);  /* larger than the buffer: the 500, then itself */
        f=fopen(logp,"rb");fseek(f,0,SEEK_END);size=ftell(f);fseek(f,8325,SEEK_SET);
        assert(size==17824 && fgetc(f)=='b');fseek(f,8825,SEEK_SET);assert(fgetc(f)=='c');fclose(f);
        AW_RemoteLog("last\n");AW_RemoteLogFlush();AW_RemoteLogFlush();   /* exit's flush; a second one is nothing */
        f=fopen(logp,"rb");fseek(f,0,SEEK_END);size=ftell(f);fclose(f);assert(size==17829);
        remove(logp);
        /* aw_remote_log 0 (the A/B switch of CHIM-SEYDA-BALMORA-LOAD-HANG-43): nothing collected, nothing appended, no
         * file call on the remote folder; the command and state files go on as before; 1 again: appends resume */
        Cvar_Set("aw_remote_log","0");lt_n=0;
        AW_RemoteLog("dropped\n");realtime=t0+1.2;AW_RemotePoll();AW_RemoteLogFlush();
        assert(!exists(logp) && lt_n==0 && exists(state));
        Cvar_Set("aw_remote_log","1");AW_RemoteLog("kept\n");realtime=t0+1.8;AW_RemotePoll();
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(!strcmp(text,"kept\n"));
        remove(logp);
        puts("remote console log: collected, one append a poll, heartbeat, full buffer and exit");
    }
    /* ENGINE-STATIC-BUFFER-AUDIT-75: the log's buffer and the command text are one block (8,192 + 4,098 bytes), held
     * only while aw_remote is on. Off: the last collected text goes out first, then the block is given back, and an off
     * frame takes nothing. Without the memory nothing is lost: each print is its own append, a command file waits
     * (read and removed by no poll) and the console says so once; the block is asked for again only at a poll; with the
     * memory back the file runs. */
    {
        char logp[300];double t0=realtime;int asked;
        snprintf(logp,sizeof logp,"%sconsole.log",dir);remove(logp);
        assert(big_live==1 && big_size==8192+4096+2);              /* on: the one block */
        AW_RemoteLog("last words\n");Cvar_Set("aw_remote","0");
        realtime=t0+.1;AW_RemotePoll();                             /* off: flushed, then given back */
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
        assert(!strcmp(text,"last words\n") && big_live==0);
        asked=big_asked;realtime=t0+.7;AW_RemotePoll();AW_RemotePoll();AW_RemoteLogFlush();
        assert(big_asked==asked && big_live==0);                    /* off frames take nothing */
        Cvar_Set("aw_remote","1");refusing=1;lt_n=0;aw_loadtrace_on=1;
        AW_RemoteLog("one\n");AW_RemoteLog("two\n");AW_RemoteLog("three\n");
        assert(lt_n==12 && big_asked==asked+1);                     /* three appends; the block asked once */
        aw_loadtrace_on=0;
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
        assert(!strcmp(text,"last words\none\ntwo\nthree\n"));
        buffer[0]=0;nsaid=0;f=fopen(cmd,"w");fputs("dbg waited\n",f);fclose(f);
        realtime=t0+1.3;AW_RemotePoll();                            /* asked again at the poll, refused: the file waits */
        assert(big_asked==asked+2 && exists(cmd) && !buffer[0] && nsaid==1 && strstr(said,"no memory") && strstr(said,"12290"));
        realtime=t0+1.9;AW_RemotePoll();
        assert(big_asked==asked+3 && exists(cmd) && !buffer[0] && nsaid==1);   /* said once */
        refusing=0;realtime=t0+2.5;AW_RemotePoll();                  /* the memory is back: the file runs */
        assert(!exists(cmd) && !strcmp(buffer,"aw_remote_asked 1\ndbg waited\naw_remote_asked 0\n") && big_live==1);
        AW_RemoteLog("collected again\n");realtime=t0+3.1;AW_RemotePoll();
        f=fopen(logp,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
        assert(!strcmp(text,"last words\none\ntwo\nthree\ncollected again\n"));   /* (this console prints to no log) */
        remove(logp);buffer[0]=0;
        puts("remote console buffers: held while on, given back off, nothing lost without memory");
    }
    /* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the container window over the game is "container" (it read "game", so
     * a check could not tell it open); under the console, the console; closed, the game again */
    aw_cstrip_open_now=strip_now;strip_open=1;key_dest=key_game;AW_RemoteBusy(110.0);
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen container\n"));
    key_dest=key_console;AW_RemoteBusy(110.6);
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen console\n"));
    key_dest=key_game;strip_open=0;AW_RemoteBusy(111.2);
    f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;assert(strstr(text,"screen game\n"));
    aw_cstrip_open_now=NULL;
    /* CONSOLE-HOST-CHANNEL-FAST-73, the faster look: aw_remote_period sets the seconds between two looks for the command
     * file, counted from the last look at once; whole milliseconds between 0.05 and 5; 0, below 0 or not a number: the
     * default half second; the state file names the period in effect; the long-work heartbeat keeps its half second */
    {
        double t0;
        static const struct {const char *set;long ms;} periods[]={
            {"0.1",100},{"0.25",250},{"0.05",50},{"0.01",50},{"0.0504",50},{"9",5000},{"5",5000},{"0",500},{"-1",500},
            {"x",500},{"0.5",500}};
        int i;
        realtime=200.0;AW_RemotePoll();   /* a look: the period counts from here */
        for(i=0;i<(int)(sizeof periods/sizeof periods[0]);i++){
            long ms=periods[i].ms;
            Cvar_Set("aw_remote_period",(char *)periods[i].set);
            t0=realtime;buffer[0]=0;
            f=fopen(cmd,"w");fputs("dbg quick\n",f);fclose(f);
            realtime=t0+(ms-1)/1000.0;AW_RemotePoll();
            assert(exists(cmd) && !buffer[0]);                       /* within the period: not yet */
            realtime=t0+ms/1000.0;AW_RemotePoll();
            assert(!exists(cmd) && !strcmp(buffer,"aw_remote_asked 1\ndbg quick\naw_remote_asked 0\n"));
            f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
            snprintf(said,sizeof said,"poll_ms %ld\n",ms);assert(strstr(text,said));
        }
        /* a shorter period set between two looks counts from the last look: no wait for the old one */
        Cvar_Set("aw_remote_period","2");t0=realtime;realtime=t0+0.2;AW_RemotePoll();
        f=fopen(cmd,"w");fputs("dbg sooner\n",f);fclose(f);buffer[0]=0;
        Cvar_Set("aw_remote_period","0.1");AW_RemotePoll();
        assert(!exists(cmd) && strstr(buffer,"dbg sooner\n"));
        /* the heartbeat: still a half second, whatever the poll's period */
        {
            unsigned long before;char *p;
            AW_RemoteBusy(300.0);
            f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
            p=strstr(text,"ticks ");assert(p);before=strtoul(p+6,NULL,10);
            AW_RemoteBusy(300.2);AW_RemoteBusy(300.4);   /* within the half second: ticks only, no file */
            f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
            p=strstr(text,"ticks ");assert(p && strtoul(p+6,NULL,10)==before);
            AW_RemoteBusy(300.5);
            f=fopen(state,"r");n=fread(text,1,sizeof text-1,f);fclose(f);text[n]=0;
            p=strstr(text,"ticks ");assert(p && strtoul(p+6,NULL,10)==before+3);
        }
        /* off: no look at all, whatever the period */
        Cvar_Set("aw_remote_period","0.05");Cvar_Set("aw_remote","0");buffer[0]=0;
        f=fopen(cmd,"w");fputs("dbg never\n",f);fclose(f);
        realtime+=1.0;AW_RemotePoll();realtime+=1.0;AW_RemotePoll();
        assert(exists(cmd) && !buffer[0]);
        remove(cmd);Cvar_Set("aw_remote_period","0.5");Cvar_Set("aw_remote","1");buffer[0]=0;
        puts("remote console period: set by aw_remote_period, at once, kept in its range; the heartbeat keeps its own");
    }
    remove(state);snprintf(text,sizeof text,"rmdir %s",dir);assert(!system(text));
    puts("remote console: off by default, command file once, state file, period");
    return 0;
}
