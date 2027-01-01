#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Prepare terrain partitions for legacy-compatible RDB hardfiles."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import struct
from amiga_fs import check_image
from boot_order import FLOPPY_BOOT_PRIORITY, HDF_BOOT_PRIORITY

PAYLOAD_LIMIT = 1536 * 1024 * 1024
RDB_BYTES = 32768
# Kickstart 3.1's ROM FastFileSystem does not mount a partition whose first byte lies at or
# beyond 2 GiB of its drive: the device mounts, the volume never appears ("Not a DOS disk",
# then "Please insert volume AW_WORLDn"). A partition may END beyond 2 GiB. Measured in FS-UAE
# 3.1.66 with the Kickstart 3.1 ROM (BUILD-WORLD-PARTITION-MOUNT-33).
PARTITION_START_LIMIT = 2 * 1024**3
# The other Amiga limits every drive image obeys (classic FFS, Kickstart 3.1): a partition below
# 2 GiB, every file well under the 2 GiB file limit (PAKs stay near 1 GiB), a drive below 4 GiB
# (BUILD-WORLD-PARTITION-MOUNT-33).
PARTITION_SIZE_LIMIT = 2 * 1024**3
FILE_SIZE_LIMIT = 1024**3
DRIVE_SIZE_LIMIT = 4 * 1024**3
MIB = 1024 * 1024


