# SPDX-License-Identifier: GPL-3.0-only
"""The room plates rule (tools/chim/interior.py room_plates, config/collision-room-plates.json;
FIRST-KILL-SPHERES-STILL-BLOCK-72).

The way out of the Heart's cavern and out of Akulakhan's Chamber runs through the Dwemer entrance (ex_dwrv_enter00)
placed around the sphere and around the revolving drum. The CHIM rooms converted its collision into convex pieces, and
a convex piece is split only where a source triangle's centre lies inside its hull: the triangles of a shell (a passage,
a socket, an arch) lie on the boundary of their own hull, so the hull fills the passage the triangles leave open.
Morrowind collides with the triangles themselves. A listed mesh placed in a room collides with the authored plates of
its triangles, as the room's own meshes/i/ meshes do.

The shape here is a synthetic passage (floor, two walls, a pitched roof, open at both ends, one connected component):
the standing box walked along it is inside the convex conversion everywhere, and free of the plates everywhere.

A bridge's deck between raised curbs is the same fault on a floor: the hull of the deck and the curbs fills the channel
between them. A synthetic curbed deck shows the rule. The Dwemer bridge (ex_dwrv_bridge10), whose pieces stood up to
29.5 units over its deck so that in Arkngthand's Hall of Centrifuge the ramp up onto it met a wall, was listed here
first; the room roof rule judged against the whole mesh finds the same way over it with a third of the model, so it is
on the room roof table instead (tests/test_room_roof.py HallOfCentrifugeBridgeRoof) and no longer here.

Two meshes of the room roof survey (ROOM-X-MESH-ROOF-SURVEY-48) are listed, each measured on a build's room export
(SurveyedMeshes, skipped unless AW_LOCALROUTE_ROOM names a build run folder, as test_local_route_world.HallOfFyrDrop):

  AW_LOCALROUTE_ROOM=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_room_plates.py

The Dwemer ruin (ex_dwrv_ruin00), whose convex pieces leave most of its
floor without a piece under it, so the standing box falls through it in Arkngthand and Mudan Grotto, and the rope
bridge (ex_ropebridge_01), whose pieces cover its deck, so none of the deck is the top of a piece.

The ramp up to the Dwemer bridge in Arkngthand's Hall of Centrifuge (ex_dwrv_wall40, a wall section placed turned at
scale 2) is listed (ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76): its convex conversion held the box up to 2.3 units under the
ramp's authored top where the ramp meets the bridge, so the step onto the bridge's deck was past the step move's 8.5
(CentrifugeRampTop, skipped the same way; the walk itself: tests/test_local_route_walk.py).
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
import mesh_geometry  # noqa: E402
from chim.interior import room_plate_meshes, room_plates  # noqa: E402
from player_hull import MAXS, MINS, STEP_HEIGHT  # noqa: E402

ENTRANCE = 'meshes/x/ex_dwrv_enter00.nif'
BRIDGE = 'meshes/x/ex_dwrv_bridge10.nif'
RUIN = 'meshes/x/ex_dwrv_ruin00.nif'
ROPE_BRIDGE = 'meshes/x/ex_ropebridge_01.nif'
RAMP = 'meshes/x/ex_dwrv_wall40.nif'
RAMP_REF = 468521               # its only placement: the Hall of Centrifuge, origin local -248 564 316
CENTRIFUGE = 'ri0affe0bf72'     # Arkngthand, Hall of Centrifuge
ZAINSIPILU = 'ri1ac3a85e8a'     # Zainsipilu


def passage(half_width=80., wall=160., apex=192., half_length=256.):
    """A passage along y (Morrowind units; the converter takes x 0.25): floor, two walls and a pitched roof, every
    face turned inward, open at both ends, one connected component."""
    w, h, a, l = half_width, wall, apex, half_length
    p = np.array([[-w, -l, 0], [w, -l, 0], [w, l, 0], [-w, l, 0],            # floor
                  [-w, -l, h], [w, -l, h], [w, l, h], [-w, l, h],            # wall tops (eaves)
                  [0, -l, a], [0, l, a]], float)                              # ridge
    v = np.column_stack([p, (p[:, 0] + p[:, 2]) / 64, (p[:, 1] + p[:, 2]) / 64])
    quads = [(0, 1, 2, 3),          # floor, up
             (0, 3, 7, 4),          # west wall, facing east (in)
             (1, 5, 6, 2),          # east wall, facing west (in)
             (4, 7, 9, 8),          # west roof slope, down and in
             (5, 8, 9, 6)]          # east roof slope, down and in
    f = []
    for a_, b, c, d in quads:
        f += [(a_, b, c, 0), (a_, c, d, 0)]
    return v, np.array(f, int)


def box_points(origin):
    """The standing box at ORIGIN (converter units): its corners, edge midpoints and centre."""
    lo, hi = np.asarray(origin) + MINS, np.asarray(origin) + MAXS
    axes = [np.linspace(lo[i], hi[i], 3) for i in range(3)]
    return np.array([[x, y, z] for x in axes[0] for y in axes[1] for z in axes[2]])


def blocked(pieces, origin, depth=.01):
    """True when a point of the standing box at ORIGIN lies more than DEPTH inside a collision piece."""
    q = box_points(origin)
    for _, hull, _, _ in pieces:
        if ((q @ hull.equations[:, :3].T + hull.equations[:, 3]) < -depth).all(axis=1).any():
            return True
    return False


def walk(pieces):
    """The standing box along the passage's middle, 1 unit over its floor: the positions it is blocked at."""
    stand = -MINS[2] + 1.
    return [y for y in range(-48, 49, 4) if blocked(pieces, (0., float(y), stand))]


