# SPDX-License-Identifier: GPL-3.0-only
"""The numbered reduction methods of an actor model, the seam methods among them (MESH-SEAM-METHOD-62,
docs/MODEL_REDUCTION.md section 10).

One recorded build switch, config/actor-reduction-methods.json: the default method and a per-model override list (a
resident's record id or a creature's mesh -> method number). Method 1 is today's reduction, byte for byte, and stays
the default until the maintainer picks from the measured A/B; the override list is written from the A/B table (the
fewest faces that pass both the girth and the closed-join checks within the triangle cap), never by eye.
AMIWIND_ACTOR_METHOD (a method number, for an A/B build) sets every model's method over the file;
AMIWIND_ACTOR_REDUCER (a reducer name, the earlier switch of tools/outer_reduce.py) still sets it over both.

  1 today     each part reduced on its own, as every release since v0.0.62 (npc_geometry._bake: the seam locks where
              they fit the model's total, else the free reducer; a creature: the free reducer)
  2 border    border-locked: the vertices of every join of a part with its neighbour (its rim welded to the
              neighbour's rim, or resting on the neighbour's surface) locked on both sides, the inside of each part
              reduced to today's faces for that part (npc_seams.simplify_body); both parts end on the same border
              points, so the join is closed by construction; the locks may keep a few faces over today's
  3 stitch    today's parts; then each welded join's two reduced rims are moved onto the join's own source line and
              onto one shared set of points (both rims' points, those closer than STITCH_MERGE along the line made
              one); a rim edge that lacks a point of the set is split there (one face each)
  4 seamline  today's parts; then each welded join is closed by a strip between its two reduced rims (the points
              they share welded, the fewest faces between the rest): faces only along the joins
  5 whole     the welded whole reduced as one surface by relative error, the girth of every bone kept
              (tools/outer_reduce.py reduce), at today's faces, kept whatever it measures (the visible-size budget:
              the faces go where the error is, never by source triangle counts)
  6 needed    the reference: the fewest faces from today's up at which the model passes the outer-hull check, on
              shared vertices (outer_reduce.needed_bake); more triangles than today
  7 shared    outer_reduce's shared-vertex model at today's faces (the same triangles, about a third of the vertices)
  8 sealed    method 5 with the joins' borders locked: every rim point of a part that rests on another part
              (npc_seam_audit.joint_edges: the joins the seam check reads) kept by the whole's reduction, at today's
              faces (the welded joins are one surface in the whole already)
  9 dpstitch  method 2 with fewer locks, then method 3: of each welded join's line only the points Douglas-Peucker keeps
              at JOIN_DP locked on both sides (the rest of the rim held near the line by the boundary term), then the
              two rims stitched onto one set of points

The per-part methods (2, 3, 4) work on the bake's own input and today's model: the per-shape face counts and the
reduced geometry of today's model (its rest frame), the joins found in the source (welded rims: npc_seams' rule, a rim
vertex within NEAR of another shape's rim vertex; resting rims: npc_seam_audit.joint_edges, a rim edge within NEAR of
another shape's surface). Their geometry reaches npc_geometry._bake through outer_reduce.given (the bake's texture and
frame work, unchanged). The head and hair (npc_geometry.HEAD_SLOTS) keep today's geometry in every per-part method.
"""
import json
import os
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'actor-reduction-methods.json'
METHODS = {1: 'today', 2: 'border', 3: 'stitch', 4: 'seamline', 5: 'whole', 6: 'needed', 7: 'shared', 8: 'sealed',
           9: 'dpstitch'}
PER_PART = ('border', 'stitch', 'seamline', 'dpstitch')
HEAD_SLOTS = (0, 1)     # npc_geometry.HEAD_SLOTS: the head and the hair or helmet keep today's geometry
WELD = 5                # decimals: npc_geometry._bake's weld of a shape (np.unique of the positions rounded to 5)
NEAR = 0.05             # Quake units: npc_seams.NEAR / npc_seam_audit.NEAR, a rim this close to another part is a join
ON_JOIN = 1.5           # Quake units: a reduced rim edge with both ends this near a join's source line is that join's
STITCH_MERGE = 0.25     # Quake units along a join's line: points of the two rims this close become one (SEAM_TOL)
COINCIDE = 1e-4         # Quake units: two strip corners this close are one point (a strip face there is skipped)
JOIN_DP = 0.25          # Quake units: method 9 locks the points of a join's line Douglas-Peucker keeps at this tolerance


