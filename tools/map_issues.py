# SPDX-License-Identifier: GPL-3.0-only
"""The bug register on the Toolkit's Map (docs/TOOLKIT_MAP.md): the entries' places, read from the register
itself (docs/bugs, through tools/bug_register.py), and the place proposals the Map's "Mark spot for an entry" writes.

  issues     the Issues layer's document (aw-map-issues-1): every entry with a place, its status as the register
             gives it (open, fixed in source, fixed, closed; the Status row's words and since when), its sightings'
             places; the entries without a place; the rooms the interior entries are in, by their map id
  find       entries by id or by words of the title (the Map's entry picker)
  check      a place proposal (aw-map-place-1) is well formed and names an entry the register holds
  apply      write a proposal's place into its entry through tools/bug_register.py set --coordinates (a dry run
             with --dry-run; an entry that has coordinates already is left as it is unless --replace)

A place proposal (aw-map-place-1) is one JSON file:
  {"format": "aw-map-place-1", "entry": "ID", "marked": "YYYY-MM-DD HH:MM:SS UTC", "marked_by": "the maintainer",
   "kind": "exterior", "game_map": the Map's id, "global_xyz": [x, y, z], "z_from": "land" | "path" | "typed",
   "cell": [cx, cy], "cell_name": "...", "region": "...", "note": "one line"}
The server writes "marked" and "marked_by"; the rest comes from the Map. Coordinates from the Map are written with the
source "map" (a spot marked on the Toolkit's Map). The local position the debug HUD shows depends on the map the engine
loaded (a town's own map has its own origin), so a proposal never carries a local position, and the map id stays for
the HUD to give.

Nothing here reads the game's files: the Map's door names come from the map the builder made on its own machine; the
register and the repo's room lists (config/room-batches.json through tools/mwscript/rooms.py) are the repo's own.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (HERE.parent / 'src', HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import bug_register as br  # noqa: E402

FORMAT = 'aw-map-issues-1'
PROPOSAL = 'aw-map-place-1'
SOURCE = 'map'
STATUSES = ('open', 'fixed in source', 'fixed', 'closed')
ENTRY_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$')
PROPOSAL_KEYS = {'format', 'entry', 'marked', 'marked_by', 'kind', 'game_map', 'global_xyz', 'z_from', 'cell',
                 'cell_name', 'region', 'note'}
Z_FROM = ('land', 'path', 'typed')
PROPOSAL_MAX = 16 * 1024
TITLE_MAX = 160


def _xyz(v):
    return isinstance(v, list) and len(v) == 3 and all(br._number(x) for x in v)


def _line(v, n):
    return isinstance(v, str) and 0 < len(v) <= n and v.isprintable() and '|' not in v and '`' not in v


def status_of(b, rel=None):
    """(status, words, since): the Map's four statuses from the register's own (bug_register.reason_kind): an open
    entry whose fix is in source or shipped is "fixed in source"; the words are the Status row's."""
    st = b.get('state')
    if st in ('fixed', 'closed'):
        status = st
    else:
        status = 'fixed in source' if br.reason_kind(b, rel) in ('fixed-in-source', 'fixed-shipped') else 'open'
    word, d, v = br.status_since(b, rel)
    return status, br.status_text(b, rel), {'date': d, 'version': v, 'word': word}


def quick_status(b):
    """The status of an entry the Map does not place (its list of entries without a place): the state, an open one
    with a fix in source or shipped as "fixed in source" (from the closure steps alone)."""
    st = b.get('state')
    if st in ('fixed', 'closed'):
        return st
    return 'fixed in source' if br.steps_of(b, 'fixed in source') or br.steps_of(b, 'shipped') else 'open'


def _place(m, c):
    """{kind, map, global, cell, region} of a map and coordinates block (either may be None), or None without one."""
    m = m if isinstance(m, dict) else {}
    c = c if isinstance(c, dict) else {}
    if not m and not c:
        return None
    kind = m.get('type') or ('exterior' if _xyz(c.get('global_xyz')) else None)
    out = {'kind': kind, 'map': m.get('id'), 'game': m.get('game'), 'cell': c.get('cell'), 'region': c.get('region'),
           'global': [round(v) for v in c['global_xyz']] if kind != 'interior' and _xyz(c.get('global_xyz')) else None,
           'local': c.get('local_xyz') if _xyz(c.get('local_xyz')) else None, 'source': c.get('source')}
    return out


