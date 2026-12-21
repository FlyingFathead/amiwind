# SPDX-License-Identifier: GPL-3.0-only
"""The floor room of the CHIM collision: a convex piece may not stand over an authored floor of its mesh
(BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75; the setting: tools/floor_room_env.py, by default the meshes of the measured
table config/collision-floor-room.json).

mesh_geometry.collision_parts splits a convex piece while a triangle centre lies deeper inside its hull than the
tolerance (2 units), measured to the NEAREST hull plane. A walkable triangle at the foot of a wall or an arch leg lies
near the hull's bottom, so it passes that test while the hull's top stands far above it. Tel Aruhn's great arch
(ex_t_gateway_great): its threshold strip (two walkable triangles, normal z 0.73) is in one piece with the base's
slopes and the leg's faces; the strip's centre lies 7.5 units inside that hull (error 1.88 map units, under the
tolerance), the hull's top over it stands 30 to 43 units higher, and the player meets a step of up to 55 units where
the original has a slope (measured 2026-12-20 on the v0.0.75-dev9 world).

The floor yardstick (floor_cover): on every walkable triangle of the mesh (normal z at least player_hull.WALKABLE_Z),
points at most FLOOR_ROOM_SPACING apart; at each point under a piece the hull's column over it. The piece stands over
that floor when its top is more than FLOOR (the profile's floor_room: player_hull.STEP_HEIGHT, 8.5 map units = 34
original units, the engine's STEPSIZE, OpenMW's step) over the point and its bottom is under the standing box's top
(player_hull MAXS - MINS), where the mesh leaves standing room over the point (its lowest triangle above lies the
standing box's height or more above it) and the point is not sealed in (enclosed: a triangle of the mesh over it and
round it in every one of 8 directions at both a step and the box's height over it: the floor under a closed pillar).
Morrowind collides with the triangles themselves (OpenMW 0.51 components/nifbullet/bulletnifloader.cpp), so the player
stands on that floor there. The floors of the piece's own triangles alone are not enough: the arch's piece of the
strip's other two triangles and a 0.56 slope (3 triangles) stands 3 to 30 units over the strip triangles of the
other piece.

The rule (collision_parts_floor): such a piece is split at its median, as collision_parts splits, whatever its triangle
count (a single triangle's thin hull stands only where the triangle itself does, which the standing room excludes, so
the split ends), and every part goes through every rule again; each part holds every point of its own triangles
(held_hull: the 14 extreme points of a smaller set can leave a triangle outside, which the old hull held). The hole
check then FAILS the split when a point of the piece's triangles that the old hull held lies outside every new part
(more than FLOOR_ROOM_HELD): the piece becomes the authored plates of its triangles instead; plates that do not hold
it either stop the build (ValueError). The finished pieces are judged once more (resplit_finished: the stair rules
rebuild some after the piece-making call), and over the whole mesh the hole check runs against the pieces of the
method before (close_holes: a neighbour's triangle an old piece held is added as its authored plate; plates that do
not hold it stop the build). A wall that blocks keeps blocking; no opening is made. A mesh the rule changes takes
exact standing bevels (collision_pieces_floor).

The opening rule, the second half of the floor room (GHOSTGATE-PASSAGE-SEALED-HULL-75): a convex piece may not fill
room the authored collision leaves open to the standing box either, whether or not a walkable floor of the mesh is
under it.
Ghostgate's gate building (ex_gg_01): its passage tube is 14 triangles (two side walls, their leaning upper parts, the
chamfers and the ceiling), all on the boundary of their hull and all facing into it (split error 0.01), so its one
convex piece is the passage itself, 318 by 2,074 by 385 original units; the outer walls' ring (10 triangles, error
0.02) makes a slab over the whole footprint; the passage's floor is the land, not the mesh, so the floor rule finds no
floor there and the player's box stops at the south mouth (measured 2026-12-21 on the v0.0.75-dev11 world). The
yardstick (open_room): the standing box's positions on a grid OPEN_ROOM_SPACING apart (under every side of the box, so
a step between two neighbours sweeps only the two boxes) where the box meets no triangle of the mesh, kept when they
are reachable from outside the mesh's bounds through such positions (6 neighbours; the lowest layer has the box's
bottom at the mesh's lowest point and nothing is reached from under it: the model stands on the ground, so the closed
space between a building's walls and its passage stays closed). A piece crosses an opening (crosses_open) when its
exact standing hull (the piece's hull grown by the box, prepare_mesh_bsp.standing_planes exact) holds such a position
more than the profile's open_room deep (OPEN_ROOM_DEPTH, 2 map units: the converter's own split tolerance, which
mesh_geometry.collision_parts allows a triangle centre inside its hull): the original lets the box stand there and
the piece pushes it out by more than that. Such a piece is split, its parts held and hole-checked and a failing split
made authored plates, exactly as the floor rule's; a single triangle never crosses (its standing hull is the box
against the triangle, 0.2 units thick at most). The opening rule is a second option of the table's rows
(config/collision-open-room.json, floor_room_env.open_room_meshes: open_room in
the profile beside floor_room), so a row of the floor rule alone (Tel Aruhn's great arch) keeps its pieces exactly.

Key-neutral, as stair collision method 1 (stair_mesh.mesh_unit_stair): the shared converter modules hold none of this
code, so every mesh without floor_room in its profile keeps its unit key. A mesh with floor_room is its own unit kind
('mesh-floor', 'mesh-stair-floor': unit_kind), whose worker (mesh_unit_floor, mesh_unit_stair_floor) runs the default
worker with mesh_geometry.collision_parts' piece-making call (the one with plates) made by collision_parts_floor."""
import numpy as np
from scipy.spatial import ConvexHull

