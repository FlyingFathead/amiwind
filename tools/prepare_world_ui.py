#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bake private world-map pixels and indexed journal text from owned base data."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from PIL import Image
from mwad.audit import records, subrecords, string
from mwad.paths import ensure_external, child_ci
from mwad.masters import master_path
sys.path.insert(0,str(Path(__file__).resolve().parent))
# tools/text_defines.py is imported in journal_assets, its only reader (not under mwad: an older mwad may already be
# loaded in tests). Not at import: the CHIM world and rooms stages reach this module's validate() alone, and a stage key
# counts what a stage reaches, so a text define change re-keys only the stages that write text (BUILD-STAGE-KEY-TEXT-DEFINES-59).
from build_scratch import scratch_dir

WORLD_UI_FILES = ('map.awm', 'journal.awj', 'entries.dat', 'quests.awq', 'region-names.awn', 'region-weather.aww',
                  'interior-fog.awf', 'smoke.aws')
# Written only when the user's data holds what they are made from (the smoke puff: the chimneys' particle texture).
OPTIONAL_WORLD_UI_FILES = ('smoke.spr',)
NO_NAME = 0xFFFFFFFF  # region-names.awn row without a region or place
# Region weather (SKY-REDMOUNTAIN-BLUE-44, docs/DAY_NIGHT_AND_SKY.md "Region weather"): the ten weathers in the order of a REGN
# record's WEAT chances, named as their Morrowind.ini [Weather NAME] sections.
WEATHERS = ('Clear', 'Cloudy', 'Foggy', 'Overcast', 'Rain', 'Thunderstorm', 'Ashstorm', 'Blight', 'Snow', 'Blizzard')
# Colour stops in the engine's order (r_sky.c sky_rgb_stops / fog_rgb_stops: day, sunrise, sunset, night).
WEATHER_STOPS = ('Day', 'Sunrise', 'Sunset', 'Night')
WEATHER_REGIONS_MAX = 256     # region rows the engine holds (aw_weather.h AW_WEATHER_REGIONS)
WEATHER_HOURS = 20            # [Weather] Hours Between Weather Changes as Morrowind.ini ships it
# The values Morrowind.ini ships with, used when the data folder holds no Morrowind.ini (the staged inputs carry only
# the masters and archives): per weather the sky stops, the fog stops (both day, sunrise, sunset, night), the
# Transition Delta (per real second) and the Glare View. Clear equals the engine's own clear-weather stops.
WEATHER_FALLBACK = {
    'Clear': (((95, 135, 203), (117, 141, 164), (56, 89, 129), (9, 10, 11)),
              ((206, 227, 255), (255, 189, 157), (255, 189, 157), (9, 10, 11)), .015, 1.0),
    'Cloudy': (((117, 160, 215), (126, 158, 173), (111, 114, 159), (9, 10, 11)),
               ((245, 235, 224), (255, 207, 149), (255, 155, 106), (9, 10, 11)), .015, 1.0),
    'Foggy': (((184, 211, 228), (197, 190, 180), (142, 159, 176), (18, 23, 28)),
              ((150, 187, 209), (173, 164, 148), (113, 135, 157), (19, 24, 29)), .015, .25),
    'Overcast': (((143, 146, 149), (91, 99, 106), (108, 115, 121), (19, 22, 25)),
                 ((143, 146, 149), (91, 99, 106), (108, 115, 121), (19, 22, 25)), .015, 0.0),
    'Rain': (((116, 120, 122), (71, 74, 75), (73, 73, 73), (24, 25, 26)),
             ((116, 120, 122), (71, 74, 75), (73, 73, 73), (24, 25, 26)), .015, 0.0),
    'Thunderstorm': (((97, 104, 115), (35, 36, 39), (35, 36, 39), (19, 20, 22)),
                     ((97, 104, 115), (70, 74, 85), (70, 74, 85), (19, 20, 22)), .030, 0.0),
    'Ashstorm': (((124, 73, 58), (91, 56, 51), (106, 55, 40), (20, 21, 22)),
                 ((124, 73, 58), (91, 56, 51), (106, 55, 40), (20, 21, 22)), .035, 0.0),
    'Blight': (((90, 35, 35), (90, 35, 35), (92, 33, 33), (44, 14, 14)),
               ((128, 19, 19), (90, 35, 35), (92, 33, 33), (44, 14, 14)), .040, 0.0),
    'Snow': (((153, 158, 166), (106, 91, 91), (96, 115, 134), (31, 35, 39)),
             ((153, 158, 166), (106, 91, 91), (96, 115, 134), (31, 35, 39)), .015, 0.0),
    'Blizzard': (((121, 133, 145), (91, 99, 106), (108, 115, 121), (27, 29, 31)),
                 ((121, 133, 145), (91, 99, 106), (108, 115, 121), (21, 24, 28)), .030, 0.0),
}
# The land's light per weather (WEATHER-AMBIENT-SUN-UNUSED-51): Morrowind.ini's Ambient and Sun Day, Sunrise, Sunset,
# Night Color as it ships, used where the data folder holds no Morrowind.ini. Rule from OpenMW file
# apps/openmw/mwworld/weather.cpp (read, not copied): exteriors are lit by the weather's ambient plus its sun colour.
WEATHER_LIGHT_FALLBACK = {
    'Clear': (((137, 140, 160), (47, 66, 96), (68, 75, 96), (32, 35, 42)),
              ((255, 252, 238), (242, 159, 119), (255, 114, 79), (59, 97, 176))),
    'Cloudy': (((137, 145, 160), (66, 74, 87), (71, 80, 92), (32, 39, 54)),
               ((255, 236, 221), (241, 177, 99), (255, 89, 0), (77, 91, 124))),
    'Foggy': (((92, 109, 120), (48, 43, 37), (29, 53, 76), (28, 33, 39)),
              ((111, 131, 151), (177, 162, 137), (125, 157, 189), (81, 100, 119))),
    'Overcast': (((93, 96, 105), (84, 88, 92), (83, 77, 75), (57, 60, 66)),
                 ((163, 169, 183), (87, 125, 163), (85, 103, 157), (32, 54, 100))),
    'Rain': (((105, 110, 113), (97, 90, 88), (88, 97, 97), (50, 55, 67)),
             ((149, 157, 170), (131, 122, 120), (120, 126, 131), (50, 62, 101))),
    'Thunderstorm': (((90, 90, 90), (54, 54, 54), (54, 54, 54), (49, 51, 54)),
                     ((138, 144, 155), (91, 99, 122), (96, 101, 117), (55, 76, 110))),
    'Ashstorm': (((75, 49, 41), (54, 42, 37), (48, 39, 35), (36, 42, 49)),
                 ((228, 139, 114), (184, 91, 71), (185, 86, 57), (54, 66, 74))),
    'Blight': (((79, 54, 54), (61, 40, 40), (61, 40, 40), (56, 58, 62)),
               ((224, 84, 84), (180, 78, 78), (180, 78, 78), (61, 91, 143))),
    'Snow': (((93, 96, 105), (92, 84, 84), (70, 79, 87), (49, 58, 68)),
             ((163, 169, 183), (141, 109, 109), (101, 121, 141), (55, 66, 77))),
    'Blizzard': (((93, 96, 105), (84, 88, 92), (83, 77, 75), (53, 62, 70)),
                 ((163, 169, 183), (114, 128, 146), (106, 114, 136), (57, 66, 74))),
}
# Region weather table versions: AWW1 (sky and fog stops) stays writable and readable; AWW2 (the default) adds the
# ambient and sun stops the engine lights the land with.
WEATHER_TABLES = (1, 2)
DEFAULT_WEATHER_TABLE = 2
# World map file format (docs/WORLD_MAP_AND_JOURNAL.md "Map file formats"): v1 = AWM1 (terrain pixels and
# settlements), v2 = AWM2 (AWM1 plus the LAVA section: the molten lava pools of the exterior cells). Builder option
# --world-map (config key world_map), exported to this stage as AMIWIND_WORLD_MAP; v1 stays selectable.
WORLD_MAPS = ('v1', 'v2')
DEFAULT_WORLD_MAP = 'v2'
WORLD_MAP_VARIABLE = 'AMIWIND_WORLD_MAP'
LAVA_TAG = b'LAVA'
LAVA_RGB = (255, 72, 24)      # the lava glow colour (tools/lava.py GLOW_COLOUR), matched to the palette
LAVA_POINTS = 16              # outline points per pool the engine accepts
LAVA_POOLS_MAX = 2048         # pools per map the engine accepts
LAVA_TOLERANCE = 1.0          # Morrowind units: integer outline points stay within this of the pool's footprint
# Palette entries the sky overlay remaps (tools/sky_palette_overlay.BANK keys) or remaps onto (its targets):
# the lava colour avoids both, so no terrain pixel can turn into the lava colour later.
SKY_BANK_INDICES = (222, 133, 95, 156, 140, 83, 221, 223, 113, 94, 158, 138, 82)


