/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/

#include "amiwind_version.h"
char *ID = "$VER: AmiWind " AMIWIND_VERSION "\r\n";

#include "quakedef.h"
#include "aw_log.h"
#include "aw_remote.h"
#include "aw_shotlog.h"
extern cvar_t aw_logs_live;
extern char com_cmdline[]; /* common.c: the start line as COM_InitArgv put it together */



// Amiga includes.
#include <proto/exec.h>
#include <exec/memory.h>
#include <proto/dos.h>
#include <dos/dos.h>
#include <dos/var.h>
#include <proto/intuition.h>
#include <intuition/intuition.h>
#include <intuition/intuitionbase.h>
#include <devices/input.h>
#include <devices/inputevent.h>
#include <exec/interrupts.h>
#include <devices/timer.h>
#include <proto/timer.h>



// External video window from vid_amiga.c
extern struct Window *video_window;

/* Intuition handles Left-Amiga+M before IDCMP_RAWKEY. Reserve M/N while our
 * window is active, including console input and an accidentally held qualifier.
 * Other applications and all other system shortcuts retain their events. */
static struct MsgPort *guard_port;
static struct IOStdReq *guard_io;
static struct Interrupt guard_handler;
static int guard_open,guard_added;
/* Amiga keys this handler saw held (raw 0x66/0x67): a latched Amiga qualifier without a
 * held key (left by a crashed program) made Intuition move the mouse pointer with the
 * cursor keys in the menu (ENGINE-CRASH-EXIT-KEYBOARD-36). */
static volatile UWORD guard_amiga_held;
/* INVENTORY-ARROWS-SCROLL-62:the raw keys that never carry an Amiga qualifier to Intuition on our screen, even while an
 * Amiga key looks held: M and N (screen flips) and the four cursor keys 0x4C..0x4F. With Amiga held, Intuition moves
 * the mouse pointer with the cursor keys (its keyboard mouse) and the game never sees them. On FS-UAE the host's
 * Super or Alt key is an Amiga key; a host shortcut (Alt-Tab, a workspace switch) takes its key-up away, the guard
 * then thinks it held, and every menu's arrows moved the pointer until a reboot. The game never uses Amiga+cursor. */
int AW_InputGuardKeyStrips(int raw){
    return raw==0x37 || raw==0x36 || (raw>=0x4C && raw<=0x4F);
}
struct InputEvent *AW_InputGuardEvents(struct InputEvent *events){
    struct InputEvent *e;int key;
    for(e=events;e;e=e->ie_NextEvent)
        if(e->ie_Class==IECLASS_RAWKEY && ((key=e->ie_Code&0x7f)==0x66 || key==0x67)){
            if(e->ie_Code&IECODE_UP_PREFIX)guard_amiga_held&=~(UWORD)(key==0x66?1:2);
            else guard_amiga_held|=(UWORD)(key==0x66?1:2);
        }
    if(video_window && IntuitionBase->FirstScreen==video_window->WScreen &&
       (video_window->Flags&WFLG_WINDOWACTIVE))
        for(e=events;e;e=e->ie_NextEvent)
            if(e->ie_Class==IECLASS_RAWKEY && (AW_InputGuardKeyStrips(e->ie_Code&0x7f) || !guard_amiga_held))
                e->ie_Qualifier&=~(IEQUALIFIER_LCOMMAND|IEQUALIFIER_RCOMMAND);
    return events;
}
/* Mouse buttons and moves on the game screen never carry an Amiga qualifier to Intuition: with it
 * (held, or latched by a crashed program) a click dragged the game screen or reached the AmigaDOS
 * screen behind it (UI-MAP-CLICK-DRAGS-SCREEN-36). The game still gets every button and move (IDCMP);
 * other screens and every key keep their qualifiers. */
struct InputEvent *AW_InputGuardMouse(struct InputEvent *events){
    struct InputEvent *e;
    if(video_window && IntuitionBase->FirstScreen==video_window->WScreen &&
       (video_window->Flags&WFLG_WINDOWACTIVE))
        for(e=events;e;e=e->ie_NextEvent)
            if(e->ie_Class==IECLASS_RAWMOUSE)e->ie_Qualifier&=~(IEQUALIFIER_LCOMMAND|IEQUALIFIER_RCOMMAND);
    return events;
}
/* input.device supplies the event list in A0; the C compiler uses the stack. Mouse first, then keys. */
extern void AW_InputGuardEntry(void);
__asm__(".text\n.globl _AW_InputGuardEntry\n_AW_InputGuardEntry:\n"
        "move.l %a0,-(%sp)\njsr _AW_InputGuardMouse\naddq.l #4,%sp\n"
        "move.l %d0,-(%sp)\njsr _AW_InputGuardEvents\naddq.l #4,%sp\nrts\n");
