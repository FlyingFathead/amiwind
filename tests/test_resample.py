# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-PALETTE-RAMP-PILLOW-VERSION-75: the scenery thumbnails and the ground copies that the scene palette is sampled
from are made by the builder's own resampling (tools/resample.py), so the palette no longer depends on which Pillow
is installed.

Two kinds of test. With the reference Pillow installed, the builder's results are compared with Pillow's own on
made-up images of the shapes the stages see (both must be equal byte for byte). With any Pillow, or none, the results
on fixed made-up images are compared with the hashes kept here, which were measured equal to Pillow 12.3.0's."""
import hashlib
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import resample  # noqa: E402
from scene_palette_ramps import REFERENCE_PILLOW, _noise, pillow  # noqa: E402

# (width, height, SHA-256 of the result's bytes) on the made-up inputs below; measured equal to Pillow 12.3.0
THUMBNAILS = {
    (256, 256, 64): (64, 64, '5998e45410ae5e99cc6a9341cfbc7cb226d740f075567755ef9c1d4ccb71024d'),
    (256, 128, 64): (64, 32, 'c4d55271e6ea730a51a3db1db53ea25381867bb144b35c652721661fdc449bd4'),
    (96, 80, 64): (64, 53, '7189f2be8119ef66d107e2764dda68aea4d7771af9144f17382099d55d3188f9'),
    (512, 512, 64): (64, 64, '511359c092615e6a3d20f7b2977c358d7df4ffe416e64c0fe77fc0228b3d7098'),
    (1024, 512, 128): (128, 64, '484423c67e8f15061fac8b440fbf0599a56320dc80e8d3dd55b9c280747e56c8'),
    (2, 256, 64): (1, 64, 'ffb82628a0c5f5ee84fb37010bdfa4825bb6697a9d9a5a23483a7309667f3d57'),
    (3, 300, 64): (1, 64, 'de84c9aa3ec00216090d1e413455fd4cbffc1cc81557330935e957b8d2acedac'),
    (3, 301, 64): (1, 64, '2aa02c35872e7e2c140671023191a464322c86433dd45721ab7750f7d738a18c'),
    (32, 32, 64): (32, 32, '550209253aa1c89a8649342a5bc39471e9f7a5fd4b9e746a61f0d1a325c752f1'),
    (64, 1, 32): (32, 1, '7a5822b4625b4438fa02fb564cc2ae1a94f4c2a293c61e6b3f36bc56c92721f1'),
}
BOXES = {
    (64, 64, 32): (32, 32, '7069635f01b5a8ee1a0d2bd13af391ab5c285bbae33b01ae9e0ca39a3edd5c07'),
    (256, 256, 32): (32, 32, 'aa50434f329a6e7df57553337cddd04f045965ac336ce7b40ea5fddbc7bb963f'),
    (512, 512, 32): (32, 32, '4b1345da34d3796bd0249ac95f7125f02a01b57d96e7068e4e92d41a406b8beb'),
    (128, 128, 64): (64, 64, 'fe4dbfa9148ec5cddd9d8d791deec6c09688577061942bf210e319a7f05af619'),
    (256, 128, 32): (32, 32, 'd3e79d7d92f9e65c2d270edacbe43629942689fb4252154415998d59189b0cef'),
}
# the shapes compared with the reference Pillow: square, flat, tall, odd, tiny, and both sides of the pass order's
# boundary (an image more than 100 times as tall as it is wide is resampled vertically first)
SIZES = (1, 2, 3, 7, 16, 33, 64, 65, 96, 128, 200, 256, 301, 512)


def made_up_rgba(width, height, seed):
    """Made-up RGBA texels: every second one opaque (as on most textures), the rest with any alpha."""
    pixels = _noise(width * height * 4, seed).reshape(height, width, 4).copy()
    pixels.reshape(-1, 4)[::2, 3] = 255
    return pixels


def made_up_rgb(width, height, seed):
    return _noise(width * height * 3, seed).reshape(height, width, 3)


def digest(pixels):
    return pixels.shape[1], pixels.shape[0], hashlib.sha256(np.ascontiguousarray(pixels).tobytes()).hexdigest()