def world_map_version(value=None):
    """The world map format to write: the argument, else AMIWIND_WORLD_MAP, else the shipped default (v2)."""
    value = value or os.environ.get(WORLD_MAP_VARIABLE) or DEFAULT_WORLD_MAP
    if value not in WORLD_MAPS:
        raise ValueError('world_map must be v1 or v2')
    return value


def export_world_map(value):
    """Export the resolved world map format for the world-ui stage and the image step."""
    os.environ[WORLD_MAP_VARIABLE] = world_map_version(value)


def display_name(raw_name, what):
    encoded = raw_name.encode('cp1252')
    if not encoded or len(encoded) >= 64 or any(c < 32 for c in encoded):
        raise ValueError('Invalid original '+what+' display name')
    return encoded


def region_names(raw):
    """Original exterior CELL coordinates -> RGNN ID -> REGN display name,
    plus the cell's own original name (Balmora, Seyda Neen, a camp or ruin):
    the area of interest the player is in. Format ARN2.

    Keep the source names intact. A cell without RGNN has no known region;
    neither a nearby region nor a generated vf map number supplies one.
    """
    regions = {}; cells = {}
    for tag, flags, payload in records(raw):
        if tag not in ('REGN', 'CELL'): continue
        fields = {}
        for key, value in subrecords(payload):
            if tag == 'CELL' and key == 'FRMR': break
            fields[key] = value
        if 'DELE' in fields: continue
        if tag == 'REGN':
            identifier = string(fields['NAME']).casefold()
            encoded = display_name(string(fields.get('FNAM', b'')), 'region')
            if identifier in regions: raise ValueError('Duplicate original region ID')
            regions[identifier] = encoded
        else:
            if len(fields.get('DATA', b'')) != 12: raise ValueError('Invalid CELL header')
            cell_flags, x, y = struct.unpack('<Iii', fields['DATA'])
            if cell_flags & 1: continue
            if (x, y) in cells: raise ValueError('Duplicate exterior cell coordinate')
            place = string(fields.get('NAME', b''))
            cells[x, y] = (string(fields.get('RGNN', b'')).casefold(),
                           display_name(place, 'cell') if place else b'')
    names = sorted(regions); places = sorted({p for r, p in cells.values() if p})
    if len(names) > 1024 or len(places) > 1024 or len(cells) > 65536:
        raise ValueError('Region catalogue exceeds runtime bounds')
    indices = {name: i for i, name in enumerate(names)}
    place_indices = {name: i for i, name in enumerate(places)}
    rows = []
    for (x, y), (identifier, place) in sorted(cells.items()):
        if not identifier and not place: continue
        if identifier and identifier not in indices: raise ValueError('CELL references missing REGN: '+identifier)
        rows.append(struct.pack('<iiII', x, y, indices[identifier] if identifier else NO_NAME,
                                place_indices[place] if place else NO_NAME))
    return (b'ARN2' + struct.pack('<III', len(names), len(places), len(rows))
            + b''.join(regions[name].ljust(64, b'\0') for name in names)
            + b''.join(place.ljust(64, b'\0') for place in places) + b''.join(rows))


def _ini_file(data_files):
    if data_files is None:
        return None
    for parent in (Path(data_files), Path(data_files).parent):
        for p in parent.iterdir() if parent.is_dir() else ():
            if p.name.casefold() == 'morrowind.ini':
                return p
    return None


def weather_settings(data_files=None, ini_text=None):
    """The ten weathers' sky and fog stops, transition speed and glare, and the hours between weather changes:
    from Morrowind.ini ([Weather NAME] Sky/Fog Day/Sunrise/Sunset/Night Color, Transition Delta, Glare View;
    [Weather] Hours Between Weather Changes) where the data folder or its parent holds one, else the shipped values
    (WEATHER_FALLBACK). Returns (settings, hours, info); info names the source and every value taken from the
    fallback."""
    ini = None if ini_text is not None else _ini_file(data_files)
    if ini is not None:
        ini_text = ini.read_bytes().decode('cp1252', 'replace')
    sections = {}
    section = ''
    for line in (ini_text or '').splitlines():
        line = line.strip()
        if line.startswith('['):
            section = line.strip('[]').casefold(); continue
        if '=' in line:
            name, value = line.split('=', 1)
            sections.setdefault(section, {})[name.strip().casefold()] = value.strip()
    notes = []

    def colour(fields, key, fallback):
        try:
            parts = [int(v) for v in fields[key].split(',')]
        except (KeyError, ValueError):
            notes.append(key); return tuple(fallback)
        if len(parts) != 3 or not all(0 <= v <= 255 for v in parts):
            notes.append(key); return tuple(fallback)
        return tuple(parts)

    def number(fields, key, fallback, low, high):
        try:
            value = float(fields[key])
        except (KeyError, ValueError):
            notes.append(key); return fallback
        if not low <= value <= high:
            notes.append(key); return fallback
        return value

    settings = {}
    for weather in WEATHERS:
        sky, fog, delta, glare = WEATHER_FALLBACK[weather]
        ambient, sun = WEATHER_LIGHT_FALLBACK[weather]
        fields = sections.get('weather ' + weather.casefold(), {})
        settings[weather] = {
            'sky': [colour(fields, 'sky %s color' % stop.casefold(), sky[i]) for i, stop in enumerate(WEATHER_STOPS)],
            'fog': [colour(fields, 'fog %s color' % stop.casefold(), fog[i]) for i, stop in enumerate(WEATHER_STOPS)],
            'ambient': [colour(fields, 'ambient %s color' % stop.casefold(), ambient[i])
                        for i, stop in enumerate(WEATHER_STOPS)],
            'sun': [colour(fields, 'sun %s color' % stop.casefold(), sun[i]) for i, stop in enumerate(WEATHER_STOPS)],
            'delta': number(fields, 'transition delta', delta, 0.001, 1.0),
            'glare': number(fields, 'glare view', glare, 0.0, 1.0)}
    hours = number(sections.get('weather', {}), 'hours between weather changes', WEATHER_HOURS, 1, 240)
    info = {'ini': ini.name if ini is not None else ('text' if ini_text else None),
            'fallback_values': len(notes)}
    return settings, int(round(hours)), info


