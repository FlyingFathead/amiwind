#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every sound the original game plays, one row each, and where AmiWind plays it (docs/SOUND_PARITY.md).

Two files hold the table's data; the page's two blocks are rendered from them:

  config/sound-census.json  the original's side, written by `census` from the game data and the OpenMW sources (the
                            game's own data is never stored in the repository: only the sound records' ids, their file
                            names and the counts of their uses are kept). One entry per sound record (SOUN) of the
                            three masters, each with its uses: the record fields that name it (a light's or a door's
                            sound, a region's, a creature's sound generator, a magic effect's cast, bolt, hit and area
                            sound, the school's default when the effect names none), the scripts and dialogue results
                            that play, stop or ask for it, the Morrowind.ini values that name it (the weathers, the
                            water), the 'sound:' keys of the animation files, and every place of OpenMW's game code
                            (apps/openmw, its Lua scripts) that names it. The animation files' 'soundgen:' keys, which
                            name no record, are counted apart.
  config/sound-parity.json  the routes, written by hand: each is one event of the game (a door opens, a barter is
                            closed, an NPC lands from a fall), the uses it covers (matchers on the census), its state in
                            AmiWind and the evidence: the code that asks for the sound (each anchor is a file and a piece
                            of its text, checked to be there), the open register entries of what is missing.

A route's state:
  plays            AmiWind plays the sound at the event: its anchors are in the code.
  partial          it plays, but a part is missing (an open register entry names it).
  missing          AmiWind has the event, and the sound is not played (an open register entry names it).
  not-implemented  AmiWind has no such event yet (an open register entry names it).
  outside          not the original game's: OpenMW's own additions (its controller support, its Lua settings), named
                   so the census is complete; no register entry.
  not-a-sound      the census found the id as text, and it is not played there (a note says what it is).

A record's row: 'plays' when every in-game use plays, 'partly' when some do, 'missing' when none does; 'outside' when
its only uses are outside the game; 'unused' when nothing uses it.

The check (tests/test_sound_parity.py runs it at every gate) fails when a use of the census matches no route, a route
matches nothing, an anchor is not in its file, a route that does not play names no open register entry, a missing
route's expected anchor is now in the code (the table is stale), or the page's blocks are stale.

Usage (census inside the project containers, where the game data and the OpenMW tree are):
  sound_parity.py census --data-files DIR --openmw DIR    config/sound-census.json
  sound_parity.py render                                  the page's blocks from the two files
  sound_parity.py check [--bugs FILE]                     the check above
  sound_parity.py show ID                                 one record's row and its routes
  sound_parity.py unmapped                                the census uses no route covers yet
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / 'config' / 'sound-census.json'
ROUTES = ROOT / 'config' / 'sound-parity.json'
PAGE = ROOT / 'docs' / 'SOUND_PARITY.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
CENSUS_FORMAT = 'aw-sound-census-1'
ROUTES_FORMAT = 'aw-sound-parity-1'
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
ARCHIVES = ('Morrowind.bsa', 'Tribunal.bsa', 'Bloodmoon.bsa')
STATES = ('plays', 'partial', 'missing', 'not-implemented', 'outside', 'not-a-sound')
IN_GAME = ('plays', 'partial', 'missing', 'not-implemented')
NEEDS_REGISTER = ('partial', 'missing', 'not-implemented')
NEEDS_ANCHOR = ('plays', 'partial')
ROW_STATES = ('plays', 'partly', 'missing', 'outside', 'unused')
SNDG_TYPES = ('LeftFoot', 'RightFoot', 'SwimLeft', 'SwimRight', 'Moan', 'Roar', 'Scream', 'Land')
MGEF_FIELDS = (('CSND', 'cast'), ('BSND', 'bolt'), ('HSND', 'hit'), ('ASND', 'area'))
SCHOOLS = ('Alteration', 'Conjuration', 'Destruction', 'Illusion', 'Mysticism', 'Restoration')
# the script functions that name a sound record (OpenMW 0.53 mwscript/soundextensions.cpp); longest first, so that
# PlaySound3DVP is never read as PlaySound
SCRIPT_FUNCS = ('PlayLoopSound3DVP', 'PlayLoopSound3D', 'PlaySound3DVP', 'PlaySound3D', 'PlaySoundVP', 'PlaySound',
                'StopSound', 'GetSoundPlaying')
SCRIPT_RE = re.compile(r'\b(' + '|'.join(SCRIPT_FUNCS) + r')\b[\s,]*(?:"([^"\r\n]*)"|([A-Za-z0-9_\-\.\']+))', re.I)
EXAMPLES = 3                       # the example ids kept per use
BLOCK = {'routes': ('<!-- sound routes start -->', '<!-- sound routes end -->'),
         'records': ('<!-- sound records start -->', '<!-- sound records end -->')}
LINE_RE = re.compile(r'(\.(?:c|h|py|inc|qc|txt|json)):\d+\b')   # an AmiWind file:line in the page (lines drift)


# ---------------------------------------------------------------- the census (the game data, OpenMW)

def z(raw):
    return raw.split(b'\0')[0].decode('cp1252', 'replace').strip()


def strip_script_comments(text):
    """TEXT without its ';' comments (a ';' inside a quoted string stays)."""
    out = []
    for line in text.splitlines():
        quoted, cut = False, len(line)
        for i, c in enumerate(line):
            if c == '"':
                quoted = not quoted
            elif c == ';' and not quoted:
                cut = i
                break
        out.append(line[:cut])
    return '\n'.join(out)


def script_uses(text):
    """[(function, sound id)] of a script's or a dialogue result's text."""
    found = []
    for m in SCRIPT_RE.finditer(strip_script_comments(text)):
        func = next(f for f in SCRIPT_FUNCS if f.casefold() == m.group(1).casefold())
        ident = (m.group(2) if m.group(2) is not None else m.group(3) or '').strip()
        if ident:
            found.append((func, ident))
    return found


def read_masters(data_files):
    """(sounds {id casefold: record}, uses [(id casefold, kind, example)]) of the three masters, later masters
    winning as the game loads them."""
    from mwad.esm import records, subrecords, is_deleted
    from mwad.paths import child_ci
    sounds, final = {}, {}
    for name in MASTERS:
        path = child_ci(Path(data_files), name, required=True)
        print(f'=== the masters: {name} ===', flush=True)
        for kind, flags, payload in records(path.read_bytes()):
            if kind not in ('SOUN', 'LIGH', 'DOOR', 'REGN', 'SNDG', 'MGEF', 'SCPT', 'INFO'):
                continue
            fields = list(subrecords(payload))
            deleted = is_deleted(flags, fields)
            if kind == 'MGEF':
                index = next((struct.unpack('<i', v)[0] for t, v in fields if t == 'INDX'), None)
                key = ('MGEF', index)
            elif kind == 'SCPT':
                head = next((v for t, v in fields if t == 'SCHD'), b'')
                key = ('SCPT', z(head[:32]).casefold())
            elif kind == 'INFO':
                key = ('INFO', next((z(v) for t, v in fields if t == 'INAM'), ''))
            else:
                key = (kind, next((z(v) for t, v in fields if t == 'NAME'), '').casefold())
            if key[1] in (None, ''):
                continue
            if deleted:
                final.pop(key, None)
                if kind == 'SOUN':
                    sounds.pop(key[1], None)
                continue
            if kind == 'SOUN':
                data = next((v for t, v in fields if t == 'DATA'), b'\0\0\0')
                old = sounds.get(key[1], {})
                sounds[key[1]] = {'id': next(z(v) for t, v in fields if t == 'NAME'),
                                  'file': next((z(v) for t, v in fields if t == 'FNAM'), ''),
                                  'volume': data[0], 'min': data[1], 'max': data[2],
                                  'masters': old.get('masters', []) + [name]}
            else:
                final[key] = (fields, next((z(v) for t, v in fields if t in ('NAME', 'SCHD', 'INAM')), ''))
    uses = []
    for (kind, ident), (fields, name) in final.items():
        label = name[:32] if kind != 'MGEF' else 'effect %d' % ident
        if kind in ('LIGH', 'DOOR'):
            for tag, value in fields:
                if tag in ('SNAM', 'ANAM') and z(value):
                    uses.append((z(value).casefold(), f'{kind}.{tag}', label))
        elif kind == 'REGN':
            for tag, value in fields:
                if tag == 'SNAM' and z(value[:32]):
                    uses.append((z(value[:32]).casefold(), 'REGN.SNAM', label))
        elif kind == 'SNDG':
            data = next((v for t, v in fields if t == 'DATA'), b'')
            sound = next((z(v) for t, v in fields if t == 'SNAM'), '')
            gtype = struct.unpack_from('<i', data)[0] if len(data) >= 4 else -1
            creature = next((z(v) for t, v in fields if t == 'CNAM'), '') or '(any creature)'
            if sound and 0 <= gtype < len(SNDG_TYPES):
                uses.append((sound.casefold(), 'SNDG.' + SNDG_TYPES[gtype], creature))
        elif kind == 'MGEF':
            medt = next((v for t, v in fields if t == 'MEDT'), b'')
            school = struct.unpack_from('<i', medt)[0] if len(medt) >= 4 else -1
            for tag, word in MGEF_FIELDS:
                sound = next((z(v) for t, v in fields if t == tag), '')
                if sound:
                    uses.append((sound.casefold(), f'MGEF.{tag}', label))
                elif 0 <= school < len(SCHOOLS):
                    # an effect without its own sound plays its school's (OpenMW 0.53 mwmechanics/spellcasting.cpp
                    # with the school's sounds of files/data-mw/scripts/omw/esmfallbacks.lua)
                    uses.append((f'{SCHOOLS[school]} {word}'.casefold(), f'MGEF.{tag} (the school\'s)', label))
        elif kind in ('SCPT', 'INFO'):
            text = next((v for t, v in fields if t == ('SCTX' if kind == 'SCPT' else 'BNAM')), b'')
            for func, sound in script_uses(text.decode('cp1252', 'replace')):
                uses.append((sound.casefold(), f'{kind}.{func}', label))
    return sounds, uses


def read_ini(data_files):
    """[(id casefold, kind, example)] of Morrowind.ini's values that name a sound record (kept when they do)."""
    from mwad.paths import child_ci
    path = child_ci(Path(data_files), 'Morrowind.ini', required=False)
    if path is None:
        path = child_ci(Path(data_files).parent, 'Morrowind.ini', required=True)
    out, section = [], ''
    for line in path.read_bytes().decode('cp1252', 'replace').splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1].strip()
        elif '=' in line and not line.startswith(';'):
            key, value = (p.strip() for p in line.split('=', 1))
            group = 'Weather' if section.startswith('Weather ') else section
            out.append((value.casefold(), 'INI.%s.%s' % (group, re.sub(r'\s*\d+$', ' N', key)), section))
    return out


