# SPDX-License-Identifier: GPL-2.0-or-later
"""HEART-CHAMBER-FPS-NO-FOG-75: the largest side, in pixels, of one particle of a placed flame as a saved setting.

aw_static_flame_pixels (saved, default 64; dbg flame pixels N): AW_StaticFlamesDraw (aw_guard_torch.c) reads it once a
frame (static_flame_cap: 8..64, out of range the nearest end, not a number 64) and gives it to every shaped flame's
particles in place of the fixed 64; the small three-particle flames keep their own 48 under it. A held light
(AW_HeldFlameDraw) keeps its own sizes. At the default every flame draws as before.

tests/aga_flame_cap_test.c draws placed flames near the eye with the real AW_StaticFlamesDraw over an opaque flame
texture and reads back the pixels written, at the default, 32, the ends and a held light."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'


def read(name):
    return (SRC / name).read_text(encoding='latin-1')


def body(text, head):
    part = text[text.index(head):]
    return part[:part.index('\n}\n')]


class StaticFlamePixels(unittest.TestCase):
    def test_the_cap_is_read_by_the_placed_flames_only(self):
        native.NativeSourceTests.compile_run(
            self, 'aga_flame_cap_test.c', [SRC / n for n in ('aw_guard_torch.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'])

    def test_setting_is_saved_64_by_default_and_registered(self):
        torch = read('aw_guard_torch.c')
        self.assertIn('cvar_t aw_static_flame_pixels={"aw_static_flame_pixels","64",true};', torch)
        self.assertIn('Cvar_RegisterVariable(&aw_static_flame_pixels);', body(torch, 'void AW_GuardTorchInit(void)\n{'))
        cap = body(torch, 'static int static_flame_cap(void)\n{')
        self.assertIn('if(!(v<64))return 64;', cap)
        self.assertIn('if(!(v>=8))return 8;', cap)

    def test_placed_flames_take_it_held_lights_keep_theirs(self):
        torch = read('aw_guard_torch.c')
        draw = body(torch, 'void AW_StaticFlamesDraw(void)\n{')
        self.assertIn('cap=static_flame_cap();small=cap<48?cap:48;', draw)
        self.assertIn(',core,cap,shape[1]/2.7f,2,96);', draw)
        self.assertIn(',core,small,scale<2.5f?scale:2.5f,2,96);', draw)
        self.assertNotIn(',core,64,', draw)
        self.assertNotIn(',core,48,', draw)
        held = body(torch, 'void AW_HeldFlameDraw(const vec3_t origin,const float shape[4],int view)\n{')
        self.assertIn(',core,64,shape[2]/2.7f,2,96);', held)
        self.assertNotIn('static_flame_cap', held)

    def test_catalogue_names_the_setting(self):
        table = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertRegex(table, re.compile(r'^VIDEO\|flame pixels\|aw_static_flame_pixels\|\[8\.\.64 pixels; no argument '
                                           r'shows it\] .*\(saved; default 64\)', re.M))
        self.assertIn('`dbg flame pixels`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('| `dbg flame pixels` |',
                      (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
