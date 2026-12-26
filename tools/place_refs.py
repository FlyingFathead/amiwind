"""The references and maps of the macro library's place rows, read from the masters (tests/macros/place-refs.json).

A place row's `local X Y Z` is in the game's own units, as the HUD and the console print it (engine/aga/src/aw_hud.c:
LOCAL is the player's origin in the loaded map, GLOBAL that point in the master's units).

INTERIOR rows: the local is its reference's position in the master, less its room's recentre (tools/town_interiors.py
room_offsets), divided by 4 (town_interiors.SCALE; the converted room keeps the master's origin). The game's own line
settles it: Arrille (reference 331473, "Seyda Neen, Arrille's Tradehouse", placed at -257.1 -261.0 135.1 in
Morrowind.esm) printed "map tradehouse (Interior) at -64 -65 34" on the v0.0.75-dev4 image.

EXTERIOR rows (the outdoor rule, MACRO-PLACE-EXTERIOR-LOCAL-Z-75): one rule for every outdoor map, the engine's own
(engine/aga/src/aw_world.c AW_RegionSourceToWorld and AW_RegionWorldToSource): local = global / 4 - the map's origin,
z included. A town map's origin is its centre at a quarter, z 0 (tools/town_config.py handoff; Seyda Neen's centre
from tools/chim/seyda.py, its area config having no town block); an open-world frame's (vf and four digits, the
engine's AW_TerrainId) is its row of the image's world directory (world/regions.awr, AWR2, read as
tools/direct_start.py reads it), z 0 for the CHIM frames. Neither the cell's own corner or centre nor the global's z
is ever a local. A row's point is its reference's position when it names a ref (where the masters place it, or, for a
door placed in a room, the door's destination outside, where it brings the player), else its own global. The check
holds, within one unit (OUTDOOR_TOLERANCE):
  - a row's global to its reference's position;
  - a row's local to the rule from its point and its map's origin;
  - a row's grid cell ("x,y") to the cell that holds its point (8192 units a cell, rounded down, as the HUD names it).
A recorded macro's rows are the recording's own (tools/macro_library.py holds them to its .awr): left out, and named.
A base row's ref is its Morrowind.esm number; an expansion's own reference is numbered as the merged masters number
it (src/mwad/masters.py: the master's index times 2**22 plus its number), as the engine and the console print it; an
expansion row's ref below 2**22 is read as its stable id (tools/ref_identity.py, 2**20 a master) or its master's own
number (game_ref), as the interior rows name them.
The rows held are every entry's of the library (a macro, a session file, a stack) for the outdoor rule, and the
macros' for the interior rule (as before it).

--write keeps, in tests/macros/place-refs.json, every row's reference (interior and exterior), the masters' checksums,
the origin of every map an exterior row's local is in and the world directory's checksum; tests/test_macro_library.py
holds every row against it without the masters or an image. --check reads only the repo (that file, the town configs
and the macros) and prints every row off its rule; it exits 1 on one. --fix rewrites, from the masters and the rule,
the local and the cell of every row the check refuses for them (never a global off its reference: that row is a spot
near the reference, or a decision). --spot FILE:LINE splits a row that is a spot near its reference (a sighting, a path
grid point, a door's arrival beside another door) into the spot as written, without its ref and object, and the
reference's own row below it, written from the masters.

    python3 tools/place_refs.py --check
    python3 tools/place_refs.py --data-files DIR [--regions WORLD/regions.awr] [--spot FILE:LINE ...] [--fix]
                                [--write] [--check]
"""
import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from mwad.esm import GAME_MASTERS, records, subrecords  # noqa: E402
from mwad.masters import ADDON_KEY_STRIDE  # noqa: E402
from macro_library import SUFFIXES, parse_place  # noqa: E402
from ref_identity import NUMBER_BITS  # noqa: E402
from town_interiors import SCALE, room_offsets  # noqa: E402

