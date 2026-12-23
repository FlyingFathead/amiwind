# SPDX-License-Identifier: GPL-3.0-only
"""The pinned OpenBLAS kernel against this processor (tools/blas_crash_check.py, BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-
SEGFAULT-76): the stages' fault handler, the envelope that stops a build in its first seconds, the edge probe that is
only recorded, and the census of a development build."""
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import blas_crash_check as check  # noqa: E402
import build_preflight  # noqa: E402

CRASH = ('a stand-in crash', 'native-crash', (1,), 'a test')


def context(args=None):
    lines = []
    return build_preflight.EarlyContext('inputs', args, log=lines.append), lines


def stage_like(environ=None):
    """The test process's environment with the pinned kernel where this processor runs it, as a build's."""
    import blas_kernel
    environ = dict(os.environ if environ is None else environ)
    try:
        return blas_kernel.pinned_environment(environ)
    except ValueError:
        return environ


class TheStagesEnvironment(unittest.TestCase):
    def test_every_stage_process_gets_the_fault_handler(self):
        self.assertEqual(check.stage_diagnostics({}), {'PYTHONFAULTHANDLER': '1'})
        for path in ('tools/build.py', 'tools/build_parallel.py'):
            text = (ROOT / path).read_text(encoding='utf-8')
            self.assertIn('**THREAD_LIMITS', text, path)
            self.assertIn('**stage_diagnostics()', text, path)
            self.assertIn('from blas_crash_check import stage_diagnostics', text, path)

    def test_the_census_library_is_preloaded_only_when_asked(self):
        self.assertNotIn('LD_PRELOAD', check.stage_diagnostics({'LD_PRELOAD': '/x.so'}))
        found = check.stage_diagnostics({check.CENSUS_LIBRARY_ENV: '/run/census.so', 'LD_PRELOAD': '/x.so'})
        self.assertEqual(found['LD_PRELOAD'], '/x.so /run/census.so')
        self.assertEqual(check.stage_diagnostics({check.CENSUS_LIBRARY_ENV: '/run/census.so'}, census=False),
                         {'PYTHONFAULTHANDLER': '1'})

    def test_no_stage_key_reads_these_variables(self):
        import build_cache
        extra = {'PYTHONFAULTHANDLER': '1', 'LD_PRELOAD': '/run/census.so', check.CENSUS_LIBRARY_ENV: '/run/census.so',
                 check.CENSUS_LOG_ENV: '/run/census.log'}
        before = build_cache.stage_environment(None, None)      # no script: every AMIWIND_ setting counts
        with mock.patch.dict(os.environ, extra):
            after = build_cache.stage_environment(None, None)
        self.assertEqual(before, after)
        for name in extra:
            self.assertFalse(name.startswith(build_cache.ENV_PREFIX), name)

    def test_the_probe_runs_as_a_stage_runs_without_the_census(self):
        from build_parallel import THREAD_LIMITS
        env = check.probe_environment({check.CENSUS_LIBRARY_ENV: '/run/census.so', 'OPENBLAS_CORETYPE': 'Haswell'})
        for name, value in THREAD_LIMITS.items():
            self.assertEqual(env[name], value)
        self.assertEqual(env['PYTHONFAULTHANDLER'], '1')
        self.assertEqual(env['OPENBLAS_CORETYPE'], 'Haswell')
        self.assertNotIn('LD_PRELOAD', env)


