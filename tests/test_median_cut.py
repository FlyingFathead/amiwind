# SPDX-License-Identifier: GPL-3.0-only
"""The scene palette's colour picker is the builder's own (tools/median_cut.py, BUILD-PALETTE-RAMP-PILLOW-VERSION-75):
the same palette, byte for byte, as Pillow 12.3.0's median cut, whatever Pillow is installed.

Failed before: the colour picker was the installed Pillow's quantize, so the scene palette (and with it the ramps) went
with the Pillow version; tools/median_cut.py did not exist."""
import contextlib
import hashlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

try:
    import median_cut
except ImportError:  # the code before this change: every test below fails on it
    median_cut = None
import scene_palette_ramps as spr  # noqa: E402

REFERENCE_PILLOW = '12.3.0'


def sha(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def installed_pillow():
    try:
        import PIL
        return PIL.__version__
    except ImportError:
        return None


def pillow_palette(pixels, colors):
    from PIL import Image
    return Image.fromarray(np.ascontiguousarray(pixels, np.uint8).reshape(1, -1, 3), 'RGB').quantize(
        colors=colors).getpalette()


# palettes measured with Pillow 12.3.0's quantize on these made-up colours (and equal to the builder's own)
PINNED = {
    'random-500-16': '0a2c8b779c9296a6648d77c81fa5978eb9b83c56f9f03583c76324a793293c99',
    'few-colours': '25616e875efc349b242584a97cc75622f0701577ad2a11586363066b997ec099',
    'past-65536': 'd4ac3d205cb28b2da4d8db74e71b1eeaea3ae039855cc485ed7e79bcac2fbbdd',
}


def cases():
    rng = np.random.default_rng(76)
    return {
        'random-500-16': (rng.integers(0, 256, (500, 3)).astype(np.uint8), 16),
        'few-colours': ((rng.integers(0, 4, (3000, 3)) * 60).astype(np.uint8), 224),
        'past-65536': (rng.integers(0, 256, (200000, 3)).astype(np.uint8), 224),
    }


class NeedsModule(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(median_cut, 'tools/median_cut.py is missing')


class ReferenceResults(NeedsModule):
    def test_the_reference_manifests_median_cut(self):
        # tools/build-reference.json: Pillow 12.3.0's quantize(colors=224) on the fingerprint's made-up colours (more
        # than 65,536 distinct, so the table's colour reduction runs)
        palette = median_cut.median_cut(spr.samples(), 224)
        self.assertEqual(sha(palette[:672]), spr.REFERENCE['quantize-224'])

    def test_pinned_palettes(self):
        for name, (pixels, colors) in cases().items():
            with self.subTest(name=name):
                self.assertEqual(sha(median_cut.median_cut(pixels, colors)), PINNED[name])

    @unittest.skipUnless(installed_pillow() == REFERENCE_PILLOW, 'compared with the reference Pillow only')
    def test_the_same_as_the_reference_pillow(self):
        rng = np.random.default_rng(12)
        made = [(np.full((40, 3), 77, np.uint8), 224),
                (np.array([[0, 0, 0], [255, 255, 255]] * 10, np.uint8), 224),
                (np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, 1).repeat(3, 0), 224),
                (rng.integers(100, 108, (5000, 3)).astype(np.uint8), 224),
                (rng.normal(128, 30, (90000, 3)).clip(0, 255).astype(np.uint8), 224)]
        for colors in (1, 2, 3, 256):
            made.append((rng.integers(0, 256, (700, 3)).astype(np.uint8), colors))
        for seed in range(6):
            r = np.random.default_rng(seed)
            spread = int(r.integers(1, 256))
            made.append(((r.integers(0, spread, (int(r.integers(1, 40000)), 3))
                          + r.integers(0, 256 - spread + 1, 3)).astype(np.uint8), int(r.integers(1, 257))))
        for i, (pixels, colors) in enumerate(made):
            with self.subTest(case=i, colors=colors):
                self.assertEqual(median_cut.median_cut(pixels, colors), pillow_palette(pixels, colors))


class Pieces(NeedsModule):
    def test_the_table_length_rule(self):
        # _findPrime never rejects a candidate: the first number whose low four bits are 1, 3, 7, 9, 11 or 13
        self.assertEqual(median_cut.find_prime(23, 1), 23)
        self.assertEqual(median_cut.find_prime(21, 1), 23)           # 21 & 15 = 5: skipped although 23 is next
        self.assertEqual(median_cut.find_prime(47, 1), 49)           # 49 is not a prime, and is taken
        self.assertEqual(median_cut.find_prime(4, -1), 3)
        self.assertEqual(median_cut.resized(11, 1), 11)              # never below 11
        self.assertEqual(median_cut.resized(11, 34), 23)
        self.assertEqual(median_cut.resized(23, 69), 23)
        self.assertEqual(median_cut.resized(23, 70), 49)

    def test_the_hash(self):
        self.assertEqual(int(median_cut.pixel_hash(np.array([[1, 0, 0]]))[0]), 463)
        self.assertEqual(int(median_cut.pixel_hash(np.array([[0, 1, 0]]))[0]), 256 * 10069)
        self.assertEqual(int(median_cut.pixel_hash(np.array([[0, 0, 255]]))[0]), (255 << 16) * 64997 % 2 ** 32)

    def test_a_bad_number_of_colours(self):
        for colors in (0, 257):
            with self.assertRaises(ValueError):
                median_cut.median_cut(np.zeros((4, 3), np.uint8), colors)


class NoPillowOnThePalettePath(NeedsModule):
    def test_the_scene_palette_needs_no_pillow_quantize(self):
        # failed before: tools/prepare_quake.py scene_palette called Pillow's quantize
        import prepare_quake
        from PIL import Image
        pixels, _ = cases()['few-colours']

        def refused(*args, **named):
            raise AssertionError('Pillow quantize on the palette path')
        with patch.object(Image.Image, 'quantize', refused), contextlib.redirect_stdout(io.StringIO()):
            palette = prepare_quake.scene_palette(pixels)
        sampled = median_cut.median_cut(pixels, 224)
        self.assertEqual(palette[:len(sampled)], sampled)


if __name__ == '__main__':
    unittest.main()