def archive_files(data_files):
    """{path (lower case, forward slashes): read()} of every .nif and .kf: the archives in load order, then the loose
    files (which win)."""
    from mwad.audit import BSA
    from mwad.paths import child_ci
    files = {}
    for name in ARCHIVES:
        path = child_ci(Path(data_files), name, required=False)
        if path is None:
            continue
        bsa = BSA(path)
        for entry, info in bsa.entries.items():
            if entry.endswith(('.nif', '.kf')):
                files[entry] = (path, info['offset'], info['bytes'])
    meshes = child_ci(Path(data_files), 'Meshes', required=False)
    if meshes is not None:
        for p in meshes.rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.nif', '.kf'):
                files[p.relative_to(meshes.parent).as_posix().lower()] = (p, None, None)
    return files


def read_asset(where):
    path, offset, size = where
    if offset is None:
        return path.read_bytes()
    with path.open('rb') as f:
        f.seek(offset)
        return f.read(size)


KEY_RE = re.compile(rb'sound(?:gen)?\s*:', re.I)
PRINTABLE = frozenset(range(32, 127)) | {9, 10, 13}


def text_key_lines(raw):
    """The text keys' lines that hold 'sound:' or 'soundgen:' in a model or keyframe file: each key is a counted
    string (u32 length, then its bytes, NiTextKeyExtraData); a key may hold several lines."""
    out, seen = [], set()
    for m in KEY_RE.finditer(raw):
        p = m.start()
        for s in range(p, max(3, p - 512), -1):
            length = struct.unpack_from('<I', raw, s - 4)[0]
            if length > 512 or s + length < m.end() or s + length > len(raw):
                continue
            body = raw[s:s + length]
            if all(b in PRINTABLE for b in body):
                if s not in seen:
                    seen.add(s)
                    for line in body.decode('cp1252').replace('\r', '\n').split('\n'):
                        if KEY_RE.match(line.strip().encode('cp1252')):
                            out.append(line.strip())
                break
    return out


