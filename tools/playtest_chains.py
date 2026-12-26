#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The end-to-end runs of the Playtest page (TOOLKIT-PLAYTEST-LANE-FILTER-E2E-77; docs/PLAYTEST_PAGE.md, "End to end").

An end-to-end run is one quest line played in one session: the quest's rungs in their order, each started by the
console's `dbgscript run NAME` once the one before it has ended, so each plays on from the game the one before it left,
as `dbg scripts chain` plays the main quest in the game. Each quest has two such runs, one for each lane of the page:

  honest    only honest parts: an entry whose kind is full-gameplay or recorded and that declares no shortcut (the
            Playtest starter's own lane rule). It stops at the first rung that has no honest part and says so:
            "honest as far as rung N; rung N+1 has no honest segment yet".
  assisted  any part: the main quest as the game's chain plays it (tools/macro_library.py chain_steps: the rung's entry,
            or its first played variant from the same start when the entry takes a shortcut, then its bridge).

The rung order of each quest:

  main      tests/macros/main-chain.json (tools/main_chain.py), rung 0 to the end.
  tribunal  tools/quest_ladder.py TRIBUNAL_CHART, row by row: each row's rungs, then its played levelling block. Its
            first rung starts from a save the main quest keeps, so the run first plays the main quest's rungs up to the
            rung that keeps it (in the same lane), then the Tribunal's. It stops at the first row with no rung.
  bloodmoon the quest ladder has no rung order for Bloodmoon yet: both rows say so and play nothing.

