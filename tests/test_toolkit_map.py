# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Map page (amiwind-toolkit/map.html, map-core.js, the layer modules): the page and tools/map_paths.py
write and read the same .awpoint files (the JS half runs under node: tests/test_toolkit_map.js, fed what map_paths.py
writes and refuses), and the page has what it promises: the Layers box with its readout and the corner readout, the
draw tool that just draws (a click a point, a drag a line), Follow ground on by default, the FIND end, the saves into
the local folder, guarded storage, and no outside scripts."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'amiwind-toolkit'
sys.path.insert(0, str(ROOT / 'tools'))
import map_paths as mp  # noqa: E402
import waypoint_index as wi  # noqa: E402

# titles whose file names the page shows (C.waypointFile) as the server saves them (waypoint_index.slug)
TITLES = ['Seyda Neen to Balmora', "Ald'ruhn to Ald\u2019ruhn", '\u00c9bonheart, the long way!', '', '!!!',
          'Seyda Neen to Caldera Mine and back', 'x' * 200, 'Tel\tVos \u2014 Vos', 'Caf\u00e9 \u65e5 end']

PATHS = [
    {'name': 'seyda-to-pelagiad', 'title': 'Seyda Neen to Pelagiad using regular roads', 'colour': '#4DA3FF',
     'comments': ['kind=manual map=ab12'], 'head': ['# drawn by: the maintainer'],
     'note': 'take the bridge,\nnot the river\tbed',
     'points': [{'g': [-10957, -72364, 282], 'notes': ['requires swimming or Water Walking to get across here'],
                 'node': 'door:113864', 'comment': 'swim or Water Walking here\n\n\tthe reeds hide a ledge'},
                {'g': [-14416, -18800, 379], 'notes': [], 'comment': ('ab ' * 90).strip()},
                {'g': [-15920, -17296, 1129], 'comment': 'caf\u00e9 ' * 40 + 'end'}],
     'find': {'kind': 'npc', 'record': 'caius cosades'}},
    {'name': 'own-heights', 'followground': False, 'points': [{'g': [1, 2, 900]}, {'g': [-3, -4, -5]}],
     'find': {'kind': 'door', 'ref': 113864}},
    {'name': 'plain', 'points': [{'g': [0, 0, 0]}]},
    # ROUTE-SWITCH-PRESS-77: the switches used on the way, before their point (the Ghostgate's two, then a quoted id)
    {'name': 'ghostgate', 'title': 'From Ghostgate to Dagoth Ur',
     'points': [{'g': [20769, 38483, 1183], 'notes': ['the south switch next']},
                {'g': [20792, 42003, 1684], 'uses': [{'ref': 296005}, {'ref': 437731}]},
                {'g': [20800, 42100, 1700], 'uses': [{'record': 'a switch'}, {'record': 'ref'}, {'record': 'ex_x'}]}],
     'find': {'kind': 'door', 'ref': 210892}},
]
REFUSED = ['AWPOINT 1\nEXTERIOR\nFIND npc fargoth\n1 2 3\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND npc a\nFIND npc b\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND creature x\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND npc\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND door ref 12x\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND npc caius cosades\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND npc fargoth\n4 5 6\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nFOLLOWGROUND on\n',
           'AWPOINT 1\nEXTERIOR\nFOLLOWGROUND on\nFOLLOWGROUND off\n1 2 3\n', 'AWPOINT 1\nEXTERIOR\nFOLLOWGROUND up\n1 2 3\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nTITLE late\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\n' + 'NOTE n\n' * 5,
           'AWPOINT 1\nEXTERIOR\n12345678 1 1\n', 'AWPOINT 2\nEXTERIOR\n1 2 3\n', 'AWPOINT 1\n1 2 3\n',
           'AWPOINT 1\nEXTERIOR\n',
           # ROUTE-SWITCH-PRESS-77: USE lines
           'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\n# x\nFIND npc a\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\nNOTE late\n4 5 6\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE door 5\n4 5 6\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 0\n4 5 6\n', 'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE activator\n4 5 6\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nUSE activator a b\n4 5 6\n', 'AWPOINT 1\nUSE ref 5\nEXTERIOR\n1 2 3\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\n' + 'USE ref 5\n' * 5 + '4 5 6\n',
           'AWPOINT 1\nEXTERIOR\n1 2 3\nFIND npc a\nUSE ref 5\n']
