/* SPDX-License-Identifier: GPL-2.0-or-later
 * Remote console for headless test sessions (aw_remote 1; off by default and
 * not saved). The Quake way: a command file run through the command buffer,
 * like exec. Twice a second the engine looks for <aw_remote_dir>cmd.txt (a
 * host folder the test emulator mounts as an Amiga volume, default AWCTL:),
 * appends its text to the command buffer, deletes it, and rewrites
 * <aw_remote_dir>state.txt: map, position, view, game time, daylight, lamps,
 * frame time, how many command files ran and, while dbg rcount is on, the
 * last renderer counter line (aw_rcount.c; and the dbg rprof line while that
 * is on), ending with "end" (written in
 * place: the Amiga C library has no rename; a reader retries a file without
 * the end line). With aw_remote on, console
 * output also goes to <aw_remote_dir>console.log (Quake's -condebug log).
 * Nothing here runs while aw_remote is 0.
 * A command file whose first line begins "awbatch " is a BATCH (CONSOLE-HOST-CHANNEL-FAST-73): it goes whole to the
 * step executor (aw_exec.c), which runs its numbered steps on the frames and writes one result line per step; the
 * state file's "batch" line follows it, and <aw_remote_dir>exec-trace.txt gets its trace. This file stays the
 * transport only: it reads, hands over and reports; the executor decides.
 */
#include <unistd.h>
#include <fcntl.h>
#include "quakedef.h"
#include "aw_world.h"
#include "aw_clock.h"
#include "aw_sky.h"
#include "aw_remote.h"
#include "aw_rcount.h"
#include "aw_exec.h"
#include "aw_tryalloc.h"
int AW_GuardTorchNight(void);
#define REMOTE_CMD_MAX 4096
#define REMOTE_PERIOD .5
/* CONSOLE-HOST-CHANNEL-FAST-73 (the faster look): aw_remote_period, the seconds between two looks for the command file
 * (each look also rewrites the state file and appends the collected console lines) while aw_remote is on. Default 0.5,
 * the period before it. A test session may ask for a shorter one, down to 0.05 (one frame at 20 a second), so a
 * command or a batch is taken sooner: the round trip of one command was the half second of this look (docs/performance/
 * CONSOLE-CHANNEL.md). Each look is file calls on the remote folder, the folder the test sessions' stops were traced
 * to, so a shorter period is measured against those sessions before a harness relies on it. Kept in whole
 * milliseconds; below 0.05 or above 5 the nearest end; 0, a negative number or not a number: the default. Not saved.
 * The long-work heartbeat (AW_RemoteBusy, inside one frame: loads) keeps the half second. */
#define REMOTE_PERIOD_MIN_MS 50
#define REMOTE_PERIOD_MAX_MS 5000
static cvar_t aw_remote_period={"aw_remote_period","0.5"};
static long poll_ms(void)
{
    double p=aw_remote_period.value;long ms;
    if(!(p>0))return (long)(REMOTE_PERIOD*1000);
    if(p>REMOTE_PERIOD_MAX_MS/1000.0)return REMOTE_PERIOD_MAX_MS;
    ms=(long)(p*1000+.5);
    return ms<REMOTE_PERIOD_MIN_MS?REMOTE_PERIOD_MIN_MS:ms;
}
static cvar_t aw_remote={"aw_remote","0"};
static cvar_t aw_remote_dir={"aw_remote_dir","AWCTL:"};
/* CHIM-SEYDA-BALMORA-LOAD-HANG-43: the candidate trigger of the test sessions' stops is the console log's append on the
 * remote folder (a directory drive the emulator serves from a host thread; the repeat2 stop of 15 November 2026 fell
 * inside it). aw_remote_log 0 keeps the console log off that folder entirely (the lines stay on the in-game console;
 * the command and state files are untouched), so sessions with and without it can be compared. Default 1: as before. */