What each row says of its last tries comes from the tries ledger (tests/macros/tries.json): how many of its parts passed
at their last try, in a row from the first, and the first that did not (FAILED, or no try yet) with its build; its
length is the sum of each part's last passing try's time, when every part has one.

  python3 tools/playtest_chains.py list [--json]       the six rows
  python3 tools/playtest_chains.py session QUEST LANE  the session script of one row (the harness's script form)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = str(Path(__file__).resolve().parent)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import macro_library as ml   # noqa: E402
import main_chain            # noqa: E402

LANES = ('honest', 'assisted')
HONEST_KINDS = ('full-gameplay', 'recorded')     # the Playtest starter's lane rule, with no declared shortcut
QUESTS = (('main', 'Main quest'), ('tribunal', 'Tribunal'), ('bloodmoon', 'Bloodmoon'))
GROUP = 'End to end'                              # the plays group the Playtest page lists these rows in
LOADED_S = 180                                    # until loaded, before each part


def shortcuts(h):
    """The shortcuts a header declares (its shortcuts row, 'none' left out)."""
    v = h.get('shortcuts')
    if isinstance(v, str):
        v = v.split(',')
    return [str(x).strip() for x in v or () if str(x).strip() and str(x).strip() != 'none']


def lane_of(e):
    """honest when the entry's kind is full-gameplay or recorded and it declares no shortcut; else assisted."""
    h = (e or {}).get('header') or {}
    return 'honest' if h.get('kind') in HONEST_KINDS and not shortcuts(h) else 'assisted'


def _part(at, e, role):
    return {'at': at, 'name': e['name'], 'role': role, 'lane': lane_of(e), 'kind': e['header'].get('kind') or ''}


def _stop(at, why):
    return {'at': at, 'why': why}


def main_parts(lib, lane, data=None):
    """([part], stop or None): the main quest's rungs in order in LANE. A part is {at, name, role (r the rung's entry,
    v a variant from the same start, b its bridge), lane, kind}; the stop {at, why} names the first rung it cannot
    play."""
    data = main_chain.load(lib.root) if data is None else data
    if not data or '_error' in data or not isinstance(data.get('rungs'), list):
        return [], _stop('rung 0', 'cannot be read: %s does not read' % main_chain.CHAIN)
    out = []
    for r in main_chain.resolve(lib, data):
        at = 'rung %d' % r['rung']
        e = r['e']
        if not e:
            return out, _stop(at, 'is not in the library yet')
        start = e['header'].get('start')
        cands = [(e, 'r')] + [(v['e'], 'v') for v in r['variants'] if v['e'] and v['e']['header'].get('start') == start]
        if lane == 'honest':
            pick = next((c for c in cands if lane_of(c[0]) == 'honest'), None)
            if not pick:
                return out, _stop(at, 'has no honest segment yet')
        else:
            pick = cands[0]
            if e['header'].get('kind') not in ml.PLAYED_KINDS:
                pick = next((c for c in cands[1:] if c[0]['header'].get('kind') in ml.PLAYED_KINDS), pick)
        parts = [_part(at, pick[0], pick[1])]
        b = r.get('bridge')
        if b:
            if not b['e']:
                return out, _stop(at, 'has no way on to the next rung\'s save in the library yet (%s)' % b['entry'])
            if lane == 'honest' and lane_of(b['e']) != 'honest':
                return out, _stop(at, 'has no honest segment yet (the way on to the next rung\'s save, %s, is '
                                      'assisted)' % b['entry'])
            parts.append(_part(at, b['e'], 'b'))
        out += parts
    return out, None


def _tribunal_chart():
    import quest_ladder
    return quest_ladder.TRIBUNAL_CHART


def tribunal_parts(lib, lane, data=None, chart=None):
    """([part], stop or None): the main quest up to the save the Tribunal's first rung starts from, then the
    Tribunal's rows in the quest ladder's order (each row's rungs, then its levelling block), in LANE."""
    chart = _tribunal_chart() if chart is None else chart
    out, prev = [], None
    for row in chart:
        at_row = '%s (%s)' % (row['title'], row['order'])
        names = list(row.get('rungs') or ()) + list(row.get('levelling') or ())
        if not names:
            return out, _stop(at_row, 'has no segment yet')
        for k, name in enumerate(names, 1):
            at = at_row + (', part %d of %d' % (k, len(names)) if len(names) > 1 else '')
            e = main_chain.real(lib, name)
            if not e:
                return out, _stop(at, 'is not in the library yet (%s)' % name)
            start = e['header'].get('start') or {}
            if prev is None:
                if start.get('kind') != 'save':
                    return out, _stop(at, 'starts from %s, not from a save the main quest keeps' % start.get('kind'))
                lead, stop = main_parts(lib, lane, data)
                # the part that keeps the save: the entry the start row names, or the one the lane plays in its place
                # (a variant of that rung, which keeps the same save)
                keep = next((i for i, p in enumerate(lead) if p['name'].lower() == str(start.get('from')).lower()),
                            None)
                if keep is None:
                    keep = next((i for i, p in enumerate(lead) if str(start.get('save')).lower() in
                                 [s.lower() for s in main_chain.saves_of(lib.get(p['name']))]), None)
                if keep is None:
                    if stop:
                        return [dict(p, at='main quest ' + p['at']) for p in lead], \
                            _stop('main quest ' + stop['at'], stop['why'] + ', on the way to the save the '
                                                                            'Tribunal starts from')
                    return out, _stop(at, 'starts from %s of %s, which the main quest\'s chain does not play'
                                      % (start.get('save'), start.get('from')))
                out = [dict(p, at='main quest ' + p['at']) for p in lead[:keep + 1]]
            elif start.get('kind') != 'save' or str(start.get('from')).lower() != prev.lower():
                return out, _stop(at, 'starts from %s, not from the save of the part before it (%s)'
                                  % (start.get('from') or start.get('kind'), prev))
            if lane == 'honest' and lane_of(e) != 'honest':
                return out, _stop(at, 'has no honest segment yet')
            out.append(_part(at, e, 'r'))
            prev = e['name']
    return out, None


def parts_of(lib, quest, lane, data=None):
    if quest == 'main':
        return main_parts(lib, lane, data)
    if quest == 'tribunal':
        return tribunal_parts(lib, lane, data)
    return [], _stop('Bloodmoon', 'has no rung order in the quest ladder yet')


def reach_text(lane, parts, stop):
    """How far the row goes: "honest as far as rung N; rung N+1 has no honest segment yet"."""
    if not stop:
        return 'all of it: %d parts, to %s' % (len(parts), parts[-1]['at']) if parts else 'nothing to play'
    said = '%s %s' % (stop['at'], stop['why'])
    return said if not parts else '%s as far as %s; %s' % (lane, parts[-1]['at'], said)


def last_tries(rows):
    """{entry (lower case): (its last try, its last PASS try)} out of the ledger's rows, in the order written."""
    out = {}
    for r in rows:
        k = r['entry'].lower()
        last, ok = out.get(k, (None, None))
        out[k] = (r, r if r.get('result') == 'PASS' else ok)
    return out


def history(parts, tries):
    """{passed, of, text, at, entry, result, version, build, date, minutes, known}: the ledger's last tries of PARTS."""
    n, passed = len(parts), 0
    for p in parts:
        t = tries.get(p['name'].lower(), (None, None))[0]
        if not t or t.get('result') != 'PASS':
            break
        passed += 1
    took = [tries.get(p['name'].lower(), (None, None))[1] for p in parts]
    took = [t.get('took') for t in took if t and isinstance(t.get('took'), (int, float)) and t.get('took') > 0]
    out = {'passed': passed, 'of': n, 'at': None, 'entry': None, 'result': None, 'version': None, 'build': None,
           'date': None, 'known': len(took), 'minutes': round(sum(took) / 60.0, 1) if n and len(took) == n else None}
    if not n:
        out['text'] = ''
        return out
    if passed == n:
        t = max((tries[p['name'].lower()][0] for p in parts), key=lambda r: (r.get('date') or '', r.get('time') or ''))
        out.update(result='PASS', version=t.get('version'), build=t.get('build'), date=t.get('date'))
        out['text'] = 'Last tries: every part passed (%d of %d), the newest on %s (build %s, %s)' % (
            passed, n, t.get('version'), t.get('build'), t.get('date'))
        return out
    p = parts[passed]
    t = tries.get(p['name'].lower(), (None, None))[0]
    out.update(at=p['at'], entry=p['name'])
    head = 'Last tries: %d of %d parts passed in a row' % (passed, n) if passed else 'Last tries: none passed from the first'
    if t:
        out.update(result=t.get('result'), version=t.get('version'), build=t.get('build'), date=t.get('date'))
        out['text'] = '%s; then %s (%s) %s on %s (build %s, %s)' % (head, p['at'], p['name'], t.get('result'),
                                                                    t.get('version'), t.get('build'), t.get('date'))
    else:
        out.update(result='none')
        out['text'] = '%s; then %s (%s) has no try yet' % (head, p['at'], p['name'])
    return out


def rows(lib, data=None):
    """The six end-to-end rows, each quest honest then assisted: {id, quest, title, lane, label, group, parts, stop,
    reach, playable, map, last, minutes, about}."""
    data = main_chain.load(lib.root) if data is None else data
    tried, _ = ml.ledger(lib)
    tries = last_tries(tried)
    out = []
    for quest, title in QUESTS:
        for lane in LANES:
            parts, stop = parts_of(lib, quest, lane, data)
            first = lib.get(parts[0]['name']) if parts else None
            start = ((first or {}).get('header') or {}).get('start') or {}
            last = history(parts, tries)
            reach = reach_text(lane, parts, stop)
            about = ['%s in one session, %s: %s' % (title, 'only honest parts' if lane == 'honest' else
                                                     'with assisted parts where a rung has no honest one', reach)]
            if last['text']:
                about.append(last['text'])
            out.append({'id': 'e2e.%s.%s' % (quest, lane), 'quest': quest, 'title': title, 'lane': lane,
                        'label': '%s end to end' % title, 'group': GROUP, 'parts': parts, 'stop': stop,
                        'reach': reach, 'playable': bool(parts) and start.get('kind') == 'map',
                        'map': start.get('map') if start.get('kind') == 'map' else None, 'last': last,
                        'minutes': last['minutes'], 'about': '. '.join(about) + '.'})
    return out


def row_of(lib, quest, lane, data=None):
    for r in rows(lib, data):
        if r['quest'] == quest and r['lane'] == lane:
            return r
    raise ml.MacroError('no end-to-end row %s %s (quests: %s; lanes: %s)' % (
        quest, lane, ', '.join(q for q, _ in QUESTS), ', '.join(LANES)))


def session_text(lib, quest, lane, data=None):
    """(the harness session that plays the row QUEST LANE in one session, its start map). Each part's files go into the
    remote folder's awdbg/ once; then each part runs by name (script NAME timeout BUDGET), the next once the one before
    it has completed, and the session fails at the first part that does not complete (tools/engine_smoke.py "script").
    MacroError when the row has nothing to play or a part cannot run in a chain."""
    row = row_of(lib, quest, lane, data)
    if not row['parts']:
        raise ml.MacroError('%s (%s): nothing to play: %s' % (row['label'], lane, row['reach']))
    checked = lib.check()
    out = ['# %s, %s lane, in one session: %d parts (generated by tools/playtest_chains.py session %s %s; do not '
           'edit: regenerate)' % (row['label'], lane, len(row['parts']), quest, lane),
           '# how far it goes: ' + row['reach'],
           '# the parts\' files into the remote folder\'s awdbg/, then each part as the console runs it, from the game the '
           'part before it left']
    seen, runs = set(), []
    for p in row['parts']:
        e = lib.get(p['name'])
        h = e['header']
        errs = [x for x in checked if x.startswith(e['path'])]
        if errs:
            raise ml.MacroError('%s does not pass the library check: %s' % (e['name'], errs[0]))
        if lib.runner(e) != 'dbgscript' or h.get('args'):
            raise ml.MacroError('%s runs as %s: a chain plays .awdbg entries that run alone' % (e['name'], lib.runner(e)))
        if h.get('kind') == 'recorded' and not lib.recording_saved(e):
            raise ml.MacroError('%s is a recording without a save: it runs only alone' % e['name'])
        for m in lib.closure(e):
            if m['name'].lower() in seen:
                continue
            seen.add(m['name'].lower())
            body = Path(m['abs']).read_text(encoding='utf-8').split('\n')
            if body and body[-1] == '':
                body.pop()
            out.append('awdbg %s %d' % (m['name'], len(body)))
            out += body
            if m['header'].get('kind') == 'recorded':
                rec = Path(m['abs']).with_name(m['header']['recording']).read_text(encoding='ascii').split('\n')
                if rec and rec[-1] == '':
                    rec.pop()
                out.append('awrec %s %d' % (m['name'], len(rec)))
                out += rec
        run = ['# %s: %s' % (p['at'], e['name']), 'until loaded %d' % LOADED_S,
               'script %s timeout %d' % (e['name'], h['budget'])]
        if isinstance(h.get('expect'), list):
            run += ['batch macroexpect timeout 60'] + ['assert ' + ml.cond_text(c) for c in h['expect']] + ['end']
        runs += run
    return '\n'.join(out + runs) + '\n', row['map']


def _list_text(rs):
    out = []
    for r in rs:
        out.append('%-9s %-8s %s %s' % (r['quest'], r['lane'], 'playable' if r['playable'] else 'nothing ', r['reach']))
        if r['last']['text']:
            out.append('    ' + r['last']['text'])
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    li = sub.add_parser('list', help='the six end-to-end rows')
    li.add_argument('--json', action='store_true')
    se = sub.add_parser('session', help='the session script of one row')
    se.add_argument('quest', choices=[q for q, _ in QUESTS])
    se.add_argument('lane', choices=LANES)
    ap.add_argument('--root', default=str(ROOT))
    a = ap.parse_args(argv)
    lib = ml.Library(a.root)
    if a.cmd == 'list':
        rs = rows(lib)
        print(json.dumps(rs, indent=1) if a.json else _list_text(rs))
        return 0
    try:
        text, _ = session_text(lib, a.quest, a.lane)
    except ml.MacroError as e:
        print('playtest_chains: %s' % e, file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
