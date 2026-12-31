/* SPDX-License-Identifier: GPL-2.0-or-later
 * The serial debug link (aw_serial_amiga.h, compiled in with AW_SERIAL_DEBUG=1; SERIAL-DEBUG-BRIDGE-77) on simulated
 * frames: the real remote console, executor and script reader with the fake engine, command buffer and frame order of
 * tests/aga_exec_test.c, and a scripted serial.device (one request, each completion at once; a write made short by a
 * byte or failed on demand). A run the link started (R, a batch; X, a script) never outlives the link: when the reply
 * to its request cannot be written, or later level 0 or a dedicated server closes the link, its next step never runs. A
 * run started from the console is never touched, also one that starts in the frame the link's run ends. A link closed
 * in play is never opened again until it is armed again (level 0, then a level). One case a run, by its name (CASES in
 * tests/test_aw_serial_cancel.py).
 * THE PORT IS OPENED ONLY WHEN ASKED (another device may be on it: a modem, a MIDI interface): at level 0, the default,
 * nothing of serial.device is called (every call of it is counted), through start-up, every frame, the console's prints
 * and a simulated archive round (the archived variables' text built in memory, the level checked to be absent, the
 * archived values set again; no config file is written or read); only a level or the start option -awserial opens it,
 * at the next frame (OPEN_CASES, with the broken adapters that must fail them). Start-up has run (aw_startup's
 * AW_SerialStartupDone) before the first frame, so a level set in the console opens the link; without -awserial
 * nothing was left to set back (the level's default is 0).
 * tests/aga_serial_quiet_test.c builds on this file (AGA_SERIAL_CANCEL_NO_MAIN): it counts every device call through
 * DEV_SEEN, beside every other call the link makes. */
#define main exec_fixture_main
#include "aga_exec_test.c"
#undef main
#include "aga_serial_device_stub.h"
#include "../src/aw_character.h"

/* what the adapter reads of the game beside the fixture's engine */
server_static_t svs;
aw_character_t aw_character;
int aw_trail_on;
static int arena,duel;   /* a practice fight of one player; a duel over the cable (built with AW_PIT_LINK) */
int AW_ArenaActive(void){return arena;}
int AW_PitOwnsInput(void){return duel;}
float anglemod(float a){return a;}
static int start_option;   /* the game started with -awserial (the case start-option) */
int COM_CheckParm(char *parm){return start_option && !strcmp(parm,"-awserial");}
double Sys_FloatTime(void){return realtime;}
unsigned long AvailMem(unsigned long requirements){return requirements&MEMF_CHIP?1000000UL:9000000UL;}

/* serial.device: the adapter's one request; each command completes when it is sent. DEV_CALLS counts every call of
 * these (port, request, open, close, I/O): none at level 0; DEV_SEEN, when set, is told the call's name. */
