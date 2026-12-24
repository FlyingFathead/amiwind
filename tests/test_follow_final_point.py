# SPDX-License-Identifier: GPL-3.0-only
"""An AIFollow's final point, through rooms, doors, area maps and a saved game, and the followers of a follower
(ESCORT-FOLLOW-QUESTS-IN-PLAY-74).

A dialogue answer or a script gives AIFollow a final point in the original's units: "AIFollow Player 0 X Y Z". OpenMW
0.51 ends such a follow (no cell named) when the actor comes within its follow distance of the point, and only with the
actor in an exterior cell (apps/openmw/mwmechanics/aifollow.cpp execute, 174-190). The quests that use it start the
follow inside a room and end outside: Dandsa out of Abernanit (IL_Damsel), Ragash gra-Shuzgub out of Arvs-Drelen
(IL_RescueRagash), Tenyeminwe out of Dirty Muriel's (MG_EscortScholar1) and Nartise Arobar out of the Tel Naga Great
Hall (HR_ArobarKidnap) have scripts that wait for that end (GetAIPackageDone) to move the journal on; Malexa out of the
Ashalmawia shrine (MV_CultistVictim) stops following there.

Before, the script host converted the point into the units of the map the call ran in (a room's: game units / 4 plus its
shift) and the ambient module kept it so, through a door and into a saved game, and read it in the next map's units: an
area map's are game units / 4 less its own origin, so the point named another spot, the follow never ended at it, and the
quest stood at its stage. Inside the room the follow also ended at the point, which OpenMW never does there. Now the
point is kept in the original's units while the follower is in a room and whenever its package is carried (a door, an
area map's load, a save), and read in the units of the exterior it is in.

A follower's own followers come through a door with it (OpenMW actors.cpp getActorsFollowing, 2222: the player's
followers and theirs, each weighed against the player as actionteleport.cpp getFollowers does): before, only the
player's own followers came, and a follower of one stayed behind.

An AIEscort (no cell named) walks on with the player across an area map's border: a region map's load is the player
walking on in the open world, where the original moves an actor into the next cell with its packages
(mwworld/worldimp.cpp moveObject); an escort goes through no door (aiescort.hpp), and a region map's load is none.
Before, it stayed in the old area map as at a door, and its destination was kept in that map's units; now it comes by
the follower's rules (in reach, no fight with the player) with its destination in the original's units, also in a save.

The behaviour runs natively through the real script host and ambient actor module (the routine bench,
tests/aga_routine_bench.c and tests/routine_bench.py, its doors between rooms and area maps of their own origins) on a
master written here; the follow is given as the script host gives AIFollow, its point converted into the map's units. AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change, the
follow out of the room and the one across area maps never end at their point, the one inside the room ends there, the
saved point is in the map's units, the follower's follower stays behind, and the escort stays in the old area map."""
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
from test_mwscript import record, sub, cell_exterior, cell_interior  # noqa: E402
from test_follow_kind import creature, PACKAGE_BYTES  # noqa: E402

FOLLOWER = 900
GUAR = 901
ROOM = 'Escort Test Room'
POINT = (-4000.0, 0.0, 0.0)      # the follow's final point (game units)
ORIGIN = 300.0                   # the next area map's shift along x (map units: its origin, negated)
NEAR = 48.0                      # the bench's 'near': within 48 map units of the target


def follow(point):
    """The bench's follow of the player by the follower with no duration and the final point POINT (game units),
    converted into the map's units as the script host's AIFollow converts it (aw_mwhost.c: an exterior's own frame, a
    room's quarter scale plus its shift)."""
    return 'follow %d 0 0 %g %g %g' % (FOLLOWER, point[0], point[1], point[2])


