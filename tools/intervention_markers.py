# SPDX-License-Identifier: GPL-3.0-only
"""Where Divine and Almsivi Intervention take the player (DIVINE-ALMSIVI-INTERVENTION-74; docs/MAGIC_EFFECTS.md
"Divine and Almsivi Intervention"; engine aw_intervention.h).

The original's rule, as OpenMW 0.53 carries it out (read for the logic, our own code):
- apps/openmw/mwmechanics/spelleffects.cpp 476-502: on the player alone, while the scripts allow teleporting,
  World::teleportToClosestMarker with the object "divinemarker" (Divine Intervention, effect 62) or "templemarker"
  (Almsivi Intervention, effect 63); the player is put at the marker's place and facing (ActionTeleport, nobody taken
  along); with no marker found nothing happens (worldimp.cpp 3323-3337);
- apps/openmw/mwworld/worldimp.cpp 3176-3230 getClosestMarker: outdoors the search starts from the player's last
  known exterior place (his own place there: mwworld/player.cpp 463-467 keeps it every frame); in an interior it walks
  the doors, cell by cell, each cell counting as one step: a cell holding the marker gives that marker, the first door
  of a cell that leads outdoors gives its destination as the place to search from, other doors add their cells to the
  next step (the cells of one step in the order of their names, case ignored, as a std::set of ids holds them);
- worldimp.cpp 3232-3300 getClosestMarkerFromExteriorPosition: among the markers of the exterior cells, those on the
  smallest square ring of grid cells around the place's grid cell (8192 units a cell) win, a marker in the place's own
  cell at once; on that ring the first met going along its edge from the south-west corner east, then north, west and
  south again. The UESP pages on both effects name this square measure (a marker one cell further on the diagonal is
  as near as one straight ahead) and the expansions' places: Mournhold's two markers stand in its interior cells, so
  only the places in and below Mournhold reach them; Fort Frostmoth's shrine on Solstheim is an exterior one.

The markers are placed objects of the masters (STAT DivineMarker and TempleMarker; never drawn: src/mwad/markers.py).
This tool reads them from the merged master the build selected, and writes the image's table id1/intervention-markers.txt
(the engine reads it only when such a spell lands, nothing of it is kept):

    AWIM1
    P BX BY SX SY NUMBER      a district the image presents as exterior cells (tools/presented_exterior.py): its block
                              of grid cells and its interior cell's number; the search starts from that cell
    D|T REF O X Y|MAP|LX LY LZ|YAW|CELL
                              a marker: its kind, reference, 1 when it stands in an exterior cell (one the ring search
                              may pick), its original x y; where the player lands: MAP "global" with the original
                              coordinates of the feet (the marker's place, LIFT above it: the floor at or below is
                              found), a room map with the arrival in the map's own units, or "-" when this image does
                              not hold the place (nothing happens); the facing as the engine's yaw; the cell's name
    ROOMS N                   then N lines of exactly 3 bytes, one per interior cell number 1..N
                              (tools/cell_numbers.py): the marker the door search from that cell reaches, the
                              Divine one then the Almsivi one, each a letter ("0" the first marker line, "1" the
                              second, ... "9", then "A".."Z", "a".."z") or "-" for none

    python3 tools/intervention_markers.py show --data-files DIR [--masters LIST] [--cell NAME | --at X Y]
        the markers and the destination from an interior cell or an outdoor place (read only)
"""
import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

FILE = 'intervention-markers.txt'
FORMAT = 'AWIM1'
KINDS = (('divinemarker', 'D'), ('templemarker', 'T'))   # the marker objects, in the room lines' order
EFFECTS = {62: 'divinemarker', 63: 'templemarker'}       # Divine Intervention, Almsivi Intervention
CELL_UNITS = 8192
LIFT = 32                     # tp_places_lut.LIFT: original units above the marker, the floor at or below is found
GLOBAL = 'global'             # world_doors.GLOBAL_PLACE
NOT_HELD = '-'                # world_doors.NOT_HERE
NONE = '-'                    # a room line's letter for no marker
LETTERS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'   # at most 62 markers
LINE_BYTES = 199              # the engine reads lines of 200
ROOM_BYTES = 3                # two letters and the line end


