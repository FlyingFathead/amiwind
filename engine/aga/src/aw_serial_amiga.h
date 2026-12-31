/* SPDX-License-Identifier: GPL-2.0-or-later
 * Optional Amiga adapter, included once by aw_remote.c. No guest shell.
 */
#include <devices/serial.h>
#include <exec/memory.h>
#include "aw_serial_meter.h"
static aw_serial_meter_t link_meter;
static void link_started(const char *id){serial_meter_start(&link_meter,id,Sys_FloatTime());}
#include <proto/exec.h>
#include "aw_character.h"

static int link_busy(void){return AW_RecorderWaits() || AW_ExecActive();}
/* The run the link started (SERIAL-DEBUG-BRIDGE-77): the batch's name and a space, or for a script the start its parts
 * share ("dbgsN-": each part is the batch dbgsN-P); empty when none. Kept outside the link, so whatever closes the link
 * still finds it (serial_stop), and matched when the link closes against the executor's own state line, so a run
 * started from the console or a command file is never taken for it, not even one that starts in the frame the link's
 * run ends. link_owned is called by the R and X requests right after the run was accepted. */
static char serial_run[AW_EXEC_ID+1];
static void link_owned(int script)
{
    const char *line=AW_ExecStateLine();
    int n=(int)strcspn(line," ");
    if(script)while(n>0 && line[n-1]!='-')n--;
    serial_run[0]=0;
    if(n<1 || n>=AW_EXEC_ID)return;
    memcpy(serial_run,line,n);
    if(!script)serial_run[n++]=' ';
    serial_run[n]=0;
}
/* No multiplayer game beside the debug link (SERIAL-DEBUG-BRIDGE-77): a server with room for more than one player
 * (-listen, -dedicated, maxplayers) or a connection to another machine's server (a network driver other than the
 * loopback, net_drivers[0]) closes it for the rest of the run, whatever aw_serial_debug says afterwards: nothing a
 * network peer sends reaches it, and a cable game never shares the port with it. Latched, because a server's stuffed
 * commands run in the client's command buffer and could otherwise disconnect and set aw_serial_debug again: the frame
 * hook evaluates this every frame before the command buffer runs (host.c), so the latch is set first.
 * A demo too (SERIAL-LINK-IN-DEFAULT-BUILD-77): its stuffed commands run in the same buffer, and with `wait` lines
 * they go on after the demo has ended, so a demo played in this run closes the link for the rest of the run as well.
 * The demo's latch is set where it starts (AW_SerialDemoStarted, below): a demo can begin and end between two frame
 * hooks. The look at cls.demoplayback here stays as a second guard. */
static int serial_networked;
static int link_multiplayer(void)
{
    if(!serial_networked && (svs.maxclients>1 || cls.demoplayback ||
                             (cls.state==ca_connected && cls.netcon && cls.netcon->driver!=0)))
        serial_networked=1;
    return serial_networked;
}
static void link_state(char *out,int size)
{
    char a[24],b[24],c[24],hp[24],maxhp[24],meter[96];
    edict_t *p=sv.active && svs.clients && svs.clients[0].active?svs.clients[0].edict:NULL;
    char place[112]="",cell[96];long x,y;const char *region=NULL;float g[3];
    if(p && cls.signon==SIGNONS && AW_HudPlayerCell(&x,&y,cell,sizeof(cell),&region)==1 &&
       AW_WorldToSource(sv.name,p->v.origin,g))
        snprintf(place,sizeof(place),"global %ld %ld %ld\nheading %d\n",
                 (long)g[0],(long)g[1],(long)g[2],(int)anglemod(90-cl.viewangles[YAW]+360));
    serial_meter_text(&link_meter,meter,sizeof(meter));
    snprintf(out,size,"ticks %lu\nscreen %s\nscene %s\neye %s %s %s\nhealth %s %s\nbatch %s\nfree_bytes %lu %lu\n%s%send\n",
        ticks,screen_name(),AW_SceneName(),
        fixed(a,r_refdef.vieworg[0],0),fixed(b,r_refdef.vieworg[1],0),fixed(c,r_refdef.vieworg[2],0),
        p?fixed(hp,p->v.health,1):"?",p && aw_character.valid?fixed(maxhp,aw_character.maximum[0],1):"?",
        AW_ExecStateLine(),(unsigned long)AvailMem(MEMF_FAST),(unsigned long)AvailMem(MEMF_CHIP),meter,place);
    out[size-1]=0;
}
#include "aw_route.h"
#include "aw_shotlog.h"
#include "aw_script.h"
#include "aw_serial_wire.h"
static cvar_t serial_level={"aw_serial_debug","0"};
static cvar_t serial_poll_mode={"aw_serial_poll","2"};
static int serial_poll_active,serial_poll_skip;
static int serial_attempt,serial_exit,serial_told;
/* START-UP (SERIAL-LINK-IN-DEFAULT-BUILD-77): the link is compiled into the default engine, so a level line left in a
 * configuration file the game runs at start-up (an autoexec.cfg kept from a debug image, say) must not open the port.
 * Until the start-up configuration has run (aw_startup, the last line of quake.rc, calls AW_SerialStartupDone) only
 * the start option -awserial opens the link; then a level a start-up file set without -awserial is set back to 0,
 * with a console line that says so. From then on the level is a local step of the player's: the console, or a file
 * the player runs with exec. */
