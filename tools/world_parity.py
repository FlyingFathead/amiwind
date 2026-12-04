#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The world object parity census (WORLD-OBJECT-PARITY-SWEEP-72): every placed reference of every game master a build
reads, of every kind, against what the finished build carries; for each one it leaves out, the reason class.

The rule (decided for the project, 19 November 2026, RELEASE-GATE-COMPLETENESS-LOST-67): what is in the game is built.
tools/release_completeness.py holds the spaces to it (every cell); this census holds the things placed in them. It
extends the narrower counts of the same run rather than repeating them: tools/entity_tracker.py (the image's maps,
the base master only), tools/room_item_census.py world (the takeable items), tools/container_census.py (the containers),
tools/flora_draw_census.py (the outdoor plants). Their run readers are used as they are (room_item_census.run_sources:
the use table, the placed item list, the room maps and their CHIM room records, the frame maps' entities, the CHIM world
pieces of every store the image step names), and their per-reference findings are read from the run as the "usable"
answers.

The source side: every live placed reference (CELL FRMR/NAME) of the masters the build reads (Morrowind.esm,
Tribunal.esm, Bloodmoon.esm: container_census.present_masters, merged by src/mwad/masters.py, the districts the build
presents as exterior cells moved into their blocks: prepare_focus.cells_presented), each with its record kind, model,
cell, position and stable reference id (tools/ref_identity.py).

