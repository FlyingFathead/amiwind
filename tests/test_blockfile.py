# SPDX-License-Identifier: GPL-3.0-only
"""Game files kept in packed blocks and read as if they were whole (STORAGE-AUDIT-SINGLE-PARTITION-77): the reader
(engine/aga/src/aw_blockfile.c) with its decoder (aw_zstd.c) against files packed by the Zstandard library itself."""
import os
import random
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import blockfile_fixture as fixture  # noqa: E402

WARN = ['-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter', '-Wno-sign-compare', '-Wno-missing-field-initializers']


def contents():
    """name -> bytes: what the game's files are like, and the odd ones."""
    rng = random.Random(79)
    words = [bytes(rng.randrange(256) for _ in range(rng.randrange(2, 14))) for _ in range(300)]
    text = b''.join(rng.choice(words) for _ in range(40000))
    noise = bytes(rng.randrange(256) for _ in range(40000))
    records = b''.join(struct.pack('>4H4f', i & 7, i, i * 3 & 0xffff, 9, i * 0.25, 64.0, -i * 0.5, 1.0) for i in range(9000))
    return {
        'words': text,
        'records': records,
        'one block': text[:5000],
        'exactly two blocks': text[:32768],
        'one byte into the third': text[:32769],
        'zeros': bytes(150000),
        'a block kept as it is': text[:16384] + noise[:16384] + records[:10000],
        'the last block kept as it is': bytes(32768) + noise[:9000],
    }


