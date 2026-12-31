/* SPDX-License-Identifier: GPL-2.0-or-later
 * The serial debug link touches nothing until it is asked (SERIAL-LINK-IN-DEFAULT-BUILD-77): the link compiled into
 * the default engine, counted by a counter of its own. tests/test_aw_serial_quiet.py builds a copy of aw_remote.c
 * whose adapter is wrapped by tests/aga_serial_count.h: every allocation, free, file call, exit-list entry, command,
 * console print, variable write and memory query written in the link's own code (aw_serial_amiga.h and the headers
 * it includes) is recorded here with the file it is written in, before it is made; serial.device's calls are recorded
 * by the device of tests/aga_serial_cancel_test.c; and every console print is followed by console.c's calls of the
 * link (the model below: AW_SerialFull and AW_SerialLog as console.c calls them), with the link's memory compared
 * before and after, so a print the link captured is recorded too. The counter reads none of the link's own state.
 * The rest is tests/aga_serial_cancel_test.c and tests/aga_exec_test.c: the real remote console, executor and script
 * reader on simulated frames, the command buffer and host.c's frame order, a scripted serial.device.
 * The start-up chain: quake.rc as the builder writes it (passed by the test), its exec lines reading files written here
 * (cmd.c Cmd_Exec_f: the file's text in front of the buffer), a variable's name as a command line (cvar.c
 * Cvar_Command), aw_startup as aw_movie.c's AW_MovieStartup begins (AW_SerialStartupDone, then a test drive's
 * test.cfg). A demo: cl_demo.c itself, linked beside the fixture, played with playdemo and timedemo, read after the
 * command buffer as host.c's frame reads the client (the demo model below). One case a run, by its name (CASES in
 * tests/test_aw_serial_quiet.py). The exit list's first entry is this fixture's: it runs last, after the link's own,
 * and checks what the run ended with. */
static void console_hook(const char *msg);
#define AGA_CONSOLE_HOOK(msg) console_hook(msg)
static void client_read(void);
#define AGA_CLIENT_HOOK() client_read()
#define AGA_SERIAL_CANCEL_NO_MAIN
#include "aga_serial_cancel_test.c"
/* weak: the same fixture also runs on an engine without the start-up rule (a comparison only) */
void AW_SerialStartupDone(void) __attribute__((weak));

/* THE COUNTER: kind:name, and the file the call is written in */
#define EVENTS 65536
static struct{const char *kind,*name,*file;}events[EVENTS];
static int nevents;
static int link_written(const char *file)
{
    static const char *const own[]={"aw_serial_amiga.h","aw_serial_wire.h","aw_serial_poll.h","aw_serial_files.h",
                                    "aw_serial_meter.h"};
    const char *base=strrchr(file,'/');int i;
    base=base?base+1:file;
    for(i=0;i<(int)(sizeof own/sizeof *own);i++)if(!strcmp(base,own[i]))return 1;
    return 0;
}
static void record(const char *file,const char *kind,const char *name)
{
    /* only the link's own files, the device, console.c's model and this fixture's marks are ever recorded */
    assert(link_written(file) || !strcmp(file,"serial.device") || !strcmp(file,"console.c") || !strcmp(file,"fixture"));
    assert(nevents<EVENTS);
    events[nevents].file=file;events[nevents].kind=kind;events[nevents].name=name;nevents++;
}
int aga_link_call(const char *file,const char *kind,const char *name){record(file,kind,name);return 0;}
/* the link's memory: each block it was handed, until it frees it or hands it over */
#define BLOCKS 32
static struct{unsigned char *p;size_t n;}blocks[BLOCKS];
void *aga_link_block(const char *file,const char *name,void *p,size_t n)
{
    int i;
    record(file,"alloc",name);
    if(!p)return p;
    for(i=0;i<BLOCKS && blocks[i].p;i++);
    assert(i<BLOCKS);
    blocks[i].p=p;blocks[i].n=n;
    return p;
}
static int forget(void *p)
{
    int i;
    for(i=0;i<BLOCKS;i++)if(p && blocks[i].p==p){blocks[i].p=NULL;blocks[i].n=0;return 1;}
    return 0;
}
void aga_link_free(const char *file,void *p){record(file,"free",!p?"null":forget(p)?"block":"foreign");}
void aga_link_given(const char *file,const char *name,void *p){record(file,"command",name);forget(p);}
static int live_blocks(void){int i,k=0;for(i=0;i<BLOCKS;i++)k+=blocks[i].p!=NULL;return k;}
static unsigned long link_memory(void)   /* FNV-1a over every block the link holds */
{
    unsigned long h=2166136261UL;int i;size_t k;
    for(i=0;i<BLOCKS;i++)for(k=0;k<blocks[i].n;k++)h=((h^blocks[i].p[k])*16777619UL)&0xffffffffUL;
    return h;
}
static void device_seen(const char *call){record("serial.device","device",call);}
static void mark(const char *what){record("fixture","mark",what);}