def region_weather(raw, settings=None, hours=WEATHER_HOURS, table=DEFAULT_WEATHER_TABLE):
    """region-weather.aww: the weather chances of every region in region-names.awn's region order (sorted
    region IDs, the ARN2 index) and the ten weathers' looks. Header 'AWW1' or 'AWW2' <IIII> weathers, regions, hours
    between weather changes, 0; per weather (AWW1, 32 bytes) sky stops 4 x RGB, fog stops 4 x RGB (day, sunrise,
    sunset, night), <H> Transition Delta x 1000, <B> Glare View x 100, 5 zero bytes; AWW2 (56 bytes, the default,
    WEATHER-AMBIENT-SUN-UNUSED-51) puts the ambient stops 4 x RGB and the sun stops 4 x RGB after the fog stops;
    per region 10 chance bytes (REGN WEAT: clear, cloudy, foggy, overcast, rain, thunderstorm, ash, blight, snow,
    blizzard; the base game's 8-byte WEAT leaves snow and blizzard 0)."""
    if table not in WEATHER_TABLES:
        raise ValueError('region weather table must be 1 or 2')
    if settings is None:
        settings = weather_settings(ini_text='')[0]
    chances = {}
    for tag, flags, payload in records(raw):
        if tag != 'REGN': continue
        fields = dict(subrecords(payload))
        if 'DELE' in fields: continue
        identifier = string(fields['NAME']).casefold()
        weat = bytes(fields.get('WEAT', b''))
        if len(weat) not in (8, 10):
            raise ValueError('Region %s has a WEAT of %d bytes (8 or 10 expected)' % (identifier, len(weat)))
        chances[identifier] = weat.ljust(len(WEATHERS), b'\0')
    names = sorted(chances)
    if len(names) > WEATHER_REGIONS_MAX:
        raise ValueError('Region weather table exceeds runtime bounds: %d regions' % len(names))
    out = bytearray(b'AWW%d' % table + struct.pack('<IIII', len(WEATHERS), len(names), hours, 0))
    for weather in WEATHERS:
        look = settings[weather]
        out += bytes(v for stop in look['sky'] for v in stop) + bytes(v for stop in look['fog'] for v in stop)
        if table == 2:
            ambient, sun = WEATHER_LIGHT_FALLBACK[weather]
            out += bytes(v for stop in look.get('ambient', ambient) for v in stop)
            out += bytes(v for stop in look.get('sun', sun) for v in stop)
        out += struct.pack('<HB5x', int(round(look['delta'] * 1000)), int(round(look['glare'] * 100)))
    for name in names:
        out += chances[name]
    return bytes(out)


def read_region_weather(raw):
    """Parse an AWW1 or AWW2 file: (looks, regions, hours) with looks per weather {'sky','fog','delta','glare'}
    (AWW2 also 'ambient' and 'sun') and regions a list of chance tuples in region index order."""
    if raw[:4] not in (b'AWW1', b'AWW2'):
        raise ValueError('Not a region weather file')
    light = raw[:4] == b'AWW2'
    size = 56 if light else 32
    weathers, count, hours, _ = struct.unpack_from('<IIII', raw, 4)
    if weathers != len(WEATHERS) or count > WEATHER_REGIONS_MAX or len(raw) != 20 + size*weathers + 10*count:
        raise ValueError('Region weather file has the wrong shape')
    looks = []
    for w in range(weathers):
        row = raw[20+size*w:20+size*(w+1)]
        delta, glare = struct.unpack_from('<HB', row, size-8)
        look = {'sky': [tuple(row[3*i:3*i+3]) for i in range(4)],
                'fog': [tuple(row[12+3*i:15+3*i]) for i in range(4)], 'delta': delta/1000, 'glare': glare/100}
        if light:
            look['ambient'] = [tuple(row[24+3*i:27+3*i]) for i in range(4)]
            look['sun'] = [tuple(row[36+3*i:39+3*i]) for i in range(4)]
        looks.append(look)
    base = 20 + size*weathers
    return looks, [tuple(raw[base+10*i:base+10*i+10]) for i in range(count)], hours


INTERIOR_FOG_ROW = 20          # 16-byte map name, fog RGB, density x 255 (interior-fog.awf)
INTERIOR_FOG_ROW2 = 24         # AWF2: the AWF1 row, the room's flags byte, its palette set, 2 reserved bytes
INTERIOR_FOG_MAX = 8192        # rows the engine scans at most
INTERIOR_FLAG_RED_FLOOR = 1    # AWF2 flags bit 0: the red placement tint keeps its floor in the room
INTERIOR_FLAGS_KNOWN = INTERIOR_FLAG_RED_FLOOR   # every other flag bit is reserved and 0
INTERIOR_SET_BYTE = 21         # AWF2 byte 21: the room's palette set, 0 the shared one (PALETTE-PER-AREA-72)
PALETTE_SET_MAX = 255          # set indices 1..255 (gfx/palsetNNN.aps, tools/palette_sets.py)


def interior_maps(root=None):
    """Map name of every interior room the engine can load, by cell ID (casefolded): the fixed Seyda Neen and
    Balmora scenes (config/seyda_area.json, balmora_interiors.json), the towns' interiors (town_config.town_interiors)
    and, for every other cell, the batch room name (room_batches.room_map)."""
    root = Path(root) if root else Path(__file__).resolve().parents[1]
    maps = {}
    for name in ('seyda_area.json', 'balmora_interiors.json'):
        for scene in json.loads((root/'config'/name).read_text(encoding='utf-8')).get('scenes', ()):
            if scene.get('interior'):
                maps[scene['cell'].casefold()] = scene['map']
    from town_config import town_interiors
    for room in town_interiors(root):
        maps.setdefault(room['cell'].casefold(), room['map'])
    return maps