# ---------------------------------------------------------------- the switch

def load(path=None):
    """The method file (default config/actor-reduction-methods.json), checked."""
    data = json.loads(Path(path or CONFIG).read_text(encoding='utf-8'))
    check(data)
    return data


def check(data):
    """Refuse a method file whose default, names or overrides do not match METHODS (ValueError)."""
    names = {int(k): v for k, v in (data.get('methods') or {}).items()}
    if names != METHODS:
        raise ValueError('config/actor-reduction-methods.json: the methods must be %s' % METHODS)
    if int(data.get('default', 0)) not in METHODS:
        raise ValueError('config/actor-reduction-methods.json: unknown default method %r' % data.get('default'))
    for key, entry in (data.get('overrides') or {}).items():
        if not isinstance(entry, dict) or int(entry.get('method', 0)) not in METHODS or not entry.get('reason'):
            raise ValueError('config/actor-reduction-methods.json: override %r needs a method number and a reason'
                             % key)


def method_of(key=None, config=None):
    """The method number of one model: AMIWIND_ACTOR_METHOD when set (an A/B build), else its override entry, else
    the file's default. KEY: a resident's record id or a creature's mesh path."""
    value = os.environ.get('AMIWIND_ACTOR_METHOD', '').strip()
    if value:
        if not value.isdigit() or int(value) not in METHODS:
            raise ValueError('AMIWIND_ACTOR_METHOD must be one of %s' % sorted(METHODS))
        return int(value)
    config = load() if config is None else config
    entry = (config.get('overrides') or {}).get(str(key)) if key is not None else None
    return int(entry['method']) if entry else int(config['default'])


def reducer_for(key=None, config=None):
    """The reducer name skeletal_actor.skeletal_from_shapes takes for one model: AMIWIND_ACTOR_REDUCER when set (the
    earlier switch: outer, today, shared, needed), else METHODS[method_of(KEY)]."""
    if os.environ.get('AMIWIND_ACTOR_REDUCER', '').strip():
        import outer_reduce
        return outer_reduce.mode()
    return METHODS[method_of(key, config)]


def unit_inputs(key, *entries):
    """What a unit cache's inputs carry of one model's reduction method (build_cache.INPUT_CARRIED_CODE): nothing for
    a model of method 1 ('today': its unit key counts the method-1 bake's code, which runs no method code, and its
    inputs stay as they were before the methods existed), else the reducer name, the digest of the whole reach of
    ENTRIES (the unit's worker functions, (path, function) pairs) with the method code counted, and the AMIWIND_*
    settings that whole reach reads. KEY: as reducer_for."""
    reducer = reducer_for(key)
    if reducer == 'today':
        return {}
    code, settings, lines = _carried(entries)
    # the stage's trace names the whole reach this unit's inputs hold, as a cache hit names the code its key counts
    import pass_cache
    pass_cache.note_covered(lines)
    return {'reducer': reducer, 'reducer_code': code, 'reducer_settings': settings}


_CARRIED = {}


def _carried(entries):
    """build_cache.whole_reach of ENTRIES, worked out once per process."""
    entries = tuple((str(path), function) for path, function in entries)
    if entries not in _CARRIED:
        import build_cache
        _CARRIED[entries] = build_cache.whole_reach(entries)
    return _CARRIED[entries]


# ---------------------------------------------------------------- geometry helpers

def welded(points, faces, decimals=WELD):
    """(points, faces) welded by position rounded to DECIMALS, as npc_geometry._bake welds a shape."""
    pts, inv = np.unique(np.round(np.asarray(points, float), decimals), axis=0, return_inverse=True)
    ff = np.asarray(inv).reshape(-1)[np.asarray(faces, int)[:, :3]] if len(faces) else np.zeros((0, 3), int)
    return pts, ff.astype(np.int64)


def rim(faces):
    """{(low, high): (a, b, face)} of the rim edges (used by one face) of FACES, with the direction the face takes."""
    uses, where = Counter(), {}
    for fi, f in enumerate(np.asarray(faces, int)):
        for k in range(3):
            a, b = int(f[k]), int(f[(k + 1) % 3])
            e = (min(a, b), max(a, b))
            uses[e] += 1
            where[e] = (a, b, fi)
    return {e: where[e] for e, n in uses.items() if n == 1}


