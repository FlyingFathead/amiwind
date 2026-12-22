# SPDX-License-Identifier: GPL-3.0-only
"""The outer-hull check's verdict store: rows measured once, reused by content (BUILD-HULL-EARLY-CHECK-FEW-CORES-73).

The outer-hull check (tools/actor_hull_check.py) measures every actor model whose file is not its baseline's, at every
build, while the build holds every core: the v0.0.75 release measured the same 184 models its reuse source had
measured, for 153 s (190 s in its build check on 4 workers). Here a model to measure whose row was measured before
under the same key takes that row from the store instead of being measured again. The verdict is then worked out from
it exactly as from a fresh measurement (actor_hull_check.judge), so a failing row stops the build as it did when it
was measured: a failing row is stored and reused like a passing one.

The key holds everything the row and the verdict depend on:
- the model file's whole SHA-256, its kind and payload, and the two-legged flag of its mesh (a creature);
- the measuring code: what a worker runs to make a row, actor_hull_check.measure_task and everything it reaches
  (tools/outer_hull.py's measures and the tables they read), and the AMIWIND_* settings that code reads
  (pass_cache.source_digest of that function, unit_store.bake_keyed_cache); the verdict itself is worked out from the
  row by the judging build's own code every time, never stored;
- the game input lock (pass_cache.game_data_digest);
- the baseline's content, the stop mode, and every threshold (actor_hull_check.WORSE, outer_hull.LIMITS and
  CLEAR_OUT_MAX).
A row the check could not read is never stored (it is measured again next time). There is no store without the unit
cache (pass_cache.folder) or the game input lock: then every model is measured as before. The log names every reused
row by the run that measured it and its key, and every measured row as measured; the stage record
(RUN/outer-hull/<stage>.json) gives each row's source under 'row_from'. The store never writes the baseline and never
changes the stop mode.

The rows are kept in the image passes' unit cache (pass_cache.UnitCache, name VERDICT_CACHE), whose folder, rebuild
requests (--rebuild-pass) and age rules apply. This file is in no stage's key: it changes no stage output.
"""
import hashlib
import json

VERDICT_CACHE = 'actor-hull-rows'
VERDICT_FORM = 1
_STORES = {}            # the unit caches opened in this process, by folder and key options (VerdictStore.open)
_BIPED = {}             # {game data folder: {mesh: two-legged}} read in this process (biped_of)


def biped_of(data):
    """{mesh: True when a creature record using it is two-legged} of the game data DATA (outer_hull.two_legged, as
    actor_hull_check.measure reads it), read once per process."""
    data = str(data)
    if data not in _BIPED:
        import outer_hull as H
        _BIPED[data] = H.two_legged(data)
    return _BIPED[data]


