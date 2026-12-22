# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Playtest page (TOOLKIT-PLAYTEST-LAUNCHER-75): the folder the server shares with a starter
(tools/playtest_folder.py, docs/PLAYTEST_PAGE.md), the /playtest/ endpoints of tools/toolkit_serve.py with their guard, and
the page amiwind-toolkit/playtest.html. The starter here is made up: it writes the files a real one writes and plays
nothing."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import live_feed  # noqa: E402
import playtest_folder as pf  # noqa: E402
import toolkit_serve  # noqa: E402

KIT = ROOT / 'amiwind-toolkit'
BUILDS = [{'id': 'dev-2', 'label': 'v9.9.9-dev2'}, {'id': 'dev-1', 'label': 'v9.9.9-dev1'}]
PLAYS = [{'id': 'opening', 'label': 'The opening', 'group': 'Main quest', 'minutes': 12, 'lane': 'honest',
          'script': 'quests/main/opening', 'about': 'From the ship to the office'},
         {'id': 'gym-doors', 'label': 'Every door of the gym', 'group': 'Gym', 'minutes': None, 'lane': 'assisted',
          'script': 'gym/doors'}]
MACHINES = [{'id': 'here', 'label': 'This desk', 'picture': 'video'}, {'id': 'board', 'label': 'The small board', 'picture': 'stills'},
            {'id': 'quiet', 'label': 'A machine without a screen', 'picture': 'none'}]
START = {'machine': 'local', 'build': 'dev-1', 'play': 'opening', 'record': True, 'pace': {'mode': 'human', 'choice_pause_ms': 3000}}


class Starter:
    """A starter as docs/PLAYTEST_PAGE.md describes it, without an emulator: every step is taken when a test says so."""
    def __init__(self, folder):
        self.folder, self.run, self.doc = Path(folder), None, {}

    def write(self, folder, name, doc):
        pf.write_doc(folder, name, doc)

    def choices(self, builds=BUILDS, plays=PLAYS, **more):
        self.write(self.folder, pf.CHOICES, dict({'builds': builds, 'plays': plays}, **more))

    def state(self, state, beat=None, **more):
        self.doc = dict({'beat': time.time() if beat is None else beat, 'state': state, 'run': self.run}, **more)
        self.write(self.folder, pf.STATE, self.doc)
        if self.run:
            self.write(self.home(), pf.STATE, self.doc)

    def home(self):
        return self.folder / pf.RUNS / self.run

    def take(self):
        """Take the request in the contract's order: the run's folder, the state, then the request moved."""
        request = json.loads((self.folder / pf.REQUEST).read_text(encoding='utf-8'))
        self.run = request['id']
        self.home().mkdir(parents=True)
        self.state('waiting', why='every emulator is in use')
        os.replace(self.folder / pf.REQUEST, self.home() / pf.REQUEST)
        return request

    def log(self, text):
        with open(self.home() / pf.LOG, 'a', encoding='utf-8', newline='\n') as f:
            f.write(text)


class ServerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder, self.live = self.tmp / 'playtest', self.tmp / 'live'
        self.folder.mkdir()
        self.live.mkdir()
        H = toolkit_serve.Handler
        self.saved = {n: getattr(H, n) for n in ('playtest_dir', 'live_dir', 'live_fixed', 'live_settings')}
        H.playtest_dir, H.live_dir, H.live_fixed = self.folder.resolve(), self.live.resolve(), True
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.starter = Starter(self.folder)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(self.tmp, True)

    def ask(self, path, body=None, headers=None, method=None, raw=None):
        """(status, the answer) of one request; BODY is sent as the page sends it."""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        sent = {'Content-Type': 'application/json'} if data is not None else {}
        sent.update(headers or {})
        try:
            c.request(method or ('GET' if data is None else 'POST'), path, data, sent)
            r = c.getresponse()
            text = r.read()
            self.headers = r.headers
        finally:
            c.close()
        return r.status, json.loads(text) if 'json' in (r.headers.get('Content-Type') or '') else text

    def ready(self):
        self.starter.choices()
        self.starter.state('idle')

    def names(self):
        return sorted(p.name for p in self.folder.iterdir())