class TheEarlyCheck(unittest.TestCase):
    def test_registered_before_any_stage(self):
        self.assertIn(('blas-kernel', 'inputs', 'blas_crash_check:early'), build_preflight.EARLY_CHECKS)

    def test_the_envelope_runs_here_and_the_edge_probe_never_stops(self):
        lines = []
        record, problems = check.check(log=lines.append, environ=stage_like())
        self.assertEqual(problems, [])
        self.assertEqual(record['envelope']['status'], 'ok')
        self.assertEqual(record['envelope']['source'], 'the code reading of 2026-12-22, census not run')
        self.assertEqual(len(record['edge']), len(check.EDGE))
        self.assertTrue(all(row['status'] in ('ok', 'crashed') for row in record['edge']), record['edge'])
        self.assertIn('envelope from the code reading of 2026-12-22, census not run', '\n'.join(lines))
        self.assertIn('edge probe (recorded, never stops a build)', '\n'.join(lines))

    def test_a_crash_in_the_envelope_stops_the_build_and_names_it(self):
        envelope = check.ENVELOPE[:2] + (CRASH,)
        record, problems = check.check(log=lambda line: None, environ=stage_like(), envelope=envelope, edge=())
        self.assertEqual(record['envelope']['status'], 'crashed')
        self.assertEqual(len(problems), 1)
        self.assertIn('a stand-in crash (a test)', problems[0])
        self.assertIn('crashed with', problems[0])
        self.assertIn(check.ENTRY, problems[0])
        if sys.platform.startswith('linux'):
            self.assertIn('signal 11 (SIGSEGV)', problems[0])

    def test_a_crash_in_the_edge_probe_is_recorded_and_never_stops(self):
        edge = (CRASH[:3],)
        record, problems = check.check(log=lambda line: None, environ=stage_like(), envelope=check.ENVELOPE[:1],
                                       edge=edge)
        self.assertEqual(problems, [])
        self.assertEqual(record['edge'][0]['status'], 'crashed')
        self.assertIn('a stand-in crash', check.edge_lines(record)[0])
        self.assertIn('which the stages\' envelope stays below', check.edge_lines(record)[0])

    def test_an_envelope_that_fails_or_hangs_stops_too(self):
        def failing(command, **kw):
            return subprocess.CompletedProcess(command, 1, 'begin a 4 x 4 transform chain @0/0/0\n',
                                               'Traceback ...\nImportError: no numpy\n')

        def hanging(command, **kw):
            raise subprocess.TimeoutExpired(command, kw.get('timeout'), output=b'begin a 4 x 4 inverse @8/16/32\n')
        _, problems = check.check(log=lambda line: None, environ={}, edge=(), runner=failing)
        self.assertIn('failed (exit 1: ImportError: no numpy)', problems[0])
        self.assertIn('in a 4 x 4 transform chain (skeletal_actor', problems[0])
        _, problems = check.check(log=lambda line: None, environ={}, edge=(), runner=hanging)
        self.assertIn('did not end', problems[0])
        self.assertIn('in a 4 x 4 inverse', problems[0])

    def test_a_crash_is_told_from_a_failure(self):
        self.assertEqual(check._ended_by(-11), 'signal 11 (SIGSEGV)')
        self.assertEqual(check._ended_by(139), 'signal 11')
        self.assertEqual(check._ended_by(0xC0000005), 'an access violation')
        self.assertIsNone(check._ended_by(1))
        self.assertIsNone(check._ended_by(0))

    def test_not_run_in_a_setup_mode(self):
        for mode in check.SETUP_MODES:
            ctx, lines = context(types.SimpleNamespace(**{mode: True}))
            with mock.patch.object(check, 'check', side_effect=AssertionError('ran in ' + mode)):
                self.assertEqual(check.early(ctx), [])
            self.assertIn('not run in a setup mode', lines[0])

    def test_the_verdict_is_kept_for_the_build_report(self):
        record = {'kernel': 'Haswell', 'threads': '1', 'processor': 'a processor',
                  'envelope': {'status': 'ok', 'source': check.ENVELOPE_SOURCE, 'operations': 13, 'alignments': 4},
                  'edge': [{'name': 'least squares 500 x 40', 'status': 'crashed', 'ended_by': 'signal 11 (SIGSEGV)',
                            'returncode': -11}]}
        args = types.SimpleNamespace()
        ctx, _ = context(args)
        with mock.patch.object(check, 'check', return_value=(record, [])):
            self.assertEqual(check.early(ctx), [])
        self.assertIs(args.blas_kernel_check, record)
        lines = check.report_lines(record, {'log': '/run/census.log'})
        self.assertIn('OpenBLAS kernel: Haswell, 1 BLAS thread(s)', lines[0])
        self.assertIn('ran to its end', lines[0])
        self.assertIn('Edge probe (recorded, never stops a build): least squares 500 x 40: signal 11', lines[1])
        self.assertIn('/run/census.log', lines[2])
        self.assertIn('not checked', check.report_lines(None)[0])
        text = (ROOT / 'tools/build_report.py').read_text(encoding='utf-8')
        self.assertIn("blas_crash_check.report_lines(getattr(ctx.args, 'blas_kernel_check', None)", text)


