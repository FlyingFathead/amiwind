# SPDX-License-Identifier: GPL-3.0-only
"""Disk-only SFB1 sound files and individually addressed AWA1 records."""
import struct

from chim import filepack, modelpack, pack_cache
from chim.modelpack import MAX_BODY

AREA = 'id1/areas.awa'
INDEX = struct.Struct('<III')


def is_sound(name):
    return name.startswith('id1/sound/') and name.lower().endswith('.wav')


def is_area(name):
    return name == AREA


def image_sounds(args, boot, out, jobs):
    return modelpack.image_files(args, boot, out, jobs, 'sound', is_sound, sound, unsound)


def image_areas(args, boot, out, jobs):
    return modelpack.image_files(args, boot, out, jobs, 'area', is_area, areas, unareas, 24)


def sound(raw, step):
    if raw[:4] == b'SFB1':
        raise ValueError('expected plain sound')
    return filepack.pack(raw, step) if len(raw) <= MAX_BODY and _wave(raw) else raw


def _wave(raw):
    if (len(raw) < 12 or raw[:4] != b'RIFF' or raw[8:12] != b'WAVE'
            or int.from_bytes(raw[4:8], 'little') + 8 != len(raw)):
        return False
    # LIST and other optional chunks can precede the samples.
    pos, fmt, samples = 12, False, False
    while pos + 8 <= len(raw):
        tag, n = struct.unpack_from('<4sI', raw, pos)
        pos += 8 + n
        if pos > len(raw):
            return False
        if tag == b'fmt ' and n >= 16:
            fmt = True
        if tag == b'data' and fmt:
            samples = True
        if pos < len(raw):
            pos += n % 2
    return samples and pos == len(raw)


def unsound(data, expected):
    if len(data) == expected:
        return data
    if expected > MAX_BODY:
        raise ValueError('SFB1 sound exceeds reader limit')
    raw = filepack.unpack(data, expected)
    if not _wave(raw):
        raise ValueError('invalid SFB1 sound')
    return raw


def _records(data):
    # prepare_area_tables.build: two directories with zero-based area indices,
    # then one container key per 256 entries. Only INDEX has absolute offsets.
    if len(data) < 24 or data[:4] != b'AWA1':
        raise ValueError('invalid area table')
    count, items, ni, containers, nc = struct.unpack_from('<5I', data, 4)
    base = containers + nc * 8 + (nc + 255) // 256 * 4
    if items != 24 + count * INDEX.size or containers != items + ni * 8 or base > len(data):
        raise ValueError('invalid AWA1 directories')
    entries = []
    last = -1
    for i, (key, offset, size) in enumerate(INDEX.iter_unpack(data[24:items])):
        if key <= last or size < 16 or offset + size > len(data):
            raise ValueError('invalid AWA1 record')
        entries.append((offset, size, 24 + i * INDEX.size))
        last = key
    entries.sort()
    at = base
    for offset, size, _ in entries:
        if offset != at:
            raise ValueError('non-contiguous AWA1 records')
        at += size
    if at != len(data):
        raise ValueError('trailing AWA1 data')
    return base, entries


def _pack_record(record, step):
    return filepack.pack(record, step, minimum=1)


def _areas(data, step, expected):
    base, entries = _records(data)
    out = bytearray(data[:base])
    for start, length, index in entries:
        record = data[start:start + length]
        if step is None and record[:4] == b'SFB1':
            size = int.from_bytes(record[4:8], 'big')
            if not length < size <= MAX_BODY or len(out) + size > expected:
                raise ValueError('invalid packed area length')
            record = filepack.unpack(record, size)
        if record[:4] != b'AWB1':
            raise ValueError('expected AWB1 area')
        if step is not None and length <= MAX_BODY:
            record = pack_cache.encode('area-record', record, step, _pack_record)
        # Preserve the physical order (usually different from key order).
        struct.pack_into('<II', out, index + 4, len(out), len(record))
        out.extend(record)
    if expected is not None and len(out) != expected:
        raise ValueError('restored AWA1 length mismatch')
    return bytes(out)


def areas(data, step):
    if step not in filepack.STEPS:
        raise ValueError('invalid area block size')
    return _areas(data, step, None)


def unareas(data, expected):
    return _areas(data, None, expected)