The run side, the routes that carry a reference into the game, each read from the run's own files:

  CHIM piece        a placement of a CHIM world store (the island, Mournhold, Solstheim, its sea: chunk 'owned' rows)
  room placement    a CHIM room record's placement (<store>/rooms/<room>.crm)
  room bake         a compiled room map (.bsp, the opening's two rooms) bakes every reference the interior converter
                    keeps (mwad.interior.omission_reason gives none) into its geometry
  room liquid       a lava pool activator of a room whose CHIM room has lava faces (image/chim-interiors.json liquids):
                    the converter draws the pool as the room's liquid
  map entity        an entity of a map in the image that carries the reference (aw_ref): a brush of its own, an actor,
                    a flame, a plant sprite, a levelled point
  placed list       a row of the placed item list (progs/items/placed.awp)
  actor table       a row of the CHIM actor table (maps/chim-actors.cca) whose base the engine can spawn
  door table        a row of the image's door table (image/world-doors.json)
  harvest catalogue a plant of a harvest catalogue (id1/harvest-<map>.txt)

Each reference is then one of:

  in build              at least one route carries it;
  nothing to draw       the original draws nothing of it either: an editor marker (src/mwad/markers.py: the hidden
                        marker ids, a marker model), or a record with no model of a kind that is drawn by its model;
  missing               no route carries it, with the first reason class that applies, in this order:
                        its master is not read by the build; its room is not in the build (or not in the room number
                        table); nothing of its exterior cell is in the build; its row in the actor table names a base the
                        engine cannot spawn; an actor or item of a room the room's actors or the placed item list do not
                        carry; a light with no model (a light source only); a lava pool or an effect activator; the
                        interior converter's rule (mwad.interior.omission_reason); its model is carried nowhere in the
                        build; else "carried by no table" by side and kind (the cause not named yet: a builder bug to
                        find).

And for a reference in the build, the "usable" answers the narrower censuses of the run give (an item not takeable, a
container not opening: their per-reference gaps), and a load door with no row in the door table.

Water, per room: an interior cell whose original has water (CELL DATA flag 0x2) against the water faces of its room
(image/chim-interiors.json liquids).

Writes the full record (every kind and land, every reason class with its count, kinds, cells and examples, and every
missing reference with its cell, id and position) as JSON and a short Markdown page. A report: it never fails a build
(tools/build.py world_parity_step runs it after a passed full image); tools/build_digest.py puts its numbers in the build
summary. The output names record ids and cells of the game data: private, never committed.

    python3 tools/world_parity.py --data-files DIR --run RUN [--out FILE] [--md FILE] [--jobs N]
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the mwad package, not tools/mwad.py
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

SCHEMA = 'amiwind-world-parity-1'
FILE_NAME = 'world-parity.json'
MD_NAME = 'world-parity.md'
ITEM_TAGS = ('ALCH', 'APPA', 'ARMO', 'BOOK', 'CLOT', 'INGR', 'LOCK', 'MISC', 'PROB', 'REPA', 'WEAP')
PLACEABLE = ('STAT', 'ACTI', 'DOOR', 'CONT', 'LIGH', 'NPC_', 'CREA', 'LEVC', 'LEVI') + ITEM_TAGS
KINDS = ('static', 'flora', 'activator', 'door', 'container', 'harvest plant', 'light', 'item', 'npc', 'creature',
         'levelled creature', 'levelled item')
ACTOR_KINDS = ('npc', 'creature', 'levelled creature')
# the kinds the original draws by their record's model (an NPC is drawn from body parts, a levelled list by what it
# rolls, a light lights without one)
MODEL_KINDS = ('static', 'flora', 'activator', 'door', 'container', 'harvest plant', 'item')
ROUTES = ('CHIM piece', 'room placement', 'room bake', 'room liquid', 'map entity', 'placed list', 'actor table',
          'door table', 'harvest catalogue')
# the activators the original draws as a liquid (the lava pools) and as an effect (no solid shape): the interior
# converter's rule (mwad.interior.EFFECT_ACTIVATOR) and the effect models outdoors, named in the reason classes
LAVA_POOL = re.compile(r'(^|[_\\/])in_lava')
EFFECT = re.compile(r'lava_vent|bubbles|waterfall|mist|steam|smoke|particle|spray|_fx|effect')
STATES = ('in build', 'nothing to draw', 'missing')
SIDES = ('exterior', 'interior')
EXAMPLES = 5
MARKER_MODEL = re.compile(r'(^|/)(marker_|editormarker)')
CELL_HAS_WATER = 0x2
CELL_LIKE_EXTERIOR = 0x80


def kind_of(tag, model):
    """The census kind of a record: its record type, a static split into flora (trees, plants, giant mushrooms:
    tools/entity_tracker.py category) and plain statics, a container into harvest plants and containers."""
    if tag in ITEM_TAGS:
        return 'item'
    simple = {'ACTI': 'activator', 'DOOR': 'door', 'LIGH': 'light', 'NPC_': 'npc', 'CREA': 'creature',
              'LEVC': 'levelled creature', 'LEVI': 'levelled item'}
    if tag in simple:
        return simple[tag]
    from entity_tracker import category
    cat = category(tag, model)
    if tag == 'CONT':
        return 'harvest plant' if cat == 'harvest_plant' else 'container'
    return 'flora' if cat in ('tree', 'plant', 'giant_mushroom') else 'static'


def records_index(raw):
    """{folded id: (record type, model)} of every live placeable record of RAW (a master's bytes, merged or not)."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag not in PLACEABLE or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        if any(k == 'DELE' for k, _ in fields) or not first(fields, 'NAME'):
            continue
        model = first(fields, 'MODL')
        out[string(first(fields, 'NAME'), 'NAME', errors='replace').casefold()] = (
            tag, string(model, 'MODL', errors='replace') if model else '')
    return out


def water_cells(raw):
    """{folded name: original name} of the interior cells whose original has water (DATA flag 0x2), a cell that
    behaves like an exterior left out (its water is the sea)."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        fields = []
        for key, value in subrecords(payload):
            if key == 'FRMR':
                break
            fields.append((key, value))
        data = first(fields, 'DATA')
        if len(data) != 12:
            continue
        cflags = struct.unpack_from('<I', data)[0]
        if cflags & 1 and cflags & CELL_HAS_WATER and not cflags & CELL_LIKE_EXTERIOR:
            name = string(first(fields, 'NAME'), 'NAME', errors='replace')
            out[name.casefold()] = name
    return out


def world_refs(data_files, masters=None, places=None):
    """(masters, references, water cells, unresolved) of the masters the build reads (default: every game master in
    DATA_FILES). PLACES: the districts the build presents as exterior cells (prepare_focus.presented_places). Each
    reference: reference (stable id), master, cell, grid, interior, presented, key (the use table's: a room number or an
    exterior key; None when the cell has neither), id, tag, kind, model, position, load_door."""
    from cell_numbers import load_table, room_numbers
    from container_census import present_masters
    from mwad.masters import master_bytes
    from mwad.paths import resolve_data_files
    import prepare_focus as pf
    from ref_identity import RefIdentityError, split, stable_ref
    data = resolve_data_files(Path(data_files))
    masters = tuple(masters) if masters else present_masters(data)
    raw = master_bytes(data, masters)
    numbers = room_numbers(load_table(data)[0])
    index = records_index(raw)
    presented = {name.casefold() for name in (places or {})}
    kinds = {}
    out, unresolved = [], 0
    for cell, interior, grid, _region, refs in pf.cells_presented(raw, places):
        for ref in refs:
            if 'DELE' in ref or 'NAME' not in ref:
                continue
            ident = ref['NAME'].split(b'\0')[0].decode('cp1252', 'replace').casefold()
            record = index.get(ident)
            if record is None:
                unresolved += 1
                continue
            try:
                reference = stable_ref(pf.MASTER, ref['number'])
            except RefIdentityError:
                unresolved += 1
                continue
            tag, model = record
            if record not in kinds:
                kinds[record] = kind_of(tag, model)
            if interior:
                key = numbers.get(cell.casefold()) if cell else None
            else:
                key = pf.exterior_key(*grid) if all(abs(g) < pf.GRID_BIAS for g in grid) else None
            data_ok = len(ref.get('DATA', b'')) == 24
            out.append({'reference': reference, 'master': split(reference)[0], 'cell': cell or '',
                        'grid': None if interior else [int(grid[0]), int(grid[1])], 'interior': bool(interior),
                        'presented': (cell or '').casefold() in presented, 'key': key, 'id': ident, 'tag': tag,
                        'kind': kinds[record], 'model': model,
                        'position': [round(v, 1) for v in struct.unpack_from('<3f', ref['DATA'])] if data_ok else None,
                        'load_door': tag == 'DOOR' and 'DODT' in ref})
    return masters, out, water_cells(raw), unresolved


# ---------------------------------------------------------------------------------------------------- the run

def read_actor_table(path):
    """({stable id: spawnable}, rows) of a CHIM actor table (maps/chim-actors.cca, tools/chim/actors.py): a row is
    spawnable when its base has a model text (an NPC or creature) or a levelled list (a levelled creature)."""
    from chim.actors import KEY_MASK, KINDS as ACTOR_TABLE_KINDS, read_table
    from room_item_census import stable_of_merged
    _head, cells, rows, bases, _text = read_table(Path(path).read_bytes())
    out = {}
    for _cell, first, n in cells:
        for row in rows[first:first + n]:
            base = bases[row['base']] if row['base'] < len(bases) else {}
            spawnable = bool(base.get('text')) or (base.get('kind') == ACTOR_TABLE_KINDS['LEVC'] and 'list' in base)
            ref = stable_of_merged(row['key'] & KEY_MASK)
            out[ref] = out.get(ref, False) or spawnable
    return out, len(rows)


def door_rows(path):
    """{stable id} of the references with a row in the image's door table (image/world-doors.json rows)."""
    from room_item_census import stable_of_merged
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    out = set()
    for row in doc.get('rows') or ():
        try:
            out.add(stable_of_merged(int(row['reference'])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def harvest_rows(id1):
    """{stable id} of the plants of every harvest catalogue of the image (id1/harvest-<map>.txt)."""
    from entity_tracker import harvest_refs
    from room_item_census import stable_of_merged
    out = set()
    for path in sorted(Path(id1).glob('harvest-*.txt')):
        try:
            out |= {stable_of_merged(n) for n in harvest_refs(path.read_bytes())}
        except (ValueError, IndexError, UnicodeDecodeError):
            continue
    return out


def usable_gaps(run):
    """{stable id: [gap]} of the per-reference findings of the narrower censuses of RUN: the world item census (an item
    not drawn, aimed at or taken: world-item-census-full.json failures) and the container census (a container not drawn,
    aimed at or opened: container-census-full.json). Each gap is prefixed by its census."""
    run = Path(run)
    out = {}
    try:
        items = json.loads((run / 'world-item-census-full.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        items = {}
    for row in items.get('failures') or ():
        for gap in row.get('gaps') or ():
            out.setdefault(row['reference'], []).append('item census: ' + gap_text(gap))
    try:
        containers = json.loads((run / 'container-census-full.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        containers = {}
    for row in containers.get('containers') or ():
        for gap in (row.get('build') or {}).get('gaps') or ():
            out.setdefault(row['reference'], []).append('container census: ' + gap_text(gap))
    return out


def gap_text(text):
    """A census gap's text with its numbers taken out (one reason class per rule)."""
    text = re.sub(r'\(level \d+\)', '(level N)', text)
    text = re.sub(r'action \d+', 'action N', text)
    return re.sub(r'(Morrowind|Tribunal|Bloodmoon)\.esm', 'M.esm', text)


def interior_liquids(run, rooms):
    """{room number: (water faces, lava faces)} of the CHIM rooms of RUN (image/chim-interiors.json liquids), by their
    room map."""
    try:
        doc = json.loads((Path(run) / 'image' / 'chim-interiors.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    by_map = {}
    for r in doc.get('rooms') or ():
        liquids = r.get('liquids') or {}
        by_map[r.get('room')] = (int(liquids.get('water_faces') or 0), int(liquids.get('lava_faces') or 0))
    return {number: by_map[Path(room['map']).stem] for number, room in rooms.items()
            if Path(room['map']).stem in by_map}


def run_routes(run, jobs=None, log=None):
    """Everything judge() reads of a finished build RUN: {'routes': {stable id: {route}}, 'unspawnable': {stable id},
    'masters_built', 'rooms': {room number: 'chim' | 'bsp'}, 'doors', 'usable', 'water', 'facts'}."""
    import room_item_census as ric
    run = Path(run)
    id1 = run / ric.IMAGE_ID1
    sources = ric.run_sources(run, jobs=jobs, log=log)
    routes = {}

    def add(refs, route):
        for ref in refs:
            routes.setdefault(ref, set()).add(route)
    add(sources['pieces'], 'CHIM piece')
    for refs in sources['room_placements'].values():
        add(refs, 'room placement')
    for room in sources['rooms'].values():
        add(room['entities'], 'map entity')
    add(sources['outdoors'], 'map entity')
    for rows in sources['placed'].values():
        add(rows, 'placed list')
    actors, actor_rows = ({}, 0)
    if (id1 / 'maps' / 'chim-actors.cca').is_file():
        actors, actor_rows = read_actor_table(id1 / 'maps' / 'chim-actors.cca')
    add([r for r, ok in actors.items() if ok], 'actor table')
    doors = door_rows(run / 'image' / 'world-doors.json') if (run / 'image' / 'world-doors.json').is_file() else set()
    add(doors, 'door table')
    add(harvest_rows(id1), 'harvest catalogue')
    facts = {'table': sources['table'], 'stores': sources['stores'], 'rooms': len(sources['rooms']),
             'rooms_with_records': len(sources['room_placements']), 'pieces': len(sources['pieces']),
             'actor_rows': actor_rows, 'door_rows': len(doors)}
    return {'routes': routes, 'unspawnable': {r for r, ok in actors.items() if not ok},
            'masters_built': set(sources['masters_built']),
            'rooms': {n: r['kind'] for n, r in sources['rooms'].items()}, 'doors': doors,
            'usable': usable_gaps(run), 'liquids': interior_liquids(run, sources['rooms']), 'facts': facts}


# ---------------------------------------------------------------------------------------------------- the judgement

def cell_name(p):
    if p['interior'] or not p['grid']:
        return p['cell']
    return '%s (%d,%d)' % (p['cell'], *p['grid']) if p['cell'] else '%d,%d' % tuple(p['grid'])


def side_of(p):
    return 'interior' if p['interior'] and not p['presented'] else 'exterior'


def draws_nothing(p):
    """Why the original draws nothing of the reference P, or None: an editor marker, or no model where the kind is
    drawn by its model."""
    from mwad.markers import is_hidden_marker
    model = (p.get('model') or '').replace('\\', '/').casefold()
    if is_hidden_marker(p['id']) or MARKER_MODEL.search(model):
        return 'editor marker'
    if not model and p['kind'] in MODEL_KINDS:
        return 'no model in the original'
    return None


def interior_rule(p):
    """The interior converter's rule for the reference P (mwad.interior.omission_reason), or None."""
    from mwad.interior import omission_reason
    try:
        return omission_reason({'number': p['reference'], 'id': p['id'], 'type': p['tag'], 'model': p['model']})
    except (KeyError, TypeError):
        return None


def judge(refs, run):
    """Every reference of REFS gets 'state', 'routes' and, missing, 'reason'; in build, 'usable' (its gaps). RUN:
    run_routes. Returns the counts of the run's tables that were read."""
    from ref_identity import file_index
    routes, rooms = run['routes'], run['rooms']
    carried_cells, carried_models = set(), set()
    for p in refs:
        if p['reference'] in routes:
            carried_cells.add((p['interior'] and not p['presented'], cell_name(p) if p['interior'] else
                               tuple(p['grid'] or ())))
            carried_models.add((p.get('model') or '').casefold())
    for p in refs:
        p['routes'] = sorted(routes.get(p['reference'], ()))
        p.pop('reason', None)
        p.pop('usable', None)
        if not p['routes'] and p['interior'] and not p['presented'] and rooms.get(p['key']) == 'bsp' \
                and p['kind'] not in ACTOR_KINDS + ('item', 'levelled item') and interior_rule(p) is None:
            p['routes'] = ['room bake']
        if not p['routes'] and side_of(p) == 'interior' and lava_pool(p) \
                and (run.get('liquids') or {}).get(p['key'], (0, 0))[1]:
            p['routes'] = ['room liquid']
        if p['routes']:
            p['state'] = 'in build'
            gaps = list(run['usable'].get(p['reference'], ()))
            if p['load_door'] and p['reference'] not in run['doors']:
                gaps.append('a load door with no row in the door table: it takes the player nowhere')
            if gaps:
                p['usable'] = gaps
            continue
        nothing = draws_nothing(p)
        if nothing:
            p['state'], p['reason'] = 'nothing to draw', nothing
            continue
        p['state'] = 'missing'
        p['reason'] = missing_reason(p, run, carried_cells, carried_models, file_index)
    return run['facts']


def missing_reason(p, run, carried_cells, carried_models, file_index):
    """The reason class of a reference no route carries (the order of the module text)."""
    kind, side = p['kind'], side_of(p)
    if file_index(p['master']) not in run['masters_built']:
        return 'its master is not read by this build'
    if side == 'interior':
        if p['key'] is None:
            return 'its room is not in the room number table'
        if p['key'] not in run['rooms']:
            return 'its room is not in the build'
    elif p['key'] is None:
        return 'its exterior cell lies outside the key grid'
    elif (False, tuple(p['grid'] or ())) not in carried_cells:
        return 'nothing of its exterior cell is in the build'
    if p['reference'] in run['unspawnable']:
        return '%s: its actor table row names a base the engine cannot spawn (no model)' % kind
    model = (p.get('model') or '').casefold()
    if side == 'interior' and kind in ACTOR_KINDS:
        return '%s: the interior converter defers it to the room\'s actors, and its room has no actor row of it' % kind
    if side == 'interior' and kind in ('item', 'levelled item'):
        return '%s: the interior converter defers it to the placed item list, which has no row of it' % kind
    if kind == 'light' and not model:
        return '%s light with no model (a light source only): no table of the build carries it' % side
    if kind == 'activator' and lava_pool(p):
        return ('interior lava pool: its room has no lava faces' if side == 'interior' else
                'exterior lava pool: its model is carried nowhere in the build' if model not in carried_models else
                'exterior lava pool: carried by no table of the build')
    if kind == 'activator' and EFFECT.search(p['id'] + ' ' + model):
        return '%s effect activator (waterfall, mist, steam, smoke, bubbles, particles): %s' % (
            side, 'the interior converter leaves it out' if side == 'interior' and interior_rule(p) else
            'its model is carried nowhere in the build' if model not in carried_models else 'carried by no table')
    if side == 'interior':
        rule = interior_rule(p)
        if rule:
            return 'interior converter rule: ' + rule
    if model and model not in carried_models:
        return '%s %s: its model is carried nowhere in the build (not converted)' % (side, kind)
    return '%s %s: carried by no table of the build' % (side, kind)


def lava_pool(p):
    """True for a lava pool activator (the liquid the original draws as lava)."""
    return p['kind'] == 'activator' and bool(LAVA_POOL.search(p['id']) or
                                             LAVA_POOL.search((p.get('model') or '').casefold()))


# ---------------------------------------------------------------------------------------------------- the tally

def _row():
    return {'placed': 0, 'in build': 0, 'nothing to draw': 0, 'missing': 0, 'not usable': 0}


def tally(masters, refs, facts=None, run=None, water=None, unresolved=0, seconds=None):
    """The record: totals by kind (and by land and side), the routes by kind, the reason classes (missing) and the
    usable gaps ranked by count with their kinds, lands, cells and examples, every missing reference, the water rooms."""
    totals = {'all': {k: _row() for k in KINDS}}
    by_land = {}
    routes = {k: Counter() for k in KINDS}
    reasons, usable, nothing = {}, {}, Counter()
    missing = []
    for p in refs:
        kind, side = p['kind'], side_of(p)
        land = by_land.setdefault(p['master'], {}).setdefault(side, {})
        for bucket in (totals['all'][kind], land.setdefault(kind, _row())):
            bucket['placed'] += 1
            bucket[p['state']] += 1
            bucket['not usable'] += bool(p.get('usable'))
        for route in p['routes']:
            routes[kind][route] += 1
        if p['state'] == 'nothing to draw':
            nothing['%s: %s' % (kind, p['reason'])] += 1
        if p['state'] == 'missing':
            _count(reasons, p['reason'], p)
            missing.append(dict({k: p[k] for k in ('reference', 'master', 'kind', 'tag', 'id', 'model', 'position',
                                                   'reason')}, cell=cell_name(p), side=side))
        for gap in p.get('usable') or ():
            _count(usable, gap, p)
    out = {'schema': SCHEMA, 'masters': list(masters), 'unresolved_references': unresolved,
           'totals': totals, 'by_land': by_land,
           'routes': {k: dict(v.most_common()) for k, v in routes.items() if v},
           'nothing_to_draw': dict(nothing.most_common()),
           'reasons': _ranked(reasons), 'usable': _ranked(usable), 'missing': missing}
    if water is not None:
        out['water'] = water
    if run is not None:
        out['run'] = dict(facts or {}, name=Path(run).name)
    if seconds is not None:
        out['seconds'] = round(seconds, 1)
    return out


def _count(table, reason, p):
    r = table.setdefault(reason, {'count': 0, 'kinds': Counter(), 'lands': Counter(), 'cells': set(), 'examples': []})
    r['count'] += 1
    r['kinds'][p['kind']] += 1
    r['lands'][p['master']] += 1
    r['cells'].add(cell_name(p))
    if len(r['examples']) < EXAMPLES:
        r['examples'].append('%s: %s `%s` (reference %d) at %s' % (cell_name(p), p['kind'], p['id'], p['reference'],
                                                                   p['position']))


def _ranked(table):
    return {reason: {'count': v['count'], 'kinds': dict(v['kinds'].most_common()), 'lands': dict(v['lands']),
                     'cells': len(v['cells']), 'examples': v['examples']}
            for reason, v in sorted(table.items(), key=lambda kv: (-kv[1]['count'], kv[0]))}


def water_check(water_cells_, numbers_room, room_water):
    """{'rooms': rooms whose original has water, 'with_water': of them with water faces, 'without': [cell names]}:
    WATER_CELLS (water_cells), NUMBERS_ROOM {folded cell name: room number}, ROOM_WATER (interior_water)."""
    rooms, without = 0, []
    for folded, name in sorted(water_cells_.items()):
        number = numbers_room.get(folded)
        if number is None or number not in room_water:
            continue
        rooms += 1
        if not room_water[number]:
            without.append(name)
    return {'rooms': rooms, 'with_water': rooms - len(without), 'without': without}


def lines(t):
    """The terminal lines: a line per kind, then the reason classes."""
    out = ['%-18s placed %7d: in build %7d, nothing to draw %5d, missing %6d, in build but not usable %5d' % (
        kind, v['placed'], v['in build'], v['nothing to draw'], v['missing'], v['not usable'])
        for kind, v in t['totals']['all'].items() if v['placed']]
    for reason, v in t['reasons'].items():
        out.append('  missing %6d (%d cells): %s' % (v['count'], v['cells'], reason))
    for reason, v in list(t['usable'].items())[:12]:
        out.append('  not usable %6d: %s' % (v['count'], reason))
    if t.get('water'):
        out.append('  water: %d rooms with water in the original, %d with water faces in the build' % (
            t['water']['rooms'], t['water']['with_water']))
    return out


def markdown(t):
    """The short page: the kinds table, the reason classes ranked, the usable gaps, the water rooms."""
    run = (t.get('run') or {}).get('name', '')
    md = ['# World object parity', '',
          'Build `%s`, counted with tools/world_parity.py (masters: %s; %s s).' % (run, ', '.join(t['masters']),
                                                                                    t.get('seconds', '?')), '',
          'placed = the live references the masters place; in build = a route of the build carries it (a CHIM piece, '
          'a room placement or bake, a map entity, the placed item list, the actor table, the door table, a harvest '
          'catalogue); nothing to draw = the original draws nothing of it either (an editor marker, no model); '
          'missing = no route carries it; not usable = in the build, but a census of the run finds it cannot be used '
          'as in the original.', '',
          '| kind | placed | in build | nothing to draw | missing | not usable |', '|---|---|---|---|---|---|']
    for kind, v in t['totals']['all'].items():
        if v['placed']:
            md.append('| %s | %d | %d | %d | %d | %d |' % (kind, v['placed'], v['in build'], v['nothing to draw'],
                                                          v['missing'], v['not usable']))
    total = {c: sum(v[c] for v in t['totals']['all'].values()) for c in _row()}
    md.append('| all | %d | %d | %d | %d | %d |' % (total['placed'], total['in build'], total['nothing to draw'],
                                                   total['missing'], total['not usable']))
    md += ['', '## Missing, by reason class', '']
    for reason, v in t['reasons'].items():
        md += ['### %d: %s' % (v['count'], reason), '',
               '%d cells; %s; %s.' % (v['cells'], ', '.join('%s %d' % kv for kv in v['kinds'].items()),
                                       ', '.join('%s %d' % kv for kv in sorted(v['lands'].items()))), '']
        md += ['- ' + e for e in v['examples'][:3]] + ['']
    md += ['## In the build, not usable', '']
    md += ['- %d: %s' % (v['count'], reason) for reason, v in t['usable'].items()] or ['- none']
    if t.get('water'):
        w = t['water']
        md += ['', '## Water in rooms', '', '%d rooms have water in the original; %d of them have water faces in the '
               'build.' % (w['rooms'], w['with_water'])]
        md += ['- ' + name for name in w['without'][:20]]
    return '\n'.join(md) + '\n'


# ---------------------------------------------------------------------------------------------------- the step

def census(data_files, run, jobs=None, log=print):
    """The whole census of RUN: (record, references)."""
    import prepare_focus as pf
    import room_item_census as ric
    started = time.monotonic()
    log('=== PHASE 1/3: reading the masters ===')
    args = ric.image_step_args(run)
    places = pf.presented_places((args.get('--presented-receipt') or [None])[0],
                                 (args.get('--presented-cells') or [''])[0])
    masters, refs, water_cells_, unresolved = world_refs(data_files, places=places)
    log('  %d placed references of %s (%.1f s)' % (len(refs), ', '.join(masters), time.monotonic() - started))
    log('=== PHASE 2/3: reading the run (the CHIM worlds on the worker pool) ===')
    run_data = run_routes(run, jobs=jobs, log=lambda m: log('  ' + m))
    log('  run read (%.1f s): %s' % (time.monotonic() - started, json.dumps(run_data['facts'], sort_keys=True)))
    log('=== PHASE 3/3: judging every reference ===')
    facts = judge(refs, run_data)
    from cell_numbers import load_table, room_numbers
    from mwad.paths import resolve_data_files
    numbers = room_numbers(load_table(resolve_data_files(Path(data_files)))[0])
    water = water_check(water_cells_, numbers, {n: w for n, (w, _lava) in run_data['liquids'].items()})
    record = tally(masters, refs, facts, run, water, unresolved, time.monotonic() - started)
    return record, refs


def write(record, out, md=None):
    Path(out).write_text(json.dumps(record, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    if md:
        Path(md).write_text(markdown(record), encoding='utf-8', newline='\n')


def summary(record):
    """The numbers the build summary shows (tools/build_digest.py): per kind placed, in build, missing; the reason
    classes ranked (count and text)."""
    return {'kinds': {k: {c: v[c] for c in ('placed', 'in build', 'missing', 'not usable')}
                      for k, v in record['totals']['all'].items() if v['placed']},
            'reasons': [[v['count'], r] for r, v in record['reasons'].items()],
            'seconds': record.get('seconds')}


def build_step(run, data_files, jobs=None, log=print):
    """The builder's world parity report after a passed full image (tools/build.py world_parity_step):
    RUN/world-parity.json and RUN/world-parity.md, a line per kind and reason class. A report: never raises, never
    fails the build; returns the record or None (said why)."""
    try:
        run = Path(run)
        if not (run / 'image' / 'boot' / 'id1' / 'maps').is_dir():
            log('World parity: skipped (no maps in this run)')
            return None
        record, _refs = census(data_files, run, jobs=jobs, log=lambda m: log('World parity: ' + m.strip()))
        write(record, run / FILE_NAME, run / MD_NAME)
        for line in lines(record):
            log('World parity: ' + line.strip())
        log('World parity: %d missing references in %d reason classes (took %.1f s) -> %s' % (
            sum(v['count'] for v in record['reasons'].values()), len(record['reasons']), record['seconds'],
            run / FILE_NAME))
        return record
    except Exception as exc:  # noqa: BLE001 - a report after a passed image
        log('World parity: not made: %s: %s' % (type(exc).__name__, exc))
        return None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', required=True, type=Path)
    p.add_argument('--run', required=True, type=Path, help='a finished build run folder')
    p.add_argument('--jobs', type=int, default=None, help='workers for reading the CHIM worlds')
    p.add_argument('--out', type=Path, help='the record (JSON; default RUN/%s)' % FILE_NAME)
    p.add_argument('--md', type=Path, help='the page (Markdown; default beside --out)')
    p.add_argument('--show', default='', help='comma list of stable references: print each one\'s judgement')
    a = p.parse_args(argv)
    record, refs = census(a.data_files, a.run, jobs=a.jobs, log=lambda m: print(m, flush=True))
    out = a.out or a.run / FILE_NAME
    write(record, out, a.md or out.with_name(MD_NAME))
    for wanted in [int(v) for v in a.show.split(',') if v.strip()]:
        for ref in [r for r in refs if r['reference'] == wanted] or [{'reference': wanted, 'state': 'not placed'}]:
            print('show %s' % json.dumps(ref, sort_keys=True), flush=True)
    print('\n'.join(lines(record)))
    print('took %.1f s -> %s' % (record['seconds'], out), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