static cvar_t aw_remote_log={"aw_remote_log","1"};
/* the last look's time (the first frame looks at once, as before); a changed period counts from it at once */
static double last_poll=-1e9,next_busy;
static long command_files;
/* LOAD-STALL-SESSIONS-59: "ticks" advances on every host frame and on every long-work heartbeat
 * (AW_RemoteBusy), so a reader tells a paused game clock (a window open, a long step inside one
 * frame) from a dead engine. The screen line names an open window by the engine's own names
 * (the dialogue window opens as a world-UI panel, so it is asked first; another panel such as the
 * stats is "window"; the container window over the game is "container"); with none, game / menu / message by
 * key_dest. */
static unsigned long ticks;
/* TOOLKIT-LIVE-TEST-VIEW-73: the state file's pace line, "pace ON MS": dbg watchpace on (1, aw_watchpace.c sets it) and
 * dbg menudelay's milliseconds. Neither is saved (a load and New Game set them off), so the session runner's watch
 * profile (tools/engine_smoke.py --watch) reads them here and sends them again */
int aw_remote_watch;
int AW_MenuDelayMs(void);   /* aw_menudelay.c (a fixture without it: 0) */
int AW_DialWindowActive(void);int AW_LevelupBoxActive(void);int AW_MsgBoxActive(void);
int AW_ListBoxActive(void);int AW_QuickCharActive(void);int AW_CharacterActive(void);int AW_SaveMenuActive(void);
/* DBG-SCREEN-NO-DEATH-BOX-74: 1 while the death box is drawn (aw_view.c sets it; NULL in a fixture without the view) */
int (*aw_death_box_up)(void);
static const char *screen_name(void)
{
    const char *w;
    if(key_dest==key_console)return "console";
    if(AW_DialWindowActive())return "dialogue";
    if(AW_WorldUIActive())return AW_WorldUIName();
    if(AW_LevelupBoxActive())return "levelup";
    w=AW_WaitWindowName();if(w && *w)return w;
    if(AW_SaveMenuActive())return "save";
    if(AW_CharacterActive() || AW_QuickCharActive())return "character";
    if(AW_ReaderActive())return "book";
    if(AW_MsgBoxActive())return "messagebox";
    /* DBG-SCREEN-NO-DEATH-BOX-74: the death box over play, under a message box (keys still on the game: it read "game",
     * so the executor's "in play" held while it asked whether to load the most recent save) */
    if(aw_death_box_up && aw_death_box_up())return "death";
    if(AW_ListBoxActive())return "listbox";
    /* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the container window over the game (it keeps key_dest on the game,
     * so a check read "game" while it was open) */
    if(key_dest==key_game && aw_cstrip_open_now && aw_cstrip_open_now())return "container";
    return key_dest==key_game?"game":key_dest==key_menu?"menu":"message";
}
const char *AW_RemoteScreen(void){return screen_name();}   /* the executor's waitfor screen reads the same names */
unsigned long AW_RemoteTicks(void);                        /* dbg playstate (aw_playstate.c): the state's ticks */
unsigned long AW_RemoteTicks(void){return ticks;}
int AW_RemoteLogging(void){return aw_remote.value>0;}
static void remote_path(char *out,int size,const char *name)
{
    snprintf(out,size,"%s%s",aw_remote_dir.string,name);
}
const char *AW_RemoteConsoleLog(void)
{
    static char path[MAX_OSPATH];
    remote_path(path,sizeof path,"console.log");
    return path;
}
/* SESSION-STALL-AFTER-LONG-FRAME-62: the console copy was one open, seek, write and close on the
 * remote folder per Con_Printf, and Quake prints piecewise (one "edict" listing is about 300
 * prints, each field name padded one space at a time): a 3-7 s frame of remote-folder file calls,
 * and 3 of 10 test sessions stopped right after one. The prints now collect here (8 KiB, a
 * fraction of a frame's text) and go out in ONE append: at the poll (twice a second), on the
 * long-work heartbeat, when the buffer is full, and at exit (Sys_Error flushes right after its
 * fatal-exit heap note). A print larger than the buffer is appended on its own. */