OUT = ROOT / 'tests' / 'macros' / 'place-refs.json'
FORMAT = 'AmiWind place refs 2'
MASTERS = {'base': 'Morrowind.esm', 'tribunal': 'Tribunal.esm', 'bloodmoon': 'Bloodmoon.esm'}
ROW = re.compile(r'^#% place:\s*(.*)$')
KIND = re.compile(r'^#% kind:\s*(\S+)')
MOVE = re.compile(r'"([^"]+)"\s*->\s*PositionCell\s*,?\s*(-?[\d.]+)\s*,?\s*(-?[\d.]+)\s*,?\s*(-?[\d.]+)\s*,?\s*'
                  r'(-?[\d.]+)\s*,?\s*"([^"]+)"', re.I)
TOLERANCE = 0.26     # a row keeps one decimal; the rule's value rounds within 0.05, a row written whole within 0.5
OUTDOOR_TOLERANCE = 1.0   # the outdoor rule: a row more than one unit off its rule is refused
CELL_UNITS = 8192         # an exterior cell, in the master's units
GRID = re.compile(r'^(-?\d+),(-?\d+)$')
NUMBER = r'(-?\d+(?:\.\d+)?)'
WORD = r'(?:(?<=\s)|^)%s\s+'


# THE ROWS

def macro_rows(root=ROOT):
    """[(path relative to root, line number, place, the entry's kind)] of every place row of tests/macros: every entry
    of the library (macro_library.SUFFIXES: a macro, a session file, a stack)."""
    out = []
    for p in sorted((Path(root) / 'tests' / 'macros').rglob('*')):
        if p.suffix not in SUFFIXES or not p.is_file():
            continue
        lines = p.read_text(encoding='utf-8').splitlines()
        kind = next((m.group(1) for m in map(KIND.match, lines) if m), None)
        for no, line in enumerate(lines, 1):
            m = ROW.match(line)
            if m:
                out.append((p.relative_to(root).as_posix(), no, parse_place(m.group(1)), kind))
    return out


def interior_rows(root=ROOT):
    """[(path relative to root, line number, place)] of every interior place row of a macro with a ref and a local."""
    return [(f, no, pl) for f, no, pl, _ in macro_rows(root) if f.endswith('.awdbg')
            and pl.get('type') == 'interior' and pl.get('ref') is not None and pl.get('local') is not None]


def exterior_rows(root=ROOT):
    """[(path, line number, place)] of every exterior place row the outdoor rule holds: all but a recorded macro's."""
    return [(f, no, pl) for f, no, pl, kind in macro_rows(root) if pl.get('type') == 'exterior' and kind != 'recorded']


def recorded_rows(root=ROOT):
    """The exterior rows of recorded macros: the recording's own place, held to its .awr by tools/macro_library.py."""
    return [(f, no, pl) for f, no, pl, kind in macro_rows(root) if pl.get('type') == 'exterior' and kind == 'recorded']


# THE MAPS

def town_origins(root=ROOT):
    """{map: origin} of every town map: its centre at a quarter, z 0 (town_config.handoff)."""
    import town_config
    from chim import seyda
    out = {'seyda': [v * SCALE for v in seyda.centre()] + [0.0]}
    for row in town_config.load_registry(root)['towns']:
        if row['id'] == 'seyda':
            continue
        settings = town_config.load_settings(row['id'], root)
        name = row['id'] if row['id'] in town_config.FIXED_TOWNS else town_config.town_field(settings, 'map')
        out[name] = [float(v) for v in town_config.handoff(settings)[0]]
    return out


def read_directory(path):
    """({map: origin}, sha256) of an image's world directory (world/regions.awr, AWR2: its row count at 4, rows of 52
    bytes from 64, a name of 8 bytes and 11 floats each, the origin first; row N is map vfNNNN)."""
    raw = Path(path).read_bytes()
    if raw[:4] != b'AWR2':
        raise SystemExit('%s: not a world directory (AWR2)' % path)
    rows = {}
    for index in range(struct.unpack_from('<I', raw, 4)[0]):
        at = 64 + 52 * index
        stored = raw[at:at + 8].split(b'\0')[0].decode('ascii')
        if stored and stored != 'vf%04d' % index:
            raise SystemExit('%s: row %d is named %s' % (path, index, stored))
        rows['vf%04d' % index] = [round(v, 3) for v in struct.unpack_from('<3f', raw, at + 8)]
    return rows, hashlib.sha256(raw).hexdigest()


