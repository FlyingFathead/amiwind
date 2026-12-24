# SPDX-License-Identifier: GPL-3.0-only
"""The engine's placed collision for offline checks: engine/aga/src/chim/chim_placed_clip.c in Python, and a CHIM
room's collision traced with it as the engine traces a room placement (ROOM-SCENE-TRACES-HULL-NOT-TABLE-76).

A CHIM room places its store models with their full rotation (world format 0.8, chim.placed). The engine traces each
room placement through chim_chunks.c ChimChunks_ClipPlace: its model's piece table (lump 4 of the brush image,
chim.placed.piece_table: the convex collision pieces unexpanded, in the model's frame) placed by the record's matrix
(ChimPlaced_AnglesMatrix) and expanded there by the WORLD-ALIGNED box (ChimPlaced_TraceTable: the piece's own planes
moved out by the box, its axial and edge bevels); the stored hull, turned by the record's angles, only for a model whose
table the engine refuses (ChimPlaced_TableLoad) and for a trace that meets more pieces or planes than the engine's
scratch holds (CHIM_PLACED_SCRATCH_PIECES, CHIM_PLACED_SCRATCH_PLANES). chim.room_scene.RoomScene traces every placement
by that stored hull, so the box turns with the model: on a tilted placement that is not where the engine stands the
player. On the ramp ex_dwrv_wall40 of Arkngthand, Hall of Centrifuge (map ri0affe0bf72, reference 468521, scale 2,
angles -84.27 -90 -90), at local x -250 y 656 the box's middle stands at 366.11 on the turned hull and at 374.97 as the
engine traces it (the v0.0.76-dev2 build). RoomTableScene is RoomScene traced as the engine traces it.

Kept out of chim/room_scene.py on purpose: the room checks reach that module, and any edit of it moves their keys; this
module is reached only by what imports it. The tools that stand something on a room's collision trace it here: the
room actor bake (room_actor_bake._RoomFitter), the boot start check (direct_start.image_start_check) and the arrival
check (tp_arrivals), through room_collision and RoomTableScene (ROOM-TOOLS-TRACE-TURNED-HULL-76).

What differs from the engine, by design: double precision and the exact sine (the engine: single precision and
Q_SinCosDeg's table; a few millionths of a unit); the fraction is the exact crossing, without the engine's contact
margin (0.03125 over the sweep's speed along the plane), as audit_walkability.Scene.trace gives it for the stored hulls,
so both compare alike; a start inside a piece is fraction 0, as Scene.trace gives a start in solid (the engine:
startsolid, which its probes take as solid: aw_pathfind.c lr_floor). Not mirrored: the room's broad phase on each
placement's drawn box (chim_room.c ChimRoom_Clip), which only skips placements the trace cannot meet, and the placements
a script takes out of the room (unlinked).
"""
import math
import struct

from audit_walkability import Scene
from chim import format as F
from chim import placed as P
from chim.room_scene import RoomScene

PIECE_PLANES = 128          # chim_placed_clip.h CHIM_PLACED_PIECE_PLANES: a table with a larger piece is refused
SCRATCH_PLANES = 2048       # CHIM_PLACED_SCRATCH_PLANES: world planes one trace may expand
SCRATCH_PIECES = 64         # CHIM_PLACED_SCRATCH_PIECES: pieces one trace may meet
DIST_EPSILON = 0.03125      # chim_placed_clip.c PLACED_DIST_EPSILON (the engine's contact margin; not applied here)
FULL = 'over the scratch'   # PlacedTable.trace: the trace met more than the engine's scratch holds (stored hull then)


def _finite(f):
    """chim_placed_clip.c TableFinite"""
    return math.isfinite(f) and -1e7 < f < 1e7