def read_animation_keys(data_files):
    """({sound id casefold: [files]}, {soundgen kind: [files]}) of every model and keyframe file's text keys."""
    files = archive_files(data_files)
    print(f'=== the animation keys: {len(files)} models and keyframe files ===', flush=True)
    sounds, gens = {}, {}
    for name in sorted(files):
        for line in text_key_lines(read_asset(files[name])):
            head, value = line.split(':', 1)
            value = value.strip()
            if not value:
                continue
            table = gens if head.strip().casefold() == 'soundgen' else sounds
            table.setdefault(value.casefold(), set()).add(name)
    return ({k: sorted(keyframes_only(v)) for k, v in sounds.items()},
            {k: sorted(keyframes_only(v)) for k, v in gens.items()})


def keyframes_only(names):
    """NAMES without a model whose keyframe file beside it carries the same key (the game plays an animated model's
    keys from its x<name>.kf; the model's own copy is the same key, counted once)."""
    out = set()
    for name in names:
        folder, _, base = name.rpartition('/')
        stem = base[:-4] if base.endswith('.nif') else None
        if stem is not None and {f'{folder}/x{stem}.kf', f'{folder}/{stem}.kf'} & set(names):
            continue
        out.add(name)
    return out


def cpp_literals(line):
    return re.findall(r'"((?:[^"\\\n]|\\.){0,64})"', line)