def map_origins(rows, directory, old, root=ROOT):
    """(origins, missing): an origin row for every map an exterior row's local is in (towns from their configs, the
    open-world frames from DIRECTORY, else as OLD's table holds them when it has them), and the maps with none."""
    towns = town_origins(root)
    held = {m['map']: m for m in old}
    out, missing = [], []
    for name in sorted({pl['map'] for _, _, pl in rows if pl.get('map') and pl.get('local') is not None}):
        if name in towns:
            out.append({'map': name, 'origin': towns[name], 'from': 'town'})
        elif directory is not None and name in directory:
            out.append({'map': name, 'origin': directory[name], 'from': 'world directory'})
        elif directory is None and held.get(name, {}).get('from') == 'world directory':
            out.append(held[name])
        else:
            missing.append(name)
    return out, missing


# THE MASTERS

def child_ci(folder, name):
    for p in Path(folder).iterdir():
        if p.name.lower() == name.lower():
            return p
    raise SystemExit('%s: no %s' % (folder, name))


def read_master(path, refs):
    """({ref: (cell, position)} of the wanted references, {(object id, cell): position} of every PositionCell)."""
    placed, moved = {}, {}
    for tag, _, payload in records(path.read_bytes()):
        if tag == 'CELL':
            name, cur = '', None
            for t, d in subrecords(payload):
                if t == 'NAME' and cur is None:
                    name = d.rstrip(b'\0').decode('latin-1')
                elif t == 'FRMR' and len(d) == 4:
                    cur = struct.unpack('<I', d)[0]
                elif t == 'DATA' and len(d) == 24 and cur in refs and cur not in placed:
                    placed[cur] = (name, [round(v, 1) for v in struct.unpack('<6f', d)[:3]])
        elif tag in ('INFO', 'SCPT'):
            for t, d in subrecords(payload):
                if t in ('BNAM', 'SCTX'):
                    for m in MOVE.finditer(d.decode('latin-1')):
                        moved[(m.group(1).casefold(), m.group(6).casefold())] = [float(m.group(k)) for k in (2, 3, 4)]
    return placed, moved


def read_world(data_files):
    """({ref: reference} of the merged masters, {master: sha256}): every reference numbered as src/mwad/masters.py
    numbers it, a later master's edit of a reference replacing it. A reference: its object, its master, the room it
    is placed in (None outdoors), its position, and a door's destination outside (DODT with no DNAM)."""
    world, sums = {}, {}
    for own in GAME_MASTERS:
        path = child_ci(data_files, own)
        raw = path.read_bytes()
        sums[own] = hashlib.sha256(raw).hexdigest()
        masts = []
        for tag, _, payload in records(raw):
            if tag == 'TES3':
                masts = [d.rstrip(b'\0').decode('latin-1') for t, d in subrecords(payload) if t == 'MAST']
            if tag != 'CELL':
                continue
            name, inside, cur = '', False, None
            for t, d in subrecords(payload):
                if t == 'FRMR' and len(d) == 4:
                    number = struct.unpack('<I', d)[0]
                    owner = own if number >> 24 == 0 else masts[(number >> 24) - 1]
                    index = next(i for i, m in enumerate(GAME_MASTERS) if m.casefold() == owner.casefold())
                    cur = index * ADDON_KEY_STRIDE + (number & 0xFFFFFF)
                    world[cur] = {'object': None, 'master': GAME_MASTERS[index], 'cell': name if inside else None,
                                  'position': None, 'door': None}
                elif cur is None:
                    if t == 'NAME':
                        name = d.rstrip(b'\0').decode('latin-1')
                    elif t == 'DATA' and len(d) == 12:
                        inside = bool(struct.unpack('<I', d[:4])[0] & 1)
                elif t == 'NAME' and world[cur]['object'] is None:
                    world[cur]['object'] = d.rstrip(b'\0').decode('latin-1')
                elif t == 'DATA' and len(d) == 24:
                    world[cur]['position'] = [round(v, 1) for v in struct.unpack('<6f', d)[:3]]
                elif t == 'DODT' and len(d) == 24:
                    world[cur]['door'] = [round(v, 1) for v in struct.unpack('<6f', d)[:3]]
                elif t == 'DNAM':
                    world[cur]['door_cell'] = d.rstrip(b'\0').decode('latin-1')
                elif t == 'DELE':
                    world[cur]['deleted'] = True
    return {k: v for k, v in world.items() if not v.get('deleted') and v['position'] is not None}, sums


