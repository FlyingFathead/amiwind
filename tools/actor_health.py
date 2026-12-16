#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The actor health ledger: every state an actor's health, magicka, fatigue and death can be in, and what shows it
(ACTOR-HEALTH-STATES-74). Standard library only.

    python3 tools/actor_health.py check     exit 1 on a bad row, a pass without its evidence, or a stale page
    python3 tools/actor_health.py page      write docs/ACTOR_HEALTH.md from tests/actor_health/checks.json

The ledger is tests/actor_health/checks.json, one row per state or transition, in ten groups (A to J). Each row has
two statuses, natively and in play, apart:
  native  pass         shown by the tests named in evidence ("tests/FILE.py::TEST [part]", each test found in its
                       file): a test that fails on the fault;
          fail         a known fault: its register ids in fault;
          not checked  no native test: note says what shows it instead;
          by-design    a decision, not a fault: note says which, evidence names the test that keeps it.
  play    pass         seen in a run of the game: play_evidence lists each run with its build, its session file and
                       the place (map id, cell, position, camera) where it was seen;
          fail         seen failing in play: its register ids in fault, the run in play_evidence;
          not checked  not run in the game yet.
A pass without its evidence is refused, natively and in play: a row is passed by a test or a run that would show the
fault, never by being written down. A row is done only when both say pass (or the native one by-design)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = 'tests/actor_health/checks.json'
PAGE = 'docs/ACTOR_HEALTH.md'
GROUPS = {
    'A': 'Where the values live',
    'B': 'A hurt resident stays hurt (80 to 50)',
    'C': 'Every way a fight starts',
    'D': 'Health, magicka and fatigue alike',
    'E': 'Death below 1',
    'F': 'Every reader of health and death',
    'G': 'A place left, a save and its load',
    'H': 'The fight sheet and the record, frame by frame',
    'I': 'The player',
    'J': 'The tests\' inputs and where they come from',
}
NATIVE = ('pass', 'fail', 'not checked', 'by-design')
PLAY = ('pass', 'fail', 'not checked')
FIELDS = ('id', 'group', 'what', 'expected', 'native', 'evidence', 'play', 'play_evidence', 'fault', 'note')
RUN_FIELDS = ('run', 'build', 'session', 'place')
EVIDENCE = re.compile(r'^(tests/[\w/]+\.py)::(\w+)(?: \[[^\]]+\])?$')
BUILD = re.compile(r'^v\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?$')
ROW_ID = re.compile(r'^[A-J][0-9]+[a-z]?$')
FAULT_ID = re.compile(r'^[A-Z0-9]+(?:-[A-Z0-9]+)+$')


def load(root=ROOT):
    return json.loads((Path(root) / LEDGER).read_text(encoding='utf-8'))


def evidence_problem(item, root=ROOT):
    """None when ITEM names a test that exists in its file, else what is wrong."""
    m = EVIDENCE.match(item)
    if not m:
        return 'evidence %r is not "tests/FILE.py::TEST [part]"' % item
    path = Path(root) / m.group(1)
    if not path.is_file():
        return 'evidence %r: no file %s' % (item, m.group(1))
    if not re.search(r'^\s*def %s\(' % re.escape(m.group(2)), path.read_text(encoding='utf-8'), flags=re.M):
        return 'evidence %r: no test %s in %s' % (item, m.group(2), m.group(1))
    return None


def run_problem(run):
    """None when RUN (a play_evidence entry) names its run, build, session file and place, else what is wrong."""
    if not isinstance(run, dict) or set(run) != set(RUN_FIELDS):
        return 'play evidence %r does not have exactly %s' % (run, ', '.join(RUN_FIELDS))
    empty = [f for f in RUN_FIELDS if not str(run[f]).strip()]
    if empty:
        return 'play evidence of run %r: empty %s' % (run.get('run'), ', '.join(empty))
    if not BUILD.match(run['build']):
        return 'play evidence of run %r: build %r is not vX.Y.Z[-devN]' % (run['run'], run['build'])
    return None


def row_problems(row, root=ROOT):
    rid = row.get('id', '?')
    missing = [f for f in FIELDS if f not in row]
    if missing:
        return ['%s: missing %s' % (rid, ', '.join(missing))]
    out = []
    if not ROW_ID.match(rid) or row['group'] != rid[0] or row['group'] not in GROUPS:
        out.append('%s: the id is not its group letter and a number' % rid)
    if not row['what'].strip() or not row['expected'].strip():
        out.append('%s: no what or no expected' % rid)
    native, play = row['native'], row['play']
    if native not in NATIVE:
        out.append('%s: native %r is not one of %s' % (rid, native, ', '.join(NATIVE)))
    if play not in PLAY:
        out.append('%s: play %r is not one of %s' % (rid, play, ', '.join(PLAY)))
    for fault in row['fault']:
        if not FAULT_ID.match(fault):
            out.append('%s: fault %r is not a register id' % (rid, fault))
    if native in ('pass', 'by-design'):
        if not row['evidence']:
            out.append('%s: native %s without evidence' % (rid, native))
        for item in row['evidence']:
            problem = evidence_problem(item, root)
            if problem:
                out.append('%s: %s' % (rid, problem))
    if play in ('pass', 'fail'):
        if not row['play_evidence']:
            out.append('%s: play %s without its run' % (rid, play))
    elif row['play_evidence']:
        out.append('%s: play evidence on a row not passed or failed in play' % rid)
    for run in row['play_evidence']:
        problem = run_problem(run)
        if problem:
            out.append('%s: %s' % (rid, problem))
    if 'fail' in (native, play) and not row['fault']:
        out.append('%s: fail without its fault id' % rid)
    if native in ('not checked', 'by-design') and not row['note'].strip():
        out.append('%s: native %s without a note of what shows it' % (rid, native))
    return out


