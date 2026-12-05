#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""World-wide audit of the plants that grow on another object (FLORA-SUPPORT, HARVEST-HYPHA-FACIA-FLOATING-65,
FUNGI-FLOATING-62): every bracket fungus of the base master (models named *shelffungus*), the object it sits on in
the original (its support: the nearest placed model by surface distance, a tree trunk, a log or a rock) and how
far it is from that support in the original and in the built CHIM world.

For each plant:

- original gap: the smallest distance from the plant's own vertices (its reference transform) to the triangles of
  the placed models near it, all read from your own game files as the converter reads them
  (tools/mesh_export.load_mesh), in Quake units (Morrowind units x 0.25);
- built gap: the same distance to the triangles the CHIM world draws in the plant's own frame (every placement's
  model image, at its origin and yaw), the plant itself and other bracket fungi left out;
- support gap: the distance to the built placement of the original support (by its reference number), or
  "missing" when the frame does not place it.

THE FRAME a plant is measured in is the one the player stands in at the plant: its cell's own frame, or, for a cell
without one (the cells a town frame covers: Seyda Neen's and Balmora's frames span several cells each), the frame
whose area holds the plant and that owns its support (HARVEST-HYPHA-FACIA-FLOATING-65: looked up by the cell alone,
the 101 plants of those cells were never measured, a reported Seyda Neen spot among them).

