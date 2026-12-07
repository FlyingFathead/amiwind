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
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
import mesh_geometry  # noqa: E402
from chim.interior import room_plate_meshes, room_plates  # noqa: E402
from player_hull import MAXS, MINS  # noqa: E402

ENTRANCE = 'meshes/x/ex_dwrv_enter00.nif'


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

    def test_the_table_lists_the_dwemer_entrance(self):
        meshes = room_plate_meshes()
        self.assertIn(ENTRANCE, meshes)
        doc = json.loads((ROOT / 'config/collision-room-plates.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['bug'], 'FIRST-KILL-SPHERES-STILL-BLOCK-72')
        for mesh, reason in doc['meshes'].items():
            with self.subTest(mesh=mesh):
                self.assertTrue(reason.strip(), 'every row says what was measured')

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


if __name__ == '__main__':
    unittest.main()