def grid(value):
    """The exterior grid cell of a coordinate (OpenMW positionToExteriorCellLocation: floor, 8192 units)."""
    return math.floor(value / CELL_UNITS)


def ring(dx, dy):
    """(ring size, place along the ring) of a marker DX, DY grid cells from the search's cell (worldimp.cpp
    3256-3297): the ring's size is twice the larger distance; the place counts along its edge from the south-west
    corner: the south edge eastward, the east edge northward, the north edge westward, the west edge southward."""
    size = max(abs(dx), abs(dy)) * 2
    column, row = size // 2 + dx, size // 2 + dy
    if row == 0:
        return size, column
    if column == size:
        return size, size + row
    if row == size:
        return size, size * 3 - column
    return size, size * 4 - row


def closest_outdoors(markers, x, y):
    """The marker the ring search picks from the original exterior place X, Y among MARKERS (those of exterior cells,
    in the store's order), or None (getClosestMarkerFromExteriorPosition): the first in the place's own cell at once,
    else the smallest ring, then the earliest place along it, the first met on a tie."""
    px, py = grid(x), grid(y)
    best = None
    for m in markers:
        key = ring(grid(m['position'][0]) - px, grid(m['position'][1]) - py)
        if key[0] == 0:
            return m
        if best is None or key < best[0]:
            best = (key, m)
    return best[1] if best else None


def name_order(name):
    """The order of interior cells in one step of the door search: OpenMW's ciLess (components/misc/strings/
    algorithm.hpp: A-Z lowered, the bytes compared as signed chars)."""
    raw = name.encode('cp1252', errors='replace').lower()
    return tuple(c - 256 if c > 127 else c for c in raw)


def read_markers(raw):
    """Every Divine and Temple marker reference of the master RAW: [{'kind', 'object', 'reference', 'cell', 'interior',
    'grid', 'position', 'rotation_radians'}], the exterior ones first by their cell's grid place, then the interior
    ones by cell name, each cell's in reference order (the store's order: one marker of a kind per exterior cell is
    all OpenMW's search finds there, getExteriorPtrs; the masters have no second)."""
    from mwad.audit import cell_data
    from mwad.esm import is_deleted, records, subrecords
    letters = dict(KINDS)
    out = []
    for tag, flags, payload in records(raw):
        if tag != 'CELL':
            continue
        subs = list(subrecords(payload))
        if is_deleted(flags, subs, header_only=True):
            continue
        cell = cell_data(subs)
        interior = bool(cell['flags'] & 1)
        seen = set()
        for ref in sorted(cell['refs'], key=lambda r: r['number']):
            obj = ref.get('id', '').casefold()
            if obj not in letters or ref.get('deleted') or 'position' not in ref:
                continue
            if not interior and obj in seen:
                continue
            seen.add(obj)
            out.append({'kind': letters[obj], 'object': obj, 'reference': ref['number'], 'cell': cell['name'],
                        'interior': interior, 'grid': [cell['x'], cell['y']],
                        'position': [float(v) for v in ref['position']],
                        'rotation_radians': [float(v) for v in ref.get('rotation_radians', [0.0, 0.0, 0.0])]})
    return sorted(out, key=lambda m: (m['interior'], tuple(m['grid']) if not m['interior'] else (0, 0),
                                      name_order(m['cell']) if m['interior'] else (), m['reference']))