USES = ['USE ref 296005', 'USE activator ex_gg_gateswitch_02', 'USE activator "a switch"', 'USE activator "ref"']
FINDS = ['FIND npc fargoth', 'FIND npc "caius cosades"', 'FIND npc ref 41523', 'FIND door ref 113864', 'FIND door "ref"']


def object_fixture():
    """A made map's objects.json value as tools/game_map.py object_layers writes it (synthetic models, never the game's)
    and the paths the crossing check is tried on: {'value', 'paths': {name: points}}. None without numpy."""
    try:
        import game_map as gm
    except ImportError:
        return None
    square = [[-256, -256], [256, -256], [256, 256], [-256, 256]]
    models = {'x\\ex_t_house.nif': (square, 0.0, 600.0, None),
              'x\\ex_t_steps.nif': ([[-64, -256], [64, -256], [64, 256], [-64, 256]], 0.0, 200.0, [0, 1]),
              'd\\t_door.nif': ([[-40, -10], [40, -10], [40, 10], [-40, 10]], -100.0, 100.0, None),
              'x\\ex_t_bridge.nif': ([[-400, -64], [400, -64], [400, 64], [-400, 64]], -20.0, 20.0, None),
              'x\\ex_t_plat.nif': ([[-400, -64], [400, -64], [400, 64], [-400, 64]], -300.0, 20.0, None),
              'x\\ex_t_arch.nif': ([[-128, -32], [128, -32], [128, 32], [-128, 32]], 0.0, 100.0, None),
              'x\\ex_t_kerb.nif': ([[-200, -100], [200, -100], [200, 100], [-200, 100]], 0.0, 20.0, None),
              'x\\ex_t_wall_gate.nif': ([[-256, -16], [256, -16], [256, 16], [-256, 16]], 0.0, 400.0, None),
              'x\\ex_t_canal.nif': ([[-256, -256], [256, -256], [256, 256], [-256, 256]], -300.0, 0.0, None),
              'f\\flora_t_tree.nif': ([[-50, -50], [50, -50], [50, 50], [-50, 50]], 0.0, 500.0, None)}
    records = {'ex_t_house_01': ('STAT', 'x\\ex_t_house.nif'), 'ex_t_steps_01': ('STAT', 'x\\ex_t_steps.nif'),
               't_door_01': ('DOOR', 'd\\t_door.nif'), 'ex_t_bridge_01': ('STAT', 'x\\ex_t_bridge.nif'),
               'ex_t_bridge_02': ('STAT', 'x\\ex_t_plat.nif'), 'ex_t_wall_gate_01': ('STAT', 'x\\ex_t_wall_gate.nif'),
               'ex_t_canal_01': ('STAT', 'x\\ex_t_canal.nif'),
               'ex_t_arch_01': ('STAT', 'x\\ex_t_arch.nif'), 'ex_t_kerb_01': ('STAT', 'x\\ex_t_kerb.nif'),
               'flora_t_tree_01': ('STAT', 'f\\flora_t_tree.nif')}
    places = [(101, 'ex_t_house_01', 1000, 1000, 0, 0.0), (102, 'ex_t_steps_01', 3000, 1000, 0, 1.5707963267948966),
              (103, 't_door_01', 1000, 744, 50, 0.0), (104, 'ex_t_bridge_01', 5000, 1000, 0, 0.0),
              (105, 'ex_t_arch_01', 1000, 3000, 400, 0.0), (106, 'ex_t_kerb_01', 3000, 3000, 0, 0.0),
              (107, 'flora_t_tree_01', 5000, 3000, 0, 0.0), (108, 'ex_t_bridge_02', 5000, 5000, 300, 0.0),
              (109, 'ex_t_wall_gate_01', 7000, 1000, 0, 0.0), (110, 'ex_t_canal_01', 7000, 3000, 200, 0.0)]
    world = {'cells': {(0, 0): {'refs': [{'number': n, 'id': i, 'position': [float(x), float(y), float(z)],
                                          'rotation_radians': [0.0, 0.0, r], 'scale': 1.0}
                                         for n, i, x, y, z, r in places]}},
             'objects': {k: {'type': t, 'model': m, 'organic': False, 'name': ''} for k, (t, m) in records.items()}}
    objects, flora, _ = gm.object_layers(world, models)
    value = {'format': mp.OBJECTS_FORMAT, 'kinds': list(gm.KINDS), 'row': gm.OBJECT_ROW, 'objects': objects}
    paths = {'through the house': [[500, 1000, 0], [1500, 1000, 0]],
             'along the steps': [[2600, 1000, 0], [3400, 1000, 0]],
             'onto the steps from the side': [[3000, 700, 0], [3000, 1300, 0]],
             'along, then off by the side': [[2600, 1000, 0], [3000, 1000, 0], [3000, 1300, 0]],
             'in by the door': [[1000, 300, 0], [1000, 800, 0]],
             'past the door, through the house': [[1000, 300, 0], [1000, 1100, 0]],
             'over the bridge': [[5000, 600, 0], [5000, 1400, 0]],
             'under the arch': [[1000, 2700, 0], [1000, 3300, 0]],
             'over the kerb': [[3000, 2700, 0], [3000, 3300, 0]],
             'through the tree': [[5000, 2700, 0], [5000, 3300, 0]],
             'across the deck, bank to bank': [[5000, 4600, 0], [5000, 5400, 0]],
             'on the ground under the deck': [[5000, 4600, 0], [5000, 5000, 0], [5000, 5400, 0]],
             'on the deck': [[5000, 4600, 0], [5000, 5000, 320], [5000, 5400, 0]],
             'far under the deck, head room': [[5000, 4600, -400], [5000, 5000, -400], [5000, 5400, -400]],
             'on the deck, its railing higher': [[5000, 4600, 0], [5000, 5000, 220], [5000, 5400, 0]],
             'through the gate': [[7000, 700, 0], [7000, 1300, 0]],
             'along the canal side': [[6600, 3000, 200], [7000, 3000, 200], [7400, 3000, 200]],
             'down in the canal': [[6600, 3000, 0], [7000, 3000, 0]]}
    return {'value': value, 'flora': {'format': mp.OBJECTS_FORMAT, 'objects': flora}, 'paths': paths,
            'old_row': ['building', 'ex_old', 0, 0, 300, [0, 0, 100, 0, 100, 100, 0, 100]]}


