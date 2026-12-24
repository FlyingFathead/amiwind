# SPDX-License-Identifier: GPL-3.0-only
"""A build's time estimate from what its plan rebuilds (tools/build_eta.py, docs/BUILD_ETA.md).

Two fixture logs, trimmed from real builds, with the stage history recorded before them (tests/build-eta/):
- reuse-heavy: 53 of 55 stages reused, the engine and the image rebuilt with every unit from the cache; it ended,
  36 min 54 s from start to end;
- palette-rebuild: a palette change rebuilt 29 stages with 20993 units to bake; the log stops 1 h 58 min into the
  stages, with the CHIM stages counting their frames and rooms.
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ('tools', 'src'):           # src first, then tools (the order every test module uses)
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)
    else:
        sys.path.remove(path)
        sys.path.insert(0, path)
import build_eta  # noqa: E402

FIXTURES = ROOT / 'tests' / 'build-eta'
REUSE = FIXTURES / 'reuse-heavy.console.txt'
PALETTE = FIXTURES / 'palette-rebuild.console.txt'
REUSE_REAL = 2214.0          # Elapsed: 0 hrs 36 mins 54 secs


class Fixtures:
    history = None

    @classmethod
    def load(cls):
        if cls.history is None:
            cls.history = build_eta.load_history(FIXTURES / 'history.json')
        return cls.history


class LogTests(unittest.TestCase):
    def test_reuse_heavy_plan(self):
        log = build_eta.read_log(REUSE)
        self.assertEqual(log.run, '2026_12_22_v0.0.76-dev1_full-v0.0.76-dev1_d1be947')
        self.assertEqual(len(log.order), 55)
        rebuilt = sorted(s for s in log.order if log.plan[s]['state'] == 'rebuild')
        self.assertEqual(rebuilt, ['engine', 'image'])
        self.assertEqual(log.budget, 24)
        self.assertEqual(log.preflight, (53, 55, 2))
        self.assertTrue(log.ended())
        self.assertEqual(build_eta.real_total(log), REUSE_REAL)
        self.assertEqual(log.ends['image'][1], 1146.7)
        self.assertAlmostEqual(log.span(), 1285.8, places=1)

    def test_palette_plan_and_progress(self):
        log = build_eta.read_log(PALETTE)
        states = [log.plan[s]['state'] for s in log.order]
        self.assertEqual((states.count('rebuild'), states.count('at-risk'), states.count('reused')), (29, 13, 13))
        self.assertEqual(sum(log.plan[s]['to_bake'] or 0 for s in log.order if log.plan[s]['state'] == 'rebuild'),
                         20993)
        self.assertEqual(log.plan['chim-room-batches']['to_bake'], 3444)
        # a reuse at risk names the stages it waits on, and a rebuild says whether its own sources changed
        self.assertIn('bsp', log.plan['npcs']['if'])
        self.assertTrue(log.plan['bsp']['changed'])
        self.assertFalse(log.ended())
        done, running, progress = log.at(log.clock)
        self.assertEqual(done['area'] - log.starts['area'][0], 2072.5)
        self.assertIn('chim-room-batches', running)
        # the CHIM stage counts its frames in two phases: its progress is that of the counter it reported last
        self.assertEqual(progress['chim'][-1][1:], (350, 1893))
        self.assertEqual(progress['chim-room-batches'][-1][1:], (184, 1946))
        self.assertTrue(all(p[1] <= 350 for p in progress['chim']))

    def test_read_on_from_where_it_stopped(self):
        whole = build_eta.read_log(PALETTE)
        parts = build_eta.Log()
        size = PALETTE.stat().st_size
        while parts.offset < size:
            parts.read_from(PALETTE, most=4093)           # torn lines wait for the next read
        self.assertEqual((parts.plan, parts.starts, parts.ends, parts.progress, parts.clock),
                         (whole.plan, whole.starts, whole.ends, whole.progress, whole.clock))


class EstimateTests(unittest.TestCase):
    def setUp(self):
        self.history = Fixtures.load()
        self.reuse = build_eta.read_log(REUSE)
        self.palette = build_eta.read_log(PALETTE)

    def test_reuse_heavy_first_estimate_holds_the_real_wall(self):
        doc = build_eta.estimate(self.reuse, self.history)
        t = doc['total']
        self.assertEqual(doc['kind'], 'first')
        self.assertLessEqual(t['low_s'], REUSE_REAL)
        self.assertLessEqual(REUSE_REAL, t['high_s'])
        self.assertLess(t['low_s'], t['mid_s'])
        self.assertLess(t['mid_s'], t['high_s'])
        self.assertEqual(doc['plan']['rebuilt'], 2)
        self.assertEqual(doc['plan']['to_bake'], 0)
        self.assertEqual(doc['critical'][-2:], ['engine', 'image'])
        # the history counts only the builds that began before this one
        self.assertTrue(all(b['at'] < self.reuse.compile_started for b in
                            build_eta.history_before(self.history, self.reuse.compile_started)['builds']))

    def test_palette_rebuild_differs_as_it_should(self):
        reuse = build_eta.estimate(self.reuse, self.history)
        doc = build_eta.estimate(self.palette, self.history)
        t = doc['total']
        self.assertEqual(doc['plan']['to_bake'], 20993)
        self.assertGreater(t['mid_s'], 10 * reuse['total']['mid_s'])
        self.assertGreater(t['low_s'], reuse['total']['high_s'])
        self.assertIn('chim-room-batches', doc['critical'])
        rows = {r['stage']: r for r in doc['stages']}
        # a rebuilt stage that bakes units is timed by its units, one that bakes none from its cache-only builds
        self.assertIn('2521 units to bake', rows['balmora-interiors']['basis'])
        self.assertIn('every unit from the cache', rows['actor-methods']['basis'])
        # placed on lanes, never the plain sum of the stages
        plain = sum(r['mid_s'] for r in doc['stages'] if r['mid_s'])
        self.assertLess(doc['stages_span']['mid_s'], 0.9 * plain)
        # the stages that bake units and have a record of baked units: their real time within their spread
        for stage, real in (('balmora-interiors', 2252.9), ('bloodmoon-solstheim-sea', 946.6),
                            ('tribunal-mournhold', 315.4)):
            self.assertLessEqual(rows[stage]['low_s'], real, stage)
            self.assertLessEqual(real, rows[stage]['high_s'], stage)

    def test_running_estimate_moves_with_progress(self):
        clock = self.palette.clock
        first = build_eta.estimate(self.palette, self.history)
        now = self.palette.compile_started + clock + 600
        doc = build_eta.estimate(self.palette, self.history, clock=clock, now=now)
        self.assertEqual(doc['kind'], 'running')
        self.assertGreaterEqual(doc['stages_span']['low_s'], clock)
        rows = {r['stage']: r for r in doc['stages']}
        self.assertEqual(rows['area']['status'], 'passed')
        self.assertEqual(rows['area']['took_s'], 2072.5)
        self.assertEqual(rows['chim-room-batches']['status'], 'running')
        self.assertEqual(rows['chim-room-batches']['progress'], [184, 1946])
        self.assertEqual(doc['left']['mid_s'], round(doc['total']['mid_s'] - (now - self.palette.compile_started), 1))
        # the stages ran slower than their history: the running estimate is later than the first one
        self.assertGreater(doc['total']['mid_s'], first['total']['mid_s'])
        # the same moment with the room batches much further on: an earlier end
        faster = build_eta.read_log(PALETTE)
        start = faster.starts['chim-room-batches'][0]
        for done in (600, 1200):
            faster.progress.append((clock, 'chim-room-batches', done, 1946, 'Residents'))
        ahead = build_eta.estimate(faster, self.history, clock=clock)
        self.assertLess(ahead['total']['mid_s'], doc['total']['mid_s'])
        self.assertGreater(clock, start)
        self.assertNotEqual(ahead['id'], doc['id'])

    def test_speed_change_mid_run(self):
        # the machine gives the build more of its processors part way through a stage: its newest progress lines
        # (at most the newest half hour) decide its speed, so the estimate follows within that window
        clock = self.palette.clock
        ends = {}
        for name, step in (('same', 10), ('faster', 60)):
            log = build_eta.read_log(PALETTE)
            done = log.progress[-1][2] if log.progress[-1][1] == 'chim-room-batches' else 184
            for i in range(1, 5):
                log.progress.append((clock + 600 * i, 'chim-room-batches', done + 300 + step * i, 1946, 'Residents'))
            doc = build_eta.estimate(log, self.history, clock=clock + 2400)
            row = {r['stage']: r for r in doc['stages']}['chim-room-batches']
            ends[name] = row['end_s'] - (clock + 2400)
        # six times the rate over the newest half hour: well under half of the time left
        self.assertLess(ends['faster'], 0.5 * ends['same'])

    def test_score_of_a_finished_build(self):
        doc = build_eta.score(self.reuse, self.history)
        self.assertEqual(doc['actual_s'], REUSE_REAL)
        self.assertEqual(sorted(doc['at']), ['25', '50', '75'])
        self.assertTrue(doc['first']['inside'])
        self.assertEqual(doc['first']['error_s'], round(doc['first']['mid_s'] - REUSE_REAL, 1))
        self.assertEqual(doc['id'], build_eta.estimate(self.reuse, self.history)['id'])
        for share in ('25', '50', '75'):
            at = doc['at'][share]
            self.assertTrue(at['low_s'] <= REUSE_REAL <= at['high_s'], share)
        text = '\n'.join(build_eta.score_lines(doc))
        self.assertIn('real 36m54s', text)
        with self.assertRaises(ValueError):
            build_eta.score(self.palette, self.history)

    def test_same_input_same_id(self):
        a = build_eta.estimate(self.palette, self.history)
        b = build_eta.estimate(build_eta.read_log(PALETTE), self.history)
        self.assertEqual(a['id'], b['id'])
        self.assertRegex(a['id'], r'^[0-9a-f]{8}$')


class ModelTests(unittest.TestCase):
    def test_workers_shared_in_proportion(self):
        self.assertEqual(build_eta.waterfill(24, [10, 10]), [10, 10])
        self.assertEqual(build_eta.waterfill(24, [24, 24]), [12, 12])
        self.assertEqual(build_eta.waterfill(24, [36, 12]), [18, 6])

    def test_lanes_follow_dependencies(self):
        params = {'a': (10.0, 0.0, 1.0), 'b': (20.0, 0.0, 1.0), 'c': (5.0, 0.0, 1.0)}
        sim = build_eta.simulate(['a', 'b', 'c'], params, {'c': ['a', 'b']}, 24)
        self.assertEqual((sim['start']['c'], sim['span']), (20.0, 25.0))
        work = {'x': (0.0, 240.0, 24.0), 'y': (0.0, 240.0, 24.0)}
        both = build_eta.simulate(['x', 'y'], work, {}, 24)
        self.assertAlmostEqual(both['span'], 20.0)         # 480 processor seconds on 24 workers

    def test_unit_cost_from_builds_that_baked_units(self):
        rows = [{'run': 'r%d' % i, 'at': 1000.0 + i, 'stage': 's', 'kind': 'ran', 'wall': 100.0, 'cpu': 400.0,
                 'to_bake': 0, 'stored': 1000} for i in range(4)]
        rows.append({'run': 'big', 'at': 2000.0, 'stage': 's', 'kind': 'ran', 'wall': 1100.0, 'cpu': 10400.0,
                     'to_bake': 500, 'stored': 1000})
        model = build_eta.Model({'builds': [], 'samples': rows, 'deps': {}}, 24)
        none = model.rebuild('s', 0)[0][1]
        half = model.rebuild('s', 500)[0][1]
        self.assertAlmostEqual(none[1], 400.0)
        self.assertAlmostEqual(half[1], 400.0 + 500 * 20.0)    # 20 processor seconds per unit baked
        self.assertGreater(model.rebuild('s', 1000)[0][1][1], half[1])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_folder(self, name, at, bake):
        d = self.tmp / name
        d.mkdir()
        (d / 'build-state.json').write_text(json.dumps({
            'status': 'passed', 'build_started_at': at, 'elapsed_seconds': 300.0, 'steps': [
                {'name': 'world', 'status': 'passed', 'jobs': 8, 'dependencies': [], 'started_seconds': 0.0,
                 'elapsed_seconds': 200.0, 'reused': False, 'profile': {'cpu_seconds': 1200.0, 'cores_avg': 6.0}},
                {'name': 'image', 'status': 'passed', 'jobs': 4, 'dependencies': ['world'], 'started_seconds': 200.0,
                 'elapsed_seconds': 100.0, 'reused': True}]}), encoding='utf-8')
        (d / 'RESOURCE-PLAN.json').write_text(json.dumps({'stages': [
            {'stage': 'world', 'workers': 8, 'units': {'to_bake': bake, 'held': 100, 'reused': 100 - bake}}]}),
            encoding='utf-8')
        return d

    def test_history_from_run_folders(self):
        self.run_folder('2026_12_01_v9-dev1_full-a_1111111', '2026-12-01T10:00:00+00:00', 40)
        self.run_folder('2026_12_02_v9-dev2_full-b_2222222', '2026-12-02T10:00:00+00:00', 0)
        doc = build_eta.build_history([self.tmp])
        self.assertEqual(doc['schema'], build_eta.HISTORY_SCHEMA)
        self.assertEqual(len(doc['builds']), 2)
        world = [s for s in doc['samples'] if s['stage'] == 'world']
        self.assertEqual(sorted(s['to_bake'] for s in world), [0, 40])
        self.assertEqual({s['kind'] for s in doc['samples'] if s['stage'] == 'image'}, {'reused'})
        self.assertEqual(doc['deps'].get('image'), ['world'])
        cut = build_eta.build_history([self.tmp], before='2026_12_02_v9-dev2_full-b_2222222')
        self.assertEqual([b['run'] for b in cut['builds']], ['2026_12_01_v9-dev1_full-a_1111111'])

    def test_command_line(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(build_eta.main(['estimate', '--log', str(REUSE), '--history',
                                             str(FIXTURES / 'history.json'), '--first', '--json']), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual((doc['schema'], doc['kind']), (build_eta.SCHEMA, 'first'))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(build_eta.main(['score', '--log', str(REUSE), '--history',
                                             str(FIXTURES / 'history.json')]), 0)
        self.assertIn('Build estimate %s' % doc['id'], out.getvalue())
        target = self.tmp / 'history.json'
        self.run_folder('2026_12_01_v9-dev1_full-a_1111111', '2026-12-01T10:00:00+00:00', 40)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(build_eta.main(['history', '--runs', str(self.tmp), '--out', str(target)]), 0)
        self.assertEqual(build_eta.load_history(target)['schema'], build_eta.HISTORY_SCHEMA)


if __name__ == '__main__':
    unittest.main()
