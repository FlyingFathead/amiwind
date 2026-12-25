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
  complete_game.py check    validate the JSON against the schema and the trackers; fail if a rendered page is stale;
                            warn of each row at seen in play or beyond whose proof in play is level 0
  complete_game.py render    write the generated blocks of docs/ROADMAP.md and the history page's reconcile marks
  complete_game.py areas     print every key a TODO item's 'area' may name (features, their parts, then the outside
                             parts)
  complete_game.py tree      print the feature tree: the five areas, their features with their parts, the outside parts
  complete_game.py move ROW --to STAGE --why TEXT --commit SHA [--gate N] [--test tests/...] [--gallery ID]
        [--entry ID] [--from STAGE] [--missing TEXT] [--next TEXT | --texts-hold] [--by ROLE]
        move a feature or a part to its next stage (missing, built, tested, seen, plays), one stage at a time with the
        evidence of each (built: the commit and its gate; tested: a test of the tree; seen: a gallery entry of the still
        or clip, and the row's proof in play at level 1 or more, every check of the macro library on it with a played
        PASS; plays: every part seen in play and no open register entry linked), or back (a regression: --entry, an
        open register entry linked to the row); writes the row's state here and in docs/game-features.json, and the
        texts that speak for the row (--next, --texts-hold); a part's first move names the stage it stands at (--from)
  complete_game.py enhance ROW --what TEXT --compared TEXT --since vX.Y.Z [--page docs/...md] (--commit SHA --gate N |
        --test tests/... | --gallery ID)    record what AmiWind adds beyond the original on ROW, with its evidence
  complete_game.py text next ROW --text TEXT | --holds | --drop    the next work of a row (bound to its stage)
  complete_game.py text works KEY --title T --text X --rows A,B | --holds | --drop    a line of the main page's What
        already works, bound to the stages of the rows it speaks for; {row.field} is filled with the row's measured number
  complete_game.py moves --version vX.Y.Z[-devN]    print the release notes' lines of the rows that moved in it (New,
        Now playable, Regressed, Moved); the check refuses the version's notes when they do not name them
  complete_game.py sync      after the register changed: draw the tracker rows again and write every page
  complete_game.py begin     write docs/feature-moves.json for the first time (one start record per feature)

THE STAGES (ROADMAP-AUTO-SYNC-73, 10 December 2026): docs/feature-moves.json (schema docs/feature-moves.schema.json) is
the one source of a row's stage. A row's state here and in docs/game-features.json is written from it by `move`, and
the check refuses a state that does not fit its stage, a move without its evidence, a skipped stage, a move back without
its register entry, a next or works text whose rows moved since it was written, and a stale README.md, docs/ROADMAP.md
or docs/GAME_FEATURES.md. The game parity tracker's rows no longer list work item or register ids by hand: its page
draws them from the links (a work item's area, a register entry's feature field).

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

THE LIGHT SOURCES ROW (LIGHT-SOURCE-PARITY-SWEEP-76, 24 December 2026): docs/light-sources.json holds the light source
census's figures of the newest run, written by tools/light_census.py --tracker (never by hand). When that file is in
the tree, measure draws the worlds row "light-sources" from it (light_record), a row its tracker computes like the
progress rows, whose parts (children) are the effects that keep it partial; without the file there is no such row. A
row of the "lights" tracker is refused by the schema of a release before v0.0.76 (its tracker list and its records are
closed), which tests/test_feature_moves.py Compat holds this tree's data to.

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
# the light source census's figures of the newest run (tools/light_census.py --tracker; LIGHT-SOURCE-PARITY-SWEEP-76)
LIGHTS = ROOT / 'docs' / 'light-sources.json'
LIGHTS_SCHEMA = 'amiwind-light-sources-1'
LIGHTS_KEY = 'light-sources'
MOVES =ROOT / 'docs' / 'feature-moves.json'
MOVES_SCHEMA = ROOT / 'docs' / 'feature-moves.schema.json'
# THE SOUND PARITY ROW (SFX-ALL-MAPPED-73, v0.0.76): the figures of the sound table's event rows, one per call site
# of OpenMW's code that plays a sound and per record use outside it (tools/sound_parity.py tracker writes them, never
# by hand; docs/SOUND_PARITY.md). The row "sound-parity" of the game systems is drawn from them only while the file
# is in the tree: the readers know the tracker before the data holds its row (expand, then contract).
SOUNDS = ROOT / 'docs' / 'sound-parity-figures.json'
SOUNDS_SCHEMA = 'amiwind-sound-parity-1'
README = ROOT / 'README.md'
NOTES = ROOT / 'docs' / 'releases' / 'notes'
README_BLOCKS = ('README-WORKS', 'README-NEXT', 'README-VERSION')

# THE STAGES OF A ROW (ROADMAP-AUTO-SYNC-73, 10 December 2026): every feature and every part of a feature moves through
# these, forward one stage at a time, each move with its evidence; a move back is a regression and names its register
# entry. docs/feature-moves.json holds every move and is the one source of a row's stage; the state of a row in this
# data (and of a game parity row in docs/game-features.json) is written from its stage by `move` and refused by the
# check when the two disagree. A row with no move recorded reads its stage from its state (stage_of_state), so data of
# an older version, made before the moves file, reads as it always did.
MOVE_STAGES = ('missing', 'built', 'tested', 'seen', 'plays')
STAGE_LABEL = {'missing': 'missing', 'built': 'built', 'tested': 'checked by tests', 'seen': 'seen in play',
               'plays': 'plays as the original'}
MOVE_KINDS = ('start', 'forward', 'regression')
ROLES = ('maintainer', 'developer', 'worker', 'build-check', 'tester')
COMPUTED = ('progress', 'mwscript', 'lights', 'sound-parity')   # trackers whose rows' state is computed from counts,
#                                                                 never written by a move
# the evidence a forward move to each stage carries (the move to plays carries the parts it checked)
STAGE_EVIDENCE = {'built': 'the commit and the passed gate that built it (--commit, --gate)',
                  'tested': 'the test that checks it (--test tests/...)',
                  'seen': 'the gallery entry of the still or clip that shows it in play (--gallery ID)',
                  'plays': 'every part of the row seen in play and no open register entry linked to it'}
# THE PROOF IN PLAY OF A ROW (PROOF-LEVELS-AUTO-TRIES-75, 18 December 2026): the checks of a row are the macro library's
# (tools/macro_library.py row_checks: its sweep row's entry, every entry whose feature it is, each claim of
# tests/macros/claims.json on it, a claim with no entry a check of its own), each with its proof level computed from the
# tries ledger and the review and approval records (0 not seen in play, 1 seen in play by an automated run, 2 confirmed
# by a reviewer, 3 approved by the maintainer). The row's level is the LOWEST of its checks' levels; a row no check names
# has level 0. `move --to seen` (and every move that passes seen) is refused below level 1, naming the checks with no
# played PASS. A row that stands at seen or beyond with level 0 got there by a move made before the levels: it is never
# moved back by this, and the check names each one as a warning (seen by an older move, no proof level yet) for review.
# The roadmap's tables show each row's level.
PROOF_LEVEL_NAMES = ('not seen in play', 'seen in play by an automated run', 'confirmed by a reviewer',
                     'approved by the maintainer')
PROOF_MIN_SEEN = 1
NAMES_SHOWN = 12        # the checks a refusal or a warning names; the rest are counted
# BEYOND THE ORIGINAL (ROADMAP-AUTO-SYNC-73, 10 December 2026): a row may carry, apart from its stage, what AmiWind
# adds beyond the original (and beyond OpenMW where that holds), in docs/feature-moves.json "enhanced": each entry with
# the original's behaviour, its evidence (a commit and its gate, a test, or a gallery entry), the version it is in since
# and the version and time it was recorded. Written by `enhance`; refused without evidence.
# THE TEXTS THAT SPEAK FOR THE ROWS (the same day): the next work of a row ("next", the main page's What comes next and
# the roadmap's next versions) and the main page's What already works ("works") are data too, each bound to the stage of
# the rows it speaks for when it was written; a move of such a row makes it stale (the check refuses it) until it is
# rewritten or confirmed (`text`, or `move --next` / `--texts-hold` in the same call). A row that plays has no next work.
PLACEHOLDER = re.compile(r'\{([a-z0-9-]+)\.([a-z_]+)\}')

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
LINKS_SHOWN = 6         # the register entries a feature's row names on the road; the rest are counted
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


def next_version(v=None):
    """The version a record written now ships in: the snapshot after the VERSION file's (the VERSION file names the
    last snapshot until the next one is cut): 0.0.73-dev2 -> v0.0.73-dev3, 0.0.73-rc1 -> v0.0.73 (a candidate's fixes
    go into the release), 0.0.73 -> v0.0.74-dev1."""
    v = (v or version()).lstrip('v')
    m = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)(\d+))?', v)
    if not m:
        return 'v' + v
    a, b, c, kind, n = m.groups()
    if kind == 'dev':
        return 'v%s.%s.%s-dev%d' % (a, b, c, int(n) + 1)
    if kind:
        return 'v%s.%s.%s' % (a, b, c)
    return 'v%s.%s.%d-dev1' % (a, b, int(c) + 1)


def long_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%d %s %d' % (d, MONTHS[m - 1], y)


