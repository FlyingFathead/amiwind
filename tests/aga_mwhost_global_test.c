/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-GLOBAL-READOUT-73: dbg mwscript global NAME [NAME ...] (aw_mwhost.c global_readout, cut out of the file with
 * same_id and global_number by tests/test_mwscript_global_readout.py into global_slice.c) on the real interpreter
 * (aw_mwvm.c) and a file the builder's own compiler and writer made from a synthetic master: a short, a long and a
 * float global, one of them set by a script. The console's words (Cmd_Argc, Cmd_Argv) and its lines (Con_Printf) are
 * the harness's; every line is printed and the Python side checks them.
 *
 * Usage: aga_mwhost_global_test FILE.awm SCRIPT */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "aw_mwvm.h"
#include "aw_mwcode.h"

#define Q_snprintf snprintf
#define Q_strcasecmp strcasecmp
static unsigned char buf[1 << 20];
static long nbuf;
static int loaded;
static void warn(const char *what, int script) { printf("warn %s %d\n", what, script); }
static int h_menu(void) { return 0; }
static int call(int instance, int target, int function, const aw_mwcell_t *numbers, int count,
                const unsigned char *strings, int nstrings, aw_mwcell_t *result) {
    (void)instance; (void)target; (void)function; (void)numbers; (void)count; (void)strings; (void)nstrings;
    (void)result;
    return 0;
}
static aw_mwvm_host_t host;
static int load(void) { return loaded; }

/* the console's words: "aw_mwscript_status global ..." */
static int argc_now;static char *argv_now[16];
static int Cmd_Argc(void) { return argc_now; }
static char *Cmd_Argv(int i) { return i >= 0 && i < argc_now ? argv_now[i] : ""; }
static void Con_Printf(const char *fmt, ...) {
    va_list ap;va_start(ap, fmt);vprintf(fmt, ap);va_end(ap);
}
static void words(const char *line) {
    static char text[256];char *w;
    snprintf(text, sizeof(text), "%s", line);argc_now = 0;
    for (w = strtok(text, " "); w && argc_now < 16; w = strtok(NULL, " ")) argv_now[argc_now++] = w;
}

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
#include "global_slice.c"

static void run(const char *line) {
    printf("> %s\n", line);
    words(line);
    global_readout();
}
static int find(const char *name) {
    int g;
    global_names_load();
    for (g = 0; g < global_count; g++)
        if (global_offsets[g] >= 0 && !strcasecmp(global_names + global_offsets[g], name)) return g;
    return -1;
}
static void set_float(int g, float v) {aw_mwcell_t c;c.f = v;AW_MwvmGlobalSetBits(g, (uint32_t)c.i);}
static void number(int type, float v) {
    aw_mwcell_t c;char out[40];
    c.f = v;if (type != 2) c.i = (int32_t)v;
    global_number(type, (uint32_t)c.i, out, sizeof(out));
    printf("number %d %s\n", type, out);
}
int main(int argc, char **argv) {
    FILE *f;int script, hour, i;float player[3] = {0, 0, 0};
    if (argc < 3) {printf("usage: FILE SCRIPT\n");return 2;}
    if (!(f = fopen(argv[1], "rb"))) {printf("no file\n");return 2;}
    nbuf = (long)fread(buf, 1, sizeof(buf), f);fclose(f);
    script = atoi(argv[2]);
    host.warn = warn;host.call = call;host.menu_mode = h_menu;

    /* not loaded: said, nothing read */
    run("aw_mwscript_status global Random100");
    if (!AW_MwvmLoad(buf, (unsigned long)nbuf, &host)) {printf("load failed\n");return 1;}
    loaded = 1;
    AW_MwvmBeginMap();
    /* alone: the usage; at the start every value its start */
    run("aw_mwscript_status global");
    run("aw_mwscript_status global Random100 GameHour PCVampire NoSuchThing");
    /* a script sets Random100 and the hour moves: changed, with the start */
    if (!AW_MwvmGlobalScriptSet(script, 1)) {printf("start failed\n");return 1;}
    for (i = 0; i < 3; i++) AW_MwvmTick(0.1f, player);
    hour = find("GameHour");
    set_float(hour, 13.5f);
    run("aw_mwscript_status global random100 GAMEHOUR pcvampire");
    set_float(hour, -0.25f);
    run("aw_mwscript_status global GameHour");
    /* the numbers: whole, places, signs, the large ones */
    number(0, 37);number(1, -70000);number(2, 30);number(2, 13.5f);number(2, 0.125f);number(2, -0.0004f);
    number(2, 1234567.0f);number(2, 5e9f);number(2, -5e9f);
    return 0;
}
