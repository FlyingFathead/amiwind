#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The trail of a run (DBG-WRITEMAP-ROUTE-77; docs/FS-UAE-DEVELOPMENT.md "The trail of a run"): where the player went
and what happened on the way, read from a run folder into one JSON file of the format aw-run-trail-1, for a page that
draws it on the map and for a reader who asks where a walk went wrong.

What it reads, in this order of trust:
  - the "wmap: " lines of the console log: dbg writemap's own rows (engine/aga/src/aw_route.c), a point every 64 units
    moved or 2 seconds, each change of place, the goto's legs and points, fights, talks and items, each with its time
    since the trail began, its map, Exterior or Interior, cell, global and local XYZ, facing and tilt;
  - in a run without them (a run before dbg writemap, or with it off), the lines every run already has: each place a
    goto, a route or an event line names ("at map MAP, Exterior, cell X,Y (...), local X Y Z, global X Y Z, facing D
    P:T"), the goto's start and done lines, the Event lines, the script's step lines (whose "at FILE:LINE" names the
    macro line of every line printed while that step ran) and its done line. Their points carry no time (null): the
    console log keeps none.
The run's own record says the rest: SESSION-REPORT.json (the image, the start, the result), script.txt (the macro).

    python3 tools/run_trail.py RUN [--out FILE]      the trail of the run folder RUN (default: RUN/trail.json)

The trail is what happened. It is never a route to walk again: that is a route (dbg route, awdbg/routes) or a
waypoint file (tests/macros/waypoints), each a format of its own.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

SCHEMA = 'aw-run-trail-1'
COLUMNS = ('kind', 't', 'game_time', 'map', 'type', 'cell', 'gx', 'gy', 'gz', 'lx', 'ly', 'lz', 'facing', 'tilt',
           'detail')
PLACE = re.compile(r'\b(?:at|from|on from) map (?P<map>[^\s,]+)(?: \([^)]*\))?, (?P<type>Exterior|Interior)'
                   r'(?:, cell (?P<cell>-?\d+,-?\d+))?[^;]*?local (?P<l>-?\d+ -?\d+ -?\d+)'
                   r'(?:, global (?P<g>-?\d+ -?\d+ -?\d+))?, facing (?:[A-Z]{1,3} )?(?P<f>\d+) P:(?P<p>-?\d+)')
STEP_END = re.compile(r'^batch (?P<batch>\S+) step (?P<step>\d+)/(?P<of>\d+) (?P<state>completed|failed|timed-out|hang|'
                      r'cancelled|skipped|refused)\b(?P<rest>.*?)(?: at (?P<file>[^\s:]+\.awdbg):(?P<line>\d+))?$')
SCRIPT_DONE = re.compile(r'^dbgscript (?P<name>\S+)\.awdbg done: (?P<how>\S+)')
GOTO = re.compile(r'^(?:goto|interact): (?:start|done|route|waypoint|note at point)\b')
EVENT_KINDS = (('Event: Attack', 'fight'), ('Event: Death', 'fight'), ('Event: Killed by the player', 'fight'),
               ('Event: Dialogue opened', 'talk'), ('Event: Item added', 'take'), ('Event: Item removed', 'drop'))


def xyz(text):
    return [int(v) for v in text.split()] if text else None


def number(text, kind=float):
    try:
        return kind(text)
    except (TypeError, ValueError):
        return None


def goto_kind(text):
    """A goto or interact line's kind, as dbg writemap names it (aw_route.c AW_TrailGoto)."""
    if text.startswith(('goto: start: ', 'interact: start: ', 'goto: route "')):
        return 'leg'
    if text.startswith(('goto: route: ', 'goto: waypoint: ')):
        return 'road-point' if ' reached: ' in text else 'leg'
    if text.startswith(('goto: done: failed', 'interact: done: failed')):
        return 'goto-fail'
    if text.startswith('goto: note at point'):
        return 'note'
    return 'leg'


def from_to(detail):
    m = re.search(r'\bfrom map (\S+) .*? to map (\S+) ', detail or '')
    return (m.group(1), m.group(2)) if m else (None, None)


def wmap_rows(lines):
    """[(console line index, {column: value})] of the console's wmap: rows (their comment lines left out)."""
    out = []
    for i, line in enumerate(lines):
        if not line.startswith('wmap: ') or line.startswith('wmap: #'):
            continue
        try:
            cells = next(csv.reader([line[6:]]))
        except (csv.Error, StopIteration):
            continue
        if len(cells) < len(COLUMNS) - 1:
            continue
        cells += [''] * (len(COLUMNS) - len(cells))
        out.append((i, dict(zip(COLUMNS, cells[:len(COLUMNS) - 1] + [','.join(cells[len(COLUMNS) - 1:])]))))
    return out


def origins(lines):
    """{console line index: (macro file, line)}: each line printed while a step ran, by the step's end line after it."""
    out, pending = {}, []
    for i, line in enumerate(lines):
        m = STEP_END.match(line)
        if m:
            at = (m.group('file'), int(m.group('line'))) if m.group('file') else (None, None)
            for k in pending + [i]:
                out[k] = at
            pending = []
        else:
            pending.append(i)
    return out