def lua_literals(line):
    return [m.group(2) for m in re.finditer(r'(["\'])((?:(?!\1)[^\\\n]){0,64})\1', line)]


def read_openmw(openmw, known):
    """[(id casefold, place)] of the places of OpenMW's game code that name a sound record by its id: a string
    constant of apps/openmw (C++) or of its Lua scripts (files/) equal to a record's id, and the school sounds the Lua
    fallbacks build ('<school> cast', ... 'Spell Failure <school>')."""
    openmw = Path(openmw)
    out = []
    # a name OpenMW completes: an item's kind with ' Up' or ' Down' (mwworld/store.cpp the weapon types' sound ids);
    # a prefix of the records it picks one of at random (Store<ESM::Sound>::searchRandom: 'WolfEquip' -> WolfEquip1 ...
    # WolfEquip5; the werewolf's refusal sounds, mwclass getWerewolfRefusalSoundId)
    stems = {}
    for ident in known:
        m = re.fullmatch(r'(.*?) (?:up|down)', ident)
        if m and m.group(1):
            stems.setdefault(m.group(1), []).append(ident)
    sources = sorted(p for p in (openmw / 'apps' / 'openmw').rglob('*') if p.suffix in ('.cpp', '.hpp'))
    luas = sorted((openmw / 'files').rglob('*.lua'))
    print(f'=== OpenMW: {len(sources)} sources, {len(luas)} Lua scripts ===', flush=True)
    for path in sources + luas:
        text = path.read_text(encoding='utf-8', errors='replace')
        rel = path.relative_to(openmw).as_posix()
        lua = path.suffix == '.lua'
        for number, line in enumerate(text.split('\n'), 1):
            stripped = line.split('--', 1)[0] if lua else line.split('//', 1)[0]
            for literal in (lua_literals(stripped) if lua else cpp_literals(stripped)):
                word = literal.casefold()
                if not word:
                    continue
                if re.search(r'searchRandom|RefusalSoundId', stripped):
                    out += [(ident, f'{rel}:{number}') for ident in sorted(known) if ident.startswith(word)]
                elif word in known:
                    out.append((word, f'{rel}:{number}'))
                elif word in stems:
                    out += [(ident, f'{rel}:{number}') for ident in sorted(stems[word])]
            if lua:
                for word in re.findall(r"school \.\. ' (area|bolt|cast|hit)'", stripped):
                    out += [(f'{s} {word}'.casefold(), f'{rel}:{number}') for s in SCHOOLS]
                if re.search(r"'Spell Failure ' \.\. school", stripped):
                    out += [(f'spell failure {s}'.casefold(), f'{rel}:{number}') for s in SCHOOLS]
    return out