def written(path):
    pts = path['points']
    head = list(path.get('head', [])) + (mp.note_lines('note', path['note']) if path.get('note') else [])
    return mp.awpoint_text([p['g'] for p in pts], path.get('name'), path.get('colour'), path.get('comments', ()),
                           notes=[p.get('notes') for p in pts], title=path.get('title'), head=head,
                           nodes=[p.get('node') for p in pts], find=path.get('find'),
                           followground=path.get('followground', True),
                           point_comments=[p.get('comment') for p in pts], uses=[p.get('uses') for p in pts])


def prefix(text):
    try:
        mp.parse_awpoint(text)
    except ValueError as e:
        m = str(e)
        return m[:m.index(':') + 1] if m.startswith('line ') else m
    raise AssertionError('map_paths.py takes %r' % text)


def page():
    return (KIT / 'map.html').read_text(encoding='utf-8')


class Page(unittest.TestCase):
    def test_shipped_and_reached_from_the_header(self):
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('amiwind-toolkit/map.html', 'amiwind-toolkit/map-core.js', 'amiwind-toolkit/map-layers.js',
                     'amiwind-toolkit/map-layer-grid.js', 'tests/test_toolkit_map.js', 'docs/TOOLKIT_MAP.md'):
            self.assertIn(name, listed)
        html = page()
        self.assertIn("AmiWindToolkitHeader.mount('Map')", html)
        self.assertEqual(re.findall(r'<script src="([^"]+)"', html)[:3], ['header.js', 'map-core.js', 'map-layers.js'])
        self.assertNotRegex(html, r'<script src="(https?:)?//', 'no outside scripts')
        self.assertNotRegex(html, r'<link [^>]*href="(https?:)?//', 'no outside styles')

    def test_layers_box_readout_and_corner(self):
        html = page()
        box = html[html.index('<details id="layersbox"'):html.index('</details>', html.index('<details id="layersbox"'))]
        self.assertIn('id="layerlist"', box)
        self.assertIn('id="readout"', box)                          # the readout at the bottom of the box
        self.assertIn('<div id="cornerread"></div>', html)           # and in the map's corner when it is folded
        self.assertIn("$('layersbox').addEventListener('toggle'", html)
        self.assertIn("'pointer X ' + g[0] + '  Y ' + g[1]", html)
        self.assertIn('C.gameUnits(', html)

    def test_the_draw_tool_just_draws(self):
        html = page()
        self.assertNotIn('value="free"', html)            # one draw tool: a click a point, a drag moves the map
        self.assertIn('<option value="draw">Draw (click adds a point, drag moves)</option>', html)
        self.assertIn("drag = {kind: 'line'", html)                 # the freehand pen (or Ctrl+drag) draws a line
        self.assertIn('id="freehand" aria-pressed=', html)
        self.assertIn('<input type="checkbox" id="pground" checked> Follow ground', html)
        self.assertIn('C.placePoint(', html)
        self.assertNotIn('prompt(', html)                          # no question per point

    def test_find_and_the_local_saves(self):
        html = page()
        self.assertIn('id="pfindkind"', html)
        self.assertIn("post('/map-paths/save'", html)
        self.assertIn('id="dlawpoint"', html)                       # the browser download stays, as its own button
        self.assertIn("'/map-paths/file/' + encodeURIComponent(file)", html)
        self.assertIn('find: p.find || null, followground: p.followground !== false', html)

    def test_drawn_planned_and_walked_are_layers_apart(self):
        html = page()
        for layer, label in (('paths', 'Drawn'), ('planned', 'Planned'), ('runs', 'Walked')):
            self.assertRegex(html, r"own\('%s', '%s', true, \d+, " % (layer, label))
        self.assertIn('drawPaths(p => !isWalked(p))', html)      # Drawn: every path but a recorded walk
        self.assertIn('drawPaths(isWalked); });', html)          # Walked: the recorded walks with the trails
        # the plan never writes over the line as drawn: it is kept beside it until Take the plan
        check = html[html.index('async function routeCheck'):html.index('// ---- the main draw ----')]
        self.assertIn('p.planned = ', check)
        self.assertNotIn('p.points = ', check)
        self.assertIn('id="takeplan"', html)
        self.assertIn('drawEditing();', html)                    # the line being drawn shows with every layer off

    def test_open_paths_survive_a_reload(self):
        # the store itself is tested in test_toolkit_map.js; here: the page keeps, restores and lets go of the paths
        html = page()
        self.assertIn('keepOpenSoon(); }', html[html.index('function changed()'):])
        self.assertIn('renderSide(); restoreOpen();', html)
        self.assertIn("window.addEventListener('pagehide'", html)
        # saved = the text last saved, committed, sent as an example or opened from the saved folder: the function and
        # those four; kept by the path's name, never on the path (it would be written into a save)
        self.assertEqual(html.count('markSaved('), 5)
        self.assertNotIn('savedSig', html)
        self.assertIn('C.draftStore(STORE).keep(paths, stamp(), unsaved)', html)
        restore = html[html.index('function restoreOpen()'):html.index("window.addEventListener('pagehide'")]
        self.assertNotIn('markSaved', restore)                     # a path restored from the browser is not saved

    def test_new_path_asks_first(self):
        html = page()
        top = html[:html.index('<h2>Paths</h2>')]
        self.assertIn('<button id="newpath"', top)                 # in the top bar, beside the draw mode
        self.assertIn("$('newpath').onclick = newPathAsked;", html)
        self.assertIn("window.addEventListener('beforeunload'", html)

    def test_hidden_hides(self):
        # A rule that sets display (flex, block) beats the hidden attribute, so "No game map here yet" (#empty, display
        # flex) stayed over a loaded map, and the .row boxes (#pzrow, #recordedrow) showed when hidden. One rule makes
        # hidden win over every display rule of the page.
        html = page()
        style = html[html.index('<style>'):html.index('</style>')]
        self.assertRegex(style, r'(^|\n)\[hidden\]\{display:none!important\}')
        toggled = set(re.findall(r"\$\('([\w-]+)'\)\.hidden\s*=", html))
        toggled |= set(re.findall(r'<\w+ [^>]*id="([\w-]+)"[^>]* hidden[ >]', html))
        self.assertTrue({'empty', 'pzrow', 'recordedrow', 'pathform', 'noteform'} <= toggled, sorted(toggled))
        self.assertEqual(len(re.findall(r'display\s*:[^;}]*!\s*important', style)), 1,
                         'another !important display rule would beat [hidden]')

    def test_storage_is_guarded(self):
        html = page()
        self.assertEqual(html.count('window.localStorage'), 1)
        self.assertIn('const STORE = (() => { try { return window.localStorage; } catch (e) { return null; } })();', html)
        core = (KIT / 'map-core.js').read_text(encoding='utf-8')
        for m in re.finditer(r'storage\.(getItem|setItem)', core):
            line = core[core.rfind('\n', 0, m.start()) + 1:m.start()]
            self.assertIn('try {', line, 'unguarded storage access')


