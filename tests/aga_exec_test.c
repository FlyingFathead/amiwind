/* SPDX-License-Identifier: GPL-2.0-or-later
 * The step executor (CONSOLE-HOST-CHANNEL-FAST-73). Part 1, the rules (aw_exec_rules.c): how a step and a batch are read
 * and refused, the numbers, the clock, the trace line. Part 2, the executor (aw_exec.c) on simulated host frames through
 * the real remote console transport (aw_remote.c): the frame order of _Host_Frame (the remote poll, the executor, the
 * command buffer), a small command buffer with Quake's insert-at-the-front, wait and unknown-command behaviour, a map
 * load that takes frames, a game clock that runs, sounds started. Every state is reached: completed, failed (an unknown
 * command, a Host_Error), timed-out (a waitfor; the batch's own time), hang (no frame; a command without its end),
 * cancelled, not-run, refused (a name that ran, one batch at a time, an oversize file, an incomplete file), and the trace
 * file is checked line by line. */
#include "../src/quakedef.h"
#include "../src/aw_remote.h"
#include "../src/aw_exec.h"
#include "../src/aw_script.h"
#include "../src/aw_menudelay.h"   /* the held clock's own rules (part 14) */
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

client_static_t cls;client_state_t cl;server_t sv;refdef_t r_refdef;keydest_t key_dest;
double realtime,host_frametime=.02;int r_daylight=200;int host_framecount;
static cvar_t *vars[8];static int nvars;
void Cvar_RegisterVariable(cvar_t *v){vars[nvars++]=v;v->value=(float)atof(v->string);}
void Cvar_Set(char *n,char *v){int i;for(i=0;i<nvars;i++)if(!strcmp(vars[i]->name,n)){vars[i]->string=v;vars[i]->value=(float)atof(v);}}
cvar_t *Cvar_FindVar(char *n){int i;for(i=0;i<nvars;i++)if(!strcmp(vars[i]->name,n))return vars[i];return NULL;}
void Cvar_SetValue(char *n,float v){cvar_t *c=Cvar_FindVar(n);if(c)c->value=v;}
/* the debug text switch's level (DEBUG-TEXT-STREAM-SWITCH-73 builds it; here only for dbgscript's save and restore) */
static cvar_t consolestream={"aw_consolestream","2"};
char com_gamedir[MAX_OSPATH]="aw-exec-game";   /* no shipped awdbg/ folder here */
int Q_strncasecmp(char *a,char *b,int n){return strncasecmp(a,b,n);}
int (*aw_script_entry)(const char *line);        /* keys.c */
void (*aw_dbg_script)(void);                     /* aw_console.c */
int AW_WorldToSource(const char *n,const float *l,float *g){(void)n;g[0]=l[0]*4;g[1]=l[1]*4;g[2]=l[2]*4;return 1;}
static char scene[64]="seyda";
const char *AW_SceneName(void){return scene;}
static int game_minute=10*60;static double clock_run;   /* the game's clock: a minute each 2 s, as timescale 30 */
int AW_ClockEnsure(void){return 1;}
void AW_ClockDate(int *y,int *mo,int *d,int *h,int *mi){*y=427;*mo=8;*d=16;*h=game_minute/60;*mi=game_minute%60;}
int AW_LampLitCount(void){return 0;}
int R_SkyExterior(void){return 1;}
int AW_GuardTorchNight(void){return 0;}
int aw_efrags_bad;int aw_scene_errors,aw_scene_errors_forced,aw_net_dropped,cl_parse_dropped;
int AW_DayNightFrozen(void){return 0;}
int AW_WorldUIActive(void){return 0;}
const char *AW_WorldUIName(void){return "";}
const char *AW_WaitWindowName(void){return "";}
int AW_DialWindowActive(void){return 0;}
int AW_LevelupBoxActive(void){return 0;}int AW_MsgBoxActive(void){return 0;}int AW_ListBoxActive(void){return 0;}
int AW_QuickCharActive(void){return 0;}int AW_CharacterActive(void){return 0;}int AW_SaveMenuActive(void){return 0;}
int AW_ReaderActive(void){return 0;}
int (*aw_cstrip_open_now)(void);
/* the death box (aw_view.c sets the hook aw_remote.c defines, DBG-SCREEN-NO-DEATH-BOX-74): up while death_up */
extern int (*aw_death_box_up)(void);
static int death_up;
static int death_box_up(void){return death_up;}
int aw_loadtrace_on;
unsigned long AW_LoadTraceBegin(int op,const void *f,const char *n,long b){(void)op;(void)f;(void)n;(void)b;return 0;}
void AW_LoadTraceEnd(unsigned long s,long r,const void *f){(void)s;(void)r;(void)f;}
/* the scene's and the save's state (aw_scene.c, aw_save.c) */
static int in_play=1;
int AW_SceneInPlay(void){return in_play;}
int AW_SaveLoadPending(void){return 0;}
void (*S_StartedHook)(const char *name);     /* snd_dma.c */
int Q_atoi(char *s){return atoi(s);}
/* aw_exec_values.c in the engine: the game's state the conditions read, here the fixture's own numbers; magicka,
 * fatigue and target have no reader here (a build that cannot read a state) */
static int test_health=40,test_most=100,test_gold=25,test_stage=10,test_dead=0,test_fight=0,test_skill=35;
static int test_value(int cond,const char *arg,double *value,char *seen,int size)
{
    switch(cond){
    case AW_EXEC_W_HEALTH:
        *value=*arg=='%'?100.0*test_health/test_most:test_health;
        snprintf(seen,size,"health %d of %d",test_health,test_most);return 1;
    case AW_EXEC_W_BOUNTY:*value=0;snprintf(seen,size,"bounty 0");return 1;
    case AW_EXEC_W_ITEM:
        if(strcmp(arg,"gold_001")){snprintf(seen,size,"no item %s",arg);return 0;}
        *value=test_gold;snprintf(seen,size,"item %s: %d carried",arg,test_gold);return 1;
    case AW_EXEC_W_JOURNAL:*value=test_stage;snprintf(seen,size,"journal %s: stage %d",arg,test_stage);return 1;
    /* the stats window's numbers (GAME-RECORDER-61: the macro recorder's repeat until a target) */
    case AW_EXEC_W_SKILL:
        if(strcmp(arg,"Light Armor")){snprintf(seen,size,"no skill %s (the stats window's names)",arg);return 0;}
        *value=test_skill;snprintf(seen,size,"Light Armor %d",test_skill);return 1;
    case AW_EXEC_W_ATTRIBUTE:*value=40;snprintf(seen,size,"Strength 40");return 1;
    case AW_EXEC_W_DEAD:case AW_EXEC_W_ALIVE:
        if(strcmp(arg,"fargoth")){snprintf(seen,size,"no actor %s in the game",arg);return 0;}
        *value=cond==AW_EXEC_W_DEAD?test_dead:!test_dead;snprintf(seen,size,"%s: %s",arg,test_dead?"dead":"alive");return 1;
    case AW_EXEC_W_HOSTILE:*value=test_fight;snprintf(seen,size,"%d fighting the player",test_fight);return 1;
    default:return 0;
    }
}
/* the events (aw_exec.h EVENTS), here the fixture's own bits; the command "closeboxes" clears them */
static unsigned test_ev;
static unsigned test_events(void){return test_ev;}
void AW_ExecValuesInit(void){aw_exec_value=test_value;aw_exec_events=test_events;}

/* console.c: every print reaches the executor; the executor's own lines are quiet (no notify line over the picture) */
int con_notify_quiet;static char console[262144];static int loud_batch_lines;
int con_asked_reply;static int unasked_batch_lines;   /* the executor's lines print with the debug text off */
int (*aw_exec_step_running)(void);                    /* console.c: the debug text switch's question */
void Con_Printf(char *fmt,...)
{
    char msg[1024];va_list a;
    va_start(a,fmt);vsnprintf(msg,sizeof msg,fmt,a);va_end(a);
    if(!strncmp(msg,"batch ",6) && !con_notify_quiet)loud_batch_lines++;
    if(!strncmp(msg,"batch ",6) && con_asked_reply<=0)unasked_batch_lines++;
    assert(strlen(console)+strlen(msg)<sizeof console);strcat(console,msg);   /* never a print left out unseen */
#ifdef AGA_CONSOLE_HOOK
    AGA_CONSOLE_HOOK(msg);   /* tests/aga_serial_quiet_test.c: console.c's calls of the serial debug link */
#endif
    AW_ExecConsole(msg);
}

/* cmd.c: the buffer (insert at the front, add at the end), one line a command, "wait" ends the frame's pass, an
 * unknown command is named to the executor before its line */
static char cbuf[8193];
sizebuf_t cmd_text={false,false,(byte *)cbuf,8192,0};
void Cbuf_AddText(char *t){int n=(int)strlen(t);assert(cmd_text.cursize+n<cmd_text.maxsize);memcpy(cbuf+cmd_text.cursize,t,n+1);cmd_text.cursize+=n;}
void Cbuf_InsertText(char *t){
    int n=(int)strlen(t);assert(cmd_text.cursize+n<cmd_text.maxsize);
    memmove(cbuf+n,cbuf,cmd_text.cursize+1);memcpy(cbuf,t,n);cmd_text.cursize+=n;
}
static char *argv_[16],argbuf[512],args_[512];static int argc_;
int Cmd_Argc(void){return argc_;}
char *Cmd_Argv(int i){return i>=0 && i<argc_?argv_[i]:"";}
char *Cmd_Args(void){return args_;}   /* the line after its first word, as typed */
static char *names[16];static xcommand_t functions[16];static int ncommands;
void Cmd_AddCommand(char *name,xcommand_t f){assert(ncommands<16);names[ncommands]=name;functions[ncommands++]=f;}
static int aborted;
static char pending_map[64];static int load_frames;static model_t world;
/* DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74: what `dbg aw hors` printed in the quest run of 14 December 2026 (v0.0.74-dev2),
 * one print a line as the game printed them: its reply (the third line), then, in the same step, the new game's map
 * load, 20 lines of 2,102 bytes */
static const char *const census_lines[]={
    "New Game reset: 30 states, all as at a fresh boot.\n",
    "Event: Item added (id: ring_keley, count 1, now 1)\n",
    "Created Hors: Nord, Barbarian, The Steed; walked out of the census office.\n",
    "New game: seyda is left as the last game had it; nothing of it is kept.\n",
    "Loading AmiWind v0.0.74-dev2: seyda...\n",
    "Heap maps/seyda-chim.chim outgoing: low 9769968 high 0 peak 9878064 / 13631488, gap 3861520 peak gap 3753424; cache "
    "3288768 peak 4746368, zone largest 19256\n",
    "Heap seyda after-unload: low 425168 high 0 peak 425168 / 13631488, gap 13206320 peak gap 13206320; cache 3288768 peak "
    "3288768, zone largest 19256\n",
    "Loading step: plaque: 11 ticks, 20 ms (disk 4 ms, 2 lookups), bar 0% to 0%\n",
    "Seyda Neen: CHIM frame map maps/seyda-chim.chim.\n",
    "Heap maps/seyda-chim.chim before-bsp: low 866144 high 0 peak 866144 / 13631488, gap 12765344 peak gap 12765344; cache "
    "3288768 peak 3288768, zone largest 19256\n",
    "Loading step: server: progs: 16 ticks, 11 ms (disk 7 ms, 1 lookups), bar 0% to 1%\n",
    "Heap maps/seyda-chim.chim after-bsp: low 1094624 high 0 peak 1094624 / 13631488, gap 12536864 peak gap 12536864; cache "
    "3288768 peak 3288768, zone largest 19256\n",
    "Loading step: server: world model: 165 ticks, 16 ms (disk 11 ms, 1 lookups), bar 1% to 2%\n",
    "Loading step: server: inline models: 1 ticks, 1 ms (disk 0 ms, 0 lookups), bar 2% to 2%\n",
    "Loading step: server: scenery: 58 ticks, 124 ms (disk 87 ms, 5 lookups), bar 5% to 52%\n",
    "Heap maps/seyda-chim.chim after-actors: low 8169104 high 112 peak 8174560 / 13631488, gap 5462272 peak gap 5456928; "
    "cache 4111440 peak 4742960, zone largest 19256\n",
    "Mem maps/seyda-chim.chim after-actors: hunk low 8169104 high 112; zone largest 19256 free 33120; cache 4111440 peak "
    "4742960; fast 1408392 largest 1370704; chip 1796360 largest 1796320\n",
    "Loading step: server: entities: 7100 ticks, 1975 ms (disk 1715 ms, 110 lookups), bar 68% to 70%\n",
    "Loading step: server: settle frame 1: 742 ticks, 257 ms (disk 250 ms, 12 lookups), bar 73% to 78%\n",
    "Loading step: server: settle frame 2: 0 ticks, 1 ms (disk 0 ms, 0 lookups), bar 78% to 79%\n",
    "Loading step: server: baseline: 0 ticks, 1 ms (disk 0 ms, 0 lookups), bar 79% to 79%\n",
    "Loading step: after the server spawn: 0 ticks, 0 ms (disk 0 ms, 0 lookups), bar 79% to 80%\n",
    "Loading step: client: connect local: 1 ticks, 1 ms (disk 0 ms, 0 lookups), bar 80% to 80%\n",
};
#define CENSUS_LINES ((int)(sizeof census_lines/sizeof *census_lines))
/* a line that comes frames after its command, as dbg goto's done line does */
static char arrive_text[128];static int arrive_frames,legs_tried;
static void tokenize(const char *line)
{
    char *p=argbuf;const char *q=line;
    while(*q==' ')q++;
    while(*q && *q!=' ')q++;
    while(*q==' ')q++;
    snprintf(args_,sizeof args_,"%s",q);
    snprintf(argbuf,sizeof argbuf,"%s",line);argc_=0;
    while(*p && argc_<16){
        while(*p==' ')*p++=0;
        if(!*p)break;
        if(*p=='"'){argv_[argc_++]=++p;while(*p && *p!='"')p++;if(*p)*p++=0;}
        else{argv_[argc_++]=p;while(*p && *p!=' ')p++;}
    }
}
static void run_line(const char *line)
{
    int i;char text[512];
    tokenize(line);
    if(!argc_)return;
    for(i=0;i<ncommands;i++)if(!strcmp(argv_[0],names[i])){functions[i]();return;}
    if(!strcmp(argv_[0],"echo")){
        text[0]=0;
        for(i=1;i<argc_;i++){if(i>1)strcat(text," ");strcat(text,argv_[i]);}
        Con_Printf("%s\n",text);return;
    }
    if(!strcmp(argv_[0],"time")){game_minute=atoi(argv_[1]);clock_run=0;return;}
    if(!strcmp(argv_[0],"aw_remote") && argc_==2){Cvar_Set("aw_remote",atoi(argv_[1])?"1":"0");return;}   /* cvar.c */
    if(!strcmp(argv_[0],"tp")){   /* a place change: the map loads over three frames */
        snprintf(pending_map,sizeof pending_map,"%s",argv_[1]);load_frames=3;in_play=0;sv.active=0;return;}
    if(!strcmp(argv_[0],"sounds")){
        if(S_StartedHook){S_StartedHook("fx/a.wav");S_StartedHook("fx/b.wav");S_StartedHook("fx/a.wav");}return;}
    if(!strcmp(argv_[0],"boom")){   /* host.c Host_Error: the executor first, then the frame ends (longjmp) */
        Con_Printf("Host_Error: a test error\n");AW_ExecHostError("a test error");aborted=1;return;}
    if(!strcmp(argv_[0],"spin")){Cbuf_InsertText("wait\nspin\n");return;}   /* never reaches what follows it */
    if(!strcmp(argv_[0],"closeboxes")){test_ev=0;return;}   /* every box and window closed, no event present */
    if(!strcmp(argv_[0],"later")){Cbuf_AddText("echo fr-added\n");return;}   /* text a command adds at the end */
    if(!strcmp(argv_[0],"census")){   /* dbg aw hors as the quest run printed it, and the load it starts */
        for(i=0;i<CENSUS_LINES;i++)Con_Printf("%s",census_lines[i]);
        snprintf(pending_map,sizeof pending_map,"%s",sv.name);load_frames=3;in_play=0;sv.active=0;return;}
    if(!strcmp(argv_[0],"fill") && argc_==3){   /* TEXT and its newline, then N bytes of lines (63 dots and a newline) */
        int n=atoi(argv_[1]),k;char piece[65];
        Con_Printf("%s\n",argv_[2]);
        for(;n>0;n-=k){k=n<64?n:64;memset(piece,'.',k-1);piece[k-1]='\n';piece[k]=0;Con_Printf("%s",piece);}
        return;}
    if(!strcmp(argv_[0],"pieces")){   /* each word one print, '~' a newline, +N that many letters with no newline */
        for(i=1;i<argc_;i++){
            char *p;
            if(argv_[i][0]=='+'){int n=atoi(argv_[i]+1);assert(n>0 && n<(int)sizeof text);memset(text,'y',n);text[n]=0;}
            else snprintf(text,sizeof text,"%s",argv_[i]);
            for(p=text;*p;p++)if(*p=='~')*p='\n';
            Con_Printf("%s",text);
        }
        return;}
    if(!strcmp(argv_[0],"goleg")){   /* a road leg: its done line two frames later, blocked the first time */
        snprintf(arrive_text,sizeof arrive_text,"%s",legs_tried++?"leg-done: reached\n":"leg-done: failed: blocked\n");
        arrive_frames=2;return;}
    if(!strcmp(argv_[0],"dbg") && argc_>=4 && !strcmp(argv_[1],"recorder")){
        /* DBGSCRIPT-MACRO-CHAIN-73: the replies of a recorded macro's steps as aw_recorder.c prints them; a name
         * holding "differs" ends with a difference: no "end: match" line */
        if(!strcmp(argv_[2],"begin"))Con_Printf("Recorder: %s begins from its save in seyda (5 frames, 1 checkpoints).\n",
                                                argv_[3]);
        else if(!strcmp(argv_[2],"frames") && argc_==6)Con_Printf("Recorder: %s frames %s-%s done.\n",argv_[3],argv_[4],
                                                                   argv_[5]);
        else if(!strcmp(argv_[2],"end") && strstr(argv_[3],"differs"))
            Con_Printf("RECORDER RESULT differs at checkpoint 1/1 (0:00, frame 4, in seyda): health 30, recorded 40; macro %s\n",
                       argv_[3]);
        else if(!strcmp(argv_[2],"end"))Con_Printf("Recorder: %s end: match.\n",argv_[3]);
        else if(!strcmp(argv_[2],"next") && argc_==5){   /* RECORDER-150-COMMAND-PARTS-77: as aw_recorder.c run_next */
            int r;
            snprintf(text,sizeof text,"%s.awdbg",argv_[4]);
            r=AW_ScriptGoOn(text);
            if(r==AW_SCRIPT_GOON_TAKEN)Con_Printf("Recorder: %s goes on with its next part %s.\n",argv_[3],argv_[4]);
            else if(r==AW_SCRIPT_GOON_NONE){
                Con_Printf("RECORDER RESULT macro %s: its next part %s is not in the script folders (awdbg/%s.awdbg) or "
                           "no script runs it\n",argv_[3],argv_[4],argv_[4]);
                AW_ScriptStop();}
            else{Con_Printf("RECORDER RESULT macro %s: its next part %s %s; the run stops here\n",argv_[3],argv_[4],
                            AW_ScriptGoOnWhy(r));
                 AW_ScriptStop();}
        }
        return;}
    AW_ExecUnknown(argv_[0]);
    Con_Printf("Unknown command \"%s\"\n",argv_[0]);
}
static void execute(void)
{
    char line[512];int n;char *e;
    while(cmd_text.cursize){
        e=strchr(cbuf,'\n');n=e?(int)(e-cbuf):cmd_text.cursize;
        assert(n<(int)sizeof line);memcpy(line,cbuf,n);line[n]=0;
        if(e)n++;
        memmove(cbuf,cbuf+n,cmd_text.cursize-n+1);cmd_text.cursize-=n;
        if(!strcmp(line,"wait"))return;
        run_line(line);
        if(aborted){aborted=0;return;}
    }
}

/* host.c _Host_Frame: the remote poll, then the executor just before the command buffer runs; a fixture that reads the
 * client defines AGA_CLIENT_HOOK, host.c's CL_ReadFromServer after the buffer. The frame is 1/8 s, so every emulated
 * time here is exact. */