#define REMOTE_LOG_MAX 8192
/* ENGINE-STATIC-BUFFER-AUDIT-75: the console copy's buffer and the command file's text are one block, taken while
 * aw_remote is on (at its first print or poll) and given back on the first frame it is off, after the last flush. They
 * were two static buffers, 8,192 + 4,100 bytes of .bss for the whole game (the m68k build's objects, nm), used only by
 * test sessions. Without the memory nothing is lost: each print goes out in its own append (the way before the
 * collecting), a waiting command file stays for a later poll, and the console says so once; the block is asked for
 * again at the next poll, never on every print. */
#define REMOTE_BLOCK (REMOTE_LOG_MAX+REMOTE_CMD_MAX+2)
static char *remote_block;          /* the log's REMOTE_LOG_MAX bytes, then the command text's REMOTE_CMD_MAX+2 */
static int remote_refused,remote_refusal_said;
static char *remote_buffers(void)
{
    if(!remote_block && !remote_refused && !(remote_block=AW_TryMalloc(REMOTE_BLOCK)))remote_refused=1;
    return remote_block;
}
static void remote_release(void)
{
    remote_refused=0;
    if(remote_block){free(remote_block);remote_block=NULL;}
}
static int log_len,log_exit_hook;
/* CHIM-SEYDA-BALMORA-LOAD-HANG-43 (the repeat2 stop of 15 November 2026): the append is the one remote-folder call the
 * disk wrappers in aw_spike.h do not see (a file descriptor, not a FILE), and that stop fell inside it: the last frame
 * printed had spent 2.5 s in the remote stage with 23 ms of wrapped disk time, and the load trace ring held no unfinished
 * call. Its four calls are traced by name here (op 5 = write; the numbers are aw_spike.h's AW_LT_OP_ enum), so the ring
 * names the one that never ends. */
extern int aw_loadtrace_on;
unsigned long AW_LoadTraceBegin(int op,const void *file,const char *name,long bytes);
void AW_LoadTraceEnd(unsigned long seq,long result,const void *file);
#define LOG_TRACE(op,bytes) (aw_loadtrace_on?AW_LoadTraceBegin((op),0,path,(bytes)):0)
static void append_file(const char *path,const char *data,int len)
{
    unsigned long lt;int fd;long r;
    lt=LOG_TRACE(1,0);fd=open(path,O_WRONLY|O_CREAT|O_APPEND,0666);if(lt)AW_LoadTraceEnd(lt,fd<0?-1:0,0);
    if(fd<0)return;
    /* the Amiga C library does not honour O_APPEND (REMOTE-CONSOLE-APPEND-31) */
    lt=LOG_TRACE(3,0);r=lseek(fd,0,SEEK_END);if(lt)AW_LoadTraceEnd(lt,r,0);
    lt=LOG_TRACE(5,len);r=write(fd,data,len);if(lt)AW_LoadTraceEnd(lt,r,0);   /* a short write loses log text only; nothing to retry here */
    lt=LOG_TRACE(4,0);r=close(fd);if(lt)AW_LoadTraceEnd(lt,r,0);
}
static void log_append(const char *data,int len){append_file(AW_RemoteConsoleLog(),data,len);}
/* One append to <aw_remote_dir>NAME at once, the same four traced calls (the executor's trace: a line that must be on
 * the disk before the next step, so a crash still shows it). The caller decides: the executor writes only for a batch
 * accepted while aw_remote was on (so the folder is there), to its end even if a step switched the channel off. */
