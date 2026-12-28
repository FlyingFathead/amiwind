/* SPDX-License-Identifier: GPL-2.0-or-later
 * The gameplay recorder's long recording in parts on host frames (RECORDER-150-COMMAND-PARTS-77,
 * RECORDER-CTRL-R-TOGGLES-SNEAK-77; engine/aga/src/aw_recorder.c with the real rules, aw_macro_rules.c, and the real
 * remote console transport, aw_remote.c). The frame order is host.c's (the recorder, the remote poll, the command
 * buffer); the save is the fixture's own (a size it is told, a load that takes frames, or never ends), the console's
 * lines are kept and counted, and the macro files are read back from the game folder.
 *   1. A PART'S ROOM: a save that leaves a part no room (700 KiB) begins no part, at the first part and at the second:
 *      one line, no load, no empty part written, no series of writes or loads over the frames after it, and the
 *      remote command file read as before.
 *   2. A NEXT PART THAT COMES INTO PLAY LATE: the keys and a command file wait while it loads and while the console is
 *      open over the game, then the part begins and keeps the waiting file's commands.
 *   3. A NEXT PART THAT NEVER COMES INTO PLAY: given up after AW_MACRO_ROLL_WAIT seconds of frames, the part before it
 *      made the last, the keys the game's again and the waiting command file read; a load that never ends the same.
 *   4. THE KEYS: F10 is the console's and never the recorder's; F9 (quickload) may be named, and the warning says what
 *      it loses; one key is never both; press and release, armed and disarmed. */
#include "../src/quakedef.h"
#include "../src/aw_remote.h"
#include "../src/aw_macro_rules.h"
#include "../src/aw_exec.h"
#include "../src/aw_script.h"
#include "../src/aw_save.h"
#include "../src/aw_ledger.h"
#include "../src/aw_state.h"
#include "../src/aw_statswin.h"
#include "../src/aw_dbgmark.h"
#include "../src/aw_reset.h"
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

client_static_t cls;client_state_t cl;server_t sv;server_static_t svs;keydest_t key_dest;refdef_t r_refdef;viddef_t vid;
double realtime,host_frametime=.1;int host_framecount;int scr_copyeverything;
char com_gamedir[MAX_OSPATH]="game";
aw_ledger_t aw_ledger;aw_state_t aw_state;unsigned aw_levelled_seed;
int (*aw_recorder_mouse)(int dx,int dy);
char *keybindings[256];
static client_t client;static edict_t player;

