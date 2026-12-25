# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit header's NOW RUNNING panel and activity dots (TOOLKIT-HEADER-NOW-RUNNING-76): the document of
tools/toolkit_now.py from made-up sources (nothing running; one build; a build, a gate and a live session at once; a source
that is missing or fails), the step-time ledger read on from where it stopped, the --now-extra lines and their checks, the
cache, GET /api/now of tools/toolkit_serve.py with the notes count only for a browser that may read the notes, and the
panel, dots and narrow fold of amiwind-toolkit/header.js from those same documents (tests/test_toolkit_now.js)."""
import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import toolkit_now as tn  # noqa: E402
import toolkit_serve  # noqa: E402

NOW = 1_800_000_000.0
ZONE = timezone(timedelta(hours=2))
RUN = '2026_12_24_v9.9.9-dev3_full-v9.9.9-dev3-try2_abc1234'
OLD = '2026_12_23_v9.9.9-dev2_full-v9.9.9-dev2_1234abc'


def iso(epoch):
    return datetime.fromtimestamp(epoch, ZONE).isoformat(timespec='seconds')


def progress(now=NOW, status='running'):
    return {'schema': 1, 'run': RUN, 'status': status, 'started_at': iso(now - 3900), 'updated_epoch': now - 20,
            'elapsed_seconds': 3880, 'percent': 41.2, 'eta_seconds': 1520, 'eta_at': iso(now + 1500),
            'counts': {'passed': 2, 'running': 1, 'pending': 1, 'failed': 0, 'total': 4},
            'stages': [{'name': 'engine', 'status': 'passed'}, {'name': 'actors', 'status': 'reused'},
                       {'name': 'world', 'status': 'running', 'counter': {'done': 340, 'total': 1200, 'unit': 'cells'}},
                       {'name': 'image', 'status': 'pending'}]}


class FakeBuilds:
    """The Monitor's build source (tools/monitor_read.py answers), made up: one running run and two that are not."""
    def __init__(self, runs=None, docs=None, fail=False):
        self.runs = runs if runs is not None else [
            {'run': RUN, 'progress': True, 'live': {'status': 'running', 'written_epoch': NOW - 20}},
            {'run': OLD, 'progress': True, 'live': {'status': 'passed', 'written_epoch': NOW - 9000}},
            {'run': '2026_12_01_v9.9.8_full_abcdef1', 'progress': True}]
        self.docs = docs if docs is not None else {RUN: progress()}
        self.fail, self.asked = fail, []

    def ask(self, request):
        self.asked.append((request.get('op'), request.get('run')))
        if self.fail:
            return {'ok': False, 'error': 'no build volume'}
        if request.get('op') == 'runs':
            return {'ok': True, 'runs': self.runs}
        doc = self.docs.get(request.get('run'))
        return {'ok': True, 'run': request['run'], 'progress': doc} if doc else {'ok': False, 'error': 'no progress'}


class Done:
    def __init__(self, stdout, returncode=0):
        self.stdout, self.returncode = stdout, returncode


def docker_ps(lines, returncode=0):
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        return Done('\n'.join(lines) + '\n', returncode)
    run.calls = calls
    return run


def created(epoch):
    return datetime.fromtimestamp(epoch, ZONE).strftime('%Y-%m-%d %H:%M:%S %z') + ' EET'


def live_listing(writing=2, stalled=1, ended=1):
    rows = [{'id': 'run-%d' % i, 'state': 'running', 'shown': 'running', 'macro': 'gym/doors-%d' % i, 'age_s': 2.0,
             'step': {'n': i + 1, 'of': 9, 'text': 'open the door'}, 'started': NOW - 300} for i in range(writing)]
    rows += [{'id': 'quiet-%d' % i, 'state': 'running', 'shown': 'stalled', 'macro': 'gym/still', 'age_s': 400.0}
             for i in range(stalled)]
    rows += [{'id': 'done-%d' % i, 'state': 'passed', 'shown': 'passed', 'macro': 'gym/done'} for i in range(ended)]
    return {'ok': True, 'counts': {}, 'sessions': rows}