/* THE DEMO MODEL: cl_demo.c is the game's own (its playdemo and timedemo, its reads, its end); around it the engine
 * parts it calls, as they behave for it: cl_main.c CL_Disconnect (a playback ends, the local game is left, signon 0),
 * common.c's path and file calls, the network message buffer; and, after the command buffer, host.c's client read in a
 * connected frame: cl_main.c CL_ReadFromServer's loop, every message the client gets until there is none or the
 * connection is gone, each parsed as cl_parse.c parses a stuffed text (svc_stufftext: into the command buffer). Before
 * the full signon the client reads every message it has, so a demo is read to its end in the frame it started. A demo
 * file is cl_demo.c's: the track line, then messages (length, view angles, text), then its end. */
cmd_source_t cmd_source=src_command;
static byte message_data[8192];
sizebuf_t net_message={0,0,message_data,sizeof message_data,0};
static int same_long(int l){return l;}
static float same_float(float f){return f;}
int (*LittleLong)(int l)=same_long;
float (*LittleFloat)(float l)=same_float;
int Loop_Grow(int receive,int message){(void)receive;(void)message;return 0;}
int NET_GetMessage(struct qsocket_s *sock){(void)sock;return 0;}   /* no network message in these runs */
int COM_FOpenFile(char *filename,FILE **file){*file=fopen(filename,"rb");return *file?0:-1;}
void COM_DefaultExtension(char *path,char *extension){if(!strchr(path,'.'))strcat(path,extension);}
qboolean COM_FormatPath(char *out,int size,const char *format,...)
{
    va_list a;int n;
    va_start(a,format);n=vsnprintf(out,(size_t)size,format,a);va_end(a);
    return n>=0 && n<size;
}
void CL_Disconnect(void)
{
    mark("CL_Disconnect");
    if(cls.demoplayback)CL_StopPlayback();
    else if(cls.state==ca_connected){cls.state=ca_disconnected;cls.netcon=NULL;sv.active=0;}
    cls.demoplayback=cls.timedemo=false;cls.signon=0;
}
void CL_ParseServerMessage(void)
{
    static char text[sizeof message_data+1];
    mark("demo message");
    memcpy(text,message_data,(size_t)net_message.cursize);text[net_message.cursize]=0;
    Cbuf_AddText(text);
}
static int client_reads;   /* the cases that play a demo through cl_demo.c */
static void client_read(void)
{
    int playing=cls.demoplayback,ret;
    if(!client_reads || cls.state!=ca_connected)return;
    cl.oldtime=cl.time;cl.time+=host_frametime;
    do{ret=CL_GetMessage();if(!ret)break;CL_ParseServerMessage();}while(ret && cls.state==ca_connected);
    if(playing && !cls.demoplayback)mark("demo end");
}
static void write_demo(const char *name,const char *stuffed)   /* one message of stuffed text */
{
    FILE *f=fopen(name,"wb");int size=(int)strlen(stuffed);float angles[3]={0,0,0};
    assert(f);
    fputs("-1\n",f);fwrite(&size,4,1,f);fwrite(angles,4,3,f);fwrite(stuffed,1,(size_t)size,f);
    fclose(f);
}

/* console.c Con_Printf's calls of the link: with the stream off and nothing asked (Con_StreamWanted 0) the message is
 * formatted for the link only when AW_SerialFull says so, then AW_SerialLog; otherwise AW_SerialLog (the silent reply
 * and the printed line alike). A print that changed the link's memory is a capture. */
static int stream_off;
static void console_hook(const char *msg)
{
    unsigned long before=link_memory();
    if(stream_off){if(AW_SerialFull())AW_SerialLog(msg);}
    else AW_SerialLog(msg);
    if(link_memory()!=before)record("console.c","capture","Con_Printf");
}

