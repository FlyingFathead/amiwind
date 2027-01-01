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
(ex_dwrv_bridge10, on the table since the rule finds the way over it, off config/collision-room-plates.json) and the
other meshes of the room roof survey are measured on a build's room export (HallOfCentrifugeBridgeRoof and
SurveyedRoofMeshes, skipped unless AW_LOCALROUTE_ROOM names a build run folder):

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
from test_room_plates import curbed_deck, export_collision  # noqa: E402
from test_vivec_room_contacts import pylon_top  # noqa: E402

ROOF = {'roof_collision_beyond': STEP_HEIGHT}
BRIDGE = 'meshes/x/ex_dwrv_bridge10.nif'
CENTRIFUGE = 'ri0affe0bf72'     # Arkngthand, Hall of Centrifuge
BRIDGE_REF = 468519
# the meshes the room roof survey listed (ROOM-X-MESH-ROOF-SURVEY-48, config/collision-room-roof.json listed_v0_0_76),
# each with one room whose export the measure reads (any room's export holds the same mesh): its placements, by room
# (map id, interior; base game unless named), reference and local origin
SURVEYED = (
    # Indoranyon ri695b1f4224 334833 (-272.99, -582.1, -163.7), 334894 (72.99, -576.09, -224.0); Mount Kand, Cavern
    # ria735e7fab5 452539 (975.98, 2325.56, 2888.0), 452541 (976.69, 2455.1, 2896.0)
    ('meshes/x/ex_strongruin_fort05.nif', 'ri695b1f4224'),
    # Arkngthand, Hall of Centrifuge ri0affe0bf72 468455 (-200, 920, 336); Arkngthand, Deep Ore Passage ri5f636a860d
    # 468363, 468365; Nchuleft ri137ca090c5 207564, 207593; Arkngthand, Heaven's Gallery ri2d25b87a5a 468578; Mzuleft
    # ri69bb2e066a 221744, 221880, 221881
    ('meshes/x/ex_dwrv_bridge00.nif', CENTRIFUGE),
    # ten Daedric shrine rooms each (Ald Daedroth, Right Wing ri105f1ea478 298947 and 298950 among them)
    ('meshes/x/ex_dae_molagbal.nif', 'ri105f1ea478'),
    ('meshes/x/ex_dae_mehrunesdagon.nif', 'ri105f1ea478'),
    # Norenen-dur, Citadel of Myn Dhrur ri752f0df4c9 4213522; The Teeth that Gnash rie12f4fa74a 4213890; Maelkashishi
    # ri05921b602d 387033; Mortrag Glacier (Bloodmoon): Huntsman's Hall ri12218fbc53 8420103, 8420104, Outer Ring
    # ri47f9bedf0f 8420400, 8420449, 8420511, Inner Ring rid7af67aedf 8420190, 8420249, 8420269
    ('meshes/x/ex_dae_pillar_03.nif', 'ri752f0df4c9'),
    # Ald Daedroth, Left Wing ri2989f4294a 298851; Norenen-dur, Basilica of Divine Whispers ri6b1b32a74e 4213181;
    # Shrine of Azura riee0bbf4097 330813
    ('meshes/x/ex_dae_azura.nif', 'riee0bbf4097'),
    # Beran Ancestral Tomb ridf1e96de67 282586 to 282731 (9)
    ('meshes/x/ex_redwall_b_01.nif', 'ridf1e96de67'),
    # Berandas, Underground ri8c254946a1 334643, 334644, 334675; Mausur Caverns ri2a2f4f4d72 334285
    ('meshes/x/terrain_volcano.nif', 'ri8c254946a1'),
    # Vivec, Telvanni Plaza vti007 467255 (233.41, -250.83, -192.0)
    ('meshes/x/ex_vivec_h_15.nif', 'vti007'),
    # Arkngthand, Hall of Centrifuge ri0affe0bf72 468488, 468492, 468493, 468519 (-200, 728, 368); Heaven's Gallery
    # ri2d25b87a5a 468579 to 468581; Deep Ore Passage ri5f636a860d 468362, 468364, 468426
    (BRIDGE, CENTRIFUGE),
)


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


