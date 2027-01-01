/* SPDX-License-Identifier: GPL-2.0-or-later
 * Frame spikes ("chim spikes MS"): every frame that takes MS milliseconds or
 * more prints one console line naming what ran in it (map load, CHIM index,
 * prime, chunk tick, reads, sounds, models), so a pause in play is tied to
 * the work that caused it (CHIM-CROSSING-SYNC-LOAD-43). Console: "chim spikes
 * MS" (0: off, the default: one integer test per site), "chim spikes report"
 * sums them (no registered command or cvar of its own).
 */
#ifndef AW_SPIKE_H
#define AW_SPIKE_H

enum
{
	AW_SP_SPAWN,		/* SV_SpawnServer: the whole server side of a map load */
	AW_SP_MAPFILE,		/* the world model file read and decoded (Mod_ForName of the map) */
	AW_SP_CHIM_INDEX,	/* CHIM: chim/world.cwi read and decoded at map start */
	AW_SP_CHIM_BEGIN,	/* CHIM: the rest of the map start (frame pack, far terrain, frame world) */
	AW_SP_CLINFO,		/* client: server info, model and sound precache, R_NewMap */
	AW_SP_PRIME,		/* CHIM: the ring loaded around the arrival before play */
	AW_SP_TICK,			/* CHIM: the per-frame ring tick (streamed loads) */
	AW_SP_LINK,			/* CHIM: the per-frame client link */
	AW_SP_READ,			/* CHIM: time inside pack reads (nested in the above) */
	AW_SP_SOUND,		/* a sound loaded from disk (S_LoadSound past the cache) */
	AW_SP_PREFETCH,		/* CHIM prefetch slices in spare frame time */
	/* the host frame's stages (host.c), printed from 2 ms */
	AW_SP_CBUF,			/* console commands (a map change runs here) */
	AW_SP_SERVER,		/* Host_ServerFrame */
	AW_SP_CLIENT,		/* CL_ReadFromServer */
	AW_SP_SCREEN,		/* SCR_UpdateScreen: the frame drawn */
	AW_SP_SNDUPD,		/* S_Update */
	AW_SP_SCENE,		/* AW_SceneTick: crossings and doors */
	AW_SP_SAVE,			/* AW_SaveTick: autosaves */
	AW_SP_WINDOW,		/* CHIM type 1: frames joining or leaving the window (nested in the tick) */
	/* finer parts of the frame (TRADEHOUSE-LONG-FRAME-59), printed from 2 ms like the stages */
	AW_SP_MODAL,		/* AW_ModalFrame: open windows (strip, talk, inventory) */
	AW_SP_MWSCRIPT,		/* AW_MwscriptTick: compiled game scripts */
	AW_SP_TICKS,		/* the other end-of-frame ticks (quick character, test box, intro, wait, kits) */
	AW_SP_PSTART,		/* SV_Physics: the progs' StartFrame */
	AW_SP_ENTS,			/* SV_Physics: every entity's physics and think (the slowest one is named) */
	AW_SP_COMPANION,	/* AW_CompanionPhysics */
	AW_SP_COMBAT,		/* AW_CombatPhysics */
	AW_SP_AMBIENT,		/* AW_AmbientPhysics: the residents' Wander packages */
	AW_SP_ROOM,			/* AW_ActorsRoomTick */
	AW_SP_ITEMS,		/* AW_ItemsCarriedUpdate */
	AW_SP_MAGIC,		/* the magic frame (recharge, effects) */
	AW_SP_LAVA,			/* AW_LavaPhysics */
	AW_SP_RUNCLIENTS,	/* SV_RunClients: the player's move and commands */
	AW_SP_SENDMSG,		/* SV_SendClientMessages */
	AW_SP_AMBSCAN,		/* aw_ambient.c: the once-a-second scan for actors (table lookups, routes read) */
	AW_SP_AMBAGGRO,		/* aw_ambient.c: the aggro checks (nested in ambient) */
	AW_SP_AMBCHOOSE,	/* aw_ambient.c: idles and destinations picked */
	AW_SP_AMBWALK,		/* aw_ambient.c: the walking steps */
	AW_SP_INPUT,		/* Sys_SendKeyEvents + IN_Commands */
	AW_SP_REMOTE,		/* AW_RemotePoll: test sessions' command and state files */
	AW_SP_NET,			/* NET_Poll + CL_SendCmd */
	AW_SP_HOSTCON,		/* Host_GetConsoleCommands */
	AW_SP_AUDIOX,		/* CDAudio_Update + S_ExtraUpdate + AW_StreamPresented */
	AW_SP_TAIL,			/* the frame's last calls (CD audio, profile counters) */
	AW_SP_SLOTS
};

