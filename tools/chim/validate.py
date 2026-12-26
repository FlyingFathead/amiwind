#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate a CHIM world and measure it.

Proves, from the files alone (plus the builder's source manifest):

- every placement is stored exactly once (one owner record; reach copies are
  identical records in exactly the other chunks its drawn box touches);
- every model and every texture is stored exactly once (unique content and
  names, each one used) and every brush image is well formed (indices in
  range, surface extents within the engine's 256-texel limit);
- every terrain face is stored exactly once: sample points of every ground
  tile are covered by exactly one ground face, and by exactly one upward water
  face where the ground lies below the water;
- every file obeys the classic FFS rules and the index matches the files.

Measures: bytes by kind against today's region maps, bytes per crossing on a
walk through the town's doors (and today's region map reads on the same
walk), largest chunk and model, model and texture counts.

    python3 tools/chim/validate.py OUT [--source OUT/chim-source.json]
        [--legacy-maps DIR --legacy-regions FILE] [--json REPORT]
"""
import argparse
import collections
import hashlib
import json
import math
import os
import statistics
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from chim import format as F  # noqa: E402


def _read_chunk(raw):
    """A chunk record of any world: chim.placed's reader only for 56-byte records (format 0.8: the chunk head's last
    u16 is the record size), imported only then, so reading an older world runs and reaches chim.format alone (the
    stair walk's code key, chim.collision.STAIR_WALK_CODE, stays as it was)."""
    if raw[22:24] == bytes(2):
        return F.read_chunk(raw)
    if raw[:4] in (b'CHK2', b'CHK3'):
        # format 0.9 (chim.reach): reach references, resolved per frame (_resolve_reach)
        from chim import reach
        return reach.read_chunk(raw)
    from chim import placed
    return placed.read_chunk(raw)


def _terrain_image(data, render):
    """(brush image, render bytes) of a TERR record: a compact one (format 0.10, chim.terc: magic TRC1, imported only
    then) expanded to its image, a plain one as it is (with the reference block's render bytes)."""
    if bytes(data[:4]) == b'THG1':
        from chim import thgt             # format 0.11: a generated record
        image = thgt.decode(data)
        return image, F.render_extent(image)
    if bytes(data[:4]) != b'TRC1':
        return data, render
    from chim import terc
    image = terc.decode(data)
    return image, F.render_extent(image)


def _resolve_reach(chunks):
    """Format 0.9: every chunk's reach references replaced by the owner records they name (chim.reach.resolve_frame),
    so the checks below see the records a 0.8 frame stores as copies. Returns an error text or None."""
    if not any('reach_refs' in c for c in chunks):
        return None
    from chim import reach
    try:
        reach.resolve_frame(chunks)
    except ValueError as e:
        return str(e)
    return None
# face_polygons lives in its own module (the stair walk reads it, and its key holds only the code it runs)
from chim.faces import face_polygons  # noqa: E402,F401
from chim.terrain import box_leaves, tree_depth  # noqa: E402
from chim.visibility import decompress_row  # noqa: E402


class Failures(list):
    def check(self, ok, message):
        if not ok:
            self.append(message)
        return ok


# ---------------------------------------------------------------- files and FFS rules

def ffs_rules(root, fails):
    """Names <= 30 characters, few entries per directory, files below the size limit. One os.scandir walk: a file's
    kind comes with its directory entry and its size from one stat (the walk with Path.rglob, is_dir, is_file and
    two stats per file was 184,236 stat calls, about 6 s of the v0.0.51-dev1 validation's main process;
    BUILD-CHIM-STAGE-SERIAL-TAIL-36). Directories in the order rglob gave them: the root, then for each directory
    in depth-first order its sub-directories (the failures keep their order)."""
    sizes = {}
    base = str(root)
    listed = {}

    def entries(path):
        if path not in listed:
            with os.scandir(path) as it:
                listed[path] = list(it)
        return listed[path]

    order = [base]

    def visit(path):
        subs = [e.path for e in entries(path) if e.is_dir()]
        order.extend(subs)
        for sub in subs:
            visit(sub)
    visit(base)
    for d in order:
        here = entries(d)
        fails.check(len(here) <= F.FFS_MAX_DIRECTORY_ENTRIES,
                    'FFS: %s holds %d entries (limit %d)' % (os.path.basename(d), len(here), F.FFS_MAX_DIRECTORY_ENTRIES))
        for e in here:
            fails.check(len(e.name) <= F.FFS_NAME_CHARS, 'FFS: name longer than 30 characters: ' + e.name)
            fails.check(all(32 < ord(ch) < 127 and ch not in ':/' for ch in e.name), 'FFS: unsafe name ' + e.name)
            if e.is_file():
                size = e.stat().st_size
                sizes[os.path.relpath(e.path, base).replace(os.sep, '/')] = size
                fails.check(size <= F.FFS_MAX_PACK, 'FFS: %s larger than the 1 GiB pack limit' % e.name)
    return sizes


# ---------------------------------------------------------------- brush images

def brush_checks(lumps, ntextures, label, fails):
    """Index ranges of a brush image; returns the global texture ids it references."""
    from surface_grid import check_lumps
    refs = F.read_texture_refs(lumps[2])
    fails.check(all(0 <= t < ntextures for t in refs), label + ': texture reference outside the texture pack')
    fails.check(len(set(refs)) == len(refs), label + ': texture referenced twice')
    planes = len(lumps[1]) // 20
    verts = len(lumps[3]) // 12
    nodes = list(struct.iter_unpack('<ihh6h2H', lumps[5]))
    texinfo = list(struct.iter_unpack('<8fii', lumps[6]))
    faces = list(struct.iter_unpack('<HhihH4Bi', lumps[7]))
    clip = list(struct.iter_unpack('<iHH', lumps[9]))
    leafs = len(lumps[10]) // 28
    edges = list(struct.iter_unpack('<HH', lumps[12]))
    surfedges = [v[0] for v in struct.iter_unpack('<i', lumps[13])]
    models = list(struct.iter_unpack('<9f7i', lumps[14]))
    ok = fails.check(len(models) == 1, label + ': one dmodel expected')
    fails.check(all(t[8] < len(refs) for t in texinfo), label + ': texinfo texture outside the reference list')
    fails.check(edges[:1] == [(0, 0)] or not edges, label + ': edge 0 must be the unused dummy edge')
    fails.check(all(a < verts and b < verts for a, b in edges[1:]), label + ': edge vertex out of range')
    fails.check(all(0 < abs(e) < len(edges) for e in surfedges), label + ': surfedge out of range')
    for f in faces:
        if not fails.check(f[0] < planes and f[4] < len(texinfo) and f[2] + f[3] <= len(surfedges) and f[3] >= 3
                           and (f[9] == -1 or 0 <= f[9] < len(lumps[8])), label + ': face record out of range'):
            break
    for n in nodes:
        if not fails.check(n[0] < planes and all(c < len(nodes) if c >= 0 else -c - 1 < leafs for c in n[1:3]),
                           label + ': node out of range'):
            break
    for c in clip:
        if not fails.check(c[0] < planes and all(k < len(clip) or k >= 0xFFF0 for k in c[1:3]),
                           label + ': clipnode out of range'):
            break
    if ok:
        m = models[0]
        fails.check(m[14] == 0 and m[15] == len(faces), label + ': dmodel faces do not cover the face lump')
        h0 = m[9]
        fails.check(h0 < len(nodes) if h0 >= 0 else -h0 - 1 < leafs, label + ': point hull root out of range')
        fails.check(all(h < len(clip) if h >= 0 else h in (-1, -2) for h in m[10:13]), label + ': hull root out of range')
        # Quake walks a model's hulls only from the head node upwards (ROUTED-HULL-NODE-ORDER-33)
        from hull_chain_audit import below_head
        if 0 <= m[10] < len(clip):
            fails.check(not below_head(lambda n: clip[n][1:3], m[10]), label + ': standing hull reaches a clipnode below its head node')
        if 0 <= h0 < len(nodes):
            fails.check(not below_head(lambda n: [c for c in nodes[n][1:3] if c >= 0], h0, 1 << 30),
                        label + ': point hull reaches a node below its head node')
    try:
        check_lumps(lumps, 0)
    except ValueError as e:
        fails.append('%s: %s' % (label, e))
    return refs


def world_tree(lumps, label, fails):
    """A chunk's world subtree as plain (nodes, leaf contents) for box_leaves, checked by Quake world rules.

    Leaf 0 solid; leaf contents empty, solid, water or lava; every face on exactly one
    node and on that node's plane; marksurfaces in range; head node 0 is node 0."""
    import numpy as np
    planes = list(struct.iter_unpack('<4fi', lumps[1]))
    nodes = list(struct.iter_unpack('<ihh6h2H', lumps[5]))
    faces = list(struct.iter_unpack('<HhihH4Bi', lumps[7]))
    leafs = list(struct.iter_unpack('<2i6h2H4B', lumps[10]))
    marks = [m[0] for m in struct.iter_unpack('<H', lumps[11])]
    d = struct.unpack('<9f7i', lumps[14][:64]) if len(lumps[14]) >= 64 else None
    ok = fails.check(bool(nodes) and d is not None and d[9] == 0, label + ': head node 0 must be the subtree root')
    fails.check(bool(leafs) and leafs[0][0] == -2, label + ': leaf 0 must be solid')
    fails.check(all(lf[0] in (-1, -2, -3, -5) for lf in leafs), label + ': leaf contents other than empty, solid, water, lava')
    fails.check(all(lf[8] + lf[9] <= len(marks) for lf in leafs) and all(m < len(faces) for m in marks),
                label + ': marksurfaces out of range')
    owner = [0] * len(faces)
    for n in nodes:
        for f in range(n[9], n[9] + n[10]):
            if f < len(faces):
                owner[f] += 1
                fails.check(faces[f][0] == n[0], label + ': face %d not on its node plane' % f)
    fails.check(all(k == 1 for k in owner), label + ': faces not on exactly one node')
    # Every face inside its node's and its leaves' height bounds: Quake's renderer clips nothing against a frustum
    # plane its node box is wholly inside, so a face over its box is projected unclipped (the Red Mountain view
    # breaking apart, CHIM-RED-MOUNTAIN-SOLID-SKY-43). Height only: a referenced chunk moves in x and y.
    zs = face_heights(lumps)
    for n in nodes:
        over = [zs[f] for f in range(n[9], n[9] + n[10]) if f < len(zs) and zs[f] is not None
                and (zs[f][1] > n[8] + 0.5 or zs[f][0] < n[5] - 0.5)]
        if not fails.check(not over, label + ': face heights %.1f..%.1f outside their node bounds z %d..%d'
                           % (min(z[0] for z in over or [(0, 0)]), max(z[1] for z in over or [(0, 0)]), n[5], n[8])):
            break
    for lf in leafs:
        if lf[0] != -1:
            continue                # water and lava leaves list the ground faces over them (their tile's faces)
        over = [zs[marks[m]] for m in range(lf[8], lf[8] + lf[9]) if m < len(marks) and marks[m] < len(zs)
                and zs[marks[m]] is not None and zs[marks[m]][1] > lf[7] + 0.5]
        if not fails.check(not over, label + ': face heights up to %.1f over their leaf bounds top %d'
                           % (max(z[1] for z in over or [(0, 0)]), lf[7])):
            break
    if not ok:
        return [], [-2]
    out = [(np.array(planes[n[0]][:3]), planes[n[0]][3], n[1], n[2]) for n in nodes]
    return out, [lf[0] for lf in leafs]


def face_heights(lumps):
    """[(lowest z, highest z) or None] of a brush image's faces (by its vertexes)."""
    verts = [v[2] for v in struct.iter_unpack('<3f', lumps[3])] if lumps[3] else []
    edges = list(struct.iter_unpack('<HH', lumps[12]))
    surfedges = [v[0] for v in struct.iter_unpack('<i', lumps[13])]
    out = []
    for f in struct.iter_unpack('<HhihH4Bi', lumps[7]):
        try:
            zs = [verts[edges[e][0] if e >= 0 else edges[-e][1]] for e in surfedges[f[2]:f[2] + f[3]]]
        except IndexError:
            zs = []                 # out of range: brush_checks names it
        out.append((min(zs), max(zs)) if zs else None)
    return out


def inside_convex_xy(poly, x, y, eps=1e-6, toward=None, band=0.0):
    """True when the convex polygon POLY (either winding) holds (x, y) in plan, False when not, None when the point
    lies on one of its edges or corners. toward (dx, dy): a point on an edge is decided as the point moved by an
    infinitesimal along that direction (an edge parallel to it: then along its perpendicular, (-dy, dx)), so it is
    never None: of two faces that share the edge exactly one holds it, and on the border of an opening it is held on
    the polygon's side only (terrain_coverage, SAMPLE_NUDGE). band: a point closer than this (units) to an edge's line
    counts as on it too (terrain_coverage, sample_edge_band: the stored precision of the faces)."""
    sign = 0
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i][0], poly[i][1]
        bx, by = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        # Chunk translation stores float32 vertices. Two adjacent corners can
        # round to the same XY point; that zero-length edge has no boundary.
        if ax == bx and ay == by:
            continue
        c = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if abs(c) <= eps or (band and abs(c) <= band * math.hypot(bx - ax, by - ay)):
            if toward is None:
                return None          # on an edge
            # the cross product's change as the point moves along toward, then along its perpendicular
            c = (bx - ax) * toward[1] - (by - ay) * toward[0]
            if abs(c) <= eps:
                c = (bx - ax) * toward[0] + (by - ay) * toward[1]
                if abs(c) <= eps:
                    continue         # an edge too short to have a side: no boundary, as a zero-length one
        s = 1 if c > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return bool(sign)


def edge_offset(poly, x, y, eps=1e-6, band=0.0):
    """(distance, by_band): the largest distance from (x, y) to an edge line of the convex polygon POLY that counts as
    through the point for inside_convex_xy (within eps or BAND), and whether one of them counts only by the band;
    None when none does."""
    found = []
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i][0], poly[i][1]
        bx, by = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        if ax == bx and ay == by:
            continue
        c = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        length = math.hypot(bx - ax, by - ay)
        if abs(c) <= eps or (band and abs(c) <= band * length):
            found.append((abs(c) / length, abs(c) > eps))
    if not found:
        return None
    return max(d for d, _ in found), any(b for _, b in found)


def float32_step(value):
    """The spacing of float32 numbers at the magnitude of VALUE (numpy.spacing of a float32 of it, for a normal
    number; the smallest normal spacing below)."""
    m = abs(float(value))
    if m < 2.0 ** -126:
        return 2.0 ** -149
    return 2.0 ** (math.frexp(m)[1] - 24)


