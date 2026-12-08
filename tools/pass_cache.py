# SPDX-License-Identifier: GPL-3.0-only
"""Content-addressed results of the image step's per-map passes (development builds).

A per-map pass (BSP optimizer, hidden-surface cull) turns one map's bytes into
new bytes and a receipt row, and nothing else: its result depends only on the
input bytes, the pass options and the pass's own source code. A development
build that changed a few maps therefore need not run the pass again on the
others. The key is

    SHA-256(pass name, pass options, SHA-256 of the pass's repository sources
            (its module and every repository module and data file it reads,
            transitively, build_cache.SourceIndex), input map SHA-256)

and the value is the receipt row plus the output bytes when they differ from
the input. A stored output is checked against its recorded SHA-256 when it is
read; a damaged entry is ignored and the pass runs. Entries are written
atomically, so builds can share the folder.

The builder sets AMIWIND_PASS_CACHE to WORKSPACE/cache/image-passes for
development (-devN) builds, and for release candidates and finals only with
--allow-release-reuse (project decision 9 October 2026: the from-scratch reference
build runs separately on the same commit and its payload is compared file by file
before the release), so a release build that failed late in the image step resumes from
the maps it had finished (BUILD-IMAGE-NO-RESUME-33); otherwise they run every pass on
every map. Every pass
receipt records the run's hits and misses (`pass_cache`). Without the variable,
or with it set to "off", nothing is read or written. Outputs are byte-identical
with and without the cache (tests/test_pass_cache.py, tests/test_release_pass_rules.py;
BUILD-IMAGE-NOT-INCREMENTAL-33).
"""
import hashlib
import json
import os
from pathlib import Path

ENV = 'AMIWIND_PASS_CACHE'
FORMAT = 'AmiWind image pass cache 1'
ROOT = Path(__file__).resolve().parents[1]


def folder():
    """The cache folder, or None when the cache is off."""
    value = os.environ.get(ENV, '')
    if not value or value.lower() == 'off':
        return None
    return Path(value)


def setting(version, workspace, allow_release_reuse=False, release_reuse=None):
    """The builder's value for ENV: the workspace cache for development (-devN)
    versions; for release candidates and finals only with --allow-release-reuse (maintainer
    decision 9 October 2026: the same rule as the world terrain and media caches, the
    from-scratch reference build runs separately on the same commit and its payload is
    compared file by file before the release; every pass records its hits and misses in
    its receipt), otherwise "off" (every pass on every map)."""
    import re
    allow_release_reuse = allow_release_reuse or bool(release_reuse)  # the older keyword name
    if re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-dev[0-9]+', version) or allow_release_reuse:
        return str(Path(workspace).resolve() / 'cache' / 'image-passes')
    return 'off'


_DIGESTS = {}
# Key form of the pass and unit caches (BUILD-PASS-KEY-OVERBROAD-36). 2: a module's import-time code counts only
# default values that run code on import (build_cache TOP_FORMATS, as the stage keys since
# BUILD-KEY-FUNCTION-DEFAULTS-TOP-36), so a new function in a shared module (build_parallel.create_run, round 4)
# no longer rekeys every pass that imports the module; and this module, the cache's own key and storage code, is
# left out of its keys (PASS_KEY_NEUTRAL): its results never depend on how they are keyed or stored (FORMAT
# names a change of meaning). Form 1 (every function's defaults, this module counted) is what the keys were
# before: a miss is looked up under it once and the hit recorded under the new key (PassCache.load), so the
# change costs no pass a rerun.
PASS_KEY_FORM = 2
# The per-mesh measured tables leave the keys too (BUILD-KEY-MESH-TABLE-WHOLE-54: one new standing-room row re-keyed
# all 935 room units): each entry records the decisions of the meshes it read (mesh_tables.rows, field mesh_rows) and
# is taken only while they are unchanged; mesh_tables.py is that record's own code.
PASS_KEY_NEUTRAL = frozenset({'tools/pass_cache.py', 'tools/mesh_tables.py',
                              'config/collision-standing-room.json', 'config/collision-hull-surface.json'})


