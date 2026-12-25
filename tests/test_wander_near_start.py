# SPDX-License-Identifier: GPL-3.0-only
"""A wanderer with no path grid point within its distance walks to spots near its start as OpenMW's AiWander does,
and one whose distance is 64 or less stays where it stands (AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75).

OpenMW 0.53 apps/openmw/mwmechanics/aiwander.cpp: with no allowed position (no path grid point within the distance) a
ground actor rolls every reaction (320-331): at 96 or more it walks to a spot near its start (wanderNearStart, 384-456),
else IdleNow, which draws an idle again (onChooseActionStatePerFrameActions 578-606: none drawn is MoveNow, which waits
for the next roll); a flyer or a swimmer rolls 92 or more (308-318). wanderNearStart tries up to ten spots: a walker's
anywhere within (0.2 + 0.8 r) x the distance of the start (the navigation mesh's random point within that circle), a
flyer's on that circle; a spot hidden from the actor (isDestinationHidden 74-93) or one another actor stands at
(World::isAreaOccupiedByOtherActor) is skipped. The walk goes to the spot with the destination tolerance 64 (51,
560-570; aipackage.cpp pathTo 124-125: reached at a distance of at most 64), so a spot within 64 of where the actor
stands is reached at once and the actor only turns toward it for that frame (aipackage.cpp 195-201; steering.hpp
getAngularVelocity: 15 degrees a frame at 60 frames a second, more for a faster actor). For a distance of 64 or less
every spot is within 64 of the start: such an actor never leaves its spot (413 placed actors of the base master,
Delmene Helas in the Vivec Hall of Wisdom among them); a distance of 256 puts the spots up to 256 away, and the actor
walks to them. A walk whose obstacle check side-steps (the actor 1.5 s at the same spot, obstacle.cpp) ends at the next
roll (337-341).

The behaviour runs natively through the real ambient actor AI (the routine bench, tests/aga_routine_bench.c and
tests/routine_bench.py) on a master written here, with no path grid. The ambient module's counters tell the walks begun,
the steps taken, the walks that ended stuck and the idles played; the bench's facing line tells where the actor stands
and which way it faces, frame by frame. Map units below are the bench's (the original's x 0.25)."""
import math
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
from test_mwscript import record, sub, cell_exterior  # noqa: E402

WALKER = 910
BODY = 911                # another actor of the same kind, standing where it is put
FLYER = 920               # a flying creature whose record gives it a Wander of 64
GROUNDED = 930            # the same record with walking for flying
TOLERANCE = 64            # aiwander.cpp destinationTolerance (game units)
ARRIVE = TOLERANCE / 4    # in map units
FRAMES = 1200             # 120 s at 0.1 s: 480 reactions, a near-start walk at 4 % of them
COUNTERS = re.compile(r'since reset: (\d+) thinks, (\d+) steps, \d+ traces, (\d+) walks \((\d+) manual, (\d+) stuck\), '
                      r'(\d+) idles')
HEAD = ('map ext 0 0 8192', 'player 1500 600 0')