def sightings_of(b):
    """The places of the entry's sightings and returns: [{at, version, kind, place}], oldest first."""
    out = []
    for kind, rows in (('seen again', b.get('reports') or []), ('came back', b.get('reopenings') or [])):
        for r in rows:
            if isinstance(r, dict):
                p = _place(r.get('map'), r.get('coordinates'))
                if p:
                    out.append({'at': r.get('at'), 'version': r.get('version'), 'kind': kind, 'place': p})
    return out


def entry_location(b):
    """The Location of one entry, as the Dev Tracker's entry view shows it: {recorded, place, sightings, on_map}.
    ON_MAP: the Map can show it (an exterior with its global position, or an interior with its map id, shown on the
    door of its room)."""
    p = _place(b.get('map'), b.get('coordinates'))
    seen = sightings_of(b)
    on = bool(p and ((p['kind'] != 'interior' and p['global']) or (p['kind'] == 'interior' and p['map'])))
    on = on or any(s['place']['global'] for s in seen)
    return {'recorded': bool(p), 'place': p, 'sightings': seen, 'on_map': on}


def issues(bugs=None, rooms=None, rel=None, now=None):
    """The Issues layer's document. BUGS: the register (default: read it); ROOMS: {interior cell (casefolded): {'map':
    id}} (default: the repo's room lists, tools/mwscript/rooms.py)."""
    if bugs is None:
        bugs = br.load()
    if rel is None:
        try:
            rel = br.releases()
        except (OSError, ValueError):
            rel = []
    if rooms is None:
        try:
            from mwscript.rooms import room_table
            rooms = room_table()
        except (ImportError, OSError, ValueError):
            rooms = {}
    by_map = {}
    for cell, row in (rooms or {}).items():
        if isinstance(row, dict) and row.get('map'):
            by_map.setdefault(row['map'], cell)
    entries, without, used_rooms = [], [], {}
    counts = {s: 0 for s in STATUSES}
    for b in bugs:
        loc = entry_location(b)
        title = (b.get('title') or '')[:TITLE_MAX]
        p = loc['place'] or {}
        room = by_map.get(p['map']) if p.get('kind') == 'interior' and p.get('map') else None
        seen = [s for s in loc['sightings'] if s['place']['global']]
        if not loc['on_map'] or (p.get('kind') == 'interior' and not room and not seen):
            why = 'no place recorded' if not loc['recorded'] else \
                'its room\'s map id %s is not in the room lists' % p.get('map') if p.get('kind') == 'interior' and p.get('map') \
                else 'no global position or room map id'
            without.append({'id': b['id'], 'title': title[:100], 'status': quick_status(b), 'why': why})
            continue
        status, words, since = status_of(b, rel)
        counts[status] += 1
        row = {'id': b['id'], 'title': title, 'status': status, 'words': words, 'since': since,
               'kind': p.get('kind'), 'map': p.get('map'), 'global': p.get('global'), 'cell': p.get('cell'),
               'region': p.get('region'),
               'sightings': [{'at': s['at'], 'version': s['version'], 'kind': s['kind'], 'global': s['place']['global'],
                              'map': s['place']['map']} for s in loc['sightings']]}
        if room:
            row['room'] = room
            used_rooms[p['map']] = room
        entries.append(row)
    return {'format': FORMAT, 'made': (now or datetime.datetime.now(datetime.timezone.utc)).strftime('%Y-%m-%d %H:%M UTC'),
            'register': 'docs/bugs (tools/bug_register.py)', 'statuses': list(STATUSES), 'counts': counts,
            'entries': entries, 'without_place': without, 'rooms': used_rooms,
            'rules': {'exterior': 'a marker at the entry\'s global XYZ (its coordinates row)',
                      'interior': 'counted on the door into its room: the room\'s map id (the entry\'s map row) '
                                  'against the repo\'s room lists',
                      'without_place': 'no place the Map can show: no global position (on the entry or a sighting), '
                                       'or a room whose map id the room lists do not hold; each with its reason'}}


