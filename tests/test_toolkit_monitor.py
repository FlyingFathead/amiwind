# SPDX-License-Identifier: GPL-3.0-only
"""The AmiWind Toolkit Monitor: read-only build monitoring (tools/monitor_read.py, tools/toolkit_serve.py /monitor/,
amiwind-toolkit/monitor.html). Sample run folders only; DOM stubbed in the page check (no browser claim)."""
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import monitor_read  # noqa: E402
import toolkit_serve  # noqa: E402

RUN = '2026_10_10_v0.0.36-dev3_full-sample_abc1234'
# a step-time ledger: two kits (the second one still validating), a torn line and a line of another format
STEP_LEDGER = ''.join(json.dumps(r) + '\n' for r in [
    {'v': 1, 'ev': 'step', 'id': 'a1-src', 'kind': 'kit.source', 'variant': 'share', 'name': 'kit-001', 'start': 1797900000,
     'end': 1797903180, 'dur_s': 3180, 'exit': 0, 'timing': 'file-times'},
    {'v': 1, 'ev': 'step', 'id': 'a1-val', 'kind': 'kit.validate', 'name': 'kit-001', 'start': 1797903300,
     'end': 1797906000, 'dur_s': 2700, 'exit': 0, 'timing': 'file-times'},
    {'v': 1, 'ev': 'start', 'id': 'b2-src', 'kind': 'kit.source', 'variant': 'mirror', 'name': 'kit-002',
     'start': 1797990000},
    {'v': 1, 'ev': 'end', 'id': 'b2-src', 'end': 1797990113, 'dur_s': 113, 'exit': 0},
    {'v': 1, 'ev': 'start', 'id': 'b2-val', 'kind': 'kit.validate', 'name': 'kit-002', 'start': 1797990200},
    {'v': 1, 'ev': 'step', 'id': 'c3-src', 'kind': 'kit.source', 'variant': 'mirror', 'name': 'kit-003', 'start': 1797980000,
     'end': 1797980121, 'dur_s': 121, 'exit': 0}]) + '{"v": 1, "ev": "st\n' + '{"schema": "aw-result-1"}\n'


def sample_run(builds, run=RUN, status='running'):
    d = Path(builds) / run
    (d / 'logs').mkdir(parents=True)
    (d / 'build-progress.json').write_text(json.dumps({
        'schema': 'amiwind-build-progress-v1', 'run': run, 'status': status, 'updated_at': '2026-10-10T20:38:38+00:00',
        'updated_epoch': 1791664718.8, 'elapsed_seconds': 3459.2, 'budget': 24, 'percent': 19.0, 'eta_seconds': 16916.2,
        'eta_basis': 'critical path', 'eta_at': '2026-10-11T01:20:35+00:00', 'critical_path': ['chim', 'image'],
        'counts': {'passed': 2, 'running': 1, 'pending': 1, 'failed': 0, 'total': 4}, 'cores_now': 23.2,
        # the read and write rates now (TOOLKIT-DISK-IO-MONITOR-76), bytes per second
        'io': {'window_seconds': 5.0, 'disk_source': 'cgroup', 'disk_read_bps': 4000000, 'disk_write_bps': 512000,
               'file_read_bps': 90000000, 'file_write_bps': 1000, 'storage_read_bps': 3000000, 'storage_write_bps': 500000},
        'stages': [{'name': 'setup', 'status': 'passed', 'expected_seconds': 5, 'elapsed_seconds': 0.2},
                   {'name': 'bsp', 'status': 'passed', 'expected_seconds': 24, 'elapsed_seconds': 16.7},
                   {'name': 'chim', 'status': 'running', 'expected_seconds': 6000, 'elapsed_seconds': 3300,
                    'io_now': {'at': 3459.0, 'storage_read_bps': 3000000, 'storage_write_bps': 500000,
                               'file_read_bps': 90000000, 'file_write_bps': 1000}},
                   {'name': 'image', 'status': 'pending', 'expected_seconds': 900}]}), encoding='utf-8')
    (d / 'build-state.json').write_text(json.dumps({
        'schema': 'amiwind-build-receipt-v1', 'status': status, 'input_sha256': {'x%d' % i: 'a' * 64 for i in range(500)},
        'steps': [{'name': 'setup', 'status': 'passed', 'log': '/vol/ws8/build/%s/logs/01-setup.log' % run,
                   'command': ['python3', 'secret-arg'], 'started_seconds': 0.1, 'elapsed_seconds': 0.2, 'returncode': 0},
                  {'name': 'bsp', 'status': 'passed', 'started_seconds': 1.0, 'elapsed_seconds': 16.7, 'jobs': 12},
                  {'name': 'npcs', 'status': 'passed', 'started_seconds': 1.0, 'elapsed_seconds': 12.0, 'jobs': 1},
                  {'name': 'chim', 'status': 'running', 'started_seconds': 20.0, 'jobs': 8}]}), encoding='utf-8')
    (d / 'logs' / '01-setup.log').write_bytes(b'setup done\n')
    (d / 'profile' / 'reads').mkdir(parents=True)
    (d / 'profile' / 'reads' / '32-chim.txt').write_bytes(b'<tools/chim/heap.py\n@tools/chim/heap.py\tring_peak\n>chim-world/chim-heap.json\n')
    (d / 'logs' / '32-chim.log').write_bytes(''.join('CHIM stair gate: frames/x+%02d/y+00/frame.ccf: %d steps\n' % (i, i)
                                                     for i in range(2000)).encode())
    return d


