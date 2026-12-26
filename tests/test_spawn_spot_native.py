# SPDX-License-Identifier: GPL-3.0-only
"""Actors placed in one place each get a spot of their own (SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77).

A summon, a script's PlaceAtPC or PlaceAtMe, a cut-short rest's creature and dbg spawn take their spot from
engine aw_mwhost.c place_spot, OpenMW 0.51's safePlaceObject (mwworld/worldimp.cpp 1318-1366): the spot DISTANCE in
the asked direction, the next direction (OpenMW's order) while the way back to the reference is blocked by the world
or a door. OpenMW's ray leaves actors out (1347-1349), so every spawn from one standing place came onto the same spot,
and a summon stood inside the actor already there: the playtest macro's six creatures of one group stood in one
tangle. Since v0.0.77 a spot where a body stands counts as taken: the next direction, then a ring of spots, never
through a wall or a door and never off a ledge, and with no body near the spot is OpenMW's own.

The fixture (tests/aga_spawn_spot_test.c) runs place_ground, place_spot and everything between them, cut unchanged out
of AMIWIND_RUNTIME_SOURCE's aw_mwhost.c, over a world of boxes and the bodies in it, an actor placed a moment ago
included (not solid and with no box until its first think, world.qc aw_npc). Against the engine before the fix (its
tree at d2e912dd5f) every case with a body fails: six spawns on one spot, the summon inside the actor, the wall case
on the actor's spot; the cases with no body pass the same on both."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

HALF_X, HALF_Y = 7.32, 7.12          # world.qc aw_npc_floor: the person box every actor stands in
DIAGONAL = round(30 * 0.70710678, 2)  # a ring spot 45 degrees off, 30 map units out


def spot_slice():
    """place_ground to the end of place_spot, as the source has them (the helpers between included)."""
    host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    start = host.index('/* LOCAL dropped onto the ground under it')
    end = host.index('\n}\n', host.index('static void place_spot(', start)) + 3
    return '/* cut from aw_mwhost.c by tests/test_spawn_spot_native.py */\n' + host[start:end]


def apart(a, b):
    """Two person boxes standing at A and B do not overlap (touching is apart)."""
    return abs(a[0] - b[0]) >= 2 * HALF_X - 1e-3 or abs(a[1] - b[1]) >= 2 * HALF_Y - 1e-3


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class SpawnSpotNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        with tempfile.TemporaryDirectory(prefix='aw-spawn-spot-') as tmp:
            tmp = Path(tmp)
            (tmp / 'spawn_spot_slice.c').write_text(spot_slice(), encoding='utf-8')
            NativeSourceTests.compile_run(
                cls('test_six_spawns_from_one_place_get_six_spots'), 'aga_spawn_spot_test.c', [SRC / 'mathlib.c'],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(tmp / 'out.txt')])
            cls.out = (tmp / 'out.txt').read_text(encoding='utf-8')
        cls.spots = {}
        for row in cls.out.splitlines():
            name, *xyz = row.split()
            cls.spots[name] = tuple(float(v) for v in xyz)

    def spot(self, name):
        self.assertIn(name, self.spots, self.out)
        return self.spots[name]

    def test_no_body_near_keeps_openmws_spot(self):
        # the same on the engine before the fix: 30 ahead on the ground; with a wall ahead the next direction, the
        # right; an item at the spot as it is, a body or not
        self.assertEqual(self.spot('free'), (30.0, 0.0, 0.0), self.out)
        self.assertEqual(self.spot('freewall'), (0.0, -30.0, 0.0), self.out)
        self.assertEqual(self.spot('item'), (30.0, 0.0, 0.0), self.out)

    def test_six_spawns_from_one_place_get_six_spots(self):
        # the engine before: all six at 30 0 0, one inside the other
        six = [self.spot('six%d' % n) for n in range(1, 7)]
        self.assertEqual(six[0], (30.0, 0.0, 0.0), self.out)          # the first where OpenMW puts it
        for i in range(6):
            self.assertTrue(apart(six[i], (0, 0)), 'spawn %d inside the player: %s' % (i + 1, self.out))
            for j in range(i):
                self.assertTrue(apart(six[i], six[j]), 'spawns %d and %d overlap: %s' % (j + 1, i + 1, self.out))
        # OpenMW's order of the four ways (ahead, right, left, behind), then the ring: ahead-right, ahead-left
        self.assertEqual(six[1:4], [(0.0, -30.0, 0.0), (0.0, 30.0, 0.0), (-30.0, 0.0, 0.0)], self.out)
        self.assertEqual(six[4], (DIAGONAL, -DIAGONAL, 0.25), self.out)
        self.assertEqual(six[5], (DIAGONAL, DIAGONAL, 0.25), self.out)

    def test_a_summon_next_to_a_standing_actor_is_not_inside_it(self):
        # an actor stands on the spot ahead: the summon takes the next direction (the engine before: 30 0 0, in it)
        summon = self.spot('summon')
        self.assertTrue(apart(summon, (30, 0)), self.out)
        self.assertEqual(summon, (0.0, -30.0, 0.0), self.out)

    def test_a_wall_and_an_actor_in_the_way_leave_the_free_direction(self):
        # a wall ahead, an actor on the right: the left (the engine before: the right, inside the actor)
        wall = self.spot('wall')
        self.assertTrue(apart(wall, (0, -30)), self.out)
        self.assertEqual(wall, (0.0, 30.0, 0.0), self.out)

    def test_the_ring_takes_no_spot_through_a_wall_or_off_a_ledge(self):
        # all four ways taken; the ring's ahead-right is behind a pillar, its ahead-left over a pit 60 deep (more than a
        # step plus the ring's 30 below the feet): its next spot, behind to the right, on the floor
        ring = self.spot('ring')
        self.assertEqual(ring, (-DIAGONAL, -DIAGONAL, 0.25), self.out)
        for body in ((30, 0), (0, -30), (0, 30), (-30, 0), (0, 0)):
            self.assertTrue(apart(ring, body), self.out)

    def test_a_corridor_full_of_bodies(self):
        # ahead and behind taken, the sides walled: the next ring along the corridor
        self.assertEqual(self.spot('corridor'), (50.0, 0.0, 0.25), self.out)
        # every spot taken: OpenMW's own, where the two walk apart (world.c AW_BodyOverlap)
        self.assertEqual(self.spot('full'), (30.0, 0.0, 0.0), self.out)


class PlaceCallCopiesTests(unittest.TestCase):
    """PlaceAtPC and PlaceAtMe place each copy on its own, as OpenMW's loop does (transformationextensions.cpp
    614-623: one safePlaceObject a copy); before, every copy of one call went onto the one spot."""

    def test_each_copy_asks_for_its_own_spot(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        at = host.index('static int place_call(int instance,int target,int function,const aw_mwcell_t *numbers,'
                        'int count){')
        body = host[at:host.index('\n}\n', at)]
        self.assertIn('for(i=0;i<copies;i++){', body)      # the engine before: one spot, then the copies' loop
        loop = body.index('for(i=0;i<copies;i++){')
        spot = body.index('place_spot(base,yaw,numbers[1].f*0.25f,numbers[2].i,r.kind==PLACE_ACTOR,local);')
        self.assertLess(loop, spot)
        self.assertLess(spot, body.index('made+=place_here(row,&r,local,yaw);'))


if __name__ == '__main__':
    unittest.main()
