# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Map page (amiwind-toolkit/map.html, map-core.js, the layer modules): the page and tools/map_paths.py
write and read the same .awpoint files (the JS half runs under node: tests/test_toolkit_map.js, fed what map_paths.py
writes and refuses), and the page has what it promises: the Layers box with its readout and the corner readout, the
draw tool that just draws (a click a point, a drag a line), Follow ground on by default, the FIND end, the saves into
the local folder, guarded storage, and no outside scripts."""
import json
import math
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
import awpoint  # noqa: E402
import map_paths as mp  # noqa: E402
import route_checks as rc  # noqa: E402
import waypoint_index as wi  # noqa: E402
from test_map_paths import PLACE_CLEAN  # noqa: E402

# titles whose file names the page shows (C.waypointFile) as the server saves them (waypoint_index.slug)
TITLES = ['Seyda Neen to Balmora', "Ald'ruhn to Ald\u2019ruhn", '\u00c9bonheart, the long way!', '', '!!!',
          'Seyda Neen to Caldera Mine and back', 'x' * 200, 'Tel\tVos \u2014 Vos', 'Caf\u00e9 \u65e5 end']

PATHS = [
    {'name': 'seyda-to-pelagiad', 'title': 'Seyda Neen to Pelagiad using regular roads', 'colour': '#4DA3FF',
     'comments': ['kind=manual map=ab12'], 'head': ['# drawn by: the maintainer'],
     'note': 'take the bridge,\nnot the river\tbed',
     'points': [{'g': [-10957, -72364, 282], 'notes': ['requires swimming or Water Walking to get across here'],
                 'node': 'door:113864', 'comment': 'swim or Water Walking here\n\n\tthe reeds hide a ledge'},
                {'g': [-14416, -18800, 379], 'notes': [], 'comment': ('ab ' * 90).strip(),
                 'deck': 'bridge ref 32 ex_t_bridge_01 z 412'},
                {'g': [-15920, -17296, 1129], 'comment': 'caf\u00e9 ' * 40 + 'end'}],
     'find': {'kind': 'npc', 'record': 'caius cosades'}},
    {'name': 'own-heights', 'followground': False, 'points': [{'g': [1, 2, 900], 'deck': 'dock ref 7 ex_t_pier_01'},
                                                              {'g': [-3, -4, -5]}],
     'find': {'kind': 'door', 'ref': 113864}},
    {'name': 'plain', 'points': [{'g': [0, 0, 0]}]},
    # ROUTE-SWITCH-PRESS-77: the switches used on the way, before their point (the Ghostgate's two, then a quoted id)
    {'name': 'ghostgate', 'title': 'From Ghostgate to Dagoth Ur',
     'points': [{'g': [20769, 38483, 1183], 'notes': ['the south switch next']},
                {'g': [20792, 42003, 1684], 'uses': [{'ref': 296005}, {'ref': 437731}]},
                {'g': [20800, 42100, 1700], 'uses': [{'record': 'a switch'}, {'record': 'ref'}, {'record': 'ex_x'}]}],
     'find': {'kind': 'door', 'ref': 210892}},
    # MAP-SAVE-PICKED-PLACES-77: the places picked for its fields, one '# FIELD place:' row each after the head and the
    # note (a room's row cut before it passes a line; an accent dropped; a title place the title no longer holds is
    # written as given and not read back)
    {'name': 'picked', 'title': 'Another Dagoth Ur north path', 'note': 'past Vemynal,\nthen up',
     'head': ['# drawn by: the maintainer'],
     'places': [{'field': 'to', 'name': 'V\u00e9mynal', 'kind': 'place', 'region': 'Red Mountain Region', 'cell': [2, 8],
                 'at': [20480.4, 69632.5, 13000], 'interior': False, 'through': None},
                {'field': 'title', 'name': 'Dagoth Ur', 'kind': 'place', 'region': 'Red Mountain Region', 'cell': [2, 8],
                 'at': [19000, 71000, None], 'interior': False, 'through': None},
                {'field': 'note', 'name': 'Vemynal', 'kind': 'place', 'region': '', 'cell': None, 'at': None},
                {'field': 'from', 'name': 'Ghostgate, Tower of Dusk', 'kind': 'tower', 'region': 'Molag Amur Region',
                 'cell': [2, 4], 'at': [20000, 32000, 1500], 'interior': True, 'through': 'Ghostgate'},
                {'field': 'title', 'name': 'Nowhere', 'kind': 'place'}],
     'points': [{'g': [13961, 77198, 14388]}, {'g': [9025, 86598, 10345]}]},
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
              'f\\flora_t_tree.nif': ([[-50, -50], [50, -50], [50, 50], [-50, 50]], 0.0, 500.0, None),
              # a Vivec-style bridge piece (kind building by its name's ex_, a deck by WALKWAY_NAME) and a dock
              # platform whose posts stand 132 above its planks (model z 8), as the game's own models measure
              'x\\ex_t_vivec_wb.nif': ([[-294, -320], [294, -320], [294, 320], [-294, 320]], 0.0, 320.0, None),
              'x\\ex_t_plat_end.nif': ([[-128, -133], [128, -133], [128, 133], [-128, 133]], -513.0, 140.0, None),
              # with their walking surface (game_map.py walk_samples, here made by hand): steps whose axis is not read,
              # a ramp along y 24 over the land with a parapet 200 higher along both sides, and a pier with planks at
              # 20 and a roof at 300 over its middle (a second level, as the game's colony piers have)
              'x\\ex_t_curved_steps.nif': ([[-256, -256], [256, -256], [256, 256], [-256, 256]], 0.0, 480.0, None,
                                           stair_surface(gm.np)),
              'x\\ex_t_pier.nif': ([[-400, -64], [400, -64], [400, 64], [-400, 64]], -300.0, 320.0, None,
                                   pier_surface(gm.np)),
              # a canton (a building walked on outside): a platform at 100 round a body whose roof is at 900, and a
              # walkway at 500 over the platform's north side
              'x\\ex_t_canton.nif': ([[-256, -256], [256, -256], [256, 256], [-256, 256]], -300.0, 900.0, None,
                                     canton_surface(gm.np)),
              # a Gnaar Mok shack (a static: no name of its own) and its doors, named as the game names them
              'x\\ex_t_shack.nif': ([[-200, -200], [200, -200], [200, 200], [-200, 200]], 0.0, 300.0, None),
              'd\\ex_t_shack_door.nif': ([[-40, -10], [40, -10], [40, 10], [-40, 10]], -100.0, 100.0, None),
              # a lava pool: a flat plane, its surface at the reference's height (150) over land rising under its
              # north half (the fixture's land: 150 at y 1044), which buries that part
              'x\\in_t_lava.nif': (square, 0.0, 0.0, None),
              # a gate's switch (24 units a side: smaller than any object the map keeps), the portcullis it moves,
              # and a plain lever as small with no script that acts on anything
              'x\\ex_t_gateswitch.nif': ([[-12, -12], [12, -12], [12, 12], [-12, 12]], 0.0, 120.0, None),
              'x\\ex_t_portcullis.nif': ([[-256, -16], [256, -16], [256, 16], [-256, 16]], 0.0, 400.0, None),
              'x\\t_lever.nif': ([[-12, -12], [12, -12], [12, 12], [-12, 12]], 0.0, 120.0, None),
              # the kinds and the collision (game_map.py KIND_RULES, collision_shape): a rock under meshes/f/, 600
              # tall, 400 of it under the land as placed (its collision points: the drawn ones), an ice sheet (the
              # kind ground), a bone pile whose model has no collision (an NC string), and a tent whose collision
              # (a root RootCollisionNode) is a 100-unit post in the middle of its 400-unit drawn shape
              'f\\terrain_rock_t_01.nif': (square_of(200), -400.0, 200.0, None, None,
                                           {'source': 'visual', 'reason': 'drawn triangles', 'outline': None,
                                            'zmin': -400.0, 'zmax': 200.0,
                                            'points': [[x, y, z] for x in (-200, 200) for y in (-200, 200)
                                                       for z in (-400, 200)]}),
              'f\\terrain_bm_icelayer_t.nif': (square_of(300), -3.0, 60.0, None),
              'f\\furn_bone_t.nif': (square_of(200), 0.0, 200.0, None, None,
                                     {'source': 'none', 'reason': 'root string NCO: no actor collision',
                                      'outline': None, 'zmin': None, 'zmax': None, 'points': None}),
              'x\\ex_t_tent.nif': (square_of(200), 0.0, 300.0, None, None,
                                   {'source': 'rcn', 'reason': 'root RootCollisionNode', 'outline': square_of(50),
                                    'zmin': 0.0, 'zmax': 300.0, 'points': None}),
              # rocks standing in the water (game_map.py sea_band), with their collision triangles: a stack, a
              # pyramid 400 wide at its foot tapering to a tip 400 over it, and a reef, a box 200 high
              'f\\terrain_rock_t_sea.nif': sea_rock(gm, [[-200, -200, -200], [200, -200, -200], [200, 200, -200],
                                                         [-200, 200, -200], [0, 0, 200]],
                                                    [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 2, 1), (0, 3, 2)]),
              'f\\terrain_rock_t_reef.nif': sea_rock(gm, [[x, y, z] for z in (-100, 100) for x, y in
                                                          ((-200, -200), (200, -200), (200, 200), (-200, 200))],
                                                     [(4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4),
                                                      (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]),
              # a box 128 by 256, from 200 under the land to 170 over it, across the line between two cells
              'f\\terrain_rock_t_xcell.nif': sea_rock(gm, [[x, y, z] for z in (-200, 170) for x, y in
                                                           ((-64, -128), (64, -128), (64, 128), (-64, 128))],
                                                      [(4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4),
                                                       (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])}
    pools = {'x\\in_t_lava.nif': [[-256.0, -256.0, 0.0], [256.0, -256.0, 0.0], [256.0, 256.0, 0.0], [-256.0, 256.0, 0.0]]}
    records = {'ex_t_house_01': ('STAT', 'x\\ex_t_house.nif'), 'ex_t_steps_01': ('STAT', 'x\\ex_t_steps.nif'),
               't_door_01': ('DOOR', 'd\\t_door.nif'), 'ex_t_bridge_01': ('STAT', 'x\\ex_t_bridge.nif'),
               'ex_t_bridge_02': ('STAT', 'x\\ex_t_plat.nif'), 'ex_t_wall_gate_01': ('STAT', 'x\\ex_t_wall_gate.nif'),
               'ex_t_canal_01': ('STAT', 'x\\ex_t_canal.nif'),
               'ex_t_arch_01': ('STAT', 'x\\ex_t_arch.nif'), 'ex_t_kerb_01': ('STAT', 'x\\ex_t_kerb.nif'),
               'flora_t_tree_01': ('STAT', 'f\\flora_t_tree.nif'), 'ex_vivec_b_wb_01': ('STAT', 'x\\ex_t_vivec_wb.nif'),
               'ex_common_plat_end': ('STAT', 'x\\ex_t_plat_end.nif'),
               'ex_t_curved_steps_01': ('STAT', 'x\\ex_t_curved_steps.nif'), 'ex_t_pier_01': ('STAT', 'x\\ex_t_pier.nif'),
               'ex_vivec_c_t_01': ('STAT', 'x\\ex_t_canton.nif'),
               'ex_de_shack_01': ('STAT', 'x\\ex_t_shack.nif'), 'ex_de_shack_door': ('DOOR', 'd\\ex_t_shack_door.nif'),
               'in_t_lava_01': ('ACTI', 'x\\in_t_lava.nif'), 'ex_t_gateswitch_01': ('ACTI', 'x\\ex_t_gateswitch.nif'),
               'ex_t_portcullis_01': ('ACTI', 'x\\ex_t_portcullis.nif'), 't_lever_01': ('ACTI', 'x\\t_lever.nif'),
               'terrain_rock_t_01': ('STAT', 'f\\terrain_rock_t_01.nif'),
               'terrain_bm_icelayer_t_01': ('STAT', 'f\\terrain_bm_icelayer_t.nif'),
               'furn_bone_t_01': ('STAT', 'f\\furn_bone_t.nif'), 'ex_t_tent_01': ('STAT', 'x\\ex_t_tent.nif'),
               'terrain_rock_t_sea': ('STAT', 'f\\terrain_rock_t_sea.nif'),
               'terrain_rock_t_reef': ('STAT', 'f\\terrain_rock_t_reef.nif'),
               'terrain_rock_t_xcell': ('STAT', 'f\\terrain_rock_t_xcell.nif')}
    names = {'ex_de_shack_door': 'Door', 'ex_t_gateswitch_01': 'Switch', 't_lever_01': 'Lever'}
    doors = {116: {'door_to': SHACK, 'door_dest': [1.0, 2.0, 3.0, 0.0, 0.0, 0.0]},          # on its south wall
             117: {'door_to': 'Gnaar Mok, Shack Cellar', 'door_dest': [4.0, 5.0, 6.0, 0.0, 0.0, 0.0]}}  # 32 off its north
    places = [(101, 'ex_t_house_01', 1000, 1000, 0, 0.0), (102, 'ex_t_steps_01', 3000, 1000, 0, 1.5707963267948966),
              (103, 't_door_01', 1000, 744, 50, 0.0), (104, 'ex_t_bridge_01', 5000, 1000, 0, 0.0),
              (105, 'ex_t_arch_01', 1000, 3000, 400, 0.0), (106, 'ex_t_kerb_01', 3000, 3000, 0, 0.0),
              (107, 'flora_t_tree_01', 5000, 3000, 0, 0.0), (108, 'ex_t_bridge_02', 5000, 5000, 300, 0.0),
              (109, 'ex_t_wall_gate_01', 7000, 1000, 0, 0.0), (110, 'ex_t_canal_01', 7000, 3000, 200, 0.0),
              (111, 'ex_vivec_b_wb_01', 9000, 1000, 512, 0.0), (112, 'ex_common_plat_end', 11000, 1000, 6, 0.0),
              (113, 'ex_t_curved_steps_01', 13000, 1000, 0, 0.0), (114, 'ex_t_pier_01', 15000, 1000, 0, 0.0),
              (115, 'ex_de_shack_01', 17000, 1000, 0, 0.0), (116, 'Ex_De_Shack_Door', 17000, 800, 50, 0.0),
              (117, 'Ex_De_Shack_Door', 17000, 1232, 50, 0.0), (118, 'ex_vivec_c_t_01', 19000, 1000, 0, 0.0),
              (119, 'in_t_lava_01', 21000, 1000, 150, 0.0), (120, 'ex_t_gateswitch_01', 23000, 800, 0, 0.0),
              (121, 'ex_t_portcullis_01', 23000, 1000, 0, 0.0), (122, 't_lever_01', 23300, 800, 0, 0.0),
              # the rock at 25000 400 (its top 200 over the land at 0), the same rock 300 deeper at 27000 400 (its
              # top 100 under the land: buried), the ice sheet, the bones and the tent
              (123, 'terrain_rock_t_01', 25000, 400, 0, 0.0), (124, 'terrain_rock_t_01', 27000, 400, -300, 0.0),
              (125, 'terrain_bm_icelayer_t_01', 29000, 400, 0, 0.0), (126, 'furn_bone_t_01', 31000, 400, 0, 0.0),
              (127, 'ex_t_tent_01', 33000, 400, 0, 0.0)]
    # a lake (the cell 5,0, its own water at 300 over the land at 0): the stack at 42000 400, its foot at 100 and its
    # tip at 500 (cut at the water line: 116.25 each way, its squares 41872 to 42128 by 272 to 528), and the reef at
    # 44000 400, its top at 250 (under a swimmer's
    # reach, 300 less 66.5 plus a step: left out)
    lake = [(128, 'terrain_rock_t_sea', 42000, 400, 300, 0.0), (129, 'terrain_rock_t_reef', 44000, 400, 150, 0.0)]
    # the box across the line between the cells 6,0 (the sea's level, 0, the land at 0: dry) and 7,0 (its own water at
    # 150 over the land: a lake): at 57332 400, x 57268 to 57396, the line at 57344; its reference in the dry cell
    across = [(130, 'terrain_rock_t_xcell', 57332, 400, 0, 0.0)]
    place = lambda n, i, x, y, z, r: dict({'number': n, 'id': i, 'position': [float(x), float(y), float(z)],   # noqa: E731
                                           'rotation_radians': [0.0, 0.0, r], 'scale': 1.0}, **doors.get(n, {}))
    world = {'cells': {(0, 0): {'refs': [place(*p) for p in places]},
                       (5, 0): {'refs': [place(*p) for p in lake], 'water': 300.0},
                       (6, 0): {'refs': [place(*p) for p in across]}, (7, 0): {'refs': [], 'water': 150.0}},
             'objects': {k: {'type': t, 'model': m, 'organic': False, 'name': names.get(k, '')}
                         for k, (t, m) in records.items()},
             'molten': {'in_t_lava_01': {'script': 't_lava', 'dps': 20.0, 'sound': ''}},
             'switches': {'ex_t_gateswitch_01': {'id': 'ex_t_gateswitch_01', 'name': 'Switch', 'script': 't_opengate',
                                                 'acts': [('moves', 'ex_t_portcullis_01')]}}}
    seabed = []
    objects, flora, counts = gm.object_layers(world, models, land, pools, seabed)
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
             'down in the canal': [[6600, 3000, 0], [7000, 3000, 0]],
             # the Vivec piece's top is 832 (512 + 320): on it, on its walkway 82 under its rails, or a point left on
             # the land under it (follow ground before the map knew the piece for a deck)
             'over the Vivec bridge piece': [[9000, 500, 380], [9000, 1000, 832], [9000, 1500, 380]],
             'on the Vivec piece\'s walkway': [[9000, 500, 380], [9000, 1000, 750], [9000, 1500, 380]],
             'the land under the Vivec piece': [[9000, 500, 380], [9000, 1000, 428], [9000, 1500, 380]],
             # the platform's top is 146 (6 + 140), its planks 14: a point on the planks, and one in the water under them
             'on the platform\'s planks': [[11000, 700, 0], [11000, 1000, 16], [11000, 1300, 0]],
             'in the water under the platform': [[11000, 700, 0], [11000, 1000, -150], [11000, 1300, 0]],
             # the steps (at 13000 1000, their ramp 744 to 1256 along y, the land rising under them: land)
             'up the curved steps': [[13000, 600, 0], [13000, 1400, 256]],
             'up the curved steps, the leg\'s own height left at 0': [[13000, 600, 0], [13000, 1400, 0]],
             'across the curved steps, over their parapet': [[12600, 1000, 128], [13400, 1000, 128]],
             'up the curved steps, then off by the side': [[13000, 600, 0], [13000, 1000, 152], [13400, 1000, 128]],
             # the pier (at 15000 1000): its planks under its roof, its roof, the water under it
             'on the pier\'s planks under its roof': [[15000, 700, 0], [15000, 1000, 22], [15000, 1300, 0]],
             'on the pier\'s roof': [[15000, 700, 0], [15000, 1000, 300], [15000, 1300, 0]],
             'in the water under the pier': [[15000, 700, -150], [15000, 1000, -150], [15000, 1300, -150]],
             # the canton (at 19000 1000: its platform 204 to 256 out from its middle, at 100)
             'onto the canton\'s platform from a bridge': [[18600, 1000, 100], [18770, 1000, 100]],
             'into the canton\'s body': [[18600, 1000, 100], [19000, 1000, 100]],
             'up the canton\'s platform side from the water': [[18600, 1000, -200], [18770, 1000, -200]],
             'along the canton\'s platform under its walkway': [[18900, 1230, 100], [19100, 1230, 100]],
             'along the canton\'s walkway': [[18900, 1230, 500], [19100, 1230, 500]],
             # the lava pool (at 21000 1000, 20744 to 21256 by 744 to 1256, its surface at 150; the land over it from
             # y about 1044): across its lava on the land under it, beside it, over its buried part, on a bridge
             'across the lava pool': [[20600, 900, 80], [21400, 900, 80]],
             'beside the lava pool': [[20600, 600, 0], [21400, 600, 0]],
             'over the lava pool\'s buried part': [[20600, 1200, 228], [21400, 1200, 228]],
             'over the lava pool on a bridge': [[20600, 900, 400], [21400, 900, 400]],
             'into the lava pool and out of it': [[20600, 800, 30], [21000, 800, 150], [21000, 600, 0]],
             # the gate's switch (at 23000 800) and the closed portcullis (at 23000 1000) it moves
             'past the gate switch': [[22800, 800, 0], [23200, 800, 0]],
             'through the closed portcullis': [[23000, 700, 0], [23000, 1300, 0]],
             # the kinds and the collision (the rock 24800 to 25200 by 200 to 600; the tent's post 32950 to 33050 by
             # 350 to 450 inside its drawn 32800 to 33200 by 200 to 600)
             'into the rock above the land': [[24600, 400, 0], [25400, 400, 0]],
             'over the buried rock': [[26600, 400, 0], [27400, 400, 0]],
             'over the ice sheet': [[28600, 400, 0], [29400, 400, 0]],
             'through the bones, no collision': [[30600, 400, 0], [31400, 400, 0]],
             'through the tent\'s side, outside its collision': [[32600, 280, 0], [33400, 280, 0]],
             'into the tent\'s post': [[32600, 400, 0], [33400, 400, 0]],
             # the lake's rocks, swum at its surface (300): the stack's squares 41872 to 42128 by 272 to 528 inside its
             # foot 41800 to 42200 by 200 to 600 on the land under the water
             'swum past the sea stack, over its foot': [[41600, 550, 300], [42400, 550, 300]],
             'swum into the sea stack': [[41600, 400, 300], [42400, 400, 300]],
             'swum over the reef': [[43600, 400, 300], [44400, 400, 300]],
             # the box across two cells, swum at the lake's surface (150) on its side of the line, both ways: its top
             # (170) is a step over the swimmer's feet there (150 less 66.5), not over the dry cell's water (0)
             'swum into the box across two cells': [[57380, 0, 150], [57380, 800, 150]],
             'swum into the box across two cells, back': [[57380, 800, 150], [57380, 0, 150]],
             'walked into the box on the dry side': [[57290, 0, 0], [57290, 800, 0]]}
    probes = [(113, 13000, 1000, 152), (113, 12752, 1000, 128), (113, 13000, 700, 0), (114, 15000, 1000, 22),
              (114, 15000, 1000, 200), (114, 15300, 1000, -150), (114, 15000, 2000, 0), (118, 19000, 1230, 480),
              (118, 19000, 1000, 100), (118, 18770, 1000, -200)]
    return {'value': value, 'flora': {'format': mp.OBJECTS_FORMAT, 'objects': flora}, 'paths': paths,
            'old_row': ['building', 'ex_old', 0, 0, 300, [0, 0, 100, 0, 100, 100, 0, 100]], 'counts': counts,
            'probes': probes, 'rock': rock_fixture(),
            'seabed': {'format': mp.OBJECTS_FORMAT, 'kinds': ['seabed'], 'objects': seabed}}


def square_of(half):
    """A square outline HALF units out from the middle each way."""
    return [[-half, -half], [half, -half], [half, half], [-half, half]]


def sea_rock(gm, points, faces):
    """A rock model's OUTLINES entry (game_map.py object_layers) whose collision is its drawn triangles, POINTS and
    FACES (a closed solid, each face counter-clockwise seen from outside), with its points and its triangles."""
    v = gm.np.array(points, dtype=gm.np.float64)
    zmin, zmax = float(v[:, 2].min()), float(v[:, 2].max())
    return (gm.hull(gm.np.round(v[:, :2]).astype(gm.np.int64).tolist()), zmin, zmax, None, None,
            {'source': 'visual', 'reason': 'drawn triangles', 'outline': None, 'zmin': zmin, 'zmax': zmax,
             'points': gm.collision_points(v), 'triangles': gm.collision_triangles(v, faces)})


def rock_fixture():
    """Lava rock ground as a made map holds it (its index's cells and textures, its squares.u16 numbers): two cells,
    the first with four lava rock squares (x 5120 to 6144, y 0 to 1024) of T_lava03 and one of T_lavarock, and the
    paths tried on it."""
    squares = [1] * 512
    for j in (0, 1):
        for i in (10, 11):
            squares[j * 16 + i] = 3
    squares[5 * 16 + 2] = 4                                                    # x 1024 to 1536, y 2560 to 3072
    return {'cells': [[0, 0], [1, 0]], 'squares': squares,
            'textures': [{'n': 1, 'id': 'T_grass', 'texture': 'tx_t_grass.tga', 'lava': False},
                         {'n': 3, 'id': 'T_lava03', 'texture': 'Tx_T_lava03.tga', 'lava': True},
                         {'n': 4, 'id': 'T_lavarock', 'texture': 'Tx_T_lavarock.tga', 'lava': True}],
            'paths': {'over the lava rock': [[4800, 500, 0], [6400, 500, 0], [6400, 2800, 0], [1200, 2800, 0]],
                      'beside the lava rock': [[4800, 1500, 0], [6400, 1500, 0]],
                      'in the next cell': [[8300, 500, 0], [9000, 500, 0]]}}


SHACK = "Gnaar Mok, Nadene Rotheran's Shack"


def land(x, y):
    """The land of the crossing fixture: flat at 0 south of y 744, rising 1 in 2 to 256 at y 1256 (under the curved
    steps), flat at 256 north of it."""
    return max(0.0, min(256.0, (y - 744) / 2.0))


def stair_surface(np):
    """The curved steps' walking surface in their model's units (game_map.py walk_samples' form, every 8 units): a ramp
    rising 1 in 2 along y, 24 over the fixture's land, and along both sides (x 236 to 252) the parapet's top 200 over
    it."""
    ramp = [(x, y, (y + 256) / 2 + 24) for x in range(-220, 221, 8) for y in range(-252, 253, 8)]
    sides = [(s * x, y, (y + 256) / 2 + 224) for s in (-1, 1) for x in (236, 244, 252) for y in range(-252, 253, 8)]
    return np.array(ramp + sides, dtype=np.float32)


def canton_surface(np):
    """The canton's walking surface: a platform at 100 from 204 to 256 out from its middle, its body's roof at 900
    inside that, and a walkway at 500 over the platform's north side (x -100 to 100)."""
    pts = []
    for x in range(-252, 253, 8):
        for y in range(-252, 253, 8):
            pts.append((x, y, 100.0 if max(abs(x), abs(y)) >= 204 else 900.0))
            if y >= 204 and abs(x) <= 100:
                pts.append((x, y, 500.0))
    return np.array(pts, dtype=np.float32)


def pier_surface(np):
    """The pier's walking surface: its planks at 20 over its whole length, and a roof at 300 over x -100 to 100."""
    planks = [(x, y, 20.0) for x in range(-396, 397, 8) for y in range(-60, 61, 8)]
    roof = [(x, y, 300.0) for x in range(-100, 101, 8) for y in range(-60, 61, 8)]
    return np.array(planks + roof, dtype=np.float32)


def written(path):
    pts = path['points']
    head = list(path.get('head', [])) + (mp.note_lines('note', path['note']) if path.get('note') else [])
    return mp.awpoint_text([p['g'] for p in pts], path.get('name'), path.get('colour'), path.get('comments', ()),
                           notes=[p.get('notes') for p in pts], title=path.get('title'), head=head,
                           nodes=[p.get('node') for p in pts], find=path.get('find'),
                           followground=path.get('followground', True),
                           point_comments=[p.get('comment') for p in pts], decks=[p.get('deck') for p in pts],
                           uses=[p.get('uses') for p in pts], places=path.get('places'))


SETTLE = [[15000, 1000, -150], [15300, 1000, -150], [15000, 1000, 290], [15000, 1000, -150], [5000, 5000, 0],
          [1000, 1000, 0]]


def marked(objects):
    """The follow-ground points SETTLE (at the water under the pier, on its roof, the land under a bridge, in a house)
    as map_paths.mark_decks marks them on the fixture's decks, for the page's twin (C.deckNear, deckAt, deckHeight,
    deckMark): {'points', 'want': [[its own Z, kept, the Z it is walked at, its deck mark or None], ...]}."""
    path = {'followground': True, 'points': [{'g': list(p), 'zsrc': 'land'} for p in SETTLE]}
    mp.mark_decks(path, objects)
    return {'points': SETTLE, 'want': [[p['g'][2], mp.walked_z(p['g'][2], p.get('deck')), p.get('deck')]
                                       for p in path['points']]}


# the index of a map whose walking surfaces are read (version 8), of maps made before (1, 2, no version) and of one
# without its placed objects (map_paths.surface_problem; the page's surfaceProblem)
SURFACE_INDEXES = [{'id': 'm8', 'tool_version': 8, 'layers': {'objects': 'objects.json'}},
                   {'id': 'm1', 'tool_version': 1, 'layers': {'objects': 'objects.json'}},
                   {'id': 'm2', 'tool_version': 2, 'layers': {'objects': 'objects.json'}},
                   {'id': 'mx', 'layers': {'objects': 'objects.json'}}, {'id': 'm9', 'tool_version': 9, 'layers': {}}]


def nearest_fixture():
    """A pier's planks at 20 under a walkway at 300, steps rising 24 to 144, and a bridge whose walking surface is not
    read: which one map_paths.deck_at picks at a place coming from a height (or none), with or without the steps, and
    which one unmeasured_at names (the page's deckAt and unmeasuredAt)."""
    rows = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [
        ['dock', 'ex_t_pier_02', 0, 0, 40, [0, 0, 256, 0, 256, 64, 0, 64], 5, -100, None, None,
         [0, 0, 32, 8, 2] + [20] * 16],
        ['bridge', 'ex_t_bridge_09', 0, 0, 330, [64, 0, 192, 0, 192, 64, 64, 64], 6, 250, None, None,
         [64, 0, 32, 4, 2] + [300] * 8],
        ['building', 'ex_t_steps_09', 0, 0, 200, [992, 0, 1120, 0, 1120, 64, 992, 64], 7, 0, None, None,
         [992, 0, 32, 4, 2] + [24, 64, 104, 144] * 2],
        ['bridge', 'ex_t_bridge_10', 0, 0, 330, [2000, 0, 2064, 0, 2064, 64, 2000, 64], 8, 250, None, None, None]]})
    picks = []
    for x, y, near, stairs in ((100, 30, 22, False), (100, 30, 290, False), (100, 30, None, False),
                               (20, 30, 300, False), (1080, 30, None, False), (1080, 30, 100, True),
                               (2030, 30, None, False), (2030, 30, 300, True)):
        o = mp.deck_at(x, y, rows, near, stairs)
        picks.append([x, y, near, stairs, o['id'] if o else None])
    unmeasured = [[x, y, stairs, (mp.unmeasured_at(x, y, rows, stairs) or {}).get('id')]
                  for x, y, stairs in ((2030, 30, False), (100, 30, False), (1080, 30, True), (5000, 30, False))]
    return {'rows': rows, 'picks': picks, 'unmeasured': unmeasured}


