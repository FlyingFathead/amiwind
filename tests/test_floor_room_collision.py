# SPDX-License-Identifier: GPL-3.0-only
"""The floor room of the CHIM collision (tools/floor_room.py, BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75): a convex piece
that stands more than a step over a walkable floor of its mesh is split, its parts holding every point of their
triangles; a split that opens a hole is failed. And its opening rule (GHOSTGATE-PASSAGE-SEALED-HULL-75): a convex piece
may not fill room the authored collision leaves open to the standing box. Synthetic shapes, plus checks on the original
arch and on Ghostgate's gate building when the player's data is mounted (skipped otherwise; no original mesh is
embedded)."""
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

READY = all(importlib.util.find_spec(name) for name in ('numpy', 'scipy'))
if READY:
    import numpy as np
    import floor_room as fr
    import mesh_geometry as mg
    from player_hull import MAXS, MINS, STEP_HEIGHT
import floor_room_env  # noqa: E402


def mesh(boxes=(), quads=()):
    """(v, f) in mesh units (four per map unit) of axis-aligned BOXES ((x0, y0, z0), (x1, y1, z1)), each closed, and
    QUADS (four corners each, wound outward), sharing coincident corners."""
    index, verts, faces = {}, [], []

    def vid(p):
        key = tuple(round(float(c), 4) for c in p)
        if key not in index:
            index[key] = len(verts)
            verts.append(list(key) + [0., 0.])
        return index[key]
    for (x0, y0, z0), (x1, y1, z1) in boxes:
        c = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        for quad in ((1, 3, 2, 0), (6, 7, 5, 4), (4, 5, 1, 0), (3, 7, 6, 2), (2, 6, 4, 0), (5, 7, 3, 1)):
            a, b, cc, d = (vid(c[k]) for k in quad)
            faces += [[a, b, cc, 0], [a, cc, d, 0]]
    for q in quads:
        a, b, cc, d = (vid(np.asarray(k, float) * 4) for k in q)
        faces += [[a, b, cc, 0], [a, cc, d, 0]]
    return np.array(verts, float), np.array(faces, int)


def leg_over_slope():
    """The arch's fault in small (measured on Tel Aruhn's great arch, ex_t_gateway_great: a walkable strip, normal z
    0.73, in one convex piece with a leg's faces; the strip's centre 7.5 units inside the hull, under the 2-unit split
    tolerance, the hull's top 30 to 43 units over it): a leg 8 x 8 x 60 map units with a walkable slope (normal z 0.78)
    from its foot out 2.5 units and down 2, sharing the leg's bottom edge. One convex piece: every triangle centre lies
    within 2 units of its hull (the leg's face toward the slope 1.6), whose top stands 30 units over the slope's
    middle."""
    v, f = mesh(boxes=[((0., 0., 0.), (32., 32., 240.))])
    slope = [(8., 8., 0.), (8., 0., 0.), (10.5, 0., -2.), (10.5, 8., -2.)]
    v2, f2 = mesh(quads=[slope])
    index = {tuple(row[:3]): i for i, row in enumerate(v)}
    verts, extra = list(map(list, v)), []
    for face in f2:
        ids = []
        for k in face[:3]:
            key = tuple(v2[k][:3])
            if key not in index:
                index[key] = len(verts)
                verts.append(list(v2[k]))
            ids.append(index[key])
        extra.append(ids + [0])
    return np.array(verts, float), np.vstack((f, np.array(extra, int)))


def slope_points(v, f, spacing=1.):
    """Floor points on the mesh's walkable triangles (map units), SPACING apart."""
    tris = v[f[:, :3], :3] * .25
    walk = np.flatnonzero(fr.walkable_faces(tris))
    return tris, np.concatenate([fr.triangle_points(tris[i], spacing, inset=.02) for i in walk])


def stood_over(pieces, tris, points):
    """Floor points some piece stands more than a step over (floor_room.floor_cover)."""
    hit = np.zeros(len(points), bool)
    for piece in pieces:
        hit |= fr.floor_cover(fr.piece_equations(piece), points, tris, STEP_HEIGHT)[0]
    return int(hit.sum())


def surface_points(v, f, spacing=1.):
    tris = v[f[:, :3], :3] * .25
    return np.concatenate([fr.triangle_points(t, spacing) for t in tris])


def passage(length=200.):
    """Ghostgate's fault in small (ex_gg_01: the passage tube's 14 triangles all lie on their hull's boundary, facing
    into it, so its one convex piece is the passage): two walls and a ceiling facing in, a passage 40 x 40 map units
    and LENGTH long along y, no floor (the land is the floor), open at both ends."""
    return mesh(quads=[[(0., 0., 0.), (0., length, 0.), (0., length, 40.), (0., 0., 40.)],
                       [(40., 0., 0.), (40., 0., 40.), (40., length, 40.), (40., length, 0.)],
                       [(0., 0., 40.), (0., length, 40.), (40., length, 40.), (40., 0., 40.)]])


