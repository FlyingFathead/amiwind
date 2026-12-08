#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The world effects checklist (WORLD-EFFECTS-PARITY-TABLE-72): one row per kind of animated effect the original places
(bubbles, steam, smoke, mist, spray, sparks, ash, flames, lava puffs, blight clouds, other particles, the glow, the
moving textures), with the count placed in the three masters against the count drawn, the routes that draw it, whether
it moves, whether it was seen in play, and its state, which follows from those facts and is never typed.

docs/world-effects.json is the data. Its "census" part is the world census's own count of a build (tools/world_parity.py
world_effects, the record's "world_effects"), taken whole by `take` and never edited by hand; its "seen" part holds the
sightings in play, each naming the register entry that records it; its "faults" part names the register entries of
each kind; its "history" part lists, for every kind, each method of the engine and the builder that already draws or
animates it (its code, a text of that code, the version and commit that brought it in, and the newest sighting of it
in play with its register entry, or none), so a method is reused, not built again. The generated block of
docs/WORLD_EFFECTS.md is rendered from it; `check` (and tests/test_world_effects.py) refuses a page that is not, a row
the census does not count, a kind the census counts without its row, a kind without its history, and a method whose
code no longer holds its text (a method that was replaced names the version it ended in, `until`).

Usage:
  world_effects.py take RECORD      the census record of a build (RUN/world-parity.json) into the data, then render
  world_effects.py seen KEY --version V --date YYYY-MM-DD --verdict drawn|wrong-look|not-drawn --how clip|still
                       --entry ID --what TEXT       a sighting in play, then render
  world_effects.py faults KEY [ID ...]              the register entries of a row (none: cleared), then render
  world_effects.py render           write the generated block of docs/WORLD_EFFECTS.md
  world_effects.py check            the data, the page and the census's kinds agree (exit 1 when not)