#define FRAME 0.125
static void frame(double dt)
{
    realtime+=dt;host_framecount++;
    clock_run+=dt;while(clock_run>=2.0){clock_run-=2.0;game_minute=(game_minute+1)%1440;}
    if(load_frames && !--load_frames){
        sv.active=1;snprintf(sv.name,sizeof sv.name,"%s",pending_map);snprintf(scene,sizeof scene,"%s",pending_map);
        cls.signon=SIGNONS;cl.worldmodel=&world;in_play=1;
    }
    if(arrive_frames && !--arrive_frames)Con_Printf("%s",arrive_text);
    AW_RemotePoll();AW_ExecFrame();execute();
#ifdef AGA_CLIENT_HOOK
    AGA_CLIENT_HOOK();
#endif
}
#define DIR "aw-exec/"
static void send_file(const char *text)
{
    FILE *f=fopen(DIR "cmd.txt","wb");assert(f);fputs(text,f);fclose(f);
}
static int contains(const char *where,const char *what){return strstr(where,what)!=NULL;}
static int ended(const char *id)
{
    char done[64],refused[64];
    snprintf(done,sizeof done,"batch %s done: ",id);snprintf(refused,sizeof refused,"batch %s refused: ",id);
    return contains(console,done) || contains(console,refused);
}
static void run_until(const char *id,double seconds)
{
    double end=realtime+seconds;
    while(realtime<end && !ended(id))frame(FRAME);
    assert(ended(id));
}
static char *read_file(const char *path)
{
    /* the whole file: the trace of every batch of this test (scripts of 70 steps included) is well over 32 KiB, and a
     * cut file would hide the newest lines the later checks look for */
    static char text[1<<20];FILE *f=fopen(path,"rb");size_t n=0;
    text[0]=0;
    if(f){n=fread(text,1,sizeof text-1,f);assert(!fread(text+n,1,1,f));fclose(f);}   /* never cut: refused when longer */
    text[n]=0;return text;
}
static int count(const char *text,const char *what)
{
    int n=0;const char *p=text;
    while((p=strstr(p,what))){n++;p+=strlen(what);}
    return n;
}
/* the trace line of ID's step K in STATE (its first, from the line start) */
static const char *trace_line(const char *trace,const char *id,int k,int n,const char *state)
{
    static char line[1024];char head[96];const char *p,*e;
    snprintf(head,sizeof head,"awx1 %s %d/%d %s t=",id,k,n,state);
    p=strstr(trace,head);
    if(!p)return NULL;
    e=strchr(p,'\n');
    snprintf(line,sizeof line,"%.*s",(int)(e?e-p:(long)strlen(p)),p);
    return line;
}
/* the frame step K of ID started in (its running line's f=) */
static int step_frame(const char *trace,const char *id,int k,int n)
{
    const char *l=trace_line(trace,id,k,n,"running"),*f;
    assert(l);f=strstr(l," f=");assert(f);
    return atoi(f+3);
}

static void rules(void)
{
    aw_exec_batch_t b;char why[200],text[64],line[600];int len;double v;
    /* the numbers: plain decimals, at most nine digits; seconds as three decimals, never the C library's floats */
    assert(AW_ExecNumber("12",&v) && v==12 && AW_ExecNumber("0.5",&v) && v==.5);
    assert(!AW_ExecNumber("-1",&v) && !AW_ExecNumber("1e3",&v) && !AW_ExecNumber("",&v) && !AW_ExecNumber(".",&v));
    assert(!AW_ExecNumber("1234567890",&v) && !AW_ExecNumber("1.2.3",&v));
    assert(!strcmp(AW_ExecSeconds(text,sizeof text,1.2345),"1.235") && !strcmp(AW_ExecSeconds(text,sizeof text,-3),"0.000"));
    assert(!strcmp(AW_ExecSeconds(text,sizeof text,3600),"3600.000"));
    /* the clock reached: between two looks, across midnight */
    assert(AW_ExecClockPassed(-1,720,720) && !AW_ExecClockPassed(-1,721,720) && AW_ExecClockPassed(719,721,720));
    assert(AW_ExecClockPassed(1439,1,0) && !AW_ExecClockPassed(1439,1,5) && AW_ExecClockPassed(100,100,100));
    assert(!AW_ExecClockPassed(700,710,720) && AW_ExecClockPassed(1430,2,1435));
    /* a step: one command; the one-line form's separators and Quake's ';' outside quotes refused, ';' in quotes kept */
    AW_ExecBatchInit(&b,"rules","file");
    assert(AW_ExecAddStep(&b,"  dbg tp vivec  ",why,sizeof why) && !strcmp(AW_ExecStepText(&b,0),"dbg tp vivec"));
    assert(b.steps[0].kind==AW_EXEC_CMD && b.steps[0].state==AW_EXEC_SUBMITTED);
    assert(!AW_ExecAddStep(&b,"echo a|b",why,sizeof why) && contains(why,"'|'"));
    assert(!AW_ExecAddStep(&b,"echo a >> b",why,sizeof why) && contains(why,"'>>'"));
    assert(AW_ExecAddStep(&b,"echo a > b",why,sizeof why));   /* one '>' is text */
    assert(!AW_ExecAddStep(&b,"echo a; echo b",why,sizeof why) && contains(why,"';'"));
    assert(AW_ExecAddStep(&b,"echo \"a; b\"",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"cmd echo",why,sizeof why) && contains(why,"'cmd'"));
    assert(!AW_ExecAddStep(&b,"awbatch end rules",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"echo\ttab",why,sizeof why) && !AW_ExecAddStep(&b,"   ",why,sizeof why));
    memset(line,'x',256);line[256]=0;assert(!AW_ExecAddStep(&b,line,why,sizeof why) && contains(why,"255"));
    line[255]=0;assert(AW_ExecAddStep(&b,line,why,sizeof why));
    /* sleep: its own name for a timed wait (Quake's wait stays one frame) */
    assert(AW_ExecAddStep(&b,"sleep 2.5",why,sizeof why) && b.steps[b.count-1].kind==AW_EXEC_SLEEP && b.steps[b.count-1].seconds==2.5);
    assert(!AW_ExecAddStep(&b,"sleep",why,sizeof why) && !AW_ExecAddStep(&b,"sleep 0",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"sleep 3601",why,sizeof why) && !AW_ExecAddStep(&b,"sleep 1 2",why,sizeof why));
    assert(AW_ExecAddStep(&b,"wait",why,sizeof why) && b.steps[b.count-1].kind==AW_EXEC_CMD);
    /* waitfor: a condition, its word or text, a timeout (60 s when none) */
    assert(AW_ExecAddStep(&b,"waitfor loaded",why,sizeof why) && b.steps[b.count-1].cond==AW_EXEC_W_LOADED && b.steps[b.count-1].seconds==60);
    assert(AW_ExecAddStep(&b,"waitfor map vivec timeout 120",why,sizeof why) && b.steps[b.count-1].cond==AW_EXEC_W_MAP);
    assert(!strcmp(AW_ExecStepArg(&b,b.count-1),"vivec") && b.steps[b.count-1].seconds==120);
    assert(AW_ExecAddStep(&b,"waitfor line \"Scene ready  here\" timeout 5",why,sizeof why));
    assert(!strcmp(AW_ExecStepArg(&b,b.count-1),"Scene ready  here") && b.steps[b.count-1].seconds==5);
    assert(AW_ExecAddStep(&b,"waitfor line Unknown command",why,sizeof why) && !strcmp(AW_ExecStepArg(&b,b.count-1),"Unknown command"));
    assert(AW_ExecAddStep(&b,"waitfor clock 23:59",why,sizeof why) && b.steps[b.count-1].minute==1439);
    assert(AW_ExecAddStep(&b,"waitfor screen inventory",why,sizeof why) && b.steps[b.count-1].cond==AW_EXEC_W_SCREEN);
    assert(!AW_ExecAddStep(&b,"waitfor",why,sizeof why) && !AW_ExecAddStep(&b,"waitfor nothing",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"waitfor loaded now",why,sizeof why) && !AW_ExecAddStep(&b,"waitfor clock 24:00",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"waitfor clock 9:00",why,sizeof why) && !AW_ExecAddStep(&b,"waitfor map",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"waitfor map a b",why,sizeof why) && !AW_ExecAddStep(&b,"waitfor loaded timeout 0",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"waitfor loaded timeout 4000",why,sizeof why));
    /* assert: waitfor's conditions, looked at once (no timeout); a refusal names its verb. No script inside a script */
    assert(AW_ExecAddStep(&b,"assert map vivec",why,sizeof why) && b.steps[b.count-1].kind==AW_EXEC_ASSERT);
    assert(b.steps[b.count-1].cond==AW_EXEC_W_MAP && !strcmp(AW_ExecStepArg(&b,b.count-1),"vivec"));
    assert(!AW_ExecAddStep(&b,"assert loaded timeout 5",why,sizeof why) && contains(why,"assert takes no timeout"));
    assert(!AW_ExecAddStep(&b,"assert nothing",why,sizeof why) && !strncmp(why,"assert: not a condition",23));
    assert(!AW_ExecAddStep(&b,"waitfor nothing",why,sizeof why) && !strncmp(why,"waitfor: not a condition",24));
    assert(!AW_ExecAddStep(&b,"dbgscript echo x",why,sizeof why) && contains(why,"no nesting"));
    assert(!AW_ExecAddStep(&b,"DBG Script loadfile a",why,sizeof why) && contains(why,"no nesting"));
    assert(AW_ExecAddStep(&b,"dbg scripted",why,sizeof why) && b.steps[b.count-1].kind==AW_EXEC_CMD);
    /* conditions: if (looked at once), else, end or endif; the jumps; open and stray blocks refused */
    {aw_exec_batch_t c;int i;
     AW_ExecBatchInit(&c,"c1","script");
     assert(!AW_ExecAddStep(&c,"else",why,sizeof why) && !strcmp(why,"else without an open if"));
     assert(!AW_ExecAddStep(&c,"end",why,sizeof why) && !strcmp(why,"end without an open if"));
     assert(!AW_ExecAddStep(&c,"if loaded timeout 5",why,sizeof why) && contains(why,"if takes no timeout"));
     assert(!AW_ExecAddStep(&c,"if nothing",why,sizeof why) && !strncmp(why,"if: not a condition",19));
     assert(AW_ExecAddStep(&c,"if map vivec",why,sizeof why) && c.steps[0].kind==AW_EXEC_IF && c.depth==1);
     assert(!AW_ExecAddStep(&c,"else now",why,sizeof why) && !strcmp(why,"else takes no word after it"));
     assert(AW_ExecAddStep(&c,"echo a",why,sizeof why) && AW_ExecAddStep(&c,"else",why,sizeof why));
     assert(!AW_ExecAddStep(&c,"else",why,sizeof why) && !strcmp(why,"else without an open if"));   /* one else */
     assert(AW_ExecAddStep(&c,"if screen game",why,sizeof why) && AW_ExecAddStep(&c,"echo b",why,sizeof why));
     assert(AW_ExecBlockOpen(&c,why,sizeof why) && !strcmp(why,"step 3 opens a block (if) that has no end"));   /* else */
     assert(AW_ExecAddStep(&c,"endif",why,sizeof why) && AW_ExecAddStep(&c,"end",why,sizeof why) && !c.depth);
     assert(c.steps[0].jump==3 && c.steps[2].kind==AW_EXEC_ELSE && c.steps[2].jump==6);   /* if: after else; else: end */
     assert(c.steps[3].jump==5 && c.steps[5].kind==AW_EXEC_END && !AW_ExecBlockOpen(&c,why,sizeof why));
     for(i=0;i<8;i++)assert(AW_ExecAddStep(&c,"if loaded",why,sizeof why));
     assert(!AW_ExecAddStep(&c,"if loaded",why,sizeof why) && !strcmp(why,"blocks nested deeper than 8"));
     assert(!AW_ExecParseBatch("awbatch begin c2 steps 2\nif loaded\necho x\nawbatch end c2\n",0,&c,why,sizeof why) &&
            !strcmp(why,"step 1 opens a block (if) that has no end"));
     assert(!strcmp(AW_ExecStateName(AW_EXEC_SKIPPED),"skipped") && !strcmp(AW_ExecStateName(AW_EXEC_SCREEN),"screen"));
     /* repeats: retry N STEP (the step itself, with its tries), until CONDITION [tries N] ... end; one at a time */
     AW_ExecBatchInit(&c,"c3","script");
     assert(AW_ExecAddStep(&c,"retry 3 dbg give x",why,sizeof why) && c.steps[0].kind==AW_EXEC_CMD &&
            c.steps[0].tries==3 && !strcmp(AW_ExecStepText(&c,0),"dbg give x"));
     assert(!AW_ExecAddStep(&c,"retry 1 echo x",why,sizeof why) && contains(why,"from 2 to 99"));
     assert(!AW_ExecAddStep(&c,"retry 3",why,sizeof why) && !strcmp(why,"retry needs the step after its number"));
     assert(!AW_ExecAddStep(&c,"retry 3 if loaded",why,sizeof why) && contains(why,"retry takes one step"));
     assert(!AW_ExecAddStep(&c,"until loaded timeout 5",why,sizeof why) && contains(why,"until takes no timeout"));
     assert(!AW_ExecAddStep(&c,"until loaded tries 0",why,sizeof why) && contains(why,"from 1 to 99"));
     assert(AW_ExecAddStep(&c,"until loaded",why,sizeof why) && c.steps[1].kind==AW_EXEC_UNTIL && c.steps[1].tries==10);
     assert(!AW_ExecAddStep(&c,"until loaded",why,sizeof why) && contains(why,"an until inside an until"));
     assert(!AW_ExecAddStep(&c,"retry 2 echo y",why,sizeof why) && contains(why,"a retry inside an until"));
     assert(AW_ExecAddStep(&c,"if loaded",why,sizeof why) && AW_ExecAddStep(&c,"echo z",why,sizeof why) &&
            AW_ExecAddStep(&c,"end",why,sizeof why));
     assert(AW_ExecBlockOpen(&c,why,sizeof why) && !strcmp(why,"step 2 opens a block (until) that has no end"));
     assert(AW_ExecAddStep(&c,"end",why,sizeof why) && !c.depth);
     assert(c.steps[1].jump==5 && c.steps[5].jump==1 && c.steps[4].jump==0);   /* the until's end looks back */
     assert(!c.steps[1].repeat && c.steps[2].repeat==2 && c.steps[4].repeat==2 && c.steps[5].repeat==2);
     AW_ExecBatchInit(&c,"c4","script");
     assert(AW_ExecAddStep(&c,"until map balmora tries 3",why,sizeof why) && c.steps[0].tries==3 &&
            c.steps[0].cond==AW_EXEC_W_MAP && !strcmp(AW_ExecStepArg(&c,0),"balmora"));
     /* the game's state: a number with its comparison, an id as written (quotes off), refusals naming the form */
     AW_ExecBatchInit(&c,"c5","script");
     assert(AW_ExecAddStep(&c,"if health < 50",why,sizeof why) && c.steps[0].cond==AW_EXEC_W_HEALTH &&
            c.steps[0].op==AW_EXEC_OP_LT && c.steps[0].number==50);
     assert(AW_ExecAddStep(&c,"assert item \"chargen statssheet\" >= 1",why,sizeof why) && c.steps[1].op==AW_EXEC_OP_GE &&
            c.steps[1].cond==AW_EXEC_W_ITEM && !strcmp(AW_ExecStepArg(&c,1),"chargen statssheet"));
     assert(AW_ExecAddStep(&c,"waitfor journal a1_1_findspymaster == 10 timeout 5",why,sizeof why) &&
            c.steps[2].cond==AW_EXEC_W_JOURNAL && c.steps[2].op==AW_EXEC_OP_EQ && c.steps[2].seconds==5 &&
            c.steps[2].number==10 && !strcmp(AW_ExecStepArg(&c,2),"a1_1_findspymaster"));
     assert(AW_ExecAddStep(&c,"until dead fargoth",why,sizeof why) && c.steps[3].cond==AW_EXEC_W_DEAD &&
            AW_ExecAddStep(&c,"end",why,sizeof why));
     assert(AW_ExecAddStep(&c,"assert hostile",why,sizeof why) && c.steps[5].cond==AW_EXEC_W_HOSTILE);
     assert(AW_ExecAddStep(&c,"if target Fargoth",why,sizeof why) && c.steps[6].cond==AW_EXEC_W_TARGET &&
            !strcmp(AW_ExecStepArg(&c,6),"Fargoth"));
     assert(!AW_ExecAddStep(&c,"if health 50",why,sizeof why) && contains(why,"if health, magicka, fatigue and bounty take <"));
     /* a bar in percent of its own maximum: the argument "%", the number without it; no other number takes one */
     {aw_exec_batch_t p;
      AW_ExecBatchInit(&p,"c5p","script");
      assert(AW_ExecAddStep(&p,"assert health >= 100%",why,sizeof why) && p.steps[0].cond==AW_EXEC_W_HEALTH &&
             p.steps[0].op==AW_EXEC_OP_GE && p.steps[0].number==100 && !strcmp(AW_ExecStepArg(&p,0),"%") &&
             !strcmp(AW_ExecStepText(&p,0),"assert health >= 100%"));
      assert(AW_ExecAddStep(&p,"waitfor fatigue > 12.5% timeout 5",why,sizeof why) && p.steps[1].cond==AW_EXEC_W_FATIGUE &&
             p.steps[1].number==12.5 && p.steps[1].seconds==5 && !strcmp(AW_ExecStepArg(&p,1),"%"));
      assert(AW_ExecAddStep(&p,"assert magicka < 50",why,sizeof why) && !*AW_ExecStepArg(&p,2));
      assert(!AW_ExecAddStep(&p,"assert bounty < 5%",why,sizeof why) && contains(why,"then a number"));
      assert(!AW_ExecAddStep(&p,"assert health > %",why,sizeof why) && !AW_ExecAddStep(&p,"assert health > 5%%",why,sizeof why) &&
             !AW_ExecAddStep(&p,"assert item gold_001 > 5%",why,sizeof why) && p.count==3);}
     assert(!AW_ExecAddStep(&c,"if bounty < x",why,sizeof why) && contains(why,"then a number"));
     assert(!AW_ExecAddStep(&c,"if item < 5",why,sizeof why) && contains(why,"if item and journal take an id"));
     /* a skill or an attribute by its name in the stats window, a name of two words kept as written */
     assert(AW_ExecAddStep(&c,"waitfor skill Light Armor >= 30 timeout 5",why,sizeof why) &&
            c.steps[7].cond==AW_EXEC_W_SKILL && c.steps[7].op==AW_EXEC_OP_GE && c.steps[7].number==30 &&
            !strcmp(AW_ExecStepArg(&c,7),"Light Armor"));
     assert(AW_ExecAddStep(&c,"assert attribute strength = 40",why,sizeof why) && c.steps[8].cond==AW_EXEC_W_ATTRIBUTE &&
            !strcmp(AW_ExecStepArg(&c,8),"strength") && !strcmp(AW_ExecCondName(AW_EXEC_W_ATTRIBUTE),"attribute"));
     assert(!AW_ExecAddStep(&c,"if skill >= 30",why,sizeof why) && contains(why,"(skill and attribute a name)"));
     assert(!AW_ExecAddStep(&c,"if attribute strength 40",why,sizeof why) && contains(why,"then a number"));
     assert(!AW_ExecAddStep(&c,"if hostile now",why,sizeof why) && !strcmp(why,"if hostile takes no word after it"));
     assert(!AW_ExecAddStep(&c,"if dead",why,sizeof why) && contains(why,"need the word or text"));
     assert(!strcmp(AW_ExecOpName(AW_EXEC_OP_NE),"!=") && !strcmp(AW_ExecCondName(AW_EXEC_W_TARGET),"target"));
     /* DBG-INTERACT-FIND-LADDER-75: the use key's own focus, by a record id of more words or one placement's number */
     {aw_exec_batch_t d;AW_ExecBatchInit(&d,"c6","script");
      assert(AW_ExecAddStep(&d,"waitfor focus caius cosades timeout 10",why,sizeof why) && d.steps[0].cond==AW_EXEC_W_FOCUS &&
             d.steps[0].seconds==10 && !strcmp(AW_ExecStepArg(&d,0),"caius cosades"));
      assert(AW_ExecAddStep(&d,"assert focus ref 117172",why,sizeof why) && d.steps[1].cond==AW_EXEC_W_FOCUS &&
             !strcmp(AW_ExecStepArg(&d,1),"ref 117172"));
      assert(!AW_ExecAddStep(&d,"if focus",why,sizeof why) && contains(why,"target and focus need the word"));
      assert(!AW_ExecAddStep(&d,"if focus ref",why,sizeof why) && contains(why,"focus ref takes a reference number"));
      assert(!AW_ExecAddStep(&d,"if focused fargoth",why,sizeof why) && contains(why,"hostile, target, focus)"));
      assert(!strcmp(AW_ExecCondName(AW_EXEC_W_FOCUS),"focus") && AW_EXEC_W_FOCUS+1==AW_EXEC_CONDS);}
     assert(AW_ExecCompare(40,AW_EXEC_OP_LT,50) && !AW_ExecCompare(50,AW_EXEC_OP_LT,50) && AW_ExecCompare(50,AW_EXEC_OP_LE,50) &&
            AW_ExecCompare(3,AW_EXEC_OP_NE,4) && !AW_ExecCompare(3,AW_EXEC_OP_EQ,4) && AW_ExecCompare(5,AW_EXEC_OP_GT,4.5));}
    assert(!strcmp(AW_ExecCondName(AW_EXEC_W_CLOCK),"clock") && !strcmp(AW_ExecStateName(AW_EXEC_TIMED_OUT),"timed-out"));
    assert(!strcmp(AW_ExecStateName(AW_EXEC_HANG),"hang") && !strcmp(AW_ExecStateName(AW_EXEC_NOT_RUN),"not-run"));
    /* 64 steps at most */
    AW_ExecBatchInit(&b,"many","file");
    for(len=0;len<64;len++)assert(AW_ExecAddStep(&b,"echo x",why,sizeof why));
    assert(!AW_ExecAddStep(&b,"echo x",why,sizeof why) && contains(why,"64"));
    /* a batch file: a header with its count, the steps, the end line; comments and blank lines left out; CRLF kept */
    assert(AW_ExecIsBatch("awbatch begin a steps 1\n") && AW_ExecIsBatch("\r\n awbatch x") && !AW_ExecIsBatch("echo awbatch"));
    assert(!AW_ExecIsBatch("awbatchx") && !AW_ExecIsBatch(""));
    assert(AW_ExecParseBatch("awbatch begin a1 steps 2 onerror continue timeout 30 hang 9\r\n// note\r\n\r\necho 1\r\nsleep 1\r\nawbatch end a1\r\n",
                             0,&b,why,sizeof why));
    assert(!strcmp(b.id,"a1") && b.count==2 && b.on_error_continue && b.timeout==30 && b.hang==9 && !strcmp(b.source,"file"));
    assert(AW_ExecParseBatch("awbatch begin a2 steps 1\necho 1\nawbatch end a2",0,&b,why,sizeof why));
    assert(b.timeout==600 && b.hang==120 && !b.on_error_continue);
    assert(!AW_ExecParseBatch("awbatch begin a3 steps 2\necho 1\nawbatch end a3\n",0,&b,why,sizeof why) && contains(why,"says 2 steps, the file holds 1"));
    assert(!AW_ExecParseBatch("awbatch begin a4 steps 1\necho 1\n",0,&b,why,sizeof why) && contains(why,"no end line") && !strcmp(b.id,"a4"));
    assert(!AW_ExecParseBatch("awbatch begin a5 steps 1\necho 1\nawbatch end other\n",0,&b,why,sizeof why) && contains(why,"awbatch end a5"));
    assert(!AW_ExecParseBatch("awbatch begin a6 steps 1\necho 1\nawbatch end a6\necho 2\n",0,&b,why,sizeof why) && contains(why,"after the end line"));
    assert(!AW_ExecParseBatch("awbatch begin a7 steps 1\necho 1|2\nawbatch end a7\n",0,&b,why,sizeof why) && contains(why,"step 1 (line 2)"));
    assert(!AW_ExecParseBatch("awbatch begin a8 steps 1\necho 1\nawbatch end a8\n",1,&b,why,sizeof why) && contains(why,"larger than 4096"));
    assert(!AW_ExecParseBatch("awbatch begin end steps 1\n",0,&b,why,sizeof why) && contains(why,"batch name"));
    assert(!AW_ExecParseBatch("awbatch begin a/9 steps 1\n",0,&b,why,sizeof why));
    assert(!AW_ExecParseBatch("awbatch begin a10\necho\nawbatch end a10\n",0,&b,why,sizeof why) && contains(why,"steps N"));
    assert(!AW_ExecParseBatch("awbatch begin a11 steps 1.5\n",0,&b,why,sizeof why));
    assert(!AW_ExecParseBatch("awbatch begin a12 steps 65\n",0,&b,why,sizeof why));
    assert(!AW_ExecParseBatch("awbatch begin a13 steps 1 onerror maybe\n",0,&b,why,sizeof why));
    assert(!AW_ExecParseBatch("awbatch begin a14 steps 1 colour 3\n",0,&b,why,sizeof why));
    assert(!AW_ExecParseBatch("awbatch begin a15 steps 1 timeout\n",0,&b,why,sizeof why));
    /* the trace line: '|' and control characters out of the detail and the sounds */
    AW_ExecBatchInit(&b,"tr","file");assert(AW_ExecAddStep(&b,"echo 1",why,sizeof why));
    AW_ExecTraceLine(line,sizeof line,&b,1,AW_EXEC_FAILED,12.5,77,0.25,"echo 1","a|b\tc",NULL);
    assert(!strcmp(line,"awx1 tr 1/1 failed t=12.500 f=77 took=0.250 | echo 1 | a b c | -\n"));
    AW_ExecTraceLine(line,sizeof line,&b,0,AW_EXEC_ACCEPTED,0,1,0,"awbatch begin tr",NULL,"x|y");
    assert(!strcmp(line,"awx1 tr 0/1 accepted t=0.000 f=1 took=0.000 | awbatch begin tr | - | x y\n"));
    /* the sounds of a step: each once, refused when full */
    {char list[16]="";int n=0;
     assert(AW_ExecSoundAdd(list,sizeof list,&n,"abcdefgh") && AW_ExecSoundAdd(list,sizeof list,&n,"abcdefgh") && n==8);
     assert(AW_ExecSoundAdd(list,sizeof list,&n,"ijklmn") && !strcmp(list,"abcdefgh,ijklmn") && n==15);
     assert(!AW_ExecSoundAdd(list,sizeof list,&n,"x") && AW_ExecSoundAdd(list,sizeof list,&n,"ijklmn"));}
    puts("executor rules: steps, separators, sleep, waitfor, batch files, numbers, clock, trace line, sounds");
}

