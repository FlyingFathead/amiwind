# SPDX-License-Identifier: GPL-3.0-only
"""The interior store never keeps a brush-model face of fewer than three edges (CRASH-BMODEL-NO-EDGES-CAVERN-72).

A face with no edges stopped the engine's clipped submodel path ("no edges in bmodel"). chim.models.BrushLumps.faces
writes a face's edge count as the length of its polygon with no lower bound, and the exterior's brush checks
(chim.validate.brush_checks) refuse such a face while the interior store had no check. chim.interior
without_short_faces drops them from a store model (the dmodel's and the nodes' face ranges, the mark surfaces and the
leaves' mark ranges renumbered); the store counts them in its receipt. An image without such faces is kept byte for
byte, and so is the store's receipt. Fails on the code before (no without_short_faces, the face kept)."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from chim import format as F  # noqa: E402
from chim import interior as I  # noqa: E402

FACE = '<HhihH4Bi'


def image(edge_counts, marks=None, leaves=None):
    """A store model image: one triangle's vertices and edges, a face per edge count (3 = the triangle, fewer = a
    short face with no surfedges of its own), one node and one dmodel over every face, leaves over MARKS."""
    n = len(edge_counts)
    marks = list(range(n)) if marks is None else marks
    leaves = [(0, 0), (0, len(marks))] if leaves is None else leaves
    lumps = [b''] * 15
    lumps[1] = struct.pack('<ffffi', 1.0, 0.0, 0.0, 1.0, 0)
    lumps[3] = b''.join(struct.pack('<3f', 1.0, y, z) for y, z in ((0, 0), (1, 0), (0, 1)))
    lumps[5] = struct.pack('<ihh6h2H', 0, -1, -2, -8, -8, -8, 8, 8, 8, 0, n)
    lumps[6] = struct.pack('<8fii', 0, 1, 0, 0, 0, 0, 1, 0, 0, 0)
    lumps[7] = b''.join(struct.pack(FACE, 0, 0, 0, e, 0, 0, 255, 255, 255, 16 * i) for i, e in enumerate(edge_counts))
    lumps[8] = bytes(16 * n)
    lumps[10] = b''.join(struct.pack('<ii6hHH4B', -2 if i == 0 else -1, -1, -8, -8, -8, 8, 8, 8, first, count, 0, 0, 0, 0)
                         for i, (first, count) in enumerate(leaves))
    lumps[11] = b''.join(struct.pack('<H', m) for m in marks)
    lumps[12] = struct.pack('<4H', 0, 0, 0, 1) + struct.pack('<4H', 1, 2, 2, 0)
    lumps[13] = struct.pack('<3i', 1, 2, 3)
    lumps[14] = struct.pack('<9f7i', -8, -8, -8, 8, 8, 8, 0, 0, 0, 0, -1, -1, -1, 1, 0, n)
    return F.brush_image(lumps)


def faces_of(data):
    lumps = F.read_brush_image(data)
    return (list(struct.iter_unpack(FACE, lumps[7])), list(struct.iter_unpack('<ihh6h2H', lumps[5])),
            [m for (m,) in struct.iter_unpack('<H', lumps[11])],
            [leaf[8:10] for leaf in struct.iter_unpack('<ii6hHH4B', lumps[10])],
            list(struct.iter_unpack('<9f7i', lumps[14])), lumps)


class ShortFaceTests(unittest.TestCase):
    def test_an_image_without_short_faces_is_kept_byte_for_byte(self):
        data, render = image([3, 3])
        self.assertEqual(I.without_short_faces(data, render), (data, render, 0))
        # not a brush image (the fixtures' stand-in models): as it is
        self.assertEqual(I.without_short_faces(b'bone', None), (b'bone', None, 0))

    def test_a_face_with_no_edges_leaves_and_the_ranges_are_renumbered(self):
        # face 0 with no edges, face 1 the triangle, face 2 with two edges, face 3 the triangle again;
        # leaf 1 marks every face, leaf 2 marks faces 2 and 3
        data, render = image([0, 3, 2, 3], marks=[0, 1, 2, 3, 2, 3], leaves=[(0, 0), (0, 4), (4, 2)])
        out, out_render, dropped = I.without_short_faces(data, render)
        self.assertEqual(dropped, 2)
        faces, nodes, marks, leaves, models, lumps = faces_of(out)
        self.assertEqual([f[3] for f in faces], [3, 3])
        self.assertEqual([f[9] for f in faces], [16, 48])                 # each kept face keeps its own lightmap
        self.assertEqual(nodes[0][9:11], (0, 2))
        self.assertEqual(models[0][14:16], (0, 2))
        self.assertEqual(marks, [0, 1, 1])
        self.assertEqual(leaves, [(0, 0), (0, 2), (2, 1)])
        # every other lump as it was; the render part ends where the collision lumps start
        before = F.read_brush_image(data)
        for k in (0, 1, 2, 3, 4, 6, 8, 9, 12, 13):
            self.assertEqual(lumps[k], before[k], F.LUMPS[k])
        self.assertEqual(out_render, F.render_extent(out))
        self.assertFalse(any(f[3] < 3 for f in faces))

    def test_the_store_keeps_no_short_face_and_counts_them_in_its_receipt(self):
        with_short, render = image([0, 3])
        clean, clean_render = image([3])
        store = I.Store()
        with mock.patch('chim.world.resolved_image', side_effect=[(with_short, render), (clean, clean_render)]):
            a = store.model_id({'name': 'd/door_test@s1', 'lumps': None, 'texture_keys': []}, {})
            b = store.model_id({'name': 'i/sparkles_test@s1', 'lumps': None, 'texture_keys': []}, {})
        self.assertEqual((a, b), (0, 1))
        self.assertEqual(store.short_faces, [('d/door_test@s1', 1)])
        stored = [faces_of(img)[0] for _, img, _ in store.model_records]
        self.assertEqual([[f[3] for f in faces] for faces in stored], [[3], [3]])
        self.assertEqual(store.model_records[1][1], clean)
        with tempfile.TemporaryDirectory() as tmp:
            receipt = store.write(tmp)
            self.assertEqual(receipt['short_faces_left_out'], {'faces': 1, 'models': 1,
                                                               'first_models': ['d/door_test@s1']})
            # the written pack holds the model without the face
            from chim.room_records import store_model_images
            images = store_model_images(Path(tmp), I.STORE, [0, 1])
            self.assertEqual([f[3] for f in faces_of(images[0])[0]], [3])
        # a store with none: the receipt as before (no note)
        store = I.Store()
        with mock.patch('chim.world.resolved_image', return_value=(clean, clean_render)):
            store.model_id({'name': 'i/sparkles_test@s1', 'lumps': None, 'texture_keys': []}, {})
        with tempfile.TemporaryDirectory() as tmp:
            receipt = store.write(tmp)
        self.assertNotIn('short_faces_left_out', receipt)
        self.assertEqual(json.loads(json.dumps(receipt))['models'], 1)


if __name__ == '__main__':
    unittest.main()