def door_graph(raw):
    """{folded cell name: {'name', 'doors': [door, ...]}} of every interior cell of the master RAW with its teleport
    doors (mwad.interior.original_doors: a door with a destination) in the master's own order, as the game's cell
    holds them (a cell without doors is a dead end of the search). The order decides only which of a cell's doors
    leading outdoors is taken; in the three masters no cell has two that lead to different markers (checked
    2026-12-15)."""
    from mwad.audit import cell_data
    from mwad.esm import is_deleted, records, subrecords
    from mwad.interior import original_doors
    cells = {}
    for tag, flags, payload in records(raw):
        if tag != 'CELL':
            continue
        subs = list(subrecords(payload))
        if is_deleted(flags, subs, header_only=True):
            continue
        cell = cell_data(subs)
        if cell['flags'] & 1:
            cells[cell['name'].casefold()] = {'name': cell['name'], 'doors': []}
    for door in original_doors(raw):
        if door['source_interior'] and door['source_cell'].casefold() in cells:
            cells[door['source_cell'].casefold()]['doors'].append(door)
    return cells


def search_from_room(start, obj, cells, inside):
    """The door search from interior cell START for marker OBJECT (worldimp.cpp 3183-3229): ('marker', marker) when a
    cell on the way holds one (INSIDE: {folded cell name: {object: first marker}}), ('outdoors', [x, y, z]) the
    destination of the first door that leads outdoors, None when neither is reached."""
    checked, upcoming = set(), {start.casefold()}
    while upcoming:
        current, upcoming = upcoming, set()
        for key in sorted(current, key=lambda k: name_order(cells[k]['name'] if k in cells else k)):
            cell = cells.get(key)
            if cell is None:
                continue
            checked.add(key)
            marker = inside.get(key, {}).get(obj)
            if marker is not None:
                return 'marker', marker
            for door in cell['doors']:
                if not door['destination_interior']:
                    return 'outdoors', list(door['destination']['position'])
                there = door['destination_cell'].casefold()
                if there not in checked and there not in current:
                    upcoming.add(there)
    return None


def inside_markers(markers):
    """{folded interior cell name: {object: its first marker}} (CellStore::searchConst finds one)."""
    inside = {}
    for m in markers:
        if m['interior']:
            inside.setdefault(m['cell'].casefold(), {}).setdefault(m['object'], m)
    return inside


def destination(obj, markers, cells, cell=None, at=None, inside=None):
    """The marker the effect for OBJECT takes the player to: from interior cell CELL (the door search) or from the
    exterior place AT (x, y). None when none is found. INSIDE: inside_markers(MARKERS), made when not given."""
    outdoors = [m for m in markers if m['object'] == obj and not m['interior']]
    if cell is None:
        return closest_outdoors(outdoors, at[0], at[1])
    found = search_from_room(cell, obj, cells, inside if inside is not None else inside_markers(markers))
    if found is None:
        return None
    if found[0] == 'marker':
        return found[1]
    return closest_outdoors(outdoors, found[1][0], found[1][1])


def room_letters(markers, cells, numbers):
    """{room number: two letters} for every interior cell number of NUMBERS ({folded cell name: number}, tools/
    cell_numbers.py room_numbers): the Divine marker and the Temple marker its door search reaches, by their index in
    MARKERS (LETTERS), "-" for none or a cell the master does not hold."""
    if len(markers) > len(LETTERS):
        raise ValueError('%d intervention markers: the table names at most %d' % (len(markers), len(LETTERS)))
    index = {id(m): i for i, m in enumerate(markers)}
    inside = inside_markers(markers)
    out = {}
    for key, number in numbers.items():
        letters = ''
        for obj, _kind in KINDS:
            found = destination(obj, markers, cells, cell=key, inside=inside) if key in cells else None
            letters += LETTERS[index[id(found)]] if found is not None else NONE
        out[number] = letters
    return out


