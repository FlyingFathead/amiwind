#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Harvestable mushrooms, built by default (BUILD-HARVEST-NOT-BUILT-32).

Two halves, no private plan input:

- ``prepare`` (builder step ``harvest``): read the player's own master and
  archive, convert every harvestable plant model (the small mushrooms and the
  bracket fungi on the tree trunks, prepare_harvest.HARVEST_KINDS) once into a shared
  one-frame MDL against the palette the image step ends with, and record every
  original placement (identity, pose, bounds, model). Nothing map-specific.
- ``install`` (image step, on the final maps): derive the plan from the region
  directories the image actually ships (world/regions.awr, the Seyda Neen and
  Balmora sub-cell tables, the intro docks), write one AWH4 catalogue per map
  that covers plants, run the geometry gate on that final map (no baked
  mushroom left where a harvestable one is placed), and admit the map only when
  the repository heap check (tools/check_world_map_heap.py) passes with its
  catalogue. Maps that fail admission ship without harvest, and the receipt
  says which and why.

Settings are those the shipped catalogues were made with: at most 256 plants
per map (the runtime bound), interned root spans, per-map model registries.
Original data and generated files stay private.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
# src first: tools/mwad.py is the CLI, src/mwad the package.
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

SOURCE_FORMAT = 'AmiWind harvest source 1'
STAGING_FORMAT = 'AmiWind harvest staging 1'
PLAN_FORMAT = 'AmiWind external harvest plan 1'
SOURCE_RECEIPT = 'harvest-source.json'
FLORA_CENSUS = 'flora-census.json'          # tools/harvest_flora_census.py, written by prepare (private)
MAX_PLANTS = 256
TEXTURE_SIZE = 32
NAME = re.compile(r'[a-z0-9_]{1,24}')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return dict(sha256=digest(raw), bytes=len(raw))


def runtime_limits(source=None):
    """The engine's harvest bounds (engine/aga/src/aw_harvest.h)."""
    text = Path(source or ROOT / 'engine/aga/src/aw_harvest.h').read_text(encoding='utf-8')
    limits = {}
    for name in ('PLANTS', 'MODELS', 'NODES', 'EDGES'):
        match = re.search(r'^\s*#define\s+AW_HARVEST_' + name + r'\s+(\d+)\s*$', text, re.M)
        if not match:
            raise ValueError('Cannot identify runtime harvest bound AW_HARVEST_' + name)
        limits[name.lower()] = int(match[1])
    if limits['plants'] != MAX_PLANTS:
        raise ValueError('Runtime plant bound differs from the harvest builder setting')
    return limits


def exterior_references(context):
    """Every exterior original placement of a harvest kind (prepare_harvest.HARVEST_KINDS: the small mushrooms and the
    bracket fungi on the Bitter Coast tree trunks), in master order."""
    from prepare_harvest import placement_source_key
    master_sha256 = context['full']['master_sha256']
    kinds = context.get('kinds', ('small_mushroom',))
    refs = [dict(r, source_key=placement_source_key(r, master_sha256))
            for r in context['full']['references'] if r['kind'] in kinds]
    if not refs:
        raise ValueError('The master has no exterior harvestable plant placements')
    return refs


def interior_references(context):
    """Interior original placements of a harvest kind (HARVEST-INTERIOR-PICK-47), in master order.

    The same placements the global index already reserves slots for (prepare_harvest.placement_index: exterior and
    interior identities, one digest), so interior catalogues share the world's pick state: a pick in a room and a
    pick outdoors are facts of the same saved table. Each placement passes the same graph checks as a catalogue
    entry (one at a time): one the runtime cannot represent (ownership/theft, scripts, restocking, a non-container
    model) is left baked and listed with its reason, never turned into free loot. Returns (admitted, refused).
    """
    from prepare_harvest import placement_source_key, prepare_graph
    from prepare_harvest_alias import alias_angles
    master_sha256 = context['full']['master_sha256']
    admitted, refused = [], []
    kinds = context.get('kinds', ('small_mushroom',))
    for r in context['full']['interior_references']:
        if r['kind'] not in kinds:
            continue
        ref = dict(r, source_key=placement_source_key(r, master_sha256))
        try:
            prepare_graph(dict(context, max_plants=1), [ref],
                          lambda q: ({'model': '@0', 'representation': 'external_alias', 'scale': q['scale']},
                                     [v * .25 for v in q['position']], alias_angles(q)))
        except ValueError as error:
            refused.append(dict(cell=r['cell'], number=r['number'], id=r['id'], reason=str(error)))
            continue
        admitted.append(ref)
    return admitted, refused


def _convert_model(task):
    """Worker: one shared MDL from the source packet (opens its own handle)."""
    from harvest_alias_mesh import convert
    packet, index, number, palette = task
    with open(packet, 'rb') as archive:
        raw, report = convert(archive, index, index['models'][number], palette)
    return number, raw, report


def registry_line(name, raw):
    scale = struct.unpack_from('<3f', raw, 8)
    lo = struct.unpack_from('<3f', raw, 20)
    hi = [lo[i] + scale[i] * 255 for i in range(3)]
    return name + ' ' + digest(raw) + ' ' + ' '.join(format(v, '.9g') for v in (*lo, *hi))