static struct IOExtSer *dev;
static int dev_open,dev_opens,dev_sends,dev_calls;
static void (*dev_seen)(const char *call);
static void dev_call(const char *call){dev_calls++;if(dev_seen)dev_seen(call);}
static char wire_in[8192];static int in_at,in_len;    /* what the host sent that the game has not read */
static char wire_out[32768];static int out_len;       /* what the game wrote */
static int fault;                                     /* the next write: 1 short by a byte, 2 an error */
struct MsgPort *CreateMsgPort(void){static struct MsgPort port;dev_call("CreateMsgPort");return &port;}
void DeleteMsgPort(struct MsgPort *port){(void)port;dev_call("DeleteMsgPort");}
struct IORequest *CreateIORequest(struct MsgPort *port,unsigned long size)
{
    (void)port;dev_call("CreateIORequest");assert(!dev && size==sizeof(*dev));
    dev=calloc(1,size);return (struct IORequest *)dev;
}
void DeleteIORequest(struct IORequest *io){dev_call("DeleteIORequest");assert(io==(struct IORequest *)dev && !dev_open);free(dev);dev=NULL;}
signed char OpenDevice(const char *name,unsigned long unit,struct IORequest *io,unsigned long flags)
{
    dev_call("OpenDevice");
    assert(!strcmp(name,"serial.device") && !unit && !flags && io==(struct IORequest *)dev && !dev_open);
    dev_open=1;dev_opens++;return 0;
}
void CloseDevice(struct IORequest *io){dev_call("CloseDevice");assert(io==(struct IORequest *)dev && dev_open);dev_open=0;}
signed char DoIO(struct IORequest *io)
{
    dev_call("DoIO");assert(io==(struct IORequest *)dev && dev->IOSer.io_Command==SDCMD_SETPARAMS);return 0;
}
void SendIO(struct IORequest *io)
{
    struct IOStdReq *r=&dev->IOSer;
    unsigned long n,left=(unsigned long)(in_len-in_at);
    dev_call("SendIO");
    assert(io==(struct IORequest *)dev && dev_open);
    n=r->io_Length;
    dev_sends++;
    if(r->io_Command==SDCMD_QUERY)r->io_Actual=left;
    else if(r->io_Command==CMD_READ){
        if(n>left)n=left;
        memcpy(r->io_Data,wire_in+in_at,n);in_at+=(int)n;r->io_Actual=n;
    }else{
        assert(r->io_Command==CMD_WRITE && n);
        if(fault==1)n--;
        if(fault==2){r->io_Error=1;n=0;}
        fault=0;
        assert(out_len+n<sizeof wire_out);
        memcpy(wire_out+out_len,r->io_Data,n);out_len+=(int)n;wire_out[out_len]=0;r->io_Actual=n;
    }
}
struct IORequest *CheckIO(struct IORequest *io){dev_call("CheckIO");return io;}
signed char WaitIO(struct IORequest *io){dev_call("WaitIO");return io->io_Error;}
void AbortIO(struct IORequest *io){(void)io;dev_call("AbortIO");}

/* the host's side, as tools/aw_serial.py: @ SSSSSSSS OP hex(data) * CRC32 LF */
static unsigned long next_seq;
static int out_seen;
static unsigned long crc32_of(const char *s,int n)
{
    unsigned long c=0xffffffffUL;int k;
    while(n-->0){c^=(unsigned char)*s++;for(k=0;k<8;k++)c=(c>>1)^((c&1)?0xedb88320UL:0);}
    return c^0xffffffffUL;
}
static void send_request(char op,const char *data,int n)
{
    static const char hex[]="0123456789abcdef";
    char *f=wire_in+in_len;int k,i;
    assert(n<=256 && in_len+20+2*n<(int)sizeof wire_in);
    k=sprintf(f,"@%08lx%c",next_seq++,op);
    for(i=0;i<n;i++){f[k++]=hex[(unsigned char)data[i]>>4];f[k++]=hex[(unsigned char)data[i]&15];}
    k+=sprintf(f+k,"*%08lx\n",crc32_of(f+1,k-1));
    in_len+=k;
}
/* the game's reply to request SEQ: its op ('A' or 'E'), its text into TEXT */
static char reply(unsigned long seq,char *text,int size)
{
    int i;
    for(i=0;i<40;i++){
        char *at=strchr(wire_out+out_seen,'@'),*end=at?strchr(at,'\n'):NULL;
        if(end){
            unsigned long s;unsigned v;int k=0,j;
            out_seen=(int)(end+1-wire_out);
            assert(sscanf(at+1,"%8lx",&s)==1 && s==seq);
            for(j=10;at+j<end && at[j]!='*';j+=2){assert(sscanf(at+j,"%2x",&v)==1);if(k<size-1)text[k++]=(char)v;}
            text[k]=0;
            return at[9];
        }
        frame(FRAME);
    }
    assert(!"no reply");return 0;
}
static void frames(int n){while(n-->0)frame(FRAME);}
/* level 0 for a frame, then level 2: the link opens; a new link counts from sequence 1 */
static void arm(void)
{
    int opens=dev_opens;
    Cvar_Set("aw_serial_debug","0");frame(FRAME);
    Cvar_Set("aw_serial_debug","2");frame(FRAME);
    assert(dev && dev_open && dev_opens==opens+1);
    next_seq=1;in_at=in_len;out_seen=out_len;
}
/* the link stays closed for N frames: nothing opened, nothing sent */
static void no_retry(int n)
{
    int opens=dev_opens,sends=dev_sends;
    while(n-->0){frame(FRAME);assert(!dev && dev_opens==opens && dev_sends==sends);}
}
/* a batch (KIND 'B') or a script ('U') uploaded whole; its token */
static unsigned long upload(char kind,const char *body)
{
    char head[17],text[600];int n=(int)strlen(body),at;unsigned long token=next_seq;
    snprintf(head,sizeof head,"%08lx%08lx",(unsigned long)n,crc32_of(body,n));
    send_request(kind,head,16);assert(reply(token,text,sizeof text)=='A');
    for(at=0;at<n;at+=200){
        int k=n-at<200?n-at:200;unsigned long seq=next_seq;
        send_request('P',body+at,k);assert(reply(seq,text,sizeof text)=='A');
    }
    return token;
}
/* R or X of TOKEN; the write of its reply short (HOW 1), failed (2) or whole (0, the reply ACCEPTED) */
static void request_run(char op,unsigned long token,int how,const char *accepted)
{
    char data[9],text[600];unsigned long seq=next_seq;
    snprintf(data,sizeof data,"%08lx",token);
    fault=how;send_request(op,data,8);
    if(!how){assert(reply(seq,text,sizeof text)=='A' && !strcmp(text,accepted));return;}
    run_until_text("Serial debug stopped after I/O error\n",5);
    assert(!dev && !fault);
    out_seen=out_len;
}
enum{BY_LEVEL0,BY_DEDICATED,BY_NOTHING};
static void dedicated(int on)
{
    static cactive_t was;
    if(on){was=cls.state;cls.state=ca_dedicated;}else if(cls.state==ca_dedicated)cls.state=was;
}
static void close_by(int by){if(by==BY_DEDICATED)dedicated(1);else if(by==BY_LEVEL0)Cvar_Set("aw_serial_debug","0");}