def blocking(pieces, positions):
    """A bool per standing-box centre of POSITIONS (map units): inside some piece's exact standing hull (the piece grown
    by the box, as the bake's exact bevels make it)."""
    from prepare_mesh_bsp import standing_planes
    hit = np.zeros(len(positions), bool)
    for piece in pieces:
        eq = standing_planes(np.asarray(piece[0], float), None, exact=True)
        hit |= (positions @ eq[:, :3].T + eq[:, 3]).max(axis=1) < -1e-6
    return hit


def box_meets_any(v, f, positions):
    tris = v[f[:, :3], :3] * .25
    hit = np.zeros(len(positions), bool)
    for t in tris:
        hit |= fr.box_meets(t, positions, fr.box_half())
    return hit


@unittest.skipUnless(READY, 'numpy and scipy required')
class FloorRoomRule(unittest.TestCase):
    def test_a_leg_over_a_walkable_slope_stands_over_it_today_and_not_with_the_rule(self):
        v, f = leg_over_slope()
        tris, floor = slope_points(v, f)
        plain = mg.collision_parts(v, f, 2, plates=[])
        self.assertEqual(len(plain), 1)                     # the split test passes it: one convex piece
        slope = floor[floor[:, 2] < -.01]                   # the slope's points (the leg's top is a floor too)
        self.assertGreater(stood_over(plain, tris, slope), len(slope) * 3 // 4)
        bottom, top = fr.hull_column(fr.piece_equations(plain[0]), np.array([[9.25, 4.]]))
        self.assertGreater(top[0] - (-1.), 25.)             # 30 map units over the slope's middle (z -1)
        record = {}
        ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT, record=record)
        self.assertEqual(stood_over(ruled, tris, floor), 0)
        self.assertGreaterEqual(record['split'], 1)
        self.assertEqual(record['plates'], 0)
        self.assertGreater(len(ruled), len(plain))
        # no opening: every point of every triangle the piece held is held by a part
        self.assertEqual(fr.lost_points(surface_points(v, f), fr.piece_equations(plain[0]), ruled), 0)
        # the leg still blocks: points inside it are inside a part
        inside = np.array([[x, y, z] for x in (1., 4., 7.) for y in (1., 4., 7.) for z in (5., 30., 55.)])
        self.assertTrue(fr.held_by(inside, ruled, 0.).all())

    def test_the_method_before_without_the_key_and_on_a_mesh_the_rule_leaves_alone(self):
        # floor_room None: the same pieces as mesh_geometry.collision_parts (the copy follows it)
        v, f = leg_over_slope()
        for options in ({}, {'fill_plates': True}, {'standing_room': 2.}):
            plain = mg.collision_parts(v, f, 2, plates=[], **options)
            copy = fr.collision_parts_floor(v, f, 2, plates=[], **options)
            self.assertEqual(len(plain), len(copy))
            for a, b in zip(plain, copy):
                self.assertTrue(np.array_equal(a[0], b[0]))
                self.assertEqual(list(a[2]), list(b[2]))
        # a floor slab with a separate crate on it: nothing stands over a floor it leaves room on
        v, f = mesh(boxes=[((0., 0., -16.), (400., 400., 0.)), ((40., 40., 0.), (120., 120., 80.))])
        plain = mg.collision_parts(v, f, 2, plates=[])
        record = {}
        ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT, record=record)
        self.assertEqual(len(plain), len(ruled))
        self.assertEqual(record['split'] + record['plates'], 0)

    def test_a_solid_wall_on_a_floor_stays_solid(self):
        # a wall 100 x 8 x 60 map units standing on a floor slab: the floor under it is sealed in, so it stays one
        # piece, and a point in the wall stays inside the collision
        v, f = mesh(boxes=[((-200., -200., -16.), (600., 200., 0.)), ((0., 0., 0.), (400., 32., 240.))])
        plain = mg.collision_parts(v, f, 2, plates=[])
        record = {}
        ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT, record=record)
        self.assertEqual(record['split'] + record['plates'], 0)
        self.assertEqual(len(plain), len(ruled))
        probe = np.array([[50., 4., 10.], [50., 4., 50.], [10., 1., 30.]])
        self.assertTrue(fr.held_by(probe, ruled, 0.).all())
        # and the wall the rule splits off a slope (the leg) keeps blocking side to side
        v, f = leg_over_slope()
        ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT)
        line = np.array([[x, 4., 30.] for x in np.linspace(.5, 7.5, 15)])
        self.assertTrue(fr.held_by(line, ruled, 0.).all())

    def test_a_split_that_opens_a_hole_is_failed(self):
        v, f = leg_over_slope()
        plain = mg.collision_parts(v, f, 2, plates=[])
        eq = fr.piece_equations(plain[0])
        points = surface_points(v, f)
        # the check itself: a candidate without the leg's parts loses the leg's surface
        slope_only = [piece for piece in fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT)
                      if fr.held_by(np.array([[9.25, 4., -1.]]), [piece]).all()]
        self.assertGreater(fr.lost_points(points, eq, slope_only), 0)
        self.assertEqual(fr.lost_points(points, eq, plain), 0)
        # in the rule: a split whose check fails (here the first, the leg's piece) is not taken; the piece becomes the
        # authored plates of its triangles, which the check passes
        record = {}
        failed = []
        real = fr.lost_points

        def failing(pts, e, pieces):
            if not failed and e.shape == eq.shape and np.allclose(e, eq):
                failed.append(len(pieces))
                return 1                                     # the leg's piece's split check fails
            return real(pts, e, pieces)
        with patch.object(fr, 'lost_points', failing):
            plates = []
            ruled = fr.collision_parts_floor(v, f, 2, plates=plates, floor_room=STEP_HEIGHT, record=record)
        self.assertEqual(len(failed), 1)
        self.assertGreater(failed[0], 1)                     # the split's parts were judged
        self.assertEqual(record['plates'], 1)
        self.assertEqual(record['split'], 0)
        self.assertEqual(len(plates), len(ruled))            # every piece is an authored plate
        self.assertEqual(real(points, eq, ruled), 0)
        # plates that leave a hole too stop the build
        with patch.object(fr, 'lost_points', lambda pts, e, pieces: 1):
            with self.assertRaisesRegex(ValueError, 'floor room'):
                fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT)

    def test_a_floor_under_a_ceiling_with_no_room_is_not_judged(self):
        # a slab 8 map units over a floor (no standing room under it): the piece over that floor is left alone
        v, f = mesh(boxes=[((0., 0., -16.), (400., 400., 0.)), ((0., 0., 32.), (400., 400., 64.))])
        record = {}
        fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT, record=record)
        self.assertEqual(record['split'] + record['plates'], 0)

    def test_the_mesh_the_rule_changes_takes_exact_bevels(self):
        # the CHIM model builder's pieces (stair_plates: the piece-making call with plates, where the rule is)
        v, f = leg_over_slope()
        profile = {'floor_room': STEP_HEIGHT, 'stair_plates': True}
        record = {}
        pieces, exact, note = fr.collision_pieces_floor(v, f, profile, record=record)
        self.assertIs(exact, True)
        self.assertIn('floor room', note)
        self.assertGreaterEqual(record['split'], 1)
        tris, floor = slope_points(v, f)
        self.assertEqual(stood_over(pieces, tris, floor), 0)
        before, exact0, _ = mg.collision_pieces(v, f, {'stair_plates': True})
        self.assertIsNot(exact0, True)
        self.assertGreater(stood_over(before, tris, floor), 0)
        v, f = mesh(boxes=[((0., 0., -16.), (400., 400., 0.))])
        pieces, exact, note = fr.collision_pieces_floor(v, f, profile)
        self.assertIsNot(exact, True)

    def test_a_finished_piece_over_a_floor_is_made_again(self):
        # a piece a later rule made (here the method before's piece itself) is judged once more; one without triangles
        # of its own (a plate the stair rules built) stays and is counted
        v, f = leg_over_slope()
        tris, floor = slope_points(v, f)
        plain = mg.collision_parts(v, f, 2, plates=[])
        record = {}
        again, plate_at, count = fr.resplit_finished(v, f, plain, STEP_HEIGHT, {}, record)
        self.assertEqual(count, 1)
        self.assertEqual(stood_over(again, tris, floor), 0)
        self.assertEqual(fr.lost_points(surface_points(v, f), fr.piece_equations(plain[0]), again), 0)
        bare = [(plain[0][0], plain[0][1], [], 0.)]
        kept, _, count = fr.resplit_finished(v, f, bare, STEP_HEIGHT, {}, record)
        self.assertEqual((count, len(kept), record['unsplit']), (0, 1, 1))

    def test_the_hole_check_over_the_whole_mesh_closes_a_neighbours_triangle(self):
        # a piece of the method before that holds a neighbour's triangle (outside the neighbour's own piece): when the
        # rule's parts no longer reach it, close_holes adds that triangle as its authored plate
        v, f = leg_over_slope()
        plain = mg.collision_parts(v, f, 2, plates=[])
        ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT)
        points = surface_points(v, f, fr.FLOOR_ROOM_HOLE_SPACING)
        dropped = [pc for pc in ruled if not fr.held_by(np.array([[9.25, 4., -1.]]), [pc]).all()]
        self.assertGreater(fr.lost_points(points, fr.piece_equations(plain[0]), dropped), 0)
        closed, added = fr.close_holes(v, f, plain, dropped)
        self.assertGreater(added, 0)
        self.assertGreater(len(closed), len(dropped))              # the added triangles' authored plates
        self.assertEqual(fr.lost_points(points, fr.piece_equations(plain[0]), closed), 0)
        self.assertEqual(fr.close_holes(v, f, plain, ruled), (ruled, 0))

    def test_its_own_unit_kinds(self):
        self.assertEqual(fr.unit_kind({}, 'mesh'), 'mesh')
        self.assertEqual(fr.unit_kind({'floor_room': STEP_HEIGHT}, 'mesh'), 'mesh-floor')
        self.assertEqual(fr.unit_kind({'floor_room': STEP_HEIGHT}, 'mesh-stair'), 'mesh-stair-floor')
        self.assertEqual(fr.unit_kind({'floor_room': STEP_HEIGHT}, 'mesh-method2'), 'mesh-method2')
        from chim import units
        for kind in fr.UNIT_KINDS.values():
            self.assertIn(kind, units.TOOLS)
            self.assertIn(kind, units.CODE_ENTRIES)
            self.assertIn(kind, fr.WORKERS)
        # a plain worker never builds a floor-room profile under its own key
        task = (None, {'source': 'meshes/x/a.nif'}, {'floor_room': STEP_HEIGHT})
        with self.assertRaisesRegex(ValueError, 'floor-room kinds'):
            units.run_units('mesh', [('fp', task)], None, 1, None)


