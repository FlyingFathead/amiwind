# SPDX-License-Identifier: GPL-3.0-only
"""Which walked samples feed the recovery's network (tools/route_samples.py, GOTO-VALIDATED-ROUTE-RECOVERY-77): only
validated spans, assisted ones kept apart, the placement left out, one walk per leg (the newest), samples at least 64
apart with every credited point kept, the pieces of a stretch across a cell border (negative cells by floor
division), the counts per cell, and the lookup round a stall: another floor passed over, a stretch that ends there
passed over, the exit nearest the point owed. Synthetic walks only."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import route_samples as S  # noqa: E402


def walk(rid, points, grade='validated', z=76, started='2026-12-26 12:00', step=50, first=1, surface='GROUND'):
    """A spans file's walk of RID through POINTS (point FIRST, FIRST+1 ...), sampled every STEP units at height Z."""
    spans = []
    for k in range(len(points) - 1):
        a, b = points[k], points[k + 1]
        n = max(1, int(S.level(a, b) // step))
        path = [[a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, z] for i in range(n + 1)]
        spans.append({'from': first + k, 'to': first + k + 1, 'direction': 'forward', 'grade': grade,
                      'where': 'Exterior', 'path': path, 'mode': ['running'], 'surface': surface})
    return {'route': rid, 'revision': 'current', 'run': 'runs/%s/%s' % (rid, started), 'started': started,
            'range': [first, first + len(points) - 1], 'spans': spans}


ROAD = [(1000, 1000), (2000, 1000), (3000, 1000), (4000, 1000)]


class Stretches(unittest.TestCase):
    def test_validated_only_and_the_placement_left_out(self):
        sel = S.select({'walks': [walk('r001', ROAD), walk('r002', ROAD, grade='assisted')]})
        sts = sel['stretches']
        self.assertEqual([(s['route'], s['from'], s['to'], s['legs']) for s in sts], [('r001', 1, 4, 3)])
        st = sts[0]
        self.assertGreater(S.level(st['samples'][0], ROAD[0]), S.PLACED)    # the placement spot is setup
        self.assertEqual([m[0] for m in st['marks']], [2, 3, 4])            # no mark for the placed first point
        self.assertEqual(st['samples'][st['marks'][0][1]][:2], [2000.0, 1000.0])
        gaps = [S.level(a, b) for a, b in zip(st['samples'], st['samples'][1:])]
        self.assertTrue(all(g >= S.SPACING - 1e-6 for g in gaps[:-1]))
        self.assertEqual(st['conditions'], S.CONDITIONS['running'])
        self.assertEqual([(s['route'], s['from'], s['to']) for s in sel['assisted']['stretches']], [('r002', 1, 4)])
        self.assertNotIn('r002', {s['route'] for s in sts})

    def test_one_walk_per_leg_the_newest(self):
        old = walk('r001', ROAD, started='2026-12-26 10:00', z=70)
        new = walk('r001', ROAD[:3], started='2026-12-26 12:00', z=80)
        sts = S.stretches({'walks': [old, new]})
        got = sorted((s['from'], s['to'], s['samples'][-1][2]) for s in sts)
        self.assertEqual(got, [(1, 3, 80.0), (3, 4, 70.0)])                 # the older one only where the newer is not

    def test_an_assisted_span_ends_a_stretch_and_the_next_one_keeps_its_first_point(self):
        w = walk('r001', ROAD + [(5000, 1000)])
        w['spans'][1]['grade'] = 'assisted'
        sts = S.stretches({'walks': [w]})
        self.assertEqual([(s['from'], s['to']) for s in sts], [(1, 2), (3, 5)])
        self.assertEqual(sts[1]['marks'][0][:2], [3, 0])
        self.assertEqual(sts[1]['marks'][-1][2], S.CONDITIONS['running'])

    def test_wading_is_a_walked_condition(self):
        sts = S.stretches({'walks': [walk('r001', ROAD, surface='WADING')]})
        self.assertEqual(sts[0]['conditions'], S.CONDITIONS['running'] | S.CONDITIONS['wading'])
        self.assertEqual(S.words_of(sts[0]['conditions']), ['running', 'wading'])


class Cells(unittest.TestCase):
    def test_a_stretch_across_a_cell_border_and_negative_cells(self):
        line = [(-9000, -100), (-7000, -100), (-5000, -100)]                 # cells -2,-1 and -1,-1
        sel = S.select({'walks': [walk('r001', line)]})
        cells = {tuple(c['cell']): c['pieces'] for c in sel['cells']}
        self.assertEqual(sorted(cells), [(-2, -1), (-1, -1)])
        s = sel['stretches'][0]['samples']
        (k1, a1, n1), = cells[(-2, -1)]
        (k2, a2, n2), = cells[(-1, -1)]
        self.assertGreater(s[a1 + n1 - 1][0], -8192)                         # one sample over the border, each side
        self.assertLess(s[a1 + n1 - 2][0], -8192)
        self.assertLess(s[a2][0], -8192)
        self.assertGreater(s[a2 + 1][0], -8192)
        c = sel['counts']
        self.assertEqual(c['stored_samples'], len(s) + 2)
        self.assertEqual(c['sample_bytes'], c['stored_samples'] * S.SAMPLE_BYTES)
        self.assertEqual(c['per_cell']['-2,-1']['samples'], n1)
        self.assertEqual(c['busiest_block']['samples'], c['stored_samples'])

    def test_the_busiest_cell(self):
        sel = S.select({'walks': [walk('r001', ROAD), walk('r002', [(1000, 2000), (20000, 2000)])]})
        c = sel['counts']
        self.assertEqual(c['busiest_cell']['cell'], [0, 0])
        self.assertEqual(c['busiest_cell']['stretches'], 2)
        self.assertEqual(c['routes'], 2)


class Near(unittest.TestCase):
    def setUp(self):
        # r006 walked the whole road; a walk stalled beside it at point 3's height
        self.sel = S.select({'walks': [
            walk('r006', ROAD + [(5000, 1000)]),
            walk('r007', [(2500, 0), (2500, 950)], z=376),                  # a bridge over it: another floor
            walk('r008', [(2500, 2000), (2500, 1100)], first=2)]})          # a road that ends beside it

    def test_the_stretch_that_leads_on_to_the_point_owed(self):
        got, passed = S.near(self.sel, [2500, 1150, 76], owed=[3000, 1000, 76])
        self.assertEqual(got[0]['route'], 'r006')
        self.assertLessEqual(got[0]['to_owed'], S.SPACING)
        self.assertEqual(got[0]['exit_mark'], 3)
        whys = {(p['route'], p['why'][:10]) for p in passed}
        self.assertIn(('r007', 'another fl'), whys)
        self.assertIn(('r008', 'the stretc'), whys)

    def test_a_far_entry_across_unknown_ground_does_not_beat_a_near_one(self):
        # the stall 30 beside a road (as r005's at its point 63 beside r006's): the straight line to a sample 500 on
        # is a little shorter than stepping onto the road and walking there, but it crosses unknown ground
        sel = S.select({'walks': [walk('r009', [(0, 0), (2000, 0), (3000, 0)])]})
        got, _ = S.near(sel, [500, 30, 76], owed=[3000, 100, 76])
        self.assertLess(got[0]['units'], 64)
        self.assertEqual(got[0]['exit_mark'], 3)
        unweighted = min(S.level([500, 30], p) + 3000 - p[0] for p in sel['stretches'][0]['samples'] if
                         S.level([500, 30], p) <= S.RADIUS)
        self.assertLess(unweighted, 30 + 2500)                               # without the weight the far one wins

    def test_nothing_near(self):
        got, _ = S.near(self.sel, [20000, 20000, 76])
        self.assertEqual(got, [])

    def test_the_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            spans = Path(tmp) / 'spans.json'
            spans.write_text(json.dumps({'walks': [walk('r006', ROAD)]}), encoding='utf-8')
            out = Path(tmp) / 'samples.json'
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(S.main(['select', str(spans), '--out', str(out)]), 0)
                self.assertEqual(S.main(['near', str(out), '2500', '1000', '76']), 0)
                self.assertEqual(S.main(['near', str(out), '20000', '1000', '76']), 1)
            self.assertIn('1 stretches of 1 routes', said.getvalue())
            self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['format'], S.FORMAT)
            (Path(tmp) / 'other.json').write_text('{"format": "x"}', encoding='utf-8')
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(S.main(['near', str(Path(tmp) / 'none'), '0', '0', '0']), 2)
                self.assertEqual(S.main(['near', str(Path(tmp) / 'other.json'), '0', '0', '0']), 2)


if __name__ == '__main__':
    unittest.main()