import mesh_geometry as mg

FLOOR_ROOM_SPACING = 4.  # map units between floor points (16 original units, the class count's grid)
FLOOR_ROOM_HOLE_SPACING = 2.  # map units between the hole check's surface points (8 original units)
FLOOR_ROOM_HELD = .25    # a surface point this close to a part is held by it (1 original unit; hulls stored at 1/16)
FLOOR_ROOM_OLD_HELD = .1  # a surface point this close to the old hull was held by it
FLOOR_ROOM_ABOVE = .25   # a triangle this far above a floor point is a ceiling over it (not the floor itself)
FLOOR_ROOM_DIRECTIONS = 8  # horizontal directions of the enclosure test
FLOOR_ROOM_SPLITS = 32   # the floor rule's split depth limit (median halves: 2**32 triangles)
OPEN_ROOM_SPACING = 2.   # map units between the standing box's grid positions of the opening rule (8 original units)
OPEN_ROOM_CELLS = 24_000_000  # the opening rule's grid at most (a mesh of the table over it stops the build)
OPEN_ROOM_DEPTH = 2.     # map units a piece may push the box out of open room (8 original units; the split tolerance)
UNIT_KINDS = {'mesh': 'mesh-floor', 'mesh-stair': 'mesh-stair-floor'}


def unit_kind(profile, kind):
    """The unit kind of a mesh unit of KIND with PROFILE: its floor-room kind when the profile has floor_room."""
    if profile.get('floor_room') is not None and kind in UNIT_KINDS:
        return UNIT_KINDS[kind]
    return kind


def walkable_faces(tris):
    """A bool per triangle (map units): normal z at least player_hull.WALKABLE_Z."""
    from player_hull import WALKABLE_Z
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    a = np.linalg.norm(n, axis=1)
    nz = np.zeros(len(tris))
    ok = a > 1e-9
    nz[ok] = n[ok, 2] / a[ok]
    return ok & (nz >= WALKABLE_Z)


def triangle_points(tri, spacing, inset=0.):
    """Points on triangle TRI (3 x 3) at most SPACING apart (a barycentric grid, corners and edges included), and its
    centre; INSET (0 to 1) pulls them that share toward the centre."""
    edge = max(float(np.linalg.norm(tri[k] - tri[(k + 1) % 3])) for k in range(3))
    n = max(1, int(np.ceil(edge / spacing)))
    i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
    keep = i + j <= n
    a, b = i[keep] / n, j[keep] / n
    p = tri[0] + a[:, None] * (tri[1] - tri[0]) + b[:, None] * (tri[2] - tri[0])
    c = tri.mean(axis=0)
    if inset:
        p = c + (p - c) * (1. - inset)
    return np.vstack((p, c))


def hull_column(eq, xy):
    """(bottom, top) of a convex hull (equations EQ, outward normals) along the vertical line through each point of XY;
    NaN where the line misses the hull."""
    xy = np.asarray(xy, float)
    r = xy @ eq[:, :2].T + eq[:, 3]
    c = eq[:, 2]
    side = np.abs(c) <= 1e-9
    with np.errstate(divide='ignore', invalid='ignore'):
        top = np.where((c > 1e-9)[None, :], -r / np.where(c > 1e-9, c, 1.)[None, :], np.inf).min(axis=1)
        bottom = np.where((c < -1e-9)[None, :], -r / np.where(c < -1e-9, c, 1.)[None, :], -np.inf).max(axis=1)
    inside = np.where(side[None, :], r, -np.inf).max(axis=1) <= 1e-6
    ok = inside & (bottom <= top + 1e-9) & np.isfinite(top) & np.isfinite(bottom)
    return np.where(ok, bottom, np.nan), np.where(ok, top, np.nan)


def ceilings(tris, pts, above=FLOOR_ROOM_ABOVE):
    """The lowest point of the triangles TRIS over each point of PTS (more than ABOVE over it, on its vertical line);
    inf where none is."""
    out = np.full(len(pts), np.inf)
    if not len(pts) or not len(tris):
        return out
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    flat = np.abs(d) > 1e-9
    a, b, c, d = a[flat], b[flat], c[flat], d[flat]
    lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
    for start in range(0, len(pts), 256):
        q = pts[start:start + 256]
        px, py = q[:, 0:1], q[:, 1:2]
        near = (px >= lo[None, :, 0] - 1e-6) & (px <= hi[None, :, 0] + 1e-6) & \
               (py >= lo[None, :, 1] - 1e-6) & (py <= hi[None, :, 1] + 1e-6)
        if not near.any():
            continue
        dx, dy = px - c[None, :, 0], py - c[None, :, 1]
        l1 = ((b[:, 1] - c[:, 1])[None, :] * dx + (c[:, 0] - b[:, 0])[None, :] * dy) / d
        l2 = ((c[:, 1] - a[:, 1])[None, :] * dx + (a[:, 0] - c[:, 0])[None, :] * dy) / d
        l3 = 1. - l1 - l2
        z = l1 * a[None, :, 2] + l2 * b[None, :, 2] + l3 * c[None, :, 2]
        hit = near & (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9) & (z > q[:, 2:3] + above)
        out[start:start + 256] = np.where(hit, z, np.inf).min(axis=1)
    return out