@unittest.skipUnless(READY, 'numpy and scipy required')
class OpeningRule(unittest.TestCase):
    """The opening rule (floor_room.crosses_open, GHOSTGATE-PASSAGE-SEALED-HULL-75): a convex piece may not fill room
    the authored collision leaves open to the standing box."""
    PROFILE = {'floor_room': STEP_HEIGHT, 'stair_plates': True}

    def test_a_passage_is_one_piece_today_and_the_floor_rule_leaves_it_sealed(self):
        v, f = passage()
        plain = mg.collision_parts(v, f, 2, plates=[])
        self.assertEqual(len(plain), 1)                      # every triangle on its hull's boundary: the passage
        middle = np.array([[20., y, 18.] for y in (10., 100., 190.)])
        self.assertFalse(box_meets_any(v, f, middle).any())  # the original lets the box stand there
        self.assertTrue(blocking(plain, middle).all())
        pieces, _, _ = fr.collision_pieces_floor(v, f, self.PROFILE)
        self.assertTrue(blocking(pieces, middle).all())     # the floor rule finds no floor: still sealed

    def test_with_the_opening_rule_the_box_goes_through_and_the_walls_still_block(self):
        v, f = passage()
        plain = mg.collision_parts(v, f, 2, plates=[])
        record = {}
        pieces, exact, note = fr.collision_pieces_floor(v, f, dict(self.PROFILE, open_room=fr.OPEN_ROOM_DEPTH),
                                                        record=record)
        line = np.array([[x, y, z] for x in (12., 20., 28.) for y in np.arange(-10., 211., 4.) for z in (17., 20.)])
        self.assertFalse(box_meets_any(v, f, line).any())
        self.assertFalse(blocking(pieces, line).any())       # the box passes where the original lets it
        walls = np.array([[x, 100., 20.] for x in (2., 5., 35., 38.)] + [[20., 100., 30.]])
        self.assertTrue(box_meets_any(v, f, walls).all())
        self.assertTrue(blocking(pieces, walls).all())       # and is stopped where the original's triangles are
        self.assertGreaterEqual(record['open_split'], 1)
        self.assertEqual(record['open_plates'], 0)
        self.assertIs(exact, True)
        self.assertIn('openings', note)
        # no opening made: every surface point the old piece held is held by a new piece
        self.assertEqual(fr.lost_points(surface_points(v, f), fr.piece_equations(plain[0]), pieces), 0)

    def test_closed_space_stays_closed(self):
        # a closed crate, and four walls under a roof open only below (the model stands on the ground): the box inside
        # is reached from nowhere, so the convex piece over it is no opening
        crate = mesh(boxes=[((0., 0., 0.), (160., 160., 160.))])
        walls = mesh(quads=[[(0., 0., 0.), (40., 0., 0.), (40., 0., 40.), (0., 0., 40.)],
                            [(40., 0., 0.), (40., 40., 0.), (40., 40., 40.), (40., 0., 40.)],
                            [(40., 40., 0.), (0., 40., 0.), (0., 40., 40.), (40., 40., 40.)],
                            [(0., 40., 0.), (0., 0., 0.), (0., 0., 40.), (0., 40., 40.)],
                            [(0., 0., 40.), (40., 0., 40.), (40., 40., 40.), (0., 40., 40.)]])
        for v, f in (crate, walls):
            plain = mg.collision_parts(v, f, 2, plates=[])
            record = {}
            ruled = fr.collision_parts_floor(v, f, 2, plates=[], floor_room=STEP_HEIGHT, open_room=fr.OPEN_ROOM_DEPTH,
                                             record=record)
            self.assertEqual((record['open_split'], record['open_plates']), (0, 0))
            self.assertEqual(len(plain), len(ruled))

    def test_the_yardstick(self):
        half = fr.box_half()
        tri = np.array([[0., 0., 0.], [10., 0., 0.], [0., 10., 0.]])
        self.assertTrue(fr.box_meets(tri, np.array([[2., 2., half[2]]]), half)[0])          # touching meets
        self.assertFalse(fr.box_meets(tri, np.array([[2., 2., half[2] + .01]]), half)[0])
        self.assertFalse(fr.box_meets(tri, np.array([[20., 20., 0.]]), half)[0])
        self.assertTrue(fr.box_meets(tri, np.array([[10. + half[0], 0., 0.]]), half)[0])
        self.assertFalse(fr.box_meets(tri, np.array([[5. + half[0] + .01, 5. + half[1] + .01, 0.]]), half)[0])
        v, f = passage()
        lo, spacing, opened = fr.open_room(v[f[:, :3], :3] * .25)
        self.assertEqual(spacing, fr.OPEN_ROOM_SPACING)
        self.assertAlmostEqual(lo[2], half[2])               # the lowest layer: the box's bottom at the mesh's foot
        at = np.round((np.array([20., 100., 18.]) - lo) / spacing).astype(int)
        self.assertTrue(opened[tuple(at)])                  # the passage's middle is open, reached from its ends
        crate = mesh(boxes=[((0., 0., 0.), (160., 160., 160.))])
        lo, spacing, opened = fr.open_room(crate[0][crate[1][:, :3], :3] * .25)
        at = np.round((np.array([20., 20., 20.]) - lo) / spacing).astype(int)
        self.assertFalse(opened[tuple(at)])                 # inside the crate: free, but reached from nowhere
        with self.assertRaisesRegex(ValueError, 'over'):
            fr.open_room(v[f[:, :3], :3] * .25, cells=1000)

    def test_open_room_needs_the_floor_rule_and_leaves_its_rows_alone(self):
        v, f = passage()
        with self.assertRaisesRegex(ValueError, 'open_room without floor_room'):
            fr.collision_pieces_floor(v, f, {'open_room': fr.OPEN_ROOM_DEPTH, 'stair_plates': True})
        # a profile without open_room: the floor rule as before, no opening keys in its record
        v, f = leg_over_slope()
        record = {}
        fr.collision_pieces_floor(v, f, self.PROFILE, record=record)
        self.assertFalse(any(key.startswith('open') for key in record))