class Crossings(unittest.TestCase):
    """The crossing check (map_paths.crossings; the page's twin is map-core.js crossings, compared in Core) on the rows
    tools/game_map.py writes."""
    def setUp(self):
        self.fx = object_fixture()
        if self.fx is None:
            self.skipTest('numpy unavailable')
        self.objects = mp.object_rows(self.fx['value'])

    def hits(self, name):
        return [(h['leg'], h['id'], h['why']) for h in mp.crossings(self.fx['paths'][name], self.objects)]

    def test_rows_as_written(self):
        rows = {o['id']: o for o in self.objects}
        self.assertEqual(sorted(rows), ['ex_t_arch_01', 'ex_t_bridge_01', 'ex_t_bridge_02', 'ex_t_canal_01',
                                        'ex_t_house_01', 'ex_t_kerb_01', 'ex_t_steps_01', 'ex_t_wall_gate_01',
                                        't_door_01'])
        self.assertEqual({k for k, o in rows.items() if o['deck']}, {'ex_t_bridge_01', 'ex_t_bridge_02', 'ex_t_canal_01'})
        self.assertEqual({k for k, o in rows.items() if o['gate']}, {'ex_t_wall_gate_01'})
        self.assertEqual(mp.deck_at(5000, 5000, self.objects)['id'], 'ex_t_bridge_02')
        self.assertIsNone(mp.deck_at(1000, 1000, self.objects))
        house = rows['ex_t_house_01']
        self.assertEqual((house['kind'], house['ref'], house['top'], house['bottom']), ('building', 101, 600, 0))
        self.assertEqual(house['box'], [744, 744, 1256, 1256])
        self.assertTrue(rows['ex_t_steps_01']['stair'])
        ax = rows['ex_t_steps_01']['axis']
        self.assertAlmostEqual(abs(ax[0]), 1.0, places=3)           # the model's y axis, turned a quarter: world x
        self.assertIsNone(house['axis'])
        old = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [self.fx['old_row']]})[0]
        self.assertEqual((old['ref'], old['bottom'], old['axis']), (0, None, None))
        with self.assertRaises(ValueError):
            mp.object_rows({'format': 'something else', 'objects': []})

    def test_what_is_flagged(self):
        self.assertEqual(self.hits('through the house'), [(0, 'ex_t_house_01', 'runs into')])
        self.assertEqual(self.hits('along the steps'), [])
        self.assertEqual(self.hits('onto the steps from the side'), [(0, 'ex_t_steps_01', 'enters the stairs from the side')])
        self.assertEqual(self.hits('along, then off by the side'), [(1, 'ex_t_steps_01', 'enters the stairs from the side')])
        self.assertEqual(self.hits('in by the door'), [])
        self.assertEqual(self.hits('past the door, through the house'), [(0, 'ex_t_house_01', 'runs into')])
        self.assertEqual(self.hits('over the bridge'), [])
        self.assertEqual(self.hits('under the arch'), [])
        self.assertEqual(self.hits('over the kerb'), [])
        self.assertEqual(self.hits('through the tree'), [])          # flora is its own file, never checked
        self.assertEqual(self.hits('across the deck, bank to bank'), [])     # on and off by its ends: on it
        self.assertEqual(self.hits('on the ground under the deck'), [(0, 'ex_t_bridge_02', 'goes under the deck of'),
                                                                     (1, 'ex_t_bridge_02', 'goes under the deck of')])
        self.assertEqual(self.hits('on the deck'), [])
        self.assertEqual(self.hits('far under the deck, head room'), [(0, 'ex_t_bridge_02', 'goes under the deck of'),
                                                                      (1, 'ex_t_bridge_02', 'goes under the deck of')])
        self.assertEqual(self.hits('through the gate'), [(0, 'ex_t_wall_gate_01', 'passes the gate')])
        gate = mp.crossings(self.fx['paths']['through the gate'], self.objects)[0]
        self.assertEqual(mp.crossing_text(gate), 'leg 1-2 passes the gate ex_t_wall_gate_01 (ref 109); gate: opening not checked')
        self.assertEqual(self.hits('along the canal side'), [])                # a canal's side is walked on
        self.assertEqual(self.hits('down in the canal'), [(0, 'ex_t_canal_01', 'goes under the deck of')])
        self.assertEqual(self.hits('on the deck, its railing higher'), [])     # within DECK_DEPTH of its top
        no_door = [o for o in self.objects if o['kind'] != 'door']
        self.assertEqual(len(mp.crossings(self.fx['paths']['in by the door'], no_door)), 1)
        h = mp.crossings(self.fx['paths']['through the house'], self.objects)[0]
        self.assertEqual((h['at'], h['inside'], h['ref']), ([744, 1000], 512, 101))
        self.assertEqual(mp.crossing_text(h), 'leg 1-2 runs into ex_t_house_01 (ref 101)')