def place_of(text):
    m = PLACE.search(text)
    if not m:
        return None
    return {'map': m.group('map'), 'type': m.group('type'), 'cell': m.group('cell'), 'global': xyz(m.group('g')),
            'local': xyz(m.group('l')), 'facing': int(m.group('f')), 'tilt': int(m.group('p'))}


def read_lines(run):
    for p in (run / 'logs' / 'console.log', run / 'awctl' / 'console.log'):
        if p.is_file():
            return p, p.read_text(encoding='latin-1', errors='replace').split('\n')
    return None, []


def trail(run):
    """The trail of the run folder RUN, as a dict of the format aw-run-trail-1."""
    run = Path(run)
    log, lines = read_lines(run)
    report = {}
    if (run / 'SESSION-REPORT.json').is_file():
        try:
            report = json.loads((run / 'SESSION-REPORT.json').read_text(encoding='utf-8'))
        except ValueError:
            report = {}
    macro = None
    if (run / 'script.txt').is_file():
        for line in (run / 'script.txt').read_text(encoding='utf-8', errors='replace').split('\n'):
            m = re.match(r'^script (\S+)', line)
            if m:
                macro = m.group(1)
    at = origins(lines)
    points, events = [], []
    rows = wmap_rows(lines)
    source = 'wmap' if rows else 'console'
    if rows:
        for i, r in rows:
            g = [number(r[k], int) for k in ('gx', 'gy', 'gz')]
            loc = [number(r[k], int) for k in ('lx', 'ly', 'lz')]
            rec = {'t': number(r['t']), 'map': r['map'] or None, 'type': r['type'] or None, 'cell': r['cell'] or None,
                   'global': g if None not in g else None, 'local': loc if None not in loc else None,
                   'facing': number(r['facing'], int), 'tilt': number(r['tilt'], int)}
            if r['kind'] == 'point':
                points.append(rec)
                continue
            f, t = from_to(r['detail']) if r['kind'] == 'place-change' else (None, None)
            file_, line_ = at.get(i, (None, None))
            events.append({'t': rec['t'], 'kind': r['kind'], 'text': r['detail'], 'file': file_, 'line': line_,
                           'global': rec['global'], 'map': rec['map'], 'from': f, 'to': t})
    else:
        last = None
        for i, line in enumerate(lines):
            p = place_of(line)
            kind = None
            if GOTO.match(line):
                kind = goto_kind(line)
            else:
                kind = next((k for head, k in EVENT_KINDS if line.startswith(head)), None)
            if p:
                if last and (p['map'], p['type']) != (last['map'], last['type']):
                    file_, line_ = at.get(i, (None, None))
                    events.append({'t': None, 'kind': 'place-change', 'text': 'from map %s (%s) to map %s (%s)' % (
                        last['map'], last['type'], p['map'], p['type']), 'file': file_, 'line': line_,
                        'global': p['global'], 'map': p['map'], 'from': last['map'], 'to': p['map']})
                points.append(dict(p, t=None))
                last = p
            if kind:
                file_, line_ = at.get(i, (None, None))
                events.append({'t': None, 'kind': kind, 'text': line, 'file': file_, 'line': line_,
                               'global': p['global'] if p else None, 'map': p['map'] if p else None,
                               'from': None, 'to': None})
    result, stop = None, None
    for i, line in enumerate(lines):
        m = SCRIPT_DONE.match(line)
        if m:
            result = {'outcome': m.group('how'), 'line': line}
        s = STEP_END.match(line)
        if s and s.group('state') not in ('completed', 'skipped') and stop is None:
            p = None
            for k in range(i, -1, -1):
                p = place_of(lines[k])
                if p:
                    break
            stop = {'line': line, 'file': s.group('file'), 'macro_line': int(s.group('line')) if s.group('line')
                    else None, 'state': s.group('state'), 'place': p}
    if result is None and report.get('result'):
        result = {'outcome': 'PASS' if ' PASS ' in report['result'] else 'FAILED', 'line': report['result']}
    return {'schema': SCHEMA, 'run': run.name, 'macro': macro, 'image': report.get('image'),
            'started': report.get('stamp_start'), 'source': source,
            'console': log.relative_to(run).as_posix() if log else None, 'points': points, 'events': events,
            'result': result, 'stop': stop}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('run', help='the run folder')
    ap.add_argument('--out', help='the trail file (default: RUN/trail.json)')
    a = ap.parse_args(argv)
    t = trail(a.run)
    out = Path(a.out) if a.out else Path(a.run) / 'trail.json'
    out.write_text(json.dumps(t, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('%s: %d points, %d events from its %s lines%s; %s' % (
        out, len(t['points']), len(t['events']), 'wmap' if t['source'] == 'wmap' else 'console',
        '' if t['source'] == 'wmap' else ' (no dbg writemap rows: no times)',
        'stopped at %s:%s' % (t['stop']['file'], t['stop']['macro_line']) if t['stop'] else
        (t['result'] or {}).get('outcome', 'no result line')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