@unittest.skipUnless(READY, 'numpy and scipy required')
class FloorRoomKeys(unittest.TestCase):
    """The rule never rekeys a default build: the default mesh kinds' code keys hold none of its code (static reach
    only, as tests/test_stair_mesh_keys.py), and its own kinds hold it and what it runs."""

    def test_the_default_kinds_hold_none_of_it(self):
        from chim.units import unit_code_key
        for kind in ('mesh', 'mesh-stair'):
            key = unit_code_key(kind)
            self.assertFalse(key['uncertain'])
            for path in ('tools/floor_room.py', 'tools/floor_room_env.py'):
                self.assertNotIn(path, key['files'], (kind, path))
                self.assertNotIn(path, key['units'], (kind, path))

    def test_its_own_kinds_hold_it_and_what_it_runs(self):
        from chim.units import unit_code_key
        for kind, base in (('mesh-floor', 'mesh'), ('mesh-stair-floor', 'mesh-stair')):
            key = unit_code_key(kind)
            self.assertFalse(key['uncertain'])
            self.assertIn('tools/floor_room.py', key['files'])
            units = key['units']['tools/floor_room.py']
            for name in ('collision_parts_floor', 'collision_pieces_floor', 'close_holes', '_run_with_floor_room',
                         'crosses_open', 'open_room_of', 'open_room', 'box_meets'):
                self.assertIn(name, units, (kind, name))
            self.assertIn('collision_pieces', key['units']['tools/mesh_geometry.py'], kind)
            self.assertIn('collision_parts', key['units']['tools/mesh_geometry.py'], kind)
            self.assertNotEqual(key['digest'], unit_code_key(base)['digest'])

    def test_the_rule_runs_only_code_its_key_holds(self):
        # the rule traced on a small mesh in a fresh process (a code object reports once per process): a function
        # outside the key's reach would make run_units store nothing (a key gap)
        import subprocess
        if not hasattr(sys, 'monitoring'):
            self.skipTest('no sys.monitoring (Python before 3.12)')
        script = '\n'.join((
            'import json, sys',
            'sys.path[:0] = %r' % [str(ROOT / 'tools'), str(ROOT / 'src'), str(ROOT / 'tests')],
            'import code_key',
            'from chim.units import unit_code_key',
            'from test_floor_room_collision import leg_over_slope, passage',
            'import floor_room as fr',
            'from player_hull import STEP_HEIGHT',
            'v, f = leg_over_slope()',
            'tracer = code_key.Tracer()',
            'tracer.begin()',
            'record = {}',
            "fr.collision_pieces_floor(v, f, {'floor_room': STEP_HEIGHT, 'stair_plates': True}, record=record)",
            'v, f = passage()',
            "fr.collision_pieces_floor(v, f, {'floor_room': STEP_HEIGHT, 'open_room': fr.OPEN_ROOM_DEPTH,",
            "                                 'stair_plates': True}, record=record)",
            'tracer.end()',
            'ran = tracer.take()',
            'tracer.close()',
            "print(json.dumps({'split': record.get('split'), 'open_split': record.get('open_split'),",
            "                  'ran': len(ran or ()),",
            "                  'gaps': code_key.uncovered(ran or [], unit_code_key('mesh-floor'))}))"))
        out = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True, text=True, timeout=600)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        import json
        result = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertGreaterEqual(result['split'], 1)
        self.assertGreaterEqual(result['open_split'], 1)
        self.assertGreater(result['ran'], 10)
        self.assertEqual(result['gaps'], [])