def prepare(data_files, scene_palette, out, *, jobs=None, interiors=True):
    """Builder step: shared models and placement source from the player's data.

    interiors: also every representable interior placement (interior_references; the default since v0.0.47,
    HARVEST-INTERIOR-PICK-47); False keeps the earlier exterior-only source (those plants stay baked scenery)."""
    from build_parallel import ordered_map
    from mwad.paths import child_ci, ensure_external, resolve_data_files
    from mwad.masters import master_path
    from prepare_hand_catalog import runtime_palette
    from prepare_harvest import source_context, prepare_graph
    from prepare_harvest_alias import alias_angles, validate_references
    from prepare_scenery import export_refs
    data = resolve_data_files(data_files)
    out = ensure_external(out, 'harvest source')
    if out.exists():
        raise ValueError('Harvest output already exists: ' + str(out))
    master = master_path(data).read_bytes()
    context = source_context(master, max_plants=MAX_PLANTS, intern_root_spans=True)
    refs = exterior_references(context)
    inside, refused = interior_references(context) if interiors else ([], [])
    refs += inside
    print('Harvest source: %d exterior and %d interior placements%s.' % (
        len(refs) - len(inside), len(inside),
        ('; %d interior placements left baked (not representable: ownership, scripts, contents)' % len(refused))
        if interiors else ' (interiors off)'), flush=True)
    # Every placement must be representable before anything is written: the
    # same graph checks as a catalogue (no scripts, ownership, restocking...).
    prepare_graph(dict(context, max_plants=len(refs)), refs,
                  lambda r: ({'model': '@0', 'representation': 'external_alias', 'scale': r['scale']},
                             [v * .25 for v in r['position']], alias_angles(r)))
    # The world-wide flora check (FLORA-FAUNA-COVERAGE-62): every organic container record of the masters is known
    # (harvestable, or pending with its register entry), and every placement of a harvest kind is placed here or
    # listed with its reason; anything else stops the build before a model is converted.
    from harvest_flora_census import census, check as census_check, load_config, read_masters, summary
    flora_config = load_config()
    listed = {r['number']: r['reason'] for r in refused}
    if not interiors:
        listed.update((r['number'], 'interiors off: left baked (harvest step --interiors off)')
                      for r in context['full']['interior_references'] if r['kind'] in context['kinds'])
    flora = census(read_masters(data, flora_config), flora_config,
                   harvest=dict(numbers={r['number'] for r in refs}, refused=listed))
    for line in summary(flora):
        print(line, flush=True)
    problems = census_check(flora)
    if problems:
        raise ValueError('Harvest flora census failed (FLORA-FAUNA-COVERAGE-62): %d problem(s): %s'
                         % (len(problems), '; '.join(problems[:8])))
    palette = runtime_palette(data, scene_palette)
    if len(palette) != 768:
        raise ValueError('Expected a 768-byte RGB palette')
    out.mkdir(parents=True)
    export_refs(data, out / 'source', refs, {}, [0, 0, 0], texture_size=TEXTURE_SIZE, jobs=jobs)
    index_raw = (out / 'source/scenery-index.json').read_bytes()
    index = json.loads(index_raw)
    if index['errors']:
        raise ValueError('Harvest model conversion failed: ' + json.dumps(index['errors']))
    packet = out / 'source/scenery.mwpak'
    with packet.open('rb') as archive:
        checked = validate_references(context, index, archive)
    if len(checked) != len(refs):
        raise ValueError('Harvest source packet lost placements')
    numbers = sorted({r['model_index'] for r in checked}, key=lambda n: index['models'][n]['source'])
    models = []
    tasks = [(str(packet), index, number, palette) for number in numbers]
    for number, raw, report in ordered_map(_convert_model, tasks, jobs):
        model = index['models'][number]
        name = 'progs/harvest/' + digest(raw)[:24] + '.mdl'
        if any(row['path'] == name for row in models):
            raise ValueError('Duplicate generated harvest model: ' + name)
        target = out / 'payload' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        models.append(dict(path=name, **pin(raw), source=model['source'], source_sha256=model['source_sha256'],
                           packet_model=number, registry=registry_line(name, raw), conversion=report))
    (out / 'palette.lmp').write_bytes(palette)
    (out / FLORA_CENSUS).write_text(json.dumps(flora, indent=1) + '\n', encoding='utf-8', newline='\n')
    receipt = dict(format=SOURCE_FORMAT,
                   flora_census=dict(path=FLORA_CENSUS, sha256=digest((out / FLORA_CENSUS).read_bytes()),
                                     **flora['totals']),
                   settings=dict(max_plants=MAX_PLANTS, intern_root_spans=True, compact_models=True,
                                 texture_size=TEXTURE_SIZE, interiors=bool(interiors)),
                   master=pin(master), scene_palette_sha256=digest(Path(scene_palette).read_bytes()),
                   palette=pin(palette), index=pin(index_raw), packet=pin(packet.read_bytes()),
                   global_slots=len(context['indices']), global_catalogue_sha256=context['catalogue'],
                   placements=len(checked), interior_placements=len(inside), interior_refused=refused,
                   models=models,
                   kinds=list(context['kinds']), index_bases=[list(base) for base in context['bases']],
                   scope='Every exterior original placement of the harvest kinds (' + ', '.join(context['kinds']) + ')' +
                         (' and every representable interior one' if interiors else '') +
                         '; maps, catalogues, geometry gate and heap admission are decided by the image step on '
                         'its final maps')
    (out / SOURCE_RECEIPT).write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8', newline='\n')
    return receipt


# --- plan: maps and their coverage, from what the image ships -------------

def town_origin(town):
    """Local map origin (quarter-scale) of a fixed town's sub-cells."""
    if town == 'seyda':
        from prepare_quake import CENTRE
        return [CENTRE[0] * .25, CENTRE[1] * .25, 0.]
    from town_config import load_settings
    settings = load_settings(town)
    return [v * settings['scale'] for v in settings['centre']] + [0.]


def town_rows(table, prefix, origin):
    """Sub-cell rows (name, core, coverage) of an AWBR1 region table."""
    lines = Path(table).read_text(encoding='ascii').splitlines()
    if not lines or lines[0].split()[:1] != ['AWBR1'] or int(lines[0].split()[1]) != len(lines) - 1:
        raise ValueError('Invalid town region table: ' + str(table))
    rows = []
    for number, line in enumerate(lines[1:]):
        parts = line.split()
        if len(parts) != 9 or parts[0] != f'{prefix}{number:03d}':
            raise ValueError('Invalid town region row: ' + str(table))
        v = list(map(float, parts[1:]))
        rows.append(dict(name=parts[0], origin=list(origin), coverage=[v[4:6], v[6:8]]))
    return rows


def chim_regions(id1, chim_world):
    """{map name: row} of the CHIM world's region frames (chim.frame_map.region_frame_rows): the open-world maps
    the image replaces by CHIM frame maps. {} without a CHIM world or region frames."""
    if not chim_world:
        return {}
    from chim.frame_map import region_frame_rows
    return region_frame_rows(id1, chim_world)


def plan_rows(id1, native=(), regions=None):
    """Every exterior map the image ships, with its origin and coverage.

    The world maps come from world/regions.awr, the Seyda Neen and Balmora
    sub-cells from their region tables, the intro docks from its fixed route
    bounds. Only maps present in maps/ count, except the sub-cells of the towns
    in `native`: towns on CHIM made from the game data (tools/chim_town.py), which
    have a region table and no region maps. Their rows say chim=True; the engine
    loads their catalogues by region on the CHIM frame (aw_harvest_runtime.c
    AW_HarvestFollow). `regions` (chim_regions): the open-world maps a CHIM region
    frame replaces; their rows say chim=True with the frame's id, cells and origin
    (the frame map's coordinates), whether or not a legacy map was made, and a
    divided cell's alias rows are left out (the engine never loads them). The
    engine loads such a catalogue with the frame map of the same name
    (AW_HarvestBegin); the CHIM world leaves these plants out (chim.build
    harvest_numbers), so without it they are nowhere (HARVEST-CHIM-REGION-LOSS-41).
    Sorted by name.
    """
    id1 = Path(id1)
    regions = regions or {}
    aliases = {a for row in regions.values() for a in row['aliases']}
    rows = []
    directory = id1 / 'world/regions.awr'
    chim = set()
    if directory.is_file():
        from prepare_harvest_room import world_directory
        for r in world_directory(directory.read_bytes()):
            if r['town'] or r['name'] in aliases:
                continue
            region = regions.get(r['name'])
            if region is None:
                rows.append(dict(name=r['name'], origin=r['origin'], coverage=r['coverage']))
            else:
                rows.append(dict(name=r['name'], origin=list(region['origin']), coverage=r['coverage'],
                                 frame=region['frame'], cells=[list(c) for c in region['cells']]))
                chim.add(r['name'])
    from town_config import runtime_towns
    # every town whose region table the image ships (CHIM-NATIVE-HARVEST-MISSING-36: only Seyda Neen and Balmora had
    # catalogues, so a CHIM town made from the game data, Vivec and the others, had no pickable plants in its frame;
    # the engine follows any town's regions on its frame map, aw_region.c AW_RegionAt / AW_HarvestFollow)
    for town in runtime_towns():
        table = id1 / town['regions']
        if table.is_file():
            found = town_rows(table, town['prefix'], town_origin(town['id']))
            if town['id'] in native:
                chim.update(r['name'] for r in found)
            rows += found
    if (id1 / 'maps/intro_docks.bsp').is_file():
        from prepare_intro_docks import BOUNDS
        rows.append(dict(name='intro_docks', origin=town_origin('seyda'),
                         coverage=[[BOUNDS[0], BOUNDS[1]], [BOUNDS[2], BOUNDS[3]]]))
    names = [r['name'] for r in rows]
    if len(set(names)) != len(names) or not all(NAME.fullmatch(n) for n in names):
        raise ValueError('Duplicate or invalid harvest map names')
    for row in rows:
        values = row['origin'] + row['coverage'][0] + row['coverage'][1]
        if len(row['origin']) != 3 or not all(math.isfinite(v) for v in values) or any(
                row['coverage'][0][i] >= row['coverage'][1][i] for i in range(2)):
            raise ValueError('Invalid harvest map coverage: ' + row['name'])
    return sorted((dict(r, chim=True) if r['name'] in chim else r for r in rows
                   if r['name'] in chim or (id1 / 'maps' / (r['name'] + '.bsp')).is_file()), key=lambda r: r['name'])


