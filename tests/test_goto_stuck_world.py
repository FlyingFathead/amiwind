# SPDX-License-Identifier: GPL-3.0-only
"""A stuck debug walk that goes to the nearest road and on over the roads, on a build's real ground
(WALK-STUCK-NEAREST-ROAD-77): from before Caius Cosades' house to Balmora's Temple and to its Guild of Mages, both further
than a local route reaches, so he is stuck where he begins. The walk is tests/aga_goto_stuck_test.c's: the engine's own stuck
walk, its plan, its checks, the recovery's driver, the local route's search and follow, over the baked standing hull of the
build's CHIM world (tests/test_local_route_world.py World); he goes where his keys take him, a step a frame, and nowhere the
hull does not stand. The ground is loaded about him only, as in the game. It is followed to the end of the last road; that
the way from there to the door is open is tests/test_goto_roads_world.py's.

Skipped unless AW_LOCALROUTE_WORLD names a build run folder (read only; the game's own data is not needed). The roads are
made from the repository's own digest, or from the stretches table AW_ROADS_STRETCHES names. AW_LOCALROUTE_WORLD_REPORT
names a file the runs' own lines are added to. Run in a container that has the build's volume:

  AW_LOCALROUTE_WORLD=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_goto_stuck_world.py

What it does not show: the engine's own movement, its doors, people and fights, and its frame's cost; that is a run in the
game."""
import ctypes
import math
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import route_road_lut as T
import route_stretch_lut as L
import test_goto_roads_world as W
from test_goto_roads import ENGINE, FLAGS, LINKED, ROADS, ROOT, SRC, STRETCHES, glue, laid
from test_goto_stuck import MORE, walk
from test_local_route_world import F3, FLOOR_FN, STOP_REACH, SWEEP_FN, World, rules_lib

TRAIL = 8000


@unittest.skipUnless(W.BUILD, 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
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
        cls.places = [p['at'] for p in T.read_table((tmp / ROADS).read_bytes())['places']]
        laid(glue(), tmp)
        (tmp / 'goto_roads_glue.h').write_text(walk(glue()), encoding='latin-1')
        flags = [*FLAGS, '-fPIC', '-DAW_RouteWindowGoal=AW_RouteWindowGoalOwn', '-I' + str(SRC), '-c']
        own = []
        for name in MORE:
            own.append(str(tmp / (name + '.o')))
            subprocess.run(['cc', *flags, str(SRC / (name + '.c')), '-o', own[-1]], check=True)
        subprocess.run(['cc', *FLAGS, '-fPIC', '-shared', '-I' + str(tmp), '-I' + str(ROOT / 'tests'), '-I' + str(SRC),
                        str(ROOT / 'tests' / 'aga_goto_stuck_test.c'), *(str(SRC / (n + '.c')) for n in ENGINE), *own, *LINKED,
                        '-o', str(tmp / 'stuck.so')], check=True)
        cls.lib = ctypes.CDLL(str(tmp / 'stuck.so'))
        cls.lib.roads_world_man.restype = ctypes.POINTER(ctypes.c_float)
        rules = rules_lib(tmp)
        rules.AW_InteractLocalReach.restype = rules.AW_InteractUseReach.restype = ctypes.c_float
        rules.AW_InteractLocalReach.argtypes = [ctypes.c_float] * 3
        rules.AW_InteractUseReach.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float]
        cls.reach = rules.AW_InteractLocalReach(0.0, rules.AW_InteractUseReach(0, 1, 48.0), STOP_REACH)
        cls.doors = {}
        for line in (Path(W.BUILD) / 'chim-town-balmora' / 'door-bank.txt').read_text(encoding='utf-8').splitlines():
            f = line.split()
            if len(f) > 9:                      # the box's middle and its lower edge, the original's units
                x0, y0, z0, x1, y1 = (float(v) for v in f[3:8])
                cls.doors[int(f[2])] = ((x0 + x1) / 2 + W.BALMORA[0]) * 4, ((y0 + y1) / 2 + W.BALMORA[1]) * 4, z0 * 4

    def goes(self, spot, height, door):
        """the run from SPOT (the original's units, its ground near HEIGHT) to DOOR (its reference, or a place): {ended: at the
        last road's end, over: how far over the roads, frames, stood, held, left: that end's place row, looks: the checks' frames,
        reopened: the most bytes read in a frame that opened the tables again, said, trail}"""
        world = World(W.BUILD, ring=W.AROUND)
        x, y = (v / 4 for v in spot)
        world.centre = (x, y)
        z = world.stand(x, y, height / 4 + 24)
        self.assertIsNotNone(z, 'no place to stand')
        man = self.lib.roads_world_man()

        def on_floor(*asked):
            world.centre = (man[0], man[1])
            return world.floor(*asked)
        floor, sweep = FLOOR_FN(on_floor), SWEEP_FN(world.sweep)
        said, end, trail = ctypes.create_string_buffer(65536), (ctypes.c_int * 8)(), (ctypes.c_float * (3 * TRAIL))()
        to = self.doors[door] if door in self.doors else door
        n = self.lib.stuck_world(floor, sweep, self.tmp.name.encode(), F3(x * 4, y * 4, z * 4), F3(*to),
                                 ctypes.c_float(self.reach), said, len(said), end, trail, TRAIL)
        got = dict(zip(('ended', 'over', 'frames', 'stood', 'held', 'left', 'looks', 'reopened'), end), said=said.value.decode(),
                   trail=[tuple(4 * trail[3 * k + i] for i in range(3)) for k in range(n)])
        report = 'from %d %d to %s, %d probes: %r\n%s' % (
            spot[0], spot[1], door, world.probes, {k: v for k, v in got.items() if k not in ('said', 'trail')}, got['said'])
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report)
        return got

    def test_from_before_the_house_to_the_town(self):
        for door in (W.TEMPLE, W.MAGES):
            got = self.goes(W.OUTSIDE, self.doors[W.CAIUS][2], door)
            self.assertTrue(got['ended'], got['said'])
            self.assertGreater(got['over'], 5000)
            self.assertLessEqual(got['looks'], 3600)
            end, target = self.places[got['left']], self.doors[door]
            self.assertLess(math.dist(got['trail'][-1][:2], end[:2]), 300)      # ten steps before it at most
            self.assertLess(math.dist(end[:2], target[:2]), math.dist(W.OUTSIDE, target[:2]) / 2)


if __name__ == '__main__':
    unittest.main()