/* the link's run whose reply could not be written (HOW 1 short, 2 an error), then level 0, a dedicated server or nothing
 * (BY): its step after the sleep never runs; the link is not opened again by itself */
static void link_run_failed(char op,int how,int by)
{
    if(op=='R'){
        unsigned long token=upload('B',"awbatch begin linkrun steps 2\nsleep 1\necho marker-run\nawbatch end linkrun\n");
        request_run('R',token,how,NULL);
        assert(contains(console,"batch linkrun accepted: 2 steps"));
    }else{
        unsigned long token=upload('U',"# a serial script\nsleep 1\necho marker-script\n");
        request_run('X',token,how,NULL);
        assert(contains(console,"batch dbgs1-1 accepted: "));
    }
    no_retry(4);
    close_by(by);
    if(by==BY_NOTHING)no_retry(24);else frames(24);   /* 3 s: the sleep's second is long over */
    assert(!contains(console,"\nmarker-run\n") && !contains(console,"\nmarker-script\n"));
    assert(contains(console,op=='R'?"batch linkrun done: cancelled":"dbgscript serial-00000001.awdbg done: cancelled"));
    assert(!AW_ExecActive() && !AW_ScriptRunning());
    dedicated(0);no_retry(4);   /* back in play it stays closed until it is armed again */
    arm();
}
/* the link's batch with the link whole, then level 0 or a dedicated server while it sleeps: cancelled */
static void link_run_closed(int by)
{
    unsigned long token=upload('B',"awbatch begin linkok steps 2\nsleep 1\necho marker-run\nawbatch end linkok\n");
    request_run('R',token,0,"accepted linkok");
    frames(2);assert(AW_ExecActive());
    close_by(by);
    frames(24);
    assert(!contains(console,"\nmarker-run\n") && contains(console,"batch linkok done: cancelled"));
    dedicated(0);arm();
}
/* a practice fight: the link stays open, its batch goes on to its end, and neither the held keys nor the play readout
 * are told of a close */