#ifdef AMIGA
extern int aw_spike_on;
void AW_SpikeAdd (int slot, double seconds, long bytes);
void AW_SpikeFrame (void);
void AW_SpikeInit (void);
void AW_SpikeSet (int ms);
int AW_SpikeThreshold (void);
void AW_SpikeReport (void);
void AW_SpikeEnt (int num, double seconds);	/* the slowest entity of the frame's physics loop */
double Sys_FloatTime (void);
/* ARRIVAL-LONG-FRAME-DEV6-59: file work per frame, counted always (one add per call): every file looked up by
 * name (COM_FindFile: a DOS Lock per search path, then the opens; FOUND 0 a miss) and every Sys_FileRead. A spike
 * line ends with them and the names opened most; any frame of AW_SPIKE_LONG_MS or more prints a "Long frame" line
 * even with spikes off, and "chim spikes report" names the longest frame since the last report with its files. */
void AW_SpikeFile (const char *name, int found);
void AW_SpikeFileRead (long bytes);
#define AW_SPIKE_LONG_MS	500
/* FRAME-WAIT-COUNTERS-59: the frame's waits, timed always (one Sys_FloatTime pair per call, no allocation): disk =
 * file lookups, opens, seeks and reads (nested calls count once: only the outermost is timed), c2p = the
 * chunky-to-planar copy to the screen, vbl = the screen buffer swap (the engine has no vertical blank wait in
 * play). Printed on the spike and "Long frame" lines and summed in "chim spikes report". */
enum {AW_WAIT_DISK, AW_WAIT_C2P, AW_WAIT_VBL, AW_WAITS};
extern double aw_wait_time[AW_WAITS];
extern int aw_disk_depth;
/* LOADING-PROGRESS-BAR-73: called after every file lookup (COM_FindFile) and every open, read and seek (the wrappers
 * below): under the loading plaque one tick of the load (snd_dma.c S_LoadingDiskTick: the music serviced and the
 * loading bar moved, as a read slice does), nothing otherwise; NULL until the sound starts. The Seyda Neen start's first
 * settle frame and its first server frame (1.0 and 0.7 s, in a frame that was 95 % disk wait) gave no tick at all: the
 * bar stood still and the music waited. Defined in aw_spike.c. */
extern void (*aw_load_disk_tick)(void);
/* BENCH-RESULT-FILE-62: running totals since the start (one add per frame, one per file call): the disk wait of
 * every finished frame (the frame in progress is still in aw_wait_time[AW_WAIT_DISK]), the files looked up by name
 * and the file reads; a caller takes the difference between two moments (aw_halloween.c: per benchmark frame). */
extern double aw_disk_total;
extern unsigned long aw_file_finds, aw_file_reads;
#define AW_DISK_BEGIN(t0)	((t0) = aw_disk_depth++ ? 0 : Sys_FloatTime ())
#define AW_DISK_END(t0)		do { if (--aw_disk_depth <= 0) { aw_disk_depth = 0; aw_wait_time[AW_WAIT_DISK] += Sys_FloatTime () - (t0); } } while (0)
#define AW_WAIT_BEGIN(t0)	((t0) = Sys_FloatTime ())
#define AW_WAIT_END(k, t0)	(aw_wait_time[(k)] += Sys_FloatTime () - (t0))
#define AW_SPIKE_BEGIN(t0)		((t0) = aw_spike_on ? Sys_FloatTime () : 0)
#define AW_SPIKE_END(slot, t0, bytes)	do { if (aw_spike_on && (t0) > 0) AW_SpikeAdd ((slot), Sys_FloatTime () - (t0), (bytes)); } while (0)
/* one host stage, timed when spikes are on */
#define AW_SPIKE_STAGE(slot, call)	do { double aw_st0_; AW_SPIKE_BEGIN (aw_st0_); call; AW_SPIKE_END ((slot), aw_st0_, 0); } while (0)
#else	/* host tests: no spike storage linked */
#define aw_spike_on 0
#define AW_SPIKE_BEGIN(t0)		((t0) = 0)
#define AW_SPIKE_END(slot, t0, bytes)	do { (void)(t0); (void)(bytes); } while (0)
#define AW_SpikeAdd(s, t, b)	((void)0)
#define AW_SpikeFrame()			((void)0)
#define AW_SpikeInit()			((void)0)
static __inline__ void AW_SpikeSet (int ms) { (void)ms; }
#define AW_SpikeThreshold()		0
#define AW_SpikeReport()		((void)0)
#define AW_SpikeFile(n, f)		((void)0)
#define AW_SpikeFileRead(b)		((void)0)
#define AW_SpikeEnt(n, s)		((void)0)
#define AW_DISK_BEGIN(t0)		((t0) = 0)
#define AW_DISK_END(t0)			do { (void)(t0); } while (0)
#define AW_WAIT_BEGIN(t0)		((t0) = 0)
#define AW_WAIT_END(k, t0)		((void)(t0))
#define AW_SPIKE_STAGE(slot, call)	do { call; } while (0)
#endif