/* cvar.c: the settings registered, set by name */
static cvar_t *vars[16];static int nvars;
void Cvar_RegisterVariable(cvar_t *v){assert(nvars<16);vars[nvars++]=v;v->value=(float)atof(v->string);}
static void set_cvar(const char *n,char *value)
{
    int i;
    for(i=0;i<nvars;i++)if(!strcmp(vars[i]->name,n)){vars[i]->string=value;vars[i]->value=(float)atof(value);return;}
    assert(!"no such setting");
}
/* console.c: every print kept */
static char console[1<<20];
void Con_Printf(char *fmt,...)
{
    char msg[2048];va_list a;
    va_start(a,fmt);vsnprintf(msg,sizeof msg,fmt,a);va_end(a);
    assert(strlen(console)+strlen(msg)<sizeof console);strcat(console,msg);
}
static int count_of(const char *text)
{
    int n=0;const char *p=console;
    while((p=strstr(p,text))!=NULL){n++;p+=strlen(text);}
    return n;
}
void Con_ToggleConsole_f(void){key_dest=key_dest==key_console?key_game:key_console;}
/* cmd.c: one command buffer, a line a command; the recorder's own command, echo, the remote's two marks */
static char cbuf[16384];static int cbuf_used;
static xcommand_t recorder_command;
static char *argv_[16],argbuf[1024],args_[1024];static int argc_;
int Cmd_Argc(void){return argc_;}
char *Cmd_Argv(int i){return i>=0 && i<argc_?argv_[i]:"";}
char *Cmd_Args(void){return args_;}
void Cmd_AddCommand(char *name,xcommand_t f){assert(!strcmp(name,"aw_recorder"));recorder_command=f;}
void Cbuf_AddText(char *t){int n=(int)strlen(t);assert(cbuf_used+n<(int)sizeof cbuf);memcpy(cbuf+cbuf_used,t,n+1);cbuf_used+=n;}
void Cbuf_InsertText(char *t)
{
    int n=(int)strlen(t);assert(cbuf_used+n<(int)sizeof cbuf);
    memmove(cbuf+n,cbuf,cbuf_used+1);memcpy(cbuf,t,n);cbuf_used+=n;
}
static char ran[1<<16];   /* the echo lines the buffer ran, one a line */
static void tokenize(const char *line)
{
    char *p=argbuf;const char *q=line;
    while(*q==' ')q++;
    while(*q && *q!=' ')q++;
    while(*q==' ')q++;
    snprintf(args_,sizeof args_,"%s",q);snprintf(argbuf,sizeof argbuf,"%s",line);argc_=0;
    while(*p && argc_<16){
        while(*p==' ')*p++=0;
        if(!*p)break;
        if(*p=='"'){argv_[argc_++]=++p;while(*p && *p!='"')p++;if(*p)*p++=0;}
        else{argv_[argc_++]=p;while(*p && *p!=' ')p++;}
    }
}
static void run_cbuf(void)
{
    char line[1024];int n;char *e;
    while(cbuf_used){
        e=strchr(cbuf,'\n');n=e?(int)(e-cbuf):cbuf_used;
        assert(n<(int)sizeof line);memcpy(line,cbuf,n);line[n]=0;
        memmove(cbuf,cbuf+n+(e?1:0),cbuf_used-n-(e?1:0)+1);cbuf_used-=n+(e?1:0);
        tokenize(line);
        if(!argc_)continue;
        if(!strcmp(argv_[0],"aw_recorder")){recorder_command();continue;}
        if(!strcmp(argv_[0],"echo")){assert(strlen(ran)+strlen(args_)+2<sizeof ran);strcat(ran,args_);strcat(ran,"\n");continue;}
        if(!strcmp(argv_[0],"aw_remote_asked"))continue;
        assert(!"a command the fixture does not know");
    }
}
static void command(const char *text){Cbuf_AddText((char *)text);Cbuf_AddText("\n");run_cbuf();}
/* keys.c: the names of the keys a setting may give */
int Key_StringToKeynum(char *s)
{
    if(!s || !s[0])return -1;
    if(!s[1])return (unsigned char)s[0];
    if((s[0]=='F' || s[0]=='f') && atoi(s+1)>=1 && atoi(s+1)<=12)return K_F1+atoi(s+1)-1;
    return -1;
}
char *Key_KeynumToString(int k)
{
    static char names[12][4];static char one[2];
    if(k>=K_F1 && k<=K_F12){snprintf(names[k-K_F1],4,"F%d",k-K_F1+1);return names[k-K_F1];}
    one[0]=(char)k;one[1]=0;return one;
}
static int clears;
void Key_ClearStates(void){clears++;}
void IN_AWClearButtons(void){}
int Q_strncasecmp(char *a,char *b,int n){return strncasecmp(a,b,n);}
float anglemod(float a){while(a>=360)a-=360;while(a<0)a+=360;return a;}
void Draw_Fill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void Draw_String(int x,int y,char *s){(void)x;(void)y;(void)s;}

