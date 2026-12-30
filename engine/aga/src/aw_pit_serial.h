/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_PIT_SERIAL_H
#define AW_PIT_SERIAL_H

/* Caller closes debug and excludes other serial users before opening.
 * Open returns 1 on success, 0 on failure or duplicate open.
 * Read gives raw stream chunks. The caller handles COBS and delimiters.
 * Write accepts one complete frame (up to 96 bytes including delimiter)
 * into a private buffer. Its return value does not imply peer receipt.
 * Both return a byte count, 0 when busy or empty, -1 on failure.
 * On error leave play and close. Close drains or cancels both requests. */
int AW_PitSerialOpen(void);
void AW_PitSerialClose(void);
int AW_PitSerialRead(unsigned char *dst, int capacity);
int AW_PitSerialWrite(const unsigned char *frame, int n);

#endif