def prefix(text):
    try:
        mp.parse_awpoint(text)
    except ValueError as e:
        m = str(e)
        return m[:m.index(':') + 1] if m.startswith('line ') else m
    raise AssertionError('map_paths.py takes %r' % text)


def page():
    return (KIT / 'map.html').read_text(encoding='utf-8')


# ---- a made-up place index (the game's places are not in the repository): names spelt as a map's place index holds
# them, and what was typed in the save form's fields ----
PLACE_INDEX = {'format': mp.PLACE_INDEX_FORMAT, 'row': 'name, kind, region, cell x, cell y, x, y, z, interior, through',
               'places': [
                   ['Ahemmusa Camp', 'place', 'Grazelands Region', 11, 16, 94208, 135168, 410.5, False, None],
                   ['Ald Redaynia', 'place', 'Sheogorad', -4, 21, -28672, 176128, 50, False, None],
                   ['Ald-ruhn', 'place', 'West Gash Region', -2, 6, -12288, 53248, 1800, False, None],
                   ['Balmora', 'place', 'West Gash Region', -3, -2, -20480, -12288, 600, False, None],
                   ['Dagon Fel', 'place', 'Sheogorad', 7, 22, 61440, 184320, 120, False, None],
                   ['Erabenimsun Camp', 'place', 'Molag Amur Region', 13, -1, 110592, -4096, 1300, False, None],
                   ["Erabenimsun Camp, Ashkhan's Yurt", 'house', 'Molag Amur Region', 13, -1, 110300, -4200, 1310, True,
                    None],
                   ['Molag Amur Region', 'region', 'Molag Amur Region', 12, 0, 102400, 4096, None, False, None],
                   ['Molag Mar', 'place', 'Molag Amur Region', 13, -8, 110592, -61440, 400, False, None],
                   ["Molag Mar, St. Veloth's Hostel", 'house', 'Molag Amur Region', 13, -8, 107000, -61800, 560, True,
                    None],
                   ['Molag Mar, Temple', 'temple', 'Molag Amur Region', 13, -8, 106000, -61900, 560, True, None],
                   ['Rotheran', 'place', 'Sheogorad', 6, 18, 53248, 151552, 300, False, None],
                   ['Tel Vos', 'place', 'Grazelands Region', 10, 14, 86016, 118784, 900, False, None],
                   ['Tel Vos, Central Tower', 'tower', 'Grazelands Region', 10, 14, 86100, 118900, 1400, True, None],
                   ["Uvirith's Grave", 'tomb', 'Molag Amur Region', 9, -1, 77000, -3000, 700, True, None],
                   ['Uvirith Tomb Cellar', 'tomb', '', None, None, None, None, None, True, None],
                   ["Uvirith's Grave, Lower Level", 'tomb', 'Molag Amur Region', 9, -1, 77000, -3000, 700, True,
                    "Uvirith's Grave"]]}
PLACE_TYPED = ['Tel_Vos', 'tel vos', 'Molag Maar', 'Erabenimsum', 'Erabenimsum Camp', "Uvirith's grave", "uviriths grave",
               'BBalmora', 'Ald ruhn', 'Aldruhn', 'Rotheran', 'Dagon Fel', 'Ald Redaynia', 'Molag', 'grave', 'Hostel',
               'Xyzzy Fort', 'M', '', 'Dagon fell', 'Ahemusa Camp']
PLACE_TITLES = ['Tel_Vos_to_Ahemmusa_Camp', "Ald Redaynia to Uvirith's grave", 'Molag Maar to Suran', 'Erabenimsum Camp',
                'Seyda Neen to Pelagiad using regular roads', 'Tel Vos to Erabenimsum', 'BBalmora  to  Ald-ruhn',
                'Molag Mar, Temple to Dagon Fel', 'To Rotheran', 'Around Molag Mar', '']
PLACE_LINES = [('Tel_Vos_to_Ahemmusa_Camp', '', ''), ('Erabenimsum Camp', 'Molag Maar', 'Xyzzy'),
               ('', 'molag mar', 'Dagon Fel'), ('Seyda Neen to Balmora', 'Seyda Neen', 'Balmora'),
               ('', 'Road (local)', 'Dagon Fel'), ('', 'a nearby road', 'Xyzzy'), ('', 'local path', 'Molag Maar')]
