#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The memory a build needs, checked in its first minute (BUILD-TESTER-32GB-OOM-67, BUILD-CHIM-MAIN-MEMORY-46).

A tester's 32 GB machine built every version after v0.0.66 for about two days and then stopped for memory, and fewer
workers (-j) no longer helped. Nothing said so at the start: the resource plan, which comes after the reuse check, let a
full build below its need run "anyway". The maintainer (3 December 2026): a check in the builder's first minute that
reads the memory the build has and the stages' measured peaks, and says at once what will happen (a low-memory mode) or
refuses with the real figure, never a stop after two days.

The figures. config/build-memory.json holds the stage peaks of the newest from-scratch build of the whole game
(`memory_need.py ship RUN` writes it from a passing run): per stage its peak (its process tree), its largest single
process (as a rule its main process), the most workers it ran, its time, its CPU time and when it started; and the
build's own peak. A workspace's own earlier full builds (cache/resource-history.jsonl) raise a stage's figures where
they measured more since the shipped figure was measured, by the resource plan's rules (own_rows: the newest five of
each stage; a measurement of the shipped figure's day or before is left out, BUILD-MEMNEED-STALE-HISTORY-72).

The need. A stage holds its largest process plus one worker's memory per worker; the build plans with HEADROOM (80 %)
of its memory, as the resource plan does (tools/resource_plan.py). Per stage, at this build's workers and on one:

  at speed    largest process + workers x one worker's memory
  at least    largest process + one worker

and one decision for the build:

  OK          every stage fits at this build's workers;
  LOW MEMORY  every stage fits on one worker at least, some on fewer workers than planned: the build runs, slower; each
              such stage is named with its workers and its expected time on a first build (from its measured time and
              CPU time), and the resource plan runs memory-heavy stages one after another;
  SWAP        a stage needs more than the memory on one worker and fits with the swap: it runs on one worker and swaps,
              much slower;
  SHORT       a stage does not fit even with the swap: a build that runs it stops for memory in it. A first build (no
              passing build in the build folder) is refused here, at once, with the figures and what to change; in a
              build folder that holds a passing build the stage may be taken back whole, so the check warns and the
              resource plan, after the reuse check, refuses the build if the stage must run.

