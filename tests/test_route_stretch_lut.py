# SPDX-License-Identifier: GPL-3.0-only
"""The validated stretches table (tools/route_stretch_lut.py, AWVS1, GOTO-VALIDATED-ROUTE-RECOVERY-77): a round trip
that checks every field and every hash against an FNV-1a of its own; the selection (validated walks only, one walk
per leg and direction, the newest, the placement left out, samples 64 apart but the credit's, names of up to 39 bytes,
legs the saved routes cannot hold left out with the reason); and every refusal of the reader (docs/WAYPOINT_PATHS.md
"The validated stretches"), each made by changing one thing of a good table and putting its hashes right again, so
that the refusal is the one named. Synthetic routes and walks only. VARIANTS is the list the engine's own test reads
the same bytes from."""
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_samples  # noqa: E402
import route_stretch_lut as L  # noqa: E402
import waypoint_index  # noqa: E402


def fnv(data):
    """FNV-1a 32, written apart from the tool's."""
    h = 0x811C9DC5
    for b in bytes(data):
        h ^= b
        h = (h * 0x01000193) % (1 << 32)
    return h


def route_file(folder, stem, points, title=None, index=True):
    text = 'AWPOINT 1\nTITLE %s\nEXTERIOR\n# a note\n%s' % (title or stem, ''.join('%d %d %d\n' % p for p in points))
    (Path(folder) / (stem + '.awpoint')).write_text(text, encoding='ascii', newline='\n')
    if index:
        waypoint_index.add(folder, stem + '.awpoint', stem)
    return (Path(folder) / (stem + '.awpoint')).read_bytes()


def canonical(points):
    """The canonical point text, written apart from the tool's."""
    return ''.join('%d %d %d\n' % tuple(p) for p in points).encode('ascii')