def sound_files(data_files):
    """{path below Sound/ (lower case, forward slashes)} of the game's sound files."""
    from mwad.paths import child_ci
    root = child_ci(Path(data_files), 'Sound', required=False)
    if root is None:
        return set()
    return {p.relative_to(root).as_posix().lower() for p in root.rglob('*') if p.is_file()}


def has_file(name, present):
    stem = name.replace('\\', '/').lower()
    return stem in present or stem.rsplit('.', 1)[0] + '.mp3' in present


def census(data_files, openmw):
    sys.path.insert(0, str(ROOT / 'src'))
    sounds, uses = read_masters(data_files)
    uses += read_ini(data_files)
    anim_sounds, anim_gens = read_animation_keys(data_files)
    engine = read_openmw(openmw, set(sounds))
    present = sound_files(data_files)
    by_id = {k: {} for k in sounds}
    for ident, kind, example in uses:
        if ident in by_id:
            entry = by_id[ident].setdefault((kind, ''), {'kind': kind, 'count': 0, 'examples': set()})
            entry['count'] += 1
            entry['examples'].add(example)
    for ident, files in anim_sounds.items():
        for f in files:
            if ident in by_id:
                by_id[ident][('ANIM.sound', f)] = {'kind': 'ANIM.sound', 'where': f, 'count': 1, 'examples': set()}
    for ident, place in engine:
        if ident in by_id:
            by_id[ident][('OPENMW', place)] = {'kind': 'OPENMW', 'where': place, 'count': 1, 'examples': set()}
    records = []
    for key in sorted(sounds, key=lambda k: (k, sounds[k]['id'])):
        rec = dict(sounds[key])
        rec['has_file'] = has_file(rec['file'], present)
        users = []
        for (kind, where), u in sorted(by_id[key].items()):
            item = {'kind': kind, 'count': u['count']}
            if where:
                item['where'] = where
            if u['examples']:
                item['examples'] = sorted(u['examples'], key=str.casefold)[:EXAMPLES]
            users.append(item)
        rec['users'] = users
        records.append(rec)
    unknown = sorted({i for i, kind, _e in uses if i not in by_id and not kind.startswith('INI.')} |
                     {i for i in anim_sounds if i not in by_id})
    return {'format': CENSUS_FORMAT, 'masters': list(MASTERS), 'records': records,
            'soundgen_keys': {k: len(v) for k, v in sorted(anim_gens.items())},
            'unknown_ids': unknown}


# ---------------------------------------------------------------- the routes and the rows

def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def register_states(path=BUGS):
    return {b['id']: b.get('state', '') for b in load_json(path)}


def matches(matcher, rec, user):
    if matcher.get('kind') != user['kind']:
        return False
    if 'id' in matcher and matcher['id'].casefold() != rec['id'].casefold():
        return False
    if 'where' in matcher and not re.search(matcher['where'], user.get('where', ''), re.I):
        return False
    return True


def route_of(routes, rec, user):
    for route in routes:
        if any(matches(m, rec, user) for m in route['match']):
            return route
    return None


def anchor_line(anchor, root=ROOT):
    """(file, line) of an anchor [file, text], or None when the text is not in the file."""
    path = root / anchor[0]
    if not path.is_file():
        return None
    text = path.read_text(encoding='utf-8', errors='replace')
    at = text.find(anchor[1])
    if at < 0:
        return None
    return anchor[0], text.count('\n', 0, at) + 1


def row_state(states):
    game = [s for s in states if s in IN_GAME]
    if not states:
        return 'unused'
    if not game:
        return 'outside'
    playing = [s for s in game if s in ('plays', 'partial')]
    if len(playing) == len(game):
        return 'plays'
    return 'partly' if playing else 'missing'