def ledger_lines(now=NOW):
    out = [{'v': 1, 'ev': 'step', 'id': 'h%d' % i, 'kind': 'srcmirror.update', 'name': 'srcmirror.update',
            'start': now - 90000 + i, 'end': now - 89000, 'dur_s': d} for i, d in enumerate((60, 70, 80))]
    out += [{'v': 1, 'ev': 'start', 'id': 'g1', 'kind': 'gate', 'name': 'gate-4242', 'start': now - 400},
            {'v': 1, 'ev': 'start', 'id': 'g1s', 'kind': 'gate.suite', 'name': 'gate-4242', 'parent': 'g1', 'start': now - 130},
            {'v': 1, 'ev': 'start', 'id': 'm1', 'kind': 'srcmirror.update', 'name': 'srcmirror.update', 'start': now - 40},
            # an open step far past its kind's usual time (80 s, so its limit is 900 s): its end line never came
            {'v': 1, 'ev': 'start', 'id': 'm0', 'kind': 'srcmirror.update', 'name': 'srcmirror.update', 'start': now - 2000},
            # an open gate of long ago: past every limit
            {'v': 1, 'ev': 'start', 'id': 'g0', 'kind': 'gate', 'name': 'gate-4000', 'start': now - 50000},
            # a step that started and ended
            {'v': 1, 'ev': 'start', 'id': 'c1', 'kind': 'check', 'name': 'a check', 'start': now - 100},
            {'v': 1, 'ev': 'end', 'id': 'c1', 'end': now - 50, 'dur_s': 50, 'exit': 0}]
    return out


def write_lines(path, docs, mode='w'):
    with open(path, mode, encoding='utf-8', newline='\n') as f:
        for d in docs:
            f.write(json.dumps(d) + '\n')


class Clock:
    def __init__(self, now=NOW):
        self.now = now

    def __call__(self):
        return self.now


def board(**kw):
    kw.setdefault('clock', Clock())
    return tn.NowBoard(**kw)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, True)


def samples(tmp):
    """The four documents the panel is tested with (tests/test_toolkit_now.js reads them): nothing running, one build,
    a build with a gate and live sessions at once, and the sources missing or failing."""
    ledger = Path(tmp) / 'steps.jsonl'
    write_lines(ledger, ledger_lines())
    docker = docker_ps(['amiwind-gate-suite-4242|' + created(NOW - 130), 'amiwind-gate-stage-4242-engine|' + created(NOW - 300),
                        'aw-wk-someone|' + created(NOW - 50)])
    return {
        'idle': board().doc(),
        'build': board(builds=FakeBuilds()).doc(),
        'busy': board(builds=FakeBuilds(), docker='docker', run=docker, steps=ledger, live=live_listing,
                      playtest=lambda: None).doc(),
        'missing': board(builds=FakeBuilds(fail=True), live=lambda: None, steps=Path(tmp) / 'no-ledger.jsonl',
                         extra=Path(tmp) / 'no-extra.jsonl', playtest=lambda: {'ok': False}).doc()}


class RunNameTests(unittest.TestCase):
    def test_version_kind_and_try_from_the_run_name(self):
        self.assertEqual(tn.run_label(RUN), {'version': 'v9.9.9-dev3', 'kind': 'full', 'try': 2})
        self.assertEqual(tn.run_label('2026_12_23_v0.0.76-dev3_gate-18233-publish_31a9c924a3'),
                         {'version': 'v0.0.76-dev3', 'kind': 'gate-18233-publish', 'try': None})
        self.assertEqual(tn.run_label('2026_12_20_v0.0.75_full_abcdef1')['kind'], 'full')
        self.assertEqual(tn.run_label('not-a-run'), {})