void AW_InputGuardShutdown(void){
    if(guard_added){guard_io->io_Command=IND_REMHANDLER;guard_io->io_Data=&guard_handler;
        DoIO((struct IORequest *)guard_io);guard_added=0;}
    if(guard_open){CloseDevice((struct IORequest *)guard_io);guard_open=0;}
    if(guard_io){DeleteIORequest((struct IORequest *)guard_io);guard_io=NULL;}
    if(guard_port){DeleteMsgPort(guard_port);guard_port=NULL;}
}
/* Every exit route removes the handler (ENGINE-CRASH-EXIT-KEYBOARD-36): a handler left in
 * input.device's chain after exit() runs from freed memory, latches the shift/caps state and
 * eats M and N in the AmigaDOS shell. Sys_Error and Sys_Quit remove it first, before any
 * shutdown step that could fail again; atexit covers every other exit(). */
static int guard_atexit;
void AW_InputGuardInit(void){
    if(guard_added)return;
    if(!guard_atexit){atexit(AW_InputGuardShutdown);guard_atexit=1;}
    guard_port=CreateMsgPort();if(!guard_port)goto failed;
    guard_io=(struct IOStdReq *)CreateIORequest(guard_port,sizeof(*guard_io));if(!guard_io)goto failed;
    if(OpenDevice("input.device",0,(struct IORequest *)guard_io,0))goto failed;
    guard_open=1;memset(&guard_handler,0,sizeof(guard_handler));
    guard_handler.is_Node.ln_Type=NT_INTERRUPT;guard_handler.is_Node.ln_Pri=60;
    guard_handler.is_Node.ln_Name="AmiWind screen keys";
    guard_handler.is_Code=(VOID (*)())AW_InputGuardEntry;
    guard_io->io_Command=IND_ADDHANDLER;guard_io->io_Data=&guard_handler;
    if(DoIO((struct IORequest *)guard_io))goto failed;
    guard_added=1;Con_Printf("M/N protected before Intuition; debug Alt+M shows desktop.\n");return;
failed:
    AW_InputGuardShutdown();Con_Printf("Screen key protection unavailable. Release the Amiga modifier if M/N changes screens.\n");
}

// Dedicated server flag (not used on Amiga but needed for host.c)
qboolean isDedicated = FALSE;

// Mouse stuff.
int mouseX = 0;
int mouseY = 0;
qboolean mouse_has_moved = false;
static cvar_t aw_input_trace={"aw_input_trace","0"};
static void desktop(void){
    if(!AW_DebugOverlaysEnabled() || !video_window)return;
    IN_AWClearButtons();Key_ClearStates();
    ScreenToBack(video_window->WScreen);
}
void AW_InputDebugInit(void){
    Cvar_RegisterVariable(&aw_input_trace);Cmd_AddCommand("aw_desktop",desktop);
}

#define RAWKEY_NM_WHEEL_UP      0x7A
#define RAWKEY_NM_WHEEL_DOWN    0x7B


static quakeparms_t quakeparms;
/* Use checked Exec allocation for the large hunk; preserve the raw pointer. */
static void *aw_heap_allocation;
static ULONG aw_heap_allocation_size;



#ifndef NDEBUG
/* DEBUG.TXT, the console copy, is a diagnostic log held in memory and written
 * at exit, on a fatal error or with dbg savelogs (aw_log.c); aw_logs_live 1
 * writes it as it happens. If it cannot be created (for example the volume is
 * still being validated and the player chose Cancel) the game runs without it
 * instead of stopping, and it is not retried on every print
 * (BOOT-VOLUME-NOT-VALIDATED-33). */
void Sys_Printf (char *message, ...)
{
	va_list		argptr;
	char		text[1024];

    va_start (argptr, message);
    vsnprintf (text, sizeof(text), message, argptr);
    va_end (argptr);

    AW_LogWrite(AW_LOG_DEBUG, text);
}
#endif


void IN_MLookDown (void);

// Timer function prototype (implemented in amiga_stubs.c)
void timer(unsigned int *clock);

// Timer functions from original awinquake
/* ENGINE-FLOATTIME-DIV64-35: seconds between two EClock readings with one
 * 64-bit subtraction and one multiply. timer() divides the 64-bit tick count
 * twice per call (library routines, not FPU instructions) to make seconds and
 * microseconds that Sys_FloatTime then joined again; the mixer and the frame
 * loop call it several times per frame. */
