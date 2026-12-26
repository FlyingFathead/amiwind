"""The main quest's chain, rung by rung (MSQ-RUNG-MAP-PAGE-75).

The chain of the main quest's automated playthrough is a list of rungs: each rung is one entry of the macro library
(tests/macros/quests/main) that starts from the save the rung before it kept and keeps a save for the next. The rung's
number is kept once, in tests/macros/main-chain.json; everything else a page shows of a rung is read from the entry's
own header, the quest ladder, the tries ledger, the register and the files themselves. tools/macro_library.py renders
the section "The chain, rung by rung" of docs/macros/quest-main.md from here, tools/complete_game.py links it from the
roadmap, and tests/test_main_chain.py holds the chain closed and every link of the page alive.

A rung whose save another entry keeps (keeps_in) may name a BRIDGE, {entry, why}: the entry that plays on, in one
session, from where the rung's own entry ends (a save that entry keeps) to the save the next rung starts from, so the
whole main quest plays in one session (tools/macro_library.py chain_steps, the game's dbg scripts chain).

A rung may name its RESUMES, [{entry, why}] (WALK-WEDGED-BALMORA-CAIUS-77): the entries that play the rung again from a
stop on its way, so a run that failed after the stop starts there, never from the rung's start. A resume starts from a
named save file the rung's own entry keeps (start: save file NAME from the rung's entry; the rung writes it by `call
mechanics/saves/console_named_save NAME`, once), and its own lines end with the rung's own lines from that call on,
word for word (comments and empty lines left out): the lines before them are its start, the handlers, the events and
the healing the rung set before the stop. A resume is no rung: it plays no part of the one-session chain.

A rung is the main quest's chain's unit: one entry, one leg of the way from the census office to the end. The quest
ladder's own steps of evidence inside one entry (tools/quest_ladder.py EVIDENCE_STEPS, 0 to 9) are called evidence
steps, never rungs.

THE HAND-OVER (MSQ-HANDOVER-KEEPS-UNKEPT-76, handover): what a rung's start reads of the save it loads (the map, a
journal, an item, a death or a life, the health, the bounty, a global), the rung before reads at its keep, after the
save's load, at least as strictly, and so does each variant of the rung before that writes that save. So a save that
would stop the next rung at its start stops the rung that keeps it, in the stage that wrote it.

  python3 tools/main_chain.py check      the refusals of the chain and of its hand-overs, one a line; exit 1 when there
                                         are any
  python3 tools/main_chain.py list       the rung table as text
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAIN = 'tests/macros/main-chain.json'
SCHEMA = 'main-chain 1'
GROUP = 'quests/main/'
TEST_FOLDER = 'tests'
HEADING = 'The chain, rung by rung'
ANCHOR = 'the-chain-rung-by-rung'          # the heading's anchor (GitHub's form)
PAGE = 'docs/macros/quest-main.md'
LEG_ENTRY = re.compile(r'_leg$')


def _ml():
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import macro_library
    return macro_library


def load(root=ROOT):
    """The chain list: its JSON, {'_error': why} when it does not read, None when the library has none."""
    p = Path(root) / CHAIN
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError) as err:
        return {'_error': str(err)}


def anchor(n):
    return 'rung-%d' % n


def real(lib, name):
    """The library entry NAME when it reads without errors, else None."""
    e = lib.get(name)
    return e if e and e['header'] and not e['errors'] else None


def start_of(e):
    st = e['header'].get('start') or {}
    return st


def saves_of(e):
    return list(e['header'].get('saves') or []) if e else []


def resolve(lib, data):
    """Each rung with what is read of its entry: [{rung, entry, e, planned (bool), start {kind, save, from, file, map},
    keeps [saves], keeps_entry, variants [{entry, why, e}], covers}]."""
    out = []
    for r in data['rungs']:
        e = real(lib, r['entry'])
        keeper = real(lib, r.get('keeps_in') or r['entry'])
        b = r.get('bridge')
        item = {'rung': r['rung'], 'entry': r['entry'], 'e': e, 'planned': e is None, 'keeps_in': r.get('keeps_in'),
                'keeps_e': keeper, 'plan': r.get('planned'),
                'variants': [dict(v, e=real(lib, v['entry'])) for v in r.get('variants', ())],
                'resumes': [dict(v, e=real(lib, v['entry'])) for v in r.get('resumes', ())],
                'bridge': dict(b, e=real(lib, b['entry'])) if isinstance(b, dict) and b.get('entry') else None}
        if e:
            item['start'] = dict(start_of(e))
            item['keeps'] = saves_of(keeper)
        else:
            p = r.get('planned') or {}
            item['start'] = {'kind': 'save', 'save': p.get('start'), 'from': None, 'file': True}
            item['keeps'] = [p['keeps']] if p.get('keeps') else []
        out.append(item)
    return out


def library_entries(lib):
    """The names of the quests/main entries that start from a save or keep one (the chain's candidates)."""
    out = []
    for e in lib.entries.values():
        if not e['name'].startswith(GROUP) or not e['header'] or e['errors'] or _short(e['name']).startswith('seg_'):
            continue    # a segment (seg_*) is a part a rung calls, never a rung
        if saves_of(e) or start_of(e).get('kind') == 'save':
            out.append(e['name'])
    return sorted(out)


def placed(data):
    """Every entry name the list places: a rung's entry, its keeper, its variants, its resumes, its bridge, a side entry,
    an aside entry."""
    names = []
    for r in data['rungs']:
        names += [r['entry']] + [v['entry'] for v in r.get('variants', ())] + [v['entry'] for v in r.get('resumes', ())]
        if isinstance(r.get('bridge'), dict) and r['bridge'].get('entry'):
            names.append(r['bridge']['entry'])
    names += [s['entry'] for s in data.get('side', ())] + [s['entry'] for s in data.get('aside', ())]
    return names


def problems(lib, data=None):
    """The refusals of the chain list against the library, one a line: its shape, the numbers 0 to N in order, every
    entry once, every start save the save the rung before kept (and from the entry that keeps it), every planned rung's
    notes true of the entry once it exists, and every entry of the group that starts from a save or keeps one placed
    (a rung, a variant, a side branch or an aside) so that a new rung is a change of the list."""
    data = load(lib.root) if data is None else data
    if data is None:
        return ['%s is missing: the main quest\'s chain of rungs' % CHAIN]
    if '_error' in data:
        return ['%s does not read as JSON: %s' % (CHAIN, data['_error'])]
    errs = []
    if data.get('schema') != SCHEMA:
        errs.append('%s: schema is "%s"' % (CHAIN, SCHEMA))
    extra = sorted(set(data) - {'schema', 'about', 'quest', 'rungs', 'side', 'aside', 'notes'})
    if extra:
        errs.append('%s: keys %s are not the list\'s' % (CHAIN, ', '.join(extra)))
    if not isinstance(data.get('rungs'), list) or not data['rungs']:
        return errs + ['%s: rungs is a list of the rungs' % CHAIN]
    rkeys = {'rung', 'entry', 'keeps_in', 'variants', 'planned', 'bridge', 'resumes'}
    for i, r in enumerate(data['rungs']):
        at = '%s rung %s' % (CHAIN, r.get('rung', i) if isinstance(r, dict) else i)
        if not isinstance(r, dict) or not isinstance(r.get('rung'), int) or not isinstance(r.get('entry'), str):
            errs.append('%s: a rung is {rung: a number, entry: the entry\'s name, ...}' % at)
            continue
        if set(r) - rkeys:
            errs.append('%s: keys %s are not a rung\'s' % (at, ', '.join(sorted(set(r) - rkeys))))
        if r['rung'] != i:
            errs.append('%s: the rungs are numbered 0 to N in order; this is the place of rung %d' % (at, i))
        if not r['entry'].startswith(GROUP):
            errs.append('%s: %s is no entry of %s' % (at, r['entry'], GROUP))
        for v in r.get('variants', ()):
            if not isinstance(v, dict) or set(v) != {'entry', 'why'} or not v['why']:
                errs.append('%s: a variant is {entry, why}' % at)
        for v in r.get('resumes', ()):
            if not isinstance(v, dict) or set(v) != {'entry', 'why'} or not v['why'] \
                    or not isinstance(v['entry'], str) or not v['entry'].startswith(GROUP):
                errs.append('%s: a resume is {entry (an entry of %s), why}' % (at, GROUP))
        if r.get('keeps_in') and r['keeps_in'] not in [v.get('entry') for v in r.get('variants', ()) if isinstance(v, dict)]:
            errs.append('%s: keeps_in %s is one of the rung\'s variants' % (at, r['keeps_in']))
        b = r.get('bridge')
        if b is not None and (not isinstance(b, dict) or set(b) != {'entry', 'why'} or not b['why']
                              or not isinstance(b['entry'], str) or not b['entry'].startswith(GROUP)):
            errs.append('%s: a bridge is {entry (an entry of %s), why}' % (at, GROUP))
        p = r.get('planned')
        if p is not None and (not isinstance(p, dict) or set(p) != {'start', 'keeps', 'covers'}
                              or not all(isinstance(x, str) and x for x in p.values())):
            errs.append('%s: planned is {start, keeps, covers}, each a word' % at)
    if errs:
        return errs
    names = placed(data)
    for n in sorted({x for x in names if names.count(x) > 1}):
        errs.append('%s: the entry %s is placed twice' % (CHAIN, n))
    for s in data.get('side', ()):
        if set(s) != {'entry', 'after', 'why'} or not isinstance(s['after'], int) or not s['why']:
            errs.append('%s: a side entry is {entry, after (a rung), why}' % CHAIN)
    for s in data.get('aside', ()):
        if set(s) != {'entry', 'why'} or not s['why']:
            errs.append('%s: an aside entry is {entry, why}' % CHAIN)
    for n in sorted(set(names)):
        planned = any(r['entry'] == n and r.get('planned') for r in data['rungs'])
        if not real(lib, n) and not planned:
            errs.append('%s: %s is no entry of the library (a rung not written yet says "planned")' % (CHAIN, n))
    if errs:
        return errs
    rungs = resolve(lib, data)
    # A BRIDGE (the main quest in one session, macro_library.chain_steps): the part one session plays on from where the
    # rung's own entry ends to the save the next rung starts from, when another entry keeps the rung's save
    for i, cur in enumerate(rungs):
        b = cur['bridge']
        if not b or not b['e'] or not cur['e']:
            continue
        bs, own = start_of(b['e']), saves_of(cur['e'])
        if bs.get('kind') != 'save' or bs.get('save') not in own or (bs.get('from') and bs['from'] != cur['entry']):
            errs.append('rung %d: the bridge %s starts from %s, and the rung\'s own entry %s keeps %s: a bridge plays on '
                        'from where the rung\'s entry ends' % (cur['rung'], b['entry'], bs.get('save') or 'no save',
                                                                cur['entry'], ', '.join(own) or 'no save'))
        nxt = rungs[i + 1] if i + 1 < len(rungs) else None
        if nxt and nxt['start'].get('save') not in saves_of(b['e']):
            errs.append('rung %d: the bridge %s keeps %s, and rung %d starts from %s: a bridge ends where the next rung '
                        'starts' % (cur['rung'], b['entry'], ', '.join(saves_of(b['e'])) or 'no save', nxt['rung'],
                                    nxt['start'].get('save')))
    for cur in rungs:
        errs += resume_problems(lib, cur)
    for prev, cur in zip(rungs, rungs[1:]):
        n, st = cur['rung'], cur['start']
        if st.get('kind') != 'save':
            errs.append('rung %d (%s) starts from %s, not from a save: the chain\'s rungs start from the save the rung '
                        'before kept' % (n, cur['entry'], st.get('kind') or 'nothing'))
            continue
        if st.get('save') not in prev['keeps']:
            errs.append('rung %d (%s) starts from the save %s, and rung %d keeps %s: the chain is open between them'
                        % (n, cur['entry'], st.get('save'), prev['rung'], ', '.join(prev['keeps']) or 'no save'))
        keepers = {prev['keeps_in'] or prev['entry']}
        if st.get('from') and st['from'] not in keepers | {v['entry'] for v in prev['variants']}:
            errs.append('rung %d (%s) starts from %s\'s run, and the entry that keeps rung %d\'s save is %s'
                        % (n, cur['entry'], st['from'], prev['rung'], sorted(keepers)[0]))
    for cur in rungs:
        for v in cur['variants']:
            if not v['e']:
                continue
            vs, es = start_of(v['e']), cur['start']
            if v['e']['header'].get('saves') and cur['keeps'] and not set(saves_of(v['e'])) & set(cur['keeps']) \
                    and (cur['keeps_in'] != v['entry']):
                errs.append('rung %d: the variant %s keeps %s, not the rung\'s %s' % (
                    cur['rung'], v['entry'], ', '.join(saves_of(v['e'])), ', '.join(cur['keeps'])))
            if vs.get('kind') == 'save' and es.get('kind') == 'save' and vs.get('save') != es.get('save'):
                errs.append('rung %d: the variant %s starts from %s, the rung from %s' % (
                    cur['rung'], v['entry'], vs.get('save'), es.get('save')))
        if cur['e'] and cur['plan']:
            p = cur['plan']
            if p['start'] != cur['start'].get('save') or [p['keeps']] != cur['keeps']:
                errs.append('rung %d: the plan said %s to %s, the entry says %s to %s: take the plan out of %s now '
                            'that the entry is written' % (cur['rung'], p['start'], p['keeps'], cur['start'].get('save'),
                                                          ', '.join(cur['keeps']), CHAIN))
    by_rung = {r['rung']: r for r in rungs}
    kept_all = {s for r in rungs for s in r['keeps']}
    for s in data.get('side', ()):
        r = by_rung.get(s['after'])
        e = real(lib, s['entry'])
        if not r:
            errs.append('%s: the side entry %s comes after rung %s, which is no rung' % (CHAIN, s['entry'], s['after']))
        elif e and start_of(e).get('save') not in r['keeps']:
            errs.append('%s: the side entry %s starts from %s, not from a save rung %d keeps' % (
                CHAIN, s['entry'], start_of(e).get('save'), r['rung']))
    # a fork without its branch note: an entry that starts from a kept save and is no rung, variant or side entry
    for name in library_entries(lib):
        if name not in names:
            errs.append('%s is in the library and starts from a save or keeps one, and %s places it nowhere: a rung '
                        '(rung, entry), a variant of one, a side entry (after which rung) or an aside (why)'
                        % (name, CHAIN))
    return errs


# ---- a rung's resumes: played again from a stop on its way (WALK-WEDGED-BALMORA-CAIUS-77) ----

NAMED_SAVE_CALL = 'call mechanics/saves/console_named_save '


def own_lines(e, text=None):
    """The lines of the entry E's own file as the executor reads them, comments and empty lines left out, each with its
    words joined by one space (TEXT stands in for the file)."""
    text = Path(e['abs']).read_text(encoding='utf-8') if text is None else text
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith('#'):
            out.append(' '.join(line.split()))
    return out


def resume_problems(lib, cur, texts=None):
    """The refusals of the rung CUR's resumes, one a line: each starts from a named save file the rung's own entry keeps
    (save file NAME from the rung's entry), the entry writes it at one place (call mechanics/saves/console_named_save
    NAME), and the resume's own lines end with the entry's own lines from that call on, word for word, after a start of
    its own. TEXTS {entry: text} stands in for files."""
    errs = []
    e = cur['e']
    for v in cur.get('resumes', ()):
        r = v['e']
        if not r or not e:
            continue
        st, name = start_of(r), _short(v['entry'])
        save = st.get('save')
        if st.get('kind') != 'save' or not st.get('file') or st.get('from') != cur['entry'] \
                or save not in saves_of(e):
            errs.append('rung %d: the resume %s starts from %s, and a resume starts from a named save file the rung\'s '
                        'own entry %s keeps (start: save file NAME from %s; it keeps %s)'
                        % (cur['rung'], name, ' '.join(str(x) for x in (st.get('kind'), save, st.get('from')) if x)
                           or 'nothing', _short(cur['entry']), cur['entry'], ', '.join(saves_of(e)) or 'no save'))
            continue
        rung = own_lines(e, (texts or {}).get(e['name']))
        stops = [i for i, line in enumerate(rung) if line == NAMED_SAVE_CALL + save]
        if len(stops) != 1:
            errs.append('rung %d: the resume %s starts from %s, and %s writes it at %d places (%s%s): a stop is one '
                        'place' % (cur['rung'], name, save, _short(cur['entry']), len(stops), NAMED_SAVE_CALL, save))
            continue
        tail = rung[stops[0] + 1:]
        mine = own_lines(r, (texts or {}).get(r['name']))
        if len(mine) <= len(tail) or mine[-len(tail):] != tail:
            same = 0
            while same < min(len(tail), len(mine)) and mine[-1 - same] == tail[-1 - same]:
                same += 1
            at = len(tail) - same
            errs.append('rung %d: the resume %s does not repeat %s\'s own lines from its stop (%s%s) on, word for '
                        'word: %s' % (cur['rung'], name, _short(cur['entry']), NAMED_SAVE_CALL, save,
                                      'the rung\'s line %d after the stop, "%s", is not the resume\'s' % (at, tail[at - 1])
                                      if at > 0 else 'the resume has no start of its own before them'))
    return errs


# ---- the hand-over: what a rung's start reads of the save, the rung before reads at its keep ----

STAGE_MARK = re.compile(r'^echo ladder ([A-Za-z0-9_-]+): ')    # a stage's marker (tools/quest_ladder.py read_run)
READ_WORD = re.compile(r'"[^"]*"|\S+')
GLOBAL_CALL = re.compile(r'^aw_mwscript_status call getglobal (\S+)$')
GLOBAL_LINE = re.compile(r'^waitfor line "(\S+) = (-?\d+) \(data start " timeout \d+$')
WHOLE = {'journal', 'item', 'bounty', 'global'}   # whole numbers: a journal index, a count, the bounty, a global
NEVER_BELOW_NOTHING = {'journal', 'item', 'bounty'}


def played(lib, name, texts=None, depth=0):
    """[(entry, line)] the lines of the entry NAME as the executor plays them: every call of an entry of the library in
    its place, the comments and the empty lines left out. TEXTS {entry: text} stands in for an entry's file."""
    e = lib.get(name)
    text = (texts or {}).get(e['name']) if e else None
    if text is None:
        text = Path(e['abs']).read_text(encoding='utf-8')
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        w = line.split()
        if w[0] == 'call' and len(w) > 1 and lib.get(w[1]) and depth < 32:
            out += played(lib, w[1], texts, depth + 1)
        else:
            out.append((e['name'], line))
    return out


def stage_lines(lib, name, sid, texts=None, own=False):
    """The lines of the last stage SID of the entry NAME as played, from its marker to the next marker; OWN: only the
    lines the entry that prints the marker writes itself (what a segment the stage calls reads is left out)."""
    found, cur, home = None, None, None
    for at, line in played(lib, name, texts):
        m = STAGE_MARK.match(line)
        if m:
            cur = [] if m.group(1) == sid else None
            if cur is not None:
                found, home = cur, at
        elif cur is not None and (not own or at == home):
            cur.append(line)
    return found


def save_reads(lines):
    """[(kind, key, op, value, line)] what LINES read of the game's state: assert or waitfor of the map, a journal, an
    item, a death or a life, the health or the bounty; a global read by aw_mwscript_status call getglobal and the
    waitfor line on its value right after it. A count's or a name's quotes and case are left out of the key."""
    out = []
    for i, line in enumerate(lines):
        g = GLOBAL_CALL.match(line)
        if g:
            v = GLOBAL_LINE.match(lines[i + 1]) if i + 1 < len(lines) else None
            if v and v.group(1).lower() == g.group(1).lower():
                out.append(('global', g.group(1).lower(), '=', int(v.group(2)), line + ' / ' + lines[i + 1]))
            continue
        w = READ_WORD.findall(line)
        if len(w) < 3 or w[0] not in ('assert', 'waitfor'):
            continue
        if len(w) >= 5 and w[-2] == 'timeout':
            w = w[:-2]
        kind = w[1]
        try:
            if kind in ('map', 'dead', 'alive') and len(w) == 3:
                out.append((kind, w[2].strip('"').lower(), '=', None, line))
            elif kind in ('journal', 'item') and len(w) == 5:
                out.append((kind, w[2].strip('"').lower(), w[3], float(w[4]), line))
            elif kind in ('health', 'bounty') and len(w) == 4:
                out.append((kind, '', w[2], float(w[3]), line))
        except ValueError:
            continue
    return out


def _span(kind, op, v):
    """(low, low open, high, high open) of the values OP V allows, over whole numbers for the counted kinds."""
    inf = math.inf
    if kind in WHOLE:
        lo, hi = {'=': (v, v), '>=': (v, inf), '>': (v + 1, inf), '<=': (-inf, v), '<': (-inf, v - 1)}.get(op, (0, -1))
        return lo, False, hi, False
    return {'=': (v, False, v, False), '>=': (v, False, inf, False), '>': (v, True, inf, False),
            '<=': (-inf, False, v, False), '<': (-inf, False, v, True)}.get(op, (1, False, 0, False))


def allows_only(kind, keeps, op, v):
    """True when the keep's reads KEEPS [(op, value)] of one thing together allow no value the start's OP V refuses
    (a map, a death or a life: read at all)."""
    if kind in ('map', 'dead', 'alive'):
        return bool(keeps)
    # a count, a journal's index and the bounty are never below nothing (a global can be)
    lo, lo_open, hi, hi_open, nots = 0 if kind in NEVER_BELOW_NOTHING else -math.inf, False, math.inf, False, set()
    for kop, kv in keeps:
        if kop == '!=':
            nots.add(kv)
            continue
        a, a_open, b, b_open = _span(kind, kop, kv)
        if a > lo or (a == lo and a_open):
            lo, lo_open = a, a_open
        if b < hi or (b == hi and b_open):
            hi, hi_open = b, b_open
    if op == '!=':
        return v in nots or v < lo or v > hi or (v == lo and lo_open) or (v == hi and hi_open)
    a, a_open, b, b_open = _span(kind, op, v)
    return ((lo > a or (lo == a and (lo_open or not a_open))) and
            (hi < b or (hi == b and (hi_open or not b_open))))


def _kept_stage(ql, name):
    stages = [s['id'] for s in (ql.QUESTS.get(name) or {}).get('stages', ()) if s.get('kind') == 'kept']
    return stages[-1] if stages else None


def _start_stage(ql, name):
    stages = [s['id'] for s in (ql.QUESTS.get(name) or {}).get('stages', ()) if s.get('kind') == 'start']
    return stages[0] if stages else None


def handover(lib, ql, data=None, texts=None):
    """The refusals of the hand-overs between the rungs, one a line: every read of the save a rung's start stage makes
    itself (the lines its start segment writes, save_reads), and each of its variants' that starts from a save, is read
    by the rung before at its kept stage (the last stage of the kind kept of its keeper in the quest ladder QL, as
    played: the keep segment and what the keeper plays after it before the next stage), and by each variant of the
    rung before that writes the save it loads, at least as strictly: the keep's reads of that thing allow no value the
    start refuses. A planned rung has nothing to read; a keeper or a start without its stage in the ladder is refused
    (unread is never a pass). TEXTS {entry: text} stands in for files."""
    data = load(lib.root) if data is None else data
    if not data or '_error' in data or not isinstance(data.get('rungs'), list):
        return []
    errs = []
    rungs = data['rungs']
    for prev, cur in zip(rungs, rungs[1:]):
        keeper = prev.get('keeps_in') or prev['entry']
        starts = [cur['entry']] + [v['entry'] for v in cur.get('variants', ())
                                   if real(lib, v['entry']) and start_of(real(lib, v['entry'])).get('kind') == 'save']
        if not real(lib, keeper) or not real(lib, cur['entry']):
            continue
        # the keeper, and each variant of the rung that writes a save the next rung (or a variant of it) starts from
        wanted = {start_of(real(lib, n)).get('save') for n in starts}
        keepers = [keeper] + [v['entry'] for v in prev.get('variants', ())
                              if v['entry'] != keeper and set(saves_of(real(lib, v['entry']))) & wanted]
        keeps = {}
        for k in keepers:
            sid = _kept_stage(ql, k)
            kept = stage_lines(lib, k, sid, texts) if sid else None
            if kept is None:
                errs.append('rung %d: the keeper %s has no kept stage the quest ladder names and its macro plays (%s): '
                            'its hand-over to rung %d is unread' % (prev['rung'], k, sid or 'none', cur['rung']))
                continue
            keeps[k] = (sid, save_reads(kept), set(saves_of(real(lib, k))) if k != keeper else None)
        for name in dict.fromkeys(starts):
            st = _start_stage(ql, name)
            lines = stage_lines(lib, name, st, texts, own=True) if st else None
            if lines is None:
                errs.append('rung %d: %s has no start stage the quest ladder names and its macro plays: what it reads '
                            'of the save is unread' % (cur['rung'], name))
                continue
            save = start_of(real(lib, name)).get('save')
            for k, (sid, keep_reads, writes) in keeps.items():
                if writes is not None and save not in writes:   # a variant keeps another save than this start loads
                    continue
                for kind, key, op, v, line in save_reads(lines):
                    same = [(r[2], r[3]) for r in keep_reads if r[0] == kind and r[1] == key]
                    if allows_only(kind, same, op, v):
                        continue
                    errs.append('rung %d: %s reads "%s" of the save at its start, and rung %d\'s keep (%s, stage %s) '
                                '%s' % (cur['rung'], _short(name), line, prev['rung'], _short(k), sid,
                                        'reads it only as %s' % ', '.join('%s %g' % (o, x) for o, x in same) if same
                                        else 'reads nothing of it'))
    return errs


# ---- the page ----

def _tests(root):
    root = Path(root)
    out = {}
    for p in sorted((root / TEST_FOLDER).glob('*.py')):
        try:
            out[p.relative_to(root).as_posix()] = p.read_text(encoding='utf-8')
        except (OSError, ValueError):
            continue
    return out


def called(lib, e):
    """[(name, depth)] of the entries E calls, its own calls first, then theirs, each once."""
    out, seen, queue = [], {e['name'].lower()}, [(e, 0)]
    while queue:
        cur, depth = queue.pop(0)
        for line in Path(cur['abs']).read_text(encoding='utf-8').splitlines():
            w = line.strip().split()
            if len(w) >= 2 and w[0] == 'call' and w[1].lower() not in seen:
                seen.add(w[1].lower())
                sub = real(lib, w[1])
                if sub:
                    out.append((sub['name'], depth + 1))
                    queue.append((sub, depth + 1))
    return out


def legs(lib, e, names):
    """{route name: legs} the entry and the entries it calls walk or run by a leg entry (call .../seg_walked_door_leg
    ROUTE N OF ...)."""
    routes = {}
    for ent in [e] + [lib.get(n) for n in names]:
        if not ent:
            continue
        for line in Path(ent['abs']).read_text(encoding='utf-8').splitlines():
            w = line.strip().split()
            if len(w) >= 5 and w[0] == 'call' and LEG_ENTRY.search(w[1]) and re.fullmatch(r'[a-z][a-z0-9_-]*', w[2]):
                try:
                    routes[w[2]] = max(routes.get(w[2], 0), int(w[4]))
                except ValueError:
                    continue
    return routes


def raw_header(e, key):
    for line in Path(e['abs']).read_text(encoding='utf-8').splitlines():
        prefix = '#% ' + key + ': '
        if line.startswith(prefix):
            return line[len(prefix):].strip()
        if line == '#% end':
            break
    return ''


def journals(ql, name, titles):
    """[(journal id, [indexes])] the entry's stages set, in the ladder's order, with the quest row's title."""
    spec = ql.QUESTS.get(name)
    got = {}
    order = []
    for s in (spec or {}).get('stages', ()):
        pairs = [s['journal']] if s.get('journal') else []
        pairs += [(m.group('quest'), int(m.group('index'))) for rx, _ in s.get('effects', ())
                  for m in (ql.ALSO.match(rx),) if m]
        for j, ix in pairs:
            key = j.lower()
            if key not in got:
                got[key] = (j, set())
                order.append(key)
            got[key][1].add(ix)
    return [(got[k][0], sorted(got[k][1]), titles.get(k, '')) for k in order]


def journal_titles(ql):
    out = {}
    for spec in ql.CHART:
        for j, _ in tuple(spec['journals']) + tuple(spec.get('route', ())):
            out.setdefault(j.lower(), spec['title'])
    return out


def journal_text(js):
    return '<br>'.join('`%s` %s' % (j, ', '.join(str(i) for i in ix)) for j, ix, _ in js) or '-'


def rung_numbers(lib):
    """{entry name lower: 'rung N' text with its link} of every entry the chain places (rungs, variants, side, aside),
    for the Entries table."""
    data = load(lib.root)
    if not data or '_error' in data:
        return {}
    out = {}
    for r in data['rungs']:
        out[r['entry'].lower()] = '[%d](#%s)' % (r['rung'], anchor(r['rung']))
        bridge = [r['bridge']['entry']] if isinstance(r.get('bridge'), dict) and r['bridge'].get('entry') else []
        for n in ([r['keeps_in']] if r.get('keeps_in') else []) + [v['entry'] for v in r.get('variants', ())] + bridge \
                + [v['entry'] for v in r.get('resumes', ())]:
            out.setdefault(n.lower(), '[%d](#%s)' % (r['rung'], anchor(r['rung'])))
    for s in data.get('side', ()):
        out.setdefault(s['entry'].lower(), 'beside [%d](#%s)' % (s['after'], anchor(s['after'])))
    return out


def counts(lib, data):
    rungs = resolve(lib, data)
    written = sum(1 for r in rungs if not r['planned'])
    return len(rungs), written


def render(lib, rows, levels, last, ml=None):
    """The section "The chain, rung by rung" of the main quest's page, as a list of lines."""
    ml = ml or _ml()
    data = load(lib.root)
    if not data or '_error' in data:
        return []
    _, ql = ml._readers()
    titles = journal_titles(ql)
    rungs = resolve(lib, data)
    total, written = len(rungs), sum(1 for r in rungs if not r['planned'])
    reg = lib.register()
    reg_text = {k: json.dumps(v, ensure_ascii=False).lower() for k, v in reg.items()}
    tests = _tests(lib.root)
    quest = ml.CHART_QUEST
    by_entry = {}
    for i, r in enumerate(rows):
        if r['quest'] == quest:
            by_entry.setdefault(r['entry'].lower(), []).append(i)
    first, lastn = rungs[0]['rung'], rungs[-1]['rung']
    out = ['## %s' % HEADING, '',
           'The chain of the main quest\'s automated playthrough, from the census office to the end, one rung to a row. '
           'A rung is one entry of the macro library: it starts from the save the rung before it kept and keeps a save '
           'for the next, so the rungs in this order are the whole way. Its number is kept once, in '
           '[tests/macros/main-chain.json](../../tests/macros/main-chain.json), and [tests/test_main_chain.py]'
           '(../../tests/test_main_chain.py) holds the chain closed: no gap between a kept save and the next start, '
           'every entry of the main quest\'s folder that starts from a save or keeps one placed here. A rung\'s '
           'columns and the blocks below are read from its entry\'s header, the quest ladder, the tries ledger and the '
           'register, and its files are linked from the files themselves; none of it is written by hand. The quest '
           'ladder\'s own steps inside one entry (the present, the approach, the dialogue and so on, 0 to 9) are called '
           'evidence steps, never rungs ([tests/macros/README.md](../../tests/macros/README.md#quest-runs)).', '',
           '%d rungs, numbered %d to %d: %d written (their entry is in the library), %d planned (no entry yet: its start '
           'save, its kept save and what it covers are in the list). The count of the planned rungs may still change '
           'by one.' % (total, first, lastn, written, total - written), '']
    for note in data.get('notes', ()):
        out += ['Beside rung %d: %s' % (note['after'], note['text']), '']
    out += ['### The chain at a glance', '',
            '| Rung | Entry | Start save | Kept save | Quests: journal indexes it sets | Kind | Last try | Proof in play |',
            '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in rungs:
        out.append(_row(lib, r, rungs, ql, titles, last, levels, ml))
    out.append('')
    side = data.get('side', ())
    if side or any(r['variants'] or r['resumes'] for r in rungs):
        out += ['### Branches beside the chain', '',
                'An entry that plays the same rung another way, plays it again from a stop on its way (a resume: from a '
                'named save the rung keeps there, its lines from that stop on the rung\'s own), or starts from a rung\'s '
                'kept save and joins nothing. None of them is a rung of its own.', '',
                '| Beside rung | Entry | What it is | Kind | Last try | Proof in play |', '| --- | --- | --- | --- | --- | --- |']
        for r in rungs:
            for v in r['variants']:
                out.append(_branch_row(r['rung'], v['entry'], v['why'], v['e'], last, levels, ml, 'a variant of the rung'))
            for v in r['resumes']:
                out.append(_branch_row(r['rung'], v['entry'], v['why'], v['e'], last, levels, ml,
                                       'a resume of the rung from %s' % (start_of(v['e']).get('save') if v['e']
                                                                         else 'a stop')))
        for s in side:
            out.append(_branch_row(s['after'], s['entry'], s['why'], real(lib, s['entry']), last, levels, ml,
                                   'a branch off the chain'))
        out.append('')
    out += ['### Each rung', '',
            'Per rung: what it does, its files, how to run it alone, the register entries that name it and its tries. '
            'Run folders are named, never linked; the stills and clips are named as they are in the run folder.', '']
    for r in rungs:
        out += _block(lib, r, rungs, ql, titles, last, levels, ml, reg, reg_text, tests, by_entry, rows)
    return out


def _entry_link(e, name):
    return '[%s](../../%s)' % (name, e['path']) if e else '`%s`' % name


def _short(name):
    return name[len(GROUP):] if name.startswith(GROUP) else name


def _kind(e, ml):
    k = e['header'].get('kind') if e else None
    return '%s (%s)' % (ml.kind_class(k), k) if k else '-'


def _last(e, last, ml):
    if not e:
        return '-'
    lt = last.get(e['name'].lower())
    return ml.last_try_text(lt[0] if lt else None, True)


def _proof(e, levels, ml):
    if not e:
        return '-'
    return ml.esc(ml.proof_text(levels.get(e['name'].lower()) or ml.no_level(e['name'])))


def _save_cell(r, which, rungs):
    n = r['rung']
    if which == 'start':
        st = r['start']
        if st.get('kind') == 'save':
            prev = '[rung %d](#%s)' % (n - 1, anchor(n - 1)) if n > 0 else ''
            return '`%s`%s' % (st['save'], (' from ' + prev) if prev else '')
        return 'a new game' if st.get('kind') == 'map' and n == 0 else ('map `%s` (a preset character)' % st.get('map')
                                                                          if st.get('kind') == 'map' else '-')
    keeps = r['keeps']
    if not keeps:
        return 'none'
    nxt = '; next: [rung %d](#%s)' % (n + 1, anchor(n + 1)) if n + 1 < len(rungs) else ''
    return ', '.join('`%s`' % k for k in keeps) + nxt


def _row(lib, r, rungs, ql, titles, last, levels, ml):
    n = r['rung']
    e = r['e']
    if e:
        ent = _entry_link(e, _short(r['entry']))
        if r['variants']:
            ent += '<br>also: ' + ', '.join(_entry_link(v['e'], _short(v['entry'])) for v in r['variants'])
        if r['keeps_in']:
            ent += '<br>keeps the save in: ' + _entry_link(real(lib, r['keeps_in']), _short(r['keeps_in']))
        if r.get('bridge'):
            ent += '<br>in one session, then: ' + _entry_link(r['bridge']['e'], _short(r['bridge']['entry']))
        js = journal_text(journals(ql, r['entry'], titles))
        return '| [%d](#%s) | %s | %s | %s | %s | %s | %s | %s |' % (
            n, anchor(n), ent, _save_cell(r, 'start', rungs), _save_cell(r, 'keeps', rungs), js,
            ml.esc(_kind(e, ml)), _last(e, last, ml), _proof(e, levels, ml))
    return '| [%d](#%s) | `%s`<br>**planned**: not written yet | %s | %s | %s | - | - | - |' % (
        n, anchor(n), _short(r['entry']), _save_cell(r, 'start', rungs),
        _save_cell(r, 'keeps', rungs), ml.esc(r['plan']['covers']) if r['plan'] else '-')


def _branch_row(after, name, why, e, last, levels, ml, what):
    return '| [%d](#%s) | %s | %s | %s | %s | %s |' % (
        after, anchor(after), _entry_link(e, _short(name)), ml.esc('%s: %s' % (what, why)), ml.esc(_kind(e, ml)),
        _last(e, last, ml), _proof(e, levels, ml))


def backtrace(lib, r, reg, reg_text):
    """[(id, state)] of the register entries that name the rung's entry (its full name or its own name), its variants,
    or a save it starts from or keeps by `save NAME` or saves/files/NAME, and the ids its header lists."""
    names = [r['entry']] + [v['entry'] for v in r['variants']] + ([r['keeps_in']] if r['keeps_in'] else []) + \
        ([r['bridge']['entry']] if r.get('bridge') else [])
    needles = set()
    for n in names:
        needles.add(n.lower())
        needles.add(_short(n).lower())
    saves = set(r['keeps'])
    if r['start'].get('kind') == 'save' and r['start'].get('save'):
        saves.add(r['start']['save'])
    for s in saves:
        needles.add('saves/files/%s' % s.lower())
        needles.add('save %s' % s.lower())
        needles.add('save `%s`' % s.lower())
    ids = set()
    for n in names:
        e = real(lib, n)
        ids |= {x for x in (e['header'].get('register') or []) if x in reg} if e else set()
    for k, text in reg_text.items():
        if any(x in text for x in needles):
            ids.add(k)
    return sorted(ids)


def _block(lib, r, rungs, ql, titles, last, levels, ml, reg, reg_text, tests, by_entry, rows):
    n, e = r['rung'], r['e']
    out = ['<a id="%s"></a>' % anchor(n), '#### Rung %d: %s' % (n, _short(r['entry'])), '']
    if not e:
        p = r['plan']
        out += ['**Planned, not written yet.** %s.' % (ml.esc(p['covers'][:1].upper() + p['covers'][1:]) if p else ''),
                '',
                '- Its entry will be `tests/macros/%s.awdbg`.' % r['entry'],
                '- It starts from the save `%s`, which [rung %d](#%s) keeps, and keeps `%s`%s.' % (
                    r['start']['save'], n - 1, anchor(n - 1), ', '.join(r['keeps']),
                    ('; the next is [rung %d](#%s)' % (n + 1, anchor(n + 1))) if n + 1 < len(rungs) else ''),
                '']
        out += _backtrace_lines(lib, r, reg, reg_text)
        return out + ['']
    h = e['header']
    what = h.get('what', '')
    out += ['%s' % ml.esc(what), '']
    st = r['start']
    out.append('- **Entry:** [%s](../../%s), %s, level %s.' % (r['entry'], e['path'], ml.esc(_kind(e, ml)),
                                                               h.get('level', '?')))
    names = [c for c, _ in called(lib, e)]
    direct = [c for c, d in called(lib, e) if d == 1]
    if names:
        out.append('- **Calls:** %s%s.' % (', '.join(_entry_link(real(lib, c), _short(c)) for c in direct),
                                             (' (and through them %s)' % ', '.join(
                                                 _entry_link(real(lib, c), _short(c)) for c in names if c not in direct))
                                             if len(names) > len(direct) else ''))
    base = _short(r['entry'])
    mine = [p for p, t in tests.items() if base in t]
    out.append('- **Tests:** %s.' % (', '.join('[%s](../../%s)' % (p, p) for p in mine[:8]) or 'none name it') +
               ' The chain: [tests/test_main_chain.py](../../tests/test_main_chain.py).')
    spec = ql.QUESTS.get(r['entry'])
    if spec:
        ids = ', '.join('`%s`' % s['id'] for s in spec['stages'])
        out.append('- **Quest ladder:** `QUESTS[\'%s\']` in [tools/quest_ladder.py](../../tools/quest_ladder.py), %d stages '
                   '(%s), each with its evidence steps ([README](../../tests/macros/README.md#quest-runs)).' % (
                       r['entry'], len(spec['stages']), ids))
    else:
        out.append('- **Quest ladder:** no entry of `QUESTS` in [tools/quest_ladder.py](../../tools/quest_ladder.py).')
    js = journals(ql, r['entry'], titles)
    out.append('- **Quests and journal indexes it sets:** %s.' % ('; '.join(
        '%s `%s` %s' % (('%s:' % t) if t else '', j, ', '.join(str(i) for i in ix)) for j, ix, t in js) or 'none'))
    places = h.get('place') or []
    cells = []
    for p in places:
        c = p.get('cell') or p.get('map')
        if c and c not in cells:
            cells.append(c)
    if places:
        out.append('- **Place rows:** %d in the entry\'s header (%s), their references read against '
                   '[tests/macros/place-refs.json](../../tests/macros/place-refs.json).' % (
                       len(places), ml.esc('; '.join(cells[:12]) + ('; ...' if len(cells) > 12 else ''))))
    routes = legs(lib, e, names)
    if routes:
        out.append('- **Walk routes:** %s (legs walked or run through `*_leg` entries).' % ', '.join(
            '`%s` (%d legs)' % (k, v) for k, v in sorted(routes.items())))
    if st.get('kind') == 'save':
        out.append('- **Starts from:** the save `%s` kept by [rung %d](#%s)%s.' % (
            st['save'], n - 1, anchor(n - 1), ' (the named file `saves/files/%s.aws`)' % st['save'] if st.get('file')
            else ' (its quicksave)'))
    else:
        out.append('- **Starts from:** %s.' % ('a new game, the first rung' if n == 0 else
                                                 'map `%s` with a preset character (declared in the entry)' % st.get('map')))
    if r['keeps']:
        out.append('- **Keeps:** %s%s.' % (', '.join('`%s`' % k for k in r['keeps']),
                                           ('; [rung %d](#%s) starts from it' % (n + 1, anchor(n + 1)))
                                           if n + 1 < len(rungs) else ''))
    out += ['', '**How to reproduce rung %d alone**' % n, '']
    steps = []
    name = r['entry']
    if st.get('kind') == 'save':
        prev = rungs[n - 1]
        steps.append('Take the start save `%s`: a run of `%s` ([rung %d](#%s)) kept it; run that rung with '
                     '`--saves-out`, or use its `RUN/saves` folder.' % (st['save'], prev['keeps_in'] or prev['entry'],
                                                                         n - 1, anchor(n - 1)))
        run = ('python3 tools/engine_smoke.py --macro %s --saves-in PREVIOUS_RUN/saves%s --out RUN [the emulator\'s '
               'arguments]' % (name, ' --saves-out' if r['keeps'] else ''))
        load = ('the session loads `saves/files/%s.aws` by its name (`dbg loadgame file %s`) before the script runs'
                % (st['save'], st['save'])) if st.get('file') else 'the session loads the kept quicksave before the script runs'
    else:
        run = 'python3 tools/engine_smoke.py --macro %s --map %s%s --out RUN [the emulator\'s arguments]' % (
            name, st.get('map') or 'seyda', ' --saves-out' if r['keeps'] else '')
        load = None
    steps.append('Run it: `%s`; `python3 tools/macro_library.py plan %s` prints the same command for a farm.' % (run, name))
    if load:
        steps.append('On the run, %s. By hand in the game: copy the entry and the entries it calls into `awdbg/` of the '
                     'game folder, load that save, and type `dbg script run %s`.' % (load, name))
    else:
        steps.append('By hand in the game: copy the entry and the entries it calls into `awdbg/` of the game folder and '
                     'type `dbg script run %s`.' % name)
    steps.append('Read the log: `python3 tools/quest_ladder.py RUN/logs/console.log` ends with `QUEST RESULT PASS`; a '
                 '`QUEST RESULT FAIL evidence step N` names the evidence step that failed, `QUEST RESULT INTERVENED` '
                 'a run that passed only through a declared intervention.')
    exp = raw_header(e, 'expect')
    steps.append('A pass looks like: %s%s%s' % (
        ('the entry\'s expect row `%s`' % ml.esc(exp)) if exp else 'the entry\'s own assertions all held',
        ('; the journal indexes above' if js else ''),
        ('; the kept save %s' % ', '.join('`%s`' % k for k in r['keeps'])) if r['keeps'] else ''))
    steps.append('Record it: `python3 tools/macro_library.py try %s RUN --version V --commit SHA` (tries ledger, '
                 '[tests/macros/README.md](../../tests/macros/README.md#running-one)).' % name)
    out += ['%d. %s' % (i, s) for i, s in enumerate(steps, 1)]
    out += ['']
    out += _backtrace_lines(lib, r, reg, reg_text)
    ids = by_entry.get(name.lower(), [])
    for v in r['variants']:
        ids = ids + by_entry.get(v['entry'].lower(), [])
    out += ['**Tries of rung %d**' % n, '']
    if not ids:
        out += ['No try recorded.', '']
    else:
        for i in sorted(ids, key=lambda i: ml.try_order(rows[i], i), reverse=True):
            t = rows[i]
            media = ([t['failure']['still']] if t['failure'] and t['failure']['still'] else []) + t['clips'] + [
                x for x in t['stills'] if not t['failure'] or x != t['failure']['still']]
            out.append('- %s%s, %s, run `%s` (%s): %s%s%s' % (
                t['date'], ' ' + t['time'] if t['time'] else '', t['version'], ml.esc(t['run']),
                ml.esc(_short(t['entry'])), t['result'],
                ' at %s' % ml.esc(ml.where_text(t, True)) if t['failure'] and ml.where_text(t, True) else '',
                '; stills and clips: ' + ', '.join('`%s`' % ml.esc(x) for x in media) if media else ''))
        out.append('')
    return out


def _backtrace_lines(lib, r, reg, reg_text):
    ids = backtrace(lib, r, reg, reg_text)
    out = ['**Register entries that name rung %d**' % r['rung'], '']
    if not ids:
        return out + ['None.', '']
    root = Path(lib.root)
    out.append(', '.join(('[%s](../bugs/%s.md)' % (i, i)) if (root / 'docs/bugs' / ('%s.md' % i)).is_file()
                         else '`%s`' % i for i in ids) + '.')
    return out + ['']


def list_text(lib, data):
    lines = []
    for r in resolve(lib, data):
        lines.append('%3d  %-52s %-22s -> %s%s' % (r['rung'], _short(r['entry']), r['start'].get('save') or
                                                    r['start'].get('map') or '-', ', '.join(r['keeps']) or '-',
                                                    '  (planned)' if r['planned'] else ''))
    return lines


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ml = _ml()
    lib = ml.Library()
    data = load(lib.root)
    if argv[:1] == ['check']:
        errs = problems(lib, data)
        if not errs:
            import quest_ladder   # the ladder names each rung's start and kept stages (tools/, beside this file)
            errs = handover(lib, quest_ladder, data)
        print('\n'.join(errs) if errs else 'the main quest\'s chain is closed: %d rungs, %d written; every hand-over '
                                           'read at its keep' % counts(lib, data))
        return 1 if errs else 0
    if argv[:1] == ['list']:
        print('\n'.join(list_text(lib, data)))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
