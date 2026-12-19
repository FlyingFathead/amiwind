#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Game parity tracker (GAME-PARITY-TRACKER-60): docs/game-features.json is the source, docs/GAME_FEATURES.md is
generated. The dialogue tracker's twin (tools/dialogue_features.py), over the whole base game.

Usage:
  game_features.py render     rewrite docs/GAME_FEATURES.md from the JSON
  game_features.py check      validate the JSON (schema, states, proofs, register IDs) and fail if the page is stale

One row per system of the base game: its state (done, partial, missing), what it is, the reference that decides how
it should behave (OpenMW 0.51, or a page of the UESP mirror), the proof (a test file, a document or an in-game
session) and what is missing. A done or partial row names its proof, and every tests/, docs/ or tools/ path in a proof
must exist. The sub-trackers (dialogue) are read from their own JSON, so their numbers here cannot go stale.

Since 10 December 2026 (ROADMAP-AUTO-SYNC-73) a row's state is written from its stage by tools/complete_game.py move
(docs/feature-moves.json holds every move), and its work items and register entries are drawn from the trackers'
own links (the items' area, counted in docs/complete-game.json; the open entries' feature field in
docs/bugs/bugs.json); the typed "todo" and "bugs" lists stay empty and the check refuses ids typed into them.

Since 18 December 2026 (PROOF-LEVELS-AUTO-TRIES-75) the page shows each row's proof in play: the lowest proof level of
the claims on it in the macro library's claims list (tests/macros/claims.json, by the claim's row; a claim on a part
counts with its row), computed by tools/macro_library.py; a row no claim names shows "no macro yet". Read, never
written into the data.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs' / 'game-features.json'
OUT = ROOT / 'docs' / 'GAME_FEATURES.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
DIALOGUE = ROOT / 'docs' / 'dialogue-features.json'
MWSCRIPT = ROOT / 'docs' / 'mwscript-features.json'
ROAD = ROOT / 'docs' / 'complete-game.json'
LINKS_SHOWN = 12        # the open register entries a row names on the page; the rest are counted
SCHEMA = 'game-features 1'
STATES = ('done', 'partial', 'missing')
AREAS = [('world', 'World and interiors'), ('actors', 'Actors and behaviour'), ('player', 'The player'),
         ('combat', 'Combat, death and the law'), ('magic', 'Magic'), ('items', 'Items, containers and trade'),
         ('story', 'Dialogue, voices, journal and factions'), ('scripts', 'MWScript'),
         ('sound-ui', 'Sound, music and the interface')]
KEYS = {'id', 'name', 'area', 'state', 'what', 'reference', 'proof', 'missing', 'bugs', 'todo'}
REQUIRED = {'id', 'name', 'area', 'state', 'what', 'reference', 'bugs', 'todo'}
ID_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
BUG_RE = re.compile(r'^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$')
PATH_RE = re.compile(r'\b((?:tests|docs|tools)/[A-Za-z0-9_./-]*[A-Za-z0-9_])')
GENERATED = ('<!-- Generated whole by tools/game_features.py render from docs/game-features.json; '
             'do not edit by hand. -->')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
MW_INTS = ('table_functions', 'carried_out', 'used_by_game', 'scripts_total', 'scripts_compile', 'scripts_run_whole')


def load(path=DATA):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def dumps(doc):
    """The data in the file's own layout (a row's id, name, area and state on its first line, then one line per text,
    its links on the last; a blank line between the areas), so a tool's write changes only the lines it changes."""
    d = lambda v: json.dumps(v, ensure_ascii=False)
    lines = ['{']
    for k, v in doc.items():
        if k == 'features':
            continue
        if isinstance(v, dict):
            lines.append('  %s: {' % d(k))
            lines += ['    %s: %s,' % (d(a), d(b)) for a, b in v.items()]
            lines[-1] = lines[-1].rstrip(',')
            lines.append('  },')
        else:
            lines.append('  %s: %s,' % (d(k), d(v)))
    lines.append('  "features": [')
    prev = None
    for n, f in enumerate(doc['features']):
        if prev is not None and f['area'] != prev:
            lines.append('')
        prev = f['area']
        head = ', '.join('%s: %s' % (d(k), d(f[k])) for k in ('id', 'name', 'area', 'state'))
        body = ['%s: %s' % (d(k), d(f[k])) for k in f if k not in ('id', 'name', 'area', 'state', 'bugs', 'todo')]
        tail = ', '.join('%s: %s' % (d(k), d(f[k])) for k in ('bugs', 'todo') if k in f)
        rows = ['    {' + head] + ['     ' + b for b in body] + (['     ' + tail] if tail else [])
        lines += [r + ',' for r in rows[:-1]] + [rows[-1] + ('}' if n == len(doc['features']) - 1 else '},')]
    lines += ['  ]', '}']
    return '\n'.join(lines) + '\n'