/* <aw_remote_dir>NAME (dbgscript: the remote folder's awdbg/ and its result file) */
void AW_RemotePath(char *out,int size,const char *name){remote_path(out,size,name);}
void AW_RemoteAppend(const char *name,const char *data,int len)
{
    char path[MAX_OSPATH];
    if(len<=0)return;
    remote_path(path,sizeof path,name);
    append_file(path,data,len);
}
void AW_RemoteLogFlush(void)
{
    int n=log_len;
    log_len=0;
    if(n<=0 || aw_remote_log.value<=0 || !remote_block)return;   /* aw_remote_log 0: what was collected is dropped, no file call */
    log_append(remote_block,n);
}
void AW_RemoteLog(const char *msg)
{
    int n=msg?(int)strlen(msg):0;
    if(n<=0 || aw_remote_log.value<=0)return;
    if(!log_exit_hook){log_exit_hook=1;atexit(AW_RemoteLogFlush);}
    if(log_len+n>REMOTE_LOG_MAX)AW_RemoteLogFlush();
    if(n>REMOTE_LOG_MAX || !remote_buffers()){log_append(msg,n);return;}   /* no memory: its own append, kept */
    memcpy(remote_block+log_len,msg,n);log_len+=n;
}
/* Run a waiting command file: its text goes to the command buffer as typed; a batch goes to the executor. One byte past
 * the limit is read, so a batch that does not fit is refused whole (a plain file is cut at the limit, as before). */
static void run_commands(void)
{
    char path[MAX_OSPATH],*text;FILE *f;size_t n;int over;
    /* a long recording's next part loads (RECORDER-150-COMMAND-PARTS-77): the file waits, unread, for its frame 0, so
     * the part keeps it */
    if(AW_RecorderWaits())return;
    remote_path(path,sizeof path,"cmd.txt");
    f=fopen(path,"rb");if(!f)return;
    if(!(text=remote_buffers())){
        fclose(f);   /* not read and not removed: it runs at a poll that has the memory */
        if(!remote_refusal_said){
            remote_refusal_said=1;
            Con_Printf("Remote console: no memory for its %d-byte buffer; the command file waits\n",REMOTE_BLOCK);
        }
        return;
    }
    remote_refusal_said=0;
    text+=REMOTE_LOG_MAX;
    n=fread(text,1,REMOTE_CMD_MAX+1,f);fclose(f);
    remove(path);
    over=n>REMOTE_CMD_MAX;if(over)n=REMOTE_CMD_MAX;
    text[n]=0;
    command_files++;
    if(AW_ExecFromFile(text,over))return;   /* a batch: accepted or refused, with its line */
    if(n && text[n-1]!='\n'){text[n++]='\n';text[n]=0;}
    AW_RecorderLine(text);   /* a recording keeps it with its frame (GAME-RECORDER-61) */
    Cbuf_AddText(text);
}
/* Fixed-point text for state.txt, same format as %.<decimals>f. printf's
 * float formatting runs the C library's dtoa, which executes 68040-
 * unimplemented FPU instructions twice a second (ENGINE-FPU-UNIMPL-31). */