def outdoor_entry(world, ref):
    """(entry, None) of an exterior row's reference: where the masters place it outdoors, or the destination outside
    of a door placed in a room; (None, why) when it has neither."""
    r = world.get(ref)
    if r is None:
        return None, 'the masters have no reference %d' % ref
    entry = {'ref': ref, 'object': r['object'], 'master': r['master']}
    if r['cell'] is None:
        return dict(entry, cell=cell_name(r['position']), position=r['position'], **{'from': 'placed'}), None
    if r['door'] is not None and not r.get('door_cell'):
        return dict(entry, cell=r['cell'], position=r['door'], **{'from': 'door'}), None
    return None, 'the masters place reference %d in "%s", and it leads nowhere outside' % (ref, r['cell'])


def collect(data_files, root=ROOT):
    """The interior rows' references: (rows, entries, game_data, missing)."""
    rows = interior_rows(root)
    games = sorted({pl.get('game', 'base') for _, _, pl in rows})
    entries, game_data, missing = {}, {}, []
    for game in games:
        path = child_ci(data_files, MASTERS[game])
        game_data[MASTERS[game]] = hashlib.sha256(path.read_bytes()).hexdigest()
        mine = [(f, no, pl) for f, no, pl in rows if pl.get('game', 'base') == game]
        placed, moved = read_master(path, {pl['ref'] for _, _, pl in mine})
        for f, no, pl in mine:
            ref, cell = pl['ref'], pl.get('cell', '')
            key = '%d %s' % (ref, cell)
            if ref in placed and placed[ref][0].casefold() == cell.casefold():
                entries[key] = {'ref': ref, 'cell': placed[ref][0], 'position': placed[ref][1], 'from': 'placed',
                                'master': MASTERS[game]}
            elif (str(pl.get('object', '')).casefold(), cell.casefold()) in moved:
                entries[key] = {'ref': ref, 'cell': cell, 'from': 'PositionCell', 'master': MASTERS[game],
                                'position': moved[(str(pl['object']).casefold(), cell.casefold())]}
            else:
                missing.append('%s:%d ref %d in "%s": the master places it in %s, and nothing moves it there' % (
                    f, no, ref, cell, '"%s"' % placed[ref][0] if ref in placed else 'no cell'))
    return rows, entries, game_data, missing


def game_ref(pl):
    """The game's number of a row's ref (the merged masters', src/mwad/masters.py: the master's index times 2**22 plus
    its number). An expansion row's ref below 2**22 is its stable id when it is its master's index times 2**20 plus
    its number (tools/ref_identity.py: Erlendr's stone, Bloodmoon.esm's 13916, is 2111068 there and the game's
    8402524), else its master's own number (Apelles Matius, reference 7294 of Tribunal.esm, is the game's 4201598),
    as the interior rows name them."""
    ref, game = pl.get('ref'), pl.get('game', 'base')
    if ref is None or ref >= ADDON_KEY_STRIDE or game not in MASTERS:
        return ref
    index = GAME_MASTERS.index(MASTERS[game])
    if index and ref >> NUMBER_BITS == index:
        ref -= index << NUMBER_BITS
    return index * ADDON_KEY_STRIDE + ref


