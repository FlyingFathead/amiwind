# SPDX-License-Identifier: GPL-3.0-only
"""tools/route_links.py: the walk of each direction of a junction (its approach on both sides, validated points as its
ends, the stretches labelled by their walked evidence), the offline checks on a traced ground (straight, detour, no
way, unknown ground), the engine's local route replay round a wall, the queue's order (the gaps, then per direction the
contact nearest a validated span; one that failed offline gives way to the next), the queue folder as the batch walker
reads it, the overlay's rows and the missing connections."""
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import awpoint  # noqa: E402
import route_links as L  # noqa: E402
import waypoint_index  # noqa: E402
from test_walk_route import Scene, wall  # noqa: E402


def route(rid, points):
    return {'id': rid, 'file': rid + '.awpoint', 'title': 'Route ' + rid, 'from': '', 'to': '', 'place': None,
            'where': 'Exterior', 'points': [list(p) for p in points], 'notes': [None] * len(points), 'find': None}


def anchor(rid, at, point, sample=None):
    return {'line': rid, 'route': rid, 'kind': 'route', 'at': at, 'point': list(point), 'drawn_z': point[2],
            'z': point[2] if sample is None else sample[2], 'z_from': 'drawn' if sample is None else 'walked',
            'evidence': {'walked': {} if sample is None else {'forward': {'validated': 1}},
                         'source': 'drawn only' if sample is None else 'walked',
                         'sample': None if sample is None else {'at': list(sample), 'units': 5.0}}}


def spans(route_id, legs, grade='validated', y=None):
    out = []
    for k in legs:
        out.append({'from': k, 'to': k + 1, 'direction': 'forward', 'grade': grade, 'path': []})
    return {'route': route_id, 'spans': out}


# A along x (points every 500 from 0 to 4000), B along y crossing it at 2250 0 mid-leg, C after A's end
A = route('r001', [(x, 0, 0) for x in range(0, 4001, 500)])
B = route('r002', [(2250, y, 0) for y in range(-2250, 1751, 500)])
C = route('r003', [(x, 0, 0) for x in range(4300, 7301, 500)])
CROSS = {'id': 'jcross', 'kind': 'crossing', 'layer': 'one', 'found_on': 'drawn', 'units': 0.0, 'rise': 0,
         'a': anchor('r001', {'leg': 5, 'share': 0.5}, (2250, 0, 0)),
         'b': anchor('r002', {'leg': 5, 'share': 0.5}, (2250, 0, 0))}
GAP = {'id': 'ggap', 'kind': 'gap', 'layer': 'one', 'units': 300.0, 'rise': 0, 'stage': 512.0, 'groups': [0, 1],
       'a': anchor('r001', {'point': 9}, (4000, 0, 0)), 'b': anchor('r003', {'point': 1}, (4300, 0, 0))}


def walked_doc():
    w1 = spans('r001', range(1, 5))
    w1['spans'][-1]['path'] = [[1900, 5, 76], [2100, 0, 76]]
    return {'walks': [w1, spans('r002', range(5, 9))]}


