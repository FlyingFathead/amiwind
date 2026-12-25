#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every light the game's masters place, per cell and room, against what a build carries; the homes at night; the
memory a light costs (LIGHT-SOURCE-PARITY-SWEEP-76).

What is counted: every placed reference of a light record (LIGH) in every cell of the masters read (the base game and
the expansions, merged as the game merges them: src/mwad/masters.py), a deleted reference left out. A light is
  fixed    placed in a cell; its record may let the player pick it up (the Can Carry flag, 0x2): 'carry' in its row;
  carried  held by a person or a creature (an NPC_ or CREA record whose inventory, NPCO, names a light record with the
           Can Carry flag): counted apart, per actor record and per placed actor (the 'carried' block).

The build's routes for a placed light (tools/world_parity.py light_route; no other route of the image lights one):
  room light bake  an interior: the room's scenery index (its "lighting": tools/interior_lighting.py cell_lighting, the
                   bake input of the CHIM rooms stage, tools/chim/interior.py) lists the light with its radius, colour and
                   flags; the stage bakes one light level and one tint per placement from them (point_light,
                   point_colour). Matched by the index's own light reference at the same position, else by position
                   within MATCH units after the index's own offset (a room stage may move its whole cell).
  lamp table       an exterior, a district the build presents as exterior cells included: id1/world/lamps.awl
                   (tools/light_sources.py lamp_table, the night lighting stage), one row per light by cell and position
                   with its radius, class and colour class.

States (one per light):
  carried   a route holds it and every value it carries equals the original's;
  wrong     a route holds it and a value differs: radius, colour (an interior: the RGB; an exterior: the colour class) or
            flags (an interior: the flags word; an exterior: the class the table keeps in their place);
  off       the original gives it no light (the Off by Default flag, 0x20): a pass whatever the route;
  left out  no route, for a reason the build states: a darkener outdoors (the lamp table holds no light that subtracts);
  missing   no route and no stated reason; the reason says where it is lost (its room has no bake input in the run, its
            room's bake does not use it, the lamp table does not carry it), with the builder's own per-light row of
            RUN/world-parity.json beside it when the run has one ('builder': its bake and state).
A bake input or table row that matches no light of the masters (a lava pool's glow, tools/lava.py) is counted per cell
as 'added', never as a light of the original.

What the engine makes of what is carried (counted apart as 'effects'; a carried light can still look wrong):
  negative as light   an interior darkener (0x4) the room bake adds as light: interior_lighting.point_light and
                      point_colour do not read the flag (LIGHT-NEGATIVE-31);
  animation baked still  an interior light that flickers or pulses (0x8, 0x40, 0x80, 0x100), baked as one fixed level
                      (the room records hold no animation);
  radius not used     an exterior row: the engine lights every lamp with the torch radius times aw_lamp_radius
                      (engine/aga/src/aw_lamps.c AW_LampUpdate), LAMP_REACH original units at the defaults, whatever the
                      row's radius, so a light whose own radius differs reaches another distance;
  flicker by class    an exterior row: the engine flickers torches, fires and candles and holds every other class steady
                      (aw_lamps.c LAMP_FLICKERS), so a light whose own flags animate otherwise is drawn otherwise.
The exterior rows keep the colour as a class only (warm, cool, neutral; the engine draws a cool row blue), never the RGB.
A darkener outdoors that is left out is counted with them as 'darkener left out outdoors'. Each effect carries its count,
SAMPLES sample places (one light of each of the cells with the most of it: map id, side, game, cell, position, record
id) and what we do and what OpenMW does, file:line (EFFECT_NOTES; OpenMW's source at OPENMW_COMMIT).

THE HOMES AT NIGHT ('homes'): an interior cell (DATA flag 0x1 without the 'behave like exterior' flag 0x80, not a
district the build presents as exterior cells) is a home when
  'name'  its name holds a dwelling word (HOME_WORDS) and no public word (PUBLIC_WORDS), or
  'bed'   it holds a bed (an activator whose script begins 'bed', tools/world_parity.py BED_SCRIPT) owned (the reference's
          ANAM) by a person placed in that same cell, and its name holds no public word.
Per home: the original's lighting (the AMBI ambient and sunlight colours, its placed lights: the original's interior
lighting does not follow the hour, docs/chim/LIGHTING.md), ours (the bake input), the people placed and those carrying a
light, whether the original takes carried lights out there at any hour (sleeping allowed and ambient R+G+B at most
night_lighting.DARK_AMBIENT: OpenMW useTorches as tools/night_lighting.py torch_rooms reads it) and whether ours does
(world/torch-rooms.awt), the window placements (a model or id naming a window), and the memory.

THE MEMORY ('memory'; sizes from the engine and builder source, a field 4 bytes on the 68k, computed, not measured):
  room placement light  0 bytes: the level (8 bits) and the tint (3 bits) ride in the placed record's existing 16-bit
                        flags (tools/chim/interior.py with_light); a light adds nothing at run time, and its bake input is
                        not in the image;
  room flames           the drawn flames of a room's fire emitters are entity rows of its room map (image/
                        chim-interiors.json 'flames' entity_bytes), resident while the room is loaded;
  dynamic lights        cl_dlights: MAX_DLIGHTS of DLIGHT_BYTES (engine/aga/src/client.h), one fixed array shared by the
                        player's torch, the carried lights (CARRIED_LIGHTS a frame, at most CARRIED_LIGHTS_MAX), the
                        night lamps (LAMP_LIGHTS, at most LAMP_LIGHTS_MAX) and the magic lights;
  night lamps           LAMP_ROW_BYTES a row on disk, read at a cell change; LAMP_CACHE cached lamps of LAMP_BYTES
                        (aw_lamps.c lamp_t) and LAMP_CACHE links of LAMP_LINK_BYTES, fixed arrays.
A home's resident light toll = its flame rows' bytes (level and tint cost nothing). With every light of the original
kept, the bake inputs add 0 resident bytes; the flame rows a missing light's fire emitters would add are NOT CHECKED.
Every home also carries 'as_dynamic' (as_dynamic): what it would take to draw every light of it that gives light as its
own dynamic light, against the engine's slots; the COSTLIEST homes by light toll are named in 'costliest'.

lights.json (schema amiwind-light-census-1):
  {'schema', 'seconds',
   'run': {name, path, masters, source_commit, lighting_type, room_indexes, room_cells, lamp_rows, lava_rows,
           parity_rows, torch_rooms, night_window_maps},
   'totals': {'all'|'interior'|'exterior': COUNTS}, 'masters': {master: {'all'|'interior'|'exterior': COUNTS}},
   'lands': {land: COUNTS},
     COUNTS = {original, giving_light, ours, carried, wrong, off, left_out, missing, wrong_radius, wrong_colour,
               wrong_flags, added, effects: {effect: n}}
   'cells': [CELL ...] ranked by missing, then by original; CELL = COUNTS + {cell, side, land, region, game, master,
             grid, map, reasons: {reason: n}, builder: {"bake / state": n}, missing_at: [{reference, id, position}],
             wrong_at: [{reference, id, what, original, ours}]} (at most EXAMPLES of each),
   'worst': [the WORST cells with the most missing lights: their cell labels],
   'gaps': [{state, reason, count, cells: {cell: n}}],
   'carried': {records, light_ids, placed: {side: n}, indoors, indoors_out_original, indoors_out_ours, out_differs,
               table_carriers, table_missing: [ids], radius_differs: [ids], budget: {...}},
   'added_kinds': {'lava glow'|'other'|'lamp row': n},
   'effects': {effect: {count, cells, by_game, samples: [{map, side, game, cell, position, id, reference, radius,
               flags, class, in_cell}], ours, openmw, openmw_commit}},
   'homes': {rule, count, by_why: {why: n}, toll_bytes, toll_bytes_all_kept, over_slots_all_dynamic,
             costliest: [cell], rows: [HOME]},
     HOME = {cell, land, why, map, no_sleep, ambient, sunlight, original, giving_light, ours, missing, wrong, animated,
             negative, windows, people, carriers, torches_out_original, torches_out_ours, placements, record_bytes,
             flame_rows, flame_bytes, light_bytes, dynamic_lights_night_ours,
             as_dynamic: {lights, slots, slots_free, over_slots, added_bytes, lamp_route_bytes, over_lamp_cache}}
   'memory': {...}}
--full FILE: every light's row (private: reference numbers and positions). The run ledger (--runs, default
runs.jsonl beside --out): one JSON line appended per run, never rewritten ({when, run, run_path, source_commit, masters,
totals, homes, toll_bytes, lights_json}). --tracker FILE: the unified tracker's figures of this run (schema
amiwind-light-sources-1: {build, masters, measured: {name: count}, gaps: [{state, what, count, cells}]}), counts and
plain words only; docs/light-sources.json is the newest run's, which tools/complete_game.py measure draws its Light
sources row from.

    python3 tools/light_census.py --data-files DIR --run RUN [--out FILE] [--md FILE] [--full FILE] [--runs FILE]
                                  [--tracker FILE] [--masters LIST] [--jobs N]

NOT CHECKED here: what the engine draws in play (the baked levels on screen, the lamps lit at a spot); the fire light
rows of the frame maps (aw_flame_light, tools/chim/flames.py); a carried light named through a levelled item list.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

