# SPDX-License-Identifier: GPL-3.0-only
"""CellChanged after a load, a door, a new game (MWSCRIPT-CELLCHANGED-ON-LOAD-75), a walk outdoors from one cell into
the next (MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68), and on the first run of a global script StartScript starts, in a script
or a dialogue answer (MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: CellChangedStartScriptTests).

After a saved game was loaded every script read CellChanged 1 on its first run: the save's import set the flag on every
instance (aw_mwvm.c AW_MwvmLocalsReset), the load's spawn attached the map again and set it once more on every
placement and global script (AW_MwvmBeginMap, AW_MwvmAttach), and the tick set it again on each one's first activation.
So the Ring of Azura, which Azura's farewell enables in the Facility Cavern and whose script disables it at a cell change
(if ( doOnce == 1 ) return, then if ( CellChanged == 1 ) Disable), vanished when the player saved and loaded there before
taking it; every script with a cell-change branch ran it again after each load. The original's rule as OpenMW 0.51 keeps
it: a load changes to the saved cell without the change event and clears the flag (apps/openmw/mwstate/
statemanagerimp.cpp: changeToCell with changeEvent false, then markCellAsUnchanged), so CellChanged reads 0 on every
script's first run after a load; a door, a travel, a teleport and a new game raise it (mwworld/scene.cpp
changeToInteriorCell, changeCellGrid), and the flag lasts one frame (engine.cpp clears it after the frame's scripts).

Outdoors the original raises the same flag when the player walks far enough into the next cell: the loaded grid follows
the player with a margin, its centre kept while the player is at most half a cell plus 1,024 game units (5,120; 1,280
engine units) from the centre cell's middle on either axis, else moved to the cell under the player, and that change
raises CellChanged for every script running in that frame, the global ones included (mwworld/scene.cpp getNewGridCenter,
playerMoved, changeCellGrid). Only a map's attach, an instance's first activation and a reset raised it here, so a script
already running read 0 on every outdoor step (aw_mwvm.c AW_MwvmPlayerGrid and AW_MwvmCellStep, called by aw_mwhost.c
player_cell_update before the scripts run).

A synthetic master is compiled by the builder's own compiler and writer, and the real interpreter runs it
(tests/aga_mwvm_cellchanged_load_test.c) through the host's own order of calls: a new game, doors, saves, loads in place
and onto another map, and a walk outdoors over cell edges, with a watcher script on each map and a running global script
recording what CellChanged reads on each run, the ring's own shape, and sound markers that loop at CellChanged == 0.
Synthetic data only; the native part runs in the Linux gate."""
import functools
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package for every module
# the discovery imports after this one in the same process
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript.codegen import SCRIPT_INERT  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, soun, acti, cell_exterior, cell_interior  # noqa: E402