def register():
    data = json.loads(BUGS.read_text(encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('bugs', [])
    return {b['id']: b for b in rows if isinstance(b, dict) and 'id' in b}


def zero():
    return {p: 0 for p in PRIORITIES}


# ---------------------------------------------------------------- the stages -------------------------------------------

def empty_moves():
    return {'schema': 'feature-moves 1', 'stages': list(MOVE_STAGES), 'moves': []}


def load_moves(path=None):
    """docs/feature-moves.json, or an empty record when the tree has none (a tree of a version before the moves file:
    every row then reads its stage from its state)."""
    p = Path(path or MOVES)
    return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else empty_moves()


def save_moves(moves, path=None):
    Path(path or MOVES).write_text(json.dumps(moves, ensure_ascii=False, indent=1) + '\n', encoding='utf-8',
                                   newline='\n')


def stage_of_state(state):
    """The stage a row with no move recorded stands at, read from its state: missing and plays as they are, every other
    state (partial, not checked in play) the first stage after missing, since nothing recorded says more."""
    return {'missing': 'missing', 'plays': 'plays'}.get(state, 'built')


def state_fits_stage(state, stage):
    """True when a row's state (this data's enum) agrees with its stage: missing with missing, plays with plays, and
    the stages between with partial or not checked in play (never not checked in play once seen in play)."""
    if stage is None:
        return True
    if stage in ('missing', 'plays') or state in ('missing', 'plays'):
        return state == stage
    return not (stage == 'seen' and state == 'not-checked')


def stages(doc, moves):
    """{row key: (stage, its last move or None)} for every feature and part of the tree: the stage of its last move,
    else the one read from the row's state (a part, which has no state, then stands at None: no stage recorded). An
    outside part has no stage and is not in it."""
    out = {f['key']: (stage_of_state(f['state']), None) for f in doc['features']}
    out.update({c['key']: (None, None) for c in children(doc)})
    for m in moves.get('moves', []):
        if m.get('row') in out:
            out[m['row']] = (m.get('to'), m)
    return out


def ensure_start(doc, moves, by='developer', force=False):
    """A start record for every feature that has none yet (a feature added to the road): its stage read from its state.
    Returns how many were written. Nothing is written into a record that does not exist yet (a tree before the moves
    file keeps reading the stages from the states) unless FORCE (the `begin` command)."""
    if not force and not moves['moves'] and not MOVES.is_file():
        return 0
    have = {m['row'] for m in moves['moves']}
    n = 0
    for f in doc['features']:
        if f['key'] not in have:
            s = stage_of_state(f['state'])
            moves['moves'].append({'row': f['key'], 'from': s, 'to': s, 'kind': 'start', 'version': next_version(),
                                   'at': utc_now(), 'by': by, 'evidence': {},
                                   'why': 'The stage the feature stood at when its record began.'})
            n += 1
    return n


def state_for(f, stage):
    """The state a feature takes at STAGE: missing and plays as they are; between them its present state when that
    fits (partial, or not checked in play before it is seen), else partial."""
    if stage in ('missing', 'plays'):
        return stage
    return f['state'] if f['state'] in ('partial', 'not-checked') and state_fits_stage(f['state'], stage) else 'partial'


def utc_now():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def kids_of(doc, key):
    return [c['key'] for c in children(doc) if c['parent'] == key]


def parts_below(doc, key):
    """Every part below KEY (its parts, their parts and so on), parents first."""
    out, todo = [], kids_of(doc, key)
    while todo:
        k = todo.pop(0)
        if k not in out:
            out.append(k)
            todo = kids_of(doc, k) + todo
    return out


def release_of(v):
    """The release a version belongs to: v0.0.73-dev3 -> v0.0.73."""
    return str(v).split('-')[0]


# ---------------------------------------------------------------- the proof in play ------------------------------------

_PROOFS = {}


def row_proofs(root=ROOT):
    """{row key: (its proof level, [(check name, level, state), ...])} of every row the macro library has a check for
    (tools/macro_library.py row_checks): the level is the lowest of its checks' levels. A row missing from it has no
    check (level 0). Read once per tree; {} when the library cannot be read (every row then reads level 0)."""
    key = str(root)
    if key not in _PROOFS:
        try:
            import macro_library as ml
            lib = ml.Library(Path(root))
            out = {}
            for it in ml.row_checks(lib):
                checks = [(c['name'], c['level']['level'], c['state']) for c in it['checks']]
                out[it['row']] = (min(lv for _, lv, _ in checks), checks)
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            out = {}
        _PROOFS[key] = out
    return _PROOFS[key]


def proof_of(row, proofs):
    """(ROW's proof level, its checks): level 0 and no checks for a row no check names."""
    return proofs.get(row, (0, []))


def names_text(names):
    shown = ', '.join(names[:NAMES_SHOWN])
    return shown + (' and %d more' % (len(names) - NAMES_SHOWN) if len(names) > NAMES_SHOWN else '')


def proof_refusals(row, proofs):
    """Why ROW may not move to seen in play: its proof in play is below level 1 (PROOF_MIN_SEEN), with the checks that
    have no played PASS; [] when every check has one."""
    level, checks = proof_of(row, proofs)
    if not checks:
        return ['to seen: no check of the macro library names %s yet (an entry whose feature it is, its sweep row or a '
                'claim of tests/macros/claims.json on it), so its proof in play is level 0, %s: write the check and '
                'record a played PASS of it (tools/macro_library.py try)' % (row, PROOF_LEVEL_NAMES[0])]
    if level >= PROOF_MIN_SEEN:
        return []
    low = [n for n, lv, _ in checks if lv < PROOF_MIN_SEEN]
    return ['to seen: the proof in play of %s is level %d, %s (the lowest of its %d check%s); no played PASS yet: %s '
            '(a PASS try recorded by tools/macro_library.py try; a check with no entry needs its entry first)' % (
                row, level, PROOF_LEVEL_NAMES[level], len(checks), '' if len(checks) == 1 else 's', names_text(low))]


def proof_warnings(doc, moves, proofs=None):
    """The rows that stand at seen in play or beyond with proof level 0: moved there before the proof levels (or read
    as playing from their tracker). Never moved back; each named for review. One line each."""
    proofs = row_proofs() if proofs is None else proofs
    out = []
    for key, (stage, last) in stages(doc, moves).items():
        if stage not in ('seen', 'plays'):
            continue
        level, checks = proof_of(key, proofs)
        if level >= PROOF_MIN_SEEN:
            continue
        low = [n for n, lv, _ in checks if lv < PROOF_MIN_SEEN]
        out.append('%s (%s%s): seen by an older move, no proof level yet (%s)' % (
            key, STAGE_LABEL[stage], ' since %s' % last['version'] if last and last.get('version') else '',
            'no check names it' if not checks else 'no played PASS: %s' % names_text(low)))
    return out


def proof_cell(key, proofs):
    """A row's proof in play as the roadmap's tables show it."""
    level, checks = proof_of(key, proofs)
    if not checks:
        return 'no check yet'
    return '%d, %s (%d check%s)' % (level, PROOF_LEVEL_NAMES[level], len(checks), '' if len(checks) == 1 else 's')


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


def moves_problems(doc, moves, bugs, root=None):
    """Every reason docs/feature-moves.json is not valid, one line each (ROADMAP-AUTO-SYNC-73): its schema; a move on a
    row that is no feature and no part of the tree; a move that does not start where the row stood after its move
    before; a forward move that skips a stage or lacks its evidence; a move back without its register entry; a row
    whose state and stage disagree; a row at plays with a part below seen in play; and a text that names an id a page
    may not show."""
    root = ROOT if root is None else Path(root)
    schema = json.loads(MOVES_SCHEMA.read_text(encoding='utf-8'))
    out = ['feature-moves: ' + p for p in validate(moves, schema)]
    if out:
        return out
    feats = {f['key']: f for f in doc['features']}
    kids = {c['key'] for c in children(doc)}
    parent_of = {c['key']: c['parent'] for c in children(doc)}
    now = {}
    for n, m in enumerate(moves['moves']):
        row, a, b, kind, ev = m['row'], m['from'], m['to'], m['kind'], m['evidence']
        where = 'feature-moves %d (%s, %s)' % (n + 1, row, kind)
        if row not in feats and row not in kids:
            out.append('%s: %s is no feature and no part of the road (an outside part has no stage)' % (where, row))
            continue
        if kind == 'start':
            if row in now or a != b:
                out.append('%s: a start record is the first record of its row and keeps its stage' % where)
            if row in kids:
                pst = now.get(parent_of.get(row))
                if pst is None or MOVE_STAGES.index(b) > MOVE_STAGES.index(pst):
                    out.append('%s: a part\'s record begins at most at the stage of its parent %s (%s)'
                               % (where, parent_of.get(row), pst or 'no record before it'))
            now[row] = b
            continue
        if row in feats and row not in now:
            out.append('%s: the first record of a feature is its start record' % where)
        if row in kids and row not in now:
            pst = now.get(parent_of.get(row))
            if pst is None or MOVE_STAGES.index(a) > MOVE_STAGES.index(pst):
                out.append('%s: a part\'s first move starts at most at the stage of its parent %s (%s)'
                           % (where, parent_of.get(row), pst or 'no record before it'))
        if row in now and now[row] != a:
            out.append('%s: it starts at %s, but the row stood at %s after its move before' % (where, a, now[row]))
        if kind == 'forward' and m['by'] != 'build-check' and not m.get('commit'):
            out.append('%s: a forward move names the commit of the work that moved it' % where)
        if m['by'] == 'build-check' and row not in {k for k, f in feats.items()
                                                    if f['source']['tracker'] in COMPUTED}:
            out.append('%s: only a row a tracker computes is moved by the measure itself (build-check)' % where)
        i, j = MOVE_STAGES.index(a), MOVE_STAGES.index(b)
        if kind == 'forward':
            if j != i + 1:
                out.append('%s: a forward move goes one stage at a time (%s to %s)' % (where, a, b))
            elif b == 'built' and not (ev.get('gate') and ev.get('commit')):
                out.append('%s: a move to built names %s' % (where, STAGE_EVIDENCE['built']))
            elif b == 'tested' and not (ev.get('test') and (root / ev['test']).is_file()):
                out.append('%s: a move to tested names %s, a file of the tree (%s)' % (where, STAGE_EVIDENCE['tested'],
                                                                                      ev.get('test') or 'none named'))
            elif b == 'seen' and not ev.get('gallery'):
                out.append('%s: a move to seen names %s' % (where, STAGE_EVIDENCE['seen']))
            elif b == 'plays':
                low = [k for k in parts_below(doc, row) if now.get(k) not in ('seen', 'plays')]
                if low:
                    out.append('%s: a move to plays needs every part of the row seen in play: %s %s not' % (
                        where, ', '.join(low), 'is' if len(low) == 1 else 'are'))
        else:
            if j >= i:
                out.append('%s: a regression moves the row back (%s to %s)' % (where, a, b))
            if not ev.get('entry') or ev['entry'] not in bugs:
                out.append('%s: a move back is a regression and names its register entry (--entry ID of '
                           'docs/bugs/bugs.json; %s)' % (where, ev.get('entry') or 'none named'))
        now[row] = b
    st = stages(doc, moves)
    for k, f in feats.items():
        stage, last = st[k]
        if last is None:
            if moves['moves']:
                out.append('%s: a feature without a stage record (its start record is written by complete_game.py add '
                           'or measure)' % k)
            continue
        if not state_fits_stage(f['state'], stage):
            out.append('%s: its state is %s but its stage is %s (moved in %s): %s' % (
                k, f['state'], stage, last['version'],
                'its tracker computes the state: `complete_game.py measure` (or sync) records the move back with the '
                'open register entry that holds it, or forward from seen in play' if f['source']['tracker'] in COMPUTED
                else 'a state is changed by `complete_game.py move`, never by hand or by `set`'))
        if stage == 'plays':
            low = [c for c in parts_below(doc, k) if st[c][0] not in ('seen', 'plays')]
            if low:
                out.append('%s: plays as the original while its part%s %s %s not seen in play' % (
                    k, '' if len(low) == 1 else 's', ', '.join(low), 'is' if len(low) == 1 else 'are'))
    out += enhanced_problems(doc, moves, root)
    out += texts_problems(doc, moves, st)
    linked = {b for f in doc['features'] for b in f['bugs']} | {m['evidence'].get('entry') for m in moves['moves']}
    for where, text in moves_texts(moves):
        for word in sorted(set(ID_WORD.findall(text)) - linked):
            out.append('feature-moves %s: names %s, which is not a register entry the data links; say it in plain words'
                       % (where, word))
    return out


def moves_texts(moves):
    """(where, text) for every text of the moves record a page shows."""
    for n, m in enumerate(moves.get('moves', [])):
        yield 'move %d (%s) why' % (n + 1, m['row']), m['why']
    for e in moves.get('enhanced', []):
        yield 'enhanced %s' % e['row'], e['what'] + ' ' + e['compared']
    for e in moves.get('next', []):
        yield 'next %s' % e['row'], e['text']
    for e in moves.get('works', []):
        yield 'works %s' % e['key'], e['title'] + ' ' + e['text']


def enhanced_problems(doc, moves, root=None):
    """Every reason an "enhanced" entry (what AmiWind adds beyond the original) is not valid, beyond the schema: it
    names a feature of the road, its evidence (a commit with its passed gate, a test of the tree or a gallery entry),
    and a test or page it names exists."""
    root = ROOT if root is None else Path(root)
    feats = {f['key'] for f in doc['features']} | {c['key'] for c in children(doc)}
    out = []
    for n, e in enumerate(moves.get('enhanced', [])):
        ev = e['evidence']
        where = 'feature-moves enhanced %d (%s)' % (n + 1, e['row'])
        if e['row'] not in feats:
            out.append('%s: %s is no feature and no part of the road' % (where, e['row']))
        if not ((ev.get('commit') and ev.get('gate')) or ev.get('test') or ev.get('gallery')):
            out.append('%s: names no evidence (a commit with its gate, a test, or a gallery entry)' % where)
        if ev.get('test') and not (root / ev['test']).is_file():
            out.append('%s: its test %s is not a file of the tree' % (where, ev['test']))
        if e.get('page') and not (root / e['page']).is_file():
            out.append('%s: its page %s is not a file of the tree' % (where, e['page']))
    return out


def measured_of(doc):
    return {f['key']: f['measured'] for f in doc['features']}


def fill(text, doc):
    """TEXT with every {row.field} replaced by the row's measured number (1,234 style)."""
    got = measured_of(doc)
    return PLACEHOLDER.sub(lambda m: '{:,}'.format(got[m.group(1)][m.group(2)]), text)


def texts_problems(doc, moves, st=None):
    """Every reason a text that speaks for rows is stale or not valid (ROADMAP-AUTO-SYNC-73): a next or works text
    whose row moved since it was written or confirmed, a next text of a row that plays as the original, a row named
    that is no row of the tree, one next text per row, and a {row.field} that names no measured number."""
    st = stages(doc, moves) if st is None else st
    outside = {p['key'] for p in doc['outside']}
    got = measured_of(doc)
    out = []
    seen = set()
    for e in moves.get('next', []):
        k = e['row']
        where = 'feature-moves next %s' % k
        if k in seen:
            out.append('%s: one next text per row' % where)
        seen.add(k)
        if k not in st and k not in outside:
            out.append('%s: %s is no row of the tree' % (where, k))
            continue
        now = st.get(k, (None, None))[0]
        if now == 'plays':
            out.append('%s: the row plays as the original, so it has no next work (drop the text: complete_game.py '
                       'text next %s --drop)' % (where, k))
        elif e['stage'] != now:
            out.append('%s: written at the stage %s, the row is now at %s: rewrite it or confirm it still holds '
                       '(complete_game.py text next %s --text ... | --holds)' % (where, e['stage'], now, k))
    keys = set()
    for e in moves.get('works', []):
        where = 'feature-moves works %s' % e['key']
        if e['key'] in keys:
            out.append('%s: one works line per key' % where)
        keys.add(e['key'])
        for k, stage in sorted(e['rows'].items()):
            if k not in st and k not in outside:
                out.append('%s: %s is no row of the tree' % (where, k))
            elif st.get(k, (None, None))[0] != stage:
                out.append('%s: written with %s at the stage %s, it is now at %s: rewrite it or confirm it still holds '
                           '(complete_game.py text works %s --text ... | --holds)' % (where, k, stage,
                                                                                     st.get(k, (None, None))[0], e['key']))
    for where, text in moves_texts(moves):
        for row, field in PLACEHOLDER.findall(text):
            if not isinstance(got.get(row, {}).get(field), int):
                out.append('feature-moves %s: {%s.%s} names no measured number of the road' % (where, row, field))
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
    if 'anyOf' in schema:                   # one of the branches must hold (feature-moves.schema.json: a stage or null)
        tried = [validate(value, s, root, where) for s in schema['anyOf']]
        if all(tried):
            return ['%s: matches none of its allowed forms (%s)' % (where, '; '.join(t[0] for t in tried))]
    kind = schema.get('type')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}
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
        if len(value) < schema.get('minProperties', 0):
            out.append('%s: at least %d entries' % (where, schema['minProperties']))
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


def tracker_records(bugs=None, doc=None, gf=None):
    """The records the trackers give, by key: {key: (area, name, state, way, ref, tracker, evidence, missing, bugs,
    measured)} as dicts, from the repository's own tracker files only (measure and check both use it). GF: the game
    parity tracker's data when it is not the file's (a move checks its change before anything is written).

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
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8')) if gf is None else gf
    for f in gf['features']:
        area = 'worlds' if f['id'] in GF_WORLDS else 'scripts' if f['area'] == 'scripts' else 'systems'
        out[f['id']] = dict(area=area, name=f['name'], state=GF_STATE[f['state']], way=gf_way(f['reference']),
                            source={'tracker': 'game-features', 'ref': f['id']},
                            evidence=(f.get('proof') or f['what'])[:1200], missing=f.get('missing') or '',
                            # its open register entries by their feature field (ROADMAP-AUTO-SYNC-73: the parity
                            # tracker's typed list went stale and is no longer kept)
                            bugs=list(faults.get(f['id'], [])), measured={})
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
    if LIGHTS.is_file():
        out[LIGHTS_KEY] = light_record(json.loads(LIGHTS.read_text(encoding='utf-8')), faults.get(LIGHTS_KEY, []))
    sounds = sound_parity_record(faults)
    if sounds:
        out['sound-parity'] = sounds
    return out


def light_record(figures, still=()):
    """The "Light sources" row of the light census's FIGURES (docs/light-sources.json, the newest run's, written by
    tools/light_census.py --tracker): every placed light of the three masters against what the image carries. Its
    state is computed: partial while a light is missing or wrong, an effect stands (a flickering light baked at one
    level, an outdoor lamp lit with another radius or animated by its kind, a darkener that adds light or is left out)
    or an open register entry names it (STILL); else not checked in play, since a census never shows it in play."""
    if figures.get('schema') != LIGHTS_SCHEMA:
        raise ValueError('%s: schema %r, not %s' % (LIGHTS, figures.get('schema'), LIGHTS_SCHEMA))
    m = {k: int(v) for k, v in figures['measured'].items()}
    n = '{:,}'.format
    miss = []
    gone = [g for g in figures.get('gaps') or () if g['state'] == 'missing']
    if m['missing']:
        miss.append('%s of the %s placed lights are not in the image (%s)' % (
            n(m['missing']), n(m['placed']), '; '.join('%s %s' % (n(g['count']), g['what']) for g in gone)))
    if m['wrong']:
        miss.append('%s carry another radius, colour or flags than the original' % n(m['wrong']))
    if m['flicker_baked_fixed']:
        miss.append('%s lights indoors that flicker or pulse are baked at one fixed level' % n(m['flicker_baked_fixed']))
    if m['lamp_radius_not_used']:
        miss.append('%s lamps outdoors light at one radius for all, not their own' % n(m['lamp_radius_not_used']))
    if m['lamp_flicker_by_class']:
        miss.append('%s lamps outdoors flicker or hold steady by their kind, not by their own flags'
                    % n(m['lamp_flicker_by_class']))
    if m['darkeners_as_light'] or m['darkeners_left_out']:
        miss.append('%s darkeners indoors add light instead of taking it away and %s outdoors are left out' % (
            n(m['darkeners_as_light']), n(m['darkeners_left_out'])))
    if still:
        miss.append(faults_line(list(still)))
    state = 'partial' if miss else 'not-checked'
    miss.append('the lights are not yet checked in play place by place')
    return dict(
        area='worlds', name='Light sources: every placed light of the three masters', state=state,
        way=['original', 'amiwind'], source={'tracker': 'lights', 'ref': 'census'},
        evidence='%s of the %s placed lights of the three masters carried into the image of %s, and %s more off in '
                 'the original stay off; %s homes counted for their lights at night (the light census, '
                 'docs/LIGHT_SOURCES.md)'
                 % (n(m['ours']), n(m['placed']), figures.get('build') or 'the newest build', n(m['off']),
                    n(m['homes'])),
        missing=sentence('; '.join(miss)), bugs=list(still), measured=m)


def sound_parity_record(faults):
    """The sound parity row from SOUNDS (None while the file is not in the tree): partial while an event row in the
    game plays in part or not at all, or an open register entry names the row; else not-checked (the table says the
    engine asks for every sound, which is not hearing it in play). It never plays as the original from counts."""
    if not SOUNDS.is_file():
        return None
    data = json.loads(SOUNDS.read_text(encoding='utf-8'))
    if data.get('schema') != SOUNDS_SCHEMA:
        return None
    m = {k: int(v) for k, v in data['measured'].items()}
    still = faults.get('sound-parity', [])
    n = '{:,}'.format
    gaps = m['partly'] + m['missing']
    missing = sentence('; '.join(x for x in (
        '%s play in part and %s not yet' % (n(m['partly']), n(m['missing'])) if gaps else '',
        'what plays is asked for in the code and not yet heard in play event by event',
        faults_line(still) if still else '') if x))
    return dict(
        area='systems', name='Every sound the original plays, event by event',
        state='partial' if gaps or still else 'not-checked', way=['original', 'openmw'],
        source={'tracker': 'sound-parity', 'ref': 'events'},
        evidence='%s of the %s event rows in the game play in the code (%s more are outside the game or unused, '
                 '%s relays are not counted); the sound table, docs/SOUND_PARITY.md'
                 % (n(m['plays']), n(m['in_game']), n(m['outside'] + m['unused']), n(m['relays'])),
        missing=missing, bugs=list(still), measured=m)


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

def problems(doc, bugs=None, root=ROOT, moves=None, gf=None):
    """Every reason the data is not valid or not backed by its trackers, one line each. MOVES: the moves record
    (default docs/feature-moves.json); GF: the game parity tracker's data (default docs/game-features.json)."""
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    out = validate(doc, schema)
    if out:
        return out
    bugs = register() if bugs is None else bugs
    out += moves_problems(doc, load_moves() if moves is None else moves, bugs, root)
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
    derived = tracker_records(bugs, doc, gf)
    for f in doc['features']:
        k, src = f['key'], f['source']
        for b in f['bugs']:
            if b not in bugs:
                out.append('%s: register ID %s is not in docs/bugs/bugs.json' % (k, b))
        if f['state'] != 'plays' and not f['missing'].strip():
            out.append('%s: a feature that does not play as the original says what is missing' % k)
        if src['tracker'] in ('progress', 'game-features', 'mwscript', 'lights', 'sound-parity'):
            want = derived.get(k)
            if want is None or want['source'] != src:
                out.append('%s: source %s:%s names nothing its tracker gives (complete_game.py measure)'
                           % (k, src['tracker'], src['ref']))
                continue
            # the texts too (ROADMAP-AUTO-SYNC-73: a tracker's changed missing or evidence left the road's text behind
            # without a refusal, since only the four fields were compared)
            for field in ('area', 'state', 'measured', 'bugs', 'missing', 'evidence'):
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