def walk(rid, stem, points, grade='validated', z=76, started='2026-12-26 12:00', step=50, reverse=False,
         surface='GROUND', raw=None):
    """A spans file's walk of route RID (its file STEM, the walked file's bytes RAW) through POINTS in order, sampled
    every STEP units; REVERSE: the route walked from its last point to its first."""
    n = len(points)
    nums = list(range(n, 0, -1)) if reverse else list(range(1, n + 1))
    pts = [points[k - 1] for k in nums]
    spans = []
    for k in range(n - 1):
        a, b = pts[k], pts[k + 1]
        m = max(1, int(route_samples.level(a, b) // step))
        path = [[round(a[0] + (b[0] - a[0]) * i / m), round(a[1] + (b[1] - a[1]) * i / m), z] for i in range(m + 1)]
        spans.append({'from': nums[k], 'to': nums[k + 1], 'direction': 'reverse' if reverse else 'forward',
                      'grade': grade, 'where': 'Exterior', 'path': path, 'mode': ['running'], 'surface': surface})
    return {'route': rid, 'file': stem + '.awpoint', 'revision': 'current', 'run': 'runs/%s/%s' % (rid, started),
            'started': started, 'range': [nums[0], nums[-1]], 'spans': spans,
            'bytes': None if raw is None else len(raw), 'fnv1a': None if raw is None else '%08x' % fnv(raw)}


ONE = [(7000, 1000, 0), (8000, 1000, 0), (9000, 1000, 0), (10000, 1000, 0)]          # across the border of 0,0 and 1,0
TWO = [(-3000, -500, 0), (-3000, -1500, 0), (-3000, -2500, 0)]                       # cell -1,-1, walked reversed
STEM_TWO = 'seyda_neen_to_pelagi_2'                                                  # 22 bytes: more than 19


def fixture(folder):
    """(data, stretches, routes, files) of the synthetic table: r001 forward across a cell border, r002 reversed
    and swimming in a negative cell, and an assisted walk that is left out."""
    files = {'road_one': route_file(folder, 'road_one', ONE), STEM_TWO: route_file(folder, STEM_TWO, TWO)}
    doc = {'walks': [walk('r001', 'road_one', ONE, raw=files['road_one']),
                     walk('r002', STEM_TWO, TWO, reverse=True, surface='SWIMMING', raw=files[STEM_TWO]),
                     walk('r001', 'road_one', ONE, grade='assisted', started='2026-12-26 13:00',
                          raw=files['road_one'])]}
    stretches, routes, left = L.select(doc, folder)
    data, _ = L.build(stretches, routes)
    return data, stretches, routes, files


# ---------------------------------------------------------------------------------------------------- the changes
def rehash(data):
    """DATA with every cell row's hash made from its block as stored and the header's hash from the rows."""
    d = bytearray(data)
    nc, nr = struct.unpack_from('>II', d, 8)
    for k in range(nc):
        at, n = struct.unpack_from('>II', d, 32 + 16 * k + 4)
        if at + n <= len(d):
            struct.pack_into('>I', d, 32 + 16 * k + 12, fnv(d[at:at + n]))
    struct.pack_into('>I', d, 28, fnv(d[32:32 + 16 * nc + 52 * nr]))
    return bytes(d)


def first_piece(data, cell=0):
    """The file offset of the first piece of cell row CELL."""
    return struct.unpack_from('>I', data, 32 + 16 * cell + 4)[0]


def patched(data, at, fmt, value, again=True):
    d = bytearray(data)
    struct.pack_into(fmt, d, at, value)
    return rehash(bytes(d)) if again else bytes(d)


def swapped_cells(data):
    d = bytearray(data)
    a, b = bytes(d[32:48]), bytes(d[48:64])
    d[32:48], d[48:64] = b, a
    return rehash(bytes(d))


def variants(data):
    """[(name, bytes, 'table' or 'cell', the reader's code)]: one change of the good table DATA each."""
    t = L.read_header(data)
    p = first_piece(data)
    s = p + 16                                        # the first sample of the first piece
    return [
        ('short', data[:10], 'table', 'SHORT'),
        ('magic', b'AWVX' + data[4:], 'table', 'NOT_A_TABLE'),
        ('version_old', patched(data, 4, '>H', 0, False), 'table', 'OLD'),
        ('version_newer', patched(data, 4, '>H', 2, False), 'table', 'NEWER'),
        ('counts_no_cell', patched(data, 8, '>I', 0, False), 'table', 'COUNTS'),
        ('counts_stretches_over', patched(data, 16, '>I', L.MAX_STRETCHES + 1, False), 'table', 'COUNTS'),
        ('size_one_more', data + b'\0', 'table', 'SIZE'),
        ('size_samples', patched(data, 24, '>I', t['samples'] + 1, False), 'table', 'SIZE'),
        ('rows_hash', patched(data, t['routes_at'], '>B', ord('x'), False), 'table', 'INDEX'),
        ('route_name_unpadded', patched(data, t['routes_at'] + 39, '>B', ord('x')), 'table', 'INDEX'),
        ('route_one_point', patched(data, t['routes_at'] + 48, '>H', 1), 'table', 'INDEX'),
        ('rows_order', swapped_cells(data), 'table', 'ORDER'),
        ('block_not_following', patched(data, 32 + 4, '>I', first_piece(data) + 6), 'table', 'ORDER'),
        ('cell_block_hash', patched(data, s, '>h', 1, False), 'cell', 'CELL_BAD'),
        ('piece_route', patched(data, p, '>H', t['routes']), 'cell', 'PIECE_BAD'),
        ('piece_stretch', patched(data, p + 6, '>H', t['stretches']), 'cell', 'PIECE_BAD'),
        ('piece_point', patched(data, p + 4, '>H', 999), 'cell', 'PIECE_BAD'),
        ('piece_two_points', patched(patched(data, p + 2, '>H', 1), p + 4, '>H', 3), 'cell', 'PIECE_BAD'),
        ('piece_past_total', patched(data, p + 12, '>H', 1), 'cell', 'PIECE_BAD'),
        ('piece_flag_unknown', patched(data, p + 14, '>B', 0x04), 'cell', 'PIECE_BAD'),
        ('piece_reverse_against', patched(data, p + 14, '>B', data[p + 14] ^ L.REVERSE), 'cell', 'PIECE_BAD'),
        ('sample_x_8192', patched(data, s, '>h', 8192), 'cell', 'PIECE_BAD'),
        ('sample_y_negative', patched(data, s + 2, '>h', -1), 'cell', 'PIECE_BAD'),
    ]


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data, self.stretches, self.routes, self.files = fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_field_and_every_hash(self):
        d = self.data
        magic, version, spacing, nc, nr, ns, npc, nsm, h = struct.unpack_from('>4sHHIIIIII', d, 0)
        self.assertEqual((magic, version, spacing), (b'AWVS', 1, 64))
        self.assertEqual(nr, 2)
        self.assertEqual(ns, len(self.stretches))
        self.assertEqual(ns, 5)                                              # 3 legs of r001, 2 of r002
        self.assertEqual(len(d), 32 + 16 * nc + 52 * nr + 16 * npc + 6 * nsm)
        self.assertEqual(h, fnv(d[32:32 + 16 * nc + 52 * nr]))
        rows = [struct.unpack_from('>hhIII', d, 32 + 16 * k) for k in range(nc)]
        self.assertEqual([r[:2] for r in rows], sorted(r[:2] for r in rows))
        self.assertEqual(sorted(r[:2] for r in rows), [(-1, -1), (0, 0), (1, 0)])
        at = 32 + 16 * nc + 52 * nr
        for cx, cy, a, n, hh in rows:
            self.assertEqual(a, at)
            self.assertEqual(hh, fnv(d[a:a + n]))
            at += n
        self.assertEqual(at, len(d))
        names = []
        for k in range(nr):
            raw, fh, nb, points, zero = struct.unpack_from('>40sIIHH', d, 32 + 16 * nc + 52 * k)
            stem = raw.rstrip(b'\0').decode('ascii')
            names.append(stem)
            self.assertEqual(raw, stem.encode('ascii').ljust(40, b'\0'))
            pts = {'road_one': ONE, STEM_TWO: TWO}[stem]
            self.assertEqual((fh, nb, zero), (fnv(canonical(pts)), len(canonical(pts)), 0))
            self.assertNotEqual(fh, fnv(self.files[stem]))                  # its points, not its file's bytes
            self.assertEqual(points, len(pts))
        self.assertEqual(names, sorted(names))
        got = {}
        npieces = nsamples = 0
        for cx, cy, a, n, hh in rows:
            o = a
            while o < a + n:
                route, frm, to, st, first, count, total, flags, zero = struct.unpack_from('>HHHHHHHBB', d, o)
                o += 16
                pts = [struct.unpack_from('>hhh', d, o + 6 * i) for i in range(count)]
                o += 6 * count
                npieces += 1
                nsamples += count
                self.assertEqual(zero, 0)
                for x, y, z in pts:
                    self.assertTrue(0 <= x < 8192 and 0 <= y < 8192)
                stem = names[route]
                if stem == STEM_TWO:
                    self.assertEqual((to, flags), (frm - 1, L.REVERSE | L.SWIM))
                else:
                    self.assertEqual((to, flags), (frm + 1, 0))
                g = got.setdefault(st, {'head': (stem, frm, to, total), 'samples': {}})
                self.assertEqual(g['head'], (stem, frm, to, total))
                for i, (x, y, z) in enumerate(pts):
                    g['samples'][first + i] = [cx * 8192 + x, cy * 8192 + y, z]
            self.assertEqual(o, a + n)
        self.assertEqual((npieces, nsamples), (npc, nsm))
        want = {(s['stem'], s['from'], s['to']): s['samples'] for s in self.stretches}
        for st, g in got.items():
            stem, frm, to, total = g['head']
            self.assertEqual([g['samples'][i] for i in range(total)], want[(stem, frm, to)])
        self.assertEqual(L.check_table(d), [])
        tab = L.read_table(d)
        self.assertFalse([c for c in tab['cells'] if 'why' in c])

    def test_a_stretch_across_a_cell_border(self):
        tab = L.read_table(self.data)
        pcs = [(c['cx'], c['cy'], p['first'], p['count'], p['total']) for c in tab['cells'] for p in c['pieces']
               if p['from'] == 2 and tab['routes'][p['route']]['name'] == 'road_one']
        self.assertEqual(len(pcs), 2)                                         # 8000-8192 lies in cell 0,0; then 1,0
        (c0, _, f0, n0, t0), (c1, _, f1, n1, t1) = sorted(pcs)
        self.assertEqual((c0, c1, f0, f1, n0 + n1, t0), (0, 1, 0, n0, t0, t1))

    def test_the_refusals_each_as_named(self):
        for name, bad, scope, why in variants(self.data):
            with self.subTest(name):
                if scope == 'table':
                    with self.assertRaises(L.Refused) as got:
                        L.read_table(bad)
                    self.assertEqual(got.exception.why, why, str(got.exception))
                else:
                    tab = L.read_table(bad)
                    refused = [(c['why'], c['words']) for c in tab['cells'] if 'why' in c]
                    self.assertEqual([w for w, _ in refused], [why], refused)
                    self.assertEqual(len([c for c in tab['cells'] if 'pieces' in c]), len(tab['cells']) - 1)


class Selection(unittest.TestCase):
    def test_validated_only_the_newest_the_placement_and_the_spacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = route_file(tmp, 'road_one', ONE)
            old = walk('r001', 'road_one', ONE, z=70, started='2026-12-26 10:00', raw=raw)
            new = walk('r001', 'road_one', ONE[:3], z=80, started='2026-12-26 12:00', raw=raw)
            new['range'] = [1, 3]
            sts, routes, left = L.select({'walks': [old, new, walk('r001', 'road_one', ONE, grade='assisted',
                                                                    started='2026-12-26 14:00', raw=raw)]}, tmp)
            got = {(s['from'], s['to']): s for s in sts}
            self.assertEqual(sorted(got), [(1, 2), (2, 3), (3, 4)])
            self.assertEqual([got[k]['samples'][0][2] for k in sorted(got)], [80, 80, 70])
            first = got[(1, 2)]['samples']
            self.assertGreater(first[0][0] - ONE[0][0], 64)                  # the placement spot is setup
            self.assertEqual(got[(2, 3)]['samples'][0][:2], [8000, 1000])    # where the walk left point 2
            for s in sts:
                pts = s['samples']
                self.assertEqual(pts[-1][:2], [s['to'] == 4 and 10000 or (9000 if s['to'] == 3 else 8000), 1000])
                gaps = [route_samples.level(a, b) for a, b in zip(pts, pts[1:])]
                self.assertTrue(all(g >= 64 for g in gaps[:-1]), gaps)
            self.assertEqual(left, [])

    def test_left_out_with_the_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = route_file(tmp, 'road_one', ONE[:2])
            long_stem = 'x' * 40
            short = [(5000, 5000, 0), (5040, 5000, 0)]
            sts, routes, left = L.select({'walks': [
                walk('r001', 'road_one', ONE[:3], raw=raw),                  # leg 2-3: its file has 2 points
                walk('r003', long_stem, ONE[:2], started='2026-12-26 11:00', raw=raw),
                walk('r004', 'not_saved', ONE[:2], started='2026-12-26 11:30', raw=b'AWPOINT 1\n'),
                walk('r005', 'road_one', short, started='2026-12-26 09:00', raw=raw)]}, tmp)
            kinds = sorted((x['route'], x['kind']) for x in left)
            self.assertIn(('r001', 'points'), kinds)
            self.assertIn(('r003', 'name'), kinds)
            self.assertIn(('r004', 'file'), kinds)
            self.assertEqual([(s['route'], s['from']) for s in sts], [('r001', 1)])
            self.assertEqual(list(routes), ['road_one'])

    def test_a_walk_that_names_no_route_is_reported(self):
        # a joined or trial road is in no index, so its walk has no route: the report lists it, it does not stop on it
        left = [{'route': None, 'run': 'a', 'kind': 'file', 'why': 'not among the saved routes'},
                {'route': 'r004', 'run': 'b', 'kind': 'file', 'why': 'not among the saved routes'}]
        data, full = L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())
        report = L.report_of(data, full, left)
        self.assertEqual(report['left_out_routes'], ['(no route name)', 'r004'])
        self.assertEqual((report['left_out'], report['left_out_by_reason']), (2, {'file': 2}))

    def test_a_title_or_note_edit_keeps_the_walks(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = route_file(tmp, 'road_one', ONE)
            route_file(tmp, 'road_one_2', ONE, title='Road One, its place name spelt right', index=False)
            waypoint_index.add(tmp, 'road_one_2.awpoint', 'Road One, its place name spelt right', replaces='r001')
            sts, routes, left = L.select({'walks': [walk('r001', 'road_one', ONE, raw=raw)]}, tmp)
            self.assertEqual(left, [])
            self.assertEqual(list(routes), ['road_one_2'])                   # the route as it is now, not the old
            self.assertEqual((routes['road_one_2']['fnv1a'], routes['road_one_2']['bytes']),
                             (fnv(canonical(ONE)), len(canonical(ONE))))
            self.assertEqual(sorted((s['stem'], s['from']) for s in sts), [('road_one_2', 1), ('road_one_2', 2),
                                                                           ('road_one_2', 3)])

    def test_a_moved_point_drops_the_walks(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = route_file(tmp, 'road_one', ONE)
            moved = ONE[:2] + [(9000, 1010, 0)] + ONE[3:]
            route_file(tmp, 'road_one_2', moved, index=False)
            waypoint_index.add(tmp, 'road_one_2.awpoint', 'road_one', replaces='r001')
            sts, routes, left = L.select({'walks': [walk('r001', 'road_one', ONE, raw=raw)]}, tmp)
            self.assertEqual((sts, routes), ([], {}))
            self.assertEqual([x['kind'] for x in left], ['revision'])
            self.assertIn('road_one_2.awpoint', left[0]['why'])

    def test_the_points_identity(self):
        self.assertEqual(L.points_text([[1, -2, 3], [40000, 0, -7]]), b'1 -2 3\n40000 0 -7\n')
        ident = L.points_identity(ONE)
        self.assertEqual(ident, {'fnv1a': fnv(canonical(ONE)), 'bytes': len(canonical(ONE)), 'points': 4})
        with tempfile.TemporaryDirectory() as tmp:
            a = route_file(tmp, 'road_a', ONE, title='one title')
            b = route_file(tmp, 'road_b', ONE, title='another title, and a longer one')
            self.assertNotEqual(a, b)
            got = {r['row']['file']: L.points_identity(r['points']) for r in L.saved_revisions(tmp)[0].values()}
            self.assertEqual(got['road_a.awpoint'], got['road_b.awpoint'])
        with self.assertRaises(ValueError):
            L.points_text([[1.5, 2, 3]])

    def test_the_points_as_numbers_read(self):
        # the engine prints each point "%ld %ld %ld\n" from the numbers it read: "+7000" is 7000, "0001000" 1000
        with tempfile.TemporaryDirectory() as tmp:
            text = 'AWPOINT 1\nTITLE odd\nEXTERIOR\n+7000 0001000 -0\n8000 +1000 0\n009000 1000 00\n10000 1000 0\n'
            (Path(tmp) / 'road_odd.awpoint').write_text(text, encoding='ascii', newline='\n')
            waypoint_index.add(tmp, 'road_odd.awpoint', 'odd')
            got = [L.points_identity(r['points']) for r in L.saved_revisions(tmp)[0].values()]
        self.assertEqual(got, [{'fnv1a': fnv(canonical(ONE)), 'bytes': len(canonical(ONE)), 'points': 4}])
        self.assertEqual(canonical(ONE), b'7000 1000 0\n8000 1000 0\n9000 1000 0\n10000 1000 0\n')
        # the fixture's second route: three points, 41 bytes
        self.assertEqual(L.points_identity(TWO)['bytes'], 41)

    def test_nothing_to_write(self):
        with self.assertRaises(ValueError):
            L.build([], {})


class Digest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data, self.stretches, self.routes, _ = fixture(self.tmp.name)
        self.raw = L.digest_text(L.digest_of(self.stretches, self.routes))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_same_table_from_the_digest(self):
        data, report = L.table_of_digest(self.raw)
        self.assertEqual(data, self.data)
        self.assertEqual(report['digest_bytes'], len(self.raw))
        self.assertEqual(L.digest_text(json.loads(self.raw)), self.raw)          # the same doc, the same bytes
        lines = self.raw.decode('ascii').split('\n')
        self.assertEqual(sum(1 for x in lines if x.startswith('  {"route"')), len(self.stretches))  # a leg a line
        doc = json.loads(self.raw)
        self.assertEqual([r['name'] for r in doc['routes']], ['road_one', STEM_TWO])
        self.assertEqual(doc['routes'][0], {'name': 'road_one', 'fnv1a': '%08x' % fnv(canonical(ONE)),
                                            'bytes': len(canonical(ONE)), 'points': 4})
        self.assertNotIn('awpoint', self.raw.decode('ascii'))                    # no route file names nor files

    def test_each_wrong_row_refused(self):
        def changed(edit):
            doc = json.loads(self.raw)
            edit(doc)
            return L.digest_text(doc)
        cases = {
            'format': lambda d: d.update(format='aw-route-stretches-walks-0'),
            'spacing': lambda d: d.update(spacing=32),
            'a leg of no route': lambda d: d['legs'][0].update(route='road_two'),
            'two points on': lambda d: d['legs'][0].update(to=d['legs'][0]['from'] + 2),
            'past its points': lambda d: d['legs'][-1].update(**{'from': 3, 'to': 4}),
            'a sample of two numbers': lambda d: d['legs'][0]['samples'][1].pop(),
            'a sample of a fraction': lambda d: d['legs'][0]['samples'].__setitem__(0, [1.5, 2, 3]),
            'one sample': lambda d: d['legs'][0].update(samples=d['legs'][0]['samples'][:1]),
            'a leg twice': lambda d: d['legs'].append(dict(d['legs'][0])),
            'a route of no leg': lambda d: d['routes'].append({'name': 'road_two', 'fnv1a': '00000000', 'bytes': 9,
                                                               'points': 2}),
            'a route name over 39': lambda d: d['routes'][0].update(name='x' * 40),
            'a hash not hex': lambda d: d['routes'][0].update(fnv1a='0x123456'),
            'a field more': lambda d: d['legs'][0].update(note='x'),
        }
        for name, edit in cases.items():
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    L.table_of_digest(changed(edit))
        with self.assertRaises(ValueError):
            L.read_digest(b'{"format": ')


@unittest.skipUnless((ROOT / 'config' / L.DIGEST).is_file(), 'the repository digest')
class RepositoryDigest(unittest.TestCase):
    def test_the_repository_digest_builds_a_table_within_its_bounds(self):
        raw = (ROOT / 'config' / L.DIGEST).read_bytes()
        data, report = L.table_of_digest(raw)
        self.assertEqual(L.digest_text(json.loads(raw)), raw)                    # written by digest_text
        # the bounds of docs/ROUTE_RECOVERY.md: the file under 256 KB (on the disk only, nothing of it stays in memory),
        # a cell under 5 KB, the cells a stall reads round the player (three by three) under 20 KB of Fast RAM
        self.assertLess(report['bytes'], 256 * 1024)
        self.assertGreaterEqual(report['routes'], 151)                           # a rebuild never loses walked roads
        self.assertLess(report['busiest_cell_with_row'], 5 * 1024)
        self.assertLess(report['busiest_block']['bytes'], 20 * 1024)
        # a stalled walk reads READ_MOST of them at most, nearest first; a few places hold more (docs/ROUTE_RECOVERY.md)
        self.assertLess(len(report['blocks_over_the_read_limit']), 8)

    def test_a_recovery_skips_a_cell_that_does_not_fit_and_reads_on(self):
        """Round the busiest places a cell is left out, and it is not always the farthest one."""
        own, near, far = (0, 0), (-1, 0), (1, 1)
        sizes = {own: 6000, near: 7000, far: 200}
        player = (100.0, 4000.0)
        self.assertEqual(L.cells_round(player)[:2], [own, near])
        self.assertEqual(L.cells_read(sizes, player), ([own, far], [near], 6200))
        self.assertEqual(L.cells_read({own: 6000, near: 6288}, player), ([own, near], [], L.READ_MOST))
        self.assertEqual(L.cells_read({own: 6000, near: 6289}, player), ([own], [near], 6000))
        # at the corner of four cells: the three beside his own before the others, a tie by x (AW_VSCellsRound's own test)
        self.assertEqual(L.cells_round((8190.0, 8190.0))[:4], [(0, 0), (0, 1), (1, 0), (1, 1)])
        source = (ROOT / 'engine/aga/src/aw_interact.c').read_text(encoding='utf-8')
        self.assertIn('if(rv->w.read+c.bytes>AW_VS_READ_MAX){over++;continue;}', source)
        header = (ROOT / 'engine/aga/src/aw_routenet.h').read_text(encoding='utf-8')
        self.assertRegex(header, r'(?m)^#define AW_VS_READ_MAX\s+\(?%dL?\b' % L.READ_MOST)
        # the shipped table, round its busiest cell and at a place where a farther cell still fits after one that does not:
        # every cell left out would have gone past the limit with the nearer ones read, and nothing else is left out
        data, _ = L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())
        load = {c: b - L.CELL.size for c, b in L.cell_sizes(data).items()}
        busiest = max(load, key=lambda c: sum(load.get((c[0] + x, c[1] + y), 0) for x in (-1, 0, 1) for y in (-1, 0, 1)))
        for player in (tuple((n + 0.5) * L.CELL_SIDE for n in busiest), (-16256.0, -24448.0)):
            order = L.cells_round(player)
            read, out, total = L.cells_read(load, player)
            self.assertEqual(total, sum(load[c] for c in read))
            self.assertLessEqual(total, L.READ_MOST)
            self.assertEqual(sorted(read + out), sorted(c for c in order if c in load))
            for c in out:
                nearer = sum(load[r] for r in read if order.index(r) < order.index(c))
                self.assertGreater(nearer + load[c], L.READ_MOST)


class Image(unittest.TestCase):
    def test_the_image_step_writes_the_table_and_its_report(self):
        raw = (ROOT / 'config' / L.DIGEST).read_bytes()
        with tempfile.TemporaryDirectory(prefix='route-stretches-') as tmp:
            id1, out = Path(tmp) / 'id1', Path(tmp) / 'out'
            id1.mkdir()
            with contextlib.redirect_stdout(io.StringIO()) as said:
                report = L.image_step(id1, out)
            data = (id1 / L.NAME).read_bytes()
            self.assertEqual(data, L.table_of_digest(raw)[0])
            self.assertEqual(L.check_table(data), [])
            saved = json.loads((out / 'route-stretches-table.json').read_text(encoding='utf-8'))
            self.assertEqual((saved['sha256'], saved['digest_bytes']), (report['sha256'], len(raw)))
            self.assertIn('Validated stretches table: route-stretches.lut, %d bytes' % len(data), said.getvalue())
            self.assertIn('0 bytes resident', said.getvalue())

    def test_the_digest_by_its_literal_name(self):
        # a path built from a variable reads as the whole config/ folder to the stage keys (BUILD-SURVEY-KEY-CONFIG-35)
        import inspect
        self.assertIn("ROOT / 'config' / 'route-stretches-walks.json'", inspect.getsource(L.image_step))
        self.assertEqual(L.DIGEST, 'route-stretches-walks.json')

    def test_the_build_writes_it_beside_the_path_grids(self):
        text = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        grids = text.index('    path_grid_step(id1, rooms, master_raw, room_offsets(), out)\n')
        step = text.index('    route_stretch_step(id1, out)\n')
        self.assertLess(grids, step)
        self.assertIn('from route_stretch_lut import image_step as route_stretch_step', text)
        import build_profile
        self.assertIn(('build_aga image', 'route_stretch_lut:image_step'), build_profile.PHASES)
        self.assertIn('route_stretch_lut:image_step', build_profile.INSTRUMENT['build_aga image'])

    def test_listed_for_release(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/route_stretch_lut.py', 'tests/test_route_stretch_lut.py', 'tools/route_samples.py',
                     'config/route-stretches-walks.json'):
            self.assertIn(name, files)


class Key(unittest.TestCase):
    """The table's key: the digest's bytes and the code that builds the table, never the version (basic 19,
    BUILD-CHIM-KEY-VERSION-48: a version label alone must re-key nothing it does not show)."""
    ENTRY = [('tools/route_stretch_lut.py', 'table_of_digest')]

    def test_the_key_holds_no_version(self):
        import code_key
        code = code_key.code_key(self.ENTRY)
        self.assertFalse(code['uncertain'])                       # an uncertain reach would count every file whole
        reached = set(code['files'])
        self.assertIn('tools/route_stretch_lut.py', reached)
        for name in ('VERSION', 'tools/project_version.py', 'tools/route_samples.py', 'tools/waypoint_index.py'):
            self.assertNotIn(name, reached)
        raw = (ROOT / 'config' / L.DIGEST).read_bytes()
        self.assertEqual(L.table_key(raw), L.table_key(raw))
        self.assertNotEqual(L.table_key(raw)['key'], L.table_key(raw + b' ')['key'])

    def copy(self, root, version, edit=None):
        """A tree of the files the key reaches and VERSION (holding VERSION), EDIT applied to the tool's text."""
        import code_key
        for name in list(code_key.code_key(self.ENTRY)['files']) + ['VERSION']:
            target = Path(root) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            data = (ROOT / name).read_bytes() if name != 'VERSION' else version.encode('ascii')
            if edit and name == 'tools/route_stretch_lut.py':
                data = edit(data.decode('utf-8')).encode('utf-8')
            target.write_bytes(data)
        return code_key.code_key(self.ENTRY, root=root)['digest']

    def test_a_version_only_change_keeps_the_key_and_the_code_changes_it(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, \
                tempfile.TemporaryDirectory() as c, tempfile.TemporaryDirectory() as d:
            dev = self.copy(a, '0.0.77-dev2\n')
            final = self.copy(b, '0.0.77\n')
            comment = self.copy(c, '0.0.77-dev2\n', lambda t: t.replace(
                '    order = sorted(stretches,', '    # a comment changes no token\n    order = sorted(stretches,', 1))
            code = self.copy(d, '0.0.77-dev2\n', lambda t: t.replace(
                "raise ValueError('no stretch to write')", "raise ValueError('no stretch to write here')", 1))
        self.assertEqual(dev, final)
        self.assertEqual(dev, comment)
        self.assertNotEqual(dev, code)

    def test_the_image_report_holds_the_key(self):
        raw = (ROOT / 'config' / L.DIGEST).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                report = L.image_step(tmp)
        self.assertEqual(report['key'], L.table_key(raw))


class Commands(unittest.TestCase):
    def test_write_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / 'saved'
            saved.mkdir()
            raw = route_file(saved, 'road_one', ONE)
            spans = Path(tmp) / 'spans.json'
            spans.write_text(json.dumps({'walks': [walk('r001', 'road_one', ONE, raw=raw)]}), encoding='utf-8')
            dig, out, rep = Path(tmp) / L.DIGEST, Path(tmp) / L.NAME, Path(tmp) / 'report.json'
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(L.main(['digest', '--spans', str(spans), '--saved', str(saved), '--out', str(dig)]),
                                 0)
                self.assertEqual(L.main(['write', '--digest', str(dig), '--out', str(out), '--report', str(rep)]), 0)
                self.assertEqual(L.main(['check', str(out)]), 0)
                (Path(tmp) / 'bad.lut').write_bytes(b'AWVX' + out.read_bytes()[4:])
                self.assertEqual(L.main(['check', str(Path(tmp) / 'bad.lut')]), 1)
            self.assertIn('3 stretches', said.getvalue())
            self.assertIn('NOT_A_TABLE', said.getvalue())
            r = json.loads(rep.read_text(encoding='utf-8'))
            self.assertEqual((r['routes'], r['stretches'], r['problems']), (1, 3, []))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(L.main(['check', str(Path(tmp) / 'none.lut')]), 2)


if __name__ == '__main__':
    unittest.main()