def red_tint_floor_rooms(root=None):
    """The cell names (casefolded) of config/red-tint-floor-rooms.json (RED-TINT-FLOOR-ALL-ROOMS-72): the rooms where
    the engine keeps the red placement tint's floor (r_sky.c R_RedTintFloor, aw_red_tint_floor). The list is
    the only place a room is named; the engine reads only the flag interior_fog writes into the room's row."""
    root = Path(root) if root else Path(__file__).resolve().parents[1]
    data = json.loads((root/'config'/'red-tint-floor-rooms.json').read_text(encoding='utf-8'))
    rooms = data.get('rooms') if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get('format') != 1 or not isinstance(rooms, list) \
            or not all(isinstance(room, str) and room.strip() == room and room for room in rooms):
        raise ValueError('config/red-tint-floor-rooms.json: format 1 with a list of cell names expected')
    names = [room.casefold() for room in rooms]
    if len(set(names)) != len(names):
        raise ValueError('config/red-tint-floor-rooms.json names a room twice')
    return set(names)


def palette_set_rooms(root=None):
    """{cell name casefolded: set index} of the room sets of config/palette-sets.json (PALETTE-PER-AREA-72): the rooms
    whose row carries their set's index at byte 21 (aw_fog.c AW_RoomPaletteSet). Only the rooms and their indices are
    read here; the sets themselves (their palettes, tables and flags) are tools/palette_sets.py's, which checks the
    whole file at the image step. A room in two sets is an error."""
    root = Path(root) if root else Path(__file__).resolve().parents[1]
    data = json.loads((root/'config'/'palette-sets.json').read_text(encoding='utf-8'))
    sets = data.get('sets') if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get('format') != 1 or not isinstance(sets, list):
        raise ValueError('config/palette-sets.json: format 1 with a list of sets expected')
    out = {}
    for entry in sets:
        index = entry.get('index') if isinstance(entry, dict) else None
        rooms = entry.get('rooms', []) if isinstance(entry, dict) else None
        if not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= PALETTE_SET_MAX \
                or not isinstance(rooms, list) \
                or not all(isinstance(room, str) and room.strip() == room and room for room in rooms):
            raise ValueError('config/palette-sets.json: each set needs an index 1..%d and a list of room names'
                             % PALETTE_SET_MAX)
        for room in rooms:
            if room.casefold() in out:
                raise ValueError('config/palette-sets.json names the room %s in two sets' % room)
            out[room.casefold()] = index
    return out


def interior_fog(raw, root=None, floor_rooms=None, set_rooms=None):
    """interior-fog.awf (AWF2; AWF1 before v0.0.72, INTERIOR-FOG-UNUSED-51): the fog of every interior cell with a
    fog density above 0, by the map name the engine loads it under (interior_maps; a cell no list names: its batch
    room name), and the room's own values. Header 'AWF2' <I> rows; per row (sorted by map name) 16 bytes map name (NUL
    padded), the cell's AMBI fog colour RGB, its fog density x 255 (clamped 0..1), a flags byte, the room's palette
    set and 2 reserved bytes (24 bytes; AWF1 rows end after the density, 20 bytes, and the engine still reads them).
    Flag bits 1-7 and the 2 bytes after the set are reserved and written 0 (read_interior_fog refuses anything else).
    Flag 1 (bit 0): the red placement tint keeps its floor in this room (RED-TINT-FLOOR-ALL-ROOMS-72): every interior
    cell FLOOR_ROOMS names (cell names; None: red_tint_floor_rooms, the config list) gets the flag. Byte 21: the
    palette set the room shows (PALETTE-PER-AREA-72; 0 the shared one): every interior cell SET_ROOMS names ({cell
    name: index}; None: palette_set_rooms, the config's room sets) gets its index. A room with a flag or a set gets a
    row at density 0 too (no fog then). A listed room the master does not hold as an interior cell is an error (a
    master with no interior cell at all, a test's, marks nothing). The engine reads the row of the room it loads;
    rule from OpenMW file apps/openmw/mwrender/fogmanager.cpp (read, not copied): fog from viewing distance x
    (1 - density) to the viewing distance, none at density 0."""
    from room_batches import room_map
    maps = interior_maps(root)
    wanted = red_tint_floor_rooms(root) if floor_rooms is None else {room.casefold() for room in floor_rooms}
    sets = palette_set_rooms(root) if set_rooms is None else {room.casefold(): index for room, index in set_rooms.items()}
    if any(not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= PALETTE_SET_MAX
           for index in sets.values()):
        raise ValueError('A palette set index is not 1..%d' % PALETTE_SET_MAX)
    rows, found, found_sets, interiors = {}, set(), set(), 0
    for tag, flags, payload in records(raw):
        if tag != 'CELL': continue
        fields = {}
        for key, value in subrecords(payload):
            if key == 'FRMR': break
            fields[key] = value
        if 'DELE' in fields or len(fields.get('DATA', b'')) != 12: continue
        if not struct.unpack_from('<I', fields['DATA'])[0] & 1: continue
        interiors += 1
        cell = string(fields.get('NAME', b''))
        floor = cell.casefold() in wanted
        if floor:
            found.add(cell.casefold())
        palette_set = sets.get(cell.casefold(), 0)
        if palette_set:
            found_sets.add(cell.casefold())
        own = floor or palette_set > 0           # the room's own values: a row whatever its fog
        ambi = bytes(fields.get('AMBI', b''))
        if len(ambi) != 16 and not own: continue
        density = struct.unpack_from('<f', ambi, 12)[0] if len(ambi) == 16 else 0.0
        if not density > 0:
            if not own: continue
            density = 0.0
        name = maps.get(cell.casefold()) or room_map(cell)
        encoded = name.encode('ascii')
        if not encoded or len(encoded) > 15:
            raise ValueError('Interior map name does not fit 15 bytes: ' + name)
        colour = ambi[8:11] if len(ambi) == 16 else bytes(3)
        rows[encoded] = colour + bytes([max(0, min(255, int(round(min(density, 1.0) * 255)))),
                                        INTERIOR_FLAG_RED_FLOOR if floor else 0, palette_set]) \
            + bytes(INTERIOR_FOG_ROW2 - INTERIOR_SET_BYTE - 1)
    missing = sorted(wanted - found)
    if missing and interiors:
        raise ValueError('Red tint floor room is not an interior cell of the master: ' + ', '.join(missing))
    missing = sorted(set(sets) - found_sets)
    if missing and interiors:
        raise ValueError('Palette set room is not an interior cell of the master: ' + ', '.join(missing))
    if len(rows) > INTERIOR_FOG_MAX:
        raise ValueError('Interior fog table exceeds runtime bounds: %d rows' % len(rows))
    return b'AWF2' + struct.pack('<I', len(rows)) + b''.join(n.ljust(16, b'\0') + rows[n] for n in sorted(rows))


