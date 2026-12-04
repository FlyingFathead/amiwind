# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-MEMPLAN-CHIM-5-OF-22-68: after a stage's source changes, the memory plan takes its newest figure.

The v0.0.72-dev1 whole-world build planned the outdoor world stage (chim) as "WILL THROTTLE 18 of 22 workers, 770 MiB a
worker + 25310 MiB parent [measured (6 runs)]": the largest of its last runs, all of an older version, after the stage
had been changed to hold 6.7 GB in its main process. A stage's measurements now count only while its source files are
the ones they were measured with (the 'sources' part of its key, tools/build_cache.py); when the source has changed
since every measurement, the plan takes the newest figure: the newest run's, or the reference build's
(config/build-memory.json, shipped with the source) when that is as new, its time still the newest run's. On the old
code the plan took 25310 MiB here. Without the build's sources (None) the method before is kept."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import resource_plan as rp  # noqa: E402

MIB = 1 << 20
OLD = '2026_11_10_v0.0.64-dev3_full-v0.0.64-dev3_bf2743f'
NEWER = '2026_12_03_v0.0.72-dev1_full-whole-world-proof_34e3557'
NEWEST_REFERENCE = '2026_12_04_v0.0.72-dev1_full-streamed-checks-proof_719e0c2'
STEPS = [('chim', ['python3', 'tools/chim_build.py', '--jobs', '22'])]


def sources(tag):
    return {'by_file': {'tools/chim_build.py': tag * 64}}


def measured(parent, worker, wall):
    return {'jobs': 22, 'largest_mib': float(parent), 'total_mib': float(parent + 22 * worker),
            'worker_mib': float(worker), 'wall': float(wall), 'cores': 9.0}


def reference(largest_mib):
    return {'schema': 'amiwind-build-memory-1', 'build': '2026_12_03_v0.0.71_full-v0.0.71-from-scratch-try2_0978884',
            'measured_in_short': 'the v0.0.71 from-scratch build',
            'stages': {'chim': {'peak_bytes': int((largest_mib + 22 * 900) * MIB),
                                'largest_process_bytes': int(largest_mib * MIB), 'workers': 22,
                                'memory_from': NEWEST_REFERENCE,
                                'memory_in_short': 'the v0.0.72-dev1 rerun of chim'}}}