static int serial_started;
void AW_SerialStartupDone(void)
{
    if(serial_started)return;
    serial_started=1;
    if(serial_level.value!=0 && !COM_CheckParm("-awserial")){
        Con_Printf("Serial debug level %s from a start-up file not used: set it in the console, or start with -awserial\n",
                   serial_level.string);
        Cvar_Set("aw_serial_debug","0");
    }
}
/* the level asked for: 1 to 3, else 0 (any other value; and any level before start-up has run, without -awserial) */
static int serial_asked(void)
{
    int level=serial_level.value==1?1:serial_level.value==2?2:serial_level.value==3?3:0;
    return serial_started || COM_CheckParm("-awserial")?level:0;
}
/* 1 while a duel between two machines (aw_pit_game.inc) holds the cable: the port and the keys are its own. A practice
 * fight of one player (aw_arena.c) is ordinary single-player play, and the link stays open in it. */
static int serial_duel(void)
{
#ifdef AW_PIT_LINK
    extern int AW_PitOwnsInput(void);
    return AW_PitOwnsInput();
#else
    return 0;
#endif
}
static int serial_normal(void)
{
    return !link_multiplayer() && !serial_duel() && cls.state!=ca_dedicated && !cls.demoplayback &&
           svs.maxclients==1 && (cls.state!=ca_connected || sv.active) && aw_remote.value<=0;
}

typedef struct {
    aw_link_t wire;
    struct MsgPort *port;
    struct IOExtSer *io;
    int opened,pending,at,n;
    unsigned long last_sequence;
    double last_activity;
    char bytes[256];
} aw_serial_t;
static aw_serial_t *serial_link;

int AW_SerialFull(void)
{
    return serial_link && serial_level.value==3 && aw_remote_log.value>0 && serial_normal();
}

void AW_SerialLog(const char *msg)
{
    if(serial_link && msg && serial_level.value>0 && aw_remote_log.value>0 && serial_normal())link_log(&serial_link->wire,msg);
}

static void serial_close(void)
{
    aw_serial_t *s=serial_link;
    if(!s)return;
    serial_link=NULL;
    if(s->io){
        struct IORequest *r=(struct IORequest *)s->io;
        if(s->pending){
            if(!CheckIO(r))AbortIO(r);
            WaitIO(r);
        }
        if(s->opened)CloseDevice(r);
        DeleteIORequest(r);
    }
    if(s->port)DeleteMsgPort(s->port);
    link_file_close(&s->wire);link_discard(&s->wire);
    free(s);
}

/* 1 while the run the link started still runs (the executor's batch, or the part that waits for its handler, is that
 * batch or a part of that script); otherwise the record is let go */
static int serial_owned(void)
{
    if(serial_run[0] && AW_ExecActive() && !strncmp(AW_ExecStateLine(),serial_run,strlen(serial_run)))return 1;
    serial_run[0]=0;
    return 0;
}

/* Close the link and cancel the run it started, if that still runs. Every way the link closes in play goes through
 * here (a device error, level 0, a dedicated server or another blocked mode, a new level), so the link's run never
 * outlives the link, and no other run is touched. The link is closed first, so the cancellation's lines are not sent. */
static void serial_stop(const char *why)
{
    int cancel=serial_owned();
    serial_close();
    serial_run[0]=0;
    if(cancel)AW_ExecCancel(why);
    if(aw_serial_link_ended)aw_serial_link_ended("serial link closed");
    if(aw_serial_playstate_ended)aw_serial_playstate_ended();
}

