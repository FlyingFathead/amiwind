# SPDX-License-Identifier: GPL-3.0-only
"""The levelled creature points' run-time path (v0.0.76, SOL-ACTORS-860-DEFERRED-76): the image step's check that
every levelled creature reference a frame defers to the actor table can be rolled by the engine when its cell loads,
and that every levelled list the table holds gives what the original's list gives. The actor spec check
(tools/actor_spec_check.py) runs it in the image step after the stores of frames are installed; a failure stops the
image step.

The region frames and the stores of frames (Solstheim's, its sea's, Mournhold's districts) place their people and
creatures in their frame maps but defer every levelled creature reference to the actor table
(tools/chim/region_actors.py plan_frame): the engine rolls it at the player's level when its cell joins the type 1
window, or when its frame is the one the map started on (engine/aga/src/aw_actors.c TableJoinKinds, HomeJoin). A
build's log reads "860 deferred" for Solstheim; this check says, part by part, whether each of them has that path:

  settings  the image's default-game.cfg leaves the actor table on ("chim actors table 1") and the window on ("chim
            crossing 1"): without the table no levelled point is rolled; without the window no region frame's cell
            joins (chim_chunks.c WindowBegin), the home frame's included
  record    the table holds the reference (key: its number & 0xFFFFFF) in its own cell, as a levelled base whose list
            is in the table's list section
  map       a row of the image's open-world rows files names a map for the cell (aw_world.c AW_CellMap: the cell's
            centre inside the row's core), so chim_chunks.c SlotJoin hands the cell to the actor join
  window    the frame of its store that holds the cell fits the window (chim_chunks.c WindowFits and WindowBegin: one
            cell, centred on it, its chunks on the cell lattice, its chunks times the window's 4 slots within
            CHIM_MAX_CHUNKS), so it can be the window's home (HomeJoin) and a slot beside a home of its layout
  list      the list the record names gives what the original's list gives (list_verdict)

The list part is judged for every list of the table (the rooms' 'aw_levelled' entities and the lists the engine rolls
by their id use the same section), entry by entry against the game data: an entry naming a creature or a person must
be a base of that record with a model in this build (a person too: OpenMW 0.51 mwmechanics/levelledlist.cpp
getLevelledItem returns any record that is not a list, mwclass/creaturelevlist.cpp places it), an entry naming a list
that list, and only an entry naming no record of the game data may give nothing ("ignoring nonexistent item"). Before
v0.0.76 every entry naming a person gave nothing (Bloodmoon's reavers, smugglers, berserkers, fryse hags and wilderness
werewolves: 226 outdoor points of Solstheim that could give nobody) and no check said so.

Reads stored outputs only (the image, the run's CHIM world stage), seconds:
  python3 tools/chim/levelled_paths.py RUN_DIR --data-files DIR [--json OUT]     exit 1 on a failure
"""
import argparse
import collections
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: tools/mwad.py is a command, src/mwad the package
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import engine_limits as EL              # noqa: E402
from chim import actors as A            # noqa: E402
from chim import format as F            # noqa: E402

# the engine's own values, read from its header (engine/aga/src/chim/chim_local.h)
CELL_UNITS = EL.define('chim/chim_local.h', 'CHIM_CELL_UNITS')        # map units per exterior cell
WINDOW_SLOTS = EL.define('chim/chim_local.h', 'CHIM_WINDOW_SLOTS')    # frames the window holds
MAX_CHUNKS = EL.define('chim/chim_local.h', 'CHIM_MAX_CHUNKS')        # chunks the window's frames may hold
CONFIG = 'default-game.cfg'      # the image's shipped settings
REGION_RECORD = 'chim-region-actors.json'      # tools/build_aga.py: the region frames' actor records
STORE_RECORD = 'chim-layer-stores.json'        # tools/build_aga.py: the stores of frames (tools/chim/layer_stores.py)
BASE_STORE = 'chim'
BASE_WORLD = ('chim-world', 'chim')            # the run's CHIM world stage: the region frames (world_seams.STORES)
FRAME_ID = re.compile(r'rc([mp])(\d+)_([mp])(\d+)$')     # chim.regions.frame_id
LEVELS = (1, 10, 30)             # the player levels the expected spawns are reported at
SHOWN = 12
NOTHING = 0xFFFF


