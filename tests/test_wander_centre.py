# SPDX-License-Identifier: GPL-3.0-only
"""A script's Wander is centred where the actor stands when it starts, not at its spawn
(AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74).

Four places are kept apart: the spawn (where the compiled routes are added), where the actor stands, a travel's target
and the wander's centre. OpenMW 0.51 centres a Wander on the actor's position when the package first runs
(apps/openmw/mwmechanics/aiwander.cpp: mInitialActorPosition, stored once in reactionTimeActions; the allowed
positions and the random spots are around it) and keeps that centre in the saved game (writeState: POS_; the AiWander
constructor from the save). Here a script's Wander was centred on the spawn: an actor that a travel, an escort, a follow
or a position change had taken elsewhere walked back toward its spawn when its script gave it a Wander, and the package
was not saved at all.

The behaviour runs natively through the real script interpreter, script host and ambient actor AI (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py) on a master written here: an actor whose script gives it a Wander
once its travel has ended (the shape of the game's scripts that do so). AMIWIND_RUNTIME_SOURCE selects another engine
tree: against the engine before the change the actor walks back toward its spawn, and a loaded game has no Wander."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import routine_bench as rb  # noqa: E402
from test_mwscript import record, sub, scpt, cell_exterior  # noqa: E402

WALKER = 910
AWAY = 3000             # game units east of the spawn the travel takes it
DISTANCE = 256          # the Wander's distance
# a travel's end, then a Wander from the script (no idles: it walks at every choice); ARMED holds the script back
SCRIPT = '''Begin WanderCentreTest
short armed
short wandering
if ( MenuMode == 1 )
    return
endif
if ( armed == 0 )
    return
endif
if ( wandering == 1 )
    return
endif
if ( GetCurrentAiPackage == 1 )
    if ( GetAIPackageDone == 1 )
        set wandering to 1
        AiWander %d 0 0 0 0 0 0 0 0
    endif
endif
End''' % DISTANCE
LOCALS = {'armed': 0, 'wandering': 1}
# the farthest a wanderer goes from its centre: its distance, the arrival tolerance (64) and a step's slack
NEAR = DISTANCE + 64 + 48


def creature(name, script=None):
    subs = [sub('NAME', name),
            sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)),
            sub('FLAG', struct.pack('<I', 0x48))]
    if script:
        subs.append(sub('SCRI', script))
    return record('CREA', *subs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class WanderCentreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-wander-centre-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), scpt('WanderCentreTest', SCRIPT),
            creature('walker_test', 'WanderCentreTest'),
            cell_exterior(0, 0, [(WALKER, 'walker_test', (0, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.script = cls.game.prog.scripts.index['wandercentretest']
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, steps, actors=()):
        """The bench on a scenario: the map, the player between the spawn and the travel's end, the actor at its spawn
        (and ACTORS, more bench actor lines), then STEPS; its lines."""
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 8192', 'player %d 600 0' % (AWAY // 2),
                'actor %d walker_test creature 0 0 0' % WALKER, *actors, 'tick',
                'watch %d %d' % (self.script, WALKER)]
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    def arm(self):
        return 'local %d %d %d 1' % (WALKER, self.script, LOCALS['armed'])

    @staticmethod
    def packages(lines):
        return [(int(w[4]), int(w[6])) for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(WALKER)]

    @staticmethod
    def spanout(lines):
        """(the farthest from the span's point, where it is from there now, from its spawn), game units."""
        w = next(l.split() for l in reversed(lines) if l.startswith('spanout '))
        return float(w[4]), float(w[6]), float(w[8])

    @staticmethod
    def spans(lines):
        return [l for l in lines if l.startswith(('span ', 'spanout ', 'pkg ', 'call '))][-12:]

    TRAVEL = ['travel %d %d 0 0' % (WALKER, AWAY), 'frames 450 0.1']

    def test_the_travel_ends_away_from_the_spawn(self):
        # the setting the others rely on: the travel ends at its target, far from the spawn
        lines = self.run_bench(self.TRAVEL + ['span %d' % WALKER, 'spanout %d' % WALKER])
        self.assertEqual(self.packages(lines)[-1], (1, 1), lines[-40:])
        self.assertGreater(self.spanout(lines)[2], AWAY - 100, self.spans(lines))

    def test_the_scripts_wander_stays_where_the_travel_ended(self):
        # the script sees its travel's end and starts a Wander there: it wanders around that spot (before: it walked
        # back toward its spawn, 3000 units off)
        lines = self.run_bench(self.TRAVEL + ['span %d' % WALKER, self.arm(), 'frames 900 0.1', 'spanout %d' % WALKER])
        self.assertTrue(any(l.startswith('call ') and l.split()[2] == 'wander' for l in lines), lines[-40:])
        self.assertEqual(self.packages(lines)[-1], (0, 0), lines[-40:])
        far, now, spawn = self.spanout(lines)
        self.assertGreater(far, 32, self.spans(lines))          # it does wander
        self.assertLessEqual(far, NEAR, self.spans(lines))      # around where it stood
        self.assertGreater(spawn, AWAY - NEAR, self.spans(lines))

    def test_a_saved_game_keeps_the_wander_and_its_centre(self):
        # the Wander is saved with its centre (state 6 of the AWPK block, version 4) and wanders there after a load
        lines = self.run_bench(self.TRAVEL + [self.arm(), 'frames 50 0.1', 'pkgsave', 'pkgload', 'frames 20 0.1',
                                              'span %d' % WALKER, 'frames 900 0.1', 'spanout %d' % WALKER])
        block = bytes.fromhex(next(l.split() for l in lines if l.startswith('pkgblock '))[3])
        self.assertEqual(block[:5], b'AWPK\x04', block[:6])
        rows = [block[6 + 39 * i:6 + 39 * (i + 1)] for i in range(block[5])]
        wander = [r for r in rows if r[4] == 6]
        self.assertEqual(len(wander), 1, rows)
        centre_x = struct.unpack('>f', wander[0][6:10])[0] * 4          # map units to game units
        self.assertGreater(centre_x, AWAY - 100, wander[0].hex())
        self.assertEqual(struct.unpack('>f', wander[0][18:22])[0], DISTANCE)
        self.assertTrue(any('saved wander package of reference %d started again' % WALKER in l for l in lines),
                        [l for l in lines if l.startswith('con ')])
        self.assertEqual(self.packages(lines)[-1], (0, 0), lines[-40:])
        far, now, spawn = self.spanout(lines)
        self.assertGreater(far, 32, self.spans(lines))
        self.assertLessEqual(far, 2 * NEAR, self.spans(lines))  # the span starts within its distance of the centre
        self.assertGreater(spawn, AWAY - 2 * NEAR, self.spans(lines))

    @staticmethod
    def blocks(lines):
        """Every pkgsave's block: [(reference, kind), ...] in its order, with the block's bytes."""
        out = []
        for w in (l.split() for l in lines if l.startswith('pkgblock ')):
            block = bytes.fromhex(w[3]) if len(w) > 3 else b''
            rows = [block[6 + 39 * i:6 + 39 * (i + 1)] for i in range(block[5] if len(block) > 5 else 0)]
            out.append(([(round(struct.unpack('>f', r[:4])[0]), r[4]) for r in rows], block))
        return out

    @staticmethod
    def actors_at(refs):
        return ['actor %d walker_test creature %d %d 0' % (r, -2000 + 200 * (i % 10), 400 + 200 * (i // 10))
                for i, r in enumerate(refs)]

    def test_a_save_keeps_every_wander_the_window_holds(self):
        # SAVE-PACKAGES-LOAD-READS-64-75: a load reads as many packages as the block holds (255); before, it read 64 and
        # the save left the scripts' Wanders past them out: here the travel and all 70 Wanders are kept and load
        many = [WALKER + 1 + i for i in range(70)]
        lines = self.run_bench(['wander %d 128' % r for r in many] + ['travel %d %d 0 0' % (WALKER, AWAY),
                                                                         'frames 5 0.1', 'pkgsave', 'pkgload',
                                                                         'frames 20 0.1'], self.actors_at(many))
        rows, block = self.blocks(lines)[0]
        self.assertEqual(len(rows), 71, block[:6])
        self.assertEqual([k for _, k in rows].count(1), 1, rows)          # the travel
        self.assertEqual([k for _, k in rows].count(6), 70, rows)         # every Wander
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))
        self.assertIn((1, 0), self.packages(lines), lines[-40:])

    def test_a_load_takes_back_more_than_64_travel_follow_and_escort_packages(self):
        # SAVE-PACKAGES-LOAD-READS-64-75: 100 actors with a travel, a follow of the player or an escort of the player, a
        # save, its load and a save again: the same 100 packages (before: the load refused the block of more than 64,
        # ok 0, and the actors kept none). A travel that arrived or a follow that started is the same package.
        many = [WALKER + 1 + i for i in range(100)]
        steps = []
        for i, r in enumerate(many):
            steps.append('travel %d %d 0 0' % (r, AWAY) if i % 3 == 0 else
                         'follow %d 0' % r if i % 3 == 1 else 'escort %d 0 %d 400 0' % (r, AWAY))
        lines = self.run_bench(steps + ['frames 5 0.1', 'pkgsave', 'pkgload', 'frames 25 0.1', 'pkgsave'],
                               self.actors_at(many))
        (first, block), (again, _) = self.blocks(lines)[:2]
        group = {1: 1, 2: 1, 3: 3, 4: 3, 5: 5, 6: 6}
        self.assertEqual(len(first), 100, block[:6])
        self.assertEqual(sorted({r for r, _ in first}), many)
        self.assertNotIn(6, [k for _, k in first])
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))
        self.assertEqual(sorted((r, group[k]) for r, k in again), sorted((r, group[k]) for r, k in first))

    def test_past_the_limit_the_waiting_packages_are_left_out_named_and_the_windows_kept(self):
        # SAVE-PACKAGES-LOAD-READS-64-75: a load of 255 packages whose actors are not here (they wait), then 10 actors
        # here given a travel: the save writes the window's 10 first and 245 of the waiting ones, and names the 10 it
        # leaves out; the block loads whole. Before: the load refused the 255 (ok 0).
        def f32(v):
            return struct.pack('>f', v)
        waiting = list(range(20000, 20255))
        rows = b''.join(f32(r) + bytes([1, 0]) + f32(250.0) + f32(0.0) + f32(0.0) + f32(0.0) + f32(0.0) +
                        struct.pack('>i', 0) + bytes([0]) + bytes(8) for r in waiting)
        loaded = b'AWPK\x04' + bytes([len(waiting)]) + rows
        here = [WALKER + 1 + i for i in range(10)]
        lines = self.run_bench(['pkgload ' + loaded.hex()] + ['travel %d %d 0 0' % (r, AWAY) for r in here] +
                               ['frames 15 0.1', 'pkgsave', 'pkgload', 'frames 5 0.1'], self.actors_at(here))
        self.assertIn('pkgload bytes %d ok 1' % len(loaded), ' '.join(lines))
        saved, block = self.blocks(lines)[0]
        self.assertEqual(len(saved), 255, block[:6])
        self.assertEqual(sorted(r for r, _ in saved[:10]), here)               # the window's first, all of them
        self.assertEqual(len({r for r, _ in saved} & set(waiting)), 245)
        left = [l for l in lines if 'left out of the save, waiting for its actor; the save keeps at most 255' in l]
        self.assertEqual(len(left), 10, left)
        self.assertTrue(all('Saved AI packages: the travel package of reference 2' in l for l in left), left)
        self.assertTrue(any('Saved AI packages: 255 written, 10 left out (the save keeps at most 255)' in l
                            for l in lines), [l for l in lines if 'AI packages' in l][-3:])
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))

    def test_an_older_saved_block_still_loads(self):
        # a version 3 block (31 bytes a package, no Wander): its travel is read as before
        def f32(v):
            return struct.pack('>f', v)
        row = f32(WALKER) + bytes([1, 1]) + f32(AWAY * 0.25) + f32(0.0) + f32(0.0) + f32(0.0) + f32(0.0) + \
            struct.pack('>i', 0) + bytes([0])
        block = b'AWPK\x03\x01' + row
        lines = self.run_bench(['pkgload ' + block.hex(), 'frames 30 0.1'])
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))
        self.assertIn((1, 0), self.packages(lines), lines[-40:])


if __name__ == '__main__':
    unittest.main()
