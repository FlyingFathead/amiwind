# SPDX-License-Identifier: GPL-3.0-only
"""A Paralyze holds a walker that is in no fight where it stands (ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76).

Before v0.0.76 only a fighter was held (aw_combat.c paralysis_holds, MAGIC-PARALYZE-DOES-NOT-HOLD-72): a character or a
creature under a Paralyze that was in no fight went on walking its wander, its travel or its follow, so a Paralyze cast,
read from a scroll or struck on it seemed to do nothing until a fight started. OpenMW 0.53 (read, not copied):
creaturestats.cpp 207 isParalyzed (the magnitude above 0); npc.cpp 869 and creature.cpp 497 getMaxSpeed 0; actors.cpp
1719-1720 skipAnim and character.cpp 2455 and 2488-2490: its animation is not advanced and its movement is dropped,
whatever package it runs. When the effect ends it walks again.

The behaviour runs natively through the real script interpreter, script host and ambient actor AI (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py) on a master written here: a creature that wanders, travels and
follows the player. The bench's `paralyse REF MAGNITUDE` puts a Paralyze in the effect pool, as a cast, a scroll or a
strike lands it (aw_effects.c is not linked there). What is checked: the creature's place (not one step held), its
package (never ended by the hold), its aw_moving field (1 while held, so the game code steps no standing pose) and its
trace lines; the frames themselves are not stepped in the bench (the animation module is a stub there).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the paralysed creature goes
on walking in every case."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import routine_bench as rb  # noqa: E402
from test_mwscript import record, sub, cell_exterior  # noqa: E402
from test_follow_kind import creature  # noqa: E402

WALKER = 910
HELD = 300          # frames of 0.1 s held (30 s): a wander, a travel and a follow each step many times in that span


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class AmbientParalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-ambient-paralysis-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('walker_test'),
            cell_exterior(0, 0, [(WALKER, 'walker_test', (800, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, steps):
        """The bench on a scenario: the map, the player near the creature, the creature traced, then STEPS; its lines."""
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 4096', 'player 1200 0 0',
                'actor %d walker_test creature 800 0 0' % WALKER, 'tick', 'ambient trace %d' % WALKER]
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    @staticmethod
    def spans(lines):
        """The farthest the creature went (game units) in each span, in order (the bench's spanout lines)."""
        return [float(w[4]) for w in (l.split() for l in lines) if w[0] == 'spanout' and w[2] == str(WALKER)]

    @staticmethod
    def poses(lines):
        """(frame, aw_moving, x, y) at each pose line, in order."""
        return [(float(w[4]), float(w[6]), float(w[8]), float(w[9])) for w in (l.split() for l in lines)
                if w[0] == 'pose' and w[2] == str(WALKER)]

    @staticmethod
    def packages(lines):
        return [(int(w[4]), int(w[6])) for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(WALKER)]

    def held_then_free(self, start, before=100, after=HELD):
        """START the package, BEFORE frames of it, then held for HELD frames, then free for AFTER frames: the lines."""
        w = WALKER
        return self.run_bench(start + ['frames %d 0.1' % before, 'span %d' % w, 'frames 20 0.1', 'spanout %d' % w,
                                       'paralyse %d 10' % w, 'frames 1 0.1', 'pose %d' % w, 'span %d' % w,
                                       'frames %d 0.1' % HELD, 'spanout %d' % w, 'pose %d' % w,
                                       'paralyse %d 0' % w, 'span %d' % w, 'frames %d 0.1' % after,
                                       'spanout %d' % w, 'pose %d' % w])

    def check_held(self, lines):
        moving, held, free = self.spans(lines)
        self.assertGreater(moving, 8, lines[-60:])          # it walked before (the control)
        self.assertEqual(held, 0.0, lines[-60:])             # not one step while the Paralyze is on it
        self.assertGreater(free, 8, lines[-60:])             # it walks again once it ends
        first, last, _ = self.poses(lines)
        self.assertEqual(first, last, lines[-60:])          # the same place (and frame) at the hold's start and end
        self.assertEqual(first[1], 1.0, lines[-60:])         # its standing pose held too (the game code steps none)
        self.check_trace(lines)

    def check_trace(self, lines):
        # the traced actor's package lines name the hold once at its start and once at its end
        traced = [l for l in lines if l.startswith('con ') and ('held: paralysed' in l or 'the Paralyze ended' in l)]
        self.assertEqual(len([l for l in traced if 'held: paralysed' in l]), 1, traced)
        self.assertEqual(len([l for l in traced if 'the Paralyze ended' in l]), 1, traced)

    def test_a_paralysed_wanderer_stands_and_wanders_again(self):
        # a wander's walks start by its reaction roll (the first here after about 40 s): the span of 90 s held is
        # compared with the same 90 s of the same wander unheld (the control), then 90 s after the Paralyze ended
        w, span = WALKER, 900
        control = self.run_bench(['wander %d 512' % w, 'frames 10 0.1', 'span %d' % w, 'frames %d 0.1' % span,
                                  'spanout %d' % w])
        self.assertGreater(self.spans(control)[0], 8, control[-60:])
        lines = self.run_bench(['wander %d 512' % w, 'frames 10 0.1', 'paralyse %d 10' % w, 'frames 1 0.1',
                                'pose %d' % w, 'span %d' % w, 'frames %d 0.1' % span, 'spanout %d' % w, 'pose %d' % w,
                                'paralyse %d 0' % w, 'span %d' % w, 'frames %d 0.1' % span, 'spanout %d' % w,
                                'pose %d' % w])
        held, free = self.spans(lines)
        self.assertEqual(held, 0.0, lines[-60:])             # not one step while the Paralyze is on it
        self.assertGreater(free, 8, lines[-60:])             # it wanders again once it ends
        first, last, _ = self.poses(lines)
        self.assertEqual(first, last, lines[-60:])           # the same place (and frame) at the hold's start and end
        self.assertEqual(first[1], 1.0, lines[-60:])         # its standing pose held too (the game code steps none)
        self.check_trace(lines)
        self.assertEqual(self.packages(lines)[-1], (0, 0), lines[-60:])   # still its wander, never ended

    def test_a_paralysed_traveller_waits_and_arrives_after(self):
        # a travel 1800 game units east: about a minute's walk, so it is under way when the Paralyze lands
        lines = self.held_then_free(['travel %d 2600 0 0' % WALKER], before=50, after=1200)
        self.check_held(lines)
        kinds = self.packages(lines)
        self.assertIn((1, 0), kinds, lines[-60:])
        self.assertEqual(kinds[-1], (1, 1), lines[-60:])                  # it arrives once free, not before
        done = next(int(l.split()[1]) for l in lines if l.startswith('pkg ') and l.split()[6] == '1')
        released = next(int(l.split()[1]) for l in lines if l.startswith('set ') and ' paralyse %d 0.0' % WALKER in l)
        self.assertGreater(done, released, lines[-60:])

    def test_a_paralysed_follower_stays_behind_and_catches_up_after(self):
        # it follows the player; the player walks 1200 game units on while it is held: it stays, then comes up
        w = WALKER
        lines = self.run_bench(['follow %d 0' % w, 'frames 40 0.1', 'paralyse %d 10' % w, 'frames 1 0.1',
                                'span %d' % w, 'moveplayer 2400 0 0 10', 'frames %d 0.1' % HELD, 'spanout %d' % w,
                                'paralyse %d 0' % w, 'span %d' % w, 'frames 300 0.1', 'spanout %d' % w, 'pose %d' % w])
        held, free = self.spans(lines)
        self.assertEqual(held, 0.0, lines[-60:])
        self.assertGreater(free, 600, lines[-60:])           # it came most of the way to the player after
        self.assertIn((3, 0), self.packages(lines), lines[-60:])
        self.assertTrue(all(done == 0 for _, done in self.packages(lines)), lines[-60:])
        self.check_trace(lines)


if __name__ == '__main__':
    unittest.main()
