# SPDX-License-Identifier: GPL-2.0-or-later
"""dbg rcount 5 (PRISON-SHIP-RENDER-COST-56, engine/aga/src/aw_faceuse.c): where each face sent to be drawn ends, per
model: off the view, on no line of the picture, in no column, hidden, or seen.

tests/aga_face_use_test.c sends faces made for each of these ends through the real renderer, then whole views of the ship
test's cabin, where every number is compared with a second count made from the edge rows and the drawn spans, and the
picture with the one drawn without the counter, and more faces and places than a model's own numbers hold.
tests/aga_rcount_clock_test.c counts the clock reads of a frame, off, on and in a timed demo. The source checks keep the
counter out of the drawing and out of every timing while it is off."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402
from test_ship_draw import RENDERER, SRC, body, code_only, read  # noqa: E402


class FaceUse(unittest.TestCase):
    def frames(self, *flags):
        native.NativeSourceTests.compile_run(
            self, 'aga_face_use_test.c', [SRC / name for name in RENDERER + ('aw_faceuse.c',)],
            defines=['USE_FAST_RECIPROCAL=1', 'USE_ASM_SPANS=0', 'AW_FACE_USE=1'], cflags=list(flags))

    def test_every_face_ends_where_the_counter_says(self):
        self.frames('-O1', '-fno-strict-aliasing')      # as the engine is built (Makefile OPT_FLAGS)

    def test_the_same_under_the_address_and_undefined_behaviour_checks(self):
        self.frames('-fsanitize=address,undefined', '-fno-sanitize-recover=all')

    def test_off_costs_one_test_a_view_and_one_a_face_not_posted(self):
        header = read('aw_faceuse.h')
        self.assertIn('#define AW_FACE_ROWS(draw) do { if (aw_faceuse) (draw) = AW_FaceUseBegin (draw); } while (0)', header)
        self.assertIn('#define AW_FACE_OFF(on_view) do { if (aw_faceuse) AW_FaceUseOff (on_view); } while (0)', header)
        edge, draw = code_only(read('r_edge.c')), code_only(read('r_draw.c'))
        self.assertEqual(re.findall(r'AW_FACE_\w+|aw_faceuse\b(?!\.h)|AW_FaceUse\w*', edge), ['AW_FACE_ROWS'])
        self.assertIn('AW_FACE_ROWS (pdrawfunc);', code_only(body(read('r_edge.c'), 'void R_BeginEdgeFrame (void)\n{')))
        self.assertEqual(re.findall(r'AW_FACE_\w+|aw_faceuse\b(?!\.h)|AW_FaceUse\w*', draw), ['AW_FACE_OFF'] * 2)
        self.assertEqual(len(re.findall(r'if \(!r_edgemade\)\s*\{[^{}]*AW_FACE_OFF \(r_emitted\);\s*return;\s*\}', draw)), 2)

    def test_the_clock_is_read_once_a_frame_while_nothing_is_timed(self):
        """aw_rcount.c AW_RCountFrame itself, with its clocks counted: off, 1 to 5, in a timed demo, not connected."""
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ('devices', 'proto'):
                (Path(tmp) / folder).mkdir()
                (Path(tmp) / folder / 'timer.h').write_text('/* in the test */\n', encoding='utf-8')
            text = read('aw_rcount.c')
            self.assertEqual(text.count('#include "quakedef.h"\n'), 1)
            (Path(tmp) / 'aw_rcount_again.c').write_text(text.replace('#include "quakedef.h"\n', '\n'), encoding='latin-1')
            for flags in (('-O1',), ('-fsanitize=address,undefined', '-fno-sanitize-recover=all')):
                native.NativeSourceTests.compile_run(self, 'aga_rcount_clock_test.c', [], cflags=['-I' + tmp, *flags])

    def test_no_timer_and_no_other_line_beside_it(self):
        text = read('aw_rcount.c')
        frame = body(text, 'void AW_RCountFrame(void)\n{')
        self.assertIn('const int ends = on && aw_rcount_cvar.value == 5 && !cls.timedemo;', frame)
        self.assertRegex(frame, r'AW_FaceUseFrame\(ends, now\);\s*if \(ends\)\s*on = 0;\s*if \(!on\)')
        profile = body(text, 'static void rprof_frame(double now)\n{')
        self.assertRegex(profile, r'int on = aw_rcount_cvar\.value >= 3 [^;]*&& aw_rcount_cvar\.value != 5;')

    def test_console_row_and_page(self):
        rows = [line.split('|') for line in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()]
        row = [r for r in rows if r[:3] == ['DIAGNOSTICS', 'rcount', 'aw_rcount']]
        self.assertEqual(len(row), 1)
        self.assertIn("5 = where each model's faces end", row[0][3])
        page = (ROOT / 'docs' / 'performance' / 'RENDERER-COUNTERS.md').read_text(encoding='utf-8')
        self.assertIn('## Where the faces end (`dbg rcount 5`)', page)
        fields = re.findall(r'(\w+) %d', code_only(body(read('aw_faceuse.c'), 'static void report(void)\n{')))
        self.assertGreater(len(fields), 20)
        for field in set(fields) - {'at'}:
            self.assertIn('`%s' % field, page)


if __name__ == '__main__':
    unittest.main()
