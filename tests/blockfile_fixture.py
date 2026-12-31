# SPDX-License-Identifier: GPL-3.0-only
"""Packed game files for the native tests (engine/aga/src/aw_blockfile.h says the form), made with the system's Zstandard
library. The builder's own packer is not used here on purpose: a mistake both would share would not show."""
import ctypes
import struct
import zlib
from pathlib import Path


def library():
    """The Zstandard library, or None."""
    for name in ('libzstd.so.1', 'libzstd.so'):
        try:
            z = ctypes.CDLL(name)
        except OSError:
            continue
        z.ZSTD_compress.restype = z.ZSTD_compressBound.restype = ctypes.c_size_t
        z.ZSTD_compress.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int]
        z.ZSTD_compressBound.argtypes = z.ZSTD_isError.argtypes = [ctypes.c_size_t]
        return z
    return None


ZSTD = library()


def frame(data, level=19):
    room = ZSTD.ZSTD_compressBound(len(data))
    out = ctypes.create_string_buffer(room)
    n = ZSTD.ZSTD_compress(out, room, data, len(data), level)
    if ZSTD.ZSTD_isError(n):
        raise ValueError('cannot pack')
    return out.raw[:n]


FILTERS = ((0, 0), (4, 0), (16, 0), (24, 1), (40, 1))


def filtered(block, record, difference):
    """BLOCK with the filter on: written out byte by byte from the form's own words, slow and plain."""
    if not record:
        return block
    rows = len(block) // record
    out = bytearray()
    for column in range(record):
        for row in range(rows):
            at = row * record + column
            out.append((block[at] - (block[at - record] if difference and row else 0)) & 255)
    return bytes(out) + block[rows * record:]


def pack(data, step=16384, filters=((0, 0),), every=False):
    """DATA as a packed file, or None when that is not shorter. FILTERS: (record length, difference) tried on each block, the
    shortest kept; EVERY: used in turn instead, whether they help or not."""
    rows, blocks, at = [], [], 0
    for k in range(0, len(data), step):
        part = data[k:k + step]
        tried = [filters[k // step % len(filters)]] if every else filters
        made, record, difference = min(((frame(filtered(part, *f)), *f) for f in tried), key=lambda x: len(x[0]))
        form = len(made) | record << 16 | difference << 24
        if len(made) >= len(part):
            made, form = part, len(part) | 0x80000000
        rows.append(struct.pack('>3L', at, form, zlib.crc32(part)))
        blocks.append(made)
        at += len(made)
    rows = b''.join(rows)
    out = b'SFB1' + struct.pack('>3L', len(data), step, zlib.crc32(rows)) + rows + b''.join(blocks)
    return out if len(out) < len(data) else None


def pack_world(root, step=16384):
    """The frame and sector files of the CHIM world ROOT/chim (what its index's file table names) packed in place where that
    makes them shorter; how many were, of how many."""
    files = sorted(p for p in (Path(root) / 'chim').rglob('*') if p.suffix in ('.ccs', '.ccf'))
    packed = 0
    for path in files:
        made = pack(path.read_bytes(), step)
        if made:
            path.write_bytes(made)
            packed += 1
    return packed, len(files)
