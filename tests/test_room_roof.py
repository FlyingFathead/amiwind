# SPDX-License-Identifier: GPL-3.0-only
"""The room roof rule judged against every walkable surface of the mesh (tools/room_roof.py,
ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76).

mesh_geometry.roof_plates (ROOM-PYLON-ROOF-48) made a convex piece the authored plates of its triangles when its hull
stood more than a step over a walkable face of its OWN triangles (mesh_geometry.piece_roof). A piece made of other faces
(a deck's underside, its end, a curb's side) can rise over the deck of another piece, and stays. The rule now judges
each piece against every walkable face of its mesh too: a piece that takes the standing room the authored triangles
leave over a floor, from a step over it up to the standing box's height, becomes plates as well.

The shapes here are synthetic: the curbed deck of tests/test_room_plates.py (the old rule leaves pieces over its deck)
and the pylon top of tests/test_vivec_room_contacts.py (the old rule's own case, kept). The Dwemer bridge itself
(ex_dwrv_bridge10) is measured on a build's room export, with its row of config/collision-room-plates.json taken out
(HallOfCentrifugeBridgeRoof, skipped unless AW_LOCALROUTE_ROOM names a build run folder):

  AW_LOCALROUTE_ROOM=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_room_roof.py
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# src/ ahead of tools/: tools/mwad.py would hide the src/mwad package (BUILD-ACTOR-LIBRARY-MWAD-PATH-47)
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
sys.path.append(str(ROOT / 'tests'))
import mesh_geometry  # noqa: E402
from player_hull import MAXS, MINS, STEP_HEIGHT  # noqa: E402
from test_room_plates import curbed_deck  # noqa: E402
from test_vivec_room_contacts import pylon_top  # noqa: E402

ROOF = {'roof_collision_beyond': STEP_HEIGHT}
BRIDGE = 'meshes/x/ex_dwrv_bridge10.nif'
CENTRIFUGE = 'ri0affe0bf72'     # Arkngthand, Hall of Centrifuge
BRIDGE_REF = 468519


def box_in_pieces(pieces, floor, n=5, depth=2.):
    """True when a point of an N x N x N grid in the standing box over the floor point FLOOR (converter units), from a
    step over it up to the box's height, lies more than DEPTH inside a piece: the piece takes room the player stands in
    there (under a step he steps up onto it). DEPTH 2: the rule's own allowance (room_roof.ROOF_DEPTH, the converter's
    split tolerance)."""
    lo = np.array([floor[0] + MINS[0], floor[1] + MINS[1], floor[2] + STEP_HEIGHT])
    hi = np.array([floor[0] + MAXS[0], floor[1] + MAXS[1], floor[2] + MAXS[2] - MINS[2]])
    q = np.array(np.meshgrid(*(np.linspace(lo[i], hi[i], n) for i in range(3)), indexing='ij')).reshape(3, -1).T
    for _, hull, _, _ in pieces:
        if hull is not None and ((q @ hull.equations[:, :3].T + hull.equations[:, 3]) < -depth).all(axis=1).any():
            return True
    return False


def shape(pieces):
    """Each piece's triangle ids and error, for comparing two conversions."""
    return [(tuple(int(i) for i in ids), round(float(error), 6)) for _, _, ids, error in pieces]


def inside(pieces, point):
    return any(np.max(hull.equations[:, :3] @ point + hull.equations[:, 3]) < 0 for _, hull, _, _ in pieces)


def deck_floor():
    """Points on the curbed deck's walkable top (converter units: 64 wide between the curbs, from y -80 to 80, rising
    from z 0 to 16), the standing box clear of the curbs and of the deck's ends."""
    return [(x, y, (y + 80.) / 160. * 16.) for x in (-24., -12., 0., 12., 24.) for y in range(-72, 73, 8)]