class FloorRoomSetting(unittest.TestCase):
    def test_the_table_by_default_and_the_modes(self):
        # the repository's default is the measured table (a content input of the public builder): only its meshes change
        self.assertEqual(floor_room_env.FLOOR_ROOM_DEFAULT, 'table')
        for unset in ('', 'table'):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: unset}):
                self.assertEqual(floor_room_env.floor_room_mode(), 'table')
                self.assertEqual(floor_room_env.floor_room_mode('0.0.75'), 'table')        # a release takes it
                self.assertEqual(floor_room_env.floor_room_mode('0.0.75-rc1'), 'table')
                self.assertTrue(floor_room_env.floor_room_applies('Meshes\\x\\Ex_T_Gateway_Great.nif'))
                self.assertFalse(floor_room_env.floor_room_applies('meshes/x/ex_t_spiralramp.nif'))
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(floor_room_env.FLOOR_ROOM_VARIABLE, None)
            self.assertEqual(floor_room_env.floor_room_mode(), 'table')
        # off and all: a developer's override, development builds only
        for mode, arch, other in (('off', False, False), ('all', True, True)):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: mode}):
                self.assertEqual(floor_room_env.floor_room_applies('meshes/x/ex_t_gateway_great.nif'), arch)
                self.assertEqual(floor_room_env.floor_room_applies('meshes/x/anything.nif'), other)
                self.assertEqual(floor_room_env.floor_room_mode('0.0.75-dev8'), mode)
                for release in ('0.0.75', '0.0.75-rc1'):
                    with self.assertRaisesRegex(ValueError, 'debug-only'):
                        floor_room_env.floor_room_mode(release)
        with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: 'on'}):
            with self.assertRaises(ValueError):
                floor_room_env.floor_room_mode()

    def test_the_openings_and_the_modes(self):
        # the table's openings take the opening rule too (open_room beside floor_room), under table and all; off leaves
        # them out with the floor rule
        gate, arch = 'Meshes\\x\\Ex_GG_01.nif', 'meshes/x/ex_t_gateway_great.nif'
        for mode, on in (('', True), ('table', True), ('all', True), ('off', False)):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: mode}):
                self.assertEqual(floor_room_env.open_room_applies(gate), on, mode)
                self.assertEqual(floor_room_env.floor_room_applies(gate), on, mode)
                self.assertFalse(floor_room_env.open_room_applies(arch), mode)
                self.assertFalse(floor_room_env.open_room_applies('meshes/x/anything.nif'), mode)

    def test_an_opening_needs_its_row(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            floor, path = Path(folder) / 'floor.json', Path(folder) / 'open.json'
            floor.write_text(json.dumps({'format': floor_room_env.FLOOR_ROOM_FORMAT,
                                         'meshes': {'meshes/x/a.nif': 'measured'}}), encoding='utf-8')
            path.write_text(json.dumps({'format': floor_room_env.OPEN_ROOM_FORMAT,
                                        'meshes': {'meshes/x/a.nif': 'measured', 'meshes/x/b.nif': 'measured'}}),
                            encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'openings without their row in floor.json: meshes/x/b.nif'):
                floor_room_env.open_room_meshes(path, floor)
            path.write_text(json.dumps({'format': floor_room_env.OPEN_ROOM_FORMAT, 'meshes': {}}),
                            encoding='utf-8')
            self.assertEqual(floor_room_env.open_room_meshes(path, floor), set())     # a table without openings
            path.write_text(json.dumps({'format': floor_room_env.FLOOR_ROOM_FORMAT, 'meshes': {}}),
                            encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'format aw-collision-open-room-1'):
                floor_room_env.open_room_meshes(path, floor)                          # the other table's format

    def test_the_build_gives_the_openings_open_room(self):
        # the mesh loop (tools/chim/build.py) puts open_room = OPEN_ROOM_DEPTH beside floor_room for the table's
        # openings, and only inside the floor rule's branch (a profile with open_room alone is refused)
        text = (ROOT / 'tools/chim/build.py').read_text(encoding='utf-8')
        at = text.index("profile = dict(profile, floor_room=STEP_HEIGHT)")
        branch = text[at:at + 600]
        self.assertIn("if open_room_applies(model['source'], floor_room, open_meshes):", branch)
        self.assertIn("profile['open_room'] = OPEN_ROOM_DEPTH", branch)
        self.assertEqual(text.count("profile['open_room']"), 1)
        self.assertIn("open_meshes = open_room_meshes() if floor_room != 'off' else set()", text)

    def test_the_table_and_the_waiver(self):
        self.assertEqual(floor_room_env.floor_room_meshes(), {'meshes/x/ex_t_gateway_great.nif',
                                                              'meshes/x/ex_gg_01.nif'})
        self.assertEqual(floor_room_env.open_room_meshes(), {'meshes/x/ex_gg_01.nif'})
        for mode in ('off', 'all'):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: mode}):
                self.assertEqual(floor_room_env.waivers(), ['%s=%s' % (floor_room_env.FLOOR_ROOM_VARIABLE, mode)])
        for mode in ('', 'table'):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: mode}):
                self.assertEqual(floor_room_env.waivers(), [])

    def test_the_build_entry_refuses_the_waiver_in_a_release(self):
        # build_exclusions.resolve asks this setting itself: a release version stops, a development version goes on
        from types import SimpleNamespace
        import build_exclusions
        with patch.object(build_exclusions, 'fold', lambda args: []):
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: 'off'}):
                self.assertEqual(build_exclusions.resolve(SimpleNamespace(), '0.0.75-dev12'), [])
                for release in ('0.0.75', '0.0.75-rc1'):
                    with self.assertRaisesRegex(ValueError, floor_room_env.FLOOR_ROOM_VARIABLE):
                        build_exclusions.resolve(SimpleNamespace(), release)
            with patch.dict(os.environ, {floor_room_env.FLOOR_ROOM_VARIABLE: ''}):
                self.assertEqual(build_exclusions.resolve(SimpleNamespace(), '0.0.75'), [])

    def test_no_shared_module_names_the_setting(self):
        # BUILD-RESIDENTS-REKEYED-FLOOR-ROOM-75: the actor bakes key mesh_geometry_env whole and most stages key
        # mesh_tables; either one naming this setting or its tables bakes all 2,324 residents again
        for path in ('tools/mesh_geometry_env.py', 'tools/mesh_tables.py'):
            text = (ROOT / path).read_text(encoding='utf-8')
            for word in ('floor_room', 'open_room', 'collision-floor-room', 'collision-open-room'):
                self.assertNotIn(word, text, path)

    def test_its_files_ship(self):
        # the gate stages and the release kit ships only the files of tools/release-files.json; the default reads the
        # table, so a kit without it could not build
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for path in ('config/collision-floor-room.json', 'config/collision-open-room.json', 'tools/floor_room.py',
                     'tools/floor_room_env.py',
                     'tests/test_floor_room_collision.py'):
            self.assertIn(path, listed)


