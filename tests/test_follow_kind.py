# SPDX-License-Identifier: GPL-3.0-only
"""An ended follow or escort reads as itself, and a follow waits for a target that is not here
(FOLLOW-DONE-READS-AS-TRAVEL-74).

Fourteen followers of the base game end their walk in a script branch that asks GetAIPackageDone inside
GetCurrentAIPackage == 3 (Follow). The ambient module marked an ended follow or escort as a finished travel, so the
script read package 1 with its done and never entered its branch: Hides-His-Foot reached Sterdecan's farm and stood, his
quest at its stage. In OpenMW 0.51 the running package's type is recorded before it runs (apps/openmw/mwmechanics/
aisequence.cpp execute, mLastAiPackage, read by apps/openmw/mwscript/aiextensions.cpp OpGetCurrentAIPackage) and its
done set when it returns true (mDone); an AiFollow whose target is not here returns false and waits
(apps/openmw/mwmechanics/aifollow.cpp execute), while here the follow ended, so a script would take it for finished.

The behaviour runs natively through the real script interpreter, script host and ambient actor AI (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py) on a master written here: an actor whose script nests the done
inside the follow test. AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the
ended follow reads 1, the script never sees its end, a freed target ends the follow, and a loaded game reads the ended
follow as a travel."""
import os
import re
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

FOLLOWER, LEADER = 900, 901
# the shape of the fourteen: the done nested inside the follow test, a wander started once it is seen; ARMED lets a test
# hold the script's reads back (a saved game made between the follow's end and the script's next run)
SCRIPT = '''Begin FollowKindTest
short armed
short following
short ended
short lastkind
short lastdone
if ( MenuMode == 1 )
    return
endif
if ( armed == 0 )
    return
endif
if ( ended == 1 )
    return
endif
set lastkind to GetCurrentAiPackage
set lastdone to GetAIPackageDone
if ( GetCurrentAiPackage == 3 )
    set following to 1
    if ( GetAIPackageDone == 1 )
        set ended to 1
        set following to 0
        AiWander 0 0 0 0 0 0 0 0 0
    endif
endif
End'''
LOCALS = {'armed': 0, 'following': 1, 'ended': 2, 'lastkind': 3, 'lastdone': 4}
PACKAGE_BYTES = {1: 26, 2: 30, 3: 31, 4: 39}    # the AWPK block's bytes a package, by version (aw_ambient.c)


