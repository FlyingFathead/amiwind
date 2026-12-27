# SPDX-License-Identifier: GPL-3.0-only
"""The validated stretches table (id1/route-stretches.lut, engine/aga/src/aw_routenet.h) written for the tests: an
independent writer of the layout, so the engine's reader is checked against the header's words and not against
itself (GOTO-VALIDATED-ROUTE-RECOVERY-77). The build's own writer is a separate tool; this one makes small tables
and the damaged, older and newer ones the reader must refuse.

A stretch is given as its route, its two points, its flags and its samples in the original's global units; the writer
cuts it into one piece per exterior cell it passes (a new piece each time the walk enters another cell), as the
layout keeps it."""
import struct

MAGIC = b'AWVS'
VERSION = 1
HEADER, CELL, ROUTE, PIECE, SAMPLE = 32, 16, 52, 16, 6
NAME = 40   # aw_route_rules.h AW_WAYPOINT_NAME: 1 to 39 bytes and a NUL
SIDE = 8192
REVERSE, SWIM = 0x01, 0x02


def fnv1a(data, h=2166136261):
    for b in data:
        h ^= b
        h = (h * 16777619) & 0xffffffff
    return h


def cell_of(v):
    return int(v // SIDE)


def table(routes, stretches, spacing=64, version=VERSION, magic=MAGIC):
    """ROUTES: [(stem, fnv, bytes, points)]. STRETCHES: [(route, from, to, flags, [(x, y, z), ...])] in global units,
    flags per stretch (SWIM per piece: (flags, swim_cells) where swim_cells is a set of cells). Returns the bytes."""
    pieces = {}   # cell -> [piece bytes]
    for number, st in enumerate(stretches):
        route, frm, to, flags, samples = st[:5]
        swim_cells = st[5] if len(st) > 5 else set()
        runs, at = [], 0
        while at < len(samples):
            cx, cy = cell_of(samples[at][0]), cell_of(samples[at][1])
            end = at
            while end < len(samples) and (cell_of(samples[end][0]), cell_of(samples[end][1])) == (cx, cy):
                end += 1
            runs.append(((cx, cy), at, end))
            at = end
        for (cx, cy), first, end in runs:
            f = flags | (SWIM if (cx, cy) in swim_cells else 0)
            head = struct.pack('>HHHHHHHBB', route, frm, to, number, first, end - first, len(samples), f, 0)
            body = b''.join(struct.pack('>hhh', int(x - cx * SIDE), int(y - cy * SIDE), int(z))
                            for x, y, z in samples[first:end])
            pieces.setdefault((cx, cy), []).append(head + body)
    cells = sorted(pieces)
    route_rows = b''.join(struct.pack('>%dsIIHH' % NAME, stem.encode('ascii'), fnv, size, points, 0)
                          for stem, fnv, size, points in routes)
    blocks = [b''.join(pieces[c]) for c in cells]
    at = HEADER + CELL * len(cells) + ROUTE * len(routes)
    cell_rows = b''
    for c, block in zip(cells, blocks):
        cell_rows += struct.pack('>hhIII', c[0], c[1], at, len(block), fnv1a(block))
        at += len(block)
    n_pieces = sum(len(pieces[c]) for c in cells)
    n_samples = sum(len(st[4]) for st in stretches)
    header = struct.pack('>4sHHIIIIII', magic, version, spacing, len(cells), len(routes), len(stretches), n_pieces,
                         n_samples, fnv1a(cell_rows + route_rows))
    return header + cell_rows + route_rows + b''.join(blocks)


def point_lines(points):
    """A route's canonical point lines, which its row's hash and bytes count (aw_routenet.h, the route rows): each
    point's three whole numbers "x y z\\n" in the file's order, nothing else."""
    return ''.join('%d %d %d\n' % tuple(p) for p in points).encode('ascii')


def route_row(stem, points):
    text = point_lines(points)
    return stem, fnv1a(text), len(text), len(points)


# The fixture every test reads: two routes, three cells, two stretches (one over a cell border, one reversed and
# swum in its cell). The engine's test (tests/aga_routenet_test.c) holds the same numbers. The stems are 22 and 20
# bytes, as most of the library's are (a 20-byte name field held none of them).
ROUTE_POINTS = [
    ('seyda_neen_to_pelagi_2', [(-11264, -70950, 340), (-2210, -64410, 512), (-100, -57400, 974), (-10, -57200, 1004),
                                (3071, 0, -7)]),
    ('caldera_to_gnaar_mok', [(-10050, 17330, 2130), (300, -57000, -96), (100, -57000, -76)]),
]
ROUTES = [route_row(stem, points) for stem, points in ROUTE_POINTS]
STRETCHES = [
    (0, 2, 3, 0, [(-100, -57400, 1050), (-36, -57390, 1060), (-20, -57300, 1070), (-10, -57200, 1080)]),
    (1, 3, 2, REVERSE, [(100, -57000, 0), (200, -57000, -10), (300, -57000, -20)], {(0, -7)}),
]


def good():
    return table(ROUTES, STRETCHES)


# The recovery's Consult (tests/aga_routenet_test.c consult_checks): stretches laid out for the cases of the recovery's
# test plan that the host can run; the C test holds the same places. Stretch numbers are the list's order.
def _line(x0, y0, z, dx, dy, n, last=None):
    out = [(x0 + dx * k, y0 + dy * k, z) for k in range(n)]
    return out + ([last] if last else [])


CONSULT_STRETCHES = [
    # 0 A: beside the player, it leads to the point owed (its last sample 100 from it)
    (0, 3, 4, 0, _line(20100, 28000, 1000, 0, 64, 7, (20100, 28400, 1000))),
    # 1 B: nearer, but 400 above him: another floor (walked reversed, 2 to 1)
    (1, 2, 1, REVERSE, _line(20020, 28010, 1400, 0, 64, 7)),
    # 2 C: nearest, on his floor, but it leads away from the point owed (a dead end for this walk)
    (1, 2, 3, 0, _line(19950, 28000, 1000, 0, -64, 7)),
    # 3 F: alone, 700 from its player: found only on the third rung
    (0, 1, 2, 0, _line(42000, 42000, 0, 0, 64, 10, (42000, 42600, 0))),
] + [
    # 4 to 13: ten side by side; 4 and 5 the same (a tie), 6 to 13 farther and farther from the point owed
    (1, 2, 3, 0, _line(66000 + 10 * i, 66000, 0, 0, 64, 5, (66000 + 10 * i, 66300, 0))) for i in (0, 0, 1, 2, 3, 4, 5, 6,
                                                                                                   7, 8)
] + [
    # 14 L: 300 samples, more than one follow walks
    (0, 2, 3, 0, _line(90200, 90200, 0, 64, 0, 300)),
    # 15 G: over the border of cells 2 and 3 (x 24576): two samples in one, three in the other
    (1, 2, 3, 0, _line(24500, 26000, 1000, 64, 0, 4, (24700, 26000, 1000))),
    # 16 N: its start the nearest to him, but round about to the point owed
    (0, 1, 2, 0, _line(110010, 110000, 0, 64, 0, 5) + _line(110266, 110064, 0, 0, 64, 10)),
    # 17 M: a little farther, straight to it: the cheaper
    (0, 1, 2, 0, _line(110100, 110000, 0, 0, 64, 10, (110100, 110600, 0))),
]


def consult():
    return table(ROUTES, CONSULT_STRETCHES)


def at_of_cell(data, k):
    """the byte offset of cell row K's block, from the table's own rows"""
    return struct.unpack_from('>I', data, HEADER + CELL * k + 4)[0]


def rehash(data):
    """the header's rows hash and every cell row's block hash written again over DATA (so a change of a piece is
    judged by the piece check, not by the hash)"""
    data = bytearray(data)
    cells, routes = struct.unpack_from('>II', data, 8)
    for k in range(cells):
        at, size = struct.unpack_from('>II', data, HEADER + CELL * k + 4)
        struct.pack_into('>I', data, HEADER + CELL * k + 12, fnv1a(data[at:at + size]))
    rows = data[HEADER:HEADER + CELL * cells + ROUTE * routes]
    struct.pack_into('>I', data, 28, fnv1a(rows))
    return bytes(data)


def variants():
    """name -> (bytes or None for no file, the verdict AW_VSOpen gives, the cell rows refused on reading)"""
    g = good()
    out = {'good': (g, 'OK', set()), 'missing': (None, 'MISSING', set()), 'consult': (consult(), 'OK', set())}
    out['short'] = (g[:16], 'SHORT', set())
    out['not_a_table'] = (b'AWPG' + g[4:], 'NOT_A_TABLE', set())
    out['old'] = (g[:4] + struct.pack('>H', 0) + g[6:], 'OLD', set())
    out['newer'] = (g[:4] + struct.pack('>H', 2) + g[6:], 'NEWER', set())
    out['counts'] = (g[:6] + struct.pack('>H', 0) + g[8:], 'COUNTS', set())
    out['size'] = (g + b'\0', 'SIZE', set())
    route0 = HEADER + CELL * 3
    out['index'] = (g[:route0] + b'X' + g[route0 + 1:], 'INDEX', set())
    # a route row that is not one, the rows' hash written again: the row check refuses it, not the hash
    out['name_unended'] = (rehash(g[:route0] + b'n' * NAME + g[route0 + NAME:]), 'INDEX', set())
    out['name_empty'] = (rehash(g[:route0] + b'\0' * NAME + g[route0 + NAME:]), 'INDEX', set())
    out['name_unpadded'] = (rehash(g[:route0 + 30] + b'z' + g[route0 + 31:]), 'INDEX', set())
    out['route_points'] = (rehash(g[:route0 + NAME + 8] + struct.pack('>H', 1) + g[route0 + NAME + 10:]), 'INDEX',
                           set())
    longest = [('w' * (NAME - 1), 1, 2, 5)] + ROUTES[1:]
    out['name_longest'] = (table(longest, STRETCHES), 'OK', set())
    # two cell rows swapped, the hashes written again: the order is what is wrong
    d = bytearray(g)
    a, b = d[HEADER:HEADER + CELL], d[HEADER + CELL:HEADER + 2 * CELL]
    d[HEADER:HEADER + CELL], d[HEADER + CELL:HEADER + 2 * CELL] = b, a
    out['order'] = (rehash(d), 'ORDER', set())
    # a sample's byte changed in the second cell row's block: that cell only
    d = bytearray(g)
    d[at_of_cell(g, 1) + PIECE + 5] ^= 0x01
    out['cell_hash'] = (bytes(d), 'OK', {1})

    def piece(field_at, fmt, value, cell=1):
        d = bytearray(g)
        struct.pack_into(fmt, d, at_of_cell(g, cell) + field_at, value)
        return rehash(d)
    out['piece_route'] = (piece(0, '>H', 7), 'OK', {1})
    out['piece_step'] = (piece(4, '>H', 5), 'OK', {1})
    out['piece_flag'] = (piece(14, '>B', 0x80), 'OK', {1})
    out['piece_reverse'] = (piece(14, '>B', REVERSE), 'OK', {1})
    out['piece_x'] = (piece(PIECE, '>h', SIDE), 'OK', {1})
    out['piece_count'] = (piece(10, '>H', 9), 'OK', {1})
    out['piece_stretch'] = (piece(6, '>H', 2), 'OK', {1})
    out['piece_pad'] = (piece(15, '>B', 1), 'OK', {1})
    # one step the way its flag says, but past its route's points: 4 to 3 of a route of 3
    d = bytearray(g)
    struct.pack_into('>HH', d, at_of_cell(g, 2) + 2, 4, 3)
    out['piece_past_route'] = (rehash(d), 'OK', {2})
    # no cell, route or stretch: an empty table is no table (its counts), whatever its size says
    out['counts_empty'] = (table([], []), 'COUNTS', set())
    return out


def crossed(folder):
    """tests/route_stretches_crossed.txt's tables written into FOLDER: good.lut and each table that writer's reader
    refuses, each checked by its SHA-256; refusals.txt (name, scope, code, the cell as X,Y or -) and view.txt (that
    reader's view of good.lut) beside them, and the waypoint files good.lut's routes were made from (ROUTEFILE, checked
    the same way). Returns the names."""
    import hashlib
    from pathlib import Path
    folder = Path(folder)
    good, view, refusals, names, current, routefile = bytearray(), [], [], [], None, None
    rows = (Path(__file__).with_name('route_stretches_crossed.txt')).read_text(encoding='ascii').splitlines()

    def done(entry):
        if entry is None:
            return
        name, length, digest, data = entry
        data = bytes(data[:length])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('%s: not the table its line names' % name)
        (folder / name).write_bytes(data)
        names.append(name)
    for row in rows:
        word, _, rest = row.partition(' ')
        if word == 'TABLE':
            _name, length, digest = rest.split(' ')
            good_line = (int(length), digest)
        elif word == 'HEX':
            good.extend(bytes.fromhex(rest))
        elif word == 'VIEW':
            view.append(rest)
        elif word == 'ROUTEFILE':
            done(routefile)
            name, length, digest = rest.split(' ')
            routefile = (name, int(length), digest, bytearray())
        elif word == 'ROUTEHEX':
            routefile[3].extend(bytes.fromhex(rest))
        elif word == 'VARIANT':
            done(current)
            name, scope, code, length, digest, change = rest.split(' ', 5)
            cell = change.split(' ')[1] if scope == 'cell' else '-'
            refusals.append('%s %s %s %s' % (name, scope, code, cell))
            current = (name, int(length), digest, bytearray(good))
        elif word == 'EDIT':
            at, data = rest.split(' ')
            buf, at, data = current[3], int(at), bytes.fromhex(data)
            if len(buf) < at + len(data):
                buf.extend(b'\0' * (at + len(data) - len(buf)))
            buf[at:at + len(data)] = data
    done(current)
    done(routefile)
    done(('good.lut', good_line[0], good_line[1], good))
    (folder / 'refusals.txt').write_text('\n'.join(refusals) + '\n', encoding='ascii')
    (folder / 'view.txt').write_text('\n'.join(view) + '\n', encoding='ascii')
    return names