"""
import argparse
import json
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import world_parity as wp  # noqa: E402

DATA = ROOT / 'docs' / 'world-effects.json'
PAGE = ROOT / 'docs' / 'WORLD_EFFECTS.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
BEGIN = '<!-- BEGIN GENERATED WORLD EFFECTS: tools/world_effects.py render from docs/world-effects.json; do not edit ' \
        'by hand -->'
END = '<!-- END GENERATED WORLD EFFECTS -->'
WIDTH = 120                     # the page's prose lines (the table's rows are one line each)
VERDICTS = {'drawn': 'drawn', 'wrong-look': 'drawn, wrong look', 'not-drawn': 'not drawn'}
HOWS = ('clip', 'still')
# a method's sighting in the history: also a report (a sighting the register records without a clip or a still), and
# whether the sighting shows it moving
HISTORY_HOWS = HOWS + ('report',)
MOVING = ('yes', 'no', 'not recorded')
COMMIT = re.compile(r'^[0-9a-f]{7,12}$')
COUNTS = ('placed', 'rooms', 'outdoors', 'drawn', 'drawn_rooms', 'drawn_outdoors', 'off')
RUN_NAME = re.compile(r'^(\d{4})_(\d{2})_(\d{2})_(v\d+\.\d+\.\d+(?:-[a-z]+\d+)?)_')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
VERSION = re.compile(r'^v\d+\.\d+\.\d+(?:-[a-z]+\d+)?$')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
# the states, in the order of the counts at the top
STATES = ('drawn, seen in play', 'drawn, not checked in play', 'drawn, wrong look', 'drawn, motion not counted',
          'partial', 'off by default', 'not drawn', 'not counted', 'none placed')
KEYS = [key for key, _name, _kinds in wp.WORLD_EFFECTS]
NAMES = {key: name for key, name, _kinds in wp.WORLD_EFFECTS}


def load(path=DATA):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(doc, path=DATA):
    Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')


def register(path=BUGS):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('bugs', [])
    return {b['id'] for b in rows if isinstance(b, dict) and 'id' in b}


def long_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%d %s %d' % (d, MONTHS[m - 1], y)


def number(n):
    return '{:,}'.format(n)


# ---------------------------------------------------------------- the facts and the state


def moves(key, row):
    """True when every route that draws the kind moves it (world_parity.MOVING_ROUTES), False when nothing draws it,
    None when this count does not read it (the flames' rows, the textures' motion)."""
    if key in wp.UNCOUNTED:
        return None
    if not row['drawn']:
        return False
    return all(route in wp.MOVING_ROUTES for route in row['routes'])


def last_seen(doc, key):
    """The newest sighting of KEY (by date, then as filed), or None."""
    seen = (doc.get('seen') or {}).get(key) or []
    return max(enumerate(seen), key=lambda kv: (kv[1]['date'], kv[0]))[1] if seen else None


def state(doc, key):
    """The state of the row KEY, from its counts and its sightings only."""
    row = doc['census']['rows'][key]
    if row['drawn'] is None:
        return 'not counted'
    if not row['placed']:
        return 'none placed'
    if not row['drawn']:
        return 'off by default' if row['off'] else 'not drawn'
    if row['drawn'] < row['placed']:
        return 'partial'
    if key in wp.UNCOUNTED:
        return 'drawn, motion not counted'
    seen = last_seen(doc, key)
    if seen is None:
        return 'drawn, not checked in play'
    return {'drawn': 'drawn, seen in play', 'wrong-look': 'drawn, wrong look'}.get(seen['verdict'], 'partial')


# ---------------------------------------------------------------- the page


def placed_text(row, what):
    total = row[what if what == 'placed' else 'drawn']
    if total is None:
        return 'not counted'
    rooms, outdoors = (row['rooms'], row['outdoors']) if what == 'placed' else (row['drawn_rooms'],
                                                                               row['drawn_outdoors'])
    return '%s (rooms %s, outdoors %s)' % (number(total), number(rooms), number(outdoors))


def block(doc):
    """The generated block's lines (between BEGIN and END)."""
    census, faults = doc['census'], doc.get('faults') or {}
    rows = census['rows']
    states = {key: state(doc, key) for key in KEYS}
    counted = [k for k in KEYS if rows[k]['drawn'] is not None]
    placed = sum(rows[k]['placed'] for k in counted)
    drawn = sum(rows[k]['drawn'] for k in counted)
    tally = ', '.join('%d %s' % (sum(1 for s in states.values() if s == st), st) for st in STATES
                      if any(s == st for s in states.values()))
    out = textwrap.wrap('Counted on the %s build (%s), %d kinds: %s.' % (
        census['version'], long_date(census['date']), len(KEYS), tally), WIDTH) + ['']
    out += textwrap.wrap('Of the kinds the count reads, %s placements carry an effect and %s of them are drawn (%d%%); a '
                         'placement with two kinds counts in both.' % (
                             number(placed), number(drawn), round(100 * drawn / placed) if placed else 0), WIDTH)
    out += ['', '| Kind | Placed | Drawn | Drawn by | Moves | Seen in play | State | Register entries |',
           '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for key in KEYS:
        row = rows[key]
        how = moves(key, row)
        seen = last_seen(doc, key)
        out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
            NAMES[key], placed_text(row, 'placed'),
            placed_text(row, 'drawn') if row['drawn'] is not None else 'not counted: ' + wp.UNCOUNTED[key],
            ', '.join('%s %s' % (route, number(n)) for route, n in row['routes'].items()) or '-',
            'not counted' if how is None else 'yes' if how else 'no',
            'no' if seen is None else '%s, %s, %s: %s' % (seen['version'], long_date(seen['date']), seen['how'],
                                                          seen['what']),
            states[key] + (' (%s off by default)' % number(row['off']) if row['off'] and states[key] != 'off by default'
                           else ''),
            ', '.join('[%s](bugs/%s.md)' % (i, i) for i in faults.get(key, [])) or '-'))
    left = [(key, rows[key]['not_drawn']) for key in KEYS if rows[key]['not_drawn']]
    if left:
        out += ['', 'Not drawn yet, the most placed models of each kind:', '']
        for key, models in left:
            out += textwrap.wrap('%s: %s' % (NAMES[key], ', '.join('`%s` %s' % (model, number(n))
                                                                   for model, n in models)),
                                 WIDTH, initial_indent='- ', subsequent_indent='  ', break_on_hyphens=False)
    return out + history_block(doc)