def frame_cell(frame_id):
    """The cell of a region frame id ('rcm12_p3' = (-12, 3)), the inverse of chim.regions.frame_id; None otherwise."""
    m = FRAME_ID.match(frame_id or '')
    if not m:
        return None
    return ((-1 if m.group(1) == 'm' else 1) * int(m.group(2)), (-1 if m.group(3) == 'm' else 1) * int(m.group(4)))


def deferred_rows(image):
    """[(store, (cells), reference number, list id)] of every levelled reference the frames of IMAGE (the image step's
    folder) defer to the actor table: the region frames' records (chim-region-actors.json; a record of an older run
    names its cell only by its frame id) and the stores of frames' maps (chim-layer-stores.json, each map its cell)."""
    image = Path(image)
    out = []
    path = image / REGION_RECORD
    if path.is_file():
        for rec in json.loads(path.read_text(encoding='utf-8')).get('frames') or ():
            cells = tuple(tuple(c) for c in rec.get('cells') or ()) or \
                tuple(c for c in [frame_cell(rec.get('frame'))] if c is not None)
            for d in rec.get('deferred') or ():
                out.append((BASE_STORE, cells, int(d['reference']), d['id'].casefold()))
    path = image / STORE_RECORD
    if path.is_file():
        for store in json.loads(path.read_text(encoding='utf-8')):
            if not isinstance(store, dict):
                continue
            for m in store.get('maps') or ():
                actors = m.get('actors') or {}
                cells = tuple(tuple(c) for c in actors.get('cells') or ()) or \
                    tuple(tuple(c) for c in [m.get('cell')] if c is not None)
                for d in actors.get('deferred') or ():
                    out.append((store.get('store'), cells, int(d['reference']), d['id'].casefold()))
    return out


def settings(id1):
    """{'table': the actor table on, 'crossing': the type 1 window on} as the image's default-game.cfg leaves them,
    the last line winning: "chim actors table N" read with the engine's atoi ("on" is 0), "chim crossing 0|1" only in
    that exact form (chim_world.c; anything else prints the usage and changes nothing)."""
    out = {'table': False, 'crossing': False}
    path = Path(id1) / CONFIG
    text = path.read_text(encoding='latin-1') if path.is_file() else ''
    for line in text.splitlines():
        words = line.split('//', 1)[0].split()
        if words[:3] == ['chim', 'actors', 'table'] and len(words) == 4:
            digits = re.match(r'[+-]?\d+', words[3])
            out['table'] = bool(digits and int(digits.group(0)))
        elif words[:2] == ['chim', 'crossing'] and len(words) == 3 and words[2] in ('0', '1'):
            out['crossing'] = words[2] == '1'
    return out


def directory_rows(raw):
    """[(name, origin (x, y, z), core (x0, y0, x1, y1))] of an open-world rows file: AWR2 (world/regions.awr, a 64-byte
    header) or AWS1 (a layer's rows file, an 8-byte header), 52 bytes a row (aw_world.c read_row)."""
    if raw[:4] == b'AWR2':
        head = 64
    elif raw[:4] == b'AWS1':
        head = 8
    else:
        raise ValueError('not an open-world rows file (AWR2 or AWS1)')
    count = struct.unpack_from('<I', raw, 4)[0]
    if len(raw) != head + 52 * count:
        raise ValueError('open-world rows file length does not match its %d rows' % count)
    return [(raw[head + 52 * i:head + 52 * i + 8].split(b'\0')[0].decode('ascii', 'replace'),
             struct.unpack_from('<3f', raw, head + 52 * i + 8), struct.unpack_from('<4f', raw, head + 52 * i + 20))
            for i in range(count)]


def image_rows(id1):
    """Every row of the image's open-world rows files (world/regions.awr, then the layers' world/regions-*.awr in name
    order: the one table aw_world.c reads)."""
    world = Path(id1) / 'world'
    files = [world / 'regions.awr'] + sorted(p for p in world.glob('regions-*.awr'))
    return [row for p in files if p.is_file() for row in directory_rows(p.read_bytes())]


def cell_map(cell, rows):
    """The map AW_CellMap gives cell CELL (the first row whose core holds the cell's centre, in map units), or None."""
    x = (cell[0] + 0.5) * CELL_UNITS
    y = (cell[1] + 0.5) * CELL_UNITS
    for name, origin, core in rows:
        px, py = x - origin[0], y - origin[1]
        if core[0] <= px <= core[2] and core[1] <= py <= core[3]:
            return name
    return None