def project(points, line):
    """(distance, parameter) of each of POINTS to the polyline LINE (k x 3): the parameter is the arc length to the
    closest point."""
    points = np.asarray(points, float).reshape(-1, 3)
    line = np.asarray(line, float)
    if len(line) == 1:
        return np.linalg.norm(points - line[0], axis=1), np.zeros(len(points))
    a, b = line[:-1], line[1:]
    seg = b - a
    length = np.linalg.norm(seg, axis=1)
    start = np.concatenate(([0.0], np.cumsum(length)[:-1]))
    rel = points[:, None, :] - a[None]
    t = np.clip(np.einsum('nkc,kc->nk', rel, seg) / np.maximum(length ** 2, 1e-12)[None], 0.0, 1.0)
    near = a[None] + t[..., None] * seg[None]
    d = np.linalg.norm(points[:, None, :] - near, axis=2)
    k = d.argmin(axis=1)
    rows = np.arange(len(points))
    return d[rows, k], start[k] + t[rows, k] * length[k]


def at(line, s):
    """The point of the polyline LINE at arc length S (clipped to its ends)."""
    line = np.asarray(line, float)
    if len(line) == 1:
        return line[0].copy()
    length = np.linalg.norm(np.diff(line, axis=0), axis=1)
    cum = np.concatenate(([0.0], np.cumsum(length)))
    s = float(np.clip(s, 0.0, cum[-1]))
    k = int(min(np.searchsorted(cum, s, side='right') - 1, len(length) - 1))
    f = (s - cum[k]) / max(length[k], 1e-12)
    return line[k] + f * (line[k + 1] - line[k])


def chains(edges):
    """Ordered vertex lists of the connected runs of the undirected EDGES [(a, b)], and whether each closes."""
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen, out = set(), []
    for start in sorted(adj, key=lambda v: (len(adj[v]) != 1, v)):
        if start in seen:
            continue
        run, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            run.append(cur)
            seen.add(cur)
        closed = len(run) > 2 and run[0] in adj.get(run[-1], ())
        out.append((run, closed))
    return out


# ---------------------------------------------------------------- the joins of the source

def source_joins(shapes):
    """The joins of the bake's source (frame 0, each shape welded as _bake welds it): (welded, locks).
    welded: [{'a', 'b', 'line' (ordered source points), 'closed'}] for every run of a rim of shape a whose vertices
    lie within NEAR of rim vertices of shape b (a < b); locks: [set of welded vertex indices] per shape, every vertex of
    such a run on both sides and every rim vertex of a shape that rests within NEAR of another shape's surface."""
    from scipy.spatial import cKDTree
    import npc_seam_audit as A
    from npc_seams import rim_loops
    geo = [welded(s['positions'][0], s['faces']) for s in shapes]
    rims = [set(int(v) for loop in rim_loops(f) for v in loop) if len(f) else set() for _, f in geo]
    rim_tree = [cKDTree(p[sorted(r)]) if r else None for (p, _), r in zip(geo, rims)]
    rim_ids = [np.array(sorted(r), int) for r in rims]
    locks = [set() for _ in shapes]
    joins = []
    for i, (pi, fi) in enumerate(geo):
        if not rims[i]:
            continue
        for loop in rim_loops(fi):
            for j in range(len(shapes)):
                if j == i or rim_tree[j] is None:
                    continue
                d, k = rim_tree[j].query(pi[loop])
                hit = d < NEAR
                if hit.sum() < 2:
                    continue
                locks[i].update(int(v) for v, h in zip(loop, hit) if h)
                locks[j].update(int(rim_ids[j][kk]) for kk, h in zip(k, hit) if h)
                if i > j:
                    continue
                closed = bool(hit.all()) and len(loop) > 2
                for run in _runs(hit, closed):
                    if len(run) >= 2:
                        joins.append({'a': i, 'b': j, 'line': pi[[loop[r] for r in run]] if not closed else
                                      np.vstack((pi[loop], pi[loop[:1]])), 'closed': closed})
    # a rim resting on another shape's surface (not on its rim): the rim side's vertices locked (border method)
    src = [{'name': s.get('name', ''), 'points': p, 'faces': f} for s, (p, f) in zip(shapes, geo)]
    for (a, b), (edges, _) in A.joint_edges(src).items():
        if not len(edges):
            continue
        tree = cKDTree(geo[a][0])
        d, k = tree.query(edges.reshape(-1, 3))          # (joint_edges welds to 4 decimals)
        locks[a].update(int(v) for v, dd in zip(k, d) if dd < 1e-3)
    return joins, locks