static void write_text(const char *path,const char *text)
{
    FILE *f=fopen(path,"wb");assert(f);fputs(text,f);fclose(f);
}
/* frames until TEXT is on the console (at most SECONDS of emulated time) */
static void run_until_text(const char *text,double seconds)
{
    double end=realtime+seconds;
    while(realtime<end && !contains(console,text))frame(FRAME);
    assert(contains(console,text));
}
static void type_line(const char *line)   /* a console line, as typed */
{
    char text[600];
    snprintf(text,sizeof text,"%s\n",line);Cbuf_AddText(text);
}

/* DBGSCRIPT-MACRO-CHAIN-73: the macro library's recorded sample (tests/macros/mechanics/tooling/recorded_sample.awdbg)
 * as the recorder's writer made it, line by line; tests/test_dbgscript_macro_chain.py keeps this copy equal to it */
static const char *const recorded_sample[]={
    "#% macro 1\n",
    "#% what: A format sample of a recorded macro, written by the recorder's own code from a test fixture\n",
    "#% title: Recorded macro sample\n",
    "#% menu: no\n",
    "#% feature: tooling\n",
    "#% register: none\n",
    "#% kind: recorded\n",
    "#% recording: recorded_sample.awr\n",
    "#% level: B\n",
    "#% shortcuts: none\n",
    "#% start: in-play\n",
    "#% place: map seyda exterior base cell \"-2,-9\" region \"Bitter Coast Region\" local 1024 -2048 96 global -11264 -71680 384 facing 270 tilt 0\n",
    "#% expect: in-play\n",
    "#% budget: 121\n",
    "#% last-pass: unrecorded\n",
    "#% end\n",
    "# Written by the gameplay recorder with AmiWind v0.0.73 (a test fixture):\n",
    "# 5 frames, 0:00 of game time, 1 console command. The stretches of play replay the frames of\n",
    "# recorded_sample.awr beside it; each console command runs where it was typed (docs/GAME_RECORDER.md, macros).\n",
    "dbg recorder begin mechanics/tooling/recorded_sample\n",
    "waitfor line Recorder: mechanics/tooling/recorded_sample begins timeout 300\n",
    "dbg recorder frames mechanics/tooling/recorded_sample 0 3\n",
    "waitfor line Recorder: mechanics/tooling/recorded_sample frames 0-3 done timeout 61\n",
    "echo recorded sample\n",
    "dbg recorder frames mechanics/tooling/recorded_sample 3 5\n",
    "waitfor line Recorder: mechanics/tooling/recorded_sample frames 3-5 done timeout 61\n",
    "dbg recorder end mechanics/tooling/recorded_sample\n",
    "waitfor line Recorder: mechanics/tooling/recorded_sample end: match timeout 60\n",
    NULL};
/* the sample under the name NAME (each "recorded_sample" in it replaced) into PATH */
static void recorded_write(const char *path,const char *name)
{
    static char text[4096];char *o=text;const char *p;int i;
    for(i=0;recorded_sample[i];i++)
        for(p=recorded_sample[i];*p;){
            if(!strncmp(p,"recorded_sample",15)){o+=sprintf(o,"%s",name);p+=15;}
            else *o++=*p++;
        }
    *o=0;assert(o<text+sizeof text);
    write_text(path,text);
}
/* RECORDER-150-COMMAND-PARTS-77: part NAME of a long recording as the recorder's writer makes it (aw_macro_rules.c
 * AW_MacroWrite): COUNT console commands "echo long-N" from FIRST on, each after a stretch of one frame, then its end
 * and, when NEXT is given, its last step naming the next part */
static void part_write(const char *path,const char *name,int first,int count,const char *next)
{
    static const char head[]="#% macro 1\n#% what: A part of a long recording\n#% register: none\n#% kind: recorded\n"
        "#% recording: x.awr\n#% level: B\n#% shortcuts: none\n#% start: in-play\n#% place: anywhere\n"
        "#% expect: in-play\n#% budget: 300\n#% last-pass: unrecorded\n#% end\n";
    static char text[32768];char *o=text;int i;
    memcpy(o,head,sizeof head-1);o+=sizeof head-1;
    o+=sprintf(o,"# Part of the recording; %s.\n",next?"it goes on":"its last");
    o+=sprintf(o,"dbg recorder begin %s\nwaitfor line Recorder: %s begins timeout 300\n",name,name);
    for(i=0;i<count;i++)
        o+=sprintf(o,"dbg recorder frames %s %d %d\nwaitfor line Recorder: %s frames %d-%d done timeout 61\necho long-%d\n",
                   name,i,i+1,name,i,i+1,first+i);
    o+=sprintf(o,"dbg recorder end %s\nwaitfor line Recorder: %s end: match timeout 60\n",name,name);
    if(next)o+=sprintf(o,"dbg recorder next %s %s\n",name,next);
    assert(o<text+sizeof text);
    write_text(path,text);
}
static int count_of(const char *where,const char *what)   /* how often WHAT is in WHERE */
{
    int n=0;const char *p=where;
    while((p=strstr(p,what))!=NULL){n++;p+=strlen(what);}
    return n;
}
/* RECORDER-150-COMMAND-PARTS-77, round 2: A RUN GOES THROUGH A FILE ONCE (aw_script.h AW_ScriptGoOn). Parts that name
 * each other ran for ever (a fresh timeout for every batch): A -> B -> A, and a part naming itself, now stop where the
 * run would go through a file again, with one done line, each file's commands once; a chain over AW_SCRIPT_FILES_MAX
 * files stops at the file after the last; a run's files are given back at its end (the next run takes them anew) */
static void frames_for(double seconds){double end=realtime+seconds;while(realtime<end)frame(FRAME);}
static void goes_round(void)
{
    char path[96],name[64],next[64];const char *r;int i;
    mkdir(DIR "awdbg/routes",0777);
    /* A -> B -> A: both parts run once, then B's next step is refused and the run stops there */
    part_write(DIR "awdbg/routes/ring.awdbg","routes/ring",0,1,"routes/ring-002");
    part_write(DIR "awdbg/routes/ring-002.awdbg","routes/ring-002",1,1,"routes/ring");
    console[0]=0;
    type_line("dbgscript run routes/ring");
    run_until_text("dbgscript routes/ring.awdbg done: ",120);
    frames_for(30);   /* nothing more comes: the run is over, nothing goes on */
    assert(count_of(console,"dbgscript routes/ring.awdbg done: ")==1);
    assert(!contains(console,"dbgscript routes/ring.awdbg done: completed"));
    assert(count_of(console,"\nlong-0\n")==1 && count_of(console,"\nlong-1\n")==1);
    assert(count_of(console,"dbgscript routes/ring.awdbg goes on with ")==1);
    assert(contains(console,"dbgscript routes/ring.awdbg goes on with routes/ring-002.awdbg: "));
    assert(contains(console,"RECORDER RESULT macro routes/ring-002: its next part routes/ring ran in this run already (the "
                            "parts go round: a part names a part the run went through before; a file runs once a run); "
                            "the run stops here"));
    r=read_file(DIR "routes-ring.awdbg.result");
    assert(count_of(r,"dbgscript routes/ring.awdbg done: ")==1 && count_of(r,"dbgscript routes/ring.awdbg goes on with")==1);
    assert(!AW_ScriptGoOn("routes/ring.awdbg"));   /* the run is over: its files were given back */
    /* a part that names itself: refused at its first next step, its commands once */
    part_write(DIR "awdbg/routes/self.awdbg","routes/self",7,1,"routes/self");
    console[0]=0;
    type_line("dbgscript run routes/self");
    run_until_text("dbgscript routes/self.awdbg done: ",120);
    frames_for(30);
    assert(count_of(console,"\nlong-7\n")==1 && !contains(console,"goes on with") &&
           count_of(console,"dbgscript routes/self.awdbg done: ")==1);
    assert(contains(console,"RECORDER RESULT macro routes/self: its next part routes/self ran in this run already"));
    /* a ring entered from outside it (X -> A -> B -> A): X, A and B once */
    part_write(DIR "awdbg/routes/into.awdbg","routes/into",8,1,"routes/ring");
    console[0]=0;
    type_line("dbgscript run routes/into");
    run_until_text("dbgscript routes/into.awdbg done: ",120);
    frames_for(30);
    assert(count_of(console,"\nlong-8\n")==1 && count_of(console,"\nlong-0\n")==1 && count_of(console,"\nlong-1\n")==1);
    assert(count_of(console,"goes on with routes/")==2 && count_of(console,"dbgscript routes/into.awdbg done: ")==1);
    assert(contains(console,"RECORDER RESULT macro routes/ring-002: its next part routes/ring ran in this run already"));
    /* the most files one run goes through: a chain of AW_SCRIPT_FILES_MAX + 1 one-step files runs the first
     * AW_SCRIPT_FILES_MAX and stops at the next one's step; the first run after it runs again from its start */
    mkdir(DIR "awdbg/routes/cap",0777);
    for(i=1;i<=AW_SCRIPT_FILES_MAX+1;i++){
        snprintf(path,sizeof path,DIR "awdbg/routes/cap/c-%03d.awdbg",i);
        snprintf(name,sizeof name,"routes/cap/c-%03d",i);snprintf(next,sizeof next,"routes/cap/c-%03d",i+1);
        {char text[200];snprintf(text,sizeof text,"echo cap-%d\ndbg recorder next %s %s\n",i,name,next);
         write_text(path,text);}
    }
    {int on=0,saw_last=0,saw_over=0,refused=0,done=0;double end=realtime+4000;   /* (the console read in pieces) */
     console[0]=0;
     type_line("dbgscript run routes/cap/c-001");
     while(realtime<end && !done){
         frame(FRAME);
         done=contains(console,"dbgscript routes/cap/c-001.awdbg done: ");
         if(done || strlen(console)>sizeof console/2){
             on+=count_of(console,"dbgscript routes/cap/c-001.awdbg goes on with ");
             saw_last|=contains(console,"cap-999\n");saw_over|=contains(console,"cap-1000\n");
             refused|=contains(console,"RECORDER RESULT macro routes/cap/c-999: its next part routes/cap/c-1000 would be "
                                       "file 1000 of the run, over the 999 one run goes through; the run stops here");
             if(!done)console[0]=0;
         }
     }
     assert(done && on==AW_SCRIPT_FILES_MAX-1 && saw_last && !saw_over && refused);
     frames_for(30);
     assert(count_of(console,"dbgscript routes/cap/c-001.awdbg done: ")==1 && !contains(console,"cap-1000\n"));}
    console[0]=0;
    type_line("dbgscript run routes/ring");   /* a fresh run: its own files */
    run_until_text("dbgscript routes/ring.awdbg done: ",120);
    assert(contains(console,"goes on with routes/ring-002.awdbg") && count_of(console,"\nlong-0\n")==1);
}
/* DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77, round 2: the parts the game cuts four files into, the files of
 * tests/test_macro_library.py test_a_wait_stays_with_its_command_as_the_game_cuts, where the library finds the same:
 * 63 + 2 (a wait right after its command opens the next part with it), 16 + 2 (the text pool full), 63 + 3 (a second
 * line wait after it) and 64 + 1 (a wait after a wait: split, its line never seen, as the library refuses it) */
static void cut_case(const char *name,int pad,int long_pad,const char *tail,int first,const char *end)
{
    static char text[20000];char *o=text,line[300],want[200];int i;
    for(i=0;i<pad;i++)o+=sprintf(o,"echo s-%d\n",i);
    for(i=0;i<long_pad;i++){memset(line,'x',246);line[246]=0;o+=sprintf(o,"echo %02d%s\n",i,line);}
    o+=sprintf(o,"%s",tail);assert(o<text+sizeof text);
    snprintf(line,sizeof line,DIR "awdbg/%s.awdbg",name);write_text(line,text);
    console[0]=0;
    snprintf(line,sizeof line,"dbgscript run %s",name);type_line(line);
    snprintf(want,sizeof want,"dbgscript %s.awdbg done: ",name);run_until_text(want,120);
    snprintf(want,sizeof want,"-1 done: completed (%d completed, 0 failed, 0 timed-out",first);assert(contains(console,want));
    snprintf(want,sizeof want,"-2 done: %s",end);assert(contains(console,want));
    assert(!contains(console,"-3 done: "));
}
static void parts_as_the_library_cuts(void)
{
    cut_case("cut63",63,0,"echo tok-64\nwaitfor line tok-64 timeout 1\n",63,"completed (2 completed, 0 failed,");
    assert(contains(console,"dbgscript cut63.awdbg done: completed (65 of 65 steps ended, 0 not completed)"));
    cut_case("cutpool",0,16,"echo tok-pool\nwaitfor line tok-pool timeout 1\n",16,"completed (2 completed, 0 failed,");
    assert(contains(console,"dbgscript cutpool.awdbg done: completed (18 of 18 steps ended, 0 not completed)"));
    cut_case("cutwait2",63,0,"echo tok-a\nwaitfor line tok-a timeout 1\nwaitfor line tok-a timeout 1\n",63,
             "completed (3 completed, 0 failed,");
    cut_case("cutsplit",62,0,"echo tok-b\nwaitfor line tok-b timeout 5\nwaitfor line tok-b timeout 1\n",64,
             "timed-out (0 completed, 0 failed, 1 timed-out");
}
/* DBGSCRIPT-SAYS-WHICH-SCRIPT-75: the console holds each of PARTS (NULL-ended), each after the one before */
static int in_turn(const char *const *parts)
{
    const char *p=console;int i;
    for(i=0;parts[i];i++){
        if(!(p=strstr(p,parts[i]))){fprintf(stderr,"not in turn: %s\n",parts[i]);return 0;}
        p+=strlen(parts[i])-(parts[i][strlen(parts[i])-1]=='\n');   /* its line's end may begin the next */
    }
    return 1;
}

