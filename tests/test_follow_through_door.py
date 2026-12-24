# SPDX-License-Identifier: GPL-3.0-only
"""A follower carried through a load door keeps following the player in the next map (FOLLOWER-STANDS-AFTER-DOOR-74).

Huleeya, who follows the player from the Black Shalk Cornerclub to Jobasha's Rare Books in the main quest, went through
the door to the Foreign Quarter Lower Waistworks with the player, was spawned there with her script, and then stood
where she arrived: the quest stayed at its stage. Two things made her stand:

- Where she arrived. The script host (aw_mwhost.c followers) put a follower 40 units straight behind the player and
  tested the spot as a point, while the actor's body is set a tenth of a second later. A door's destination faces away
  from the door back, so the spot could lie past that door: in the Lower Waistworks the player arrived at 1408 1024
  and the follower was put at 1408 1064 (the console's lines), while the door back to the Black Shalk Cornerclub
  stands at 1392 1056 (the master; map units). It now stands where a person's body
  fits on a floor on the player's side of every wall and door, else on the player's own spot, where OpenMW 0.51 puts
  every follower (apps/openmw/mwworld/actionteleport.cpp teleport).
- Where it arrived next (FOLLOWER-ARRIVES-IN-PLAYER-WAY-74). That spot was behind the player, else beside, else ahead:
  in the Lower Waistworks the player arrives facing south into the wall of a corner alcove with the door back behind
  him, so behind was shut and Huleeya was put 40 units west (1368 1024), in the corridor that is the only way on and
  too narrow to pass her. A follower now stands with its box wholly behind the player's along the way he faces (straight
  behind first, nearer when farther is shut: 1408 1040 there), never beside or ahead; with no room behind it shares the
  player's spot as in OpenMW, one unit back of his middle, so every step of his ahead or aside walks out of it.
- Its package. A follow kept through a door or a saved game was started again as a new one (aw_ambient.c
  apply_saved_packages through AW_AmbientFollow), so it waited until the target was in reach and in sight again, seen
  from the actor's feet. OpenMW keeps the whole package: the door moves the same actor with its packages, and a
  save keeps the follow's active state (apps/openmw/mwmechanics/aifollow.cpp: execute's start condition, writeState
  and the constructor from the save). A follow that had started now goes on at once; one that never started still
  waits for its start.

The behaviour runs natively through the real script host and ambient actor module (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py, with its door, wall and floor) on a master written here.
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change, the follower behind the door
stands, and a started follow that is out of reach when its package starts again (after a door or a load) stands;
against the v0.0.74-dev9 engine the follower arrives beside the player, in the Lower Waistworks' corridor and where
behind is shut."""
import math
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
from test_mwscript import record, sub, cell_exterior  # noqa: E402
from test_follow_kind import creature, PACKAGE_BYTES  # noqa: E402

FOLLOWER = 900
NEAR = 48.0          # the bench's 'near': within 48 map units of the target
REACH = 134.0        # a follow's start: within 16 + the two hulls + 96 map units (aw_ambient.c follow_think, the bench's
                     # actors: 16 + 4 + 2 * 7 + 96 = 130), so 134 is out of its reach