def read_interior_fog(raw, flags=False):
    """Parse an AWF2 or AWF1 file: {map name: ((r, g, b), density 0..1)}; FLAGS: {map name: ((r, g, b), density
    0..1, flags, palette set)} (AWF1: flags 0, set 0). An AWF2 row with a reserved flag bit set or a reserved byte
    (22, 23) not 0 is refused: they are kept 0 for a later per-room value (interior_fog). Byte 21 is the room's
    palette set (PALETTE-PER-AREA-72)."""
    size = {b'AWF1': INTERIOR_FOG_ROW, b'AWF2': INTERIOR_FOG_ROW2}.get(bytes(raw[:4]))
    if size is None:
        raise ValueError('Not an interior fog file')
    count = struct.unpack_from('<I', raw, 4)[0]
    if len(raw) != 8 + size*count:
        raise ValueError('Interior fog file has the wrong shape')
    out = {}
    for i in range(count):
        row = raw[8+size*i:8+size*(i+1)]
        name = row[:16].rstrip(b'\0').decode('ascii')
        if size == INTERIOR_FOG_ROW2 and (row[20] & ~INTERIOR_FLAGS_KNOWN
                                          or any(row[INTERIOR_SET_BYTE + 1:INTERIOR_FOG_ROW2])):
            raise ValueError('Interior fog row %s: a reserved flag bit or byte is not 0' % name)
        look = (tuple(row[16:19]), row[19]/255)
        own = (row[20], row[INTERIOR_SET_BYTE]) if size == INTERIOR_FOG_ROW2 else (0, 0)
        out[name] = look + own if flags else look
    return out


def fixed(value,size):
    raw=value.encode('ascii')
    if not raw or len(raw)>=size or any(c<32 for c in raw):raise ValueError('Invalid journal identifier')
    return raw.ljust(size,b'\0')


# The journal index (JOURNAL-BOOK-32-QUESTS-59): AWJ2 rows are AWJ1's (id 64, stage i32, text offset u32, text length
# u32) and a u32 of the INFO's quest status flags, so the book can tell a finished quest (OpenMW 0.51
# mwdialogue/quest.cpp addEntry: QSTF finishes the quest, QSTR restarts it; QSTN names it). The engine reads both forms.
JOURNAL_ROW=80
JOURNAL_FINISHED,JOURNAL_RESTART,JOURNAL_NAME=1,2,4


def journal_assets(raw):
    import text_defines   # the engine's define codes (BOOK-TEXT-MACROS-58); here, not at import (see the imports)
    kind=None;quest=None;entries={};flags_of={};info_of={}
    for tag,flags,payload in records(raw):
        if tag not in ('DIAL','INFO'):continue
        f=dict(subrecords(payload))
        if tag=='DIAL':
            kind=f.get('DATA',b'\xff')[0];quest=string(f.get('NAME',b'')).lower()
        elif kind==4:
            if len(f.get('DATA',b''))!=12:raise ValueError('Malformed journal INFO data')
            stage=struct.unpack_from('<i',f['DATA'],4)[0]
            text=string(f['NAME']).replace('\r\n','\n').replace('\r','\n')
            text,_=text_defines.encode(text)   # the engine's define codes (BOOK-TEXT-MACROS-58, aw_textdef.c)
            body=text.encode('cp1252')+b'\0'
            if len(body)>8192 or b'\0' in body[:-1]:raise ValueError('Journal entry exceeds runtime text bounds')
            key=(quest,stage);info=string(f.get('INAM',b''));name='QSTN' in f
            if key in entries:
                # The selected masters in load order (JOURNAL-EXPANSION-OVERRIDES-66): Tribunal and Bloodmoon repeat
                # 1,833 base journal entries under their own INFO id, and a later master's INFO with the same id
                # replaces the earlier one in place. At one stage a journal entry wins over a quest-name row (QSTN,
                # the title: the book's titles come from quest_labels), and of two name rows the first stays
                # (OpenMW Quest::getName); two different entries at one stage stay ambiguous.
                old_info,old_name=info_of[key]
                if not (info and info==old_info) and not (old_name and not name):
                    if name:continue
                    raise ValueError('Ambiguous journal stage: '+str(key))
            entries[key]=body;info_of[key]=(info,name)
            flags_of[key]=((JOURNAL_FINISHED if 'QSTF' in f else 0)|(JOURNAL_RESTART if 'QSTR' in f else 0)|
                           (JOURNAL_NAME if 'QSTN' in f else 0))
    index=bytearray(b'AWJ2'+struct.pack('<I',len(entries)));blob=bytearray()
    for (quest,stage),body in sorted(entries.items()):
        index.extend(fixed(quest,64)+struct.pack('<iIII',stage,len(blob),len(body),flags_of[(quest,stage)]))
        blob.extend(body)
    return bytes(index),bytes(blob),len({key[0] for key in entries})


def quest_labels(raw, overrides):
    labels={}
    for tag,flags,payload in records(raw):
        if tag!='DIAL':continue
        f=dict(subrecords(payload))
        if f.get('DATA')!=b'\x04':continue
        source=string(f['NAME']);identifier=source.lower()
        # Base master has no QSTN quest titles. Derived labels are display-only;
        # source identifiers remain the lookup/save identity.
        words=re.sub(r'^[A-Za-z]+[0-9]*(?:_[0-9]+)?_', '', source)
        words=re.sub(r'(?<=[a-z])(?=[A-Z])',' ',words).replace('_',' ')
        label=overrides.get(identifier,words or source)
        labels[identifier]=label
    result=bytearray(b'AWQ1'+struct.pack('<I',len(labels)))
    for identifier,label in sorted(labels.items()):
        value=label.encode('cp1252')
        if len(value)>=96 or b'\0' in value:raise ValueError('Quest label exceeds 95 bytes')
        result.extend(fixed(identifier,64)+value.ljust(96,b'\0'))
    return bytes(result)