def ray_hits(tris, origins, direction):
    """A bool per origin: the ray from it along DIRECTION meets one of TRIS (Moller-Trumbore, both faces)."""
    out = np.zeros(len(origins), bool)
    if not len(origins) or not len(tris):
        return out
    a = tris[:, 0]
    e1, e2 = tris[:, 1] - a, tris[:, 2] - a
    d = np.asarray(direction, float)
    pvec = np.cross(d[None, :], e2)
    det = (e1 * pvec).sum(axis=1)
    ok = np.abs(det) > 1e-12
    a, e1, e2, pvec, det = a[ok], e1[ok], e2[ok], pvec[ok], det[ok]
    if not len(a):
        return out
    inv = 1. / det
    for start in range(0, len(origins), 64):
        o = origins[start:start + 64]
        t = o[:, None, :] - a[None, :, :]
        u = (t * pvec[None]).sum(axis=2) * inv[None]
        q = np.cross(t, e1[None])
        w = (q @ d) * inv[None]
        s = (q * e2[None]).sum(axis=2) * inv[None]
        out[start:start + 64] = ((u >= 0) & (u <= 1) & (w >= 0) & (u + w <= 1) & (s > 1e-6)).any(axis=1)
    return out


def enclosed(tris, points, low, high):
    """A bool per point: the mesh's triangles TRIS stand round it in every one of FLOOR_ROOM_DIRECTIONS horizontal
    directions, both LOW and HIGH over it (a closed space: the floor under a closed pillar or a crate; a low wall the
    player cannot step over but the box's top clears leaves a direction open)."""
    shut = np.ones(len(points), bool)
    for k in range(FLOOR_ROOM_DIRECTIONS):
        angle = 2 * np.pi * k / FLOOR_ROOM_DIRECTIONS
        d = (np.cos(angle), np.sin(angle), 0.)
        for lift in (low, high):
            idx = np.flatnonzero(shut)
            if not len(idx):
                return shut
            shut[idx] &= ray_hits(tris, points[idx] + np.array([0., 0., lift]), d)
    return shut


def floor_cover(eq, points, mesh_tris, floor):
    """The floor points of POINTS (on walkable triangles of the mesh MESH_TRIS) a convex piece (hull equations EQ)
    stands over: its top more than FLOOR over the point, its bottom under the standing box's top, where the mesh leaves
    standing room over the point and does not seal it in (enclosed under a ceiling). Returns (mask, gap): gap =
    min(top, the lowest triangle over the point) - the point's height, the height the piece puts over that floor (NaN
    where the piece's column misses the point or the piece stands at most FLOOR over it)."""
    from player_hull import MAXS, MINS
    box = MAXS[2] - MINS[2]
    gap = np.full(len(points), np.nan)
    mask = np.zeros(len(points), bool)
    if not len(points):
        return mask, gap
    bottom, top = hull_column(eq, points[:, :2])
    z = points[:, 2]
    with np.errstate(invalid='ignore'):
        over = np.isfinite(top) & (top > z + floor) & (bottom < z + box)
    if over.any():
        idx = np.flatnonzero(over)
        ceil = ceilings(mesh_tris, points[idx])
        room = ceil - z[idx] >= box
        gap[idx] = np.minimum(top[idx], ceil) - z[idx]
        keep = room & (gap[idx] > floor)
        roofed = keep & np.isfinite(ceil)
        if roofed.any():
            sealed = enclosed(mesh_tris, points[idx[roofed]], floor + 1., box - 1.)
            keep[np.flatnonzero(roofed)[sealed]] = False
        mask[idx[keep]] = True
    return mask, gap


def piece_equations(piece):
    points, hull = piece[0], piece[1]
    return hull.equations if hull is not None else ConvexHull(np.asarray(points, float)).equations


def held_by(points, pieces, tolerance=FLOOR_ROOM_HELD):
    """A bool per point: inside or within TOLERANCE of one of PIECES: within TOLERANCE of every plane of its hull and
    inside its box grown by TOLERANCE (the planes alone reach further out at a sharp corner)."""
    held = np.zeros(len(points), bool)
    if not len(points):
        return held
    order = np.argsort(points[:, 0], kind='stable')
    xs = points[order, 0]
    for piece in pieces:
        pts = np.asarray(piece[0], float)
        lo, hi = pts.min(axis=0) - tolerance - 1e-6, pts.max(axis=0) + tolerance + 1e-6
        a, b = np.searchsorted(xs, lo[0], 'left'), np.searchsorted(xs, hi[0], 'right')
        if a >= b:
            continue
        idx = order[a:b]
        q = points[idx]
        idx = idx[~held[idx] & (q[:, 1] >= lo[1]) & (q[:, 1] <= hi[1]) & (q[:, 2] >= lo[2]) & (q[:, 2] <= hi[2])]
        if not len(idx):
            continue
        eq = piece_equations(piece)
        held[idx] = (points[idx] @ eq[:, :3].T + eq[:, 3]).max(axis=1) <= tolerance
    return held