static char seen_text[1<<20];
static const char *since(int from)   /* the events from FROM on, one "kind:name" a line */
{
    int i;size_t at=0;
    seen_text[0]=0;
    for(i=from;i<nevents;i++){
        int n=snprintf(seen_text+at,sizeof seen_text-at,"%s:%s\n",events[i].kind,events[i].name);
        if(n<0 || (size_t)n>=sizeof seen_text-at)break;
        at+=(size_t)n;
    }
    return seen_text;
}
/* the events from FROM on are exactly the lists given (NULL-ended), in order; with PREFIX, they begin with them */
static void expect_as(int prefix,int from,const char *const *a,const char *const *b,const char *const *c)
{
    static char want[8192];const char *const *l[3];int i,k;
    l[0]=a;l[1]=b;l[2]=c;want[0]=0;
    for(k=0;k<3;k++)for(i=0;l[k] && l[k][i];i++){strcat(want,l[k][i]);strcat(want,"\n");}
    since(from);
    if(prefix?strncmp(seen_text,want,strlen(want)):strcmp(seen_text,want)){
        fprintf(stderr,"the link's calls, expected:\n%sseen:\n%s",want,seen_text);
        assert(!"the link's calls are not the expected ones");
    }
}
static void expect(int from,const char *const *a,const char *const *b,const char *const *c){expect_as(0,from,a,b,c);}
/* the events from FROM on end with the lists given, in order: what a frame did after its poll */
static void expect_tail(int from,const char *const *a,const char *const *b,const char *const *c)
{
    static char want[8192];const char *const *l[3];int i,k;size_t n,w;
    l[0]=a;l[1]=b;l[2]=c;want[0]=0;
    for(k=0;k<3;k++)for(i=0;l[k] && l[k][i];i++){strcat(want,l[k][i]);strcat(want,"\n");}
    since(from);n=strlen(seen_text);w=strlen(want);
    if(n<w || strcmp(seen_text+n-w,want) || (n>w && seen_text[n-w-1]!='\n')){
        fprintf(stderr,"the link's calls, expected to end with:\n%sseen:\n%s",want,seen_text);
        assert(!"the link's calls do not end with the expected ones");
    }
}
/* N frames, and not one call of the link in them */
static void quiet(int n)
{
    int from=nevents;
    while(n-->0)frame(FRAME);
    if(nevents!=from){fprintf(stderr,"seen while it must be quiet:\n%s",since(from));assert(!"a call of the link while it must be quiet");}
}
static void nothing_since(int from,const char *what)
{
    if(nevents!=from){fprintf(stderr,"%s:\n%s",what,since(from));assert(!"a call of the link while it must be quiet");}
}
static int count_kind(int from,const char *kind,const char *name)
{
    int i,k=0;
    for(i=from;i<nevents;i++)if(!strcmp(events[i].kind,kind) && (!name || !strcmp(events[i].name,name)))k++;
    return k;
}

static const char *const OPEN_FIRST[]={"alloc:AW_TryCalloc","device:CreateMsgPort","device:CreateIORequest",
    "device:OpenDevice","device:DoIO","exit:atexit","print:Con_Printf","capture:Con_Printf","device:SendIO",
    "device:CheckIO","device:WaitIO","device:SendIO",NULL};
static const char *const OPEN_AGAIN[]={"alloc:AW_TryCalloc","device:CreateMsgPort","device:CreateIORequest",
    "device:OpenDevice","device:DoIO","print:Con_Printf","capture:Con_Printf","device:SendIO",
    "device:CheckIO","device:WaitIO","device:SendIO",NULL};
static const char *const CLOSE_IDLE[]={"device:CheckIO","device:WaitIO","device:CloseDevice","device:DeleteIORequest",
    "device:DeleteMsgPort","free:null","free:block",NULL};
static const char *const CLOSE_AFTER_ERROR[]={"device:CloseDevice","device:DeleteIORequest","device:DeleteMsgPort",
    "free:null","free:block",NULL};
static const char *const CANCEL[]={"command:AW_ExecCancel",NULL};
static const char *const TOLD[]={"print:Con_Printf",NULL};
static const char *const RESET[]={"print:Con_Printf","cvar:Cvar_Set",NULL};   /* AW_SerialStartupDone: its line, level 0 */
static int opened_once;

/* the start-up chain's commands */
static int startup_ran;
static void startup_command(void)   /* aw_startup: aw_movie.c AW_MovieStartup's start, then a test drive's test.cfg */
{
    FILE *f;
    if(AW_SerialStartupDone)AW_SerialStartupDone();
    startup_ran=1;
    if((f=fopen("test.cfg","rb"))){fclose(f);Cbuf_InsertText("exec test.cfg\n");}   /* aw_testbox.c AW_TestBootExec */
}
static void exec_command(void)   /* cmd.c Cmd_Exec_f */
{
    static char text[8192];FILE *f=fopen(Cmd_Argv(1),"rb");size_t n;
    if(!f){Con_Printf("couldn't exec %s\n",Cmd_Argv(1));return;}
    n=fread(text,1,sizeof text-2,f);fclose(f);
    text[n]=0;if(n && text[n-1]!='\n')strcat(text,"\n");
    Con_Printf("execing %s\n",Cmd_Argv(1));
    Cbuf_InsertText(text);
}
static void set_from_line(const char *name,char *value,int size)   /* cvar.c Cvar_Command */
{
    cvar_t *v=Cvar_FindVar((char *)name);
    assert(v);
    if(Cmd_Argc()<2){Con_Printf("\"%s\" is \"%s\"\n",name,v->string);return;}
    snprintf(value,size,"%s",Cmd_Argv(1));Cvar_Set((char *)name,value);
}
static void level_command(void){static char value[32];set_from_line("aw_serial_debug",value,sizeof value);}
static void remote_log_command(void){static char value[32];set_from_line("aw_remote_log",value,sizeof value);}
static qsocket_t network_socket;
static void disconnect_command(void){mark("disconnect");cls.state=ca_disconnected;cls.netcon=NULL;sv.active=0;}