/* aw_save.c: the save the fixture is told to make (its size), and its load: LOAD_FRAMES frames before play, or never */
static int save_size=2000,encodes,loads,load_left,load_frames=2,load_never;
unsigned char *AW_SaveEncodeNow(int *size,uint32_t *profile,uint32_t *sequence)
{
    unsigned char *s=(unsigned char *)malloc((size_t)save_size);
    assert(s);memset(s,7,(size_t)save_size);
    encodes++;*size=save_size;*profile=1;*sequence=(uint32_t)encodes;return s;
}
int AW_SaveLoadBytes(const unsigned char *raw,int size,uint32_t profile,uint32_t sequence)
{
    (void)raw;(void)size;(void)profile;(void)sequence;loads++;load_left=load_frames;return 1;
}
int AW_SaveLoadPending(void){return load_left>0 || load_never;}
int AW_SaveMapGame(const char *map){(void)map;return 1;}
int AW_LoadingScreen(void){return 0;}
/* the world, the clock, the seeds, the stats (none of them read here) */
int AW_WorldToSource(const char *n,const float *l,float *g){(void)n;g[0]=l[0];g[1]=l[1];g[2]=l[2];return 1;}
const char *AW_SceneName(void){return "seyda";}
int AW_SceneDebugRecall(const float *g,const char *m,const float *p,float y,float pi,const char *h)
{(void)g;(void)m;(void)p;(void)y;(void)pi;(void)h;return 0;}
int AW_DbgMarkPlace(struct edict_s *p,aw_dbgmark_t *m){(void)p;(void)m;return 0;}
int AW_ClockReady(void){return 0;}
void AW_ClockDate(int *y,int *mo,int *d,int *h,int *mi){*y=427;*mo=8;*d=16;*h=10;*mi=0;}
int AW_ClockEnsure(void){return 0;}
void AW_AnimPickServerReset(void){}
void AW_CombatRecorderSeed(unsigned long s){(void)s;}
void AW_MwvmSeed(unsigned long s){(void)s;}
void AW_MwvmStartSeed(unsigned long s){(void)s;}
int AW_ResetRegister(const char *n,aw_reset_fn r,aw_reset_digest_fn d){(void)n;(void)r;(void)d;return 1;}
unsigned long AW_ResetHash(unsigned long seed,const void *b,unsigned long n){(void)b;(void)n;return seed;}
int AW_StatsSheet(aw_stats_sheet_t *out){(void)out;return 0;}
const char *AW_StatsSkillName(int i){(void)i;return "skill";}
const char *AW_StatsAttributeName(int i){(void)i;return "attribute";}
int AW_StandingCrime(void){return 0;}
/* the script and the executor: none runs here (a macro's run is the executor fixture's) */
int AW_ScriptRunning(void){return 0;}
void AW_ScriptStop(void){}
int AW_ScriptFindFile(const char *n,char *p,int s){(void)n;(void)p;(void)s;return 0;}
int AW_ScriptGoOn(const char *n){(void)n;return AW_SCRIPT_GOON_NONE;}
const char *AW_ScriptGoOnWhy(int c){(void)c;return "";}
int AW_ExecActive(void){return 0;}
int AW_ExecFromFile(const char *text,int over){(void)text;(void)over;return 0;}
int AW_ExecConditionLook(const aw_exec_batch_t *b,int i,char *why,int size){(void)b;(void)i;(void)why;(void)size;return 0;}
void AW_ExecBatchInit(aw_exec_batch_t *b,const char *id,const char *source){(void)b;(void)id;(void)source;}
int AW_ExecAddStep(aw_exec_batch_t *b,const char *line,char *why,int size){(void)b;(void)line;(void)why;(void)size;return 0;}
void AW_ScriptCommand(const char *line){(void)line;}
/* what aw_remote.c's state file reads: the windows, the day, the counters, the load trace */
int AW_DialWindowActive(void){return 0;}int AW_LevelupBoxActive(void){return 0;}int AW_SaveMenuActive(void){return 0;}
int AW_CharacterActive(void){return 0;}int AW_ReaderActive(void){return 0;}int AW_MsgBoxActive(void){return 0;}
int AW_ListBoxActive(void){return 0;}
const char *AW_WaitWindowName(void){return "";}
int aw_loadtrace_on;
unsigned long AW_LoadTraceBegin(int op,const void *f,const char *n,long b){(void)op;(void)f;(void)n;(void)b;return 0;}
void AW_LoadTraceEnd(unsigned long s,long r,const void *f){(void)s;(void)r;(void)f;}
int AW_DayNightFrozen(void){return 0;}int AW_GuardTorchNight(void){return 0;}int R_SkyExterior(void){return 1;}
int AW_LampLitCount(void){return 0;}
int r_daylight=200;int aw_efrags_bad;int aw_net_dropped,cl_parse_dropped,aw_scene_errors_forced,aw_scene_errors;