def since_text(method):
    text = '%s (%s)' % (method['since'], method['commit'])
    return text + (', until %s' % method['until'] if method.get('until') else '')


def seen_text(seen):
    if not seen:
        return 'not recorded'
    return '%s, moving: %s; %s, %s, %s: %s ([%s](bugs/%s.md))' % (
        VERDICTS[seen['verdict']], seen['moving'], seen['version'], long_date(seen['date']), seen['how'], seen['what'],
        seen['entry'], seen['entry'])


def history_block(doc):
    """The history table's lines: every method that draws or animates each kind, one row each (a kind without one: a
    row that says so)."""
    history = doc.get('history') or {}
    out = [''] + textwrap.wrap('What already draws or animates each kind, and whether it was seen in play (a method is '
                               'reused before a new one is built):', WIDTH) + [
        '', '| Kind | Method | Code | Since (commit) | Seen in play |', '| --- | --- | --- | --- | --- |']
    for key in KEYS:
        methods = history.get(key) or []
        if not methods:
            out.append('| %s | none | - | - | - |' % NAMES[key])
        for n, m in enumerate(methods):
            out.append('| %s | %s | %s | %s | %s |' % (
                NAMES[key] if not n else '', m['method'] + (' (%s)' % m['note'] if m.get('note') else ''),
                ', '.join('`%s`' % path for path in m['code']), since_text(m), seen_text(m.get('seen'))))
    return out


def page_text(doc, text):
    """TEXT (the page) with its generated block replaced by DOC's; ValueError without the markers."""
    if BEGIN not in text or END not in text:
        raise ValueError('%s has no generated block (%s ... %s)' % (PAGE.name, BEGIN, END))
    head, rest = text.split(BEGIN, 1)
    _old, tail = rest.split(END, 1)
    return head + BEGIN + '\n' + '\n'.join(block(doc)) + '\n' + END + tail


def render(data=DATA, page=PAGE):
    text = Path(page).read_text(encoding='utf-8')
    new = page_text(load(data), text)
    if new != text:
        Path(page).write_text(new, encoding='utf-8', newline='\n')
    return new != text


# ---------------------------------------------------------------- the checks


def problems(doc, ids, page_text_now=None):
    """Every reason DOC is not valid, one line each: IDS the register's entries, PAGE_TEXT_NOW the page (None: not
    compared)."""
    out = []
    census = doc.get('census') or {}
    rows = census.get('rows') or {}
    if list(rows) != KEYS:
        out.append('census rows %s are not the census\'s kinds %s, in their order (world_parity.WORLD_EFFECTS): take '
                   'a census record again' % (list(rows), KEYS))
    if not VERSION.match(str(census.get('version', ''))) or not DATE.match(str(census.get('date', ''))):
        out.append('census: a version (vX.Y.Z[-devN]) and a date (YYYY-MM-DD) of the build counted')
    for key, row in rows.items():
        if key not in KEYS:
            continue
        for field in COUNTS:
            value = row.get(field)
            if not (value is None and field.startswith('drawn') and key in wp.UNCOUNTED) and \
                    not (isinstance(value, int) and value >= 0):
                out.append('%s: %s must be a count' % (key, field))
        if any(not isinstance(row.get(f), int) for f in COUNTS if not f.startswith('drawn')):
            continue
        if row['rooms'] + row['outdoors'] != row['placed']:
            out.append('%s: rooms and outdoors do not add up to placed' % key)
        if isinstance(row.get('drawn'), int):
            if row['drawn'] > row['placed']:
                out.append('%s: more drawn than placed' % key)
            if row['drawn_rooms'] + row['drawn_outdoors'] != row['drawn']:
                out.append('%s: drawn in rooms and outdoors do not add up to drawn' % key)
        elif key not in wp.UNCOUNTED or key == 'textures':
            out.append('%s: the count reads this kind, so its drawn count is a number' % key)
        if not isinstance(row.get('routes'), dict) or any(r not in wp.ROUTES for r in row['routes']):
            out.append('%s: routes must name routes of the census (world_parity.ROUTES)' % key)
    for part in ('seen', 'faults', 'history'):
        for key in doc.get(part) or {}:
            if key not in KEYS:
                out.append('%s: %s is no row' % (part, key))
    out += history_problems(doc.get('history'), ids)
    for key, sightings in (doc.get('seen') or {}).items():
        for s in sightings:
            if s.get('verdict') not in VERDICTS or s.get('how') not in HOWS:
                out.append('seen %s: verdict one of %s, how one of %s' % (key, ', '.join(VERDICTS), ', '.join(HOWS)))
            if not VERSION.match(str(s.get('version', ''))) or not DATE.match(str(s.get('date', ''))):
                out.append('seen %s: a version and a date' % key)
            if s.get('entry') not in ids:
                out.append('seen %s: the entry %s is not in the register' % (key, s.get('entry')))
            if not str(s.get('what', '')).strip():
                out.append('seen %s: what was seen, in one line' % key)
    for key, entries in (doc.get('faults') or {}).items():
        for i in entries:
            if i not in ids:
                out.append('faults %s: %s is not in the register' % (key, i))
    if page_text_now is not None and not out:
        try:
            if page_text(doc, page_text_now) != page_text_now:
                out.append('%s is stale: run tools/world_effects.py render' % PAGE.name)
        except ValueError as exc:
            out.append(str(exc))
    return out