class ServeLoopTests(unittest.TestCase):
    def test_transient_socket_errors_do_not_end_the_server(self):
        # TOOLKIT-SERVE-SOCKET-BUFFER-57: WinError 10055 from select() during a heavy build stopped the Toolkit
        windows = OSError(10055, 'no buffer space')
        windows.winerror = 10055
        self.assertTrue(toolkit_serve.transient_socket_error(windows))
        self.assertTrue(toolkit_serve.transient_socket_error(OSError(errno.ENOBUFS, 'no buffer space')))
        self.assertTrue(toolkit_serve.transient_socket_error(OSError(errno.EMFILE, 'too many open files')))
        self.assertFalse(toolkit_serve.transient_socket_error(OSError(errno.EADDRINUSE, 'address in use')))
        self.assertFalse(toolkit_serve.transient_socket_error(OSError(errno.EACCES, 'permission denied')))


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.builds = self.tmp / 'build'
        self.run_dir = sample_run(self.builds)
        (self.builds / 'not-a-run').mkdir()
        (self.tmp / 'secret.log').write_bytes(b'outside\n')
        self.r = monitor_read.Reader(self.builds)

    def test_runs_files_progress_state(self):
        self.assertEqual([r['run'] for r in self.r.runs()['runs']], [RUN])
        self.assertEqual([f['name'] for f in self.r.files(RUN)['logs']], ['01-setup.log', '32-chim.log'])
        self.assertEqual(self.r.progress(RUN)['progress']['counts']['total'], 4)
        state = self.r.state(RUN)['state']
        self.assertEqual(state['steps'][0], {'name': 'setup', 'status': 'passed', 'jobs': None, 'started_seconds': 0.1,
                                             'elapsed_seconds': 0.2, 'returncode': 0, 'log': '01-setup.log'})
        self.assertNotIn('input_sha256', state)             # a summary, not the whole receipt
        self.assertNotIn('secret-arg', json.dumps(state))

    def test_log_ranges(self):
        size = (self.run_dir / 'logs' / '32-chim.log').stat().st_size
        tail = self.r.log(RUN, '32-chim.log', -1, 100)
        self.assertEqual((tail['offset'], tail['next'], tail['size']), (size - 100, size, size))
        head = self.r.log(RUN, '32-chim.log', 0, 50)
        self.assertEqual((head['offset'], head['next']), (0, 50))
        more = self.r.log(RUN, '32-chim.log', head['next'], 50)
        self.assertEqual(more['offset'], 50)
        self.assertEqual(head['text'] + more['text'], (self.run_dir / 'logs' / '32-chim.log').read_bytes()[:100].decode())
        self.assertEqual(self.r.log(RUN, '32-chim.log', size + 99, 50)['text'], '')       # past the end: nothing yet
        big = self.r.log(RUN, '32-chim.log', 0, 10 ** 9)
        self.assertLessEqual(len(big['text'].encode()), monitor_read.MAX_READ)

    def test_stage_trace(self):
        self.assertEqual([t['name'] for t in self.r.files(RUN)['traces']], ['32-chim.txt'])
        t = self.r.answer({'op': 'trace', 'run': RUN, 'name': '32-chim.txt', 'offset': 0})
        self.assertTrue(t['ok'])
        self.assertIn('@tools/chim/heap.py\tring_peak', t['text'])
        for name in ('../../logs/01-setup.log', '01-setup.log', '../reads/32-chim.txt', 'x/32-chim.txt'):
            self.assertFalse(self.r.answer({'op': 'trace', 'run': RUN, 'name': name})['ok'], name)

    def test_sections_from_the_profile_and_derived_from_the_trace(self):
        import os as _os
        d = self.run_dir
        epoch = 1791660000.0
        prog = json.loads((d / 'build-progress.json').read_text(encoding='utf-8'))
        prog['started_at'] = '2026-10-10T19:20:00+00:00'
        (d / 'build-progress.json').write_bytes(json.dumps(prog).encode())
        epoch = monitor_read.Reader(self.builds)._build_epoch(d, None)
        # the profile: bsp has a section timer; chim has none (sections come from its trace)
        series = [[t, 1.0] for t in range(20, 140)] + [[t, 12.0] for t in range(140, 200)]
        (d / 'build-profile.json').write_bytes(json.dumps({'stages': [
            {'name': 'bsp', 'start': 1.0, 'end': 17.7, 'sections': [
                {'name': 'exec qbsp', 'start': 1.5, 'wall': 6.0, 'cores_avg': 1.4, 'calls': 2, 'min_depth': 0},
                {'name': 'exec vis', 'start': 7.6, 'wall': 4.0, 'cores_avg': 14.4, 'calls': 1, 'min_depth': 0}]},
            {'name': 'chim', 'start': 20.0, 'end': 200.0}],
            'timeline': {'t': [], 'cores': [], 'stages': {'chim': series}}}).encode())
        out = d / 'chim-world' / 'frames'
        out.mkdir(parents=True)
        lines = ['@tools/chim/frame_map.py\tbuild_region']
        for k in range(30):
            f = out / ('vf%04d.chim' % k)
            f.write_bytes(b'x')
            _os.utime(f, (epoch + 25 + 3 * k, epoch + 25 + 3 * k))
            lines.append('>chim-world/frames/vf%04d.chim' % k)
            if k == 10:                         # an import inside the write-heavy stretch is not work
                lines.append('@tools/check_actor_ground.py\t<module>')
                lines.append('@tools/build_parallel.py\t_pool_worker_init')
        trace = d / 'profile' / 'reads' / '32-chim.txt'
        trace.write_bytes(('\n'.join(lines) + '\n').encode())
        _os.utime(trace, (epoch + 200, epoch + 200))
        a = self.r.answer({'op': 'sections', 'run': RUN, 'stage': '05-bsp'})
        self.assertEqual(a['source'], 'profile')
        self.assertEqual([s['name'] for s in a['sections']], ['exec qbsp', 'exec vis'])
        b = self.r.answer({'op': 'sections', 'run': RUN, 'stage': '32-chim'})
        self.assertTrue(b['ok'], b)
        self.assertEqual(b['source'], 'trace')
        self.assertIn('approximate', b['note'])
        names = ' '.join(s['name'] for s in b['sections'])
        self.assertIn('vf*.chim x30', names)                      # named by what it wrote
        self.assertNotIn('check_actor_ground', names)            # the import is not what ran
        self.assertNotIn('_pool_worker_init', names)
        low = [s for s in b['sections'] if s.get('low_run') or (s['cores'] is not None and s['cores'] < 4 and s['end'] - s['start'] > 60)]
        self.assertTrue(low, b['sections'])
        self.assertTrue(all(s['start'] >= 20 for s in b['sections']))
        for bad in ('../32-chim', '32-chim/../x', 'chim', '32-chim.txt'):
            self.assertFalse(self.r.answer({'op': 'sections', 'run': RUN, 'stage': bad})['ok'], bad)

    def test_traversal_and_bad_names_are_refused(self):
        for run, name in ((RUN, '../build-progress.json'), (RUN, '..'), (RUN, 'x/../../secret.log'), ('..', 'secret.log'),
                          ('../' + RUN, '01-setup.log'), (RUN, '01-setup.txt'), (RUN, '/etc/passwd'), (RUN, 'a\\b.log'),
                          ('x;rm -rf ~', '01-setup.log'), (RUN, '$(id).log'), ('', '01-setup.log')):
            with self.assertRaises(monitor_read.Refused, msg=(run, name)):
                self.r.log(run, name)
        for op in ('progress', 'state', 'timeline', 'files'):
            self.assertFalse(self.r.answer({'op': op, 'run': '../build'})['ok'])
        self.assertFalse(self.r.answer({'op': 'shell', 'cmd': 'id'})['ok'])
        self.assertFalse(self.r.answer(['op'])['ok'])

    @unittest.skipIf(os.name == 'nt', 'symbolic links need privileges on Windows')
    def test_symbolic_links_are_not_followed(self):
        os.symlink(self.tmp / 'secret.log', self.run_dir / 'logs' / '99-link.log')
        with self.assertRaises(monitor_read.Refused):
            self.r.log(RUN, '99-link.log')
        self.assertNotIn('99-link.log', [f['name'] for f in self.r.files(RUN)['logs']])

    def test_timeline_is_downsampled(self):
        n = 5000
        (self.run_dir / 'build-profile.json').write_text(json.dumps({
            'status': 'passed', 'wall_seconds': n, 'budget': 24, 'host_cpus': 24,
            'stages': [{'name': 'chim', 'status': 'passed', 'start': 10, 'end': 4000, 'wall': 3990, 'cores_avg': 3.1}],
            'timeline': {'t': list(range(n)), 'cores': [1.0] * n}}), encoding='utf-8')
        t = self.r.timeline(RUN)['timeline']
        self.assertLessEqual(len(t['cores']), 2 * monitor_read.TIMELINE_POINTS)
        self.assertEqual(t['stages'][0]['name'], 'chim')
        self.assertIsNone(t['io'])     # a profile from before the sampler read I/O: the page marks the strips

    def test_timeline_carries_the_io_strips_and_stage_totals(self):
        # TOOLKIT-DISK-IO-MONITOR-76: the Disk read/write and File read/write strips, downsampled as time-weighted
        # means so the bytes under each curve are kept (a picked sample would drop a burst between picks)
        n = 3000
        burst = [0] * n
        burst[1001] = 600_000_000           # one second of 600 MB/s between two picked samples
        (self.run_dir / 'build-profile.json').write_text(json.dumps({
            'status': 'passed', 'wall_seconds': n, 'budget': 24, 'host_cpus': 24,
            'stages': [{'name': 'chim', 'status': 'passed', 'start': 10, 'end': 2900, 'wall': 2890, 'cores_avg': 3.1,
                        'read_bytes': 5_000_000, 'write_bytes': 7_000_000, 'rchar': 900_000_000, 'wchar': 8_000_000,
                        'io_source': 'proc', 'io_peak': {'file_read_bps': [1001.0, 600_000_000]}},
                       {'name': 'image', 'status': 'passed', 'start': 2900, 'end': 3000, 'wall': 100}],
            'timeline': {'t': list(range(n)), 'cores': [1.0] * n, 'io_source': 'proc', 'disk_source': 'cgroup',
                         'disk_read_bps': [None] + [4_000_000] * (n - 1), 'disk_write_bps': [None] + [0] * (n - 1),
                         'file_read_bps': burst, 'file_write_bps': [1000] * n,
                         'storage_read_bps': [0] * n, 'storage_write_bps': [0] * n}}), encoding='utf-8')
        t = self.r.timeline(RUN)['timeline']
        io = t['io']
        self.assertEqual(io['disk_source'], 'cgroup')
        self.assertEqual(sorted(k for k in io if k.endswith('_bps')), sorted(monitor_read.IO_KEYS))
        self.assertLessEqual(len(io['file_read_bps']), 2 * monitor_read.TIMELINE_POINTS)
        self.assertEqual(len(io['file_read_bps']), len(t['cores']))
        # the first sample has no rate yet: left out of its bucket's mean, never counted as 0
        self.assertEqual(io['disk_read_bps'][0][1], 4_000_000)
        self.assertEqual(io['disk_read_bps'][1][1], 4_000_000)
        self.assertEqual(monitor_read.io_buckets([0.0, 1.0, 2.0], [None, None, 5], 1), [[0.0, None], [1.0, None], [2.0, 5]])
        # the burst's 600 MB are still under the curve: bucket width x mean
        times = [row[0] for row in io['file_read_bps']]
        kept = sum(row[1] * (times[i] - times[i - 1]) for i, row in enumerate(io['file_read_bps']) if i > 0)
        self.assertAlmostEqual(kept, 600_000_000, delta=600_000_000 * 0.01)
        chim = t['stages'][0]
        self.assertEqual((chim['read_bytes'], chim['rchar'], chim['io_source']), (5_000_000, 900_000_000, 'proc'))
        self.assertEqual(chim['io_peak']['file_read_bps'], [1001.0, 600_000_000])
        self.assertNotIn('read_bytes', t['stages'][1])     # only the keys a stage has

    def test_serve_protocol(self):
        import io
        out = io.StringIO()
        monitor_read.serve(self.r, io.StringIO('{"op":"runs"}\nnot json\n{"op":"log","run":"..","name":"x.log"}\n'), out)
        answers = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertTrue(answers[0]['ok'])
        self.assertFalse(answers[1]['ok'])
        self.assertFalse(answers[2]['ok'])

    def test_console_tail(self):
        logs = self.tmp / 'aw-logs'
        logs.mkdir()
        (logs / (RUN + '.console.log')).write_bytes(b'line 1\nline 2\n')
        self.assertEqual(monitor_read.tail_file(logs, RUN + '.console.log', 0)['text'], 'line 1\nline 2\n')
        for bad in ('../secret.log', 'x.log', RUN + '.console.log/..'):
            with self.assertRaises(monitor_read.Refused):
                monitor_read.tail_file(logs, bad)