def boxes_in_pieces(pieces, floor, n=5, depth=2.):
    """box_in_pieces for every point of the array FLOOR at once (a bool per point); a piece tests only the points
    whose box reaches its bounds."""
    floor = np.asarray(floor, float)
    g = np.array(np.meshgrid(*(np.linspace(0., 1., n),) * 3, indexing='ij')).reshape(3, -1).T
    lo = np.array([MINS[0], MINS[1], STEP_HEIGHT])
    hi = np.array([MAXS[0], MAXS[1], MAXS[2] - MINS[2]])
    grid = lo + g * (hi - lo)
    out = np.zeros(len(floor), bool)
    for _, hull, _, _ in pieces:
        if hull is None:
            continue
        corners = hull.points[hull.vertices]
        near = np.flatnonzero(~out & (floor + hi > corners.min(axis=0) + depth).all(axis=1)
                              & (floor + lo < corners.max(axis=0) - depth).all(axis=1))
        if len(near):
            q = (floor[near, None, :] + grid[None]).reshape(-1, 3)
            inside = ((q @ hull.equations[:, :3].T + hull.equations[:, 3]) < -depth).all(axis=1)
            out[near[inside.reshape(len(near), -1).any(axis=1)]] = True
    return out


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


class RoomRoofListing(unittest.TestCase):
    """The meshes the room roof survey listed (ROOM-X-MESH-ROOF-SURVEY-48): each takes the rule in a room (the profile
    config/collision-room-roof.json gives a listed mesh, its own unit kind), none is left on the not-listed list or
    collides as plates instead."""

    def test_the_surveyed_meshes_are_listed_and_take_the_rule(self):
        import room_roof
        from chim.interior import room_plate_meshes
        from prepare_area import interior_visual_profile, room_roof_meshes
        doc = json.loads((ROOT / 'config/collision-room-roof.json').read_text(encoding='utf-8'))
        for mesh, _ in SURVEYED:
            with self.subTest(mesh=mesh):
                self.assertIn(mesh, room_roof_meshes())
                self.assertIn(mesh, doc['listed_v0_0_76']['rows'])
                self.assertNotIn(mesh, doc['measured_not_listed']['meshes'])
                self.assertNotIn(mesh, room_plate_meshes())
                self.assertEqual(interior_visual_profile(mesh), ROOF)
                self.assertEqual(room_roof.unit_kind(interior_visual_profile(mesh)), room_roof.UNIT_KIND)
        self.assertEqual(sorted(doc['listed_v0_0_76']['rows']), sorted(m for m, _ in SURVEYED))

    def test_the_array_form_agrees_with_box_in_pieces(self):
        v, f = curbed_deck()
        pieces = mesh_geometry.collision_pieces(v, f, ROOF)[0]
        floor = deck_floor() + [(x, y, z + 6.) for x, y, z in deck_floor()[::3]]
        self.assertEqual(boxes_in_pieces(pieces, floor).tolist(), [box_in_pieces(pieces, p) for p in floor])
        self.assertTrue(boxes_in_pieces(pieces, floor).any())


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room export)')
class SurveyedRoofMeshes(unittest.TestCase):
    """Each listed mesh's authored collision from a room export of the build AW_LOCALROUTE_ROOM names, converted as the
    CHIM rooms stage converts it (chim.interior.room_input: the export's profile, prepare_area.interior_visual_profile,
    else the room default prepare_mesh_bsp.rock_profile; the room roof rule's unit when the profile has it): the floor
    points of its walkable authored triangles where they leave the standing box room (floor_room.floor_points,
    room_roof.standing_room; the model at scale 1, as the converter judges it) whose box from a step over the floor to
    its height has a piece more than 2 units inside. Measured on v0.0.76-dev2's exports: as built fort05 4,422 of
    21,495, bridge00 4,081 of 12,694, molagbal 267 of 2,594, mehrunesdagon 143 of 1,571, pillar_03 191 of 427, azura
    48 of 398, redwall_b_01 10 of 176, volcano 2,407 of 14,367, vivec_h_15 132 of 25,959, bridge10 1,181 of 3,814;
    listed, none. (The survey's
    numbers in the rooms, as the engine traces them, are the rows of listed_v0_0_76.)"""

    def test_the_listing_takes_the_pieces_off_their_floors(self):
        import room_roof
        from floor_room import floor_points
        from prepare_area import interior_visual_profile
        for mesh, room in SURVEYED:
            with self.subTest(mesh=mesh):
                v, f, source, collision, rock = export_collision(room, mesh)
                self.assertEqual(collision, 'NIF RootCollisionNode')
                tris = v[f[:, :3], :3] * .25
                points = floor_points(tris)
                floor = points[room_roof.standing_room(tris, points, STEP_HEIGHT)]
                built = mesh_geometry.collision_pieces(v, f, dict(rock))[0]
                profile = interior_visual_profile(mesh) or dict(rock)
                convert = room_roof.collision_pieces_roof if room_roof.unit_kind(profile) == room_roof.UNIT_KIND \
                    else mesh_geometry.collision_pieces
                listed = convert(v, f, profile)[0]
                before, after = int(boxes_in_pieces(built, floor).sum()), int(boxes_in_pieces(listed, floor).sum())
                self.assertGreaterEqual(before, 10, 'as built, pieces take the room over the floor')
                self.assertEqual(after, 0, '%s: %d of %d floor points still taken' % (mesh, after, len(floor)))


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


