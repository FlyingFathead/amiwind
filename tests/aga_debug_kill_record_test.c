/* SPDX-License-Identifier: GPL-2.0-or-later
 * DEBUG-KILL-DEATH-LATE-TO-RECORD-73: the debug kill (chim actors kill, dbg kill: aw_combat.c AW_CombatTestEngage with
 * dead 1) leaves the fighter sheet dead with no health and stores it on the actor record at once (actor_died, the
 * sheet store aw_actorhealth.c AW_ActorSheetStore: tests/test_debug_kill_record.py checks that wiring). Here the
 * record half, on the real actor record (aw_actorstate.c, on an actor table the builder's own writer made) and the
 * real sheet-to-record step (aw_actorhealth.c sheet_values and AW_ActorSheetToRecord, cut out of that file by the
 * Python test into sheet_slice.c): a calm actor, never in a fight and never read by a script, stored once with the
 * sheet the debug kill leaves is dead in that same call: GetDeadCount 0 to 1, OnDeath once, the death report and the
 * death line of dbg events once each. The next store of the same body (a later sync) is no second death; a living
 * sheet (a blow that leaves health) stores no death. Every result printed; the Python side checks them.
 *
 * Usage: aga_debug_kill_record_test FILE.awm */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
#include "aw_combat.h"
#include "sheet_slice.c"

static unsigned char *file;
static long size;
static int rd(void *c, uint32_t off, void *out, uint32_t n) {
    (void)c;
    if (off + n > (uint32_t)size) return 1;
    memcpy(out, file + off, n);return 0;
}
static int reports, lines;   /* the death report (the essential box) and dbg events' death line, once per death */
static void killed(const aw_actor_t *a) { (void)a;reports++; }
static void died(const aw_actor_t *a) { (void)a;lines++; }

/* the sheet AW_CombatTestEngage(t,1) leaves on a fighter loaded from A: dead, no health, the rest as loaded */
static void debug_kill_sheet(const aw_actor_t *a, aw_fighter_t *f) {
    memset(f, 0, sizeof(*f));
    f->health_max = a->dyn_base[0];f->magicka = a->dyn_cur[1];f->fatigue = a->dyn_cur[2];f->fatigue_max = a->dyn_base[2];
    f->dead = 1;f->health = 0;
}
static void show(const char *what, aw_actor_t *a, int row) {
    int first = AW_ActorOnDeath(a), second = AW_ActorOnDeath(a);
    printf("%s dead %.0f count %d health %.2f ondeath %d %d reports %d lines %d\n", what, AW_ActorStat(a, AWA_DEAD),
           AW_ActorDeadCount(row), a->dyn_cur[0], first, second, reports, lines);
}
int main(int argc, char **argv) {
    FILE *f;aw_actorstate_io_t io = {rd, NULL};aw_actor_t *a;aw_fighter_t sheet;int npc;
    if (argc < 2 || !(f = fopen(argv[1], "rb"))) {printf("no file\n");return 2;}
    fseek(f, 0, SEEK_END);size = ftell(f);fseek(f, 0, SEEK_SET);
    file = malloc((size_t)size);
    if (!file || fread(file, 1, (size_t)size, f) != (size_t)size) return 2;
    fclose(f);
    if (!AW_ActorStateOpen(file, (uint32_t)size, &io)) {printf("open failed\n");return 1;}
    aw_actor_killed = killed;aw_actor_died = died;
    npc = AW_ActorFind("fixed_npc");

    /* a calm resident: its record made as the sheet store makes it (AW_ActorHealthRecord with make 1), alive */
    a = AW_ActorGet(128962, npc, 1);
    show("calm", a, npc);
    /* the debug kill's sheet, stored once: dead in this call */
    debug_kill_sheet(a, &sheet);AW_ActorSheetToRecord(a, &sheet);
    show("kill", a, npc);
    /* the next store of the same body: no second death */
    AW_ActorSheetToRecord(a, &sheet);
    show("again", a, npc);
    /* a living sheet (a blow that leaves 5 health) on another of the same id: no death, its health kept */
    a = AW_ActorGet(128963, npc, 1);
    debug_kill_sheet(a, &sheet);sheet.dead = 0;sheet.health = 5;AW_ActorSheetToRecord(a, &sheet);
    show("alive", a, npc);
    return 0;
}