/* aw_eclock_seconds begin */
static double AW_EClockSeconds (unsigned long hi, unsigned long lo,
                                unsigned long base_hi, unsigned long base_lo,
                                double tick_seconds)
{
  unsigned long dlo = (lo - base_lo) & 0xffffffffUL;
  unsigned long dhi = (hi - base_hi - (lo < base_lo)) & 0xffffffffUL;
  return ((double)dhi * 4294967296.0 + (double)dlo) * tick_seconds;
}
/* aw_eclock_seconds end */

#ifndef __PPC__
extern struct Device *TimerBase;
extern ULONG eclocks_per_second;
#endif

double Sys_FloatTime (void)
{
#ifndef __PPC__
  static unsigned int basetime=0;
  static int eclock_based = 0;
  static ULONG base_hi, base_lo;
  static double tick_seconds, offset, last;
  unsigned int clock[2];

  if (TimerBase != NULL && eclocks_per_second > 0) {
    struct EClockVal e;
    ReadEClock (&e);
    if (!eclock_based) {
      /* Continue from the last value of the start-up path below. */
      eclock_based = 1;
      base_hi = e.ev_hi;
      base_lo = e.ev_lo;
      tick_seconds = 1.0 / eclocks_per_second;
      offset = last;
    }
    last = offset + AW_EClockSeconds (e.ev_hi, e.ev_lo, base_hi, base_lo, tick_seconds);
    return last;
  }
  if (eclock_based)
    return last;   /* timer closed at shutdown: hold the clock */
  timer (clock);
  if (!basetime)
    basetime = clock[0];
  last = (clock[0]-basetime) + clock[1] / 1000000.0;
  return last;
#else
  unsigned int clock[2];

  ppctimer (clock);
#ifdef __VBCC__  /* work around bug in VBCC */
  return (((double)clock[0]) * (2147483648.0 + 2147483648.0) +
          (double)clock[1]) * clocks2secs;
#else
  return (((double)clock[0]) * 4294967296.0 + (double)clock[1]) *
         clocks2secs;
#endif
#endif
}

char *Sys_ConsoleInput (void)
{
	return NULL;
}

void Sys_Sleep (void)
{
}

void Sys_HighFPPrecision (void)
{
}

void Sys_LowFPPrecision (void)
{
}

/* The game heap (Quake's Hunk). The builder's --heap-mb N sets it through the
 * generated amiwind_heap.h; the start argument -heapmb N overrides it for one
 * start. Both are used exactly as asked; above AMIWIND_HEAP_SAFE_MB, the
 * largest size tested on the 16 MiB Fast RAM baseline (the least that
 * starts), the start says so and goes on. The whole game needs 32 MiB of Fast
 * RAM, the safe minimum (RAM-REQUIREMENT-32MB-48); more is used automatically
 * (aw_heapsize.c, chim_world.c). */
#include "amiwind_heap.h"
#include "aw_heapsize.h"
#ifndef AMIWIND_HEAP_MB
/* Expanded starting area plus renderer and actor cache, within the 16 MiB
 * Fast RAM baseline. Chip RAM remains reserved for hardware. */
#define AMIWIND_HEAP_MB 11
#endif
#define AMIWIND_HEAP_SAFE_MB 11

/* Fast RAM under the safe minimum (AW_FAST_RAM_SAFE_MB, generated): the size
 * found in whole MB (Exec's slack counted, as the boot check does), 0 when
 * there is enough. The boot check already showed the note and counted down
 * (ENTER skips); the engine says it again without a wait: on the CLI before the heap,
 * on the console after Host_Init and on the startup logo (aw_movie.c). */
static long aw_fast_ram_short_mb;
extern char aw_fast_ram_screen[256];
extern long aw_fast_ram_found_mb;

static void Sys_FastRamNote(void) {
    char line[320];
    unsigned long kib = (unsigned long)AvailMem(MEMF_FAST|(1L<<19)) / 1024UL;
    if (kib >= (unsigned long)(AW_FAST_RAM_SAFE_MB*1024L - AW_FAST_RAM_SLACK_KIB))
        return;
    aw_fast_ram_short_mb = (long)((kib + AW_FAST_RAM_SLACK_KIB) / 1024UL);
    /* aw_scene.c: CHIM rooms marked for 32 MB are refused at their door (CHIM-ROOM-16MB-REFUSAL-48) */
    aw_fast_ram_found_mb = aw_fast_ram_short_mb > 0 ? aw_fast_ram_short_mb : 1;
    sprintf(line, AW_FAST_RAM_NOTE "\n", aw_fast_ram_short_mb);
    PutStr(line);
    snprintf(aw_fast_ram_screen, sizeof(aw_fast_ram_screen), AW_FAST_RAM_SCREEN, aw_fast_ram_short_mb);
}