def notes_problems(doc, moves, ver=None):
    """The release notes of VERSION must name every feature or part that moved out of missing, to plays as the
    original, or back (a regression) in it: a development snapshot's notes its own moves, a release's notes the moves
    of all its versions. The lines to take are printed by `complete_game.py moves --version V`."""
    ver = 'v' + (ver or version())
    path = NOTES / ('RELEASE-%s.md' % ver)
    if not path.is_file():
        return []
    text = path.read_text(encoding='utf-8').lower()
    out = []
    for head, name, _line in notes_lines(doc, moves, ver):
        if head != 'Moved' and name.lower() not in text:
            out.append('%s: the notes do not name %s (%s in %s; complete_game.py moves --version %s prints the line)'
                       % (path.relative_to(ROOT).as_posix(), name, head.lower(), ver, ver))
    return out


def page_problems(doc):
    out = []
    moves = load_moves()
    if not ROADMAP.is_file() or ROADMAP.read_text(encoding='utf-8') != render_roadmap(doc):
        out.append('docs/ROADMAP.md is stale: run tools/complete_game.py render')
    if not README.is_file() or any(BEGIN % b not in README.read_text(encoding='utf-8') for b in README_BLOCKS):
        out.append('README.md has no generated blocks %s (the main page\'s works, next work and version lines are '
                   'drawn from the feature data)' % ', '.join(README_BLOCKS))
    elif README.read_text(encoding='utf-8') != render_readme(doc, moves=moves):
        out.append('README.md is stale: run tools/complete_game.py render')
    out += notes_problems(doc, moves)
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
                                              .is_file() else b for b in f['bugs'][:LINKS_SHOWN]) +
                     (' and %d more' % (len(f['bugs']) - LINKS_SHOWN) if len(f['bugs']) > LINKS_SHOWN else ''))
    return '; '.join(parts) or 'none open'


