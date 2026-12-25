/* SPDX-License-Identifier: GPL-2.0-or-later
 * MWSCRIPT-CELLCHANGED-ON-LOAD-75 and MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: what CellChanged reads on a script's runs
 * after a load, a door, a new game and a walk outdoors from one cell into the next, through the real interpreter
 * (engine/aga/src/aw_mwvm.c) on a file the builder's own compiler and writer made
 * (tests/test_mwvm_cellchanged_load_native.py).
 *
 * The calls follow the engine's host (aw_mwhost.c) in its order. A door, a travel or a teleport: the server spawns the
 * new map and the next tick attaches it (AW_MwvmBeginMap, AW_MwvmAttach per placement). A load: the server spawns the
 * save's map, the save's import puts the values back (aw_save.c AW_SaveSpawn -> script_import -> locals_import:
 * AW_MwvmLocalsReset, then the running states and the values), and the next tick attaches the map (the same map's too:
 * AW_MwscriptServerReset). A new game: the import of the cleared list, AW_MwvmNewGame, then the map. Every frame, before
 * AW_MwvmTick, the player's position: outdoors in the original's game units, in a room none (player_cell_update ->
 * AW_MwvmPlayerGrid). The host's loops: every loop stops when a map is attached, and a loop whose object is no longer
 * in range stops at the next frame (AW_MwscriptTick); GetSoundPlaying reads 1 while the instance's loop plays. The
 * original's rule as OpenMW 0.51 keeps it: a load changes cell without the change event and clears the flag (mwstate/
 * statemanagerimp.cpp 625 and 650-652, markCellAsUnchanged), so every script reads CellChanged 0 on its first run after
 * a load; a door and a new game raise it (mwworld/scene.cpp 987-988 and 699-700); outdoors the grid follows the player
 * with a margin of half a cell plus 1,024 game units from the centre cell's middle on either axis, and its change raises
 * it (scene.cpp getNewGridCenter 557-573, playerMoved 575-587, changeCellGrid 699-700); the flag lasts one frame
 * (engine.cpp 283-289).
 *
 * MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: what a global script started later reads on its first run, started by
 * another script's StartScript (StarterTest, a running global, when the harness sets the global StartLate) or by a
 * dialogue answer's (the result text found and run as the host runs it: aw_mwhost.c AW_MwscriptRunResult), in a frame
 * without a cell change, in an outdoor step's and a door's frame, after a door while it was stopped, and in a load's first
 * frame. The original's rule: CellChanged is the scene's one flag for the frame; StartScript only sets the script running,
 * and its run reads that frame's flag (OpenMW 0.51 mwscript/cellextensions.cpp:30-37, mwscript/miscextensions.cpp:
 * 144-162, globalscripts.cpp:128-185, engine.cpp:280-289). LateWatch records its reads as the watchers do; CheckTest
 * has the shape of the masters' cell checks (TherdonCellCheck): at a cell change it sets the talker's local change and
 * stops, and the talker's own script disables it when it reads change 1 (Therdon's).
 *
 * Every value is printed; the Python side checks them. Lines:
 *   PHASE WHEN NAME runs R cc C reads N   (WHEN t0 before the phase's first tick, t1 after it, end after the last, or
 *                                          the tick's number in the started scripts' phases; cc what CellChanged read
 *                                          on the last run, reads how many runs read 1)
 *   PHASE TICK loop NAME                  (a CellChanged == 0 sound marker started its loop)
 *   PHASE TICK disable NAME               (the ring's or the talker's script disabled its object)
 *   PHASE TICK step grid                  (the player's outdoor grid moved: AW_MwvmPlayerGrid raised CellChanged)
 *   PHASE TICK at X Y                     (a walk's position that tick, game units)
 *   PHASE WHEN talker change V check R    (the talker's local change, attached or parked; CheckTest running 1, stopped
 *                                          0, never started -1)
 *   PHASE 0 talk check ran R              (the dialogue answer's result run before the phase's first tick)
 * Usage: aga_mwvm_cellchanged_load_test FILE.awm WATCH LATE CHECK STARTER START_LATE (the scripts' numbers and the
 * global's) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_mwvm.h"
#include "aw_mwcode.h"

static unsigned char buf[1 << 20];
static long nbuf;
static const char *phase = "boot";
static int tick, watch_script;

/* the placements (tests/test_mwvm_cellchanged_load_native.py): map A, a room (the Facility Cavern's stand-in), map B
 * outdoors with one placement beyond the activation range and a watcher and a sound marker by the corner of four cells */