static void scripts(void)
{
    char big[2400],line[64];const char *r;int i;
    console[0]=0;   /* a fresh console text for this part (the stand-in keeps 256 KiB) */
    Cvar_Set("aw_remote","1");
    mkdir(DIR "awdbg",0777);
    /* the names: relative to the script folders only */
    assert(AW_ScriptNameOk("1358.awdbg") && AW_ScriptNameOk("gym/a-1_b.awdbg"));
    assert(!AW_ScriptNameOk("../x.awdbg") && !AW_ScriptNameOk("/x.awdbg") && !AW_ScriptNameOk("DH0:x.awdbg") &&
           !AW_ScriptNameOk("a//b") && !AW_ScriptNameOk("") && !AW_ScriptNameOk("a b"));
    strcpy(line,"  # a note \r\n");assert(!AW_ScriptStepLine(line));
    strcpy(line,"// left out\n");assert(!AW_ScriptStepLine(line));
    strcpy(line,"\t echo x \r\n");assert(AW_ScriptStepLine(line) && !strcmp(line,"echo x"));

    /* a one-line script: '|' between the steps, run at once; assert looks once (completed, then failed and named) */
    type_line("dbgscript echo two | assert line two | assert line nothere");
    run_until_text("step 3/3 failed",5);
    assert(contains(console,"step 2/3 completed") && contains(console,"(assert failed: "));
    assert(contains(console,"batch dbgl1 done: failed (2 completed, 1 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run)"));
    assert(!contains(console,"dbgscript dbgl"));   /* a one-line script's result is its batch's own end line */
    /* no script inside a script; nothing of a refused line runs */
    type_line("dbgscript echo never-a | dbgscript echo b");
    frame(FRAME);frame(FRAME);
    assert(contains(console,"dbgscript refused: step 2: a script inside a script (no nesting)\n") &&
           !contains(console,"\nnever-a\n"));
    /* the dbg form (aw_console.c's dbg command hands its line over when the word after dbg is script) */
    assert(aw_dbg_script && aw_script_entry);
    tokenize("dbg script echo via-dbg | assert line via-dbg");aw_dbg_script();
    run_until("dbgl3",5);
    assert(contains(console,"batch dbgl3 done: completed (2 completed, 0 failed,") && contains(console,"\nvia-dbg\n"));

    /* a file from the remote folder's awdbg/: a failing step stops it, named by its line; the result file has every
     * step's line; a silent script's console level comes back after its failure */
    write_text(DIR "awdbg/t1.awdbg","# a test\n\necho s1\n// skip\nsleep 0.25\nnosuchcmd73\necho s3\n");
    assert(consolestream.value==2);
    type_line("dbgscript loadfile t1 --silent");
    frame(FRAME);
    assert(contains(console,"dbgscript t1.awdbg started: 4 steps from " DIR "awdbg/t1.awdbg\n"));
    assert(consolestream.value==0);   /* silent while it runs */
    run_until_text("dbgscript t1.awdbg done: ",10);
    assert(consolestream.value==2);   /* back after the failure */
    assert(contains(console,"step 3/4 failed in 0.000 s: nosuchcmd73 (unknown command \"nosuchcmd73\") at t1.awdbg:6\n"));
    assert(contains(console,"step 4/4 not-run: echo s3\n") && !contains(console,"\ns3\n"));
    assert(contains(console,"dbgscript t1.awdbg done: failed (4 of 4 steps ended, 2 not completed) in "));
    r=read_file(DIR "t1.awdbg.result");
    assert(!strncmp(r,"dbgscript t1.awdbg started: 4 steps",35) && contains(r," at t1.awdbg:3\n") &&
           contains(r," at t1.awdbg:5\n") && contains(r,"at t1.awdbg:6\n") && contains(r,"step 4/4 not-run") &&
           contains(r," done: failed (") && contains(r,"dbgscript t1.awdbg done: failed") && contains(r,"\nend\n"));

    /* more than one part (64 steps a batch): 70 steps in two parts, every line run once, in order */
    big[0]=0;
    for(i=1;i<=70;i++){snprintf(line,sizeof line,"echo p%d\n",i);strcat(big,line);}
    write_text(DIR "awdbg/t2.awdbg",big);
    type_line("dbgscript run t2.awdbg");
    run_until_text("dbgscript t2.awdbg done: ",30);
    assert(contains(console,"dbgscript t2.awdbg done: completed (70 of 70 steps ended, 0 not completed)"));
    assert(contains(console,"step 64/64 completed") && contains(console,"step 6/6 completed in 0.000 s: echo p70 at t2.awdbg:70\n"));
    assert(count(console,"\np70\n")==1 && count(console,"\np1\n")==1);
    /* a part never cuts a block: 60 steps, then a block of 12 that does not fit; the part ends before its if */
    big[0]=0;
    for(i=1;i<=60;i++){snprintf(line,sizeof line,"echo q%d\n",i);strcat(big,line);}
    strcat(big,"if loaded\n");
    for(i=1;i<=10;i++){snprintf(line,sizeof line,"echo r%d\n",i);strcat(big,line);}
    strcat(big,"end\necho q-last\n");
    write_text(DIR "awdbg/t5.awdbg",big);
    type_line("dbgscript run t5");
    run_until_text("dbgscript t5.awdbg done: ",30);
    assert(contains(console,"dbgscript t5.awdbg done: completed (73 of 73 steps ended, 0 not completed)"));
    assert(contains(console,"step 60/60 completed in 0.000 s: echo q60 at t5.awdbg:60\n"));
    assert(contains(console,"step 1/13 completed in 0.000 s: if loaded (true, then: ") &&
           contains(console,"at t5.awdbg:61\n") && contains(console,"step 13/13 completed in 0.000 s: echo q-last at t5.awdbg:73\n"));
    /* a block longer than a part, and an if without its end: refused before anything runs */
    strcpy(big,"if loaded\n");
    for(i=1;i<=70;i++){snprintf(line,sizeof line,"echo never-s%d\n",i);strcat(big,line);}
    strcat(big,"end\n");
    write_text(DIR "awdbg/t6.awdbg",big);
    type_line("dbgscript loadfile t6");frame(FRAME);
    assert(contains(console,"dbgscript t6.awdbg refused: line 1: a block (if ... end) longer than one part of 64 steps"));
    write_text(DIR "awdbg/t7.awdbg","echo never-t\nif loaded\necho never-u\n");
    type_line("dbgscript loadfile t7");frame(FRAME);
    assert(contains(console,"dbgscript t7.awdbg refused: line 2: an if without its end") &&
           !contains(console,"\nnever-t\n") && !contains(console,"\nnever-s1\n"));

    /* macros: "call NAME WORDS" puts the file's lines in its place with $1.. replaced; a macro calls a macro with its
     * own words; the steps report the call's line; a part never cuts a call */
    write_text(DIR "awdbg/m-greet.awdbg","echo hello $1\ncall m-inner \"$2 x\"\n");
    write_text(DIR "awdbg/m-inner.awdbg","# the inner one\necho inner $1\nif loaded\necho in-block\nend\n");
    write_text(DIR "awdbg/t8.awdbg","echo first\ncall m-greet world \"two words\"\necho last\n");
    type_line("dbgscript run t8");
    run_until_text("dbgscript t8.awdbg done: ",30);
    assert(contains(console,"dbgscript t8.awdbg done: completed (7 of 7 steps ended, 0 not completed)"));
    assert(contains(console,"\nhello world\n") && contains(console,"\ninner two words x\n") && contains(console,"\nin-block\n"));
    assert(contains(console,"step 2/7 completed in 0.000 s: echo hello world at t8.awdbg:2\n") &&
           contains(console,"step 3/7 completed in 0.000 s: echo inner two words x at t8.awdbg:2\n") &&
           contains(console,"step 7/7 completed in 0.000 s: echo last at t8.awdbg:3\n"));
    big[0]=0;
    for(i=1;i<=60;i++){snprintf(line,sizeof line,"echo c%d\n",i);strcat(big,line);}
    strcat(big,"call m-ten\necho c-last\n");
    write_text(DIR "awdbg/t14.awdbg",big);
    big[0]=0;
    for(i=1;i<=10;i++){snprintf(line,sizeof line,"echo ten%d\n",i);strcat(big,line);}
    write_text(DIR "awdbg/m-ten.awdbg",big);
    type_line("dbgscript run t14");
    run_until_text("dbgscript t14.awdbg done: ",30);
    assert(contains(console,"dbgscript t14.awdbg done: completed (71 of 71 steps ended, 0 not completed)"));
    assert(contains(console,"step 60/60 completed in 0.000 s: echo c60 at t14.awdbg:60\n") &&
           contains(console,"step 1/11 completed in 0.000 s: echo ten1 at t14.awdbg:61\n") &&
           contains(console,"step 11/11 completed in 0.000 s: echo c-last at t14.awdbg:62\n"));
    /* WHICH MACRO RUNS (DBGSCRIPT-SAYS-WHICH-SCRIPT-75): with the console's level on, a line as each macro begins and
     * as it ends, a nested one inside its caller's, in the order of the steps, the result file too; dbgscript status
     * names the running ones, outermost first; at a lower level none; a part that ends inside a macro says it stopped
     * there; a macro's own lines never end a line condition (the call's words are in its begin line) */
    write_text(DIR "awdbg/m-out.awdbg","echo out-a $1\ncall m-mid\necho out-b\n");
    write_text(DIR "awdbg/m-mid.awdbg","echo mid-a\ncall m-in \"in words\"\nsleep 0.5\n");
    write_text(DIR "awdbg/m-in.awdbg","echo in-a $1\n");
    write_text(DIR "awdbg/t40.awdbg","echo t40-first\ncall m-out one\ncall m-in last\n");
    console[0]=0;
    type_line("dbgscript run t40");
    run_until_text("dbgscript t40.awdbg: macro m-in.awdbg ends\n",10);
    type_line("dbgscript status");frame(FRAME);
    assert(contains(console,"Script t40.awdbg: running, 4 of 7 steps ended, part 1, at line 3, in macro m-out.awdbg > "
                            "m-mid.awdbg (the call at line 2)\n"));
    run_until_text("dbgscript t40.awdbg done: ",10);
    assert(contains(console,"dbgscript t40.awdbg done: completed (7 of 7 steps ended, 0 not completed)"));
    {static const char *const order[]={"\nt40-first\n",
        "dbgscript t40.awdbg: macro m-out.awdbg begins (call m-out one, at line 2)\n","\nout-a one\n",
        "dbgscript t40.awdbg: macro m-mid.awdbg begins (call m-mid in m-out.awdbg, at line 2)\n","\nmid-a\n",
        "dbgscript t40.awdbg: macro m-in.awdbg begins (call m-in \"in words\" in m-mid.awdbg, at line 2)\n",
        "\nin-a in words\n","dbgscript t40.awdbg: macro m-in.awdbg ends\n",
        "Script t40.awdbg: running, 4 of 7 steps ended","dbgscript t40.awdbg: macro m-mid.awdbg ends\n","\nout-b\n",
        "dbgscript t40.awdbg: macro m-out.awdbg ends\n",
        "dbgscript t40.awdbg: macro m-in.awdbg begins (call m-in last, at line 3)\n","\nin-a last\n",
        "dbgscript t40.awdbg: macro m-in.awdbg ends\n","dbgscript t40.awdbg done: completed",NULL};
     assert(in_turn(order));}
    assert(count(console,": macro m-")==8);   /* four begin, four end, each once */
    r=read_file(DIR "t40.awdbg.result");
    assert(contains(r,"dbgscript t40.awdbg: macro m-mid.awdbg begins (call m-mid in m-out.awdbg, at line 2)\n") &&
           contains(r,"dbgscript t40.awdbg: macro m-out.awdbg ends\n"));
    console[0]=0;   /* the console's level off (--quiet): the script's own start and end lines only */
    type_line("dbgscript run t40 --quiet");
    run_until_text("dbgscript t40.awdbg done: ",10);
    assert(contains(console,"dbgscript t40.awdbg started: 7 steps") &&
           contains(console,"dbgscript t40.awdbg done: completed (7 of 7 steps ended") && !contains(console,": macro m-"));
    r=read_file(DIR "t40.awdbg.result");
    assert(!contains(r,": macro m-"));
    write_text(DIR "awdbg/m-look.awdbg","waitfor line \"$1\" timeout 0.5\n");
    write_text(DIR "awdbg/t41.awdbg","call m-look zz-only-in-the-call\n");
    console[0]=0;
    type_line("dbgscript run t41");
    run_until_text("dbgscript t41.awdbg done: ",10);
    assert(contains(console,"dbgscript t41.awdbg: macro m-look.awdbg begins (call m-look zz-only-in-the-call, at line 1)\n"));
    assert(contains(console,"dbgscript t41.awdbg: macro m-look.awdbg stops with its part: timed-out\n"));
    assert(contains(console,"dbgscript t41.awdbg done: timed-out (1 of 1 steps ended, 1 not completed)"));
    /* DBGSCRIPT-MACRO-CHAIN-73: a macro the recorder writes is a script file call takes: its header and notes left
     * out, its steps in the caller's place; a script chains two recorded segments one after the other, the second
     * starting once the first's end matched; a segment whose end differs stops the chain there */
    mkdir(DIR "awdbg/mechanics",0777);mkdir(DIR "awdbg/mechanics/tooling",0777);
    recorded_write(DIR "awdbg/mechanics/tooling/recorded_sample.awdbg","recorded_sample");
    recorded_write(DIR "awdbg/mechanics/tooling/recorded_next.awdbg","recorded_next");
    recorded_write(DIR "awdbg/mechanics/tooling/recorded_differs.awdbg","recorded_differs");
    write_text(DIR "awdbg/t42.awdbg","echo chain-start\ncall mechanics/tooling/recorded_sample\n"
                                     "call mechanics/tooling/recorded_next\necho chain-end\n");
    console[0]=0;
    type_line("dbgscript run t42");
    run_until_text("dbgscript t42.awdbg done: ",60);
    assert(contains(console,"dbgscript t42.awdbg done: completed (20 of 20 steps ended, 0 not completed)"));
    {static const char *const order[]={"\nchain-start\n",
        "macro mechanics/tooling/recorded_sample.awdbg begins (call mechanics/tooling/recorded_sample, at line 2)\n",
        "Recorder: mechanics/tooling/recorded_sample begins from its save",
        "Recorder: mechanics/tooling/recorded_sample frames 0-3 done.",
        "\nrecorded sample\n","Recorder: mechanics/tooling/recorded_sample frames 3-5 done.",
        "Recorder: mechanics/tooling/recorded_sample end: match.","macro mechanics/tooling/recorded_sample.awdbg ends\n",
        "macro mechanics/tooling/recorded_next.awdbg begins (call mechanics/tooling/recorded_next, at line 3)\n",
        "Recorder: mechanics/tooling/recorded_next begins from its save",
        "Recorder: mechanics/tooling/recorded_next end: match.",
        "\nchain-end\n","dbgscript t42.awdbg done: completed",NULL};
     assert(in_turn(order));}
    {static const char *const step[]={"step 10/20 completed in ",
        "waitfor line Recorder: mechanics/tooling/recorded_sample end: match timeout 60"," at t42.awdbg:2\n",NULL};
     assert(in_turn(step));}   /* the segment's last step: reported at the call's line */
    write_text(DIR "awdbg/t43.awdbg","call mechanics/tooling/recorded_differs\ncall mechanics/tooling/recorded_next\n"
                                     "echo never-chain\n");
    console[0]=0;
    type_line("dbgscript run t43");
    run_until_text("dbgscript t43.awdbg done: ",120);
    assert(contains(console,"RECORDER RESULT differs at checkpoint 1/1") &&
           contains(console,"dbgscript t43.awdbg done: timed-out (19 of 19 steps ended, 11 not completed)") &&
           contains(console,"macro mechanics/tooling/recorded_differs.awdbg stops with its part: timed-out\n"));
    /* the reply line itself: a step the run did not reach is still listed with its waited text ("... begins") */
    assert(!contains(console,"Recorder: mechanics/tooling/recorded_next begins from its save") &&
           !contains(console,"\nnever-chain\n"));
    /* RECORDER-150-COMMAND-PARTS-77: a long recording's parts, each a recorded macro whose last step (after its end
     * matched) names the next: one run of the first part replays them all in order, one script with one done line and
     * one result file under the first part's name; the first part holds more steps than one batch of 64 (215: four
     * batches; the third would end between a stretch and its wait, which the part never does: the wait reads the
     * stretch's line), so the next part follows a part that ended mid-file; a next part that is not there, or that its
     * check refuses, ends the run there */
    mkdir(DIR "awdbg/routes",0777);
    part_write(DIR "awdbg/routes/long.awdbg","routes/long",0,70,"routes/long-002");
    part_write(DIR "awdbg/routes/long-002.awdbg","routes/long-002",70,3,"routes/long-003");
    part_write(DIR "awdbg/routes/long-003.awdbg","routes/long-003",73,2,NULL);
    console[0]=0;
    type_line("dbgscript run routes/long");
    run_until_text("dbgscript routes/long.awdbg done: ",600);
    assert(contains(console,"dbgscript routes/long.awdbg started: 215 steps"));
    assert(contains(console,"dbgscript routes/long.awdbg goes on with routes/long-002.awdbg: 14 steps from "));
    assert(contains(console,"dbgscript routes/long.awdbg goes on with routes/long-003.awdbg: 10 steps from "));
    assert(contains(console,"dbgscript routes/long.awdbg done: completed (239 of 239 steps ended, 0 not completed)"));
    {static char want[76][24];static const char *order[80];int k=0,i;   /* every command, in the order recorded */
     for(i=0;i<75;i++){
         snprintf(want[i],sizeof want[i],"\nlong-%d\n",i);order[k++]=want[i];
         if(i==69)order[k++]="Recorder: routes/long goes on with its next part routes/long-002.\n";
         if(i==72)order[k++]="Recorder: routes/long-002 goes on with its next part routes/long-003.\n";
     }
     order[k++]="Recorder: routes/long-003 end: match.";order[k++]="dbgscript routes/long.awdbg done: completed";
     order[k]=NULL;
     assert(in_turn(order));}
    assert(!contains(console,"dbgscript routes/long-002.awdbg done") && !contains(console,"dbgscript routes/long-003.awdbg"
                                                                                  " started"));
    r=read_file(DIR "routes-long.awdbg.result");
    assert(contains(r,"goes on with routes/long-002.awdbg") && contains(r,"goes on with routes/long-003.awdbg") &&
           contains(r,"dbgscript routes/long.awdbg done: completed (239 of 239"));
    part_write(DIR "awdbg/routes/gap.awdbg","routes/gap",0,1,"routes/gap-002");   /* its next part was never saved */
    console[0]=0;
    type_line("dbgscript run routes/gap");
    run_until_text("dbgscript routes/gap.awdbg done: ",60);
    assert(contains(console,"RECORDER RESULT macro routes/gap: its next part routes/gap-002 is not in the script folders") &&
           !contains(console,"dbgscript routes/gap.awdbg done: completed") && !contains(console,"goes on with"));
    part_write(DIR "awdbg/routes/bad.awdbg","routes/bad",0,1,"routes/bad-002");
    write_text(DIR "awdbg/routes/bad-002.awdbg","if loaded\necho never-bad\n");   /* its check refuses it */
    console[0]=0;
    type_line("dbgscript run routes/bad");
    run_until_text("dbgscript routes/bad.awdbg done: ",60);
    assert(contains(console,"dbgscript routes/bad.awdbg done: failed") &&
           contains(console,"its next file routes/bad-002.awdbg refused: line 1: an if without its end") &&
           !contains(console,"\nnever-bad\n"));
    /* no script runs: the next step is refused (a part run by hand from the console ends with itself) */
    assert(!AW_ScriptGoOn("routes/long-002.awdbg"));
    goes_round();
    parts_as_the_library_cuts();
    /* refused before anything runs: a word the call does not give, a macro that calls itself, the script itself, a
     * block left open, an end of its caller's block, a macro not there; and call outside a script file */
    write_text(DIR "awdbg/t9.awdbg","echo never-v\ncall m-greet only\n");
    type_line("dbgscript loadfile t9");frame(FRAME);
    assert(contains(console,"dbgscript t9.awdbg refused: line 2: macro m-greet.awdbg line 2: it uses $2 and the call gives "
                            "1 word (nothing of it runs)") && !contains(console,"\nnever-v\n"));
    write_text(DIR "awdbg/m-self.awdbg","call m-self\n");
    write_text(DIR "awdbg/t10.awdbg","call m-self\n");
    type_line("dbgscript loadfile t10");frame(FRAME);
    assert(contains(console,"dbgscript t10.awdbg refused: line 1: macro m-self.awdbg calls itself (through m-self.awdbg)"));
    write_text(DIR "awdbg/t13.awdbg","echo never-w\ncall t13\n");
    type_line("dbgscript loadfile t13");frame(FRAME);
    assert(contains(console,"dbgscript t13.awdbg refused: line 2: macro t13.awdbg is the script itself"));
    write_text(DIR "awdbg/m-open.awdbg","if loaded\necho x\n");
    write_text(DIR "awdbg/t11.awdbg","call m-open\n");
    type_line("dbgscript loadfile t11");frame(FRAME);
    assert(contains(console,"dbgscript t11.awdbg refused: line 1: macro m-open.awdbg leaves a block open (or closes its "
                            "caller's)"));
    write_text(DIR "awdbg/m-end.awdbg","echo x\nend\n");
    write_text(DIR "awdbg/t15.awdbg","if loaded\ncall m-end\nend\n");
    type_line("dbgscript loadfile t15");frame(FRAME);
    assert(contains(console,"dbgscript t15.awdbg refused: line 2: macro m-end.awdbg line 2: end outside the macro's own "
                            "blocks"));
    write_text(DIR "awdbg/t12.awdbg","call m-none\n");
    type_line("dbgscript loadfile t12");frame(FRAME);
    assert(contains(console,"dbgscript t12.awdbg refused: line 1: no macro m-none.awdbg"));
    {aw_exec_batch_t c;char why[200];
     AW_ExecBatchInit(&c,"c6","script");
     assert(!AW_ExecAddStep(&c,"call m-greet x",why,sizeof why) && contains(why,"call puts a macro"));
     assert(!AW_ExecAddStep(&c,"on death call m-greet",why,sizeof why) && contains(why,"is a script file's line"));}

    /* events (aw_exec.h EVENTS; the coordinator 2026-12-11): "on EVENT call NAME WORDS" in a script file. A message box
     * while a waitfor runs suspends it: the handler runs as its own batch, the waitfor's clock stands still, then it
     * resumes and is judged by its own condition (here it times out after 2 s of its own time, the 3 s handler not
     * counted); a level-up while the handler runs is written and ignored, never queued */
    assert(AW_ExecEventFind("arrest")==AW_EXEC_EV_ARREST && AW_ExecEventFind("teleport")<0 &&
           !strcmp(AW_ExecEventName(AW_EXEC_EV_LEVELUP),"levelup"));
    write_text(DIR "awdbg/m-box.awdbg","echo box-seen $1\nsleep 3\ncloseboxes\n");
    write_text(DIR "awdbg/m-fail.awdbg","echo dying\nnosuchcmd74\necho never-y\n");
    write_text(DIR "awdbg/t16.awdbg","on messagebox call m-box hello\non death call m-fail\n"
                                     "waitfor health >= 99 timeout 2\necho after-wait\n");
    test_ev=0;
    type_line("dbgscript run t16 --continue");
    for(i=0;i<5;i++)frame(FRAME);
    assert(contains(console,"dbgscript t16.awdbg started: 2 steps from "));   /* the on lines are not steps */
    test_ev=1u<<AW_EXEC_EV_MESSAGEBOX;
    frame(FRAME);
    assert(contains(console," event messagebox: handler m-box.awdbg\n"));
    frame(FRAME);frame(FRAME);
    test_ev|=1u<<AW_EXEC_EV_LEVELUP;
    run_until_text("dbgscript t16.awdbg done: ",30);
    assert(contains(console,"\nbox-seen hello\n") && contains(console,"\nafter-wait\n"));
    r=read_file(DIR "exec-trace.txt");
    assert(contains(r,"| event levelup ignored: handler m-box.awdbg running | - | -\n"));
    assert(contains(r,"| event messagebox: handler m-box.awdbg | - | -\n"));
    assert(contains(console," resume step 1/2: waitfor health >= 99 timeout 2 (handler m-box.awdbg completed in 3."));
    assert(contains(console," step 1/2 timed-out in 2.000 s: waitfor health >= 99 timeout 2 (not true after 2.000 s "
                            "(timeout 2.000 s): health 60 of 100) at t16.awdbg:3\n"));
    assert(contains(console,"dbgscript t16.awdbg done: timed-out (2 of 2 steps ended, 1 not completed)"));
    /* a handler step that does not complete fails the waiting step, naming the handler and its step, and stops the
     * batch and the script, --continue or not */
    write_text(DIR "awdbg/t17.awdbg","on death call m-fail\nwaitfor health >= 99 timeout 5\necho never-x\n");
    test_ev=0;
    type_line("dbgscript run t17 --continue");
    for(i=0;i<3;i++)frame(FRAME);
    test_ev=1u<<AW_EXEC_EV_DEATH;
    run_until_text("dbgscript t17.awdbg done: ",30);
    test_ev=0;
    assert(contains(console," event death: handler m-fail.awdbg\n") && contains(console,"\ndying\n"));
    assert(contains(console," step 2/3 failed in 0.000 s: nosuchcmd74 (unknown command \"nosuchcmd74\") at t17.awdbg:1\n"));
    assert(contains(console," step 3/3 not-run: echo never-y\n") && !contains(console,"\nnever-y\n"));
    assert(contains(console,": waitfor health >= 99 timeout 5 (handler m-fail.awdbg step 2/3 failed: nosuchcmd74) at "
                            "t17.awdbg:2\n"));
    assert(contains(console," step 2/2 not-run: echo never-x\n") && !contains(console,"\nnever-x\n"));
    assert(contains(console,"dbgscript t17.awdbg done: failed (2 of 2 steps ended, 2 not completed)"));
    /* an event with no handler: its line in the trace, and the step goes on as before (an arrest with no handler of
     * its own leaves the dialogue it opened its own event) */
    write_text(DIR "awdbg/t18.awdbg","on death call m-fail\nsleep 1\necho after-sleep\n");
    type_line("dbgscript run t18");
    for(i=0;i<3;i++)frame(FRAME);
    test_ev=(1u<<AW_EXEC_EV_MESSAGEBOX)|(1u<<AW_EXEC_EV_ARREST)|(1u<<AW_EXEC_EV_DIALOGUE);
    run_until_text("dbgscript t18.awdbg done: ",30);
    test_ev=0;
    r=read_file(DIR "exec-trace.txt");
    assert(contains(r,"| event messagebox: no handler | - | -\n") && contains(r,"| event arrest: no handler | - | -\n") &&
           contains(r,"| event dialogue: no handler | - | -\n"));
    assert(contains(console," step 1/2 completed in 1.000 s: sleep 1 at t18.awdbg:2\n") && contains(console,"\nafter-sleep\n"));
    assert(contains(console,"dbgscript t18.awdbg done: completed (2 of 2 steps ended, 0 not completed)"));
    /* refused before anything runs: not an event, no call, a second handler for an event, a handler not there */
    write_text(DIR "awdbg/t19.awdbg","on teleport call m-box\necho never-z\n");
    type_line("dbgscript loadfile t19");frame(FRAME);
    assert(contains(console,"dbgscript t19.awdbg refused: line 1: on: not an event: teleport (messagebox, levelup, "
                            "dialogue, death, arrest)") && !contains(console,"\nnever-z\n"));
    write_text(DIR "awdbg/t20.awdbg","on levelup echo x\necho never-z\n");
    type_line("dbgscript loadfile t20");frame(FRAME);
    assert(contains(console,"dbgscript t20.awdbg refused: line 1: on levelup takes call NAME [WORD ...]"));
    /* (each handler a call the check accepts on its own: m-box needs its word, so the second line is the only fault) */
    write_text(DIR "awdbg/t21.awdbg","on death call m-fail\necho never-z\non death call m-box x\n");
    type_line("dbgscript loadfile t21");frame(FRAME);
    assert(contains(console,"dbgscript t21.awdbg refused: line 3: a second handler for death (line 1 has one)"));
    write_text(DIR "awdbg/t22.awdbg","on levelup call m-none\necho never-z\n");
    type_line("dbgscript loadfile t22");frame(FRAME);
    assert(contains(console,"dbgscript t22.awdbg refused: line 1: no macro m-none.awdbg") && !contains(console,"\nnever-z\n"));

    /* a bad line refuses the whole file before anything runs; a file not there; a name outside the folders */
    write_text(DIR "awdbg/t3.awdbg","echo never-b\necho x|y\n");
    type_line("dbgscript loadfile t3");frame(FRAME);
    assert(contains(console,"dbgscript t3.awdbg refused: line 2: '|' in a step") && !contains(console,"\nnever-b\n"));
    type_line("dbgscript loadfile nothere");frame(FRAME);
    assert(contains(console,"dbgscript: not found: nothere.awdbg"));
    type_line("dbgscript loadfile ../x.awdbg");frame(FRAME);
    assert(contains(console,"dbgscript: not a script name: ../x.awdbg"));

    /* stop: the running step cancelled, the level back */
    write_text(DIR "awdbg/t4.awdbg","sleep 5\necho never-c\n");
    type_line("dbgscript loadfile t4 --quiet");
    frame(FRAME);frame(FRAME);
    assert(consolestream.value==1);
    type_line("dbgscript status");frame(FRAME);
    assert(contains(console,"Script t4.awdbg: running, 0 of 2 steps ended, part 1, at line 2\n"));
    type_line("dbgscript stop");frame(FRAME);
    assert(contains(console,"dbgscript t4.awdbg done: cancelled") && consolestream.value==2);
    for(i=0;i<8;i++)frame(FRAME);
    assert(!contains(console,"\nnever-c\n"));
    /* DBG-SCRIPT-MENU-PLAYTHROUGH-76: the list names each file and its title (its "#% title:" row; else its name made
     * readable); with no script browser in the fixture the library's rows are none */
    write_text(DIR "awdbg/t30.awdbg","#% title: A titled script\necho titled-30\n");
    type_line("dbgscript list");frame(FRAME);
    assert(contains(console,"remote: t1.awdbg ") && contains(console," T1\n") && contains(console,"remote: t4.awdbg "));
    assert(contains(console,"remote: t30.awdbg ") && contains(console," A titled script\n"));
    /* --loaded: started in the same line of commands as a place change (the browser's checkpoint), the script's steps
     * wait for the game in play first, as the harness's "until loaded" does */
    Cbuf_AddText("tp balmora\ndbgscript loadfile t30 --loaded\n");frame(FRAME);
    assert(contains(console,"dbgscript t30.awdbg started: 2 steps") && !contains(console,"\ntitled-30\n"));
    run_until_text("dbgscript t30.awdbg done: completed",10);
    assert(contains(console,"\ntitled-30\n") && !strcmp(sv.name,"balmora"));

    /* the script entry: the console's lines become steps; run runs them */
    AW_ScriptCommand("");
    assert(contains(console,"the script entry is open"));
    assert(aw_script_entry("echo e1") && aw_script_entry("echo e2"));
    assert(contains(console,"  1: echo e1\n") && contains(console,"  2: echo e2\n") && !contains(console,"\ne1\n"));
    assert(aw_script_entry("run"));
    run_until_text("\ne2\n",5);
    assert(!aw_script_entry("echo e3"));   /* closed after run: the line runs as typed */
    type_line("dbgscript run");frame(FRAME);   /* run with no entry open and no name: how to use it */
    assert(contains(console,"Usage: dbgscript run NAME, or dbgscript alone, the steps, then run\n"));
    /* Swapping disks while the first batch runs must not silently skip the
     * remaining steps, substitute other commands or change a called macro. */
    {
        int scenario,failed=0,prior;
        char path[64],msg[128];
        for(scenario=0;scenario<4;scenario++){
            prior=count(console,"\nswap\n");
            snprintf(path,sizeof path,"DF0:swap%d.awdbg",scenario);
            strcpy(big,"sleep 0.5\n");
            for(i=1;i<64;i++)strcat(big,"echo keep\n");
            write_text("DH1:tail.awdbg","echo good\n");
            strcat(big,scenario==3?"retry 2 echo good\n":scenario==2?"call DH1:tail\n":"echo good\n");
            write_text(path,big);
            snprintf(msg,sizeof msg,"dbgscript run %s --continue",path);
            type_line(msg);
            snprintf(msg,sizeof msg,"dbgscript %s started: 65 steps",path);
            run_until_text(msg,5);
            if(!scenario)write_text(path,"");
            else if(scenario==1){strcpy(strstr(big,"echo good"),"echo swap\n");write_text(path,big);}
            else if(scenario==3){strstr(big,"retry 2")[6]='3';write_text(path,big);}
            else write_text("DH1:tail.awdbg","echo swap\n");
            snprintf(msg,sizeof msg,"dbgscript %s done: ",path);
            run_until_text(msg,30);
            r=strstr(console,msg);
            strcat(msg,"failed");
            if(!contains(console,msg) || count(console,"\nswap\n")!=prior){
                fprintf(stderr,"disk change %d: expected failure before changed commands, got %.90s\n",
                        scenario,r?r:"no result");
                failed++;
            }
        }
        test_ev=0;
        write_text("DF0:watch.awdbg","on messagebox call DH1:reply\nsleep 1\necho after-change\n");
        write_text("DH1:reply.awdbg","echo old-reply\n");
        type_line("dbgscript run DF0:watch --continue");
        run_until_text("dbgscript DF0:watch.awdbg started:",5);
        frame(FRAME);
        write_text("DH1:reply.awdbg","echo new-reply\n");
        test_ev=1u<<AW_EXEC_EV_MESSAGEBOX;
        run_until_text("dbgscript DF0:watch.awdbg done:",10);
        test_ev=0;
        if(!contains(console,"dbgscript DF0:watch.awdbg done: failed") ||
           contains(console,"\nnew-reply\n") || contains(console,"\nafter-change\n")){
            fprintf(stderr,"changed handler: %.90s\n",strstr(console,"dbgscript DF0:watch.awdbg done:"));
            failed++;
        }
        assert(!failed);
        /* A stable nine-part run grows the list of checksums. */
        console[0]=0;
        big[0]=0;
        for(i=0;i<64;i++)strcat(big,"echo stable\n");
        write_text("DH1:many.awdbg",big);
        big[0]=0;
        for(i=0;i<9;i++)strcat(big,"call DH1:many\n");
        write_text("DF0:many.awdbg",big);
        type_line("dbgscript run DF0:many");
        run_until_text("dbgscript DF0:many.awdbg done: completed (576 of 576",100);
        assert(count(console,"\nstable\n")==576);
        console[0]=0;
    }
    /* Qualified scripts use the named volume even if a bare name exists remotely. */
    write_text(DIR "awdbg/direct.awdbg","echo wrong-volume\n");
    write_text("DF0:direct.awdbg","call DH1:awdbg/helper one\ncall \"Work Disk:two\" two\n");
    mkdir("DH1:awdbg",0777);
    write_text("DH1:awdbg/helper.awdbg","echo hard-$1\n");
    write_text("Work Disk:two.awdbg","echo spaced-$1\n");
    type_line("dbgscript run DF0:direct.awdbg");
    run_until_text("dbgscript DF0:direct.awdbg done: completed",12);
    assert(contains(console,"\nhard-one\n") && contains(console,"\nspaced-two\n"));
    assert(!contains(console,"\nwrong-volume\n"));
    write_text("Work Disk:bare.awdbg","echo spaced-file\n");
    AW_ScriptCommand("loadfile \"Work Disk:bare\" --quiet");
    run_until_text("dbgscript Work Disk:bare.awdbg done: completed",10);
    assert(contains(console,"\nspaced-file\n"));
    type_line("dbgscript run DF3:direct");frame(FRAME);
    assert(contains(console,"DF3:direct.awdbg: file or disk unavailable") && !contains(console,"\nwrong-volume\n"));
    write_text("RAM:check.awdbg","echo never-volume\ncall DF2:missing\n");
    type_line("dbgscript run RAM:check");frame(FRAME);
    assert(contains(console,"no macro DF2:missing.awdbg") && !contains(console,"\nnever-volume\n"));
    type_line("dbgscript run DF0:../direct");frame(FRAME);
    type_line("dbgscript run DF0:1234567890123456789012345");frame(FRAME);
    assert(contains(console,"not a script name: DF0:../direct") && contains(console,"Name over 30"));
    assert(!AW_ScriptRunning() && !AW_ExecActive());
    assert(!con_asked_reply);
}