def source_digest(*scripts, form=PASS_KEY_FORM, **older):
    """SHA-256 of the repository sources the given pass modules read, transitively
    (computed once per process: the repository index hashes every source file). A script given as
    (path, function) counts only the code that function reaches: the pass's per-map worker.
    FORM: the key form (PASS_KEY_FORM; 1 = the keys written before BUILD-PASS-KEY-OVERBROAD-36).
    OLDER: the index options of an older key form (build_cache.OLDER_UNIT_KEY_FORMS), e.g. content_keyed=False: the
    content-keyed readers counted as their code, the keys written before BUILD-UNIT-KEYS-REACH-64."""
    key = (form, tuple(sorted(older.items()))) + tuple(
        (str(Path(script[0]).resolve()), script[1]) if isinstance(script, tuple) else str(Path(script).resolve())
        for script in scripts)
    if key not in _DIGESTS:
        _DIGESTS[key] = _source_digest(scripts, form, older)
    return _DIGESTS[key]


def previous_digests(*scripts):
    """The source digests the same scripts had in older key forms (empty when they equal the current one), each form
    of build_cache.OLDER_UNIT_KEY_FORMS in its order, worked out on this checkout: a unit stored under one is found
    while every file its reach then keyed is what it was, and stored again under the current key. The list lives in
    build_cache, which counts in no key, so a new form re-keys no stage that reaches this module."""
    from build_cache import OLDER_UNIT_KEY_FORMS
    current = source_digest(*scripts)
    older = []
    for options in OLDER_UNIT_KEY_FORMS:
        value = source_digest(*scripts, **options)
        if value != current and value not in older:
            older.append(value)
    return tuple(older)


def _source_digest(scripts, form=PASS_KEY_FORM, older=None):
    from build_cache import SourceIndex
    older = dict(older or {})
    index = SourceIndex(ROOT, top_format=form, **older)
    exclude = PASS_KEY_NEUTRAL if form >= 2 else ()
    parts = []
    for script in scripts:
        if isinstance(script, tuple):
            # (module path, worker function): only the code that function reaches (build_cache entry_digest),
            # so an edit elsewhere in the tool keeps every recorded result
            path, function = script
            value, _, uncertain = index.entry_digest(Path(path).resolve(), function, exclude)
            parts.append([str(Path(path).name), function, value, uncertain])
            continue
        value, _, uncertain = index.digest(Path(script).resolve(), exclude)
        parts.append([str(Path(script).name), value, uncertain])
    if form == PASS_KEY_FORM and not older:
        from build_cache import STAGE_TOP_FORMAT
        stage = SourceIndex(ROOT, top_format=STAGE_TOP_FORMAT)
        stage._files = index.files            # the same checkout: its file hashes once
        _COVERED[tuple(scripts)] = _covered_lines(stage, scripts, exclude)
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


# What a cache's key covers, as stage trace lines (BUILD-KEY-UNIT-RESTORED-CODE-52): a stage that takes a result from
# a cache has used the code that result comes from, though none of it ran. chim-room-batches restored its residents
# from the resident unit cache, so its narrowed key (the code its trace saw run) left out the table code they were
# baked with; it was reused after that code changed and installed actor models of the old tables (dev1-try11). On
# its first hit in a process a cache appends these lines to the stage's trace: '@path<TAB>unit' for each function its
# key reaches, '=path' for a file it keys whole (a data file, or every file when the reach is uncertain).
# The lines are the stage key's view of that code (form 3, build_cache.SourceIndex.keyed_coverage: what a stage key
# counts for code it hands to a cache key), not the cache key's own form 2: form 2 counts every class body as
# import-time code, so its reach named functions no stage key counts, and the trace check refused every record of a
# stage that had a hit (BUILD-STAGE-READS-UNFINGERPRINTED-48: chim, area, both room stages and character). The cache
# key itself stays in form 2: it may count more than the stage key, never less.
_COVERED = {}
_NOTED = set()


def _covered_lines(index, scripts, exclude=()):
    """The trace lines of SCRIPTS (paths, or (path, function)) as INDEX (stage form) keys them in a stage key."""
    root = index.root.resolve()
    keyed = []
    for script in scripts:
        path, function = script if isinstance(script, tuple) else (script, None)
        try:
            keyed.append((Path(path).resolve().relative_to(root).as_posix(), function))
        except ValueError:     # code outside the checkout: no reach to name, so every file counts
            return sorted('=' + path for path in index.files if path not in exclude)
    python, data, uncertain, _, units = index.keyed_coverage(keyed)
    if uncertain:
        return sorted('=' + path for path in index.files if path not in exclude)
    lines = []
    for path in sorted(python | data):
        if path in exclude:
            continue
        reached = units.get(path)
        if path.endswith('.py') and path not in data and reached:
            lines += ['@%s\t%s' % (path, unit) for unit in sorted(reached) if not unit.startswith('<')]
            lines.append('@%s\t<module>' % path)
        else:
            lines.append('=' + path)
    return sorted(set(lines))


