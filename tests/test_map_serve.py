# SPDX-License-Identifier: GPL-3.0-only
"""The Map page's server routes (tools/map_serve.py): the settings (folders and the events file), Save as .awpoint
into the local folder (a new file, a revision beside it, nothing for the same path again; never overwritten), the
events file's one line per new file, the inbox's other drops, the write guard (the page's own origin, JSON, the size,
the token), the game map's files (a tile west or south of the origin is named with a minus), and the route check's
fixed container command. Temporary folders only."""
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    sys.path.insert(0, str(p))
import map_paths as mp  # noqa: E402
import map_serve as ms  # noqa: E402
import toolkit_serve  # noqa: E402
import waypoint_index  # noqa: E402

HOST = '127.0.0.1:8090'


class Handler:
    def __init__(self, service, body=None, raw=None, **headers):
        data = raw if raw is not None else json.dumps(body).encode('utf-8')
        self.headers = {'Content-Type': 'application/json', 'Host': HOST, 'Origin': 'http://' + HOST,
                        'Content-Length': str(len(data)), 'X-Map-Token': service.token}
        self.headers.update({k.replace('_', '-'): v for k, v in headers.items()})
        self.headers = {k: v for k, v in self.headers.items() if v is not None}
        self.rfile = io.BytesIO(data)
        self.server = SimpleNamespace(server_address=('127.0.0.1', 8090))
        self.out = []

    def send_json(self, doc, status=200):
        self.out.append((status, doc))

    def send_bytes(self, data, ctype):
        self.out.append((200, data, ctype))


def path_doc(name='seyda-test', points=((100, 200, 55), (300, 200, 0)), **extra):
    doc = {'format': mp.PATH_FORMAT, 'name': name, 'created': '2026-12-26 10:00:00 UTC', 'map': None,
           'colour': '#4da3ff', 'kind': 'manual', 'title': 'Seyda Neen to the dock',
           'points': [{'g': list(p), 'zsrc': 'land'} for p in points]}
    doc.update(extra)
    return doc


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.inbox = self.dir / 'inbox'
        self.events = self.dir / 'wake-inbox.jsonl'
        self.service = self.make({'inbox': self.inbox, 'notify': self.events})

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, fixed, may_write=True):
        register = ms.Register(load=lambda: [{'id': 'MAPTEST-NONE-77', 'title': 'a test entry', 'state': 'open'}],
                               rooms={}, files=[])
        return ms.MapService(ms.Folders(fixed, settings=None, defaults={}), refusal=toolkit_serve.page_write_refusal,
                             may_write=lambda h: may_write, register=register)

    def post(self, route, body=None, service=None, **headers):
        service = service or self.service
        h = Handler(service, body, **headers)
        self.assertTrue(service.post(h, route.strip('/').split('/')))
        return h.out[-1]

    def get(self, route, service=None):
        service = service or self.service
        h = Handler(service, {})
        self.assertTrue(service.get(h, route.strip('/').split('/')))
        return h.out[-1]

    def lines(self):
        return [json.loads(x) for x in self.events.read_text(encoding='utf-8').splitlines()] if self.events.exists() else []


