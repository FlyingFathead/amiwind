/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_REMOTE_H
#define AW_REMOTE_H
/* Remote console for headless test sessions (aw_remote.c). */
void AW_RemoteInit(void);
void AW_RemotePoll(void);
void AW_RemoteBusy(double now);              /* long work inside a frame, modal key loops: state file only */int AW_RemoteLogging(void);
const char *AW_RemoteConsoleLog(void);
/* The console copy in console.log, collected and appended in one write at the poll, on the heartbeat, when full
 * and at exit (SESSION-STALL-AFTER-LONG-FRAME-62). */
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
int AW_SerialFull(void);
void AW_SerialLog(const char *msg);
void AW_SerialStartupDone(void);   /* aw_startup: the start-up configuration has run (aw_serial_amiga.h) */
void AW_SerialDemoStarted(void);   /* cl_demo.c: a demo starts; the link is closed for the run (aw_serial_amiga.h) */
#endif
int AW_RemoteDebugPortOpen(void);  /* 1 while the serial debug link holds serial.device (the Arena cable duel waits for 0) */
void AW_RemoteLog(const char *msg);
void AW_RemoteLogFlush(void);
int AW_LampLitCount(void);
int AW_LampCachedCount(void);
int AW_LampDroppedCount(void);
void AW_FogLocationInit(void);
/* 1 when the command buffer holds only a command file's marks (aw_remote_asked 1 / 0 lines): aw_exec.c's chain */
int AW_RemoteOnlyAskedMarks(void);
#endif