PLACE_MARKERS = {'format': 'aw-game-map-places-1', 'regions': [{'name': 'Molag Amur Region', 'id': 'molag amur region',
                                                                'x': 102400, 'y': 4096, 'cells': 40}],
                 'places': [{'name': 'Molag Mar', 'x': 110592, 'y': -61440, 'cells': [[13, -8]],
                             'names': ['Molag Mar']},
                            {'name': 'Vivec', 'x': 30000, 'y': -80000, 'cells': [[3, -10], [3, -11]],
                             'names': ['Vivec, Arena', 'Vivec, Foreign Quarter']}],
                 'doors': [{'name': 'Molag Mar, Temple', 'x': 106000.5, 'y': -61900.2, 'z': 560.1, 'cell': [13, -8],
                            'id': 'ex_door', 'reference': 1, 'interior': True},
                           {'name': 'molag mar, temple', 'x': 1, 'y': 2, 'z': 3, 'cell': [0, 0], 'id': 'ex_door',
                            'reference': 2, 'interior': True}]}


# a second made-up index with regions as a made map names them (an island's regions "Solstheim, ..."), and its place
# markers' switches: two named landmarks, and names several activators carry
PLACE_INDEX_2 = {'format': mp.PLACE_INDEX_FORMAT, 'places': [
    ['Ashlands Region', 'region', 'Ashlands Region', 1, 10, 10670, 84145, 1100, False, None],
    ['Bitter Coast Region', 'region', 'Bitter Coast Region', -7, -5, -51817, -39233, -275.3, False, None],
    ['Rotheran', 'place', 'Sheogorad', 6, 18, 53248, 151552, 300, False, None],
    ['Rotheran, Arena', 'interior', 'Sheogorad', 6, 18, 53300, 151600, 310, True, None],
    ['Solstheim', 'place', '', -24, 24, -188731, 202594, 4056.6, False, None],
    ['Solstheim, Brodir Grove Region', 'region', 'Solstheim, Brodir Grove Region', -22, 18, -176000, 150000, 300, False,
     None],
    ['Solstheim, Hirstaang Forest', 'region', 'Solstheim, Hirstaang Forest', -21, 22, -170000, 182000, 500, False, None],
    ['Thirsk', 'place', 'Solstheim, Hirstaang Forest', -20, 21, -160000, 175000, 600, False, None],
    ['Tin-Ahhe', 'cave', 'Ashlands Region', 6, 12, 51000, 105000, 5500, True, None],
    ['West Gash Region', 'region', 'West Gash Region', -5, 4, -37000, 36000, 900, False, None]]}
PLACE_LANDMARKS = {'format': 'aw-game-map-places-1', 'regions': [], 'places': [], 'doors': [], 'switches': [
    {'name': 'Switch', 'x': 1.0, 'y': 2.0, 'z': 3.0, 'cell': [0, 0], 'id': 'a', 'reference': 1, 'script': 's', 'acts': []},
    {'name': 'Wind Stone', 'x': -176000.5, 'y': 208000.25, 'z': 1500.0, 'cell': [-22, 25], 'id': 'act_bm_stone_wind_01',
     'reference': 8399119, 'script': 'stoneWindScript', 'acts': []},
    {'name': 'Dwarven Crank', 'x': 5.0, 'y': 6.0, 'z': None, 'cell': [0, 0], 'id': 'b', 'reference': 2, 'script': 's',
     'acts': []},
    {'name': 'switch', 'x': 7.0, 'y': 8.0, 'z': 9.0, 'cell': [0, 0], 'id': 'c', 'reference': 3, 'script': 's', 'acts': []},
    {'name': 'Beast Stone', 'x': -200000.0, 'y': 170000.0, 'z': None, 'cell': [-25, 20], 'id': 'act_bm_stone_beast_01',
     'reference': 4, 'script': 's', 'acts': []},
    {'name': 'Dwarven Crank', 'x': 9.0, 'y': 9.0, 'z': 9.0, 'cell': [0, 0], 'id': 'b', 'reference': 5, 'script': 's',
     'acts': []},
    {'name': '', 'x': 0.0, 'y': 0.0, 'z': 0.0, 'cell': [0, 0], 'id': 'd', 'reference': 6, 'script': 's', 'acts': []}]}
PLACE_TYPED_2 = ['Wind Stone (Solstheim)', 'Wind Stone, Solstheim', 'Windstone', 'Windstone, Solstheim',
                 'Wind Stoen (Solstheim)', 'Wind Stone, Solsteim', 'Wind Stone, Xyzzy', 'Vvardenfall', 'West Gash',
                 'Brodir Grove', 'Road (nearby)', 'Solstheim ()', ', Solstheim']
PLACE_TITLES_2 = ['Another route to Tin-Ahhe, from North', 'North Vvardenfall Coast Pathway', 'Windstone to Thirsk',
                  'Vvardenfall to Thirsk', 'West Gash to Ashlands via Bitter Coast', 'Rothran to Thirsk', 'Another']
# an example's two ends (map_paths.example_name and map-core.js exampleName name it alike): a loop out from a place
# and back to it is around-PLACE, cut with the same four hex digits when long (MAP-SAME-START-END-REFUSED-77)
EXAMPLE_ENDS = [('Seyda Neen', 'Pelagiad'), ('Ghostgate', 'Ghostgate'), ('Ghostgate', 'ghostgate (back)'),
                ("Ald'ruhn", 'Ald-ruhn'), ('Ghostgate', 'Ghostgate, Tower of Dawn'),
                ('Solstheim, Bloodskal Barrow, the long way', 'Solstheim, Bloodskal Barrow, the long way'),
                ('Yakaridan Camp, Kitbaels Yurt', 'yakaridan camp kitbaels yurt'),
                ('A very long place name for a start', 'and another long one'), ('Road (local)', 'Road (local)')]
# a saved route round the east side of Balmora whose first point lies on Red Mountain, cell 2,8, 90,579 units off its
# second (MAP-DRAW-STRAY-FIRST-POINT-77): the map drew one straight leg from Balmora up the mountain; its checked
# version leaves that point out
BALMORA_STRAY = [
    (20404, 67723, 12064), (-17404, -14588, 168), (-17233, -15493, 168), (-17288, -15664, 168), (-17606, -15743, 168),
    (-17838, -15780, 168), (-17942, -15835, 168), (-18247, -15945, 168), (-18400, -15878, 168), (-18473, -15902, 182),
    (-18528, -15389, 182), (-18522, -14961, 168), (-18547, -14662, 168), (-18596, -14201, 182), (-18565, -12871, 182),
    (-18241, -12456, 177), (-17606, -12224, 168), (-17276, -12350, 160), (-17111, -12716, 168), (-17031, -12906, 168),
    (-16811, -13028, 168), (-16164, -13016, 333), (-15803, -13022, 406), (-15522, -13498, 400), (-15528, -14066, 400),
    (-15626, -15294, 409), (-15699, -15569, 413), (-15767, -15856, 400), (-15809, -15972, 399), (-15822, -16095, 460)]
# stray ends (map_paths.stray_ends): the route above, its checked version, it walked backwards (the last point
# stray), both ends stray, two points (no leg to compare); the lines: an end leg of exactly ten times the longest
# other (not more: none) and one unit longer (a stray), an end leg one unit under four cells (none) and of exactly
# four cells (a stray)
STRAY_CASES = [[list(p) for p in BALMORA_STRAY], [list(p) for p in BALMORA_STRAY[1:]],
               [list(p) for p in reversed(BALMORA_STRAY)],
               [[0, 0, 0], [40000, 0, 0], [40100, 0, 0], [40200, 0, 0], [80000, 30000, 0]],
               [[20404, 67723, 0], [-17404, -14588, 0]],
               [[0, 0, 0], [32770, 0, 0], [36047, 0, 0], [39324, 0, 0]],
               [[0, 0, 0], [32771, 0, 0], [36048, 0, 0], [39325, 0, 0]],
               [[0, 0, 0], [32767, 0, 0], [32867, 0, 0], [32967, 0, 0]],
               [[0, 0, 0], [32768, 0, 0], [32868, 0, 0], [32968, 0, 0]]]
STRAY_WANT = [[1], [], [30], [1, 5], [], [], [1], [], [1]]     # the stray points of each case
# a third made-up index for his r231 "Another Dagoth Ur north path" (MAP-PLACE-CHECK-FLAGS-LANDMARKS-77): Rotheran
# and its rooms as the save named them, two places of one name (Vemynal), the region they lie in
PLACE_INDEX_3 = {'format': mp.PLACE_INDEX_FORMAT, 'places': [
    ['Dagoth Ur', 'place', 'Red Mountain Region', 2, 8, 19000, 71000, 13000, False, None],
    ['Red Mountain Region', 'region', 'Red Mountain Region', 2, 7, 18000, 60000, None, False, None],
    ['Rotheran', 'place', 'Sheogorad', 6, 18, 53248, 151552, 300, False, None],
    ['Rotheran, Arena', 'interior', 'Sheogorad', 6, 18, 53300, 151600, 310, True, None],
    ['Rotheran, Communal Hut', 'interior', 'Sheogorad', 6, 18, 53400, 151700, 310, True, None],
    ['Vemynal', 'place', 'Red Mountain Region', 2, 8, 20480, 69632, 13000, False, None],
    ['Vemynal', 'place', 'Red Mountain Region', 2, 9, 20600, 74000, 12000, False, None]]}
# (title, from, to, the places picked) the twins read alike: his r231, notes of his own, misspellings, picks
PLACE_LINES_3 = [('Another Dagoth Ur north path', '', 'Vemynal (towards)', None),
                 ('', 'Dagoth Ur (the long way)', 'Vemynal (towrds, then up)', None),
                 ('', 'Vemynl (towards)', 'vemynal (towards)', None), ('Another Dagoth Urr north path', '', '', None),
                 ('', 'Xyzzy (towards)', 'Vemynal (Red Mountain)', None),
                 ('To Vemynel', 'Dagoth Urr', 'Vemynel', None),
                 ('To Vemynel', 'Dagoth Urr', 'Vemynel', [{'field': 'to', 'name': 'Vemynel', 'kind': 'place'},
                                                          {'field': 'title', 'name': 'Vemynel'}]),
                 ('To Vemynel', '', 'Vemynelo', [{'field': 'to', 'name': 'Vemynel'}]),
                 ('', 'Dagoth Ur', 'Vemynal (towards)', [{'field': 'from', 'name': 'Dagoth Ur', 'cell': [2, 8]},
                                                         {'field': 'to', 'name': 'Vemynal', 'cell': [2, 9],
                                                          'at': [20600, 74000, 12000]}])]


def place_fixture():
    """The place index, the lookups map_paths gives on it (the page's twin must give the same)."""
    rows = mp.place_index_rows(PLACE_INDEX)
    index = mp.PlaceIndex(rows)
    rows2 = mp.place_index_rows(PLACE_INDEX_2)
    index2 = mp.PlaceIndex(mp.with_place_extras(rows2, PLACE_LANDMARKS))
    extras = {'value': PLACE_INDEX_2, 'places': PLACE_LANDMARKS, 'extras': mp.place_extras(rows2, PLACE_LANDMARKS),
              'bare': mp.place_extras(rows2, None), 'markers': mp.place_extras(mp.places_from_markers(PLACE_MARKERS),
                                                                                PLACE_MARKERS),
              'checks': [[t, index2.check(t)] for t in PLACE_TYPED_2],
              'titles': [[t, index2.title(t)] for t in PLACE_TITLES_2],
              'lines': [[[t, '', ''], index2.lines(t)] for t in PLACE_TITLES_2] +
                       [[['', t, t], index2.lines('', t, t)] for t in PLACE_TYPED_2]}
    index3 = mp.PlaceIndex(mp.place_index_rows(PLACE_INDEX_3))
    extras['r231'] = {'value': PLACE_INDEX_3,
                      'checks': [[t, index3.check(t)] for row in PLACE_LINES_3 for t in row[1:3] if t],
                      'lines': [[list(row), index3.lines(*row)] for row in PLACE_LINES_3]}
    return {'value': PLACE_INDEX, 'rows': rows, 'markers': PLACE_MARKERS, 'from_markers': mp.places_from_markers(PLACE_MARKERS),
            'extras': extras,
            'keys': [[t, mp.place_key(t)] for t in PLACE_TYPED + PLACE_TITLES],
            'distances': [[a, b, m, mp.edit_distance(a, b, m)] for a, b, m in (
                ('molagmaar', 'molagmar', 2), ('abcd', 'abdc', 1), ('abc', 'xyz', 2), ('', 'ab', 2), ('kitten', 'sitting', 3),
                ('erabenimsum', 'erabenimsuncamp', 2))],
            'matches': [[t, index.matches(t)] for t in PLACE_TYPED],
            'checks': [[t, index.check(t)] for t in PLACE_TYPED],
            'titles': [[t, index.title(t)] for t in PLACE_TITLES],
            'lines': [[list(t), index.lines(*t)] for t in PLACE_LINES]}


WALK_STOP = ('map vf0930, Exterior, cell 0,-6 (Ascadian Isles Region), local 1524 1822 3, global 2001 -45959 13, facing '
             'W 255 P:0')
WALK_RECORDS = {        # walk records as tools/route_walks.py walked writes them (made up, in the walks' own words)
    'failed': {'id': 'r005', 'result': 'failed', 'build': 'v0.0.77-dev2 67e0a78', 'run': 'r005',
               'utc': '2026-12-26 12:23 UTC', 'file': 'seyda_neen_to_moonmo_2.awpoint', 'bytes': 4744,
               'fnv1a': '69334b58', 'point': 64, 'place': WALK_STOP,
               'why': 'failed: blocked: point -2275 -56401 850 (waypoint 64 of 138) no way to point -2275 -56401 850 '
                      '(waypoint 64 of 138) within the local route\'s lattices'},
    'passed': {'id': 'r059', 'result': 'passed', 'build': 'v0.0.77-dev2 67e0a78', 'run': 'r059',
               'utc': '2026-12-26 13:40 UTC', 'file': 'to_fort_frostmoth.awpoint', 'bytes': 2000, 'fnv1a': '0a1b2c3d',
               'point': None, 'why': '-',
               'place': 'map sol0001, Exterior, cell -22,17 (Solstheim), local 1 2 952, global -174316 142534 952, '
                        'facing N 000 P:0'},
    'intervened': {'id': 'r061', 'result': 'intervened', 'build': 'v0.0.77-dev2 67e0a78', 'run': 'r061',
                   'utc': '2026-12-26 13:45 UTC', 'file': 'khuul.awpoint', 'bytes': 900, 'fnv1a': '01020304',
                   'point': None, 'why': 'the session step "dbg tp 1 2 3" ran during the walk (teleport)',
                   'place': 'map vf0700, Exterior, cell -8,16 (Sheogorad), local 1 2 3, global -65326 136443 1406, '
                            'facing E 090 P:0'},
    # walked with the declared debug help (ROUTE-WALK-DEBUG-ASSIST-77): the path verified, never the play
    'assisted': {'id': 'r010', 'result': 'passed', 'build': 'v0.0.77-dev3 10dfa34', 'run': 'r010',
                 'utc': '2026-12-27 01:00 UTC', 'file': 'from_balmora_to_ghostg.awpoint', 'bytes': 3000,
                 'fnv1a': '0f0e0d0c', 'point': None,
                 'why': rc.HELP_ITEM % 'god mode, every attribute and skill 100, fightallhostiles on, smite on',
                 'place': 'map vf1030, Exterior, cell 2,4 (Ashlands Region), local 1 2 3, global 17385 32770 2000, '
                          'facing N 000 P:0'}}


def walk_fixture():
    """Each walk as /map-paths/list.json carries it (route_checks.walk_mark), for the page's marks."""
    return {k: rc.walk_mark(w, (w['bytes'], w['fnv1a']),
                            {'failed': 138, 'passed': 80, 'intervened': 61, 'assisted': 120}[k])
            for k, w in WALK_RECORDS.items()}


def live_fixture():
    """Position files as the serial writer writes them, for the page's Live walk (SERIAL-LOG-STREAM-77): each row made
    by tools/aw_serial_run.py's own state() and sample() from a guest's state reply, health as the guest sends it
    ("CURRENT MAXIMUM", each to one decimal or ?, engine/aga/src/aw_serial_amiga.h link_state; NONE: no health line),
    at the time_ms given. None where the writer cannot be imported (its tty modules are Linux only)."""
    try:
        import aw_serial_run as run
    except ImportError:
        return None
    import io
    from unittest import mock

    class Guest:
        def __init__(self, text):
            self.text = text

        def request(self, op):
            assert op == b'S', op
            return self.text.encode('latin1')

    def row(ticks, time_ms, x, health):
        lines = ['ticks %d' % ticks, 'screen game', 'scene ext', 'eye 1.0 2.0 3.0'] + \
            (['health ' + health] if health is not None else []) + \
            ['batch ', 'free_bytes 900000 200000', 'global %d 0 0' % x, 'heading 90', 'end']
        out = io.BytesIO()
        with mock.patch.object(run.time, 'time_ns', return_value=time_ms * 1000000):
            run.sample(out, {'session': 'a', 'build': 'X'}, run.state(Guest('\n'.join(lines) + '\n')))
        return out.getvalue().decode('ascii')
    return {name: ''.join(row(*r) for r in rows) for name, rows in {
        'mixed': [(100, 9999, 10, '90.0 100.0'), (101, 15001, 11, '3.0 100.0')],
        'zero': [(102, 10000, 12, '0.0 100.0')],
        'unknown_maximum': [(103, 10000, 13, '90.0 ?')],
        'unknown': [(104, 10000, 14, '? ?')],
        'none': [(105, 10000, 15, None)],
        'ahead': [(101, 15001, 11, '3.0 100.0')]}.items()}


