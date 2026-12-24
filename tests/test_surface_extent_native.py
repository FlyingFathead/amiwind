# SPDX-License-Identifier: GPL-3.0-only
"""The engine's surface extent limit, compiled at the default and other tested values (ENGINE-SURFACE-EXTENT-67).

The limit is a compile-time build setting (engine/aga/src/aw_surfext.h, tools/surface_extent.py SUPPORTED): the load
check (model.c), the cache block's width and bytes (d_surf.c) and the lightmap scratch (r_surf.c) are sized from it.
Each tested value runs the real face decoder and the real surface cache; a value outside the tested ones does not
compile. No game data: synthetic faces and surfaces only.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import surface_extent  # noqa: E402

# the default and two larger values in every gate; the other tested values are the same code at other sizes
GATED = (256, 512, 1024)


@unittest.skipIf(os.name == 'nt', 'runtime fixtures run in Linux Docker')
@unittest.skipUnless(shutil.which('cc'), 'host C compiler required')
class SurfaceExtentNativeTests(unittest.TestCase):
    def test_tested_values_match_the_builder(self):
        text = (ROOT / 'engine/aga/src/aw_surfext.h').read_text(encoding='utf-8')
        for n in surface_extent.SUPPORTED:
            self.assertIn('AW_SURF_EXTENT != %d' % n, text)
        self.assertEqual(surface_extent.DEFAULT, 256)
        self.assertIn('#define AW_SURF_EXTENT 256', text)

    def test_cache_blocks_at_each_limit(self):
        for n in GATED:
            with self.subTest(limit=n):
                native.NativeSourceTests.compile_run(
                    self, 'aga_surface_extent_cache_test.c', [Path(native.SOURCE) / 'src/d_surf.c'],
                    defines=['AW_SURF_EXTENT=%d' % n], standard='gnu99',
                    cflags=['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_load_check_at_each_limit(self):
        for n in GATED:
            with self.subTest(limit=n):
                native.NativeSourceTests().compile_run(
                    'aga_surface_extent_load_test.c', [], defines=['AW_SURF_EXTENT=%d' % n],
                    cflags=['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_untested_value_does_not_compile(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'probe.c'
            src.write_text('#include "aw_surfext.h"\nint main(void){return AW_SURF_LIGHT_SIDE;}\n', encoding='utf-8')
            result = subprocess.run(['cc', '-DAW_SURF_EXTENT=320', '-I' + str(ROOT / 'engine/aga/src'), str(src),
                                     '-o', str(Path(tmp) / 'probe')], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('a tested value only', result.stderr)

    def test_every_site_follows_the_header(self):
        src = ROOT / 'engine/aga/src'
        self.assertIn('s->extents[i] > AW_SURF_EXTENT', (src / 'model.c').read_text(encoding='utf-8'))
        d_surf = (src / 'd_surf.c').read_text(encoding='utf-8')
        self.assertIn('width > AW_SURF_EXTENT', d_surf)
        self.assertIn('size > AW_SURF_BLOCK_BYTES', d_surf)
        self.assertIn('blocklights[AW_SURF_LIGHT_SIDE*AW_SURF_LIGHT_SIDE]', (src / 'r_surf.c').read_text(encoding='utf-8'))
        for name in ('model.c', 'd_surf.c', 'r_surf.c'):
            self.assertIn('#include "aw_surfext.h"', (src / name).read_text(encoding='utf-8'), name)


if __name__ == '__main__':
    unittest.main()
