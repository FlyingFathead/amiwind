# SPDX-License-Identifier: GPL-3.0-only
"""The routes a way over the roads uses, by name (engine/aga/src/aw_roadplan_rules.c AW_VRNamesNext,
WALK-STUCK-NEAREST-ROAD-77), run natively (tests/aga_roadplan_names.c) and held against the two tables read whole here: every
leg of the way in its order, in the direction it is gone, once; the legs that follow each other on one route as one part, with
what the way is long there; a leg gone the other way than its walk went said to be so; every join with its length. The made
roads, the repository's own roads with the names of its route files, and tables that are damaged."""
import itertools
import math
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
import test_route_road_plan as plans  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
CELLS, BUFFER = 12288, 4096             # a cell's bytes at most, and what the rows round it take of a frame's reads
Roads = plans.Roads


def built(folder, name, rules=None):
    """the native half, with RULES for the planner's own file when given"""
    out, own = Path(folder) / name, SRC / 'aw_roadplan_rules.c'
    if rules is not None:
        own = Path(folder) / (name + '.c')
        own.write_text(rules, encoding='latin-1')
    subprocess.run(['cc', '-std=gnu89', '-O1', '-g', '-Wall', '-Werror', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-U_FORTIFY_SOURCE', '-I' + str(SRC),
                    str(ROOT / 'tests' / 'aga_roadplan_names.c'), str(own), str(SRC / 'aw_routenet_rules.c'),
                    '-Wl,--wrap=fread', '-lm', '-o', str(out)], check=True)
    return out