def lost_points(points, old_eq, pieces):
    """The hole check: how many of the surface POINTS the old hull (equations OLD_EQ) held (within
    FLOOR_ROOM_OLD_HELD) no piece of PIECES holds (within FLOOR_ROOM_HELD). A candidate with any is failed."""
    if not len(points):
        return 0
    old = (points @ old_eq[:, :3].T + old_eq[:, 3]).max(axis=1) <= FLOOR_ROOM_OLD_HELD
    if not old.any():
        return 0
    return int((old & ~held_by(points, pieces)).sum())


def held_hull(points, held, tolerance=FLOOR_ROOM_HELD):
    """(points, hull): the convex hull of POINTS grown until it holds every point of HELD within TOLERANCE: for every
    facet that a held point lies beyond, the farthest such point is added (the quickhull step with a tolerance, as
    mesh_geometry.surface_hull adds walkable points). A part the floor rule makes holds its own triangles so: the 14
    extreme points alone can leave a triangle outside the smaller hull that the old piece's hull held."""
    q = np.asarray(points, float)
    while True:
        hull = ConvexHull(q)
        if not len(held):
            return q, hull
        d = held @ hull.equations[:, :3].T + hull.equations[:, 3]
        if float(d.max()) <= tolerance:
            return q, hull
        far = np.argmax(d, axis=0)
        far = far[d[far, np.arange(d.shape[1])] > tolerance]
        q = np.unique(np.vstack((q, held[far])), axis=0)


def floor_points(tris):
    """The floor rule's points (map units) on the walkable triangles TRIS (FLOOR_ROOM_SPACING apart, pulled 2 % in)."""
    walk = np.flatnonzero(walkable_faces(tris))
    return (np.concatenate([triangle_points(tris[i], FLOOR_ROOM_SPACING, inset=.02) for i in walk])
            if len(walk) else np.zeros((0, 3)))


def stands_over(hull, points, tris, floor, tally=None):
    """True when the convex HULL (a scipy ConvexHull) stands more than FLOOR over one of the floor POINTS of the mesh
    TRIS (floor_cover); TALLY (a dict) counts the points and the deepest height."""
    from player_hull import MAXS, MINS
    if not len(points):
        return False
    box = MAXS[2] - MINS[2]
    lo, hi = hull.min_bound, hull.max_bound
    near = points[(points[:, 0] >= lo[0]) & (points[:, 0] <= hi[0]) & (points[:, 1] >= lo[1])
                  & (points[:, 1] <= hi[1]) & (points[:, 2] + floor < hi[2]) & (points[:, 2] + box > lo[2])]
    if not len(near):
        return False
    mask, gap = floor_cover(hull.equations, near, tris, floor)
    if not mask.any():
        return False
    if tally is not None:
        tally['floor_points'] += int(mask.sum())
        tally['deepest'] = max(tally['deepest'], float(np.nanmax(gap[mask])))
    return True


def box_half():
    """The standing box's half sides (map units, player_hull MAXS - MINS halved)."""
    from player_hull import MAXS, MINS
    return (np.asarray(MAXS, float) - np.asarray(MINS, float)) / 2


def box_meets(tri, centres, half):
    """A bool per box centre of CENTRES (M x 3, map units): the box of half sides HALF round it meets the triangle TRI
    (3 x 3); separating axes (the box's 3 faces, the triangle's normal, the 9 edge crossings); touching meets."""
    v = tri[None, :, :] - centres[:, None, :]
    meets = np.ones(len(centres), bool)
    for k in range(3):
        meets &= (v[:, :, k].min(axis=1) <= half[k] + 1e-7) & (v[:, :, k].max(axis=1) >= -half[k] - 1e-7)
    edges = (tri[1] - tri[0], tri[2] - tri[1], tri[0] - tri[2])
    normal = np.cross(edges[0], edges[1])
    axes = [normal] + [np.cross(np.eye(3)[k], e) for e in edges for k in range(3)]
    for axis in axes:
        size = float(np.abs(axis).sum())
        if size <= 1e-9:
            continue
        r = float((np.abs(axis) * half).sum()) + 1e-7 * size
        p = v @ axis
        meets &= (p.min(axis=1) <= r) & (p.max(axis=1) >= -r)
    return meets


def open_room(tris, spacing=OPEN_ROOM_SPACING, cells=OPEN_ROOM_CELLS):
    """The opening rule's yardstick for the mesh TRIS (map units): (origin, spacing, open) with open a bool grid of the
    standing box's centres, True where the box meets no triangle and is reachable from outside the mesh's bounds
    through such positions (6 neighbours, SPACING apart: under every side of the box, so a step sweeps only the two
    boxes). The grid reaches a SPACING past the box round the mesh on every side but the bottom: its lowest layer has
    the box's bottom at the mesh's lowest point, and nothing is reached from under it (the model stands on the
    ground). A grid over CELLS is a ValueError."""
    from scipy import ndimage
    half = box_half()
    if spacing >= 2 * half.min():
        raise ValueError('open room: a spacing of %.2f is not under every side of the box' % spacing)
    pts = tris.reshape(-1, 3)
    lo = pts.min(axis=0) - half - spacing
    hi = pts.max(axis=0) + half + spacing
    lo[2] = pts[:, 2].min() + half[2]
    shape = np.floor((hi - lo) / spacing).astype(int) + 1
    if int(np.prod(shape, dtype=np.int64)) > cells:
        raise ValueError('open room: a grid of %s positions is over %d' % (shape.tolist(), cells))
    free = np.ones(shape, bool)
    for tri in tris:
        a = np.maximum(np.ceil((tri.min(axis=0) - half - lo) / spacing - 1e-9).astype(int), 0)
        b = np.minimum(np.floor((tri.max(axis=0) + half - lo) / spacing + 1e-9).astype(int), shape - 1)
        if (a > b).any():
            continue
        grid = np.meshgrid(*(np.arange(a[d], b[d] + 1) for d in range(3)), indexing='ij')
        idx = np.stack([g.ravel() for g in grid], axis=1)
        for start in range(0, len(idx), 1 << 17):
            part = idx[start:start + (1 << 17)]
            hit = part[box_meets(tri, lo + part * spacing, half)]
            free[hit[:, 0], hit[:, 1], hit[:, 2]] = False
    label, _ = ndimage.label(free, structure=ndimage.generate_binary_structure(3, 1))
    outside = np.unique(np.concatenate((label[0].ravel(), label[-1].ravel(), label[:, 0].ravel(),
                                        label[:, -1].ravel(), label[:, :, -1].ravel())))
    return lo, spacing, np.isin(label, outside[outside > 0])