def build(census_data, routes_data):
    """The rows: per record its uses with their route keys and its state; and per route the uses it covers."""
    routes = routes_data['routes']
    per_route = {r['key']: 0 for r in routes}
    rows, unmapped = [], []
    for rec in census_data['records']:
        uses, states = [], []
        for user in rec['users']:
            route = route_of(routes, rec, user)
            if route is None:
                unmapped.append((rec['id'], user))
                uses.append(dict(user, route=None))
                continue
            per_route[route['key']] += 1
            uses.append(dict(user, route=route['key']))
            if route['state'] != 'not-a-sound':
                states.append(route['state'])
        rows.append({'id': rec['id'], 'file': rec['file'], 'has_file': rec.get('has_file', True), 'uses': uses,
                     'state': row_state(states)})
    counts = {s: sum(r['state'] == s for r in rows) for s in ROW_STATES}
    return rows, per_route, unmapped, counts


def check_routes(routes_data, bugs=None, root=ROOT):
    """Problems of the routes file alone: its schema, its anchors, its register entries."""
    bugs = register_states() if bugs is None else bugs
    problems, keys = [], set()
    if routes_data.get('format') != ROUTES_FORMAT:
        return [f'{ROUTES.name}: not an {ROUTES_FORMAT} file']
    for r in routes_data.get('routes', []):
        key = r.get('key', '')
        if not key or key in keys:
            problems.append(f'route {key!r}: a key, once')
        keys.add(key)
        if r.get('state') not in STATES:
            problems.append(f'{key}: state {r.get("state")!r} is not one of {", ".join(STATES)}')
            continue
        if not r.get('event') or not r.get('match'):
            problems.append(f'{key}: an event and its matchers')
        for m in r.get('match', []):
            if not m.get('kind'):
                problems.append(f'{key}: a matcher without its kind: {m}')
        anchors = r.get('plays_at', [])
        if r['state'] in NEEDS_ANCHOR and not anchors:
            problems.append(f'{key}: {r["state"]} names the code that asks for the sound (plays_at)')
        for a in anchors:
            if not (isinstance(a, list) and len(a) == 2) or anchor_line(a, root) is None:
                problems.append(f'{key}: the anchor {a} is not in the code (the sound is no longer asked for there, '
                                f'or the code moved: name where it plays now)')
        for a in r.get('expect', []):
            if isinstance(a, list) and len(a) == 2 and anchor_line(a, root) is not None:
                problems.append(f'{key}: {r["state"]}, and its expected anchor {a} is in the code now: the table is '
                                f'stale (move it to plays_at and the state to plays)')
        regs = r.get('register', [])
        if r['state'] in NEEDS_REGISTER and not regs:
            problems.append(f'{key}: {r["state"]} names the open register entry that holds it')
        for reg in regs:
            state = bugs.get(reg)
            if state is None:
                problems.append(f'{key}: {reg} is not in the register')
            elif r['state'] in NEEDS_REGISTER and state != 'open':
                problems.append(f'{key}: its register entry {reg} is {state}: the sound plays now (state plays, '
                                f'with its anchor) or an open entry holds what is missing')
        if r['state'] in ('outside', 'not-a-sound') and not r.get('note'):
            problems.append(f'{key}: {r["state"]} says why in its note')
    return problems


def check(census_data=None, routes_data=None, page=PAGE, bugs=None, root=ROOT):
    census_data = load_json(CENSUS) if census_data is None else census_data
    routes_data = load_json(ROUTES) if routes_data is None else routes_data
    if census_data.get('format') != CENSUS_FORMAT or not census_data.get('records'):
        return [f'{CENSUS.name}: not an {CENSUS_FORMAT} file with its records']
    problems = check_routes(routes_data, bugs, root)
    if problems and any('a key, once' in p or 'is not one of' in p for p in problems):
        return problems
    rows, per_route, unmapped, _ = build(census_data, routes_data)
    for ident, user in unmapped:
        problems.append(f'{ident}: its use {user["kind"]} {user.get("where", "")} matches no route of {ROUTES.name}')
    for key, n in per_route.items():
        if not n:
            problems.append(f'route {key}: matches no use of the census (a stale route)')
    if page is not None:
        text = page.read_text(encoding='utf-8') if page.is_file() else ''
        for name, (start, end) in BLOCK.items():
            if normalized(render_block(name, census_data, routes_data, root)) not in normalized(text):
                problems.append(f'{page.name}: the {name} block is stale: run tools/sound_parity.py render')
    return problems


# ---------------------------------------------------------------- the page

