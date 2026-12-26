# SPDX-License-Identifier: GPL-3.0-only
"""The readback of a written FFS partition, in slices over worker processes (BUILD-IMAGE-FINALIZE-UNDERUSED-48).

A partition the image writes is read back file by file before it is used (tools/chim/disk.py pack_partition):
every file read through amitools and compared with its source, and, for the disk-layout gate, every file's blocks
looked up. Both are pure Python over every file of the volume, so on one process the CHIM world volume of the
v0.0.76 final (49,750 files of the world, 53,027 in all) spent about 11 s on the readback and 12 s on the gate's
block walk on one core, while the other partition had long finished. Read-only opens of one partition image are
independent, so the files are cut into slices and each slice is read on a worker of its own, one volume open each;
the rows come back in file order, and the first file in that order that does not match is the one reported, as
before. With one job everything runs in the caller, file by file, as before.
"""
import hashlib
from pathlib import Path

# slices per worker: small enough that a slow slice does not hold the tail, large enough that the volume open
# (its root and bitmap blocks) is paid a few times per worker only
SLICES_PER_WORKER = 2
# below this many files the slices cost more than they save: the readback stays in the caller
SERIAL_BELOW = 2000


def _open(part, partition):
    from amitools.fs.ADFSVolume import ADFSVolume
    from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
    device = BlkDevFactory().open(str(part), read_only=True, options={'part': partition} if partition else None)
    volume = ADFSVolume(device)
    volume.open()
    return device, volume


def _read_slice(task):
    """Worker: (part, partition, pairs, blocks) -> [row, ...] in pair order, a row being
    (path, bytes, sha256, block numbers or None, size or None); the first pair whose volume file differs from its
    source ends the slice with (None, path). Raises what amitools raises for a file it cannot read."""
    part, partition, pairs, blocks = task
    from amitools.fs.FSString import FSString
    device, volume = _open(part, partition)
    rows = []
    try:
        for source, path in pairs:
            data = Path(source).read_bytes()
            if volume.read_file(FSString(path)) != data:
                rows.append((None, path))
                break
            numbers = size = None
            if blocks:
                node = volume.get_file_path_name(FSString(path))
                if node is not None:
                    numbers, size = list(node.get_block_nums()), node.get_size()
            rows.append((path, len(data), hashlib.sha256(data).hexdigest(), numbers, size))
    finally:
        device.close()
    return rows


def slices(items, jobs):
    """ITEMS cut into consecutive slices for JOBS workers (one slice when it stays in the caller)."""
    items = list(items)
    jobs = max(1, int(jobs or 1))
    if jobs == 1 or len(items) < SERIAL_BELOW:
        return [items]
    size = -(-len(items) // (jobs * SLICES_PER_WORKER))
    return [items[i:i + size] for i in range(0, len(items), size)]


def read_back(part, pairs, jobs=1, partition=None, blocks=False):
    """Read every (source, volume path) of PAIRS back from PART (one PARTITION of a combined hardfile when named),
    each compared with its source. Returns (files, nodes, mismatch): FILES [{path, bytes, sha256}] in pair order up
    to the first mismatch; NODES [(block numbers, size) or None] beside them when BLOCKS (None: the volume has no
    such file); MISMATCH the first path in pair order whose file differs, or None. JOBS workers read the slices."""
    pairs = [(str(source), str(path)) for source, path in pairs]
    work = [(str(part), partition, chunk, blocks) for chunk in slices(pairs, jobs)]
    if len(work) == 1:
        results = iter([_read_slice(work[0])])
    else:
        from build_parallel import ordered_map
        results = ordered_map(_read_slice, work, min(int(jobs), len(work)))
    files, nodes = [], []
    try:
        for rows in results:
            for row in rows:
                if row[0] is None:
                    return files, nodes, row[1]
                path, size, digest, numbers, node_size = row
                files.append({'path': path, 'bytes': size, 'sha256': digest})
                nodes.append(None if numbers is None else (numbers, node_size))
    finally:
        # a mismatch ends the readback where the serial one ended: the slices after it are not waited for
        close = getattr(results, 'close', None)
        if close is not None:
            close()
    return files, nodes, None
