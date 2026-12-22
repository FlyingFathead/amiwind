"""The renderer's row and column tables sized for 320 x 256 (ENGINE-STATIC-BUFFER-AUDIT-75 A1).

engine/aga/src/r_shared.h MAXWIDTH x MAXHEIGHT sizes the sprite and see-through span tables, the edge lists, the scan
line tables and the sine tables (1600 x 1280 before: 51,200 bytes more held for the whole game). What makes the
smaller tables safe is held here:
- the sprite and see-through edge walkers fill at most one table entry per view row, also for an outline a rounding
  step outside the view or one that zigzags (tests/aga_span_walkers_test.c, on the real files, under the address
  checker), and give the same entries as before for a convex outline inside the view;
- the build stops when the base screen (vid_amiga.c BASEWIDTH x BASEHEIGHT) or the underwater view (d_iface.h
  WARP_WIDTH x WARP_HEIGHT) does not fit the tables;
- a larger screen at run time falls back to the base size with a console line, never a stop.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


def text(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def define(source, name):
    match = re.search(r'^#define\s+%s\s+(\d+)\s*$' % name, source, re.M)
    if not match:
        raise AssertionError('no #define %s' % name)
    return int(match.group(1))


def error_block(source, first):
    """the #if ... #error ... #endif block whose condition starts with FIRST"""
    match = re.search(r'^#if %s.*?^#endif\n' % re.escape(first), source, re.M | re.S)
    if not match:
        raise AssertionError('no #if %s block' % first)
    return match.group(0)


def preprocesses(unit):
    """True when cc's preprocessor takes UNIT, False when an #error stops it (its message is checked by the caller)"""
    result = subprocess.run(['cc', '-E', '-x', 'c', '-'], input=unit, capture_output=True, text=True)
    return result.returncode == 0, result.stderr