KIND_TEXT = {
    'LIGH.SNAM': "a light's sound", 'DOOR.SNAM': "a door's opening sound", 'DOOR.ANAM': "a door's closing sound",
    'REGN.SNAM': "a region's ambient sound", 'OPENMW': 'OpenMW', 'ANIM.sound': 'an animation key',
}


def kind_text(kind):
    if kind in KIND_TEXT:
        return KIND_TEXT[kind]
    head, _, rest = kind.partition('.')
    if head == 'SNDG':
        return f'creature sound generator {rest}'
    if head == 'MGEF':
        return f'magic effect {rest}'
    if head == 'SCPT':
        return f'script {rest}'
    if head == 'INFO':
        return f'dialogue result {rest}'
    if head == 'INI':
        return f'Morrowind.ini {rest}'
    return kind


def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def anchor_text(a, root=ROOT):
    at = anchor_line(a, root)
    name = a[0].split('/')[-1]
    return f'{name}:{at[1]}' if at else f'{name} (not found)'


PLACES_SHOWN = 4


def short_place(where):
    """an OpenMW place without the tree's top folders: mwmechanics/character.cpp:2287, scripts/omw/ui.lua:146"""
    for head in ('apps/openmw/', 'files/data-mw/', 'files/data/'):
        if where.startswith(head):
            return where[len(head):]
    return where


def render_routes(census_data, routes_data, root=ROOT):
    rows, per_route, _, _ = build(census_data, routes_data)
    by_state = {s: sum(r['state'] == s for r in routes_data['routes']) for s in STATES}
    places = {r['key']: [] for r in routes_data['routes']}
    for row in rows:
        for u in row['uses']:
            if u['route'] and u.get('where') and short_place(u['where']) not in places[u['route']]:
                places[u['route']].append(short_place(u['where']))
    lines = [BLOCK['routes'][0], '',
             f"**{len(routes_data['routes'])} routes.** " + ', '.join(f'{s}: {n}' for s, n in by_state.items() if n) +
             '.', '',
             '| Route | The event | In the original | Where AmiWind plays it | State | Register |',
             '|---|---|---|---|---|---|']
    for r in routes_data['routes']:
        orig = []
        for m in r['match']:
            words = kind_text(m['kind'])
            if m.get('id'):
                words += f" '{m['id']}'"
            if words not in orig:
                orig.append(words)
        shown = places[r['key']]
        if shown:
            orig[-1] += ' (' + ', '.join(shown[:PLACES_SHOWN]) + \
                (f' and {len(shown) - PLACES_SHOWN} more' if len(shown) > PLACES_SHOWN else '') + ')'
        where = '; '.join(f'{anchor_text(a, root)} `{a[1]}`' for a in r.get('plays_at', [])) or 'MISSING'
        if r['state'] in ('outside', 'not-a-sound'):
            where = r.get('note', '')
        state = r['state'] + (f": {r['note']}" if r.get('note') and r['state'] not in ('outside', 'not-a-sound')
                              else '')
        lines.append(f"| `{r['key']}` | {cell(r['event'])} | {cell('; '.join(orig))} | {cell(where)} | "
                     f"{cell(state)} ({per_route[r['key']]} uses) | {', '.join(r.get('register', [])) or '-'} |")
    lines += ['', BLOCK['routes'][1]]
    return '\n'.join(lines)


def use_text(u):
    words = kind_text(u['kind'])
    if u.get('where'):
        words += ' ' + u['where']
    elif u.get('count', 1) > 1:
        words += f" x{u['count']}"
    return words