def partition_mib(payload_bytes):
    """Size in MiB of the partition the image step writes for PAYLOAD_BYTES of files (boot and world
    partitions alike): payload + 20 % + 16 MiB for filesystem metadata and saves, rounded up to
    128 MiB, at least 128 MiB."""
    return max(128, ((payload_bytes * 6 // 5 + 16 * MIB + 127 * MIB) // (128 * MIB)) * 128)


class PlannedMap:
    """A world map the image step writes later (a CHIM region frame map, maps/vfNNNN.chim), planned by name and
    size before it exists, so the payload preflight partitions the same set of maps the writer will
    (BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43). `bytes` is its exact size or a recorded upper bound (`bound` says which)."""
    def __init__(self, name, bytes, bound=False):
        self.name, self.bytes, self.bound = str(name), int(bytes), bool(bound)

    @property
    def stem(self):
        return self.name.rsplit('.', 1)[0]

    def __repr__(self):
        return 'PlannedMap(%r, %d%s)' % (self.name, self.bytes, ', bound' if self.bound else '')


def map_bytes(path):
    """Size of a world map to partition: a file on disk, or a PlannedMap's planned bytes."""
    return path.bytes if isinstance(path, PlannedMap) else path.stat().st_size


def _sorted_maps(paths):
    """Partition order: sorted paths (as before) when every map is a file; by file name when planned maps are mixed
    in (every world map sits in one maps folder, so both orders agree there)."""
    paths = list(paths)
    if all(not isinstance(p, PlannedMap) for p in paths):
        return sorted(paths)
    return sorted(paths, key=lambda p: p.name)


def balanced(paths, boot_bytes, limit=PAYLOAD_LIMIT):
    paths=_sorted_maps(paths)
    if not paths or boot_bytes<0:raise ValueError('Invalid partition inputs')
    target=(boot_bytes+sum(map_bytes(p) for p in paths)+1)//2
    keep=0;used=boot_bytes
    while keep<len(paths)-1 and used+map_bytes(paths[keep])<=target:
        used+=map_bytes(paths[keep]);keep+=1
    rest=paths[keep:]
    if used>limit or sum(map_bytes(p) for p in rest)>limit:
        raise ValueError('Payload exceeds the two-partition budget; optimize or revise the layout')
    return paths[:keep],rest


def partition_batches(paths, boot_bytes, limit=PAYLOAD_LIMIT):
    """Preserve the two-partition layout when it fits; otherwise use more volumes."""
    paths = _sorted_maps(paths)
    # Each refusal names its unit and numbers (BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43: one message used to cover an
    # empty map list and an oversized boot payload alike).
    if not paths:
        raise ValueError('No world maps to partition: the region directory names no open-world map that is a file '
                         'or a planned frame map (boot payload %d bytes)' % boot_bytes)
    if boot_bytes < 0:
        raise ValueError('Invalid boot payload size: %d bytes' % boot_bytes)
    if boot_bytes > limit:
        raise ValueError('Boot payload %d bytes exceeds the partition budget of %d bytes by %d bytes'
                         % (boot_bytes, limit, boot_bytes - limit))
    big = [p for p in paths if map_bytes(p) > limit]
    if big:
        raise ValueError('Individual world map exceeds the partition budget of %d bytes: %s'
                         % (limit, ', '.join('%s %d bytes' % (p.name, map_bytes(p)) for p in big[:8])))
    try:
        kept, additional = balanced(paths, boot_bytes, limit)
        return kept, [additional]
    except ValueError:
        pass
    kept, batches, current = [], [], []
    used = boot_bytes
    filling_boot = True
    for path in paths:
        size = map_bytes(path)
        if filling_boot and used + size <= limit:
            kept.append(path)
            used += size
            continue
        if filling_boot:
            filling_boot = False
            used = 0
        if current and used + size > limit:
            batches.append(current)
            current, used = [], 0
        current.append(path)
        used += size
    if current:
        batches.append(current)
    if len(batches) > 8:
        raise ValueError('World payload exceeds the eight-volume runtime limit')
    return kept, batches


def partition_starts(base, members):
    """Byte offset of each partition of a drive whose first world partition starts at `base`."""
    starts = []
    for member in members:
        starts.append(base)
        base += member['bytes']
    return starts


def drive_order(base, members, limit=4 * 1024**3, start_limit=PARTITION_START_LIMIT):
    """The members as one drive: in the given order when the drive stays below `limit` and
    every partition starts below `start_limit`; otherwise with the largest partition last
    (the order that keeps the last start lowest); None when neither fits."""
    if base + sum(m['bytes'] for m in members) >= limit:
        return None
    orders = [list(members)]
    if members:
        big = max(range(len(members)), key=lambda i: (members[i]['bytes'], i))
        orders.append(members[:big] + members[big + 1:] + [members[big]])
    for order in orders:
        if all(start < start_limit for start in partition_starts(base, order)):
            return order
    return None


def hardfile_groups(boot_bytes, worlds, limit=4 * 1024**3, start_limit=PARTITION_START_LIMIT):
    """Group complete partitions into safe RDB drives, retaining a boot-first layout: each
    drive stays below `limit` and every partition starts below `start_limit` (Kickstart 3.1
    FFS mount limit). A layout that already fits keeps its order byte for byte."""
    if boot_bytes + RDB_BYTES >= limit:
        raise ValueError('Boot partition exceeds the legacy hardfile limit')
    groups, current, base = [], [], boot_bytes + RDB_BYTES
    for world in worlds:
        if world['bytes'] + RDB_BYTES >= limit:
            raise ValueError('World partition exceeds the legacy hardfile limit')
        placed = drive_order(base, current + [world], limit, start_limit)
        if placed is None:
            groups.append(current)
            current, base = [world], RDB_BYTES
        else:
            current = placed
    groups.append(current)
    return groups


def require_mountable(receipts, start_limit=PARTITION_START_LIMIT):
    """Gate on the partition table as written (readback receipts): every partition must start
    below 2 GiB of its drive, or Kickstart 3.1 never mounts its volume."""
    late = [r for r in receipts if r['offset_bytes'] >= start_limit]
    if late:
        raise ValueError('Partition starts at or beyond 2 GiB of its drive (Kickstart 3.1 does not mount it): '
                         + ', '.join('%s %s at %d' % (r.get('hdf_file', '?'), r['partition'], r['offset_bytes'])
                                     for r in late))
    return dict(start_limit=start_limit, partitions=len(receipts), ok=True)


# One FFS directory block has 72 hash chains (the same figure as the CHIM layout gate, chim/format.py
# FFS_MAX_DIRECTORY_ENTRIES). More entries in one directory are legal but slow to open on a real disk
# (FFS-DIRECTORY-HASH-32): the layout gate measures every directory and reports the crowded ones.
DIRECTORY_HASH_CHAINS = 72


def directory_entries(paths):
    """{directory: number of entries} over volume PATHS (files and the directories they imply)."""
    children = {}
    for path in paths:
        parts = str(path).replace('\\', '/').strip('/').split('/')
        for k, part in enumerate(parts):
            children.setdefault('/'.join(parts[:k]) or '/', set()).add(part.lower())
    return {d: len(names) for d, names in children.items()}


def require_disk_layout(drive, drive_bytes, receipts, partitions=()):
    """The disk-layout gate on one drive as written (readback receipts; PARTITIONS: the partition
    payloads with their file lists): every partition starts below 2 GiB of its drive and is below
    2 GiB, every file is below FILE_SIZE_LIMIT (well under the 2 GiB file limit), the drive is below
    4 GiB. A violation names the drive, partition or file, the measured value and the limit. Returns
    the measured layout for the build receipt (BUILD-WORLD-PARTITION-MOUNT-33)."""
    largest, crowded = {}, {}
    for part in partitions:
        rows = [(f['bytes'], f.get('path') or f.get('name')) for f in part.get('files') or []]
        largest[part['partition']] = max(rows, default=(0, None))
        crowded[part['partition']] = directory_entries([path for _, path in rows if path])
    problems, rows = [], []
    if drive_bytes >= DRIVE_SIZE_LIMIT:
        problems.append('drive %s is %d bytes (limit below %d, 4 GiB)' % (drive, drive_bytes, DRIVE_SIZE_LIMIT))
    for r in receipts:
        size, path = largest.get(r['partition'], (0, None))
        entries = crowded.get(r['partition'], {})
        rows.append(dict(partition=r['partition'], start_bytes=r['offset_bytes'], bytes=r['bytes'],
                         largest_file=path, largest_file_bytes=size,
                         max_directory_entries=max(entries.values(), default=0),
                         crowded_directories={d: n for d, n in sorted(entries.items()) if n > DIRECTORY_HASH_CHAINS}))
        if r['offset_bytes'] >= PARTITION_START_LIMIT:
            problems.append('%s %s starts at %d (limit below %d, 2 GiB: Kickstart 3.1 does not mount it)'
                            % (drive, r['partition'], r['offset_bytes'], PARTITION_START_LIMIT))
        if r['bytes'] >= PARTITION_SIZE_LIMIT:
            problems.append('%s %s is %d bytes (limit below %d, 2 GiB)' % (drive, r['partition'], r['bytes'],
                                                                        PARTITION_SIZE_LIMIT))
        if size >= FILE_SIZE_LIMIT:
            problems.append('%s %s file %s is %d bytes (limit below %d, 1 GiB)' % (drive, r['partition'], path, size,
                                                                                FILE_SIZE_LIMIT))
    # format: the readback found exactly the partitions the layout wrote (RDB, partition names; the filesystem and
    # every file are read back by verify_combined before this gate)
    if partitions:
        wanted, found = sorted(p['partition'] for p in partitions), sorted(r['partition'] for r in receipts)
        if wanted != found:
            problems.append('%s: the partition table holds %s, the layout wrote %s' % (drive, found, wanted))
    # IDE cylinders: the drive is whole cylinders and every partition ends inside them
    problems += ide_cylinder_problems(drive, drive_bytes, receipts)
    if problems:
        raise ValueError('Disk layout gate (Amiga limits): ' + '; '.join(problems))
    return dict(file=drive, bytes=drive_bytes, partitions=rows, ok=True,
                limits=dict(partition_start=PARTITION_START_LIMIT, partition=PARTITION_SIZE_LIMIT,
                            file=FILE_SIZE_LIMIT, drive=DRIVE_SIZE_LIMIT, ide_cylinder_sectors=IDE_CYLINDER_SECTORS))


def planned_partition(partition, files, volume=None, **extra):
    """A partition as the image step will write it, before anything is written: FILES are dicts with
    path and bytes; bytes = the size its writer creates (partition_mib)."""
    files = list(files)
    return dict(extra, partition=partition, volume=volume, files=files,
                bytes=partition_mib(sum(f['bytes'] for f in files)) * MIB)


def require_partition_plans(planned):
    """Each planned world partition on its own, before its writer copies a byte (the drive grouping
    is not known yet): the partition below 2 GiB, every file below FILE_SIZE_LIMIT (the same gate)."""
    return [require_disk_layout('%s (planned)' % (p.get('volume') or p['partition']),
                                ide_cylinder_bytes(p['bytes'] + RDB_BYTES),
                                [dict(partition=p['partition'], offset_bytes=RDB_BYTES, bytes=p['bytes'])], [p])
            for p in planned]


def plan_drives(boot, worlds, name=lambda index: 'drive-%02d.hdf' % index, groups=None):
    """Plan every drive and gate the plan before any drive is written. BOOT (the planned DH0) comes
    first on drive 0; WORLDS (planned or written partitions) are grouped by hardfile_groups. GROUPS
    replaces that grouping: only the layout self-test uses it, to prove the gate refuses layouts the
    grouping never makes. Partitions sit where rdbtool puts them (one 32 KiB RDB cylinder, then back
    to back); require_disk_layout runs on that plan, so a layout over an Amiga limit stops the build
    before an image is written and large or sparse inputs are never copied. NAME(index) gives the
    drive file. Returns one dict per drive: file, members, mib, bytes and the gated layout."""
    if groups is None:
        groups = hardfile_groups(boot['bytes'], worlds)
    plans = []
    for index, volumes in enumerate(groups):
        members = ([boot] if index == 0 else []) + list(volumes)
        mib = sum(m['bytes'] // MIB for m in members)
        drive_bytes = mib * MIB + RDB_BYTES
        receipts = [dict(partition=m['partition'], offset_bytes=start, bytes=m['bytes'])
                    for m, start in zip(members, partition_starts(RDB_BYTES, members))]
        # KHUUL-HOP-STALL-59: the drive is written padded to whole IDE cylinders (assemble_drives), so the 4 GiB
        # limit and the IDE rule are judged on the padded size, before any partition is written.
        ide_bytes = ide_cylinder_bytes(drive_bytes)
        layout = require_disk_layout('%s (planned)' % name(index), ide_bytes, receipts, members)
        plans.append(dict(file=name(index), members=members, mib=mib, bytes=drive_bytes, ide_bytes=ide_bytes,
                          layout=layout))
    return plans


def write_boot_partition(xdftool, part, boot, mib, volume='AMIWIND', made=None, boot_world=None):
    """Write the bootable DH0 partition image: every folder under BOOT (shallowest first), then every file in sorted
    order, boot block installed (tools/ffs_write.py: written directly by default, BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66;
    AMIWIND_PARTITION_WRITER=xdftool, the bounded xdftool batches before), then every directory hash chain relinked
    busiest first (tools/ffs_chains.py, IMAGE-LOADS-SLOWER-66: xdftool puts each new entry at the head of its chain, so
    the folders made before their parent's files ended at the tail; no block moves). A partition with the same inputs
    as one an earlier build wrote is taken from the partition cache instead (tools/partition_cache.py; MADE: a list
    given 'cache take' or 'write', partition_cache.reuse_or_write). The files of a crowded folder go into its
    subfolders when the payload carries the list of them (tools/disk_folders.py, id1/file-folders.txt)."""
    import disk_folders
    import ffs_write
    import partition_cache
    ops = ffs_write.tree_ops(boot)
    if boot_world is not None:
        from chim.single_volume import add_world_ops
        ops = add_world_ops(ops, boot_world)
    ops = disk_folders.split_ops(ops, disk_folders.staged_rows(boot))

    def write():
        receipt = ffs_write.write_volume(xdftool, part, mib, volume, ops, boot=True)
        print(ffs_write.describe(receipt, 'DH0'), flush=True)
        from ffs_chains import describe, order_partition
        print(describe(order_partition(part), 'DH0'), flush=True)
        return check_image(part, normalize=True)
    return partition_cache.reuse_or_write('DH0', part, write, xdftool, mib, volume, ops, boot=True, made=made)


# KHUUL-HOP-STALL-59: on the emulated A1200 IDE port (and a real IDE drive given a raw image) the drive's size is
# read as whole cylinders of 16 heads x 63 sectors. A drive file of 6,266,944 sectors showed only 6217 cylinders
# (6,266,736 sectors), so the last 144 sectors of the world partition (Khuul's files) gave Kickstart's "has a read
# error" requester and the game waited on it for ever. Every drive is padded with zeros to whole IDE cylinders.
IDE_CYLINDER_SECTORS = 16 * 63


def ide_cylinder_bytes(size):
    """SIZE rounded up to a whole number of IDE cylinders (16 heads x 63 sectors of 512 bytes)."""
    unit = IDE_CYLINDER_SECTORS * 512
    return (size + unit - 1) // unit * unit


def pad_to_ide_cylinders(drive):
    """Pad DRIVE with zeros to whole IDE cylinders (KHUUL-HOP-STALL-59); returns the bytes added."""
    drive = Path(drive)
    size = drive.stat().st_size
    padded = ide_cylinder_bytes(size)
    if padded != size:
        with drive.open('r+b') as stream:
            stream.truncate(padded)
    return padded - size


def ide_cylinder_problems(drive, drive_bytes, receipts):
    """The IDE cylinder rules of the image layout gate (KHUUL-HOP-STALL-59): the drive is whole IDE cylinders and
    every partition ends inside them. Returns the violations as text (empty = passes)."""
    unit = IDE_CYLINDER_SECTORS * 512
    problems = []
    if drive_bytes % unit:
        problems.append('drive %s is %d bytes, not whole IDE cylinders of %d sectors: an IDE port reads its last '
                        'blocks as missing' % (drive, drive_bytes, IDE_CYLINDER_SECTORS))
    for r in receipts:
        if r['offset_bytes'] + r['bytes'] > drive_bytes // unit * unit:
            problems.append('%s %s ends at %d, past the last whole IDE cylinder (%d)'
                            % (drive, r['partition'], r['offset_bytes'] + r['bytes'], drive_bytes // unit * unit))
    return problems


def require_ide_cylinders(drive, drive_bytes, receipts):
    """The IDE cylinder rules alone (the image layout gate, require_disk_layout, runs them with every other rule;
    this is for a finished drive file: tools/ide_cylinders.py, the master builder, the release guard)."""
    problems = ide_cylinder_problems(drive, drive_bytes, receipts)
    if problems:
        raise ValueError('IDE cylinder gate (KHUUL-HOP-STALL-59): ' + '; '.join(problems))


def assemble_drives(rdbtool, plans, out, boot_part, boot_files, jobs=1, images=None, run=None):
    """Write every planned drive with rdbtool from partitions already written (BOOT_PART for DH0 with
    its hashed BOOT_FILES; out/<file> for a world partition, IMAGES by partition name when the plan
    holds planned partitions), read it back (verify_combined, which also refuses a drive whose partition table
    would not start it as planned: require_boot_order) and gate it as written (require_mountable,
    require_disk_layout). A written partition whose size differs from its plan stops the build.
    Every partition gets the buffers its longest name lookup needs, and at least the 160 the lists of the files' blocks
    need, in the partition table (tools/ffs_chains.py buffer_plan, BUILD-HDF-BUFFERS-32: rdbtool's default was 30 for
    every partition); the readback checks them.
    Returns (partition receipts, drive receipts, disk_layout)."""
    import subprocess
    from ffs_chains import BUFFER_BYTES, buffer_plan
    run = run or (lambda command: subprocess.run(list(map(str, command)), check=True))
    out = Path(out)
    layout, drive_receipts, disk_layout = [], [], []
    for plan in plans:
        drive = out / plan['file']
        if ide_cylinder_bytes(plan['mib'] * MIB + RDB_BYTES) >= DRIVE_SIZE_LIMIT:
            raise ValueError('Legacy hardfile must remain below 4 GiB')
        command = [rdbtool, drive, 'create', 'chs=%d,1,64' % (plan['mib'] * 32 + 1), '+', 'init']
        partitions, buffers = [], {}
        for member in plan['members']:
            if member['partition'] == 'DH0':
                source = Path(boot_part)
                written = dict(partition='DH0', volume=member.get('volume'), files=boot_files)
                # the boot priority in the partition table decides which drive starts (tools/boot_order.py)
                options = ['name=DH0', 'bootable=1', 'pri=%d' % HDF_BOOT_PRIORITY]
            else:
                written = (images or {}).get(member['partition'], member)
                source = out / written['file']
                options = ['name=' + member['partition'], 'bootable=0']
            if source.stat().st_size != member['bytes']:
                raise ValueError('Partition %s is %d bytes, planned %d'
                                 % (member['partition'], source.stat().st_size, member['bytes']))
            lookups = buffers[member['partition']] = buffer_plan(source)
            print('Image: partition %s buffers %d (%d bytes of Fast RAM; set by %s; BUILD-HDF-BUFFERS-32): its longest name '
                  'lookup reads %d '
                  'header blocks (%s), median %d, 95 %% %d; %d of %d files fit'
                  % (member['partition'], lookups['buffers'], lookups['buffers'] * BUFFER_BYTES, lookups['sized'],
                     lookups['longest'],
                     lookups['longest_file'], lookups['median'], lookups['p95'], lookups['fit'], lookups['files']),
                  flush=True)
            command += ['+', 'addimg', source] + options + ['num_buffer=%d' % lookups['buffers']]
            partitions.append(written)
        run(command)
        pad_to_ide_cylinders(drive)
        # the drive is final here: its SHA-256 on a thread (file reads and hashing leave the interpreter lock) while
        # the readback reads it on its workers (IMAGE-SERIAL-STRETCHES-LEFT-77: after the readback, on one core, in
        # the v0.0.77-dev2 build)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(1) as hasher:
            drive_digest = hasher.submit(digest, drive)
            checked = verify_combined(drive, partitions, jobs=jobs)
            sha256 = drive_digest.result()
        for receipt in checked:
            receipt['hdf_file'] = drive.name
            lookups = buffers[receipt['partition']]
            if receipt.get('buffers') != lookups['buffers']:
                raise ValueError('Partition %s of %s has %s buffers in its partition table, planned %d'
                                 % (receipt['partition'], drive.name, receipt.get('buffers'), lookups['buffers']))
            receipt['lookup_blocks'] = {key: lookups[key] for key in ('median', 'p95', 'longest', 'longest_file', 'fit',
                                                                      'sized')}
        # Kickstart 3.1 does not mount a partition starting at or beyond 2 GiB of its drive.
        require_mountable(checked)
        # Every drive passes the image layout gate as written too, ONE check with every rule: partition start and
        # size below 2 GiB, files well under 2 GiB, the drive below 4 GiB (BUILD-WORLD-PARTITION-MOUNT-33), the
        # partition table as planned and the drive whole IDE cylinders (IMAGE-IDE-CYLINDER-TAIL-59).
        disk_layout.append(require_disk_layout(drive.name, drive.stat().st_size, checked, partitions))
        layout.extend(checked)
        # bootable as the partition table holds it (checked holds every partition of the drive: verify_combined),
        # never from the plan's order; the first drive is the one that starts, the others are data drives
        bootable = any(r['rdb_flags'] & RDB_BOOTABLE for r in checked)
        if bootable != (plan is plans[0]):
            raise ValueError('Drive %s reads back %s, planned %s (the first drive starts the game, every other '
                             'drive is a data drive)' % (drive.name, 'bootable' if bootable else 'not bootable',
                                                         'the boot drive' if plan is plans[0] else 'a data drive'))
        drive_receipts.append(dict(file=drive.name, bytes=drive.stat().st_size, sha256=sha256,
                                   bootable=bootable, partitions=[p['partition'] for p in checked],
                                   readback='passed'))
    return layout, drive_receipts, disk_layout


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def batch_entries(batch):
    """A world partition's entries as (source, volume path): a map (written to id1/maps/<name>) or a (source, volume
    path) pair, a boot unit the compact layout moved off DH0 (tools/layout_plan.py movable_unit), written at its boot
    path. IMAGE-WORLD-BATCH-PAIRS-52: the pairs were turned into paths first, so the first image whose boot payload
    overflowed DH0 stopped here."""
    return [(Path(p[0]),str(p[1])) if isinstance(p,(tuple,list)) else (Path(p),'id1/maps/'+Path(p).name)
            for p in batch]


def _pack_batch(task):
    """Worker: write, check and read back one world partition (independent). TASK[5], when given: a list given
    'cache take' or 'write' (partition_cache.reuse_or_write MADE)."""
    index, batch, out, xdftool = task[:4]
    volume=f'AW_WORLD{index}';part=Path(out)/f'world{index}-partition.hdf'
    if part.exists():raise ValueError('World partitions are immutable')
    batch = batch_entries(batch)
    payload=sum(p.stat().st_size for p,_ in batch)
    # the compact layout passes its planned size (tools/layout_plan.py); the legacy layout sizes it here
    mib=task[4] if len(task)>4 else partition_mib(payload)
    if mib>=2048:raise ValueError('World partition must remain below 2 GiB')
    # id1, id1/maps, then the folders of the moved boot units, then every file (tools/ffs_write.py: written directly
    # by default, BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66; AMIWIND_PARTITION_WRITER=xdftool, the bounded xdftool batches)
    ops=[('dir','id1'),('dir','id1/maps')]
    made={'id1','id1/maps'}
    for _,name in batch:
        parts=name.split('/')[:-1]
        for k in range(1,len(parts)+1):
            folder='/'.join(parts[:k])
            if folder not in made:
                made.add(folder);ops.append(('dir',folder))
    for path,name in batch:
        ops.append(('file',path,name))
    import ffs_write
    import partition_cache

    def write():
        files=[dict(path=name,bytes=path.stat().st_size,sha256=digest(path)) for path,name in batch]
        print(ffs_write.describe(ffs_write.write_volume(xdftool,part,mib,volume,ops),f'DW{index}'),flush=True)
        # every hash chain busiest first, as on DH0 (tools/ffs_chains.py, IMAGE-LOADS-SLOWER-66)
        from ffs_chains import describe, order_partition
        print(describe(order_partition(part),f'DW{index}'),flush=True)
        check_image(part,normalize=True)
        from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
        from amitools.fs.ADFSVolume import ADFSVolume
        from amitools.fs.FSString import FSString
        device=BlkDevFactory().open(str(part),read_only=True)
        try:
            mounted=ADFSVolume(device);mounted.open()
            for entry in files:
                data=mounted.read_file(FSString(entry['path']))
                if len(data)!=entry['bytes'] or hashlib.sha256(data).hexdigest()!=entry['sha256']:
                    raise ValueError('World disk readback mismatch: '+entry['path'])
        finally:device.close()
        return dict(file=part.name,volume=volume,partition=f'DW{index}',bytes=part.stat().st_size,
                    sha256=digest(part),files=files,readback='passed')
    # the same partition from an earlier build when its inputs are the same (tools/partition_cache.py)
    return partition_cache.reuse_or_write(f'DW{index}',part,write,xdftool,mib,volume,ops,
                                          made=task[5] if len(task)>5 else None)


def plan_partitions(batches):
    """The world partitions the writer will make of BATCHES (lists of map paths), before any write."""
    return [planned_partition(f'DW{index}', [dict(path='id1/maps/' + p.name, bytes=map_bytes(p))
                                             for p in [p if isinstance(p, PlannedMap) else Path(p) for p in batch]],
                              f'AW_WORLD{index}')
            for index, batch in enumerate(batches)]


def write_partitions(batches, out, xdftool, jobs=1):
    """Write one world partition per batch (xdftool, checked and read back), up to JOBS at once; the
    plan of every partition passes the disk-layout gate before the first one is written."""
    from build_parallel import ordered_map
    require_partition_plans(plan_partitions(batches))
    tasks=[(index,[str(p) for p in batch],str(out),str(xdftool)) for index,batch in enumerate(batches)]
    return list(ordered_map(_pack_batch,tasks,max(1,min(jobs,len(tasks) or 1))))


def region_map_paths(id1, omitted=()):
    """The open-world maps the region directory names (id1/maps/vfNNNN.bsp, or .chim for a CHIM region frame),
    without the alias rows of divided cells and the OMITTED ones (id1-relative); None without a region
    directory. Shared by both layouts (pack, the legacy one, and write_layout, the compact one)."""
    id1=Path(id1)
    directory=id1/'world/regions.awr'
    if not directory.exists():return None
    raw=directory.read_bytes()
    if raw[:4]!=b'AWR2' or len(raw)<64:raise ValueError('Invalid region directory')
    count=struct.unpack_from('<I',raw,4)[0]
    if not 1<=count<=8192 or len(raw)!=64+count*52:raise ValueError('Invalid region directory count')
    # maps/vfNNNN.bsp, or vfNNNN.chim for a CHIM region frame (the one map path helper, tools/map_files.py)
    from map_files import map_file
    # a divided CHIM region cell's alias rows have no map of their own (chim.frame_map.alias_rows)
    from chim.frame_map import alias_rows
    aliases=alias_rows(raw)
    paths=[map_file(id1/'maps',f'vf{i:04d}') for i in range(count)]
    paths=[p for i,p in enumerate(paths) if f'vf{i:04d}' not in aliases or p.is_file()]
    omitted=set(omitted)
    for path in paths:
        if path.relative_to(id1).as_posix() in omitted and path.exists():
            raise ValueError('Omitted exterior map remains at packing: '+path.name)
    return [p for p in paths if p.relative_to(id1).as_posix() not in omitted]


def write_volumes_file(id1, count):
    """world/volumes.awv naming COUNT world volumes (the engine adds AW_WORLD0..COUNT-1:id1 to its search path,
    common.c); removed when there is none. Replaced, never written through (a staged file may be a pool link)."""
    target=Path(id1)/'world/volumes.awv'
    if target.exists() or target.is_symlink():target.unlink()
    if count:
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(b'AWV1'+bytes([count]))


def pack(id1, out, version, xdftool, rdbtool=None, jobs=1, omitted=()):
    """Verify each temporary partition before removing redundant staging maps.

    Partitions are independent FFS volumes: up to `jobs` are written and read
    back at once (shared pool); the receipt keeps partition order. Staging maps
    are removed only after every partition verified. OMITTED is the explicit
    id1-relative removal/checklist list already validated by the fingerprint;
    stable routing rows do not imply that their superseded BSPs exist.
    """
    paths=region_map_paths(id1,omitted)
    if paths is None:return []
    # Preserve the original two-partition layout when it fits. Larger worlds
    # use additional bounded partitions discovered through volumes.awv.
    terrain_bytes=sum(p.stat().st_size for p in paths)
    boot_bytes=sum(p.stat().st_size for p in id1.parent.rglob('*') if p.is_file())-terrain_bytes
    try:
        _,batches=partition_batches(paths,boot_bytes)
    except ValueError as exc:
        if not str(exc).startswith('Boot payload'):raise
        boot=sorted(((p.stat().st_size,p.relative_to(id1.parent).as_posix()) for p in id1.parent.rglob('*')
                     if p.is_file() and p not in set(paths)),reverse=True)[:8]
        raise ValueError('%s; largest boot files: %s'%(exc,', '.join('%s %d'%(n,b) for b,n in boot))) from exc
    images=write_partitions(batches,out,xdftool,jobs)
    for batch in batches:
        for path in batch:path.unlink()
    write_volumes_file(id1,len(images))
    (out/'world-partitions.json').write_text(json.dumps(
        dict(format='AmiWind terrain partitions 1',version=version,partitions=images),indent=2)+'\n')
    return images


def _layout_partition_task(task):
    """Worker: one partition of a compact layout plan (independent of the others): the boot partition, the CHIM
    world volume (with the frame maps the plan puts there) or a volume of open-world maps, taken from the partition
    cache or written. Returns (kind, seconds, result, made): MADE 'cache take' or 'write', what was done
    (IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77: the partitions map's profile names it, layout_work)."""
    import time
    started=time.monotonic()
    kind=task[0]
    made=[]
    if kind=='boot':
        _,xdftool,part,boot,mib=task[:5]
        options = {'boot_world': task[5]} if len(task) > 5 else {}
        result=write_boot_partition(xdftool,part,boot,mib,made=made,**options)
    elif kind=='chim':
        # TASK[7]: the workers its readback may use beside the other partitions (BUILD-IMAGE-FINALIZE-UNDERUSED-48)
        _,xdftool,part,chim_root,volume,mib,extra=task[:7]
        from chim.disk import IMAGE_BASE,pack_partition
        result=pack_partition(chim_root,part,volume,mib,xdftool,IMAGE_BASE,extra,
                              jobs=task[7] if len(task)>7 else 1,made=made)
    else:
        _,xdftool,index,batch,out,mib=task
        result=_pack_batch((index,batch,out,xdftool,mib,made))
    return kind,round(time.monotonic()-started,3),result,' + '.join(made) or 'write'


def _write_layout_task(task):
    """Worker: write one partition of a compact layout plan (_layout_partition_task). Returns (kind, seconds,
    result)."""
    return _layout_partition_task(task)[:3]


def layout_work(names, rows):
    """The work of the partitions map, for the profile and the performance guard: each partition of NAMES with what
    was done to it, from the map's ROWS (_layout_partition_task's, in the same order), e.g. 'cache take DW0; write
    DH0' (IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77: the v0.0.77-dev2 build's two partition writes were judged against a
    build whose two partitions were cache takes, a copy and its SHA-256 each)."""
    return '; '.join(sorted('%s %s' % (row[3], name) for name, row in zip(names, rows)))


def write_layout(plan, boot, out, xdftool, boot_part, chim_root=None, omitted=(), jobs=1, log=print):
    """Write every partition of a compact layout plan (tools/layout_plan.py) at the same time, each on its own
    worker (one xdftool volume is written serially; the partitions are independent files): DH0 from BOOT into
    BOOT_PART, the CHIM world volume (CHIM_ROOT, files under id1/chim/, then the maps the plan puts there) and
    any volume of open-world maps. The maps a world volume takes are moved out of BOOT first (to
    OUT/world-maps-staging, removed once every partition is written and read back), so DH0 is written without
    them; world/volumes.awv names the world volumes. Returns (boot check, the world volume entries for the drives
    in plan order, {partition: seconds})."""
    from build_parallel import ordered_map
    import build_profile
    import layout_plan
    boot,out=Path(boot),Path(out)
    id1=boot/'id1'
    placed=layout_plan.assign(plan,region_map_paths(id1,omitted) or [])
    rows={row['partition']:row for row in plan['partitions']}
    staging=out/'world-maps-staging'
    moved={}
    for name,paths in placed.items():
        if name=='DH0' or not paths:continue
        target=staging/name
        target.mkdir(parents=True,exist_ok=False)
        moved[name]=[]
        for path in paths:
            path.rename(target/path.name)
            moved[name].append(target/path.name)
    # the boot units the plan moved to a world volume (IMAGE-BOOT-PAYLOAD-OVER-2GIB-48): out of BOOT into the
    # staging folder at their boot path (the volume path they keep), back where they were if a write fails
    units={}
    if any(row.get('moved') for row in plan['partitions'][1:]):
        staged=[(p,p.relative_to(boot).as_posix()) for p in sorted(boot.rglob('*')) if p.is_file()]
        for name,pairs in layout_plan.assign_units(plan,staged).items():
            units[name]=[]
            for path,rel in pairs:
                target=staging/(name+'-units')/rel
                target.parent.mkdir(parents=True,exist_ok=True)
                path.rename(target)
                units[name].append((target,rel))
        # a folder the moves emptied (id1/chimi when the store moves whole) is not written to DH0
        for folder in sorted({(boot/rel).parent for pairs in units.values() for _,rel in pairs},
                             key=lambda p:-len(p.parts)):
            while folder!=boot and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir();folder=folder.parent
    def undo():
        # the staged maps and units go back where they were: a failed write leaves the payload as it found it
        for paths in moved.values():
            for path in paths:
                if path.is_file():path.rename(id1/'maps'/path.name)
        for pairs in units.values():
            for path,rel in pairs:
                if path.is_file():
                    (boot/rel).parent.mkdir(parents=True,exist_ok=True)
                    path.rename(boot/rel)
        if staging.exists():shutil.rmtree(staging)
    for row in plan['partitions'][1:]:
        if row.get('moved') and not units.get(row['partition']):
            undo()
            raise ValueError('Layout plan moves %d boot units to %s; the staged payload has none of them'
                             %(len(row['moved']),row['partition']))
    write_volumes_file(id1,plan['world_volumes'])
    tasks=[('boot',str(xdftool),str(boot_part),str(boot),rows['DH0']['mib'])]
    if plan.get('single_volume'):
        if not chim_root or plan['world_volumes']:
            raise ValueError('one CHIM volume requires a world and no DW partitions')
        tasks[0] += (str(chim_root),)
    for row in plan['partitions'][1:]:
        index=int(row['partition'][2:])
        if row['role']=='chim':
            if chim_root is None:raise ValueError('The layout plan has a CHIM world volume; no CHIM world given')
            extra=[(str(p),'id1/maps/'+p.name) for p in moved.get(row['partition'],[])]
            extra+=[(str(p),rel) for p,rel in units.get(row['partition'],[])]
            # its readback and layout gate read the written volume in slices on the workers the other partitions
            # leave (one each); the CHIM world volume is the longest partition (BUILD-IMAGE-FINALIZE-UNDERUSED-48:
            # 51.9 s, 22 s of it the readback and the gate on one core, in the v0.0.76 final)
            tasks.append(('chim',str(xdftool),str(out/('world%d-partition.hdf'%index)),str(chim_root),row['volume'],
                          row['mib'],extra,max(1,int(jobs or 1)-len(plan['partitions'])+1)))
        else:
            tasks.append(('maps',str(xdftool),index,[str(p) for p in moved.get(row['partition'],[])]
                          +[(str(p),rel) for p,rel in units.get(row['partition'],[])],str(out),row['mib']))
    workers=max(1,min(int(jobs or 1),len(tasks)))
    log('Image: partitions: %d written at once on %d workers (one per partition; a single FFS volume is written '
        'serially by xdftool)'%(len(tasks),workers))
    results={}
    names=['DH0']+[row['partition'] for row in plan['partitions'][1:]]
    try:
        # largest partition first (its planned MiB); the map's profile names what was done to each partition, a
        # cache take or a write, so the performance guard compares it only with maps of the same work
        # (IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77)
        with build_profile.map_work(lambda rows:layout_work(names,rows)):
            for kind,seconds,result,_made in ordered_map(_layout_partition_task,tasks,workers,
                                                         cost=lambda t:t[4] if t[0]=='boot' else t[5]):
                results.setdefault(kind,[]).append((seconds,result))
    except BaseException:
        undo()
        raise
    boot_seconds,boot_check=results['boot'][0]
    log('Image: partition DH0 (boot): %d MiB - took %.1fs, 1 worker'%(rows['DH0']['mib'],boot_seconds))
    worlds,timings=[],{'DH0':boot_seconds}
    chim=iter(results.get('chim',[]));plain=iter(results.get('maps',[]))
    for row in plan['partitions'][1:]:
        seconds,result=next(chim) if row['role']=='chim' else next(plain)
        if row['role']=='chim':
            result=dict(file=result['file'],volume=result['volume'],partition=row['partition'],bytes=result['bytes'],
                        sha256=result['sha256'],files=result['files'],readback=result['readback'],
                        layout=result['layout'],mib=result['mib'],role='chim')
        if result['bytes']!=row['bytes']:
            raise ValueError('Partition %s is %d bytes, planned %d'%(row['partition'],result['bytes'],row['bytes']))
        timings[row['partition']]=seconds
        log('Image: partition %s (%s): %d files, %d MiB - took %.1fs, 1 worker'
            %(row['partition'],row['role'],len(result['files']),row['mib'],seconds))
        worlds.append(result)
    if staging.exists():
        shutil.rmtree(staging)
    return boot_check,worlds,timings


READBACK_CHUNK = 1024  # files per readback task


def partition_table(hdf):
    """Every partition of HDF's partition table (RDB) in its order, as written: name, boot priority, flags.
    The read-back judges these (require_partition_table, require_boot_order), not only the planned names."""
    from amitools.fs.blkdev.RawBlockDevice import RawBlockDevice
    from amitools.fs.rdb.RDisk import RDisk
    raw = RawBlockDevice(str(hdf), read_only=True)
    raw.open()
    try:
        rdisk = RDisk(raw)
        if not rdisk.open():
            raise ValueError('Drive %s has no readable partition table (RDB)' % Path(hdf).name)
        try:
            return [dict(partition=part.get_drive_name().get_unicode(),
                         boot_priority=part.part_blk.dos_env.boot_pri,
                         rdb_flags=part.part_blk.flags) for part in rdisk.parts]
        finally:
            rdisk.close()
    finally:
        raw.close()


def require_partition_table(hdf, table, planned):
    """The drive holds exactly the PLANNED partitions (names), each once: a partition the plan does not name, a name
    twice or a planned partition that is not there stops the build (HDF-BOOT-NO-FLOPPY-SCAN-77)."""
    from collections import Counter
    held, wanted = Counter(row['partition'] for row in table), Counter(planned)
    problems = (['%s twice in the partition table' % name for name, n in sorted(held.items()) if n > 1] +
                ['%s in the partition table, not in the plan' % name for name in sorted(set(held) - set(wanted))] +
                ['%s planned, not in the partition table' % name for name in sorted(set(wanted) - set(held))] +
                ['%s planned twice' % name for name, n in sorted(wanted.items()) if n > 1])
    if problems:
        raise ValueError('Drive %s does not hold its planned partitions: %s' % (Path(hdf).name, '; '.join(problems)))


def _verify_task(task):
    """Worker: one partition's header check (files=None) or the readback of a
    slice of its files, each at its path on the disk ('disk', tools/disk_folders.py, else 'path'). Returns the
    partition geometry, or the first file with the highest end offset in the slice (files in order, strictly greater)."""
    hdf, name, files = task
    from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
    from amitools.fs.ADFSVolume import ADFSVolume
    from amitools.fs.FSString import FSString
    if files is None:
        check_image(hdf,partition=name)
    device=BlkDevFactory().open(str(hdf),read_only=True,options={'part':name})
    try:
        volume=ADFSVolume(device);volume.open()
        if files is None:
            # the buffers in the partition table (BUILD-HDF-BUFFERS-32; assemble_drives sets them per partition)
            return dict(offset_bytes=device.blk_off*device.block_bytes,bytes=device.num_blocks*device.block_bytes,
                        free_bytes=volume.bitmap.get_num_free()*device.block_bytes,
                        buffers=device.part_blk.dos_env.num_buffer,
                        # the partition table's own boot fields, as written on the drive (require_boot_order)
                        boot_priority=device.part_blk.dos_env.boot_pri,rdb_flags=device.part_blk.flags)
        highest=0;highest_file=None
        for entry in files:
            written=FSString(entry.get('disk') or entry['path'])
            data=volume.read_file(written)
            if len(data)!=entry['bytes'] or hashlib.sha256(data).hexdigest()!=entry['sha256']:
                raise ValueError('Final HDF readback mismatch: '+entry['path'])
            node=volume.get_file_path_name(written)
            end=(device.blk_off+max(node.get_block_nums())+1)*device.block_bytes
            if end>highest:highest=end;highest_file=entry['path']
        return highest,highest_file
    finally:device.close()


def verify_combined(hdf, partitions, jobs=1):
    """Read back every partition of one hardfile: each partition's header check
    and slices of its files run in up to `jobs` workers (read-only opens of the
    same image); receipts keep partition order and the serial highest file."""
    from build_parallel import ordered_map
    tasks=[]
    for partition in partitions:
        tasks.append((str(hdf),partition['partition'],None))
        files=partition['files']
        tasks.extend((str(hdf),partition['partition'],files[i:i+READBACK_CHUNK]) for i in range(0,len(files),READBACK_CHUNK))
    results=iter(ordered_map(_verify_task,tasks,max(1,min(jobs,len(tasks)))))
    receipts=[]
    for partition in partitions:
        geometry=next(results);highest=0;highest_file=None
        for _ in range(0,len(partition['files']),READBACK_CHUNK):
            end,name=next(results)
            if end>highest:highest=end;highest_file=name
        receipts.append(dict(partition=partition['partition'],volume=partition.get('volume'),
            offset_bytes=geometry['offset_bytes'],bytes=geometry['bytes'],
            payload_bytes=sum(e['bytes'] for e in partition['files']),files=len(partition['files']),
            free_bytes=geometry['free_bytes'],highest_used_end_offset=highest,highest_file=highest_file,
            buffers=geometry['buffers'],boot_priority=geometry.get('boot_priority'),
            rdb_flags=geometry.get('rdb_flags'),readback='passed'))
    # the whole partition table as written: only the planned partitions, each once, and the boot fields of every
    # partition on the drive (an extra one too), never only of the names asked for
    table = partition_table(hdf)
    require_partition_table(hdf, table, [partition['partition'] for partition in partitions])
    require_boot_order(hdf, table)
    return receipts


# PART block flags (the RDB format; amitools PartitionBlock.FLAG_BOOTABLE and FLAG_NO_AUTOMOUNT)
RDB_BOOTABLE = 1
RDB_NO_AUTOMOUNT = 2


def require_boot_order(hdf, receipts):
    """The drive starts as planned, judged from what its partition table holds as read back (RECEIPTS: every
    partition of the drive, partition_table), never from the plan (HDF-BOOT-NO-FLOPPY-SCAN-77): the boot
    partition DH0 is marked bootable with boot priority HDF_BOOT_PRIORITY, above DF0: (FLOPPY_BOOT_PRIORITY), so
    a disk left in DF0: does not start first; no partition is marked not to mount; no other partition is marked
    bootable. A receipt without the
    boot fields is refused too (no evidence is no pass). For an RDB drive these fields decide which drive starts
    (what was read of the emulators: tools/boot_order.py)."""
    problems = []
    for receipt in receipts:
        name, flags, priority = receipt['partition'], receipt.get('rdb_flags'), receipt.get('boot_priority')
        if not isinstance(flags, int) or not isinstance(priority, int):
            problems.append('%s: no boot flags or boot priority read back from the partition table' % name)
            continue
        if flags & RDB_NO_AUTOMOUNT:
            problems.append('%s: marked not to mount' % name)
        if name == 'DH0':
            if not flags & RDB_BOOTABLE:
                problems.append('DH0: not marked bootable')
            if priority != HDF_BOOT_PRIORITY:
                problems.append('DH0: boot priority %d, planned %d (above the %d of DF0:, so a disk left there '
                                'does not start first)' % (priority, HDF_BOOT_PRIORITY, FLOPPY_BOOT_PRIORITY))
        elif flags & RDB_BOOTABLE:
            problems.append('%s: a data partition marked bootable' % name)
    if problems:
        raise ValueError('Drive %s would not start as planned: %s' % (Path(hdf).name, '; '.join(problems)))