/* The smallest heap in whole MiB: host.c Host_Init stops the game below MINIMUM_MEMORY, whatever is free (ENGINE-ARGS-32). */
#define AW_HEAP_LEAST_MB ((MINIMUM_MEMORY + 0xFFFFF)/0x100000)

/* -heapmb N from the start arguments (before COM_InitArgv, which runs after the
 * heap is allocated); 0 when absent or not a number from AW_HEAP_LEAST_MB to 2047. */
static int Sys_HeapArgument(int argc, char **argv) {
    int i, value;
    const char *p;
    for (i = 1; i + 1 < argc; i++) {
        if (strcmp(argv[i], "-heapmb"))
            continue;
        for (value = 0, p = argv[i+1]; *p >= '0' && *p <= '9' && value < 4096; p++)
            value = value*10 + (*p - '0');
        if (*p || value < AW_HEAP_LEAST_MB || value > 2047) {
            char line[112];
            sprintf(line, "AmiWind: -heapmb takes a whole number of MiB from %d to 2047; the heap is sized as without it.\n",
                    AW_HEAP_LEAST_MB);
            PutStr(line);
            return 0;
        }
        return value;
    }
    return 0;
}

/* The heap grown into spare Fast RAM for this start (aw_heapsize.c), said on
 * the console once it runs; 0: the built size or -heapmb. */
static int aw_heap_grown;

/* config.cfg's aw_autoram 0 (Options > Video > Extra RAM: Off) keeps the built heap.
 * BOOT-CONFIG-READ-CUT-8K-75: the file is read to its end through 256 bytes on the stack, each piece fed to the rule
 * (aw_heapsize.c AW_HeapAutoOffFeed, which matches a line cut between two reads), and the read stops at the line.
 * It was read into an 8 KiB static: a config.cfg longer than 8,191 bytes lost the line when it came later, and the
 * 8 KiB stayed taken for the whole game. Kept out of line so the buffer is not part of main's frame for the game. */
static __attribute__((noinline)) int Sys_AutoRamOff(void) {
    char piece[256];
    int state = AW_HEAP_AUTOOFF_START, off = 0;
    FILE *f = fopen("PROGDIR:id1/config.cfg", "rb");
    size_t n;
    if (!f)
        return 0;
    while (!off && (n = fread(piece, 1, sizeof(piece), f)) > 0)
        off = AW_HeapAutoOffFeed(&state, piece, n);
    fclose(f);
    return off;
}

static void Sys_Init(int heap_mb) {
    char line[200];

    Sys_FastRamNote();
    // Allocate memory.
    if (heap_mb <= 0) {
        /* In this order, one statement each (BOOT-CONFIG-READ-CUT-8K-75): config.cfg is read and closed first, so what
         * the C library took for the file is given back before the free Fast RAM is measured, then all of it, then
         * the largest block, which the heap allocation below takes from. The three were arguments of one call, in
         * an order the compiler chose (it read the file first, then the total, then the largest block). */
        int off = Sys_AutoRamOff();
        ULONG total = AvailMem(MEMF_FAST|(1L<<19));
        ULONG largest = AvailMem(MEMF_FAST|MEMF_LARGEST);
        heap_mb = AW_HeapAuto(AMIWIND_HEAP_MB, 0, largest, total, off, &aw_heap_grown);
    }
    if (aw_heap_grown) {
        sprintf(line, "AmiWind: game heap %d MiB (built %d MiB), grown into spare Fast RAM; -heapmb N sets it.\n",
                heap_mb, AMIWIND_HEAP_MB);
        PutStr(line);
    }
    else if (heap_mb > AMIWIND_HEAP_SAFE_MB) {
        sprintf(line, "AmiWind: WARNING: game heap %d MiB is above the %d MiB tested on the 16 MiB Fast RAM baseline; starting as asked.\n",
                heap_mb, AMIWIND_HEAP_SAFE_MB);
        PutStr(line);
    }
    quakeparms.memsize = heap_mb*1024*1024;

    /* The SDK malloc failure path can trap before returning NULL. Keep this
     * large, fixed allocation in Fast RAM and report a normal startup error.
     * Leave up to 15 bytes of headroom for Quake's 16-byte hunk alignment. */
    quakeparms.memsize = (quakeparms.memsize+15)&~15;
    aw_heap_allocation_size = (ULONG)quakeparms.memsize + 15;
    aw_heap_allocation = AllocMem(aw_heap_allocation_size, MEMF_FAST|MEMF_PUBLIC);
    if (!aw_heap_allocation) {
        sprintf(line, "AmiWind: cannot allocate the %d MiB game heap in Fast RAM.\n"
                "Use more Fast RAM (32 MiB, the safe minimum for the whole game), or a smaller -heapmb, then reboot.\n", heap_mb);
        PutStr(line);
        AW_PlatformClose();
        exit(EXIT_FAILURE);
    }
    quakeparms.membase = (void *)(((ULONG)aw_heap_allocation + 15) & ~15UL);

    // Mouse look by default.
    IN_MLookDown();
}