def _area2(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _inside(point, hull, tolerance=0.0):
    """True when point lies in the counter-clockwise convex hull, allowing tolerance units outside each edge."""
    if len(hull) < 3:
        return bool(hull) and all(min(abs(point[i]-h[i]) for h in hull) <= tolerance for i in (0, 1))
    for i, a in enumerate(hull):
        b = hull[(i+1) % len(hull)]
        length = math.hypot(b[0]-a[0], b[1]-a[1])
        if length and _area2(a, b, point)/length < -tolerance:
            return False
    return True


def lava_outline(hull, limit=LAVA_POINTS):
    """At most limit integer points of a pool's convex footprint, never outside it: the vertex whose removal loses
    the least area is dropped until the limit holds (a convex outline minus a vertex stays inside it), then the
    points are rounded to whole Morrowind units (within LAVA_TOLERANCE of the footprint)."""
    points = [[float(p[0]), float(p[1])] for p in hull]
    while len(points) > limit:
        n = len(points)
        drop = min(range(n), key=lambda i: abs(_area2(points[i-1], points[i], points[(i+1) % n])))
        del points[drop]
    out = []
    for x, y in points:
        q = [int(round(x)), int(round(y))]
        if q not in out:
            out.append(q)
    if len(out) == 2:      # degenerate: keep the pool as one point at its centre
        out = [[int(round(sum(p[0] for p in points)/len(points))), int(round(sum(p[1] for p in points)/len(points)))]]
    return out


def lava_layer(pools, land=None):
    """LAVA section rows of the molten exterior pools (tools/lava.exterior_pools rows: cell, hull in world units),
    in the census order: {cell, points, bounds, pool}. With land (tools/lava_map.land_heights of the master, the
    default of the builder) the rows are the VISIBLE lava: rectangles where the land lies below the pool surface,
    none for a buried pool (WORLDMAP-LAVA-MISMATCH-36). Without land, the earlier method: one outline per pool
    from its whole footprint, at most 16 points (kept selectable). A pool known only by its position is one point."""
    if land is not None:
        import lava_map
        rows, _step = lava_map.rows_for(pools, land, LAVA_POOLS_MAX)
        return rows
    rows = []
    for index, pool in enumerate(pools):
        hull = pool.get('hull') or ([pool['position'][:2]] if pool.get('position') else [])
        if not hull:
            raise ValueError('Lava pool without footprint or position')
        points = lava_outline(hull)
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        rows.append({'cell': [int(pool['cell'][0]), int(pool['cell'][1])], 'points': points,
                     'bounds': [min(xs), min(ys), max(xs), max(ys)], 'pool': index})
    if len(rows) > LAVA_POOLS_MAX:
        raise ValueError('Too many lava pools for the world map: %d' % len(rows))
    return rows


def check_lava_layer(rows, pools, land=None):
    """The layer check. With land (the visible-lava layer): every row belongs to a census pool in the same cell,
    lies inside that pool's footprint (within LAVA_TOLERANCE), and the layer agrees with the land
    (tools/lava_map.audit: painted on buried land, visible lava left out, land above the surface, per pool);
    the report carries the totals. Without land (the earlier whole-footprint layer): every census pool has its
    row in the same cell, the row's centre lies in the pool, and no row point lies outside its pool's footprint
    (beyond LAVA_TOLERANCE): the layer never paints non-lava."""
    if land is not None:
        import lava_map
        for row in rows:
            pool = pools[row['pool']] if 0 <= row.get('pool', -1) < len(pools) else None
            if pool is None:
                raise ValueError('Lava layer row without a census pool')
            if row['cell'] != [int(pool['cell'][0]), int(pool['cell'][1])]:
                raise ValueError('Lava layer row in the wrong cell: %r' % (row['cell'],))
            hull = pool.get('hull') or [pool['position'][:2]]
            if any(not _inside(p, hull, LAVA_TOLERANCE) for p in row['points']):
                raise ValueError('Lava layer outline leaves its pool in cell %r' % (row['cell'],))
        totals = lava_map.audit(rows, pools, land)['totals']
        return {'pools': len(pools), 'covered': len({r['pool'] for r in rows}), 'buried': totals['buried'],
                'cells': len({tuple(r['cell']) for r in rows}), 'points': sum(len(r['points']) for r in rows),
                'rects': len(rows), 'visible_area': totals['visible'], 'painted_area': totals['painted'],
                'overpaint_area': totals['overpaint'], 'missed_area': totals['missed'],
                'max_land_excess': totals['max_excess']}
    if len(rows) != len(pools):
        raise ValueError('Lava layer has %d pools, the census %d' % (len(rows), len(pools)))
    for row, pool in zip(rows, pools):
        hull = pool.get('hull') or [pool['position'][:2]]
        if row['cell'] != [int(pool['cell'][0]), int(pool['cell'][1])]:
            raise ValueError('Lava layer row in the wrong cell: %r' % (row['cell'],))
        if any(not _inside(p, hull, LAVA_TOLERANCE) for p in row['points']):
            raise ValueError('Lava layer outline leaves its pool in cell %r' % (row['cell'],))
        n = len(row['points'])
        centre = [sum(p[0] for p in row['points'])/n, sum(p[1] for p in row['points'])/n]
        if not _inside(centre, hull, LAVA_TOLERANCE):
            raise ValueError('Lava layer centre outside its pool in cell %r' % (row['cell'],))
    return {'pools': len(rows), 'covered': len(rows), 'cells': len({tuple(r['cell']) for r in rows}),
            'points': sum(len(r['points']) for r in rows)}


def lava_colour(palette, used):
    """The palette entry nearest the lava colour that no terrain pixel or the ocean fill uses and the sky overlay
    neither remaps nor remaps onto, so the colour on the map means lava and nothing else."""
    free = [i for i in range(256) if i not in used and i not in SKY_BANK_INDICES]
    if not free:
        raise ValueError('No free palette entry for the lava colour')
    return min(free, key=lambda i: (sum((palette[i*3+k]-LAVA_RGB[k])**2 for k in range(3)), i))


def lava_section(rows, colour):
    """LAVA section: tag and <III> pools, points, colour; per pool <hhHH4i> cell x, cell y, points, 0, bounds
    (x0, y0, x1, y1); then every point <ii> in pool order. Morrowind world units, little-endian."""
    raw = bytearray(LAVA_TAG + struct.pack('<III', len(rows), sum(len(r['points']) for r in rows), colour))
    for r in rows:
        raw.extend(struct.pack('<hhHH4i', r['cell'][0], r['cell'][1], len(r['points']), 0, *r['bounds']))
    for r in rows:
        for x, y in r['points']:
            raw.extend(struct.pack('<ii', x, y))
    return bytes(raw)


def lava_section_offset(raw):
    """Offset of the LAVA section of an AWM2 file (after the header, areas and pixels)."""
    width, height = struct.unpack_from('<HH', raw, 4)
    return 32 + 60 * struct.unpack_from('<I', raw, 24)[0] + width * height


def lava_section_colour(raw):
    return struct.unpack_from('<I', raw, lava_section_offset(raw) + 12)[0]


# MAP-ORIGINAL-POI-66 (a): the land colours of OpenMW's world map (apps/openmw/mwrender/globalmap.cpp: per cell the 9 x 9
# WNAM heights of its LAND record, index = WNAM + 128 into a 256-entry colour table; below 128 is water). The table is
# OpenMW's files/data/textures/omw_map_color_palette.dds (OpenMW, GPLv3), written here as its piecewise-linear stops
# (index, RGB): the water ramp 0..127, the shore band 128..141, then the land darkening to the peaks. Builder only:
# the engine never carries these values. Behind a switch (AMIWIND_MAP_COLOURS=openmw); the default stays the terrain
# overview until a picture comparison is saved (docs/WORLD_MAP_AND_JOURNAL.md).
MAP_COLOURS = ('terrain', 'openmw')
DEFAULT_MAP_COLOURS = 'terrain'
MAP_COLOURS_VARIABLE = 'AMIWIND_MAP_COLOURS'
OPENMW_MAP_STOPS = ((0, (24, 36, 33)), (127, (37, 55, 50)), (128, (66, 48, 33)), (141, (40, 29, 20)), (255, (5, 5, 5)))
WNAM_SIDE = 9                 # WNAM texels per cell side (ESM::Land::LAND_GLOBAL_MAP_LOD_SIZE_SQRT)


def map_colours(value=None):
    """The world map's land colours: the argument, else AMIWIND_MAP_COLOURS, else the shipped default (terrain)."""
    value = value or os.environ.get(MAP_COLOURS_VARIABLE) or DEFAULT_MAP_COLOURS
    if value not in MAP_COLOURS:
        raise ValueError('map_colours must be terrain or openmw')
    return value


def openmw_map_colour(index):
    """RGB of a WNAM + 128 index (0..255) on OpenMW's map colour table."""
    if not 0 <= index <= 255:
        raise ValueError('map colour index out of range')
    for (i0, c0), (i1, c1) in zip(OPENMW_MAP_STOPS, OPENMW_MAP_STOPS[1:]):
        if i0 <= index <= i1:
            f = 0.0 if i1 == i0 else (index - i0) / (i1 - i0)
            return tuple(int(round(a + (b - a) * f)) for a, b in zip(c0, c1))
    raise AssertionError('stops cover 0..255')


def wnam_heights(master):
    """{(x, y): 81 signed WNAM bytes} of the master's exterior LAND records (rows south to north, as globalmap.cpp)."""
    out = {}
    for tag, flags, payload in records(master):
        if tag != 'LAND':
            continue
        fields = dict(subrecords(payload))
        if 'DELE' in fields or len(fields.get('INTV', b'')) != 8 or len(fields.get('WNAM', b'')) != WNAM_SIDE * WNAM_SIDE:
            continue
        out[struct.unpack('<ii', fields['INTV'])] = struct.unpack('<81b', fields['WNAM'])
    return out


def wnam_picture(heights, bounds):
    """The OpenMW-coloured world map over BOUNDS (cells: x0, y0, x1, y1, exclusive ends), 9 pixels per cell, north up;
    cells without WNAM are water at index 0."""
    x0, y0, x1, y1 = bounds
    w, h = (x1 - x0) * WNAM_SIDE, (y1 - y0) * WNAM_SIDE
    if w < 1 or h < 1:
        raise ValueError('empty map bounds')
    table = [openmw_map_colour(i) for i in range(256)]
    out = Image.new('RGB', (w, h), table[0])
    px = out.load()
    for (cx, cy), wnam in heights.items():
        if not (x0 <= cx < x1 and y0 <= cy < y1):
            continue
        for vy in range(WNAM_SIDE):
            row = (y1 - 1 - cy) * WNAM_SIDE + (WNAM_SIDE - 1 - vy)   # image y grows southward
            for vx in range(WNAM_SIDE):
                px[(cx - x0) * WNAM_SIDE + vx, row] = table[wnam[vy * WNAM_SIDE + vx] + 128]
    return out


def record_bounds(master):
    """The world map's bounds in cells (x0, y0, x1, y1; the ends exclusive, as terrain_bounds): the box of every live
    exterior CELL record of the master (the merged master of the selected masters, mwad.masters.master_path). OpenMW's
    world map spans exactly that box (apps/openmw/mwrender/globalmap.cpp 291-308: every exterior cell record), so with
    Bloodmoon the map holds Solstheim and the open sea between the islands, and the sea margin of both: cells x -29..23,
    y -19..28 (SOL-SEA-CROSSING-68, WORLDMAP-ONE-ISLAND-64). The LAND-with-heights box the terrain overview covers is
    smaller (dev12: x -28..23, y -16..28) and left out the westernmost sea column and Vvardenfell's southern rows.
    None when the master has no exterior cell record."""
    xs,ys=[],[]
    for tag,flags,payload in records(master):
        if tag!='CELL' or flags&0x20:continue
        fields={}
        for k,v in subrecords(payload):
            if k=='FRMR':break
            fields.setdefault(k,v)
        data=fields.get('DATA',b'')
        if 'DELE' in fields or len(data)<12:continue
        bits,x,y=struct.unpack_from('<Iii',data)
        if bits&1:continue
        xs.append(x);ys.append(y)
    return (min(xs),min(ys),max(xs)+1,max(ys)+1) if xs else None


def map_picture(image, picture_bounds, bounds):
    """IMAGE (drawn over PICTURE_BOUNDS, cells, ends exclusive) placed on a transparent canvas over BOUNDS at the same
    pixels per cell; the canvas outside the picture is the open sea (map_asset lays the ocean colour under it). The
    image itself when both are the same box."""
    pb,b=[int(v) for v in picture_bounds],[int(v) for v in bounds]
    if pb==b:return image
    if pb[0]<b[0] or pb[1]<b[1] or pb[2]>b[2] or pb[3]>b[3]:
        raise ValueError('the terrain picture %s reaches past the map bounds %s'%(pb,b))
    kx,ky=image.size[0]/(pb[2]-pb[0]),image.size[1]/(pb[3]-pb[1])
    canvas=Image.new('RGBA',(round(kx*(b[2]-b[0])),round(ky*(b[3]-b[1]))),(0,0,0,0))
    canvas.paste(image.convert('RGBA'),(round(kx*(pb[0]-b[0])),round(ky*(b[3]-pb[3]))))
    return canvas


def map_asset(report, image, palette, version='v1', lava_rows=None):
    """map.awm: v1 = AWM1; v2 = the same bytes under AWM2 followed by the LAVA section of lava_rows. The bounds:
    report['map_bounds'] (the box of every exterior cell record, record_bounds; IMAGE already drawn over it) when
    the report has them, else the terrain overview's own box."""
    if version not in WORLD_MAPS:raise ValueError('world_map must be v1 or v2')
    if len(palette)!=768:raise ValueError('Expected runtime palette')
    bounds=report.get('map_bounds') or report['terrain_bounds'];dx=bounds[2]-bounds[0];dy=bounds[3]-bounds[1]
    height=512;width=round(height*dx/dy)
    if not 1<=width<=512: # Keep the longest dimension bounded.
        width=512;height=round(width*dy/dx)
    pal=Image.new('P',(1,1));pal.putpalette(palette)
    background=Image.new('RGBA',image.size,(34,66,84,255));background.alpha_composite(image.convert('RGBA'))
    pixels=background.convert('RGB').resize((width,height),Image.Resampling.BOX).quantize(palette=pal,dither=Image.Dither.NONE).tobytes()
    areas=report['areas']
    raw=bytearray(b'AWM1'+struct.pack('<HH4iII',width,height,*[v*8192 for v in bounds],len(areas),Image.new('RGB',(1,1),(34,66,84)).quantize(palette=pal,dither=Image.Dither.NONE).getpixel((0,0))))
    for area in areas:
        stem={'Balmora':'balmora','Seyda Neen':'seyda'}[area['name']]
        raw.extend(fixed(stem,16)+fixed(area['name'],32)+struct.pack('<3f',*area['centre'],area['scale']))
    raw.extend(pixels)
    if version=='v2':
        raw[:4]=b'AWM2'
        raw.extend(lava_section(lava_rows or [],lava_colour(palette,set(pixels)|{raw[28]})))
    return bytes(raw)


def prepare(data_files,survey,scene,world_map=None,lava_pools=None,colours=None,places=None):
    # PLACES: the districts the build presents as exterior cells (tools/presented_exterior.py build_places): their
    # smoke and steam emitters join the smoke table at their moved places (DISTRICT-SMOKE-NOT-IN-TABLE-72, v0.0.72)
    scene=ensure_external(scene,'private world UI');dest=scene/'id1/world';dest.mkdir(parents=True,exist_ok=True)
    master=master_path(data_files).read_bytes()
    if survey is None:
        # Normal image builds need only the terrain overview, not the much
        # broader scenery-density survey. Use the same source terrain routine.
        from mwad.audit import load_esm
        from mwad.archives import layered_bsa
        from npc_geometry import Assets
        from survey_vvardenfell import terrain_arrays
        from world_survey import area_catalogue
        with scratch_dir('amiwind-world-map-') as directory:
            temp=Path(directory);source=load_esm(master_path(data_files))
            bounds,stats,terrain=terrain_arrays(source,temp,Assets(data_files,layered_bsa(data_files)))
            report={'master_sha256':source['sha256'],'terrain_bounds':bounds,
                    'areas':area_catalogue(Path(__file__).resolve().parents[1])}
            (temp/'world-survey.json').write_text(json.dumps(report))
            return prepare(data_files,temp,scene,world_map,lava_pools,colours,places)
    report=json.loads((survey/'world-survey.json').read_text())
    if hashlib.sha256(master).hexdigest()!=report['master_sha256']:raise ValueError('Survey/master mismatch')
    palette=(scene/'id1/gfx/palette.lmp').read_bytes()
    index,blob,quests=journal_assets(master)
    labels=quest_labels(master,json.loads((Path(__file__).resolve().parents[1]/'config/journal_titles.json').read_text()))
    version=world_map_version(world_map);lava_report=None;rows=None
    if version=='v2':
        if lava_pools is None:
            from lava import exterior_pools
            lava_pools=exterior_pools(data_files)
        import lava_map
        land=lava_map.land_heights(master)      # the visible lava only: land above a pool buries it (WORLDMAP-LAVA-MISMATCH-36)
        rows=lava_layer(lava_pools,land);lava_report=check_lava_layer(rows,lava_pools,land)
    colours=map_colours(colours)
    # the map spans the box of every exterior cell record (record_bounds, OpenMW's world map); the terrain overview
    # is drawn over its own LAND box and placed in it (map_picture)
    bounds=record_bounds(master)
    report=dict(report,map_bounds=list(bounds) if bounds else list(report['terrain_bounds']))
    picture=wnam_picture(wnam_heights(master),report['map_bounds']) if colours=='openmw' else \
        map_picture(Image.open(survey/'terrain.png'),report['terrain_bounds'],report['map_bounds'])
    worldmap=map_asset(report,picture,palette,version,rows)
    looks,hours,weather_info=weather_settings(data_files)
    # MESH-PARTICLE-EMITTERS: the exterior smoke and steam emitters of the placed meshes (tools/particle_emitters.py)
    from particle_emitters import smoke_table
    smoke,smoke_report=smoke_table(data_files,places=places)
    from particle_emitters import smoke_sprite
    puff=smoke_sprite(data_files,palette)          # None without the particle texture: the engine then draws no smoke
    for name in OPTIONAL_WORLD_UI_FILES:
        if (dest/name).exists():(dest/name).unlink()
    if puff is not None:(dest/'smoke.spr').write_bytes(puff)
    fog=interior_fog(master)
    for name,raw in [('map.awm',worldmap),('journal.awj',index),('entries.dat',blob),('quests.awq',labels),
                     ('region-names.awn',region_names(master)),('region-weather.aww',region_weather(master,looks,hours)),
                     ('interior-fog.awf',fog),('smoke.aws',smoke)]:
        (dest/name).write_bytes(raw)
    own=read_interior_fog(fog,flags=True)
    receipt={'format':'AmiWind world UI 1','master_sha256':report['master_sha256'],
             'palette_sha256':hashlib.sha256(palette).hexdigest(),'journal_quests':quests,
             'journal_entries':(len(index)-8)//JOURNAL_ROW,'journal_text_bytes':len(blob),'map_bytes':len(worldmap),
             'region_weather':dict(weather_info,hours=hours),
             # the rooms whose row carries the red tint floor flag (config/red-tint-floor-rooms.json)
             'red_tint_floor_rooms':sorted(n for n,row in own.items() if row[2]&INTERIOR_FLAG_RED_FLOOR),
             # the rooms whose row names a palette set (config/palette-sets.json, PALETTE-PER-AREA-72): {map: set}
             'palette_set_rooms':{n:row[3] for n,row in sorted(own.items()) if row[3]},
             # the emitters left out for a particle texture without a visible texel, by model (CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72)
             'smoke':{'rows':smoke_report['rows'],'by_kind':smoke_report['by_kind'],'clear':smoke_report['clear']},
             'files':{name:hashlib.sha256((dest/name).read_bytes()).hexdigest() for name in WORLD_UI_FILES+OPTIONAL_WORLD_UI_FILES
                      if name in WORLD_UI_FILES or (dest/name).exists()}}
    if version=='v2':
        # v1 keeps its receipt byte for byte; v2 records the format and the lava coverage check.
        receipt['map_format']='AWM2';receipt['lava_layer']=dict(lava_report,colour=lava_section_colour(worldmap))
    if colours!=DEFAULT_MAP_COLOURS:receipt['map_colours']=colours   # the default keeps its receipt byte for byte
    (dest/'conversion.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt

def prepare_image(data_files, scene, places=None):
    """The image step's world UI (prepare with no survey: the terrain overview from the master) as its own timed
    phase. build_aga.build_image runs it in a spawned worker beside the combat data and the player view (about 10 s
    on one core, none of which reads or writes id1/world or the palette), then validates it where it ran before
    (BUILD-IMAGE-FINALIZE-UNDERUSED-48). PLACES: the districts the build presents as exterior cells (build_aga
    presented_places; their smoke rows, DISTRICT-SMOKE-NOT-IN-TABLE-72), None without them."""
    import build_profile
    with build_profile.phase('Image: world UI', detail='beside the combat data and the player view'):
        return prepare(data_files, None, scene, places=places)


def validate(id1):
    dest=Path(id1)/'world';receipt=json.loads((dest/'conversion.json').read_text())
    expected=set(WORLD_UI_FILES)
    if receipt.get('format')!='AmiWind world UI 1' or not expected<=set(receipt.get('files',{}))<=expected|set(OPTIONAL_WORLD_UI_FILES):
        raise ValueError('Incomplete world/journal conversion receipt')
    if receipt['palette_sha256']!=hashlib.sha256((Path(id1)/'gfx/palette.lmp').read_bytes()).hexdigest():
        raise ValueError('World map palette is stale; regenerate world UI assets')
    for name,digest in receipt['files'].items():
        if hashlib.sha256((dest/name).read_bytes()).hexdigest()!=digest:raise ValueError('World UI hash mismatch: '+name)
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-files',type=Path,required=True);p.add_argument('--survey',type=Path,help='Reuse a complete survey; absent builds only the overview');p.add_argument('--scene',type=Path,required=True)
    p.add_argument('--world-map',choices=WORLD_MAPS,default=None,help='Map file format: v2 (default: with the lava pools) or v1 (terrain and settlements only)')
    p.add_argument('--map-colours',choices=MAP_COLOURS,default=None,help='World map land colours: terrain (default: the terrain overview) or openmw (OpenMW''s colours from the cells'' WNAM heights)')
    a=p.parse_args();prepare(a.data_files,a.survey,a.scene,a.world_map,colours=a.map_colours)
    print(json.dumps(validate(a.scene/'id1'),indent=2))
