#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The outer-hull check of the build's actor models as a check that stops the build (SEAM-STOP-MODE-FLAG-62,
ACTOR-BAKE-NO-SEAM-STOP-68; the measures: tools/outer_hull.py, docs/MODEL_REDUCTION.md section 7).

The creature library's default bake and the residents' bake ran no seam check, so models with open seams and thinned
limbs reached the image unjudged. This check reads the models a stage wrote (the actor library's creatures and NPC
library, the room batches' and the towns' residents) and compares each one with its row in the baseline
(config/outer-hull-baseline.json: the models of a release, each with its model file's SHA-256 and its outer-hull
numbers):

- a model whose file is the baseline's (the same SHA-256) is the baseline's model: it passes without a measurement;
- a model the baseline measured whose file changed is measured again and compared: a model that fails the outer-hull
  check AND is worse than its baseline row (WORSE: more new open edges, less hull, a thinner least girth, a smaller
  or larger box, more lost pieces, more of its seams open) is a regression;
- a model the baseline has no row for (new content, or one the baseline's sample left out) is counted, and measured
  only in mode fail;
- a model the check cannot read (an expansion's NPC record in the NPC library: the source is made from the base
  game's master; a creature without an idle group) is listed, never a stop.

The mode is the builder's option --actor-hull-stop (AMIWIND_ACTOR_HULL_STOP; the variable is set only for a mode other
than the default, so a default build's environment and every stage key stay as they were):
- ratchet (default): a regression stops the build, naming every model and its numbers against the baseline;
- fail: every model is measured, and every model that fails the check stops the build, baselined or not (hours for
  the residents of a full build: for a release candidate's own check, not a development build);
- warn: the same verdicts as ratchet are printed; nothing stops.

The verdicts and the rows measured are written to RUN/outer-hull/<stage>.json; `baseline` writes a new baseline from a
run (its rows, plus every creature and SAMPLE residents per stage measured where no row is saved).

The checks run as early checks of the builder (tools/build_preflight.py EARLY_CHECKS): right after each of STAGES has
passed in this build (phase after:STAGE) and, for a stage taken from an earlier run, on its stored output before the
first stage (phase stored). This file is in no stage's key: it changes no stage output.

Usage (in the shell container, the worktree's tools and src on PYTHONPATH):
  actor_hull_check.py check --run RUN --stage STAGE --data-files DIR [--mode ratchet|fail|warn] [--jobs N]
  actor_hull_check.py baseline --run RUN --data-files DIR [--rows ROWS.json ...] [--sample N] [--jobs N] --out FILE
Exit 0 = no stop, 1 = the check stops (its problems printed).
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

if __name__ == '__main__':
    # run as a command: src/ ahead of tools/ (tools/mwad.py is the command, src/mwad the package)
    for _path in (str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / 'src')):
        while _path in sys.path:
            sys.path.remove(_path)
        sys.path.insert(0, _path)

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'config' / 'outer-hull-baseline.json'
ENV = 'AMIWIND_ACTOR_HULL_STOP'
MESH_SEAM_ENV = 'AMIWIND_MESH_SEAM_STOP'
MODES = ('ratchet', 'fail', 'warn')
DEFAULT = 'ratchet'
STAGES = ('actor-library', 'chim-room-batches', 'chim-town-balmora', 'chim-town-seyda', 'chim-town-vivec_city')
ROWS = 'outer-hull'         # RUN/ROWS/<stage>.json
SHA_CHARS = 16
SAMPLE = 32                 # residents per stage the baseline measures (in the order of their key's SHA-256)
SHOWN = 12                  # models named per line of a problem
# how much worse a number may be before a failing model counts as worse than its baseline row
WORSE = {'hull': 0.005, 'least_girth': 0.02, 'extent': 0.01, 'seam_open': 0.02}
ROW_FIELDS = ('triangles', 'source_triangles', 'extent', 'least_girth', 'hull', 'open', 'lost', 'seam_gap', 'seam_open',
              'problems')


# ---------------------------------------------------------------- the builder's options

def add_options(parser):
    """--mesh-seam-stop (the bake's own seam stop, AMIWIND_MESH_SEAM_STOP) and --actor-hull-stop (this check)."""
    parser.add_argument('--mesh-seam-stop', choices=MODES, default=None,
                        help='The bake\'s own seam check of the named NPC bakes (npc_geometry.seam_stop, '
                             'config/mesh-seam-baseline.json): ratchet, fail or warn. Default: the shipped setting '
                             '(warn, or AMIWIND_MESH_SEAM_STOP when set). Part of the NPC stages\' keys')
    parser.add_argument('--actor-hull-stop', choices=MODES, default=None,
                        help='The outer-hull check of every actor model the build makes, against '
                             'config/outer-hull-baseline.json (tools/actor_hull_check.py): ratchet (default: a model '
                             'worse than its baseline stops the build), fail (every model measured, every failing one '
                             'stops: hours for a full build) or warn (printed only). In no stage key')


def export(args):
    """Set the two modes in the environment from ARGS: a given option wins over the environment; the outer-hull mode's
    variable is removed for the default, so a default build's environment is as before. Returns record(args)."""
    seam = getattr(args, 'mesh_seam_stop', None)
    if seam:
        os.environ[MESH_SEAM_ENV] = seam
    hull = getattr(args, 'actor_hull_stop', None)
    if hull:
        if hull == DEFAULT:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = hull
    return record(args)


def record(args=None):
    """The build receipt's block: both modes as this build runs them, and the baseline's file."""
    hull = getattr(args, 'actor_hull_stop', None) or mode()
    seam = getattr(args, 'mesh_seam_stop', None) or os.environ.get(MESH_SEAM_ENV, '').strip() or None
    return {'mesh_seam_stop': seam, 'actor_hull_stop': hull,
            'actor_hull_baseline': {'file': str(BASELINE.relative_to(ROOT)).replace('\\', '/'),
                                    'sha256': _file_sha(BASELINE) if BASELINE.is_file() else None},
            'rule': 'tools/actor_hull_check.py: a model worse than its baseline row stops the build (ratchet)'}


def mode():
    """AMIWIND_ACTOR_HULL_STOP: ratchet (default), fail or warn. Read here only."""
    value = os.environ.get(ENV, '').strip() or DEFAULT
    if value not in MODES:
        raise ValueError('%s must be ratchet, fail or warn' % ENV)
    return value


# ---------------------------------------------------------------- the models of a stage and the baseline

def _file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def stage_models(folder, stage):
    """[(key, kind, model path, payload)] of the actor models in a stage's output FOLDER: kind 'creature' (payload
    {'mesh'}), 'npc' (an NPC library model; payload {'ident'}: an NPC record that wears it) or 'resident' (payload
    {'appearance'}). KEY: 'creature/<mesh>', 'npc/<model key>' or 'resident/<record id>'."""
    folder = Path(folder)
    out = []
    if stage == 'actor-library':
        lib = folder / 'creature-library.json'
        if lib.is_file():
            for mesh, rec in sorted(_json(lib).get('models', {}).items()):
                if '#' in mesh or '@' in mesh or rec.get('corpse') or not rec.get('model'):
                    continue        # corpses and scaled copies: the standing model per mesh is the one judged
                path = folder / 'id1' / rec['model']
                if path.is_file():
                    out.append(('creature/' + mesh, 'creature', path, {'mesh': mesh}))
        lib = folder / 'npc-library.json'
        if lib.is_file():
            manifest = _json(lib)
            wearer = {}
            for ident, entry in sorted(manifest.get('npcs', {}).items()):
                if isinstance(entry, dict) and entry.get('key'):
                    wearer.setdefault(entry['key'], ident)
            for key, rec in sorted(manifest.get('models', {}).items()):
                path = folder / 'id1' / rec.get('model', '')
                if key in wearer and rec.get('model') and path.is_file():
                    out.append(('npc/' + key, 'npc', path, {'ident': wearer[key]}))
        return out
    for lib in (folder / 'scene' / 'room-batches-residents.json', folder / 'residents.json'):
        if not lib.is_file():
            continue
        for ident, rec in sorted(_json(lib).get('models', {}).items()):
            if not (isinstance(rec, dict) and rec.get('appearance') and rec.get('model')):
                continue
            for id1 in (folder / 'id1', lib.parent / 'id1'):
                if (id1 / rec['model']).is_file():
                    out.append(('resident/' + ident, 'resident', id1 / rec['model'], {'appearance': rec['appearance']}))
                    break
    return out


def load_baseline(path=None):
    """The baseline {'models': {stage/key: {'sha256', 'row'}}, ...}; an empty one when the file is missing."""
    path = Path(path or BASELINE)
    if not path.is_file():
        return {'format': 1, 'models': {}, 'missing': str(path)}
    data = _json(path)
    if data.get('format') != 1 or not isinstance(data.get('models'), dict):
        raise ValueError('%s: not an outer-hull baseline of format 1' % path)
    return data


def measure_code():
    """The SHA-256 (first SHA_CHARS) of the measuring code, tools/outer_hull.py: a baseline measured with another
    version compares numbers of another rule (the check says so)."""
    return _file_sha(Path(__file__).resolve().parent / 'outer_hull.py')[:SHA_CHARS]


def summary(row):
    """The numbers of an outer_hull row the baseline keeps (lost pieces as a count, problems as a count)."""
    out = {k: row[k] for k in ROW_FIELDS if k in row}
    out['lost'] = len(row.get('lost') or ())
    out['problems'] = len(row.get('problems') or ())
    out['extent'] = [round(float(e), 3) for e in row.get('extent', ())]
    for k in ('hull', 'least_girth', 'seam_gap', 'seam_open'):
        if k in out:
            out[k] = round(float(out[k]), 4)
    return out


def worse(new, old):
    """[reason] a measured row NEW (summary) is worse than the baseline's OLD: only when NEW fails the check."""
    if not new.get('problems'):
        return []
    out = []
    if new.get('open', 0) > old.get('open', 0):
        out.append('new open edges %d (baseline %d)' % (new['open'], old.get('open', 0)))
    if new.get('hull', 1.0) < old.get('hull', 1.0) - WORSE['hull']:
        out.append('hull %.1f %% (baseline %.1f %%)' % (100 * new['hull'], 100 * old['hull']))
    if new.get('least_girth', 1.0) < old.get('least_girth', 1.0) - WORSE['least_girth']:
        out.append('least girth %.2f (baseline %.2f)' % (new['least_girth'], old['least_girth']))
    ne, oe = new.get('extent') or [1.0], old.get('extent') or [1.0]
    if min(ne) < min(oe) - WORSE['extent'] or max(ne) > max(oe) + WORSE['extent']:
        out.append('extent %s (baseline %s)' % ('/'.join('%.2f' % e for e in ne), '/'.join('%.2f' % e for e in oe)))
    if new.get('lost', 0) > old.get('lost', 0):
        out.append('%d lost pieces (baseline %d)' % (new['lost'], old.get('lost', 0)))
    if new.get('seam_open', 0.0) > old.get('seam_open', 0.0) + WORSE['seam_open']:
        out.append('%.0f %% of the seams open (baseline %.0f %%)' % (100 * new['seam_open'], 100 * old['seam_open']))
    return out


# ---------------------------------------------------------------- measuring (the process pool's worker)

_SOURCES = {}


def measure_task(task):
    """Worker: (key, summary row or None, error) of one model: task (key, kind, model path, payload, data, biped)."""
    key, kind, path, payload, data, biped = task
    import outer_hull as H
    try:
        raw = Path(path).read_bytes()
        if kind == 'creature':
            row = H.check_creature(data, payload['mesh'], raw, None, biped)
        else:
            if data not in _SOURCES:
                _SOURCES[data] = H.NpcSource(data)
            source = _SOURCES[data]
            appearance = payload.get('appearance') or source.appearance(payload['ident'])
            row = H.check_npc(source, appearance, raw)
        return key, summary(row), None
    except Exception as error:  # noqa: BLE001 (a model the check cannot read is listed with its reason)
        return key, None, '%s: %s' % (type(error).__name__, str(error)[:300])


def measure(tasks, data, jobs=None):
    """{key: (summary row or None, error)} of TASKS [(key, kind, path, payload)], in parallel, largest file first."""
    if not tasks:
        return {}
    from build_jobs import resolve_jobs
    from build_parallel import ordered_map
    biped = {}
    if any(kind == 'creature' for _, kind, _, _ in tasks):
        import outer_hull as H
        biped = H.two_legged(data)
    items = [(key, kind, str(path), payload, str(data), bool(biped.get(payload.get('mesh'))))
             for key, kind, path, payload in tasks]
    workers = max(1, min(resolve_jobs(jobs), len(items)))
    return {key: (row, error) for key, row, error in
            ordered_map(measure_task, items, workers, cost=lambda item: os.path.getsize(item[2]))}


# ---------------------------------------------------------------- the verdict of one stage

def judge(stage, folder, data, check_mode=None, baseline=None, jobs=None, log=print, measurer=None, store=None,
          run=None):
    """(problems, record) of STAGE's models in FOLDER against BASELINE in CHECK_MODE (mode()): problems stop the
    build (none in warn); record {'counts', 'models': {key: {'sha256', 'verdict', 'row'?, 'row_from'?}}, ...}.
    STORE: the verdict store (tools/actor_hull_store.py, BUILD-HULL-EARLY-CHECK-FEW-CORES-73): None = the build's
    own (VerdictStore.open: none without the unit cache or the game input lock), False = none, every row measured;
    a stored row is judged exactly as a measured one. RUN: the name of the run measuring, kept with what it stores."""
    # The store lives in its own module, imported here: tools/actor_methods.py (the actor-methods stage) reaches
    # measure() of this file, so this file's import-time code and measure() stay as they are and key no stage anew.
    import actor_hull_store
    check_mode = check_mode or mode()
    baseline = load_baseline() if baseline is None else baseline
    rows = baseline.get('models', {})
    entries = stage_models(folder, stage)
    # every model file hashed on the pool's threads, not one after another in this process
    # (BUILD-HULL-EARLY-CHECK-FEW-CORES-73: 2618 files in the v0.0.75 release); the same digests
    from build_parallel import hash_files
    hashes = dict(zip([key for key, _, _, _ in entries],
                      hash_files([str(path) for _, _, path, _ in entries], jobs))) if entries else {}
    models, wanted, unread = {}, [], {}
    for key, kind, path, payload in entries:
        sha = hashes[key][:SHA_CHARS]
        base = rows.get(stage + '/' + key)
        entry = {'sha256': sha, 'kind': kind}
        if base and base.get('sha256') == sha:
            entry['verdict'] = 'unchanged'
            if check_mode == 'fail' and base.get('row') is None:
                wanted.append((key, kind, path, payload))
        elif base and base.get('row') is not None:
            entry['verdict'] = 'changed'
            wanted.append((key, kind, path, payload))
        else:
            entry['verdict'] = 'not in the baseline' if base is None else 'changed, no baseline row'
            if check_mode == 'fail':
                wanted.append((key, kind, path, payload))
        models[key] = entry
    if store is None and wanted:      # opened only when a model is to be measured (its code digest takes seconds)
        store = actor_hull_store.VerdictStore.open(baseline, check_mode, run)
    found = actor_hull_store.rows_for(stage, wanted, hashes, data, jobs, store or None, measurer or measure, log)
    measured = {key: (row, error) for key, (row, error, _source) in found.items()}
    regressions, failing, worse_keys = [], [], set()
    for key, (row, error) in sorted(measured.items()):
        models[key]['row_from'] = found[key][2]       # measured now, or reused: its key and the run that measured it
        if row is None:
            unread[key] = error
            models[key]['verdict'] += ', unread'
            continue
        models[key]['row'] = row
        base = rows.get(stage + '/' + key) or {}
        reasons = worse(row, base['row']) if base.get('row') else []
        if reasons:
            regressions.append('%s: %s' % (key, ', '.join(reasons)))
            worse_keys.add(key)
            models[key]['verdict'] = 'worse'
        if row.get('problems'):
            failing.append(key)
    for key, entry in models.items():
        base = rows.get(stage + '/' + key) or {}
        if check_mode == 'fail' and entry['verdict'] == 'unchanged' and (base.get('row') or {}).get('problems'):
            failing.append(key)
    counts = {}
    for entry in models.values():
        counts[entry['verdict']] = counts.get(entry['verdict'], 0) + 1
    reused = sum(1 for _row, _error, source in found.values() if 'reused' in source)
    log('  %s: %d actor models: %s; %d measured%s, %d failing the outer-hull check, %d worse than the baseline (%s)' % (
        stage, len(models), ', '.join('%d %s' % (n, v) for v, n in sorted(counts.items())) or 'none',
        len(measured) - reused, ', %d reused verdict row(s)' % reused if reused else '', len(failing),
        len(regressions), check_mode))
    if measured and baseline.get('measured_with') not in (None, measure_code()):
        log('  %s: the baseline was measured with another version of tools/outer_hull.py (%s, now %s): write a new '
            'baseline (tools/actor_hull_check.py baseline) when the measures changed' % (
                stage, baseline.get('measured_with'), measure_code()))
    problems = []
    if regressions:
        problems.append('%s: %d actor model(s) worse than their row in %s (the outer-hull check, tools/outer_hull.py): '
                        '%s; fix the change that made them, or write a new baseline when it is meant '
                        '(tools/actor_hull_check.py baseline)' % (stage, len(regressions), baseline.get('release') or
                                                                  'the baseline', '; '.join(regressions[:SHOWN])))
    if check_mode == 'fail':
        rest = sorted(set(failing) - worse_keys)
        if rest:
            problems.append('%s: %d actor model(s) fail the outer-hull check (mode fail): %s' % (
                stage, len(rest), ', '.join(rest[:SHOWN])))
    if unread:
        # listed, never a stop: the check cannot read every source yet (an expansion's NPC record in the NPC library,
        # a creature without an idle group), and a model it cannot read is not a model it found worse
        log('  %s: %d model(s) the check could not read: %s' % (
            stage, len(unread), '; '.join('%s (%s)' % kv for kv in sorted(unread.items())[:SHOWN])))
    record = {'stage': stage, 'mode': check_mode, 'baseline': baseline.get('release'), 'counts': counts,
              'measured': len(measured), 'failing': sorted(set(failing)), 'worse': regressions, 'unread': unread,
              'models': models}
    if check_mode == 'warn':
        for line in problems:
            log('  %s (warn: the build goes on)' % line)
        problems = []
    return problems, record


def _data_files(context, run=None):
    from actor_early_checks import _data_files as data_of
    found = data_of(context, run)
    if found is None and os.environ.get('AMIWIND_DATA_FILES'):
        found = Path(os.environ['AMIWIND_DATA_FILES'])
    return found


def stored(context):
    """Phase stored: STAGES this build takes from an earlier run, on their stored output, before the first stage.
    The stages share one worker pool (build_parallel.stage_pool): a worker's first NPC model costs 26 to 34 s, every
    later one 1.5 to 3 s, and a pool per stage paid that first model again for every stage
    (BUILD-HULL-EARLY-CHECK-FEW-CORES-73)."""
    from build_parallel import stage_pool
    problems = []
    run = Path(context.run).name if context.run is not None else None
    with stage_pool(None, 'actor outer hull'):
        for stage in STAGES:
            if stage not in context.steps:
                continue
            source = context.reused.get(stage)
            if source is None:
                context.log('  %s: made by this build; its actor models are checked the moment it has passed' % stage)
                continue
            data = _data_files(context, source)
            if data is None:
                return ['no game data folder to read the actor models\' sources from (--data-files)']
            found, _ = judge(stage, Path(source) / stage, data, log=context.log, run=run)
            problems += ['the %s output this build takes from %s: %s' % (stage, Path(source).name, p) for p in found]
    return problems


def after(context):
    """Phase after:STAGE: the actor models STAGE has just made, on its output in the run folder; the verdicts are
    written to RUN/outer-hull/<stage>.json."""
    stage = context.phase.split(':', 1)[1]
    run = Path(context.run)
    data = _data_files(context, run)
    if data is None:
        return ['no game data folder to read the actor models\' sources from (the run\'s build-state.json data_files)']
    problems, record = judge(stage, run / stage, data, log=context.log, run=run.name)
    out = run / ROWS / ('%s.json' % stage)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return problems


# ---------------------------------------------------------------- a new baseline

def _sampled(keys, sample):
    return set(sorted(keys, key=lambda k: hashlib.sha256(k.encode('utf-8')).hexdigest())[:sample])


def write_baseline(run, data, out, rows_files=(), sample=SAMPLE, jobs=None, release=None, log=print):
    """The baseline of a build RUN: every creature and SAMPLE residents per stage (the NPC library's models counted as
    one stage), each with its file's SHA-256 and its row: from the run's own RUN/outer-hull/*.json, then ROWS_FILES
    (tools/outer_hull.py library --json, keyed by mesh or record id), the rest measured. Writes OUT; returns it."""
    run = Path(run)
    saved = {}
    for path in sorted((run / ROWS).glob('*.json')):
        record = _json(path)
        for key, entry in record.get('models', {}).items():
            if entry.get('row'):
                saved[(record['stage'], key, entry['sha256'])] = entry['row']
    given = {}
    for path in rows_files:
        for name, row in _json(path).get('rows', {}).items():
            given[name] = (summary(row), row.get('model'))
    models, wanted = {}, []
    for stage in STAGES:
        entries = stage_models(run / stage, stage)
        if not entries:
            continue
        kinds = {}
        for key, kind, _path, _payload in entries:
            kinds.setdefault(kind, []).append(key)
        keep = set(kinds.get('creature', ()))
        for kind in ('npc', 'resident'):
            keep |= _sampled(kinds.get(kind, ()), sample)
        for key, kind, path, payload in entries:
            if key not in keep:
                continue
            sha = _file_sha(path)[:SHA_CHARS]
            row = saved.get((stage, key, sha))
            if row is None:
                # a row of the library check, only when it names this very file (its 'model': under the run)
                row, model = given.get(key.split('/', 1)[1], (None, None))
                if model != Path(path).relative_to(run).as_posix():
                    row = None
            models[stage + '/' + key] = {'sha256': sha, 'row': row}
            if row is None:
                wanted.append((stage, (key, kind, path, payload)))
    log('baseline: %d models kept, %d rows saved or given, %d to measure' % (
        len(models), len(models) - len(wanted), len(wanted)), flush=True)
    for stage in sorted({s for s, _ in wanted}):
        found = measure([t for s, t in wanted if s == stage], data, jobs)
        for key, (row, error) in found.items():
            if row is None:
                log('baseline: %s/%s not measured (%s): left out' % (stage, key, error), flush=True)
                models.pop(stage + '/' + key, None)
            else:
                models[stage + '/' + key]['row'] = row
    result = {'format': 1, 'release': release or run.name, 'run': run.name, 'sample': sample,
              'measured_with': measure_code(),
              'rule': 'tools/actor_hull_check.py: a model whose file is the baseline\'s passes; a measured model that '
                      'fails the outer-hull check and is worse than its row here stops the build (ratchet)',
              'worse': WORSE, 'models': dict(sorted(models.items()))}
    Path(out).write_text(json.dumps(result, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    c = sub.add_parser('check', help="one stage of a build run against the baseline")
    c.add_argument('--run', type=Path, required=True)
    c.add_argument('--stage', choices=STAGES, required=True)
    c.add_argument('--data-files', type=Path, required=True)
    c.add_argument('--mode', choices=MODES)
    c.add_argument('--baseline', type=Path)
    c.add_argument('--jobs', type=int)
    b = sub.add_parser('baseline', help='a new baseline from a build run')
    b.add_argument('--run', type=Path, required=True)
    b.add_argument('--data-files', type=Path, required=True)
    b.add_argument('--rows', type=Path, action='append', default=[])
    b.add_argument('--sample', type=int, default=SAMPLE)
    b.add_argument('--jobs', type=int)
    b.add_argument('--release')
    b.add_argument('--out', type=Path, required=True)
    a = p.parse_args(argv)
    from mwad.paths import resolve_data_files
    data = resolve_data_files(a.data_files)
    if a.command == 'baseline':
        result = write_baseline(a.run, data, a.out, a.rows, a.sample, a.jobs, a.release)
        print('baseline: %d models written to %s' % (len(result['models']), a.out))
        return 0
    problems, _ = judge(a.stage, a.run / a.stage, data, a.mode, load_baseline(a.baseline), a.jobs)
    for line in problems:
        print('STOP: ' + line)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