def interior(ref):
    """An interior placement: its cell is the interior's name (exterior cells are [x, y])."""
    return isinstance(ref['cell'], str)


def select(row, refs):
    """Placements whose transformed bounds touch the map's coverage; an interior map's row (interior_rows): the
    interior placements bound to it by reference number. Exterior coverage never takes an interior placement."""
    if row.get('interior'):
        return [r for r in refs if interior(r) and r['number'] in row['numbers']]
    refs = [r for r in refs if not interior(r)]
    ox, oy = row['origin'][0], row['origin'][1]
    (lx, ly), (hx, hy) = row['coverage']
    selected = []
    for ref in refs:
        (ax, ay, _), (bx, by, _) = ref['bounds']
        if bx * .25 - ox >= lx and by * .25 - oy >= ly and ax * .25 - ox <= hx and ay * .25 - oy <= hy:
            selected.append(ref)
    return selected


# --- geometry gate ----------------------------------------------------------

def _gate(task):
    """Worker: the geometry gate on one final map; returns an error or None."""
    import numpy as np
    from prepare_harvest_alias import reject_existing_geometry
    path, refs, origin = task
    try:
        reject_existing_geometry(Path(path).read_bytes(), refs, np.array(origin, dtype=float))
    except ValueError as error:
        return str(error)
    return None


def geometry_gate(maps, selections, jobs=None):
    """reject_existing_geometry on every candidate's final map, in parallel."""
    from build_parallel import ordered_map
    tasks = [(str(Path(maps) / (name + '.bsp')),
              [dict(number=r['number'], position=r['position']) for r in refs], origin)
             for name, (refs, origin) in sorted(selections.items())]
    failures = {}
    for (path, _, _), error in zip(tasks, ordered_map(_gate, tasks, jobs)):
        if error:
            failures[Path(path).stem] = error
    return failures


# --- heap admission -----------------------------------------------------------

def heap_admission(id1, names, sizes, jobs=None):
    """Repository heap check (parallel) per candidate map, its catalogue installed.

    Each map's harvest charge depends only on its own catalogue and models
    (tools/compact_harvest_heap.py), so one pass decides every map.
    """
    from build_jobs import resolve_jobs
    from check_world_map_heap import inspect_maps
    if not names:
        return {}
    report = inspect_maps(Path(id1) / 'maps', sizes, jobs=resolve_jobs(jobs), only=set(names))
    return {r['map'][:-4]: dict(gate=r['gate'], estimated_total_bytes=r['estimated_total_bytes'],
                                estimated_clearance_bytes=r['estimated_clearance_bytes'],
                                harvest=(r.get('harvest_external') or {}).get('conservative_game_heap_peak_bytes', 0),
                                harvest_allocator=r.get('additional_external_allocation_allowance_bytes', 0))
            for r in report['maps']}


# --- image step ------------------------------------------------------------------

def load_source(source):
    source = Path(source)
    receipt = json.loads((source / SOURCE_RECEIPT).read_text(encoding='utf-8'))
    if receipt.get('format') != SOURCE_FORMAT:
        raise ValueError('Unknown harvest source receipt')
    for row in receipt['models']:
        if not re.fullmatch(r'progs/harvest/[0-9a-f]{24}\.mdl', row['path']):
            raise ValueError('Invalid harvest model path: ' + row['path'])
        if pin((source / 'payload' / row['path']).read_bytes()) != {k: row[k] for k in ('sha256', 'bytes')}:
            raise ValueError('Harvest model differs from its source receipt: ' + row['path'])
    for label, path in (('index', 'source/scenery-index.json'), ('packet', 'source/scenery.mwpak'),
                        ('palette', 'palette.lmp')):
        if pin((source / path).read_bytes()) != {k: receipt[label][k] for k in ('sha256', 'bytes')}:
            raise ValueError('Harvest source file differs from its receipt: ' + path)
    return receipt


def source_placements(source, data_files):
    """The source receipt, the master's harvest context and every checked placement."""
    from mwad.paths import child_ci, resolve_data_files
    from mwad.masters import master_path
    from prepare_harvest import source_context
    from prepare_harvest_alias import validate_references
    source = Path(source)
    receipt = load_source(source)
    master = master_path(resolve_data_files(data_files)).read_bytes()
    if pin(master) != receipt['master']:
        raise ValueError('Harvest source was made from another master')
    settings = receipt['settings']
    context = source_context(master, max_plants=settings['max_plants'],
                             intern_root_spans=settings['intern_root_spans'])
    if (context['catalogue'], len(context['indices'])) != (receipt['global_catalogue_sha256'], receipt['global_slots']):
        raise ValueError('Global harvest placement index differs from the source receipt')
    index = json.loads((source / 'source/scenery-index.json').read_bytes())
    with (source / 'source/scenery.mwpak').open('rb') as archive:
        refs = validate_references(context, index, archive)
    return receipt, context, refs


# The master's harvest context and the checked placements of one source, per process (held_placements): the image
# step asks for them up to six times (both payload preflights, the baked-mushroom removal, install and both CHIM
# coverage checks), about 4 s on one core each (BUILD-IMAGE-FINALIZE-UNDERUSED-48). A literal table, its own unit:
# stages that do not reach held_placements (the chim stage reaches source_placements) keep their keys.
_PLACEMENTS = {}


def held_placements(source, data_files):
    """source_placements, worked out once per process for one source receipt and master: keyed by the SHA-256 of the
    source receipt (which pins the index, archive, palette and models; load_source verifies them on every call) and
    of the master. Held as a pickle, so every caller gets its own copy, equal to a fresh parse (plain dicts, lists,
    tuples and strings, in the same order)."""
    import pickle
    from mwad.paths import child_ci, resolve_data_files
    from mwad.masters import master_path
    source = Path(source)
    receipt = load_source(source)
    master = digest(master_path(resolve_data_files(data_files)).read_bytes())
    key = (str(source.resolve()), digest((source / SOURCE_RECEIPT).read_bytes()), master)
    held = _PLACEMENTS.get(key)
    if held is None:
        receipt, context, refs = source_placements(source, data_files)
        _PLACEMENTS[key] = pickle.dumps((context, refs), protocol=pickle.HIGHEST_PROTOCOL)
        return receipt, context, refs
    # the same receipt and master: source_placements checked them against each other when it worked this out
    context, refs = pickle.loads(held)
    return receipt, context, refs


