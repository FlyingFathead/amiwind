"""The Toolkit server's start-up helpers and its checkout follower (tools/toolkit_supervisor.py, the toolkit_serve.py
options --follow-checkout, --require-contains, --reuse-running, --replace-running, --instances, --progress-stale-hours
and the leftover containers of its port): the checkout choice, the release tree rule, the follow step, the options passed
on to an older server, the reuse key, one server per port, and the follower's restart, on recorded input."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import toolkit_supervisor as sup  # noqa: E402
import toolkit_serve  # noqa: E402

PORCELAIN = ('worktree /src/game\nHEAD 22e2f0d8a1b2c3d4e5f60718293a4b5c6d7e8f90\nbranch refs/heads/main\n\n'
             'worktree /src/trees/v0.0.66/dev12line\nHEAD ac37e80b62152cfb480bf08b1b807a85aee74c95\n'
             'branch refs/heads/v0.0.66-dev12line\n\n'
             'worktree /src/trees/v0.0.66/smallfix12\nHEAD 925508fb00000000000000000000000000000000\n'
             'branch refs/heads/v0.0.66-smallfix12\n')
LINE = '/src/trees/v0.0.66/dev12line'
SKIP = ['/scratch/tmp/']
RECORD = {'working_version': '0.0.66-dev12', 'worktree': '/src/default', 'head': 'ac37e80'}
OPTIONS = {'--port': True, '--follow': True, '--follow-checkout': False, '--follow-every': True, '--follow-skip': True,
           '--follow-prefer': True, '--require-contains': True, '--reuse-running': False, '--replace-running': False,
           '--instances': True, '--machine-jobs': False, '--on-stall': True, '--open': False}


def done(code=0, out='', err=''):
    return types.SimpleNamespace(returncode=code, stdout=out, stderr=err)


class CheckoutChoiceTests(unittest.TestCase):
    def setUp(self):
        self.wts = sup.parse_worktrees(PORCELAIN)

    def pick(self, record=RECORD, worktrees=None, skip=SKIP, prefer=('line',)):
        return sup.pick_checkout(record, self.wts if worktrees is None else worktrees, skip, prefer)

    def test_porcelain_parsed(self):
        self.assertEqual(len(self.wts), 3)
        self.assertTrue(self.wts[1][1].startswith('ac37e80'))

    def test_the_head_maps_to_the_preferred_folder(self):
        self.assertEqual(self.pick()[0], LINE)
        same = self.wts + [('/src/trees/v0.0.66/review12', 'ac37e80b62152cfb480bf08b1b807a85aee74c95')]
        self.assertEqual(self.pick(worktrees=list(reversed(same)))[0], LINE)
        self.assertEqual(self.pick(worktrees=list(reversed(same)), prefer=())[0],
                         '/src/trees/v0.0.66/review12')        # no preference: the first listed

    def test_the_records_own_checkout_wins(self):
        same = self.wts + [('/src/trees/v0.0.66/review12', 'ac37e80b62152cfb480bf08b1b807a85aee74c95')]
        record = dict(RECORD, worktree='\\src\\trees\\v0.0.66\\review12\\')
        self.assertEqual(self.pick(record, same)[0], '/src/trees/v0.0.66/review12')

    def test_no_checkout_or_no_head(self):
        self.assertIsNone(self.pick(dict(RECORD, head='0123abc'))[0])
        self.assertIsNone(self.pick({'worktree': 'x'})[0])
        self.assertIsNone(self.pick(None)[0])

    def test_a_full_sha_works_too(self):
        self.assertEqual(self.pick(dict(RECORD, head='ac37e80b62152cfb480bf08b1b807a85aee74c95'))[0], LINE)

    def test_a_skipped_copy_is_never_served(self):
        tmp_only = [('/scratch/tmp/release-preflight/tree-v067','ac37e80b62152cfb480bf08b1b807a85aee74c95')]
        path, why = self.pick(worktrees=tmp_only)
        self.assertIsNone(path)
        self.assertIn('skipped', why)
        self.assertEqual(self.pick(worktrees=tmp_only + self.wts)[0], LINE)
        self.assertEqual(self.pick(worktrees=tmp_only, skip=())[0], tmp_only[0][0])   # nothing skipped unless asked


class TreeRuleTests(unittest.TestCase):
    def test_rule(self):
        self.assertIsNone(sup.tree_rule(True, 't1', set()))
        self.assertIsNone(sup.tree_rule(False, 't1', {'t0', 't1'}))     # a release made again from a line commit's tree
        self.assertIsNotNone(sup.tree_rule(False, 't1', {'t0'}))

    def git(self, answers):
        def run(argv, **_):
            key = tuple(argv[3:])
            for prefix, answer in answers:
                if key[:len(prefix)] == prefix:
                    return answer
            return done(1, err='unknown')
        return run

    def test_stale_reason(self):
        base = [(('rev-parse', 'HEAD'), done(0, 'h' * 40)), (('rev-parse', '-q', '--verify'), done(0, 'm' * 40))]
        contains = self.git(base + [(('merge-base',), done(0))])
        self.assertIsNone(sup.stale_reason('/repo', 'origin/main', run=contains))
        by_tree = self.git(base + [(('merge-base',), done(1)), (('rev-parse', 'm' * 40 + '^{tree}'), done(0, 'T1')),
                                   (('log',), done(0, 'T0\nT1\n'))])
        self.assertIsNone(sup.stale_reason('/repo', 'origin/main', run=by_tree))
        stale = self.git(base + [(('merge-base',), done(1)), (('rev-parse', 'm' * 40 + '^{tree}'), done(0, 'T1')),
                                 (('log',), done(0, 'T0\n'))])
        self.assertIn('does not contain origin/main', sup.stale_reason('/repo', 'origin/main', run=stale))
        self.assertEqual(sup.stale_reason('/repo', 'origin/main', run=self.git([])), 'not a git checkout')
        no_ref = self.git([(('rev-parse', 'HEAD'), done(0, 'h' * 40))])
        self.assertEqual(sup.stale_reason('/repo', 'origin/main', run=no_ref), 'no origin/main to compare with')


class FollowStepTests(unittest.TestCase):
    def setUp(self):
        wts = sup.parse_worktrees(PORCELAIN)
        self.pick = lambda record: sup.pick_checkout(record, wts, SKIP, ('line',))

    def test_steps(self):
        self.assertEqual(sup.follow_step(LINE, RECORD, self.pick)[0], 'keep')
        moved = dict(RECORD, head='925508f')
        self.assertEqual(sup.follow_step(LINE, moved, self.pick)[:2], ('move', '/src/trees/v0.0.66/smallfix12'))
        self.assertEqual(sup.follow_step(LINE, dict(RECORD, head='0123abc'), self.pick)[0], 'keep')
        self.assertEqual(sup.follow_step(LINE, None, self.pick)[0], 'keep')
        self.assertEqual(sup.follow_step('/src/game', RECORD, self.pick)[:2], ('move', LINE))


class OptionTests(unittest.TestCase):
    def test_takes_value(self):
        p = argparse.ArgumentParser()
        p.add_argument('--port', type=int)
        p.add_argument('--open', action='store_true')
        p.add_argument('--skip', action='append')
        self.assertEqual(sup.takes_value(p), {'--help': False, '--port': True, '--open': False, '--skip': True})

    def test_groups_with_values_equals_and_prefixes(self):
        groups = sup.option_groups(['--port', '8090', '--follow-ch', '--on-stall=a b', '--machine-jobs'], OPTIONS)
        self.assertEqual(groups, [['--port', '8090'], ['--follow-checkout'], ['--on-stall', 'a b'], ['--machine-jobs']])

    def test_the_followers_options_stay_and_unknown_ones_are_left_out(self):
        groups = sup.option_groups(['--port', '8090', '--follow', 'r.json', '--follow-checkout', '--follow-skip', 'tmp',
                                    '--require-contains', 'origin/main', '--replace-running', '--open',
                                    '--machine-jobs', '--on-stall', 'alert x'], OPTIONS)
        old = "p.add_argument('--port')\np.add_argument('--follow')\np.add_argument('--machine-jobs')\n"
        args, left = sup.server_args(groups, old)
        self.assertEqual(args, ['--port', '8090', '--follow', 'r.json', '--machine-jobs'])
        self.assertEqual(left, ['--on-stall'])
        args, left = sup.server_args(groups, old + "p.add_argument('--on-stall')\n")
        self.assertEqual(args[-2:], ['--on-stall', 'alert x'])
        self.assertEqual(left, [])

    def test_the_reuse_key(self):
        one = sup.server_key('/repo', ['--port', '8090', '--machine-jobs'], OPTIONS)
        self.assertEqual(one, sup.server_key('/repo', ['--port', '8090', '--machine-jobs', '--reuse-running',
                                                       '--replace-running', '--instances', 'd', '--open'], OPTIONS))
        self.assertNotEqual(one, sup.server_key('/repo', ['--port', '8090'], OPTIONS))
        self.assertNotEqual(one, sup.server_key('/other', ['--port', '8090', '--machine-jobs'], OPTIONS))

    def test_server_options_refused(self):
        with mock.patch('sys.stderr'):
            for argv in (['--follow-checkout', '--data', '.'],
                         ['--follow', 'r.json', '--follow-checkout', '--reuse-running', '--data', '.'],
                         ['--follow-skip', 'x', '--data', '.'], ['--follow-every', '5', '--data', '.']):
                with self.assertRaises(SystemExit, msg=argv):
                    toolkit_serve.main(argv)


class OneServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_server_json_is_answered_and_asked(self):
        class H(toolkit_serve.Handler):
            server_info = sup.server_info(ROOT, 0, 'k1', environ={sup.SUPERVISOR_ENV: '42'})

            def log_message(self, *args):
                pass
        server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            info = sup.ask_server('127.0.0.1', server.server_address[1])
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual((info['format'], info['pid'], info['key'], info['supervisor']),
                         (sup.SERVER_FORMAT, os.getpid(), 'k1', 42))

    def test_nothing_answering_is_none(self):
        self.assertIsNone(sup.ask_server('127.0.0.1', 9, timeout=0.5))

    def test_replace_stops_only_what_answers_as_itself(self):
        sup.register(self.dir, {'pid': 501, 'port': 8091, 'bind': '127.0.0.1'})      # live: stopped
        sup.register(self.dir, {'pid': 502, 'port': 8092})                           # the port answers another pid
        sup.register(self.dir, {'pid': 503, 'port': 8093, 'stopped': 1})            # ended: left alone
        sup.register(self.dir, {'pid': 500, 'port': 8090})                           # this port: asked directly
        answers = {8090: {'pid': 500, 'root': '/a'}, 8091: {'pid': 501, 'root': '/b'}, 8092: {'pid': 999},
                   8093: {'pid': 503}}
        killed, free = [], iter([True, True, False])
        stopped = sup.replace_running('127.0.0.1', 8090, self.dir, log=lambda t: None,
                                      ask=lambda host, port: answers.get(port), kill=killed.append,
                                      busy=lambda host, port: next(free), sleep=lambda s: None)
        self.assertEqual(stopped, [500, 501])
        self.assertEqual(killed, [500, 501])
        self.assertEqual(sup.replace_running('127.0.0.1', 8090, None, log=lambda t: None, ask=lambda h, p: None,
                                             kill=killed.append), [])                # nothing answers: nothing stopped

    def test_register_and_mark_stopped(self):
        info = {'pid': os.getpid(), 'port': 8095}
        path = sup.register(self.dir, info)
        self.assertEqual(path.name, 'toolkit-8095.json')
        self.assertTrue(sup.mark_stopped(path, info))
        self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['stopped'])
        sup.register(self.dir, {'pid': 1, 'port': 8095})                             # another server took the port
        self.assertFalse(sup.mark_stopped(path, info))
        self.assertEqual([e['pid'] for _, e in sup.registered(self.dir)], [1])

    def test_leftover_containers(self):
        calls, names = [], iter([{'amiwind-toolkit-monitor-8090', 'other'}] * 3 + [set()])

        def run(argv, **_):
            calls.append(argv)
            return done(0, '\n'.join(next(names))) if argv[1] == 'ps' else done(0)
        removed = sup.remove_leftovers('docker', ['amiwind-toolkit-monitor-8090'], log=lambda t: None, run=run,
                                       sleep=lambda s: None, wait=3)
        self.assertEqual(removed, ['amiwind-toolkit-monitor-8090'])
        self.assertEqual(calls[-1], ['docker', 'rm', '-f', 'amiwind-toolkit-monitor-8090'])
        gone = sup.remove_leftovers('docker', ['aw-toolkit-mesh-export-8090'], log=lambda t: None,
                                    run=lambda argv, **_: done(0, 'other'), sleep=lambda s: None)
        self.assertEqual(gone, [])
        self.assertEqual(sup.remove_leftovers('docker', ['x'], run=mock.Mock(side_effect=OSError('no docker'))), [])

    def test_progress_stale(self):
        progress, results = self.dir / 'cell-progress.json', self.dir / 'results'
        results.mkdir()
        progress.write_text('{}', encoding='utf-8')
        (results / 'run.json').write_text('{}', encoding='utf-8')
        now = time.time()
        os.utime(progress, (now - 8 * 3600, now - 8 * 3600))
        os.utime(results / 'run.json', (now, now))
        self.assertIn('more than 6 h older', sup.progress_stale(progress, results, 6))
        self.assertIsNone(sup.progress_stale(progress, results, 10))
        self.assertIsNone(sup.progress_stale(progress, results, 0))
        self.assertIsNone(sup.progress_stale(None, results, 6))


class FakeProcess:
    def __init__(self, waits):
        self.waits, self.terminated = list(waits), False

    def wait(self, timeout=None):
        if self.terminated:
            return -15
        step = self.waits.pop(0) if self.waits else 0
        if callable(step):
            step = step()
        if step is None:
            raise subprocess.TimeoutExpired('server', timeout)
        return step

    def poll(self):
        return -15 if self.terminated else None

    def terminate(self):
        self.terminated = True

    kill = terminate


class FollowerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.own, self.a, self.b = base / 'main', base / 'lineA', base / 'lineB'
        serve = "p.add_argument('--port')\np.add_argument('--follow')\np.add_argument('--machine-jobs')\n"
        for folder, text in ((self.own, serve), (self.a, serve + "p.add_argument('--on-stall')\n"), (self.b, serve)):
            (folder / 'tools').mkdir(parents=True)
            (folder / 'tools' / 'toolkit_serve.py').write_text(text, encoding='utf-8')
        self.record = base / 'record.json'
        self.heads = {self.own: '1' * 40, self.a: 'a' * 40, self.b: 'b' * 40}
        self.write_record('a' * 7)

    def tearDown(self):
        self.tmp.cleanup()

    def write_record(self, head):
        self.record.write_text(json.dumps({'head': head, 'working_version': '0.0.1-dev1'}), encoding='utf-8')

    def git(self, argv, **_):
        if argv[3:5] == ['worktree', 'list']:
            return done(0, ''.join('worktree %s\nHEAD %s\n\n' % (p.as_posix(), h) for p, h in self.heads.items()))
        return done(1, err='not asked')

    def follower(self, processes, log):
        calls = []

        def popen(command, env=None):
            calls.append((command, env))
            return processes.pop(0)
        argv = ['--port', '8090', '--follow', str(self.record), '--follow-checkout', '--machine-jobs',
                '--on-stall', 'alert x']
        return sup.Follower(self.own, self.record, argv, OPTIONS, every=1, python='py', log=log.append, run=self.git,
                            popen=popen, environ={}), calls

    def test_serves_the_head_and_moves_with_it(self):
        log = []
        first = FakeProcess([lambda: self.write_record('b' * 7)])        # the record moves while A serves
        second = FakeProcess([0])                                          # B's server ends by itself
        follower, calls = self.follower([first, second], log)
        self.assertEqual(follower.serve(), 0)
        self.assertTrue(first.terminated)
        self.assertEqual(calls[0][0][:4], ['py', '-X', 'utf8', str(self.a / 'tools' / 'toolkit_serve.py')])
        self.assertEqual(calls[0][0][4:], ['--port', '8090', '--follow', str(self.record), '--machine-jobs',
                                           '--on-stall', 'alert x'])
        self.assertEqual(calls[1][0][3], str(self.b / 'tools' / 'toolkit_serve.py'))
        self.assertNotIn('--on-stall', calls[1][0])                       # B's server has no such option
        self.assertEqual(calls[0][1][sup.SUPERVISOR_ENV], str(os.getpid()))
        self.assertTrue(any('has no --on-stall' in line for line in log), log)
        self.assertTrue(any('starting the server again there' in line for line in log), log)

    def test_no_checkout_at_the_head_serves_its_own(self):
        self.write_record('c' * 7)
        log = []
        follower, calls = self.follower([FakeProcess([None, 3])], log)
        self.assertEqual(follower.serve(), 3)
        self.assertEqual(calls[0][0][3], str(self.own / 'tools' / 'toolkit_serve.py'))
        self.assertEqual(len(calls), 1)
        self.assertTrue(any('still serving' in line for line in log), log)

    def test_a_checkout_without_the_server_is_not_moved_to(self):
        log = []
        (self.b / 'tools' / 'toolkit_serve.py').rename(self.b / 'tools' / 'other.py')
        follower, calls = self.follower([FakeProcess([lambda: self.write_record('b' * 7), 0])], log)
        self.assertEqual(follower.serve(), 0)
        self.assertEqual(len(calls), 1)
        self.assertTrue(any('it has no tools/toolkit_serve.py' in line for line in log), log)


if __name__ == '__main__':
    unittest.main()
