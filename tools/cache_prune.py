#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Prune the build cache to what the kept build runs use (docs/BUILD_CACHE.md "Pruning the cache to the kept runs").

The caches under WORKSPACE/cache are keyed by content and only grow: every build adds entries and nothing removes the
old ones (BUILD-CACHE-NO-RETENTION-55). This tool keeps exactly the entries the kept build runs use and lists the rest:

  kept runs     every run folder under WORKSPACE/build (--keep-runs names a smaller set);
  named runs    the kept runs and, for every stage a kept run carries, the run where that stage last really ran (its
                stage record in profile/manifests-ran/): a reused stage's outputs came from the units that run used;
  kept          an entry of a unit cache whose every read is recorded in its use log (.provenance/reuse.jsonl) is kept
                when a named run used it or wrote it, or when it was used or written within --grace-days (default 2:
                work that is not a build run of this workspace, such as a check or a sandbox elsewhere); an entry
                written while a named run ran whose writer is not recorded cannot be attributed: it is kept, and counted;
  dropped       every other entry of such a cache, with its sidecar files; the shared files of a unit cache that no
                kept entry names; the pool's reuse keys (of the namespaces whose reads are recorded) of no named run; the
                pool's objects that no kept reuse key names and nothing else links (one link: the pool's own); pool
                temporaries older than a day;
  kept whole    a cache or sub-cache whose use is not recorded per entry (no use log, the frame heap results, the stair
                walk records, the partition cache, the NPC gallery, the reuse keys read without a use line), and the
                files at the top of the cache folder: never listed, counted with their bytes.
Run folders are never touched, so every stage a kept run can hand to a later build stays as it is.

The decisions are tools/build_gc.py's unit cache ageing (age_cache, named_runs), with every run folder kept and a short
grace; this tool adds the list, its checked apply and the verify.

  dry run (default)  prints per cache the entries kept and dropped and their bytes (a hard-linked file counts as freed
                     only when every one of its links goes), writes the list (--list FILE: gzip text, one header line,
                     then one path per line, relative to the cache folder) and its summary FILE.summary.json, then
                     verifies the list (below);
  --apply LIST       CLOSED in this release (APPLY_CLOSED): refused before anything is read or changed (exit 2, nothing
                     removed or moved), with or without --move-to DIR, and so is a call of apply() or of the removal
                     and move it used (_take_out) from another tool. A review found both unsafe: a path was removed by
                     its path after its last look, and a move replaced a file already at its target and then removed
                     the path. The dry run and the verify are unchanged;
  --verify LIST      proves that no entry a named run used is on the list (nor a shared file or pool object such an
                     entry names, nor, in a sample, an entry a named run wrote) and that every one of them resolves on
                     disk; the same for the newest kept run's chain (its simulated reuse: the units its stages would
                     read again if they ran). Exit 1 on any conflict.

    cache_prune.py [WORKSPACE] [--keep-runs RUN ...] [--grace-days N] [--jobs N] [--list FILE]
    cache_prune.py [WORKSPACE] --apply LIST [--max-age-minutes N] [--move-to DIR] [--jobs N]     (refused: closed)
    cache_prune.py --verify LIST [--jobs N]
WORKSPACE defaults to the builder's (out/ beside tools/). Exit 0 done, 1 the verify found a conflict, 2 refused.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat as stat_module
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_gc  # noqa: E402

SCHEMA = 'amiwind-cache-prune-v1'
GRACE_DAYS = 2
MAX_AGE_MINUTES = 240
ROOT = Path(__file__).resolve().parents[1]
POOL_NAME = Path(build_gc.POOL).name            # asset-pool-v1
# A CHIM unit cache (chim.units.UnitCache: SUB/XX/KEY.pickle, one use line per read) keeps its frame heap results
# (chim/heap.py) whole: they are read without a use line. The CHIM world's cache and the expansion modules' caches.
UNIT_WHOLE = frozenset({'heap'})
UNATTRIBUTED = 'written while a named run ran, writer not recorded'
DROPPED_WHY = frozenset({'expired', 'blob expired', 'part without its entry'})     # build_gc._walk_shard's labels
WRITER_SAMPLE = 2000          # dropped entries whose writer the verify reads back
MISSING_KEPT = 100000         # referenced keys that do not resolve, kept by name in the summary (the verify's baseline)
KEY_CHUNK = 20000             # referenced keys per resolution task
HEX = frozenset('0123456789abcdef')
# The apply is closed in this release (CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77): its removal and its move were found
# unsafe, so apply() and _take_out refuse before anything is read or changed. The dry run and the verify are unchanged.
APPLY_CLOSED = ('the apply is closed in this release: its removal and its move were found unsafe (a path removed by '
                'its path after its last look; a move that replaced a file already at its target, then removed the '
                'path); nothing was read, removed or moved. The dry run and --verify are unchanged')


class Closed(Exception):
    """A removal or move of the apply, called while the apply is closed (APPLY_CLOSED)."""


def is_key(text):
    return len(text) == 64 and set(text) <= HEX