def resting_points(shapes):
    """Method 8: the rim points (k x 3, frame 0) of every rim edge of a shape that rests within NEAR of another
    shape's surface (npc_seam_audit.joint_edges, the joins the outer-hull check's seam measure reads)."""
    import npc_seam_audit as A
    src = []
    for s in shapes:
        p, f = welded(s['positions'][0], s['faces'])
        src.append({'name': s.get('name', ''), 'points': p, 'faces': f})
    found = [edges.reshape(-1, 3) for edges, _ in A.joint_edges(src).values() if len(edges)]
    return np.unique(np.round(np.concatenate(found), 6), axis=0) if found else np.zeros((0, 3))


def _runs(hit, closed):
    """Index runs of consecutive True values of HIT (cyclic when CLOSED: one run, the whole loop)."""
    n = len(hit)
    if closed:
        return [list(range(n))]
    runs, cur = [], []
    for i, h in enumerate(hit):
        if h:
            cur.append(i)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        if runs and hit[0] and hit[-1]:
            runs[0] = cur + runs[0]          # the run that wraps over the loop's start
        else:
            runs.append(cur)
    return runs


# ---------------------------------------------------------------- today's parts

def today_parts(shapes, rest, faces, shape_of):
    """Today's reduced geometry per shape [(points, faces)] from today's model: REST its rest frame, FACES its faces
    as npc_geometry._bake writes them (three vertices of their own each, in the alias winding: the source's corners
    0, 2, 1), SHAPE_OF each vertex's shape (skeletal_actor's shape tag)."""
    rest = np.asarray(rest, float)
    faces = np.asarray(faces, int)[:, [0, 2, 1]]           # back to the source's winding
    owner = np.asarray(shape_of, int)[faces[:, 0]]
    out = []
    for i in range(len(shapes)):
        mine = faces[owner == i]
        if not len(mine):
            out.append((np.zeros((0, 3)), np.zeros((0, 3), np.int64)))
            continue
        out.append(welded(rest[mine.reshape(-1)], np.arange(3 * len(mine)).reshape(-1, 3)))
    return out


# ---------------------------------------------------------------- method 2: border-locked

def border_parts(shapes, today, locks):
    """Method 2: each shape's source reduced to today's faces for it with its join vertices LOCKED
    (npc_seams.simplify_body: the joins on both sides keep their points, a free rim is held by the boundary term); the
    head and hair keep TODAY's geometry, a shape today keeps whole stays whole. [(points, faces)] per shape."""
    from npc_seams import simplify_body
    out = []
    for i, s in enumerate(shapes):
        pts, ff = welded(s['positions'][0], s['faces'])
        quota = len(today[i][1])
        if s.get('part') in HEAD_SLOTS or quota == 0:
            out.append(today[i])
        elif quota >= len(ff):
            out.append((pts, ff))
        else:
            out.append(simplify_body(pts, ff.astype(np.int32), quota, locks[i]))
    return out


def dp_locks(shapes, joins, tol=None):
    """Method 9: [set of welded vertex indices] per shape: of every welded join's source line, the points
    Douglas-Peucker keeps at TOL (JOIN_DP), on both sides; the rest of the join and the resting rims are held by the
    reducer's boundary term only."""
    from scipy.spatial import cKDTree
    from npc_seams import douglas_peucker
    tol = JOIN_DP if tol is None else tol
    geo = [welded(s['positions'][0], s['faces'])[0] for s in shapes]
    trees = [cKDTree(p) if len(p) else None for p in geo]
    locks = [set() for _ in shapes]
    for join in joins:
        line = np.asarray(join['line'], float)
        pts = line[:-1] if join['closed'] else line
        keep = pts[sorted(douglas_peucker(pts, tol))]
        for side in (join['a'], join['b']):
            d, k = trees[side].query(keep)
            locks[side].update(int(v) for v, dd in zip(k, d) if dd < NEAR)
    return locks