def history_problems(history, ids, root=ROOT):
    """Every reason HISTORY (the data's "history" part) is not valid: every kind has its list (empty: nothing draws or
    animates it); a method names its code (files of ROOT), a text its first file holds (unless it was replaced: until
    names the version it ended in), the version and commit that brought it in, and its newest sighting in play (a
    register entry of IDS) or none."""
    if not isinstance(history, dict):
        return ['history: a list of methods for every kind (tools/world_effects.py history_problems)']
    out = ['history: %s has no list (an empty one when nothing draws or animates it)' % key
           for key in KEYS if not isinstance(history.get(key), list)]
    for key, methods in history.items():
        for m in methods if isinstance(methods, list) else []:
            name = '%s %r' % (key, m.get('method')) if isinstance(m, dict) else key
            if not isinstance(m, dict) or not str(m.get('method', '')).strip():
                out.append('history %s: a method, by what it does' % key)
                continue
            code = m.get('code')
            if not isinstance(code, list) or not code or not all(isinstance(p, str) and p for p in code):
                out.append('history %s: its code, a list of files' % name)
                continue
            missing = [p for p in code if not (root / p).is_file()]
            needle = m.get('needle')
            if not isinstance(needle, str) or not needle:
                out.append('history %s: a text of its code (needle) that shows the method is there' % name)
            elif missing and not m.get('until'):
                out.append('history %s: %s is not in the tree' % (name, ', '.join(missing)))
            elif not m.get('until') and needle not in (root / code[0]).read_text(encoding='utf-8', errors='replace'):
                out.append('history %s: %s does not hold %r (a replaced method names until)' % (name, code[0], needle))
            if not VERSION.match(str(m.get('since', ''))) or not COMMIT.match(str(m.get('commit', ''))) or \
                    (m.get('until') is not None and not VERSION.match(str(m['until']))):
                out.append('history %s: since a version, the commit that brought it in, until a version or none' % name)
            if m.get('note') is not None and not str(m['note']).strip():
                out.append('history %s: an empty note' % name)
            seen = m.get('seen')
            if seen is None:
                continue
            if not isinstance(seen, dict) or seen.get('verdict') not in ('drawn', 'wrong-look') or \
                    seen.get('how') not in HISTORY_HOWS or seen.get('moving') not in MOVING:
                out.append('history %s: seen with a verdict (drawn, wrong-look), how (%s) and moving (%s)' % (
                    name, ', '.join(HISTORY_HOWS), ', '.join(MOVING)))
                continue
            if not VERSION.match(str(seen.get('version', ''))) or not DATE.match(str(seen.get('date', ''))):
                out.append('history %s: seen with a version and a date' % name)
            if seen.get('entry') not in ids:
                out.append('history %s: the entry %s is not in the register' % (name, seen.get('entry')))
            if not str(seen.get('what', '')).strip():
                out.append('history %s: what was seen, in one line' % name)
    return out