def stamp(seconds=None):
    lt = time.localtime(seconds)
    offset = lt.tm_gmtoff or 0
    sign = '+' if offset >= 0 else '-'
    return '%s %s%02d%02d / %s UTC' % (time.strftime('%Y-%m-%d %H:%M', lt), sign, abs(offset) // 3600,
                                       abs(offset) % 3600 // 60, time.strftime('%Y-%m-%d %H:%M', time.gmtime(seconds)))


def human(value):
    return build_gc.human(value)


def default_jobs(jobs):
    if jobs:
        return jobs
    from build_jobs import resolve_jobs
    return resolve_jobs(None)


# --------------------------------------------------------------------------
# What is kept, and which caches can be told


def run_folders(build_dir):
    """The run folder names under BUILD_DIR. A folder whose name starts with a dot is the builder's own bookkeeping
    (.startup: the start-up watch's records of each run), not a run: as a kept run without a start time it would have
    made every entry of unknown writer look like one of its own."""
    build_dir = Path(build_dir)
    return sorted(p.name for p in build_dir.iterdir() if p.is_dir() and not p.name.startswith('.')) \
        if build_dir.is_dir() else []


def kept_runs(build_dir, keep=None):
    """(kept run names, every run folder name now) under BUILD_DIR; KEEP names a smaller set (names or paths)."""
    build_dir = Path(build_dir)
    present = run_folders(build_dir)
    if not keep:
        return present, present
    names = set()
    for item in keep:
        name = Path(str(item)).name
        if name not in present:
            raise ValueError(f'--keep-runs {item}: no run folder {name} under {build_dir}')
        names.add(name)
    return sorted(names), present


def newest_run(build_dir, names):
    """The kept run that started last among the passed ones (else among all), or None."""
    best = None
    for passed_only in (True, False):
        for name in names:
            state = build_gc.run_state(Path(build_dir) / name)
            if passed_only and state.get('status') != 'passed':
                continue
            start = build_gc._epoch(state.get('build_started_at'))
            if start is not None and (best is None or start > best[0]):
                best = (start, name)
        if best:
            return best[1]
    return None


def _unit_cache_form(cache, shards_per_sub=3):
    """True when CACHE holds a CHIM unit cache: SUB/XX/KEY.pickle (a few shards of each sub-cache are looked at)."""
    try:
        subs = sorted(p for p in Path(cache).iterdir() if p.is_dir() and p.name != '.provenance')
    except OSError:
        return False
    for sub in subs:
        try:
            shards = sorted(p for p in sub.iterdir() if p.is_dir() and len(p.name) == 2)[:shards_per_sub]
        except OSError:
            continue
        for shard in shards:
            try:
                with os.scandir(shard) as found:
                    if any(entry.name.endswith('.pickle') for entry in found):
                        return True
            except OSError:
                continue
    return False


def caches(cache_dir):
    """(aged, whole): AGED = [(folder, layout, sub-caches kept whole, use log)] of the caches whose every read is
    recorded; WHOLE = [(path, why)] for everything else in CACHE_DIR, which is kept whole (the pool is handled apart)."""
    aged, whole = [], []
    for path in sorted(Path(cache_dir).iterdir()) if Path(cache_dir).is_dir() else []:
        if path.name == POOL_NAME and path.is_dir():
            continue
        if not path.is_dir():
            whole.append((path, 'a record beside the caches, not a cache entry'))
            continue
        log = path.joinpath(*build_gc.USE_LOG)
        if path.name in build_gc.AGED_CACHES:
            layout, subs = build_gc.AGED_CACHES[path.name]
        elif log.is_file() and _unit_cache_form(path):
            layout, subs = 'pickle', UNIT_WHOLE
        elif log.is_file():
            whole.append((path, 'its entries are not in a form this tool reads per entry'))
            continue
        else:
            whole.append((path, 'it has no use log: its use cannot be told'))
            continue
        if not log.is_file():
            whole.append((path, 'it has no use log: its use cannot be told'))
            continue
        aged.append((path, layout, subs, log))
    return aged, whole


def _whole_bytes(path):
    """(files, bytes alone, [(path, inode, size, nlink)] of hard-linked files) of a folder or file kept whole."""
    files = build_gc.Inodes().walk(path)
    return len(files), sum(f[2] for f in files if f[3] == 1), [f for f in files if f[3] > 1]


# --------------------------------------------------------------------------
# The storage pool: reuse key names and objects, on worker processes

_NAMES = {}      # shared with the forked workers: 'skip' (key paths not read), 'names' (objects kept keys name)


def _key_dirs(keys):
    """The folders under POOL/keys a worker each walks: NAMESPACE/XX, or NAMESPACE/KIND for the nested ones."""
    tasks = []
    for namespace in sorted(p for p in Path(keys).iterdir() if p.is_dir()) if Path(keys).is_dir() else []:
        tasks += [(str(p),) for p in sorted(namespace.iterdir()) if p.is_dir()]
    return tasks


def _names_under(folder):
    """The pool objects the reuse keys under FOLDER name (less the keys in _NAMES['skip'])."""
    skip = _NAMES.get('skip') or ()
    names = set()
    for here, _, files in os.walk(folder):
        for name in files:
            if name.endswith('.json') and not name.endswith('.meta.json') and '.tmp' not in name:
                path = os.path.normpath(os.path.join(here, name))
                if path not in skip:
                    names |= build_gc._key_names(build_gc.load_json(path, {}))
    return names


def pool_names(pool, skip=(), jobs=1, out=print):
    """Every object a reuse key of POOL names (a key's sha256, and the objects a CHIMport cell key lists), less the
    keys in SKIP: build_gc.referenced_objects on worker processes."""
    _NAMES.clear()
    _NAMES['skip'] = frozenset(os.path.normpath(str(p)) for p in skip)
    names = set()
    build_gc._map(jobs, _names_under, _key_dirs(Path(pool) / 'keys'), f'reuse keys of {pool}', out,
                  reduce=names.update)
    _NAMES.clear()
    return names


def _objects_of_shard(shard, now_seconds):
    """The decisions for the objects of one pool shard: kept when a kept key names them or another link holds them."""
    named = _NAMES['names']
    out = {'objects': 0, 'bytes': 0, 'named': 0, 'named_bytes': 0, 'linked': 0, 'linked_bytes': 0, 'drop': [],
           'temporary': []}
    try:
        entries = list(os.scandir(shard))
    except OSError:
        return out
    for entry in entries:
        try:
            info = entry.stat(follow_symlinks=False)
        except OSError:
            continue
        if not stat_module.S_ISREG(info.st_mode):
            continue
        if entry.name.endswith(build_gc.TEMPORARY_SUFFIXES):
            if now_seconds - info.st_mtime > build_gc.TEMPORARY_AGE_SECONDS:
                out['temporary'].append((entry.path, info.st_size))
            continue
        out['objects'] += 1
        out['bytes'] += info.st_size
        if entry.name in named:
            out['named'] += 1
            out['named_bytes'] += info.st_size
        elif info.st_nlink > 1:
            out['linked'] += 1
            out['linked_bytes'] += info.st_size
        else:
            out['drop'].append((entry.path, info.st_size))
    return out


# --------------------------------------------------------------------------
# The list file


def _relative(path, cache_dir):
    return Path(os.path.relpath(str(path), str(cache_dir))).as_posix()


def read_list(path):
    """(header, [relative paths]) of a list file."""
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        first = stream.readline()
        if not first.startswith('# '):
            raise ValueError(f'{path}: not a cache_prune list (no header line)')
        header = json.loads(first[2:])
        if header.get('schema') != SCHEMA:
            raise ValueError(f'{path}: schema {header.get("schema")!r}, expected {SCHEMA}')
        return header, [line.rstrip('\n') for line in stream if line.strip()]


def summary_path(list_path):
    name = Path(list_path).name
    for suffix in ('.list.gz', '.gz'):
        if name.endswith(suffix):
            name = name[:-len(suffix)]
            break
    return Path(list_path).with_name(name + '.summary.json')


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def log_snapshot(path):
    info = os.stat(path)
    return {'size': info.st_size, 'inode': info.st_ino}


# --------------------------------------------------------------------------
# Dry run


def dry_run(workspace, build_dir=None, cache_dir=None, keep=None, grace_days=GRACE_DAYS, jobs=None, list_path=None,
            now_seconds=None, out=print, verify_after=True):
    """Decide every entry, write the list and its summary, verify. Returns the summary."""
    started = time.time()
    now_seconds = now_seconds or started
    workspace = Path(workspace)
    build_dir = Path(build_dir) if build_dir else workspace / 'build'
    cache_dir = Path(cache_dir) if cache_dir else workspace / 'cache'
    jobs = default_jobs(jobs)
    list_path = Path(list_path) if list_path else \
        Path.cwd() / ('cache-prune-%s.list.gz' % time.strftime('%Y%m%d-%H%M%S', time.gmtime(now_seconds)))
    if not cache_dir.is_dir():
        raise ValueError(f'no cache folder {cache_dir}')

    out('=== PHASE 1/5: the kept runs and the runs their stages came from', flush=True)
    kept, present = kept_runs(build_dir, keep)
    windows = build_gc.named_runs([build_dir / name for name in kept], now_seconds)
    newest = newest_run(build_dir, kept)
    newest_windows = build_gc.named_runs([build_dir / newest], now_seconds) if newest else {}
    retired = sorted(name for name in windows if not (build_dir / name).is_dir())
    no_start = [name for name in kept if build_gc._epoch(build_gc.run_state(build_dir / name).get('build_started_at'))
                is None]
    cutoff = now_seconds - grace_days * 86400
    out(f'  kept runs: {len(kept)} of {len(present)} run folders under {build_dir}', flush=True)
    out(f'  named runs: {len(windows)} (the kept runs and the runs their stages last really ran in; '
        f'{len(retired)} of those are no longer on disk)', flush=True)
    if no_start:
        out(f'  [note] {len(no_start)} kept runs record no start time: anything written at any time may be theirs '
            f'({", ".join(no_start[:3])})', flush=True)
    out(f'  newest kept run: {newest or "-"} ({len(newest_windows)} runs in its chain)', flush=True)
    out(f'  grace: {grace_days} days (entries used or written since {build_gc._stamp(cutoff)} are kept)', flush=True)
    aged, whole = caches(cache_dir)
    pool = cache_dir / POOL_NAME
    pool_log = pool.joinpath(*build_gc.USE_LOG)
    logs = {}
    for folder, _, _, log in aged:
        logs[_relative(log, cache_dir)] = log_snapshot(log)
    if pool_log.is_file():
        logs[_relative(pool_log, cache_dir)] = log_snapshot(pool_log)
    header = {'schema': SCHEMA, 'created': now_seconds, 'created_at': stamp(now_seconds),
              'workspace': str(workspace), 'build_dir': str(build_dir), 'cache_dir': str(cache_dir),
              'runs_present': present, 'kept_runs': kept,
              'kept_digest': hashlib.sha256(json.dumps(kept).encode()).hexdigest(),
              'named_runs': sorted(windows), 'newest_run': newest, 'newest_named': sorted(newest_windows),
              'grace_days': grace_days, 'cutoff': build_gc._stamp(cutoff), 'logs': logs,
              'layouts': {folder.name: layout for folder, layout, _, _ in aged}}
    rows = 0
    report = {'caches': [], 'whole': [], 'pool': None}
    shared_dropped = []
    list_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = list_path.with_name(list_path.name + '.part')
    with gzip.open(temporary, 'wt', encoding='utf-8', newline='\n', compresslevel=6) as listing:
        listing.write('# ' + json.dumps(header, sort_keys=True) + '\n')

        out('=== PHASE 2/5: the unit caches whose every read is recorded', flush=True)
        for folder, layout, whole_subs, log in aged:
            if layout == 'folder':
                subs = [('.', folder)]
            else:
                subs = [(p.name, p) for p in sorted(folder.iterdir()) if p.is_dir() and p.name not in whole_subs
                        and p.name != '.provenance']
            summaries, numbers = build_gc.age_cache(folder, layout, subs, log, windows, cutoff, jobs, out)
            row = {'cache': folder.name, 'layout': layout, 'entries': 0, 'kept': 0, 'dropped': 0, 'blobs': 0,
                   'blobs_dropped': 0, 'kept_bytes': 0, 'dropped_bytes': 0, 'frees': 0, 'why': {},
                   'unattributed': 0, 'subs': {}, 'whole': [], 'use_log': numbers}
            shared, solo = [], 0
            for sub, summary in sorted(summaries.items()):
                if summary['untold']:
                    row['whole'].append({'path': summary['folder'], 'why': 'holds files outside its form '
                                         f"({len(summary['odd'])}, e.g. {summary['odd'][0]})"})
                    continue
                for path in summary['expired']:
                    listing.write(_relative(path, cache_dir) + '\n')
                rows += len(summary['expired'])
                kept_shared = sum(f[2] for f in summary['kept_shared'])
                dropped_shared = sum(f[2] for f in summary['expired_shared'])
                shared += summary['expired_shared']
                solo += summary['expired_solo']
                sub_row = {'entries': summary['entries'], 'kept': summary['kept'],
                           'dropped': summary['expired_entries'], 'blobs': summary['blob_entries'],
                           'blobs_dropped': summary['blob_expired'], 'kept_bytes': summary['kept_solo'] + kept_shared,
                           'dropped_bytes': summary['expired_solo'] + dropped_shared,
                           'frees': summary['expired_solo'] + build_gc.Inodes().freed([summary['expired_shared']]),
                           'why': summary['why']}
                row['subs'][sub] = sub_row
                for name in ('entries', 'kept', 'dropped', 'blobs', 'blobs_dropped', 'kept_bytes', 'dropped_bytes'):
                    row[name] += sub_row[name]
                for why, count in summary['why'].items():
                    row['why'][why] = row['why'].get(why, 0) + count
                summary['expired'] = summary['expired_shared'] = summary['kept_shared'] = None
            row['frees'] = solo + build_gc.Inodes().freed([shared])     # a hard-linked file: only when every link goes
            shared_dropped += shared
            row['unattributed'] = row['why'].get(UNATTRIBUTED, 0)
            row['whole'] += [{'path': str(folder / name), 'why': 'its reads are not recorded per entry (or it holds '
                              'records)'} for name in sorted(whole_subs) if (folder / name).exists()]
            report['caches'].append(row)
            del summaries
            out(f"  {folder.name}: {row['entries']} entries, {row['kept']} kept, {row['dropped']} dropped "
                f"({human(row['frees'])} freed)", flush=True)

        out('=== PHASE 3/5: the storage pool', flush=True)
        if (pool / 'objects').is_dir():
            report['pool'], pool_rows, pool_shared = _prune_pool(pool, pool_log, windows, cutoff, jobs, now_seconds,
                                                                 listing, cache_dir, out)
            rows += pool_rows
            shared_dropped += pool_shared

    out('=== PHASE 4/5: what is kept whole', flush=True)
    whole_paths = [(Path(path), why) for path, why in whole]
    for row in report['caches']:
        whole_paths += [(Path(item['path']), item['why']) for item in row['whole']]
    measured = build_gc._map(jobs, _whole_bytes, [(str(p),) for p, _ in whole_paths], 'folders kept whole', out)
    for (path, why), (files, solo, linked) in zip(whole_paths, measured):
        report['whole'].append({'path': str(path), 'why': why, 'files': files,
                                'bytes': solo + sum(f[2] for f in linked)})

    os.replace(temporary, list_path)
    totals = _totals(report, shared_dropped)
    summary = {'schema': SCHEMA, 'created': now_seconds, 'created_at': stamp(now_seconds), 'list': str(list_path),
               'list_sha256': sha256_file(list_path), 'list_rows': rows, 'header': {k: v for k, v in header.items()
                                                                                     if k != 'runs_present'},
               'report': report, 'totals': totals, 'seconds': round(time.time() - started, 1)}
    print_report(summary, out)
    if verify_after:
        out('=== PHASE 5/5: verify the list', flush=True)
        summary['verify'] = verify(list_path, jobs=jobs, out=out, baseline={})    # this verify IS the baseline
    else:
        out('=== PHASE 5/5: verify the list: not asked', flush=True)
    summary['seconds'] = round(time.time() - started, 1)
    build_gc.write_json(summary_path(list_path), summary)
    out(f'List: {list_path} ({rows} paths); summary: {summary_path(list_path)}', flush=True)
    return summary


def _prune_pool(pool, log, windows, cutoff, jobs, now_seconds, listing, cache_dir, out):
    """The pool's reuse keys and objects: (report, listed rows, hard-linked dropped files)."""
    report = {'keys': 0, 'keys_kept': 0, 'keys_dropped': 0, 'keys_dropped_bytes': 0, 'keys_whole': {},
              'objects': 0, 'bytes': 0, 'named': 0, 'named_bytes': 0, 'linked': 0, 'linked_bytes': 0,
              'dropped': 0, 'dropped_bytes': 0, 'temporaries': 0, 'temporaries_bytes': 0, 'why': {}}
    rows, expired_keys, shared = 0, [], []
    keys = pool / 'keys'
    if keys.is_dir():
        for namespace in sorted(p for p in keys.iterdir() if p.is_dir()):
            if namespace.name not in build_gc.AGED_KEY_NAMESPACES or not log.is_file():
                report['keys_whole'][namespace.name] = 'its reads are not recorded (lookup), kept whole' \
                    if log.is_file() else 'the pool has no use log, kept whole'
    if log.is_file() and keys.is_dir():
        subs = [(p.name, p) for p in sorted(keys.iterdir()) if p.is_dir() and p.name in build_gc.AGED_KEY_NAMESPACES]
        summaries, numbers = build_gc.age_cache(keys, 'keys', subs, log, windows, cutoff, jobs, out)
        report['use_log'] = numbers
        for sub, summary in sorted(summaries.items()):
            report['keys'] += summary['entries']
            if summary['untold']:
                report['keys_whole'][sub] = 'holds files outside its form, kept whole'
                report['keys_kept'] += summary['entries']
                continue
            report['keys_kept'] += summary['kept']
            report['keys_dropped'] += summary['expired_entries']
            report['keys_dropped_bytes'] += summary['expired_solo'] + sum(f[2] for f in summary['expired_shared'])
            shared += summary['expired_shared']
            for why, count in summary['why'].items():
                report['why'][why] = report['why'].get(why, 0) + count
            expired_keys += summary['expired_mains']
            for path in summary['expired']:
                listing.write(_relative(path, cache_dir) + '\n')
            rows += len(summary['expired'])
    names = pool_names(pool, expired_keys, jobs, out)
    report['names'] = len(names)
    _NAMES.clear()
    _NAMES['names'] = frozenset(names)
    del names
    shards = [(str(p), now_seconds) for p in sorted((pool / 'objects').iterdir()) if p.is_dir()]

    def take(part):
        nonlocal rows
        for name in ('objects', 'bytes', 'named', 'named_bytes', 'linked', 'linked_bytes'):
            report[name] += part[name]
        for path, size in part['drop']:
            listing.write(_relative(path, cache_dir) + '\n')
            report['dropped'] += 1
            report['dropped_bytes'] += size
        for path, size in part['temporary']:
            listing.write(_relative(path, cache_dir) + '\n')
            report['temporaries'] += 1
            report['temporaries_bytes'] += size
        rows += len(part['drop']) + len(part['temporary'])

    build_gc._map(jobs, _objects_of_shard, shards, f'objects of {pool}', out, reduce=take)
    _NAMES.clear()
    report['frees'] = report['keys_dropped_bytes'] - sum(f[2] for f in shared) + build_gc.Inodes().freed([shared]) + \
        report['dropped_bytes'] + report['temporaries_bytes']
    out(f"  {POOL_NAME}: {report['objects']} objects ({human(report['bytes'])}): {report['named']} named by a kept "
        f"reuse key, {report['linked']} held by another link, {report['dropped']} dropped "
        f"({human(report['dropped_bytes'])}); reuse keys {report['keys_dropped']} of {report['keys']} dropped",
        flush=True)
    return report, rows, shared


def _totals(report, shared):
    caches = report['caches']
    pool = report['pool'] or {}
    whole = sum(item['bytes'] for item in report['whole'])
    frees = sum(row['frees'] for row in caches) + pool.get('frees', 0)
    return {'entries': sum(row['entries'] for row in caches), 'kept': sum(row['kept'] for row in caches),
            'dropped': sum(row['dropped'] for row in caches),
            'unattributed_kept': sum(row['unattributed'] for row in caches),
            'kept_bytes': sum(row['kept_bytes'] for row in caches) + pool.get('named_bytes', 0) +
            pool.get('linked_bytes', 0),
            'dropped_bytes': sum(row['dropped_bytes'] for row in caches) + pool.get('dropped_bytes', 0) +
            pool.get('keys_dropped_bytes', 0) + pool.get('temporaries_bytes', 0),
            'whole_bytes': whole, 'frees': frees}


def print_report(summary, out=print):
    report, totals = summary['report'], summary['totals']
    out('', flush=True)
    out(f"{'CACHE':<34}{'ENTRIES':>11}{'KEPT':>11}{'DROPPED':>11}{'KEPT GB':>10}{'FREES GB':>10}"
        f"{'NOT TOLD, KEPT':>16}")
    for row in report['caches']:
        out(f"{row['cache']:<34}{row['entries']:>11}{row['kept']:>11}{row['dropped']:>11}"
            f"{row['kept_bytes'] / 1e9:>10.2f}{row['frees'] / 1e9:>10.2f}{row['unattributed']:>16}")
        for sub, sub_row in sorted(row['subs'].items()):
            if sub_row['dropped'] or sub_row['blobs_dropped']:
                blobs = f" (+{sub_row['blobs_dropped']} of {sub_row['blobs']} shared files)" \
                    if sub_row['blobs'] else ''
                out(f"  {sub:<32}{sub_row['entries']:>11}{sub_row['kept']:>11}{sub_row['dropped']:>11}"
                    f"{sub_row['kept_bytes'] / 1e9:>10.2f}{sub_row['frees'] / 1e9:>10.2f}{blobs}")
        kept_why = {why: count for why, count in row['why'].items() if why not in DROPPED_WHY}
        if kept_why:
            out('  kept because: ' + '; '.join(f'{why} {count}' for why, count in sorted(kept_why.items())))
    pool = report['pool']
    if pool:
        out(f"{POOL_NAME + ' objects':<34}{pool['objects']:>11}{pool['named'] + pool['linked']:>11}"
            f"{pool['dropped']:>11}{(pool['named_bytes'] + pool['linked_bytes']) / 1e9:>10.2f}"
            f"{(pool['dropped_bytes'] + pool['temporaries_bytes']) / 1e9:>10.2f}")
        out(f"  objects kept: {pool['named']} named by a kept reuse key ({human(pool['named_bytes'])}), "
            f"{pool['linked']} held by another link ({human(pool['linked_bytes'])}: a run or a cache holds the "
            f"bytes, so dropping the pool's link frees nothing); {pool['temporaries']} old temporaries dropped")
        out(f"  reuse keys: {pool['keys_dropped']} of {pool['keys']} in the namespaces whose reads are recorded "
            f"dropped; kept whole: " + (', '.join(f'{ns} ({why})' for ns, why in sorted(pool['keys_whole'].items()))
                                        or 'none'))
    out('KEPT WHOLE (their use cannot be told per entry; never listed):')
    for item in sorted(report['whole'], key=lambda i: -i['bytes']):
        out(f"  {item['path']}  {item['files']} files, {human(item['bytes'])}: {item['why']}")
    out(f"TOTAL: {totals['dropped']} unit entries dropped of {totals['entries']} ({totals['kept']} kept, "
        f"{totals['unattributed_kept']} of them kept because their writer cannot be told); frees "
        f"{human(totals['frees'])}; kept whole {human(totals['whole_bytes'])}", flush=True)


# --------------------------------------------------------------------------
# Verify


def _use_row(line):
    """(sub-cache, key, run) of one use log line, or None (cache_provenance.reused: canonical, sorted keys)."""
    if line.startswith(b'{"at":"'):
        at_cache = line.find(b'"cache":"')
        at_key = line.find(b'"key":"')
        at_run = line.find(b'"run":')
        if 0 < at_cache < at_key < at_run:
            sub = line[at_cache + 9:line.find(b'"', at_cache + 9)]
            key = line[at_key + 7:line.find(b'"', at_key + 7)]
            tail = line[at_run + 6:].rstrip(b'}\r\n ')
            run = tail[1:-1] if tail.startswith(b'"') and tail.endswith(b'"') else None
            return sub, key, run
    try:
        row = json.loads(line)
        run = row.get('run')
        return str(row['cache']).encode(), str(row['key']).encode(), str(run).encode() if run else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _scan_references(path, start, end, named, newest):
    """One byte range of a use log: ({sub: keys a named run used}, {sub: keys the newest chain used}, lines of named
    runs)."""
    by_named, by_newest, lines = {}, {}, 0
    with open(path, 'rb') as stream:
        position = start
        if start:
            stream.seek(start - 1)
            position = start - 1 + len(stream.readline())
        while position < end:
            line = stream.readline()
            if not line:
                break
            position += len(line)
            row = _use_row(line)
            if row is None or row[2] is None or row[2] not in named:
                continue
            sub, key, run = row
            key = build_gc._key(key)
            by_named.setdefault(sub, set()).add(key)
            lines += 1
            if run in newest:
                by_newest.setdefault(sub, set()).add(key)
        build_gc.drop_cached(stream, start, position)       # read once: its pages are not kept (CONTAINER-READ-ENOMEM-66)
    return by_named, by_newest, lines


def references(log, named, newest, jobs, out=print, start=0):
    """{sub: keys} a named run used, {sub: keys} the newest chain used, lines: the use log read in byte ranges."""
    size = os.path.getsize(log)
    chunk = build_gc.LOG_CHUNK_BYTES
    ranges = [(position, min(size, position + chunk)) for position in range(start, size, chunk)] or [(start, start)]
    named = frozenset(str(n).encode() for n in named)
    newest = frozenset(str(n).encode() for n in newest)
    by_named, by_newest, total = {}, {}, [0]

    def merge(part):
        for target, source in ((by_named, part[0]), (by_newest, part[1])):
            for sub, keys in source.items():
                target.setdefault(sub.decode('utf-8', 'replace'), set()).update(keys)
        total[0] += part[2]

    build_gc._map(jobs, _scan_references, [(str(log), a, b, named, newest) for a, b in ranges],
                  f'references in {log} ({(size - start) / 1e9:.2f} GB)', out, reduce=merge)
    return by_named, by_newest, total[0]


def entry_path(cache_dir, cache, layout, sub, key_hex):
    """Where the entry of KEY lives (the file or folder a read finds), or None for a form that is kept whole."""
    shard = key_hex[:2]
    if cache == POOL_NAME:
        return Path(cache_dir) / cache / sub / shard / (key_hex + '.json') if sub.startswith('keys/') else None
    if layout == 'pickle':
        return Path(cache_dir) / cache / sub / shard / (key_hex + '.pickle')
    if layout == 'pass':
        return Path(cache_dir) / cache / sub / shard / (key_hex + '.json')
    if layout == 'folder':
        return Path(cache_dir) / cache / shard / key_hex
    return None


def _missing(cache_dir, cache, layout, sub, blob):
    """The keys of BLOB (32 bytes each) whose entry does not resolve on disk."""
    missing = []
    for at in range(0, len(blob), 32):
        key_hex = blob[at:at + 32].hex()
        path = entry_path(cache_dir, cache, layout, sub, key_hex)
        if path is not None and not os.path.exists(path):
            missing.append(key_hex)
    return missing


def _blob_names(paths):
    """{path: [shared file sha256]} of image pass unit entries (their row.files), for the given entry paths."""
    found = {}
    for path in paths:
        data = build_gc.load_json(path, None)
        row = data.get('row') if isinstance(data, dict) else None
        files = row.get('files') if isinstance(row, dict) else None
        if isinstance(files, dict):
            found[path] = [str(v) for v in files.values()]
    return found


def _writers(layout, paths, named):
    """[(path, writer)] of the entries among PATHS that a named run wrote."""
    found = []
    for path in paths:
        if os.path.exists(path):
            writer = build_gc._writer(layout, path)
            if writer is not None and writer in named:
                found.append((path, writer))
    return found


def _list_keys(header, rows):
    """What a list drops: {cache: keys}, {(cache, sub): shared file names}, pool object names, entry mains by layout."""
    layouts = header.get('layouts') or {}
    dropped, blobs, objects, mains = {}, {}, set(), {}
    for rel in rows:
        parts = rel.split('/')
        if len(parts) < 3:
            continue
        cache, name = parts[0], parts[-1]
        stem = name.split('.')[0]
        if cache == POOL_NAME:
            if parts[1] == 'objects':
                objects.add(name)
            elif parts[1] == 'keys' and is_key(stem):
                dropped.setdefault(cache, set()).add(bytes.fromhex(stem))
                if name == stem + '.json':
                    mains.setdefault('keys', []).append(rel)
            continue
        layout = layouts.get(cache)
        if layout == 'folder':
            if len(parts) == 3 and is_key(name):
                dropped.setdefault(cache, set()).add(bytes.fromhex(name))
                mains.setdefault('folder', []).append(rel)
            continue
        if len(parts) >= 5 and parts[2] == 'files':
            blobs.setdefault((cache, parts[1]), set()).add(stem)
            continue
        if is_key(stem):
            dropped.setdefault(cache, set()).add(bytes.fromhex(stem))
            main = {'pickle': stem + '.pickle', 'pass': stem + '.json'}.get(layout)
            if main and name == main:
                mains.setdefault(layout, []).append(rel)
    return dropped, blobs, objects, mains


def verify(list_path, jobs=None, out=print, baseline=None):
    """The proof that the list drops nothing a named run uses (see the module text). Returns the verify record."""
    jobs = default_jobs(jobs)
    header, rows = read_list(list_path)
    cache_dir = Path(header['cache_dir'])
    named = frozenset(header['named_runs'])
    newest = frozenset(header.get('newest_named') or ())
    layouts = header.get('layouts') or {}
    dropped, dropped_blobs, dropped_objects, mains = _list_keys(header, rows)
    del rows
    out(f"  the list drops {sum(len(k) for k in dropped.values())} keyed entries, "
        f"{sum(len(b) for b in dropped_blobs.values())} shared files, {len(dropped_objects)} pool objects", flush=True)
    record = {'conflicts': 0, 'conflict_sample': [], 'referenced': 0, 'resolving': 0, 'missing': 0,
              'missing_keys': [], 'newest_run': header.get('newest_run'), 'newest_referenced': 0,
              'newest_resolving': 0, 'newest_conflicts': 0, 'blob_conflicts': 0, 'object_conflicts': 0,
              'writer_sample': 0, 'writer_conflicts': 0, 'by_cache': {}}

    def conflict(what):
        record['conflicts'] += 1
        if len(record['conflict_sample']) < 20:
            record['conflict_sample'].append(what)

    logs = sorted(cache_dir.glob('*/' + '/'.join(build_gc.USE_LOG)))
    referenced_pass = {}
    missing_all = []
    for log in logs:
        cache = log.parent.parent.name
        layout = 'keys' if cache == POOL_NAME else layouts.get(cache)
        if cache == POOL_NAME:
            whole = frozenset()
        elif cache in build_gc.AGED_CACHES:
            whole = build_gc.AGED_CACHES[cache][1]
        else:
            whole = UNIT_WHOLE if layout == 'pickle' else frozenset()
        by_named, by_newest, lines = references(log, named, newest, jobs, out)
        cache_row = {'lines': lines, 'referenced': 0, 'conflicts': 0, 'missing': 0, 'newest': 0}
        listed = dropped.get(cache, set())
        tasks = []
        for sub, keys in sorted(by_named.items()):
            if layout != 'folder' and sub in whole:
                continue                                # a sub-cache kept whole: never on the list
            fresh = by_newest.get(sub, set())
            cache_row['referenced'] += len(keys)
            cache_row['newest'] += len(fresh)
            hits = keys & listed
            cache_row['conflicts'] += len(hits)
            record['newest_conflicts'] += len(fresh & listed)
            record['conflicts'] += len(hits)
            for key in sorted(hits)[:20]:
                if len(record['conflict_sample']) < 20:
                    record['conflict_sample'].append(f'{cache}/{sub}: {key.hex()} is used by a named run and is on '
                                                     f'the list')
            if layout is None:
                continue                                # a cache this list does not prune: nothing to resolve
            ordered = sorted(keys)
            for at in range(0, len(ordered), KEY_CHUNK):
                tasks.append((str(cache_dir), cache, layout, sub, b''.join(ordered[at:at + KEY_CHUNK])))
            if layout == 'pass' and (cache, sub) in dropped_blobs:
                referenced_pass[(cache, sub)] = [str(entry_path(cache_dir, cache, layout, sub, k.hex()))
                                                 for k in ordered]
        missing = []
        build_gc._map(jobs, _missing, tasks, f'referenced entries of {cache} resolving', out, reduce=missing.extend)
        missing = set(missing)
        newest_missing = sum(1 for sub, keys in by_newest.items() if not (layout != 'folder' and sub in whole)
                             for k in keys if k.hex() in missing)
        cache_row['missing'] = len(missing)
        record['referenced'] += cache_row['referenced']
        record['newest_referenced'] += cache_row['newest']
        record['newest_resolving'] += cache_row['newest'] - newest_missing
        record['missing'] += len(missing)
        missing_all += sorted(f'{cache}:{k}' for k in missing)
        record['by_cache'][cache] = cache_row
        del by_named, by_newest
    record['resolving'] = record['referenced'] - record['missing']
    record['missing_keys'] = missing_all[:MISSING_KEPT]
    record['missing_complete'] = len(missing_all) <= MISSING_KEPT

    # the shared files a referenced image pass unit entry names must stay
    for (cache, sub), paths in sorted(referenced_pass.items()):
        found = {}
        chunks = [(paths[at:at + KEY_CHUNK],) for at in range(0, len(paths), KEY_CHUNK)]
        build_gc._map(jobs, _blob_names, chunks, f'shared files {cache}/{sub} names', out, reduce=found.update)
        listed = dropped_blobs[(cache, sub)]
        for path, names in found.items():
            for name in names:
                if name in listed:
                    record['blob_conflicts'] += 1
                    conflict(f'{cache}/{sub}/files: {name} is named by {path}, a referenced entry')
    # the objects every reuse key that stays names must stay (the referenced ones included)
    if dropped_objects:
        listed_keys = [str(cache_dir / rel) for rel in mains.get('keys', [])]
        listed_keys += [p[:-len('.json')] + '.meta.json' for p in listed_keys]
        named_objects = pool_names(cache_dir / POOL_NAME, listed_keys, jobs, out)
        for name in sorted(named_objects & dropped_objects):
            record['object_conflicts'] += 1
            conflict(f'{POOL_NAME}/objects: {name} is named by a reuse key that stays')
    # a sample of the dropped entries: none of them was written by a named run
    sample = []
    for layout, rels in sorted(mains.items()):
        step = max(1, len(rels) // max(1, WRITER_SAMPLE // max(1, len(mains))))
        sample += [(layout, str(cache_dir / rel)) for rel in rels[::step]]
    by_layout = {}
    for layout, path in sample:
        by_layout.setdefault(layout, []).append(path)
    writers = []
    for layout, paths in sorted(by_layout.items()):
        record['writer_sample'] += sum(1 for p in paths if os.path.exists(p))
        build_gc._map(jobs, _writers, [(layout, paths[at:at + 200], named) for at in range(0, len(paths), 200)],
                      f'writers of dropped {layout} entries', out, reduce=writers.extend)
    for path, writer in writers:
        record['writer_conflicts'] += 1
        conflict(f'{path} was written by {writer}, a named run')

    if baseline is None:
        baseline = _baseline(list_path)
    new_missing = []
    if baseline is not None and baseline.get('missing_complete'):
        before = set(baseline.get('missing_keys') or ())
        new_missing = [k for k in missing_all if k not in before]
    record['new_missing'] = len(new_missing)
    record['new_missing_sample'] = new_missing[:20]
    record['pass'] = not record['conflicts'] and not new_missing
    out(f"VERIFY: {'PASS' if record['pass'] else 'FAIL'}: {record['referenced']} entries named runs used, "
        f"{record['resolving']} resolve, {record['missing']} do not "
        f"({'none new since the dry run' if not new_missing else f'{len(new_missing)} NEW since the dry run'}"
        f"{'' if baseline else '; this is the baseline'}); conflicts with the list: {record['conflicts']} "
        f"(shared files {record['blob_conflicts']}, pool objects {record['object_conflicts']}, writers "
        f"{record['writer_conflicts']} in a sample of {record['writer_sample']})", flush=True)
    out(f"VERIFY, the newest kept run {record['newest_run']} and the runs its stages came from (the units its stages "
        f"would read again): {record['newest_referenced']} entries, {record['newest_resolving']} resolve, "
        f"{record['newest_conflicts']} on the list", flush=True)
    for line in record['conflict_sample']:
        out('  CONFLICT ' + line, flush=True)
    return record


def _baseline(list_path):
    """The dry run's own verify record (its missing keys), or None."""
    data = build_gc.load_json(summary_path(list_path), {})
    return data.get('verify') if isinstance(data, dict) else None


# --------------------------------------------------------------------------
# Apply


def _tail_keys(cache_dir, logs, out=print):
    """{cache: keys} read since the dry run: the use logs' lines after the sizes the dry run saw."""
    protected = {}
    for rel, snap in sorted(logs.items()):
        path = Path(cache_dir) / rel
        cache = Path(rel).parts[0]
        with open(path, 'rb') as stream:
            stream.seek(snap['size'])
            count = 0
            for line in stream:
                row = _use_row(line)
                if row is not None:
                    protected.setdefault(cache, set()).add(build_gc._key(row[1]))
                    count += 1
        if count:
            out(f'  {rel}: {count} uses since the dry run (their entries stay)', flush=True)
    return protected


def apply_checks(header, now_seconds, max_age_minutes):
    """The refusals of an apply: [why]."""
    problems = []
    age = (now_seconds - float(header['created'])) / 60
    if age > max_age_minutes:
        problems.append(f'the list is {age:.0f} minutes old, more than {max_age_minutes}: make a new dry run')
    present = run_folders(header['build_dir'])
    before = header.get('runs_present') or []
    if present != before:
        added = sorted(set(present) - set(before))
        gone = sorted(set(before) - set(present))
        problems.append('the run folders changed since the dry run (' +
                        '; '.join(x for x in (('new: ' + ', '.join(added[:5])) if added else '',
                                              ('gone: ' + ', '.join(gone[:5])) if gone else '') if x) +
                        '): make a new dry run')
    for rel, snap in sorted((header.get('logs') or {}).items()):
        path = Path(header['cache_dir']) / rel
        try:
            now = log_snapshot(path)
        except OSError:
            problems.append(f'the use log {rel} is gone: make a new dry run')
            continue
        if now['inode'] != snap['inode'] or now['size'] < snap['size']:
            problems.append(f'the use log {rel} was rewritten since the dry run: make a new dry run')
    return problems


def _new_entry_blobs(cache_dir, cache, sub, since):
    """The shared files the entries written since SINCE name, in CACHE/SUB (shard folders changed since then)."""
    names = set()
    folder = Path(cache_dir) / cache / sub
    for shard in (p for p in folder.iterdir() if p.is_dir() and len(p.name) == 2) if folder.is_dir() else ():
        try:
            if shard.stat().st_mtime < since:
                continue
            entries = [e for e in os.scandir(shard) if e.name.endswith('.json') and not e.name.endswith('.meta.json')
                       and e.stat(follow_symlinks=False).st_mtime >= since]
        except OSError:
            continue
        for found in _blob_names([e.path for e in entries]).values():
            names.update(found)
    return names


def _size_of(path):
    try:
        info = os.lstat(path)
    except OSError:
        return 0
    if stat_module.S_ISDIR(info.st_mode):
        return sum(f[2] for f in build_gc.Inodes().walk(path) if f[3] == 1)
    return info.st_size if info.st_nlink == 1 else 0


def _newer(path, since):
    """True when PATH (or anything in it, for a folder) changed at or after SINCE."""
    try:
        if os.lstat(path).st_mtime >= since:
            return True
    except OSError:
        return False
    if os.path.isdir(path) and not os.path.islink(path):
        for here, directories, names in os.walk(path):
            for name in directories + names:
                try:
                    if os.lstat(os.path.join(here, name)).st_mtime >= since:
                        return True
                except OSError:
                    pass
    return False


def _take_out(path, rel, move_to):
    """Remove PATH, or move it to MOVE_TO/REL. True when it was there. Closed in this release: Closed, before anything
    is looked at or changed (APPLY_CLOSED)."""
    raise Closed(APPLY_CLOSED)
    path = Path(path)
    if not (path.exists() or path.is_symlink()):
        return False
    if move_to is None:
        return build_gc._remove(path)
    target = Path(move_to) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(path, target)
    except OSError:
        shutil.move(str(path), str(target))
    return True


def apply(list_path, max_age_minutes=MAX_AGE_MINUTES, move_to=None, jobs=None, now_seconds=None, out=print,
          verify_after=True):
    """Remove (or move) exactly the paths of a dry-run list after the checks above. Returns 0, 1 (verify) or 2.
    Closed in this release: refused (2) before the list is read or anything changed (APPLY_CLOSED)."""
    out('REFUSED: ' + APPLY_CLOSED, flush=True)
    return 2
    now_seconds = now_seconds or time.time()
    header, rows = read_list(list_path)
    problems = apply_checks(header, now_seconds, max_age_minutes)
    if problems:
        for line in problems:
            out('REFUSED: ' + line, flush=True)
        return 2
    cache_dir = Path(header['cache_dir'])
    since = float(header['created'])
    layouts = header.get('layouts') or {}
    out(f'=== APPLY 1/3: what was used or written since the dry run ({header["created_at"]})', flush=True)
    protected = _tail_keys(cache_dir, header.get('logs') or {}, out)
    listed_keys, blob_subs, listed_pass = [], set(), {}
    for rel in rows:
        parts = rel.split('/')
        stem = parts[-1].split('.')[0]
        if parts[0] == POOL_NAME and len(parts) > 2 and parts[1] == 'keys' and parts[-1] == stem + '.json':
            # a listed key that goes: the objects only it names may go; one used or written since stays and is read
            used = is_key(stem) and bytes.fromhex(stem) in protected.get(POOL_NAME, ())
            if not used and not _newer(cache_dir / rel, float(header['created'])):
                listed_keys.append(str(cache_dir / rel))
        elif len(parts) >= 5 and parts[2] == 'files':
            blob_subs.add((parts[0], parts[1]))
        elif layouts.get(parts[0]) == 'pass' and parts[-1] == stem + '.json' and is_key(stem) and \
                bytes.fromhex(stem) in protected.get(parts[0], ()):
            listed_pass.setdefault((parts[0], parts[1]), []).append(str(cache_dir / rel))
    keep_blobs = {}
    for cache, sub in sorted(blob_subs):
        names = _new_entry_blobs(cache_dir, cache, sub, since)
        for found in _blob_names(listed_pass.get((cache, sub), [])).values():
            names.update(found)
        keep_blobs[(cache, sub)] = names
    pool = cache_dir / POOL_NAME
    jobs = default_jobs(jobs)
    names_now = pool_names(pool, listed_keys + [p[:-len('.json')] + '.meta.json' for p in listed_keys], jobs, out) \
        if (pool / 'keys').is_dir() and any(r.startswith(POOL_NAME + '/objects/') for r in rows) else set()

    out(f'=== APPLY 2/3: {"moving" if move_to else "removing"} the {len(rows)} listed paths', flush=True)
    log_path = Path(str(list_path) + '.applied-%s.gz' % time.strftime('%Y%m%d-%H%M%S', time.gmtime(now_seconds)))
    counts = {'removed': 0, 'removed_bytes': 0, 'gone': 0, 'skipped': {}}
    progress = build_gc.Progress('listed paths', len(rows), out)
    before = shutil.disk_usage(cache_dir)
    with gzip.open(log_path, 'wt', encoding='utf-8', newline='\n') as journal:
        journal.write('# ' + json.dumps({'list': str(list_path), 'started': stamp(), 'move_to': str(move_to or '')})
                      + '\n')
        group, group_key = [], None

        def finish(group):
            reason = None
            parts = group[0].split('/')
            cache = parts[0]
            stem = parts[-1].split('.')[0]
            paths = [cache_dir / rel for rel in group]
            if cache == POOL_NAME and parts[1] == 'objects':
                path = paths[0]
                try:
                    info = os.lstat(path)
                except OSError:
                    info = None
                if info is None:
                    reason = None
                elif parts[-1].endswith(build_gc.TEMPORARY_SUFFIXES):
                    reason = None
                elif parts[-1] in names_now:
                    reason = 'a reuse key names it now'
                elif info.st_nlink > 1:
                    reason = 'another link holds it now'
                elif info.st_mtime >= since:
                    reason = 'written since the dry run'
            elif len(parts) >= 5 and parts[2] == 'files':
                if stem in keep_blobs.get((cache, parts[1]), ()):
                    reason = 'an entry used or written since the dry run names it'
                elif any(_newer(p, since) for p in paths):
                    reason = 'written since the dry run'
            else:
                key = parts[-1] if layouts.get(cache) == 'folder' else stem
                if is_key(key) and bytes.fromhex(key) in protected.get(cache, ()):
                    reason = 'used since the dry run'
                elif any(_newer(p, since) for p in paths):
                    reason = 'written since the dry run'
            for rel, path in zip(group, paths):
                progress.step()
                if reason:
                    counts['skipped'][reason] = counts['skipped'].get(reason, 0) + 1
                    journal.write(f'skipped\t{reason}\t{rel}\n')
                    continue
                size = _size_of(path)
                if _take_out(path, rel, move_to):
                    counts['removed'] += 1
                    counts['removed_bytes'] += size
                    journal.write(f'{"moved" if move_to else "removed"}\t{size}\t{rel}\n')
                else:
                    counts['gone'] += 1
                    journal.write(f'gone\t0\t{rel}\n')

        for rel in rows:
            parts = rel.split('/')
            key = (parts[0], '/'.join(parts[:-1]), parts[-1].split('.')[0])
            if group and key != group_key:
                finish(group)
                group = []
            group.append(rel)
            group_key = key
        if group:
            finish(group)
    after = shutil.disk_usage(cache_dir)
    skipped = sum(counts['skipped'].values())
    out(f"APPLY: {counts['removed']} paths {'moved' if move_to else 'removed'} ({human(counts['removed_bytes'])} "
        f"alone), {counts['gone']} already gone, {skipped} skipped" +
        (' (' + '; '.join(f'{why}: {n}' for why, n in sorted(counts['skipped'].items())) + ')' if skipped else '') +
        f"; free space {human(before.free)} -> {human(after.free)}; journal {log_path}", flush=True)
    if move_to is not None and Path(move_to).is_dir() and os.stat(cache_dir).st_dev == os.stat(move_to).st_dev:
        out(f'[note] {move_to} is on the same file system as the cache: the bytes are freed only when that folder '
            f'goes too', flush=True)
    if not verify_after:
        return 0
    out('=== APPLY 3/3: verify', flush=True)
    return 0 if verify(list_path, jobs=jobs, out=out)['pass'] else 1


# --------------------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('workspace', nargs='?', type=Path, default=ROOT / 'out',
                        help='the build workspace (its build/ and cache/ folders; default: out/ of this checkout)')
    parser.add_argument('--build-dir', type=Path, help='the run folders (default WORKSPACE/build)')
    parser.add_argument('--cache-dir', type=Path, help='the caches (default WORKSPACE/cache)')
    parser.add_argument('--keep-runs', nargs='+', help='keep only these runs (names or paths; default: every run '
                                                       'folder under the build folder)')
    parser.add_argument('--grace-days', type=int, default=GRACE_DAYS,
                        help='entries used or written within this many days are kept too (default %(default)s)')
    parser.add_argument('--jobs', type=int, help='worker processes (default: the build job count, AMIWIND_BUILD_JOBS)')
    parser.add_argument('--list', type=Path, help='dry run: write the list here (FILE.list.gz; the summary beside it)')
    parser.add_argument('--dry-run', action='store_true', help='the default: decide, list and verify; remove nothing')
    parser.add_argument('--no-verify', action='store_true', help='skip the verify after the dry run or the apply')
    parser.add_argument('--apply', type=Path, metavar='LIST', help='closed in this release: refused, nothing removed')
    parser.add_argument('--move-to', type=Path, help='with --apply (closed in this release): refused, nothing moved')
    parser.add_argument('--max-age-minutes', type=int, default=MAX_AGE_MINUTES,
                        help='with --apply: refuse a list older than this (default %(default)s)')
    parser.add_argument('--verify', type=Path, metavar='LIST', help='verify a list (before or after its apply)')
    args = parser.parse_args(argv)
    if sum(bool(x) for x in (args.apply, args.verify, args.dry_run)) > 1:
        parser.error('--dry-run, --apply and --verify are separate runs')
    if args.move_to and not args.apply:
        parser.error('--move-to goes with --apply')
    try:
        if args.verify:
            return 0 if verify(args.verify, jobs=args.jobs)['pass'] else 1
        if args.apply:
            return apply(args.apply, args.max_age_minutes, args.move_to, args.jobs, verify_after=not args.no_verify)
        summary = dry_run(args.workspace, args.build_dir, args.cache_dir, args.keep_runs, max(0, args.grace_days),
                          args.jobs, args.list, verify_after=not args.no_verify)
    except (OSError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2
    return 0 if summary.get('verify', {'pass': True})['pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