class ServerTests(unittest.TestCase):
    """The /monitor/ endpoints through a real server on a free port: GET only, checked names, nothing else served."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.builds = cls.tmp / 'build'
        sample_run(cls.builds)
        (cls.tmp / 'secret.json').write_bytes(b'{"secret": 1}')
        cls.results = cls.tmp / 'results'
        cls.results.mkdir()
        (cls.results / 'gate-1.json').write_text(json.dumps({'schema': 'aw-result-1', 'kind': 'gate', 'gate': 1,
                                                             'status': 'passed', 'seconds': 12.5, 'run_name': 'g1',
                                                             'numbers': {'tests': 10, 'blob': 'x' * 500}}))
        (cls.results / 'other.json').write_bytes(b'{"schema": "something-else"}')
        cls.logs = cls.tmp / 'logs'
        cls.logs.mkdir()
        (cls.logs / (RUN + '.console.log')).write_bytes(b'console line\n')
        cls.steps = cls.tmp / 'step-times.jsonl'
        cls.steps.write_text(STEP_LEDGER, encoding='utf-8')
        H = toolkit_serve.Handler
        cls.saved = (H.builds, H.results_dir, H.console_dir, H.step_times)
        H.builds = toolkit_serve.Cached(toolkit_serve.LocalBuilds(cls.builds))
        H.results_dir, H.console_dir, H.step_times = cls.results, cls.logs, cls.steps
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        H = toolkit_serve.Handler
        H.builds, H.results_dir, H.console_dir, H.step_times = cls.saved
        shutil.rmtree(cls.tmp, True)

    def get(self, path, method='GET'):
        req = urllib.request.Request(self.base + path, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_endpoints(self):
        code, body = self.get('/monitor/runs.json')
        self.assertEqual((code, json.loads(body)['runs'][0]['run']), (200, RUN))
        code, body = self.get('/monitor/run/%s/progress.json' % RUN)
        self.assertEqual(json.loads(body)['progress']['status'], 'running')
        code, body = self.get('/monitor/run/%s/log/32-chim.log?offset=0&max=40' % RUN)
        d = json.loads(body)
        self.assertEqual((d['offset'], d['next']), (0, 40))
        code, body = self.get('/monitor/run/%s/trace/32-chim.txt?offset=0' % RUN)
        self.assertEqual((code, json.loads(body)['next']), (200, 77))
        self.assertEqual(self.get('/monitor/run/%s/trace/01-setup.log' % RUN)[0], 400)
        code, body = self.get('/monitor/console/%s?offset=0' % RUN)
        self.assertEqual(json.loads(body)['text'], 'console line\n')
        rows = json.loads(self.get('/monitor/results.json')[1])['results']
        self.assertEqual([r['run_name'] for r in rows], ['g1'])                 # aw-result-1 only
        self.assertNotIn('blob', rows[0]['numbers'])                           # long values left out
        self.assertEqual(json.loads(self.get('/monitor/config.json')[1]),
                         {'ok': True, 'builds': True, 'results': True, 'console': True, 'machine': False,
                          'steps': True, 'build_eta': False})
        self.assertEqual(self.get('/monitor/machine.json')[0], 404)             # off unless --machine-jobs

    def test_step_times(self):
        code, body = self.get('/monitor/steps.json')
        d = json.loads(body)
        self.assertEqual((code, d['ok']), (200, True))
        self.assertEqual([r['name'] for r in d['runs']], ['kit-002', 'kit-003', 'kit-001'])      # newest first
        self.assertEqual([s['kind'] for s in d['runs'][0]['steps']], ['kit.source', 'kit.validate'])
        self.assertTrue(d['runs'][0]['running'])
        kinds = {k['key']: k for k in d['kinds']}
        self.assertEqual(sorted(kinds), ['kit.source[mirror]', 'kit.source[share]', 'kit.validate'])   # variants apart
        self.assertEqual((kinds['kit.source[mirror]']['n'], kinds['kit.source[mirror]']['median_s']), (2, 117.0))
        self.assertEqual(kinds['kit.source[share]']['p90_s'], 3180)
        self.assertEqual([s['id'] for s in d['open']], ['b2-val'])                               # still running
        view = toolkit_serve.step_times(self.steps, now=1797990260)
        self.assertEqual(view['open'][0]['elapsed_s'], 60.0)
        self.assertEqual(toolkit_serve.step_times(self.tmp / 'none.jsonl'), {'ok': False, 'error': 'unreadable'})
        small = toolkit_serve.step_times(self.steps, max_bytes=300)          # only the newest part: whole lines only
        self.assertTrue(small['ok'])
        self.assertTrue(all(s['kind'] != 'kit.validate' or s['name'] != 'kit-001' for r in small['runs'] for s in r['steps']))
        self.assertEqual(toolkit_serve._quantile_90([1, 2, 3, 4, 5, 6, 7, 8, 9, 100]), 9)
        self.assertEqual(toolkit_serve._median([3, 1, 2, 10]), 2.5)
        saved, toolkit_serve.Handler.step_times = toolkit_serve.Handler.step_times, None
        try:
            self.assertEqual(self.get('/monitor/steps.json')[0], 404)                           # off unless --step-times
        finally:
            toolkit_serve.Handler.step_times = saved

    def test_build_estimates(self):
        fixtures = ROOT / 'tests' / 'build-eta'
        logs = self.tmp / 'eta-logs'
        logs.mkdir()
        reuse = '2026_12_22_v0.0.76-dev1_full-v0.0.76-dev1_d1be947'
        palette = '2026_12_23_v0.0.76-dev2_full-v0.0.76-dev2-try2_84e7854'
        shutil.copyfile(fixtures / 'reuse-heavy.console.txt', logs / (reuse + '.console.log'))
        shutil.copyfile(fixtures / 'palette-rebuild.console.txt', logs / (palette + '.console.log'))
        (logs / 'other.console.log').write_bytes(b'no plan here\n')
        eta = toolkit_serve.BuildEstimates(logs, fixtures / 'history.json')
        d = eta.doc()
        self.assertTrue(d['ok'])
        rows = {r['run']: r for r in d['builds']}
        self.assertEqual(sorted(rows), sorted([reuse, palette]))
        done = rows[reuse]
        self.assertEqual(done['state'], 'ended')
        self.assertEqual(done['score']['actual_s'], 2214.0)
        self.assertTrue(done['score']['first']['inside'])
        self.assertEqual(sorted(done['score']['at']), ['25', '50', '75'])
        self.assertEqual(d['errors'], [{'run': reuse, 'id': done['first']['id'],
                                        'error_pct': done['score']['first']['error_pct'], 'inside': True}])
        live = rows[palette]
        self.assertEqual(live['state'], 'running')
        self.assertEqual(live['first']['plan']['to_bake'], 20993)
        self.assertGreater(live['now']['mid_s'], live['now']['clock_s'])
        self.assertIn('left', live)
        # the log grows: read on from where it stopped, the estimate moves
        with open(logs / (palette + '.console.log'), 'ab') as f:
            f.write(b'[eta] 30.0 %, ETA 9h00m (at 2026-12-23 12:00) | chim-room-batches: ~8h left, '
                    b"1500/1946 Residents done, 40 s each here (log counter 'Residents')\n")
        again = {r['run']: r for r in eta.doc()['builds']}[palette]
        self.assertLess(again['now']['mid_s'], live['now']['mid_s'])
        self.assertNotEqual(again['now']['id'], live['now']['id'])
        self.assertEqual([r['run'] for r in eta.doc(run=reuse)['builds']], [reuse])
        # stopped: a log without its end lines, unwritten for hours, gets no live estimate
        old = eta.doc(now=time.time() + 3 * 3600)
        self.assertEqual({r['run']: r['state'] for r in old['builds']}[palette], 'stopped')
        self.assertFalse(toolkit_serve.BuildEstimates(logs, self.tmp / 'none.json').doc()['ok'])
        H = toolkit_serve.Handler
        saved, H.build_eta = H.build_eta, eta
        try:
            code, body = self.get('/monitor/build-eta.json?run=' + reuse)
            self.assertEqual((code, [r['run'] for r in json.loads(body)['builds']]), (200, [reuse]))
            self.assertEqual(self.get('/monitor/build-eta.json?run=../x')[0], 400)
            steps = json.loads(self.get('/monitor/steps.json')[1])
            self.assertIn(reuse, [r['run'] for r in steps['builds']])
            self.assertEqual(steps['build_errors'][0]['run'], reuse)
            self.assertTrue(json.loads(self.get('/monitor/config.json')[1])['build_eta'])
        finally:
            H.build_eta = saved
        self.assertEqual(self.get('/monitor/build-eta.json')[0], 404)                       # off unless --build-eta-history

    def test_a_perf_guard_only_failure_is_its_own_outcome(self):
        def doc(**kw):
            base = {'schema': 'aw-result-1', 'kind': 'build', 'status': 'failed', 'run_name': 'b', 'failed_steps': ['perf-guard'],
                    'steps': {'build': {'exit': 3, 'ok': True}, 'perf-guard': {'exit': 0, 'ok': False}},
                    'perf_guard': {'verdict': 'failed', 'failing': ['fog 12 %', 'draw 9 %']}}
            base.update(kw)
            return base
        with tempfile.TemporaryDirectory() as tmp:
            for name, d in (('perf', doc()), ('other', doc(failed_steps=['perf-guard', 'check'])),
                            ('stage', doc(steps={'build': {'exit': 1, 'ok': False}}, failed_steps=['perf-guard'])),
                            ('named', doc(outcome='passed-perf-guard-failed', failed_steps=[])),
                            ('ok', doc(status='passed', failed_steps=[]))):
                d['run_name'] = name
                (Path(tmp) / (name + '.json')).write_text(json.dumps(d), encoding='utf-8')
            rows = {r['run_name']: r for r in toolkit_serve.recent_results(tmp)}
        self.assertEqual(rows['perf']['outcome'], 'passed-perf-guard-failed')
        self.assertEqual(rows['perf']['status'], 'failed')                      # the record's status is unchanged
        self.assertEqual(rows['perf']['perf_failing'], ['fog 12 %', 'draw 9 %'])
        self.assertEqual(rows['other']['outcome'], 'failed')                    # another step failed too
        self.assertEqual(rows['stage']['outcome'], 'failed')                    # a stage failed
        self.assertEqual(rows['named']['outcome'], 'passed-perf-guard-failed')  # the record's own field wins
        self.assertEqual(rows['ok']['outcome'], 'passed')
        self.assertNotIn('perf_failing', rows['ok'])

    def test_machine_jobs_lists_gates_tests_and_pregates_with_cores(self):
        stats = '\n'.join(['amiwind-gate-5320|350.00%|1.2GiB / 31GiB', 'aw-pregate-x|100%|2GiB / 31GiB',
                           'aw-job-1|12%|10MiB / 31GiB', 'amiwind-toolkit-monitor-8031|1%|5MiB / 256MiB', 'postgres|90%|1GiB / 2GiB'])

        def run(argv, **kw):
            self.assertEqual(argv[0], 'docker')
            self.assertEqual(argv[1] in ('stats', 'info'), True)                 # read-only calls only
            return subprocess.CompletedProcess(argv, 0, stdout=stats if argv[1] == 'stats' else '24\n', stderr='')
        m = toolkit_serve.machine_jobs('docker', run)
        self.assertTrue(m['ok'])
        self.assertEqual([(j['name'], j['kind'], j['cores']) for j in m['jobs']],
                         [('amiwind-gate-5320', 'gate', 3.5), ('aw-pregate-x', 'pregate', 1.0), ('aw-job-1', 'job', 0.12)])
        self.assertEqual((m['cores_used'], m['machine_cores']), (4.62, 24))
        bad = toolkit_serve.machine_jobs('docker', lambda argv, **kw: subprocess.CompletedProcess(argv, 1, stdout='', stderr='x'))
        self.assertFalse(bad['ok'])
        gone = toolkit_serve.machine_jobs('docker-never-run')
        self.assertFalse(gone['ok'])

    def test_machine_cpu_percent_is_the_busy_share_between_two_readings(self):
        # TOOLKIT-MACHINE-CPU-TOTAL-77: two fake /proc/stat readings (busy, total jiffies); the first has nothing to compare
        readings = iter([(100, 1000), (100 + 520, 1000 + 1000), (620, 2000), None, (700, 2100)])
        cpu = toolkit_serve.MachineCpu(lambda: next(readings))
        self.assertIsNone(cpu.percent())                  # the first poll after the start: measuring
        self.assertEqual(cpu.percent(), 52.0)             # 520 busy of 1000 jiffies
        self.assertIsNone(cpu.percent())                  # no time passed: nothing to compare, never a division by zero
        self.assertIsNone(cpu.percent())                  # an unreadable /proc/stat
        self.assertEqual(cpu.percent(), 80.0)             # compares with the last good reading: 80 busy of 100 jiffies
        # the real reader needs no docker call and never raises
        self.assertIsNone(toolkit_serve.MachineCpu(lambda: None).percent())

    def test_hwinfo_option_reads_the_newest_row_with_its_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'sensors.csv'
            head = 'Date,Time,Core Clock [MHz],Total CPU Usage [%],Core Temp [C]'
            rows = ['25.12.2026,21:50:01.100,4200,40.5,55', '25.12.2026,21:50:02.100,4210,"61,3",56']
            log.write_text('\r\n'.join([head] + rows) + '\r\n', encoding='latin-1')
            written = log.stat().st_mtime
            fresh = toolkit_serve.hwinfo_cpu(log, now=written + 3)
            self.assertEqual(fresh, {'percent': 61.3, 'age_seconds': 3.0, 'stale': False})      # the newest row, a decimal comma
            stale = toolkit_serve.hwinfo_cpu(log, now=written + 600)
            self.assertEqual((stale['percent'], stale['stale']), (61.3, True))                   # old: stale, not current
            self.assertFalse(toolkit_serve.hwinfo_cpu(log, now=written + 119)['stale'])
            self.assertTrue(toolkit_serve.hwinfo_cpu(log, now=written + 121)['stale'])
            # a long log: only the header and the tail are read, and a cut first line of the tail is never a row
            big = Path(tmp) / 'big.csv'
            body = ['25.12.2026,21:%02d:00.000,4200,%d.0,55' % (i % 60, i % 100) for i in range(3000)]
            big.write_text('\n'.join([head] + body + ['25.12.2026,22:00:00.000,4200,77.7,55']) + '\n', encoding='latin-1')
            self.assertGreater(big.stat().st_size, toolkit_serve.HWINFO_TAIL)
            self.assertEqual(toolkit_serve.hwinfo_cpu(big, now=big.stat().st_mtime)['percent'], 77.7)
            # a partly written last line is skipped for the row before it
            big.write_text(big.read_text(encoding='latin-1') + '25.12.2026,22:00:01.000,42', encoding='latin-1')
            self.assertEqual(toolkit_serve.hwinfo_cpu(big, now=big.stat().st_mtime)['percent'], 77.7)
            # no such column, no rows yet, no file
            other = Path(tmp) / 'other.csv'
            other.write_text('Date,Time,Fan [RPM]\n25.12.2026,21:50:01.100,900\n', encoding='latin-1')
            self.assertIn('Total CPU Usage', toolkit_serve.hwinfo_cpu(other)['error'])
            empty = Path(tmp) / 'empty.csv'
            empty.write_text(head + '\n', encoding='latin-1')
            self.assertIn('no readings', toolkit_serve.hwinfo_cpu(empty)['error'])
            self.assertIn('not readable', toolkit_serve.hwinfo_cpu(Path(tmp) / 'missing.csv')['error'])

    def test_the_machine_json_carries_the_cpu_percent_and_the_option_is_off_by_default(self):
        H = toolkit_serve.Handler
        saved = (H.machine_docker, H.machine_io, H.machine_cache, H.machine_cpu, H.machine_hwinfo)
        self.assertIsNone(H.machine_hwinfo)                                    # default off
        stats = 'aw-job-1|120%|10MiB / 31GiB'
        runner = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout=stats if argv[1] == 'stats' else '24\n', stderr='')
        orig = toolkit_serve.machine_jobs
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 's.csv'
            log.write_text('Date,Time,Total CPU Usage [%]\n25.12.2026,21:50:01.100,33.3\n', encoding='latin-1')
            readings = iter([(0, 100), (50, 200)])
            H.machine_docker, H.machine_io, H.machine_cache = 'docker', None, (0.0, None)
            H.machine_cpu, H.machine_hwinfo = toolkit_serve.MachineCpu(lambda: next(readings)), log
            toolkit_serve.machine_jobs = lambda docker='docker', run=subprocess.run: orig(docker, runner)
            server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                def get():
                    with urllib.request.urlopen('http://127.0.0.1:%d/monitor/machine.json' % server.server_address[1], timeout=10) as r:
                        return json.loads(r.read())
                first = get()
                self.assertIsNone(first['vm_cpu_percent'])                     # the first poll: measuring
                self.assertEqual(first['hwinfo']['percent'], 33.3)
                H.machine_cache = (0.0, None)                                  # the cache's period over
                second = get()
                self.assertEqual(second['vm_cpu_percent'], 50.0)
                self.assertEqual(second['cores_used'], 1.2)
            finally:
                server.shutdown()
                server.server_close()
                toolkit_serve.machine_jobs = orig
                H.machine_docker, H.machine_io, H.machine_cache, H.machine_cpu, H.machine_hwinfo = saved

    def test_the_hwinfo_option_needs_the_machine_view(self):
        with self.assertRaises(SystemExit):
            toolkit_serve.main(['--machine-hwinfo', 'x.csv'])

    def test_traversal_and_bad_input_are_refused(self):
        for path in ('/monitor/run/..%2f..%2fsecret.json/progress.json', '/monitor/run/%2e%2e/progress.json',
                     '/monitor/run/%s/log/..%%2f..%%2fbuild-progress.json' % RUN, '/monitor/run/%s/log/x;id.log' % RUN,
                     '/monitor/run/%s/log/01-setup.log?offset=1e9' % RUN, '/monitor/run/%s/log/01-setup.log?max=abc' % RUN,
                     '/monitor/console/..%2fsecret', '/monitor/run/%s/../secret.json' % RUN, '/monitor/run/a%5cb/files.json',
                     '/monitor/run/%s/build-state.json' % RUN, '/monitor/../secret.json'):
            code, body = self.get(path)
            self.assertIn(code, (400, 404), path)
            self.assertNotIn(b'secret', body.replace(b'secret.json', b''), path)

    def test_nothing_but_get(self):
        for method in ('POST', 'PUT', 'DELETE', 'PATCH'):
            code, _ = self.get('/monitor/runs.json', method)
            self.assertIn(code, (405, 501), method)

    def test_command_source_is_fixed_and_requests_are_data(self):
        argv = [sys.executable, '-I', str(ROOT / 'tools' / 'monitor_read.py'), '--root', 'builds=%s' % self.builds, '--serve']
        source = toolkit_serve.CommandBuilds(argv)
        try:
            self.assertEqual(source.ask({'op': 'runs'})['runs'][0]['run'], RUN)
            answer = source.ask({'op': 'log', 'run': RUN, 'name': '01-setup.log', 'offset': 0, 'max': 100})
            self.assertEqual(answer['text'], 'setup done\n')
            self.assertFalse(source.ask({'op': 'log', 'run': '$(touch pwned)', 'name': 'x.log'})['ok'])
            self.assertEqual(source.argv, argv)                                 # requests never change the command
        finally:
            source.stop()
        self.assertFalse((Path.cwd() / 'pwned').exists())


def container_reading(uptime, cpu_usec, block, procs, self_pid='999'):
    """The text of one MACHINE_IO_SCRIPT reading: procs are (pid, ppid, start, state, (read_bytes, write_bytes, rchar,
    wchar) or None for unreadable counters); the reading's own grep (SELF_PID) reads a lot, as a real one does."""
    lines = ['@self %s' % self_pid, '/proc/uptime:%s 100.00' % uptime, '/sys/fs/cgroup/cpu.stat:usage_usec %d' % cpu_usec,
             '/sys/fs/cgroup/cpu.stat:user_usec 1', '/sys/fs/cgroup/memory.current:%d' % (3 << 30),
             '/sys/fs/cgroup/io.stat:8:64 rbytes=%d wbytes=%d rios=1 wios=1 dbytes=0 dios=0' % block,
             '/sys/fs/cgroup/io.stat:8:80 rbytes=0 wbytes=0 rios=0 wios=0 dbytes=0 dios=0']
    for pid, ppid, start, state, io in list(procs) + [(self_pid, '0', '1', 'R', (0, 0, 10 ** 9, 0))]:
        lines.append('/proc/%s/stat:%s (git: a) b) %s %s 1 1 0 -1 4194560 100 0 0 0 5 3 0 0 20 0 1 0 %s 1000 100'
                     % (pid, pid, state, ppid, start))
        if io is not None:
            lines += ['/proc/%s/io:rchar: %d' % (pid, io[2]), '/proc/%s/io:wchar: %d' % (pid, io[3]),
                      '/proc/%s/io:syscr: 1' % pid, '/proc/%s/io:syscw: 1' % pid, '/proc/%s/io:read_bytes: %d' % (pid, io[0]),
                      '/proc/%s/io:write_bytes: %d' % (pid, io[1]), '/proc/%s/io:cancelled_write_bytes: 0' % pid]
    return '\n'.join(lines) + '\n'