/* LINE CONDITIONS (aw_exec.c; DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74): a line printed while the step before ran is
 * found however much that step printed after it. Each check is written and counted before the part fails, so a run
 * against an older executor names every check it does not pass */
static int line_fails;
static void line_check(int ok,const char *what){if(!ok){printf("FAILED: %s\n",what);line_fails++;}}
static int step_said(const char *id,int k,int n,const char *state,const char *text)   /* a line of ID's step K/N in STATE
                                                                                          * (holding TEXT), each try's */
{
    char head[400],line[1024];const char *p,*e;
    snprintf(head,sizeof head,"batch %s step %d/%d %s in ",id,k,n,state);
    for(p=strstr(console,head);p;p=strstr(p+1,head)){
        e=strchr(p,'\n');
        snprintf(line,sizeof line,"%.*s",(int)(e?e-p:(long)strlen(p)),p);
        if(!text || strstr(line,text))return 1;
    }
    return 0;
}
static int line_with(const char *a,const char *b)   /* a console line holding A and, after it, B */
{
    const char *p,*e,*q;
    for(p=strstr(console,a);p;p=strstr(p+1,a)){
        e=strchr(p,'\n');q=strstr(p,b);
        if(q && (!e || q<e))return 1;
    }
    return 0;
}
static aw_exec_batch_t *stage_steps(const char *id,const char *const *steps,int n,int on_error_continue)
{
    aw_exec_batch_t *s=AW_ExecStage(id,"script");char why[200];int i;
    for(i=0;i<n;i++){if(!AW_ExecAddStep(s,steps[i],why,sizeof why)){printf("%s: %s\n",steps[i],why);assert(0);}}
    s->on_error_continue=on_error_continue;
    return s;
}
static void lines_after_loads(void)
{
    aw_exec_batch_t *s;char why[200],seen[160],step[96],step2[96];int i,after=0;
    console[0]=0;line_fails=0;
    for(i=0;i<CENSUS_LINES;i++)if(i>2)after+=(int)strlen(census_lines[i]);
    assert(after==2102 && strstr(census_lines[2],"Created Hors: ")==census_lines[2]);   /* the run's own measure */
    for(i=0;i<8 && !sv.active;i++)frame(FRAME);

    /* 1. the quest run's steps 3 and 4: the reply, then the map load's 2,102 bytes in the same step; the waitfor that
     * follows finds the reply at once, and the batch goes on to the loaded map */
    {static const char *const st[]={"census","waitfor line \"Created Hors\" timeout 2","waitfor loaded timeout 5"};
     AW_ExecSubmit(stage_steps("ld1",st,3,1));}
    run_until("ld1",10);
    line_check(step_said("ld1",2,3,"completed","waitfor line \"Created Hors\" timeout 2"),
               "the census reply, found after the load's 2,102 bytes in the same step");
    line_check(contains(console,"batch ld1 done: completed (3 completed, 0 failed, 0 timed-out,"),"the census batch completes");

    /* 2. the edge of the old window (the newest 2,047 bytes of a step's text): the reply and its newline with the bytes
     * after it 2,047 in all (just inside) and 2,048 (just outside); both found now, and one 20,000 bytes before the end */
    snprintf(step,sizeof step,"fill %d edge-inside",2047-(int)strlen("edge-inside\n"));
    snprintf(step2,sizeof step2,"fill %d edge-outside",2048-(int)strlen("edge-outside\n"));
    {const char *const st[]={step,"waitfor line edge-inside timeout 1",step2,"waitfor line edge-outside timeout 1",
                             "fill 20000 edge-far","waitfor line edge-far timeout 1"};
     AW_ExecSubmit(stage_steps("ld2",st,6,1));}
    run_until("ld2",10);
    line_check(step_said("ld2",2,6,"completed",NULL),"a reply 2,047 bytes before its step's end (just inside)");
    line_check(step_said("ld2",4,6,"completed",NULL),"a reply 2,048 bytes before its step's end (just outside)");
    line_check(step_said("ld2",6,6,"completed",NULL),"a reply 20,000 bytes before its step's end");

    /* 3. a reply in parts: two prints; three, one shorter than a word; the first part after an unfinished line of 400
     * letters (more than the bytes kept of it); a newline between the parts makes two lines, never a match */
    {static const char *const st[]={"pieces \"Split \" \"reply-a done~\"","waitfor line \"Split reply-a\" timeout 1",
                                    "pieces Spl \"it r\" eply-b~","waitfor line \"Split reply-b\" timeout 1",
                                    "pieces +400 \"Split \" reply-c~","waitfor line \"yySplit reply-c\" timeout 1",
                                    "pieces \"Split \" ~ reply-d~","waitfor line \"Split reply-d\" timeout 0.5"};
     AW_ExecSubmit(stage_steps("ld3",st,8,1));}
    run_until("ld3",10);
    line_check(step_said("ld3",2,8,"completed",NULL),"a reply in two prints");
    line_check(step_said("ld3",4,8,"completed",NULL),"a reply in three prints");
    line_check(step_said("ld3",6,8,"completed",NULL),"a reply whose first part ends a long unfinished line");
    line_check(step_said("ld3",8,8,"timed-out",NULL),"two lines are never one match");

    /* 4. only the step before and this one: a line two steps back is not seen; a road leg (until ... end, the quest
     * macro's form) whose done line comes frames later, during the waitfor, blocked on the first try and reached on
     * the second: the end sees the waitfor's lines */
    legs_tried=0;
    {static const char *const st[]={"echo two-back","echo between","assert line two-back",
                                    "until line \"leg-done: reached\" tries 3","goleg","waitfor line leg-done timeout 2",
                                    "end"};
     AW_ExecSubmit(stage_steps("ld4",st,7,1));}
    run_until("ld4",10);
    line_check(step_said("ld4",3,7,"failed",NULL),"a line printed two steps before is not seen");
    line_check(step_said("ld4",7,7,"completed","false after try 1 of 3, again"),"the road leg's until: blocked first");
    line_check(step_said("ld4",7,7,"completed","true after 2 of 3 tries"),"the road leg's until: reached on its second try");

    /* 5. a handler's held copy: a line printed while the waitfor waits, before its handler runs, counts for the step
     * after it; the handler's own lines are its own (its assert sees them; the waitfor it interrupted does not) */
    write_text(DIR "awdbg/m-held.awdbg","echo held-reply\nassert line held-reply\ncloseboxes\n");
    write_text(DIR "awdbg/t30.awdbg","on messagebox call m-held\necho before-box\nwaitfor line held-reply timeout 2\n"
                                     "assert line gamma-line\n");
    test_ev=0;
    type_line("dbgscript run t30 --continue");
    for(i=0;i<5;i++)frame(FRAME);
    assert(aw_exec_step_running());
    Con_Printf("gamma-line\n");   /* a game line while the waitfor waits */
    test_ev=1u<<AW_EXEC_EV_MESSAGEBOX;
    run_until_text("dbgscript t30.awdbg done: ",30);
    test_ev=0;
    line_check(contains(console," event messagebox: handler m-held.awdbg\n"),"the handler ran");
    line_check(contains(console," completed in 0.000 s: assert line held-reply ("),"the handler's assert sees its own line");
    line_check(contains(console," step 2/3 timed-out in 2.000 s: waitfor line held-reply timeout 2 ("),
               "the handler's line does not end the waitfor it interrupted");
    line_check(contains(console," step 3/3 completed in 0.000 s: assert line gamma-line ("),
               "the line before the handler counts for the step after the waitfor");

    /* 5b. a line the game prints while the handler runs, outside its own steps' replies (DBGSCRIPT-WAITFOR-LINE-LOST-
     * IN-HANDLER-75: a fight's result and place lines, printed by its controller in the frames a message box's handler
     * took), counts for the waitfor it interrupted, which completes when it resumes; the handler's own echo still does
     * not (the step after it, a waitfor for it, times out) */
    write_text(DIR "awdbg/m-wait.awdbg","echo own-reply\nsleep 0.5\ncloseboxes\n");
    write_text(DIR "awdbg/t31.awdbg","on messagebox call m-wait\necho before-box2\nwaitfor line game-reply timeout 4\n"
                                     "waitfor line own-reply timeout 0.5\n");
    test_ev=0;
    type_line("dbgscript run t31 --continue");
    for(i=0;i<5;i++)frame(FRAME);
    assert(aw_exec_step_running());
    test_ev=1u<<AW_EXEC_EV_MESSAGEBOX;
    run_until_text(" event messagebox: handler m-wait.awdbg\n",5);
    for(i=0;i<4;i++)frame(FRAME);   /* the handler's echo, then its sleep runs */
    assert(contains(console,"own-reply\n") && aw_exec_step_running());
    Con_Printf("game-reply\n");   /* a game line while the handler sleeps */
    run_until_text("dbgscript t31.awdbg done: ",30);
    test_ev=0;
    line_check(line_with(" step 2/3 completed in ",": waitfor line game-reply timeout 4 ("),
               "a game line printed while the handler ran ends the waitfor it interrupted");
    line_check(contains(console," step 3/3 timed-out in 0.500 s: waitfor line own-reply timeout 0.5 ("),
               "the handler's own echo still counts for none of the interrupted batch's steps");

    /* 6. the macro recorder's until (a batch of its own, looked at from outside): matched from its first look, through
     * a step that printed 3,000 bytes after it, and still seen when the batch has ended (a repeat's pass end); a later
     * batch that does not print it does not see it */
    {static aw_exec_batch_t until;
     AW_ExecBatchInit(&until,"recorderuntil","script");
     assert(AW_ExecAddStep(&until,"assert line until-reply",why,sizeof why));
     line_check(AW_ExecConditionLook(&until,0,seen,sizeof seen)==0,"the recorder's line: not seen before its pass");
     {static const char *const st[]={"fill 3000 until-reply","sleep 0.25"};AW_ExecSubmit(stage_steps("ld6",st,2,0));}
     run_until("ld6",5);
     line_check(AW_ExecConditionLook(&until,0,seen,sizeof seen)==1,
                "the recorder's line, 3,000 bytes before its step's end, seen when the pass has ended");
     {static const char *const st[]={"echo other","sleep 0.25"};AW_ExecSubmit(stage_steps("ld7",st,2,0));}
     run_until("ld7",5);
     line_check(AW_ExecConditionLook(&until,0,seen,sizeof seen)==0,"the recorder's line: not seen in a batch without it");}

    /* 7. a look that was true at once does not cut the look back (DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75): three
     * looks at one reply all find it; the next command does cut it, and so does a sleep */
    {static const char *const st[]={"echo chain-reply","waitfor line chain-reply timeout 1","waitfor line chain-re timeout 1",
                                    "assert line chain-reply","echo between","assert line chain-reply",
                                    "echo sleep-reply","assert line sleep-reply","sleep 0.25","assert line sleep-reply"};
     AW_ExecSubmit(stage_steps("ld8",st,10,1));}
    run_until("ld8",10);
    line_check(step_said("ld8",2,10,"completed",NULL),"the first look at a reply");
    line_check(step_said("ld8",3,10,"completed",NULL),"the second look, after one that was true at once");
    line_check(step_said("ld8",4,10,"completed",NULL),"the third look, after two that were true at once");
    line_check(step_said("ld8",6,10,"failed",NULL),"the reply is not seen after the next command");
    line_check(step_said("ld8",8,10,"completed",NULL),"the look before the sleep");
    line_check(step_said("ld8",10,10,"failed",NULL),"the reply is not seen after a sleep");

    if(line_fails)printf("line conditions: %d check(s) failed\n",line_fails);
    fflush(stdout);   /* the checks' lines reach the test's report before the assert ends the program */
    assert(!line_fails);
    puts("executor: line conditions after a map load's lines, at the old window's edge, in parts, two steps back, "
         "an until's leg, a handler's held copy, a game line during a handler, the recorder's until");
}