def save(doc, path=DATA):
    Path(path).write_text(dumps(doc), encoding='utf-8', newline='\n')


def version():
    return (ROOT / 'VERSION').read_text(encoding='utf-8').strip()


def long_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%d %s %d' % (d, MONTHS[m - 1], y)


def register_ids():
    data = json.loads(BUGS.read_text(encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('bugs', [])
    return {b['id'] for b in rows if isinstance(b, dict) and 'id' in b}


def problems(doc, bug_ids=None, root=ROOT):
    """Every reason the JSON is not valid, as one line each."""
    out = []
    if doc.get('schema') != SCHEMA:
        out.append('schema must be %r' % SCHEMA)
    if not re.match(r'^\d{4}-\d\d-\d\d$', str(doc.get('updated', ''))):
        out.append('updated must be YYYY-MM-DD')
    m = doc.get('mwscript') or {}
    if any(not isinstance(m.get(k), int) for k in MW_INTS):
        out.append('mwscript needs the whole numbers %s' % ', '.join(MW_INTS))
    elif m['carried_out'] > m['table_functions'] or m['scripts_run_whole'] > m['scripts_compile'] \
            or m['scripts_compile'] > m['scripts_total']:
        out.append('mwscript: counts are out of order')
    if m.get('used_and_carried_out') is not None and not isinstance(m.get('used_and_carried_out'), int):
        out.append('mwscript.used_and_carried_out is a whole number or null (pending)')
    seen, areas = set(), {k for k, _ in AREAS}
    for f in doc.get('features', []):
        fid = f.get('id', '?')
        if set(f) - KEYS:
            out.append('%s: unknown keys %s' % (fid, sorted(set(f) - KEYS)))
        if REQUIRED - set(f):
            out.append('%s: missing keys %s' % (fid, sorted(REQUIRED - set(f))))
        if not ID_RE.match(fid) or fid in seen:
            out.append('%s: id must be lower-case words with dashes, once' % fid)
        seen.add(fid)
        if f.get('area') not in areas:
            out.append('%s: area must be one of %s' % (fid, sorted(areas)))
        if f.get('state') not in STATES:
            out.append('%s: state must be one of %s' % (fid, STATES))
        if f.get('state') in ('done', 'partial') and not f.get('proof'):
            out.append('%s: a done or partial row names its proof' % fid)
        if f.get('state') == 'partial' and not f.get('missing'):
            out.append('%s: a partial row says what is missing' % fid)
        if f.get('state') == 'done' and f.get('missing'):
            out.append('%s: a done row has nothing missing' % fid)
        for p in PATH_RE.findall(f.get('proof') or ''):
            if not (root / p).exists():
                out.append('%s: proof names %s, which does not exist' % (fid, p))
        # the links are the trackers' own (ROADMAP-AUTO-SYNC-73, 10 December 2026): a work item names its row by its
        # area, a register entry by its feature field, and the page draws both from there; the typed lists went stale
        # (47 of 115 typed work items were done, 23 of 56 typed entries fixed or closed), so they stay empty here (the
        # keys are kept for the readers of older versions)
        for field, what in (('todo', 'work item'), ('bugs', 'register entry')):
            if f.get(field):
                out.append('%s: %s lists %s ids by hand (%s); a %s names its row itself (its %s), and the page draws '
                           'them from there' % (fid, field, what, ', '.join(map(str, f[field][:6])), what,
                                                'area' if field == 'todo' else 'feature field'))
    if not doc.get('features'):
        out.append('no features')
    return out


def tally(feats):
    return {s: sum(1 for f in feats if f['state'] == s) for s in STATES}


def links():
    """({row: {P0..P3}}, {row: [open register ids]}): a row's open work items, counted by priority in the road's data
    (tools/complete_game.py measure --todo counts them from the items' area, a part's counted with its feature), and its
    open register entries by their feature field (a part's with the feature it belongs to)."""
    road = json.loads(ROAD.read_text(encoding='utf-8')) if ROAD.is_file() else {'features': []}
    work = {f['key']: f.get('todo') or {} for f in road['features']}
    parent = {c['key']: c['parent'] for c in road.get('children') or []}
    data = json.loads(BUGS.read_text(encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('bugs', [])
    faults = {}
    for b in sorted((b for b in rows if isinstance(b, dict) and 'id' in b), key=lambda b: b['id']):
        k, seen = b.get('feature'), set()
        if not k or b.get('state') != 'open':
            continue
        while k in parent and k not in seen:
            seen.add(k)
            k = parent[k]
        faults.setdefault(k, []).append(b['id'])
    return work, faults


PROOF_LEVEL_NAMES = ('not seen in play', 'seen in play by an automated run', 'confirmed by a reviewer',
                     'approved by the maintainer')
NO_MACRO = 'no macro yet'


def claim_levels(root=ROOT):
    """{row id: [(claim id, its proof level dict), ...]} of the claims of the macro library's claims list
    (tests/macros/claims.json) by their row, a claim on a part of a row counted with the row it belongs to (the parts of
    docs/complete-game.json); each claim's level computed by tools/macro_library.py proof_level from the tries ledger and
    the review and approval records (PROOF-LEVELS-AUTO-TRIES-75). A reader only: nothing is written into this data. {}
    when the library cannot be read."""
    try:
        import macro_library as ml
        lib = ml.Library(Path(root))
        claims = (lib.claims() or {}).get('claims') or []
        levels = ml.proof_levels(lib)
        road = json.loads((Path(root) / 'docs' / 'complete-game.json').read_text(encoding='utf-8'))
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
    parent = {c['key']: c['parent'] for c in road.get('children') or []}
    out = {}
    for c in claims:
        if not isinstance(c, dict) or not isinstance(c.get('id'), str) or not isinstance(c.get('row'), str):
            continue
        k, seen = c['row'], set()
        while k in parent and k not in seen:
            seen.add(k)
            k = parent[k]
        out.setdefault(k, []).append((c['id'], ml.proof_level(lib, c, levels=levels)))
    return out


def proof_cell(row_id, levels):
    """A row's proof in play: the lowest level of the claims on it, with how many there are and how many have no entry
    yet; 'no macro yet' for a row no claim names."""
    mine = levels.get(row_id) or []
    if not mine:
        return NO_MACRO
    low = min(lv['level'] for _, lv in mine)
    bare = sum(1 for _, lv in mine if lv.get('entry') is None)
    return '%d, %s (%d claim%s%s)' % (low, PROOF_LEVEL_NAMES[low], len(mine), '' if len(mine) == 1 else 's',
                                     ', %d with no macro yet' % bare if bare else '')


def render(doc, levels=None):
    """docs/GAME_FEATURES.md from the data; LEVELS: the claims' proof levels by row (claim_levels when None)."""
    levels = claim_levels() if levels is None else levels
    feats = doc['features']
    total = tally(feats)
    m = doc['mwscript']
    lines = ['# Game features', '', '_Last updated with AmiWind v%s (%s)._' % (version(), long_date(doc['updated'])),
             '', GENERATED, '', doc['intro'], '',
             '**%d of %d systems done**, %d partial, %d missing.' % (total['done'], len(feats), total['partial'],
                                                                     total['missing']), '',
             '| Area | Done | Partial | Missing | Systems |', '| --- | ---: | ---: | ---: | ---: |']
    for key, title in AREAS:
        rows = [f for f in feats if f['area'] == key]
        c = tally(rows)
        lines.append('| %s | %d | %d | %d | %d |' % (title, c['done'], c['partial'], c['missing'], len(rows)))
    lines.append('| **All** | **%d** | **%d** | **%d** | **%d** |' % (total['done'], total['partial'], total['missing'],
                                                                      len(feats)))
    lines += ['', 'A row counts the system, not its size: a done row can be small and a missing one large. '
              'The references are OpenMW 0.51 for behaviour (read for the rules, nothing copied) and the pages '
              'of the UESP mirror for the original\'s numbers.', '',
              '## Measured: MWScript', '',
              '%s.' % m['source'], '',
              '| | Count |', '| --- | ---: |',
              '| Functions and instructions in the compiler\'s table | %s |' % '{:,}'.format(m['table_functions']),
              '| Carried out by the interpreter and the host | %s (%.1f %%) |'
              % ('{:,}'.format(m['carried_out']), 100.0 * m['carried_out'] / m['table_functions']),
              '| Distinct functions the game\'s scripts use (%s) | %s |' % (m['used_measured'],
                                                                           '{:,}'.format(m['used_by_game'])),
              '| Of those, carried out | %s |' % ('{:,}'.format(m['used_and_carried_out'])
                                                  if m.get('used_and_carried_out') is not None else 'used: pending'),
              '| Scripts in the three masters | %s |' % '{:,}'.format(m['scripts_total']),
              '| Scripts that compile | %s |' % '{:,}'.format(m['scripts_compile']),
              '| Scripts that run whole (%s) | %s (%.1f %%) |' % (m['scripts_measured'],
                                                                 '{:,}'.format(m['scripts_run_whole']),
                                                                 100.0 * m['scripts_run_whole'] / m['scripts_total']),
              '', m['note'], '']
    lines += ['## Sub-trackers', '', 'Each has its own source file and its own check.', '',
              '| Tracker | Headline |', '| --- | --- |']
    if DIALOGUE.is_file():
        d = tally(json.loads(DIALOGUE.read_text(encoding='utf-8'))['features'])
        n = sum(d.values())
        lines.append('| [Dialogue features](DIALOGUE_FEATURES.md) | %d of %d done, %d partial, %d missing |'
                     % (d['done'], n, d['partial'], d['missing']))
    if MWSCRIPT.is_file():
        s = json.loads(MWSCRIPT.read_text(encoding='utf-8'))['scripts']
        lines.append('| [MWScript features](MWSCRIPT_FEATURES.md) | %d of %d scripts run, %d use a function the '
                     'interpreter lacks |' % (sum(1 for r in s if r['state'] == 'runs'), len(s),
                                              sum(1 for r in s if r['state'] == 'missing-function')))
    lines += ['| [Voices and sounds](VOICE_FEATURES.md) | per kind of line, with its proof |',
              '| [CHIM features](chim/FEATURES.md) | engine features with measured gains |',
              '| [World, cell by cell](chim/CELL_TRACKER.md) | every cell converted and audited |',
              '| [CHIM progress](chim/PROGRESS_TRACKER.md) | the island by region |',
              '| [Asset coverage](ASSET_COVERAGE.md) | what of the original\'s assets is integrated |',
              '| [Older trackers](trackers/README.md) | world progress, entities and points of interest, first versions |',
              '']
    work, faults = links()
    lines += ['## The systems', '',
              'The work items and register entries of a row are drawn from the trackers themselves: a work item names '
              'its row (or a part of it) by its area and is counted here by priority, and an open register entry names '
              'it by its feature field. The stage of each row, with every move and its evidence, is on the '
              '[roadmap](ROADMAP.md#the-road-to-a-feature-complete-game).', '',
              'The proof in play of a row is the lowest proof level of the claims on it in the macro library\'s claims '
              'list ([tests/macros/claims.json](../tests/macros/claims.json)), each computed from the recorded tries '
              'and their reviews: 0 not seen in play, 1 seen in play by an automated run, 2 confirmed by a reviewer, 3 '
              'approved by the maintainer ([tests/macros/README.md](../tests/macros/README.md#proof-levels)); a row no '
              'claim names shows %s.' % NO_MACRO, '']
    for key, title in AREAS:
        rows = [f for f in feats if f['area'] == key]
        lines += ['### ' + title, '', '| System | State | Proof in play | What | Reference | Proof | Missing | Open work '
                  'items | Open register entries |', '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
        for f in rows:
            ids = faults.get(f['id'], [])
            shown = ', '.join('[%s](bugs/%s.md)' % (b, b) if (ROOT / 'docs' / 'bugs' / ('%s.md' % b)).is_file()
                              else b for b in ids[:LINKS_SHOWN])
            bugs = ('%d: %s%s' % (len(ids), shown, ' and %d more' % (len(ids) - LINKS_SHOWN)
                                  if len(ids) > LINKS_SHOWN else '')) if ids else '-'
            counts = work.get(f['id']) or {}
            items = ', '.join('%s %d' % (p, counts[p]) for p in ('P0', 'P1', 'P2', 'P3') if counts.get(p)) or '-'
            cells = [f['name'], f['state'], proof_cell(f['id'], levels), f['what'], f['reference'],
                     f.get('proof') or '-', f.get('missing') or '-', items, bugs]
            lines.append('| ' + ' | '.join(x.replace('|', '/').replace('\n', ' ') for x in cells) + ' |')
        lines.append('')
    # the contents list doc_toc.py gives every page past its length (150 lines), so the two tools agree on the page
    import doc_toc
    return doc_toc.render('\n'.join(lines).rstrip('\n') + '\n')


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ('render', 'check'):
        print(__doc__)
        return 2
    doc = load()
    bad = problems(doc, register_ids())
    if bad:
        print('\n'.join('game features: ' + b for b in bad))
        return 1
    if argv[0] == 'render':
        OUT.write_text(render(doc), encoding='utf-8', newline='\n')
        print('wrote %s' % OUT.relative_to(ROOT))
        return 0
    if not OUT.is_file() or OUT.read_text(encoding='utf-8') != render(doc):
        print('game features: docs/GAME_FEATURES.md is stale: run tools/game_features.py render')
        return 1
    print('game features ok: %d rows' % len(doc['features']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