static int fight_ends;
static void fight_ended(const char *why){(void)why;fight_ends++;}
static void fight_readout_ended(void){fight_ends++;}
extern void (*aw_serial_playstate_ended)(void);
extern void (*aw_serial_link_ended)(const char *why);
static void practice_fight(void)
{
    unsigned long token=upload('B',"awbatch begin linkok steps 2\nsleep 1\necho marker-run\nawbatch end linkok\n");
    int opens=dev_opens;
    aw_serial_link_ended=fight_ended;aw_serial_playstate_ended=fight_readout_ended;
    request_run('R',token,0,"accepted linkok");
    frames(2);assert(AW_ExecActive());
    arena=1;frames(24);
    assert(contains(console,"\nmarker-run\n") && !contains(console,"batch linkok done: cancelled") && !AW_ExecActive());
    frames(400);arena=0;frames(8);
    assert(dev && dev_open && dev_opens==opens && !fight_ends);
    aw_serial_link_ended=NULL;aw_serial_playstate_ended=NULL;
}
/* the link's script in its second part (its parts share the script's number), then level 0: cancelled */
static void link_script_later_part(void)
{
    char body[2048]="# two parts\n";int i;unsigned long token;
    for(i=0;i<AW_EXEC_MAX_STEPS;i++)strcat(body,"echo part-one\n");
    strcat(body,"sleep 1\necho marker-script\n");
    token=upload('U',body);
    request_run('X',token,0,"accepted serial-00000001.awdbg");
    for(i=0;i<200 && strncmp(AW_ExecStateLine(),"dbgs1-2 ",8);i++)frame(FRAME);
    assert(!strncmp(AW_ExecStateLine(),"dbgs1-2 ",8));
    Cvar_Set("aw_serial_debug","0");
    frames(24);
    assert(contains(console,"\npart-one\n") && !contains(console,"\nmarker-script\n"));
    assert(contains(console,"dbgscript serial-00000001.awdbg done: cancelled"));
}
/* the console's own run (a one-line dbgscript) to its end, untouched: its marker printed, its batch completed */
static void local_run_completes(const char *id)
{
    char done[64];
    snprintf(done,sizeof done,"batch %s done: completed",id);
    run_until_text("\nmarker-local\n",5);
    run_until_text(done,5);
    assert(!contains(console," done: cancelled"));
}
static void local_id(char *id,int size)
{
    const char *line=AW_ExecStateLine();
    assert(AW_ExecActive() && !strncmp(line,"dbgl",4));
    snprintf(id,size,"%.*s",(int)strcspn(line," "),line);
}
/* a console run while the link's reply write fails, then level 0: the run goes on to its end */
static void local_run_and_device_error(void)
{
    char id[40];unsigned long seq;
    type_line("dbgscript sleep 1 | echo marker-local");
    frame(FRAME);local_id(id,sizeof id);
    fault=2;seq=next_seq;send_request('S',"",0);(void)seq;
    run_until_text("Serial debug stopped after I/O error\n",5);
    out_seen=out_len;
    no_retry(2);
    Cvar_Set("aw_serial_debug","0");
    local_run_completes(id);
}
/* the link's batch whose last step starts a console run in the frame the batch ends (the command looks again each
 * frame until the batch has ended, then runs the console line at once), then level 0 in the next frame: the console
 * run is not the link's */
static void startlocal(void)
{
    if(AW_ExecActive() && !strncmp(AW_ExecStateLine(),"linkend ",8)){Cbuf_AddText("wait\nstartlocal\n");return;}
    Cbuf_InsertText("dbgscript sleep 1 | echo marker-local\n");
}
static void local_run_in_the_frame_the_link_run_ends(void)
{
    char id[40];int i;
    unsigned long token=upload('B',"awbatch begin linkend steps 2\necho linkend-step\nstartlocal\nawbatch end linkend\n");
    request_run('R',token,0,"accepted linkend");
    for(i=0;i<40 && !contains(console,"batch linkend done: ");i++)frame(FRAME);
    assert(contains(console,"batch linkend done: completed"));
    local_id(id,sizeof id);   /* it began in that frame */
    Cvar_Set("aw_serial_debug","0");
    local_run_completes(id);
}

/* the keys dbg sendkeycombo holds (aw_keycombo.c, which sets aw_serial_link_ended while it holds one; its own end of a
 * hold is tests/aga_keycombo_test.c): told once, with the link closed already, at each way the link closes, and when a
 * staged script stays silent for 30 s; never while the link lives */