/* 11. dbg menudelay (DBG-MENUSPEED-75): while scripted input waits for the delay (aw_menudelay.c's held seconds), the
 * running step's clock and the batch's stand still, so no waitfor's timeout and no batch timeout runs out because of the
 * delay; without held time the same waits end as before */
extern double (*aw_menudelay_held)(void);   /* aw_exec.c */
static double fake_held;
static double held_now(void){return fake_held;}
static void menudelay_waits(void)
{
    double t0;int i;
    console[0]=0;aw_menudelay_held=held_now;
    /* the control: no input held, a waitfor of 1 s ends timed-out within 1.25 s */
    {static const char *const st[]={"waitfor line md-never timeout 1"};AW_ExecSubmit(stage_steps("md0",st,1,0));}
    t0=realtime;run_until("md0",5);
    assert(contains(console,"batch md0 step 1/1 timed-out in ") && realtime-t0<=1.25+1e-9);
    /* 3 s of frames with scripted input held all the time: the waitfor of 1 s has not run out */
    {static const char *const st[]={"waitfor line md-never timeout 1"};AW_ExecSubmit(stage_steps("md1",st,1,0));}
    for(i=0;i<24;i++){fake_held+=FRAME;frame(FRAME);}
    assert(!ended("md1") && !contains(console,"batch md1 step 1/1 timed-out"));
    /* then the input given: the waitfor's own second runs from there, as if the 3 s had not been */
    t0=realtime;run_until("md1",5);
    assert(contains(console,"batch md1 step 1/1 timed-out in ") && contains(console,"(timeout 1.000 s)"));
    assert(realtime-t0>=1-FRAME-1e-9 && realtime-t0<=1.25+1e-9);
    /* held in part (half of each frame): a waitfor of 1 s lasts 2 s; a line printed then still ends it */
    {static const char *const st[]={"waitfor line md-late timeout 1","echo md-done"};AW_ExecSubmit(stage_steps("md2",st,2,0));}
    for(i=0;i<12;i++){fake_held+=FRAME/2;frame(FRAME);}   /* 1.5 s, 0.75 s of it held: 0.75 s of the waitfor's clock */
    assert(!ended("md2"));
    Con_Printf("md-late\n");
    run_until("md2",5);
    assert(contains(console,"batch md2 done: completed (2 completed,"));
    /* the batch's own timeout stands still too: a batch of 1 s, 2 s held, a sleep of 0.5 s then completes */
    send_file("awbatch begin md3 steps 2 timeout 1\nsleep 0.5\necho md3-after\nawbatch end md3\n");
    for(i=0;i<8 && !contains(console,"batch md3 accepted");i++)frame(FRAME);
    for(i=0;i<16;i++){fake_held+=FRAME;frame(FRAME);}
    run_until("md3",5);
    assert(contains(console,"batch md3 done: completed (2 completed,"));
    aw_menudelay_held=NULL;
    puts("executor: a waitfor, a sleep and the batch's timeout stand still while scripted input waits for dbg menudelay");
}

/* 12. dbg watchpace (TOOLKIT-LIVE-TEST-VIEW-73): while the pace holds (the view turning at a player's rate, a reading
 * pause before a scripted press: aw_watchpace.c's hold), no step starts, so the command after a turn or a press comes
 * after it; its time is held seconds (part 11), so the batch's timeout and a running waitfor never run out because of
 * it; a line printed while it holds is seen by the step after; without the hold the steps follow as before */
extern int (*aw_watchpace_hold)(void);   /* aw_exec.c */
static int fake_hold;
static int hold_now(void){return fake_hold;}
static void watchpace_holds(void)
{
    int i;
    console[0]=0;aw_menudelay_held=held_now;aw_watchpace_hold=hold_now;fake_hold=0;
    /* the control: no hold, the two commands follow at once, one a frame */
    {static const char *const st[]={"echo wp-a0","echo wp-b0"};AW_ExecSubmit(stage_steps("wp0",st,2,0));}
    for(i=0;i<3;i++)frame(FRAME);
    assert(contains(console,"wp-a0") && contains(console,"wp-b0"));
    run_until("wp0",2);
    assert(contains(console,"batch wp0 done: completed (2 completed,"));
    /* held from its start: 3 s of frames (all held time) and no step starts; then both, in their order */
    fake_hold=1;
    {static const char *const st[]={"echo wp-a1","echo wp-b1"};AW_ExecSubmit(stage_steps("wp1",st,2,0));}
    for(i=0;i<24;i++){fake_held+=FRAME;frame(FRAME);}
    assert(!contains(console,"wp-a1") && !ended("wp1"));
    fake_hold=0;run_until("wp1",2);
    assert(contains(console,"batch wp1 done: completed (2 completed,") && strstr(console,"wp-a1")<strstr(console,"wp-b1"));
    /* held between two steps (the first one's turn or press): the second waits for the hold, then runs */
    {static const char *const st[]={"echo wp-a2","echo wp-b2"};AW_ExecSubmit(stage_steps("wp2",st,2,0));}
    for(i=0;i<8 && !contains(console,"wp-a2");i++)frame(FRAME);
    assert(contains(console,"wp-a2"));
    fake_hold=1;
    for(i=0;i<16;i++){fake_held+=FRAME;frame(FRAME);}
    assert(!contains(console,"wp-b2") && !ended("wp2"));
    fake_hold=0;run_until("wp2",2);
    assert(contains(console,"wp-b2") && contains(console,"batch wp2 done: completed (2 completed,"));
    /* a line printed while it holds (a reading pause's press giving its line) is seen by the waitfor after it */
    {static const char *const st[]={"echo wp-a3","waitfor line wp-given timeout 1"};
     AW_ExecSubmit(stage_steps("wp3",st,2,0));}
    for(i=0;i<8 && !contains(console,"wp-a3");i++)frame(FRAME);
    fake_hold=1;
    for(i=0;i<16;i++){fake_held+=FRAME;frame(FRAME);}
    Con_Printf("wp-given\n");
    fake_hold=0;run_until("wp3",2);
    assert(contains(console,"batch wp3 done: completed (2 completed,"));
    /* the batch's own timeout of 1 s: 3 s of turns and pauses between its steps, and it completes */
    send_file("awbatch begin wp4 steps 2 timeout 1\necho wp-a4\necho wp-b4\nawbatch end wp4\n");
    for(i=0;i<8 && !contains(console,"wp-a4");i++)frame(FRAME);
    assert(contains(console,"wp-a4"));
    fake_hold=1;
    for(i=0;i<24;i++){fake_held+=FRAME;frame(FRAME);}
    fake_hold=0;run_until("wp4",2);
    assert(contains(console,"batch wp4 done: completed (2 completed,"));
    /* a reply looked at twice (its line, then its word of success with a timeout of 1 s), printed while the pace holds
     * after the command that asked for it: at the watch pace dbg autodialogue's last press prints "Autodialogue: done:
     * OK" before the first look starts (quests/main/seg_restart_release.awdbg lines 56 to 58). The first look is true at
     * once, and the second still sees the line (DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75; before the fix it timed out) */
    {static const char *const st[]={"echo wp-a5","waitfor line \"wp-done\" timeout 120",
                                    "waitfor line \"wp-done: OK\" timeout 1"};
     AW_ExecSubmit(stage_steps("wp5",st,3,0));}
    for(i=0;i<8 && !contains(console,"batch wp5 step 1/3 completed");i++)frame(FRAME);
    assert(contains(console,"batch wp5 step 1/3 completed"));
    fake_hold=1;
    for(i=0;i<8;i++){fake_held+=FRAME;frame(FRAME);}
    Con_Printf("wp-step 1/1: OK\nwp-done: OK (1 step)\n");
    for(i=0;i<4;i++){fake_held+=FRAME;frame(FRAME);}
    assert(!contains(console,"batch wp5 step 2/3"));
    fake_hold=0;run_until("wp5",3);
    if(!contains(console,"batch wp5 done: completed (3 completed,"))printf("FAILED: wp5\n%s",console);
    fflush(stdout);
    assert(contains(console,"batch wp5 step 2/3 completed in 0.000 s"));
    assert(contains(console,"batch wp5 done: completed (3 completed,"));
    aw_watchpace_hold=NULL;aw_menudelay_held=NULL;
    puts("executor: no step starts while dbg watchpace holds, a line given meanwhile still seen (twice by a pair of "
         "looks), the batch's timeout held; without the hold the steps follow as before");
}

/* 13. dbg stucktest (DBG-STUCK-TEST-75): while its test runs no step starts (aw_stucktest.c's hold); a STUCK fails the
 * running step with its line, never retried, and stops the batch even when it goes on on errors; between steps the
 * batch ends failed with a "stuck" event line; with no batch it does nothing */
extern int (*aw_stucktest_hold)(void);   /* aw_exec.c */
static void stucktest_stops(void)
{
    static const char *const stuck="STUCK: no try moved him more than 8 units; at map t1, Interior, cell \"Test\", local "
                                   "1 2 3, facing N 90 P:0; body GROUND";
    int i;
    console[0]=0;aw_stucktest_hold=hold_now;fake_hold=0;
    /* no batch: nothing */
    AW_ExecStuck(stuck);
    assert(!contains(console,"STUCK"));
    /* a running waitfor, the batch going on on errors: the step fails with the line, the rest is not run */
    {static const char *const st[]={"echo st-a1","waitfor line st-never timeout 30","echo st-c1"};
     AW_ExecSubmit(stage_steps("st1",st,3,1));}
    for(i=0;i<8;i++)frame(FRAME);
    assert(contains(console,"st-a1") && !ended("st1"));
    AW_ExecStuck(stuck);
    assert(ended("st1"));
    assert(step_said("st1",2,3,"failed","(STUCK: no try moved him more than 8 units; at map t1"));
    assert(contains(console,"batch st1 step 3/3 not-run: echo st-c1") && !contains(console,"\nst-c1\n"));
    assert(contains(console,"batch st1 done: failed (") && !contains(console,", again"));
    /* held between steps by the test: no step starts; the STUCK then ends the batch failed with an event line */
    {static const char *const st[]={"echo st-a2","echo st-b2"};AW_ExecSubmit(stage_steps("st2",st,2,1));}
    for(i=0;i<8 && !contains(console,"st-a2");i++)frame(FRAME);
    assert(contains(console,"st-a2"));
    fake_hold=1;
    for(i=0;i<16;i++){fake_held+=FRAME;frame(FRAME);}
    assert(!contains(console,"st-b2") && !ended("st2"));
    AW_ExecStuck(stuck);
    fake_hold=0;
    assert(ended("st2") && line_with("batch st2 stuck (STUCK: ","body GROUND)"));
    assert(contains(console,"batch st2 step 2/2 not-run: echo st-b2") && contains(console,"batch st2 done: failed ("));
    /* the control: the hold let go without a STUCK, the steps follow as before */
    {static const char *const st[]={"echo st-a3","echo st-b3"};AW_ExecSubmit(stage_steps("st3",st,2,0));}
    for(i=0;i<8 && !contains(console,"st-a3");i++)frame(FRAME);
    fake_hold=1;
    for(i=0;i<8;i++)frame(FRAME);
    assert(!contains(console,"st-b3"));
    fake_hold=0;run_until("st3",2);
    assert(contains(console,"batch st3 done: completed (2 completed,"));
    aw_stucktest_hold=NULL;
    puts("executor: no step starts while dbg stucktest tests; a STUCK fails the running step and stops the batch, "
         "between steps too");
}

/* 14. a dbg goto walk held for its fight back and dbg autorest's rest (PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2, the
 * review of ec750c5199): the held clock is the real one (aw_menudelay_rules.c AW_MdHold, AW_MdHeldNow, AW_MdHeldAdd, as
 * aw_menudelay.c's AW_ScriptHold and AW_ScriptHeld drive it), read by the executor first in its frame (part 11), the walk's
 * hold turned on and renewed after it in each frame (aw_interact.c fb_hold runs from the move, after the executor). A
 * walk's step with 2 s left on its waitfor, or a batch with 2 s left on its timeout, held 5 s in a fight: neither runs
 * out in the hold, and each still has its 2 s after the release, with a nested pause (dbg watchpace's turn) and a second
 * hold over part of it counted once. The control first: the round-1 way, the held time credited only at the release
 * (fb_release's AW_ScriptHeld(held)), times the waitfor out inside the hold. Fails on ec750c5199 */
static aw_md_t walk_md;
static double walk_held(void){return AW_MdHeldNow(&walk_md,realtime);}
#define WALK_HOLD 1u      /* the walk's bit (aw_menudelay.h AW_SH_WALK_FIGHT) */
#define OTHER_HOLD 2u     /* another hold over frames at the same time */
/* SECONDS of frames with the walk's hold on and renewed each frame after the executor's (NESTED: a watchpace turn's
 * seconds given too, and the other hold on for the middle second) */
static void walk_hold_frames(double seconds,int nested)
{
    int i,n=(int)(seconds/FRAME+.5);
    for(i=0;i<n;i++){
        frame(FRAME);
        AW_MdHold(&walk_md,WALK_HOLD,1,realtime);
        if(nested){
            AW_MdHeldAdd(&walk_md,FRAME);   /* dbg watchpace's AW_ScriptHeld in the same frame: the same seconds */
            if(i==n/2-4)AW_MdHold(&walk_md,OTHER_HOLD,1,realtime);
            if(i==n/2+4)AW_MdHold(&walk_md,OTHER_HOLD,0,realtime);
        }
    }
}
/* round 4 (the review of 39d1b79b52): the held clock read as the engine reads it since, with the host's frame count
 * (aw_menudelay.c AW_MenuDelayHeld: AW_MdHeldNowAt) */
static double walk_held_at(void){return AW_MdHeldNowAt(&walk_md,realtime,(unsigned long)host_framecount);}
/* SECONDS of frames with the walk's hold renewed in each after the executor's, one of them 3.5 s long (past
 * AW_MD_HOLD_STALE: a script tick of seconds); FRAMED: the hold given its frame (AW_MdHoldAt, the engine since), else
 * the way up to 0bb5cda68e (AW_MdHold) */