def frame_layouts(root):
    """{cell: layout} of every frame of the CHIM world ROOT (its world.cwi): the frame block (chim.format read_frame's
    first fields) and its chunk count; {} without a world there."""
    from chim import reach  # noqa: F401 (reads world formats 0.8 to 0.11, as frame_map.py does)
    from chim import placement_light  # noqa: F401 (reads world format 0.12)
    from chim import room_records  # noqa: F401 (reads world format 0.13)
    index = Path(root) / 'world.cwi'
    if not index.is_file():
        return {}
    _settings, files, _models, _textures = F.read_index(index.read_bytes())
    out = {}
    for f in files:
        if f['kind'] != b'FRAM':
            continue
        with open(Path(root) / f['path'], 'rb') as fh:
            head = fh.read(F.HEADER.size + F.FRAME_BLOCK.size)
        count = F.HEADER.unpack_from(head)[5]
        v = F.FRAME_BLOCK.unpack_from(head, F.HEADER.size)
        out[(v[0], v[1])] = {'cell': (v[0], v[1]), 'centre': (v[2], v[3]), 'low': (v[4], v[5]), 'grain': v[6],
                             'nx': v[7], 'ny': v[8], 'sector_chunks': v[9], 'count': count}
    return out


def window_fits(f):
    """chim_chunks.c WindowFits and WindowBegin's size test: the frame can be the window's home or a slot."""
    return (f['grain'] > 0 and CELL_UNITS % f['grain'] == 0 and f['nx'] == f['ny'] and
            f['nx'] * f['grain'] > CELL_UNITS and
            f['centre'][0] == f['cell'][0] * 4.0 * CELL_UNITS + 2.0 * CELL_UNITS and
            f['centre'][1] == f['cell'][1] * 4.0 * CELL_UNITS + 2.0 * CELL_UNITS and
            f['count'] * WINDOW_SLOTS <= MAX_CHUNKS)


def window_problem(cell, layouts):
    """Why the frame of CELL can never hold the window (None: it can be its home, so HomeJoin rolls the cell's points
    when a map starts there, and a slot beside a home of its layout, SameLayout). A neighbour of another layout (a town
    frame) only does not join beside it: the crossing there is a level change, and the cell's own points still roll."""
    f = layouts.get(tuple(cell))
    if f is None:
        return 'no frame of its store holds the cell'
    if not window_fits(f):
        return 'its frame cannot hold the window (not one cell centred on it, or over the window\'s chunks)'
    return None


def table_list_ids(tables, table_bytes):
    """{table list index: the game's list id, or (chim.actors.PLACED, creature id) for a room's placed creature} of the
    actor table TABLE_BYTES written from master_tables TABLES: the builder's own order for the lists the references use
    (chim.actors.table_list_order), then every levelled base (its id's hash: the scaled copies and the named lists) and
    every list inside a mapped list (its entry's id)."""
    refs, lists, creatures, _scales, room_roots, placed = tables[:6]
    placed = sorted({p.casefold() for p in placed} & set(creatures))
    lists = A.with_placed(lists, placed)
    out = dict(enumerate(A.table_list_order(lists, refs, room_roots, placed)))
    _head, _cells, _records, bases, _text = A.read_table(table_bytes)
    table_lists = A.read_lists(table_bytes) or []
    by_hash = {A.fnv(lid): lid for lid in lists if isinstance(lid, str)}
    for b in bases:
        if b['kind'] == A.KINDS['LEVC'] and b.get('list') is not None and b['hash'] in by_hash:
            out.setdefault(b['list'], by_hash[b['hash']])
    todo = list(out)
    while todo:
        i = todo.pop()
        lid = out[i]
        if i >= len(table_lists) or lid not in lists:
            continue
        for (entry, _lv), (_tlv, t) in zip(lists[lid][2], table_lists[i][2]):
            if t != NOTHING and t & A.NESTED and (t & 0x7FFF) not in out and entry in lists:
                out[t & 0x7FFF] = entry
                todo.append(t & 0x7FFF)
    return out, lists, bases, table_lists


