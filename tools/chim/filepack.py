# SPDX-License-Identifier: GPL-3.0-only
"""Optional SFB1 disk representation of a CHIM world's indexed frame and sector files.

world.cwi stays logical. A reader uses SFB1 only for a file shorter than its
indexed length. Integers are big endian except inside the Zstandard frame.
The codec is loaded only when needed. Each call to libzstd uses a separate
context so workers can run concurrently without sharing mutable codec state.
"""
import ctypes as C
import hashlib
import json
import os
import struct
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from chim import format as F

STEPS = (16384,)
FILTERS = ((0, False), (4, False), (16, False), (24, True), (40, True))
DIFFERENCE = 1 << 24
RESERVED = 0x7E000000
HEADER = struct.Struct('>4sIII')
ROW = struct.Struct('>III')
RAW = 1 << 31
LEVEL = 19


@lru_cache(maxsize=1)
def _library():
    from ctypes.util import find_library
    name = find_library('zstd')
    if not name:
        raise RuntimeError('--chim-file-blocks needs libzstd on the build machine')
    lib = C.CDLL(name)
    size, ptr = C.c_size_t, C.c_void_p
    for function, result, params in (
        ('ZSTD_isError', C.c_uint, (size,)),
        ('ZSTD_compressBound', size, (size,)),
        ('ZSTD_compress', size, (ptr, size, ptr, size, C.c_int)),
        ('ZSTD_findFrameCompressedSize', size, (ptr, size)),
        ('ZSTD_decompress', size, (ptr, size, ptr, size)),
        ('ZSTD_versionNumber', C.c_uint, ()),
    ):
        fn = getattr(lib, function)
        fn.argtypes, fn.restype = params, result
    return lib


def _compress(data):
    lib = _library()
    buf = C.create_string_buffer(lib.ZSTD_compressBound(len(data)))
    n = lib.ZSTD_compress(buf, len(buf), data, len(data), LEVEL)
    if lib.ZSTD_isError(n):
        raise ValueError('SFB1 compression failed')
    return buf[:n]


def _decode(data, size):
    # The single-segment flag is mandatory. All other low bits must be zero.
    if len(data) < 6 or data[:4] != b'\x28\xb5\x2f\xfd' or data[4] & 63 != 32:
        raise ValueError('invalid SFB1 Zstandard header')
    width = (1, 2, 4, 8)[data[4] >> 6]
    declared = int.from_bytes(data[5:5 + width], 'little') + (256 if width == 2 else 0)
    lib = _library()
    if declared != size or lib.ZSTD_findFrameCompressedSize(data, len(data)) != len(data):
        raise ValueError('invalid SFB1 Zstandard frame length')
    buf = C.create_string_buffer(size)
    if lib.ZSTD_decompress(buf, size, data, len(data)) != size:
        raise ValueError('invalid SFB1 Zstandard block')
    return buf.raw


def _filter(block, width, difference, *, reverse=False):
    """Transpose whole records only. Differences wrap at one byte in each column."""
    if not width:
        return block
    import numpy as np
    count = len(block) // width
    if count == 0:
        return block
    size = count * width
    a = np.frombuffer(block, dtype=np.uint8, count=size)
    if reverse:
        rows = a.reshape(width, count).T
        if difference:
            rows = np.cumsum(rows, axis=0, dtype=np.uint8)
        return rows.tobytes() + block[size:]
    rows = a.reshape(count, width)
    if difference:
        delta = rows.copy()
        delta[1:] = rows[1:] - rows[:-1]
        rows = delta
    return rows.T.tobytes() + block[size:]


def _best_frame(raw):
    """Prefer raw if no frame shrinks it, otherwise the first shortest frame."""
    block, flags = raw, RAW
    for width, difference in FILTERS:
        frame = _compress(_filter(raw, width, difference))
        if len(frame) < len(block):
            block = frame
            flags = (width << 16) | (DIFFERENCE if difference else 0)
    return block, flags | len(block)