void Sys_Quit(void) {

	AW_InputGuardShutdown();	/* first: ENGINE-CRASH-EXIT-KEYBOARD-36 */
	Host_Shutdown();

	if (quakeparms.membase) {
        FreeMem(aw_heap_allocation, aw_heap_allocation_size);
        aw_heap_allocation = NULL;
        quakeparms.membase = NULL;
    }

    /* Exit game: the in-memory diagnostic logs go to disk once, here. */
    AW_LogFlushAll();
    AW_LogClose();



    PutStr("To restart AmiWind, type: amiwind\n");
	AW_PlatformClose();
	exit(EXIT_SUCCESS);
}


void Sys_Error (char *error, ...)
{
	va_list		argptr;
	char		text[1024];
    BPTR errorFileHandle, errorLock;
    LONG errorLength, verified, chunk, received;
    char verifyBytes[64];
    qboolean errorSaved = false;
    char errorPath[512];


    va_start (argptr, error);
    vsnprintf (text, sizeof(text), error, argptr);
    va_end (argptr);
    /* First, before anything that could fail again: the input handler leaves the
     * input.device chain (ENGINE-CRASH-EXIT-KEYBOARD-36). */
    AW_InputGuardShutdown();

    /* Capture allocator state before shutdown releases caches and heap. */
    AW_HeapAuditPhase(NULL,"fatal-exit");
    /* a test session's console copy (collected in memory, SESSION-STALL-AFTER-LONG-FRAME-62) gets the
     * fatal-exit note now, before any shutdown step that could fail again */
    AW_RemoteLogFlush();
    /* dbg logtofile (aw_shotlog.c): the open segment's collected lines and the error, no place (the state may be bad) */
    AW_LogToFileFatal(text);
    /* DOS calls avoid the allocating stdio path during heap exhaustion.
     * Resolve the file itself so the displayed path matches this launch's cwd. */
    strcpy(errorPath,"ERROR.TXT (in the launch directory)");
    errorLength = (LONG)strlen(text);
    errorFileHandle = Open("ERROR.TXT",MODE_NEWFILE);
    if (errorFileHandle) {
        errorSaved = Write(errorFileHandle,text,errorLength) == errorLength;
        if (!Close(errorFileHandle)) errorSaved = false;
        if (errorSaved) {
            /* Read back in small fixed chunks; never allocate another report.
             * Require identical contents and EOF, not merely a successful open. */
            errorFileHandle = Open("ERROR.TXT",MODE_OLDFILE);
            if (!errorFileHandle) errorSaved = false;
            else {
                verified = 0;
                while (errorSaved && verified < errorLength) {
                    chunk = errorLength - verified;
                    if (chunk > (LONG)sizeof(verifyBytes)) chunk = sizeof(verifyBytes);
                    received = Read(errorFileHandle,verifyBytes,chunk);
                    if (received != chunk || memcmp(verifyBytes,text+verified,chunk))
                        errorSaved = false;
                    else verified += chunk;
                }
                if (errorSaved && Read(errorFileHandle,verifyBytes,1) != 0)
                    errorSaved = false;
                if (!Close(errorFileHandle)) errorSaved = false;
            }
        }
        if (errorSaved) {
            errorLock = Lock("ERROR.TXT",ACCESS_READ);
            if (errorLock) {
                if (!NameFromLock(errorLock,errorPath,sizeof(errorPath)))
                    strcpy(errorPath,"ERROR.TXT (in the launch directory)");
                UnLock(errorLock);
            }
        }
    }

	Host_Shutdown();
    /* The in-memory diagnostic logs (heap audit with its fatal-exit phase,
     * console copy) go to disk after the crash report. */
    AW_LogFlushAll();
    AW_LogClose();

	if (quakeparms.membase) {
        FreeMem(aw_heap_allocation, aw_heap_allocation_size);
        aw_heap_allocation = NULL;
        quakeparms.membase = NULL;
    }



	AW_PlatformClose();
    /* Print after closing the game screen so AmigaDOS retains the reason.
     * Only the fatal path runs this; ERROR.TXT remains the durable copy. */
    PutStr("\n------------------------------------------------------\n"
           "AmiWind v" AMIWIND_VERSION " crashed!\n"
           "Crash details: ");
    PutStr(text[0] ? text : "No reason was provided.");
    PutStr("\n\n");
    if (errorSaved) {
        PutStr("Crash log is at ");
        PutStr(errorPath);
        PutStr("\n");
    } else {
        PutStr("Crash log could not be verified at ERROR.TXT (in the launch directory).\n"
               "Please copy the crash details shown above.\n");
    }
    PutStr("------------------------------------------------------\n"
           "To restart AmiWind, try typing: amiwind\n");
	exit(EXIT_FAILURE);
}