_ROOMS = {}


def open_room_of(tris):
    """open_room of TRIS, kept for the mesh while its pieces are judged (one mesh at a time)."""
    import hashlib
    key = hashlib.sha256(np.ascontiguousarray(tris, dtype=np.float64).tobytes()).hexdigest()
    if key not in _ROOMS:
        _ROOMS.clear()
        _ROOMS[key] = open_room(tris)
    return _ROOMS[key]


def crosses_open(points, room, limit, tally=None):
    """True when the exact standing hull of the convex piece with POINTS (the piece grown by the standing box) holds an
    open position of ROOM (open_room) more than LIMIT deep; TALLY (a dict) counts those positions ('open_points') and
    the deepest ('open_deepest', map units)."""
    from prepare_mesh_bsp import standing_planes
    lo, spacing, opened = room
    half = box_half()
    p = np.asarray(points, float)
    a = np.maximum(np.ceil((p.min(axis=0) - half - lo) / spacing - 1e-9).astype(int), 0)
    b = np.minimum(np.floor((p.max(axis=0) + half - lo) / spacing + 1e-9).astype(int), np.array(opened.shape) - 1)
    if (a > b).any():
        return False
    idx = np.argwhere(opened[a[0]:b[0] + 1, a[1]:b[1] + 1, a[2]:b[2] + 1])
    if not len(idx):
        return False
    eq = standing_planes(p, None, exact=True)
    depth = -((lo + (idx + a) * spacing) @ eq[:, :3].T + eq[:, 3]).max(axis=1)
    deep = depth > limit
    if not deep.any():
        return False
    if tally is not None:
        tally['open_points'] = tally.get('open_points', 0) + int(deep.sum())
        tally['open_deepest'] = max(tally.get('open_deepest', 0.), float(depth.max()))
    return True