# ---------------------------------------------------------------- terrain coverage

SAMPLES = 7
# Sample fractions per axis differ, so no sample lies on a tile's diagonal (x = y) or edge.
FRACTIONS_X = [(i + 0.37) / SAMPLES for i in range(SAMPLES)]
FRACTIONS_Y = [(i + 0.61) / SAMPLES for i in range(SAMPLES)]
# A sample can still lie on a face edge: the land fit (chim.land_fit) lays edges between any two original samples of
# a tile, and the lines of direction (1, 3) in 32-unit steps pass through check samples (tile-local 79.9 47.7 lies on
# 64,0 - 96,96: BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76). Such a sample is decided on BOTH sides of the edge: moved by
# an infinitesimal along SAMPLE_NUDGE and against it (inside_convex_xy toward), each side covered exactly once. Two
# faces sharing the edge then pass; a face missing, an opening or an overlap on either side still fails. Generic: no
# line through two points of the 32-unit grid of a tile is parallel to it.
SAMPLE_NUDGE = (1.0, 0.31830988618379067)
SAMPLE_SIDES = (SAMPLE_NUDGE, (-SAMPLE_NUDGE[0], -SAMPLE_NUDGE[1]))
# "On the edge" at the precision the faces are stored in (sample_edge_band). A chunk stores float32 vertices, and a
# vertex the compiler adds on an edge (where it splits the triangle beside it: a T-junction) is rounded off the edge's
# line: measured on a land-fit tile (frame rcp3_p4, chunk 9,9, tile 18,18), the split vertex 91.42859 82.28571
# (tile-local; exactly 640/7 576/7, on the edge 64,0 - 96,96) lies 6e-5 below the line, 1.9e-5 across it, so the
# split face held the sample on the edge strictly while the face across held it on its edge, and the sample counted
# twice on one side though the two faces meet. A sample within EDGE_BAND_STEPS float32 steps of the frame's largest
# coordinate (sample_edge_band: 4.9e-4 units in a region frame of 3,840 units, 2e-3 in the largest town frame) of an
# edge's line is therefore decided on both sides of it; a gap or an overlap wider than the band still fails, and every
# sample so decided is listed (terrain_coverage DECIDED, edge_sample_text).
EDGE_BAND_STEPS = 4


def sample_edge_band(source):
    """The band (units) within which terrain_coverage takes a sample as on a face edge: EDGE_BAND_STEPS float32 steps
    at the largest coordinate of the frame's ground (SOURCE: terrain_low, terrain_size or terrain_heights, terrain_step;
    the frame-local units its faces are stored in)."""
    step = source['terrain_step']
    lx, ly = source['terrain_low']
    if source.get('terrain_size'):
        nx, ny = source['terrain_size']
    else:
        heights = source['terrain_heights']
        nx, ny = len(heights[0]) - 1, len(heights) - 1
    largest = max(abs(lx), abs(ly), abs(lx + nx * step), abs(ly + ny * step), 1.0)
    return EDGE_BAND_STEPS * float32_step(largest)


def edge_sample_text(name, decided, limit=20):
    """One log line naming the samples terrain_coverage decided on both sides of a face edge (DECIDED, its records),
    the first LIMIT by place, or None when there are none."""
    if not decided:
        return None
    banded = sum(1 for d in decided if d['band'])
    far = max(d['off'] for d in decided)
    places = '; '.join('%schunk %d,%d tile %d,%d at %.3f %.3f, %.2g off the edge%s'
                       % ('%s ' % d['frame'] if d.get('frame') else '', d['chunk'][0], d['chunk'][1], d['tile'][0],
                          d['tile'][1], d['local'][0], d['local'][1], d['off'],
                          ' (within the band of %.2g)' % d['within'] if d['band'] else '')
                       for d in decided[:limit])
    more = '; and %d more' % (len(decided) - limit) if len(decided) > limit else ''
    return ('%s: %d terrain samples on a face edge, decided on both sides of it (%d of them by the stored-precision '
            'band; the farthest %.2g units off its edge): %s%s' % (name, len(decided), banded, far, places, more))


_GROUNDS = {}


def triangle_ground(source):
    """The manifest's irregular ground (format 0.5, 'terrain_triangles'), or None for a corner grid."""
    if source.get('terrain_triangles') is None:
        return None
    key = id(source['terrain_triangles'])
    if key not in _GROUNDS:
        from chim.ground import TriangleGround
        _GROUNDS.clear()
        _GROUNDS[key] = (source['terrain_triangles'], TriangleGround.from_source(source))
    return _GROUNDS[key][1]