class StartTests(ServerCase):
    def test_a_start_becomes_one_whole_request_with_only_checked_values(self):
        self.ready()
        code, a = self.ask('/playtest/start', START)
        self.assertEqual((code, a['ok']), (200, True), a)
        self.assertRegex(a['run'], r'^pt-\d{8}-\d{6}-[0-9a-f]{4}$')
        doc = json.loads((self.folder / 'request.json').read_text(encoding='utf-8'))
        self.assertEqual(set(doc), {'format', 'schema', 'id', 'at', 'good_for_s', 'machine', 'build', 'play', 'record', 'pace', 'shown'})
        self.assertEqual((doc['format'], doc['schema'], doc['id'], doc['good_for_s']), ('amiwind-playtest-request', 1, a['run'], 600))
        self.assertEqual({k: doc[k] for k in START}, START)
        self.assertEqual(doc['shown'], {'machine': 'This computer', 'picture': 'video', 'build': 'v9.9.9-dev1', 'play': 'The opening', 'script': 'quests/main/opening', 'lane': 'honest'})
        self.assertAlmostEqual(doc['at'], time.time(), delta=30)
        self.assertEqual(self.names(), ['choices.json', 'request.json', 'state.json'])          # no temporary file left

    def test_what_is_not_in_the_list_or_out_of_range_is_refused_and_writes_nothing(self):
        self.ready()
        pace = START['pace']
        bad = [dict(START, machine='board'), dict(START, machine=None), dict(START, machine='someone@board'), dict(START, build='dev-3'), dict(START, build='../dev-1'), dict(START, build=['dev-1']), dict(START, play='quests/main/opening'),
               dict(START, play='opening; ls'), dict(START, play=None), dict(START, record='yes'), dict(START, record=1),
               dict(START, pace=dict(pace, choice_pause_ms=10001)), dict(START, pace=dict(pace, choice_pause_ms=-1)),
               dict(START, pace=dict(pace, choice_pause_ms=2.5)), dict(START, pace=dict(pace, choice_pause_ms=True)),
               dict(START, pace=dict(pace, choice_pause_ms='3000')), dict(START, pace=dict(pace, mode='warp')),
               dict(START, pace={'mode': 'fast', 'choice_pause_ms': 3000}), dict(START, pace={'mode': 'human'}), dict(START, pace='human'),
               dict(START, command='ls'), {k: v for k, v in START.items() if k != 'pace'}, {k: v for k, v in START.items() if k != 'machine'}, [START], 'start', None]
        for body in bad:
            code, a = self.ask('/playtest/start', raw=json.dumps(body).encode())
            self.assertEqual((code, a['ok']), (400, False), body)
            self.assertTrue(a['error'], body)
        self.assertEqual(self.ask('/playtest/start', raw=b'{not json')[0], 400)
        self.assertEqual(self.names(), ['choices.json', 'state.json'])
        for ms in (0, 10000):                                                     # the ends of the range are in it
            self.assertEqual(pf.check_start(pf.read_choices(self.folder), dict(START, pace={'mode': 'human', 'choice_pause_ms': ms}))
                             ['pace']['choice_pause_ms'], ms)

    def test_a_second_start_is_refused_from_the_request_to_the_end_of_the_run(self):
        self.ready()
        first = self.ask('/playtest/start', START)[1]['run']
        code, a = self.ask('/playtest/start', dict(START, play='gym-doors'))      # asked for, not taken yet
        self.assertEqual(code, 409)
        self.assertIn('one playtest at a time: The opening is waiting for the starter', a['error'])
        self.assertEqual(json.loads((self.folder / 'request.json').read_text(encoding='utf-8'))['id'], first)
        self.starter.take()
        for state in ('waiting', 'starting', 'running'):
            self.starter.state(state)
            code, a = self.ask('/playtest/start', START)
            self.assertEqual((code, a['error']), (409, 'one playtest at a time: The opening is %s' % state))
            self.assertNotIn('request.json', self.names())
        self.starter.state('finished', ended=time.time())
        self.assertEqual(self.ask('/playtest/start', START)[0], 200)

    def test_two_starts_at_once_give_one_request(self):
        self.ready()
        codes, gate = [], threading.Barrier(8)

        def one():
            gate.wait()
            codes.append(self.ask('/playtest/start', START)[0])
        threads = [threading.Thread(target=one) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(codes), [200] + [409] * 7)

    def test_a_page_of_another_site_or_a_form_is_refused(self):
        self.ready()
        for path in ('/playtest/start', '/playtest/stop'):
            for headers, want in (({'Origin': 'http://example.org'}, 403), ({'Sec-Fetch-Site': 'cross-site'}, 403),
                                  ({'Host': 'example.org'}, 403), ({'Content-Type': 'text/plain'}, 415),
                                  ({'Content-Type': 'application/x-www-form-urlencoded'}, 415)):
                code, a = self.ask(path, START, headers=headers)
                self.assertEqual((code, a['ok']), (want, False), (path, headers))
            self.assertEqual(self.ask(path, raw=b' ' * (pf.POST_MAX + 1))[0], 413)
            self.assertIn(self.ask(path)[0], (404,))                              # a plain GET starts and stops nothing
        self.assertEqual(self.names(), ['choices.json', 'state.json'])
        same = {'Origin': 'http://127.0.0.1:%d' % self.port, 'Sec-Fetch-Site': 'same-origin'}
        self.assertEqual(self.ask('/playtest/start', START, headers=same)[0], 200)

    def test_no_starter_or_one_that_went_quiet_is_refused(self):
        self.starter.choices()
        code, a = self.ask('/playtest/start', START)                              # never heard from
        self.assertEqual((code, a['error']), (503, 'no starter is running'))
        self.starter.state('idle', beat=time.time() - 60)
        code, a = self.ask('/playtest/start', START)
        self.assertEqual(code, 503)
        self.assertRegex(a['error'], r'^no starter is running \(last heard from 6\d s ago\)$')
        doc = self.ask('/playtest/status.json')[1]
        self.assertEqual((doc['ok'], doc['starter']['there'], doc['busy'], doc['run']), (True, False, False, None))
        self.assertGreaterEqual(doc['starter']['seen_s'], 60)
        self.assertNotIn('request.json', self.names())
        toolkit_serve.Handler.playtest_dir = None                                  # a server without --playtest
        self.assertEqual(self.ask('/playtest/start', START)[0], 404)
        self.assertEqual(self.ask('/playtest/status.json')[0], 404)
        cfg = self.ask('/playtest/config.json')[1]
        self.assertEqual((cfg['ok'], cfg['folder']), (True, False))
        self.assertIn('--playtest DIR', cfg['make'])

    def test_files_that_do_not_follow_the_format(self):
        self.ready()
        self.starter.choices(builds=BUILDS + [BUILDS[0], {'id': 'a/b', 'label': 'x'}, {'id': 'no-label'}, 'row'],
                             plays=PLAYS + [{'id': 'p3', 'label': 'No lane'}])
        code, a = self.ask('/playtest/choices.json')
        self.assertEqual((code, [b['id'] for b in a['builds']], [p['id'] for p in a['plays']]), (200, ['dev-2', 'dev-1'], ['opening', 'gym-doors']))
        self.assertEqual(len(a['errors']), 5)
        self.assertEqual((a['plays'][0]['minutes'], a['plays'][1]['minutes'], a['plays'][1]['lane']), (12, None, 'assisted'))
        (self.folder / 'state.json').write_text('{half', encoding='utf-8')
        code, a = self.ask('/playtest/start', START)
        self.assertEqual((code, a['error']), (503, 'state.json is not whole JSON'))
        (self.folder / 'state.json').write_text('{"format": "other", "schema": 1}', encoding='utf-8')
        self.assertEqual(self.ask('/playtest/status.json')[0], 503)


