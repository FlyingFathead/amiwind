# SPDX-License-Identifier: GPL-3.0-only
"""Files kept packed as a whole, and packed records of the area table (STORAGE-AUDIT-SINGLE-PARTITION-77): COM_LoadFile
(common.c, the sounds) gives the plain file's bytes and length and refuses a damaged one; aw_inventory.c answers from packed
records what it answers from plain ones."""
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

SOURCE = ROOT / 'engine/aga/src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
MOST = 768 * 1024           # engine/aga/src/aw_blockfile.h AW_MODELPACK_MOST


def wave(rng, samples, noise=12):
    """A sound as the converter writes it: 8 bits, mono, a tone with a little noise."""
    data = bytes(128 + int(60 * ((k // 9) % 7 - 3) / 3) + rng.randrange(-noise // 2, noise // 2 + 1) for k in range(samples))
    data += b'\0' * (len(data) & 1)
    return b'RIFF' + struct.pack('<I', 36 + len(data)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 11025, 11025, 1, 8) \
        + b'data' + struct.pack('<I', samples) + data


def pack_areas(path, filters=fixture.FILTERS):
    """areas.awa with every record packed where that makes it shorter: the index's offsets and stored lengths follow, all
    else stays. How many were packed, of how many."""
    raw = path.read_bytes()
    count = struct.unpack_from('<I', raw, 4)[0]
    rows = [list(struct.unpack_from('<3I', raw, 24 + 12 * k)) for k in range(count)]
    order = sorted(range(count), key=lambda k: rows[k][1])
    first = rows[order[0]][1]
    out, packed = bytearray(raw[:first]), 0
    for k in order:
        key, at, size = rows[k]
        body = raw[at:at + size]
        made = fixture.pack(body, filters=filters) if size <= MOST else None
        packed += made is not None
        struct.pack_into('<3I', out, 24 + 12 * k, key, len(out), len(made or body))
        out += made or body
    last = max(at + size for _key, at, size in rows)
    path.write_bytes(bytes(out) + raw[last:])
    return packed, count


@unittest.skipUnless(fixture.ZSTD, 'no Zstandard library here')
class PackedFile(unittest.TestCase):
    READER = ('aw_blockfile.c', 'aw_zstd.c', 'crc.c', 'mathlib.c')

    def run_files(self, lines, root, cflags=('-O1', *SANITIZE)):
        import test_aga_native_source as native
        listed = Path(root) / 'files.txt'
        listed.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        native.NativeSourceTests().compile_run('aga_packed_file_test.c', [SOURCE / n for n in self.READER],
                                               cflags=[*cflags, '-Wl,--wrap=fopen', '-Wl,--wrap=fclose'], arguments=[str(listed)])

    def test_a_packed_sound_loads_as_the_plain_one(self):
        rng = random.Random(80)
        with tempfile.TemporaryDirectory(prefix='amiwind-packed-file-') as tmp:
            tmp = Path(tmp)
            lines = []

            def put(name, data):
                (tmp / name).write_bytes(data)
                return tmp / name

            sizes = (900, 5000, 16384 - 44, 16384 - 43, 40000, 131072, MOST - 44)
            for n, samples in enumerate(sizes):
                raw = wave(rng, samples)
                for filters in (((0, 0),), fixture.FILTERS):
                    packed = fixture.pack(raw, filters=filters)
                    self.assertIsNotNone(packed, samples)
                    lines.append('= %s\t%s' % (put('plain%d.wav' % n, raw), put('packed%d-%d.wav' % (n, len(filters)), packed)))
            for name, data in (('empty', b''), ('short', b'SFB'), ('four', b'RIFF'), ('text', b'one\ntwo\n')):
                same = put(name + '.txt', data)
                lines.append('= %s\t%s' % (same, same))
            good = lines[2]
            packed = fixture.pack(wave(rng, 50000), filters=fixture.FILTERS)
            for k in range(40):
                bad = bytearray(packed)
                bad[4 + (k if k < 20 else rng.randrange(len(packed) - 4))] ^= 1 << rng.randrange(8)
                lines += ['! %s' % put('bad%d.wav' % k, bytes(bad))] + ([good] if k % 10 == 0 else [])
            over = fixture.pack(wave(rng, MOST))
            lines += ['! %s' % put('cut.wav', packed[:-1]), '! %s' % put('head.wav', packed[:20]), '! %s' % put('mark.wav', b'SFB1x'),
                      '! %s' % put('long.wav', packed + b'\0'), '! %s' % put('over.wav', over), good]
            self.run_files(lines, tmp)

    def test_named_sounds_of_a_real_image(self):
        # AMIWIND_PACKED_FILES: a list as this test's own of an image's sounds and their packed forms (read only)
        named = os.environ.get('AMIWIND_PACKED_FILES', '')
        if not named:
            return                                  # the sounds above stand for them in the suite
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run(
            'aga_packed_file_test.c', [SOURCE / n for n in self.READER],
            cflags=['-O2', '-Wl,--wrap=fopen', '-Wl,--wrap=fclose'], arguments=[named])


@unittest.skipUnless(fixture.ZSTD, 'no Zstandard library here')
class PackedAreas(unittest.TestCase):
    INVENTORY = ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c')

    def answers(self, check, make, more=()):
        """The area table's own checks (tests/test_aga_native_source.py) again, on packed records."""
        import test_aga_native_source as native
        for filters in (((0, 0),), fixture.FILTERS):
            with self.subTest(filters=filters), tempfile.TemporaryDirectory(prefix='amiwind-packed-area-') as tmp:
                id1 = Path(tmp) / 'id1'
                make(native, id1)
                packed, count = pack_areas(id1 / 'areas.awa', filters)
                self.assertGreater(packed, count // 2)
                native.NativeSourceTests().compile_run(
                    check, [*(SOURCE / n for n in (*self.INVENTORY, *more, 'aw_blockfile.c', 'aw_zstd.c')),
                            ROOT / 'tests/aga_packed_areas.c'], cflags=SANITIZE, arguments=[str(id1)])

    def test_area_tables(self):
        self.answers('aga_area_tables_test.c', lambda native, id1: native.area_fixture(id1))

    def test_corner_crossing(self):
        self.answers('aga_corner_read_test.c', lambda native, id1: native.corner_fixture(id1))

    def test_levelled_contents(self):
        self.answers('aga_levelled_contents_test.c', lambda native, id1: native.levelled_fixture(id1),
                     ('chim/chim_actor_table.c', 'chim/chim_format.c'))


if __name__ == '__main__':
    unittest.main()