/* host.c Host_Init: quake.rc into the buffer; it runs in the first frames, its waits included */
static void boot(const char *rc)
{
    int i;
    write_text("quake.rc",rc);
    Cbuf_InsertText("exec quake.rc\n");
    for(i=0;i<40 && !startup_ran;i++)frame(FRAME);
    assert(startup_ran);
}
static void local_game(void){sv.active=1;cls.state=ca_connected;cls.netcon=NULL;svs.maxclients=1;arena=duel=0;}
/* the console sets LEVEL: the line runs after this frame's poll, so the link opens at the next frame, not before */
static void console_level(const char *level)
{
    char line[64];int from=nevents,was=dev!=NULL;
    snprintf(line,sizeof line,"aw_serial_debug %s",level);
    type_line(line);frame(FRAME);
    if(!was)nothing_since(from,"the frame the level was typed in");   /* closed: not one call */
    assert((dev!=NULL)==was && !count_kind(from,"device","OpenDevice") && !count_kind(from,"device","CloseDevice"));
}
static void opens(void)   /* this frame opens the link, exactly so: its memory before the port */
{
    int from=nevents;
    frame(FRAME);
    expect(from,opened_once?OPEN_AGAIN:OPEN_FIRST,NULL,NULL);
    assert(dev && dev_open && live_blocks()==1);
    opened_once=1;next_seq=1;in_at=in_len;out_seen=out_len;
}
static void open_at(const char *level){console_level(level);opens();}
static void closes(const char *const *how,const char *const *then)   /* this frame closes it, exactly so */
{
    int from=nevents;
    frame(FRAME);
    expect(from,how,then,NULL);
    assert(!dev && !dev_open && !live_blocks());
}
static void rearm(const char *level){console_level("0");open_at(level);}
static char request(char op,const char *data,int n,char *text,int size)   /* one request, its reply's op */
{
    unsigned long seq=next_seq;
    send_request(op,data,n);
    return reply(seq,text,size);
}
static void write_config(void)   /* host.c Host_WriteConfiguration: the archived variables (cvar.c Cvar_WriteVariables) */
{
    FILE *f=fopen("config.cfg","wb");int i;
    assert(f);
    for(i=0;i<nvars;i++)if(vars[i]->archive)fprintf(f,"%s \"%s\"\n",vars[i]->name,vars[i]->string);
    fclose(f);
    assert(!contains(read_file("config.cfg"),"aw_serial_debug"));   /* the level is not kept */
}

/* LEVEL 0 TOUCHES NOTHING: start-up through quake.rc and its files, 400 frames, 2,000 console prints with the stream
 * and the remote log on and off, the configuration written and read again, a load, a practice fight, a cable duel, a dedicated server,
 * the remote console with its own file traffic, a listen server, a network game and a demo: not one call of the
 * link, and none at shutdown. */
static void level0_quiet(const char *rc)
{
    int i,from;
    write_text("default.cfg","bind x \"echo x\"\naw_remote_log 1\n");
    write_text("autoexec.cfg","echo autoexec ran\n");
    write_config();
    boot(rc);
    assert(contains(console,"autoexec ran") && !contains(console,"from a start-up file not used"));
    nothing_since(0,"start-up");
    quiet(400);
    for(i=0;i<2000;i++){
        if(!(i%100))Cvar_Set("aw_remote_log",(i/100)%2?"0":"1");
        stream_off=i&1;
        Con_Printf("console line %d\n",i);
        if(!(i%250))quiet(1);
    }
    stream_off=0;Cvar_Set("aw_remote_log","1");
    type_line("echo typed line");quiet(2);
    write_config();type_line("exec config.cfg");type_line("exec autoexec.cfg");quiet(4);
    type_line("tp seyda");quiet(8);assert(sv.active);   /* a load: the map comes back over three frames */
    arena=1;quiet(40);duel=1;quiet(40);arena=duel=0;quiet(2);
    cls.state=ca_dedicated;quiet(8);cls.state=ca_connected;quiet(2);
    from=nevents;
    Cvar_Set("aw_remote_dir",DIR);Cvar_Set("aw_remote","1");send_file("echo remote line\n");
    run_until_text("remote line",5);Cvar_Set("aw_remote","0");quiet(4);
    nothing_since(from,"the remote console");   /* its own files are aw_remote.c's, not the link's */
    svs.maxclients=8;quiet(8);svs.maxclients=1;quiet(2);
    network_socket.driver=1;cls.netcon=&network_socket;quiet(8);cls.netcon=NULL;quiet(2);
    cls.demoplayback=1;quiet(8);cls.demoplayback=0;quiet(8);
    assert(!contains(console,"Serial debug off for the rest of the run"));   /* nothing to say at level 0 */
    assert(!dev_calls && !nevents);
}

/* A LEVEL A START-UP FILE SETS IS NOT USED: a config.cfg restored from elsewhere sets 3, autoexec.cfg 2 and waits
 * three frames: nothing opens before aw_startup, which sets it back to 0 and says so; nothing opens after; the
 * console's level then opens it. */
