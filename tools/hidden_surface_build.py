# SPDX-License-Identifier: GPL-3.0-only
"""Final static exterior surface pass, with explicit settings and per-map receipts."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct
import time
from collections import Counter
from concurrent.futures import wait, FIRST_COMPLETED


def enabled_value(value=True):
    if type(value) is bool:
        return value
    if value in ('true', 'false'):
        return value == 'true'
    raise ValueError('hidden-surface-cull must be true or false')


def add_options(parser):
    parser.add_argument('--hidden-surface-cull', choices=('true', 'false'), default='true',
                        help='Cull proven permanently hidden static exterior surfaces before final map packaging (default: true); false preserves the input render geometry')


def bsp_counts(raw):
    if len(raw) < 124 or struct.unpack_from('<i', raw)[0] != 29:
        raise ValueError('Hidden-surface pass requires BSP29')
    result = {'file_bytes': len(raw)}
    for key, lump, size in (('stored_faces', 7, 20), ('vertices', 3, 12),
                            ('edges', 12, 4), ('texinfo', 6, 40)):
        offset, length = struct.unpack_from('<ii', raw, 4 + 8 * lump)
        if offset < 0 or length < 0 or offset + length > len(raw) or length % size:
            raise ValueError('Invalid BSP lump: ' + key)
        result[key] = length // size
    return result


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def proof_summary(detail):
    """Avoid retaining every triangle ID from every map in the build manifest."""
    if 'proofs' not in detail:
        return detail
    reasons = Counter(component.get('reason', component.get('status', 'unknown'))
                      for proof in detail['proofs'] for component in proof.get('components', []))
    return {key: value for key, value in detail.items()
            if key not in ('proofs', 'placements', 'removed_face_ids', 'unsupported_static_cases')} | {
        'removed_stored_faces': len(detail.get('removed_face_ids', [])),
        'proof_input_triangles': sum(p.get('input_triangles', 0) for p in detail['proofs']),
        'certified_occluders': sum(p.get('certified_occluders', 0) for p in detail['proofs']),
        'component_outcomes': dict(sorted(reasons.items())),
        'protected_nonstatic_placements': len(detail.get('unsupported_static_cases', []))}


def _prepare_hidden_map(source, work, enabled, exterior, processor, cache=None):
    """Worker prepares private evidence only; parent installs after all checks.

    cache (pass_cache.PassCache or None, only for the builder's own processor):
    a recorded result for the same input bytes, options and sources is used
    instead of culling again (BUILD-IMAGE-NOT-INCREMENTAL-33)."""
    source, work = Path(source), Path(work)
    if enabled and exterior and processor is None:
        from cull_bsp_hidden import cull_bsp
        processor = cull_bsp
    raw = source.read_bytes()
    found = None
    if cache is not None:
        found = cache.load(digest(raw) + (':exterior' if exterior else ':other'))
    if found is not None:
        detail, output = found
        output = raw if output is None else output
    else:
        output, detail = _hidden_output(raw, enabled, exterior, processor)
        if cache is not None:
            detail = json.loads(json.dumps(detail))  # the form a cached detail has
            import cache_provenance
            cache_provenance.name_unit(cache, digest(raw) + (':exterior' if exterior else ':other'), lambda: source.name, lambda: [('map bytes', digest(raw)), ('scene', 'exterior' if exterior else 'other')])
            cache.store(digest(raw) + (':exterior' if exterior else ':other'), detail,
                        None if output == raw else output)
    return _hidden_row(source, work, enabled, exterior, raw, output, detail)


def _hidden_output(raw, enabled, exterior, processor):
    if not enabled:
        return raw, {'status': 'disabled by explicit override'}
    if not exterior:
        return raw, {'status': 'outside explicit exterior manifest'}
    return processor(raw, enabled=True, scene_kind='exterior')


def _hidden_row(source, work, enabled, exterior, raw, output, detail):
    before = bsp_counts(raw)
    after = bsp_counts(output)
    if after['stored_faces'] > before['stored_faces']:
        raise ValueError('Hidden whole-surface removal increased stored faces: ' + source.stem)
    row = {'map': source.stem, 'enabled': enabled, 'scene_kind': 'exterior' if exterior else 'outside exterior pass',
           'input_sha256': digest(raw), 'output_sha256': digest(output),
           'before': before, 'after': after,
           'removed_stored_faces': before['stored_faces'] - after['stored_faces'],
           'file_bytes_saved': len(raw) - len(output), 'details': proof_summary(detail)}
    if output != raw:
        from build_parallel import keep_original  # the map is replaced by rename below
        keep_original(source, work / 'originals' / source.name, raw)
        (work / 'candidates' / source.name).write_bytes(output)
        proof_path = (work / 'proofs') / (source.stem + '.json')
        proof_path.write_text(json.dumps(detail, indent=2) + '\n', encoding='utf-8', newline='\n')
        row['removal_proof'] = {'path': str(proof_path.relative_to(work)),
                                'sha256': digest(proof_path.read_bytes())}
    return row, detail.get('status', detail.get('acceptance', 'proof pass complete'))


def _prepared_maps(inputs, work, enabled, names, processor, jobs, cache=None):
    if jobs == 1:
        for source in inputs:
            yield source, _prepare_hidden_map(source, work, enabled, source.stem in names, processor, cache)
        return
    # Only jobs pending results: never retain the entire world's BSP bytes.
    from build_parallel import process_pool, worker_environment
    with worker_environment(), process_pool(min(jobs, len(inputs))) as pool:
        pending = {}
        # Largest maps first so no big map starts last (results are sorted afterwards).
        iterator = iter(sorted(inputs, key=lambda p: (-p.stat().st_size, p.name)))
        def submit(source):
            future = pool.submit(_prepare_hidden_map, source, work, enabled, source.stem in names, processor, cache)
            pending[future] = source
        for _ in range(min(jobs, len(inputs))): submit(next(iterator))
        while pending:
            ready, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in ready:
                source = pending.pop(future)
                yield source, future.result()
                following = next(iterator, None)
                if following is not None: submit(following)


def cull_staged_maps(maps, work, exterior_maps, *, enabled=True, processor=None, jobs=1):
    """Prepare all results before replacing derived staging files; keep originals.

    This operates only on a build's private staging directory. Scene context is
    an explicit manifest supplied by the builder; unknown maps are never guessed
    to be exteriors from geometry or sky textures. Source game files are not used.
    """
    enabled = enabled_value(enabled)
    if type(jobs) is not int or jobs < 1:
        raise ValueError('Hidden-surface jobs must be a positive integer')
    maps, work = Path(maps).resolve(), Path(work).resolve()
    if maps == work or maps in work.parents or work in maps.parents:
        raise ValueError('Keep hidden-surface receipts separate from staged maps')
    names = set(exterior_maps)
    if any(not isinstance(n, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', n) for n in names):
        raise ValueError('Exterior manifest requires plain map names without extensions')
    inputs = sorted(maps.glob('*.bsp'))
    if not inputs:
        raise ValueError('No staged BSP maps')
    missing = names - {p.stem for p in inputs}
    if missing:
        raise ValueError('Exterior manifest maps missing: ' + ', '.join(sorted(missing)))
    if any(p.is_symlink() or p.resolve().parent != maps for p in inputs):
        raise ValueError('Staged BSPs must be regular files within the map directory')
    work.mkdir(parents=True, exist_ok=False)
    candidates = work / 'candidates'
    originals = work / 'originals'
    proofs = work / 'proofs'
    candidates.mkdir(); originals.mkdir(); proofs.mkdir()
    report = {'format': 'AmiWind hidden surface build 1',
              'started_at': datetime.now().astimezone().isoformat(), 'enabled': enabled,
              'method': 'certified opaque closed-shell containment',
              'status': 'running', 'maps': [], 'preparation_jobs': jobs,
              'acceptance': 'Bounded proof only; not a claim that all hidden interiors or terrain have been removed'}
    report_path = work / 'hidden-surfaces.json'

    saved = [0.0]

    def save(progress=False):
        # A progress save rewrites the whole growing receipt (megabytes for the
        # world): at most every 2 s, or the parent serializes instead of feeding
        # the workers. Start, end and failure always save.
        now = time.monotonic()
        if progress and now - saved[0] < 2:
            return
        saved[0] = now
        report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')

    save()
    try:
        cache = None
        if enabled and processor is None:
            from cull_bsp_hidden import cull_bsp
            processor = cull_bsp
            # Development builds reuse results for unchanged map bytes (pass_cache.py), only for the builder's own
            # processor. The key holds the code a stored result comes from, _hidden_output with cull_bsp and what
            # they reach, and the settings that code reads (UNIT-CACHE-PLAIN-PATH-KEYS-MISS-WORKER-77): keyed on the
            # two module paths it held their import-time code only, 2 of this module's 12 units and not cull_bsp.
            from pass_cache import PassCache, environment
            from unit_store import keyed_environment
            import cull_bsp_hidden
            settings, _ = keyed_environment(environment(__file__, cull_bsp_hidden.__file__),
                                            ((__file__, '_hidden_output'), (cull_bsp_hidden.__file__, 'cull_bsp')))
            cache = PassCache.open('hidden-surface-cull', {'enabled': enabled, 'environment': settings},
                                   (__file__, '_hidden_output'), (cull_bsp_hidden.__file__, 'cull_bsp'))
            if cache is not None:
                report['pass_cache'] = {'sources_sha256': cache.sources}
        try:
            import progress_line
            for number, (source, (row, detail_status)) in enumerate(
                    _prepared_maps(inputs, work, enabled, names, processor, jobs, cache), 1):
                before, after = row['before'], row['after']
                report['maps'].append(row)
                progress_line.emit('Hidden-surface cull', source.stem, '{}; {}; stored faces {} -> {}; removed {}; {}'.format(
                    'ON' if enabled else 'OFF', row['scene_kind'], before['stored_faces'], after['stored_faces'],
                    row['removed_stored_faces'], detail_status), (number, len(inputs), 'maps'))
                save(progress=True)
        finally:
            if cache is not None:
                # Hits and misses of this run in the receipt (release builds with --allow-release-reuse).
                report['pass_cache'] = cache.summary()
                print('[hidden-surface-cull] pass cache: %d maps reused, %d culled.'
                      % (report['pass_cache']['hits'], report['pass_cache']['misses']), flush=True)
        report['maps'].sort(key=lambda row: row['map'])
        # Verify all inputs again before installing anything into build staging.
        # The three checks hash every map (gigabytes): up to `jobs` workers each.
        from build_parallel import hash_existing, hash_files
        rows = report['maps']
        for row, actual in zip(rows, hash_files([maps / (row['map'] + '.bsp') for row in rows], jobs)):
            if actual != row['input_sha256']:
                raise ValueError('Staged BSP changed during hidden-surface pass: ' + row['map'])
        staged = hash_existing([candidates / (row['map'] + '.bsp') for row in rows], jobs)
        for row, actual in zip(rows, staged):
            if actual is not None and actual != row['output_sha256']:
                raise ValueError('Hidden-surface output checksum mismatch: ' + row['map'])
        for row, actual in zip(rows, staged):
            if actual is not None:
                (candidates / (row['map'] + '.bsp')).replace(maps / (row['map'] + '.bsp'))
        for row, actual in zip(rows, hash_files([maps / (row['map'] + '.bsp') for row in rows], jobs)):
            if actual != row['output_sha256']:
                raise ValueError('Installed BSP checksum mismatch: ' + row['map'])
        report.update(status='completed', map_count=len(inputs), exterior_map_count=len(names),
                      removed_stored_faces=sum(r['removed_stored_faces'] for r in report['maps']),
                      file_bytes_saved=sum(r['file_bytes_saved'] for r in report['maps']))
    except Exception as exc:
        report.update(status='failed', error=str(exc))
        raise
    finally:
        report['finished_at'] = datetime.now().astimezone().isoformat()
        save()
    return report
