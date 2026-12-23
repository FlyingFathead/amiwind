# SPDX-License-Identifier: GPL-3.0-only
"""The scene palette's texture decoder is the builder's own for DXT1, DXT3 and DXT5 (tools/texture_decode.py,
BUILD-PALETTE-RAMP-PILLOW-VERSION-75): the same colours, byte for byte, as Pillow 12.3.0, whatever Pillow is installed.

Failed before: the scenery and scene stages decoded their textures with the installed Pillow (tools/texture_decode.py
did not exist)."""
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
    import texture_decode
except ImportError:  # the code before this change: every test below fails on it
    texture_decode = None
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


def dds(fourcc, width, height, blocks, flags=0x4):
    """A DDS file: a 124-byte header (FLAGS: its pixel format's flags) and BLOCKS."""
    header = bytearray(124)
    header[0:4] = (124).to_bytes(4, 'little')
    header[4:8] = (0x1007).to_bytes(4, 'little')
    header[8:12] = height.to_bytes(4, 'little')
    header[12:16] = width.to_bytes(4, 'little')
    header[72:76] = (32).to_bytes(4, 'little')
    header[76:80] = flags.to_bytes(4, 'little')
    header[80:84] = fourcc
    return b'DDS ' + bytes(header) + bytes(blocks)


def made_up(fourcc, width, height, seed, flags=0x4):
    size = 8 if fourcc == b'DXT1' else 16
    count = ((width + 3) // 4) * ((height + 3) // 4)
    data = np.random.default_rng(seed).integers(0, 256, count * size, dtype=np.uint8).reshape(count, size)
    data[::3, -6:-4] = data[::3, -8:-6]               # some blocks with c0 == c1 (the three-colour form in DXT1)
    if fourcc == b'DXT5':
        data[::4, 1] = data[::4, 0]                   # and some alpha blocks with a0 == a1 (the six-value form)
    return dds(fourcc, width, height, data.tobytes() + bytes(77), flags)    # and trailing bytes (mip levels)


# RGBA SHA-256 of the made-up textures, measured with Pillow 12.3.0 (Image.open(...).convert('RGBA'))
PINNED = {
    ('DXT1', 16, 16): '83318afc0cb13d500211aaf63a446905308c7dd64724e7f29efd89e4a819ff52',
    ('DXT1', 13, 6): '92121e8523de1645bb3e334f310b841fbb0212e4e718e34903b73a9df1d5ba49',
    ('DXT3', 16, 16): '34092f0ee53b213e84e16ee8247469010d49e029c3d4e6dc193b48ed451bfdbf',
    ('DXT3', 7, 9): 'acd8aebf9cbb4a1c41480ee1e6950116ece6cff62b68a8afd3fd254596317760',
    ('DXT5', 16, 16): '405b27048d60082ce1487db7f44ed71985ea70e582ce11a29f0d23fecab986cc',
    ('DXT5', 5, 3): '7ba740d420aa9621d7260539b6e7fba93493dcc16d07e38ddc6c6b5957e3de6d',
}


class NeedsModule(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(texture_decode, 'tools/texture_decode.py is missing')


class ReferenceResults(NeedsModule):
    def test_the_reference_manifests_decoder(self):
        # tools/build-reference.json: Pillow 12.3.0's DXT1 and DXT5 decodes of the fingerprint's made-up textures
        for name, fourcc, size in (('dds-dxt1', b'DXT1', 8), ('dds-dxt5', b'DXT5', 16)):
            raw = spr._dds(fourcc, 16, 16, spr._noise(16 * size, len(name) * 7919 + size))
            self.assertEqual(sha(texture_decode.decode_rgba(raw).tobytes()), spr.REFERENCE[name], name)

    def test_pinned_textures(self):
        for (fourcc, width, height), digest in PINNED.items():
            with self.subTest(fourcc=fourcc, size=(width, height)):
                raw = made_up(fourcc.encode('ascii'), width, height, width * 31 + height)
                rgba = texture_decode.decode_rgba(raw)
                self.assertEqual(rgba.shape, (height, width, 4))
                self.assertEqual(sha(rgba.tobytes()), digest)
                self.assertTrue(np.array_equal(texture_decode.decode_rgb(raw), rgba[:, :, :3]))

    @unittest.skipUnless(installed_pillow() == REFERENCE_PILLOW, 'compared with the reference Pillow only')
    def test_the_same_as_the_reference_pillow(self):
        from PIL import Image
        for fourcc in (b'DXT1', b'DXT3', b'DXT5'):
            for width, height in ((1, 1), (3, 5), (4, 4), (13, 6), (64, 32)):
                for flags in (0x4, 0x5):              # with and without the alpha-pixels flag
                    raw = made_up(fourcc, width, height, width + 7 * height + flags, flags)
                    for mode, ours in (('RGBA', texture_decode.decode_rgba), ('RGB', texture_decode.decode_rgb)):
                        with self.subTest(fourcc=fourcc, size=(width, height), flags=flags, mode=mode):
                            with Image.open(io.BytesIO(raw)) as image:
                                theirs = np.asarray(image.convert(mode))
                            self.assertTrue(np.array_equal(ours(raw), theirs))

    def test_what_is_not_block_compressed_is_not_taken(self):
        self.assertIsNone(texture_decode.dds_kind(dds(b'DXT1', 4, 4, bytes(8), flags=0x44)))   # RGB wins, as in Pillow
        self.assertIsNone(texture_decode.dds_kind(dds(b'DXT2', 4, 4, bytes(16))))
        self.assertIsNone(texture_decode.dds_kind(b'BM' + bytes(200)))
        self.assertEqual(texture_decode.dds_kind(dds(b'DXT5', 8, 4, bytes(32), flags=0x5)), (8, 4, 3))
        with self.assertRaises(ValueError):
            texture_decode.decode_rgba(dds(b'DXT1', 8, 8, bytes(24)))                         # one block short


class NoPillowOnThePalettePath(NeedsModule):
    def test_the_block_compressed_textures_need_no_pillow(self):
        # failed before: the decode was Image.open(...).convert(...)
        from PIL import Image

        def refused(*args, **named):
            raise AssertionError('Pillow on the palette path')
        raw = made_up(b'DXT1', 16, 16, 3)
        with patch.object(Image, 'open', refused):
            self.assertEqual(texture_decode.decode_rgba(raw).shape, (16, 16, 4))
            self.assertEqual(texture_decode.decode_rgb(raw).shape, (16, 16, 3))

    def test_the_stages_decode_with_it(self):
        scenery = (ROOT / 'tools/prepare_scenery.py').read_text(encoding='utf-8')
        self.assertIn('rgba = decode_rgba(source)', scenery)
        quake = (ROOT / 'tools/prepare_quake.py').read_text(encoding='utf-8')
        self.assertIn('rgb=decode_rgb(raw)', quake)


if __name__ == '__main__':
    unittest.main()
