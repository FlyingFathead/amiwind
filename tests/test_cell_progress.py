# SPDX-License-Identifier: GPL-3.0-only
"""CHIM Progress Tracker (tools/cell_progress.py): schema, sweep orders, audits, results, interiors tree, serving.

Every fixture is synthetic: made-up cell names, numbers and meshes. No game data.
"""
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import cell_progress as cp  # noqa: E402
import cell_progress_chim as ch  # noqa: E402
import cell_progress_order as order  # noqa: E402
import toolkit_serve as ts  # noqa: E402

NOW = '2026-10-09T05:00:00+03:00'
LAND = [(x, y) for x in range(5) for y in range(5)]     # a 5 x 5 island, cells 0..4


def metrics_layer(cells=LAND, risk=None):
    """A minimal aw-world-metrics-1 layer: every cell has the same small values unless `risk` says otherwise."""
    risk = risk or {}
    limits = {'heap': {'limit': 1000}, 'faces': {'limit': 100}, 'lights': {'limit': 32}}
    out = []
    for x, y in cells:
        r = risk.get((x, y), 0.3)
        w = {'heap': [int(1000 * r), r, 'r%d%d' % (x, y)], 'faces': [int(100 * r / 2), r / 2, 'r%d%d' % (x, y)],
             'lights': [5, 5 / 32, 'r%d%d' % (x, y)]}
        out.append({'x': x, 'y': y, 'set': 'vvardenfell', 'regions': ['r%d%d' % (x, y)], 'worst': {'cur': w, 'evr': w}})
    regions = {'r%d%d' % (x, y): {'cells': [[x, y]], 'refs_total': 4, 'npc': 1, 'creatures': 0, 'lights': 1,
                                  'load_doors': 0, 'refs_items': 0} for x, y in cells}
    interiors = [{'id': 'i0001', 'name': 'Synthetic Hall', 'set': 'vvardenfell', 'refs_total': 9, 'npc': 2, 'creatures': 0,
                  'lights': 3, 'load_doors': 2, 'cur': {'faces': 50}, 'evr': {'faces': 50, 'heap': 400}},
                 {'id': 'i0002', 'name': 'Synthetic Cellar', 'set': 'vvardenfell', 'refs_total': 3, 'npc': 0, 'creatures': 0,
                  'lights': 1, 'load_doors': 1, 'cur': {}, 'evr': {'faces': 20}},
                 {'id': 'i0003', 'name': 'Synthetic Vault', 'set': 'vvardenfell', 'refs_total': 3, 'npc': 0, 'creatures': 0,
                  'lights': 1, 'load_doors': 1, 'cur': {}, 'evr': {'faces': 20}}]
    return {'format': 'aw-world-metrics-1', 'cells': out, 'regions': regions, 'interiors': interiors,
            'limits': limits}


def progress_doc(cells=LAND):
    return {'format': 'AW-WORLD-PROGRESS2', 'cells': [
        {'x': x, 'y': y, 'map': 'full' if (x, y) == (2, 2) else 'terrain', 'placed': 3 if (x, y) == (2, 2) else 0,
         'original': 4, 'places': 0, 'interiors': 1, 'interiors_converted': 0, 'checked': False, 'maps': []} for x, y in cells]}


def census_doc():
    """Meshes 0..5; the cell (0,0) holds 0,1 ; (1,0) holds 1,2 ; (2,2) holds 0,3,4 ; the rest hold mesh 5 only."""
    holds = {(0, 0): [0, 1], (1, 0): [1, 2], (2, 2): [0, 3, 4]}
    cells = {}
    for x, y in LAND:
        cells['%d,%d' % (x, y)] = {'counts': {'STAT': 2, 'DOOR': 1}, 'placements': 3, 'flora': 0,
                                   'meshes': holds.get((x, y), [5]), 'doors': []}
    cells['2,2']['doors'] = [{'ref': 77, 'object': 'door_a', 'pos': [100, 200, 300], 'to': 'Synthetic Hall'}]
    cells['0,0']['doors'] = [{'ref': 5, 'object': 'door_b', 'pos': [1, 2, 3], 'to': 'Synthetic Vault'}]
    ints = {
        'synthetic hall': {'name': 'Synthetic Hall', 'set': 'vvardenfell', 'counts': {'STAT': 5, 'LIGH': 3, 'LOAD_DOOR': 2},
                           'placements': 5, 'unique_meshes': 4,
                           'doors': [{'ref': 10, 'object': 'd1', 'pos': [0, 0, 0], 'to': ''},
                                     {'ref': 11, 'object': 'd2', 'pos': [1, 1, 1], 'to': 'Synthetic Cellar'}]},
        'synthetic cellar': {'name': 'Synthetic Cellar', 'set': 'vvardenfell', 'counts': {'STAT': 2, 'LOAD_DOOR': 1},
                             'placements': 2, 'unique_meshes': 2,
                             'doors': [{'ref': 12, 'object': 'd3', 'pos': [2, 2, 2], 'to': 'Synthetic Hall'},      # a loop
                                       {'ref': 13, 'object': 'd4', 'pos': [3, 3, 3], 'to': 'Synthetic Vault'}]},
        'synthetic vault': {'name': 'Synthetic Vault', 'set': 'vvardenfell', 'counts': {'STAT': 1, 'LOAD_DOOR': 1},
                            'placements': 1, 'unique_meshes': 1,
                            'doors': [{'ref': 14, 'object': 'd5', 'pos': [4, 4, 4], 'to': ''}]},
    }
    return {'format': cp.CENSUS_FORMAT, 'masters': {}, 'meshes': ['meshes/a.nif', 'meshes/b.nif', 'meshes/c.nif',
            'meshes/d.nif', 'meshes/e.nif', 'meshes/f.nif'], 'land': ['%d,%d' % c for c in LAND], 'land_bloodmoon': [],
            'cells': cells, 'interiors': ints, 'names': {'2,2': {'name': 'Synthetic Town', 'region': 'Synthetic Region'}},
            'lights_census': 'aw-cell-lighting-1'}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(obj) + '\n').encode('utf-8'))


def chim_run(folder, stairs_fail_at=None, heap_ok=True, validate_ok=True):
    """A synthetic CHIM run folder: one frame in cell (2,2); the chunks are owned in (2,2) only."""
    frame = {'cell': [2, 2], 'centre': [2 * 8192 + 4096.0, 2 * 8192 + 4096.0], 'grain': 256, 'low': [-1024.0, -1024.0],
             'nx': 8, 'ny': 8}
    path = ch.frame_path(frame['cell'])
    write(folder / 'chim-receipt.json', {'areas': ['synthetic'], 'builder': 'chim', 'chim_version': '9.9.9',
                                         'frames': [{'frame': frame, 'placements': 3}], 'placements': 3, 'models': 2})
    per = [{'frame': path, 'cell': [i, j], 'owned': 1, 'terrain_faces': 10, 'placed_faces': 20, 'bytes': 100}
           for i in range(8) for j in range(8)]
    write(folder / 'chim-stats.json', {'chim_version': '9.9.9', 'world_format': '0.5', 'chunks': {'per_chunk': per},
                                       'build': {'cpu_seconds': 12.5}, 'memory': {'model_zone_peak_bytes': 4096},
                                       'disk': {'bytes': 6400}})
    write(folder / 'chim-validate.json', {'ok': validate_ok, 'failure_count': 0 if validate_ok else 3})
    fails = []
    if stairs_fail_at:
        fails = [{'map': path, 'point': [stairs_fail_at[0], stairs_fail_at[1], 0.0], 'kind': 'step'}]
    write(folder / 'chim-stairs.json', {'status': 'failed' if fails else 'passed', 'failures': fails,
                                        'advisory_failures': [], 'tested': 10})
    write(folder / 'chim-heap.json', {'ok': heap_ok, 'status': 'passed' if heap_ok else 'failed',
                                      'frames': [{'frame': path, 'ok': heap_ok, 'peak_bytes': 500, 'budget_bytes': 1000,
                                                  'headroom_bytes': 500}]})


def ingest(out, runs=(), **kw):
    kw.setdefault('progress', progress_doc())
    kw.setdefault('metrics', metrics_layer())
    kw.setdefault('census', census_doc())
    return cp.ingest(Path(out), chim_runs=list(runs), now=NOW, **kw)