SCHEMA = 'amiwind-light-census-1'
FILE_NAME = 'lights.json'
FULL_NAME = 'lights-full.json'
MD_NAME = 'LIGHTS.md'
RUNS_NAME = 'runs.jsonl'
ID1 = Path('image/boot/id1')
LAMPS = ID1 / 'world/lamps.awl'
TORCH_ROOMS = ID1 / 'world/torch-rooms.awt'
NIGHT_WINDOWS = ID1 / 'world/night-windows.txt'
ACTOR_SHEETS = ID1 / 'mwscript.awm'
INTERIORS = Path('image/chim-interiors.json')
ROOM_HEAP = Path('image/chim-room-heap.json')
RECEIPT = Path('image/chim-receipt.json')
PARITY = Path('world-parity.json')
# the room scenery indexes a run bakes (tools/world_parity.py ROOM_INDEXES: the CHIM room stages' work folders)
ROOM_INDEXES = ('*/scene/area-work/*/source/scenery-index.json', '*/area-work/*/source/scenery-index.json',
                '*/*-source/scenery-index.json')

CARRIED, WRONG, OFF, LEFT_OUT, MISSING = 'carried', 'wrong', 'off', 'left out', 'missing'
STATES = (CARRIED, WRONG, OFF, LEFT_OUT, MISSING)
IN_BUILD = frozenset((CARRIED, WRONG))
ROOM_LIGHT, LAMP_TABLE = 'room light bake', 'lamp table'
SIDES = ('interior', 'exterior')
CAN_CARRY, NEGATIVE, FLICKER, OFF_DEFAULT = 0x2, 0x4, 0x8, 0x20
FLICKER_SLOW, PULSE, PULSE_SLOW = 0x40, 0x80, 0x100
ANIMATED = FLICKER | FLICKER_SLOW | PULSE | PULSE_SLOW
CELL_INTERIOR, CELL_NO_SLEEP, CELL_LIKE_EXTERIOR = 0x1, 0x4, 0x80
MATCH = 0.2                  # original units: world_parity.light_route's position match
EXAMPLES = 6
WORST = 30
NEGATIVE_AS_LIGHT, BAKED_STILL = 'negative as light', 'animation baked still'
RADIUS_NOT_USED, FLICKER_BY_CLASS = 'radius not used', 'flicker by class'
EFFECTS = (NEGATIVE_AS_LIGHT, BAKED_STILL, RADIUS_NOT_USED, FLICKER_BY_CLASS)
FLICKER_CLASSES = frozenset(('torch', 'fire', 'candle'))     # aw_lamps.c LAMP_FLICKERS (codes 2, 3, 4)

# the engine's numbers the memory block names (tests/test_light_census.py reads each back from the engine source)
MAX_DLIGHTS = 32             # engine/aga/src/client.h MAX_DLIGHTS
DLIGHT_BYTES = 32            # client.h dlight_t: origin (3 floats), radius, die, decay, minlight, key
LAMP_CACHE = 256             # aw_lamps.c LAMP_CACHE
LAMP_BYTES = 52              # aw_lamps.c lamp_t: origin (3 floats), radius, lit_since, off_since, 5 ints, 2 unsigned
LAMP_LINK_BYTES = 8          # aw_lamps.c lamp_links: row, ref
LAMP_ROW_BYTES = 20          # tools/light_sources.py LAMP_ROW, aw_lamps.c LAMP_ROW
TORCH_RADIUS = 192           # aw_torch.c aw_torch_radius default, map units
LAMP_RADIUS = 1.0            # aw_lamps.c aw_lamp_radius default
MAP_SCALE = 4                # original units per map unit (aw_lamps.c: squared distance / 16)
LAMP_REACH = int(TORCH_RADIUS * LAMP_RADIUS * MAP_SCALE)    # original units a night lamp reaches at the defaults
LAMP_LIGHTS, LAMP_LIGHTS_MAX = 2, 4                        # aw_lamp_lights default; aw_torch.h AW_LAMP_LIGHT_COUNT
CARRIED_LIGHTS, CARRIED_LIGHTS_MAX = 2, 5                  # aw_guard_torch.c aw_carried_lights; AW_GUARD_TORCH_LIGHT_COUNT
CARRIED_VISIBLE = 32                                       # aw_guard_torch.c GUARD_VISIBLE
PLAYER_TORCH = 1                                           # the player's own carried light, one dynamic light

DARKENER_OUTDOORS = 'darkener left out outdoors'
SAMPLES = 5                  # sample places per effect: one light of each of the cells it is most in
COSTLIEST = 20               # the homes with the largest resident light toll, shown with their dynamic light cost
OPENMW_COMMIT = 'c0790fc755'                                # the OpenMW tree the notes below were read from
# What we do and what OpenMW does with each effect (file:line; OpenMW's at OPENMW_COMMIT).
EFFECT_NOTES = {
    NEGATIVE_AS_LIGHT: (
        'the room bake adds its colour as light: tools/interior_lighting.py point_light (line 202) and point_colour '
        '(line 222) do not read the Negative flag',
        'the colour is negated, so the light takes away what the others give (components/sceneutil/lightutil.cpp:'
        '129-135)'),
    BAKED_STILL: (
        'one fixed level and tint in the placed record (tools/chim/interior.py with_light, line 225); the room records '
        'hold no animation',
        'each placed light gets a controller of the kind its flags name (components/sceneutil/lightutil.cpp:142-154): '
        'the brightness walks 15 times a second by 0.1 (0.05 for the slow kinds), a flicker towards a random level '
        'between 0.25 and 1, a pulse between 0.25 and 1 (components/sceneutil/lightcontroller.cpp:49-67)'),
    RADIUS_NOT_USED: (
        'every night lamp is lit with the torch radius times aw_lamp_radius, %d original units at the defaults '
        '(engine/aga/src/aw_lamps.c:255), whatever its own radius' % LAMP_REACH,
        'the record radius (at least 16) sets the reach and the fall-off (components/sceneutil/lightutil.cpp:121-125, '
        'configureLight 45-92); the light reaches that radius times the light radius multiplier (components/sceneutil/'
        'lightmanager.cpp:583), and an object takes the lights with the largest radius against the squared distance '
        'first (lightmanager.cpp:739-753)'),
    FLICKER_BY_CLASS: (
        'the engine flickers a torch, fire or candle row and holds every other kind steady (engine/aga/src/aw_lamps.c:'
        '48 LAMP_FLICKERS, used at line 112)',
        'the animation follows the record flags (Flicker, Flicker Slow, Pulse, Pulse Slow: components/sceneutil/'
        'lightutil.cpp:145-152, components/sceneutil/lightcontroller.cpp:49-67), never the kind of light'),
    DARKENER_OUTDOORS: (
        'the lamp table carries no light that takes light away (tools/light_sources.py lamp_table, lines 189-202): the '
        'darkener is not in the image',
        'a darkener takes light away outdoors as indoors: its colour is negated whatever the cell (components/'
        'sceneutil/lightutil.cpp:129-135)'),
}
# THE UNIFIED TRACKER'S FIGURES (--tracker, docs/light-sources.json): the newest run's counts, which tools/
# complete_game.py draws its "Light sources" row from (counts and plain words only).
TRACKER_SCHEMA = 'amiwind-light-sources-1'
GAP_WORDS = {
    'no light bake input of its room is in this run': 'in a room the build made no light bake input for',
    "its room's light bake input holds no light at all": 'in a room whose light bake input holds none',
    "its room's light bake input does not hold it": 'left out of their room\'s light bake input',
    'the lamp table does not carry it': 'outdoors, not in the lamp table',
    'the image has no lamp table': 'outdoors, with no lamp table in the image',
}
DISTRICT_WORDS = 'in a district presented as exterior cells, which the lamp table does not read'
DARKENER_WORDS = 'darkeners outdoors, which the lamp table cannot carry'

HOME_WORDS = re.compile(r"\b(house|home|manor|shack|hut|yurt|hovel|cabin|farmhouse|farm|tent|dwelling|residence"
                        r"|homestead|cottage|longhouse)\b", re.I)
PUBLIC_WORDS = re.compile(r"\b(guild|temple|tradehouse|cornerclub|club|inn|tavern|hostel|fort|legion|council|shrine"
                          r"|tomb|cave|cavern|grotto|mine|prison|barracks|canton|chapel|plaza|waistworks|underworks"
                          r"|sewers|ruin|ruins|stronghold|dungeon|arena|palace|castle|tower|keep|hall|office|ship"
                          r"|outpost|camp|shop|store|smith|trader|pawnbroker|bookseller|clothier|alchemist|enchanter"
                          r"|apothecary|outfitter|healer|library|museum|lighthouse|warehouse|storage|vault)\b", re.I)
BED_SCRIPT = 'bed'           # tools/world_parity.py BED_SCRIPT
WINDOW = re.compile(r'window', re.I)
LAND_GAME = {'Vvardenfell': 'base game', 'Mournhold': 'Tribunal', 'Solstheim': 'Bloodmoon'}
MASTER_GAME = {'morrowind.esm': 'base game', 'tribunal.esm': 'Tribunal', 'bloodmoon.esm': 'Bloodmoon'}


def position_key(position):
    """A position (original units, the float32 the master stores) as the light routes match it (world_parity)."""
    return tuple(round(float(v), 1) for v in position[:3])


def near(a, b, limit=MATCH):
    return all(abs(x - y) <= limit for x, y in zip(a, b))


# ---------------------------------------------------------------------------------------------------- the masters

