# SPDX-License-Identifier: GPL-3.0-only
"""The ambient table (tools/ambient_lut.py, AWAM1) and its engine reader (engine/aga/src/aw_ambient.c pure part):
the Wander rules of OpenMW's aiwander.cpp on a synthetic master (allowed points within the distance and in the
closest point's strongly connected part, the one-point case, one-way links, the idle roll), the routes followed
hop by hop, and the C reader agreeing with the builder on every row, point, hop and idle profile."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import ambient_lut as A  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


def rec(tag, subs, flags=0):
    body = b''.join(subs)
    return tag.encode() + struct.pack('<III', len(body), 0, flags) + body


def z(text, size=None):
    b = text.encode('latin-1') + b'\0'
    return b if size is None else b.ljust(size, b'\0')


def npc(ident, distance, idles=(0,) * 8, script='', tag='NPC_', first=None, cflags=0):
    subs = [sub('NAME', z(ident))]
    if script:
        subs.append(sub('SCRI', z(script)))
    if tag == 'CREA':
        subs.append(sub('FLAG', struct.pack('<I', cflags)))
    if first:
        subs.append(sub(first, b'\0' * 48))
    subs.append(sub('AI_W', struct.pack('<HHB', distance, 5, 0) + bytes(idles) + b'\x01'))
    return rec(tag, subs)


def levc(ident, entries, flags=1, chance=0):
    subs = [sub('NAME', z(ident)), sub('DATA', struct.pack('<I', flags)), sub('NNAM', bytes([chance])),
            sub('INDX', struct.pack('<I', len(entries)))]
    for name, level in entries:
        subs += [sub('CNAM', z(name)), sub('INTV', struct.pack('<H', level))]
    return rec('LEVC', subs)


def ref(number, ident, pos):
    return [sub('FRMR', struct.pack('<I', number)), sub('NAME', z(ident)),
            sub('DATA', struct.pack('<6f', *pos, 0, 0, 0))]


def cell(name, x, y, interior, refs):
    subs = [sub('NAME', z(name)), sub('DATA', struct.pack('<Iii', 1 if interior else 0, x, y))]
    for r in refs:
        subs += r
    return rec('CELL', subs)


def pgrd(name, x, y, points, links):
    """points [(x, y, z)], links {i: [j..]}"""
    pg = b''.join(struct.pack('<iiiBBH', *p, 0, len(links.get(i, ())), 0) for i, p in enumerate(points))
    pc = b''.join(struct.pack('<I', j) for i in range(len(points)) for j in links.get(i, ()))
    return rec('PGRD', [sub('DATA', struct.pack('<iiHH', x, y, 256, len(points))), sub('NAME', z(name)),
                        sub('PGRP', pg), sub('PGRC', pc)])


def master():
    """An interior with a chain of points 0-1-2-3 (two-way), a one-way spur 3->4 (4 cannot come back: another
    strongly connected part), and a far point 5; residents: a wanderer at point 0, a stationary one, one with a
    single point in reach, one whose first package is Travel, a scripted one; an exterior cell without a grid."""
    pts = [(0, 0, 0), (200, 0, 0), (400, 0, 0), (600, 0, 0), (800, 0, 0), (5000, 0, 0)]
    links = {0: [1], 1: [0, 2], 2: [1, 3], 3: [2, 4], 4: [], 5: []}
    gm = rec('GMST', [sub('NAME', z('fIdleChanceMultiplier')), sub('FLTV', struct.pack('<f', 0.75))])
    script = rec('SCPT', [sub('SCHD', z('scr_far', 32) + b'\0' * 20),
                          sub('SCTX', b'begin scr_far\n"Walker"->AiWander 900 0 0 40 20 20 0 0 0 0 0 0\nend\n')])
    out = rec('TES3', [sub('HEDR', b'\0' * 300)]) + gm + script
    out += npc('Walker', 700, (60, 20, 0, 0, 0, 0, 0, 0))
    out += npc('Stander', 0, (40, 20, 20, 0, 0, 0, 0, 0))
    out += npc('Single', 100)
    out += npc('Traveller', 300, first='AI_T')
    out += npc('Bird', 500, tag='CREA', cflags=0x20)
    out += npc('Crab', 200, (30, 0, 0, 0, 0, 0, 0, 0), tag='CREA')
    out += npc('Rat', 0, tag='CREA', first='AI_T')       # first package Travel: no package row
    out += levc('lev_inner', [('Crab', 1)])
    out += levc('lev_wild', [('Bird', 1), ('lev_inner', 3), ('Rat', 5)])
    out += cell('Test Room', 0, 0, True, [ref(7, 'Walker', (10, 0, 0)), ref(3, 'Stander', (400, 0, 0)),
                                         ref(9, 'Single', (590, 20, 0)), ref(11, 'Traveller', (0, 0, 0)),
                                         ref(12, 'Bird', (0, 0, 0)), ref(30, 'lev_wild', (200, 0, 0))])
    out += pgrd('Test Room', 0, 0, pts, links)
    out += cell('', 2, -3, False, [ref(20, 'Walker', (2 * 8192 + 100, -3 * 8192 + 100, 50))])
    return out


FLT_MAX = 3.4028234663852886e38      # the editor's "no point" in a Follow or Escort package


def ai_w(distance, duration=0, repeat=1, idles=(0,) * 8):
    return sub('AI_W', struct.pack('<HHB', distance, duration, 0) + bytes(idles) + bytes([repeat]))


def ai_t(x, y, zz, repeat=1):
    return sub('AI_T', struct.pack('<3fB3x', x, y, zz, repeat))


def ai_target(tag, target, xyz=None, duration=0, repeat=1, cell_name=None):
    """AI_F or AI_E (x y z, duration, the target's id, repeat) and the CNDT naming its cell"""
    out = [sub(tag, struct.pack('<3fh32sBx', *(xyz or (FLT_MAX,) * 3), duration, target.encode(), repeat))]
    if cell_name is not None:
        out.append(sub('CNDT', z(cell_name)))
    return out


def ai_a(target, repeat=0):
    return sub('AI_A', struct.pack('<32sBx', target.encode(), repeat))


def actor(ident, packages, tag='NPC_'):
    subs = [sub('NAME', z(ident))]
    if tag == 'CREA':
        subs.append(sub('FLAG', struct.pack('<I', 0)))
    for p in packages:
        subs += p if isinstance(p, list) else [p]
    return rec(tag, subs)


def packages_master():
    """ACTOR-PACKAGES-NOT-HELD-66: a room with a straight grid 0-1-2-3 (x 0..600, two-way) and its people: a courier
    whose list is Travel to point 2, Wander 2 h, Travel home (not repeating); one who follows him for 24 h to a point
    of the room; a guide who escorts the player to the far end; a clerk who wanders 5 h, then uses a lever; a loner
    with one Wander (no list); one whose Travel is out of range; a creature that follows without a final point."""
    pts = [(0, 0, 0), (200, 0, 0), (400, 0, 0), (600, 0, 0)]
    links = {0: [1], 1: [0, 2], 2: [1, 3], 3: [2]}
    out = rec('TES3', [sub('HEDR', b'\0' * 300)])
    out += actor('Courier', [ai_t(400, 0, 0), ai_w(0, 2), ai_t(0, 0, 0, repeat=0)])
    out += actor('Shadow', [ai_target('AI_F', 'Courier', (50, 60, 70), 24, cell_name='Test Room')])
    out += actor('Guide', [ai_target('AI_E', 'player', (600, 0, 0))])
    out += actor('Clerk', [ai_w(128, 5, idles=(10, 0, 0, 0, 0, 0, 0, 0)), ai_a('lever')])
    out += actor('Loner', [ai_w(128)])
    out += actor('Far', [ai_t(9000, 0, 0)])
    out += actor('Lost', [ai_target('AI_F', 'Courier')], tag='CREA')
    out += cell('Test Room', 0, 0, True, [ref(41, 'Courier', (0, 0, 0)), ref(42, 'Shadow', (200, 0, 0)),
                                         ref(43, 'Guide', (0, 0, 0)), ref(44, 'Clerk', (200, 0, 0)),
                                         ref(45, 'Loner', (400, 0, 0)), ref(46, 'Far', (0, 0, 0)),
                                         ref(47, 'Lost', (600, 0, 0))])
    out += pgrd('Test Room', 0, 0, pts, links)
    return out


def openmw_queue(repeats, completions):
    """OpenMW 0.51 aisequence.cpp execute, as a model: the list in record order; the front package runs; when it ends
    it leaves the front and, repeating, goes to the back. [(the one that ended, the gone set before, the next front or
    -1, the gone set after)] for COMPLETIONS ends."""
    from collections import deque
    q = deque(range(len(repeats))); out = []; gone = 0
    for _ in range(completions):
        if not q:
            break
        at = q.popleft(); before = gone
        if repeats[at]:
            q.append(at)
        else:
            gone |= 1 << at
        out.append((at, before, q[0] if q else -1, gone))
    return out


def follow(rowpts, hops, width, start, goal):
    at = start; seen = 0
    while at != goal:
        at = hops[at * width + goal]; seen += 1
        assert at != 255 and seen < 50
    return seen


class AmbientTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.report = A.build_master(master())
        cls.head, cls.rows, cls.points, cls.hops, cls.profiles = A.read_table(cls.raw)

    def row(self, ref):
        return next(r for r in self.rows if r['ref'] == ref)

    def blob(self, r):
        pts = self.points[r['first_point']:r['first_point'] + r['points']]
        hops = self.hops[r['first_hop']:r['first_hop'] + r['points'] * r['destinations']]
        return pts, hops

    def test_rows_sorted_and_only_wander_first(self):
        refs = [r['ref'] for r in self.rows]
        self.assertEqual(refs, sorted(refs))
        self.assertNotIn(11, refs)                          # its first package is Travel
        self.assertEqual(self.report['first_package']['travel'], 1)
        self.assertEqual(self.row(7)['hash'], A.fnv('walker'))
        self.assertTrue(self.row(12)['flags'] & A.F_FLYER)

    def test_allowed_points_follow_distance_and_strong_parts(self):
        r = self.row(7)                                     # radius 900 from the script (record 700)
        self.assertEqual(r['distance'], 700)
        pts, hops = self.blob(r)
        grid = [p for p in pts[:r['destinations']] if p[3] == A.K_GRID]
        xs = sorted(p[0] for p in grid)
        # points 0..3 (x 0..600, offsets -2..148); point 4 is one-way (another part); point 5 is too far
        self.assertEqual(xs, [-2, 48, 98, 148])
        self.assertEqual(self.report['counts']['scripted_radius'], 2)   # both placements of the scripted id

    def test_routes_reach_every_destination(self):
        r = self.row(7)
        pts, hops = self.blob(r)
        w = r['destinations']
        for a in range(w):
            for b in range(w):
                follow(pts, hops, w, a, b)
        # a route from the far end to the near end passes the middle points one by one
        far = max(range(w), key=lambda i: pts[i][0]); near = min(range(w), key=lambda i: pts[i][0])
        self.assertEqual(follow(pts, hops, w, far, near), 3)

    def test_one_point_case_adds_start_and_partway_points(self):
        r = self.row(9)                                     # distance 100: only point 3 (600,0) is in reach
        pts, hops = self.blob(r)
        kinds = sorted(p[3] for p in pts[:r['destinations']])
        self.assertEqual(kinds.count(A.K_GRID), 1)
        self.assertEqual(kinds.count(A.K_HOME), 1)
        self.assertEqual(kinds.count(A.K_PARTWAY), 2)       # links 3->2 and 3->4: max(100/2, 128) along each

    def test_no_grid_and_stationary(self):
        r = self.row(20)                                    # exterior without a grid: only its start
        self.assertEqual((r['points'], r['destinations']), (1, 1))
        self.assertEqual(self.points[r['first_point']][3], A.K_HOME)
        self.assertEqual(self.row(3)['distance'], 0)

    def test_levelled_reference_gets_routes_and_its_creatures_packages(self):
        # OpenMW 0.51: the picked creature runs its own record's packages (creaturelevlist.cpp, creature.cpp)
        routes = next(r for r in self.rows if r['ref'] == 30)
        self.assertEqual(routes['hash'], A.LEVELLED_HASH)
        self.assertTrue(routes['flags'] & A.F_LEVELLED)
        self.assertEqual(routes['distance'], 500)            # the largest Wander distance the list can give
        self.assertGreater(routes['destinations'], 1)        # grid points of the room within 500
        packages = {r['hash']: r for r in self.rows if r['ref'] == A.LEVELLED_REF}
        self.assertEqual(set(packages), {A.fnv('bird'), A.fnv('crab')})   # the nested list's Crab too; not Rat
        crab = packages[A.fnv('crab')]
        self.assertEqual((crab['distance'], crab['points'], crab['destinations']), (200, 1, 1))
        self.assertTrue(crab['flags'] & A.F_CREATURE)
        self.assertTrue(packages[A.fnv('bird')]['flags'] & A.F_FLYER)
        self.assertEqual(self.report['levelled'], {'references': 1, 'with_wander': 1, 'creatures': 2,
                                                   'script_placed': 0})

    def test_a_record_a_script_places_gets_its_package_row(self):
        # SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69: an actor a script places has a reference made in play, which no
        # placement row can name; its record's Wander package is a row of its own under the record-only key, as a
        # levelled list's creature has (OpenMW: a placed actor runs its record's packages)
        placer = rec('SCPT', [sub('SCHD', z('scr_place', 32) + b'\0' * 20),
                              sub('SCTX', b'begin scr_place\nPlaceAtPC "Assassin" 1 128 1\nPlaceAtPC "Runner" 1 64 1\nend\n')])
        raw = master() + npc('Assassin', 300, (50, 10, 0, 0, 0, 0, 0, 0)) + npc('Runner', 100, first='AI_T') + placer
        data, report = A.build_master(raw)
        rows = A.read_table(data)[1]
        packages = {r['hash']: r for r in rows if r['ref'] == A.LEVELLED_REF}
        self.assertIn(A.fnv('assassin'), packages)
        self.assertNotIn(A.fnv('runner'), packages)          # its first package is Travel: no Wander row
        row = packages[A.fnv('assassin')]
        self.assertEqual((row['distance'], row['points'], row['destinations']), (300, 1, 1))   # its own spot only
        self.assertFalse(row['flags'] & A.F_CREATURE)
        self.assertEqual(report['levelled']['script_placed'], 1)
        self.assertEqual(report['levelled']['creatures'], 2)   # the levelled creatures' count is unchanged
        # without the script nothing is added (the old table)
        self.assertNotIn(A.fnv('assassin'), {r['hash'] for r in A.read_table(
            A.build_master(master() + npc('Assassin', 300))[0])[1] if r['ref'] == A.LEVELLED_REF})

    def test_the_engine_gives_a_reference_made_in_play_that_row(self):
        c = (SRC / 'aw_ambient.c').read_text(encoding='utf-8')
        find = c[c.index('static int find_actor(edict_t *e,aw_ambient_row_t *r) {'):c.index('static unsigned char record_flags(')]
        self.assertIn('if(AW_AmbientMadeInPlay(ref) && find_in(AW_AMBIENT_LEVELLED_REF,hash,r,&found_t)){', find)
        # the placement's own row first, the record's row before the levelled routes
        self.assertLess(find.index('if(find_in(ref,hash,r,&found_t))'), find.index('AW_AmbientMadeInPlay(ref)'))
        self.assertLess(find.index('AW_AmbientMadeInPlay(ref)'), find.index('AW_AMBIENT_LEVELLED_HASH'))
        # the key ranges are the actors' (aw_actors.h): placed and debug-spawned, not summoned
        h = (SRC / 'aw_actors.h').read_text(encoding='utf-8')
        for line in ('#define AW_ACTORS_PLACED 0xF00000U', '#define AW_ACTORS_SUMMONED 0xE00000U',
                     '#define AW_ACTORS_SPAWNED 0xE10000U', '#define AW_ACTORS_SPAWNED_SLOTS 0x100U'):
            self.assertIn(line, h)
        self.assertIn('return (ref>=0xF00000ul && ref<=0xFFFFFFul) || (ref>=0xE10000ul && ref<0xE10100ul);', c)

    def test_idle_profile(self):
        m = 49151                                           # 0.75
        self.assertEqual(A.idle_profile([0] * 8, m), [0] * 8)
        only = A.idle_profile([100, 0, 0, 0, 0, 0, 0, 0], m)
        self.assertAlmostEqual(only[0] / 65536, 0.75, places=3)
        self.assertEqual(len(set(only)), 1)
        # two equal chances split evenly; a larger chance wins more often
        even = A.idle_profile([50, 50, 0, 0, 0, 0, 0, 0], 65535)
        self.assertLess(abs(even[0] - (even[1] - even[0])), 70)
        self.assertGreater(A.idle_profile([80, 20] + [0] * 6, 65535)[0], 40000)
        # monte carlo of the original roll agrees within 1 %
        import random
        rnd = random.Random(5); c = [60, 20, 0, 30, 0, 0, 0, 10]; hits = [0] * 9; n = 40000
        for _ in range(n):
            best = 0; top = 0.0
            if rnd.random() <= 0.75:
                for i in range(8):
                    roll = rnd.random() * 100
                    if roll <= c[i] and roll > top:
                        best = i + 1; top = roll
            hits[best] += 1
        cdf = A.idle_profile(c, m); prev = 0
        for i in range(8):
            self.assertLess(abs((cdf[i] - prev) / 65536 - hits[i + 1] / n), 0.01)
            prev = cdf[i]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class AmbientNativeTests(unittest.TestCase):
    def test_c_reader_agrees_with_the_builder(self):
        import test_aga_native_source as native
        raw, report = A.build_master(master())
        head, rows, points, hops, profiles = A.read_table(raw)
        with tempfile.TemporaryDirectory(prefix='ambient-native-') as tmp:
            table = Path(tmp) / A.NAME
            table.write_bytes(raw)
            lines = []
            for i, r in enumerate(rows):
                lines.append('row\t%d\t%d\t%d\t%d\t%d\t%d' % (r['ref'], r['hash'], i, r['points'], r['destinations'],
                                                             r['profile']))
                for k in range(r['points']):
                    p = points[r['first_point'] + k]
                    lines.append('point\t%d\t%d\t%d\t%d\t%d\t%d' % (i, k, p[0], p[1], p[2], p[3]))
                w = r['destinations']
                for a in range(r['points']):
                    for b in range(w):
                        h = hops[r['first_hop'] + a * w + b]
                        lines.append('hop\t%d\t%d\t%d\t%d' % (i, a, b, -1 if h == 255 else h))
            for k, prof in enumerate(profiles):
                lines.append('profile\t%d\t%s' % (k, '\t'.join(map(str, prof))))
            for c in ([60, 20, 0, 30, 0, 0, 0, 10], [100, 0, 0, 0, 0, 0, 0, 0], [40, 20, 20, 0, 0, 0, 0, 0],
                      [255, 3, 99, 1, 0, 50, 50, 7]):
                lines.append('idle\t%s\t%s' % ('\t'.join(map(str, c)),
                                               '\t'.join(map(str, A.idle_profile(c, head['multiplier'])))))
            lines.append('hash\tWalker\t%d' % A.fnv('walker'))
            lines.append('missing\t7\t%d' % A.fnv('nobody'))
            crab = next(r for r in rows if r['ref'] == A.LEVELLED_REF and r['hash'] == A.fnv('crab'))
            lines.append('levelled\t30\t%d\t%d\t%d\t%d\t%d' % (A.fnv('crab'), crab['distance'], crab['duration'],
                                                            crab['flags'] | A.F_LEVELLED, crab['profile']))
            (Path(tmp) / 'expect.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
            native.NativeSourceTests().compile_run(
                'aga_ambient_test.c', [SRC / 'aw_ambient.c'], defines=['AW_AMBIENT_HOST_TEST'],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                arguments=[str(table), str(Path(tmp) / 'expect.tsv')])

    def test_c_reader_reads_the_per_area_tables(self):
        """AMBIENT-WALK-PER-AREA-60: every table of npc-ambient.awa (the shared levelled packages and each area's) is a
        whole AWAM1 table the engine's reader opens and answers from, as aw_ambient.c amb_open does."""
        import test_aga_native_source as native
        import prepare_area_tables as P
        raw, _ = A.build_master(master())
        refs = sorted({r['ref'] for r in A.read_table(raw)[1] if r['ref']})
        keys_of = {x: 7 if k % 2 == 0 else 0x80000001 for k, x in enumerate(refs)}
        payload, _ = P.build_ambient(keys_of, raw)
        n, shared_at, shared_bytes = struct.unpack_from('<III', payload, 4)
        tables = [payload[shared_at:shared_at + shared_bytes]]
        for i in range(n):
            _, at, size = struct.unpack_from('<III', payload, 16 + 12 * i)
            tables.append(payload[at:at + size])
        with tempfile.TemporaryDirectory(prefix='ambient-areas-native-') as tmp:
            for k, t in enumerate(tables):
                head, rows, points, hops, profiles = A.read_table(t)
                lines = []
                for i, r in enumerate(rows):
                    lines.append('row\t%d\t%d\t%d\t%d\t%d\t%d' % (r['ref'], r['hash'], i, r['points'], r['destinations'],
                                                                 r['profile']))
                    for j in range(r['points']):
                        p = points[r['first_point'] + j]
                        lines.append('point\t%d\t%d\t%d\t%d\t%d\t%d' % (i, j, p[0], p[1], p[2], p[3]))
                    w = r['destinations']
                    for a in range(r['points']):
                        for b in range(w):
                            h = hops[r['first_hop'] + a * w + b]
                            lines.append('hop\t%d\t%d\t%d\t%d' % (i, a, b, -1 if h == 255 else h))
                for j, prof in enumerate(profiles):
                    lines.append('profile\t%d\t%s' % (j, '\t'.join(map(str, prof))))
                (Path(tmp) / ('t%d.lut' % k)).write_bytes(t)
                (Path(tmp) / ('e%d.tsv' % k)).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                native.NativeSourceTests().compile_run(
                    'aga_ambient_test.c', [SRC / 'aw_ambient.c'], defines=['AW_AMBIENT_HOST_TEST'],
                    cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                    arguments=[str(Path(tmp) / ('t%d.lut' % k)), str(Path(tmp) / ('e%d.tsv' % k)), 'area'])


class AmbientAreasTests(unittest.TestCase):
    """AMBIENT-WALK-PER-AREA-60: tools/prepare_area_tables.py build_ambient splits npc-ambient.lut per area."""

    def test_split_keeps_every_package_byte(self):
        import prepare_area_tables as P
        raw, _ = A.build_master(master())
        mult, rows, profiles = P.read_awam(raw)
        refs = sorted({f[0] for f, _, _ in rows if f[0]})
        self.assertGreaterEqual(len(refs), 2)
        keys_of = {refs[0]: 7, 999999: 11}
        keys_of.update({x: 9 for x in refs[1:]})
        payload, report = P.build_ambient(keys_of, raw)
        self.assertEqual(payload[:4], b'AWM1')
        n, shared_at, shared_bytes = struct.unpack_from('<III', payload, 4)
        self.assertEqual(n, 2)                                  # the room with no package gets no table
        keys = [struct.unpack_from('<I', payload, 16 + 12 * i)[0] for i in range(n)]
        self.assertEqual(keys, [7, 9])
        smult, srows, _ = P.read_awam(payload[shared_at:shared_at + shared_bytes])
        self.assertEqual(smult, mult)
        self.assertEqual(sorted(f[1] for f, _, _ in srows), sorted(f[1] for f, _, _ in rows if f[0] == 0))
        seen = []
        for i in range(n):
            _, at, size = struct.unpack_from('<III', payload, 16 + 12 * i)
            m2, arows, aprof = P.read_awam(payload[at:at + size])
            for f, pts, hop in arows:
                orig = next(o for o in rows if o[0][0] == f[0] and o[0][1] == f[1])
                self.assertEqual(f[:8], orig[0][:8])
                self.assertEqual((pts, hop), (orig[1], orig[2]))
                self.assertEqual(aprof[f[10]], profiles[orig[0][10]])
                seen.append((f[0], f[1]))
        self.assertEqual(sorted(seen), sorted((f[0], f[1]) for f, _, _ in rows if f[0]))
        self.assertEqual(report['refs_not_in_any_area'], 0)

    def test_places_name_every_placement(self):
        import prepare_area_tables as P
        from prepare_focus import exterior_key
        raw, report = A.build_master(master())
        self.assertEqual({int(r) for r in report['places']}, {r['ref'] for r in A.read_table(raw)[1] if r['ref']})
        self.assertEqual(P.area_keys({'5': ['e', -2, -9], '6': ['i', 'x room'], '8': ['i', 'no number']},
                                     {'x room': 42}), {5: exterior_key(-2, -9), 6: 42})

    def test_wired_behind_the_cvar(self):
        c = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_ambient.c').read_text(encoding='utf-8'), flags=re.S)
        self.assertIn('{"aw_ambient_areas","1"}', c)
        self.assertIn('AW_AreaPlaceKeys(keys,AMB_AREAS,&gen)', c)
        self.assertIn('if(!m && !load())return;', c)            # aw_ambient_areas 0: the island-wide file as before
        b = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertIn("aw_ambient_areas 1\\n", b)
        self.assertIn('ambient_table_step(', b)
        self.assertIn('stage_ambient(id1,', (ROOT / 'tools/ambient_lut.py').read_text(encoding='utf-8'))


class AmbientPackageTests(unittest.TestCase):
    """ACTOR-PACKAGES-NOT-HELD-66: the people's and creatures' record package lists (OpenMW 0.51 aisequence.cpp fill:
    every package of the record, in its order) in id1/npc-packages.lut, and routes for a placement whose list travels."""

    @classmethod
    def setUpClass(cls):
        kept = []
        cls.raw, cls.report = A.build_master(packages_master(), rooms={'test room': 5}, packages_out=kept)
        cls.pk = kept[0]
        cls.lists = A.read_packages(cls.pk)
        cls.head, cls.rows, cls.points, cls.hops, cls.profiles = A.read_table(cls.raw)

    def test_each_records_list_in_its_order(self):
        h = A.fnv
        self.assertEqual(set(self.lists), {h('courier'), h('shadow'), h('guide'), h('clerk'), h('far'), h('lost')})
        self.assertNotIn(h('loner'), self.lists)        # a single Wander: its row alone, as before
        courier = self.lists[h('courier')]
        self.assertEqual([e['kind'] for e in courier], ['travel', 'wander', 'travel'])
        self.assertEqual([e['repeat'] for e in courier], [True, True, False])
        self.assertEqual(courier[0]['xyz'], (400.0, 0.0, 0.0))
        self.assertTrue(courier[0]['point'])
        self.assertEqual((courier[1]['distance'], courier[1]['duration']), (0, 2))
        shadow, = self.lists[h('shadow')]
        self.assertEqual((shadow['kind'], shadow['target'], shadow['duration'], shadow['place']),
                         ('follow', h('courier'), 24, 5))            # its cell (CNDT): the room's stable number
        self.assertEqual(shadow['xyz'], (50.0, 60.0, 70.0))
        guide, = self.lists[h('guide')]
        self.assertEqual((guide['kind'], guide['player'], guide['point'], guide['place']), ('escort', True, True, 0))
        clerk = self.lists[h('clerk')]
        self.assertEqual([e['kind'] for e in clerk], ['wander', 'activate'])
        self.assertEqual((clerk[0]['distance'], clerk[0]['duration'], clerk[0]['idle'][0]), (128, 5, 10))
        self.assertEqual(clerk[1]['target'], h('lever'))
        lost, = self.lists[h('lost')]
        self.assertFalse(lost['point'])                 # the editor's FLT_MAX: no final point
        self.assertEqual(lost['xyz'], (0.0, 0.0, 0.0))

    def test_report(self):
        p = self.report['packages']
        self.assertEqual((p['format'], p['records'], p['entries'], p['bytes']), ('AWRP1', 6, 9, len(self.pk)))
        self.assertEqual(p['kinds'], {'wander': 2, 'travel': 3, 'escort': 1, 'follow': 2, 'activate': 1})
        self.assertEqual(p['first_package'], {'wander': 1, 'travel': 2, 'escort': 1, 'follow': 2, 'activate': 0})
        self.assertEqual(p['cells'], {'room': 1, 'not_a_room': 0})
        c = self.report['counts']
        self.assertEqual((c['routes_only'], c['routes_none']), (1, 1))

    def test_routes_for_the_travels(self):
        # the courier's first package is Travel: a routes-only row (no Wander of its own) reaching its travel points;
        # the one whose travel is out of range and the followers get none (their lists alone)
        rows = {r['ref']: r for r in self.rows}
        self.assertEqual(sorted(rows), [41, 44, 45])
        r = rows[41]
        self.assertTrue(r['flags'] & A.F_ROUTES)
        self.assertEqual((r['distance'], r['duration'], r['flags'] & A.F_REPEAT), (0, 0, 0))
        pts = self.points[r['first_point']:r['first_point'] + r['points']]
        grid = sorted(p[0] for p in pts[:r['destinations']] if p[3] == A.K_GRID)
        self.assertEqual(grid, [0, 50, 100])               # x 0, 200, 400: within the travel's 400 + 64
        self.assertFalse(rows[44]['flags'] & A.F_ROUTES)    # the clerk's first package is its Wander

    def test_refused(self):
        with self.assertRaises(ValueError):
            A.read_packages(b'AWRQ' + self.pk[4:])
        with self.assertRaises(ValueError):
            A.read_packages(self.pk[:-1])
        many = {'crowd': {'packages': [('travel', {'xyz': (1.0, 2.0, 3.0), 'repeat': 1})] * (A.PK_MAX + 1)}}
        with self.assertRaises(ValueError):
            A.package_table(many)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class AmbientPackageNativeTests(unittest.TestCase):
    def test_c_reader_order_and_rules(self):
        """The engine's reader agrees with the builder on every list and entry; the order a list runs in is OpenMW's
        (a model of aisequence.cpp execute's queue, random lists up to the engine's 32 packages); a list's Travel walks
        the placement's routes to its point and ends there; a Travel out of range does not run; a list's Escort waits
        for the player and walks on with him near; a list's Follow ends at its final point only in its room."""
        import random
        import test_aga_native_source as native
        h = A.fnv
        lines = []
        nrec, = struct.unpack_from('>I', self.pk(), 8)
        for i in range(nrec):
            hh, first, count, _ = struct.unpack_from('>IHBB', self.pk(), A.PK_HEADER + A.PK_RECORD * i)
            lines.append('list\t%d\t%d\t%d' % (hh, first, count))
            for j, e in enumerate(self.lists()[hh]):
                flags = (A.PF_REPEAT if e['repeat'] else 0) | (A.PF_POINT if e['point'] else 0) | \
                        (A.PF_PLAYER if e['player'] else 0)
                xyz = e.get('xyz', (0.0, 0.0, 0.0))
                lines.append('entry\t%d\t%d\t%d\t%d\t%d\t%d\t%r\t%r\t%r\t%d\t%d\t%s\tend' % (
                    first + j, A.PK_KINDS[e['kind']], flags, e['duration'], e.get('distance', 0), e.get('hour', 0),
                    xyz[0], xyz[1], xyz[2], e['target'], e['place'], '\t'.join(map(str, e.get('idle', [0] * 8)))))
        for ident in ('loner', 'nobody'):
            lines.append('list\t%d\t0\t0' % h(ident))
        rnd = random.Random(76)
        for n in [1, 2, 3, 3, 5, 8, 11, 32] + [rnd.randint(1, A.PK_MAX) for _ in range(40)]:
            repeats = [rnd.random() < .7 for _ in range(n)]
            for at, before, nxt, after in openmw_queue(repeats, 3 * n + 2):
                lines.append('next\t%d\t%d\t%d\t%d\t%d\t%d' % (n, at, int(repeats[at]), before, nxt, after))
        # the courier's first Travel (400 0 0 in the room, from its placement at 0 0 0): 100 map units on
        lines.append('travel\t41\t%d\t100\t0\t0' % h('courier'))
        lines += ['range\t1792\t0\t0\t1', 'range\t1793\t0\t0\t0', 'range\t2250\t0\t0\t0']   # the far one: 9000 / 4
        # the guide's Escort to 600 0 0 (150 map units), no cell: the player 200 away waits, 50 away walks on, at the
        # destination done (OpenMW aiescort.cpp: 450 units to begin, 0 = AW_ESCORT_WAIT, 1 WALK, 2 DONE)
        lines += ['escort\t0\t0\t40000\t22500\t7.32\t0', 'escort\t0\t0\t2500\t22500\t7.32\t1',
                  'escort\t0\t0\t2500\t0\t7.32\t2', 'escort\t5\t0\t2500\t22500\t7.32\t0']
        # the shadow's Follow to its point in room 5: done there within the follow distance, never in another room
        lines += ['followdone\t5\t5\t100\t37.96\t1', 'followdone\t5\t7\t100\t37.96\t0', 'followdone\t-1\t0\t0\t37.96\t0',
                  'followdone\t0\t0\t100\t37.96\t1']
        with tempfile.TemporaryDirectory(prefix='ambient-packages-native-') as tmp:
            (Path(tmp) / A.PK_NAME).write_bytes(self.pk())
            (Path(tmp) / A.NAME).write_bytes(self.raw())
            (Path(tmp) / 'expect.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
            native.NativeSourceTests().compile_run(
                'aga_ambient_packages_test.c', [SRC / 'aw_ambient.c'], defines=['AW_AMBIENT_HOST_TEST'],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                arguments=[str(Path(tmp) / A.PK_NAME), str(Path(tmp) / A.NAME), str(Path(tmp) / 'expect.tsv')])

    _built = None

    @classmethod
    def built(cls):
        if cls._built is None:
            kept = []
            raw, _ = A.build_master(packages_master(), rooms={'test room': 5}, packages_out=kept)
            cls._built = (raw, kept[0], A.read_packages(kept[0]))
        return cls._built

    def raw(self):
        return self.built()[0]

    def pk(self):
        return self.built()[1]

    def lists(self):
        return self.built()[2]


class AmbientSourceContractTests(unittest.TestCase):
    def code(self, name):
        return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)

    def test_a_travel_ends_near_its_target_or_after_its_waits(self):
        # NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: each think of a travel asks the near end (AW_AmbientTravelNear, its
        # native checks in aga_ambient_test.c), and a travel's wait for its ground is a think that did not move for its
        # obstacle check (v0.0.76; before, ten waits ended it); a follow's straight leg still waits. Each end names its
        # reason (aw_ambient.h AW_AMBIENT_END_*: PROXIMITY the near end, GROUND the old rule's give-up after a wait;
        # tests/test_mwvm_trace_native.py counts them all)
        c = self.code('aw_ambient.c')
        walk = c[c.index('static void walk(slot_t *s,float dt) {'):c.index('static void think(slot_t *s,float dt) {')]
        self.assertIn('if(AW_AmbientTravelNear((float)sqrt(tx*tx+ty*ty),(s->e->v.maxs[2]-s->e->v.mins[2])*.5f,speed*dt,dt,', walk)
        self.assertIn('st.travels_near++;travel_end(s,AW_AMBIENT_END_PROXIMITY);return;}', walk)
        wait = walk[walk.index('if(mode==AW_AMBIENT_MOVE_WAIT){'):]
        wait = wait[:wait.index('stop_walk(s);s->state=S_CHOOSE;return;')]
        self.assertIn('if(s->travel==1){walk_frames(s,0,dt);s->waited=1;return;}', wait)
        self.assertNotIn('STUCK_STEPS', wait)
        self.assertIn('if(s->travel){walk_frames(s,0,dt);return;}', wait)
        self.assertIn('if(evade==AW_OBSTACLE_GIVE_UP){travel_end(s,s->waited?AW_AMBIENT_END_GROUND:AW_AMBIENT_END_STUCK);'
                      'return;}', walk)
        self.assertIn('s->travel=1;s->ended=0;s->scripted=0;s->remain=0;s->repeat=0;s->stuck=0;s->travel_near=0;', c)
        self.assertIn('AW_AmbientObstacleStart(&s->obstacle);s->waited=0;', c)

    def test_a_blocked_travel_side_steps_and_its_end_rule_is_selectable(self):
        # NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): every think of a travel's walk runs OpenMW's obstacle check
        # (aw_ambient.h AW_AmbientObstacleUpdate, its native checks in aga_ambient_test.c) with the old end rule's
        # give-up only when travelend is old, the default until the maintainer decides; the ten stuck steps no longer
        # end a travel, and a Wander keeps its own rule
        c = self.code('aw_ambient.c')
        self.assertIn('static int travelend_openmw=0;', c)
        obstacle = c[c.index('static int travel_obstacle('):c.index('static void walk(slot_t *s,float dt) {')]
        self.assertIn('!travelend_openmw)', obstacle)
        walk = c[c.index('static void walk(slot_t *s,float dt) {'):c.index('static void think(slot_t *s,float dt) {')]
        self.assertEqual(walk.count('travel_obstacle(s,'), 2)        # the flyer's and the walker's step
        self.assertIn('if(s->travel==1){if(!stepped)walk_frames(s,0,dt);}', walk)
        self.assertNotRegex(walk, r'if\(\+\+s->stuck>=STUCK_STEPS\)\{[^}]*travel_end')
        command = c[c.index('void AW_AmbientCommand(void) {'):]
        self.assertIn('else if(!strcmp(a,"travelend")){', command)
        self.assertIn('travelend_openmw=!strcmp(Cmd_Argv(4),"openmw");', command)
        self.assertIn('(default old, not saved)', command)
        # its dbg word, help line and page in the same change (the debug command catalogue and its generated page)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertRegex(catalogue, r'(?m)^PLAYTESTING\|travelend\|chim\|')
        self.assertIn('dbg travelend', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('travelend', (ROOT / 'docs/NPC_PATHFINDING.md').read_text(encoding='utf-8'))

    def test_default_on_wired_and_listed(self):
        c = self.code('aw_ambient.c')
        self.assertIn('static int ambient_on=1;', c)        # on by default since v0.0.57, no cvar or command of its own
        self.assertIn('chim actors ambient on', (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8'))
        self.assertNotRegex(c, r'Cmd_AddCommand')
        # its one cvar: the per-area tables' A/B switch (AMBIENT-WALK-PER-AREA-60)
        self.assertEqual(re.findall(r'Cvar_RegisterVariable\s*\(([^)]*)\)', c), ['&ambient_areas_cvar'])
        self.assertIn('aw_ambient_cmd ();', self.code('aw_actors.c'))
        self.assertIn('aw_ambient_cmd=AW_AmbientCommand;', c)
        self.assertIn('AW_CombatSlotState', c)              # combat owns a fighting actor
        self.assertIn('ACTOR_RANGE', c)
        self.assertIn('aw_ambient.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        self.assertIn('AW_AmbientPhysics', self.code('sv_phys.c'))
        self.assertIn('AW_AmbientInit', self.code('aw_debug.c'))
        self.assertIn('ambient_table_step', (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8'))

    def test_levelled_index_and_aggro_wired(self):
        c = self.code('aw_ambient.c')
        # levelled creatures: own id first, then the reference's routes with the creature's package
        self.assertIn('find_in(ref,AW_AMBIENT_LEVELLED_HASH,r,&found_t)', c)
        self.assertIn('find_in(AW_AMBIENT_LEVELLED_REF,hash,&pkg,&found_prof)', c)
        # the rows stay on disk: one key per block resident, a block read per lookup, absent actors remembered
        self.assertIn('resident_size=blocks*8+', c)
        self.assertNotIn('AW_AmbientOpen(&table', c)
        self.assertIn('none_ref[i]==ref', c)
        # aggro on sight in the world: the combat layer's rule, on the engage timer, 4 fighters; a creature's disposition
        # bias at 50, an NPC's from its derived disposition (DIALOGUE-FIGHT-DISPOSITION-57)
        self.assertIn('AW_CombatAggro(s->e,&sheet,NULL,disposition,NULL,NULL)', c)
        self.assertIn('AW_CombatFightRating(&aw_combat_ai,s->fight,disposition,', c)
        self.assertIn('if(npc)disposition=AW_DialNpcDisposition(s->e,&s->disp);', c)
        self.assertIn('static int aggro_on=1;', c)
        self.assertIn('AW_AMBIENT_CREATURE', c)
        # flyers wander off the ground: a straight 3D sweep, no floor test, one failed step ends the walk;
        # swimmers swim too (v0.0.57): no path grid, random spots near the start that are in water, never out of it
        self.assertIn('AW_AmbientAllow(&s->pkg,r.distance);', c)
        self.assertIn('if(!AW_AmbientInWater(at))', c)
        self.assertIn('(!AW_Interior() && p[2]<0)', c)   # outdoors below the sea level is water (CHIM seas)
        self.assertIn('(s->flags&AW_AMBIENT_SWIMMER) && !AW_AmbientInWater(tr.endpos)', c)
        self.assertIn('tr=SV_Move(e->v.origin,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);', c)
        self.assertRegex(c, r'if\(fly\(s,t3,speed\*dt\)\)')

    def test_actor_without_package_still_engages(self):
        # ROOM-CREATURES-NO-AGGRO-62: OpenMW runs the engage check for every actor in range; an actor without a Wander
        # row gets a standing slot for it (kept only when its Fight can reach 100), never a package of its own
        c = self.code('aw_ambient.c')
        scan = c[c.index('static void scan(edict_t *p)'):c.index('static const aw_skel_table_t *table_of(')]
        self.assertIn('slot_t *s=aggro_on?start(e,NULL):NULL;', scan)
        # its Fight's reach with the werewolf's Fight when in force (WEREWOLF-FORM-NO-REACTION-71: can_reach)
        self.assertIn('if(s && can_reach(s)){s->state=S_OFF;s->standing=1;', scan)
        self.assertIn('if(s){release(s,0);st.registered--;}', scan)
        think = c[c.index('static void think(slot_t *s,float dt)'):c.index('void AW_AmbientPhysics(void)')]
        self.assertLess(think.index('aggro(s)'), think.index('s->standing)return;'))   # the check before the stop
        self.assertIn('if(s->standing)return -1;', c)                       # GetCurrentAIPackage: none
        self.assertIn('else s->flags=record_flags(e);', c)                 # a creature's disposition bias, flyers
        self.assertIn('if((b.flags&AWR_SWIMS) && !(b.flags&AWR_WALKS))f|=AW_AMBIENT_SWIMMER;', c)
        # CREATURE-FLOATING-62: the record answer for aw_scene.c's drop comes from here (aw_scene.c links alone)
        self.assertIn('aw_actor_walks=walks_on_ground;', c)
        self.assertIn('return b.kind==1 && !(b.flags&(AWR_FLIES|AWR_SWIMS));', c)

    def test_no_stale_edict_after_a_map_change(self):
        # ACTOR-AMBIENT-STALE-EDICT-57: a teleport to another map crashed with "NUM_FOR_EDICT: bad pointer" when a
        # script asked for an actor's package while the slots still held the old map's edicts
        c = self.code('aw_ambient.c')
        self.assertIn('if(slots_world!=sv.worldmodel)reset_all();', c.split('static slot_t *slot_for')[1][:300])
        release = c.split('static void release')[1].split('static void reset_all')[0]
        self.assertNotIn('NUM_FOR_EDICT', release)
        self.assertIn('slots_world==sv.worldmodel', release)

    def test_flying_fighter_chases_through_the_air(self):
        # COMBAT-FLYER-FLEES-57: a hostile cliff racer fled ("cannot reach you") because the chase used the ground
        # route; a flyer now sweeps straight toward the player in 3D (OpenMW aipackage.cpp pathTo shortcut) and
        # never takes the unreachable-target flee; walkers keep the ground chase
        c = self.code('aw_combat.c')
        flyer = c.split('if(AW_AmbientFlags(s->e)&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER)){')[1].split('self[0]=')[0]
        self.assertIn('SV_Move(fe->v.origin,fe->v.mins,fe->v.maxs,end,MOVE_NORMAL,fe)', flyer)
        self.assertIn('return;', flyer)
        self.assertNotIn('S_FLEE', flyer)
        self.assertIn('AW_AmbientInWater(tr.endpos)', flyer)   # a fighting swimmer stays in water
        self.assertLess(c.index('AW_AmbientFlags(s->e)&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER)'), c.index('AW_PathThink(&s->path,&io,self,goal'))
        a = self.code('aw_ambient.c')
        self.assertIn('int AW_AmbientFlags(edict_t *e)', a)

    def test_fallen_fighters_free_their_slots(self):
        # COMBAT-PACK-SLOTS-57: four corpses kept every combat slot, so a fifth hostile of a pack never attacked; a
        # fallen fighter's slot is reused, its death handed to the actors' change list first (no respawn alive)
        c = self.code('aw_combat.c')
        engage = c.split('int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')[1][:900]
        self.assertIn('if(slot_fallen(&slots[i])){', engage)     # the rule by name since v0.0.68 (sixteen slots)
        self.assertIn('static int slot_fallen(const slot_t *s) {return s->e && (s->f.dead || s->state==S_DEAD || s->e->free);}', c)
        # its death onto its record and the change list first (actor_died, ACTOR-HEALTH-STATES-74)
        self.assertLess(engage.index('actor_died(&slots[i]);'), engage.index('release(&slots[i])'))
        a = self.code('aw_actors.c')
        self.assertIn('aw_combat_actor_died = Died;', a)
        self.assertIn('c->dead = 1;', a.split('static void Died (edict_t *e)')[1][:200])

    def test_wanderers_keep_off_doors(self):
        # WANDER-DOOR-RULE-66 (OpenMW 0.51 aiwander.cpp onIdleStatePerFrameActions and evadeObstacles, obstacle.cpp
        # proximityToDoor): every 1.5 s of an idle a wanderer on its routes facing a door within 1.6 x the activation
        # distance walks on; a stuck Wander walker with a door ahead within the activation distance drops its
        # destination and those its route passes and walks to another. The doors: the place's load doors (the focus
        # table's door rows) and the map's shut hinged doors, a disabled one never. On by default, off = the old way.
        c = self.code('aw_ambient.c')
        self.assertIn('static int doors_on=1;', c)
        self.assertIn('#define DOOR_IDLE_SCALE 1.6f', c)
        idle = c[c.index('case S_IDLE:'):c.index('case S_WALK:')]
        self.assertIn('if(AW_AmbientIdleCheck(&s->pkg) &&', idle)
        self.assertIn('((door=door_ahead(s,DOOR_IDLE_SCALE*AW_ActivateDistance())) || !near_allowed(s))', idle)
        self.assertIn('rejoin(s);', idle)
        walk = c[c.index('static void walk(slot_t *s,float dt)'):c.index('static void think(slot_t *s,float dt)')]
        self.assertEqual(walk.count('if(!stuck_by_door(s)){stop_walk(s);s->state=S_CHOOSE;}'), 2)   # flyers and walkers
        stuck = c[c.index('static int stuck_by_door(slot_t *s)'):c.index('static int steplog;')]
        self.assertIn('if(s->travel || s->manual_walk || at<0 || !door_ahead(s,AW_ActivateDistance()))return 0;', stuck)
        self.assertIn('AW_AmbientTrimRoute(&s->pkg,at,goal)', stuck)
        ahead = c[c.index('static int door_ahead(slot_t *s,float distance)'):c.index('static int stuck_by_door(')]
        self.assertIn('if(!doors_on)return 0;', ahead)
        self.assertIn('n=AW_PlacedDoors(shift);', ahead)
        self.assertIn('if(!AW_HingedDoorShut(i,origin,&ref))continue;', ahead)
        self.assertEqual(ahead.count('if(AW_AmbientDoorAhead(at,forward,door,distance) && !AW_ObjectDisabled(ref))'), 2)
        self.assertIn('!strcmp(a,"doors")', c)
        import build_aga
        self.assertIn(b'\nchim actors ambient doors on\n', build_aga.ACTOR_LOGIC_LINES)
        # CHIM-COLLISION-WALKS-67: the walk where the collision does not hold the ground and the steep-contact step,
        # both on in the shipped default (the engine's defaults too), each with its off switch for the A/B
        self.assertIn(b'\nchim actors ambient offground on\nchim actors ambient steep on\n', build_aga.ACTOR_LOGIC_LINES)
        self.assertIn('static int offground_on=1;', c)
        self.assertIn('!strcmp(a,"offground")', c)
        self.assertIn('!strcmp(a,"steep")', c)
        self.assertIn('int aw_actor_steep=1;', self.code('aw_walk.c'))
        inv = self.code('aw_inventory.c')
        self.assertIn('focus_count=0;focus_outdoor=0;focus_boards=0;focus_door_count=0;', inv)
        self.assertIn("if(row->kind=='D'){if(focus_door_count<FOCUS_DOORS)focus_doors[focus_door_count++]=(short)j;", inv)
        self.assertIn('return focus_rows && sv.active && focus_world==sv.worldmodel?focus_door_count:0;', inv)
        hinged = self.code('aw_hinged_door.c')
        self.assertIn('if(d->dir || d->amount>0 || (d->edict && EDICT_NUM(d->edict)->free))return 0;', hinged)

    def test_walks_start_where_the_walker_stands(self):
        # GUARD-STUCK-FACING-WALL-70 (OpenMW 0.51 aiwander.cpp setPathToAnAllowedPosition, pathfinding.cpp
        # buildPathByPathgridImpl, obstacle.cpp ObstacleCheck::update): a Wander walk's route starts at the grid point
        # nearest where the walker stands, not at the hop from cur (the walk before's destination, unreached when that
        # walk ended stuck: the Seyda Neen guard 128965 then walked from by the tree toward the far side of a house and
        # stood facing its wall); a step that gains less than half of itself on the waypoint counts as stuck. Both on by
        # default (the engine's and the shipped settings), each with its off switch for the A/B.
        c = self.code('aw_ambient.c')
        choose = c[c.index('static void choose(slot_t *s) {'):c.index('static void react(slot_t *s) {')]
        self.assertNotIn('hop=AW_AmbientHop(&s->pkg,s->pkg.cur,goal);', choose)        # the old start
        self.assertIn('hop=route_from_here(s,goal,AW_AmbientHop(&s->pkg,s->pkg.cur,goal));', choose)
        rejoin = c[c.index('static void rejoin(slot_t *s) {'):c.index('#define DOOR_IDLE_SCALE')]
        self.assertIn('near=route_from_here(s,goal,near);', rejoin)
        here = c[c.index('static int route_from_here(slot_t *s,int goal,int old) {'):c.index('static void choose(slot_t *s) {')]
        self.assertIn('if(!routestart_on)return old;', here)
        self.assertIn('first=AW_AmbientRouteStart(&s->pkg,', here)
        self.assertIn('if(beyond>=0 && line_clear(s,beyond)){first=beyond;', here)
        clear = c[c.index('static int line_clear(slot_t *s,int point) {'):c.index('static int route_from_here(')]
        self.assertIn('tr=SV_Move(a,vec3_origin,vec3_origin,b,MOVE_NOMONSTERS,s->e);', clear)   # a ray, the world only
        self.assertIn('if(!ground_at(s->e->v.origin) || !ground_at(b))return 0;', clear)          # off the collision: as stored
        walk = c[c.index('static void walk(slot_t *s,float dt)'):c.index('static void think(slot_t *s,float dt)')]
        self.assertIn('if(progress_on && !s->travel){', walk)
        self.assertIn('slid=AW_AmbientSameSpot(', walk)
        self.assertIn('if(!stepped || slid){', walk)
        self.assertIn('static int routestart_on=1,progress_on=1;', c)
        self.assertIn('!strcmp(a,"routestart")', c)
        self.assertIn('!strcmp(a,"progress")', c)
        pure = c[c.index('int AW_AmbientRouteStart('):c.index('#ifndef AW_AMBIENT_HOST_TEST')]
        self.assertIn('if(kind!=AW_AMBIENT_GRID)continue;', pure)                 # the path grid's points only
        self.assertIn('int AW_AmbientSameSpot(float before,float after,float step) {return !(before-after>=0.5f*step);}', pure)
        import build_aga
        self.assertIn(b'\nchim actors ambient routestart on\nchim actors ambient progress on\n', build_aga.ACTOR_LOGIC_LINES)

    def test_routes_stay_at_the_placement(self):
        # WANDER-DOOR-AFTER-LOAD-67 (OpenMW 0.51 aiwander.cpp: the package's mInitialActorPosition is saved and loaded,
        # getAllowedNodes ends in setCurrentPositionToClosestAllowedPosition): the compiled routes are offsets from the
        # reference's position, so a slot adds them to where the placement put the actor, also when a saved row moved
        # it before the slot was made (the old rule moved every destination by the saved offset), and a slot made before
        # the move ends the walk it began at the placement (the old rule let Fargoth go on from his saved spot toward his
        # grid point by the Seyda Neen census door, where the player stood); its current destination is the one nearest it
        c = self.code('aw_ambient.c')
        start = c[c.index('static slot_t *start(edict_t *e,const aw_ambient_row_t *row) {'):c.index('static slot_t *slot_for(')]
        self.assertNotIn('VectorCopy(e->v.origin,s->home);', start)
        self.assertIn('AW_AmbientHomeOf(e->v.origin,s->ref>0 && placed_ref[n]==s->ref?placed_at[n]:NULL,row!=NULL,s->home);',
                      start)
        self.assertLess(start.index('AW_AmbientAllow(&s->pkg,r.distance);'), start.index('AW_AmbientCurrent(&s->pkg,'))
        self.assertLess(start.index('AW_AmbientHomeOf('), start.index('AW_AmbientCurrent(&s->pkg,'))
        allow = c[c.index('void AW_AmbientAllow('):c.index('void AW_AmbientHomeOf(')]
        self.assertIn('AW_AmbientCurrent(p,0,0,0);', allow)        # at the start: the same choice as before
        placed = c[c.index('void AW_AmbientPlacedAt(edict_t *e,const float placed[3],int spawned) {'):c.index('static void status(void)')]
        # a spawn's placement always; a later move by the row only when no spawn told one (a window's actor its spawn
        # moved already stands at its row's spot), and then the start of a slot made before the move (its placement,
        # before any step it took: Fargoth's slot in the session from the v0.0.67-dev2 quicksave had walked 4.7 units)
        self.assertIn('s=slots_world==sv.worldmodel?slot_for(e):NULL;', placed)
        self.assertIn('if(spawned || placed_ref[n]!=ref){', placed)
        self.assertIn('const float *from=!spawned && s && s->pkg.blob?s->home:placed;', placed)
        self.assertIn('VectorCopy(from,placed_at[n]);placed_ref[n]=ref;', placed)
        self.assertIn('if(!s || !s->pkg.blob || s->travel)return;', placed)
        # the walk begun at the placement ends: it would go on from the saved spot toward a waypoint chosen there
        self.assertIn('if(s->state==S_WALK){stop_walk(s);s->state=S_CHOOSE;}', placed)
        self.assertIn('VectorCopy(placed_at[n],s->home);', placed)
        self.assertIn('aw_actors_placed=AW_AmbientPlacedAt;', c)
        self.assertIn('void AW_AmbientServerReset(void) {slots_world=NULL;memset(placed_ref,0,sizeof(placed_ref));}', c)
        # a script's Wander (AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74: around its centre, where the actor stands) allows its
        # points, then takes the allowed one nearest the actor
        wander = c[c.index('static void wander_centre(slot_t *s,const float c[3]) {'):c.index('int AW_AmbientAiPackage(')]
        self.assertLess(wander.index('AW_AmbientAllowAt(&s->pkg,s->wander_distance,'), wander.index('AW_AmbientCurrent(&s->pkg,'))
        self.assertIn('wander_centre(s,e->v.origin);', wander[wander.index('int AW_AmbientWander(edict_t *e,'):])
        a = self.code('aw_actors.c')
        self.assertIn('void (*aw_actors_placed)(edict_t *ent, const float placed[3], int spawned);', a)
        spawn = a[a.index('static int SpawnOne (pending_t *q, const char *kind)'):a.index('static int		table_on;')]
        # the placement taken after the spawn function, before the row moves the actor; told after the move
        self.assertLess(spawn.index('PR_ExecuteProgram (func - pr_functions);'), spawn.index('VectorCopy (ent->v.origin, placed);'))
        after = spawn[spawn.index('VectorCopy (ent->v.origin, placed);'):]   # the row's move comes after the copy
        self.assertLess(after.index('VectorSubtract (c->origin, d, ent->v.origin);'), after.index('aw_actors_placed (ent, placed, 1);'))
        applied = a[a.index('static void ApplyLoaded (void)'):a.index('int AW_ActorsMoveTo (unsigned reference,')]
        self.assertLess(applied.index('VectorCopy (e->v.origin, placed);'), applied.index('VectorSubtract (c->origin, d, e->v.origin);'))
        self.assertLess(applied.index('VectorSubtract (c->origin, d, e->v.origin);'), applied.index('aw_actors_placed (e, placed, 0);'))
        self.assertIn('VectorCopy (c->origin, e->v.origin);', applied)   # a room's row: room-local

    def test_no_search_at_run_time(self):
        c = self.code('aw_ambient.c')
        for word in ('aStar', 'dijkstra', 'heap', 'queue'):
            self.assertNotIn(word, c.lower())

    def test_record_lists_run_on_the_scripts_code(self):
        # ACTOR-PACKAGES-NOT-HELD-66: an actor near the player with its record's list gets a slot that runs it (its row,
        # when it has one, holds its routes), before the standing-slot path of an actor without a Wander row
        c = self.code('aw_ambient.c')
        scan = c[c.index('static void scan(edict_t *p)'):c.index('static const aw_skel_table_t *table_of(')]
        self.assertIn('unsigned first;int count=seq_find(e,&first);', scan)
        self.assertIn('slot_t *s=start(e,find_actor(e,&r)?&r:NULL);', scan)
        self.assertIn('seq_begin(s,first,count);continue;', scan)
        # (an opening role's actor never takes its package list: OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69)
        self.assertLess(scan.index('seq_find(e,&first)'), scan.index('if(field(e,"aw_intro_role",0) || !find_actor(e,&r)){'))
        self.assertLess(scan.index('if(none_ref[i]==ref){'), scan.index('seq_find(e,&first)'))
        # each package runs on the code the scripts' AIWander, AITravel, AIFollow(Cell) and AIEscort(Cell) run on, its
        # point converted by their rule
        run = c[c.index('static void seq_run(slot_t *s) {'):c.index('static void seq_next(slot_t *s) {')]
        for call in ('AW_AmbientWander(e,q.distance,q.duration,q.hour,q.idle,(q.flags&AW_PK_REPEAT)!=0)',
                     'AW_MwscriptLocalUnits(q.xyz,to);ok=AW_AmbientTravel(e,to);',
                     'ok=AW_AmbientPackage(e,t,2,(float)q.duration,point,q.place);',
                     'ok=AW_AmbientPackage(e,t,3,(float)q.duration,point,q.place);',
                     'ok=AW_AmbientFollow(e,t,(float)q.duration,point && AW_AmbientMapExterior(sv.name)?point:NULL);'):
            self.assertIn(call, run)
        self.assertLess(run.index('seq_running=1;'), run.index('switch(q.kind){'))
        self.assertIn('s->seq_hold=(unsigned char)(q.kind+1);s->follow_check=(float)sv.time+1.0f;', run)
        nxt = c[c.index('static void seq_next(slot_t *s) {'):c.index('static void seq_begin(')]
        self.assertIn('next=AW_AmbientSequenceNext(s->seq_n,s->seq_at,(q.flags&AW_PK_REPEAT)!=0,&s->seq_gone);', nxt)
        # the think: after the fight and the engage check, before the package's own think; a Wander's end goes on
        think = c[c.index('static void think(slot_t *s,float dt) {'):c.index('void AW_AmbientPhysics(void)')]
        self.assertLess(think.index('aggro(s)'), think.index('if(s->seq_n && seq_step(s))return;'))
        self.assertLess(think.index('if(s->seq_n && seq_step(s))return;'), think.index('follow_think(s,dt);return;}'))
        self.assertIn('if(s->seq_n){stop_walk(s);s->state=S_OFF;seq_next(s);return;}', think)
        step = c[c.index('static int seq_step(slot_t *s) {'):c.index('static void seq_cancel(slot_t *s) {')]
        self.assertIn('if(s->travel==2){seq_next(s);return 1;}', step)
        # a script's package cancels the list (OpenMW aisequence.cpp stack); the list's own starts keep it
        self.assertIn('if(seq_running || !s->seq_n)return;', c)
        for head in ('int AW_AmbientTravel(edict_t *e,const float to[3]) {', 'int AW_AmbientFollow(edict_t *e,',
                     'int AW_AmbientWander(edict_t *e,'):
            body = c[c.index(head):]
            body = body[:body.index('\n}\n')]
            self.assertIn('seq_cancel(s);', body, head)
        package = c[c.index('int AW_AmbientPackage(edict_t *e,'):]
        self.assertIn('seq_cancel(s);', package[:package.index('\n}\n')])
        # its travels keep the scripts' sixteen travel notes free; its packages are not saved
        self.assertIn('if(seq_running)s->note=0;else note_start(s);', c)
        self.assertIn('if(!s->e || s->seq_n || (!s->travel && !s->scripted))return 0;', c)
        # GetCurrentAIPackage: a waiting package is current, not done; an actor without a slot reads its list's first
        ai = c[c.index('int AW_AmbientAiPackage(edict_t *e,int *done) {'):c.index('int AW_AmbientFlags(edict_t *e) {')]
        self.assertIn('if(s->seq_n && s->seq_hold && s->seq_hold!=SEQ_SKIP)return s->seq_hold-1;', ai)
        self.assertLess(ai.index('seq_find(e,&first)>0'), ai.index('none_ref[n]==ref)return -1;'))
        # the table read whole once, outside the Quake heap
        self.assertIn('size=COM_FOpenFile("npc-packages.lut",&f);', c)
        self.assertIn('(seq_records=AW_AmbientSequences(seq_data,size))<0', c)
        # the point rule is the scripts' AITravel rule (aw_mwhost.c)
        h = self.code('aw_mwhost.c')
        rule = 'if(!AW_SourceToWorld(sv.name,game,out))for(i=0;i<3;i++)out[i]=game[i]/4.0f+room_shift[i];'
        self.assertIn(rule, h[h.index('void AW_MwscriptLocalUnits(const float game[3],float out[3]){'):])
        self.assertIn('if(!AW_SourceToWorld(sv.name,game,local))for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];', h)
        # the builder writes the table into the image
        b = (ROOT / 'tools/ambient_lut.py').read_text(encoding='utf-8')
        self.assertIn("PK_NAME = 'npc-packages.lut'", b)

    def test_wander_duration_counts_from_its_start(self):
        # AIWANDER-DURATION-COUNTED-FROM-SLOT-76: a Wander's duration counts the game minutes since it started
        c = self.code('aw_ambient.c')
        wander = c[c.index('int AW_AmbientWander(edict_t *e,'):]
        wander = wander[:wander.index('\n}\n')]
        self.assertLess(wander.index('s->remain=(float)(duration>0?duration:0);'), wander.index('minutes_now(&s->minutes);'))


if __name__ == '__main__':
    unittest.main()