def baseline_digest(baseline):
    """SHA-256 of the baseline's content (its JSON with sorted keys): part of every key."""
    return hashlib.sha256(json.dumps(baseline, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def thresholds():
    """Every threshold the row and the verdict are judged by: WORSE of the check, outer_hull.LIMITS and CLEAR_OUT_MAX."""
    import actor_hull_check as A
    import outer_hull as H
    return {'worse': A.WORSE, 'limits': H.LIMITS, 'clear_out_max': H.CLEAR_OUT_MAX}


class VerdictStore:
    """The rows of one key family (the module text). CACHE: a pass_cache.UnitCache (or an object with its key,
    load_unit and store_files); RUN: the name of the run that measures, kept with every row it stores; BIPED:
    data -> {mesh: two-legged}."""

    def __init__(self, cache, run=None, biped=biped_of):
        self.cache, self.run, self.biped = cache, run, biped

    @classmethod
    def open(cls, baseline, check_mode, run=None):
        """The store of this process's build (the image passes' unit cache and the game input lock), or None. Opened
        once per process and key options (the source digest of the measuring code takes seconds: every stage of the
        stored phase and every after:STAGE check use the one cache)."""
        try:
            from pass_cache import covered_lines, folder, game_data_digest, previous_digests, source_digest
            from unit_store import bake_keyed_cache
            game = game_data_digest()
            if game is None or folder() is None:
                return None
            import actor_hull_check
            options = {'form': VERDICT_FORM, 'game_data': game, 'baseline_sha256': baseline_digest(baseline),
                       'mode': check_mode, 'thresholds': thresholds()}
            memo = json.dumps([str(folder()), options], sort_keys=True)
            if memo not in _STORES:
                # keyed on the measuring code: what a worker runs to make a row (actor_hull_check.measure_task and
                # everything it reaches: tools/outer_hull.py's measures and the tables they read) and the AMIWIND_*
                # settings that code reads; the verdict is worked out from the row by the code of the build that
                # judges it, never stored
                # the digest's code is written out, never as *entries: the build's reuse check reads an opener's key
                # code from this call's text and stops a stage whose opener it cannot read (test_reuse_all,
                # UnitCacheOpeners.test_every_build_opener_names_its_key_code)
                entries = ((actor_hull_check.__file__, 'measure_task'),)
                _STORES[memo] = bake_keyed_cache(
                    VERDICT_CACHE, options, source_digest((actor_hull_check.__file__, 'measure_task')),
                    previous_digests(*entries),
                    (actor_hull_check.__file__,), covered_lines(*entries), entries=entries)
            cache = _STORES[memo]
        except (ImportError, OSError, ValueError) as error:
            print('  outer-hull verdict store: not opened (%s: %s); every model is measured' % (
                type(error).__name__, error), flush=True)
            return None
        return None if cache is None else cls(cache, run)

    def inputs(self, stage, task, sha, data):
        """The unit inputs of TASK (key, kind, path, payload) of STAGE, whose model file's SHA-256 is SHA."""
        key, kind, _path, payload = task
        biped = bool(self.biped(data).get(payload.get('mesh'))) if kind == 'creature' else False
        return {'entry': {'name': 'outer hull %s/%s' % (stage, key)}, 'model_sha256': sha, 'kind': kind,
                'payload': payload, 'biped': biped}

    def key(self, inputs):
        from pass_cache import input_digest
        return self.cache.key(input_digest(inputs))

    def load(self, inputs):
        """(row, the run that measured it, key) stored for INPUTS, or None (none stored, or a rebuild asked)."""
        try:
            from pass_cache import forced
            if forced(VERDICT_CACHE, inputs['entry']['name']):
                return None
        except ImportError:
            pass
        found = self.cache.load_unit(inputs)
        if found is None or not isinstance(found[0], dict) or not isinstance(found[0].get('row'), dict):
            return None
        return found[0]['row'], found[0].get('measured_in'), self.key(inputs)

    def keep(self, inputs, row):
        """Store a measured row (a failing one as much as a passing one). Never fails the check."""
        try:
            self.cache.store_files(inputs, {'row': row, 'measured_in': self.run}, {})
        except (OSError, TypeError, ValueError):
            pass


def rows_for(stage, wanted, hashes, data, jobs=None, store=None, measurer=None, log=print):
    """{key: (row or None, error, source)} of WANTED [(key, kind, path, payload)]: SOURCE is {'measured': True} or
    {'reused': key, 'measured_in': run}; a stored row is taken, the rest measured (MEASURER, default
    actor_hull_check.measure) and stored. HASHES: {key: the model file's whole SHA-256}."""
    if measurer is None:
        from actor_hull_check import measure as measurer
    reused, todo, inputs = {}, [], {}
    for task in wanted:
        if store is not None:
            inputs[task[0]] = store.inputs(stage, task, hashes[task[0]], data)
            found = store.load(inputs[task[0]])
            if found is not None:
                row, run, key = found
                reused[task[0]] = (row, None, {'reused': key, 'measured_in': run})
                continue
        todo.append(task)
    measured = measurer(todo, data, jobs)
    out = dict(reused)
    for key, (row, error) in measured.items():
        out[key] = (row, error, {'measured': True})
        if store is not None and row is not None and key in inputs:
            store.keep(inputs[key], row)
    if store is not None and reused:
        by_run = {}
        for key, (_row, _error, source) in sorted(reused.items()):
            by_run.setdefault(source['measured_in'] or 'an earlier run', []).append(source['reused'])
        for run, keys in sorted(by_run.items()):
            log('  %s: %d row(s) reused from the verdict store, measured in run %s (keys %s%s)' % (
                stage, len(keys), run, ', '.join(k[:12] for k in keys[:3]), ', ...' if len(keys) > 3 else ''))
    if measured:
        log('  %s: %d row(s) measured now%s' % (stage, len(measured), ' and stored in the verdict store'
                                                if store is not None else ' (no verdict store: nothing stored)'))
    return out