static void startup_file_ignored(const char *rc)
{
    int from;
    write_text("config.cfg","aw_remote_log \"1\"\naw_serial_debug \"3\"\nwait\n");
    write_text("autoexec.cfg","aw_serial_debug 2\nwait\nwait\nwait\necho after the level\n");
    boot(rc);
    expect(0,RESET,NULL,NULL);
    assert(contains(console,"after the level") &&
           contains(console,"Serial debug level 2 from a start-up file not used: set it in the console, or start with -awserial"));
    assert(Cvar_FindVar("aw_serial_debug")->value==0);
    quiet(40);
    open_at("1");
    console_level("0");closes(CLOSE_IDLE,NULL);
    quiet(40);
}

/* -awserial: the start option is the player's; level 2 opens at the first frame, before quake.rc runs; a level a
 * start-up file then sets is used (2 -> 1 reopens it read-only) and nothing is set back */
static void startup_option(const char *rc)
{
    char text[600];
    write_text("autoexec.cfg","aw_serial_debug 1\n");
    Cbuf_InsertText("exec quake.rc\n");write_text("quake.rc",rc);
    frame(FRAME);
    expect_as(1,0,OPEN_FIRST,NULL,NULL);opened_once=1;   /* in the poll, before the buffer ran quake.rc */
    while(!startup_ran)frame(FRAME);
    frame(FRAME);   /* the level autoexec.cfg set: 2 -> 1 closes and reopens it */
    assert(!contains(console,"from a start-up file not used") && Cvar_FindVar("aw_serial_debug")->value==1);
    assert(contains(console,"Serial debug level 1 ready"));
    next_seq=1;in_at=in_len;out_seen=out_len;
    assert(request('B',"0000000100000000",16,text,sizeof text)=='E' && !strcmp(text,"read only"));
}   /* the shutdown closes it: the link's own exit entry, checked by the fixture's last one */

/* A TEST DRIVE'S test.cfg runs after aw_startup (a local test set-up): its level is used; one in autoexec.cfg is not */
static void test_drive_level(const char *rc)
{
    write_text("autoexec.cfg","aw_serial_debug 3\nwait\nwait\n");
    write_text("test.cfg","aw_serial_debug 2\n");
    boot(rc);
    expect(0,RESET,NULL,NULL);   /* the reset and its line are the only calls before test.cfg's level opens it */
    assert(Cvar_FindVar("aw_serial_debug")->value==2);
}

/* A DEMO closes it for the rest of the run: its stuffed lines (level 0, then 2 and 3 after waits) go on after the demo
 * ends; nothing opens again, also not when the console arms it. Playback set here without cl_demo.c: the frame hook's
 * own look at it, the second guard (where a demo starts, the first: the cases below) */
static void demo_latch(const char *rc)
{
    int from;
    boot(rc);
    open_at("2");
    cls.demoplayback=1;
    Cbuf_AddText("aw_serial_debug 0\nwait\naw_serial_debug 2\nwait\nwait\naw_serial_debug 3\n");
    closes(TOLD,CLOSE_IDLE);
    assert(contains(console,"Serial debug off for the rest of the run"));
    cls.demoplayback=0;   /* the demo has ended; its lines have not */
    quiet(40);
    assert(Cvar_FindVar("aw_serial_debug")->value==3);
    from=nevents;
    console_level("0");console_level("2");quiet(40);
    nothing_since(from,"armed after a demo");
}

/* A DEMO THAT STARTS AND ENDS IN ONE FRAME, at level 0 (the link closed): playdemo (or timedemo) runs in the command
 * buffer, the client reads the whole demo after it and the demo's end clears playback before the next frame's hook;
 * the line it stuffed (level 2) runs in the next frame. The link was closed for the rest of the run where the demo
 * started: the level opens nothing and is told once; back in a local game and armed from the console, nothing opens.
 * Not one device call, not one allocation. With the remote log on (playdemo) and off (timedemo). */
static const char *const DEMO_FRAME[]={"mark:CL_Disconnect","mark:demo message","mark:demo end",NULL};
static void demo_same_frame(const char *rc,const char *play,const char *log)
{
    char line[64];int from;
    client_reads=1;
    boot(rc);
    Cvar_Set("aw_remote_log",log);
    write_demo("same.dem","aw_serial_debug 2\n");
    snprintf(line,sizeof line,"%s same",play);
    from=nevents;type_line(line);frame(FRAME);
    expect(from,DEMO_FRAME,NULL,NULL);
    assert(!cls.demoplayback && Cvar_FindVar("aw_serial_debug")->value==0);   /* ended; its line not yet run */
    from=nevents;frames(40);
    expect(from,TOLD,NULL,NULL);   /* the stuffed level, the frame after it ran: told, nothing opened */
    assert(Cvar_FindVar("aw_serial_debug")->value==2 && contains(console,"Serial debug off for the rest of the run"));
    local_game();quiet(8);
    from=nevents;console_level("0");console_level("2");quiet(40);
    nothing_since(from,"armed after a demo that started and ended in one frame");
    assert(!dev_calls && !count_kind(0,"alloc",NULL) && !count_kind(0,"device",NULL));
}