# ---------------------------------------------------------------- methods 3 and 4: today's parts, the joins closed

def _join_chain(points, faces, line, closed):
    """The reduced rim of one shape along a join: (vertex ids in order, their parameters along LINE, the directed
    rim edges {(a, b)}), the longest connected run of rim edges whose both ends lie within ON_JOIN of LINE; None when
    the shape has no rim there."""
    edges = rim(faces)
    if not edges:
        return None
    ids = sorted({v for e in edges for v in e})
    d, t = project(points[ids], line)
    total = float(np.linalg.norm(np.diff(np.asarray(line, float), axis=0), axis=1).sum())
    # a point past an open line's end belongs to the part's rim beyond the join, unless it sits on the end itself
    past = ((t <= 1e-6) | (t >= total - 1e-6)) & (d > STITCH_MERGE) & (not closed)
    near = {v for v, dd, p in zip(ids, d, past) if dd <= ON_JOIN and not p}
    picked = [e for e in edges if e[0] in near and e[1] in near]
    if not picked:
        return None
    run, loop = max(chains(picked), key=lambda c: len(c[0]))
    if len(run) < 2:
        return None
    _, t = project(points[run], line)
    total = float(np.linalg.norm(np.diff(np.asarray(line, float), axis=0), axis=1).sum())
    if loop and closed:
        # a closed rim on a closed join: the direction in which the parameter mostly grows, from its least parameter
        step = np.diff(np.r_[t, t[:1]])
        step = np.where(step < -total / 2, step + total, np.where(step > total / 2, step - total, step))
        if step.sum() < 0:
            run, t = run[::-1], t[::-1]
        k = int(np.argmin(t))
        run, t = run[k:] + run[:k], np.r_[t[k:], t[:k]]
    elif t[-1] < t[0]:
        run, t = run[::-1], t[::-1]
    directed = {(edges[e][0], edges[e][1]) for e in picked}
    return list(run), np.asarray(t, float), directed, bool(loop and closed)


def _oriented(tri_ids, owner_directed, shared_edge):
    """TRI_IDS (three vertex keys) ordered so that SHARED_EDGE (two of them) runs against its direction in the face
    that owns it (OWNER_DIRECTED: the directed rim edges of that face's shape)."""
    a, b = shared_edge
    c = [x for x in tri_ids if x not in (a, b)][0]
    if (a, b) in owner_directed:
        return (b, a, c)
    return (a, b, c)


def seamline_parts(today, joins):
    """Method 4: today's parts, each welded join closed by a strip between its two reduced rims (zipped by their
    parameters along the join's source line; a strip face whose corners coincide is skipped: the points the rims
    share are welded). The strip faces belong to the shape whose rim gives two of their corners. Returns ([(points,
    faces)] per shape, {'added': faces added, 'joins': joins, 'closed': joins with both rims found})."""
    pts = [np.asarray(p, float) for p, _ in today]
    fcs = [np.asarray(f, np.int64) for _, f in today]
    added = closed = 0
    for join in joins:
        a, b = join['a'], join['b']
        if not len(fcs[a]) or not len(fcs[b]):
            continue
        ca = _join_chain(pts[a], fcs[a], join['line'], join['closed'])
        cb = _join_chain(pts[b], fcs[b], join['line'], join['closed'])
        if ca is None or cb is None:
            continue
        closed += 1
        A = [('a', v) for v in ca[0]]
        B = [('b', v) for v in cb[0]]
        if ca[3] and cb[3]:
            A, B = A + A[:1], B + B[:1]
        pos = {('a', v): pts[a][v] for v in ca[0]}
        pos.update({('b', v): pts[b][v] for v in cb[0]})
        new = {'a': [], 'b': []}
        i = j = 0
        while i < len(A) - 1 or j < len(B) - 1:
            if j == len(B) - 1 or (i < len(A) - 1 and
                                   np.linalg.norm(pos[A[i + 1]] - pos[B[j]]) <= np.linalg.norm(pos[A[i]] - pos[B[j + 1]])):
                tri, edge, side = (A[i], A[i + 1], B[j]), (A[i], A[i + 1]), 'a'
                i += 1
            else:
                tri, edge, side = (A[i], B[j], B[j + 1]), (B[j], B[j + 1]), 'b'
                j += 1
            p = np.array([pos[x] for x in tri])
            if np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) < COINCIDE or \
                    min(np.linalg.norm(p[0] - p[1]), np.linalg.norm(p[1] - p[2]), np.linalg.norm(p[0] - p[2])) < COINCIDE:
                continue
            directed = {(('a', x), ('a', y)) for x, y in ca[2]} if side == 'a' else \
                {(('b', x), ('b', y)) for x, y in cb[2]}
            new[side].append(_oriented(tri, directed, edge))
        for side, shape in (('a', a), ('b', b)):
            for tri in new[side]:
                base = len(pts[shape])
                pts[shape] = np.vstack((pts[shape], [pos[x] for x in tri]))
                fcs[shape] = np.vstack((fcs[shape], [[base, base + 1, base + 2]]))
                added += 1
    out = [welded(p, f) if len(f) else (p, f) for p, f in zip(pts, fcs)]
    return out, {'added': int(added), 'joins': len(joins), 'closed': int(closed)}