class MachineTests(ServerCase):
    def test_no_list_of_machines_is_this_computer(self):
        for more in ({}, {'machines': []}):
            self.starter.choices(**more)
            self.assertEqual(self.ask('/playtest/choices.json')[1]['machines'], [{'id': 'local', 'label': 'This computer', 'picture': 'video'}])
        self.starter.choices(machines=MACHINES)
        a = self.ask('/playtest/choices.json')[1]
        self.assertEqual((a['machines'], a['errors']), (MACHINES, []))

    def test_how_a_machine_is_reached_never_leaves_the_starter(self):
        """A row that says more than an id, a label and a picture is left out, and what it says is in no answer."""
        reach = [dict(MACHINES[1], id='m1', address='192.0.2.7'), dict(MACHINES[1], id='m2', user='someone'), dict(MACHINES[1], id='m3', key_file='/keys/board'),
                 dict(MACHINES[1], id='m4', label='someone@board'), dict(MACHINES[1], id='m5', label='the board at 192.0.2.7'),
                 dict(MACHINES[1], id='m6', label='2001:db8::7'), dict(MACHINES[1], id='192.0.2.7'), dict(MACHINES[1], id='m8', label='/keys/board'),
                 dict(MACHINES[1], id='m9', picture='film'), dict(MACHINES[1], id='m10', label=''), dict(MACHINES[0]), 'board']
        self.starter.choices(machines=[MACHINES[0]] + reach)
        self.starter.state('idle')
        code, a = self.ask('/playtest/choices.json')
        self.assertEqual((code, a['machines'], len(a['errors'])), (200, [MACHINES[0]], len(reach)))
        text = json.dumps(a)
        for word in ('192.0.2.7', 'someone', '/keys/', '2001:db8'):
            self.assertNotIn(word, text)
        self.assertIn('machines row 2 has more than an id, a label and a picture (address)', a['errors'])
        for row in reach[:-2]:
            self.assertEqual(self.ask('/playtest/start', dict(START, machine=row['id'], record=False))[0], 400, row)
        # rows that are all wrong leave no machine: a run meant for another machine never starts on this one
        self.starter.choices(machines=reach[:1])
        self.assertEqual(self.ask('/playtest/choices.json')[1]['machines'], [])
        self.assertEqual(self.ask('/playtest/start', START)[0], 400)
        self.starter.choices(machines={'id': 'board'})
        self.assertEqual(self.ask('/playtest/start', START)[0], 400)

    def test_a_run_on_a_machine_with_stills(self):
        self.starter.choices(machines=MACHINES)
        self.starter.state('idle')
        for machine in ('board', 'quiet'):
            code, a = self.ask('/playtest/start', dict(START, machine=machine))
            self.assertEqual((code, a['error']), (400, 'that machine gives no video to record'))
        run = self.ask('/playtest/start', dict(START, machine='board', record=False))[1]['run']
        doc = json.loads((self.folder / 'request.json').read_text(encoding='utf-8'))
        self.assertEqual((doc['machine'], doc['shown']['machine'], doc['shown']['picture']), ('board', 'The small board', 'stills'))
        self.starter.take()
        session = live_feed.LiveSession(self.live, 'session-2', strict=True)
        session.start('quests/main/opening')
        self.starter.state('running', session='session-2', machine='board')
        r = self.ask('/playtest/status.json')[1]['run']
        self.assertEqual((r['machine'], r['picture'], r['still']), ('The small board', 'stills', None))
        self.assertTrue(session.frame(data=live_feed.tiny_png()))
        first = self.ask('/playtest/status.json')[1]['run']['still']
        self.assertRegex(first, r'^[0-9a-f]+-[0-9a-f]+$')
        self.assertEqual(self.ask('/live/frame/session-2?v=' + first), (200, live_feed.tiny_png()))
        os.utime(self.live / 'session-2' / 'frame.png', (1, 1))
        self.assertNotEqual(self.ask('/playtest/status.json')[1]['run']['still'], first)          # a newer still is a new address
        self.starter.state('finished', session='session-2', machine='board', ended=time.time())
        self.assertTrue(self.ask('/playtest/status.json')[1]['run']['still'])                     # the last one stays
        self.assertEqual([(x['id'], x['machine']) for x in self.ask('/playtest/runs.json')[1]['runs']], [(run, 'The small board')])