def collect_exterior(rows, world):
    """({the game's ref: entry}, missing) of every exterior row that names a ref."""
    entries, missing = {}, []
    for f, no, pl in rows:
        if pl.get('ref') is None or game_ref(pl) in entries:
            continue
        entry, why = outdoor_entry(world, game_ref(pl))
        if entry is None:
            missing.append('%s:%d: %s' % (f, no, why))
        else:
            entries[game_ref(pl)] = entry
    return entries, missing


# THE RULES

def expected(entry, offsets):
    o = offsets.get(entry['cell'].casefold(), [0, 0, 0])
    return [(entry['position'][k] - o[k]) * SCALE for k in range(3)]


def off_rule(rows, entries, offsets):
    out = []
    for f, no, pl in rows:
        e = entries.get('%d %s' % (pl['ref'], pl.get('cell', '')))
        if e is None:
            out.append('%s:%d ref %d: not in %s' % (f, no, pl['ref'], OUT.name))
            continue
        want = expected(e, offsets)
        if any(abs(pl['local'][k] - want[k]) > TOLERANCE for k in range(3)):
            out.append('%s:%d ref %d "%s": local %s, the rule %s' % (
                f, no, pl['ref'], e['cell'], ' '.join(str(v) for v in pl['local']),
                ' '.join('%.1f' % v for v in want)))
    return out


def nums(values):
    return ' '.join(fmt(v) for v in values)


def fmt(v):
    text = '%.1f' % v
    return '0.0' if text == '-0.0' else text


def cell_of(point):
    return (math.floor(point[0] / CELL_UNITS), math.floor(point[1] / CELL_UNITS))


def cell_name(point):
    return '%d,%d' % cell_of(point)


def outdoor_local(point, origin):
    """The engine's rule (aw_world.c AW_RegionSourceToWorld): a quarter of the master's point less the map's origin."""
    return [point[k] * SCALE - origin[k] for k in range(3)]


def outdoor_problems(rows, doc):
    """[(file, line, place, kind, message, the value the rule gives)] of every exterior row off the outdoor rule;
    kind is ref (not held), map (no origin), reference (the row away from its reference: no further check), local
    or cell."""
    refs = {e['ref']: e for e in doc.get('exterior', [])}
    origins = {m['map']: m['origin'] for m in doc.get('maps', {}).get('origins', [])}
    out = []
    for f, no, pl in rows:
        where, ref, name = '%s:%d' % (f, no), pl.get('ref'), pl.get('map')
        e = refs.get(game_ref(pl)) if ref is not None else None
        if ref is not None and e is None:
            out.append((f, no, pl, 'ref', '%s ref %d: not in %s' % (where, ref, OUT.name), None))
            continue
        origin = origins.get(name) if name else None
        if name and pl.get('local') is not None and origin is None:
            out.append((f, no, pl, 'map', '%s map %s: no origin in %s' % (where, name, OUT.name), None))
            continue
        if e is not None:
            # a row away from its reference is a spot near it (--spot) or a decision; --fix never moves it
            how = ('where the masters place it' if e['from'] == 'placed'
                   else 'the destination of its door in "%s"' % e['cell'])
            if pl.get('global') is not None:
                away = any(abs(pl['global'][k] - e['position'][k]) > OUTDOOR_TOLERANCE for k in range(3))
                words = 'global %s, its reference %s (%s)' % (nums(pl['global']), nums(e['position']), how)
            elif pl.get('local') is not None and origin is not None:
                want = outdoor_local(e['position'], origin)
                away = any(abs(pl['local'][k] - want[k]) > OUTDOOR_TOLERANCE for k in range(3))
                words = 'map %s: local %s, its reference %s (%s) at the rule %s' % (
                    name, nums(pl['local']), nums(e['position']), how, nums(want))
            else:
                away = False
            if away:
                out.append((f, no, pl, 'reference', '%s ref %d %s: %s' % (where, ref, e['object'], words),
                            e['position']))
                continue
        point = e['position'] if e is not None else pl.get('global')
        if origin is not None and pl.get('local') is not None:
            if point is None:
                point = [(pl['local'][k] + origin[k]) / SCALE for k in range(3)]
            else:
                want = outdoor_local(point, origin)
                if any(abs(pl['local'][k] - want[k]) > OUTDOOR_TOLERANCE for k in range(3)):
                    out.append((f, no, pl, 'local', '%s %smap %s: local %s, the rule %s (%s %s at a quarter, less '
                                'the origin %s)' % (where, 'ref %d %s, ' % (ref, e['object']) if e else '', name,
                                                    nums(pl['local']), nums(want),
                                                    'its reference' if e else 'its global', nums(point),
                                                    nums(origin)), want))
        grid = GRID.match(pl.get('cell') or '')
        if grid and point is not None and (int(grid.group(1)), int(grid.group(2))) != cell_of(point):
            out.append((f, no, pl, 'cell', '%s%s: cell "%s", its point %s lies in "%s"' % (
                where, ' ref %d %s' % (ref, e['object']) if e else '', pl['cell'], nums(point), cell_name(point)),
                cell_of(point)))
    return out