class DocumentTests(Case):
    def test_nothing_running_gives_empty_parts_and_no_errors(self):
        doc = board().doc()
        self.assertTrue(doc['ok'])
        self.assertEqual(doc['format'], tn.FORMAT)
        self.assertEqual((doc['builds'], doc['gates'], doc['steps'], doc['extra'], doc['errors']), ([], [], [], [], {}))
        self.assertEqual(doc['live'], {'there': False, 'writing': 0, 'stalled': 0, 'sessions': []})
        self.assertFalse(doc['playtest']['running'])
        self.assertEqual(set(doc['sources'].values()), {False})
        json.dumps(doc)                                     # the server sends it as it is

    def test_one_build_with_its_version_stage_units_start_elapsed_and_time_left(self):
        src = FakeBuilds()
        doc = board(builds=src).doc()
        self.assertEqual(len(doc['builds']), 1, doc['builds'])
        b = doc['builds'][0]
        self.assertEqual((b['run'], b['version'], b['kind'], b['try'], b['status']), (RUN, 'v9.9.9-dev3', 'full', 2, 'running'))
        self.assertEqual((b['stages_done'], b['stages_total']), (2, 4))   # passed and reused count as done
        self.assertEqual(b['stage'], {'name': 'world', 'n': 3, 'units': {'done': 340, 'total': 1200, 'unit': 'cells'}})
        self.assertEqual(b['running_stages'], ['world'])
        self.assertEqual(b['percent'], 41.2)
        self.assertEqual(b['started_at'], iso(NOW - 3900))
        self.assertEqual(b['elapsed_s'], 3900.0)
        self.assertEqual(b['left_s'], 1500.0)                 # the estimate less the time since the progress was written
        self.assertEqual(b['quiet_s'], 20.0)
        self.assertEqual(b['link'], 'monitor.html?run=' + RUN)
        # the finished run and the one without live numbers are not asked for their progress
        self.assertEqual([r for op, r in src.asked if op == 'progress'], [RUN])

    def test_a_progress_file_that_says_the_build_ended_drops_it(self):
        doc = board(builds=FakeBuilds(docs={RUN: progress(status='passed')})).doc()
        self.assertEqual(doc['builds'], [])

    def test_a_build_without_progress_yet_is_shown_as_starting_with_the_estimates_time_left(self):
        runs = [{'run': RUN, 'progress': False, 'starting': True}]

        class Estimates:
            def doc(self):
                return {'ok': True, 'builds': [{'run': RUN, 'state': 'running', 'elapsed_s': 60.0,
                                                'left': {'low_s': 600.0, 'mid_s': 900.0, 'high_s': 1500.0}},
                                               {'run': OLD, 'state': 'ended', 'left': None}]}
        doc = board(builds=FakeBuilds(runs=runs, docs={}), estimates=Estimates()).doc()
        self.assertEqual(len(doc['builds']), 1)
        b = doc['builds'][0]
        self.assertEqual((b['status'], b['elapsed_s'], b['estimate_left']['mid_s']), ('starting', 60.0, 900.0))
        # console logs and their estimates alone (no build source): the running one is still a line
        alone = board(estimates=Estimates()).doc()
        self.assertEqual([b['run'] for b in alone['builds']], [RUN])

    def test_a_build_a_gate_and_live_sessions_at_once(self):
        doc = samples(self.tmp)['busy']
        self.assertEqual(doc['errors'], {})
        self.assertEqual([b['version'] for b in doc['builds']], ['v9.9.9-dev3'])
        self.assertEqual(len(doc['gates']), 1, doc['gates'])
        g = doc['gates'][0]
        self.assertEqual((g['gate'], g['phase'], g['parts']), (4242, 'suite', ['stage engine', 'suite']))
        self.assertEqual((g['elapsed_s'], g['since'], g['phase_elapsed_s']), (400.0, 'step', 130.0))
        self.assertEqual([(s['kind'], s['elapsed_s'], s['p90_s']) for s in doc['steps']], [('srcmirror.update', 40.0, 80)])
        live = doc['live']
        self.assertEqual((live['there'], live['writing'], live['stalled']), (True, 2, 1))
        self.assertEqual([s['macro'] for s in live['sessions']], ['gym/doors-0', 'gym/doors-1'])
        self.assertEqual(live['sessions'][1]['step'], {'n': 2, 'of': 9, 'text': 'open the door'})
        self.assertEqual(doc['playtest'], {'there': False, 'running': False, 'run': None})   # no playtest folder now

    def test_gates_from_their_containers_alone(self):
        run = docker_ps(['amiwind-gate-pre-77|' + created(NOW - 50), 'amiwind-gate-suite-76|' + created(NOW - 600),
                         'amiwind-gate-stage-76-image|' + created(NOW - 900), 'amiwind-gate-notagate|' + created(NOW),
                         'aw-pregate-x|' + created(NOW)])
        doc = board(docker='docker', run=run).doc()
        self.assertEqual([(g['gate'], g['phase'], g['since']) for g in doc['gates']], [(77, 'pre', 'containers'), (76, 'suite', 'containers')])
        self.assertEqual(doc['gates'][1]['elapsed_s'], 900.0)          # since its oldest container
        self.assertEqual(doc['gates'][1]['phase_elapsed_s'], 600.0)    # its newest container's part
        self.assertEqual(doc['gates'][1]['parts'], ['stage image', 'suite'])   # a stage container names its stage
        self.assertEqual(run.calls[0][:2], ['docker', 'ps'])            # it lists, nothing else
        self.assertNotIn('rm', run.calls[0])

    def test_a_missing_or_failing_source_is_an_empty_part_never_a_failed_answer(self):
        doc = samples(self.tmp)['missing']
        self.assertTrue(doc['ok'])
        self.assertEqual((doc['builds'], doc['gates'], doc['steps'], doc['extra']), ([], [], [], []))
        self.assertIn('builds', doc['errors'])                        # a source that answers with a failure says why
        self.assertIn('no build volume', doc['errors']['builds'])
        self.assertIn('playtest', doc['errors'])
        self.assertNotIn('steps', doc['errors'])                      # a ledger not written yet is no failure
        self.assertNotIn('extra', doc['errors'])
        self.assertFalse(doc['live']['there'])                        # no live folder now
        self.assertEqual(doc['extra_file'], {'there': False, 'age_s': None, 'left_out': 0, 'stale': False})

        def broken():
            raise OSError('the folder went away')
        doc = board(live=broken, docker='docker', run=docker_ps([], returncode=1)).doc()
        self.assertEqual(set(doc['errors']), {'live', 'gates'})
        self.assertEqual(doc['live']['writing'], 0)

    def test_the_document_is_made_at_most_once_per_ttl(self):
        clock, src = Clock(), FakeBuilds()
        b = tn.NowBoard(builds=src, clock=clock, ttl=4.0)
        first = b.doc()
        clock.now += 3.9
        self.assertIs(b.doc(), first)
        self.assertEqual(sum(1 for op, _ in src.asked if op == 'runs'), 1)
        clock.now += 0.2
        self.assertIsNot(b.doc(), first)
        self.assertEqual(sum(1 for op, _ in src.asked if op == 'runs'), 2)

    def test_notes_awaiting_counts_entries_and_filed_issues_and_is_counted_again_only_on_change(self):
        class Store:
            key, calls = ('a',), 0

            def files_key(self):
                return self.key

            def index(self):
                Store.calls += 1
                return {'BUG-1': {'awaiting': 2}, 'TODO-2': {'awaiting': 0}, 'BUG-3': {}}

            def filed_summary(self):
                return {'count': 4, 'awaiting': 1, 'last': None}
        store, b = Store(), board()
        self.assertEqual(b.notes(store), 3)
        self.assertEqual(b.notes(store), 3)
        self.assertEqual(Store.calls, 1)
        store.key = ('b',)
        b.notes(store)
        self.assertEqual(Store.calls, 2)


