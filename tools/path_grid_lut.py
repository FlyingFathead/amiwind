#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The path grid table (AWPG1, id1/path-grids.lut): every cell's path grid (the original's PGRD records: its points
and its one-way links) for the player's computed route, `dbg goto ... path` and `dbg interact ... path`
(engine/aga/src/aw_pathfind.h, aw_interact.c; DBG-PATHFIND-73). Read only while such a run plans its route: nothing
of it is resident.

What is kept, nothing added and nothing guessed:
- an exterior cell's grid, its points in the original's units from the cell's corner (as the record holds them), so
  the engine places them with the same conversion as every other global point (cell x 8192 + x);
- a room's grid only for a room the image holds (ROOMS {cell casefolded: map}), its points in the room map's units
  (tools/world_doors.py local_point with the room's recentring, as the doors and the travel arrivals are placed);
- the links as stored (one-way; OpenMW apps/openmw/mwmechanics/pathgrid.cpp reads them the same way: the reverse
  links are in the record already). A link to a point that does not exist is left out, counted.
The engine joins two neighbouring exterior cells' grids where their points meet at the border (aw_pathfind_rules.c
AW_RouteSeams); that is the engine's rule, not stored here.

File (big-endian): header 24 bytes: "AWPG", u16 version 1, u16 0, u32 grids, u32 points, u32 links, u32 0. Grid
rows x 32: map[16] (a room's map name, NUL-padded; empty for an exterior cell), i16 cell x, i16 cell y (0 0 for a
room), u32 first point, u32 first link, u16 points, u16 links; sorted by map name, then cell (the exterior cells
first). Points x 8: i16 x, y, z, u8 links, u8 0. Links x 2: u16 the point it goes to, in its own grid; every point's
links in point order.

  python3 tools/path_grid_lut.py --data-files DIR --out path-grids.lut [--report report.json]
  (no rooms on the command line: the exterior cells' grids only)
"""
import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
from mwad.audit import records, string, subrecords  # noqa: E402  (the package, before tools/mwad.py)

NAME = 'path-grids.lut'
MAGIC = b'AWPG'
VERSION = 1
HEADER = 24
ROW = 32
POINT = 8
LINK = 2
MAP_BYTES = 16
MAX_POINTS = 65535          # a grid's points and links are u16 in a row
I16 = (-32768, 32767)


def parse_grid(fields):
    """One PGRD record: (name, (grid x, grid y), points [(x, y, z)], links per point [[to]], links dropped)."""
    name = ''; grid = (0, 0); points = []; counts = []; raw = []
    for tag, data in fields:
        if tag == 'NAME':
            name = string(data)
        elif tag == 'DATA' and len(data) >= 8:
            grid = struct.unpack('<ii', data[:8])
        elif tag == 'PGRP':
            for i in range(0, len(data) - len(data) % 16, 16):
                x, y, z, _auto, n, _pad = struct.unpack_from('<iiiBBH', data, i)
                points.append((x, y, z)); counts.append(n)
        elif tag == 'PGRC':
            raw = list(struct.unpack('<%dI' % (len(data) // 4), data[:len(data) // 4 * 4]))
    links = []; at = 0; dropped = 0
    for n in counts:
        own = [j for j in raw[at:at + n] if 0 <= j < len(points)]
        dropped += len(raw[at:at + n]) - len(own)
        links.append(own)
        at += n
    return name, tuple(grid), points, links, dropped


def grids_of(raw):
    """{('i', cell casefolded) | ('e', x, y): grid} of the master RAW (a later record of the same key replaces the
    earlier, as the game reads them); an interior's grid is told by its name being an interior cell's (as
    tools/ambient_lut.py parse_master)."""
    interiors = set(); pending = []
    for tag, flags, payload in records(raw):
        if flags & 0x20:
            continue
        if tag == 'CELL':
            # the cell's own NAME and DATA (flags, x, y) come first; its references are not read
            name = None
            for sub, data in subrecords(payload):
                if sub == 'NAME' and name is None:
                    name = string(data)
                elif sub == 'DATA' and name is not None:
                    if len(data) >= 4 and struct.unpack_from('<I', data)[0] & 1:
                        interiors.add(name.strip().casefold())
                    break
        elif tag == 'PGRD':
            pending.append(parse_grid(list(subrecords(payload))))
    out = {}
    for name, grid, points, links, dropped in pending:
        key = ('i', name.strip().casefold()) if grid == (0, 0) and name.strip().casefold() in interiors \
            else ('e',) + grid
        out[key] = {'name': name.strip(), 'points': points, 'links': links, 'dropped': dropped}
    return out


def row_key(row):
    """The rows' order (the engine's binary search, aw_pathfind_rules.c row_order): the map name's bytes, then the
    cell."""
    return (row['map'].encode('ascii'), row['cx'], row['cy'])


def build(raw, rooms=None, offsets=None):
    """(AWPG1 bytes, report) of the master RAW: every exterior cell's grid, and every room's of ROOMS {cell
    casefolded: map} in the room's units (OFFSETS {cell casefolded: [x, y, z]}: its recentring, original units)."""
    from world_doors import local_point
    rooms = rooms or {}
    if offsets is None:
        # the rooms' recentring as every other placement in them has it (tools/tp_places_lut.py id_table)
        from town_interiors import room_offsets
        offsets = room_offsets() if rooms else {}
    t0 = time.time()
    rows = []; left_out = []; dropped = 0; not_held = 0; bad_points = []
    for key, g in sorted(grids_of(raw).items(), key=lambda kv: tuple(str(v) for v in kv[0])):
        dropped += g['dropped']
        if not g['points']:
            continue
        if key[0] == 'i':
            m = rooms.get(key[1])
            if not m:
                not_held += 1
                continue
            if len(m) >= MAP_BYTES or not all(c.islower() or c.isdigit() or c == '_' for c in m):
                left_out.append('%s (map name %s)' % (g['name'], m))
                continue
            points = [tuple(int(round(v)) for v in local_point(p, 'room', offsets.get(key[1]))) for p in g['points']]
            row = {'map': m, 'cx': 0, 'cy': 0, 'place': g['name']}
        else:
            if not (I16[0] <= key[1] <= I16[1] and I16[0] <= key[2] <= I16[1]):
                left_out.append('cell %d,%d (outside the table)' % key[1:])
                continue
            points = list(g['points'])
            row = {'map': '', 'cx': key[1], 'cy': key[2], 'place': '%d,%d' % key[1:]}
        # a point the record holds far outside any place (the base game has a few at -2147483648) is left out with
        # its links, named in the report; the rest of the grid stays
        keep = [i for i, p in enumerate(points) if all(I16[0] <= v <= I16[1] for v in p)]
        if len(keep) < len(points):
            bad_points.append('%s: %d of %d points' % (row['place'], len(points) - len(keep), len(points)))
        number = {old: new for new, old in enumerate(keep)}
        links = [[number[j] for j in g['links'][i] if j in number] for i in keep]
        dropped += sum(len(g['links'][i]) for i in keep) - sum(len(l) for l in links)
        points = [points[i] for i in keep]
        if not points:
            continue
        if len(points) > MAX_POINTS or sum(len(l) for l in links) > MAX_POINTS or any(len(l) > 255 for l in links):
            left_out.append('%s (too large for a row)' % row['place'])
            continue
        row['points'] = points; row['links'] = links
        rows.append(row)
    rows.sort(key=row_key)
    seen = set()
    for r in rows:
        # two rows of one exterior cell could not be told apart by the engine's search
        if not r['map'] and (r['cx'], r['cy']) in seen:
            raise ValueError('Path grid table: cell %d,%d has two grids' % (r['cx'], r['cy']))
        seen.add((r['cx'], r['cy']) if not r['map'] else None)
    grid_rows = bytearray(); point_rows = bytearray(); link_rows = bytearray()
    npoints = nlinks = 0
    for r in rows:
        own = sum(len(l) for l in r['links'])
        grid_rows += r['map'].encode('ascii').ljust(MAP_BYTES, b'\0')
        grid_rows += struct.pack('>hhIIHH', r['cx'], r['cy'], npoints, nlinks, len(r['points']), own)
        for p, l in zip(r['points'], r['links']):
            point_rows += struct.pack('>hhhBB', p[0], p[1], p[2], len(l), 0)
            link_rows += b''.join(struct.pack('>H', j) for j in l)
        npoints += len(r['points']); nlinks += own
    out = MAGIC + struct.pack('>HHIIII', VERSION, 0, len(rows), npoints, nlinks, 0) + bytes(grid_rows) + \
        bytes(point_rows) + bytes(link_rows)
    report = {'format': 'AWPG%d' % VERSION, 'bytes': len(out), 'sha256': hashlib.sha256(out).hexdigest(),
              'grids': len(rows), 'exterior_grids': sum(1 for r in rows if not r['map']),
              'room_grids': sum(1 for r in rows if r['map']), 'points': npoints, 'links': nlinks,
              'links_dropped': dropped, 'room_grids_not_held': not_held, 'left_out': sorted(left_out),
              'points_out_of_range': sorted(bad_points), 'seconds': round(time.time() - t0, 2)}
    return bytes(out), report


