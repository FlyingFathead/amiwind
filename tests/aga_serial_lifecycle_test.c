/* SPDX-License-Identifier: GPL-2.0-or-later
 * The serial debug link's life (aw_serial_amiga.h, compiled in with AW_SERIAL_DEBUG=1; NET-FIXES-SERIAL-AND-TCPIP-78):
 * the real adapter, remote console, executor and script reader with the fake engine, command buffer and frame order of
 * tests/aga_exec_test.c (as tests/aga_serial_cancel_test.c), over a serial.device of this file that counts and logs
 * every call in order and can be missing (OpenDevice IOERR_OPENFAIL), in use by another program (SerErr_DevBusy),
 * refuse the parameters (SDCMD_SETPARAMS), or hold a request in flight (a slow wire). It refuses a call out of order:
 * a request deleted while open or in flight, a device closed with a request in flight, a port deleted before its
 * request, a WaitIO on a request still in flight that nothing aborted. One case a run, by its name (CASES in
 * tests/test_serial_lifecycle.py):
 * - level0: nothing of serial.device through start-up and 400 frames at level 0, the default;
 * - on-off-on: a level opens the port at the next frame, level 0 closes it, a level opens it again, in play;
 * - missing, busy, setparams: the open fails, one line, everything made for it given back, no retry by itself, the
 *   game goes on; level 0 for a frame, then a level, opens it once the cause is gone;
 * - missing-at-start: -awserial with no device: the same line at the first frame, the game goes on;
 * - quit-pending, error-pending: the game ends (exit(0) as Sys_Quit, exit(1) as Sys_Error) with a request in flight:
 *   the exit list aborts it, waits for it, closes the device and gives back the request and the port, in that order;
 * - closed-then-quit: level 0 closed the link; the game's end calls nothing more of the device. */
#define main exec_fixture_main
#include "aga_exec_test.c"
#undef main
#include "aga_serial_device_stub.h"
#include "../src/aw_character.h"
#include <unistd.h>

/* what the adapter reads of the game beside the fixture's engine (as tests/aga_serial_cancel_test.c) */
server_static_t svs;
aw_character_t aw_character;
int aw_trail_on;
int AW_ArenaActive(void){return 0;}
float anglemod(float a){return a;}
static int start_option;   /* the game started with -awserial */
int COM_CheckParm(char *parm){return start_option && !strcmp(parm,"-awserial");}
double Sys_FloatTime(void){return realtime;}
unsigned long AvailMem(unsigned long requirements){return requirements&MEMF_CHIP?1000000UL:9000000UL;}

/* serial.device, every call counted and logged in order */
enum{D_PORT,D_UNPORT,D_REQ,D_UNREQ,D_OPEN,D_CLOSE,D_DOIO,D_SEND,D_CHECK,D_WAIT,D_ABORT,D_N};
static const char *const dev_name[D_N]={"CreateMsgPort","DeleteMsgPort","CreateIORequest","DeleteIORequest",
    "OpenDevice","CloseDevice","DoIO","SendIO","CheckIO","WaitIO","AbortIO"};
static int dev_count[D_N];
static char dev_log[65536];   /* the calls in order, each name and a space */
static void dev_call(int k)
{
    dev_count[k]++;
    if(strlen(dev_log)+strlen(dev_name[k])+2<sizeof dev_log){strcat(dev_log,dev_name[k]);strcat(dev_log," ");}
}
static int dev_total(void){int k,n=0;for(k=0;k<D_N;k++)n+=dev_count[k];return n;}
static struct IOExtSer *dev;
static struct MsgPort port_mem;
static int port_live,dev_open,in_flight,dev_opened;   /* DEV_OPENED: the openings that succeeded */
static signed char open_error;      /* OpenDevice's answer: 0, -1 IOERR_OPENFAIL (no device), 1 SerErr_DevBusy */
static signed char params_error;    /* SDCMD_SETPARAMS's answer */
static int hold;                    /* a request sent stays in flight until it is aborted */

