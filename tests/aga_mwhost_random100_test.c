/* SPDX-License-Identifier: GPL-2.0-or-later
 * MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: the game's global script Main begins "if ( MenuMode == 0 ) Set Random100 to
 * Random, 101" (Morrowind.esm): on every frame outside the menus the global Random100 takes a new roll of 0 to 100. The
 * roll runs here as the engine makes it: aw_mwhost.c's own random100_roll, cut out of the file by
 * tests/test_mwscript_main_random100.py into random100_slice.c (on an engine without it the stand-in below rolls
 * nothing, as that engine did), and the real interpreter (aw_mwvm.c) on a file the builder's own compiler and writer
 * made from a synthetic master. Its scripts: TotemTest, shaped as Bloodmoon's totemScript (asleep: bearchance from
 * Random100, the bears and WakeUpPC only when it is 10 or less), and QuietTest, a script that reads only another global
 * (it must stay asleep while nothing it reads changes). The host answers MenuMode and GetPCSleep: a sleep passes with
 * the rest window open (the original's rest window is a menu, OpenMW GM_Rest, so MenuMode reads 1 all through it).
 * Every count is printed; the Python side checks them.
 *
 * Usage: aga_mwhost_random100_test FILE.awm RANDOM100_GLOBAL TOTEM_SCRIPT QUIET_SCRIPT */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "aw_mwvm.h"
#include "aw_mwcode.h"

static unsigned char buf[1 << 20];
static long nbuf;
static int menu, asleep, wakes, places;
static void warn(const char *what, int script) { printf("warn %s %d\n", what, script); }
static int h_menu(void) { return menu; }
static int call(int instance, int target, int function, const aw_mwcell_t *numbers, int count,
                const unsigned char *strings, int nstrings, aw_mwcell_t *result) {
    (void)instance; (void)target; (void)numbers; (void)count; (void)strings; (void)nstrings;
    if (function == AWF_GETPCSLEEP) {result->i = asleep;return AW_MWVM_CALL_READ;}
    if (function == AWF_WAKEUPPC) {wakes++;asleep = 0;return 1;}
    if (function == AWF_PLACEATPC) {places++;return 1;}
    return 0;
}
static aw_mwvm_host_t host;

/* aw_mwhost.c's globals' name table (global_names_load reads it from the file): here from the loaded buffer's STRS */
static char *global_names;static short *global_offsets;static int global_count = -1;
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
#ifdef HAVE_RANDOM100_ROLL
#include "random100_slice.c"
static unsigned long main_rolls(void) {return AW_MwvmStats()->main_rolls;}
#else
static void random100_roll(void) {}                 /* the engine before: nothing rolls Random100 */
static unsigned long main_rolls(void) {return 0;}
#endif

static float player[3];
static unsigned long outside;                       /* the frames ticked with no menu open */
/* one engine frame: the host's step before the scripts (aw_mwhost.c AW_MwscriptTick), then the scripts */
static void frame(void) {
    if (!menu) outside++;
    random100_roll();
    AW_MwvmTick(0.1f, player);
}
int main(int argc, char **argv) {
    FILE *f;int global, totem, quiet, i, k, v, prev, min = 1000, max = -1000, changes = 0, zeros = 0, distinct = 0;
    int seen[256];long sum = 0;unsigned long runs, skipped;
    int sleeps = 1000, expected = 0, mismatched = 0, several = 0;
    if (argc < 5) {printf("usage: FILE GLOBAL TOTEM QUIET\n");return 2;}
    if (!(f = fopen(argv[1], "rb"))) {printf("no file\n");return 2;}
    nbuf = (long)fread(buf, 1, sizeof(buf), f);fclose(f);
    global = atoi(argv[2]);totem = atoi(argv[3]);quiet = atoi(argv[4]);
    host.warn = warn;host.call = call;host.menu_mode = h_menu;
    if (!AW_MwvmLoad(buf, (unsigned long)nbuf, &host)) {printf("load failed\n");return 1;}
    AW_MwvmBeginMap();
    if (!AW_MwvmGlobalScriptSet(totem, 1) || !AW_MwvmGlobalScriptSet(quiet, 1)) {printf("start failed\n");return 1;}
    printf("start %d\n", (int)AW_MwvmGlobalInt(global));
    frame();frame();                                /* the scripts' first runs (QuietTest's one run) */

    /* 1. 2,000 frames outside the menus: a new roll of 0 to 100 on every frame; QuietTest stays asleep */
    memset(seen, 0, sizeof(seen));
    prev = (int)AW_MwvmGlobalInt(global);
    runs = AW_MwvmStats()->runs;skipped = AW_MwvmStats()->skipped_quiet;
    for (i = 0; i < 2000; i++) {
        frame();
        v = (int)AW_MwvmGlobalInt(global);
        if (v < min) min = v;
        if (v > max) max = v;
        if (v != prev) changes++;
        if (!v) zeros++;
        if (v >= 0 && v < 256 && !seen[v]++) distinct++;
        sum += v;prev = v;
    }
    printf("outside frames 2000 min %d max %d distinct %d changes %d zeros %d sum %ld\n", min, max, distinct, changes,
           zeros, sum);
    printf("outside runs %lu quiet-skips %lu\n", AW_MwvmStats()->runs - runs, AW_MwvmStats()->skipped_quiet - skipped);

    /* 2. 200 frames with a menu open: MenuMode reads 1, Main's roll is not made */
    menu = 1;prev = (int)AW_MwvmGlobalInt(global);changes = 0;
    {unsigned long before = main_rolls();
     for (i = 0; i < 200; i++) {frame();if ((int)AW_MwvmGlobalInt(global) != prev) changes++;}
     printf("menu frames 200 changes %d rolls %lu\n", changes, main_rolls() - before);}
    menu = 0;

    /* 3. 1,000 sleeps with the totem carried: two frames awake, then the rest window opens (a menu) and the hours pass
     * over three frames. The roll of the last frame before it decides the sleep, as in the original. */
    wakes = places = 0;
    for (i = 0; i < sleeps; i++) {
        int before, placed = places;
        frame();frame();
        before = (int)AW_MwvmGlobalInt(global);
        menu = 1;asleep = 1;
        for (k = 0; k < 3; k++) frame();
        menu = 0;asleep = 0;
        if (before <= 10) expected++;
        if ((before <= 10) != (places > placed)) mismatched++;
        if (places - placed > 1) several++;
    }
    printf("sleeps %d bears %d wakes %d expected %d mismatched %d several %d\n", sleeps, places, wakes, expected,
           mismatched, several);
    printf("rolls %lu outside %lu\n", main_rolls(), outside);

    /* 4. New Game: the interpreter loads the file again (aw_mwhost.c AW_MwscriptNewGameReset): the start value, then
     * the next frame's roll (the name's row is the same in the same file) */
    if (!AW_MwvmLoad(buf, (unsigned long)nbuf, &host)) {printf("reload failed\n");return 1;}
    v = (int)AW_MwvmGlobalInt(global);
    min = 1000;max = -1000;changes = 0;prev = v;
    for (i = 0; i < 20; i++) {
        frame();k = (int)AW_MwvmGlobalInt(global);
        if (k != prev) changes++;
        if (k < min) min = k;
        if (k > max) max = k;
        prev = k;
    }
    printf("new game %d then 20 frames changes %d min %d max %d\n", v, changes, min, max);
    return 0;
}