def render_records(census_data, routes_data, root=ROOT):
    rows, _, _, counts = build(census_data, routes_data)
    routes = {r['key']: r for r in routes_data['routes']}
    used = [r for r in rows if r['state'] != 'unused']
    lines = [BLOCK['records'][0], '',
             f"**{len(rows)} sound records, {len(used)} used.** Every use mapped to a route. Played: "
             f"{counts['plays']} (every use), partly: {counts['partly']}, missing: {counts['missing']}, only outside "
             f"the game: {counts['outside']}, unused: {counts['unused']}. The animation files' sound generator keys "
             f"(soundgen, which name no record): " +
             ', '.join(f'{k} {n}' for k, n in census_data.get('soundgen_keys', {}).items()) + '.', '',
             '| Sound | File | Used by (the original) | Route and state in AmiWind | Row |',
             '|---|---|---|---|---|']
    for r in rows:
        if r['state'] == 'unused':
            continue
        used_by = '; '.join(use_text(u) for u in r['uses'][:6]) + \
            (f'; {len(r["uses"]) - 6} more' if len(r['uses']) > 6 else '')
        route_keys = []
        for u in r['uses']:
            k = u['route']
            text = f"`{k}` {routes[k]['state']}" if k else 'NO ROUTE'
            if text not in route_keys:
                route_keys.append(text)
        lines.append(f"| {cell(r['id'])} | {cell(r['file'])}{'' if r['has_file'] else ' (no file)'} | "
                     f"{cell(used_by)} | {cell('; '.join(route_keys))} | {r['state']} |")
    unused = [r['id'] for r in rows if r['state'] == 'unused']
    lines += ['', f"Unused ({len(unused)}): " + (', '.join(cell(u) for u in unused) or 'none') + '.', '',
              BLOCK['records'][1]]
    return '\n'.join(lines)


def render_block(name, census_data, routes_data, root=ROOT):
    return (render_routes if name == 'routes' else render_records)(census_data, routes_data, root)


def normalized(text):
    return LINE_RE.sub(r'\1', text)


def write_page(census_data, routes_data, page=PAGE):
    text = page.read_text(encoding='utf-8')
    new = text
    for name, (start, end) in BLOCK.items():
        if start not in new or end not in new:
            raise RuntimeError(f'{page.name} has no {name} block ({start} ... {end})')
        head, rest = new.split(start, 1)
        _, tail = rest.split(end, 1)
        new = head + render_block(name, census_data, routes_data) + tail
    if new != text:
        page.write_text(new, encoding='utf-8', newline='\n')
        return True
    return False


# ---------------------------------------------------------------- the commands

def cmd_census(args):
    data = census(args.data_files, args.openmw)
    CENSUS.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    used = sum(bool(r['users']) for r in data['records'])
    print(f"sound_parity: {CENSUS.relative_to(ROOT).as_posix()} written: {len(data['records'])} records, {used} used, "
          f"{len(data['unknown_ids'])} ids named that are no record")
    return 0


def cmd_render(args):
    print('sound_parity: page ' + ('changed' if write_page(load_json(CENSUS), load_json(ROUTES)) else 'unchanged'))
    return 0


def cmd_check(args):
    problems = check(bugs=register_states(Path(args.bugs)) if args.bugs else None)
    for p in problems:
        print('sound_parity: ' + p)
    if problems:
        return 1
    _, _, _, counts = build(load_json(CENSUS), load_json(ROUTES))
    print('sound_parity: ok: ' + ', '.join(f'{s} {n}' for s, n in counts.items()))
    return 0


def cmd_show(args):
    census_data, routes_data = load_json(CENSUS), load_json(ROUTES)
    rows, _, _, _ = build(census_data, routes_data)
    for r in rows:
        if r['id'].casefold() == args.id.casefold():
            print(json.dumps(r, indent=1, ensure_ascii=False))
            return 0
    print(f'sound_parity: no sound record {args.id!r}')
    return 1


def cmd_unmapped(args):
    """The uses no route matches yet, grouped by kind (for writing the routes)."""
    rows, _, unmapped, _ = build(load_json(CENSUS), load_json(ROUTES))
    for ident, user in unmapped:
        print(f"{user['kind']}\t{ident}\t{user.get('where', '')}\t{user.get('count', 1)}\t"
              f"{', '.join(user.get('examples', []))}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    c = sub.add_parser('census')
    c.add_argument('--data-files', required=True)
    c.add_argument('--openmw', required=True)
    sub.add_parser('render')
    k = sub.add_parser('check')
    k.add_argument('--bugs', help='another register file (bugs.json) to read the entries from')
    sub.add_parser('unmapped')
    s = sub.add_parser('show')
    s.add_argument('id')
    args = parser.parse_args(argv)
    return {'census': cmd_census, 'render': cmd_render, 'check': cmd_check, 'show': cmd_show,
            'unmapped': cmd_unmapped}[args.command](args)


if __name__ == '__main__':
    sys.exit(main())