# ---------------------------------------------------------------- the commands


def take(record_path, data=DATA):
    """The census record RECORD_PATH's world effects into DATA (its sightings and entries kept)."""
    record = json.loads(Path(record_path).read_text(encoding='utf-8'))
    rows = record.get('world_effects')
    if not rows:
        raise ValueError('%s holds no world effects (a census of a run read with the game data, tools/world_parity.py)'
                         % record_path)
    name = (record.get('run') or {}).get('name', '')
    m = RUN_NAME.match(name)
    if not m:
        raise ValueError('the record\'s run %r names no date and version (YYYY_MM_DD_vX.Y.Z[-devN]_...)' % name)
    doc = load(data) if Path(data).is_file() else {}
    run = record.get('run') or {}
    doc['census'] = {'version': m.group(4), 'date': '%s-%s-%s' % m.group(1, 2, 3),
                     'switches': {'glow': bool(run.get('glow_on')), 'effect rows': bool(run.get('efx_on'))},
                     'rows': {key: rows[key] for key in KEYS if key in rows}}
    doc.setdefault('seen', {})
    doc.setdefault('faults', {})
    save(doc, data)
    return doc


def seen(key, version, date, verdict, how, entry, what, data=DATA, bugs=BUGS):
    doc = load(data)
    sighting = {'version': version, 'date': date, 'verdict': verdict, 'how': how, 'entry': entry, 'what': what}
    doc.setdefault('seen', {}).setdefault(key, []).append(sighting)
    bad = problems(doc, register(bugs))
    if bad:
        raise ValueError('; '.join(bad))
    save(doc, data)
    return doc


def faults(key, ids, data=DATA, bugs=BUGS):
    """The register entries of the row KEY become IDS (an empty list clears them)."""
    doc = load(data)
    doc.setdefault('faults', {})[key] = list(dict.fromkeys(ids))
    if not doc['faults'][key]:
        del doc['faults'][key]
    bad = problems(doc, register(bugs))
    if bad:
        raise ValueError('; '.join(bad))
    save(doc, data)
    return doc


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('take')
    t.add_argument('record', type=Path)
    f = sub.add_parser('faults')
    f.add_argument('key', choices=KEYS)
    f.add_argument('ids', nargs='*')
    s = sub.add_parser('seen')
    s.add_argument('key', choices=KEYS)
    s.add_argument('--version', required=True)
    s.add_argument('--date', required=True)
    s.add_argument('--verdict', required=True, choices=sorted(VERDICTS))
    s.add_argument('--how', required=True, choices=HOWS)
    s.add_argument('--entry', required=True)
    s.add_argument('--what', required=True)
    sub.add_parser('render')
    sub.add_parser('check')
    args = p.parse_args(argv)
    try:
        if args.cmd == 'take':
            take(args.record)
        elif args.cmd == 'seen':
            seen(args.key, args.version, args.date, args.verdict, args.how, args.entry, args.what)
        elif args.cmd == 'faults':
            faults(args.key, args.ids)
        if args.cmd in ('take', 'seen', 'faults', 'render'):
            print('world effects: %s %s' % (PAGE.relative_to(ROOT), 'written' if render() else 'unchanged'))
            return 0
        bad = problems(load(), register(), PAGE.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        print('world effects: %s' % exc, file=sys.stderr)
        return 1
    for line in bad:
        print('world effects: ' + line, file=sys.stderr)
    if not bad:
        doc = load()
        print('world effects: %d kinds, the page follows the data (%s, %s)' % (
            len(KEYS), doc['census']['version'], doc['census']['date']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