extern void (*aw_serial_link_ended)(const char *why);
static int link_ends;static char link_end_why[64];
static void link_ended(const char *why)
{
    link_ends++;snprintf(link_end_why,sizeof link_end_why,"%s",why);
    assert(!!dev==!strcmp(why,"serial link silent"));   /* closed first; a silent transfer leaves it open */
}
static void link_ended_once(int n,const char *why)
{
    assert(link_ends==n && !strcmp(link_end_why,why));
    frames(8);assert(link_ends==n);
}
static void held_keys(void)
{
    char head[17],text[600];unsigned long seq;
    aw_serial_link_ended=link_ended;
    frames(400);assert(!link_ends && dev);
    Cvar_Set("aw_serial_debug","0");frame(FRAME);link_ended_once(1,"serial link closed");
    arm();assert(link_ends==1);
    dedicated(1);frame(FRAME);link_ended_once(2,"serial link closed");dedicated(0);
    arm();
    fault=2;send_request('S',"",0);run_until_text("Serial debug stopped after I/O error\n",5);out_seen=out_len;
    link_ended_once(3,"serial link closed");
    arm();
    Cvar_Set("aw_serial_debug","3");frame(FRAME);link_ended_once(4,"serial link closed");   /* a new level opens it anew */
    arm();link_ends=0;
    snprintf(head,sizeof head,"%08lx%08lx",100UL,0UL);seq=next_seq;   /* a script begun and never sent */
    send_request('U',head,16);assert(reply(seq,text,sizeof text)=='A');
    frames((int)(29/FRAME));assert(!link_ends);
    frames((int)(3/FRAME));link_ended_once(1,"serial link silent");
    AW_SerialDemoStarted();link_ended_once(2,"serial link closed");
}

/* the play readout (aw_playstate.c, which sets aw_serial_playstate_ended while it is on; its lines and its drop are
 * tests/aga_playstate_test.c): told once at each way the link closes, closed already, never while it lives and not for a
 * silent transfer; and how far the PC has read the log, by the requests tools/aw_serial.py makes */
extern void (*aw_serial_playstate_ended)(void);
unsigned long AW_RemoteLogEnd(void);
int AW_RemoteLogRead(unsigned long mark);
static int play_ends;
static void play_ended(void){play_ends++;assert(!dev && !dev_open);}
static void play_ended_once(int n)
{
    assert(play_ends==n);frames(8);assert(play_ends==n);
    assert(!AW_RemoteLogEnd() && AW_RemoteLogRead(0) && AW_RemoteLogRead(1000));   /* no link: nothing waits */
}
/* request OP answered: S, L, D (N 0: the log's header; else its N bytes from byte FROM) */
static void ask(char op,unsigned long from,int n,char *text,int size)
{
    char data[17];unsigned long seq=next_seq;
    snprintf(data,sizeof data,"%08lx%08lx",from,(unsigned long)n);
    send_request(op,data,n?16:0);assert(reply(seq,text,size)=='A');
}
static void play_readout(void)
{
    char text[600],head[17];unsigned long at,end,seq;
    aw_serial_playstate_ended=play_ended;
    /* a sample is unread until the PC has read its last byte */
    at=AW_RemoteLogEnd();AW_SerialLog("P1 n=1\n");end=AW_RemoteLogEnd();
    assert(end==at+7 && !AW_RemoteLogRead(end));
    frames(40);ask('S',0,0,text,sizeof text);ask('D',0,0,text,sizeof text);
    assert(!AW_RemoteLogRead(end));                      /* the state and the log's header read nothing of it */
    ask('D',at,6,text,sizeof text);assert(!strcmp(text,"P1 n=1"));
    assert(AW_RemoteLogRead(end-1) && !AW_RemoteLogRead(end));
    ask('D',at,7,text,sizeof text);assert(!strcmp(text,"P1 n=1\n") && AW_RemoteLogRead(end));
    ask('D',at,3,text,sizeof text);assert(AW_RemoteLogRead(end));   /* an older part read again takes nothing back */
    AW_SerialLog("C1 n=1\n");end=AW_RemoteLogEnd();assert(!AW_RemoteLogRead(end));
    ask('L',0,0,text,sizeof text);assert(strstr(text,"C1 n=1\n") && AW_RemoteLogRead(end));   /* the log's last part */
    /* each way the link closes, as for the held keys */
    frames(400);assert(!play_ends && dev);
    Cvar_Set("aw_serial_debug","0");frame(FRAME);play_ended_once(1);
    arm();assert(play_ends==1);
    dedicated(1);frame(FRAME);play_ended_once(2);dedicated(0);
    arm();
    fault=2;send_request('S',"",0);run_until_text("Serial debug stopped after I/O error\n",5);out_seen=out_len;
    play_ended_once(3);
    arm();
    Cvar_Set("aw_serial_debug","3");frame(FRAME);assert(play_ends==4);frames(8);assert(play_ends==4);   /* and opens anew */
    arm();play_ends=0;
    snprintf(head,sizeof head,"%08lx%08lx",100UL,0UL);seq=next_seq;   /* a script begun and never sent: the link lives on */
    send_request('U',head,16);assert(reply(seq,text,sizeof text)=='A');
    frames((int)(32/FRAME));assert(!play_ends && dev);
    AW_SerialDemoStarted();play_ended_once(1);
}