class Walks(unittest.TestCase):
    def setUp(self):
        self.routes = {r['id']: r for r in (A, B, C)}
        self.walked = L.Walked(walked_doc())

    def test_crossing_from_a_validated_point_to_one(self):
        w = L.build_walk(self.routes, CROSS, 'a', 'b', self.walked)
        self.assertEqual(w['marks'], ['r001 point 4', 'r001 point 5', 'the contact', 'r002 point 6', 'r002 point 7'])
        self.assertEqual([s['label'] for s in w['stretches']], ['walked', 'junction', 'junction', 'walked'])
        self.assertEqual(w['ends'], {'in': 'validated', 'out': 'validated'})
        self.assertEqual(w['senses'], {'r001': 'forward', 'r002': 'forward'})
        self.assertTrue(w['stretches'][2]['on_walked'])     # the turn onto r002's leg 5, which a validated walk passed

    def test_the_piece_of_a_walked_leg_up_to_the_contact(self):
        doc = walked_doc()
        doc['walks'][0]['spans'].append({'from': 5, 'to': 6, 'direction': 'forward', 'grade': 'validated',
                                         'path': []})
        w = L.build_walk(self.routes, CROSS, 'a', 'b', L.Walked(doc))
        self.assertEqual([s['label'] for s in w['stretches']], ['walked', 'walked', 'junction', 'walked'])

    def test_the_other_direction_drawn_only(self):
        w = L.build_walk(self.routes, CROSS, 'b', 'a', self.walked)
        self.assertEqual(w['marks'], ['r002 point 4', 'r002 point 5', 'the contact', 'r001 point 6', 'r001 point 7'])
        # r002's leg 5 (point 5 to 6) was walked: its piece up to the contact is walked too
        self.assertEqual([s['label'] for s in w['stretches']], ['drawn', 'walked', 'junction', 'drawn'])
        self.assertEqual(w['ends'], {'in': 'drawn only', 'out': 'drawn only'})

    def test_assisted_kept_apart(self):
        doc = {'walks': [spans('r002', range(1, 9), grade='assisted')]}
        w = L.build_walk(self.routes, CROSS, 'b', 'a', L.Walked(doc))
        self.assertEqual(w['stretches'][0]['label'], 'assisted')
        self.assertEqual(w['ends']['in'], 'drawn only')         # an assisted walk validates no point

    def test_gap_at_the_ends_both_senses(self):
        w = L.build_walk(self.routes, GAP, 'a', 'b', self.walked)
        # back to point 5, the first a validated walk reached (2000 back, within APPROACH_MOST)
        self.assertEqual(w['marks'], ['r001 point 5', 'r001 point 6', 'r001 point 7', 'r001 point 8',
                                      'the contact (r001 point 9)', 'the contact (r003 point 1)', 'r003 point 2',
                                      'r003 point 3'])
        self.assertEqual([s['label'] for s in w['stretches']],
                         ['drawn', 'drawn', 'drawn', 'junction', 'join', 'junction', 'drawn'])
        self.assertEqual(w['ends'], {'in': 'validated', 'out': 'drawn only'})
        back = L.build_walk(self.routes, GAP, 'b', 'a', self.walked)
        self.assertEqual(back['senses'], {'r003': 'reverse', 'r001': 'reverse'})
        self.assertEqual(back['marks'][0], 'r003 point 3')
        self.assertEqual(back['marks'][-1], 'r001 point 7')

    def test_walked_place_at_the_contact(self):
        c = dict(CROSS, a=anchor('r001', {'leg': 5, 'share': 0.5}, (2250, 0, 0), sample=(2262, 4, 80)))
        w = L.build_walk(self.routes, c, 'a', 'b', self.walked)
        self.assertEqual(w['walked_place'], (2262.0, 4.0, 80 - 76.0))


class Unloaded(Scene):
    """No baked frame east of EAST (map units)."""
    EAST = 1500 * 0.25

    def floor(self, point, drop):
        if point[0] > self.EAST:
            raise SystemExit('no frame')
        return Scene.floor(self, point, drop)

    def trace(self, s, e):
        if max(s[0], e[0]) > self.EAST:
            raise SystemExit('no frame')
        return Scene.trace(self, s, e)


def flat(x, y):
    return 0.0


def yard(cx):
    """Four walls closing a yard round CX 0 (original units)."""
    return [wall(cx - 200, -300, cx - 160, 300, 1), wall(cx + 160, -300, cx + 200, 300, 2),
            wall(cx - 200, -300, cx + 200, -260, 3), wall(cx - 200, 260, cx + 200, 300, 4)]