#define RING_A 601u     /* CellWatch */
#define DRIP_A 602u     /* MarkerZero: if ( CellChanged == 0 ) loops its sound */
#define AZURA_A 603u    /* RingAzuraTest: if ( doOnce == 1 ) return; if ( CellChanged == 1 ) Disable */
#define RING_B 701u     /* CellWatch */
#define FAR_B 702u      /* CellWatch, out of the activation range until the player walks there */
#define GRID_B 703u     /* CellWatch at 8000 8000, in range of the whole outdoor walk */
#define DRIP_B 704u     /* MarkerZero beside it */
#define TALKER_C 801u   /* TalkerScript, in a room of its own (map C): the dialogue answers' speaker */
static const uint32_t map_a[] = {RING_A, DRIP_A, AZURA_A, 0};
static const uint32_t map_b[] = {RING_B, FAR_B, GRID_B, DRIP_B, 0};
static const uint32_t map_c[] = {TALKER_C, 0};
static int late_script, check_script, starter_script, start_late;
/* the talker's answer (tests/test_mwvm_cellchanged_load_native.py ANSWER): its result starts the cell check */
static const char answer_text[] = "StartScript CheckTest";
static float far_origin[3];
static int outdoors;    /* the loaded map: map B is outdoors (its game units are 4 times its map units, origin 0) */
static int steps;       /* the grid's steps seen by the host (the stats line) */

#define INSTANCES 1024
static unsigned char playing[INSTANCES];   /* the host's loops by instance (aw_mwhost.c loops[]) */

static const char *name_of(uint32_t ref) {
    switch (ref) {
    case RING_A: return "ring_a";
    case DRIP_A: return "drip_a";
    case AZURA_A: return "azura_a";
    case RING_B: return "ring_b";
    case FAR_B: return "far_b";
    case GRID_B: return "grid_b";
    case DRIP_B: return "drip_b";
    case TALKER_C: return "talker";
    default: return "other";
    }
}
static uint32_t ref_of(int instance) {
    aw_mwvm_instance_t *in = AW_MwvmInstance(instance);
    return in ? in->reference : 0;
}
static void warn(const char *what, int script) { printf("warn %s %d\n", what, script); }
static void sound(int instance, int target, int s, int how, float volume, float pitch) {
    (void)s;(void)volume;(void)pitch;
    if (how != AW_MWSND_LOOP) return;
    printf("%s %d loop %s\n", phase, tick, name_of(ref_of(instance)));
    if (target == AW_MWVM_SELF && instance >= 0 && instance < INSTANCES) playing[instance] = 1;
}
static int sound_playing(int instance, int target, int s) {
    (void)s;
    return target == AW_MWVM_SELF && instance >= 0 && instance < INSTANCES ? playing[instance] : 0;
}
static int32_t object(int instance, int target, int op, int32_t value) {
    (void)value;
    if (op == AWM_DISABLE && target == AW_MWVM_SELF) printf("%s %d disable %s\n", phase, tick, name_of(ref_of(instance)));
    return 0;
}
static aw_mwvm_host_t host;

/* the BIND rows of LIST attached, as the host attaches a map's placements (aw_mwhost.c attach_map) */
static int attach(const uint32_t *list) {
    uint32_t off, rows, bytes, r;int i, j, n = 0;
    if (!AW_MwvmSection("BIND", &off, &rows, &bytes)) return 0;
    for (r = 0; r < rows; r++) {
        const unsigned char *p = buf + off + 24 * r;float o[3];
        uint32_t ref = ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
        for (j = 0; list[j] && list[j] != ref; j++);
        if (!list[j]) continue;
        for (i = 0; i < 3; i++)
            o[i] = (float)(int32_t)(((uint32_t)p[12 + 4 * i] << 24) | ((uint32_t)p[13 + 4 * i] << 16) |
                                    ((uint32_t)p[14 + 4 * i] << 8) | p[15 + 4 * i]) * 0.25f;
        if (ref == FAR_B) memcpy(far_origin, o, sizeof(o));
        if (AW_MwvmAttach(ref, (p[4] << 8) | p[5], (p[6] << 8) | p[7], -1, o) >= 0) n++;
    }
    return n;
}
/* a map change: every loop stops, every attached object is parked, then the new map's placements */
static void enter(const uint32_t *list) {
    memset(playing, 0, sizeof(playing));
    outdoors = list == map_b;
    AW_MwvmBeginMap();
    if (attach(list) <= 0) printf("attach failed\n");
}