class Told(unittest.TestCase):
    """What runs the engine's half."""
    @classmethod
    def setUpClass(cls):
        if os.name == 'nt' or not shutil.which('cc'):
            raise unittest.SkipTest('native fixtures run on Linux with a host C compiler, including the Docker gate')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.program = built(cls.tmp.name, 'names')

    def told(self, asks, program=None):
        """[(parts, calls, most bytes read in one)] of ASKS (roads, runs); (parts, why) for tables refused"""
        path = Path(self.tmp.name) / 'asks.txt'
        path.write_text(''.join('%s %s %d %s\n' % (r.path, r.st, len(runs), ' '.join('%d %d' % x for x in runs))
                                for r, runs in asks), encoding='ascii')
        got = subprocess.run([str(program or self.program), str(path)], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        out, parts = [], []
        for line in got.stdout.splitlines():
            kind, *v = line.split()
            if kind == 'JOIN':
                parts.append(('JOIN', float(v[0])))
            elif kind == 'ROAD':
                parts.append((v[0], int(v[1]), int(v[2]), bool(int(v[3])), int(v[4])))
            else:
                out.append((parts, *map(int, v)))
                parts = []
        self.assertEqual(len(out), len(asks))
        return out

    def expected(self, roads, stretches, names, runs):
        """the same parts from the tables read whole: leg by leg, then those that follow each other"""
        out = []
        for n, (a, b) in enumerate(runs):
            if n:
                x, y = roads.places[runs[n - 1][1]]['at'], roads.places[a]['at']
                out.append(('JOIN', math.hypot(y[0] - x[0], y[1] - x[1])))
            way, legs = 1 if b > a else -1, []
            for k in range(a, b, way):
                row = roads.places[min(k, k + way)]
                s = stretches[row['stretch']]
                against = row['back'] != (way < 0)
                leg = (s['to'], s['from']) if against else (s['from'], s['to'])
                legs.append((names[s['route']], against, leg, row['units']))
            # the legs of one direction together: a road is one route's legs that follow each other
            for (name, against), same in itertools.groupby(legs, lambda x: x[:2]):
                same = list(same)
                for x, y in zip(same, same[1:]):
                    self.assertTrue(x[2] == y[2] or x[2][1] == y[2][0], (x, y))
                out.append((name, same[0][2][0], same[-1][2][1], against, sum(x[3] for x in same)))
        return out

    def held(self, roads, ways, program=None):
        stretches, tab = T.stretches_of(L.read_table(roads.st.read_bytes())), L.read_table(roads.st.read_bytes())
        names = [r['name'] for r in tab['routes']]
        got = self.told([(roads, runs) for runs in ways], program)
        for runs, (parts, calls, most) in zip(ways, got):
            want = self.expected(roads, stretches, names, runs)
            self.assertEqual(len(parts), len(want), runs)
            for part, other in zip(parts, want):
                if part[0] == other[0] == 'JOIN':
                    self.assertAlmostEqual(part[1], other[1], delta=.1, msg=runs)
                else:
                    self.assertEqual(part, other, runs)
            self.assertLessEqual(most, 9 * CELLS + BUFFER)
            self.assertLessEqual(calls, sum(abs(b - a) for a, b in runs) / 48 + 3 * len(parts) + 2)
        return got

    def ways(self, roads, count, seed):
        """runs of no plan's: along any chain, whole or in part, either way, and several after each other"""
        ends, first, rng = [k for k, p in enumerate(roads.places) if p['end']], 0, random.Random(seed)
        chains = []
        for e in ends:
            chains.append((first, e))
            first = e + 1
        out = [[c] for c in chains] + [[c[::-1]] for c in chains]
        for _ in range(count):
            runs = []
            for a, b in rng.sample(chains, min(len(chains), rng.randint(1, 5))):
                x, y = sorted((rng.randint(a, b), rng.randint(a, b)))
                runs.append(rng.choice(((x, y), (y, x))))
            out.append(runs)
        return out


class MadeRoads(Told):
    def test_a_way_worked_out_by_hand(self):
        """The made roads: road_a's first two legs, over to road_b and on; back again, against both their walks."""
        roads = Roads(self.tmp.name, 'by_hand', fr.stretches())
        at = {(fr.ROUTES[fr.STRETCHES[p['stretch']][0]], p['at'][0] - fr.HERE[0], p['at'][1] - fr.HERE[1]): k
              for k, p in enumerate(roads.places)}

        def row(name, x, y):
            return min((k for k in at if k[0] == name), key=lambda k: math.hypot(k[1] - x, k[2] - y))
        a0, a2, b0 = (at[row(*spot)] for spot in (('road_a', 0, 0), ('road_a', 2000, 0), ('road_b', 2000, 200)))
        end = next(k for k in range(b0, len(roads.places)) if roads.places[k]['end'])
        (there, *_), (back, *_), (none, *_), (spot, *_) = self.told([
            (roads, [(a0, a2), (b0, end)]), (roads, [(b0 + 1, b0), (a2, a0)]), (roads, []), (roads, [(a2, a2), (b0, b0)])])
        join = there[1][1]
        self.assertAlmostEqual(join, 200, delta=16)         # between two place rows, each to the nearest 16
        self.assertEqual(there, [('road_a', 1, 3, False, 2000), ('JOIN', join), ('road_b', 1, 3, False, 1200)])
        self.assertEqual(back, [('road_b', 2, 1, True, roads.places[b0]['units']), ('JOIN', join), ('road_a', 3, 1, True, 2000)])
        self.assertEqual((none, spot), ([], [('JOIN', join)]))

    def mixed(self, name):
        """one road of five legs, the third and the fourth walked back only, and one beside its end"""
        def leg(k):
            return fr.line(1000 * k, 0, 1000 * (k + 1), 0)
        rows = [(0, k + 1, k + 2, 0, leg(k)) if k not in (2, 3) else (0, k + 2, k + 1, fr.fx.REVERSE, leg(k)[::-1])
                for k in range(5)] + [(1, 1, 2, 0, fr.line(5000, 200, 5000, 1200))]
        return Roads(self.tmp.name, name, fr.stretches(['road_a', 'road_b'], rows, [6, 2]))

    def test_the_legs_walked_the_other_way_are_a_part_of_their_own(self):
        roads = self.mixed('mixed')
        end = next(k for k, p in enumerate(roads.places) if p['end'])
        (there, *_), (back, *_), (part, *_) = self.told([(roads, [(0, end)]), (roads, [(end, 0)]), (roads, [(3, 2)])])
        self.assertEqual(there, [('road_a', 1, 3, False, 2000), ('road_a', 3, 5, True, 2000), ('road_a', 5, 6, False, 1000)])
        self.assertEqual(back, [('road_a', 6, 5, True, 1000), ('road_a', 5, 3, False, 2000), ('road_a', 3, 1, True, 2000)])
        self.assertEqual(part, [('road_a', 4, 3, False, 1000)])

    def test_any_way_over_the_made_roads(self):
        small, large = Roads(self.tmp.name, 'small', fr.stretches()), Roads(self.tmp.name, 'large', fr.large()[0])
        self.held(small, self.ways(small, 200, 1))
        got = self.held(large, self.ways(large, 100, 2))
        self.assertTrue(any(p[3] for parts, *_ in got for p in parts if p[0] != 'JOIN'))

    def test_a_wrong_name_is_seen(self):
        """What holds the parts together, taken out one at a time: the test above sees each."""
        text = (SRC / 'aw_roadplan_rules.c').read_text(encoding='latin-1')
        small, mixed = Roads(self.tmp.name, 'seen', fr.stretches()), self.mixed('seen_mixed')
        ways = [(small, self.ways(small, 200, 1)), (mixed, self.ways(mixed, 50, 1))]
        for n, (old, new) in enumerate([
                ('g->from=against?n->to:n->from;', 'g->from=n->from;'),
                ('g->to=g->against?n->from:n->to;', 'g->to=n->to;'),
                ('against=((a.flags&AW_VR_BACK)!=0)!=back;', 'against=back;'),
                ('if(n->gathered && g->against!=against){n->ends=1;return AW_VR_MORE;}', ''),
                ('g->units+=(float)a.units;', 'g->units=(float)a.units;'),
                ('low=n->k-back; ', 'low=n->k; '),
                ('n->last=low;', 'n->last=n->k;'),
                ('if(n->known && n->stretch==q->stretch)return 1;', 'if(n->known)return 1;')]):
            self.assertEqual(text.count(old), 1, old)
            with self.subTest(old):
                other = built(self.tmp.name, 'other_%d' % n, text.replace(old, new))
                with self.assertRaises(AssertionError):
                    for roads, runs in ways:
                        self.held(roads, runs, other)

    def test_tables_that_are_damaged_name_nothing(self):
        roads = Roads(self.tmp.name, 'damaged', fr.stretches())
        data = bytearray(roads.st.read_bytes())
        tab = L.read_table(bytes(data))
        cell = next(c for c in tab['cells'] for p in c['pieces'] if p['stretch'] == roads.places[0]['stretch'])
        data[cell['at'] + 20] ^= 1                          # a sample: the cell's hash no longer holds
        roads.st.write_bytes(bytes(data))
        self.assertEqual(self.told([(roads, [(0, 1)])]), [([], T.WHY.index('PLACE_BAD'))])


@unittest.skipUnless((ROOT / 'config' / L.DIGEST).is_file(), 'the repository digest')
class TheRepositorysRoads(Told):
    """Whatever walks the digest holds: no count of them, no name fixed here."""

    def test_the_plans_over_them_are_told_by_their_routes(self):
        """Plans from anywhere to anywhere on its roads, told leg by leg; every point is one of the route named."""
        roads = Roads(self.tmp.name, 'real', L.table_of_digest((ROOT / 'config' / L.DIGEST).read_bytes())[0])
        plans.Plans.setUpClass.__func__(Planner)
        self.addCleanup(Planner.doClassCleanups)
        rng, spots = random.Random(5), [p['at'] for p in roads.places]
        asks = [(roads, rng.choice(spots), rng.choice(spots), (), []) for _ in range(60)]
        ways = [r['runs'] for r in Planner().ask(asks) if r['way'] == plans.ROAD]
        self.assertTrue(ways)
        got = self.held(roads, ways + self.ways(roads, 60, 3))
        points = {r['name']: r['points'] for r in L.read_table(roads.st.read_bytes())['routes']}
        for parts, *_ in got:
            for name, *rest in parts:
                if name != 'JOIN':
                    self.assertTrue(1 <= min(rest[:2]) and max(rest[:2]) <= points[name], (name, rest))
        self.assertTrue(any(len([p for p in parts if p[0] != 'JOIN']) > 1 for parts, *_ in got[:len(ways)]))


class Planner(plans.Plans):
    """the planner's own bench, asked from here"""
    def runTest(self):
        """no test of its own"""


if __name__ == '__main__':
    unittest.main()