class OrderTests(unittest.TestCase):
    def test_rings_peel_the_island_from_the_coast(self):
        r = order.rings(set(LAND))
        self.assertEqual(r[(0, 0)], 1)
        self.assertEqual(r[(1, 0)], 1)
        self.assertEqual(r[(1, 1)], 2)
        self.assertEqual(r[(2, 2)], 3)
        self.assertEqual(max(r.values()), 3)

    def test_spiral_visits_every_land_cell_once_coast_first_and_stays_contiguous(self):
        sp = order.spiral(set(LAND))
        cells = [c for c, _, _ in sp]
        self.assertEqual(sorted(cells), sorted(LAND))
        rings = [k for _, k, _ in sp]
        self.assertEqual(rings, sorted(rings), 'outer rings first')
        outer = [c for c, k, _ in sp if k == 1]
        for a, b in zip(outer, outer[1:]):
            self.assertLessEqual(max(abs(a[0] - b[0]), abs(a[1] - b[1])), 1, 'the walk along a ring never jumps')
        self.assertEqual(sp[-1][0], (2, 2), 'the centre is last')

    def test_sea_only_cells_with_content_come_first_as_ring_zero(self):
        sp = order.spiral(set(LAND), {(9, 9), (0, 0)})
        self.assertEqual(sp[0], ((9, 9), 0, 1))
        self.assertEqual(len(sp), len(LAND) + 1)

    def test_groups_keep_touching_land_as_separate_islands(self):
        land = {(0, 0), (1, 0), (2, 0), (3, 0)}
        sp = order.spiral(land, (), {(2, 0): 'b', (3, 0): 'b'})
        self.assertEqual({i for _, _, i in sp}, {1, 2})
        self.assertEqual({k for _, k, _ in sp}, {1})   # each piece is all coast

    def test_reuse_curve_counts_new_and_reused_meshes(self):
        meshes = {(0, 0): {1, 2}, (1, 0): {2, 3}, (2, 0): {1}}
        c = order.reuse_curve([(0, 0), (1, 0), (2, 0)], meshes, {(0, 0): (1, 1), (1, 0): (1, 1), (2, 0): (1, 2)})
        self.assertEqual([p[1] for p in c['points']], [2, 3, 3])
        self.assertEqual([p[2] for p in c['points']], [2, 4, 5])
        self.assertEqual(c['cells_without_new_mesh'], 1)
        self.assertEqual(c['rings'][0]['new_meshes'], 3)

    def test_curve_png_is_written(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest('Pillow not installed')
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'c.png'
            order.draw_curve(p, [('a', [[1, 1, 2], [2, 2, 4]], '#fff', 1, False), ('b', [[1, 1, 2], [2, 2, 4]], '#888', 2, True)],
                             'test', [(1, 'ring 1')])
            self.assertEqual(p.read_bytes()[:4], b'\x89PNG')


    def test_reuse_chart_title_is_the_takeaway_and_the_png_is_written(self):
        title, ratio = order.reuse_takeaway(1777, 38790)
        self.assertEqual(title, 'Store-once: 1,777 mesh conversions instead of 38,790 (22x fewer)')
        self.assertAlmostEqual(ratio, 21.8, 1)
        self.assertIn('2.5x fewer', order.reuse_takeaway(100, 250)[0])
        self.assertIsNone(order.reuse_takeaway(0, 0)[1])
        self.assertIn('Risk order meets the most distinct meshes first', order.ORDER_SENTENCE)
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest('Pillow not installed')
        from PIL import Image
        pts = [[i, min(i, 5) + i // 4, i * 3] for i in range(1, 40)]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'chart.png'
            order.draw_reuse_chart(p, pts, pts, 14, 117, [(5, 'ring 1'), (20, 'ring 3'), (30, 'island 2 ring 1')], 39)
            self.assertEqual(p.read_bytes()[:4], b'\x89PNG')
            width, height = Image.open(p).size
            self.assertGreaterEqual(width, 1400)        # big: the text is 18-34 px
            self.assertGreaterEqual(height, 1100)

    def test_world_map_mesh_chart_has_the_takeaway_and_big_text_outside_the_plot(self):
        page = (ROOT / 'amiwind-toolkit' / 'world-map.html').read_text(encoding='utf-8')
        for needle in ("'Store-once: ' + n(unique) + ' mesh conversions instead of '", 'meshlegend', 'MESH_SENTENCE', 'log scale',
                       'cells converted (in sweep order)', "'14px system-ui", 'staggered over two rows', 'meshes converted'):
            self.assertIn(needle, page, needle)
        self.assertIn('#chimpanel .meshtitle{font-size:20px', page)
        self.assertNotIn('no reuse: every cell converts its own meshes (spiral order) (off the chart', page)


class IngestTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / 'out'
        self.run = Path(self._tmp.name) / 'run'
        self.addCleanup(self._tmp.cleanup)

    def run_spec(self, name='syn'):
        return '%s=%s' % (name, self.run)

    def test_nothing_measured_is_never_guessed(self):
        doc = cp.ingest(self.out, progress=progress_doc(), now=NOW)     # only the legacy table: no metrics, no census
        h = doc['headline']
        self.assertEqual((h['passed'], h['converted'], h['not_started']), (0, 0, 25))
        c = doc['cells']['2,2']
        self.assertIsNone(c['risk'])
        self.assertIsNone(c['contents'])
        self.assertEqual(c['stats'], {})
        self.assertTrue(all(a['status'] == 'not_measured' for a in c['audits'].values()))
        self.assertEqual(c['legacy']['grade'], 'B')       # full map, but only 3 of 4 entities placed
        self.assertEqual(c['chim']['bucket'], 'not_started')
        self.assertFalse(doc['sources']['metrics'])
        self.assertIsNone(doc['mesh_curve'])

    def test_land_cells_take_their_island_from_the_land_records(self):
        # TRACKER-SEA-CELL-SET-36: a land cell without a metrics row (terrain and sea, nothing placed) kept no set and
        # dropped out of the island view; one sea cell even carried another island's set from the metrics layer.
        census = census_doc()
        census['land'].append('9,9')
        census['land_bloodmoon'] = ['9,9']
        metrics = metrics_layer(cells=[c for c in LAND if c != (0, 0)])
        metrics['cells'] = [dict(c, set='bloodmoon') if (c['x'], c['y']) == (4, 4) else c for c in metrics['cells']]
        doc = ingest(self.out, census=census, metrics=metrics)
        self.assertEqual(doc['cells']['0,0']['set'], 'vvardenfell')     # no metrics row
        self.assertEqual(doc['cells']['4,4']['set'], 'vvardenfell')     # metrics said another island
        self.assertEqual(doc['cells']['9,9']['set'], 'bloodmoon')       # Solstheim land

    def test_a_full_run_records_each_cells_headroom_from_its_frame(self):
        """TRACKER-RELEASE-HEADROOM-MISSING-42: the frame's least headroom, peak and budget reach its cells."""
        chim_run(self.run)
        c = ingest(self.out, [self.run_spec()])['cells']['2,2']
        n = c['audits']['memory_fit']['numbers']
        self.assertEqual((n['least_headroom'], n['peak_bytes'], n['budget_bytes']), (500, 500, 1000))
        self.assertEqual(c['audits']['memory_fit']['build'], 'syn')

    def test_an_older_chimport_result_does_not_replace_a_newer_full_runs_audit(self):
        """TRACKER-RELEASE-HEADROOM-MISSING-42: results made before the full run keep their stats, not its audits."""
        chim_run(self.run)
        old = {'format': cp.RESULT_FORMAT, 'build': 'chimport-old', 'generated': '2020-01-01T00:00:00+00:00',
               'cells': {'2,2': {'converted': True, 'audits': {
                   'memory_fit': {'status': 'passed', 'numbers': {'least_headroom': 9}},
                   'hidden_faces': {'status': 'passed'}}}}}
        cp.record_result(self.out, old)
        c = ingest(self.out, [self.run_spec()])['cells']['2,2']
        self.assertEqual(c['audits']['memory_fit']['build'], 'syn')
        self.assertEqual(c['audits']['memory_fit']['numbers']['least_headroom'], 500)
        self.assertEqual(c['audits']['hidden_faces']['build'], 'chimport-old')    # the run did not measure it
        newer = dict(old, build='chimport-new', generated='2099-01-01T00:00:00+00:00')
        cp.record_result(self.out, newer)
        c = ingest(self.out)['cells']['2,2']
        self.assertEqual(c['audits']['memory_fit']['build'], 'chimport-new')       # a later measurement wins

    def test_a_chim_run_converts_its_cell_and_audits_it_per_mechanism(self):
        chim_run(self.run)
        doc = ingest(self.out, [self.run_spec()], labels={'syn': 'Synthetic run'}, commits={'syn': 'abc1234'})
        c = doc['cells']['2,2']
        self.assertTrue(c['chim']['converted'])
        self.assertEqual(c['audits']['stair_walk']['status'], 'passed')
        self.assertEqual(c['audits']['memory_fit']['status'], 'passed')
        self.assertEqual(c['audits']['format_validation']['status'], 'passed')
        self.assertEqual(c['audits']['seam_tears']['status'], 'not_measured')     # no report: not measured, not passed
        self.assertEqual(c['chim']['bucket'], 'audits_passed')
        self.assertEqual(c['provenance']['chim_version'], '9.9.9')
        self.assertEqual(c['provenance']['world_format'], '0.5')
        self.assertEqual(c['provenance']['source_commit'], 'abc1234')
        self.assertEqual(c['stats']['chunks'], {'count': 64, 'bytes': 6400})
        self.assertEqual(c['stats']['faces'], {'chim_terrain': 640, 'chim_placed': 1280})
        self.assertNotIn('memory', c['stats'])
        self.assertNotIn('time', c['stats'])
        self.assertEqual(doc['runs'][0]['run_stats']['frame_heap_peak_bytes'], 500)
        self.assertEqual(c['stats']['meshes'], {'unique': 3, 'new': 3, 'reused': 0,
                                                'source': 'derived from the original references, in conversion order'})
        h = doc['headline']
        self.assertEqual((h['passed'], h['land_cells'], h['audits_passed'], h['not_started']), (1, 25, 1, 24))
        self.assertEqual(h['with_unmeasured_audits'], 1)
        self.assertEqual(doc['runs'][0]['commit'], 'abc1234')

    def test_failing_audits_are_attributed_to_the_cell_and_never_counted_as_passed(self):
        chim_run(self.run, stairs_fail_at=(100.0, 100.0), heap_ok=False)
        doc = ingest(self.out, [self.run_spec()])
        c = doc['cells']['2,2']
        self.assertEqual(c['audits']['stair_walk']['status'], 'failed')
        self.assertEqual(c['audits']['memory_fit']['status'], 'failed')
        self.assertEqual(c['chim']['bucket'], 'converted_failing')
        self.assertFalse(c['chim']['successful'])
        self.assertEqual(doc['headline']['passed'], 0)
        self.assertEqual(doc['headline']['converted_failing'], 1)

    def test_a_cell_with_nothing_measured_is_converted_but_not_passed(self):
        write(self.run / 'chim-receipt.json',
              {'areas': ['x'], 'frames': [{'frame': {'cell': [1, 1], 'centre': [12288.0, 12288.0], 'grain': 256,
                                                     'low': [-512.0, -512.0], 'nx': 4, 'ny': 4}}]})
        doc = ingest(self.out, [self.run_spec()])
        c = doc['cells']['1,1']
        self.assertTrue(c['chim']['converted'])      # without stats the frame's own cell counts
        self.assertEqual(c['chim']['bucket'], 'converted_unmeasured')
        self.assertTrue(all(a['status'] == 'not_measured' for a in c['audits'].values()))
        self.assertEqual(doc['headline']['passed'], 0)
        self.assertEqual(doc['headline']['converted_unmeasured'], 1)

    def test_owner_verdicts_and_audit_records(self):
        chim_run(self.run)
        ingest(self.out, [self.run_spec()])
        cp.record_audit(self.out, 'seam_tears', 'syn', ['2,2'], 'passed', 'no tears', now=NOW)
        cp.record_audit(self.out, 'sprite_shape', 'syn', {'2,2': {'status': 'failed', 'detail': 'rectangle'}}, now=NOW)
        cp.record_audit(self.out, 'hidden_faces', 'an-older-build', ['2,2'], 'passed', now=NOW)    # stale: other build
        cp.record_owner(self.out, 'approved', ['2,2'], 'walked it', now=NOW)
        doc = ingest(self.out)
        c = doc['cells']['2,2']
        self.assertEqual(c['audits']['seam_tears']['status'], 'passed')
        self.assertEqual(c['audits']['sprite_shape']['status'], 'failed')
        self.assertEqual(c['audits']['hidden_faces']['status'], 'not_measured')
        self.assertTrue(c['audits']['hidden_faces']['stale'])
        self.assertEqual(c['chim']['bucket'], 'converted_failing', 'a failing audit beats the maintainer verdict')
        cp.record_audit(self.out, 'sprite_shape', 'syn', ['2,2'], 'accepted', 'owner accepted', now='2026-10-09T06:00:00+03:00')
        doc = ingest(self.out)
        self.assertEqual(doc['cells']['2,2']['chim']['bucket'], 'approved')
        self.assertEqual(doc['headline']['approved'], 1)
        self.assertEqual(doc['headline']['passed'], 1)
        with self.assertRaises(ValueError):
            cp.record_audit(self.out, 'nonsense', 'syn', ['2,2'], 'passed')
        with self.assertRaises(ValueError):
            cp.record_owner(self.out, 'perfect', ['2,2'])

    def test_ingest_is_idempotent(self):
        chim_run(self.run)
        a = ingest(self.out, [self.run_spec()])
        first = (self.out / 'cell-progress.json').read_bytes()
        nxt = (self.out / 'next.json').read_bytes()
        ingest(self.out, [self.run_spec()])
        ingest(self.out)         # digests alone give the same answer
        self.assertEqual((self.out / 'cell-progress.json').read_bytes(), first)
        self.assertEqual((self.out / 'next.json').read_bytes(), nxt)
        self.assertEqual(len((self.out / 'history.jsonl').read_text().splitlines()), 1)
        self.assertEqual(len(a['history']), 1)

    def test_history_gains_a_line_when_the_counts_change(self):
        ingest(self.out)
        chim_run(self.run)
        cp.ingest(self.out, progress_doc(), metrics_layer(), None, census_doc(), [self.run_spec()], now='2026-10-10T05:00:00+03:00')
        lines = [json.loads(x) for x in (self.out / 'history.jsonl').read_text().splitlines()]
        self.assertEqual([x['passed'] for x in lines], [0, 1])

    def test_sweep_orders_spiral_and_risk(self):
        risk = {(4, 4): 1.6, (1, 1): 0.9}
        doc = ingest(self.out, metrics=metrics_layer(risk=risk))
        cells = doc['cells']
        self.assertEqual(cells['0,0']['ring'], 1)
        self.assertEqual(cells['2,2']['ring'], 3)
        self.assertEqual(cells['2,2']['spiral_rank'], 25)
        self.assertEqual(cells['4,4']['risk_rank'], 1)
        self.assertEqual(cells['1,1']['risk_rank'], 2)
        self.assertEqual(cells['4,4']['risk']['limiting'], 'heap')
        self.assertEqual(cells['4,4']['risk']['over'], ['heap'])
        self.assertNotIn('lights', {cells['0,0']['risk']['limiting']})
        nxt = json.loads((self.out / 'next.json').read_text())
        self.assertEqual(nxt['risk']['cells'][0]['x'], 4)
        self.assertEqual(nxt['spiral']['cells'][0]['ring'], 1)
        self.assertEqual(nxt['not_started'], 25)

    def test_converted_cells_leave_the_next_lists(self):
        chim_run(self.run)
        ingest(self.out, [self.run_spec()])
        nxt = json.loads((self.out / 'next.json').read_text())
        for order_name in ('spiral', 'risk'):
            self.assertNotIn((2, 2), {(c['x'], c['y']) for c in nxt[order_name]['cells']})

    def test_mesh_first_numbers(self):
        doc = ingest(self.out, png=True)
        curve = json.loads((self.out / 'mesh-curve.json').read_text())
        self.assertEqual(curve['unique_meshes'], 6)
        self.assertEqual(curve['cells_with_meshes'], 25)
        self.assertEqual(curve['meshes_in_one_cell_only'], 3)       # meshes 2, 3 and 4 appear in one cell each
        self.assertEqual(curve['cells_that_own_a_mesh'], 2)
        self.assertEqual(curve['spiral']['points'][-1][1], 6)
        self.assertEqual(doc['mesh_curve']['unique_meshes'], 6)
        try:
            import PIL  # noqa: F401
            self.assertEqual((self.out / 'mesh-curve.png').read_bytes()[:4], b'\x89PNG')
        except ImportError:
            pass

    def test_bugs_are_linked_to_the_cells_of_their_area(self):
        chim_run(self.run)
        bugs = [{'id': 'SYN-1', 'title': 'Synthetic stairs hole', 'where': 'the synthetic town', 'state': 'open', 'tags': []},
                {'id': 'SYN-2', 'title': 'Something in cell 3, 3', 'where': '', 'state': 'fixed', 'tags': []},
                {'id': 'SYN-3', 'title': 'Unrelated', 'where': 'engine', 'state': 'open', 'tags': []}]
        areas = {'areas': {'synthetic': ['synthetic town']}}
        doc = ingest(self.out, [self.run_spec()], bugs=bugs, areas=areas)
        self.assertEqual(doc['cells']['2,2']['bugs'], ['SYN-1'])
        self.assertEqual(doc['cells']['3,3']['bugs'], ['SYN-2'])
        self.assertEqual(doc['cells']['0,0']['bugs'], [])
        self.assertEqual(doc['bugs']['SYN-2']['state'], 'fixed')

    def test_ledger_gives_the_last_build_time(self):
        chim_run(self.run)
        ledger = Path(self.out.parent) / 'ledger.jsonl'
        ledger.write_text(json.dumps({'run': '/vol/ws/build/syn', 'stage': 'chim', 'started_s': 10.0, 'wall_s': 50.0, 'version': 'x'}) + '\n' +
                          json.dumps({'run': '/vol/ws/build/syn', 'stage': 'image', 'started_s': 60.0, 'wall_s': 30.0}) + '\n')
        doc = ingest(self.out, [self.run_spec()], ledger=str(ledger))
        self.assertEqual(doc['cells']['2,2']['last_build']['elapsed_s'], 90.0)
        self.assertEqual(doc['cells']['2,2']['last_build']['chim_stage_s'], 50.0)
        self.assertIsNone(doc['cells']['0,0']['last_build'])


def multi_run(folder, cells, built_at=None):
    """A synthetic CHIM run with one region frame per cell (each frame's chunks owned inside its own cell)."""
    frames, per = [], []
    for x, y in cells:
        fr = {'cell': [x, y], 'centre': [x * 8192 + 4096.0, y * 8192 + 4096.0], 'grain': 256, 'low': [-1024.0, -1024.0],
              'nx': 8, 'ny': 8}
        frames.append({'frame': fr, 'placements': 1})
        per += [{'frame': ch.frame_path(fr['cell']), 'cell': [i, j], 'owned': 1, 'terrain_faces': 1, 'placed_faces': 1,
                 'bytes': 10} for i in range(8) for j in range(8)]
    write(folder / 'chim-receipt.json', {'areas': ['rc%d' % i for i in range(len(cells))], 'builder': 'chim',
                                         'chim_version': '9.9.9', 'frames': frames, 'placements': len(cells)})
    write(folder / 'chim-stats.json', {'chim_version': '9.9.9', 'world_format': '0.7', 'chunks': {'per_chunk': per}})


class OnChimTests(unittest.TestCase):
    """TRACKER-CHIM-COUNT-STALE-44: "on CHIM in build X" comes from the build's own world, not the audit buckets."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / 'out'
        self.root = Path(self._tmp.name)

    def census(self):
        c = census_doc()
        c['land'] += ['9,9']
        c['land_bloodmoon'] = ['9,9']              # a second island's land cell, never in the build
        c['cells']['9,9'] = {'counts': {}, 'placements': 0, 'flora': 0, 'meshes': [], 'doors': []}
        return c

    def test_a_build_with_n_chim_cells_counts_n(self):
        cells = [(x, y) for x, y in LAND if (x, y) != (4, 4)] + [(5, 5)]     # 24 land cells + one sea cell
        multi_run(self.root / 'old', cells[:10])
        multi_run(self.root / 'new', cells)
        os.utime(self.root / 'new' / 'chim-receipt.json', (2000000000, 2000000000))      # built later than 'old'
        ingest(self.out, ['old=%s' % (self.root / 'old')], census=self.census())
        doc = ingest(self.out, ['new=%s' % (self.root / 'new')], census=self.census(), labels={'new': 'New build'})
        o = doc['headline']['on_chim']
        self.assertEqual(o['build'], 'new')
        self.assertEqual(o['label'], 'New build')
        self.assertEqual((o['cells'], o['land'], o['sea']), (25, 24, 1))
        isl = {i['island']: i for i in o['islands']}
        self.assertEqual((isl[1]['land'], isl[1]['land_cells'], isl[1]['sea']), (24, 25, 1))
        self.assertEqual((isl[2]['land'], isl[2]['land_cells']), (0, 1))      # the other island is not mixed in
        self.assertEqual([r['build'] for r in doc['headline']['on_chim_builds']], ['new', 'old'])
        self.assertEqual(doc['headline']['on_chim_builds'][1]['cells'], 10)
        self.assertEqual(doc['cells']['0,0']['chim']['on_chim_build'], 'new')
        self.assertEqual(doc['cells']['0,0']['chim']['on_chim_builds'], ['old', 'new'])
        self.assertIsNone(doc['cells']['4,4']['chim']['on_chim_build'])
        self.assertIn('On CHIM in new: 25 cells (land 24, sea 1)', cp.on_chim_line(doc['headline']))

    def test_a_cell_an_older_chimport_run_called_empty_sea_still_counts_when_the_build_carries_it(self):
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'chimport-old',
                                    'generated': '2020-01-01T00:00:00+00:00',
                                    'cells': {'0,0': {'empty': True, 'converted': False}}})
        multi_run(self.root / 'new', LAND)
        doc = ingest(self.out, ['new=%s' % (self.root / 'new')])
        c = doc['cells']['0,0']['chim']
        self.assertEqual(c['bucket'], 'empty_sea')            # the audit bucket is kept (older input, still shown)
        self.assertEqual(c['on_chim_build'], 'new')           # and the build carries it
        self.assertEqual(doc['headline']['on_chim']['land'], 25)
        self.assertEqual(doc['headline']['converted'], 24)   # the audit figure alone misses it

    def test_the_page_shows_the_build_figure(self):
        import cell_progress_md as md
        multi_run(self.root / 'new', LAND)
        doc = ingest(self.out, ['new=%s' % (self.root / 'new')], labels={'new': 'Synthetic build'})
        page = md.render(doc, '2026-10-19 12:00 +0300')
        self.assertIn('**On CHIM in the newest ingested build (Synthetic build): 25 of 25 Vvardenfell land cells (100.0 %), '
                      'plus 0 sea cells.**', page)
        self.assertEqual(md.check(page), [])


class ResultTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def result(self, **cells):
        return {'format': cp.RESULT_FORMAT, 'build': 'chimport-001', 'generated': NOW,
                'provenance': {'source_commit': 'def5678', 'chim_version': '0.1.0'}, 'cells': cells}

    def test_a_result_file_converts_cells_and_carries_stats_audits_and_errors(self):
        doc = self.result(**{'0,0': {'converted': True, 'audits': {'seam_tears': {'status': 'passed'},
                                                                   'stair_walk': {'status': 'failed', 'detail': '2 flights'}},
                                     'errors': ['one warning'],
                                     'stats': {'meshes': {'unique': 2, 'new': 2, 'reused': 0}, 'time': {'convert_s': 4.5},
                                               'hull': {'clipnodes': 800, 'max_depth': 4}, 'vis': {'entities_sent': 12}}},
                            '1,0': {'converted': False, 'errors': ['qbsp failed']},
                            '77,77': {'converted': True}})
        cp.record_result(self.out, doc)
        out = ingest(self.out)
        a, b = out['cells']['0,0'], out['cells']['1,0']
        self.assertTrue(a['chim']['converted'])
        self.assertEqual(a['provenance']['source_commit'], 'def5678')
        self.assertEqual(a['provenance']['build'], 'chimport-001')
        self.assertEqual(a['audits']['stair_walk']['status'], 'failed')
        self.assertEqual(a['chim']['bucket'], 'converted_failing')
        self.assertEqual(a['errors'], [{'message': 'one warning'}])
        self.assertEqual(a['stats']['hull'], {'clipnodes': 800, 'max_depth': 4})
        self.assertEqual(a['stats']['vis'], {'entities_sent': 12})
        self.assertEqual(a['stats']['time']['convert_s'], 4.5)
        self.assertEqual(a['stats']['records']['refs_total'], 3)      # from the census, next to the measured numbers
        self.assertFalse(b['chim']['converted'])
        self.assertTrue(b['chim']['attempted'])
        self.assertEqual(b['errors'], [{'message': 'qbsp failed'}])
        self.assertEqual(out['result_ignored'], ['77,77'])
        isl = out['totals']['islands'][0]
        self.assertEqual(isl['converted'], 1)
        self.assertEqual(isl['with_errors'], 1)
        ring1 = [r for r in isl['rings'] if r['ring'] == 1][0]
        self.assertEqual(ring1['stats']['time.convert_s'], 4.5)
        self.assertEqual(out['totals']['all']['stats']['meshes.new'], 2)

    def test_later_results_replace_the_fields_they_carry(self):
        cp.record_result(self.out, self.result(**{'0,0': {'converted': True, 'stats': {'time': {'convert_s': 4.5}, 'meshes': {'new': 9}},
                                                          'errors': ['x']}}))
        cp.record_result(self.out, dict(self.result(**{'0,0': {'stats': {'time': {'convert_s': 2.0}}, 'errors': []}}),
                                        generated='2026-10-09T07:00:00+03:00'))
        c = ingest(self.out)['cells']['0,0']
        self.assertEqual(c['stats']['time']['convert_s'], 2.0)
        self.assertEqual(c['stats']['meshes']['new'], 9)        # measured by the job: wins over the derived figure
        self.assertEqual(c['errors'], [])
        self.assertTrue(c['chim']['converted'])

    def test_accounting_snapshot_replaces_old_reasons_and_removed_types(self):
        old = {'LIGH': {'placed': 11, 'converted': 0, 'deferred': {'old marker reason': 11}},
               'STAT': {'placed': 1, 'converted': 1}}
        new = {'LIGH': {'placed': 11, 'converted': 0, 'deferred': {'meshless light': 11}}}
        cp.record_result(self.out, self.result(**{'0,0': {'stats': {
            'records_by_type': old, 'time': {'convert_s': 4.5}}}}))
        cp.record_result(self.out, dict(self.result(**{'0,0': {'stats': {'records_by_type': new}}}),
                                        generated='2026-10-09T07:00:00+03:00'))
        stats = cp.load_results(self.out)['0,0']['stats']
        self.assertEqual(stats['records_by_type'], new)
        self.assertEqual(stats['time']['convert_s'], 4.5)
        cp.record_result(self.out, dict(self.result(**{'0,0': {'stats': {'records_by_type': {}}}}),
                                        generated='2026-10-09T08:00:00+03:00'))
        self.assertEqual(cp.load_results(self.out)['0,0']['stats']['records_by_type'], {})

    def test_structured_errors_and_audit_numbers_survive(self):
        doc = self.result(**{'0,0': {'converted': True,
                                     'errors': [{'stage': 'qbsp', 'mechanism': 'hull_bevels', 'message': 'leak'}, 'plain text'],
                                     'audits': {'hull_bevels': {'status': 'failed', 'detail': 'leak', 'numbers': {'leaks': 2}}},
                                     'stats': {'records_by_type': {'STAT': {'placed': 5, 'converted': 4, 'deferred': {'light': 1}}},
                                               'collision': {'clipnodes': 9, 'max_hull_depth': 3}}}})
        cp.record_result(self.out, doc)
        c = ingest(self.out)['cells']['0,0']
        self.assertEqual(c['errors'], [{'stage': 'qbsp', 'mechanism': 'hull_bevels', 'message': 'leak'}, {'message': 'plain text'}])
        self.assertEqual(c['audits']['hull_bevels']['numbers'], {'leaks': 2})
        self.assertEqual(c['stats']['records_by_type']['STAT']['deferred'], {'light': 1})
        self.assertIn('qbsp/hull_bevels: leak | plain text', cp.export_csv(ingest(self.out)))

    def test_empty_sea_cells_have_their_own_status_and_are_not_counted_as_passed(self):
        cp.record_result(self.out, self.result(**{'9,9': {'status': 'empty'}, '0,1': {'empty': True},
                                                  '0,0': {'converted': True, 'audits': {'seam_tears': {'status': 'passed'}}}}))
        doc = ingest(self.out)
        h = doc['headline']
        self.assertEqual(doc['cells']['9,9']['chim']['bucket'], 'empty_sea')
        self.assertFalse(doc['cells']['9,9']['land'])
        # an empty sea cell belongs to the island of the nearest island cell, like open ocean (CHIMPORT-SEABED-NO-ISLAND-42)
        self.assertEqual(doc['cells']['9,9']['island'], doc['cells']['0,0']['island'])
        self.assertIsNotNone(doc['cells']['9,9']['island'])
        self.assertEqual(h['empty_sea'], 2)
        self.assertEqual((h['passed'], h['land_cells'], h['converted']), (1, 25, 1))
        self.assertEqual(h['not_started'], 23)         # the empty land cell 0,1 is neither started nor passed
        nxt = json.loads((self.out / 'next.json').read_text())
        self.assertNotIn((0, 1), {(c['x'], c['y']) for c in nxt['spiral']['cells']})

    def test_a_seabed_cell_with_a_land_record_is_never_open_ocean(self):
        """CHIMPORT-OCEAN-LAND-41: an ocean run's result for a cell whose LAND record has no heights (seabed) does not
        make it open ocean; it stays not started, with the reason, until it is converted as its own cell."""
        census = census_doc()
        census['land_records'] = census['land'] + ['6,6']
        cp.record_result(self.out, self.result(**{'6,6': {'converted': True, 'status': 'ocean', 'ocean': True},
                                                  '7,7': {'converted': True, 'status': 'ocean', 'ocean': True}}))
        doc = ingest(self.out, census=census)
        seabed, sea = doc['cells']['6,6']['chim'], doc['cells']['7,7']['chim']
        self.assertEqual(sea['bucket'], 'ocean')
        self.assertNotEqual(seabed['bucket'], 'ocean')
        self.assertTrue(seabed['seabed_land'])
        self.assertIn('CHIMPORT-OCEAN-LAND-41', seabed['blockers'][0])

    def test_an_open_sea_cell_takes_the_island_of_the_set_its_record_names(self):
        """TRACKER-OCEAN-CELL-ISLAND-BASE-ONLY-68: the CHIM import named every open-sea cell Vvardenfell's, so a cell
        whose record is Bloodmoon's took Vvardenfell's island. The set its result names decides; a newer result with
        an explicit none (no record in any master) clears an older set, the nearest island cell of any set then."""
        census = census_doc()
        census['land'] += ['9,9']
        census['land_bloodmoon'] = ['9,9']            # a second island: Solstheim's land cell
        census['cells']['9,9'] = {'counts': {}, 'placements': 0, 'flora': 0, 'meshes': [], 'doors': []}
        ocean = {'converted': True, 'status': 'ocean', 'ocean': True}
        cp.record_result(self.out, self.result(**{'6,6': dict(ocean, set='bloodmoon'),
                                                  '7,7': dict(ocean, set='vvardenfell'),
                                                  '6,5': dict(ocean, set='bloodmoon')}))
        cp.record_result(self.out, dict(self.result(**{'7,7': dict(ocean, set=None), '6,5': dict(ocean)}),
                                        generated='2026-10-09T07:00:00+03:00'))
        doc = ingest(self.out, census=census)
        land_island, sol_island = doc['cells']['0,0']['island'], doc['cells']['9,9']['island']
        self.assertNotEqual(land_island, sol_island)
        # Bloodmoon's record: Solstheim's island, although Vvardenfell's coast (4,4, 2 cells) is nearer than 9,9 (3)
        self.assertEqual((doc['cells']['6,6']['set'], doc['cells']['6,6']['island']), ('bloodmoon', sol_island))
        # no record (an explicit none, newer than its old 'vvardenfell'): the nearest island cell of any set, 9,9
        # (2 cells) over 4,4 (3 cells)
        self.assertEqual((doc['cells']['7,7']['set'], doc['cells']['7,7']['island']), ('', sol_island))
        # a newer result without the key keeps the older set (4,4 is nearer, Solstheim's set decides)
        self.assertEqual((doc['cells']['6,5']['set'], doc['cells']['6,5']['island']), ('bloodmoon', sol_island))

    def test_open_sea_cells_are_done_map_cells_but_never_land(self):
        """K-OCEAN: cells without LAND written as references to the shared ocean chunk (chimport.py ocean)."""
        seam = {'seam_tears': {'status': 'passed', 'detail': 'largest step 0', 'numbers': {'max_step': 0.0}}}
        cp.record_result(self.out, self.result(**{'6,6': {'converted': True, 'status': 'ocean', 'ocean': True, 'audits': seam},
                                                  '-1,2': {'converted': True, 'status': 'ocean'},
                                                  '9,9': {'status': 'empty'},
                                                  '0,0': {'converted': True, 'audits': {'seam_tears': {'status': 'passed'}}}}))
        doc = ingest(self.out)
        h = doc['headline']
        c = doc['cells']['6,6']
        self.assertEqual((c['chim']['bucket'], c['land'], c['chim']['converted']), ('ocean', False, False))
        self.assertEqual(c['audits']['seam_tears']['numbers'], {'max_step': 0.0})
        self.assertEqual((h['ocean'], h['empty_sea'], h['passed'], h['land_cells']), (2, 1, 1, 25))
        self.assertEqual(h['done'], 1 + 1)                  # passed + empty sea: the open ocean is NOT done (TRACKER-OCEAN-COUNTED-DONE-36)
        self.assertEqual(h['eligible'], 1 + 1)
        self.assertEqual(h['map_cells'], 25 + 1 + 2)
        self.assertEqual(h['percent'], 4.0)                 # passed of land cells: unchanged by the sea
        land_island = doc['cells']['0,0']['island']
        self.assertEqual((c['island'], doc['cells']['-1,2']['island']), (land_island, land_island))
        isl = [r for r in h['islands'] if r['island'] == land_island][0]
        self.assertEqual((isl['map_cells'], isl['land_cells'], isl['ocean']), (isl['cells'] + 2, isl['cells'], 2))   # cells = the counted ones
        self.assertEqual(isl['land_done'], isl['done'])
        self.assertEqual(isl['percent'], round(100.0 * isl['done'] / isl['cells'], 1))
        self.assertNotIn('ocean', cp.ELIGIBLE)
        self.assertNotIn('ocean', cp.ELIGIBLE_SELECT)
        self.assertIn('empty_sea', cp.ELIGIBLE)
        self.assertIn('ocean', cp.BUCKETS)
        import cell_progress_md as md
        page = md.render(doc, today='2026-10-10 15:00 +0300')
        self.assertIn('- Open sea, no LAND record (not counted as done): 2', page)
        self.assertIn('open-sea cells 2', page)
        self.assertIn('not counted as done', page)

    def test_hull_policy_pending_is_neither_passed_nor_failed(self):
        cp.record_result(self.out, self.result(**{'0,0': {'converted': True, 'policy_pending': True,
                                                          'audits': {'hull_bevels': {'status': 'failed', 'detail': 'chain depth'}}},
                                                  '1,0': {'converted': True, 'audits': {'seam_tears': {'status': 'passed'}}}}))
        doc = ingest(self.out)
        h = doc['headline']
        self.assertEqual(doc['cells']['0,0']['chim']['bucket'], 'hull_policy_pending')
        self.assertEqual((h['hull_policy_pending'], h['passed'], h['converted_failing'], h['converted']), (1, 1, 0, 2))
        self.assertFalse(doc['cells']['0,0']['chim']['successful'])

    def test_counts_match_the_conversion_jobs_own_summary(self):
        """CHIMport marks cells with a status: passed, failed, not_converted, hull_pending, empty (no policy_pending key)."""
        aud = {'seam_tears': {'status': 'passed'}}
        cells = {}
        for i, st in enumerate(['passed'] * 5 + ['hull_pending'] * 3 + ['failed'] * 2 + ['not_converted'] * 1 + ['empty'] * 2):
            k = '%d,%d' % (i % 5, i // 5)
            if st == 'empty':
                cells[k] = {'converted': True, 'empty': True, 'status': 'empty'}
            elif st == 'not_converted':
                cells[k] = {'converted': False, 'status': st, 'errors': [{'message': 'boom'}]}
            elif st == 'hull_pending':
                cells[k] = {'converted': True, 'status': st, 'audits': {'hull_bevels': {'status': 'not_measured', 'detail': 'hull policy pending'}}}
            else:
                cells[k] = {'converted': True, 'status': st, 'audits': aud}      # "failed" without any single failing audit
        cp.record_result(self.out, self.result(**cells))
        h = ingest(self.out)['headline']
        self.assertEqual((h['passed'], h['hull_policy_pending'], h['converted_failing'], h['not_converted'], h['empty_sea']),
                         (5, 3, 2, 1, 2))
        self.assertEqual(h['converted'], 10)         # passed + pending + failed-but-converted
        self.assertEqual(h['not_started'], 25 - 13)

    def test_bad_result_files_are_refused(self):
        for bad in ({'format': 'nope', 'build': 'b', 'cells': {}},
                    {'format': cp.RESULT_FORMAT, 'cells': {}},
                    self.result(**{'0,0': {'audits': {'made_up': {'status': 'passed'}}}}),
                    self.result(**{'0,0': {'audits': {'seam_tears': {'status': 'great'}}}}),
                    self.result(**{'x,y': {}})):
            with self.assertRaises(ValueError, msg=str(bad)):
                cp.record_result(self.out, bad)

    def test_export_csv_has_status_audits_and_every_numeric_stat(self):
        cp.record_result(self.out, self.result(**{'0,0': {'converted': True, 'stats': {'time': {'convert_s': 4.5}, 'custom': {'thing': 7}}}}))
        doc = ingest(self.out)
        text = cp.export_csv(doc)
        lines = text.splitlines()
        self.assertEqual(len(lines), 26)
        head = lines[0].split(',')
        for col in ('x', 'y', 'ring', 'chim_bucket', 'audit.seam_tears', 'stats.time.convert_s', 'stats.custom.thing', 'stats.records.refs_total'):
            self.assertIn(col, head)
        self.assertNotIn('\r', text)
        rows = [dict(zip(head, ln.split(','))) for ln in lines[1:]]
        mine = [r for r in rows if r['x'] == '0' and r['y'] == '0'][0]
        self.assertEqual(mine['chim_bucket'], 'converted_unmeasured')
        self.assertEqual(mine['stats.time.convert_s'], '4.5')
        self.assertEqual(mine['stats.custom.thing'], '7')


class InteriorTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.cfg = self.out / 'config'
        write(self.cfg / 'scenes.json', {'scenes': [{'cell': 'Synthetic Hall', 'map': 'syhall', 'interior': True}]})

    def doc(self, **kw):
        bugs = [{'id': 'SYN-9', 'title': 'Light in Synthetic Cellar is dim', 'where': '', 'state': 'open', 'tags': []},
                {'id': 'SYN-8', 'title': 'syhall door sticks', 'where': '', 'state': 'open', 'tags': []}]
        pois = [{'name': 'Synthetic Hall', 'kind': 'interior', 'x': 2.5, 'y': 2.5, 'converted': True}]
        return ingest(self.out, bugs=bugs, cells_detail={'cells': {}, 'pois': pois}, config_dir=self.cfg, **kw)

    def test_door_destinations_make_a_tree_under_the_exterior_cell(self):
        doc = self.doc()
        trees = doc['cells']['2,2']['entrances']
        self.assertEqual(len(trees), 1)
        hall = trees[0]
        self.assertEqual((hall['id'], hall['ref'], hall['object'], hall['pos']), ('i0001', 77, 'door_a', [100, 200, 300]))
        self.assertEqual([c['id'] for c in hall['children']], ['i0002'])
        cellar = hall['children'][0]
        self.assertEqual(cellar['ref'], 11)
        self.assertEqual([c['id'] for c in cellar['children']], ['i0003'], 'the door back to the hall is not followed twice')
        self.assertEqual(cellar['children'][0]['children'], [])
        self.assertEqual([t['id'] for t in doc['cells']['0,0']['entrances']], ['i0003'])
        self.assertEqual(doc['cells']['4,4']['entrances'], [])

    def test_interior_records_carry_ids_map_status_stats_and_bugs(self):
        recs = {r['id']: r for r in self.doc()['interiors']}
        hall = recs['i0001']
        self.assertEqual((hall['name'], hall['our_map'], hall['set']), ('Synthetic Hall', 'syhall', 'vvardenfell'))
        self.assertEqual(hall['legacy'], {'converted': True, 'known': True})
        self.assertEqual(hall['chim']['status'], 'not_started')
        self.assertEqual(hall['contents']['refs_total'], 8)     # 5 statics + 3 lights; load doors are not counted
        self.assertEqual(hall['contents']['lights'], 3)
        self.assertEqual(hall['stats']['records']['by_type']['STAT'], 5)
        self.assertEqual(hall['stats']['meshes'], {'unique': 4})
        self.assertEqual(hall['stats']['legacy_estimate']['faces'], 50)
        self.assertEqual(hall['depth'], 1)
        self.assertEqual(hall['entrances'][0]['cell'], '2,2')
        self.assertEqual(hall['entrances'][0]['door_ref'], 77)
        self.assertEqual(hall['bugs'], ['SYN-8'])            # linked by its map name
        self.assertEqual(recs['i0002']['depth'], 2)
        self.assertEqual(recs['i0002']['entrances'][0]['via'], ['i0001'])
        self.assertEqual(recs['i0002']['bugs'], ['SYN-9'])    # linked by its name
        self.assertEqual(recs['i0002']['legacy'], {'converted': None, 'known': False})
        # Vault is reached directly from cell 0,0 (depth 1) and also through the cellar (depth 3): the shallowest wins
        self.assertEqual(recs['i0003']['depth'], 1)
        self.assertEqual({e['cell'] for e in recs['i0003']['entrances']}, {'0,0', '2,2'})

    def test_without_a_census_there_are_no_interior_links_and_nothing_is_invented(self):
        doc = cp.ingest(self.out, progress=progress_doc(), metrics=metrics_layer(), now=NOW)
        self.assertEqual(doc['interiors'], [])
        self.assertEqual(doc['cells']['2,2']['entrances'], [])

    def test_loops_and_depth_are_bounded(self):
        census = census_doc()
        names = ['n%d' % i for i in range(12)]
        census['interiors'] = {n: {'name': n, 'set': 'vvardenfell', 'counts': {}, 'placements': 0, 'unique_meshes': 0,
                                   'doors': [{'ref': i, 'object': 'd', 'pos': None, 'to': names[(i + 1) % 12]}]}
                               for i, n in enumerate(names)}
        census['cells']['2,2']['doors'] = [{'ref': 1, 'object': 'd', 'pos': None, 'to': 'n0'}]
        doc = ingest(self.out, census=census)
        depth, node = 0, doc['cells']['2,2']['entrances'][0]
        while node['children']:
            node = node['children'][0]
            depth += 1
        self.assertEqual(depth, cp.MAX_DEPTH - 1)


class ServeTests(unittest.TestCase):
    def test_progress_is_served_from_its_folder_and_read_again_on_every_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / 'cell-progress.json').write_text('{"generated": "one"}')
            (t / 'next.json').write_text('{"n": 1}')
            (t / 'secret.json').write_text('no')
            ts.Handler.data_dir, ts.Handler.maps_dir, ts.Handler.metrics = None, None, None
            ts.Handler.progress_dir = ts.progress_folder(t / 'cell-progress.json')     # a file path means its folder
            server = ThreadingHTTPServer(('127.0.0.1', 0), ts.Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = 'http://127.0.0.1:%d' % server.server_address[1]

            def get(path):
                try:
                    with urllib.request.urlopen(base + path) as r:
                        return r.status, r.read()
                except urllib.error.HTTPError as e:
                    return e.code, b''
            try:
                self.assertEqual(get('/data/cell-progress.json'), (200, b'{"generated": "one"}'))
                (t / 'cell-progress.json').write_text('{"generated": "two"}')          # a new ingest: no restart needed
                self.assertEqual(get('/data/cell-progress.json'), (200, b'{"generated": "two"}'))
                self.assertEqual(get('/data/cell-progress-next.json'), (200, b'{"n": 1}'))
                self.assertEqual(get('/data/cell-progress-curve.png')[0], 404)        # not written yet
                self.assertEqual(get('/data/secret.json')[0], 404)
                self.assertEqual(get('/amiwind-toolkit/chim-head.js')[0], 200)
                ts.Handler.progress_dir = None
                self.assertEqual(get('/data/cell-progress.json')[0], 404)             # no --progress: nothing served
            finally:
                ts.Handler.progress_dir = None
                server.shutdown()
                server.server_close()


class CompleteAndPageTests(unittest.TestCase):
    """Cell complete / terrain complete, the per-type table, the generated public page and its policy."""
    KIT = ROOT / 'amiwind-toolkit'
    AUD = {'seam_tears': {'status': 'passed'}}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    LIT = {'mode': 'baked', 'terrain_faces': 10, 'terrain_lit': 10, 'model_faces': 4, 'model_lit': 4}

    def stats(self, lighting=LIT, **types):
        return {'records_by_type': types, 'records': {'flora': 0}, 'lighting': lighting}

    def doc(self):
        ok = {'placed': 4, 'converted': 4, 'deferred': {}, 'failed': 0, 'skipped': {}}
        cells = {
            '0,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, CONT=ok)},                   # complete
            '1,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, NPC_={
                'placed': 2, 'converted': 0, 'deferred': {'resident conversion': 2}, 'failed': 0, 'skipped': {}})},   # terrain complete
            '2,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=dict(ok, converted=3, deferred={
                'other reason': 1}))},                                                                                # passed
            '3,0': {'converted': True, 'audits': self.AUD},                                                           # passed (no figures)
            '4,0': {'converted': True, 'status': 'hull_pending', 'stats': self.stats(STAT=ok),
                    'audits': {'hull_bevels': {'status': 'not_measured'}}},
            '0,1': {'converted': True, 'audits': {'seam_tears': {'status': 'failed', 'detail': 'tears'}}, 'stats': self.stats(STAT=ok)},
            '1,1': {'converted': False, 'status': 'not_converted', 'errors': ['boom']},
            '2,1': {'converted': True, 'empty': True, 'status': 'empty'},
            '3,1': {'converted': True, 'audits': self.AUD, 'stats': self.stats(
                STAT=dict(ok, skipped={'not in the frame': 1}))},                                                      # skipped: passed only
        }
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'syn-001', 'generated': NOW, 'cells': cells})
        return ingest(self.out)

    def test_status_precedence(self):
        d = self.doc()
        got = {k: d['cells'][k]['chim']['bucket'] for k in d['cells'] if k in ('0,0', '1,0', '2,0', '3,0', '4,0', '0,1', '1,1', '2,1', '3,1')}
        self.assertEqual(got, {'0,0': 'complete', '1,0': 'terrain_complete', '2,0': 'audits_passed', '3,0': 'audits_passed',
                               '4,0': 'hull_policy_pending', '0,1': 'converted_failing', '1,1': 'not_converted',
                               '2,1': 'empty_sea', '3,1': 'audits_passed'})
        self.assertLess(cp.BUCKETS.index('complete'), cp.BUCKETS.index('terrain_complete'))
        self.assertLess(cp.BUCKETS.index('terrain_complete'), cp.BUCKETS.index('audits_passed'))
        h = d['headline']
        self.assertEqual((h['complete'], h['terrain_complete'], h['audits_passed'], h['empty_sea']), (1, 1, 3, 1))
        self.assertEqual(h['done'], h['passed'] + h['empty_sea'])
        self.assertEqual(h['passed'], 5)
        self.assertTrue(d['cells']['0,0']['chim']['successful'])
        self.assertEqual(d['totals']['all']['complete'], 1)

    def test_by_type_ingest_and_markers(self):
        cats = cp.categorize({'DOOR': {'placed': 5, 'converted': 2, 'failed': 0,
                                       'deferred': {'nonvisual source marker': 3}, 'skipped': {}},
                              'CREA': {'placed': 1, 'converted': 0, 'failed': 0, 'deferred': {'creature simulation pending': 1},
                                       'skipped': {}}, 'MISC': {'placed': 2, 'converted': 2, 'failed': 0, 'deferred': {}, 'skipped': {}}})
        self.assertEqual((cats['doors']['placed'], cats['doors']['converted'], cats['markers']['placed']), (2, 2, 3))
        self.assertEqual(cats['creatures']['deferred'], {'creature simulation pending': 1})
        self.assertEqual(cats['items']['placed'], 2)
        d = self.doc()
        self.assertEqual(d['cells']['1,0']['categories']['npcs']['deferred'], {'resident conversion': 2})
        isl = d['totals']['islands'][0]['by_category']
        self.assertEqual(isl['npcs']['placed'], 2)
        self.assertIsNone(d['cells']['3,0']['categories'])

    def test_markers_never_block_completion_and_islands_are_reported_apart(self):
        ok = {'placed': 3, 'converted': 3, 'deferred': {}, 'failed': 0, 'skipped': {}}
        mk = {'placed': 2, 'converted': 0, 'deferred': {'nonvisual source marker': 2}, 'failed': 0, 'skipped': {}}
        self.assertFalse(cp.MARKERS_BLOCK_COMPLETE)
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'b', 'generated': NOW, 'cells': {
            '0,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, DOOR=mk)}}})
        d = ingest(self.out)
        self.assertEqual(d['cells']['0,0']['chim']['bucket'], 'complete')
        self.assertEqual(d['cells']['0,0']['categories']['markers']['placed'], 2)
        isl = d['headline']['islands']
        self.assertEqual(len(isl), 1)
        self.assertEqual((isl[0]['name'], isl[0]['cells'], isl[0]['done'], isl[0]['complete']), ('Vvardenfell', 25, 1, 1))
        md, doc, text = self.render()
        self.assertIn('not drawn, not required', text)

    def test_light_emitters_without_a_mesh_keep_blocking_and_not_converted_is_never_done(self):
        ok = {'placed': 3, 'converted': 3, 'deferred': {}, 'failed': 0, 'skipped': {}}
        lamp = {'placed': 5, 'converted': 3, 'deferred': {'nonvisual source marker': 2}, 'failed': 0, 'skipped': {}}
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'b', 'generated': NOW, 'cells': {
            '0,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, LIGH=lamp)},
            '1,0': {'converted': False, 'status': 'not_converted', 'errors': ['window mount across a cell edge']}}})
        d = ingest(self.out)
        self.assertEqual(d['cells']['0,0']['chim']['bucket'], 'audits_passed')       # blocked by the lights
        self.assertEqual(d['cells']['0,0']['categories']['lights']['deferred'], {'nonvisual source marker': 2})
        self.assertEqual(d['cells']['0,0']['categories']['markers']['placed'], 0)
        self.assertEqual(d['cells']['1,0']['chim']['bucket'], 'not_converted')
        h = d['headline']
        self.assertEqual((h['not_converted'], h['done']), (1, 1))                     # done = passed 1, not the failure state
        import cell_progress_md as md
        for r in d['cells'].values():
            r['island'] = 1
        self.assertIn('| Not converted | 1 |', md.render(d, 'now'))

    def test_lighting_is_required_for_both_completion_levels(self):
        ok = {'placed': 3, 'converted': 3, 'deferred': {}, 'failed': 0, 'skipped': {}}
        npc = {'placed': 1, 'converted': 0, 'deferred': {'resident conversion': 1}, 'failed': 0, 'skipped': {}}
        meshless = {'placed': 2, 'converted': 0, 'deferred': {
            'light without a mesh: no CHIM light path yet (CHIM-MESHLESS-LIGHTS-33)': 2}, 'failed': 0, 'skipped': {}}
        cen = census_doc()
        cen['cells']['0,0']['lights'] = {'placed': 2, 'by_class': {'pure_light': {'mesh': 0, 'meshless': 2}},
                                         'styles': {'0': 2}, 'animated': 0}
        cen['cells']['1,0']['lights'] = cen['cells']['0,0']['lights']
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'b', 'generated': NOW, 'cells': {
            '0,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, LIGH=meshless)},        # baked: complete
            '1,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(None, STAT=ok, LIGH=meshless)},  # today: unlit
            '2,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(STAT=ok, NPC_=npc)},             # terrain complete
            '3,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(dict(self.LIT, model_lit=2), STAT=ok, NPC_=npc)},
            '4,0': {'converted': True, 'audits': self.AUD, 'stats': self.stats(dict(self.LIT, mode='lamps'), STAT=ok)}}})
        d = ingest(self.out, census=cen)
        c = d['cells']
        self.assertEqual(c['0,0']['lighting']['status'], 'lit')
        self.assertEqual(c['0,0']['chim']['bucket'], 'complete')          # the light-path deferral is judged by the audit
        self.assertEqual(c['1,0']['lighting']['status'], 'unlit')
        self.assertTrue(c['1,0']['lighting']['assumed'])
        self.assertEqual(c['1,0']['lighting']['reach'], {'baked': 0, 'lamp_table': 0, 'none': 2})
        self.assertEqual(c['1,0']['chim']['bucket'], 'complete_unlit')    # everything but the lighting: awaiting lighting
        self.assertTrue(c['1,0']['chim']['blockers'][0].startswith('lighting unlit'))
        self.assertEqual(c['2,0']['chim']['bucket'], 'terrain_complete')
        self.assertEqual(c['3,0']['lighting']['status'], 'partial')      # half the model faces lit
        self.assertEqual(c['3,0']['chim']['bucket'], 'terrain_complete_unlit')
        self.assertEqual(c['4,0']['lighting']['status'], 'lit')          # no light sources, every surface lit
        lt = d['headline']['lighting']
        self.assertEqual((lt['status']['lit'], lt['status']['partial'], lt['status']['unlit']), (3, 1, 1))
        self.assertEqual(lt['lights']['pure_light'], {'mesh': 0, 'meshless': 4})
        self.assertEqual(d['headline']['islands'][0]['lighting']['status']['lit'], 3)
        self.assertIn('lighting', cp.export_csv(d).splitlines()[0].split(','))
        import cell_progress_md as md
        for r in c.values():
            r['island'] = 1
        text = md.render(d, 'now')
        self.assertIn('Lighting: lit 3, partial 1, unlit 1', text)
        self.assertIn('### Lighting', md.policy_section(text))
        for label in (cp.COMPLETE_UNLIT_LABEL, cp.TERRAIN_COMPLETE_UNLIT_LABEL):
            self.assertIn('- %s: 1' % label, text)
            self.assertIn('| %s | 1 |' % label, text)
            self.assertIn(label.lower(), md.policy_section(text))
        self.assertEqual(d['headline']['done'], 5)                        # both awaiting-lighting cells count as done
        self.assertEqual((d['headline']['complete_unlit'], d['headline']['terrain_complete_unlit']), (1, 1))
        self.assertEqual((d['headline']['eligible'], d['headline']['eligible_release']),
                         (5, cp.eligible_release(None, cp.working_version())))
        self.assertIn('**Conversion-eligible: 5 of 25**', text)
        self.assertIn('Eligible for the next release = every done cell', md.policy_section(text))
        self.assertIn('empty_sea', cp.ELIGIBLE)
        self.assertEqual(d['headline']['eligible'], d['headline']['done'])
        self.assertIn("if (f === 'eligible')", (self.KIT / 'world-map.html').read_text(encoding='utf-8'))

    def test_awaiting_lighting_precedence(self):
        order = ('complete', 'terrain_complete', 'complete_unlit', 'terrain_complete_unlit', 'audits_passed')
        self.assertEqual([b for b in cp.BUCKETS if b in order], list(order))
        self.assertTrue(all(b in cp.SUCCESS for b in order))
        rec = {'chim': {'converted': True}, 'lighting': {'status': 'unlit', 'reason': 'x'},
               'categories': cp.categorize({'STAT': {'placed': 1, 'converted': 1, 'deferred': {}, 'failed': 0, 'skipped': {}}})}
        self.assertEqual(cp.completion_level(rec), 'complete_unlit')
        rec['lighting']['status'] = 'lit'
        self.assertEqual(cp.completion_level(rec), 'complete')
        rec['categories']['statics']['deferred'] = {'other': 1}
        self.assertIsNone(cp.completion_level(rec))                     # something else missing: not awaiting lighting

    def test_zebra_only_for_the_awaiting_lighting_statuses(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        rows = re.findall(r"^  (\w+): \['(#[0-9a-f]{6})', '([^']*)'(, CHIM_ZEBRA)?\]", page, re.M)
        zebra = {k for k, _, _, z in rows if z}
        self.assertEqual(zebra, {'complete_unlit', 'terrain_complete_unlit'})
        self.assertIn('awaiting lighting', ' '.join(t for _, _, t, _ in rows))
        self.assertIn("chimCls(c) === 'complete_unlit'", page)      # white border like Cell complete
        self.assertIn('<script src="zebra.js"></script>', page)
        head = (self.KIT / 'chim-head.js').read_text(encoding='utf-8')
        self.assertIn("['complete_unlit', 'cell complete, awaiting lighting'", head)
        # the shared tile is the inspector's markup-zone tile
        tile = (self.KIT / 'zebra.js').read_text(encoding='utf-8')
        insp = (self.KIT / 'map-inspector.html').read_text(encoding='utf-8')
        for part in ('tile.width=12;tile.height=12', 't.lineWidth=4', 't.moveTo(-3,12);t.lineTo(12,-3);t.moveTo(3,15);t.lineTo(15,3)', "'#444b53'"):
            self.assertIn(part, insp)
            self.assertIn(part, tile.replace(' ', ''))

    def test_kept_as_chain_passes(self):
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'b', 'generated': NOW, 'cells': {
            '0,0': {'converted': True, 'audits': {'hull_bevels': {'status': 'failed', 'outcome': cp.KEPT_CHAIN_OUTCOME}}}}})
        c = ingest(self.out)['cells']['0,0']
        self.assertEqual(c['audits']['hull_bevels']['status'], 'passed')
        self.assertEqual(c['audits']['hull_bevels']['outcome'], cp.KEPT_CHAIN_OUTCOME)
        self.assertEqual(c['chim']['bucket'], 'audits_passed')

    def render(self):
        import cell_progress_md as md
        d = self.doc()
        for r in d['cells'].values():       # the page counts island 1
            r['island'] = 1
        return md, d, md.render(d, '2026-10-09 06:00 +0300')

    def test_page_renders_from_a_fixture_and_is_deterministic(self):
        md, d, text = self.render()
        self.assertEqual(text, md.render(d, '2026-10-09 06:00 +0300'))
        self.assertTrue(text.startswith(md.HEADER))
        self.assertRegex(text, r'\*\*Conversion/audit progress: \d+ of 25 \(')
        for needle in ('Cell complete: 1', 'Terrain complete: 1', 'Empty sea: 1', 'Hull policy pending', 'Per object type',
                       'Failures by mechanism class', 'Seam tears', 'Generated 2026-10-09 06:00 +0300', 'Tracker data generated'):
            self.assertIn(needle, text)
        self.assertEqual(text, '\n'.join(x.rstrip() for x in text.split('\n')))
        self.assertNotIn('\r', text)

    def test_policy_section_matches_the_constants(self):
        md, d, text = self.render()
        pol = md.policy_section(text)
        self.assertEqual(pol, '\n'.join(x.rstrip() for x in md.policy_lines()) + '\n')
        self.assertIn('depth of %d or more' % cp.HULL_CHAIN_DEPTH_LIMIT, pol)
        for label in cp.MECHANISMS.values():
            self.assertIn(label, pol)
        for label in (cp.COMPLETE_LABEL, cp.TERRAIN_COMPLETE_LABEL):
            self.assertIn(label, pol)
        for word in ('NPCs', 'Creatures', 'markers', 'Empty sea', 'count as done'):
            self.assertIn(word, pol)
        self.assertEqual(md.check(text), [])
        self.assertTrue(md.check(text.replace('Import policy', 'Import policies')))

    def test_inclusion_requires_packaged_evidence_not_a_plan_or_audit(self):
        md, d, _ = self.render()
        key = next(k for k, c in d['cells'].items() if cp.on_map(c) and c['chim']['bucket'] != 'ocean')
        ledger = {'builds': [
            {'version': 'planned', 'state': 'planned', 'evidence_sha256': 'a' * 64,
             'cells': {key: {'state': 'included'}}},
            {'version': 'no-receipt', 'state': 'packaged', 'cells': {key: {'state': 'included'}}},
            {'version': 'verified', 'state': 'packaged', 'evidence_sha256': 'b' * 64,
             'cells': {key: {'state': 'included'}, '999,999': {'state': 'included'}}}]}
        text = '\n'.join(md.inclusion_lines(d, ledger))
        self.assertIn('| verified | packaged | 1 (4.0 %) |', text)
        self.assertNotIn('| planned |', text)
        self.assertNotIn('| no-receipt |', text)

    def test_page_has_no_private_content(self):
        md, d, text = self.render()
        self.assertEqual(md.private_hits(text), [])
        self.assertIsNone(re.search(r'\b[A-Za-z]:[\\/]|/vol\b', text))
        self.assertTrue(md.private_hits('see C' + ':' + chr(92) + 'x' + chr(92) + 'y'))
        self.assertTrue(md.private_hits('mounted at /vol/ws'))

    def test_committed_page_is_current_in_form(self):
        import cell_progress_md as md
        page = ROOT / 'docs' / 'chim' / 'CELL_TRACKER.md'
        if page.is_file():
            self.assertEqual(md.check(page.read_bytes().decode('utf-8')), [])

    def test_legend_and_outline_in_the_toolkit(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        head = (self.KIT / 'chim-head.js').read_text(encoding='utf-8')
        for needle in ("complete: ['#7dffa6', 'Fully approved cells", "terrain_complete: ['#7dffa6', 'Fully approved terrain"):
            self.assertIn(needle, page)
        self.assertIn("['complete', 'Fully approved cells'", head)
        self.assertIn("['terrain_complete', 'Fully approved terrain'", head)
        self.assertIn("FULL_CELLS = 'Fully approved cells:'", head)         # the headline rows say it too (display text only)
        self.assertIn("FULL_TERRAIN = 'Fully approved terrain:'", head)
        # the white outline is drawn around complete cells only; the legacy full-town border is dashed amber
        self.assertIn("function chimIsComplete(c) { return chimCls(c) === 'complete' || chimCls(c) === 'complete_unlit'; }", page)
        self.assertIn('groupOutline(g, list.filter(c => chimIsComplete(c) && chimVisible(c)));', page)
        self.assertIn("data.cells.filter(c => c.map === 'full'), 'dashed')", page)
        self.assertIn("legacy full town/area map (dashed amber border", page)
        self.assertNotIn('full town/area map (white border', page)


class ReleaseUiTests(unittest.TestCase):
    """The maintainer's release field, the legend filter, the reference file, and tracking your own build."""
    KIT = ROOT / 'amiwind-toolkit'

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / 'out'
        self.addCleanup(self._tmp.cleanup)

    def doc(self):
        ok = {'placed': 2, 'converted': 2, 'deferred': {}, 'failed': 0, 'skipped': {}}
        aud = {'seam_tears': {'status': 'passed'}}
        cells = {'0,0': {'converted': True, 'audits': aud, 'stats': {'records_by_type': {'STAT': ok}}},
                 '1,0': {'converted': True, 'audits': aud, 'stats': {'records_by_type': {'STAT': ok}}},
                 '2,0': {'converted': True, 'audits': {'seam_tears': {'status': 'failed'}}},
                 '3,0': {'converted': True, 'empty': True, 'status': 'empty'}}
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'syn-1', 'generated': NOW, 'cells': cells})
        return ingest(self.out)

    def release(self, *argv):
        return cp.main(['release', '--out', str(self.out), '--now', '2026-10-09T15:00:00+03:00'] + list(argv))

    def test_release_is_owner_set_dated_and_survives_ingest(self):
        d = self.doc()
        self.assertFalse((self.out / 'releases.json').exists())                 # results and ingest never create it
        self.assertTrue(all(c['release'] is None for c in d['cells'].values()))
        self.assertEqual(self.release('--version', 'v0.0.34', '--cells', '0,0 3,0'), 0)
        rel = json.loads((self.out / 'releases.json').read_text())
        self.assertEqual(rel['cells']['0,0'], {'release': 'v0.0.34', 'date': '2026-10-09', 'who': 'owner', 'shipped': False})
        hist = [json.loads(x) for x in (self.out / 'history.jsonl').read_text().splitlines()]
        last = [h for h in hist if h.get('type') == 'release'][-1]
        self.assertEqual((last['who'], last['date'], last['release']), ('owner', '2026-10-09T15:00:00+03:00', 'v0.0.34'))
        # new conversion results and a fresh ingest keep it; the release line does not confuse the count history
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'syn-2', 'generated': NOW, 'cells': {
            '0,0': {'converted': True, 'audits': {'seam_tears': {'status': 'failed'}}}}})
        d = ingest(self.out)
        self.assertEqual(d['cells']['0,0']['release']['name'], 'v0.0.34')
        self.assertEqual(d['cells']['0,0']['release']['who'], 'owner')
        self.assertEqual(json.loads((self.out / 'releases.json').read_text())['cells']['0,0']['release'], 'v0.0.34')
        self.assertTrue(d['history'])
        row = [r for r in d['releases'] if r['release'] == 'v0.0.34'][0]
        self.assertEqual((row['approved'], row['empty_sea'], row['failing']), (2, 1, 1))

    def test_bulk_selectors(self):
        d = self.doc()

        def keys(*spec):
            return cp.RL.resolve(d['cells'], list(spec), cp.ELIGIBLE_SELECT)
        self.assertEqual(keys('0,0', '1,0'), ['0,0', '1,0'])
        self.assertEqual(keys('eligible'), ['0,0', '1,0', '3,0'])                # passed cells and empty sea, not the failing one
        self.assertEqual(keys('status:converted_failing'), ['2,0'])
        self.assertEqual(keys('unassigned'), keys('all'))
        self.assertEqual(self.release('--version', 'v0.0.34', '--cells', 'eligible'), 0)
        self.assertEqual(self.release('--version', 'v0.0.34', '--cells', '3,0', '--clear'), 0)
        d = ingest(self.out)
        self.assertEqual(sorted(k for k, c in d['cells'].items() if c['release']), ['0,0', '1,0'])
        self.assertEqual(cp.RL.resolve(d['cells'], ['release:v0.0.34'], cp.ELIGIBLE_SELECT), ['0,0', '1,0'])
        with self.assertRaises(ValueError):
            keys('nonsense')
        self.assertEqual(self.release('--version', 'v0.0.34', '--cells', 'nonsense'), 2)
        self.assertEqual(self.release('--version', 'v0.0.33', '--cells', 'shipped-towns', '--shipped'), 2)   # no town cells in the fixture

    def test_shipped_towns_seed_is_the_frame_coverage(self):
        """v0.0.33 = every cell the shipped towns' CHIM frames cover, not only the cells that own placements."""
        run = self.out.parent / 'run'
        frame = {'cell': [2, 2], 'centre': [2 * 8192 + 4096.0, 2 * 8192 + 4096.0], 'grain': 256, 'low': [-3072.0, -3072.0],
                 'nx': 24, 'ny': 24}
        path = ch.frame_path(frame['cell'])
        write(run / 'chim-receipt.json', {'areas': ['balmora'], 'builder': 'chim', 'chim_version': '9.9.9', 'placements': 5,
                                          'models': 2, 'frames': [{'frame': frame, 'placements': 5}]})
        # a 24 x 24 chunk grid of 256 Quake units (4 per Morrowind unit) is 3 x 3 cells; only the middle cell owns placements
        per = [{'frame': path, 'cell': [i, j], 'owned': 1 if 8 <= i < 16 and 8 <= j < 16 else 0, 'terrain_faces': 10,
                'placed_faces': 20, 'bytes': 100} for i in range(24) for j in range(24)]
        write(run / 'chim-stats.json', {'chim_version': '9.9.9', 'world_format': '0.5', 'chunks': {'per_chunk': per}})
        d = ingest(self.out, ['syn=%s' % run])
        # the geometry, worked out here independently: x and y reach centre +- 12288 Morrowind units = cells 1, 2 and 3
        expected = sorted('%d,%d' % (x, y) for x in (1, 2, 3) for y in (1, 2, 3))
        self.assertEqual(d['area_cover']['balmora'], expected)
        self.assertEqual(d['area_cells']['balmora'], ['2,2'])                   # converted: owns placements
        self.assertEqual(self.release('--version', 'v0.0.33', '--cells', 'shipped-towns', '--shipped'), 0)
        d = ingest(self.out)
        shipped = sorted(k for k, c in d['cells'].items() if c['release'] and c['release']['shipped'])
        self.assertEqual(shipped, expected)                                    # the seed equals the frame coverage
        self.assertTrue(all(d['cells'][k]['release']['name'] == 'v0.0.33' for k in shipped))
        self.assertTrue([r for r in d['releases'] if r['release'] == 'v0.0.33'][0]['shipped'])

    def test_page_has_a_per_release_table(self):
        import cell_progress_md as md
        d = self.doc()
        for r in d['cells'].values():
            r['island'] = 1
        self.assertIn('No cells are assigned in this planning ledger.', md.render(d, 'now'))
        self.release('--version', 'v0.0.34', '--cells', 'eligible')
        d = ingest(self.out)
        for r in d['cells'].values():
            r['island'] = 1
        text = md.render(d, 'now')
        self.assertIn('## Release assignments', text)
        self.assertRegex(text, r'\| v0\.0\.34 \| open \| 3 \|')
        self.assertEqual(md.private_hits(text), [])

    def test_legend_filter_presets_and_releases_in_node(self):
        import shutil
        import subprocess
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js unavailable; the legend checks need an existing interpreter')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_cell_progress_legend.js'), str(self.KIT / 'chim-legend.js')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('legend ok', r.stdout)

    def test_interior_tracker_in_node(self):
        import shutil
        import subprocess
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js unavailable; the interior tracker checks need an existing interpreter')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_interior_tracker.js'), str(self.KIT)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('interior tracker ok', r.stdout)

    def test_expansion_views_in_node(self):
        import shutil
        import subprocess
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js unavailable; the expansion view checks need an existing interpreter')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_expansion_views.js'), str(self.KIT)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('expansion views ok', r.stdout)

    def test_map_page_has_the_view_switch_and_the_mournhold_screen(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for needle in ('<script src="expansion-views.js">', 'id="viewswitch"', 'id="viewrates"', 'id="mournholdview"', 'id="mhmap"',
                       'id="mainview"'):
            self.assertIn(needle, page)

    def test_toolkit_header_is_unchanged_from_the_lighting_branch(self):
        # Project rule (2026-10-09): the Toolkit's logo header (logo, "Toolkit", "Last updated with AmiWind ...", the World / Local /
        # 3D Inspector buttons, the browser note, then the headline line and chips) keeps its layout, logo, fonts and colours.
        # New controls go below it or into the legend panel. These fingerprints are those of the lighting branch
        # (v0.0.34-chim-light); change them only on purpose, together with the header.
        import hashlib
        index = (self.KIT / 'index.html').read_text(encoding='utf-8')
        header = re.search(r'<header\b.*?</header>', index, re.S).group(0)
        css = ''.join(re.findall(r'[^{}]*header[^{}]*\{[^}]*\}', index))
        css = re.sub(r'Last updated with AmiWind v\d+\.\d+\.\d+', 'Last updated with AmiWind vX', css)
        sha = lambda text: hashlib.sha256(text.encode('utf-8')).hexdigest()
        # The version number is not layout: tools/toolkit_version.py bumps it when the Toolkit changes in a release
        # (fingerprint of the lighting branch's header with its v0.0.33 written as vX).
        header = re.sub(r'Last updated with AmiWind v\d+\.\d+\.\d+', 'Last updated with AmiWind vX', header)
        # 2026-10-10 (maintainer): one more tab button, "Monitor" (amiwind-toolkit/monitor.html), after 3D Inspector; nothing
        # else in the header changed (the CSS rules are the lighting branch's; the CSS fingerprint also spans the header
        # markup up to the first script brace, so it moves with the new button).
        # 2026-10-11 (maintainer): one more tab button, "Mesh Compare" (amiwind-toolkit/mesh-compare.html), after Monitor;
        # nothing else changed (same reason the CSS fingerprint moves with it).
        # 2026-10-11 (maintainer): the "Everything here runs in your browser ..." sentence moved behind a small grey circled "?"
        # (the same text as its mouseover title); nothing else changed.
        # 2026-10-28 (maintainer: "reload throws you back into the World"): mark() keeps the open tab in the address
        # (TOOLKIT-RELOAD-WORLD-55); the header markup and its CSS are unchanged, the CSS fingerprint moves because it
        # spans the script up to the first closing brace, inside mark().
        # 2026-11-11 (maintainer, TOOLKIT-HELP-BUTTON-INERT-64): the round "?" is a real help button, placed next to the word Toolkit.
        # 2026-12-10 (maintainer, TOOLKIT-PROGRESS-GALLERY-73): "Monitor" is named "Build Monitor"; Seam Check, Gallery and Live
        # Feed buttons after Mesh Compare; in a narrow window the buttons fold behind a three-line menu button (header.js
        # burger), and a Game button first. The logo, the word Toolkit, the version line and the help button are unchanged.
        # 2026-12-13 (maintainer, NPC-FACE-GALLERY-RANKED-73): one more tab button, "Faces" (amiwind-toolkit/faces.html, the
        # NPC gallery's stills ranked and marked), after Gallery; nothing else in the header changed.
        # 2026-12-21 (maintainer, TOOLKIT-PLAYTEST-LAUNCHER-75): one more tab button, "Playtest" (amiwind-toolkit/playtest.html,
        # start an automated playtest and follow it), after Live Feed; nothing else in the header changed.
        # 2026-12-23 (maintainer, TOOLKIT-TRACKER-TAB-76): one more tab button, "Dev Tracker" (amiwind-toolkit/tracker.html,
        # the bug register as one table), after Playtest; nothing else in the header changed.
        # 2026-12-26 (maintainer, TOOLKIT-GAME-MAP-DRAW-77): one more tab button, "Map" (amiwind-toolkit/map.html, the game's
        # map from the player's own files with the path editor), after 3D Inspector; nothing else in the header changed.
        # TOOLKIT-SERIAL-TERMINAL-PAGE-78 adds Serial after Build Monitor. The rest of the header is unchanged.
        self.assertEqual(sha(header), '227b8016581b8d385422109ad13aa6d896704e5ed915fc873809e3050d13f490')
        # 2026-11-10 (maintainer, TOOLKIT-DLC-VIEWS-64): auto-refresh.js loaded by every page; the CSS fingerprint moves with the
        # script tag, the header markup and its rules are unchanged.
        # 2026-11-11 (maintainer): the help button's rule and the frame comment; the header rules themselves are unchanged.
        # 2026-12-10 (maintainer, TOOLKIT-PROGRESS-GALLERY-73): moves with the new buttons and the menu button above (the
        # fingerprint spans the header markup), and the page buttons wrap instead of widening the page (the comment above
        # their rule names header.js); the header rules themselves are unchanged.
        # 2026-12-13 (maintainer, NPC-FACE-GALLERY-RANKED-73): moves with the Faces button above (the fingerprint spans the
        # header markup); the header rules themselves are unchanged.
        # 2026-12-21 (maintainer, TOOLKIT-PLAYTEST-LAUNCHER-75): moves with the Playtest button above (the fingerprint spans the
        # header markup); the header rules themselves are unchanged.
        # 2026-12-23 (maintainer, TOOLKIT-TRACKER-TAB-76): moves with the Dev Tracker button above (the fingerprint spans the
        # header markup); the header rules themselves are unchanged.
        # 2026-12-26 (maintainer, TOOLKIT-GAME-MAP-DRAW-77): moves with the Map button above, its frame and the tab list in
        # the script (the fingerprint spans the markup and the script up to its braces); the header rules are unchanged.
        # The fingerprint includes the new Serial button, frame and tab list. The CSS rules are unchanged.
        self.assertEqual(sha(css), 'c2748584ae8bd3a8885716ab1b214e8ba516c53fb2e120cc2f19603469500f6d')
        head = (self.KIT / 'chim-head.js').read_bytes()
        # K-OCEAN (v0.0.36) added the open-sea row on purpose; TRACKER-OCEAN-COUNTED-DONE-36 (maintainer, 2026-10-11) made it silver and renamed it.
        # 2026-10-17: the approved row's label reads "maintainer-approved" (public wording); nothing else changed.
        # 2026-10-22 (maintainer): the sea-in-game row (sea colour with stripes) and its chip, shown only when the data has the count.
        # 2026-10-22 (maintainer, TOOLKIT-LEGEND-STATES-UNCLEAR-48): the chips grouped under three headers (In the game, Not in the
        # game yet, Beyond the world's edge: settled), zero-count chips in a "More states" fold-out; old data keeps the flat row.
        # 2026-11-10 (maintainer, TOOLKIT-DLC-VIEWS-64): one row per land (Vvardenfell, Solstheim, Mournhold) and one for the
        # build, the two approved statuses relabelled "Fully approved cells/terrain" (display text only), a short legend.
        # 2026-11-10 (TOOLKIT-HEADLINE-ROWS-INLINE-64): the rows are block elements (div) with their layout CSS shipped in the script.
        # 2026-11-17 (maintainer, TOOLKIT-DLC-VIEWS-64): the Solstheim and Mournhold rows read the rooms and cells of the view
        # switch's cards (expansion-views.js completion, sent with the headline); the header block and its layout are unchanged.
        # 2026-11-19 (maintainer, TOOLKIT-EXPANSION-COMPLETION-67): one unified count when the data's readiness is given: every
        # land in the same three columns (open terrain, rooms, total ready), a row for all lands, the audit figures on the line
        # under each land; without readiness the rows are as before, and the header block and its layout are unchanged.
        # 2026-11-20 (maintainer, TRACKER-ROOM-MAPS-NOT-READY-67): the line under each land names its special interiors (ready
        # rooms in the game as room maps of our own, from the data); the header block and its layout are unchanged.
        # 2026-11-27 (maintainer, TOOLKIT-PROGRESS-MWSCRIPT-MASTERS-69): each land's block gains the game's scripts of its
        # game file in the same style (ready, used in the original, run, AmiWind adaptation, not yet), the scripts the
        # original never runs on a line of their own, never counted, and the All lands row the functions' effect in play;
        # drawn only when the data carries the script summary; the header block and its layout are unchanged.
        # 2026-12-10 (maintainer, TOOLKIT-COMPLETION-GOTY-73): the all-lands row moves to the top as the Full Morrowind Game of
        # the Year Edition, the three lands hang under it as a tree; an arrow folds the whole block to its one row (folded on
        # the first visit, remembered), and each land folds on its own; the figures and the header block are unchanged.
        self.assertEqual(hashlib.sha256(head).hexdigest(), 'dcfb0e99059b05828c05ed7a2d826bde099adb2653a9e7de8eae0d2dc9876abf')

    def test_one_header_for_every_toolkit_page(self):
        # The shared header (header.js) is the logo block of index.html: same logo file, same version line. Pages opened on their
        # own mount it with their name as the subtitle; embedded pages show nothing (the index header is above them).
        header = (self.KIT / 'header.js').read_text(encoding='utf-8')
        index = (self.KIT / 'index.html').read_text(encoding='utf-8')
        logo = re.search(r'<img src="([^"]+)" alt="AmiWind">', index).group(1)
        version = re.search(r'<small id="toolkit-version"[^>]*>([^<]+)</small>', index).group(1)
        self.assertIn("const LOGO = '%s';" % logo, header)
        self.assertIn("const VERSION_TEXT = '%s';" % version, header)
        self.assertIn('Everything here runs in your browser.', header)
        world = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        self.assertIn('<script src="header.js"></script>', world)
        self.assertIn("AmiWindToolkitHeader.mount('World Map')", world)
        inspector = (self.KIT / 'map-inspector.html').read_text(encoding='utf-8')
        self.assertIn('<script src="header.js" data-subtitle="3D Map Inspector" data-hide="header h1"></script>', inspector)
        # the page's own script is still the first plain <script> (tests/test_polycount_markup.js evaluates it)
        self.assertNotRegex(inspector.split('<script>')[0], r'<script>')
        self.assertIn('root.parent !== root', header)                  # embedded pages stay as they are
        exporter = (ROOT / 'tools' / 'export_mesh_inspection.py').read_text(encoding='utf-8')
        self.assertIn('header.js', exporter)                           # the standalone export inlines it

    def test_status_strip_above_the_map(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for needle in ('id="strip"', 'id="stdot"', 'id="stlabel"', 'Source: <span id="stsrc">', 'Last updated: <span id="stupd">', 'id="stago"',
                       'Auto-update: <label>', 'id="stauto"', 'function stripRender()', 'setInterval(stripRender, 1000)', 'stripError = true',
                       "stripError = !(await loadChim(true))", "'live build folder (file, no server)'", 'st.updated_epoch'):
            self.assertIn(needle, page, needle)
        self.assertEqual(page.count('id="chimlive"'), 1)             # one switch, in the strip
        self.assertLess(page.index('id="strip"'), page.index('<div id="controls">'))       # visible even with the controls folded
        import live_tracker as lt
        self.assertIn("updated_epoch=round(time.time(), 1)", (ROOT / 'tools' / 'live_tracker.py').read_text(encoding='utf-8'))
        self.assertTrue(lt.INTERVAL == 10)

    def test_map_fits_the_window_and_folds_its_controls(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for needle in ('id="zoomfit"', 'id="zoomreset"', 'const MIN_ZOOM = 0.2', 'function fitCanvas(g)', 'window.innerHeight, docTop', 'window.ChimLegend.mapLayout', 'new ResizeObserver', 'SCROLLBARS = false', 'ringLabelsVisible(px)',
                       'function viewFit()', "'amiwind-map-view-1'", 'function viewRestore()', 'LABEL_MIN_PX = 16', 'cellPx(g) < LABEL_MIN_PX',
                       'id="ctltoggle"', 'id="controls"', "'amiwind-map-controls-1'", 'window.innerHeight >= 900'):
            self.assertIn(needle, page, needle)
        self.assertNotIn('view.z = Math.max(1, Math.min(16', page)        # the zoom floor is MIN_ZOOM, not 1
        # the header and its rows stay in the page: the controls are only wrapped
        self.assertEqual(page.count('<div id="controls">'), 1)

    def test_mesh_chart_does_not_draw_before_its_data_arrives(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        self.assertIn("const ser = chim && chimMeshSeries(); if (!ser || !ser.spiral.length) return;", page)
        self.assertIn('async function loadChimCurve()', page)
        self.assertIn("$('chimpanel').innerHTML = chimOverview();", page)            # redrawn when the curve lands
        # no canvas is written while there is no series
        self.assertIn("(ser ? '<div class=\"meshpanel\">", page)

    def test_map_page_wires_the_legend_controls(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for needle in ('<script src="chim-legend.js">', 'id="chimpreset"', 'id="legall"', 'id="legnone"', 'id="chimrelease"',
                       'id="relsummary"', 'data-k="', 'Release: ', 'id="chimreffile"', "'compare'", 'legendSave', 'localStorage'):
            self.assertIn(needle, page, needle)
        self.assertIn('amiwind-toolkit/chim-legend.js', json.loads((ROOT / 'tools' / 'release-files.json').read_text()))

    def test_reference_file_has_only_the_allowed_content(self):
        import cell_progress_ref as ref
        d = self.doc()
        for r in d['cells'].values():
            r['island'] = 1
        d['headline']['islands'] = [{'name': 'Vvardenfell', 'cells': 4, 'done': 3}]
        built = ref.build(d)
        self.assertEqual(built['format'], ref.REFERENCE_FORMAT)
        self.assertEqual(set(built['cells']['0,0']) - set(ref.CELL_KEYS), set())
        self.assertEqual(ref.check(ref.dumps(built)), [])
        self.assertNotIn('detail', ref.dumps(built))
        bad = json.loads(ref.dumps(built))
        bad['cells']['0,0']['path'] = 'x'
        self.assertTrue(ref.check(json.dumps(bad)))
        for leak in ('C:' + chr(92) + 'x', '/vol/build', 'amiwind-example-001', 'someone@example.org'):
            bad = json.loads(ref.dumps(built))
            bad['cells']['0,0']['name'] = leak
            self.assertTrue(ref.check(json.dumps(bad, indent=1)), leak)
        self.assertEqual(ref.compare(d['cells'], built)['0,0'], 'same')
        built['cells']['0,0']['status'] = 'not_started'
        self.assertEqual(ref.compare(d['cells'], built)['0,0'], 'better')
        self.assertEqual(cp.main(['publish', '--out', str(self.out), '--file', str(self.out / 'ref.json')]), 0)
        self.assertEqual(cp.main(['check-reference', '--file', str(self.out / 'ref.json')]), 0)

    def test_committed_reference_file_is_clean(self):
        import cell_progress_ref as ref
        page = ROOT / ref.REFERENCE_PATH
        if page.is_file():
            self.assertEqual(ref.check(page.read_bytes().decode('utf-8')), [])
            self.assertIn(ref.REFERENCE_PATH, json.loads((ROOT / 'tools' / 'release-files.json').read_text()))

    def test_a_build_writes_its_own_progress_and_the_server_finds_it(self):
        import cell_progress_build as cb
        import toolkit_serve as srv
        build = Path(self._tmp.name) / 'build'
        chim_run(build / 'chim-world')
        written = cb.write(build / 'chim-world', build / 'toolkit', label='my build', now=NOW)
        self.assertEqual(written, build / 'toolkit' / 'cell-progress.json')
        doc = json.loads(written.read_text())
        self.assertEqual(doc['format'], cp.FORMAT)
        self.assertTrue(doc['cells']['2,2']['chim']['converted'])
        self.assertEqual(srv.build_folders(build)[0], (build / 'toolkit').resolve())
        # a tracker problem is a warning, never a failed build
        (build / 'blocked').write_text('a file where the folder should be')
        self.assertIsNone(cb.write(build / 'chim-world', build / 'blocked', now=NOW))

    def test_server_serves_the_reference_next_to_a_build(self):
        import toolkit_serve as srv
        build = Path(self._tmp.name) / 'build'
        (build / 'toolkit').mkdir(parents=True)
        (build / 'toolkit' / 'cell-progress.json').write_text('{}')
        ref = Path(self._tmp.name) / 'cell-progress-reference.json'
        ref.write_text('{"format": "aw-cell-reference-1", "cells": {}}')
        srv.Handler.reference, srv.Handler.progress_dir, srv.Handler.data_dir, srv.Handler.maps_dir, srv.Handler.metrics = (
            ref, build / 'toolkit', None, None, None)
        httpd = srv.ThreadingHTTPServer(('127.0.0.1', 0), srv.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        base = 'http://127.0.0.1:%d' % httpd.server_address[1]
        self.assertEqual(json.loads(urllib.request.urlopen(base + '/data/cell-progress-reference.json').read())['format'],
                         'aw-cell-reference-1')
        self.assertEqual(json.loads(urllib.request.urlopen(base + '/data/cell-progress.json').read()), {})
        srv.Handler.reference = None
        for name in ('cell-progress-reference.json', 'live-status.json'):          # optional files: 204, never a 404 in the console
            answer = urllib.request.urlopen(base + '/data/' + name)
            self.assertEqual((answer.status, answer.read()), (204, b''))


class PlanTests(ReleaseUiTests):
    """The release plan layer: planned / in_build / shipped per cell, generic for any release, never touching conversion status."""

    def plan(self, *argv):
        rc = cp.main(['plan', '--out', str(self.out), '--now', '2026-10-11T09:00:00+03:00'] + list(argv))
        ingest(self.out)                       # the CLI re-ingests from remembered sources; the fixture ingests directly
        return rc

    def ship(self, version):
        rc = cp.main(['ship', '--out', str(self.out), '--release', version, '--now', '2026-10-12T09:00:00+03:00'])
        ingest(self.out)
        return rc

    def read(self):
        return json.loads((self.out / cp.OUT_FILES['progress']).read_text(encoding='utf-8'))

    def test_plan_is_its_own_layer_and_keeps_conversion_status(self):
        before = self.doc()
        self.assertFalse((self.out / 'plan.json').exists())                          # results and ingest never create it
        self.assertTrue(all(c['plan'] is None for c in before['cells'].values()))
        self.assertEqual((before['plan_next'], before['schema']), (None, 2))
        buckets = {k: c['chim']['bucket'] for k, c in before['cells'].items()}
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '1,0', '--title', '36 Lessons', '--source', 'test'), 0)
        d = self.read()
        self.assertEqual({k: c['chim']['bucket'] for k, c in d['cells'].items()}, buckets)   # conversion status untouched
        e = d['cells']['0,0']['plan']
        self.assertEqual((e['release'], e['state'], e['since'], e['source'], e['tier']),
                         ('v0.0.36', 'planned', '2026-10-11T09:00:00+03:00', 'test', 'next'))
        self.assertIsNone(d['cells']['2,0']['plan'])
        self.assertEqual(d['plan_next'], 'v0.0.36')
        row = [r for r in d['plans'] if r['release'] == 'v0.0.36'][0]
        self.assertEqual((row['planned'], row['next'], row['shipped'], row['title']), (2, True, False, '36 Lessons'))
        self.assertEqual(row['states'], {'planned': 2, 'in_build': 0, 'shipped': 0})
        hist = [json.loads(x) for x in (self.out / 'history.jsonl').read_text().splitlines() if x]
        self.assertEqual([h for h in hist if h.get('type') == 'plan'][-1]['release'], 'v0.0.36')
        # a fresh ingest and new results keep the plan
        cp.record_result(self.out, {'format': cp.RESULT_FORMAT, 'build': 'syn-2', 'generated': NOW, 'cells': {'2,0': {'converted': True}}})
        self.assertEqual(ingest(self.out)['cells']['1,0']['plan']['release'], 'v0.0.36')
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '--state', 'in_build', '--source', 'builder'), 0)
        self.assertEqual(self.read()['cells']['0,0']['plan']['state'], 'in_build')
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', 'nonsense'), 2)
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', 'area:nowhere'), 2)
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '1,0', '--clear'), 0)
        self.assertIsNone(self.read()['cells']['1,0']['plan'])

    def test_plan_record_is_open_unknown_keys_survive_and_export(self):
        self.doc()
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '--set', 'district=canton', '--set', 'weight=3'), 0)
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '--state', 'in_build'), 0)
        e = self.read()['cells']['0,0']['plan']
        self.assertEqual((e['district'], e['weight'], e['state']), ('canton', '3', 'in_build'))   # kept by a later plan call
        raw = json.loads((self.out / 'plan.json').read_text())
        raw['cells']['0,0']['future_key'] = {'a': 1}                                   # a newer tool's key: preserved, shown
        (self.out / 'plan.json').write_text(json.dumps(raw), encoding='utf-8')
        ingest(self.out)
        self.assertEqual(self.read()['cells']['0,0']['plan']['future_key'], {'a': 1})
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '--state', 'planned'), 0)
        self.assertEqual(json.loads((self.out / 'plan.json').read_text())['cells']['0,0']['future_key'], {'a': 1})
        csv_text = cp.export_csv(self.read())
        head = csv_text.splitlines()[0].split(',')
        self.assertTrue({'plan_release', 'plan_state', 'plan_since', 'plan_source'} <= set(head))
        row = [r for r in csv_text.splitlines() if r.startswith('0,0,')][0].split(',')
        self.assertEqual(row[head.index('plan_release')], 'v0.0.36')
        self.assertEqual(row[head.index('plan_state')], 'planned')
        # a plan file from a newer schema is never overwritten
        raw['schema'] = 99
        (self.out / 'plan.json').write_text(json.dumps(raw), encoding='utf-8')
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '1,0'), 2)
        self.assertEqual(json.loads((self.out / 'plan.json').read_text())['schema'], 99)

    def test_upcoming_release_is_data_and_ship_moves_the_gold_on(self):
        self.doc()
        self.assertEqual(self.plan('--release', 'v0.0.37', '--cells', '2,0'), 0)
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '1,0'), 0)
        d = self.read()
        self.assertEqual(d['plan_next'], 'v0.0.36')                                    # lowest unshipped, whatever order it was added
        self.assertEqual((d['cells']['0,0']['plan']['tier'], d['cells']['2,0']['plan']['tier']), ('next', 'later'))
        self.assertEqual([r['release'] for r in d['plans']], ['v0.0.36', 'v0.0.37', None])
        self.assertEqual(self.ship('v0.0.36'), 0)
        d = self.read()
        self.assertEqual(d['plan_next'], 'v0.0.37')                                    # no code change: the next one is gold now
        self.assertEqual((d['cells']['0,0']['plan']['state'], d['cells']['0,0']['plan']['tier']), ('shipped', 'shipped'))
        self.assertEqual(d['cells']['0,0']['plan']['since'], '2026-10-12T09:00:00+03:00')
        self.assertEqual(d['cells']['2,0']['plan']['tier'], 'next')
        self.assertTrue([r for r in d['plans'] if r['release'] == 'v0.0.36'][0]['shipped'])
        self.assertEqual(json.loads((self.out / 'plan.json').read_text())['releases']['v0.0.36']['shipped_at'], '2026-10-12T09:00:00+03:00')
        self.assertEqual(self.ship('v0.0.99'), 2)                                      # no such plan
        self.assertEqual(self.ship('v0.0.37'), 0)
        self.assertIsNone(self.read()['plan_next'])                                    # nothing upcoming: no gold anywhere
        # version order is numeric, not alphabetical
        self.assertEqual(self.plan('--release', 'v0.0.100', '--cells', '3,0'), 0)
        self.assertEqual(self.plan('--release', 'v0.0.99', '--cells', '3,0'), 0)
        self.assertEqual(self.read()['plan_next'], 'v0.0.99')

    def test_eligible_label_follows_the_upcoming_plan_release(self):
        import cell_progress_md as md
        d = self.doc()
        working = 'v' + cp.working_version().split('-')[0]                            # VERSION 0.0.48-dev2 -> v0.0.48
        self.assertEqual(d['headline']['eligible_release'], working)                    # no plan: the version in development
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0'), 0)
        d = self.read()
        self.assertEqual(d['headline']['eligible_release'], working)                    # a plan older than VERSION is stale
        self.assertEqual(self.ship('v0.0.36'), 0)
        self.assertEqual(self.plan('--release', 'v9.0.36', '--cells', '0,0'), 0)
        d = self.read()
        self.assertEqual(d['headline']['eligible_release'], working)                    # a plan, even a later one, never decides it
        self.assertIn('**Conversion-eligible:', md.render(d, 'now'))
        self.assertNotIn('Eligible for v0.0.34', md.render(d, 'now'))
        self.assertEqual(self.ship('v9.0.36'), 0)
        d = self.read()
        self.assertEqual(d['headline']['eligible_release'], working)                    # nor does a shipped one
        # the rule itself: computed from the version in development, whatever the plan says
        self.assertEqual(cp.eligible_release('v0.0.41', '0.0.48-dev2'), 'v0.0.48')
        self.assertEqual(cp.eligible_release('v0.0.49', '0.0.48-dev2'), 'v0.0.48')
        self.assertEqual(cp.eligible_release(None, '0.0.48-dev2'), 'v0.0.48')
        self.assertIsNone(cp.eligible_release('v0.0.41', None))
        self.assertIsNone(cp.eligible_release(None, None))
        self.assertFalse(hasattr(cp, 'ELIGIBLE_RELEASE'))                              # no version written in the code
        self.assertIn('**Conversion-eligible:', md.render(d, 'now'))
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        self.assertIn("doc.headline.eligible_release || 'the next release'", page)      # the page takes the label from the data

    def test_plan_selectors(self):
        self.doc()
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', 'build:syn-1'), 0)
        self.assertEqual(sorted(k for k, c in self.read()['cells'].items() if c['plan']), ['0,0', '1,0', '2,0'])
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '--state', 'in_build'), 0)
        cells = self.read()['cells']
        self.assertEqual(cp.PL.resolve(cells, ['state:in_build'], cp.ELIGIBLE_SELECT, doc=cp.PL.load(self.out)), ['0,0'])
        self.assertEqual(cp.PL.resolve(cells, ['plan:v0.0.36'], cp.ELIGIBLE_SELECT, doc=cp.PL.load(self.out)), ['0,0', '1,0', '2,0'])
        listing = self.out / 'cells.txt'
        listing.write_text('1,0\n2,0\n', encoding='utf-8')
        self.assertEqual(cp.PL.resolve(cells, ['@' + str(listing)], cp.ELIGIBLE_SELECT), ['1,0', '2,0'])
        listing.write_text('9,9\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            cp.PL.resolve(cells, ['@' + str(listing)], cp.ELIGIBLE_SELECT)

    def test_map_page_runs_fits_and_zooms_without_errors(self):
        import shutil
        import subprocess
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js unavailable; the page run needs an existing interpreter')
        self.doc()
        self.assertEqual(self.plan('--release', 'v0.0.36', '--cells', '0,0', '1,0'), 0)
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_cell_progress_page_run.js'), str(self.KIT), str(self.out / cp.OUT_FILES['progress'])],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('page run ok', r.stdout)
        self.assertNotIn('interiors', r.stdout)            # older data: no interior tracker
        # with interiors: the block under the map, the side panel counts and the entrance layer load and draw
        import cell_progress_rooms as RM
        graph = {'rooms': [{'name': 'Hut', 'hard': [], 'island': 'Vvardenfell', 'master': 'Morrowind.esm',
                            'access': 'door', 'entrance_exterior': '0,0', 'settlement': 'Village'},
                           {'name': 'ToddTest', 'hard': ['unreachable'], 'island': 'none', 'master': 'Morrowind.esm',
                            'access': 'unreachable'}]}
        path = self.out / cp.OUT_FILES['progress']
        data = json.loads(path.read_text(encoding='utf-8'))
        data['interior_rooms'] = RM.section(RM.rooms(graph))
        path.write_text(json.dumps(data), encoding='utf-8')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_cell_progress_page_run.js'), str(self.KIT), str(path)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # the test cell no door leads to is a room to build, not set aside (ROOMS-SET-ASIDE-NOT-BUILT-67)
        self.assertIn('interiors 2 rooms · in the game 0 · not in the game yet 2 · set aside 0 · entrance cells 1 · '
                      'list rows 2', r.stdout)
        # with a Tribunal room: the Mournhold view is offered and its screen draws
        graph['rooms'].append({'name': 'Mournhold, Temple Courtyard', 'hard': ['behaves_exterior'], 'island': 'Mournhold',
                               'master': 'Tribunal.esm', 'access': 'script'})
        data['interior_rooms'] = RM.section(RM.rooms(graph))
        path.write_text(json.dumps(data), encoding='utf-8')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_cell_progress_page_run.js'), str(self.KIT), str(path)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('mournhold screen ok', r.stdout)

    def test_open_ocean_is_silver_and_not_done(self):
        js = (self.KIT / 'chim-legend.js').read_text(encoding='utf-8')
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        head = (self.KIT / 'chim-head.js').read_text(encoding='utf-8')
        silver = re.search(r"OCEAN_SILVER = '(#[0-9a-f]{6})'", js).group(1)
        self.assertEqual(silver, '#c0c6cc')
        self.assertIn("ocean: ['" + silver + "', 'Open sea the game defines, not in the newest build", page)
        self.assertIn("'" + silver + "'],", head)
        self.assertIn("'audits_passed', 'empty_sea', 'sea_in_game']);", page)          # CHIM_ELIGIBLE has no ocean
        others = set(re.findall(r"'(#[0-9a-fA-F]{6})'", page.split('const CHIM_BUCKETS')[1].split('const CHIM_GRADES')[0]))
        others.discard(silver)
        self.assertNotIn(silver, others)
        self.assertNotIn(silver.lower(), {js.split("PLAN_GOLD = '")[1][:7], js.split("PLAN_LATER = '")[1][:7]})

    def test_progress_map_legend_page_is_linked_and_covers_every_colour(self):
        page = (ROOT / 'docs' / 'chim' / 'CHIM_PROGRESS_MAP.md').read_text(encoding='utf-8')
        for heading in ('What CHIMport is', 'Why: what Quake', 'What CHIM does instead', 'Violet: hull policy pending', 'Red: failing a check',
                        'Magenta: not converted', 'Dark grey: not started', 'Blue: empty sea', 'Silver: open ocean',
                        'Gold: planned for a release', 'Who decides what', 'Awaiting lighting', 'Passed, something still deferred'):
            self.assertIn(heading, page, heading)
        self.assertIn('**TOTALS**', page)
        for name in ('README.md', 'docs/releases/notes/RELEASE-v0.0.36.md', 'docs/chim/PROGRESS_TRACKER.md', 'docs/chim/README.md'):
            self.assertIn('CHIM_PROGRESS_MAP.md', (ROOT / name).read_text(encoding='utf-8'), name)
        self.assertIn('href="../docs/chim/CHIM_PROGRESS_MAP.md"', (self.KIT / 'world-map.html').read_text(encoding='utf-8'))   # the legend's "what do these colours mean?"; no external URL
        self.assertIn("['docs', 'chim', 'CHIM_PROGRESS_MAP.md']", (ROOT / 'tools' / 'toolkit_serve.py').read_text(encoding='utf-8'))      # and the server shows it
        self.assertIn('docs/chim/CHIM_PROGRESS_MAP.md', json.loads((ROOT / 'tools' / 'release-files.json').read_text()))
        # every colour of the Toolkit legend is explained: each status name appears in the page
        for word in ('hull policy pending', 'open ocean', 'empty sea', 'not started', 'not converted'):
            self.assertIn(word, page.lower(), word)

    def test_toolkit_page_wires_the_gold_plan(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for needle in ('id="plansummary"', "'chim:plan:'", 'planRows(chim.plans)', 'planTable(chim.plans, ', 'planLine(c.plan)',
                       'chim.plan_next', "['plan', 'Release plan"):
            self.assertIn(needle, page, needle)
        js = (self.KIT / 'chim-legend.js').read_text(encoding='utf-8')
        header = (self.KIT / 'header.js').read_text(encoding='utf-8')
        gold = re.search(r"PLAN_GOLD = '(#[0-9a-f]{6})'", js).group(1)
        self.assertIn('color:' + gold, header)                                         # the gold of the shared Toolkit header
        self.assertIn('tools/cell_progress_plan.py', json.loads((ROOT / 'tools' / 'release-files.json').read_text()))
        text = (ROOT / 'tools' / 'cell_progress_plan.py').read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'C:[\\/]|/vol/', text, re.I))
        self.assertNotIn('\r', text)