void Sys_SendKeyEvents(void) {

  ULONG class;
  UWORD code,qualifier;
  WORD mousex, mousey;
  struct IntuiMessage *msg;


  if (video_window != NULL) {
    while ((msg = (struct IntuiMessage *)GetMsg (video_window->UserPort)) != NULL) {
        class = msg->Class;
        code = msg->Code;
        qualifier = msg->Qualifier;
        mousex = msg->MouseX;
        mousey = msg->MouseY;
        ReplyMsg ((struct Message *)msg);

        switch (class) {
        case IDCMP_ACTIVEWINDOW:
        case IDCMP_INACTIVEWINDOW:
            AW_WorldUICancelDrag();IN_AWClearButtons();Key_ClearStates();break;
        case IDCMP_RAWKEY:
            Key_AmigaQualifierKey(code);
            Key_AmigaQualifiers(qualifier);
            /* The complete qualifier mask preserves the other Shift/Alt key. */
            if((code&0x7f)>=0x60 && (code&0x7f)<=0x67)break;
            if(aw_input_trace.value)Con_Printf("Input raw %ld qualifier %ld\n",(long)code,(long)qualifier);
            switch (code) {
                case RAWKEY_NM_WHEEL_UP:
	Key_Event(K_MWHEELUP, true);
	Key_Event(K_MWHEELUP, false);
	break;

                case RAWKEY_NM_WHEEL_DOWN:
	Key_Event(K_MWHEELDOWN, true);
	Key_Event(K_MWHEELDOWN, false);
	break;

                default:
                    if(Key_AmigaRaw(code))Key_Event(Key_AmigaRaw(code),(code & IECODE_UP_PREFIX)==0);
                    break;
            }
            break;

        case IDCMP_MOUSEBUTTONS:
          Key_AmigaQualifiers(qualifier);
          switch (code) {
            case IECODE_LBUTTON:
              Key_Event (K_MOUSE1, true);
              break;
            case IECODE_LBUTTON + IECODE_UP_PREFIX:
              Key_Event (K_MOUSE1, false);
              break;
            case IECODE_MBUTTON:
              Key_Event (K_MOUSE2, true);
              break;
            case IECODE_MBUTTON + IECODE_UP_PREFIX:
              Key_Event (K_MOUSE2, false);
              break;
            case IECODE_RBUTTON:
              Key_Event (K_MOUSE3, true);
              break;
            case IECODE_RBUTTON + IECODE_UP_PREFIX:
              Key_Event (K_MOUSE3, false);
              break;
            default:
              break;
          }
          break;

        case IDCMP_MOUSEMOVE:
          if(aw_input_trace.value)Con_Printf("Input mouse %ld %ld qualifier %ld\n",(long)mousex,(long)mousey,(long)qualifier);
          IN_AWMouseEvent(mousex, mousey);
          break;

        default:
          break;
        }
    }
  }
}


//=============================================================================



/* Frame times in double, as id's own Sys loops (sys_linux.c): a float holds
 * Sys_FloatTime's seconds since start to 1 ms after about 4.5 hours and to
 * 4 ms after about 18, so long sessions quantised or stalled their frame
 * deltas (ENGINE-FRAME-TIME-FLOAT-35). The 68040/060 FPU subtracts doubles
 * natively; only the difference goes to Host_Frame as before. */
static void RunGameLoop(void)
{
    double newtime;
    double oldtime;

    // Never exits
    oldtime = Sys_FloatTime();
    while (true) {
        newtime = Sys_FloatTime();

        Host_Frame(newtime - oldtime);

        oldtime = newtime;
	}
}


/* BOOT-VOLUME-NOT-VALIDATED-33. When the last session ended while the boot
 * volume had changes in flight (emulator closed, reset or killed during a
 * save or log write), AmigaOS validates the volume at the next boot. Until
 * that finishes the volume is read-only: the engine's first write opens
 * "Volume ... is not validated" (Retry/Cancel; Cancel stopped the game).
 * On a fast emulated CPU the boot check's countdown hides the validation;
 * on a slow cycle-exact one it runs about a minute. So wait for it here,
 * before anything is written. The local shell variable
 * AmiWindValidateWait=0 (Set in S:startup-sequence) keeps the previous
 * immediate start. GVF_LOCAL_ONLY: never touch ENV:, which the boot disk
 * does not assign. The wait gives up after AW_VALIDATE_WAIT_LIMIT seconds. */