def pack(data, step=16384, *, minimum=512):
    """Return original bytes unless the envelope saves at least minimum bytes (1 for embedded records)."""
    if step not in STEPS or len(data) >= F.FFS_MAX_PACK:
        raise ValueError('invalid SFB1 block or file size')
    if minimum not in (1, 512):
        raise ValueError('invalid SFB1 savings threshold')
    if len(data) <= minimum + HEADER.size + ROW.size:
        return data
    rows, payload = bytearray(), bytearray()
    for offset in range(0, len(data), step):
        raw = data[offset:offset + step]
        block, flags = _best_frame(raw)
        rows.extend(ROW.pack(len(payload), flags, zlib.crc32(raw)))
        payload.extend(block)
    if HEADER.size + len(rows) + len(payload) > len(data) - minimum:
        return data
    return HEADER.pack(b'SFB1', len(data), step, zlib.crc32(rows)) + rows + payload


def unpack(data, expected):
    """Use the independent index length. Equal-sized data stays raw even if it starts with SFB1."""
    if not 0 <= expected < F.FFS_MAX_PACK or len(data) > expected:
        raise ValueError('invalid CHIM file length')
    if len(data) == expected:
        return data
    if len(data) < HEADER.size:
        raise ValueError('short SFB1 header')
    magic, total, step, crc = HEADER.unpack_from(data)
    if magic != b'SFB1' or total != expected or step not in STEPS:
        raise ValueError('invalid SFB1 header or index length')
    start = HEADER.size + ROW.size * ((total + step - 1) // step)
    rows = data[HEADER.size:start]
    if start >= len(data) or zlib.crc32(rows) != crc:
        raise ValueError('invalid SFB1 row table')
    result = bytearray()
    at = start
    for offset, flags, check in ROW.iter_unpack(rows):
        want = min(step, total - len(result))
        n = flags & 0xFFFF
        width, difference = (flags >> 16) & 255, bool(flags & DIFFERENCE)
        if (flags & RESERVED or width == 1 or width > 64 or (difference and not width)
                or (flags & RAW and width)):
            raise ValueError('invalid SFB1 filter flags')
        if (offset != at - start or not 0 < n <= want or at + n > len(data)
                or bool(flags & RAW) != (n == want)):
            raise ValueError('invalid SFB1 block range or raw flag')
        chunk = data[at:at + n]
        decoded = (chunk if flags & RAW else
                   _filter(_decode(chunk, want), width, difference, reverse=True))
        if zlib.crc32(decoded) != check:
            raise ValueError('SFB1 block CRC mismatch')
        result.extend(decoded)
        at += n
    if at != len(data) or len(result) != total:
        raise ValueError('invalid SFB1 trailing data')
    return bytes(result)


def _inventory(root):
    from chim import reach  # noqa: F401 (register the extended index formats)
    index = root / 'world.cwi'
    if index.is_symlink() or not index.is_file():
        raise ValueError('missing or linked world.cwi')
    index_data = index.read_bytes()
    # Store readers register their own format versions. A standalone pack
    # must not depend on the import order of the rest of the image builder.
    if index_data[8:12] == struct.pack('>HH', 0, 12):
        from chim import placement_light  # noqa: F401
    elif index_data[8:12] == struct.pack('>HH', 0, 13):
        from chim import room_records  # noqa: F401
    entries = {}
    names = {'world.cwi'}
    for row in F.read_index(index_data)[1]:
        rel = row['path']
        key = rel.lower()
        if (key in names or ':' in rel or '\\' in rel or any(part in ('', '.', '..') for part in rel.split('/'))
                or row['bytes'] >= F.FFS_MAX_PACK):
            raise ValueError('invalid or duplicate CHIM path or size: ' + rel)
        entries[rel] = row
        names.add(key)
    files = []

    def fail(error):
        raise error

    for folder, dirs, children in os.walk(root, onerror=fail):
        for name in dirs + children:
            if (Path(folder) / name).is_symlink():
                raise ValueError('linked file or directory in CHIM store: ' + name)
        for name in children:
            path = Path(folder) / name
            if not path.is_file():
                raise ValueError('not a CHIM file: ' + name)
            files.append(path.relative_to(root).as_posix())
    missing = set(entries).difference(files)
    if missing:
        raise ValueError('missing CHIM file: ' + min(missing))
    return index_data, entries, sorted(files)


def pack_store(chim_root, out, jobs, step=16384, *, kind='store'):
    """Publish a new mirror only after every file verifies. The receipt stays outside the volume."""
    from chim import pack_cache
    source = Path(chim_root).resolve(strict=True)
    target = Path(out).absolute()
    if (step not in STEPS or jobs < 1 or target.is_symlink() or target.exists()
            or source in target.resolve().parents):
        raise ValueError('expected a new output outside the CHIM store, valid step and positive job count')
    index, entries, files = _inventory(source)
    version = _library().ZSTD_versionNumber()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix='.sfb-') as work:
        mirror = Path(work) / 'chim'
        mirror.mkdir()

        def copy(rel):
            path = source / rel
            row = entries.get(rel)
            if row and path.stat().st_size != row['bytes']:
                raise ValueError('index length mismatch: ' + rel)
            raw = path.read_bytes()
            if row and (len(raw) != row['bytes'] or zlib.crc32(raw) != row['crc']):
                raise ValueError('index length or CRC mismatch: ' + rel)
            if rel == 'world.cwi' and raw != index:
                raise ValueError('world.cwi changed while packing')
            eligible = row and rel.lower().endswith(('.ccs', '.ccf'))
            stored = pack_cache.encode(kind, raw, step, pack) if eligible else raw
            dest = mirror / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as stream:
                stream.write(stored)
            actual = dest.read_bytes()
            if actual != stored or (eligible and unpack(actual, row['bytes']) != raw):
                raise ValueError('SFB1 mirror verification failed: ' + rel)
            return dict(path=rel, before=len(raw), after=len(actual),
                        source_sha256=hashlib.sha256(raw).hexdigest(),
                        result_sha256=hashlib.sha256(actual).hexdigest())

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            rows = list(pool.map(copy, files))
        receipt = dict(format='SFB1', step=step, level=LEVEL, zstd_version=version,
                       count=len(rows), packed=sum(r['after'] < r['before'] for r in rows),
                       before=sum(r['before'] for r in rows), after=sum(r['after'] for r in rows), files=rows)
        mirror.rename(target)
    return receipt