class LedgerTests(Case):
    def test_open_steps_are_read_on_from_where_the_last_read_stopped(self):
        path = self.tmp / 'steps.jsonl'
        write_lines(path, ledger_lines())
        steps = tn.OpenSteps(path)
        self.assertEqual([s['id'] for s in steps.now_open(NOW)], ['g1', 'g1s', 'm1'])
        first = steps.offset
        # the suite ends; a new step starts, its line written in two pieces
        write_lines(path, [{'v': 1, 'ev': 'end', 'id': 'g1s', 'end': NOW, 'dur_s': 130}], 'a')
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.write('{"v": 1, "ev": "start", "id": "n1", "kind": "pregate", "name": "pre')
        self.assertEqual([s['id'] for s in steps.now_open(NOW + 1)], ['g1', 'm1'])
        self.assertGreater(steps.offset, first)
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.write('gate", "start": %r}\n' % (NOW + 1))
        self.assertEqual([s['id'] for s in steps.now_open(NOW + 2)], ['g1', 'm1', 'n1'])
        # a ledger written anew (shorter) is read again from its start
        write_lines(path, [{'v': 1, 'ev': 'start', 'id': 'z', 'kind': 'check', 'name': 'z', 'start': NOW}])
        self.assertEqual([s['id'] for s in steps.now_open(NOW + 3)], ['z'])
        path.unlink()
        self.assertEqual(steps.now_open(NOW + 4), [])

    def test_a_step_far_past_its_kinds_usual_time_is_taken_as_ended(self):
        path = self.tmp / 'steps.jsonl'
        write_lines(path, ledger_lines())
        steps = tn.OpenSteps(path)
        shown = {s['id'] for s in steps.now_open(NOW)}
        self.assertNotIn('m0', shown)         # 2000 s open, its kind's 90th percentile is 80 s: past the 900 s floor
        self.assertNotIn('g0', shown)         # past the longest any step is shown
        self.assertEqual(steps.limit('srcmirror.update'), tn.OPEN_MIN_S)
        self.assertEqual(steps.limit('never-seen'), tn.OPEN_MAX_S)

    def test_lines_that_are_not_of_the_format_are_left_out(self):
        path = self.tmp / 'steps.jsonl'
        path.write_text('not json\n{"ev": "start"}\n{"ev": "start", "id": "x", "kind": "BAD KIND", "start": 1}\n[1, 2]\n'
                        '{"v": 1, "ev": "start", "id": "ok", "kind": "check", "name": "fine", "start": %r}\n' % NOW,
                        encoding='utf-8')
        self.assertEqual([s['id'] for s in tn.OpenSteps(path).now_open(NOW + 1)], ['ok'])