def creature(name, flags=0x48, wander=None):
    subs = [sub('NAME', name),
            sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)),
            sub('FLAG', struct.pack('<I', flags))]
    if wander:   # AI_W: distance, duration (hours), time of day, eight idle chances, repeat
        subs.append(sub('AI_W', struct.pack('<HHB', wander, 24, 0) + bytes(8) + b'\x01'))
    return record('CREA', *subs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class WanderNearStartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-wander-near-start-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('walker_test'),
            creature('flyer_wander', 0x28, TOLERANCE), creature('grounded_wander', 0x48, TOLERANCE),
            cell_exterior(0, 0, [(WALKER, 'walker_test', (0, 0, 0)), (FLYER, 'flyer_wander', (4000, 4000, 0)),
                                 (GROUNDED, 'grounded_wander', (4000, 4000, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, name, lines):
        scenario = self.work / (name + '.txt')
        scenario.write_text('\n'.join(('data %s' % (self.work / 'data'),) + HEAD + tuple(lines)) + '\n',
                            encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=900)
        out = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, out[-40:])
        return out

    def counters(self, out):
        """(thinks, steps, walks, manual walks, walks ended stuck, idles) since the last reset"""
        found = [m for m in map(COUNTERS.search, out) if m]
        self.assertTrue(found, [l for l in out if l.startswith('con ')][-20:])
        return tuple(int(v) for v in found[-1].groups())

    @staticmethod
    def facings(out, ref=WALKER):
        """(frame, yaw, moving, x, y) of every facing line of REF"""
        rows = []
        for line in out:
            f = line.split()
            if f[:1] == ['facing'] and f[2] == str(ref):
                rows.append((int(f[1]), float(f[4]), int(float(f[6])), float(f[8]), float(f[9])))
        return rows

    @staticmethod
    def every_frame(frames, ref=WALKER, dt='0.1'):
        return [x for _ in range(frames) for x in ('frames 1 %s' % dt, 'facing %d' % ref)]

    def wander(self, distance):
        """The actor given a Wander of DISTANCE, FRAMES frames: (the farthest it went, the steps taken, the manual
        walks begun), game units"""
        out = self.run_bench('wander_%d' % distance, [
            'actor %d walker_test creature 0 0 0' % WALKER, 'tick',
            'wander %d %d' % (WALKER, distance), 'frames 5 0.1', 'ambient reset', 'span %d' % WALKER,
            'frames %d 0.1' % FRAMES, 'spanout %d' % WALKER, 'ambient'])
        far = float(next(l.split() for l in reversed(out) if l.startswith('spanout '))[4])
        _thinks, steps, _walks, manual, _stuck, _idles = self.counters(out)
        return far, steps, manual, [l for l in out if l.startswith(('con ', 'spanout '))][-12:]

    def test_a_distance_of_64_reaches_every_spot_at_once_and_stays(self):
        # every spot is within 64 of the start: the walks begin and end in the same think, no step is taken
        far, steps, manual, tail = self.wander(TOLERANCE)
        self.assertGreater(manual, 0, tail)        # the near-start walks were begun
        self.assertEqual(steps, 0, tail)           # and reached at once
        self.assertLess(far, 1.0, tail)            # it stands where it stood

    def test_a_distance_of_256_walks_to_its_spots(self):
        far, steps, manual, tail = self.wander(256)
        self.assertGreater(manual, 0, tail)
        self.assertGreater(steps, 0, tail)
        self.assertGreater(far, TOLERANCE / 2, tail)               # it leaves its spot
        self.assertLessEqual(far, 256 + TOLERANCE + 48, tail)      # within its distance of the start

    def test_a_walkers_spots_lie_anywhere_inside_its_circle(self):
        # a Wander of 640 (160 map units): the spots of a ring of 0.2 to 1 times it lie 32 or more from the centre; the
        # walker's lie anywhere within the circle, some of them nearer than that. Each walk that moved shows its spot:
        # where it stopped, carried on along its way by the arrival's 16 (a step short at most).
        out = self.run_bench('inside', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick',
                                        'wander %d 640' % WALKER, 'frames 5 0.1', 'ambient reset']
                             + self.every_frame(6000) + ['ambient'])
        rows = self.facings(out)
        cx, cy = rows[0][3], rows[0][4]
        spots, start = [], None
        for before, now in zip(rows, rows[1:]):
            if before[2] == 0 and now[2] == 1:
                start = before[3:5]
            elif before[2] == 1 and now[2] == 0 and start is not None:
                (x0, y0), (x1, y1) = start, now[3:5]
                d = math.hypot(x1 - x0, y1 - y0)
                if d > 1:
                    spots.append(math.hypot(x1 + (x1 - x0) / d * ARRIVE - cx, y1 + (y1 - y0) / d * ARRIVE - cy))
                start = None
        ring = 0.2 * 640 / 4
        self.assertGreater(len(spots), 20, self.counters(out))
        self.assertTrue(any(d < ring - 8 for d in spots), sorted(spots)[:10])    # inside the ring's inner edge
        self.assertLessEqual(max(spots), 640 / 4 + 8, sorted(spots)[-5:])        # within the distance

    def test_a_spot_hidden_from_the_walker_is_not_walked_to(self):
        # walls all round, 20 map units from the walker: every spot of a Wander of 640 beyond them is hidden (the sight
        # line from its feet, carried on by its largest half extent, meets a wall), so it walks into none of them
        out = self.run_bench('hidden', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick', 'wall x 80',
                                        'wall x -80', 'wall y 80', 'wall y -80', 'wander %d 640' % WALKER,
                                        'frames 5 0.1', 'ambient reset', 'frames %d 0.1' % FRAMES, 'ambient'])
        thinks, steps, walks, manual, stuck, idles = self.counters(out)
        self.assertGreater(thinks, 0)
        self.assertEqual(stuck, 0, (steps, walks, manual, stuck))                # no walk ran into a wall

    def test_a_spot_another_actor_stands_at_is_not_walked_to(self):
        # another actor stands on the walker's centre: every spot of a Wander of 128 is within twice the walker's
        # largest half extent of its box, so no walk begins; with the other actor far away, they do
        out = self.run_bench('taken', ['actor %d walker_test creature 0 0 0' % WALKER,
                                       'actor %d walker_test creature 0 0 0' % BODY, 'tick',
                                       'wander %d 128' % WALKER, 'frames 5 0.1', 'ambient reset',
                                       'frames %d 0.1' % FRAMES, 'ambient'])
        self.assertEqual(self.counters(out)[3], 0, self.counters(out))
        out = self.run_bench('taken_far', ['actor %d walker_test creature 0 0 0' % WALKER,
                                           'actor %d walker_test creature 2000 0 0' % BODY, 'tick',
                                           'wander %d 128' % WALKER, 'frames 5 0.1', 'ambient reset',
                                           'frames %d 0.1' % FRAMES, 'ambient'])
        self.assertGreater(self.counters(out)[3], 0, self.counters(out))

    def test_an_idle_is_drawn_once_a_reaction_when_none_was(self):
        # idle2 at a chance of 10 (about 7 % a draw), each one second long; with no grid point in reach a draw that
        # gives no idle waits for the next roll (MoveNow, then IdleNow at the 96 % branch), not for the next think:
        # over ten minutes 111 idles where a draw at every think gave 182 (the bench's rolls; the line between them)
        out = self.run_bench('idles', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick', 'idles %d' % WALKER,
                                       'wander %d 64 0 0 10 0 0 0 0 0 0 0' % WALKER, 'frames 5 0.1', 'ambient reset',
                                       'frames 6000 0.1', 'ambient'])
        thinks, steps, walks, manual, stuck, idles = self.counters(out)
        self.assertGreater(idles, 60, self.counters(out))
        self.assertLess(idles, 146, self.counters(out))

    def test_a_blocked_walk_ends_at_the_roll_after_its_side_step(self):
        # a walk to a spot 40 map units east, a wall 10 east of the walker across its way: it stops at the wall; its
        # obstacle check side-steps after 1.5 s at the same spot (15 frames), and the walk ends at the roll after that
        # (before: ten failed steps ended it, one second)
        out = self.run_bench('evade', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick', 'wall x 40 8 160',
                                       'wander %d 64' % WALKER, 'frames 5 0.1', 'ambient put 0 0 0 0 40 0']
                             + self.every_frame(60) + ['ambient'])
        rows = self.facings(out)
        moving = [r for r in rows if r[2]]
        self.assertTrue(moving, rows[:5])
        last_step = max(r[0] for a, r in zip(rows, rows[1:]) if (r[3], r[4]) != (a[3], a[4]))
        ended = min((r[0] for r in rows if r[0] > last_step and not r[2]), default=None)
        self.assertIsNotNone(ended, rows[-5:])                     # it ended
        self.assertGreaterEqual(ended - last_step, 15, (last_step, ended))     # not before its side-step
        self.assertLessEqual(ended - last_step, 15 + 10, (last_step, ended))   # nor long after it
        self.assertGreater(self.counters(out)[4], 0)               # counted as stuck

    def test_a_walker_turns_toward_a_spot_it_has_reached(self):
        # a Wander of 64: every spot is reached at once; it turns toward each for one frame of the turn rate (15 degrees
        # for a walker no faster than 200 original units a second) and never steps
        out = self.run_bench('turn', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick',
                                      'wander %d 64' % WALKER, 'frames 5 0.1']
                             + self.every_frame(FRAMES) + ['ambient'])
        rows = self.facings(out)
        turns = []
        for a, b in zip(rows, rows[1:]):
            d = (b[1] - a[1] + 180) % 360 - 180
            if abs(d) > 1e-3:
                turns.append(d)
        self.assertEqual({(r[3], r[4]) for r in rows}, {(rows[0][3], rows[0][4])})   # it stands
        self.assertGreater(len(turns), 3, turns)
        self.assertLessEqual(max(abs(d) for d in turns), 15 + 1e-3, turns)
        # the same at five times the frame rate: one frame at 60, not one of ours
        out = self.run_bench('turn_fast', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick',
                                           'wander %d 64' % WALKER, 'frames 5 0.1', 'ambient put 0 0 0 0 0 -10']
                             + self.every_frame(3, dt='0.02'))
        yaws = [r[1] for r in self.facings(out)]
        self.assertAlmostEqual(abs((yaws[0] + 180) % 360 - 180), 15, places=2, msg=yaws)

    def test_a_spot_is_reached_by_its_true_distance(self):
        # a spot 16.9 map units away (67.6 original units) is not yet reached: the walker steps toward it until it is
        # within 16 (the walk's own length estimate, whole units and 3/8 of the shorter side, made it 16 and ended it)
        out = self.run_bench('arrive', ['actor %d walker_test creature 0 0 0' % WALKER, 'tick',
                                        'wander %d 64' % WALKER, 'frames 5 0.1', 'ambient reset',
                                        'ambient put 0 0 0 0 16.9 0'] + self.every_frame(10) + ['ambient'])
        rows = self.facings(out)
        self.assertGreater(self.counters(out)[1], 0, rows)
        self.assertLessEqual(abs(16.9 - rows[-1][3]), ARRIVE, rows[-1])
        self.assertEqual(rows[-1][2], 0, rows[-1])                 # and it has arrived

    def test_a_flyer_rolls_for_its_spot_twice_as_often(self):
        # the same Wander of 64 on a flying creature and on a walking one: a flyer walks to a spot at 8 % of its rolls
        # (92 or more), a walker at 4 %; every spot is within reach, so each roll that passes is a walk begun (15
        # minutes: 196 and 84 walks; both rolled 4 %, 99 and 99)
        counts = {}
        for ref, ident in ((FLYER, 'flyer_wander'), (GROUNDED, 'grounded_wander')):
            out = self.run_bench('roll_%d' % ref, ['actor %d %s creature 4000 4000 0' % (ref, ident), 'tick',
                                                   'frames 5 0.1', 'ambient reset', 'frames 9000 0.1', 'ambient'])
            counts[ident] = self.counters(out)
        flyer, grounded = counts['flyer_wander'][3], counts['grounded_wander'][3]
        self.assertGreater(grounded, 20, counts)
        self.assertGreater(flyer, 1.5 * grounded, counts)
        self.assertLess(flyer, 3.0 * grounded, counts)


if __name__ == '__main__':
    unittest.main()