def _interior_bound(task):
    """Worker: the placements of `wanted` one map binds (entity aw_ref on a func_wall), each with its entity
    origin."""
    from compact_bsp import entities
    from player_hull import lumps
    path, wanted = task
    raw = Path(path).read_bytes()
    if raw[:4] != struct.pack('<i', 29):
        return Path(path).stem, []
    found = []
    for e in entities(lumps(raw)[0]):
        ref = e.get('aw_ref', '')
        if ref.isdigit() and int(ref) in wanted and e.get('classname') == 'func_wall':
            found.append((int(ref), [float(v) for v in e.get('origin', '0 0 0').split()]))
    return Path(path).stem, found


def interior_rows(id1, refs, taken=(), jobs=None, known=()):
    """Plan rows of the shipped interior maps that bind interior placements (HARVEST-INTERIOR-PICK-47).

    An interior map's placements are found by their exact original reference number on the map's entities (the
    interior converters write aw_ref on every converted CONT); the map origin follows from those entities (whole
    rooms: 0 0 0, the room's quarter-scale original coordinates; as for the exterior rows, map position = quarter-scale
    original position - origin) and must agree for every plant of the map. A map
    whose plants disagree is refused (named), never guessed. Rows: name, origin, interior=True, numbers. Maps in
    `taken` (the exterior plan rows) and the open-world maps are not read. `known`: rows clear_baked recorded
    (harvest-baked-removal.json interior_rows) for maps whose bound entities it has removed since: taken as
    recorded, those maps are not read again."""
    from build_parallel import ordered_map
    id1 = Path(id1)
    inside = {r['number']: r for r in refs if interior(r)}
    if not inside:
        return []
    rows = [dict(name=row['name'], origin=[float(v) for v in row['origin']], coverage=None, interior=True,
                 numbers=sorted(int(n) for n in row['numbers'] if int(n) in inside))
            for row in known if (id1 / 'maps' / (row['name'] + '.bsp')).is_file()]
    taken = set(taken) | {row['name'] for row in known}
    paths = [p for p in sorted((id1 / 'maps').glob('*.bsp'))
             if p.stem not in taken and not p.stem.startswith('vf') and NAME.fullmatch(p.stem)]
    # largest maps first (each unit reads one map's entity lump)
    for name, found in ordered_map(_interior_bound, [(str(p), set(inside)) for p in paths], jobs,
                                   cost=lambda task: Path(task[0]).stat().st_size):
        if not found:
            continue
        origins = [[inside[n]['position'][k] * .25 - e[k] for k in range(3)] for n, e in found]
        origin = [round(v, 3) + 0. for v in origins[0]]
        if any(abs(o[k] - origins[0][k]) > .01 for o in origins for k in range(3)) or \
                not all(math.isfinite(v) for v in origin):
            raise ValueError('Harvest: interior map %s binds plants at disagreeing origins; refusing to place '
                             'them (HARVEST-INTERIOR-PICK-47)' % name)
        rows.append(dict(name=name, origin=origin, coverage=None, interior=True,
                         numbers=sorted({n for n, _ in found})))
    return sorted((row for row in rows if row['numbers']), key=lambda row: row['name'])


def chim_room_plants(id1, refs):
    """{room: [reference numbers]} of the harvestable interior plants that CHIM room maps place as store placements
    (their room records). Since CHIM-ROOM-HARVEST-DOUBLE-48 a room leaves them out of its record and gets a catalogue
    (chim_room_rows); a room made without the harvest source keeps the plant as a placed mesh (it is drawn and
    collides, it cannot be picked), so these are listed in the harvest receipt and printed, never skipped silently
    (IMAGE-ROOM-MAPS-LATE-PASSES-48: interior_rows reads x.bsp room maps only)."""
    from map_files import map_stem, room_maps
    inside = {r['number'] for r in refs if interior(r)}
    out = {}
    if not inside:
        return out
    from chim.interior import installed_room_refs
    for path in room_maps(Path(id1) / 'maps'):
        found = sorted(installed_room_refs(path) & inside)
        if found:
            out[map_stem(path.name)] = found
    return out


CHIM_ROOMS_RECEIPT = 'chim-rooms-receipt.json'     # tools/chim/interior.py build


def chim_room_receipt(chim_interiors):
    """The CHIM rooms stage's receipt (tools/chim/interior.py build), or None without a CHIM rooms stage."""
    if not chim_interiors or not (Path(chim_interiors) / CHIM_ROOMS_RECEIPT).is_file():
        return None
    return json.loads((Path(chim_interiors) / CHIM_ROOMS_RECEIPT).read_text(encoding='utf-8'))


def chim_rooms_keeping_plants(chim_interiors):
    """Rooms whose CHIM room record keeps its harvestable plants as placed meshes (a stage made without --harvest,
    the earlier form): clear_baked must not remove their baked plants from the room map, or the record and the map
    disagree and the image stops (CHIM-ROOM-HARVEST-DOUBLE-48, v0.0.48-dev2 try 9: addamasartus)."""
    receipt = chim_room_receipt(chim_interiors)
    if receipt is None:
        return set()
    return {row['room'] for row in receipt['rooms'] if 'harvest_left_out' not in row}


def chim_room_rows(id1, refs, chim_interiors):
    """Plan rows of the CHIM rooms that left harvestable plants out of their records (CHIM-ROOM-HARVEST-DOUBLE-48).

    As the CHIM world outdoors (chim.build.harvest_numbers, the region frame rows): the room record leaves each such
    plant out (tools/chim/interior.py room_input, receipt row harvest_left_out), so the image places it from the
    room's catalogue harvest-<room>.txt, which the engine loads with the room map maps/<room>.chim (AW_HarvestBegin:
    the map's name). One row per room the image installed (its .chim room map in id1/maps), whole-converted and batch
    shell rooms alike (a shell map holds no entity to find the plants by): name, origin (the record's, the receipt's
    harvest_origin), interior=True, chim=True, room=True, numbers. Every number must be a placement of this harvest
    source and none may still be in the installed record (then the plant would exist twice); a ValueError names
    them."""
    from map_files import frame_map_path
    receipt = chim_room_receipt(chim_interiors)
    if receipt is None:
        return []
    id1 = Path(id1)
    inside = {r['number'] for r in refs if interior(r)}
    rows, problems = [], []
    for row in receipt['rooms']:
        numbers = sorted(int(n) for n in row.get('harvest_left_out') or ())
        path = frame_map_path(id1, row['room'], 'chim')
        if not numbers or not path.is_file():
            continue
        if not NAME.fullmatch(row['room']):
            problems.append('%s: not a harvest map name' % row['room'])
            continue
        unknown = sorted(set(numbers) - inside)
        if unknown:
            problems.append('%s: left out %d plant(s) this harvest source does not place (%s)'
                            % (row['room'], len(unknown), ', '.join(map(str, unknown[:5]))))
        from chim.interior import installed_room_refs
        twice = sorted(installed_room_refs(path) & set(numbers))
        if twice:
            problems.append('%s: %d plant(s) both in the room record and left out for harvest (%s)'
                            % (row['room'], len(twice), ', '.join(map(str, twice[:5]))))
        origin = [float(v) for v in row.get('harvest_origin') or (0., 0., 0.)]
        rows.append(dict(name=row['room'], origin=origin, coverage=None, interior=True, chim=True, room=True,
                         numbers=numbers))
    if problems:
        raise ValueError('Harvest: CHIM room plants cannot be placed exactly once (CHIM-ROOM-HARVEST-DOUBLE-48): '
                         + '; '.join(problems[:8]))
    return rows