/* CHIM's counters for the spike line (chim/chim_world.c sets it): bytes read,
 * reads, models, textures and chunks loaded, zone evictions, prefetch hits. */
extern void (*aw_chim_spike_counts)(unsigned long *out, int count);
#define AW_SPIKE_CHIM_COUNTS	8

#endif

/* FRAME-WAIT-COUNTERS-59: the disk wait wrappers and the fopen, fread and fseek macros that call them, for
 * quakedef.h (it defines AW_DISKWAIT_WRAPPED, with <stdio.h> included, before it includes this header; only on the
 * Amiga and without AW_DISKWAIT_NO_WRAP). Here, outside the include guard,
 * so a file that included this header first still gets them; kept in the timing header so a change to them re-keys
 * no CHIM world stage (tools/engine_facts.py TIMING_HEADERS, BUILD-ENGINE-SOURCE-KEY-BROAD-36). */
#if (defined(AW_DISKWAIT_WRAPPED) || defined(AW_SEEK_SAME_BODY)) && !defined(AW_LIBRARY_SEEK)
#define AW_LIBRARY_SEEK			/* the C library's own fseek, for the wrapper and for AW_SeekStraight */
static inline int AW_LibrarySeek(FILE *f,long offset,int whence){return (fseek)(f,offset,whence);}
#endif
#if defined(AW_DISKWAIT_WRAPPED) && !defined(AW_DISKWAIT_BODIES)
#define AW_DISKWAIT_BODIES
/* LOAD-HANG-WATCHDOG-62: the load trace (aw_loadtrace.c, off by default: one test of aw_loadtrace_on per call) */
extern int aw_loadtrace_on;
unsigned long AW_LoadTraceBegin(int op,const void *file,const char *name,long bytes);
void AW_LoadTraceEnd(unsigned long seq,long result,const void *file);
enum {AW_LT_OP_OPEN = 1, AW_LT_OP_READ, AW_LT_OP_SEEK, AW_LT_OP_CLOSE, AW_LT_OP_WRITE};   /* write: the remote console's append (aw_remote.c) */
extern void (*aw_load_disk_tick)(void);     /* LOADING-PROGRESS-BAR-73: a tick of the load after each call (above) */
/* FILE-LOOKUPS-FEWER-SHORTER-79 (aw_fopenbuf.c): the file the search opened last, closed by its reader, is kept for the next
 * search of the same name; every open here closes it first, and the end of the frame does */
void AW_KeptDrop(void);
void AW_KeptOpened(FILE *f,const char *name,int size,long start);
int AW_KeptClosed(FILE *f);
void AW_KeptForget(const FILE *f);
FILE *AW_KeptAgain(const char *name,int *size,long *start);
extern unsigned long aw_files_kept;
static inline FILE *AW_DiskFopen(const char *path,const char *mode)
{
    double t0; FILE *f; unsigned long lt=0;
    if(aw_loadtrace_on)lt=AW_LoadTraceBegin(AW_LT_OP_OPEN,0,path,0);
    AW_DISK_BEGIN(t0); AW_KeptDrop(); f=(fopen)(path,mode); AW_KeptForget(f); AW_DISK_END(t0);
    if(lt)AW_LoadTraceEnd(lt,f?0:-1,f);
    if(aw_load_disk_tick)aw_load_disk_tick();
    return f;
}
static inline size_t AW_DiskFread(void *p,size_t size,size_t n,FILE *f)
{
    double t0; size_t got; unsigned long lt=0;
    if(aw_loadtrace_on)lt=AW_LoadTraceBegin(AW_LT_OP_READ,f,0,(long)(size*n));
    AW_DISK_BEGIN(t0); got=(fread)(p,size,n,f); AW_DISK_END(t0);
    if(lt)AW_LoadTraceEnd(lt,(long)(got*size),f);
    if(aw_load_disk_tick)aw_load_disk_tick();
    return got;
}
/* ROOM-FIRST-LOAD-SLOW-67 (fix 3): a seek to the place a read-only stream already stands at is kept, and one elsewhere goes
 * to the start of that place's sector (AW_SeekKept, its one body below, out of line: one call per seek, not its test at each
 * of the engine's fseek sites). 0: the library's own fseek still has to do it */