def table_pieces(data):
    """The pieces of a piece table (a placed model's lump 4) as the engine loads them (ChimPlaced_TableLoad's checks):
    [(planes [(nx, ny, nz, d)], corners [(x, y, z)], edges [(plane a, plane b, corner)], (box mins, box maxs))], in the
    table's order; None when the engine refuses the table (its model then traces by its stored hull)."""
    data = bytes(data)
    if len(data) < P.PIECE_HEAD.size or data[:4] != P.PIECE_MAGIC:
        return None
    _, n, total, _ = P.PIECE_HEAD.unpack_from(data)
    head = P.PIECE_HEAD.size + n * P.PIECE_ENTRY.size
    if total > len(data) or n > 65535 or head > total:
        return None
    entries = [P.PIECE_ENTRY.unpack_from(data, P.PIECE_HEAD.size + k * P.PIECE_ENTRY.size) for k in range(n)]
    for np_, nc, ne, _, *box, at in entries:
        if at & 3 or at < head or at > total or 16 * np_ + 12 * nc + 6 * ne > total - at:
            return None
    out = []
    for np_, nc, ne, _, *box, at in entries:
        if np_ < 4 or nc < 4 or np_ > PIECE_PLANES:
            return None
        if not all(_finite(v) for v in box) or any(box[j] > box[j + 3] for j in range(3)):
            return None
        floats = struct.unpack_from('>%df' % (4 * np_ + 3 * nc), data, at)
        if not all(_finite(v) for v in floats):
            return None
        edges = struct.unpack_from('>%dH' % (3 * ne), data, at + 16 * np_ + 12 * nc)
        rows = [edges[3 * j:3 * j + 3] for j in range(ne)]
        if any(a >= np_ or b >= np_ or c >= nc for a, b, c in rows):
            return None
        out.append(([floats[4 * j:4 * j + 4] for j in range(np_)],
                    [floats[4 * np_ + 3 * j:4 * np_ + 3 * j + 3] for j in range(nc)], rows,
                    (tuple(box[:3]), tuple(box[3:]))))
    return out


def angles_matrix(angles):
    """ChimPlaced_AnglesMatrix: model to world for Quake angles (pitch, yaw, roll, degrees), rows the world axes"""
    return [[float(v) for v in row] for row in P.model_matrix(tuple(float(a) for a in angles))]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _turn(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2], m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def _reach(n, mins, maxs):
    """chim_placed_clip.c Reach: how far the box moves a plane of normal N out"""
    return -sum(n[k] * (mins[k] if n[k] >= 0 else maxs[k]) for k in range(3))


def prepare_piece(piece, m, origin, mins, maxs):
    """chim_placed_clip.c PreparePiece (scale 1): the world planes [(nx, ny, nz, d)] of one piece placed by M and
    ORIGIN and expanded by the box MINS..MAXS, in the engine's order (the axial bevels, the piece's own planes, its edge
    bevels)"""
    planes, corners, edges, _ = piece
    out = []

    def add(n, d):
        out.append((n[0], n[1], n[2], d + _reach(n, mins, maxs)))
    world = [tuple(origin[k] + w for k, w in enumerate(_turn(m, c))) for c in corners]
    for k in range(3):
        n = [0.0, 0.0, 0.0]
        n[k] = 1.0
        add(n, max(v[k] for v in world))
        n[k] = -1.0
        add(n, -min(v[k] for v in world))
    turned = []
    for pl in planes:
        w = _turn(m, pl)
        turned.append(w)
        add(w, pl[3] + _dot(w, origin))
    for a, b, c in edges:
        na, nb = turned[a], turned[b]
        e = (na[1] * nb[2] - na[2] * nb[1], na[2] * nb[0] - na[0] * nb[2], na[0] * nb[1] - na[1] * nb[0])
        corner = world[c]
        g = _dot(na, nb)
        if 1 - g * g < 1e-8:
            continue
        for k in range(3):
            # e x the unit axis k
            v = ((0.0, e[2], -e[1]), (-e[2], 0.0, e[0]), (e[1], -e[0], 0.0))[k]
            length = _dot(v, v)
            if length < 1e-10:
                continue
            length = 1 / math.sqrt(length)
            v = (v[0] * length, v[1] * length, v[2] * length)
            ca, cb = _dot(v, na), _dot(v, nb)
            if ca > 0.99999 or cb > 0.99999 or ca < -0.99999 or cb < -0.99999:
                continue
            for sign in (1.0, -1.0):
                # v = alpha n_a + beta n_b: both >= 0 means a facet
                if sign * (ca - g * cb) < -1e-6 or sign * (cb - g * ca) < -1e-6:
                    continue
                s = (sign * v[0], sign * v[1], sign * v[2])
                add(s, _dot(s, corner))
                break
    return out


def _span(planes, p1, p2):
    """chim_placed_clip.c PieceSpan: (enter, exit, inside at the start, the entering plane) of the segment inside one
    expanded piece, None when it misses the piece"""
    enter, leave, startout, plane = -1.0, 2.0, False, None
    for pl in planes:
        d1 = pl[0] * p1[0] + pl[1] * p1[1] + pl[2] * p1[2] - pl[3]
        d2 = pl[0] * p2[0] + pl[1] * p2[1] + pl[2] * p2[2] - pl[3]
        if d1 >= 0:
            startout = True
        if d1 >= 0 and d2 >= 0:
            return None
        if d1 < 0 and d2 < 0:
            continue
        f = d1 / (d1 - d2)
        if d1 > d2:
            if f > enter:
                enter, plane = f, pl
        elif f < leave:
            leave = f
    if not startout:
        enter = -1.0
    elif enter >= leave:
        return None
    return enter, leave, not startout, plane