class Uses(unittest.TestCase):
    """ROUTE-SWITCH-PRESS-77: the map side writes a point's USE lines right before it and reads them back, as the
    engine's reader (its host twin tools/awpoint.py) reads them, and a page save keeps them."""

    def test_written_before_their_point_and_read_back(self):
        import awpoint
        text = written(next(p for p in PATHS if p['name'] == 'ghostgate'))
        self.assertIn('20769 38483 1183\nNOTE the south switch next\nUSE ref 296005\nUSE ref 437731\n20792 42003 1684\n',
                      text)
        self.assertIn('USE activator "a switch"\nUSE activator "ref"\nUSE activator ex_x\n20800 42100 1700\n'
                      'FIND door ref 210892\n', text)
        want = [[], [{'ref': 296005}, {'ref': 437731}], [{'record': 'a switch'}, {'record': 'ref'}, {'record': 'ex_x'}]]
        self.assertEqual(mp.parse_awpoint(text)['uses'], want)
        self.assertEqual([u[:3] for u in awpoint.read(text).uses],
                         [(2, 296005, ''), (2, 437731, ''), (3, 0, 'a switch'), (3, 0, 'ref'), (3, 0, 'ex_x')])
        save = mp.awpoint_path(text, name='ghostgate')
        self.assertEqual([p.get('uses', []) for p in save['points']], want)
        self.assertEqual(mp.parse_awpoint(mp.path_awpoint(save))['uses'], want)
        self.assertEqual(mp.parse_awpoint(written(PATHS[0]))['uses'], [[], [], []])

    def test_refused_as_the_engine_refuses_them(self):
        for text, why in (('AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\n', 'line 4: a USE after the last point'),
                          ('AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\nUSE ref 6\nFIND npc a\n',
                           'line 5: a USE after the last point'),
                          ('AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 5\nNOTE late\n4 5 6\n', 'line 5: a NOTE after a USE'),
                          ('AWPOINT 1\nEXTERIOR\n1 2 3\nUSE door 5\n4 5 6\n', 'line 4: USE ref N or USE activator'),
                          ('AWPOINT 1\nEXTERIOR\n1 2 3\nUSE ref 0\n4 5 6\n', 'line 4: USE ref N, a reference'),
                          ('AWPOINT 1\nEXTERIOR\n1 2 3\n' + 'USE ref 5\n' * 5 + '4 5 6\n',
                           'line 8: more than 4 USE lines before one point')):
            with self.assertRaises(ValueError) as got:
                mp.parse_awpoint(text)
            self.assertTrue(str(got.exception).startswith(why), (text, str(got.exception)))
        with self.assertRaises(ValueError):
            mp.awpoint_text([[1, 2, 3]], uses=[[{'ref': 1}] * 5])
        with self.assertRaises(ValueError):
            mp.clean_use({'ref': 1, 'record': 'a'})