int AW_SeekKept(FILE *f,long offset,int whence);
static inline int AW_DiskFseek(FILE *f,long offset,int whence)
{
    double t0; int r; unsigned long lt=0;
    if(aw_loadtrace_on)lt=AW_LoadTraceBegin(AW_LT_OP_SEEK,f,0,offset);
    AW_DISK_BEGIN(t0); r=AW_SeekKept(f,offset,whence)?0:AW_LibrarySeek(f,offset,whence); AW_DISK_END(t0);
    if(lt)AW_LoadTraceEnd(lt,r,f);
    if(aw_load_disk_tick)aw_load_disk_tick();
    return r;
}
static inline int AW_DiskFclose(FILE *f)
{
    int r; unsigned long lt=0;
    if(aw_loadtrace_on)lt=AW_LoadTraceBegin(AW_LT_OP_CLOSE,f,0,0);
    r=AW_KeptClosed(f)?0:(fclose)(f);
    if(lt)AW_LoadTraceEnd(lt,r,f);
    return r;
}
#undef fopen
#undef fread
#undef fseek
#undef fclose
#define fopen(p,m) AW_DiskFopen((p),(m))
#define fread(p,s,n,f) AW_DiskFread((p),(s),(n),(f))
#define fseek(f,o,w) AW_DiskFseek((f),(o),(w))
#define fclose(f) AW_DiskFclose((f))
#endif

/* ROOM-FIRST-LOAD-SLOW-67 (fix 3): AW_SeekKept, 1 when AW_DiskFseek keeps a seek instead of passing it on. The C library
 * the engine links (newlib 3.0 for AmigaOS) has an fstat that answers 0 and fills nothing in, so what its fseek does
 * hangs on what lay on the stack: it takes its in-buffer path or it drops the 16 KiB buffer and asks AmigaDOS, the place
 * the stream stands at included, and the next read fills the buffer again. A streamed model's next lump, a texture's
 * pixels after its header, a read on from the last one all
 * asked for the place they stood at: 1,389 of the 1,660 seeks of Akulakhan's Chamber's first load on v0.0.72-dev9.
 * Kept only when AW_SEEK_KNOWN (the stream was opened read-only, the library knows its position without asking, __SOFF,
 * and holds no pushed-back byte), SEEK_SET, neither end of file nor an error, and ftell is the place asked: then fseek
 * would only have read the same bytes again. aw_seek_same 0 (aw_loadtrace.c): every seek passed on, the method up to
 * v0.0.72-dev9. FILE-LOOKUPS-FEWER-SHORTER-79: a place the stream's buffer holds is kept too (AW_SEEK_BUFFERED): a model's
 * next loader goes back to the first byte, and its loader back to the header, 16 KiB read again each time. It is the
 * C library's own in-buffer move (its fseeko, the part its fstat keeps it from): the buffer ends at _offset.
 * Every other seek of a read-only stream is made here too (AW_SeekStraight, FILE-LOOKUPS-FEWER-SHORTER-79). The file system
 * hands whole sectors over in one disk command only when they go to an even address. A buffer filled from an odd place of
 * the file has its whole sectors at odd addresses, so they came one at a time through the file system's own buffers: 32
 * commands for 16 KiB, and the lists of the files' blocks pushed out of those buffers; from an even place inside a sector
 * it took two. Now the seek goes to the sector's start, the buffer is filled from there and the stream moves on inside it:
 * one seek, one read, nothing copied twice. A buffer below two sectors is filled from the place itself, so that a row takes
 * one read and its sectors stay in the file system's buffers (the script table's rows, aw_mwhost.c; the item list's).
 * __SNPT keeps the library off its own path, which would seek to a KB's start, read, and for a
 * buffer that ends before the place seek and read again; the bytes left in the buffer are dropped first, or the library
 * seeks back to them before it seeks on. Where the sector ends before the place, the stream goes back to where it stood
 * and the library makes the seek as it always did. What a caller can see (ftell, feof, ferror, the bytes, a short read) is the
 * library's own; a stream that writes, has no buffer, holds a pushed-back byte or saw an error is left to it, and so is a
 * seek from the current place or from the end, with __SNPT set: its own path takes the file's length from that fstat.
 * Counted: aw_seeks_kept, aw_seeks_asked (made, here or by the library). Its one body is compiled where AW_SEEK_SAME_BODY
 * is defined (aw_loadtrace.c; a host test, with its own AW_SEEK_KNOWN), after <stdio.h>. */