static const char *fixed(char *out,double v,int decimals)
{
    long scale=decimals==2?100:decimals==1?10:1,n;
    n=(long)(v*scale+(v<0?-0.5:0.5));
    /* no "*" field widths: the Amiga C library prints them literally */
    if(!decimals)sprintf(out,"%ld",n);
    else sprintf(out,decimals==2?"%s%ld.%02ld":"%s%ld.%01ld",n<0?"-":"",labs(n)/scale,labs(n)%scale);
    return out;
}
static void write_state(void)
{
    char path[MAX_OSPATH],a[24],b[24],c[24];FILE *f;float global[3];int year,month,day,hour,minute,have_global;
    remote_path(path,sizeof path,"state.txt");
    f=fopen(path,"w");if(!f)return;
    have_global=sv.active && AW_WorldToSource(sv.name,r_refdef.vieworg,global);
    fprintf(f,"commands %ld\nrealtime %s\nframe_ms %s\nticks %lu\n",command_files,fixed(a,realtime,2),fixed(b,host_frametime*1000.0,1),ticks);
    fprintf(f,"map %s\nserver %s\n",cl.worldmodel?cl.worldmodel->name:"none",sv.active?sv.name:"none");
    /* The scene the player stands in: after a streamed (type 1) crossing the frame entered, else the running map. */
    fprintf(f,"scene %s\n",AW_SceneName());
    fprintf(f,"local %s %s %s\n",fixed(a,r_refdef.vieworg[0],0),fixed(b,r_refdef.vieworg[1],0),fixed(c,r_refdef.vieworg[2],0));
    fprintf(f,"angles %s %s\n",fixed(a,cl.viewangles[PITCH],1),fixed(b,cl.viewangles[YAW],1));
    fprintf(f,"pace %d %d\n",aw_remote_watch,AW_MenuDelayMs());
    fprintf(f,"poll_ms %ld\n",poll_ms());   /* the look's period in effect (aw_remote_period, CONSOLE-HOST-CHANNEL-FAST-73) */
    if(have_global)fprintf(f,"global %s %s %s\n",fixed(a,global[0],0),fixed(b,global[1],0),fixed(c,global[2],0));
    if(AW_ClockEnsure()){AW_ClockDate(&year,&month,&day,&hour,&minute);fprintf(f,"time %02d:%02d\nday %d %d %d\n",hour,minute,day,month,year);}
    fprintf(f,"daynight %s\n",AW_DayNightFrozen()?"off":"on");
    fprintf(f,"daylight %d\nlamps_lit %d\nexterior %d\nguard_night %d\n",r_daylight,AW_LampLitCount(),R_SkyExterior(),AW_GuardTorchNight());
    {extern int aw_efrags_bad;fprintf(f,"efrags_bad %d\n",aw_efrags_bad);}
    /* AW-RECOVER (aw_scene.c): the errors in play the recovery chain took, those a test aid forced, and the frame
     * messages dropped (sv_main.c, cl_parse.c); the engine smoke fails a run with an unforced error or a drop */
    {extern int aw_scene_errors,aw_scene_errors_forced,aw_net_dropped,cl_parse_dropped;
     fprintf(f,"errors %d\nerrors_forced %d\nnet_dropped %d\n",aw_scene_errors,aw_scene_errors_forced,
             aw_net_dropped+cl_parse_dropped);}
    /* What the screen shows (SMOKE-PASSES-WITHOUT-MAP-36): a loaded server under the title menu
     * is not a played map. screen game = in play; world_leafs = the client's world model. */
    fprintf(f,"screen %s\nsignon %d\nworld_leafs %d\n",screen_name(),
        cls.signon,cl.worldmodel?cl.worldmodel->numleafs:0);   /* the efrag safety net (CHIM-FRAME-EDGE-EFRAG-CRASH-36) */
    if(*AW_RCountLine())fprintf(f,"rcount %s\n",AW_RCountLine());
    if(*AW_RProfLine())fprintf(f,"rprof %s\n",AW_RProfLine());
    if(*AW_ExecStateLine())fprintf(f,"batch %s\n",AW_ExecStateLine());   /* the batch running or the last: ID STATE K N */
    fputs("end\n",f);
    fclose(f);
}
/* aw_keycombo.c, set only while dbg sendkeycombo holds a key: the serial debug link closed, or gave up a silent
 * transfer (WHY) */
void (*aw_serial_link_ended)(const char *why);
/* aw_playstate.c, set only while the readout of dbg playstate is on: the serial debug link closed */
void (*aw_serial_playstate_ended)(void);
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
#include "aw_serial_amiga.h"
#endif
/* MULTIPLAYER-ARENA-DUEL-76: 1 while the serial debug link holds serial.device (it closes in the frame after its level
 * goes to 0); the Arena cable duel is offered only once it is shut; 0 in a build without the link */
int AW_RemoteDebugPortOpen(void)
{
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    return serial_link!=NULL;
#else
    return 0;
#endif
}
/* SERIAL-CONSOLE-PLAIN-TERMINAL-78: where the serial debug link's log ends now, and whether the PC has read it up to
 * MARK, for dbg playstate, which drops a sample while the one before is not read. No link open: nothing waits */
