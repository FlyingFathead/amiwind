# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM world's frames kept out of the world stage's main process (BUILD-CHIM-MAIN-MEMORY-46).

The outdoor world stage (tools/chim/build.py build_world, then tools/chim/world.py build_frames) held every frame's
input in its main process from the areas to the end: in the v0.0.71 build from scratch the main process reached
25.5 GiB, more than a 32 GB machine can give it beside one worker (BUILD-TESTER-32GB-OOM-67). Measured on a block of
100 region frames built from the unit cache: the main process grew 9.9 MiB a frame while the areas were prepared, and
85 % of the model lumps the frames held (69 % of the terrain lumps) were the same bytes in several frames.

Three methods, AMIWIND_CHIM_FRAMES (a machine setting: the world files are the same bytes with each):

  disk (default)  each area's frame input is written to the stage's scratch folder by the worker that made it, and the
                  main process keeps only its light fields (LazySpec: the frame, its counts, the fallback and hull
                  lists); a frame's layout and visibility rows are written beside it by the worker that made them.
                  The steps that need a frame load it, one frame at a time; the pack writes each frame's files as it
                  packs it and keeps only the sizes of the records it has written; the brush images it hands to its
                  workers hold one copy of each repeated lump; the source manifest and the receipt are written as
                  they are encoded (write_json), not built whole first.
  intern          every frame input in the main process as before, with its repeated bytes held once (Interner).
  memory          the method before v0.0.72.

