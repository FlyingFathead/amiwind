# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Live Feed (TOOLKIT-LIVE-TEST-VIEW-73): the live format (config/schemas/amiwind-live-1.json,
docs/LIVE_FEED.md), its writer and reader tools/live_feed.py, the /live/ endpoints of tools/toolkit_serve.py, and the page
amiwind-toolkit/live.html. A fixture live folder holds two running sessions and one that ended; a picture caught half
written is never served."""
import errno
import http.client
import io
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import gallery_index  # noqa: E402
import live_feed  # noqa: E402
import toolkit_serve  # noqa: E402

KIT = ROOT / 'amiwind-toolkit'
PNG = live_feed.tiny_png()
JPEG = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00' + bytes(range(200)) + b'\xff\xd9'


def quiet(fn, *args, **kw):
    with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
        rc = fn(*args, **kw)
    return rc, out.getvalue(), err.getvalue()


def naming(token, fmt=repr):
    """The command-line options that name the run TOKEN (bound(), incarnation()): its run id, start time and start id."""
    return (['--expect-run', token[0], '--expect-started', fmt(token[1])]
            + (['--expect-start-id', token[2]] if len(token) > 2 else []))


def make_fixture(live, now=None):
    """Two running sessions (one with a picture and a place, one without a picture yet) and one that passed; the stall
    and age checks move the clock instead of waiting."""
    a = live_feed.LiveSession(live, 'run-a', strict=True)
    a.start('gym/open-every-door', who='tester', title='Every door of the gym opens', steps=4, stall_after=30)
    a.step(2, 'walk to the north door')
    a.result('door 1 opened')
    a.where(map='gym', space='interior', cell='Test Gym', local='10 20 30', facing=90, tilt=-5)
    a.frame(data=PNG)
    b = live_feed.LiveSession(live, 'run-b', strict=True)
    b.start('journey/seyda-neen', steps=12)
    c = live_feed.LiveSession(live, 'run-c', strict=True)
    c.start('gym/lockpick', run='lockpick-run')
    c.step(1, 'pick the chest')
    c.frame(data=JPEG)
    c.finish('passed', 'the chest opened')
    return a, b, c


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def status(self, session='s1'):
        return json.loads((self.live / session / 'status.json').read_text(encoding='utf-8'))

    def test_every_update_writes_the_whole_status_with_its_time(self):
        s = live_feed.LiveSession(self.live, 's1', strict=True)
        self.assertTrue(s.start('gym/doors', steps=3, version='0.0.74-test', commit='abc1234', why={'todo': ['MY-ITEM-1']}))
        first = self.status()
        self.assertEqual(live_feed.status_problems(first, 's1'), [])
        self.assertEqual((first['state'], first['run'], first['seq'], first['step']), ('running', 's1', 1, {'n': 0, 'of': 3, 'text': ''}))
        self.assertEqual(first['why'], {'todo': ['MY-ITEM-1']})
        s.step(1, 'walk\nto the door\t now')
        s.result('door opened')
        s.where(map='gym', local=[1, 2, 3], facing=45)
        s.where(tilt=-10, cell='Test Gym')                                      # merged over the place known so far
        doc = self.status()
        self.assertEqual(doc['step'], {'n': 1, 'of': 3, 'text': 'walk to the door now'})   # one line
        self.assertEqual(doc['result'], 'door opened')
        self.assertEqual(doc['where'], {'map': 'gym', 'local': [1.0, 2.0, 3.0], 'facing': 45.0, 'tilt': -10.0, 'cell': 'Test Gym'})
        self.assertEqual(doc['seq'], 5)
        self.assertGreaterEqual(doc['updated'], doc['started'])
        self.assertEqual([x['text'] for x in doc['recent']],
                         ['started: gym/doors', 'step 1 of 3: walk to the door now', 'result: door opened'])
        for _ in range(30):
            s.step(2, 'x' * 1000)
        doc = self.status()
        self.assertEqual(len(doc['recent']), live_feed.RECENT)
        self.assertEqual(len(doc['step']['text']), live_feed.TEXT_MAX['text'])
        # no temporary file is left beside it
        self.assertEqual(sorted(p.name for p in (self.live / 's1').iterdir()), ['status.json'])

    def test_a_stalled_session_runs_again_when_it_moves_on(self):
        s = live_feed.LiveSession(self.live, 's1', strict=True)
        s.start('gym/doors')
        s.stalled('waiting for the door to open')
        self.assertEqual((self.status()['state'], self.status()['result']), ('stalled', 'waiting for the door to open'))
        s.step(3, 'next door')
        self.assertEqual(self.status()['state'], 'running')

    def test_wrong_ids_states_and_an_unstarted_session_are_refused(self):
        for bad in ('../x', '.hidden', 'a/b', 'a b', '', 'x' * 82, None):
            with self.assertRaises(live_feed.Refused):
                live_feed.LiveSession(self.live, bad)
        s = live_feed.LiveSession(self.live, 'not-started')
        with self.assertRaises(live_feed.Refused):
            s.step(1, 'x')
        with self.assertRaises(live_feed.Refused):
            s.start('')
        with self.assertRaises(live_feed.Refused):
            s.start('m', stall_after=0)
        s.start('m')
        with self.assertRaises(live_feed.Refused):
            s.finish('stalled')
        with self.assertRaises(live_feed.Refused):
            s.where(planet='mars')
        with self.assertRaises(live_feed.Refused):
            s.where(space='outdoors')

    def test_a_picture_is_written_whole_by_its_content_and_a_half_one_never(self):
        s = live_feed.LiveSession(self.live, 's1', strict=True)
        s.start('m')
        self.assertTrue(s.frame(data=PNG))
        self.assertEqual((self.live / 's1' / 'frame.png').read_bytes(), PNG)
        src = self.tmp / 'shot.jpg'
        src.write_bytes(JPEG)
        self.assertTrue(s.frame(path=src))
        self.assertEqual((self.live / 's1' / 'frame.jpg').read_bytes(), JPEG)
        self.assertTrue(src.exists())                                          # the harness's own file is left as it is
        for half in (PNG[:-4], JPEG[:-2], b'', b'GIF89a', PNG[:20]):
            with self.assertRaises(live_feed.Refused):
                s.frame(data=half)
        loose = live_feed.LiveSession(self.live, 's1')
        with redirect_stderr(io.StringIO()) as err:
            self.assertFalse(loose.frame(data=PNG[:-4]))
        self.assertIn('the picture not written', err.getvalue())
        self.assertEqual(sorted(p.name for p in (self.live / 's1').iterdir()), ['frame.jpg', 'frame.png', 'status.json'])
        self.assertEqual(live_feed.whole_picture(JPEG + b'\x00\x00'), 'image/jpeg')        # padded JPEG ends count

    def test_a_write_that_fails_does_not_stop_the_run_unless_strict(self):
        s = live_feed.LiveSession(self.live, 's1')
        s.start('m')
        (self.live / 's1' / 'status.json').unlink()
        (self.live / 's1').rmdir()
        (self.live / 's1').write_text('a file where the folder was', encoding='utf-8')
        with redirect_stderr(io.StringIO()) as err:
            self.assertFalse(s.step(1, 'a'))
            self.assertFalse(s.step(2, 'b'))
        self.assertEqual(err.getvalue().count('not written'), 1)                # said once
        self.assertIsNotNone(s.last_error)
        strict = live_feed.LiveSession(self.live, 's1', strict=True)
        with self.assertRaises(OSError):
            strict.start('m')                       # the write itself fails
        with self.assertRaisesRegex(live_feed.Refused, 'was not written'):
            strict.step(3, 'c')                     # its start was not written: it writes nothing, to no run
        named = live_feed.LiveSession(self.live, 's1', strict=True, expect=s.bound())
        with self.assertRaisesRegex(live_feed.Refused, 'cannot be read'):
            named.step(3, 'c')                      # bound to a run whose status is gone: nothing is written

    def test_the_command_line(self):
        live = str(self.live)
        rc, out, err = quiet(live_feed.main, ['start', '--live', live, '--session', 'cli-1', '--macro', 'gym/doors', '--steps', '2',
                                              '--who', 'tester', '--why-todo', 'MY-ITEM-1'])
        self.assertEqual(rc, 0, err)
        self.assertEqual(quiet(live_feed.main, ['step', '--live', live, '--session', 'cli-1', '--n', '1', '--text', 'go'])[0], 0)
        self.assertEqual(quiet(live_feed.main, ['result', '--live', live, '--session', 'cli-1', '--text', 'went'])[0], 0)
        self.assertEqual(quiet(live_feed.main, ['where', '--live', live, '--session', 'cli-1', '--map', 'gym', '--local', '1 2 3',
                                                '--global', '4 5 6', '--facing', '90', '--tilt', '-5'])[0], 0)
        shot = self.tmp / 'shot.png'
        shot.write_bytes(PNG)
        self.assertEqual(quiet(live_feed.main, ['frame', '--live', live, '--session', 'cli-1', '--file', str(shot)])[0], 0)
        doc = self.status('cli-1')
        self.assertEqual((doc['macro'], doc['who'], doc['step']['n'], doc['result'], doc['where']['global']),
                         ('gym/doors', 'tester', 1, 'went', [4.0, 5.0, 6.0]))
        rc, out, _ = quiet(live_feed.main, ['list', '--live', live])
        self.assertEqual(rc, 0)
        self.assertRegex(out, r'cli-1\s+running .*gym/doors\s+step 1: go\s+\| went')
        rc, out, _ = quiet(live_feed.main, ['list', '--live', live, '--json'])
        self.assertEqual(json.loads(out)['sessions'][0]['id'], 'cli-1')
        # refusals exit 2; a picture that is not whole is said and the run goes on, or exit 2 with --strict
        self.assertEqual(quiet(live_feed.main, ['step', '--live', live, '--session', '../x', '--n', '1', '--text', 'x'])[0], 2)
        self.assertEqual(quiet(live_feed.main, ['step', '--live', live, '--session', 'never', '--n', '1', '--text', 'x'])[0], 2)
        bad = self.tmp / 'bad.png'
        bad.write_bytes(PNG[:-4])
        rc, _, err = quiet(live_feed.main, ['frame', '--live', live, '--session', 'cli-1', '--file', str(bad)])
        self.assertEqual(rc, 0)
        self.assertIn('not a whole PNG or JPEG', err)
        self.assertEqual(quiet(live_feed.main, ['frame', '--live', live, '--session', 'cli-1', '--file', str(bad), '--strict'])[0], 2)
        # one write for a step, its result and the place (a shell harness's one call per step); empty place options
        # (a value the harness could not read) are passed over
        seq = self.status('cli-1')['seq']
        rc, _, err = quiet(live_feed.main, ['update', '--live', live, '--session', 'cli-1', '--n', '2', '--text', 'turn',
                                            '--result', 'turned', '--map', 'gym2', '--local', '', '--facing', '180', '--tilt', ''])
        self.assertEqual(rc, 0, err)
        doc = self.status('cli-1')
        self.assertEqual((doc['seq'], doc['step'], doc['result'], doc['where']['map'], doc['where']['local'], doc['where']['facing']),
                         (seq + 1, {'n': 2, 'of': 2, 'text': 'turn'}, 'turned', 'gym2', [1.0, 2.0, 3.0], 180.0))
        self.assertEqual(quiet(live_feed.main, ['update', '--live', live, '--session', 'cli-1', '--text', 'no number'])[0], 2)
        self.assertEqual(quiet(live_feed.main, ['update', '--live', live, '--session', 'cli-1', '--facing', 'east'])[0], 2)
        doc = self.status('cli-1')
        named = naming(live_feed.incarnation(doc))     # the end names its run
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', live, '--session', 'cli-1', '--state', 'failed', '--text',
                                            'door stuck'] + named)
        self.assertEqual(rc, 0)
        self.assertEqual((self.status('cli-1')['state'], self.status('cli-1')['result']), ('failed', 'door stuck'))
        ended = self.status('cli-1')['ended']
        self.assertIsNotNone(ended)
        # finished again where the gallery is (the final verdict): the first end time stays, the line is not repeated
        time.sleep(0.01)
        self.assertEqual(quiet(live_feed.main, ['finish', '--live', live, '--session', 'cli-1', '--state', 'failed'] + named)[0], 0)
        doc = self.status('cli-1')
        self.assertEqual((doc['ended'], doc['result'], [x['text'] for x in doc['recent']].count('failed: door stuck')),
                         (ended, 'door stuck', 1))

    def test_the_self_test(self):
        self.assertGreaterEqual(live_feed.self_test(), 10)

    def test_the_writer_runs_alone_beside_a_session(self):
        # an emulator container has no checkout: the one file copied beside the session writes everything but the
        # gallery hand-off (which runs where the gallery is)
        alone = self.tmp / 'alone'
        alone.mkdir()
        shutil.copyfile(ROOT / 'tools' / 'live_feed.py', alone / 'live_feed.py')
        shot = self.tmp / 'shot.png'
        shot.write_bytes(PNG)
        live = str(self.live)

        def run(*args):
            return subprocess.run([sys.executable, '-I', '-B', str(alone / 'live_feed.py')] + list(args) + ['--live', live, '--session', 'solo'],
                                  capture_output=True, text=True, cwd=str(alone), timeout=60)
        r = run('start', '--macro', 'gym/doors', '--steps', '2', '--version', '0.0.74-test', '--why-todo', 'MY-ITEM-1',
                '--print-run')
        self.assertEqual((r.returncode, r.stderr), (0, ''))
        named = tuple(naming(r.stdout.split(), str))         # the run's id, start time and start id, for the calls that name it
        for args in (('step', '--n', '1', '--text', 'go'), ('result', '--text', 'went'),
                     ('where', '--map', 'gym', '--space', 'interior', '--local', '1 2 3', '--facing', '90', '--tilt', '-5'),
                     ('frame', '--file', str(shot)), ('stalled', '--text', 'waits') + named,
                     ('finish', '--state', 'passed', '--text', 'done') + named):
            r = run(*args)
            self.assertEqual((r.returncode, r.stderr), (0, ''), args)
        doc = self.status('solo')
        self.assertEqual((doc['state'], doc['result'], doc['where']['local'], doc['why']), ('passed', 'done', [1.0, 2.0, 3.0], {'todo': ['MY-ITEM-1']}))
        self.assertEqual((self.live / 'solo' / 'frame.png').read_bytes(), PNG)

    def test_the_place_and_the_reason_follow_the_gallery_rules(self):
        # the writer keeps its own copy of the gallery's place and reason rules (it runs alone): the two stay the same
        for name in ('WHERE_TEXT', 'WHERE_NUM', 'WHERE_XYZ', 'SPACES'):
            self.assertEqual(getattr(live_feed, name), getattr(gallery_index, name), name)
        self.assertEqual(live_feed.ITEM_RE.pattern, gallery_index.ITEM_RE.pattern)
        places = ({'map': 'gym', 'local': '1, 2.345 3', 'global': [1, 2, 3], 'facing': '90.06', 'tilt': -5, 'cell': 'x' * 500,
                   'space': 'interior', 'clicked': 'ref 12', 'none': ''},
                  {'space': 'outdoors'}, {'local': '1 2'}, {'facing': 'east'}, {'planet': 'mars'}, 'gym')
        whys = ({'todo': 'A-1, B-2', 'register': ['C-3'], 'note': 'n'}, {'todo': ['not an id!']}, {'other': 1}, ['x'])
        for clean, ours, theirs in (('where', live_feed._clean_where, gallery_index.clean_where),
                                    ('why', live_feed._clean_why, gallery_index.clean_why)):
            for value in (places if clean == 'where' else whys):
                try:
                    want = ('ok', theirs(value))
                except gallery_index.Refused as e:
                    want = ('refused', str(e))
                try:
                    got = ('ok', ours(value))
                except live_feed.Refused as e:
                    got = ('refused', str(e))
                self.assertEqual(got, want, (clean, value))


class ListingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()
        self.a, self.b, self.c = make_fixture(self.live)

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_two_running_and_one_ended_in_a_stable_order(self):
        doc = live_feed.list_sessions(self.live)
        self.assertTrue(doc['ok'])
        self.assertEqual((doc['format'], doc['schema']), ('amiwind-live-list', 1))
        self.assertEqual([r['id'] for r in doc['sessions']], ['run-a', 'run-b', 'run-c'])
        self.assertEqual([r['shown'] for r in doc['sessions']], ['running', 'running', 'passed'])
        self.assertEqual(doc['counts'], {'running': 2, 'passed': 1, 'failed': 0, 'stalled': 0})
        a, b, c = doc['sessions']
        self.assertEqual((a['macro'], a['step'], a['result'], a['who']),
                         ('gym/open-every-door', {'n': 2, 'of': 4, 'text': 'walk to the north door'}, 'door 1 opened', 'tester'))
        self.assertEqual(a['where']['cell'], 'Test Gym')
        self.assertEqual(a['frame']['name'], 'frame.png')
        self.assertNotIn('frame', b)
        self.assertEqual((c['run'], c['result'], c['frame']['name']), ('lockpick-run', 'the chest opened', 'frame.jpg'))
        self.assertIsNotNone(c['ended'])
        self.assertEqual(doc['errors'], [])
        # a new update moves a session's picture version, never its place in the grid
        v = a['frame']['v']
        time.sleep(0.01)
        self.a.frame(data=live_feed.tiny_png(rgb=(1, 2, 3)))
        again = live_feed.list_sessions(self.live)
        self.assertEqual([r['id'] for r in again['sessions']], ['run-a', 'run-b', 'run-c'])
        self.assertNotEqual(again['sessions'][0]['frame']['v'], v)

    def test_a_session_that_does_not_move_is_shown_stalled(self):
        now = time.time()
        doc = live_feed.list_sessions(self.live, now=now + 31)                 # run-a stalls after 30 s, run-b after 60
        shown = {r['id']: (r['shown'], r['stale']) for r in doc['sessions']}
        self.assertEqual(shown, {'run-a': ('stalled', True), 'run-b': ('running', False), 'run-c': ('passed', False)})
        self.assertEqual(doc['counts']['stalled'], 1)
        self.assertEqual(live_feed.list_sessions(self.live, now=now + 61)['counts']['stalled'], 2)
        self.b.stalled('the save did not load')                                # the harness says so itself
        row = [r for r in live_feed.list_sessions(self.live)['sessions'] if r['id'] == 'run-b'][0]
        self.assertEqual((row['state'], row['shown'], row['result']), ('stalled', 'stalled', 'the save did not load'))

    def test_broken_folders_are_error_rows_and_other_names_are_passed_over(self):
        (self.live / 'run-d').mkdir()                                            # no status yet
        (self.live / 'run-e').mkdir()
        (self.live / 'run-e' / 'status.json').write_text('{"format": "amiwind-live", "sch', encoding='utf-8')   # half written
        (self.live / 'run-f').mkdir()
        doc = json.loads((self.live / 'run-a' / 'status.json').read_text(encoding='utf-8'))
        (self.live / 'run-f' / 'status.json').write_text(json.dumps(doc), encoding='utf-8')         # names another session
        (self.live / 'not a session').mkdir()
        (self.live / '.hidden').mkdir()
        (self.live / 'loose.txt').write_text('x', encoding='utf-8')
        if hasattr(os, 'symlink'):
            try:
                os.symlink(str(self.live / 'run-a'), str(self.live / 'run-link'))
            except OSError:
                pass
        doc = live_feed.list_sessions(self.live)
        self.assertEqual([r['id'] for r in doc['sessions']], ['run-a', 'run-b', 'run-c'])
        errors = {e['id']: e['error'] for e in doc['errors']}
        self.assertEqual(sorted(errors), ['run-d', 'run-e', 'run-f'])
        self.assertIn('no status.json', errors['run-d'])
        self.assertIn('not whole JSON', errors['run-e'])
        self.assertIn('is not its folder', errors['run-f'])
        self.assertEqual(doc['ignored'], 1)                                     # 'not a session'

    def test_old_sessions_are_hidden_and_a_long_list_is_cut(self):
        old = time.time() - 13 * 3600
        os.utime(self.live / 'run-c' / 'status.json', (old, old))
        doc = live_feed.list_sessions(self.live)
        self.assertEqual(([r['id'] for r in doc['sessions']], doc['hidden']), (['run-a', 'run-b'], 1))
        self.assertEqual(len(live_feed.list_sessions(self.live, keep_hours=24)['sessions']), 3)
        cut = live_feed.list_sessions(self.live, keep_hours=24, limit=2)
        self.assertEqual((len(cut['sessions']), cut['more']), (2, 1))
        self.assertTrue((self.live / 'run-c' / 'status.json').exists())         # nothing is removed

    def test_a_picture_caught_half_written_is_never_served(self):
        self.assertEqual(live_feed.read_frame(self.live, 'run-a'), (PNG, 'image/png'))
        # another program writes the picture in place (not renamed into place): caught half way it is refused
        half = self.live / 'run-a' / 'frame.jpg'
        half.write_bytes(JPEG[:100])
        later = (self.live / 'run-a' / 'frame.png').stat().st_mtime + 1
        os.utime(half, (later, later))
        with self.assertRaises(live_feed.Refused) as refused:
            live_feed.read_frame(self.live, 'run-a')
        self.assertIn('being written', str(refused.exception))
        half.write_bytes(JPEG)
        os.utime(half, (later, later))
        self.assertEqual(live_feed.read_frame(self.live, 'run-a'), (JPEG, 'image/jpeg'))
        with self.assertRaises(live_feed.Refused):
            live_feed.read_frame(self.live, 'run-b')                            # no picture yet
        with self.assertRaises(live_feed.Refused):
            live_feed.read_frame(self.live, '../live')

    def test_the_schema_and_the_tool_agree(self):
        schema = json.loads((ROOT / 'config' / 'schemas' / 'amiwind-live-1.json').read_text(encoding='utf-8'))
        self.assertEqual(schema['properties']['format']['const'], live_feed.FORMAT)
        self.assertEqual(schema['properties']['schema']['const'], live_feed.SCHEMA)
        self.assertEqual(tuple(schema['required']), live_feed.REQUIRED)
        self.assertEqual(set(schema['properties']), set(live_feed.TOP_KEYS))
        self.assertEqual(tuple(schema['properties']['state']['enum']), live_feed.STATES)
        self.assertEqual(schema['properties']['session']['pattern'], live_feed.SESSION_RE.pattern)
        self.assertEqual(schema['properties']['recent']['maxItems'], live_feed.RECENT)
        self.assertEqual(set(schema['properties']['where']['properties']),
                         set(gallery_index.WHERE_TEXT + gallery_index.WHERE_NUM + gallery_index.WHERE_XYZ))
        self.assertEqual(live_feed.SESSION_RE.pattern, gallery_index.ID_RE.pattern)
        # every status the writer makes has only the schema's fields
        for name in ('run-a', 'run-b', 'run-c'):
            doc = json.loads((self.live / name / 'status.json').read_text(encoding='utf-8'))
            self.assertLessEqual(set(doc), set(schema['properties']), name)
            self.assertEqual(live_feed.status_problems(doc, name), [])


class FinishTests(unittest.TestCase):
    """The end of a run: its recording and stills go into the gallery as entries of its run (run, macro, result, session,
    place), and the tile links to them."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.media = self.tmp / 'media'
        (self.media / 'run-a').mkdir(parents=True)
        self.live.mkdir()
        self.index = self.tmp / 'gallery' / 'index.json'
        self.clip = self.media / 'run-a' / 'run.mp4'
        self.clip.write_bytes(bytes(range(256)) * 8)
        self.still = self.media / 'run-a' / 'end.png'
        self.still.write_bytes(PNG)

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_the_recording_and_the_result_go_into_the_gallery(self):
        s = live_feed.LiveSession(self.live, 'run-a', strict=True)
        s.start('gym/doors', who='tester', version='0.0.74-test', commit='abc1234', why={'todo': ['MY-ITEM-1']})
        s.where(map='gym', space='interior', local='1 2 3', facing=90, tilt=-5)
        out = s.finish('failed', 'door 3 stuck', clip=self.clip, stills=[self.still], gallery=self.index, media_root=self.media)
        ids = out['gallery']['ids']
        self.assertEqual(len(ids), 2)
        entries = gallery_index.read_index(self.index)['entries']
        self.assertEqual(sorted(e['kind'] for e in entries), ['clip', 'still'])
        for e in entries:
            self.assertEqual((e['run'], e['macro'], e['result'], e['who'], e['session']),
                             ('run-a', 'gym/doors', 'failed: door 3 stuck', 'tester', {'id': 'run-a'}))
            self.assertEqual(e['where']['local'], [1.0, 2.0, 3.0])
            self.assertEqual(e['why'], {'todo': ['MY-ITEM-1']})
            self.assertEqual(e['added_by'], 'live_feed.py finish')
        doc = json.loads((self.live / 'run-a' / 'status.json').read_text(encoding='utf-8'))
        self.assertEqual((doc['state'], doc['gallery']), ('failed', {'run': 'run-a', 'ids': ids}))
        # the page's link: gallery.html?who=RUN shows the entries whose run is RUN
        self.assertTrue(all(e['run'] == 'run-a' for e in entries))

    def test_finished_where_it_ran_then_filed_where_the_gallery_is(self):
        # the emulator's container ends the run at once (no gallery there); the host side files it with the final verdict
        s = live_feed.LiveSession(self.live, 'run-a', strict=True)
        s.start('gym/doors')
        s.finish('passed', 'every door opened')
        ended = json.loads((self.live / 'run-a' / 'status.json').read_text(encoding='utf-8'))['ended']
        later = live_feed.LiveSession(self.live, 'run-a', strict=True, expect=s.bound())     # it names the run it files
        out = later.finish('passed', clip=self.clip, gallery=self.index, media_root=self.media)
        self.assertEqual(len(out['gallery']['ids']), 1)
        entry = gallery_index.read_index(self.index)['entries'][0]
        self.assertEqual(entry['result'], 'passed: every door opened')
        doc = json.loads((self.live / 'run-a' / 'status.json').read_text(encoding='utf-8'))
        self.assertEqual((doc['ended'], doc['gallery']['ids']), (ended, out['gallery']['ids']))

    def test_a_gallery_that_cannot_take_the_files_is_said_and_the_end_is_still_written(self):
        outside = self.tmp / 'elsewhere.png'
        outside.write_bytes(PNG)
        s = live_feed.LiveSession(self.live, 'run-a', strict=True)
        s.start('gym/doors')
        out = s.finish('passed', stills=[outside], gallery=self.index, media_root=self.media)
        self.assertIn('error', out['gallery'])
        doc = json.loads((self.live / 'run-a' / 'status.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['state'], 'passed')
        self.assertIn('error', doc['gallery'])
        # the command line says it and exits 3
        b = live_feed.LiveSession(self.live, 'run-b')
        b.start('gym/doors')
        named = naming(b.bound())
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', str(self.live), '--session', 'run-b', '--state', 'passed',
                                            '--still', str(outside), '--gallery', str(self.index), '--media-root',
                                            str(self.media)] + named)
        self.assertEqual(rc, 3)
        self.assertIn('NOT in the gallery', out)
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', str(self.live), '--session', 'run-b', '--state', 'passed',
                                            '--still', str(self.still), '--gallery', str(self.index), '--media-root',
                                            str(self.media)] + named)
        self.assertEqual(rc, 0, out)
        self.assertIn('in the gallery as run run-b', out)