def add_option(parser, *, shipped=False):
    """The main builder chooses the image format. Image commands keep explicit inputs for replay."""
    parser.add_argument('--chim-single-volume', action='store_true', default=shipped,
                        help='Fit the game on one compact FFS partition with at least 100 MiB free for saves.'
                             + (' Default for compact CHIM images.' if shipped else ''))
    if shipped:
        parser.add_argument('--no-chim-single-volume', dest='chim_single_volume', action='store_false',
                            help='Keep the world on a separate partition. Packing remains independent.')
    for flag, content in (
            ('--sound-blocks', 'sounds'),
            ('--area-blocks', 'area records'),
            ('--model-blocks', '3D models'),
            ('--chim-file-blocks', 'outdoor world data'),
            ('--chim-store-blocks', 'installed interior and expansion worlds')):
        parser.add_argument(flag, type=int, choices=(0, *STEPS) if shipped else STEPS,
                            default=16384 if shipped else None,
                            help='Losslessly pack %s in blocks of this many bytes. ' % content +
                                 ('CHIM images default to 16384. Use 0 to leave these files unpacked.'
                                  if shipped else 'Requires a compatible engine and libzstd.'))


def image_steps(steps, step, store_step=None, single=False, model_step=None, sound_step=None, area_step=None):
    """Add options to the image command only. Keep logical stages reusable."""
    if not single and all(n is None for n in (step, store_step, model_step, sound_step, area_step)):
        return steps
    flags = []
    if single:
        if '--chim-world' not in dict(steps).get('image', ()):
            raise ValueError('--chim-single-volume needs a CHIM image')
        flags.append('--chim-single-volume')
    if step is not None:
        if step not in STEPS or '--chim-world' not in dict(steps).get('image', ()):
            raise ValueError('--chim-file-blocks needs a CHIM image')
        flags.extend(['--chim-file-blocks', str(step)])
    if store_step is not None:
        if store_step not in STEPS or 'image' not in dict(steps):
            raise ValueError('--chim-store-blocks needs an image and a supported block size')
        flags.extend(['--chim-store-blocks', str(store_step)])
    for kind, size in (('model', model_step), ('sound', sound_step), ('area', area_step)):
        if size is not None:
            flag = '--' + kind + '-blocks'
            if size not in STEPS or 'image' not in dict(steps):
                raise ValueError(flag + ' needs an image and a supported block size')
            flags.extend([flag, str(size)])
    return [(name, cmd + flags if name == 'image' else cmd) for name, cmd in steps]