def carriers_of(raw, lights):
    """{folded actor id: {'tag', 'light', 'radius', 'flags'}} of the NPC_ and CREA records of RAW (a merged master)
    whose inventory (NPCO) names a light it can carry (the Can Carry flag): the first such entry, the one the original
    equips (OpenMW actors.cpp updateEquippedLight; tools/mwscript/actors.py carried_light)."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag not in ('NPC_', 'CREA') or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        name = first(fields, 'NAME')
        if not name or any(k == 'DELE' for k, _ in fields):
            continue
        ident = string(name, 'NAME', errors='replace').casefold()
        for key, value in fields:
            if key != 'NPCO' or len(value) != 36:
                continue
            count = struct.unpack_from('<i', value)[0]
            item = value[4:].split(b'\0', 1)[0].decode('cp1252', 'replace').casefold()
            light = lights.get(item)
            if count and light and light['flags'] & CAN_CARRY:
                out[ident] = {'tag': tag, 'light': item, 'radius': light['radius'], 'flags': light['flags']}
                break
    return out


def cell_headers(raw):
    """{folded interior cell name: {'name', 'flags', 'ambi', 'ambient', 'sunlight'}} of RAW (a merged master: one
    header per cell). A cell without an AMBI is dark (ambient and sunlight 0: mwad.interior, INTERIOR-NO-AMBI-66)."""
    from mwad.esm import records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        header = {}
        for key, value in subrecords(payload):
            if key == 'FRMR':
                break
            header.setdefault(key, value)
        data = header.get('DATA', b'')
        if len(data) < 4:
            continue
        bits = struct.unpack_from('<I', data)[0]
        if not bits & CELL_INTERIOR:
            continue
        name = string(header.get('NAME', b''), 'NAME', errors='replace')
        ambi = header.get('AMBI') or b''
        has = len(ambi) >= 16
        out[name.casefold()] = {'name': name, 'flags': bits, 'ambi': has,
                                'ambient': list(ambi[:3]) if has else [0, 0, 0],
                                'sunlight': list(ambi[4:7]) if has else [0, 0, 0]}
    return out


def torches_out(header):
    """Whether the original takes carried lights out in the interior cell of HEADER at any hour: sleeping allowed and
    ambient R + G + B at most DARK_AMBIENT (tools/night_lighting.py torch_rooms, OpenMW useTorches)."""
    from night_lighting import DARK_AMBIENT
    return bool(header) and not header['flags'] & CELL_NO_SLEEP and sum(header['ambient']) <= DARK_AMBIENT


def read_source(raw, places=None):
    """What the census takes from RAW (the merged master of the masters read): {'lights': [ROW] every placed light,
    'cells': {folded interior name: FACTS}, 'headers': cell_headers, 'carriers': carriers_of, 'placed_carriers':
    [{reference, id, cell, side}], 'unresolved': n}. PLACES: the districts the build presents as exterior cells
    (prepare_focus.presented_places), walked as the build walks them (prepare_focus.cells_presented). ROW: reference
    (stable id), master, cell, grid, interior (the cell's own flag), presented, side, id, model, position, radius,
    colour, flags, class, carry. FACTS (interior cells): people (ids placed), beds [(owner)], windows, carriers."""
    import prepare_focus as pf
    from light_sources import light_records
    from ref_identity import RefIdentityError, split, stable_ref
    from world_parity import records_index
    scripts = {}
    index = records_index(raw, scripts)
    lights = light_records(raw)
    carriers = carriers_of(raw, lights)
    presented = {name.casefold() for name in (places or {})}
    rows, cells, placed_carriers, unresolved = [], {}, [], 0
    for cell, interior, grid, _region, refs in pf.cells_presented(raw, places):
        is_presented = (cell or '').casefold() in presented
        side = 'interior' if interior and not is_presented else 'exterior'
        facts = cells.setdefault(cell.casefold(), {'people': set(), 'beds': [], 'windows': 0, 'carriers': 0}) \
            if side == 'interior' else None
        for ref in refs:
            if 'DELE' in ref or 'NAME' not in ref:
                continue
            ident = ref['NAME'].split(b'\0')[0].decode('cp1252', 'replace').casefold()
            record = index.get(ident)
            if record is None:
                unresolved += 1
                continue
            tag, model = record
            try:
                reference = stable_ref(pf.MASTER, ref['number'])
            except RefIdentityError:
                unresolved += 1
                continue
            data = ref.get('DATA', b'')
            position = struct.unpack_from('<3f', data) if len(data) == 24 else None
            if facts is not None:
                if tag in ('NPC_', 'CREA'):
                    facts['people'].add(ident)
                if tag == 'ACTI' and scripts.get(ident, '').startswith(BED_SCRIPT):
                    owner = ref.get('ANAM', b'').split(b'\0', 1)[0].decode('cp1252', 'replace').strip().casefold()
                    facts['beds'].append(owner)
                if WINDOW.search(model or '') or WINDOW.search(ident):
                    facts['windows'] += 1
            if tag in ('NPC_', 'CREA') and ident in carriers:
                placed_carriers.append({'reference': reference, 'id': ident, 'cell': cell, 'side': side})
                if facts is not None:
                    facts['carriers'] += 1
            if tag != 'LIGH' or ident not in lights or position is None:
                continue
            light = lights[ident]
            rows.append({'reference': reference, 'master': split(reference)[0], 'cell': cell or '',
                         'grid': None if side == 'interior' else [int(grid[0]), int(grid[1])],
                         'interior': bool(interior), 'presented': is_presented, 'side': side, 'id': ident,
                         'model': model, 'position': list(position_key(position)), 'radius': light['radius'],
                         'colour': list(light['colour']), 'flags': light['flags'], 'class': light['class'],
                         'carry': bool(light['flags'] & CAN_CARRY)})
    return {'lights': rows, 'cells': cells, 'headers': cell_headers(raw), 'carriers': carriers,
            'placed_carriers': placed_carriers, 'unresolved': unresolved}


def read_masters(data_files, masters=None, places=None):
    """(masters, source, facts) of the game masters in DATA_FILES: read_source of their merge, and the places facts
    (tools/flora_fauna_census.py source_facts: which master first defines each room and region) of each master read
    on its own."""
    from container_census import present_masters
    from flora_fauna_census import source_facts
    from mwad.masters import _paths, master_bytes
    from mwad.paths import resolve_data_files
    data = resolve_data_files(Path(data_files))
    masters = tuple(masters) if masters else present_masters(data)
    source = read_source(master_bytes(data, masters), places)
    facts = source_facts([(name, path.read_bytes()) for name, path in _paths(data, masters)])
    return masters, source, facts


# ---------------------------------------------------------------------------------------------------- the run

def room_of(path):
    """The room map name of a scenery index path (its work folder: area-work/<room>/source/scenery-index.json)."""
    p = Path(path)
    return p.parent.parent.name if p.parent.name == 'source' else p.parent.name


def index_lights(paths):
    """[{'room', 'cell', 'lights': [[stable reference or None, position key, radius, colour, flags]]}] of the room
    scenery indexes PATHS: each light of the index's "lighting" named by the index's own light reference at the same
    position (in order, when several stand at one place), else None (a light with no model is not in a scenery
    export). One pool task."""
    from room_item_census import stable_of_merged
    out = []
    for path in paths:
        try:
            doc = json.loads(Path(path).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        lights = (doc.get('lighting') or {}).get('lights')
        if not isinstance(lights, list) or not doc.get('cell'):
            continue
        at = {}
        for r in doc.get('references') or ():
            if r.get('type') == 'LIGH' and len(r.get('position') or ()) >= 3 and 'number' in r:
                at.setdefault(position_key(r['position']), []).append(stable_of_merged(r['number']))
        taken, rows = Counter(), []
        for light in lights:
            pos = light.get('position') or ()
            if len(pos) < 3:
                continue
            key = position_key(pos)
            named = at.get(key, ())
            ref = named[taken[key]] if taken[key] < len(named) else None
            taken[key] += 1
            rows.append([ref, list(key), int(light.get('radius') or 0),
                         [int(c) for c in (light.get('color') or (0, 0, 0))[:3]], int(light.get('flags') or 0)])
        out.append({'room': room_of(path), 'cell': str(doc['cell']).casefold(), 'lights': rows})
    return out


def read_rooms(run, jobs=None):
    """{folded cell: [index_lights entry]} of every room scenery index of RUN, and how many were read."""
    from build_jobs import resolve_jobs
    from build_parallel import ordered_map
    run = Path(run)
    paths = sorted({str(p) for pattern in ROOM_INDEXES for p in run.glob(pattern)})
    jobs = max(1, min(resolve_jobs(jobs), len(paths) or 1))
    size = max(1, -(-len(paths) // (4 * jobs)))
    groups = [paths[k:k + size] for k in range(0, len(paths), size)]
    sizes = {p: Path(p).stat().st_size for p in paths}
    rooms = {}
    for found in (ordered_map(index_lights, groups, jobs, cost=lambda g: sum(sizes[p] for p in g)) if groups else ()):
        for entry in found:
            rooms.setdefault(entry['cell'], []).append(entry)
    return rooms, len(paths)


def lamp_rows(path):
    """({(cell x, cell y): {position key: [(radius, class code, colour code)]}}, rows, lava glow rows) of a light
    source table (id1/world/lamps.awl: 'AWL1', u32 count, rows of light_sources.LAMP_ROW), None when absent."""
    from light_sources import LAMP_ROW, LAVA_GLOW_CLASS
    path = Path(path)
    if not path.is_file():
        return None, 0, 0
    raw = path.read_bytes()
    if raw[:4] != b'AWL1':
        raise ValueError('%s: not a light source table' % path)
    count = struct.unpack_from('<I', raw, 4)[0]
    out, lava = {}, 0
    for k in range(count):
        cx, cy, x, y, z, radius, cls, colour = LAMP_ROW.unpack_from(raw, 8 + k * LAMP_ROW.size)
        if cls == LAVA_GLOW_CLASS:
            lava += 1
            continue
        out.setdefault((cx, cy), {}).setdefault(position_key((x, y, z)), []).append((radius, cls, colour))
    return out, count, lava


def torch_room_keys(path):
    """{room_hash} of world/torch-rooms.awt ('AWTR', u32 count, u32 keys), None when absent."""
    path = Path(path)
    if not path.is_file():
        return None
    raw = path.read_bytes()
    if raw[:4] != b'AWTR':
        raise ValueError('%s: not a torch room table' % path)
    count = struct.unpack_from('<I', raw, 4)[0]
    return set(struct.unpack_from('<%dI' % count, raw, 8))


def table_carriers(path):
    """{folded actor id: radius} of the actors whose row in the actor table (id1/mwscript.awm, tools/mwscript/
    actors.py) holds a carriable light item (AITM kind other, type OTHER_CARRIED_LIGHT; its radius in the armour
    rating's field), None without a table."""
    path = Path(path)
    if not path.is_file():
        return None
    from mwscript import awms
    from mwscript.actors import AINV_BYTES, AITM_BYTES, ITEM_OTHER, OTHER_CARRIED_LIGHT, read_actor
    f = awms.read(path.read_bytes())
    if 'ACTB' not in f:
        return None
    names = awms.strings(f)
    lit = {}
    for i in range(f.get('AITM_rows', 0)):
        _ident, kind, typ, _condition, rating = struct.unpack_from('>HBBHH', f['AITM'], AITM_BYTES * i)
        if kind == ITEM_OTHER and typ == OTHER_CARRIED_LIGHT:
            lit[i] = rating
    out = {}
    for i in range(f.get('ACTB_rows', 0)):
        r = read_actor(f['ACTB'], i, f['ACTB_rows'])
        for j in range(r['inv_count']):
            item = struct.unpack_from('>H', f['AINV'], AINV_BYTES * (r['inv_first'] + j))[0]
            if item in lit:
                out[names[r['id']].casefold()] = lit[item]
                break
    return out


def parity_rows(path):
    """{stable reference: (bake, state)} of a run's per-light world parity table (RUN/world-parity.json 'lights',
    tools/world_parity.py LIGHT_COLUMNS), {} without one."""
    path = Path(path)
    if not path.is_file():
        return {}
    table = json.loads(path.read_text(encoding='utf-8')).get('lights') or {}
    columns = table.get('columns') or []
    if not {'reference', 'bake', 'state'} <= set(columns):
        return {}
    at = {c: columns.index(c) for c in ('reference', 'bake', 'state')}
    return {row[at['reference']]: (row[at['bake']] or '', row[at['state']] or '') for row in table.get('rows') or ()}


def room_records(run):
    """{room map name: {'flame_rows', 'flame_bytes', 'placements', 'record_bytes'}} of the image's room records
    (image/chim-interiors.json, image/chim-room-heap.json)."""
    run = Path(run)
    out = {}
    if (run / INTERIORS).is_file():
        for r in json.loads((run / INTERIORS).read_text(encoding='utf-8')).get('rooms') or ():
            flames = r.get('flames') or {}
            out.setdefault(r.get('room'), {}).update(flame_rows=int(flames.get('written') or 0),
                                                     flame_bytes=int(flames.get('entity_bytes') or 0))
    if (run / ROOM_HEAP).is_file():
        for name, r in (json.loads((run / ROOM_HEAP).read_text(encoding='utf-8')).get('rooms') or {}).items():
            out.setdefault(name, {}).update(placements=int(r.get('placements') or 0),
                                            record_bytes=int(r.get('record_bytes') or 0))
    return out


def read_run(run, jobs=None, log=print):
    """Everything the census reads of a finished build RUN."""
    run = Path(run)
    rooms, indexes = read_rooms(run, jobs)
    log('  %d room scenery indexes read: %d cells, %d lights in their bake inputs' % (
        indexes, len(rooms), sum(len(e['lights']) for v in rooms.values() for e in v)))
    lamps, lamp_count, lava = lamp_rows(run / LAMPS)
    log('  lamp table: %s' % ('none' if lamps is None else '%d rows (%d lava glow)' % (lamp_count, lava)))
    receipt = run / RECEIPT
    lighting = None
    if receipt.is_file():
        lighting = (json.loads(receipt.read_text(encoding='utf-8')).get('lighting') or {}).get('type')
    windows = run / NIGHT_WINDOWS
    return {'rooms': rooms, 'room_indexes': indexes, 'lamps': lamps, 'lamp_rows': lamp_count, 'lava_rows': lava,
            'torch_rooms': torch_room_keys(run / TORCH_ROOMS), 'table_carriers': table_carriers(run / ACTOR_SHEETS),
            'parity': parity_rows(run / PARITY), 'records': room_records(run), 'lighting_type': lighting,
            'night_window_maps': (len([line for line in windows.read_text(encoding='ascii').splitlines() if line.strip()])
                                  if windows.is_file() else None)}


# ---------------------------------------------------------------------------------------------------- the judgement

def expected_lamp(row):
    """(radius, class code, colour code) the lamp table writes for the light ROW (light_sources.lamp_table)."""
    from light_sources import COLOUR_CODES, LIGHT_CLASS_CODES, colour_class
    return (min(row['radius'], 65535), LIGHT_CLASS_CODES.get(row['class']), COLOUR_CODES[colour_class(row['colour'])])


def room_side(rows, rooms):
    """({stable reference: (radius, colour, flags, room)}, {folded cell: [LOOSE]}) of the rooms' bake inputs: the named
    lights by reference, the others (LOOSE: {'key', 'values', 'room', 'used'}) by position moved back by their index's
    offset (a named light of the same index: its index position less its placed one; none named: as they stand)."""
    placed = {r['reference']: r['position'] for r in rows if r['side'] == 'interior'}
    by_ref, loose = {}, {}
    for cell, entries in rooms.items():
        for entry in entries:
            offset = (0.0, 0.0, 0.0)
            for ref, key, *_ in entry['lights']:
                if ref in placed:
                    offset = tuple(a - b for a, b in zip(key, placed[ref]))
                    break
            for ref, key, radius, colour, flags in entry['lights']:
                values = (radius, list(colour), flags, entry['room'])
                if ref in placed:
                    by_ref.setdefault(ref, values)
                    continue
                loose.setdefault(cell, []).append({'key': tuple(k - o for k, o in zip(key, offset)),
                                                   'values': values, 'room': entry['room'], 'used': False})
    return by_ref, loose


def judge(rows, run):
    """Every light ROW of read_source gets 'route', 'state', 'what' (the values that differ), 'ours' (what the route
    carries), 'effects' and, missing or left out, 'reason'; returns {folded cell: lights added} (bake inputs and table
    rows matching no light of the masters)."""
    by_ref, loose = room_side(rows, run.get('rooms') or {})
    lamps = run.get('lamps')
    used = Counter()
    parity = run.get('parity') or {}
    for r in rows:
        route, ours, what, effects = None, None, [], []
        if r['side'] == 'interior':
            got = by_ref.get(r['reference'])
            if got is None:
                for cand in loose.get(r['cell'].casefold(), ()):
                    if not cand['used'] and near(cand['key'], r['position']):
                        cand['used'] = True
                        got = cand['values']
                        break
            if got is not None:
                route = ROOM_LIGHT
                ours = {'radius': got[0], 'colour': got[1], 'flags': got[2], 'map': got[3]}
                if got[0] != r['radius']:
                    what.append('radius')
                if list(got[1][:3]) != list(r['colour'][:3]):
                    what.append('colour')
                if got[2] != r['flags']:
                    what.append('flags')
                if got[2] & NEGATIVE and not got[2] & OFF_DEFAULT:
                    effects.append(NEGATIVE_AS_LIGHT)
                if got[2] & ANIMATED and not got[2] & OFF_DEFAULT:
                    effects.append(BAKED_STILL)
        elif lamps is not None and r['grid']:
            cands = lamps.get(tuple(r['grid']), {}).get(tuple(r['position']), ())
            slot = (tuple(r['grid']), tuple(r['position']))
            if used[slot] < len(cands):
                got = cands[used[slot]]
                used[slot] += 1
                route = LAMP_TABLE
                ours = {'radius': got[0], 'class_code': got[1], 'colour_code': got[2]}
                radius, cls, colour = expected_lamp(r)
                if got[0] != radius:
                    what.append('radius')
                if got[2] != colour:
                    what.append('colour')
                if got[1] != cls:
                    what.append('flags')
                if r['radius'] != LAMP_REACH:
                    effects.append(RADIUS_NOT_USED)
                if bool(r['flags'] & ANIMATED) != (r['class'] in FLICKER_CLASSES):
                    effects.append(FLICKER_BY_CLASS)
        r['route'], r['ours'], r['what'], r['effects'] = route, ours, what, effects
        r.pop('reason', None)
        if r['flags'] & OFF_DEFAULT:
            r['state'] = OFF
        elif route:
            r['state'] = WRONG if what else CARRIED
        elif r['side'] == 'exterior' and r['flags'] & NEGATIVE:
            r['state'] = LEFT_OUT
            r['reason'] = "a darkener outdoors: the lamp table carries no light that subtracts (the engine's lights " \
                          "outdoors only add light)"
        else:
            r['state'] = MISSING
            r['reason'] = missing_reason(r, run)
        if r['reference'] in parity:
            r['builder'] = '%s / %s' % (parity[r['reference']][0] or 'no bake', parity[r['reference']][1])
    from lava import GLOW_COLOUR
    added, kinds = Counter(), Counter()
    for cell, cands in loose.items():
        for c in cands:
            if not c['used']:
                added[cell] += 1
                kinds['lava glow' if list(c['values'][1]) == list(GLOW_COLOUR) and not c['values'][2]
                      else 'other'] += 1
    for grid, keys in (lamps or {}).items():
        for key, cands in keys.items():
            if len(cands) > used[(grid, key)]:
                added['%d,%d' % grid] += len(cands) - used[(grid, key)]
                kinds['lamp row'] += len(cands) - used[(grid, key)]
    run['added_kinds'] = dict(kinds)
    return dict(added)


def missing_reason(r, run):
    if r['side'] == 'interior':
        rooms = run.get('rooms') or {}
        entries = rooms.get(r['cell'].casefold())
        if not entries:
            return 'no light bake input of its room is in this run'
        if not any(e['lights'] for e in entries):
            return "its room's light bake input holds no light at all"
        return "its room's light bake input does not hold it"
    if r['presented']:
        return ('a district presented as exterior cells: the lamp table holds no row of it (it reads the masters\' '
                'exterior cells only)')
    if run.get('lamps') is None:
        return 'the image has no lamp table'
    return 'the lamp table does not carry it'


# ---------------------------------------------------------------------------------------------------- the counts

def _counts():
    return {'original': 0, 'giving_light': 0, 'ours': 0, CARRIED: 0, WRONG: 0, OFF: 0, 'left_out': 0, MISSING: 0,
            'wrong_radius': 0, 'wrong_colour': 0, 'wrong_flags': 0, 'added': 0, 'effects': Counter()}


def _add(c, r):
    c['original'] += 1
    if r['state'] != OFF:
        c['giving_light'] += 1
    if r['state'] in IN_BUILD:
        c['ours'] += 1
    c['left_out' if r['state'] == LEFT_OUT else r['state']] += 1
    if r['state'] in IN_BUILD:
        for w in r['what']:
            c['wrong_' + w] += 1
        c['effects'].update(r['effects'])


def _plain(c):
    return dict(c, effects=dict(sorted(c['effects'].items())))


def cell_label(r):
    if r['side'] == 'interior':
        return r['cell']
    grid = r.get('grid') or ()
    return '%s (%d,%d)' % (r['cell'], grid[0], grid[1]) if r['cell'] else '%d,%d' % tuple(grid)


def place(r, facts, layers):
    """(land, region, game) of a light row (tools/flora_fauna_census.py place_of)."""
    from flora_fauna_census import place_of
    land, region, _store = place_of(r, facts, layers)
    base = land.replace(' interiors', '')
    return land, region, LAND_GAME.get(base, MASTER_GAME.get((r.get('master') or '').casefold(), base))


def tally(rows, added, source, run, facts, layers=None, masters=(), run_path=None):
    """The record (the module text) of the judged light ROWS."""
    layers = layers if layers is not None else {'cells': {}}
    totals = {k: _counts() for k in ('all',) + SIDES}
    per_master, lands, cells, gaps = {}, {}, {}, {}
    room_of_cell = {cell: entries[0]['room'] for cell, entries in (run.get('rooms') or {}).items() if entries}
    for r in rows:
        land, region, game = place(r, facts, layers)
        r['land'], r['region'], r['game'] = land, region, game
        for c in (totals['all'], totals[r['side']],
                  per_master.setdefault(r['master'], {k: _counts() for k in ('all',) + SIDES})['all'],
                  per_master[r['master']][r['side']], lands.setdefault(land, _counts())):
            _add(c, r)
        label = cell_label(r)
        c = cells.get((r['side'], label))
        if c is None:
            c = cells[(r['side'], label)] = dict(_counts(), cell=label, side=r['side'], land=land, region=region,
                                                 game=game, master=r['master'], grid=r['grid'],
                                                 map=(room_of_cell.get(r['cell'].casefold()) if r['side'] == 'interior'
                                                      else 'exterior cell %d,%d' % tuple(r['grid'])),
                                                 reasons=Counter(), builder=Counter(), missing_at=[], wrong_at=[])
        _add(c, r)
        if r.get('reason'):
            c['reasons'][r['reason']] += 1
            g = gaps.setdefault((r['state'], r['reason']), {'state': r['state'], 'reason': r['reason'], 'count': 0,
                                                            'cells': Counter()})
            g['count'] += 1
            g['cells'][label] += 1
        if r.get('builder') and r['state'] not in IN_BUILD:
            c['builder'][r['builder']] += 1
        if r['state'] == MISSING and len(c['missing_at']) < EXAMPLES:
            c['missing_at'].append({k: r[k] for k in ('reference', 'id', 'position')})
        if r['state'] == WRONG and len(c['wrong_at']) < EXAMPLES:
            c['wrong_at'].append({'reference': r['reference'], 'id': r['id'], 'what': r['what'],
                                  'original': {k: r[k] for k in ('radius', 'colour', 'flags', 'class')},
                                  'ours': r['ours']})
    for key, n in added.items():
        side = 'exterior' if re.fullmatch(r'-?\d+,-?\d+', key) else 'interior'
        totals['all']['added'] += n
        totals[side]['added'] += n
        hit = next((c for (s, label), c in cells.items() if s == side and
                    (label.casefold() == key or label.endswith('(%s)' % key) or label == key)), None)
        if hit is not None:
            hit['added'] += n
    ranked = sorted(cells.values(), key=lambda c: (-c[MISSING], -c['original'], c['cell']))
    out_cells = [dict(_plain(c), reasons=dict(c['reasons'].most_common()), builder=dict(c['builder'].most_common()))
                 for c in ranked]
    record = {'schema': SCHEMA,
              'run': {'name': Path(run_path).name if run_path else None, 'path': str(run_path) if run_path else None,
                      'masters': list(masters), 'source_commit': source_commit(),
                      'lighting_type': run.get('lighting_type'), 'room_indexes': run.get('room_indexes'),
                      'room_cells': len(run.get('rooms') or ()), 'lamp_rows': run.get('lamp_rows'),
                      'lava_rows': run.get('lava_rows'), 'parity_rows': len(run.get('parity') or ()),
                      'torch_rooms': None if run.get('torch_rooms') is None else len(run['torch_rooms']),
                      'night_window_maps': run.get('night_window_maps'),
                      'unresolved_references': source.get('unresolved', 0)},
              'totals': {k: _plain(v) for k, v in totals.items()},
              'masters': {m: {k: _plain(v) for k, v in sides.items()} for m, sides in sorted(per_master.items())},
              'lands': {k: _plain(v) for k, v in sorted(lands.items())},
              'cells': out_cells,
              'worst': [c['cell'] for c in out_cells if c[MISSING]][:WORST],
              'gaps': [dict(g, cells=dict(g['cells'].most_common(20)))
                       for g in sorted(gaps.values(), key=lambda g: (-g['count'], g['reason']))],
              'added_kinds': dict(run.get('added_kinds') or {}),
              'effects': effects_block(rows, room_of_cell),
              'carried': carried_block(source, run),
              'memory': memory_block(run)}
    record['homes'] = homes_block(rows, source, run, facts, layers)
    return record


def map_of(r, room_of_cell):
    """The map id of a light ROW: its room map (an interior) or its exterior cell."""
    if r['side'] == 'exterior':
        return 'exterior cell %d,%d' % tuple(r['grid'])
    return (r.get('ours') or {}).get('map') or room_of_cell.get(r['cell'].casefold())


def effects_block(rows, room_of_cell):
    """{effect: {count, cells, by_game, samples, ours, openmw, openmw_commit}}: every effect of EFFECTS (the carried
    lights with it) and DARKENER_OUTDOORS (the darkeners outdoors left out); SAMPLES places, one light of each of the
    cells with the most of it."""
    out = {}
    for name in EFFECTS + (DARKENER_OUTDOORS,):
        if name == DARKENER_OUTDOORS:
            hits = [r for r in rows if r['state'] == LEFT_OUT and r['flags'] & NEGATIVE]
        else:
            hits = [r for r in rows if r['state'] in IN_BUILD and name in r['effects']]
        per, first = Counter(), {}
        for r in hits:
            label = cell_label(r)
            per[label] += 1
            first.setdefault(label, r)
        samples = []
        for label, n in sorted(per.items(), key=lambda kv: (-kv[1], kv[0]))[:SAMPLES]:
            r = first[label]
            samples.append({'map': map_of(r, room_of_cell), 'side': r['side'], 'game': r.get('game'), 'cell': label,
                            'position': r['position'], 'id': r['id'], 'reference': r['reference'],
                            'radius': r['radius'], 'flags': r['flags'], 'class': r['class'], 'in_cell': n})
        ours, openmw = EFFECT_NOTES[name]
        out[name] = {'count': len(hits), 'cells': len(per), 'by_game': dict(sorted(Counter(
            r.get('game') or '?' for r in hits).items())), 'samples': samples, 'ours': ours, 'openmw': openmw,
            'openmw_commit': OPENMW_COMMIT}
    return out


def as_dynamic(lights, carriers):
    """What a room costs when every light of it that gives light is its own dynamic light: the engine's slots
    (MAX_DLIGHTS, a fixed array of DLIGHT_BYTES each) less the player's torch and the carried lights the room can hold
    (CARRIED_LIGHTS_MAX at most); indoors the night lamps take none (aw_lamps.c lamp_night needs a sky). The bytes are
    those the slot array would grow by; the lamp route is the lamp cache's bytes for as many lamps. The per-frame
    cost (the surfaces each light marks and their cache rebuilt) is not measured here."""
    free = MAX_DLIGHTS - PLAYER_TORCH - min(carriers, CARRIED_LIGHTS_MAX)
    over = max(0, lights - free)
    return {'lights': lights, 'slots': MAX_DLIGHTS, 'slots_free': free, 'over_slots': over,
            'added_bytes': over * DLIGHT_BYTES, 'lamp_route_bytes': lights * (LAMP_BYTES + LAMP_LINK_BYTES),
            'over_lamp_cache': max(0, lights - LAMP_CACHE)}


def carried_block(source, run):
    carriers = source.get('carriers') or {}
    placed = source.get('placed_carriers') or []
    headers = source.get('headers') or {}
    keys = run.get('torch_rooms')
    table = run.get('table_carriers')
    from night_lighting import room_hash
    indoors = [p for p in placed if p['side'] == 'interior']
    out_original = [p for p in indoors if torches_out(headers.get(p['cell'].casefold()))]
    out_ours = [p for p in indoors if keys is not None and room_hash(p['cell']) in keys]
    differs = sorted({p['cell'] for p in indoors if torches_out(headers.get(p['cell'].casefold())) !=
                      (keys is not None and room_hash(p['cell']) in keys)})
    return {'records': len(carriers), 'by_tag': dict(Counter(c['tag'] for c in carriers.values())),
            'light_ids': sorted({c['light'] for c in carriers.values()}),
            'placed': dict(Counter(p['side'] for p in placed)), 'indoors': len(indoors),
            'indoors_out_original': len(out_original), 'indoors_out_ours': len(out_ours), 'out_differs': differs[:30],
            'out_differs_count': len(differs),
            'table_carriers': None if table is None else len(set(table) & set(carriers)),
            'table_missing': None if table is None else sorted(set(carriers) - set(table)),
            'radius_differs': None if table is None else sorted(
                i for i in set(carriers) & set(table) if table[i] != min(0xFFFF, carriers[i]['radius'])),
            'budget': {'dynamic_lights_a_frame': CARRIED_LIGHTS, 'most': CARRIED_LIGHTS_MAX,
                       'flames_drawn_a_frame': CARRIED_VISIBLE}}


def is_home(name, facts):
    """(home, why) of an interior cell NAME with its FACTS (the module text)."""
    if PUBLIC_WORDS.search(name or ''):
        return False, None
    if HOME_WORDS.search(name or ''):
        return True, 'name'
    if facts and any(owner and owner in facts['people'] for owner in facts['beds']):
        return True, 'bed'
    return False, None


def homes_block(rows, source, run, facts, layers):
    from night_lighting import room_hash
    headers = source.get('headers') or {}
    keys = run.get('torch_rooms')
    records = run.get('records') or {}
    room_of_cell = {cell: [e['room'] for e in entries] for cell, entries in (run.get('rooms') or {}).items()}
    lights = {}
    for r in rows:
        if r['side'] == 'interior':
            lights.setdefault(r['cell'].casefold(), []).append(r)
    homes, why_count = [], Counter()
    for key, header in sorted(headers.items()):
        if header['flags'] & CELL_LIKE_EXTERIOR:
            continue
        cell_facts = (source.get('cells') or {}).get(key)
        if cell_facts is None and key not in lights:
            continue          # a cell the walk did not yield as a room (a presented district)
        home, why = is_home(header['name'], cell_facts)
        if not home:
            continue
        why_count[why] += 1
        mine = lights.get(key, [])
        rooms_ = room_of_cell.get(key) or []
        rec = records.get(rooms_[0], {}) if rooms_ else {}
        land = place({'interior': True, 'presented': False, 'cell': header['name'], 'grid': None,
                      'master': ''}, facts, layers)[0]
        out_ours = keys is not None and room_hash(header['name']) in keys
        carriers = (cell_facts or {}).get('carriers', 0)
        homes.append({'cell': header['name'], 'land': land, 'why': why, 'map': rooms_[0] if rooms_ else None,
                      'no_sleep': bool(header['flags'] & CELL_NO_SLEEP), 'ambient': header['ambient'],
                      'sunlight': header['sunlight'], 'original': len(mine),
                      'giving_light': sum(1 for r in mine if r['state'] != OFF),
                      'ours': sum(1 for r in mine if r['state'] in IN_BUILD),
                      'missing': sum(1 for r in mine if r['state'] == MISSING),
                      'wrong': sum(1 for r in mine if r['state'] == WRONG),
                      'animated': sum(1 for r in mine if r['flags'] & ANIMATED and r['state'] != OFF),
                      'negative': sum(1 for r in mine if r['flags'] & NEGATIVE and r['state'] != OFF),
                      'windows': (cell_facts or {}).get('windows', 0),
                      'people': len((cell_facts or {}).get('people') or ()), 'carriers': carriers,
                      'torches_out_original': torches_out(header), 'torches_out_ours': out_ours,
                      'placements': rec.get('placements'), 'record_bytes': rec.get('record_bytes'),
                      'flame_rows': rec.get('flame_rows'), 'flame_bytes': rec.get('flame_bytes'),
                      'light_bytes': rec.get('flame_bytes') or 0,
                      'dynamic_lights_night_ours': PLAYER_TORCH + (min(carriers, CARRIED_LIGHTS) if out_ours else 0)})
        homes[-1]['as_dynamic'] = as_dynamic(homes[-1]['giving_light'], carriers)
    toll = sum(h['light_bytes'] for h in homes)
    costliest = sorted(homes, key=lambda h: (-h['light_bytes'], -h['giving_light'], h['cell']))[:COSTLIEST]
    return {'rule': "an interior cell (not 'behave like exterior', not a presented district) whose name holds a "
                    "dwelling word and no public word, or that holds a bed owned by a person placed in it and whose "
                    "name holds no public word",
            'count': len(homes), 'by_why': dict(why_count), 'toll_bytes': toll, 'toll_bytes_all_kept': toll,
            'over_slots_all_dynamic': sum(1 for h in homes if h['as_dynamic']['over_slots']),
            'costliest': [h['cell'] for h in costliest],
            'rows': sorted(homes, key=lambda h: (-h['missing'], -h['original'], h['cell']))}


def memory_block(run):
    records = run.get('records') or {}
    return {'room_placement_light_bytes': 0,
            'room_flame_rows': sum(r.get('flame_rows') or 0 for r in records.values()),
            'room_flame_bytes': sum(r.get('flame_bytes') or 0 for r in records.values()),
            'dynamic_lights': {'slots': MAX_DLIGHTS, 'bytes_each': DLIGHT_BYTES, 'bytes': MAX_DLIGHTS * DLIGHT_BYTES,
                               'player_torch': PLAYER_TORCH, 'carried_a_frame': CARRIED_LIGHTS,
                               'carried_most': CARRIED_LIGHTS_MAX, 'night_lamps_a_frame': LAMP_LIGHTS,
                               'night_lamps_most': LAMP_LIGHTS_MAX},
            'night_lamps': {'row_bytes_on_disk': LAMP_ROW_BYTES,
                            'table_bytes_on_disk': None if run.get('lamp_rows') is None
                            else 8 + LAMP_ROW_BYTES * run['lamp_rows'],
                            'cache_lamps': LAMP_CACHE, 'lamp_bytes': LAMP_BYTES, 'cache_bytes': LAMP_CACHE * LAMP_BYTES,
                            'link_bytes': LAMP_CACHE * LAMP_LINK_BYTES, 'reach_original_units': LAMP_REACH},
            'note': 'sizes computed from the struct fields (4 bytes a field), not measured on the target'}


# ---------------------------------------------------------------------------------------------------- the outputs

def source_commit():
    try:
        return subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True,
                              check=True, timeout=30).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _num(c):
    return '%d | %d | %d | %d | %d | %d | %d | %d | %d | %d' % (
        c['original'], c['ours'], c[MISSING], c['left_out'], c[OFF], c['wrong_radius'], c['wrong_colour'],
        c['wrong_flags'], c['added'], sum(c['effects'].values()))


def lines(t):
    out = []
    for name, sides in t['masters'].items():
        for side in ('all',) + SIDES:
            c = sides[side]
            out.append('%-14s %-8s original %6d, ours %6d, missing %5d, left out %4d, off %4d, wrong radius %4d, '
                       'colour %4d, flags %4d' % (name, side, c['original'], c['ours'], c[MISSING], c['left_out'],
                                                  c[OFF], c['wrong_radius'], c['wrong_colour'], c['wrong_flags']))
    c = t['totals']['all']
    out.append('all lights: original %d, ours %d, missing %d, left out %d, off %d, wrong radius %d, colour %d, flags %d,'
               ' added %d; effects %s' % (c['original'], c['ours'], c[MISSING], c['left_out'], c[OFF],
                                         c['wrong_radius'], c['wrong_colour'], c['wrong_flags'], c['added'],
                                         ', '.join('%s %d' % kv for kv in c['effects'].items()) or '-'))
    h = t['homes']
    out.append('homes: %d (%s), resident light toll %d bytes' % (
        h['count'], ', '.join('%s %d' % kv for kv in h['by_why'].items()), h['toll_bytes']))
    for g in t['gaps']:
        out.append('  %6d %s: %s' % (g['count'], g['state'], g['reason']))
    return out


def markdown(t):
    run = t['run']
    out = ['# Light source census', '',
           'Build `%s`, counted with tools/light_census.py at source commit `%s` (masters: %s; lighting type %s).' % (
               run.get('name'), (run.get('source_commit') or '?')[:12], ', '.join(run.get('masters') or ()) or '?',
               run.get('lighting_type') or '?'),
           '',
           'Every placed light of the masters against the two routes that carry a light into the image: the room '
           'light bake input of its room (interiors) and the night lamp table (exteriors). original = placed lights; '
           'ours = carried by a route (values equal or not); missing = no route, no stated reason; left out = no '
           'route, stated reason; off = the original gives it no light; wrong = a route carries another radius, colour '
           'or flags; added = bake inputs or table rows that match no light of the masters; effects = what the engine '
           'makes of a carried light (below).', '',
           '## Totals per master', '',
           '| master | side | original | ours | missing | left out | off | wrong radius | wrong colour | wrong flags | '
           'added | effects |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for name, sides in t['masters'].items():
        for side in ('all',) + SIDES:
            out.append('| %s | %s | %s |' % (name, side, _num(sides[side])))
    for side in ('all',) + SIDES:
        out.append('| **all masters** | %s | %s |' % (side, _num(t['totals'][side])))
    out += ['', 'Room bake inputs read: %s (%s cells); lamp table rows: %s (%s lava glow); the builder\'s per-light '
            'rows read: %s; torch rooms: %s; night window maps: %s.' % (
                run.get('room_indexes'), run.get('room_cells'), run.get('lamp_rows'), run.get('lava_rows'),
                run.get('parity_rows'), run.get('torch_rooms'), run.get('night_window_maps')), '']
    out += ['## Per land', '', '| land | original | ours | missing | left out | off | wrong radius | wrong colour | '
            'wrong flags | added | effects |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for land, c in t['lands'].items():
        out.append('| %s | %s |' % (land, _num(c)))
    out += ['', '## What the engine makes of a carried light', '',
            'Each effect with its count, what this build does, what OpenMW does (OpenMW source at `%s`), and %d sample '
            'places: one light of each of the cells with the most of it (position in original units).' % (
                OPENMW_COMMIT, SAMPLES), '',
            '| effect | lights | cells | ours | OpenMW |', '|---|---|---|---|---|']
    effects = t.get('effects') or {}
    for e in EFFECTS + (DARKENER_OUTDOORS,):
        x = effects.get(e)
        if x:
            out.append('| %s | %d | %d | %s | %s |' % (e, x['count'], x['cells'], x['ours'], x['openmw']))
    for e in EFFECTS + (DARKENER_OUTDOORS,):
        x = effects.get(e)
        if not x or not x['samples']:
            continue
        out += ['', '### %s: sample places' % e, '',
                '| map id | side | game | cell | position | record id | radius | flags | in that cell |',
                '|---|---|---|---|---|---|---|---|---|']
        for s in x['samples']:
            out.append('| %s | %s | %s | %s | %s | `%s` | %d | 0x%x | %d |' % (
                s['map'] or '-', s['side'], s['game'], s['cell'], ', '.join('%.1f' % v for v in s['position']),
                s['id'], s['radius'], s['flags'], s['in_cell']))
    kinds = t.get('added_kinds') or {}
    if kinds:
        out += ['', 'Added (bake inputs or rows that match no light of the masters): %s.' % ', '.join(
            '%s %d' % kv for kv in sorted(kinds.items()))]
    out += ['', '## The %d cells with the most missing lights' % len(t['worst']), '',
            'map id: the room map (an interior) or the exterior cell; position: a missing light\'s placed position in '
            'original units.', '',
            '| cell | map id | side | game | land / region | original | ours | missing | wrong | reason | builder | '
            'a missing light |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c in t['cells'][:len(t['worst'])]:
        m = c['missing_at'][0] if c['missing_at'] else None
        out.append('| %s | %s | %s | %s | %s / %s | %d | %d | %d | %d | %s | %s | %s |' % (
            c['cell'], c['map'] or '-', c['side'], c['game'], c['land'], c['region'], c['original'], c['ours'],
            c[MISSING], c[WRONG], '; '.join(c['reasons']) or '-', '; '.join(
                '%s %d' % kv for kv in c['builder'].items()) or '-',
            '`%s` at %s (reference %s)' % (m['id'], ', '.join('%.1f' % v for v in m['position']), m['reference'])
            if m else '-'))
    out += ['', '## The gaps', '']
    if not t['gaps']:
        out.append('None.')
    for g in t['gaps']:
        out.append('- %d %s: %s (%s)' % (g['count'], g['state'], g['reason'], ', '.join(
            '%s %d' % kv for kv in list(g['cells'].items())[:6])))
    wrong = [c for c in t['cells'] if c[WRONG]]
    out += ['', '## Wrong values', '']
    if not wrong:
        out.append('None: every light a route carries holds the original\'s radius, colour and flags (exteriors: the '
                   'radius, the colour class and the class).')
    for c in sorted(wrong, key=lambda c: -c[WRONG])[:WORST]:
        for x in c['wrong_at'][:2]:
            out.append('- %s (%s): `%s` %s: original %s, ours %s' % (
                c['cell'], c['map'] or '-', x['id'], '/'.join(x['what']), json.dumps(x['original']),
                json.dumps(x['ours'])))
    k = t['carried']
    out += ['', '## Lights people carry', '',
            '%d actor records carry a light they can equip (%s; light records %s). Placed: %s. Indoors %d, of which '
            'the original takes the light out at any hour in %d (sleeping allowed, ambient R+G+B at most 201) and the '
            'build in %d (its torch room table); %d rooms differ. The actor table carries the light of %s of them%s%s. '
            'Budget: %d dynamic lights a frame (at most %d), %d flames drawn.' % (
                k['records'], ', '.join('%s %d' % kv for kv in k['by_tag'].items()), ', '.join(k['light_ids']),
                ', '.join('%s %d' % kv for kv in sorted(k['placed'].items())), k['indoors'], k['indoors_out_original'],
                k['indoors_out_ours'], k['out_differs_count'], k['table_carriers'],
                '; not carried: %s' % ', '.join(k['table_missing']) if k['table_missing'] else '',
                '; another radius: %s' % ', '.join(k['radius_differs']) if k['radius_differs'] else '',
                k['budget']['dynamic_lights_a_frame'], k['budget']['most'], k['budget']['flames_drawn_a_frame'])]
    h = t['homes']
    out += ['', '## The homes at night', '',
            'A home: %s. %d homes (%s). The original\'s interior lighting does not follow the hour: the same ambient, '
            'sunlight and placed lights by day and by night; ours bakes the same fixed levels, and adds the player\'s '
            'torch and, in a torch room, up to %d carried lights. Resident light toll: the light level and tint of a '
            'placement cost 0 bytes (the placed record\'s existing flags); the flames of fire emitters are the room '
            'map\'s entity rows. The toll of the homes: %d bytes (flame rows); with every light of the original kept '
            'the bake inputs add 0 bytes.' % (h['rule'], h['count'], ', '.join('%s %d' % kv for kv in
                                                                                h['by_why'].items()),
                                              CARRIED_LIGHTS, h['toll_bytes']), '']
    by_cell = {x['cell']: x for x in h['rows']}
    out += ['### The %d homes with the largest light toll' % len(h.get('costliest') or ()), '',
            'Light bytes: the flame rows of the room map, resident while the room is loaded. All as dynamic lights: '
            'every light of the home that gives light as its own dynamic light, against the engine\'s %d slots less '
            'the player\'s torch and the carried lights the home holds (at most %d); over: lights with no slot; added '
            'bytes: what the slot array would grow by (%d bytes a slot); the lamp route: the bytes of as many cached '
            'lamps (%d bytes a lamp with its link). The cost per frame of so many dynamic lights is not measured. %d '
            'of the %d homes hold more lights than the free slots.' % (
                MAX_DLIGHTS, CARRIED_LIGHTS_MAX, DLIGHT_BYTES, LAMP_BYTES + LAMP_LINK_BYTES,
                h.get('over_slots_all_dynamic', 0), h['count']), '',
            '| home | map id | land | lights | flame rows | light bytes | placements | free slots | over | added bytes '
            '| lamp route bytes |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for name in h.get('costliest') or ():
        x = by_cell[name]
        d = x['as_dynamic']
        out.append('| %s | %s | %s | %d | %s | %d | %s | %d | %d | %d | %d |' % (
            x['cell'], x['map'] or '-', x['land'], x['giving_light'],
            '-' if x['flame_rows'] is None else x['flame_rows'], x['light_bytes'],
            '-' if x['placements'] is None else x['placements'], d['slots_free'], d['over_slots'], d['added_bytes'],
            d['lamp_route_bytes']))
    out += ['', '### Every home', '',
            '| home | map id | land | why | no sleep | ambient | sunlight | lights | ours | missing | wrong | animated | '
            'darkeners | windows | people | carriers | torches out (original / ours) | placements | flame rows | light '
            'bytes | dynamic lights at night (ours) |',
            '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for x in h['rows']:
        out.append('| %s | %s | %s | %s | %s | %s | %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %s / %s | %s | %s '
                   '| %d | %d |' % (
                       x['cell'], x['map'] or '-', x['land'], x['why'], 'yes' if x['no_sleep'] else 'no',
                       ','.join(map(str, x['ambient'])), ','.join(map(str, x['sunlight'])), x['giving_light'],
                       x['ours'], x['missing'], x['wrong'], x['animated'], x['negative'], x['windows'], x['people'],
                       x['carriers'], 'yes' if x['torches_out_original'] else 'no',
                       'yes' if x['torches_out_ours'] else 'no',
                       '-' if x['placements'] is None else x['placements'],
                       '-' if x['flame_rows'] is None else x['flame_rows'], x['light_bytes'],
                       x['dynamic_lights_night_ours']))
    m = t['memory']
    out += ['', '## The memory a light costs', '',
            '- A room placement\'s light: %d bytes (the level and tint ride in the placed record\'s flags).' %
            m['room_placement_light_bytes'],
            '- Room flames: %d rows, %d bytes of room map entity text over every room.' % (
                m['room_flame_rows'], m['room_flame_bytes']),
            '- Dynamic lights: %d slots of %d bytes (%d bytes, a fixed array); the player\'s torch %d, carried lights %d '
            'a frame (at most %d), night lamps %d (at most %d).' % (
                m['dynamic_lights']['slots'], m['dynamic_lights']['bytes_each'], m['dynamic_lights']['bytes'],
                m['dynamic_lights']['player_torch'], m['dynamic_lights']['carried_a_frame'],
                m['dynamic_lights']['carried_most'], m['dynamic_lights']['night_lamps_a_frame'],
                m['dynamic_lights']['night_lamps_most']),
            '- Night lamps: %d bytes a row on disk (the table %s bytes), a cache of %d lamps of %d bytes (%d bytes) and '
            '%d bytes of links; a lamp reaches %d original units at the defaults.' % (
                m['night_lamps']['row_bytes_on_disk'], m['night_lamps']['table_bytes_on_disk'],
                m['night_lamps']['cache_lamps'], m['night_lamps']['lamp_bytes'], m['night_lamps']['cache_bytes'],
                m['night_lamps']['link_bytes'], m['night_lamps']['reach_original_units']),
            '- %s%s.' % (m['note'][0].upper(), m['note'][1:]), '']
    return '\n'.join(out) + '\n'


def write(record, rows, out, md=None, full=None):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(record, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    if md:
        Path(md).write_text(markdown(record), encoding='utf-8', newline='\n')
    if full:
        Path(full).write_text(json.dumps(rows) + '\n', encoding='utf-8', newline='\n')


def run_line(record, out):
    """The run ledger's line of RECORD (written to OUT): when, the run, the source commit, the masters, the totals."""
    c = record['totals']['all']
    return {'when': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'schema': SCHEMA,
            'run': record['run']['name'], 'run_path': record['run']['path'],
            'source_commit': record['run']['source_commit'], 'masters': record['run']['masters'],
            'totals': {'original': c['original'], 'giving_light': c['giving_light'], 'ours': c['ours'],
                       'missing': c[MISSING], 'left_out': c['left_out'], 'off': c[OFF],
                       'wrong_radius': c['wrong_radius'], 'wrong_colour': c['wrong_colour'],
                       'wrong_flags': c['wrong_flags'], 'added': c['added']},
            'homes': record['homes']['count'], 'toll_bytes': record['homes']['toll_bytes'],
            'lights_json': str(Path(out).resolve())}


def build_label(name):
    """'v0.0.76-dev2 (84e7854)' of a run NAME (date_version_kind-label_commit), else the name itself."""
    version = re.search(r'_(v\d+\.\d+\.\d+(?:-[a-z]+\d*)?)_', name or '')
    commit = re.search(r'_([0-9a-f]{7,40})$', name or '')
    if not version:
        return name
    return version.group(1) + (' (%s)' % commit.group(1) if commit else '')


def gap_words(reason):
    """The plain words of a gap REASON the unified tracker's row shows."""
    if reason.startswith('a district presented as exterior cells'):
        return DISTRICT_WORDS
    if reason.startswith('a darkener outdoors'):
        return DARKENER_WORDS
    return GAP_WORDS.get(reason, reason)


def tracker_figures(record):
    """The unified tracker's figures of RECORD (docs/light-sources.json; tools/complete_game.py draws the "Light
    sources" row from them): counts and plain words only, the newest run's alone."""
    t = record['totals']['all']
    eff = t['effects']
    fx = record.get('effects') or {}
    return {'schema': TRACKER_SCHEMA, 'build': build_label(record['run']['name']),
            'masters': list(record['run']['masters']),
            'measured': {'placed': t['original'], 'giving_light': t['giving_light'], 'ours': t['ours'],
                         'missing': t[MISSING], 'left_out': t['left_out'], 'off': t[OFF], 'wrong': t[WRONG],
                         'added': t['added'], 'flicker_baked_fixed': eff.get(BAKED_STILL, 0),
                         'lamp_radius_not_used': eff.get(RADIUS_NOT_USED, 0),
                         'lamp_flicker_by_class': eff.get(FLICKER_BY_CLASS, 0),
                         'darkeners_as_light': eff.get(NEGATIVE_AS_LIGHT, 0),
                         'darkeners_left_out': (fx.get(DARKENER_OUTDOORS) or {}).get('count', 0),
                         'homes': record['homes']['count'], 'home_light_bytes': record['homes']['toll_bytes']},
            'gaps': [{'state': g['state'], 'what': gap_words(g['reason']), 'count': g['count'],
                      'cells': len(g['cells'])} for g in record['gaps']]}


def write_tracker(record, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(tracker_figures(record), indent=1, sort_keys=True) + '\n', encoding='utf-8',
                          newline='\n')


def append_run(record, out, runs):
    """Append one run line to the ledger RUNS (JSON lines; never rewritten)."""
    Path(runs).parent.mkdir(parents=True, exist_ok=True)
    with open(runs, 'a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(run_line(record, out), sort_keys=True) + '\n')


def census(source, run_data, facts, layers=None, masters=(), run_path=None):
    """(record, rows) of read_source SOURCE against read_run RUN_DATA."""
    rows = source['lights']
    added = judge(rows, run_data)
    return tally(rows, added, source, run_data, facts, layers, masters, run_path), rows


def presented(run):
    """The districts RUN presents as exterior cells (its image step's own receipt and cells), {} none."""
    import prepare_focus as pf
    import room_item_census as ric
    args = ric.image_step_args(run)
    receipt = (args.get('--presented-receipt') or [None])[0]
    if receipt and not Path(receipt).is_file():
        receipt = None
    return pf.presented_places(receipt, (args.get('--presented-cells') or [''])[0])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--data-files', required=True)
    p.add_argument('--run', required=True, type=Path)
    p.add_argument('--masters', help='comma list in load order (default: every game master in --data-files)')
    p.add_argument('--jobs', type=int, default=None)
    p.add_argument('--out', type=Path, help='the record (default RUN/%s)' % FILE_NAME)
    p.add_argument('--md', type=Path)
    p.add_argument('--full', type=Path, help='every light with its state (private)')
    p.add_argument('--runs', type=Path, help='the run ledger to append to (default %s beside --out)' % RUNS_NAME)
    p.add_argument('--tracker', type=Path, help="the unified tracker's figures to write (docs/light-sources.json; "
                                                "tools/complete_game.py measure draws the Light sources row from them)")
    a = p.parse_args(argv)
    started = time.monotonic()
    print('=== PHASE 1/4: the masters', flush=True)
    places = presented(a.run)
    masters = [m.strip() for m in a.masters.split(',')] if a.masters else None
    masters, source, facts = read_masters(a.data_files, masters, places)
    print('%d placed lights, %d interior cells, %d carrier records in %s; %d districts presented (%.0f s)' % (
        len(source['lights']), len(source['headers']), len(source['carriers']), ', '.join(masters), len(places),
        time.monotonic() - started), flush=True)
    print('=== PHASE 2/4: the run', flush=True)
    run_data = read_run(a.run, a.jobs, log=lambda m: print(m, flush=True))
    print('(%.0f s)' % (time.monotonic() - started), flush=True)
    print('=== PHASE 3/4: the census', flush=True)
    from flora_fauna_census import layer_facts
    record, rows = census(source, run_data, facts, layer_facts(a.run), masters, a.run)
    record['seconds'] = round(time.monotonic() - started, 1)
    print('=== PHASE 4/4: the outputs', flush=True)
    out = a.out or a.run / FILE_NAME
    write(record, rows, out, a.md, a.full)
    append_run(record, out, a.runs or Path(out).parent / RUNS_NAME)
    if a.tracker:
        write_tracker(record, a.tracker)
    for line in lines(record):
        print(line, flush=True)
    print('written %s (%.0f s)' % (out, time.monotonic() - started), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