class Walks(unittest.TestCase):
    """A saved route's newest walk on the Map: a failed one red dashes over its own colour and a red X where it
    stopped, a passed one a green check, a route not walked drawn as before (map-core.js walkMark and drawWalk; the JS
    side in tests/test_toolkit_map.js)."""

    def test_the_marks_served(self):
        got = walk_fixture()
        self.assertEqual((got['failed']['point'], got['failed']['of'], got['failed']['global']),
                         (64, 138, [2001, -45959, 13]))
        self.assertEqual((got['passed']['of'], got['passed']['global'], got['passed']['why']),
                         (80, [-174316, 142534, 952], None))
        self.assertEqual((got['intervened']['result'], got['intervened']['changed']), ('intervened', False))
        self.assertEqual((got['assisted']['result'], got['assisted']['help'], got['assisted']['why']),
                         ('passed', 'god mode, every attribute and skill 100, fightallhostiles on, smite on', None))
        self.assertEqual((got['passed']['help'], got['failed']['help']), (None, None))
        self.assertEqual(rc.walk_mark(None), None)

    def test_the_page(self):
        html = page()
        for needle in ("own('walks', 'Walk results', true, 91,", 'C.drawWalk(ctx, walked.mark, pts.map(q => q.g)',
                       "{line: true}", "{end: true}",
                       'const show = p ? () => { sel = paths.indexOf(p); selPt = -1; changed(); } : () => openSaved(s.file);',
                       # a failed walk's X: a click asks what needs to be done there, and the route opens
                       'click: failed ? () => { show(); walkComment(s, mark); } : show',
                       "commenting = {kind: 'path', about, global_xyz: g.map(v => Math.round(v))};",
                       'servedTag(p) + (p.id', 'id="walkshow"',
                       'a saved route whose newest walk in the game failed: red dashes over its own colour'):
            self.assertIn(needle, html)
        # his colour is kept: the page draws over it and never writes the path's colour
        script = '\n'.join(re.findall(r'<script>(.*?)</script>', html, re.S))
        walk_code = script[script.index('function servedWalk'):script.index('function servedTag')]
        self.assertNotIn('.colour =', walk_code)


class Places(unittest.TestCase):
    """The place index of the save form (map_paths.PlaceIndex): the game's own spelling offered for what was typed in
    the title, from, to and a note; names that are no place said, never refused."""

    @classmethod
    def setUpClass(cls):
        cls.index = mp.PlaceIndex(mp.place_index_rows(PLACE_INDEX))

    def test_rows(self):
        rows = {r['name']: r for r in self.index.rows}
        self.assertEqual(rows["Uvirith's Grave"], {'name': "Uvirith's Grave", 'kind': 'tomb', 'region': 'Molag Amur Region',
                                                   'cell': [9, -1], 'at': [77000.0, -3000.0, 700.0], 'interior': True,
                                                   'through': None})
        self.assertEqual((rows['Uvirith Tomb Cellar']['cell'], rows['Uvirith Tomb Cellar']['at']), (None, None))
        self.assertEqual(rows["Uvirith's Grave, Lower Level"]['through'], "Uvirith's Grave")
        self.assertIsNone(rows['Molag Amur Region']['at'][2])
        with self.assertRaises(ValueError):
            mp.place_index_rows({'format': 'other'})
        marked = {r['name']: r for r in mp.places_from_markers(PLACE_MARKERS)}
        self.assertEqual(sorted(marked), ['Molag Amur Region', 'Molag Mar', 'Molag Mar, Temple', 'Vivec', 'Vivec, Arena',
                                          'Vivec, Foreign Quarter'])         # each name once, its first spelling
        self.assertEqual((marked['Molag Mar, Temple']['kind'], marked['Molag Mar, Temple']['at']),
                         ('interior', [106000.5, -61900.2, 560.1]))
        self.assertEqual(mp.places_from_markers(None), [])

    def test_his_cases(self):
        c = self.index.check
        self.assertEqual(c('Molag Maar')['place'], 'Molag Mar')                 # a letter too many
        self.assertEqual((c('Molag Maar')['how'], c('Erabenimsum')['how']), ('near', 'near'))
        self.assertEqual(c('Erabenimsum')['place'], 'Erabenimsun Camp')         # the beginning of the name, misspelt
        self.assertEqual(c('Erabenimsum Camp')['place'], 'Erabenimsun Camp')
        self.assertEqual(c("Uvirith's grave"), {'typed': "Uvirith's grave", 'how': 'spelling', 'place': "Uvirith's Grave",
                                                'nearest': []})
        self.assertEqual(c('Tel_Vos')['place'], 'Tel Vos')
        self.assertEqual(c('BBalmora')['place'], 'Balmora')                     # a doubled capital
        for name in ('Rotheran', 'Dagon Fel', 'Ald Redaynia'):                  # his newest routes' ends
            self.assertEqual(c(name), {'typed': name, 'how': 'same', 'place': name, 'nearest': []})
        self.assertEqual((c('Aldruhn')['how'], c('Aldruhn')['place']), ('spelling', 'Ald-ruhn'))
        self.assertEqual(c('Xyzzy Fort')['how'], 'none')
        self.assertEqual(c('')['how'], 'empty')
        t = self.index.title('Tel_Vos_to_Ahemmusa_Camp')
        self.assertEqual((t['text'], t['suggested']), ('Tel Vos to Ahemmusa Camp', 'Tel Vos to Ahemmusa Camp'))
        self.assertEqual([p['how'] for p in t['parts']], ['same', 'same'])
        t = self.index.title("Ald Redaynia to Uvirith's grave")
        self.assertEqual(t['suggested'], "Ald Redaynia to Uvirith's Grave")
        self.assertEqual([(p['typed'], p['how'], p['place']) for p in t['parts']],
                         [('Ald Redaynia', 'same', 'Ald Redaynia'), ("Uvirith's grave", 'spelling', "Uvirith's Grave")])
        t = self.index.title('Molag Maar to Suran')                  # Suran is not in this made-up index
        self.assertEqual([(p['typed'], p['how'], p['place']) for p in t['parts']], [('Molag Maar', 'near', 'Molag Mar')])
        self.assertEqual(self.index.title('Erabenimsum Camp')['suggested'], 'Erabenimsun Camp')
        self.assertEqual(self.index.title('Tel Vos to Erabenimsum')['suggested'], 'Tel Vos to Erabenimsun Camp')
        # words that are not places stay as they are: no near spelling is read into them
        t = self.index.title('Seyda Neen to Pelagiad using regular roads')
        self.assertEqual((t['parts'], t['suggested']), ([], 'Seyda Neen to Pelagiad using regular roads'))
        self.assertEqual(self.index.title('Molag Mar, Temple to Dagon Fel')['parts'][0]['place'], 'Molag Mar, Temple')

    def test_as_you_type(self):
        m = self.index.matches
        self.assertEqual([g['name'] for g in m('Molag')], ['Molag Mar', 'Molag Amur Region', 'Molag Mar, Temple',
                                                           "Molag Mar, St. Veloth's Hostel"])
        self.assertEqual([g['how'] for g in m('Molag')], ['starts'] * 4)
        self.assertEqual([g['name'] for g in m('grave')], ["Uvirith's Grave", "Uvirith's Grave, Lower Level"])
        self.assertEqual(m('Hostel')[0]['how'], 'word')
        self.assertEqual(m('M'), [])                                  # under two letters: nothing yet
        self.assertEqual(m('Erabenimsum')[0]['how'], 'near start')

    def test_what_a_save_says(self):
        lines = self.index.lines
        self.assertEqual(lines('Tel_Vos_to_Ahemmusa_Camp'), ['title: "Tel_Vos_to_Ahemmusa_Camp" is "Tel Vos to Ahemmusa '
                                                             'Camp" with blanks'])
        self.assertEqual(lines('Erabenimsum Camp', 'Molag Maar', 'Xyzzy'), [
            'title: "Erabenimsum Camp" names no place; the nearest: Erabenimsun Camp, Erabenimsun Camp, Ashkhan\'s Yurt',
            'from: "Molag Maar" names no place; the nearest: Molag Mar, Molag Mar, Temple, Molag Mar, St. Veloth\'s Hostel, '
            'Molag Amur Region',
            'to: "Xyzzy" names no place'])
        self.assertEqual(lines('', 'molag mar', 'Dagon Fel'), ['from: "molag mar" is "Molag Mar" in the game'])
        self.assertEqual(lines('Seyda Neen to Balmora', 'Seyda Neen', 'Balmora'), ['from: "Seyda Neen" names no place'])
        # a stretch of road is not a place to look up: nothing said about it (his "Road (local)" to a yurt)
        for road in ('Road (local)', 'Road (nearby)', 'a nearby road', 'local path', 'Road or path'):
            self.assertEqual(lines('', road, 'Dagon Fel'), [], road)
        self.assertEqual(lines('', 'Xyzzy', 'Dagon Fel'), ['from: "Xyzzy" names no place'])     # a non-road still is

    def test_the_form(self):
        html = page()
        for needle in ('id="pfrom"', 'id="pto"', 'id="pnames"', 'C.placeIndex(C.withPlaceExtras(named ? '
                       'C.placeIndexRows(named) : C.placesFromMarkers(places), places))', 'placeIdx.tail(v, caret)',
                       "placeIdx.matches(v, 8)",
                       "['ptitle', false], ['pfrom', true], ['pto', true], ['notes', false], ['pnote', false]",
                       'title="Put the game\\\'s spelling in">use it</button>', 'p.from || worked.from',
                       'place names to look at (in its head'):
            self.assertIn(needle, html)
        # nothing is put in by itself: a field changes only on a pick (a click, or Enter on the list) or a "use it"
        self.assertIn("d.onmousedown = e => { e.preventDefault(); sugPick(Number(d.dataset.k)); };", html)
        self.assertIn("else if (e.key === 'Enter') { e.preventDefault(); sugPick(sug.at); }", html)
        self.assertEqual(html.count('sugPick('), 3)


class PlaceExtras(unittest.TestCase):
    """The names a save's place check knows beside the place index (map_paths.place_extras,
    MAP-PLACE-CHECK-FLAGS-LANDMARKS-77): each region's own name, the islands, and the named landmarks of the place
    markers; and the two readings that flagged real names: a field's name qualified after a comma or in brackets, and
    the title's first word read as the beginning of a name."""

    @classmethod
    def setUpClass(cls):
        cls.rows = mp.place_index_rows(PLACE_INDEX_2)
        cls.index = mp.PlaceIndex(mp.with_place_extras(cls.rows, PLACE_LANDMARKS))
        cls.before = mp.PlaceIndex(cls.rows)                 # the index the check read before

    def test_the_names_known(self):
        got = mp.place_extras(self.rows, PLACE_LANDMARKS)
        self.assertEqual([(r['name'], r['kind']) for r in got], [
            ('Ashlands', 'region'), ('Bitter Coast', 'region'), ('Brodir Grove', 'region'),
            ('Hirstaang Forest', 'region'), ('West Gash', 'region'), ('Vvardenfell', 'island'),
            ('Wind Stone', 'landmark'), ('Beast Stone', 'landmark')])
        stone = got[-2]
        self.assertEqual((stone['cell'], stone['at'], stone['region']), ([-22, 25], [-176000.5, 208000.25, 1500.0], ''))
        self.assertEqual(got[2]['region'], 'Solstheim, Brodir Grove Region')
        # Solstheim is a place of the index already; Switch and Dwarven Crank name several activators: no landmark
        names = {r['name'] for r in got}
        self.assertFalse(names & {'Solstheim', 'Switch', 'Dwarven Crank', ''})
        self.assertEqual(mp.place_extras([], None), [{'name': n, 'kind': 'island', 'region': '', 'cell': None, 'at': None,
                                                     'interior': False, 'through': None} for n in mp.ISLANDS])

    def test_his_routes(self):
        lines = self.index.lines
        # r184 and r188: a landmark qualified by its island after a comma or in brackets
        self.assertEqual(lines('', 'Wind Stone (Solstheim)', 'Wind Stone, Solstheim'), [])
        self.assertEqual(self.before.lines('', 'Wind Stone (Solstheim)', 'Wind Stone, Solstheim'), [
            'from: "Wind Stone (Solstheim)" names no place', 'to: "Wind Stone, Solstheim" names no place'])
        # r179: an ordinary word starting the title is no place (it is near only the beginning of Rotheran; the old
        # reading said 'title: "Another" names no place; the nearest: Rotheran, ...')
        self.assertEqual(lines('Another route to Tin-Ahhe, from North', 'Road (nearby)', 'Tin-Ahhe'), [])
        self.assertEqual([g['how'] for g in self.index.matches('Another', 3)], ['near start', 'near start'])
        # r197: the island's name misspelt is warned, the game's spelling offered; before, no name was near it
        self.assertEqual(lines('North Vvardenfall Coast Pathway'), [
            'title: "Vvardenfall" names no place; the nearest: Vvardenfell'])
        self.assertEqual(self.before.lines('North Vvardenfall Coast Pathway'), [])
        self.assertEqual(self.index.title('North Vvardenfall Coast Pathway')['suggested'], 'North Vvardenfell Coast Pathway')

    def test_misspelt_still_warned(self):
        lines = self.index.lines
        self.assertEqual(lines('', 'Windstone', 'Windstone, Solstheim'), [
            'from: "Windstone" is "Wind Stone" in the game', 'to: "Windstone, Solstheim" is "Wind Stone, Solstheim" in the game'])
        self.assertEqual(lines('', 'Wind Stoen (Solstheim)', 'Wind Stone, Solsteim'), [
            'from: "Wind Stoen (Solstheim)" names no place; the nearest: Wind Stone (Solstheim)',
            'to: "Wind Stone, Solsteim" names no place; the nearest: Wind Stone, Solstheim'])
        self.assertEqual(lines('Windstone to Thirsk'), ['title: "Windstone" is "Wind Stone" in the game'])
        self.assertEqual(lines('Vvardenfall to Thirsk', 'Vvardenfall'), [
            'title: "Vvardenfall" names no place; the nearest: Vvardenfell',
            'from: "Vvardenfall" names no place; the nearest: Vvardenfell'])
        # a region by its own name, and an unknown qualifier: the whole is no place, as before
        self.assertEqual(lines('West Gash to Ashlands via Bitter Coast', 'West Gash', 'Brodir Grove'), [])
        self.assertEqual(lines('', 'Wind Stone, Xyzzy'), ['from: "Wind Stone, Xyzzy" names no place'])
        # a first word near a whole name is still warned (as Molag Maar and BBalmora are), never by a name's beginning
        self.assertEqual(lines('Rothran to Thirsk'), ['title: "Rothran" names no place; the nearest: Rotheran, '
                                                      'Rotheran, Arena'])
        self.assertEqual(lines('To Rothran'), ['title: "Rothran" names no place; the nearest: Rotheran, Rotheran, Arena'])


class PlaceCheckR231(unittest.TestCase):
    """His r231 "Another Dagoth Ur north path", To "Vemynal (towards)" (MAP-PLACE-CHECK-FLAGS-LANDMARKS-77): the save
    wrote 'title: "Another" names no place; the nearest: Rotheran, ...' and 'to: "Vemynal (towards)" names no place'.
    An ordinary word of a title is no place, a place followed by a note of his own in brackets is that place, a place
    picked from the suggestions is never said, and a real misspelling still is."""

    @classmethod
    def setUpClass(cls):
        cls.index = mp.PlaceIndex(mp.place_index_rows(PLACE_INDEX_3))

    def test_his_route(self):
        self.assertEqual(self.index.lines('Another Dagoth Ur north path', '', 'Vemynal (towards)'), [])
        self.assertEqual(self.index.check('Vemynal (towards)'), {'typed': 'Vemynal (towards)', 'how': 'same',
                                                                 'place': 'Vemynal (towards)', 'nearest': [],
                                                                 'note': 'towards'})
        # the note is his own words: never read as a place, whatever it says
        self.assertEqual(self.index.lines('', 'Dagoth Ur (the long way)', 'Vemynal (towrds, then up)'), [])
        # a qualifier that is a place is read as before ("Wind Stone (Solstheim)"): the region by its own name
        self.assertEqual(self.index.check('Vemynal (Red Mountain)')['place'], 'Vemynal (Red Mountain Region)')
        self.assertNotIn('note', self.index.check('Vemynal (Red Mountain)'))

    def test_misspelt_still_said(self):
        lines = self.index.lines
        self.assertEqual(lines('', 'Vemynl (towards)'), [
            'from: "Vemynl (towards)" names no place; the nearest: Vemynal (towards), Vemynal'])
        self.assertEqual(lines('', 'vemynal (towards)'), ['from: "vemynal (towards)" is "Vemynal (towards)" in the game'])
        self.assertEqual(lines('Another Dagoth Urr north path'), [
            'title: "Dagoth Urr" names no place; the nearest: Dagoth Ur'])
        self.assertEqual(lines('', 'Xyzzy (towards)'), ['from: "Xyzzy (towards)" names no place'])

    def test_a_picked_place_is_never_said(self):
        lines = self.index.lines
        picked = [{'field': 'to', 'name': 'Vemynel', 'kind': 'place'}, {'field': 'title', 'name': 'Vemynel'}]
        self.assertEqual(lines('To Vemynel', 'Dagoth Urr', 'Vemynel'), [
            'title: "Vemynel" names no place; the nearest: Vemynal, Vemynal',
            'from: "Dagoth Urr" names no place; the nearest: Dagoth Ur',
            'to: "Vemynel" names no place; the nearest: Vemynal, Vemynal'])
        self.assertEqual(lines('To Vemynel', 'Dagoth Urr', 'Vemynel', picked), [
            'from: "Dagoth Urr" names no place; the nearest: Dagoth Ur'])
        # a pick whose text was edited away is said again
        self.assertEqual(lines('To Vemynel', '', 'Vemynelo', picked), [
            'to: "Vemynelo" names no place; the nearest: Vemynal, Vemynal'])