class StopTests(ServerCase):
    def test_a_stop_is_written_only_for_the_run_that_is_waiting_or_running(self):
        self.ready()
        self.assertEqual(self.ask('/playtest/stop', {'run': 'pt-20260101-000000-0000'})[0], 409)          # nothing runs
        run = self.ask('/playtest/start', START)[1]['run']
        for body, want in (({'run': 'pt-20260101-000000-0000'}, 409), ({'run': '../x'}, 400), ({}, 400), ({'run': run, 'all': True}, 400)):
            self.assertEqual(self.ask('/playtest/stop', body)[0], want, body)
        self.assertNotIn('stop.json', self.names())
        self.starter.take()
        self.starter.state('running')
        self.assertFalse(self.ask('/playtest/status.json')[1]['run']['stop_asked'])
        self.assertEqual(self.ask('/playtest/stop', {'run': run}), (200, {'ok': True, 'run': run}))
        doc = json.loads((self.folder / 'stop.json').read_text(encoding='utf-8'))
        self.assertEqual((set(doc), doc['format'], doc['run']), ({'format', 'schema', 'run', 'at'}, 'amiwind-playtest-stop', run))
        self.assertTrue(self.ask('/playtest/status.json')[1]['run']['stop_asked'])
        self.assertEqual(self.ask('/playtest/stop', {'run': run})[0], 200)                               # asked again: the same stop
        self.assertEqual(json.loads((self.folder / 'stop.json').read_text(encoding='utf-8'))['at'], doc['at'])
        self.starter.state('stopped', why='stopped on the page', ended=time.time())
        self.assertEqual(self.ask('/playtest/stop', {'run': run})[0], 409)                               # it has ended


class RunTests(ServerCase):
    def test_a_run_through_every_state(self):
        S, status = self.starter, lambda: self.ask('/playtest/status.json')[1]
        self.ready()
        doc = status()
        self.assertEqual((doc['starter']['there'], doc['busy'], doc['run'], bool(doc['choices'])), (True, False, None, True))
        run = self.ask('/playtest/start', START)[1]['run']
        doc = status()
        self.assertEqual((doc['busy'], doc['run']['id'], doc['run']['state'], doc['run']['play'], doc['run']['lane']),
                         (True, run, 'asked', 'The opening', 'honest'))
        S.take()
        r = status()['run']
        self.assertEqual((r['state'], r['why'], r['play'], r['build'], r['record'], r['pace'], r['log'], r['recording']),
                         ('waiting', 'every emulator is in use', 'The opening', 'v9.9.9-dev1', True, START['pace'], None, None))
        S.state('starting')
        self.assertEqual(status()['run']['state'], 'starting')
        # the script and the step come from the session's live status until the starter says them itself
        session = live_feed.LiveSession(self.live, 'session-1', strict=True)
        session.start('quests/main/opening', steps=9)
        session.step(4, 'choose the class')
        session.result('the window is open')
        S.log('line one\nline two\nhalf')
        S.state('running', session='session-1', started=time.time())
        r = status()['run']
        self.assertEqual((r['state'], r['session'], r['script']['text'], r['step'], r['result']),
                         ('running', 'session-1', 'quests/main/opening', {'n': 4, 'of': 9, 'text': 'choose the class'}, 'the window is open'))
        S.state('running', session='session-1', started=time.time(), script={'n': 2, 'of': 5, 'text': 'quests/main/seyda'},
                macro='talk_to', step={'n': 1, 'of': 3, 'text': 'greet'})
        r = status()['run']
        self.assertEqual((r['script'], r['macro'], r['step']['text']), ({'n': 2, 'of': 5, 'text': 'quests/main/seyda'}, 'talk_to', 'greet'))
        # the log: whole lines, read on from where the last answer ended
        a = self.ask('/playtest/log/' + run)[1]
        self.assertEqual((a['text'], a['from'], a['next'], a['ended']), ('line one\nline two\n', 0, 18, False))
        S.log(' a line\nlast without its end')
        b = self.ask('/playtest/log/%s?from=%d' % (run, a['next']))[1]
        self.assertEqual(b['text'], 'half a line\n')
        (S.home() / 'recording.mp4').write_bytes(b'0123456789')
        S.state('finished', session='session-1', why='the opening was played to its end', started=time.time() - 90, ended=time.time())
        doc = status()
        r = doc['run']
        self.assertEqual((doc['busy'], r['state'], r['why'], r['recording'], r['stop_asked']),
                         (False, 'finished', 'the opening was played to its end', 10, False))
        c = self.ask('/playtest/log/%s?from=%d' % (run, b['next']))[1]
        self.assertEqual((c['text'], c['next'], c['ended']), ('last without its end', c['size'], True))
        whole = self.ask('/playtest/run/%s/game.log' % run)
        self.assertEqual((whole[0], whole[1]), (200, b'line one\nline two\nhalf a line\nlast without its end'))
        self.assertEqual(self.ask('/playtest/run/%s/recording' % run, headers={'Range': 'bytes=2-4'}), (206, b'234'))
        self.assertEqual(self.headers['Content-Type'], 'video/mp4')
        # a second run: the first stays in the list of earlier runs with its files
        time.sleep(1.1)                                                            # a run's id starts with its second
        second = self.ask('/playtest/start', dict(START, play='gym-doors', record=False, pace={'mode': 'fast', 'choice_pause_ms': 0}))[1]['run']
        S.take()
        S.state('failed', why='the emulator did not start', ended=time.time())
        rows = self.ask('/playtest/runs.json')[1]['runs']
        self.assertEqual([(x['id'], x['state'], x['play'], x['log'] is not None) for x in rows],
                         [(second, 'failed', 'Every door of the gym', False), (run, 'finished', 'The opening', True)])
        S.run = None
        S.state('idle')
        doc = status()
        self.assertEqual((doc['busy'], doc['run']), (False, None))

    def test_a_request_the_starter_would_not_start_ends_as_a_failed_run(self):
        self.ready()
        run = self.ask('/playtest/start', START)[1]['run']
        self.starter.take()
        self.starter.state('failed', why='it was asked for too long ago', ended=time.time())
        doc = self.ask('/playtest/status.json')[1]
        self.assertEqual((doc['busy'], doc['run']['id'], doc['run']['state']), (False, run, 'failed'))

    def test_a_long_log_starts_at_its_last_part_and_a_shorter_one_is_read_anew(self):
        self.ready()
        run = self.ask('/playtest/start', START)[1]['run']
        self.starter.take()
        self.starter.state('running')
        lines = ''.join('%06d the game says something\n' % n for n in range(6000))
        self.starter.log(lines)
        a = self.ask('/playtest/log/' + run)[1]
        self.assertGreater(a['from'], 0)
        self.assertRegex(a['text'], r'^\d{6} the game says something\n')           # from the beginning of a line
        self.assertEqual((a['next'], a['text'].splitlines()[-1][:6]), (len(lines), '005999'))
        got, at = '', 0
        while at < len(lines):
            b = self.ask('/playtest/log/%s?from=%d' % (run, at))[1]
            self.assertLessEqual(b['next'] - at, pf.LOG_PART)
            got, at = got + b['text'], b['next']
        self.assertEqual(got, lines)
        c = self.ask('/playtest/log/%s?from=%d' % (run, len(lines) + 5))[1]
        self.assertEqual((c['reset'], c['from']), (True, 0))
        self.assertEqual(self.ask('/playtest/log/%s?from=x' % run)[0], 400)

    def test_only_a_runs_own_files_are_served(self):
        self.ready()
        run = self.ask('/playtest/start', START)[1]['run']
        self.starter.take()
        secret = self.tmp / 'secret.txt'
        secret.write_text('secret', encoding='utf-8')
        (self.starter.home() / 'notes.txt').write_text('notes', encoding='utf-8')
        os.symlink(secret, self.starter.home() / 'game.log')
        os.symlink(self.tmp, self.folder / 'runs' / 'linked')
        for path in ('run/%s/game.log' % run, 'log/' + run, 'run/%s/recording' % run, 'run/%s/notes.txt' % run, 'run/%s/request.json' % run,
                     'run/%s/recording.mp4' % run, 'run/linked/secret.txt', 'run/linked/game.log', 'log/linked', 'run/nobody/game.log',
                     'log/%2e%2e', 'run/..%2f..%2fsecret/game.log', 'request.json', 'state.json', 'runs', ''):
            self.assertIn(self.ask('/playtest/' + path)[0], (400, 404), path)
        for method in ('PUT', 'DELETE'):
            self.assertEqual(self.ask('/playtest/start', START, method=method)[0], 501)