def find(bugs, q, limit=20):
    """Entries for the picker: an exact id first, then ids that start with Q, then the titles with every word of Q."""
    q = (q or '').strip()
    if not q:
        return []
    up, words = q.upper(), [w for w in re.split(r'\W+', q.casefold()) if w]
    exact = [b for b in bugs if b['id'].upper() == up]
    start = [b for b in bugs if b['id'].upper().startswith(up) and b not in exact]
    titled = [b for b in bugs if words and all(w in (b.get('title') or '').casefold() for w in words)
              and b not in exact and b not in start]
    return [{'id': b['id'], 'title': (b.get('title') or '')[:TITLE_MAX], 'state': b.get('state')}
            for b in (exact + start + titled)[:limit]]


# ---- place proposals ----
def stamp(now=None):
    return (now or datetime.datetime.now(datetime.timezone.utc)).strftime('%Y-%m-%d %H:%M:%S UTC')


def proposal(body, ids, now=None, by='the maintainer'):
    """The proposal file's document from the Map's request BODY ({entry, global_xyz, z_from, cell, cell_name, region,
    game_map, note}); ValueError with the reason when it is not one. IDS: the register's entry ids."""
    if not isinstance(body, dict):
        raise ValueError('the request is a JSON object')
    extra = set(body) - (PROPOSAL_KEYS - {'format', 'marked', 'marked_by', 'kind'})
    if extra:
        raise ValueError('unknown field(s): %s' % ', '.join(sorted(extra)))
    doc = {'format': PROPOSAL, 'entry': body.get('entry'), 'marked': stamp(now), 'marked_by': by, 'kind': 'exterior'}
    for k in ('game_map', 'global_xyz', 'z_from', 'cell', 'cell_name', 'region', 'note'):
        if body.get(k) is not None:
            doc[k] = body[k]
    if isinstance(doc.get('global_xyz'), list):
        doc['global_xyz'] = [round(v) if br._number(v) else v for v in doc['global_xyz']]
    problems = check(doc, ids)
    if problems:
        raise ValueError('; '.join(problems))
    return doc


