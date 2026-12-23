# SPDX-License-Identifier: GPL-3.0-only
"""The palette colour error measure (tools/palette_texture_error.py, PALETTE-CLEAN-ROOM-OPTION-76) on made-up data
files: pictures drawn here in a test archive, never game files. Numbers and names only in its output."""
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import palette_texture_error as pte  # noqa: E402
import clean_room_palette  # noqa: E402


def write_bsa(path, files):
    """A TES3 BSA (version 0x100) of {name: bytes}; hashes zero (tests/test_layered_archives.py)."""
    names = list(files)
    blob, offsets, name_table, name_offsets = b'', [], b'', []
    for n in names:
        offsets.append((len(files[n]), len(blob)))
        blob += files[n]
        name_offsets.append(len(name_table))
        name_table += n.encode('ascii') + b'\0'
    count = len(names)
    directory = b''.join(struct.pack('<II', *o) for o in offsets) + \
        b''.join(struct.pack('<I', o) for o in name_offsets) + name_table
    path.write_bytes(struct.pack('<III', 0x100, len(directory), count) + directory + b'\0' * (8 * count) + blob)


class Lab(unittest.TestCase):
    def test_known_colours(self):
        import numpy as np
        lab = pte.lab(np.array([[255, 255, 255], [0, 0, 0], [255, 0, 0]], np.uint8))
        self.assertAlmostEqual(lab[0][0], 100.0, places=2)
        self.assertAlmostEqual(lab[1][0], 0.0, places=6)
        self.assertAlmostEqual(lab[2][0], 53.24, delta=0.05)
        self.assertAlmostEqual(lab[2][1], 80.09, delta=0.1)
        self.assertAlmostEqual(lab[2][2], 67.20, delta=0.1)


class Palettes(unittest.TestCase):
    def test_cube_in_the_same_layout(self):
        made = pte.cube_colours()
        self.assertEqual(len(made), 192)
        raw = clean_room_palette.to_bytes(clean_room_palette.layout(made))
        self.assertEqual(raw[672:], clean_room_palette.palette()[672:])

    def test_interface_bank_set_back_to_fog_grey(self):
        raw = bytes(range(256)) * 3
        scene = pte.scene_layout(raw)
        self.assertEqual(scene[:675], raw[:675])
        self.assertEqual(scene[675:762], raw[672:675] * 29)
        self.assertEqual(scene[762:], raw[762:])


class Measure(unittest.TestCase):
    def test_made_up_archive(self):
        import numpy as np
        from PIL import Image

        def png(array, mode):
            out = io.BytesIO()
            Image.fromarray(array, mode).save(out, 'PNG')
            return out.getvalue()
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / 'Data Files'
            data.mkdir()
            (data / 'Morrowind.esm').write_bytes(b'')
            y, x = np.mgrid[0:16, 0:16]
            ramp = np.stack([x * 16, y * 16, (x + y) * 8], axis=2).astype(np.uint8)
            holes = np.dstack([ramp, np.where(x < 8, 255, 0).astype(np.uint8)])
            write_bsa(data / 'Morrowind.bsa', {'textures\\tx_ramp.dds': png(ramp, 'RGB'),
                                              'textures\\tx_holes.tga': png(holes, 'RGBA'),
                                              'textures\\tx_broken.dds': b'not a picture',
                                              'meshes\\x.nif': b'not a texture'})
            default = Path(folder) / 'default.lmp'
            default.write_bytes(clean_room_palette.palette())
            out = Path(folder) / 'out.json'
            printed = io.StringIO()
            with mock.patch('sys.stdout', printed):
                code = pte.main(['--data-files', str(data), '--default-palette', str(default), '--jobs', '1',
                                 '--out', str(out)])
            self.assertEqual(code, 0)
            result = json.loads(out.read_text())
        rows = {r['name']: r for r in result['textures']}
        self.assertEqual(sorted(rows), ['textures/tx_broken.dds', 'textures/tx_holes.tga', 'textures/tx_ramp.dds'])
        self.assertIn('error', rows['textures/tx_broken.dds'])
        self.assertEqual(rows['textures/tx_ramp.dds']['texels'], 256)
        self.assertEqual(rows['textures/tx_holes.tga']['texels'], 128)       # alpha under 128 left out
        # the default given is the clean-room palette itself: the same remap, the same error
        self.assertEqual(rows['textures/tx_ramp.dds']['default']['mean'], rows['textures/tx_ramp.dds']['clean-room']['mean'])
        self.assertEqual(result['summary']['textures'], 2)
        self.assertEqual(result['summary']['unreadable'], 1)
        text = printed.getvalue()
        self.assertIn('mean dE/texel', text)
        self.assertIn('tx_ramp.dds', text)


if __name__ == '__main__':
    unittest.main()