/* the save (aw_mwhost.c locals_export through AW_MwvmLocalsEach): every object's values, attached or parked, and every
 * global script's running state and values */
#define SAVED 256
typedef struct {uint32_t ref;int script, global, running, count;aw_mwcell_t cells[8];} saved_t;
typedef struct {saved_t row[SAVED];int n;} save_t;
static void keep(void *user, uint32_t reference, int script, int global, int running, const aw_mwcell_t *cells,
                 int count) {
    save_t *s = (save_t *)user;saved_t *r;
    if (s->n >= SAVED || count > 8) {printf("save full\n");return;}
    r = &s->row[s->n++];
    r->ref = reference;r->script = script;r->global = global;r->running = running;r->count = count;
    memcpy(r->cells, cells, (size_t)count * sizeof(aw_mwcell_t));
}
static void save(save_t *s) {
    s->n = 0;
    AW_MwvmLocalsEach(keep, s);
}
/* the load's import (aw_mwhost.c locals_import): the reset, then the running states and the values */
static void import(const save_t *s) {
    int i, slot, dropped = 0;
    AW_MwvmLocalsReset();
    for (i = 0; i < s->n; i++)
        if (s->row[i].global && !AW_MwvmGlobalScriptSet(s->row[i].script, s->row[i].running)) dropped++;
    for (i = 0; i < s->n; i++)
        for (slot = 0; slot < s->row[i].count; slot++) {
            uint32_t bits = (uint32_t)s->row[i].cells[slot].i;
            if (!(s->row[i].global ? AW_MwvmGlobalScriptLocal(s->row[i].script, slot, bits)
                                   : AW_MwvmLocalSet(s->row[i].ref, s->row[i].script, slot, bits))) dropped++;
        }
    if (dropped) printf("import dropped %d\n", dropped);
}
/* a load: the server spawns the save's map, the import runs (AW_SaveSpawn), the next tick attaches the map */
static void load(const save_t *s, const uint32_t *list) {
    import(s);
    enter(list);
}
/* a new game: the cleared list's import, the run-once new-game scripts, the game's own start script, the map */
static void new_game(const uint32_t *list) {
    save_t none;
    none.n = 0;
    import(&none);
    AW_MwvmNewGame();
    AW_MwvmStartScript(watch_script);
    enter(list);
}

/* CellWatch's and GlobalWatch's values: runs, cc, reads (slots 0, 1, 2: the Python side checks the slots) */
static void watch_line(const char *when, const char *name, uint32_t ref) {
    int script, slot;aw_mwcell_t v[3];
    for (slot = 0; slot < 3; slot++)
        if (!AW_MwvmLocalGet(ref, slot, &script, &v[slot])) {printf("%s %s %s none\n", phase, when, name);return;}
    printf("%s %s %s runs %d cc %d reads %d\n", phase, when, name, (int)v[0].i, (int)v[1].i, (int)v[2].i);
}
/* a global script's instance, -1 never made */
static int global_of(int script) {
    int k;
    for (k = 0; k < AW_MwvmInstanceCount(); k++) {
        aw_mwvm_instance_t *in = AW_MwvmInstance(k);
        if (in && (in->flags & (AWI_USED | AWI_GLOBAL)) == (AWI_USED | AWI_GLOBAL) && (int)in->script == script) return k;
    }
    return -1;
}
static void script_line(const char *when, const char *name, int script) {
    int k = global_of(script);
    if (k < 0) {printf("%s %s %s none\n", phase, when, name);return;}
    printf("%s %s %s runs %d cc %d reads %d\n", phase, when, name, (int)AW_MwvmLocal(k, 0).i,
           (int)AW_MwvmLocal(k, 1).i, (int)AW_MwvmLocal(k, 2).i);
}
static void global_line(const char *when) {script_line(when, "watch", watch_script);}
/* MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: LateWatch's values, the talker's change and CheckTest's state */
static void start_lines(const char *when) {
    int script, k = global_of(check_script);aw_mwcell_t change;
    script_line(when, "late", late_script);
    if (!AW_MwvmLocalGet(TALKER_C, 0, &script, &change)) change.i = -1;
    printf("%s %s talker change %d check %d\n", phase, when, (int)change.i,
           k < 0 ? -1 : (AW_MwvmInstance(k)->flags & AWI_RUNNING) ? 1 : 0);
}
static int read_mem(void *u, uint32_t off, void *out, uint32_t n) {
    (void)u;
    if ((long)off + (long)n > nbuf) return 0;
    memcpy(out, buf + off, n);
    return 1;
}
/* the talker's answer chosen, as the host runs a result (aw_mwhost.c AW_MwscriptRunResult): the speaker's attached
 * script, the result's row, the run on the talker */