class ExtraTests(Case):
    def test_the_operators_lines_are_checked_and_read_again_when_the_file_changes(self):
        path = self.tmp / 'now-extra.jsonl'
        write_lines(path, [
            {'kind': 'chain', 'text': 'Dev chain v9.9.9-dev4: step 3 of 7 (gate)', 'link': 'monitor.html?run=x', 'page': 'monitor',
             'since': NOW - 65},
            {'kind': 'kit', 'text': 'Kit check', 'detail': 'docs pass', 'link': 'https://example.org/x.html'},
            {'kind': 'Bad Kind', 'text': 'x'},
            {'kind': 'chain', 'text': ''},
            {'kind': 'old', 'text': 'Ended an hour ago', 'until': NOW - 3600},
            {'kind': 'route', 'text': 'Pi route', 'page': 'nowhere', 'link': '//elsewhere.html'},
            {'kind': 'route', 'text': 'x' * 500}])
        with open(path, 'a', encoding='utf-8') as f:
            f.write('{broken\n')
        b = board(extra=path)
        doc = b.doc()
        lines = doc['extra']
        self.assertEqual([x['kind'] for x in lines], ['chain', 'kit', 'route', 'route'])
        self.assertEqual(lines[0], {'kind': 'chain', 'text': 'Dev chain v9.9.9-dev4: step 3 of 7 (gate)', 'link': 'monitor.html?run=x',
                                    'page': 'monitor', 'since': NOW - 65, 'elapsed_s': 65.0})
        self.assertNotIn('link', lines[1])          # only a Toolkit page of its own, never another address
        self.assertNotIn('page', lines[2])
        self.assertNotIn('link', lines[2])
        self.assertLessEqual(len(lines[3]['text']), tn.TEXT_MAX)
        self.assertEqual(doc['extra_file']['left_out'], 3)    # the bad kind, the empty text, the broken line; not the ended one
        self.assertTrue(doc['extra_file']['there'])
        write_lines(path, [{'kind': 'chain', 'text': 'Next step'}])
        b.clock.now += tn.TTL + 1
        self.assertEqual([x['text'] for x in b.doc()['extra']], ['Next step'])

    def test_a_file_not_written_for_a_while_says_so(self):
        path = self.tmp / 'now-extra.jsonl'
        write_lines(path, [{'kind': 'chain', 'text': 'Waiting'}])
        later = path.stat().st_mtime + tn.EXTRA_STALE_S + 5
        doc = board(extra=path, clock=Clock(later)).doc()
        self.assertTrue(doc['extra_file']['stale'])


