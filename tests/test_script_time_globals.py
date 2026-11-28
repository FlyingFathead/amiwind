# SPDX-License-Identifier: GPL-3.0-only
"""The scripts' time globals follow the game clock (MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69).

GameHour, DaysPassed, Day, Month and Year are the game clock's in the original: the clock writes them whenever it
moves, and a script's or the console's write of one of them moves the clock (OpenMW 0.51
apps/openmw/mwworld/datetimemanager.cpp advanceTime, updateGlobalFloat, updateGlobalInt). Nothing in the engine wrote
them, so every script read the file's start values for ever (GameHour 9): lookoutScript's night test (GameHour under 22
and over 4 returns) never passed and Fargoth never walked to his hiding place; 28 scripts of the three masters read
GameHour. Now the script host syncs them before any script runs (aw_mwhost.c time_sync), writing the clock's values
once a game minute.

The behaviour runs natively: a synthetic master compiled by the builder's own compiler and writer, the real interpreter
(aw_mwvm.c), the real clock (aw_clock.c, aw_state.c), and aw_mwhost.c's own time_sync cut out of the file into a slice
(tests/aga_mwhost_time_test.c). AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the
change there is no time_sync, the harness's stand-in syncs nothing, and the night is never seen."""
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
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, cell_exterior  # noqa: E402