/* aw_validate_wait begin */
#ifndef AW_VALIDATE_WAIT_LIMIT
#define AW_VALIDATE_WAIT_LIMIT 900
#endif
static int AW_WaitBootVolumeValidated(void)
{
    struct InfoData *info;
    BPTR lock;
    char value[8];
    int seconds = 0, waited = 0;

    if (GetVar("AmiWindValidateWait", value, sizeof value, GVF_LOCAL_ONLY) > 0 && value[0] == '0')
        return -1;
    lock = Lock("PROGDIR:", ACCESS_READ);
    if (!lock) return 0;
    info = AllocVec(sizeof(*info), MEMF_PUBLIC | MEMF_CLEAR);
    if (info) {
        while (seconds < AW_VALIDATE_WAIT_LIMIT && Info(lock, info) &&
               info->id_DiskState == ID_VALIDATING) {
            if (!waited) {
                PutStr("The game volume is being validated: the last session\n"
                       "did not end cleanly. Waiting for AmigaOS to finish...\n");
                waited = 1;
            }
            Delay(50);
            seconds++;
        }
        FreeVec(info);
    }
    UnLock(lock);
    if (waited)
        PutStr(seconds < AW_VALIDATE_WAIT_LIMIT ? "Volume validated.\n"
               : "Validation still running; starting anyway.\n");
    return seconds;
}
/* aw_validate_wait end */

/* The boot image uses the AmigaDOS shell. Do not link icon tooltype support:
 * some ROMs load icon.library from disk even before main() is entered. */
/* ENGINE-STACK-UNCHECKED-35: the pak directory alone takes 128 KiB of
 * stack (COM_LoadPackFile), and nothing checked the stack the game was
 * started with: a small one overwrote memory instead of stopping. The boot
 * disk runs "Stack 300000"; tc_SPUpper - tc_SPLower is the stack this program
 * runs on (RunCommand and Workbench start-up both set it). */
#define AW_MIN_STACK 262144UL
static int AW_StackTooSmall(void)
{
    struct Task *task = FindTask(NULL);
    unsigned long size = (unsigned long)task->tc_SPUpper - (unsigned long)task->tc_SPLower;
    char message[200];
    if (size >= AW_MIN_STACK)
        return 0;
    snprintf(message, sizeof(message),
             "AmiWind needs a stack of at least %lu bytes; it was started with %lu.\nRun \"Stack 300000\" first (the AmiWind boot disk does).\n",
             AW_MIN_STACK, size);
    PutStr(message);
    return 1;
}

/* ENGINE-ARGS-32. The C library's start code hands main one argument on every start from a shell, whatever the line said,
 * so no start option was ever found. AmigaOS keeps the rest of the line (GetArgStr). Only AmiWind's own four options are
 * taken from it, each with a whole number in its range, before the heap is taken. A line that holds anything else is not
 * used at all, and the shell and the console say why: lines written while every option was ignored may carry Quake's own
 * (-record writes over quake.vcr, -listen and -dedicated open a server, -game looks for its files elsewhere), and half a
 * line, or an option without its number, would ask for something nobody wrote. */
/* aw_start_line begin */
#define AW_START_OPTIONS 4
#define AW_START_LETTERS 16	/* the longest option or number and its end */
typedef struct {
    const char *name;
    long low, high;	/* the number's range; high 0: the option takes none */
    int zero;		/* 0 is a number of its own below the range */
} aw_start_option_t;
static const aw_start_option_t aw_start_options[AW_START_OPTIONS] = {
    {"-heapmb", AW_HEAP_LEAST_MB, 2047, 0},	/* MiB (Sys_HeapArgument) */
    {"-surfcachesize", 512, 16384, 0},		/* KB (vid_amiga.c AW_SurfaceCacheAsked) */
    {"-chimcache", 256, 1048576, 1},		/* KiB (chim/chim_world.c CacheBank); 0: no cache beside the heap */
    {"-awserial", 0, 0, 0}			/* aw_remote.c, aw_serial_amiga.h: the debug output on the serial port from the start */
};

/* argv[0] is the caller's; the line's words follow it, copied into `text`. Returns argc: 1 when the line is empty or not
 * used; *why is then the reason, in words, or empty. */