def landing(marker, rooms, places, holds, offsets):
    """(map, [x, y, z], yaw) where the player lands at MARKER in this image: an exterior marker or one in a district the
    image presents (places, tools/presented_exterior.py) at the original coordinates of its feet, LIFT above it, when a
    frame of the image holds them (HOLDS(point)); one in a room the image holds (ROOMS: {folded cell: map}) at its
    arrival in the map's own units (mwscript.rooms.arrival, OFFSETS the recentred rooms); else NOT_HELD. The facing is
    the marker's (ActionTeleport takes its rotation), as the engine's yaw."""
    from town_interiors import arrival_yaw
    yaw = arrival_yaw(marker['rotation_radians'][2])
    position = list(marker['position'])
    if marker['interior']:
        import presented_exterior
        moved = presented_exterior.present_position(places or {}, marker['cell'], position)
        if moved is None:
            key = marker['cell'].casefold()
            if not rooms.get(key):
                return NOT_HELD, [0.0, 0.0, 0.0], yaw
            from mwscript.rooms import arrival
            ax, ay, az, room_yaw = arrival(position, math.degrees(marker['rotation_radians'][2]), offsets.get(key))
            return rooms[key], [ax, ay, az], room_yaw
        position = list(moved[1])
    point = [position[0], position[1], position[2] + LIFT]
    if holds is not None and holds(point):
        return GLOBAL, point, yaw
    return NOT_HELD, [0.0, 0.0, 0.0], yaw


def number(value):
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def marker_line(marker, where):
    target, point, yaw = where
    line = '%s %d %d %s %s|%s|%s|%s|%s' % (
        marker['kind'], marker['reference'], 0 if marker['interior'] else 1, number(marker['position'][0]),
        number(marker['position'][1]), target, ' '.join(number(v) for v in point), number(yaw % 360.0), marker['cell'])
    if len(line.encode('cp1252')) > LINE_BYTES or '\n' in line:
        raise ValueError('intervention marker %d: its line does not fit the engine' % marker['reference'])
    return line


def text(markers, landings, presented, letters, rooms):
    """The table's bytes: the header, the presented districts' lines (PRESENTED: [(block, size, number)]), one line per
    marker (LANDINGS in MARKERS' order), then ROOMS lines of room letters (LETTERS {number: two letters}; a number
    with no entry is "--")."""
    lines = [FORMAT]
    for block, size, room in presented:
        lines.append('P %d %d %d %d %d' % (block[0], block[1], size[0], size[1], room))
    lines += [marker_line(m, w) for m, w in zip(markers, landings)]
    lines.append('ROOMS %d' % rooms)
    head = '\n'.join(lines) + '\n'
    body = ''.join((letters.get(n) or NONE + NONE) + '\n' for n in range(1, rooms + 1))
    if any(len(letters.get(n) or '--') != 2 for n in range(1, rooms + 1)):
        raise ValueError('a room line must hold exactly two letters')
    return (head + body).encode('cp1252')


def parse(raw):
    """The table back: {'presented': [...], 'markers': [...], 'rooms': [two letters, ...]} (a check of text)."""
    body = raw.decode('cp1252')
    lines = body.split('\n')
    if lines[0] != FORMAT:
        raise ValueError('%s: the first line must be %s' % (FILE, FORMAT))
    out = {'presented': [], 'markers': [], 'rooms': []}
    at = 1
    while not lines[at].startswith('ROOMS '):
        line = lines[at]
        if line.startswith('P '):
            out['presented'].append([int(v) for v in line.split()[1:]])
        else:
            head, target, point, yaw, cell = line.split('|')
            kind, ref, outdoors, x, y = head.split()
            out['markers'].append({'kind': kind, 'reference': int(ref), 'outdoors': int(outdoors),
                                   'at': [float(x), float(y)], 'map': target,
                                   'point': [float(v) for v in point.split()], 'yaw': float(yaw), 'cell': cell})
        at += 1
    count = int(lines[at].split()[1])
    start = len('\n'.join(lines[:at + 1]).encode('cp1252')) + 1
    block = raw[start:]
    if len(block) != count * ROOM_BYTES:
        raise ValueError('%s: %d room lines expected, %d bytes found' % (FILE, count, len(block)))
    out['rooms'] = [block[i:i + 2].decode('ascii') for i in range(0, len(block), ROOM_BYTES)]
    return out