def problems(ledger, root=ROOT):
    out = []
    if ledger.get('schema') != 2 or ledger.get('item') != 'ACTOR-HEALTH-STATES-74':
        out.append('the ledger is not schema 2 of ACTOR-HEALTH-STATES-74')
    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:-dev\d+)? \(\d{1,2} [A-Z][a-z]+ \d{4}\)', ledger.get('updated', '')):
        out.append('"updated" is not "vX.Y.Z[-devN] (D Month YYYY)"')
    rows = ledger.get('rows', [])
    seen = set()
    for row in rows:
        out += row_problems(row, root)
        if row.get('id') in seen:
            out.append('%s: listed twice' % row.get('id'))
        seen.add(row.get('id'))
    for group in GROUPS:
        if not any(r.get('group') == group for r in rows):
            out.append('group %s has no row' % group)
    for fault in ledger.get('faults_covered', []):
        if not any(fault in r.get('fault', []) for r in rows):
            out.append('fault %s is named by no row' % fault)
    return out


def _order(row):
    return int(re.sub(r'\D', '', row['id'])), row['id']


def _shown(row):
    parts = ['`%s`' % e for e in row['evidence']]
    parts += ['in play: %s, %s, %s (%s)' % (r['build'], r['run'], r['place'], r['session']) for r in row['play_evidence']]
    extra = '; '.join(x for x in (row['note'], ', '.join(row['fault'])) if x)
    if extra:
        parts.append(extra)
    return '<br>'.join(parts) or '-'


def render(ledger):
    rows = ledger['rows']

    def tally(key, statuses):
        return ', '.join('%d %s' % (n, s) for s, n in ((s, sum(r[key] == s for r in rows)) for s in statuses) if n)
    done = sum(r['native'] in ('pass', 'by-design') and r['play'] == 'pass' for r in rows)
    lines = ['# Actor health: the states and what shows them', '',
             '_Last updated with AmiWind %s._' % ledger['updated'], '',
             '<!-- generated by tools/actor_health.py page from tests/actor_health/checks.json; do not edit by hand -->',
             '',
             'An actor\'s health, magicka, fatigue and death have one authority: its live record for a person or creature,',
             'and for the player his entity and character sheet. A fight works on a copy, the fight sheet, loaded from the',
             'record when the fight starts and given back every frame, at a death and when the slot is let go. How it',
             'works: [ACTOR_STATE.md](ACTOR_STATE.md). This page lists every state and transition the work covers, what is',
             'expected, and what shows it, natively (a test that fails on the fault) and in play (a run of the game, its',
             'build and the place it was seen). A row is done when both show it.',
             '',
             '%d rows, %d done in both. Native: %s. In play: %s.' % (len(rows), done, tally('native', NATIVE),
                                                                    tally('play', PLAY)),
             '']
    for group, title in GROUPS.items():
        lines += ['## %s. %s' % (group, title), '',
                  '| Row | State or transition | Expected | Native | In play | Shown by |',
                  '| --- | --- | --- | --- | --- | --- |']
        for r in sorted((r for r in rows if r['group'] == group), key=_order):
            lines.append('| %s | %s | %s | %s | %s | %s |' % (r['id'], r['what'], r['expected'], r['native'], r['play'],
                                                              _shown(r)))
        lines.append('')
    # the contents list by the repository's own rule (tools/doc_toc.py: a long page gets one)
    sys.path.insert(0, str(ROOT / 'tools'))
    import doc_toc
    return doc_toc.render('\n'.join(lines).rstrip('\n') + '\n')


def main(argv):
    if len(argv) != 2 or argv[1] not in ('check', 'page'):
        print(__doc__.split('\n\n')[1])
        return 2
    ledger = load()
    if argv[1] == 'page':
        (ROOT / PAGE).write_text(render(ledger), encoding='utf-8', newline='\n')
        print('wrote %s' % PAGE)
        return 0
    found = problems(ledger)
    page = ROOT / PAGE
    if not page.is_file() or page.read_text(encoding='utf-8') != render(ledger):
        found.append('%s is stale: run python3 tools/actor_health.py page' % PAGE)
    for p in found:
        print(p)
    print('actor health ledger: %d rows, %d problems' % (len(ledger.get('rows', [])), len(found)))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