def creature(name, script=None):
    subs = [sub('NAME', name),
            sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)),
            sub('FLAG', struct.pack('<I', 0x48))]
    if script:
        subs.append(sub('SCRI', script))
    return record('CREA', *subs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class FollowKindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-follow-kind-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), scpt('FollowKindTest', SCRIPT),
            creature('follower_test', 'FollowKindTest'), creature('leader_test'),
            cell_exterior(0, 0, [(FOLLOWER, 'follower_test', (800, 0, 0)), (LEADER, 'leader_test', (400, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.script = cls.game.prog.scripts.index['followkindtest']
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, steps):
        """The bench on a scenario: the map, the player beside the follower, both actors, then STEPS; its lines."""
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 4096', 'player 1200 0 0',
                'actor %d follower_test creature 800 0 0' % FOLLOWER, 'actor %d leader_test creature 400 0 0' % LEADER,
                'tick', 'watch %d %d' % (self.script, FOLLOWER)]
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    def arm(self):
        return 'local %d %d %d 1' % (FOLLOWER, self.script, LOCALS['armed'])

    @staticmethod
    def packages(lines, ref=FOLLOWER):
        """The (kind, done) pairs the follower's package went through, in order."""
        return [(int(w[4]), int(w[6])) for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(ref)]

    @staticmethod
    def local(lines, slot):
        """The follower's script local SLOT at its last report (the bench's local lines: the cells after the state)."""
        rows = [l.split() for l in lines if l.startswith('local ') and l.split()[3] == str(FOLLOWER)]
        return int(rows[-1][6 + slot]) if rows else None

    @staticmethod
    def calls(lines, what):
        return [l for l in lines if l.startswith('call ') and l.split()[2] == what]

    # the follow ends near its final point, a step short of the player (the player in sight, 100 map units away)
    END_NEAR = 'follow %d 0 0 1100 0 0' % FOLLOWER

    def test_an_ended_follow_reads_as_a_follow_and_its_script_sees_the_end(self):
        lines = self.run_bench([self.arm(), self.END_NEAR, 'frames 60 0.1'])
        kinds = self.packages(lines)
        # following (3, not done), then ended: still 3, now done (before: 1 with done, a finished travel's reading)
        self.assertIn((3, 0), kinds, lines[-60:])
        self.assertIn((3, 1), kinds, lines[-60:])
        self.assertNotIn((1, 1), kinds[:kinds.index((3, 1)) + 1] if (3, 1) in kinds else kinds, lines[-60:])
        # the script's branch nested in the follow test ran: ended, following back to 0, the wander started there
        self.assertEqual(self.local(lines, LOCALS['ended']), 1, lines[-60:])
        self.assertEqual(self.local(lines, LOCALS['following']), 0, lines[-60:])
        self.assertTrue(self.calls(lines, 'wander'), lines[-60:])
        # the wander is the next package: the ended follow's reading is gone with it
        self.assertEqual(kinds[-1], (0, 0), lines[-60:])

    def test_an_ended_escort_reads_as_an_escort_and_a_travel_still_as_a_travel(self):
        lines = self.run_bench(['escort %d 0 1000 0 0' % FOLLOWER, 'frames 60 0.1'])
        kinds = self.packages(lines)
        self.assertIn((2, 0), kinds, lines[-60:])
        self.assertEqual(kinds[-1], (2, 1), lines[-60:])
        lines = self.run_bench(['travel %d 1000 0 0' % FOLLOWER, 'frames 120 0.1'])
        kinds = self.packages(lines)
        self.assertIn((1, 0), kinds, lines[-60:])
        self.assertEqual(kinds[-1], (1, 1), lines[-60:])

    def test_a_follow_waits_for_a_target_that_is_gone(self):
        # the follower follows the other actor for six game minutes; that actor's edict is freed: no end, no done, and
        # the duration does not run out while it waits (before: the follow ended at once, done 1)
        lines = self.run_bench([self.arm(), 'follow %d %d 0.1' % (FOLLOWER, LEADER), 'frames 20 0.1',
                                'free %d' % LEADER, 'frames 600 0.1'])
        kinds = self.packages(lines)
        self.assertIn((3, 0), kinds, lines[-60:])
        self.assertEqual(kinds[-1], (3, 0), lines[-60:])
        self.assertTrue(all(done == 0 for _, done in kinds), lines[-60:])
        self.assertEqual(self.local(lines, LOCALS['ended']), 0, lines[-60:])
        self.assertEqual(self.local(lines, LOCALS['following']), 1, lines[-60:])

    def test_a_follow_waits_for_a_disabled_target(self):
        lines = self.run_bench([self.arm(), 'follow %d %d' % (FOLLOWER, LEADER), 'frames 20 0.1',
                                'console "leader_test"->Disable', 'frames 200 0.1'])
        kinds = self.packages(lines)
        self.assertEqual(kinds[-1], (3, 0), lines[-60:])
        self.assertEqual(self.local(lines, LOCALS['ended']), 0, lines[-60:])

    def test_a_game_saved_between_the_end_and_the_scripts_read_keeps_the_follow(self):
        # the follow ends while the script holds its reads; the game is saved and loaded; then the script reads
        lines = self.run_bench([self.END_NEAR, 'frames 60 0.1', 'pkgsave', 'pkgload', 'frames 20 0.1', self.arm(),
                                'frames 40 0.1'])
        block = next(l.split() for l in lines if l.startswith('pkgblock '))
        self.assertTrue(block[3].startswith('4157504b'), block)            # "AWPK"
        self.assertIn(int(block[3][8:10], 16), PACKAGE_BYTES, block)       # a version that keeps the ended kind
        self.assertGreaterEqual(int(block[3][8:10], 16), 3, block)
        after = [l for l in lines if l.startswith('pkg ') and l.split()[2] == str(FOLLOWER)]
        kinds = self.packages(lines)
        self.assertEqual(kinds[-1], (0, 0), after)                     # the script's wander, after it saw the end
        self.assertEqual(self.local(lines, LOCALS['ended']), 1, lines[-60:])
        self.assertTrue(any('saved ended package of reference %d started again' % FOLLOWER in l for l in lines),
                        [l for l in lines if l.startswith('con ')])

    def test_an_older_saved_game_reads_an_ended_package_as_a_finished_travel(self):
        lines = self.run_bench([self.END_NEAR, 'frames 60 0.1', 'pkgsave'])
        block = bytes.fromhex(next(l.split() for l in lines if l.startswith('pkgblock '))[3])
        n, size = block[5], PACKAGE_BYTES[block[4]]
        rows = [block[6 + size * i:6 + size * i + 30] for i in range(n)]
        old = b'AWPK\x02' + bytes([n]) + b''.join(rows)              # version 2: 30 bytes a package, no ended kind
        lines = self.run_bench([self.END_NEAR, 'frames 60 0.1', 'pkgload ' + old.hex(), 'frames 30 0.1'])
        self.assertIn('pkgload bytes %d ok 1' % len(old), ' '.join(lines))
        self.assertEqual(self.packages(lines)[-1], (1, 1), lines[-60:])

    def test_a_saved_package_that_cannot_start_again_leaves_its_line(self):
        # a saved travel to a point far beyond the travel's range (aw_ambient.c AW_AmbientTravelInRange): refused at its
        # re-application, and its line names the kind and the reference before the entry goes
        def f32(v):
            return struct.pack('>f', v)
        row = f32(FOLLOWER) + bytes([1, 1]) + f32(30000.0) + f32(0.0) + f32(0.0) + f32(0.0) + f32(0.0) + \
            struct.pack('>i', 0) + bytes([0])
        block = b'AWPK\x03\x01' + row
        lines = self.run_bench(['pkgload ' + block.hex(), 'frames 30 0.1'])
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))
        refused = [l for l in lines if 'saved travel package of reference %d refused' % FOLLOWER in l]
        self.assertEqual(len(refused), 1, [l for l in lines if l.startswith('con ')])


if __name__ == '__main__':
    unittest.main()