class StatusLifetime(unittest.TestCase):
    """One run, one end (docs/LIVE_FEED.md "Late writers"; LIVE-FEED-STOPPED-SESSION-SHOWN-STALLED-77): a harness that is
    still writing after the coordinator finished its run, a stall report that comes late and a finish from a run the
    slot no longer holds leave the status as it is; a second finish of the same run (the gallery's) is still taken and
    keeps the first end time; a sibling session is never touched. File only: no emulator, server or real live folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.status = self.root / 'slot' / 'status.json'
        self.old = self.writer()
        self.old.start('wait', run='first', steps=4)
        self.old.step(3, 'wait 3600')

    def writer(self, session='slot'):
        return live_feed.LiveSession(self.root, session, strict=True)

    def named(self, session='slot'):
        """A writer outside the run (the coordinator's stop, the gallery's second finish), bound to the run the session
        holds now by its run id, start time and start id, as an end from outside must name them."""
        doc = self.read(self.root / session / live_feed.STATUS)
        return live_feed.LiveSession(self.root, session, strict=True, expect=live_feed.incarnation(doc))

    def read(self, path=None):
        return json.loads((path or self.status).read_text(encoding='utf-8'))

    def stop(self):
        self.named().finish('failed', 'coordinator stopped this run')
        return self.read()

    def assert_unchanged_after(self, action):
        before = self.read()
        try:
            action()
        except live_feed.Refused:
            pass
        self.assertEqual(self.read(), before)

    def test_stale_harness_result_cannot_revive_failed_run(self):
        self.stop()
        self.assert_unchanged_after(lambda: self.old.result('late result'))
        self.assert_unchanged_after(lambda: self.old.step(4, 'late step'))
        self.assert_unchanged_after(lambda: self.old.where(map='gym', local='1 2 3'))
        self.assertEqual(live_feed.list_sessions(self.root, now=time.time() + 3600)['sessions'][0]['shown'], 'failed')

    def test_new_stall_report_cannot_replace_a_finish(self):
        self.stop()
        self.assert_unchanged_after(lambda: self.writer().stalled('late stall'))
        self.assert_unchanged_after(lambda: self.old.stalled('late stall'))

    def test_delayed_finish_cannot_replace_a_different_run(self):
        self.stop()
        self.writer().start('next', run='second')
        self.assert_unchanged_after(lambda: self.old.finish('failed', 'old runner'))
        self.assert_unchanged_after(lambda: self.old.step(4, 'old runner'))
        self.assertEqual((self.read()['run'], self.read()['state']), ('second', 'running'))

    def test_second_finish_for_same_run_preserves_first_end_time(self):
        end = self.stop()['ended']
        self.named().finish('failed', 'filed in gallery')
        self.assertEqual((self.read()['ended'], self.read()['result']), (end, 'filed in gallery'))

    def test_a_restart_in_the_same_millisecond_is_still_another_run(self):
        at = round(time.time() + 100, 3)                                        # the clock stands still
        with mock.patch.object(live_feed.time, 'time', return_value=at):
            first = self.writer()
            first.start('wait', run='same')
            self.writer().start('wait', run='same')
            again = self.read()
            self.assertGreater(again['started'], first.doc['started'])
            self.assertGreaterEqual(again['updated'], again['started'])
            self.assert_unchanged_after(lambda: first.finish('failed', 'the first run'))

    def test_a_non_strict_writer_says_a_late_write_and_the_run_goes_on(self):
        self.stop()
        loose = live_feed.LiveSession(self.root, 'slot')
        before = self.read()
        with redirect_stderr(io.StringIO()) as err:
            self.assertFalse(loose.step(4, 'late'))
            self.assertFalse(loose.stalled('late'))
        self.assertEqual(err.getvalue().count('not written'), 1)                # said once
        self.assertIn('has ended (failed)', err.getvalue())
        self.assertEqual(self.read(), before)

    def test_the_command_line_refuses_a_late_step(self):
        self.stop()
        before = self.read()
        live = str(self.root)
        rc, _, err = quiet(live_feed.main, ['step', '--live', live, '--session', 'slot', '--n', '4', '--text', 'late'])
        self.assertEqual((rc, 'has ended' in err), (0, True))                  # said; a harness's run goes on
        rc, _, err = quiet(live_feed.main, ['update', '--live', live, '--session', 'slot', '--result', 'late', '--strict'])
        self.assertEqual(rc, 2, err)
        named = naming(live_feed.incarnation(before))
        self.assertEqual(quiet(live_feed.main, ['stalled', '--live', live, '--session', 'slot', '--text', 'late'] + named)[0], 0)
        self.assertEqual(self.read(), before)
        # the gallery's second finish of the same run (naming it) is still taken
        self.assertEqual(quiet(live_feed.main, ['finish', '--live', live, '--session', 'slot', '--state', 'failed',
                                                '--text', 'filed'] + named)[0], 0)
        self.assertEqual((self.read()['ended'], self.read()['result']), (before['ended'], 'filed'))

    def test_a_sibling_session_is_never_touched(self):
        sibling = self.writer('sibling')
        sibling.start('walk', steps=2)
        sibling.step(1, 'walk on')
        path = self.root / 'sibling' / 'status.json'
        before = self.read(path)
        self.stop()
        self.named().finish('failed', 'filed in gallery')
        self.assertEqual(self.read(path), before)
        shown = {r['id']: r['shown'] for r in live_feed.list_sessions(self.root)['sessions']}
        self.assertEqual(shown, {'sibling': 'running', 'slot': 'failed'})
        self.assertTrue(sibling.step(2, 'walk on'))

    def unreadable_once(self):
        """The status cannot be read once (a read cut short on a shared folder); the reads after it work. Returns the
        patch and the list that holds the path whose read failed."""
        real = Path.read_text
        failed = []

        def read_text(path, *args, **kwargs):
            if path.name == live_feed.STATUS and not failed:
                failed.append(str(path))
                raise OSError(5, 'Input/output error (made to fail once)')
            return real(path, *args, **kwargs)
        return mock.patch.object(Path, 'read_text', read_text), failed

    def test_a_bound_writer_that_cannot_read_the_status_again_writes_nothing(self):
        late = {'step': lambda w: w.step(4, 'late step'), 'result': lambda w: w.result('late result'),
                'stall report': lambda w: w.stalled('late stall'), 'finish': lambda w: w.finish('passed', 'late end')}
        for elsewhere in ('finished', 'started again'):
            for what, call in late.items():
                for strict in (True, False):
                    with self.subTest(elsewhere=elsewhere, late=what, strict=strict):
                        session = 'slot-%s-%s-%d' % (elsewhere.split()[0], what.split()[0], strict)
                        old = live_feed.LiveSession(self.root, session, strict=strict)
                        old.start('wait', run='first', steps=4)
                        old.step(3, 'wait 3600')                         # bound to the run 'first'
                        if elsewhere == 'finished':
                            self.named(session).finish('failed', 'coordinator stopped this run')
                        else:
                            self.writer(session).start('next', run='second', steps=2)
                        path = self.root / session / live_feed.STATUS
                        before = path.read_bytes()
                        patch, failed = self.unreadable_once()
                        with patch, redirect_stderr(io.StringIO()) as err:
                            if strict:
                                with self.assertRaisesRegex(live_feed.Refused, 'cannot be read again'):
                                    call(old)
                            else:
                                outcome = call(old)
                                self.assertIn(outcome, (False, {'written': False, 'gallery': None}))
                                self.assertIn('cannot be read again', err.getvalue())
                        self.assertEqual(failed, [str(path)])                     # the failed read was the check
                        self.assertEqual(path.read_bytes(), before)
                        if elsewhere == 'finished' and what == 'finish':
                            continue                     # read again, a second finish of the same run is taken
                        # the reads work again: the late call is still refused, and the status stays
                        with redirect_stderr(io.StringIO()):
                            try:
                                call(old)
                            except live_feed.Refused:
                                pass
                        self.assertEqual(path.read_bytes(), before)

    @unittest.skipIf(os.name == 'nt', 'no flock on this system')
    def test_the_check_and_the_write_hold_the_session_folders_lock(self):
        import fcntl
        folder = self.root / 'slot'
        with live_feed.session_lock(folder) as held:
            self.assertTrue(held)
            fd = os.open(str(folder), os.O_RDONLY)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(fd)
        fd = os.open(str(folder), os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)                          # released after the write
        finally:
            os.close(fd)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['status.json'])   # no lock file beside it
        seen = []
        real = live_feed.LiveSession._read_latest

        def read_latest(writer):
            fd = os.open(str(folder), os.O_RDONLY)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                seen.append(True)
            finally:
                os.close(fd)
            return real(writer)
        stopper = self.named()
        with mock.patch.object(live_feed.LiveSession, '_read_latest', read_latest):
            self.old.result('under the lock')
            stopper.finish('passed', 'under the lock')
        self.assertEqual(seen, [True, True])


try:
    import fcntl as _fcntl
except ImportError:          # a system without flock: the lock tests are skipped there
    _fcntl = None
LOSSES = ('ENOLCK', 'EOPNOTSUPP', 'missing')    # a session lock lost: flock refused with either error, or no flock


def lock_module(refuse=None):
    """A stand-in for live_feed's fcntl module: the real flock, or with REFUSE (an errno) one that refuses every lock
    as a filesystem without locks does."""
    def flock(fd, operation):
        if refuse is not None:
            raise OSError(refuse, os.strerror(refuse))
        return _fcntl.flock(fd, operation)
    return types.SimpleNamespace(flock=flock, **{k: getattr(_fcntl, k) for k in ('LOCK_EX', 'LOCK_SH', 'LOCK_NB',
                                                                                  'LOCK_UN')})


class NamedRunTests(unittest.TestCase):
    """A stall report and an end name the run they are for (docs/LIVE_FEED.md "Late writers"): by the session id alone
    they are refused (exit 2) and change nothing, whichever run the session holds; named (its run id and start time) they
    are taken for that run only: for a run the session no longer holds, or as an end other than the one the run
    recorded, they are refused with a nonzero exit and the tile stays as it is. The run's own end, from its own writer or
    named, still works, and so does the gallery's second finish when it names the run."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def status(self):
        return (self.live / 'test' / live_feed.STATUS).read_bytes()

    def start(self, run):
        """Run RUN started in the session 'test' from the command line, as a harness starts it: the run id and start
        time and start id it printed."""
        rc, out, err = quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'test', '--macro', 'm',
                                              '--run', run, '--print-run'])
        self.assertEqual(rc, 0, err)
        return tuple(out.split())

    def cli(self, verb, *extra, named=None, strict=False):
        argv = [verb, '--live', str(self.live), '--session', 'test'] + list(extra) + (['--strict'] if strict else [])
        if named:
            argv += naming(named, str)
        return quiet(live_feed.main, argv)

    def test_a_late_end_by_the_session_alone_never_marks_the_run_started_since(self):
        # the cut's repro through the calls every version has: run A, then run B, started in one session; then A's late
        # end and stall report by the session id alone, from the command line (with and without the gallery)
        index, media = self.tmp / 'g' / 'index.json', self.tmp / 'media'
        media.mkdir()
        (media / 'end.png').write_bytes(PNG)
        late = {'end': ['finish', '--state', 'failed', '--text', 'late-A'],
                'end into the gallery': ['finish', '--state', 'failed', '--text', 'late-A', '--still',
                                         str(media / 'end.png'), '--gallery', str(index), '--media-root', str(media)],
                'stall report': ['stalled', '--text', 'late-A']}
        for (what, call), strict in [(c, s) for c in late.items() for s in (False, True)]:
            with self.subTest(late=what, strict=strict):
                live_feed.LiveSession(self.live, 'test', strict=True).start('m', run='A')
                live_feed.LiveSession(self.live, 'test', strict=True).start('m', run='B')
                before = self.status()
                rc, out, err = quiet(live_feed.main, call[:1] + ['--live', str(self.live), '--session', 'test']
                                     + call[1:] + (['--strict'] if strict else []))
                self.assertEqual(self.status(), before)                            # B's tile, byte for byte
                self.assertFalse(index.exists())                                   # nothing went into the gallery
                self.assertNotEqual(rc, 0, err)
                doc = json.loads(before)
                self.assertEqual((doc['run'], doc['state'], doc['result']), ('B', 'running', None))

    def test_an_end_by_the_session_alone_is_refused_and_the_run_started_since_keeps_its_tile(self):
        # the cut's repro: run A, then run B in the same session; a late end of A by the session id alone
        index, media = self.tmp / 'g' / 'index.json', self.tmp / 'media'
        media.mkdir()
        (media / 'end.png').write_bytes(PNG)
        calls = {'end': ('finish', '--state', 'failed', '--text', 'late-A'),
                 "the gallery's second finish": ('finish', '--state', 'failed', '--text', 'late-A', '--still',
                                                 str(media / 'end.png'), '--gallery', str(index), '--media-root',
                                                 str(media)),
                 'stall report': ('stalled', '--text', 'late-A')}
        for (what, call), strict in [(c, s) for c in calls.items() for s in (False, True)]:
            with self.subTest(call=what, strict=strict):
                self.start('A')
                self.start('B')
                before = self.status()
                rc, out, err = self.cli(*call, strict=strict)
                self.assertEqual(rc, 2, err)
                self.assertIn('names the run it is for', err)
                self.assertEqual(self.status(), before)                            # B's tile, byte for byte
                doc = json.loads(before)
                self.assertEqual((doc['run'], doc['state'], doc['result']), ('B', 'running', None))
                self.assertFalse(index.exists())                                   # nothing went into the gallery
        for part in (('--expect-run', 'A'), ('--expect-started', '1798469350.123'),
                     ('--expect-start-id', '0123456789abcdef'),
                     ('--expect-run', 'A', '--expect-started', '1798469350.123')):   # the run id and start time alone
            with self.subTest(named_part=' '.join(part[::2])):
                before = self.status()
                self.assertEqual(self.cli('finish', '--state', 'failed', *part)[0], 2)
                self.assertEqual(self.status(), before)
        with self.subTest(case='from Python, a writer that did not start the run and names none'):
            before = self.status()
            loose = live_feed.LiveSession(self.live, 'test')
            got, _, err = quiet(loose.finish, 'failed', 'late-A')
            self.assertEqual(got, {'written': False, 'gallery': None})
            self.assertIn('names the run it is for', err)
            self.assertFalse(quiet(loose.stalled, 'late-A')[0])
            with self.assertRaises(live_feed.Refused):
                live_feed.LiveSession(self.live, 'test', strict=True).finish('failed', 'late-A')
            self.assertEqual(self.status(), before)

    def test_the_run_s_own_end_and_a_named_end_still_work(self):
        with self.subTest(case='its own writer'):
            own = live_feed.LiveSession(self.live, 'test', strict=True)
            own.start('m', run='A')
            self.assertEqual(own.finish('passed', 'every door opened'), {'written': True, 'gallery': None})
            self.assertEqual(json.loads(self.status())['state'], 'passed')
        with self.subTest(case='the command line, naming the run its start printed'):
            named = self.start('A')
            rc, out, err = self.cli('stalled', '--text', 'waits', named=named)
            self.assertEqual((rc, err), (0, ''))
            self.assertEqual(json.loads(self.status())['state'], 'stalled')
            rc, out, err = self.cli('finish', '--state', 'failed', '--text', 'door stuck', named=named, strict=True)
            self.assertEqual((rc, err), (0, ''))
            doc = json.loads(self.status())
            self.assertEqual((doc['run'], repr(doc['started']), doc['state'], doc['result']),
                             ('A', named[1], 'failed', 'door stuck'))
            ended = doc['ended']
            # the gallery's second finish of the same run, naming it: taken, the first end time stays
            rc, out, err = self.cli('finish', '--state', 'failed', '--text', 'filed', named=named)
            self.assertEqual((rc, err), (0, ''))
            doc = json.loads(self.status())
            self.assertEqual((doc['ended'], doc['result']), (ended, 'filed'))
        with self.subTest(case='from Python, a writer told which run it is for'):
            stopper = live_feed.LiveSession(self.live, 'test', strict=True, expect=self.start('A'))
            self.assertEqual(stopper.finish('failed', 'stopped'), {'written': True, 'gallery': None})
            self.assertEqual(json.loads(self.status())['state'], 'failed')

    def test_a_named_end_of_a_run_the_session_no_longer_holds_is_refused_and_says_so(self):
        for strict in (False, True):
            with self.subTest(strict=strict):
                a = self.start('A')
                self.start('B')
                before = self.status()
                rc, out, err = self.cli('finish', '--state', 'failed', '--text', 'late-A', named=a, strict=strict)
                self.assertEqual(rc, 1, err)
                self.assertIn('NOT RECORDED', err)
                self.assertIn('holds another run now', err)
                self.assertEqual(self.status(), before)
                rc, out, err = self.cli('stalled', '--text', 'late-A', named=a, strict=strict)
                self.assertEqual(rc, 2 if strict else 0, err)                       # a stall report: said, as before
                self.assertIn('holds another run now', err)
                self.assertEqual(self.status(), before)
                writer = live_feed.LiveSession(self.live, 'test', strict=strict, expect=a)
                if strict:
                    with self.assertRaises(live_feed.Refused):
                        writer.finish('failed', 'late-A')
                else:
                    self.assertEqual(quiet(writer.finish, 'failed', 'late-A')[0], {'written': False, 'gallery': None})
                self.assertEqual(self.status(), before)
                self.assertEqual(json.loads(before)['run'], 'B')

    def test_a_named_end_never_replaces_the_end_the_run_recorded_itself(self):
        named = self.start('A')
        own = live_feed.LiveSession(self.live, 'test', strict=True, expect=named)
        own.finish('passed', 'the play passed')
        before = self.status()
        rc, out, err = self.cli('finish', '--state', 'failed', '--text', 'stopped from outside', named=named)
        self.assertEqual(rc, 1, err)
        self.assertIn('has ended already (passed)', err)
        self.assertEqual(self.status(), before)
        self.assertEqual(self.cli('finish', '--state', 'passed', named=named)[0], 0)   # the same end: taken
        self.assertEqual(json.loads(self.status())['state'], 'passed')