def collision_parts_floor(v, f, tolerance=2, plates=None, fill_plates=False, underside=None, underside_split=False,
                          surface_loss=None, surface_points='walkable', standing_room=None, floor_room=None,
                          record=None, floor_tris=None, open_room=None):
    """mesh_geometry.collision_parts with the floor rule (the module): the same pieces, rules and order (a test
    compares the two on meshes the rule leaves alone), and, with floor_room (a height, player_hull.STEP_HEIGHT) and
    PLATES, a piece that stands more than that over a walkable floor of the mesh (floor_cover), and with OPEN_ROOM too
    (a depth, OPEN_ROOM_DEPTH) a piece whose exact standing hull holds an open position of the mesh's standing box
    more than that deep (crosses_open, the opening rule), split at its median whatever its triangle count, the parts
    checked for holes (a point of the piece's triangles the old hull held and no new part holds), a failing split
    replaced by the authored plates of its triangles, failing plates a ValueError. RECORD (a dict): counts what the
    rule did ('split': pieces split, 'plates': pieces made authored plates, 'floor_points': floor points stood over,
    'deepest': the largest height a piece stood over a floor, map units; with OPEN_ROOM the opening rule's
    'open_split', 'open_plates', 'open_points': open positions crossed (per piece judged), 'open_deepest': the
    deepest, map units). FLOOR_TRIS (map units): the whole mesh's triangles when V, F is a part of it (its floors,
    ceilings, enclosure and open room); by default V, F's own."""
    results = []
    tris = v[f[:, :3], :3] * .25
    ceilings_ = mg._ceiling_samples(tris) if underside and plates is not None else None
    floors = mg._floor_samples(tris) if standing_room is not None and plates is not None else None
    rule = floor_room is not None and plates is not None
    opening = rule and open_room is not None
    hole_cache = {}
    tally = {'split': 0, 'plates': 0, 'floor_points': 0, 'deepest': 0., 'open_split': 0, 'open_plates': 0,
             'open_points': 0, 'open_deepest': 0.}
    if rule:
        mesh_tris = tris if floor_tris is None else floor_tris
        floor_pts = floor_points(mesh_tris)
    if opening:
        room = open_room_of(mesh_tris)

    def stands_over_floor(hull):
        return stands_over(hull, floor_pts, mesh_tris, floor_room, tally)

    def crosses_opening(points):
        return crosses_open(points, room, open_room, tally)

    def hole_points_of(ids):
        out = []
        for i in ids:
            i = int(i)
            if i not in hole_cache:
                hole_cache[i] = triangle_points(tris[i], FLOOR_ROOM_HOLE_SPACING)
            out.append(hole_cache[i])
        return np.concatenate(out) if out else np.zeros((0, 3))

    def as_plates(ids):
        for piece in mg.shell_collision_parts(v, f[np.array(ids, int)]):
            plates.append(len(results))
            results.append(piece)

    def halves(ids, samples):
        axis = np.argmax(np.ptp(samples, axis=0))
        order = np.argsort(samples[:, axis])
        mid = len(order) // 2
        return np.array(ids)[order[:mid]], np.array(ids)[order[mid:]]

    def holes(ids, eq, start):
        return lost_points(hole_points_of(ids), eq, results[start:])

    def split(ids, depth, held=False):
        p = np.unique(np.round(tris[ids].reshape(-1, 3) * 16) / 16, axis=0)
        offset = p.mean(axis=0)
        if len(p) < 3:
            return
        _, sig, axes = np.linalg.svd(p - offset, full_matrices=False)
        flat = sig[-1] < .15
        if flat:
            normal = axes[-1]
            p = np.vstack((p - normal * .2, p + normal * .2))
        dirs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
                        + [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
        choice = np.unique(np.argmax(p @ dirs.T, axis=0))
        candidate = p[choice]
        if len(candidate) >= 4 and np.linalg.matrix_rank(candidate - candidate[0]) == 3:
            hull = ConvexHull(candidate)
            if surface_loss is None:
                p = candidate
            elif surface_points == 'all':
                if float((p @ hull.equations[:, :3].T + hull.equations[:, 3]).max()) <= surface_loss:
                    p = candidate
                else:
                    hull = ConvexHull(p)
            else:
                p, hull = mg.surface_hull(candidate, mg.walkable_samples(tris[ids]), surface_loss)
        else:
            hull = ConvexHull(p)
        if held:
            # a part of a floor-rule split holds every point of its own triangles (held_hull)
            p, hull = held_hull(p, hole_points_of(ids))
        if plates is not None and flat:
            t = tris[ids]
            area = float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()) / 2
            if hull.volume / .4 - area > mg.HOLE_AREA:
                as_plates(ids)
                return
        samples = tris[ids].mean(axis=1)
        inside = -(samples @ hull.equations[:, :3].T + hull.equations[:, 3]).max(axis=1)
        error = float(inside.max())
        if error > tolerance and len(ids) > 4 and depth < 8:
            a, b = halves(ids, samples)
            split(a, depth + 1, held)
            split(b, depth + 1, held)
            return
        if error > tolerance and fill_plates and plates is not None and len(ids) <= 4 and \
                mg._invents_steep_face(hull, tris[ids]):
            as_plates(ids)
            return
        if ceilings_ is not None and len(ceilings_) and mg._closes_under_ceiling(hull, ceilings_, underside):
            if underside_split and len(ids) > 4 and depth < 8:
                a, b = halves(ids, samples)
                split(a, depth + 1, held)
                split(b, depth + 1, held)
                return
            as_plates(ids)
            return
        if floors is not None and len(floors) and mg._closes_over_floor(hull, floors, standing_room):
            if len(ids) > 4 and depth < 8:
                a, b = halves(ids, samples)
                split(a, depth + 1, held)
                split(b, depth + 1, held)
                return
            as_plates(ids)
            return
        judged = None
        if rule and stands_over_floor(hull):
            judged = ''
        elif opening and crosses_opening(p):
            judged = 'open_'
        if judged is not None:
            start, kept, before = len(results), len(plates), dict(tally)
            if len(ids) > 1 and depth < FLOOR_ROOM_SPLITS:
                a, b = halves(ids, samples)
                split(a, depth + 1, True)
                split(b, depth + 1, True)
                if not holes(ids, hull.equations, start):
                    tally[judged + 'split'] += 1
                    return
                # the hole check failed the split: its parts go, with what the rule did inside it
                del results[start:]
                del plates[kept:]
                tally.update(before)
            as_plates(ids)
            lost = holes(ids, hull.equations, start)
            if lost:
                raise ValueError('floor room: the authored plates of %d triangles leave %d surface points their '
                                 'convex piece held' % (len(ids), lost))
            tally[judged + 'plates'] += 1
            return
        results.append((p, hull, ids, error))
    for ids in mg.connected_components(v, f):
        split(ids, 0)
    if record is not None and rule:
        for key in ('split', 'plates', 'floor_points') + (OPEN_RECORD_KEYS if opening else ()):
            record[key] = record.get(key, 0) + tally[key]
        for key in ('deepest',) + (('open_deepest',) if opening else ()):
            record[key] = max(record.get(key, 0.), tally[key])
    return results


# the converter's own functions, whatever a floor-room worker swaps in while it runs
_PARTS = mg.collision_parts
_PIECES = mg.collision_pieces
RECORD_KEYS = ('split', 'plates', 'floor_points', 'again', 'unsplit', 'patched')
OPEN_RECORD_KEYS = ('open_split', 'open_plates', 'open_points')   # the opening rule's, with open_room only