class RoomRoofRule(unittest.TestCase):
    def test_the_rule_of_its_own_faces_leaves_pieces_over_the_deck_and_the_mesh_rule_makes_them_plates(self):
        v, f = curbed_deck()
        old = mesh_geometry.collision_pieces(v, f, ROOF)
        over = [p for p in deck_floor() if box_in_pieces(old[0], p)]
        self.assertGreater(len(over), 20, 'judged by their own faces, pieces still stand over the deck (the old rule)')
        import room_roof
        new = room_roof.collision_pieces_roof(v, f, ROOF)
        self.assertEqual([p for p in deck_floor() if box_in_pieces(new[0], p)], [],
                         'judged against every floor of the mesh, no piece takes the room over the deck')
        self.assertTrue(all(inside(new[0], np.array([x, y, z - .1])) for x, y, z in deck_floor()),
                        'the deck is held (a plate 0.2 units to either side of its face)')
        self.assertIn('taking the standing room over a floor of the mesh', new[2])
        # the plates the rule made come last and take exact standing bevels, as the old rule's plates
        self.assertTrue(new[1] is True or len(new[0]) - 1 in new[1])
        self.assertEqual([(own > STEP_HEIGHT, taken > 0) for own, taken in
                          room_roof.piece_verdicts(v, f, new[0], STEP_HEIGHT) if own > STEP_HEIGHT or taken], [])

    def test_the_old_rule_s_pieces_stay_plates(self):
        # the pylon top (ROOM-PYLON-ROOF-48): its floor in one piece with a wall, 16 units over the floor
        import room_roof
        v, f = pylon_top()
        old = mesh_geometry.collision_pieces(v, f, ROOF)
        new = room_roof.collision_pieces_roof(v, f, ROOF)
        self.assertEqual(shape(new[0]), shape(old[0]))
        self.assertEqual(new[1], old[1])
        feet = np.array([0., -400., 80.42])
        self.assertFalse(inside(new[0], feet))
        self.assertIn('standing more than 8.5 units over a walkable face of their own', new[2])

    def test_without_the_profile_the_pieces_are_as_before(self):
        import room_roof
        for v, f in (curbed_deck(), pylon_top()):
            before = mesh_geometry.collision_pieces(v, f, {})
            now = room_roof.collision_pieces_roof(v, f, {})
            self.assertEqual(shape(now[0]), shape(before[0]))
            self.assertEqual(now[1:], before[1:])

    def test_the_converter_is_left_as_it_was(self):
        # the swap lasts for the call only: the shared converter's own rule is back after it
        import room_roof
        v, f = curbed_deck()
        saved = mesh_geometry.roof_plates
        room_roof.collision_pieces_roof(v, f, ROOF)
        self.assertIs(mesh_geometry.roof_plates, saved)
        task = (0, {'source': 'synthetic'}, ROOF, None, [])
        seen = []
        room_roof._run_with_roof(task, lambda t: seen.append(mesh_geometry.roof_plates))
        self.assertEqual(seen, [room_roof.roof_pieces])
        self.assertIs(mesh_geometry.roof_plates, saved)
        with self.assertRaisesRegex(ValueError, 'without roof_collision_beyond'):
            room_roof._run_with_roof((0, {'source': 'synthetic'}, {}, None, []), lambda t: None)

    def test_standing_room_is_the_authored_triangles(self):
        # a floor point under a low slab has no standing room; one in the open has
        import room_roof
        floor = np.array([[[-64, -64, 0], [64, -64, 0], [64, 64, 0]], [[-64, -64, 0], [64, 64, 0], [-64, 64, 0]]], float)
        slab = np.array([[[-64, -64, 20], [0, -64, 20], [0, 64, 20]], [[-64, -64, 20], [0, 64, 20], [-64, 64, 20]]],
                        float)
        tris = np.concatenate([floor, slab])
        free = room_roof.standing_room(tris, np.array([[-32., 0., 0.], [32., 0., 0.], [6., 0., 0.], [8., 0., 0.]]),
                                       STEP_HEIGHT)
        # x 6: the box (7.32 to either side) reaches under the slab's edge at x 0; x 8 clears it
        self.assertEqual(free.tolist(), [False, True, False, True])
        # the slab 20 over the floor is in the box from a step up; a lip 6 over it is not (the player steps onto it)
        lip = slab.copy()
        lip[:, :, 2] = 6.
        self.assertEqual(room_roof.standing_room(np.concatenate([floor, lip]), np.array([[-32., 0., 0.]]),
                                                 STEP_HEIGHT).tolist(), [True])