/* A DEMO STARTED WHILE THE LINK IS OPEN, the remote log off, the link's own batch running: where the demo starts the
 * link is told, closed and its batch cancelled, before the demo is read; its stuffed lines (level 0, then 2 after a
 * wait) and the console then open nothing */
static void demo_open_link(const char *rc)
{
    static const char *const start[]={"mark:CL_Disconnect",NULL};
    static const char *const then[]={"mark:demo message","mark:demo end",NULL};
    static const char *const told_closed[]={"print:Con_Printf","device:CheckIO","device:WaitIO","device:CloseDevice",
        "device:DeleteIORequest","device:DeleteMsgPort","free:null","free:block","command:AW_ExecCancel",NULL};
    int from;unsigned long token;
    client_reads=1;
    boot(rc);
    open_at("2");
    Cvar_Set("aw_remote_log","0");   /* the remote log off before the demo starts */
    token=upload('B',"awbatch begin linkdemo steps 2\nsleep 1\necho marker-demo\nawbatch end linkdemo\n");
    request_run('R',token,0,"accepted linkdemo");
    frames(2);assert(AW_ExecActive());
    write_demo("open.dem","aw_serial_debug 0\nwait\naw_serial_debug 2\n");
    from=nevents;type_line("playdemo open");frame(FRAME);
    expect_tail(from,start,told_closed,then);
    assert(!dev && !dev_open && !live_blocks());
    local_game();
    from=nevents;quiet(40);
    nothing_since(from,"a demo's stuffed lines after it closed the link");
    assert(Cvar_FindVar("aw_serial_debug")->value==2);
    from=nevents;console_level("0");console_level("2");quiet(40);
    nothing_since(from,"armed after a demo that closed the link");
    assert(contains(console,"batch linkdemo done: cancelled") && !contains(console,"\nmarker-demo\n"));
}

/* THE LEVELS: 1, 2 and 3 each open it at the frame after the line, not before; 1 refuses what runs, 2 accepts a
 * draft; only 3 captures a print the stream leaves out; a change of level closes and reopens it; levels that are not
 * 1 to 3 open nothing; level 0 closes it and then not one call */
static void levels(const char *rc)
{
    static char *const odd[]={"4","-1","0.5","2.5","abc","9999",""};
    char text[600];int i,from;unsigned long token;
    boot(rc);
    for(i=0;i<(int)(sizeof odd/sizeof *odd);i++){Cvar_Set("aw_serial_debug",odd[i]);quiet(2);}
    Cvar_Set("aw_serial_debug","0");quiet(2);
    open_at("1");
    assert(request('B',"0000000100000000",16,text,sizeof text)=='E' && !strcmp(text,"read only"));
    from=nevents;stream_off=1;Con_Printf("left out at level 1\n");stream_off=0;
    nothing_since(from,"a print the stream leaves out, level 1");
    from=nevents;Con_Printf("shown at level 1\n");
    assert(count_kind(from,"capture",NULL)==1);
    {int f=nevents;console_level("2");(void)f;}
    from=nevents;frame(FRAME);expect(from,CLOSE_IDLE,OPEN_AGAIN,NULL);
    next_seq=1;in_at=in_len;out_seen=out_len;
    token=upload('B',"awbatch begin levtwo steps 1\necho two\nawbatch end levtwo\n");(void)token;
    from=nevents;stream_off=1;Con_Printf("left out at level 2\n");stream_off=0;
    nothing_since(from,"a print the stream leaves out, level 2");
    console_level("3");
    from=nevents;frame(FRAME);expect(from,CLOSE_IDLE,OPEN_AGAIN,NULL);
    next_seq=1;in_at=in_len;out_seen=out_len;
    from=nevents;stream_off=1;Con_Printf("left out at level 3\n");stream_off=0;
    assert(count_kind(from,"capture",NULL)==1 && nevents==from+1);
    console_level("0");
    closes(CLOSE_IDLE,NULL);
    quiet(200);
}

/* LEVEL 1 CANNOT EXECUTE: every request that stages or runs is refused; state, log and a named log are read; no
 * command, executor or script call is made */
static void level1_read_only(const char *rc)
{
    static const char *const refused[]={"B","U","P","G","R","X"};
    char text[600];int i,from;
    boot(rc);
    mkdir("aw-exec-game",0777);write_text("aw-exec-game/qconsole.log","a log line\n");
    open_at("1");
    from=nevents;
    for(i=0;i<6;i++){
        const char *data=refused[i][0]=='B' || refused[i][0]=='U'?"0000000100000000":"00000001";
        assert(request(refused[i][0],data,(int)strlen(data),text,sizeof text)=='E' && !strcmp(text,"read only"));
    }
    assert(request('S',"",0,text,sizeof text)=='A' && contains(text,"ticks "));
    assert(request('L',"",0,text,sizeof text)=='A');
    assert(request('F',"qconsole",8,text,sizeof text)=='A' && !strcmp(text,"0000000b"));
    assert(request('J',"00000000",8,text,sizeof text)=='A' && !strcmp(text,"a log line\n"));
    assert(request('K',"",0,text,sizeof text)=='A');
    assert(!count_kind(from,"command",NULL) && !count_kind(from,"alloc",NULL));
    assert(count_kind(from,"file","fopen")==1 && count_kind(from,"file","fclose")==1);
    console_level("0");closes(CLOSE_IDLE,NULL);quiet(40);
}

