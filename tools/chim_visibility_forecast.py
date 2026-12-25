# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM visibility units a build may make again, forecast in the start-up plan (BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76).

The chim stage works out every frame's visibility rows in units (chim.world.chunk_visibility: PVS_BLOCKS chunk-pair
units and PVS_BLOCKS placement units per frame), each keyed by what its sight lines read (chim/pvs_reach.py). Which
units a change makes again is known only once the stage has laid each frame's ground, occluders and tops (its own work,
about an hour before the visibility rows start); before any stage runs the plan says what it can know:

- how many units the stage holds (its frames from the command line, times the units per frame);
- whether the units' code key (chim.units.tool_fingerprint('pvs')) is the one the last run recorded in its
  chim-timing.json: changed, every unit is made again; unchanged, the units whose read region the change reaches are
  made again, up to all of them when the stage's own key changed (the code or data that lays the ground);
- what a made unit cost in the last runs: from a run's chim-timing.json (the visibility rows' CPU seconds over the
  units it made), else from the unit lines of its chim log ('CHIM pvs units [k/n] KEY 15s'), and so the bound's hours
  on this build's workers.

A forecast line and a plan field (stage_cache minute_one 'chim_visibility'), never a stop. Read by tools/build_cache.py
minute_one only (an instrumentation module: no stage output depends on it).
"""
import json
import re
from pathlib import Path

STAGE = 'chim'
TIMING = Path('chim-world') / 'chim-timing.json'
UNIT_LINE = re.compile(r'^(?:\[\+[^\]]*\]\s*)?CHIM pvs units \[(\d+)/(\d+)\] (\S+) (?:(\d+)m(\d+)s|(\d+)s)\s*$')
SCAN = 30                   # newest sibling runs read
MIN_MADE = 100              # a run that made fewer units gives no cost per unit


def units_per_frame():
    from chim.world import PVS_BLOCKS
    return 2 * PVS_BLOCKS


def unit_code():
    """The visibility units' code key now, or None when it cannot be worked out."""
    try:
        from chim.units import tool_fingerprint
        return tool_fingerprint('pvs')
    except Exception:  # noqa: BLE001 - a forecast never stops the build
        return None


def frames_of(command):
    from build_progress import chim_frames
    return chim_frames(command)


def run_record(folder):
    """What FOLDER (an earlier run) says of its visibility units: {run, made, reused, cpu_per_unit, unit_code, source}
    or None. chim-timing.json (a finished chim stage) first, else the unit lines of the run's chim log."""
    folder = Path(folder)
    try:
        timing = json.loads((folder / TIMING).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        timing = None
    if timing:
        counts = (timing.get('units') or {}).get('pvs') or {}
        rows = next((s for s in (timing.get('timing') or {}).get('sections') or ()
                     if s.get('section') == 'visibility rows'), None)
        made = int(counts.get('built') or 0)
        return {'run': folder.name, 'made': made, 'reused': int(counts.get('reused') or 0),
                'cpu_per_unit': (float(rows['cpu_seconds']) / made if rows and made >= MIN_MADE
                                 and rows.get('cpu_seconds') else None),
                'unit_code': (timing.get('unit_codes') or {}).get('pvs'), 'source': 'chim-timing.json'}
    logs = sorted((folder / 'logs').glob('*-%s.log' % STAGE)) if (folder / 'logs').is_dir() else []
    if not logs:
        return None
    made, seconds = 0, 0.0
    try:
        with open(logs[-1], 'r', encoding='utf-8', errors='replace') as stream:
            for line in stream:
                if 'CHIM pvs units [' not in line:
                    continue
                match = UNIT_LINE.match(line.strip())
                if match:
                    made += 1
                    seconds += (int(match.group(4)) * 60 + int(match.group(5)) if match.group(4)
                                else int(match.group(6)))
    except OSError:
        return None
    if not made:
        return None
    return {'run': folder.name, 'made': made, 'reused': None,
            'cpu_per_unit': seconds / made if made >= MIN_MADE else None, 'unit_code': None,
            'source': 'unit lines of %s' % logs[-1].name}


def earlier_runs(run, scan=SCAN):
    """The sibling runs of RUN, newest first (by their folder's time)."""
    run = Path(run)
    try:
        here = run.resolve()
        folders = [child for child in run.parent.iterdir() if child.is_dir() and child.resolve() != here]
    except OSError:
        return []
    folders.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return folders[:scan]


def forecast(run, command, reason, jobs, code=None, runs=None):
    """The plan field of the chim stage's visibility units in RUN (COMMAND: its command line; REASON: why the stage
    is made again; JOBS: the build's workers). CODE: the units' code key now (default: worked out). RUNS: the earlier
    runs read (default: RUN's siblings, newest first)."""
    frames = frames_of(command)
    per = units_per_frame()
    units = frames * per if frames else None
    code = unit_code() if code is None else code
    records = [r for r in (run_record(f) for f in (earlier_runs(run) if runs is None else runs)) if r]
    last = next((r for r in records if r['source'] == 'chim-timing.json'), None)
    if last is None or not last.get('unit_code') or code is None:
        code_state = 'not recorded'
    else:
        code_state = 'unchanged' if last['unit_code'] == code else 'changed'
    cost = next((r for r in records if r.get('cpu_per_unit')), None)
    field = {'stage': STAGE, 'frames': frames, 'units_per_frame': per, 'units': units, 'unit_code': code_state,
             'code_compared_with': last['run'] if last else None, 'reason': str(reason or '')[:240],
             'made_again': ('all' if code_state == 'changed' else 'up to all'),
             'last_run': ({'run': last['run'], 'made': last['made'], 'reused': last['reused']} if last else None)}
    if cost:
        field['cost'] = {'cpu_seconds_per_unit': round(cost['cpu_per_unit'], 3), 'run': cost['run'],
                         'basis': cost['source'], 'made_there': cost['made']}
        if units:
            field['cost']['bound_seconds'] = round(units * cost['cpu_per_unit'] / max(1, int(jobs or 1)), 1)
    else:
        field['cost'] = None
    return field


def hours(seconds):
    seconds = int(round(seconds))
    return '%d h %02d min' % (seconds // 3600, seconds % 3600 // 60) if seconds >= 3600 else '%d min' % (seconds // 60)


def lines(field):
    """The start-up plan's lines of FIELD (forecast)."""
    if not field:
        return []
    units = '{:,}'.format(field['units']) if field['units'] else 'unknown'
    head = (f"   chim visibility units: {units} ({field['frames'] or '?'} frames x {field['units_per_frame']}); "
            f"their code key is {field['unit_code']}"
            + (f" (against {field['code_compared_with']})" if field['code_compared_with'] else ''))
    if field['unit_code'] == 'changed':
        what = 'every unit is made again'
    else:
        what = ('made again: the units whose sight lines read a ground tile, occluder cell or chunk top the change '
                'reaches, up to all of them (counted as the frames are made)')
    cost = field.get('cost')
    if cost:
        price = (f"{cost['cpu_seconds_per_unit']:.2f} CPU s per unit made ({cost['run']}: {cost['made_there']:,} "
                 f"made, {cost['basis']})")
        if cost.get('bound_seconds') is not None:
            price += f"; all of them: about {hours(cost['bound_seconds'])} on this build's workers"
    else:
        price = 'no earlier run made visibility units: no measured cost'
    last = field.get('last_run')
    seen = (f"; the last run made {last['made']:,} and reused {last['reused']:,}" if last and last.get('reused')
            is not None else '')
    return [head + '; ' + what, '      cost: ' + price + seen]
