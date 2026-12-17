# SPDX-License-Identifier: GPL-3.0-only
"""A follow starts once its target is near and in sight eye to eye, as the original (FOLLOW-START-SIGHT-FROM-FEET-74).

An AIFollow becomes active only once its target is within the follow distance plus 384 original units and in sight
(OpenMW 0.53 apps/openmw/mwmechanics/aifollow.cpp execute 142-157, World::getLOS). That sight is a ray between the two
actors' eye levels: each actor's collision box centre plus 0.9 of its half height (apps/openmw/mwphysics/mtphysics.cpp
hasLineOfSight 754-772), against the world, the height map and doors. A person's box is 133 game units high with its
centre half way up (the "Bounding Box" of base_anim.nif: centre 66.5, half height 66.5), so the eye is 126.35 game units
(31.59 map units) over the feet; the engine's person box (world.qc aw_npc_floor: 0 to 33.25 map units over the
origin) and the player's (PutClientInServer: 16.625 either side of the origin) are that same box.

The ambient module tested from the follower's origin plus its view offset, which for a person is its soles (the origin
at the soles, no view offset), to the target's origin (the player's middle): a counter or a low step between them kept
the follow from starting, where the original starts it. Both ends are now at eye level (aw_ambient.c eye_level).

The behaviour runs natively through the real script host and ambient actor module (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py) with the engine's own boxes (the bench's `bodies`) and walls of a
given height (`wall ... TOP`), on a master written here. A follow's start is read from the saved packages (the AWPK
block: state 4 started, 3 not yet). AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the
change, the follows behind the low walls never start (state 3)."""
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
from test_follow_through_door import rows  # noqa: E402

FOLLOWER, LEADER = 910, 911
STARTED, WAITING = 4, 3     # the AWPK block's state of a follow: started (active), not started yet
# game units: the follower's soles and the player's feet on the ground (z 0), 400 apart along x; the player's origin is
# the middle of its box (66.5 over its feet); the walls stand half way, at x 1000, 800 long
FOLLOWER_AT = (800, 0, 0)
PLAYER_AT = (1200, 0, 66.5)
WALL = 'wall x 1000 -400 400'
EYE = 126.35                # the eye over the feet (OpenMW: 66.5 + 0.9 x 66.5), game units


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class FollowStartSightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-follow-sight-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('follower_test'), creature('leader_test'),
            cell_exterior(0, 0, [(FOLLOWER, 'follower_test', FOLLOWER_AT),
                                 (LEADER, 'leader_test', (PLAYER_AT[0], PLAYER_AT[1], 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def state(self, walls, target='player'):
        """The follower's follow state (STARTED or WAITING) 2 s after an AIFollow of TARGET ('player', or 'actor': an
        actor standing where the player would, the player far off), with WALLS between them; the bench's lines."""
        player = PLAYER_AT if target == 'player' else (1200, 1200, 66.5)
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 8192', 'bodies',
                'player %g %g %g' % player, 'actor %d follower_test creature %g %g %g' % ((FOLLOWER,) + FOLLOWER_AT)]
        if target != 'player':
            head.append('actor %d leader_test creature %g %g 0' % (LEADER, PLAYER_AT[0], PLAYER_AT[1]))
        steps = ['tick', *walls, 'follow %d %d' % (FOLLOWER, 0 if target == 'player' else LEADER), 'frames 20 0.1',
                 'pkgsave']
        scenario = self.work / ('%s-%d.txt' % (self._testMethodName, len(walls)))
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        self.assertTrue(any(l.startswith('set ') and ' follow %d ' % FOLLOWER in l and l.endswith(' ok 1')
                            for l in lines), [l for l in lines if l.startswith('set ')])
        block = bytes.fromhex(next(l.split() for l in reversed(lines) if l.startswith('pkgblock '))[3])
        kept = [r for r in rows(block) if r[0] == FOLLOWER]
        self.assertEqual(len(kept), 1, kept)
        return kept[0][1], lines

    def test_in_the_open_a_follow_starts(self):
        self.assertEqual(self.state([])[0], STARTED)

    def test_a_low_wall_between_the_feet_and_the_eyes_does_not_keep_a_follow_from_starting(self):
        # a counter 80 game units high (20 map units): over the follower's soles and the player's middle, under both
        # eyes; before, the line from the follower's soles to the player's middle met it and the follow never started
        self.assertEqual(self.state([WALL + ' 80'])[0], STARTED)

    def test_the_eye_is_the_box_middle_plus_nine_tenths_of_its_half_height(self):
        # just under the eyes (124 game units: 31 map units) the follow starts; just over them (128: 32) it does not;
        # 0.9 of the height (119.7 game units) would have taken the first for a wall in the way
        self.assertLess(124, EYE)
        self.assertGreater(128, EYE)
        self.assertEqual(self.state([WALL + ' 124'])[0], STARTED)
        self.assertEqual(self.state([WALL + ' 128'])[0], WAITING)

    def test_a_wall_over_the_eyes_still_keeps_a_follow_from_starting(self):
        self.assertEqual(self.state([WALL + ' 200'])[0], WAITING)
        self.assertEqual(self.state([WALL])[0], WAITING)          # endless in height

    def test_a_follow_of_an_actor_starts_over_a_low_wall_eye_to_eye(self):
        # the target is another person standing on the ground (its origin at its soles too): both ends at eye level
        self.assertEqual(self.state([WALL + ' 80'], target='actor')[0], STARTED)
        self.assertEqual(self.state([WALL], target='actor')[0], WAITING)


if __name__ == '__main__':
    unittest.main()
