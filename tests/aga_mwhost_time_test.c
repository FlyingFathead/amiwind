/* SPDX-License-Identifier: GPL-2.0-or-later
 * MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: the scripts' time globals (GameHour, DaysPassed, Day, Month, Year) follow the
 * game clock, and a script's write of one of them moves the clock, through the real interpreter (aw_mwvm.c), the real
 * clock (aw_clock.c, aw_state.c) and the script host's own sync, cut out of aw_mwhost.c by
 * tests/test_script_time_globals.py into time_slice.c (time_sync and what it calls; on an engine without it the
 * stand-in below syncs nothing, as that engine did). The file is a synthetic master compiled by the builder's own
 * compiler and writer: NightWalk reads the five and counts the nights (lookoutScript's own test: GameHour under 22 and
 * over 4 returns), ClockMover writes GameHour, DaysPassed and Day when told. Every value is printed; the Python side
 * checks them.
 *
 * Usage: aga_mwhost_time_test FILE.awm WALKER_REF MOVER_GLOBAL */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <math.h>
#include "aw_mwvm.h"
#include "aw_state.h"
#include "aw_clock.h"

static unsigned char buf[1 << 20];
static long nbuf;
static void warn(const char *what, int script) { printf("warn %s %d\n", what, script); }
static aw_mwvm_host_t host;

/* aw_mwhost.c's globals' name table (global_names_load reads it from the file): here from the loaded buffer's STRS */
static char *global_names;static short *global_offsets;static int global_count=-1;
static uint32_t be32(const unsigned char *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}
static void global_names_load(void) {
    uint32_t off, rows, bytes;int g, at = 0, count = AW_MwvmGlobalCount();
    if (global_count == count) return;
    global_count = count;
    global_offsets = (short *)calloc((size_t)count + 1, sizeof(short));
    global_names = (char *)calloc((size_t)count + 1, 64);
    if (!AW_MwvmSection("STRS", &off, &rows, &bytes)) return;
    for (g = 0; g < count; g++) {
        int index = AW_MwvmGlobalName(g, NULL), n = 0;const unsigned char *s;
        global_offsets[g] = -1;
        if (index < 0 || (uint32_t)index >= rows) continue;
        s = buf + off + 4 * rows + be32(buf + off + 4 * (uint32_t)index);
        global_offsets[g] = (short)at;
        while (s[n] && n < 62) {global_names[at + n] = (char)s[n];n++;}
        global_names[at + n] = 0;at += n + 1;
    }
}
#ifdef HAVE_TIME_SYNC
#include "time_slice.c"
#else
static void time_sync(void) {}                     /* the engine before: nothing writes the time globals */
static unsigned long time_writes, time_moves;
#endif

/* the BIND rows attached, as the engine attaches a map's objects */
static int attach(void) {
    uint32_t off, rows, bytes, r;int i, n = 0;
    if (!AW_MwvmSection("BIND", &off, &rows, &bytes)) return 0;
    for (r = 0; r < rows; r++) {
        const unsigned char *p = buf + off + 24 * r;float o[3];
        for (i = 0; i < 3; i++) o[i] = (float)(int32_t)be32(p + 12 + 4 * i) * 0.25f;
        if (AW_MwvmAttach(be32(p), (p[4] << 8) | p[5], (p[6] << 8) | p[7], -1, o) >= 0) n++;
    }
    return n;
}
static float player[3];
static void step(int frames) {
    while (frames-- > 0) {time_sync();AW_MwvmTick(0.25f, player);}
}
/* NightWalk's locals: state nights seenday seenmonth seendays seenhour */
static void show(const char *what, uint32_t walker) {
    int slot, script;aw_mwcell_t v;
    printf("%s", what);
    for (slot = 0; slot < 6; slot++) {
        if (!AW_MwvmLocalGet(walker, slot, &script, &v)) {printf(" -");continue;}
        if (slot == 5) printf(" %.2f", v.f);else printf(" %d", (int)v.i);
    }
    printf(" clock %d %.4f\n", AW_ClockDays(), AW_StateGet(&aw_state, AW_GLOBAL, "amiwind:clock:ms") / 3600000.0);
}
int main(int argc, char **argv) {
    FILE *f;uint32_t walker;int mover;unsigned long writes;
    if (argc < 4) {printf("usage: FILE WALKER MOVER\n");return 2;}
    if (!(f = fopen(argv[1], "rb"))) {printf("no file\n");return 2;}
    nbuf = (long)fread(buf, 1, sizeof(buf), f);fclose(f);
    walker = (uint32_t)strtoul(argv[2], NULL, 10);mover = atoi(argv[3]);
    host.warn = warn;
    if (!AW_MwvmLoad(buf, (unsigned long)nbuf, &host)) {printf("load failed\n");return 1;}
    AW_StateReset();
    if (!AW_ClockEnsure()) {printf("no clock\n");return 1;}
    AW_MwvmBeginMap();
    printf("attached %d\n", attach());
    step(3);
    show("morning", walker);                             /* 09:00 of the first day */
    AW_ClockSetTime(22, 0);step(2);
    show("night", walker);                               /* 22:00: the walk's test passes */
    writes = time_writes;AW_ClockAdvance(30000);step(2);
    printf("half a minute: writes %lu\n", time_writes - writes);   /* the same minute: nothing written */
    writes = time_writes;AW_ClockAdvance(30000);step(2);
    printf("a minute: writes %lu\n", time_writes - writes);        /* the next minute: GameHour once */
    AW_ClockAdvance(3 * 3600000);step(2);
    show("after midnight", walker);                      /* 01:01 of the second day */
    AW_MwvmGlobalSetBits(mover, 1);step(3);              /* a script sets GameHour to 23.5 */
    show("hour written", walker);
    AW_MwvmGlobalSetBits(mover, 2);step(3);              /* DaysPassed to 10 */
    show("days written", walker);
    AW_MwvmGlobalSetBits(mover, 3);step(3);              /* Day to 40: past Last Seed's 31 days */
    show("day written", walker);
    printf("moves %lu\n", time_moves);
    return 0;
}