/* A DEVICE ERROR closes it; it is not opened again while the level stays (no retry); armed again, it opens */
static void error_rearm(const char *rc)
{
    char text[600];int from;
    boot(rc);
    open_at("2");
    fault=2;send_request('S',"",0);
    from=nevents;
    run_until_text("Serial debug stopped after I/O error\n",5);
    assert(!dev && !live_blocks());
    /* the failed write: its completion, then the device closed and the link freed, then the line */
    assert(contains(since(from),"device:CheckIO\ndevice:WaitIO\ndevice:CloseDevice\ndevice:DeleteIORequest\n"
                    "device:DeleteMsgPort\nfree:null\nfree:block\nprint:Con_Printf\n"));
    out_seen=out_len;
    quiet(80);
    rearm("2");
    assert(request('S',"",0,text,sizeof text)=='A');
    console_level("0");closes(CLOSE_IDLE,NULL);quiet(20);
}

/* THE MULTIPLAYER LATCH comes before the command buffer: a network game's stuffed lines (a disconnect, then level 0
 * and 2) arrive with the connection; the link is closed in the frame's poll, before the buffer runs them, and never
 * opens again in this run, also back in a local game and armed from the console */
static void multiplayer_latch(const char *rc)
{
    int from;
    boot(rc);
    open_at("2");
    network_socket.driver=1;cls.netcon=&network_socket;
    Cbuf_AddText("disconnect\naw_serial_debug 0\nwait\naw_serial_debug 2\nwait\nwait\n");
    {static const char *const then[]={"mark:disconnect",NULL};
     from=nevents;frame(FRAME);expect(from,TOLD,CLOSE_IDLE,then);}
    quiet(40);
    local_game();quiet(8);
    from=nevents;console_level("0");console_level("2");quiet(40);
    nothing_since(from,"armed after a network game");
}
/* a listen server (room for 8): closed, and back at one player and armed again, never opened */
static void listen_latch(const char *rc)
{
    int from;
    boot(rc);
    open_at("2");
    svs.maxclients=8;
    closes(TOLD,CLOSE_IDLE);
    quiet(8);svs.maxclients=1;quiet(8);
    from=nevents;console_level("0");console_level("2");quiet(40);
    nothing_since(from,"armed after a listen server");
}

/* NO UNSOLICITED REOPEN: a dedicated server, a connection without a local server, the remote console:
 * each closes it; after it, with the level unchanged, nothing opens; armed again, it opens. A level set while the
 * remote console runs opens nothing. */
static void no_unsolicited_reopen(const char *rc)
{
    int mode,from;
    boot(rc);
    open_at("2");
    for(mode=0;mode<3;mode++){
        if(mode==0)cls.state=ca_dedicated;
        else if(mode==1)sv.active=0;
        else{Cvar_Set("aw_remote_dir",DIR);Cvar_Set("aw_remote","1");}
        closes(CLOSE_IDLE,NULL);
        quiet(24);
        if(mode==2)Cvar_Set("aw_remote","0");
        local_game();
        quiet(40);   /* the level is still 2 */
        assert(Cvar_FindVar("aw_serial_debug")->value==2);
        rearm("2");
    }
    console_level("0");closes(CLOSE_IDLE,NULL);
    Cvar_Set("aw_remote","1");quiet(4);
    from=nevents;console_level("2");quiet(40);Cvar_Set("aw_remote","0");
    nothing_since(from,"a level set beside the remote console");
    local_game();
}

/* THE ARENA: a practice fight of one player keeps the link open and answered. A duel over the cable holds the port
 * itself: a level set in it opens nothing, and left on it opens nothing after it either, until armed again. */
static void practice_and_duel(const char *rc)
{
    char text[600];int from,i;
    boot(rc);
    open_at("2");
    arena=1;for(i=0;i<40;i++)frame(FRAME);
    assert(dev && dev_open);
    assert(request('S',"",0,text,sizeof text)=='A');
    arena=0;
    console_level("0");closes(CLOSE_IDLE,NULL);
    arena=duel=1;from=nevents;console_level("2");quiet(40);console_level("0");quiet(4);
    nothing_since(from,"a level set in a cable duel");
    local_game();quiet(8);
    open_at("2");console_level("0");closes(CLOSE_IDLE,NULL);   /* and after it, it opens again */
    arena=duel=1;from=nevents;console_level("2");quiet(24);local_game();quiet(40);
    assert(Cvar_FindVar("aw_serial_debug")->value==2);
    nothing_since(from,"a level set in a cable duel and left on after it");
    rearm("2");console_level("0");closes(CLOSE_IDLE,NULL);     /* armed again, it opens */
}

