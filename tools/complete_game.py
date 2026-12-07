#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The road to a feature-complete game (COMPLETE-GAME-VIEW-70): docs/complete-game.json is the source, checked against
docs/complete-game.schema.json and against the trackers it is drawn from; the generated blocks of docs/ROADMAP.md and
the reconcile marks of the roadmap's history page are rendered from it. This tool is the only writer of the JSON.

Usage:
  complete_game.py measure [--todo FILE ...] [--data-files DIR] [--date YYYY-MM-DD]
        draw every tracker-backed record again from its tracker (the progress tracker, docs/game-features.json,
        docs/mwscript-features.json with config/mwscript-effects.json, and with --data-files the journal quests of the
        three masters), and with --todo count each feature's open work items by priority from the TODO files (their
        'area' field; only numbers are kept, never their text); curated fields (the way, a name, the interaction
        classes' states) are kept
  complete_game.py add --from FILE      add or replace curated records (a JSON list of features, or an object with
                                        "features", "children", "reconcile", "redirects"), validated
  complete_game.py set KEY FIELD=VALUE ...   change curated fields of one record (way takes a comma list)
  complete_game.py plan --version V --title T --text X | --drop V    the next-versions entry of a version
  complete_game.py meta intro=TEXT | area:KEY:about=TEXT | outside:KEY=NAME ...   the block's own texts and parts
  complete_game.py check    validate the JSON against the schema and the trackers; fail if a rendered page is stale
  complete_game.py render    write the generated blocks of docs/ROADMAP.md and the history page's reconcile marks
  complete_game.py areas     print every key a TODO item's 'area' may name (features, their parts, then the outside
                             parts)
  complete_game.py tree      print the feature tree: the five areas, their features with their parts, the outside parts