def cell(text):
    return (text or '-').replace('|', '/').replace('\n', ' ').strip() or '-'


def headline(doc, moves=None):
    """The first line of the road: what works first, then the counts (the totals of every area together), and in how
    many features AmiWind goes beyond the original (docs/feature-moves.json "enhanced").

    The lead (every space of the three masters is in the game) is read from the COUNTED spaces, every land row's ready
    against its total, never from the rows' states: an open fault found in play holds a land row at partial while every
    space is still in the game (ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72)."""
    feats = doc['features']
    t = tally(feats)
    lands = [f for f in feats if f['source']['tracker'] == 'progress']
    spaces = sum(f['measured']['total'] for f in lands)
    lead = ('you can go everywhere: every one of the %s places of Vvardenfell, Mournhold and Solstheim (towns, '
            'wilderness, rooms, caves and ruins) is in the game. ' % '{:,}'.format(spaces)
            if lands and all(f['measured']['ready'] == f['measured']['total'] for f in lands) else '')
    beyond = beyond_count(doc, moves)
    # in the game's own words, never "features" or "areas" (the maintainer, 13 December 2026: the old line told a
    # player nothing): what the rows are, area by area, then where they stand
    kinds = []
    for a in doc['areas']:
        n = sum(1 for f in feats if f['area'] == a['key'])
        if n:
            kinds.append(AREA_PLAIN.get(a['key'], '%d rows of ' + a['name'].lower()) % n)
    return ('**Where the game stands (%s):** %sThe road below follows %d parts of the game: %s. **%d of them play as in '
            'the original**, %d work but are not complete yet, %d are missing, and %d are in the game but not yet '
            'tried in play.%s'
            % (long_date(doc['updated']), lead, len(feats), and_list(kinds), t['plays'], t['partial'], t['missing'],
               t['not-checked'], ' In %d of them AmiWind does more than the original.' % beyond if beyond else ''))


# what each area's rows are, in a player's words (headline, plain_lists)
AREA_PLAIN = {'worlds': '%d for the lands and their places', 'systems': '%d game systems',
              'scripts': '%d for the game\'s scripts', 'interactions': '%d kinds of things you use in the world',
              'quests': 'the %d quest lines'}
AREA_LIST = {'worlds': 'Places', 'systems': 'Game systems', 'scripts': 'Scripts',
             'interactions': 'Things you use in the world', 'quests': 'Quest lines'}


def and_list(items):
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1] if items else ''


def plain_lists(doc, moves=None):
    """The player's summary under the first line: every row by name, grouped by where it stands and then by what it
    is, so a reader sees which systems, things and quest lines are in, which are not complete and which are not tried
    in play yet, without reading the tables."""
    feats = doc['features']
    beyond = {top_feature(doc, e['row']) for e in (moves or {}).get('enhanced', [])} - {None}
    out = []
    for state, title in (('plays', 'Plays as in the original'), ('partial', 'In the game, not complete yet'),
                         ('not-checked', 'In the game, not yet tried in play'), ('missing', 'Missing')):
        rows = [f for f in feats if f['state'] == state]
        if not rows:
            out.append('- **%s:** none.' % title)
            continue
        out.append('- **%s (%d):**' % (title, len(rows)))
        for a in doc['areas']:
            mine = [f['name'] for f in rows if f['area'] == a['key']]
            if mine:
                out.append('  - %s: %s.' % (AREA_LIST.get(a['key'], a['name']), '; '.join(mine)))
    if beyond:
        out.append('- **Where AmiWind does more than the original (%d):** %s.'
                   % (len(beyond), '; '.join(f['name'] for f in feats if f['key'] in beyond)))
    return out