FOLLOW_TO_POINT = follow(POINT)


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
class FollowFinalPointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-follow-point-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('follower_test'), creature('packguar_test'),
            cell_interior(ROOM, [(FOLLOWER, 'follower_test', (400, 0, 0))]),
            cell_exterior(0, 0, [(GUAR, 'packguar_test', (800, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.room = cls.game.data.interior_numbers[ROOM.casefold()]
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, head, steps):
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(['data %s' % (self.work / 'data')] + head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    def in_room(self, steps):
        return self.run_bench(['map room %d %s' % (self.room, ROOM.replace(' ', '|')), 'player 0 0 0',
                               'actor %d follower_test creature 400 0 0' % FOLLOWER, 'tick'], steps)

    def outdoors(self, steps, shift=0.0, more=()):
        return self.run_bench(['map ext 0 0 16384'] + (['shift %g 0 0' % shift] if shift else []) +
                              ['player 0 0 0', 'actor %d follower_test creature 400 0 0' % FOLLOWER] + list(more) +
                              ['tick'], steps)


    @staticmethod
    def packages(lines, ref=FOLLOWER):
        """The (kind, done) pairs the actor's package went through, in order."""
        return [(int(w[4]), int(w[6])) for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(ref)]

    @staticmethod
    def after(lines, word):
        at = next(i for i, l in enumerate(lines) if l.startswith(word + ' '))
        return lines[at + 1:]

    @staticmethod
    def at_end(lines, ref=FOLLOWER):
        w = next(l.split() for l in lines if l.startswith('actor %d at ' % ref))
        return float(w[3]), float(w[4])

    # the follower walks up to the player (100 map units off) and its follow starts; then the player goes through a door
    # into an area map of its own origin and walks on, west past the point
    START = ['frames 40 0.1']
    WALK_PAST = ['frames 20 0.1', 'moveplayer -4400 0 0 10', 'frames 300 0.1']

    def test_a_follow_out_of_a_room_ends_at_its_final_point_outdoors(self):
        lines = self.in_room([FOLLOW_TO_POINT] + self.START + ['door 0 0 0 270 ext %g 0 0' % ORIGIN] + self.WALK_PAST)
        self.assertTrue(any('Followers: follower_test (ref %d) arrived at ' % FOLLOWER in l for l in lines), lines[-40:])
        out = self.after(lines, 'door')
        # it ended (a follow's kind, done), by its point (before: it followed on, its point read in the area map's units
        # was 300 map units off, where it never came)
        self.assertIn((3, 1), self.packages(out), [l for l in out if not l.startswith('run ')][-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (POINT[0] / 4 + ORIGIN)), NEAR, (x, y))

    def test_a_follow_without_a_cell_ends_nothing_at_its_point_in_a_room(self):
        # the player walks past the point inside the room: the follow goes on (OpenMW: the point counts only outdoors;
        # before: it ended there)
        lines = self.in_room([follow((-2000.0, 0.0, 0.0))] + self.START +
                             ['moveplayer -2400 0 0 10', 'frames 300 0.1'])
        kinds = self.packages(lines)
        self.assertIn((3, 0), kinds, lines[-40:])
        self.assertNotIn((3, 1), kinds, lines[-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (-600.0)), NEAR, (x, y))        # still beside the player

    def test_a_follow_across_area_maps_ends_at_its_final_point(self):
        # the follow starts outdoors in one area map; the player goes on into the next one, of another origin
        lines = self.outdoors([FOLLOW_TO_POINT] + self.START + ['door 0 0 0 270 ext %g 0 0' % ORIGIN] + self.WALK_PAST)
        out = self.after(lines, 'door')
        self.assertIn((3, 1), self.packages(out), [l for l in out if not l.startswith('run ')][-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (POINT[0] / 4 + ORIGIN)), NEAR, (x, y))

    def test_a_saved_game_keeps_the_final_point_in_the_originals_units(self):
        lines = self.outdoors([FOLLOW_TO_POINT] + self.START + ['pkgsave', 'pkgload'] + self.WALK_PAST[1:],
                              shift=ORIGIN)
        block = bytes.fromhex(next(l.split() for l in lines if l.startswith('pkgblock '))[3])
        (ref, travel, final, to, target, hours, place), = [r for r in rows(block) if r[0] == FOLLOWER]
        # before: final 1 and the point in this map's units (-700 0 0)
        self.assertEqual((travel, final, target, place), (4, 2, -1.0, 0))
        self.assertEqual(to, POINT)
        # loaded, it ends there
        self.assertIn((3, 1), self.packages(self.after(lines, 'pkgblock')), lines[-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (POINT[0] / 4 + ORIGIN)), NEAR, (x, y))

    # the escort leads the player west to POINT; the player walks behind it and on into the next area map (a region
    # map's load: no door), of another origin
    ESCORT_TO_POINT = 'escort %d 0 %g %g %g' % (FOLLOWER, POINT[0], POINT[1], POINT[2])
    CROSS = ['moveplayer -1200 0 0 6', 'frames 70 0.1', 'door -1200 0 0 270 ext cross %g 0 0' % ORIGIN]

    def test_an_escort_walks_on_across_a_region_maps_border_and_ends_at_its_point(self):
        lines = self.outdoors([self.ESCORT_TO_POINT] + self.START + self.CROSS + self.WALK_PAST)
        # before: "not taken, it escorts you (an escort goes through no door)": it stayed in the old area map and never
        # reached its point (The Swimmer's escort to the Karstaag shore, BM_Water 50 to 60)
        self.assertTrue(any('Followers: follower_test (ref %d) arrived at ' % FOLLOWER in l for l in lines), lines[-40:])
        out = self.after(lines, 'door')
        self.assertIn((2, 1), self.packages(out), [l for l in out if not l.startswith('run ')][-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (POINT[0] / 4 + ORIGIN)), NEAR, (x, y))

    def test_a_saved_escort_keeps_its_destination_in_the_originals_units(self):
        lines = self.outdoors([self.ESCORT_TO_POINT] + self.START + ['pkgsave', 'pkgload'] + self.WALK_PAST[1:],
                              shift=ORIGIN)
        block = bytes.fromhex(next(l.split() for l in lines if l.startswith('pkgblock '))[3])
        (ref, travel, final, to, target, hours, place), = [r for r in rows(block) if r[0] == FOLLOWER]
        # before: final 1 and the point in this map's units (-700 0 0)
        self.assertEqual((travel, final, target, place), (5, 2, -1.0, 0))
        self.assertEqual(to, POINT)
        self.assertIn((2, 1), self.packages(self.after(lines, 'pkgblock')), lines[-40:])
        x, y = self.at_end(lines)
        self.assertLess(abs(x - (POINT[0] / 4 + ORIGIN)), NEAR, (x, y))

    def test_a_followers_follower_comes_through_the_door(self):
        # the pack guar follows the follower, who follows the player; through the door both come (before: the guar
        # stayed, not the player's own follower)
        lines = self.outdoors(['follow %d 0' % FOLLOWER, 'follow %d %d' % (GUAR, FOLLOWER), 'frames 60 0.1',
                               'door 0 0 0 270', 'frames 20 0.1', 'moveplayer -2000 0 0 10', 'frames 300 0.1'],
                              more=['actor %d packguar_test creature 800 0 0' % GUAR])
        text = ' '.join(lines)
        self.assertIn('Followers: packguar_test (ref %d), ' % GUAR, text)
        self.assertTrue(any('Followers: packguar_test (ref %d) arrived at ' % GUAR in l for l in lines), lines[-40:])
        # and it follows its leader in the new map
        x, y = self.at_end(lines, GUAR)
        fx, fy = self.at_end(lines)
        self.assertLess(abs(x - fx), 3 * NEAR, ((x, y), (fx, fy)))
        self.assertLess(abs(fx - (-500.0)), NEAR, (fx, fy))


if __name__ == '__main__':
    unittest.main()