The frame store lives in the build's scratch folder (tools/build_scratch.py) and is removed when the world is written
(close); a stopped stage leaves it to the scratch cleanup. Nothing here is part of a unit's key: no unit worker reaches
this module.
"""
import atexit
from collections.abc import MutableMapping
import json
import os
from pathlib import Path
import pickle
import shutil
import tempfile

MODE_ENV = 'AMIWIND_CHIM_FRAMES'
MODES = ('disk', 'intern', 'memory')
# the fields of a frame input the main process keeps in the disk method (the rest is loaded when a step asks)
LIGHT_KEYS = ('frame', 'fallbacks', 'fallback_reasons', 'routed_hulls', 'hull_checks')
PROTOCOL = 5


def mode():
    """The method of this build (MODE_ENV), checked."""
    value = os.environ.get(MODE_ENV, 'disk') or 'disk'
    if value not in MODES:
        raise ValueError('%s=%s: choose %s' % (MODE_ENV, value, ' or '.join(MODES)))
    return value


# --------------------------------------------------------------------------
# One copy of each repeated content

class Interner:
    """One bytes object per content: model lumps, terrain lumps and texture images that are the same bytes in several
    frames are held once. The values never change, so neither do the files made from them."""

    def __init__(self):
        self.pool = {}
        self.seen = 0
        self.kept = 0

    def bytes(self, value):
        if not isinstance(value, bytes):
            return value
        self.seen += len(value)
        held = self.pool.get(value)
        if held is None:
            self.pool[value] = held = value
            self.kept += len(value)
        return held

    def lumps(self, lumps):
        return [self.bytes(x) for x in lumps]

    def spec(self, spec):
        """SPEC (a frame input) with its lumps and texture images interned, in place; SPEC returned."""
        for v in (spec.get('variants') or {}).values():
            if isinstance(v.get('lumps'), list):
                v['lumps'] = self.lumps(v['lumps'])
        for t in (spec.get('terrain') or {}).values():
            if isinstance(t.get('lumps'), list):
                t['lumps'] = self.lumps(t['lumps'])
        for t in (spec.get('textures') or {}).values():
            if isinstance(t.get('miptex'), bytes):
                t['miptex'] = self.bytes(t['miptex'])
        return spec

    def summary(self):
        return '%.1f MiB of lumps and texture images held as %.1f MiB (%d contents)' % (
            self.seen / 1048576.0, self.kept / 1048576.0, len(self.pool))


# --------------------------------------------------------------------------
# Frame inputs on disk

def write(path, value):
    """VALUE pickled to PATH (written whole to a temporary name, then moved into place)."""
    path = Path(path)
    temporary = path.with_name(path.name + '.part')
    with open(temporary, 'wb') as handle:
        pickle.dump(value, handle, protocol=PROTOCOL)
    os.replace(temporary, path)


def read(path):
    with open(path, 'rb') as handle:
        return pickle.load(handle)


def _meta(spec):
    return {'placements': len(spec['placements']),
            'terrain_refs': any('offset' in t for t in spec['terrain'].values()),
            'angles': any('angles' in p for p in spec['placements'])}


class LazySpec(MutableMapping):
    """A frame input kept on disk (the disk method): its LIGHT_KEYS and counts here, the rest loaded from PATH when a
    step asks for it and kept until release(). A loaded frame may have been changed in place (a nested list or dict):
    release(save=True) writes it back."""

    def __init__(self, path, spec):
        self.path = str(path)
        self.light = {k: spec[k] for k in LIGHT_KEYS if k in spec}
        self.meta = _meta(spec)
        self.full = None

    def __getstate__(self):
        return {'path': self.path, 'light': self.light, 'meta': self.meta, 'full': None}

    def load(self):
        if self.full is None:
            self.full = read(self.path)
        return self.full

    @property
    def loaded(self):
        return self.full is not None

    def __getitem__(self, key):
        if self.full is None and key in self.light:
            return self.light[key]
        return self.load()[key]

    def __setitem__(self, key, value):
        self.load()[key] = value

    def __delitem__(self, key):
        del self.load()[key]

    def __contains__(self, key):
        if self.full is None and key in self.light:
            return True
        return key in self.load()

    def __iter__(self):
        return iter(self.load())

    def __len__(self):
        return len(self.load())

    def release(self, save=False):
        """Drop the loaded frame (SAVE: write it back first, its light fields and counts made again from it)."""
        if self.full is None:
            return
        if save:
            write(self.path, self.full)
            self.light = {k: self.full[k] for k in LIGHT_KEYS if k in self.full}
            self.meta = _meta(self.full)
        self.full = None


def spill(folder, name, spec):
    """SPEC written to FOLDER (its own file, NAME the area) by the process that made it; the LazySpec of it."""
    path = Path(folder) / ('%s.frame' % _safe(name))
    write(path, spec)
    return LazySpec(path, spec)


def _safe(name):
    return ''.join(c if c.isalnum() or c in '-_.' else '_' for c in str(name))


def settle(specs):
    """Every loaded frame of SPECS written back and dropped (after a step that may have changed them in place)."""
    for spec in specs:
        if isinstance(spec, LazySpec) and spec.loaded:
            spec.release(save=True)


def release(spec):
    """Drop a frame loaded only to be read (no write)."""
    if isinstance(spec, LazySpec):
        spec.release()


def placement_count(spec):
    return spec.meta['placements'] if isinstance(spec, LazySpec) else len(spec['placements'])


def terrain_refs(spec):
    return spec.meta['terrain_refs'] if isinstance(spec, LazySpec) else any(
        'offset' in t for t in spec['terrain'].values())


def has_angles(spec):
    return spec.meta['angles'] if isinstance(spec, LazySpec) else any('angles' in p for p in spec['placements'])


def stored(spec):
    """The file of a frame input on disk, or None for one in memory."""
    return spec.path if isinstance(spec, LazySpec) else None


# --------------------------------------------------------------------------
# The store of one world

class Store:
    """The scratch folder of one world's frames (open: in the build's scratch folder; close: removed)."""

    def __init__(self, near=None):
        from build_scratch import scratch_root
        root = scratch_root(near)
        root.mkdir(parents=True, exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(prefix='chim-frames-', dir=str(root)))
        self._last = (None, None)
        atexit.register(self.close)

    def parts_path(self, name):
        return str(self.folder / ('%s.parts' % _safe(name)))

    def parts(self, path):
        """The parts file at PATH (a frame's layout and rows), the last one read kept."""
        if self._last[0] != path:
            self._last = (path, None)
            self._last = (path, read(path))
        return self._last[1]

    def close(self):
        self._last = (None, None)
        if self.folder is not None and self.folder.exists():
            shutil.rmtree(self.folder, ignore_errors=True)
        self.folder = None


class StoredFrames:
    """The per-frame results of the layout and rows step, by frame index: in memory (a value) or on disk (a parts
    file written by the worker). KIND 'layout' gives (world, by_chunk, rows_in, first, owned_total); 'rows' the
    frame's visibility rows. Read one at a time, in order."""

    def __init__(self, store, kind, entries, worlds=None):
        self.store, self.kind, self.entries, self.worlds = store, kind, entries, worlds

    def __len__(self):
        return len(self.entries)

    def __getitem__(self, i):
        entry = self.entries[i]
        if not (isinstance(entry, tuple) and entry and isinstance(entry[0], str) and entry[0] == 'stored'):
            return entry
        _, path, first, owned_total = entry
        parts = self.store.parts(path)
        if self.kind == 'layout':
            return (self.worlds[i], parts['by_chunk'], parts['rows_in'], first, owned_total)
        return parts['rows']

    def __iter__(self):
        for i in range(len(self.entries)):
            yield self[i]

    def all_packed(self):
        """True when every frame's rows came packed from the workers (the pack's line says so), read without
        loading them: rows on disk are always packed."""
        return all((isinstance(e, tuple) and e and isinstance(e[0], str) and e[0] == 'stored') or len(e) == 2
                   for e in self.entries)


# --------------------------------------------------------------------------
# The pack, frame by frame

class Size:
    """The length of a record the pack has written: only its size is read again (the index, the terrain references,
    the receipt), so the bytes go."""
    __slots__ = ('n',)

    def __init__(self, n):
        self.n = int(n)

    def __len__(self):
        return self.n


class FileWriter:
    """The pack's files written beside its walk (THREADS for file I/O; 1: here), in the order given; finish() waits
    and gives each file's written flag (write_if_changed), in that order."""

    def __init__(self, root, threads, write):
        from concurrent.futures import ThreadPoolExecutor
        self.root, self.write = Path(root), write
        self.names, self.results = [], []
        self.pool = ThreadPoolExecutor(max(2, int(threads))) if threads > 1 else None

    def add(self, rel, blob):
        self.names.append(rel)
        self.results.append(self.write(self.root / rel, blob) if self.pool is None else
                            self.pool.submit(self.write, self.root / rel, blob))

    def finish(self):
        try:
            return [r if isinstance(r, bool) else r.result() for r in self.results]
        finally:
            if self.pool is not None:
                self.pool.shutdown()


class TerrainTotals:
    """The receipt's terrain figures summed as the pack meets each chunk (the pack kept every chunk's facts until the
    end before): the same sums in the same order, the same sorted lists."""

    def __init__(self):
        self.tiles = self.faces = self.water_faces = 0
        self.fallbacks, self.patched = [], []

    def add(self, key, info):
        self.tiles += info['tiles']
        self.faces += info['faces']
        self.water_faces += info['water_faces']
        check = info.get('hull_check') or {}
        if check.get('fallback'):
            self.fallbacks.append('%s %s' % (key, check['short']))
        if check.get('patched_rounds'):
            self.patched.append('%s +%d nodes' % (key, check.get('patched_nodes', 0)))

    def receipt(self):
        return {'tiles': self.tiles, 'faces': self.faces, 'water_faces': self.water_faces,
                'compiled_hull_fallbacks': sorted(self.fallbacks), 'compiled_hull_patched': sorted(self.patched)}


# --------------------------------------------------------------------------
# JSON written as it is encoded

def write_json(path, value, split=(), jobs=1, indent=1):
    """VALUE as tools/parallel_json.py dumps writes it (sorted keys, INDENT), plus a newline, written to PATH while the
    lists at SPLIT are encoded on the worker pool: the same bytes, without the whole text in memory at once (the CHIM
    source manifest is about 750 MB of text; joined, replaced and encoded whole it took about three times that)."""
    import parallel_json
    from build_parallel import in_order_map, stage_ceiling
    skeleton, lists = parallel_json._skeleton(value, [tuple(p) for p in split])
    text = json.dumps(skeleton, indent=indent, sort_keys=True)
    places = []
    for n, (list_path, items, marker) in enumerate(lists):
        encoded = json.dumps(marker)
        if text.count(encoded) != 1:
            raise ValueError('frame_store.write_json: the place of %s is not unique' % (list_path,))
        places.append((text.index(encoded), len(encoded), n))
    places.sort()
    jobs = stage_ceiling(jobs)
    tasks, owners = [], []
    for _, _, n in places:
        list_path, items, _ = lists[n]
        prefix = ' ' * (indent * (len(list_path) + 1))
        size = max(1, min(parallel_json.BATCH_ITEMS, -(-len(items) // (parallel_json.TASKS_PER_WORKER * max(1, jobs)))))
        for k in range(0, len(items), size):
            tasks.append((items[k:k + size], prefix, indent, True))
            owners.append(n)
    if jobs > 1 and len(tasks) > 1:
        texts = in_order_map(parallel_json._encode_task, tasks, min(jobs, len(tasks)))
    else:
        texts = map(parallel_json._encode_task, tasks)
    texts = iter(texts)
    batches = {}
    for n in owners:
        batches[n] = batches.get(n, 0) + 1
    path = Path(path)
    temporary = path.with_name(path.name + '.part')
    with open(temporary, 'w', encoding='utf-8', newline='\n') as out:
        at = 0
        for start, length, n in places:
            list_path, items, _ = lists[n]
            out.write(text[at:start])
            if items:
                out.write('[\n')
                for k in range(batches[n]):
                    if k:
                        out.write(',\n')
                    out.write(next(texts))
                out.write('\n' + ' ' * (indent * len(list_path)) + ']')
            else:
                out.write('[]')
            at = start + length
        out.write(text[at:])
        out.write('\n')
    os.replace(temporary, path)