/* the game in play: a map, the client signed on, the player, the game's keys */
static void in_play(void)
{
    sv.active=true;strcpy(sv.name,"seyda");cls.state=ca_connected;cls.signon=SIGNONS;
    svs.clients=&client;client.edict=&player;key_dest=key_game;load_left=0;load_never=0;load_frames=2;save_size=2000;
}
/* one host frame (host.c _Host_Frame): the recorder, the remote poll, the command buffer */
static void frame(void)
{
    realtime+=0.1;host_frametime=0.1;host_framecount++;
    AW_RecorderFrame();
    AW_RemotePoll();
    run_cbuf();
    if(load_left>0)load_left--;
}
static int exists(const char *path){FILE *f=fopen(path,"rb");if(f)fclose(f);return f!=NULL;}
static int file_has(const char *path,const char *text)
{
    static char body[1<<20];FILE *f=fopen(path,"rb");size_t n;
    if(!f)return 0;
    n=fread(body,1,sizeof body-1,f);fclose(f);body[n]=0;
    return strstr(body,text)!=NULL;
}
static void queue(const char *text)
{
    FILE *f=fopen("rc/cmd.txt","wb");assert(f);fputs(text,f);fclose(f);
}
static int queued(void){return exists("rc/cmd.txt");}
static int has_run(const char *line){char want[256];snprintf(want,sizeof want,"%s\n",line);return strstr(ran,want)!=NULL;}
/* 150 console commands from a command file: the part full at the next frame */
static void fill_part(const char *tag)
{
    static char text[8192];int i,n=0;
    for(i=0;i<AW_MACRO_STEPS_MAX;i++)n+=snprintf(text+n,sizeof text-n,"echo %s-%03d\n",tag,i);
    queue(text);
}
/* frames until the recorder records (its part's frame 0 passed), at most N */
static void until_recording(int n)
{
    int before=count_of("Recorder: recording from frame 0");
    while(n-- > 0 && count_of("Recorder: recording from frame 0")==before)frame();
    assert(count_of("Recorder: recording from frame 0")==before+1);
}

/* 1. A PART'S ROOM */
static void room(void)
{
    int i;
    /* at the first part: one line, no load, nothing written; the command file read as before */
    in_play();save_size=716800;encodes=loads=0;
    command("aw_recorder macro routes/big");
    command("aw_recorder start");
    assert(encodes==1 && loads==0 && !AW_RecorderActive() && !AW_RecorderWaits());
    assert(count_of("Recorder: macro routes/big not recorded: the game's save is 716800 bytes")==1);
    queue("echo after-big\n");
    for(i=0;i<50;i++)frame();
    assert(encodes==1 && loads==0 && !AW_RecorderActive());
    assert(!exists("game/awdbg/routes/big.awdbg") && !exists("game/awdbg/routes/big.awr"));
    assert(!queued() && has_run("after-big"));
    /* the record key again: one more try and one more line, never a series */
    assert(AW_RecorderKey(K_F7,1)==1 && AW_RecorderKey(K_F7,0)==1);
    for(i=0;i<20;i++)frame();
    assert(encodes==2 && loads==0 && count_of("Recorder: macro routes/big not recorded")==2);
    assert(AW_RecorderKey('w',1)==0 && AW_RecorderKey('w',0)==0);   /* the game's keys */
    command("aw_recorder off");

    /* at the second part: part 1 is the last, the 700 KiB part never begins */
    in_play();encodes=loads=0;
    command("aw_recorder macro routes/two");
    command("aw_recorder start");
    assert(encodes==1 && loads==1 && AW_RecorderActive());
    until_recording(10);
    save_size=716800;
    fill_part("two");
    for(i=0;i<30 && AW_RecorderActive();i++)frame();
    assert(!AW_RecorderActive() && !AW_RecorderWaits());
    assert(encodes==2 && loads==1);
    assert(count_of("Recorder: part 2 cannot begin: the game's save is 716800 bytes")==1);
    assert(exists("game/awdbg/routes/two.awdbg") && exists("game/awdbg/routes/two.awr"));
    assert(file_has("game/awdbg/routes/two.awdbg","echo two-149") && !file_has("game/awdbg/routes/two.awdbg","dbg recorder next"));
    assert(!exists("game/awdbg/routes/two-002.awdbg") && !exists("game/awdbg/routes/two-002.awr"));
    queue("echo after-two\n");
    for(i=0;i<50;i++)frame();
    assert(encodes==2 && loads==1 && count_of("Recorder: macro routes/two") && !exists("game/awdbg/routes/two-002.awdbg"));
    assert(count_of("Recorder: part 1 of the recording routes/two saved")==0);   /* a recording in one part */
    assert(!queued() && has_run("after-two"));
    command("aw_recorder off");
    printf("recorder: a save that leaves a part no room begins no part (the first and the second), once\n");
}