THE FEATURE TREE (TRACKER-FEATURE-LINKING-72, 5 December 2026): a feature may have parts that are followed on their own
("children": the main quest's ending, and within it the first meeting, the chamber fight, the Heart, the collapse and
Azura). A part names its parent (a feature or another part) and carries no state of its own: its state is rolled up from
what is linked to it, a work item by its area and a register entry by its feature field. Every key of the tree (a
feature, a part, an outside part) is a row a work item or a register entry may name. The check refuses a part whose
parent is not in the tree, a loop of parents, a register entry whose feature names no row, and a feature that plays as
the original while an open register entry is linked to it or to one of its parts. A row the progress tracker counts (a
land's open land or its rooms) is computed: it reads partial, with those entries in its bugs and one line in its
missing, while an open register entry names it (or one of its parts) in its feature field, and plays again once they
close; so a measure after the register changes keeps it in step (6 December 2026).

The five areas: the worlds (every space of the three masters, the progress tracker), the game systems (the game
parity tracker, docs/GAME_FEATURES.md), the scripts (the MWScript tracker), the interactive things (the interaction
classes of the game data, counted on 28 November 2026) and the quests (the journal quests of the masters). A state is
plays (as the original), partial, missing or not-checked (in play); the way is original (the game's own data and
rules), openmw (OpenMW's reading of the rules) or amiwind (our own, where the Amiga needs it or it works better).
A record's state must be the one its tracker gives (check refuses any other), a record without a source is refused,
a curated record that says it plays as the original may name no open register entry, and a text a generated page
shows names no id but a register entry the data links: a work item's id stays on the work list (check, and every
command that writes, refuses it).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs' / 'complete-game.json'
SCHEMA = ROOT / 'docs' / 'complete-game.schema.json'
ROADMAP = ROOT / 'docs' / 'ROADMAP.md'
HISTORY = ROOT / 'docs' / 'history' / 'plans' / 'ROADMAP_HISTORY_v0.0.30-v0.0.70.md'
HISTORY_REL = 'history/plans/ROADMAP_HISTORY_v0.0.30-v0.0.70.md'    # from docs/ROADMAP.md
OLD_HISTORY_REL = 'ROADMAP_HISTORY.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
GAME_FEATURES = ROOT / 'docs' / 'game-features.json'
MWSCRIPT = ROOT / 'docs' / 'mwscript-features.json'
EFFECTS = ROOT / 'config' / 'mwscript-effects.json'
PROGRESS = ROOT / 'docs' / 'chim' / 'progress-state.json'

AREAS = ('worlds', 'systems', 'scripts', 'interactions', 'quests')
STATES = ('plays', 'partial', 'missing', 'not-checked')
STATE_LABEL = {'plays': 'plays as the original', 'partial': 'partial', 'missing': 'missing',
               'not-checked': 'not checked in play'}
WAYS = ('original', 'openmw', 'amiwind')
WAY_LABEL = {'original': 'original', 'openmw': 'OpenMW', 'amiwind': 'AmiWind'}
PRIORITIES = ('P0', 'P1', 'P2', 'P3')
LIVE = ('open', 'in_progress', 'waiting')
OPEN_BUG = ('open',)
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
GF_STATE = {'done': 'plays', 'partial': 'partial', 'missing': 'missing'}
GF_WORLDS = ('exterior-world', 'interiors', 'expansions')
LANDS = (('vvardenfell', 'Vvardenfell'), ('mournhold', 'Mournhold'), ('solstheim', 'Solstheim'))
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
# the journal quests by the prefix of their id (lower case, as the game data mostly writes them), in the order of the
# block (measure --data-files)
QUEST_GROUPS = [
    ('quest-main', 'The main quest', ('a1', 'a2', 'b1', 'b2', 'b2a', 'b2b', 'b2c', 'b3', 'b4', 'b5', 'b6', 'b7', 'b8',
                                      'c0', 'c2', 'c3', 'cx')),
    ('quest-hlaalu', 'House Hlaalu', ('hh',)),
    ('quest-redoran', 'House Redoran', ('hr',)),
    ('quest-telvanni', 'House Telvanni', ('ht',)),
    ('quest-fighters', 'The Fighters Guild', ('fg',)),
    ('quest-mages', 'The Mages Guild', ('mg',)),
    ('quest-thieves', 'The Thieves Guild', ('tg',)),
    ('quest-morag-tong', 'The Morag Tong', ('mt',)),
    ('quest-legion', 'The Imperial Legion', ('il',)),
    ('quest-imperial-cult', 'The Imperial Cult', ('ic',)),
    ('quest-temple', 'The Tribunal Temple', ('tt',)),
    ('quest-daedric', 'The Daedric princes', ('da',)),
    ('quest-vampires', 'The vampire clans', ('va',)),
    ('quest-side-vvardenfell', 'Side quests of Vvardenfell', None),          # every other prefix of Morrowind.esm
    ('quest-tribunal-main', 'Tribunal: the main quest', ('tr',)),
    ('quest-tribunal-side', 'Tribunal: side quests', None),                   # every other prefix of Tribunal.esm
    ('quest-bloodmoon-main', 'Bloodmoon: the main quest', ('bm',)),
    ('quest-bloodmoon-colony', 'Bloodmoon: the Raven Rock colony', ('co', 'colony')),
]
TEST_QUESTS = re.compile(r'^\d')        # "11111 test journal": the editor's test record, not a quest
BEGIN = '<!-- BEGIN GENERATED %s: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->'
END = '<!-- END GENERATED %s -->'
BLOCKS = ('COMPLETE-GAME', 'NEXT-VERSIONS', 'ROADMAP-HISTORY')
HISTORY_BLOCKS = ('RECONCILE',)
NEXT_SHOWN = 8          # the open features named per area in the next versions (the rest are in the area's table)
BOX = re.compile(r'^(\s*)- \[([ x])\] (.*)$')
MARK = re.compile(r' _\(Reconciled \d{1,2} [A-Z][a-z]+ \d{4}: .*\)_$')     # the mark ends its line; a note may hold ()
# an id of the register or of the work list ("AREA-WHAT-70"): on a generated page only a register entry the data links
# (COMPLETE-GAME-CHECK-MISSES-PRIVATE-IDS-70; the same words tests/test_complete_game.py looks for on the road)
ID_WORD = re.compile(r'\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b')


# ---------------------------------------------------------------- reading ----------------------------------------------

def load(path=DATA):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(doc, path=DATA):
    if 'children' in doc:                   # the parts of the features sit right after the features
        kids, ordered = doc['children'], {}
        for k, v in doc.items():
            if k != 'children':
                ordered[k] = v
            if k == 'features':
                ordered['children'] = kids
        ordered.setdefault('children', kids)
        doc = ordered
    Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')


def version():
    return (ROOT / 'VERSION').read_text(encoding='utf-8').strip()


def long_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%d %s %d' % (d, MONTHS[m - 1], y)


def register():
    data = json.loads(BUGS.read_text(encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('bugs', [])
    return {b['id']: b for b in rows if isinstance(b, dict) and 'id' in b}


def zero():
    return {p: 0 for p in PRIORITIES}


# ---------------------------------------------------------------- the tree ---------------------------------------------

def children(doc):
    """The parts of the features (the data's "children"), [] when it has none."""
    return list(doc.get('children') or [])


def row_keys(doc):
    """Every key a work item's area or a register entry's feature may name: the features, their parts and the outside
    parts."""
    return ([f['key'] for f in doc['features']] + [c['key'] for c in children(doc)] +
            [p['key'] for p in doc['outside']])


def top_feature(doc, key):
    """The feature a part belongs to (walking up its parents), the key itself for a feature or an outside part, or None
    for a key that is no row (or a loop of parents)."""
    feats = {f['key'] for f in doc['features']} | {p['key'] for p in doc['outside']}
    parent = {c['key']: c['parent'] for c in children(doc)}
    seen = set()
    while key not in feats:
        if key not in parent or key in seen:
            return None
        seen.add(key)
        key = parent[key]
    return key


def roll_up(doc, per):
    """PER ({row key: {P0..P3}}, the counts of count_todo) with every part's counts added to the feature it belongs to:
    a feature's open work is its own and its parts' together. The parts keep their own counts."""
    out = {k: dict(v) for k, v in per.items()}
    for c in children(doc):
        top = top_feature(doc, c['key'])
        if top in out and c['key'] in per:
            for p in PRIORITIES:
                out[top][p] += per[c['key']][p]
    return out


def tree_problems(doc, bugs):
    """The tree's own rules (TRACKER-FEATURE-LINKING-72), one line each: a part's parent and its see-also rows are rows
    of the tree, no loop of parents, every register entry's feature names a row, and no feature plays as the original
    while an open register entry is linked to it or to one of its parts."""
    out = []
    feats = {f['key'] for f in doc['features']}
    kids = {c['key']: c for c in children(doc)}
    rows = set(row_keys(doc))
    for k, c in kids.items():
        if c['parent'] not in feats and c['parent'] not in kids:
            out.append('%s: its parent %s is no feature and no part of the tree' % (k, c['parent']))
        elif top_feature(doc, k) is None:
            out.append('%s: its parents run in a loop' % k)
        for s in c.get('see_also', []):
            if s not in rows or s == k:
                out.append('%s: see_also %s is no other row of the tree' % (k, s))
    open_by_feature = {}
    for i, b in sorted(bugs.items()):
        fk = b.get('feature')
        if fk is None:
            continue
        if fk not in rows:
            out.append('register entry %s names the feature %s, which is no row of the tree (complete_game.py areas)'
                       % (i, fk))
            continue
        if b.get('state') in OPEN_BUG:
            open_by_feature.setdefault(top_feature(doc, fk), []).append(i)
    for f in doc['features']:
        still = open_by_feature.get(f['key'], [])
        if f['state'] == 'plays' and still:
            out.append('%s: plays as the original while %d open register entr%s linked to it or its parts (%s): its '
                       'state rolled up from its links is open' % (f['key'], len(still), 'y is' if len(still) == 1
                                                                    else 'ies are', ', '.join(still[:6])))
    return out


# ---------------------------------------------------------------- the schema -------------------------------------------

def _resolve(schema, root):
    while '$ref' in schema:
        ref = schema['$ref']
        if not ref.startswith('#/'):
            raise ValueError('only local $ref is supported: %s' % ref)
        node = root
        for part in ref[2:].split('/'):
            node = node[part]
        schema = node
    return schema


def validate(value, schema, root=None, where='$'):
    """Every place VALUE breaks SCHEMA (the JSON Schema subset the schema file uses), one line each."""
    root = schema if root is None else root
    schema = _resolve(schema, root)
    out = []
    kind = schema.get('type')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool}
    if kind == 'integer':
        if not isinstance(value, int) or isinstance(value, bool):
            return ['%s: must be a whole number' % where]
    elif kind in types and not isinstance(value, types[kind]):
        return ['%s: must be a %s' % (where, kind)]
    if 'const' in schema and value != schema['const']:
        out.append('%s: must be %r' % (where, schema['const']))
    if 'enum' in schema and value not in schema['enum']:
        out.append('%s: %r is not one of %s' % (where, value, ', '.join(map(str, schema['enum']))))
    if isinstance(value, str):
        if len(value) < schema.get('minLength', 0):
            out.append('%s: must not be empty' % where if schema.get('minLength') == 1
                       else '%s: at least %d characters' % (where, schema['minLength']))
        if 'maxLength' in schema and len(value) > schema['maxLength']:
            out.append('%s: at most %d characters' % (where, schema['maxLength']))
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            out.append('%s: %r does not match %s' % (where, value, schema['pattern']))
    if isinstance(value, int) and not isinstance(value, bool) and value < schema.get('minimum', value):
        out.append('%s: at least %d' % (where, schema['minimum']))
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0):
            out.append('%s: at least %d entries' % (where, schema['minItems']))
        if 'maxItems' in schema and len(value) > schema['maxItems']:
            out.append('%s: at most %d entries' % (where, schema['maxItems']))
        if schema.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            out.append('%s: an entry is there twice' % where)
        if 'items' in schema:
            for i, v in enumerate(value):
                out += validate(v, schema['items'], root, '%s[%d]' % (where, i))
    if isinstance(value, dict):
        for k in schema.get('required', []):
            if k not in value:
                out.append('%s: %s is required' % (where, k))
        props = schema.get('properties', {})
        extra = schema.get('additionalProperties', True)
        for k, v in value.items():
            if k in props:
                out += validate(v, props[k], root, '%s.%s' % (where, k))
            elif extra is False:
                out.append('%s: unknown field %s' % (where, k))
            elif isinstance(extra, dict):
                out += validate(v, extra, root, '%s.%s' % (where, k))
    return out


# ---------------------------------------------------------------- deriving from the trackers ---------------------------

def sentence(text):
    """A capital first letter and a full stop."""
    text = text.strip()
    return (text[:1].upper() + text[1:]).rstrip('.') + '.' if text else ''


def gf_way(reference):
    way = []
    if 'UESP' in reference or 'original' in reference:
        way.append('original')
    if 'OpenMW' in reference:
        way.append('openmw')
    if 'AmiWind' in reference:
        way.append('amiwind')
    return way or ['original']


def open_by_row(bugs, doc=None):
    """{row key: [ids]}: the open register entries by the row their typed "feature" field names, in id order. With DOC
    an entry that names a part counts on the feature the part belongs to, as tree_problems() links it."""
    out = {}
    for i, b in sorted((bugs or {}).items()):
        fk = b.get('feature')
        if not fk or b.get('state') not in OPEN_BUG:
            continue
        out.setdefault((top_feature(doc, fk) if doc else None) or fk, []).append(i)
    return out


def faults_line(ids):
    """The plain line a computed row's "missing" carries for its open faults: their count and ids (at most 6 named; every
    id is in the row's bugs, so a generated page may show them)."""
    named = ', '.join(ids[:6]) + (' and %d more' % (len(ids) - 6) if len(ids) > 6 else '')
    return '%d open fault%s found in play (%s)' % (len(ids), '' if len(ids) == 1 else 's', named)


def tracker_records(bugs=None, doc=None):
    """The records the trackers give, by key: {key: (area, name, state, way, ref, tracker, evidence, missing, bugs,
    measured)} as dicts, from the repository's own tracker files only (measure and check both use it).

    A COMPUTED PROGRESS ROW (a land's open land or its rooms) never plays as the original while an open register entry
    names it in its typed feature field (or a part of it, with DOC): its state is then partial, its bugs those open
    entries and its missing says so in one line; when they close it plays again. A row no open entry names is what the
    progress tracker alone gives. BUGS: the register by id (default docs/bugs/bugs.json)."""
    out = {}
    faults = open_by_row(register() if bugs is None else bugs, doc)
    progress = json.loads(PROGRESS.read_text(encoding='utf-8'))
    lands = {l['id']: l for l in progress['readiness']['lands']}
    build = progress['readiness'].get('build', 'the newest build')
    for land, title in LANDS:
        rec = lands.get(land)
        if rec is None:
            continue
        for part, name, what in (('terrain', '%s: the open land' % title,
                                  'outdoor cells of land and sea'),
                                 ('rooms', '%s: every room, cave and ruin' % title, 'rooms')):
            got = rec[part]
            if land == 'mournhold' and part == 'terrain':
                name, what = 'Mournhold: the city districts', 'districts'
            ready, total = int(got['ready']), int(got['total'])
            state = 'plays' if ready == total else 'missing' if ready == 0 else 'partial'
            key = '%s-%s' % (land, 'land' if part == 'terrain' else 'rooms')
            missing = '' if ready == total else sentence('%s of %s %s not in the game yet' % (
                '{:,}'.format(total - ready), '{:,}'.format(total), what))
            still = faults.get(key, [])
            if still:                       # an open fault holds a counted row back (TRACKER-FEATURE-LINKING-72)
                state = 'partial' if state == 'plays' else state
                missing = sentence('; '.join(x for x in (missing.rstrip('.'), faults_line(still)) if x))
            out[key] = dict(
                area='worlds', name=name, state=state, way=['amiwind', 'original'],
                source={'tracker': 'progress', 'ref': '%s/%s' % (land, part)},
                evidence='%s of %s %s in the game on CHIM in %s (the progress tracker, docs/chim/PROGRESS_TRACKER.md)'
                         % ('{:,}'.format(ready), '{:,}'.format(total), what, build),
                missing=missing, bugs=list(still), measured={'ready': ready, 'total': total})
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8'))
    for f in gf['features']:
        area = 'worlds' if f['id'] in GF_WORLDS else 'scripts' if f['area'] == 'scripts' else 'systems'
        out[f['id']] = dict(area=area, name=f['name'], state=GF_STATE[f['state']], way=gf_way(f['reference']),
                            source={'tracker': 'game-features', 'ref': f['id']},
                            evidence=(f.get('proof') or f['what'])[:1200], missing=f.get('missing') or '',
                            bugs=list(f['bugs']), measured={})
    mw = json.loads(MWSCRIPT.read_text(encoding='utf-8'))
    for master, title in zip(MASTERS, ('Morrowind', 'Tribunal', 'Bloodmoon')):
        rows = [s for s in mw['scripts'] if s['master'] == master]
        inert = sum(1 for s in rows if s['state'] == 'inert')
        runs = sum(1 for s in rows if s['state'] == 'runs')
        carried = sum(1 for s in rows if s['state'] == 'carried')
        doing = len(rows) - inert
        other = doing - runs - carried
        state = 'not-checked' if runs + carried == doing and other == 0 and carried == 0 else 'partial'
        miss = []
        if carried:
            miss.append('%d are carried out by the engine\'s own code instead of their script' % carried)
        if other:
            miss.append('%d not yet whole' % other)
        out['scripts-%s' % title.lower()] = dict(
            area='scripts', name='%s\'s scripts' % title, state=state, way=['original'],
            source={'tracker': 'mwscript', 'ref': 'master:%s' % master},
            evidence='%s of the %s scripts that do something run whole (%d more hold no code that acts); the '
                     'MWScript tracker, docs/MWSCRIPT_FEATURES.md' % ('{:,}'.format(runs), '{:,}'.format(doing), inert),
            missing=sentence(('; '.join(miss) + '; ' if miss else '') + 'what they do is not yet checked in play '
                                                                        'script by script'),
            bugs=[], measured={'runs': runs, 'carried': carried, 'doing': doing, 'inert': inert})
    fx = json.loads(EFFECTS.read_text(encoding='utf-8'))['functions']
    full = sum(1 for v in fx.values() if v.get('effect') == 'full')
    part = sum(1 for v in fx.values() if v.get('effect') == 'part')
    none = sum(1 for v in fx.values() if v.get('effect') == 'none')
    seen = sum(1 for v in fx.values() if v.get('in_play'))
    out['script-effects'] = dict(
        area='scripts', name='What the script functions do in the game', state='plays' if seen == len(fx) else
        'not-checked' if full == len(fx) else 'partial', way=['original', 'openmw'],
        source={'tracker': 'mwscript', 'ref': 'effects'},
        evidence='%d of the %d functions the scripts call have the original\'s whole effect, %d a part of it, %d none '
                 'yet; %d seen in play (docs/MWSCRIPT_FEATURES.md, Effect in play)' % (full, len(fx), part, none, seen),
        missing=sentence('%d functions with a part of their effect and %d with none; most are read from the source, not '
                         'yet seen in play' % (part, none) if full < len(fx) else 'not yet seen in play function by '
                                                                                  'function'),
        bugs=[], measured={'full': full, 'part': part, 'none': none, 'functions': len(fx), 'in_play': seen})
    dl = mw['dialogue']
    total = sum(dl.values())
    gaps = total - dl.get('runs', 0)
    out['dialogue-scripts'] = dict(
        area='scripts', name='The scripts in the conversations\' answers', state='partial' if gaps else 'not-checked',
        way=['original'], source={'tracker': 'mwscript', 'ref': 'dialogue'},
        evidence='%s of %s answer scripts run (docs/MWSCRIPT_FEATURES.md)' % ('{:,}'.format(dl.get('runs', 0)),
                                                                            '{:,}'.format(total)),
        missing=sentence(('%d do not run yet; ' % gaps if gaps else '') + 'their outcomes are not yet checked in play '
                                                                          'answer by answer'),
        bugs=[], measured={'runs': dl.get('runs', 0), 'total': total})
    return out


def measure_quests(data_files):
    """{group key: {'quests': n, 'stages': n}} from the journal records of the three masters (the master that defines
    a quest first counts it; the editor's test journal is left out)."""
    sys.path.insert(0, str(ROOT / 'tools'))
    sys.path.insert(0, str(ROOT / 'src'))
    from mwad.esm import records, string, subrecords
    seen, counts = {}, {k: {'quests': 0, 'stages': 0} for k, _, _ in QUEST_GROUPS}
    for master in MASTERS:
        data = (Path(data_files) / master).read_bytes()
        current = None
        for tag, _flags, body in records(data):
            if tag == 'DIAL':
                name = kind = None
                for st, sd in subrecords(body):
                    if st == 'NAME':
                        name = string(sd)
                    elif st == 'DATA' and sd:
                        kind = sd[0]
                current = None
                if kind == 4 and name and not TEST_QUESTS.match(name):
                    current = name.lower()
                    seen.setdefault(current, {'master': master, 'stages': set()})
            elif tag == 'INFO' and current is not None:
                for st, sd in subrecords(body):
                    if st == 'DATA' and len(sd) >= 8:
                        index = int.from_bytes(sd[4:8], 'little', signed=True)
                        if index > 0:
                            seen[current]['stages'].add(index)
    for qid, rec in seen.items():
        counts[quest_group(qid, rec['master'])]['quests'] += 1
        counts[quest_group(qid, rec['master'])]['stages'] += len(rec['stages'])
    return counts


def quest_group(qid, master):
    prefix = re.match(r'[a-z0-9]+?(?=_|$)', qid.lower())
    prefix = prefix.group(0) if prefix else ''
    if prefix[:2] in ('ic', 'tr') and prefix[2:].isdigit():
        prefix = prefix[:2]
    for key, _name, prefixes in QUEST_GROUPS:
        if prefixes and prefix in prefixes:
            return key
    # Bloodmoon defines no quest outside its two lines (measured 28 November 2026): any other one joins its main quest
    return {'Morrowind.esm': 'quest-side-vvardenfell', 'Tribunal.esm': 'quest-tribunal-side',
            'Bloodmoon.esm': 'quest-bloodmoon-main'}[master]


def count_todo(files, keys):
    """({key: {P0..P3}}, live items, items with an area): the live items of the TODO files by area and priority. Only
    the id, state, priority and area are read; nothing of an item's text leaves this function."""
    per, live, placed = {k: zero() for k in keys}, 0, 0
    seen = set()
    for f in files:
        doc = json.loads(Path(f).read_text(encoding='utf-8'))
        for it in doc.get('items', []):
            if not isinstance(it, dict) or it.get('state') not in LIVE or it.get('id') in seen:
                continue
            seen.add(it.get('id'))
            live += 1
            area = it.get('area')
            if area in per:
                placed += 1
                per[area][it.get('priority') if it.get('priority') in PRIORITIES else 'P2'] += 1
    return per, live, placed


# ---------------------------------------------------------------- the checks -------------------------------------------

def problems(doc, bugs=None, root=ROOT):
    """Every reason the data is not valid or not backed by its trackers, one line each."""
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    out = validate(doc, schema)
    if out:
        return out
    bugs = register() if bugs is None else bugs
    keys = [f['key'] for f in doc['features']]
    parts = [p['key'] for p in doc['outside']]
    kids = [c['key'] for c in children(doc)]
    if [a['key'] for a in doc['areas']] != list(AREAS):
        out.append('areas: must be %s, in that order' % ', '.join(AREAS))
    every = keys + parts + kids
    for k in sorted({k for k in every if every.count(k) > 1}):
        out.append('%s: a key is used once (features, their parts and the outside parts together)' % k)
    out += tree_problems(doc, bugs)
    for k in sorted(set(doc['todo_measured']['outside']) - set(parts)):
        out.append('todo_measured.outside: %s is not an outside part' % k)
    derived = tracker_records(bugs, doc)
    for f in doc['features']:
        k, src = f['key'], f['source']
        for b in f['bugs']:
            if b not in bugs:
                out.append('%s: register ID %s is not in docs/bugs/bugs.json' % (k, b))
        if f['state'] != 'plays' and not f['missing'].strip():
            out.append('%s: a feature that does not play as the original says what is missing' % k)
        if src['tracker'] in ('progress', 'game-features', 'mwscript'):
            want = derived.get(k)
            if want is None or want['source'] != src:
                out.append('%s: source %s:%s names nothing its tracker gives (complete_game.py measure)'
                           % (k, src['tracker'], src['ref']))
                continue
            for field in ('area', 'state', 'measured', 'bugs'):
                if f[field] != want[field]:
                    out.append('%s: %s %r is not what its tracker gives (%r): complete_game.py measure'
                               % (k, field, f[field], want[field]))
        else:
            if src['tracker'] == 'census' and not re.fullmatch(r'class \d+', src['ref']):
                out.append('%s: a census source names its class: "class N"' % k)
            if src['tracker'] == 'quests':
                if k not in {q for q, _, _ in QUEST_GROUPS} or src['ref'] != k:
                    out.append('%s: a quests source names its group key' % k)
                if set(f['measured']) != {'quests', 'stages'}:
                    out.append('%s: a quest group carries its measured quests and stages' % k)
            if f['state'] == 'plays':
                still = [b for b in f['bugs'] if bugs.get(b, {}).get('state') in OPEN_BUG]
                if still:
                    out.append('%s: plays as the original while its register entries %s are open' % (k, ', '.join(still)))
                if src['tracker'] == 'quests' and not any((root / p).exists() for p in
                                                          re.findall(r'\b(tests/[A-Za-z0-9_./-]+)', f['evidence'])):
                    out.append('%s: a quest group plays as the original only with a play session named in its '
                               'evidence (tests/...)' % k)
    for key in set(derived) - set(keys):
        out.append('%s: its tracker gives it, the data has no record (complete_game.py measure)' % key)
    for r in doc['reconcile']:
        if r['went'] == 'shipped' and 'version' not in r:
            out.append('reconcile %r: shipped needs the version that shipped it' % r['match'])
        if r['went'] == 'carried' and r.get('feature') not in keys:
            out.append('reconcile %r: carried needs the feature key it went to' % r['match'])
        if r['went'] == 'outside' and r.get('feature') not in parts:
            out.append('reconcile %r: outside needs the outside part it went to' % r['match'])
        if r['went'] == 'superseded' and not r['note'].strip():
            out.append('reconcile %r: superseded says why' % r['match'])
    linked = {b for f in doc['features'] for b in f['bugs']}
    for where, text in shown_texts(doc):
        for word in sorted(set(ID_WORD.findall(text or '')) - linked):
            out.append('%s: names %s, which is not a register entry the data links; a work item\'s id stays on the '
                       'work list (name the register entry in bugs, or say it in plain words)' % (where, word))
    return out


def shown_texts(doc):
    """(where, text) for every text of the data that a generated page shows: the road's intro, areas and feature
    names and gaps, the next versions, the outside parts, the moved sections and the reconcile notes. The evidence is
    not shown (a game-features record's evidence is its tracker's proof), and a reconcile record's match quotes the
    history page's own box."""
    yield 'intro', doc['intro']
    for a in doc['areas']:
        for field in ('name', 'about', 'plays_means'):
            yield 'area %s %s' % (a['key'], field), a.get(field, '')
    for f in doc['features']:
        for field in ('name', 'missing'):
            yield '%s %s' % (f['key'], field), f[field]
    for c in children(doc):
        for field in ('name', 'about'):
            yield '%s %s' % (c['key'], field), c[field]
    for p in doc['plan']:
        yield 'plan %s' % p['version'], p['title'] + ' ' + p['text']
    for p in doc['outside']:
        yield 'outside %s name' % p['key'], p['name']
    for r in doc['redirects']:
        yield 'redirect %s title' % r['anchor'], r['title']
    for r in doc['reconcile']:
        yield 'reconcile %r note' % r['match'], r['note']


def page_problems(doc):
    out = []
    if not ROADMAP.is_file() or ROADMAP.read_text(encoding='utf-8') != render_roadmap(doc):
        out.append('docs/ROADMAP.md is stale: run tools/complete_game.py render')
    if HISTORY.is_file():
        text = HISTORY.read_text(encoding='utf-8')
        try:
            if text != render_history(doc, text):
                out.append('%s is stale: run tools/complete_game.py render' % HISTORY.relative_to(ROOT).as_posix())
        except ValueError as e:
            out.append(str(e))
        covered = {i for i, _ in reconcile_lines(doc, text)} if not out else set()
        if not out:
            for n, line in enumerate(text.split('\n')):
                m = BOX.match(line)
                if m and m.group(2) == ' ' and n not in covered:
                    out.append('%s line %d: an open box with no reconcile record: %s'
                               % (HISTORY.name, n + 1, m.group(3)[:80]))
    return out


# ---------------------------------------------------------------- rendering --------------------------------------------

def tally(feats):
    return {s: sum(1 for f in feats if f['state'] == s) for s in STATES}


def items_of(f):
    return sum(f['todo'].values())


def work_cell(f, bugs):
    n = items_of(f)
    parts = []
    if n:
        parts.append('%d item%s (%s)' % (n, '' if n == 1 else 's',
                                         ', '.join('%s %d' % (p, f['todo'][p]) for p in PRIORITIES if f['todo'][p])))
    elif f['state'] != 'plays':
        parts.append('**no work item yet**')
    # the register entries the feature's tracker names, linked to their pages; their open or fixed state is on the
    # page, not here, so a register change alone never makes the roadmap stale (as on docs/GAME_FEATURES.md)
    if f['bugs']:
        parts.append('register: ' + ', '.join('[%s](bugs/%s.md)' % (b, b) if (ROOT / 'docs' / 'bugs' / (b + '.md'))
                                              .is_file() else b for b in f['bugs']))
    return '; '.join(parts) or 'none open'


def cell(text):
    return (text or '-').replace('|', '/').replace('\n', ' ').strip() or '-'


def headline(doc):
    """The first line of the road: what works first, then the counts (the totals of every area together).

    The lead (every space of the three masters is in the game) is read from the COUNTED spaces, every land row's ready
    against its total, never from the rows' states: an open fault found in play holds a land row at partial while every
    space is still in the game (ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72)."""
    feats = doc['features']
    t = tally(feats)
    lands = [f for f in feats if f['source']['tracker'] == 'progress']
    spaces = sum(f['measured']['total'] for f in lands)
    lead = ('every one of the %s spaces of Vvardenfell, Mournhold and Solstheim is in the game, and ' % '{:,}'.format(spaces)
            if lands and all(f['measured']['ready'] == f['measured']['total'] for f in lands) else '')
    return ('**How complete the game is (%s):** %sof the %d features in five areas **%d play as the original**, %d are '
            'partial, %d are missing and %d are not checked in play yet.'
            % (long_date(doc['updated']), lead, len(feats), t['plays'], t['partial'], t['missing'], t['not-checked']))


def block_complete(doc, bugs):
    feats = doc['features']
    t = tally(feats)
    tm = doc['todo_measured']
    work = sum(items_of(f) for f in feats)
    top = sum(f['todo']['P0'] for f in feats)
    lines = ['## The road to a feature-complete game', '',
             '_Generated by tools/complete_game.py from docs/complete-game.json, AmiWind v%s._' % version(), '',
             headline(doc), '', doc['intro'], '',
             '| Area | Plays as the original | Partial | Missing | Not checked in play | Features | Open work items |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for a in doc['areas']:
        rows = [f for f in feats if f['area'] == a['key']]
        c = tally(rows)
        lines.append('| %s | %d | %d | %d | %d | %d | %d |' % (a['name'], c['plays'], c['partial'], c['missing'],
                                                              c['not-checked'], len(rows), sum(items_of(f) for f in rows)))
    lines.append('| **All** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** |'
                 % (t['plays'], t['partial'], t['missing'], t['not-checked'], len(feats), work))
    gaps = [f for f in feats if f['state'] != 'plays' and not items_of(f)]
    lines += ['', 'The open work is counted from the project\'s work list on %s: %d of its %d open items name the '
              'feature they move, %d of them top priority; %d more are work outside the game features (below the '
              'next versions), and %d are not placed yet. %d features that are not done have no work item yet: each '
              'is named in its table.' % (long_date(tm['date']), tm['placed'], tm['live'], top,
                                          sum(sum(v.values()) for v in tm['outside'].values()),
                                          tm['live'] - tm['placed'] - sum(sum(v.values()) for v in tm['outside'].values()),
                                          len(gaps)), '',
              'The way says what a feature follows: **original** is the game\'s own data and rules, **OpenMW** is '
              'OpenMW\'s reading of those rules (read for the rules, nothing copied), and **AmiWind** is our own way, '
              'where the Amiga needs it or it plays better.', '']
    for a in doc['areas']:
        rows = [f for f in feats if f['area'] == a['key']]
        c = tally(rows)
        lines += ['### ' + a['name'], '', a['about'] + ' ' + a['plays_means'], '',
                  '**%d of %d play as the original**, %d partial, %d missing, %d not checked in play.'
                  % (c['plays'], len(rows), c['partial'], c['missing'], c['not-checked']), '',
                  '| Feature | State | The way | What is missing | Open work |', '| --- | --- | --- | --- | --- |']
        order = {s: n for n, s in enumerate(('plays', 'partial', 'not-checked', 'missing'))}
        for f in sorted(rows, key=lambda f: (order[f['state']], -f['todo']['P0'], -items_of(f))) \
                if a['key'] in ('systems', 'interactions') else rows:
            lines.append('| %s | %s | %s | %s | %s |' % (cell(f['name']), STATE_LABEL[f['state']],
                                                         ', '.join(WAY_LABEL[w] for w in f['way']),
                                                         cell(f['missing']), work_cell(f, bugs)))
        lines.append('')
        lines += block_parts(doc, {f['key'] for f in rows})
    return lines


def block_parts(doc, area_keys):
    """The parts of the area's features, each followed on its own (TRACKER-FEATURE-LINKING-72): a table of the part,
    the row it belongs to and what it covers, parents first. A part has no state of its own (it is rolled up from the
    work items and register entries linked to it), so a register change never makes the page stale."""
    names = {f['key']: f['name'] for f in doc['features']}
    names.update({c['key']: c['name'] for c in children(doc)})
    kids = []

    def walk(key, seen):                # parents first, each part's own parts right after it, in the data's order
        for c in children(doc):
            if c['parent'] == key and c['key'] not in seen:
                seen.add(c['key'])
                kids.append(c)
                walk(c['key'], seen)
    for f in doc['features']:
        if f['key'] in area_keys:
            walk(f['key'], set())
    if not kids:
        return []
    lines = ['The parts followed on their own: each work item and register entry names the part it belongs to, and '
             'a part is done only when everything linked to it is.', '',
             '| Part | Part of | What it covers |', '| --- | --- | --- |']
    for c in kids:
        lines.append('| %s | %s | %s |' % (cell(c['name']), cell(names.get(c['parent'], c['parent'])), cell(c['about'])))
    lines.append('')
    return lines


def tree_lines(doc):
    """The whole tree as indented text (the tree command): each area, its features with their state and their parts
    below them, then the outside parts. A part shows no state: it is rolled up from the work items and register
    entries linked to it."""
    out = []

    def walk(key, depth, seen):
        for c in children(doc):
            if c['parent'] == key and c['key'] not in seen:
                seen.add(c['key'])
                out.append('%s%s  %s  (part)' % ('  ' * depth, c['key'], c['name']))
                walk(c['key'], depth + 1, seen)
    for a in doc['areas']:
        out.append('%s  %s' % (a['key'], a['name']))
        for f in doc['features']:
            if f['area'] == a['key']:
                out.append('  %s  %s  [%s]' % (f['key'], f['name'], f['state']))
                walk(f['key'], 2, set())
    out.append('outside  The work outside the game features')
    for p in doc['outside']:
        out.append('  %s  %s' % (p['key'], p['name']))
    return out


def block_next(doc):
    feats = doc['features']
    lines = ['## The next versions', '']
    for p in doc['plan']:
        lines += ['### %s: %s' % (p['version'], p['title']), '', p['text'], '']
    lines += ['### After that: the open features, area by area', '',
              'Drawn from the road above: in each area the features that do not play as the original yet, those '
              'with the most top-priority work first. No dates are promised.', '']
    for a in doc['areas']:
        rows = [f for f in feats if f['area'] == a['key'] and f['state'] != 'plays']
        if not rows:
            lines += ['- **%s:** every feature plays as the original.' % a['name']]
            continue
        rows.sort(key=lambda f: (-f['todo']['P0'], -f['todo']['P1'], -items_of(f), f['name']))
        more = len(rows) - NEXT_SHOWN
        lines.append('- **%s:** %s%s.' % (a['name'], '; '.join('%s (%s)' % (f['name'], STATE_LABEL[f['state']])
                                                                for f in rows[:NEXT_SHOWN]),
                                          '; and %d more in its table above' % more if more > 0 else ''))
    lines += ['', '### Work outside the game features', '',
              'The builder, the tools, the documents, the releases, the speed on the Amiga and the machines it runs '
              'on; counted from the work list on %s.' % long_date(doc['todo_measured']['date']), '',
              '| Part | Open work items | Top priority |', '| --- | ---: | ---: |']
    for p in doc['outside']:
        c = doc['todo_measured']['outside'].get(p['key'], zero())
        lines.append('| %s | %d | %d |' % (p['name'], sum(c.values()), c['P0']))
    lines.append('')
    return lines


def reconcile_counts(doc):
    c = {w: 0 for w in ('shipped', 'carried', 'outside', 'superseded')}
    for r in doc['reconcile']:
        c[r['went']] += 1
    return c


def block_history(doc):
    c = reconcile_counts(doc)
    lines = ['## The roadmap\'s history', '',
             'The roadmap kept a log by version until v0.0.70. That log, v0.0.70 back to v0.0.30 with the dated notes '
             'and the old checklists, is in [Roadmap history: v0.0.30 to v0.0.70](%s); v0.0.29 and earlier are in '
             '[Roadmap history: v0.0.29 and earlier](%s). What each release changed is in the '
             '[changelog](CHANGELOG.md) and the [release notes](releases/README.md).' % (HISTORY_REL, OLD_HISTORY_REL),
             '',
             'On %s the %d open boxes of the old checklists were checked one by one against the game parity tracker, '
             'the bug register and the changelogs: %d had shipped and are ticked there with their version, %d are '
             'carried into the road above, %d into the work outside the game features, and %d were replaced by later '
             'decisions, each with the reason. The history page lists all of them.'
             % (long_date(doc['reconciled']), len(doc['reconcile']), c['shipped'], c['carried'], c['outside'],
                c['superseded']), '']
    if doc['redirects']:
        lines += ['Sections that moved to the history page (older links land here):', '',
                  '| Section | Now in |', '| --- | --- |']
        for r in doc['redirects']:
            lines.append('| <a id="%s"></a>%s | [the history page](%s#%s) |' % (r['anchor'], cell(r['title']),
                                                                                 HISTORY_REL, r['anchor']))
        lines.append('')
    return lines


def block_reconcile(doc):
    names = {f['key']: f['name'] for f in doc['features']}
    names.update({p['key']: p['name'] for p in doc['outside']})
    c = reconcile_counts(doc)
    lines = ['## The old checklists, reconciled on %s' % long_date(doc['reconciled']), '',
             '_Generated by tools/complete_game.py from docs/complete-game.json, AmiWind v%s._' % version(), '',
             'Every box of the checklists below that was still open on %s, checked against the game parity tracker, '
             'the bug register and the changelogs: %d had shipped (ticked below with the version), %d are carried into '
             'the [road to a feature-complete game](../../ROADMAP.md#the-road-to-a-feature-complete-game), %d into the '
             'roadmap\'s work outside the game features, and %d were replaced by later decisions. Nothing was dropped.'
             % (long_date(doc['reconciled']), c['shipped'], c['carried'], c['outside'], c['superseded']), '',
             '| Box | Where it went |', '| --- | --- |']
    for r in doc['reconcile']:
        lines.append('| %s | %s |' % (cell(r['match'].rstrip('.') + '...'), cell(went_text(r, names))))
    lines.append('')
    return lines


def went_text(r, names):
    note = (' ' + r['note'].strip()) if r['note'].strip() else ''
    if r['went'] == 'shipped':
        return 'shipped in %s.%s' % (r['version'], note)
    if r['went'] == 'carried':
        return 'carried into the roadmap: %s.%s' % (names[r['feature']], note)
    if r['went'] == 'outside':
        return 'carried into the roadmap\'s work outside the game features: %s.%s' % (names[r['feature']], note)
    return 'replaced:%s' % note


def replace_block(text, name, lines):
    begin, end = BEGIN % name, END % name
    if begin not in text or end not in text:
        raise ValueError('the page has no %s block (its markers %r ... %r)' % (name, begin, end))
    head, rest = text.split(begin, 1)
    _, tail = rest.split(end, 1)
    return head + begin + '\n' + '\n'.join(lines).rstrip('\n') + '\n' + end + tail


def render_roadmap(doc, text=None):
    text = ROADMAP.read_text(encoding='utf-8') if text is None else text
    bugs = register()
    text = replace_block(text, 'COMPLETE-GAME', block_complete(doc, bugs))
    text = replace_block(text, 'NEXT-VERSIONS', block_next(doc))
    text = replace_block(text, 'ROADMAP-HISTORY', block_history(doc))
    sys.path.insert(0, str(ROOT / 'tools'))
    import doc_toc
    return doc_toc.render(text)


def reconcile_lines(doc, text):
    """[(line index, record)]: the box line each reconcile record names (exactly one each, never shared)."""
    lines = text.split('\n')
    boxes = [(n, BOX.match(l)) for n, l in enumerate(lines)]
    boxes = [(n, m) for n, m in boxes if m]
    out, used = [], {}
    for r in doc['reconcile']:
        hits = [n for n, m in boxes if r['match'] in m.group(3)]
        if len(hits) != 1:
            raise ValueError('reconcile %r names %d boxes of the history page, not one' % (r['match'], len(hits)))
        if hits[0] in used:
            raise ValueError('reconcile %r and %r name the same box' % (r['match'], used[hits[0]]))
        used[hits[0]] = r['match']
        out.append((hits[0], r))
    return out


def render_history(doc, text=None):
    text = HISTORY.read_text(encoding='utf-8') if text is None else text
    names = {f['key']: f['name'] for f in doc['features']}
    names.update({p['key']: p['name'] for p in doc['outside']})
    text = replace_block(text, 'RECONCILE', block_reconcile(doc))
    lines = text.split('\n')
    for n, r in reconcile_lines(doc, text):
        m = BOX.match(lines[n])
        lines[n] = '%s- [%s] %s' % (m.group(1), 'x' if r['went'] == 'shipped' else ' ', m.group(3))
        last = n
        while last + 1 < len(lines) and lines[last + 1].startswith(m.group(1) + '  ') and lines[last + 1].strip() \
                and not BOX.match(lines[last + 1]):
            last += 1
        lines[last] = MARK.sub('', lines[last]) + ' _(Reconciled %s: %s)_' % (long_date(doc['reconciled']),
                                                                           went_text(r, names))
    sys.path.insert(0, str(ROOT / 'tools'))
    import doc_toc
    return doc_toc.render('\n'.join(lines))


# ---------------------------------------------------------------- the commands -----------------------------------------

def cmd_measure(args):
    doc = load()
    derived = tracker_records(register(), doc)
    by_key = {f['key']: f for f in doc['features']}
    for k, want in derived.items():
        old = by_key.get(k)
        rec = dict(key=k, **want, todo=old['todo'] if old else zero())
        if old:                                 # curated: the way and a name of our own are kept
            rec['way'] = old['way']
            rec['name'] = old['name']
        by_key[k] = rec
    if args.data_files:
        counts = measure_quests(args.data_files)
        groups = {k for k, _, _ in QUEST_GROUPS}
        by_key = {k: f for k, f in by_key.items() if f['area'] != 'quests' or k in groups}
        for k, name, _ in QUEST_GROUPS:
            rec = by_key.get(k) or dict(key=k, area='quests', name=name, state='not-checked', way=['original'],
                                        source={'tracker': 'quests', 'ref': k}, evidence='-', missing='-', bugs=[],
                                        measured={}, todo=zero())
            rec['measured'] = counts[k]
            by_key[k] = rec
    order = {a: n for n, a in enumerate(AREAS)}
    keep = [f['key'] for f in doc['features']]
    doc['features'] = sorted(by_key.values(), key=lambda f: (order[f['area']], keep.index(f['key'])
                                                             if f['key'] in keep else len(keep)))
    if args.todo:
        keys = row_keys(doc)
        per, live, placed = count_todo(args.todo, keys)
        per = roll_up(doc, per)
        for f in doc['features']:
            f['todo'] = per[f['key']]
        doc['todo_measured'] = {'date': args.date or doc['updated'], 'live': live,
                                'placed': sum(sum(per[f['key']].values()) for f in doc['features']),
                                'outside': {p['key']: per[p['key']] for p in doc['outside']}}
    if args.date:
        doc['updated'] = args.date
    bad = problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    print('complete game: %d features measured%s' % (len(doc['features']), ', work items counted' if args.todo else ''))
    return 0


def cmd_add(args):
    """FILE is a JSON list of feature records, or an object with any of "features" (records added or replaced by
    key), "children" (the parts of features, added or replaced by key), "reconcile" (records added or replaced by their
    match) and "redirects" (added or replaced by anchor)."""
    doc = load()
    new = json.loads(Path(args.from_file).read_text(encoding='utf-8'))
    parts = 0
    if isinstance(new, dict):
        doc.setdefault('children', [])
        parts = len(new.get('children', []))
        for field, key in (('children', 'key'), ('reconcile', 'match'), ('redirects', 'anchor')):
            if field in new:
                old = {r[key]: n for n, r in enumerate(doc[field])}
                for r in new[field]:
                    if r.get(key) in old:
                        doc[field][old[r[key]]] = r
                    else:
                        doc[field].append(r)
        new = new.get('features', [])
    by_key = {f['key']: n for n, f in enumerate(doc['features'])}
    for rec in new:
        rec.setdefault('todo', zero())
        rec.setdefault('measured', {})
        if rec.get('key') in by_key:
            doc['features'][by_key[rec['key']]] = rec
        else:
            doc['features'].append(rec)
    order = {a: n for n, a in enumerate(AREAS)}
    doc['features'].sort(key=lambda f: order.get(f.get('area'), 9))
    bad = problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    print('complete game: %d records added or replaced' % len(new) + (', %d parts added or replaced' % parts
                                                                      if parts else ''))
    return 0


def cmd_set(args):
    doc = load()
    rec = next((f for f in doc['features'] if f['key'] == args.key), None)
    if rec is None:
        print('complete game: no feature %s' % args.key)
        return 1
    for kv in args.pairs:
        k, eq, v = kv.partition('=')
        if not eq or k not in ('name', 'way', 'state', 'evidence', 'missing', 'bugs'):
            print('complete game: FIELD=VALUE with a field of name, way, state, evidence, missing, bugs')
            return 2
        rec[k] = [x.strip() for x in v.split(',') if x.strip()] if k in ('way', 'bugs') else v
    bad = problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    print('complete game: %s changed' % args.key)
    return 0


def cmd_plan(args):
    """Add or replace the next-versions entry of a version (its title and text), or drop it once it shipped."""
    doc = load()
    doc['plan'] = [p for p in doc['plan'] if p['version'] != (args.drop or args.version)]
    if not args.drop:
        if not (args.version and args.title and args.text):
            print('complete game: plan needs --version, --title and --text (or --drop VERSION)')
            return 2
        doc['plan'].append({'version': args.version, 'title': args.title, 'text': args.text})
        doc['plan'].sort(key=lambda p: [int(x) for x in re.findall(r'\d+', p['version'])])
    return write_checked(doc, 'plan %s %s' % (args.drop or args.version, 'dropped' if args.drop else 'written'))


def cmd_meta(args):
    """intro=TEXT, area:KEY:about=TEXT, area:KEY:plays_means=TEXT, outside:KEY=NAME (added or renamed)."""
    doc = load()
    for kv in args.pairs:
        k, eq, v = kv.partition('=')
        parts = k.split(':')
        if not eq:
            print('complete game: meta takes FIELD=VALUE')
            return 2
        if k == 'intro':
            doc['intro'] = v
        elif len(parts) == 3 and parts[0] == 'area' and parts[2] in ('about', 'plays_means', 'name'):
            area = next((a for a in doc['areas'] if a['key'] == parts[1]), None)
            if area is None:
                print('complete game: no area %s' % parts[1])
                return 2
            area[parts[2]] = v
        elif len(parts) == 2 and parts[0] == 'outside':
            part = next((p for p in doc['outside'] if p['key'] == parts[1]), None)
            if part is None:
                doc['outside'].append({'key': parts[1], 'name': v})
            else:
                part['name'] = v
        else:
            print('complete game: meta fields are intro, area:KEY:about|plays_means|name and outside:KEY')
            return 2
    return write_checked(doc, 'meta written')


def write_checked(doc, what):
    bad = problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    print('complete game: ' + what)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd')
    m = sub.add_parser('measure')
    m.add_argument('--todo', nargs='*', default=[])
    m.add_argument('--data-files')
    m.add_argument('--date')
    a = sub.add_parser('add')
    a.add_argument('--from', dest='from_file', required=True)
    s = sub.add_parser('set')
    s.add_argument('key')
    s.add_argument('pairs', nargs='+')
    pl = sub.add_parser('plan')
    pl.add_argument('--version')
    pl.add_argument('--title')
    pl.add_argument('--text')
    pl.add_argument('--drop')
    me = sub.add_parser('meta')
    me.add_argument('pairs', nargs='+')
    for name in ('check', 'render', 'areas', 'tree'):
        sub.add_parser(name)
    args = p.parse_args(argv)
    if args.cmd is None:
        print(__doc__)
        return 2
    commands = {'measure': cmd_measure, 'add': cmd_add, 'set': cmd_set, 'plan': cmd_plan, 'meta': cmd_meta}
    if args.cmd in commands:
        return commands[args.cmd](args)
    doc = load()
    if args.cmd == 'areas':
        for f in doc['features']:
            print('%s\t%s\t%s' % (f['key'], f['area'], f['name']))
        for c in children(doc):
            print('%s\tpart of %s\t%s' % (c['key'], c['parent'], c['name']))
        for part in doc['outside']:
            print('%s\toutside\t%s' % (part['key'], part['name']))
        return 0
    if args.cmd == 'tree':
        print('\n'.join(tree_lines(doc)))
        return 0
    bad = problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    if args.cmd == 'render':
        ROADMAP.write_text(render_roadmap(doc), encoding='utf-8', newline='\n')
        if HISTORY.is_file():
            HISTORY.write_text(render_history(doc), encoding='utf-8', newline='\n')
        print('complete game: wrote docs/ROADMAP.md and the history page')
        return 0
    bad = page_problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    t = tally(doc['features'])
    print('complete game ok: %d features, %d play as the original, %d partial, %d missing, %d not checked in play; '
          '%d old boxes reconciled' % (len(doc['features']), t['plays'], t['partial'], t['missing'], t['not-checked'],
                                       len(doc['reconcile'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