def outdoor_off(rows, doc):
    """The words of every exterior row off the outdoor rule (outdoor_problems)."""
    return [p[4] for p in outdoor_problems(rows, doc)]


def town_origins_off(doc, root=ROOT):
    """Every town map whose origin in DOC is not its config's (town_origins)."""
    towns = town_origins(root)
    return ['map %s: origin %s in %s, its town config %s' % (m['map'], nums(m['origin']), OUT.name,
                                                               nums(towns.get(m['map'], [])) or 'none')
            for m in doc.get('maps', {}).get('origins', []) if m['from'] == 'town'
            and (m['map'] not in towns or any(abs(a - b) > 1e-6 for a, b in zip(m['origin'], towns[m['map']])))]


# THE REWRITES

def set_triple(text, word, values):
    new, n = re.subn(WORD % word + r'%s\s+%s\s+%s' % (NUMBER, NUMBER, NUMBER), word + ' ' + nums(values), text,
                     count=1)
    if n != 1:
        raise SystemExit('no %s X Y Z in: %s' % (word, text))
    return new


def set_cell(text, cell):
    new, n = re.subn(WORD % 'cell' + r'"-?\d+,-?\d+"', 'cell "%d,%d"' % tuple(cell), text, count=1)
    if n != 1:
        raise SystemExit('no cell "x,y" in: %s' % text)
    return new


def edit_lines(root, f, change):
    """Rewrite file F (relative to root) with change(lines) -> lines, keeping its line ends."""
    path = Path(root) / f
    lines = path.read_text(encoding='utf-8').split('\n')
    path.write_text('\n'.join(change(lines)), encoding='utf-8', newline='')


def fix_rows(problems, root=ROOT):
    """Rewrite the local and the cell of every row PROBLEMS refuses for them; [(file, line, old, new)]."""
    edits, done = {}, []
    for f, no, _, kind, _, want in problems:
        if kind in ('local', 'cell'):
            edits.setdefault(f, {}).setdefault(no, []).append((kind, want))
    for f, rows in sorted(edits.items()):
        def change(lines, rows=rows, f=f):
            for no, fixes in sorted(rows.items()):
                old = line = lines[no - 1]
                for kind, want in fixes:
                    line = set_triple(line, 'local', want) if kind == 'local' else set_cell(line, want)
                lines[no - 1] = line
                done.append((f, no, old.rstrip('\r'), line.rstrip('\r')))
            return lines
        edit_lines(root, f, change)
    return done