def rows(block):
    """The saved packages of an AWPK block (version 4): (ref, travel, final, to, follow_ref, hours, place)."""
    size = PACKAGE_BYTES[block[4]]
    out = []
    for i in range(block[5]):
        p = block[6 + size * i:6 + size * (i + 1)]
        f = lambda at: struct.unpack('>f', p[at:at + 4])[0]  # noqa: E731
        out.append((f(0), p[4], p[5], (f(6), f(10), f(14)), f(18), f(22), struct.unpack('>i', p[26:30])[0]))
    return out


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class FollowThroughDoorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-follow-door-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('follower_test'),
            cell_exterior(0, 0, [(FOLLOWER, 'follower_test', (800, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, steps, player=1200, bodies=False):
        """The bench: an exterior, the player PLAYER game units along x, the follower at 800, then STEPS; its lines.
        BODIES: the player and the follower stand in the engine's own boxes (the bench's 'bodies')."""
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 8192', 'player %d 0 0' % player] + \
            (['bodies'] if bodies else []) + ['actor %d follower_test creature 800 0 0' % FOLLOWER, 'tick']
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    @staticmethod
    def after(lines, word):
        """The lines after the first line that starts with WORD."""
        at = next(i for i, l in enumerate(lines) if l.startswith(word + ' '))
        return lines[at + 1:]

    @staticmethod
    def events(lines, what, ref=FOLLOWER):
        return [l for l in lines if l.startswith(what + ' ') and l.split()[2] == str(ref)]

    @staticmethod
    def gap(lines, player):
        """The follower's distance at the end from the player's spot PLAYER (map units, in the plane)."""
        w = next(l.split() for l in lines if l.startswith('actor %d at ' % FOLLOWER))
        return math.hypot(float(w[3]) - player[0], float(w[4]) - player[1])

    @staticmethod
    def started_again(lines):
        return [l for l in lines if 'saved follow package of reference %d started again' % FOLLOWER in l]

    # the follower walks up to the player (100 map units away) and follows: its follow has started
    FOLLOWING = ['follow %d 0' % FOLLOWER, 'frames 40 0.1']

    def test_a_follower_through_a_door_with_the_door_behind_the_player_follows(self):
        # the next map: the player arrives facing -y (yaw 270) with the door back 25 map units behind, in the room's
        # wall along y = 100 game units, and the closed space of the doorway behind it (x from -80 to 80, y up to 400),
        # as the Lower Waistworks' door back to the Black Shalk Cornerclub stands behind the arrival; then the player
        # walks off along the wall
        lines = self.run_bench(self.FOLLOWING + ['wall y 100', 'wall x -80 100 400', 'wall x 80 100 400',
                                                 'wall y 400 -80 80', 'floor', 'door 0 0 0 270', 'frames 20 0.1',
                                                 'moveplayer -2000 0 0 10', 'frames 300 0.1'])
        self.assertIn('Followers: follower_test (ref %d), ' % FOLLOWER, ' '.join(lines))
        arrive = self.after(lines, 'door')
        self.assertTrue(any('Followers: follower_test (ref %d) arrived at ' % FOLLOWER in l for l in arrive), arrive[:20])
        # it follows the player in the new map (before: it stood where it arrived, behind the door)
        self.assertTrue(self.events(arrive, 'moved'), [l for l in arrive if not l.startswith('run ')][:40])
        self.assertTrue(self.events(arrive, 'near'), [l for l in arrive if not l.startswith('run ')][-40:])
        self.assertLess(self.gap(lines, (-500.0, 0.0)), NEAR, lines[-12:])
        # it arrived on the player's side of the door, straight behind the player, as far out as its body fits before
        # the door: 16 units (40, 32 and 24 reach into the wall); before FOLLOWER-ARRIVES-IN-PLAYER-WAY-74, 40 units out
        # beside him
        spot = self.events(arrive, 'arrive')[0].split()
        self.assertLessEqual(float(spot[5]) + 7.12, 25.0, spot)
        self.assertAlmostEqual(float(spot[4]), 0.0, delta=0.01, msg=spot)
        self.assertAlmostEqual(float(spot[5]), 16.0, delta=0.01, msg=spot)

    def behind(self, spot, player, half):
        """How far the follower's box at SPOT (its arrive line) stands behind the player's box at PLAYER (map units),
        the player facing south (yaw 270), so behind is north: the gap between the two boxes on that line, negative
        when they share some of it. HALF: the player's half depth (the bench's box 4, the engine's 7.12)."""
        return (float(spot[5]) - 7.12) - (player[1] + half)

    def test_a_follower_through_the_waistworks_door_arrives_behind_the_player_out_of_the_corridor(self):
        # the Foreign Quarter Lower Waistworks (map vqi007; the v0.0.74-dev9 room's own collision, map units): the
        # player arrives from the Black Shalk Cornerclub at 1408 1024 facing south (yaw 270), in a corner alcove whose
        # walls stand, for a person's box, at y 1054.43 (the door back, 1392 to 1424 at 1056, behind him), x 1430.57
        # (east) and y 1001.83 (south, ahead of him); the corridor to Jobasha's Rare Books, the only way on, runs west
        # from x 1376 between y 1005.17 and 1042.88, so a person's middle has a band of 23 units there (1012 to 1036)
        # and the player cannot pass someone standing in its middle. The bench's planes, in game units (map units x 4);
        # z 0 for the floor (the room's 3360).
        walls = ['wall y 4217.70 5504 5760', 'wall x 5722.28 3960 4240', 'wall y 4007.32 5504 5760',
                 'wall y 4171.52 4800 5504', 'wall y 4020.68 4800 5504']
        lines = self.run_bench(self.FOLLOWING + walls + ['floor', 'door 5632 4096 0 270', 'frames 20 0.1',
                                                         'moveplayer 5200 4096 0 4', 'frames 300 0.1'], bodies=True)
        arrive = self.after(lines, 'door')
        spot = self.events(arrive, 'arrive')[0].split()
        # behind him, out of the corridor (before: 1368 1024, 40 units west in the corridor, level with him)
        self.assertGreaterEqual(self.behind(spot, (1408.0, 1024.0), 7.12), 0.0, spot)
        self.assertGreaterEqual(float(spot[4]) - 7.32, 1376.0, spot)
        self.assertLessEqual(float(spot[5]) + 7.12, 1054.43, spot)   # on the player's side of the door
        self.assertEqual([float(spot[4]), float(spot[5])], [1408.0, 1040.0], spot)
        self.assertFalse([l for l in arrive if 'no room behind' in l], arrive[:20])
        # and it follows him along the corridor
        self.assertTrue(self.events(arrive, 'moved'), [l for l in arrive if not l.startswith('run ')][:40])
        self.assertLess(self.gap(lines, (1300.0, 1024.0)), NEAR, lines[-12:])

    def test_a_follower_with_no_room_behind_the_player_shares_his_spot_a_unit_back(self):
        # the door back 10 map units behind the player (a wall along y = 40 game units), the sides open: no spot behind
        # holds a person's box, so the follower takes the player's spot as in OpenMW, its middle one unit back of his
        # along the way he faces (before: 40 units beside him)
        lines = self.run_bench(self.FOLLOWING + ['wall y 40', 'floor', 'door 0 0 0 270', 'frames 20 0.1',
                                                 'moveplayer -2000 0 0 10', 'frames 300 0.1'])
        arrive = self.after(lines, 'door')
        spot = self.events(arrive, 'arrive')[0].split()
        self.assertAlmostEqual(float(spot[4]), 0.0, delta=0.01, msg=spot)
        self.assertAlmostEqual(float(spot[5]), 1.0, delta=0.01, msg=spot)
        self.assertTrue([l for l in arrive if "(the player's spot: no room behind)" in l], arrive[:20])
        # it follows the player out of it
        self.assertTrue(self.events(arrive, 'moved'), [l for l in arrive if not l.startswith('run ')][:40])
        self.assertLess(self.gap(lines, (-500.0, 0.0)), NEAR, lines[-12:])

    def test_a_started_follow_goes_on_through_a_door_with_the_player_out_of_its_reach(self):
        # the first scan after a door can wait up to 3 s for the new place's area tables (aw_ambient.c mode_now) while
        # the player walks on; the bench's scan runs at the next frame, so the player stands out of reach at once
        lines = self.run_bench(self.FOLLOWING + ['door 0 0 0 270', 'player 2400 0 0', 'frames 500 0.1'])
        # before: the follow waited for its start again, the player out of reach: it stood where it arrived
        self.assertLess(self.gap(lines, (600.0, 0.0)), NEAR, lines[-12:])
        self.assertEqual(len(self.started_again(lines)), 1, [l for l in lines if l.startswith('con ')])
        self.assertIn('(started before: it follows at once)', self.started_again(lines)[0])

    def test_a_started_follow_goes_on_after_a_saved_game_with_the_player_out_of_its_reach(self):
        # the player runs ahead (800 map units in a second) and saves while the follower is far behind, then loads
        lines = self.run_bench(self.FOLLOWING + ['moveplayer 3600 0 0 1', 'frames 10 0.1', 'pkgsave', 'pkgload',
                                                 'frames 500 0.1'])
        block = bytes.fromhex(next(l.split() for l in lines if l.startswith('pkgblock '))[3])
        kept = [r for r in rows(block) if r[0] == FOLLOWER]
        self.assertEqual([(r[1], r[4]) for r in kept], [(4, -1.0)], kept)   # a started follow of the player
        # before: the loaded follow waited for its start again, the player out of reach: it stood
        self.assertLess(self.gap(lines, (900.0, 0.0)), NEAR, lines[-12:])
        self.assertIn('(started before: it follows at once)', self.started_again(lines)[0])

    def test_a_follow_that_never_started_still_waits_for_its_start(self):
        # the follower 175 map units from the player: carried (within 200) but out of the follow's reach (134), so the
        # follow never starts before the door; it starts in the next map, where it arrives 40 units from the player
        lines = self.run_bench(['follow %d 0' % FOLLOWER, 'frames 20 0.1', 'door 0 0 0 270', 'frames 5 0.1',
                                'moveplayer -1200 0 0 4', 'frames 300 0.1'], player=1500)
        before = lines[:next(i for i, l in enumerate(lines) if l.startswith('door '))]
        self.assertFalse(self.events(before, 'moved'), before[-20:])
        again = self.started_again(lines)
        self.assertEqual(len(again), 1, [l for l in lines if l.startswith('con ')])
        self.assertIn('(not started yet: it starts with its target near and in sight)', again[0])
        self.assertLess(self.gap(lines, (-300.0, 0.0)), NEAR, lines[-12:])

    def test_a_follows_hours_and_final_point_come_through_a_door(self):
        # a follow for 2 game hours with a final point far off; half a game hour passes before the door
        lines = self.run_bench(['follow %d 0 2 -8000 0 0' % FOLLOWER, 'frames 600 0.1', 'door 0 0 0 270',
                                'frames 20 0.1', 'pkgsave'])
        block = bytes.fromhex(next(l.split() for l in reversed(lines) if l.startswith('pkgblock '))[3])
        (ref, travel, final, to, target, hours, place), = [r for r in rows(block) if r[0] == FOLLOWER]
        # the final point in the original's units (final 2, ESCORT-FOLLOW-QUESTS-IN-PLAY-74: the next map reads it in
        # its own; tests/test_follow_final_point.py)
        self.assertEqual((travel, final, target, place), (4, 2, -1.0, 0))
        self.assertEqual(to, (-8000.0, 0.0, 0.0))
        self.assertGreater(hours, 1.3)          # the hours left, not the whole duration again
        self.assertLess(hours, 1.7)

    def test_a_started_aifollowcell_goes_on_after_a_saved_game(self):
        # an AIFollowCell of the player kept started in a saved game (its final point counts only in room 7, a room
        # this map is not), loaded with the player 700 map units away: it follows at once and keeps its place
        def f32(v):
            return struct.pack('>f', v)
        row = f32(FOLLOWER) + bytes([4, 1]) + f32(10.0) + f32(20.0) + f32(0.0) + f32(-1.0) + f32(0.0) + \
            struct.pack('>i', 7) + bytes(9)
        block = b'AWPK\x04\x01' + row
        lines = self.run_bench(['pkgload ' + block.hex(), 'frames 500 0.1', 'pkgsave'], player=3600)
        self.assertIn('pkgload bytes %d ok 1' % len(block), ' '.join(lines))
        self.assertLess(self.gap(lines, (900.0, 0.0)), NEAR, lines[-12:])
        self.assertIn('(started before: it follows at once)', self.started_again(lines)[0])
        saved =bytes.fromhex(next(l.split() for l in reversed(lines) if l.startswith('pkgblock '))[3])
        (ref, travel, final, to, target, hours, place), = [r for r in rows(saved) if r[0] == FOLLOWER]
        self.assertEqual((travel, final, to, target, place), (4, 1, (10.0, 20.0, 0.0), -1.0, 7))


if __name__ == '__main__':
    unittest.main()