class SourceTests(unittest.TestCase):
    def test_the_server_part_starts_nothing_and_removes_nothing(self):
        text = (ROOT / 'tools' / 'playtest_folder.py').read_text(encoding='utf-8')
        for word in ('subprocess', 'os.system', 'Popen', 'unlink', 'os.remove', 'rmtree', 'rmdir', 'shutil', 'eval(', 'exec('):
            self.assertNotIn(word, text)

    def test_the_docs_name_what_the_module_uses(self):
        doc = (ROOT / 'docs' / 'PLAYTEST_PAGE.md').read_text(encoding='utf-8')
        for word in list(pf.FORMATS) + list(pf.FORMATS.values()) + list(pf.STATES) + list(pf.RECORDINGS) + list(pf.LANES) + [
                pf.LOG, '`machines`', 'This computer', '`stills`', '--playtest DIR', 'choice_pause_ms', 'good_for_s', '/playtest/start', '/playtest/stop']:
            self.assertIn('%s' % word, doc)
        self.assertIn('%d seconds' % pf.BEAT_FRESH_S, doc)
        self.assertIn('0 to %d' % pf.PAUSE_MS[1], doc)


class PageTests(unittest.TestCase):
    def setUp(self):
        self.html = (KIT / 'playtest.html').read_text(encoding='utf-8')

    def test_the_parts_of_the_page(self):
        html = self.html
        for needle in ("AmiWindToolkitHeader.mount('Playtest')", '<label for="machine">Run on</label>', '<label for="build">', '<label for="play">', 'id="record"',
                       'value="fast"', 'value="human" checked', 'value="longer"', 'type="range" id="pause" min="0" max="10"',
                       'comes on top of the pause, by the length of the text', 'id="follow" checked', 'id="log" tabindex="0"',
                       'id="stop-yes"', 'id="r-script"', 'id="r-step"', "'live.html?session='", '/playtest/status.json',
                       '@media (max-width:860px)', 'name="viewport"', ':focus-visible',
                       '<script src="header.js"></script>', '<script src="auto-refresh.js"></script>'):
            self.assertIn(needle, html)
        self.assertLess(html.index('id="r-script"'), html.index('id="r-step"'))     # the script by name above the step
        self.assertIsNone(re.search(r'(src|href)\s*=\s*["\']?(https?:)?//', html))  # nothing from outside this server
        self.assertIsNone(re.search(r'\b[A-Z]:[\\/]', html))
        self.assertEqual(html.count('method:'), 1)                                  # one way to send, used for two addresses
        self.assertEqual(sorted(set(re.findall(r"post\('([^']+)'", html))), ['/playtest/start', '/playtest/stop'])
        self.assertNotIn('/live/video', html)                                       # the player is the Live Feed's own

    def test_the_page_has_the_live_pages_colours_and_no_light_set(self):
        """The Toolkit's dark blue: the same variables as the Live page, every colour one the Live page has too, and
        nothing that turns the page light with the computer's own setting."""
        def style(html):
            return html[html.index('<style>'):html.index('</style>')]
        mine, live = style(self.html), style((KIT / 'live.html').read_text(encoding='utf-8'))
        self.assertEqual(re.search(r':root\{[^}]*\}', mine).group(0), re.search(r':root\{[^}]*\}', live).group(0))
        self.assertNotIn('prefers-color-scheme', self.html)
        colours = lambda css: set(c.lower() for c in re.findall(r'(?<=[: (])#[0-9a-fA-F]{3,8}(?=[;,)} ])', css))  # noqa: E731
        self.assertEqual(colours(mine) - colours(live), set())
        self.assertNotRegex(mine, r'\b(white(?!-)|rgba?|hsla?)\b')
        self.assertIn('body{margin:0;background:var(--bg);color:var(--ink)', mine)
        self.assertIn('html{color-scheme:dark}', mine)                               # lists, ticks and scroll bars dark too
        self.assertRegex(mine, r'#log\{[^}]*background:var\(--bg\)')
        self.assertRegex(mine, r'button,select\{background:#203346;color:var\(--ink\);border:1px solid #456')

    def test_the_live_feed_shows_one_session_alone(self):
        live = (KIT / 'live.html').read_text(encoding='utf-8')
        self.assertIn("classList.add('only')", live)
        self.assertIn('if (ONLY) showOnly();', live)
        self.assertRegex(live, r'function closeViewer\(\) \{\n  if \(ONLY\) return;')

    def node(self, code):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        r = subprocess.run([node, '-e', code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_the_page_functions(self):
        html = self.html
        part = html[html.index("// ---- the page's own text"):html.index("// ---- end of the page's own text")]
        got = self.node(part + r'''
const starter = {there: true, seen_s: 1}, run = {id: 'pt-1', play: 'A <b>', build: 'dev', lane: 'honest', state: 'running', record: true,
  pace: {mode: 'human', choice_pause_ms: 3000}, started: 1000, ended: null, why: '', log: 5, recording: null};
const there = Object.assign({}, run, {machine: 'The <board>'});
const done = Object.assign({}, run, {state: 'finished', ended: 1090, recording: 9, why: 'played <to> the end'});
console.log(JSON.stringify({
  paces: [paceOf('fast', 8, 3000), paceOf('human', 8, 3000), paceOf('longer', '7.5', 3000), paceOf('longer', 0, 3000)],
  human: humanText(3000), pace: [paceText(run.pace), paceText({mode: 'fast'}), paceText({mode: 'human', choice_pause_ms: 0})],
  about: aboutText({lane: 'honest', minutes: 12, script: 'quests/main/opening', about: ''}), none: aboutText({lane: 'assisted', minutes: null}),
  plays: playsHtml([{id: 'a', label: 'A <1>', group: 'Main', lane: 'honest'}, {id: 'b', label: 'B', group: '', lane: 'assisted'}, {id: 'c', label: 'C', group: 'Main', lane: 'honest'}]),
  script: counted('Script', {n: 2, of: 5, text: 'x/y'}), step: counted('Step', {n: null, of: null, text: 'go'}), nostep: counted('Step', null),
  busy: headline({starter, busy: true, run}), free: headline({starter, busy: false, run: done}), dead: headline({starter: {there: false}, busy: false}),
  noFolder: noteFor({folder: false, make: 'CMD'}, null), quiet: noteFor({folder: true}, {starter: {there: false, seen_s: 75}, busy: false}),
  fine: noteFor({folder: true}, {starter, busy: false}), facts: factsText(run, 1030), where: [factsText(there, 1030, true), factsText(there, 1030, false), rowHtml(there, true)], asked: whyText({state: 'asked'}),
  row: rowHtml(done), bottom: [atBottom(976, 500, 1480), atBottom(900, 500, 1480)]}));
''')
        self.assertEqual(got['paces'], [{'mode': 'fast', 'choice_pause_ms': 0}, {'mode': 'human', 'choice_pause_ms': 3000},
                                        {'mode': 'human', 'choice_pause_ms': 7500}, {'mode': 'human', 'choice_pause_ms': 0}])
        self.assertIn('pauses 3 s before each choice', got['human'])
        self.assertEqual(got['pace'], ['human view, 3 s before each choice', 'fast', 'human view, no extra pause'])
        self.assertEqual(got['about'], 'plays only as a player can · about 12 min at the fast pace · quests/main/opening')
        self.assertEqual(got['none'], 'uses debug help on the way · length not known')
        self.assertEqual(got['plays'], '<optgroup label="Main"><option value="a">A &lt;1&gt; (honest)</option><option value="c">C (honest)</option></optgroup>'
                                       '<optgroup label="Other"><option value="b">B (assisted)</option></optgroup>')
        self.assertEqual((got['script'], got['step'], got['nostep']), ('Script 2 of 5: x/y', 'Step: go', ''))
        self.assertEqual(got['busy'], 'One playtest at a time: A <b> is running.')            # shown as text, never as markup
        self.assertEqual((got['free'], got['dead']), ('Ready to start a playtest.', 'No starter is running.'))
        self.assertIn('No starter is set up here', got['noFolder'][0])
        self.assertEqual(got['noFolder'][1], 'CMD')
        self.assertEqual(got['quiet'][0], 'The starter has not been heard from for 1 min 15 s: nothing can be started until it runs.')
        self.assertIsNone(got['fine'])
        self.assertTrue(got['facts'].startswith('dev · human view, 3 s before each choice · recorded · started '))
        self.assertTrue(got['facts'].endswith(', 30 s so far'))
        self.assertTrue(got['where'][0].startswith('dev · on The <board> · human view'))
        self.assertNotIn('board', got['where'][1])                                            # one machine: not said
        self.assertIn('on The &lt;board&gt;', got['where'][2])
        self.assertEqual(got['asked'], 'Waiting for the starter to take it.')
        self.assertIn('played &lt;to&gt; the end', got['row'])
        self.assertIn('href="/playtest/run/pt-1/game.log"', got['row'])
        self.assertIn('href="/playtest/run/pt-1/recording"', got['row'])
        self.assertEqual(got['bottom'], [True, False])

    # The whole page script on a small stand-in document: what is shown and sent while a run is asked for, plays and ends.
    STAND_IN = r'''
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8'), all = {};
function el(id) {
  const e = {id, dataset: {}, listeners: {}, _text: '', innerHTML: '', className: '', value: '', checked: false, src: '', href: '',
    disabled: false, kids: [], scrollTop: 0, clientHeight: 100, classes: new Set(),
    get textContent() { return this._text + this.kids.map(k => k.text).join(''); }, set textContent(t) { this._text = t; this.kids = []; },
    get scrollHeight() { return 100 + 20 * this.textContent.split('\n').length; },
    appendChild(k) { k.remove = () => { this.kids = this.kids.filter(x => x !== k); }; this.kids.push(k); },
    classList: {toggle(c, on) { if (on) e.classes.add(c); else e.classes.delete(c); }}, removeAttribute(n) { this[n] = ''; }, focus() {},
    addEventListener(t, f) { this.listeners[t] = f; }};
  e.hidden = new RegExp('id="' + id + '"[^>]*\\shidden[\\s>]').test(html);
  return e;
}
const radios = ['fast', 'human', 'longer'].map(value => ({value, checked: value === 'human'}));
global.window = {AmiWindToolkitHeader: {mount() {}}, addEventListener() {}};
global.location = {protocol: 'http:', search: ''};
global.localStorage = {getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }};
global.document = {getElementById: id => all[id] = all[id] || el(id), createTextNode: text => ({text}),
  querySelector: q => q.includes(':checked') ? radios.find(r => r.checked) : radios.find(r => q.includes('value=' + r.value))};
all.follow = el('follow'); all.follow.checked = true; all.pause = el('pause'); all.pause.value = '8';
let round = null; const posts = [], waits = [];
global.setTimeout = (f, ms) => { waits.push(ms); round = f; };
const serve = {'/playtest/config.json': {ok: true, folder: true, pause_ms: [0, 10000], human_ms: 3000}, '/playtest/runs.json': {ok: true, runs: []},
  '/playtest/choices.json': {ok: true, errors: [], machines: [{id: 'local', label: 'This computer', picture: 'video'}], builds: [{id: 'dev-1', label: 'dev1'}], plays: [{id: 'opening', label: 'The opening', group: 'Main', lane: 'honest', minutes: 12}]}};
const base = {ok: true, now: 1000, starter: {there: true, seen_s: 1}, busy: false, run: null, choices: 'v1'};
global.fetch = async (path, o) => {
  if (o.method) { posts.push([path, JSON.parse(o.body), o.headers['Content-Type']]); return {json: async () => ({ok: true, run: 'pt-1'})}; }
  if (!(path in serve)) throw new Error('not served: ' + path);
  return {json: async () => serve[path]};
};
const settle = async () => { for (let i = 0; i < 60; i++) await new Promise(r => setImmediate(r)); };
const next = async () => { const f = round; round = null; f(); await settle(); };
const run = more => Object.assign({id: 'pt-1', play: 'The opening', build: 'dev1', lane: 'honest', record: true, pace: {mode: 'human', choice_pause_ms: 8000},
  state: 'asked', session: null, script: null, macro: '', step: null, why: '', started: null, ended: null, log: null, recording: null, stop_asked: false}, more);
const at = id => document.getElementById(id);
const seen = () => ({ machine: !at('machine-row').hidden, record: !at('record-row').hidden, still: at('still').hidden ? '' : at('still').src, form: !at('start').hidden, go: !at('go').disabled, run: !at('run').hidden, status: at('status').textContent, state: at('r-state').textContent,
  script: at('r-script').innerHTML, step: at('r-step').textContent, feed: at('feed').hidden ? '' : at('feed').src, rec: at('rec').hidden ? '' : at('rec').src,
  log: at('log').textContent, stop: !at('stopbox').hidden, why: at('r-why').textContent, sure: !at('sure').hidden});
(async () => {
  const out = {};
  serve['/playtest/status.json'] = base;
  (0, eval)(html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>')).replace(/^const /gm, 'var '));
  await settle();
  out.idle = seen();
  all.build.value = 'dev-1'; all.play.value = 'opening'; all.record.checked = true; radios.forEach(r => { r.checked = r.value === 'longer'; });
  all.start.listeners.input(); out.slider = [all.slider.hidden, all['pause-out'].textContent];
  serve['/playtest/status.json'] = Object.assign({}, base, {busy: true, run: run({})});
  await all.start.listeners.submit({preventDefault() {}}); await settle();
  out.asked = seen();
  serve['/playtest/log/pt-1'] = {ok: true, from: 0, next: 4, size: 6, text: 'one\n', reset: false, ended: false};
  serve['/playtest/log/pt-1?from=4'] = {ok: true, from: 4, next: 4, size: 6, text: '', reset: false, ended: false};
  serve['/playtest/status.json'] = Object.assign({}, base, {busy: true, run: run({state: 'running', started: 990, session: 's-1', log: 6,
    script: {n: 2, of: 5, text: 'quests/main/<seyda>'}, step: {n: 3, of: 9, text: 'greet'}})});
  await next(); out.running = seen();
  // the log's box changes its size (a turned phone): the place moves, and following holds
  all.log.clientHeight = 60; all.log.scrollTop = 0; all.log.listeners.scroll(); out.resized = [all.follow.checked, all.log.scrollTop > 0];
  all.log.scrollTop = 0; all.log.listeners.scroll(); out.let_go = all.follow.checked;
  serve['/playtest/log/pt-1?from=4'] = {ok: true, from: 4, next: 8, size: 8, text: 'two\n', reset: false, ended: false};
  serve['/playtest/log/pt-1?from=8'] = {ok: true, from: 8, next: 8, size: 8, text: '', reset: false, ended: true};
  await next(); out.kept_place = [all.log.textContent, all.log.scrollTop];
  all.follow.checked = true; all.follow.listeners.change(); out.back = all.log.scrollTop > 0;
  all.stop.onclick(); out.stop_asks = seen().sure; out.before_yes = posts.length;
  await all['stop-yes'].onclick(); await settle();
  serve['/playtest/status.json'] = Object.assign({}, base, {run: run({state: 'stopped', why: 'stopped on the page', started: 990, ended: 999, session: 's-1', log: 8, recording: 9})});
  await next(); out.ended = seen(); out.posts = posts.slice(); out.wait = waits[0];
  // more than one machine: the choice shows; one with stills offers no recording and shows its newest still
  serve['/playtest/choices.json'] = Object.assign({}, serve['/playtest/choices.json'], {machines: [{id: 'local', label: 'This computer', picture: 'video'}, {id: 'board', label: 'Board', picture: 'stills'}]});
  serve['/playtest/status.json'] = Object.assign({}, base, {choices: 'v2'});
  await next(); out.two = seen();
  at('machine').value = 'board'; at('start').listeners.input(); out.board = [seen(), at('machine-text').textContent];
  serve['/playtest/status.json'] = Object.assign({}, base, {choices: 'v2', busy: true, run: run({id: 'pt-2', state: 'running', session: 's-2', machine: 'Board', picture: 'stills', still: 'a-1', record: false, started: 990})});
  await at('start').listeners.submit({preventDefault() {}}); await settle();
  out.on_board = [seen(), at('r-facts').textContent, posts[posts.length - 1][1]];
  serve['/playtest/status.json'].run.still = 'b-2'; await next(); out.next_still = at('still').src;
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
'''

    def test_the_page_from_the_form_to_the_result(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        r = subprocess.run([node, '-e', self.STAND_IN, str(KIT / 'playtest.html')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        idle, asked, running, ended = got['idle'], got['asked'], got['running'], got['ended']
        self.assertEqual((idle['form'], idle['go'], idle['run'], idle['status']), (True, True, False, 'Ready to start a playtest.'))
        self.assertEqual(got['slider'], [False, '8 s'])
        self.assertEqual((idle['machine'], idle['record']), (False, True))            # one machine: nothing to choose
        self.assertEqual(got['posts'], [['/playtest/start', {'machine': 'local', 'build': 'dev-1', 'play': 'opening', 'record': True,
                                                             'pace': {'mode': 'human', 'choice_pause_ms': 8000}}, 'application/json'],
                                        ['/playtest/stop', {'run': 'pt-1'}, 'application/json']])
        # one at a time: while a run is asked for or plays, the form is closed and the page names the run
        self.assertEqual((asked['form'], asked['run'], asked['state'], asked['stop']), (False, True, 'asked for', True))
        self.assertEqual(asked['status'], 'One playtest at a time: The opening is asked for.')
        self.assertEqual((running['form'], running['state'], running['feed'], running['log']), (False, 'running', 'live.html?session=s-1', 'one\n'))
        self.assertEqual((running['script'], running['step']), ('<b>Script 2 of 5: quests/main/&lt;seyda&gt;</b>', 'Step 3 of 9: greet'))
        self.assertEqual(got['resized'], [True, True])
        self.assertFalse(got['let_go'])                                              # scrolled up: following stops
        self.assertEqual(got['kept_place'], ['one\ntwo\n', 0])                       # new lines come, the place stays
        self.assertTrue(got['back'])
        self.assertEqual((got['stop_asks'], got['before_yes']), (True, 1))           # Stop asks once before it is sent
        self.assertEqual((ended['form'], ended['state'], ended['why'], ended['stop'], ended['feed'], ended['rec']),
                         (True, 'stopped', 'stopped on the page', False, '', '/playtest/run/pt-1/recording'))
        self.assertGreaterEqual(got['wait'], 1000)
        self.assertEqual((got['two']['machine'], got['two']['record']), (True, True))
        board, text = got['board']
        self.assertEqual((board['machine'], board['record'], text), (True, False, 'Shows its newest still and the game log; nothing is recorded.'))
        board, facts, asked = got['on_board']
        self.assertEqual((asked['machine'], asked['record']), ('board', False))       # the tick left from before does not count
        self.assertEqual((board['still'], board['feed'], board['rec']), ('/live/frame/s-2?v=a-1', '', ''))
        self.assertIn('on Board', facts)
        self.assertEqual(got['next_still'], '/live/frame/s-2?v=b-2')


class ListTests(unittest.TestCase):
    def test_the_page_is_in_every_list(self):
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('tools/playtest_folder.py', 'amiwind-toolkit/playtest.html', 'docs/PLAYTEST_PAGE.md', 'tests/test_toolkit_playtest.py'):
            self.assertIn(name, listed)
        index = (KIT / 'index.html').read_text(encoding='utf-8')
        self.assertRegex(index, r'id="tab-live"[^>]*>Live Feed</button>\s*<button role="tab" id="tab-playtest"[^>]*>Playtest</button>')
        self.assertIn("playtest: [playtestFrame, 'playtest.html']", index)
        self.assertIn("['Playtest', 'playtest.html', 'playtest']", (KIT / 'header.js').read_text(encoding='utf-8'))

    def test_the_server_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'toolkit_serve.py'), '--playtest', str(Path(tmp) / 'nowhere')],
                               capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn('--playtest wants an existing folder', r.stderr)


if __name__ == '__main__':
    unittest.main()