static void walk_long_frames(double seconds,int framed)
{
    int i,n=(int)(seconds/FRAME+.5);
    for(i=0;i<n;i++){
        frame(i==n/2?3.5:FRAME);
        if(framed)AW_MdHoldAt(&walk_md,WALK_HOLD,1,realtime,(unsigned long)host_framecount);
        else AW_MdHold(&walk_md,WALK_HOLD,1,realtime);
    }
}
static void walk_fight_holds(void)
{
    double t0,h0;int i;
    console[0]=0;memset(&walk_md,0,sizeof(walk_md));aw_menudelay_held=walk_held;
    /* the control, the round-1 way: a waitfor of 3 s, 1 s gone, 5 s of fight with nothing held as it passes and the 5 s
     * given at the release: the waitfor runs out inside the fight */
    {static const char *const st[]={"waitfor line wh-never timeout 3"};AW_ExecSubmit(stage_steps("wh0",st,1,0));}
    for(i=0;i<8;i++)frame(FRAME);
    t0=realtime;
    for(i=0;i<40 && !ended("wh0");i++)frame(FRAME);
    assert(ended("wh0") && contains(console,"batch wh0 step 1/1 timed-out in ") && realtime-t0<=2+FRAME+1e-9);
    AW_MdHeldAdd(&walk_md,5);   /* the release's credit, too late */
    /* the waitfor: 3 s, 1 s gone, 5 s held as the time passes (a nested watchpace turn and a second hold in it): it does
     * not run out in the hold; after the release it times out with its 2 s */
    console[0]=0;
    {static const char *const st[]={"waitfor line wh-never timeout 3"};AW_ExecSubmit(stage_steps("wh1",st,1,0));}
    for(i=0;i<8;i++)frame(FRAME);
    h0=AW_MdHeldNow(&walk_md,realtime);
    walk_hold_frames(5,1);
    assert(!ended("wh1") && !contains(console,"batch wh1 step 1/1 timed-out"));
    AW_MdHold(&walk_md,WALK_HOLD,0,realtime);   /* the release (aw_interact.c fb_off) */
    /* the union counted once: from the hold's first frame (after that frame's executor) to the release, 4.875 s; not
     * that plus the watchpace's 5 s and the second hold's second */
    assert(fabs(AW_MdHeldNow(&walk_md,realtime)-h0-(5-FRAME))<1e-9);
    t0=realtime;run_until("wh1",5);
    assert(contains(console,"batch wh1 step 1/1 timed-out in ") && contains(console,"(timeout 3.000 s)"));
    if(!(realtime-t0>=2-FRAME-1e-9 && realtime-t0<=2+FRAME+1e-9)){printf("wh1: %.3f s after the release\n",realtime-t0);
                                                               assert(0);}
    /* the batch: a timeout of 3 s, 1 s gone in its waitfor, 5 s held: not timed out in the hold; its line given 1 s after
     * the release: completed */
    console[0]=0;
    send_file("awbatch begin wh2 steps 2 timeout 3\nwaitfor line wh2-go timeout 60\necho wh2-after\nawbatch end wh2\n");
    for(i=0;i<8 && !contains(console,"batch wh2 accepted");i++)frame(FRAME);
    for(i=0;i<8;i++)frame(FRAME);
    walk_hold_frames(5,1);
    assert(!ended("wh2") && !contains(console,"batch wh2 done"));
    AW_MdHold(&walk_md,WALK_HOLD,0,realtime);
    for(i=0;i<8;i++)frame(FRAME);
    Con_Printf("wh2-go\n");
    run_until("wh2",5);
    assert(contains(console,"batch wh2 done: completed (2 completed,"));
    /* ... and with no line: the batch times out with its 2 s after the release, never inside the hold */
    console[0]=0;
    send_file("awbatch begin wh3 steps 2 timeout 3\nwaitfor line wh3-never timeout 60\necho wh3-after\nawbatch end wh3\n");
    for(i=0;i<8 && !contains(console,"batch wh3 accepted");i++)frame(FRAME);
    for(i=0;i<8;i++)frame(FRAME);
    walk_hold_frames(5,0);
    assert(!ended("wh3"));
    AW_MdHold(&walk_md,WALK_HOLD,0,realtime);
    t0=realtime;run_until("wh3",5);
    assert(contains(console,"batch wh3 done: timed-out"));
    if(!(realtime-t0>=2-2*FRAME-1e-9 && realtime-t0<=2+FRAME+1e-9)){printf("wh3: %.3f s after the release\n",realtime-t0);
                                                                 assert(0);}
    /* a hold nobody renews (its run ended by a path that never let it go): over after AW_MD_HOLD_STALE, the clocks run */
    h0=AW_MdHeldNow(&walk_md,realtime);
    AW_MdHold(&walk_md,WALK_HOLD,1,realtime);
    for(i=0;i<40;i++)frame(FRAME);
    assert(AW_MdHeldNow(&walk_md,realtime)-h0<=AW_MD_HOLD_STALE+1e-9 && !walk_md.holders);
    /* round 4 (the review of 39d1b79b52): a continuous hold with one frame of 3.5 s in it, past AW_MD_HOLD_STALE. The
     * control first, the way up to 0bb5cda68e (no frame count): the long frame ends the hold after 1 s of it and the
     * waitfor (3 s, 1 s gone) runs out inside the hold. Then the engine's way since: the frame counted whole, the waitfor
     * still has its 2 s after the release */
    console[0]=0;memset(&walk_md,0,sizeof(walk_md));aw_menudelay_held=walk_held;
    {static const char *const st[]={"waitfor line wh-long0 timeout 3"};AW_ExecSubmit(stage_steps("wh4",st,1,0));}
    for(i=0;i<8;i++)frame(FRAME);
    AW_MdHold(&walk_md,WALK_HOLD,1,realtime);
    walk_long_frames(2,0);
    assert(ended("wh4") && contains(console,"batch wh4 step 1/1 timed-out in "));
    AW_MdHold(&walk_md,WALK_HOLD,0,realtime);
    console[0]=0;memset(&walk_md,0,sizeof(walk_md));aw_menudelay_held=walk_held_at;
    {static const char *const st[]={"waitfor line wh-long1 timeout 3"};AW_ExecSubmit(stage_steps("wh5",st,1,0));}
    for(i=0;i<8;i++)frame(FRAME);
    AW_MdHoldAt(&walk_md,WALK_HOLD,1,realtime,(unsigned long)host_framecount);
    walk_long_frames(2,1);
    assert(!ended("wh5") && !contains(console,"batch wh5 step 1/1 timed-out") && walk_md.holders);
    AW_MdHoldAt(&walk_md,WALK_HOLD,0,realtime,(unsigned long)host_framecount);
    t0=realtime;run_until("wh5",5);
    assert(contains(console,"batch wh5 step 1/1 timed-out in "));
    if(!(realtime-t0>=2-FRAME-1e-9 && realtime-t0<=2+FRAME+1e-9)){printf("wh5: %.3f s after the release\n",realtime-t0);
                                                               assert(0);}
    aw_menudelay_held=NULL;
    puts("executor: a walk held 5 s in its fight with 2 s left: the waitfor and the batch's timeout keep their 2 s after "
         "the release, a nested pause counted once; the release-only credit times out inside the hold; a frame of 3.5 s "
         "in the hold counted whole");
}