/* A DEMO STARTS (SERIAL-LINK-IN-DEFAULT-BUILD-77): cl_demo.c CL_PlayDemo_f calls this once the demo file is open, just
 * before playback is set and before any of the demo's messages is read; timedemo and the start-up demo loop go through
 * CL_PlayDemo_f too. The frame hook's look at cls.demoplayback (link_multiplayer, serial_normal) alone can miss a whole
 * demo: before the full signon the client reads a demo to its end in the frame it started (cl_main.c), and its end
 * (cl_demo.c CL_StopPlayback) clears demoplayback before the next frame hook, while the lines it stuffed stay in the
 * command buffer and run after it. So the latch is set here, at once, whatever the level and the remote log say; a
 * link that is open is told, closed and its own run cancelled here too (as the console's aw_batch cancel does, from a
 * command); nothing opens it again in this run. */
void AW_SerialDemoStarted(void)
{
    serial_networked=1;   /* latched first, whatever the level and the remote log say */
    if(!serial_told && (serial_asked() || serial_link)){
        serial_told=1;Con_Printf("Serial debug off for the rest of the run: a multiplayer game or a demo\n");}
    if(serial_link || serial_run[0])serial_stop("serial debug stopped: a demo");
}

static int serial_poll_setting(void)
{
    const char *p=serial_poll_mode.string;
    return p && p[0]>='0' && p[0]<='4' && !p[1]?p[0]-'0':1;
}

static void serial_open(void)
{
    aw_serial_t *s;
    struct IOExtSer *io;
    serial_link=s=AW_TryCalloc(1,sizeof(*s));
    if(!s || !(s->port=CreateMsgPort()))goto fail;
    s->io=io=(struct IOExtSer *)CreateIORequest(s->port,sizeof(*io));
    if(!io || OpenDevice("serial.device",0,(struct IORequest *)io,0))goto fail;
    s->opened=1;
    io->io_SerFlags=SERF_XDISABLED;
    io->io_Baud=38400;io->io_ReadLen=io->io_WriteLen=8;
    io->io_StopBits=1;io->io_RBufLen=4096;
    io->IOSer.io_Command=SDCMD_SETPARAMS;
    if(DoIO((struct IORequest *)io) || (!serial_exit && atexit(serial_close)))goto fail;
    serial_exit=1;memset(&link_meter,0,sizeof(link_meter));
    serial_poll_active=serial_poll_setting();
    serial_poll_skip=0;
    s->wire.next=1;s->wire.readonly=serial_level.value==1;
    Con_Printf("Serial debug level %d ready, exclusive with aw_remote\n"
               "aw_serial_poll %d (0 slow, 1 normal, 2-4 fast)\n",serial_attempt,serial_poll_active);
    return;
fail:
    serial_close();
    Con_Printf("Serial debug unavailable\n");
}

static void serial_start(aw_serial_t *s,int cmd,char *data,unsigned long len)
{
    struct IOStdReq *req=&s->io->IOSer;
    req->io_Command=cmd;req->io_Data=data;req->io_Length=len;
    req->io_Actual=0;req->io_Error=0;
    s->pending=cmd;
    SendIO((struct IORequest *)req);
}

#include "aw_serial_poll.h"

static void serial_frame(void)
{
    int level=serial_asked();
    if(link_multiplayer() && !serial_told && (level || serial_link)){
        serial_told=1;Con_Printf("Serial debug off for the rest of the run: a multiplayer game or a demo\n");}
    if(!level || !serial_normal()){
        if(serial_link || serial_run[0])serial_stop("serial debug stopped");
        /* Require explicit rearming after a mode boundary. */
        serial_attempt=level?-1:0;
        return;
    }
    if(serial_link && serial_attempt!=level){
        serial_stop("serial permission changed");
        serial_attempt=0;
    }
    if(!serial_attempt){serial_attempt=level;serial_open();}
    if(!serial_link)return;
    if(link_meter.running)serial_meter_sample(&link_meter,Sys_FloatTime(),AW_ExecActive());
    if(serial_link->last_sequence!=serial_link->wire.next){
        serial_link->last_sequence=serial_link->wire.next;
        serial_link->last_activity=Sys_FloatTime();
    }else if((serial_link->wire.file || serial_link->wire.script) &&
             Sys_FloatTime()-serial_link->last_activity>30.0){
        link_file_close(&serial_link->wire);
        if(serial_link->wire.script)link_discard(&serial_link->wire);
        if(aw_serial_link_ended)aw_serial_link_ended("serial link silent");
    }
    /* Always run permission checks, cancellation and timers at full rate. */
    {
        int mode=serial_poll_setting();
        if(mode!=serial_poll_active){
            serial_poll_active=mode;
            serial_poll_skip=0;
            Con_Printf("aw_serial_poll %d (0 slow, 1 normal, 2-4 fast)\n",mode);
        }
        if(!mode){
            serial_poll_skip=!serial_poll_skip;
            if(!serial_poll_skip)return;
        }
    }
    serial_poll();
}
