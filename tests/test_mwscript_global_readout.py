# SPDX-License-Identifier: GPL-3.0-only
"""dbg mwscript global NAME [NAME ...] (DBG-GLOBAL-READOUT-73): each global of the compiled scripts by its id, its
value as the scripts read it, its type (short, long, float) and whether it moved from its start in the game data.

Until it, no console command printed a global with its type and start, so no session could show the global Random100
rolled outside the menus (MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69). The readout runs natively: a synthetic master compiled
by the builder's own compiler and writer, the real interpreter (aw_mwvm.c) and aw_mwhost.c's own global_readout and
global_number cut out of the file into a slice (tests/aga_mwhost_global_test.c). On an engine without them the slice
cannot be cut and the test fails. Here also: the console's route, the help row, the generated page, the docs and the
macro."""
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
from test_mwscript import record, sub, scpt, glob  # noqa: E402

SCRIPTS = {'SetTest': 'Begin SetTest\nset Random100 to 37\nset PCVampire to -70000\nEnd SetTest\n'}
FIRST = 'static void global_number(int type,uint32_t bits,char *out,int size){'
LAST = 'static void global_readout(void){'


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-global-'))
    try:
        # as Morrowind.esm has them: Random100 a short, GameHour a float, PCVampire a long (here)
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('Random100', 's', 0), glob('GameHour', 'f', 9.0),
               glob('PCVampire', 'l', 0)]
        out += [scpt(name, text) for name, text in SCRIPTS.items()]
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


def readout_slice(host):
    """aw_mwhost.c's readout: same_id, global_number and global_readout."""
    return ('/* cut from aw_mwhost.c by tests/test_mwscript_global_readout.py */\n'
            + function(host, 'static int same_id(const char *a,const char *b){') + function(host, FIRST)
            + function(host, LAST))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class ReadoutNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, cls.comp, raw = compiled()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-global-native-'))
        (cls.tmp / 'test.awm').write_bytes(raw)
        piece = readout_slice((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'))
        (cls.tmp / 'global_slice.c').write_text(piece, encoding='utf-8')
        cmd = [COMPILER, '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-parameter', '-Wshadow',
               '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(cls.tmp), '-I' + str(SRC),
               str(ROOT / 'tests/aga_mwhost_global_test.c'), str(SRC / 'aw_mwvm.c'), '-lm',
               '-o', str(cls.tmp / 'global')]
        built = subprocess.run(cmd, capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([str(cls.tmp / 'global'), str(cls.tmp / 'test.awm'),
                              str(cls.prog.scripts.index['settest'])], capture_output=True, text=True, timeout=120)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.out = run.stdout
        cls.lines = cls.out.splitlines()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def after(self, command):
        """The lines the readout printed for COMMAND."""
        at = self.lines.index('> ' + command) + 1
        end = next((i for i in range(at, len(self.lines)) if self.lines[i].startswith(('> ', 'number '))),
                   len(self.lines))
        return self.lines[at:end]

    def test_the_script_compiles_whole(self):
        self.assertEqual([c.notyet for c in self.comp if c.name.casefold() == 'settest'], [[]])
        self.assertNotIn('warn', self.out)

    def test_not_loaded_and_alone(self):
        self.assertEqual(self.after('aw_mwscript_status global Random100'),
                         ['dbg mwscript global: the scripts are not loaded'])
        alone = self.after('aw_mwscript_status global')
        self.assertEqual(len(alone), 1)
        self.assertTrue(alone[0].startswith('dbg mwscript global NAME [NAME ...]: '), alone)

    def test_each_name_one_line_with_its_type_at_the_start(self):
        self.assertEqual(self.after('aw_mwscript_status global Random100 GameHour PCVampire NoSuchThing'), [
            'dbg mwscript global: Random100 = 0 (short; its start in the game data)',
            'dbg mwscript global: GameHour = 9 (float; its start in the game data)',
            'dbg mwscript global: PCVampire = 0 (long; its start in the game data)',
            'dbg mwscript global: NoSuchThing: no such global'])

    def test_a_moved_value_names_its_start_and_the_case_is_the_game_datas(self):
        self.assertEqual(self.after('aw_mwscript_status global random100 GAMEHOUR pcvampire'), [
            'dbg mwscript global: Random100 = 37 (short; 0 at the start in the game data)',
            'dbg mwscript global: GameHour = 13.5 (float; 9 at the start in the game data)',
            'dbg mwscript global: PCVampire = -70000 (long; 0 at the start in the game data)'])
        self.assertEqual(self.after('aw_mwscript_status global GameHour'),
                         ['dbg mwscript global: GameHour = -0.25 (float; 9 at the start in the game data)'])

    def test_the_numbers_are_written_with_integers(self):
        got = [l for l in self.lines if l.startswith('number ')]
        self.assertEqual(got, ['number 0 37', 'number 1 -70000', 'number 2 30', 'number 2 13.5', 'number 2 0.125',
                               'number 2 0', 'number 2 1234567', 'number 2 past 4000000000',
                               'number 2 -past 4000000000'])


class ReadoutWiringTests(unittest.TestCase):
    def test_the_status_command_takes_the_word(self):
        status = function(code(SRC / 'aw_mwhost.c'), 'static void status(void){')
        self.assertIn('if(!Q_strcasecmp(a,"global")){global_readout();return;}', status)
        readout = function(code(SRC / 'aw_mwhost.c'), LAST)
        self.assertIn('AW_MwvmGlobalBits(found)', readout)
        self.assertIn('AW_MwvmGlobalStart(found)', readout)
        self.assertNotIn('%g', readout + function(code(SRC / 'aw_mwhost.c'), FIRST))   # no float formatting

    def test_the_console_routes_dbg_mwscript_global(self):
        console = code(SRC / 'aw_console.c')
        self.assertIn('if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"mwscript global")){', console)
        self.assertIn('strcpy(out+used," global");used+=7;', console)

    def test_help_page_docs_and_macro(self):
        cat = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        rows = [l for l in cat.splitlines() if l.startswith('AUDIO|mwscript global|aw_mwscript_status|')]
        self.assertEqual(len(rows), 1)
        self.assertIn('NAME [NAME ...]', rows[0])
        self.assertIn('`dbg mwscript global`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('`dbg mwscript global NAME [NAME ...]`',
                      (ROOT / 'docs/MWSCRIPT_BYTECODE.md').read_text(encoding='utf-8'))
        macro = (ROOT / 'tests/macros/mechanics/mwscript-functions/random100_global_readout.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('dbg mwscript global Random100 GameHour', macro)
        self.assertIn('waitfor line "dbg mwscript global: Random100 = "', macro)


if __name__ == '__main__':
    unittest.main()
