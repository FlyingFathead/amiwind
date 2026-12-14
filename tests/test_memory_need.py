# SPDX-License-Identifier: GPL-3.0-only
"""The memory a build needs, checked in its first minute (BUILD-TESTER-32GB-OOM-67, tools/memory_need.py).

A tester's 32 GB machine built every version after v0.0.66 for about two days and then stopped for memory; fewer
workers no longer helped, because the CHIM world stage's main process alone holds about 25.5 GiB (the v0.0.71
from-scratch build). Nothing said so at the start. These tests fail when the check leaves the build's first steps, when
a first build that cannot fit a stage even with the swap is not refused at once with the figures, when the low-memory
mode or the swap is not said in WARN lines with the stage, when the decisions do not reach build-state.json and
build-summary.md, when the shipped figures are older than the previous release or not the newest from-scratch
measurement, and when the figures key a stage. On the old code (v0.0.71) the module did not exist, the build went on
past its first minute, and the shipped figures said about 0.1 GiB a CHIM worker."""
import argparse
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ (env_guard) when run as a file
import env_guard  # noqa: E402
import memory_need as mn  # noqa: E402
import resource_plan as rp  # noqa: E402

GIB = 1 << 30
# the decisions are tested against the v0.0.71 from-scratch figures, pinned here, so they do not move when the shipped
# figures (config/build-memory.json) do; FigureTests check the shipped file itself
FIXTURE = Path(__file__).resolve().parent / 'build_memory_v0071_fixture.json'


def figures_cover(ref, pinned, release_version):
    """None when the shipped figures REF may stand for the previous release PINNED, else why not. They may when they
    are the release's own from-scratch build or a newer one; or when every release after theirs, up to and including
    PINNED, was made without a from-scratch build by the maintainer's decision and is written in the figures'
    'waived_releases' rows (version, figures_from = the figures' own version, why). tools/memory_need.py ship writes
    the file anew without those rows, so new from-scratch figures end the waivers."""
    measured, _ = release_version(ref['version'])
    previous, _ = release_version(pinned)
    if measured >= previous:
        return None
    rows = {}
    for row in ref.get('waived_releases') or []:
        if row.get('figures_from') == ref['version'] and str(row.get('why') or '').strip():
            rows[release_version(row['version'])[0]] = row
    if not rows:
        return 'ship the newest from-scratch figures: tools/memory_need.py ship RUN'
    if measured[:2] != previous[:2]:
        return 'the figures are of v%s and the previous release is v%s: ship from-scratch figures' % (
            ref['version'], pinned)
    for patch in range(measured[2] + 1, previous[2] + 1):
        if measured[:2] + (patch,) not in rows:
            return 'v%d.%d.%d has no waived_releases row: ship from-scratch figures' % (measured[:2] + (patch,))
    return None


def got(memory_gb, swap_gb=0.0):
    return {'memory_bytes': int(memory_gb * GIB), 'memory_source': 'test memory', 'swap_bytes': int(swap_gb * GIB),
            'swap_source': 'test swap'}


def decide(memory_gb, swap_gb=0.0, jobs=22, warm=False, workspace=None):
    ref = mn.reference(FIXTURE)
    return mn.assess(mn.stage_figures(ref, workspace), got(memory_gb, swap_gb), jobs, ref, warm)


def build_args(**extra):
    values = dict(stage='aga', workspace=None, jobs=22, resource_check='fail', resource_memory_gb=None,
                  resource_threads=None, miniwind=False, chim_regions=None)
    values.update(extra)
    return argparse.Namespace(**values)


@contextlib.contextmanager
def machine(memory_gb, swap_gb):
    """The memory and swap this build sees (tools/resource_plan.py limits), the check switched on, and the pinned
    v0.0.71 figures in place of the shipped ones."""
    import build_failure
    real = build_failure.reference_memory
    with mock.patch.object(rp, 'limits', lambda memory_gb_=None, threads=None, root=None: got(memory_gb, swap_gb)), \
            mock.patch.object(build_failure, 'reference_memory', lambda path=None: real(path or FIXTURE)), \
            mock.patch.dict(os.environ, {mn.SWITCH_ENV: ''}):
        yield


