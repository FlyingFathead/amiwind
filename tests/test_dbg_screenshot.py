# SPDX-License-Identifier: GPL-3.0-only
"""dbg screenshot and dbg logtofile (engine/aga/src/aw_shotlog.c; MACRO-SHOT-AND-DONE-NOTIFY-74,
DBG-LOGTOFILE-SEGMENTS-74): the rules natively (tests/aga_shotlog_test.c: the place line's every field, names, folders,
the buffered segments, off, quit and a fatal error), and the engine's wiring: off costs one pointer test a print and one
flag test a frame, the log is closed at quit and at a fatal error, both commands are in the dbg catalogue, its page and
the debug-cost page, and the macro docs show them as script steps."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-Wall', '-Wshadow', '-Wno-unused-function', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_place_line_names_folders_and_segments(self):
        native.NativeSourceTests().compile_run('aga_shotlog_test.c', [SRC / 'aw_shotlog.c'], cflags=UBSAN)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'requires the Linux linker wrapper')
    def test_export_disk_changed_after_readback(self):
        # EDITOR-DISK-SWAP-WRONG-DISK-77: 1 another scratch file on the second disk, 2 and the destination's name,
        # 3 a scratch file with the first disk's bytes (the same name and bytes, another file); each with the first
        # disk back as it was left, and with its left scratch file rewritten in place before the retry; 4 another file
        # put in the scratch file's place as the export closes it
        for mode in (1, 2, 3):
            for retry in (0, 1):
                with self.subTest(second_disk=('other scratch', 'destination exists', 'same bytes')[mode - 1],
                                  left_file=('as left', 'rewritten in place')[retry]):
                    native.NativeSourceTests().compile_run(
                        'aga_shotlog_test.c', [SRC / 'aw_shotlog.c'],
                        cflags=UBSAN + ['-DAW_EXPORT_SWAP=%d' % mode, '-DAW_EXPORT_RETRY=%d' % retry,
                                        '-Wl,--wrap=fclose'])
        with self.subTest(second_disk='replaced at the close'):
            native.NativeSourceTests().compile_run(
                'aga_shotlog_test.c', [SRC / 'aw_shotlog.c'],
                cflags=UBSAN + ['-DAW_EXPORT_SWAP=4', '-Wl,--wrap=fclose,--wrap=close'])


class Wiring(unittest.TestCase):
    def test_off_costs_one_test_a_print_and_one_a_frame(self):
        console = code('console.c')
        self.assertIn('void\t(*aw_logtofile_print)(const char *msg);', console)
        printf = console[console.index('void Con_Printf (char *fmt, ...)'):console.index('void Con_DPrintf')]
        # a reply asked for with the stream off, and every print with it on: the one pointer test each
        self.assertEqual(printf.count('if (aw_logtofile_print)'), 2)
        host = code('host.c')
        self.assertRegex(host, r'AW_RemotePoll \(\)\);[^\n]*\n\s*if \(aw_logtofile_open\)\s*AW_LogToFileFrame \(\);')
        shutdown = host[host.index('void Host_Shutdown(void)'):]
        self.assertLess(shutdown.index('AW_LogToFileQuit ();'), shutdown.index('Host_WriteConfiguration ();'))
        amiga = code('sys_amiga.c')
        error = amiga[amiga.index('void Sys_Error (char *error, ...)'):]
        self.assertLess(error.index('AW_LogToFileFatal(text);'), error.index('Host_Shutdown();'))
        self.assertIn('AW_ShotLogInit();', code('aw_debug.c'))
        # the shot's GLOBAL is the one the debug HUD shows (aw_hud.c view_source), never a conversion of its own
        self.assertIn('int AW_HudViewSource(const float *local,float *world) {return view_source(local,world);}',
                      code('aw_hud.c'))
        self.assertIn('have_global=AW_HudViewSource(p->v.origin,global);', code('aw_shotlog.c'))
        self.assertRegex((ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'), r'\baw_shotlog\.c\b')
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        self.assertLessEqual({'engine/aga/src/aw_shotlog.c', 'engine/aga/src/aw_shotlog.h',
                              'tests/aga_shotlog_test.c', 'tests/test_dbg_screenshot.py'}, listed)

    def test_nothing_held_while_off(self):
        shotlog = code('aw_shotlog.c')
        # the buffer is allocated at the open and freed at the close: no static buffer of its size
        self.assertNotRegex(shotlog, r'static char [a-z_]+\[AW_SHOTLOG_BUFFER\]')
        self.assertIn('AW_TryMalloc(AW_SHOTLOG_BUFFER)', shotlog)
        # nothing switches it on but the command: no setting, nothing saved
        self.assertNotIn('Cvar_RegisterVariable', shotlog)

    def test_catalogue_page_and_cost_row(self):
        rows = [l.split('|') for l in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if l.count('|') == 3]
        by_words = {r[1]: r for r in rows}
        self.assertEqual(by_words['screenshot'][2], 'aw_screenshot')
        self.assertEqual(by_words['logtofile'][2], 'aw_logtofile')
        for words in ('screenshot', 'logtofile'):
            self.assertIn('cost', by_words[words][3])
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg screenshot`', page)
        self.assertIn('`dbg logtofile`', page)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('`dbg screenshot [NAME]`, `dbg logtofile NAME`', cost)
        for doc in ('docs/FS-UAE-DEVELOPMENT.md', 'tests/macros/README.md', 'docs/DEBUG_OVERLAYS.md'):
            text = (ROOT / doc).read_text(encoding='utf-8')
            self.assertIn('dbg screenshot', text, doc)
            self.assertIn('dbg logtofile', text, doc)


if __name__ == '__main__':
    unittest.main()