class PickedPlaces(unittest.TestCase):
    """A place picked from the page's place suggestions for a field of the path is that very place
    (MAP-SAVE-PICKED-PLACES-77): saved in the page's save (aw-map-path-1, its optional "places") and in the .awpoint
    (one '# FIELD place:' row each), read back from both while its field holds the name, of two places of one name the
    one picked; an older file without them reads exactly as before, and every reader of the game's rules passes the
    rows by."""

    STONE = {'field': 'from', 'name': 'Beast Stone', 'kind': 'landmark', 'region': '', 'cell': [-25, 20],
             'at': [-200000.0, 170000.0, None], 'interior': False, 'through': None}
    THIRSK = {'field': 'to', 'name': 'Thirsk', 'kind': 'place', 'region': 'Solstheim, Hirstaang Forest',
              'cell': [-21, 22], 'at': [-167936, 184320, 600], 'interior': False, 'through': None}
    WANT = [dict(STONE, region=None, at=[-200000, 170000]), dict(THIRSK, at=[-167936, 184320])]

    @staticmethod
    def doc(**extra):
        d = {'format': mp.PATH_FORMAT, 'name': 'beast', 'created': '2026-12-28 02:56:00 UTC', 'map': None,
             'colour': '#4da3ff', 'kind': 'manual', 'title': 'Beast Stone to Thirsk', 'from': 'Beast Stone',
             'to': 'Thirsk', 'points': [{'g': [-200000, 170000, 900], 'zsrc': 'land'},
                                        {'g': [-167936, 184320, 600], 'zsrc': 'land'}]}
        d.update(extra)
        return d

    def test_saved_and_read_back_in_both_files(self):
        path = mp.check_path(self.doc(places=[self.STONE, self.THIRSK]))
        self.assertEqual(path['places'], self.WANT)
        self.assertEqual(mp.check_path(json.loads(json.dumps(path)))['places'], self.WANT)      # NAME.json and back
        text = mp.path_awpoint(path)
        self.assertIn('\n# from place: Beast Stone; cell -25 20; at -200000 170000; kind landmark\n# to place: Thirsk; '
                      'cell -21 22; at -167936 184320; kind place; region Solstheim, Hirstaang Forest\n', text)
        self.assertEqual(mp.parse_awpoint(text)['places'], self.WANT)
        self.assertEqual(mp.awpoint_path(text)['places'], self.WANT)
        # every reader of the game's rules passes the rows by: the same points and everything else as without them
        bare = mp.path_awpoint(mp.check_path(self.doc()))
        self.assertNotIn('place:', bare)
        a, b = awpoint.read(text.encode('ascii')), awpoint.read(bare.encode('ascii'))
        self.assertEqual((a.points, a.interior), (b.points, b.interior))
        for k in ('points', 'notes', 'nodes', 'decks', 'uses', 'title', 'find', 'followground', 'note', 'name'):
            self.assertEqual(mp.parse_awpoint(text)[k], mp.parse_awpoint(bare)[k], k)
        # a row cut where it would pass a line: its last parts go, never its name
        long = dict(self.THIRSK, field='from', name='Ghostgate, Tower of Dusk', kind='tower', interior=True,
                    region='Molag Amur Region', through='Ghostgate')
        line = mp.place_line(long)
        self.assertEqual(line, '# from place: Ghostgate, Tower of Dusk; cell -21 22; at -167936 184320; kind tower; '
                               'interior; region Molag Amur Region')
        self.assertLessEqual(len(line), mp.MAX_LINE)
        self.assertEqual(mp.parse_place_line('from', line[len('# from place: '):]),
                         dict(long, at=[-167936, 184320], through=None))

    def test_an_older_file_reads_as_before(self):
        path = mp.check_path(self.doc())
        self.assertNotIn('places', path)
        self.assertEqual(mp.parse_awpoint(mp.path_awpoint(path))['places'], [])
        # his r231 as it was saved, before the rows: read as before (its head, its points), no place picked
        old = ('AWPOINT 1\nTITLE Another Dagoth Ur north path\n# saved: 2026-12-28 01:00:45 UTC\n'
               '# drawn by: the maintainer\n# place: to: "Vemynal (towards)" names no place\n'
               '# name=DagothUrNorthPath colour=#4da3ff\nEXTERIOR\nFOLLOWGROUND on\n13961 77198 14388\n'
               '9025 86598 10345\n')
        got = mp.parse_awpoint(old)
        self.assertEqual((got['places'], got['points'], got['title'], got['name'], got['head']),
                         ([], [[13961, 77198, 14388], [9025, 86598, 10345]], 'Another Dagoth Ur north path',
                          'DagothUrNorthPath', {'saved': '2026-12-28 01:00:45 UTC', 'drawn by': 'the maintainer'}))
        self.assertNotIn('places', mp.awpoint_path(old))
        # rows it cannot read are passed by, never refused
        self.assertEqual(mp.parse_awpoint(old.replace('# place:', '# to place: ;;\n# from place: \n# place:'))['places'],
                         [])

    def test_editing_the_name_away_drops_it(self):
        places = [self.STONE, self.THIRSK]
        kept = mp.clean_places(places, {'from': 'Beast Stone (north side)', 'to': 'Thirsk, Solstheim'})
        self.assertEqual([p['field'] for p in kept], ['from', 'to'])
        self.assertEqual([p['field'] for p in mp.clean_places(places, {'from': 'Raven Rock', 'to': 'Thirsk'})], ['to'])
        self.assertEqual(mp.clean_places(places, {'from': 'Beasts Stone', 'to': ''}), [])
        self.assertNotIn('places', mp.check_path(self.doc(places=places, **{'from': 'Raven Rock', 'to': 'Fort'})))
        # the title's and the note's: while their words hold the name
        title = dict(self.THIRSK, field='title')
        self.assertEqual(len(mp.clean_places([title], {'title': 'Beast Stone to Thirsk'})), 1)
        self.assertEqual(mp.clean_places([title], {'title': 'Beast Stone to Thirsko'}), [])
        text = mp.path_awpoint(mp.check_path(self.doc(places=[title])))
        self.assertEqual(len(mp.parse_awpoint(text)['places']), 1)
        self.assertEqual(mp.parse_awpoint(text.replace('TITLE Beast Stone to Thirsk', 'TITLE Beast Stone to Raven Rock'))
                         ['places'], [])

    def test_of_two_places_of_one_name_the_picked_one(self):
        other = dict(self.THIRSK, cell=[-20, 21], at=[-160000, 175000, 600])
        self.assertEqual(mp.clean_places([other, self.THIRSK], {'to': 'Thirsk'}), [self.WANT[1]])
        self.assertEqual(mp.clean_places([self.THIRSK, other], {'to': 'Thirsk'})[0]['cell'], [-20, 21])
        text = mp.path_awpoint(mp.check_path(self.doc(places=[other, self.THIRSK])))
        self.assertEqual([p['cell'] for p in mp.parse_awpoint(text)['places']], [[-21, 22]])

    def test_examples_and_commits_keep_the_rows_once(self):
        text = mp.path_awpoint(mp.check_path(self.doc(places=[self.STONE, self.THIRSK])))
        _, ex = mp.example_awpoint(text, 'Beast Stone', 'Thirsk', '2026-12-28 02:56 UTC')
        self.assertEqual((ex.count('# from place:'), ex.count('# to place:')), (1, 1))
        self.assertEqual(mp.parse_awpoint(ex)['places'], self.WANT)
        _, ex = mp.example_awpoint(text, 'Raven Rock', 'Thirsk', '2026-12-28 02:56 UTC')    # another start: its row goes
        self.assertEqual([p['field'] for p in mp.parse_awpoint(ex)['places']], ['to'])
        _, ex = mp.example_awpoint(text, 'Beast Stone (north)', 'Thirsk', '2026-12-28 02:56 UTC')  # "Beast Stone north"
        self.assertEqual(len(mp.parse_awpoint(ex)['places']), 2)
        _, commit = mp.inbox_awpoint(text, None, '2026-12-28 02:56 UTC', 'path-1')
        self.assertEqual((commit.count('# from place:'), commit.count('# to place:')), (1, 1))
        self.assertEqual(mp.parse_awpoint(commit)['places'], self.WANT)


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

    def test_the_live_walk_and_its_doc_agree(self):
        """SERIAL-LOG-STREAM-77: the Live walk's five seconds, its pinned session and build and its stop on a sample
        that goes back, the same in the page and in docs/EXPERIMENTAL-SERIAL.md (tests/test_toolkit_map.js runs the
        reader and its poll)."""
        html = page()
        self.assertIn('const LIVE_KEEP_MS = 5000', html)
        self.assertIn('q => Math.abs(now - q.time_ms) <= LIVE_KEEP_MS', html)    # every sample, not the newest alone
        self.assertIn('<button id="liveWalk"', html)
        doc = (ROOT / 'docs' / 'EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        live = doc[doc.index('## Live walk on the Toolkit map'):doc.index('## Verification')]
        for words in ('more than five seconds', 'the session and build of the first sample', 'choose Live walk again',
                      'goes back in ticks or time'):
            self.assertIn(words, ' '.join(live.split()))
        self.assertIn('EXPERIMENTAL-SERIAL.md', (ROOT / 'docs' / 'TOOLKIT_MAP.md').read_text(encoding='utf-8'))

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
        # the toolbar's seven buttons replaced the two lists (tests/test_toolkit_map.js runs their code)
        self.assertNotRegex(html, r'<select id="(?:mode|namesmode)"')
        self.assertNotIn("$('mode')", html)
        self.assertNotIn("$('namesmode')", html)
        self.assertIn('data-tool="draw" aria-label="Draw" data-help="Click to add a point. Drag to pan."', html)
        self.assertIn("if (mode === 'draw' && freehand() !== e.ctrlKey)", html)
        self.assertIn("toolButtons.includes(e.target)", html)
        self.assertIn("if (freehand()) chooseTool('draw')", html)
        self.assertEqual(html.count('mode = mapMode;'), 2)            # the pointer's down and up read the chosen tool
        self.assertIn('const md = mapMode;', html)
        self.assertEqual(html.count("beside = namesMode === 'beside'"), 3)   # the names, the doors and the switches
        # a far last point asks first; a press without its release ends (tests/test_toolkit_map.js runs the clicks)
        self.assertIn('<dialog id="fardlg">', html)
        self.assertIn('if (far) return askFar(far, x, y, mode);', html)
        self.assertIn("cv.addEventListener('pointercancel', dropPress);", html)
        self.assertIn('if ((drag || stroke) && e.buttons === 0) dropPress();', html)
        self.assertIn('C.strayEnds(p.points.map(pt => pt.g))', html)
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

    def test_the_walker_beside_plan(self):
        # v2 the default, v1 kept, or both; the served check runs the walker asked (tools/map_serve.py ROUTE_WALKERS)
        html = page()
        self.assertIn('<select id="walker"><option value="v2" selected>v2</option><option value="v1">v1</option>'
                      '<option value="both">v2 and v1</option></select>', html)
        self.assertLess(html.index('id="walker"'), html.index('id="assist"'))
        check = html[html.index('async function routeCheck'):html.index('// ---- the main draw ----')]
        self.assertIn("for (const w of C.planWalkers($('walker').value))", check)
        self.assertIn('swim: $(\'swim\').checked, walker: w}), w)', check)
        self.assertIn('lines: lines.filter(', check)
        draw = html[html.index('function drawPlanned'):html.index('function drawEditing')]
        self.assertIn('C.PLANNED_COLOURS[line.walker]', draw)        # each walker's way in its own colour and dashes
        self.assertIn('C.PLANNED_DASH[line.walker]', draw)
        self.assertIn("$('walker').disabled", html)                 # no route check, no choice

    def test_open_paths_survive_a_reload(self):
        # the store itself is tested in test_toolkit_map.js; here: the page keeps, restores and lets go of the paths
        html = page()
        self.assertIn('keepOpenSoon(); }', html[html.index('function changed()'):])
        self.assertIn('renderSide(); restoreOpen();', html)
        self.assertIn("window.addEventListener('pagehide'", html)
        # saved = the text last saved, committed, sent as an example or opened from the saved folder, and the From and
        # To the server holds (a save's answer), kept by the path's name, never on the path (it would be written into a
        # save): markSaved for a path opened from the saved folder (the function and that one), settlePath after a
        # save (with the ends its answer holds), a commit or an example (none of the path's), the text each sent
        self.assertEqual(html.count('markSaved('), 2)
        self.assertEqual(html.count('settlePath(job, held)'), 2)    # the function and the save
        self.assertEqual(html.count('settlePath(job)'), 2)          # the commit and the example
        self.assertIn('const h = typeof d[f] === \'string\' ? C.cleanEnd(d[f]) : null;', html)
        # a change of the form's fields is kept for a reload as a point's is (MAP-SEA-ROCKS-DRAWN-AT-SEABED-77)
        for field in ("$('pname').onchange", "$('ptitle').onchange", "$('pnote').onchange", "$('savecomment').onclick",
                      "$('savenotes').onclick", 'function setEnd(field)'):
            handler = html[html.index(field):]
            self.assertIn('keepOpenSoon();', handler[:handler.index('\n}' if field.startswith('function') else '};\n')],
                          field)
        self.assertNotIn('savedSig', html)
        self.assertIn('C.draftStore(STORE).keep(paths, stamp(), unsaved)', html)
        restore = html[html.index('function restoreOpen()'):html.index("window.addEventListener('pagehide'")]
        self.assertNotIn('markSaved', restore)                     # a path restored from the browser is not saved

    def test_restored_paths_before_the_index_still_open_the_map(self):
        # MAP-EMPTY-WITH-UNSAVED-PATHS-77: paths restored from the browser redraw the side list (its lava rock line asks
        # squaresReady) before index.json is in; squaresReady read idx.layers with idx null, the error stopped the page
        # script before the map was opened, and the page stayed at "No game map here yet" on every reload
        html = page()
        ready = html[html.index('function squaresReady()'):]
        ready = ready[:ready.index('\n}\n')]
        self.assertLess(ready.index('if (!idx) return false;'), ready.index('idx.layers'))
        self.assertLess(html.index('renderSide(); restoreOpen();'), html.index('loadModules().catch('))
        start = html[html.index('loadModules().catch('):]
        self.assertIn("fault('layer modules', e)", start[:200])           # a failure is shown, and the map still opens
        self.assertIn("fault('the map did not open', e)", start[:300])
        self.assertIn("window.addEventListener('error', e => say('page fault: '", html)
        self.assertIn("window.addEventListener('unhandledrejection'", html)
        opened = html[html.index('async function openMap('):]
        self.assertIn('asking the server again in 3 s', opened[:opened.index('\n}\n')])

    def test_submit_all(self):
        """SUBMIT ALL: one big button, one look at the title, ends and note, then the save, the commit and the example
        through the same code as their own buttons, each on its own (one failing does not stop the others), and one
        confirmation naming what was done and what was not."""
        html = page()
        for needle in ('<button id="submitall" class="submitall"', '<dialog id="alldlg">',
                       '<input type="checkbox" id="allsave" checked>', '<input type="checkbox" id="allcommit" checked>',
                       '<input type="checkbox" id="allexample" checked>',
                       'async function saveNow(job)', 'async function commitNow(job, note)',
                       'async function exampleNow(job, from, to, title, picks)', 'function takePath(p)',
                       'function settlePath(job, held)', "try { await saveNow(job); } catch (e) { say('not saved: '",
                       "try { const d = await commitNow(job, note);",
                       "const r = await exampleNow(job, $('exfrom').value, $('exto').value, $('extitle').value, picks);",
                       "['allfrom', true], ['allto', true]", "id === 'allfrom'",
                       "NOT done: "):
            self.assertIn(needle, html)
        run = html[html.index("onOk('alldlg', async"):]
        run = run[:run.index('\n});\n')]
        # the three in order, each in its own try, each on the copy taken when its OK was pressed (takePath), never
        # paths[sel] again, and the three choices read before the first step waits (MAP-SUBMIT-ALL-READS-SELECTED-PATH-
        # LATE-77; tests/test_toolkit_map.js runs them with the selection moved, a point added and the boxes ticked
        # while a step waits)
        self.assertLess(run.index('await saveNow(job)'), run.index('await commitNow(job, note)'))
        self.assertLess(run.index('await commitNow(job, note)'), run.index('await exampleNow(job, '))
        self.assertEqual(run.count('try {'), 3)
        first = run.index('await ')
        for box in ('allsave', 'allcommit', 'allexample'):
            self.assertEqual(run.count("$('%s').checked" % box), 1, box)
            self.assertLess(run.index("$('%s').checked" % box), first, box)
        for name in ('saveNow', 'commitNow', 'exampleNow'):
            body = html[html.index('async function %s(' % name):]
            body = body[:body.index('\n}\n')]
            self.assertNotIn('paths[sel]', body, name)
            self.assertNotIn('markSaved(', body, name)
            self.assertIn('settlePath(job', body, name)

    def test_a_dialog_that_sends_acts_on_its_own_ok(self):
        # MAP-SEA-ROCKS-DRAWN-AT-SEABED-77 (the second review): a dialog's returnValue keeps the last OK through an
        # opening again and Escape, so a dialog cancelled after an earlier OK sent again. The five that send act on
        # the submit of their OK button alone (onOk), never on returnValue at the close; tests/test_toolkit_map.js
        # runs each one confirmed, opened again and cancelled with Escape
        html = page()
        script = html[html.index('<script>\n'):]
        self.assertIn("$(id).addEventListener('submit', e => e.submitter && e.submitter.value === 'ok' ? act() : "
                      "undefined);", script)
        for dlg in ('markdlg', 'commentdlg', 'commitdlg', 'exdlg', 'alldlg'):
            self.assertEqual(script.count("onOk('%s', async () => {" % dlg), 1, dlg)
            self.assertNotIn("$('%s').returnValue" % dlg, script, dlg)
            self.assertNotIn("$('%s').addEventListener('close', async" % dlg, script, dlg)
        for dlg in ('commitdlg', 'exdlg', 'alldlg', 'markdlg', 'commentdlg', 'retiredlg'):
            self.assertIn('<dialog id="%s"><form method="dialog">' % dlg, html)
        # Retire (MAP-PATH-PICK-AND-RETIRE-77) sends on its OK alone too: its step is retireNow, run in the JS test
        self.assertEqual(script.count("onOk('retiredlg', retireNow);"), 1)
        self.assertNotIn("$('retiredlg').returnValue", script)
        self.assertEqual(html.count('<button value="ok"'), 6)            # each one's OK, the submitter onOk acts on

    def test_the_example_dialog_suggests_places(self):
        # MAP-EXAMPLE-NO-SUGGESTIONS-77: the example's From/To take the place suggestions too, nearest the path's own
        # end when empty; the list lives inside the open dialog (a modal dialog is drawn over the page body)
        html = page()
        self.assertIn("['exfrom', true], ['exto', true]", html)
        self.assertIn("field.closest('dialog') || document.body", html)
        self.assertIn('function nearPlaces(at, n)', html)
        self.assertIn("$('exdlg').addEventListener('close', sugClose);", html)

    def test_the_legend_says_what_a_failed_walk_covered(self):
        # MAP-WALKED-PART-SHOWN-GREEN-77: an open route's failed walk draws what it covered in a green shade
        # (C.drawWalk with its line, tests/test_toolkit_map.js runs it); the legend and the layer's words say so
        html = page()
        self.assertIn("'<div><i style=\"background:' + C.WALKED + '\"></i>the part of it the failed walk covered", html)
        self.assertIn('(the part it covered in a lighter green on an open route)', html)
        self.assertIn("C.drawWalk(ctx, walked.mark, pts.map(q => q.g), (x, y) => [sx(x), sy(y)], k === sel ? 3.5 : 2.5, "
                      "{line: true});", html)

    def test_a_loop_is_to_look_at_never_refused(self):
        # MAP-SAME-START-END-REFUSED-77: From and To at one place is said under the fields in the look-at colour, the
        # example made of it is around-PLACE and confirmed in the look-at tone; nothing refuses it
        html, core = page(), (KIT / 'map-core.js').read_text(encoding='utf-8')
        names = html[html.index('function showPlaceNames('):]
        names = names[:names.index('\n}\n')]
        self.assertIn('C.samePlace(p.from, p.to)', names)
        self.assertIn("'from and to: ' + C.SAME_PLACE", names)
        self.assertIn("'<div style=\"color:' + LOOK_TEXT + '\">'", names)
        ex = html[html.index('async function exampleNow('):]
        ex = ex[:ex.index('\n}\n')]
        self.assertIn('kept && !loop ? false : \'look\'', ex)
        self.assertNotIn('same place', core[core.index('function exampleName('):core.index('// ---- a saved path')])
        self.assertNotIn("throw new Error('the start and the end are the same place')", core)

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

    def test_a_changed_served_map_is_opened_again(self):
        # The served map was put in another's place while the page was open: the page kept the old map's index and
        # asked for its tiles, which were gone, so land cells drew as plain water. Now it asks the server which map it
        # serves (state.json "map", C.servedMapChange) every 30 s and when a land tile fails, and opens the new one in
        # place; nothing read for one map is kept once another is open.
        html = page()
        watch = html[html.index('async function checkServedMap'):html.index("setInterval(() => { if (!document.hidden) checkServedMap(")]
        self.assertIn('C.servedMapChange(mapId, await serverState(true))', watch)
        self.assertIn('await openMap(serverSource(), {x: view.x, y: view.y, s: view.s})', watch)
        self.assertIn("checkServedMap('a tile of a land cell did not load')", html)
        self.assertIn("rel === 'index.json' ? {cache: 'no-store'} : undefined", html)
        opened = html[html.index('async function openMap(source, keep)'):html.index('function frameWhole()')]
        for reset in ('tiles.clear()', 'missing.clear()', 'heights65.clear()', 'heightPending.clear()',
                      'objects = flora = squares = null', 'waterOf = new Map()', 'nameOf = new Map()'):
            self.assertIn(reset, opened)
        self.assertIn('if (keep) { view.x = keep.x; view.y = keep.y; view.s = keep.s; }', opened)
        # a tile, heights, a lazy file or the ground squares that come back for the map before are dropped
        self.assertGreaterEqual(html.count('forMap === mapId'), 4)

    def test_crossings_are_to_look_at_and_a_resave_says_saved(self):
        html = page()
        draw = html[html.index('function drawCrossings(p)'):html.index('const isWalked')]
        self.assertNotIn('LEGEND.failed', draw)                      # the failed colour is for refusals only
        self.assertIn('ctx.strokeStyle = LOOK;', draw)
        side = html[html.index("$('pcross').innerHTML"):html.index("$('points').innerHTML")]
        self.assertNotIn('LEGEND.failed', side)
        self.assertIn('to look at', side)
        save = html[html.index("$('saveawpoint').onclick"):html.index("$('dlawpoint').onclick")]
        self.assertIn("'already saved as ' + d.id + ' (' + d.file + '): the same path, nothing new written'", save)
        self.assertIn("look ? 'look' : false", save)                # amber with crossings, never the error colour
        self.assertIn("say('not saved: ' + e.message", save)        # a refusal keeps it
        self.assertIn("tone === 'look' ? LOOK_TEXT : tone ? '#ff8a80' : ''", html)

    def test_an_object_tip_has_its_title_and_surface(self):
        html = page()
        tip = html[html.index('function objectTip('):]
        tip = tip[:tip.index('\n}\n')]
        for want in ('C.objectTitle(o)', 'other interior', 'C.walkLevels(o, x, y)', 'walked on at Z',
                     'nothing to stand on here', "'\\nto ' + t.to"):
            self.assertIn(want, tip)
        self.assertIn('objectTip(ob, wx(px), wy(py))', html)
        # a point put on a deck takes the level the walker comes from: the point before, or its own while dragged
        self.assertIn('deckUnder(x, y, near), near)', html)
        self.assertIn('pointAt(wx(px), wy(py), undefined, lastZ())', html)
        self.assertIn('pointAt(wx(px), wy(py), undefined, C.walkedZ(p, pt))', html)
        # a point on a deck keeps its own Z: settleGround, the follow ground switch and the save handler mark it,
        # never move its line (map_paths.mark_decks)
        for name, end in (('async function settleGround() {', '\n}\n'), ("$('pground').onchange = () => {", '\n};\n'),
                          ("$('saveawpoint').onclick = async () => {", '\n};\n')):
            body = html[html.index(name):]
            body = body[:body.index(end)]
            self.assertNotIn('C.deckNear(deckUnder(pt.g[0], pt.g[1], pt.g[2])', body, name)
            self.assertNotIn('c.z)', body, name)
        settle = html[html.index('async function settleGround() {'):]
        settle = settle[:settle.index('\n}\n')]
        self.assertIn('pt.deck = mark', settle)
        self.assertIn('C.deckMark(deck, C.deckHeight(deck, x, y, near))', settle)
        self.assertNotIn('deck.top', settle)                        # a deck not read: no height, never its top
        self.assertIn('} else if (read && unmeasuredUnder(x, y)) {', settle)
        self.assertIn("if (pt.zsrc !== 'world')", settle)            # a point placed on a deck: never moved
        self.assertIn('!s.deck &&', settle)                           # nor put on one
        self.assertIn('C.crossings(C.walkedPoints(p), objectList(objects))', html)
        self.assertIn('pts = C.walkedPoints(p)', html)                # the profile

    def test_the_validation_overlay(self):
        """The Validation layer: the route network's overlay rows from /map-paths/links.json, drawn as given
        (C.drawOverlay) over the saved routes, under the open paths and the walk results; its legend with each
        status's count; a click picks a row (white), else the saved route open in the editor."""
        html = page()
        self.assertIn("own('overlay', 'Validation', true, 87,", html)
        orders = {m.group(1): int(m.group(2))
                  for m in re.finditer(r"own\('([a-z]+)', '[^']*', (?:true|false), (\d+),", html)}
        self.assertLess(orders['library'], orders['overlay'])
        self.assertLess(orders['overlay'], orders['paths'])          # the route's own colour drawn over its band
        self.assertLess(orders['overlay'], orders['walks'])          # the red X over everything
        self.assertIn("fetch('/map-paths/links.json')", html)
        self.assertIn('overlay.rows = C.overlayRows(overlay.overlay).rows', html)
        self.assertIn('C.drawOverlay(ctx, overlay.rows, (x, y) => [sx(x), sy(y)], overlayPick || selectedRouteId(), W, H)',
                      html)
        self.assertIn('<div id="ovlegend"></div>', html)
        self.assertIn('fillRoadPicker(); overlayLegend();', html)
        legend = html[html.index('function overlayLegend() {'):]
        legend = legend[:legend.index('\n}\n')]
        for want in ('C.OVERLAY_STATUSES.map', 'counts[s] || 0', 'C.OVERLAY_SELECTED', 'C.OVERLAY_VERDICT', 'o.why',
                     'o.dropped_count'):
            self.assertIn(want, legend)
        # the page never works a status out: its layer names none
        draw = html[html.index('function drawValidation() {'):]
        draw = draw[:draw.index('\n}\n')]
        for status in ("'drawn'", "'alternate'", "'generated'", "'awaiting a walk'", "'failed'"):
            self.assertNotIn(status, draw)
        core = (KIT / 'map-core.js').read_text(encoding='utf-8')
        import map_serve as ms
        for status in ms.OVERLAY_STATUSES:                           # the server's statuses, each with its colour
            self.assertRegex(core, r"\n    %s: \{colour: " % re.escape(status if ' ' not in status else "'%s'" % status))

    def test_the_lava_layers(self):
        """The lava pools and the lava rock ground are layers of their own, on by default, under the buildings, the
        labels and the routes (their order), each with its legend line; the pools are not drawn with the buildings,
        and the lava rock is information beside the crossing check, never one of its items."""
        html = page()
        self.assertIn("own('lavarock', 'Lava rock ground (harmless)', true, 32,", html)
        self.assertIn("own('lava', 'Lava pools (hurt)', true, 39,", html)
        for later in ("own('objects', 'Buildings and rocks', true, 40,", "own('names', 'Place names', true, 60,",
                      "own('paths', 'Drawn', true, 90,"):
            self.assertIn(later, html)
        self.assertIn("own('height', 'Height colours', false, 10,", html)      # the slope heat under them
        self.assertIn('lava pool: standing in it hurts', html)
        self.assertIn('lava rock ground: the land\\\'s cooled lava texture, it does not hurt', html)
        self.assertIn('C.drawLava(ctx, lavaList()', html)
        self.assertIn("(information, not to look at)", html)
        self.assertIn('lavaTip(o, x, y)', html)
        core = (KIT / 'map-core.js').read_text(encoding='utf-8')
        self.assertIn("if (o.kind === 'lava') continue;", core)

    def test_storage_is_guarded(self):
        html = page()
        self.assertEqual(html.count('window.localStorage'), 1)
        self.assertIn('const STORE = (() => { try { return window.localStorage; } catch (e) { return null; } })();', html)
        core = (KIT / 'map-core.js').read_text(encoding='utf-8')
        for m in re.finditer(r'storage\.(getItem|setItem)', core):
            line = core[core.rfind('\n', 0, m.start()) + 1:m.start()]
            self.assertIn('try {', line, 'unguarded storage access')


# a rock standing in the water (a band field), 160 by 16, its squares one run over water at 0, its top at 10 and its
# bottom at -200, and the legs tried on it: a leg climbing out of the water is at the water's surface (within a step,
# 34) for its first 68 units, wherever it is split into shorter legs and whichever way it is walked
CLIMB_ROW = ['rock', 'terrain_rock_t_climb', 0, 0, 10.0, [0, 0, 160, 0, 160, 16, 0, 16], 140, -200.0, None, None, None,
             None, None, None, [0, 0, 16, 10, 1, 0, 0, 10, 0.0]]
CLIMB_LEGS = {'up out of the water across it': [[0, 8, 0], [160, 8, 80]],
              'down into the water across it': [[160, 8, 80], [0, 8, 0]],
              'up out of the water, split halfway': [[0, 8, 0], [80, 8, 40], [160, 8, 80]],
              'down into the water, split halfway': [[160, 8, 80], [80, 8, 40], [0, 8, 0]],
              'level, within a step of the water': [[0, 8, 30], [160, 8, 30]],
              'level, more than a step over the water': [[0, 8, 40], [160, 8, 40]]}
CLIMB_HITS = {'up out of the water across it': [(0, [0, 8], 68)],
              'down into the water across it': [(0, [68, 8], 68)],
              'up out of the water, split halfway': [(0, [0, 8], 68)],
              'down into the water, split halfway': [(1, [68, 8], 68)],
              'level, within a step of the water': [(0, [0, 8], 160)],
              'level, more than a step over the water': []}


class ClimbingLegs(unittest.TestCase):
    """A leg whose height changes across a rock standing in the water is judged place by place (map_paths.band_kept):
    the part of it within a step of the water, or under the rock's top, counts, never one height for the whole run."""
    def test_each_place_by_its_own_height(self):
        rows = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [CLIMB_ROW]})
        self.assertIsNotNone(rows[0]['band'])
        for name, points in CLIMB_LEGS.items():
            got = [(h['leg'], h['at'], h['inside']) for h in mp.crossings(points, rows)]
            self.assertEqual(got, CLIMB_HITS[name], name)
        # by its top: a leg from 200 to 400 over a rock topped at 300 is under it by more than a step (266) for its
        # first third
        tall = [dict(rows[0], top=300.0)]
        self.assertEqual([(h['at'], h['inside']) for h in mp.crossings([[0, 8, 200], [160, 8, 400]], tall)],
                         [([0, 8], 53)])
        self.assertEqual([(h['at'], h['inside']) for h in mp.crossings([[160, 8, 400], [0, 8, 200]], tall)],
                         [([53, 8], 53)])
        self.assertEqual(mp.z_window(0.0, 80.0, 0.0, 1.0, -34.0, 34.0), (0.0, 0.425))
        self.assertIsNone(mp.z_window(40.0, 0.0, 0.0, 1.0, -34.0, 34.0))
        self.assertIsNone(mp.z_window(-24.0, 0.0, 0.0, 1.0, -math.inf, -24.0, open_hi=True), 'its top a step over')
        self.assertEqual(mp.band_kept([0, 8, 0], [160, 8, 80], rows[0]['band'], 0.0, 1.0, 10.0, -200.0), [[0.0, 0.425]])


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
        self.assertEqual(sorted(rows), ['Ex_De_Shack_Door', 'ex_common_plat_end', 'ex_de_shack_01', 'ex_t_arch_01',
                                        'ex_t_bridge_01', 'ex_t_bridge_02', 'ex_t_canal_01', 'ex_t_curved_steps_01',
                                        'ex_t_gateswitch_01', 'ex_t_house_01', 'ex_t_kerb_01', 'ex_t_pier_01',
                                        'ex_t_portcullis_01', 'ex_t_steps_01', 'ex_t_tent_01', 'ex_t_wall_gate_01',
                                        'ex_vivec_b_wb_01', 'ex_vivec_c_t_01', 'furn_bone_t_01', 'in_t_lava_01',
                                        't_door_01', 'terrain_bm_icelayer_t_01', 'terrain_rock_t_01',
                                        'terrain_rock_t_sea', 'terrain_rock_t_xcell'])
        # the plain lever: too small; the rock's second reference: under the land; the reef: under the water
        self.assertEqual({k for k, o in rows.items() if o['deck']}, {'ex_t_bridge_01', 'ex_t_bridge_02', 'ex_t_canal_01',
                                                                    'ex_vivec_b_wb_01', 'ex_common_plat_end',
                                                                    'ex_t_pier_01'})
        # the Vivec piece is a building by its kind and a deck by its name; the platform a bridge by its kind
        self.assertEqual((rows['ex_vivec_b_wb_01']['kind'], rows['ex_vivec_b_wb_01']['top']), ('building', 832))
        self.assertEqual((rows['ex_common_plat_end']['kind'], rows['ex_common_plat_end']['top']), ('bridge', 146))
        for ident in ('ex_vivec_b_01', 'ex_vivec_b_t_01', 'ex_vivec_b_tb_01', 'ex_vivec_bt_01', 'ex_vivec_b_wb_gap_01',
                      'ex_vivec_b_gap_t_01', 'ex_vivec_b_gap_b_01'):
            self.assertTrue(mp.WALKWAY_NAME.search(ident), ident)
        for ident in ('ex_vivec_c_01', 'ex_vivec_h_12', 'ex_vivec_w_01', 'ex_vivec_ent_t_01'):
            self.assertFalse(mp.WALKWAY_NAME.search(ident), ident)       # a canton, a house, a wall, an entrance
        self.assertEqual({k for k, o in rows.items() if o['gate']}, {'ex_t_wall_gate_01'})
        # the bridge's walking surface is not read in this map (its model has no collision to read it from): no height
        # there, unmeasured, still the deck that holds the place
        self.assertIsNone(mp.deck_at(5000, 5000, self.objects))
        self.assertEqual(mp.unmeasured_at(5000, 5000, self.objects)['id'], 'ex_t_bridge_02')
        self.assertEqual(mp.deck_holds(5000, 5000, self.objects)['id'], 'ex_t_bridge_02')
        self.assertIsNone(mp.deck_at(1000, 1000, self.objects))
        self.assertIsNone(mp.unmeasured_at(1000, 1000, self.objects))
        # the nearest level, not the highest; the steps only with stairs; the bridge not read: unmeasured (the page
        # is given these and must pick the same: Core)
        near = nearest_fixture()
        self.assertEqual([p[4] for p in near['picks']], ['ex_t_pier_02', 'ex_t_bridge_09', 'ex_t_bridge_09',
                                                          'ex_t_pier_02', None, 'ex_t_steps_09', None, None])
        self.assertEqual([u[3] for u in near['unmeasured']], ['ex_t_bridge_10', None, None, None])
        self.assertEqual([i for i, why in ((i['id'], mp.surface_problem(i)) for i in SURFACE_INDEXES) if why],
                         ['m1', 'm2', 'mx', 'm9'])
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
        self.assertEqual(self.hits('over the Vivec bridge piece'), [])
        self.assertEqual(self.hits('on the Vivec piece\'s walkway'), [])
        self.assertEqual(self.hits('the land under the Vivec piece'), [(0, 'ex_vivec_b_wb_01', 'goes under the deck of'),
                                                                       (1, 'ex_vivec_b_wb_01', 'goes under the deck of')])
        self.assertEqual(self.hits('on the platform\'s planks'), [])           # its posts 132 above them
        self.assertEqual(self.hits('in the water under the platform'), [(0, 'ex_common_plat_end', 'goes under the deck of'),
                                                                        (1, 'ex_common_plat_end', 'goes under the deck of')])
        # before: the Vivec piece read as a building ("runs into"), and the planks 130 under the posts as under them
        old = [dict(o, deck=o['deck'] and o['id'] != 'ex_vivec_b_wb_01') for o in self.objects]
        self.assertEqual([h['why'] for h in mp.crossings(self.fx['paths']['the land under the Vivec piece'], old)],
                         ['runs into', 'runs into'])
        self.assertEqual(mp.DECK_DEPTH, 176.0)
        self.assertLess(146 - 16, mp.DECK_DEPTH)
        self.assertGreater(146 - 16, 128)                                      # the depth the check had: a false alarm
        no_door = [o for o in self.objects if o['kind'] != 'door']
        self.assertEqual(len(mp.crossings(self.fx['paths']['in by the door'], no_door)), 1)
        h = mp.crossings(self.fx['paths']['through the house'], self.objects)[0]
        self.assertEqual((h['at'], h['inside'], h['ref']), ([744, 1000], 512, 101))
        self.assertEqual(mp.crossing_text(h), 'leg 1-2 runs into ex_t_house_01 (ref 101)')

    def test_walking_surfaces(self):
        """Steps whose axis is not read and a deck with two levels, on their walking surface (game_map.py walk_grid
        and land_grid): a leg up the steps from the land passes, one across their side (over the parapet) does not;
        the pier's planks under its roof are walked on, the water under it is not."""
        rows = {o['id']: o for o in self.objects}
        steps, pier = rows['ex_t_curved_steps_01'], rows['ex_t_pier_01']
        self.assertEqual((steps['axis'], steps['stair'], steps['deck']), (None, True, False))
        self.assertEqual(steps['walk'][:5], [12736, 736, 32, 17, 17])          # the world's 32-unit squares
        self.assertEqual(len(steps['ground']), 17 * 17)
        self.assertIsNone(pier['ground'])                                     # the land is read for stairs only
        self.assertEqual(self.fx['counts']['walked_on'], 3)
        self.assertEqual(mp.walk_levels(steps, 13000, 1000), [156.0])          # the ramp, its 16 samples' median
        self.assertEqual(mp.walk_levels(steps, 12752, 1000), [356.0])          # the parapet over it
        self.assertEqual(mp.ground_at(steps, 13000, 1000), 132.0)              # the land under that square's middle
        self.assertEqual(mp.walk_levels(steps, 13000, 2000), [])              # off its grid
        self.assertIsNone(mp.walk_levels(rows['ex_t_house_01'], 1000, 1000))  # no surface read
        self.assertEqual(mp.walk_levels(pier, 15000, 1000), [20.0, 300.0])     # the most sampled first, then the lower
        self.assertEqual(mp.walk_levels(pier, 15300, 1000), [20.0])
        self.assertEqual((mp.deck_height(pier, 15000, 1000), mp.deck_height(rows['ex_t_bridge_02'], 5000, 5000)),
                         (20.0, None))                               # without a surface: none, never its top
        self.assertEqual(mp.deck_at(15000, 1000, self.objects)['id'], 'ex_t_pier_01')
        self.assertFalse(mp.under_deck(pier, 15000, 1000, 22))
        self.assertFalse(mp.under_deck(pier, 15000, 1000, 300))
        self.assertTrue(mp.under_deck(pier, 15000, 1000, 200))                # between the planks and the roof
        self.assertTrue(mp.under_deck(pier, 15300, 1000, -150))
        # a save's points at the water under the pier: the first walked on its planks (its main level), the next by
        # the point before; one on its roof on it, and the water under it after the roof the roof; the land under the
        # bridge without a walking surface unmeasured: no mark, no height (never its top); every point's own Z as
        # drawn (map_paths.mark_decks; the page's twin in Core)
        p, b = mp.deck_mark(pier), mp.deck_mark(rows['ex_t_bridge_02'])
        self.assertEqual(marked(self.objects)['want'],
                         [[-150, 20, p + ' z 20'], [-150, 20, p + ' z 20'], [290, 300, p + ' z 300'],
                          [-150, 300, p + ' z 300'], [0, 0, None], [0, 0, None]])
        unmeasured = []
        mp.mark_decks({'followground': True, 'points': [{'g': list(g), 'zsrc': 'land'} for g in SETTLE]}, self.objects,
                      unmeasured)
        self.assertEqual(unmeasured, [{'point': 5, 'z': 0, 'deck': b}])
        self.assertEqual(self.hits('up the curved steps'), [])
        self.assertEqual(self.hits('across the curved steps, over their parapet'),
                         [(0, 'ex_t_curved_steps_01', 'enters the stairs from the side')])
        self.assertEqual(self.hits('up the curved steps, then off by the side'),
                         [(1, 'ex_t_curved_steps_01', 'enters the stairs from the side')])
        self.assertEqual(self.hits('on the pier\'s planks under its roof'), [])
        self.assertEqual(self.hits('on the pier\'s roof'), [])
        self.assertEqual(self.hits('in the water under the pier'), [(0, 'ex_t_pier_01', 'goes under the deck of'),
                                                                    (1, 'ex_t_pier_01', 'goes under the deck of')])
        # without their walking surface (a map made before it): the steps' axis unknown, and the planks 298 under the
        # pier's top read as the water under it
        old = [dict(o, walk=None, ground=None) for o in self.objects]
        was = lambda name: [h['why'] for h in mp.crossings(self.fx['paths'][name], old)]
        self.assertEqual(was('up the curved steps'), ['runs into the stairs (their axis unknown)'])
        self.assertEqual(was('on the pier\'s planks under its roof'), ['goes under the deck of'] * 2)
        # a rise no step makes, measured on the surface (STAIR_RISE), and the land it is stepped on and off from: a
        # leg whose own height stays at 0 walks up them on the land; without the land, its own height is taken, and
        # the top step (278) is far over it
        self.assertEqual(mp.STAIR_RISE, 2 * mp.STEP_UNITS)
        self.assertEqual(self.hits('up the curved steps, the leg\'s own height left at 0'), [])
        no_land = dict(steps, ground=None)
        self.assertEqual([h['why'] for h in mp.crossings(self.fx['paths']['up the curved steps, the leg\'s own height '
                                                                          'left at 0'], [no_land])],
                         ['enters the stairs from the side'])

    def test_a_lava_pool(self):
        """A molten object's reference is a lava pool: a row of the kind lava, its outline and its top the lava's, its
        visible part where the land lies below the surface; a leg into that part at the surface or under it crosses
        lava, one beside it, over its buried part or on a bridge over it does not."""
        rows = {o['id']: o for o in self.objects}
        pool = rows['in_t_lava_01']
        self.assertEqual((pool['kind'], pool['top'], pool['ref'], pool['deck'], pool['stair'], pool['walked']),
                         ('lava', 150.0, 119, False, False, False))
        self.assertEqual(pool['box'], [20744.0, 744.0, 21256.0, 1256.0])
        self.assertEqual(pool['lava']['dps'], 20.0)
        visible = pool['lava']['visible']
        self.assertTrue(visible)
        self.assertEqual((min(r[0] for r in visible), max(r[2] for r in visible), min(r[1] for r in visible)),
                         (20744.0, 21256.0, 744.0))
        top = max(r[3] for r in visible)                  # the land is 150 high at y 1044: north of it, ground
        self.assertTrue(1000 <= top <= 1100, top)
        self.assertTrue(all(r[1] < r[3] and r[0] < r[2] for r in visible))
        self.assertEqual((self.fx['counts']['lava'], self.fx['counts'].get('lava_buried', 0)), (1, 0))
        self.assertIsNone(rows['ex_t_house_01']['lava'])
        self.assertEqual(self.hits('across the lava pool'), [(0, 'in_t_lava_01', 'crosses lava')])
        hit = mp.crossings(self.fx['paths']['across the lava pool'], self.objects)[0]
        self.assertEqual((hit['at'], hit['kind']), ([20744, 900], 'lava'))
        self.assertTrue(512 <= hit['inside'] <= 528, hit)             # the pool's width, to a place of the leg
        self.assertEqual(mp.crossing_text(hit), 'leg 1-2 crosses lava: in_t_lava_01 (ref 119)')
        for name in ('beside the lava pool', 'over the lava pool\'s buried part', 'over the lava pool on a bridge'):
            self.assertEqual(self.hits(name), [], name)
        self.assertEqual(self.hits('into the lava pool and out of it'),
                         [(0, 'in_t_lava_01', 'crosses lava'), (1, 'in_t_lava_01', 'crosses lava')])
        # the still draws it in the Lava pools layer's colour; a map made before (a building's row) still runs into
        import game_map as gm                             # there with numpy, as the fixture is
        self.assertEqual(gm.OBJECT_STYLE['lava'], ((255, 59, 31), (255, 214, 160)))
        self.assertIn('lava', gm.KINDS)
        old = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [['other', 'in_t_lava_01', 2, 0, 150,
                                                                         [20744, 744, 21256, 744, 21256, 1256, 20744, 1256],
                                                                         119, 150]]})
        self.assertEqual([h['why'] for h in mp.crossings([[20600, 900, 80], [21400, 900, 80]], old)], ['runs into'])
        self.assertIsNone(old[0]['lava'])

    def test_the_kinds_and_the_collision(self):
        """The kind is read from the record id and the model's name (a rock under meshes/f/ is a rock, an ice sheet is
        ground), and each row says where the game's collision is: a rock by its part above the land (one wholly under
        it is left out), a model with no collision is never in the way, and one whose collision shape is not its drawn
        shape is checked by that shape (game_map.py KIND_RULES, collision_field, exposed_outline)."""
        rows = {o['id']: o for o in self.objects}
        rock, ice, bones, tent = (rows[i] for i in ('terrain_rock_t_01', 'terrain_bm_icelayer_t_01', 'furn_bone_t_01',
                                                    'ex_t_tent_01'))
        self.assertEqual((rock['kind'], rock['ref'], rock['top'], rock['box'], rock['solid']),
                         ('rock', 123, 200, [24800.0, 200.0, 25200.0, 600.0], True))
        self.assertEqual((ice['kind'], bones['kind'], bones['solid'], tent['kind'], tent['solid']),
                         ('ground', 'other', False, 'building', True))
        self.assertEqual((tent['box'], tent['hitbox']), ([32800.0, 200.0, 33200.0, 600.0], [32950.0, 350.0, 33050.0, 450.0]))
        self.assertEqual(rock['hit'], rock['poly'])
        self.assertEqual((self.fx['counts']['rock_buried'], self.fx['counts']['no_collision'],
                          self.fx['counts']['collision_outline'], self.fx['counts']['ground']), (1, 1, 1, 1))
        raw = {r[6]: r for r in self.fx['value']['objects']}
        self.assertEqual((len(raw[123]), raw[126][13], sorted(zip(raw[127][13][::2], raw[127][13][1::2]))),
                         (9, 0, [(32950, 350), (32950, 450), (33050, 350), (33050, 450)]))
        self.assertNotIn(124, raw)
        self.assertEqual(self.hits('into the rock above the land'), [(0, 'terrain_rock_t_01', 'runs into')])
        self.assertEqual(self.hits('over the buried rock'), [])
        self.assertEqual(self.hits('over the ice sheet'), [])
        self.assertEqual(self.hits('through the bones, no collision'), [])
        self.assertEqual(self.hits('through the tent\'s side, outside its collision'), [])
        self.assertEqual(self.hits('into the tent\'s post'), [(0, 'ex_t_tent_01', 'runs into')])
        # as the same rows were read before: the bones in the way, the tent by its drawn shape, the ice sheet a wall
        before = [dict(o, solid=True, hit=o['poly'], hitbox=o['box'], kind='other' if o['kind'] == 'ground' else o['kind'])
                  for o in self.objects]
        for name in ('through the bones, no collision', 'through the tent\'s side, outside its collision',
                     'over the ice sheet'):
            self.assertEqual(len(mp.crossings(self.fx['paths'][name], before)), 1, name)
        # a row of an older map, without the collision field: solid, by its outline
        old = mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [self.fx['old_row']]})[0]
        self.assertEqual((old['solid'], old['hit'], old['hitbox']), (True, old['poly'], old['box']))
        self.assertEqual(mp.GROUND_KINDS, ('ground',))
        import game_map as gm
        self.assertIn('ground', gm.KINDS)
        self.assertIn('ground', gm.OBJECT_STYLE)
        html = page()
        self.assertIn('no collision in the game: walked through (not in the way)', html)
        self.assertIn('ground: walked over (not in the way)', html)

    def test_a_rock_standing_in_the_water(self):
        """A rock standing in a lake is drawn and checked by its squares at the water line (game_map.py sea_band, the
        cell's own water height), its foot on the land under the water only in the seabed layer: a swim leg over its
        foot passes, one into it does not; a reef under a swimmer's reach is left out (counted) and in the seabed layer
        only. The page has the seabed as a layer of its own, under the solid objects, never checked."""
        rows = {o['id']: o for o in self.objects}
        stack = rows['terrain_rock_t_sea']
        self.assertEqual((stack['ref'], stack['box'], {r[3] for r in stack['band']['runs']}, stack['band']['step']),
                         (128, [41872.0, 272.0, 42128.0, 528.0], {300.0}, 16.0))
        self.assertNotIn('terrain_rock_t_reef', rows)
        self.assertIsNone(rows['terrain_rock_t_01']['band'], 'a rock on the land: no squares')
        counts = self.fx['counts']
        self.assertEqual((counts['rock_sea'], counts['rock_under_water'], counts['seabed'], counts['rock_buried']),
                         (2, 1, 3, 1))
        bed = mp.object_rows(self.fx['seabed'])
        self.assertEqual([(o['kind'], o['ref'], o['box']) for o in bed],
                         [('seabed', 128, [41800.0, 200.0, 42200.0, 600.0]), ('seabed', 129, [43800.0, 200.0, 44200.0, 600.0]),
                          ('seabed', 130, [57268.0, 272.0, 57396.0, 528.0])])
        self.assertEqual(self.hits('swum past the sea stack, over its foot'), [])
        self.assertEqual(self.hits('swum into the sea stack'), [(0, 'terrain_rock_t_sea', 'runs into')])
        self.assertEqual(self.hits('swum over the reef'), [])
        # a rock across two cells of different water: each run is read and checked by its own cell's water (the
        # reference's cell is the dry one, at 0); a swim at the lake's surface (150) runs into its part there, both
        # ways, where by the reference's water alone its top (170) was within a step of the leg and passed
        box = rows['terrain_rock_t_xcell']
        self.assertEqual(sorted({(box['band']['x0'] + r[1] * 16 >= 57344, r[3]) for r in box['band']['runs']}),
                         [(False, 0.0), (True, 150.0)], 'its runs end at the line between the cells, each its water')
        self.assertTrue(all(box['band']['x0'] + (r[1] + r[2]) * 16 <= 57344 or box['band']['x0'] + r[1] * 16 >= 57344
                            for r in box['band']['runs']))
        into = [h for h in mp.crossings(self.fx['paths']['swum into the box across two cells'], self.objects)]
        back = [h for h in mp.crossings(self.fx['paths']['swum into the box across two cells, back'], self.objects)]
        self.assertEqual([(h['ref'], h['why'], h['at'], h['inside']) for h in into + back],
                         [(130, 'runs into', [57380, 256], 288), (130, 'runs into', [57380, 544], 288)])
        # (its squares 256 to 544: its south and north sides lie on the lines at 272 and 528, and a face on a line of
        # the grid holds the squares on both sides of it, at the grid's edges too)
        self.assertEqual(self.hits('walked into the box on the dry side'), [(0, 'terrain_rock_t_xcell', 'runs into')])
        one = [dict(box, band=dict(box['band'], runs=[r[:3] + [0.0] for r in box['band']['runs']]))]
        self.assertEqual(mp.crossings(self.fx['paths']['swum into the box across two cells'], one), [],
                         'read by the reference\'s water alone, as the band field before: missed')
        # by its foot (its outline before), the swim over it would have been in the way
        foot = [dict(stack, poly=bed[0]['poly'], hit=bed[0]['poly'], box=bed[0]['box'], hitbox=bed[0]['box'], band=None,
                     top=500.0, bottom=100.0)]
        self.assertEqual(len(mp.crossings(self.fx['paths']['swum past the sea stack, over its foot'], foot)), 1)
        self.assertEqual(mp.crossings(self.fx['paths']['swum past the sea stack, over its foot'], bed), [],
                         'a seabed row is never in the way, should one be given to the check')
        self.assertEqual(mp.floors_at(42000, 400, self.objects, None)[0]['what'], 'object')
        self.assertEqual(mp.floors_at(42000, 560, self.objects, None), [], 'over its foot: no rock to stand on')
        html, core = page(), (KIT / 'map-core.js').read_text(encoding='utf-8')
        self.assertIn("own('seabed', 'Rocks under the water', true, 36,", html)
        self.assertIn('C.drawSeabed(ctx, objectList(seabed)', html)
        self.assertIn('idx.layers.seabed', html)
        self.assertIn('const SWIM_DEPTH = WALKER_HEIGHT / 2;', core)

    def test_a_switch(self):
        """A switch (an activator the player works whose script acts on another object: world 'switches') is a row of
        the kind switch however small, with its game name and what it acts on, the nearest placed reference of that
        record; it is worked, never in the way, and a gate's switch is no wall's gate. A plain activator as small with
        no such script stays out, as before."""
        rows = {o['id']: o for o in self.objects}
        switch = rows['ex_t_gateswitch_01']
        self.assertEqual((switch['kind'], switch['ref'], switch['title'], switch['gate'], switch['box']),
                         ('switch', 120, {'name': 'Switch', 'from': 'record'}, False, [22988.0, 788.0, 23012.0, 812.0]))
        self.assertEqual(switch['switch'], {'script': 't_opengate',
                                            'acts': [{'verb': 'moves', 'id': 'ex_t_portcullis_01', 'ref': 121}]})
        self.assertNotIn('t_lever_01', rows)
        self.assertEqual((self.fx['counts']['switch'], self.fx['counts']['switch_big']), (1, 0))
        self.assertIsNone(rows['ex_t_portcullis_01']['switch'])
        self.assertEqual(rows['ex_t_portcullis_01']['kind'], 'building')
        self.assertEqual(self.hits('past the gate switch'), [])
        self.assertEqual(self.hits('through the closed portcullis'), [(0, 'ex_t_portcullis_01', 'runs into')])
        # the same switch read as another kind is in the way: the kind is what keeps it out of the check
        other = [dict(o, kind='other') if o['id'] == 'ex_t_gateswitch_01' else o for o in self.objects]
        self.assertEqual([h['id'] for h in mp.crossings(self.fx['paths']['past the gate switch'], other)],
                         ['ex_t_gateswitch_01'])
        import game_map as gm
        self.assertIn('switch', gm.KINDS)
        self.assertIn('switch', gm.OBJECT_STYLE)
        raw = next(r for r in self.fx['value']['objects'] if r[1] == 'ex_t_gateswitch_01')
        self.assertEqual(len(raw), 13)
        self.assertEqual(raw[12], {'script': 't_opengate',
                                   'acts': [{'verb': 'moves', 'id': 'ex_t_portcullis_01', 'ref': 121}]})
        # the page: its own Switches layer over the place markers' switches, with a tip like a door's; an object's
        # hover box says what a switch does too
        html = page()
        self.assertIn("own('switches', 'Switches', true, 63,", html)
        draw = html[html.index('function drawSwitches()'):html.index('function drawLabels(')]
        for needle in ('places.switches', "kind: 'switch'", 'C.OBJ_STYLE.switch', 'ppc() < SWITCH_ZOOM'):
            self.assertIn(needle, draw)
        self.assertIn("m.kind === 'switch' ? switchTip(it) : ''", html)
        self.assertIn('(o.switch ? switchTip(o.switch) : \'\')', html)
        self.assertIn('C.switchActs(s.acts)', html)
        doc = (ROOT / 'docs' / 'TOOLKIT_MAP.md').read_text(encoding='utf-8')
        self.assertIn('- **Switches** (on):', doc)
        self.assertIn('a switch (worked, not\n  walked into)', doc)

    def test_lava_rock_ground(self):
        """The land's lava rock (its textures marked lava) is read from the squares and said per leg as
        information, never as a crossing."""
        r = self.fx['rock']
        ground = mp.LavaGround(r['cells'], r['squares'], r['textures'])
        self.assertEqual(sorted(ground.cells), [(0, 0)])
        self.assertEqual((ground.at(5200, 100), ground.at(6100, 1000), ground.at(5000, 100), ground.at(5200, 1100),
                          ground.at(1100, 2600), ground.at(8300, 500)), ('T_lava03', 'T_lava03', None, None, 'T_lavarock',
                                                                          None))
        legs = mp.lava_ground_legs(r['paths']['over the lava rock'], ground)
        self.assertEqual(legs, [{'leg': 0, 'textures': ['T_lava03']}, {'leg': 2, 'textures': ['T_lavarock']}])
        self.assertEqual(mp.lava_ground_text(legs), 'on lava rock ground (a land texture; it does not hurt): legs 1-2, '
                                                    '3-4 (T_lava03, T_lavarock)')
        self.assertEqual(mp.lava_ground_legs(r['paths']['beside the lava rock'], ground), [])
        self.assertEqual(mp.lava_ground_legs(r['paths']['in the next cell'], ground), [])
        self.assertEqual(mp.lava_ground_legs(r['paths']['over the lava rock'], None), [])
        self.assertEqual(mp.lava_ground_text([]), '')
        self.assertEqual(mp.crossings(r['paths']['over the lava rock'], self.objects), [], 'never a crossing')
        self.assertFalse(mp.LavaGround(r['cells'], r['squares'], [dict(t, lava=False) for t in r['textures']]).cells)

    def test_a_canton(self):
        """A building walked on outside (a Vivec canton, WALKED_BUILDING): its platforms and walkways are walked on, a
        point on them takes the level the walker comes from, and its body and its platform's side are run into."""
        rows = {o['id']: o for o in self.objects}
        canton = rows['ex_vivec_c_t_01']
        self.assertEqual((canton['kind'], canton['walked'], canton['deck'], canton['stair'], canton['ground']),
                         ('building', True, False, False, None))         # no land read: it is reached from a bridge
        self.assertFalse(rows['ex_t_house_01']['walked'])
        for ident in ('ex_vivec_c_01', 'ex_vivec_c_02', 'ex_vivec_c_04', 'EX_VIVEC_C_07'):
            self.assertTrue(mp.WALKED_BUILDING.search(ident) and mp.walked_on('building', ident), ident)
            self.assertFalse(mp.land_under('building', ident), ident)
        for ident in ('ex_vivec_b_01', 'ex_vivec_h_12', 'ex_vivec_p_01', 'in_vivec_c_01'):
            self.assertFalse(mp.WALKED_BUILDING.search(ident), ident)
        self.assertTrue(mp.land_under('building', 'ex_redoran_steps_01'))
        self.assertFalse(mp.land_under('bridge', 'ex_common_plat_end'))
        self.assertEqual(mp.walk_levels(canton, 19000, 1230), [100.0, 500.0])
        self.assertEqual((mp.deck_height(canton, 19000, 1230), mp.deck_height(canton, 19000, 1230, 480),
                          mp.deck_height(canton, 19000, 1230, 90)), (100.0, 500.0, 100.0))
        self.assertEqual(mp.deck_at(19000, 1230, self.objects, 480)['id'], 'ex_vivec_c_t_01')
        self.assertEqual(mp.deck_at(19000, 1000, self.objects)['id'], 'ex_vivec_c_t_01')     # its roof: 900
        self.assertIsNone(mp.deck_at(19000, 1000, [dict(canton, walk=None)]), 'without its surface it is no deck')
        self.assertEqual(self.hits('onto the canton\'s platform from a bridge'), [])
        self.assertEqual(self.hits('into the canton\'s body'), [(0, 'ex_vivec_c_t_01', 'runs into')])
        self.assertEqual(self.hits('up the canton\'s platform side from the water'), [(0, 'ex_vivec_c_t_01', 'runs into')])
        self.assertEqual(self.hits('along the canton\'s platform under its walkway'), [])
        self.assertEqual(self.hits('along the canton\'s walkway'), [])
        old = [dict(o, walk=None) for o in self.objects]                 # a map made before: a building
        self.assertEqual([h['why'] for h in mp.crossings(self.fx['paths']['onto the canton\'s platform from a bridge'], old)],
                         ['runs into'])

    def test_titles(self):
        """A named record shows its game name, a door where it leads; a static with no name of its own the interior a
        door on it leads into (the others counted); anything else its id as words with its kind."""
        rows = {(o['id'], o['ref']): o for o in self.objects}
        self.assertEqual(mp.object_title(rows[('ex_de_shack_01', 115)]),
                         {'text': SHACK, 'from': 'door', 'more': 1, 'to': None})
        self.assertEqual(mp.object_title(rows[('Ex_De_Shack_Door', 116)]),
                         {'text': 'Door', 'from': 'record', 'more': 0, 'to': SHACK})
        self.assertEqual(mp.object_title(rows[('Ex_De_Shack_Door', 117)])['to'], 'Gnaar Mok, Shack Cellar')
        self.assertEqual(mp.object_title(rows[('ex_t_house_01', 101)]),
                         {'text': 'T house 01 (building)', 'from': 'id', 'more': 0, 'to': None})
        self.assertIsNone(rows[('ex_t_house_01', 101)]['title'])        # its door leads nowhere: no name made up
        self.assertEqual(mp.object_title(rows[('t_door_01', 103)])['from'], 'id')
        self.assertEqual(self.fx['counts']['named_by_door'], 1)
        self.assertEqual(self.fx['counts']['named'], 4)                 # the shack, its two doors, the switch
        raw = {r[6]: r for r in self.fx['value']['objects']}
        self.assertEqual(raw[115][9], {'name': SHACK, 'from': 'door', 'more': 1})
        self.assertEqual(len(raw[101]), 9)                              # nothing past the ninth field: trimmed
        for ident, words in (('ex_velothi_entrance_02', 'Velothi entrance 02'), ('in_t_x', 'T x'),
                             ('Ex_De_Shack_Door', 'De Shack Door'), ('ex', 'Ex'), ('flora_kelp_01', 'Flora kelp 01')):
            self.assertEqual(mp.readable_id(ident), words)