/* N frames at level 0: nothing of serial.device called, not one request made, opened or sent */
static void untouched(int n)
{
    while(n-->0){frame(FRAME);assert(!dev && !dev_opens && !dev_sends && !dev_calls);}
}
/* level 0 (the default, after start-up in main): 400 frames; the console's prints, with the remote log on and off
 * (console.c calls AW_SerialFull, then AW_SerialLog, for every print); a simulated archive round, in memory only: the
 * text cvar.c Cvar_WriteVariables would write for the archived variables (host.c Host_WriteConfiguration writes it to
 * config.cfg) is built into a string, the level must not be in it, and each archived variable is set again from its
 * own value, as loading those lines would. No config file is written, read or executed, so this models the archive
 * flag, not the file's round trip. Nothing of serial.device is called. Then each level 1 to 3 opens it at the next
 * frame, not before, and level 0 closes it. */
static void level0_never_opens(void)
{
    static char *const levels[]={"1","2","3"};
    char config[2048]="",line[256];int i;
    assert(Cvar_FindVar("aw_serial_poll") && Cvar_FindVar("aw_serial_poll")->value==2);
    Cvar_Set("aw_serial_poll","4");untouched(8);
    Cvar_Set("aw_serial_poll","0");untouched(8);
    Cvar_Set("aw_serial_poll","2");untouched(400);
    for(i=0;i<2;i++){
        Cvar_Set("aw_remote_log",i?"1":"0");
        assert(!AW_SerialFull());
        AW_SerialLog("a console line\n");AW_SerialLog("");
        Con_Printf("a console line\n");
        untouched(8);
    }
    for(i=0;i<nvars;i++)if(vars[i]->archive){
        snprintf(line,sizeof line,"%s \"%s\"\n",vars[i]->name,vars[i]->string);
        assert(strlen(config)+strlen(line)<sizeof config);strcat(config,line);
    }
    assert(!strstr(config,"aw_serial_poll"));
    assert(!strstr(config,"aw_serial_debug"));   /* the level is not an archived variable */
    for(i=0;i<nvars;i++)if(vars[i]->archive)Cvar_Set(vars[i]->name,vars[i]->string);
    untouched(8);
    for(i=0;i<3;i++){
        int opens=dev_opens;
        Cvar_Set("aw_serial_debug",levels[i]);
        assert(!dev && dev_opens==opens);   /* setting the level opens nothing by itself: the next frame does */
        frame(FRAME);
        assert(dev && dev_open && dev_opens==opens+1);
        if(i==1){
            /* Same link and sequence. Empty pending query, request, then reply. */
            char text[600];
            int sends=dev_sends;
            next_seq=1;out_seen=out_len;
            Cvar_Set("aw_serial_poll","0");frames(4);
            assert(dev_sends==sends+2);
            Cvar_Set("aw_serial_poll","1");send_request('S',"",0);
            frames(2);assert(out_len==out_seen);
            frame(FRAME);assert(out_len>out_seen && reply(1,text,sizeof text)=='A');
            Cvar_Set("aw_serial_poll","3");send_request('S',"",0);
            frame(FRAME);assert(out_len>out_seen && reply(2,text,sizeof text)=='A');
            assert(contains(console,"aw_serial_poll 3"));
            Cvar_Set("aw_serial_poll","4");send_request('S',"",0);
            frame(FRAME);assert(out_len>out_seen && reply(3,text,sizeof text)=='A');
            Cvar_Set("aw_serial_poll","2");send_request('S',"",0);
            frame(FRAME);assert(out_len>out_seen && reply(4,text,sizeof text)=='A');
            Cvar_Set("aw_serial_poll","1");frame(FRAME);
            sends=dev_sends;
            Cvar_Set("aw_serial_poll","4oops");frames(4);assert(dev_sends==sends+4);
            Cvar_Set("aw_serial_poll","0");frame(FRAME);
            assert(dev_open && dev_opens==opens+1);
            /* Disarm on a skipped frame. */
        }else Cvar_Set("aw_serial_poll","2");
        Cvar_Set("aw_serial_debug","0");frame(FRAME);
        assert(!dev && !dev_open);
    }
}