@unittest.skipIf(_fcntl is None, 'no flock on this system')
class LockTests(unittest.TestCase):
    """Every status writer takes the session lock, or writes nothing: a lock keeps apart only writers that all take it
    (docs/LIVE_FEED.md "Late writers"). Where the folder cannot be locked (flock refused with ENOLCK or EOPNOTSUPP, or a
    system without flock), for one writer or for all, that writer writes nothing and says so, and the run goes on. Both
    ways round: a named end that cannot lock never writes over a run B started with the lock between its check and its
    write; a start of B that cannot lock while a named end of run A holds the lock writes nothing, so the end of A is
    written over A alone."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def status(self):
        return (self.live / 'slot' / live_feed.STATUS).read_bytes()

    def run_a(self, run='A'):
        shutil.rmtree(self.live / 'slot', True)
        a = live_feed.LiveSession(self.live, 'slot', strict=True)
        a.start('m', run=run)
        return a.bound()

    def start_b(self, run='B'):
        b = live_feed.LiveSession(self.live, 'slot')
        return quiet(b.start, 'm', run=run)

    @staticmethod
    def without_lock(how):
        return mock.patch.object(live_feed, 'fcntl', None if how == 'missing' else lock_module(getattr(errno, how)))

    @staticmethod
    def with_lock():
        return mock.patch.object(live_feed, 'fcntl', lock_module())

    @staticmethod
    def after_the_stoppers_check(then):
        """THEN() once, right after the named writer (the stopper) read the status for its check, before it writes."""
        real = live_feed.LiveSession._read_latest
        fired = []

        def read_latest(writer):
            doc = real(writer)
            if writer.expect is not None and not fired:
                fired.append(True)
                then()
            return doc
        return mock.patch.object(live_feed.LiveSession, '_read_latest', read_latest), fired

    def stop_argv(self, named):
        return ['finish', '--live', str(self.live), '--session', 'slot', '--state', 'failed', '--text', 'stopped',
                '--strict'] + naming(named)

    def test_without_the_lock_no_writer_writes_the_status(self):
        for how in LOSSES:
            with self.subTest(lock=how):
                named = self.run_a()
                own = live_feed.LiveSession(self.live, 'slot')
                own.doc, own.own = json.loads(self.status()), True          # the run's own harness, bound to A
                before = self.status()
                with self.without_lock(how):
                    results = [quiet(call)[0] for call in (lambda: own.step(2, 'walk'), lambda: own.result('went'),
                                                          lambda: own.where(map='gym'), lambda: own.stalled('waits'),
                                                          lambda: own.finish('failed', 'stopped'))]
                    rc, _, err = quiet(live_feed.main, self.stop_argv(named))
                    new = live_feed.LiveSession(self.live, 'slot', strict=True)
                    with self.assertRaisesRegex(OSError, 'cannot be locked'):
                        new.start('m', run='B')
                self.assertEqual(results, [False, False, False, False, {'written': False, 'gallery': None}])
                self.assertIn('cannot be locked', own.last_error)
                self.assertEqual(rc, 1, err)
                self.assertIn('NOT RECORDED', err)
                self.assertEqual(self.status(), before)                           # A, still as it was

    def test_a_named_end_that_cannot_lock_writes_nothing_and_a_start_that_can_survives(self):
        for how, (ida, idb) in [(h, i) for h in LOSSES for i in (('A', 'B'), ('R', 'R'))]:
            with self.subTest(lock=how, runs=(ida, idb)):
                named = self.run_a(ida)
                after_b = {}

                def reuse():
                    with self.with_lock():
                        after_b['b'] = self.start_b(idb)[0]
                    after_b['status'] = self.status()
                hook, fired = self.after_the_stoppers_check(reuse)
                with self.without_lock(how), hook:
                    rc, out, err = quiet(live_feed.main, self.stop_argv(named))
                self.assertEqual((fired, after_b['b']), ([True], True))
                self.assertEqual(rc, 1, err)
                self.assertIn('NOT RECORDED', err)
                self.assertEqual(self.status(), after_b['status'])                # B's status, byte for byte
                doc = json.loads(self.status())
                self.assertEqual((doc['run'], doc['state']), (idb, 'running'))
                self.assertGreater(doc['started'], named[1])

    def test_a_start_that_cannot_lock_writes_nothing_while_a_named_end_holds_the_lock(self):
        for how, (ida, idb) in [(h, i) for h in LOSSES for i in (('A', 'B'), ('R', 'R'))]:
            with self.subTest(lock=how, runs=(ida, idb)):
                named = self.run_a(ida)
                before = self.status()
                said = {}

                def reuse():
                    with self.without_lock(how):
                        said['b'] = self.start_b(idb)
                    said['status'] = self.status()
                hook, fired = self.after_the_stoppers_check(reuse)
                with hook:
                    rc, out, err = quiet(live_feed.main, self.stop_argv(named))
                self.assertEqual(rc, 0, err)
                started, _, b_err = said['b']
                self.assertEqual((fired, started), ([True], False))               # B's start: not written
                self.assertIn('cannot be locked', b_err)
                self.assertEqual(said['status'], before)                          # nothing of B reached the folder
                doc = json.loads(self.status())
                self.assertEqual((doc['run'], doc['started'], doc['state']), (ida, named[1], 'failed'))   # A's end, on A

    def test_with_the_lock_a_start_during_a_named_end_waits_for_it(self):
        named = self.run_a('A')
        waited, errors = [], []

        def b_run():
            try:
                live_feed.LiveSession(self.live, 'slot', strict=True).start('m', run='B')
            except Exception as exc:
                errors.append(exc)
        t = threading.Thread(target=b_run)

        def reuse():
            t.start()
            t.join(0.3)
            waited.append(t.is_alive())
        hook, fired = self.after_the_stoppers_check(reuse)
        with hook:
            rc, out, err = quiet(live_feed.main, self.stop_argv(named))
        t.join(10)
        self.assertEqual((rc, fired, waited, errors), (0, [True], [True], []), err)
        doc = json.loads(self.status())
        self.assertEqual((doc['run'], doc['state']), ('B', 'running'))           # A ended first, then B started


class WrongRunTests(unittest.TestCase):
    """A writer never writes to a run that is not its own (docs/LIVE_FEED.md "Late writers"): the run it names stays its
    run whatever it reads later; a start that was not written, or was refused, binds it to no run; a start that cannot
    read the status there is refused; and each start draws a start id of its own, so the next run never takes the very
    identity (run id, start time and start id) of one before it, even where the status went away. Each case checks the
    run in the slot byte for byte and that nothing went into the gallery."""

    T = 1777777777.123          # one fixed clock: the second start falls in the same millisecond as the first

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()
        self.media = self.tmp / 'media'
        self.media.mkdir()
        self.still = self.media / 'end.png'
        self.still.write_bytes(PNG)
        self.index = self.tmp / 'gallery' / 'index.json'

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def status(self):
        return (self.live / 'slot' / live_feed.STATUS).read_bytes()

    def fresh(self):
        shutil.rmtree(self.live / 'slot', True)
        self.fresh_index()

    def fresh_index(self):
        """A gallery index of its own for what comes next, so one call's gallery entry never shows up in another's
        check."""
        self.n = getattr(self, 'n', 0) + 1
        self.index = self.tmp / ('gallery-%d' % self.n) / 'index.json'

    def gallery(self):
        return {'stills': [self.still], 'gallery': self.index, 'media_root': self.media}

    def late_calls(self, writer, strict):
        """Every status call of WRITER after the slot holds another run: each refused (False; STRICT: an error)."""
        calls = {'finish': lambda: writer.finish('failed', 'late-A'),
                 'finish into the gallery': lambda: writer.finish('failed', 'late-A', **self.gallery()),
                 'stall report': lambda: writer.stalled('late-A'),
                 'step': lambda: writer.step(9, 'late-A'), 'result': lambda: writer.result('late-A'),
                 'place': lambda: writer.where(map='late-A')}
        for what, call in calls.items():
            with self.subTest(late=what):
                self.fresh_index()
                before = self.status()
                got, raised = None, None
                try:
                    got = quiet(call)[0]
                except (live_feed.Refused, OSError) as exc:
                    raised = exc
                # first what reached the disk, so a failure names the late write itself
                self.assertEqual(self.status(), before, what)                    # the run in the slot, byte for byte
                self.assertFalse(self.index.exists(), what)                       # nothing went into the gallery
                if strict:
                    self.assertIsNotNone(raised, what)                            # refused, raised
                else:
                    self.assertIsNone(raised, what)                               # refused, returned
                    if what.startswith('finish'):                                 # its two fields, each on its own
                        self.assertIsInstance(got, dict, what)
                        self.assertEqual(sorted(got), ['gallery', 'written'], what)
                        self.assertIs(got['written'], False, what)
                        self.assertIsNone(got['gallery'], what)
                    else:
                        self.assertIs(got, False, what)                           # False itself, not 0 or a dict

    def test_a_named_writer_stays_on_its_run_after_reading_the_run_started_since(self):
        for strict, lookup in [(s, k) for s in (False, True) for k in ('the video lookup', 'nothing read')]:
            with self.subTest(strict=strict, before=lookup):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=True)
                a.start('m', run='A')
                late = live_feed.LiveSession(self.live, 'slot', strict=strict, expect=a.bound())
                live_feed.LiveSession(self.live, 'slot', strict=True).start('m', run='B')    # no video
                b = self.status()
                if lookup == 'the video lookup':
                    with mock.patch.object(live_feed.subprocess, 'Popen') as popen:
                        with self.assertRaises(live_feed.Refused):
                            live_feed.run_video(late, test_pattern=True, seconds=1)
                    popen.assert_not_called()                                     # refused before anything ran
                self.late_calls(late, strict)
                self.assertEqual(self.status(), b)
                self.assertEqual(json.loads(b)['run'], 'B')
                self.assertEqual(late.bound(), a.bound())                         # the run it names stays its run

    def test_a_start_that_was_not_written_binds_its_writer_to_no_run(self):
        real_write = live_feed.write_whole

        def full_disk(path, data):
            if Path(path).name == live_feed.STATUS:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            return real_write(path, data)
        ways = {'no lock (ENOLCK)': lambda: mock.patch.object(live_feed, 'fcntl', lock_module(errno.ENOLCK)),
                'no flock': lambda: mock.patch.object(live_feed, 'fcntl', None),
                'the write fails': lambda: mock.patch.object(live_feed, 'write_whole', full_disk)}
        for (how, way), strict in [(w, s) for w in ways.items() for s in (False, True)]:
            if how != 'the write fails' and _fcntl is None:
                continue
            with self.subTest(start=how, strict=strict), mock.patch.object(live_feed.time, 'time', return_value=self.T):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=strict)
                with way():
                    if strict:
                        with self.assertRaises((OSError, live_feed.Refused)):
                            a.start('m')
                    else:
                        self.assertFalse(quiet(a.start, 'm')[0])
                self.assertFalse((self.live / 'slot' / live_feed.STATUS).exists())
                # B starts in the slot with the default run id in the same millisecond: the identity A's start had
                b = live_feed.LiveSession(self.live, 'slot', strict=True)
                b.start('m')
                self.assertEqual(b.bound()[:2], ('slot', self.T))
                self.late_calls(a, strict)
                self.assertEqual(json.loads(self.status())['state'], 'running')
                self.assertEqual((a.bound(), a.own), (None, False))               # A: bound to no run
                # and a start of A that is written binds it again, to its own new run
                self.assertTrue(a.start('m'))
                self.assertEqual(a.bound()[:2], ('slot', round(self.T + 0.001, 3)))

    def test_a_start_that_cannot_read_the_status_there_is_refused(self):
        real_read = Path.read_text
        state = {'fail': False}

        def eio(path, *args, **kwargs):
            if state['fail'] and path.name == live_feed.STATUS:
                raise OSError(errno.EIO, os.strerror(errno.EIO))
            return real_read(path, *args, **kwargs)
        for strict in (False, True):
            with self.subTest(strict=strict), mock.patch.object(live_feed.time, 'time', return_value=self.T), \
                    mock.patch.object(Path, 'read_text', eio):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=True)
                a.start('m')                                                      # the default run id
                named = a.bound()
                a_bytes = self.status()
                b = live_feed.LiveSession(self.live, 'slot', strict=strict)
                state['fail'] = True                                              # EIO, during B's start only
                raised = None
                try:
                    try:
                        b_ok, _, b_err = quiet(b.start, 'm')
                    except (live_feed.Refused, OSError) as exc:
                        raised, b_ok, b_err = exc, False, str(exc)
                finally:
                    state['fail'] = False
                after_b = self.status()
                # A's late end, naming A, right after B's start
                rc, out, err = quiet(live_feed.main, [
                    'finish', '--live', str(self.live), '--session', 'slot', '--state', 'failed', '--text', 'late-A']
                    + naming(named))
                if b_ok:          # the slot holds B's run: A's end is never written over it
                    self.assertEqual(self.status(), after_b)
                    self.assertEqual(rc, 1, err)
                else:             # B's start wrote nothing: the slot still holds A, and the end is A's own
                    self.assertEqual(after_b, a_bytes)
                    self.assertEqual(rc, 0, err)
                    doc = json.loads(self.status())
                    self.assertEqual((doc['run'], doc['started'], doc['state']), (named[0], named[1], 'failed'))
                self.assertFalse(b_ok)                                            # the start was refused, and said why
                self.assertIn('cannot be read', b_err)
                if strict:
                    self.assertIsInstance(raised, live_feed.Refused)              # strict: raised as Refused
                else:
                    self.assertIsNone(raised)                                     # best effort: returned, never raised
                    self.assertIs(b_ok, False)
                self.assertEqual(b.bound(), None)
                # once the status reads again B starts, with a start time of its own
                again = live_feed.LiveSession(self.live, 'slot', strict=True)
                again.start('m')
                self.assertEqual(again.bound()[:2], ('slot', round(self.T + 0.001, 3)))
                b_bytes = self.status()
                rc, out, err = quiet(live_feed.main, [
                    'finish', '--live', str(self.live), '--session', 'slot', '--state', 'failed', '--text', 'late-A']
                    + naming(named) + ['--still', str(self.still), '--gallery', str(self.index), '--media-root',
                                       str(self.media)])
                self.assertEqual(rc, 1, err)
                self.assertIn('NOT RECORDED', err)
                self.assertEqual(self.status(), b_bytes)                          # B, byte for byte
                self.assertFalse(self.index.exists())
                self.late_calls(b, strict)                                        # B's writer: never started

    def late_named_end(self, token, strict=False):
        """The late end of the run TOKEN (run id, start time, start id) from the command line, into a gallery of its
        own: (exit status, stderr)."""
        self.fresh_index()
        rc, out, err = quiet(live_feed.main, [
            'finish', '--live', str(self.live), '--session', 'slot', '--state', 'failed', '--text', 'late-A']
            + naming(token) + ['--still', str(self.still), '--gallery', str(self.index), '--media-root',
                               str(self.media)] + (['--strict'] if strict else []))
        return rc, err

    @unittest.skipIf(_fcntl is None, 'no flock on this system')
    def test_the_hand_off_of_a_writer_whose_start_was_not_written_names_no_run(self):
        # docs/LIVE_FEED.md: another writer is told which run it is for with what s.bound() gives. A writer whose
        # start was not written gives none: not after a video lookup that read the run started since in the slot,
        # and not the run of an earlier start of it (a retry, here over a slot whose status went away meanwhile, so
        # the run started since has the very identity that earlier start had)
        real_write = live_feed.write_whole

        def full_disk(path, data):
            if Path(path).name == live_feed.STATUS:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            return real_write(path, data)
        ways = {'no flock': lambda: mock.patch.object(live_feed, 'fcntl', None),
                'no lock (ENOLCK)': lambda: mock.patch.object(live_feed, 'fcntl', lock_module(errno.ENOLCK)),
                'the write fails': lambda: mock.patch.object(live_feed, 'write_whole', full_disk)}
        for (how, way), retry, strict in [(w, r, s) for w in ways.items() for r in (False, True) for s in (False, True)]:
            with self.subTest(start=how, retry=retry, strict=strict), \
                    mock.patch.object(live_feed.time, 'time', return_value=self.T) if retry else nullcontext():
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=strict)
                if retry:
                    self.assertTrue(quiet(a.start, 'm')[0])                       # its run ('slot', T), written
                    (self.live / 'slot' / live_feed.STATUS).unlink()              # the slot's status goes away
                with way():
                    try:
                        quiet(a.start, 'm', run=None if retry else 'A')
                    except (OSError, live_feed.Refused):
                        pass                                                       # strict: raised, nothing written
                live_feed.LiveSession(self.live, 'slot', strict=True).start('m', run=None if retry else 'B')  # no video
                b = self.status()
                with mock.patch.object(live_feed.subprocess, 'Popen') as popen:
                    with self.assertRaises(live_feed.Refused):
                        live_feed.run_video(a, test_pattern=True, seconds=1)
                popen.assert_not_called()                                         # refused before anything ran
                hand_off = live_feed.LiveSession(self.live, 'slot', strict=strict, expect=a.bound())
                try:
                    got = quiet(hand_off.finish, 'failed', 'late-A', **self.gallery())[0]
                except (OSError, live_feed.Refused):
                    got = None                                                     # strict: refused
                self.assertEqual(self.status(), b)                                # the run started since, byte for byte
                self.assertFalse(self.index.exists())                             # nothing went into the gallery
                self.assertIn(got, (None, {'written': False, 'gallery': None}))
                self.assertIsNone(a.bound())                                      # it names no run
                self.late_calls(a, strict)
                self.assertIsNone(a.bound())

    def test_a_start_after_a_start_time_it_cannot_follow_is_refused(self):
        # the run there started at null, NaN (both read as a start time before), 1e20 (where a millisecond more no
        # longer changes the number) or 10**350 (a JSON integer no float holds): a start over it would share a run's
        # identity or fail on the number, so it is refused, twice in a row
        for bad, strict in [(b, s) for b in (None, 'NaN', 1e20, 10 ** 350) for s in (False, True)]:
            with self.subTest(started=repr(bad)[:12], strict=strict), \
                    mock.patch.object(live_feed.time, 'time', return_value=self.T):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=True)
                a.start('m')                                                      # the default run id
                known = [a.bound()]                                               # A's identity, ('slot', T, its id)
                path = self.live / 'slot' / live_feed.STATUS
                doc = json.loads(path.read_text(encoding='utf-8'))
                doc['started'] = float('nan') if bad == 'NaN' else bad
                path.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')   # only its start time changed
                there = self.status()
                starts = []
                for n in (1, 2):                                                  # two starts in a row
                    w = live_feed.LiveSession(self.live, 'slot', strict=strict)
                    try:
                        ok = quiet(w.start, 'm')[0]
                    except (OSError, live_feed.Refused):
                        ok = False
                    except Exception as exc:                                      # no clean refusal: kept, and fails
                        ok = exc                                                  # below once the bytes are checked
                    starts.append((ok, w.bound()))
                    after = self.status()
                    for token in known:                                           # every run named so far, late
                        rc, err = self.late_named_end(token, strict)
                        self.assertEqual(self.status(), after, (n, token))       # the run in the slot, byte for byte
                        self.assertFalse(self.index.exists(), (n, token))        # nothing went into the gallery
                        self.assertNotEqual(rc, 0, err)
                    if ok is True:
                        known.append(w.bound())
                self.assertEqual(starts, [(False, None), (False, None)])          # both refused, bound to no run
                self.assertEqual(self.status(), there)                            # nothing was written over it
                if bad != 1e20:
                    self.assertIn('started is not a number', live_feed.status_problems(json.loads(there), 'slot'))

    def test_a_start_in_the_same_millisecond_takes_the_next_and_the_late_end_is_refused(self):
        # the control: the run there started this very millisecond; the new start takes the next one (.123 -> .124),
        # and the late end of the run before it is refused with the new run's status as it was
        for strict in (False, True):
            with self.subTest(strict=strict), mock.patch.object(live_feed.time, 'time', return_value=self.T):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=True)
                a.start('m')                                                      # the default run id
                b = live_feed.LiveSession(self.live, 'slot', strict=True)
                self.assertTrue(b.start('m'))
                self.assertEqual((a.bound()[:2], b.bound()[:2]), (('slot', 1777777777.123), ('slot', 1777777777.124)))
                b_bytes = self.status()
                rc, err = self.late_named_end(a.bound(), strict)
                self.assertEqual(self.status(), b_bytes)
                self.assertFalse(self.index.exists())
                self.assertEqual(rc, 1, err)
                self.assertIn('NOT RECORDED', err)

    def test_a_token_given_out_before_the_status_went_away_never_ends_the_run_started_since(self):
        # A's identity is given out (bound()) while A runs; then the slot's status goes away and B starts with the
        # default run id in the same millisecond, with no status there to follow: B has A's run id and start time, and
        # a start id of its own, so A's late end by that token is refused and B's status stays as it was
        for strict, how in [(s, h) for s in (False, True) for h in ('Python', 'command line')]:
            with self.subTest(strict=strict, named_from=how), \
                    mock.patch.object(live_feed.time, 'time', return_value=self.T):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=True)
                a.start('m')                                                      # the default run id
                token = a.bound()                                                 # given out while A runs
                (self.live / 'slot' / live_feed.STATUS).unlink()                  # the slot's status goes away
                b = live_feed.LiveSession(self.live, 'slot', strict=True)
                self.assertTrue(b.start('m'))
                b_bytes = self.status()
                if how == 'Python':
                    late = live_feed.LiveSession(self.live, 'slot', strict=strict, expect=token)
                    try:
                        got = quiet(late.finish, 'failed', 'late-A', **self.gallery())[0]
                    except (OSError, live_feed.Refused):
                        got = None                                                 # strict: refused
                    self.assertEqual(self.status(), b_bytes)                      # B, byte for byte
                    self.assertFalse(self.index.exists())                         # nothing went into the gallery
                    self.assertEqual(got, None if strict else {'written': False, 'gallery': None})
                    self.late_calls(late, strict)
                else:
                    rc, err = self.late_named_end(token, strict)
                    self.assertEqual(self.status(), b_bytes)
                    self.assertFalse(self.index.exists())
                    self.assertEqual(rc, 1, err)
                    self.assertIn('NOT RECORDED', err)
                self.assertEqual(b.bound()[:2], token[:2])                        # A's run id and start time
                self.assertNotEqual(b.bound(), token)                             # and an identity of its own

    def test_a_retry_refused_for_its_arguments_leaves_its_writer_bound_to_no_run(self):
        # A started; a retry of the same writer is refused for its arguments (no macro, a stall time of 0 or NaN) or
        # cannot read the status there (EIO): the writer is bound to no run from then on, so the hand-off it gives
        # (bound()) names none, and the end of the writer given it changes nothing
        real_read = Path.read_text
        state = {'fail': False}

        def eio(path, *args, **kwargs):
            if state['fail'] and path.name == live_feed.STATUS:
                raise OSError(errno.EIO, os.strerror(errno.EIO))
            return real_read(path, *args, **kwargs)
        retries = {'no macro': lambda w: w.start(''), 'a stall time of 0': lambda w: w.start('m', stall_after=0),
                   'a stall time of NaN': lambda w: w.start('m', stall_after=float('nan')),
                   'the status cannot be read (EIO)': lambda w: w.start('m')}
        for (what, retry), strict in [(r, s) for r in retries.items() for s in (False, True)]:
            with self.subTest(retry=what, strict=strict), mock.patch.object(Path, 'read_text', eio):
                self.fresh()
                a = live_feed.LiveSession(self.live, 'slot', strict=strict)
                self.assertIs(quiet(a.start, 'm', run='A')[0], True)
                a_bytes = self.status()
                got, raised = None, None
                state['fail'] = what.endswith('(EIO)')
                try:
                    got = quiet(retry, a)[0]
                except (live_feed.Refused, OSError) as exc:
                    raised = exc
                finally:
                    state['fail'] = False
                hand_off = live_feed.LiveSession(self.live, 'slot', strict=strict, expect=a.bound())
                try:
                    ended = quiet(hand_off.finish, 'failed', 'late-A', **self.gallery())[0]
                except (OSError, live_feed.Refused):
                    ended = None                                                   # strict: refused
                self.assertEqual(self.status(), a_bytes)                          # A, byte for byte
                self.assertFalse(self.index.exists())                             # nothing went into the gallery
                self.assertIsNone(a.bound())                                      # it names no run
                self.assertEqual(ended, None if strict else {'written': False, 'gallery': None})
                if strict or what != 'the status cannot be read (EIO)':
                    self.assertIsInstance(raised, live_feed.Refused)              # refused, raised
                else:
                    self.assertEqual((got, raised), (False, None))                # best effort: returned
                    self.assertIs(got, False)
                self.late_calls(a, strict)

    def test_a_stall_time_that_is_no_finite_number_above_0_is_refused_before_anything_is_written(self):
        # NaN, an infinity and 1e309 (read as one) pass a float conversion: a start with them wrote a status that its
        # own reader refuses, so the next start failed. Refused (exit 2, no run printed), nothing written
        for bad, there in [(b, t) for b in ('nan', 'inf', '1e309', '0') for t in (False, True)]:
            with self.subTest(stall_after=bad, status_there=there):
                self.fresh()
                path = self.live / 'slot' / live_feed.STATUS
                if there:
                    live_feed.LiveSession(self.live, 'slot', strict=True).start('m', run='A')
                before = path.read_bytes() if there else None
                rc, out, err = quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'slot', '--macro',
                                                      'one', '--stall-after', bad, '--print-run'])
                self.assertEqual(path.read_bytes() if path.exists() else None, before)    # absent, or as it was
                self.assertEqual((rc, out), (2, ''), err)                         # refused; no run named
                self.assertIs(live_feed.LiveSession(self.live, 'slot').start('m'), True)  # a normal start after it
        for bad in (float('nan'), float('inf'), 10 ** 400):
            with self.subTest(stall_after=repr(bad)[:12], case='from Python'):
                self.fresh()
                w = live_feed.LiveSession(self.live, 'slot')
                with self.assertRaises(live_feed.Refused):
                    w.start('m', stall_after=bad)
                self.assertFalse((self.live / 'slot' / live_feed.STATUS).exists())
                self.assertIsNone(w.bound())
        with self.subTest(case='an expected start time no float holds'):
            a = live_feed.LiveSession(self.live, 'slot', strict=True)
            a.start('m')
            with self.assertRaises(live_feed.Refused):
                live_feed.LiveSession(self.live, 'slot', expect=('slot', 10 ** 350) + tuple(a.bound()[2:]))

    def test_a_step_count_that_no_float_holds_is_refused_before_anything_is_written(self):
        # 10**350 as a step's number or count passes an int conversion, but the reader takes no such number: written,
        # the status was one its own reader refuses, and the next start failed. Refused (exit 2, no run printed), the
        # status absent or as it was, and a start after it is written
        huge = str(10 ** 350)
        calls = {'start --steps': ['start', '--macro', 'one', '--steps', huge, '--print-run'],
                 'step --n': ['step', '--n', huge, '--text', 'late'],
                 'step --of': ['step', '--n', '1', '--of', huge, '--text', 'late'],
                 'update --n': ['update', '--n', huge, '--text', 'late'],
                 'update --of': ['update', '--n', '1', '--of', huge, '--text', 'late']}
        for (what, call), there in [(c, t) for c in calls.items() for t in (False, True)]:
            if not there and not what.startswith('start'):
                continue                                                          # a step needs a started session
            with self.subTest(call=what, status_there=there):
                self.fresh()
                path = self.live / 'slot' / live_feed.STATUS
                if there:
                    live_feed.LiveSession(self.live, 'slot', strict=True).start('m', run='A', steps=4)
                before = path.read_bytes() if there else None
                rc, out, err = quiet(live_feed.main, call[:1] + ['--live', str(self.live), '--session', 'slot',
                                                                 '--strict'] + call[1:])
                self.assertEqual(path.read_bytes() if path.exists() else None, before)    # absent, or as it was
                self.assertEqual((rc, out), (2, ''), err)                         # refused; no run named
                rc, out, err = quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'slot', '--strict',
                                                      '--macro', 'm', '--steps', '3', '--print-run'])
                self.assertEqual(rc, 0, err)                                      # a start after it is written
                self.assertEqual(json.loads(path.read_bytes())['step'], {'n': 0, 'of': 3, 'text': ''})


@unittest.skipIf(os.name == 'nt', 'the stand-in ffmpeg is a shell script')
class GrabTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()
        self.png = self.tmp / 'still.png'
        self.png.write_bytes(PNG)
        self.args = self.tmp / 'args.txt'
        self.ffmpeg = self.tmp / 'ffmpeg'
        self.ffmpeg.write_text('#!/bin/sh\necho "$@" >> "%s"\ncat "%s"\n' % (self.args, self.png), encoding='utf-8')
        self.ffmpeg.chmod(0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_one_still_of_the_screen_through_ffmpeg(self):
        s = live_feed.LiveSession(self.live, 'g1', strict=True)
        s.start('m')
        self.assertEqual(live_feed.grab(s, str(self.ffmpeg), ':99', width=512, size='1280x960'), 1)
        self.assertEqual((self.live / 'g1' / 'frame.png').read_bytes(), PNG)
        used = self.args.read_text(encoding='utf-8')
        self.assertIn('-f x11grab -video_size 1280x960 -i :99 -frames:v 1 -vf scale=512:-2', used)
        self.assertIn('-f image2pipe -c:v mjpeg -', used)
        # every S seconds until the session ends (here: --for)
        rc, out, _ = quiet(live_feed.main, ['grab', '--live', str(self.live), '--session', 'g1', '--input', ':99',
                                            '--ffmpeg', str(self.ffmpeg), '--every', '0.05', '--for', '0.3'])
        self.assertEqual(rc, 0)
        self.assertGreaterEqual(int(re.search(r'(\d+) still', out).group(1)), 2)
        s.finish('passed')
        rc, out, _ = quiet(live_feed.main, ['grab', '--live', str(self.live), '--session', 'g1', '--input', ':99',
                                            '--ffmpeg', str(self.ffmpeg), '--every', '0.05'])
        self.assertIn('1 still', out)                                            # the ended session stops the loop
        self.assertEqual(quiet(live_feed.main, ['grab', '--live', str(self.live), '--session', 'nope', '--input', ':99',
                                                '--ffmpeg', str(self.ffmpeg)])[0], 2)


class ServerTests(unittest.TestCase):
    """The /live/ endpoints through a real server on a free port of this machine."""

    SAVED = ('live_dir', 'live_fixed', 'live_settings', 'live_keep_hours', 'live_looked', 'live_seen', 'live_error',
             'live_cache')

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.live = cls.tmp / 'live'
        cls.live.mkdir()
        make_fixture(cls.live)
        H = toolkit_serve.Handler
        cls.saved = {name: getattr(H, name) for name in cls.SAVED}
        H.live_dir, H.live_fixed, H.live_settings, H.live_cache = cls.live.resolve(), True, None, (None, 0.0, None)
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        for name, value in cls.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(cls.tmp, True)

    def setUp(self):
        toolkit_serve.Handler.live_cache = (None, 0.0, None)                    # the one-second listing cache, skipped here

    def get(self, path, headers=None, method='GET', body=None):
        req = urllib.request.Request(self.base + path, headers=headers or {}, method=method, data=body)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_the_listing(self):
        status, headers, body = self.get('/live/sessions.json')
        self.assertEqual(status, 200)
        self.assertIn('no-store', headers.get('Cache-Control', ''))
        doc = json.loads(body)
        fixture = [(r['id'], r['shown']) for r in doc['sessions'] if r['id'] in ('run-a', 'run-b', 'run-c')]   # others: the tests below
        self.assertEqual(fixture, [('run-a', 'running'), ('run-b', 'running'), ('run-c', 'passed')])
        self.assertEqual([r['run'] for r in doc['sessions'] if r['id'] == 'run-c'], ['lockpick-run'])
        cfg = json.loads(self.get('/live/config.json')[2])
        self.assertEqual((cfg['folder'], cfg['can_set'], cfg['set_command'], cfg['path']), (True, False, None, str(self.live.resolve())))

    def test_a_picture_is_served_whole_with_an_etag(self):
        status, headers, body = self.get('/live/frame/run-a?v=1')
        self.assertEqual((status, headers['Content-Type'], body), (200, 'image/png', PNG))
        etag = headers['ETag']
        status, _, body = self.get('/live/frame/run-a', {'If-None-Match': etag})
        self.assertEqual((status, body), (304, b''))
        status, headers, body = self.get('/live/frame/run-c')
        self.assertEqual((status, headers['Content-Type'], body), (200, 'image/jpeg', JPEG))
        self.assertEqual(self.get('/live/frame/run-b')[0], 404)                 # no picture yet

    def test_a_half_written_picture_and_temporary_files_are_never_served(self):
        folder = self.live / 'run-h'
        folder.mkdir()
        s = live_feed.LiveSession(self.live, 'run-h', strict=True)
        s.start('m')
        (folder / 'frame.png').write_bytes(PNG[:30])                            # written in place, caught half way
        (folder / '.frame.png.abc.part').write_bytes(PNG)                       # a writer's temporary file
        status, _, body = self.get('/live/frame/run-h')
        self.assertEqual(status, 404)
        self.assertIn(b'being written', body)
        for path in ('/live/frame/.frame.png.abc.part', '/live/frame/run-h/.frame.png.abc.part', '/live/run-h/frame.png',
                     '/live/run-h/status.json', '/live/frame/run-h/frame.png'):
            self.assertIn(self.get(path)[0], (400, 404), path)
        (folder / 'frame.png').write_bytes(PNG)
        self.assertEqual(self.get('/live/frame/run-h')[2], PNG)

    def test_nothing_outside_the_live_folder_and_nothing_written(self):
        (self.tmp / 'secret.png').write_bytes(PNG)
        for path in ('/live/frame/..', '/live/frame/../secret.png', '/live/frame/%2e%2e', '/live/frame/..%2fsecret.png',
                     '/live/../secret.png', '/live/frame/run-a%2f..%2f..%2fsecret.png', '/live/frame/'):
            self.assertIn(self.get(path)[0], (400, 404), path)
        for method in ('POST', 'PUT', 'DELETE', 'PATCH'):
            self.assertIn(self.get('/live/sessions.json', {'Content-Type': 'text/plain'}, method, b'{}')[0], (405, 501), method)

    def test_without_a_live_folder(self):
        H = toolkit_serve.Handler
        saved = H.live_dir
        H.live_dir = None
        try:
            cfg = json.loads(self.get('/live/config.json')[2])
            self.assertFalse(cfg['folder'])
            self.assertEqual(self.get('/live/sessions.json')[0], 404)
            self.assertEqual(self.get('/live/frame/run-a')[0], 404)
        finally:
            H.live_dir = saved


class SettingsTests(unittest.TestCase):
    """A Toolkit started without --live shows the folder its settings file names ("live", written by tools/live_feed.py
    settings), read again when the file changes; the server never writes the file."""

    SAVED = ServerTests.SAVED

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.live = cls.tmp / 'my live'
        cls.live.mkdir()
        make_fixture(cls.live)
        cls.settings = cls.tmp / 'settings' / 'settings.json'
        H = toolkit_serve.Handler
        cls.saved = {name: getattr(H, name) for name in cls.SAVED}
        H.live_dir, H.live_fixed, H.live_settings, H.live_cache = None, False, cls.settings, (None, 0.0, None)
        H.live_seen = H.live_looked = H.live_error = None
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        for name, value in cls.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(cls.tmp, True)

    def call(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    @staticmethod
    def look_again():
        toolkit_serve.Handler.live_looked = None                               # the two seconds between looks, skipped here
        toolkit_serve.Handler.live_cache = (None, 0.0, None)

    def test_the_settings_command_sets_the_folder_and_the_server_follows_the_file(self):
        self.look_again()
        cfg = self.call('/live/config.json')[1]
        self.assertEqual((cfg['folder'], cfg['can_set'], cfg['settings']), (False, True, str(self.settings)))
        self.assertIn('python3 tools/live_feed.py settings --live ', cfg['set_command'])
        self.assertIn('--settings ', cfg['set_command'])                        # a settings file other than the default
        self.assertNotIn('--settings', toolkit_serve.live_settings_command(toolkit_serve.default_settings()))
        self.assertEqual(self.call('/live/sessions.json')[0], 404)
        # what is wrong is said, and nothing is written
        for folder, says in (('my live', 'full path'), (str(self.tmp / 'nowhere'), 'existing folder'), ('', 'no live folder')):
            with self.assertRaises(live_feed.Refused) as refused:
                live_feed.write_settings(folder, self.settings)
            self.assertIn(says, str(refused.exception))
        self.assertFalse(self.settings.exists())
        # the command keeps the file's other keys (the gallery's place) and writes the live folder
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"gallery_posters": {"every": 0}}\n', encoding='utf-8', newline='\n')
        rc, out, err = quiet(live_feed.main, ['settings', '--live', str(self.live), '--settings', str(self.settings)])
        self.assertEqual(rc, 0, err)
        self.assertIn('live settings: the live folder', out)
        kept = json.loads(self.settings.read_text(encoding='utf-8'))
        self.assertEqual(kept, {'gallery_posters': {'every': 0}, 'live': {'folder': str(self.live.resolve())}})
        # the running server shows it without a restart
        self.look_again()
        cfg = self.call('/live/config.json')[1]
        self.assertEqual((cfg['folder'], cfg['path']), (True, str(self.live.resolve())))
        self.assertEqual([r['id'] for r in self.call('/live/sessions.json')[1]['sessions']], ['run-a', 'run-b', 'run-c'])
        # a folder the server cannot use: the reason is shown and nothing is listed
        self.settings.write_text(json.dumps({'live': {'folder': str(self.tmp / 'gone')}}), encoding='utf-8', newline='\n')
        self.look_again()
        cfg = self.call('/live/config.json')[1]
        self.assertFalse(cfg['folder'])
        self.assertIn('existing folder', cfg['settings_error'])
        # a settings file that cannot be read is left as it is
        self.settings.write_text('{not json', encoding='utf-8', newline='\n')
        rc, _, err = quiet(live_feed.main, ['settings', '--live', str(self.live), '--settings', str(self.settings)])
        self.assertEqual(rc, 2)
        self.assertIn('cannot be read', err)
        self.assertEqual(self.settings.read_text(encoding='utf-8'), '{not json')


class StartTests(unittest.TestCase):
    """The server's start options for the Live Feed: --live alone is enough to start; a --live that is not a folder is
    refused. (The start sets the server's class settings, so every one is put back after each test.)"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.kept = {k: v for k, v in vars(toolkit_serve.Handler).items() if not k.startswith('__')}

    def tearDown(self):
        for k, v in self.kept.items():
            setattr(toolkit_serve.Handler, k, v)
        shutil.rmtree(self.tmp, True)

    def start(self, *args):
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            toolkit_serve.main(list(args) + ['--settings', str(self.tmp / 'settings.json'), '--port', '0'])
        return err.getvalue()

    def test_the_start_options(self):
        self.assertIn('--live wants an existing folder', self.start('--live', str(self.tmp / 'no such folder')))
        self.assertIn('--live DIR', self.start())                               # nothing to serve: --live is named
        # --live alone passes the "something to serve" check: the start stops only at a later, unrelated option
        live = self.tmp / 'live'
        live.mkdir()
        said = self.start('--live', str(live), '--mesh-data-files', str(self.tmp))
        self.assertIn('need --mesh-cache DIR', said)
        self.assertNotIn('give --data DIR', said)
        self.assertEqual(toolkit_serve.Handler.live_dir, live.resolve())
        self.assertTrue(toolkit_serve.Handler.live_fixed)


CAPTURE = {'DISPLAY': ':61', 'HOME': '/out/home', 'XDG_RUNTIME_DIR': '/out/home/run'}


def video_session(live, session='run-v', **opts):
    """A running session started with video, as a session in container aw-run-1 records it."""
    s = live_feed.LiveSession(live, session, strict=True)
    cap = live_feed.video_capture('/live', env=CAPTURE, size='1024x768', audio='aw.monitor', container='aw-run-1',
                                  tool='/out/live_feed.py')
    s.start('quests/main/one', steps=3, video=cap, **opts)
    s.step(1, 'walk to the door')
    return s


def drain(viewer):
    out = b''
    while True:
        data = viewer.get(0)
        if not data:
            return out
        out += data


def cluster_parts(cluster):
    """[(element id, body)] of a cluster's children."""
    _, n1 = live_feed.read_vint(cluster, 0, True)
    _, n2 = live_feed.read_vint(cluster, n1, False)
    return [(eid, cluster[body:end]) for eid, _, body, end in live_feed.ebml_children(cluster, n1 + n2, len(cluster))]


def has_vp8():
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        return False
    r = subprocess.run([ffmpeg, '-hide_banner', '-encoders'], capture_output=True, text=True)
    return ' libvpx ' in r.stdout and ' libopus ' in r.stdout


class VideoTests(unittest.TestCase):
    """The live video's session side (tools/live_feed.py): what a session started with video records, the encoder's
    command for the screen and for the test pattern, and how the encoder ends."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_what_a_session_started_with_video_records(self):
        cap = live_feed.video_capture('/live', env=CAPTURE, size='1024x768', audio='aw.monitor', container='aw-run-1',
                                      tool='/out/live_feed.py')
        self.assertEqual(cap, {'display': ':61', 'size': '1024x768', 'audio': 'aw.monitor', 'home': '/out/home',
                               'runtime': '/out/home/run', 'container': 'aw-run-1', 'tool': '/out/live_feed.py',
                               'live': str(Path('/live').resolve())})
        env = dict(CAPTURE, LIVE_CONTAINER='aw-engine-smoke-run')
        self.assertEqual(live_feed.video_capture('/live', env=env)['container'], 'aw-engine-smoke-run')
        self.assertIn('warp', live_feed.video_capture('/live', env=dict(CAPTURE, WARP='1'))['off'])
        self.assertIn('no X display', live_feed.video_capture('/live', env={})['off'])
        self.assertIn('cannot be recorded', live_feed.video_capture('/live', env=dict(CAPTURE, HOME='/out/../etc'))['off'])
        for bad in ({'display': 'x'}, {'display': ':1', 'tool': 'relative.py'}, {'display': ':1', 'container': 'a b'},
                    {'display': ':1', 'what': 1}, {'off': 'x', 'display': ':1'}, {'size': '1024x768'}):
            with self.assertRaises(live_feed.Refused, msg=bad):
                live_feed.clean_video(bad)
        s = video_session(self.live)
        doc = json.loads((self.live / 'run-v' / 'status.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['video']['display'], ':61')
        self.assertEqual(live_feed.status_problems(doc, 'run-v'), [])
        rows = {r['id']: r for r in live_feed.list_sessions(self.live)['sessions']}
        self.assertEqual(rows['run-v']['video'], {'on': True, 'audio': True})             # where it runs is not listed
        s.finish('passed')
        # the command line: --video from the environment, --video-off with its reason, nothing without either
        saved = dict(os.environ)
        try:
            os.environ.update(CAPTURE, LIVE_CONTAINER='aw-run-2')
            os.environ.pop('WARP', None)
            self.assertEqual(quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'run-w', '--macro', 'm',
                                                    '--video', '--video-size', '1024x768', '--video-audio', 'aw.monitor'])[0], 0)
            self.assertEqual(quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'run-x', '--macro', 'm',
                                                    '--video-off', 'a timing run'])[0], 0)
            self.assertEqual(quiet(live_feed.main, ['start', '--live', str(self.live), '--session', 'run-y', '--macro', 'm'])[0], 0)
        finally:
            os.environ.clear()
            os.environ.update(saved)
        rows = {r['id']: r for r in live_feed.list_sessions(self.live)['sessions']}
        w = json.loads((self.live / 'run-w' / 'status.json').read_text(encoding='utf-8'))['video']
        self.assertEqual((w['display'], w['audio'], w['container'], w['size']), (':61', 'aw.monitor', 'aw-run-2', '1024x768'))
        self.assertTrue(w['tool'].endswith('live_feed.py'))
        self.assertEqual(rows['run-x']['video'], {'off': 'a timing run'})
        self.assertNotIn('video', rows['run-y'])

    def test_the_encoder_command_for_the_screen_and_for_the_test_pattern(self):
        cap = live_feed.video_capture('/live', env=CAPTURE, size='1024x768', audio='aw.monitor', container='c')
        cmd = ' '.join(live_feed.video_command(cap))
        self.assertIn('-f x11grab -draw_mouse 0 -framerate 25 -video_size 1024x768 -i :61 '
                      '-f pulse -thread_queue_size 1024 -i aw.monitor -map 0:v -map 1:a', cmd)
        self.assertIn('-c:v libvpx -deadline realtime -cpu-used 8 -b:v 1000k', cmd)
        self.assertIn('-g 25 -keyint_min 25 -lag-in-frames 0', cmd)
        self.assertIn('-threads 2', cmd)
        self.assertIn('-c:a libopus -b:a 64k', cmd)
        self.assertTrue(cmd.endswith('-f webm -live 1 -write_crc32 0 -cluster_time_limit 250 -cluster_size_limit 1000000 '
                                     '-flush_packets 1 pipe:1'), cmd)
        self.assertNotIn('lavfi', cmd)
        test = ' '.join(live_feed.video_command(cap, test_pattern=True, fps=15, kbps=800))
        self.assertIn('-re -f lavfi -i testsrc2=size=1024x768:rate=15 -re -f lavfi -i sine=frequency=440:sample_rate=48000', test)
        self.assertIn('-b:v 800k', test)
        self.assertNotIn('x11grab', test)
        mute = live_feed.video_command(dict(cap, audio='none'))
        self.assertNotIn('pulse', mute)
        self.assertNotIn('1:a', mute)
        self.assertNotIn('libopus', mute)
        self.assertNotIn('-video_size', live_feed.video_command({'display': ':61'}))       # no size: the whole screen
        with self.assertRaises(live_feed.Refused):
            live_feed.video_command({'off': 'a timing run'})
        with self.assertRaises(live_feed.Refused):
            live_feed.video_command(cap, fps=500)
        # no file anywhere: the stream goes to standard output, the command writes nothing else
        for c in (cmd, test):
            self.assertNotRegex(c, r'(\.webm|\.mp4|\.mkv|-y |segment|hls|delete)')

    def fake_ffmpeg(self, body='while :; do printf x; sleep 0.05; done'):
        args = self.tmp / 'ffmpeg-args.txt'
        f = self.tmp / 'ffmpeg'
        f.write_text('#!/bin/sh\necho "nice=$(nice) $*" >> "%s"\ntrap \'echo stopped >> "%s"; exit 0\' INT TERM\n%s\n'
                     % (args, args, body), encoding='utf-8')
        f.chmod(0o755)
        return f, args

    def video(self, *extra, stdin=subprocess.PIPE):
        cmd = [sys.executable, '-B', str(ROOT / 'tools' / 'live_feed.py'), 'video', '--live', str(self.live),
               '--session', 'run-v'] + list(extra)
        return subprocess.Popen(cmd, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_the_encoder_runs_at_the_lowest_priority_and_ends_with_its_lease_the_session_or_its_time(self):
        if os.name != 'posix' or not shutil.which('nice'):
            self.skipTest('a POSIX system with nice')
        ffmpeg, args = self.fake_ffmpeg()
        s = video_session(self.live)
        # the relay closes its end (the viewers left): the encoder is asked to stop, and the process ends
        p = self.video('--ffmpeg', str(ffmpeg), '--lease', 'stdin')
        time.sleep(0.6)
        p.stdin.close()
        p.stdin = None
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn(b'x', out)                                                    # the stream went to standard output
        self.assertIn(b'the relay closed its end', err)
        said = args.read_text(encoding='utf-8')
        self.assertIn('nice=19 ', said)
        self.assertIn('-f x11grab', said)
        self.assertIn('stopped', said)                                              # asked, not killed
        # the time given
        p = self.video('--ffmpeg', str(ffmpeg), '--for', '0.5', stdin=subprocess.DEVNULL)
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn(b'the time given is over', err)
        # the session ends
        p = self.video('--ffmpeg', str(ffmpeg), '--test-pattern', stdin=subprocess.DEVNULL)
        time.sleep(0.5)
        s.finish('passed', 'done')
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn(b'the session ended (passed)', err)
        self.assertIn('-f lavfi', args.read_text(encoding='utf-8'))
        # an ended session, a session without video, one whose video is off: refused before anything runs
        before = args.read_text(encoding='utf-8')
        for session, says in (('run-v', b'has ended'), ('run-n', b'without video'), ('run-o', b'has no video')):
            if session == 'run-n':
                live_feed.LiveSession(self.live, 'run-n', strict=True).start('m')
            if session == 'run-o':
                live_feed.LiveSession(self.live, 'run-o', strict=True).start('m', video={'off': 'a timing run'})
            p = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'live_feed.py'), 'video', '--live',
                                str(self.live), '--session', session, '--ffmpeg', str(ffmpeg)], capture_output=True, timeout=20)
            self.assertEqual(p.returncode, 2, session)
            self.assertIn(says, p.stderr)
        self.assertEqual(args.read_text(encoding='utf-8'), before)
        # ffmpeg that ends by itself: its status
        video_session(self.live, 'run-z')
        ffmpeg, _ = self.fake_ffmpeg('exit 3')
        p = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'live_feed.py'), 'video', '--live',
                            str(self.live), '--session', 'run-z', '--ffmpeg', str(ffmpeg)], capture_output=True, timeout=20)
        self.assertEqual(p.returncode, 3)
        self.assertIn(b'ended by itself', p.stderr)

    def test_the_relay_runs_only_the_encoder_in_the_session_s_container(self):
        w = {'session': 'run-v', 'container': 'aw-run-1', 'tool': '/out/live_feed.py', 'live': '/live', 'viewers': 1}
        self.assertEqual(live_feed.relay_command(w), ['docker', 'exec', '-i', 'aw-run-1', 'python3', '/out/live_feed.py',
                                                      'video', '--live', '/live', '--session', 'run-v', '--lease', 'stdin'])
        local = live_feed.relay_command(w, 'local')
        self.assertEqual(local[:2], [sys.executable, str(ROOT / 'tools' / 'live_feed.py')])
        self.assertEqual(local[2:], ['video', '--live', '/live', '--session', 'run-v', '--lease', 'stdin'])
        for bad in (dict(w, session='../x'), dict(w, container='a;rm'), dict(w, tool='/out/../../bin/sh'),
                    dict(w, tool='sh'), dict(w, container=None)):
            with self.assertRaises(live_feed.Refused, msg=bad):
                live_feed.relay_command(bad)
        with self.assertRaises(live_feed.Refused):
            live_feed.relay_command(w, 'ssh')


class VideoHubTests(unittest.TestCase):
    """The server's live video in memory (tools/live_feed.py VideoHub, WebmFollower) on a WebM stream made here."""

    def test_a_late_viewer_gets_the_header_and_the_stream_from_the_newest_keyframe(self):
        header, clusters = live_feed.synthetic_webm(8, 3)
        hub = live_feed.VideoHub()
        with self.assertRaises(live_feed.Refused):
            hub.start_feed('run-v')                                                 # nobody watches: no stream
        a = hub.join('run-v')
        token = hub.start_feed('run-v')
        with self.assertRaises(live_feed.Refused):
            hub.start_feed('run-v')                                                 # one feed per session
        stream = header + b''.join(clusters[:5])
        for i in range(0, len(stream), 7):                                          # in pieces that cut elements
            self.assertTrue(hub.feed(token, stream[i:i + 7]))
        self.assertEqual(drain(a), stream)                                          # the first viewer: from the start
        b = hub.join('run-v')
        got = drain(b)
        parts = live_feed.WebmFollower().feed(got)
        self.assertEqual(parts[0], ('header', header, None))
        self.assertEqual(len(parts), 3)                                             # cluster 3 from its keyframe, then 4
        first = parts[1][1]
        self.assertEqual(parts[1][2], first)                                        # it starts at its keyframe
        kids = cluster_parts(first)
        self.assertEqual([k for k, _ in kids], [live_feed.TIMECODE_ID, live_feed.SIMPLE_BLOCK_ID])
        self.assertEqual(int.from_bytes(kids[0][1], 'big'), 750)                    # its time kept
        self.assertEqual(kids[1][1][0], 0x81)                                       # the video block, track 1
        self.assertEqual(parts[2][1], clusters[4])
        hub.feed(token, clusters[5])
        self.assertEqual((drain(a), drain(b)), (clusters[5], clusters[5]))
        hub.leave(a)
        self.assertEqual(hub.info('run-v'), {'viewers': 1, 'feeding': True})
        self.assertIsNone(a.get(0))
        hub.end_feed(token, 'the stream ended')
        self.assertIsNone(b.get(0))                                                 # the viewer's stream ends with it
        hub.leave(b)
        self.assertEqual(hub.info('run-v'), {'viewers': 0, 'feeding': False})

    def test_nobody_watching_ends_the_feed_and_limits_hold(self):
        t = [100.0]
        hub = live_feed.VideoHub(clock=lambda: t[0])
        header, clusters = live_feed.synthetic_webm(4, 2)
        v = hub.join('run-v')
        token = hub.start_feed('run-v')
        self.assertEqual(hub.wanted(), {'run-v': {'viewers': 1, 'feeding': True}})
        hub.leave(v)
        t[0] += live_feed.LINGER_S - 1
        self.assertTrue(hub.feed(token, header))                                    # a viewer may come straight back
        self.assertIn('run-v', hub.wanted())
        t[0] += 2
        self.assertFalse(hub.feed(token, clusters[0]))                              # nobody watches: the feed ends
        hub.end_feed(token, 'nobody watches')
        self.assertEqual(hub.wanted(), {})
        self.assertEqual(hub.channels, {})                                          # nothing kept
        with mock.patch.object(live_feed, 'VIEWER_MAX_BYTES', 1000):
            slow = hub.join('run-s')
            token = hub.start_feed('run-s')
            hub.feed(token, header + b''.join(clusters))
            for _ in range(10):
                hub.feed(token, clusters[2])
            self.assertIsNone(slow.get(0))                                          # too far behind: cut off
            self.assertIn('behind', slow.closed)
            hub.leave(slow)
            hub.end_feed(token)
        with mock.patch.object(live_feed, 'MAX_VIEWERS', 2):
            hub.join('run-1'), hub.join('run-2')
            with self.assertRaises(live_feed.Refused):
                hub.join('run-3')
        with self.assertRaises(live_feed.Refused):
            hub.join('../x')
        hub2 = live_feed.VideoHub()
        hub2.join('run-v')
        token = hub2.start_feed('run-v')
        with self.assertRaises(ValueError):
            hub2.feed(token, b'this is not a WebM stream at all')


class VideoServerTests(unittest.TestCase):
    """The live video through a real server on a free port of this machine: /live/video/<session> for the players,
    /live/wanted.json and POST /live/feed/<session> for the relay, on a WebM stream made here."""

    SAVED = ServerTests.SAVED + ('live_video', 'live_relay_seen')

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.live = cls.tmp / 'live'
        cls.live.mkdir()
        make_fixture(cls.live)
        video_session(cls.live)
        H = toolkit_serve.Handler
        cls.saved = {name: getattr(H, name) for name in cls.SAVED}
        H.live_dir, H.live_fixed, H.live_settings, H.live_cache = cls.live.resolve(), True, None, (None, 0.0, None)
        H.live_video, H.live_relay_seen = live_feed.VideoHub(), None
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_address[1]
        cls.base = 'http://127.0.0.1:%d' % cls.port
        cls.patches = [mock.patch.object(live_feed, 'LINGER_S', 0.6), mock.patch.object(live_feed, 'FEED_WAIT_S', 3.0)]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()
        cls.server.shutdown()
        cls.server.server_close()
        for name, value in cls.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(cls.tmp, True)

    def setUp(self):
        toolkit_serve.Handler.live_cache = (None, 0.0, None)

    def get_json(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def until(self, check, what, seconds=10.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            got = check()
            if got:
                return got
            time.sleep(0.05)
        self.fail('not within %gs: %s' % (seconds, what))

    def viewer(self):
        """A player: its socket (shut down to close the player) and a thread that collects what it gets."""
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        conn.connect()
        box = {'data': b'', 'status': None}
        sock = conn.sock

        def run():
            try:
                conn.request('GET', '/live/video/run-v')
                r = conn.getresponse()
                box['status'], box['type'] = r.status, r.getheader('Content-Type')
                while True:
                    data = r.read1(65536) if hasattr(r, 'read1') else r.read(1)
                    if not data:
                        break
                    box['data'] += data
            except OSError:
                pass
            box['done'] = True
        threading.Thread(target=run, daemon=True).start()
        return sock, box

    @staticmethod
    def close_player(sock):
        sock.shutdown(socket.SHUT_RDWR)
        sock.close()

    def feeder(self, headers=None):
        headers = headers or {'Content-Type': 'video/webm', 'Transfer-Encoding': 'chunked'}
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        conn.putrequest('POST', '/live/feed/run-v', skip_host='Host' in headers, skip_accept_encoding=True)
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.endheaders()
        return conn

    @staticmethod
    def send(conn, data):
        conn.send(b'%x\r\n' % len(data) + data + b'\r\n')

    def test_players_a_late_joiner_and_the_end_when_nobody_watches(self):
        header, clusters = live_feed.synthetic_webm(12, 3)
        a_sock, a = self.viewer()
        wanted = self.until(lambda: self.get_json('/live/wanted.json')[1]['sessions'], 'the session is wanted')
        self.assertEqual(wanted, [{'session': 'run-v', 'viewers': 1, 'feeding': False, 'container': 'aw-run-1',
                                   'tool': '/out/live_feed.py', 'live': str(Path('/live').resolve())}])
        feed = self.feeder()
        stream = header + b''.join(clusters[:5])
        for i in range(0, len(stream), 50):
            self.send(feed, stream[i:i + 50])
        self.until(lambda: a['data'] == stream, 'the first player gets the stream from its start')
        self.assertEqual((a['status'], a['type']), (200, 'video/webm'))
        rows = {r['id']: r for r in self.get_json('/live/sessions.json')[1]['sessions']}
        self.assertEqual(rows['run-v']['video'], {'on': True, 'audio': True, 'viewers': 1, 'feeding': True})
        self.assertNotIn('video', rows['run-a'])
        self.assertEqual(self.get_json('/live/sessions.json')[1]['video_relay']['there'], True)
        self.assertEqual(self.get_json('/live/wanted.json')[1]['sessions'][0]['feeding'], True)
        b_sock, b = self.viewer()
        self.until(lambda: b['data'].startswith(header) and len(live_feed.WebmFollower().feed(b['data'])) == 3,
                   'the late player gets the header, cluster 3 from its keyframe and cluster 4')
        late = live_feed.WebmFollower().feed(b['data'])
        self.assertEqual(int.from_bytes(cluster_parts(late[1][1])[0][1], 'big'), 750)
        self.send(feed, clusters[5])
        self.until(lambda: a['data'].endswith(clusters[5]) and b['data'].endswith(clusters[5]), 'both get the next one')
        # a player closes: its thread ends at the next write
        self.close_player(a_sock)
        n = 6
        while toolkit_serve.Handler.live_video.info('run-v')['viewers'] != 1 and n < 12:
            self.send(feed, clusters[n])
            n += 1
            time.sleep(0.1)
        self.assertEqual(toolkit_serve.Handler.live_video.info('run-v'), {'viewers': 1, 'feeding': True})
        # the last one closes: after the linger the server ends the feed, and the relay is told why
        self.close_player(b_sock)
        answer = None
        for _ in range(100):
            try:
                self.send(feed, clusters[11])
            except OSError:
                break
            if select.select([feed.sock], [], [], 0.1)[0]:
                break
        try:
            r = feed.getresponse()
            answer = json.loads(r.read())
        except (OSError, http.client.HTTPException):
            answer = None
        if answer is not None:
            self.assertEqual((answer['ok'], answer['ended']), (True, 'nobody watches'))
        feed.close()
        self.until(lambda: not toolkit_serve.Handler.live_video.info('run-v')['feeding'], 'the feed has ended')
        self.until(lambda: self.get_json('/live/wanted.json')[1]['sessions'] == [], 'nobody wants it')
        self.assertEqual(toolkit_serve.Handler.live_video.channels, {})

    def test_what_is_refused(self):
        H = toolkit_serve.Handler
        # players: a session that cannot be watched is a 404 at once; with no stream a 503 after the wait
        for session, says in (('run-a', 'without video'), ('run-c', 'has ended'), ('nope', 'no status')):
            status, body = self.get_json('/live/video/' + session)
            self.assertEqual(status, 404, session)
            self.assertIn(says, body['error'])
        for path in ('/live/video/%2e%2e', '/live/video/..%2frun-v', '/live/video/'):
            with self.assertRaises(urllib.error.HTTPError, msg=path) as e:
                urllib.request.urlopen(self.base + path, timeout=10)
            self.assertIn(e.exception.code, (400, 404), path)
        H.live_relay_seen = None
        started = time.monotonic()
        status, body = self.get_json('/live/video/run-v')
        self.assertEqual(status, 503)
        self.assertIn('no relay', body['error'])
        self.assertGreaterEqual(time.monotonic() - started, 2.5)
        self.until(lambda: H.live_video.info('run-v')['viewers'] == 0, 'the waiting player left')
        self.until(lambda: self.get_json('/live/wanted.json')[1]['sessions'] == [], 'nobody wants it after the linger')
        # feeds: only a program on this machine, never a page, only for a session someone watches
        good = {'Content-Type': 'video/webm', 'Transfer-Encoding': 'chunked'}
        for headers, code in ((dict(good, **{'Content-Type': 'text/plain'}), 415),
                              (dict(good, Origin='http://127.0.0.1:%d' % self.port), 403),
                              (dict(good, **{'Sec-Fetch-Site': 'same-origin'}), 403),
                              (dict(good, Host='example.org'), 403),
                              ({'Content-Type': 'video/webm'}, 411),
                              (good, 409)):                                         # nobody watches
            conn = self.feeder(headers)
            if 'Transfer-Encoding' in headers:
                conn.send(b'0\r\n\r\n')
            r = conn.getresponse()
            self.assertEqual(r.status, code, headers)
            r.read()
            conn.close()
        for session in ('run-c', 'run-a', 'nope'):
            conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
            conn.request('POST', '/live/feed/' + session, body=b'', headers={'Content-Type': 'video/webm'})
            self.assertEqual(conn.getresponse().status, 409, session)
            conn.close()
        status, _ = self.get_json('/live/feed/run-v')
        self.assertEqual(status, 404)                                               # a GET is no feed
        self.assertFalse(H.live_video.info('run-v')['feeding'])


@unittest.skipUnless(has_vp8(), 'ffmpeg with libvpx and libopus')
class RelayTests(unittest.TestCase):
    """The whole way with a real encoder on the test pattern: a player opens, the relay (live_feed.py relay, here
    running the encoder on this machine) starts live_feed.py video, the player gets a live WebM from a keyframe, and
    when the player closes, the feed and the encoder end."""

    SAVED = VideoServerTests.SAVED

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.live = self.tmp / 'live'
        self.live.mkdir()
        s = live_feed.LiveSession(self.live, 'run-v', strict=True)
        cap = live_feed.video_capture(self.live, env=CAPTURE, size='640x480', audio='aw.monitor', container='here')
        s.start('quests/main/one', video=cap)
        H = toolkit_serve.Handler
        self.saved = {name: getattr(H, name) for name in self.SAVED}
        H.live_dir, H.live_fixed, H.live_settings, H.live_cache = self.live.resolve(), True, None, (None, 0.0, None)
        H.live_video, H.live_relay_seen = live_feed.VideoHub(), None
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d' % self.server.server_address[1]
        self.patch = mock.patch.object(live_feed, 'LINGER_S', 1.0)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(self.tmp, True)

    def test_a_player_opens_the_stream_and_closing_it_ends_the_encoder(self):
        stop, said = threading.Event(), []
        relay = threading.Thread(target=live_feed.relay, args=(self.base, 'local'),
                                 kwargs={'extra': ['--test-pattern'], 'stop': stop, 'poll_s': 0.2, 'log': said.append},
                                 daemon=True)
        relay.start()
        try:
            opened = time.monotonic()
            with urllib.request.urlopen(self.base + '/live/video/run-v', timeout=30) as r:
                self.assertEqual(r.headers['Content-Type'], 'video/webm')
                data = r.read(4096)
                first = time.monotonic() - opened
                while len(live_feed.WebmFollower().feed(data)) < 3 and time.monotonic() - opened < 20:
                    data += r.read1(65536) if hasattr(r, 'read1') else r.read(4096)
            parts = live_feed.WebmFollower().feed(data)
            self.assertEqual(parts[0][0], 'header')
            self.assertEqual(parts[1][0], 'cluster')
            self.assertIsNotNone(parts[1][2])                                       # the first cluster has a keyframe
            # the encoder's first bytes well inside the 30 s open timeout; 15 s failed at 15.4 s on a fully loaded
            # build host (TOOLKIT-LIVE-TEST-FIRST-BYTE-UNDER-LOAD-76), so the bound leaves room for a busy machine
            self.assertLess(first, 25)
            # the player is closed: within the linger and the encoder's stop time, nothing runs any more
            end = time.monotonic() + live_feed.LINGER_S + live_feed.RELAY_STOP_S + 10
            while time.monotonic() < end and not any('bytes sent' in line for line in said):
                time.sleep(0.1)
            done = [line for line in said if 'bytes sent' in line]
            self.assertTrue(done, said)
            self.assertIn('nobody watches', done[0])
            self.assertIn('the relay closed its end', done[0])                     # the encoder ended by its lease
            self.assertFalse(toolkit_serve.Handler.live_video.info('run-v')['feeding'])
            self.assertEqual(list(self.live.joinpath('run-v').iterdir()), [self.live / 'run-v' / 'status.json'])   # no file
        finally:
            stop.set()
            relay.join(20)


class PageTests(unittest.TestCase):
    def setUp(self):
        self.html = (KIT / 'live.html').read_text(encoding='utf-8')

    def test_the_page_is_read_only_and_loads_nothing_from_outside(self):
        html = self.html
        for needle in ("AmiWindToolkitHeader.mount('Live Feed')", 'No live feed is running', "'/live/sessions.json'",
                       "'/live/config.json'", 'POLL_MS = 3000', '<script src="header.js"></script>',
                       '<script src="auto-refresh.js"></script>', 'target="_blank" rel="noopener"'):
            self.assertIn(needle, html)
        self.assertIsNone(re.search(r'(src|href)\s*=\s*["\']?(https?:)?//', html))
        self.assertNotRegex(html, r'@import|url\(\s*["\']?(https?:)?//')
        self.assertNotRegex(html, r"method\s*:")                               # every request is a plain GET
        self.assertIsNone(re.search(r'\b[A-Z]:[\\/]', html))
        self.assertNotIn('innerHTML = r.', html)                                # server text goes through esc()

    def test_the_page_functions(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        html = self.html
        part = html[html.index('// ---- the page\'s own text'):html.index('// ---- end of the page\'s own text')]
        code = 'const POLL_MS = 3000;\n' + part + r'''
const now = 1000;
const run = {id: 'run-a', run: 'run-a', macro: 'gym/<doors>', state: 'running', shown: 'running', updated: 990, stall_after_s: 30,
  started: 900, step: {n: 2, of: 4, text: 'walk & look'}, result: 'door 1 <opened>', where: {map: 'gym', cell: 'Test Gym',
  space: 'interior', local: [1, 2.25, 3], facing: 90, tilt: -5}, recent: [{at: 950, text: 'started'}]};
const ended = Object.assign({}, run, {id: 'run-c', run: 'lockpick run', state: 'passed', shown: 'passed', ended: 995,
  gallery: {run: 'lockpick run', ids: ['a1', 'a2']}});
console.log(JSON.stringify({
  running: shownState(run, now), stalled: shownState(run, 1021), endedStays: shownState(ended, 5000),
  serverSaid: shownState(Object.assign({}, run, {shown: 'stalled', state: 'stalled'}), now),
  step: stepText(run.step), stepNone: stepText({n: 0, of: 4, text: ''}), stepEmpty: stepText(null),
  place: placeText(run.where), href: galleryHref(ended), age: ageText(run, now), endedAge: ageText(ended, 1000),
  info: infoHtml(run), endedInfo: infoHtml(ended), ago: [ago(5), ago(75), ago(3700)],
  status: statusText({counts: {running: 2, stalled: 1, passed: 1, failed: 0}, hidden: 3, keep_hours: 12, errors: [{}]}, '10:00:00')}));
'''
        got = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual((got['running'], got['stalled'], got['endedStays'], got['serverSaid']), ('running', 'stalled', 'passed', 'stalled'))
        self.assertEqual((got['step'], got['stepNone'], got['stepEmpty']), ('Step 2 of 4: walk & look', 'Steps: 4', ''))
        self.assertEqual(got['place'], 'Test Gym, gym, interior · local 1 2.3 3 · facing 90°, tilt -5°')
        self.assertEqual(got['href'], 'gallery.html?who=lockpick%20run')
        self.assertEqual(got['age'], 'updated 10 s ago')
        self.assertTrue(got['endedAge'].startswith('ended ') and got['endedAge'].endswith(', 5 s ago'))
        self.assertIn('gym/&lt;doors&gt;', got['info'])                         # escaped
        self.assertIn('Last result: <b>door 1 &lt;opened&gt;</b>', got['info'])
        self.assertIn('Step 2 of 4: walk &amp; look', got['info'])
        self.assertNotIn('Gallery', got['info'])                                # only an ended run links to the gallery
        self.assertIn('<a href="gallery.html?who=lockpick%20run" target="_blank" rel="noopener">Its recording and result in the Gallery (2)</a>',
                      got['endedInfo'])
        self.assertEqual(got['ago'], ['5 s', '1 min 15 s', '1 h 1 min'])
        self.assertTrue(got['status'].startswith('2 running, 1 stalled, 1 ended, 3 older not shown (over 12 h), 1 cannot be shown'))


    # The whole page script on a small stand-in document (no browser in the test machines): tiles drawn in the server's
    # order, updated in place on the next listing, a picture swapped in once it has loaded, a tile that stops moving shown
    # stalled by the clock, and the settings command shown when no folder is set.
    STAND_IN = r'''
const vm = require('vm');
function el(id) {
  const e = {id, children: [], dataset: {}, style: {}, hidden: false, textContent: '', _html: '', className: '', attrs: {}, parent: null,
    listeners: {}, parts: {}, src: '',
    get innerHTML() { return this._html; }, set innerHTML(v) { this._html = v; this.parts = {}; },
    classList: null, addEventListener(t, f) { this.listeners[t] = f; }, setAttribute(k, v) { this.attrs[k] = v; },
    removeAttribute(k) { delete this.attrs[k]; if (k === 'src') this.src = ''; },
    querySelector(sel) {
      if (sel === 'details') return null;
      if (!this._html.includes(sel.replace('.', 'class="').replace(/^(img)$/, '<img'))) return null;
      if (!this.parts[sel]) { this.parts[sel] = el(sel); if (sel === 'img') this.parts[sel].hidden = /<img[^>]*hidden/.test(this._html); }
      return this.parts[sel];
    },
    remove() { if (this.parent) { const i = this.parent.children.indexOf(this); if (i >= 0) this.parent.children.splice(i, 1); this.parent = null; } },
    insertBefore(child, ref) { child.remove(); const i = ref ? this.children.indexOf(ref) : -1; child.parent = this;
      if (i < 0) this.children.push(child); else this.children.splice(i, 0, child); return child; }};
  const cls = () => new Set(e.className.split(' ').filter(Boolean));
  e.classList = {contains: c => cls().has(c), toggle(c, on) { const s = cls(); if (on === undefined ? !s.has(c) : on) s.add(c); else s.delete(c); e.className = [...s].join(' '); }};
  return e;
}
const ids = {};
const document = {getElementById: id => ids[id] || (ids[id] = el(id)), createElement: tag => el(tag), addEventListener() {}};
let routes = {}, nowMs = 1000000;
class FakeDate extends Date { static now() { return nowMs; } }
function makeCtx() {
  const ctx = {document, console, JSON, Math, Map, Set, Object, Array, String, Number, Promise, encodeURIComponent, RegExp,
    window: {AmiWindToolkitHeader: {mount() {}}}, location: {protocol: 'http:', search: '', reload() { ctx.reloaded = true; }},
    Date: FakeDate, setInterval() {}, setTimeout(f) { ctx.later = f; },
    fetch: async path => ({status: 200, json: async () => JSON.parse(JSON.stringify(routes[path]))}),
    Image: function () { const img = {set src(v) { img._src = v; ctx.loads.push(img); }, get src() { return img._src; }}; return img; },
    loads: []};
  return vm.createContext(ctx);
}
let ctx = makeCtx();
const tick = () => new Promise(r => setImmediate(r));
const row = (id, extra) => Object.assign({id, run: id, macro: 'm-' + id, state: 'running', shown: 'running', updated: 1000, started: 900,
  stall_after_s: 30, step: {n: 1, of: 3, text: 'step of ' + id}, result: null, recent: []}, extra);
const list = (rows, now) => ({ok: true, now, counts: {running: rows.filter(r => r.shown === 'running').length, stalled: 0,
  passed: rows.filter(r => r.shown === 'passed').length, failed: 0}, sessions: rows, errors: [], hidden: 0, keep_hours: 12});
const tiles = () => ids.tiles.children.map(t => t.dataset.id + ':' + t.className + ':' + t.querySelector('.badge').textContent);
(async () => {
  const out = {};
  routes['/live/config.json'] = {ok: true, folder: true};
  routes['/live/sessions.json'] = list([row('run-a', {frame: {v: 'v1'}}), row('run-b'), row('run-c', {state: 'passed', shown: 'passed', ended: 999})], 1000);
  vm.runInContext(PAGE, ctx);
  for (let i = 0; i < 10; i++) await tick();
  out.first = tiles();
  out.none = ids.none.hidden;
  out.status = ids.status.textContent;
  const a = ids.tiles.children[0];
  out.picBefore = a.querySelector('img').hidden;
  ctx.loads[0].onload();                              // the new picture has loaded: it is swapped in
  out.picAfter = [a.querySelector('img').hidden, a.querySelector('img').src];
  out.galleryLink = ids.tiles.children[2].querySelector('.info').innerHTML.includes('gallery.html?who=run-c');
  // the next listing: run-b gone, run-d new; run-a is the same tile, updated in place; its picture version unchanged
  routes['/live/sessions.json'] = list([row('run-a', {frame: {v: 'v1'}, step: {n: 2, of: 3, text: 'next'}}), row('run-d'),
    row('run-c', {state: 'passed', shown: 'passed', ended: 999})], 1001);
  await vm.runInContext('poll()', ctx);
  out.second = tiles();
  out.same = ids.tiles.children[0] === a;
  out.loadsAfter = ctx.loads.length;
  out.step = a.querySelector('.info').innerHTML.includes('Step 2 of 3: next');
  // 40 seconds later by the server's clock and nothing moved: the running tiles are stalled
  nowMs += 40000;
  vm.runInContext('for (const t of $(\"tiles\").children) tickTile(t)', ctx);
  out.stalled = tiles();
  out.age = a.querySelector('.age').textContent;
  // no folder set: the command that sets it
  routes['/live/config.json'] = {ok: true, folder: false, can_set: true, set_command: 'python3 tools/live_feed.py settings --live /full/path/to/live', settings: '/s.json'};
  for (const k of Object.keys(ids)) delete ids[k];
  ctx = makeCtx();
  vm.runInContext(PAGE, ctx);
  for (let i = 0; i < 10; i++) await tick();
  out.setlive = [ids.setlive.hidden, ids['sl-cmd'].textContent, ids.note.textContent];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
'''

    def test_the_page_has_the_live_player(self):
        html = self.html
        for needle in ('<video id="v-video" hidden muted playsinline controls preload="none"></video>',
                       '<button type="button" id="v-sound" hidden', '>Sound on</button>',
                       '<button type="button" id="v-full"', '>Full screen</button>',
                       '<button type="button" id="v-live" hidden', '>Back to live</button>',
                       '<div id="v-over"><div id="v-step"></div><ul id="v-events"></ul></div>',
                       "'/live/video/'", 'requestFullscreen', '<span class="vid" hidden></span>'):
            self.assertIn(needle, html)
        self.assertNotRegex(html, r'(?i)hls|dash\.js|MediaSource|<script src="(?!header\.js|auto-refresh\.js)')

    def test_the_live_player_functions(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        html = self.html
        part = html[html.index('// ---- the page\'s own text'):html.index('// ---- end of the page\'s own text')]
        code = 'const POLL_MS = 3000;\n' + part + r'''
const run = {id: 'run a', state: 'running', video: {on: true, audio: true, viewers: 2, feeding: true},
  step: {n: 2, of: 4, text: 'walk <in>'}, result: 'door & open', recent: [{at: 950, text: 'one'}, {at: 960, text: 'two'},
  {at: 970, text: 'three'}, {at: 980, text: '<four>'}]};
console.log(JSON.stringify({
  href: videoHref('run a', 3),
  can: videoNote(run, {seen_s: 0.4, there: true}), noRelay: videoNote(run, {seen_s: null, there: false}),
  oldRelay: videoNote(run, {seen_s: 75, there: false}),
  ended: videoNote(Object.assign({}, run, {state: 'passed'}), {there: true}),
  off: videoNote(Object.assign({}, run, {video: {off: 'a timing run'}}), {there: true}),
  none: videoNote(Object.assign({}, run, {video: undefined}), {there: true}), nothing: videoNote(null),
  lag: [lagSeconds({wall: 100, media: 0}, 105, 1), lagSeconds({wall: 100, media: 0}, 105, 5.2), lagSeconds(null, 1, 1)],
  liveText: liveText(4.4), watch: [watchText(run.video), watchText({on: true})], over: overHtml(run), overNone: overHtml(null)}));
'''
        got = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got['href'], '/live/video/run%20a?n=3')
        self.assertEqual(got['can'], [True, ''])
        self.assertTrue(got['noRelay'][0])
        self.assertIn('No relay has asked this server for streams yet', got['noRelay'][1])
        self.assertIn('for 1 min 15 s', got['oldRelay'][1])
        self.assertEqual(got['ended'][0], False)
        self.assertIn('has ended', got['ended'][1])
        self.assertEqual(got['off'], [False, 'No live video for this session: a timing run. This is its newest still.'])
        self.assertEqual(got['none'][0], False)
        self.assertIn('started without a live video', got['none'][1])
        self.assertEqual(got['nothing'], [False, ''])
        self.assertEqual(got['lag'], [4, 0, 0])
        self.assertEqual(got['liveText'], 'Back to live (4 s behind)')
        self.assertEqual(got['watch'], ['▶ live · 2 watching', '▶ live'])
        self.assertEqual(got['over'][0], 'Step 2 of 4: walk &lt;in&gt; · last result: door &amp; open')
        self.assertEqual(got['over'][1].count('<li>'), 3)                         # the newest three, newest first
        self.assertLess(got['over'][1].index('&lt;four&gt;'), got['over'][1].index('three'))
        self.assertNotIn('one', got['over'][1])
        self.assertEqual(got['overNone'], ['', ''])

    def test_the_player_plays_falls_back_to_the_still_and_goes_full_screen(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        script = self.html[self.html.index('<script>\n') + len('<script>\n'):self.html.rindex('</script>')]
        helpers = self.STAND_IN[:self.STAND_IN.index('(async () => {')]
        main = r'''
(async () => {
  const out = {};
  const v = ids['v-video'] = el('v-video');
  Object.assign(v, {plays: 0, currentTime: 0, muted: true, paused: false, play() { v.plays++; return Promise.resolve(); },
    pause() { v.paused = true; }, load() {}});
  const box = ids['v-box'] = el('v-box');
  let full = null;
  box.requestFullscreen = function () { full = this.id; return Promise.resolve(); };
  routes['/live/config.json'] = {ok: true, folder: true};
  routes['/live/sessions.json'] = Object.assign(list([
    row('run-a', {frame: {v: 'v1'}, video: {on: true, audio: true, viewers: 0, feeding: false},
                  recent: [{at: 990, text: 'step one'}, {at: 995, text: 'the door opened'}]}),
    row('run-b', {frame: {v: 'v2'}}),
    row('run-o', {frame: {v: 'v3'}, video: {off: 'a timing run'}})], 1000), {video_relay: {seen_s: 0.5, there: true}});
  vm.runInContext(PAGE, ctx);
  for (let i = 0; i < 10; i++) await tick();
  ctx.loads.forEach(img => img.onload());
  const t = ids.tiles.children;
  out.marks = t.map(x => [x.querySelector('.vid').hidden, x.querySelector('.vid').textContent]);
  t[0].querySelector('.pic').listeners.click();
  out.open = [ids.viewer.hidden, v.src, v.muted, v.hidden, ids['v-img'].hidden, ids['v-wait'].hidden, ids['v-sound'].hidden, v.plays];
  v.listeners.playing();
  out.playing = [v.hidden, ids['v-img'].hidden, ids['v-wait'].hidden, ids['v-sound'].hidden, ids['v-sound'].textContent];
  out.over = [ids['v-step'].innerHTML, ids['v-events'].innerHTML];
  ids['v-sound'].onclick();
  out.sound = [v.muted, ids['v-sound'].textContent];
  nowMs += 5000; v.currentTime = 1;
  vm.runInContext('checkLag()', ctx);
  out.lag = [ids['v-live'].hidden, ids['v-live'].textContent];
  ids['v-live'].onclick();
  out.back = [v.src, v.muted, v.hidden];
  v.listeners.error();
  out.failed = [v.hidden, ids['v-img'].hidden, v.src, ids['v-live'].hidden, ids['v-live'].textContent, ids['v-note'].textContent];
  ids['v-full'].onclick();
  out.full = full;
  vm.runInContext('closeViewer()', ctx);
  out.closed = [ids.viewer.hidden, v.src];
  t[1].querySelector('.pic').listeners.click();
  out.still = [ids.viewer.hidden, v.src, ids['v-img'].hidden, ids['v-img'].src, ids['v-note'].textContent];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
'''
        code = 'const PAGE = %s;\n' % json.dumps(script) + helpers + main
        r = subprocess.run([node, '-e', code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(got['marks'], [[False, '▶ live'], [True, ''], [True, '']])   # only a watchable session is marked
        # the player opens on the stream, without sound, and shows the still until the video plays
        self.assertEqual(got['open'], [False, '/live/video/run-a?n=1', True, True, False, False, True, 1])
        self.assertEqual(got['playing'], [False, True, True, False, 'Sound on'])
        self.assertEqual(got['over'][0], 'Step 1 of 3: step of run-a')
        self.assertLess(got['over'][1].index('the door opened'), got['over'][1].index('step one'))
        self.assertEqual(got['sound'], [False, 'Sound off'])
        self.assertEqual(got['lag'], [False, 'Back to live (4 s behind)'])
        self.assertEqual(got['back'], ['/live/video/run-a?n=2', False, True])         # a new connection; the sound kept
        self.assertEqual(got['failed'][:5], [True, False, '', False, 'Try the live video again'])
        self.assertIn('newest still', got['failed'][5])
        self.assertEqual(got['full'], 'v-box')                                        # the picture with its overlay
        self.assertEqual(got['closed'], [True, ''])                                   # closing ends the connection
        self.assertEqual(got['still'][:4], [False, '', False, '/live/frame/run-b?v=v2'])
        self.assertIn('started without a live video', got['still'][4])

    def test_the_page_draws_and_updates_tiles_in_place(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        script = self.html[self.html.index('<script>\n') + len('<script>\n'):self.html.rindex('</script>')]
        code = 'const PAGE = %s;\n' % json.dumps(script) + self.STAND_IN
        r = subprocess.run([node, '-e', code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(got['first'], ['run-a:tile running:running', 'run-b:tile running:running', 'run-c:tile passed:passed'])
        self.assertTrue(got['none'])
        self.assertIn('2 running, 0 stalled, 1 ended', got['status'])
        self.assertTrue(got['picBefore'])
        self.assertEqual(got['picAfter'], [False, '/live/frame/run-a?v=v1'])
        self.assertTrue(got['galleryLink'])
        self.assertEqual(got['second'], ['run-a:tile running:running', 'run-d:tile running:running', 'run-c:tile passed:passed'])
        self.assertTrue(got['same'])
        self.assertEqual(got['loadsAfter'], 1)                                  # an unchanged picture is not loaded again
        self.assertTrue(got['step'])
        self.assertEqual(got['stalled'], ['run-a:tile stalled:stalled', 'run-d:tile stalled:stalled', 'run-c:tile passed:passed'])
        self.assertEqual(got['age'], 'updated 41 s ago')
        self.assertEqual(got['setlive'], [False, 'python3 tools/live_feed.py settings --live /full/path/to/live',
                                          'No live feed is running: no live folder is set yet. Set the folder your scripted sessions write into:'])


class PublicTests(unittest.TestCase):
    def test_the_new_files_are_public(self):
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('tools/live_feed.py', 'config/schemas/amiwind-live-1.json', 'docs/LIVE_FEED.md',
                     'amiwind-toolkit/live.html', 'tests/test_toolkit_live.py'):
            self.assertIn(name, listed)
        doc = (ROOT / 'docs' / 'LIVE_FEED.md').read_text(encoding='utf-8')
        self.assertRegex(doc.splitlines()[2], r'^_Last updated with AmiWind v[0-9.]+(-\w+)? \(\d+ \w+ \d{4}\)\._$')
        for text in (doc, (ROOT / 'tools' / 'live_feed.py').read_text(encoding='utf-8')):
            self.assertIsNone(re.search(r'\b[A-Z]:[\\/]', text))
        toolkit = (ROOT / 'docs' / 'AMIWIND_TOOLKIT.md').read_text(encoding='utf-8')
        self.assertIn('## Live Feed', toolkit)
        self.assertIn('LIVE_FEED.md', toolkit)


if __name__ == '__main__':
    unittest.main()