def table_rows(pieces):
    """A piece table's pieces (chim.placed_clip.table_pieces) to compare: their planes and corners to a hundredth"""
    return sorted((tuple(round(v, 2) for plane in planes for v in plane),
                   tuple(round(v, 2) for corner in corners for v in corner)) for planes, corners, _, _ in pieces)


def bridge_table(rule, profile):
    """The bridge's piece table as the room converts it (chim.placed.variant_unit_placed with the room's settings, the
    placement of BRIDGE_REF), its convex pieces made plates by RULE in mesh_geometry.roof_plates's place"""
    import mesh_geometry as mg
    from chim import placed as P
    from chim.build import model_exact_bevels
    from chim.placed_clip import table_pieces
    from prepare_mesh_bsp import _prepare_model
    folder, index, mi, model, _, _ = bridge_export()
    ref = next(r for r in index['references'] if r['number'] == BRIDGE_REF)
    saved = mg.roof_plates
    mg.roof_plates = rule
    try:
        prepared = _prepare_model((mi, model, profile, folder / 'scenery.mwpak', index['textures']))[1]
    finally:
        mg.roof_plates = saved
    task = {'ref': ref, 'data': prepared, 'texsize': profile.get('texture_size', 64), 'centre': [0.0, 0.0],
            'model': model, 'texture_shas': [t.get('sha256') for t in index['textures']],
            'exact': model_exact_bevels(prepared[4]), 'hollow': False, 'qbsp': None, 'collision_cache': None,
            'hull_patch': True, 'weld': 'base', 'uv_scroll': 'off', 'keep_chain': False, 'placed': True}
    return table_pieces(bytes(P.variant_unit_placed(task)['lumps'][4]))


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room export)')
class HallOfCentrifugeBridgeRoof(unittest.TestCase):
    """The Dwemer bridge with the profile config/collision-room-roof.json gives it (prepare_area.interior_visual_profile)
    and no row of config/collision-room-plates.json. Judged by their own faces, two pieces without a walkable face of
    their own (the underside, a side and a curb's end face) stood over the deck at the bridge's end, 14.9 and 24.4
    units, and the box coming up the ramp in the Hall of Centrifuge (map ri0affe0bf72) stood on them, 16 units over the
    deck."""

    def profile(self, source):
        from chim.interior import room_plate_meshes, room_plates
        from prepare_area import interior_visual_profile
        listed = interior_visual_profile(source.replace(chr(92), '/').casefold())
        self.assertEqual(listed, ROOF, 'the bridge is on the room roof table')
        profile = room_plates(source, dict(listed), room_plate_meshes())
        self.assertNotIn('hollow_collision', profile, 'the bridge is off the room plates table')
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
        from chim.cut import source_ref
        from chim.placed_clip import PlacedTable, RoomTableScene
        from chim.room_records import installed_room
        _, _, _, model, _, _ = bridge_export()
        profile = self.profile(model['source'])
        build = Path(os.environ['AW_LOCALROUTE_ROOM'])

        def table(rule):
            return bridge_table(rule, profile)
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

    def test_the_route_from_the_ramp_finds_the_door_beyond_the_bridge(self):
        # the engine's local route planner (aw_localroute.c, test_local_route_world.Planner, plans one after the other
        # as the LOCAL stage makes them) over the room as the engine traces it (RoomTableScene), the bridge's four
        # placements here (one store model) as the build has them, by the rule judged on the pieces' own faces, and by
        # the rule against the whole mesh: from where the v0.0.76-dev2 walk stopped on the ramp (ex_dwrv_wall40,
        # reference 468521) to the load door beyond the bridge (door_dwrv_load00, reference 369589: the middle of its use
        # box, the box's middle over its bottom), within a door's stop (aw_interact.c). The ramp as the tree converts it
        # (its room plates, config/collision-room-plates.json; tests/test_local_route_walk.py tree_tables) or by the
        # convex conversion it had without them (its top 1.2 to 6.5 under its authored triangles, so the step onto the
        # deck is 8.52 to 10.89, past the step move's 8.5; ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76), made here from the
        # room's export. Up to v0.0.76-dev3 the planner found the way over that ramp's lip, which the walk then refused
        # (LOCALROUTE-LIP-BETWEEN-POINTS-76).
        # The room as built: which ramp and which bridge it holds is read off its own piece tables, plane by plane. Every
        # build since v0.0.76 holds the ramp's plates and the bridge judged against the whole mesh, both as the tree
        # converts them, and its way is found; one before holds the convex ramp, and has none. A build with any other
        # ramp, or the plates beside another bridge, fails here: nothing says what its way should be. Until v0.0.79 this
        # took every build's own ramp for the convex one and asked that no way be found over it, in two of the four rows.
        import mesh_geometry as mg
        import room_roof
        from chim.cut import source_ref
        from chim.interior import room_hollow_bevels, room_settings
        from chim.placed_clip import PlacedTable, table_pieces
        from chim.room_records import installed_room
        from prepare_mesh_bsp import rock_profile
        from test_local_route_walk import RAMP, room_lump, tree_tables
        from test_local_route_world import DOOR_STOP, Planner, RoomWorld, build, flat, local
        stall = (-219.0, 656.0, 356.0)
        lo, hi = (-235.18170, 970.24778, 383.50476), (-166.18170, 977.97047, 436.50476)
        goal = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] - MINS[2])
        folder, index, _, model, _, _ = bridge_export()
        profile = self.profile(model['source'])
        tables, profiles = tree_tables(os.environ['AW_LOCALROUTE_ROOM'], CENTRIFUGE)
        self.assertTrue(profiles[RAMP[1]].get('hollow_collision'), 'the ramp is on the room plates table')
        wall = next(m for m in index['models'] if m['source'].replace(chr(92), '/').casefold() == RAMP[1])
        ramps = {'plates': table_pieces(tables[RAMP[0]]), 'convex': table_pieces(room_lump(
            folder, index, RAMP[1], next(r for r in index['references'] if r['number'] == RAMP[0]),
            rock_profile(wall['source'], wall['triangles']), room_hollow_bevels(room_settings(CENTRIFUGE))))}
        out, ends, stood = [], {}, {}
        with tempfile.TemporaryDirectory() as tmp:
            world = RoomWorld(os.environ['AW_LOCALROUTE_ROOM'], tmp, CENTRIFUGE)
            room = installed_room(world.map)
            places = room['placements']
            store = next(p['model'] for p in places if source_ref(p['ref']) == BRIDGE_REF)
            at = [k for k, p in enumerate(places) if p['model'] == store]
            self.assertEqual(sorted(source_ref(places[k]['ref']) for k in at), [468488, 468492, 468493, 468519])
            ramp = next(k for k, p in enumerate(places) if source_ref(p['ref']) == RAMP[0])
            keep = list(world.baked.places)
            lib = build(tmp)
            own = [row[2] for row in keep[ramp][0].pieces]
            holds = next((k for k in ramps if table_rows(own) == table_rows(ramps[k])), 'neither')
            deck = table_rows(bridge_table(room_roof.roof_pieces, profile))
            decks = [table_rows([row[2] for row in keep[k][0].pieces]) == deck for k in at]
            for name, rule, wall40 in (('as built', None, None), ('own faces', mg.roof_plates, 'plates'),
                                       ('whole mesh, the ramp convex', room_roof.roof_pieces, 'convex'),
                                       ('whole mesh', room_roof.roof_pieces, 'plates')):
                if rule is not None:
                    pieces = bridge_table(rule, profile)
                    for k in at:
                        world.baked.places[k] = (PlacedTable(pieces, places[k]['angles'], places[k]['origin'], MINS,
                                                             MAXS), keep[k][1])
                if wall40:
                    world.baked.places[ramp] = (PlacedTable(ramps[wall40], places[ramp]['angles'],
                                                            places[ramp]['origin'], MINS, MAXS), keep[ramp][1])
                planner = Planner(lib, world, out)
                planner.fmt = local
                # the stop's height was the convex ramp's (356.5); the plates hold the box 7 over it (363.5)
                start = (stall[0], stall[1], world.stand(stall[0], stall[1], stall[2] + 8))
                stood[name] = start[2]
                ok, end, _, way = planner.journey(start, goal, DOOR_STOP, name)
                ends[name] = (ok, flat(end, goal), [tuple(round(c) for c in p) for p in way])
                world.baked.places[:] = keep
        report = '\n'.join(out + ['%s: %s, ends %.1f from the door, by %s' % (n, 'found' if e[0] else 'no way', e[1],
                                                                                e[2]) for n, e in ends.items()])
        plates, convex = stood['whole mesh'], stood['whole mesh, the ramp convex']
        self.assertGreater(plates - convex, 4., stood)
        report += ('\nthe build\'s own ramp: %d pieces, the table of: %s; it holds the box at %.1f (plates %.1f, convex '
                   '%.1f); the bridge against the whole mesh in %d of its 4 places' % (
                       len(own), holds, stood['as built'], plates, convex, sum(decks)))
        print(report)
        self.assertIn(holds, ramps, report)
        self.assertAlmostEqual(stood['as built'], {'plates': plates, 'convex': convex}[holds], delta=.05, msg=report)
        if holds == 'plates':
            self.assertTrue(all(decks), report)
        self.assertEqual(ends['as built'][0], holds == 'plates', report)
        self.assertFalse(ends['own faces'][0], report)
        self.assertFalse(ends['whole mesh, the ramp convex'][0], report)
        self.assertTrue(ends['whole mesh'][0], report)
        self.assertLessEqual(ends['whole mesh'][1], DOOR_STOP + .01, report)


if __name__ == '__main__':
    unittest.main()