def covered_lines(*scripts):
    """The trace lines of what the cache of these scripts keys (computed with its digest)."""
    if tuple(scripts) not in _COVERED:
        _DIGESTS.pop((PASS_KEY_FORM, ()) + tuple((str(Path(s[0]).resolve()), s[1]) if isinstance(s, tuple)
                                                 else str(Path(s).resolve()) for s in scripts), None)
        source_digest(*scripts)
    return _COVERED.get(tuple(scripts), [])


def note_covered(lines):
    """Append a cache's covered lines to this process's stage trace once (nothing outside a traced stage)."""
    from build_profile import TRACE_ENV
    path = os.environ.get(TRACE_ENV, '')
    key = hashlib.sha256('\n'.join(lines).encode()).hexdigest()
    if not lines or not os.path.isabs(path) or key in _NOTED:
        return
    _NOTED.add(key)
    try:
        handle = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(handle, ''.join(line + '\n' for line in lines).encode('utf-8', 'surrogateescape'))
        finally:
            os.close(handle)
    except OSError:
        pass


# Measured-table recorders of this process's misses, by (cache folder, name, key), until their store; and the rows of
# the entry a lookup just found (a re-store under another key keeps them). Module state, not the cache's: the cache
# object is pickled into pool workers.
_RECORDING = {}
_LOADED_ROWS = {}


