# SPDX-License-Identifier: GPL-3.0-only
"""Palette sets per area (PALETTE-PER-AREA-72, docs/PALETTE_PER_AREA.md): the image's set files and the worldspawn key
of the exterior areas' frame maps.

A set is a shown palette, a light table (colormap) and a fog table, written as gfx/palsetNNN.aps (format APS1, 21,264
bytes): a 16-byte head ('APS1', the set's index, its kind, its flags, 9 bytes 0), then the palette (768 bytes), the
colormap (64 x 256) and the fog table (16 x 256), as the engine reads them into the buffers in use
(engine/aga/src/aw_palset.c). Kinds: 1 whole (the area's textures are quantized onto the set's palette), 2 light tables
only (the textures stay on the shared palette). Flag bit 0: the red placement tint keeps its floor in the set's area.

config/palette-sets.json lists the sets: an exterior area by its CHIM stores (each frame map of those stores gets the
worldspawn key "_chim_palette" beside "_chim_world"), a room by its cell name (its row of world/interior-fog.awf names the
set at byte 21, tools/prepare_world_ui.py interior_fog). "palette": "shared" is the only source built so far: the set's
three tables are the image's own gfx/palette.lmp, colormap.lmp and fog.lmp, byte for byte, so a set looks as the shared
palette does until a palette fitted to its area is built. "ramps": the ramp files (config/scene-palette-ramp.json and
the like) whose every entry the set's palette must hold; the image step refuses a set that lacks one.

install() runs in the image step (tools/build_aga.py) after the stores of frames are installed: it marks the frame maps,
writes a set file for every set an area of the image asks for (a marked frame map or a room row), and returns the
receipt. Kept free of numpy and PIL."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'palette-sets.json'
MAGIC = b'APS1'
HEAD_BYTES = 16
PALETTE_BYTES = 768
COLORMAP_BYTES = 64 * 256
FOG_BYTES = 16 * 256
SET_BYTES = HEAD_BYTES + PALETTE_BYTES + COLORMAP_BYTES + FOG_BYTES      # 21,264: aw_palset.c PALSET_BYTES
KINDS = {'whole': 1, 'tables': 2}
FLAG_RED_TINT_FLOOR = 1
SET_MAX = 255
KEY = '_chim_palette'
STORE_KEY = '_chim_world'
SHARED = ('gfx/palette.lmp', 'gfx/colormap.lmp', 'gfx/fog.lmp')
SIZES = (PALETTE_BYTES, COLORMAP_BYTES, FOG_BYTES)
INTERIOR_FOG = 'world/interior-fog.awf'
SET_KEYS = {'index', 'name', 'kind', 'stores', 'rooms', 'palette', 'ramps', 'red_tint_floor', 'about'}
PALETTES = ('shared',)


def set_file(index):
    """The image path of set INDEX (id1-relative), as the engine opens it."""
    return 'gfx/palset%03d.aps' % index


def _names(value, what, name):
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) and v and v.strip() == v for v in value):
        raise ValueError('config/palette-sets.json: set %s: %s must be a list of names' % (name, what))
    if len({v.casefold() for v in value}) != len(value):
        raise ValueError('config/palette-sets.json: set %s names one of its %s twice' % (name, what))
    return list(value)


def load(path=None):
    """The checked sets of config/palette-sets.json: [{index, name, kind, stores, rooms, palette, ramps,
    red_tint_floor}], sorted by index. Refused: an index outside 1..255 or used twice, an unknown key or kind, a
    store or room in two sets, a set without an area, a whole set naming rooms (a room's textures are on the
    shared palette), a palette other than the ones built (shared)."""
    path = Path(path) if path else CONFIG
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('format') != 1 or not isinstance(data.get('sets'), list):
        raise ValueError('config/palette-sets.json: format 1 with a list of sets expected')
    out, stores, rooms = [], {}, {}
    for entry in data['sets']:
        if not isinstance(entry, dict):
            raise ValueError('config/palette-sets.json: a set is an object')
        name = entry.get('name')
        if not isinstance(name, str) or not name.strip():
            raise ValueError('config/palette-sets.json: every set has a name')
        unknown = sorted(set(entry) - SET_KEYS)
        if unknown:
            raise ValueError('config/palette-sets.json: set %s: unknown keys %s' % (name, ', '.join(unknown)))
        index = entry.get('index')
        if not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= SET_MAX:
            raise ValueError('config/palette-sets.json: set %s: the index is not 1..%d' % (name, SET_MAX))
        if any(s['index'] == index for s in out):
            raise ValueError('config/palette-sets.json: the index %d is used twice' % index)
        kind = entry.get('kind')
        if kind not in KINDS:
            raise ValueError('config/palette-sets.json: set %s: the kind is one of %s' % (name, ', '.join(KINDS)))
        own_stores = _names(entry.get('stores'), 'stores', name)
        own_rooms = _names(entry.get('rooms'), 'rooms', name)
        if not own_stores and not own_rooms:
            raise ValueError('config/palette-sets.json: set %s names no store and no room' % name)
        if kind == 'whole' and own_rooms:
            raise ValueError('config/palette-sets.json: set %s: a whole set names stores only (a room\'s textures are '
                             'on the shared palette; its set is light tables only)' % name)
        for store in own_stores:
            if store.casefold() in stores:
                raise ValueError('config/palette-sets.json: the store %s is in two sets' % store)
            stores[store.casefold()] = index
        for room in own_rooms:
            if room.casefold() in rooms:
                raise ValueError('config/palette-sets.json: the room %s is in two sets' % room)
            rooms[room.casefold()] = index
        palette = entry.get('palette', 'shared')
        if palette not in PALETTES:
            raise ValueError('config/palette-sets.json: set %s: the palette is one of %s (the ones built so far)'
                             % (name, ', '.join(PALETTES)))
        ramps = _names(entry.get('ramps'), 'ramps', name)
        floor = entry.get('red_tint_floor', False)
        if not isinstance(floor, bool):
            raise ValueError('config/palette-sets.json: set %s: red_tint_floor is true or false' % name)
        out.append({'index': index, 'name': name, 'kind': kind, 'stores': own_stores, 'rooms': own_rooms,
                    'palette': palette, 'ramps': ramps, 'red_tint_floor': floor})
    return sorted(out, key=lambda s: s['index'])


def ramp_entries(rel, root=None):
    """[(index, (r, g, b))] of a ramp file (schema 1, 'entries' of index and rgb), REL relative to the checkout."""
    path = (Path(root) if root else ROOT) / rel
    data = json.loads(path.read_text(encoding='utf-8'))
    entries = data.get('entries') if isinstance(data, dict) else None
    if data.get('schema') != 1 or not isinstance(entries, list) or not entries:
        raise ValueError('Palette set ramp %s: schema 1 with entries expected' % rel)
    out = []
    for row in entries:
        index, rgb = row.get('index'), row.get('rgb')
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index <= 255 \
                or not isinstance(rgb, list) or len(rgb) != 3 \
                or not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 255 for v in rgb):
            raise ValueError('Palette set ramp %s: an entry needs an index 0..255 and an RGB triple' % rel)
        out.append((index, tuple(rgb)))
    return out


def missing_ramp_entries(palette, ramp):
    """The entries of RAMP ([(index, rgb)]) that PALETTE (768 bytes) does not hold at their index."""
    return [(i, rgb) for i, rgb in ramp if tuple(palette[i * 3:i * 3 + 3]) != rgb]


def flags_of(entry):
    return FLAG_RED_TINT_FLOOR if entry.get('red_tint_floor') else 0


def set_bytes(entry, palette, colormap, fog):
    """The APS1 file of set ENTRY with the three tables."""
    if (len(palette), len(colormap), len(fog)) != SIZES:
        raise ValueError('Palette set %d: the palette, colormap and fog table must be %d, %d and %d bytes'
                         % ((entry['index'],) + SIZES))
    head = MAGIC + bytes([entry['index'], KINDS[entry['kind']], flags_of(entry)]) + bytes(HEAD_BYTES - 7)
    return head + bytes(palette) + bytes(colormap) + bytes(fog)


def read_set(raw):
    """(index, kind, flags, palette, colormap, fog) of an APS1 file; ValueError for anything the engine refuses."""
    raw = bytes(raw)
    if len(raw) != SET_BYTES or raw[:4] != MAGIC or raw[5] not in KINDS.values() \
            or raw[6] & ~FLAG_RED_TINT_FLOOR or any(raw[7:HEAD_BYTES]) or not 1 <= raw[4] <= SET_MAX:
        raise ValueError('Not a palette set file of this engine')
    at = HEAD_BYTES
    palette, colormap = raw[at:at + PALETTE_BYTES], raw[at + PALETTE_BYTES:at + PALETTE_BYTES + COLORMAP_BYTES]
    return raw[4], raw[5], raw[6], palette, colormap, raw[SET_BYTES - FOG_BYTES:]


_BLOCK = re.compile(rb'\{[^{}]*\}')
_FIELD = re.compile(rb'"([^"]*)"\s+"([^"]*)"')


def mark_entities(lump, index):
    """The entity lump with "_chim_palette" "INDEX" right after the worldspawn's "_chim_world" value, and whether it
    changed. The rest of the lump is kept byte for byte. A worldspawn that already names INDEX is left as it is; one
    that names another set, or has no "_chim_world", is refused."""
    lump = bytes(lump)
    block = _BLOCK.search(lump)
    if not block:
        raise ValueError('The map has no worldspawn')
    fields = _FIELD.findall(block.group(0))
    have = [v for k, v in fields if k == KEY.encode('ascii')]
    if have:
        if have != [str(index).encode('ascii')]:
            raise ValueError('The worldspawn already names palette set %s' % b', '.join(have).decode('latin-1'))
        return lump, False
    store = re.compile(rb'"' + STORE_KEY.encode('ascii') + rb'"\s+"[^"]*"').search(lump, block.start(), block.end())
    if not store:
        raise ValueError('The worldspawn has no %s' % STORE_KEY)
    insert = ('\n"%s" "%d"' % (KEY, index)).encode('ascii')
    return lump[:store.end()] + insert + lump[store.end():], True


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def mark_frame_maps(id1, stores):
    """Write "_chim_palette" into every CHIM frame map in ID1/maps whose "_chim_world" is a key of STORES ({store:
    set index}). Returns {file name: {'store', 'set', 'bytes', 'sha256', 'changed'}} of every such map."""
    from chim import format as F
    from map_files import FRAME_KEY, head_bytes, map_files, worldspawn
    wanted = {s.casefold(): i for s, i in stores.items()}
    out = {}
    for path in map_files(Path(id1) / 'maps'):
        head = worldspawn(head_bytes(path))
        store = head.get(STORE_KEY)
        if FRAME_KEY not in head or not store or store.casefold() not in wanted:
            continue
        index = wanted[store.casefold()]
        data = path.read_bytes()
        lumps = F.read_brush_image(data)
        try:
            lump, changed = mark_entities(lumps[0], index)
        except ValueError as exc:
            raise ValueError('Palette set %d: frame map %s: %s' % (index, path.name, exc)) from None
        if changed:
            lumps[0] = lump
            data = F.brush_image(lumps)[0]
            path.write_bytes(data)
        out[path.name] = {'store': store, 'set': index, 'bytes': len(data), 'sha256': _sha256(data),
                          'changed': changed}
    return out


def room_rows(id1):
    """{room map name: set index} of the rows of ID1/world/interior-fog.awf that name a set (byte 21); {} without
    the file."""
    path = Path(id1) / INTERIOR_FOG
    if not path.is_file():
        return {}
    from prepare_world_ui import read_interior_fog
    return {name: row[3] for name, row in read_interior_fog(path.read_bytes(), flags=True).items() if row[3]}


def update_records(records, maps):
    """Follow rewritten frame maps in the image's map records (the stores' records: 'map' or 'file' names the map;
    'bytes' and 'sha256' are moved to the written file where the record has them). Returns the count updated."""
    count = 0
    for record in records or ():
        name = Path(str(record.get('map') or record.get('file') or '')).name
        found = maps.get(name)
        if not found or not found['changed']:
            continue
        for key in ('bytes', 'sha256'):
            if key in record:
                record[key] = found[key]
        count += 1
    return count


def install(id1, config=None, root=None, records=None):
    """The image step: mark the frame maps of every store a set names, write gfx/palsetNNN.aps for every set an area
    of the image asks for (a marked frame map or a room row of world/interior-fog.awf), and return the receipt.
    RECORDS: the stores' map records to follow the rewritten maps (update_records). Refused: a room row naming a
    set the config does not hold or holding no rooms, a set whose palette lacks an entry of one of its ramps, a
    store a set names that is in the image (ID1/<store>) with no frame map marked."""
    id1 = Path(id1)
    sets = load(config)
    by_index = {s['index']: s for s in sets}
    maps = mark_frame_maps(id1, {store: s['index'] for s in sets for store in s['stores']})
    rows = room_rows(id1)
    for name, index in sorted(rows.items()):
        if index not in by_index or not by_index[index]['rooms']:
            raise ValueError('Room %s asks for palette set %d, which config/palette-sets.json does not give rooms'
                             % (name, index))
    for entry in sets:
        for store in entry['stores']:
            if (id1 / store).is_dir() and not any(m['store'].casefold() == store.casefold() for m in maps.values()):
                raise ValueError('Palette set %d: the store %s is in the image but no frame map of it was marked'
                                 % (entry['index'], store))
    used = sorted({m['set'] for m in maps.values()} | set(rows.values()))
    tables = []
    for rel, size in zip(SHARED, SIZES):
        raw = (id1 / rel).read_bytes() if (id1 / rel).is_file() else b''
        if len(raw) < size:
            raise ValueError('Palette sets: the image\'s %s is missing or short (%d of %d bytes)' % (rel, len(raw), size))
        tables.append(raw[:size])
    palette, colormap, fog = tables
    receipt = {'format': 1, 'config': 'config/palette-sets.json',
               'shared': {rel: _sha256(raw) for rel, raw in zip(SHARED, tables)}, 'sets': [],
               'not_in_image': [s['index'] for s in sets if s['index'] not in used]}
    for index in used:
        entry = by_index[index]
        carried = {}
        for rel in entry['ramps']:
            missing = missing_ramp_entries(palette, ramp_entries(rel, root))
            if missing:
                raise ValueError('Palette set %d (%s): its palette lacks %d entries of %s (first: entry %d %s)'
                                 % (index, entry['name'], len(missing), rel, missing[0][0], list(missing[0][1])))
            carried[rel] = 'carried'
        raw = set_bytes(entry, palette, colormap, fog)
        out = id1 / set_file(index)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw)
        own_maps = sorted(n for n, m in maps.items() if m['set'] == index)
        receipt['sets'].append({
            'index': index, 'name': entry['name'], 'kind': entry['kind'], 'flags': flags_of(entry),
            'file': set_file(index), 'bytes': len(raw), 'sha256': _sha256(raw), 'palette': entry['palette'],
            'same_tables_as_shared': True, 'ramps': carried,
            'stores': {store: sum(1 for n in own_maps if maps[n]['store'].casefold() == store.casefold())
                       for store in entry['stores']},
            'frame_maps_marked': sum(1 for n in own_maps if maps[n]['changed']),
            'rooms': sorted(n for n, i in rows.items() if i == index)})
    receipt['records_updated'] = update_records(records, maps)
    return receipt


def early(context, config=None, root=None):
    """The early check 'palette-sets' (tools/build_preflight.py EARLY_CHECKS, phase inputs; tools/finalize_checks.py
    install_palette_sets): what install() would refuse on the checkout alone, in the build's first minute: the config
    (load), every ramp file of every set, and every store a set names being one the image can install (the island's
    'chim' or a store of tools/chim/layer_stores.py). The ramp entries against the image's own palette and the frame
    maps' marks need the palette and the maps the image step writes; a room the masters do not hold is refused by the
    world-ui stage (tools/prepare_world_ui.py interior_fog). Needs no game data. [problem]; [] when all is well."""
    try:
        sets = load(config)
    except (OSError, ValueError) as exc:
        return [str(exc)]
    from chim.layer_stores import store_kinds
    known = {store.casefold() for store in store_kinds()} | {'chim'}
    problems = []
    for entry in sets:
        for rel in entry['ramps']:
            try:
                ramp_entries(rel, root)
            except (OSError, ValueError, AttributeError) as exc:
                problems.append('set %d (%s): the ramp %s cannot be read (%s)' % (entry['index'], entry['name'], rel,
                                                                                exc))
        for store in entry['stores']:
            if store.casefold() not in known:
                problems.append('set %d (%s): %s is no store the image installs (%s)'
                                % (entry['index'], entry['name'], store, ', '.join(sorted(known))))
    return problems


def text(receipt):
    """One line per set for the build log."""
    lines = []
    for s in receipt['sets']:
        where = ', '.join(['%s (%d frame maps)' % (k, v) for k, v in sorted(s['stores'].items())] +
                          ['room %s' % r for r in s['rooms']])
        lines.append('[palette-sets] set %d %s: %s, flags %d, %s (%d bytes), ramps %s; %s' % (
            s['index'], s['name'], s['kind'], s['flags'], s['file'], s['bytes'],
            ', '.join(sorted(s['ramps'])) or 'none', where))
    if receipt['not_in_image']:
        lines.append('[palette-sets] not in this image (no area of theirs): sets %s'
                     % ', '.join(str(i) for i in receipt['not_in_image']))
    return '\n'.join(lines)