@unittest.skipIf(os.name == 'nt', 'native fixtures run in Docker')
@unittest.skipUnless(shutil.which('cc'), 'requires a C compiler')
class SpanWalkerTests(unittest.TestCase):
    """The walkers of the sprite pass and the see-through pass on the real files: one entry per view row at most."""

    def run_fixture(self, defines=()):
        import test_aga_native_source as native
        native.NativeSourceTests.compile_run(self, 'aga_span_walkers_test.c', [], defines=list(defines),
                                             cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_sprite_walkers_fill_each_view_row_once(self):
        self.run_fixture()

    def test_see_through_walkers_fill_each_view_row_once(self):
        self.run_fixture(['WALK_FENCE'])

    def test_the_left_walkers_clamp_their_rows_and_every_walker_goes_down_only(self):
        for name, function, left in (('d_sprite.c', 'void D_SpriteScanLeftEdge (void)', True),
                                     ('d_sprite.c', 'void D_SpriteScanRightEdge (void)', False),
                                     ('d_fence.c', 'static void FenceScanLeftEdge (void)', True),
                                     ('d_fence.c', 'static void FenceScanRightEdge (void)', False)):
            source = text(name)
            body = source[source.index(function):]
            body = body[:body.index('\n}\n')]
            lines = [line.strip() for line in body.splitlines()]
            with self.subTest(function=function):
                self.assertIn('ENGINE-STATIC-BUFFER-AUDIT-75 A1', source)
                if left:
                    self.assertIn('ceil (r_refdef.fvrecty_adj)', body)
                    self.assertIn('ceil (r_refdef.fvrectbottom_adj)', body)
                    self.assertIn('if (vbottom > vlast)', lines)
                    self.assertIn('if (vtop < vfirst)', lines)
                steps = [k for k, line in enumerate(lines) if line == 'vtop = vbottom;']
                self.assertEqual(len(steps), 1)
                self.assertTrue(lines[steps[0] - 1].startswith('if (vbottom > vtop)'), lines[steps[0] - 1])


class TableSizeTests(unittest.TestCase):
    """The limit itself, and the build stopping on a base or underwater size that does not fit."""

    def test_the_tables_are_sized_for_320_by_256(self):
        shared = text('r_shared.h')
        self.assertEqual((define(shared, 'MAXWIDTH'), define(shared, 'MAXHEIGHT')), (320, 256))
        self.assertEqual(define(text('d_ifacea.h'), 'MAXHEIGHT'), 256)
        self.assertIn('ENGINE-STATIC-BUFFER-AUDIT-75 A1', shared)

    @unittest.skipUnless(shutil.which('cc'), 'requires a C compiler')
    def test_the_build_stops_when_the_base_or_underwater_size_does_not_fit(self):
        shared = text('r_shared.h')
        limits = '#define MAXWIDTH %d\n#define MAXHEIGHT %d\n' % (define(shared, 'MAXWIDTH'),
                                                                   define(shared, 'MAXHEIGHT'))
        vid, modech, iface = text('vid_amiga.c'), text('d_modech.c'), text('d_iface.h')
        cases = (
            ('BASEWIDTH', 'BASEHEIGHT', error_block(vid, 'BASEWIDTH'),
             (define(vid, 'BASEWIDTH'), define(vid, 'BASEHEIGHT'))),
            ('WARP_WIDTH', 'WARP_HEIGHT', error_block(modech, 'WARP_WIDTH'),
             (define(iface, 'WARP_WIDTH'), define(iface, 'WARP_HEIGHT'))),
        )
        for wide, high, block, real in cases:
            self.assertIn('#error', block)
            for size, fits in ((real, True), ((320, 200), True), ((320, 256), True), ((321, 200), False),
                               ((320, 257), False), ((640, 512), False)):
                with self.subTest(names=wide, size=size):
                    ok, stderr = preprocesses(limits + '#define %s %d\n#define %s %d\n' % (wide, size[0], high, size[1])
                                              + block)
                    self.assertEqual(ok, fits, stderr)
                    if not fits:
                        self.assertIn('does not fit the renderer', stderr)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in Docker')
@unittest.skipUnless(shutil.which('cc'), 'requires a C compiler')
class ScreenFallbackTests(unittest.TestCase):
    """vid_amiga.c VID_FitRendererTables, compiled from the engine text: a screen past the tables becomes the base size
    with one console line; the game goes on (no Sys_Error)."""

    def test_a_larger_screen_falls_back_to_the_base_size(self):
        vid = text('vid_amiga.c')
        shared = text('r_shared.h')
        match = re.search(r'^static int VID_FitRendererTables \(int \*width, int \*height\)\n\{.*?^\}\n', vid,
                          re.M | re.S)
        self.assertIsNotNone(match, 'VID_FitRendererTables not found')
        function = match.group(0)
        self.assertNotIn('Sys_Error', function)
        unit = '\n'.join((
            '#include <assert.h>', '#include <stdarg.h>', '#include <stdio.h>', '#include <string.h>',
            '#define MAXWIDTH %d' % define(shared, 'MAXWIDTH'), '#define MAXHEIGHT %d' % define(shared, 'MAXHEIGHT'),
            '#define BASEWIDTH %d' % define(vid, 'BASEWIDTH'), '#define BASEHEIGHT %d' % define(vid, 'BASEHEIGHT'),
            'static int lines; static char last[256];',
            'static void Con_Printf (char *fmt, ...) { va_list a; va_start (a, fmt); vsnprintf (last, sizeof last, fmt, a);'
            ' va_end (a); lines++; }',
            function,
            'static void fits (int w, int h) { int a = w, b = h, n = lines;',
            '  assert (VID_FitRendererTables (&a, &b) == 0 && a == w && b == h && lines == n); }',
            'static void falls_back (int w, int h) { int a = w, b = h, n = lines; char want[64];',
            '  assert (VID_FitRendererTables (&a, &b) == 1 && a == BASEWIDTH && b == BASEHEIGHT && lines == n + 1);',
            '  snprintf (want, sizeof want, "%dx%d does not fit", w, h); assert (strstr (last, want));',
            '  snprintf (want, sizeof want, "(%dx%d): using %dx%d", MAXWIDTH, MAXHEIGHT, BASEWIDTH, BASEHEIGHT);',
            '  assert (strstr (last, want)); }',
            'int main (void) {',
            '  fits (BASEWIDTH, BASEHEIGHT); fits (320, 200); fits (MAXWIDTH, MAXHEIGHT); fits (1, 1);',
            '  falls_back (MAXWIDTH + 1, MAXHEIGHT); falls_back (MAXWIDTH, MAXHEIGHT + 1); falls_back (640, 512);',
            '  falls_back (1600, 1280); falls_back (0, 200); falls_back (320, 0); falls_back (-320, 200);',
            '  puts (last); return 0; }', ''))
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'fit.c', Path(tmp) / 'fit'
            source.write_text(unit, encoding='utf-8')
            build = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-fsanitize=address,undefined',
                                    '-fno-sanitize-recover=all', str(source), '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_the_start_fits_the_size_before_the_screen_and_the_tables_use_it(self):
        vid = text('vid_amiga.c')
        start = vid[vid.index('void\tVID_Init (unsigned char *palette)'):]
        fit = start.index('VID_FitRendererTables (&width, &height);')
        self.assertLess(start.index('width = BASEWIDTH;'), fit)
        self.assertLess(fit, start.index('OpenScreenTags'))
        self.assertLess(fit, start.index('vid.width = vid.conwidth = width;'))
        self.assertEqual(start.count('VID_FitRendererTables'), 1)


if __name__ == '__main__':
    unittest.main()
