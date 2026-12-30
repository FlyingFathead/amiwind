# SPDX-License-Identifier: GPL-2.0-or-later
"""Linux-only Pit fixtures. Run inside the reviewer/worker Docker container."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / 'engine' / 'aga' / 'src'

@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class PitLink(unittest.TestCase):
    def test_pit_trials(self):
        combat = ['aw_duel_host.c', 'aw_combat_rules.c', 'mathlib.c']
        wire = combat + ['aw_pit_wire.c']
        scene = ['aw_arena.c', 'aw_mappath.c', 'aw_format.c']
        cases = {
            'aga_arena_test.c': scene + ['mathlib.c'],
            'aga_duel_host_test.c': combat,
            'aga_pit_trace_test.c': combat + ['aw_pit_trace.c'],
            'aga_pit_show_test.c': combat + ['aw_pit_show.c', 'aw_format.c'],
            'aga_pit_wire_test.c': wire,
            'aga_pit_game_test.c': scene + wire + ['aw_pit_trace.c', 'aw_pit_show.c'],
        }
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / 'trial'
            for name, sources in cases.items():
                with self.subTest(fixture=name):
                    flags = [] if name == 'aga_arena_test.c' else ['-DAW_PIT_LINK=1']
                    subprocess.run(['cc', '-std=c99', '-D_GNU_SOURCE', *flags,
                                    '-O1', '-Wall', '-Wno-unused-parameter', '-ffunction-sections',
                                    '-fdata-sections','-Wl,--gc-sections', '-fsanitize=undefined',
                                    '-fno-sanitize-recover=all', '-I', str(SRC), str(TESTS/name),
                                    *[str(SRC/f) for f in sources], '-lm', '-o', str(exe)], check=True)
                    subprocess.run([str(exe)], check=True, timeout=15)

if __name__ == '__main__':
    unittest.main()