class RoomRoofKind(unittest.TestCase):
    def test_the_kind(self):
        import room_roof
        self.assertEqual(room_roof.unit_kind(ROOF, 'mesh'), 'mesh-roof')
        self.assertEqual(room_roof.unit_kind({}, 'mesh'), 'mesh')
        self.assertEqual(room_roof.unit_kind({'hollow_collision': True}, 'mesh'), 'mesh')
        self.assertEqual(room_roof.unit_kind(ROOF, 'mesh-method2'), 'mesh-method2')
        self.assertEqual(room_roof.unit_kind(ROOF, 'mesh-extent'), 'mesh-extent')

    def test_the_kind_refuses_a_floor_room_profile(self):
        # its worker runs the converter's own collision_pieces, not the floor-room rule's: a profile with both rules
        # would be keyed with floor_room and built without it
        from chim.units import FLOOR_ROOM_BLIND, run_units
        self.assertIn('mesh-roof', FLOOR_ROOM_BLIND)
        item = ('key', (0, {'source': 'meshes/x/ex_both.nif'}, dict(ROOF, floor_room=STEP_HEIGHT), None, []))
        with self.assertRaises(ValueError):
            run_units('mesh-roof', [item], lambda task: None, 1, None)

    def test_the_default_kinds_hold_none_of_it(self):
        from chim.units import CODE_ENTRIES, unit_code_key
        for kind in CODE_ENTRIES:
            if kind == 'mesh-roof':
                continue
            with self.subTest(kind=kind):
                key = unit_code_key(kind)
                self.assertFalse(key['uncertain'])
                self.assertNotIn('tools/room_roof.py', key['files'])

    def test_its_own_kind_holds_it_and_what_it_runs(self):
        from chim.units import unit_code_key
        key = unit_code_key('mesh-roof')
        self.assertFalse(key['uncertain'])
        units = key['units']['tools/room_roof.py']
        for name in ('mesh_unit_roof', '_run_with_roof', 'roof_pieces', 'piece_verdicts', 'standing_room',
                     'standing_taken', 'taken_depth', 'room_box', 'unit_kind'):
            self.assertIn(name, units, name)
        for name in ('box_meets', 'floor_points', 'triangle_points', 'walkable_faces'):
            self.assertIn(name, key['units']['tools/floor_room.py'], name)
        for name in ('collision_pieces', 'piece_roof', 'shell_collision_parts', 'roof_plates'):
            self.assertIn(name, key['units']['tools/mesh_geometry.py'], name)
        self.assertNotEqual(key['digest'], unit_code_key('mesh')['digest'])

    def test_the_rule_runs_only_code_its_key_holds(self):
        # the rule traced on the curbed deck in a fresh process (a code object reports once per process): a function
        # outside the key's reach would make run_units store nothing (a key gap)
        import subprocess
        if not hasattr(sys, 'monitoring'):
            self.skipTest('no sys.monitoring (Python before 3.12)')
        script = '\n'.join((
            'import json, sys',
            'sys.path[:0] = %r' % [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')],
            'import code_key',
            'import mesh_geometry as mg',
            'import room_roof',
            'from chim.units import unit_code_key',
            'from player_hull import STEP_HEIGHT',
            'from test_room_plates import curbed_deck',
            'v, f = curbed_deck()',
            "profile = {'roof_collision_beyond': STEP_HEIGHT}",
            'tracer = code_key.Tracer()',
            'tracer.begin()',
            "out = room_roof._run_with_roof((0, {'source': 'deck'}, profile, None, []),",
            '                               lambda task: mg.collision_pieces(v, f, task[2]))',
            'tracer.end()',
            'ran = tracer.take()',
            'tracer.close()',
            "print(json.dumps({'note': out[2], 'ran': len(ran or ()),",
            "                  'gaps': code_key.uncovered(ran or [], unit_code_key('mesh-roof'))}))"))
        out = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True, text=True, timeout=600)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        result = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertIn('taking the standing room', result['note'])
        self.assertGreater(result['ran'], 10)
        self.assertEqual(result['gaps'], [])

    def test_the_rooms_stage_runs_its_units(self):
        text = (ROOT / 'tools/chim/interior.py').read_text(encoding='utf-8')
        body = text[text.index('def room_input('):text.index('\ndef ', text.index('def room_input('))]
        for text in ('room_roof.unit_kind(profile, surface_extent.unit_kind(profile))',
                     'room_roof.run_mesh_units(items, mesh_unit, jobs, cache)'):
            self.assertTrue(text in body, 'chim.interior.room_input runs %s' % text)
        self.assertFalse('surface_extent.run_mesh_units(' in body, 'room_input runs every mesh through room_roof')

    def test_run_mesh_units_puts_the_roof_meshes_on_their_kind_in_order(self):
        import chim.units
        import room_roof
        import surface_extent
        calls = []

        def fake_units(kind, items, worker, jobs, cache, soft=None):
            calls.append(('units', kind, worker, [task[1]['source'] for _, task in items]))
            return ['%s:%s' % (kind, task[1]['source']) for _, task in items]

        def fake_extent(items, worker, jobs, cache, kind='mesh'):
            calls.append(('extent', kind, worker, [task[1]['source'] for _, task in items]))
            return ['plain:%s' % task[1]['source'] for _, task in items]
        items = [('a', (0, {'source': 'a'}, {}, None, [])), ('b', (1, {'source': 'b'}, dict(ROOF), None, [])),
                 ('c', (2, {'source': 'c'}, {'ratio': .5}, None, [])), ('d', (3, {'source': 'd'}, dict(ROOF), None, []))]
        saved = chim.units.run_units, surface_extent.run_mesh_units
        chim.units.run_units, surface_extent.run_mesh_units = fake_units, fake_extent
        try:
            out = room_roof.run_mesh_units(items, 'WORKER', 1, None)
            plain = room_roof.run_mesh_units([items[0], items[2]], 'WORKER', 1, None)
        finally:
            chim.units.run_units, surface_extent.run_mesh_units = saved
        self.assertEqual(out, ['plain:a', 'mesh-roof:b', 'plain:c', 'mesh-roof:d'])
        self.assertEqual(calls[:2], [('extent', 'mesh', 'WORKER', ['a', 'c']),
                                     ('units', 'mesh-roof', room_roof.mesh_unit_roof, ['b', 'd'])])
        self.assertEqual(plain, ['plain:a', 'plain:c'])
        self.assertEqual(calls[2:], [('extent', 'mesh', 'WORKER', ['a', 'c'])])