Every decision is one "WARN memory:" line, printed, recorded in build-state.json (memory_preflight) and listed in
build-summary.md (tools/build_digest.py). --resource-check warn builds anyway, --resource-check off skips the check;
AMIWIND_MEMORY_CHECK=off too (the test suite's workspaces). A MiniWind or a partial world (--chim-regions) is not the
whole game: the figures do not apply, and the resource plan checks it after the reuse check.

Where it runs: tools/build.py right after the options are read, beside the free space check (tools/disk_need.py);
--check and --plan print it without stopping.

    python3 tools/memory_need.py check [--memory-gb G] [--swap-gb S] [--jobs N] [--workspace DIR]
    python3 tools/memory_need.py ship RUN    (a passing from-scratch run's figures to config/build-memory.json)
"""
import argparse
import datetime
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIGURE_FILE = ROOT / 'config' / 'build-memory.json'
SCHEMA = 'amiwind-build-memory-1'
SWITCH_ENV = 'AMIWIND_MEMORY_CHECK'
PREFIX = 'WARN memory: '
ISSUE = 'BUILD-TESTER-32GB-OOM-67'
HELP = 'docs/LINUX_BUILD.md, "How much memory a build needs"'
GIB = float(1 << 30)
MIB = float(1 << 20)
MIN_STAGE_BYTES = 1 << 30           # stages under 1 GiB are left out of the shipped figures
SWAP_STEP_GIB = 4                   # swap advice in whole steps of this
VERDICTS = ('ok', 'low-memory', 'swap', 'short', 'unknown')
# tools/build.py modes that build nothing: no check; PREVIEW modes print it without stopping
SETUP_ONLY = ('dry_run', 'host_plan', 'install_dependencies', 'install_sdk', 'versions', 'check_inputs',
              'layout_selftest', 'estimate_world')
PREVIEW = ('check', 'plan')
PRERENDERED_ACTIONS = ('list', 'verify', 'prune')


def gib(value):
    return '%.1f GiB' % (float(value or 0) / GIB)


def duration(seconds):
    if seconds is None:
        return '?'
    seconds = int(round(seconds))
    if seconds >= 3600:
        return '%d h %02d min' % (seconds // 3600, seconds % 3600 // 60)
    return '%d min %02d s' % (seconds // 60, seconds % 60)


def _num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def headroom():
    from resource_plan import HEADROOM
    return HEADROOM


# --------------------------------------------------------------------------
# The figures

def reference(path=None):
    """The shipped figures (config/build-memory.json, through tools/build_failure.py, their one reader); {} when they
    cannot be read."""
    from build_failure import reference_memory
    return reference_memory(path)


def own_rows(workspace, ref=None, sources=None):
    """({stage: [measurement]}, {stage: [measurement]}): this build folder's earlier FULL builds' measurements
    (cache/resource-history.jsonl) that may raise the shipped figures REF, and the ones left out, by the resource
    plan's own rules (tools/resource_plan.py; BUILD-MEMNEED-STALE-HISTORY-72):

    - the newest HISTORY_ROWS of each stage (resource_plan.history_rows, the plan's history rule), plausible-capped;
      a MiniWind's rows are not like for like;
    - with SOURCES ({stage: sources_digest} of the build), a stage's rows count only when measured with its source,
      else its newest row, with the shipped figure's memory when that is as new (resource_plan.newest_figures,
      BUILD-MEMPLAN-CHIM-5-OF-22-68);
    - without them (the first minute: the stages' sources are worked out later, in the reuse check), a row measured on
      or before the day the stage's shipped figure was measured (its run's date) is left out: the shipped figure was
      measured on that source or a newer one. It is the comparison newest_figures makes between the reference and the
      newest run (the shipped figure wins when it is as new). A row of a later day still raises it: more memory
      measured on this machine since is real. A row whose day is not known counts as older.

    Before this rule every full row of the folder counted, so a stage kept the largest figure it ever measured: the
    outdoor world stage's 24-25 GiB main process of v0.0.59 to v0.0.68, after it was brought to 6.7 GiB in v0.0.72."""
    if not workspace:
        return {}, {}
    import resource_plan as rp
    scopes = {}

    def full(rows_by_stage):
        return {stage: [rp.plausible(r) for r in rows if r.get('scope') == 'full']
                for stage, rows in rows_by_stage.items()}
    every = {stage: rows for stage, rows in full(rp.history_rows(workspace, scopes, newest=None)).items() if rows}
    kept = {stage: rows for stage, rows in full(rp.history_rows(workspace, scopes)).items() if rows}
    refs = rp.reference_rows(ref)
    decided = set()
    if sources:
        kept, _notes = rp.newest_figures(kept, sources, 'full', refs)
        decided = {stage for stage in kept if sources.get(stage)}
        # a stage whose source changed keeps its newest row, with the shipped figure's memory when that is as new
        # ('memory_from'): that is the shipped figure itself (rounded to 0.1 MiB), not a measurement of this folder
        kept = {stage: [r for r in rows if not r.get('memory_from')] for stage, rows in kept.items()}
    for stage, rows in list(kept.items()):
        if stage in decided or stage not in refs:
            continue
        day = rp._day(refs[stage])
        kept[stage] = [r for r in rows if rp._day(r) > day]
    counted = {stage: rows for stage, rows in kept.items() if rows}
    left = {}
    for stage, rows in every.items():
        mine = counted.get(stage) or []
        gone = [r for r in rows if not any(r.get('run') == m.get('run') and r.get('when') == m.get('when')
                                           for m in mine)]
        if gone:
            left[stage] = gone
    return counted, left


def stage_figures(ref, workspace=None, sources=None):
    """{stage: {'largest', 'worker', 'workers', 'peak', 'wall', 'cpu', 'start', 'source'}} (bytes, seconds): the
    reference build's figures, each raised where this build folder's own earlier full builds measured more since
    (own_rows: the newest of each stage, measured after the shipped figure; the larger of the two, as the free space
    check takes the larger of the shipped and the local figure). A stage whose left-out measurements held more says so
    in 'left_out' ({'largest', 'worker', 'rows'}), printed as one line."""
    short = str(ref.get('measured_in_short') or ref.get('measured_in') or ref.get('build') or 'the reference build')
    found = {}
    for name, row in (ref.get('stages') or {}).items():
        try:
            peak = int(row['peak_bytes'])
            largest = int(row.get('largest_process_bytes') or peak)
            workers = max(1, int(row.get('workers') or 1))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        peak = max(peak, largest)
        found[str(name)] = {'largest': largest, 'worker': (peak - largest) / float(workers), 'workers': workers,
                            'peak': peak, 'wall': _num(row.get('wall_seconds')), 'cpu': _num(row.get('cpu_seconds')),
                            'start': _num(row.get('start_seconds')),
                            'source': 'measured in ' + str(row.get('memory_in_short') or short),
                            'shipped': str(row.get('memory_in_short') or short)}
    counted, left = own_rows(workspace, ref, sources)
    for name, rows in counted.items():
        for row in rows:
            largest, worker = float(row.get('largest_mib') or 0) * MIB, float(row.get('worker_mib') or 0) * MIB
            mine = found.get(name)
            if mine is None:
                jobs = max(1, int(row.get('jobs') or 1))
                found[name] = {'largest': largest, 'worker': worker, 'workers': jobs, 'peak': largest + jobs * worker,
                               'wall': None, 'cpu': None, 'start': None,
                               'source': 'measured in an earlier build of this build folder'}
            elif largest > mine['largest'] or worker > mine['worker']:
                mine.update(largest=max(largest, mine['largest']), worker=max(worker, mine['worker']),
                            source='measured in an earlier build of this build folder (more than %s)' % (
                                mine.get('shipped') or short))
    for name, rows in left.items():
        mine = found.get(name)
        if mine is None:
            continue
        largest = max(float(r.get('largest_mib') or 0) * MIB for r in rows)
        worker = max(float(r.get('worker_mib') or 0) * MIB for r in rows)
        if largest > mine['largest'] or worker > mine['worker']:
            mine['left_out'] = {'largest': largest, 'worker': worker, 'rows': len(rows)}
    return {name: f for name, f in found.items() if f['largest'] + f['worker'] >= MIN_STAGE_BYTES}


def stage_wall(figure, workers):
    """The stage's expected wall seconds on WORKERS on a first build, from its measured time and CPU time (Amdahl's
    law as tools/resource_plan.py _wall), or None without them."""
    if not figure.get('wall') or not figure.get('cpu'):
        return None
    from resource_plan import _wall
    return _wall({'ref_wall': figure['wall'], 'ref_jobs': figure['workers'],
                  'ref_cores': figure['cpu'] / figure['wall']}, max(1, int(workers)))


def warm(workspace):
    """True when the build folder holds a passing build (tools/disk_need.py warm): stages may be taken back whole."""
    if not workspace:
        return False
    try:
        import disk_need
        return disk_need.warm(workspace)
    except Exception:  # noqa: BLE001 - not known counts as a first build
        return False


# --------------------------------------------------------------------------
# The decision

def assess(figures, got, jobs, ref=None, is_warm=False):
    """The check's document: {'verdict', 'memory', 'swap', 'room', 'room_swap', 'jobs', 'stages': [row], 'need_full',
    'need_one', 'stage', 'warm', 'warnings': [{'key', 'stages', 'text'}], 'lines'}. GOT: tools/resource_plan.py
    limits() (memory_bytes, swap_bytes and their sources); JOBS: this build's workers. Never raises on odd figures."""
    ref = ref or {}
    share = headroom()
    memory = got.get('memory_bytes') or 0
    swap = got.get('swap_bytes') or 0
    jobs = max(1, int(jobs or 1))
    doc = {'schema': 'amiwind-memory-check-1', 'verdict': 'unknown', 'memory': memory,
           'memory_source': got.get('memory_source'), 'swap': swap, 'swap_source': got.get('swap_source'),
           'headroom': share, 'room': memory * share, 'room_swap': (memory + swap) * share, 'jobs': jobs,
           'warm': bool(is_warm), 'build': ref.get('build'), 'measured_in': ref.get('measured_in_short'),
           'build_peak': _num(ref.get('build_peak_bytes')), 'stages': [], 'warnings': [], 'lines': [],
           'left_out': {name: f['left_out'] for name, f in sorted((figures or {}).items()) if f.get('left_out')}}
    if not memory or not figures:
        doc['lines'].append('Memory: not checked (%s)' % ('the memory the build has could not be read' if not memory
                                                          else 'no measured figures: config/build-memory.json'))
        return doc
    room, room_swap = doc['room'], doc['room_swap']
    for name, f in sorted(figures.items()):
        planned = jobs if f['workers'] > 1 else 1
        one = f['largest'] + f['worker']
        full = f['largest'] + planned * f['worker']
        if f['worker'] > 0:
            fit = int((room - f['largest']) // f['worker']) if room > f['largest'] else 0
        else:
            fit = planned if room >= f['largest'] else 0
        doc['stages'].append({'stage': name, 'largest': int(f['largest']), 'worker': int(f['worker']),
                              'planned': planned, 'workers': max(0, min(planned, fit)), 'one': int(one),
                              'full': int(full), 'source': f['source'],
                              'wall': stage_wall(f, max(1, min(planned, fit))), 'full_wall': stage_wall(f, planned),
                              'start': f.get('start'), 'one_process': f['largest'] >= 0.5 * full})
    top = max(doc['stages'], key=lambda r: (r['one'], r['stage']))
    doc['need_full'] = max(r['full'] for r in doc['stages'])
    doc['need_one'] = top['one']
    doc['stage'] = top['stage']
    if doc['need_full'] <= room:
        doc['verdict'] = 'ok'
    elif top['one'] <= room:
        doc['verdict'] = 'low-memory'
    elif top['one'] <= room_swap:
        doc['verdict'] = 'swap'
    else:
        doc['verdict'] = 'short'
    doc['lines'] = lines(doc)
    return doc


def _warn(doc, key, stages, text):
    doc['warnings'].append({'key': key, 'stages': list(stages), 'text': PREFIX + text})
    return PREFIX + text


def advised(doc):
    """(memory GiB, swap GiB) that let the largest stage run on one worker: the memory alone, or the swap to add to
    the memory the build has (whole SWAP_STEP_GIB)."""
    total = doc['need_one'] / doc['headroom']
    memory = int(math.ceil(total / GIB))
    more = max(0.0, total - doc['memory'] - doc['swap']) / GIB
    return memory, max(SWAP_STEP_GIB, int(math.ceil(more / SWAP_STEP_GIB) * SWAP_STEP_GIB))


def lines(doc):
    """The printed lines; the WARN lines are also in doc['warnings']."""
    by = {r['stage']: r for r in doc['stages']}
    top = by[doc['stage']]
    biggest = max(doc['stages'], key=lambda r: (r['full'], r['stage']))
    out = ['Memory: the build has %s (%s) and %s of swap (%s); it plans with %d %% of the memory, %s.' % (
               gib(doc['memory']), doc['memory_source'] or '?', gib(doc['swap']), doc['swap_source'] or '?',
               round(doc['headroom'] * 100), gib(doc['room'])),
           'Memory: a full build of the whole game needs about %s at %d workers (%s: its largest process %s and %d '
           'workers of %s each) and at least %s of memory, or of memory and swap together (%s on one worker: %s and '
           'one worker %s), %s%s.' % (
               gib(biggest['full'] / doc['headroom']), doc['jobs'], biggest['stage'], gib(biggest['largest']),
               biggest['planned'], gib(biggest['worker']), gib(doc['need_one'] / doc['headroom']), top['stage'],
               gib(top['largest']), gib(top['worker']), top['source'],
               # the whole build's peak is the from-scratch build's, whichever run a stage's own figures come from
               '; %s\'s memory in use peaked at %s, the file cache not counted' % (
                   doc.get('measured_in') or 'the reference build', gib(doc['build_peak']))
               if doc.get('build_peak') else '')]
    if doc.get('left_out'):
        # BUILD-MEMNEED-STALE-HISTORY-72: older measurements of this build folder that held more, and why they do not
        # count (own_rows)
        from resource_plan import HISTORY_ROWS
        held = []
        for name, row in doc['left_out'].items():
            if name not in by:
                continue
            mine = by[name]
            # what the old figures would have added to the stage at this build's workers
            more = (max(0.0, row['largest'] - mine['largest'])
                    + mine['planned'] * max(0.0, row['worker'] - mine['worker']))
            parts = ['%s in one process' % gib(row['largest'])] if row['largest'] > mine['largest'] else []
            parts += ['%s a worker' % gib(row['worker'])] if row['worker'] > mine['worker'] else []
            held.append((-more, name, '%s (up to %s; %d not counted)' % (name, ' and '.join(parts), row['rows'])))
        held.sort()
        if held:
            out.append('Memory: not counted: this build folder\'s measurements of the day of the shipped figures or '
                       'before, and those older than a stage\'s newest %d (BUILD-MEMNEED-STALE-HISTORY-72); they held '
                       'more for %s%s.' % (HISTORY_ROWS, ', '.join(text for _, _, text in held[:3]),
                                           ' and %d more stage%s' % (len(held) - 3, '' if len(held) == 4 else 's')
                                           if len(held) > 3 else ''))
    verdict = doc['verdict']
    if verdict == 'ok':
        out.append('Memory: OK: every stage fits at %d workers.' % doc['jobs'])
        return out
    slower = [r for r in doc['stages'] if 0 < r['workers'] < r['planned']]
    if verdict == 'low-memory':
        for r in sorted(slower, key=lambda r: -(r['full'])):
            out.append(_warn(doc, 'low-memory:%s' % r['stage'], (r['stage'],),
                             'low-memory mode: %s runs on %d of %d workers (%s and %s a worker, %s)%s' % (
                                 r['stage'], r['workers'], r['planned'], gib(r['largest']), gib(r['worker']),
                                 r['source'], '; on a first build about %s instead of %s' % (
                                     duration(r['wall']), duration(r['full_wall']))
                                 if r['wall'] and r['full_wall'] and r['wall'] > r['full_wall'] else '')))
        out.append(_warn(doc, 'low-memory', [r['stage'] for r in slower],
                         'low-memory mode: the build runs, slower; memory-heavy stages run one after another and '
                         'the resource plan names each change after the reuse check (more memory: about %s runs '
                         'every stage at %d workers)' % (gib(doc['need_full'] / doc['headroom']), doc['jobs'])))
        return out
    how = ('%s needs at least %s on one worker (its largest process %s and one worker %s, %s), more than the %s the '
           'build plans with' % (top['stage'], gib(top['one']), gib(top['largest']), gib(top['worker']), top['source'],
                                 gib(doc['room'])))
    one = ('fewer workers (-j) do not help: one process holds its memory' if top['one_process']
           else 'fewer workers (-j) do not help: the figure is for one worker')
    if verdict == 'swap':
        out.append(_warn(doc, 'swap:%s' % top['stage'], (top['stage'],),
                         '%s; with %s of swap counted it fits: it runs on one worker and swaps, much slower%s; %s' % (
                             how, gib(doc['swap']), ' (on a first build about %s on one worker before any swapping, '
                             'instead of %s)' % (duration(top['wall']), duration(top['full_wall']))
                             if top['wall'] and top['full_wall'] else '', one)))
        return out
    memory, swap = advised(doc)
    out.append(_warn(doc, 'short:%s' % top['stage'], (top['stage'],),
                     '%s, even with %s of swap counted: a build that runs %s stops for memory in it; %s. Give the '
                     'build at least %d GiB of memory or add about %d GiB of swap (%s)' % (
                         how, gib(doc['swap']), top['stage'], one, memory, swap, HELP)))
    if doc['warm']:
        out.append(_warn(doc, 'short-warm', (top['stage'],),
                         'this build folder holds a passing build: if %s is taken back whole this build does not run '
                         'it; the resource plan, after the reuse check, refuses the build if it must' % top['stage']))
    return out


def refusal(doc):
    """The message a first build stops with when a stage cannot fit even with the swap."""
    top = next(r for r in doc['stages'] if r['stage'] == doc['stage'])
    memory, swap = advised(doc)
    start = (' It would stop there after the stages before it (in %s it started %s into the build, on %d workers).'
             % (doc.get('measured_in') or 'the reference build', duration(top['start']), top['planned'])
             if top.get('start') else '')
    return ('Build stopped before any work: not enough memory for the stage %s (%s):\n'
            '  It needs at least %s of memory, or of memory and swap together: its largest process held %s and one '
            'worker %s (%s), and the build plans with %d %% of what it has. This build has %s (%s) and %s of swap '
            '(%s).%s\n'
            '  %s\n'
            '  Fix: give the build at least %d GiB of memory (Docker --memory, the memory setting of Docker Desktop, '
            'WSL 2 memory= in .wslconfig) or add about %d GiB of swap, then run the same command again. '
            '--resource-check warn builds anyway (it will very likely stop in %s).\n'
            '  Help: %s\n' % (
                top['stage'], ISSUE, gib(doc['need_one'] / doc['headroom']), gib(top['largest']), gib(top['worker']),
                top['source'], round(doc['headroom'] * 100), gib(doc['memory']), doc['memory_source'] or '?',
                gib(doc['swap']), doc['swap_source'] or '?', start,
                'Fewer workers (-j) do not help: one process holds its memory.' if top['one_process']
                else 'Fewer workers (-j) do not help: the figure is for one worker.',
                memory, swap, top['stage'], HELP))


def record(doc):
    """What the build keeps of the check (build-state.json memory_preflight; tools/build_digest.py lists its WARN
    lines): the decision and the figures, no stage table."""
    if not doc:
        return None
    keep = ('schema', 'verdict', 'memory', 'memory_source', 'swap', 'swap_source', 'headroom', 'jobs', 'warm',
            'build', 'measured_in', 'build_peak', 'need_full', 'need_one', 'stage', 'warnings', 'mode', 'left_out')
    out = {k: doc[k] for k in keep if k in doc}
    out['slower'] = {r['stage']: [r['workers'], r['planned']] for r in doc.get('stages') or ()
                     if 0 < r['workers'] < r['planned']}
    return out


def check(memory_gb=None, threads=None, swap_gb=None, jobs=None, workspace=None, ref=None, is_warm=None, sources=None):
    """The check's document for a whole-game build: what the build gets (tools/resource_plan.py limits(); SWAP_GB
    given replaces the swap read), the figures and the decision. SOURCES: {stage: sources_digest} of the build when
    known (own_rows); the first minute does not know them yet."""
    import resource_plan
    from build_jobs import resolve_jobs
    got = resource_plan.limits(memory_gb, threads)
    if swap_gb is not None:
        got = dict(got, swap_bytes=int(float(swap_gb) * GIB), swap_source='asked (--swap-gb %g)' % float(swap_gb))
    ref = reference() if ref is None else ref
    figures = stage_figures(ref, workspace, sources)
    if is_warm is None:
        is_warm = warm(workspace)
    return assess(figures, got, resolve_jobs(jobs), ref, is_warm)


def entry(args, parser):
    """tools/build.py, right after the options are read: the check of a whole-game build; a first build that cannot
    fit a stage even with the swap stops here (--resource-check fail, the default). Returns the record (or None)."""
    if getattr(args, 'stage', None) != 'aga' or any(getattr(args, name, None) for name in SETUP_ONLY):
        return None
    if (getattr(args, 'prerendered', None) or [None])[0] in PRERENDERED_ACTIONS:
        return None
    mode = getattr(args, 'resource_check', 'fail')
    if os.environ.get(SWITCH_ENV) == 'off':
        return None             # the test suite's in-process builds (tests/env_guard.py), silent as the disk watch
    if mode == 'off':
        print('Memory: not checked (--resource-check off)', flush=True)
        return None
    partial = ('a MiniWind' if getattr(args, 'miniwind', False) else
               'a partial world (--chim-regions)' if getattr(args, 'chim_regions', None) else None)
    if partial:
        print('Memory: %s is not the whole game: the resource plan checks its memory after the reuse check' % partial,
              flush=True)
        return None
    try:
        doc = check(getattr(args, 'resource_memory_gb', None), getattr(args, 'resource_threads', None),
                    jobs=getattr(args, 'jobs', None), workspace=getattr(args, 'workspace', None))
    except Exception as exc:  # noqa: BLE001 - a check that cannot be made is said, never a reason to stop
        print('Memory: not checked (%s: %s)' % (type(exc).__name__, exc), flush=True)
        return None
    doc['mode'] = mode
    for line in doc['lines']:
        print(line, flush=True)
    preview = any(getattr(args, name, None) for name in PREVIEW)
    if doc['verdict'] == 'short' and not doc['warm'] and not preview:
        if mode == 'fail':
            parser.exit(1, refusal(doc))
        print('WARNING: memory: --resource-check warn: building anyway; a stop for memory in %s is likely'
              % doc['stage'], flush=True)
    return record(doc)


# --------------------------------------------------------------------------
# The shipped figures

def ship(run, figure_file=FIGURE_FILE, today=None):
    """config/build-memory.json from RUN, a passing from-scratch build of the whole game: its build-profile.json
    (per stage: peak_tree_rss_bytes, peak_process_rss_bytes, jobs_max, wall, cpu, start) and build-progress.json (the
    build's memory peak, the file cache not counted). Stages under 1 GiB are left out; the 'about' text is kept."""
    run = Path(run)
    profile = json.loads((run / 'build-profile.json').read_text(encoding='utf-8'))
    try:
        progress = json.loads((run / 'build-progress.json').read_text(encoding='utf-8')).get('memory') or {}
    except (OSError, ValueError):
        progress = {}
    if profile.get('status') != 'passed':
        raise ValueError('%s did not pass: ship the figures of a passing build' % run)
    rows = profile.get('stages') or []
    rows = list(rows.values()) if isinstance(rows, dict) else rows
    if any(row.get('reused') for row in rows if isinstance(row, dict)):
        raise ValueError('%s reused stages: ship the figures of a from-scratch build' % run)
    stages = {}
    for row in rows:
        largest = int(row.get('peak_process_rss_bytes') or 0)
        peak = max(int(row.get('peak_tree_rss_bytes') or 0), largest)
        if peak < MIN_STAGE_BYTES:
            continue
        stages[row['name']] = {'peak_bytes': peak, 'largest_process_bytes': largest or peak,
                               'workers': int(row.get('jobs_max') or row.get('jobs') or 1),
                               'wall_seconds': round(float(row.get('wall') or 0.0), 1),
                               'cpu_seconds': round(float(row.get('cpu') or 0.0), 1),
                               'start_seconds': round(float(row.get('start') or 0.0), 1)}
    stages = dict(sorted(stages.items(), key=lambda kv: (-kv[1]['peak_bytes'], kv[0])))
    old = {}
    try:
        old = json.loads(Path(figure_file).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    name = run.name
    version = str(profile.get('version') or '').strip() or name.split('_')[3].lstrip('v')
    limit = ((profile.get('timeline') or {}).get('memory_limit_bytes'))
    # the date of the run's name (YYYY_MM_DD_..., the local date it was named on), else its start
    named = name[:10].replace('_', '-') if len(name) > 10 and name[4] == '_' and name[7] == '_' else None
    when = datetime.date.fromisoformat(named or str(profile.get('started_at') or today or datetime.date.today())[:10])
    peak_gib = progress.get('peak_gib')
    doc = {'schema': SCHEMA, 'about': old.get('about') or '',
           'measured_in': 'the v%s from-scratch build of the whole game (%d %s %d, --jobs %s%s)' % (
               version, when.day, when.strftime('%B'), when.year, profile.get('budget') or '?',
               ', %d GiB given' % round(limit / GIB) if limit else ''),
           'measured_in_short': 'the v%s from-scratch build' % version,
           'version': version, 'build': name, 'build_wall_seconds': round(float(profile.get('wall_seconds') or 0.0), 1),
           'build_peak_bytes': int(round(float(peak_gib) * GIB)) if isinstance(peak_gib, (int, float)) else None,
           'build_peak_note': 'the build\'s memory in use at its peak, the file cache not counted (build-progress.json), '
                              'with %s running' % ' and '.join(progress.get('peak_stages') or ['?']),
           'build_peak_stages': list(progress.get('peak_stages') or []),
           'stages': stages}
    if doc['build_peak_bytes'] is None:
        del doc['build_peak_bytes']
    # one line per stage, as the file was written by hand before
    head = json.dumps({k: v for k, v in doc.items() if k != 'stages'}, indent=1)
    text = head[:-2] + ',\n "stages": {\n' + ',\n'.join(
        '  %s: %s' % (json.dumps(k), json.dumps(v)) for k, v in stages.items()) + '\n }\n}\n'
    if json.loads(text) != doc:
        raise ValueError('config/build-memory.json: the written text does not read back as the figures')
    Path(figure_file).write_text(text, encoding='utf-8', newline='\n')
    return doc


def ship_stage(run, stage, figure_file=FIGURE_FILE):
    """One stage's MEMORY figures in config/build-memory.json from RUN, a passing build in which STAGE ran (not
    reused), for a change that moved that stage's memory before the next build from scratch (BUILD-CHIM-MAIN-MEMORY-46:
    the outdoor world stage rerun from its cached units). Its time figures stay the from-scratch build's; the row
    names the run its memory comes from ('memory_from'). The rest of the file is kept."""
    run = Path(run)
    profile = json.loads((run / 'build-profile.json').read_text(encoding='utf-8'))
    if profile.get('status') != 'passed':
        raise ValueError('%s did not pass: ship the figures of a passing build' % run)
    rows = profile.get('stages') or []
    rows = list(rows.values()) if isinstance(rows, dict) else rows
    row = next((r for r in rows if isinstance(r, dict) and r.get('name') == stage), None)
    if row is None or row.get('reused') or not row.get('peak_process_rss_bytes'):
        raise ValueError('%s: the stage %s did not run there (reused or not measured)' % (run, stage))
    doc = json.loads(Path(figure_file).read_text(encoding='utf-8'))
    largest = int(row['peak_process_rss_bytes'])
    peak = max(int(row.get('peak_tree_rss_bytes') or 0), largest)
    old = doc['stages'].get(stage) or {}
    # the label the checks print for this row (the build's version from its name, YYYY_MM_DD_vVERSION_...)
    parts = run.name.split('_')
    version = parts[3] if len(parts) > 3 and parts[3].startswith('v') else str(profile.get('version') or '?')
    doc['stages'][stage] = dict(old, peak_bytes=peak, largest_process_bytes=largest,
                                workers=int(row.get('jobs_max') or row.get('jobs') or 1), memory_from=run.name,
                                memory_in_short='the %s rerun of %s' % (version, stage))
    stages = dict(sorted(doc['stages'].items(), key=lambda kv: (-kv[1]['peak_bytes'], kv[0])))
    head = json.dumps({k: v for k, v in doc.items() if k != 'stages'}, indent=1)
    text = head[:-2] + ',\n "stages": {\n' + ',\n'.join(
        '  %s: %s' % (json.dumps(k), json.dumps(v)) for k, v in stages.items()) + '\n }\n}\n'
    Path(figure_file).write_text(text, encoding='utf-8', newline='\n')
    return doc['stages'][stage]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='action', required=True)
    probe = sub.add_parser('check', help='the memory check of a whole-game build on this machine (exit 1 when short)')
    probe.add_argument('--memory-gb', type=float, help='the memory the build will have (default: what this sees)')
    probe.add_argument('--swap-gb', type=float, help='the swap the build will have (default: what this sees)')
    probe.add_argument('--jobs', type=int, help='the workers the build will run (default: as the build chooses)')
    probe.add_argument('--workspace', type=Path, help='the build folder (its newest full builds measured after the '
                       'shipped figures raise them)')
    shipping = sub.add_parser('ship', help="a passing from-scratch run's figures to config/build-memory.json")
    shipping.add_argument('run', type=Path)
    shipping.add_argument('--stage', help='only this stage\'s memory figures, from a passing run in which it ran')
    args = ap.parse_args(argv)
    if args.action == 'ship' and args.stage:
        row = ship_stage(args.run, args.stage)
        print('config/build-memory.json: %s from %s (largest process %s, peak %s)' % (
            args.stage, args.run.name, gib(row['largest_process_bytes']), gib(row['peak_bytes'])))
        return 0
    if args.action == 'ship':
        doc = ship(args.run)
        print('config/build-memory.json: %s, %d stages' % (doc['build'], len(doc['stages'])))
        return 0
    doc = check(args.memory_gb, jobs=args.jobs, swap_gb=args.swap_gb, workspace=args.workspace, is_warm=False)
    for line in doc['lines']:
        print(line)
    return 1 if doc['verdict'] == 'short' else 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