def list_verdict(tables, table_bytes):
    """(report, [failure lines]) of every list of the actor table against the game data's list, entry by entry."""
    _refs, _lists, creatures, *rest = tables
    people = set(rest[6]) if len(rest) > 6 else set()
    creatures = set(creatures)
    ids, lists, bases, table_lists = table_list_ids(tables, table_bytes)
    counts = collections.Counter()
    bad = collections.defaultdict(list)
    for i, (chance, flags, entries) in enumerate(table_lists):
        lid = ids.get(i)
        if lid is None or lid not in lists:
            bad['a list of the table no list of the game data matches'].append('list %d' % i)
            continue
        counts['lists'] += 1
        o_flags, o_chance, o_entries = lists[lid]
        name = lid if isinstance(lid, str) else '%s (placed in a room)' % lid[1]
        if len(o_entries) != len(entries) or chance != o_chance or flags != o_flags & 0xFF:
            bad['a list whose entries, chance of nothing or flags differ from the game data\'s'].append(name)
            continue
        for (entry, level), (t_level, t) in zip(o_entries, entries):
            counts['entries'] += 1
            where = '%s > %s' % (name, entry)
            if t_level != min(level, 0xFFFF):
                bad['an entry at another level than the game data\'s'].append(where)
            elif entry in lists:
                counts['entries naming a list'] += 1
                if t == NOTHING or not t & A.NESTED or ids.get(t & 0x7FFF) != entry:
                    bad['an entry naming a list that is not that list'].append(where)
            elif entry in creatures or entry in people:
                kind = 'CREA' if entry in creatures else 'NPC_'
                counts['entries naming a creature' if kind == 'CREA' else 'entries naming a person'] += 1
                if t == NOTHING:
                    bad['an entry naming a %s that gives nothing' % ('creature' if kind == 'CREA' else 'person')
                        ].append(where)
                elif t & A.NESTED or t >= len(bases) or bases[t]['hash'] != A.fnv(entry) or \
                        bases[t]['kind'] != A.KINDS[kind]:
                    bad['an entry naming a record that gives another'].append(where)
                elif not bases[t]['text']:
                    bad['an entry naming a %s without a model in this build' % (
                        'creature' if kind == 'CREA' else 'person')].append(where)
                else:
                    counts['entries naming a creature with a model' if kind == 'CREA'
                           else 'entries naming a person with a model'] += 1
            else:
                counts['entries naming no record (give nothing, as in the original)'] += 1
                if t != NOTHING:
                    bad['an entry naming no record that gives something'].append(where)
    lines = ['actor table lists: %d %s: %s' % (len(rows), why, ', '.join(rows[:SHOWN]) +
                                                (' and %d more' % (len(rows) - SHOWN) if len(rows) > SHOWN else ''))
             for why, rows in sorted(bad.items())]
    return {'counts': dict(sorted(counts.items())), 'failures': {k: len(v) for k, v in sorted(bad.items())}}, lines


def path_verdict(rows, table_bytes, id1, layouts_by_store, setting):
    """(report {store: counts and the expected spawns}, [failure lines]) of the deferred rows ROWS (deferred_rows)
    along the engine's path: SETTING (settings), the table's record and list, the rows files' map, the window."""
    _head, cells, records, bases, _text = A.read_table(table_bytes)
    table_lists = A.read_lists(table_bytes) or []
    by_key = collections.defaultdict(list)
    for cell, first, n in cells:
        for r in records[first:first + n]:
            by_key[r['key']].append((tuple(cell), r))
    rows_table = image_rows(id1)
    report, lines = {}, []
    for store in sorted({s for s, *_ in rows}, key=str):
        mine = [r for r in rows if r[0] == store]
        layouts = layouts_by_store.get(store) or {}
        why = collections.Counter()
        examples = collections.defaultdict(list)
        expected = collections.Counter()
        window_cache, map_cache = {}, {}
        for _s, row_cells, number, lid in mine:
            problems = []
            if not setting['table']:
                problems.append('the actor table is off in %s' % CONFIG)
            if not setting['crossing']:
                problems.append('the window is off in %s' % CONFIG)
            hits = [(c, r) for c, r in by_key.get(number & A.KEY_MASK, ()) if not row_cells or c in row_cells]
            record = hits[0][1] if hits else None
            cell = hits[0][0] if hits else (row_cells[0] if row_cells else None)
            base = bases[record['base']] if record is not None else None
            if record is None:
                problems.append('no record in the actor table in its cell')
            elif base['kind'] != A.KINDS['LEVC'] or base.get('list') is None or base['list'] >= len(table_lists):
                problems.append('its record in the actor table is no levelled list')
            elif base['hash'] != A.fnv(lid):
                problems.append('its record in the actor table names another list')
            if cell is None:
                problems.append('no cell')
            else:
                if cell not in map_cache:
                    map_cache[cell] = cell_map(cell, rows_table)
                if map_cache[cell] is None:
                    problems.append('no open-world row names a map for its cell')
                if cell not in window_cache:
                    window_cache[cell] = window_problem(cell, layouts)
                if window_cache[cell]:
                    problems.append(window_cache[cell])
            for p in problems:
                why[p] += 1
                if len(examples[p]) < 4:
                    examples[p].append('%s at %s (reference %d)' % (lid, '%d,%d' % cell if cell else '?', number))
            if not problems:
                why['a run-time path'] += 1
                for lv in LEVELS:
                    dist = A.levelled_distribution(table_lists, base['list'], lv)
                    expected['level %d' % lv] += sum(p for t, p in dist.items()
                                                     if t != A.PICK_NONE and bases[t]['text'])
        short = len(mine) - why['a run-time path']
        report[store] = {'deferred': len(mine), 'with a run-time path': why['a run-time path'],
                         'without': dict(sorted((k, v) for k, v in why.items() if k != 'a run-time path')),
                         'expected spawns (a roll at the player level, each point once)':
                             {k: round(v, 1) for k, v in sorted(expected.items())}}
        if short:
            lines.append('store %s: %d of %d deferred levelled points have no run-time path: %s' % (
                store, short, len(mine), '; '.join('%s (%d, e.g. %s)' % (k, v, ', '.join(examples[k]))
                                                   for k, v in sorted(why.items()) if k != 'a run-time path')))
    return report, lines