struct MsgPort *CreateMsgPort(void){dev_call(D_PORT);assert(!port_live);port_live=1;return &port_mem;}
void DeleteMsgPort(struct MsgPort *port){dev_call(D_UNPORT);assert(port==&port_mem && port_live && !dev);port_live=0;}
struct IORequest *CreateIORequest(struct MsgPort *port,unsigned long size)
{
    dev_call(D_REQ);assert(port==&port_mem && port_live && !dev && size==sizeof(*dev));
    dev=calloc(1,size);return (struct IORequest *)dev;
}
void DeleteIORequest(struct IORequest *io)
{
    dev_call(D_UNREQ);assert(io==(struct IORequest *)dev && !dev_open && !in_flight);free(dev);dev=NULL;
}
signed char OpenDevice(const char *name,unsigned long unit,struct IORequest *io,unsigned long flags)
{
    dev_call(D_OPEN);
    assert(!strcmp(name,"serial.device") && !unit && !flags && io==(struct IORequest *)dev && !dev_open);
    if(open_error){io->io_Error=open_error;return open_error;}
    dev_open=1;dev_opened++;return 0;
}
void CloseDevice(struct IORequest *io){dev_call(D_CLOSE);assert(io==(struct IORequest *)dev && dev_open && !in_flight);dev_open=0;}
signed char DoIO(struct IORequest *io)
{
    dev_call(D_DOIO);
    assert(io==(struct IORequest *)dev && dev_open && !in_flight && dev->IOSer.io_Command==SDCMD_SETPARAMS);
    return params_error;
}
void SendIO(struct IORequest *io)
{
    struct IOStdReq *r=&dev->IOSer;
    dev_call(D_SEND);assert(io==(struct IORequest *)dev && dev_open && !in_flight);
    in_flight=1;r->io_Error=0;r->io_Actual=r->io_Command==CMD_WRITE?r->io_Length:0;   /* nothing from the host */
}
struct IORequest *CheckIO(struct IORequest *io)
{
    dev_call(D_CHECK);assert(io==(struct IORequest *)dev && dev_open);return hold && in_flight?NULL:io;
}
signed char WaitIO(struct IORequest *io)
{
    dev_call(D_WAIT);assert(io==(struct IORequest *)dev && dev_open);
    assert(!(hold && in_flight));   /* it would wait for ever: a request in flight is aborted first */
    in_flight=0;return io->io_Error;
}
void AbortIO(struct IORequest *io)
{
    dev_call(D_ABORT);assert(io==(struct IORequest *)dev && dev_open && in_flight);
    in_flight=0;dev->IOSer.io_Error=-2;   /* IOERR_ABORTED */
}

static void frames(int n){while(n-->0)frame(FRAME);}
static void level(const char *value){Cvar_Set("aw_serial_debug",value);}
/* every port, request and opening given back */
static void balanced(void)
{
    assert(dev_count[D_PORT]==dev_count[D_UNPORT] && dev_count[D_REQ]==dev_count[D_UNREQ]);
    assert(!dev && !port_live && !dev_open && !in_flight);
}
/* the link open: port, request, device, the parameters set, one request in flight after the frame */
static void opened(int opens)
{
    assert(dev && port_live && dev_open && dev_count[D_OPEN]==opens && in_flight);
    assert(contains(console,"Serial debug level 2 ready"));
}
/* the game goes on: frames run and a console line is run */
static void goes_on(const char *marker)
{
    char line[64];
    snprintf(line,sizeof line,"echo %s",marker);
    frames(8);type_line(line);frames(2);
    assert(contains(console,marker));
}
static int console_at;
static int said_since(const char *what){return strstr(console+console_at,what)!=NULL;}

/* level 0, the default: nothing of serial.device */
static void case_level0(void)
{
    frames(400);
    assert(!dev_total());
}
/* on, off and on again in play: each level opens the port at the next frame, level 0 closes it whole */
static void case_on_off_on(void)
{
    level("2");assert(!dev_total());frame(FRAME);opened(1);
    assert(dev_count[D_DOIO]==1);
    frames(20);
    level("0");frame(FRAME);
    assert(dev_count[D_CLOSE]==1);balanced();
    frames(20);assert(dev_count[D_OPEN]==1);
    level("2");frame(FRAME);opened(2);
    frames(5);
    level("0");frame(FRAME);
    assert(dev_count[D_CLOSE]==2);balanced();
}
/* the open fails (HOW: the device missing, in use, the parameters refused): one line, everything given back, no
 * retry by itself; level 0 for a frame and the level again, once the cause is gone, opens it */