class Save(Base):
    def test_new_then_unchanged_then_a_new_file_replacing_it(self):
        saved = self.inbox / 'saved'
        status, d = self.post('/map-paths/save', {'path': path_doc()})
        self.assertEqual((status, d['how'], d['id'], d['file']), (200, 'new', 'r001', 'saved/seyda_neen_to_the_dock.awpoint'))
        first = (saved / 'seyda_neen_to_the_dock.awpoint').read_text(encoding='utf-8')
        got = mp.parse_awpoint(first)
        self.assertEqual((got['title'], got['head']['drawn by']), ('Seyda Neen to the dock', 'the maintainer'))
        self.assertTrue(got['followground'])
        self.assertEqual(d['folder'], str(saved))
        status, d = self.post('/map-paths/save', {'path': path_doc(created='later')})     # the same path again
        self.assertEqual((status, d['how'], d['id'], d['notified']), (200, 'unchanged', 'r001', None))
        self.assertEqual(sorted(p.name for p in saved.iterdir()),
                         ['checks.txt', 'index.txt', 'seyda_neen_to_the_dock.awpoint'])     # the route checks list too
        status, d = self.post('/map-paths/save', {'path': path_doc(points=((100, 200, 55), (400, 250, 3)))})
        self.assertEqual((status, d['how'], d['id'], d['replaces'], d['file']),
                         (200, 'revision', 'r002', 'r001', 'saved/seyda_neen_to_the_do_2.awpoint'))
        self.assertEqual((saved / 'seyda_neen_to_the_dock.awpoint').read_text(encoding='utf-8'), first)
        status, d = self.post('/map-paths/save', {'path': path_doc(followground=False)})  # follow ground off: a change
        self.assertEqual((d['id'], d['replaces'], d['file']), ('r003', 'r002', 'saved/seyda_neen_to_the_do_3.awpoint'))
        self.assertIn('FOLLOWGROUND off', (saved / 'seyda_neen_to_the_do_3.awpoint').read_text(encoding='utf-8'))
        self.assertEqual(waypoint_index.check(saved), [])
        listed = self.get('/map-paths/list.json')[1]
        self.assertEqual([(r['id'], r['title'], r['replaced_by']) for r in listed['paths']],
                         [('r003', 'Seyda Neen to the dock', None), ('r002', 'Seyda Neen to the dock', 'r003'),
                          ('r001', 'Seyda Neen to the dock', 'r002')])
        self.assertEqual(listed['index_problems'], [])
        status, data, ctype = self.get('/map-paths/file/seyda_neen_to_the_do_2.awpoint')
        self.assertTrue(data.startswith(b'AWPOINT 1\n'))
        self.assertEqual(self.get('/map-paths/file/..%2Fx.awpoint')[0], 404)
        self.assertEqual(self.get('/map-paths/file/index.txt')[0], 404)

    def test_a_path_into_a_placed_object_is_saved_with_a_warning(self):
        gm = self.dir / 'game-map'
        root = gm / 'maps' / 'abc123'
        root.mkdir(parents=True)
        house = ['building', 'ex_t_house_01', 0, 0, 600, [0, 0, 400, 0, 400, 400, 0, 400], 77, 0, None]
        (root / 'objects.json').write_text(json.dumps({'format': mp.OBJECTS_FORMAT, 'objects': [house]}), encoding='utf-8')
        (gm / 'index.json').write_text(json.dumps({'id': 'abc123', 'root': 'maps/abc123',
                                                   'layers': {'objects': 'objects.json'}}), encoding='utf-8')
        service = self.make({'inbox': self.inbox, 'notify': self.events, 'game_map': gm})
        status, d = self.post('/map-paths/save', {'path': path_doc(points=((-100, 200, 0), (500, 200, 0)))}, service)
        self.assertEqual(status, 200)
        self.assertEqual(d['warnings'], ['leg 1-2 runs into ex_t_house_01 (ref 77)'])
        text = (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8')
        self.assertIn('\n# warning: leg 1-2 runs into ex_t_house_01 (ref 77)\n', text)
        self.assertIn('with 1 crossing warning', self.lines()[-1]['text'])
        status, d = self.post('/map-paths/save', {'path': path_doc(points=((-100, 600, 0), (500, 600, 0)))}, service)
        self.assertEqual((status, d['warnings']), (200, []))          # clear of it: no warning
        self.assertNotIn('# warning:', (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8'))
        # the route checks list, written after every save, and each saved path's check in the list the page reads
        saved = self.inbox / 'saved'
        checks = (saved / 'checks.txt').read_text(encoding='utf-8')
        self.assertIn('\nr001\tseyda_neen_to_the_dock.awpoint\tNOT VERIFIED\tnot walked\t1 to look at\t0\t'
                      'leg 1 ex_t_house_01 (ref 77)\t', checks)
        self.assertIn('\nr002\tseyda_neen_to_the_do_2.awpoint\tNOT VERIFIED\tnot walked\tno crossing to look at\t', checks)
        status, d = self.post('/map-paths/save', {'path': path_doc(name='other')})        # no game map: no check
        self.assertEqual(d['warnings'], [])
        self.assertIn('\tnot checked: no map with its placed objects\t', (saved / 'checks.txt').read_text(encoding='utf-8'))
        (saved / 'walks.txt').write_text('# walks v1: id, passed|failed, build, run, UTC\n'
                                         'r002\tpassed\tv0.0.77-dev1\tfollowmap-r002-1\t2026-12-26 11:00 UTC\n',
                                         encoding='utf-8')
        listed = {p['id']: p['check'] for p in self.get('/map-paths/list.json', service)[1]['paths']}
        self.assertEqual((listed['r001']['verified'], listed['r001']['look']), (False, ['leg 1 ex_t_house_01 (ref 77)']))
        self.assertEqual((listed['r002']['verified'], listed['r002']['in_game']),
                         (True, 'passed on v0.0.77-dev1 run followmap-r002-1 2026-12-26 11:00 UTC'))
        self.assertEqual(listed['r002']['map_check'], 'no crossing to look at')

    def test_no_title_named_from_its_ends_and_described(self):
        saved = self.inbox / 'saved'
        status, d = self.post('/map-paths/save', {'path': path_doc(title=None), 'from': 'Seyda Neen', 'to': 'Balmora',
                                                  'passes': ['Seyda Neen', 'Bitter Coast Region', 'Pelagiad', 'Balmora']})
        self.assertEqual((status, d['title'], d['file']), (200, 'Seyda Neen to Balmora', 'saved/seyda_neen_to_balmora.awpoint'))
        self.assertEqual(mp.parse_awpoint((saved / 'seyda_neen_to_balmora.awpoint').read_text(encoding='utf-8'))['title'],
                         'Seyda Neen to Balmora')
        self.assertEqual(d['description'], '200 game units (0.0 cells), 2 points, through Seyda Neen, Bitter Coast Region, '
                                           'Pelagiad, Balmora')
        row = waypoint_index.read(saved)[0]
        self.assertEqual((row['from'], row['to']), ('Seyda Neen', 'Balmora'))
        d = self.post('/map-paths/save', {'path': path_doc(title=None, name='loop'), 'from': 'Seyda Neen', 'to': 'Seyda Neen'})[1]
        self.assertEqual((d['title'], d['file']), ('Around Seyda Neen', 'saved/around_seyda_neen.awpoint'))
        d = self.post('/map-paths/save', {'path': path_doc(title=None, name='half'), 'to': 'Pelagiad'})[1]
        self.assertEqual(d['title'], 'To Pelagiad')
        d = self.post('/map-paths/save', {'path': path_doc(title=None, name='nowhere-much')})[1]
        self.assertEqual((d['title'], d['file']), ('nowhere-much', 'saved/nowhere_much.awpoint'))
        d = self.post('/map-paths/save', {'path': path_doc(note='the old road,\nnot the new one')})[1]
        self.assertEqual(d['description'], 'the old road, not the new one')    # a note of its own is its description
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc(), 'from': 5})[0], 400)
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc(), 'passes': 'Balmora'})[0], 400)

    def test_a_file_of_another_path_is_passed_by(self):
        saved = self.inbox / 'saved'
        saved.mkdir(parents=True)
        other = mp.awpoint_text([[1, 2, 3]], 'another')
        (saved / 'seyda_neen_to_the_dock.awpoint').write_text(other, encoding='utf-8')
        status, d = self.post('/map-paths/save', {'path': path_doc()})
        self.assertEqual((d['how'], d['file']), ('new', 'saved/seyda_neen_to_the_do_2.awpoint'))
        self.assertEqual((saved / 'seyda_neen_to_the_dock.awpoint').read_text(encoding='utf-8'), other)
        listed = self.get('/map-paths/list.json')[1]
        self.assertEqual([(r['id'], r['file']) for r in listed['paths']],
                         [('r001', 'seyda_neen_to_the_do_2.awpoint'), (None, 'seyda_neen_to_the_dock.awpoint')])
        self.assertEqual(listed['index_problems'], ['seyda_neen_to_the_dock.awpoint has no line in index.txt'])

    def test_one_event_line_per_new_file(self):
        self.post('/map-paths/save', {'path': path_doc()})
        self.post('/map-paths/save', {'path': path_doc()})                          # unchanged: no line
        rows = self.lines()
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0]), {'t', 'at', 'source', 'kind', 'text'})
        self.assertEqual((rows[0]['source'], rows[0]['kind']), ('toolkit-map', 'EVENT'))
        self.assertIsInstance(rows[0]['t'], int)
        self.assertRegex(rows[0]['at'], r'^\d{4}-\d\d-\d\d \d\d:\d\d [+-]\d{4} / \d{4}-\d\d-\d\d \d\d:\d\d UTC$')
        self.assertEqual(rows[0]['text'], 'map inbox: saved path r001 %s - Seyda Neen to the dock'
                         % (self.inbox / 'saved' / 'seyda_neen_to_the_dock.awpoint'))

    def test_a_torn_last_line_is_left_on_its_own(self):
        self.events.write_text('{"t": 1, "text": "cut off', encoding='utf-8')
        self.assertTrue(ms.post_event(self.events, ms.event_line('saved path', '/x/y.awpoint', 'a title')))
        last = self.events.read_text(encoding='utf-8').split('\n')
        self.assertEqual(last[0], '{"t": 1, "text": "cut off')
        self.assertEqual(json.loads(last[1])['text'], 'map inbox: saved path /x/y.awpoint - a title')

    def test_an_events_file_that_cannot_be_written_never_loses_the_save(self):
        service = self.make({'inbox': self.inbox, 'notify': self.dir / 'missing' / 'events.jsonl'})
        status, d = self.post('/map-paths/save', {'path': path_doc()}, service=service)
        self.assertEqual((status, d['how'], d['notified']), (200, 'new', False))
        self.assertTrue((self.inbox / 'saved' / 'seyda_neen_to_the_dock.awpoint').is_file())
        quiet = self.make({'inbox': self.inbox})
        self.assertIsNone(self.post('/map-paths/save', {'path': path_doc(name='quiet', title='Quiet')},
                                    service=quiet)[1]['notified'])

    def test_refusals(self):
        for body, want in (({'path': path_doc(name='../x')}, 400), ({'path': path_doc(name='a/b')}, 400),
                           ({'path': path_doc(name='x' * 40)}, 400), ({'path': {'format': 'other'}}, 400),
                           ({'path': path_doc(points=())}, 400)):
            self.assertEqual(self.post('/map-paths/save', body)[0], want, body['path'].get('name'))
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc()}, X_Map_Token='wrong')[0], 403)
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc()}, Origin='http://example.invalid')[0], 403)
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc()}, Content_Type='text/plain')[0], 415)
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc()}, Content_Length=str(ms.PATH_POST_MAX + 1))[0], 413)
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc()}, service=self.make({'inbox': self.inbox}, False))[0], 403)
        # a checkout of its own (a folder holding .git): the gate runs the suite from a copy of the tree without .git,
        # so the checkout this file lies in proves nothing there
        checkout = self.dir / 'a-checkout'
        (checkout / '.git').mkdir(parents=True)
        inside = self.make({'inbox': checkout / 'not-a-folder-of-the-checkout'})
        status, d = self.post('/map-paths/save', {'path': path_doc()}, service=inside)
        self.assertEqual(status, 409)
        self.assertIn('outside any checkout', d['error'])
        self.assertFalse((checkout / 'not-a-folder-of-the-checkout').exists())
        self.assertFalse((self.inbox / 'saved').exists())                               # nothing was written
        self.assertEqual(self.lines(), [])


