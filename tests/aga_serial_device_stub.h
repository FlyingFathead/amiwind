/* SPDX-License-Identifier: GPL-2.0-or-later
 * Declarations for a host build of the serial debug adapter (engine/aga/src/aw_serial_amiga.h, compiled in with
 * AW_SERIAL_DEBUG=1): the few exec and serial.device names it uses, as plain C. tests/test_aw_serial_cancel.py writes
 * a devices/serial.h that includes this file, and an empty exec/memory.h and proto/exec.h; the calls are
 * tests/aga_serial_cancel_test.c's: one request, its completions scripted. */
#ifndef AGA_SERIAL_DEVICE_STUB_H
#define AGA_SERIAL_DEVICE_STUB_H
#define CMD_READ 2
#define CMD_WRITE 3
#define SDCMD_QUERY 9
#define SDCMD_SETPARAMS 11
#define SERF_XDISABLED (1<<7)
#define MEMF_CHIP (1UL<<1)
#define MEMF_FAST (1UL<<2)
struct MsgPort {int open;};
/* the head every request shares: an IOStdReq and an IOExtSer start with it */
struct IORequest {unsigned short io_Command;unsigned char io_Flags;signed char io_Error;};
struct IOStdReq {unsigned short io_Command;unsigned char io_Flags;signed char io_Error;
                 unsigned long io_Actual,io_Length;void *io_Data;};
struct IOExtSer {struct IOStdReq IOSer;unsigned long io_RBufLen,io_Baud;
                 unsigned char io_ReadLen,io_WriteLen,io_StopBits,io_SerFlags;};
struct MsgPort *CreateMsgPort(void);
void DeleteMsgPort(struct MsgPort *port);
struct IORequest *CreateIORequest(struct MsgPort *port,unsigned long size);
void DeleteIORequest(struct IORequest *io);
signed char OpenDevice(const char *name,unsigned long unit,struct IORequest *io,unsigned long flags);
void CloseDevice(struct IORequest *io);
signed char DoIO(struct IORequest *io);
void SendIO(struct IORequest *io);
struct IORequest *CheckIO(struct IORequest *io);
signed char WaitIO(struct IORequest *io);
void AbortIO(struct IORequest *io);
unsigned long AvailMem(unsigned long requirements);
#endif
