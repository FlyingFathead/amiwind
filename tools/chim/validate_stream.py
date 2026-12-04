# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM world stage's validation, measurements and gates with one frame at a time in the main process
(BUILD-TESTER-32GB-OOM-67).

After the outdoor world conversion held one frame at a time (tools/chim/frame_store.py), the stage's main process
peaked in its validation: the whole-world rerun of v0.0.72-dev1 measured 14.8 GiB there (the source manifest 2.2 GiB
as objects, the loaded world 5.8 GiB, the cross-checks' visibility 4.2 GiB), and kept it through the stats and the
zone walk. On a 32 GB machine fewer workers do not help: one process holds it.

Two methods, AMIWIND_CHIM_VALIDATE_FRAMES (a machine setting: the reports are the same bytes with each):

  disk (default)  the source manifest is indexed, not loaded: each frame section is read from the file when a check
                  asks for it (SourceManifest), and only its few whole-world facts are kept. The world's frames are
                  read on the worker pool and written to the stage's scratch folder by the worker that read them; the
                  main process keeps each frame's path and header (FrameRows). The per-chunk checks, the frame set-up
                  and the whole-world cross-checks run on the workers, frame by frame in pack order (a worker reads the
                  frame and its section itself), and each frame's visibility is written beside it; the main process
                  keeps the light per-chunk entries, the counts and the order-dependent checks, in frame order. The
                  measurements and the gates read a frame's chunks or visibility from the store when they use them,
                  the last two kept.
  memory          the method before v0.0.72 (tools/chim/validate.py report_world): the whole world in the main
                  process.

The failures, their order and texts, the report and every gate's output are the same with either method (tests:
tests/test_chim_validate_stream.py; the whole world: every output file by SHA-256). This module is not reached by
tools/chim/validate.py, so the validation's stored unit results (pass_cache 'chim-validate', keyed by that file and what
it reaches) stay valid; its workers call validate.py's own unit functions with the same inputs.
"""
import collections
import hashlib
import json
import mmap
import os
import struct
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from chim import format as F  # noqa: E402
from chim import frame_store  # noqa: E402
from chim import validate as V  # noqa: E402

MODE_ENV = 'AMIWIND_CHIM_VALIDATE_FRAMES'
MODES = ('disk', 'memory')
HELD = 2            # frame rows, visibility records and sections a process keeps after reading them


def mode():
    """The method of this build (MODE_ENV), checked."""
    value = os.environ.get(MODE_ENV, 'disk') or 'disk'
    if value not in MODES:
        raise ValueError('%s=%s: choose %s' % (MODE_ENV, value, ' or '.join(MODES)))
    return value


# --------------------------------------------------------------------------
# What a process reads back, the last few kept

_HELD = collections.OrderedDict()
_HELD_LOCK = threading.Lock()       # the stats run in a thread beside the zone walk


def _held(key, load):
    with _HELD_LOCK:
        if key in _HELD:
            _HELD.move_to_end(key)
            return _HELD[key]
    value = load()
    with _HELD_LOCK:
        _HELD[key] = value
        _HELD.move_to_end(key)
        while len(_HELD) > HELD:
            _HELD.popitem(last=False)
    return value


def _row(path):
    """A frame row (path, frame, chunks) the load wrote (load_world's layout)."""
    return _held(('row', path), lambda: frame_store.read(path))


def forget():
    """Drop what this process holds of the store (its rows, records and sections)."""
    with _HELD_LOCK:
        _HELD.clear()


class LazyChunks(Sequence):
    """A frame's chunks (load_world's list of chunk dicts), read from the store when they are used. Pickled as its
    file and count, so a pool worker reads the frame itself."""
    __slots__ = ('file', 'count')

    def __init__(self, file, count):
        self.file, self.count = file, count

    def _chunks(self):
        return _row(self.file)[2]

    def __len__(self):
        return self.count

    def __getitem__(self, i):
        return self._chunks()[i]

    def __iter__(self):
        return iter(self._chunks())

    def __eq__(self, other):
        return isinstance(other, Sequence) and list(self) == list(other)

    __hash__ = None

    def __reduce__(self):
        return LazyChunks, (self.file, self.count)


class FrameRows(Sequence):
    """load_world's frames [(path, frame, chunks)]: each frame's path and header held here, its chunks on disk
    (LazyChunks)."""

    def __init__(self, headers, store=None):
        self.headers = headers          # [(path, frame, chunk count, row file, owned models)]
        self.store = store

    def __len__(self):
        return len(self.headers)

    def __getitem__(self, i):
        if isinstance(i, slice):
            return [self[k] for k in range(*i.indices(len(self)))]
        path, frame, count, file = self.headers[i][:4]
        return path, frame, LazyChunks(file, count)


class StoredRecords(Sequence):
    """Records written one file each (a frame's visibility), read when they are used."""

    def __init__(self, files):
        self.files = files

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        if isinstance(i, slice):
            return [self[k] for k in range(*i.indices(len(self)))]
        path = self.files[i]
        return _held(('record', path), lambda: frame_store.read(path))


def release(world):
    """Remove the store of a world this module validated (its frame rows and visibility); nothing for another."""
    frames = (world or {}).get('frames')
    store = getattr(frames, 'store', None)
    forget()
    if store is not None:
        store.close()


# --------------------------------------------------------------------------
# The source manifest, one frame section at a time

FRAMES_KEY = b'\n "frames": [\n'


class SourceManifest:
    """chim-source.json without its frame sections in memory (the manifest is about 740 MB of JSON for the whole
    world, 2.2 GiB as objects). The file as tools/chim/world.py writes it (indent 1): its top-level keys are read
    with the frames left out, and each frame section's byte range is found by its indentation (a section is a line
    '  {' to a line '  }' inside the frames array; JSON strings hold no newline). Each section is parsed once here
    for its cell and the few facts the whole-world checks read; a check that needs a section reads it again
    (section(), or load_section(ref()) in a worker). Any other layout: the whole document is read as before."""

    def __init__(self, path):
        self.path = str(path)
        self.doc = None             # the top-level keys; 'frames' left out when indexed
        self.ranges = None          # [(start, end)] of each frame section in the file
        self.inline = None          # [section] when the file is not indexed
        self.facts = []
        self._index()

    def _index(self):
        with open(self.path, 'rb') as handle:
            size = os.fstat(handle.fileno()).st_size
            ranges = None
            if size:
                with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                    ranges = self._ranges(mm)
                    if ranges is not None:
                        self.doc = json.loads(mm[:ranges[0]] + mm[ranges[1]:])
                        self.ranges = ranges[2]
                        for start, end in self.ranges:
                            self.facts.append(_facts(json.loads(mm[start:end])))
            if ranges is None:
                handle.seek(0)
                self.doc = json.loads(handle.read())
                self.inline = list(self.doc.get('frames', []))
                self.facts = [_facts(s) for s in self.inline]

    @staticmethod
    def _ranges(mm):
        """(head end, tail start, [(start, end)]) of the frames array and its sections, or None."""
        key = mm.find(FRAMES_KEY)
        if key < 0:
            return None
        body = key + len(FRAMES_KEY)
        close = mm.find(b'\n ]', body)
        if close < 0:
            return None
        ranges, at = [], body
        while True:
            if mm[at:at + 4] != b'  {\n':
                return None
            stop = mm.find(b'\n  }', at)
            if stop < 0 or stop > close:
                return None
            stop += 4
            ranges.append((at, stop))
            if stop == close:
                break
            if mm[stop:stop + 2] != b',\n':
                return None
            at = stop + 2
        return body, close, ranges

    def __contains__(self, key):
        return key == 'frames' and (self.ranges is not None or 'frames' in self.doc) or key in self.doc

    def get(self, key, default=None):
        if key == 'frames':
            raise KeyError('the frame sections are read one at a time: section(i)')
        return self.doc.get(key, default)

    def has_frames(self):
        return self.ranges is not None or 'frames' in self.doc

    def count(self):
        """len(manifest.get('frames', []))."""
        return len(self.facts) if self.has_frames() else 0

    def by_cell(self):
        """{cell: section index}, the last section of a cell winning (as a dict built over the sections)."""
        return {tuple(f['cell']): i for i, f in enumerate(self.facts)}

    def section(self, i):
        """Section I (-1: the whole manifest of one frame, which has no frame sections)."""
        if i == -1:
            return self.doc
        if self.inline is not None:
            return self.inline[i]
        return _held(('section', self.path, i), lambda: load_section(self.ref(i)))

    def ref(self, i):
        """What a worker reads section I with (load_section)."""
        if i == -1 or self.inline is not None:
            return ('inline', self.section(i))
        start, end = self.ranges[i]
        return ('file', self.path, start, end)

    def fact(self, i):
        return _facts(self.doc) if i == -1 else self.facts[i]

    def cells_doc(self):
        """chim.stats.source_cells of the manifest: each frame's area and cell."""
        if not self.has_frames():
            return {'frames': []}
        return {'frames': [{k: f[k] for k in ('town', 'cell') if k in f} for f in self.facts]}


def _facts(s):
    """What the whole-world checks and the measurements read of a frame section."""
    out = {'empty': not s, 'ownership': 'frame_ownership' in s,
           'ownership_schema': isinstance(s.get('frame_ownership'), dict) and s['frame_ownership'].get('schema') == 1,
           'doors': s.get('doors') if s else None}
    for key in ('cell', 'town', 'terrain_tiles'):
        if key in s:
            out[key] = s[key]
    if 'placements' in s:
        out['refs'] = [int(r['ref']) for r in s['placements']]
    return out


def load_section(ref):
    """A frame section from SourceManifest.ref (in a worker, or here)."""
    if ref[0] == 'inline':
        return ref[1]
    _, path, start, end = ref
    with open(path, 'rb') as handle:
        handle.seek(start)
        return json.loads(handle.read(end - start))


def _section(ref):
    """load_section, the last few kept in this process (a big frame's chunk runs read the same section)."""
    if ref is None:
        return None
    if ref[0] == 'inline':
        return ref[1]
    return _held(('section',) + tuple(ref[1:]), lambda: load_section(ref))


def source_sections(source, frames):
    """validate.source_sections as {frame file path: section index} (-1: the one-frame manifest itself)."""
    if source is None:
        return {}
    if not source.has_frames():
        return {frames[0][0]: -1} if len(frames) == 1 else {}
    by_cell = source.by_cell()
    return {path: by_cell[tuple(frame['cell'])] for path, frame, _ in frames if tuple(frame['cell']) in by_cell}


def open_source(path):
    """The source manifest at PATH for this method: a SourceManifest (disk), else the parsed document (memory)."""
    if mode() == 'disk':
        return SourceManifest(path)
    return json.loads(Path(path).read_text(encoding='utf-8'))


# --------------------------------------------------------------------------
# Reading the world

def _store_frames_task(task):
    """Worker of load_world: validate._read_frames_task on a group of frame files, each frame row written to the
    store (FOLDER/<file row>.row) instead of going back through the pipe. Returns [(failures, (path, frame, chunk
    count, row file, owned models) or None, terrain ids)]. The rows are load_world's without the shared copy of each
    referenced terrain record ('terrain_record', which no check reads)."""
    root, rows, files, folder = task
    out = []
    for row, (fails, frame_row, used, _) in zip(rows, V._read_frames_task((root, rows, files))):
        header = None
        if frame_row is not None:
            path = os.path.join(folder, '%06d.row' % row)
            frame_store.write(path, frame_row)
            owned = sorted({p['model'] for c in frame_row[2] for p in c['owned']})
            header = (frame_row[0], frame_row[1], len(frame_row[2]), path, owned)
        out.append((fails, header, used))
    # the sectors validate._read_frames_task keeps per process (up to 256): one group's at a time here
    V._SECTORS.clear()
    return out


def load_world(out, fails, jobs, store):
    """validate.load_world with the frames on disk: the same checks, failures and order; returns (settings, files,
    sizes, textures, models, FrameRows). Each file is read once and let go (its CRC, and a sector's records: only the
    model and texture records keep their bytes); the frame files are read on the worker pool (in-process with one
    job), each frame row written to STORE by its worker."""
    from chim import placed  # noqa: F401 (format 0.8 headers)
    from chim import reach  # noqa: F401 (format 0.9 headers)
    root = Path(out) / 'chim'
    sizes = V.ffs_rules(root, fails)
    settings, files, mdir, tdir = F.read_index((root / 'world.cwi').read_bytes())
    listed = {f['path'] for f in files} | {'world.cwi'}
    fails.check(set(sizes) == listed, 'index lists %s, disk holds %s' % (sorted(listed - set(sizes)),
                                                                         sorted(set(sizes) - listed)))
    # validate.load_world checks every file's size and CRC first, then every sector: the same order here, from one
    # read of each file
    crc_fails, sector_fails = V.Failures(), V.Failures()
    records = {}                        # (file row, offset) -> record (bytes kept for models and textures only)
    stored = collections.Counter()      # (kind, id, frame) -> records
    for row, f in enumerate(files):
        p = root / f['path']
        data = p.read_bytes() if p.is_file() else b''
        crc_fails.check(len(data) == f['bytes'] and F.crc32(data) == f['crc'], 'index size/CRC mismatch: ' + f['path'])
        if f['kind'] != b'SECT':
            continue
        try:
            recs = F.read_sector(data)
        except ValueError as e:
            sector_fails.append('%s: %s' % (f['path'], e))
            continue
        sector_fails.check(len(recs) == f['entries'], 'sector record count differs from its index row: ' + f['path'])
        kinds = [r['kind'] for r in recs]
        sector_fails.check(kinds == sorted(kinds, key=F.RECORD_KINDS.index),
                           f['path'] + ': records not in the order chunks, terrain, models, textures')
        for kind in (b'TERR', b'MODL', b'TEXR'):
            ids = [r['id'] for r in recs if r['kind'] == kind]
            sector_fails.check(ids == sorted(ids), f['path'] + ': %s records not in id order' % kind.decode())
        for r in recs:
            records[(row, r['offset'])] = r if r['kind'] in (b'MODL', b'TEXR') else {
                k: r[k] for k in ('kind', 'id', 'offset', 'bytes')}
            stored[(r['kind'], r['id'], tuple(f['cell']) if r['kind'] == b'CHNK' else None)] += 1
        del data, recs
    fails.extend(crc_fails)
    fails.extend(sector_fails)
    fails.check(all(n == 1 for n in stored.values()), 'records stored more than once: %s'
                % sorted(k[:2] for k, n in stored.items() if n > 1)[:5])
    textures, models = [], []
    for kind, directory, out_list in ((b'TEXR', tdir, textures), (b'MODL', mdir, models)):
        for i, e in enumerate(directory):
            r = records.get((e['file'], e['offset']))
            ok = fails.check(r is not None and r['kind'] == kind and r['id'] == i and r['bytes'] == e['bytes'],
                             '%s %d: the index directory does not point at its record' % (kind.decode(), i))
            data = r['data'] if ok else b''
            item = dict(e, file=files[e['file']]['path'] if e['file'] < len(files) else '?', file_row=e['file'])
            item['miptex' if kind == b'TEXR' else 'image'] = data
            out_list.append(item)
        fails.check(sum(1 for k in stored if k[0] == kind) == len(directory),
                    '%s records without a directory entry' % kind.decode())
    del records
    headers = []
    terrain_used = set()
    fram_rows = [row for row, f in enumerate(files) if f['kind'] == b'FRAM']
    from build_parallel import ordered_map, stage_ceiling
    jobs = stage_ceiling(jobs)
    lean = [{k: f[k] for k in ('path', 'kind', 'cell', 'sector', 'entries')} for f in files]
    folder = store.folder / 'rows'
    folder.mkdir(parents=True, exist_ok=True)
    # groups of frames on the workers (as validate.load_world cuts them); one frame at a time in this process
    size = max(1, -(-len(fram_rows) // (4 * jobs))) if jobs > 1 and len(fram_rows) > 1 else 1
    groups = [fram_rows[k:k + size] for k in range(0, len(fram_rows), size)]
    tasks = ((str(root), group, lean, str(folder)) for group in groups)
    # in file order, a window of groups at a time (results are handed back in order, none held beyond the window)
    found = (ordered_map(_store_frames_task, tasks, min(jobs, len(groups))) if jobs > 1 and len(fram_rows) > 1
             else map(_store_frames_task, tasks))
    for batch in found:
        for found_fails, header, used in batch:
            fails.extend(found_fails)
            terrain_used |= used
            if header is not None:
                headers.append(header)
    fails.check(settings['models'] == len(models) and settings['textures'] == len(textures)
                and settings['frames'] == len(headers), 'index totals do not match the files')
    stored_terrain = {k[1] for k in stored if k[0] == b'TERR'}
    fails.check(stored_terrain == terrain_used and stored_terrain == set(range(len(stored_terrain))),
                'terrain records %s are not each referenced, or ids not 0..n-1'
                % sorted(stored_terrain ^ terrain_used)[:5])
    return settings, files, sizes, textures, models, FrameRows(headers, store)


# --------------------------------------------------------------------------
# Source ownership (chim.ownership.binary_failures, frame by frame)

def _ownership_task(task):
    """Worker of binary_failures: chim.ownership._frame_binary_failures of one frame, its owned records read from its
    row and its ownership metadata from its section."""
    from chim import ownership as O
    file, section_ref, nmodels, digests = task
    path, frame, chunks = _row(file)
    m = _section(section_ref)['frame_ownership']
    return O._frame_binary_failures((path, frame, [p for c in chunks for p in c['owned']], m, nmodels, digests))


def binary_failures(out, source, sections, frames, models, jobs=1):
    """chim.ownership.binary_failures on the indexed manifest and the stored frames: the same failures in the same
    order. The whole-world part (every frame's ownership metadata) reads one section at a time."""
    from chim import ownership as O
    failures = O.source_failures(source.section(i) for i in sections.values())
    actual_hash = hashlib.sha256((Path(out) / 'chim/world.cwi').read_bytes()).hexdigest()
    if source.get('ownership_index_sha256') != actual_hash:
        failures.append('ownership metadata is not bound to this world index')
    work = []
    for header in frames.headers:
        path, file, owned = header[0], header[3], header[4]
        i = sections.get(path)
        if i is None or not source.fact(i)['ownership_schema']:
            continue
        work.append((file, i, owned))
    used = sorted({m for _, _, owned in work for m in owned if 0 <= m < len(models)})
    jobs = max(1, int(jobs or 1))
    if jobs > 1 and len(work) > 1:
        from build_parallel import ordered_map
        groups = [used[k:k + O.DIGEST_GROUP] for k in range(0, len(used), O.DIGEST_GROUP)]
        hashes = {}
        for ids, found in zip(groups, ordered_map(O._model_digests, [[models[i]['image'] for i in g] for g in groups],
                                                   min(jobs, len(groups) or 1))):
            hashes.update(zip(ids, found))
        tasks = ((file, source.ref(i), len(models), {mi: hashes[mi] for mi in owned if mi in hashes})
                 for file, i, owned in work)
        done = ordered_map(_ownership_task, tasks, min(jobs, len(work)))
    else:
        hashes = {mi: O.model_digest(F.read_brush_image(models[mi]['image'])) for mi in used}
        done = map(_ownership_task, ((file, source.ref(i), len(models), hashes) for file, i, _ in work))
    for found in done:
        failures += found
    return failures


# --------------------------------------------------------------------------
# The frames' checks on the workers

_BOUNDS = {}


def _model_bounds(path):
    if path not in _BOUNDS:
        _BOUNDS.clear()
        _BOUNDS[path] = frame_store.read(path)
    return _BOUNDS[path]


def _piece_task(task):
    """Worker: validate._chunk_checks of one run of a frame's chunks (its whole frame unless a big frame is split),
    the chunks read from the frame's row and the section from the manifest: the same unit and key as validate()'s."""
    file, start, stop, ntextures, section_ref, cache = task
    _, frame, chunks = _row(file)
    g, (lx, ly) = frame['grain'], frame['low']
    rows = [({k: c[k] for k in ('cx', 'cy', 'image', 'ref') if k in c},
             (lx + c['cx'] * g, ly + c['cy'] * g, lx + (c['cx'] + 1) * g, ly + (c['cy'] + 1) * g))
            for c in chunks[start:stop]]
    return V._chunk_checks((rows, ntextures, _section(section_ref), cache))


def _frame_task(task):
    """Worker (or this process): one frame's set-up and whole-frame cross-checks, as validate() makes them from its
    chunks and their check results (RESULTS), and its visibility record written to VIS_FILE. Returns what the main
    process folds in, in frame order: (part 1 failures with the PVS row failures in place, part 2, part 3, leaves
    per placement, chunks per placement, the per-chunk entries, the refs of the placements it owns, their pids,
    textures used, models used, terrain tiles, seam samples)."""
    from asset_census import ring_offsets
    file, results, has_section, section_ref, nmodels, bounds_file, reach, vis_file = task
    path, frame, chunks = _row(file)
    model_bounds = _model_bounds(bounds_file)
    part1 = V.Failures()
    used_tex, used_models = set(), set()
    terrain_tiles = seam_samples = 0
    g, (lx, ly), nx, ny = frame['grain'], frame['low'], frame['nx'], frame['ny']
    order = F.sector_order(nx, ny, frame['sector_chunks'])[0]
    owners = collections.defaultdict(list)
    copies = collections.defaultdict(list)
    trees, pvs_rows, pvs_at = {}, [], []
    frame_chunks = []
    for c, done in zip(chunks, results):
        part1.check(F.render_extent(c['image']) >= c['image_render'], path + ': chunk %d collision before render'
                    % c['index'])
        part1.extend(done['brush_fails'])
        used_tex.update(done['refs'])
        part1.extend(done['tree_fails'])
        trees[(c['cx'], c['cy'])] = done['tree']
        part1.check(c['leaves'] == len(trees[(c['cx'], c['cy'])][1]) - 1,
                    'chunk %d,%d: head leaf count differs from its subtree' % (c['cx'], c['cy']))
        pvs_rows.append(((c['cx'], c['cy']), c['pvs']))
        pvs_at.append((len(part1), (c['cx'], c['cy'])))
        if has_section:
            part1.extend(done['coverage_fails'])
            terrain_tiles += done['tiles']
            part1.extend(done['seam_fails'])
            seam_samples += done['samples']
        for r in c['owned']:
            owners[r['ref']].append((path, c['index'], r))
            part1.check(r['owner'] == c['index'], 'placement %d: owner record names another chunk' % r['ref'])
        for r in c['reach']:
            copies[r['ref']].append((path, c['index'], r))
        for r in c['owned'] + c['reach']:
            if part1.check(r['model'] < nmodels, 'placement %d: model id out of range' % r['ref']):
                used_models.add(r['model'])
        frame_chunks.append({'file': c['file'], 'frame': path, 'index': c['index'], 'cell': (c['cx'], c['cy']),
                             'sector': c['sector'], 'offset': c['offset'], 'render': c['render'],
                             'collision': c['collision'], 'faces': done['faces'], 'owned': c['owned'],
                             'reach': c['reach'], 'records': c['owned'] + c['reach'],
                             'terrain_textures': done['texture_refs']})
    section = _section(section_ref) if has_section else None
    used_here = {r['model'] for rows in owners.values() for _, _, r in rows if r['model'] < nmodels}
    task = {'owners': dict(owners), 'copies': dict(copies), 'order': order, 'grid': (g, lx, ly, nx, ny),
            'models': nmodels, 'bounds': {m: model_bounds[m] for m in used_here}, 'trees': trees,
            'hidden': None if section is None else section.get('story_hidden', []), 'offs': ring_offsets(g, reach),
            'vis': None, 'pvs': pvs_rows,
            'rows': [((c['cx'], c['cy']), c['owned'] + c['reach'], c['pvl']) for c in chunks],
            'owned_total': frame['owned_total']}
    part2, part3, leaves_of, chunks_of, pvl, ring, vis, pvs_fails = V._frame_cross_checks(task)
    for at, cell in reversed(pvs_at):
        if cell in pvs_fails:
            part1.insert(at, pvs_fails[cell])
    frame_store.write(vis_file, {'file': path, 'vis': vis, 'trees': trees, 'pvl': pvl, 'ring': ring})
    return (list(part1), list(part2), list(part3), leaves_of, chunks_of, frame_chunks, list(owners),
            [rows[0][2]['pid'] for rows in owners.values()], used_tex, used_models, terrain_tiles, seam_samples)


def _frames_in_order(pieces_done, frame_pieces):
    """The chunk check results of each frame, joined in chunk order: [result per chunk] per frame, in frame order."""
    done = iter(pieces_done)
    for n in frame_pieces:
        yield [r for _ in range(n) for r in next(done)]


# --------------------------------------------------------------------------
# The validation

def validate(out, source=None, palette=None, jobs=1, cross_checks='pool'):
    """validate.validate with one frame at a time in this process: (failures, world). SOURCE: a SourceManifest (or
    None). The world's 'frames' are a FrameRows and its 'visibility' a StoredRecords on the stage's scratch folder
    (release(world) removes them); everything else is held as validate() holds it. Same failures, same order."""
    if cross_checks not in ('pool', 'serial'):
        raise ValueError('cross_checks: pool or serial, not %r' % (cross_checks,))
    import build_profile
    import progress_line
    current = [None]

    def part_phase(name, detail=None):
        if current[0] is not None:
            current[0].__exit__(None, None, None)
        current[0] = build_profile.phase('CHIM validation: ' + name, detail, stream=sys.stderr).__enter__() \
            if name else None
        return current[0]
    fails = V.Failures()
    store = frame_store.Store(out)
    part_phase('load world')
    settings, files, sizes, textures, models, frames = load_world(out, fails, jobs, store)
    part_phase('textures and model checks', '%d textures, %d models' % (len(textures), len(models)))
    # (validate.validate's textures and models part, unchanged)
    tex_content = collections.Counter()
    for i, t in enumerate(textures):
        mip = t['miptex']
        name, w, h, *ofs = struct.unpack_from('<16s6I', mip)
        ok = fails.check((w, h) == (t['width'], t['height']) and w % 16 == 0 and h % 16 == 0
                         and len(mip) == 40 + w * h * 85 // 64 and ofs[0] == 40, 'texture %d: bad miptex' % i)
        engine = name.split(b'\0')[0].decode('ascii', 'replace')
        if ok:
            tex_content[F.texture_content(engine, mip)] += 1
    fails.check(all(v == 1 for v in tex_content.values()), 'textures: %d stored more than once'
                % sum(v - 1 for v in tex_content.values() if v > 1))
    fails.check(len({t['name'] for t in textures}) == len(textures), 'textures: duplicate identity names')
    receipt_path = Path(out) / 'chim-receipt.json'
    receipt = json.loads(receipt_path.read_text(encoding='utf-8')) if receipt_path.is_file() else {}
    exempt = {t for e in receipt.get('texture_effects') or [] for t in e.get('textures', [])}
    del receipt
    banked = V.sky_bank_texels(textures, palette, exempt)
    fails.check(not banked, 'textures: %d texels on the sky-bank palette entries in %d textures (first: %s); '
                'the image repaints them as sky colours (CHIM-TEXTURE-SPECKS-33)'
                % (sum(n for _, n in banked), len(banked), ', '.join('%s %d' % b for b in banked[:3])))
    used_tex = set()
    model_hash = collections.Counter(hashlib.sha256(m['image']).hexdigest() for m in models)
    fails.check(all(v == 1 for v in model_hash.values()), 'models: %d stored more than once'
                % sum(v - 1 for v in model_hash.values() if v > 1))
    fails.check(len({m['name'] for m in models}) == len(models), 'models: duplicate names')
    model_bounds, models_tex = [], []
    rows = [(i, m['name'], m['image'], m['render']) for i, m in enumerate(models)]
    cache = V.check_cache(counted=True)
    groups = [(rows[k:k + V.MODEL_GROUP], len(textures), cache) for k in range(0, len(rows), V.MODEL_GROUP)]
    for group in V._keyed_pool_map(V._model_checks, 'models', V._model_key, groups, jobs,
                                   lambda t: sum(len(m[2]) for m in t[0]), cache):
        for found, refs, bounds in group:
            fails.extend(found)
            models_tex.append(refs)
            used_tex.update(refs)
            model_bounds.append(bounds)
    del rows, groups
    part_phase('variant audit')
    from chim.variant_audit import audit_models, reference_stems
    references = reference_stems()
    variant_report = audit_models([{'name': m['name'], 'image': m['image']} for m in models], references,
                                  jobs=jobs if cross_checks == 'pool' else 1)
    for row in variant_report['failures']:
        fails.append('model %s: %s (base %s)' % (row['variant'], row['reason'], row['base']))
    for row in variant_report['topology_differences']:
        if row['mesh'] in references:
            fails.append('model %s: %d open edges, its base %s %d (vertices not shared as in the base)' % (
                row['variant'], row['topology']['open_edges'], row['base'], row['base_topology']['open_edges']))
    part_phase('source ownership', '%d frames' % len(frames))
    all_refs = set()
    used_models = set()
    terrain_tiles = 0
    seam_samples = 0
    per_chunk = []
    pids = []
    leaf_counts, chunk_counts, visibility = [], [], []
    sector_path = {(tuple(f['cell']), f['sector']): f['path'] for f in files if f['kind'] == b'SECT'}
    sections = source_sections(source, frames)
    if source is not None:
        fails.check(len(sections) == len(frames) and (len(frames) == 1 or source.count() == len(frames)),
                    'source manifest: %d frame sections for %d frames' % (len(sections), len(frames)))
    ownership_verified = False
    if source is not None and ('ownership_index_sha256' in source or
                               any(source.fact(i)['ownership'] for i in sections.values())):
        ownership_errors = binary_failures(out, source, sections, frames, models,
                                           jobs=jobs if cross_checks == 'pool' else 1)
        fails.extend('source ownership: ' + e for e in ownership_errors)
        ownership_verified = not ownership_errors
    met_models, met_textures = [], []
    met_model_set, met_texture_set = set(), set()
    # The frames, in pack order, a window at a time: each frame's chunk checks on the workers (a big frame in runs
    # of CHUNK_GROUP chunks, as validate() splits it: the same units and keys), then its set-up and cross-checks on a
    # worker (here with cross_checks 'serial' or one job), then its order-dependent checks here
    timer = part_phase('frames', '%d frames' % len(frames))
    current[0] = None          # ended below with its summary
    jobs = max(1, int(jobs or 1))
    group = V.CHUNK_GROUP if cross_checks == 'pool' and jobs > 1 else None
    bounds_file = str(store.folder / 'model-bounds.pickle')
    frame_store.write(bounds_file, model_bounds)
    (store.folder / 'vis').mkdir(parents=True, exist_ok=True)
    pieces, frame_pieces = [], []
    for header in frames.headers:
        path, file, n = header[0], header[3], header[2]
        step = group if group and n > group else max(1, n)
        starts = list(range(0, n, step)) or [0]
        frame_pieces.append(len(starts))
        i = sections.get(path)
        ref = source.ref(i) if i is not None else None
        pieces += [(file, k, min(n, k + step), len(textures), ref, cache) for k in starts]
    from build_parallel import ordered_map
    pieces_done = (ordered_map(_piece_task, iter(pieces), min(jobs, len(pieces)))
                   if jobs > 1 and len(pieces) > 1 else map(_piece_task, pieces))
    reach = settings['draw_distance'] + settings['hysteresis']
    vis_files = [str(store.folder / 'vis' / ('%06d.vis' % k)) for k in range(len(frames))]

    def frame_tasks():
        for k, results in enumerate(_frames_in_order(pieces_done, frame_pieces)):
            path, file = frames.headers[k][0], frames.headers[k][3]
            i = sections.get(path)
            yield (file, results, i is not None, source.ref(i) if i is not None else None, len(models), bounds_file,
                   reach, vis_files[k])
    if cross_checks == 'pool' and jobs > 1 and len(frames) > 1:
        crossed = ordered_map(_frame_task, frame_tasks(), min(jobs, len(frames)))
    else:
        crossed = map(_frame_task, frame_tasks())
    waited, t0 = 0.0, time.perf_counter()
    for number, (header, found) in enumerate(zip(frames.headers, crossed), 1):
        waited += time.perf_counter() - t0
        path, frame = header[0], header[1]
        (part1, part2, part3, leaves_of, chunks_of, frame_chunks, owner_refs, frame_pids, tex_here, models_here,
         tiles_here, samples_here) = found
        used_tex |= tex_here
        used_models |= models_here
        terrain_tiles += tiles_here
        seam_samples += samples_here
        per_chunk += frame_chunks
        first_failure = len(fails)          # this frame's failures get its name (BUILD-CHIM-VALIDATE-LATE-36)
        fails.extend(part1)
        # home rule: every model and texture lives in the sector where the pack walk first meets it
        model_order, texture_order, model_home, texture_home = V.first_met(frame_chunks, models_tex)
        cell = tuple(frame['cell'])
        for kind, home, items in (('model', model_home, models), ('texture', texture_home, textures)):
            wrong = [i for i, sec in home.items() if i not in (met_model_set if kind == 'model' else met_texture_set)
                     and items[i]['file'] != sector_path.get((cell, sec))]
            fails.check(not wrong, '%ss not stored in the sector that first needs them: %s' % (kind, wrong[:5]))
        new_models = [m for m in model_order if m not in met_model_set]
        new_textures = [t for t in texture_order if t not in met_texture_set]
        met_models += new_models
        met_textures += new_textures
        met_model_set.update(new_models)
        met_texture_set.update(new_textures)
        fails.extend(part2)
        leaf_counts += leaves_of
        chunk_counts += chunks_of
        owners = set(owner_refs)
        if not ownership_verified:
            fails.check(not all_refs & owners, 'placements owned by two frames')
        fails.extend(part3)
        visibility.append(vis_files[number - 1])
        all_refs |= owners
        pids += frame_pids
        i = sections.get(path)
        fact = None if i is None else source.fact(i)
        name = V.frame_label(path, frame, None if fact is None else ({} if fact['empty'] else
                                                                    {k: fact[k] for k in ('town',) if k in fact}))
        for k in range(first_failure, len(fails)):
            fails[k] = '%s: %s' % (name, fails[k])
        if len(frames) > 1:
            progress_line.emit('CHIM validation', path, '%d failures' % (len(fails) - first_failure),
                               (number, len(frames), 'frames'), stream=sys.stderr)
        t0 = time.perf_counter()
    if cache is not None:
        used = cache.summary()
        print('CHIM validation units: %d reused, %d checked (frame and model checks, by SHA-256 of their inputs)'
              % (used['hits'], used['misses']), file=sys.stderr, flush=True)
    timer.done('CHIM validation: frames: %d frames; main process waited %.1fs for the workers, worked %.1fs on the '
               'frames in order' % (len(frames), waited, time.perf_counter() - timer.start - waited))
    timer.__exit__(None, None, None)
    forget()
    part_phase('whole-world checks')
    pids.sort()
    fails.check(pids == list(range(len(pids))) and len(pids) == settings['placements'],
                'placement ids are not 0..n-1 once each')
    fails.check(used_models == set(range(len(models))), 'models never placed: %d' % (len(models) - len(used_models)))
    fails.check(met_models == list(range(len(models))) and met_textures == list(range(len(textures))),
                'model and texture ids are not in the order the pack walk first meets them')
    fails.check(used_tex == set(range(len(textures))), 'textures never used: %d' % (len(textures) - len(used_tex)))
    if source is not None:
        from chim.cut import source_ref
        want = {r for i in sections.values() for r in source.fact(i)['refs']}
        all_refs = {source_ref(r) for r in all_refs}         # a cut placement's pieces count as its reference
        fails.check(all_refs == want, 'placements: %d missing, %d not in the source'
                    % (len(want - all_refs), len(all_refs - want)))
        tiles = sum(source.fact(i)['terrain_tiles'] for i in sections.values())
        fails.check(terrain_tiles == tiles, 'terrain: %d tiles checked, source has %d' % (terrain_tiles, tiles))
    world = {'settings': settings, 'files': files, 'sizes': sizes, 'textures': textures, 'models': models,
             'frames': frames, 'chunks': per_chunk, 'leaf_counts': leaf_counts, 'chunk_counts': chunk_counts,
             'visibility': StoredRecords(visibility), 'seam_samples': seam_samples,
             'variant_audit': V.variant_summary(variant_report)}
    part_phase(None)
    return fails, world


# --------------------------------------------------------------------------
# The measurements

def visibility_report(world, jobs=1):
    """validate.visibility_report with each frame's visibility read when its task is made (the tasks go to the
    workers in frame order, a window at a time): the same report."""
    model_faces = [len(F.read_brush_image(m['image'])[7]) // 20 for m in world['models']]
    chunks_of = collections.defaultdict(dict)          # frame file -> {cell: (faces, [(pid, model, flags)])}
    for c in world['chunks']:
        chunks_of[c['frame']][c['cell']] = (c['faces'], [(r['pid'], r['model'], r['flags']) for r in c['records']])
    shares, frame_shares, world_faces, entity_faces, sent, sent_over, depths = [], [], [], [], [], [], []
    pvl_sent, pvl_faces, pvl_over = [], [], []
    record_of = {r['pid']: (r['model'], r['flags']) for c in world['chunks'] for r in c['owned']}

    def tasks():
        for v in world['visibility']:
            by_cell = chunks_of[v['file']]
            pids = {q for seen_p in v.get('pvl', {}).values() for q in seen_p}
            models = {m for _, rs in by_cell.values() for _, m, _ in rs} | {record_of[q][0] for q in pids
                                                                          if q in record_of}
            yield ({'vis': v['vis'], 'ring': v['ring'], 'pvl': v.get('pvl', {}),
                    'depths': [V.tree_depth(nodes) for nodes, _ in v['trees'].values()]},
                   by_cell, {q: record_of[q] for q in pids if q in record_of}, {m: model_faces[m] for m in models})
    from build_parallel import ordered_map, stage_ceiling
    jobs = stage_ceiling(jobs)
    n = len(world['visibility'])
    found = (ordered_map(V._frame_visibility_rows, tasks(), min(jobs, n)) if jobs > 1 and n > 1
             else map(V._frame_visibility_rows, tasks()))
    for rows in found:
        shares += rows['shares']; frame_shares += rows['frame_shares']; world_faces += rows['world_faces']
        entity_faces += rows['entity_faces']; sent += rows['sent']; sent_over += rows['sent_over']
        pvl_sent += rows['pvl_sent']; pvl_faces += rows['pvl_faces']; pvl_over += rows['pvl_over']
        depths += rows['depths']
    import math
    import statistics
    grid_depth = max(math.ceil(math.log2(max(1, f['nx']))) + math.ceil(math.log2(max(1, f['ny'])))
                     for _, f, _ in world['frames'])
    totals = [w + e for w, e in zip(world_faces, entity_faces)]
    lc, cc = sorted(world['leaf_counts']), sorted(world['chunk_counts'])

    def pct(v, q):
        v = sorted(v)
        return v[min(len(v) - 1, int(q * (len(v) - 1)))] if v else 0
    return {
        'visible_share_of_ring': {'mean': round(statistics.mean(shares), 4), 'p50': round(pct(shares, .5), 4),
                                  'min': round(min(shares), 4)},
        'visible_share_of_frame': {'mean': round(statistics.mean(frame_shares), 4), 'max': round(max(frame_shares), 4)},
        'world_faces_per_view': {'p50': pct(world_faces, .5), 'max': max(world_faces)},
        'entity_faces_per_view': {'p50': pct(entity_faces, .5), 'max': max(entity_faces)},
        'world_face_share': round(sum(world_faces) / sum(totals), 4) if sum(totals) else None,
        'placements_sent_per_view': {'p50': pct(sent, .5), 'max': max(sent)},
        'placements_over_16_leaves': sum(1 for x in lc if x > F.MAX_ENT_LEAFS),
        'placements_over_16_leaves_sent_per_view': {'p50': pct(sent_over, .5), 'max': max(sent_over)},
        'leaves_per_placement': {'p50': pct(lc, .5), 'p95': pct(lc, .95), 'max': lc[-1] if lc else 0},
        'chunks_per_placement': {'p50': pct(cc, .5), 'p95': pct(cc, .95), 'max': cc[-1] if cc else 0},
        'chunk_bsp_depth': {'max': max(depths) if depths else 0, 'p50': pct(depths, .5)},
        'frame_grid_depth': grid_depth,
        'world_depth_max': grid_depth + (max(depths) if depths else 0),
        'placement_list': {
            'placements_per_view': {'p50': pct(pvl_sent, .5), 'max': max(pvl_sent) if pvl_sent else 0},
            'entity_faces_per_view': {'p50': pct(pvl_faces, .5), 'max': max(pvl_faces) if pvl_faces else 0},
            'over_16_leaves_per_view': {'p50': pct(pvl_over, .5), 'max': max(pvl_over) if pvl_over else 0},
            'placements_share_of_chunk_rows': round(sum(pvl_sent) / sum(sent), 4) if sum(sent) else None,
            'faces_share_of_chunk_rows': round(sum(pvl_faces) / sum(entity_faces), 4) if sum(entity_faces) else None}}


def measure(world, source=None, legacy_maps=None, legacy_regions=None, cost=None, cameras=(), jobs=1):
    """validate.measure on a world this module validated (its frames and visibility on disk, SOURCE a
    SourceManifest): the same measurements. A walk reads only its section's doors (kept with the section's facts)."""
    files = world['files']
    by_kind = collections.Counter()
    for f in files:
        by_kind[f['kind'].decode()] += f['bytes']
    by_kind['INDX'] += world['sizes'].get('world.cwi', 0)
    chunks = world['chunks']
    biggest = max(chunks, key=lambda c: c['render'] + c['collision'])
    big_model = max(world['models'], key=lambda m: m['bytes'], default=None)
    records = sum(len(c['records']) for c in chunks)
    res = {'bytes_total': sum(by_kind.values()), 'bytes_by_kind': dict(by_kind),
           'models': len(world['models']), 'textures': len(world['textures']), 'chunks': len(chunks),
           'placements': world['settings']['placements'], 'placement_records': records,
           'reach_copies': records - world['settings']['placements'],
           'largest_chunk': {'cell': list(biggest['cell']), 'render': biggest['render'],
                             'collision': biggest['collision']},
           'largest_model': ({'name': big_model['name'], 'bytes': big_model['bytes'], 'render': big_model['render']}
                             if big_model is not None else None),
           'model_bytes': {'render': sum(m['render'] for m in world['models']),
                           'collision': sum(m['bytes'] - m['render'] for m in world['models'])},
           'chunk_bytes': {'render': sum(c['render'] for c in chunks), 'collision': sum(c['collision'] for c in chunks)},
           'sectors': sum(1 for f in files if f['kind'] == b'SECT'),
           'largest_sector_bytes': max([f['bytes'] for f in files if f['kind'] == b'SECT'] or [0])}
    res['visibility'] = visibility_report(world, jobs)
    if cameras:
        res['cameras'] = V.camera_report(world, cameras)
    legacy_sizes = regions = None
    if legacy_maps and legacy_regions:
        from world_chunk_estimate import read_regions
        regions = read_regions(Path(legacy_regions).read_text(encoding='utf-8'))
        legacy_sizes = {n: (Path(legacy_maps) / (n + '.bsp')).stat().st_size for n in regions}
        res['legacy'] = {'regions': len(regions), 'bytes_total': sum(legacy_sizes.values()),
                         'ratio_legacy_over_chim': round(sum(legacy_sizes.values()) / res['bytes_total'], 2)}
    sections = source_sections(source, world['frames'])
    walks = {}
    model_tex, by_frame = None, None
    for k, (path, frame, _) in enumerate(world['frames']):
        i = sections.get(path)
        fact = None if i is None else source.fact(i)
        if fact is not None and not fact['empty'] and fact['doors']:
            if model_tex is None:
                model_tex = [F.read_texture_refs(F.read_brush_image(m['image'])[2]) for m in world['models']]
                by_frame = collections.defaultdict(dict)
                for c in world['chunks']:
                    by_frame[c['frame']][c['cell']] = c
            walks['%d,%d' % tuple(frame['cell'])] = V.walk_measure(
                world, {'doors': fact['doors']}, legacy_sizes if k == 0 else None, regions if k == 0 else None,
                cost=cost, frame_index=k, model_tex=model_tex, by_cell=by_frame[path])
    if walks:
        res['walk'] = next(iter(walks.values()))       # the first frame's (pack order)
        if len(walks) > 1:
            res['walks'] = walks
    return res


def report_world(out, source=None, palette=None, legacy_maps=None, legacy_regions=None, cost=None, cameras=(),
                 jobs=1, cross_checks='pool'):
    """validate.report_world with one frame at a time in this process: (report, world, replays), the same report.
    The world's frames and visibility stay on the stage's scratch folder until release(world)."""
    fails, world = validate(out, source, palette, jobs, cross_checks)
    report = {'ok': not fails, 'failures': fails[:200], 'failure_count': len(fails),
              'source_checked': source is not None, 'variant_audit': world.get('variant_audit')}
    replays = {}
    if not fails:
        report['measured'] = measure(world, source, legacy_maps, legacy_regions, cost, list(cameras), jobs=jobs)
        replays = report['measured'].get('walk', {}).pop('_replay', {})
    else:
        release(world)
    return report, (world if not fails else None), replays