class TheCensus(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='aw-blas-census-test-'))
        import project_version
        patcher = mock.patch.object(project_version, 'private_test_options', [])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_refused_for_release_candidates_and_finals(self):
        for version in ('0.0.76-rc1', '0.0.76'):
            args = types.SimpleNamespace(blas_shape_census=str(self.folder / 'census.log'))
            with self.assertRaisesRegex(ValueError, 'private-test waivers'):
                check.start_census(args, version, log=lambda line: None,
                                   runner=mock.Mock(side_effect=AssertionError('compiled')))

    def test_a_development_build_compiles_it_and_preloads_it_into_the_stages(self):
        if not sys.platform.startswith('linux'):
            self.skipTest('the census is Linux only')
        args = types.SimpleNamespace(blas_shape_census=str(self.folder / 'census.log'))
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0, '', ''))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(check.CENSUS_LIBRARY_ENV, None)
            record = check.start_census(args, '0.0.76-dev2', log=lambda line: None, runner=runner)
            self.assertEqual(os.environ[check.CENSUS_LOG_ENV], str(self.folder / 'census.log'))
            self.assertEqual(check.stage_diagnostics()['LD_PRELOAD'].split()[-1], record['library'])
        command = runner.call_args[0][0]
        self.assertIn(str(check.CENSUS_SOURCE), command)
        self.assertIs(args.blas_census_record, record)
        import project_version
        self.assertIn(check.CENSUS_OPTION, project_version.private_test_options)

    def test_nothing_without_the_option_or_in_a_preview(self):
        runner = mock.Mock(side_effect=AssertionError('compiled'))
        self.assertIsNone(check.start_census(types.SimpleNamespace(blas_shape_census=None), '0.0.76', runner=runner))
        if sys.platform.startswith('linux'):
            args = types.SimpleNamespace(blas_shape_census=str(self.folder / 'c.log'), plan=True)
            self.assertIsNone(check.start_census(args, '0.0.76-dev2', log=lambda line: None, runner=runner))

    def test_the_option_is_a_private_test_option_started_before_any_stage(self):
        import build
        args = build.parser().parse_args(['--blas-shape-census', 'census.log'])
        self.assertEqual(args.blas_shape_census, 'census.log')
        self.assertIsNone(build.parser().parse_args([]).blas_shape_census)
        text = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        start = text.index("__import__('blas_crash_check').start_census(")
        self.assertLess(text.index('if not dependencies_first(args, argv'), start)
        self.assertLess(start, text.index('args.release_readiness_record = release_readiness_step(args)'))

    def test_the_library_changes_no_result_and_writes_the_shapes(self):
        compiler = shutil.which(os.environ.get('CC') or 'cc')
        if not sys.platform.startswith('linux') or not compiler:
            self.skipTest('needs Linux and a C compiler')
        library = self.folder / 'census.so'
        subprocess.run([compiler, '-shared', '-fPIC', '-O2', '-o', str(library), str(check.CENSUS_SOURCE), '-ldl'],
                       check=True, capture_output=True)
        code = ('import hashlib, numpy as np\n'
                'r = np.random.default_rng(3)\n'
                'a, b = r.standard_normal((50, 200)), r.standard_normal((200, 30))\n'
                's = np.linalg.solve(np.eye(60) + r.standard_normal((60, 60)) * .1, r.standard_normal((60, 5)))\n'
                'q = np.linalg.lstsq(r.standard_normal((300, 30)), r.standard_normal(300), rcond=None)[0]\n'
                'print(hashlib.sha256((a @ b).tobytes() + s.tobytes() + q.tobytes()).hexdigest())\n')
        log = self.folder / 'census.log'
        base = check.probe_environment(stage_like())
        plain = subprocess.run([sys.executable, '-B', '-c', code], env=base, capture_output=True, text=True,
                               check=True).stdout
        preloaded = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, check=True,
                                   env=dict(base, LD_PRELOAD=str(library), **{check.CENSUS_LOG_ENV: str(log)})).stdout
        self.assertEqual(plain, preloaded)
        written = log.read_text(encoding='utf-8')
        self.assertIn('dgemm order=101 ta=111 tb=111 M=50 N=30 K=200', written)
        self.assertIn('dgesv n nrhs 60 60 5', written)
        self.assertIn('SUMMARY dgemm', written)


if __name__ == '__main__':
    unittest.main()