static void answer(const char *name) {
    int k, speaker = -1, row_speaker, broken, chosen, ran = 0, length = (int)strlen(answer_text);
    phase = name;
    for (k = 0; k < AW_MwvmInstanceCount(); k++) {
        aw_mwvm_instance_t *in = AW_MwvmInstance(k);
        if (in && (in->flags & (AWI_USED | AWI_GLOBAL)) == AWI_USED && in->reference == TALKER_C) {speaker = in->script;break;}
    }
    chosen = AW_MwvmFindDialogue(read_mem, NULL, AW_MwvmTextHash(answer_text, length), length, speaker, &row_speaker,
                                 &broken);
    if (chosen >= 0 && !broken) ran = AW_MwvmRunDialogue(chosen, TALKER_C, row_speaker);
    printf("%s 0 talk check ran %d\n", phase, ran);
}
/* StarterTest's StartScript LateWatch on its next run: the global it reads (a set of the harness wakes it) */
static void start_late_watch(void) {AW_MwvmGlobalSetBits(start_late, 1);}
static void lines(const char *when) {
    watch_line(when, "ring_a", RING_A);
    watch_line(when, "ring_b", RING_B);
    watch_line(when, "far_b", FAR_B);
    watch_line(when, "grid_b", GRID_B);
    global_line(when);
}
/* one frame of 0.25 s with the player at GAME (game units; map B's map units are a quarter of them): the host's loops
 * of objects no longer in range stop, the player's grid (a room: none), then the scripts (aw_mwhost.c AW_MwscriptTick) */
static void frame(const float game[2]) {
    float player[3];int k;
    for (k = 0; k < AW_MwvmInstanceCount() && k < INSTANCES; k++) {
        aw_mwvm_instance_t *in = AW_MwvmInstance(k);
        if (playing[k] && (!in || !(in->flags & AWI_USED) || !(in->flags & AWI_ACTIVE))) playing[k] = 0;
    }
    if (AW_MwvmPlayerGrid(outdoors ? game : NULL)) {printf("%s %d step grid\n", phase, tick);steps++;}
    player[0] = game[0] * 0.25f;player[1] = game[1] * 0.25f;player[2] = 0;
    AW_MwvmTick(0.25f, player);
}
/* TICKS frames with the player at PLAYER (engine units), the values before, after the first and at the end */
static void run(const char *name, int ticks, const float player[3]) {
    float game[2];
    phase = name;
    game[0] = player[0] * 4.0f;game[1] = player[1] * 4.0f;
    lines("t0");
    for (tick = 1; tick <= ticks; tick++) {
        frame(game);
        if (tick == 1) lines("t1");
    }
    lines("end");
}
/* a walk outdoors: one frame at each of the N positions of XY (game units, x then y) */
static void walk(const char *name, int n, const float *xy) {
    phase = name;
    lines("t0");
    for (tick = 1; tick <= n; tick++) {
        printf("%s %d at %.0f %.0f\n", phase, tick, xy[2 * (tick - 1)], xy[2 * (tick - 1) + 1]);
        frame(xy + 2 * (tick - 1));
        if (tick == 1) lines("t1");
    }
    lines("end");
}
/* the started scripts' phases: N frames at the positions of XY (game units), the values before, after every tick and
 * at the end (a script started in a tick runs first on the next when it was made in it) */
