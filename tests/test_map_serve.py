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

    def make(self, fixed, may_write=True, route=None):
        register = ms.Register(load=lambda: [{'id': 'MAPTEST-NONE-77', 'title': 'a test entry', 'state': 'open'}],
                               rooms={}, files=[])
        return ms.MapService(ms.Folders(fixed, settings=None, defaults={}), route=route,
                             refusal=toolkit_serve.page_write_refusal, may_write=lambda h: may_write, register=register)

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

    def test_a_route_through_ghostgate_gets_its_switch_put_in(self):
        """The maintainer's ask (2026-12-26): a route through Ghostgate presses its button by itself. r014's first leg,
        south to north through the portcullis ex_gg_portcullis_01 (ref 248226, config/route-switches.json, read from
        the game's records), is saved with a USE of the switch on its south side (ref 296005) before point 2, said in
        the file's head and the answer; saved again with the USE already there, nothing more is put in; a route that
        passes no gate is left as drawn."""
        through = ((20744, 38900, 1330), (20792, 42003, 1684))
        status, d = self.post('/map-paths/save', {'path': path_doc('ghostgate-test', points=through,
                                                                    title='Ghostgate north')})
        self.assertEqual(status, 200, d)
        # Ghostgate's two portcullises, one behind the other: both switches, in the order the leg meets the gates
        self.assertEqual(d['switches'], [{'point': 2, 'ref': 296005, 'gate': 248226, 'id': 'ex_gg_portcullis_01'},
                                         {'point': 2, 'ref': 437731, 'gate': 248225, 'id': 'ex_gg_portcullis_02'}])
        text = (self.inbox / 'saved' / 'ghostgate_north.awpoint').read_text(encoding='utf-8')
        got = mp.parse_awpoint(text)
        self.assertEqual(got['uses'], [[], [{'ref': 296005}, {'ref': 437731}]])
        self.assertIn('# switch: ex_gg_portcullis_01 (ref 248226) passed: its switch ref 296005 used before point 2', text)
        self.assertIn('2 switches put in (USE)', json.dumps(self.lines()[-1]))
        doc = path_doc('ghostgate-test', points=through, title='Ghostgate north')
        doc['points'][1]['uses'] = [{'ref': 296005}, {'ref': 437731}]
        status, d = self.post('/map-paths/save', {'path': doc})
        self.assertEqual(d['switches'], [])                                         # its USE is there already
        status, d = self.post('/map-paths/save', {'path': path_doc()})
        self.assertEqual(d['switches'], [])                                         # no gate on the way

    def test_a_point_on_a_deck_is_saved_as_drawn_and_marked_with_the_deck_s_z(self):
        """A follow-ground point at the land under a deck of the served map (the page had not read its objects) is
        saved with its own Z as drawn, byte for byte, and a '# deck:' line naming the deck and the Z of its walking
        surface there; the answer says which; the crossing check reads it on the deck. The same path saved before
        without the marks gets a new file with them, its point lines unchanged; saved again, nothing new. The page's
        own deck point keeps its mark; a path drawn on another map is left as it came."""
        gm = self.dir / 'game-map'
        root = gm / 'maps' / 'abc123'
        root.mkdir(parents=True)
        port = ['dock', 'ex_t_striderport_01', 0, 0, 1100, [0, 0, 512, 0, 512, 256, 0, 256], 41510, 400, None, None,
                [0, 0, 256, 2, 1, [1085, 609], [864, 593]]]
        (root / 'objects.json').write_text(json.dumps({'format': mp.OBJECTS_FORMAT, 'objects': [port]}), encoding='utf-8')
        (gm / 'index.json').write_text(json.dumps({'id': 'abc123', 'root': 'maps/abc123',
                                                   'layers': {'objects': 'objects.json'}}), encoding='utf-8')
        service = self.make({'inbox': self.inbox, 'notify': self.events, 'game_map': gm})
        name = 'dock ref 41510 ex_t_striderport_01'
        drawn = path_doc(points=((100, 100, 435), (300, 100, 435), (900, 100, 435)))
        status, d = self.post('/map-paths/save', {'path': drawn})          # no map served: saved as drawn, no marks
        self.assertEqual((status, d['how'], d['decks']), (200, 'new', []))
        first = (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8')
        status, d = self.post('/map-paths/save', {'path': drawn}, service)
        self.assertEqual((status, d['how']), (200, 'revision'))           # the marks make it a new file
        self.assertEqual(d['decks'], [{'point': 1, 'z': 435, 'walked': 1085, 'deck': name + ' z 1085'},
                                      {'point': 2, 'z': 435, 'walked': 864, 'deck': name + ' z 864'}])
        self.assertEqual(d['warnings'], [])                    # walked on the deck: never under it
        text = (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8')
        self.assertIn('\n100 100 435\n# deck: %s z 1085\n300 100 435\n# deck: %s z 864\n900 100 435\n' % (name, name),
                      text)
        points = [l for l in first.split('\n') if mp.POINT_LINE.match(l)]
        self.assertEqual([l for l in text.split('\n') if mp.POINT_LINE.match(l)], points)   # byte for byte
        self.assertEqual(points, ['100 100 435', '300 100 435', '900 100 435'])
        self.assertIn('2 points marked on the deck under them', self.lines()[-1]['text'])
        status, d = self.post('/map-paths/save', {'path': drawn}, service)
        self.assertEqual((d['how'], len(d['decks'])), ('unchanged', 2))   # the same marks: nothing new written
        page = path_doc(name='page', title='Up the port', points=((100, 100, 1085), (900, 100, 435)))
        page['points'][0].update(zsrc='world', deck=name + ' z 1085')
        status, d = self.post('/map-paths/save', {'path': page}, service)
        self.assertEqual((status, d['decks']), (200, []))
        self.assertIn('\n100 100 1085\n# deck: %s z 1085\n900 100 435\n' % name,
                      (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8'))
        other = path_doc(name='elsewhere', title='Another map', map='ffff', points=((100, 100, 435), (900, 100, 435)))
        status, d = self.post('/map-paths/save', {'path': other}, service)
        self.assertEqual((status, d['decks']), (200, []))
        self.assertEqual(self.post('/map-paths/save', {'path': path_doc(name='none-here')})[1]['decks'], [])  # no map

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

    def test_the_newest_walk_for_the_map_marks(self):
        """/map-paths/list.json carries each saved route's newest walk for the Map's marks (route_checks.walk_mark): a
        failed one its point, the route's waypoints and where it stopped; a passed one where it ended; a route not
        walked none, drawn as before; a file changed since its walk says so."""
        import route_checks as rc
        saved = self.inbox / 'saved'
        a = self.post('/map-paths/save', {'path': path_doc()})[1]
        b = self.post('/map-paths/save', {'path': path_doc(name='other', title='Seyda Neen to the lighthouse',
                                                           points=((100, 900, 5), (300, 900, 0), (500, 900, 0)))})[1]
        c = self.post('/map-paths/save', {'path': path_doc(name='third', title='Seyda Neen to the silt strider',
                                                           points=((100, 1900, 5), (300, 1900, 0)))})[1]
        self.assertEqual([d['id'] for d in (a, b, c)], ['r001', 'r002', 'r003'])

        def record(d, **extra):
            name = d['file'].split('/')[-1]
            size, fnv = rc.file_key(saved / name)
            r = {'id': d['id'], 'result': 'passed', 'build': 'v0.0.77-dev2 67e0a78', 'run': d['id'],
                 'utc': '2026-12-26 12:23 UTC', 'file': name, 'bytes': size, 'fnv1a': fnv, 'point': None,
                 'place': 'map seyda, Exterior, cell 0,0 (Bitter Coast Region / Seyda Neen), local 300 200 0, global '
                          '300 200 0, facing E 090 P:0', 'why': None}
            r.update(extra)
            return r
        stop = 'map seyda, Exterior, cell 0,0 (Bitter Coast Region), local 180 900 4, global 180 900 4, facing E 090 P:0'
        why = ('failed: blocked: point 300 900 0 (waypoint 2 of 3) the walk toward its map stopped 55 from it, in the '
               'way: the map (a wall or a fixed shape)')
        rc.append_walks(saved, [record(a), record(b, result='failed', point=2, place=stop, why=why)])
        listed = {p['id']: p['check'] for p in self.get('/map-paths/list.json')[1]['paths']}
        self.assertEqual(listed['r002']['walk'], {
            'result': 'failed', 'point': 2, 'of': 3, 'target': [300, 900, 0], 'global': [180, 900, 4], 'place': stop,
            'why': why, 'help': None, 'build': 'v0.0.77-dev2 67e0a78', 'run': 'r002', 'utc': '2026-12-26 12:23 UTC',
            'changed': False})
        self.assertEqual((listed['r002']['verified'], listed['r001']['verified']), (False, True))
        self.assertEqual({k: listed['r001']['walk'][k] for k in ('result', 'point', 'of', 'global', 'why', 'changed')},
                         {'result': 'passed', 'point': None, 'of': 2, 'global': [300, 200, 0], 'why': None,
                          'changed': False})
        self.assertIsNone(listed['r003']['walk'])                     # not walked: no mark, drawn as before
        with open(saved / a['file'].split('/')[-1], 'a', encoding='utf-8', newline='\n') as f:
            f.write('# a note added since its walk\n')
        listed = {p['id']: p['check'] for p in self.get('/map-paths/list.json')[1]['paths']}
        self.assertEqual((listed['r001']['verified'], listed['r001']['walk']['changed']), (False, True))

    def test_lava_a_warning_in_a_pool_information_on_lava_rock(self):
        gm = self.dir / 'game-map'
        root = gm / 'maps' / 'lava1'
        root.mkdir(parents=True)
        pool = ['lava', 'in_t_lava_01', 0, 0, 150, [0, 0, 400, 0, 400, 400, 0, 400], 78, 150, None, None, None, None,
                {'dps': 20.0, 'visible': [[0, 0, 400, 300]]}]
        (root / 'objects.json').write_text(json.dumps({'format': mp.OBJECTS_FORMAT, 'objects': [pool]}), encoding='utf-8')
        squares = [1] * 256
        squares[2 * 16 + 3] = 3                                       # x 1536 to 2048, y 1024 to 1536: lava rock
        (root / 'squares.u16').write_bytes(b''.join(v.to_bytes(2, 'little') for v in squares))
        (gm / 'index.json').write_text(json.dumps({
            'id': 'lava1', 'root': 'maps/lava1', 'cells': [[0, 0]],
            'textures': [{'n': 1, 'id': 'T_grass', 'texture': 'tx_t_grass.tga', 'lava': False},
                         {'n': 3, 'id': 'T_lava03', 'texture': 'Tx_T_lava03.tga', 'lava': True}],
            'layers': {'objects': 'objects.json', 'squares': 'squares.u16'}}), encoding='utf-8')
        service = self.make({'inbox': self.inbox, 'notify': self.events, 'game_map': gm})
        status, d = self.post('/map-paths/save', {'path': path_doc(points=((-100, 200, 100), (500, 200, 100)))}, service)
        self.assertEqual((status, d['warnings']), (200, ['leg 1-2 crosses lava: in_t_lava_01 (ref 78)']))
        self.assertIn('\n# warning: leg 1-2 crosses lava: in_t_lava_01 (ref 78)\n',
                      (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8'))
        # over its buried part (outside its visible part) and over the lava rock: no warning; the rock is said in the
        # route checks list as information
        status, d = self.post('/map-paths/save', {'path': path_doc(points=((-100, 350, 100), (500, 350, 100),
                                                                           (1800, 1300, 0)))}, service)
        self.assertEqual((status, d['warnings']), (200, []))
        checks = (self.inbox / 'saved' / 'checks.txt').read_text(encoding='utf-8')
        self.assertIn('\t1 to look at\t0\tleg 1 in_t_lava_01 (ref 78) (lava: it hurts)\t', checks)
        self.assertIn('\tno crossing to look at; on lava rock ground (a land texture; it does not hurt): leg 2-3 '
                      '(T_lava03)\t', checks)

    def test_place_names_said_never_refused(self):
        gm = self.dir / 'game-map'
        root = gm / 'maps' / 'pl1'
        root.mkdir(parents=True)
        (root / 'place-index.json').write_text(json.dumps({'format': mp.PLACE_INDEX_FORMAT, 'places': [
            ['Molag Mar', 'place', 'Molag Amur Region', 13, -8, 110592, -61440, 400, False, None],
            ['Erabenimsun Camp', 'place', 'Molag Amur Region', 13, -1, 110592, -4096, 1300, False, None],
            ['Seyda Neen', 'place', 'Bitter Coast Region', -2, -9, -12000, -70000, 100, False, None]]}),
            encoding='utf-8')
        (gm / 'index.json').write_text(json.dumps({'id': 'pl1', 'root': 'maps/pl1',
                                                   'layers': {'place_index': 'place-index.json'}}), encoding='utf-8')
        service = self.make({'inbox': self.inbox, 'notify': self.events, 'game_map': gm})
        status, d = self.post('/map-paths/save', {'path': path_doc(title='Molag Maar to Erabenimsum Camp'),
                                                  'from': 'Molag Mar', 'to': 'erabenimsun camp'}, service)
        self.assertEqual(status, 200)
        self.assertEqual(d['names'], ['title: "Molag Maar" names no place; the nearest: Molag Mar',
                                      'title: "Erabenimsum Camp" names no place; the nearest: Erabenimsun Camp',
                                      'to: "erabenimsun camp" is "Erabenimsun Camp" in the game'])
        self.assertEqual(d['title'], 'Molag Maar to Erabenimsum Camp')       # kept as typed
        text = (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8')
        self.assertIn('\n# place: title: "Molag Maar" names no place; the nearest: Molag Mar\n', text)
        self.assertIn('with 3 place names to look at', self.lines()[-1]['text'])
        status, d = self.post('/map-paths/save', {'path': path_doc(title='Molag Mar to Seyda Neen', name='other'),
                                                  'from': 'Molag Mar', 'to': 'Seyda Neen'}, service)
        self.assertEqual((status, d['names']), (200, []))
        self.assertNotIn('# place:', (self.inbox / 'saved' / d['file'].split('/')[-1]).read_text(encoding='utf-8'))
        # a map made before the place index: its place markers are read instead
        (gm / 'index.json').write_text(json.dumps({'id': 'pl0', 'root': 'maps/pl1', 'layers': {'places': 'places.json'}}),
                                       encoding='utf-8')
        (root / 'places.json').write_text(json.dumps({'regions': [], 'doors': [], 'places': [
            {'name': 'Molag Mar', 'x': 110592, 'y': -61440, 'cells': [[13, -8]], 'names': ['Molag Mar']}]}),
            encoding='utf-8')
        status, d = self.post('/map-paths/save', {'path': path_doc(title='To Molag Maar', name='third')}, service)
        self.assertEqual(d['names'], ['title: "Molag Maar" names no place; the nearest: Molag Mar'])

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


class Overlay(Base):
    """GET /map-paths/links.json: the validation overlay, the route network's "overlay" rows of the inbox's
    saved/links.json read as given; a row the page cannot draw is left out and named, never mended; without the file
    an empty layer and why; a file that is no route network is refused with why; read again when the file changes."""

    ROWS = [{'status': 'drawn', 'kind': 'route', 'id': 'r002', 'line': [[1, 2, 3], [4, 5, 6]]},
            {'status': 'alternate', 'kind': 'crossing', 'id': 'j1:r002>r003', 'queue': None, 'verdict': 'unknown',
             'line': [[1, 2, 3], [4.5, 5, 6.25]]},
            {'status': 'awaiting a walk', 'kind': 'gap', 'id': 'g1:r002>r003', 'queue': 'r001',
             'verdict': 'offline-checked', 'line': [[1, 2, 3], [7, 8, 9], [10, 11, 12]]},
            {'status': 'generated', 'kind': 'detour', 'id': 'j1:r003>r002:0', 'line': [[0, 0, 0], [1, 1, 1]]},
            {'status': 'failed', 'kind': 'end', 'id': 'j2:r002>r004', 'queue': None, 'verdict': 'failed offline',
             'line': [[0, 0, 0], [1, 1, 1]]},
            {'status': 'walked', 'kind': 'end', 'id': 'x1', 'line': [[0, 0, 0], [1, 1, 1]]},
            {'status': 'failed', 'kind': 'end', 'id': 'x2', 'line': [[0, 0, 0]]}]

    def write(self, doc):
        saved = self.inbox / 'saved'
        saved.mkdir(parents=True, exist_ok=True)
        (saved / ms.LINKS_FILE).write_text(json.dumps(doc), encoding='utf-8')

    def test_the_rows_as_the_network_gives_them(self):
        status, d = self.get('/map-paths/links.json')
        self.assertEqual((status, d['ok'], d['file'], d['overlay'], d['counts']), (200, True, None, [], {}))
        self.assertIn('no saved/links.json in the Map\'s inbox yet', d['why'])
        self.write({'format': ms.LINKS_FORMAT, 'links': [{'contact': 'j1'}], 'queue': [], 'overlay': self.ROWS})
        status, d = self.get('/map-paths/links.json')
        self.assertEqual((status, d['ok'], d['file'], d['format'], d['why']),
                         (200, True, 'saved/links.json', 'aw-route-links-1', None))
        want = [dict(r, verdict=r.get('verdict'), queue=r.get('queue')) for r in self.ROWS[:5]]
        self.assertEqual(d['overlay'], want)                          # as given: no status worked out again
        self.assertEqual(d['counts'], {'drawn': 1, 'alternate': 1, 'generated': 1, 'awaiting a walk': 1, 'failed': 1})
        self.assertEqual(d['dropped'], [{'row': 6, 'why': 'its status is none of drawn, alternate, generated, '
                                                           'awaiting a walk, failed'},
                                        {'row': 7, 'why': 'its line is not 2 to 8192 points of X Y Z'}])
        self.assertEqual(d['dropped_count'], 2)
        # changed: read again
        self.write({'format': ms.LINKS_FORMAT, 'overlay': self.ROWS[:1]})
        self.assertEqual([r['id'] for r in self.get('/map-paths/links.json')[1]['overlay']], ['r002'])
        # another file of that name: refused, never drawn
        self.write({'format': 'aw-something-else', 'overlay': self.ROWS})
        status, d = self.get('/map-paths/links.json')
        self.assertEqual((status, d['ok'], d['overlay']), (200, False, []))
        self.assertIn('not a route network file (format aw-route-links-1)', d['why'])
        (self.inbox / 'saved' / ms.LINKS_FILE).write_text('{not json', encoding='utf-8')
        self.assertFalse(self.get('/map-paths/links.json')[1]['ok'])
        with self.assertRaises(ValueError):
            ms.overlay_rows({'format': ms.LINKS_FORMAT})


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

    def test_state_names_the_map_served_now(self):
        # An open page compares state.json's "map" with the map it loaded (map.html checkServedMap): another map put in
        # the folder's place is named at once, with no restart of the server.
        gm = self.dir / 'game-map'
        gm.mkdir()
        (gm / 'index.json').write_text(json.dumps({'id': 'bbdf79c7a05e9263', 'root': 'maps/bbdf79c7a05e9263'}), encoding='utf-8')
        service = self.make({'game_map': gm})
        self.assertEqual(self.get('/map-paths/state.json', service)[1]['map'], 'bbdf79c7a05e9263')
        (gm / 'index.json').write_text(json.dumps({'id': 'caa8ebcbabd85142', 'root': 'maps/caa8ebcbabd85142'}), encoding='utf-8')
        self.assertEqual(self.get('/map-paths/state.json', service)[1]['map'], 'caa8ebcbabd85142')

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


class FakeRoute:
    """A route checker that answers without a container, keeping each request it was given."""
    image = 'amiwind-builder:test'

    def __init__(self):
        self.asked = []

    def command(self, run, count=True):
        if not isinstance(run, str) or not ms.RUN_NAME.match(run):
            raise ValueError('a build run is named with A-Z a-z 0-9 . _ -')

    def runs(self):
        return ['run-1']

    def check(self, run, request):
        self.asked.append((run, request))
        return 200, {'format': 'aw-map-route-check-1', 'ok': True, 'walker': request.get('walker', 'v2'), 'legs': []}


class RouteWalker(Base):
    def test_the_walker_beside_plan_reaches_the_check(self):
        import walk_route
        self.assertEqual(ms.ROUTE_WALKERS[0], walk_route.DEFAULT_WALKER)       # the planner's default first
        self.assertEqual(sorted(ms.ROUTE_WALKERS), sorted(walk_route.WALKERS))
        fake = FakeRoute()
        service = self.make({'inbox': self.inbox, 'notify': self.events}, route=fake)
        self.assertEqual(self.get('/map-paths/state.json', service)[1]['walkers'], ['v2', 'v1'])
        body = {'run': 'run-1', 'mode': 'assisted', 'points': [[0, 0, None], [512, 0, None]], 'swim': False}
        for walker in ('v1', 'v2'):
            status, answer = self.post('/map-route/check', dict(body, walker=walker), service)
            self.assertEqual((status, answer['walker']), (200, walker))
            self.assertEqual(fake.asked[-1][1]['walker'], walker)
        self.assertEqual(self.post('/map-route/check', body, service)[0], 200)
        self.assertNotIn('walker', fake.asked[-1][1])                          # none named: the planner's default
        asked = len(fake.asked)
        status, answer = self.post('/map-route/check', dict(body, walker='v3'), service)
        self.assertEqual(status, 400)
        self.assertIn('walker is v2 or v1', answer['error'])
        self.assertEqual(len(fake.asked), asked)                               # refused before the check


if __name__ == '__main__':
    unittest.main()