def _split(points, faces, edge_dir, inserts):
    """Split the rim edge EDGE_DIR (a, b: the direction its face takes) at INSERTS (positions in order from a to b):
    the face (a, b, c) becomes the fan (a, s1, c), (s1, s2, c) ... (sk, b, c). Returns (points, faces, added)."""
    a, b = edge_dir
    faces = [list(f) for f in faces]
    for fi, f in enumerate(faces):
        k = next((k for k in range(3) if f[k] == a and f[(k + 1) % 3] == b), None)
        if k is None:
            continue
        c = f[(k + 2) % 3]
        ids = list(range(len(points), len(points) + len(inserts)))
        points = np.vstack((points, inserts)) if len(inserts) else points
        chain = [a] + ids + [b]
        faces[fi] = [chain[0], chain[1], c]
        faces += [[chain[m], chain[m + 1], c] for m in range(1, len(chain) - 1)]
        return points, np.asarray(faces, np.int64), len(inserts)
    return points, np.asarray(faces, np.int64), 0


def stitch_parts(today, joins, merge=STITCH_MERGE):
    """Method 3: today's parts, each welded join's two reduced rims moved onto the join's source line and onto one
    shared set of points: the parameters of both rims along the line, those within MERGE of each other made one; a rim
    edge that spans a point of the set it lacks is split there (one face each). Returns ([(points, faces)] per shape,
    {'added', 'joins', 'closed', 'moved', 'folded'})."""
    pts = [np.asarray(p, float).copy() for p, _ in today]
    fcs = [np.asarray(f, np.int64).copy() for _, f in today]
    pinned = [set() for _ in today]         # vertices already moved onto a join stay there (where three parts meet)
    added = closed = moved = folded = 0
    for join in joins:
        a, b = join['a'], join['b']
        if not len(fcs[a]) or not len(fcs[b]):
            continue
        ca = _join_chain(pts[a], fcs[a], join['line'], join['closed'])
        cb = _join_chain(pts[b], fcs[b], join['line'], join['closed'])
        if ca is None or cb is None:
            continue
        closed += 1
        line = np.asarray(join['line'], float)
        # one shared set of parameters: both rims' points, those closer than MERGE made one (their mean)
        allt = sorted([(t, 'a', v) for v, t in zip(ca[0], ca[1])] + [(t, 'b', v) for v, t in zip(cb[0], cb[1])])
        groups = []
        for item in allt:
            if groups and item[0] - groups[-1][-1][0] <= merge:
                groups[-1].append(item)
            else:
                groups.append([item])
        target = [float(np.mean([g[0] for g in grp])) for grp in groups]
        for side, shape, chain in (('a', a, ca), ('b', b, cb)):
            p, f = pts[shape], fcs[shape]
            before = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
            have = {}
            for gi, grp in enumerate(groups):
                for _, s2, v in grp:
                    if s2 == side:
                        have.setdefault(gi, []).append(v)
            for gi, vs in have.items():
                q = at(line, target[gi])
                for v in vs:
                    if v in pinned[shape]:
                        continue
                    moved += int(np.linalg.norm(p[v] - q) > 1e-9)
                    p[v] = q
                    pinned[shape].add(v)
            # a group the rim lacks, between two of its points: the rim edge there is split at it
            order = [gi for gi in range(len(groups)) if gi in have]
            spans = [(g0, g1, list(range(g0 + 1, g1))) for g0, g1 in zip(order, order[1:])]
            if ca[3] and cb[3] and len(order) > 1:
                # a closed join: the rim edge from its last point back to its first spans the groups past the last
                # and before the first
                spans.append((order[-1], order[0], list(range(order[-1] + 1, len(groups))) + list(range(order[0]))))
            for g0, g1, between in spans:
                missing = [gi for gi in between if gi not in have]
                if not missing:
                    continue
                u, w = have[g0][-1], have[g1][0]
                edge = (u, w) if (u, w) in chain[2] else (w, u) if (w, u) in chain[2] else None
                if edge is None:
                    continue
                inserts = np.array([at(line, target[gi]) for gi in (missing if edge == (u, w) else missing[::-1])])
                p, f, n = _split(p, f, edge, inserts)
                pinned[shape].update(range(len(p) - n, len(p)))
                added += n
            after = np.cross(p[f[:len(before), 1]] - p[f[:len(before), 0]], p[f[:len(before), 2]] - p[f[:len(before), 0]])
            folded += int(np.sum(np.einsum('ij,ij->i', before, after) < 0))
            pts[shape], fcs[shape] = p, f
    out = []
    for p, f in zip(pts, fcs):
        if not len(f):
            out.append((p, f))
            continue
        w, ff = welded(p, f)
        good = (ff[:, 0] != ff[:, 1]) & (ff[:, 1] != ff[:, 2]) & (ff[:, 0] != ff[:, 2])
        out.append((w, ff[good]))
    return out, {'added': int(added), 'joins': len(joins), 'closed': int(closed), 'moved': int(moved),
                 'folded': int(folded)}