class CountingTests(unittest.TestCase):
    """DOCS-CELL-COUNTS-44: one table of every cell count, each named, and the counts add up."""

    @staticmethod
    def cell(island, land, bucket, builds=()):
        builds = list(builds)
        return {'island': island, 'land': land, 'chim': {'bucket': bucket, 'on_chim_build': builds[-1] if builds else None,
                                                         'on_chim_builds': builds}}

    def doc(self):
        """A synthetic island: 6 x 3 land cells (2 of them empty), 3 seabed and 4 ocean cells, 3 more on island 2.
        Build 'b1': one town frame over cells x 0..1, y 0..1 (4 cells) and one region frame for every other cell on CHIM."""
        cells = {}
        for x in range(6):
            for y in range(3):
                cells['%d,%d' % (x, y)] = self.cell(1, True, 'empty_sea' if (x, y) in ((5, 0), (5, 1)) else 'audits_passed', ['b1'])
        for x in range(3):
            cells['%d,-1' % x] = self.cell(1, False, 'empty_sea', ['b1'])
        for x in range(4):
            cells['%d,-2' % x] = self.cell(1, False, 'ocean', ['b1'] if x < 2 else [])
        for x in range(3):
            cells['%d,9' % x] = self.cell(2, True, 'not_started')
        town = {'area': 'synthetic_town', 'cells': 4, 'owned_cells': [[0, 0], [2, 2]]}
        on = [k for k, c in cells.items() if c['chim']['on_chim_build'] == 'b1']
        towncells = {'0,0', '0,1', '1,0', '1,1'}
        regions = [{'area': 'rcp%d_p%d' % (i, i), 'cells': 1} for i, k in enumerate(k for k in on if k not in towncells)]
        return {'cells': cells,
                'headline': {'on_chim': {'build': 'b1', 'label': 'v9.9.9-dev1 synthetic (abc1234)'}},
                'runs': [{'name': 'b1', 'frame_ownership': [town] + regions}]}

    def ledger(self):
        return {'builds': [{'version': 'v9.9.9-dev1', 'state': 'packaged', 'evidence_sha256': 'c' * 64, 'cells': {},
                            'partial_town_overlap_cells': ['0,0', '1,1']}]}

    def test_the_counts_name_their_terms_and_add_up(self):
        import cell_progress_md as md
        c = md.counting(self.doc(), self.ledger())
        self.assertEqual((c['map'], c['land'], c['land_empty'], c['land_content'], c['seabed'], c['land_records'],
                          c['empty_sea'], c['ocean'], c['land_all']), (25, 18, 2, 16, 3, 21, 5, 4, 21))
        self.assertEqual((c['on'], c['on_land'], c['on_seabed'], c['on_ocean'], c['on_sea']), (23, 18, 3, 2, 5))
        self.assertEqual((c['frames'], c['region_frames'], c['town_cells'], c['region_cells']), (20, 19, 4, 19))
        self.assertEqual((c['region_land'], c['region_seabed'], c['region_ocean']), (12, 5, 2))
        self.assertEqual((c['list_dropped'], c['region_list']), (2, 21))
        sums = md.counting_sums(c)
        self.assertGreaterEqual(len(sums), 10)
        for text, parts, total in sums:
            self.assertEqual(sum(parts), total, text)

    def test_the_page_carries_the_table_and_flags_a_sum_that_does_not_add_up(self):
        import cell_progress_md as md
        lines = md.counting_lines(self.doc(), self.ledger())
        text = '\n'.join(lines)
        self.assertTrue(text.startswith('## What we count'))
        for needle in ('In short: Vvardenfell has 21 cells with a LAND record (18 land cells with terrain heights and 3 flat '
                       'seabed cells). The newest ingested build has 21 of them on CHIM, plus 2 open-ocean cells: 23 cells on '
                       'CHIM in all.', 'synthetic_town 4', 'Light sources are not cells', '- region frames + town frames = '
                       'frames: 19 + 1 = 20'):
            self.assertIn(needle, text)
        self.assertNotIn('DOES NOT ADD UP', text)
        broken = md.counting(self.doc(), self.ledger())
        broken['land_records'] += 1
        self.assertTrue(any(sum(p) != t for _, p, t in md.counting_sums(broken)))

    def test_without_a_build_the_table_keeps_the_game_data_rows(self):
        import cell_progress_md as md
        d = self.doc()
        d['headline'] = {}
        c = md.counting(d)
        self.assertNotIn('on', c)
        self.assertNotIn('DOES NOT ADD UP', '\n'.join(md.counting_lines(d)))

    def test_the_rendered_page_links_the_table_and_names_light_sources(self):
        import cell_progress_md as md
        d = self.doc()
        for c in d['cells'].values():
            c['chim'].update({'converted': False, 'build': None})
            c.update({'audits': {}, 'ring': None})
        page = md.render(d, '2026-10-19 12:00 +0300', self.ledger(), '0.0.44')
        # a generated page: its source and version, no date (documentation policy, 19 October 2026)
        self.assertIn('\n_Generated from `cell-progress.json` with AmiWind v0.0.44._\n', page)
        self.assertNotIn('Last updated', page)
        self.assertIn('[what we count](#what-we-count)', page)
        self.assertIn('\n## What we count\n', page)
        self.assertEqual(md.check(page), [])


