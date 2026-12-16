# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Live Feed (TOOLKIT-LIVE-TEST-VIEW-73): the live format (config/schemas/amiwind-live-1.json,
docs/LIVE_FEED.md), its writer and reader tools/live_feed.py, the /live/ endpoints of tools/toolkit_serve.py, and the page
amiwind-toolkit/live.html. A fixture live folder holds two running sessions and one that ended; a picture caught half
written is never served."""
import io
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
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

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
        strict.doc = dict(s.doc)
        with self.assertRaises(OSError):
            strict.step(3, 'c')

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
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', live, '--session', 'cli-1', '--state', 'failed', '--text', 'door stuck'])
        self.assertEqual(rc, 0)
        self.assertEqual((self.status('cli-1')['state'], self.status('cli-1')['result']), ('failed', 'door stuck'))
        ended = self.status('cli-1')['ended']
        self.assertIsNotNone(ended)
        # finished again where the gallery is (the final verdict): the first end time stays, the line is not repeated
        time.sleep(0.01)
        self.assertEqual(quiet(live_feed.main, ['finish', '--live', live, '--session', 'cli-1', '--state', 'failed'])[0], 0)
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
        for args in (('start', '--macro', 'gym/doors', '--steps', '2', '--version', '0.0.74-test', '--why-todo', 'MY-ITEM-1'),
                     ('step', '--n', '1', '--text', 'go'), ('result', '--text', 'went'),
                     ('where', '--map', 'gym', '--space', 'interior', '--local', '1 2 3', '--facing', '90', '--tilt', '-5'),
                     ('frame', '--file', str(shot)), ('stalled', '--text', 'waits'), ('finish', '--state', 'passed', '--text', 'done')):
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
        later = live_feed.LiveSession(self.live, 'run-a', strict=True)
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
        live_feed.LiveSession(self.live, 'run-b').start('gym/doors')
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', str(self.live), '--session', 'run-b', '--state', 'passed',
                                            '--still', str(outside), '--gallery', str(self.index), '--media-root', str(self.media)])
        self.assertEqual(rc, 3)
        self.assertIn('NOT in the gallery', out)
        rc, out, _ = quiet(live_feed.main, ['finish', '--live', str(self.live), '--session', 'run-b', '--state', 'passed',
                                            '--still', str(self.still), '--gallery', str(self.index), '--media-root', str(self.media)])
        self.assertEqual(rc, 0, out)
        self.assertIn('in the gallery as run run-b', out)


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