def curbed_deck(rise=64., curb=128., width=256., half=320., wall=64., under=256.):
    """A bridge (Morrowind units; the converter takes x 0.25): a deck from y -HALF to +HALF whose top rises from z 0 to
    RISE, its underside UNDER below, and on either side a curb WALL wide standing CURB over the deck; each part a closed
    solid, every face outward, as an authored collision mesh."""
    w, points, faces = width / 2, [], []

    def solid(lo, hi, top):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        base = len(points)
        points.extend([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                       [x0, y0, z1], [x1, y0, z1], [x1, y1, z1 + top], [x0, y1, z1 + top]])
        for a, b, c, d in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            faces.extend([(base + a, base + b, base + c, 0), (base + a, base + c, base + d, 0)])
    solid((-w, -half, -under), (w, half, 0.), rise)
    solid((-w - wall, -half, -under), (-w, half, curb), rise)
    solid((w, -half, -under), (w + wall, half, curb), rise)
    p = np.array(points, float)
    return np.column_stack([p, p[:, 0] / 64, p[:, 1] / 64]), np.array(faces, int)


def roofs(v, f, pieces):
    """How far each piece's hull stands over a walkable face of its own source triangles (mesh_geometry.piece_roof,
    converter units)."""
    tris = v[f[:, :3], :3] * .25
    return [mesh_geometry.piece_roof(tris[np.asarray(ids, int)], hull) if hull is not None and len(ids) else 0.
            for _, hull, ids, _ in pieces]


def floors(v, f, pieces):
    """The walkable faces of the source triangles (normal z at least WALKABLE_Z, at least 2 square units; converter
    units) by what holds them: (held, covered, open), each [count, square units]. Held: a piece holds the point 0.1
    under the face's centre and none the point 0.5 over it (the face is a piece's top); covered: a piece holds the
    point over it; open: no piece holds either."""
    from player_hull import WALKABLE_Z
    tris = v[f[:, :3], :3] * .25
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    nz = np.where(area > 1e-9, n[:, 2] / np.maximum(2 * area, 1e-12), 0.)
    walk = (nz >= WALKABLE_Z) & (area >= 2.)
    centre, area = tris[walk].mean(axis=1), area[walk]
    under, over = np.zeros(len(centre), bool), np.zeros(len(centre), bool)
    for _, hull, _, _ in pieces:
        if hull is not None:
            eq = hull.equations
            under |= ((centre - (0., 0., .1)) @ eq[:, :3].T + eq[:, 3] <= 1e-3).all(axis=1)
            over |= ((centre + (0., 0., .5)) @ eq[:, :3].T + eq[:, 3] <= 1e-3).all(axis=1)
    return [[int(m.sum()), float(area[m].sum())] for m in (under & ~over, over, ~under & ~over)]