def read_table(data):
    """[{'map', 'cx', 'cy', 'points': [(x, y, z)], 'links': [[to]]}] of an AWPG1 table (tests, checks)."""
    if data[:4] != MAGIC:
        raise ValueError('not AWPG')
    version, _z, grids, npoints, nlinks, _r = struct.unpack_from('>HHIIII', data, 4)
    if version != VERSION or len(data) != HEADER + grids * ROW + npoints * POINT + nlinks * LINK:
        raise ValueError('AWPG size mismatch')
    rows = []
    pat = HEADER + grids * ROW; lat = pat + npoints * POINT
    for k in range(grids):
        at = HEADER + k * ROW
        m = data[at:at + MAP_BYTES].split(b'\0')[0].decode('ascii')
        cx, cy, fp, fl, np_, nl = struct.unpack_from('>hhIIHH', data, at + MAP_BYTES)
        points = []; links = []; used = fl
        for i in range(np_):
            x, y, z, n, _ = struct.unpack_from('>hhhBB', data, pat + (fp + i) * POINT)
            points.append((x, y, z))
            links.append([struct.unpack_from('>H', data, lat + (used + j) * LINK)[0] for j in range(n)])
            used += n
        if used != fl + nl:
            raise ValueError('AWPG row %d: its points name %d links, it holds %d' % (k, used - fl, nl))
        rows.append({'map': m, 'cx': cx, 'cy': cy, 'points': points, 'links': links})
    return rows