def check(doc, ids=None):
    """What is wrong with a proposal ([] when nothing): its fields, and (IDS given) whether its entry exists."""
    if not isinstance(doc, dict) or doc.get('format') != PROPOSAL:
        return ['not an %s document' % PROPOSAL]
    out = []
    extra = set(doc) - PROPOSAL_KEYS
    if extra:
        out.append('unknown field(s): %s' % ', '.join(sorted(extra)))
    e = doc.get('entry')
    if not (isinstance(e, str) and ENTRY_ID.match(e)):
        out.append('the entry is a register entry id')
    elif ids is not None and e not in ids:
        out.append('no register entry %s' % e)
    if doc.get('kind') != 'exterior':
        out.append('the kind is exterior (a room\'s place is given from the debug HUD inside it)')
    g = doc.get('global_xyz')
    if not (_xyz(g) and all(isinstance(v, int) and abs(v) < 1 << 24 for v in g)):
        out.append('global_xyz is [x, y, z], three whole numbers in game units')
    if 'z_from' in doc and doc['z_from'] not in Z_FROM:
        out.append('z_from is one of %s' % ', '.join(Z_FROM))
    c = doc.get('cell')
    if c is not None and not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, int) and abs(v) < 1000 for v in c)):
        out.append('cell is [x, y], two whole numbers')
    if c is not None and _xyz(g) and isinstance(c, list) and len(c) == 2 and \
            [int(g[0] // 8192), int(g[1] // 8192)] != c:
        out.append('the cell %s is not the cell of the global position %s' % (c, g[:2]))
    for k, n in (('cell_name', 120), ('region', 120), ('game_map', 64), ('note', 200), ('marked_by', 40)):
        if k in doc and doc[k] != '' and not _line(doc[k], n):
            out.append('%s is one line of %d characters at most, without | or `' % (k, n))
    if 'marked' in doc and not (isinstance(doc['marked'], str) and re.match(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$', doc['marked'])):
        out.append('marked is YYYY-MM-DD HH:MM:SS UTC')
    return out


def proposal_name(doc):
    """The proposal's file name: ENTRY-YYYYMMDD-HHMMSS.json."""
    return '%s-%s.json' % (doc['entry'], re.sub(r'[^0-9]', '', doc['marked'])[:8] + '-' + re.sub(r'[^0-9]', '', doc['marked'])[8:14])


def coordinates_of(doc):
    """The register's coordinates block of a proposal (source "map"): global_xyz, the cell (as the HUD writes it: X,Y
    and its name) and the region."""
    out = {'source': SOURCE, 'global_xyz': list(doc['global_xyz'])}
    if doc.get('cell'):
        out['cell'] = ('%d,%d %s' % (doc['cell'][0], doc['cell'][1], doc.get('cell_name') or '')).strip()
    if doc.get('region'):
        out['region'] = doc['region']
    return out


def held(doc, bugs):
    """True when the register's entry already holds the proposal's place (its coordinates row has that global XYZ)."""
    for b in bugs:
        if b['id'] == doc.get('entry'):
            c = b.get('coordinates') if isinstance(b.get('coordinates'), dict) else {}
            return _xyz(c.get('global_xyz')) and [round(v) for v in c['global_xyz']] == list(doc.get('global_xyz') or [])
    return False


def apply(doc, bugs=None, replace=False, dry_run=False, run=None):
    """Write the proposal's place into its entry: bug_register.py set ID --coordinates JSON (the register's own
    command, under its lock). Returns the command line it runs (or would run). RUN: the command (default
    bug_register.main)."""
    if bugs is None:
        bugs = br.load()
    problems = check(doc, {b['id'] for b in bugs})
    if problems:
        raise ValueError('; '.join(problems))
    b = next(x for x in bugs if x['id'] == doc['entry'])
    if held(doc, bugs):
        raise ValueError('%s holds this place already' % b['id'])
    if isinstance(b.get('coordinates'), dict) and b['coordinates'] and not replace:
        raise ValueError('%s has coordinates already (%s); --replace writes the marked place over them, or add it '
                         'as a sighting' % (b['id'], br.coordinates_text(b['coordinates'])))
    if isinstance(b.get('map'), dict) and b['map'].get('type') == 'interior':
        raise ValueError('%s is an interior entry: a place on the world map is not its place' % b['id'])
    argv = ['set', b['id'], '--coordinates', json.dumps(coordinates_of(doc), separators=(',', ':'))]
    if not dry_run:
        rc = (run or br.main)(argv)
        if rc not in (None, 0):
            raise RuntimeError('bug_register.py %s ended with %s' % (' '.join(argv[:2]), rc))
    return argv


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('issues', help='print the Issues layer\'s document')
    fd = sub.add_parser('find', help='entries by id or words of the title')
    fd.add_argument('words')
    ck = sub.add_parser('check', help='check place proposal files')
    ck.add_argument('files', nargs='+', type=Path)
    ap_ = sub.add_parser('apply', help='write a place proposal into its register entry')
    ap_.add_argument('file', type=Path)
    ap_.add_argument('--replace', action='store_true', help='write over the entry\'s coordinates')
    ap_.add_argument('--dry-run', action='store_true', help='say the command, change nothing')
    a = ap.parse_args(argv)
    if a.cmd == 'issues':
        print(json.dumps(issues(), indent=1, ensure_ascii=False))
        return 0
    if a.cmd == 'find':
        for row in find(br.load(), a.words):
            print('%-48s %-6s %s' % (row['id'], row['state'], row['title']))
        return 0
    if a.cmd == 'check':
        ids = {b['id'] for b in br.load()}
        bad = 0
        for f in a.files:
            try:
                if f.stat().st_size > PROPOSAL_MAX:
                    raise ValueError('larger than %d bytes' % PROPOSAL_MAX)
                problems = check(json.loads(f.read_text(encoding='utf-8')), ids)
            except (OSError, ValueError) as e:
                problems = [str(e)]
            bad += bool(problems)
            print('%s: %s' % (f, '; '.join(problems) if problems else 'OK'))
        return 1 if bad else 0
    try:
        doc = json.loads(a.file.read_text(encoding='utf-8'))
        argv2 = apply(doc, replace=a.replace, dry_run=a.dry_run)
    except (OSError, ValueError, RuntimeError) as e:
        print('map_issues apply: %s' % e, file=sys.stderr)
        return 1
    print('%s: bug_register.py %s' % ('would run' if a.dry_run else 'ran', ' '.join(
        x if not x.startswith('{') else "'%s'" % x for x in argv2)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