int main(void)
{
    char big[5000];const char *trace,*l;aw_exec_batch_t *s;char why[200];int i;
    rules();
    mkdir("aw-exec",0777);
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();Cvar_RegisterVariable(&consolestream);
    Cvar_Set("aw_remote","1");Cvar_Set("aw_remote_dir",DIR);
    sv.active=1;strcpy(sv.name,"seyda");cls.signon=SIGNONS;world.numleafs=5;cl.worldmodel=&world;key_dest=key_game;
    frame(FRAME);
    assert(!AW_ExecStateLine()[0]);

    /* 1. The acceptance batch through the command file: harmless commands, a place change, an asynchronous wait on the
     * game's clock, an unknown command (it fails, named, and the batch goes on), sounds, a line awaited */
    send_file("awbatch begin acc1 steps 12 onerror continue timeout 120 hang 30\n"
              "// a comment, left out\n"
              "\n"
              "echo first\n"
              "echo \"quoted; kept\"\n"
              "nosuchcmd now\n"
              "time 719\n"
              "waitfor clock 12:00 timeout 10\n"
              "tp vivec\n"
              "waitfor map vivec timeout 10\n"
              "sleep 0.5\n"
              "echo marker-77\n"
              "waitfor line marker-77\n"
              "waitfor line never-printed timeout 0.3\n"
              "sounds\n"
              "awbatch end acc1\n");
    run_until("acc1",60);
    assert(contains(console,"batch acc1 accepted: 12 steps, on error continue, timeout 120.000 s, hang 30.000 s\n"));
    assert(contains(console,"\nfirst\n") && contains(console,"\nquoted; kept\n"));
    assert(contains(console,"batch acc1 step 1/12 completed in 0.000 s: echo first\n"));
    assert(contains(console,"batch acc1 step 3/12 failed in 0.000 s: nosuchcmd now (unknown command \"nosuchcmd\")\n"));
    assert(contains(console,"batch acc1 step 5/12 completed in ") && contains(console,": waitfor clock 12:00 timeout 10 (the game's clock 12:00)\n"));
    assert(contains(console,": waitfor map vivec timeout 10 (map vivec, scene vivec, screen game, in play)\n"));
    assert(contains(console,"batch acc1 step 8/12 completed in 0.500 s: sleep 0.5\n"));
    assert(contains(console,"batch acc1 step 10/12 completed in 0.000 s: waitfor line marker-77"));
    assert(contains(console,"batch acc1 step 11/12 timed-out in ") && contains(console,"(not true after "));
    assert(contains(console,"batch acc1 done: timed-out (10 completed, 1 failed, 1 timed-out, 0 hang, 0 cancelled, 0 not-run) in "));
    assert(!loud_batch_lines && count(console,"batch acc1 step ")==12);
    assert(!unasked_batch_lines && !con_asked_reply);   /* every executor line asked for, the counter back to 0 */
    trace=read_file(DIR "exec-trace.txt");
    assert(!strncmp(trace,"awx1 acc1 0/12 accepted t=",26));
    assert(contains(trace,"| awbatch begin acc1 steps 12 onerror continue timeout 120.000 hang 30.000 | file | -\n"));
    assert(count(trace,"awx1 acc1 ")==26 && count(trace," running t=")==12);
    for(i=1;i<=12;i++){char head[48];snprintf(head,sizeof head,"awx1 acc1 %d/12 running t=",i);assert(count(trace,head)==1);}
    l=trace_line(trace,"acc1",3,12,"failed");assert(l && contains(l,"| nosuchcmd now | unknown command \"nosuchcmd\" | -"));
    l=trace_line(trace,"acc1",12,12,"completed");assert(l && contains(l,"| sounds | - | fx/a.wav,fx/b.wav"));
    l=trace_line(trace,"acc1",1,12,"completed");assert(l && contains(l,"| echo first | - | -"));
    l=trace_line(trace,"acc1",0,12,"timed-out");
    assert(l && contains(l,"| awbatch end acc1 | 10 completed, 1 failed, 1 timed-out, 0 hang, 0 cancelled, 0 not-run | -"));
    /* every running line comes before its end line, and the steps in order */
    {const char *a=trace;for(i=1;i<=12;i++){char head[48];const char *r;
        snprintf(head,sizeof head,"awx1 acc1 %d/12 running",i);r=strstr(trace,head);assert(r && r>a);a=r;}}
    /* back-to-back command steps start one frame apart */
    {const char *r1=strstr(trace,"awx1 acc1 1/12 running t="),*r2=strstr(trace,"awx1 acc1 2/12 running t=");
     double t1=atof(r1+strlen("awx1 acc1 1/12 running t=")),t2=atof(r2+strlen("awx1 acc1 2/12 running t="));
     assert(t2-t1==FRAME);}
    for(i=0;i<5;i++)frame(FRAME);   /* the state file is written at the next poll */
    assert(contains(read_file(DIR "state.txt"),"\nbatch acc1 timed-out 12 12\nend\n"));
    assert(!strcmp(AW_ExecStateLine(),"acc1 timed-out 12 12"));

    /* 2. Never run twice: the same name again is refused, nothing of it runs */
    send_file("awbatch begin acc1 steps 1\necho again\nawbatch end acc1\n");
    for(i=0;i<8;i++)frame(FRAME);
    assert(contains(console,"batch acc1 refused: a batch named acc1 already ran (timed-out); a batch never runs twice\n"));
    assert(!contains(console,"\nagain\n") && count(console,"batch acc1 step 1/")==1);
    assert(contains(read_file(DIR "exec-trace.txt"),"awx1 acc1 0/1 refused t="));

    /* 3. On error stop: a Host_Error fails its step, named; the rest is not run */
    send_file("awbatch begin stop1 steps 4\necho one\nboom\necho never-run\nsleep 1\nawbatch end stop1\n");
    run_until("stop1",10);
    assert(contains(console,"batch stop1 step 2/4 failed in 0.000 s: boom (Host_Error: a test error)\n"));
    assert(contains(console,"batch stop1 step 3/4 not-run: echo never-run\n") && contains(console,"batch stop1 step 4/4 not-run: sleep 1\n"));
    assert(!contains(console,"\nnever-run\n"));
    assert(contains(console,"batch stop1 done: failed (1 completed, 1 failed, 0 timed-out, 0 hang, 0 cancelled, 2 not-run) in "));
    for(i=0;i<3;i++)frame(FRAME);   /* the stale end marker of the failed step runs and changes nothing */
    assert(count(console,"batch stop1 step 2/4 ")==1 && !cmd_text.cursize);

    /* 4. HANG: no frame for the hang limit (emulated time) */
    send_file("awbatch begin hang1 steps 2 hang 2\nsleep 5\necho after\nawbatch end hang1\n");
    for(i=0;i<8 && !contains(console,"batch hang1 accepted");i++)frame(FRAME);
    frame(FRAME);frame(3.0);
    assert(contains(console,"batch hang1 step 1/2 hang in ") && contains(console,": sleep 5 (no frame for 3.000 s of emulated time)\n"));
    assert(contains(console,"batch hang1 done: hang (0 completed, 0 failed, 0 timed-out, 1 hang, 0 cancelled, 1 not-run)"));
    /* HANG: a command whose end never comes while frames go on */
    send_file("awbatch begin hang2 steps 1 hang 1\nspin\nawbatch end hang2\n");
    run_until("hang2",10);
    assert(contains(console,"batch hang2 step 1/1 hang in ") && contains(console,": spin (its command did not end within 1.000 s while frames went on)\n"));
    cmd_text.cursize=0;cbuf[0]=0;   /* the endless command out of the buffer */

    /* 5. The batch's own timeout: the running step timed-out, named, the rest not run */
    send_file("awbatch begin late1 steps 2 timeout 1\nsleep 3\necho after\nawbatch end late1\n");
    run_until("late1",10);
    assert(contains(console,"batch late1 step 1/2 timed-out in ") && contains(console,": sleep 3 (the batch's timeout of 1.000 s)\n"));
    assert(contains(console,"batch late1 done: timed-out (0 completed, 0 failed, 1 timed-out, 0 hang, 0 cancelled, 1 not-run)"));

    /* 6. One batch at a time; cancel */
    send_file("awbatch begin can1 steps 2\nsleep 30\necho after\nawbatch end can1\n");
    for(i=0;i<8 && !contains(console,"batch can1 accepted");i++)frame(FRAME);
    send_file("awbatch begin can2 steps 1\necho no\nawbatch end can2\n");
    for(i=0;i<8 && !contains(console,"batch can2 refused");i++)frame(FRAME);
    assert(contains(console,"batch can2 refused: batch can1 is still running (one batch at a time)\n"));
    assert(contains(read_file(DIR "state.txt"),"\nbatch can1 running 0 2\n"));
    Cbuf_AddText("aw_batch cancel\n");frame(FRAME);
    assert(contains(console,"batch can1 step 1/2 cancelled in ") && contains(console,": sleep 30 (aw_batch cancel)\n"));
    assert(contains(console,"batch can1 done: cancelled (0 completed, 0 failed, 0 timed-out, 0 hang, 1 cancelled, 1 not-run)"));
    Cbuf_AddText("aw_batch cancel\n");frame(FRAME);assert(contains(console,"No batch is running.\n"));

    /* 7. Refused whole: larger than the command file, an incomplete file; a plain command file runs as before */
    memset(big,'x',sizeof big);memcpy(big,"awbatch begin big1 steps 1\necho ",32);big[sizeof big-1]=0;
    send_file(big);
    for(i=0;i<8 && !ended("big1");i++)frame(FRAME);
    assert(contains(console,"batch big1 refused: the command file is larger than 4096 bytes (nothing of it runs)\n"));
    send_file("awbatch begin inc1 steps 1\necho half\n");
    for(i=0;i<8 && !ended("inc1");i++)frame(FRAME);
    assert(contains(console,"batch inc1 refused: no end line 'awbatch end inc1' (an incomplete file)\n") && !contains(console,"\nhalf\n"));
    send_file("echo plain-file");
    for(i=0;i<8 && !contains(console,"\nplain-file\n");i++)frame(FRAME);
    assert(contains(console,"\nplain-file\n"));

    /* 8. The seam for the one-line form to come: the same steps, states and lines from AW_ExecStage/AddStep/Submit */
    s=AW_ExecStage("scr1","script");
    assert(AW_ExecAddStep(s,"echo via-seam",why,sizeof why) && AW_ExecAddStep(s,"waitfor line via-seam timeout 2",why,sizeof why));
    assert(!AW_ExecAddStep(s,"echo a|b",why,sizeof why));
    assert(AW_ExecSubmit(s));
    run_until("scr1",10);
    assert(contains(console,"batch scr1 done: completed (2 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run)"));
    trace=read_file(DIR "exec-trace.txt");
    assert(contains(trace,"| awbatch begin scr1 steps 2 onerror stop timeout 600.000 hang 120.000 | script | -\n"));
    assert(!AW_ExecSubmit(AW_ExecStage("","script")) && !AW_ExecSubmit(AW_ExecStage("empty1","script")));
    assert(contains(console,"batch empty1 refused: a batch without steps\n"));
    /* the trace follows the batch: accepted with the channel on, every line of it is written although a step switched
     * the channel off (the channel benchmark's off window); the poll stops meanwhile (a file sent then is not taken) */
    s=AW_ExecStage("tog1","script");
    assert(AW_ExecAddStep(s,"aw_remote 0",why,sizeof why) && AW_ExecAddStep(s,"sleep 0.5",why,sizeof why) &&
           AW_ExecAddStep(s,"aw_remote 1",why,sizeof why));
    assert(AW_ExecSubmit(s));
    for(i=0;i<8 && !contains(read_file(DIR "exec-trace.txt"),"awx1 tog1 2/3 running ");i++)frame(FRAME);
    send_file("echo while-off");
    frame(FRAME);frame(FRAME);   /* the sleep (four frames) goes on, the channel off */
    {struct stat st;assert(stat(DIR "cmd.txt",&st)==0);}   /* not taken while off */
    assert(!contains(console,"\nwhile-off\n"));
    run_until("tog1",10);
    trace=read_file(DIR "exec-trace.txt");
    assert(contains(trace,"awx1 tog1 1/3 completed ") && contains(trace,"awx1 tog1 2/3 completed ") &&
           contains(trace,"awx1 tog1 3/3 completed ") && contains(trace,"awx1 tog1 0/3 completed "));
    for(i=0;i<8 && !contains(console,"\nwhile-off\n");i++)frame(FRAME);
    assert(contains(console,"\nwhile-off\n"));   /* taken at the first poll after the channel came back */
    /* aw_remote 0: the batch still runs, its trace is not written (no file call on the remote folder) */
    i=(int)strlen(read_file(DIR "exec-trace.txt"));
    Cvar_Set("aw_remote","0");
    s=AW_ExecStage("off1","script");assert(AW_ExecAddStep(s,"echo off",why,sizeof why) && AW_ExecSubmit(s));
    run_until("off1",5);
    assert((int)strlen(read_file(DIR "exec-trace.txt"))==i);
    assert(!S_StartedHook);   /* the sound tap is off between batches */
    assert(!unasked_batch_lines && !con_asked_reply);
    /* the debug text switch's question (console.c's hook): a step runs, or none */
    assert(aw_exec_step_running==AW_ExecStepRunning && !aw_exec_step_running());
    s=AW_ExecStage("run1","script");assert(AW_ExecAddStep(s,"sleep 0.5",why,sizeof why) && AW_ExecSubmit(s));
    frame(FRAME);assert(aw_exec_step_running());
    run_until("run1",5);assert(!aw_exec_step_running());

    /* screen records (screen73's report hook, the coordinator 2026-12-11): pointed here while a batch runs, NULL after;
     * a message box that opens mid-step is a record of that step, one between steps a record of the batch (0/N) */
    {static void (*screen_logged)(const char *summary);
     Cvar_Set("aw_remote","1");   /* the trace is written for a batch taken with the channel on */
     AW_ExecScreenLine("screen seq=0 why=push top=game");   /* no batch: nothing */
     aw_exec_screen_hook=&screen_logged;
     /* its own name: scr1 ran above, and a batch never runs twice (the refusal, and the trace's scr1 lines) */
     s=AW_ExecStage("scn1","script");
     assert(AW_ExecAddStep(s,"echo scr-a",why,sizeof why) && AW_ExecAddStep(s,"sleep 0.25",why,sizeof why));
     assert(AW_ExecSubmit(s) && screen_logged==AW_ExecScreenLine);
     frame(FRAME);   /* step 1 runs and ends in this frame's command pass: between the steps now */
     screen_logged("screen seq=1 why=push gen=4 f=1 top=game input=game stack=game:4 title=\"\" texts=\"\" targets=-");
     frame(FRAME);   /* the sleep runs */
     assert(aw_exec_step_running());
     screen_logged("screen seq=2 why=push gen=5 f=2 top=messagebox input=messagebox stack=game:4,messagebox:5 "
                   "title=\"\" texts=\"You have been detected | x\" targets=-");
     run_until("scn1",5);
     assert(screen_logged==NULL);
     aw_exec_screen_hook=NULL;
     trace=read_file(DIR "exec-trace.txt");
     assert(contains(trace,"awx1 scn1 0/2 screen t=") && contains(trace," took=0.000 | screen seq=1 why=push gen=4 "));
     assert(contains(trace,"awx1 scn1 2/2 screen t=") &&
            contains(trace,"top=messagebox input=messagebox stack=game:4,messagebox:5 title=\"\" texts=\"You have been "
                           "detected   x\" targets=- | - | -\n"));
     assert(!contains(trace,"seq=0"));
     assert(contains(trace,"awx1 scn1 2/2 completed ") && contains(trace,"awx1 scn1 0/2 completed "));
     /* a record never ends a step: the step's own end line comes after it */
     assert(strstr(trace,"awx1 scn1 2/2 screen ")<strstr(trace,"awx1 scn1 2/2 completed "));}

    /* conditions: the branch taken and what was seen in the if's line; the other branch skipped, each step its line */
    console[0]=0;   /* a fresh console text for the conditions and repeats (the stand-in keeps 256 KiB) */
    strcpy(sv.name,"seyda");
    s=AW_ExecStage("cnd1","script");
    {static const char *const st[]={"if map seyda","echo then-a","else","echo else-a","end","if map nowhere",
                                    "echo then-b","endif","echo after-c"};
     for(i=0;i<9;i++)assert(AW_ExecAddStep(s,st[i],why,sizeof why));}
    assert(AW_ExecSubmit(s));
    run_until("cnd1",5);
    assert(contains(console,"batch cnd1 step 1/9 completed in 0.000 s: if map seyda (true, then: map seyda, scene "));
    assert(contains(console,"\nthen-a\n") && !contains(console,"\nelse-a\n") && !contains(console,"\nthen-b\n"));
    assert(contains(console,"batch cnd1 step 3/9 completed in 0.000 s: else (the then part ran: to its end)\n"));
    assert(contains(console,"batch cnd1 step 4/9 skipped: echo else-a\n"));
    assert(contains(console,"batch cnd1 step 6/9 completed in 0.000 s: if map nowhere (false, to its end: map seyda, "));
    assert(contains(console,"batch cnd1 step 7/9 skipped: echo then-b\n") && contains(console,"\nafter-c\n"));
    assert(contains(console,"batch cnd1 done: completed (7 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, "
                            "0 not-run, 2 skipped) in "));
    trace=read_file(DIR "exec-trace.txt");
    assert(contains(trace,"awx1 cnd1 4/9 skipped t=") && contains(trace,"awx1 cnd1 7/9 skipped t=") &&
           !contains(trace,"awx1 cnd1 4/9 running "));
    /* a false if with an else: the else part runs */
    s=AW_ExecStage("cnd2","script");
    assert(AW_ExecAddStep(s,"if screen inventory",why,sizeof why) && AW_ExecAddStep(s,"echo then-d",why,sizeof why) &&
           AW_ExecAddStep(s,"else",why,sizeof why) && AW_ExecAddStep(s,"echo else-d",why,sizeof why) &&
           AW_ExecAddStep(s,"end",why,sizeof why) && AW_ExecSubmit(s));
    run_until("cnd2",5);
    assert(contains(console,"step 1/5 completed in 0.000 s: if screen inventory (false, else: ") &&
           contains(console,"batch cnd2 step 3/5 skipped: else\n") && contains(console,"\nelse-d\n") &&
           !contains(console,"\nthen-d\n"));
    /* an open block is refused whole */
    s=AW_ExecStage("cnd3","script");
    assert(AW_ExecAddStep(s,"if loaded",why,sizeof why) && !AW_ExecSubmit(s));
    assert(contains(console,"batch cnd3 refused: step 1 opens a block (if) that has no end\n"));

    /* DBG-SCREEN-NO-DEATH-BOX-74: while the death box asks, the screen is "death" and the map is not in play (before:
     * "game", in play, so a run could neither wait for the box nor wait past it for the load it starts) */
    aw_death_box_up=death_box_up;death_up=1;
    s=AW_ExecStage("dth1","script");
    assert(AW_ExecAddStep(s,"assert screen death",why,sizeof why) && AW_ExecAddStep(s,"if loaded",why,sizeof why) &&
           AW_ExecAddStep(s,"echo in-play",why,sizeof why) && AW_ExecAddStep(s,"else",why,sizeof why) &&
           AW_ExecAddStep(s,"echo not-in-play",why,sizeof why) && AW_ExecAddStep(s,"end",why,sizeof why) &&
           AW_ExecSubmit(s));
    run_until("dth1",5);
    assert(!strcmp(AW_RemoteScreen(),"death"));
    assert(contains(console,"batch dth1 step 1/6 completed in 0.000 s: assert screen death (map seyda, scene vivec, "
                            "screen death, not in play)\n"));
    assert(contains(console,"batch dth1 step 2/6 completed in 0.000 s: if loaded (false, else: map seyda, scene vivec, "
                            "screen death, not in play)\n"));
    assert(contains(console,"\nnot-in-play\n") && !contains(console,"\nin-play\n"));
    death_up=0;
    assert(!strcmp(AW_RemoteScreen(),"game"));
    aw_death_box_up=NULL;

    /* retry: a try that fails writes its own end line ("again"); the step starts again in the next frame, its lines
     * "try 2/3: ..."; the last end line is its result */
    strcpy(sv.name,"balmora");strcpy(scene,"balmora");
    s=AW_ExecStage("rty1","script");
    assert(AW_ExecAddStep(s,"retry 3 assert map seyda",why,sizeof why) && AW_ExecSubmit(s));
    run_until_text("batch rty1 step 1/1 failed in 0.000 s: assert map seyda (assert failed: map balmora, ",5);
    assert(contains(console,"in play), again\n") && !contains(console,"batch rty1 done"));
    strcpy(sv.name,"seyda");strcpy(scene,"seyda");
    run_until("rty1",5);
    assert(contains(console,"batch rty1 step 1/1 completed in 0.000 s: try 2/3: assert map seyda (map seyda, "));
    assert(contains(console,"batch rty1 done: completed (1 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run)"));
    trace=read_file(DIR "exec-trace.txt");
    assert(contains(trace,"awx1 rty1 1/1 running t=") && contains(trace,"awx1 rty1 1/1 failed t=") &&
           contains(trace,"| try 2/3: assert map seyda | - | -\n") && contains(trace,"awx1 rty1 1/1 completed t="));
    /* every try fails: the last one is the result, without "again" */
    s=AW_ExecStage("rty2","script");
    assert(AW_ExecAddStep(s,"retry 2 assert map nowhere",why,sizeof why) && AW_ExecSubmit(s));
    run_until("rty2",5);
    assert(contains(console,"batch rty2 step 1/1 failed in 0.000 s: try 2/2: assert map nowhere (assert failed: map seyda, "));
    assert(contains(console,"batch rty2 done: failed (0 completed, 1 failed,"));
    /* until: its steps, then the condition at its end; false runs them again, true ends the block */
    strcpy(sv.name,"balmora");strcpy(scene,"balmora");
    s=AW_ExecStage("unt1","script");
    assert(AW_ExecAddStep(s,"until map seyda tries 3",why,sizeof why) && AW_ExecAddStep(s,"echo u-body",why,sizeof why) &&
           AW_ExecAddStep(s,"end",why,sizeof why) && AW_ExecAddStep(s,"echo u-after",why,sizeof why) && AW_ExecSubmit(s));
    run_until_text("batch unt1 step 3/4 completed in 0.000 s: end (false after try 1 of 3, again: map balmora, ",5);
    assert(contains(console,"batch unt1 step 1/4 completed in 0.000 s: until map seyda tries 3 (up to 3 tries)\n"));
    strcpy(sv.name,"seyda");strcpy(scene,"seyda");
    run_until("unt1",5);
    assert(contains(console,"batch unt1 step 2/4 completed in 0.000 s: try 2/3: echo u-body\n"));
    assert(contains(console,"batch unt1 step 3/4 completed in 0.000 s: try 2/3: end (true after 2 of 3 tries: map seyda, "));
    assert(count(console,"\nu-body\n")==2 && count(console,"\nu-after\n")==1);
    assert(contains(console,"batch unt1 done: completed (4 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run)"));
    /* until that never comes true: its end fails after the last try, naming the condition and what it saw */
    s=AW_ExecStage("unt2","script");
    assert(AW_ExecAddStep(s,"until map nowhere tries 2",why,sizeof why) && AW_ExecAddStep(s,"echo w-body",why,sizeof why) &&
           AW_ExecAddStep(s,"end",why,sizeof why) && AW_ExecAddStep(s,"echo never-w",why,sizeof why) && AW_ExecSubmit(s));
    run_until("unt2",5);
    assert(contains(console,"batch unt2 step 3/4 failed in 0.000 s: try 2/2: end (until map nowhere tries 2: not true after "
                            "2 tries: map seyda, "));
    assert(contains(console,"batch unt2 step 4/4 not-run: echo never-w\n") && count(console,"\nw-body\n")==2);

    /* the game's state (the fixture's reader): the value seen in the step's line; one the build cannot read fails the
     * step, naming it, and is never taken as false */
    s=AW_ExecStage("val1","script");
    {static const char *const st[]={"assert health < 50","if item gold_001 >= 30","echo rich","else","echo poor","end",
                                    "assert journal a1_1 = 10","assert alive fargoth","if hostile","echo fight","end"};
     for(i=0;i<11;i++)assert(AW_ExecAddStep(s,st[i],why,sizeof why));}
    assert(AW_ExecSubmit(s));
    run_until("val1",5);
    assert(contains(console,"batch val1 step 1/11 completed in 0.000 s: assert health < 50 (health 40 of 100)\n"));
    assert(contains(console,"batch val1 step 2/11 completed in 0.000 s: if item gold_001 >= 30 (false, else: item gold_001: "
                            "25 carried)\n"));
    assert(contains(console,"\npoor\n") && !contains(console,"\nrich\n"));
    assert(contains(console,"batch val1 step 7/11 completed in 0.000 s: assert journal a1_1 = 10 (journal a1_1: stage 10)\n"));
    assert(contains(console,"batch val1 step 8/11 completed in 0.000 s: assert alive fargoth (fargoth: alive)\n"));
    assert(contains(console,"batch val1 step 9/11 completed in 0.000 s: if hostile (false, to its end: 0 fighting the player)\n"));
    assert(contains(console,"batch val1 done: completed (8 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run, "
                            "3 skipped)"));
    /* the same numbers against another maximum: 28 of 60 is not above half, 31 is; 59 is not whole, 60 is */
    {static const struct{int have;const char *step,*end;} bar[]={
        {28,"assert health > 50%","failed in 0.000 s: assert health > 50% (assert failed: health 28 of 60)\n"},
        {30,"assert health > 50%","failed in 0.000 s: assert health > 50% (assert failed: health 30 of 60)\n"},
        {31,"assert health > 50%","completed in 0.000 s: assert health > 50% (health 31 of 60)\n"},
        {59,"assert health >= 100%","failed in 0.000 s: assert health >= 100% (assert failed: health 59 of 60)\n"},
        {60,"assert health >= 100%","completed in 0.000 s: assert health >= 100% (health 60 of 60)\n"}};
     int was=test_health;char id[8],want[160];
     for(i=0;i<5;i++){
         snprintf(id,sizeof(id),"bar%d",i);snprintf(want,sizeof(want),"batch %s step 1/1 %s",id,bar[i].end);
         test_health=bar[i].have;test_most=60;
         s=AW_ExecStage(id,"script");
         assert(AW_ExecAddStep(s,bar[i].step,why,sizeof why) && AW_ExecSubmit(s));
         run_until(id,5);
         assert(contains(console,want));
     }
     test_health=was;test_most=100;}
    s=AW_ExecStage("val2","script");
    assert(AW_ExecAddStep(s,"assert health >= 50",why,sizeof why) && AW_ExecSubmit(s));
    run_until("val2",5);
    assert(contains(console,"batch val2 step 1/1 failed in 0.000 s: assert health >= 50 (assert failed: health 40 of 100)\n"));
    s=AW_ExecStage("val3","script");
    assert(AW_ExecAddStep(s,"if magicka > 0",why,sizeof why) && AW_ExecAddStep(s,"echo m",why,sizeof why) &&
           AW_ExecAddStep(s,"end",why,sizeof why) && AW_ExecSubmit(s));
    run_until("val3",5);
    assert(contains(console,"batch val3 step 1/3 failed in 0.000 s: if magicka > 0 (magicka: not readable now)\n"));
    assert(contains(console,"batch val3 step 2/3 not-run: echo m\n"));
    s=AW_ExecStage("val4","script");
    assert(AW_ExecAddStep(s,"assert dead vivec",why,sizeof why) && AW_ExecSubmit(s));
    run_until("val4",5);
    assert(contains(console,"batch val4 step 1/1 failed in 0.000 s: assert dead vivec (assert failed: dead vivec: not "
                            "readable now (no actor vivec in the game))\n"));
    /* a skill and an attribute (GAME-RECORDER-61), and the recorder's look at a condition of a batch of its own (its
     * repeat until a target): 1 true, 0 false, -1 not readable, the value seen in every case */
    s=AW_ExecStage("valsk","script");
    assert(AW_ExecAddStep(s,"assert skill Light Armor >= 30",why,sizeof why) &&
           AW_ExecAddStep(s,"assert attribute strength = 40",why,sizeof why) && AW_ExecSubmit(s));
    run_until("valsk",5);
    assert(contains(console,"batch valsk step 1/2 completed in 0.000 s: assert skill Light Armor >= 30 (Light Armor 35)\n"));
    assert(contains(console,"batch valsk step 2/2 completed in 0.000 s: assert attribute strength = 40 (Strength 40)\n"));
    {static aw_exec_batch_t until;char seen[160];
     AW_ExecBatchInit(&until,"recorderuntil","script");
     assert(AW_ExecAddStep(&until,"assert skill Light Armor >= 40",why,sizeof why));
     assert(AW_ExecConditionLook(&until,0,seen,sizeof seen)==0 && !strcmp(seen,"Light Armor 35"));
     test_skill=40;
     assert(AW_ExecConditionLook(&until,0,seen,sizeof seen)==1 && !strcmp(seen,"Light Armor 40"));
     test_skill=35;
     assert(AW_ExecConditionLook(&until,1,seen,sizeof seen)==-1 && !strcmp(seen,"no condition"));
     AW_ExecBatchInit(&until,"recorderuntil","script");
     assert(AW_ExecAddStep(&until,"assert skill Nothing Known >= 40",why,sizeof why));
     assert(AW_ExecConditionLook(&until,0,seen,sizeof seen)==-1 &&
            contains(seen,"not readable now (no skill Nothing Known (the stats window's names))"));}
    /* a waitfor on a state: true when the state changes */
    s=AW_ExecStage("val5","script");
    assert(AW_ExecAddStep(s,"waitfor health >= 60 timeout 2",why,sizeof why) && AW_ExecSubmit(s));
    frame(FRAME);frame(FRAME);
    assert(aw_exec_step_running());
    test_health=60;
    run_until("val5",5);
    assert(contains(console,": waitfor health >= 60 timeout 2 (health 60 of 100)\n") &&
           contains(console,"batch val5 done: completed (1 completed,"));

    /* 8b. SEVERAL COMMAND STEPS A FRAME (aw_exec.c; the batch's "frame N"): command steps chain in one command pass, at
     * most N; a sleep starts in the next frame; a place change, or text a command added, ends the frame's run; a failed
     * step that stops the batch chains nothing; without "frame", one step a frame as before; "frame 9" is refused */
    {int f1;
     send_file("awbatch begin fr1 steps 5 frame 3\necho fr-a\necho fr-b\necho fr-c\necho fr-d\nsleep 0.25\nawbatch end fr1\n");
     run_until("fr1",5);
     trace=read_file(DIR "exec-trace.txt");
     assert(contains(trace,"| awbatch begin fr1 steps 5 onerror stop timeout 600.000 hang 120.000 frame 3 | file |"));
     f1=step_frame(trace,"fr1",1,5);
     assert(step_frame(trace,"fr1",2,5)==f1 && step_frame(trace,"fr1",3,5)==f1);   /* three in one frame */
     assert(step_frame(trace,"fr1",4,5)==f1+1);                                    /* the fourth: the next frame */
     assert(step_frame(trace,"fr1",5,5)==f1+2);                                    /* a sleep is never chained */
     assert(contains(console,"batch fr1 done: completed (5 completed,"));
     {char fr2[200];   /* a load of the map the game is on, so the sections after this one find it as it was */
      snprintf(fr2,sizeof fr2,"awbatch begin fr2 steps 3 frame 8\necho fr-e\ntp %s\necho fr-f\nawbatch end fr2\n",sv.name);
      send_file(fr2);}
     run_until("fr2",5);
     trace=read_file(DIR "exec-trace.txt");
     f1=step_frame(trace,"fr2",1,3);
     assert(step_frame(trace,"fr2",2,3)==f1 && step_frame(trace,"fr2",3,3)==f1+1);   /* after the place change */
     for(i=0;i<8 && !sv.active;i++)frame(FRAME);   /* the load ends */
     send_file("awbatch begin fr3 steps 2 frame 8\nlater\necho fr-g\nawbatch end fr3\n");
     run_until("fr3",5);
     trace=read_file(DIR "exec-trace.txt");
     assert(step_frame(trace,"fr3",2,2)==step_frame(trace,"fr3",1,2)+1);   /* the added text ran first, in its frame */
     {const char *a=strstr(console,"\nfr-added\n"),*g=strstr(console,"\nfr-g\n");assert(a && g && a<g);}
     send_file("awbatch begin fr6 steps 3 frame 8\necho fr-k\nnosuchfr\necho fr-l\nawbatch end fr6\n");
     run_until("fr6",5);
     assert(contains(console,"batch fr6 step 3/3 not-run: echo fr-l\n") && !contains(console,"\nfr-l\n"));
     send_file("awbatch begin fr4 steps 2\necho fr-h\necho fr-i\nawbatch end fr4\n");
     run_until("fr4",5);
     trace=read_file(DIR "exec-trace.txt");
     assert(contains(trace,"| awbatch begin fr4 steps 2 onerror stop timeout 600.000 hang 120.000 | file |"));
     assert(step_frame(trace,"fr4",2,2)==step_frame(trace,"fr4",1,2)+1);   /* the default: one step a frame */
     send_file("awbatch begin fr5 steps 1 frame 9\necho fr-j\nawbatch end fr5\n");
     run_until("fr5",5);
     assert(contains(console,"batch fr5 refused: ") && contains(console,"frame is a whole number from 1 to 8"));
    }

    /* 9. dbgscript (DBG-SCRIPT-LOADFILE-73): the same executor, its steps from one line or a file */
    scripts();
#ifdef AW_SERIAL_SCRIPT_TEST
    {
        extern int AW_ScriptFromSerial(char *,long,unsigned long,char *,int);
        char *text=calloc(1,65537);
        strcpy(text,"# script\r\n");
        for(i=0;i<160;i++)strcat(text,"echo serial-test-01234567890123456789\r\n");
        assert(strlen(text)>4096);
        assert(AW_ScriptFromSerial(text,strlen(text),0x1234,why,sizeof(why)));
        run_until_text("dbgscript serial-00001234.awdbg done: completed (160 of 160",100);
        assert(!AW_ScriptRunning());
        text=calloc(1,65537);
        for(i=0;i<75;i++)strcat(text,"echo serial-never-run\n");
        strcat(text,"if loaded\n");
        assert(!AW_ScriptFromSerial(text,strlen(text),0x1235,why,sizeof(why)));
        assert(!AW_ExecActive() && !contains(console,"serial-never-run"));
    }
#endif
    /* 10. line conditions after a map load (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74) */
    lines_after_loads();
    /* 11. dbg menudelay's held time (DBG-MENUSPEED-75) */
    menudelay_waits();
    /* 12. dbg watchpace's hold (TOOLKIT-LIVE-TEST-VIEW-73) */
    watchpace_holds();
    /* 13. dbg stucktest's hold and its STUCK (DBG-STUCK-TEST-75) */
    stucktest_stops();
    /* 14. a walk held for its fight back and rest (PLAYTHROUGH-HEALTH-CHECK-REST-77) */
    walk_fight_holds();
    puts("executor: batches on frames through the command file, every state, the trace file, the seam");
    return 0;
}