unsigned long AW_RemoteLogEnd(void);
int AW_RemoteLogRead(unsigned long mark);
unsigned long AW_RemoteLogEnd(void)
{
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    if(serial_link)return serial_link->wire.logged;
#endif
    return 0;
}
int AW_RemoteLogRead(unsigned long mark)
{
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    if(serial_link)return ((serial_link->wire.read-mark)&0xffffffffUL)<0x80000000UL;
#endif
    (void)mark;
    return 1;
}
void AW_RemotePoll(void)
{
    ticks++;
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    /* in a cable duel too: it opens nothing there (serial_normal), and sees that a level set in one asks for a new
     * arming after it (SERIAL-DISCONNECT-DROPS-QUEUED-COMMAND-78) */
    serial_frame();
#endif
#ifdef AW_PIT_LINK
    {extern int AW_PitOwnsInput(void);
     /* while a cable duel holds the port (aw_pit_game.inc, from the player's Cable connected to the duel's end): no file or
      * serial console; before and after it both run as in any game, and the serial debug link needs its own new arming */
     if(AW_PitOwnsInput())return;}
#endif
    /* switched off: what was collected still goes out, then the block is given back */
    if(aw_remote.value<=0){AW_RemoteLogFlush();remote_release();return;}
    if(realtime<last_poll+poll_ms()/1000.0)return;
    last_poll=realtime;
    AW_RemoteLogFlush();
    remote_refused=0;   /* a refused block is asked for again here, at most twice a second */
    {long files=command_files;
    run_commands();
    /* DEBUG-TEXT-STREAM-SWITCH-73: a command file's lines are asked for: their replies print with the console stream
     * off, and reach this log when it is silent. console.c's two marks run in the command buffer around them (a mark
     * lost to a full buffer leaves more text shown, never less). */
    if(command_files!=files){Cbuf_InsertText("aw_remote_asked 1\n");Cbuf_AddText("aw_remote_asked 0\n");}}
    write_state();
}
/* V073-DEV4-73: the two marks above, alone in the command buffer, are not text a command added: the executor's several
 * command steps a frame (aw_exec.c chain, CONSOLE-HOST-CHANNEL-FAST-73) go on past them; a batch file's first frame ran
 * one step only while they waited there (the two changes met in the v0.0.73-dev4 merge) */
extern sizebuf_t cmd_text;             /* cmd.c: the command buffer */
int AW_RemoteOnlyAskedMarks(void)
{
    static const char mark[]="aw_remote_asked ";
    int at=0,n=(int)sizeof(mark)-1;const char *d=(const char *)cmd_text.data;
    while(at<cmd_text.cursize){
        if(cmd_text.cursize-at<n+2 || memcmp(d+at,mark,n) || (d[at+n]!='0' && d[at+n]!='1') || d[at+n+1]!='\n')return 0;
        at+=n+2;
    }
    return 1;
}
/* A heartbeat from long work inside one frame (S_ExtraUpdate's callers: catalogue reads, loads)
 * and from the modal loops that run their own key loop: the state file only, no command file,
 * at most twice a second of NOW (Sys_FloatTime: realtime stands still inside the frame). */
void AW_RemoteBusy(double now)
{
    ticks++;
    if(aw_remote.value<=0 || now<next_busy)return;
    next_busy=now+REMOTE_PERIOD;
    AW_RemoteLogFlush();
    write_state();
}
void AW_RemoteInit(void)
{
    Cvar_RegisterVariable(&aw_remote);Cvar_RegisterVariable(&aw_remote_dir);Cvar_RegisterVariable(&aw_remote_log);
    Cvar_RegisterVariable(&aw_remote_period);
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    Cvar_RegisterVariable(&serial_level);
    Cvar_RegisterVariable(&serial_poll_mode);
    if(COM_CheckParm("-awserial"))Cvar_Set("aw_serial_debug","2");
#endif
}
