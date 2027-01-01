# SPDX-License-Identifier: GPL-3.0-only
"""The samples a walk follows along the roads (engine/aga/src/aw_roadplan_rules.c AW_VRLegs, WALK-STUCK-NEAREST-ROAD-77),
run natively (tests/aga_roadplan_legs.c) and held against the stretches table read whole here: every leg's samples are
those its walk stood on, in the order it is walked now, each once, every piece of a run goes on at the sample the last ended
at, and of every way from one sample to the next it is said whether a walk went it that way.
The made roads, three times the routes there are, the repository's own roads, and a stretches table that is damaged."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_road_lut as T  # noqa: E402
import route_roads_fixture as fr  # noqa: E402
import route_stretch_lut as L  # noqa: E402
from test_route_road_plan import Roads, made  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
MOST, LEGS = 256, 48
SWIM, AGAINST, OFFSET = 1, 2, 4


class Legs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name == 'nt' or not shutil.which('cc'):
            raise unittest.SkipTest('native fixtures run on Linux with a host C compiler, including the Docker gate')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.program = Path(cls.tmp.name) / 'legs'
        subprocess.run(['cc', '-std=gnu89', '-O1', '-g', '-Wall', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I' + str(SRC), str(ROOT / 'tests' / 'aga_roadplan_legs.c'),
                        str(SRC / 'aw_roadplan_rules.c'), str(SRC / 'aw_routenet_rules.c'), '-lm', '-o', str(cls.program)],
                       check=True)

    def pieces(self, asks):
        """[[piece]] of ASKS (roads, from, to); a piece refused is its number"""
        path = Path(self.tmp.name) / 'asks.txt'
        path.write_text(''.join('%s %s %d %d\n' % (r.path, r.st, a, b) for r, a, b in asks), encoding='ascii')
        got = subprocess.run([str(self.program), str(path)], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        out, run = [], []
        for line in got.stdout.splitlines():
            if line == 'END':
                out.append(run)
                run = []
                continue
            v = [int(x) for x in line.split()[1:]]
            if v[0]:
                run.append(v[0])
                continue
            n, legs, first, way, route, stretch, swim, against = v[1:9]
            begins, flat, ways = v[9:10 + legs], v[10 + legs:10 + legs + 3 * n], v[10 + legs + 3 * n:]
            self.assertEqual((len(flat), len(ways)), (3 * n, 2 * n - 2))
            run.append({'from': first, 'dir': way, 'route': route, 'stretch': stretch, 'swim': swim, 'against': against, 'begins': begins,
                        'at': [tuple(flat[k:k + 3]) for k in range(0, len(flat), 3)],
                        'ways': [tuple(ways[k:k + 2]) for k in range(0, len(ways), 2)]})
        self.assertEqual(len(out), len(asks))
        return out

    def judged(self, roads, stretches, a, b, run):
        """RUN's pieces against the table: leg by leg from the place row A to B. How many ways between two walks it has"""
        def spot(k):
            return stretches[roads.places[k]['stretch']]['samples'][roads.places[k]['sample']]
        at, way, last, offsets = a, 1 if b > a else -1, None, 0
        for piece in run:
            self.assertIsInstance(piece, dict, (a, b))
            self.assertEqual((piece['from'], piece['dir']), (at, way))
            begins, spots = piece['begins'], piece['at']
            self.assertLessEqual(len(spots), MOST)
            self.assertLessEqual(len(begins) - 1, LEGS)
            self.assertIn(last, (None, spots[0]))                       # goes on where the piece before it ended
            want, ways = [spot(at)], []
            for j in range(len(begins) - 1):
                lo = roads.places[min(at, at + way)]
                hi = roads.places[max(at, at + way)]
                s = stretches[lo['stretch']]
                pts = s['samples'][hi['sample'] if hi['stretch'] == lo['stretch'] else 0:lo['sample'] + 1][::-1] \
                    if lo['back'] else \
                    s['samples'][lo['sample']:hi['sample'] + 1 if hi['stretch'] == lo['stretch'] else None]
                if way < 0:
                    pts = pts[::-1]
                how = AGAINST if lo['back'] != (way < 0) else 0
                if want[-1] != pts[0]:
                    ways.append((OFFSET, at))
                    want.append(pts[0])
                self.assertEqual(begins[j], len(want) - 1)
                want += pts[1:]
                ways += [(how | (SWIM if lo['swim'] else 0), at)] * (len(pts) - 1)
                if want[-1] != spot(at + way):
                    ways.append((OFFSET, at))
                    want.append(spot(at + way))
                if not j:
                    self.assertEqual((piece['stretch'], piece['route']), (lo['stretch'], s['route']))
                at += way
            self.assertEqual(spots, want, (a, b))
            self.assertEqual([(m & ~SWIM if m & OFFSET else m, k) for m, k in piece['ways']], ways, (a, b))
            offsets += sum(m == OFFSET for m, _ in ways)
            self.assertEqual(begins[-1], len(want) - 1)
            self.assertEqual(piece['swim'], int(any(roads.places[min(k, k + way)]['swim']
                                                    for k in range(piece['from'], at, way))))
            self.assertEqual(piece['against'], sum(roads.places[min(k, k + way)]['back'] != (way < 0)
                                                   for k in range(piece['from'], at, way)))
            last = spots[-1]
        self.assertEqual(at, b)
        return offsets

    def many(self, roads, count, seed):
        stretches = T.stretches_of(L.read_table(roads.st.read_bytes()))
        ends = [k for k, p in enumerate(roads.places) if p['end']]
        runs, first, rng = [], 0, random.Random(seed)
        for e in ends:
            runs += [(first, e), (e, first)]
            first = e + 1
        for _ in range(count):
            a = rng.randrange(len(roads.places) - 1)
            e = next(k for k in ends if k >= a)
            if a < e:
                b = rng.randint(a + 1, e)
                runs.append(rng.choice(((a, b), (b, a))))
        got = self.pieces([(roads, a, b) for a, b in runs])
        for (a, b), run in zip(runs, got):
            self.judged(roads, stretches, a, b, run)
        return got

    def test_the_header_and_this_page_agree(self):
        text = (SRC / 'aw_roadplan.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_VR_LEGS %d\n' % LEGS, text)
        for name, value in (('SWIM', SWIM), ('AGAINST', AGAINST), ('OFFSET', OFFSET)):
            self.assertIn('#define AW_VR_LEG_%s %d ' % (name, value), text)
        self.assertIn('#define AW_VS_FOLLOW_MAX %d ' % MOST, (SRC / 'aw_routenet.h').read_text(encoding='latin-1'))
        for name in ('tests/aga_roadplan_legs.c', 'tests/test_route_road_legs.py'):
            self.assertIn(name, json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))

    def test_the_made_roads(self):
        self.many(Roads(self.tmp.name, 'small', fr.stretches()), 300, 1)

    def test_three_times_the_routes(self):
        self.many(Roads(self.tmp.name, 'large', fr.large()[0]), 300, 2)

    def test_a_road_longer_than_a_piece(self):
        roads = Roads(self.tmp.name, 'long', fr.stretches(*made([(k * 1000 - 30000, (k % 2) * 900) for k in range(40)])))
        got = self.many(roads, 20, 3)
        self.assertGreater(len(got[0]), 1)
        self.assertGreater(min(len(p['at']) for p in got[0][:-1]), MOST // 2)       # a piece takes what there is room for

    @unittest.skipUnless((ROOT / 'config' / L.DIGEST).is_file(), 'the repository digest')
    def test_the_repositorys_roads(self):
        """Every road there and back, whatever walks the digest holds."""
        self.many(Roads(self.tmp.name, 'real', L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())[0]), 300, 4)

    def test_where_one_walk_ends_and_another_goes_on_no_walk_went(self):
        """Two walks of a road, the second from 40 beside where the first ended: the few units between them are of no walk,
        neither way, whatever piece they fall in; the places are the walks' own samples, not a place row's rounded ones."""
        one, two = fr.line(3, 5, 1003, 5, 76, 100), fr.line(1041, 9, 2041, 9, 80, 100)
        roads = Roads(self.tmp.name, 'between', fr.stretches(['road_a'], [(0, 1, 2, 0, one), (0, 2, 3, 0, two)], [3]))
        stretches = T.stretches_of(L.read_table(roads.st.read_bytes()))
        rows = range(len(roads.places))
        mid = next(k for k in rows if roads.places[k]['stretch'] == 1)
        for a in rows:
            for b in rows:
                if a != b:
                    (run,) = self.pieces([(roads, a, b)])
                    self.assertEqual(self.judged(roads, stretches, a, b, run), int(min(a, b) < mid <= max(a, b)))
        (there,), (back,) = self.pieces([(roads, 0, rows[-1]), (roads, rows[-1], 0)])
        self.assertEqual((there['at'][0], there['at'][-1], back['at']), (one[0], two[-1], there['at'][::-1]))
        k = there['at'].index(one[-1])
        self.assertEqual(there['at'][k + 1], two[0])
        self.assertEqual([m for m, _ in there['ways']], [0] * k + [OFFSET] + [0] * (len(two) - 1))
        self.assertEqual([m for m, _ in back['ways']], [AGAINST] * (len(two) - 1) + [OFFSET] + [AGAINST] * k)
        self.assertEqual((there['ways'][k][1], back['ways'][len(two) - 1][1]), (mid - 1, mid))    # the leg over it

    def test_what_a_cut_leaves_says_what_it_is(self):
        """A leg swum and walked back, then one on foot: past the first, nothing of it is left (aga_roadplan_legs.c holds
        every cut of every run against the place rows)."""
        rows = [(0, 2, 1, fr.fx.REVERSE | fr.fx.SWIM, fr.line(512, 0, 0, 0, 76, 128)),
                (0, 2, 3, 0, fr.line(512, 0, 1024, 0, 76, 128))]
        roads = Roads(self.tmp.name, 'swum', fr.stretches(['road_a'], rows, [3]))
        (there,), (back,) = self.pieces([(roads, 0, 2), (roads, 2, 0)])
        self.assertEqual([(p['stretch'], p['swim'], p['against'], p['begins']) for p in (there, back)],
                         [(0, 1, 1, [0, 4, 8]), (1, 1, 1, [0, 4, 8])])

    def test_what_is_no_run_or_does_not_read_is_refused(self):
        roads = Roads(self.tmp.name, 'refused', fr.stretches(*made([(0, 0), (3000, 0)], [(20000, 0), (23000, 0)])))
        end = next(k for k, p in enumerate(roads.places) if p['end'])
        past = len(roads.places)
        read, bad = T.WHY.index('READ'), T.WHY.index('PLACE_BAD')
        got = self.pieces([(roads, 0, 0), (roads, past, 0), (roads, past - 1, past), (roads, end, end + 1),
                           (roads, end + 1, end)])
        self.assertEqual([r[-1] for r in got], [read, read, read, bad, bad])
        # one sample of the first road moved: its cell's hash is not the row's any more
        data = bytearray(roads.st.read_bytes())
        data[-1] ^= 1
        roads.st.write_bytes(bytes(data))
        last = self.pieces([(roads, a, a + 1) for a in range(past - 1) if not roads.places[a]['end']])
        self.assertIn(bad, [r[-1] for r in last if not isinstance(r[-1], dict)])


def L_level(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5


if __name__ == '__main__':
    unittest.main()