def map_selections(id1, refs, native=(), regions=None, jobs=None, interiors=()):
    """(plan rows, {map: placements}) for every shipped exterior map with plants and every shipped interior map
    that binds interior placements (interior_rows; `interiors`: its rows clear_baked recorded)."""
    rows = plan_rows(id1, native, regions)
    rows += interior_rows(id1, refs, {row['name'] for row in rows}, jobs, interiors)
    return rows, {row['name']: selected for row in rows for selected in [select(row, refs)] if selected}


def _clear(task):
    """Worker: remove baked brush mushrooms bound to harvestable placements."""
    from player_hull import lumps
    from remove_harvest_geometry import remove_geometry
    path, refs, origin = task
    path = Path(path)
    raw = path.read_bytes()
    text = lumps(raw)[0].rstrip(b'\0').decode('cp1252')
    bound = set(re.findall(r'"aw_ref"\s+"([^"\n]*)"', text))
    targets = [r for r in refs if str(r['number']) in bound]
    if not targets:
        return path.stem, 0, None
    result, report = remove_geometry(raw, targets, origin)
    temporary = path.with_name(path.name + '.harvest-tmp')
    temporary.write_bytes(result)
    os.replace(temporary, path)
    return path.stem, len(targets), dict(source_sha256=report['source_sha256'], result_sha256=report['result_sha256'],
                                         removed=[str(r['number']) for r in targets])