THE SEAT RULE (one rule for every plant): a plant that touches its support in the original touches the support the
CHIM world draws. When its pose (the original's, plus an earlier measured seat of config/flora-support.json) leaves
it off the drawn support, it is moved from its original pose along the original support's surface normal at the
point where it touches the original (inward), onto the drawn support's surface, a quarter unit short; where that line
meets no drawn face, or only one more than twice as far as the drawn support's nearest point (the reduction left no
face where the original's was), onto that nearest point. A plant that touches with its pose is not moved. The
image step applies these seats to the harvest catalogues (tools/build_aga.py flora_support_check, the report's
"seats"), so a plant always sits on the trunk this build draws, whatever the reduction made of it.

A plant is FLOATING when, with its seat, its built gap is over the tolerance while its original gap is within it:
its support is not drawn (left out, or drawn as a sprite: a sprite has no trunk surface) or no seat within the
table's bound reaches it. Prints one line per floating plant, counts by model and region, and the cause per plant,
and exits 1 when more than --max-floating plants float. Read only; cells run on a process pool (--jobs).

    python3 tools/chim/flora_support_audit.py CHIM_WORLD_DIR --data-files DIR [--json OUT] [--jobs N]
        [--tolerance 2.0] [--max-floating 0] [--no-snap]
"""
import argparse
import json
import math
import os
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

QUAKE = 0.25
CELL = 8192.0
TOLERANCE = 2.0              # Quake units (8 original units): a seated plant touches its support
NEAR = 64.0                  # original units: supports are looked for within this of the plant's box
SUPPORTED = re.compile(r'(^|/)flora_[a-z]+_shelffungus_\d+\.nif$')
MAX_PLANT_POINTS = 96
SHORT = 0.25                 # Quake units: a seated plant stops this far short of the drawn surface
MAX_SEAT = 256.0             # original units per axis: the bound of a seat (tools/flora_support.py refuses more)
FRAME_CACHE = 3              # frames a worker keeps loaded (a town frame serves the many cells it covers)
COLLISION_ONLY = '#collision_only'

_STATE = {}


def is_supported_plant(model):
    """A model that grows on another object (the bracket fungi on tree trunks and logs)."""
    return bool(SUPPORTED.search(str(model).replace('\\', '/').lower()))


def mesh_source(model):
    return 'meshes/' + str(model).replace('\\', '/').lower()


# ---------------------------------------------------------------- geometry


def rotation(rot):
    """The reference rotation as the converter applies it (prepare_scenery.reference_rotation)."""
    import numpy as np
    x, y, z = [-a for a in rot]
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rx @ ry @ rz


def place(points, ref):
    import numpy as np
    return np.asarray(points, float) @ rotation(ref['rotation_radians']).T * ref.get('scale', 1.0) \
        + np.asarray(ref['position'], float)


def brush_triangles(image):
    """Triangles (n x 3 x 3) of every face of a CHIM brush image (fan per face)."""
    import numpy as np
    from chim import format as F
    lumps = F.read_brush_image(image)
    verts = np.array(list(struct.iter_unpack('<3f', lumps[3])), float).reshape(-1, 3)
    edges = list(struct.iter_unpack('<HH', lumps[12]))
    surf = [v[0] for v in struct.iter_unpack('<i', lumps[13])]
    tris = []
    for f in struct.iter_unpack('<HhihH4Bi', lumps[7]):
        try:
            idx = [edges[e][0] if e >= 0 else edges[-e][1] for e in surf[f[2]:f[2] + f[3]]]
        except IndexError:
            continue
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    if not tris or not len(verts):
        return np.zeros((0, 3, 3))
    t = np.array(tris, int)
    t = t[(t < len(verts)).all(axis=1)]
    return verts[t]


def placed_triangles(tris, origin, yaw):
    """A CHIM placement's triangles in frame-local units: the model image turned by yaw (degrees, about z) and
    moved to the origin (the engine's entity angles: pitch and roll are baked into the model variant)."""
    import numpy as np
    a = math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return tris @ r.T + np.asarray(origin, float)


def point_triangle_distance(points, tris, with_triangle=False):
    """Smallest distance from any of points (p x 3) to any triangle (t x 3 x 3); inf when there are none.
    Returns (distance, plant point, support point), and the triangle's index as a fourth value with_triangle."""
    import numpy as np
    if not len(points) or not len(tris):
        return (math.inf, None, None, None) if with_triangle else (math.inf, None, None)
    p = np.asarray(points, float)[:, None, :]
    a, b, c = (tris[None, :, k, :] for k in range(3))
    ab, ac, ap = b - a, c - a, p - a
    d1 = (ab * ap).sum(-1); d2 = (ac * ap).sum(-1)
    bp = p - b; d3 = (ab * bp).sum(-1); d4 = (ac * bp).sum(-1)
    cp = p - c; d5 = (ab * cp).sum(-1); d6 = (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-12, 1e-12, denom)
    v = vb / denom; w = vc / denom
    closest = a + ab * v[..., None] + ac * w[..., None]            # inside the face
    # edges and corners where the projection falls outside
    def seg(p0, p1):
        d = p1 - p0
        t = np.clip(((p - p0) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
        return p0 + d * t[..., None]
    inside = (va >= 0) & (vb >= 0) & (vc >= 0)
    cands = [np.where(inside[..., None], closest, np.inf)]
    for p0, p1 in ((a, b), (b, c), (c, a)):
        cands.append(seg(np.broadcast_to(p0, closest.shape), np.broadcast_to(p1, closest.shape)))
    best = (math.inf, None, None, None)
    for q in cands:
        d = np.sqrt(((p - q) ** 2).sum(-1))
        d = np.where(np.isfinite(d), d, np.inf)
        i = np.unravel_index(int(np.argmin(d)), d.shape)
        if float(d[i]) < best[0]:
            best = (float(d[i]), np.asarray(points, float)[i[0]], q[i].copy(), int(i[1]))
    return best if with_triangle else best[:3]


def point_triangle_closest(points, tris, step=2048, with_triangle=False):
    """(distance, plant point, support point) of the closest pair; (inf, None, None) when there are no triangles.
    with_triangle: also the index of the support triangle in tris, as a fourth value."""
    best = (math.inf, None, None, None)
    for i in range(0, len(tris), step):
        found = point_triangle_distance(points, tris[i:i + step], with_triangle=True)
        if found[0] < best[0]:
            best = found[:3] + (found[3] + i,)
    return best if with_triangle else best[:3]


def ray_hit(origin, direction, tris):
    """The smallest t >= 0 at which origin + t * direction meets one of the triangles (t x 3 x 3), either side of a
    face; None when the ray meets none."""
    import numpy as np
    if not len(tris):
        return None
    o, d = np.asarray(origin, float), np.asarray(direction, float)
    a = tris[:, 0]
    e1, e2 = tris[:, 1] - a, tris[:, 2] - a
    p = np.cross(d, e2)
    det = (e1 * p).sum(-1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = o - a
    u = (s * p).sum(-1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(-1) * inv
    t = (e2 * q).sum(-1) * inv
    hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t >= 0)
    return float(t[hit].min()) if hit.any() else None


def support_normal(points, tris, into=None):
    """(contact point, outward unit normal) of a plant (points, p x 3) on its original support (tris, t x 3 x 3): the
    plant's point nearest the support and the normal of the support face there, turned towards the plant (a bracket
    fungus grows out of the bark, so the normal points from the trunk into the fungus), or, with `into` (a direction
    not square to the face), turned against it, so the line along the inward normal goes that way: the seat rule passes
    the direction to the
    drawn support, because a fungus set into the bark can have its centre behind the face it touches (on Seyda Neen's
    tree 266728 the fungi 266734 and 266735 touch the same face, their centres on its two sides, measured on the
    v0.0.72-dev4 world). The normal is None when the face has no area and the plant sits exactly on it."""
    import numpy as np
    _, p, q, k = point_triangle_closest(points, tris, with_triangle=True)
    if p is None:
        return None, None
    a, b, c = tris[k]
    n = np.cross(b - a, c - a)
    if np.linalg.norm(n) < 1e-9:
        n = p - q
    length = float(np.linalg.norm(n))
    if length < 1e-9:
        return p, None
    n = n / length
    along = float(np.dot(n, np.asarray(into, float))) if into is not None else 0.0
    if abs(along) > 1e-9:
        if along > 0:
            n = -n
    elif float(np.dot(n, np.asarray(points, float).mean(axis=0) - q)) < 0:
        n = -n
    return p, n


GRAZE = 2.0                  # the normal line is used only when no longer than GRAZE x the straight distance


def snap_seat(points, original_tris, centre, drawn_tris):
    """THE SEAT RULE: (seat in original units, 'normal' | 'closest') that puts a plant (points: its original pose,
    original units) on the support the CHIM world draws (drawn_tris: frame-local Quake units; centre: the frame's
    centre in Quake units), or None when no seat within MAX_SEAT reaches it.

    'normal': from the plant's contact point with its original support (original_tris), along the original's surface
    normal there, on the side towards the drawn support, onto the first drawn face, SHORT units before it. Used where
    that line meets a drawn face no farther than GRAZE times the straight distance from the plant to the drawn support
    (a longer line slides the plant along the trunk); else 'closest': the plant's point nearest the drawn support onto
    the drawn support's nearest point, SHORT units before it. Fungi that touch the same face of the original and take
    the normal line move by the same seat, so such a cluster stays together. Measured on the v0.0.72-dev4 world (5
    December 2026), on the reduced trunks the normal line runs 1.1 to 2.4 times the straight distance."""
    import numpy as np
    if not len(drawn_tris) or not len(original_tris):
        return None
    pw = np.asarray(points, float)
    d, pp, qq = point_triangle_closest(pw * QUAKE - centre, drawn_tris)
    if not math.isfinite(d):
        return None
    candidates = []
    contact, normal = support_normal(pw, original_tris, into=(qq - pp) if d > 0 else None)
    t = ray_hit(contact * QUAKE - centre, -normal, drawn_tris) if normal is not None else None
    if t is not None and t <= GRAZE * d + SHORT:
        candidates.append((-normal * max(t - SHORT, 0.0) / QUAKE, 'normal'))
    candidates.append(((qq - pp) * (max(d - SHORT, 0.0) / d if d > 0 else 0.0) / QUAKE, 'closest'))
    for move, how in candidates:
        seat = [round(float(v), 2) for v in move]
        if max(abs(v) for v in seat) <= MAX_SEAT:
            return seat, how
    return None


def chunked_distance(points, tris, step=2048):
    return point_triangle_closest(points, tris, step)[0]


def box_of(points):
    import numpy as np
    p = np.asarray(points, float)
    return p.min(axis=0), p.max(axis=0)


def boxes_near(a, b, margin):
    return all(a[0][k] - margin <= b[1][k] and b[0][k] - margin <= a[1][k] for k in range(3))


# ---------------------------------------------------------------- original data


def read_master(data_files):
    """(objects {id: (type, model)}, exterior references [ref + cell, region]) of the base master."""
    from mwad.audit import cell_data, normpath, records, string, subrecords
    from mwad.masters import master_path
    from mwad.paths import resolve_data_files
    master = master_path(resolve_data_files(data_files), ['Morrowind.esm']).read_bytes()
    objects, refs = {}, []
    for tag, flags, payload in records(master):
        if tag == 'CELL':
            cell = cell_data(list(subrecords(payload)))
            if cell['flags'] & 1:
                continue
            for r in cell['refs']:
                if r.get('deleted') or 'position' not in r:
                    continue
                refs.append(dict(r, cell=[cell['x'], cell['y']], region=cell['region']))
        elif tag in ('STAT', 'CONT', 'ACTI', 'DOOR', 'LIGH', 'MISC'):
            fields = dict(subrecords(payload))
            if 'NAME' in fields and 'MODL' in fields and 'DELE' not in fields:
                objects[string(fields['NAME']).lower()] = (tag, normpath(string(fields['MODL'])))
    out = []
    for r in refs:
        obj = objects.get(r.get('id', '').lower())
        if obj:
            out.append(dict(r, type=obj[0], model=obj[1]))
    return out


def mesh_points(data_files, model, cache):
    """(vertices m x 3, triangles t x 3 x 3) of an original model in its own space (Morrowind units)."""
    if model not in cache:
        import numpy as np
        try:
            # mesh_export.load_mesh's own steps, with one archive reader for the whole run
            from prepare_scenery import model_geometry, nif_reader
            from mwad.scene import unpack_geometry
            from world_estimate_data import MeshSource
            if 'source' not in _STATE:
                _STATE['source'], _STATE['nif'] = MeshSource(data_files), nif_reader()
            raw, _ = _STATE['source'].read(mesh_source(model))
            packet, _, _, _ = model_geometry(raw, _STATE['nif'], repair_uv=True)
            v, f, _ = unpack_geometry(packet)
            v = np.asarray(v, float)[:, :3]
            f = np.asarray(f, int)[:, :3] if len(f) else np.zeros((0, 3), int)
            cache[model] = (v, v[f] if len(f) else np.zeros((0, 3, 3)))
        except Exception as e:          # a model the converter cannot read draws nothing in the build either
            cache[model] = (np.zeros((0, 3)), np.zeros((0, 3, 3)), str(e)[:120])
    return cache[model][:2]


# ---------------------------------------------------------------- per frame


def frame_areas(world):
    """[{index, cell, box (x0, x1, y0, y1) in original units, chunks}] of every frame of a CHIM world, from the frame
    files' headers (the index of a frame is its place among the world's FRAM files, as load_frame takes it)."""
    from chim import format as F
    from chim import reach  # noqa: F401  (format 0.8+ headers)
    root = Path(world) / 'chim'
    _, files, _, _ = F.read_index((root / 'world.cwi').read_bytes())
    out = []
    for i, f in enumerate(x for x in files if x['kind'] == b'FRAM'):
        frame = F.read_frame((root / f['path']).read_bytes())[0]
        x0 = frame['centre'][0] + frame['low'][0] / QUAKE
        y0 = frame['centre'][1] + frame['low'][1] / QUAKE
        out.append(dict(index=i, cell=tuple(f['cell']), chunks=frame['nx'] * frame['ny'],
                        box=(x0, x0 + frame['grain'] * frame['nx'] / QUAKE,
                             y0, y0 + frame['grain'] * frame['ny'] / QUAKE)))
    return out


def frame_candidates(cell, position, areas):
    """The frames a plant at position (original units) of cell may be seen in, the likeliest first: its cell's own
    frame alone when there is one; otherwise every frame whose area holds the position, the largest first (a town
    frame covers its cells whole; a neighbour's apron only reaches in). audit_cell picks among them by its support."""
    own = [a['index'] for a in areas if a['cell'] == tuple(cell)]
    if own:
        return own[:1]
    x, y = position[0], position[1]
    holding = [a for a in areas if a['box'][0] <= x < a['box'][1] and a['box'][2] <= y < a['box'][3]]
    return [a['index'] for a in sorted(holding, key=lambda a: (-a['chunks'], a['index']))]


def _init(world, data_files, tolerance=TOLERANCE, snap=True):
    from chim import format as F
    from chim import reach  # noqa: F401  (format 0.8+ headers)
    root = Path(world) / 'chim'
    _, files, mdir, _ = F.read_index((root / 'world.cwi').read_bytes())
    from flora_support import seats
    _STATE.update(world=str(world), data_files=data_files, mdir=mdir, meshes={}, images={}, seats=seats(),
                  tolerance=tolerance, snap=snap, frame_cache={})


def _frame(fi):
    """A loaded frame (kept in a small per-worker cache): its centre (Quake units), every placement with its model
    name and record, and the references it owns and places."""
    import numpy as np
    from chim.validate import load_frame
    cache = _STATE['frame_cache']
    if fi not in cache:
        (_, frame, chunks), models = load_frame(_STATE['world'], fi)
        mdir = _STATE['mdir']
        built, owned, placed = [], set(), set()
        for c in chunks:
            for kind in ('owned', 'reach'):
                for r in c[kind]:
                    name = mdir[r['model']]['name'] if r['model'] < len(mdir) else '?'
                    built.append((r, name, models.get(r['model'])))
                    placed.add(r['ref'])
                    if kind == 'owned':
                        owned.add(r['ref'])
        while len(cache) >= FRAME_CACHE:
            cache.pop(next(iter(cache)))
        cache[fi] = dict(cell=tuple(frame['cell']), centre=np.array(list(frame['centre']) + [0.0]) * QUAKE,
                         built=built, owned=owned, placed=placed)
    return cache[fi]


def choose_frame(candidates, host, frame=None):
    """The frame of candidates the plant is measured in: the first that owns its support, else the first that places
    it, else the first. frame: index -> its loaded record (default _frame)."""
    frame = frame or _frame
    if len(candidates) > 1 and host is not None:
        for key in ('owned', 'placed'):
            for fi in candidates:
                if host['number'] in frame(fi)[key]:
                    return fi
    return candidates[0]


def _image(key, model):
    import numpy as np
    images = _STATE['images']
    if key not in images:
        try:
            images[key] = brush_triangles(model['image'])
        except ValueError:
            images[key] = np.zeros((0, 3, 3))
    return images[key]


def measure_built(pw, seat, frame, host, number):
    """The plant (pw: its original pose, original units) with seat (original units) in a loaded frame: its gap to every
    drawn placement near it (the plant and other bracket fungi left out) and to its support's drawn placements.
    Returns dict(gap, support_gap, support_built, support_moved, support_tris: the support's drawn faces in the frame,
    collision-only models left out (a sprite tree draws no trunk))."""
    import numpy as np
    centre = frame['centre']
    local = pw * QUAKE - centre + np.asarray(seat, float) * QUAKE
    lbox = box_of(local)
    bgap, sgap, sname, smoved, stris = math.inf, None, None, None, []
    for r, name, m in frame['built']:
        if r['ref'] == number or 'shelffungus' in name or m is None:
            continue
        is_host = bool(host) and r['ref'] == host['number']
        if not is_host and not boxes_near((r['box'][0], r['box'][1]), lbox, NEAR * QUAKE):
            continue
        tw = placed_triangles(_image(r['model'], m), r['origin'], r['yaw'])
        d = point_triangle_closest(local, tw)[0]
        bgap = min(bgap, d)
        if is_host:
            if COLLISION_ONLY not in name and len(tw):
                stris.append(tw)
            want = np.asarray(host['position'], float) * QUAKE - centre
            moved = float(np.linalg.norm(np.asarray(r['origin'], float) - want))
            if sgap is None or d < sgap:
                sgap, sname, smoved = d, name, moved
    return dict(gap=bgap, support_gap=sgap, support_built=sname, support_moved=smoved,
                support_tris=np.concatenate(stris) if stris else np.zeros((0, 3, 3)))


def audit_cell(task):
    """Rows for the supported plants of one cell, each measured in the frame it is seen in (frame_candidates,
    choose_frame), with the seat the image applies (THE SEAT RULE, snap_seat)."""
    import numpy as np
    cell, plants, near = task
    st = _STATE
    tol = st.get('tolerance', TOLERANCE)
    rows = []
    for p in plants:
        pv, _ = mesh_points(st['data_files'], p['model'], st['meshes'])
        if not len(pv):
            rows.append(dict(number=p['number'], id=p['id'], cell=cell, region=p['region'], status='unreadable'))
            continue
        step = max(1, len(pv) // MAX_PLANT_POINTS)
        pw = place(pv[::step], p)
        pbox = box_of(pw)
        # original support: the nearest placed model by surface distance
        best = (math.inf, None, None)
        for q in near:
            if q['number'] == p['number'] or is_supported_plant(q['model']):
                continue
            if max(abs(q['position'][k] - p['position'][k]) for k in range(2)) > 3 * CELL / 8:
                continue
            qv, qt = mesh_points(st['data_files'], q['model'], st['meshes'])
            if not len(qt):
                continue
            qw = place(qv, q)
            if not boxes_near(box_of(qw), pbox, NEAR):
                continue
            tw = qt @ rotation(q['rotation_radians']).T * q.get('scale', 1.0) + np.asarray(q['position'], float)
            d = chunked_distance(pw, tw) * QUAKE
            if d < best[0]:
                best = (d, q, tw)
        orig_gap, host, host_tris = best
        row = dict(number=p['number'], id=p['id'], model=p['model'], cell=cell, region=p['region'],
                   position=[round(v, 1) for v in p['position']], original_gap=round(orig_gap, 2),
                   support=(dict(number=host['number'], id=host['id'], model=host['model']) if host else None))
        if not p.get('frames'):
            row.update(status='no-frame')
            rows.append(row)
            continue
        frame = _frame(choose_frame(p['frames'], host))
        # where the build draws the plant: the original pose plus its earlier measured seat
        # (config/flora-support.json), original units
        table = [float(v) for v in st['seats'].get(p['number'], (0.0, 0.0, 0.0))]
        m = measure_built(pw, table, frame, host, p['number'])
        applied, method = (table, 'table') if any(table) else (None, None)
        before = None
        if (st.get('snap', True) and host is not None and orig_gap <= tol and not m['gap'] <= tol
                and len(m['support_tris'])):
            # THE SEAT RULE: off its drawn support, the plant goes onto it along the original's normal
            found = snap_seat(pw, host_tris, frame['centre'], m['support_tris'])
            if found is not None:
                again = measure_built(pw, found[0], frame, host, p['number'])
                if again['gap'] <= tol:
                    before = m['gap']
                    m, (applied, method) = again, found
        row.update(frame=list(frame['cell']),
                   built_gap=round(m['gap'], 2) if math.isfinite(m['gap']) else None,
                   support_gap=(round(m['support_gap'], 2) if m['support_gap'] is not None
                                and math.isfinite(m['support_gap']) else None),
                   support_built=m['support_built'],
                   support_moved=round(m['support_moved'], 2) if m['support_moved'] is not None else None,
                   seat=[round(v, 2) for v in table] if any(table) else None,
                   seat_applied=[round(float(v), 2) for v in applied] if applied is not None else None,
                   seat_method=method,
                   built_gap_before=(round(before, 2) if before is not None and math.isfinite(before) else None))
        rows.append(row)
    return rows


def _progress(results, total, t0):
    done, last = 0, time.monotonic()
    for out in results:
        done += 1
        if time.monotonic() - last > 5 or done == total:
            last = time.monotonic()
            print('  %d / %d cells, %.0f s' % (done, total, last - t0), flush=True)
        yield out


def classify(row, tol):
    if row.get('status') in ('unreadable', 'no-frame'):
        return row['status']
    og, bg = row['original_gap'], row.get('built_gap')
    if og > tol:
        return 'unsupported-in-original'
    if bg is not None and bg <= tol:
        return 'seated'
    if '#collision_only' in (row.get('support_built') or ''):
        return 'floating: support drawn as a sprite'
    if row['support_gap'] is None:
        return 'floating: support not placed'
    if (row.get('support_moved') or 0) > tol:
        return 'floating: support moved'
    return 'floating: support reduced away'


ABOUT = ('Plants that grow on another object. mesh_hosts: the trees, logs and other plants a bracket fungus sits on in '
         'the original that a route would draw as a sprite: they are drawn as a mesh, so the fungus has a surface to '
         'sit on. seats (original units): shifts measured on earlier builds that put a fungus on its drawn support; '
         'the image step keeps a seat that still holds and seats every other fungus on the support its own CHIM world '
         'draws, along the original support\'s surface normal (the seat rule). known_floating: plants the check '
         'reports without failing, each with its reason. Measured and checked by tools/chim/flora_support_audit.py.')


def host_needed(row, tol=TOLERANCE):
    """The support a row's plant needs drawn as a mesh, or None: its original support is drawn as a sprite (only its
    collision is placed) or not placed at all, and it is a plant model (a tree, a log: meshes/f/) that a flora route
    may draw as a sprite."""
    support = row.get('support')
    if not support or row.get('original_gap') is None or row['original_gap'] > tol:
        return None
    if row['verdict'] not in ('floating: support drawn as a sprite', 'floating: support not placed'):
        return None
    return support if str(support.get('model', '')).replace('\\', '/').lower().startswith('f/') else None


def write_config(path, rows, tol=TOLERANCE):
    """The table the builder reads (tools/flora_support.py): the earlier measured seats as written, the trees that must
    be drawn as a mesh (every one listed before, and every support host_needed names), and the known floating plants
    that still float. Rows are sorted by reference: byte-stable output."""
    old = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    hosts = {h['reference']: h for h in old.get('mesh_hosts', [])}
    for r in rows:
        s = host_needed(r, tol)
        if s is not None and s['number'] not in hosts:
            hosts[s['number']] = dict(reference=s['number'], id=s['id'], cell=r['cell'], plant=r['number'])
    still = {r['number'] for r in rows if r['verdict'].startswith('floating')}
    known = [k for k in old.get('known_floating', []) if k['reference'] in still]
    data = {'format': 'AmiWind flora support 1', 'about': ABOUT,
            'seats': sorted(old.get('seats', []), key=lambda s: s['reference']),
            'mesh_hosts': [hosts[k] for k in sorted(hosts)]}
    if known:
        data['known_floating'] = sorted(known, key=lambda k: k['reference'])
    path.write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('wrote %s: %d seats kept, %d mesh hosts (%d new), %d known floating (%d dropped: no longer floating)' % (
        path, len(data['seats']), len(hosts), len(hosts) - len(old.get('mesh_hosts', [])), len(known),
        len(old.get('known_floating', [])) - len(known)), flush=True)


EARLY_JOBS = 8                  # workers of the early check (about 40 s for the island; stages run beside it)


def after_chim(context):
    """The builder's early check (tools/build_preflight.py EARLY_CHECKS, phase after:chim): the moment the CHIM world
    stage has passed, every bracket fungus is measured on RUN/chim-world as the image step measures it (the seat rule;
    the plants config/flora-support.json lists under known_floating are reported, not counted), in a process of its
    own. [problem]: one per fungus that still floats, about a minute after the stage instead of at the image step's
    start, hours later (HARVEST-HYPHA-FACIA-FLOATING-65)."""
    import subprocess
    from actor_early_checks import _data_files
    run = Path(context.run)
    data = _data_files(context, run)
    if data is None:
        return ["no game data folder to read the plants' sources from (the run's build-state.json data_files)"]
    world = run / 'chim-world'
    if not (world / 'chim' / 'world.cwi').is_file():
        return ['no CHIM world index %s' % (world / 'chim' / 'world.cwi')]
    jobs = max(1, min(EARLY_JOBS, os.cpu_count() or 1))
    done = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), str(world), '--data-files', str(data),
                           '--jobs', str(jobs), '--known-from-config'], capture_output=True, text=True)
    lines = done.stdout.splitlines()
    for line in lines:
        if line.startswith(('KNOWN ', 'SEATED ', 'FLORA SUPPORT ')):
            context.log('  ' + line)
    if done.returncode == 0:
        return []
    floating = [line[len('FLOATING '):] for line in lines if line.startswith('FLOATING ')]
    if floating:
        return ['a bracket fungus floats off the support this CHIM world draws: %s (config/flora-support.json; '
                'docs/EXTERNAL_HARVEST_MODELS.md "Plants on trees")' % line for line in floating]
    last = (done.stderr or '').strip().splitlines() or ['no output']
    return ['the flora support audit stopped (exit %d): %s' % (done.returncode, last[-1][:400])]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('world', help='the CHIM world stage folder (holds chim/world.cwi)')
    ap.add_argument('--data-files', required=True)
    ap.add_argument('--json')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 1)
    ap.add_argument('--tolerance', type=float, default=TOLERANCE)
    ap.add_argument('--max-floating', type=int, default=0)
    ap.add_argument('--cells', help='only these cells, "x,y;x,y"')
    ap.add_argument('--known-from-config', action='store_true',
                    help='do not fail on the plants config/flora-support.json lists under known_floating (reported)')
    ap.add_argument('--write-config', help='write the mesh hosts and the known floating plants that still float '
                                           '(config/flora-support.json; its seats are kept as written)')
    ap.add_argument('--no-snap', action='store_true',
                    help='measure the plants where the table alone puts them (no seat rule): what a build placed '
                         'before the rule')
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    print('=== PHASE 1/3: original references ===', flush=True)
    refs = read_master(a.data_files)
    plants = [r for r in refs if is_supported_plant(r['model'])]
    by_cell = defaultdict(list)
    for r in refs:
        by_cell[tuple(r['cell'])].append(r)
    cells = defaultdict(list)
    for p in plants:
        cells[tuple(p['cell'])].append(p)
    if a.cells:
        keep = {tuple(int(v) for v in c.split(',')) for c in a.cells.split(';')}
        cells = {c: v for c, v in cells.items() if c in keep}
    print('%d references, %d supported plants in %d cells (%.1f s)' % (len(refs), sum(map(len, cells.values())),
                                                                     len(cells), time.monotonic() - t0), flush=True)
    # the frame each plant is seen in: its cell's own, else the frames whose area holds it (a town frame's cells)
    areas = frame_areas(a.world)
    tasks = []
    for c, ps in sorted(cells.items()):
        near = [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in by_cell.get((c[0] + dx, c[1] + dy), ())]
        tasks.append((list(c), [dict(p, frames=frame_candidates(c, p['position'], areas)) for p in ps], near))
    print('%d frames; %d plants in a cell without its own frame, measured in the frame that holds them' % (
        len(areas), sum(1 for t in tasks for p in t[1] if p['frames'] and p['frames'][0] not in
                        {x['index'] for x in areas if x['cell'] == tuple(t[0])})), flush=True)
    print('=== PHASE 2/3: measure %d cells on %d workers ===' % (len(tasks), a.jobs), flush=True)
    rows = []
    import multiprocessing
    # largest cells first so the long ones do not finish last on a few workers
    tasks.sort(key=lambda t: -len(t[1]) * len(t[2]))
    pool = multiprocessing.get_context('fork').Pool(max(1, min(a.jobs, len(tasks) or 1)), initializer=_init,
                                                    initargs=(a.world, a.data_files, a.tolerance, not a.no_snap))
    try:
        results = list(_progress(pool.imap_unordered(audit_cell, tasks), len(tasks), t0))
    finally:
        # the pool ends with the job, also on a failure or an interrupt (FAILURE_LOOKUP 206)
        pool.terminate()
        pool.join()
    for out in results:
        rows += out
    rows.sort(key=lambda r: (r['cell'], r['number']))
    print('=== PHASE 3/3: report ===', flush=True)
    for r in rows:
        r['verdict'] = classify(r, a.tolerance)
    known = {}
    if a.known_from_config:
        from flora_support import known_floating
        known = known_floating()
    for r in rows:
        if r['verdict'].startswith('floating') and r['number'] in known:
            r['known'] = known[r['number']]
    floating = [r for r in rows if r['verdict'].startswith('floating') and 'known' not in r]
    listed = [r for r in rows if 'known' in r]
    for r in listed:
        print('KNOWN %s ref %s cell %s,%s %s: %s' % (r['id'], r['number'], r['cell'][0], r['cell'][1], r['verdict'],
                                                  r['known']))
    by_verdict = Counter(r['verdict'] for r in rows)
    by_model = Counter((r.get('id'), r['verdict']) for r in floating)
    by_region = Counter((r['region'], r['verdict']) for r in floating)
    for r in sorted(floating, key=lambda r: -(r.get('built_gap') or 0)):
        print('FLOATING %s ref %s cell %s,%s gap %s (original %.1f) support %s built %s -> %s' % (
            r['id'], r['number'], r['cell'][0], r['cell'][1],
            'none drawn' if r.get('built_gap') is None else '%.1f' % r['built_gap'], r['original_gap'],
            (r['support'] or {}).get('id'), r.get('support_built'), r['verdict']))
    methods = Counter(r.get('seat_method') or 'none' for r in rows if r['verdict'] == 'seated')
    snapped = [r for r in rows if r.get('seat_method') in ('normal', 'closest')]
    for r in snapped:
        print('SEATED %s ref %s cell %s,%s by the %s rule: gap %.1f -> %.1f, seat %s (support %s built %s)' % (
            r['id'], r['number'], r['cell'][0], r['cell'][1], r['seat_method'], r.get('built_gap_before') or -1,
            r.get('built_gap') or 0, r['seat_applied'], (r['support'] or {}).get('id'), r.get('support_built')))
    print('verdicts:', dict(by_verdict))
    print('seated by:', dict(methods))
    print('floating by model:', dict(by_model))
    print('floating by region:', dict(by_region))
    # the seat of every measured plant the image places off its original pose (the harvest catalogues read it)
    seats = {str(r['number']): r['seat_applied'] for r in rows if r.get('seat_applied')}
    from flora_support import REPORT_FORMAT       # the reader: flora_support.measured_seats
    report = dict(format=REPORT_FORMAT, tolerance=a.tolerance, plants=len(rows),
                  snap=not a.no_snap, verdicts=dict(by_verdict), seated_by=dict(methods), floating=len(floating),
                  by_model=[[k[0], k[1], v] for k, v in sorted(by_model.items())],
                  by_region=[[k[0], k[1], v] for k, v in sorted(by_region.items())], seats=seats, rows=rows,
                  seconds=round(time.monotonic() - t0, 1))
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    if a.write_config:
        write_config(Path(a.write_config), rows, a.tolerance)
    ok = len(floating) <= a.max_floating
    print('FLORA SUPPORT %s: %d of %d plants floating (allowed %d), %.1f s' % (
        'PASS' if ok else 'FAIL', len(floating), len(rows), a.max_floating, time.monotonic() - t0), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