def trace_pieces(pieces, start, end):
    """chim_placed_clip.c ChimPlaced_Trace over expanded pieces (lists of world planes): None for no hit, else
    {'fraction', 'normal', 'startsolid', 'allsolid'} (the exact crossing, without the contact margin)"""
    spans, startsolid, allsolid = [], False, False
    for planes in pieces[:64]:
        s = _span(planes, start, end)
        if s is None:
            continue
        if s[2]:
            startsolid = True
            if s[1] > 1:
                allsolid = True
        spans.append(s)
    if startsolid and not allsolid:
        # all solid: from the start, the spans inside the pieces join up past the end
        reach = max(s[1] for s in spans if s[2])
        grew = True
        while grew and reach <= 1:
            grew = False
            for s in spans:
                if not s[2] and s[0] < reach and s[1] > reach:
                    reach, grew = s[1], True
        if reach > 1:
            allsolid = True
    if allsolid:
        return {'fraction': 0.0, 'normal': (0.0, 0.0, 0.0), 'startsolid': True, 'allsolid': True}
    best, fraction = None, 1.0
    for i, s in enumerate(spans):
        if s[2] or s[3] is None:
            continue
        f = 0.0 if s[0] < 0 else s[0]
        if best is not None and f >= fraction:
            continue
        # the first entry from outside every piece
        if any(j != i and (t[2] or t[0] < f) and f <= t[1] for j, t in enumerate(spans)):
            continue
        best, fraction = s, f
    if best is None:
        return {'fraction': 1.0, 'normal': (0.0, 0.0, 0.0), 'startsolid': True, 'allsolid': False} if startsolid \
            else None
    return {'fraction': fraction, 'normal': tuple(best[3][:3]), 'startsolid': startsolid, 'allsolid': False}


class PlacedTable:
    """One placement's piece table (table_pieces' rows) placed by its record's ANGLES and ORIGIN and expanded by the
    world-aligned box MINS..MAXS, each piece prepared once, the first time a trace meets it (the planes do not depend
    on the trace), traced as ChimPlaced_TraceTable traces it: only the pieces whose turned box the swept box meets."""

    def __init__(self, pieces, angles, origin, mins, maxs):
        self.m = angles_matrix(angles)
        self.origin = tuple(float(v) for v in origin)
        self.mins, self.maxs = tuple(float(v) for v in mins), tuple(float(v) for v in maxs)
        self.pieces = []
        m, origin = self.m, self.origin
        for piece in pieces:
            blo, bhi = piece[3]
            lo, hi = [], []
            for i in range(3):
                # the piece's box turned into the world: its centre and |m| times its half sizes
                centre = origin[i] + sum(m[i][j] * (bhi[j] + blo[j]) * 0.5 for j in range(3))
                reach = sum(abs(m[i][j]) * (bhi[j] - blo[j]) * 0.5 for j in range(3))
                lo.append(centre - reach)
                hi.append(centre + reach)
            self.pieces.append([tuple(lo), tuple(hi), piece, None])
        self.lo = tuple(min((p[0][i] for p in self.pieces), default=0.0) for i in range(3))
        self.hi = tuple(max((p[1][i] for p in self.pieces), default=0.0) for i in range(3))

    def _planes(self, row):
        """ROW's expanded planes (lo, hi, piece, planes), prepared the first time"""
        if row[3] is None:
            row[3] = prepare_piece(row[2], self.m, self.origin, self.mins, self.maxs)
        return row[3]

    def met(self, start, end):
        """The expanded pieces the trace START END meets (the engine's broad phase on each piece's turned box)"""
        lo = [min(start[i], end[i]) + self.mins[i] - 1 for i in range(3)]
        hi = [max(start[i], end[i]) + self.maxs[i] + 1 for i in range(3)]
        return [self._planes(row) for row in self.pieces
                if row[1][0] >= lo[0] and row[0][0] <= hi[0] and row[1][1] >= lo[1] and row[0][1] <= hi[1] and
                row[1][2] >= lo[2] and row[0][2] <= hi[2]]

    def trace(self, start, end):
        """trace_pieces' result over the pieces the trace meets, or FULL when they do not fit the engine's scratch
        (the engine then traces the placement's stored hull)"""
        pieces = self.met(start, end)
        if len(pieces) > SCRATCH_PIECES or sum(len(p) for p in pieces) > SCRATCH_PLANES:
            return FULL
        return trace_pieces(pieces, start, end)