@contextmanager
def image_store(args, out, jobs):
    """Keep the physical mirror alive through layout, write and readback, and out of the payload."""
    step = getattr(args, 'chim_file_blocks', None)
    if step is None:
        yield None
        return
    if not getattr(args, 'chim_world', None):
        raise ValueError('--chim-file-blocks requires --chim-world')
    with tempfile.TemporaryDirectory(dir=out, prefix='.chim-blocks-') as folder:
        root = Path(folder) / 'chim'
        receipt = pack_store(Path(args.chim_world) / 'chim', root, jobs, step, kind='base')
        yield root
        report = Path(folder) / 'chim-file-blocks.json'
        report.write_text(json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n',
                          encoding='utf-8', newline='\n')
        report.replace(Path(out) / report.name)


BOOT_STORES = ('chimi', 'chimmh', 'chimsol', 'chimsea')


@contextmanager
def image_stores(args, boot, out, jobs):
    """Substitute physical copies only during disk layout, hashing and readback.

    The stage and its cache are logical. A layout may consume an entire
    store by moving it to a world partition. Restore each original even so.
    """
    step = getattr(args, 'chim_store_blocks', None)
    if step is None:
        yield None
        return
    base = Path(boot) / 'id1'
    if base.is_symlink() or not base.is_dir() or step not in STEPS:
        raise ValueError('invalid boot payload or store block size')
    stores = [name for name in BOOT_STORES if (base / name).exists() or (base / name).is_symlink()]
    if not stores:
        raise ValueError('--chim-store-blocks needs at least one installed interior or layer store')
    if any((base / name).is_symlink() or not (base / name).is_dir() for name in stores):
        raise ValueError('linked or invalid boot store')
    if Path(out).resolve().is_relative_to(Path(boot).resolve()):
        raise ValueError('store staging must be outside the boot payload')
    import shutil
    folder = Path(tempfile.mkdtemp(dir=out, prefix='.store-blocks-'))
    swapped = []
    try:
        # Validate all stores before switching the first. Never pack in place.
        records = {name: pack_store(base / name, folder / name, jobs, step) for name in stores}
        report = folder / 'chim-store-blocks.json'
        report.write_text(json.dumps(dict(step=step, stores=records), sort_keys=True, separators=(',', ':'))
                          + '\n', encoding='utf-8', newline='\n')
        for name in stores:
            path = base / name
            original = folder / ('original-' + name)
            path.rename(original)
            swapped.append((path, original))
            (folder / name).rename(path)
        yield dict(step=step, receipt=report.name, sha256=hashlib.sha256(report.read_bytes()).hexdigest(),
                   stores={name: {k: row[k] for k in ('count', 'packed', 'before', 'after')}
                           for name, row in records.items()})
        report.replace(Path(out) / report.name)
    finally:
        # Never delete a backup if restoring it fails. Leave the folder
        # for recovery in that case, including any remaining originals.
        for path, original in reversed(swapped):
            if path.exists():
                path.rename(folder / ('used-' + path.name))
            original.rename(path)
        shutil.rmtree(folder)