def reference_row(pl, text, entry, origins):
    """The reference's own place row: the row's map and game, the reference's cell, its local by the rule, its global,
    its ref and the row's object words; the row's region when the reference lies in the row's cell."""
    point, parts = entry['position'], []
    if pl.get('map'):
        parts.append('map %s' % pl['map'])
    parts.append('exterior')
    if pl.get('game'):
        parts.append(pl['game'])
    parts.append('cell "%s"' % cell_name(point))
    region = re.search(WORD % 'region' + r'"[^"]*"', text)
    spot = pl.get('global') or ([(pl['local'][k] + origins[pl['map']][k]) / SCALE for k in range(3)]
                                if pl.get('local') is not None and pl.get('map') in origins else None)
    if region and spot is not None and cell_of(spot) == cell_of(point):
        parts.append(region.group(0).strip())
    if pl.get('map') in origins:
        parts.append('local %s' % nums(outdoor_local(point, origins[pl['map']])))
    parts.append('global %s' % nums(point))
    parts.append('ref %d' % pl['ref'])
    obj = re.search(WORD % 'object' + r'("[^"]*"|\S+)', text)
    parts.append(obj.group(0).strip() if obj else 'object %s' % entry['object'])
    return '#% place: ' + ' '.join(parts)


def split_spots(specs, entries, origins, root=ROOT):
    """Split each FILE:LINE row of SPECS (a spot near its reference) into the spot, without its ref and object, and
    the reference's own row below it; [(file, line, old, spot, reference row)]."""
    by_file, done = {}, []
    for spec in specs:
        f, _, no = spec.rpartition(':')
        by_file.setdefault(f, []).append(int(no))
    for f, lines_no in sorted(by_file.items()):
        def change(lines, lines_no=lines_no, f=f):
            for no in sorted(set(lines_no), reverse=True):
                text = lines[no - 1].rstrip('\r')
                end = lines[no - 1][len(text):]
                m = ROW.match(text)
                pl = parse_place(m.group(1)) if m else {}
                if pl.get('type') != 'exterior' or game_ref(pl) not in entries:
                    raise SystemExit('%s:%d: no exterior row with a reference the masters hold' % (f, no))
                spot = re.sub(r'\s+ref\s+\d+', '', text, count=1)
                spot = re.sub(r'\s+object\s+("[^"]*"|\S+)', '', spot, count=1)
                own = reference_row(pl, m.group(1), entries[game_ref(pl)], origins)
                lines[no - 1:no] = [spot + end, own + end]
                done.append((f, no, text, spot, own))
            return lines
        edit_lines(root, f, change)
    return sorted(done)


# THE TOOL

