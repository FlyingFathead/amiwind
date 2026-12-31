# SPDX-License-Identifier: GPL-3.0-only
"""Models kept in packed blocks (STORAGE-AUDIT-SINGLE-PARTITION-77): the engine's two model loaders (model.c,
model_alias_stream.inc) give for a packed model what they give for the plain one, and refuse a damaged one."""
import os
import random
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import blockfile_fixture as fixture  # noqa: E402

HEAD = 84           # a model's own header, never packed (engine/aga/src/aw_blockfile.h)


def model(rng, width=256, height=256, vertices=300, triangles=500, frames=8, skin=None, grouped=False, shape=None):
    """A model as the converter writes it. SKIN, SHAPE: what stands in place of the pixels, of the ST and triangle blocks."""
    out = struct.pack('<4si3f3ff3f8if', b'IDPO', 6, .5, .5, .5, -9., -9., -9., 20., 0., 0., 24., 1, width, height, vertices,
                      triangles, frames, 0, 3, 1.)
    assert len(out) == HEAD
    pixels = bytes((x * 7 + y * 3 + rng.randrange(3)) & 255 for y in range(height) for x in range(width))
    kind = struct.pack('<iif', 1, 1, .1) if grouped else struct.pack('<i', 0)
    out += kind + pixels if skin is None else skin
    out += shape if shape is not None else b''.join(
        struct.pack('<3i', 0, rng.randrange(width), rng.randrange(height)) for _ in range(vertices)) + b''.join(
        struct.pack('<4i', 1, *(rng.randrange(vertices) for _ in range(3))) for _ in range(triangles))
    for f in range(frames):
        boxed = bytes(4) + bytes([200, 200, 200, 0])
        points = b''.join(bytes([v * 5 + f & 255, v * 3 & 255, v + f * 2 & 255, v & 127]) for v in range(vertices))
        out += struct.pack('<i', 0) + boxed + (b'f%d' % f).ljust(16, b'\0') + points
    return out


def pack(raw, filters=fixture.FILTERS):
    """RAW as a packed model, or None when that is not shorter."""
    rest = fixture.pack(raw[HEAD:], filters=filters)
    return raw[:HEAD] + rest if rest else None