class MachineIoTests(unittest.TestCase):
    """TOOLKIT-DISK-IO-MONITOR-76: read and write per container in the machine view (--machine-io)."""

    # a clone reading a file share at 4 MB/s on 0.13 cores, a reaped child, a new process, an unreadable one
    BEFORE = container_reading(1000.0, 50_000_000, (2_000_000, 300_000_000), [
        ('1', '0', '5', 'S', None), ('50', '1', '700', 'D', (10_000_000, 0, 10_000_000, 1000)),
        ('60', '50', '800', 'S', (0, 0, 1_000_000, 0))])
    AFTER = container_reading(1010.0, 51_300_000, (2_000_000, 300_500_000), [
        ('1', '0', '5', 'S', None), ('50', '1', '700', 'D', (50_000_000, 0, 13_500_000, 1000)),
        ('70', '50', '1500', 'R', (0, 0, 500_000, 20_000))])

    def test_a_reading_is_parsed(self):
        r = toolkit_serve.parse_container_reading(self.BEFORE)
        self.assertEqual((r['uptime'], r['cpu_usec'], r['memory'], r['block']), (1000.0, 50_000_000, 3 << 30, [2_000_000, 300_000_000]))
        self.assertEqual(sorted(r['procs']), ['1', '50', '60'])                 # the reading's own grep left out
        self.assertEqual(r['procs']['50'], {'ppid': '1', 'start': '700', 'state': 'D', 'comm': 'git: a) b',
                                            'io': [10_000_000, 0, 10_000_000, 1000]})
        self.assertIsNone(r['procs']['1']['io'])
        self.assertIsNone(toolkit_serve.parse_container_reading('sh: grep: not found\n')['uptime'])

    def test_rates_count_each_byte_once(self):
        before, after = (toolkit_serve.parse_container_reading(t) for t in (self.BEFORE, self.AFTER))
        rates = toolkit_serve.container_rates(before, after)
        self.assertEqual(rates['seconds'], 10.0)
        self.assertEqual(rates['cores'], 0.13)
        self.assertEqual((rates['disk_read_bps'], rates['disk_write_bps']), (0, 50_000))   # the share is not block I/O
        # 50 grew 3.5 MB, 1 MB of it the reaped child's bytes counted before; 70 is new (all of its bytes)
        self.assertEqual(rates['file_read_bps'], (2_500_000 + 500_000) // 10)
        self.assertEqual(rates['file_write_bps'], 2_000)
        self.assertEqual(rates['storage_read_bps'], 4_000_000)                 # what the share fetched: 4 MB/s
        self.assertEqual((rates['blocked'], rates['top']), (1, '50'))
        self.assertIsNone(toolkit_serve.container_rates(after, before))        # time ran backwards: no rates
        self.assertIsNone(toolkit_serve.container_rates(None, after))

    def test_machine_view_reads_each_container_at_most_every_period_with_one_fixed_command(self):
        calls, readings, clock = [], {'aw-kitcheck': [self.BEFORE, self.AFTER]}, [5000.0]

        def run(argv, **kw):
            calls.append(argv)
            self.assertEqual(argv[:2], ['docker', 'exec'])
            self.assertEqual(argv[3:], ['sh', '-c', toolkit_serve.MACHINE_IO_SCRIPT])   # never built from a request
            texts = readings.get(argv[2])
            return subprocess.CompletedProcess(argv, 0 if texts else 1, stdout=texts.pop(0) if texts else '', stderr='')
        mio = toolkit_serve.MachineIo('docker', run, every=15.0, clock=lambda: clock[0])
        jobs = [('aw-kitcheck', 'job'), ('amiwind-gate-1', 'gate')]
        mio.round(jobs)
        mio.round(jobs)                                   # within the period: nothing read again
        self.assertEqual([c[2] for c in calls], ['aw-kitcheck', 'amiwind-gate-1'])
        clock[0] += 15
        mio.round(jobs)
        doc = mio.update({'ok': True, 'jobs': [{'name': 'aw-kitcheck', 'kind': 'job', 'cores': 0.13},
                                               {'name': 'amiwind-gate-1', 'kind': 'gate', 'cores': 1.0}]})
        kit = doc['jobs'][0]['io']
        self.assertEqual((kit['file_read_bps'], kit['disk_write_bps'], kit['blocked']), (300_000, 50_000, 1))
        self.assertIsNone(doc['jobs'][1]['io'])           # not readable: no rates, never made up
        self.assertEqual((doc['io'], doc['io_every']), (True, 15.0))
        job = mio.job('aw-kitcheck')
        self.assertEqual(len(job['readings']), 2)
        self.assertEqual(job['readings'][1][1:], [0.13, 3 << 30, 0, 50_000, 300_000, 2_000])
        self.assertIsNone(mio.job('postgres'))
        mio.read('a;b') and self.fail('a bad name is never run')
        self.assertEqual(len(calls), 4)                   # two rounds of two, the one inside the period read nothing
        # a container that is no longer listed is forgotten
        mio.update({'ok': True, 'jobs': []})
        self.assertIsNone(mio.job('aw-kitcheck'))

    def test_the_server_serves_the_readings_of_a_listed_container_only(self):
        H = toolkit_serve.Handler
        saved = (H.machine_docker, H.machine_io, H.machine_cache)
        mio = toolkit_serve.MachineIo('docker', lambda argv, **kw: subprocess.CompletedProcess(argv, 1, stdout='', stderr=''))
        mio.history['aw-kitcheck'] = {'kind': 'job', 'readings': [[1.0, 0.1, 5, None, None, None, None]]}
        H.machine_docker, H.machine_io = 'docker-never-run', mio
        H.machine_cache = (time.time(), {'ok': True, 'jobs': [{'name': 'aw-kitcheck', 'kind': 'job', 'cpu_pct': 10,
                                                               'cores': 0.1, 'mem': '1GiB'}], 'cores_used': 0.1})
        server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % server.server_address[1]
        try:
            def get(path):
                try:
                    with urllib.request.urlopen(base + path, timeout=10) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, e.read()        # a refusal may be a plain error page
            code, doc = get('/monitor/machine.json')
            self.assertEqual((code, doc['io'], doc['jobs'][0]['io']), (200, True, None))
            code, job = get('/monitor/machine/aw-kitcheck.json')
            self.assertEqual((code, job['readings']), (200, [[1.0, 0.1, 5, None, None, None, None]]))
            for bad in ('postgres', 'a%3Bb', '..%2fx'):
                self.assertIn(get('/monitor/machine/%s.json' % bad)[0], (400, 404), bad)
        finally:
            server.shutdown()
            server.server_close()
            H.machine_docker, H.machine_io, H.machine_cache = saved

    def test_the_option_needs_the_machine_view(self):
        with self.assertRaises(SystemExit):
            toolkit_serve.main(['--machine-io'])


class DockerSourceTests(unittest.TestCase):
    """--monitor-docker VOLUME[:PATH]: a fixed, read-only container command built once from the operator's options."""

    def test_the_command_is_read_only_and_fixed(self):
        argv = toolkit_serve.docker_monitor_command('amiwind-docker-builds', name='amiwind-toolkit-monitor-8031')
        joined = ' '.join(argv)
        for part in ('--rm', '--network none', '--read-only', '--cap-drop ALL', '--pull never', '--user 65534:65534',
                     'type=volume,source=amiwind-docker-builds,target=/vol,readonly',
                     '/amiwind-monitor/monitor_read.py,readonly', 'builds=/vol/build', '--serve'):
            self.assertIn(part, joined)
        self.assertEqual(argv[-5:-3], ['-I', '/amiwind-monitor/monitor_read.py'])
        self.assertNotIn('sh', argv)                                   # no shell anywhere in the command
        self.assertIn('builds=/vol/ws8/build', toolkit_serve.docker_monitor_command('v:ws8/build'))
        self.assertIn('builds=/vol/ws8/build', toolkit_serve.docker_monitor_command('v:/ws8/build/'))

    def test_bad_options_are_refused(self):
        for spec in ('', 'a b', 'v;rm', 'v:../x', 'v:a/../../x', 'v:a b', 'v:$(id)', '-v', 'v:a,b'):
            with self.assertRaises(ValueError, msg=spec):
                toolkit_serve.docker_monitor_command(spec)
        for image in ('', 'a b', 'img;id', '-it'):
            with self.assertRaises(ValueError, msg=image):
                toolkit_serve.docker_monitor_command('v', image)
        with self.assertRaises(ValueError):
            toolkit_serve.docker_monitor_command('v', name='x y')

    def test_page_requests_reach_the_container_as_data_only(self):
        # the argv is fixed at start; a request is one JSON line on the reader's input, checked by the server first
        source = toolkit_serve.CommandBuilds(toolkit_serve.docker_monitor_command('v', docker='docker-never-run'))
        before = list(source.argv)
        H = toolkit_serve.Handler
        self.assertEqual(before, source.argv)
        for bad in ('$(id)', 'a;b', '../x', 'a b'):
            with self.assertRaises(monitor_read.Refused):
                monitor_read.check_name(bad, what='run')
        self.assertIsNone(source.proc)                                  # nothing was started by building it
        self.assertTrue(hasattr(H, 'monitor'))

    def test_bind_is_one_named_address(self):
        self.assertEqual(toolkit_serve.check_bind('localhost'), '127.0.0.1')
        self.assertEqual(toolkit_serve.check_bind('192.168.1.20'), '192.168.1.20')
        for bad in ('0.0' + '.0.0', '::', 'example.com', '224.0.0.1'):
            with self.assertRaises(ValueError, msg=bad):
                toolkit_serve.check_bind(bad)

    def test_server_options(self):
        with self.assertRaises(SystemExit):
            toolkit_serve.main(['--builds', '.', '--monitor-docker', 'v'])
        with self.assertRaises(SystemExit):
            toolkit_serve.main(['--monitor-docker', 'v:../etc'])


class PageTests(unittest.TestCase):
    def test_page_reads_only_and_carries_the_header(self):
        html = (ROOT / 'amiwind-toolkit' / 'monitor.html').read_text(encoding='utf-8')
        self.assertIn('<script src="header.js"></script>', html)
        self.assertIn("AmiWindToolkitHeader.mount('Build Monitor')", html)
        self.assertNotIn('method:', html)                       # every fetch is a plain GET
        self.assertIn('/monitor/runs.json', html)
        index = (ROOT / 'amiwind-toolkit' / 'index.html').read_text(encoding='utf-8')
        # the maintainer, 10 December 2026: the main page's "Monitor" button is named "Build Monitor"
        self.assertIn('<button role="tab" id="tab-monitor" aria-selected="false">Build Monitor</button>', index)

    def test_the_follow_choices_are_remembered_and_start_on(self):
        # the maintainer, 24 October 2026: on a load or a reload, "follow latest" and "follow the running stage" follow
        # the running build ("maybe you could cookie the user prefs"): both on when nothing is saved, the last choice
        # kept in this browser, and a running build found by follow latest wins over the page's ?run= link
        html = (ROOT / 'amiwind-toolkit' / 'monitor.html').read_text(encoding='utf-8')
        self.assertIn('<input type="checkbox" id="followlatest" checked autocomplete="off">', html)
        self.assertIn('<input type="checkbox" id="follow" checked autocomplete="off">', html)
        self.assertIn("const FOLLOW_KEY = 'amiwind-monitor-follow-1';", html)
        # follow latest starts on at every load (a saved "latest" is ignored; this visit only via sessionStorage)
        self.assertIn('let stage = true, latest = true;', html)
        self.assertNotIn("localStorage.setItem(FOLLOW_KEY, JSON.stringify({latest", html)
        self.assertIn("$('followlatest').checked = saved.latest; $('follow').checked = saved.stage;", html)
        # every way a choice changes is saved (the fifth: a run opened from Recent builds, TOOLKIT-RESULTS-NO-OPEN-55)
        self.assertEqual(html.count('saveFollowPrefs();'), 5)
        self.assertIn('if (S.run) return;', html)

    def test_timeline_boxes_are_on_by_default_in_the_timeline_controls(self):
        html = (ROOT / 'amiwind-toolkit' / 'monitor.html').read_text(encoding='utf-8')
        self.assertIn('<input type="checkbox" id="showcores" checked autocomplete="off">', html)
        self.assertIn('<input type="checkbox" id="showram" checked autocomplete="off">', html)
        self.assertIn('Cores used</label>', html)
        self.assertIn('RAM usage</label>', html)
        bar = html.split('<div id="tlbar">')[1].split('</div>')[0]           # both boxes sit in the Timeline controls
        self.assertIn('id="showcores"', bar)
        self.assertIn('id="showram"', bar)
        # TOOLKIT-DISK-IO-MONITOR-76: a box per I/O strip beside them, on by default
        for box, label in (('showdiskr', 'Disk read'), ('showdiskw', 'Disk write'), ('showfiler', 'File read'),
                           ('showfilew', 'File write')):
            self.assertIn('<input type="checkbox" id="%s" checked autocomplete="off">' % box, bar)
            self.assertIn('%s</label>' % label, bar)

    @unittest.skipUnless(shutil.which('node'), 'Node.js unavailable')
    def test_page_renders_a_sample_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            builds = Path(tmp) / 'build'
            sample_run(builds)
            r = monitor_read.Reader(builds)
            answers = {'/monitor/config.json': {'ok': True, 'builds': True, 'results': True, 'console': False},
                       '/monitor/results.json': {'ok': True, 'results': toolkit_serve.recent_results(builds)},
                       '/monitor/runs.json': r.answer({'op': 'runs'}),
                       '/monitor/run/%s/progress.json' % RUN: r.answer({'op': 'progress', 'run': RUN}),
                       '/monitor/run/%s/files.json' % RUN: r.answer({'op': 'files', 'run': RUN}),
                       '/monitor/run/%s/state.json' % RUN: r.answer({'op': 'state', 'run': RUN}),
                       '/monitor/run/%s/log/32-chim.log' % RUN: r.answer({'op': 'log', 'run': RUN, 'name': '32-chim.log',
                                                                          'offset': -1, 'max': 65536})}
            fixture = Path(tmp) / 'answers.json'
            fixture.write_text(json.dumps(answers), encoding='utf-8')
            out = subprocess.run([shutil.which('node'), str(ROOT / 'tests' / 'test_toolkit_monitor.js'),
                                  str(ROOT / 'amiwind-toolkit' / 'monitor.html'), str(fixture)],
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            page = json.loads(out.stdout)
        self.assertEqual(page['status'], 'running')
        self.assertIn('2 passed, 1 running, 1 pending, 0 failed of 4', page['facts'])
        self.assertIn('critical path', page['facts'])
        self.assertEqual(page['stages'], 4)
        self.assertEqual(page['log'], '32-chim.log')                          # follows the running stage
        self.assertIn('frames/x+1999/y+00', page['text'])
        self.assertEqual(page['text'].count('frames/x+1999/y+00'), 1)          # read once, not appended twice
        self.assertTrue(page['text'].rstrip().endswith('1999 steps'))
        # the live stage timeline: bsp and npcs ran side by side (two rows), chim running to now
        self.assertIn('Live, from build-state.json: 4 stages on 2 rows', page['timeline'])
        self.assertIn('<line', page['chart'])
        # red stretches: only runs under 2.5 cores held for 30 s or more
        self.assertEqual([(r['start'], r['end']) for r in page['red']], [(0, 40), (90, 130)])
        self.assertTrue(page['redLine'])
        self.assertEqual((page['sel']['start'], page['sel']['end']), (0, 60))
        self.assertIn('Red stretch 1 of 1', page['detail'])
        self.assertIn('chim', page['detail'])
        self.assertTrue(page['highlight'])
        self.assertTrue(page['full1'])
        self.assertIn('maximized', page['fullClass'])
        self.assertFalse(page['full2'])
        self.assertNotIn('maximized', page['fullClassAfter'])
        self.assertIn('RED STRETCH', page['hover'])
        self.assertIn('red: under 2.5', page['hover'])
        # the overall bar: the build's percentage, the expected finish and the time left; the passed share without a percentage
        self.assertEqual((page['overall']['hidden'], page['overall']['width'], page['overall']['now']), (False, '19%', '19'))
        self.assertIn('19 % done · expected finish ', page['overall']['text'])
        self.assertIn(' left', page['overall']['text'])
        self.assertEqual((page['overallDone']['width'], page['overallDone']['cls']), ('75%', 'passed'))
        self.assertEqual(page['overallDone']['text'], '75 % done · passed')
        self.assertTrue(page['overallNone'])
        # a failed run: the failed stage and its error line under the progress line, the link to its FAILURE.md
        # (BUILD-FAILURE-NO-DETAILS-66); hidden for a running or passed run
        self.assertTrue(page['failureRunning'])
        self.assertFalse(page['failure']['hidden'])
        self.assertEqual(page['failure']['what'], 'Failed: chim (stage 27, exit 1): ValueError: x is not in the subpath of /owned')
        self.assertEqual(page['failure']['href'], '/monitor/run/%s/FAILURE.md' % RUN)
        self.assertEqual(page['failureBare'], 'Failed: rooms')
        self.assertTrue(page['failurePassed'])
        # a finished run says when it ran; "failed" counts the failed stages of its own stage list
        self.assertIn('Started at', page['finished'])
        self.assertIn('Ended at', page['finished'])
        self.assertIn('1 failed, 1 stopped of 3', page['finished'])
        # no build running: the machine leads; a running build stays first
        self.assertEqual(page['idleLayout']['now'], 'Running now: 1 gate, 2 jobs, 2.2 of 24 cores')
        self.assertEqual(page['idleLayout']['order'], '-1')
        self.assertTrue(page['idleLayout']['title'].startswith('Last build: failed, ended at '))
        self.assertEqual(page['busyLayout']['order'], '')
        self.assertEqual(page['busyLayout']['title'], 'Progress')
        self.assertEqual(page['busyLayout']['now'], 'Running now: 1 gate, 2 jobs, 2.2 of 24 cores')
        # the stall banner is on by default and names the run, the state and the reason
        self.assertFalse(page['banner']['hidden'])
        self.assertIn('r1: stalled - chim: no progress', page['banner']['text'])
        self.assertNotIn('r2', page['banner']['text'])
        self.assertTrue(page['bannerOff'])
        # "follow latest" starts on at every load, whatever an earlier visit saved
        self.assertTrue(page['followLatestAtLoad'])
        # a build whose stages passed and whose perf guard failed is its own amber state, sections on hover
        self.assertEqual((page['perfCell']['text'], page['perfCell']['cls']), ('passed, perf guard failed', 'perfonly'))
        self.assertIn('fog 12 % | draw 9 %', page['perfCell']['title'])
        self.assertEqual((page['failedCell']['text'], page['failedCell']['cls']), ('failed', 'failed'))
        # the machine view lists every job with its cores and hides when the server has none
        self.assertFalse(page['machine']['hidden'])
        self.assertEqual(page['machine']['rows'], 3)                            # header + two jobs
        self.assertIn('2 jobs using 4.5 cores of 24 on the machine (19 %).', page['machine']['note'])    # the jobs' share
        self.assertTrue(page['machineOff'])
        # the machine's own CPU percent and the optional sensor log, each worded for what it measures (TOOLKIT-MACHINE-CPU-TOTAL-77)
        notes = page['cpuNotes']
        self.assertEqual(notes['old'], '1 job using 11.1 cores of 24 on the machine (46 %).')
        self.assertEqual(notes['measuring'], notes['old'] + ' The machine: measuring CPU.')
        self.assertEqual(notes['vm'], notes['old'] + " The machine: 52 % CPU (every process the server's system sees).")
        self.assertEqual(notes['fresh'], notes['vm'] + ' The computer: 61 % CPU (Total CPU Usage from the sensor log, 3 s ago).')
        self.assertIn('no current reading, the last one (61 % CPU) is', notes['stale'])
        self.assertNotIn('The computer: 61', notes['stale'])                 # a stale row is never shown as current
        self.assertEqual(notes['missing'], notes['old'] + ' The computer (sensor log): sensor log not readable.')
        # the timeline's Cores used and RAM usage boxes show or hide their lines
        self.assertEqual(page['linesBoth'], {'cores': True, 'ram': True})
        self.assertEqual(page['linesNoCores'], {'cores': False, 'ram': True})
        self.assertEqual(page['linesNoRam'], {'cores': True, 'ram': False})
        self.assertEqual(page['linesNone'], {'cores': False, 'ram': False})
        # TOOLKIT-DISK-IO-MONITOR-76: the live run's rates under the Disk line, gathered per poll for its strips
        self.assertEqual(page['ioLine'], 'Read/write now: disk read 4.0 MB/s, write 512.0 KB/s · file read 90.0 MB/s, write 1.0 KB/s')
        self.assertEqual(page['liveIo']['file_read_bps'], [[3459.2, 90000000]])
        self.assertIn('File read: waiting for samples', page['chart'])         # one poll so far: no line yet
        # one strip per measure stacked on the same time axis in a fixed order, each with its own scale and label
        strips = page['strips']
        self.assertEqual(strips['order'], ['cores', 'memory', 'disk_read_bps', 'disk_write_bps', 'file_read_bps', 'file_write_bps'])
        self.assertEqual(strips['strokes'], dict.fromkeys(strips['strokes'], True))
        bands = strips['bands']
        for above, below in zip(bands, bands[1:]):
            self.assertLessEqual(above['y'] + above['h'], below['y'])          # stacked, never drawn over each other
        self.assertEqual(strips['marked'], 0)
        self.assertEqual(len(strips['labels']), 4, strips['labels'])
        self.assertEqual(strips['width'], 898)
        # a stage's reads and writes on a click: its own totals and mean rates, its peak, the whole build while it ran
        detail = page['stageDetail']
        self.assertEqual(detail, page['stageDetailText'])
        self.assertIn('Stage chim · passed · 0 s to 3 min 20 s (3 min 20 s) · 5 cores mean', detail)
        self.assertIn("Its own processes (the stage's own counters):", detail)
        self.assertIn('File read 900.0 MB (4.5 MB/s mean) · File write 8.0 MB (40.0 KB/s mean)', detail)
        self.assertIn('Storage read 5.0 MB (25.0 KB/s mean) · Storage write 7.0 MB (35.0 KB/s mean)', detail)
        self.assertIn('Highest in one sample: file read 90.0 MB/s at 1 min 40 s', detail)
        self.assertIn('The whole build while it ran (1 other stage ran at the same time):', detail)
        self.assertIn('Disk read 800.0 MB (4.0 MB/s mean) · Disk write 100.0 MB (500.0 KB/s mean) · '
                      'File read 10.0 GB (50.0 MB/s mean) · File write 200.0 KB (1.0 KB/s mean)', detail)
        self.assertNotIn('Its own processes', page['stageDetailOther'])         # no counters of its own in this sample
        self.assertIn('Disk read 400.0 MB (4.0 MB/s mean)', page['stageDetailOther'])
        self.assertIn('RAM 3 GiB · disk read 4.0 MB/s · disk write 1.0 MB/s · file read 10.0 MB/s · file write 1.0 KB/s',
                      page['ioHover'])
        # each box shows or hides its own strip only
        self.assertEqual(page['noFileRead'], dict(strips['strokes'], file_read_bps=False))
        # an old profile without I/O: Cores and Memory as before, each I/O strip marked as not recorded
        old = page['oldProfile']
        self.assertEqual(old['strokes'], {'cores': True, 'memory': True, 'disk_read_bps': False, 'disk_write_bps': False,
                                          'file_read_bps': False, 'file_write_bps': False})
        self.assertEqual(old['marked'], 4)
        self.assertIn('Reads and writes: not recorded in this build.', old['detail'])
        self.assertEqual(page['phoneWidth'], 338)                             # fits a phone's panel, no fixed minimum of 600
        # the machine view: read and write per container (file, then disk); a row opens that container's own strips
        mio = page['machineIo']
        self.assertIn('one reading per job every 15 s, 63 ms each (12 so far)', mio['note'])
        self.assertNotIn('reading per job', page['machine']['note'])       # without --machine-io: no such note
        self.assertEqual(mio['head'], ['job', 'kind', 'cores', 'memory', 'read', 'write', 'activity'])
        self.assertEqual(mio['row'][4:], ['4.0 MB/s · disk 0 B/s', '0 B/s · disk 10.0 KB/s', 'not read yet'])
        self.assertEqual(mio['unread'][4:], ['-', '-', 'not read yet'])
        self.assertEqual(mio['pick'], 'pick')
        for colour in ('#8bd5ff', '#ffb454', '#5fd08a', '#b48cff'):
            self.assertIn('stroke="%s"' % colour, page['machineJob'])
        self.assertIn('Memory (scale 1.5 GiB)', page['machineJob'])
        self.assertTrue(page['machineJobHead'].startswith('aw-kitcheck (job): the last 30 s, one reading every 15 s'))
        # what each job does (CONTAINER-DESCRIPTION-IN-TOOLKIT-77): one cut-off line under the name, its tickets as Dev
        # Tracker links first (or why it has none) and then the description, the line on hover, every row clickable;
        # "no description" in plain sight when nothing says
        self.assertEqual(page['whatHead'], ['job', 'kind', 'cores', 'memory', 'read', 'write', 'activity'])
        rows = {r['name']: r for r in page['whatRows']}
        self.assertEqual([r['name'] for r in page['whatRows']], ['aw-wk-job1', 'aw-wk-job2', 'amiwind-gate-suite-77',
                                                                 'aw-gallery-posters', 'aw-wk-machinecpu77',
                                                                 'aw-wk-staleclose77', 'aw-odd', 'aw-old'])
        self.assertEqual({n: r['line'] for n, r in rows.items()}, {
            'aw-wk-job1': 'A-TODO-77, A-BUG-77, NOT-KNOWN-77 (not in the Dev Tracker) · Shows what each container does',
            'aw-wk-job2': 'no ticket: a scratch probe · The line on its label',
            'amiwind-gate-suite-77': 'POSTER-SKIP-77 · Gate 77: its suite part.',
            'aw-gallery-posters': 'TOOLKIT-PROGRESS-GALLERY-73 · Makes the preview pictures',
            'aw-wk-machinecpu77': "MACHINE-CPU-77 · Shows the whole computer's CPU",
            'aw-wk-staleclose77': 'no ticket: none was recorded when it started · Closes the stale tracker entries',
            'aw-odd': 'no ticket: nothing names one · no description',
            'aw-old': 'no ticket: this server does not say · no description'})
        self.assertEqual(rows['aw-wk-job1']['lineLinks'], [
            {'text': 'A-TODO-77', 'href': 'tracker.html#entry=todo/A-TODO-77', 'target': '_blank', 'rel': 'noopener'},
            {'text': 'A-BUG-77', 'href': 'tracker.html#entry=bug/A-BUG-77', 'target': '_blank', 'rel': 'noopener'}])
        self.assertEqual(rows['amiwind-gate-suite-77']['lineLinks'][0]['href'], 'tracker.html#entry=todo/POSTER-SKIP-77')
        self.assertEqual(rows['aw-wk-job1']['title'],
                         'A-TODO-77, A-BUG-77, NOT-KNOWN-77 · Shows what each container does')
        self.assertTrue(rows['aw-wk-job1']['nameTitle'].startswith('Shows what each container does · aw-wk-job1 · 12 % of one core'))
        self.assertEqual({r['cells'] for r in rows.values()}, {7})            # job, kind, cores, memory, read, write, activity
        # the activity: active, watching (no verdict before the limit), idle in red with the Dev Tracker's triangle
        self.assertEqual({n: (r['act'], r['actCls'], r['cls']) for n, r in rows.items()}, {
            'aw-wk-job1': ('active now', 'act', 'pick'),
            'aw-wk-job2': ('not read yet', 'act', 'pick'),
            'amiwind-gate-suite-77': ('watching 10 min', 'act', 'pick'),
            'aw-gallery-posters': ('watching 10 min', 'act', 'pick'),
            'aw-wk-machinecpu77': ('idle 42 min', 'act red', 'pick idle'),
            'aw-wk-staleclose77': ('idle 31 min', 'act red', 'pick idle'),
            'aw-odd': ('not read yet', 'act', 'pick'),
            'aw-old': ('not read yet', 'act', 'pick')})
        self.assertEqual([n for n, r in rows.items() if r['triangle']], ['aw-wk-machinecpu77', 'aw-wk-staleclose77'])
        tri = rows['aw-wk-machinecpu77']['triangle']
        self.assertRegex(tri['title'], r'^Inactive: no CPU or disk activity for 42 min \(limit 30 min\); '
                                       r'last activity \d\d:\d\d [+-]\d{4}, file read 2\.0 KB/s$')
        self.assertEqual(rows['aw-wk-staleclose77']['triangle']['title'], 'Inactive: no CPU or disk activity for 31 min '
                         '(limit 30 min); none seen since this server began watching it')
        tracker = (ROOT / 'amiwind-toolkit' / 'tracker.html').read_text(encoding='utf-8')
        for path in ('<path class="tri" d="M8 1.2L15.4 14.6H0.6Z"/>', '<path class="mark" d="M8 5.8V9.6M8 11.9V12.1"/>'):
            self.assertIn(path, tri['svg'])                                   # the Dev Tracker's own glyph, not a new one
            self.assertIn(path, tracker)
        self.assertEqual(rows['aw-wk-machinecpu77']['actTitle'], tri['title'])
        self.assertIn('the Toolkit setting machine_idle_minutes', rows['amiwind-gate-suite-77']['actTitle'])
        self.assertTrue(page['whatBoxAtStart'])                               # no row picked: no box
        # the facts at the top of the panel a row click opens, above its strips
        box = page['whatBox']
        job1 = box['aw-wk-job1']
        self.assertEqual((job1['hidden'], job1['picked']), (False, 1))
        f = job1['facts']
        self.assertEqual(list(f), ['what it is', 'tickets', 'started at', 'elapsed', 'started by', 'activity', 'branch',
                                   'image', 'job', 'brief', 'described from'])
        self.assertEqual(f['what it is'], 'Shows what each container does')
        self.assertEqual(f['tickets'], 'A-TODO-77, A-BUG-77, NOT-KNOWN-77 (not in the Dev Tracker)')
        self.assertEqual(f['started at'], '2026-12-26 00:49 +0200 / 2026-12-25 22:49 UTC (from its job record)')
        self.assertEqual(f['elapsed'], '1 h 1 min')
        self.assertEqual(f['started by'], 'the coordinator')
        self.assertRegex(f['activity'], r'^active now · last activity .+: CPU 0\.40 cores \(limit 30 min, the default\)$')
        self.assertEqual(f['branch'], 'v0.0.77-job1 from base 9d28cf695')
        self.assertEqual((f['image'], f['job'], f['brief'], f['described from']),
                         ('amiwind-gate-node:002-upd', 'job job1 · purpose worker-sandbox', 'briefs/job1.md', 'its job record'))
        self.assertEqual([x['href'] for x in job1['links']], ['tracker.html#entry=todo/A-TODO-77', 'tracker.html#entry=bug/A-BUG-77'])
        f = box['aw-wk-job2']['facts']
        self.assertEqual((f['tickets'], f['started at'], f['elapsed'], f['started by'], f['activity'], f['image']),
                         ('no ticket: a scratch probe', 'not known', 'not known', 'not recorded at its start', 'not read yet',
                          'not known'))
        self.assertNotIn('branch', f)
        f = box['amiwind-gate-suite-77']['facts']
        self.assertEqual(f['gate'], 'gate 77, its suite part, commit 96d01a1738 of branch v0.0.77-x (worktree x), '
                                    'claimed 2026-12-26 01:29:17 +0200')
        self.assertEqual((f['tickets'], f['started by']), ('POSTER-SKIP-77', 'gate run 77 of branch v0.0.77-x'))
        self.assertIn("(from the container's creation time)", f['started at'])
        self.assertTrue(f['elapsed'].startswith('1 min'))
        self.assertTrue(f['activity'].startswith('watching 10 min · no activity seen in the 10 min this server has watched it'))
        f = box['aw-gallery-posters']['facts']
        self.assertEqual((f['tickets'], f['started by'], f['job'], f['described from']),
                         ('TOOLKIT-PROGRESS-GALLERY-73', 'the service gallery_posters of the services list',
                          'job gallery73 · purpose gallery-posters · service gallery_posters', 'the services list'))
        self.assertIn('limit 24 h 0 min, its services entry', f['activity'])
        idle = box['aw-wk-machinecpu77']
        self.assertEqual(idle['boxCls'], 'idle')
        self.assertRegex(idle['facts']['activity'], r'^idle 42 min · last activity .+: file read 2\.0 KB/s \(limit 30 min, the default\)$')
        f = box['aw-odd']['facts']
        self.assertEqual((f['what it is'], f['tickets']), ('no description', 'no ticket: nothing names one'))
        self.assertTrue(f['described from'].startswith('nothing: no job record, label, services entry'))
        f = box['aw-old']['facts']
        self.assertEqual((f['what it is'], f['described from']), ('no description', 'This server does not describe its jobs.'))
        self.assertTrue(page['whatBoxClosed'])                                # the same row again closes it
        # without --machine-io: no activity column, the facts say so, no readings asked for
        self.assertEqual(page['noIo']['head'], ['job', 'kind', 'cores', 'memory'])
        self.assertEqual(page['noIo']['facts']['activity'], 'not read (the server reads it with --machine-io)')
        self.assertEqual(page['noIo']['fetched'], 0)
        self.assertEqual(page['runValue'], RUN)                                # the selection is kept
        self.assertTrue(any(t.startswith('\u25cf new') and 'vivec-stage-a' in t for t in page['runOptions']))
        self.assertFalse(any(t.startswith('\u25cf new') and RUN in t for t in page['runOptions']))


if __name__ == '__main__':
    unittest.main()