class FixedResults(unittest.TestCase):
    """The builder's results on fixed made-up images: the same with any Pillow, or none."""

    def test_the_lanczos_thumbnails(self):
        for n, ((width, height, side), wanted) in enumerate(THUMBNAILS.items()):
            with self.subTest(size=(width, height), side=side):
                found = resample.thumbnail_rgba(made_up_rgba(width, height, 100 + n), (side, side))
                self.assertEqual(digest(found), wanted)

    def test_the_box_copies(self):
        for n, ((width, height, side), wanted) in enumerate(BOXES.items()):
            with self.subTest(size=(width, height), side=side):
                found = resample.resize_box(made_up_rgb(width, height, 200 + n), (side, side))
                self.assertEqual(digest(found), wanted)

    def test_an_image_within_the_size_stays_as_it_is(self):
        pixels = made_up_rgba(40, 20, 7)
        self.assertIs(resample.thumbnail_rgba(pixels, (64, 64)), pixels)
        self.assertIsNone(resample.thumbnail_size(64, 64, (64, 64)))
        rgb = made_up_rgb(32, 32, 8)
        self.assertIs(resample.resize_box(rgb, (32, 32)), rgb)

    def test_the_thumbnail_keeps_the_aspect(self):
        self.assertEqual(resample.thumbnail_size(256, 128, (64, 64)), (64, 32))
        self.assertEqual(resample.thumbnail_size(96, 80, (64, 64)), (64, 53))
        self.assertEqual(resample.thumbnail_size(2, 256, (64, 64)), (1, 64))

    def test_the_weights_of_one_output_pixel_add_up_to_one(self):
        for in_size, out_size, kind in ((256, 64, 'lanczos'), (96, 64, 'lanczos'), (64, 32, 'box'), (3, 1, 'lanczos')):
            for xmin, count, fixed in resample.coefficients(in_size, out_size, kind):
                self.assertLessEqual(xmin + count, in_size)
                self.assertLessEqual(abs(sum(fixed) - (1 << resample.PRECISION_BITS)), count)

    def test_the_result_is_clipped_to_eight_bits(self):
        # LANCZOS overshoots at an edge: a sum below 0 or above 255 is clipped, never wrapped
        one = 1 << resample.PRECISION_BITS
        sums = np.array([-3 * one, -1, 0, one - 1, 17 * one, 255 * one, 256 * one, 300 * one], np.int64)
        self.assertEqual(resample._clip8(sums).tolist(), [0, 0, 0, 0, 17, 255, 255, 255])
        pixels = np.zeros((1, 64, 1), np.uint8)
        pixels[:, 32:] = 255
        found = resample.resample(pixels, (24, 1), 'lanczos')[0, :, 0].tolist()
        self.assertEqual(found[:6], [0] * 6)
        self.assertEqual(found[-6:], [255] * 6)

    def test_a_size_below_one_pixel_is_refused(self):
        with self.assertRaises(ValueError):
            resample.resample(made_up_rgb(4, 4, 1), (0, 2), 'box')


class TheStagesUseIt(unittest.TestCase):
    """The scenery stage's thumbnails and the scene stage's ground copies are made here, not by Pillow's resampling."""

    def test_the_scenery_thumbnails(self):
        source = (ROOT / 'tools/prepare_scenery.py').read_text(encoding='utf-8')
        self.assertIn('thumbnail = thumbnail_rgba(rgba, (texture_size, texture_size))', source)
        self.assertNotIn('.thumbnail(', source)

    def test_the_ground_copies(self):
        import prepare_quake
        from scene_palette_ramps import _dds
        source = (ROOT / 'tools/prepare_quake.py').read_text(encoding='utf-8')
        self.assertIn("ground[0]=ground_copy(bsa_read(bsa,'textures/_land_default.dds'))", source)
        self.assertNotIn('resize((32,32)', source)
        raw = _dds(b'DXT1', 64, 64, _noise(16 * 16 * 8, 31))
        from PIL import Image
        import io
        with Image.open(io.BytesIO(raw)) as image:
            decoded = np.asarray(image.convert('RGB'))
        copy = prepare_quake.ground_copy(raw)
        self.assertEqual(copy.mode, 'RGB')
        np.testing.assert_array_equal(np.asarray(copy), resample.resize_box(decoded, (32, 32)))


@unittest.skipUnless(pillow() == REFERENCE_PILLOW, 'compared with the reference Pillow %s only' % REFERENCE_PILLOW)
class SameAsTheReferencePillow(unittest.TestCase):
    """With the reference Pillow installed, its own results and the builder's are the same bytes."""

    def test_the_lanczos_thumbnails(self):
        from PIL import Image
        seed = 0
        for width in SIZES:
            for height in SIZES:
                for side in (32, 64) if width * height < 4096 else (64,):
                    seed += 1
                    pixels = made_up_rgba(width, height, seed)
                    image = Image.fromarray(pixels, 'RGBA')
                    image.thumbnail((side, side), Image.Resampling.LANCZOS)
                    with self.subTest(size=(width, height), side=side):
                        np.testing.assert_array_equal(resample.thumbnail_rgba(pixels, (side, side)), np.asarray(image))

    def test_the_box_copies(self):
        from PIL import Image
        seed = 1000
        for width in SIZES:
            for height in SIZES:
                seed += 1
                pixels = made_up_rgb(width, height, seed)
                with self.subTest(size=(width, height)):
                    wanted = np.asarray(Image.fromarray(pixels, 'RGB').resize((32, 32), Image.Resampling.BOX))
                    np.testing.assert_array_equal(resample.resize_box(pixels, (32, 32)), wanted)

    def test_the_fixed_results_are_pillows(self):
        from PIL import Image
        for n, (width, height, side) in enumerate(THUMBNAILS):
            image = Image.fromarray(made_up_rgba(width, height, 100 + n), 'RGBA')
            image.thumbnail((side, side), Image.Resampling.LANCZOS)
            self.assertEqual(digest(np.asarray(image)), THUMBNAILS[width, height, side])
        for n, (width, height, side) in enumerate(BOXES):
            image = Image.fromarray(made_up_rgb(width, height, 200 + n), 'RGB').resize((side, side),
                                                                                         Image.Resampling.BOX)
            self.assertEqual(digest(np.asarray(image)), BOXES[width, height, side])


if __name__ == '__main__':
    unittest.main()
