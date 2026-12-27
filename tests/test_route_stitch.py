# SPDX-License-Identifier: GPL-3.0-only
"""Where saved routes meet (tools/route_stitch.py, GOTO-VALIDATED-ROUTE-RECOVERY-77): the legs indexed in squares by
floor division, the closest points of two legs, a line two routes share stored once with both routes' points, a
crossing halfway along two long legs, a route end beside a leg, two drawings of one road side by side, two floors at
one spot kept apart, the gaps between groups searched in stages beyond the join radius, the walked evidence and
heights at an anchor, walked tracks; and the same fixtures through the older road network (route_network.py), which
joins point by point and looks for missing links from route ends only. Synthetic routes only."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import route_network  # noqa: E402
import route_stitch as S  # noqa: E402


def route(rid, points, where='EXTERIOR'):
    return {'id': rid, 'file': rid + '.awpoint', 'title': rid, 'from': 'From ' + rid, 'to': 'To ' + rid,
            'place': 'EXTERIOR' if where == 'EXTERIOR' else ['INTERIOR', where], 'where': where,
            'points': [list(p) for p in points], 'notes': [[] for _ in points], 'find': None}


def line(a, b, n, z=0):
    """N+1 points from A to B (level)."""
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n), z) for i in range(n + 1)]


def kinds(st):
    return sorted(c['kind'] for c in st.contacts)


class Geometry(unittest.TestCase):
    def test_squares_by_floor_division(self):
        b = S.Buckets(512)
        b.add('k', (-1, -1, 0), (-1, -1, 0), 0)
        self.assertEqual(list(b.cells), [(-1, -1)])
        b = S.Buckets(512)
        b.add('k', (-10, 5, 0), (10, 5, 0), 0)
        self.assertEqual(sorted(b.cells), [(-1, 0), (0, 0)])
        b = S.Buckets(512)
        b.add('k', (100, 100, 0), (100, 100, 0), 512)                  # grown by the radius: the squares round it
        self.assertEqual(len(b.cells), 9)
        self.assertEqual(b.near((-300, -300, 0), (-300, -300, 0)), {'k'})

    def test_closest_points_of_two_legs(self):
        d, s, t, crossing = S.closest((0, 0), (10, 0), (5, -5), (5, 5))
        self.assertEqual((d, s, t, crossing), (0.0, 0.5, 0.5, True))
        d, s, t, crossing = S.closest((0, 0), (10, 0), (12, 3), (20, 3))
        self.assertAlmostEqual(d, (4 + 9) ** 0.5)
        self.assertEqual((s, t, crossing), (1.0, 0.0, False))
        d, s, t, crossing = S.closest((0, 0), (10, 0), (5, 2), (15, 2))   # side by side
        self.assertEqual((round(d, 6), crossing), (2.0, False))
        d, s, t, crossing = S.closest((0, 0), (10, 0), (10, 0), (10, 9))   # touching at an end: no crossing
        self.assertEqual((d, crossing), (0.0, False))


class Contacts(unittest.TestCase):
    def test_a_shared_line_is_stored_once_with_both_routes_and_where_they_part(self):
        common = line((0, 0), (4000, 0), 8)
        a = route('r001', common + [(4500, 600, 0), (5000, 1200, 0)])
        b = route('r002', common + [(4500, -600, 0), (5000, -1200, 0)])
        st = S.Stitch([a, b])
        shared = [c for c in st.contacts if c['kind'] == 'shared']
        self.assertEqual(len(shared), 1)
        c = shared[0]
        self.assertEqual((c['way'], c['a_points'], c['b_points'], c['length']), ('forward', [1, 9], [1.0, 9.0], 4000))
        self.assertEqual(c['parts'], ['after point 9'])
        self.assertEqual(kinds(st), ['shared'])                         # the parting is no second contact
        self.assertEqual(c['directions'], {'r001>r002': 'unverified', 'r002>r001': 'unverified'})
        back = S.Stitch([a, route('r002', list(reversed(common)))])
        self.assertEqual([(x['kind'], x['way']) for x in back.contacts], [('shared', 'reversed')])
        # the older network: one join per point, the line it shares not named as one
        old = route_network.Network([a, b])
        self.assertEqual(sorted({j['kind'] for j in old.joins}), ['point'])
        self.assertEqual(len(old.joins), 9)

    def test_a_crossing_halfway_along_two_long_legs(self):
        a = route('r001', [(-3000, -100, 0), (3000, 100, 0)])
        b = route('r002', [(-200, -4000, 0), (200, 4000, 0)])
        st = S.Stitch([a, b])
        self.assertEqual(kinds(st), ['crossing'])
        c = st.contacts[0]
        self.assertEqual((c['a']['at']['leg'], c['b']['at']['leg']), (1, 1))
        self.assertAlmostEqual(c['a']['at']['share'], 0.5, places=3)
        self.assertEqual(c['units'], 0.0)
        self.assertEqual([round(v, 2) for v in c['a']['point'][:2]], [0.0, 0.0])
        self.assertEqual(c['layer'], 'one')
        self.assertEqual(len(st.groups), 1)

    def test_a_route_end_beside_a_leg(self):
        a = route('r001', [(0, 0, 0), (4000, 0, 0)])
        b = route('r002', [(2000, 100, 0), (2000, 3000, 0)])
        st = S.Stitch([a, b])
        self.assertEqual(kinds(st), ['end'])
        c = st.contacts[0]
        self.assertEqual((c['ends'], c['units'], c['b']['at'], c['a']['at']['leg']), (['b'], 100.0, {'point': 1}, 1))

    def test_two_drawings_of_one_road_side_by_side_and_criss_crossing(self):
        a = route('r001', line((0, 0), (3000, 0), 6))
        b = route('r002', line((0, 120), (3000, 120), 6))
        st = S.Stitch([a, b])
        self.assertEqual(kinds(st), ['parallel'])
        self.assertEqual(st.contacts[0]['units'], 120.0)
        zig = [(x * 250, (30 if i % 2 else -30), 0) for i, x in enumerate(range(13))]
        st = S.Stitch([a, route('r002', list(reversed(zig)))])
        self.assertEqual(kinds(st), ['overlap'])
        c = st.contacts[0]
        self.assertEqual(c['way'], 'reversed')
        self.assertGreater(len(c['inside']), 3)
        self.assertEqual(c['kind'], 'overlap')

    def test_two_floors_at_one_spot_stay_apart(self):
        road = route('r001', [(-2000, 0, 0), (2000, 0, 0)])
        bridge = route('r002', [(0, -2000, 300), (0, 2000, 300)])
        st = S.Stitch([road, bridge])
        self.assertEqual([(c['kind'], c['layer'], c['rise']) for c in st.contacts], [('crossing', 'another', 300.0)])
        self.assertEqual(len(st.groups), 2)                              # a shared XY joins nothing
        st = S.Stitch([road, route('r002', [(0, -2000, 20), (0, 2000, 20)])])
        self.assertEqual(st.contacts[0]['layer'], 'one')

    def test_another_place_meets_nothing(self):
        a = route('r001', [(0, 0, 0), (1000, 0, 0)])
        b = route('r002', [(0, 0, 0), (1000, 0, 0)], where='INTERIOR "a room"')
        self.assertEqual(S.Stitch([a, b]).contacts, [])


class Gaps(unittest.TestCase):
    def test_gaps_between_groups_by_stage_beyond_the_join_radius_mid_leg_included(self):
        a = route('r001', line((-3000, 0), (3000, 0), 6))
        b = route('r002', line((-3000, 700), (3000, 700), 6))           # never nearer than 700
        far = route('r003', [(0, 9000, 0), (100, 9000, 0)])
        st = S.Stitch([a, b, far])
        self.assertEqual(st.contacts, [])
        self.assertEqual(len(st.groups), 3)
        self.assertEqual(len(st.gaps), S.GAP_PAIRS)
        self.assertEqual({(g['stage'], g['units']) for g in st.gaps}, {(1024.0, 700.0)})
        spots = [g['a']['point'] for g in st.gaps]
        self.assertTrue(all(S.level(p, q) >= S.GAP_SPACING for i, p in enumerate(spots) for q in spots[i + 1:]))
        self.assertFalse(any('r003' in (g['a']['route'], g['b']['route']) for g in st.gaps))   # beyond 2048
        self.assertTrue(all(set(g['directions'].values()) == {'unverified'} for g in st.gaps))
        one = route('r001', [(-3000, 0, 0), (3000, 0, 0)])
        mid = route('r002', [(-3000, 1500, 0), (0, 600, 0), (3000, 1500, 0)])   # nearest at its middle point
        st = S.Stitch([one, mid])
        g = min(st.gaps, key=lambda x: x['units'])
        self.assertEqual((g['units'], g['stage'], g['a']['at']), (600.0, 1024.0, {'leg': 1, 'share': 0.5}))
        old = route_network.Network([one, mid])                          # route ends only: 1436 at the nearest
        self.assertGreater(min(m['units'] for m in old.near_misses()), 1400)


class Evidence(unittest.TestCase):
    def spans(self, route_id, legs, path_of, grade='validated'):
        return {'walks': [{'route': route_id, 'revision': 'current', 'run': 'runs/r1', 'range': [1, 9],
                           'spans': [{'from': k, 'to': k + 1, 'direction': 'forward', 'grade': grade,
                                      'where': 'Exterior', 'path': path_of(k)} for k in legs]}]}

    def test_the_walked_height_and_evidence_at_an_anchor(self):
        a = route('r001', [(0, 0, 0), (1000, 0, 0), (2000, 0, 0)])
        b = route('r002', [(1000, 100, 0), (1000, 3000, 0)])
        doc = self.spans('r001', [2], lambda k: [[1000, 0, 76], [1500, 0, 76], [2000, 0, 76]])
        st = S.Stitch([a, b], doc, tracks=False)
        c = st.contacts[0]
        self.assertEqual((c['a']['z'], c['a']['z_from'], c['b']['z_from']), (76, 'walked', 'drawn'))
        self.assertEqual(c['a']['evidence']['walked'], {'forward': {'validated': 1}})
        self.assertEqual(c['b']['evidence']['source'], 'drawn only')
        self.assertEqual((c['rise'], c['layer']), (0.0, 'one'))           # the origin above the drawn ground
        doc = self.spans('r001', [1], lambda k: [[0, 0, 500], [0, 10, 500], [1000, 0, 500]])
        c = S.Stitch([a, route('r002', [(0, 100, 0), (0, 3000, 0)])], doc, tracks=False).contacts[0]
        self.assertEqual(c['a']['at'], {'point': 1})
        self.assertEqual(c['a']['z_from'], 'drawn')                       # the placement spot is no walked height
        self.assertEqual(c['a']['evidence']['walked'], {'forward': {'validated': 1}})

    def test_a_walked_track_finds_what_the_drawing_does_not_and_confirms_what_it_does(self):
        a = route('r001', [(0, 0, 0), (3000, 0, 0)])
        b = route('r002', [(1500, 600, 0), (1500, 3000, 0)])           # 600 from the drawn line
        track = [[0, 0, 76], [700, 200, 76], [1500, 450, 76], [2300, 200, 76], [3000, 0, 76]]
        doc = self.spans('r001', [1], lambda k: track)
        st = S.Stitch([a, b], doc)
        self.assertEqual([c['found_on'] for c in st.contacts], ['walked'])
        c = st.contacts[0]
        self.assertEqual(c['kind'], 'end')
        tr = c['a'] if c['a']['kind'] == 'track' else c['b']
        self.assertEqual((tr['line'], tr['evidence']['source']), ('track:r001:runs/r1:1-2', 'walked track'))
        self.assertEqual(len(st.groups), 1)
        d = route('r003', [(1500, -100, 0), (1500, -3000, 0)])          # an end the drawing meets
        doc = self.spans('r001', [1], lambda k: [[0, 0, 76], [700, -30, 76], [1500, -60, 76], [3000, 0, 76]])
        st = S.Stitch([a, d], doc)
        self.assertEqual([x['found_on'] for x in st.contacts], ['drawn'])   # the track confirms it, no second one
        self.assertEqual(st.contacts[0]['walked_tracks'], ['track:r001:runs/r1:1-2'])

    def test_the_file_and_the_report(self):
        a = route('r001', [(-3000, -100, 0), (3000, 100, 0)])
        b = route('r002', [(-200, -4000, 0), (200, 4000, 0)])
        st = S.Stitch([a, b])
        doc = st.to_json()
        self.assertEqual(doc['format'], S.FORMAT)
        self.assertEqual(doc['radii']['stages'], [256.0, 512.0, 1024.0, 2048.0])
        self.assertEqual([r['group'] for r in doc['routes']], [0, 0])
        json.dumps(doc)
        text = '\n'.join(S.report_lines(st))
        self.assertIn('1 contacts (crossing drawn 1)', text)
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(S.main([str(Path(tmp) / 'none')]), 2)


def walked(rid, points, grade='validated', z=76, legs=None):
    """A spans file's walk of route RID drawn at POINTS: one span per leg (LEGS, 1-based; all by default), its path
    sampled every 250 units at height Z, the placement first."""
    spans = []
    for k in legs or range(1, len(points)):
        a, b = points[k - 1], points[k]
        n = max(1, int(S.level(a, b) // 250))
        path = [[a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, z] for i in range(n + 1)]
        spans.append({'from': k, 'to': k + 1, 'direction': 'forward', 'grade': grade, 'where': 'Exterior',
                      'path': path})
    return {'route': rid, 'revision': 'current', 'run': 'runs/' + rid, 'range': [1, len(points)], 'spans': spans}


class Verified(unittest.TestCase):
    """The verified graph beside the candidate one: only walked, directional connections join it."""
    A = line((-3000, 0), (3000, 0), 6)
    B = line((500, -2500), (500, 3500), 6)                            # crosses A halfway along a leg of each

    def stitch(self, *walks, b=None):
        return S.Stitch([route('r001', self.A), route('r002', b or self.B)], {'walks': list(walks)}, tracks=False)

    def test_two_routes_joined_only_by_a_drawn_contact_still_have_a_gap(self):
        st = self.stitch()
        self.assertEqual(kinds(st), ['crossing'])
        self.assertEqual(len(st.groups), 1)                              # the candidate graph joins them
        self.assertEqual(st.gaps, [])
        self.assertEqual(len(st.verified_groups), 2)                     # nothing walked: the verified graph does not
        g = [x for x in st.verified_gaps if x['units'] == 0.0]
        self.assertEqual(len(g), 1)
        self.assertEqual((g[0]['contact'], g[0]['hidden'], g[0]['stage']), (st.contacts[0]['id'], True, 256.0))
        self.assertEqual((st.needed, st.apart), ([g[0]['id']], [['r001', 'r002']]))   # that contact is to be walked
        self.assertEqual(st.to_json()['verified']['gaps'], st.verified_gaps)
        self.assertIn('HIDDEN by the candidate graph', '\n'.join(S.report_lines(st)))
        # one of the two walked through the crossing: still a gap
        st = self.stitch(walked('r001', self.A))
        self.assertEqual(len(st.verified_groups), 2)
        self.assertEqual(st.meetings, [])

    def test_two_walks_through_the_crossing_join_both_ways(self):
        st = self.stitch(walked('r001', self.A), walked('r002', self.B))
        self.assertEqual(len(st.meetings), 1)
        m = st.meetings[0]
        self.assertEqual(m['directions'], {'r001>r002': 'verified', 'r002>r001': 'verified'})
        self.assertEqual((m['units'], m['rise'], m['point'][:2]), (0.0, 0.0, [500.0, 0.0]))
        self.assertEqual((m['a']['at'], m['contacts']), ({'leg': 4, 'share': 0.5, 'units': 0.0},
                                                         [st.contacts[0]['id']]))
        self.assertEqual(st.contacts[0]['directions'], {'r001>r002': 'verified', 'r002>r001': 'verified'})
        self.assertEqual(len(st.verified_groups), 1)
        self.assertEqual(st.verified_gaps, [])

    def test_assisted_spans_verify_nothing(self):
        st = self.stitch(walked('r001', self.A), walked('r002', self.B, grade='assisted'))
        self.assertEqual((st.meetings, len(st.verified_groups)), ([], 2))

    def test_another_height_is_no_meeting(self):
        st = self.stitch(walked('r001', self.A), walked('r002', self.B, z=376))
        self.assertEqual((st.meetings, len(st.verified_groups)), ([], 2))

    def test_a_walk_that_ends_at_the_other_verifies_one_way(self):
        stem = line((500, 3000), (500, 0), 3)                            # r002 ends on r001's leg
        st = self.stitch(walked('r001', self.A), walked('r002', stem), b=stem)
        m = st.meetings[0]
        self.assertEqual(m['directions'], {'r001>r002': 'not shown', 'r002>r001': 'verified'})
        self.assertEqual(st.contacts[0]['directions'], {'r001>r002': 'unverified', 'r002>r001': 'verified'})
        self.assertEqual(len(st.verified_groups), 1)
        # r002's validated walk began at r001's line (its first leg only assisted): from r001 onto r002, never back
        out = [(500, -1000, 0), (500, 0, 0), (500, 1000, 0), (500, 2000, 0)]
        w = walked('r002', out)
        w['spans'][0]['grade'] = 'assisted'
        st = self.stitch(walked('r001', self.A), w, b=out)
        self.assertEqual(st.meetings[0]['directions'], {'r001>r002': 'verified', 'r002>r001': 'not shown'})

    def test_the_placement_spot_verifies_nothing(self):
        # r002's walk starts where the session placed him, on r001's line: its first samples are left out
        out = line((500, 0), (500, 3000), 3)
        st = self.stitch(walked('r001', self.A), walked('r002', out), b=out)
        self.assertEqual(st.meetings, [])
        self.assertEqual(len(st.verified_groups), 2)


if __name__ == '__main__':
    unittest.main()
