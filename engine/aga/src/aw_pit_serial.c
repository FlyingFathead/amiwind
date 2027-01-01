/* SPDX-License-Identifier: GPL-2.0-or-later
 * A single private Arena cable endpoint. No parser, console or game state.
 * Open and close at mode changes. The two frame calls never wait for a peer.
 */
#include <stdlib.h>
#include <string.h>
#include <devices/serial.h>
#include <proto/exec.h>
#include "aw_pit_serial.h"

enum { PIT_TX_BYTES = 96, PIT_RX_BYTES = 4 * PIT_TX_BYTES };
static struct {
    struct MsgPort *port;
    struct IOExtSer *rx, *tx;
    int open, fault, reading, writing;
    int start, end;
    unsigned char incoming[PIT_RX_BYTES], outgoing[PIT_TX_BYTES];
} pit;
static int registered_exit;

static void finish_request(struct IOExtSer *io)
{
    struct IORequest *req = (struct IORequest *)io;
    if (!CheckIO(req)) AbortIO(req);
    WaitIO(req);
}

void AW_PitSerialClose(void)
{
    if (pit.reading) finish_request(pit.rx);
    if (pit.writing) finish_request(pit.tx);
    if (pit.open) CloseDevice((struct IORequest *)pit.rx);
    if (pit.tx) DeleteIORequest((struct IORequest *)pit.tx);
    if (pit.rx) DeleteIORequest((struct IORequest *)pit.rx);
    if (pit.port) DeleteMsgPort(pit.port);
    memset(&pit, 0, sizeof pit);
}

int AW_PitSerialOpen(long baud)
{
    struct IOExtSer *rx;
    if (pit.open || (baud != 38400 && baud != 19200 && baud != 9600)) return 0;
    pit.port = CreateMsgPort();
    if (!pit.port) return 0;
    pit.rx = rx = (struct IOExtSer *)CreateIORequest(pit.port, sizeof *rx);
    if (!rx) goto failed;
    pit.tx = (struct IOExtSer *)CreateIORequest(pit.port, sizeof *rx);
    if (!pit.tx) goto failed;
    rx->io_SerFlags = 0; /* Exclusive open, no SERF_SHARED. */
    if (OpenDevice("serial.device", 0, (struct IORequest *)rx, 0)) goto failed;
    pit.open = 1;
    rx->io_SerFlags = SERF_XDISABLED;
    rx->io_Baud = (unsigned long)baud;
    rx->io_ReadLen = rx->io_WriteLen = 8;
    rx->io_StopBits = 1;
    rx->io_RBufLen = 4096;
    rx->IOSer.io_Command = SDCMD_SETPARAMS;
    if (DoIO((struct IORequest *)rx)) goto failed;
    /* One open. Keep each request's own message header intact. */
    pit.tx->IOSer.io_Device = rx->IOSer.io_Device;
    pit.tx->IOSer.io_Unit = rx->IOSer.io_Unit;
    if (!registered_exit && atexit(AW_PitSerialClose)) goto failed;
    registered_exit = 1;
    return 1;
failed:
    AW_PitSerialClose();
    return 0;
}

static void submit(struct IOExtSer *io, int cmd, unsigned char *buf, int len)
{
    struct IOStdReq *r = &io->IOSer;
    r->io_Command = cmd;
    r->io_Data = buf;
    r->io_Length = len;
    r->io_Actual = 0;
    r->io_Error = 0;
    SendIO((struct IORequest *)io);
}

/* Reap completed writes even if this frame has nothing new to send. */
static int tx_ready(void)
{
    struct IORequest *req = (struct IORequest *)pit.tx;
    int expected = pit.writing;
    if (!pit.open || pit.fault) return -1;
    if (!expected) return 1;
    if (!CheckIO(req)) return 0;
    pit.writing = 0;
    if (WaitIO(req) || pit.tx->IOSer.io_Actual != (unsigned long)expected) {
        pit.fault = 1;
        return -1;
    }
    return 1;
}

int AW_PitSerialWrite(const unsigned char *frame, int n)
{
    int ready;
    if (!frame || n < 1 || n > PIT_TX_BYTES) return -1;
    ready = tx_ready();
    if (ready <= 0) return ready;
    memcpy(pit.outgoing, frame, n);
    pit.writing = n;
    submit(pit.tx, CMD_WRITE, pit.outgoing, n);
    return n;
}

int AW_PitSerialRead(unsigned char *dst, int capacity)
{
    struct IORequest *req = (struct IORequest *)pit.rx;
    int n, expected;
    unsigned long done;
    if (!dst || capacity < 0 || tx_ready() < 0) return -1;
    if (!capacity) return 0;
    if (pit.start == pit.end) {
        /* At most one query and one read per call. Negative means query. */
        if (!pit.reading) {
            pit.reading = -1;
            submit(pit.rx, SDCMD_QUERY, NULL, 0);
        }
        if (pit.reading < 0) {
            if (!CheckIO(req)) return 0;
            pit.reading = 0;
            if (WaitIO(req)) goto failed;
            done = pit.rx->IOSer.io_Actual;
            if (!done) return 0;
            pit.reading = done > PIT_RX_BYTES ? PIT_RX_BYTES : (int)done;
            submit(pit.rx, CMD_READ, pit.incoming, pit.reading);
        }
        if (!CheckIO(req)) return 0;
        expected = pit.reading;
        pit.reading = 0;
        if (WaitIO(req)) goto failed;
        done = pit.rx->IOSer.io_Actual;
        if (!done || done > (unsigned long)expected) goto failed;
        pit.start = 0;
        pit.end = (int)done;
    }
    n = pit.end - pit.start;
    if (n > capacity) n = capacity;
    memcpy(dst, pit.incoming + pit.start, n);
    pit.start += n;
    return n;
failed:
    pit.fault = 1;
    return -1;
}
