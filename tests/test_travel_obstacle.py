# SPDX-License-Identifier: GPL-3.0-only
"""A blocked travel side-steps as OpenMW's does, and its end rule is selectable (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74,
v0.0.76).

OpenMW's AiTravel (the OpenMW 0.53 tree, apps/openmw/mwmechanics/aitravel.cpp execute) ends only when its path is done
(pathfinding.cpp PathFinder::update: strictly within 32 original units of the target) or after two seconds within its
end tolerance (64 original units in the plane, less the half height); a walker that does not move side-steps
(aipackage.cpp evadeObstacles, obstacle.cpp: 1.5 s at the same spot, then 1 s in the next of seven ways) and never gives
up. Before v0.0.76 ten steps that did not move ended our travel STUCK, one second at thinks of 0.1 s: on Fargoth's walk in
Seyda Neen 110 original units short of his target, 0.23 s before the near rule would have ended it as arrived. Now the
evasion runs first in both end rules (chim actors ambient travelend openmw|old); old, the default until the maintainer
decides, gives the travel up after seven side-steps in a row that bring it no nearer, openmw never does.

The behaviour runs natively through the engine's own ambient actor AI (the routine bench, tests/aga_routine_bench.c and
tests/routine_bench.py), its walls refusing a step that crosses them, on a master written here: a creature that walks
without routes. AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the walker
behind the wall near its target ends STUCK after one second instead of PROXIMITY, and the walker behind the long wall
ends within two seconds of reaching it instead of side-stepping."""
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

WALKER = 920
DT = 0.1