class FigureTests(unittest.TestCase):
    """The shipped figures are the newest from-scratch measurement of the whole game."""

    def test_the_figures_are_the_v0_0_71_from_scratch_measurement_or_newer(self):
        for ref, is_fixture in ((mn.reference(), False), (mn.reference(FIXTURE), True)):
            self.assertEqual(ref['schema'], mn.SCHEMA)
            chim = ref['stages']['chim']
            # the CHIM world's workers (about 0.5-0.6 GiB each, 22 of them): the old figures (the v0.0.66 build) said
            # about 0.1 GiB a worker, so a plan let it run at full width on 32 GiB
            self.assertGreater((chim['peak_bytes'] - chim['largest_process_bytes']) / chim['workers'], 0.4 * GIB)
            # the v0.0.71 fixture peaked above 42 GiB; the shipped build's own peak (v0.0.72: 36.11 GiB, the CHIM main
            # process now 6.75 GiB) is only held to be consistent with its stages
            if is_fixture:
                self.assertGreater(ref['build_peak_bytes'], 42 * GIB)
            else:
                self.assertGreaterEqual(ref['build_peak_bytes'], max(r['peak_bytes'] for r in ref['stages'].values()))
            for row in ref['stages'].values():
                self.assertLessEqual(row['largest_process_bytes'], row['peak_bytes'])
                self.assertGreaterEqual(row['peak_bytes'], mn.MIN_STAGE_BYTES)
                for key in ('wall_seconds', 'cpu_seconds', 'start_seconds'):
                    self.assertIsInstance(row[key], (int, float), key)
        # the v0.0.71 from-scratch build: the CHIM world's main process held about 25.5 GiB
        self.assertGreater(mn.reference(FIXTURE)['stages']['chim']['largest_process_bytes'], 25 * GIB)

    def test_the_shipped_chim_figures_are_the_rerun_after_its_memory_change(self):
        # BUILD-CHIM-MAIN-MEMORY-46, BUILD-TESTER-32GB-OOM-67: the outdoor world conversion and its checks hold one
        # frame at a time in the main process; the whole-world build of v0.0.72-dev1 with both measured the stage's
        # main process at 6.7 GiB (its conversion) and gave the same world by SHA-256. The v0.0.71 figures (25.5 GiB)
        # would refuse a 32 GiB build without swap, and a 16 GiB one even with some.
        ref = mn.reference()
        chim = ref['stages']['chim']
        self.assertLess(chim['largest_process_bytes'], 8 * GIB)
        self.assertEqual(mn.assess(mn.stage_figures(ref), got(16), 22, ref)['verdict'], 'low-memory')
        if 'memory_from' in chim:
            self.assertTrue(re.fullmatch(r'\d{4}_\d{2}_\d{2}_v0\.0\.7\d-dev\d+_full-.+_[0-9a-f]{7,}', chim['memory_from']))
            self.assertTrue(re.fullmatch(r'the v0\.0\.7\d-dev\d+ rerun of chim', chim['memory_in_short']))
            # its time figures stay the from-scratch build's
            self.assertEqual(chim['wall_seconds'], mn.reference(FIXTURE)['stages']['chim']['wall_seconds'])
        else:
            # a from-scratch build of v0.0.72 or later, which already holds the change: no overlay row
            self.assertGreaterEqual(tuple(int(n) for n in ref['version'].split('.')), (0, 0, 72))
            self.assertIn('from-scratch build', ref['measured_in_short'])
            self.assertTrue(re.fullmatch(r'\d{4}_\d{2}_\d{2}_v%s_.+_[0-9a-f]{7,}' % re.escape(ref['version']), ref['build']))
        doc = mn.assess(mn.stage_figures(ref), got(32), 22, ref)
        self.assertNotEqual(doc['verdict'], 'short')

    def test_the_figures_are_not_older_than_the_previous_release(self):
        import disk_need
        ref = mn.reference()
        pin = json.loads((ROOT / 'tools' / 'previous-release.json').read_text(encoding='utf-8'))
        self.assertIsNone(figures_cover(ref, pin['version'], disk_need.release_version))
        self.assertIn('v%s from-scratch build' % ref['version'], ref['measured_in_short'])
        self.assertTrue(re.fullmatch(r'\d{4}_\d{2}_\d{2}_v%s_.+_[0-9a-f]{7,}' % re.escape(ref['version']), ref['build']))

    def test_only_a_waived_release_lets_older_figures_through(self):
        import disk_need
        rows = [{'version': '0.0.73', 'figures_from': '0.0.72', 'why': 'built with reuse'}]
        ref = {'version': '0.0.72', 'waived_releases': rows}
        self.assertIsNone(figures_cover(ref, '0.0.73', disk_need.release_version))
        self.assertIsNone(figures_cover({'version': '0.0.73'}, '0.0.73', disk_need.release_version))
        # no row for the release: older figures fail
        self.assertIn('ship the newest', figures_cover({'version': '0.0.72'}, '0.0.73', disk_need.release_version))
        # the next release without its own row: they fail
        self.assertIn('0.0.74', figures_cover(ref, '0.0.74', disk_need.release_version))
        # a release between the figures and the pin without its own row: they fail
        later = {'version': '0.0.72', 'waived_releases': [dict(rows[0], version='0.0.74')]}
        self.assertIn('0.0.73', figures_cover(later, '0.0.74', disk_need.release_version))
        # a row that names other figures, or gives no reason, does not count
        for bad in ({'version': '0.0.73', 'figures_from': '0.0.71', 'why': 'x'}, {'version': '0.0.73', 'figures_from': '0.0.72'}):
            self.assertIsNotNone(figures_cover({'version': '0.0.72', 'waived_releases': [bad]}, '0.0.73',
                                               disk_need.release_version))

    def test_the_figures_and_the_check_ship(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('config/build-memory.json', 'tools/memory_need.py', 'tests/test_memory_need.py'):
            self.assertIn(name, files)

    def test_the_figures_key_no_stage(self):
        import build_cache
        text = (ROOT / 'tools' / 'build.py').read_text(encoding='utf-8')
        scripts = sorted(set(re.findall(r"tool\(\s*'([A-Za-z0-9_]+\.py)'", text)))
        index = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        self.assertTrue(scripts)
        for script in scripts:
            path = ROOT / 'tools' / script
            if path.is_file():
                selection = index.selection(path)[0]
                self.assertNotIn('config/build-memory.json', selection, script)
                self.assertNotIn('tools/memory_need.py', selection, script)

    def test_ship_writes_a_passing_from_scratch_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / '2026_12_03_v0.0.71_full-v0.0.71-from-scratch-try2_0978884'
            run.mkdir()
            stages = [{'name': 'chim', 'peak_tree_rss_bytes': 41 * GIB, 'peak_process_rss_bytes': 25 * GIB,
                       'jobs_max': 22, 'wall': 13718.45, 'cpu': 255365.74, 'start': 19649.86, 'status': 'passed'},
                      {'name': 'music', 'peak_tree_rss_bytes': GIB // 4, 'peak_process_rss_bytes': GIB // 8,
                       'jobs_max': 2, 'wall': 8.5, 'cpu': 9.0, 'start': 1.0, 'status': 'passed'}]
            profile = {'status': 'passed', 'version': '0.0.71', 'budget': 22, 'wall_seconds': 42428.3,
                       'started_at': '2026-12-02T22:21:13Z', 'stages': stages,
                       'timeline': {'memory_limit_bytes': 44 * GIB}}
            (run / 'build-profile.json').write_text(json.dumps(profile), encoding='utf-8')
            (run / 'build-progress.json').write_text(json.dumps({'memory': {'peak_gib': 43.12, 'peak_stages': ['chim']}}),
                                                     encoding='utf-8')
            target = Path(tmp) / 'build-memory.json'
            target.write_text(json.dumps({'schema': mn.SCHEMA, 'about': 'kept', 'stages': {},
                                          'waived_releases': [{'version': '0.0.70', 'figures_from': '0.0.68', 'why': 'x'}]}),
                              encoding='utf-8')
            doc = mn.ship(run, target)
            written = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual(written, doc)
            self.assertEqual(doc['about'], 'kept')
            # new from-scratch figures end the waivers of the releases before them
            self.assertNotIn('waived_releases', doc)
            self.assertEqual(list(doc['stages']), ['chim'])              # under 1 GiB left out
            self.assertEqual(doc['stages']['chim'], {'peak_bytes': 41 * GIB, 'largest_process_bytes': 25 * GIB,
                                                     'workers': 22, 'wall_seconds': 13718.5, 'cpu_seconds': 255365.7,
                                                     'start_seconds': 19649.9})
            self.assertEqual(doc['build_peak_bytes'], int(round(43.12 * GIB)))
            # the local date of the run's name, not the UTC start
            self.assertEqual(doc['measured_in'], 'the v0.0.71 from-scratch build of the whole game (3 December 2026, '
                                                 '--jobs 22, 44 GiB given)')
            self.assertIn('\n  "chim": {"peak_bytes": ', target.read_text(encoding='utf-8'))   # one line per stage
            self.assertEqual(mn.reference(target)['build'], run.name)
            profile['stages'][0]['reused'] = True
            (run / 'build-profile.json').write_text(json.dumps(profile), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'from-scratch'):
                mn.ship(run, target)
            profile['stages'][0].pop('reused')
            profile['status'] = 'failed'
            (run / 'build-profile.json').write_text(json.dumps(profile), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'did not pass'):
                mn.ship(run, target)

    def test_one_stage_s_memory_from_a_later_run(self):
        # the outdoor world stage rerun from its cached units after a change to its memory (BUILD-CHIM-MAIN-MEMORY-46):
        # its memory figures from that run, its time figures still the from-scratch build's
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'build-memory.json'
            target.write_text(json.dumps({'schema': mn.SCHEMA, 'about': 'kept', 'build': 'b', 'stages': {
                'chim': {'peak_bytes': 41 * GIB, 'largest_process_bytes': 25 * GIB, 'workers': 22, 'wall_seconds': 9.0,
                         'cpu_seconds': 99.0, 'start_seconds': 5.0},
                'image': {'peak_bytes': 20 * GIB, 'largest_process_bytes': 11 * GIB, 'workers': 22}}}), encoding='utf-8')
            run = Path(tmp) / '2026_12_04_v0.0.72-dev1_full-chim-rerun_abc1234'
            run.mkdir()
            stage = {'name': 'chim', 'peak_tree_rss_bytes': 17 * GIB, 'peak_process_rss_bytes': 4 * GIB, 'jobs_max': 22}
            (run / 'build-profile.json').write_text(json.dumps({'status': 'passed', 'stages': [stage]}),
                                                    encoding='utf-8')
            row = mn.ship_stage(run, 'chim', target)
            doc = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual(doc['stages']['chim'], row)
            self.assertEqual((row['largest_process_bytes'], row['peak_bytes'], row['memory_from']),
                             (4 * GIB, 17 * GIB, run.name))
            self.assertEqual((row['wall_seconds'], row['cpu_seconds']), (9.0, 99.0))
            self.assertEqual(list(doc['stages']), ['image', 'chim'])      # largest peak first
            self.assertEqual(doc['about'], 'kept')
            # the checks name the run the row's memory comes from, not the from-scratch build the others come from
            doc['measured_in_short'] = 'the v0.0.71 from-scratch build'
            figures = mn.stage_figures(doc)
            self.assertEqual(figures['chim']['source'], 'measured in the v0.0.72-dev1 rerun of chim')
            self.assertEqual(figures['image']['source'], 'measured in the v0.0.71 from-scratch build')
            import resource_plan
            rows = resource_plan.reference_rows(doc)
            self.assertEqual((rows['chim']['measured_in'], rows['chim']['run']),
                             ('the v0.0.72-dev1 rerun of chim', run.name))
            self.assertEqual(rows['image']['measured_in'], 'the v0.0.71 from-scratch build')
            stage['reused'] = True
            (run / 'build-profile.json').write_text(json.dumps({'status': 'passed', 'stages': [stage]}),
                                                    encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'did not run there'):
                mn.ship_stage(run, 'chim', target)

    def test_this_build_folder_s_own_builds_raise_the_figures(self):
        # builds of a day after the shipped figures were measured (3 December 2026 in the fixture): a row of that day or
        # before no longer raises them (BUILD-MEMNEED-STALE-HISTORY-72, BuildFolderRowsTests)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'cache').mkdir()
            rows = [{'format': rp.HISTORY_FORMAT, 'stage': 'chim', 'run': '2026_12_05_v0.0.71_full_abc1234',
                     'scope': 'full', 'measured': {'largest_mib': 30000.0, 'total_mib': 40000.0, 'worker_mib': 800.0,
                                                   'jobs': 8, 'wall': 9000.0, 'cores': 6.0}},
                    {'format': rp.HISTORY_FORMAT, 'stage': 'chim', 'run': '2026_12_05_v0.0.71_miniwind-x_abc1234',
                     'scope': 'miniwind', 'measured': {'largest_mib': 90000.0, 'total_mib': 99000.0,
                                                       'worker_mib': 900.0, 'jobs': 8, 'wall': 60.0, 'cores': 6.0}}]
            (Path(tmp) / 'cache' / rp.HISTORY).write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
            figures = mn.stage_figures(mn.reference(FIXTURE), tmp)
        chim = figures['chim']
        self.assertEqual(chim['largest'], 30000.0 * (1 << 20))            # the full build's own row, not the MiniWind's
        self.assertEqual(chim['worker'], 800.0 * (1 << 20))
        self.assertIn('this build folder', chim['source'])
        self.assertEqual(figures['image']['source'], 'measured in ' + mn.reference(FIXTURE)['measured_in_short'])


MIB = 1 << 20
# the outdoor world stage's row as shipped since v0.0.72-dev1: its memory from the whole-world rerun of 4 December 2026
# (6.7 GiB in its main process, BUILD-CHIM-MAIN-MEMORY-46), its time from the v0.0.71 from-scratch build
RERUN = '2026_12_04_v0.0.72-dev1_full-build-tester-32gb-oom-67-streamed-chim-checks-whole-world-proof_719e0c2'
# the outdoor world stage's full-build rows, oldest first (run, written, largest process MiB, MiB a worker), shaped like
# the project's own build folder's history on 7 December 2026: 31 rows of v0.0.54 to v0.0.68 at 19.4 to 24.7 GiB in
# the main process, which held the whole world, then 14.8 GiB (v0.0.72-dev1) and about 6.7 GiB since the whole-world
# rerun; the v0.0.72 rows' largest process and worker figures are the measured ones, the older rows a sample of them,
# the commits in the run names made up.
OLD_CHIM = [('2026_11_03_v0.0.59-dev6_full-v0.0.59-dev6_95a5bdb', '2026-11-03T12:00:00+0000', 24177.2, 150.4),
            ('2026_11_06_v0.0.61-dev2_full-v0.0.61-dev2_cf15531', '2026-11-06T12:00:00+0000', 25333.7, 819.2),
            ('2026_11_10_v0.0.64-dev3_full-v0.0.64-dev3_bf2743f', '2026-11-10T12:00:00+0000', 25310.1, 769.7),
            ('2026_11_11_v0.0.64_full-v0.0.64-release-try3_b3dc0a2', '2026-11-11T12:00:00+0000', 24552.7, 660.1),
            ('2026_11_21_v0.0.68-dev2_full-dev2_ef709f6', '2026-11-21T12:00:00+0000', 24940.2, 477.8),
            ('2026_12_03_v0.0.72-dev1_full-build-chim-main-memory-46-whole-world-proof_34e3557',
             '2026-12-03T20:46:25+0000', 15150.5, 522.7)]
NEW_CHIM = [(RERUN, '2026-12-04T00:05:00+0000', 6903.9, 903.4),
            ('2026_12_04_v0.0.72-dev2_full-v0.0.72-dev2_15f8132', '2026-12-04T12:00:00+0000', 7616.4, 817.9),
            ('2026_12_04_v0.0.72-dev3_full-v0.0.72-dev3_613d3e2', '2026-12-04T20:00:00+0000', 6925.3, 872.6),
            ('2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8', '2026-12-05T12:00:00+0000', 6794.4, 889.6),
            ('2026_12_06_v0.0.72-dev6_full-v0.0.72-dev6_ced7538', '2026-12-06T03:20:00+0000', 6801.5, 977.3)]


def shipped_like():
    """The pinned v0.0.71 figures with the outdoor world stage's row as config/build-memory.json has it since
    v0.0.72-dev1 (memory_from the whole-world rerun of 4 December 2026)."""
    ref = json.loads(json.dumps(mn.reference(FIXTURE)))
    ref['stages']['chim'] = dict(ref['stages']['chim'], peak_bytes=28078804992, largest_process_bytes=7239258112,
                                 memory_from=RERUN, memory_in_short='the v0.0.72-dev1 rerun of chim')
    return ref


def write_history(folder, rows, stage='chim', **extra):
    """cache/resource-history.jsonl of the build folder FOLDER (tools/resource_plan.py after_build's form): one full
    build's row of STAGE per (run, written, largest MiB, MiB a worker)."""
    (Path(folder) / 'cache').mkdir(exist_ok=True)
    lines = [dict({'format': rp.HISTORY_FORMAT, 'stage': stage, 'run': run, 'scope': 'full', 'written': written,
                   'measured': {'largest_mib': float(largest), 'worker_mib': float(worker), 'jobs': 24,
                                'total_mib': float(largest + 24 * worker), 'wall': 900.0, 'cores': 9.0}}, **extra)
             for run, written, largest, worker in rows]
    with (Path(folder) / 'cache' / rp.HISTORY).open('a', encoding='utf-8') as out:
        out.write(''.join(json.dumps(line) + '\n' for line in lines))


class BuildFolderRowsTests(unittest.TestCase):
    """BUILD-MEMNEED-STALE-HISTORY-72: the build folder's own measurements raise the shipped figures only by the
    resource plan's rules (tools/resource_plan.py history_rows and newest_figures, BUILD-MEMPLAN-CHIM-5-OF-22-68): the
    newest five of a stage, and in the first minute, where the stages' sources are not known yet, only those measured
    after the day the stage's shipped figure was. On the old code (v0.0.72-dev7) every full row of the folder counted:
    on the project's own build folder the check said the outdoor world stage needs 24.7 GiB in one process (a
    v0.0.61-dev2 row), put a 48 GiB build in low-memory mode and said a 32 GiB build stops for memory (a first build
    would be refused), while every build since
    the v0.0.72-dev1 whole-world rerun measured about 6.7 GiB."""

    def figures(self, rows, ref=None, sources=None, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            if rows:
                write_history(tmp, rows, **extra)
            if sources is None:          # the first minute's call (tools/memory_need.py check)
                return mn.stage_figures(ref or shipped_like(), tmp)
            return mn.stage_figures(ref or shipped_like(), tmp, sources)

    def test_old_25_gib_rows_and_new_7_gib_rows_give_about_7_gib_and_ok_at_48_gib(self):
        ref = shipped_like()
        figures = self.figures(OLD_CHIM + NEW_CHIM, ref)
        chim = figures['chim']
        self.assertEqual(chim['largest'], 7239258112)                    # the shipped 6.7 GiB, not 24.7 GiB
        self.assertEqual(chim['worker'], 977.3 * MIB)                    # the newest build's worker share raises it
        self.assertIn('more than the v0.0.72-dev1 rerun of chim', chim['source'])
        doc = mn.assess(figures, got(48), 24, ref)
        self.assertEqual(doc['verdict'], 'ok', doc['lines'])
        rows = {r['stage']: r for r in doc['stages']}
        self.assertEqual((rows['chim']['workers'], rows['chim']['planned']), (24, 24))
        self.assertEqual(doc['warnings'], [])
        # what was not counted is said, with the largest old figure
        line = next(text for text in doc['lines'] if text.startswith('Memory: not counted: '))
        self.assertIn('chim (up to 24.7 GiB in one process; 9 not counted)', line)
        self.assertEqual(mn.record(doc)['left_out']['chim']['rows'], 9)
        # and at 32 GiB the low-memory mode, not a stop: chim on 19 of 24 workers
        doc = mn.assess(figures, got(32), 24, ref)
        self.assertEqual(doc['verdict'], 'low-memory')
        self.assertEqual({r['stage']: r['workers'] for r in doc['stages']}['chim'], 19)

    def test_a_row_of_the_shipped_figure_s_day_does_not_raise_it(self):
        # the comparison newest_figures makes: the shipped figure wins when it is as new (its run's date); v0.0.72-dev2
        # measured 7.4 GiB on 4 December, the day of the rerun the shipped chim row comes from
        chim = self.figures(NEW_CHIM)['chim']
        self.assertEqual(chim['largest'], 7239258112)
        self.assertLess(chim['largest'], 7616.4 * MIB)

    def test_a_newer_row_above_the_shipped_figure_still_raises_it(self):
        later = [('2026_12_07_v0.0.72-dev7_full-v0.0.72-dev7_6d65849', '2026-12-07T03:00:00+0000', 9000.0, 1000.0)]
        chim = self.figures(OLD_CHIM + NEW_CHIM + later)['chim']
        self.assertEqual((chim['largest'], chim['worker']), (9000.0 * MIB, 1000.0 * MIB))
        self.assertEqual(chim['source'],
                         'measured in an earlier build of this build folder (more than the v0.0.72-dev1 rerun of chim)')

    def test_only_the_newest_five_of_a_stage_count(self):
        # resource_plan.HISTORY_ROWS: a heavier row after the shipped figure but older than the stage's newest five
        rows = [('2026_12_05_v0.0.72-dev5_full-heavy_1111111', '2026-12-05T01:00:00+0000', 12000.0, 900.0)]
        rows += [('2026_12_%02d_v0.0.72-dev%d_full-x_222222%d' % (6 + i, 6 + i, i), '2026-12-%02dT01:00:00+0000' % (6 + i),
                  6800.0, 900.0) for i in range(rp.HISTORY_ROWS)]
        chim = self.figures(rows)['chim']
        self.assertEqual(chim['largest'], 7239258112)
        self.assertEqual(chim['left_out']['rows'], 1)

    def test_a_first_build_keeps_the_shipped_figures(self):
        ref = shipped_like()
        alone = mn.stage_figures(ref)
        self.assertEqual(self.figures([], ref), alone)
        # a folder whose builds are all older than the shipped figures (a tester's builds up to v0.0.66): the same
        # figures, and the old ones are named as not counted
        older = self.figures(OLD_CHIM, ref)
        self.assertEqual({k: v for k, v in older['chim'].items() if k != 'left_out'}, alone['chim'])
        self.assertEqual(older['chim']['left_out']['rows'], len(OLD_CHIM))
        self.assertEqual(mn.assess(older, got(48), 24, ref)['verdict'], 'ok')

    def test_with_the_stages_sources_known_the_plan_s_source_rule_decides(self):
        # resource_plan.newest_figures: a row measured with the stage's current source counts whatever its day; the
        # first minute does not know the sources, so there the day rule decides
        rows = [('2026_12_01_v0.0.72-dev1_full-same-source_3333333', '2026-12-01T01:00:00+0000', 9000.0, 900.0)]
        known = {'chim': 'f' * 64}
        self.assertEqual(self.figures(rows, sources=known, sources_sha256='f' * 64)['chim']['largest'], 9000.0 * MIB)
        self.assertEqual(self.figures(rows, sources_sha256='f' * 64)['chim']['largest'], 7239258112)
        # another source: its newest row with the shipped memory, the shipped figure being newer
        self.assertEqual(self.figures(rows, sources=known, sources_sha256='e' * 64)['chim']['largest'], 7239258112)

    def test_the_rows_are_the_resource_plan_s_own(self):
        # shared code, not a copy: the plan's history rule and the same newest rows as its gather
        with tempfile.TemporaryDirectory() as tmp:
            write_history(tmp, OLD_CHIM + NEW_CHIM)
            with mock.patch.object(rp, 'history_rows', wraps=rp.history_rows) as rows:
                mn.stage_figures(shipped_like(), tmp)
            self.assertTrue(rows.called)
            gathered = rp.gather(None, tmp, scope='full', stair_walk='off', reference=False)['stages']['chim']
        self.assertEqual([r['run'] for r in gathered], [run for run, *_ in NEW_CHIM])

    def test_stale_rows_no_longer_stop_a_first_build_of_32_gib(self):
        # a build folder whose newest runs did not pass (not warm) but whose history holds the old 25 GiB rows: on the
        # old code chim needed 25.7 GiB on one worker of the 25.6 GiB a 32 GiB build plans with, and the build stopped
        parser, ref = argparse.ArgumentParser(), shipped_like()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(rp, 'limits', lambda memory_gb_=None, threads=None, root=None: got(32)), \
                mock.patch.object(mn, 'reference', lambda path=None: ref), \
                mock.patch.dict(os.environ, {mn.SWITCH_ENV: ''}), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            write_history(tmp, OLD_CHIM + NEW_CHIM)
            try:
                record = mn.entry(build_args(workspace=Path(tmp)), parser)
            except SystemExit as stop:
                self.fail('stopped (%s): %s' % (stop.code, out.getvalue()))
        self.assertIsNotNone(record, out.getvalue())
        self.assertEqual(record['verdict'], 'low-memory')
        self.assertFalse(record['warm'])
        self.assertIn('WARN memory: low-memory mode: chim runs on ', out.getvalue())


class DecisionTests(unittest.TestCase):
    """The decision against the memory and the swap, with the v0.0.71 figures (chim: about 25.5 GiB and 0.6 GiB a
    worker, so about 26.1 GiB on one worker and 32.6 GiB of memory to plan it with 80 %)."""

    def test_enough_memory_is_ok(self):
        doc = decide(64)
        self.assertEqual(doc['verdict'], 'ok')
        self.assertEqual(doc['warnings'], [])
        self.assertTrue(doc['lines'][-1].startswith('Memory: OK'))

    def test_the_need_is_stated_with_its_stage_and_source(self):
        doc = decide(64)
        text = '\n'.join(doc['lines'])
        self.assertIn('Memory: a full build of the whole game needs about ', text)
        self.assertIn('at least 32.6 GiB of memory, or of memory and swap together (chim on one worker', text)
        self.assertIn('measured in the v0.0.71 from-scratch build', text)
        self.assertIn('peaked at 43.1 GiB', text)
        self.assertEqual(doc['stage'], 'chim')

    def test_a_44_gib_build_is_low_memory_mode_with_the_stage_its_workers_and_its_time(self):
        doc = decide(44)
        self.assertEqual(doc['verdict'], 'low-memory')
        rows = {r['stage']: r for r in doc['stages']}
        self.assertEqual((rows['chim']['workers'], rows['chim']['planned']), (16, 22))
        line = next(w['text'] for w in doc['warnings'] if w['key'] == 'low-memory:chim')
        self.assertTrue(line.startswith('WARN memory: low-memory mode: chim runs on 16 of 22 workers'), line)
        self.assertIn('on a first build about ', line)
        self.assertIn(' instead of 3 h 4', line)                            # measured: 3 h 48 min on 22 workers
        self.assertIn('low-memory', [w['key'] for w in doc['warnings']])

    def test_32_gib_with_some_swap_runs_on_swap(self):
        doc = decide(32, 8)
        self.assertEqual(doc['verdict'], 'swap')
        line = next(w['text'] for w in doc['warnings'] if w['key'] == 'swap:chim')
        self.assertIn('chim needs at least 26.1 GiB on one worker', line)
        self.assertIn('fewer workers (-j) do not help: one process holds its memory', line)
        self.assertIn('swaps, much slower', line)

    def test_32_gib_without_swap_is_short_and_says_what_to_give(self):
        doc = decide(32)
        self.assertEqual(doc['verdict'], 'short')
        self.assertEqual(mn.advised(doc), (33, 4))
        line = next(w['text'] for w in doc['warnings'] if w['key'] == 'short:chim')
        self.assertIn('a build that runs chim stops for memory in it', line)
        self.assertIn('at least 33 GiB of memory or add about 4 GiB of swap', line)
        self.assertEqual(mn.advised(decide(16)), (33, 20))

    def test_the_refusal_names_the_stage_the_figures_and_the_fix(self):
        text = mn.refusal(decide(16))
        self.assertTrue(text.startswith('Build stopped before any work: not enough memory for the stage chim '
                                        '(BUILD-TESTER-32GB-OOM-67):'), text)
        for part in ('at least 32.6 GiB', 'This build has 16.0 GiB (test memory) and 0.0 GiB of swap (test swap)',
                     'Fewer workers (-j) do not help: one process holds its memory.',
                     'it started 5 h 27 min into the build', 'give the build at least 33 GiB of memory',
                     'add about 20 GiB of swap', '--resource-check warn builds anyway', mn.HELP):
            self.assertIn(part, text)


class EntryTests(unittest.TestCase):
    """tools/build.py's first minute: refuse, warn, or say nothing more."""

    def run_entry(self, memory_gb, swap_gb, **extra):
        parser = argparse.ArgumentParser()
        with tempfile.TemporaryDirectory() as tmp, machine(memory_gb, swap_gb), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            args = build_args(workspace=Path(tmp), **extra)
            try:
                result = mn.entry(args, parser)
                code = None
            except SystemExit as stop:
                result, code = None, stop.code
        return result, code, out.getvalue(), err.getvalue()

    def test_a_first_build_that_cannot_fit_stops_in_its_first_minute(self):
        record, code, out, err = self.run_entry(24, 0)
        self.assertEqual(code, 1)
        self.assertIn('Build stopped before any work: not enough memory for the stage chim', err)
        self.assertIn('WARN memory: chim needs at least 26.1 GiB on one worker', out)

    def test_warn_builds_anyway_and_records_the_decision(self):
        record, code, out, err = self.run_entry(24, 0, resource_check='warn')
        self.assertIsNone(code)
        self.assertIn('WARNING: memory: --resource-check warn: building anyway', out)
        self.assertEqual(record['verdict'], 'short')
        self.assertEqual(record['stage'], 'chim')
        self.assertTrue(record['warnings'][0]['text'].startswith(mn.PREFIX))

    def test_a_build_folder_with_a_passing_build_is_warned_not_refused(self):
        parser = argparse.ArgumentParser()
        with tempfile.TemporaryDirectory() as tmp, machine(24, 0), contextlib.redirect_stdout(io.StringIO()) as out:
            run = Path(tmp) / 'build' / '2026_12_01_v0.0.71_full_abc1234'
            run.mkdir(parents=True)
            (run / 'build-state.json').write_text('{"status": "passed"}', encoding='utf-8')
            record = mn.entry(build_args(workspace=Path(tmp)), parser)
        self.assertEqual(record['verdict'], 'short')
        self.assertTrue(record['warm'])
        self.assertIn('the resource plan, after the reuse check, refuses the build if it must', out.getvalue())

    def test_low_memory_and_swap_run_with_their_warn_lines(self):
        record, code, out, _ = self.run_entry(44, 0)
        self.assertIsNone(code)
        self.assertEqual(record['verdict'], 'low-memory')
        self.assertEqual(record['slower']['chim'], [16, 22])
        self.assertIn('WARN memory: low-memory mode: chim runs on 16 of 22 workers', out)
        record, code, out, _ = self.run_entry(32, 8)
        self.assertIsNone(code)
        self.assertEqual(record['verdict'], 'swap')

    def test_previews_print_and_never_stop(self):
        for mode in ('check', 'plan'):
            record, code, out, _ = self.run_entry(16, 0, **{mode: True})
            self.assertIsNone(code, mode)
            self.assertIn('WARN memory: chim needs', out)

    def test_what_it_does_not_check(self):
        for extra, said in (({'miniwind': True}, 'a MiniWind is not the whole game'),
                            ({'chim_regions': 'x'}, 'a partial world (--chim-regions) is not the whole game'),
                            ({'resource_check': 'off'}, 'Memory: not checked (--resource-check off)')):
            record, code, out, _ = self.run_entry(8, 0, **extra)
            self.assertEqual((record, code), (None, None), extra)
            self.assertIn(said, out)
        for extra in ({'dry_run': True}, {'install_dependencies': True}, {'stage': 'terrain'}):
            record, code, out, _ = self.run_entry(8, 0, **extra)
            self.assertEqual((record, code, out), (None, None, ''), extra)
        with mock.patch.dict(os.environ, {mn.SWITCH_ENV: 'off'}), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertIsNone(mn.entry(build_args(), argparse.ArgumentParser()))
        self.assertEqual(out.getvalue(), '')                    # the suite's builds print nothing more

    def test_the_switch_keys_nothing_and_the_suite_turns_the_check_off(self):
        # a suite runner has far less memory than a whole build needs: its in-process builds (tests that call
        # build.main) must not be refused; this module's own tests turn the check on (machine())
        import build_cache
        self.assertIn(mn.SWITCH_ENV, build_cache.IGNORED_ENV)
        self.assertEqual(env_guard.SUITE_ENV.get(mn.SWITCH_ENV), 'off')

    def test_the_command_line_check(self):
        with machine(16, 0), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(mn.main(['check', '--jobs', '8']), 1)
        self.assertIn('WARN memory: chim needs', out.getvalue())
        with machine(16, 0), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(mn.main(['check', '--jobs', '8', '--swap-gb', '24']), 0)
        self.assertIn('swaps, much slower', out.getvalue())


class FirstMinuteTests(unittest.TestCase):
    """The check runs right after the free space check, before anything long; its decisions reach the run's files."""

    def test_build_py_checks_right_after_the_free_space_check(self):
        text = (ROOT / 'tools' / 'build.py').read_text(encoding='utf-8')
        start = text.index('def _main(')
        at = text.index("args.memory_preflight = __import__('memory_need').entry(args, p)", start)
        self.assertLess(text.index("__import__('disk_need').entry(args, p, storage_pool_dir)", start), at)
        for later in ('retired_flags.check(args)', 'clean_build.configure_clean(', 'build_report.start_lines(args, ROOT)',
                      'Recording input, tool and source checksums', 'build_cache.prepare(steps, run, metadata'):
            self.assertLess(at, text.index(later, start), later)

    def test_the_decision_reaches_build_state_and_the_summary(self):
        import build
        import build_digest
        record = mn.record(decide(32, 8))
        with tempfile.TemporaryDirectory() as workspace:
            args = argparse.Namespace(resource_check='off', dry_run=False, memory_preflight=record)
            metadata = {}
            with contextlib.redirect_stdout(io.StringIO()):
                build.resource_preflight(args, [], metadata)
            self.assertEqual(metadata['memory_preflight'], record)
            run = Path(workspace)
            (run / 'build-state.json').write_text(json.dumps(dict(metadata, status='running', steps=[])),
                                                  encoding='utf-8')
            digest = build_digest.digest(run)
            page = build_digest.markdown(digest)
        self.assertIn('memory:swap:chim', [row['key'] for row in digest['needs_attention']])
        self.assertIn('## Memory plan', page)
        self.assertIn('WARN memory: chim needs at least 26.1 GiB on one worker', page)


if __name__ == '__main__':
    unittest.main()