/* BACK TO 0: the link's batch runs and a named log is open; level 0 is set and a line printed before the next frame
 * (not captured); that frame drains the request, closes the device and the log, frees the link and cancels its
 * batch, exactly so; then not one call, to the end of the run */
static void return_to_0(const char *rc)
{
    char text[600];int from;unsigned long token;
    boot(rc);
    mkdir("aw-exec-game",0777);write_text("aw-exec-game/qconsole.log","a log line\n");
    open_at("2");
    token=upload('B',"awbatch begin linkzero steps 2\nsleep 1\necho marker-zero\nawbatch end linkzero\n");
    request_run('R',token,0,"accepted linkzero");
    frames(2);assert(AW_ExecActive());
    assert(request('F',"qconsole",8,text,sizeof text)=='A');
    frames(1);
    Cvar_Set("aw_serial_debug","0");
    from=nevents;Con_Printf("printed after level 0\n");
    nothing_since(from,"a print after level 0, before the frame");
    {static const char *const drained[]={"device:CheckIO","device:WaitIO","device:CloseDevice","device:DeleteIORequest",
        "device:DeleteMsgPort","file:fclose","free:null","free:block",NULL};
     closes(drained,CANCEL);}
    quiet(200);
    assert(contains(console,"batch linkzero done: cancelled") && !contains(console,"\nmarker-zero\n"));
}

static const char *ran="";
static int end_open=-1;    /* the event count when a case ends with the link open */
static int end_quiet=-1;   /* the event count the run must end at, -1: the link is open at the end */
static void at_end(void)   /* the exit list's first entry: it runs last, after the link's own */
{
    if(end_quiet>=0)nothing_since(end_quiet,"at shutdown");
    else{
        static const char *const shut[]={"device:CheckIO","device:WaitIO","device:CloseDevice","device:DeleteIORequest",
            "device:DeleteMsgPort","free:null","free:block",NULL};
        assert(end_open>=0);
        expect(end_open,shut,NULL,NULL);   /* the link's exit entry closed it */
    }
    assert(!dev && !dev_open && !live_blocks());
    printf("serial quiet %s: passed\n",ran);
}

int main(int argc,char **argv)
{
    const char *c=argc>1?argv[1]:"",*rc=argc>2?argv[2]:"";
    ran=c;
    atexit(at_end);
    start_option=!strcmp(c,"startup-option");
    mkdir("aw-exec",0777);
    dev_seen=device_seen;
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();Cvar_RegisterVariable(&consolestream);
    Cmd_AddCommand("exec",exec_command);Cmd_AddCommand("aw_startup",startup_command);
    Cmd_AddCommand("aw_serial_debug",level_command);Cmd_AddCommand("aw_remote_log",remote_log_command);
    Cmd_AddCommand("disconnect",disconnect_command);
    Cmd_AddCommand("playdemo",CL_PlayDemo_f);Cmd_AddCommand("timedemo",CL_TimeDemo_f);   /* cl_main.c CL_Init */
    strcpy(sv.name,"seyda");cls.signon=SIGNONS;world.numleafs=5;cl.worldmodel=&world;key_dest=key_game;local_game();
    nothing_since(0,"the link's initialisation");
    assert(strstr(rc,"aw_startup"));
    if(!strcmp(c,"level0-quiet"))level0_quiet(rc);
    else if(!strcmp(c,"startup-file-ignored"))startup_file_ignored(rc);
    else if(!strcmp(c,"startup-option")){startup_option(rc);end_open=nevents;return 0;}
    else if(!strcmp(c,"test-drive-level")){test_drive_level(rc);opens();end_open=nevents;return 0;}
    else if(!strcmp(c,"demo-latch"))demo_latch(rc);
    else if(!strcmp(c,"demo-same-frame"))demo_same_frame(rc,"playdemo","1");
    else if(!strcmp(c,"demo-same-frame-nolog"))demo_same_frame(rc,"timedemo","0");
    else if(!strcmp(c,"demo-open-link"))demo_open_link(rc);
    else if(!strcmp(c,"levels"))levels(rc);
    else if(!strcmp(c,"level1-read-only"))level1_read_only(rc);
    else if(!strcmp(c,"error-rearm"))error_rearm(rc);
    else if(!strcmp(c,"multiplayer-latch"))multiplayer_latch(rc);
    else if(!strcmp(c,"listen-latch"))listen_latch(rc);
    else if(!strcmp(c,"no-unsolicited-reopen"))no_unsolicited_reopen(rc);
    else if(!strcmp(c,"practice-and-duel"))practice_and_duel(rc);
    else if(!strcmp(c,"return-to-0"))return_to_0(rc);
    else assert(!"unknown case");
    end_quiet=nevents;
    return 0;
}
