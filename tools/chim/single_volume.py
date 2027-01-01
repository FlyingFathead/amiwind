# SPDX-License-Identifier: GPL-3.0-only
"""One CHIM volume, opt-in. Both payload preflight and final placement use plan()."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
from threading import Lock
import zlib

import disk_folders
import layout_plan as L
from chim import disk, filepack, pack_cache
from world_volumes import RDB_BYTES, ide_cylinder_bytes

LIMIT = 1_999_872_000
MIN_SAVES = 100 * L.MIB
PREFIX = disk.IMAGE_BASE + '/'


def require_saves(resolved):
    """The free space the one partition keeps for saves. Asked when the build is planned and again by the image step."""
    if resolved['boot_headroom_mib'] * L.MIB < MIN_SAVES:
        raise ValueError('--chim-single-volume (the default) keeps at least 100 MiB free on DH0 for saves, and this build '
                         'asks for %d MiB: set --boot-partition-headroom-mib 100, or --no-chim-single-volume for the '
                         'layout with more partitions' % resolved['boot_headroom_mib'])


def settings(args, resolved):
    if not getattr(args, 'chim_single_volume', False):
        return resolved
    if resolved['mode'] != 'compact' or not getattr(args, 'chim_world', None):
        raise ValueError('--chim-single-volume requires compact layout and --chim-world')
    require_saves(resolved)
    return dict(resolved, single_volume=True, base_step=getattr(args, 'chim_file_blocks', None),
                store_step=getattr(args, 'chim_store_blocks', None))


def check_size(size, free):
    if size > LIMIT or free < MIN_SAVES:
        raise ValueError('DH0 only: padded disk %d bytes (limit %d), %d free (minimum %d), no spill'
                         % (size, LIMIT, free, MIN_SAVES))


def plan(files, maps, world, config, planned=None, shrink=None):
    """Size all files on DH0. Refuse oversize before the compact planner can relocate anything."""
    world = list(world or ())
    maps = list(maps)
    if 'world.cwi' not in dict(world):
        raise ValueError('DH0 needs the CHIM world index')
    if any(p.lower().startswith(PREFIX) or p.lower() == disk.IMAGE_BASE for p in files):
        raise ValueError('CHIM world conflicts with staged id1/chim')
    boot = dict(files)
    boot.update((PREFIX + p, size) for p, size in world)
    reserve = config['boot_headroom_mib']
    if reserve * L.MIB < MIN_SAVES:
        raise ValueError('DH0 requires 100 MiB for saves')
    probe = L.Part('DH0', 'AMIWIND', 'boot', reserve, disk_folders.rows_for(list(boot) + [p for p, _ in maps]))
    probe.add([(p, n) for p, n in boot.items() if p != L.VOLUMES_FILE] + list(maps))
    size = probe.mib_with() * L.MIB
    padded = ide_cylinder_bytes(size + RDB_BYTES)
    check_size(padded, L.free_bytes(size // L.MIB, probe.blocks))
    # No volumes.awv even with region maps. The generic multi-volume planner
    # reserves that file if maps are supplied separately, even when none move.
    for path, n in maps:
        if path in boot:
            raise ValueError('duplicate DH0 map: ' + path)
        boot[path] = n
    result = L.plan_compact(boot, (), None, config['headroom_mib'], reserve)
    result['partitions'][0]['maps'] = sorted(p.rsplit('/', 1)[-1] for p, _ in maps)
    if result['world_volumes'] or result['partitions'][0]['bytes'] != size:
        raise ValueError('single-volume plan disagrees with DH0 sizing')
    result.update(single_volume=True, disk_limit=LIMIT, ide_bytes=padded)
    if planned is not None:
        if not planned.get('single_volume'):
            raise ValueError('DH0 only: incompatible preflight plan')
        L.require_follows(planned, result, shrink=shrink)
    return result


def check_readback(layout, drives, plan):
    if (len(layout) != 1 or layout[0]['partition'] != 'DH0' or len(drives) != 1
            or drives[0]['partitions'] != ['DH0'] or drives[0]['readback'] != 'passed'
            or not drives[0]['bootable'] or drives[0]['bytes'] != plan['ide_bytes']
            or layout[0]['bytes'] != plan['partitions'][0]['bytes']):
        raise ValueError('expected exactly one verified bootable DH0 as planned')
    check_size(drives[0]['bytes'], layout[0]['free_bytes'])
    return dict(disk_bytes=drives[0]['bytes'], disk_limit=LIMIT, free_bytes=layout[0]['free_bytes'])


# Only lengths survive between the two preflights of a single image run.
# The final pack, byte comparison and disk checks never consult this table.
_lengths = {}
_length_lock = Lock()


def _length(task):
    path, expected, crc, step = task[:4]
    kind = task[4] if len(task) > 4 else ('model' if crc is None else 'store')
    raw = path.read_bytes()
    if len(raw) != expected or (crc is not None and zlib.crc32(raw) != crc):
        raise ValueError('CHIM preflight index mismatch: ' + str(path))
    key = (filepack.LEVEL, filepack.FILTERS, step, kind, hashlib.sha256(raw).digest())
    with _length_lock:
        known = _lengths.get(key)
    if known is not None:
        return known
    if kind in ('base', 'store'):
        encode = filepack.pack
    elif kind == 'model':
        from chim.modelpack import packed as encode
    else:
        from chim import assetpack
        encode = {'sound': assetpack.sound, 'area': assetpack.areas}[kind]
    # The area directory is always reconstructed. Its individual records are cached.
    stored = len(encode(raw, step) if kind == 'area' else
                 pack_cache.encode(kind, raw, step, encode, key[-1].hex()))
    with _length_lock:
        if len(_lengths) >= 131072:
            _lengths.clear()
        _lengths[key] = stored
    return stored


def measure_models(files, models, workers):
    """Uncapped image plans. Use only the spare job slots and keep the input queue bounded."""
    if not models:
        return
    workers = max(1, int(workers))
    if workers == 1:
        files.update({name: _length(task) for name, task in models.items()})
        return
    # Largest first, with bounded waves. No additional parallelism on oversized inputs.
    names = sorted(models, key=lambda name: (-models[name][1], name))
    measured = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        start = 0
        while start < len(names):
            end = start + (1 if models[names[start]][1] > 16 * L.MIB else workers * 4)
            batch = names[start:end]
            measured.update(zip(batch, pool.map(_length, (models[k] for k in batch))))
            start = end
    files.update(measured)


def _store_roots(files, boot, interiors, layers):
    from chim.layer_stores import parse
    roots = {key: Path(world) / 'chim' for key, world in parse(layers or ())}
    if interiors:
        roots['chimi'] = Path(interiors) / 'chimi'
    found = False
    for name in filepack.BOOT_STORES:
        prefix = 'id1/' + name + '/'
        if not any(p.startswith(prefix) for p in files):
            continue
        root = Path(boot) / 'id1' / name
        if not (root / 'world.cwi').is_file():
            root = roots.get(name, root)
        yield root, prefix
        found = True
    if not found:
        raise ValueError('--chim-store-blocks needs at least one installed CHIM store')


def _budget(rows, pending, reserve_mib):
    """Bytes left after counting every file header, directory, fixed file and mandatory data block."""
    mib = (LIMIT - RDB_BYTES) // L.MIB
    while mib > 0 and ide_cylinder_bytes(mib * L.MIB + RDB_BYTES) > LIMIT:
        mib -= 1
    # A nonempty file needs at least one data block. This deliberately assumes
    # nothing about its compression ratio, extension blocks or SFB1 headers.
    probe = L.Part('DH0', 'AMIWIND', 'boot', reserve_mib, disk_folders.rows_for(rows))
    probe.add([(name, min(n, 1) if name in pending else n)
               for name, n in rows.items() if name != L.VOLUMES_FILE])
    return L.free_bytes(mib, probe.blocks) - probe.headroom


def measure_stores(files, boot, interiors, layers, step, *, base=None, base_step=None,
                   world=None, maps=(), reserve_mib=100, workers=1, models=None):
    """Measure eligible files only. Stop once even the best remaining sizes cannot fit this preflight."""
    if not step and not base_step and not models:
        return
    rows = dict(files)
    if world is not None:
        if 'world.cwi' not in world or not base:
            raise ValueError('DH0 needs the CHIM world index')
        rows.update((PREFIX + rel, n) for rel, n in world.items())
    rows.update(maps)
    sources = []
    if step:
        sources.extend((root, prefix, step) for root, prefix in _store_roots(files, boot, interiors, layers))
    if base_step:
        sources.append((base, PREFIX, base_step))
    tasks = dict(models or {})
    for root, prefix, block_size in sources:
        _, entries, _ = filepack._inventory(root)
        for rel, row in entries.items():
            name = prefix + rel
            if name not in rows or not rel.lower().endswith(('.ccs', '.ccf')):
                continue
            if rows[name] != row['bytes']:
                raise ValueError('CHIM preflight index mismatch: ' + name)
            kind = 'base' if prefix == PREFIX else 'store'
            tasks[name] = (root / rel, row['bytes'], row['crc'], block_size, kind)
    left = _budget(rows, tasks, reserve_mib)

    def require_space(count):
        if left < 0:
            raise ValueError('DH0 only: preflight exceeds the %d byte padded disk by at least %d allocation '
                             'bytes with %d MiB reserved after measuring %d/%d files, no spill'
                             % (LIMIT, -left, reserve_mib, count, len(tasks)))

    require_space(0)
    # Keep the queue bounded. A refusal needs at most the rest of one batch.
    # Do not fan out large-file reads beyond a bounded working set.
    names = sorted(tasks, key=lambda k: (-rows[k], k))
    workers = max(1, int(workers))
    count = 0
    measured = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while count < len(names):
            width = 1 if rows[names[count]] > 16 * L.MIB else workers
            batch = names[count:count + width]
            jobs = [tasks[k] for k in batch]
            lengths = pool.map(_length, jobs) if len(batch) > 1 else map(_length, jobs)
            for name, n in zip(batch, lengths):
                left -= (L.file_blocks(n) - L.file_blocks(min(rows[name], 1))) * L.BLOCK
                measured[name] = n
                count += 1
                require_space(count)
    for name, n in measured.items():
        if name.startswith(PREFIX):
            world[name[len(PREFIX):]] = n
        else:
            files[name] = n


def world_pairs(root):
    """Keep the indexed world together in pack order, preserving any extra files after it."""
    root = Path(root)
    _, entries, files = filepack._inventory(root)
    ordered = ['world.cwi', *entries]
    indexed = set(ordered)
    extra = [rel for rel in files if rel not in indexed]
    return [(root / rel, PREFIX + rel) for rel in ordered + extra]


def add_world_ops(ops, root):
    pairs = world_pairs(root)
    dirs = {op[1] for op in ops if op[0] == 'dir'}
    if any(op[-1].lower() == disk.IMAGE_BASE or op[-1].lower().startswith(PREFIX) for op in ops):
        raise ValueError('id1/chim already in boot tree')
    names = [name for _, name in pairs]
    problems = disk.name_rules(names)
    if problems:
        raise ValueError('CHIM disk layout: ' + ', '.join(problems[:5]))
    folders = disk.directories([name[len(PREFIX):] for name in names], disk.IMAGE_BASE)
    return ops + [('dir', d) for d in folders if d not in dirs] + [('file', p, name) for p, name in pairs]


def read_world(part, root, jobs):
    from ffs_readback import read_back
    pairs = world_pairs(root)
    files, nodes, mismatch = read_back(part, pairs, jobs=jobs, blocks=True)
    if mismatch is not None:
        raise ValueError('CHIM partition readback mismatch: ' + mismatch)
    gate = disk.layout_gate(part, [name for _, name in pairs], nodes=nodes)
    if not gate['ok']:
        raise ValueError('CHIM disk layout: ' + ', '.join(gate['failures'][:5]))
    return files, gate