# the global write makes the watcher's work seen outside its own values (a script that only sets its own locals is
# INERT and never attached: tools/mwscript/codegen.py SCRIPT_INERT)
WATCH = '''short runs
short cc
short reads
set runs to runs + 1
set cc to 0
if ( CellChanged == 1 )
    set cc to 1
    set reads to reads + 1
    set Seen to reads
endif
'''
SCRIPTS = {
    # what CellChanged reads on each run: on the last run (cc) and how many runs read 1 (reads)
    'CellWatch': 'Begin CellWatch\n' + WATCH + 'End',
    # the same as a global script (started as the game's start script is)
    'GlobalWatch': 'Begin GlobalWatch\n' + WATCH + 'End',
    # the Ring of Azura's lines as the register entry reads them from Morrowind.esm ringAzuraScript
    'RingAzuraTest': '''Begin RingAzuraTest
short doOnce
if ( doOnce == 1 )
    return
endif
if ( CellChanged == 1 )
    Disable
endif
End''',
    # a sound marker: its loop starts on a run that reads CellChanged 0 (tests/test_mwscript.py MarkerZero)
    'MarkerZero': '''begin MarkerZero
if ( CellChanged == 0 )
    if ( GetSoundPlaying "Drip" == 0 )
        PlayLoopSound3DVP "Drip" 0.4, 1.0
    endif
endif
end''',
    # MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: a global script no start list names, started later by StartScript
    'LateWatch': 'Begin LateWatch\n' + WATCH + 'End',
    # a running global script that starts it when the harness sets StartLate
    'StarterTest': '''Begin StarterTest
if ( StartLate == 1 )
    set StartLate to 0
    StartScript LateWatch
endif
End''',
    # the shape of the masters' cell checks a dialogue answer starts (Tribunal's TherdonCellCheck): at the player's next
    # cell change the person's local is set and the check stops
    'CheckTest': '''Begin CheckTest
if ( CellChanged == 1 )
    set talker_obj.change to 1
    StopScript CheckTest
endif
End''',
    # the person's own script (Therdon's shape): it disables itself once it reads change 1
    'TalkerScript': '''Begin TalkerScript
short change
short doonce
if ( doonce == 0 )
    if ( change == 1 )
        Disable
        set doonce to 1
    endif
endif
End''',
}
RING_A, DRIP_A, AZURA_A, RING_B, FAR_B, GRID_B, DRIP_B = 601, 602, 603, 701, 702, 703, 704
TALKER_C = 801
# the talker's answer whose result starts the cell check (tests/aga_mwvm_cellchanged_load_test.c answer_text)
ANSWER = 'StartScript CheckTest'


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-mwvm-cellchanged-'))
    try:
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('Seen', 's', 0), glob('StartLate', 's', 0),
               soun('Drip', 'Fx\\drip.wav')]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
        out += [acti('watch_obj', 'CellWatch'), acti('drip_obj', 'MarkerZero'), acti('azura_obj', 'RingAzuraTest'),
                acti('talker_obj', 'TalkerScript')]
        # the talker's answer (an INFO of a topic, spoken by the talker) whose result starts the cell check
        out += [record('DIAL', sub('NAME', 'Talk Test'), sub('DATA', b'\0')),
                record('INFO', sub('INAM', '1'), sub('ONAM', 'talker_obj'), sub('NAME', 'I will wait.'),
                       sub('BNAM', ANSWER))]
        # map A: a room (the Facility Cavern's stand-in); map B: outdoors, one placement far beyond the activation
        # range (12,288 game units by default) in a cell of its own, and a watcher with a sound marker by the corner of
        # cells (0,0), (1,0), (0,1) and (1,1), in range of the whole outdoor walk
        out.append(cell_interior('Facility Test', [(RING_A, 'watch_obj', (0, 0, 0)), (DRIP_A, 'drip_obj', (8, 0, 0)),
                                                   (AZURA_A, 'azura_obj', (16, 0, 0))]))
        out.append(cell_exterior(0, 0, [(RING_B, 'watch_obj', (100, 100, 0)), (GRID_B, 'watch_obj', (8000, 8000, 0)),
                                        (DRIP_B, 'drip_obj', (8100, 8000, 0))]))
        out.append(cell_exterior(12, 0, [(FAR_B, 'watch_obj', (100000, 100, 0))]))
        # map C: the talker's room
        out.append(cell_interior('Talker Test', [(TALKER_C, 'talker_obj', (0, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog), {'ops_per_run': 500})
        return prog, comp, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def slot(prog, script, name):
    return prog.script_locals[script][name.casefold()][1]


class WatcherSlotTests(unittest.TestCase):
    def test_the_slots_the_harness_reads_and_every_script_runs(self):
        # the harness prints slots 0, 1 and 2 of the watchers as runs, cc and reads
        prog, comp, _ = compiled()
        for script in ('cellwatch', 'globalwatch', 'latewatch'):
            self.assertEqual([slot(prog, script, n) for n in ('runs', 'cc', 'reads')], [0, 1, 2])
        self.assertEqual(slot(prog, 'talkerscript', 'change'), 0)     # the talker's line reads slot 0
        for script in ('cellwatch', 'globalwatch', 'ringazuratest', 'markerzero', 'latewatch', 'startertest',
                       'checktest', 'talkerscript'):
            c = comp[prog.scripts.index[script]]
            self.assertIsNone(c.error, script)
            self.assertFalse(c.flags & SCRIPT_INERT, script)       # attached and run


@functools.lru_cache(maxsize=None)
def harness():
    """The native harness built and run once for the module's classes: its output lines, the watchers' values by
    (phase, when, name) and the events by (phase, kind, name) as tick lists."""
    prog, _, raw = compiled()
    tmp = Path(tempfile.mkdtemp(prefix='aw-mwvm-cellchanged-native-'))
    try:
        (tmp / 'test.awm').write_bytes(raw)
        src = ROOT / 'engine/aga/src'
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(src),
                                str(ROOT / 'tests/aga_mwvm_cellchanged_load_test.c'), str(src / 'aw_mwvm.c'),
                                '-o', str(tmp / 'cellchanged')], capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        index = prog.scripts.index
        run = subprocess.run([str(tmp / 'cellchanged'), str(tmp / 'test.awm')] +
                             [str(index[s]) for s in ('globalwatch', 'latewatch', 'checktest', 'startertest')] +
                             [str(prog.globals.index['startlate'])], capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = run.stdout.splitlines()
    values, events = {}, {}
    for line in out:
        f = line.split()
        if len(f) == 9 and f[3] == 'runs':
            values[(f[0], f[1], f[2])] = {'runs': int(f[4]), 'cc': int(f[6]), 'reads': int(f[8])}
        elif len(f) == 7 and f[2:4] == ['talker', 'change'] and f[5] == 'check':
            values[(f[0], f[1], 'talker')] = {'change': int(f[4]), 'check': int(f[6])}
        elif len(f) == 6 and f[2] == 'talk':
            events.setdefault((f[0], 'talk', f[3]), []).append(int(f[5]))
        elif len(f) == 4 and f[2] in ('loop', 'disable', 'step'):
            events.setdefault((f[0], f[2], f[3]), []).append(int(f[1]))
    return out, values, events


class HarnessReads:
    """What the harness printed, read by phase (the native classes below)."""

    @classmethod
    def setUpClass(cls):
        cls.out, cls.values, cls.events = harness()

    def first_read(self, phase, name):
        """What CellChanged read on NAME's first run of PHASE (the run must be its first tick's)."""
        before, after = self.values[(phase, 't0', name)], self.values[(phase, 't1', name)]
        self.assertEqual(after['runs'], before['runs'] + 1, (phase, name, self.out))
        return after['cc']

    def ones(self, phase, name):
        """How many of NAME's runs in PHASE read CellChanged 1."""
        return self.values[(phase, 'end', name)]['reads'] - self.values[(phase, 't0', name)]['reads']

    def ticks(self, phase, kind, name):
        return self.events.get((phase, kind, name), [])

    def steps(self, phase):
        """The ticks of PHASE on which the player's outdoor grid moved (AW_MwvmPlayerGrid returned 1)."""
        return self.ticks(phase, 'step', 'grid')


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class CellChangedOnLoadTests(HarnessReads, unittest.TestCase):
    def test_the_harness_ran_clean(self):
        self.assertFalse([l for l in self.out if l.startswith(('warn', 'import dropped', 'attach failed',
                                                               'save full', 'load failed'))], self.out)
        self.assertIn('stats', self.out[-1])
        self.assertTrue(self.out[-1].endswith('aborted 0'), self.out[-1])

    def test_a_load_in_place_reads_cellchanged_0_on_the_first_run(self):
        # outdoors: the save at B loaded at B
        self.assertEqual(self.first_read('load_b_same', 'ring_b'), 0)
        self.assertEqual(self.ones('load_b_same', 'ring_b'), 0)
        self.assertEqual(self.first_read('load_b_same', 'watch'), 0)     # the running global script too
        self.assertEqual(self.ones('load_b_same', 'watch'), 0)
        # the room: the untaken ring stays (its script never disables it), the marker's loop starts at once
        self.assertEqual(self.first_read('load_a_same', 'ring_a'), 0)
        self.assertEqual(self.ones('load_a_same', 'ring_a'), 0)
        self.assertEqual(self.ticks('load_a_same', 'disable', 'azura_a'), [])
        self.assertEqual(self.ticks('load_a_same', 'loop', 'drip_a')[:1], [1])
        self.assertEqual(self.first_read('load_a_same', 'watch'), 0)

    def test_a_load_onto_another_map_reads_cellchanged_0_on_the_first_run(self):
        # the room's save loaded from B, and B's save loaded from the room
        self.assertEqual(self.first_read('load_a_from_b', 'ring_a'), 0)
        self.assertEqual(self.ones('load_a_from_b', 'ring_a'), 0)
        self.assertEqual(self.ticks('load_a_from_b', 'disable', 'azura_a'), [])
        self.assertEqual(self.first_read('load_a_from_b', 'watch'), 0)
        self.assertEqual(self.first_read('load_b_from_a', 'ring_b'), 0)
        self.assertEqual(self.ones('load_b_from_a', 'ring_b'), 0)
        self.assertEqual(self.first_read('load_b_from_a', 'watch'), 0)

    def test_a_load_puts_the_saved_values_back(self):
        # what the watchers read before the first tick of a load is what the save held
        self.assertEqual(self.values[('load_b_same', 't0', 'ring_b')], self.values[('door_b', 'end', 'ring_b')])
        self.assertEqual(self.values[('load_a_same', 't0', 'ring_a')], self.values[('door_a', 'end', 'ring_a')])
        self.assertEqual(self.values[('load_a_from_b', 't0', 'ring_a')], self.values[('door_a', 'end', 'ring_a')])
        self.assertEqual(self.values[('load_b_from_a', 't0', 'ring_b')], self.values[('door_b', 'end', 'ring_b')])

    def test_a_door_still_raises_cellchanged_once(self):
        for phase, name in (('door_b', 'ring_b'), ('door_a', 'ring_a'), ('door_b2', 'ring_b')):
            self.assertEqual(self.first_read(phase, name), 1, phase)
            self.assertEqual(self.ones(phase, name), 1, phase)      # the next runs read 0
            self.assertEqual(self.first_read(phase, 'watch'), 1, phase)
            self.assertEqual(self.ones(phase, 'watch'), 1, phase)
        # a door after a load: the load left nothing behind
        self.assertEqual(self.ticks('door_a', 'disable', 'azura_a'), [1])

    def test_a_new_game_still_raises_cellchanged(self):
        for phase, name in (('newgame_a', 'ring_a'), ('newgame_b', 'ring_b'), ('load_then_newgame', 'ring_a')):
            self.assertEqual(self.first_read(phase, name), 1, phase)
            self.assertEqual(self.ones(phase, name), 1, phase)
            self.assertEqual(self.first_read(phase, 'watch'), 1, phase)
        self.assertEqual(self.ticks('newgame_a', 'disable', 'azura_a'), [1])
        # a load's import followed by a new game before any frame: the new game's rule
        self.assertEqual(self.ticks('load_then_newgame', 'disable', 'azura_a'), [1])

    def test_the_sound_markers_loop_as_before_after_a_door(self):
        # "if ( CellChanged == 0 )": after a door or a new game the loop starts on the run after the one that read 1;
        # after a load on the first run, as the original's flag reads 0 there
        self.assertEqual(self.ticks('newgame_a', 'loop', 'drip_a')[:1], [2])
        self.assertEqual(self.ticks('door_a', 'loop', 'drip_a')[:1], [2])
        self.assertEqual(self.ticks('load_a_from_b', 'loop', 'drip_a')[:1], [1])

    def test_a_placement_coming_into_range_after_a_load_reads_1(self):
        # out of the activation range at the load: it does not run then, and reads 1 on its first run when the player
        # comes near, as an object a cell change brings in does
        self.assertEqual(self.values[('load_b_same', 'end', 'far_b')]['runs'],
                         self.values[('load_b_same', 't0', 'far_b')]['runs'])
        self.assertEqual(self.first_read('walk_far_b', 'far_b'), 1)
        self.assertEqual(self.ones('walk_far_b', 'far_b'), 1)


# the walk's phases with a step on their first frame, and the ones with none (tests/aga_mwvm_cellchanged_load_test.c)
STEP_PHASES = ('grid_past', 'grid_back', 'grid_north', 'grid_away', 'grid_load_then_step')
QUIET_PHASES = ('grid_inside', 'grid_edge', 'grid_diagonal')


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class CellChangedOutdoorStepTests(HarnessReads, unittest.TestCase):
    """MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: the walk outdoors on map B, from the middle of cell (0,0) (4096 4096, game
    units), with a watcher (grid_b) and a sound marker (drip_b) at 8000 8000 and the running global script (watch)."""

    def test_a_walk_inside_the_margin_raises_nothing(self):
        # into cell (1,0) and up to 9216, exactly half a cell plus 1,024 from (0,0)'s middle: the centre stays
        for phase in QUIET_PHASES:
            self.assertEqual(self.steps(phase), [], phase)
            self.assertEqual(self.ones(phase, 'grid_b'), 0, phase)
            self.assertEqual(self.ones(phase, 'watch'), 0, phase)

    def test_a_walk_past_the_margin_raises_cellchanged_for_one_run(self):
        # 9300: past the margin, the centre moves to (1,0) on the first frame; every script running then reads 1 once,
        # the global one too, and 0 on the next runs
        for phase in STEP_PHASES:
            self.assertEqual(self.first_read(phase, 'grid_b'), 1, phase)
            self.assertEqual(self.ones(phase, 'grid_b'), 1, phase)
            self.assertEqual(self.first_read(phase, 'watch'), 1, phase)
            self.assertEqual(self.ones(phase, 'watch'), 1, phase)
            self.assertEqual(self.values[(phase, 'end', 'grid_b')]['cc'], 0, phase)
            self.assertEqual(self.steps(phase), [1], phase)

    def test_back_and_forth_over_the_edge_does_not_flicker(self):
        # over the edge of cells (0,0) and (1,0) (x 8192) six times within (1,0)'s margin: no step and no 1
        self.assertEqual(self.steps('grid_edge'), [])
        self.assertEqual(self.ones('grid_edge', 'grid_b'), 0)
        self.assertEqual(self.ones('grid_edge', 'watch'), 0)
        # the margin is on each axis, not a circle: 5,000 off on both (7,071 straight) keeps the centre
        self.assertEqual(self.steps('grid_diagonal'), [])

    def test_the_centre_follows_the_cell_under_the_player_below_zero(self):
        # -1100 is in cell -1 (rounded down, not toward 0): the centre moves there; 1000 is within its margin; 1100 is
        # past it, back to cell 0: two steps, two runs reading 1
        self.assertEqual(self.ones('grid_west', 'grid_b'), 2)
        self.assertEqual(self.ones('grid_west', 'watch'), 2)
        self.assertEqual(self.steps('grid_west'), [1, 4])

    def test_a_load_then_a_step(self):
        # the save loaded at its own place after a step away: the load's first frame sets the centre without a step and
        # no script reads 1 (MWSCRIPT-CELLCHANGED-ON-LOAD-75 kept); the next step raises it again
        self.assertEqual(self.steps('grid_load'), [])
        self.assertEqual(self.first_read('grid_load', 'grid_b'), 0)
        self.assertEqual(self.ones('grid_load', 'grid_b'), 0)
        self.assertEqual(self.first_read('grid_load', 'watch'), 0)
        self.assertEqual(self.ones('grid_load', 'watch'), 0)
        self.assertEqual(self.first_read('grid_load_then_step', 'grid_b'), 1)
        self.assertEqual(self.first_read('grid_load_then_step', 'watch'), 1)
        self.assertEqual(self.steps('grid_load_then_step'), [1])
        # a step raised between a load's reset and its first frame is cleared with the rest
        self.assertEqual(self.first_read('grid_load_step_first', 'grid_b'), 0)
        self.assertEqual(self.ones('grid_load_step_first', 'grid_b'), 0)
        self.assertEqual(self.first_read('grid_load_step_first', 'watch'), 0)
        self.assertEqual(self.ones('grid_load_step_first', 'watch'), 0)

    def test_a_room_a_door_and_a_new_game_set_the_centre_without_a_step(self):
        # a room has no grid; out through the door far from the old centre: the door's 1 once, no step; a new game the
        # same
        self.assertEqual(self.steps('grid_room'), [])
        for phase in ('grid_door_out', 'grid_newgame'):
            self.assertEqual(self.steps(phase), [], phase)
            self.assertEqual(self.first_read(phase, 'grid_b'), 1, phase)
            self.assertEqual(self.ones(phase, 'grid_b'), 1, phase)
            self.assertEqual(self.first_read(phase, 'watch'), 1, phase)
        # the earlier phases: a door out, a load and a walk far outdoors count no step at their arrival
        for phase in ('door_b', 'load_b_same', 'door_b2', 'load_b_from_a', 'newgame_b'):
            self.assertEqual(self.steps(phase), [], phase)

    def test_an_outdoor_sound_markers_loop_is_kept_across_steps(self):
        # "if ( CellChanged == 0 )": the marker skips the step's run and finds its loop still playing on the next one, so
        # a step neither starts it again nor stops it; after a door it starts on the second run, after a load the first
        self.assertEqual(self.ticks('newgame_b', 'loop', 'drip_b'), [2])
        for phase in STEP_PHASES + QUIET_PHASES + ('grid_west',):
            self.assertEqual(self.ticks(phase, 'loop', 'drip_b'), [], phase)
        self.assertEqual(self.ticks('grid_load', 'loop', 'drip_b'), [1])
        self.assertEqual(self.ticks('grid_door_out', 'loop', 'drip_b'), [2])

    def test_every_step_the_host_saw_is_counted(self):
        # grid_past, grid_back, grid_north, grid_west (2), grid_away, grid_load_then_step, the walk to the far
        # placement at the start (a step of 12 cells), and start_step's (CellChangedStartScriptTests)
        self.assertEqual(self.steps('walk_far_b'), [1])
        self.assertEqual(self.steps('start_step'), [1])
        self.assertIn(' steps 9 ', self.out[-1])


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class CellChangedStartScriptTests(HarnessReads, unittest.TestCase):
    """MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: a global script started by StartScript, in a script or in a
    dialogue answer, reads CellChanged 1 on its first run only when the player's cell changed in the frame of its start,
    as the original's one flag for the frame reads (OpenMW 0.51 mwscript/cellextensions.cpp:30-37 hasCellChanged,
    mwscript/miscextensions.cpp:144-162 and globalscripts.cpp:128-185: StartScript only sets the script running, and it
    runs in that frame's global scripts; engine.cpp:280-289 clears the flag after them). Here every start read 1: the
    instance was made with the flag, a stopped one got it at every map change and kept it, and the tick raised it on a
    global script's first running frame. The masters start twelve scripts this way that wait for the player's next cell
    change to move, disable or kill the person who started them (TherdonCellCheck, MoveMehra, JeleenScript ...): they
    did it at once, in front of the player. LateWatch records its reads; CheckTest has the shape of TherdonCellCheck."""

    def first_started(self, phase, name='late'):
        """What CellChanged read on the first run of NAME in PHASE (the tick on which its runs first grew, by one)."""
        before = self.values[(phase, 't0', name)]['runs'] if (phase, 't0', name) in self.values else 0
        tick = 1
        while (phase, str(tick), name) in self.values:
            now = self.values[(phase, str(tick), name)]
            if now['runs'] != before:
                self.assertEqual(now['runs'], before + 1, (phase, tick))
                return now['cc']
            tick += 1
        self.fail('%s did not run in %s' % (name, phase))

    def talker(self, phase, when):
        return self.values[(phase, when, 'talker')]

    def test_a_start_in_a_frame_without_a_change_reads_0(self):
        # made by StartScript outdoors at (0,0)'s middle, nothing changing: it reads 0 on its first run and after
        self.assertIn('start_quiet t0 late none', self.out)     # never made before
        self.assertEqual(self.first_started('start_quiet'), 0)
        self.assertGreaterEqual(self.values[('start_quiet', 'end', 'late')]['runs'], 3)
        self.assertEqual(self.values[('start_quiet', 'end', 'late')]['reads'], 0)
        self.assertEqual(self.steps('start_quiet'), [])

    def test_a_restart_after_a_door_it_missed_while_stopped_reads_0(self):
        # stopped through the door into the talker's room (talk_room: it does not run), then started again in a frame
        # without a change: the door's frame is over
        self.assertEqual(self.ones('talk_room', 'late'), 0)
        self.assertEqual(self.values[('talk_room', 'end', 'late')]['runs'],
                         self.values[('talk_room', 't0', 'late')]['runs'])
        self.assertEqual(self.first_started('restart_quiet'), 0)
        self.assertEqual(self.ones('restart_quiet', 'late'), 0)

    def test_a_start_in_a_frame_with_a_change_reads_1_once(self):
        # started by a script in the frame of an outdoor step and in a door's frame: 1 on the first run, then 0
        for phase in ('start_step', 'start_door'):
            self.assertEqual(self.first_started(phase), 1, phase)
            self.assertEqual(self.ones(phase, 'late'), 1, phase)
            self.assertEqual(self.values[(phase, 'end', 'late')]['cc'], 0, phase)
        self.assertEqual(self.steps('start_step'), [1])

    def test_a_start_in_a_loads_first_frame_reads_0(self):
        # MWSCRIPT-CELLCHANGED-ON-LOAD-75 kept: the save loaded in the room, the script started in the load's first frame
        self.assertEqual(self.first_started('start_load'), 0)
        self.assertEqual(self.ones('start_load', 'late'), 0)

    def test_a_cell_check_an_answer_starts_waits_for_the_players_next_cell_change(self):
        # the answer's result ran on the talker and started CheckTest in a frame without a change: it keeps running and
        # the talker keeps its place (no change, not disabled) while the player stays in the room
        self.assertEqual(self.ticks('answer_quiet', 'talk', 'check'), [1])
        self.assertEqual(self.talker('answer_quiet', 't0'), {'change': 0, 'check': 1})
        for tick in ('1', '2', '3', '4', 'end'):
            self.assertEqual(self.talker('answer_quiet', tick), {'change': 0, 'check': 1}, tick)
        self.assertEqual(self.ticks('answer_quiet', 'disable', 'talker'), [])
        # the player leaves through a door: the check reads 1 there, sets the parked talker's change and stops
        self.assertEqual(self.talker('answer_leave', '1'), {'change': 1, 'check': 0})
        self.assertEqual(self.talker('answer_leave', 'end'), {'change': 1, 'check': 0})
        # back in the room: the talker's own script disables it on its first run (Therdon gone when the player returns)
        self.assertEqual(self.ticks('answer_back', 'disable', 'talker'), [1])

    def test_a_cell_check_started_again_after_a_door_it_missed_waits_again(self):
        # stopped by itself, it was not running through answer_back's door; the answer again in a frame without a
        # change (HolmarCellCheck is started twice in its quest): it runs and waits
        self.assertEqual(self.ticks('answer_again', 'talk', 'check'), [1])
        for tick in ('1', '2', '3', '4', 'end'):
            self.assertEqual(self.talker('answer_again', tick)['check'], 1, tick)

    def test_the_harness_ran_its_starts_clean(self):
        self.assertFalse([l for l in self.out if l.startswith(('warn', 'import dropped', 'attach failed', 'save full'))])
        self.assertTrue(self.out[-1].endswith('aborted 0'), self.out[-1])


def code(path):
    import re
    return re.sub(r'/\*.*?\*/', '', (ROOT / path).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class LoadOrderWiringTests(unittest.TestCase):
    """The interpreter tells a load from a new game by the host's order of calls: the import's reset first, then a new
    game's AW_MwvmNewGame before the map is attached; the first tick after a load clears the flag."""

    def test_the_import_resets_first_and_a_new_game_starts_after_it(self):
        host = code('engine/aga/src/aw_mwhost.c')
        imp = function(host, 'static void locals_import(const aw_ledger_t *l){')
        self.assertLess(imp.index('AW_MwvmLocalsReset();'), imp.index('AW_MwvmGlobalScriptSet('))
        tick = function(host, 'void AW_MwscriptTick(float dt){')
        new_game = tick[tick.index('if(new_game_pending){'):]
        self.assertLess(new_game.index('script_import(&aw_ledger);'), new_game.index('AW_MwvmNewGame();'))
        self.assertLess(tick.index('AW_MwvmNewGame();'), tick.index('attach_map();'))
        self.assertLess(tick.index('attach_map();'), tick.index('AW_MwvmTick(dt,player);'))
        # the save's load imports through the hook (aw_save.c AW_SaveSpawn)
        self.assertIn('aw_save_script_import=script_import;', host)

    def test_the_interpreter_marks_a_load_and_its_first_tick_clears_the_flag(self):
        vm = code('engine/aga/src/aw_mwvm.c')
        self.assertIn('vm.load_unchanged=1;', function(vm, 'void AW_MwvmLocalsReset(void){'))
        self.assertIn('vm.load_unchanged=0;', function(vm, 'int AW_MwvmNewGame(void){'))
        tick = function(vm, 'void AW_MwvmTick(float dt,const float player[3]){')
        self.assertLess(tick.index('if(vm.load_unchanged)'), tick.index('for(i=0;i<n;i++){'))


class OutdoorStepWiringTests(unittest.TestCase):
    """MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: the host gives the interpreter the player's outdoor position (game units)
    every frame before the scripts run, a room none; the margin is the original's; a load and a new game drop the centre;
    the console's status line counts the steps."""

    def test_the_host_passes_the_player_outdoors_before_the_scripts_run(self):
        host = code('engine/aga/src/aw_mwhost.c')
        self.assertTrue('static void player_cell_update(void){' in host, 'player_cell_update')
        update = function(host, 'static void player_cell_update(void){')
        # outdoors (kind 1) AT is the player's position in game units (AW_WorldToSource); a room or nothing: NULL
        self.assertIn('AW_MwvmPlayerGrid(kind==1?at:NULL);', update)
        self.assertLess(update.index('AW_WorldToSource(sv.name,sv_player->v.origin,at)'),
                        update.index('AW_MwvmPlayerGrid('))
        tick = function(host, 'void AW_MwscriptTick(float dt){')
        self.assertLess(tick.index('attach_map();'), tick.index('player_cell_update();'))
        self.assertLess(tick.index('player_cell_update();'), tick.index('AW_MwvmTick(dt,player);'))
        self.assertTrue('AW_MwvmStats()->cell_steps' in host, 'the status line counts the steps')

    def test_the_margin_is_half_a_cell_plus_1024_game_units(self):
        # OpenMW 0.51 mwworld/scene.cpp getNewGridCenter: cellSize / 2 + mCellLoadingThreshold (1024.f, scene.cpp's
        # constructor), the cell 8192 game units (ESM::Constants::CellSizeInUnits); engine units are a quarter
        head = (ROOT / 'engine/aga/src/aw_mwvm.h').read_text(encoding='utf-8')
        self.assertTrue('#define AW_MWVM_CELL_UNITS 8192 ' in head, 'AW_MWVM_CELL_UNITS 8192')
        self.assertTrue('#define AW_MWVM_GRID_KEEP 5120.0f ' in head, 'AW_MWVM_GRID_KEEP 5120.0f')
        self.assertEqual(8192 // 2 + 1024, 5120)
        self.assertEqual(5120 / 4, 1280.0)

    def test_a_load_and_a_new_game_drop_the_centre_and_a_step_raises_every_running_script(self):
        vm = code('engine/aga/src/aw_mwvm.c')
        self.assertTrue('int AW_MwvmPlayerGrid(const float at[2]){' in vm, 'AW_MwvmPlayerGrid')
        self.assertTrue('int AW_MwvmCellStep(void){' in vm, 'AW_MwvmCellStep')
        self.assertIn('vm.grid_set=0;', function(vm, 'void AW_MwvmLocalsReset(void){'))
        self.assertIn('vm.grid_set=0;', function(vm, 'int AW_MwvmNewGame(void){'))
        grid = function(vm, 'int AW_MwvmPlayerGrid(const float at[2]){')
        self.assertIn('AW_MwvmCellStep();', grid)
        step = function(vm, 'int AW_MwvmCellStep(void){')
        self.assertIn('in->flags|=AWI_CELLCHANGED;', step)
        self.assertIn('vm.stats.cell_steps++;', step)
        # a global script that is not running reads nothing (it runs in no frame); a dialogue's scratch run neither
        self.assertIn('((in->flags&AWI_GLOBAL) && !(in->flags&AWI_RUNNING))', step)


class StartScriptWiringTests(unittest.TestCase):
    """MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76: the frame's mark of a cell change, raised by a map's attach, an
    outdoor step and a new game, cleared after the frame's scripts and in a load's first frame; every start of a global
    script takes its flag from it; the tick raises the flag on an object coming into range only."""

    def test_the_frames_mark_is_raised_by_a_change_and_cleared_after_the_scripts(self):
        vm = code('engine/aga/src/aw_mwvm.c')
        for head in ('void AW_MwvmBeginMap(void){', 'int AW_MwvmCellStep(void){', 'int AW_MwvmNewGame(void){'):
            self.assertIn('vm.cell_frame=1;', function(vm, head), head)
        self.assertIn('vm.cell_frame=0;', function(vm, 'void AW_MwvmLocalsReset(void){'))
        tick = function(vm, 'void AW_MwvmTick(float dt,const float player[3]){')
        load = tick[tick.index('if(vm.load_unchanged){'):tick.index('for(i=0;i<n;i++){\n        int k')]
        self.assertIn('vm.cell_frame=0;', load)
        # after the round of scripts, as OpenMW's markCellAsUnchanged after the local and global scripts
        self.assertLess(tick.index('used+=run(k);'), tick.rindex('vm.cell_frame=0;'))

    def test_every_start_takes_the_flag_from_the_frame_and_the_tick_raises_objects_only(self):
        vm = code('engine/aga/src/aw_mwvm.c')
        start = function(vm, 'static void global_start(aw_mwvm_instance_t *in){')
        self.assertIn('in->flags&=~(AWI_QUIET|AWI_CELLCHANGED);', start)
        self.assertIn('if(vm.cell_frame)in->flags|=AWI_CELLCHANGED;', start)
        made = function(vm, 'static int global_instance(int script,int create){')
        self.assertIn('vm.inst[k].flags=AWI_USED|AWI_GLOBAL;', made)
        self.assertNotIn('AWI_GLOBAL|AWI_CELLCHANGED', made)
        self.assertIn('global_start(&vm.inst[k]);', function(vm, 'void AW_MwvmStartScript(int script){'))
        self.assertIn('global_start(&vm.inst[k]);', function(vm, 'int AW_MwvmGlobalScriptSet(int script,int running){'))
        run = function(vm, 'static int run(int k){')
        opcode = run[run.index('case AWM_STARTSCRIPT:'):run.index('case AWM_STOPSCRIPT:')]
        self.assertIn('global_start(&vm.inst[gk]);', opcode)
        tick = function(vm, 'void AW_MwvmTick(float dt,const float player[3]){')
        self.assertIn('if(!(in->flags&AWI_GLOBAL))in->flags|=AWI_CELLCHANGED;', tick)
        self.assertNotIn('AWI_ACTIVE|AWI_CELLCHANGED', tick)
        # a carried item's run keeps its own rule (not a StartScript; MWSCRIPT-UNPLACED-ATTACH-62)
        pcadd = function(vm, 'int AW_MwvmPcAdd(uint32_t reference,int script,int slot){')
        self.assertIn('(none || !(vm.inst[k].flags&AWI_ACTIVE))?AWI_CELLCHANGED:0', pcadd)


if __name__ == '__main__':
    unittest.main()
