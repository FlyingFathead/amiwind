/* SPDX-License-Identifier: GPL-2.0-or-later
 * Standalone fake serial.device. No engine, network, emulator or hardware.
 */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <devices/serial.h>
#include "aw_pit_serial.h"

static struct MsgPort port;
static struct IOExtSer rx, tx;
static int live, opened, allocated, fail, opens, closes, aborts;
static int pending[2], ready[2], hold, injected, short_write, over_read;
static unsigned char wire[512];
static int avail;
static long speed = 38400;   /* what SDCMD_SETPARAMS must carry */
static int params;          /* how often it was sent */

static int index_of(struct IORequest *r)
{
    assert(opened);
    if (r == (struct IORequest *)&rx) return 0;
    assert(r == (struct IORequest *)&tx);
    return 1;
}
static struct IOStdReq *stdreq(int i) { return i ? &tx.IOSer : &rx.IOSer; }
struct MsgPort *CreateMsgPort(void)
{
    assert(!live);
    if (fail == 1) return NULL;
    live = 1;
    return &port;
}
void DeleteMsgPort(struct MsgPort *p)
{
    assert(p == &port && live && !allocated && !opened);
    live = 0;
}
struct IORequest *CreateIORequest(struct MsgPort *p, unsigned long size)
{
    struct IOExtSer *r;
    assert(live && p == &port && size == sizeof rx && allocated < 2);
    if (fail == 2 + allocated) return NULL;
    r = allocated++ ? &tx : &rx;
    memset(r, 0, size);
    return (struct IORequest *)r;
}
void DeleteIORequest(struct IORequest *io)
{
    assert(!opened && allocated && !pending[0] && !pending[1]);
    assert(io == (struct IORequest *)(allocated == 2 ? &tx : &rx));
    --allocated;
}
signed char OpenDevice(const char *name, unsigned long unit, struct IORequest *io, unsigned long flags)
{
    assert(!opened && io == (struct IORequest *)&rx && !rx.io_SerFlags);
    assert(!strcmp(name, "serial.device") && !unit && !flags);
    if (fail == 4) return -1;
    rx.IOSer.io_Device = &port;
    rx.IOSer.io_Unit = &live;
    ++opens;
    opened = 1;
    return 0;
}
void CloseDevice(struct IORequest *io)
{
    assert(!index_of(io) && !pending[0] && !pending[1]);
    opened = 0;
    ++closes;
}
signed char DoIO(struct IORequest *io)
{
    assert(!index_of(io) && rx.IOSer.io_Command == SDCMD_SETPARAMS);
    assert(rx.io_SerFlags == SERF_XDISABLED && rx.io_Baud == (unsigned long)speed);
    ++params;
    assert(rx.io_StopBits == 1 && rx.io_ReadLen == 8 && rx.io_WriteLen == 8);
    return fail == 5;
}
void SendIO(struct IORequest *io)
{
    int i = index_of(io);
    struct IOStdReq *r = stdreq(i);
    assert(!pending[i] && r->io_Device == &port && r->io_Unit == &live);
    assert(i ? r->io_Command == CMD_WRITE : r->io_Command == SDCMD_QUERY || r->io_Command == CMD_READ);
    assert(!r->io_Error && !r->io_Actual);
    assert(r->io_Command == SDCMD_QUERY ? !r->io_Length : r->io_Length > 0);
    pending[i] = 1;
    ready[i] = r->io_Command != hold;
}
struct IORequest *CheckIO(struct IORequest *io)
{
    int i = index_of(io);
    assert(pending[i]);
    return ready[i] ? io : NULL;
}
void AbortIO(struct IORequest *io)
{
    int i = index_of(io);
    assert(pending[i] && !ready[i]);
    ++aborts;
    ready[i] = 1;
    stdreq(i)->io_Error = -2;
}
signed char WaitIO(struct IORequest *io)
{
    int i = index_of(io);
    struct IOStdReq *r = stdreq(i);
    assert(pending[i] && ready[i]); /* Never wait on an incomplete transfer. */
    pending[i] = ready[i] = 0;
    if (r->io_Error) return r->io_Error;
    if (r->io_Command == injected) return -1;
    if (i) r->io_Actual = r->io_Length - short_write;
    else if (r->io_Command == SDCMD_QUERY) r->io_Actual = avail;
    else {
        assert(r->io_Length <= (unsigned long)avail && r->io_Length <= 384);
        memcpy(r->io_Data, wire, r->io_Length);
        avail -= r->io_Length;
        memmove(wire, wire + r->io_Length, avail);
        r->io_Actual = r->io_Length + over_read;
    }
    return 0;
}
static void balanced(void)
{
    assert(!live && !allocated && !opened && !pending[0] && !pending[1] && opens == closes);
}
int main(void)
{
    unsigned char out[97], in[512];
    int i;
    assert(!atexit(balanced));
    memset(out, 1, sizeof out);
    out[95] = 0;
    for (i = 0; i < 512; ++i) wire[i] = (unsigned char)i;
    assert(AW_PitSerialRead(in, 1) == -1 && AW_PitSerialWrite(out, 2) == -1);
    AW_PitSerialClose();
    for (fail = 1; fail <= 5; ++fail) {
        assert(!AW_PitSerialOpen(speed));
        balanced();
    }
    fail = 0;
    /* MULTIPLAYER-ARENA-DUEL-76: the speed the caller gives is the one the port is set to, 8N1, once for each open; an
     * open port keeps it whatever is asked afterwards; any other speed opens nothing */
    {
        static const long good[] = {19200, 9600, 38400}, bad[] = {0, 1, -38400, 57600, 115200};
        for (i = 0; i < 5; ++i) assert(!AW_PitSerialOpen(bad[i]) && opens == closes);
        for (i = 0; i < 3; ++i) {
            speed = good[i];
            params = 0;
            assert(AW_PitSerialOpen(speed) && params == 1 && rx.io_Baud == (unsigned long)speed);
            assert(!AW_PitSerialOpen(good[(i + 1) % 3]) && params == 1 && rx.io_Baud == (unsigned long)speed);
            AW_PitSerialClose();
            balanced();
        }
    }
    assert(AW_PitSerialOpen(speed) && !AW_PitSerialOpen(speed));
    assert(AW_PitSerialWrite(out, 97) == -1 && AW_PitSerialWrite(NULL, 1) == -1);
    assert(AW_PitSerialWrite(out, 0) == -1 && AW_PitSerialRead(in, -1) == -1);
    assert(AW_PitSerialRead(in, 0) == 0 && AW_PitSerialRead(in, 2) == 0);
    hold = CMD_WRITE;
    assert(AW_PitSerialWrite(out, 96) == 96);
    out[0] = 7;
    assert(AW_PitSerialWrite(out, 96) == 0 && *(unsigned char *)tx.IOSer.io_Data == 1);
    hold = SDCMD_QUERY;
    avail = 512;
    assert(AW_PitSerialRead(in, 13) == 0 && pending[0] && pending[1]);
    ready[0] = 1;
    hold = CMD_READ;
    assert(AW_PitSerialRead(in, 13) == 0 && pending[0] && pending[1]);
    ready[0] = 1;
    hold = 0;
    assert(AW_PitSerialRead(in, 13) == 13);
    assert(AW_PitSerialRead(in + 13, 499) == 371);
    assert(AW_PitSerialRead(in + 384, 128) == 128);
    for (i = 0; i < 512; ++i) assert(in[i] == (unsigned char)i);
    ready[1] = 1;
    hold = CMD_WRITE;
    assert(AW_PitSerialWrite(out, 96) == 96);
    hold = SDCMD_QUERY;
    assert(AW_PitSerialRead(in, 1) == 0);
    AW_PitSerialClose();
    AW_PitSerialClose();
    assert(aborts == 2);
    balanced();
    hold = 0;
    for (i = 0; i < 5; ++i) {
        injected = i == 0 ? CMD_WRITE : i == 1 ? CMD_READ : i == 2 ? SDCMD_QUERY : 0;
        short_write = i == 3;
        over_read = i == 4;
        avail = 5;
        assert(AW_PitSerialOpen(speed));
        assert(AW_PitSerialWrite(out, 96) == 96);
        assert(AW_PitSerialRead(in, 5) == -1);
        assert(AW_PitSerialWrite(out, 96) == -1);
        AW_PitSerialClose();
        balanced();
    }
    hold = CMD_WRITE;
    assert(AW_PitSerialOpen(speed));
    assert(AW_PitSerialWrite(out, 96) == 96);
    return 0; /* The adapter's exit hook must close before balanced(). */
}