def creature(name):
    subs = [sub('NAME', name),
            sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)),
            sub('FLAG', struct.pack('<I', 0x48))]
    return record('CREA', *subs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
class TravelObstacleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-travel-obstacle-'))
        masters = cls.work / 'masters'
        masters.mkdir()
        (masters / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)), creature('walker_test'),
            cell_exterior(0, 0, [(WALKER, 'walker_test', (0, 0, 0))])]))
        cls.game = rb.Game(masters, cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'bench')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_bench(self, steps):
        """The bench on a scenario: the engine's own boxes (half height 66.5 original units, an NPC's), the player off
        to the side, the walker at 0 0 0; then STEPS; its lines."""
        head = ['data %s' % (self.work / 'data'), 'map ext 0 0 8192', 'bodies', 'player 500 1500 0',
                'actor %d walker_test creature 0 0 0' % WALKER, 'tick', 'ambient reset']
        scenario = self.work / ('%s.txt' % self._testMethodName)
        scenario.write_text('\n'.join(head + steps) + '\n', encoding='ascii')
        r = subprocess.run([str(self.exe), str(scenario)], capture_output=True, text=True, timeout=600)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, lines[-40:])
        return lines

    @staticmethod
    def ended(lines):
        """The frame the travel was first done (pkg ... kind 1 done 1), None while it runs."""
        for w in (l.split() for l in lines):
            if w[0] == 'pkg' and w[2] == str(WALKER) and w[4] == '1' and w[6] == '1':
                return int(w[1])
        return None

    @staticmethod
    def record(lines):
        """The walker's last travel record from the counters (con lines of "chim actors ambient")."""
        rows = [l for l in lines if l.startswith('con ') and (' travel ' in l) and ('reference %d ' % WALKER) in l]
        return rows[-1] if rows else ''

    @staticmethod
    def counts(lines):
        """(evasions, travels given up) from the counters' last "a blocked travel" line."""
        rows = [l for l in lines if 'a blocked travel (travelend ' in l]
        if not rows:
            return None
        m = re.search(r': (\d+) evasions .*?, (\d+) travels given up', rows[-1])
        return int(m.group(1)), int(m.group(2))

    def test_a_walker_held_by_a_wall_near_its_target_comes_to_it(self):
        # Fargoth's case: a wall 80 game units short of the target holds the walker within the near rule's tolerance
        # (its origin at most 28 map units from the target, less its half height 16.625: within 16). The near rule ends
        # it after 2 s; before v0.0.76 the ten stuck steps ended it STUCK after 1 s
        for rule in ('old', 'openmw'):
            with self.subTest(rule=rule):
                lines = self.run_bench(['ambient travelend %s' % rule, 'wall x 920', 'travel %d 1000 0 0' % WALKER,
                                        'frames 500 %s' % DT, 'ambient'])
                self.assertIsNotNone(self.ended(lines), lines[-30:])
                self.assertIn(' travel PROXIMITY (came to its target): reference %d ' % WALKER, self.record(lines),
                              [l for l in lines if l.startswith('con ')][-20:])
                self.assertEqual(self.counts(lines)[1], 0)

    def test_a_walker_behind_a_long_wall_side_steps_then_the_old_rule_gives_up(self):
        # an endless wall 600 game units short of the target: the walker reaches it, side-steps 7 times in a row
        # without coming nearer and, by the old end rule, gives the travel up (its script goes on). Before v0.0.76 it
        # ended STUCK one second after it reached the wall, without a side-step
        lines = self.run_bench(['ambient travelend old', 'ambient trace %d' % WALKER, 'wall x 400',
                                'travel %d 1000 0 0' % WALKER, 'frames 1200 %s' % DT, 'ambient'])
        at_wall = self.reached(lines)
        end = self.ended(lines)
        self.assertIsNotNone(end, lines[-30:])
        self.assertIsNotNone(at_wall, [l for l in lines if ' trace ' in l][:20])
        self.assertIn(' travel STUCK (gave up): reference %d ' % WALKER, self.record(lines))
        evasions, gave_up = self.counts(lines)
        self.assertEqual(gave_up, 1)
        self.assertGreaterEqual(evasions, 7)
        # held at the wall from its first blocked think: the first side-step 1.5 s on, the give-up where the 8th would
        # start; the walker comes back to the wall after a step back, so it takes longer than the 19.1 s held still
        # (about 23 s on this wall); before v0.0.76 it ended 1 s after it reached the wall
        self.assertGreaterEqual((end - at_wall) * DT, 19.0, (at_wall, end))
        self.assertLess((end - at_wall) * DT, 40.0, (at_wall, end))
        self.assertIn('7 evasions in a row (the old end after 7)', self.record(lines))

    def test_the_openmw_rule_never_gives_a_blocked_travel_up(self):
        lines = self.run_bench(['ambient travelend openmw', 'wall x 400', 'travel %d 1000 0 0' % WALKER,
                                'frames 1200 %s' % DT, 'ambient', 'ambient list'])
        self.assertIsNone(self.ended(lines), [l for l in lines if l.startswith('pkg ')][-5:])
        self.assertIn(' travel NOT-ENDED (running): reference %d ' % WALKER, self.record(lines))
        evasions, gave_up = self.counts(lines)
        self.assertEqual(gave_up, 0)
        self.assertGreaterEqual(evasions, 20)
        self.assertTrue(any('Ambient: travelend openmw (default old, not saved)' in l for l in lines))
        self.assertTrue(any('evasions in a row of' in l for l in lines if l.startswith('con ')))

    def test_the_end_rule_answers_and_refuses_another_word(self):
        lines = self.run_bench(['ambient travelend', 'ambient travelend openmw', 'ambient travelend old',
                                'ambient travelend never'])
        said = [l.split(' ', 2)[2] for l in lines if l.startswith('con ') and 'travelend' in l]
        self.assertEqual([s.split(':')[1].strip() for s in said[:3]],
                         ['travelend old (default old, not saved)', 'travelend openmw (default old, not saved)',
                          'travelend old (default old, not saved)'])
        self.assertEqual(said[3], 'Ambient: travelend openmw or old')

    @staticmethod
    def reached(lines):
        """The frame the walker first stood at the wall (game x 400: its trace's first think at map x 89 or more, its
        half width short of 100)."""
        for l in lines:
            m = re.match(r'con (\d+) trace .* ai (?:before|after) .*?; at (-?[\d.]+) ', l)
            if m and float(m.group(2)) >= 89.0:
                return int(m.group(1))
        return None


if __name__ == '__main__':
    unittest.main()
