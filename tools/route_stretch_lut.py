#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The validated stretches table (AWVS1, id1/route-stretches.lut; GOTO-VALIDATED-ROUTE-RECOVERY-77): for every
exterior cell, the stretches of road that a validated walk used there, for the recovery of a stalled waypoint walk
(engine/aga/src/aw_routenet.h, docs/WAYPOINT_PATHS.md "The validated stretches", docs/ROUTE_RECOVERY.md). Read only
after a walk stalls, only the cells round the player: nothing of it is resident.

What is kept, nothing added and nothing guessed (tools/route_samples.py legs): a stretch is one leg of a route (a
point to the next, or to the one before when the walk ran the route reversed) as one VALIDATED walk walked it, the
newest per leg and direction; assisted and uncertain walks are never in it. Its samples are where the player stood
(the trail's global X and Y and its Z: the player's origin, about 76 units above the ground), at least SPACING (64)
apart on the level, sample 0 where the walk left its point (where its check credited it, the leg before's last), the
last where the walk's own check credited the next one (it may be nearer). The first leg of a walk loses the samples
within 64 units of where the session placed the player (setup, not walking).

A ROUTE IS MATCHED BY ITS POINTS, NOT ITS FILE (one rule the build and the engine both cite; docs/ROUTE_RECOVERY.md):
its row holds its stem, the FNV-1a (32 bit) of its CANONICAL POINT TEXT and that text's length in bytes, and its
point count. The canonical point text is each point of the file, in the file's order, as "x y z\\n" (three whole
numbers in decimal, a minus sign when negative, one space between, a line feed after), and nothing else: no title,
place line, comment or note. So an edit of a title or a note keeps the route's walks; a moved, added or removed
point drops them. select() keeps a walk for the route as it is now (the newest revision of the file it walked) when
the two have the same points identity; the reader computes the same identity of the file it loads to match a row.