class Checks(unittest.TestCase):
    def check(self, scene, p, q):
        ck = L.Checker(scene, flat, margin=512)
        g, grid = ck.ground([p, q])
        return ck.stretch(g, grid, p, q)

    def test_straight(self):
        got = self.check(Scene(), [0, 0, 0], [600, 0, 0])
        self.assertEqual(got['check'], 'straight', got)

    def test_detour_round_a_wall(self):
        got = self.check(Scene(boxes=[wall(280, -200, 320, 200, 77)]), [0, 0, 0], [600, 0, 0])
        self.assertEqual(got['check'], 'detour', got)
        self.assertTrue(got['added'])
        self.assertTrue(all(abs(p[1]) > 200 or not 280 <= p[0] <= 320 for p in got['added']), got)
        self.assertIn('the straight line stops at', got['why'])

    def test_no_way_into_a_closed_yard(self):
        got = self.check(Scene(boxes=yard(600)), [0, 0, 0], [600, 0, 0])
        self.assertEqual(got['check'], 'no way', got)

    def test_unloaded_ground_is_unknown_never_a_pass(self):
        got = self.check(Unloaded(), [1000, 0, 0], [2000, 0, 0])
        self.assertEqual(got['check'], 'unknown', got)

    def walk(self, scene, labels, on_walked=False):
        pts = [[0, 0, 0], [600, 0, 0], [1200, 0, 0]]
        walk = {'points': pts, 'marks': ['p0', 'the contact', 'p2'], 'contact_in': 1,
                'stretches': [{'from': k, 'to': k + 1, 'label': lb} for k, lb in enumerate(labels)]}
        if on_walked:
            walk['stretches'][1]['on_walked'] = True
        ck = L.Checker(scene, flat, margin=512)
        ck.walk(walk)
        ck.control(walk)
        walk['verdict'] = L.verdict(walk)
        return walk

    def test_a_closed_turn_fails_where_the_model_agrees_with_the_walks(self):
        w = self.walk(Scene(boxes=yard(1200)), ['walked', 'junction'])
        self.assertEqual(w['stretches'][1]['check'], 'no way')
        self.assertEqual(w['controls'], {'checked': 1, 'no way': 0})
        self.assertEqual(w['verdict'], 'failed offline')

    def test_contradicted_on_a_leg_a_walk_passed(self):
        w = self.walk(Scene(boxes=yard(1200)), ['walked', 'junction'], on_walked=True)
        self.assertEqual(w['stretches'][1]['check'], 'contradicted')
        self.assertEqual(w['verdict'], 'unknown')

    def test_the_control_disagrees(self):
        w = self.walk(Scene(boxes=yard(1200) + yard(0)), ['walked', 'junction'])
        self.assertEqual(w['controls'], {'checked': 1, 'no way': 1})
        self.assertTrue(w['model_disagrees'])
        self.assertEqual(w['verdict'], 'unknown')

    def test_verdicts(self):
        def w(*checks, replay=None):
            return {'stretches': [dict(check=c, replay={'result': replay} if replay else None) for c in checks]}
        self.assertEqual(L.verdict(w('walked', 'straight', 'detour')), 'offline-checked')
        self.assertEqual(L.verdict(w('straight', 'unknown')), 'unknown')
        self.assertEqual(L.verdict(w('unknown', 'no way')), 'failed offline')
        self.assertEqual(L.verdict(w('straight', replay='not reached')), 'failed offline')


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class EngineReplay(unittest.TestCase):
    def test_round_a_wall_to_the_point_window(self):
        rp = L.Replay(Scene(boxes=[wall(280, -200, 320, 200, 77)]), ring=400.0)
        self.addCleanup(rp.close)
        self.assertAlmostEqual(rp.reach, max(1.2 * 7.32, L.reach_min()), places=3)
        got = rp.stretch([0, 0, 0], [600, 0, 0])
        self.assertEqual(got['result'], 'reached', got)
        self.assertGreater(got['probes'], 0)
        self.assertGreater(got['plans'], 0)


class FailOne:
    """A checker whose walks pass but those through FAIL (a contact point): failed offline."""
    replay = None

    def __init__(self, fail):
        self.fail = fail

    def walk(self, walk, replay=False):
        for s in walk['stretches']:
            s['check'] = 'walked' if s['label'] == 'walked' else 'straight'
        bad = walk['points'][walk['contact_in']][:2] == list(self.fail)
        walk['verdict'] = 'failed offline' if bad else 'offline-checked'
        return walk

    def control(self, walk):
        walk['controls'] = {'checked': 0, 'no way': 0}