def floor_parts(floor, record=None, open_room=None):
    """mesh_geometry.collision_parts for a profile with floor_room FLOOR (and OPEN_ROOM, the opening rule's depth):
    the piece-making call (with plates) made by collision_parts_floor (counting into RECORD), every other call (the
    fill tests, stair method 1's re-splits) by collision_parts."""
    def parts(v, f, tolerance=2, plates=None, **options):
        if plates is None:
            return _PARTS(v, f, tolerance, plates=plates, **options)
        return collision_parts_floor(v, f, tolerance, plates=plates, floor_room=floor, record=record,
                                     open_room=open_room, **options)
    return parts


def acted(record):
    """True when the floor rule changed a piece (RECORD of collision_parts_floor, collision_pieces_floor)."""
    return bool(record.get('split') or record.get('plates') or record.get('again') or record.get('open_split')
                or record.get('open_plates'))


def _merge(record, own):
    if record is None:
        return
    for key in RECORD_KEYS + tuple(k for k in OPEN_RECORD_KEYS if k in own):
        record[key] = record.get(key, 0) + own.get(key, 0)
    for key in ('deepest',) + (('open_deepest',) if 'open_deepest' in own else ()):
        record[key] = max(record.get(key, 0.), own.get(key, 0.))


def _pieces_with(parts, v, f, profile, stairs, visible):
    saved = mg.collision_parts
    mg.collision_parts = parts
    try:
        return _PIECES(v, f, profile, stairs, visible)
    finally:
        mg.collision_parts = saved


def close_holes(v, f, before, pieces):
    """The hole check over the whole mesh, against the method before: the surface points (FLOOR_ROOM_HOLE_SPACING
    apart) of every triangle that a piece of BEFORE held (within FLOOR_ROOM_OLD_HELD) and no piece of PIECES holds
    (within FLOOR_ROOM_HELD). A part the rule makes holds its own triangles, but a piece of the method before can also
    hold a neighbour's triangle that lies outside the neighbour's own piece (on Tel Aruhn's great arch 9 of a piece's
    18 triangles lie 8 to 21 units outside its hull); the rule's parts no longer reach it. Each triangle with such a
    point is added as its authored plate (mesh_geometry.shell_collision_parts), so no opening is made; plates that do
    not hold them stop the build (ValueError). Returns (pieces, the number of triangles added)."""
    tris = v[f[:, :3], :3] * .25
    pts, owner = [], []
    for i, t in enumerate(tris):
        q = triangle_points(t, FLOOR_ROOM_HOLE_SPACING)
        pts.append(q)
        owner.append(np.full(len(q), i))
    if not pts:
        return pieces, 0
    pts, owner = np.concatenate(pts), np.concatenate(owner)
    old = held_by(pts, before, FLOOR_ROOM_OLD_HELD)
    lost = old & ~held_by(pts, pieces)
    if not lost.any():
        return pieces, 0
    ids = np.unique(owner[lost])
    out = list(pieces) + mg.shell_collision_parts(v, f[ids])
    still = old & ~held_by(pts, out)
    if still.any():
        raise ValueError('floor room: %d surface points the pieces before held stay open after the authored plates of '
                         '%d triangles (one at %s)' % (int(still.sum()), len(ids),
                                                       np.round(pts[still][0] * 4).astype(int).tolist()))
    return out, len(ids)


def resplit_finished(v, f, pieces, floor, profile=None, record=None):
    """The rule once more over the finished PIECES: a piece the later rules made or rebuilt (the stair rules,
    mitigate_stairs, the visible treads) that stands more than FLOOR over a floor of the whole mesh, or with PROFILE's
    open_room crosses an opening of it more than that deep (crosses_open), is made again from its own triangles by
    collision_parts_floor (with the whole mesh's floors and open room and PROFILE's options of the piece-making call:
    tolerance, surface loss, underside and standing room, fill plates); a piece without triangles to make it from (an
    authored-ramp or riser plate the stair rules built) stays and is counted ('unsplit'). Returns (pieces, positions
    of authored plates among them, the number of pieces made again)."""
    profile = profile or {}
    options = {'fill_plates': True, 'underside': profile.get('underside_plates'),
               'underside_split': bool(profile.get('underside_split')), 'standing_room': profile.get('standing_room')}
    if profile.get('hull_surface_loss') is not None:
        options.update(surface_loss=profile['hull_surface_loss'],
                       surface_points=profile.get('hull_surface_points', 'walkable'))
    open_room = profile.get('open_room')
    if open_room is not None:
        options['open_room'] = open_room
    tolerance = profile.get('collision_tolerance', 2)
    tris = v[f[:, :3], :3] * .25
    points = floor_points(tris)
    room = open_room_of(tris) if open_room is not None else None
    out, plate_at, again = [], [], 0
    tally = {'split': 0, 'plates': 0, 'floor_points': 0, 'deepest': 0.}
    for piece in pieces:
        ids = np.asarray(piece[2], int) if piece[2] is not None else np.zeros(0, int)
        hull = piece[1] if piece[1] is not None else ConvexHull(np.asarray(piece[0], float))
        if not stands_over(hull, points, tris, floor, tally) and \
                (room is None or not crosses_open(piece[0], room, open_room, tally)):
            out.append(piece)
            continue
        if len(ids) and (ids.min() < 0 or ids.max() >= len(tris)):
            ids = ids[:0]
        if len(ids):
            # its triangles are the mesh's own only when they span the piece (a plate's ids number the triangles of
            # the part it was made from, not the mesh's)
            pts = np.asarray(piece[0], float)
            own = tris[ids].reshape(-1, 3)
            if (np.abs(pts.min(axis=0) - own.min(axis=0)).max() > .5
                    or np.abs(pts.max(axis=0) - own.max(axis=0)).max() > .5):
                ids = ids[:0]
        if len(ids) < 1:
            if record is not None:
                record['unsplit'] = record.get('unsplit', 0) + 1
            out.append(piece)
            continue
        plates = []
        made = collision_parts_floor(v, f[ids], tolerance, plates=plates, floor_room=floor, record=record,
                                     floor_tris=tris, **options)
        mine = set(plates)
        for k, (p, h, sub, error) in enumerate(made):
            if k in mine:
                plate_at.append(len(out))
            out.append((p, h, [int(ids[i]) for i in sub], error))
        again += 1
    return out, plate_at, again