def data_folder():
    """The folder with the player's Morrowind.bsa (AMIWIND_DATA_FILES, else /owned), None without it."""
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and (Path(value) / 'Morrowind.bsa').is_file():
            return Path(value)
    return None


@unittest.skipUnless(READY and data_folder(), "the player's Morrowind.bsa is not mounted")
class TelAruhnArch(unittest.TestCase):
    """Tel Aruhn's great arch (ex_t_gateway_great, exterior cell 15,5, reference 162509 over the spiral ramp 162519),
    with the CHIM model builder's profile: the numbers measured 2026-12-20."""

    def test_the_arch_before_and_with_the_rule(self):
        # prepare_scenery first: it puts src/ (the mwad package) on the path in front of tools/mwad.py, which a module
        # discovered before this one may have put first (tests.test_run_tests)
        from prepare_scenery import model_geometry, nif_reader
        from collision_source import model_collision
        from mwad.audit import BSA
        from mwad.esm import read_bsa_asset
        from mwad.scene import unpack_geometry
        from town_regions import town_model_profile
        source = 'meshes/x/ex_t_gateway_great.nif'
        raw = read_bsa_asset(BSA(data_folder() / 'Morrowind.bsa'), source)
        reader = nif_reader()
        kind, result, _ = model_collision(raw, reader)
        self.assertEqual(kind, 'rcn')
        v, f, _ = unpack_geometry(result[0])
        v, f = np.array(v, float), np.array(f, int)
        gv, gf, _ = unpack_geometry(model_geometry(raw, reader)[0])
        gv, gf = np.array(gv, float), np.array(gf, int)
        profile = town_model_profile({'collision_source': 'root_node_or_visual'}, source, len(gf),
                                     underpass_names=True)
        profile.update(stair_plates=True, visible_treads=True)
        before, exact0, _ = mg.collision_pieces(v, f, profile, visible=(gv, gf))
        record = {}
        after, exact1, note = fr.collision_pieces_floor(v, f, dict(profile, floor_room=STEP_HEIGHT),
                                                        visible=(gv, gf), record=record)
        self.assertEqual(len(f), 112)
        self.assertEqual(len(before), 18)
        self.assertEqual(len(after), 21)
        self.assertEqual((record['split'], record['plates']), (1, 0))
        self.assertFalse(exact0 is True)
        self.assertIs(exact1, True)
        # at the rule's floor points (FLOOR_ROOM_SPACING); on a 1-unit grid two points remain, measured 2026-12-20: one
        # 0.2 units over the step, one at the edge of the arch's upper part where its authored underside stands 107
        # units over a beam (no room for the box in the original there)
        tris, floor = slope_points(v, f, fr.FLOOR_ROOM_SPACING)
        self.assertGreater(stood_over(before, tris, floor), 20)
        self.assertEqual(stood_over(after, tris, floor), 0)
        points = surface_points(v, f, fr.FLOOR_ROOM_HOLE_SPACING)
        held = fr.held_by(points, before, fr.FLOOR_ROOM_OLD_HELD)
        self.assertTrue(fr.held_by(points[held], after).all())