def network():
    """Three groups: A+B (with two crossings of B and D), C (a gap 300 from A's end, stage 512), E far (a gap 900
    from C, stage 1024)."""
    D = route('r004', [(2750, y, 0) for y in range(-2250, 1751, 500)])
    E = route('r005', [(x, 1200, 0) for x in range(7800, 9801, 500)])
    cross2 = {'id': 'jcross2', 'kind': 'crossing', 'layer': 'one', 'found_on': 'drawn', 'units': 0.0, 'rise': 0,
              'a': anchor('r001', {'leg': 6, 'share': 0.5}, (2750, 0, 0)),
              'b': anchor('r004', {'leg': 5, 'share': 0.5}, (2750, 0, 0))}
    walked_cross = dict(CROSS, id='jwalked', a=anchor('r001', {'leg': 5, 'share': 0.5}, (2250, 0, 0), (2250, 0, 76)),
                        b=anchor('r002', {'leg': 5, 'share': 0.5}, (2250, 0, 0), (2250, 0, 76)))
    gap2 = {'id': 'gfar', 'kind': 'gap', 'layer': 'one', 'units': 900.0, 'rise': 0, 'stage': 1024.0,
            'groups': [1, 2], 'a': anchor('r003', {'point': 7}, (7300, 0, 0)),
            'b': anchor('r005', {'point': 1}, (7800, 1200, 0))}
    up = dict(CROSS, id='jup', layer='another')
    doc = {'format': 'aw-route-stitch-1', 'groups': [['r001', 'r002', 'r004'], ['r003'], ['r005']],
           'contacts': [CROSS, cross2, walked_cross, up], 'gaps': [gap2, GAP]}
    return [A, B, C, D, E], doc