def image_step(id1, out, master_raw, data_files, rooms, places, holds, offsets):
    """Write id1/intervention-markers.txt for the image and OUT/intervention-markers.json (its receipt): the markers of
    the build's merged master MASTER_RAW (the original's cells, the districts still interior, as OpenMW searches
    them), each landing as this image holds it, the districts the image presents (PLACES), and the door search's
    marker for every interior cell number of the Data Files (cell_numbers.load_table, the numbers the room maps carry).
    Returns the receipt."""
    import json
    from cell_numbers import load_table, room_numbers
    markers = read_markers(master_raw)
    cells = door_graph(master_raw)
    table, _hashes = load_table(data_files)
    numbers = room_numbers(table)
    letters = room_letters(markers, cells, numbers)
    landings = [landing(m, rooms, places, holds, offsets) for m in markers]
    presented = []
    for key, place in sorted((places or {}).items()):
        if key in numbers:
            presented.append((place['block'], place['size'], numbers[key]))
    raw = text(markers, landings, presented, letters, len(table))
    Path(id1, FILE).write_bytes(raw)
    reached = {}
    for value in letters.values():
        for (obj, _kind), letter in zip(KINDS, value):
            if letter != NONE:
                cell = markers[LETTERS.index(letter)]['cell']
                reached.setdefault(obj, {}).setdefault(cell, 0)
                reached[obj][cell] += 1
    receipt = {'format': FORMAT, 'markers': [
        {'kind': m['kind'], 'reference': m['reference'], 'cell': m['cell'], 'interior': m['interior'],
         'position': m['position'], 'map': w[0], 'point': w[1], 'yaw': w[2]} for m, w in zip(markers, landings)],
        'presented': [{'block': b, 'size': s, 'number': n} for b, s, n in presented],
        'rooms': len(table), 'rooms_reaching': reached,
        'rooms_reaching_none': {obj: sum(1 for v in letters.values() if v[i] == NONE)
                                for i, (obj, _k) in enumerate(KINDS)}}
    Path(out, 'intervention-markers.json').write_text(json.dumps(receipt, indent=1, sort_keys=True) + '\n',
                                                      encoding='utf-8', newline='\n')
    held = sum(1 for w in landings if w[0] != NOT_HELD)
    print('Divine and Almsivi Intervention: %d markers (%d where this image can land), %d districts presented, %d '
          'interior cells searched (intervention-markers.txt)' % (len(markers), held, len(presented), len(table)),
          flush=True)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    show = sub.add_parser('show', help='the markers and a destination, read only')
    show.add_argument('--data-files', required=True)
    show.add_argument('--masters', default=None, help='a comma list in load order (default AMIWIND_MASTERS)')
    show.add_argument('--cell', default=None, help='an interior cell to search from')
    show.add_argument('--at', nargs=2, type=float, default=None, help='an exterior place X Y (original units)')
    args = parser.parse_args(argv)
    from mwad.masters import master_bytes
    raw = master_bytes(args.data_files, args.masters)
    markers = read_markers(raw)
    for i, m in enumerate(markers):
        print('%s %s %d %s %s %s' % (LETTERS[i], m['kind'], m['reference'], 'interior' if m['interior'] else 'exterior',
                                     m['cell'], ' '.join('%.1f' % v for v in m['position'])))
    if args.cell or args.at:
        cells = door_graph(raw)
        for obj, kind in KINDS:
            found = destination(obj, markers, cells, cell=args.cell, at=args.at)
            print('%s from %s: %s' % (obj, args.cell or ' '.join('%.1f' % v for v in args.at),
                                      '%s (%d)' % (found['cell'], found['reference']) if found else 'none'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