def image_step(id1, rooms, master, offsets=None, out=None):
    """The image's path grid table: id1/path-grids.lut from MASTER (bytes) with the rooms ROOMS {cell casefolded:
    map} this image holds; the report beside the others in OUT (path-grids-table.json). One pass over the master, one
    core: it takes seconds."""
    t0 = time.time()
    data, report = build(master, rooms, offsets)
    (Path(id1) / NAME).write_bytes(data)
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'path-grids-table.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                           encoding='utf-8', newline='\n')
    print('Path grid table: %s, %d grids (%d exterior cells, %d rooms), %d points, %d links, %d bytes on disk '
          '(%d room grids of rooms this image does not hold, %d left out; took %.1f s, 1 core; 0 bytes resident, '
          'read only while dbg goto or dbg interact plans a path route)' % (
              NAME, report['grids'], report['exterior_grids'], report['room_grids'], report['points'],
              report['links'], report['bytes'], report['room_grids_not_held'], len(report['left_out']),
              time.time() - t0), flush=True)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True, help='the AWPG1 file to write')
    p.add_argument('--report', type=Path)
    a = p.parse_args(argv)
    from mwad.masters import master_path
    data, report = build(master_path(a.data_files).read_bytes())
    a.out.write_bytes(data)
    if a.report:
        a.report.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print('Path grid table: %d bytes, %d grids, %d points, %d links, %.2f s' % (
        len(data), report['grids'], report['points'], report['links'], report['seconds']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