static void started(const char *name, int n, const float *xy) {
    char when[8];
    phase = name;
    start_lines("t0");
    for (tick = 1; tick <= n; tick++) {
        frame(xy + 2 * (tick - 1));
        sprintf(when, "%d", tick);
        start_lines(when);
    }
    start_lines("end");
}

int main(int argc, char **argv) {
    FILE *f;float here[3] = {0, 0, 0};static save_t at_a, at_b, at_grid;
    /* the outdoor walk (game units): map B's cells are 8192 wide; the grid keeps its centre while the player is at
     * most 5120 from the centre cell's middle on either axis. Cell (0,0)'s middle is 4096 4096. */
    static const float inside[] = {4096, 4096, 6000, 4096, 8704, 4096, 9216, 4096};      /* 9216: exactly the margin */
    static const float past[] = {9300, 4096, 9500, 4096, 9700, 4096, 9900, 4096};        /* a step to (1,0) */
    static const float edge[] = {7700, 4096, 8700, 4096, 7700, 4096, 8700, 4096, 7200, 4096, 8192, 4096};
    static const float back[] = {7100, 4096, 7000, 4096, 7000, 4096, 7000, 4096};        /* (1,0)'s margin left: (0,0) */
    static const float north[] = {4096, 9300, 4096, 9400, 4096, 9400};                   /* a step to (0,1) */
    static const float diagonal[] = {9096, 7288, 9096, 7288, 9096, 7288};    /* 5000 off on both axes: the margin holds */
    static const float west[] = {-1100, 12000, -1100, 12000, 1000, 12000, 1100, 12000, 1100, 12000};  /* (-1,1), (0,1) */
    static const float away[] = {9300, 12000, 9300, 12000};                              /* a step to (1,1) */
    static const float back_home[] = {1100, 12000, 1100, 12000, 1100, 12000, 1100, 12000};
    static const float step_again[] = {9300, 12000, 9300, 12000, 9300, 12000};
    static const float newgame_far[] = {4096, 4096, 4096, 4096};
    static const float stay[] = {4096, 4096, 4096, 4096, 4096, 4096, 4096, 4096};        /* (0,0)'s middle, no step */
    static const float east[] = {9300, 4096, 9300, 4096, 9300, 4096};                     /* a step to (1,0) */
    static const float room[] = {0, 0, 0, 0, 0, 0, 0, 0};
    static save_t at_c;
    if (argc < 7) {printf("usage: FILE WATCH LATE CHECK STARTER START_LATE\n");return 2;}
    if (!(f = fopen(argv[1], "rb"))) {printf("no file\n");return 2;}
    nbuf = (long)fread(buf, 1, sizeof(buf), f);fclose(f);
    watch_script = atoi(argv[2]);late_script = atoi(argv[3]);check_script = atoi(argv[4]);
    starter_script = atoi(argv[5]);start_late = atoi(argv[6]);
    host.warn = warn;host.sound = sound;host.sound_playing = sound_playing;host.object = object;
    if (!AW_MwvmLoad(buf, (unsigned long)nbuf, &host)) {printf("load failed\n");return 1;}
    /* a new game in the room (map A): CellChanged 1 on the first run */
    new_game(map_a);run("newgame_a", 4, here);
    /* a door out to map B: 1 on the first run */
    enter(map_b);run("door_b", 4, here);
    save(&at_b);
    /* the save at B loaded at B (the same map): 0 on the first run */
    load(&at_b, map_b);run("load_b_same", 4, here);
    /* the player walks to the placement beyond the range: it comes in, 1 on its first run */
    run("walk_far_b", 2, far_origin);
    /* a door into the room after the load: 1 again; the marker's loop on its second run, the ring disables */
    enter(map_a);run("door_a", 4, here);
    save(&at_a);
    /* the room's save loaded in the room: 0, the marker loops at once, the untaken ring stays */
    load(&at_a, map_a);run("load_a_same", 4, here);
    /* out through the door to B, then the room's save loaded from there (a load onto another map) */
    enter(map_b);run("door_b2", 2, here);
    load(&at_a, map_a);run("load_a_from_b", 4, here);
    /* and B's save loaded from the room */
    load(&at_b, map_b);run("load_b_from_a", 4, here);
    /* a load whose import is followed by a new game before any tick: the new game's 1 */
    import(&at_a);new_game(map_a);run("load_then_newgame", 4, here);
    /* a new game at B */
    new_game(map_b);run("newgame_b", 2, here);
    /* MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: the walk outdoors from the middle of cell (0,0) */
    walk("grid_inside", 4, inside);          /* into cell (1,0) and up to the margin: no step */
    walk("grid_past", 4, past);              /* past it: one step on the first frame */
    walk("grid_edge", 6, edge);              /* back and forth over the cells' edge within the new margin: none */
    walk("grid_back", 4, back);              /* out of (1,0)'s margin westward: a step back to (0,0) */
    walk("grid_north", 3, north);            /* northward: a step to (0,1) */
    walk("grid_diagonal", 3, diagonal);      /* off on both axes, each within the margin: none */
    walk("grid_west", 5, west);              /* below 0: a step to (-1,1), then back to (0,1) past its margin */
    save(&at_grid);
    walk("grid_away", 2, away);              /* a step to (1,1) before the load */
    /* the save loaded at its own place: the reset drops the grid's centre, the load's first frame sets it again
     * without a step, and no script reads 1 */
    load(&at_grid, map_b);walk("grid_load", 4, back_home);
    walk("grid_load_then_step", 3, step_again);   /* and the next step after it raises it again */
    /* the interpreter's own guard: a step raised after a load's reset and before its first frame is cleared by it */
    load(&at_grid, map_b);AW_MwvmCellStep();walk("grid_load_step_first", 2, back_home);
    /* through a room and out: the room drops the centre, the door raises it once and the arrival sets the centre
     * without a step, far from the old one */
    enter(map_a);run("grid_room", 2, here);
    enter(map_b);walk("grid_door_out", 3, step_again);
    /* a new game far from the centre: set again without a step */
    new_game(map_b);walk("grid_newgame", 2, newgame_far);
    /* MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: StarterTest runs from here on (a start in a frame without a
     * change: it reads nothing itself) */
    AW_MwvmStartScript(starter_script);
    /* LateWatch made by StartScript in a frame without a cell change (outdoors, at (0,0)'s middle): 0 */
    start_late_watch();started("start_quiet", 4, stay);
    /* stopped, then started again in the frame of an outdoor step: 1 */
    AW_MwvmGlobalScriptSet(late_script, 0);start_late_watch();started("start_step", 3, east);
    /* stopped, through a door into the talker's room: it does not run there */
    AW_MwvmGlobalScriptSet(late_script, 0);enter(map_c);started("talk_room", 3, room);
    /* started again in a frame without a change, after the door it missed while stopped: 0 */
    start_late_watch();started("restart_quiet", 4, room);
    /* stopped, then started in a door's frame (by StarterTest, which the door raises too): 1 */
    AW_MwvmGlobalScriptSet(late_script, 0);enter(map_c);start_late_watch();started("start_door", 4, room);
    /* stopped and saved; the save loaded in the room and LateWatch started in the load's first frame: 0
     * (MWSCRIPT-CELLCHANGED-ON-LOAD-75 kept) */
    AW_MwvmGlobalScriptSet(late_script, 0);save(&at_c);load(&at_c, map_c);start_late_watch();
    started("start_load", 4, room);
    /* the talker's answer starts CheckTest in a frame without a change: it waits, the talker stays */
    answer("answer_quiet");started("answer_quiet", 4, room);
    /* the player leaves through a door: CheckTest reads 1, sets the parked talker's change and stops */
    enter(map_a);started("answer_leave", 3, room);
    /* back in the room: the talker's own script disables it on its first run */
    enter(map_c);started("answer_back", 3, room);
    /* the answer again (a cell check the masters start twice, HolmarCellCheck) after the door it missed while
     * stopped: it waits again */
    answer("answer_again");started("answer_again", 4, room);
    {const aw_mwvm_stats_t *s = AW_MwvmStats();
     printf("stats runs %lu steps %d aborted %lu\n", s->runs, steps, s->aborted);}
    return 0;
}