def store_layouts(run, id1, stores):
    """{store: frame layouts} of the stores STORES: the base world from the run's CHIM world stage, a store of frames
    from the image (id1/STORE)."""
    out = {}
    for store in stores:
        root = Path(run).joinpath(*BASE_WORLD) if store == BASE_STORE else Path(id1) / store
        out[store] = frame_layouts(root)
    return out


def check(run, master_path, tables=None):
    """The report {'settings', 'paths', 'lists', 'failures'} of build run RUN; MASTER_PATH the selected masters merged
    (mwad.masters.master_path), TABLES chim.actors.master_tables of it when worked out already."""
    run = Path(run)
    image = run / 'image'
    id1 = image / 'boot' / 'id1'
    table_path = id1 / 'maps' / A.FILE_NAME
    rows = deferred_rows(image)
    if not table_path.is_file():
        fail = ['no actor table (%s) in the image: %d deferred levelled points can never be rolled' % (
            A.FILE_NAME, len(rows))] if rows else []
        return {'settings': None, 'paths': {}, 'lists': None, 'failures': fail}
    table_bytes = table_path.read_bytes()
    setting = settings(id1)
    tables = A.master_tables(master_path) if tables is None else tables
    lists_report, failures = list_verdict(tables, table_bytes)
    paths, path_lines = path_verdict(rows, table_bytes, id1, store_layouts(run, id1, {s for s, *_ in rows}), setting)
    return {'settings': setting, 'paths': paths, 'lists': lists_report, 'failures': path_lines + failures}


def lines(report):
    """The printed lines of a report."""
    out = []
    if report['settings'] is not None:
        out.append('  %s: actor table %s, window %s' % (CONFIG, 'on' if report['settings']['table'] else 'OFF',
                                                        'on' if report['settings']['crossing'] else 'OFF'))
    for store, r in report['paths'].items():
        out.append('  store %-8s %d deferred levelled points, %d with a run-time path; expected spawns %s' % (
            store, r['deferred'], r['with a run-time path'],
            ', '.join('%s %s' % kv for kv in r['expected spawns (a roll at the player level, each point once)'].items())
            or '-'))
    if report['lists'] is not None:
        out.append('  actor table lists: %s' % ', '.join('%s %d' % kv for kv in report['lists']['counts'].items()))
    return out


def main(argv=None):
    from mwad.masters import master_path
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('run', type=Path)
    ap.add_argument('--data-files', type=Path, required=True)
    ap.add_argument('--json', type=Path)
    a = ap.parse_args(argv)
    report = check(a.run, master_path(a.data_files))
    for line in lines(report):
        print(line)
    if a.json:
        a.json.write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + '\n', encoding='utf-8',
                          newline='\n')
    for line in report['failures']:
        print('FAIL ' + line)
    print('levelled paths: %s' % ('FAIL' if report['failures'] else 'PASS'))
    return 1 if report['failures'] else 0


if __name__ == '__main__':
    sys.exit(main())