def clear_baked(source, id1, work, *, data_files, jobs=None, native=(), chim_world=None, chim_interiors=None):
    """Image step, before the final passes: remove baked harvestable mushrooms.

    Some converters (Balmora) bake every mushroom as a brush entity bound to its
    original reference. A harvestable plant must not also exist as baked geometry,
    so those exact entities are removed (tools/remove_harvest_geometry.py: exact
    original reference and pose, every surviving surface and hull verified).
    Runs before hidden-surface culling, compaction and the heap check.

    chim_interiors (the CHIM rooms stage): a room map whose CHIM room record keeps its plants as placed meshes
    (chim_rooms_keeping_plants: a stage made without the harvest source) is left as it is; a room whose record left
    them out is cleared like any interior map, so the room map and its record agree (CHIM-ROOM-HARVEST-DOUBLE-48).
    """
    from build_parallel import ordered_map
    id1, work = Path(id1), Path(work)
    _, _, refs = held_placements(source, data_files)
    regions = chim_regions(id1, chim_world)
    rows, selections = map_selections(id1, refs, native, jobs=jobs, **({'regions': regions} if regions else {}))
    origins = {row['name']: row['origin'] for row in rows}
    chim = {row['name'] for row in rows if row.get('chim')}  # no map: the CHIM world leaves them out
    keeping = chim_rooms_keeping_plants(chim_interiors) & set(selections)
    for name in sorted(keeping):
        print('[harvest] CHIM room %s: its record keeps its %d plant(s) as placed meshes (the CHIM rooms stage had no '
              'harvest source): left baked, not pickable' % (name, len(selections[name])), flush=True)
    tasks = [(str(id1 / 'maps' / (name + '.bsp')), selections[name], origins[name]) for name in sorted(selections)
             if name not in chim and name not in keeping]
    cleared = {}
    for name, count, report in ordered_map(_clear, tasks, jobs):
        if count:
            cleared[name] = report
    work.mkdir(parents=True, exist_ok=True)
    receipt = dict(format='AmiWind harvest baked geometry removal 1', maps_checked=len(tasks),
                   maps_changed=len(cleared), placements_removed=sum(len(r['removed']) for r in cleared.values()),
                   maps=cleared, tool='tools/remove_harvest_geometry.py remove_geometry',
                   # the interior maps found by their bound entities (removed above): install reads them here
                   interior_rows=[dict(name=row['name'], origin=row['origin'], numbers=row['numbers'])
                                  for row in rows if row.get('interior') and row['name'] not in keeping])
    (work / 'harvest-baked-removal.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                     encoding='utf-8', newline='\n')
    return receipt


def install(source, id1, work, *, data_files, sizes, jobs=None, native=(), chim_world=None, chim_interiors=None,
            seats=None):
    """Image step: catalogues for the final maps, geometry gate, heap admission. seats: the bracket fungi's seats the
    image's flora support check measured on its CHIM world (tools/flora_support.py measured_seats; None: the table's):
    each plant sits on the support this build draws (HARVEST-HYPHA-FACIA-FLOATING-65).

    ``sizes`` are the target ABI sizes of the heap check
    (check_world_map_heap.compile_target_sizes). Writes the admitted catalogues
    and the models they use into ``id1`` and the plan and receipt into ``work``.
    A geometry gate failure stops the build, and so does a map whose baked
    mushrooms clear_baked removed but which the heap check then refuses, and a
    CHIM map (town sub-cell or region frame, chim_world) over the runtime bounds:
    the CHIM world leaves its plants out, so they would be lost.

    chim_interiors (the CHIM rooms stage): every installed CHIM room that left its harvestable plants out of its record
    gets its catalogue like a CHIM map (chim_room_rows: no baked plant to gate, no per-map heap admission here; the
    final world heap audit reads the room map with its catalogue), so each plant exists once, as the harvest entity
    (CHIM-ROOM-HARVEST-DOUBLE-48).
    """
    import numpy as np
    from prepare_harvest import identity_key
    from prepare_harvest_alias import catalogue
    source, id1, work = Path(source), Path(id1), Path(work)
    receipt, context, refs = held_placements(source, data_files)
    settings = receipt['settings']
    palette = (id1 / 'gfx/palette.lmp').read_bytes()
    if digest(palette) != receipt['palette']['sha256']:
        raise ValueError('Harvest models were converted with another palette than this image; rebuild the '
                         'harvest step from the same scene (BUILD-HARVEST-NOT-BUILT-32)')
    if list(id1.glob('harvest-*.txt')) or (id1 / 'progs/harvest').exists():
        raise ValueError('The image stage already has harvest files')
    if sizes is None:
        raise ValueError('Harvest admission needs the target sizes of the heap check')
    removal_path = work / 'harvest-baked-removal.json'
    removal = json.loads(removal_path.read_text(encoding='utf-8')) if removal_path.is_file() else dict(maps={})
    models = {row['packet_model']: row for row in receipt['models']}
    order = {row['packet_model']: i for i, row in enumerate(receipt['models'])}
    limits = runtime_limits()
    regions = chim_regions(id1, chim_world)
    rows, found = map_selections(id1, refs, native, jobs=jobs, interiors=removal.get('interior_rows', ()),
                                 **({'regions': regions} if regions else {}))
    rooms = chim_room_rows(id1, refs, chim_interiors)
    clash = sorted({row['name'] for row in rows} & {row['name'] for row in rooms})
    if clash:
        raise ValueError('Harvest: CHIM room(s) also found as another map: ' + ', '.join(clash))
    rows = sorted(rows + rooms, key=lambda row: row['name'])
    found.update({row['name']: select(row, refs) for row in rooms})
    chim = {row['name'] for row in rows if row.get('chim')}
    room_plants = chim_room_plants(id1, refs)
    for room, numbers in sorted(room_plants.items()):
        print('[harvest] CHIM room %s: %d harvestable plant(s) stay placed meshes, not pickable (its record keeps '
              'them: the CHIM rooms stage had no harvest source): %s' % (room, len(numbers),
                                                                         ', '.join(map(str, numbers[:8]))), flush=True)
    candidates, selections, capacity = {}, {}, {}
    for row in rows:
        selected = found.get(row['name'])
        if not selected:
            continue
        used = sorted({r['model_index'] for r in selected}, key=order.__getitem__)
        if len(selected) > limits['plants'] or len(used) > limits['models']:
            capacity[row['name']] = dict(plants=len(selected), models=len(used))
            continue
        raw, _ = catalogue(context, selected, np.array(row['origin'], dtype=float),
                           {number: i for i, number in enumerate(used)}, [models[n]['registry'] for n in used],
                           seats=seats)
        candidates[row['name']] = dict(row=row, raw=raw, plants=len(selected),
                                       models=[models[n]['path'] for n in used])
        selections[row['name']] = (selected, row['origin'])
    over = sorted(n for n in capacity if n in chim)
    if over:
        raise ValueError('Harvest: CHIM map(s) over the runtime catalogue bounds (%d plants, %d models): the CHIM world '
                         'leaves their plants out, so they would be lost: ' % (limits['plants'], limits['models']) +
                         '; '.join('%s: %d plants, %d models' % (n, capacity[n]['plants'], capacity[n]['models'])
                                   for n in over))
    # A CHIM town's sub-cells have no map: no baked mushroom to find (the CHIM world leaves the harvest
    # placements out, chim.build harvest_numbers) and no per-map heap check (the CHIM heap gate counts
    # the frame); the runtime capacity bounds above still apply.
    failures = geometry_gate(id1 / 'maps', {n: v for n, v in selections.items() if n not in chim}, jobs)
    if failures:
        raise ValueError('Harvest geometry gate failed (baked mushroom where a harvestable one is placed) on '
                         f'{len(failures)} map(s): ' + '; '.join(f'{n}: {e}' for n, e in sorted(failures.items())))
    # Stage every candidate, then admit by the heap check; failures are removed. A CHIM town's catalogues
    # take no part in the per-map heap check and are written after it: their frame map is written later in
    # the image step, so a catalogue staged before the check would have no map yet
    # (BUILD-HARVEST-NATIVE-TOWN-ORDER-36); every later check runs once the frame maps are there.
    for name, item in candidates.items():
        if name not in chim:
            (id1 / ('harvest-' + name + '.txt')).write_bytes(item['raw'])
        for path in item['models']:
            target = id1 / path
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / 'payload' / path, target)
    per_map = [n for n in candidates if n not in chim]
    heap = heap_admission(id1, per_map, sizes, jobs) if per_map else {}
    for name in candidates:
        if name in chim:
            (id1 / ('harvest-' + name + '.txt')).write_bytes(candidates[name]['raw'])
    room_names = {row['name'] for row in rooms}
    heap.update({n: dict(gate='pass', estimated_clearance_bytes=None, estimated_total_bytes=None, harvest=None,
                         rule='CHIM room: the final world heap audit reads its room map with this catalogue'
                         if n in room_names else 'CHIM frame: no per-map heap check')
                 for n in candidates if n in chim})
    admitted = sorted(n for n in candidates if heap[n]['gate'] == 'pass')
    lost = sorted(set(removal['maps']) - set(admitted))
    if lost:
        raise ValueError('Harvest: baked mushrooms were removed from map(s) that cannot take a catalogue '
                         '(heap check or runtime capacity): ' + ', '.join(lost))
    for name in sorted(set(candidates) - set(admitted)):
        (id1 / ('harvest-' + name + '.txt')).unlink()
    used = sorted({path for name in admitted for path in candidates[name]['models']})
    for row in receipt['models']:
        if row['path'] not in used and (id1 / row['path']).exists():
            (id1 / row['path']).unlink()
    if not used and (id1 / 'progs/harvest').is_dir():
        (id1 / 'progs/harvest').rmdir()
    work.mkdir(parents=True, exist_ok=True)
    from map_files import frame_map_path
    plan = dict(format=PLAN_FORMAT, max_plants=settings['max_plants'],
                intern_root_spans=settings['intern_root_spans'], compact_models=settings['compact_models'],
                global_catalogue_sha256=receipt['global_catalogue_sha256'], global_slots=receipt['global_slots'],
                inputs={k: receipt[k] for k in ('master', 'index', 'packet', 'palette')},
                maps=[dict(name=n, **(dict(path=None, chim=True, **({'frame': candidates[n]['row']['frame']}
                                                                    if 'frame' in candidates[n]['row'] else {}),
                                           **({'room': frame_map_path(id1, n, 'chim').relative_to(id1).as_posix()}
                                              if n in room_names else {}))
                                       if n in chim else
                                       dict(path=f'maps/{n}.bsp', **pin((id1 / 'maps' / (n + '.bsp')).read_bytes()))),
                           origin=candidates[n]['row']['origin'], coverage=candidates[n]['row']['coverage'],
                           keys=[identity_key(r['source_key']) for r in selections[n][0]])
                      for n in sorted(candidates)])
    (work / 'harvest-plan.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8', newline='\n')
    families = {}
    for row in rows:
        family = 'world' if row['name'].startswith('vf') else row['name'] if row['name'] == 'intro_docks' else \
            'chim_room' if row.get('room') else 'interior' if row.get('interior') else row['name'][:2]
        stats = families.setdefault(family, dict(maps=0, with_plants=0, admitted=0, plants=0))
        stats['maps'] += 1
        stats['with_plants'] += row['name'] in candidates or row['name'] in capacity
        stats['admitted'] += row['name'] in admitted
        stats['plants'] += candidates[row['name']]['plants'] if row['name'] in admitted else 0
    staging = dict(format=STAGING_FORMAT, source_sha256=digest((source / SOURCE_RECEIPT).read_bytes()),
                   palette_sha256=digest(palette), maps_considered=len(rows), candidates=len(candidates),
                   admitted=len(admitted), plants=sum(candidates[n]['plants'] for n in admitted),
                   models=len(used), families=families,
                   geometry_gate=dict(status='passed', maps=len(selections),
                                      check='reject_existing_geometry on every candidate final map'),
                   baked_removal=dict(maps=len(removal['maps']),
                                      placements=sum(len(r['removed']) for r in removal['maps'].values())),
                   heap_admission=dict(status='checked',
                                       rule='admitted when the repository heap check passes with the catalogue'),
                   not_admitted={n: dict(plants=candidates[n]['plants'], reason='heap check fails with the catalogue',
                                         **{k: heap[n][k] for k in ('estimated_total_bytes', 'estimated_clearance_bytes',
                                                                    'harvest')})
                                 for n in sorted(set(candidates) - set(admitted))},
                   over_runtime_capacity=capacity,
                   chim_rooms_not_harvestable={room: dict(plants=len(numbers), references=numbers,
                                                          reason='CHIM room record keeps the plant as a placed mesh '
                                                                 '(the CHIM rooms stage had no harvest source)')
                                               for room, numbers in sorted(room_plants.items())},
                   chim_region_catalogues={n: dict(frame=candidates[n]['row']['frame'], plants=candidates[n]['plants'],
                                                   **pin(candidates[n]['raw']))
                                           for n in admitted if 'frame' in candidates[n]['row']},
                   chim_room_catalogues={n: dict(plants=candidates[n]['plants'], **pin(candidates[n]['raw']))
                                         for n in admitted if n in room_names},
                   catalogues=[dict(map=n, path='harvest-' + n + '.txt', **pin(candidates[n]['raw']),
                                    plants=candidates[n]['plants'], models=len(candidates[n]['models']),
                                    heap_clearance_bytes=heap[n]['estimated_clearance_bytes'])
                               for n in admitted],
                   files=[dict(path=p, **pin((id1 / p).read_bytes())) for p in
                          sorted(['harvest-' + n + '.txt' for n in admitted] + used)],
                   plan=dict(path='harvest-plan.json', sha256=digest((work / 'harvest-plan.json').read_bytes())))
    (work / 'harvest-staging.json').write_text(json.dumps(staging, indent=2) + '\n', encoding='utf-8', newline='\n')
    return staging