class Inbox(Base):
    def test_commit_example_comment_and_place(self):
        t = mp.awpoint_text([[1, 2, 3], [40, 50, 60]], 'drawn', find={'kind': 'door', 'ref': 113864})
        status, d = self.post('/map-inbox/path', {'awpoint': t, 'note': 'finish this one,\nthe dock end is wrong'})
        self.assertEqual(status, 200)
        got = mp.parse_awpoint((self.inbox / d['file']).read_text(encoding='utf-8'))
        self.assertEqual(got['note'], 'finish this one,\nthe dock end is wrong')
        self.assertEqual(got['find'], {'kind': 'door', 'ref': 113864})
        status, d = self.post('/map-inbox/example', {'awpoint': t, 'start': 'Seyda Neen', 'end': 'Pelagiad'})
        self.assertEqual((status, d['file']), (200, 'examples/seyda-neen-to-pelagiad.awpoint'))
        self.assertEqual(self.post('/map-inbox/example', {'awpoint': 'not a waypoint file', 'start': 'A', 'end': 'B'})[0], 400)
        self.assertEqual(self.post('/map-inbox/example', {'awpoint': t, 'start': 'A', 'end': 'B'},
                                   Origin='http://example.invalid')[0], 403)
        status, d = self.post('/map-inbox/comment', {'kind': 'spot', 'about': 'the dock', 'global_xyz': [1, 2, 3],
                                                     'note': 'the stairs here need a swim'})
        self.assertEqual(status, 200)
        status, d = self.post('/map-inbox/place', {'entry': 'MAPTEST-NONE-77', 'global_xyz': [100, 200, 300]})
        self.assertEqual(status, 200)
        self.assertEqual(self.post('/map-inbox/place', {'entry': 'NOT-AN-ENTRY', 'global_xyz': [1, 2, 3]})[0], 400)
        texts = [r['text'] for r in self.lines()]
        self.assertEqual(len(texts), 4)
        self.assertTrue(texts[0].startswith('map inbox: committed path ') and texts[0].endswith(
            ' - finish this one, the dock end is wrong'))
        self.assertTrue(texts[1].startswith('map inbox: example route '))
        self.assertTrue(texts[2].startswith('map inbox: comment on the dock ') and texts[2].endswith(' - the stairs here need a swim'))
        self.assertTrue(texts[3].startswith('map inbox: place proposal for MAPTEST-NONE-77 '))
        kinds = sorted(i['kind'] for i in self.get('/map-inbox/list.json')[1]['items'])
        self.assertEqual(kinds, ['comments', 'examples', 'paths', 'places'])
        self.post('/map-paths/save', {'path': path_doc()})
        items = self.get('/map-inbox/list.json')[1]['items']
        self.assertIn('saved', [i['kind'] for i in items])
        self.assertTrue(all(i['state'] == 'waiting' for i in items if i['kind'] != 'places'))


