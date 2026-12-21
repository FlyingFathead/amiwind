# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the loading screen converter and the native UI together with synthetic art."""
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import prepare_ui
import test_aga_native_source as native


class LoadingGold(unittest.TestCase):
    palette = bytes(i for i in range(256) for _ in range(3))

    def packet(self, protected):
        # One source colour also checks short Pillow palettes and the pixel offset.
        art = Image.new('RGB', (320, 200), (46, 39, 21))
        return prepare_ui.background_packet(art, self.palette, protected, loading=True)

    def test_private_palette_preserves_ui_and_awb2_size(self):
        protected = {0, 12, 63, 128, 233, 236, 240, 253, 254, 255}
        packet = self.packet(protected)
        self.assertEqual(packet[:8], b'AWB2' + struct.pack('<HH', 320, 200))
        self.assertEqual(len(packet), 64776)
        colours = [packet[8+3*i:11+3*i] for i in range(256)]
        for i in protected:
            self.assertEqual(colours[i], bytes([i])*3)
        for rgb in ('e5d09a', '8f7747', '191711', 'e9ce87', 'c6a052', '987535'):
            self.assertIn(bytes.fromhex(rgb), colours)
        self.assertEqual({colours[i] for i in packet[776:]}, {bytes([46, 39, 21])})
        with self.assertRaisesRegex(ValueError, 'palette budget'):
            self.packet(set(range(250)))

    def test_converter_and_engine_hold_the_same_six_colours(self):
        # The engine finds the bar's colours in a loading picture's palette by RGB, so the two tables must be equal,
        # in the same order (label, border, empty track, highlight, body, shadow).
        source = (ROOT / 'engine' / 'aga' / 'src' / 'aw_ui.c').read_text(encoding='utf-8')
        table = re.search(r'static const byte loadbar_rgb\[LB_COLOURS\]\[3\]=\{(.*?)\};', source, re.S)
        self.assertIsNotNone(table)
        engine = tuple(tuple(int(v) for v in row.split(','))
                       for row in re.findall(r'\{\s*(\d+\s*,\s*\d+\s*,\s*\d+)\s*\}', table.group(1)))
        self.assertEqual(engine, prepare_ui.LOADING_COLOURS)
        self.assertEqual(engine, ((229, 208, 154), (143, 119, 71), (25, 23, 17),
                                  (233, 206, 135), (198, 160, 82), (152, 117, 53)))

    @unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'Linux host C fixture')
    def test_displayed_rgb_and_equal_margins(self):
        with tempfile.TemporaryDirectory() as tmp:
            gfx = Path(tmp) / 'gfx'
            gfx.mkdir()
            # Solid four-pixel skin in the same atlas layout as the original.
            (gfx / 'ui.awu').write_bytes(b'AWU1' + struct.pack('<HH', 64, 64) + bytes([63])*4096)
            for n, end in enumerate((254, 220)):
                protected = {0, 63} | set(range(end, 256))
                (gfx / f'loading{n:02d}.awb').write_bytes(self.packet(protected))
            src = ROOT / 'engine' / 'aga' / 'src'
            native.NativeSourceTests().compile_run(
                'aga_ui_test.c', [src / name for name in
                                 ('aw_ui.c', 'aw_intro.c', 'aw_inventory.c', 'aw_story.c', 'aw_state.c')],
                cflags=['-Wl,--wrap=malloc', '-fsanitize=undefined', '-fno-sanitize-recover=all'],
                arguments=('loading-gold', tmp))


if __name__ == '__main__':
    unittest.main()