#if defined(AW_SEEK_SAME_BODY) && !defined(AW_SEEK_SAME_DONE)
#define AW_SEEK_SAME_DONE
#ifndef AW_SEEK_KNOWN
#if defined(__SOFF) && defined(__SWR) && defined(__SRW)
#define AW_SEEK_KNOWN(f)	(((f)->_flags & (__SOFF | __SWR | __SRW)) == __SOFF && !(f)->_ub._base)
#else
#define AW_SEEK_KNOWN(f)	0
#endif
#endif
#ifndef AW_SEEK_BUFFERED
#if defined(__SOFF) && defined(__SWR) && defined(__SRW) && defined(__SNBF)
static int AW_SeekBuffered(FILE *f,long at)
{
    long held=(long)(f->_p-f->_bf._base)+f->_r,first=(long)f->_offset-held;
    if((f->_flags & __SNBF) || !f->_bf._base || f->_r<0 || at<first || at>=first+held)return 0;
    f->_p=f->_bf._base+(at-first);f->_r=(int)(held-(at-first));
    return 1;
}
#define AW_SEEK_BUFFERED(f,at)	AW_SeekBuffered((f),(at))
#else
#define AW_SEEK_BUFFERED(f,at)	0
#endif
#endif
#ifndef AW_SEEK_STRAIGHT
#if defined(__SRD) && defined(__SWR) && defined(__SRW) && defined(__SNBF) && defined(__SERR) && defined(__SNPT)
#define AW_SECTOR	512
static int AW_SeekStraight(FILE *f,long at)
{
    unsigned char *p=f->_p;
    int left=f->_r,skip;
    short ended=(short)(f->_flags & __SEOF);
    long stood=(long)f->_offset-left;
    if((f->_flags & (__SRD | __SWR | __SRW))!=__SRD)return 0;
    f->_flags|=__SNPT;
    if((f->_flags & (__SNBF | __SERR)) || f->_ub._base || !f->_bf._base || left<0 || at<0)return 0;
    skip=f->_bf._size>=2*AW_SECTOR && !(f->_bf._size & (AW_SECTOR-1))?(int)(at & (AW_SECTOR-1)):0;
    f->_r=0;
    if(AW_LibrarySeek(f,at-skip,SEEK_SET)){f->_p=p;f->_r=left;return 0;}
    if(!skip)return 1;
    if((fgetc)(f)!=EOF){
        int held=(int)(f->_p-f->_bf._base)+f->_r;
        if(skip<=held){f->_p=f->_bf._base+skip;f->_r=held-skip;return 1;}
    }
    clearerr(f);
    f->_r=0;f->_flags|=__SNPT;
    (void)AW_LibrarySeek(f,stood,SEEK_SET);
    f->_flags|=__SNPT|ended;
    return 0;
}
#define AW_SEEK_STRAIGHT(f,at)	AW_SeekStraight((f),(at))
#else
#define AW_SEEK_STRAIGHT(f,at)	0
#endif
#endif
extern int aw_seek_same;
extern unsigned long aw_seeks_asked, aw_seeks_kept;
int AW_SeekKept(FILE *f,long offset,int whence);
int AW_SeekKept(FILE *f,long offset,int whence)
{
    if(aw_seek_same && whence==SEEK_SET && AW_SEEK_KNOWN(f) && !feof(f) && !ferror(f) &&
       (ftell(f)==offset || AW_SEEK_BUFFERED(f,offset))){aw_seeks_kept++;return 1;}
    aw_seeks_asked++;
    return aw_seek_same && AW_SEEK_STRAIGHT(f,whence==SEEK_SET?offset:-1);
}
#endif