class Settings(unittest.TestCase):
    def test_folders_and_the_events_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            f = tmp / 'settings.json'
            f.write_text(json.dumps({'gallery': 'kept'}), encoding='utf-8')
            path, kept = ms.write_settings({'inbox': str(tmp / 'inbox'), 'notify': str(tmp / 'events.jsonl')}, f)
            self.assertEqual(kept, {'inbox': str(tmp / 'inbox'), 'notify': str(tmp / 'events.jsonl')})
            data = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual(data['gallery'], 'kept')                       # the file's other keys stay
            folders = ms.Folders(settings=f, defaults={})
            self.assertEqual((folders.get('notify'), folders.where('notify')), (tmp / 'events.jsonl', 'settings'))
            (tmp / 'a-checkout' / '.git').mkdir(parents=True)      # a checkout of its own (the gate's copy has no .git)
            for values in ({'notify': str(tmp / 'no-such-folder' / 'e.jsonl')}, {'notify': str(tmp)},
                           {'inbox': 'relative/inbox'}, {'inbox': str(tmp / 'a-checkout' / 'inbox')},
                           {'paths': str(tmp)}):
                with self.assertRaises(ValueError, msg=values):
                    ms.write_settings(values, f)
            ms.write_settings({'notify': 'none'}, f)
            self.assertNotIn('notify', json.loads(f.read_text(encoding='utf-8'))['map'])
            self.assertEqual(ms.main(['settings', '--settings', str(f), '--notify', str(tmp / 'e.jsonl')]), 0)
            self.assertEqual(json.loads(f.read_text(encoding='utf-8'))['map']['notify'], str(tmp / 'e.jsonl'))

    def test_state_names_the_folder_to_a_writer_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixed = {'inbox': Path(tmp) / 'inbox'}
            writer = ms.MapService(ms.Folders(fixed, defaults={}), may_write=lambda h: True)
            reader = ms.MapService(ms.Folders(fixed, defaults={}), may_write=lambda h: False)
            self.assertEqual(writer.state(None)['folders']['inbox']['path'], str(Path(tmp) / 'inbox'))
            self.assertNotIn('path', reader.state(None)['folders']['inbox'])
            self.assertNotIn('token', reader.state(None))