/* 2. A NEXT PART THAT COMES INTO PLAY LATE: the keys and the command file wait, then the part keeps the file */
static void late(void)
{
    int i;
    in_play();encodes=loads=0;
    command("aw_recorder macro routes/slow");
    command("aw_recorder start");
    until_recording(10);
    load_frames=5;
    fill_part("slow");
    for(i=0;i<10 && !AW_RecorderWaits();i++)frame();
    assert(AW_RecorderWaits() && loads==2);
    queue("echo queued-slow\n");
    key_dest=key_console;   /* the console over the game: not in play */
    for(i=0;i<40;i++){
        frame();
        assert(AW_RecorderWaits() && queued());               /* the file waits, unread */
        assert(AW_RecorderKey('w',1)==1 && AW_RecorderKey('w',0)==1);   /* no key until its frame 0 */
    }
    key_dest=key_game;
    until_recording(5);
    assert(count_of("Recorder: part 2 of the recording routes/slow records as routes/slow-002")==1);
    for(i=0;i<10 && queued();i++)frame();
    assert(!queued() && has_run("queued-slow"));
    for(i=0;i<3;i++)frame();
    command("aw_recorder stop");
    assert(!AW_RecorderActive());
    assert(file_has("game/awdbg/routes/slow.awdbg","dbg recorder next routes/slow routes/slow-002"));
    assert(file_has("game/awdbg/routes/slow-002.awdbg","echo queued-slow"));
    assert(!file_has("game/awdbg/routes/slow.awdbg","echo queued-slow"));
    assert(count_of("did not begin")==0);
    command("aw_recorder off");
    printf("recorder: a next part 4 s late begins, and keeps the command file that waited for it\n");
}

/* 3. A NEXT PART THAT NEVER COMES INTO PLAY */
static void never(int load)
{
    int i,waited=0;const char *name=load?"routes/noload":"routes/never";char path[96],line[300];
    in_play();encodes=loads=0;
    snprintf(line,sizeof line,"aw_recorder macro %s",name);command(line);
    command("aw_recorder start");
    until_recording(10);
    fill_part(name+7);
    for(i=0;i<10 && !AW_RecorderWaits();i++)frame();
    assert(AW_RecorderWaits() && loads==2);
    if(load)load_never=1;else key_dest=key_console;
    queue("echo stop-file\n");
    while(AW_RecorderWaits() && waited<1000){
        assert(queued() && AW_RecorderKey('w',1)==1 && AW_RecorderKey('w',0)==1);
        frame();waited++;
    }
    /* given up after its seconds of frames (0.1 s each here), not before */
    assert(!AW_RecorderWaits() && !AW_RecorderActive());
    assert(waited>=(int)(AW_MACRO_ROLL_WAIT/0.1)-2 && waited<=(int)(AW_MACRO_ROLL_WAIT/0.1)+2);
    snprintf(line,sizeof line,"Recorder: part 2 of %s did not begin: it was not in play within 30 s of frames of its "
             "save's load (%s); the recording ends with part 1, %s.\n",name,
             load?"its save's load did not reach play":"a window or the console stayed open over the game",name);
    assert(count_of(line)==1);
    snprintf(path,sizeof path,"game/awdbg/%s.awdbg",name);
    assert(!file_has(path,"dbg recorder next") && file_has(path,", its last."));
    snprintf(path,sizeof path,"game/awdbg/%s-002.awdbg",name);assert(!exists(path));
    snprintf(path,sizeof path,"game/awdbg/%s-002.awr",name);assert(!exists(path));
    /* the keys are the game's again, and the waiting file is read at the next poll */
    assert(AW_RecorderKey('w',1)==0 && AW_RecorderKey('w',0)==0);
    for(i=0;i<10 && queued();i++)frame();
    assert(!queued() && has_run("stop-file"));
    for(i=0;i<50;i++)frame();
    assert(encodes==2 && loads==2 && count_of(line)==1);
    load_never=0;key_dest=key_game;
    command("aw_recorder off");
    printf("recorder: a next part never in play (%s) is given up after %d frames\n",load?"its load":"the console",waited);
}