COVERAGE_FORMAT = 'AmiWind harvest CHIM coverage 1'
COVERAGE_REPORT = 'harvest-chim-coverage.json'
CELL_UNITS = 8192.0     # one Morrowind exterior cell, game units


def unsupported_towns(native, id1=None):
    """The CHIM towns of `native` (made from the game data, tools/chim_town.py) whose plants no catalogue can carry
    in this image: plan_rows makes catalogue rows for every town whose region table the image ships (the engine
    follows any town's regions on its frame map, aw_harvest_runtime.c AW_HarvestFollow), so a town without its table
    in ID1 (an interior-scope MiniWind of a room of that town ships no exterior town map). Without ID1: none."""
    if id1 is None:
        return []
    from town_config import runtime_towns
    shipped = {town['id'] for town in runtime_towns() if (Path(id1) / town['regions']).is_file()}
    return sorted(set(native) - shipped)


def chim_coverage(id1, chim_world, refs, rows, frame_maps=False, partial_towns=()):
    """Every harvestable plant the CHIM world leaves out is placed by the image (HARVEST-CHIM-REGION-LOSS-41).

    The CHIM world leaves every harvest placement out of its frames (chim.build harvest_numbers; its receipt lists
    them per frame, parity harvest_removed), because the image installs them as catalogues. So each such plant must
    be in the catalogue of a map the image ships (`rows`, plan_rows: legacy maps, CHIM town sub-cells, CHIM region
    frame maps), or inside a legacy map's coverage (that map keeps it, catalogued or baked; the entity tracker and
    the heap check judge it there). A plant inside a CHIM region frame's own cell must be in that frame map's
    catalogue: that map is what the engine loads there. frame_maps: also require the frame map of each such
    catalogue to be in id1/maps (the final payload). partial_towns (a partial-area test build only, a MiniWind:
    unsupported_towns): a plant left out only by frames of these towns, which no catalogue can carry, is listed under
    'partial_area' instead of 'missing' (the build's own limit, written in its report; a plant of a CHIM region frame
    or of a fixed town stays 'missing'). Returns the report; 'missing' names every plant left out (empty: passed)."""
    from entity_tracker import harvest_refs
    from map_files import frame_map_path
    id1 = Path(id1)
    receipt_path = Path(chim_world) / 'chim-receipt.json'
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    parity = receipt.get('parity') or {}
    if 'harvest_removed' in parity or 'town_flora_added' in parity:
        # a world of one area writes its own parity record, not {area: record} (chim.build.build_world;
        # HARVEST-CHIM-COVERAGE-ONE-AREA-48: every MiniWind sandbox of one town failed here)
        parity = {(receipt.get('areas') or [receipt.get('town') or 'area'])[0]: parity}
    removed = {}
    for frame, record in sorted(parity.items()):
        for number in record.get('harvest_removed') or ():
            removed.setdefault(int(number), []).append(frame)
    by_number = {r['number']: r for r in refs}
    catalogues = {}
    for row in rows:
        path = id1 / ('harvest-%s.txt' % row['name'])
        if path.is_file():
            catalogues[row['name']] = harvest_refs(path.read_bytes())
    catalogued = set().union(*catalogues.values()) if catalogues else set()
    legacy = [row for row in rows if not row.get('chim')]
    own = {tuple(c): row for row in rows if 'frame' in row for c in row['cells']}
    missing, partial = [], []
    counts = dict(region_cell=0, catalogue=0, legacy_map=0)
    for number, frames in sorted(removed.items()):
        ref = by_number.get(number)
        if ref is None:
            missing.append(dict(ref=number, frames=frames, reason='not a placement of the harvest source'))
            continue
        cell = [int(math.floor(ref['position'][k] / CELL_UNITS)) for k in range(2)]
        region = own.get(tuple(cell))
        if region is not None:
            if number in catalogues.get(region['name'], ()):
                counts['region_cell'] += 1
            else:
                missing.append(dict(ref=number, cell=cell, frames=frames, map=region['name'], frame=region['frame'],
                                    reason="not in the catalogue of its own cell's CHIM region frame map"))
        elif number in catalogued:
            counts['catalogue'] += 1
        elif any(select(row, [ref]) for row in legacy):
            counts['legacy_map'] += 1
        elif partial_towns and set(frames) <= set(partial_towns):
            partial.append(dict(ref=number, cell=cell, frames=frames,
                                reason='a town with no harvest catalogue mechanism, in a partial-area test build'))
        else:
            missing.append(dict(ref=number, cell=cell, frames=frames,
                                reason='in no shipped catalogue and inside no legacy map'))
    without = []
    if frame_maps:
        without = sorted(row['name'] for row in rows if 'frame' in row and row['name'] in catalogues
                         and not frame_map_path(id1, row['name']).is_file())
    return dict(format=COVERAGE_FORMAT, chim_receipt_sha256=digest(receipt_path.read_bytes()),
                frames=len(parity), plants=len(removed), placed=counts,
                region_frame_catalogues=sum(1 for row in rows if 'frame' in row and row['name'] in catalogues),
                missing=missing, partial_area=partial, partial_towns=sorted(partial_towns),
                catalogues_without_frame_map=without,
                rule="every harvest placement the CHIM world leaves out is in a shipped catalogue (for a CHIM region "
                     "cell: its own cell's frame map catalogue) or inside a legacy map")