class GameMapFiles(Base):
    def test_tiles_west_and_south_of_the_origin_are_served(self):
        # Every tile and height file west or south of the origin is named with a minus ("-1_0.webp"); a name rule that
        # wanted a letter or digit first refused them all, and the page drew no Solstheim and half of Vvardenfell.
        gm = self.dir / 'game-map'
        root = gm / 'maps' / 'abc123'
        files = {'tiles/0/-1_-1.webp': b'RIFFwest', 'tiles/0/-1_0.webp': b'RIFFnorthwest', 'tiles/0/0_-1.webp': b'RIFF',
                 'tiles/9/-26_29.webp': b'RIFFsolstheim', 'heights/-3_-2.f32': b'\0' * 16}
        for name, data in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
        (gm / 'index.json').write_text(json.dumps({'id': 'abc123', 'root': 'maps/abc123'}), encoding='utf-8')
        (self.dir / 'secret.json').write_text('{}', encoding='utf-8')
        service = self.make({'game_map': gm})
        for name, data in files.items():
            got = self.get('/game-map/maps/abc123/' + name, service)
            self.assertEqual(got[:2], (200, data), name)
        for bad in ('/game-map/maps/abc123/../../secret.json', '/game-map/../secret.json', '/game-map/maps/./index.json',
                    '/game-map/maps/abc123/tiles/0/-.webp', '/game-map/maps/abc123/tiles/0/--1_0.webp',
                    '/game-map/maps/abc123/tiles/0/-1_0.exe'):
            self.assertEqual(self.get(bad, service)[0], 404, bad)
        self.assertEqual(self.get('/game-map/maps/abc123/tiles/0/-9_-9.webp', service)[0], 404)   # not made: none
        self.assertFalse(ms.PATH_PART.match('-1_0.webp'))     # the other routes keep the stricter rule

    def test_every_route_the_toolkit_hands_over_is_answered(self):
        # A route the Toolkit hands to the map service that the service does not answer left the browser without a reply.
        src = (ROOT / 'tools' / 'toolkit_serve.py').read_text(encoding='utf-8')
        m = re.search(r"parts\[0\] in \(('game-map'[^)]*)\):\s*\n\s*return self\.map_service_made\(\)\.get", src)
        self.assertIsNotNone(m)
        for name in re.findall(r"'([a-z-]+)'", m.group(1)):
            h = Handler(self.service, {})
            self.assertTrue(self.service.get(h, [name, 'nothing.json']), name)
            self.assertTrue(h.out, name + ' sends an answer')


class Route(unittest.TestCase):
    def test_the_check_runs_in_a_closed_throwaway_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = ms.RouteChecker('amiwind-builder:test', tmp, builds=tmp)
            cmd = r.command('run-1')
            for part in (['--pull', 'never'], ['--network', 'none'], ['--label', 'amiwind.job=mapdraw'],
                         ['--label', 'amiwind.purpose=route-check'], ['--rm']):
                self.assertTrue(any(cmd[k:k + len(part)] == part for k in range(len(cmd))), part)
            self.assertIn('--read-only', cmd)
            self.assertTrue(cmd[cmd.index('--name') + 1].startswith('aw-maproute-'))
            with self.assertRaises(ValueError):
                r.command('../other')
            r.lock.acquire()
            try:
                self.assertEqual(r.check('run-1', {})[0], 409)                  # one check at a time
            finally:
                r.lock.release()
            r.runner = lambda c, t, timeout: (None, 'the check took longer than 300 s and was stopped')
            self.assertEqual(r.check('run-1', {})[0], 504)


if __name__ == '__main__':
    unittest.main()