def bridge_export():
    """The Dwemer bridge's model and authored collision (v, f) from the Hall of Centrifuge's room export of the build
    run AW_LOCALROUTE_ROOM names, with the room's index."""
    from mwad.scene import read_asset, unpack_geometry
    folder = Path(os.environ['AW_LOCALROUTE_ROOM']) / 'chim-room-batches/scene/area-work' / CENTRIFUGE / 'source'
    index = json.loads((folder / 'scenery-index.json').read_text(encoding='utf-8'))
    mi = next(i for i, m in enumerate(index['models']) if m['source'].replace(chr(92), '/').casefold() == BRIDGE)
    model = index['models'][mi]
    with (folder / 'scenery.mwpak').open('rb') as stream:
        v, f, _ = unpack_geometry(read_asset(stream, model['collision']))
    return folder, index, mi, model, np.array(v, float), np.array(f)


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room export)')
class HallOfCentrifugeBridgeRoof(unittest.TestCase):
    """The Dwemer bridge with its row of config/collision-room-plates.json taken out and the room roof rule's profile
    (as config/collision-room-roof.json would give a listed mesh, prepare_area.interior_visual_profile). Judged by
    their own faces, two pieces without a walkable face of their own (the underside, a side and a curb's end face)
    stood over the deck at the bridge's end, 14.9 and 24.4 units, and the box coming up the ramp in the Hall of
    Centrifuge (map ri0affe0bf72) stood on them, 16 units over the deck."""

    def profile(self, source):
        from chim.interior import room_plate_meshes, room_plates
        plates = frozenset(room_plate_meshes()) - {BRIDGE}
        profile = room_plates(source, dict(ROOF), plates)
        self.assertNotIn('hollow_collision', profile)
        return profile

    def test_no_piece_takes_the_room_over_the_bridge_deck(self):
        import room_roof
        from floor_room import floor_points
        _, _, _, model, v, f = bridge_export()
        self.assertEqual(model['collision'].get('source'), 'NIF RootCollisionNode')
        profile = self.profile(model['source'])
        tris = v[f[:, :3], :3] * .25
        points = floor_points(tris)
        floor = points[room_roof.standing_room(tris, points, STEP_HEIGHT)]
        old = mesh_geometry.collision_pieces(v, f, profile)
        over = [p for p in floor if box_in_pieces(old[0], p)]
        self.assertGreater(len(over), 20, 'judged by their own faces, pieces stand over the deck (the old rule)')
        # on the deck's lower half (its mesh frame: the deck from its end at y -64 rises to y 0, where the two pieces
        # end; the box reaches 7.12 beyond), down to the bridge's end
        self.assertLess(max(p[1] for p in over), 8., over)
        self.assertLess(min(p[1] for p in over), -56., over)
        new = room_roof.collision_pieces_roof(v, f, profile)
        self.assertEqual([tuple(np.round(p, 1)) for p in floor if box_in_pieces(new[0], p)], [])
        self.assertEqual(len(new[0]) - len(old[0]), 3, 'two more pieces made plates (three plates in their place)')

    def test_the_box_stands_on_the_deck_where_the_ramp_meets_it(self):
        # the bridge's piece table as the room converts it (chim.placed.variant_unit_placed, the room's settings) put in
        # place of the build's in the room as the engine traces it (chim.placed_clip.RoomTableScene), the standing box
        # dropped at local x -250, y 659 to 661: on the deck, not on the pieces over it
        import mesh_geometry as mg
        import room_roof
        from chim import placed as P
        from chim.build import model_exact_bevels
        from chim.cut import source_ref
        from chim.placed_clip import PlacedTable, RoomTableScene, table_pieces
        from chim.room_records import installed_room
        from prepare_mesh_bsp import _prepare_model
        folder, index, mi, model, _, _ = bridge_export()
        profile = self.profile(model['source'])
        build = Path(os.environ['AW_LOCALROUTE_ROOM'])
        ref = next(r for r in index['references'] if r['number'] == BRIDGE_REF)
        shas = [t.get('sha256') for t in index['textures']]

        def table(rule):
            saved = mg.roof_plates
            mg.roof_plates = rule
            try:
                prepared = _prepare_model((mi, model, profile, folder / 'scenery.mwpak', index['textures']))[1]
            finally:
                mg.roof_plates = saved
            task = {'ref': ref, 'data': prepared, 'texsize': profile.get('texture_size', 64), 'centre': [0.0, 0.0],
                    'model': model, 'texture_shas': shas, 'exact': model_exact_bevels(prepared[4]), 'hollow': False,
                    'qbsp': None, 'collision_cache': None, 'hull_patch': True, 'weld': 'base', 'uv_scroll': 'off',
                    'keep_chain': False, 'placed': True}
            return table_pieces(bytes(P.variant_unit_placed(task)['lumps'][4]))
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp) / 'id1'
            (id1 / 'maps').mkdir(parents=True)
            source = build / 'image/boot/id1/maps' / (CENTRIFUGE + '.chim')
            if not source.is_file():
                self.skipTest('%s holds no room map %s' % (build, CENTRIFUGE))
            (id1 / 'maps' / source.name).symlink_to(source)
            (id1 / 'chimi').symlink_to(build / 'chim-interiors/chimi')
            scene = RoomTableScene(id1 / 'maps' / source.name, hull=1)
            room = installed_room(id1 / 'maps' / source.name)
            at = next(k for k, p in enumerate(room['placements']) if source_ref(p['ref']) == BRIDGE_REF)
            place, keep = room['placements'][at], scene.places[at]
            stood = {}
            for name, rule in (('old', mg.roof_plates), ('new', room_roof.roof_pieces)):
                scene.places[at] = (PlacedTable(table(rule), place['angles'], place['origin'], MINS, MAXS), keep[1])
                for y in (659., 660., 661.):
                    hit = scene.trace((-250., y, 460.), (-250., y, 280.))
                    self.assertEqual(str(hit['reference']), str(BRIDGE_REF))
                    stood[(name, y)] = 460. + (280. - 460.) * hit['fraction']
            scene.places[at] = keep
        report = ', '.join('%s y %.0f: %.2f' % (n, y, z) for (n, y), z in sorted(stood.items()))
        # the authored deck there lies 368 to 370 (the bridge's origin z 368, its deck rising from its end), so the box's
        # middle stands 384.6 to 386.6 on it (the box's half height 16.625 over it); the old pieces held it over 400
        for y in (659., 660., 661.):
            self.assertGreater(stood[('old', y)], 400., report)
            self.assertGreater(stood[('new', y)], 384.5, report)
            self.assertLess(stood[('new', y)], 386.6, report)
        print('box middle at local x -250 (map %s): %s' % (CENTRIFUGE, report))


if __name__ == '__main__':
    unittest.main()