static int Sys_StartLine(const char *line, char text[][AW_START_LETTERS], char **argv, char *why, int size)
{
    int argc = 1, waiting = -1, letters, i, seen[AW_START_OPTIONS];
    const char *word;
    long value;

    *why = 0;
    for (i = 0; i < AW_START_OPTIONS; i++)
        seen[i] = 0;
    while (line) {
        while (*line == ' ' || *line == '\t' || *line == '\r')
            line++;
        if (!*line || *line == '\n')
            break;
        for (word = line; *line && *line != ' ' && *line != '\t' && *line != '\r' && *line != '\n'; line++)
            ;
        letters = (int)(line - word);
        if (waiting >= 0) {
            const aw_start_option_t *o = &aw_start_options[waiting];
            for (value = 0, i = 0; i < letters && word[i] >= '0' && word[i] <= '9' && value <= o->high; i++)
                value = value*10 + (word[i] - '0');
            if (i < letters || letters >= AW_START_LETTERS || value > o->high || (value < o->low && !(o->zero && value == 0)))
                break;
            waiting = -1;
        } else {
            for (i = 0; i < AW_START_OPTIONS; i++)
                if ((int)strlen(aw_start_options[i].name) == letters && !strncmp(aw_start_options[i].name, word, letters))
                    break;
            if (i == AW_START_OPTIONS || seen[i]) {
                snprintf(why, size, "\"%.*s\" %s", letters > 24 ? 24 : letters, word,
                         i == AW_START_OPTIONS ? "is not a start option" : "stands there twice");
                argv[1] = NULL;
                return 1;
            }
            seen[i] = 1;
            if (aw_start_options[i].high)
                waiting = i;
        }
        memcpy(text[argc-1], word, letters);
        text[argc-1][letters] = 0;
        argv[argc] = text[argc-1];
        argc++;
    }
    if (waiting >= 0) {
        snprintf(why, size, "%s needs a whole number %sfrom %ld to %ld", aw_start_options[waiting].name,
                 aw_start_options[waiting].zero ? "0 or " : "", aw_start_options[waiting].low, aw_start_options[waiting].high);
        argc = 1;
    }
    argv[argc] = NULL;
    return argc;
}
/* aw_start_line end */

/* The words stay for the whole game: com_argv points at them. */
static char start_text[AW_START_OPTIONS*2][AW_START_LETTERS];
static char *start_argv[AW_START_OPTIONS*2 + 2] = {"AmiWind", NULL};

#if AW_ASM_MATHS
/* Engine profile: upstream's mathlib_68k.s AngleVectors calls mathieeedoubtrans.library,
 * opened once here (docs/ENGINE_PROFILES.md). */
extern void InitMathLib(void);
#endif

int main(int argc, char *argv[]) {
    char why[96];	/* why a start line was not used (ENGINE-ARGS-32) */
    int i;
    why[0] = 0;
    if (AW_StackTooSmall())
        return RETURN_FAIL;
#if AW_ASM_MATHS
    InitMathLib();
#endif
    AW_PlatformInit();
    PutStr("Loading AmiWind v");
    /* Referencing the tag keeps Amiga Version-command metadata in the executable. */
    PutStr(ID + sizeof("$VER: AmiWind ") - 1);
    /* Diagnostic logs stay in memory unless aw_logs_live is set (from the
     * configuration, dbg logs live on or a --live-logs build). */
    AW_LogUseSwitch(&aw_logs_live.value);
    /* Before the first write (saves, settings, live logs). */
    AW_WaitBootVolumeValidated();
    if (argc == 0) { argc = 1; argv = start_argv; } /* started from Workbench: no line, argv is its message */
    else if (argc == 1) { /* ENGINE-ARGS-32 */
        argc = Sys_StartLine((const char *)GetArgStr(), start_text, start_argv, why, sizeof(why));
        argv = start_argv;
        if (why[0]) {
            PutStr("AmiWind: the start line is not used: ");
            PutStr(why);
            PutStr(".\n");
        }
    }
    Sys_Init(Sys_HeapArgument(argc, argv));
    COM_InitArgv(argc, argv);
    quakeparms.basedir = "PROGDIR:";
    quakeparms.cachedir = NULL;
    quakeparms.argc = com_argc;
    quakeparms.argv = com_argv;
    Host_Init(&quakeparms);
    if (why[0])
        Con_Printf("The start line is not used: %s\n", why);
    for (i = 1; i < argc; i++)
        Con_Printf(i == 1 ? "Start options: %s" : " %s", argv[i]);
    if (argc > 1)
        Con_Printf("\n");
    if (aw_fast_ram_short_mb)
        Con_Printf(AW_FAST_RAM_NOTE "\n", aw_fast_ram_short_mb);
    if (aw_heap_grown)
        Con_Printf("Memory: game heap %ld MiB, grown from the built %ld MiB into spare Fast RAM (-heapmb N sets it)\n",
                   (long)(quakeparms.memsize/1048576), (long)AMIWIND_HEAP_MB);
    RunGameLoop();
    return EXIT_SUCCESS;
}