def collision_pieces_floor(v, f, profile, stairs=None, visible=None, record=None):
    """mesh_geometry.collision_pieces with the floor rule for PROFILE's floor_room: (pieces, exact, note); without
    floor_room, collision_pieces exactly. When the rule changed a piece, the hole check runs over the whole mesh against
    the pieces of the method before (close_holes), and the mesh takes exact standing bevels (exact True): the bake's
    approximate (axial) bevels extend a sloped part's top plane up to half the box beyond its edge (on Tel Aruhn's
    great arch the rule's parts with approximate bevels still left 13 of 20 standable floor samples more than a step
    over the original's rest, 57 units at most; with exact bevels none, 27.1 at most). PROFILE's open_room (a depth,
    with floor_room only) adds the opening rule (crosses_open). RECORD (a dict) adds up what the rule did
    (RECORD_KEYS, 'deepest'; with open_room OPEN_RECORD_KEYS, 'open_deepest')."""
    floor = profile.get('floor_room')
    open_room = profile.get('open_room')
    if floor is None:
        if open_room is not None:
            raise ValueError('floor room: open_room without floor_room in the profile (the opening rule is an option '
                             'of the floor rule: a row of collision-open-room.json is a row of '
                             'collision-floor-room.json too)')
        return _PIECES(v, f, profile, stairs, visible)
    own = {}
    pieces, exact, note = _pieces_with(floor_parts(floor, own, open_room), v, f, profile, stairs, visible)
    pieces, _, own['again'] = resplit_finished(v, f, pieces, floor, profile, own)
    if acted(own) or own['again']:
        before = _pieces_with(_PARTS, v, f, profile, stairs, visible)[0]
        pieces, own['patched'] = close_holes(v, f, before, pieces)
        exact = True
        extra = ('floor room: %d pieces split, %d made authored plates, %d finished pieces made again, %d triangles '
                 'made plates by the hole check' % (own.get('split', 0), own.get('plates', 0), own['again'],
                                                    own['patched']))
        if own.get('open_split') or own.get('open_plates'):
            extra += ('; openings: %d pieces split, %d made authored plates'
                      % (own.get('open_split', 0), own.get('open_plates', 0)))
        note = extra if not note else note + '; ' + extra
    _merge(record, own)
    return pieces, exact, note


def _run_with_floor_room(task, worker):
    """WORKER(TASK) with the converter's collision_pieces (prepare_mesh_bsp's and mesh_geometry's, which stair method 1
    calls) made by collision_pieces_floor; a mesh the rule changed gets exact standing bevels in its lod
    (collision_bevels) and the rule's counts (floor_room)."""
    import prepare_mesh_bsp
    profile = task[2]
    if profile.get('floor_room') is None:
        raise ValueError('%s: a floor-room unit without floor_room in its profile' % task[1].get('source'))
    record = {}

    def pieces(v, f, profile, stairs=None, visible=None):
        return collision_pieces_floor(v, f, profile, stairs, visible, record=record)
    saved = prepare_mesh_bsp.collision_pieces, mg.collision_pieces
    prepare_mesh_bsp.collision_pieces = mg.collision_pieces = pieces
    try:
        out = worker(task)
    finally:
        prepare_mesh_bsp.collision_pieces, mg.collision_pieces = saved
    if acted(record):
        lod = out[4]
        lod.pop('collision_bevels_pieces', None)
        lod['collision_bevels'] = 'exact standing-box convex sum'
        lod['floor_room'] = {key: int(record.get(key, 0)) for key in RECORD_KEYS}
        lod['floor_room']['deepest'] = round(float(record['deepest']), 3)
        if profile.get('open_room') is not None:
            lod['floor_room'].update({key: int(record.get(key, 0)) for key in OPEN_RECORD_KEYS})
            lod['floor_room']['open_deepest'] = round(float(record.get('open_deepest', 0.)), 3)
    return out


def mesh_unit_floor(task):
    """The CHIM mesh unit of a mesh with floor_room (unit kind 'mesh-floor'): chim.build.mesh_unit with the floor
    rule."""
    from chim.build import mesh_unit
    return _run_with_floor_room(task, mesh_unit)


def mesh_unit_stair_floor(task):
    """The CHIM stair collision method 1 unit of a mesh with floor_room (unit kind 'mesh-stair-floor'):
    stair_mesh.mesh_unit_stair with the floor rule."""
    from stair_mesh import mesh_unit_stair
    return _run_with_floor_room(task, mesh_unit_stair)


WORKERS = {'mesh-floor': mesh_unit_floor, 'mesh-stair-floor': mesh_unit_stair_floor}