OVERLAY = [
    {'status': 'drawn', 'kind': 'route', 'id': 'r002', 'line': [[100, 200, 30], [400, 200, 35], [700, 260, 40]]},
    {'status': 'alternate', 'kind': 'crossing', 'id': 'j1:r002>r003', 'queue': None, 'verdict': 'unknown',
     'line': [[400, 200, 35], [400.5, 500.25, 41.0]]},
    {'status': 'awaiting a walk', 'kind': 'gap', 'id': 'g1:r002>r003', 'queue': 'r001', 'verdict': 'offline-checked',
     'line': [[700, 260, 40], [900, 300, 44], [1000, 500, 50]]},
    {'status': 'generated', 'kind': 'detour', 'id': 'j1:r003>r002:0', 'line': [[0, 0, 0], [50, 50, 5]]},
    {'status': 'failed', 'kind': 'end', 'id': 'j2:r002>r004', 'queue': None, 'verdict': 'failed offline',
     'line': [[0, 0, 0], [-50, 10, 2]]},
    {'status': 'alternate', 'kind': 'near', 'id': 'j3:r005>r006', 'verdict': 'walked twice', 'line': [[0, 0, 0], [1, 1, 1]]},
    {'status': 'walked', 'kind': 'end', 'id': 'x1', 'line': [[0, 0, 0], [1, 1, 1]]},            # no such status
    {'status': 'failed', 'kind': 'end', 'id': 'x2', 'line': [[0, 0, 0]]},                       # one point
    {'status': 'failed', 'kind': 'end', 'id': 'x3\n', 'line': [[0, 0, 0], [1, 1, 1]]},           # not one line
    {'status': 'failed', 'kind': 'end', 'id': 'x4', 'line': [[0, 0, 0], [1, 1, True]]},         # not a number
    {'status': 'failed', 'kind': 'end', 'id': 'x5', 'line': [[0, 0, 0], [1, 1, 2e7]]},          # off the map
    {'status': 'failed', 'kind': 'end', 'id': 'x6', 'queue': 7, 'line': [[0, 0, 0], [1, 1, 1]]},
    'a row',
]