class Core(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js unavailable')
    def test_the_page_and_map_paths_agree(self):
        fixture = {'written': [{'path': p, 'text': written(p), 'parsed': mp.parse_awpoint(written(p))} for p in PATHS],
                   'refused': [[t, prefix(t)] for t in REFUSED],
                   'finds': [[line, mp.parse_find(line[5:])] for line in FINDS],
                   'uses': [[line, mp.parse_use(line[4:])] for line in USES],
                   'rounding': [[v, mp._int(v)] for v in (2.5, -2.5, -2.6, 0.49, -0.5, 1234567.5, -9999998.4)],
                   'slugs': [[t, wi.slug(t), wi.ascii_text(t)] for t in TITLES]}
        fx = object_fixture()
        if fx is not None:
            import game_map as gm               # there with numpy, as the fixture is
            objects = mp.object_rows(fx['value'])
            fixture['objects'] = dict(fx, rows=objects, old=mp.object_rows({'format': mp.OBJECTS_FORMAT,
                                                                           'objects': [fx['old_row']]}),
                                      hits={k: mp.crossings(p, objects) for k, p in fx['paths'].items()},
                                      legend=gm.LEGEND, style=gm.OBJECT_STYLE)      # the still's colours
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'fixture.json'
            f.write_text(json.dumps(fixture), encoding='utf-8')
            out = subprocess.run([shutil.which('node'), str(ROOT / 'tests' / 'test_toolkit_map.js'), str(KIT), str(f)],
                                 capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn('map ok', out.stdout)


if __name__ == '__main__':
    unittest.main()