class Queue(unittest.TestCase):
    def test_order_gaps_first_then_nearest_validated(self):
        routes, doc = network()
        lk = L.Links(routes, doc, L.Walked(walked_doc()))
        got = [(x['contact'], x['direction']) for x in lk.queue]
        self.assertEqual(got[:4], [('ggap', 'r001>r003'), ('ggap', 'r003>r001'), ('gfar', 'r003>r005'),
                                   ('gfar', 'r005>r003')])
        # per direction one contact: jcross nearer the walked samples than jcross2; jwalked has walked sides
        self.assertEqual(sorted(got[4:]), [('jcross', 'r001>r002'), ('jcross', 'r002>r001'), ('jcross2', 'r001>r004'),
                                           ('jcross2', 'r004>r001')])
        self.assertNotIn('jup', {x['contact'] for x in lk.links})      # another layer: never joined

    def test_then_the_connectors_the_verified_graph_needs(self):
        routes, doc = network()
        # r004 begins on r002's leg (an end contact: never in the drawn-only picks); the verified graph needs it, and
        # needs jcross, which the queue walks already in both directions
        start = {'id': 'jstart', 'kind': 'end', 'layer': 'one', 'found_on': 'drawn', 'units': 0.0, 'rise': 0,
                 'a': anchor('r002', {'leg': 3, 'share': 0.5}, (2250, -1000, 0)),
                 'b': anchor('r004', {'point': 1}, (2750, -2250, 0))}
        doc['contacts'].append(start)
        doc['verified'] = {'gaps': [{'id': 'gv1', 'contact': 'jstart'}, {'id': 'gv2', 'contact': 'jcross'},
                                    {'id': 'gv3', 'contact': None}], 'needed': ['gv1', 'gv2', 'gv3']}
        lk = L.Links(routes, doc, L.Walked(walked_doc()))
        tail = [(x['contact'], x['direction'], x['needed']) for x in lk.queue if x.get('needed')]
        self.assertEqual(tail, [('jstart', 'r002>r004', 'gv1'), ('jstart', 'r004>r002', 'gv1')])
        self.assertEqual([x['contact'] for x in lk.queue[-2:]], ['jstart', 'jstart'])      # after the picks
        self.assertEqual(lk.unbuilt, ['gv3'])
        self.assertIn('a connector the walks have not shown (verified gap gv1)', L.why_words(lk.queue[-1]))

    def test_a_failed_one_gives_way(self):
        routes, doc = network()
        twin = dict(CROSS, id='jtwin', a=anchor('r001', {'leg': 6, 'share': 0.1}, (2550, 0, 0)),
                    b=anchor('r002', {'leg': 6, 'share': 0.1}, (2550, 0, 0)))
        doc['contacts'].append(twin)
        lk = L.Links(routes, doc, L.Walked(walked_doc()), checker=FailOne((2250, 0)))
        picked = {x['direction']: x['contact'] for x in lk.queue if x['kind'] == 'crossing'}
        self.assertEqual(picked['r001>r002'], 'jtwin')
        self.assertIn('jcross', {x['contact'] for x in lk.skipped})

    def test_the_folder_as_the_batch_reads_it_and_the_overlay(self):
        routes, doc = network()
        lk = L.Links(routes, doc, L.Walked(walked_doc()), waiting={'ggap': 'ITEM-77'})
        with tempfile.TemporaryDirectory() as tmp:
            done = lk.write_queue(tmp)
            self.assertEqual(waypoint_index.check(tmp), [])
            for rid, name in done:
                w = awpoint.read((Path(tmp) / name).read_bytes())
                self.assertFalse(w.interior)
            rows = (Path(tmp) / L.QUEUE_LIST).read_text(encoding='utf-8').splitlines()
            self.assertEqual(rows[0], '# ' + '\t'.join(L.QUEUE_FIELDS))
            self.assertEqual(rows[1].split('\t')[:3], ['q001', 'r900001', done[0][1]])
            self.assertEqual(rows[1].split('\t')[8], 'ITEM-77')
            self.assertEqual([r['id'] for r in waypoint_index.read(tmp)][:2], ['r900001', 'r900002'])
            self.assertTrue(waypoint_index.generated(tmp))
            ov = lk.overlay(tmp)
            self.assertEqual(sum(r['status'] == 'drawn' for r in ov), 5)
            self.assertIn('awaiting a walk', {r['status'] for r in ov})
            self.assertIn('alternate', {r['status'] for r in ov})
            (Path(tmp) / 'walks.txt').write_text('# walks v1: id, passed|failed, build, run, UTC\n'
                                                 'r900001\tpassed\tdev3\trun1\t2026-12-26T18:00Z\n'
                                                 'r900002\tfailed\tdev3\trun1\t2026-12-26T18:05Z\n'
                                                 'r001\tpassed\tdev3\trun1\t2026-12-26T18:06Z\n', encoding='utf-8')
            ov = {r.get('queue'): r['status'] for r in lk.overlay(tmp) if r['kind'] == 'gap'}
            self.assertEqual(ov['q001'], 'selected')
            self.assertEqual(ov['q002'], 'failed')
            self.assertEqual(ov['q003'], 'awaiting a walk')     # a route id of the map credits no link

    def test_missing_connections_and_other_layer(self):
        routes, doc = network()
        doc['gaps'] = [GAP]                         # r005 joined by no gap
        lk = L.Links(routes, doc, L.Walked(walked_doc()))
        miss = lk.missing()
        self.assertEqual(len(miss), 1)
        self.assertEqual((miss[0]['a']['route'], miss[0]['a']['point'], miss[0]['b']['route'], miss[0]['b']['point']),
                         ('r003', 7, 'r005', 1))
        self.assertAlmostEqual(miss[0]['units'], math.hypot(500, 1200), places=1)
        self.assertEqual([o['id'] for o in lk.other_layer()], ['jup'])


class CommandLine(unittest.TestCase):
    def test_no_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(L.main([tmp, '--stitch', tmp + '/s.json', '--spans', tmp + '/p.json']), 2)


if __name__ == '__main__':
    unittest.main()
