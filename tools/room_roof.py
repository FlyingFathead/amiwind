# SPDX-License-Identifier: GPL-3.0-only
"""The room roof rule over the whole mesh (ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76).

A listed exterior mesh placed in a room (config/collision-room-roof.json 'meshes'; prepare_area.interior_visual_profile
gives it roof_collision_beyond, the step height) has each convex piece standing more than a step over the floor made
the authored plates of its triangles, with exact standing bevels, as Morrowind collides with the triangles
(mesh_geometry.roof_plates, ROOM-PYLON-ROOF-48). mesh_geometry.piece_roof judges a piece against the walkable faces
of its own source triangles only. A piece made of other faces can stand over a floor that belongs to another piece:
on the Dwemer bridge (ex_dwrv_bridge10) the piece of the underside, one side and the end face of a curb rises over
the deck at the bridge's end, a piece without one walkable triangle, and in Arkngthand's Hall of Centrifuge the box
coming up the ramp met it instead of the deck.

Here each piece is judged against every walkable surface of its mesh. It is made plates, as before, when its hull
stands more than the step over a walkable face of its own (piece_roof), or when it takes standing room the authored
triangles leave over any walkable face of the mesh (standing_taken): at a floor point (floor_room.floor_points, on
every walkable triangle, FLOOR_ROOM_SPACING apart) where no triangle of the mesh meets the standing box from a step
over the floor up to the box's height (the room the player keeps there: under it he steps up, as the engine's
STEPSIZE does), the piece's hull meets that box more than ROOF_DEPTH deep (the depth of the point inside the piece's
hull grown by that box, as floor_room.crosses_open measures). Every other piece stays as it is.

Key-neutral, as the floor-room rule (tools/floor_room.py): the shared converter modules hold none of this code, so
every mesh without roof_collision_beyond in its profile keeps its unit key. A room mesh with it is its own unit kind
(UNIT_KIND, unit_kind), whose worker (mesh_unit_roof) runs the default worker with mesh_geometry.roof_plates made by
roof_pieces; the CHIM rooms stage runs those units (chim.interior.room_input, run_mesh_units)."""
import numpy as np

import mesh_geometry as mg

ROOF_DEPTH = 2.   # map units a piece may push the standing box (8 original units: the converter's split tolerance)
ROOF_CHUNK = 1 << 15  # floor points judged at once
UNIT_KIND = 'mesh-roof'


def unit_kind(profile, kind='mesh'):
    """The unit kind of a room mesh unit of KIND with PROFILE: UNIT_KIND for a default mesh unit whose profile has
    roof_collision_beyond, else KIND."""
    if kind == 'mesh' and isinstance(profile, dict) and profile.get('roof_collision_beyond') is not None:
        return UNIT_KIND
    return kind


def room_box(lift):
    """(centre offset, half sides) of the standing box from LIFT over a floor point up to the box's height (map units,
    player_hull MINS and MAXS round the point's column)."""
    from player_hull import MAXS, MINS
    lo = np.array([MINS[0], MINS[1], lift], float)
    hi = np.array([MAXS[0], MAXS[1], MAXS[2] - MINS[2]], float)
    return (lo + hi) / 2, (hi - lo) / 2


def standing_room(tris, points, lift):
    """A bool per floor point of POINTS (map units): no triangle of TRIS meets the standing box from LIFT over the
    point up to the box's height (floor_room.box_meets; touching meets)."""
    from floor_room import box_meets
    free = np.ones(len(points), bool)
    if not len(points) or not len(tris):
        return free
    offset, half = room_box(lift)
    centres = points + offset
    lo, hi = centres - half, centres + half
    for tri in tris:
        a, b = tri.min(axis=0), tri.max(axis=0)
        near = np.flatnonzero(free & np.all(hi >= a - 1e-7, axis=1) & np.all(lo <= b + 1e-7, axis=1))
        if len(near):
            free[near[box_meets(tri, centres[near], half)]] = False
    return free


def taken_depth(piece_points, points, lift):
    """How deep each floor point of POINTS (map units) lies inside the convex piece with PIECE_POINTS grown by the
    standing box from LIFT over a point up to the box's height (the box at the point meets the piece that deep;
    negative where it misses it)."""
    from itertools import product
    from scipy.spatial import ConvexHull
    offset, half = room_box(lift)
    corners = np.array(list(product(*zip(offset - half, offset + half))))
    grown = (np.asarray(piece_points, float)[:, None, :] - corners[None, :, :]).reshape(-1, 3)
    eq = ConvexHull(grown).equations
    depth = np.empty(len(points))
    for start in range(0, len(points), ROOF_CHUNK):
        part = points[start:start + ROOF_CHUNK]
        depth[start:start + ROOF_CHUNK] = -(part @ eq[:, :3].T + eq[:, 3]).max(axis=1)
    return depth


def standing_taken(piece_points, points, free, lift, depth=ROOF_DEPTH):
    """The floor points (a bool per point of POINTS) where the standing room the mesh leaves (FREE: standing_room)
    is taken by the convex piece with PIECE_POINTS more than DEPTH deep (taken_depth)."""
    out = np.zeros(len(points), bool)
    if not len(points):
        return out
    p = np.asarray(piece_points, float)
    offset, half = room_box(lift)
    lo, hi = p.min(axis=0) - offset - half, p.max(axis=0) - offset + half
    near = np.flatnonzero(free & np.all(points > lo + depth, axis=1) & np.all(points < hi - depth, axis=1))
    if len(near):
        out[near] = taken_depth(p, points[near], lift) > depth
    return out