class PresentedCellsTests(unittest.TestCase):
    """MOURNHOLD-EXTERIOR-CELLS-66: the cells a presented data folder gives Mournhold's districts are learnt from its
    receipt (they have no LAND and no census cell): island 3 (Mournhold), set tribunal, named after their district, in
    the public reference and in the build's named set. Without a receipt the tracker data is byte for byte as before."""
    RECEIPT = {'format': 'aw-presented-data-1', 'presented_cells': [
        {'cell': 'Mournhold, Synthetic Plaza', 'block': [4, -30], 'size': [2, 2], 'offset': [1.0, 2.0], 'placements': 9},
        {'cell': 'Mournhold, Synthetic Court', 'block': [0, -30], 'size': [1, 1], 'offset': [3.0, 4.0], 'placements': 2}]}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'trk'
        self.other = Path(self.tmp.name) / 'other'

    def test_the_receipt_gives_each_cell_of_a_block_its_district(self):
        cells = cp.presented_cells(self.RECEIPT)
        self.assertEqual(sorted(cells), ['0,-30', '4,-29', '4,-30', '5,-29', '5,-30'])
        self.assertEqual(cells['5,-29'], {'name': 'Mournhold, Synthetic Plaza', 'block': [4, -30]})
        own = {'format': 'aw-presented-exterior-1', 'cells': self.RECEIPT['presented_cells']}     # the presentation's own
        self.assertEqual(cp.presented_cells(own), cells)
        for none in (None, {}, {'format': 'aw-presented-data-1', 'presented_cells': []}, {'cells': {'1,1': {}}}):
            self.assertEqual(cp.presented_cells(none), {}, none)

    def test_presented_cells_are_mournholds_own_island(self):
        doc = ingest(self.out, presented=self.RECEIPT)
        c = doc['cells']['5,-29']
        self.assertEqual((c['island'], c['set'], c['name'], c['land'], c['ring'], c['game_record']),
                         (3, 'tribunal', 'Mournhold, Synthetic Plaza', True, None, True))
        self.assertEqual(c['presented'], {'district': 'Mournhold, Synthetic Plaza', 'block': [4, -30]})
        self.assertEqual(c['chim']['bucket'], 'not_started')
        rows = {i['island']: i for i in doc['headline']['islands']}
        self.assertEqual((rows[3]['name'], rows[3]['cells'], rows[3]['done']), ('Mournhold', 5, 0))
        self.assertEqual((rows[1]['name'], rows[1]['cells']), ('Vvardenfell', 25))       # the island is as before
        self.assertEqual({k: v['island'] for k, v in doc['cells'].items() if v['island'] == 3},
                         {k: 3 for k in ('0,-30', '4,-29', '4,-30', '5,-29', '5,-30')})
        self.assertTrue(doc['sources']['presented'])
        import cell_progress_ref as REF
        ref = REF.build(doc)
        self.assertEqual(ref['cells']['0,-30'], dict(ref['cells']['0,-30'], island=3, name='Mournhold, Synthetic Court',
                                                     status='not_started'))
        self.assertEqual(ref['headline']['Mournhold'], {'cells': 5, 'done': 0})
        text = REF.dumps(ref)
        self.assertEqual(REF.check(text), [])
        # the build's preflight reads the published reference: the cells are the tribunal set, Mournhold's named set
        path = Path(self.tmp.name) / 'cell-progress-reference.json'
        path.write_text(text, encoding='utf-8')
        from chim import regions as R
        statuses = R.load_status(path)
        self.assertEqual(R.named_cells('mournhold', statuses), [(0, -30), (4, -30), (4, -29), (5, -30), (5, -29)])
        self.assertEqual(statuses[(4, -30)]['name'], 'Mournhold, Synthetic Plaza')
        self.assertNotIn((4, -30), R.named_cells('solstheim', statuses))

    def test_a_chimport_result_of_a_presented_cell_is_taken(self):
        result = {'format': cp.RESULT_FORMAT, 'build': 'chimport-mh', 'generated': '2026-11-17T20:00:00+00:00',
                  'cells': {'4,-30': {'converted': True, 'audits': {'hidden_faces': {'status': 'passed'}}}}}
        cp.record_result(self.out, result)
        doc = ingest(self.out, presented=self.RECEIPT)
        c = doc['cells']['4,-30']
        self.assertTrue(c['chim']['converted'])
        self.assertEqual(c['chim']['bucket'], 'audits_passed')
        self.assertNotIn('4,-30', doc['result_ignored'])
        self.assertEqual({i['island']: i['done'] for i in doc['headline']['islands']}[3], 1)
        cp.record_result(self.other, result)
        self.assertIn('4,-30', ingest(self.other)['result_ignored'])          # without the receipt: ignored, as before

    def test_without_a_receipt_the_data_is_byte_for_byte_as_before(self):
        ingest(self.out)
        ingest(self.other, presented={'format': 'aw-presented-data-1', 'presented_cells': []})
        name = cp.OUT_FILES['progress']
        self.assertEqual((self.out / name).read_bytes(), (self.other / name).read_bytes())
        third = Path(self.tmp.name) / 'third'
        cp.ingest(third, progress=progress_doc(), metrics=metrics_layer(), census=census_doc(), now=NOW, presented=None)
        self.assertEqual((self.out / name).read_bytes(), (third / name).read_bytes())

    def test_the_build_stage_passes_the_receipt_on(self):
        receipt = Path(self.tmp.name) / 'presented-data.json'
        receipt.write_text(json.dumps(self.RECEIPT), encoding='utf-8')
        import cell_progress_build
        written = cell_progress_build.write(None, self.out, now=NOW, presented=receipt)
        doc = json.loads(written.read_text(encoding='utf-8'))
        self.assertEqual(doc['cells']['4,-30']['island'], 3)
        written = cell_progress_build.write(None, self.other, now=NOW, presented=Path(self.tmp.name) / 'missing.json')
        self.assertNotIn('4,-30', json.loads(written.read_text(encoding='utf-8'))['cells'])


