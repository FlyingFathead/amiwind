# SPDX-License-Identifier: GPL-3.0-only
"""Main's roll of the global Random100 (MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69).

The game's global script Main (Morrowind.esm) begins "if ( MenuMode == 0 ) Set Random100 to Random, 101": on every
frame outside the menus Random100 takes a new roll of 0 to 100 (OpenMW 0.51: mwscript/globalscripts.cpp addStartup runs
Main always, engine.cpp runs the global scripts on every frame of a game, miscextensions.cpp OpRandom rolls below its
limit). AmiWind does Main's other steps with its own code; until v0.0.73 nothing made this roll, so Random100 read its
start value 0 for ever, and Bloodmoon's totemScript (the one script of the three masters that reads it: the bears come
at a sleep only when the roll is 10 or less) brought them at every sleep. Now the script host rolls it before any
script runs on each frame (aw_mwhost.c random100_roll, aw_mwvm.c AW_MwvmMainRoll), not while the scripts' MenuMode
reads 1 (the rest window included, as the original's rest window is a menu: OpenMW GM_Rest).

The behaviour runs natively: a synthetic master compiled by the builder's own compiler and writer, the real interpreter
(aw_mwvm.c) and aw_mwhost.c's own random100_roll cut out of the file into a slice (tests/aga_mwhost_random100_test.c).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change there is no random100_roll,
the harness's stand-in rolls nothing, Random100 stays 0 and the bears come at every sleep."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript.codegen import SCRIPT_VOLATILE  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob  # noqa: E402

SCRIPTS = {
    # Bloodmoon's totemScript with the totem carried and the player under level 20 (one bear); its message box left out
    'TotemTest': '''Begin TotemTest

short bearchance
short beardist
short placebear
short temp

if ( GetPCSleep != 1 )
\treturn
\tset beardist to 0
\tset placebear to 0
endif

set bearchance to Random100

if ( bearchance > 10 )
\treturn
endif

set placebear to 1

set temp to placebear
set beardist to ( beardist + 128 )

while ( temp != 0 )
\tPlaceAtPC bm_bear_test 1 beardist 1
\tset temp to ( temp - 1 )
endwhile

WakeUpPC

End TotemTest
''',
    # reads only another global: it must stay asleep while nothing it reads changes
    'QuietTest': '''Begin QuietTest
if ( OtherFlag == 1 )
\tset OtherSeen to 1
endif
End QuietTest
''',
}
ROLL = 'static void random100_roll(void){'
FIRST = 'static int random100_global=-2;'


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-random100-'))
    try:
        # Random100 as Morrowind.esm has it: a short, 0 at the start
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('Random100', 's', 0), glob('OtherFlag', 's', 0),
               glob('OtherSeen', 's', 0)]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
        out.append(record('NPC_', sub('NAME', 'bm_bear_test'), sub('FNAM', 'Bear')))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog), {'ops_per_run': 500})
        return prog, comp, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(path):
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8', errors='replace'), flags=re.S)


def roll_slice(host):
    """aw_mwhost.c's roll: same_id, then from FIRST to the end of random100_roll; '' when the engine has none."""
    if ROLL not in host or FIRST not in host:
        return ''
    start = host.index(FIRST)
    end = host.index('\n}\n', host.index(ROLL)) + 3
    return ('/* cut from aw_mwhost.c by tests/test_mwscript_main_random100.py */\n'
            + function(host, 'static int same_id(const char *a,const char *b){') + host[start:end])


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class MainRollNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, cls.comp, raw = compiled()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-random100-native-'))
        (cls.tmp / 'test.awm').write_bytes(raw)
        piece = roll_slice((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'))
        (cls.tmp / 'random100_slice.c').write_text(piece, encoding='utf-8')
        cmd = [COMPILER, '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-parameter', '-Wshadow',
               '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(cls.tmp), '-I' + str(SRC),
               str(ROOT / 'tests/aga_mwhost_random100_test.c'), str(SRC / 'aw_mwvm.c'), '-lm',
               '-o', str(cls.tmp / 'random100')] + (['-DHAVE_RANDOM100_ROLL'] if piece else [])
        built = subprocess.run(cmd, capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        index = cls.prog.scripts.index
        run = subprocess.run([str(cls.tmp / 'random100'), str(cls.tmp / 'test.awm'),
                              str(cls.prog.globals.index['random100']), str(index['totemtest']),
                              str(index['quiettest'])], capture_output=True, text=True, timeout=120)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.out = run.stdout

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def numbers(self, pattern):
        found = re.search(pattern, self.out, re.M)
        self.assertIsNotNone(found, self.out)
        return [int(v) for v in found.groups()]

    def test_the_scripts_compile_whole(self):
        names = {c.name.casefold(): c for c in self.comp}
        self.assertEqual((names['totemtest'].notyet, names['quiettest'].notyet), ([], []))
        self.assertTrue(names['totemtest'].flags & SCRIPT_VOLATILE)     # GetPCSleep: it runs every frame
        self.assertFalse(names['quiettest'].flags & SCRIPT_VOLATILE)    # a global only: it runs when the state moves
        self.assertNotIn('warn', self.out)

    def test_every_frame_outside_the_menus_rolls_0_to_100(self):
        self.assertEqual(self.numbers(r'^start (-?\d+)$'), [0])            # the file's start value
        low, high, distinct, changes, zeros, total = self.numbers(
            r'^outside frames 2000 min (-?\d+) max (-?\d+) distinct (\d+) changes (\d+) zeros (\d+) sum (-?\d+)$')
        # the old engine: 0 on every frame (min 0, max 0, one value, no change)
        self.assertEqual((low, high, distinct), (0, 100, 101))           # Random, 101: 0 to 100, every one of them
        self.assertGreaterEqual(changes, 1900)                           # a new roll each frame (a repeat: 1 in 101)
        self.assertLess(zeros, 60)
        self.assertTrue(45 <= total / 2000 <= 55, total)                 # an even spread: about 50 on average

    def test_the_roll_wakes_no_quiet_script(self):
        # the roll moves no state generation: QuietTest (a global only) sleeps through all 2,000 frames, TotemTest
        # (VOLATILE) runs on each; a roll that woke the quiet scripts would run QuietTest 2,000 times more
        self.assertEqual(self.numbers(r'^outside runs (\d+) quiet-skips (\d+)$'), [2000, 2000])

    def test_no_roll_while_a_menu_is_open(self):
        self.assertEqual(self.numbers(r'^menu frames 200 changes (\d+) rolls (\d+)$'), [0, 0])

    def test_the_roll_before_the_rest_window_decides_each_sleep(self):
        sleeps, bears, wakes, expected, mismatched, several = self.numbers(
            r'^sleeps (\d+) bears (\d+) wakes (\d+) expected (\d+) mismatched (\d+) several (\d+)$')
        self.assertEqual((sleeps, mismatched, several), (1000, 0, 0))   # bears exactly when that roll was 10 or less
        self.assertEqual((bears, wakes), (expected, expected))
        # 11 in 101 (about 109 of 1,000); the old engine: 1,000 of 1,000
        self.assertTrue(50 <= expected <= 180, expected)

    def test_one_roll_a_frame_outside_the_menus(self):
        rolls, outside = self.numbers(r'^rolls (\d+) outside (\d+)$')
        self.assertEqual(outside, 4002)
        self.assertEqual(rolls, outside)

    def test_new_game_starts_from_the_start_value_and_rolls_again(self):
        start, changes, low, high = self.numbers(
            r'^new game (-?\d+) then 20 frames changes (\d+) min (-?\d+) max (-?\d+)$')
        self.assertEqual(start, 0)
        self.assertGreaterEqual(changes, 18)
        self.assertTrue(0 <= low <= high <= 100, (low, high))


class MainRollWiringTests(unittest.TestCase):
    def test_the_roll_runs_before_any_script_each_tick(self):
        tick = function(code(SRC / 'aw_mwhost.c'), 'void AW_MwscriptTick(float dt){')
        self.assertLess(tick.index('if(!load())return;'), tick.index('random100_roll();'))
        self.assertLess(tick.index('time_sync();'), tick.index('random100_roll();'))
        self.assertLess(tick.index('random100_roll();'), tick.index('AW_MwvmTick(dt,player);'))

    def test_the_roll_finds_the_global_by_name_and_rolls_below_101(self):
        roll = function(code(SRC / 'aw_mwhost.c'), ROLL)
        self.assertIn('same_id(global_names+global_offsets[g],"Random100")', roll)
        self.assertIn('AW_MwvmMainRoll(random100_global,101);', roll)

    def test_the_interpreter_roll_follows_menumode_and_moves_no_generation(self):
        main = function(code(SRC / 'aw_mwvm.c'), 'int AW_MwvmMainRoll(int global,int32_t limit){')
        self.assertIn('h->menu_mode()', main)
        self.assertIn('roll(limit)', main)                               # the scripts' own Random generator
        self.assertIn('short16(', main)                                  # a short global keeps 16 bits, as SETGS
        self.assertNotIn('generation', main)
        self.assertIn('int AW_MwvmMainRoll(int global,int32_t limit);', (SRC / 'aw_mwvm.h').read_text(encoding='utf-8'))

    def test_the_status_shows_it(self):
        status = function(code(SRC / 'aw_mwhost.c'), 'static void status_counts(void){')
        self.assertIn("Random100 (Main's roll outside the menus)", status)


if __name__ == '__main__':
    unittest.main()