def overlay_fixture():
    """The validation overlay's rows OVERLAY as tools/map_serve.py overlay_rows reads them, for the page's twin
    (C.overlayRows): {'given', 'rows', 'dropped'}."""
    import map_serve as ms
    rows, dropped = ms.overlay_rows({'format': ms.LINKS_FORMAT, 'overlay': OVERLAY})
    return {'given': OVERLAY, 'rows': rows, 'dropped': dropped, 'statuses': list(ms.OVERLAY_STATUSES)}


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
    def test_a_stray_end_is_found_on_both_ends_and_only_past_its_lines(self):
        self.assertEqual([[s['point'] for s in mp.stray_ends(pts)] for pts in STRAY_CASES], STRAY_WANT)
        first = mp.stray_ends(STRAY_CASES[0])[0]
        self.assertEqual(first, {'point': 1, 'at': [20404, 67723], 'to': 2, 'length': 90579, 'longest': 1330})
        self.assertEqual(mp.stray_text(first), 'stray end? point 1 (20404 67723) is 90579 units from point 2; the legs '
                                               'between: 1330 at most')
        big = {'point': mp.MAX_POINTS, 'at': [-mp.MAX_COORD + 1, -mp.MAX_COORD + 1], 'to': mp.MAX_POINTS - 1,
               'length': 2 * mp.MAX_COORD, 'longest': 2 * mp.MAX_COORD}
        line = mp.comment_line('warning: ' + mp.stray_text(big))
        self.assertEqual(line, '# warning: ' + mp.stray_text(big), 'the longest numbers still fit a head line')
        self.assertEqual(mp.stray_ends(STRAY_CASES[2])[0]['to'], 29)
        self.assertEqual(mp.stray_ends([[0, 0, 0], [0, 0, 0], [40000, 0, 0]]), [{'point': 3, 'at': [40000, 0], 'to': 2,
                                                                                'length': 40000, 'longest': 0}])

    @unittest.skipUnless(shutil.which('node'), 'Node.js unavailable')
    def test_the_page_and_map_paths_agree(self):
        fixture = {'written': [{'path': p, 'text': written(p), 'parsed': mp.parse_awpoint(written(p)),
                                'walked': mp.walked_points(mp.parse_awpoint(written(p)))} for p in PATHS],
                   'refused': [[t, prefix(t)] for t in REFUSED],
                   'finds': [[line, mp.parse_find(line[5:])] for line in FINDS],
                   'uses': [[line, mp.parse_use(line[4:])] for line in USES],
                   'rounding': [[v, mp._int(v)] for v in (2.5, -2.5, -2.6, 0.49, -0.5, 1234567.5, -9999998.4)],
                   'slugs': [[t, wi.slug(t), wi.ascii_text(t)] for t in TITLES],
                   'example_places': [[raw, mp.example_place(raw)] for raw, _ in PLACE_CLEAN],
                   'example_names': [[a, b, mp.example_name(a, b), mp.same_place(a, b)] for a, b in EXAMPLE_ENDS],
                   'strays': [[pts, mp.stray_ends(pts), [mp.stray_text(s) for s in mp.stray_ends(pts)]]
                              for pts in STRAY_CASES],
                   'places': place_fixture(), 'walks': walk_fixture(), 'overlay': overlay_fixture(),
                   'live': live_fixture(),
                   'climb': {'row': CLIMB_ROW, 'legs': CLIMB_LEGS, 'expect': CLIMB_HITS, 'format': mp.OBJECTS_FORMAT,
                             'hits': {k: mp.crossings(p, mp.object_rows({'format': mp.OBJECTS_FORMAT,
                                                                         'objects': [CLIMB_ROW]}))
                                      for k, p in CLIMB_LEGS.items()}}}
        fx = object_fixture()
        if fx is not None:
            import game_map as gm               # there with numpy, as the fixture is
            objects = mp.object_rows(fx['value'])
            by_ref = {o['ref']: o for o in objects}
            fixture['objects'] = dict(fx, rows=objects, old=mp.object_rows({'format': mp.OBJECTS_FORMAT,
                                                                           'objects': [fx['old_row']]}),
                                      hits={k: mp.crossings(p, objects) for k, p in fx['paths'].items()},
                                      legend=gm.LEGEND, style=gm.OBJECT_STYLE,      # the still's colours
                                      titles=[mp.object_title(o) for o in objects],
                                      readable=[[o['id'], mp.readable_id(o['id'])] for o in objects] +
                                      [[i, mp.readable_id(i)] for i in ('ex', 'in_t_x', 'a__b', 'ex_velothi_entrance_02')],
                                      surface=[[ref, x, y, z, mp.walk_levels(by_ref[ref], x, y),
                                                mp.deck_height(by_ref[ref], x, y), mp.under_deck(by_ref[ref], x, y, z),
                                                mp.ground_at(by_ref[ref], x, y), mp.deck_height(by_ref[ref], x, y, z)]
                                               for ref, x, y, z in fx['probes']],
                                      settle=marked(objects), nearest=nearest_fixture(),
                                      surface_problems=[[i, mp.surface_problem(i)] for i in SURFACE_INDEXES])
            r = fx['rock']
            ground = mp.LavaGround(r['cells'], r['squares'], r['textures'])
            legs = {k: mp.lava_ground_legs(p, ground) for k, p in r['paths'].items()}
            import lava
            fixture['objects']['rock'] = dict(r, legs=legs, texts={k: mp.lava_ground_text(v) for k, v in legs.items()},
                                              names=[[n, lava.is_lava_texture(n)] for n in (
                                                  'Tx_MA_lava03.tga', 'textures\\tx_ma_lavarock.dds', 'MA_lavaflow',
                                                  'tx_lavacrust02.tga', 'tx_ash_01.tga', 'Lava', '', 'lava/tx_rock.tga')])
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'fixture.json'
            f.write_text(json.dumps(fixture), encoding='utf-8')
            out = subprocess.run([shutil.which('node'), str(ROOT / 'tests' / 'test_toolkit_map.js'), str(KIT), str(f)],
                                 capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn('map ok', out.stdout)
        self.assertIn('submit all ok', out.stdout)
        self.assertIn('retire ok', out.stdout)
        self.assertIn('live walk ok', out.stdout)


if __name__ == '__main__':
    unittest.main()