class PageTests(unittest.TestCase):
    KIT = ROOT / 'amiwind-toolkit'

    def test_page_and_header_carry_the_tracker(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        index = (self.KIT / 'index.html').read_text(encoding='utf-8')
        for needle in ('CHIM Progress Tracker', 'id="chimbar"', 'id="chimsearch"', 'Import progress', "'../data/cell-progress.json",
                       'amiwind-chim-head', 'Interiors reached from this cell', 'Export CSV'):
            self.assertIn(needle, page, needle)
        self.assertIn('id="chimhead"', index)
        self.assertIn('amiwind-chim-pick', index)
        head = (self.KIT / 'chim-head.js').read_text(encoding='utf-8')
        self.assertIn('Done: ', head)
        self.assertIn('never counted as passed', head)

    def test_old_layers_are_still_there(self):
        page = (self.KIT / 'world-map.html').read_text(encoding='utf-8')
        for layer in ("id: 'metrics'", "id: 'density'", "id: 'content'", "id: 'full'", "id: 'poi'"):
            self.assertIn(layer, page)

    def test_files_ship_in_the_release(self):
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('tools/cell_progress.py', 'tools/cell_progress_chim.py', 'tools/cell_progress_order.py',
                     'tools/cell_progress_md.py', 'docs/chim/CELL_TRACKER.md', 'tools/cell_progress_release.py', 'tools/cell_progress_plan.py',
                     'tools/cell_progress_ref.py', 'tools/cell_progress_build.py', 'amiwind-toolkit/chim-legend.js',
                     'tests/test_cell_progress_legend.js', 'tests/test_cell_progress_page_run.js', 'amiwind-toolkit/header.js',
                     'amiwind-toolkit/chim-head.js', 'amiwind-toolkit/zebra.js', 'config/cell-progress-areas.json',
                     'amiwind-toolkit/interior-tracker.js', 'amiwind-toolkit/panel-fold.js',
                     'tests/test_interior_tracker.js', 'tools/cell_progress_rooms.py', 'tests/test_cell_progress.py',
                     'amiwind-toolkit/expansion-views.js', 'tests/test_expansion_views.js'):
            self.assertIn(name, shipped)
            self.assertTrue((ROOT / name).is_file(), name)

    def test_no_private_paths_or_names_in_the_public_files(self):
        for name in ('tools/cell_progress.py', 'tools/cell_progress_chim.py', 'tools/cell_progress_order.py',
                     'amiwind-toolkit/chim-head.js', 'config/cell-progress-areas.json'):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'C:[\\/]|/vol/', text, re.I), name)
            self.assertNotIn('\r', text, name)


if __name__ == '__main__':
    unittest.main()