@unittest.skipUnless(READY and data_folder(), "the player's Morrowind.bsa is not mounted")
class GhostgatePassage(unittest.TestCase):
    """Ghostgate's gate building (ex_gg_01, exterior cell 2,4, reference 248212), with the CHIM model builder's profile:
    the passage north through the gates was one convex piece (the tube's 14 triangles all on their hull's boundary,
    facing into it). The numbers measured 2026-12-21; positions are standing-box centres in model-local map units on a
    grid over the passage (x -40..40 every 4, y -264..264 every 8, z -224..-120 every 4)."""

    @classmethod
    def setUpClass(cls):
        from prepare_scenery import model_geometry, nif_reader
        from collision_source import model_collision
        from mwad.audit import BSA
        from mwad.esm import read_bsa_asset
        from mwad.scene import unpack_geometry
        from town_regions import town_model_profile
        from chim.build import hull_surface_table
        source = 'meshes/x/ex_gg_01.nif'
        raw = read_bsa_asset(BSA(data_folder() / 'Morrowind.bsa'), source)
        reader = nif_reader()
        kind, result, _ = model_collision(raw, reader)
        v, f, _ = unpack_geometry(result[0])
        cls.v, cls.f = np.array(v, float), np.array(f, int)
        gv, gf, _ = unpack_geometry(model_geometry(raw, reader)[0])
        visible = (np.array(gv, float), np.array(gf, int))
        profile = town_model_profile({'collision_source': 'root_node_or_visual'}, source, len(gf),
                                     underpass_names=True)
        profile.update(stair_plates=True, visible_treads=True)
        from mesh_geometry_env import standing_room_meshes
        if source in hull_surface_table():
            profile['hull_surface_loss'] = mg.SURFACE_LOSS
        if source in standing_room_meshes():
            profile['standing_room'] = mg.STANDING_ROOM_DEPTH
        cls.kind = kind
        cls.before = mg.collision_pieces(cls.v, cls.f, profile, visible=visible)[0]
        cls.alone = fr.collision_pieces_floor(cls.v, cls.f, dict(profile, floor_room=STEP_HEIGHT), visible=visible)[0]
        cls.record = {}
        cls.after, cls.exact, cls.note = fr.collision_pieces_floor(
            cls.v, cls.f, dict(profile, floor_room=STEP_HEIGHT, open_room=fr.OPEN_ROOM_DEPTH), visible=visible,
            record=cls.record)
        tris = cls.v[cls.f[:, :3], :3] * .25
        grid = np.array([(x, y, z) for x in np.arange(-40., 41., 4.) for y in np.arange(-264., 265., 8.)
                         for z in np.arange(-224., -119., 4.)])
        half = fr.box_half()
        meets, deep = np.zeros(len(grid), bool), np.zeros(len(grid), bool)
        for tri in tris:
            meets |= fr.box_meets(tri, grid, half)
            deep |= fr.box_meets(tri, grid, half - 1.)          # still met by the box one unit smaller
        lo, spacing, opened = fr.open_room(tris)
        at = np.round((grid - lo) / spacing).astype(int)
        inside = np.all((at >= 0) & (at < np.array(opened.shape)), axis=1)
        room = np.zeros(len(grid), bool)
        room[inside] = opened[tuple(at[inside].T)]
        cls.grid, cls.meets, cls.deep, cls.free = grid, meets, deep, room & ~meets
        cls.centre = cls.free & (grid[:, 0] == 0)

    def test_today_the_passage_is_sealed_and_the_floor_rule_leaves_it(self):
        self.assertEqual(self.kind, 'rcn')
        self.assertEqual(len(self.f), 277)
        self.assertEqual(len(self.before), 51)
        self.assertGreater(self.centre.sum(), 1000)              # the original leaves the passage's middle free
        self.assertGreater(blocking(self.before, self.grid[self.centre]).mean(), .95)
        self.assertGreater(blocking(self.alone, self.grid[self.centre]).mean(), .95)

    def test_with_the_opening_rule_the_passage_is_open_and_the_walls_stand(self):
        self.assertEqual(len(self.after), 176)
        self.assertEqual((self.record['split'], self.record['plates']), (7, 0))
        self.assertEqual((self.record['open_split'], self.record['open_plates']), (90, 0))
        self.assertIs(self.exact, True)
        self.assertIn('openings: 90 pieces split', self.note)
        self.assertFalse(blocking(self.after, self.grid[self.centre]).any())
        # every position the original's triangles meet with the box a unit smaller still blocks the box (the lintels,
        # the walls, the ceiling)
        self.assertTrue(blocking(self.after, self.grid[self.deep]).all())
        # a free position the new pieces block is next to one the original meets (one grid step, 4 units)
        wrong = self.grid[self.free & blocking(self.after, self.grid)]
        met = self.grid[self.meets]
        self.assertLess(len(wrong), 100)
        for p in wrong:
            self.assertLessEqual(np.min(np.abs(met - p).max(axis=1)), 4.)
        # no surface point the pieces before held is lost
        points = surface_points(self.v, self.f, fr.FLOOR_ROOM_HOLE_SPACING)
        held = fr.held_by(points, self.before, fr.FLOOR_ROOM_OLD_HELD)
        self.assertTrue(fr.held_by(points[held], self.after).all())


if __name__ == '__main__':
    unittest.main()