def terrain_height(source, x, y):
    """Ground height at (x, y) from the manifest's tile corner heights (tile triangles 012, 023),
    or from its own triangles (format 0.5)."""
    tg = triangle_ground(source)
    if tg is not None:
        return tg.height(x, y)
    step, (lx, ly) = source['terrain_step'], source['terrain_low']
    i, j = int((x - lx) // step), int((y - ly) // step)
    h = source['terrain_heights']
    u, v = (x - lx - i * step) / step, (y - ly - j * step) / step
    z00, z10, z11, z01 = h[j][i], h[j][i + 1], h[j + 1][i + 1], h[j + 1][i]
    if u >= v:      # triangle (0,0) (1,0) (1,1)
        return z00 + (z10 - z00) * u + (z11 - z10) * v
    return z00 + (z11 - z01) * u + (z01 - z00) * v


def hull_contents(lumps, root, p):
    """Contents of point p in a standing hull: walk the clipnodes as SV_HullPointContents does."""
    planes, clips = lumps[1], lumps[9]
    num = root
    while num >= 0:
        pi, front, back = struct.unpack_from('<iHH', clips, 8 * num)
        n0, n1, n2, dist = struct.unpack_from('<4f', planes, 20 * pi)
        d = n0 * p[0] + n1 * p[1] + n2 * p[2] - dist
        child = front if d >= 0 else back
        num = child - 65536 if child >= 0xFFF0 else child
    return num


def ground_max(source, x0, y0, x1, y1):
    """Highest ground over the rectangle (clamped to the terrain): the source heightfield's
    maximum, found exactly at the rectangle corners, the tile corners inside it and the
    crossings of its edges with tile edges and diagonals (format 0.5: the ground's own triangles
    clipped to the rectangle)."""
    tg = triangle_ground(source)
    if tg is not None:
        return tg.max_over(x0, y0, x1, y1)
    step, (lx, ly) = source['terrain_step'], source['terrain_low']
    h = source['terrain_heights']
    hx, hy = lx + (len(h[0]) - 1) * step, ly + (len(h) - 1) * step
    eps = 1e-6
    x0, x1 = max(lx, x0), min(hx - eps, x1)
    y0, y1 = max(ly, y0), min(hy - eps, y1)
    xs = [lx + k * step for k in range(int(math.ceil((x0 - lx) / step)), int((x1 - lx) // step) + 1)]
    ys = [ly + k * step for k in range(int(math.ceil((y0 - ly) / step)), int((y1 - ly) // step) + 1)]
    points = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)] + [(x, y) for x in xs for y in ys]
    points += [(x, y) for x in xs for y in (y0, y1)] + [(x, y) for y in ys for x in (x0, x1)]
    # diagonals x - y = (lx - ly) + k * step
    base = lx - ly
    for y in (y0, y1):
        for k in range(int(math.floor((x0 - y - base) / step)), int(math.ceil((x1 - y - base) / step)) + 1):
            x = base + k * step + y
            if x0 <= x <= x1:
                points.append((x, y))
    for x in (x0, x1):
        for k in range(int(math.floor((x - y1 - base) / step)), int(math.ceil((x - y0 - base) / step)) + 1):
            y = x - base - k * step
            if y0 <= y <= y1:
                points.append((x, y))
    return max(terrain_height(source, min(max(x, lx), hx - eps), min(max(y, ly), hy - eps)) for x, y in points)


def standing_surface_max(source, x0, y0, x1, y1, ground_source=None):
    """Highest solid surface under the standing box: terrain plus the converter's lava beds."""
    from chim.terrain import clip_convex_xy
    top = ground_max(ground_source or source, x0, y0, x1, y1)
    box = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for liquid in source.get('terrain_liquids', ()):
        piece = clip_convex_xy(liquid['hull'], box)
        if len(piece) >= 3:
            area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(piece, piece[1:] + piece[:1])))
            if area > 1e-6:
                top = max(top, liquid['top'] - source.get('lava_depth', 8.0))
    return top


SEAM_DEPTHS = (0.25, 2.0, 5.0)        # sample distances inside a chunk edge (the box reaches 7.32)
SEAM_ALONG = (0.03, 0.2, 0.4, 0.6, 0.8, 0.97)
SEAM_TOLERANCE = 0.25                 # exact standing hull: solid just below the stand height, empty just above


def hull_seams(chunk, box, source, fails):
    """Standing hull seams (format 0.4): near every chunk edge, a player box whose bottom is
    just below the highest ground under it (the neighbour's ground included) is solid in the
    chunk's standing hull, and one just above it is empty: the box stands on the ground, not
    above it (CHIM-TERRAIN-HULL-BEVELS-33). Returns samples checked."""
    from player_hull import MINS, MAXS
    lumps = F.read_brush_image(chunk['image'])
    root = struct.unpack_from('<9f7i', lumps[14])[10]
    label = 'chunk %d,%d' % (chunk['cx'], chunk['cy'])
    x0, y0, x1, y1 = box
    samples = []
    for t in SEAM_ALONG:
        for d in SEAM_DEPTHS:
            samples += [(x0 + d, y0 + t * (y1 - y0)), (x1 - d, y0 + t * (y1 - y0)),
                        (x0 + t * (x1 - x0), y0 + d), (x0 + t * (x1 - x0), y1 - d)]
    checked = 0
    outer = source.get('terrain_outer')
    if 'ref' not in chunk or not outer or [chunk['cx'], chunk['cy']] not in outer['chunks']:
        outer = None
    else:
        # a referenced chunk (format 0.7) at the frame's edge holds the ground one tile past the frame in its
        # standing hull (the same content as inside a neighbouring frame): a box reaching past the frame is
        # checked against those heights (the manifest's terrain_outer)
        step, (lx, ly) = source['terrain_step'], source['terrain_low']
        h = source['terrain_heights']
        hx, hy = lx + (len(h[0]) - 1) * step, ly + (len(h) - 1) * step
        wide = {'terrain_step': step, 'terrain_low': outer['low'], 'terrain_heights': outer['heights']}
    for x, y in samples:
        past = outer is not None and not (x + MINS[0] >= lx and x + MAXS[0] <= hx and y + MINS[1] >= ly
                                          and y + MAXS[1] <= hy)
        top = standing_surface_max(source, x + MINS[0], y + MINS[1], x + MAXS[0], y + MAXS[1],
                                   wide if past else None)
        stand = top - MINS[2]                       # lowest origin whose box clears the ground
        low = (x, y, stand - SEAM_TOLERANCE)
        high = (x, y, stand + SEAM_TOLERANCE)
        checked += 1
        if not fails.check(hull_contents(lumps, root, low) == -2,
                           '%s: standing hull empty at %.2f %.2f %.2f, below the ground under the box '
                           '(hull 1 seam)' % ((label,) + low)):
            return checked
        if not fails.check(hull_contents(lumps, root, high) == -1,
                           '%s: standing hull solid at %.2f %.2f %.2f, above the ground under the box '
                           '(the box would rest above it)' % ((label,) + high)):
            return checked
    return checked


def terrain_coverage(chunk, box, source, fails, decided=None):
    """Ground and water coverage plus lava coverage at the manifest pool height, checked independently. A sample on a
    face edge (or within sample_edge_band of one) is checked on both sides of it; DECIDED (a list) receives one
    record per such sample: chunk, tile (frame tile index), local (tile-local XY), at (frame XY), off (its distance
    from the farthest edge it was taken to lie on), band (True when the band, not the exact line, put it there) and
    within (the band)."""
    from chim.stitch import node_contents
    lumps = F.read_brush_image(chunk['image'])
    polys = face_polygons(lumps)
    ground = [p for p in polys if not p[2] & 1]
    # A pool face may cross sloping ground: classify the liquid at each exposed sample, not at a face centroid.
    root = struct.unpack_from('<9f7i', lumps[14])[9]
    liquid_up = [p for p in polys if p[2] & 1 and p[1][2] > 0]
    step = source['terrain_step']
    level = source['water_level']
    label = 'chunk %d,%d' % (chunk['cx'], chunk['cy'])
    tg = triangle_ground(source)
    for pts, n, flags, lit in ground:
        if tg is not None:
            # each corner on its own face's tile: no clamping error on steep source slopes
            cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            zs = [tg.height(p[0], p[1], near=(cx, cy)) for p in pts]
        else:
            zs = [terrain_height(source, min(max(p[0], box[0] + 1e-3), box[2] - 1e-3),
                                 min(max(p[1], box[1] + 1e-3), box[3] - 1e-3)) for p in pts]
        if not fails.check(all(box[0] - 1e-3 <= p[0] <= box[2] + 1e-3 and box[1] - 1e-3 <= p[1] <= box[3] + 1e-3
                                for p in pts), label + ': ground face outside its chunk'):
            return
        fails.check(lit, label + ': ground face without lightmap')
        fails.check(max(abs(p[2] - z) for p, z in zip(pts, zs)) < 0.01, label + ': ground face off the terrain')
    water_up = [p for p in liquid_up if abs(float(p[0][0][2]) - level) < 0.01]
    liquids = list(source.get('terrain_liquids', ()))
    band = sample_edge_band(source)
    low = source['terrain_low']
    tiles = 0
    for ty in range(int(box[1]), int(box[3]), step):
        for tx in range(int(box[0]), int(box[2]), step):
            tiles += 1
            tile = [int(round((tx - low[0]) / step)), int(round((ty - low[1]) / step))]
            for fy in FRACTIONS_Y:
                for fx in FRACTIONS_X:
                    x, y = tx + fx * step, ty + fy * step
                    zground = terrain_height(source, x, y)
                    lava_up = [p for p in liquid_up if float(p[0][0][2]) > max(zground, level) + 1e-6]
                    groups = ([p[0] for p in ground], [p[0] for p in water_up], [p[0] for p in lava_up],
                              [p['hull'] for p in liquids])
                    held = [[inside_convex_xy(poly, x, y, band=band) for poly in group] for group in groups]
                    sides = [(held, '')]
                    if any(v is None for group in held for v in group):
                        # on an edge or a corner of a face or pool, at the stored precision: decided on both sides
                        # of it (SAMPLE_SIDES, sample_edge_band)
                        sides = [([[inside_convex_xy(poly, x, y, toward=t, band=band) for poly in group]
                                   for group in groups], ' (on a face edge, side %d of 2)' % (k + 1))
                                 for k, t in enumerate(SAMPLE_SIDES)]
                        # named when it lies on the border of a face or pool that holds it on one side (a point
                        # merely in line with an edge beyond its end is decided the same on both sides)
                        offs = [edge_offset(poly, x, y, band=band)
                                for gi, group in enumerate(groups) for pi, poly in enumerate(group)
                                if held[gi][pi] is None and (sides[0][0][gi][pi] or sides[1][0][gi][pi])]
                        offs = [o for o in offs if o is not None]
                        if decided is not None and offs:
                            decided.append({'chunk': [chunk['cx'], chunk['cy']], 'tile': tile,
                                            'local': [round(x - tx, 4), round(y - ty, 4)],
                                            'at': [round(x, 4), round(y, 4)], 'off': max(o[0] for o in offs),
                                            'band': any(o[1] for o in offs), 'within': band})
                    for (g_in, w_in, l_in, p_in), where in sides:
                        hits = sum(1 for v in g_in if v)
                        if not fails.check(hits == 1, '%s: ground sample %.1f %.1f covered %d times%s'
                                           % (label, x, y, hits, where)):
                            return
                        wet = zground < level - 1e-6
                        whits = sum(1 for v in w_in if v)
                        if abs(zground - level) > 1e-3 and not fails.check(
                                whits == (1 if wet else 0),
                                '%s: water sample %.1f %.1f covered %d times%s' % (label, x, y, whits, where)):
                            return
                        pools = [p for p, v in zip(liquids, p_in) if v]
                        lava_top = max((p['top'] for p in pools), default=None)
                        expected_lava = lava_top is not None and lava_top > zground + 1e-6
                        lhits = [p for p, v in zip(lava_up, l_in) if v]
                        if not fails.check(len(lhits) == (1 if expected_lava else 0),
                                           '%s: lava sample %.1f %.1f covered %d times%s'
                                           % (label, x, y, len(lhits), where)):
                            return
                        if expected_lava and not fails.check(abs(float(lhits[0][0][0][2]) - lava_top) < 0.01,
                                                            '%s: lava sample %.1f %.1f at wrong height%s'
                                                            % (label, x, y, where)):
                            return
                        if expected_lava:
                            bottom = max(zground, level, lava_top - source.get('lava_depth', 8.0))
                            if not fails.check(node_contents(lumps, root, (x, y, (bottom + lava_top) * 0.5)) == -5,
                                               '%s: lava sample %.1f %.1f lacks lava contents%s'
                                               % (label, x, y, where)):
                                return
    return tiles


# ---------------------------------------------------------------- the world

def _frame_read(f, blob, sector_of, record_of, fails):
    """One frame file of load_world: (frame row or None, terrain record ids its chunks reference), its failures
    appended to FAILS in order. SECTOR_OF(cell, sector) -> the sector entry ({'row', 'path', 'records'}) or None;
    RECORD_OF(row, offset) -> the record there or None; a referenced chunk's 'terrain_record' is that record's
    bytes."""
    terrain_used = set()
    try:
        frame, chunks, sector_rows = F.read_frame(blob)
    except ValueError as e:
        fails.append('%s: %s' % (f['path'], e))
        return None, terrain_used
    cell = tuple(f['cell'])
    fails.check(tuple(frame['cell']) == cell and len(chunks) == f['entries'],
                'frame file does not match its index row: ' + f['path'])
    order, sector_list = F.sector_order(frame['nx'], frame['ny'], frame['sector_chunks'])
    fails.check([(c['cx'], c['cy']) for c in chunks] == order, f['path'] + ': chunks not in pack order')
    fails.check([(s['sx'], s['sy']) for s in sector_rows] == sector_list, f['path'] + ': sectors not in pack order')
    per = frame['sector_chunks'] ** 2
    for si, s in enumerate(sector_rows):
        sec = sector_of(cell, si)
        if not fails.check(sec is not None, f['path'] + ': sector %d missing' % si):
            continue
        sblob = sec['blob']
        fails.check(s['bytes'] == len(sblob) and s['crc'] == F.crc32(sblob),
                    f['path'] + ': sector %d size/CRC mismatch' % si)
        ids = [r['id'] for r in sec['records'] if r['kind'] == b'CHNK']
        fails.check(ids == list(range(si * per, (si + 1) * per)), sec['path'] + ': holds other chunks')
    out_chunks = []
    for c in chunks:
        sec = sector_of(cell, c['sector'])
        r = record_of(sec['row'], c['offset']) if sec else None
        if not fails.check(r is not None and r['kind'] == b'CHNK' and r['id'] == c['index']
                           and c['sector'] == c['index'] // per and r['bytes'] == c['render'] + c['collision'],
                           f['path'] + ': chunk %d entry does not point at its record' % c['index']):
            continue
        try:
            parts = _read_chunk(r['data'])
        except ValueError as e:
            fails.append('chunk %d: %s' % (c['index'], e))
            continue
        fails.check(parts['render'] == c['render'] and len(parts['owned']) == c['owned_count']
                    and len(parts['reach']) == c['reach_count'], 'chunk %d: head differs from its entry' % c['index'])
        if 'ref' in parts:
            # format 0.7: the chunk's terrain is a TERR record placed at the reference's shift; every
            # reader below sees it where the engine's graft puts it (chim.format.translate_image)
            ref = parts['ref']
            t = record_of(ref['file'], ref['offset'])
            if not fails.check(t is not None and t['kind'] == b'TERR' and t['id'] == ref['id']
                               and t['bytes'] == ref['bytes'] and c['collision'] == 0,
                               f['path'] + ': chunk %d terrain reference does not point at its record'
                               % c['index']):
                continue
            try:
                image, render = _terrain_image(t['data'], ref['render'])
            except ValueError as e:
                fails.append(f['path'] + ': chunk %d terrain record: %s' % (c['index'], e))
                continue
            why = F.refuse_shift(image, ref['shift'])
            if not fails.check(why is None, f['path'] + ': chunk %d: %s' % (c['index'], why)):
                continue
            terrain_used.add(ref['id'])
            parts = dict(parts, image=F.translate_image(image, ref['shift']), image_render=render,
                         terrain_record=image)
        out_chunks.append(dict(c, **parts, file=sec['path']))
    why = _resolve_reach(out_chunks)
    if why:
        fails.append('%s: %s' % (f['path'], why))
    return (f['path'], frame, out_chunks), terrain_used


_SECTORS = {}       # per worker process: (root, path, size, mtime) -> parsed sector records (read_frames_task)


def _read_frames_task(task):
    """Worker of load_world: the frame files of TASK (root, [(frame index row, file row)], files) read and checked
    as _frame_read does in the parent, from the world's own files on disk. Returns [(failures, frame row or None,
    terrain ids, {chunk index: (terrain record file row, offset)})]: a referenced chunk's 'terrain_record' bytes are
    left out (the parent puts its own copy of that record back, so one copy of each record is kept)."""
    from chim import reach  # noqa: F401 (format 0.8 and 0.9 headers in a worker process)
    root, rows, files = task
    root = Path(root)

    def parsed(row):
        f = files[row]
        if f['kind'] != b'SECT':
            return None
        p = root / f['path']
        try:
            st = p.stat()
        except OSError:
            return None
        key = (str(p), st.st_size, st.st_mtime_ns)
        if key not in _SECTORS:
            if len(_SECTORS) > 256:
                _SECTORS.clear()
            blob = p.read_bytes()
            try:
                recs = F.read_sector(blob)
            except ValueError:
                recs = None
            _SECTORS[key] = (blob, recs, {r['offset']: r for r in recs} if recs is not None else None)
        return _SECTORS[key]
    by_cell = {}
    for row, f in enumerate(files):
        if f['kind'] == b'SECT':
            by_cell[(tuple(f['cell']), f['sector'])] = row

    def sector_of(cell, si):
        row = by_cell.get((cell, si))
        found = parsed(row) if row is not None else None
        if found is None or found[1] is None:
            return None
        return {'row': row, 'path': files[row]['path'], 'records': found[1], 'blob': found[0]}

    def record_of(row, offset):
        if not 0 <= row < len(files):
            return None
        found = parsed(row)
        return found[2].get(offset) if found is not None and found[2] is not None else None
    out = []
    for row in rows:
        f = files[row]
        fails = Failures()
        frame_row, used = _frame_read(f, (root / f['path']).read_bytes(), sector_of, record_of, fails)
        refs = {}
        if frame_row is not None:
            for c in frame_row[2]:
                if 'terrain_record' in c:
                    refs[c['index']] = (c['ref']['file'], c['ref']['offset'])
                    del c['terrain_record']
        out.append((list(fails), frame_row, used, refs))
    return out


def _terrain_records_task(datas):
    """Worker of load_world: the terrain image of each TERR record's data (_terrain_image, as the parent decoded it
    for each chunk that references the record)."""
    return [_terrain_image(data, 0)[0] for data in datas]


def load_world(out, fails, jobs=1):
    """World format 0.8 (EXPERIMENTAL) is read too (chim.placed widens chim.format's versions when imported).
    Read every file of a CHIM world and check the file structure: the index lists exactly the
    files on disk, sizes and CRCs match, every sector file is tiled exactly by its records, the
    frame and index directories point at those records, and every chunk, model and texture is
    stored in exactly one record. JOBS > 1: the frame files are read on the worker pool, frames in groups
    (BUILD-CHIM-SERIAL-SECTIONS-44: about 1.5 minutes on one core for 1,351 frames, mostly placing the referenced
    terrain); the same frames, failures and order."""
    from chim import placed  # noqa: F401 (format 0.8 headers)
    from chim import reach  # noqa: F401 (format 0.9 headers)
    root = Path(out) / 'chim'
    sizes = ffs_rules(root, fails)
    settings, files, mdir, tdir = F.read_index((root / 'world.cwi').read_bytes())
    listed = {f['path'] for f in files} | {'world.cwi'}
    fails.check(set(sizes) == listed, 'index lists %s, disk holds %s' % (sorted(listed - set(sizes)),
                                                                         sorted(set(sizes) - listed)))
    blobs = {}
    for f in files:
        data = (root / f['path']).read_bytes() if (root / f['path']).is_file() else b''
        blobs[f['path']] = data
        fails.check(len(data) == f['bytes'] and F.crc32(data) == f['crc'], 'index size/CRC mismatch: ' + f['path'])
    records = {}                        # (file row, offset) -> record
    stored = collections.Counter()      # (kind, id, frame) -> records
    sectors = {}
    for row, f in enumerate(files):
        if f['kind'] != b'SECT':
            continue
        try:
            recs = F.read_sector(blobs[f['path']])
        except ValueError as e:
            fails.append('%s: %s' % (f['path'], e))
            continue
        fails.check(len(recs) == f['entries'], 'sector record count differs from its index row: ' + f['path'])
        kinds = [r['kind'] for r in recs]
        fails.check(kinds == sorted(kinds, key=F.RECORD_KINDS.index),
                    f['path'] + ': records not in the order chunks, terrain, models, textures')
        for kind in (b'TERR', b'MODL', b'TEXR'):
            ids = [r['id'] for r in recs if r['kind'] == kind]
            fails.check(ids == sorted(ids), f['path'] + ': %s records not in id order' % kind.decode())
        sectors[(tuple(f['cell']), f['sector'])] = {'row': row, 'path': f['path'], 'records': recs}
        for r in recs:
            records[(row, r['offset'])] = r
            stored[(r['kind'], r['id'], tuple(f['cell']) if r['kind'] == b'CHNK' else None)] += 1
    fails.check(all(n == 1 for n in stored.values()), 'records stored more than once: %s'
                % sorted(k[:2] for k, n in stored.items() if n > 1)[:5])
    textures, models = [], []
    for kind, directory, out_list in ((b'TEXR', tdir, textures), (b'MODL', mdir, models)):
        for i, e in enumerate(directory):
            r = records.get((e['file'], e['offset']))
            ok = fails.check(r is not None and r['kind'] == kind and r['id'] == i and r['bytes'] == e['bytes'],
                             '%s %d: the index directory does not point at its record' % (kind.decode(), i))
            data = r['data'] if ok else b''
            item = dict(e, file=files[e['file']]['path'] if e['file'] < len(files) else '?', file_row=e['file'])
            item['miptex' if kind == b'TEXR' else 'image'] = data
            out_list.append(item)
        fails.check(sum(1 for k in stored if k[0] == kind) == len(directory),
                    '%s records without a directory entry' % kind.decode())
    frames = []
    terrain_used = set()
    fram_rows = [row for row, f in enumerate(files) if f['kind'] == b'FRAM']
    from build_parallel import stage_ceiling
    jobs = stage_ceiling(jobs)
    if jobs > 1 and len(fram_rows) > 1:
        # the frame files on the workers, in groups (a group's sectors and the records they reference are read
        # there from the world's files, which match the blobs checked above); failures and frames in file order
        from build_parallel import ordered_map
        lean = [{k: f[k] for k in ('path', 'kind', 'cell', 'sector', 'entries')} for f in files]
        size = max(1, -(-len(fram_rows) // (4 * jobs)))
        groups = [fram_rows[k:k + size] for k in range(0, len(fram_rows), size)]
        wanted = {}               # (file row, offset) of a terrain record -> the chunks that reference it
        for found in ordered_map(_read_frames_task, [(str(root), group, lean) for group in groups],
                                 min(jobs, len(groups)), cost=lambda t: sum(t[2][r]['entries'] for r in t[1])):
            for found_fails, frame_row, used, refs in found:
                fails.extend(found_fails)
                terrain_used |= used
                if frame_row is None:
                    continue
                for c in frame_row[2]:
                    if c['index'] in refs:
                        wanted.setdefault(refs[c['index']], []).append(c)
                frames.append(frame_row)
        # each referenced terrain record decoded once, on the workers (the parent decoded it again for every chunk
        # that references it, 305,568 decodes of 97,369 records on one core: about 4.5 of the 7.8 minutes the
        # v0.0.48-dev2 validation took on 2.1 of 13.8 cores, BUILD-POOL-TINY-UNITS-48); chunks sharing a record
        # share its bytes. The same bytes as before (_terrain_image of the record, as _read_frames_task leaves out).
        for k in [k for k in wanted if bytes(records[k]['data'][:4]) not in (b'THG1', b'TRC1')]:
            image = _terrain_image(records[k]['data'], 0)[0]       # a plain record is its own image
            for c in wanted.pop(k):
                c['terrain_record'] = image
        keys = sorted(wanted)
        step = max(1, -(-len(keys) // (4 * jobs)))
        batches = [[records[k]['data'] for k in keys[at:at + step]] for at in range(0, len(keys), step)]
        decoded = [image for batch in ordered_map(_terrain_records_task, batches, min(jobs, len(batches)) or 1,
                                                  cost=lambda b: sum(len(d) for d in b))
                   for image in batch]
        if len(decoded) != len(keys):
            raise ValueError('CHIM world: %d of %d terrain records decoded' % (len(decoded), len(keys)))
        for k, image in zip(keys, decoded):
            for c in wanted[k]:
                c['terrain_record'] = image
        del wanted, batches, decoded
    else:
        def sector_of(cell, si):
            sec = sectors.get((cell, si))
            return dict(sec, blob=blobs[sec['path']]) if sec is not None else None
        for row in fram_rows:
            f = files[row]
            frame_row, used = _frame_read(f, blobs[f['path']], sector_of,
                                          lambda r, o: records.get((r, o)), fails)
            terrain_used |= used
            if frame_row is not None:
                frames.append(frame_row)
    fails.check(settings['models'] == len(models) and settings['textures'] == len(textures)
                and settings['frames'] == len(frames), 'index totals do not match the files')
    stored_terrain = {k[1] for k in stored if k[0] == b'TERR'}
    fails.check(stored_terrain == terrain_used and stored_terrain == set(range(len(stored_terrain))),
                'terrain records %s are not each referenced, or ids not 0..n-1'
                % sorted(stored_terrain ^ terrain_used)[:5])
    return settings, files, sizes, textures, models, frames


_FRAME_FILES = {}          # per process: (path, size, mtime) -> bytes, for load_frame
_FRAME_FILES_MAX = 96


def loaded_world(out, world=None, jobs=1):
    """(settings, files, sizes, textures, models, frames) of the CHIM world in OUT: the given world (the dict the
    step's validation read with load_world, which the gates after it use instead of reading and decoding every
    file again: about 13 s each on 726 frames, BUILD-CHIM-STAGE-SERIAL-TAIL-36), else load_world. Failures of
    the read are raised as ValueError(first failure)."""
    if world is not None:
        return (world['settings'], world['files'], world['sizes'], world['textures'], world['models'],
                world['frames'])
    fails = Failures()
    loaded = load_world(out, fails, jobs)
    if fails:
        raise ValueError(fails[0])
    return loaded


def _world_file(root, rel):
    """The bytes of one CHIM world file, kept per process (a small cache: the stair gate's workers read a
    frame's sectors and the model records it places, often again for the next core of the same frame)."""
    p = Path(root) / rel
    st = p.stat()
    key = (str(p), st.st_size, st.st_mtime_ns)
    data = _FRAME_FILES.get(key)
    if data is None:
        if len(_FRAME_FILES) >= _FRAME_FILES_MAX:
            _FRAME_FILES.pop(next(iter(_FRAME_FILES)))
        data = _FRAME_FILES[key] = p.read_bytes()
    return data


def load_frame(out, frame_index):
    """One frame of a CHIM world read from its own files only (CHIM-STAIR-GATE-WORLD-RELOAD-36): (frame row, models) where
    the frame row is load_world's frames[frame_index] (path, frame, chunks), byte for byte, and models is
    {model id: load_world's model entry} for every model its chunks place. Reads the index, the frame file,
    its sector files, the records its terrain references point at and the records of its models; no
    checks (the caller has validated the world: load_world / validate). The stair gate's workers used to
    read and check the whole world (8.9 s for 273 frames) for every frame they walked."""
    from chim import reach  # noqa: F401 (format 0.8 and 0.9 headers)
    root = Path(out) / 'chim'
    _, files, mdir, _ = F.read_index(_world_file(root, 'world.cwi'))
    fram = [f for f in files if f['kind'] == b'FRAM']
    f = fram[frame_index]
    frame, chunks, _ = F.read_frame(_world_file(root, f['path']))
    cell = tuple(f['cell'])
    rows = {(tuple(s['cell']), s['sector']): (row, s) for row, s in enumerate(files) if s['kind'] == b'SECT'
            and tuple(s['cell']) == cell}
    sectors = {}

    def sector(si):
        if si not in sectors:
            row, s = rows[(cell, si)]
            sectors[si] = (row, s['path'], {r['offset']: r for r in F.read_sector(_world_file(root, s['path']))})
        return sectors[si]

    def record(row, offset, size):
        return _world_file(root, files[row]['path'])[offset:offset + size]
    out_chunks = []
    for c in chunks:
        _, path, recs = sector(c['sector'])
        parts = _read_chunk(recs[c['offset']]['data'])
        if 'ref' in parts:
            ref = parts['ref']
            t, render = _terrain_image(record(ref['file'], ref['offset'], ref['bytes']), ref['render'])
            parts = dict(parts, image=F.translate_image(t, ref['shift']), image_render=render,
                         terrain_record=t)
        out_chunks.append(dict(c, **parts, file=path))
    why = _resolve_reach(out_chunks)
    if why:
        raise ValueError('%s: %s' % (f['path'], why))
    models = {}
    for c in out_chunks:
        for r in c['owned'] + c['reach']:
            i = r['model']
            if i not in models and 0 <= i < len(mdir):
                e = mdir[i]
                models[i] = dict(e, file=files[e['file']]['path'] if e['file'] < len(files) else '?',
                                 file_row=e['file'], image=record(e['file'], e['offset'], e['bytes']))
    return (f['path'], frame, out_chunks), models


def first_met(chunks, models_tex):
    """Model and texture ids in the order a walk through the chunks first meets them, with the sector
    each is first met in (the home rule): a chunk's ground textures, then each placement record's
    model (owned, then reach copies, by id) and that model's textures."""
    model_order, texture_order, model_home, texture_home = [], [], {}, {}

    def texture(t, sector):
        if t not in texture_home:
            texture_home[t] = sector
            texture_order.append(t)
    for c in chunks:
        for t in c['terrain_textures']:
            texture(t, c['sector'])
        for r in c['owned'] + c['reach']:
            m = r['model']
            if m not in model_home and 0 <= m < len(models_tex):
                model_home[m] = c['sector']
                model_order.append(m)
                for t in models_tex[m]:
                    texture(t, c['sector'])
    return model_order, texture_order, model_home, texture_home


def source_sections(source, frames):
    """{frame file path: its source section}. A manifest with "frames" has a section per frame
    (matched by cell); an older one-frame manifest is the section of the only frame."""
    if source is None:
        return {}
    if 'frames' not in source:
        return {frames[0][0]: source} if len(frames) == 1 else {}
    by_cell = {tuple(s['cell']): s for s in source['frames']}
    return {path: by_cell[tuple(frame['cell'])] for path, frame, _ in frames if tuple(frame['cell']) in by_cell}


def frame_of_point(world, x, y):
    """Index of the frame whose ground holds the Morrowind position (x, y), or None."""
    for k, (_, frame, _) in enumerate(world['frames']):
        lxp, lyp = (x - frame['centre'][0]) * 0.25, (y - frame['centre'][1]) * 0.25
        (lx, ly), g = frame['low'], frame['grain']
        if lx <= lxp < lx + frame['nx'] * g and ly <= lyp < ly + frame['ny'] * g:
            return k
    return None


def sky_bank_texels(textures, palette, exempt=()):
    """CHIM-TEXTURE-SPECKS-33 gate: with a palette that passes the image's sky-bank guard, no CHIM
    texture may keep texels on the seven banked entries (the image repaints them as sky colours, so
    such texels show as bright specks). Textures an opted-in texture effect changed (`exempt`
    identities, from the receipt) are left out. Returns [(texture name, texels on the bank)]."""
    import numpy as np
    from sky_palette_overlay import BANK, bank_safe
    if palette is None or not bank_safe(palette):
        return []
    banked = np.zeros(256, bool)
    banked[list(BANK)] = True
    found = []
    for t in textures:
        if t['name'] in exempt:
            continue
        mip = t['miptex']
        w, h, *offsets = struct.unpack_from('<6I', mip, 16)
        n = 0
        for level, at in enumerate(offsets):
            size = (w >> level) * (h >> level)
            if at and size and at + size <= len(mip):
                n += int(banked[np.frombuffer(mip, np.uint8, size, at)].sum())
        if n:
            found.append((t['name'], n))
    return found


def _early_chunks(args):
    """Worker of early_frame_failures: the checks of a group of chunks: (failure lines, the samples terrain_coverage
    decided on both sides of a face edge)."""
    items, section = args
    fails = Failures()
    decided = []
    for chunk, box in items:
        terrain_coverage(chunk, box, section, fails, decided)
        hull_seams(chunk, box, section, fails)
    return list(fails), decided


def early_frame_failures(spec, section, name, jobs=1):
    """The frame's terrain geometry checks (hull seams, ground coverage) on its terrain units, as soon as they are
    built and before the world is assembled (BUILD-CHIM-VALIDATE-LATE-36): the same checks validate() runs on
    the finished world, so a bad chunk stops the chim stage at its frame instead of at the end. A referenced
    unit (format 0.7) is placed first (chim.format.translate_image). Chunks are checked in up to `jobs`
    processes. Returns failure lines naming the frame."""
    frame = spec['frame']
    g = frame['span'][0] / (max(cx for cx, _ in spec['terrain']) + 1)       # the chunk grain
    lx, ly = frame['low']
    items = []
    for (cx, cy), unit in sorted(spec['terrain'].items()):
        image = F.brush_image(unit['lumps'])[0]
        chunk = {'cx': cx, 'cy': cy}
        if unit.get('offset'):
            image = F.translate_image(image, unit['offset'])
            chunk['ref'] = {'shift': tuple(unit['offset'])}
        chunk['image'] = image
        items.append((chunk, (lx + cx * g, ly + cy * g, lx + (cx + 1) * g, ly + (cy + 1) * g)))
    label = 'frame of %s (cell %d,%d)' % (name, frame['cell'][0], frame['cell'][1])
    # the frame's checks are one unit keyed by SHA-256 of exactly what they read (every chunk's placed image,
    # place and reference flag, and the frame's source section): reused from the hashed pool while unchanged
    cache = check_cache()
    key = None
    if cache is not None:
        h = hashlib.sha256(json.dumps(['early', section], sort_keys=True, default=str).encode())
        for chunk, box in items:
            h.update(hashlib.sha256(chunk['image']).digest())
            h.update(json.dumps([chunk['cx'], chunk['cy'], list(box), 'ref' in chunk]).encode())
        key = h.hexdigest()
        hit = cache.load(key)
        if hit is not None:
            stored = hit[0]
            if isinstance(stored, dict):
                line = edge_sample_text(label, stored.get('edge_samples'))
                if line:
                    print('[chim] ' + line, flush=True)
                stored = stored['fails']
            return ['%s: %s' % (label, f) for f in stored]
    from build_parallel import completed_map, live_jobs      # the stage's workers now, not its start share
    jobs = max(1, min(int(live_jobs(jobs or 1)), len(items)))
    groups = [(items[k::jobs], section) for k in range(jobs)]
    found, decided = [], []
    # on the stage's own worker pool, under its allowance and memory guard, with a lost worker's groups sent out again
    # (BUILD-OOM-DEGRADE-NOT-DIE-54); it used to fork a pool of its own from the CHIM main process, outside both, and a
    # tester's build died there after 38 h when the kernel killed one of those workers for memory
    # (BUILD-CHIM-EARLY-CHECK-POOL-55)
    for lines, edges in completed_map(_early_chunks, groups, jobs, cost=lambda group: len(group[0])):   # per group
        found += lines
        decided += edges
    decided.sort(key=lambda d: (d['chunk'], d['tile'], d['local']))
    if key is not None:
        import cache_provenance
        cache_provenance.name_unit(cache, key, lambda: label, lambda: [('section', section)] + [('chunk %d,%d' % (c['cx'], c['cy']), c['image']) for c, _ in items])
        cache.store(key, {'fails': sorted(found), 'edge_samples': decided})
    # every sample decided on both sides of a face edge is named in the log (none is hidden by the band)
    line = edge_sample_text(label, decided)
    if line:
        print('[chim] ' + line, flush=True)
    return ['%s: %s' % (label, f) for f in sorted(found)]


def frame_label(path, frame, section=None):
    """A failing frame's name in a failure line: its file, cell and area (a CHIM region frame's area names
    its region cell: rcpX_mY is cell X,-Y)."""
    area = (section or {}).get('town')
    return 'frame %s (cell %d,%d%s)' % (path, frame['cell'][0], frame['cell'][1], ', area %s' % area if area else '')


def _chunk_checks(task):
    """Worker of validate(): one frame's per-chunk checks (brush image, world subtree, ground coverage, hull
    seams), each chunk's failures kept apart so validate() lists them in its own order. Pure: the same
    results in any worker and any order (BUILD-CHIM-STAGE-SERIAL-TAIL-36)."""
    chunks, ntextures, section, cache = task[:4]
    looked = len(task) > 4 and task[4]          # the parent's lookup already missed (_keyed_pool_map)
    key = None
    if cache is not None:
        key = _chunk_key(task)
        found = None if looked else cache.load(key)
        if found is not None:
            return _chunk_hit(found)
    out = []
    for c, box in chunks:
        lumps = F.read_brush_image(c['image'])
        bc = Failures()
        refs = brush_checks(lumps, ntextures, 'chunk %d,%d terrain' % (c['cx'], c['cy']), bc)
        tf = Failures()
        tree = world_tree(lumps, 'chunk %d,%d' % (c['cx'], c['cy']), tf)
        cov, seam, tiles, samples, decided = Failures(), Failures(), 0, 0, []
        if section is not None:
            tiles = terrain_coverage(c, box, section, cov, decided) or 0
            samples = hull_seams(c, box, section, seam) or 0
        out.append({'faces': len(lumps[7]) // 20, 'texture_refs': F.read_texture_refs(lumps[2]),
                    'brush_fails': list(bc), 'refs': refs, 'tree': _packed_tree(tree), 'tree_fails': list(tf),
                    'coverage_fails': list(cov), 'tiles': tiles, 'seam_fails': list(seam), 'samples': samples,
                    'edge_samples': decided})
    if key is not None:
        import cache_provenance
        cache_provenance.name_unit(cache, key, lambda: 'terrain chunks ' + ' '.join('%d,%d' % (c['cx'], c['cy']) for c, _ in chunks), lambda: [('textures', ntextures), ('section', section)] + [('chunk %d,%d' % (c['cx'], c['cy']), c['image']) for c, _ in chunks])
        cache.store(key, [dict(r, tree=_tree_to_json(r['tree'])) for r in out])
    return out


def _chunk_key(task):
    """The unit key of a frame's chunk checks: SHA-256 of exactly what they read: every chunk's brush image, place
    and reference flag, the texture count and the frame's source section (reused while unchanged)."""
    chunks, ntextures, section = task[:3]
    h = hashlib.sha256(json.dumps([ntextures, section], sort_keys=True, default=str).encode())
    for c, box in chunks:
        h.update(hashlib.sha256(c['image']).digest())
        h.update(json.dumps([c['cx'], c['cy'], list(box), 'ref' in c]).encode())
    return h.hexdigest()


def _chunk_hit(found):
    return [dict(r, tree=_tree_from_json(r['tree'])) for r in found[0]]


def _model_key(task):
    """The unit key of a group of models' checks (_model_checks)."""
    items, ntextures = task[:2]
    h = hashlib.sha256(json.dumps(ntextures).encode())
    for i, name, image, render in items:
        h.update(json.dumps([i, name, render]).encode())
        h.update(hashlib.sha256(image).digest())
    return h.hexdigest()


def _model_hit(found):
    return [(f, r, (tuple(b[0]), tuple(b[1]))) for f, r, b in found[0]]


def _lookup_task(task):
    """Worker of _keyed_pool_map: a unit's stored result by its key, made ready as its worker returns it, or None."""
    kind, key, cache = task
    found = cache.load(key)
    if found is None:
        return None
    return _chunk_hit(found) if kind == 'chunks' else _model_hit(found)


VALIDATE_LOOKUP_ENV = 'AMIWIND_CHIM_VALIDATE_LOOKUP'
VALIDATE_LOOKUP_MODES = ('keys', 'in-task')


def _keyed_pool_map(function, kind, key_of, tasks, jobs, cost, cache):
    """_pool_map of the cached frame and model checks: the parent works out every unit's key (SHA-256 of what the
    unit reads; hashing is quick), the workers look the keys up and hand back the stored results, and only the units
    that missed go to the workers with their inputs (BUILD-CHIM-SERIAL-SECTIONS-44: the v0.0.44-dev1 try 3 build
    validated 1,351 frames in 4 min 59 s on 2 of 24 cores with every unit stored: every chunk image went through the
    pipes to a worker only to be hashed). AMIWIND_CHIM_VALIDATE_LOOKUP=in-task: each task carries its inputs and
    looks itself up (the method before v0.0.44). Same results, same order, same hit and miss counts."""
    import os
    mode = os.environ.get(VALIDATE_LOOKUP_ENV, 'keys')
    if mode not in VALIDATE_LOOKUP_MODES:
        raise ValueError('%s=%s: choose %s' % (VALIDATE_LOOKUP_ENV, mode, ' or '.join(VALIDATE_LOOKUP_MODES)))
    from build_parallel import stage_ceiling
    if cache is None or mode == 'in-task' or stage_ceiling(jobs) <= 1 or len(tasks) < 2:
        return _pool_map(function, tasks, jobs, cost)
    keys = [key_of(t) for t in tasks]
    results = _pool_map(_lookup_task, [(kind, key, cache) for key in keys], jobs, None)
    missed = [i for i, r in enumerate(results) if r is None]
    if missed:
        for i, found in zip(missed, _pool_map(function, [tuple(tasks[i][:4] if kind == 'chunks' else tasks[i][:3])
                                                         + (True,) for i in missed], jobs, cost)):
            results[i] = found
    return results


def set_bits(row, n):
    """The indexes below N of the set bits of a decompressed visibility row, in order (row_to_bits' True places).
    Only the non-zero bytes are looked at: the main process decoded every chunk's PVS row bit by bit (308,754 rows,
    about 6 s of the v0.0.51-dev1 validation; BUILD-CHIM-STAGE-SERIAL-TAIL-36)."""
    out = []
    for i, byte in enumerate(row):
        if byte:
            base = i << 3
            for bit in range(8):
                if byte >> bit & 1 and base + bit < n:
                    out.append(base + bit)
    return out


class PackedNodes:
    """A chunk subtree's nodes (world_tree: (normal, dist, front, back) each) held as three arrays: indexed and
    iterated as that list, but pickled as three arrays instead of one array per node. The chunk trees went
    between the processes as 441 MB of per-node arrays, 7 of the main process's 9 s packing the cross-check
    tasks, so the workers waited on it (BUILD-CHIM-STAGE-SERIAL-TAIL-36, v0.0.51-dev1: 4.99 of 22 cores)."""
    __slots__ = ('normals', 'dists', 'children')

    def __init__(self, normals, dists, children):
        self.normals, self.dists, self.children = normals, dists, children

    @classmethod
    def of(cls, nodes):
        """float32 planes and int32 children: the file's own sizes (the plane lump's '<4f', the node lump's int16
        children), so no value changes (a float32 read back as a float is the value world_tree made)."""
        import numpy as np
        n = len(nodes)
        return cls(np.array([x[0] for x in nodes], dtype=np.float32).reshape(n, 3),
                   np.array([x[1] for x in nodes], dtype=np.float32).reshape(n),
                   np.array([(x[2], x[3]) for x in nodes], dtype=np.int32).reshape(n, 2))

    def __len__(self):
        return len(self.dists)

    def __getitem__(self, i):
        if isinstance(i, slice):
            return [self[k] for k in range(*i.indices(len(self)))]
        return (self.normals[i].astype(float), float(self.dists[i]), int(self.children[i, 0]),
                int(self.children[i, 1]))

    def __iter__(self):
        return (self[i] for i in range(len(self)))

    def tolist(self):
        """[[normal, dist, front, back], ...] as plain numbers (comparisons and digests)."""
        return [[[float(v) for v in n], float(d), int(c[0]), int(c[1])]
                for n, d, c in zip(self.normals, self.dists, self.children)]

    def __eq__(self, other):
        return isinstance(other, PackedNodes) and self.tolist() == other.tolist()

    __hash__ = None

    def unpack(self):
        """The plain list world_tree makes (the per-node checks index it many times)."""
        normals = self.normals.astype(float)
        return [(normals[i], float(self.dists[i]), int(self.children[i, 0]), int(self.children[i, 1]))
                for i in range(len(self))]


def _packed_tree(tree):
    nodes, leaves = tree
    return (nodes if isinstance(nodes, PackedNodes) else PackedNodes.of(nodes)), list(leaves)


def _plain_tree(tree):
    nodes, leaves = tree
    return (nodes.unpack() if isinstance(nodes, PackedNodes) else nodes), leaves


def _tree_to_json(tree):
    nodes, leaves = tree
    return [[[float(v) for v in n[0]], n[1], n[2], n[3]] for n in nodes], list(leaves)


def _tree_from_json(value):
    """A stored tree, packed (PackedNodes): it goes from the lookup worker to the main process and on to the
    cross-check worker as three arrays."""
    nodes, leaves = value
    return PackedNodes.of(nodes), list(leaves)


def _model_checks(task):
    """Worker of validate(): brush checks and bounds of a group of models (index, name, image, render)."""
    items, ntextures, cache = task[:3]
    looked = len(task) > 3 and task[3]          # the parent's lookup already missed (_keyed_pool_map)
    key = None
    if cache is not None:
        key = _model_key(task)
        found = None if looked else cache.load(key)
        if found is not None:
            return _model_hit(found)
    out = []
    for i, name, image, render in items:
        fails = Failures()
        lumps = F.read_brush_image(image)
        fails.check(F.render_extent(image) <= render + 3 and render <= F.render_extent(image),
                    'model %d: render part does not end at the collision lumps' % i)
        refs = brush_checks(lumps, ntextures, 'model %d (%s)' % (i, name), fails)
        d = struct.unpack('<9f7i', lumps[14][:64]) if len(lumps[14]) >= 64 else (0,) * 16
        # the engine loads a placed model's point hull as hull 0's clipnodes from headnode[0]: it needs a node
        # (an empty node lump is refused on load) and a node root (a leaf root reads as contents: -2 is solid)
        # (CHIM-EMPTY-POINT-HULL-36)
        fails.check(len(lumps[5]) >= 24 and 0 <= d[9] < len(lumps[5]) // 24,
                    'model %d (%s): point hull without a node (%d nodes, root %d); the engine refuses it or reads '
                    'it as solid' % (i, name, len(lumps[5]) // 24, d[9]))
        out.append((list(fails), refs, (d[0:3], d[3:6])))
    if key is not None:
        import cache_provenance
        cache_provenance.name_unit(cache, key, lambda: 'models %s-%s' % (items[0][0], items[-1][0]) if items else 'models', lambda: [('textures', ntextures)] + [('model %d %s' % (i, name), image) for i, name, image, _ in items])
        cache.store(key, [[f, r, [list(b[0]), list(b[1])]] for f, r, b in out])
    return out


def _frame_cross_checks(task):
    """Worker of validate() (or in its process): one frame's owner and reach-copy checks and its PVS and
    placement-row checks, from the frame's records, chunk trees and decoded PVS rows. Pure: the same
    failures in the same order in any worker. Returns (owner/copy failures, PVS/row failures, leaves per
    placement, chunks per placement, placement rows {cell: pids}, ring {cell: cells})."""
    from world_chunk_estimate import placed_box
    owners, copies, order, trees, vis = task['owners'], task['copies'], task['order'], task['trees'], task['vis']
    pvs_fails = {}
    if vis is None:
        # the chunks' PVS rows decoded here, on the worker (they were decoded in the main process before;
        # BUILD-CHIM-STAGE-SERIAL-TAIL-36): the same sets, the same failure texts (put back in their place there)
        vis = {}
        nbytes = (len(order) + 7) // 8
        for cell, raw in task['pvs']:
            try:
                vis[cell] = {order[k] for k in set_bits(decompress_row(raw, nbytes), len(order))}
            except ValueError as e:
                pvs_fails[cell] = 'chunk %d,%d: PVS row: %s' % (cell[0], cell[1], e)
                vis[cell] = set()
    trees = {k: _plain_tree(t) for k, t in trees.items()}     # packed between the processes (PackedNodes)
    g, lx, ly, nx, ny = task['grid']
    nmodels, bounds, hidden, offs = task['models'], task['bounds'], task['hidden'], task['offs']
    fails = Failures()
    leaf_counts, chunk_counts = [], []
    # owners and reach copies
    for ref, rows in owners.items():
        if not fails.check(len(rows) == 1, 'placement %d stored as owner %d times' % (ref, len(rows))):
            continue
        _, ci, r = rows[0]
        x, y = r['origin'][0], r['origin'][1]
        own = (min(nx - 1, max(0, int((x - lx) // g))), min(ny - 1, max(0, int((y - ly) // g))))
        fails.check(order[ci] == own, 'placement %d: owner chunk does not hold its origin' % ref)
        if r['model'] >= nmodels:
            continue
        lo, hi = placed_box(r['origin'], r.get('angles', (0.0, r['yaw'], 0.0)), *bounds[r['model']])
        box = (tuple(int(math.floor(v - 1)) for v in lo), tuple(int(math.ceil(v + 1)) for v in hi))
        fails.check(tuple(r['box']) == box, 'placement %d: stored drawn box %s, model bounds give %s'
                    % (ref, r['box'], box))
        lo, hi = r['box']
        a = (min(nx - 1, max(0, int((lo[0] - lx) // g))), min(ny - 1, max(0, int((lo[1] - ly) // g))))
        b = (min(nx - 1, max(0, int((hi[0] - lx) // g))), min(ny - 1, max(0, int((hi[1] - ly) // g))))
        want = {(i, j) for i in range(a[0], b[0] + 1) for j in range(a[1], b[1] + 1)} - {own}
        leaves = sum(len(box_leaves(*trees[k], lo, hi)) for k in want | {own} if k in trees)
        fails.check(r['leaves'] == min(leaves, 65535), 'placement %d: record says %d leaves, its box reaches %d'
                    % (ref, r['leaves'], leaves))
        fails.check(bool(r['flags'] & F.FLAG_OVER_16_LEAVES) == (leaves > F.MAX_ENT_LEAFS),
                    'placement %d: over-16-leaves flag wrong' % ref)
        if hidden is not None:
            fails.check(bool(r['flags'] & F.FLAG_STORY_HIDDEN) == (ref in hidden),
                        'placement %d: story-hidden flag differs from the source' % ref)
        leaf_counts.append(leaves)
        chunk_counts.append(len(want) + 1)
        got = [order[k] for _, k, _ in copies.get(ref, [])]
        fails.check(sorted(got) == sorted(want), 'placement %d: reach copies %s, drawn box touches %s'
                    % (ref, sorted(got), sorted(want)))
        fails.check(all(rr == r for _, _, rr in copies.get(ref, [])),
                    'placement %d: a reach copy differs from the owner record' % ref)
    fails.check(not set(copies) - set(owners), 'reach copies without an owner record: %s'
                % sorted(set(copies) - set(owners))[:5])
    rows_fails = Failures()
    # cluster PVS rows: itself and its neighbours, symmetric, nothing beyond the ring
    for c, seen in vis.items():
        ring = {(c[0] + dx, c[1] + dy) for dx, dy in offs}
        near = {(c[0] + dx, c[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & set(vis)
        rows_fails.check(near <= seen, 'chunk %d,%d: PVS misses itself or a neighbour' % c)
        rows_fails.check(seen <= ring, 'chunk %d,%d: PVS marks a chunk beyond the ring' % c)
        rows_fails.check(all(c in vis.get(b, set()) for b in seen), 'chunk %d,%d: PVS not symmetric' % c)
    # potentially visible placements: a bit row over the frame's placements (from its lowest id)
    records_of = {cell: records for cell, records, _ in task['rows']}
    frame_pids = [rows[0][2]['pid'] for rows in owners.values()]
    base = min(frame_pids) if frame_pids else 0
    pvl = {}
    owned_total = task['owned_total']
    for cell, _, row in task['rows']:
        try:
            marked = set_bits(decompress_row(row, (owned_total + 7) // 8), owned_total)
        except ValueError as e:
            rows_fails.append('chunk %d,%d: placement row: %s' % (cell[0], cell[1], e))
            continue
        seen = {base + k for k in marked}
        ring = {(cell[0] + dx, cell[1] + dy) for dx, dy in offs}
        cand = {r['pid'] for b in ring if b in records_of for r in records_of[b]}
        near = {r['pid'] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                for r in records_of.get((cell[0] + dx, cell[1] + dy), ())}
        rows_fails.check(seen <= cand, 'chunk %d,%d: placement row marks a placement outside the ring' % cell)
        rows_fails.check(near <= seen, 'chunk %d,%d: placement row misses a placement next to the chunk' % cell)
        pvl[cell] = seen
    ring = {c: {(c[0] + dx, c[1] + dy) for dx, dy in offs} & set(vis) for c in vis}
    return fails, rows_fails, leaf_counts, chunk_counts, pvl, ring, vis, pvs_fails


def _indexed_cross_checks(item):
    """Worker: (index, _frame_cross_checks of the task), for the in-order hand-back in validate()."""
    return item[0], _frame_cross_checks(item[1])


def _in_input_order(found):
    """Results of (index, result) pairs that come back as they finish, handed on in index order (each held only
    until its turn). The pool map that keeps its own order scanned every held future on each turn (about 16 s of
    the main process with 1,351 frames, BUILD-ORDERED-MAP-SCAN-51); this holds plain results in a dict."""
    held, following = {}, 0
    for index, result in found:
        held[index] = result
        while following in held:
            yield held.pop(following)
            following += 1
    if held:
        raise RuntimeError('validation cross-checks: results %s came back without the ones before them'
                           % sorted(held)[:5])


def check_cache(counted=False):
    """The validation's unit cache (pass_cache.PassCache 'chim-validate', AMIWIND_PASS_CACHE: the stage's
    hashed pool), or None when off. Keyed by the code its units' results come from, the frame's early checks
    (early_frame_failures with _early_chunks), the chunk checks (_chunk_checks) and the model checks (_model_checks)
    with what they reach, and by the settings that code reads (UNIT-CACHE-PLAIN-PATH-KEYS-MISS-WORKER-77: keyed on
    this module's path, it held the module's import-time code and its stage flow, not the early checks, and 23 files
    no unit reads). Which settings count follows from the code alone, so it is worked out once per process (each
    frame's early check opens the cache) and their values are read at every opening. counted: with a hit/miss tally
    (the caller reads it with summary(), which removes it)."""
    import os
    from pass_cache import PassCache, covered_lines, environment, folder, previous_digests, source_digest
    root = folder()
    if root is None:
        return None
    if 'settings' not in check_cache.__dict__:
        from unit_store import keyed_environment
        check_cache.settings = sorted(keyed_environment(environment(__file__), (
            (__file__, 'early_frame_failures'), (__file__, '_early_chunks'), (__file__, '_chunk_checks'),
            (__file__, '_model_checks')))[0])
    options = {'units': 'frame-checks, model-checks',
               'environment': {name: os.environ.get(name) for name in check_cache.settings}}
    if counted:
        return PassCache.open('chim-validate', options, (__file__, 'early_frame_failures'), (__file__, '_early_chunks'),
                              (__file__, '_chunk_checks'), (__file__, '_model_checks'))
    return PassCache('chim-validate', options,
                     source_digest((__file__, 'early_frame_failures'), (__file__, '_early_chunks'),
                                   (__file__, '_chunk_checks'), (__file__, '_model_checks')), root,
                     previous=previous_digests((__file__, 'early_frame_failures'), (__file__, '_early_chunks'),
                                               (__file__, '_chunk_checks'), (__file__, '_model_checks')),
                     covered=covered_lines((__file__, 'early_frame_failures'), (__file__, '_early_chunks'),
                                           (__file__, '_chunk_checks'), (__file__, '_model_checks')))


def _pool_map(function, tasks, jobs, cost):
    """function over tasks, results in input order, on the shared worker pool (build_parallel.ordered_map:
    largest first, follows the stage's live allowance); serially when jobs is 1."""
    jobs = max(1, int(jobs or 1))
    if jobs == 1 or len(tasks) < 2:
        return [function(t) for t in tasks]
    from build_parallel import ordered_map
    return list(ordered_map(function, tasks, min(jobs, len(tasks)), cost=cost))


MODEL_GROUP = 64          # models per validation task
CHUNK_GROUP = 256         # chunks per validation task of a big frame (cross_checks 'pool')


def validate(out, source=None, palette=None, jobs=1, cross_checks='pool'):
    """(failures, world) of the CHIM world in OUT. jobs: the worker pool's size for the frame and model checks
    and, with cross_checks 'pool' (the default), the whole-world cross-checks split into frame units;
    cross_checks 'serial' runs those one frame after another in this process (the method before v0.0.42).
    Same failures, same order, same world either way."""
    if cross_checks not in ('pool', 'serial'):
        raise ValueError('cross_checks: pool or serial, not %r' % (cross_checks,))
    from world_chunk_estimate import placed_box
    import build_profile      # the main process's parts as timed phases: time and cores in the build log
    current = [None]

    def part_phase(name, detail=None):
        if current[0] is not None:
            current[0].__exit__(None, None, None)
        # on stderr, with the validation's progress lines (stdout carries the report of tools/chim/validate.py)
        current[0] = build_profile.phase('CHIM validation: ' + name, detail, stream=sys.stderr).__enter__() \
            if name else None
        return current[0]
    fails = Failures()
    part_phase('load world')
    settings, files, sizes, textures, models, frames = load_world(out, fails, jobs)
    part_phase('textures and model checks', '%d textures, %d models' % (len(textures), len(models)))
    # textures: well formed and stored once
    tex_content = collections.Counter()
    for i, t in enumerate(textures):
        mip = t['miptex']
        name, w, h, *ofs = struct.unpack_from('<16s6I', mip)
        ok = fails.check((w, h) == (t['width'], t['height']) and w % 16 == 0 and h % 16 == 0
                         and len(mip) == 40 + w * h * 85 // 64 and ofs[0] == 40, 'texture %d: bad miptex' % i)
        engine = name.split(b'\0')[0].decode('ascii', 'replace')
        if ok:
            tex_content[F.texture_content(engine, mip)] += 1
    fails.check(all(v == 1 for v in tex_content.values()), 'textures: %d stored more than once'
                % sum(v - 1 for v in tex_content.values() if v > 1))
    fails.check(len({t['name'] for t in textures}) == len(textures), 'textures: duplicate identity names')
    receipt_path = Path(out) / 'chim-receipt.json'
    receipt = json.loads(receipt_path.read_text(encoding='utf-8')) if receipt_path.is_file() else {}
    exempt = {t for e in receipt.get('texture_effects') or [] for t in e.get('textures', [])}
    banked = sky_bank_texels(textures, palette, exempt)
    fails.check(not banked, 'textures: %d texels on the sky-bank palette entries in %d textures (first: %s); '
                'the image repaints them as sky colours (CHIM-TEXTURE-SPECKS-33)'
                % (sum(n for _, n in banked), len(banked), ', '.join('%s %d' % b for b in banked[:3])))
    used_tex = set()
    # models: well formed and stored once
    model_hash = collections.Counter(hashlib.sha256(m['image']).hexdigest() for m in models)
    fails.check(all(v == 1 for v in model_hash.values()), 'models: %d stored more than once'
                % sum(v - 1 for v in model_hash.values() if v > 1))
    fails.check(len({m['name'] for m in models}) == len(models), 'models: duplicate names')
    model_bounds, models_tex = [], []
    # brush checks of every model on the worker pool, MODEL_GROUP models per task
    rows = [(i, m['name'], m['image'], m['render']) for i, m in enumerate(models)]
    cache = check_cache(counted=True)
    groups = [(rows[k:k + MODEL_GROUP], len(textures), cache) for k in range(0, len(rows), MODEL_GROUP)]
    for group in _keyed_pool_map(_model_checks, 'models', _model_key, groups, jobs,
                                 lambda t: sum(len(m[2]) for m in t[0]), cache):
        for found, refs, bounds in group:
            fails.extend(found)
            models_tex.append(refs)
            used_tex.update(refs)
            model_bounds.append(bounds)
    del rows, groups
    part_phase('variant audit')
    # every baked variant against its mesh's base (chim.variant_audit, CHIM-STRIDER-SCALED-SEAMS-36): a reference
    # model's variants must all be its base transformed, with its vertices and edges; other meshes are reported
    from chim.variant_audit import audit_models, reference_stems
    references = reference_stems()
    variant_report = audit_models([{'name': m['name'], 'image': m['image']} for m in models], references,
                                  jobs=jobs if cross_checks == 'pool' else 1)
    for row in variant_report['failures']:
        fails.append('model %s: %s (base %s)' % (row['variant'], row['reason'], row['base']))
    for row in variant_report['topology_differences']:
        if row['mesh'] in references:
            fails.append('model %s: %d open edges, its base %s %d (vertices not shared as in the base)' % (
                row['variant'], row['topology']['open_edges'], row['base'], row['base_topology']['open_edges']))
    part_phase('source ownership and chunk checks', '%d frames' % len(frames))
    # chunks and placements
    all_refs = set()
    used_models = set()
    terrain_tiles = 0
    seam_samples = 0
    edge_samples = []           # the terrain samples decided on both sides of a face edge (terrain_coverage DECIDED)
    per_chunk = []
    pids = []
    leaf_counts, chunk_counts, visibility = [], [], []
    sector_path = {(tuple(f['cell']), f['sector']): f['path'] for f in files if f['kind'] == b'SECT'}
    sections = source_sections(source, frames)
    if source is not None:
        fails.check(len(sections) == len(frames) and (len(frames) == 1 or len(source.get('frames', [])) == len(frames)),
                    'source manifest: %d frame sections for %d frames' % (len(sections), len(frames)))
    # Older worlds retain the strict duplicate guard. New source-aware worlds
    # can share a reference only after original ownership and exact piece
    # readback both pass. Local chunk/reach validation below remains unchanged.
    ownership_verified = False
    if source is not None and ('ownership_index_sha256' in source or
                               any('frame_ownership' in s for s in sections.values())):
        from chim.ownership import binary_failures
        ownership_errors = binary_failures(out, source, sections, frames, models,
                                           jobs=jobs if cross_checks == 'pool' else 1)
        fails.extend('source ownership: ' + e for e in ownership_errors)
        ownership_verified = not ownership_errors
    met_models, met_textures = [], []
    met_model_set, met_texture_set = set(), set()
    # the per-chunk checks of every frame on the worker pool, a frame per task, largest first; with cross_checks
    # 'pool' a frame of more than CHUNK_GROUP chunks (a town) is split into runs of chunks, so one big frame
    # does not finish alone at the end (each run is its own unit, keyed by what it reads; results joined in
    # chunk order: the same results)
    tasks, runs = [], []
    group = CHUNK_GROUP if cross_checks == 'pool' and jobs > 1 else None
    for path, frame, chunks in frames:
        g, (lx, ly) = frame['grain'], frame['low']
        rows = [({k: c[k] for k in ('cx', 'cy', 'image', 'ref') if k in c},
                 (lx + c['cx'] * g, ly + c['cy'] * g, lx + (c['cx'] + 1) * g, ly + (c['cy'] + 1) * g))
                for c in chunks]
        step = group if group and len(rows) > group else max(1, len(rows))
        pieces = [rows[k:k + step] for k in range(0, len(rows), step)] or [rows]
        runs.append(len(pieces))
        tasks += [(piece, len(textures), sections.get(path), cache) for piece in pieces]
    done = iter(_keyed_pool_map(_chunk_checks, 'chunks', _chunk_key, tasks, jobs,
                                lambda t: sum(len(c['image']) for c, _ in t[0]), cache))
    checked = [[r for _ in range(n) for r in next(done)] for n in runs]
    del tasks, done
    if cache is not None:
        used = cache.summary()
        print('CHIM validation units: %d reused, %d checked (frame and model checks, by SHA-256 of their inputs)'
              % (used['hits'], used['misses']), file=sys.stderr, flush=True)
    # The per-frame checks in three parts, in the order the failures are listed: (1) the chunk records, here;
    # (2) owners and reach copies and (3) the PVS and placement rows: the whole-world cross-checks, one unit per
    # frame (_frame_cross_checks), on the worker pool largest first (cross_checks 'pool', the default) or one
    # frame after another in this process ('serial', the method before v0.0.42); the same failures in the same
    # order either way (fixlist B3, BUILD-CHIM-STAGE-SERIAL-TAIL-36). The checks that need every frame before it
    # (homes in the pack walk, placements owned by two frames) stay here, between the parts.
    from asset_census import ring_offsets
    import progress_line
    setup_timer = part_phase('frame set-up', '%d frames' % len(frames))
    current[0] = None          # ended below with its summary
    offs = None
    states = []
    for (path, frame, chunks), results in zip(frames, checked):
        part1 = Failures()
        g, (lx, ly), nx, ny = frame['grain'], frame['low'], frame['nx'], frame['ny']
        order = F.sector_order(nx, ny, frame['sector_chunks'])[0]
        owners = collections.defaultdict(list)
        copies = collections.defaultdict(list)
        trees, pvs_rows, pvs_at = {}, [], []
        frame_chunks = []
        for c, done in zip(chunks, results):
            part1.check(F.render_extent(c['image']) >= c['image_render'], path + ': chunk %d collision before render'
                        % c['index'])
            part1.extend(done['brush_fails'])
            used_tex.update(done['refs'])
            part1.extend(done['tree_fails'])
            trees[(c['cx'], c['cy'])] = done['tree']
            part1.check(c['leaves'] == len(trees[(c['cx'], c['cy'])][1]) - 1,
                        'chunk %d,%d: head leaf count differs from its subtree' % (c['cx'], c['cy']))
            # the PVS row is decoded with the frame's cross-checks (on the workers); a failure goes back here
            pvs_rows.append(((c['cx'], c['cy']), c['pvs']))
            pvs_at.append((len(part1), (c['cx'], c['cy'])))
            if sections.get(path) is not None:
                part1.extend(done['coverage_fails'])
                terrain_tiles += done['tiles']
                part1.extend(done['seam_fails'])
                seam_samples += done['samples']
                edge_samples += [dict(d, frame=path) for d in done.get('edge_samples', ())]
            for r in c['owned']:
                owners[r['ref']].append((path, c['index'], r))
                part1.check(r['owner'] == c['index'], 'placement %d: owner record names another chunk' % r['ref'])
            for r in c['reach']:
                copies[r['ref']].append((path, c['index'], r))
            for r in c['owned'] + c['reach']:
                if part1.check(r['model'] < len(models), 'placement %d: model id out of range' % r['ref']):
                    used_models.add(r['model'])
            entry = {'file': c['file'], 'frame': path, 'index': c['index'], 'cell': (c['cx'], c['cy']),
                     'sector': c['sector'], 'offset': c['offset'], 'render': c['render'],
                     'collision': c['collision'], 'faces': done['faces'], 'owned': c['owned'],
                     'reach': c['reach'], 'records': c['owned'] + c['reach'],
                     'terrain_textures': done['texture_refs']}
            per_chunk.append(entry)
            frame_chunks.append(entry)
        if offs is None or offs[0] != g:
            offs = (g, ring_offsets(g, settings['draw_distance'] + settings['hysteresis']))
        section = sections.get(path)
        used_here = {r['model'] for rows in owners.values() for _, _, r in rows if r['model'] < len(models)}
        task = {'owners': dict(owners), 'copies': dict(copies), 'order': order, 'grid': (g, lx, ly, nx, ny),
                'models': len(models), 'bounds': {m: model_bounds[m] for m in used_here}, 'trees': trees,
                'hidden': None if section is None else section.get('story_hidden', []), 'offs': offs[1],
                'vis': None, 'pvs': pvs_rows,
                'rows': [((c['cx'], c['cy']), c['owned'] + c['reach'], c['pvl']) for c in chunks],
                'owned_total': frame['owned_total']}
        states.append((path, frame, part1, frame_chunks, task, pvs_at))
    del checked
    setup_timer.done('CHIM validation: frame set-up: %d frames' % len(states))
    setup_timer.__exit__(None, None, None)
    tasks = [state[4] for state in states]
    cross_timer = build_profile.phase('CHIM validation: cross-checks', '%d frames' % len(tasks),
                                      stream=sys.stderr).__enter__()
    if cross_checks == 'pool' and jobs > 1 and len(tasks) > 1:
        # results as they finish, handed on in frame order here (BUILD-ORDERED-MAP-SCAN-51)
        from build_parallel import completed_map
        crossed = _in_input_order(completed_map(
            _indexed_cross_checks, list(enumerate(tasks)), min(int(jobs), len(tasks)),
            cost=lambda it: sum(len(r[1]) for r in it[1]['rows']) + len(it[1]['rows'])))
    else:
        crossed = map(_frame_cross_checks, tasks)
    waited, t0 = 0.0, time.perf_counter()
    for number, ((path, frame, part1, frame_chunks, task, pvs_at),
                 (part2, part3, leaves_of, chunks_of, pvl, ring, vis, pvs_fails)) in enumerate(zip(states, crossed), 1):
        waited += time.perf_counter() - t0
        for at, cell in reversed(pvs_at):
            if cell in pvs_fails:
                part1.insert(at, pvs_fails[cell])
        task['vis'] = vis
        first_failure = len(fails)          # this frame's failures get its name (BUILD-CHIM-VALIDATE-LATE-36)
        fails.extend(part1)
        # home rule: every model and texture lives in the sector where the pack walk first meets it
        model_order, texture_order, model_home, texture_home = first_met(frame_chunks, models_tex)
        cell = tuple(frame['cell'])
        for kind, home, items in (('model', model_home, models), ('texture', texture_home, textures)):
            wrong = [i for i, sec in home.items() if i not in (met_model_set if kind == 'model' else met_texture_set)
                     and items[i]['file'] != sector_path.get((cell, sec))]
            fails.check(not wrong, '%ss not stored in the sector that first needs them: %s' % (kind, wrong[:5]))
        # the lists keep the order; the sets answer "met before?" (a list search per model and frame was 21 s of
        # one core on 726 frames)
        new_models = [m for m in model_order if m not in met_model_set]
        new_textures = [t for t in texture_order if t not in met_texture_set]
        met_models += new_models
        met_textures += new_textures
        met_model_set.update(new_models)
        met_texture_set.update(new_textures)
        fails.extend(part2)
        leaf_counts += leaves_of
        chunk_counts += chunks_of
        owners = task['owners']
        if not ownership_verified:
            fails.check(not all_refs & set(owners), 'placements owned by two frames')
        fails.extend(part3)
        visibility.append({'file': path, 'vis': task['vis'], 'trees': task['trees'], 'pvl': pvl, 'ring': ring})
        all_refs |= set(owners)
        pids += [rows[0][2]['pid'] for rows in owners.values()]
        name = frame_label(path, frame, sections.get(path))
        for k in range(first_failure, len(fails)):
            fails[k] = '%s: %s' % (name, fails[k])
        if len(states) > 1:
            progress_line.emit('CHIM validation', path, '%d failures' % (len(fails) - first_failure),
                               (number, len(states), 'frames'), stream=sys.stderr)
        t0 = time.perf_counter()
    cross_timer.done('CHIM validation: cross-checks: %d frames; main process waited %.1fs for the workers, worked '
                     '%.1fs on the frames in order' % (len(states), waited,
                                                      time.perf_counter() - cross_timer.start - waited))
    cross_timer.__exit__(None, None, None)
    line = edge_sample_text('CHIM validation', edge_samples)
    if line:
        print(line, file=sys.stderr, flush=True)
    part_phase('whole-world checks')
    pids.sort()
    fails.check(pids == list(range(len(pids))) and len(pids) == settings['placements'],
                'placement ids are not 0..n-1 once each')
    fails.check(used_models == set(range(len(models))), 'models never placed: %d' % (len(models) - len(used_models)))
    fails.check(met_models == list(range(len(models))) and met_textures == list(range(len(textures))),
                'model and texture ids are not in the order the pack walk first meets them')
    fails.check(used_tex == set(range(len(textures))), 'textures never used: %d' % (len(textures) - len(used_tex)))
    if source is not None:
        from chim.cut import source_ref
        want = {int(r['ref']) for s in sections.values() for r in s['placements']}
        all_refs = {source_ref(r) for r in all_refs}         # a cut placement's pieces count as its reference
        fails.check(all_refs == want, 'placements: %d missing, %d not in the source'
                    % (len(want - all_refs), len(all_refs - want)))
        tiles = sum(s['terrain_tiles'] for s in sections.values())
        fails.check(terrain_tiles == tiles, 'terrain: %d tiles checked, source has %d' % (terrain_tiles, tiles))
    world = {'settings': settings, 'files': files, 'sizes': sizes, 'textures': textures, 'models': models,
             'frames': frames, 'chunks': per_chunk, 'leaf_counts': leaf_counts, 'chunk_counts': chunk_counts,
             'visibility': visibility, 'seam_samples': seam_samples, 'variant_audit': variant_summary(variant_report)}
    part_phase(None)
    return fails, world


def variant_summary(report, limit=50):
    """The validation report's part of the variant audit: counts and the first rows of each list."""
    return {'meshes': report['meshes'], 'variants': report['variants'], 'compared': report['compared'],
            'derived': report['derived'], 'other_reductions': report['other_reductions'][:limit],
            'other_reduction_count': len(report['other_reductions']),
            'topology_differences': [{k: r[k] for k in ('variant', 'base', 'base_topology', 'topology')}
                                     for r in report['topology_differences'][:limit]],
            'topology_difference_count': len(report['topology_differences']),
            'references': report['references'], 'failures': report['failures']}


# ---------------------------------------------------------------- measurements

def ring_needs(ring_chunks, models, textures, model_tex, sizes):
    """What a ring needs read, in a fixed order (the cache evicts in this order): the whole files of
    the ring's sectors (by path), then models and textures homed outside them (ring order)."""
    need = {}
    files = {ch['file'] for ch in ring_chunks}
    for f in sorted(files):
        need[('s', f)] = (f, 0, sizes[f])
    for ch in ring_chunks:
        texs = list(ch['terrain_textures'])
        for r in ch['records']:
            m = models[r['model']]
            if m['file'] not in files:
                need[('m', r['model'])] = (m['file'], m['offset'], m['offset'] + m['bytes'])
            texs += model_tex[r['model']]
        for t in texs:
            tx = textures[t]
            if tx['file'] not in files:
                need[('t', t)] = (tx['file'], tx['offset'], tx['offset'] + tx['bytes'])
    return need


def walk_measure(world, source, legacy_sizes=None, legacy_regions=None, extra_caps=(0, 1 << 20, 2 << 20), cost=None,
                 frame_index=0, model_tex=None, by_cell=None):
    """Bytes read per chunk crossing along a walk through the source's doors (and today's map reads).

    Sector reading (format 0.2): when a chunk enters the ring, the whole file of
    its sector is read (its chunks, and the models and textures first needed
    there); a model or texture a ring chunk needs whose home sector is not in
    the ring is read on its own. Every crossing reads file by file in ascending
    order; runs are reads joined over the forward gaps the cost model calls free;
    the time is the cost model's estimate (chim.readcost). source: the frame's
    source section (its doors); frame_index: the frame walked; model_tex (every model's texture ids) and
    by_cell (the frame's chunks by cell): computed here when not given (measure computes them once for every
    frame instead of once per walked frame: the same values, BUILD-CHIM-STAGE-SERIAL-TAIL-36)."""
    from chim.readcost import DEFAULT, crossing_ms, merge_runs
    cost = cost or DEFAULT
    from asset_census import door_route, ring_offsets, walk_chunks
    settings = world['settings']
    path, frame, chunks = world['frames'][frame_index]
    g, (lx, ly), nx, ny = frame['grain'], frame['low'], frame['nx'], frame['ny']
    if by_cell is None:
        by_cell = {c['cell']: c for c in world['chunks'] if c['frame'] == path}
    models, textures, sizes = world['models'], world['textures'], world['sizes']
    if model_tex is None:
        model_tex = [F.read_texture_refs(F.read_brush_image(m['image'])[2]) for m in models]

    class Grid:
        grain = g

        @staticmethod
        def index(x, y):
            return (min(nx - 1, max(0, int((x - lx) // g))), min(ny - 1, max(0, int((y - ly) // g))))
    route = door_route(source['doors'])
    seq = walk_chunks(route, Grid)
    reach = settings['draw_distance'] + settings['hysteresis']
    ring_off = ring_offsets(g, reach)

    def items(c):
        ring = [(c[0] + dx, c[1] + dy) for dx, dy in ring_off if (c[0] + dx, c[1] + dy) in by_cell]
        return ring_needs([by_cell[k] for k in ring], models, textures, model_tex, sizes)
    memo = {}
    replays = {}
    out = {'route_stops': len(route), 'route_length_units': round(sum(math.hypot(b[0] - a[0], b[1] - a[1])
                                                                       for a, b in zip(route, route[1:])), 1),
           'chunks_visited': len(seq), 'ring_chunks': len(ring_off)}
    for cap in extra_caps:
        cache = collections.OrderedDict()
        loads, runs, resident, cold, times, files = [], [], [], None, [], []
        replay = []
        for step, c in enumerate(seq):
            if c not in memo:
                memo[c] = items(c)
            need = memo[c]
            read = []
            for key, rng in need.items():
                if key in cache:
                    cache.move_to_end(key)
                else:
                    cache[key] = rng
                    read.append(rng)
            size = sum(b - a for _, a, b in read)
            rr = merge_runs(read, cost['skip_free_bytes'])
            replay.append({'crossing': step, 'runs': [list(r) for r in rr],
                           'estimated_ms': round(crossing_ms(rr, cost), 3)})
            if step == 0:
                cold = size
                cold_ms = crossing_ms(rr, cost)
            else:
                loads.append(size)
                runs.append(len(rr))
                files.append(len({r[0] for r in rr}))
                times.append(crossing_ms(rr, cost))
            need_bytes = sum(b - a for _, a, b in need.values())
            resident.append(need_bytes)
            total = sum(b - a for _, a, b in cache.values())
            for key in list(cache):
                if total <= need_bytes + cap:
                    break
                if key not in need:
                    a = cache.pop(key)
                    total -= a[2] - a[1]
        moving = [x for x in loads if x]
        out['extra_%d' % cap] = {
            'cold_bytes': cold, 'crossings': len(loads), 'crossings_reading': len(moving),
            'bytes_read': sum(loads), 'per_crossing_p50': statistics.median(moving) if moving else 0,
            'per_crossing_max': max(loads) if loads else 0,
            'seek_runs_p50': statistics.median([r for r, x in zip(runs, loads) if x]) if moving else 0,
            'seek_runs_max': max(runs) if runs else 0,
            'files_per_crossing_p50': statistics.median(files) if files else 0,
            'estimated_ms_p50': round(statistics.median(times), 1) if times else 0,
            'estimated_ms_max': round(max(times), 1) if times else 0,
            'estimated_ms_total': round(sum(times)), 'cold_estimated_ms': round(cold_ms, 1),
            'resident_p50': statistics.median(resident), 'resident_max': max(resident)}
        replays[cap] = replay
    if legacy_sizes and legacy_regions:
        from town_regions import owner
        entries = [{'name': n, 'core': [r['core'][0:2], r['core'][2:4]]} for n, r in legacy_regions.items()]
        cur, reads, names = None, [], []
        for (x0, y0), (x1, y1) in zip(route, route[1:] or route):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 16.0))
            for k in range(n + 1):
                pnt = (x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n)
                o = owner(pnt, entries, cur, settings['hysteresis'])
                if o is not None and o != cur:
                    if cur is not None:
                        reads.append(legacy_sizes[entries[o]['name']])
                        names.append(entries[o]['name'])
                    cur = o
        legacy_ms = [cost['open_ms'] + n / 1024 * cost['seq_ms_per_kib'] for n in reads]
        out['legacy'] = {'crossings': len(reads), 'bytes_read': sum(reads),
                         'per_crossing_p50': statistics.median(reads) if reads else 0,
                         'per_crossing_max': max(reads) if reads else 0,
                         'estimated_ms_p50': round(statistics.median(legacy_ms), 1) if reads else 0,
                         'estimated_ms_max': round(max(legacy_ms), 1) if reads else 0,
                         'estimated_ms_total': round(sum(legacy_ms))}
        replays['legacy'] = [{'crossing': k + 1, 'runs': [['%s.bsp' % n, 0, b, 1]],
                              'estimated_ms': round(ms, 3)} for k, (n, b, ms) in enumerate(zip(names, reads, legacy_ms))]
    out['cost_model'] = cost
    out['_replay'] = replays
    return out


def _frame_visibility_rows(task):
    """Worker of visibility_report: one frame's rows. TASK: (its visibility record (vis, ring, pvl, tree depths),
    {cell: (faces, [(pid, model, flags)])}, {pid: (model, flags)} of the placements anywhere, {model: faces})."""
    v, by_cell, record_of, model_faces = task
    rows = {k: [] for k in ('shares', 'frame_shares', 'world_faces', 'entity_faces', 'sent', 'sent_over',
                            'pvl_sent', 'pvl_faces', 'pvl_over')}
    for c, seen_p in v.get('pvl', {}).items():
        rows['pvl_sent'].append(len(seen_p))
        rows['pvl_faces'].append(sum(model_faces[record_of[q][0]] for q in seen_p if q in record_of))
        rows['pvl_over'].append(sum(1 for q in seen_p if q in record_of and record_of[q][1] & F.FLAG_OVER_16_LEAVES))
    for c, seen in v['vis'].items():
        ring = v['ring'][c]
        rows['shares'].append(len(seen) / len(ring))
        rows['frame_shares'].append(len(seen) / len(v['vis']))
        rows['world_faces'].append(sum(by_cell[b][0] for b in seen))
        placed = {}
        for b in seen:
            for pid, model, flags in by_cell[b][1]:
                placed[pid] = (model, flags)
        rows['entity_faces'].append(sum(model_faces[m] for m, _ in placed.values()))
        rows['sent'].append(len(placed))
        rows['sent_over'].append(sum(1 for _, f in placed.values() if f & F.FLAG_OVER_16_LEAVES))
    rows['depths'] = v['depths']
    return rows


def visibility_report(world, jobs=1):
    """What the cluster PVS leaves to draw, per chunk as the player's chunk.

    visible share: chunks in the PVS over chunks in the ring; world faces: ground
    and water faces of the visible chunks; entity faces: faces of the models
    placed by the visible chunks (each placement once); placements over 16 leaves.
    JOBS > 1: one frame per worker task (BUILD-CHIM-SERIAL-SECTIONS-44); the same report."""
    model_faces = [len(F.read_brush_image(m['image'])[7]) // 20 for m in world['models']]
    chunks_of = collections.defaultdict(dict)          # frame file -> {cell: (faces, [(pid, model, flags)])}
    for c in world['chunks']:
        chunks_of[c['frame']][c['cell']] = (c['faces'], [(r['pid'], r['model'], r['flags']) for r in c['records']])
    shares, frame_shares, world_faces, entity_faces, sent, sent_over, depths = [], [], [], [], [], [], []
    pvl_sent, pvl_faces, pvl_over = [], [], []
    record_of = {r['pid']: (r['model'], r['flags']) for c in world['chunks'] for r in c['owned']}
    tasks = []
    for v in world['visibility']:
        by_cell = chunks_of[v['file']]
        pids = {q for seen_p in v.get('pvl', {}).values() for q in seen_p}
        models = {m for _, rs in by_cell.values() for _, m, _ in rs} | {record_of[q][0] for q in pids if q in record_of}
        tasks.append(({'vis': v['vis'], 'ring': v['ring'], 'pvl': v.get('pvl', {}),
                       'depths': [tree_depth(nodes) for nodes, _ in v['trees'].values()]},
                      by_cell, {q: record_of[q] for q in pids if q in record_of}, {m: model_faces[m] for m in models}))
    from build_parallel import ordered_map, stage_ceiling
    jobs = stage_ceiling(jobs)
    found = (ordered_map(_frame_visibility_rows, tasks, min(jobs, len(tasks)), cost=lambda t: len(t[0]['vis']))
             if jobs > 1 and len(tasks) > 1 else map(_frame_visibility_rows, tasks))
    for rows in found:
        shares += rows['shares']; frame_shares += rows['frame_shares']; world_faces += rows['world_faces']
        entity_faces += rows['entity_faces']; sent += rows['sent']; sent_over += rows['sent_over']
        pvl_sent += rows['pvl_sent']; pvl_faces += rows['pvl_faces']; pvl_over += rows['pvl_over']
        depths += rows['depths']
    grid_depth = max(math.ceil(math.log2(max(1, f['nx']))) + math.ceil(math.log2(max(1, f['ny'])))
                     for _, f, _ in world['frames'])
    totals = [w + e for w, e in zip(world_faces, entity_faces)]
    lc, cc = sorted(world['leaf_counts']), sorted(world['chunk_counts'])

    def pct(v, q):
        v = sorted(v)
        return v[min(len(v) - 1, int(q * (len(v) - 1)))] if v else 0
    return {
        'visible_share_of_ring': {'mean': round(statistics.mean(shares), 4), 'p50': round(pct(shares, .5), 4),
                                  'min': round(min(shares), 4)},
        'visible_share_of_frame': {'mean': round(statistics.mean(frame_shares), 4), 'max': round(max(frame_shares), 4)},
        'world_faces_per_view': {'p50': pct(world_faces, .5), 'max': max(world_faces)},
        'entity_faces_per_view': {'p50': pct(entity_faces, .5), 'max': max(entity_faces)},
        'world_face_share': round(sum(world_faces) / sum(totals), 4) if sum(totals) else None,
        'placements_sent_per_view': {'p50': pct(sent, .5), 'max': max(sent)},
        'placements_over_16_leaves': sum(1 for x in lc if x > F.MAX_ENT_LEAFS),
        'placements_over_16_leaves_sent_per_view': {'p50': pct(sent_over, .5), 'max': max(sent_over)},
        'leaves_per_placement': {'p50': pct(lc, .5), 'p95': pct(lc, .95), 'max': lc[-1] if lc else 0},
        'chunks_per_placement': {'p50': pct(cc, .5), 'p95': pct(cc, .95), 'max': cc[-1] if cc else 0},
        'chunk_bsp_depth': {'max': max(depths) if depths else 0, 'p50': pct(depths, .5)},
        'frame_grid_depth': grid_depth,
        'world_depth_max': grid_depth + (max(depths) if depths else 0),
        'placement_list': {
            'placements_per_view': {'p50': pct(pvl_sent, .5), 'max': max(pvl_sent) if pvl_sent else 0},
            'entity_faces_per_view': {'p50': pct(pvl_faces, .5), 'max': max(pvl_faces) if pvl_faces else 0},
            'over_16_leaves_per_view': {'p50': pct(pvl_over, .5), 'max': max(pvl_over) if pvl_over else 0},
            'placements_share_of_chunk_rows': round(sum(pvl_sent) / sum(sent), 4) if sum(sent) else None,
            'faces_share_of_chunk_rows': round(sum(pvl_faces) / sum(entity_faces), 4) if sum(entity_faces) else None}}


def camera_report(world, cameras, model_faces=None):
    """Per camera (name, Morrowind x, y): placements and model faces the views would send:
    every placement of the ring, the chunk rows' placements, and the placement list. MODEL_FACES: each model's faces
    when the caller has them (chim.stats: made once on the worker pool, BUILD-STATS-SERIAL-36)."""
    if model_faces is None:
        model_faces = [len(F.read_brush_image(m['image'])[7]) // 20 for m in world['models']]
    record_of = {r['pid']: r for c in world['chunks'] for r in c['owned']}
    out = []
    for name, x, y in cameras:
        k = frame_of_point(world, x, y)
        if k is None:
            out.append({'camera': name, 'frame': None})
            continue
        path, frame, _ = world['frames'][k]
        by_cell = {c['cell']: c for c in world['chunks'] if c['frame'] == path}
        vis = world['visibility'][k]
        g, (lx, ly) = frame['grain'], frame['low']
        lxp, lyp = (x - frame['centre'][0]) * 0.25, (y - frame['centre'][1]) * 0.25
        cell = (min(frame['nx'] - 1, max(0, int((lxp - lx) // g))), min(frame['ny'] - 1, max(0, int((lyp - ly) // g))))

        def count(chunks):
            pids = {r['pid'] for b in chunks for r in by_cell[b]['records']}
            return len(pids), sum(model_faces[record_of[q]['model']] for q in pids)
        ring_n, ring_f = count(vis['ring'][cell])
        pvs_n, pvs_f = count(vis['vis'][cell])
        pl = vis['pvl'].get(cell, set())
        out.append({'camera': name, 'frame': list(frame['cell']), 'local': [round(lxp, 1), round(lyp, 1)],
                    'chunk': list(cell),
                    'ring_placements': ring_n, 'ring_faces': ring_f, 'chunk_rows_placements': pvs_n,
                    'chunk_rows_faces': pvs_f, 'placement_list': len(pl),
                    'placement_list_faces': sum(model_faces[record_of[q]['model']] for q in pl)})
    return out


def measure(world, source=None, legacy_maps=None, legacy_regions=None, cost=None, cameras=(), jobs=1):
    files = world['files']
    by_kind = collections.Counter()
    for f in files:
        by_kind[f['kind'].decode()] += f['bytes']
    by_kind['INDX'] += world['sizes'].get('world.cwi', 0)
    chunks = world['chunks']
    biggest = max(chunks, key=lambda c: c['render'] + c['collision'])
    big_model = max(world['models'], key=lambda m: m['bytes'], default=None)
    records = sum(len(c['records']) for c in chunks)
    res = {'bytes_total': sum(by_kind.values()), 'bytes_by_kind': dict(by_kind),
           'models': len(world['models']), 'textures': len(world['textures']), 'chunks': len(chunks),
           'placements': world['settings']['placements'], 'placement_records': records,
           'reach_copies': records - world['settings']['placements'],
           'largest_chunk': {'cell': list(biggest['cell']), 'render': biggest['render'],
                             'collision': biggest['collision']},
           'largest_model': ({'name': big_model['name'], 'bytes': big_model['bytes'], 'render': big_model['render']}
                             if big_model is not None else None),
           'model_bytes': {'render': sum(m['render'] for m in world['models']),
                           'collision': sum(m['bytes'] - m['render'] for m in world['models'])},
           'chunk_bytes': {'render': sum(c['render'] for c in chunks), 'collision': sum(c['collision'] for c in chunks)},
           'sectors': sum(1 for f in files if f['kind'] == b'SECT'),
           'largest_sector_bytes': max([f['bytes'] for f in files if f['kind'] == b'SECT'] or [0])}
    res['visibility'] = visibility_report(world, jobs)
    if cameras:
        res['cameras'] = camera_report(world, cameras)
    legacy_sizes = regions = None
    if legacy_maps and legacy_regions:
        from world_chunk_estimate import read_regions
        regions = read_regions(Path(legacy_regions).read_text(encoding='utf-8'))
        legacy_sizes = {n: (Path(legacy_maps) / (n + '.bsp')).stat().st_size for n in regions}
        res['legacy'] = {'regions': len(regions), 'bytes_total': sum(legacy_sizes.values()),
                         'ratio_legacy_over_chim': round(sum(legacy_sizes.values()) / res['bytes_total'], 2)}
    sections = source_sections(source, world['frames'])
    walks = {}
    model_tex, by_frame = None, None
    for k, (path, frame, _) in enumerate(world['frames']):
        section = sections.get(path)
        if section and section.get('doors'):
            if model_tex is None:
                # once for every walked frame (each walk read every model and every chunk again: quadratic in a
                # world of 726 frames)
                model_tex = [F.read_texture_refs(F.read_brush_image(m['image'])[2]) for m in world['models']]
                by_frame = collections.defaultdict(dict)
                for c in world['chunks']:
                    by_frame[c['frame']][c['cell']] = c
            walks['%d,%d' % tuple(frame['cell'])] = walk_measure(world, section, legacy_sizes if k == 0 else None,
                                                                 regions if k == 0 else None, cost=cost, frame_index=k,
                                                                 model_tex=model_tex, by_cell=by_frame[path])
    if walks:
        res['walk'] = next(iter(walks.values()))       # the first frame's (pack order)
        if len(walks) > 1:
            res['walks'] = walks
    return res


def write_replays(folder, replays, volume, legacy_volume='AW_LEGACY:'):
    """replay-extra<N>.txt (`awbench replay` lists: "X crossing", "R path offset bytes") and
    replay-extra<N>.json (the cost model's estimate per crossing) for every cache size."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    from chim.readcost import features
    for cap, rows in replays.items():
        name = 'replay-legacy' if cap == 'legacy' else 'replay-extra%d' % cap
        prefix = legacy_volume if cap == 'legacy' else volume + 'chim/'
        lines = []
        for row in rows:
            lines.append('X %d' % row['crossing'])
            for f, a, b, _ in row['runs']:
                lines.append('R %s%s %d %d' % (prefix, f, a, b - a))
        (folder / (name + '.txt')).write_bytes(('\n'.join(lines) + '\n').encode('ascii'))
        (folder / (name + '.json')).write_text(
            json.dumps([dict(features(r['runs']), crossing=r['crossing'], estimated_ms=r['estimated_ms'])
                        for r in rows], indent=0) + '\n', encoding='utf-8', newline='\n')


def report_world(out, source=None, palette=None, legacy_maps=None, legacy_regions=None, cost=None, cameras=(),
                 jobs=1, cross_checks='pool'):
    """(report, world, replays): the validation report as `validate.py --json` writes it, the validated world
    (None when it fails) and the walk's reads per crossing. chim_build keeps the world for the stats, so a build
    validates its world once (BUILD-CHIM-STATS-SERIAL-TAIL-36)."""
    fails, world = validate(out, source, palette, jobs, cross_checks)
    report = {'ok': not fails, 'failures': fails[:200], 'failure_count': len(fails),
              'source_checked': source is not None, 'variant_audit': world.get('variant_audit')}
    replays = {}
    if not fails:
        report['measured'] = measure(world, source, legacy_maps, legacy_regions, cost, list(cameras), jobs=jobs)
        replays = report['measured'].get('walk', {}).pop('_replay', {})
    return report, (world if not fails else None), replays


def report_text(report):
    return json.dumps(report, indent=1, sort_keys=True) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('out', type=Path, help='builder output folder (holds chim/)')
    ap.add_argument('--source', type=Path, help='source manifest (default OUT/chim-source.json if present)')
    ap.add_argument('--legacy-maps', type=Path, help="folder with today's region maps")
    ap.add_argument('--legacy-regions', type=Path, help="today's region table (name core coverage rows)")
    ap.add_argument('--json', type=Path, help='write the report here')
    ap.add_argument('--palette', type=Path,
                    help='game palette of the build (id1/gfx/palette.lmp): checks that no texture keeps texels on '
                         "the image's sky-bank entries (CHIM-TEXTURE-SPECKS-33)")
    ap.add_argument('--read-cost', type=Path, help='cost model JSON (tools/chim/readcost.py); default: built in')
    ap.add_argument('--camera', nargs=3, action='append', default=[], metavar=('NAME', 'X', 'Y'),
                    help='report the placements a view at this Morrowind position sends (repeatable)')
    ap.add_argument('--replay-dir', type=Path,
                    help='write the walk\'s reads per crossing for `awbench replay` (one list per cache size)')
    ap.add_argument('--replay-volume', default='AW_CHIM:',
                    help='Amiga path of the folder holding chim/ (default AW_CHIM:)')
    ap.add_argument('--replay-legacy-volume', default='AW_LEGACY:',
                    help='Amiga path of the folder holding today\'s region maps (default AW_LEGACY:)')
    a = ap.parse_args(argv)
    src_path = a.source or (a.out / 'chim-source.json')
    source = json.loads(src_path.read_text(encoding='utf-8')) if src_path.is_file() else None
    cost = json.loads(a.read_cost.read_text(encoding='utf-8')) if a.read_cost else None
    cameras = [(n, float(x), float(y)) for n, x, y in a.camera]
    report, world, replays = report_world(a.out, source, a.palette.read_bytes() if a.palette else None,
                                          a.legacy_maps, a.legacy_regions, cost, cameras)
    if world is not None and a.replay_dir:
        write_replays(a.replay_dir, replays, a.replay_volume, a.replay_legacy_volume)
    text = report_text(report)
    if a.json:
        a.json.write_bytes(text.encode('utf-8'))
    sys.stdout.write(text)
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