File (big-endian, the Amiga's order; every number unsigned unless it says i16):
  header 32: "AWVS", u16 version 1, u16 spacing 64, u32 cells, u32 routes, u32 stretches, u32 pieces, u32 samples,
             u32 FNV-1a of the cell rows and the route rows as stored
  cell rows x 16, sorted by cell x then cell y, each cell once: i16 cell x, i16 cell y, u32 the cell's first piece in
             bytes from the file's start, u32 the bytes of its pieces with their samples, u32 FNV-1a of those bytes;
             the cells' blocks follow each other in that order from the end of the route rows to the end of the file
  route rows x 52: name[40] the route file's stem (1 to 39 bytes, NUL-padded; AW_WAYPOINT_NAME), u32 FNV-1a of its
             canonical point text, u32 that text's bytes, u16 its points (at least 2), u16 0
  pieces, cell by cell: head 16: u16 route row, u16 from, u16 to (from + 1, or from - 1 with REVERSE), u16 stretch,
             u16 first (the piece's first sample along the stretch), u16 count (at least 1), u16 total (the
             stretch's samples), u8 flags (REVERSE 0x01, SWIM 0x02), u8 0; then count x 6: i16 x, i16 y from the
             cell's corner (0 to 8191), i16 z
The size is exactly 32 + 16 cells + 52 routes + 16 pieces + 6 samples. A stretch's pieces hold its samples 0 to
total - 1, each once.

read_table() makes the reader's checks (aw_routenet.h AW_VSOpen, AW_VSCellRead) and names a refusal by the reader's
own code (WHY): the whole table for its magic (NOT_A_TABLE), version (OLD, NEWER), counts (COUNTS), size (SIZE), the
rows' hash or a route row it cannot hold (INDEX), the rows' order or a block that does not follow the one before
(ORDER); one cell for its block's hash (CELL_BAD) or a piece that names a route, stretch or point the table does not
hold, a step other than one point, REVERSE against from and to, flags it does not know, samples outside the stretch
or the cell, or a block its pieces do not fill (PIECE_BAD). check_table() adds what only the whole file shows (every
stretch's samples once, the spacing).

THE DIGEST (config/route-stretches-walks.json, DIGEST_FORMAT) is the repository's evidence: the kept legs only, each
its route's name, its two points, whether it swims, the walk it comes from and its samples; and each route's name,
points identity and point count. No route file is needed to build the table, and none ships for it. `digest` makes
it from the walked spans and the saved routes; the image builds the table from it (image_step), one row a line so a
new walk changes the lines of its legs only.

  python3 tools/route_stretch_lut.py digest --spans SPANS --saved DIR --out config/route-stretches-walks.json
          [--report FILE]
  python3 tools/route_stretch_lut.py write --digest DIGEST --out route-stretches.lut [--report FILE]
  python3 tools/route_stretch_lut.py check FILE [--json]
  SPANS: tools/route_spans.py --out ... --samples; DIR: the saved routes the walks used (their index)
Exit 0; 1 the table refused (check), a digest refused or a table with a problem, or nothing to write; 2 an input
that does not read.
"""
import argparse
import hashlib
import json
import math
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import awpoint  # noqa: E402
# route_samples and waypoint_index are imported where the digest is made (select): the table's code key
# (table_key) is the code that builds the table from the digest, nothing of the selection

NAME = 'route-stretches.lut'
MAGIC = b'AWVS'
VERSION = 1
SPACING = 64
CELL_SIDE = 8192
READ_MOST = 12288                   # aw_routenet.h AW_VS_READ_MAX: the cells one recovery reads, their blocks alone
NAME_BYTES = 40                     # aw_route_rules.h AW_WAYPOINT_NAME: a stem of 1 to 39 bytes
HEADER = struct.Struct('>4sHHIIIIII')
CELL = struct.Struct('>hhIII')
ROUTE = struct.Struct('>%dsIIHH' % NAME_BYTES)
PIECE = struct.Struct('>HHHHHHHBB')
SAMPLE = struct.Struct('>hhh')
REVERSE, SWIM = 0x01, 0x02
FLAGS = REVERSE | SWIM
MAX_CELLS, MAX_ROUTES, MAX_STRETCHES, MAX_SAMPLES = 0x4000, 0x4000, 0x10000, 0x100000
WHY = ('OK', 'MISSING', 'SHORT', 'NOT_A_TABLE', 'OLD', 'NEWER', 'COUNTS', 'SIZE', 'INDEX', 'ORDER', 'CELL_BAD',
       'PIECE_BAD', 'READ')
FNV_START = 2166136261
# the digest of the kept legs: the repository's evidence the image builds the table from (config/DIGEST)
DIGEST = 'route-stretches-walks.json'
DIGEST_FORMAT = 'aw-route-stretches-walks-1'
KEY_FORM = 'route stretches table key 1'
DIGEST_ABOUT = ('The legs of the saved routes as validated walks walked them, one walk per leg and direction, the '
                'newest; samples at least 64 apart but the last; the image builds id1/route-stretches.lut from this '
                'file (tools/route_stretch_lut.py). A route is named by its points: fnv1a and bytes are of its '
                'canonical point text, one "x y z" line per point.')
assert (HEADER.size, CELL.size, ROUTE.size, PIECE.size, SAMPLE.size) == (32, 16, 52, 16, 6)


class Refused(ValueError):
    """A table or a cell the reader refuses: WHY its code (one of WHY), the words why."""

    def __init__(self, why, words):
        assert why in WHY, why
        super().__init__('%s: %s' % (why, words))
        self.why, self.words = why, words


def fnv1a(data, h=FNV_START):
    """FNV-1a 32 (aw_routenet.h AW_VSHash), from H."""
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def size_of(cells, routes, pieces, samples):
    return HEADER.size + CELL.size * cells + ROUTE.size * routes + PIECE.size * pieces + SAMPLE.size * samples


def points_text(points):
    """The canonical point text of POINTS ([x, y, z] whole numbers in the file's order): "x y z\\n" each, ASCII."""
    out = []
    for p in points:
        if len(p) != 3 or any(int(v) != v for v in p):
            raise ValueError('%r is no point of three whole numbers' % (p,))
        out.append('%d %d %d\n' % tuple(int(v) for v in p))
    return ''.join(out).encode('ascii')


def points_identity(points):
    """{fnv1a, bytes, points}: a route's identity by its points (module docstring)."""
    text = points_text(points)
    return {'fnv1a': fnv1a(text), 'bytes': len(text), 'points': len(points)}


def saved_revisions(saved):
    """({id: {row, key, points}}, {(bytes, FNV-1a hex): id}, {id: [the ids that replace it]}) of the index of the
    folder SAVED (tools/waypoint_index.py): every row whose file is there, with its file's byte count and FNV-1a (what
    a walk's start line prints) and its points (None when the file does not read). A changed route is saved as a new
    file whose row replaces the old one; nothing is overwritten, so a walked revision is still there."""
    import waypoint_index
    rows, keys, after = {}, {}, {}
    for r in waypoint_index.read(saved):
        if r['replaces']:
            after.setdefault(r['replaces'], []).append(r['id'])
        try:
            raw = (Path(saved) / r['file']).read_bytes()
        except OSError:
            continue
        try:
            pts = [list(x) for x in awpoint.read(raw).points]
        except awpoint.AwpointError:
            pts = None
        key = (len(raw), '%08x' % awpoint.fnv1a(raw))
        rows[r['id']] = {'row': r, 'key': key, 'points': pts}
        keys[key] = r['id']
    return rows, keys, after


def now_of(rid, after):
    """The rows the row RID has become: itself when no row replaces it, else every row at the end of its replacing
    rows (AFTER, saved_revisions), sorted."""
    out, todo, seen = set(), [rid], set()
    while todo:
        x = todo.pop()
        if x in seen:
            continue
        seen.add(x)
        if after.get(x):
            todo += after[x]
        else:
            out.add(x)
    return sorted(out)


# ---------------------------------------------------------------------------------------------------- the stretches
def select(spans_doc, saved):
    """(stretches, routes, left): the legs the table holds, by route_samples.legs, each with its route row's stem;
    the route rows {stem: {id, file, fnv1a, bytes, points}} that a kept leg names; and every walk or leg LEFT out with
    the reason and a kind.

    A walk counts for the routes of SAVED's index as they are now: its walked file is the saved file with the byte
    count and FNV-1a its start line printed (the file it walked, or an earlier revision kept beside the files); it
    counts for each row that file has become (itself, or the newest of the rows that replace it, now_of) whose points
    identity is the walked file's. Kinds: 'name' its stem is no waypoint name of 1 to 39 bytes; 'file' its walked file
    is not among the saved files or does not read; 'revision' the route it walked now has other points; 'points'
    points the file does not have; 'short' too few samples."""
    import route_samples
    revs, keys, after = saved_revisions(saved)
    walks, left = [], []
    for w in (spans_doc or {}).get('walks', []):
        name = w.get('file') or ''
        stem = name[:-len(awpoint.EXT)] if name.endswith(awpoint.EXT) else None
        rid = keys.get((w.get('bytes'), w.get('fnv1a')))
        why = kind = None
        targets = []
        if not stem or not (1 <= len(stem.encode('ascii', 'replace')) < NAME_BYTES) or not awpoint.stem(stem):
            kind, why = 'name', 'its stem %r is not a waypoint name of 1 to %d bytes' % (stem, NAME_BYTES - 1)
        elif rid is None or not revs[rid]['points']:
            kind, why = 'file', 'the walked file %s (%s bytes, fnv1a %s) is not among the saved routes%s' % (
                name, w.get('bytes'), w.get('fnv1a'), '' if rid is None else ' as a file that reads')
        else:
            ident = points_identity(revs[rid]['points'])
            now = now_of(rid, after)
            targets = [t for t in now if t in revs and revs[t]['points'] and
                       points_identity(revs[t]['points']) == ident]
            if not targets:
                kind, why = 'revision', 'the route it walked (%s) is now %s, with other points' % (
                    revs[rid]['row']['file'], ', '.join(revs[t]['row']['file'] for t in now if t in revs) or
                    'no file')
        if why:
            left.append({'route': w.get('route'), 'run': w.get('run'), 'kind': kind, 'why': why})
        for t in targets:
            walks.append(dict(w, route=t, file=revs[t]['row']['file'], revision='current'))
    legs, short = route_samples.legs({'walks': walks}, revisions=None)
    left += short
    keep, routes = [], {}
    for leg in legs:
        r = revs[leg['route']]
        stem = r['row']['file'][:-len(awpoint.EXT)]
        n = len(r['points'])
        if not (1 <= len(stem.encode('ascii')) < NAME_BYTES):
            left.append({'route': leg['route'], 'from': leg['from'], 'to': leg['to'], 'run': leg['run'],
                         'kind': 'name', 'why': 'its stem %r is longer than %d bytes' % (stem, NAME_BYTES - 1)})
            continue
        if not (1 <= leg['from'] <= n and 1 <= leg['to'] <= n):
            left.append({'route': leg['route'], 'from': leg['from'], 'to': leg['to'], 'run': leg['run'],
                         'kind': 'points', 'why': 'points %d to %d: its file has %d' % (leg['from'], leg['to'], n)})
            continue
        routes[stem] = dict(points_identity(r['points']), id=leg['route'], file=r['row']['file'])
        keep.append(dict(leg, stem=stem))
    return keep, routes, left


def pieces_of(samples):
    """[(cell, first, count)]: the runs of SAMPLES inside one cell (floor division of whole numbers)."""
    out = []
    for k, p in enumerate(samples):
        c = (p[0] // CELL_SIDE, p[1] // CELL_SIDE)
        if out and out[-1][0] == c:
            out[-1][2] += 1
        else:
            out.append([c, k, 1])
    return [tuple(x) for x in out]


def build(stretches, routes, spacing=SPACING):
    """The table's bytes for STRETCHES (each {stem, from, to, reverse, swim, samples}) and ROUTES {stem: {bytes,
    fnv1a, points}}: (data, report)."""
    names = sorted(routes)
    row_of = {s: k for k, s in enumerate(names)}
    order = sorted(stretches, key=lambda s: (row_of[s['stem']], min(s['from'], s['to']), bool(s['reverse'])))
    if not order:
        raise ValueError('no stretch to write')
    cells = {}
    for n, st in enumerate(order):
        if abs(st['to'] - st['from']) != 1 or bool(st['reverse']) != (st['to'] < st['from']):
            raise ValueError('%s %d-%d: a stretch is one leg, REVERSE when it runs back' % (st['stem'], st['from'],
                                                                                          st['to']))
        total = len(st['samples'])
        if not 1 <= total <= 0xFFFF:
            raise ValueError('%s %d-%d: %d samples' % (st['stem'], st['from'], st['to'], total))
        flags = (REVERSE if st['reverse'] else 0) | (SWIM if st.get('swim') else 0)
        for c, first, count in pieces_of(st['samples']):
            cells.setdefault(c, []).append((row_of[st['stem']], st['from'], st['to'], n, first, count, total, flags,
                                            st['samples'][first:first + count]))
    for (cx, cy) in cells:
        if not (-32768 <= cx <= 32767 and -32768 <= cy <= 32767):
            raise ValueError('cell %d,%d does not fit an i16' % (cx, cy))
    blocks, rows = [], []
    npieces = nsamples = 0
    at = size_of(len(cells), len(names), 0, 0)
    for c in sorted(cells):
        parts = []
        for route, a, b, n, first, count, total, flags, pts in sorted(cells[c], key=lambda r: (r[3], r[4])):
            parts.append(PIECE.pack(route, a, b, n, first, count, total, flags, 0))
            for x, y, z in pts:
                if not -32768 <= z <= 32767:
                    raise ValueError('a sample of %s at %d %d %d: z does not fit an i16' % (names[route], x, y, z))
                parts.append(SAMPLE.pack(x - c[0] * CELL_SIDE, y - c[1] * CELL_SIDE, z))
            npieces += 1
            nsamples += count
        block = b''.join(parts)
        rows.append(CELL.pack(c[0], c[1], at, len(block), fnv1a(block)))
        blocks.append(block)
        at += len(block)
    for s in names:
        raw = s.encode('ascii')
        r = routes[s]
        if not (1 <= len(raw) < NAME_BYTES) or r['points'] > 0xFFFF:
            raise ValueError('route %s does not fit its row' % s)
        rows.append(ROUTE.pack(raw, r['fnv1a'], r['bytes'], r['points'], 0))
    index = b''.join(rows)
    counts = (len(cells), len(names), len(order), npieces, nsamples)
    if counts[0] > MAX_CELLS or counts[1] > MAX_ROUTES or counts[2] > MAX_STRETCHES or counts[4] > MAX_SAMPLES:
        raise ValueError('the table is more than the reader takes: %d cells, %d routes, %d stretches, %d samples' % (
            counts[0], counts[1], counts[2], counts[4]))
    data = HEADER.pack(MAGIC, VERSION, spacing, *counts, fnv1a(index)) + index + b''.join(blocks)
    assert len(data) == size_of(counts[0], counts[1], counts[3], counts[4])
    per = sorted(((len(b), c) for c, b in zip(sorted(cells), blocks)), reverse=True)
    return data, {'bytes': len(data), 'cells': counts[0], 'routes': counts[1], 'stretches': counts[2],
                  'pieces': counts[3], 'samples': counts[4], 'header_and_rows': len(index) + HEADER.size,
                  'busiest_cell': {'cell': list(per[0][1]), 'bytes': per[0][0]},
                  'middle_cell_bytes': per[len(per) // 2][0]}


# ---------------------------------------------------------------------------------------------------- the reader
def read_header(data):
    """The header's fields of DATA (the whole file): {cells, routes, stretches, pieces, samples, spacing, index_hash,
    cells_at, routes_at, pieces_at, size}; Refused for the header's own refusals (SHORT .. SIZE)."""
    if len(data) < HEADER.size:
        raise Refused('SHORT', '%d bytes: shorter than the header' % len(data))
    magic, version, spacing, nc, nr, ns, npc, nsm, h = HEADER.unpack_from(data)
    if magic != MAGIC:
        raise Refused('NOT_A_TABLE', 'it starts %r, not %r' % (magic, MAGIC))
    if version < VERSION:
        raise Refused('OLD', 'version %d, this reads %d' % (version, VERSION))
    if version > VERSION:
        raise Refused('NEWER', 'version %d, this reads %d' % (version, VERSION))
    if not (1 <= nc <= MAX_CELLS and 1 <= nr <= MAX_ROUTES and 1 <= ns <= MAX_STRETCHES and nsm <= MAX_SAMPLES and
            nc <= npc <= nsm and ns <= npc and spacing > 0):
        raise Refused('COUNTS', '%d cells, %d routes, %d stretches, %d pieces, %d samples, spacing %d' % (
            nc, nr, ns, npc, nsm, spacing))
    want = size_of(nc, nr, npc, nsm)
    if len(data) != want:
        raise Refused('SIZE', '%d bytes, the counts make %d' % (len(data), want))
    cells_at = HEADER.size
    routes_at = cells_at + nc * CELL.size
    pieces_at = routes_at + nr * ROUTE.size
    return {'cells': nc, 'routes': nr, 'stretches': ns, 'pieces': npc, 'samples': nsm, 'spacing': spacing,
            'index_hash': h, 'cells_at': cells_at, 'routes_at': routes_at, 'pieces_at': pieces_at, 'size': len(data)}


def read_index(data, t):
    """(cell rows, route rows) of DATA with header T: the rows' hash, the routes' rows and the cells' order and
    blocks checked (INDEX, ORDER)."""
    index = data[t['cells_at']:t['pieces_at']]
    if fnv1a(index) != t['index_hash']:
        raise Refused('INDEX', 'the rows hash to %08x, the header says %08x' % (fnv1a(index), t['index_hash']))
    cells, routes = [], []
    for k in range(t['routes']):
        raw, h, n, points, zero = ROUTE.unpack_from(data, t['routes_at'] + k * ROUTE.size)
        stem = raw.split(b'\0')[0]
        if not 1 <= len(stem) < NAME_BYTES or raw[len(stem):].strip(b'\0') or zero or points < 2:
            raise Refused('INDEX', 'route row %d: %r, %d points, is no row (a name of 1 to %d bytes, NUL-padded; at '
                          'least 2 points)' % (k, raw.rstrip(b'\0'), points, NAME_BYTES - 1))
        routes.append({'name': stem.decode('ascii', 'replace'), 'fnv1a': h, 'bytes': n, 'points': points})
    end = t['pieces_at']
    for k in range(t['cells']):
        cx, cy, at, n, h = CELL.unpack_from(data, t['cells_at'] + k * CELL.size)
        if cells and (cx, cy) <= (cells[-1]['cx'], cells[-1]['cy']):
            raise Refused('ORDER', 'cell row %d (%d,%d) after %d,%d' % (k, cx, cy, cells[-1]['cx'], cells[-1]['cy']))
        if at != end or n < PIECE.size + SAMPLE.size:
            raise Refused('ORDER', 'cell %d,%d: its block at %d of %d bytes does not follow the one before (at %d)' % (
                cx, cy, at, n, end))
        cells.append({'cx': cx, 'cy': cy, 'at': at, 'bytes': n, 'hash': h})
        end = at + n
    if end != t['size']:
        raise Refused('ORDER', 'the last cell ends at %d, the file at %d' % (end, t['size']))
    return cells, routes


def read_cell(data, t, routes, c):
    """The pieces of cell row C, each {route, from, to, stretch, first, count, total, flags, samples: [[x, y, z]]
    global}: its block's hash (CELL_BAD) and every piece (PIECE_BAD) checked."""
    block = data[c['at']:c['at'] + c['bytes']]
    if fnv1a(block) != c['hash']:
        raise Refused('CELL_BAD', 'cell %d,%d: its block hashes to %08x, its row says %08x' % (
            c['cx'], c['cy'], fnv1a(block), c['hash']))
    out, at = [], 0
    while at < len(block):
        if at + PIECE.size > len(block):
            raise Refused('PIECE_BAD', 'cell %d,%d: a piece head past its block' % (c['cx'], c['cy']))
        route, a, b, n, first, count, total, flags, zero = PIECE.unpack_from(block, at)
        where = 'cell %d,%d piece at %d' % (c['cx'], c['cy'], c['at'] + at)
        if route >= t['routes'] or n >= t['stretches']:
            raise Refused('PIECE_BAD', '%s: route %d, stretch %d (the table holds %d, %d)' % (
                where, route, n, t['routes'], t['stretches']))
        points = routes[route]['points']
        if not (1 <= a <= points and 1 <= b <= points):
            raise Refused('PIECE_BAD', '%s: points %d to %d, its route has %d' % (where, a, b, points))
        if flags & ~FLAGS or zero:
            raise Refused('PIECE_BAD', '%s: flags %#x (it knows %#x)' % (where, flags, FLAGS))
        if b - a not in (1, -1) or (b == a - 1) != bool(flags & REVERSE):
            raise Refused('PIECE_BAD', '%s: %d to %d with REVERSE %s' % (where, a, b, 'on' if flags & REVERSE else
                                                                          'off'))
        if count < 1 or total < 1 or first + count > total:
            raise Refused('PIECE_BAD', '%s: samples %d to %d of %d' % (where, first, first + count - 1, total))
        at += PIECE.size
        if at + count * SAMPLE.size > len(block):
            raise Refused('PIECE_BAD', '%s: its %d samples run past its block' % (where, count))
        pts = []
        for i in range(count):
            x, y, z = SAMPLE.unpack_from(block, at + i * SAMPLE.size)
            if not (0 <= x < CELL_SIDE and 0 <= y < CELL_SIDE):
                raise Refused('PIECE_BAD', '%s: sample %d at %d %d is outside the cell' % (where, first + i, x, y))
            pts.append([c['cx'] * CELL_SIDE + x, c['cy'] * CELL_SIDE + y, z])
        at += count * SAMPLE.size
        out.append({'route': route, 'from': a, 'to': b, 'stretch': n, 'first': first, 'count': count, 'total': total,
                    'flags': flags, 'samples': pts})
    return out


def read_table(data):
    """{header, cells: [{cx, cy, at, bytes, hash, pieces | why}], routes}: the reader's view of DATA; Refused for a
    table refused whole; a refused cell keeps its reason ('why', 'words') and no pieces."""
    t = read_header(data)
    cells, routes = read_index(data, t)
    for c in cells:
        try:
            c['pieces'] = read_cell(data, t, routes, c)
        except Refused as r:
            c['why'], c['words'] = r.why, r.words
    return {'header': t, 'cells': cells, 'routes': routes}


def check_table(data):
    """Problems only the whole file shows, [words]: a cell refused, a stretch's samples not each once or its pieces
    disagreeing, two samples of a stretch nearer than the spacing (but the last), an unused route row."""
    tab = read_table(data)
    t = tab['header']
    problems = ['cell %d,%d: %s: %s' % (c['cx'], c['cy'], c['why'], c['words']) for c in tab['cells'] if 'why' in c]
    got = {}
    for c in tab['cells']:
        for p in c.get('pieces', ()):
            s = got.setdefault(p['stretch'], {'head': (p['route'], p['from'], p['to'], p['total'], p['flags'] &
                                                       REVERSE), 'at': {}})
            if s['head'] != (p['route'], p['from'], p['to'], p['total'], p['flags'] & REVERSE):
                problems.append('stretch %d: its pieces disagree on its route, points or samples' % p['stretch'])
            for i, q in enumerate(p['samples']):
                if p['first'] + i in s['at']:
                    problems.append('stretch %d: sample %d twice' % (p['stretch'], p['first'] + i))
                s['at'][p['first'] + i] = q
    if len(got) != t['stretches']:
        problems.append('%d stretches hold samples, the header says %d' % (len(got), t['stretches']))
    used = set()
    for n, s in sorted(got.items()):
        used.add(s['head'][0])
        if sorted(s['at']) != list(range(s['head'][3])):
            problems.append('stretch %d: samples %s, not 0 to %d' % (n, sorted(s['at'])[:6], s['head'][3] - 1))
            continue
        pts = [s['at'][i] for i in range(s['head'][3])]
        for i in range(1, len(pts) - 1):
            if math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) < t['spacing']:
                problems.append('stretch %d: samples %d and %d nearer than %d' % (n, i - 1, i, t['spacing']))
                break
    for k in range(t['routes']):
        if k not in used:
            problems.append('route row %d (%s) names no stretch' % (k, tab['routes'][k]['name']))
    return problems


# ---------------------------------------------------------------------------------------------------- the digest
def digest_of(stretches, routes):
    """The digest of the kept legs (DIGEST_FORMAT): what the table is built from at image time, the evidence in the
    repository. ROUTES {stem: {fnv1a, bytes, points}}; STRETCHES as select() gives them."""
    names = sorted(routes)
    return {'format': DIGEST_FORMAT, 'spacing': SPACING, 'about': DIGEST_ABOUT,
            'routes': [{'name': s, 'fnv1a': '%08x' % routes[s]['fnv1a'], 'bytes': routes[s]['bytes'],
                        'points': routes[s]['points']} for s in names],
            'legs': [{'route': st['stem'], 'from': st['from'], 'to': st['to'], 'swim': bool(st.get('swim')),
                      'walk': st.get('run') or '', 'samples': [[int(v) for v in p] for p in st['samples']]}
                     for st in sorted(stretches, key=lambda s: (s['stem'], min(s['from'], s['to']),
                                                                s['to'] < s['from']))]}


def digest_text(doc):
    """DOC as the digest file's bytes: JSON, one route or leg a line, in DOC's order (the same doc, the same bytes)."""
    def one(x):
        return json.dumps(x, separators=(',', ':'), sort_keys=False)
    head = ['{', ' "format": %s,' % json.dumps(doc['format']), ' "spacing": %d,' % doc['spacing'],
            ' "about": %s,' % json.dumps(doc.get('about', '')), ' "routes": [']
    rows = [',\n'.join('  ' + one(r) for r in doc['routes']), ' ],', ' "legs": [',
            ',\n'.join('  ' + one(g) for g in doc['legs']), ' ]', '}']
    return ('\n'.join(head + rows) + '\n').encode('ascii')


def read_digest(raw):
    """(stretches, routes) of the digest bytes RAW, every row checked: ValueError naming the first that is wrong."""
    try:
        doc = json.loads(raw.decode('ascii'))
    except (UnicodeDecodeError, ValueError) as error:
        raise ValueError('the digest is no JSON in ASCII: %s' % error)
    if not isinstance(doc, dict) or doc.get('format') != DIGEST_FORMAT:
        raise ValueError('the digest is no %s file' % DIGEST_FORMAT)
    if doc.get('spacing') != SPACING:
        raise ValueError('the digest is spaced %r, the table %d' % (doc.get('spacing'), SPACING))

    def whole(v, lo, hi):
        return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    routes = {}
    for k, r in enumerate(doc.get('routes') or []):
        name = r.get('name') if isinstance(r, dict) else None
        if not (isinstance(name, str) and name.isascii() and 1 <= len(name) < NAME_BYTES and awpoint.stem(name)):
            raise ValueError('route %d: %r is no waypoint name of 1 to %d bytes' % (k, name, NAME_BYTES - 1))
        if name in routes:
            raise ValueError('route %s twice' % name)
        h = r.get('fnv1a')
        if not (isinstance(h, str) and len(h) == 8 and all(c in '0123456789abcdef' for c in h)) or \
                not whole(r.get('bytes'), 1, 0xFFFFFFFF) or not whole(r.get('points'), 2, 0xFFFF) or \
                set(r) != {'name', 'fnv1a', 'bytes', 'points'}:
            raise ValueError('route %s: its row is not name, fnv1a (8 hex digits), bytes and points (2 or more)' % name)
        routes[name] = {'fnv1a': int(h, 16), 'bytes': r['bytes'], 'points': r['points']}
    if not routes:
        raise ValueError('the digest holds no route')
    stretches, seen = [], set()
    for k, g in enumerate(doc.get('legs') or []):
        if not isinstance(g, dict) or set(g) != {'route', 'from', 'to', 'swim', 'walk', 'samples'}:
            raise ValueError('leg %d: not route, from, to, swim, walk and samples' % k)
        r = routes.get(g['route'])
        where = 'leg %d (%s %s to %s)' % (k, g['route'], g['from'], g['to'])
        if r is None:
            raise ValueError('%s: no route row of that name' % where)
        if not (whole(g['from'], 1, r['points']) and whole(g['to'], 1, r['points'])) or abs(g['to'] - g['from']) != 1:
            raise ValueError('%s: a leg is a point to the next or the one before, of its route\'s %d' % (
                where, r['points']))
        if (g['route'], g['from'], g['to']) in seen:
            raise ValueError('%s: twice' % where)
        seen.add((g['route'], g['from'], g['to']))
        if not isinstance(g['swim'], bool) or not isinstance(g['walk'], str):
            raise ValueError('%s: swim is true or false, walk a name' % where)
        pts = g['samples']
        if not isinstance(pts, list) or len(pts) < 2 or not all(
                isinstance(p, list) and len(p) == 3 and all(whole(v, -0x80000000, 0x7FFFFFFF) for v in p) for p in pts):
            raise ValueError('%s: its samples are not two or more places of three whole numbers' % where)
        stretches.append({'stem': g['route'], 'from': g['from'], 'to': g['to'], 'reverse': g['to'] < g['from'],
                          'swim': g['swim'], 'run': g['walk'], 'samples': pts})
    unused = sorted(set(routes) - {s['stem'] for s in stretches})
    if unused:
        raise ValueError('route %s: no leg names it' % unused[0])
    return stretches, routes


def table_of_digest(raw):
    """(data, report) of the table built from the digest bytes RAW (read_digest, build); ValueError when the digest
    is refused or the table shows a problem (check_table): the image never ships a table that fails its checks."""
    stretches, routes = read_digest(raw)
    data, report = build(stretches, routes)
    problems = check_table(data)
    if problems:
        raise ValueError('the table from the digest shows %d problems: %s' % (len(problems), '; '.join(problems[:3])))
    return data, dict(report_of(data, report, []), sha256=hashlib.sha256(data).hexdigest(),
                      digest_sha256=hashlib.sha256(raw).hexdigest(), digest_bytes=len(raw))


def table_key(raw, root=ROOT):
    """The table's key, {form, digest_sha256, code, uncertain, key}: what its bytes depend on and nothing else, the
    digest's bytes RAW and the code that builds the table from them (tools/code_key.py, the reach of table_of_digest:
    comments and spacing left out). Never the version or the release kind (basic 19): the reach holds no version
    file, which tests/test_route_stretch_lut.py holds. The same key, the same table."""
    import code_key
    code = code_key.code_key([('tools/route_stretch_lut.py', 'table_of_digest')], root=root)
    value = {'form': KEY_FORM, 'digest_sha256': hashlib.sha256(raw).hexdigest(), 'code': code['digest'],
             'uncertain': code['uncertain']}
    return dict(value, key=hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest())


def image_step(id1, out=None):
    """The image's validated stretches table: id1/NAME from the repository's digest (config/DIGEST, table_of_digest),
    the report beside the others in OUT (route-stretches-table.json). A digest that is missing or refused, or a table
    that fails its checks, stops the build. One core, under a second; nothing of it is resident (read only after a
    waypoint walk stalls)."""
    t0 = time.time()
    # the literal file name: a path built from a variable reads as the whole config/ folder to the stage keys
    # (BUILD-SURVEY-KEY-CONFIG-35)
    raw = (ROOT / 'config' / 'route-stretches-walks.json').read_bytes()
    data, report = table_of_digest(raw)
    (Path(id1) / NAME).write_bytes(data)
    report = dict(report, key=table_key(raw), seconds=round(time.time() - t0, 2))
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'route-stretches-table.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                              encoding='utf-8', newline='\n')
    print('Validated stretches table: %s, %d bytes, %d cells, %d routes, %d stretches, %d samples, from the digest '
          'of %d bytes, key %s (the busiest cell %d bytes with its row, the busiest three by three block %d; took '
          '%.1f s, 1 core; 0 bytes resident, read only after a waypoint walk stalls)' % (
              NAME, report['bytes'], report['cells'], report['routes'], report['stretches'], report['samples'],
              report['digest_bytes'], report['key']['key'][:12], report['busiest_cell_with_row'],
              report['busiest_block']['bytes'], report['seconds']), flush=True)
    return report


def cell_sizes(data):
    """{(cx, cy): bytes of its row and block}, from the reader's view."""
    tab = read_table(data)
    return {(c['cx'], c['cy']): CELL.size + c['bytes'] for c in tab['cells']}


def cells_round(player):
    """The nine cells round PLAYER (x, y in the open world's units) in the order a recovery reads them: his own, then by
    his distance to each on the level, a tie by x then y (engine/aga/src/aw_routenet_rules.c AW_VSCellsRound)."""
    px, py = (math.floor(v / CELL_SIDE) for v in player)

    def away(c):
        ex, ey = (max(n * CELL_SIDE - v, v - (n + 1) * CELL_SIDE, 0) for n, v in zip(c, player))
        return (-1.0 if c == (px, py) else math.hypot(ex, ey)), c
    return sorted(((px + dx, py + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)), key=away)


def cells_read(sizes, player, most=READ_MOST):
    """(read, left out, bytes read) of the cells round PLAYER, SIZES {cell: bytes of its block, without its row}: nearest
    first, a cell that no longer fits is skipped and the next ones are still tried (aw_interact.c rv_consult)."""
    read, out, total = [], [], 0
    for c in cells_round(player):
        if c in sizes:
            if total + sizes[c] > most:
                out.append(c)
            else:
                read.append(c)
                total += sizes[c]
    return read, out, total


def report_of(data, report, left):
    """The counts and the sizes the recovery page sets out: the whole, the busiest cell, the busiest three by three
    block (what a stall reads round the player), with what was left out."""
    sizes = cell_sizes(data)
    block = max(((sum(sizes.get((cx + dx, cy + dy), 0) for dx in (-1, 0, 1) for dy in (-1, 0, 1)), (cx, cy))
                 for (cx, cy) in sizes), default=(0, None))
    # what a recovery counts against READ_MOST: the blocks alone, round every cell that has or touches one
    load = {c: b - CELL.size for c, b in sizes.items()}
    rounds = {(cx + dx, cy + dy) for cx, cy in load for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    loads = sorted(((sum(load.get((cx + dx, cy + dy), 0) for dx in (-1, 0, 1) for dy in (-1, 0, 1)), (cx, cy))
                    for cx, cy in rounds), reverse=True)
    order = sorted(sizes.values())
    by_kind = {}
    for x in left:
        by_kind[x.get('kind', '?')] = by_kind.get(x.get('kind', '?'), 0) + 1
    return dict(report, busiest_block={'centre': list(block[1]) if block[1] else None, 'bytes': block[0]},
                busiest_block_read={'centre': list(loads[0][1]) if loads else None, 'bytes': loads[0][0] if loads else 0},
                blocks_over_the_read_limit=[list(c) for b, c in loads if b > READ_MOST],
                busiest_cell_with_row=order[-1] if order else 0, middle_cell_with_row=order[len(order) // 2]
                if order else 0, left_out=len(left), left_out_by_reason=dict(sorted(by_kind.items())),
                left_out_routes=sorted({x.get('route') or '(no route name)' for x in left
                                        if x.get('kind') in ('name', 'file', 'revision')}))


# ---------------------------------------------------------------------------------------------------- the commands
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('digest', help='the digest of the kept legs from the walked spans and the saved routes')
    d.add_argument('--spans', required=True)
    d.add_argument('--saved', required=True)
    d.add_argument('--out', required=True, help='the digest to write (config/%s)' % DIGEST)
    d.add_argument('--report')
    w = sub.add_parser('write', help='the table from a digest')
    w.add_argument('--digest', required=True)
    w.add_argument('--out', required=True)
    w.add_argument('--report')
    c = sub.add_parser('check', help="the reader's view of a table")
    c.add_argument('file')
    c.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd in ('digest', 'write'):
        left = []
        try:
            if a.cmd == 'digest':
                doc = json.loads(Path(a.spans).read_text(encoding='utf-8'))
                stretches, routes, left = select(doc, a.saved)
                raw = digest_text(digest_of(stretches, routes))
            else:
                raw = Path(a.digest).read_bytes()
            data, full = table_of_digest(raw)
        except (OSError, ValueError) as error:
            print('route_stretch_lut: %s' % error, file=sys.stderr)
            return 1 if isinstance(error, ValueError) else 2
        Path(a.out).write_bytes(raw if a.cmd == 'digest' else data)
        full = dict(report_of(data, full, left), sha256=full['sha256'], digest_sha256=full['digest_sha256'],
                    digest_bytes=full['digest_bytes'], left=left, problems=[])
        if a.report:
            Path(a.report).write_text(json.dumps(full, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                      newline='\n')
        print('%s%s, %d bytes: %d cells, %d routes, %d stretches, %d pieces, %d samples; the busiest cell %d bytes '
              'with its row, the middle cell %d, the busiest three by three block %d; %d legs left out (%s)' % (
                  'Digest of the kept legs: %s, %d bytes, for the table ' % (a.out, len(raw)) if a.cmd == 'digest'
                  else 'Validated stretches table: ', NAME, full['bytes'], full['cells'], full['routes'],
                  full['stretches'], full['pieces'], full['samples'], full['busiest_cell_with_row'],
                  full['middle_cell_with_row'], full['busiest_block']['bytes'], full['left_out'],
                  ', '.join('%s %d' % kv for kv in full['left_out_by_reason'].items()) or 'none'))
        return 0
    try:
        data = Path(a.file).read_bytes()
    except OSError as error:
        print('route_stretch_lut: MISSING: %s' % error, file=sys.stderr)
        return 2
    try:
        problems = check_table(data)
        tab = read_table(data)
    except Refused as r:
        print('route_stretch_lut: the table is refused: %s' % r)
        return 1
    h = tab['header']
    if a.json:
        print(json.dumps({'header': h, 'problems': problems}, sort_keys=True))
    else:
        print('%s: %d bytes, %d cells, %d routes, %d stretches, %d pieces, %d samples, spacing %d; %d problems' % (
            a.file, h['size'], h['cells'], h['routes'], h['stretches'], h['pieces'], h['samples'], h['spacing'],
            len(problems)))
        for p in problems:
            print('  ' + p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