#ifndef AGA_SERIAL_CANCEL_NO_MAIN
int main(int argc,char **argv)
{
    const char *c=argc>1?argv[1]:"";
    start_option=!strcmp(c,"start-option");
    mkdir("aw-exec",0777);
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();Cvar_RegisterVariable(&consolestream);
    Cmd_AddCommand("startlocal",startlocal);
    sv.active=1;strcpy(sv.name,"seyda");cls.state=ca_connected;cls.signon=SIGNONS;svs.maxclients=1;
    world.numleafs=5;cl.worldmodel=&world;key_dest=key_game;
    assert(!dev_calls);   /* start-up calls nothing of serial.device, whatever the level */
    AW_SerialStartupDone();   /* aw_startup, the last line of quake.rc: start-up has run */
    assert(!contains(console,"from a start-up file not used"));   /* nothing to set back: the default is 0 */
    frame(FRAME);
    if(start_option){     /* -awserial: level 2 from start-up, the port opened at the first frame */
        cvar_t *level=Cvar_FindVar("aw_serial_debug");
        assert(level && level->value==2 && dev && dev_open && dev_opens==1);
        printf("serial cancel %s: passed\n",c);
        return 0;
    }
    assert(!dev && !dev_opens && !dev_calls);   /* level 0 by default: never opened, nothing sent */
    if(!strcmp(c,"level0-never-opens")){
        level0_never_opens();
        printf("serial cancel %s: passed\n",c);
        return 0;
    }
    arm();
    if(!strcmp(c,"batch-short-level0"))link_run_failed('R',1,BY_LEVEL0);
    else if(!strcmp(c,"batch-error-dedicated"))link_run_failed('R',2,BY_DEDICATED);
    else if(!strcmp(c,"batch-short-alone"))link_run_failed('R',1,BY_NOTHING);
    else if(!strcmp(c,"script-short-dedicated"))link_run_failed('X',1,BY_DEDICATED);
    else if(!strcmp(c,"script-error-level0"))link_run_failed('X',2,BY_LEVEL0);
    else if(!strcmp(c,"script-error-alone"))link_run_failed('X',2,BY_NOTHING);
    else if(!strcmp(c,"local-same-frame"))local_run_in_the_frame_the_link_run_ends();
    else if(!strcmp(c,"local-device-error"))local_run_and_device_error();
    else if(!strcmp(c,"batch-level0"))link_run_closed(BY_LEVEL0);
    else if(!strcmp(c,"batch-dedicated"))link_run_closed(BY_DEDICATED);
    else if(!strcmp(c,"practice-fight"))practice_fight();
    else if(!strcmp(c,"script-later-part"))link_script_later_part();
    else if(!strcmp(c,"held-keys"))held_keys();
    else if(!strcmp(c,"play-readout"))play_readout();
    else{fprintf(stderr,"unknown case %s\n",c);return 2;}
    printf("serial cancel %s: passed\n",c);
    return 0;
}
#endif