@unittest.skipUnless(fixture.ZSTD, 'no Zstandard library here')
class PackedFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix='amiwind-blockfile-')
        cls.tmp = Path(cls.folder.name)
        from project_version import generate_native
        generate_native(ROOT / 'VERSION', cls.tmp)
        cls.exe = cls.tmp / 'check'
        made = subprocess.run([os.environ.get('CC', 'gcc'), '-std=gnu89', '-O1', '-g', *WARN, '-fsanitize=address,undefined',
                               '-fno-sanitize-recover=all', '-I' + str(cls.tmp), '-I' + str(SRC),
                               str(ROOT / 'tests/aga_blockfile_test.c'), str(SRC / 'aw_blockfile.c'), str(SRC / 'aw_zstd.c'),
                               '-o', str(cls.exe)], capture_output=True, text=True)
        if made.returncode:
            raise AssertionError(made.stdout + made.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def run_check(self, *arguments):
        done = subprocess.run([str(self.exe), *map(str, arguments)], capture_output=True, text=True, timeout=300,
                              env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))
        self.assertEqual(done.returncode, 0, ' '.join(map(str, arguments)) + ': ' + done.stdout + done.stderr)
        return done.stdout.strip()

    def write(self, name, data):
        path = self.tmp / name
        path.write_bytes(data)
        return path

    def test_every_read_gives_the_files_own_bytes(self):
        for name, data in contents().items():
            for filters, every in ((((0, 0),), False), (fixture.FILTERS, False), (fixture.FILTERS[1:], True)):
                for base in (0, 777):
                    with self.subTest(file=name, filters=filters, every=every, base=base):
                        packed = fixture.pack(data, filters=filters, every=every)
                        self.assertIsNotNone(packed)
                        self.assertLess(len(packed), len(data))
                        out = self.run_check('read', self.write('packed', b'x' * base + packed),
                                             self.write('plain', data), base)
                        self.assertIn('read ok', out)
                        self.assertNotIn(' 0 unpacked', out)
                        if 'kept as it is' in name:
                            self.assertNotIn(' 0 as they are', out)

    def refused(self, data, total):
        out = self.run_check('open', self.write('packed', data), total)
        self.assertTrue(out.startswith('refused: '), out)
        return out[len('refused: '):]

    def test_only_a_sound_file_of_the_known_true_length_opens(self):
        data = contents()['words']
        packed = fixture.pack(data)
        self.assertEqual(self.run_check('open', self.write('packed', packed), len(data)), 'opens')
        self.assertEqual(self.refused(packed, len(data) + 1), 'of another true length')
        self.assertEqual(self.refused(packed, len(data) - 1), 'of another true length')
        # a whole file is not taken for a packed one, nor a file that merely begins like one
        self.assertEqual(self.refused(data[:-1], len(data)), 'not a packed file')
        self.assertEqual(self.refused(data, len(data)), 'not shorter than its true length')
        self.assertEqual(self.refused(b'SFB1' + data[4:-9], len(data)), 'of another true length')
        self.assertEqual(self.refused(packed[:4] + packed[4:8] + struct.pack('>L', 32768) + packed[12:], len(data)),
                         'a block length not read here')
        # cut short, longer than its blocks, or with rows that do not fit together
        self.assertEqual(self.refused(packed[:-1], len(data)), 'damaged rows')
        self.assertEqual(self.refused(packed + b'\0', len(data)), 'damaged rows')
        self.assertEqual(self.refused(packed[:40], len(data)), 'too short for its rows')
        rows = 12 * (1 + (len(data) - 1) // 16384)
        rng = random.Random(1)
        for _ in range(60):
            at = 12 + rng.randrange(rows + 4)
            bad = bytearray(packed)
            bad[at] ^= 1 << rng.randrange(8)
            self.assertEqual(self.refused(bytes(bad), len(data)), 'damaged rows')

    def test_a_row_of_its_own_right_sum_that_lies_is_refused(self):
        # the rows' sum is only as good as its writer: a row out of place, one past the end, one longer than its block, one
        # called kept as it is that is shorter; a filter of one byte, of more than 64, a difference without a filter, a bit
        # nobody has given a meaning, a filter on a block kept as it is
        data = contents()['words']
        packed = fixture.pack(data)
        count = 1 + (len(data) - 1) // 16384
        first = struct.unpack_from('>3L', packed, 16)
        for change in ((1, first[1], first[2]), (0, first[1] | 0x80000000, first[2]), (0, 16385, first[2]), (0, 0, first[2]),
                       (0, 16384, first[2]), (0, first[1] | 1 << 16, first[2]), (0, first[1] | 65 << 16, first[2]),
                       (0, first[1] | 1 << 24, first[2]), (0, first[1] | 4 << 16 | 1 << 25, first[2]),
                       (0, first[1] | 1 << 30, first[2]), (0, 16384 | 0x80000000 | 4 << 16, first[2])):
            rows = struct.pack('>3L', *change) + packed[28:16 + 12 * count]
            bad = packed[:12] + struct.pack('>L', zlib.crc32(rows)) + rows + packed[16 + 12 * count:]
            self.assertEqual(self.refused(bad, len(data)), 'damaged rows')

    def test_a_filter_is_undone_exactly_and_a_wrong_one_never_passes(self):
        # every record length there is, on blocks that end inside a record and one shorter than a record; and the same block
        # with another filter in its row: its sum refuses it
        data = contents()['records'][:16384 + 5003]
        for record in range(2, 65):
            for difference in (0, 1):
                packed = fixture.pack(data, filters=((record, difference),))
                with self.subTest(record=record, difference=difference):
                    self.assertIn('read ok', self.run_check('read', self.write('packed', packed), self.write('plain', data), 0))
        short = contents()['records'][:16384 + 37]
        self.assertIn('read ok', self.run_check('read', self.write('packed', fixture.pack(short, filters=((40, 1),))),
                                                self.write('plain', short), 0))
        packed = fixture.pack(data, filters=((40, 1),))
        for other in (0, 40 << 16, 24 << 16 | 1 << 24, 41 << 16 | 1 << 24):
            form = struct.unpack_from('>L', packed, 20)[0] & 0xffff | other
            rows = packed[16:20] + struct.pack('>L', form) + packed[24:40]
            bad = packed[:12] + struct.pack('>L', zlib.crc32(rows)) + rows + packed[40:]
            self.assertIn('blocks good 1, bad 1', self.run_check('damage', self.write('packed', bad), self.write('plain', data)))

    @staticmethod
    def literals(made):
        """(streams, bytes they make) of a frame's first block's Huffman literals, or None when it has none (RFC 8878)."""
        head = made[4]
        at = 5 + (0 if head & 32 else 1) + (1 << (head >> 6) if head >> 6 else head >> 5 & 1)
        if made[at] >> 1 & 3 != 2 or made[at + 3] & 3 != 2:
            return None
        form, low = made[at + 3] >> 2 & 3, int.from_bytes(made[at + 3:at + 7], 'little')
        return 4 if form else 1, low >> 4 & (1 << {0: 10, 1: 10, 2: 14, 3: 18}[form]) - 1

    def test_the_decoder_stays_inside_its_buffers_whatever_the_frame(self):
        # every kind of block the packer makes, and four Huffman streams whose last is one, two or three bytes shorter than
        # the others; under the address and undefined-behaviour checks, in buffers of exactly their size
        rng = random.Random(4)
        letters = [bytes(rng.choices(b'etaoinshrdlu', (20, 13, 11, 9, 7, 5, 4, 3, 2, 2, 1, 1), k=n))
                   for n in (40, 200, 1021, 1022, 1023, 1024, 5001, 5002, 5003, 16381, 16382, 16383, 16384)]
        parts = [*letters, *(data[k:k + 16384] for data in contents().values() for k in (0, 32768) if data[k:]),
                 b'\7' * 9000, bytes(rng.randrange(256) for _ in range(3000)), b'x', letters[6] + letters[6][:4000]]
        shapes, rows = set(), []
        for part in parts:
            for level in (1, 3, 19):
                made = fixture.frame(part, level)
                shapes.add(self.literals(made))
                rows.append(struct.pack('<2L', len(made), len(part)) + made + part)
        self.assertEqual({n % 4 for streams, n in filter(None, shapes) if streams == 4}, {0, 1, 2, 3})
        self.assertIn(1, {streams for streams, _ in filter(None, shapes)})
        out = self.run_check('fuzz', self.write('frames', b''.join(rows)), 300)
        self.assertIn('fuzz ok: %d frames' % len(rows), out)

    def test_a_damaged_block_is_never_given_out(self):
        # one bit changed anywhere in the blocks: that block fails, each other gives its own bytes
        data = contents()['a block kept as it is']
        packed = fixture.pack(data)
        plain = self.write('plain', data)
        start = 16 + 12 * (1 + (len(data) - 1) // 16384)
        self.assertIn('blocks good 3, bad 0', self.run_check('damage', self.write('packed', packed), plain))
        rng = random.Random(2)
        for _ in range(80):
            bad = bytearray(packed)
            bad[rng.randrange(start, len(bad))] ^= 1 << rng.randrange(8)
            self.assertIn('blocks good 2, bad 1', self.run_check('damage', self.write('packed', bytes(bad)), plain))


if __name__ == '__main__':
    unittest.main()