/* 4. THE KEYS */
static void keys(void)
{
    int before;
    in_play();encodes=loads=0;
    keybindings[K_F9]="aw_quickload";keybindings[K_F10]="toggleconsole";
    /* F9 named: disarmed it is the game's, press and release */
    set_cvar("aw_recorder_key","F9");
    command("aw_recorder off");
    assert(AW_RecorderKey(K_F9,1)==0 && AW_RecorderKey(K_F9,0)==0);
    /* armed: said once what it loses; F9 starts and stops, F7 is the game's */
    command("aw_recorder on");
    assert(count_of("Recorder: F9 (aw_recorder_key) is also bound to \"aw_quickload\"; while the recorder is armed it "
                    "is the recorder's, and \"aw_quickload\" does not run from it.")==1);
    assert(AW_RecorderKey(K_F7,1)==0 && AW_RecorderKey(K_F7,0)==0);
    assert(AW_RecorderKey(K_F9,1)==1 && AW_RecorderActive() && AW_RecorderKey(K_F9,0)==1);
    until_recording(10);
    assert(AW_RecorderKey(K_F9,1)==1 && !AW_RecorderActive() && AW_RecorderKey(K_F9,0)==1);
    command("aw_recorder status");
    assert(count_of("is also bound to \"aw_quickload\"")==1);   /* once a value */
    /* F10 named: refused, F7 used; F10 stays the console's, armed and not */
    command("aw_recorder off");
    set_cvar("aw_recorder_key","F10");
    assert(AW_RecorderKey(K_F10,1)==0 && AW_RecorderKey(K_F10,0)==0);
    command("aw_recorder on");
    assert(count_of("Recorder: aw_recorder_key \"F10\" is not a key the recorder can take (a function key is, but F10, "
                    "the console's key; not a key that types, Enter, Tab, Escape, Backspace, Shift, Ctrl or Alt); F7 is "
                    "used.")==1);
    assert(AW_RecorderKey(K_F10,1)==0 && AW_RecorderKey(K_F10,0)==0 && !AW_RecorderActive());
    assert(AW_RecorderKey(K_F7,1)==1 && AW_RecorderActive() && AW_RecorderKey(K_F7,0)==1);
    until_recording(10);
    assert(AW_RecorderKey(K_F10,1)==0 && AW_RecorderKey(K_F10,0)==0 && AW_RecorderActive());   /* recording: too */
    assert(AW_RecorderKey(K_F7,1)==1 && !AW_RecorderActive() && AW_RecorderKey(K_F7,0)==1);
    /* one key for both: the record key keeps it, F3 marks */
    command("aw_recorder off");
    set_cvar("aw_recorder_key","F7");set_cvar("aw_recorder_mark_key","F7");
    command("aw_recorder on");
    assert(count_of("Recorder: aw_recorder_mark_key \"F7\" names the record key (aw_recorder_key); one key is never "
                    "both: F3 marks the segments.")==1);
    assert(AW_RecorderKey(K_F7,1)==1 && AW_RecorderKey(K_F7,0)==1);
    until_recording(10);
    frame();
    before=count_of("Recorder: segment 1 begins");
    assert(AW_RecorderKey(K_F3,1)==1 && AW_RecorderKey(K_F3,0)==1 && count_of("Recorder: segment 1 begins")==before+1);
    assert(AW_RecorderKey(K_F7,1)==1 && !AW_RecorderActive() && AW_RecorderKey(K_F7,0)==1);
    /* F9 as the mark key: the game's while armed, the recorder's while a recording runs, said once */
    command("aw_recorder off");
    set_cvar("aw_recorder_mark_key","F9");
    command("aw_recorder on");
    assert(count_of("Recorder: F9 (aw_recorder_mark_key) is also bound to \"aw_quickload\"; while a recording runs it "
                    "is the recorder's")==1);
    assert(AW_RecorderKey(K_F9,1)==0 && AW_RecorderKey(K_F9,0)==0);
    command("aw_recorder off");
    set_cvar("aw_recorder_mark_key","F3");
    assert(AW_RecorderKey(K_F9,1)==0 && AW_RecorderKey(K_F7,1)==0 && AW_RecorderKey(K_F7,0)==0);   /* disarmed */
    printf("recorder: F10 the console's, F9 named with its warning, one key never both\n");
}

int main(void)
{
    mkdir("game",0777);mkdir("rc",0777);
    AW_RecorderInit();AW_RemoteInit();
    set_cvar("aw_remote","1");set_cvar("aw_remote_dir","rc/");set_cvar("aw_remote_period","0.1");
    room();late();never(0);never(1);keys();
    printf("recorder: every check passed\n");
    return 0;
}