static void case_open_fails(int how)
{
    int calls;
    if(how=='m')open_error=-1;
    else if(how=='b')open_error=1;
    else params_error=1;
    console_at=(int)strlen(console);
    level("2");frame(FRAME);
    assert(said_since("Serial debug unavailable") && !said_since("ready"));
    assert(dev_count[D_OPEN]==1 && dev_count[D_CLOSE]==(how=='p'));   /* closed only when it was opened */
    assert(dev_count[D_DOIO]==(how=='p'));
    balanced();
    calls=dev_total();
    frames(50);
    assert(dev_total()==calls);   /* not tried again every frame */
    goes_on("still-playing");
    open_error=0;params_error=0;
    frames(4);assert(dev_total()==calls);   /* nor when the cause is gone, until it is switched on again */
    level("0");frame(FRAME);
    level("2");frame(FRAME);
    opened(2);
    level("0");frame(FRAME);balanced();
}
/* -awserial with no device: the first frame tries it, one line, the game goes on */
static void case_missing_at_start(void)
{
    assert(dev_count[D_OPEN]==1 && contains(console,"Serial debug unavailable"));
    balanced();
    frames(50);assert(dev_count[D_OPEN]==1);
    goes_on("still-playing");
}

/* the game's end: the exit list (registered before the link's, so it runs after it) checks what was given back */
static int end_calls=-1;   /* closed-then-quit: the device calls before the end, none after */
static const char *end_case;
static int case_done;      /* the case reached its own end: any other exit is the game stopped, a failure */
static void at_the_end(void)
{
    static const char tail[]="CheckIO AbortIO WaitIO CloseDevice DeleteIORequest DeleteMsgPort ";
    size_t n=strlen(dev_log);
    assert(case_done);
    if(end_calls>=0)assert(dev_total()==end_calls);
    else assert(n>=sizeof tail-1 && !strcmp(dev_log+n-(sizeof tail-1),tail));
    balanced();
    assert(dev_count[D_CLOSE]==dev_opened);   /* every opening closed once, and only those */
    printf("serial lifecycle %s: passed\n",end_case);
    fflush(stdout);
    _exit(0);
}
/* a request in flight when the game ends, by exit(CODE) */
static void case_quit_pending(int code)
{
    level("2");frame(FRAME);opened(1);
    frames(5);
    hold=1;frames(3);   /* the wire is slow: the request stays in flight */
    assert(in_flight);
    case_done=1;
    exit(code);
}
/* closed by level 0, then the game ends: a second close calls nothing */
static void case_closed_then_quit(void)
{
    level("2");frame(FRAME);opened(1);
    frames(5);
    level("0");frame(FRAME);balanced();
    end_calls=dev_total();
    case_done=1;
    exit(0);
}

int main(int argc,char **argv)
{
    const char *c=argc>1?argv[1]:"";
    end_case=c;
    start_option=!strcmp(c,"missing-at-start");
    if(start_option)open_error=-1;
    atexit(at_the_end);   /* first registered, last run: after the link's own close */
    mkdir("aw-exec",0777);
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();Cvar_RegisterVariable(&consolestream);
    sv.active=1;strcpy(sv.name,"seyda");cls.state=ca_connected;cls.signon=SIGNONS;svs.maxclients=1;
    world.numleafs=5;cl.worldmodel=&world;key_dest=key_game;
    assert(!dev_total());   /* start-up calls nothing of serial.device */
    AW_SerialStartupDone();
    frame(FRAME);
    if(start_option)case_missing_at_start();
    else{
        assert(!dev_total());   /* level 0 by default */
        if(!strcmp(c,"level0"))case_level0();
        else if(!strcmp(c,"on-off-on"))case_on_off_on();
        else if(!strcmp(c,"missing"))case_open_fails('m');
        else if(!strcmp(c,"busy"))case_open_fails('b');
        else if(!strcmp(c,"setparams"))case_open_fails('p');
        else if(!strcmp(c,"quit-pending"))case_quit_pending(0);
        else if(!strcmp(c,"error-pending"))case_quit_pending(1);
        else if(!strcmp(c,"closed-then-quit"))case_closed_then_quit();
        else{fprintf(stderr,"unknown case %s\n",c);_exit(2);}
    }
    end_calls=dev_total();   /* the cases that end here: nothing more of the device at the end */
    case_done=1;
    return 0;
}