def beyond_count(doc, moves):
    """The features (a part counting for its feature) in which AmiWind goes beyond the original."""
    return len({top_feature(doc, e['row']) for e in (moves or {}).get('enhanced', [])} - {None})


def names_of(doc):
    """{row key: its name} for the features, their parts and the outside parts."""
    out = {f['key']: f['name'] for f in doc['features']}
    out.update({c['key']: c['name'] for c in children(doc)})
    out.update({p['key']: p['name'] for p in doc['outside']})
    return out


def state_cell(f, st):
    """A row's state, and its stage with the version it moved in when a move is recorded."""
    stage, last = st.get(f['key'], (None, None))
    label = STATE_LABEL[f['state']]
    if last is None or last['kind'] == 'start':
        return label
    if STAGE_LABEL[stage] == label:
        return '%s since %s' % (label, last['version'])
    return '%s: %s since %s' % (label, STAGE_LABEL[stage], last['version'])


# the main quest's row names the page that numbers its chain rung by rung (MSQ-RUNG-MAP-PAGE-75; tools/main_chain.py)
CHAIN_LINKS = {'quest-main': ('the chain, rung by rung', 'macros/quest-main.md#the-chain-rung-by-rung')}


def name_cell(f, beyond=()):
    link = CHAIN_LINKS.get(f['key'])
    return (cell(f['name']) + (' ([%s](%s))' % link if link else '') +
            (' *(beyond the original)*' if f['key'] in beyond else ''))


def block_beyond(doc, moves):
    """Where AmiWind goes beyond the original: every "enhanced" entry, with the original's behaviour, in the road's
    order of features."""
    order = {f['key']: n for n, f in enumerate(doc['features'])}
    names = names_of(doc)
    rows = sorted(moves.get('enhanced', []), key=lambda e: order.get(top_feature(doc, e['row']), 999))
    if not rows:
        return []
    lines = ['### Beyond the original', '',
             'Where AmiWind already does more than the original game (and than OpenMW, where the line says so), each '
             'with its evidence in the data; a feature can be partial and still go beyond the original in a part of '
             'it.', '',
             '| Feature | What AmiWind adds | The original | Since |', '| --- | --- | --- | --- |']
    for e in rows:
        lines.append('| %s | %s | %s | %s |' % (cell(names.get(e['row'], e['row'])), cell(e['what']), cell(e['compared']),
                                               e['since']))
    lines.append('')
    return lines


def moved_lines(doc, moves, release):
    """The moves of RELEASE (every version of it: v0.0.73 takes v0.0.73-dev1 ... and v0.0.73), one plain line each,
    in their order."""
    names = names_of(doc)
    out = []
    for m in moves.get('moves', []):
        if m['kind'] == 'start' or release_of(m['version']) != release:
            continue
        line = '**%s**: from %s to %s in %s' % (names.get(m['row'], m['row']), STAGE_LABEL[m['from']],
                                               STAGE_LABEL[m['to']], m['version'])
        if m['kind'] == 'regression':
            line += ', a regression ([%s](bugs/%s.md))' % (m['evidence']['entry'], m['evidence']['entry'])
        out.append('- ' + line + '. ' + sentence(m['why']))
    return out


def notes_lines(doc, moves, version):
    """The release notes' lines of the moves of VERSION (an exact version such as v0.0.73-dev3, or a release such as
    v0.0.73 for all its versions): New (a feature out of missing), Now playable (a feature at plays), Regressed (a move
    back) and Moved (every other forward move)."""
    names = names_of(doc)
    exact = '-' in version
    out = []
    for m in moves.get('moves', []):
        if m['kind'] == 'start' or (m['version'] != version if exact else release_of(m['version']) != version):
            continue
        name = names.get(m['row'], m['row'])
        if m['kind'] == 'regression':
            out.append(('Regressed', name, '%s, back from %s to %s (%s)' % (name, STAGE_LABEL[m['from']],
                                                                            STAGE_LABEL[m['to']],
                                                                            m['evidence']['entry'])))
        elif m['from'] == 'missing':
            out.append(('New', name, '%s: %s' % (name, sentence(m['why']))))
        elif m['to'] == 'plays':
            out.append(('Now playable', name, '%s: %s' % (name, sentence(m['why']))))
        else:
            out.append(('Moved', name, '%s, from %s to %s' % (name, STAGE_LABEL[m['from']], STAGE_LABEL[m['to']])))
    return out