SCRIPTS = {
    # lookoutScript's own night test, then what it saw (whole numbers and the hour)
    'NightWalk': '''Begin NightWalk
short state
short nights
short seenday
short seenmonth
short seendays
float seenhour
set seenday to Day
set seenmonth to Month
set seendays to DaysPassed
set seenhour to GameHour
if ( GameHour < 22 )
    if ( GameHour > 4 )
        return
    endif
endif
if ( state == 0 )
    set state to 1
    set nights to nights + 1
    set WalkStarted to 1
endif
End''',
    'ClockMover': '''Begin ClockMover
if ( MoveClock == 1 )
    set GameHour to 23.5
    set MoveClock to 0
elseif ( MoveClock == 2 )
    set DaysPassed to 10
    set MoveClock to 0
elseif ( MoveClock == 3 )
    set Day to 40
    set MoveClock to 0
endif
End''',
}
WALKER, MOVER = 600, 601
SYNC = 'static void time_sync(void){'
FIRST = '#define TIME_GLOBALS 5'


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-time-globals-'))
    try:
        out = [record('TES3', sub('HEDR', b'\0' * 300)),
               # the masters' own types and start values (Morrowind.esm; DaysPassed is Tribunal's)
               glob('GameHour', 'f', 9.0), glob('Month', 's', 7), glob('Day', 's', 16), glob('Year', 's', 427),
               glob('DaysPassed', 's', 1), glob('MoveClock', 's', 0),
               # lookoutScript's own sign of the walk (its fargothwalk): an effect, so the reader is attached
               glob('WalkStarted', 's', 0)]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
        out += [record('ACTI', sub('NAME', 'walk_test'), sub('SCRI', 'NightWalk')),
                record('ACTI', sub('NAME', 'mover_test'), sub('SCRI', 'ClockMover'))]
        out.append(cell_exterior(0, 0, [(WALKER, 'walk_test', (0, 0, 0)), (MOVER, 'mover_test', (8, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog), {'ops_per_run': 500})
        return prog, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def time_slice(host):
    """aw_mwhost.c's time sync: its tables and helpers (from FIRST to the end of time_sync) and same_id; '' when the
    engine has none."""
    if SYNC not in host or FIRST not in host:
        return ''
    start = host.index(FIRST)
    end = host.index('\n}\n', host.index(SYNC)) + 3
    return ('/* cut from aw_mwhost.c by tests/test_script_time_globals.py */\n'
            + function(host, 'static int same_id(const char *a,const char *b){') + host[start:end])


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class TimeGlobalsNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, raw = compiled()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-time-globals-native-'))
        (cls.tmp / 'test.awm').write_bytes(raw)
        piece = time_slice((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'))
        (cls.tmp / 'time_slice.c').write_text(piece, encoding='utf-8')
        cmd = [COMPILER, '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-parameter',
               '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(cls.tmp), '-I' + str(SRC),
               str(ROOT / 'tests/aga_mwhost_time_test.c'), str(SRC / 'aw_mwvm.c'), str(SRC / 'aw_clock.c'),
               str(SRC / 'aw_state.c'), '-lm', '-o', str(cls.tmp / 'time')] + (['-DHAVE_TIME_SYNC'] if piece else [])
        built = subprocess.run(cmd, capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([str(cls.tmp / 'time'), str(cls.tmp / 'test.awm'), str(WALKER),
                              str(cls.prog.globals.index['moveclock'])], capture_output=True, text=True, timeout=120)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.out = run.stdout.splitlines()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def seen(self, phase):
        """(state, nights, Day, Month, DaysPassed, GameHour) NightWalk saw, and the clock (days, hours)"""
        line = next(l for l in self.out if l.startswith(phase + ' '))
        words = line[len(phase) + 1:].split()
        return words[:6], words[7:9]

    def test_the_scripts_read_the_clock(self):
        self.assertIn('attached 2', self.out)
        self.assertFalse([l for l in self.out if l.startswith('warn')], self.out)
        # 09:00 of the first day: the file's own start values, now the clock's
        self.assertEqual(self.seen('morning'), (['0', '0', '16', '7', '1', '9.00'], ['0', '9.0000']))
        # the clock at 22:00: lookoutScript's night test passes and the walk starts (the old engine: 9 for ever)
        self.assertEqual(self.seen('night'), (['1', '1', '16', '7', '1', '22.00'], ['0', '22.0000']))
        # past midnight: the second day, 01:01
        self.assertEqual(self.seen('after midnight'), (['1', '1', '17', '7', '2', '1.02'], ['1', '1.0167']))

    def test_the_values_are_written_once_a_game_minute(self):
        # half a game minute changes nothing the scripts read (no wake of the quiet scripts); the next minute, once
        self.assertIn('half a minute: writes 0', self.out)
        self.assertIn('a minute: writes 1', self.out)

    def test_a_scripts_write_moves_the_clock(self):
        # set GameHour to 23.5: the clock's time of day, the day kept
        self.assertEqual(self.seen('hour written'), (['1', '1', '17', '7', '2', '23.50'], ['1', '23.5000']))
        # set DaysPassed to 10: nine days after the start (DaysPassed starts at 1), the date with them
        self.assertEqual(self.seen('days written'), (['1', '1', '25', '7', '10', '23.50'], ['9', '23.5000']))
        # set Day to 40: past Last Seed's 31 days into Hearthfire 9 (OpenMW setDay), 24 days after the start
        self.assertEqual(self.seen('day written'), (['1', '1', '9', '8', '25', '23.50'], ['24', '23.5000']))
        self.assertIn('moves 3', self.out)


class TimeGlobalsWiringTests(unittest.TestCase):
    def test_the_sync_runs_before_any_script_each_tick(self):
        host = code('aw_mwhost.c')
        tick = function(host, 'void AW_MwscriptTick(float dt){')
        self.assertLess(tick.index('chargen_sync();'), tick.index('time_sync();'))
        self.assertLess(tick.index('time_sync();'), tick.index('AW_MwvmTick(dt,player);'))

    def test_new_game_and_a_loaded_save_write_the_clock_in_afresh(self):
        host = code('aw_mwhost.c')
        self.assertIn('time_kept=0;', function(host, 'void AW_MwscriptNewGameReset(void){'))
        self.assertIn('time_kept=0;', function(host, 'static void script_import(const aw_ledger_t *l){'))

    def test_the_five_names_and_the_clock_setter(self):
        host = code('aw_mwhost.c')
        self.assertIn('{"GameHour","DaysPassed","Day","Month","Year"}', host)
        self.assertIn('AW_ClockSetDays((int)d);', function(host, SYNC))
        self.assertIn('int AW_ClockSetDays(int days);', (SRC / 'aw_clock.h').read_text(encoding='utf-8'))

    def test_the_status_shows_them(self):
        status = function(code('aw_mwhost.c'), 'static void status_counts(void){')
        self.assertIn('time globals (the clock', status)


if __name__ == '__main__':
    unittest.main()