@unittest.skipUnless(fixture.ZSTD, 'no Zstandard library here')
class PackedModel(unittest.TestCase):
    def load(self, lines, root, before=0):
        import test_aga_native_source as native
        source = ROOT / 'engine/aga/src'
        names = [*native.SKEL_MODEL, 'mathlib.c', 'aw_blockfile.c', 'aw_zstd.c']
        listed = Path(root) / 'models.txt'
        listed.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        native.NativeSourceTests().compile_run('aga_packed_model_test.c', [source / n for n in names],
                                               cflags=['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                                       '-Wl,--wrap=malloc', '-Wl,--wrap=fclose'],
                                               arguments=[str(listed), str(root), str(before)])

    def test_loaders_give_the_same_for_packed_and_plain_models(self):
        rng = random.Random(79)
        noise = bytes(rng.randrange(256) for _ in range(128 * 128))
        key, shape_key = b'0123456789abcdef', b'fedcba9876543210'
        blocks = b''.join(struct.pack('<3i', 0, k & 63, k * 3 & 63) for k in range(900)) + b''.join(
            struct.pack('<4i', 1, k % 900, (k + 1) % 900, (k + 7) % 900) for k in range(1500))
        shared = b'AWSK' + key + struct.pack('<I', len(noise))
        shaped = b'AWSH' + shape_key + struct.pack('<2I', 900 * 12, 1500 * 16)
        models = {
            'usual': model(rng),
            'one block': model(rng, 16, 16, 20, 30, 3),
            'over 512 KiB': model(rng, 1024, 480, 900, 1500, 8),
            'a skin that does not pack': model(rng, 128, 128, 900, 1500, 4, skin=struct.pack('<i', 0) + noise),
            'a grouped skin': model(rng, grouped=True),
            'shared skin': model(rng, 128, 128, 900, 1500, 12, skin=shared),
            'shared skin and shape': model(rng, 128, 128, 900, 1500, 12, skin=shared, shape=shaped),
            'shared shape': model(rng, 128, 128, 900, 1500, 4, shape=shaped),
        }
        with tempfile.TemporaryDirectory(prefix='amiwind-packed-model-') as tmp:
            tmp = Path(tmp)
            (tmp / 'progs/skins').mkdir(parents=True)
            (tmp / 'progs/shapes').mkdir()
            (tmp / 'progs/skins' / (key.decode() + '.awk')).write_bytes(noise)
            (tmp / 'progs/shapes' / (shape_key.decode() + '.aws1')).write_bytes(blocks)
            before = 13                         # a model may lie inside another file: its place does not start at 0
            lines = []

            def put(name, data):
                (tmp / name).write_bytes(b'p' * before + data)
                return tmp / name

            # the longest model the builder packs, of a kind the stream leaves to the whole-file loader; one a triangle longer
            # stays plain, and so does the case that was packed before and that no loader took
            from chim import modelpack
            longest = model(rng, 1024, 480, 900, 460, 4, grouped=True)
            self.assertEqual(len(longest), 512 * 1024)
            made = modelpack.packed(longest, 16384)
            self.assertLess(len(made), len(longest))
            lines.append('= %s\t%s' % (put('longest', longest), put('longest-packed', made)))
            for triangles, frames in ((461, 4), (500, 8)):
                longer = model(rng, 1024, 480, 900, triangles, frames, grouped=True)
                self.assertEqual(modelpack.packed(longer, 16384), longer)
            for n, (name, raw) in enumerate(models.items()):
                for filters in (((0, 0),), fixture.FILTERS):
                    packed = pack(raw, filters)
                    self.assertIsNotNone(packed, name)
                    lines.append('= %s\t%s' % (put('plain%d' % n, raw), put('packed%d-%d' % (n, len(filters)), packed)))
            # damage: one bit anywhere behind the header and the mark, a cut, bytes too many; after each a good one again
            good = lines[0]
            for n, name in enumerate(('usual', 'shared skin and shape')):
                packed = pack(models[name])
                for k in range(30):
                    bad = bytearray(packed)
                    bad[HEAD + 4 + (k if k < 12 else rng.randrange(len(packed) - HEAD - 4))] ^= 1 << rng.randrange(8)
                    lines += ['! %s' % put('bad%d-%d' % (n, k), bytes(bad))] + ([good] if k % 10 == 0 else [])
                lines += ['! %s' % put('cut%d' % n, packed[:-1]), '! %s' % put('short%d' % n, packed[:HEAD + 30]),
                          '! %s' % put('long%d' % n, packed + b'\0'), good]
                # cut right behind the mark, inside the block file's own header, and inside its first row
                lines += ['! %s' % put('cut%d-%d' % (n, k), packed[:k]) for k in (88, 89, 107, 108, 112, 113)] + [good]
            # a kind the stream leaves to the whole-file loader, damaged behind what the stream reads of it: the loader has no other
            # way to it (a raw read of the packed file ends the program on a block that cannot be read)
            raw = model(random.Random(8312), vertices=900, triangles=300, grouped=True)
            packed = modelpack.packed(raw, 16384)
            self.assertLess(len(packed), len(raw))
            lines.append('= %s\t%s' % (put('left', raw), put('left-packed', packed)))
            for k in range(20):
                bad = bytearray(packed)
                bad[-1 if k == 0 else rng.randrange(HEAD + 4, len(packed))] ^= 1 << rng.randrange(8)
                lines.append('? %s' % put('left-bad%d' % k, bytes(bad)))
            lines += ['? %s' % put('left-cut%d' % k, packed[:-k]) for k in (1, 360, 5000)] + [lines[-21]]
            # sound itself, its shared skin or shape not there
            gone = b'00000000deadbeef'
            lines += ['- %s' % put('no-skin', pack(model(rng, 128, 128, 900, 1500, 12, skin=shared.replace(key, gone)))),
                      '- %s' % put('no-shape', pack(model(rng, 128, 128, 900, 1500, 4, shape=shaped.replace(shape_key, gone)))), good]
            self.load(lines, tmp, before)

    def test_named_models_of_a_real_image(self):
        # AMIWIND_PACKED_MODELS: "LIST ID1": a list as this test's own of an image's models and their packed forms, and the
        # folder their shared skins, shapes and animation tables are in (read only)
        named = os.environ.get('AMIWIND_PACKED_MODELS', '').split()
        if not named:
            return                              # the models above stand for them in the suite
        import test_aga_native_source as native
        source = ROOT / 'engine/aga/src'
        native.NativeSourceTests().compile_run('aga_packed_model_test.c', [
            source / n for n in (*native.SKEL_MODEL, 'mathlib.c', 'aw_blockfile.c', 'aw_zstd.c')],
            cflags=['-O2', '-Wl,--wrap=malloc', '-Wl,--wrap=fclose'], arguments=[named[0], named[1], '0'])


if __name__ == '__main__':
    unittest.main()