def block_complete(doc, bugs, moves=None):
    moves = empty_moves() if moves is None else moves
    st = stages(doc, moves)
    beyond = {top_feature(doc, e['row']) for e in moves.get('enhanced', [])}
    feats = doc['features']
    t = tally(feats)
    tm = doc['todo_measured']
    work = sum(items_of(f) for f in feats)
    top = sum(f['todo']['P0'] for f in feats)
    lines = ['## The road to a feature-complete game', '',
             '_Generated by tools/complete_game.py from docs/complete-game.json, AmiWind v%s._' % version(), '',
             headline(doc, moves), ''] + plain_lists(doc, moves) + ['', doc['intro'], '',
             '| What it is | Plays as in the original | Not complete yet | Missing | Not yet tried in play | All | '
             'Open tasks |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for a in doc['areas']:
        rows = [f for f in feats if f['area'] == a['key']]
        c = tally(rows)
        lines.append('| %s | %d | %d | %d | %d | %d | %d |' % (a['name'], c['plays'], c['partial'], c['missing'],
                                                              c['not-checked'], len(rows), sum(items_of(f) for f in rows)))
    lines.append('| **All** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** |'
                 % (t['plays'], t['partial'], t['missing'], t['not-checked'], len(feats), work))
    gaps = [f for f in feats if f['state'] != 'plays' and not items_of(f)]
    lines.append('')
    for a in doc['areas']:
        lines += area_table(doc, a, feats, st, beyond, bugs)
    lines += block_beyond(doc, moves)
    # how the road is kept: for contributors, after the tables, never above them (the maintainer, 13 December 2026)
    lines += ['### How this road is kept', '',
              'The open work is counted from the project\'s work list on %s: %d of its %d open items name the '
              'feature they move, %d of them top priority; %d more are work outside the game features (below the '
              'next versions), and %d are not placed yet. %d features that are not done have no work item yet: each '
              'is named in its table.' % (long_date(tm['date']), tm['placed'], tm['live'], top,
                                          sum(sum(v.values()) for v in tm['outside'].values()),
                                          tm['live'] - tm['placed'] - sum(sum(v.values()) for v in tm['outside'].values()),
                                          len(gaps)), '',
              'The way says what a feature follows: **original** is the game\'s own data and rules, **OpenMW** is '
              'OpenMW\'s reading of those rules (read for the rules, nothing copied), and **AmiWind** is our own way, '
              'where the Amiga needs it or it plays better.', '',
              'Every feature moves through five stages, forward one at a time and each with its evidence: missing, '
              'built (a commit and its passed gate), checked by tests (the test named), seen in play (a still or clip '
              'of it) and plays as the original (every part of it seen in play, nothing missing, no open fault). A move '
              'back is a regression and names its entry in the bug register. A feature whose move is recorded shows '
              'its stage and the version it moved in beside its state.', '',
              'The proof in play of a feature is computed from the macro library\'s checks of it (the entries whose '
              'feature it is, its sweep row and the claims on it), each with its level from the recorded tries and '
              'their reviews: 0 not seen in play, 1 seen in play by an automated run, 2 confirmed by a reviewer, 3 '
              'approved by the maintainer ([tests/macros/README.md](../tests/macros/README.md#proof-levels)). A '
              'feature\'s level is the lowest of its checks; a move to seen in play needs level 1. A feature that '
              'stands at seen in play or beyond with level 0 was moved there before the levels and is listed for '
              'review, never moved back by them.', '']
    return lines


def area_table(doc, a, feats, st, beyond, bugs, proofs=None):
    """One area's heading, its plain count line and its table, each row by name (the road's order), with its proof in
    play (row_proofs)."""
    proofs = row_proofs() if proofs is None else proofs
    rows = [f for f in feats if f['area'] == a['key']]
    c = tally(rows)
    lines = ['### ' + a['name'], '', a['about'] + ' ' + a['plays_means'], '',
             '**%d of %d play as in the original**, %d not complete yet, %d missing, %d not yet tried in play.'
             % (c['plays'], len(rows), c['partial'], c['missing'], c['not-checked']), '',
             '| What it is | Where it stands | Proof in play | Whose rules | What is missing | Open tasks |',
             '| --- | --- | --- | --- | --- | --- |']
    order = {s: n for n, s in enumerate(('plays', 'partial', 'not-checked', 'missing'))}
    for f in sorted(rows, key=lambda f: (order[f['state']], -f['todo']['P0'], -items_of(f))) \
            if a['key'] in ('systems', 'interactions') else rows:
        lines.append('| %s | %s | %s | %s | %s | %s |' % (name_cell(f, beyond), state_cell(f, st),
                                                          proof_cell(f['key'], proofs),
                                                          ', '.join(WAY_LABEL[w] for w in f['way']),
                                                          cell(f['missing']), work_cell(f, bugs)))
    lines.append('')
    lines += block_parts(doc, {f['key'] for f in rows}, st)
    return lines


def block_parts(doc, area_keys, st=None):
    """The parts of the area's features, each followed on its own (TRACKER-FEATURE-LINKING-72): a table of the part,
    the row it belongs to and what it covers, parents first. A part has no state of its own (it is rolled up from the
    work items and register entries linked to it), so a register change never makes the page stale; a part whose stage
    is recorded (docs/feature-moves.json) shows it beside its name."""
    st = st or {}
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
        stage, last = st.get(c['key'], (None, None))
        name = c['name'] + (' (%s since %s)' % (STAGE_LABEL[stage], last['version'])
                            if last and last['kind'] != 'start' else '')
        lines.append('| %s | %s | %s |' % (cell(name), cell(names.get(c['parent'], c['parent'])), cell(c['about'])))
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


def block_next(doc, moves=None):
    feats = doc['features']
    lines = ['## The next versions', '']
    for p in doc['plan']:
        lines += ['### %s: %s' % (p['version'], p['title']), '', p['text'], '']
    release = release_of('v' + version())
    moved = moved_lines(doc, empty_moves() if moves is None else moves, release)
    lines += ['### Moved in %s' % release, '',
              'The features and parts that moved a stage in %s, each with its version, read from the record of every '
              'move (docs/feature-moves.json); the release notes take their new and now playable lines from it.'
              % release, '']
    lines += (moved or ['No feature or part has moved a stage in %s yet.' % release]) + ['']
    work = block_next_work(doc, empty_moves() if moves is None else moves)
    if work:
        lines += ['### The next work, feature by feature', '',
                  'Each line is kept with its feature in the data; when the feature moves a stage, its line is '
                  'rewritten or confirmed in the same step, and a feature that plays as the original has none. The '
                  'main page shows the same lines.', ''] + work + ['']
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


def render_roadmap(doc, text=None, moves=None):
    text = ROADMAP.read_text(encoding='utf-8') if text is None else text
    bugs = register()
    moves = load_moves() if moves is None else moves
    text = replace_block(text, 'COMPLETE-GAME', block_complete(doc, bugs, moves))
    text = replace_block(text, 'NEXT-VERSIONS', block_next(doc, moves))
    text = replace_block(text, 'ROADMAP-HISTORY', block_history(doc))
    sys.path.insert(0, str(ROOT / 'tools'))
    import doc_toc
    return doc_toc.render(text)


def next_rows(doc, moves):
    """[(row key, name, text)]: the next texts in the road's order: the features area by area, those with the most
    top-priority work first, each feature's parts right after it, then the outside parts."""
    texts = {e['row']: e['text'] for e in moves.get('next', [])}
    names = names_of(doc)
    order = []
    for a in AREAS:
        rows = [f for f in doc['features'] if f['area'] == a]
        rows.sort(key=lambda f: (-f['todo']['P0'], -f['todo']['P1'], -items_of(f), f['name']))
        for f in rows:
            order.append(f['key'])
            stack = kids_of(doc, f['key'])
            while stack:
                k = stack.pop(0)
                order.append(k)
                stack = kids_of(doc, k) + stack
    order += [p['key'] for p in doc['outside']]
    return [(k, names[k], fill(texts[k], doc)) for k in order if k in texts]


def block_next_work(doc, moves, link='#'):
    rows = next_rows(doc, moves)
    if not rows:
        return []
    return ['- **%s:** %s' % (name, sentence(text)) for _, name, text in rows]


def block_readme_works(doc, moves):
    lines = [headline(doc, moves)]
    works = ['- **%s.** %s' % (w['title'].rstrip('.:'), fill(w['text'], doc)) for w in moves.get('works', [])]
    lines += [''] + works if works else []
    rows = moves.get('enhanced', [])
    if rows:
        names = names_of(doc)
        order = {f['key']: n for n, f in enumerate(doc['features'])}
        lines += ['', '**Beyond the original.** In %d features AmiWind already does more than the original game:'
                  % beyond_count(doc, moves), '']
        for e in sorted(rows, key=lambda e: order.get(top_feature(doc, e['row']), 999)):
            lines.append('- **%s:** %s (The original: %s)' % (names.get(e['row'], e['row']), sentence(e['what']),
                                                              sentence(e['compared'])[:1].lower() +
                                                              sentence(e['compared'])[1:]))
    lines += ['', 'Every system, place, script, thing you use and quest line by name, with where it stands and what is '
              'still missing: the [road to a feature-complete game](docs/ROADMAP.md#the-road-to-a-feature-complete-game).']
    return lines


def block_readme_next(doc, moves):
    return ['The next work, feature by feature, as the roadmap keeps it:', ''] + block_next_work(doc, moves)


def block_readme_version(doc):
    v = version()
    rel = release_of('v' + v)
    head = ('**The version being made is %s**, in development as the snapshot v%s' % (rel, v) if '-' in v else
            '**The newest version is v%s**' % v)
    return [head + '; what it carries and the order of the rest are the [next versions](docs/ROADMAP.md#the-next-versions) '
            'of the roadmap, which is also the order of record; no dates are promised. Every system with its state: '
            '[game features](docs/GAME_FEATURES.md). Known problems: [the bug tracker](docs/BUGS.md).']


def render_readme(doc, text=None, moves=None):
    """The main page with its three generated blocks: what already works, the next work and the version being made."""
    text = README.read_text(encoding='utf-8') if text is None else text
    moves = load_moves() if moves is None else moves
    text = replace_block(text, 'README-WORKS', block_readme_works(doc, moves))
    text = replace_block(text, 'README-NEXT', block_readme_next(doc, moves))
    return replace_block(text, 'README-VERSION', block_readme_version(doc))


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

def redrawn(doc, bugs):
    """The rows by key, each one the trackers give drawn again from them (BUGS: the register by id) with its work counts,
    its way and its name of our own kept; the measure's first step, and a move's (ROADMAP-MOVE-MEASURE-LOOP-73)."""
    derived = tracker_records(bugs, doc)
    by_key = {f['key']: f for f in doc['features']}
    for k, want in derived.items():
        old = by_key.get(k)
        rec = dict(key=k, **want, todo=old['todo'] if old else zero())
        if old:                                 # curated: the way and a name of our own are kept
            rec['way'] = old['way']
            rec['name'] = old['name']
        by_key[k] = rec
    return by_key


def in_order(doc, by_key):
    """BY_KEY's rows in the order of the areas, and within one in DOC's order (a new row last)."""
    order = {a: n for n, a in enumerate(AREAS)}
    keep = [f['key'] for f in doc['features']]
    return sorted(by_key.values(), key=lambda f: (order[f['area']], keep.index(f['key'])
                                                  if f['key'] in keep else len(keep)))


def cmd_measure(args):
    doc = load()
    by_key = redrawn(doc, register())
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
    doc['features'] = in_order(doc, by_key)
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
    moves = load_moves()
    started = ensure_start(doc, moves)
    bugs = register()
    moved, bad = auto_moves(doc, moves, bugs) if moves['moves'] else (0, [])
    bad += problems(doc, bugs, moves=moves)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    if started or moved:
        save_moves(moves)
    print('complete game: %d features measured%s%s%s' % (
        len(doc['features']), ', work items counted' if args.todo else '',
        ', %d start records written' % started if started else '',
        ', %d counted rows moved (complete_game.py moves --version %s)' % (moved, next_version()) if moved else ''))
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
    moves = load_moves()
    st = stages(doc, moves)
    for rec in new:                         # a replaced record keeps its stage: its state is changed by move only
        old = st.get(rec.get('key'), (None, None))
        if old[1] is not None and isinstance(rec.get('state'), str) and not state_fits_stage(rec['state'], old[0]):
            print('complete game: %s stands at %s: its state is changed by complete_game.py move, not by add'
                  % (rec['key'], old[0]))
            return 1
    started = ensure_start(doc, moves)
    bad = problems(doc, moves=moves)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    save(doc)
    if started:
        save_moves(moves)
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
        if k == 'state':
            print('complete game: a state is changed by complete_game.py move (its stage, with its evidence), never '
                  'by set')
            return 2
        if not eq or k not in ('name', 'way', 'evidence', 'missing', 'bugs'):
            print('complete game: FIELD=VALUE with a field of name, way, evidence, missing, bugs')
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


# ---------------------------------------------------------------- the stages: the commands -----------------------------

def gf_state_for(stage):
    """The game parity tracker's state of a row at STAGE."""
    return {'plays': 'done', 'missing': 'missing'}.get(stage, 'partial')


def linked_open(doc, bugs, row):
    """The open register entries linked to ROW or to a part below it (by their typed feature field)."""
    out = []
    for i, b in sorted(bugs.items()):
        k, seen = b.get('feature'), set()
        if b.get('state') not in OPEN_BUG or not k:
            continue
        while k is not None and k not in seen:
            if k == row:
                out.append(i)
                break
            seen.add(k)
            k = next((c['parent'] for c in children(doc) if c['key'] == k), None)
    return out


def auto_moves(doc, moves, bugs):
    """The moves of the rows a tracker computes (the lands' spaces, the scripts), recorded by the measure itself when the
    computed state crosses the line of plays: back to seen in play, a regression naming the open register entry that
    holds the row back (the first linked to it or a part of it), and forward again from seen to plays once its tracker
    counts it complete with no open entry. The texts that cite such a row are carried along with it (its works lines
    take its new stage, its next text is dropped at plays): their numbers are the tracker's own counts, filled in when
    the page is drawn, so the move changes no word of them. Returns (records written, the reasons a row cannot move by
    itself): a row that falls back with no open entry naming it needs its fault filed; a row that reaches plays below
    seen needs its tested and seen moves with their evidence."""
    st = stages(doc, moves)
    n, bad = 0, []
    for f in doc['features']:
        k = f['key']
        stage, last = st[k]
        if f['source']['tracker'] not in COMPUTED or last is None or state_fits_stage(f['state'], stage):
            continue
        base = {'row': k, 'version': next_version(), 'at': utc_now(), 'by': 'build-check'}
        held = linked_open(doc, bugs, k)
        if stage == 'plays':
            if not held:
                bad.append('%s: its tracker now reads %s while it played as the original, and no open register entry '
                           'names it: file the fault with its feature field %s (track.py new), then measure again'
                           % (k, f['state'], k))
                continue
            moves['moves'].append(dict(base, **{'from': 'plays', 'to': 'seen', 'kind': 'regression',
                                                'evidence': {'entry': held[0]},
                                                'why': 'An open fault found in play holds it back.'}))
        elif f['state'] == 'plays' and stage == 'seen' and not held:
            parts = {c: st[c][0] for c in parts_below(doc, k)}
            low = sorted(c for c, s in parts.items() if s not in ('seen', 'plays'))
            if low:
                bad.append('%s: its tracker counts it complete, but its part%s %s %s not seen in play'
                           % (k, '' if len(low) == 1 else 's', ', '.join(low), 'is' if len(low) == 1 else 'are'))
                continue
            moves['moves'].append(dict(base, **{'from': 'seen', 'to': 'plays', 'kind': 'forward',
                                                'evidence': {'parts': parts} if parts else {},
                                                'why': 'Its tracker counts it complete, with no open fault.'}))
        else:
            continue                    # the check names what is needed (a move with its evidence)
        rebind_texts(moves, k, moves['moves'][-1]['to'], hold=True)
        n += 1
    return n, bad


def plan_move(doc, moves, bugs, row, to, ev, why, start=None, root=ROOT, proofs=None):
    """The move records that take ROW to the stage TO, or (None, the reasons it is refused). EV: the evidence given
    (commit, gate, test, gallery, entry); START: the stage a part with no move recorded starts from; PROOFS: the rows'
    proofs in play (row_proofs of ROOT when None): a move that passes seen in play needs level 1 or more."""
    feats = {f['key'] for f in doc['features']}
    kids = {c['key'] for c in children(doc)}
    if row not in feats and row not in kids:
        return None, ['%s is no feature and no part of the road (an outside part has no stage; complete_game.py areas)'
                      % row]
    cur, last = stages(doc, moves)[row]
    if cur is None or start:
        if last is not None or (row in feats and start and start != cur):
            return None, ['--from is only for the first move of a part (%s stands at %s)' % (row, cur)]
        if not start:
            return None, ['%s is a part with no stage recorded yet: name the stage it stands at now with --from' % row]
        parent = next((c['parent'] for c in children(doc) if c['key'] == row), None)
        pst = stages(doc, moves).get(parent, (None, None))[0]
        if pst is None or MOVE_STAGES.index(start) > MOVE_STAGES.index(pst):
            return None, ['a part\'s record begins at most at the stage of its parent %s (%s); a stage above it is '
                          'reached by moves with their evidence' % (parent, pst or 'no stage recorded')]
        if to == start:                 # a part's record begins where it stands (a feature's begins with the road)
            return [{'row': row, 'from': start, 'to': start, 'kind': 'start', 'version': next_version(),
                     'at': utc_now(), 'by': ev['by'], 'evidence': {}, 'why': why}], []
        cur = start
    if to == cur:
        return None, ['%s is at %s already' % (row, to)]
    i, j = MOVE_STAGES.index(cur), MOVE_STAGES.index(to)
    base = {'row': row, 'version': next_version(), 'commit': ev['commit'], 'at': utc_now(), 'by': ev['by'],
            'why': why}
    if ev.get('gate'):
        base['gate'] = ev['gate']
    if j < i:
        entry = ev.get('entry')
        bad = []
        if not entry:
            bad.append('a move back is a regression: it names its register entry (--entry ID)')
        elif entry not in bugs:
            bad.append('--entry %s is not in docs/bugs/bugs.json' % entry)
        elif bugs[entry].get('state') not in OPEN_BUG:
            bad.append('--entry %s is not open' % entry)
        elif entry not in linked_open(doc, bugs, row):
            bad.append('--entry %s is not linked to %s or a part of it (its feature field names %s)'
                       % (entry, row, bugs[entry].get('feature')))
        if bad:
            return None, bad
        return [dict(base, **{'from': cur, 'to': to, 'kind': 'regression', 'evidence': {'entry': entry}})], []
    recs, bad = [], []
    for k in range(i + 1, j + 1):
        stage = MOVE_STAGES[k]
        e = {}
        if stage == 'built':
            if not (ev.get('commit') and ev.get('gate')):
                bad.append('to built: %s' % STAGE_EVIDENCE['built'])
            e = {'commit': ev['commit'], 'gate': ev.get('gate') or 0}
        elif stage == 'tested':
            if not ev.get('test') or not (root / ev['test']).is_file():
                bad.append('to tested: %s, a file of the tree (%s)' % (STAGE_EVIDENCE['tested'],
                                                                       ev.get('test') or 'none named'))
            e = {'test': ev.get('test') or ''}
        elif stage == 'seen':
            if not ev.get('gallery'):
                bad.append('to seen: %s' % STAGE_EVIDENCE['seen'])
            bad += proof_refusals(row, row_proofs(root) if proofs is None else proofs)
            e = {'gallery': ev.get('gallery') or ''}
        elif stage == 'plays':
            st = stages(doc, moves)
            parts = {c: st[c][0] for c in parts_below(doc, row)}
            low = sorted(c for c, s in parts.items() if s not in ('seen', 'plays'))
            if low:
                bad.append('to plays: every part of the row is seen in play first; not yet: %s' % ', '.join(low))
            still = linked_open(doc, bugs, row)
            if still:
                bad.append('to plays: no open register entry may be linked to it; open: %s' % ', '.join(still[:8]))
            e = {'parts': {c: s for c, s in parts.items() if s}} if parts else {}
        recs.append(dict(base, **{'from': MOVE_STAGES[k - 1], 'to': stage, 'kind': 'forward', 'evidence': e}))
    return (None, bad) if bad else (recs, [])


def apply_move(doc, moves, gf, row, to, missing=None):
    """Write the state of ROW for its new stage TO into DOC (and the game parity tracker's GF): a game parity row takes
    its state there, a census or quest row here, and a row its tracker computes keeps its state, which must fit.
    MISSING, when given, replaces the row's what-is-missing text. The reasons it cannot, or []."""
    f = next((x for x in doc['features'] if x['key'] == row), None)
    if f is None:                       # a part: no state of its own
        return []
    tracker = f['source']['tracker']
    if tracker in COMPUTED:
        want = tracker_records(None, doc, gf).get(row)     # what its tracker computes now (the measure's own fields)
        if want:
            f.update({k: want[k] for k in ('state', 'measured', 'bugs', 'missing', 'evidence')})
        if not state_fits_stage(f['state'], to):
            return ['%s: its tracker computes the state %s, which does not fit the stage %s' % (row, f['state'], to)]
        if missing is not None:
            return ['%s: its tracker writes what is missing; --missing is for the other rows' % row]
        return []
    if tracker == 'game-features':
        g = next(x for x in gf['features'] if x['id'] == f['source']['ref'])
        g['state'] = gf_state_for(to)
        if missing is not None:
            g['missing'] = missing
        if g['state'] == 'done' and g.get('missing'):
            return ['%s: a row that plays as the original has nothing missing: clear its text in the same move '
                    '(--missing "")' % row]
        if g['state'] != 'done' and not g.get('missing'):
            return ['%s: a row that does not play as the original says what is missing (--missing TEXT)' % row]
        want = tracker_records(None, doc, gf)[row]
        for field in ('state', 'missing', 'evidence'):
            f[field] = want[field]
        return []
    f['state'] = state_for(f, to)
    if missing is not None:
        f['missing'] = missing
    return []


def rebind_texts(moves, row, to, next_text=None, hold=False):
    """The texts that speak for ROW after its move to TO: its next text dropped at plays, replaced with NEXT_TEXT, or
    confirmed with HOLD; the works lines that name it confirmed with HOLD. The reasons the move needs a word on its
    texts, or []."""
    bad = []
    nxt = [e for e in moves.get('next', []) if e['row'] == row]
    if to == 'plays':
        moves['next'] = [e for e in moves.get('next', []) if e['row'] != row]
    elif next_text is not None:
        moves['next'] = [e for e in moves.get('next', []) if e['row'] != row] + [
            {'row': row, 'text': next_text, 'stage': to, 'version': next_version(), 'at': utc_now()}]
    elif nxt and hold:
        nxt[0].update(stage=to, version=next_version(), at=utc_now())
    elif nxt:
        bad.append('the next work of %s was written at the stage %s: give the new one (--next TEXT) or say it still '
                   'holds (--texts-hold)' % (row, nxt[0]['stage']))
    for w in moves.get('works', []):
        if row in w['rows']:
            if hold:
                w['rows'][row] = to
                w.update(version=next_version(), at=utc_now())
            else:
                bad.append('the main page\'s works line %s speaks for %s: say it still holds (--texts-hold), or rewrite '
                           'it after the move (complete_game.py text works %s --text ...)' % (w['key'], row, w['key']))
    return bad


def write_all(doc, moves, gf, what):
    """Check everything together and write the three data files and the pages, or nothing."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import game_features
    bad = ['game features: ' + b for b in game_features.problems(gf, set(register()))]
    bad += problems(doc, moves=moves, gf=gf)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        print('complete game: nothing written')
        return 1
    save(doc)
    save_moves(moves)
    game_features.save(gf, GAME_FEATURES)
    print('complete game: ' + what)
    return render_pages(doc, moves)


def render_pages(doc, moves=None):
    """Write every page drawn from the feature data: the roadmap's blocks, the history page's reconcile marks, the
    main page's blocks and the game parity tracker's page."""
    moves = load_moves() if moves is None else moves
    ROADMAP.write_text(render_roadmap(doc, moves=moves), encoding='utf-8', newline='\n')
    if HISTORY.is_file():
        HISTORY.write_text(render_history(doc), encoding='utf-8', newline='\n')
    if README.is_file() and BEGIN % 'README-WORKS' in README.read_text(encoding='utf-8'):
        README.write_text(render_readme(doc, moves=moves), encoding='utf-8', newline='\n')
    sys.path.insert(0, str(ROOT / 'tools'))
    import game_features
    game_features.OUT.write_text(game_features.render(game_features.load()), encoding='utf-8', newline='\n')
    print('complete game: wrote docs/ROADMAP.md, the history page, the main page\'s blocks and docs/GAME_FEATURES.md')
    return 0


def evidence_args(args):
    return {'commit': args.commit, 'gate': args.gate, 'test': args.test, 'gallery': args.gallery,
            'entry': getattr(args, 'entry', None), 'by': args.by}


def remeasured(doc, moves, bugs):
    """DOC's rows drawn again from the trackers and the counted rows' own moves recorded, as the measure does, in memory
    (ROADMAP-MOVE-MEASURE-LOOP-73: a fault filed on a game parity row that plays, with other entries filed beside it,
    left measure refusing until that row moved back, and move refusing until the other rows were measured; each waited
    for the other). The reasons a counted row cannot move by itself, or []."""
    doc['features'] = in_order(doc, redrawn(doc, bugs))
    ensure_start(doc, moves)
    return auto_moves(doc, moves, bugs)[1] if moves['moves'] else []


def cmd_move(args):
    doc, moves, bugs = load(), load_moves(), register()
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8'))
    bad = remeasured(doc, moves, bugs)
    if bad:
        print('\n'.join('complete game: refused: ' + b for b in bad))
        return 1
    recs, bad = plan_move(doc, moves, bugs, args.row, args.to, evidence_args(args), args.why, start=args.start)
    if not bad:
        moves['moves'] += recs
        bad = apply_move(doc, moves, gf, args.row, args.to, args.missing)
    if not bad:
        bad = rebind_texts(moves, args.row, args.to, args.next, args.texts_hold)
    if bad:
        print('\n'.join('complete game: refused: ' + b for b in bad))
        return 1
    return write_all(doc, moves, gf, '%s moved to %s (%s)' % (
        args.row, args.to, ', '.join('%s to %s' % (r['from'], r['to']) for r in recs)))


def cmd_enhance(args):
    doc, moves = load(), load_moves()
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8'))
    ev = {k: v for k, v in (('commit', args.commit), ('gate', args.gate), ('test', args.test),
                            ('gallery', args.gallery)) if v}
    rec = {'row': args.row, 'what': args.what, 'compared': args.compared, 'evidence': ev, 'since': args.since,
           'version': next_version(), 'at': utc_now(), 'by': args.by}
    if args.page:
        rec['page'] = args.page
    moves.setdefault('enhanced', []).append(rec)
    return write_all(doc, moves, gf, '%s: beyond the original recorded' % args.row)


def cmd_text(args):
    doc, moves = load(), load_moves()
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8'))
    st = stages(doc, moves)
    now = {'version': next_version(), 'at': utc_now()}
    if args.kind == 'next':
        rest = [e for e in moves.get('next', []) if e['row'] != args.key]
        old = [e for e in moves.get('next', []) if e['row'] == args.key]
        if args.drop:
            moves['next'] = rest
        elif args.holds:
            if not old:
                print('complete game: %s has no next text' % args.key)
                return 1
            old[0].update(stage=st.get(args.key, (None, None))[0], **now)
        elif args.text:
            moves['next'] = rest + [dict({'row': args.key, 'text': args.text,
                                          'stage': st.get(args.key, (None, None))[0]}, **now)]
        else:
            print('complete game: text next KEY takes --text, --holds or --drop')
            return 2
    else:
        rest = [e for e in moves.get('works', []) if e['key'] != args.key]
        old = [e for e in moves.get('works', []) if e['key'] == args.key]
        if args.drop:
            moves['works'] = rest
        elif args.holds or args.text:
            rows = [r.strip() for r in args.rows.split(',') if r.strip()] if args.rows else \
                (list(old[0]['rows']) if old else [])
            if not rows or not (old or (args.title and args.text)):
                print('complete game: a new works line takes --title, --text and --rows')
                return 2
            rec = dict(old[0]) if old else {'key': args.key}
            rec.update(title=args.title or rec.get('title'), text=args.text or rec.get('text'),
                       rows={r: st.get(r, (None, None))[0] for r in rows}, **now)
            at = next((n for n, e in enumerate(moves.get('works', [])) if e['key'] == args.key), None)
            works = moves.setdefault('works', [])
            if at is None:
                works.append(rec)
            else:
                works[at] = rec
        else:
            print('complete game: text works KEY takes --title/--text/--rows, --holds or --drop')
            return 2
    return write_all(doc, moves, gf, '%s text %s written' % (args.kind, args.key))


def cmd_begin(args):
    """Write the moves record for the first time: a start record for every feature, its stage read from its state."""
    if MOVES.is_file():
        print('complete game: docs/feature-moves.json exists already')
        return 1
    doc, moves = load(), empty_moves()
    gf = json.loads(GAME_FEATURES.read_text(encoding='utf-8'))
    n = ensure_start(doc, moves, force=True)
    # the parity tracker's typed link lists are taken out: the links are the trackers' own from here on (every typed
    # id that was live had its link in its own tracker when this ran)
    typed = sum(len(g.get('todo') or []) + len(g.get('bugs') or []) for g in gf['features'])
    for g in gf['features']:
        g['todo'], g['bugs'] = [], []
    derived = tracker_records(None, doc, gf)
    for f in doc['features']:
        if f['source']['tracker'] == 'game-features':
            f['bugs'] = derived[f['key']]['bugs']
    return write_all(doc, moves, gf, 'the moves record begun: %d start records; %d typed link ids taken out of the '
                                     'game parity tracker' % (n, typed))


def cmd_moves(args):
    doc, moves = load(), load_moves()
    lines = notes_lines(doc, moves, args.version)
    if not lines:
        print('complete game: no feature moved in %s' % args.version)
        return 0
    for head in ('New', 'Now playable', 'Regressed', 'Moved'):
        got = [t for h, _, t in lines if h == head]
        if got:
            print('*%s*\n' % head + '\n'.join('- ' + t for t in got) + '\n')
    return 0


def cmd_sync(args):
    """After the register changed: draw the tracker rows again (measure, keeping the work counts) and write the pages."""
    if cmd_measure(argparse.Namespace(todo=[], data_files=None, date=None)):
        print('complete game: the feature pages are not synced; the check refuses them until this is resolved')
        return 1
    return render_pages(load())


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
    mv = sub.add_parser('move')
    mv.add_argument('row')
    mv.add_argument('--to', required=True, choices=MOVE_STAGES)
    mv.add_argument('--from', dest='start', choices=MOVE_STAGES)
    mv.add_argument('--why', required=True)
    mv.add_argument('--entry')
    mv.add_argument('--missing')
    mv.add_argument('--next')
    mv.add_argument('--texts-hold', action='store_true')
    en = sub.add_parser('enhance')
    en.add_argument('row')
    en.add_argument('--what', required=True)
    en.add_argument('--compared', required=True)
    en.add_argument('--since', required=True)
    en.add_argument('--page')
    for q in (mv, en):
        q.add_argument('--commit', required=q is mv)
        q.add_argument('--gate', type=int)
        q.add_argument('--test')
        q.add_argument('--gallery')
        q.add_argument('--by', default='developer', choices=ROLES)
    tx = sub.add_parser('text')
    tx.add_argument('kind', choices=('next', 'works'))
    tx.add_argument('key')
    tx.add_argument('--text')
    tx.add_argument('--title')
    tx.add_argument('--rows')
    tx.add_argument('--holds', action='store_true')
    tx.add_argument('--drop', action='store_true')
    mo = sub.add_parser('moves')
    mo.add_argument('--version', required=True)
    for name in ('check', 'render', 'areas', 'tree', 'sync', 'begin'):
        sub.add_parser(name)
    args = p.parse_args(argv)
    if args.cmd is None:
        print(__doc__)
        return 2
    commands = {'measure': cmd_measure, 'add': cmd_add, 'set': cmd_set, 'plan': cmd_plan, 'meta': cmd_meta,
                'move': cmd_move, 'enhance': cmd_enhance, 'text': cmd_text, 'moves': cmd_moves, 'sync': cmd_sync,
                'begin': cmd_begin}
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
        return render_pages(doc)
    bad = page_problems(doc)
    if bad:
        print('\n'.join('complete game: ' + b for b in bad))
        return 1
    warned = proof_warnings(doc, load_moves())
    print('\n'.join('complete game: warning: ' + w for w in warned))
    if warned:
        print('complete game: %d row%s at seen in play or beyond with no proof level yet (seen by an older move; '
              'listed for review, not moved back)' % (len(warned), '' if len(warned) == 1 else 's'))
    t = tally(doc['features'])
    print('complete game ok: %d features, %d play as the original, %d partial, %d missing, %d not checked in play; '
          '%d old boxes reconciled' % (len(doc['features']), t['plays'], t['partial'], t['missing'], t['not-checked'],
                                       len(doc['reconcile'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
