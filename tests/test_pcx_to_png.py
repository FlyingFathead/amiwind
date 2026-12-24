# SPDX-License-Identifier: GPL-3.0-only
"""tools/pcx_to_png.py: the game's PCX pictures as PNG (DBG-SCREENSHOT-READING-PALETTE-76).

On synthetic pictures written byte for byte as the engine's writer writes them (engine/aga/src/screen.c WritePCXfile:
the 128-byte header, every pixel of 192 or more behind a count of one, the 0x0c byte and the 768-byte palette): each
colour number and the palette kept in an 8-bit PNG, so a reading screen's paper entries (225 to 253) still read as
the paper; a PNG next to each PCX by default, into --out with a folder's subfolders kept; a folder searched with its
subfolders and in any case of .pcx; a PNG already there replaced and said; a picture that cannot be read, a missing
path and two pictures for the same PNG each refused while the others are written; no picture at all."""
import contextlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from PIL import Image  # noqa: E402
import pcx_to_png  # noqa: E402

WIDTH, HEIGHT = 8, 3


def engine_pcx(path, pixels, palette, width=WIDTH, height=HEIGHT):
    """A PCX as WritePCXfile writes it."""
    header = struct.pack('<4B6H48s2B2H58s', 0x0a, 5, 1, 8, 0, 0, width - 1, height - 1, width, height, bytes(48), 0,
                         1, width, 2, bytes(58))
    assert len(header) == 128
    pack = bytearray()
    for value in pixels:
        pack += bytes([value]) if (value & 0xc0) != 0xc0 else bytes([0xc1, value])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + bytes(pack) + b'\x0c' + bytes(palette))


def reading_palette():
    """the game's palette with a reading screen's paper in 225 to 253 (a cream), as the window palette shows it"""
    pal = bytearray()
    for i in range(256):
        pal += bytes((232, 200 + i - 225, 160)) if 225 <= i <= 253 else bytes((i, i // 2, 255 - i))
    return pal


PIXELS = [0, 1, 191, 192, 225, 240, 253, 255] * HEIGHT   # values below, at and above the count bytes, the paper's


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = pcx_to_png.main([str(a) for a in argv])
    return status, out.getvalue(), err.getvalue()


class PcxToPng(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='pcx-to-png-')
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.shots = self.tmp / 'game' / 'shots'
        engine_pcx(self.shots / 'notice.pcx', PIXELS, reading_palette())
        engine_pcx(self.shots / 'run1' / 'start.pcx', list(reversed(PIXELS)), reading_palette())
        engine_pcx(self.shots / 'run1' / 'UPPER.PCX', PIXELS, reading_palette())
        (self.shots / 'run1' / 'notes.txt').write_text('not a picture', encoding='utf-8')

    def check_png(self, png, pixels):
        with Image.open(png) as image:
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.mode, 'P')
            self.assertEqual(image.size, (WIDTH, HEIGHT))
            self.assertEqual(list(image.tobytes()), pixels)
            self.assertEqual(bytes(image.getpalette()[:768]), bytes(reading_palette()))
            rgb = image.convert('RGB')
            pal = reading_palette()
            for x in range(WIDTH):
                self.assertEqual(rgb.getpixel((x, 0)), tuple(pal[3 * pixels[x]:3 * pixels[x] + 3]))
            self.assertEqual(rgb.getpixel((pixels.index(225), 0)), (232, 200, 160))   # the paper, as seen
            self.assertEqual(rgb.getpixel((pixels.index(253), 0)), (232, 228, 160))

    def test_next_to_each_pcx_by_default(self):
        status, out, err = run(self.shots)
        self.assertEqual((status, err), (0, ''))
        self.check_png(self.shots / 'notice.png', PIXELS)
        self.check_png(self.shots / 'run1' / 'start.png', list(reversed(PIXELS)))
        self.check_png(self.shots / 'run1' / 'UPPER.png', PIXELS)
        self.assertFalse((self.shots / 'run1' / 'notes.png').exists())
        lines = out.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn('notice.pcx -> %s (8 x 3, P)' % (self.shots / 'notice.png'), out)
        # again: replaced, and said
        status, out, err = run(self.shots / 'notice.pcx')
        self.assertEqual(status, 0)
        self.assertTrue(out.rstrip().endswith('(8 x 3, P) (replaced)'))

    def test_into_an_out_folder(self):
        target = self.tmp / 'png'
        status, out, err = run(self.shots, '--out', target)
        self.assertEqual((status, err), (0, ''))
        self.check_png(target / 'notice.png', PIXELS)
        self.check_png(target / 'run1' / 'start.png', list(reversed(PIXELS)))
        self.assertFalse((self.shots / 'notice.png').exists())
        # a file named by itself: DIR/NAME.png
        status, out, err = run(self.shots / 'run1' / 'start.pcx', '-o', self.tmp / 'one')
        self.assertEqual(status, 0)
        self.check_png(self.tmp / 'one' / 'start.png', list(reversed(PIXELS)))

    def test_refusals_keep_the_rest(self):
        (self.shots / 'broken.pcx').write_bytes(b'PCX')
        status, out, err = run(self.shots, self.tmp / 'nowhere')
        self.assertEqual(status, 1)
        self.assertIn('broken.pcx: ', err)
        self.assertIn('nowhere: no such file or folder', err)
        self.check_png(self.shots / 'notice.png', PIXELS)
        self.assertFalse((self.shots / 'broken.png').exists())
        # two pictures for one PNG: the second refused
        status, out, err = run(self.shots / 'notice.pcx', self.shots / 'notice.pcx', '--out', self.tmp / 'same')
        self.assertEqual(status, 1)
        self.assertIn('refused', err)
        self.assertEqual(len(out.splitlines()), 1)
        # not a PCX
        Image.new('RGB', (2, 2)).save(self.tmp / 'fake.pcx', 'PNG')
        status, out, err = run(self.tmp / 'fake.pcx')
        self.assertEqual(status, 1)
        self.assertIn('not a PCX picture (PNG)', err)

    def test_no_picture(self):
        empty = self.tmp / 'empty'
        empty.mkdir()
        status, out, err = run(empty)
        self.assertEqual(status, 2)
        self.assertIn('no PCX pictures in: ', err)


if __name__ == '__main__':
    unittest.main()