class PassCache:
    """One pass's view of the cache; picklable, so pool workers get it in their task."""

    def __init__(self, name, options, sources, root=None, tally=None, previous=(), covered=(), previous_options=()):
        self.name = name
        self.options = options
        self.sources = sources
        # Options of older key forms (unit_store.keyed_environment: the settings before unread ones left the key):
        # looked up on a miss with every sources digest, never written.
        self.previous_options = tuple(previous_options)
        # the trace lines of the code its key covers, written into the stage's trace on a hit (covered_lines)
        self.covered = tuple(covered)
        # Source digests of older key forms (previous_digests): looked up on a miss, never written.
        self.previous = tuple(previous)
        self.root = None if root is None else str(root)
        # Hit and miss counts across pool workers: one character per lookup, appended to a
        # per-process file in a folder of this pass run (summary() sums and removes it).
        self.tally = None if tally is None else str(tally)

    @classmethod
    def open(cls, name, options, *scripts):
        """None when the cache is off; otherwise the pass's cache (sources hashed once, here)."""
        root = folder()
        if root is None:
            return None
        tally = None
        try:
            (Path(root) / '.tally').mkdir(parents=True, exist_ok=True)
            import tempfile
            tally = tempfile.mkdtemp(prefix=name + '-', dir=Path(root) / '.tally')
        except OSError:
            pass
        return cls(name, options, source_digest(*scripts), root, tally, previous_digests(*scripts),
                   covered=covered_lines(*scripts))

    def _count(self, hit):
        if self.tally is None:
            return
        try:
            with open(Path(self.tally) / f'{os.getpid()}.txt', 'a', encoding='utf-8', newline='\n') as stream:
                stream.write('h' if hit else 'm')
        except OSError:
            pass

    def summary(self):
        """{'sources_sha256', 'hits', 'misses'} of this pass run (for its receipt); removes the tally."""
        hits = misses = 0
        if self.tally is not None:
            folder = Path(self.tally)
            for part in sorted(folder.glob('*.txt')) if folder.is_dir() else []:
                try:
                    text = part.read_text(encoding='ascii')
                except OSError:
                    continue
                hits += text.count('h'); misses += text.count('m')
            import shutil
            shutil.rmtree(folder, ignore_errors=True)
        return {'sources_sha256': self.sources, 'hits': hits, 'misses': misses}

    def key(self, input_sha256, sources=None, options=None):
        sources = self.sources if sources is None else sources
        options = self.options if options is None else options
        return hashlib.sha256(json.dumps([FORMAT, self.name, options, sources, input_sha256],
                                         sort_keys=True).encode()).hexdigest()

    def _paths(self, input_sha256, root=None, sources=None, options=None):
        key = self.key(input_sha256, sources, options)
        base = Path(root or self.root) / self.name / key[:2]
        return base / (key + '.json'), base / (key + '.bin')

    def load(self, input_sha256):
        """(row, output bytes or None) recorded for this input, or None. A miss is looked up in the
        --reuse-from workspace's cache (file_cache.fallback_root, read-only) and pooled here on a hit
        (BUILD-CACHE-PER-WORKSPACE-33)."""
        import mesh_tables
        found = self._load(input_sha256)
        for sources in self.previous if found is None else ():
            # the same result recorded under an older key form (BUILD-PASS-KEY-OVERBROAD-36): verified like any
            # entry, then recorded under the current key (an older form counted the measured tables whole)
            found = self._load(input_sha256, sources=sources)
            if found is not None:
                self.store(input_sha256, found[0], found[1], mesh_rows=mesh_tables.whole_rows())
                break
        for options in getattr(self, 'previous_options', ()) if found is None else ():
            # the same unit stored while a setting its code never reads was still in the key
            # (BUILD-UNIT-KEYS-REACH-64); verified like any entry, then recorded under the current key
            for sources in (self.sources,) + tuple(self.previous):
                found = self._load(input_sha256, sources=sources, options=options)
                if found is not None:
                    self.store(input_sha256, found[0], found[1], mesh_rows=_LOADED_ROWS.get(self._slot(input_sha256)))
                    break
            if found is not None:
                break
        if found is None:
            from file_cache import fallback_root
            other = fallback_root(self.root)
            if other is not None:
                found = self._load(input_sha256, other)
                if found is not None:
                    self.store(input_sha256, found[0], found[1], mesh_rows=_LOADED_ROWS.get(self._slot(input_sha256)))
        if found is None:
            # a miss: the measured-table rows the result now built reads go into its entry (store)
            slot = self._slot(input_sha256)
            if slot not in _RECORDING:
                _RECORDING[slot] = mesh_tables.begin()
        _LOADED_ROWS.pop(self._slot(input_sha256), None)
        self._count(found is not None)
        if found is not None and getattr(self, 'covered', ()):
            note_covered(self.covered)          # BUILD-KEY-UNIT-RESTORED-CODE-52
        import cache_provenance
        cache_provenance.reused(self.root, self.name, self.key(input_sha256), found is not None)
        return found

    def _load(self, input_sha256, root=None, sources=None, options=None):
        meta_path, blob_path = self._paths(input_sha256, root, sources, options)
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            if meta.get('format') != FORMAT or meta.get('input_sha256') != input_sha256:
                return None
            output = None
            if meta.get('output_sha256') is not None:
                output = blob_path.read_bytes()
                if hashlib.sha256(output).hexdigest() != meta['output_sha256']:
                    return None
            import cache_provenance
            cache_provenance.verify_pass(meta, output)
            import mesh_tables
            if not mesh_tables.matches(meta.get('mesh_rows')):
                return None                 # a measured-table decision it read changed (BUILD-KEY-MESH-TABLE-WHOLE-54)
            mesh_tables.note_record(meta.get('mesh_rows'))
            _LOADED_ROWS[self._slot(input_sha256)] = meta.get('mesh_rows')
            return meta['row'], output
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _slot(self, input_sha256):
        return (str(self.root), self.name, self.key(input_sha256))

    def store(self, input_sha256, row, output=None, mesh_rows=None):
        """Record a result (output None: the pass left the map unchanged). Never fails a build. MESH_ROWS: the
        measured-table decisions it read (mesh_tables.rows); by default those its miss recorded, or, stored without
        a lookup first, the tables whole."""
        import mesh_tables
        used = _RECORDING.pop(self._slot(input_sha256), None)
        if mesh_rows is None:
            if used is not None:
                mesh_tables.end(used)
                mesh_rows = mesh_tables.rows(used)
            else:
                mesh_rows = mesh_tables.whole_rows()
        elif used is not None:
            mesh_tables.end(used)
        meta_path, blob_path = self._paths(input_sha256)
        try:
            meta_path.parent.mkdir(parents=True, exist_ok=True)
            suffix = f'.{os.getpid()}.tmp'
            if output is not None:
                partial = blob_path.with_name(blob_path.name + suffix)
                partial.write_bytes(output)
                os.replace(partial, blob_path)
            meta = {'format': FORMAT, 'pass': self.name, 'input_sha256': input_sha256,
                    'output_sha256': None if output is None else hashlib.sha256(output).hexdigest(),
                    'row': row}
            if mesh_rows:
                meta['mesh_rows'] = mesh_rows
            import cache_provenance
            cache_provenance.attach_pass(meta, output, 'image-passes/' + self.name, self.key(input_sha256), self.options, self.sources, self)
            partial = meta_path.with_name(meta_path.name + suffix)
            # Key order kept: rows go into receipts exactly as the pass made them.
            partial.write_text(json.dumps(meta) + '\n', encoding='utf-8', newline='\n')
            os.replace(partial, meta_path)
        except (OSError, TypeError, ValueError):
            pass