class RoomTableScene(RoomScene):
    """A CHIM room's collision as the engine traces it (chim_chunks.c ChimChunks_ClipPlace for every room placement):
    the room map's own world and clip models as RoomScene traces them, and each placement by its model's piece table
    (PlacedTable) with the world-aligned box of HULL (1: the standing box, player_hull.MINS..MAXS; 0: a point); the
    stored hull turned by the record's angles (RoomScene's) for a model whose table the engine refuses and for a trace
    over the engine's scratch. The first hit in the room's order, as the engine merges them (AW_MergeCollisionTrace)."""

    COLLISION = ('store models as the engine traces a room placement: its piece table placed by the record\'s matrix and '
                 'expanded by the world-aligned box (chim_placed_clip.c), the stored hull turned by the record angles '
                 'for a model without a usable table')

    def __init__(self, map_path, hull=1):
        from pathlib import Path
        from chim.room_records import installed_room, store_model_images
        from player_hull import MINS, MAXS
        super().__init__(map_path, hull=hull)
        room = installed_room(map_path)
        placements = room['placements']
        images = store_model_images(Path(map_path).parent.parent, room['store'], [p['model'] for p in placements])
        tables = {model: table_pieces(F.read_brush_image(image)[4]) for model, image in images.items()}
        self.box = (MINS, MAXS) if hull == 1 else ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        first = len(self.brushes) - len(placements)
        self.shell = self.brushes[:first]
        # an empty table is a usable one (ChimPlaced_TableLoad takes it): the placement then collides with nothing
        self.places = [(PlacedTable(tables[p['model']], p['angles'], p['origin'], *self.box)
                        if tables[p['model']] is not None else None, brush)
                       for p, brush in zip(placements, self.brushes[first:])]
        self.tabled = sum(1 for shape, _ in self.places if shape is not None)
        self.table_traces = self.over_scratch = 0

    def trace(self, start, end):
        return trace_room(self, start, end, self.shell, self.places)


class _Brushes(Scene):
    """A scene's own data (its __dict__, shared, not copied) traced by its stored hulls over the brushes in _only"""

    def _trace_brushes(self, start, end):
        return self._only


def _hull_trace(scene, brushes, start, end):
    """audit_walkability.Scene.trace of SCENE over BRUSHES alone, by their stored hulls"""
    view = _Brushes.__new__(_Brushes)
    view.__dict__ = scene.__dict__
    keep = scene.__dict__.get('_only')
    scene.__dict__['_only'] = brushes
    try:
        return Scene.trace(view, start, end)
    finally:
        scene.__dict__['_only'] = keep


def trace_room(scene, start, end, shell, places):
    """A room's trace as the engine merges it (RoomTableScene.trace): SHELL, the room map's own brushes, by their
    stored hulls, then PLACES ((PlacedTable or None, brush)) each by its table, or by its stored hull turned by the
    record angles when it has no usable table or the trace is over the engine's scratch; the first hit. SCENE: a
    RoomTableScene, or a scene with its data (room_actor_bake's support scenes pass the brushes near a trace)."""
    best = _hull_trace(scene, shell, start, end)
    if best is not None and best['fraction'] <= 0:
        return best
    mins, maxs = scene.box
    lo = [min(start[i], end[i]) + mins[i] - 1 for i in range(3)]
    hi = [max(start[i], end[i]) + maxs[i] + 1 for i in range(3)]
    for shape, brush in places:
        if shape is not None:
            # no piece's turned box within the swept box (the engine's broad phase, for all pieces at once)
            if shape.hi[0] < lo[0] or shape.lo[0] > hi[0] or shape.hi[1] < lo[1] or shape.lo[1] > hi[1] or \
                    shape.hi[2] < lo[2] or shape.lo[2] > hi[2]:
                continue
            hit = shape.trace(start, end)
            if hit is not FULL:
                scene.table_traces += 1
                if hit is not None and hit['startsolid']:
                    return {'fraction': 0.0, 'normal': (0.0, 0.0, 0.0), 'reference': brush[3]}
                if hit is not None and hit['fraction'] < 1 and (best is None or hit['fraction'] < best['fraction']):
                    best = {'fraction': hit['fraction'], 'normal': hit['normal'], 'reference': brush[3]}
                continue
            scene.over_scratch += 1
        hit = _hull_trace(scene, [brush], start, end)
        if hit is not None and (best is None or hit['fraction'] < best['fraction']):
            best = hit
            if best['fraction'] <= 0:
                return best
    return best


def room_collision(map_path):
    """arrival_spot.Collision of a CHIM room map as the engine traces it: the standing box by RoomTableScene (hull 1),
    the point contents (Collision.contents, the dry test) by the room map's own world, which RoomScene's point hull
    holds (no placement takes part in a point's contents)."""
    from arrival_spot import Collision
    collision = Collision.__new__(Collision)
    collision.hull = RoomTableScene(map_path, hull=1)
    collision.point = RoomScene(map_path, hull=0)
    return collision