def export_collision(room, mesh):
    """The authored collision (vertices, faces) and the source path of MESH as the room export of ROOM holds it, read
    from the build run folder AW_LOCALROUTE_ROOM names, and the default profile the CHIM rooms stage gives it
    (prepare_mesh_bsp.rock_profile)."""
    from mwad.scene import read_asset, unpack_geometry
    from prepare_mesh_bsp import rock_profile
    folder = Path(os.environ['AW_LOCALROUTE_ROOM']) / 'chim-room-batches/scene/area-work' / room / 'source'
    index = json.loads((folder / 'scenery-index.json').read_text(encoding='utf-8'))
    model = next(m for m in index['models'] if m['source'].replace(chr(92), '/').casefold() == mesh)
    with (folder / 'scenery.mwpak').open('rb') as stream:
        v, f, _ = unpack_geometry(read_asset(stream, model['collision']))
    return (np.array(v, float), np.array(f), model['source'], model['collision'].get('source'),
            rock_profile(model['source'], model['triangles']))


class RoomPlates(unittest.TestCase):
    def test_the_convex_conversion_fills_a_passage_and_the_plates_keep_it_open(self):
        v, f = passage()
        built = mesh_geometry.collision_pieces(v, f, {}, stairs='on')[0]
        self.assertEqual(len(walk(built)), 25, 'the convex conversion fills the whole passage (the old behaviour)')
        profile = room_plates(ENTRANCE, {}, room_plate_meshes())
        self.assertTrue(profile.get('hollow_collision'))
        plates = mesh_geometry.collision_pieces(v, f, profile, stairs='on')[0]
        self.assertEqual(walk(plates), [], 'the standing box walks through the plates')
        # the plates are still there (each 0.2 units to either side of its surface): the box's bottom on the floor,
        # its centre in the east wall (x 20) and its top on the west roof slope (z 46.4 at x -4) each meet one
        self.assertTrue(blocked(plates, (0., 0., -MINS[2])), 'on the floor')
        self.assertTrue(blocked(plates, (20., 0., -MINS[2] + 1.)), 'in the east wall')
        self.assertTrue(blocked(plates, (-4., 0., 46.4 - MAXS[2])), 'in the roof')

    def test_the_convex_conversion_raises_a_curbed_deck_and_the_plates_keep_it(self):
        v, f = curbed_deck()
        built = roofs(v, f, mesh_geometry.collision_pieces(v, f, {})[0])
        self.assertGreater(max(built), STEP_HEIGHT, 'a convex piece stands more than a step over the deck it holds '
                                                    '(the old behaviour)')
        profile = room_plates(ROPE_BRIDGE, {}, room_plate_meshes())
        self.assertTrue(profile.get('hollow_collision'), 'the rope bridge is listed')
        plates = roofs(v, f, mesh_geometry.collision_pieces(v, f, profile)[0])
        self.assertLess(max(plates), .5, 'no plate stands over the deck (each is 0.2 units to either side of a face)')

    def test_the_dwemer_bridge_takes_the_room_roof_rule_instead(self):
        from prepare_area import interior_visual_profile, room_roof_meshes
        self.assertNotIn(BRIDGE, room_plate_meshes())
        self.assertNotIn('hollow_collision', room_plates(BRIDGE, {}, room_plate_meshes()))
        self.assertIn(BRIDGE, room_roof_meshes())
        self.assertEqual(interior_visual_profile(BRIDGE), {'roof_collision_beyond': STEP_HEIGHT})

    def test_the_table_lists_the_dwemer_entrance(self):
        meshes = room_plate_meshes()
        self.assertIn(ENTRANCE, meshes)
        doc = json.loads((ROOT / 'config/collision-room-plates.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['bug'], 'FIRST-KILL-SPHERES-STILL-BLOCK-72')
        for mesh, reason in doc['meshes'].items():
            with self.subTest(mesh=mesh):
                self.assertTrue(reason.strip(), 'every row says what was measured')

    def test_the_table_lists_the_surveyed_ruin_and_rope_bridge(self):
        meshes = room_plate_meshes()
        for mesh in (RUIN, ROPE_BRIDGE):
            with self.subTest(mesh=mesh):
                self.assertIn(mesh, meshes)
                self.assertEqual(room_plates(mesh, {}, meshes), {'hollow_collision': True})

    def test_the_table_lists_the_centrifuge_ramp(self):
        meshes = room_plate_meshes()
        self.assertIn(RAMP, meshes)
        self.assertEqual(room_plates(RAMP, {}, meshes), {'hollow_collision': True})
        doc = json.loads((ROOT / 'config/collision-room-plates.json').read_text(encoding='utf-8'))
        self.assertIn('468521', doc['meshes'][RAMP], 'the row names the placement it was measured on')

    def test_only_listed_meshes_change(self):
        meshes = frozenset({ENTRANCE})
        base = {'ratio': .1, 'texture_size': 64}
        self.assertEqual(room_plates('Meshes\\X\\Ex_Dwrv_Enter00.NIF', base, meshes),
                         dict(base, hollow_collision=True))
        self.assertEqual(base, {'ratio': .1, 'texture_size': 64}, 'the profile given is not changed in place')
        self.assertIs(room_plates('meshes/x/ex_dwrv_ruin00.nif', base, meshes), base)
        self.assertIs(room_plates('meshes/d/door_dwrv_main00.nif', base, meshes), base)
        none = {'collision_none': True}
        self.assertIs(room_plates(ENTRANCE, none, meshes), none)

    def test_a_bad_table_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'plates.json'
            for doc in ({'format': 'aw-collision-room-plates-2', 'meshes': {}},
                        {'format': 'aw-collision-room-plates-1', 'meshes': [ENTRANCE]},
                        {'format': 'aw-collision-room-plates-1', 'meshes': {'x/ex_dwrv_enter00': 'no path'}}):
                with self.subTest(doc=doc):
                    path.write_text(json.dumps(doc), encoding='utf-8')
                    with self.assertRaises(ValueError):
                        room_plate_meshes(path)

    def test_the_room_input_applies_it_after_the_room_defaults(self):
        text = (ROOT / 'tools/chim/interior.py').read_text(encoding='utf-8')
        body = text[text.index('def room_input('):]
        default = body.index("profiles.setdefault(model['source'], rock_profile(")
        rule = body.index("room_plates(model['source'], profiles[model['source']], plate_meshes)")
        recipes = body.index('room_visual_profiles(index')
        self.assertLess(default, rule)
        self.assertLess(rule, recipes)
        # the rule is the CHIM rooms stage's own: the room batches (prepare_area) and their unit keys are not touched
        self.assertNotIn('collision-room-plates', (ROOT / 'tools/prepare_area.py').read_text(encoding='utf-8'))


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room export)')
class SurveyedMeshes(unittest.TestCase):
    """Two meshes of the room roof survey as a build's room export holds them, converted with the profile the CHIM rooms
    stage gives them (the room default, then room_plates): every walkable face of their collision is a piece's top and
    no piece stands a step over it. Before they were listed, the ruin left 21 of its 48 walkable faces (22,341 of
    31,888 square units) with no piece at them and stood 8 pieces more than a step over its floor (the standing box
    fell through its floor at 480 to 1,054 points a room); the rope bridge held none of its 36 walkable faces as a top
    and stood 3 pieces more than a step over its deck (the box met a wall on 1,282 to 1,398 points of it)."""

    def check(self, room, mesh):
        v, f, source, kind, default = export_collision(room, mesh)
        self.assertEqual(kind, 'NIF RootCollisionNode')
        before = mesh_geometry.collision_pieces(v, f, default)[0]
        held, covered, open_ = floors(v, f, before)
        self.assertGreater(covered[0] + open_[0], 0, 'as converted before, some floor is not a piece top')
        self.assertGreater(max(roofs(v, f, before)), STEP_HEIGHT, 'a piece stands a step over the floor (before)')
        profile = room_plates(source, default, room_plate_meshes())
        self.assertTrue(profile.get('hollow_collision'), 'the mesh is listed')
        now = mesh_geometry.collision_pieces(v, f, profile)[0]
        held, covered, open_ = floors(v, f, now)
        self.assertEqual((covered[0], open_[0]), (0, 0), 'every walkable face is a plate top')
        self.assertGreater(held[0], 0)
        self.assertLess(max(roofs(v, f, now)), .5, 'no plate stands over the floor')
        return before

    def test_the_dwemer_ruin_floor_is_held(self):
        before = self.check(CENTRIFUGE, RUIN)
        v, f, _, _, _ = export_collision(CENTRIFUGE, RUIN)
        self.assertGreaterEqual(floors(v, f, before)[2][0], 20, 'the ruin floor open as converted before')

    def test_the_rope_bridge_deck_is_held(self):
        before = self.check(ZAINSIPILU, ROPE_BRIDGE)
        v, f, _, _, _ = export_collision(ZAINSIPILU, ROPE_BRIDGE)
        self.assertEqual(floors(v, f, before)[0][0], 0, 'no deck face was a piece top as converted before')


def placed_triangles(room, mesh, number):
    """MESH's authored collision triangles placed as reference NUMBER of ROOM's export places it (local map units: the
    reference's turn, prepare_scenery.reference_rotation, its scale and position, a quarter of the original's)"""
    from prepare_scenery import reference_rotation
    v, f, _, _, _ = export_collision(room, mesh)
    folder = Path(os.environ['AW_LOCALROUTE_ROOM']) / 'chim-room-batches/scene/area-work' / room / 'source'
    index = json.loads((folder / 'scenery-index.json').read_text(encoding='utf-8'))
    ref = next(r for r in index['references'] if r['number'] == number)
    m = np.array(reference_rotation({'rotation_radians': list(ref['rotation_radians'])}), float)
    tris = (v[f[:, :3], :3] * .25).reshape(-1, 3) @ (m.T * float(ref.get('scale', 1.0)))
    return tris.reshape(-1, 3, 3) + np.asarray(ref['position'], float) * .25


def authored_rest(tris, x, y, step=.1):
    """The bottom of the standing box let down at X Y on the triangles TRIS: their highest point under its footprint
    (sampled every STEP; on a slope of 1 at most STEP / 2 low)"""
    gx = np.arange(x + MINS[0], x + MAXS[0] + 1e-6, step)
    gy = np.arange(y + MINS[1], y + MAXS[1] + 1e-6, step)
    px, py = [a.ravel() for a in np.meshgrid(gx, gy)]
    best = np.full(len(px), -np.inf)
    lo, hi = tris[:, :, :2].min(axis=1), tris[:, :, :2].max(axis=1)
    near = (hi[:, 0] >= gx[0]) & (lo[:, 0] <= gx[-1]) & (hi[:, 1] >= gy[0]) & (lo[:, 1] <= gy[-1])
    for a, b, c in tris[near]:
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d
        l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
        inside = (l1 >= -1e-9) & (l2 >= -1e-9) & (1 - l1 - l2 >= -1e-9)
        z = l1 * a[2] + l2 * b[2] + (1 - l1 - l2) * c[2]
        best = np.where(inside & (z > best), z, best)
    return float(best.max())


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room export)')
class CentrifugeRampTop(unittest.TestCase):
    """The ramp up to the Dwemer bridge in the Hall of Centrifuge (ex_dwrv_wall40, reference 468521) converted as the
    CHIM rooms stage converts the placement (tests/test_local_route_walk.py room_lump: the model built untilted, the
    room's hollow bevels) with the profile the stage gives it, traced as the engine traces a room placement
    (chim.placed_clip.PlacedTable): the standing box let down on it at x -256 to -240 local and where the v0.0.76-dev2
    walk stopped (local -219 656) comes to rest on its authored triangles, never more than 0.25 under them. Before it was
    listed, the 4 convex pieces held the box 1.2 to 2.3 under them at the ramp's top (y 645 to 649), 6.5 under at that
    stop, and 3.6 to 3.8 over them lower down (y 600)."""

    XS, YS = (-256., -248., -240.), (600., 645., 649.)
    STOP = (-219., 656.)     # the v0.0.76-dev2 walk's stop (local -219 656 356)
    UNDER, OVER = .25, .75   # the plates hold the box 0.42 to 0.63 over: each plate 0.2 to either side, approximate bevels

    def test_the_ramp_top_keeps_its_authored_height(self):
        from chim.cut import source_ref
        from chim.interior import room_hollow_bevels, room_settings
        from chim.placed_clip import PlacedTable, table_pieces
        from chim.room_records import installed_room
        from test_local_route_walk import room_lump
        build = Path(os.environ['AW_LOCALROUTE_ROOM'])
        folder = build / 'chim-room-batches/scene/area-work' / CENTRIFUGE / 'source'
        index = json.loads((folder / 'scenery-index.json').read_text(encoding='utf-8'))
        _, _, source, kind, default = export_collision(CENTRIFUGE, RAMP)
        self.assertEqual(kind, 'NIF RootCollisionNode')
        profile = room_plates(source, default, room_plate_meshes())
        self.assertTrue(profile.get('hollow_collision'), 'the ramp is listed')
        ref = next(r for r in index['references'] if r['number'] == RAMP_REF)
        bevels = room_hollow_bevels(room_settings(CENTRIFUGE))
        tris = placed_triangles(CENTRIFUGE, RAMP, RAMP_REF)
        with tempfile.TemporaryDirectory() as tmp:
            maps = Path(tmp) / 'id1' / 'maps'
            maps.mkdir(parents=True)
            (maps / (CENTRIFUGE + '.chim')).symlink_to(build / 'image/boot/id1/maps' / (CENTRIFUGE + '.chim'))
            (Path(tmp) / 'id1' / 'chimi').symlink_to(build / 'chim-interiors/chimi')
            place = next(p for p in installed_room(maps / (CENTRIFUGE + '.chim'))['placements']
                         if source_ref(p['ref']) == RAMP_REF)
        points = [(x, y) for x in self.XS for y in self.YS] + [self.STOP]
        rests, rows = {}, []
        for name, given in (('before', default), ('now', profile)):
            table = PlacedTable(table_pieces(room_lump(folder, index, source, ref, given, bevels)), place['angles'],
                                place['origin'], MINS, MAXS)
            for x, y in points:
                hit = table.trace((x, y, 460.), (x, y, 280.))
                self.assertTrue(hit and not hit['startsolid'], (name, x, y))
                rests[(name, x, y)] = 460. + (280. - 460.) * hit['fraction'] + MINS[2]
        for x, y in points:
            a = authored_rest(tris, x, y)
            rows.append((x, y, a, rests[('before', x, y)] - a, rests[('now', x, y)] - a))
        report = '\n'.join('local x %.0f y %.0f: the authored top %.2f, before %+.2f, now %+.2f' % r for r in rows)
        print('the box\'s bottom on the ramp (map %s, reference %d) against its authored triangles:\n%s' % (
            CENTRIFUGE, RAMP_REF, report))
        top = [r for r in rows if r[1] >= 645.]
        self.assertLess(max(r[3] for r in top), -.75, 'as converted before, the ramp\'s top sank\n' + report)
        self.assertLess(rows[-1][3], -6., 'as converted before, the stop sank\n' + report)
        self.assertGreater(min(r[4] for r in rows), -self.UNDER, report)
        self.assertLess(max(r[4] for r in rows), self.OVER, report)


if __name__ == '__main__':
    unittest.main()