def piece_verdicts(v, f, pieces, limit):
    """For each piece of PIECES (mesh_geometry.collision_pieces' (points, hull, triangle ids, error)) of the mesh V, F:
    (its hull's height over a walkable face of its own, mesh_geometry.piece_roof; the number of floor points of the
    whole mesh whose standing room from LIMIT up it takes, standing_taken), map units; (0., 0) for a piece without a
    hull or triangles."""
    from floor_room import floor_points
    tris = v[f[:, :3], :3] * .25
    points = floor_points(tris)
    free = standing_room(tris, points, limit)
    out = []
    for p, hull, ids, _ in pieces:
        if hull is None or not len(ids):
            out.append((0., 0))
            continue
        own = mg.piece_roof(tris[np.asarray(ids, int)], hull)
        out.append((own, int(standing_taken(p, points, free, limit).sum())))
    return out


def roof_pieces(v, f, pieces, exact, note, limit):
    """mesh_geometry.roof_plates judged against every walkable surface of the mesh: a convex piece whose hull stands
    more than LIMIT over a walkable face of its own, or takes the standing room over a floor of the mesh from LIMIT
    up (piece_verdicts), becomes the authored plates of its triangles, with exact standing bevels; every other piece
    stays as it is. Returns (pieces, exact, note)."""
    verdicts = piece_verdicts(v, f, pieces, limit)
    bad = [i for i, (own, taken) in enumerate(verdicts) if own > limit or taken]
    if not bad:
        return pieces, exact, note
    gone = set(bad)
    keep = [p for i, p in enumerate(pieces) if i not in gone]
    if exact is not True and exact:
        # the stair plates' exact-bevel positions move with the pieces before them
        old = [i for i in range(len(pieces)) if i not in gone]
        exact = frozenset(old.index(i) for i in exact if i in old)
    plates = mg.shell_collision_parts(v, f[np.concatenate([np.asarray(pieces[i][2], int) for i in bad])])
    held = keep + plates
    if exact is not True:
        exact = frozenset(exact or ()) | frozenset(range(len(keep), len(held)))
    own = sum(1 for i in bad if verdicts[i][0] > limit)
    extra = ('%d convex pieces made authored plates: %d standing more than %.1f units over a walkable face of their '
             'own, %d taking the standing room over a floor of the mesh' % (len(bad), own, limit, len(bad) - own))
    return held, exact, (extra if not note else note + '; ' + extra)


def collision_pieces_roof(v, f, profile, stairs=None, visible=None):
    """mesh_geometry.collision_pieces with roof_pieces in place of mesh_geometry.roof_plates (for a profile with
    roof_collision_beyond; without it, collision_pieces exactly)."""
    saved = mg.roof_plates
    mg.roof_plates = roof_pieces
    try:
        return mg.collision_pieces(v, f, profile, stairs, visible)
    finally:
        mg.roof_plates = saved


def _run_with_roof(task, worker):
    """WORKER(TASK) with mesh_geometry.roof_plates made by roof_pieces."""
    if unit_kind(task[2]) != UNIT_KIND:
        raise ValueError('%s: a room roof unit without roof_collision_beyond in its profile' % task[1].get('source'))
    saved = mg.roof_plates
    mg.roof_plates = roof_pieces
    try:
        return worker(task)
    finally:
        mg.roof_plates = saved


def mesh_unit_roof(task):
    """The CHIM mesh unit of a room mesh with roof_collision_beyond (unit kind 'mesh-roof'): chim.build.mesh_unit with
    the roof rule over the whole mesh."""
    from chim.build import mesh_unit
    return _run_with_roof(task, mesh_unit)


def run_mesh_units(items, worker, jobs, cache, kind='mesh'):
    """surface_extent.run_mesh_units for room mesh items [(fp, (mi, model, profile, archive, textures))] in their
    order, the items whose kind there is KIND with roof_collision_beyond in their profile on UNIT_KIND
    (mesh_unit_roof)."""
    from chim.units import run_units
    import surface_extent
    roof = [i for i, (_, task) in enumerate(items)
            if unit_kind(task[2], surface_extent.unit_kind(task[2], kind)) == UNIT_KIND and kind == 'mesh']
    if not roof:
        return surface_extent.run_mesh_units(items, worker, jobs, cache, kind)
    rest = [i for i in range(len(items)) if i not in set(roof)]
    out = [None] * len(items)
    for i, result in zip(rest, surface_extent.run_mesh_units([items[i] for i in rest], worker, jobs, cache, kind)):
        out[i] = result
    for i, result in zip(roof, run_units(UNIT_KIND, [items[i] for i in roof], mesh_unit_roof, jobs, cache)):
        out[i] = result
    print('[room roof] %d meshes judged against every floor of their mesh: %s' % (len(roof), ', '.join(
        sorted({items[i][1][1]['source'] for i in roof}))), flush=True)
    return out