def require_chim_coverage(source, id1, work, *, data_files, chim_world, native=(), frame_maps=False,
                          report_name=COVERAGE_REPORT, partial_area=False):
    """chim_coverage on the image's plan, written to work/<report_name>; a ValueError naming the plants
    (reference, cell, frame, map) when any is left out. None without a CHIM world. partial_area (a MiniWind): the
    plants of a town with no harvest catalogue mechanism (unsupported_towns) are listed and printed as this test
    build's limit, not refused (HARVEST-CHIM-COVERAGE-ONE-AREA-48: a one-room Vivec MiniWind stopped after 20 minutes);
    every other build keeps the refusal."""
    if not chim_world or not (Path(chim_world) / 'chim-receipt.json').is_file():
        return None
    _, _, refs = held_placements(source, data_files)
    rows = plan_rows(id1, native, chim_regions(id1, chim_world))
    report = chim_coverage(id1, chim_world, refs, rows, frame_maps=frame_maps,
                           partial_towns=unsupported_towns(native, id1) if partial_area else ())
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / report_name).write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('Harvest CHIM coverage%s: %d plants the CHIM world leaves out (%d frames): %d in their CHIM region frame '
          'map catalogue, %d in another shipped catalogue, %d inside a legacy map; left out: %d; catalogues without '
          'their frame map: %d.' % (' (final payload)' if frame_maps else '', report['plants'], report['frames'],
                                    report['placed']['region_cell'], report['placed']['catalogue'],
                                    report['placed']['legacy_map'], len(report['missing']),
                                    len(report['catalogues_without_frame_map'])), flush=True)
    if report['partial_area']:
        print('[warning] Harvest CHIM coverage: %d plants of %s are not placed in this partial-area test build: the '
              'image ships no region table of the town, so no catalogue can carry them; listed in %s.'
              % (len(report['partial_area']), ', '.join(report['partial_towns']), report_name), flush=True)
    problems =['ref %s (cell %s, frame %s%s): %s' % (m['ref'], ','.join(map(str, m.get('cell') or ['?'])),
                                                     m.get('frame') or '/'.join(m['frames'][:3]),
                                                     ', map ' + m['map'] if m.get('map') else '', m['reason'])
                for m in report['missing']]
    problems += ['%s: catalogue without its CHIM region frame map' % n for n in report['catalogues_without_frame_map']]
    if problems:
        raise ValueError('Harvest CHIM coverage failed (HARVEST-CHIM-REGION-LOSS-41): %d plant(s) or catalogue(s) '
                         'left out; see %s: %s' % (len(problems), report_name, '; '.join(problems[:12])))
    return report


def native_towns(args):
    """Towns of the image's --chim-town outputs (tools/chim_town.py): on CHIM, no legacy region maps."""
    return [json.loads((Path(path) / 'entities.json').read_text(encoding='utf-8'))['town']
            for path in getattr(args, 'chim_town', None) or []]


def image_step(args, id1, work, *, jobs=None, seats=None):
    """build_aga.py finalize_image hook: install, print and summarize for build.json. seats: install's."""
    if not getattr(args, 'harvest', None):
        receipt = chim_room_receipt(getattr(args, 'chim_interiors', None))
        left = sorted(row['room'] for row in (receipt or {}).get('rooms', ()) if row.get('harvest_left_out'))
        if left:
            raise ValueError('Harvest: the CHIM rooms stage left harvestable plants out of %d room record(s) (%s), but '
                             'this image has no harvest source to place them: they would be lost '
                             '(CHIM-ROOM-HARVEST-DOUBLE-48)' % (len(left), ', '.join(left[:6])))
        print('[warning] No harvest source given: this image has no harvestable mushrooms '
              '(builder default is the harvest step; --no-harvest is for debugging only).', flush=True)
        return dict(status='not_requested')
    from check_world_map_heap import compile_target_sizes
    chim_world = getattr(args, 'chim_world', None)
    staging = install(args.harvest, id1, work, data_files=args.data_files,
                      sizes=compile_target_sizes(args.sdk)[0], jobs=jobs, native=native_towns(args),
                      chim_world=chim_world, chim_interiors=getattr(args, 'chim_interiors', None), seats=seats)
    if staging['chim_room_catalogues']:
        print('Harvest: %d CHIM rooms place their %d harvestable plants as harvest entities (left out of their '
              'records).' % (len(staging['chim_room_catalogues']),
                             sum(r['plants'] for r in staging['chim_room_catalogues'].values())), flush=True)
    print(f"Harvest: {staging['admitted']}/{staging['candidates']} maps with mushrooms admitted by the heap check, "
          f"{staging['plants']} plants, {staging['models']} shared models; not admitted: "
          f"{', '.join(staging['not_admitted']) or 'none'}.", flush=True)
    # Every placed plant must be pickable by the engine's pick rule (HARVEST-BITTERCOAST-29): replayed
    # offline on the final maps, before any disk is made.
    from harvest_pick_audit import audit as pick_audit, check as pick_check
    pick = pick_audit(id1, jobs, progress=None)
    (Path(work) / 'harvest-pick-audit.json').write_text(json.dumps(pick, indent=1) + '\n', encoding='utf-8',
                                                        newline='\n')
    failures = pick_check(pick)
    print(f"Harvest pick audit: {pick['plants']} plants in {pick['maps']} maps; cannot be picked: {len(failures)} "
          f"(earlier engine rule: {len(pick['unpickable_before'])}); no standing position in reach: "
          f"{len(pick['unreachable'])}; catalogues followed on CHIM maps: {len(pick['catalogues_without_map'])}.", flush=True)
    if failures:
        raise ValueError('Harvest pick audit: %d placed plants cannot be picked (%s); see harvest-pick-audit.json'
                         % (len(failures), ', '.join(map(str, failures[:10]))))
    # Fail fast, before the CHIM frame maps: every plant the CHIM world leaves out has a catalogue
    # (HARVEST-CHIM-REGION-LOSS-41); finalize_image runs it again on the final payload (frame_maps=True).
    coverage = require_chim_coverage(args.harvest, id1, work, data_files=args.data_files, chim_world=chim_world,
                                     native=native_towns(args), partial_area=bool(getattr(args, 'miniwind', False)))
    report = Path(work) / 'harvest-staging.json'
    return dict(status='installed', pick_audit={k: (len(pick[k]) if isinstance(pick[k], list) else pick[k]) for k in
                                                ('plants', 'maps', 'unpickable_before', 'unpickable_fixed', 'unreachable',
                                                 'catalogues_without_map')}, report=str(report.relative_to(Path(work).parent)), report_sha256=digest(report.read_bytes()),
                **{k: staging[k] for k in ('maps_considered', 'candidates', 'admitted', 'plants', 'models', 'families',
                                           'baked_removal', 'geometry_gate')},
                not_admitted=sorted(staging['not_admitted']), over_runtime_capacity=sorted(staging['over_runtime_capacity']),
                chim_region_catalogues=len(staging['chim_region_catalogues']),
                chim_room_catalogues=len(staging['chim_room_catalogues']),
                chim_coverage=None if coverage is None else dict(plants=coverage['plants'], placed=coverage['placed'],
                                                                 missing=len(coverage['missing'])))


def main(argv=None):
    from build_jobs import add_jobs, resolve_jobs
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('prepare', help='Builder step: shared models and placement source')
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--palette', type=Path, required=True, help='Scene palette (intro-scene/id1/gfx/palette.lmp)')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--interiors', choices=('on', 'off'), default='on',
                   help='Also the interior mushrooms (default on: picked in a room = gone and remembered, '
                        'HARVEST-INTERIOR-PICK-47); off: the earlier exterior-only source, interior plants baked')
    add_jobs(p)
    args = parser.parse_args(argv)
    receipt = prepare(args.data_files, args.palette, args.out, jobs=resolve_jobs(args.jobs),
                      interiors=args.interiors == 'on')
    print(f"Harvest source: {receipt['placements']} placements ({receipt['interior_placements']} interior, "
          f"{len(receipt['interior_refused'])} interior left baked), {len(receipt['models'])} shared models.",
          flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
