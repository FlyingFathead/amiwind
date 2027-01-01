# SPDX-License-Identifier: GPL-3.0-only
"""Two ways over the roads checked on a build's real ground by the debug walk's own code (WALK-STUCK-NEAREST-ROAD-77): from
Caius Cosades' house to Balmora's Temple and to its Guild of Mages, most of both along a road against the way its walk
went. engine/aga/src/aw_interact.c, THE ROADS, as tests/test_goto_roads.py takes it, asks, plans, checks and plans again; its
probes go through the baked standing hull of the build's CHIM world (tests/test_local_route_world.py World), the ground the
engine traces the player's box through. The target is the door's use box from the build's own door bank.

Skipped unless AW_LOCALROUTE_WORLD names a build run folder (read only; the game's own data is not needed). The roads are
made from the repository's own digest, or from the stretches table AW_ROADS_STRETCHES names. AW_LOCALROUTE_WORLD_REPORT
names a file the runs' own lines are added to. Run in a container that has the build's volume:

  AW_LOCALROUTE_WORLD=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_goto_roads_world.py

What it shows: the road is open in the direction the plan takes it, over its joins as well, on this build's ground; the last
way, from the road's end to the door, is longer than one search reaches from there, and is checked in parts from where he
stands by then, all of it: with the check going on from nearer by, which is off in the game until the walk goes over the
roads. What it does not: the player is set down at the end of each part found open, he does not walk it; that is a run in
the game."""
import ctypes
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import route_road_lut as T
import route_stretch_lut as L
from test_goto_roads import ENGINE, FLAGS, LINKED, ROADS, ROOT, SRC, STRETCHES, following, glue, laid
from test_local_route_world import F3, FLOOR_FN, STOP_REACH, SWEEP_FN, World, rules_lib

BUILD = os.environ.get('AW_LOCALROUTE_WORLD')
BALMORA = (-5120.0, -3072.0)                    # the town map's local = map units less this
OUTSIDE = (-15277.0, -12839.0)                  # before Caius Cosades' house, the original's units
CAIUS, TEMPLE, MAGES = 32637, 232611, 41147     # the doors' references
AROUND = 350.0                                  # about what is loaded round the player, map units


@unittest.skipUnless(BUILD, 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class Balmora(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        tmp = Path(cls.tmp.name)
        named = os.environ.get('AW_ROADS_STRETCHES')
        data = Path(named).read_bytes() if named else L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())[0]
        (tmp / STRETCHES).write_bytes(data)
        (tmp / ROADS).write_bytes(T.table_of(data)[0])
        cls.places = T.read_table((tmp / ROADS).read_bytes())['places']
        laid(following(glue()), tmp)
        subprocess.run(['cc', *FLAGS, '-fPIC', '-shared', '-I' + str(tmp), '-I' + str(SRC),
                        str(ROOT / 'tests' / 'aga_goto_roads_test.c'), *(str(SRC / (n + '.c')) for n in ENGINE), *LINKED, '-o',
                        str(tmp / 'roads.so')], check=True)
        cls.lib = ctypes.CDLL(str(tmp / 'roads.so'))
        cls.lib.roads_world_man.restype = ctypes.POINTER(ctypes.c_float)
        rules = rules_lib(tmp)
        rules.AW_InteractLocalReach.restype = rules.AW_InteractUseReach.restype = ctypes.c_float
        rules.AW_InteractLocalReach.argtypes = [ctypes.c_float] * 3
        rules.AW_InteractUseReach.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float]
        cls.reach = rules.AW_InteractLocalReach(0.0, rules.AW_InteractUseReach(0, 1, 48.0), STOP_REACH)
        cls.doors = {}
        for line in (Path(BUILD) / 'chim-town-balmora' / 'door-bank.txt').read_text(encoding='utf-8').splitlines():
            f = line.split()
            if len(f) > 9:                      # the box's middle and its lower edge, the original's units
                x0, y0, z0, x1, y1 = (float(v) for v in f[3:8])
                cls.doors[int(f[2])] = ((x0 + x1) / 2 + BALMORA[0]) * 4, ((y0 + y1) / 2 + BALMORA[1]) * 4, z0 * 4

    def run_to(self, door, ring=None, walks=False):
        """the run from before the house to DOOR, the ground loaded RING round where the player stands (None: all of it);
        WALKS: he is set down at the end of what was found open and the check goes on from there, as often as there is more:
        {said, whole, open, plans, refused, frames, held, on, runs}"""
        world = World(BUILD, ring=ring)
        x, y = (v / 4 for v in OUTSIDE)
        z = world.stand(x, y, self.doors[CAIUS][2] / 4 + 24)
        self.assertIsNotNone(z, 'no place to stand before the house')
        man = self.lib.roads_world_man()

        def on_floor(*asked):
            world.centre = (man[0], man[1])
            return world.floor(*asked)
        floor, sweep = FLOOR_FN(on_floor), SWEEP_FN(world.sweep)
        said, end, runs = ctypes.create_string_buffer(16384), (ctypes.c_int * 7)(), (ctypes.c_int * 128)()
        n = self.lib.roads_world(floor, sweep, self.tmp.name.encode(), F3(x * 4, y * 4, z * 4), F3(*self.doors[door]),
                                 ctypes.c_float(self.reach), int(walks), said, len(said), end, runs)
        got = dict(zip(('whole', 'open', 'plans', 'refused', 'frames', 'held', 'on'), end), said=said.value.decode(),
                   runs=[(runs[2 * k], runs[2 * k + 1]) for k in range(n)])
        report = 'door %d, the ground loaded %s, %d probes: %r\n%s' % (
            door, 'whole' if ring is None else '%g round %s' % (ring, 'him' if walks else 'the start'), world.probes,
            {k: v for k, v in got.items() if k != 'said'}, got['said'])
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report)
        return got

    def back(self, runs):
        """the units of RUNS that go against their walks"""
        return sum(self.places[k]['units'] for a, b in runs for k in range(min(a, b), max(a, b))
                   if self.places[k]['back'] != (b < a))

    def test_the_roads_against_their_walks_are_open_that_way(self):
        for door in (TEMPLE, MAGES):
            got = self.run_to(door)
            self.assertEqual((got['plans'], got['refused']), (1, 0), got['said'])
            self.assertGreater(self.back(got['runs']), 5000)
            # every piece up to the road's end: only the way from there to the door is left
            self.assertIn('as far as the way from the road at its place %d to the target (further than a search reaches from '
                          'there), %d pieces of the way open' % (got['runs'][-1][1], got['open']), got['said'])
            self.assertFalse(got['whole'])

    def test_what_is_not_loaded_is_left_for_later(self):
        for door in (TEMPLE, MAGES):
            got = self.run_to(door, AROUND)
            self.assertEqual((got['plans'], got['refused'], got['whole']), (1, 0, 0), got['said'])
            self.assertIn('(its ground is not loaded yet), %d piece' % got['open'], got['said'])

    def test_the_last_way_is_checked_from_nearer_by(self):
        for door in (TEMPLE, MAGES):
            for ring in (None, AROUND):
                got = self.run_to(door, ring, walks=True)
                self.assertEqual((got['plans'], got['refused'], got['whole']), (1, 0, 1), got['said'])
                self.assertGreater(got['on'], 1)
                self.assertIn('not walked: all of it, %d pieces of the way open' % got['open'], got['said'])


if __name__ == '__main__':
    unittest.main()