def build_doc(entries, game_data, exterior, origins, directory):
    return {'about': 'The references and maps of the place rows of tests/macros, read from the masters by '
                     'tools/place_refs.py. refs: every interior row\'s reference, where the master places it or where '
                     'a PositionCell moves it into the row\'s room; an interior row\'s local is that position less '
                     'its room\'s recentre, divided by 4. exterior: every exterior row\'s reference, where the masters '
                     'place it outdoors or, for a door placed in a room, its destination outside (numbered as the '
                     'merged masters number it). maps: the origin of every map an exterior row\'s local is in, a '
                     'town\'s centre at a quarter or its row of the image\'s world directory; an exterior row\'s '
                     'local is its point at a quarter less that origin (tests/test_macro_library.py).',
            'format': FORMAT, 'game_data': game_data,
            'generator': 'tools/place_refs.py --data-files DIR --regions WORLD/regions.awr --write',
            'maps': {'directory': directory, 'origins': origins},
            'refs': [entries[k] for k in sorted(entries, key=lambda k: (int(k.split()[0]), k))],
            'exterior': [exterior[k] for k in sorted(exterior)]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-files', type=Path, help='the folder that holds the masters (for --write, --fix, --spot)')
    ap.add_argument('--regions', type=Path, help='an image\'s world/regions.awr: the open-world frames\' origins; '
                    'without it --write keeps the origins %s holds' % OUT.name)
    ap.add_argument('--write', action='store_true', help='write %s' % OUT.relative_to(ROOT).as_posix())
    ap.add_argument('--fix', action='store_true', help='rewrite the local and the cell of every row refused for them')
    ap.add_argument('--spot', action='append', default=[], metavar='FILE:LINE',
                    help='split a row that is a spot near its reference into the spot and the reference\'s own row')
    ap.add_argument('--check', action='store_true', help='print every row off its rule; exit 1 on one')
    args = ap.parse_args()
    if (args.write or args.fix or args.spot or args.regions) and args.data_files is None:
        ap.error('--write, --fix, --spot and --regions need --data-files')
    if args.data_files is None and not args.check:
        ap.error('nothing to do: --check, or --data-files with --write, --fix or --spot')
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.is_file() else {}
    missing = []
    if args.data_files is not None:
        world, sums = read_world(args.data_files)
        directory = read_directory(args.regions) if args.regions else None
        held = old.get('maps', {}) if old.get('format') == FORMAT else {}
        origins, no_origin = map_origins(exterior_rows(), directory[0] if directory else None,
                                         held.get('origins', []))
        table = {m['map']: m['origin'] for m in origins}
        if args.spot:
            entries, _ = collect_exterior([(s, 0, pl) for s, pl in spot_rows(args.spot)], world)
            for f, no, text, spot, own in split_spots(args.spot, entries, table):
                print('SPOT %s:%d\n  was  %s\n  spot %s\n  ref  %s' % (f, no, text, spot, own))
        rows, entries, game_data, missing = collect(args.data_files)
        exterior, missing_ext = collect_exterior(exterior_rows(), world)
        missing += missing_ext
        missing += ['map %s: no origin (a town config or --regions)' % m for m in no_origin]
        game_data = dict(sorted(dict(game_data, **sums).items()))
        doc = build_doc(entries, game_data, exterior, origins,
                        {'sha256': directory[1], 'rows': len(directory[0])} if directory else held.get('directory'))
        if args.fix:
            for f, no, was, now in fix_rows(outdoor_problems(exterior_rows(), doc)):
                print('FIXED %s:%d\n  was %s\n  now %s' % (f, no, was, now))
        if args.write:
            OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
            print('wrote %s: %d interior and %d exterior references, %d map origins' % (
                OUT.relative_to(ROOT).as_posix(), len(entries), len(exterior), len(origins)))
    else:
        doc = old
    for m in missing:
        print('NO PLACE', m)
    if doc.get('format') != FORMAT:
        print('OFF THE RULE %s is not "%s": run --write' % (OUT.name, FORMAT))
        return 1
    inside = off_rule(interior_rows(), {'%d %s' % (e['ref'], e['cell']): e for e in doc['refs']}, room_offsets())
    outside = outdoor_off(exterior_rows(), doc) + town_origins_off(doc)
    for b in inside + outside:
        print('OFF THE RULE', b)
    if args.check:
        left = recorded_rows()
        for f, no, _ in left:
            print('LEFT TO ITS RECORDING %s:%d (a recorded macro\'s place is its .awr\'s)' % (f, no))
        print('%d interior rows: %d off the rule; %d exterior rows: %d off the rule, %d left to their recording; '
              '%d without a place' % (len(interior_rows()), len(inside), len(exterior_rows()), len(outside),
                                      len(left), len(missing)))
        return 1 if inside or outside or missing else 0
    return 1 if missing else 0


def spot_rows(specs, root=ROOT):
    """[(spec, place)] of the rows --spot names."""
    out = []
    for spec in specs:
        f, _, no = spec.rpartition(':')
        lines = (Path(root) / f).read_text(encoding='utf-8').splitlines()
        m = ROW.match(lines[int(no) - 1]) if no.isdigit() and 0 < int(no) <= len(lines) else None
        pl = parse_place(m.group(1)) if m else {}
        if pl.get('ref') is None:
            raise SystemExit('%s: no place row with a ref' % spec)
        out.append((spec, pl))
    return out


if __name__ == '__main__':
    sys.exit(main())