# ---------------------------------------------------------------- the bake of a per-part method

def part_geometry(method, shapes, rest, faces, shape_of):
    """([(points, faces)] per shape, facts) of per-part METHOD (border, stitch, seamline) from the bake's input SHAPES
    (frame 0 the rest pose) and today's model (REST, FACES, SHAPE_OF)."""
    today = today_parts(shapes, rest, faces, shape_of)
    joins, locks = source_joins(shapes)
    if method == 'border':
        parts = border_parts(shapes, today, locks)
        facts = {'joins': len(joins), 'locked': int(sum(len(x) for x in locks))}
    elif method == 'dpstitch':
        locks = dp_locks(shapes, joins)
        parts, facts = stitch_parts(border_parts(shapes, today, locks), joins)
        facts['locked'] = int(sum(len(x) for x in locks))
    elif method == 'stitch':
        parts, facts = stitch_parts(today, joins)
    elif method == 'seamline':
        parts, facts = seamline_parts(today, joins)
    else:
        raise ValueError('Unknown per-part method %r' % (method,))
    facts = dict(facts, today=int(len(faces)), faces=int(sum(len(f) for _, f in parts)),
                 per_shape=[int(len(f)) for _, f in parts])
    return parts, facts


def part_bake(method, shapes, materials, textures, palette, rest, faces, shape_of):
    """The bake's model made by per-part METHOD: (frames, faces, uv, skin, facts) as npc_geometry._bake returns them
    (its texture and frame work on the method's geometry, outer_reduce.given), or None when the geometry is over the
    largest alias face limit or the bake asks for its shapes out of order."""
    import npc_geometry as G
    from outer_reduce import OutOfOrder, given
    parts, facts = part_geometry(method, shapes, rest, faces, shape_of)
    total = facts['faces']
    if total > G.ALIAS_FACE_LIMITS[-1]:
        return None
    limit = next(lim for lim in G.ALIAS_FACE_LIMITS if lim >= total)
    entries = [(False, p, f) for p, f in parts]
    try:
        with given(shapes, entries) as complete:
            # the largest limit's skin is the mixed-tile skin (512 rows of plain tiles are over the renderer's 480)
            frames, out_faces, uv, skin = G._bake(shapes, materials, textures, palette, limit, None, [0] * len(shapes),
                                                  None, frozenset(), limit == G.ALIAS_FACE_LIMITS[-1])
            if not complete():
                return None
    except OutOfOrder:
        return None
    return frames, out_faces, uv, skin, facts