class FakeAccess:
    def __init__(self, may):
        self.allowed = may

    def may(self, address, cookie):
        return (True, None) if self.allowed else (False, 'not from this machine')


class FakeStore:
    def files_key(self):
        return ('k',)

    def index(self):
        return {'BUG-1': {'awaiting': 2}}

    def filed_summary(self):
        return {'count': 1, 'awaiting': 1}


class ServerTests(Case):
    NAMES = ('builds', 'build_eta', 'machine_docker', 'step_times', 'live_dir', 'live_fixed', 'live_settings', 'playtest_dir',
             'tracker_store', 'tracker_access', 'now_extra', 'now_board')

    def setUp(self):
        super().setUp()
        H = toolkit_serve.Handler
        self.saved = {n: getattr(H, n) for n in self.NAMES}
        H.builds = H.build_eta = H.machine_docker = H.step_times = H.playtest_dir = H.tracker_store = H.tracker_access = None
        H.now_extra = H.now_board = None
        H.live_dir, H.live_fixed, H.live_settings = None, True, None
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        super().tearDown()

    def get(self, path):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=20)
        try:
            c.request('GET', path)
            r = c.getresponse()
            return r.status, r.headers, r.read()
        finally:
            c.close()

    def test_api_now_answers_with_what_the_server_has(self):
        H = toolkit_serve.Handler
        live = self.tmp / 'live'
        (live / 'run-1').mkdir(parents=True)
        H.builds, H.live_dir = FakeBuilds(), live.resolve()
        status, headers, body = self.get('/api/now')
        self.assertEqual(status, 200)
        self.assertIn('json', headers['Content-Type'])
        self.assertEqual(headers['Cache-Control'], 'no-store')
        doc = json.loads(body)
        self.assertEqual(doc['format'], tn.FORMAT)
        self.assertEqual([b['run'] for b in doc['builds']], [RUN])
        self.assertTrue(doc['live']['there'])
        self.assertEqual(doc['notes'], {'there': False, 'shown': False, 'awaiting': 0})
        self.assertEqual(self.get('/api/now.json')[0], 404)
        self.assertEqual(self.get('/api/other')[0], 404)

    def test_the_notes_count_only_for_a_browser_that_may_read_the_notes(self):
        H = toolkit_serve.Handler
        H.tracker_store, H.tracker_access = FakeStore(), FakeAccess(True)
        doc = json.loads(self.get('/api/now')[2])
        self.assertEqual(doc['notes'], {'there': True, 'shown': True, 'awaiting': 3, 'link': 'tracker.html'})
        H.tracker_access = FakeAccess(False)
        doc = json.loads(self.get('/api/now')[2])
        self.assertEqual((doc['notes']['shown'], doc['notes']['awaiting']), (False, 0))

    def test_a_server_with_no_sources_answers_idle(self):
        doc = json.loads(self.get('/api/now')[2])
        self.assertTrue(doc['ok'])
        self.assertEqual((doc['builds'], doc['gates'], doc['errors']), ([], [], {}))

    def test_the_option_and_its_help(self):
        out = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'toolkit_serve.py'), '--help'], capture_output=True,
                             text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('--now-extra FILE', out.stdout)
        self.assertIn('/api/now', out.stdout)
        bad = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'toolkit_serve.py'), '--live', str(self.tmp),
                              '--now-extra', str(self.tmp / 'no-folder' / 'x.jsonl'), '--port', '0'],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(bad.returncode, 2)
        self.assertIn('--now-extra wants a file in an existing folder', bad.stderr)


class PanelTests(Case):
    def test_the_panel_dots_and_narrow_fold_from_these_documents(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js unavailable')
        docs = samples(self.tmp)
        docs['busy']['notes'] = {'there': True, 'shown': True, 'awaiting': 3, 'link': 'tracker.html'}
        f = self.tmp / 'samples.json'
        f.write_text(json.dumps(docs), encoding='utf-8')
        r = subprocess.run([node, str(ROOT / 'tests' / 'test_toolkit_now.js'), str(f)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('PASS toolkit now', r.stdout)


if __name__ == '__main__':
    unittest.main()