def environment(*scripts):
    """The AMIWIND_* settings the given modules' code can read, with their values
    (build_cache.stage_environment: worker counts and bookkeeping never count), less
    the run's own scratch folder: a unit's result never depends on where scratch is."""
    from build_cache import SourceIndex, stage_environment
    from build_scratch import ENV as SCRATCH_ENV
    index = SourceIndex(ROOT)
    result = {}
    for script in scripts:
        result.update(stage_environment(Path(script).resolve(), index))
    result.pop(SCRATCH_ENV, None)
    return result


def input_digest(value):
    """SHA-256 of a JSON value (a unit's inputs: content hashes, its record, its options)."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class UnitCache(PassCache):
    """Content-addressed results of a stage's independent work units (BUILD-IMAGE-NO-RESUME-33).

    A unit is one item of a stage's worker pool that writes a folder of files and returns a
    JSON row (a world region overlay, say). A stage that failed late, or runs again after a
    small change, takes every finished unit whose inputs are unchanged from here and runs only
    the rest. The key is the PassCache key (unit name, options, the modules' sources) plus the
    AMIWIND_* settings those modules read (environment()) and the unit's input digest. Files
    are stored once by SHA-256 and checked when read; a damaged or missing file is a miss.
    Same folder and on/off rule as the per-map passes (AMIWIND_PASS_CACHE)."""

    @classmethod
    def open(cls, name, options, *scripts):
        root = folder()
        if root is None:
            return None
        import unit_store
        keyed, older = unit_store.keyed_environment(environment(*scripts), [(script, None) for script in scripts])
        return cls(name, dict(options, environment=keyed), source_digest(*scripts), root,
                   previous=previous_digests(*scripts), covered=covered_lines(*scripts),
                   previous_options=[dict(options, environment=value) for value in older])

    def _blob(self, sha256):
        return Path(self.root) / self.name / 'files' / sha256[:2] / (sha256 + '.bin')

    def load_unit(self, inputs):
        """(row, {relative path: bytes}) recorded for these inputs, or None."""
        found = self.load(input_digest(inputs))
        if found is None or not isinstance(found[0], dict) or 'files' not in found[0]:
            return None
        files = {}
        try:
            for relative, sha256 in found[0]['files'].items():
                data = self._blob(sha256).read_bytes()
                if hashlib.sha256(data).hexdigest() != sha256:
                    return None
                files[relative] = data
        except (OSError, AttributeError, TypeError):
            return None
        return found[0]['row'], files

    def store_unit(self, inputs, row, directory):
        """Record a finished unit: its row and every file under DIRECTORY. Never fails a build."""
        try:
            directory = Path(directory)
            files = {path.relative_to(directory).as_posix(): path.read_bytes()
                     for path in sorted(p for p in directory.rglob('*') if p.is_file())}
        except OSError:
            return
        self.store_files(inputs, row, files)

    def store_files(self, inputs, row, contents):
        """Record a finished unit: its row and CONTENTS {relative name: bytes}, for a unit whose worker returns
        its files instead of writing them (load_unit gives the same {name: bytes} back). Never fails a build."""
        try:
            files = {}
            for relative, data in sorted(contents.items()):
                sha256 = hashlib.sha256(data).hexdigest()
                blob = self._blob(sha256)
                if not blob.is_file():
                    blob.parent.mkdir(parents=True, exist_ok=True)
                    partial = blob.with_name(f'{blob.name}.{os.getpid()}.tmp')
                    partial.write_bytes(data)
                    os.replace(partial, blob)
                files[relative] = sha256
            import cache_provenance
            cache_provenance.name_unit(self, input_digest(inputs), lambda: unit_label(inputs) or None, lambda: sorted(inputs.items()) if isinstance(inputs, dict) else [('inputs', inputs)])
            self.store(input_digest(inputs), {'row': row, 'files': files, 'label': unit_label(inputs)})
        except (OSError, TypeError, ValueError):
            pass

    def restore_unit(self, inputs, directory):
        """Write a recorded unit's files into the empty or new DIRECTORY and return its row;
        None (nothing written) when the cache has no complete record for these inputs."""
        if forced(self.name, unit_label(inputs)):
            return None  # --rebuild-unit: built again (and stored again)
        found = self.load_unit(inputs)
        if found is None:
            return None
        row, files = found
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if any(directory.iterdir()):
            raise ValueError('Unit folder is not empty: ' + str(directory))
        for relative, data in files.items():
            target = directory / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return row


def game_data_digest(layers=True):
    """The game data identity of this build: SHA-256 over the (file, SHA-256) pairs of the build's input lock
    (AMIWIND_INPUTS_LOCK, every game input file), or None without a lock (then units read from game data are
    not cached: their inputs would be unknown).

    The lock lists the expansion files whether or not the build selects them, so the identity alone does not change
    with the selection (BUILD-UNIT-KEYS-LAYER-BLIND-66). With expansion layers selected, the selected masters in load
    order and the form of the content-keyed readers (build_cache.CONTENT_KEYED_READERS: what the merged master and the
    layered archives are for those files) are part of it too; with the base game alone it is the lock digest as it
    always was, so base-game keys do not move. LAYERS False: the lock digest alone, for a unit cache whose inputs
    hold their own view of what the layers change (tools/layer_view.py identity)."""
    base = _lock_digest()
    if base is None or not layers:
        return base
    from mwad.masters import selected_masters
    masters = selected_masters()
    if len(masters) == 1:
        return base
    from build_cache import CONTENT_KEYED_READERS
    return input_digest([base, {'masters': list(masters), 'readers': sorted(CONTENT_KEYED_READERS.values())}])


def _lock_digest():
    from known_inputs import LOCK_ENV, LOCK_SCHEMA
    path = os.environ.get(LOCK_ENV)
    if not path:
        return None
    try:
        record = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if record.get('schema') != LOCK_SCHEMA or not record.get('files'):
        return None
    pairs = sorted((key, (row or {}).get('sha256')) for key, row in record['files'].items())
    if any(value is None for _, value in pairs):
        return None
    return input_digest(pairs)


_TOOLS = {}


def tool_digest(*paths):
    """SHA-256 of external programs (map compilers) by content, once per process."""
    key = tuple(str(Path(p).resolve()) for p in paths)
    if key not in _TOOLS:
        from build_cache import sha256_file
        _TOOLS[key] = input_digest([sha256_file(p) for p in key])
    return _TOOLS[key]


def json_exact(value):
    """True when VALUE survives a JSON round trip unchanged (so a cached row equals the computed one)."""
    try:
        return json.loads(json.dumps(value)) == value
    except (TypeError, ValueError):
        return False


REBUILD_ENV = 'AMIWIND_REBUILD_UNITS'


def unit_label(inputs):
    """A unit's readable name: its record's map/name (a room, a region), for listings and --rebuild-unit."""
    entry = inputs.get('entry') if isinstance(inputs, dict) else None
    if isinstance(entry, dict):
        return str(entry.get('map') or entry.get('name') or '')
    return ''


def forced(unit, label):
    """True when --rebuild-unit (AMIWIND_REBUILD_UNITS="unit:label,...", "unit:*" for every one) names it."""
    wanted = [item.split(':', 1) for item in os.environ.get(REBUILD_ENV, '').split(',') if ':' in item]
    return any(name == unit and value in (label, '*') for name, value in wanted)


def list_units(root, unit=None):
    """[(unit, label, key, files, bytes)] of the stage units stored in a cache folder."""
    rows = []
    for meta in sorted(Path(root).glob('*/??/*.json')):
        if unit and meta.parent.parent.name != unit:
            continue
        try:
            record = json.loads(meta.read_text(encoding='utf-8'))
            files = record['row']['files']
        except (OSError, ValueError, KeyError, TypeError):
            continue
        size = sum((Path(root) / meta.parent.parent.name / 'files' / h[:2] / (h + '.bin')).stat().st_size
                   for h in files.values() if (Path(root) / meta.parent.parent.name / 'files' / h[:2] / (h + '.bin')).is_file())
        rows.append((meta.parent.parent.name, record['row'].get('label', ''), meta.stem, len(files), size))
    return rows


def main(argv=None):
    """python tools/pass_cache.py list FOLDER [UNIT]: the stage units stored in a cache folder."""
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in (2, 3) or args[0] != 'list':
        print('Usage: pass_cache.py list FOLDER [UNIT]', file=sys.stderr)
        return 2
    for name, label, key, files, size in list_units(args[1], args[2] if len(args) == 3 else None):
        print(f'{name:<22} {label:<24} {key[:16]}  {files:>4} files {size:>12,} B')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