class SourceChange(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        rows = []
        for name, tag, row, written in ((OLD, 'a', measured(25310, 770, 2142), '2026-11-10T14:33:20+0000'),
                                        (NEWER, 'b', measured(15150, 523, 938), '2026-12-03T20:46:25+0000')):
            run = self.workspace / 'build' / name
            (run / 'profile').mkdir(parents=True)
            (run / 'profile' / 'fingerprints.json').write_text(json.dumps({'chim': {'sources': sources(tag)}}))
            rows.append({'format': rp.HISTORY_FORMAT, 'run': str(run), 'stage': 'chim', 'measured': row,
                         'scope': 'full', 'written': written})
        (self.workspace / 'cache').mkdir()
        (self.workspace / 'cache' / rp.HISTORY).write_text(''.join(json.dumps(r) + '\n' for r in rows))

    def tearDown(self):
        self.tmp.cleanup()

    def model(self, now, ref=False):
        gathered = rp.gather(None, self.workspace, scope='full', stair_walk='off', reference=ref,
                             sources=None if now is None else {'chim': rp.sources_digest(sources(now))})
        return rp.stage_model('chim', STEPS[0][1], gathered['stages'].get('chim'), None, 'full', 'off'), gathered

    def test_the_method_before_takes_the_largest_of_the_runs(self):
        model, _ = self.model(None)
        self.assertEqual(model['parent_mib'], 25310.0)
        self.assertEqual(model['source'], 'measured (2 runs)')

    def test_a_changed_source_takes_the_newest_run_not_the_old_largest(self):
        model, gathered = self.model('c')
        self.assertEqual((model['parent_mib'], model['worker_mib']), (15150.0, 523.0))     # was 25310 and 770
        self.assertEqual(model['ref_wall'], 938.0)
        self.assertTrue(model['source'].startswith('measured in the newest run (the stage\'s source changed since the '
                                                   '1 older measurement)'), model['source'])
        self.assertEqual(gathered['source_changed']['chim']['left_out'], 1)

    def test_the_reference_build_when_it_is_newer_gives_the_memory(self):
        model, _ = self.model('c', ref=reference(6903.9))
        self.assertEqual(model['parent_mib'], 6903.9)
        self.assertEqual(model['ref_wall'], 938.0)                       # the time stays the newest run's
        self.assertIn('its memory as measured in the v0.0.72-dev1 rerun of chim', model['source'])
        # an older reference does not: the newest run is newer
        older = reference(6903.9)
        older['stages']['chim']['memory_from'] = '2026_11_01_v0.0.58-dev6_full-x_7a2c593'
        model, _ = self.model('c', ref=older)
        self.assertEqual(model['parent_mib'], 15150.0)

    def test_measurements_of_the_same_source_still_count_all_of_them(self):
        model, gathered = self.model('b')
        self.assertEqual(model['parent_mib'], 15150.0)
        self.assertEqual(model['source'], 'measured (1 run)')
        self.assertEqual(gathered['source_changed']['chim']['rule'], 'same source')

    def test_the_plan_gives_the_stage_its_workers_from_the_newest_figure(self):
        got = {'memory_bytes': 32 << 30, 'memory_source': 'test', 'used_bytes': 0, 'threads': 22,
               'threads_source': 'test', 'machine_bytes': 32 << 30, 'machine_threads': 22, 'swap_bytes': 0,
               'swap_source': 'test'}
        rows = {}
        for now in (None, 'c'):
            gathered = rp.gather(None, self.workspace, scope='full', stair_walk='off', reference=reference(6903.9),
                                 sources=None if now is None else {'chim': rp.sources_digest(sources(now))})
            doc = rp.plan(STEPS, {'chim'}, 22, got, gathered)
            self.assertEqual(rp.validate(doc), [])
            rows[now] = doc['stages'][0]
        self.assertEqual(rows[None]['parent_mib'], 25310.0)
        self.assertEqual(rows['c']['parent_mib'], 6903.9)
        self.assertGreater(rows['c']['workers'], rows[None]['workers'])

    def test_a_passed_build_records_the_source_it_was_measured_with(self):
        run = self.workspace / 'build' / '2026_12_05_v0.0.72-dev2_full-next_ddddddd'
        (run / 'profile').mkdir(parents=True)
        (run / 'profile' / 'fingerprints.json').write_text(json.dumps({'chim': {'sources': sources('d')}}))
        got = {'memory_bytes': 48 << 30, 'memory_source': 'test', 'used_bytes': 0, 'threads': 22,
               'threads_source': 'test', 'machine_bytes': 48 << 30, 'machine_threads': 22, 'swap_bytes': 0,
               'swap_source': 'test'}
        doc = rp.plan(STEPS, {'chim'}, 22, got, rp.gather(None, self.workspace, scope='full', stair_walk='off'))
        rp.write(run, doc)
        (run / 'build-profile.json').write_text(json.dumps({'stages': [
            {'name': 'chim', 'status': 'passed', 'peak_process_rss_bytes': 7 << 30, 'peak_tree_rss_bytes': 26 << 30,
             'jobs_max': 22, 'wall': 856.0, 'cores_avg': 9.0}]}))
        rp.after_build(run, self.workspace, log=lambda *a: None)
        rows = rp.read_history(self.workspace)['chim']
        self.assertEqual(rows[-1]['sources_sha256'], rp.sources_digest(sources('d')))
        self.assertEqual(rp.run_sources(run), {'chim': rp.sources_digest(sources('d'))})

    def test_the_build_hands_its_own_sources_to_the_plan(self):
        import build
        import build_cache
        components = {'chim': {'sources': sources('c'), 'tools': {}}}
        self.assertEqual(build.planned_sources(components), {'chim': rp.sources_digest(sources('c'))})
        run = self.workspace / 'build' / 'this-run'
        run.mkdir(parents=True)
        args = types.SimpleNamespace(resource_check='warn', dry_run=False, reuse_from=None, workspace=self.workspace,
                                     jobs=22, resource_memory_gb=32, resource_threads=22, miniwind=False,
                                     stair_walk='auto')
        seen = []
        real = rp.gather

        def gather(*a, **k):
            seen.append(k.get('sources'))
            return real(*a, **k)
        with mock.patch.dict(build_cache.DETAILS, {str(run): components}), \
                mock.patch.object(rp, 'gather', side_effect=gather), \
                mock.patch.object(rp, 'state_line', lambda *a, **k: ('Machine at start: test', {})), \
                mock.patch('sys.stdout', new_callable=lambda: __import__('io').StringIO()):
            build.resource_preflight(args, STEPS, {'stage_cache': {'reused': {}}}, run)
        self.assertEqual(seen, [{'chim': rp.sources_digest(sources('c'))}])


if __name__ == '__main__':
    unittest.main()
